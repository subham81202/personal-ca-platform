from __future__ import annotations

from conftest import create_test_app as create_app
from fastapi.testclient import TestClient

from app.core.config import Settings


def test_recommendations_compliance_and_return_draft_approval_gate() -> None:
    client = TestClient(
        create_app(Settings(app_env="development", dev_auth_bypass_secret="test-secret"))
    )
    t1 = {"Authorization": "Bearer test-secret"}
    t2 = {"Authorization": "Bearer test-secret:tenant2"}

    # 1. Create eligible tax case
    tc_id = client.post(
        "/api/v1/tax-cases",
        headers=t1,
        json={
            "financial_year": "TY-2026-27",
            "inputs": {"gross_salary": "1500000.00", "deduction_80c": "50000.00", "tds_paid": "100000.00"},
        },
    ).json()["id"]

    # 2. Engine-backed tax-saving scenarios
    rec = client.post(f"/api/v1/tax-cases/{tc_id}/recommendations", headers=t1)
    assert rec.status_code == 200
    codes = {s["scenario_code"] for s in rec.json()["scenarios"]}
    assert "OPT_REGIME_NEW" in codes
    assert "OLD_REGIME_80C_HEADROOM" in codes

    # 3. Compliance calendar tasks
    tasks = client.get("/api/v1/compliance/tasks", headers=t1).json()
    assert len(tasks) >= 4
    done = client.post(f"/api/v1/compliance/tasks/{tasks[0]['id']}/complete", headers=t1)
    assert done.status_code == 200 and done.json()["status"] == "completed"

    # 4. Return draft lifecycle: Create -> Export blocked before approval -> Validate -> Approve -> Export
    draft = client.post(
        "/api/v1/returns/drafts",
        headers=t1,
        json={"tax_case_id": tc_id, "regime": "new"},
    )
    assert draft.status_code == 201
    draft_id = draft.json()["id"]

    # Export before approval must fail (409)
    assert client.get(f"/api/v1/returns/drafts/{draft_id}/export", headers=t1).status_code == 409

    # Validate
    val = client.post(f"/api/v1/returns/drafts/{draft_id}/validate", headers=t1)
    assert val.status_code == 200 and val.json()["valid"] is True

    # Cross-tenant approval blocked (403)
    assert (
        client.post(
            f"/api/v1/returns/drafts/{draft_id}/approve",
            headers=t2,
            json={"confirm_reviewed_figures": True, "confirm_not_live_filing": True},
        ).status_code
        == 403
    )

    # Approve & export
    app_resp = client.post(
        f"/api/v1/returns/drafts/{draft_id}/approve",
        headers=t1,
        json={"confirm_reviewed_figures": True, "confirm_not_live_filing": True},
    )
    assert app_resp.status_code == 200 and app_resp.json()["approval_scope"] == "draft_export_only"

    exp = client.get(f"/api/v1/returns/drafts/{draft_id}/export", headers=t1)
    assert exp.status_code == 200
    assert exp.json()["live_filing_status"] == "DISABLED_IN_V1"

    # 5. Escalated case (NRI) must be blocked from ITR-1 draft creation
    nri_tc = client.post(
        "/api/v1/tax-cases",
        headers=t1,
        json={"financial_year": "TY-2026-27", "inputs": {"residency_status": "NRI", "gross_salary": "1500000.00"}},
    ).json()["id"]
    assert client.post("/api/v1/returns/drafts", headers=t1, json={"tax_case_id": nri_tc, "regime": "new"}).status_code == 400
