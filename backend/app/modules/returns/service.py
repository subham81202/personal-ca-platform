from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from app.db.workflow_repository import ReturnDraftRepository, WorkflowAuditLog

from fastapi import HTTPException, status
from pydantic import ValidationError

from app.core.audit import InMemoryAuditLog
from app.core.permissions import assert_tenant_access
from app.core.security import AuthenticatedPrincipal
from app.modules.returns.schemas import (
    ReturnDraftApproveRequest,
    ReturnDraftCreateRequest,
    ReturnDraftExportResponse,
    ReturnDraftResponse,
    ReviewDraftV1,
    ValidationResultResponse,
)
from app.modules.tax_engine.service import TaxCaseService


@dataclass
class _StoredDraft:
    id: str
    tenant_id: str
    tax_case_id: str
    form_type: str
    schema_version: str
    regime: str
    status: str
    rule_pack_version: str
    rule_pack_checksum: str
    payload_json: dict[str, Any]
    validation_errors: list[str] = field(default_factory=list)
    validation_warnings: list[str] = field(default_factory=list)
    approved_by_user_id: str | None = None
    approved_at: datetime | None = None
    approval_scope: str | None = None
    approval_payload_checksum: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


def draft_checksum(draft: _StoredDraft) -> str:
    snapshot = {
        "draft_id": draft.id, "tenant_id": draft.tenant_id,
        "payload": draft.payload_json, "schema_version": draft.schema_version,
        "form_type": draft.form_type, "regime": draft.regime,
        "rule_pack_version": draft.rule_pack_version,
        "rule_pack_checksum": draft.rule_pack_checksum, "tax_case_id": draft.tax_case_id,
    }
    return hashlib.sha256(json.dumps(
        snapshot, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
    ).encode()).hexdigest()


class ReturnDraftService:
    """Assisted ITR-1 draft preparation, schema validation, explicit approval, and export."""

    def __init__(
        self, tax_case_service: TaxCaseService, audit_log: InMemoryAuditLog | WorkflowAuditLog,
        repository: ReturnDraftRepository | None = None,
    ) -> None:
        self._repository = repository
        self._tax_cases = tax_case_service
        self._audit = audit_log
        self._drafts: dict[str, _StoredDraft] = {}

    def _to_response(self, d: _StoredDraft) -> ReturnDraftResponse:
        return ReturnDraftResponse(
            id=d.id,
            tenant_id=d.tenant_id,
            tax_case_id=d.tax_case_id,
            form_type=d.form_type,
            schema_version=d.schema_version,
            regime=d.regime,
            status=d.status,
            rule_pack_version=d.rule_pack_version,
            rule_pack_checksum=d.rule_pack_checksum,
            review_payload=d.payload_json,
            validation_errors=list(d.validation_errors),
            validation_warnings=list(d.validation_warnings),
            approved_by_user_id=d.approved_by_user_id,
            approved_at=d.approved_at,
            approval_scope=d.approval_scope,
            live_filing_enabled=False,
            created_at=d.created_at,
        )

    def create_draft(
        self, principal: AuthenticatedPrincipal, payload: ReturnDraftCreateRequest
    ) -> ReturnDraftResponse:
        report = self._tax_cases.calculate(principal, payload.tax_case_id, payload.regime)
        if report.escalation_required:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot generate ITR-1 draft for a case requiring CA escalation.",
            )

        draft_payload: dict[str, Any] = {
            "form_type": "ITR-1-SAHAJ-DRAFT",
            "tax_period": report.tax_period,
            "statute_code": report.statute_code,
            "selected_regime": report.regime,
            "rule_pack": {
                "version": report.rule_pack_version,
                "status": report.rule_pack_status,
                "checksum": report.rule_pack_checksum,
            },
            "part_b_gross_total_income": {
                "gross_salary": report.gross_salary,
                "standard_deduction": report.standard_deduction,
                "net_salary_income": report.net_salary_income,
                "house_property_income": report.house_property_income,
                "other_sources_income": report.other_sources_income,
                "gross_total_income": report.gross_total_income,
            },
            "part_c_deductions_and_taxable_income": {
                "chapter_via_deductions": report.chapter_via_deductions,
                "taxable_income_rounded": report.taxable_income_rounded,
            },
            "part_d_tax_computation": {
                "slab_tax": report.slab_tax,
                "rebate_amount": report.rebate_amount,
                "marginal_relief": report.marginal_relief,
                "health_education_cess": report.health_education_cess,
                "total_tax_liability": report.total_tax_liability,
                "total_tax_paid": report.total_tax_paid,
                "net_tax_payable": report.net_tax_payable,
                "refund_due": report.refund_due,
            },
            "evidence_gaps": report.evidence_gaps,
        }

        draft = _StoredDraft(
            id=str(uuid.uuid4()),
            tenant_id=principal.tenant_id,
            tax_case_id=payload.tax_case_id,
            form_type="ITR-1-SAHAJ-DRAFT",
            schema_version="ty2026_27_v1",
            regime=payload.regime,
            status="draft",
            rule_pack_version=report.rule_pack_version,
            rule_pack_checksum=report.rule_pack_checksum,
            payload_json=draft_payload,
            validation_warnings=list(report.warnings),
        )
        if self._repository is not None:
            self._repository.save(draft)
        else:
            self._drafts[draft.id] = draft
        self._audit.record(
            tenant_id=principal.tenant_id,
            actor_id=principal.user_id,
            action="return_draft.created",
            resource_type="return_draft",
            resource_id=draft.id,
            metadata={"tax_case_id": payload.tax_case_id, "regime": payload.regime},
        )
        return self._to_response(draft)

    def list_drafts(self, principal: AuthenticatedPrincipal) -> list[ReturnDraftResponse]:
        drafts = (self._repository.list() if self._repository is not None else
                  [d for d in self._drafts.values() if d.tenant_id == principal.tenant_id])
        drafts.sort(key=lambda d: d.created_at, reverse=True)
        return [self._to_response(d) for d in drafts]

    def validate_draft(
        self, principal: AuthenticatedPrincipal, draft_id: str
    ) -> ValidationResultResponse:
        draft = (self._repository.get(draft_id) if self._repository is not None
                 else self._drafts.get(draft_id))
        if draft is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Return draft not found")
        assert_tenant_access(principal, draft.tenant_id)

        if draft.status == "approved":
            self._assert_authorized(draft)
        if draft.status in {"validated", "approved"}:
            return ValidationResultResponse(
                draft_id=draft.id, valid=True, errors=[], warnings=list(draft.validation_warnings)
            )

        errors: list[str] = []
        warnings = list(draft.validation_warnings)
        try:
            reviewed = ReviewDraftV1.model_validate(draft.payload_json)
        except ValidationError as exc:
            errors.extend(
                f"Invalid draft field {'.'.join(map(str, issue['loc']))}"
                for issue in exc.errors()
            )
        else:
            if (
                reviewed.rule_pack.checksum != draft.rule_pack_checksum
                or reviewed.rule_pack.version != draft.rule_pack_version
                or reviewed.selected_regime != draft.regime
            ):
                errors.append("Draft rule pack or regime differs from the recorded calculation.")
        if draft.payload_json.get("evidence_gaps"):
            warnings.append("Verify supporting evidence documents before final filing.")

        draft.validation_errors = errors
        warnings = list(dict.fromkeys(warnings))
        draft.validation_warnings = warnings
        draft.status = "validated" if not errors else "validation_failed"
        if self._repository is not None:
            self._repository.save(draft)

        self._audit.record(
            tenant_id=principal.tenant_id,
            actor_id=principal.user_id,
            action="return_draft.validated",
            resource_type="return_draft",
            resource_id=draft.id,
            metadata={"valid": len(errors) == 0, "error_count": len(errors)},
        )
        return ValidationResultResponse(
            draft_id=draft.id, valid=len(errors) == 0, errors=errors, warnings=warnings
        )

    def approve_draft(
        self,
        principal: AuthenticatedPrincipal,
        draft_id: str,
        payload: ReturnDraftApproveRequest,
    ) -> ReturnDraftResponse:
        draft = (self._repository.get(draft_id) if self._repository is not None
                 else self._drafts.get(draft_id))
        if draft is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Return draft not found")
        assert_tenant_access(principal, draft.tenant_id)

        if draft.status not in {"validated", "approved"}:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Draft must pass schema validation before approval.",
            )
        if not (payload.confirm_reviewed_figures and payload.confirm_not_live_filing):
            raise HTTPException(
                status_code=422,
                detail="Explicit taxpayer confirmation of reviewed figures and draft-only scope is required.",
            )

        if draft.status == "approved":
            self._assert_authorized(draft)
            return self._to_response(draft)

        draft.approved_by_user_id = principal.user_id
        draft.approved_at = datetime.now(UTC)
        draft.approval_scope = "draft_export_only"
        draft.status = "approved"
        draft.approval_payload_checksum = draft_checksum(draft)
        if self._repository is not None:
            self._repository.approve(draft)

        self._audit.record(
            tenant_id=principal.tenant_id,
            actor_id=principal.user_id,
            action="return_draft.approved",
            resource_type="return_draft",
            resource_id=draft.id,
            metadata={"approval_scope": "draft_export_only"},
        )
        return self._to_response(draft)

    def export_draft(
        self, principal: AuthenticatedPrincipal, draft_id: str
    ) -> ReturnDraftExportResponse:
        draft = (self._repository.get(draft_id) if self._repository is not None
                 else self._drafts.get(draft_id))
        if draft is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Return draft not found")
        assert_tenant_access(principal, draft.tenant_id)

        self._assert_authorized(draft)

        self._audit.record(
            tenant_id=principal.tenant_id,
            actor_id=principal.user_id,
            action="return_draft.exported",
            resource_type="return_draft",
            resource_id=draft.id,
        )
        return ReturnDraftExportResponse(
            draft_id=draft.id,
            form_type=draft.form_type,
            schema_version=draft.schema_version,
            live_filing_status="DISABLED_IN_V1",
            disclaimer=(
                "DRAFT FOR TAXPAYER REVIEW ONLY. Not filed with the Income Tax Department. "
                "This platform is not a licensed Chartered Accountant or registered ERI."
            ),
            approval_record={
                "approved_by_user_id": draft.approved_by_user_id,
                "approved_at": draft.approved_at.isoformat(),
                "approval_scope": draft.approval_scope,
            },
            itr1_draft_payload=draft.payload_json,
        )

    @staticmethod
    def _assert_authorized(draft: _StoredDraft) -> None:
        if (draft.status != "approved" or not draft.approved_at
                or not draft.approved_by_user_id
                or draft.approval_scope != "draft_export_only"
                or draft.approval_payload_checksum != draft_checksum(draft)):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Explicit approval of this exact draft is required before export.",
            )

    def reset(self) -> None:
        self._drafts.clear()
