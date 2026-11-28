# Tax, assistant, compliance and assisted-return audit

28 November 2026 update. This review used synthetic records and the bundled TY-2026-27 test rule pack. Its metadata records `ca_reviewed=false`. The results establish software behavior within that fixture.

| Blueprint requirement | Verified implementation | Remaining release work |
|---|---|---|
| Versioned deterministic calculation | Decimal arithmetic, input snapshots, age-specific slabs, rebate/marginal relief, cess, payments, refunds, eligibility escalation, and a SHA-256 pack digest | Obtain CA-reviewed rule parameters and independently calculated fixtures. Archive exact pack bytes; input and result snapshots now persist in PostgreSQL. Exercise the release approval path for a reviewed pack. |
| Recommendations and evidence | Old/new regime comparisons, conditional 80C/80D scenarios, evidence gaps and unsupported-case handling | Extend source attribution and evidence tracking to individual facts and corrections. Validate scenario assumptions and restrictions with a reviewer. |
| Tax knowledge | Local lexical search over five curated passages, citation ID filtering, SHA-256 integrity checks, refusal, redaction, and escalation cases | Establish authoritative source provenance and effective dates. Evaluate answer relevance on paraphrases and unrelated questions. LLM integration, ingestion and database search remain roadmap items. |
| Compliance | Five seeded tasks per tenant, sorted due dates, completion and audit events | Verify deadlines and eligibility per taxpayer. Implement notification delivery and durable history. |
| Assisted return | Test-only ITR-1 draft, preview, internal nested schema, taxpayer confirmations, repeated approved exports across API restarts, append-only approval records and tenant checks | Validate official schema versions before any official-format claim. Filing stays disabled. |

## Changes and test coverage

- Restricted case and assistant request periods to the bundled year, including its FY alias. Explicit missing rule-pack paths now raise an error. Prior behavior silently chose the default pack.
- Constrained monetary inputs to 18 digits and two fractional places. An invalid confirmed amount, mismatched confirmed year or metadata-only document cannot create a case. Manual salary changes invalidate the salary-evidence match.
- Changed partial updates to merge supplied fields, clear stale calculations from the current case view, and preserve the version on retries. Each calculation includes its input snapshot.
- Blocked comparison recommendations when either regime requires escalation. Salary evidence checks now use the confirmed salary and document type.
- Verified the recorded passage hash against the registry content on load. This detects changed passage text relative to the local manifest.
- Added the review payload to draft creation and list responses. Validation checks nested sections, monetary representations and rule metadata. Retrying validation or approval preserves the original approval and repeat exports remain stable. Completing a compliance task twice preserves its completed state.
- Applied automatic lint fixes in the reviewed modules for import order, timezone aliases and Decimal constants.

## Execution

From the project root with `PYTHONPATH=backend`:

```
python -m pytest -q tests/regression tests/unit/test_planning_and_returns.py tests/security/test_ai_assistant_eval.py tests/security/test_vertical_slice_and_isolation.py tests/integration
```

The original 27 November focused run passed 32 tests. The new workflow integrity tests exercise unsupported years, negative/excessive/sub-paise monetary amounts, partial updates and retry behavior, return preview/approval/export, malformed nested draft data, missing pack files, altered passage hashes and the confirmed-document bridge. The integration suite includes document import through approved draft export via FastAPI TestClient. Browser and infrastructure results are recorded separately.

Calculations and curated passages still require professional review. The assistant returns retrieved text by token overlap and can select a weak match. A content hash confirms local integrity only. The 28 November full suite passed 58 tests with no skips, including real API restart/export recovery, concurrent approval retries, transaction rollback and RLS checks. Tax/return state and its audit trail now persist in PostgreSQL; other services still use dictionaries and an in-memory audit log. Exact rule-pack bytes are not yet archived. See [the implementation audit](06-blueprint-audit.md) for reproducible commands and migration boundaries.
