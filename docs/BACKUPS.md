# Database backups

AFYACORE's data lives in one PostgreSQL database (Neon on the current Vercel setup). The Digital Health
(Health Information Management Procedures) Regulations 2025, reg. 12(e), expect regular backups that are
encrypted and stored securely, and health records must be kept for at least 20 years.

Neon's free plan only keeps a short restore window, so do not rely on it. This repository adds a nightly backup:

1. `.github/workflows/backup.yml` runs every night at 01:00 East Africa Time (and on demand from the Actions tab).
2. `scripts/backup_db.sh` dumps the database and encrypts it with AES-256 using your passphrase.
3. The same run restores the encrypted file into a scratch database and counts facilities and patients,
   so a broken backup fails the run (GitHub emails you when a scheduled run fails).
4. The encrypted file is kept as a GitHub artifact for 30 days and, if you set up a bucket, copied off-site.

## One-time setup (GitHub → repository → Settings → Secrets and variables → Actions)

| Secret | Value |
| --- | --- |
| `BACKUP_DATABASE_URL` | The **unpooled** Neon URL (`DATABASE_URL_UNPOOLED` in Vercel's environment variables) |
| `BACKUP_PASSPHRASE` | A long random passphrase (at least 24 characters). Store it in a password manager **and** on paper. Without it no backup can be restored. |

Optional, for long-term off-site copies (recommended before real clinics use the system):

| Secret | Value |
| --- | --- |
| `BACKUP_S3_BUCKET` | Bucket name, e.g. `afyacore-backups` |
| `BACKUP_S3_ENDPOINT` | For Cloudflare R2: `https://<account-id>.r2.cloudflarestorage.com`; for Backblaze B2: `https://s3.<region>.backblazeb2.com`; leave empty for AWS S3 |
| `BACKUP_S3_ACCESS_KEY_ID` / `BACKUP_S3_SECRET_ACCESS_KEY` | A key that can only write to that bucket |

Turn on the bucket's object lock or versioning, and a lifecycle rule (for example keep dailies 35 days,
and the first backup of each month for 20 years), so a stolen key cannot delete your history.

Then open **Actions → Nightly database backup → Run workflow** once and check it goes green.

## Restoring

Never restore over the live database. Restore into a fresh one, check it, then point the app at it.

1. Download the `.dump.gpg` file (from the Actions run's artifacts or your bucket).
2. Create an empty database: in Neon, create a new branch or database; locally, `createdb afya_restore`.
3. Run, with PostgreSQL 18 client tools (match or exceed the server version; the live Neon database runs 18) and gpg installed:

   ```bash
   RESTORE_DATABASE_URL='postgresql://...' BACKUP_PASSPHRASE='...' scripts/restore_db.sh afyacore-YYYYMMDDTHHMMZ.dump.gpg
   ```

4. It prints the number of facilities and patients and the newest audit event, so you can see how recent the copy is.
5. Change `DATABASE_URL` and `DATABASE_URL_UNPOOLED` in Vercel to the restored database and redeploy.

Practise this once a quarter and write down how long it took.
