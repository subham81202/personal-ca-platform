"""Align tenant relationships and indexes with the application schema."""

from alembic import op

revision = "0003_tenant_keys_indexes"
down_revision = "0002_rls_and_audit_immutability"
branch_labels = None
depends_on = None

INDEXES = [
    ("audit_events", "action"),
    ("audit_events", "occurred_at"),
    ("audit_events", "tenant_id"),
    ("background_jobs", "tenant_id"),
    ("categories", "tenant_id"),
    ("client_profiles", "pan_blind_index"),
    ("client_profiles", "tenant_id"),
    ("compliance_tasks", "due_date"),
    ("compliance_tasks", "tenant_id"),
    ("consents", "tenant_id"),
    ("document_links", "tenant_id"),
    ("document_versions", "tenant_id"),
    ("documents", "sha256_hash"),
    ("documents", "tenant_id"),
    ("evidence_requirements", "tenant_id"),
    ("extracted_fields", "tenant_id"),
    ("extraction_jobs", "tenant_id"),
    ("filing_attempts", "tenant_id"),
    ("financial_accounts", "tenant_id"),
    ("notifications", "tenant_id"),
    ("outbox_events", "tenant_id"),
    ("recommendations", "tenant_id"),
    ("reconciliations", "tenant_id"),
    ("return_approvals", "tenant_id"),
    ("return_drafts", "tenant_id"),
    ("tax_calculations", "tenant_id"),
    ("tax_cases", "tenant_id"),
    ("tax_profiles", "tenant_id"),
    ("tenant_memberships", "tenant_id"),
    ("tenant_memberships", "user_id"),
    ("transaction_matches", "tenant_id"),
    ("transactions", "tenant_id"),
    ("transactions", "transaction_date"),
]

REFERENCES = [
    ("document_links", "document_id", "documents"),
    ("document_versions", "document_id", "documents"),
    ("evidence_requirements", "tax_case_id", "tax_cases"),
    ("extracted_fields", "document_id", "documents"),
    ("extraction_jobs", "document_id", "documents"),
    ("filing_attempts", "return_draft_id", "return_drafts"),
    ("recommendations", "tax_case_id", "tax_cases"),
    ("reconciliations", "account_id", "financial_accounts"),
    ("return_approvals", "return_draft_id", "return_drafts"),
    ("return_drafts", "tax_case_id", "tax_cases"),
    ("tax_calculations", "tax_case_id", "tax_cases"),
    ("tax_cases", "client_id", "client_profiles"),
    ("tax_profiles", "client_id", "client_profiles"),
    ("transaction_matches", "reconciliation_id", "reconciliations"),
    ("transaction_matches", "transaction_id", "transactions"),
    ("transactions", "account_id", "financial_accounts"),
    ("transactions", "category_id", "categories"),
]


def upgrade() -> None:
    for table, column in INDEXES:
        op.create_index(f"ix_{table}_{column}", table, [column])
    for parent in sorted({parent for _, _, parent in REFERENCES}):
        op.create_unique_constraint(f"uq_{parent}_tenant_id_id", parent, ["tenant_id", "id"])
    for table, column, parent in REFERENCES:
        op.create_foreign_key(
            f"fk_{table}_{column}_tenant",
            table,
            parent,
            ["tenant_id", column],
            ["tenant_id", "id"],
            deferrable=True,
            initially="DEFERRED",
        )


def downgrade() -> None:
    for table, column, _ in reversed(REFERENCES):
        op.drop_constraint(f"fk_{table}_{column}_tenant", table, type_="foreignkey")
    for parent in sorted({parent for _, _, parent in REFERENCES}):
        op.drop_constraint(f"uq_{parent}_tenant_id_id", parent, type_="unique")
    for table, column in reversed(INDEXES):
        op.drop_index(f"ix_{table}_{column}", table_name=table)
