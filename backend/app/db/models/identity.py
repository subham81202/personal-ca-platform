from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.models.base import (
    Base,
    TenantOwnedMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
    tenant_parent_key,
    tenant_reference,
)


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "users"

    identity_provider_id: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")


class Tenant(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "tenants"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")


class TenantMembership(UUIDPrimaryKeyMixin, TimestampMixin, TenantOwnedMixin, Base):
    __tablename__ = "tenant_memberships"
    __table_args__ = (UniqueConstraint("tenant_id", "user_id", name="uq_tenant_memberships_pair"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(64), nullable=False, default="taxpayer_owner")


class ClientProfile(UUIDPrimaryKeyMixin, TimestampMixin, TenantOwnedMixin, Base):
    """Taxpayer profile. PAN is encrypted and blind-indexed, never used as a primary key."""

    __tablename__ = "client_profiles"
    __table_args__ = (
        tenant_parent_key("client_profiles"),
    )

    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    pan_ciphertext: Mapped[str | None] = mapped_column(Text, nullable=True)
    pan_blind_index: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    pan_masked: Mapped[str | None] = mapped_column(String(16), nullable=True)


class Consent(UUIDPrimaryKeyMixin, TimestampMixin, TenantOwnedMixin, Base):
    __tablename__ = "consents"

    purpose: Mapped[str] = mapped_column(String(64), nullable=False)
    scope: Mapped[str] = mapped_column(String(255), nullable=False)
    notice_version: Mapped[str] = mapped_column(String(32), nullable=False, default="1.0")
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TaxProfile(UUIDPrimaryKeyMixin, TimestampMixin, TenantOwnedMixin, Base):
    __tablename__ = "tax_profiles"
    __table_args__ = (
        tenant_reference("tax_profiles", "client_id", "client_profiles"),
        UniqueConstraint("tenant_id", "client_id", "financial_year", name="uq_tax_profile_client_fy"),
    )

    client_id: Mapped[uuid.UUID] = mapped_column(
        UUID(), ForeignKey("client_profiles.id", ondelete="RESTRICT"), nullable=False
    )
    financial_year: Mapped[str] = mapped_column(String(16), nullable=False)
    residency_status: Mapped[str] = mapped_column(String(32), nullable=False, default="ROR")
    age_bracket: Mapped[str] = mapped_column(String(32), nullable=False, default="under_60")
