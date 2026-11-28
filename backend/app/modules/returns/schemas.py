from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field

Amount = Annotated[str, Field(pattern=r"^[0-9]+\.[0-9]{2}$")]
SignedAmount = Annotated[str, Field(pattern=r"^-?[0-9]+\.[0-9]{2}$")]


class DraftIncome(BaseModel):
    gross_salary: Amount
    standard_deduction: Amount
    net_salary_income: Amount
    house_property_income: SignedAmount
    other_sources_income: Amount
    gross_total_income: Amount


class DraftDeductions(BaseModel):
    chapter_via_deductions: Amount
    taxable_income_rounded: Amount


class DraftTax(BaseModel):
    slab_tax: Amount
    rebate_amount: Amount
    marginal_relief: Amount
    health_education_cess: Amount
    total_tax_liability: Amount
    total_tax_paid: Amount
    net_tax_payable: Amount
    refund_due: Amount


class DraftRulePack(BaseModel):
    version: str = Field(min_length=1)
    status: str = Field(min_length=1)
    checksum: str = Field(pattern=r"^[0-9a-f]{64}$")


class ReviewDraftV1(BaseModel):
    form_type: Literal["ITR-1-SAHAJ-DRAFT"]
    tax_period: Literal["TY-2026-27"]
    statute_code: str = Field(min_length=1)
    selected_regime: Literal["new", "old"]
    rule_pack: DraftRulePack
    part_b_gross_total_income: DraftIncome
    part_c_deductions_and_taxable_income: DraftDeductions
    part_d_tax_computation: DraftTax
    evidence_gaps: list[str]


class ReturnDraftCreateRequest(BaseModel):
    tax_case_id: str = Field(min_length=1)
    regime: str = Field(default="new", pattern=r"^(new|old)$")


class ReturnDraftApproveRequest(BaseModel):
    confirm_reviewed_figures: bool
    confirm_not_live_filing: bool


class ValidationResultResponse(BaseModel):
    draft_id: str
    valid: bool
    errors: list[str]
    warnings: list[str]


class ReturnDraftResponse(BaseModel):
    id: str
    tenant_id: str
    tax_case_id: str
    form_type: str
    schema_version: str
    regime: str
    status: str
    rule_pack_version: str
    rule_pack_checksum: str
    review_payload: dict[str, object]
    validation_errors: list[str]
    validation_warnings: list[str]
    approved_by_user_id: str | None = None
    approved_at: datetime | None = None
    approval_scope: str | None = None
    live_filing_enabled: bool = False
    created_at: datetime


class ReturnDraftExportResponse(BaseModel):
    draft_id: str
    form_type: str
    schema_version: str
    live_filing_status: str
    disclaimer: str
    approval_record: dict[str, object]
    itr1_draft_payload: dict[str, object]
