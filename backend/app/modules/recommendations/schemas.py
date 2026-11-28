from __future__ import annotations

from pydantic import BaseModel


class TaxSavingScenario(BaseModel):
    scenario_code: str
    title: str
    target_regime: str
    baseline_tax: str
    projected_tax: str
    estimated_tax_savings: str
    required_cash_outflow: str
    liquidity_impact: str
    assumptions: list[str]
    evidence_requirements: list[str]
    missing_facts_to_confirm: list[str]


class RecommendationsResponse(BaseModel):
    tax_case_id: str
    rule_pack_version: str
    rule_pack_status: str
    escalation_required: bool
    scenarios: list[TaxSavingScenario]
