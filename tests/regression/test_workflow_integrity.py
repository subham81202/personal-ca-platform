from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from conftest import create_test_app as create_app
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.modules.tax_engine.engine import load_rule_pack
from app.modules.tax_knowledge.retriever import ApprovedSourceRetriever


@pytest.fixture
def api() -> TestClient:
    client = TestClient(
        create_app(Settings(app_env="development", dev_auth_bypass_secret="qa"))
    )
    client.headers.update({"Authorization": "Bearer qa"})
    return client


@pytest.mark.parametrize("period", ["TY-2025-26", "FY-2027-28"])
def test_unsupported_period_is_rejected(api: TestClient, period: str) -> None:
    assert (
        api.post("/api/v1/tax-cases", json={"financial_year": period}).status_code
        == 422
    )
    query = {"tax_period": period, "question": "Who is eligible for ITR-1?"}
    assert api.post("/api/v1/assistant/questions", json=query).status_code == 422


@pytest.mark.parametrize("amount", ["-0.01", "10000000000000000.00", "1.009"])
def test_invalid_money_stops_before_calculation(api: TestClient, amount: str) -> None:
    response = api.post("/api/v1/tax-cases", json={"inputs": {"gross_salary": amount}})
    assert response.status_code == 422


def test_patch_preserves_unedited_inputs_and_historical_snapshot(
    api: TestClient,
) -> None:
    case = api.post(
        "/api/v1/tax-cases", json={"inputs": {"gross_salary": "1700000"}}
    ).json()
    base = "/api/v1/tax-cases/" + case["id"]
    report = api.post(base + "/calculate", json={"regime": "old"}).json()
    update = {"inputs": {"tds_paid": "60000.00"}}
    revised = api.patch(base + "/inputs", json=update).json()
    assert revised["inputs"]["gross_salary"] == "1700000.00"
    assert revised["current_version"] == 2
    assert revised["status"] == "draft"
    assert revised["latest_calculation_ids"] == []
    assert api.patch(base + "/inputs", json=update).json()["current_version"] == 2
    assert report["input_snapshot"]["tds_paid"] == "0.00"
    assert api.post(base + "/calculate", json={}).json()["total_tax_paid"] == "60000.00"


def test_escalated_case_has_no_regime_recommendation(api: TestClient) -> None:
    case = api.post(
        "/api/v1/tax-cases", json={"inputs": {"has_foreign_assets": True}}
    ).json()
    base = "/api/v1/tax-cases/" + case["id"]
    assert api.post(base + "/compare-regimes").status_code == 409
    assert api.post(base + "/recommendations").json()["scenarios"] == []


def test_draft_preview_matches_export_and_retries_preserve_approval(
    api: TestClient,
) -> None:
    case = api.post(
        "/api/v1/tax-cases", json={"inputs": {"gross_salary": "1800000"}}
    ).json()
    draft = api.post("/api/v1/returns/drafts", json={"tax_case_id": case["id"]}).json()
    base = "/api/v1/returns/drafts/" + draft["id"]
    confirm = {"confirm_reviewed_figures": True, "confirm_not_live_filing": True}
    assert api.post(base + "/approve", json=confirm).status_code == 409
    checked = api.post(base + "/validate").json()
    for key in confirm:
        assert (
            api.post(base + "/approve", json={**confirm, key: False}).status_code == 422
        )
    first = api.post(base + "/approve", json=confirm).json()
    assert api.post(base + "/validate").json() == checked
    assert (
        api.post(base + "/approve", json=confirm).json()["approved_at"]
        == first["approved_at"]
    )
    export = api.get(base + "/export").json()
    assert export["itr1_draft_payload"] == draft["review_payload"]
    assert api.get(base + "/export").json() == export


def test_explicit_pack_path_must_exist(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_rule_pack(tmp_path / "missing.json")


def test_passage_must_match_recorded_hash(tmp_path: Path) -> None:
    path = tmp_path / "registry.json"
    path.write_text(
        json.dumps(
            [
                {
                    "source_id": "example",
                    "passage_text": "amended",
                    "content_hash": hashlib.sha256(b"original").hexdigest(),
                }
            ]
        )
    )
    with pytest.raises(ValueError, match="checksum"):
        ApprovedSourceRetriever(path)


@pytest.mark.parametrize(
    ("document_type", "facts", "status"),
    [
        ("form16", {"tax_period": "2025-26", "gross_salary": "100"}, 422),
        ("form16", {"gross_salary": "unparseable"}, 422),
        ("form16", {"employer_tan": "demo"}, 400),
        ("form16", {"gross_salary": "100", "tax_period": "2026-2027"}, 201),
        ("interest_certificate", {"savings_interest": "100"}, 201),
    ],
)
def test_confirmed_fact_bridge(api, monkeypatch, document_type, facts, status) -> None:
    from app.api.v1.documents import get_document_service
    from app.modules.documents.schemas import ConfirmedFactsResponse

    confirmed = ConfirmedFactsResponse(
        document_id="doc",
        document_type=document_type,
        sha256_hash="hash",
        confirmed_count=len(facts),
        pending_count=0,
        facts={name: {"value": value} for name, value in facts.items()},
    )
    monkeypatch.setattr(
        get_document_service(), "get_confirmed_facts", lambda *_: confirmed
    )
    response = api.post(
        "/api/v1/tax-cases",
        json={"source_document_id": "doc", "inputs": {"gross_salary": "789"}},
    )
    assert response.status_code == status
    if status == 201:
        base = "/api/v1/tax-cases/" + response.json()["id"]
        gaps = api.get(base + "/evidence-gaps").json()
        assert ("FORM16_MISSING" in [g["code"] for g in gaps]) == (
            "gross_salary" not in facts
        )
        api.patch(
            base + "/inputs", json={"inputs": {"gross_salary": "999"}}
        ).raise_for_status()
        assert "FORM16_MISSING" in [
            g["code"] for g in api.get(base + "/evidence-gaps").json()
        ]


def test_invalid_nested_draft_fails_validation_and_approval(api: TestClient) -> None:
    from conftest import get_memory_return_service

    case = api.post("/api/v1/tax-cases", json={}).json()
    draft = api.post("/api/v1/returns/drafts", json={"tax_case_id": case["id"]}).json()
    stored = get_memory_return_service()._drafts[draft["id"]]
    stored.payload_json["part_d_tax_computation"]["refund_due"] = "unavailable"
    base = "/api/v1/returns/drafts/" + draft["id"]
    result = api.post(base + "/validate").json()
    assert result["valid"] is False
    assert result["errors"] == ["Invalid draft field part_d_tax_computation.refund_due"]
    assert (
        api.post(
            base + "/approve",
            json={"confirm_reviewed_figures": True, "confirm_not_live_filing": True},
        ).status_code
        == 409
    )
