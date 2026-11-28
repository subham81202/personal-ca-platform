from __future__ import annotations

import hashlib
import json
import uuid
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

from app.modules.tax_engine.schemas import (
    SlabBreakdownItem,
    TaxCalculationReport,
    TaxpayerInputs,
)

ZERO = Decimal("0.00")
SALARY_EVIDENCE = "Form 16 (Part A & Part B) or employer salary certificate"


def _resolve_default_rule_pack_path() -> Path:
    for p in Path(__file__).resolve().parents:
        candidate = p / "tax_rules/packs/in_ty2026_27_itr1_test_v0.1.0.json"
        if candidate.is_file():
            return candidate
    for candidate in [
        Path("/app/tax_rules/packs/in_ty2026_27_itr1_test_v0.1.0.json"),
        Path.cwd() / "tax_rules/packs/in_ty2026_27_itr1_test_v0.1.0.json",
    ]:
        if candidate.is_file():
            return candidate
    return Path("/app/tax_rules/packs/in_ty2026_27_itr1_test_v0.1.0.json")


DEFAULT_RULE_PACK_PATH = _resolve_default_rule_pack_path()


def _q(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _round_to_nearest_ten(val: Decimal) -> Decimal:
    if val <= ZERO:
        return ZERO
    return (val / Decimal(10)).quantize(Decimal(1), rounding=ROUND_HALF_UP) * Decimal(10)


def load_rule_pack(path: Path | str | None = None) -> tuple[dict[str, Any], str]:
    target = DEFAULT_RULE_PACK_PATH if path is None else Path(path)
    raw_bytes = target.read_bytes()
    checksum = hashlib.sha256(raw_bytes).hexdigest()
    return json.loads(raw_bytes.decode("utf-8")), checksum


def validate_taxpayer_facts(
    inputs: TaxpayerInputs, rule_pack: dict[str, Any]
) -> tuple[list[str], list[str]]:
    """Step 1: Validate ITR-1 eligibility and mandatory human-CA escalation triggers."""
    limits = rule_pack["itr1_limits"]
    escalations: list[str] = []
    warnings: list[str] = []

    if inputs.residency_status != "ROR":
        escalations.append(
            f"Residency status '{inputs.residency_status}' is excluded from ITR-1 (Sahaj); escalate to CA."
        )
    if inputs.house_property_count > int(limits["max_house_properties"]):
        escalations.append("More than one house property is excluded from ITR-1; escalate to CA.")
    if inputs.agricultural_income > Decimal(limits["max_agricultural_income"]):
        escalations.append("Agricultural income above ₹5,000 is excluded from ITR-1; escalate to CA.")
    if inputs.has_capital_gains:
        escalations.append("Capital gains require ITR-2/CA review; excluded from v1 ITR-1 engine.")
    if inputs.has_business_income:
        escalations.append("Business/professional income requires ITR-3/4; excluded from v1 ITR-1 engine.")
    if inputs.is_company_director:
        escalations.append("Company directorship is excluded from ITR-1; escalate to CA.")
    if inputs.has_foreign_assets:
        escalations.append("Foreign assets/income are excluded from ITR-1; escalate to CA.")
    if inputs.has_vda_crypto:
        escalations.append("Virtual Digital Assets (crypto) are excluded from ITR-1; escalate to CA.")

    if rule_pack.get("status") == "test-only":
        warnings.append(
            "TEST-ONLY RULE PACK: Figures are for verification only and require practising CA sign-off before filing."
        )
    return escalations, warnings


def classify_income(
    inputs: TaxpayerInputs, regime_cfg: dict[str, Any]
) -> dict[str, Decimal]:
    """Step 2: Classify income into Salary, House Property, and Other Sources."""
    std_ded_cap = Decimal(regime_cfg["standard_deduction_salary"])
    std_ded = min(inputs.gross_salary, std_ded_cap)
    net_salary = max(ZERO, inputs.gross_salary - std_ded)

    house_property_income = ZERO
    if regime_cfg.get("allows_chapter_via_old_deductions"):
        hp_cap = Decimal(regime_cfg["deduction_caps"]["self_occupied_home_loan_interest"])
        hp_interest = min(inputs.self_occupied_home_loan_interest, hp_cap)
        house_property_income = -hp_interest

    other_sources = (
        inputs.savings_interest + inputs.fd_and_other_interest + inputs.dividend_income
    )
    gross_total_income = max(ZERO, net_salary + house_property_income + other_sources)
    return {
        "gross_salary": _q(inputs.gross_salary),
        "standard_deduction": _q(std_ded),
        "net_salary_income": _q(net_salary),
        "house_property_income": _q(house_property_income),
        "other_sources_income": _q(other_sources),
        "gross_total_income": _q(gross_total_income),
    }


def determine_eligible_deductions(
    inputs: TaxpayerInputs,
    income: dict[str, Decimal],
    regime_cfg: dict[str, Any],
) -> tuple[Decimal, list[str]]:
    """Step 3: Apply regime-eligible Chapter VI-A deductions and identify evidence gaps."""
    evidence_gaps: list[str] = []
    if inputs.gross_salary > ZERO:
        evidence_gaps.append(SALARY_EVIDENCE)
    if (inputs.savings_interest + inputs.fd_and_other_interest) > ZERO:
        evidence_gaps.append("Bank interest certificate / AIS interest summary")

    if not regime_cfg.get("allows_chapter_via_old_deductions"):
        return ZERO, evidence_gaps

    caps = regime_cfg["deduction_caps"]
    is_senior = inputs.age_bracket in {"senior_60_79", "super_senior_80_plus"}

    ded_80c = min(inputs.deduction_80c, Decimal(caps["section_80c"]))
    ded_80d_cap = Decimal(caps["section_80d_senior"] if is_senior else caps["section_80d_under_60"])
    ded_80d = min(inputs.deduction_80d, ded_80d_cap)

    int_cap = Decimal(
        caps["savings_interest_senior"] if is_senior else caps["savings_interest_under_60"]
    )
    eligible_int_base = (
        inputs.savings_interest + inputs.fd_and_other_interest
        if is_senior
        else inputs.savings_interest
    )
    ded_int = min(eligible_int_base, int_cap)

    if ded_80c > ZERO:
        evidence_gaps.append("Section 80C investment/PF/ELSS receipts")
    if ded_80d > ZERO:
        evidence_gaps.append("Section 80D health insurance premium receipt")
    if inputs.self_occupied_home_loan_interest > ZERO:
        evidence_gaps.append("Home loan interest certificate from lender")

    total_ded = min(income["gross_total_income"], _q(ded_80c + ded_80d + ded_int))
    return _q(total_ded), evidence_gaps


def calculate_taxable_income(
    gross_total_income: Decimal, chapter_via_deductions: Decimal
) -> Decimal:
    """Step 4: Compute net taxable income rounded to nearest ₹10."""
    raw_taxable = max(ZERO, gross_total_income - chapter_via_deductions)
    return _q(_round_to_nearest_ten(raw_taxable))


def calculate_tax_components(
    taxable_income: Decimal,
    inputs: TaxpayerInputs,
    regime_cfg: dict[str, Any],
    cess_rate: Decimal,
) -> dict[str, Any]:
    """Step 5: Compute slab tax, resident rebate + marginal relief, cess, and net payable/refund."""
    slabs = regime_cfg["slabs_by_age"][inputs.age_bracket]
    lower = ZERO
    slab_tax = ZERO
    breakdown: list[SlabBreakdownItem] = []

    for slab in slabs:
        upper = Decimal(slab["upto"]) if slab["upto"] is not None else None
        rate = Decimal(slab["rate"])
        if taxable_income <= lower:
            break
        band_income = (min(taxable_income, upper) - lower) if upper is not None else (taxable_income - lower)
        band_tax = _q(band_income * rate)
        slab_tax += band_tax
        label = f"₹{int(lower):,} – ₹{int(upper):,}" if upper is not None else f"Above ₹{int(lower):,}"
        breakdown.append(
            SlabBreakdownItem(
                slab_label=label,
                taxable_amount=f"{_q(band_income):.2f}",
                rate_percent=f"{(rate * Decimal(100)).quantize(Decimal(1))}%",
                tax_amount=f"{band_tax:.2f}",
            )
        )
        if upper is not None:
            lower = upper

    rebate = ZERO
    marginal_relief = ZERO
    rebate_limit = Decimal(regime_cfg["rebate_max_taxable_income"])
    rebate_cap = Decimal(regime_cfg["rebate_max_amount"])

    if inputs.residency_status == "ROR":
        if taxable_income <= rebate_limit:
            rebate = min(slab_tax, rebate_cap)
        elif regime_cfg.get("rebate_marginal_relief"):
            excess_income = taxable_income - rebate_limit
            if slab_tax > excess_income:
                marginal_relief = _q(slab_tax - excess_income)

    tax_after_rebate = _q(max(ZERO, slab_tax - rebate - marginal_relief))
    cess = _q(tax_after_rebate * cess_rate)
    total_tax = _q(tax_after_rebate + cess)
    total_paid = _q(inputs.tds_paid + inputs.advance_and_self_assessment_tax)
    net_payable = _q(max(ZERO, total_tax - total_paid))
    refund_due = _q(max(ZERO, total_paid - total_tax))

    return {
        "slab_breakdown": breakdown,
        "slab_tax": _q(slab_tax),
        "rebate_amount": _q(rebate),
        "marginal_relief": _q(marginal_relief),
        "tax_after_rebate": tax_after_rebate,
        "health_education_cess": cess,
        "total_tax_liability": total_tax,
        "total_tax_paid": total_paid,
        "net_tax_payable": net_payable,
        "refund_due": refund_due,
    }


def validate_calculation(
    gross_total_income: Decimal,
    taxable_income: Decimal,
    components: dict[str, Any],
) -> None:
    """Step 6: Sanity invariants ensuring internal mathematical consistency."""
    assert taxable_income <= gross_total_income + Decimal("5.00")
    assert components["total_tax_liability"] >= ZERO
    assert (
        components["net_tax_payable"] - components["refund_due"]
        == components["total_tax_liability"] - components["total_tax_paid"]
    )


def calculate_tax_case(
    *,
    tax_case_id: str,
    inputs: TaxpayerInputs,
    regime: str,
    rule_pack: dict[str, Any] | None = None,
    rule_pack_checksum: str | None = None,
) -> TaxCalculationReport:
    """Execute the 7-step deterministic tax calculation pipeline."""
    if rule_pack is None or rule_pack_checksum is None:
        rule_pack, rule_pack_checksum = load_rule_pack()

    regime_cfg = rule_pack["regimes"][regime]
    escalations, warnings = validate_taxpayer_facts(inputs, rule_pack)
    income = classify_income(inputs, regime_cfg)
    deductions, evidence_gaps = determine_eligible_deductions(inputs, income, regime_cfg)
    taxable_income = calculate_taxable_income(income["gross_total_income"], deductions)

    if taxable_income > Decimal(rule_pack["itr1_limits"]["max_total_income"]):
        escalations.append("Total taxable income exceeds ₹50,00,000 ITR-1 ceiling; escalate to CA.")

    components = calculate_tax_components(
        taxable_income, inputs, regime_cfg, Decimal(rule_pack["cess_rate"])
    )
    validate_calculation(income["gross_total_income"], taxable_income, components)

    assumptions = [
        f"Computed under {regime_cfg['label']} for {rule_pack['tax_period']} ({rule_pack['statute_code']}).",
        f"Taxpayer residency={inputs.residency_status}, age_bracket={inputs.age_bracket}.",
        "Taxable income rounded to nearest ₹10; Health & Education Cess applied at 4%.",
        "Assumes all income is normal slab-rate income (no special-rate capital gains or VDA).",
    ]

    return TaxCalculationReport(
        calculation_id=str(uuid.uuid4()),
        input_snapshot=inputs.model_copy(deep=True),
        tax_case_id=tax_case_id,
        regime=regime,
        regime_label=regime_cfg["label"],
        tax_period=rule_pack["tax_period"],
        statute_code=rule_pack["statute_code"],
        rule_pack_version=rule_pack["rule_pack_version"],
        rule_pack_status=rule_pack["status"],
        rule_pack_checksum=rule_pack_checksum,
        escalation_required=len(escalations) > 0,
        escalation_reasons=escalations,
        gross_salary=f"{income['gross_salary']:.2f}",
        standard_deduction=f"{income['standard_deduction']:.2f}",
        net_salary_income=f"{income['net_salary_income']:.2f}",
        house_property_income=f"{income['house_property_income']:.2f}",
        other_sources_income=f"{income['other_sources_income']:.2f}",
        gross_total_income=f"{income['gross_total_income']:.2f}",
        chapter_via_deductions=f"{deductions:.2f}",
        taxable_income_rounded=f"{taxable_income:.2f}",
        slab_breakdown=components["slab_breakdown"],
        slab_tax=f"{components['slab_tax']:.2f}",
        rebate_amount=f"{components['rebate_amount']:.2f}",
        marginal_relief=f"{components['marginal_relief']:.2f}",
        tax_after_rebate=f"{components['tax_after_rebate']:.2f}",
        health_education_cess=f"{components['health_education_cess']:.2f}",
        total_tax_liability=f"{components['total_tax_liability']:.2f}",
        total_tax_paid=f"{components['total_tax_paid']:.2f}",
        net_tax_payable=f"{components['net_tax_payable']:.2f}",
        refund_due=f"{components['refund_due']:.2f}",
        assumptions=assumptions,
        warnings=warnings,
        evidence_gaps=evidence_gaps,
        computed_at=datetime.now(UTC),
    )
