"""One tenant-scoped transaction for every tax/return workflow request."""

import uuid
from collections.abc import Generator

from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import AuthenticatedPrincipal, get_current_principal
from app.db.models import ClientProfile, Tenant, TenantMembership, User
from app.db.session import set_tenant_context


def get_workflow_db(
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    settings: Settings = Depends(get_settings),
) -> Generator[Session, None, None]:
    try:
        tenant_id = uuid.UUID(principal.tenant_id)
    except ValueError as exc:
        raise HTTPException(403, "Workspace has not been provisioned") from exc
    with request.app.state.workflow_sessions() as db, db.begin():
        set_tenant_context(db, principal.tenant_id)
        # Only the existing, explicitly configured development bypass can seed demo identities.
        token = request.headers.get("Authorization", "").removeprefix("Bearer ")
        if (
            settings.app_env == "development"
            and settings.dev_auth_bypass_secret
            and token
            in {settings.dev_auth_bypass_secret, settings.dev_auth_bypass_secret + ":tenant2"}
        ):
            db.execute(
                insert(Tenant)
                .values(id=tenant_id, name="Synthetic demo workspace")
                .on_conflict_do_nothing(index_elements=["id"])
            )
            user_id = uuid.UUID(principal.user_id)
            db.execute(
                insert(User)
                .values(
                    id=user_id,
                    identity_provider_id=principal.user_id,
                    email=principal.email,
                )
                .on_conflict_do_nothing(index_elements=["id"])
            )
            db.execute(
                insert(TenantMembership)
                .values(
                    tenant_id=tenant_id,
                    user_id=user_id,
                    role="taxpayer_owner",
                )
                .on_conflict_do_nothing(constraint="uq_tenant_memberships_pair")
            )
            db.execute(
                insert(ClientProfile)
                .values(
                    id=tenant_id,
                    tenant_id=tenant_id,
                    display_name="Synthetic taxpayer",
                )
                .on_conflict_do_nothing(index_elements=["id"])
            )
        user = db.scalar(
            select(User)
            .join(TenantMembership)
            .join(Tenant)
            .where(
                User.identity_provider_id == principal.user_id,
                User.status == "active",
                Tenant.id == tenant_id,
                Tenant.status == "active",
                TenantMembership.tenant_id == tenant_id,
                TenantMembership.role == "taxpayer_owner",
            )
        )
        if user is None:
            raise HTTPException(403, "Workspace membership has not been provisioned")
        db.info["actor_id"] = user.id
        db.info["tenant_id"] = tenant_id
        yield db
        # The function-scoped dependency commits before a successful response is sent.
