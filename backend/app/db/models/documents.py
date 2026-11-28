from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import Boolean, ForeignKey, Integer, Numeric, String, Text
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


class Document(UUIDPrimaryKeyMixin, TimestampMixin, TenantOwnedMixin, Base):
    __tablename__ = "documents"
    __table_args__ = (
        tenant_parent_key("documents"),
    )

    document_type: Mapped[str] = mapped_column(String(64), nullable=False)
    object_key: Mapped[str] = mapped_column(String(512), unique=True, nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="uploaded")


class DocumentVersion(UUIDPrimaryKeyMixin, TimestampMixin, TenantOwnedMixin, Base):
    __tablename__ = "document_versions"
    __table_args__ = (
        tenant_reference("document_versions", "document_id", "documents"),
    )

    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    object_key: Mapped[str] = mapped_column(String(512), nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False)


class ExtractionJob(UUIDPrimaryKeyMixin, TimestampMixin, TenantOwnedMixin, Base):
    __tablename__ = "extraction_jobs"
    __table_args__ = (
        tenant_reference("extraction_jobs", "document_id", "documents"),
    )

    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued")
    attempt_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)


class ExtractedField(UUIDPrimaryKeyMixin, TimestampMixin, TenantOwnedMixin, Base):
    __tablename__ = "extracted_fields"
    __table_args__ = (
        tenant_reference("extracted_fields", "document_id", "documents"),
    )

    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False
    )
    field_name: Mapped[str] = mapped_column(String(120), nullable=False)
    field_value: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[Decimal] = mapped_column(Numeric(5, 4), nullable=False)
    page_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    confirmed_by_user: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class DocumentLink(UUIDPrimaryKeyMixin, TimestampMixin, TenantOwnedMixin, Base):
    __tablename__ = "document_links"
    __table_args__ = (
        tenant_reference("document_links", "document_id", "documents"),
    )

    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(), ForeignKey("documents.id", ondelete="CASCADE"), nullable=False
    )
    target_type: Mapped[str] = mapped_column(String(64), nullable=False)
    target_id: Mapped[uuid.UUID] = mapped_column(UUID(), nullable=False)
