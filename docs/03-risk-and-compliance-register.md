# Phase 1: Risk & Compliance Register

**Project:** AI-Powered Personal CA Platform (India-First)

**Phase:** 1 — Requirements & Compliance

**Status:** Active Baseline (Review at Every Phase Gate)

**Date:** 22 November 2026

## 1. India Regulatory & Professional Compliance Baseline

| Framework / Authority | Core Obligation for Platform | Implementation Posture in v1 | 
| ----- | ----- | ----- | 
| **Professional Boundaries (ICAI / Legal)** | Must not hold itself out as a licensed Chartered Accountant, advocate, or statutory auditor; cannot issue CA certificates or represent taxpayers. | Explicit disclaimers during onboarding, in AI responses, and on exported drafts; hard escalation workflow for complex/uncertain cases. | 
| **Income Tax Department — ERI & Assisted Filing** | Live return submission on behalf of taxpayers requires formal [ERI registration](https://www.incometax.gov.in/iec/foportal/help/eri/registration), client authorization under [Assisted Filing](https://www.incometax.gov.in/iec/foportal/help/assissted-filing), and compliance with [ITD API Specifications](https://www.incometax.gov.in/iec/foportal/api-specifications). | **Live filing disabled in v1.** Platform prepares validated drafts and exports for user review/manual filing until ERI authorization and sandbox/production API testing are completed. | 
| **DPDP Act, 2023 & DPDP Rules, 2025** | Notified on 14 November 2025 ([PIB Press Release](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2190014); [Gazette Notification PDF](https://egazette.gov.in/WriteReadData/2025/267650.pdf)). Governs lawful consent, notice, purpose limitation, data minimization, security safeguards, erasure/retention, and personal data breach reporting across phased commencement dates. | Implement granular `consents` table with revocation, privacy notice versioning, PAN minimization + encryption, deletion/retention jobs, and legal counsel review of active commencement dates prior to public launch. | 
| **CERT-In Cyber Security Directions (28 April 2022)** | Mandates reporting specified cyber incidents to CERT-In within **6 hours** of noticing/being notified, maintaining ICT system logs securely for a rolling **180 days**, and NTP clock synchronization ([CERT-In Directions No. 20(3)/2022-CERT-In](https://www.cert-in.org.in/PDF/CERT-In_Directions_70B_28.04.2022.pdf)). | Enforce UTC/NTP time sync on all containers, retain structured security/audit logs for ≥180 days in an Indian cloud region, and maintain an incident-response runbook targeting the 6-hour notification SLA. | 

## 2. Project Risk Register

| ID | Category | Risk Description | Likelihood | Impact | Preventive Controls | Detective / Mitigation Controls | Target Phase | 
| ----- | ----- | ----- | ----- | ----- | ----- | ----- | ----- | 
| **R-01** | Tax Accuracy | Incorrect slab, deduction ceiling, or rebate math causes wrong tax estimate or return draft. | Medium | Critical | Deterministic Python engine (`Decimal` only); versioned rule packs with CA-reviewed golden fixtures; no LLM math. | 100% CI regression suite; calculation snapshots (`input_snapshot` + `rule_pack_id` checksum) for reproducibility. | Phase 6 (Weeks 13–15) | 
| **R-02** | Statutory Drift | Mid-year CBDT notifications or 2025 Act rule updates invalidate an active rule pack. | Medium | High | Store `effective_from`/`effective_to` dates and source URL/hash per rule; never silently mutate released packs. | Version bump (`Superseded` → new `Released` pack); recalculation warning banner for affected open cases. | Phase 6–8 | 
| **R-03** | Tenant Isolation | Broken object-level authorization (BOLA) exposes one taxpayer's Form 16 or tax case to another user. | Medium | Critical | Derive `tenant_id` strictly from verified OIDC JWT; tenant-scoped composite FKs and PostgreSQL RLS; deny-by-default middleware. | Automated cross-tenant security tests in CI on every endpoint; pre-launch penetration test. | Phase 3 & Phase 9 | 
| **R-04** | PII / PAN Leakage | Plaintext PAN, Aadhaar, or raw tax documents leak into application logs, error traces, or LLM prompts. | High | Critical | Minimize PAN collection; encrypt at rest with KMS; scrub/redact PII before logging and before external LLM calls. | Secret/PII log-scrubbing unit tests; automated log-hygiene scans; zero raw document payloads in `audit_events`. | Phase 3 & Phase 7 | 
| **R-05** | Document Security | Malicious PDF/CSV upload exploits parser/OCR worker or overwrites arbitrary object-storage keys. | Medium | High | Server-generated upload intents only; strict MIME/size validation; malware scan before extraction; isolated worker container. | SHA-256 hash verification; quarantined bucket for unscanned uploads; worker resource/timeout limits. | Phase 5 (Weeks 10–12) | 
| **R-06** | OCR & Data Quality | OCR misreads salary/TDS figures from Form 16 and silently corrupts tax calculation. | High | High | Store per-field confidence score and source page reference; require explicit human confirmation before promoting facts to `tax_cases`. | Cross-field consistency checks (e.g., gross salary vs. net + deductions); highlight low-confidence fields in UI. | Phase 5 | 
| **R-07** | AI Hallucination | LLM fabricates tax sections, outdated limits, or fake government URLs. | High | High | Grounded RAG over approved `legal_sources` only; strict structured JSON output; backend validates every citation ID against retrieved passages. | Automated AI evaluation suite checking unsupported claims, invalid citations, and missed exclusions before release. | Phase 7 (Weeks 16–17) | 
| **R-08** | Prompt Injection | Malicious text embedded in an uploaded PDF/CSV attempts to override assistant policy or trigger unauthorized actions. | Medium | High | Treat all document text and retrieved snippets as untrusted data; expose only read-only, narrowly scoped AI tools; require user approval for state changes. | Prompt-injection test cases in security/AI evaluation suite; strict tool-schema validation in backend. | Phase 7 & Phase 9 | 
| **R-09** | Regulatory / Legal | Launching without DPDP Rules 2025 compliance, CERT-In readiness, or claiming unauthorized ERI/CA status. | Medium | Critical | Keep live filing hard-disabled behind feature flag; embed non-CA disclaimers; design consent/erasure/log retention from Phase 3. | Pre-pilot legal review (Indian privacy/cyber counsel) and practising CA sign-off gate. | Phase 1, 3, 10 | 
| **R-10** | Solo-Dev Ops & DR | Accidental migration failure, data loss, or prolonged outage during peak filing season. | Medium | High | Modular monolith; automated encrypted PostgreSQL backups with PITR; separate dev/staging/prod environments; controlled Alembic migrations. | Scheduled backup restoration drills; documented RTO/RPO targets; rollback playbooks tested in staging. | Phase 2, 3, 9 | 

## 3. Pre-Production Legal & CA Sign-Off Gates

Before inviting external pilot users with real tax data (Phase 10), all five sign-off gates must be closed and documented:

1. **CA Rule-Pack Sign-Off:** A practising Chartered Accountant reviews and signs off on the Tax Year 2026–27 ITR-1 rule pack, boundary test cases, and escalation triggers.

2. **Privacy & DPDP Legal Review:** Indian privacy counsel verifies consent language, retention/deletion workflows, and active obligations under the [DPDP Act, 2023 and DPDP Rules, 2025](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2190014).

3. **CERT-In Operational Readiness:** Incident-response runbook, 6-hour reporting workflow, NTP sync, and 180-day log retention verified in production-like staging per [CERT-In Directions](https://www.cert-in.org.in/PDF/CERT-In_Directions_70B_28.04.2022.pdf).

4. **Security & Recovery Verification:** Zero critical/high findings in access-control and penetration testing, plus a demonstrated PostgreSQL backup restoration drill.

5. **ERI Gate (Post-MVP Only):** Live filing endpoints remain unreachable until [ERI registration](https://www.incometax.gov.in/iec/foportal/help/eri/registration) and official ITD API credentials are formally granted.