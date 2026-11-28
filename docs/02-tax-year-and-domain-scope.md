# Phase 1: Tax-Year & Domain Scope

**Project:** AI-Powered Personal CA Platform (India-First)  
**Phase:** 1 — Requirements & Compliance  
**Status:** Baseline Scope (Requires Practising CA Sign-Off Before Production Rule Release)  
**Date:** 22 November 2026  

## 1. Target Tax Period & Statutory Baseline

India's [Income-tax Act, 2025](https://www.incometax.gov.in/iec/foportal/help/all-topics/e-filing-services/objective-and-scope-new-act) took effect on **1 April 2026**, replacing the dual "Previous Year" / "Assessment Year" terminology of the Income-tax Act, 1961 with a unified **Tax Year** concept ([PIB Press Note](https://www.pib.gov.in/PressNoteDetails.aspx?ModuleId=3&NoteId=155137&reg=3&lang=2)). Prior periods (such as AY 2026–27 covering FY 2025–26) continue to be governed by transitional provisions under the 1961 Act ([Income Tax Department — Objective and Scope of the New Act](https://www.incometax.gov.in/iec/foportal/help/all-topics/e-filing-services/objective-and-scope-new-act)).

| Parameter | Locked v1 Value | Implementation Note |
| :--- | :--- | :--- |
| **Primary Target Period** | **Tax Year 2026–27** (1 April 2026 – 31 March 2027) | Primary forward-looking planning and draft-preparation period for users onboarding in late 2026. |
| **Statute Identifier** | `IT_ACT_2025` (with schema support for `IT_ACT_1961`) | Every `tax_rule_packs` record must store `statute_code` and `tax_period` so historical 1961 Act cases and new 2025 Act cases never mix. |
| **Target Return Form** | **ITR-1 (Sahaj)** equivalent for Resident Salaried Individuals | Narrowest official individual return schema; keeps validation and draft export tractable for v1. |
| **Currency & Precision** | `INR`, `Decimal` arithmetic only | Never use binary floats (`float`); apply statutory rounding rules strictly at the designated pipeline step. |

## 2. Eligible Taxpayer Profile (v1 In-Scope)

Aligned with the [Income Tax Department ITR-1 (Sahaj) Online User Manual](https://www.incometax.gov.in/iec/foportal/help/how-to-file-itr1-form-sahaj) and [Salaried Individuals Guidance](https://www.incometax.gov.in/iec/foportal/help/individual/return-applicable-1), v1 supports an individual taxpayer who meets **all** of the following criteria:

- **Residency status:** Resident and Ordinarily Resident (ROR) in India for the target Tax Year.
- **Total income ceiling:** Total income up to **₹50,00,000 (₹50 lakh)** during the Tax Year.
- **Supported income heads:**
  - **Income from Salary / Pension** (Form 16 Part A & Part B, salary slips).
  - **Income from One House Property** (self-occupied or let-out, with no brought-forward or carry-forward loss).
  - **Income from Other Sources:** Savings bank interest, fixed/recurring deposit interest, income tax refund interest, family pension, and domestic dividends.
  - **Exempt agricultural income:** Up to **₹5,000**.
- **Tax-paid credits:** TDS on salary, TDS on non-salary interest/dividends, Advance Tax, and Self-Assessment Tax (mapped to the Tax Paid section of [ITR-1](https://www.incometax.gov.in/iec/foportal/help/how-to-file-itr1-form-sahaj)).

## 3. Tax Regimes & Calculation Scope

The deterministic tax engine will compute and compare both regimes side-by-side for every eligible tax case, subject to CA-verified rule packs for Tax Year 2026–27:

- **New Tax Regime (Default):** Simplified progressive slabs, standard deduction on salary, and limited permitted deductions/exemptions.
- **Old Tax Regime (Opt-In):** Legacy slabs with age-based basic exemption tiers (<60, 60–79, 80+ years per [Income Tax Department — Salaried Individuals](https://www.incometax.gov.in/iec/foportal/help/individual/return-applicable-1)) and evidence-backed deductions (e.g., Chapter VI-A equivalents such as life insurance/PF/ELSS, health insurance, NPS, savings interest, and eligible housing loan interest for self-occupied property).
- **Cess & Rebates:** Health & Education Cess at **4%** on income tax (plus surcharge if applicable) under both regimes ([Income Tax Department](https://www.incometax.gov.in/iec/foportal/help/individual-business-profession)), plus applicable resident rebate and marginal relief rules verified in the released rule pack.
- **Evidence-Backed Scenarios Only:** Every tax-saving scenario must state the exact statutory basis, cash outflow required, liquidity lock-in, eligibility assumptions, and required proof documents.

## 4. Mandatory Out-of-Scope & Escalation Triggers

If onboarding questions, uploaded documents, or transaction imports indicate **any** of the following conditions (derived from the [ITR-1 (Sahaj) exclusion rules](https://www.incometax.gov.in/iec/foportal/help/how-to-file-itr1-form-sahaj)), the engine must halt automated draft generation and route the case to a **human CA escalation** state:

| Trigger Category | Specific Exclusion Condition | System Action |
| :--- | :--- | :--- |
| **Residency** | Non-Resident (NRI) or Resident Not Ordinarily Resident (RNOR) | Block ITR-1 draft; show escalation banner. |
| **Income Ceiling** | Total income exceeds ₹50,00,000 | Block ITR-1 draft; flag surcharge/ITR-2 scope. |
| **House Property** | Ownership/income from more than one house property, or brought-forward/carry-forward loss | Block ITR-1 draft; escalate to CA. |
| **Capital Gains & Equity** | Taxable short-term/long-term capital gains, LTCG u/s 112A exceeding ₹1,25,000, or holding unlisted equity shares | Block ITR-1 draft; defer to v2 ITR-2 scope. |
| **Business & Directorship** | Any income from business/profession (including freelance 44ADA) or serving as a Director in a company | Block ITR-1 draft; defer to v2 ITR-3/4 scope. |
| **Foreign & Special Items** | Foreign assets, foreign signing authority, foreign-source income, DTAA relief, deferred ESOP tax, or Section 194N TDS | Block ITR-1 draft; require qualified CA review. |
| **Other Exclusions** | Agricultural income > ₹5,000, lottery/racehorse/gambling winnings, or Virtual Digital Assets (VDAs/crypto) | Block ITR-1 draft; escalate to CA. |

## 5. Rule-Pack Metadata & Release Gate Contract

No tax rate, deduction ceiling, or eligibility formula may be hardcoded without a versioned rule pack following the blueprint lifecycle:

`Draft → Source Verified → CA Reviewed → Tested → Approved → Released → Superseded`

- **Mandatory rule-pack metadata:** `jurisdiction` (`IN`), `statute_code` (`IT_ACT_2025`), `tax_period` (`TY-2026-27`), `rule_pack_version` (SemVer), `effective_from`, `effective_to`, `status`, `sha256_checksum`, `sources[]` (official Gazette/CBDT URLs + content hash), `ca_reviewer_id`, and `approved_at`.
- **Development vs. Production Gate:** During Phases 2–5, the engine may execute only explicitly tagged `test-only` synthetic rule packs with a visible UI warning banner. Production calculations require a `Released` rule pack with 100% pass rate on CA-reviewed golden test fixtures (boundary values, rebate cliffs, regime switchovers, and invalid-input rejections).
