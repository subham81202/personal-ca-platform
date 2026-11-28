from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field

SupportedTaxPeriod = Literal["TY-2026-27", "FY-2026-27"]
Money = Annotated[Decimal, Field(ge=0, max_digits=18, decimal_places=2)]


class TaxpayerInputs(BaseModel):
    residency_status: str = Field(default="ROR", pattern=r"^(ROR|RNOR|NRI)$")
    age_bracket: str = Field(
        default="under_60", pattern=r"^(under_60|senior_60_79|super_senior_80_plus)$"
    )
    gross_salary: Money = Decimal("0.00")
    savings_interest: Money = Decimal("0.00")
    fd_and_other_interest: Money = Decimal("0.00")
    dividend_income: Money = Decimal("0.00")
    self_occupied_home_loan_interest: Money = Decimal("0.00")
    deduction_80c: Money = Decimal("0.00")
    deduction_80d: Money = Decimal("0.00")
    tds_paid: Money = Decimal("0.00")
    advance_and_self_assessment_tax: Money = Decimal("0.00")
    agricultural_income: Money = Decimal("0.00")
    house_property_count: int = Field(default=0, ge=0)
    has_capital_gains: bool = False
    has_business_income: bool = False
    is_company_director: bool = False
    has_foreign_assets: bool = False
    has_vda_crypto: bool = False


class TaxCaseCreateRequest(BaseModel):
    financial_year: SupportedTaxPeriod = "TY-2026-27"
    source_document_id: str | None = None
    inputs: TaxpayerInputs = Field(default_factory=TaxpayerInputs)


class TaxCaseInputsUpdateRequest(BaseModel):
    inputs: TaxpayerInputs


class CalculateRequest(BaseModel):
    regime: str = Field(default="new", pattern=r"^(new|old)$")


class SlabBreakdownItem(BaseModel):
    slab_label: str
    taxable_amount: str
    rate_percent: str
    tax_amount: str


class TaxCalculationReport(BaseModel):
    calculation_id: str
    input_snapshot: TaxpayerInputs
    tax_case_id: str
    regime: str
    regime_label: str
    tax_period: str
    statute_code: str
    rule_pack_version: str
    rule_pack_status: str
    rule_pack_checksum: str
    escalation_required: bool
    escalation_reasons: list[str]
    gross_salary: str
    standard_deduction: str
    net_salary_income: str
    house_property_income: str
    other_sources_income: str
    gross_total_income: str
    chapter_via_deductions: str
    taxable_income_rounded: str
    slab_breakdown: list[SlabBreakdownItem]
    slab_tax: str
    rebate_amount: str
    marginal_relief: str
    tax_after_rebate: str
    health_education_cess: str
    total_tax_liability: str
    total_tax_paid: str
    net_tax_payable: str
    refund_due: str
    assumptions: list[str]
    warnings: list[str]
    evidence_gaps: list[str]
    computed_at: datetime


class RegimeComparisonResponse(BaseModel):
    tax_case_id: str
    recommended_regime: str
    tax_savings_amount: str
    summary_note: str
    new_regime: TaxCalculationReport
    old_regime: TaxCalculationReport


class EvidenceGapItem(BaseModel):
    code: str
    title: str
    reason: str
    required_for_regime: str


class TaxCaseResponse(BaseModel):
    id: str
    tenant_id: str
    financial_year: str
    status: str
    current_version: int
    source_document_ids: list[str]
    inputs: dict[str, object]
    latest_calculation_ids: list[str]
    created_at: datetime
    updated_at: datetime
