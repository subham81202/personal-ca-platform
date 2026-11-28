from __future__ import annotations

import pytest

from app.core.config import Settings
from app.core.logging import redact_sensitive_text
from app.core.permissions import assert_tenant_access
from app.core.security import AuthenticatedPrincipal


def test_settings_blocks_live_filing() -> None:
    with pytest.raises(ValueError, match="LIVE_FILING_ENABLED"):
        Settings(live_filing_enabled=True)


def test_settings_blocks_dev_bypass_in_production() -> None:
    with pytest.raises(ValueError, match="DEV_AUTH_BYPASS_SECRET"):
        Settings(app_env="production", dev_auth_bypass_secret="secret")


def test_log_redaction_masks_pan_and_aadhaar() -> None:
    raw = "User PAN ABCDE1234F and Aadhaar 2345 6789 0123 uploaded Form 16"
    redacted = redact_sensitive_text(raw)
    assert "ABCDE1234F" not in redacted
    assert "2345 6789 0123" not in redacted
    assert "[REDACTED_PAN]" in redacted
    assert "[REDACTED_AADHAAR]" in redacted


def test_tenant_isolation_denies_cross_tenant_access() -> None:
    principal = AuthenticatedPrincipal(
        user_id="u-1",
        tenant_id="tenant-a",
        email="user@example.invalid",
        roles=("taxpayer_owner",),
        mfa_verified=True,
    )
    assert_tenant_access(principal, "tenant-a")
    with pytest.raises(Exception) as exc_info:
        assert_tenant_access(principal, "tenant-b")
    assert getattr(exc_info.value, "status_code", None) == 403
