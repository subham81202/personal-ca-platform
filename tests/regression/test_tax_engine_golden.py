from __future__ import annotations

from decimal import Decimal

from app.modules.tax_engine.engine import calculate_tax_case
from app.modules.tax_engine.schemas import TaxpayerInputs


def test_new_regime_rebate_zero_tax_at_12_75_lakh_salary() -> None:
    # Gross salary 12,75,000 - 75,000 std ded = 12,00,000 taxable -> full rebate -> 0 tax
    report = calculate_tax_case(
        tax_case_id="tc-rebate",
        inputs=TaxpayerInputs(gross_salary=Decimal("1275000.00")),
        regime="new",
    )
    assert report.taxable_income_rounded == "1200000.00"
    assert report.slab_tax == "60000.00"
    assert report.rebate_amount == "60000.00"
    assert report.total_tax_liability == "0.00"


def test_new_regime_marginal_relief_just_above_12_lakh() -> None:
    # Gross salary 12,90,000 -> taxable 12,15,000 -> slab tax 62,250 -> capped at 15,000 + 4% cess = 15,600
    report = calculate_tax_case(
        tax_case_id="tc-marginal",
        inputs=TaxpayerInputs(gross_salary=Decimal("1290000.00")),
        regime="new",
    )
    assert report.taxable_income_rounded == "1215000.00"
    assert report.slab_tax == "62250.00"
    assert report.marginal_relief == "47250.00"
    assert report.tax_after_rebate == "15000.00"
    assert report.health_education_cess == "600.00"
    assert report.total_tax_liability == "15600.00"


def test_new_regime_18_lakh_salary_exact_slabs() -> None:
    # Gross 18,00,000 - 75,000 = 17,25,000 -> slab tax 1,45,000 + 4% cess 5,800 = 1,50,800
    report = calculate_tax_case(
        tax_case_id="tc-18l",
        inputs=TaxpayerInputs(gross_salary=Decimal("1800000.00")),
        regime="new",
    )
    assert report.taxable_income_rounded == "1725000.00"
    assert report.slab_tax == "145000.00"
    assert report.health_education_cess == "5800.00"
    assert report.total_tax_liability == "150800.00"


def test_itr1_exclusions_trigger_escalation() -> None:
    report = calculate_tax_case(
        tax_case_id="tc-escalate",
        inputs=TaxpayerInputs(
            residency_status="NRI",
            gross_salary=Decimal("5500000.00"),
            has_capital_gains=True,
        ),
        regime="new",
    )
    assert report.escalation_required is True
    assert len(report.escalation_reasons) >= 3
