from __future__ import annotations

import base64

from conftest import create_test_app as create_app
from fastapi.testclient import TestClient

from app.core.config import Settings


def test_end_to_end_vertical_slice_and_tenant_isolation() -> None:
    client = TestClient(
        create_app(Settings(app_env="development", dev_auth_bypass_secret="test-secret"))
    )
    t1 = {"Authorization": "Bearer test-secret"}
    t2 = {"Authorization": "Bearer test-secret:tenant2"}

    # 1. Upload synthetic Form 16
    form16 = (
        b"FORM NO. 16\nTAN of Deductor: BLRA12345B\nTax Year: 2026-27\n"
        b"Gross Salary: INR 15,00,000.00\nStandard Deduction: INR 75,000.00\n"
        b"Total TDS: INR 1,10,000.00\fSection 80C: INR 1,50,000.00\n"
        b"Section 80D: INR 25,000.00\nSavings Bank Interest: INR 12,400.00\n"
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

    # Attempting to create tax case from UNCONFIRMED document must fail (400)
    unconf_resp = client.post(
        "/api/v1/tax-cases",
        headers=t1,
        json={"financial_year": "TY-2026-27", "source_document_id": doc_id},
    )
    assert unconf_resp.status_code == 400

    # 2. Confirm extracted fields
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

    # 3. Create tax case from confirmed document & compare regimes
    tc_resp = client.post(
        "/api/v1/tax-cases",
        headers=t1,
        json={"financial_year": "TY-2026-27", "source_document_id": doc_id},
    )
    assert tc_resp.status_code == 201
    tc_id = tc_resp.json()["id"]

    comp = client.post(f"/api/v1/tax-cases/{tc_id}/compare-regimes", headers=t1)
    assert comp.status_code == 200
    body = comp.json()
    assert body["recommended_regime"] == "new"
    assert body["new_regime"]["rule_pack_status"] == "test-only"

    # 4. Cross-tenant isolation check
    assert client.get(f"/api/v1/tax-cases/{tc_id}", headers=t2).status_code == 403
    assert client.post(f"/api/v1/tax-cases/{tc_id}/compare-regimes", headers=t2).status_code == 403
