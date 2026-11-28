# Phase 1: MVP Scope, Architectural Decisions & User Journeys

**Project:** AI-Powered Personal CA Platform (India-First)  
**Phase:** 1 — Requirements & Compliance  
**Status:** Baseline Approved for Phase 2 Kickoff  
**Date:** 22 November 2026  

## 1. Locked Architectural Decisions for v1

To keep delivery realistic for a solo developer while preserving strict security and financial accuracy, v1 adopts the following engineering defaults:

| Decision Area | Locked v1 Choice | Rationale |
| :--- | :--- | :--- |
| **Target Taxpayer Profile** | Resident salaried individual (ITR-1 Sahaj scope) | Narrow, high-volume segment with well-defined income heads and clear exclusion rules. |
| **Target Tax Period** | Tax Year 2026–27 (1 Apr 2026 – 31 Mar 2027) | Aligns with the [Income-tax Act, 2025](https://www.incometax.gov.in/iec/foportal/help/all-topics/e-filing-services/objective-and-scope-new-act) effective 1 April 2026; rule-pack schema remains multi-statute capable. |
| **Accounting Depth** | Transaction & cash-flow ledger in MVP | Delivers CSV import, categorization, reconciliation, and tax-evidence tagging without the overhead of full double-entry bookkeeping (`journal_entries`/`journal_lines` deferred to freelancer/business v2). |
| **Tax Engine Design** | Pure Python calculation modules + versioned JSON parameter packs | Keeps slabs, thresholds, and dates declarative while handling edge cases (rebate, marginal relief, rounding) in unit-tested Python using `Decimal`. |
| **Background Jobs** | Postgres-backed worker queue (or Celery + Redis if preferred) | Keeps v1 infrastructure lean (one managed PostgreSQL instance) while preserving async job IDs, retries, and idempotency. |
| **Identity & Storage** | Managed OIDC with MFA + private object storage (S3-compatible) | Avoids custom auth; ensures all tax documents stay in private buckets accessed only via short-lived signed URLs. |
| **AI Boundary** | Read-only RAG + tool calls to deterministic engine | The LLM never computes tax numbers or writes directly to tax records; every figure comes from the Python engine. |

## 2. MVP Scope Matrix

| Domain | In Scope (v1 MVP) | Explicitly Deferred (Post-MVP) |
| :--- | :--- | :--- |
| **Onboarding & Consent** | OIDC sign-in with MFA, personal workspace, tax profile setup, granular consent grant/revocation log. | Multi-user CA firm portals, team RBAC beyond single-tenant owner/reviewer. |
| **Accounting & Cash Flow** | Bank/statement CSV upload, idempotent deduplication, category assignment, basic reconciliation, cash-flow summary. | Live bank aggregator/Account Aggregator feeds, full double-entry ledger, GST/business books. |
| **Documents & OCR** | Private upload (Form 16, salary slips, interest certificates, 80C/80D proofs), malware scan, SHA-256 hash, OCR/text extraction, page-linked field confirmation UI. | Unstructured bulk folder ingestion, automated third-party portal scraping. |
| **Tax Engine** | Versioned rule packs, deterministic tax computation, Old vs. New regime comparison, evidence-gap detection, lawful tax-saving scenario modeling. | ITR-2/3/4, capital gains schedules, F&O/crypto (VDA) taxation, foreign assets/DTAA, business presumptive tax. |
| **AI Tax Assistant** | PostgreSQL full-text RAG over approved official sources, validated inline citations, structured uncertainty flags, automatic CA escalation triggers. | Autonomous advice without citations, pgvector (added only if FTS recall proves insufficient). |
| **Compliance & Returns** | Verified due-date reminders, return draft generation, schema validation, explicit user approval, draft JSON/PDF export for manual review. | Live [Income Tax Department e-filing](https://www.incometax.gov.in/iec/foportal/help/assissted-filing) submission and tax payment execution (blocked until ERI registration and API authorization). |

## 3. Core User Journeys

### Journey 1: Onboarding & Consent Capture
1. User signs in via managed OIDC with MFA enabled.
2. Backend derives `tenant_id` from the verified token and initializes a personal workspace (`client_profiles`, `tax_profiles`).
3. User reviews plain-language notices stating the platform is not a licensed Chartered Accountant and grants granular consents (`data_processing`, `document_ocr`, `ai_assistant`).
4. System records timestamped consent entries in `consents` and writes an `audit_events` entry.

### Journey 2: Transaction Import & Categorization
1. User uploads a bank CSV file via `POST /api/v1/imports`.
2. Background worker validates columns, parses monetary values as `Decimal`, deduplicates on `(tenant_id, account_id, source_ref)`, and stores row-level error reports.
3. User reviews imported transactions, assigns or edits categories (e.g., Salary Credit, Bank Interest, Health Insurance), and views monthly cash-flow summaries.

### Journey 3: Document Upload, Extraction & Human Confirmation
1. Browser requests a scoped upload intent (`POST /api/v1/documents/upload-intents`) and uploads directly to private object storage; browser never supplies arbitrary storage paths.
2. Backend registers the document, computes SHA-256 hash, runs malware scanning, and queues an extraction job (`POST /api/v1/documents/{id}/extract`).
3. Worker extracts structured fields with confidence scores and source page numbers into `extracted_fields`.
4. UI displays extracted values beside source page references; low-confidence fields are highlighted for mandatory user confirmation or correction.
5. Only user-confirmed facts are promoted into the active `tax_cases` input snapshot.

### Journey 4: Deterministic Tax Calculation & Regime Comparison
1. User triggers `POST /api/v1/tax-cases/{id}/calculate` and `POST /api/v1/tax-cases/{id}/compare-regimes`.
2. Deterministic Python engine validates taxpayer eligibility (checking ITR-1 exclusions), classifies income, applies eligible deductions, and computes liability under both regimes using the active released rule pack.
3. System stores the exact `input_snapshot`, `rule_pack_id` (with version and checksum), and `result_json` in `tax_calculations` for full reproducibility.
4. UI presents the side-by-side breakdown, explicit assumptions, missing-evidence list, and lawful tax-saving scenarios (each run through the same engine).

### Journey 5: Grounded AI Tax Q&A & Escalation
1. User asks a tax question via `POST /api/v1/assistant/questions`.
2. Backend redacts unnecessary PII, retrieves approved passages from `legal_sources`, and calls the LLM with structured output constraints and read-only tools.
3. Backend validates every returned citation ID against the retrieved passages before responding.
4. If the question involves unsupported income types, legal ambiguity, or high-impact elections, the assistant returns an explicit escalation notice recommending a practising CA.

### Journey 6: Assisted Return Draft & Export
1. Once completeness checks pass, user generates a draft (`POST /api/v1/returns/drafts`) and runs schema validation (`POST /api/v1/returns/drafts/{id}/validate`).
2. UI displays a full review summary with source links and missing-evidence warnings.
3. User records explicit approval (`POST /api/v1/returns/drafts/{id}/approve`) to finalize and export the draft (`GET /api/v1/returns/drafts/{id}/export`).
4. Live submission remains disabled; audit trail captures draft version, approval timestamp, and export event.

## 4. First End-to-End Vertical Slice (Acceptance Criteria)

Before expanding to AI RAG or full return exports, the first engineering milestone (Blueprint Section 13) is complete only when all six criteria pass in staging using synthetic data:

1. **Authenticated tenant workspace:** A test user signs in via OIDC + MFA and cannot access another tenant's records (verified by automated cross-tenant authorization tests).
2. **Synthetic income ingestion:** User uploads a synthetic salary CSV or sample Form 16 PDF; background worker processes it idempotently and exposes status via `GET /api/v1/jobs/{job_id}`.
3. **Human-in-the-loop confirmation:** Extracted/imported income facts require explicit user confirmation before entering `tax_cases`, creating an append-only `audit_events` record without raw PII payloads.
4. **Reproducible calculation:** Deterministic engine runs a labeled `test-only` versioned rule pack using `Decimal` arithmetic and persists `input_snapshot`, rule-pack checksum, and `result_json`.
5. **Transparent UI breakdown:** React UI displays gross income, deductions, taxable income, tax components, assumptions, and the exact rule-pack version/status badge (`TEST ONLY`).
6. **Clean boundary enforcement:** No direct browser-to-DB or browser-to-LLM calls exist, and all monetary math passes unit tests with zero floating-point usage.
