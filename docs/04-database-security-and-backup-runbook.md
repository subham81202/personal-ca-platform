# Phase 3: Database, Security & Backup Runbook

**Project:** AI-Powered Personal CA Platform (India-First)  
**Phase:** 3 — Database & Security Foundation  
**Date:** 23 November 2026  

## 1. Schema & Monetary Invariants
- **UUID Primary Keys:** Every table across Identity, Accounting, Documents, Tax, and Operations uses `UUID` primary keys. PAN is never used as a primary key.
- **Fixed-Precision Money:** All monetary columns (`transactions.amount`, `recommendations.estimated_tax_delta`) use PostgreSQL `NUMERIC(14, 2)` and Python `Decimal`. Binary floats are banned by automated schema invariant tests.
- **Idempotency:** `transactions` enforces `UNIQUE (tenant_id, account_id, source_ref)` and `background_jobs` enforces `UNIQUE (tenant_id, idempotency_key)` so retries never duplicate records.

## 2. Multi-Tenant Isolation (Defense in Depth)
1. **OIDC JWT Boundary:** `app.core.security.get_current_principal` validates bearer JWTs against the managed OIDC provider's JWKS endpoint, enforces MFA (`amr` / `mfa_verified`), and derives `tenant_id` strictly from verified token claims.
2. **Application Layer:** Every resource access calls `assert_tenant_access(principal, resource_tenant_id)`.
3. **Database Layer (PostgreSQL RLS):** Migration `0002_rls_and_audit_immutability.py` enables and forces Row-Level Security (`FORCE ROW LEVEL SECURITY`) on all 26 tenant-owned tables using `app.current_tenant_id` set per transaction via `set_tenant_context()`.

## 3. Sensitive Identifier & Audit Controls
- **PAN Minimization & Encryption:** `FieldEncryptor` (`app/core/crypto.py`) stores PAN only as version-prefixed ciphertext (`v1:<fernet_token>`), a tenant-scoped HMAC-SHA256 blind index for exact lookups, and a masked display string (`ABXXXXXX1F`).
- **Append-Only Audit Trail:** PostgreSQL trigger `trg_audit_events_append_only` blocks any `UPDATE` or `DELETE` on `audit_events`. `sanitize_audit_metadata()` strips forbidden keys (`pan`, `aadhaar`, `token`, `raw_document`) and redacts PAN/Aadhaar patterns before persistence.
- **Retention & Erasure:** Retain security and audit logs (with zero raw PII payloads) for at least **180 rolling days** in an Indian cloud region per CERT-In directions; process DPDP user erasure requests by deleting/anonymizing personal profile/document rows while preserving non-PII audit metadata.

## 4. Private Storage & Backup Restoration
- **Private storage integration:** The development adapter generates a tenant-scoped key and a placeholder URL with expiry metadata. Production requires an authenticated object-store adapter, actual signed URLs, expiry verification and a private bucket.
- **Encrypted Backups & Drills:** Run `infrastructure/scripts/backup_and_restore_check.sh` on a recurring schedule against an isolated staging database to verify encrypted dump creation, decryption, `pg_restore`, and RLS policy preservation.
- **Initial Recovery Targets (MVP):** RPO ≤ 24 hours (or ≤ 5 minutes with managed PostgreSQL PITR); RTO ≤ 2 hours.
