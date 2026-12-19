#!/usr/bin/env bash
# Encrypted PostgreSQL backup for AFYACORE.
#
# Needs: pg_dump (same major version as the server or newer), gpg.
# Environment:
#   BACKUP_DATABASE_URL  direct (unpooled) connection string, e.g. Neon's DATABASE_URL_UNPOOLED
#   BACKUP_PASSPHRASE    long random passphrase; without it a backup cannot be restored, so keep it
#                        somewhere safe outside the hosting account (password manager, printed copy)
#   BACKUP_DIR           where to write the file (default ./backups)
# Optional off-site copy to any S3-compatible storage (Cloudflare R2, Backblaze B2, AWS S3):
#   BACKUP_S3_BUCKET, BACKUP_S3_ENDPOINT, AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY
set -euo pipefail

: "${BACKUP_DATABASE_URL:?Set BACKUP_DATABASE_URL to the unpooled database URL}"
: "${BACKUP_PASSPHRASE:?Set BACKUP_PASSPHRASE}"
if [ "${#BACKUP_PASSPHRASE}" -lt 24 ]; then
  echo "BACKUP_PASSPHRASE must be at least 24 characters." >&2
  exit 1
fi

dir="${BACKUP_DIR:-backups}"
mkdir -p "$dir"
stamp="$(date -u +%Y%m%dT%H%MZ)"
file="$dir/afyacore-$stamp.dump.gpg"

# Custom-format dump (compressed, restorable table by table), encrypted with AES-256 before it touches disk.
pg_dump --format=custom --no-owner --no-privileges "$BACKUP_DATABASE_URL" \
  | gpg --batch --yes --symmetric --cipher-algo AES256 --pinentry-mode loopback \
        --passphrase-fd 3 --output "$file" 3<<<"$BACKUP_PASSPHRASE"

size="$(wc -c <"$file")"
if [ "$size" -lt 1024 ]; then
  echo "Backup file is suspiciously small ($size bytes)." >&2
  exit 1
fi
sha256sum "$file" | tee "$file.sha256"

if [ -n "${BACKUP_S3_BUCKET:-}" ]; then
  endpoint_args=()
  [ -n "${BACKUP_S3_ENDPOINT:-}" ] && endpoint_args=(--endpoint-url "$BACKUP_S3_ENDPOINT")
  aws "${endpoint_args[@]}" s3 cp "$file" "s3://$BACKUP_S3_BUCKET/daily/$(basename "$file")" --only-show-errors
  aws "${endpoint_args[@]}" s3 cp "$file.sha256" "s3://$BACKUP_S3_BUCKET/daily/$(basename "$file").sha256" --only-show-errors
  echo "Uploaded to s3://$BACKUP_S3_BUCKET/daily/"
fi
echo "$file"
