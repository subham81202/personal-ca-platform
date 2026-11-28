"""Synthetic PostgreSQL workflow tests, including a real API process restart.

PCA_TEST_DATABASE_URL must name a disposable database with migration/role privileges.
Each test creates and drops only its own randomly named schema.
"""

import os
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from uuid import UUID, uuid4

import httpx
import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from alembic import command
from app.core.config import Settings
from app.db.models import AuditEvent, ReturnApproval, ReturnDraft, TaxCalculation
from app.db.session import set_tenant_context
from app.db.workflow_repository import WorkflowAuditLog
from app.main import create_app

BACKEND = Path(__file__).resolve().parents[2] / "backend"
CONFIRM = {"confirm_reviewed_figures": True, "confirm_not_live_filing": True}
TENANT = "00000000-0000-0000-0000-000000000101"


@pytest.fixture
def workflow_db(monkeypatch):
    url = os.getenv("PCA_TEST_DATABASE_URL")
    if not url:
        pytest.skip("PCA_TEST_DATABASE_URL required for live PostgreSQL checks")
    admin = create_engine(url)
    schema = "qa_workflow_" + uuid4().hex
    with admin.begin() as conn:
        conn.execute(text(f'CREATE SCHEMA "{schema}"'))
    isolated_url = make_url(url).update_query_dict({"options": f"-csearch_path={schema}"})
    isolated_url = isolated_url.render_as_string(hide_password=False)
    engine = create_engine(isolated_url)
    try:
        monkeypatch.setenv("DATABASE_URL", isolated_url)
        config = Config(str(BACKEND / "alembic.ini"))
        config.set_main_option("script_location", str(BACKEND / "alembic"))
        command.upgrade(config, "head")
        yield isolated_url, engine, schema
    finally:
        engine.dispose()
        with admin.begin() as conn:
            conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin.dispose()


def client_for(url):
    return TestClient(
        create_app(Settings(database_url=url, dev_auth_bypass_secret="synthetic-qa")),
        headers={"Authorization": "Bearer synthetic-qa"},
        raise_server_exceptions=False,
    )


def make_draft(client):
    response = client.post("/api/v1/tax-cases", json={"inputs": {"gross_salary": "1800000"}})
    assert response.status_code == 201, response.text
    case = response.json()
    response = client.post("/api/v1/returns/drafts", json={"tax_case_id": case["id"]})
    assert response.status_code == 201, response.text
    draft = response.json()
    base = "/api/v1/returns/drafts/" + draft["id"]
    assert client.get(base + "/export").status_code == 409
    assert client.post(base + "/approve", json=CONFIRM).status_code == 409
    assert client.post(base + "/validate").json()["valid"] is True
    return case, draft, base


@contextmanager
def api_process(url, log_path):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = {
        **os.environ,
        "DATABASE_URL": url,
        "DEV_AUTH_BYPASS_SECRET": "synthetic-qa",
        "APP_ENV": "development",
        "LIVE_FILING_ENABLED": "false",
    }
    with log_path.open("w") as log:
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "app.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
            ],
            cwd=BACKEND,
            env=env,
            stdout=log,
            stderr=log,
        )
        try:
            with httpx.Client(
                base_url=f"http://127.0.0.1:{port}",
                timeout=10,
                headers={"Authorization": "Bearer synthetic-qa"},
            ) as client:
                deadline = time.monotonic() + 25
                while time.monotonic() < deadline:
                    assert process.poll() is None, log_path.read_text()
                    try:
                        if client.get("/api/v1/health").status_code == 200:
                            break
                    except httpx.ConnectError:
                        pass
                    time.sleep(0.05)
                else:
                    pytest.fail("API did not start: " + log_path.read_text())
                yield client
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)


def test_approved_export_survives_real_api_restart(workflow_db, tmp_path):
    url, engine, _ = workflow_db
    with api_process(url, tmp_path / "first.log") as client:
        case, draft, base = make_draft(client)
        assert (
            client.post(
                base + "/approve", json={**CONFIRM, "confirm_not_live_filing": False}
            ).status_code
            == 422
        )
        approved = client.post(base + "/approve", json=CONFIRM)
        assert approved.status_code == 200, approved.text
        approved = approved.json()
        export = client.get(base + "/export").json()
        assert export["itr1_draft_payload"] == draft["review_payload"]
        assert export["live_filing_status"] == "DISABLED_IN_V1"
    # New interpreter, engine, connections and service instances. No approval request here.
    with api_process(url, tmp_path / "restarted.log") as client:
        response = client.get(base + "/export")
        assert response.status_code == 200, response.text
        assert response.json() == export
        stored = client.get("/api/v1/returns/drafts").json()[0]
        assert stored["approved_at"] == approved["approved_at"]
        assert stored["validation_warnings"] == approved["validation_warnings"]
        assert stored["live_filing_enabled"] is False
        restored_case = client.get("/api/v1/tax-cases/" + case["id"]).json()
        assert restored_case["inputs"] == case["inputs"]
        assert restored_case["latest_calculation_ids"]
        # Later case edits cannot change an already reviewed, immutable draft snapshot.
        client.patch(
            "/api/v1/tax-cases/" + case["id"] + "/inputs", json={"inputs": {"tds_paid": "1234"}}
        ).raise_for_status()
        assert client.get(base + "/export").json() == export
        assert client.post(base + "/approve", json=CONFIRM).json() == stored
        other = {"Authorization": "Bearer synthetic-qa:tenant2"}
        assert client.get("/api/v1/returns/drafts", headers=other).json() == []
        assert client.get("/api/v1/tax-cases", headers=other).json() == []
        for suffix in ("validate", "approve", "export"):
            response = (
                client.get(base + "/export", headers=other)
                if suffix == "export"
                else client.post(base + "/" + suffix, json=CONFIRM, headers=other)
            )
            assert response.status_code == 404
    with Session(engine) as db:
        set_tenant_context(db, TENANT)
        assert db.scalar(select(func.count()).select_from(ReturnApproval)) == 1
        approval = db.scalar(select(ReturnApproval))
        assert approval.payload_checksum and approval.approval_scope == "draft_export_only"
        assert (
            db.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .where(AuditEvent.action == "return_draft.approved")
            )
            == 1
        )
        assert (
            db.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .where(AuditEvent.action == "return_draft.exported")
            )
            == 3
        )
        calculation = db.scalar(select(TaxCalculation))
        assert calculation.input_snapshot["tds_paid"] == "0.00"
        assert calculation.result_json["rule_pack_checksum"] == draft["rule_pack_checksum"]


def test_approval_atomicity_concurrent_retries_and_tampering(workflow_db, monkeypatch):
    url, engine, _ = workflow_db
    with client_for(url) as client:
        _, draft, base = make_draft(client)
        original = WorkflowAuditLog.record

        def fail_approval_audit(self, **kwargs):
            if kwargs["action"] == "return_draft.approved":
                raise RuntimeError("Synthetic audit write failure")
            return original(self, **kwargs)

        with monkeypatch.context() as patch:
            patch.setattr(WorkflowAuditLog, "record", fail_approval_audit)
            assert client.post(base + "/approve", json=CONFIRM).status_code == 500
        assert client.get(base + "/export").status_code == 409
        with Session(engine) as db:
            set_tenant_context(db, TENANT)
            assert db.scalar(select(func.count()).select_from(ReturnApproval)) == 0
            assert db.get(ReturnDraft, UUID(draft["id"])).status == "validated"
        with ThreadPoolExecutor(max_workers=2) as executor:
            responses = list(
                executor.map(lambda _: client.post(base + "/approve", json=CONFIRM), range(2))
            )
        assert [r.status_code for r in responses] == [200, 200]
        assert responses[0].json() == responses[1].json()
        with Session(engine) as db, db.begin():
            set_tenant_context(db, TENANT)
            assert db.scalar(select(func.count()).select_from(ReturnApproval)) == 1
            assert (
                db.scalar(
                    select(func.count())
                    .select_from(AuditEvent)
                    .where(AuditEvent.action == "return_draft.approved")
                )
                == 1
            )
            row = db.get(ReturnDraft, UUID(draft["id"]))
            row.payload_json = {**row.payload_json, "evidence_gaps": ["synthetic tampering"]}
        assert client.get(base + "/export").status_code == 409
        assert client.post(base + "/approve", json=CONFIRM).status_code == 409
    for mutation in (
        "UPDATE return_approvals SET approval_scope = 'live_filing'",
        "DELETE FROM return_approvals",
    ):
        with pytest.raises(DBAPIError, match="append-only"), engine.begin() as conn:
            conn.execute(text(mutation))


def test_workflow_rls_and_commit_failure_are_fail_closed(workflow_db):
    url, engine, schema = workflow_db
    with client_for(url) as client:
        _, _, base = make_draft(client)
        # Deferred commit failure must never return a successful approval response.
        from sqlalchemy import event

        def fail_commit(session):
            raise RuntimeError("Synthetic commit failure")

        event.listen(Session, "before_commit", fail_commit)
        try:
            assert client.post(base + "/approve", json=CONFIRM).status_code == 500
        finally:
            event.remove(Session, "before_commit", fail_commit)
        assert client.get(base + "/export").status_code == 409
        assert client.post(base + "/approve", json=CONFIRM).status_code == 200
        assert (
            client.get(
                "/api/v1/returns/drafts", headers={"Authorization": "Bearer synthetic-qa:tenant2"}
            ).json()
            == []
        )
    role = "qa_reader_" + uuid4().hex
    with engine.connect() as conn, conn.begin() as transaction:
        conn.execute(text(f"CREATE ROLE {role} NOSUPERUSER NOBYPASSRLS"))
        conn.execute(text(f"GRANT USAGE ON SCHEMA {schema} TO {role}"))
        conn.execute(text(f"GRANT SELECT ON ALL TABLES IN SCHEMA {schema} TO {role}"))
        conn.execute(text(f"SET LOCAL ROLE {role}"))
        with Session(conn) as db:
            set_tenant_context(db, "00000000-0000-0000-0000-000000000102")
            for model in (ReturnDraft, ReturnApproval, TaxCalculation, AuditEvent):
                assert db.scalars(select(model)).all() == []
            set_tenant_context(db, TENANT)
            assert len(db.scalars(select(ReturnApproval)).all()) == 1
        transaction.rollback()
