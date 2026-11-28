from __future__ import annotations

import base64

from conftest import create_test_app as create_app
from fastapi.testclient import TestClient

from app.core.config import Settings


def test_full_end_to_end_release_gate_journey() -> None:
    client = TestClient(
        create_app(Settings(app_env="development", dev_auth_bypass_secret="e2e-secret"))
    )
    t1 = {"Authorization": "Bearer e2e-secret"}
    t2 = {"Authorization": "Bearer e2e-secret:tenant2"}

    # 1. Security headers check on health & API
    h = client.get("/api/v1/health")
    assert h.status_code == 200
    assert h.headers["X-Content-Type-Options"] == "nosniff"
    assert h.headers["X-Frame-Options"] == "DENY"
    assert h.headers["Cache-Control"] == "no-store"

    # 2. Onboarding: profile + PAN masking + DPDP consent
    prof = client.patch(
        "/api/v1/profile", headers=t1, json={"display_name": "Rohan Verma", "pan": "ABCDE1234F"}
    )
    assert prof.status_code == 200 and prof.json()["pan_masked"] == "ABXXXXXX4F"
    consent = client.post(
        "/api/v1/consents",
        headers=t1,
        json={"purpose": "data_processing", "scope": "TY 2026-27 ITR-1 draft"},
    )
    assert consent.status_code == 201

    # 3. Accounting CSV import + cash flow
    csv_text = (
        "date,amount,description,source_ref,category\n"
        "2026-04-30,125000.00,SALARY APRIL,SAL-04,Salary Credit\n"
        "2026-05-15,-25000.00,HEALTH INS,INS-80D,Health Insurance (80D)\n"
    )
    imp = client.post(
        "/api/v1/imports",
        headers=t1,
        json={"account_id": "acc-e2e", "filename": "bank.csv", "csv_content": csv_text},
    )
    assert imp.status_code == 201 and imp.json()["imported_count"] == 2

    # 4. Document upload -> extract -> human confirmation
    form16 = (
        b"FORM NO. 16\nTAN of Deductor: BLRA12345B\nTax Year: 2026-27\n"
        b"Gross Salary: INR 15,00,000.00\nTotal TDS: INR 1,10,000.00\f"
        b"Section 80C: INR 1,50,000.00\nSection 80D: INR 25,000.00\n"
    )
    intent = client.post(
        "/api/v1/documents/upload-intents",
        headers=t1,
        json={
            "document_type": "form16",
            "filename": "form16.pdf",
            "content_type": "application/pdf",
            "file_size_bytes": len(form16),
        },
    ).json()
    doc_id = client.post(
        "/api/v1/documents",
        headers=t1,
        json={
            "document_id": intent["document_id"],
            "document_type": "form16",
            "object_key": intent["object_key"],
            "filename": "form16.pdf",
            "content_type": "application/pdf",
            "content_base64": base64.b64encode(form16).decode(),
        },
    ).json()["id"]
    client.post(f"/api/v1/documents/{doc_id}/extract", headers=t1)
    doc = client.get(f"/api/v1/documents/{doc_id}", headers=t1).json()
    client.post(
        f"/api/v1/documents/{doc_id}/fields/confirm",
        headers=t1,
        json={
            "fields": [
                {"field_id": f["id"], "confirmed_value": f["field_value"], "confirm": True}
                for f in doc["extracted_fields"]
            ]
        },
    )

    # 5. Deterministic Tax Case -> Regime Comparison -> Recommendations
    tc_id = client.post(
        "/api/v1/tax-cases",
        headers=t1,
        json={"financial_year": "TY-2026-27", "source_document_id": doc_id},
    ).json()["id"]
    comp = client.post(f"/api/v1/tax-cases/{tc_id}/compare-regimes", headers=t1).json()
    assert comp["recommended_regime"] == "new"
    recs = client.post(f"/api/v1/tax-cases/{tc_id}/recommendations", headers=t1).json()
    assert len(recs["scenarios"]) >= 1

    # 6. Grounded AI Assistant with tax-case context & PII redaction
    ai = client.post(
        "/api/v1/assistant/questions",
        headers=t1,
        json={"question": "My PAN is ABCDE1234F, am I eligible for ITR-1?", "tax_case_id": tc_id},
    ).json()
    assert ai["pii_redacted_before_model"] is True
    assert len(ai["citations"]) >= 1

    # 7. Return Draft: Create -> Validate -> Approve -> Export (Live Filing Disabled)
    draft_id = client.post(
        "/api/v1/returns/drafts", headers=t1, json={"tax_case_id": tc_id, "regime": "new"}
    ).json()["id"]
    assert client.post(f"/api/v1/returns/drafts/{draft_id}/validate", headers=t1).json()["valid"]
    assert client.post(
        f"/api/v1/returns/drafts/{draft_id}/approve",
        headers=t1,
        json={"confirm_reviewed_figures": True, "confirm_not_live_filing": True},
    ).status_code == 200
    exp = client.get(f"/api/v1/returns/drafts/{draft_id}/export", headers=t1).json()
    assert exp["live_filing_status"] == "DISABLED_IN_V1"

    # 8. Cross-tenant denial across end-to-end resources
    assert client.get(f"/api/v1/documents/{doc_id}", headers=t2).status_code == 403
    assert client.get(f"/api/v1/tax-cases/{tc_id}", headers=t2).status_code == 403
    assert client.get(f"/api/v1/returns/drafts/{draft_id}/export", headers=t2).status_code == 403


def test_rate_limiting_enforces_429() -> None:
    from app.core.config import get_settings

    rl_settings = Settings(app_env="development", dev_auth_bypass_secret="rl-secret")
    app = create_app(rl_settings, rate_limit_rpm=3)
    app.dependency_overrides[get_settings] = lambda: rl_settings
    client = TestClient(app)
    headers = {"Authorization": "Bearer rl-secret"}
    assert client.get("/api/v1/me", headers=headers).status_code == 200
    assert client.get("/api/v1/me", headers=headers).status_code == 200
    assert client.get("/api/v1/me", headers=headers).status_code == 200
    blocked = client.get("/api/v1/me", headers=headers)
    assert blocked.status_code == 429
    assert blocked.json()["code"] == "RATE_LIMIT_EXCEEDED"
