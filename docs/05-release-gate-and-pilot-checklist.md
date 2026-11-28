# Phase 9 & 10: Release Acceptance Gates & Controlled Pilot Playbook

**Project:** AI-Powered Personal CA Platform (India-First)  
**Target Release:** v1.0-RC1 (Controlled Pilot — Assisted ITR-1 Drafts Only)  

## 1. Automated Release Acceptance Criteria (Blueprint Section 11)

The following checks cover the synthetic development workflow. The [implementation audit](06-blueprint-audit.md) records the local database, browser and recovery evidence and the outstanding release work.
- [x] **100% pass rate on tax regression suite** (`tests/regression/test_tax_engine_golden.py`)
- [x] **Zero cross-tenant access in authorization tests** across Profile, Consents, Accounting, Documents, Tax Cases, AI Assistant, and Return Drafts
- [x] **In-process calculation snapshots** include inputs, rule-pack version and SHA-256 checksum for the test pack.
- [ ] **Durable reproducibility** across restarts using archived inputs, outputs and rule-pack bytes.
- [x] **Local retrieval checks** cover citation filtering, passage checksums and redaction. External model calls still require integration testing.
- [x] **Sensitive actions authorized & auditable** (`Prepare → Validate → Approve → Export`)
- [x] **Live e-filing hard-disabled** (`LIVE_FILING_ENABLED=false`, `live_filing_status=DISABLED_IN_V1`)
- [x] **HTTP security headers & rate limiting enforced** (`nosniff`, `DENY`, `no-store`, `429`)

## 2. Manual Pre-Pilot Sign-Off Gates (Required Before Real User Data)
- [ ] **Practising CA Rule-Pack Sign-Off:** Replace `in_ty2026_27_itr1_test_v0.1.0.json` (`test-only`) with a CA-reviewed `released` rule pack.
- [ ] **Indian Privacy & Cyber Counsel Review:** Confirm DPDP Rules 2025 consent/erasure notices and CERT-In PoC details.
- [ ] **Staging Backup & Restore Drill:** Run `infrastructure/scripts/backup_and_restore_check.sh` against managed staging PostgreSQL and archive log output.
- [ ] **Independent Penetration Test:** Resolve all critical/high findings prior to inviting pilot users.

## 3. Phase 10 Controlled Pilot Rollout
1. **Cohort Size:** 15–25 consented resident salaried individuals (ITR-1 eligible, income ≤ ₹50 lakh).
2. **Pilot Guardrails:** Display visible `PILOT — ASSISTED DRAFT ONLY` badge; collect structured feedback on OCR accuracy, regime clarity, and missing-evidence prompts.
3. **Exit Criteria:** Zero SEV-1/SEV-2 defects across 2 consecutive weeks, ≥95% Form 16 field confirmation accuracy, and signed release approval before broader rollout.
