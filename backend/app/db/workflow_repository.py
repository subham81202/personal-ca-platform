"""Transactional repositories using the existing ORM, tenant keys and RLS context."""

import uuid
from datetime import UTC
from typing import Any, TypeVar

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.audit import sanitize_audit_metadata
from app.core.logging import request_id_ctx
from app.db.models import (
    AuditEvent,
    ClientProfile,
    ReturnApproval,
    ReturnDraft,
    TaxCalculation,
    TaxCase,
    TaxRulePack,
    User,
)
from app.modules.returns.service import _StoredDraft
from app.modules.tax_engine.schemas import TaxCalculationReport, TaxpayerInputs
from app.modules.tax_engine.service import _StoredTaxCase

Row = TypeVar("Row", TaxCase, ReturnDraft)


class WorkflowAuditLog:
    def __init__(self, db: Session) -> None:
        self.db = db

    def record(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        action: str,
        resource_type: str,
        resource_id: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self.db.add(
            AuditEvent(
                tenant_id=self.db.info["tenant_id"],
                actor_id=self.db.info["actor_id"],
                action=action,
                resource_type=resource_type,
                resource_id=resource_id,
                request_id=request_id_ctx.get(),
                metadata_json=sanitize_audit_metadata(metadata),
            )
        )
        self.db.flush()


class TenantRepository:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.tenant_id = db.info["tenant_id"]

    def get_row(self, model: type[Row], key: str) -> Row | None:
        try:
            parsed = uuid.UUID(key)
        except ValueError:
            return None
        # Explicit tenant filtering also protects deployments using a privileged migration role.
        return self.db.scalar(
            select(model)
            .where(
                model.id == parsed,
                model.tenant_id == self.tenant_id,
            )
            .with_for_update()
        )


class TaxCaseRepository(TenantRepository):
    @staticmethod
    def to_case(row: TaxCase) -> _StoredTaxCase:
        return _StoredTaxCase(
            id=str(row.id),
            tenant_id=str(row.tenant_id),
            financial_year=row.financial_year,
            status=row.status,
            current_version=row.current_version,
            inputs=TaxpayerInputs.model_validate(row.inputs_json),
            source_document_ids=list(row.source_document_ids),
            salary_evidence_confirmed=row.salary_evidence_confirmed,
            calculation_ids=list(row.calculation_ids),
            created_at=row.created_at,
            updated_at=row.updated_at,
        )

    def get(self, key: str) -> _StoredTaxCase | None:
        row = self.get_row(TaxCase, key)
        return self.to_case(row) if row else None

    def list(self) -> list[_StoredTaxCase]:
        return [
            self.to_case(row)
            for row in self.db.scalars(select(TaxCase).where(TaxCase.tenant_id == self.tenant_id))
        ]

    def save(self, case: _StoredTaxCase) -> None:
        row = self.get_row(TaxCase, case.id)
        if row is None:
            client_id = self.db.scalar(
                select(ClientProfile.id)
                .where(
                    ClientProfile.tenant_id == self.tenant_id,
                )
                .order_by(ClientProfile.created_at, ClientProfile.id)
                .limit(1)
            )
            if client_id is None:
                raise HTTPException(409, "Taxpayer profile has not been provisioned")
            row = TaxCase(
                id=uuid.UUID(case.id),
                tenant_id=self.tenant_id,
                client_id=client_id,
                financial_year=case.financial_year,
                created_at=case.created_at,
            )
            self.db.add(row)
        row.status = case.status
        row.current_version = case.current_version
        row.inputs_json = case.inputs.model_dump(mode="json")
        row.source_document_ids = list(case.source_document_ids)
        row.salary_evidence_confirmed = case.salary_evidence_confirmed
        row.calculation_ids = list(case.calculation_ids)
        row.updated_at = case.updated_at
        self.db.flush()

    def save_calculation(self, report: TaxCalculationReport) -> None:
        pack_key = {
            "jurisdiction": "IN",
            "tax_year": report.tax_period,
            "version": report.rule_pack_version,
        }
        self.db.execute(
            insert(TaxRulePack)
            .values(
                **pack_key,
                statute_code=report.statute_code,
                status=report.rule_pack_status,
                checksum=report.rule_pack_checksum,
            )
            .on_conflict_do_nothing(constraint="uq_rule_pack_version")
        )
        pack = self.db.scalar(select(TaxRulePack).filter_by(**pack_key))
        if pack.checksum != report.rule_pack_checksum:
            raise HTTPException(409, "Rule pack version checksum changed")
        self.db.add(
            TaxCalculation(
                id=uuid.UUID(report.calculation_id),
                tenant_id=self.tenant_id,
                tax_case_id=uuid.UUID(report.tax_case_id),
                rule_pack_id=pack.id,
                rule_pack_checksum=report.rule_pack_checksum,
                input_snapshot=report.input_snapshot.model_dump(mode="json"),
                result_json=report.model_dump(mode="json"),
            )
        )
        self.db.flush()


class ReturnDraftRepository(TenantRepository):
    def to_draft(self, row: ReturnDraft) -> _StoredDraft:
        approval = self.db.scalar(
            select(ReturnApproval).where(
                ReturnApproval.tenant_id == self.tenant_id,
                ReturnApproval.return_draft_id == row.id,
            )
        )
        approver = self.db.get(User, approval.approved_by_user_id) if approval else None
        return _StoredDraft(
            id=str(row.id),
            tenant_id=str(row.tenant_id),
            tax_case_id=str(row.tax_case_id),
            form_type=row.form_type,
            schema_version=row.schema_version,
            regime=row.regime,
            status=row.status,
            rule_pack_version=row.rule_pack_version,
            rule_pack_checksum=row.rule_pack_checksum,
            payload_json=row.payload_json,
            validation_errors=list(row.validation_errors),
            validation_warnings=list(row.validation_warnings),
            created_at=row.created_at,
            approved_by_user_id=approver.identity_provider_id if approver else None,
            approved_at=approval.approved_at.astimezone(UTC) if approval else None,
            approval_scope=approval.approval_scope if approval else None,
            approval_payload_checksum=approval.payload_checksum if approval else None,
        )

    def get(self, key: str) -> _StoredDraft | None:
        row = self.get_row(ReturnDraft, key)
        return self.to_draft(row) if row else None

    def list(self) -> list[_StoredDraft]:
        return [
            self.to_draft(row)
            for row in self.db.scalars(
                select(ReturnDraft).where(ReturnDraft.tenant_id == self.tenant_id)
            )
        ]

    def save(self, draft: _StoredDraft) -> None:
        row = self.get_row(ReturnDraft, draft.id)
        if row is None:
            row = ReturnDraft(
                id=uuid.UUID(draft.id),
                tenant_id=self.tenant_id,
                tax_case_id=uuid.UUID(draft.tax_case_id),
                schema_version=draft.schema_version,
                form_type=draft.form_type,
                regime=draft.regime,
                rule_pack_version=draft.rule_pack_version,
                rule_pack_checksum=draft.rule_pack_checksum,
                payload_json=draft.payload_json,
                created_at=draft.created_at,
            )
            self.db.add(row)
        row.status = draft.status
        row.validation_errors = list(draft.validation_errors)
        row.validation_warnings = list(draft.validation_warnings)
        self.db.flush()

    def approve(self, draft: _StoredDraft) -> None:
        # Caller holds the draft row lock. Approval, state and audit commit together.
        self.db.add(
            ReturnApproval(
                tenant_id=self.tenant_id,
                return_draft_id=uuid.UUID(draft.id),
                approved_by_user_id=self.db.info["actor_id"],
                approved_at=draft.approved_at,
                approval_scope=draft.approval_scope,
                payload_checksum=draft.approval_payload_checksum,
            )
        )
        self.save(draft)
