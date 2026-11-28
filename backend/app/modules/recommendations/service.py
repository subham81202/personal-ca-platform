from __future__ import annotations

from decimal import Decimal

from app.core.audit import InMemoryAuditLog
from app.core.security import AuthenticatedPrincipal
from app.modules.recommendations.schemas import RecommendationsResponse, TaxSavingScenario
from app.modules.tax_engine.engine import calculate_tax_case, load_rule_pack
from app.modules.tax_engine.schemas import TaxpayerInputs
from app.modules.tax_engine.service import TaxCaseService

ZERO = Decimal("0.00")


class RecommendationService:
    """Generates lawful, evidence-backed tax-saving scenarios via the deterministic engine."""

    def __init__(self, tax_case_service: TaxCaseService, audit_log: InMemoryAuditLog) -> None:
        self._tax_cases = tax_case_service
        self._audit = audit_log

    def generate_scenarios(
        self, principal: AuthenticatedPrincipal, tax_case_id: str
    ) -> RecommendationsResponse:
        tc = self._tax_cases.get_case(principal, tax_case_id)
        inputs = TaxpayerInputs.model_validate(tc.inputs)
        rule_pack, checksum = load_rule_pack()

        new_base = calculate_tax_case(
            tax_case_id=tc.id, inputs=inputs, regime="new", rule_pack=rule_pack, rule_pack_checksum=checksum
        )
        old_base = calculate_tax_case(
            tax_case_id=tc.id, inputs=inputs, regime="old", rule_pack=rule_pack, rule_pack_checksum=checksum
        )

        if new_base.escalation_required or old_base.escalation_required:
            return RecommendationsResponse(
                tax_case_id=tc.id,
                rule_pack_version=new_base.rule_pack_version,
                rule_pack_status=new_base.rule_pack_status,
                escalation_required=True,
                scenarios=[],
            )

        scenarios: list[TaxSavingScenario] = []
        new_tax = Decimal(new_base.total_tax_liability)
        old_tax = Decimal(old_base.total_tax_liability)

        # Scenario 1: Zero-outflow optimal regime selection
        if new_tax < old_tax:
            savings = old_tax - new_tax
            scenarios.append(
                TaxSavingScenario(
                    scenario_code="OPT_REGIME_NEW",
                    title="Select Default New Tax Regime",
                    target_regime="new",
                    baseline_tax=f"{old_tax:.2f}",
                    projected_tax=f"{new_tax:.2f}",
                    estimated_tax_savings=f"{savings:.2f}",
                    required_cash_outflow="0.00",
                    liquidity_impact="No additional cash outflow or lock-in required.",
                    assumptions=["All income is normal slab-rate salary/interest under ITR-1."],
                    evidence_requirements=["Form 16 (Part A & Part B)"],
                    missing_facts_to_confirm=[],
                )
            )
        elif old_tax < new_tax:
            savings = new_tax - old_tax
            scenarios.append(
                TaxSavingScenario(
                    scenario_code="OPT_REGIME_OLD",
                    title="Opt into Old Tax Regime with Existing Deductions",
                    target_regime="old",
                    baseline_tax=f"{new_tax:.2f}",
                    projected_tax=f"{old_tax:.2f}",
                    estimated_tax_savings=f"{savings:.2f}",
                    required_cash_outflow="0.00",
                    liquidity_impact="No new outflow; relies on already declared deductions.",
                    assumptions=["Declared 80C/80D/home-loan deductions are substantiated by proofs."],
                    evidence_requirements=[
                        "Section 80C investment proofs",
                        "Section 80D premium receipts",
                    ],
                    missing_facts_to_confirm=["Confirm all declared deduction receipts are dated within TY 2026-27."],
                )
            )

        # Scenario 2: Remaining Section 80C headroom under Old Regime
        cap_80c = Decimal(rule_pack["regimes"]["old"]["deduction_caps"]["section_80c"])
        remaining_80c = max(ZERO, cap_80c - inputs.deduction_80c)
        if remaining_80c > ZERO:
            alt_dict = inputs.model_dump()
            alt_dict["deduction_80c"] = cap_80c
            alt_old = calculate_tax_case(
                tax_case_id=tc.id,
                inputs=TaxpayerInputs.model_validate(alt_dict),
                regime="old",
                rule_pack=rule_pack,
                rule_pack_checksum=checksum,
            )
            alt_tax = Decimal(alt_old.total_tax_liability)
            savings_vs_old = old_tax - alt_tax
            if savings_vs_old > ZERO:
                scenarios.append(
                    TaxSavingScenario(
                        scenario_code="OLD_REGIME_80C_HEADROOM",
                        title="Utilize Remaining Section 80C Limit (Old Regime)",
                        target_regime="old",
                        baseline_tax=f"{old_tax:.2f}",
                        projected_tax=f"{alt_tax:.2f}",
                        estimated_tax_savings=f"{savings_vs_old:.2f}",
                        required_cash_outflow=f"{remaining_80c:.2f}",
                        liquidity_impact="Multi-year lock-in (e.g., 3 years for ELSS, 5 years for tax-saver FD, 15 years for PPF).",
                        assumptions=[
                            "Applies only if opting into the Old Tax Regime.",
                            f"Compare projected Old Regime tax (₹{alt_tax:,.2f}) against New Regime tax (₹{new_tax:,.2f}) before committing cash.",
                        ],
                        evidence_requirements=["Payment receipt / PPF passbook / ELSS statement dated on or before 31 Mar 2027"],
                        missing_facts_to_confirm=["Confirm whether EPF employee contributions already utilize part of the ₹1,50,000 cap."],
                    )
                )

        # Scenario 3: Remaining Section 80D Health Insurance headroom under Old Regime
        is_senior = inputs.age_bracket in {"senior_60_79", "super_senior_80_plus"}
        cap_80d = Decimal(
            rule_pack["regimes"]["old"]["deduction_caps"][
                "section_80d_senior" if is_senior else "section_80d_under_60"
            ]
        )
        remaining_80d = max(ZERO, cap_80d - inputs.deduction_80d)
        if remaining_80d > ZERO:
            alt_dict = inputs.model_dump()
            alt_dict["deduction_80d"] = cap_80d
            alt_old = calculate_tax_case(
                tax_case_id=tc.id,
                inputs=TaxpayerInputs.model_validate(alt_dict),
                regime="old",
                rule_pack=rule_pack,
                rule_pack_checksum=checksum,
            )
            alt_tax = Decimal(alt_old.total_tax_liability)
            savings_vs_old = old_tax - alt_tax
            if savings_vs_old > ZERO:
                scenarios.append(
                    TaxSavingScenario(
                        scenario_code="OLD_REGIME_80D_HEADROOM",
                        title="Health Insurance Premium Deduction (Section 80D — Old Regime)",
                        target_regime="old",
                        baseline_tax=f"{old_tax:.2f}",
                        projected_tax=f"{alt_tax:.2f}",
                        estimated_tax_savings=f"{savings_vs_old:.2f}",
                        required_cash_outflow=f"{remaining_80d:.2f}",
                        liquidity_impact="Annual insurance premium outflow (non-refundable risk cover).",
                        assumptions=[
                            "Applies only under Old Tax Regime for non-cash health insurance payments.",
                            f"Compare projected Old Regime tax (₹{alt_tax:,.2f}) against New Regime tax (₹{new_tax:,.2f}).",
                        ],
                        evidence_requirements=["Insurer tax certificate & digital payment receipt"],
                        missing_facts_to_confirm=["Confirm if parents' health insurance adds separate 80D eligibility."],
                    )
                )

        self._audit.record(
            tenant_id=principal.tenant_id,
            actor_id=principal.user_id,
            action="recommendations.generated",
            resource_type="tax_case",
            resource_id=tc.id,
            metadata={"scenario_count": len(scenarios)},
        )
        return RecommendationsResponse(
            tax_case_id=tc.id,
            rule_pack_version=new_base.rule_pack_version,
            rule_pack_status=new_base.rule_pack_status,
            escalation_required=False,
            scenarios=scenarios,
        )
