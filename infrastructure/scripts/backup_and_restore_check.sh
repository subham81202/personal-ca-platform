#!/usr/bin/env bash
set -euo pipefail

# Encrypted PostgreSQL backup + isolated restoration verification drill.
# Requires: DATABASE_URL, RESTORE_TEST_DATABASE_URL, BACKUP_PASSPHRASE

: "${DATABASE_URL:?DATABASE_URL is required}"
: "${RESTORE_TEST_DATABASE_URL:?RESTORE_TEST_DATABASE_URL is required}"
: "${BACKUP_PASSPHRASE:?BACKUP_PASSPHRASE is required}"

TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
WORKDIR="$(mktemp -d)"
trap 'rm -rf "$WORKDIR"' EXIT

DUMP_FILE="$WORKDIR/personal_ca_${TIMESTAMP}.dump"
ENC_FILE="$WORKDIR/personal_ca_${TIMESTAMP}.dump.enc"

# An empty destination also protects the source when two URLs alias the same database.
relations=$(psql "$RESTORE_TEST_DATABASE_URL" -XAt -v ON_ERROR_STOP=1 -c "
SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname NOT LIKE 'pg_%' AND n.nspname <> 'information_schema'
AND c.relkind IN ('r', 'p', 'S', 'v', 'm', 'f');")
if [[ "$relations" != 0 ]]; then
    echo "Restore requires a newly created empty verification database." >&2
    exit 1
fi

echo "[1/4] Creating compressed PostgreSQL dump..."
pg_dump --format=custom --no-owner --no-acl "$DATABASE_URL" --file="$DUMP_FILE"

echo "[2/4] Encrypting backup artifact (AES-256-CBC + PBKDF2)..."
openssl enc -aes-256-cbc -pbkdf2 -salt -in "$DUMP_FILE" -out "$ENC_FILE" -pass env:BACKUP_PASSPHRASE
rm -f "$DUMP_FILE"

echo "[3/4] Decrypting and restoring into isolated verification database..."
openssl enc -d -aes-256-cbc -pbkdf2 -in "$ENC_FILE" -out "$DUMP_FILE" -pass env:BACKUP_PASSPHRASE
pg_restore --single-transaction --no-owner --no-acl --dbname="$RESTORE_TEST_DATABASE_URL" "$DUMP_FILE"

echo "[4/4] Verifying core tables and RLS policies in restored database..."
psql "$RESTORE_TEST_DATABASE_URL" -X -v ON_ERROR_STOP=1 <<'SQL'
DO $$
BEGIN
    IF to_regclass('public.audit_events') IS NULL OR to_regclass('public.tax_cases') IS NULL
        OR to_regclass('public.transactions') IS NULL THEN
        RAISE EXCEPTION 'Core tables missing after restore';
    END IF;
    IF EXISTS (
        SELECT FROM information_schema.columns col
        JOIN pg_class c ON c.oid = to_regclass(format('public.%I', col.table_name))
        WHERE col.table_schema = 'public' AND col.column_name = 'tenant_id'
          AND (NOT c.relrowsecurity OR NOT c.relforcerowsecurity OR NOT EXISTS (
              SELECT FROM pg_policy p WHERE p.polrelid = c.oid
                AND p.polname = 'tenant_isolation_' || col.table_name
          ))
    ) OR NOT EXISTS (
        SELECT FROM pg_trigger WHERE tgrelid = 'public.audit_events'::regclass
          AND tgname = 'trg_audit_events_append_only' AND tgenabled IN ('O', 'A')
    ) THEN
        RAISE EXCEPTION 'Tenant policies or audit trigger missing after restore';
    END IF;
END;
$$;
SQL

echo "Backup and restoration drill completed successfully at $(date -u +%Y-%m-%dT%H:%M:%SZ)."
