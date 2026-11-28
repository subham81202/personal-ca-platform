from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.models.base import (
    MONEY_TYPE,
    Base,
    TenantOwnedMixin,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
    tenant_parent_key,
    tenant_reference,
)


class LegalSource(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "legal_sources"

    title: Mapped[str] = mapped_column(String(300), nullable=False)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    publication_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    effective_period: Mapped[str | None] = mapped_column(String(32), nullable=True)


class TaxRulePack(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "tax_rule_packs"
    __table_args__ = (
        UniqueConstraint("jurisdiction", "tax_year", "version", name="uq_rule_pack_version"),
    )

    jurisdiction: Mapped[str] = mapped_column(String(8), nullable=False, default="IN")
    statute_code: Mapped[str] = mapped_column(String(32), nullable=False, default="IT_ACT_2025")
    tax_year: Mapped[str] = mapped_column(String(16), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")
    checksum: Mapped[str] = mapped_column(String(64), nullable=False)


class TaxRule(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "tax_rules"

    rule_pack_id: Mapped[uuid.UUID] = mapped_column(
        UUID(), ForeignKey("tax_rule_packs.id", ondelete="CASCADE"), nullable=False
    )
    rule_code: Mapped[str] = mapped_column(String(64), nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    parameters: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)


class TaxCase(UUIDPrimaryKeyMixin, TimestampMixin, TenantOwnedMixin, Base):
    __tablename__ = "tax_cases"
    __table_args__ = (
        tenant_parent_key("tax_cases"),
        tenant_reference("tax_cases", "client_id", "client_profiles"),
    )

    client_id: Mapped[uuid.UUID] = mapped_column(
        UUID(), ForeignKey("client_profiles.id", ondelete="RESTRICT"), nullable=False
    )
    financial_year: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")
    current_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    inputs_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    source_document_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    salary_evidence_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    calculation_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)


class TaxCalculation(UUIDPrimaryKeyMixin, TimestampMixin, TenantOwnedMixin, Base):
    __tablename__ = "tax_calculations"
    __table_args__ = (
        tenant_reference("tax_calculations", "tax_case_id", "tax_cases"),
    )

    tax_case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(), ForeignKey("tax_cases.id", ondelete="RESTRICT"), nullable=False
    )
    rule_pack_id: Mapped[uuid.UUID] = mapped_column(
        UUID(), ForeignKey("tax_rule_packs.id", ondelete="RESTRICT"), nullable=False
    )
    rule_pack_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    input_snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    result_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)


class Recommendation(UUIDPrimaryKeyMixin, TimestampMixin, TenantOwnedMixin, Base):
    __tablename__ = "recommendations"
    __table_args__ = (
        tenant_reference("recommendations", "tax_case_id", "tax_cases"),
    )

    tax_case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(), ForeignKey("tax_cases.id", ondelete="CASCADE"), nullable=False
    )
    scenario_code: Mapped[str] = mapped_column(String(64), nullable=False)
    estimated_tax_delta: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    assumptions_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)


class EvidenceRequirement(UUIDPrimaryKeyMixin, TimestampMixin, TenantOwnedMixin, Base):
    __tablename__ = "evidence_requirements"
    __table_args__ = (
        tenant_reference("evidence_requirements", "tax_case_id", "tax_cases"),
    )

    tax_case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(), ForeignKey("tax_cases.id", ondelete="CASCADE"), nullable=False
    )
    requirement_code: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="missing")


class ReturnDraft(UUIDPrimaryKeyMixin, TimestampMixin, TenantOwnedMixin, Base):
    __tablename__ = "return_drafts"
    __table_args__ = (
        tenant_parent_key("return_drafts"),
        tenant_reference("return_drafts", "tax_case_id", "tax_cases"),
    )

    tax_case_id: Mapped[uuid.UUID] = mapped_column(
        UUID(), ForeignKey("tax_cases.id", ondelete="RESTRICT"), nullable=False
    )
    schema_version: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    form_type: Mapped[str] = mapped_column(String(32), nullable=False)
    regime: Mapped[str] = mapped_column(String(8), nullable=False)
    rule_pack_version: Mapped[str] = mapped_column(String(32), nullable=False)
    rule_pack_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    validation_errors: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    validation_warnings: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)


class ReturnApproval(UUIDPrimaryKeyMixin, TimestampMixin, TenantOwnedMixin, Base):
    __tablename__ = "return_approvals"
    __table_args__ = (
        tenant_reference("return_approvals", "return_draft_id", "return_drafts"),
        UniqueConstraint("tenant_id", "return_draft_id", name="uq_return_approval_draft"),
    )

    return_draft_id: Mapped[uuid.UUID] = mapped_column(
        UUID(), ForeignKey("return_drafts.id", ondelete="RESTRICT"), nullable=False
    )
    approved_by_user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    approved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    approval_scope: Mapped[str] = mapped_column(String(64), nullable=False, default="draft_export_only")
    # Legacy approvals have no digest; a newly reviewed draft is required for export.
    payload_checksum: Mapped[str | None] = mapped_column(String(64), nullable=True)


class FilingAttempt(UUIDPrimaryKeyMixin, TimestampMixin, TenantOwnedMixin, Base):
    __tablename__ = "filing_attempts"
    __table_args__ = (
        tenant_reference("filing_attempts", "return_draft_id", "return_drafts"),
    )

    return_draft_id: Mapped[uuid.UUID] = mapped_column(
        UUID(), ForeignKey("return_drafts.id", ondelete="RESTRICT"), nullable=False
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="disabled_in_v1")
