"""Persist tax inputs, draft review metadata and payload-bound approvals.

Revision ID: 0004_durable_tax_workflow
Revises: 0003_tenant_keys_indexes
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0004_durable_tax_workflow"
down_revision = "0003_tenant_keys_indexes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    for name, default in (
        ("inputs_json", "{}"),
        ("source_document_ids", "[]"),
        ("calculation_ids", "[]"),
    ):
        op.add_column(
            "tax_cases",
            sa.Column(
                name,
                postgresql.JSONB(),
                nullable=False,
                server_default=default,
            ),
        )
        op.alter_column("tax_cases", name, server_default=None)
    op.add_column(
        "tax_cases",
        sa.Column(
            "salary_evidence_confirmed",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.alter_column("tax_cases", "salary_evidence_confirmed", server_default=None)
    for name, size, expression in (
        ("form_type", 32, "payload_json->>'form_type'"),
        ("regime", 8, "payload_json->>'selected_regime'"),
        ("rule_pack_version", 32, "payload_json->'rule_pack'->>'version'"),
        ("rule_pack_checksum", 64, "payload_json->'rule_pack'->>'checksum'"),
    ):
        op.add_column("return_drafts", sa.Column(name, sa.String(size), nullable=True))
        op.execute(f"UPDATE return_drafts SET {name} = COALESCE({expression}, '')")
        op.alter_column("return_drafts", name, nullable=False)
    for name in ("validation_errors", "validation_warnings"):
        op.add_column(
            "return_drafts",
            sa.Column(
                name,
                postgresql.JSONB(),
                nullable=False,
                server_default="[]",
            ),
        )
        op.alter_column("return_drafts", name, server_default=None)
    # Never infer an authorization digest for a historical approval.
    op.add_column("return_approvals", sa.Column("payload_checksum", sa.String(64), nullable=True))
    op.create_unique_constraint(
        "uq_return_approval_draft",
        "return_approvals",
        ["tenant_id", "return_draft_id"],
    )
    op.execute("""
        CREATE FUNCTION prevent_return_approval_mutation() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'return_approvals is append-only';
        END;
        $$ LANGUAGE plpgsql;
    """)
    op.execute("""
        CREATE TRIGGER trg_return_approvals_append_only
        BEFORE UPDATE OR DELETE ON return_approvals FOR EACH ROW
        EXECUTE FUNCTION prevent_return_approval_mutation();
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER trg_return_approvals_append_only ON return_approvals")
    op.execute("DROP FUNCTION prevent_return_approval_mutation()")
    op.drop_constraint("uq_return_approval_draft", "return_approvals", type_="unique")
    op.drop_column("return_approvals", "payload_checksum")
    for name in (
        "validation_warnings",
        "validation_errors",
        "rule_pack_checksum",
        "rule_pack_version",
        "regime",
        "form_type",
    ):
        op.drop_column("return_drafts", name)
    for name in (
        "salary_evidence_confirmed",
        "calculation_ids",
        "source_document_ids",
        "inputs_json",
    ):
        op.drop_column("tax_cases", name)
