"""Enable PostgreSQL Row-Level Security (RLS) on all tenant tables and make audit_events append-only.

Revision ID: 0002_rls_and_audit_immutability
Revises: 0001_initial_schema
Create Date: 2026-11-23
"""

from __future__ import annotations

from alembic import op

revision = "0002_rls_and_audit_immutability"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None

TENANT_SCOPED_TABLES = [
    "tenant_memberships",
    "client_profiles",
    "consents",
    "tax_profiles",
    "financial_accounts",
    "categories",
    "transactions",
    "reconciliations",
    "transaction_matches",
    "documents",
    "document_versions",
    "extraction_jobs",
    "extracted_fields",
    "document_links",
    "tax_cases",
    "tax_calculations",
    "recommendations",
    "evidence_requirements",
    "return_drafts",
    "return_approvals",
    "filing_attempts",
    "audit_events",
    "background_jobs",
    "compliance_tasks",
    "notifications",
    "outbox_events",
]


def upgrade() -> None:
    for table in TENANT_SCOPED_TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY;")
        op.execute(
            f"""
            CREATE POLICY tenant_isolation_{table}
            ON {table}
            USING (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid)
            WITH CHECK (tenant_id = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid);
            """
        )

    # Append-only trigger for tamper-resistant audit_events
    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_audit_event_mutation()
        RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'audit_events is append-only; UPDATE and DELETE are prohibited';
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_audit_events_append_only
        BEFORE UPDATE OR DELETE ON audit_events
        FOR EACH ROW
        EXECUTE FUNCTION prevent_audit_event_mutation();
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_audit_events_append_only ON audit_events;")
    op.execute("DROP FUNCTION IF EXISTS prevent_audit_event_mutation();")
    for table in reversed(TENANT_SCOPED_TABLES):
        op.execute(f"DROP POLICY IF EXISTS tenant_isolation_{table} ON {table};")
        op.execute(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY;")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY;")
