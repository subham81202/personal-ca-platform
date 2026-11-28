# Audit checklist

| Order | Work and acceptance criterion | Verification | Depends on |
|---|---|---|---|
| 1 | Inventory blueprint milestones and distinguish implemented paths from stubs | Compare blueprint, source, tests and CI | None |
| 2 | Establish a reproducible backend baseline | Run full pytest suite and configured Ruff gate | 1 |
| 3 | Check the container stack and database contract on isolated state | Compose config, Redis PING, migrations and metadata comparison | 2 |
| 4 | Correct reproducible import and tax-input defects | Focused positive and negative unit/API cases | 3 |
| 5 | Verify validation, explicit approval and repeat exports | Draft lifecycle regression cases and full backend suite | 4 |
| 6 | Verify the frontend against its API | Build and browser checks for all five workspaces, including mutation flows | 5 |
| 7 | Document evidence and remaining release gates | Reconcile matrix, change log and test results | 6 |

- [x] Foundation and infrastructure checkpoint. Built Compose images, checked both service endpoints, Redis, migrations, RLS and encrypted restoration.
- [x] Backend regression checkpoint. All 55 tests passed with the disposable PostgreSQL database. Ruff passed.
- [x] Browser and release-evidence checkpoint. Production build and all three browser journeys passed. Results and remaining blueprint work are in [the audit report](../docs/06-blueprint-audit.md).
