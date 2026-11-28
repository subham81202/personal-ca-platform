from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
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


class FinancialAccount(UUIDPrimaryKeyMixin, TimestampMixin, TenantOwnedMixin, Base):
    __tablename__ = "financial_accounts"
    __table_args__ = (
        tenant_parent_key("financial_accounts"),
    )

    provider: Mapped[str] = mapped_column(String(120), nullable=False)
    account_ref_token: Mapped[str] = mapped_column(String(255), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="INR")


class Category(UUIDPrimaryKeyMixin, TimestampMixin, TenantOwnedMixin, Base):
    __tablename__ = "categories"
    __table_args__ = (
        tenant_parent_key("categories"),
        UniqueConstraint("tenant_id", "name", name="uq_categories_tenant_name"),
    )

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    category_type: Mapped[str] = mapped_column(String(32), nullable=False)


class Transaction(UUIDPrimaryKeyMixin, TimestampMixin, TenantOwnedMixin, Base):
    __tablename__ = "transactions"
    __table_args__ = (
        tenant_parent_key("transactions"),
        tenant_reference("transactions", "account_id", "financial_accounts"),
        tenant_reference("transactions", "category_id", "categories"),
        UniqueConstraint(
            "tenant_id",
            "account_id",
            "source_ref",
            name="uq_transactions_tenant_account_source_ref",
        ),
    )

    account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(), ForeignKey("financial_accounts.id", ondelete="RESTRICT"), nullable=False
    )
    source_ref: Mapped[str] = mapped_column(String(128), nullable=False)
    amount: Mapped[Decimal] = mapped_column(MONEY_TYPE, nullable=False)
    transaction_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(), ForeignKey("categories.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="imported")


class Reconciliation(UUIDPrimaryKeyMixin, TimestampMixin, TenantOwnedMixin, Base):
    __tablename__ = "reconciliations"
    __table_args__ = (
        tenant_parent_key("reconciliations"),
        tenant_reference("reconciliations", "account_id", "financial_accounts"),
    )

    account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(), ForeignKey("financial_accounts.id", ondelete="RESTRICT"), nullable=False
    )
    period_start: Mapped[date] = mapped_column(Date, nullable=False)
    period_end: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TransactionMatch(UUIDPrimaryKeyMixin, TimestampMixin, TenantOwnedMixin, Base):
    __tablename__ = "transaction_matches"
    __table_args__ = (
        tenant_reference("transaction_matches", "reconciliation_id", "reconciliations"),
        tenant_reference("transaction_matches", "transaction_id", "transactions"),
    )

    reconciliation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(), ForeignKey("reconciliations.id", ondelete="CASCADE"), nullable=False
    )
    transaction_id: Mapped[uuid.UUID] = mapped_column(
        UUID(), ForeignKey("transactions.id", ondelete="CASCADE"), nullable=False
    )
    match_status: Mapped[str] = mapped_column(String(32), nullable=False, default="matched")
