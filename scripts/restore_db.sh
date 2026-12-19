#!/usr/bin/env bash
# Restore an encrypted AFYACORE backup into an EMPTY database.
# Usage: RESTORE_DATABASE_URL=... BACKUP_PASSPHRASE=... scripts/restore_db.sh backups/afyacore-YYYYMMDDTHHMMZ.dump.gpg
# Never point this at the live database: restore into a new Neon branch or a fresh database, check it,
# then switch the app's DATABASE_URL over.
set -euo pipefail
file="${1:?Give the .dump.gpg file to restore}"
: "${RESTORE_DATABASE_URL:?Set RESTORE_DATABASE_URL to an empty database}"
: "${BACKUP_PASSPHRASE:?Set BACKUP_PASSPHRASE}"

existing="$(psql "$RESTORE_DATABASE_URL" -Atc "SELECT count(*) FROM information_schema.tables WHERE table_schema='public'")"
if [ "$existing" != "0" ]; then
  echo "The target database already has $existing tables. Restore only into an empty database." >&2
  exit 1
fi

gpg --batch --decrypt --pinentry-mode loopback --passphrase-fd 3 "$file" 3<<<"$BACKUP_PASSPHRASE" \
  | pg_restore --no-owner --no-privileges --exit-on-error --dbname "$RESTORE_DATABASE_URL"

psql "$RESTORE_DATABASE_URL" -Atc "SELECT 'facilities: '||count(*) FROM facilities UNION ALL SELECT 'patients: '||count(*) FROM patients UNION ALL SELECT 'latest audit event: '||coalesce(max(occurred_at)::text,'none') FROM audit_logs"
