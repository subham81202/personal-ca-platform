# Personal CA implementation audit

28 November 2026 · Blueprint v1.0 dated 22 November 2026 · Local synthetic data

The development app completes the assisted-preparation journey. A user can correct extracted salary, compare the two test regimes, inspect the draft figures, approve the exact payload and export it again after a browser reload or API restart. Tax cases, input/result snapshots, draft review metadata, append-only approvals and tax/return audit events now persist in PostgreSQL. A regression test terminated the API process, started a new interpreter and retrieved the identical authorized export without reapproval. Transactions, documents, consents, compliance state and audit events outside this workflow remain in process memory. All verification used synthetic data; live filing remains disabled.

## Blueprint coverage

| Workstream | Evidence in this workspace | Remaining work |
|---|---|---|
| Requirements and scope | Documented ITR-1 scope, user journeys, risk register, threat model and incident runbook | Obtain professional review and pilot sign-off |
| Repository and infrastructure | FastAPI and React run in Compose. CI defines lint, migration, backend, build and browser jobs | No Git repository in the supplied checkout. Hosted CI, branch protection, staging, deployment rollback, monitoring and production secret handling need evidence |
| Database and identity | SQLAlchemy/Alembic, tenant keys and RLS, transactional tax/return repositories, append-only approvals and audit events, JWT verification code, local profile and consent APIs | Connect remaining services to repositories, enforce consent purpose, provision a least-privileged runtime role, implement browser OIDC sign-in and exercise a real provider |
| Accounting | CSV validation, duplicate handling, category assignment, transaction search, pagination, cash flow and category-based reconciliation | Durable import jobs, statement balance matching and accounting history. Full double-entry journals are deferred by the project's own MVP scope |
| Documents | Local upload registration, scoped object keys, hash, synthetic malware signature, text/PDF extraction, page references and manual confirmation | Implement actual private storage transfers and signed URLs, production malware scanner, image OCR and background retries. Current jobs execute synchronously |
| Tax engine | Versioned test pack, Decimal calculations, durable input/result snapshots and pack version/checksum references, old/new comparison, evidence checks and escalation | Archive exact pack bytes, CA-reviewed fixtures, verified rules and release approval |
| Assistant and planning | Hash-checked local passages, keyword retrieval, source citations, escalation and rule-backed scenarios | Official-source ingestion, relevance evaluation, production model integration and evidence provenance |
| Compliance and returns | Seeded reminders, internal draft schema, review, two explicit confirmations, durable approval history and payload-bound JSON export | Verify deadlines, deliver notifications, persist compliance history and validate official schemas. Live filing is disabled |
| QA and pilot | Local API, PostgreSQL, browser and restore checks below | Staging restore from managed backups, load and worker-failure tests, external identity/storage integration, independent security review and controlled pilot |

## Changes and regression cases

| Area | Correction and verification |
|---|---|
| Import and identity | Preserve valid rows in mixed CSVs, reject malformed monetary values, distinguish repeated identical rows within one statement, serialize import deduplication, and validate edits before mutating profile or transaction state. Verified owner/MFA claim handling, partial-write prevention and mixed import outcomes in the ingestion regression suite. Matching imports without bank-provided identifiers remains inherently ambiguous across overlapping statements. |
| Documents | Check upload metadata, content length and expiry. Handle repeated registration/extraction and validate field corrections as a batch. Parse real PDF text by page, and return an empty extraction with a warning for raster input. Tested retries, field confirmation and a generated two-page PDF. |
| API | Validation errors return field locations and messages while omitting raw submissions. Rate-limited responses retain request ID, cache and security headers. The local limiter now counts by client host and expires stale buckets. Shared proxies and multi-replica enforcement require an ingress or shared limiter. |
| Schema and Docker | Migration 0003 adds 33 indexes, tenant-qualified references for 17 relationships and the corresponding unique keys. The image includes migration files. Compose checks Redis health, binds published ports to loopback and supports alternate ports. The frontend image installs the locked dependency tree. Review existing data before applying the new constraints to an existing database. |
| Recovery | The restore script requires an empty destination, restores in one transaction and checks core tables, tenant policies and the audit trigger. The local drill used separate source/destination databases and a synthetic marker. |
| Tax, knowledge and returns | Fixed partial tax updates, unsupported periods, missing-pack fallback, evidence matching, preview/export consistency and repeated approval behavior. See the [domain audit](qa-tax-returns.md) for the tests and calculation boundaries. |
| Durable tax workflow | Migration `0004_durable_tax_workflow` adds case inputs/evidence provenance, draft review metadata and approval payload digests. Request-scoped repositories set tenant context, apply tenant predicates and lock drafts. Draft state, approval and sanitized audit events commit together before the HTTP response. Approval history is append-only; retries preserve the original approver and timestamp. Export checks the persisted approval scope and digest, without recalculating or reapproving. Tests cover a real process restart, later case edits, concurrent retries, audit/commit rollback, payload tampering and tenant isolation. |
| Frontend | Connected confirmed documents to the calculator and regime results to draft creation. Changing manual figures clears the previous comparison. Draft validation displays the snapshot and warnings before explicit approval. Approved drafts can be exported without another approval. Added per-row CSV errors, paging beyond 50 results, reminder verification notes and action error feedback. Shared development auth headers avoid shipping the development bearer in production builds. Production browser sign-in remains outstanding. |
| Tooling | Resolved Ruff findings, including the FastAPI dependency-marker exception. Added a frontend lockfile and Playwright suite. Upgraded Vite and the React plugin. npm reported zero known vulnerabilities in the final dependency installation. CI now includes live database and browser checks. |

## Executed checks

| Check | Observed result |
|---|---|
| Original backend suite | 30 passed |
| Full suite with PostgreSQL 16, 28 November | **58 passed, 0 skipped** (`python -m pytest ../tests -q --tb=short`). Includes the three new durable-workflow regressions, a transaction/category round trip and non-superuser RLS checks. Three existing Alembic configuration deprecation warnings; no test failures |
| Durable workflow, 28 November | **3 passed** in `tests/integration/test_durable_tax_workflow.py`. Separate schema per test. Real Uvicorn process termination/restart preserved the export, approval metadata, warnings and input/result snapshots. Concurrent approvals produced one approval and one approval audit event. Failed audit writes and commit failures returned 500 and left the draft unapproved. Changed payloads and cross-tenant access were denied; approval UPDATE/DELETE were blocked |
| Alembic, 28 November | Fresh upgrade through `0004`, downgrade to base, second upgrade and ORM parity check all succeeded in a disposable database; no new upgrade operations detected |
| Encrypted backup | Dumped and encrypted the migrated database, decrypted and restored to an empty database, verified RLS and trigger metadata, then read back synthetic marker 2711 |
| Container stack | Built both images, started all four services, checked Redis PONG, API health with filing disabled, frontend HTTP 200, and a Chrome calculation using the containerized frontend and API |
| Static and build | Ruff passed. TypeScript and Vite production build passed |
| Workspace browser suite, 28 November | **3 passed** (`npx playwright test e2e/workspace.spec.ts`) against a fresh local API, Vite and migrated PostgreSQL. Desktop document edit → confirmation → comparison → review → approval → repeat export and reminder completion. CSV import → category → filter → reconciliation → row-error inspection and paging over 51 rows. Mobile navigation → simulated outage/retry → cited assistant answer and escalation → invalid input and successful calculation |

## Reproduce

From the backend directory install the project with its dev extras. Run the following against a freshly created disposable PostgreSQL database with a migration/test role. Set both `DATABASE_URL` and `PCA_TEST_DATABASE_URL` to its SQLAlchemy PostgreSQL URL. Without the latter, pytest explicitly skips the five live database checks. The three workflow checks create isolated schemas and start loopback-only API processes. The test role needs schema and role creation privileges. Existing fast suites explicitly inject memory services; the deployed API has no memory fallback.

```text
python -m alembic upgrade head
python -m alembic check
python -m pytest ../tests -q
ruff check app ../tests
```

From the frontend directory, with the backend Python environment available and `DATABASE_URL` pointing to a fresh migrated synthetic database, run the following. Playwright starts isolated servers on loopback ports 15173 and 18080. Set `PLAYWRIGHT_CHANNEL=chrome` to use an installed Chrome browser in place of downloading Chromium.

```text
npm ci
npm run build
npx playwright install chromium
npm run test:e2e
```

The restore script takes libpq source and empty destination URLs plus a passphrase through environment variables. It requires PostgreSQL client tools, Bash and OpenSSL. The local drill covers the database schema and synthetic data. Managed backup retention, recovery times at production scale and recovery of the remaining in-memory services remain open. Backup/restore and container/build evidence above is from 27 November; the 28 November checks verified PostgreSQL restart recovery, migrations, Ruff and workspace browser regressions.


## Persistence deployment notes

Apply `alembic upgrade head` before serving the updated workflow. The API uses the configured `DATABASE_URL` and one transaction per request, including export audit writes. Production users require an active provisioned user, tenant, owner membership and client profile; only the explicit development bypass seeds synthetic demo identities. `LIVE_FILING_ENABLED=true` remains rejected by configuration, and exports retain `DISABLED_IN_V1` and the draft-only disclaimer.

Migration 0004 cannot recover drafts previously held only in memory. Existing database approvals receive no inferred payload digest and cannot authorize export; create and explicitly review a new draft. Review any pre-existing duplicate approval rows before applying the new one-approval-per-draft constraint. The migration does not delete or rewrite approval history. Exact rule-pack bytes, durable source documents and production identity provisioning remain separate work.
