from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated, Any, Protocol

from fastapi import Depends, HTTPException, Request, status

from app.core.config import Settings, get_settings


@dataclass(frozen=True)
class AuthenticatedPrincipal:
    """Verified identity context derived strictly from OIDC JWT claims."""

    user_id: str
    tenant_id: str
    email: str
    roles: tuple[str, ...]
    mfa_verified: bool


class TokenVerifier(Protocol):
    def verify_bearer_token(self, token: str) -> AuthenticatedPrincipal: ...


class ManagedOIDCVerifier:
    """Verifies short-lived JWTs issued by the managed OIDC provider via JWKS."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _verify_dev_token(self, token: str) -> AuthenticatedPrincipal | None:
        if self._settings.app_env != "development" or not self._settings.dev_auth_bypass_secret:
            return None
        base = self._settings.dev_auth_bypass_secret
        if token == base:
            return AuthenticatedPrincipal(
                user_id="00000000-0000-0000-0000-000000000001",
                tenant_id="00000000-0000-0000-0000-000000000101",
                email="dev.taxpayer@example.invalid",
                roles=("taxpayer_owner",),
                mfa_verified=True,
            )
        if token == f"{base}:tenant2":
            return AuthenticatedPrincipal(
                user_id="00000000-0000-0000-0000-000000000002",
                tenant_id="00000000-0000-0000-0000-000000000102",
                email="dev.taxpayer2@example.invalid",
                roles=("taxpayer_owner",),
                mfa_verified=True,
            )
        return None

    def _parse_claims(self, claims: dict[str, Any]) -> AuthenticatedPrincipal:
        user_id = claims.get("sub")
        tenant_id = claims.get("tenant_id")
        email = str(claims.get("email") or "")
        if (
            not isinstance(user_id, str)
            or not user_id.strip()
            or not isinstance(tenant_id, str)
            or not tenant_id.strip()
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token missing required subject or tenant claim",
            )
        raw_roles = claims.get("roles")
        if not isinstance(raw_roles, list) or "taxpayer_owner" not in raw_roles:
            raise HTTPException(status_code=403, detail="Taxpayer workspace owner role required")
        roles = tuple(role for role in raw_roles if isinstance(role, str))
        amr = claims.get("amr")
        mfa_verified = claims.get("mfa_verified") is True or (
            isinstance(amr, list)
            and (
                "mfa" in amr
                or (
                    "pwd" in amr
                    and any(
                        factor in amr for factor in ("otp", "totp", "hwk", "swk", "webauthn", "sms")
                    )
                )
            )
        )
        return AuthenticatedPrincipal(
            user_id=user_id,
            tenant_id=tenant_id,
            email=email,
            roles=roles,
            mfa_verified=mfa_verified,
        )

    def verify_bearer_token(self, token: str) -> AuthenticatedPrincipal:
        dev_principal = self._verify_dev_token(token)
        if dev_principal is not None:
            return dev_principal

        try:
            import jwt
            from jwt import PyJWKClient
        except ImportError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="OIDC verification library unavailable",
            ) from exc

        try:
            jwks_client = PyJWKClient(self._settings.oidc_jwks_url)
            signing_key = jwks_client.get_signing_key_from_jwt(token)
            claims = jwt.decode(
                token,
                signing_key.key,
                algorithms=["RS256", "ES256"],
                audience=self._settings.oidc_audience,
                issuer=self._settings.oidc_issuer,
                options={"require": ["exp", "iss", "aud", "sub"]},
            )
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired OIDC token",
            ) from exc

        return self._parse_claims(claims)


def get_current_principal(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthenticatedPrincipal:
    """Deny-by-default authentication dependency. Never trusts tenant_id from request body."""
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token",
        )
    token = auth_header.removeprefix("Bearer ").strip()
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Empty bearer token",
        )

    verifier = ManagedOIDCVerifier(settings)
    principal = verifier.verify_bearer_token(token)

    if settings.oidc_require_mfa and not principal.mfa_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Multi-factor authentication is required",
        )
    return principal
