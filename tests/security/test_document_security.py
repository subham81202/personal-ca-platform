from __future__ import annotations

import base64

from conftest import create_test_app as create_app
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.modules.documents.scanner import EICAR_SIGNATURE


def _make_client() -> TestClient:
    return TestClient(
        create_app(Settings(app_env="development", dev_auth_bypass_secret="test-secret"))
    )


def test_malware_upload_rejected_and_arbitrary_object_key_blocked() -> None:
    client = _make_client()
    t1 = {"Authorization": "Bearer test-secret"}

    intent = client.post(
        "/api/v1/documents/upload-intents",
        headers=t1,
        json={
            "document_type": "form16",
            "filename": "form16.pdf",
            "content_type": "application/pdf",
            "file_size_bytes": 1024,
        },
    ).json()

    # Arbitrary path override must be rejected with 403
    bad_path = client.post(
        "/api/v1/documents",
        headers=t1,
        json={
            "document_id": intent["document_id"],
            "document_type": "form16",
            "object_key": "tenants/other-tenant/steal.pdf",
            "filename": "form16.pdf",
            "content_type": "application/pdf",
            "content_base64": base64.b64encode(b"hello").decode(),
        },
    )
    assert bad_path.status_code == 403

    # EICAR test signature must be rejected with 400
    mal = client.post(
        "/api/v1/documents",
        headers=t1,
        json={
            "document_id": intent["document_id"],
            "document_type": "form16",
            "object_key": intent["object_key"],
            "filename": "form16.pdf",
            "content_type": "application/pdf",
            "content_base64": base64.b64encode(EICAR_SIGNATURE).decode(),
        },
    )
    assert mal.status_code == 400


def test_document_extraction_human_confirmation_gate_and_tenant_isolation() -> None:
    client = _make_client()
    t1 = {"Authorization": "Bearer test-secret"}
    t2 = {"Authorization": "Bearer test-secret:tenant2"}

    sample_text = (
        b"FORM NO. 16\nTAN of Deductor: BLRA12345B\nTax Year: 2026-27\n"
        b"Gross Salary: INR 15,00,000.00\nStandard Deduction: INR 75,000.00\n"
        b"Total TDS: INR 1,10,000.00\fSection 80C: INR 1,50,000.00\n"
    )

    intent = client.post(
        "/api/v1/documents/upload-intents",
        headers=t1,
        json={
            "document_type": "form16",
            "filename": "synthetic_form16.pdf",
            "content_type": "application/pdf",
            "file_size_bytes": len(sample_text),
        },
    ).json()

    reg = client.post(
        "/api/v1/documents",
        headers=t1,
        json={
            "document_id": intent["document_id"],
            "document_type": "form16",
            "object_key": intent["object_key"],
            "filename": "synthetic_form16.pdf",
            "content_type": "application/pdf",
            "content_base64": base64.b64encode(sample_text).decode(),
        },
    )
    assert reg.status_code == 201
    doc_id = reg.json()["id"]

    job = client.post(f"/api/v1/documents/{doc_id}/extract", headers=t1)
    assert job.status_code == 202
    job_id = job.json()["job_id"]

    # Tenant 2 cannot access document, download URL, or job status
    assert client.get(f"/api/v1/documents/{doc_id}", headers=t2).status_code == 403
    assert client.get(f"/api/v1/documents/{doc_id}/download", headers=t2).status_code == 403
    assert client.get(f"/api/v1/jobs/{job_id}", headers=t2).status_code == 403

    # Before confirmation, 0 facts are promoted
    facts_before = client.get(f"/api/v1/documents/{doc_id}/confirmed-facts", headers=t1).json()
    assert facts_before["confirmed_count"] == 0

    # Confirm extracted fields -> facts promoted with page numbers
    doc = client.get(f"/api/v1/documents/{doc_id}", headers=t1).json()
    confirm_payload = {
        "fields": [
            {"field_id": f["id"], "confirmed_value": f["field_value"], "confirm": True}
            for f in doc["extracted_fields"]
        ]
    }
    conf = client.post(f"/api/v1/documents/{doc_id}/fields/confirm", headers=t1, json=confirm_payload)
    assert conf.status_code == 200
    assert conf.json()["status"] == "confirmed"

    facts_after = client.get(f"/api/v1/documents/{doc_id}/confirmed-facts", headers=t1).json()
    assert facts_after["confirmed_count"] == len(doc["extracted_fields"])
    assert facts_after["facts"]["gross_salary"]["value"] == "1500000.00"
    assert facts_after["facts"]["deduction_80c"]["page_number"] == 2
