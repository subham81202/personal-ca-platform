"""Live schema checks. Set PCA_TEST_DATABASE_URL to a migrated, disposable PostgreSQL DB."""

import os
from datetime import date
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

from app.db.models import Category, FinancialAccount, Tenant, Transaction
from app.db.session import set_tenant_context


@pytest.fixture()
def db():
    url = os.getenv("PCA_TEST_DATABASE_URL")
    if not url:
        pytest.skip("PCA_TEST_DATABASE_URL required for live PostgreSQL checks")
    engine = create_engine(url)
    try:
        with engine.connect() as conn, conn.begin() as transaction:
            with Session(conn) as session:
                yield session
            transaction.rollback()
    finally:
        engine.dispose()


def test_migrated_ledger_round_trip_and_category_removal(db):
    tenant = Tenant(name="QA household")
    db.add(tenant)
    db.flush()
    set_tenant_context(db, str(tenant.id))
    account = FinancialAccount(
        tenant_id=tenant.id, provider="qa", account_ref_token="synthetic"
    )
    category = Category(tenant_id=tenant.id, name="Salary", category_type="income")
    db.add_all([account, category])
    db.flush()
    row = Transaction(
        tenant_id=tenant.id,
        account_id=account.id,
        category_id=category.id,
        source_ref="salary-1",
        amount=100,
        transaction_date=date(2026, 1, 1),
    )
    db.add(row)
    db.flush()
    db.delete(category)
    db.flush()
    db.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))
    db.refresh(row)
    assert row.category_id is None
    assert row.tenant_id == tenant.id
    assert row.amount == 100


def test_postgres_tenant_context_filters_synthetic_accounts(db):
    tenants = [Tenant(name="QA first"), Tenant(name="QA second")]
    db.add_all(tenants)
    db.flush()
    tenant_ids = [item.id for item in tenants]
    for tid in tenant_ids:
        set_tenant_context(db, str(tid))
        db.add(
            FinancialAccount(
                tenant_id=tid, provider="qa", account_ref_token="synthetic"
            )
        )
        db.flush()
    role = "qa_reader_" + uuid4().hex
    db.execute(text(f"CREATE ROLE {role} NOSUPERUSER NOBYPASSRLS"))
    db.execute(text(f"GRANT SELECT ON financial_accounts TO {role}"))
    db.execute(text(f"SET LOCAL ROLE {role}"))
    for tid in tenant_ids:
        set_tenant_context(db, str(tid))
        assert db.scalars(select(FinancialAccount.tenant_id)).all() == [tid]
