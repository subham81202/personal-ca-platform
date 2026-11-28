from __future__ import annotations

import uuid
from dataclasses import dataclass, replace
from datetime import UTC, datetime

from fastapi import HTTPException, status

from app.core.audit import InMemoryAuditLog
from app.core.crypto import FieldEncryptor, mask_pan, normalize_pan
from app.core.permissions import assert_tenant_access
from app.core.security import AuthenticatedPrincipal
from app.modules.identity.schemas import (
    ConsentCreateRequest,
    ConsentResponse,
    ProfileResponse,
    ProfileUpdateRequest,
)


@dataclass
class _StoredProfile:
    tenant_id: str
    display_name: str
    pan_ciphertext: str | None = None
    pan_blind_index: str | None = None
    pan_masked: str | None = None
    financial_year: str = "TY-2026-27"
    residency_status: str = "ROR"
    age_bracket: str = "under_60"


class IdentityService:
    """Tenant-scoped profile and DPDP consent service with append-only audit logging."""

    def __init__(self, encryptor: FieldEncryptor, audit_log: InMemoryAuditLog) -> None:
        self._encryptor = encryptor
        self._audit = audit_log
        self._profiles: dict[str, _StoredProfile] = {}
        self._consents: dict[str, ConsentResponse] = {}

    def get_profile(self, principal: AuthenticatedPrincipal) -> ProfileResponse:
        prof = self._profiles.get(principal.tenant_id)
        if prof is None:
            prof = _StoredProfile(
                tenant_id=principal.tenant_id,
                display_name=principal.email.split("@")[0] if "@" in principal.email else "Taxpayer",
            )
            self._profiles[principal.tenant_id] = prof
        return ProfileResponse(
            tenant_id=prof.tenant_id,
            display_name=prof.display_name,
            pan_masked=prof.pan_masked,
            financial_year=prof.financial_year,
            residency_status=prof.residency_status,
            age_bracket=prof.age_bracket,
        )

    def update_profile(
        self, principal: AuthenticatedPrincipal, payload: ProfileUpdateRequest
    ) -> ProfileResponse:
        current = self.get_profile(principal)
        prof = replace(self._profiles[current.tenant_id])
        updated_fields: list[str] = []

        if payload.display_name is not None:
            prof.display_name = payload.display_name
            updated_fields.append("display_name")
        if payload.financial_year is not None:
            prof.financial_year = payload.financial_year
            updated_fields.append("financial_year")
        if payload.residency_status is not None:
            prof.residency_status = payload.residency_status
            updated_fields.append("residency_status")
        if payload.age_bracket is not None:
            prof.age_bracket = payload.age_bracket
            updated_fields.append("age_bracket")
        if payload.pan is not None:
            try:
                normalized = normalize_pan(payload.pan)
            except ValueError as exc:
                raise HTTPException(
                    status_code=422,
                    detail="Invalid PAN format",
                ) from exc
            prof.pan_ciphertext = self._encryptor.encrypt_value(normalized)
            prof.pan_blind_index = self._encryptor.compute_pan_blind_index(
                principal.tenant_id, normalized
            )
            prof.pan_masked = mask_pan(normalized)
            updated_fields.append("pan")

        self._profiles[current.tenant_id] = prof
        self._audit.record(
            tenant_id=principal.tenant_id,
            actor_id=principal.user_id,
            action="profile.updated",
            resource_type="client_profile",
            resource_id=principal.tenant_id,
            metadata={"updated_fields": updated_fields},
        )
        return self.get_profile(principal)

    def list_consents(self, principal: AuthenticatedPrincipal) -> list[ConsentResponse]:
        return [c for c in self._consents.values() if c.tenant_id == principal.tenant_id]

    def grant_consent(
        self, principal: AuthenticatedPrincipal, payload: ConsentCreateRequest
    ) -> ConsentResponse:
        consent_id = str(uuid.uuid4())
        consent = ConsentResponse(
            id=consent_id,
            tenant_id=principal.tenant_id,
            purpose=payload.purpose,
            scope=payload.scope,
            notice_version=payload.notice_version,
            granted_at=datetime.now(UTC),
            revoked_at=None,
        )
        self._consents[consent_id] = consent
        self._audit.record(
            tenant_id=principal.tenant_id,
            actor_id=principal.user_id,
            action="consent.granted",
            resource_type="consent",
            resource_id=consent_id,
            metadata={"purpose": payload.purpose, "notice_version": payload.notice_version},
        )
        return consent

    def revoke_consent(
        self, principal: AuthenticatedPrincipal, consent_id: str
    ) -> ConsentResponse:
        existing = self._consents.get(consent_id)
        if existing is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Consent not found")
        assert_tenant_access(principal, existing.tenant_id)
        if existing.revoked_at is not None:
            return existing
        revoked = ConsentResponse(
            id=existing.id,
            tenant_id=existing.tenant_id,
            purpose=existing.purpose,
            scope=existing.scope,
            notice_version=existing.notice_version,
            granted_at=existing.granted_at,
            revoked_at=datetime.now(UTC),
        )
        self._consents[consent_id] = revoked
        self._audit.record(
            tenant_id=principal.tenant_id,
            actor_id=principal.user_id,
            action="consent.revoked",
            resource_type="consent",
            resource_id=consent_id,
            metadata={"purpose": existing.purpose},
        )
        return revoked
