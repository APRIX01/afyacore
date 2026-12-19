# AFYACORE facility management system

AFYACORE is a responsive, single-facility healthcare operations application with a PostgreSQL data store and a static web client. The application follows the proposal's focused launch scope: patient identity and registration, appointments and queue status, clinical encounters, invoices and manual payment recording, pharmacy stock, laboratory requests and results, facility users, reports, and audit events.

The client is served by a Python WSGI application. PostgreSQL stores records, facility accounts, sessions, password hashes, stock movements and audit events. The supplied AFYACORE logo appears in the sign-in screen and workspace.

## Deploy with Docker Compose

Requirements: a Linux server with Docker Engine and the Docker Compose plugin, a public DNS name pointed at that server, and inbound TCP ports 80 and 443 available for the HTTPS proxy.

On Windows PowerShell, run ./setup.ps1 to collect facility and administrator details, generate database and signing secrets, and create an untracked .env file. Keep the generated initial administrator password in a password manager. On Linux or another host, copy .env.example to .env, replace every placeholder with strong unique values, and set the public DNS name and initial administrator details.

Start the application:

    docker compose up -d --build

After the first administrator signs in and changes the password, remove AFYA_BOOTSTRAP_PASSWORD, AFYA_BOOTSTRAP_EMAIL, AFYA_BOOTSTRAP_FACILITY_CODE, AFYA_BOOTSTRAP_FACILITY_NAME, and AFYA_BOOTSTRAP_ADMIN_NAME from .env, then run docker compose up -d to recreate the app without those bootstrap secrets. Compose treats these values as optional after first database initialization. Keep the database password, application database password, signing key, domain and timezone. Back up the PostgreSQL volume using a separately secured backup process before upgrades or restores.

The public endpoint is the configured DNS name. Caddy obtains and renews HTTPS certificates. The app and database ports are not published to the host; the application connects as a restricted PostgreSQL role. Migrations run automatically at app startup.

## Local development

Set DATABASE_URL, AFYA_SECRET_KEY (at least 32 random characters), AFYA_COOKIE_SECURE=false, and the four AFYA_BOOTSTRAP values in the shell, start a local PostgreSQL database, then run python -m pip install -r requirements.txt and python -m app. Open http://127.0.0.1:8000. Never use the development cookie setting on a public endpoint.

For a local Docker sign-in workspace, create an ignored `.env.local` with unique secrets and bootstrap details, then run `docker compose --env-file .env.local -f docker-compose.yml -f docker-compose.local.yml up --build -d db app`. The local override binds the app only to `127.0.0.1:8000` and disables secure cookies only for localhost. It does not start the public HTTPS proxy.

## Security included

- Per-facility data scoping in record queries and composite foreign keys for patient relationships
- Passwords stored as salted PBKDF2-HMAC-SHA256 hashes; new staff accounts must change their initial passwords
- Two-step sign-in with authenticator apps (TOTP) and single-use recovery codes; a facility can require it for all staff; admins can reset a staff member's password or two-step sign-in
- Password reset by emailed link (single use, 30 minutes) when SMTP is configured
- Eight-hour server-side sessions, HttpOnly and SameSite=Strict cookies, CSRF tokens for mutations, and database-backed login throttling
- Server-enforced role permissions for patient, appointment, clinical, billing, pharmacy, laboratory, reports and staff workflows
- Patient demographics returned with role-based field minimization
- Audit records for data snapshots, sign-ins, sign-outs and changes; clinical text is excluded from audit metadata
- Parameterized SQL, request-size limits, security response headers, non-root app container, private database network and HTTPS reverse proxy
- Stock is dispensed only against an active prescription; stock movements and manually recorded payments are explicit audited actions
- Large record lists load in permission-checked pages of up to 100 items
- M-Pesa and SMS run in clearly labelled test mode until their keys are set; SHA eligibility is recorded manually; WhatsApp is not connected

## Deployment boundary

This is a deployable first release, not a claim of healthcare regulatory certification or readiness for unrestricted live-patient use. Before a facility loads real health data, complete its DPIA and privacy review, confirm applicable approvals, validate workflows with qualified clinicians, review role and retention policies, turn on the nightly encrypted backups (docs/BACKUPS.md) and practise a restore, arrange independent security testing, and establish incident response and support. The app does not yet provide a patient portal/mobile apps, electronic SHA claim submission or live eligibility checks, medication interaction checks, WhatsApp delivery, FHIR/DICOM exchange, or data migration tools. M-Pesa and SMS need your own provider accounts and keys before they send anything. Clinical content remains the responsibility of qualified professionals.

## Kenya operations features

| Feature | Where | Notes |
|---|---|---|
| M-Pesa STK push | Billing → "Pay with M-Pesa" | Partial payments supported; the invoice shows Part-paid until the balance is cleared. |
| SHA claims | SHA claims page; SHA number on registration and in the patient drawer | Statuses Draft → Submitted → Approved/Rejected → Paid, with JSON/CSV export. Claims are prepared here and submitted through the facility's own SHA channel. AFYACORE is not SHA-certified. |
| SMS reminders | Reminders page | Templates: appointment reminder, missed-visit recall, immunisation due, results ready, follow-up due. Consent required. Messages never contain diagnoses or results. |
| Offline mode | Automatic | New patients, encounters and check-ins made offline are kept in the browser (IndexedDB) and replayed in order with an idempotency key when the connection returns. Reads use the last loaded data. |
| Pharmacy stock | Stock & expiry page, dashboard alerts | Batches with expiry, first-expiry-first-out dispensing (expired batches are never used), low-stock thresholds, 90-day expiry alerts, reasoned adjustments. |
| MOH reports | MOH reports page | 705A (under 5), 705B (5 and over) morbidity and a 717-style workload summary per month, with CSV and print view, for entry into KHIS. |
| Triage and queue | Check-in, My day queue, `/queue-display` | Emergency/Urgent/Routine ordering and a daily queue number. The waiting-room screen shows numbers and rooms only, never names. |
| Mother & child | Mother & child page and patient drawer | ANC profile with EDD (LMP + 280 days) and the WHO 8-contact schedule; growth monitoring with a weight-for-age chart; Kenya KEPI schedule from date of birth. |

### Entering keys in the app

A facility administrator can open **Settings → Integrations** to enter the M-Pesa (Daraja) and Africa's Talking settings without editing `.env`:

- Values saved there override the server `.env` values for that facility and apply immediately, with no restart. Each field shows whether its value comes from the app or from `.env`, and each integration shows Test mode, Sandbox or Live.
- Consumer key, consumer secret, passkey and the Africa's Talking API key are encrypted with AES-256-GCM before they are stored. After saving, only "Saved · ends in 1234" is shown, with **Replace** and **Clear** buttons. Leaving a field blank keeps the saved value. Secrets are never logged, and the audit log records only which fields changed.
- The encryption key comes from `AFYA_SECRETS_KEY` when it is set (recommended, at least 32 characters). Otherwise it is derived from `AFYA_SECRET_KEY` with HKDF. If you change whichever key is in use, the saved keys must be entered again.
- **Test connection** asks Daraja for an access token for the chosen environment, or reads the Africa's Talking account balance, and can send one test SMS to a number you enter. It does not move money.
- Only facility administrators can see or change these settings.

### Test (stub) modes

- **M-Pesa:** test mode runs while any of `MPESA_CONSUMER_KEY`, `MPESA_CONSUMER_SECRET`, `MPESA_SHORTCODE`, `MPESA_PASSKEY` or `MPESA_CALLBACK_URL` is empty. Requests are recorded with a `ws_STUB_` reference and no phone is prompted. A facility administrator can press **Simulate payment** (labelled TEST) to run the same callback logic. Set `MPESA_ENV=sandbox` with Daraja sandbox keys first, then `production`.
- **M-Pesa callback:** set `MPESA_CALLBACK_URL` to your public HTTPS base, for example `https://health.example.com/api/mpesa/callback`. The app appends a secret path segment derived from `AFYA_SECRET_KEY`, so rotating that key changes the callback path. Callbacks are idempotent and duplicate receipts are ignored.
- **SMS:** `SMS_PROVIDER=stub` (default) writes each message to the send log as "Not sent · test mode". Set `SMS_PROVIDER=africastalking` with `AT_USERNAME`, `AT_API_KEY` and optionally `AT_SENDER_ID` to send. Use `AT_USERNAME=sandbox` for the Africa's Talking sandbox.
- **SHA eligibility:** there is no SHA connection. Staff record the result of their own check as Eligible or Not eligible.
- Settings → Account shows the current mode of each integration to administrators. Credentials are never shown or logged.

### Waiting-room display

An administrator opens Settings and chooses **Create display link**. Open that link (`/queue-display#t=…`) on the waiting-room screen. The token stays in the URL fragment, is sent only as a request header, and is stored hashed. Creating a new link turns off the old one.

## Tests

The account security tests need a throwaway PostgreSQL database (they drop and recreate its public schema):

```bash
pip install -r requirements.txt pytest
TEST_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/afya_test python -m pytest tests -q
```

GitHub Actions runs them on every push (`.github/workflows/tests.yml`).

## Backups

See [docs/BACKUPS.md](docs/BACKUPS.md): nightly encrypted dumps from GitHub Actions, an automatic restore check, and how to restore.

## Main files

- app.py: WSGI app, authentication, API, authorization, audit and bootstrap
- migrations/001_initial.sql: PostgreSQL schema
- app.js, index.html, styles.css: responsive facility interface
- Dockerfile, docker-compose.yml, Caddyfile: container and HTTPS deployment
- setup.ps1: Windows first-deploy secret and facility setup
