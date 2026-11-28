from __future__ import annotations

import pytest
from conftest import create_test_app as create_app
from fastapi.testclient import TestClient

from app.core.audit import sanitize_audit_metadata
from app.core.config import Settings
from app.core.crypto import FieldEncryptor
from app.integrations.storage import PrivateObjectStorage


def _make_client() -> TestClient:
    settings = Settings(
        app_env="development",
        dev_auth_bypass_secret="test-secret",
        oidc_require_mfa=True,
    )
    app = create_app(settings=settings)
    return TestClient(app)


def test_unauthenticated_profile_denied() -> None:
    client = _make_client()
    resp = client.get("/api/v1/profile")
    assert resp.status_code == 401


def test_cross_tenant_consent_revocation_denied() -> None:
    client = _make_client()
    t1_headers = {"Authorization": "Bearer test-secret"}
    t2_headers = {"Authorization": "Bearer test-secret:tenant2"}

    create_resp = client.post(
        "/api/v1/consents",
        headers=t1_headers,
        json={"purpose": "data_processing", "scope": "ITR-1 preparation", "notice_version": "1.0"},
    )
    assert create_resp.status_code == 201
    consent_id = create_resp.json()["id"]

    # Tenant 2 must not be able to revoke Tenant 1's consent
    cross_resp = client.post(f"/api/v1/consents/{consent_id}/revoke", headers=t2_headers)
    assert cross_resp.status_code == 403

    # Tenant 1 can revoke their own consent
    own_resp = client.post(f"/api/v1/consents/{consent_id}/revoke", headers=t1_headers)
    assert own_resp.status_code == 200
    assert own_resp.json()["revoked_at"] is not None


def test_profile_pan_is_masked_and_never_returned_plaintext() -> None:
    client = _make_client()
    headers = {"Authorization": "Bearer test-secret"}
    resp = client.patch(
        "/api/v1/profile",
        headers=headers,
        json={"display_name": "Asha Sharma", "pan": "ABCDE1234F"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["pan_masked"] == "ABXXXXXX4F"
    assert "ABCDE1234F" not in str(body)


def test_pan_encryption_and_tenant_scoped_blind_index() -> None:
    enc = FieldEncryptor("key-a", "blind-b", key_version="v1")
    ct = enc.encrypt_value("ABCDE1234F")
    assert ct.startswith("v1:")
    assert "ABCDE1234F" not in ct
    assert enc.decrypt_value(ct) == "ABCDE1234F"

    idx1 = enc.compute_pan_blind_index("tenant-1", "abcde1234f")
    idx2 = enc.compute_pan_blind_index("tenant-2", "ABCDE1234F")
    assert idx1 != idx2


def test_audit_metadata_strips_sensitive_keys_and_redacts_ids() -> None:
    cleaned = sanitize_audit_metadata(
        {"pan": "ABCDE1234F", "note": "Uploaded Form 16 for ABCDE1234F"}
    )
    assert cleaned["pan"] == "[STRIPPED_SENSITIVE_FIELD]"
    assert "ABCDE1234F" not in cleaned["note"]


def test_storage_rejects_path_traversal_and_cross_tenant_downloads() -> None:
    storage = PrivateObjectStorage(endpoint_url="http://minio:9000", bucket_name="docs")
    with pytest.raises(ValueError):
        storage.create_upload_intent("t1", "d1", "application/pdf", "../evil.pdf")
    intent = storage.create_upload_intent("t1", "d1", "application/pdf", "form16.pdf")
    assert intent.object_key.startswith("tenants/t1/documents/d1/")
    with pytest.raises(PermissionError):
        storage.create_download_url("t2", intent.object_key)
