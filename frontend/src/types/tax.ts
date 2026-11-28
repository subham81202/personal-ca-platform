export interface TaxpayerInputs {
  residency_status: "ROR" | "RNOR" | "NRI";
  age_bracket: "under_60" | "senior_60_79" | "super_senior_80_plus";
  gross_salary: string;
  savings_interest: string;
  fd_and_other_interest: string;
  dividend_income: string;
  self_occupied_home_loan_interest: string;
  deduction_80c: string;
  deduction_80d: string;
  tds_paid: string;
  advance_and_self_assessment_tax: string;
  agricultural_income: string;
  house_property_count: number;
  has_capital_gains: boolean;
  has_business_income: boolean;
  is_company_director: boolean;
  has_foreign_assets: boolean;
  has_vda_crypto: boolean;
}

export interface SlabBreakdownItem {
  slab_label: string;
  taxable_amount: string;
  rate_percent: string;
  tax_amount: string;
}

export interface TaxCalculationReport {
  calculation_id: string;
  tax_case_id: string;
  regime: string;
  regime_label: string;
  tax_period: string;
  statute_code: string;
  rule_pack_version: string;
  rule_pack_status: string;
  rule_pack_checksum: string;
  escalation_required: boolean;
  escalation_reasons: string[];
  gross_salary: string;
  standard_deduction: string;
  net_salary_income: string;
  house_property_income: string;
  other_sources_income: string;
  gross_total_income: string;
  chapter_via_deductions: string;
  taxable_income_rounded: string;
  slab_breakdown: SlabBreakdownItem[];
  slab_tax: string;
  rebate_amount: string;
  marginal_relief: string;
  tax_after_rebate: string;
  health_education_cess: string;
  total_tax_liability: string;
  total_tax_paid: string;
  net_tax_payable: string;
  refund_due: string;
  assumptions: string[];
  warnings: string[];
  evidence_gaps: string[];
  computed_at: string;
}

export interface RegimeComparison {
  tax_case_id: string;
  recommended_regime: "new" | "old";
  tax_savings_amount: string;
  summary_note: string;
  new_regime: TaxCalculationReport;
  old_regime: TaxCalculationReport;
}

export interface TaxCase {
  id: string;
  financial_year: string;
  status: string;
  current_version: number;
  source_document_ids: string[];
  inputs: TaxpayerInputs;
}
