from __future__ import annotations

from fastapi import HTTPException, status

from app.core.security import AuthenticatedPrincipal


def assert_tenant_access(principal: AuthenticatedPrincipal, resource_tenant_id: str) -> None:
    """Enforce strict tenant isolation on every resource read or mutation."""
    if principal.tenant_id != resource_tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied for requested tenant resource",
        )


def assert_role(principal: AuthenticatedPrincipal, required_role: str) -> None:
    if required_role not in principal.roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Missing required role: {required_role}",
        )
