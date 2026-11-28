from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.db.workflow_repository import TaxCaseRepository, WorkflowAuditLog

from fastapi import HTTPException, status
from pydantic import ValidationError

from app.core.audit import InMemoryAuditLog
from app.core.permissions import assert_tenant_access
from app.core.security import AuthenticatedPrincipal
from app.modules.documents.service import DocumentService
from app.modules.tax_engine.engine import SALARY_EVIDENCE, calculate_tax_case, load_rule_pack
from app.modules.tax_engine.schemas import (
    EvidenceGapItem,
    RegimeComparisonResponse,
    TaxCalculationReport,
    TaxCaseCreateRequest,
    TaxCaseInputsUpdateRequest,
    TaxCaseResponse,
    TaxpayerInputs,
)


@dataclass
class _StoredTaxCase:
    id: str
    tenant_id: str
    financial_year: str
    status: str
    current_version: int
    inputs: TaxpayerInputs
    source_document_ids: list[str] = field(default_factory=list)
    salary_evidence_confirmed: bool = False
    calculation_ids: list[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))


def _serialize_inputs(inputs: TaxpayerInputs) -> dict[str, object]:
    raw = inputs.model_dump()
    return {k: (f"{v:.2f}" if isinstance(v, Decimal) else v) for k, v in raw.items()}


class TaxCaseService:
    """Tenant-scoped tax case management backed by the deterministic Python tax engine."""

    def __init__(
        self, document_service: DocumentService, audit_log: InMemoryAuditLog | WorkflowAuditLog,
        repository: TaxCaseRepository | None = None,
    ) -> None:
        self._repository = repository
        self._docs = document_service
        self._audit = audit_log
        self._cases: dict[str, _StoredTaxCase] = {}
        self._calculations: dict[str, tuple[str, TaxCalculationReport]] = {}

    def reset(self) -> None:
        self._cases.clear()
        self._calculations.clear()

    def _to_response(self, tc: _StoredTaxCase) -> TaxCaseResponse:
        return TaxCaseResponse(
            id=tc.id,
            tenant_id=tc.tenant_id,
            financial_year=tc.financial_year,
            status=tc.status,
            current_version=tc.current_version,
            source_document_ids=list(tc.source_document_ids),
            inputs=_serialize_inputs(tc.inputs),
            latest_calculation_ids=list(tc.calculation_ids[-4:]),
            created_at=tc.created_at,
            updated_at=tc.updated_at,
        )

    def create_case(
        self, principal: AuthenticatedPrincipal, payload: TaxCaseCreateRequest
    ) -> TaxCaseResponse:
        inputs_dict = payload.inputs.model_dump()
        source_docs: list[str] = []
        salary_evidence_confirmed = False

        # Vertical slice bridge: promote ONLY user-confirmed facts from Phase 5 document
        if payload.source_document_id:
            confirmed = self._docs.get_confirmed_facts(principal, payload.source_document_id)
            if confirmed.confirmed_count == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Document has no user-confirmed facts; confirm extracted fields first",
                )
            facts = confirmed.facts
            mapping = {
                "gross_salary": "gross_salary",
                "tds_deducted": "tds_paid",
                "deduction_80c": "deduction_80c",
                "deduction_80d": "deduction_80d",
                "savings_interest": "savings_interest",
            }
            if not mapping.keys() & facts.keys():
                raise HTTPException(400, "Confirm at least one monetary tax input before creating a case.")
            if "tax_period" in facts:
                period = str(facts["tax_period"]["value"]).strip().upper()
                if not re.fullmatch(r"(?:(?:FY|TY)[ -]?)?2026\s*[-–]\s*(?:20)?27", period):
                    raise HTTPException(422, "Confirmed document period differs from the case period.")
            for fact_key, input_key in mapping.items():
                if fact_key in facts:
                    inputs_dict[input_key] = facts[fact_key]["value"]
            salary_evidence_confirmed = (
                confirmed.document_type in {"form16", "salary_slip"} and "gross_salary" in facts
            )
            source_docs.append(payload.source_document_id)

        try:
            inputs = TaxpayerInputs.model_validate(inputs_dict)
        except ValidationError as exc:
            raise HTTPException(422, "Confirmed document values must be valid tax inputs.") from exc

        tc = _StoredTaxCase(
            id=str(uuid.uuid4()),
            tenant_id=principal.tenant_id,
            financial_year=payload.financial_year,
            status="draft",
            current_version=1,
            inputs=inputs,
            source_document_ids=source_docs,
            salary_evidence_confirmed=salary_evidence_confirmed,
        )
        if self._repository is not None:
            self._repository.save(tc)
        else:
            self._cases[tc.id] = tc
        self._audit.record(
            tenant_id=principal.tenant_id,
            actor_id=principal.user_id,
            action="tax_case.created",
            resource_type="tax_case",
            resource_id=tc.id,
            metadata={"financial_year": tc.financial_year, "source_doc_count": len(source_docs)},
        )
        return self._to_response(tc)

    def list_cases(self, principal: AuthenticatedPrincipal) -> list[TaxCaseResponse]:
        cases = (self._repository.list() if self._repository is not None else
                 [c for c in self._cases.values() if c.tenant_id == principal.tenant_id])
        cases.sort(key=lambda c: c.updated_at, reverse=True)
        return [self._to_response(c) for c in cases]

    def get_case(self, principal: AuthenticatedPrincipal, tax_case_id: str) -> TaxCaseResponse:
        tc = (self._repository.get(tax_case_id) if self._repository is not None
              else self._cases.get(tax_case_id))
        if tc is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tax case not found")
        assert_tenant_access(principal, tc.tenant_id)
        return self._to_response(tc)

    def update_inputs(
        self,
        principal: AuthenticatedPrincipal,
        tax_case_id: str,
        payload: TaxCaseInputsUpdateRequest,
    ) -> TaxCaseResponse:
        tc = (self._repository.get(tax_case_id) if self._repository is not None
              else self._cases.get(tax_case_id))
        if tc is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tax case not found")
        assert_tenant_access(principal, tc.tenant_id)
        updated = tc.inputs.model_copy(update=payload.inputs.model_dump(exclude_unset=True))
        if updated == tc.inputs:
            return self._to_response(tc)
        if updated.gross_salary != tc.inputs.gross_salary:
            tc.salary_evidence_confirmed = False
        tc.inputs = updated
        tc.status = "draft"
        tc.calculation_ids.clear()
        tc.current_version += 1
        tc.updated_at = datetime.now(UTC)
        if self._repository is not None:
            self._repository.save(tc)
        self._audit.record(
            tenant_id=principal.tenant_id,
            actor_id=principal.user_id,
            action="tax_case.inputs_updated",
            resource_type="tax_case",
            resource_id=tc.id,
            metadata={"version": tc.current_version},
        )
        return self._to_response(tc)

    def calculate(
        self, principal: AuthenticatedPrincipal, tax_case_id: str, regime: str
    ) -> TaxCalculationReport:
        tc = (self._repository.get(tax_case_id) if self._repository is not None
              else self._cases.get(tax_case_id))
        if tc is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tax case not found")
        assert_tenant_access(principal, tc.tenant_id)

        rule_pack, checksum = load_rule_pack()
        report = calculate_tax_case(
            tax_case_id=tc.id,
            inputs=tc.inputs,
            regime=regime,
            rule_pack=rule_pack,
            rule_pack_checksum=checksum,
        )
        if tc.salary_evidence_confirmed:
            report.evidence_gaps = [
                gap for gap in report.evidence_gaps if gap != SALARY_EVIDENCE
            ]
        if self._repository is not None:
            self._repository.save_calculation(report)
        else:
            self._calculations[report.calculation_id] = (principal.tenant_id, report)
        tc.calculation_ids.append(report.calculation_id)
        tc.status = "escalated" if report.escalation_required else "calculated"
        tc.updated_at = datetime.now(UTC)
        if self._repository is not None:
            self._repository.save(tc)

        self._audit.record(
            tenant_id=principal.tenant_id,
            actor_id=principal.user_id,
            action="tax_case.calculated",
            resource_type="tax_calculation",
            resource_id=report.calculation_id,
            metadata={
                "tax_case_id": tc.id,
                "regime": regime,
                "rule_pack_version": report.rule_pack_version,
                "escalation_required": report.escalation_required,
            },
        )
        return report

    def compare_regimes(
        self, principal: AuthenticatedPrincipal, tax_case_id: str
    ) -> RegimeComparisonResponse:
        new_report = self.calculate(principal, tax_case_id, "new")
        old_report = self.calculate(principal, tax_case_id, "old")

        if new_report.escalation_required or old_report.escalation_required:
            raise HTTPException(409, "This case needs professional review before comparing regimes.")

        new_tax = Decimal(new_report.total_tax_liability)
        old_tax = Decimal(old_report.total_tax_liability)

        if new_tax <= old_tax:
            recommended = "new"
            savings = old_tax - new_tax
            note = f"New Tax Regime saves ₹{savings:,.2f} compared to Old Tax Regime."
        else:
            recommended = "old"
            savings = new_tax - old_tax
            note = (
                f"Old Tax Regime saves ₹{savings:,.2f}, subject to maintaining supporting "
                "deduction proofs."
            )

        return RegimeComparisonResponse(
            tax_case_id=tax_case_id,
            recommended_regime=recommended,
            tax_savings_amount=f"{savings:.2f}",
            summary_note=note,
            new_regime=new_report,
            old_regime=old_report,
        )

    def list_evidence_gaps(
        self, principal: AuthenticatedPrincipal, tax_case_id: str
    ) -> list[EvidenceGapItem]:
        tc = (self._repository.get(tax_case_id) if self._repository is not None
              else self._cases.get(tax_case_id))
        if tc is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tax case not found")
        assert_tenant_access(principal, tc.tenant_id)

        gaps: list[EvidenceGapItem] = []
        inp = tc.inputs
        if inp.gross_salary > Decimal("0.00") and not tc.salary_evidence_confirmed:
            gaps.append(
                EvidenceGapItem(
                    code="FORM16_MISSING",
                    title="Form 16 (Part A & B)",
                    reason="Salary income declared without a linked confirmed Form 16 document.",
                    required_for_regime="both",
                )
            )
        if inp.deduction_80c > Decimal("0.00"):
            gaps.append(
                EvidenceGapItem(
                    code="PROOF_80C",
                    title="Section 80C Investment Proofs",
                    reason="Required to substantiate Old Regime 80C deductions (PPF/ELSS/LIC/EPF).",
                    required_for_regime="old",
                )
            )
        if inp.deduction_80d > Decimal("0.00"):
            gaps.append(
                EvidenceGapItem(
                    code="PROOF_80D",
                    title="Section 80D Health Insurance Receipt",
                    reason="Required to substantiate Old Regime medical insurance deduction.",
                    required_for_regime="old",
                )
            )
        if inp.self_occupied_home_loan_interest > Decimal("0.00"):
            gaps.append(
                EvidenceGapItem(
                    code="HOME_LOAN_CERT",
                    title="Lender Home Loan Interest Certificate",
                    reason="Required to claim self-occupied housing loan interest under Old Regime.",
                    required_for_regime="old",
                )
            )
        return gaps
