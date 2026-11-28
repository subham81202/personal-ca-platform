import base64

import pytest
from conftest import create_test_app as create_app
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.security import ManagedOIDCVerifier


@pytest.fixture
def api():
    settings = Settings(app_env="development", dev_auth_bypass_secret="qa-only")
    with TestClient(create_app(settings), headers={"Authorization": "Bearer qa-only"}) as client:
        yield client


def test_mixed_import_preserves_valid_rows_and_reports_bad_values(api):
    content = (
        "\ufeffdate,amount,description\n"
        '2026-04-01,"1,23,456.75",Deposit\n'
        '2026-04-01,"1,23,456.75",Deposit\n'
        '2026-04-01,"2,34",Expense\n'
        "2026-04-01,1E80,Expense\n"
        "2026-04-01,1.234,Expense\n"
        "2026-04-01,1,234,Expense\n"
    )
    payload = {"csv_content": content, "account_id": "qa"}
    job = api.post("/api/v1/imports", json=payload).json()
    assert job["imported_count"] == 2
    assert [error["row_number"] for error in job["errors"]] == [4, 5, 6, 7]
    assert api.post("/api/v1/imports", json=payload).json()["duplicate_count"] == 2
    assert api.get("/api/v1/reports/cashflow").json()["total_inflow"] == "246913.50"
    assert (
        api.get("/api/v1/reports/cashflow?date_from=2027-01-01&date_to=2026-01-01").status_code
        == 422
    )


def test_transaction_and_profile_updates_are_atomic(api):
    payload = {"csv_content": "date,amount,description\n2026-04-01,2,Original", "account_id": "qa"}
    api.post("/api/v1/imports", json=payload).raise_for_status()
    before = api.get("/api/v1/transactions").json()["items"][0]
    patch = {"description": "Changed", "category_id": "unknown", "status": "reviewed"}
    assert api.patch("/api/v1/transactions/" + before["id"], json=patch).status_code == 404
    assert api.get("/api/v1/transactions").json()["items"][0] == before

    profile = api.get("/api/v1/profile").json()
    assert (
        api.patch(
            "/api/v1/profile", json={"age_bracket": "senior_60_79", "pan": "1234567890"}
        ).status_code
        == 422
    )
    assert api.get("/api/v1/profile").json() == profile


def test_document_retry_and_field_review_lifecycle(api):
    sample = b"Gross Salary: 1350\nTotal TDS: 12"
    metadata = {"document_type": "form16", "content_type": "text/plain", "filename": "pay.txt"}
    intent = api.post(
        "/api/v1/documents/upload-intents", json={**metadata, "file_size_bytes": len(sample)}
    ).json()
    payload = {
        **metadata,
        "document_id": intent["document_id"],
        "object_key": intent["object_key"],
        "content_base64": base64.b64encode(sample).decode(),
    }
    for changes in (
        {"filename": "other.txt"},
        {"content_base64": None},
        {"content_base64": "%%%"},
        {"content_base64": "YQ=="},
    ):
        assert api.post("/api/v1/documents", json={**payload, **changes}).status_code == 422
    doc = api.post("/api/v1/documents", json=payload).json()
    url = "/api/v1/documents/" + doc["id"]
    job = api.post(url + "/extract").json()
    fields = api.get(url).json()["extracted_fields"]
    confirm = [{"field_id": f["id"], "confirm": True} for f in fields]
    assert (
        api.post(
            url + "/fields/confirm", json={"fields": [confirm[0], {"field_id": "missing"}]}
        ).status_code
        == 404
    )
    assert (
        api.post(
            url + "/fields/confirm",
            json={"fields": [confirm[0], {**confirm[1], "confirmed_value": "NaN"}]},
        ).status_code
        == 422
    )
    assert api.get(url + "/confirmed-facts").json()["confirmed_count"] == 0
    reviewed = api.post(url + "/fields/confirm", json={"fields": confirm}).json()
    assert reviewed["status"] == "confirmed"
    assert api.post("/api/v1/documents", json=payload).json() == reviewed
    assert api.post(url + "/extract").json()["job_id"] == job["job_id"]
    changed = base64.b64encode(sample.replace(b"12", b"13")).decode()
    assert (
        api.post("/api/v1/documents", json={**payload, "content_base64": changed}).status_code
        == 409
    )
    assert api.get(url + "/confirmed-facts").json()["confirmed_count"] == 2
    revoked = api.post(
        url + "/fields/confirm", json={"fields": [{**confirm[0], "confirm": False}]}
    ).json()
    assert revoked["status"] == "awaiting_confirmation"
    assert api.get(url + "/confirmed-facts").json()["pending_count"] == 1


def test_oidc_claims_require_owner_and_multiple_factors():
    verifier = ManagedOIDCVerifier(Settings())
    claims = {"sub": "qa", "tenant_id": "workspace", "amr": ["otp"]}
    with pytest.raises(HTTPException) as denied:
        verifier._parse_claims(claims)
    assert denied.value.status_code == 403
    claims["roles"] = ["taxpayer_owner"]
    assert not verifier._parse_claims(claims).mfa_verified
    for amr in (["mfa"], ["pwd", "otp"]):
        assert verifier._parse_claims({**claims, "amr": amr}).mfa_verified


def test_extract_real_pdf_text_and_skip_raster_bytes():
    from io import BytesIO

    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    from app.modules.documents.extractor import extract_document_fields

    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    page = writer.add_blank_page(width=200, height=200)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
    )
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 12 Tf 12 40 Td (Gross Salary: 4000.25) Tj ET")
    page[NameObject("/Contents")] = stream
    output = BytesIO()
    writer.write(output)
    _kind, fields, warnings = extract_document_fields(
        output.getvalue(), "application/pdf", "form16"
    )
    assert [(f.field_value, f.page_number) for f in fields] == [("4000.25", 2)]
    assert warnings == []
    _, raster_fields, warnings = extract_document_fields(
        b"Gross Salary: 3000", "image/png", "form16"
    )
    assert not raster_fields
    assert warnings
