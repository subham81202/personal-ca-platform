from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.security import AuthenticatedPrincipal, get_current_principal

router = APIRouter(tags=["identity"])


@router.get("/me")
def get_me(
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
) -> dict[str, object]:
    return {
        "user_id": principal.user_id,
        "tenant_id": principal.tenant_id,
        "email": principal.email,
        "roles": list(principal.roles),
        "mfa_verified": principal.mfa_verified,
    }
