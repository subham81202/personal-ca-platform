from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.audit import InMemoryAuditLog
from app.core.config import get_settings
from app.core.crypto import FieldEncryptor
from app.core.security import AuthenticatedPrincipal, get_current_principal
from app.modules.identity.schemas import (
    ConsentCreateRequest,
    ConsentResponse,
    ProfileResponse,
    ProfileUpdateRequest,
)
from app.modules.identity.service import IdentityService

router = APIRouter(tags=["profile-and-consent"])

_settings = get_settings()
_audit_log = InMemoryAuditLog()
_encryptor = FieldEncryptor(
    key_secret=_settings.pii_encryption_key,
    blind_index_secret=_settings.pii_blind_index_secret,
    key_version=_settings.pii_encryption_key_version,
)
_identity_service = IdentityService(encryptor=_encryptor, audit_log=_audit_log)


def get_identity_service() -> IdentityService:
    return _identity_service


@router.get("/profile", response_model=ProfileResponse)
def read_profile(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: IdentityService = Depends(get_identity_service),
) -> ProfileResponse:
    return service.get_profile(principal)


@router.patch("/profile", response_model=ProfileResponse)
def patch_profile(
    payload: ProfileUpdateRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: IdentityService = Depends(get_identity_service),
) -> ProfileResponse:
    return service.update_profile(principal, payload)


@router.get("/consents", response_model=list[ConsentResponse])
def list_consents(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: IdentityService = Depends(get_identity_service),
) -> list[ConsentResponse]:
    return service.list_consents(principal)


@router.post("/consents", response_model=ConsentResponse, status_code=201)
def create_consent(
    payload: ConsentCreateRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: IdentityService = Depends(get_identity_service),
) -> ConsentResponse:
    return service.grant_consent(principal, payload)


@router.post("/consents/{consent_id}/revoke", response_model=ConsentResponse)
def revoke_consent(
    consent_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    service: IdentityService = Depends(get_identity_service),
) -> ConsentResponse:
    return service.revoke_consent(principal, consent_id)
