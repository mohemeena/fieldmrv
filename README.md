# FieldMRV

Evidence collection and a manager dashboard for small climate projects.

The interface now includes nine language choices, role-aware people profiles,
recent report summaries and configurable advisory AI review criteria. See the
[language, profile and review guide](docs/languages-profiles-review.md) for setup,
access rules, test results and localization limits.

The [latest follow-up results](docs/followup-results-2026-11-02.md) cover offline
readiness, correction requests, error monitoring, cloud backup restoration and
the remaining real-device, localization and deployment work.

## Run locally

```bash
docker compose up -d
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example .env
# Set SECRET_KEY in .env to a long random value before using login.
flask --app app db upgrade
flask --app app seed
flask --app app run --debug --port 5001
```

Open http://127.0.0.1:5001 and sign in:

| Username | Interface |
| --- | --- |
| farmer1 | Project evidence forms |
| projectmanager1 | Submitted activity dashboard |
| admin1 | Account and project access dashboard |

Use your separately saved credentials. Usernames and passwords are case-sensitive.

The seed command can be run again safely. It reuses existing demo users, projects,
and sites, preserves submitted activities, and does not reset existing password
hashes. Passwords are not displayed on the login page or printed by the seed command.

## Admin dashboard

Sign in as admin1 to create accounts (field worker, manager, or admin), deactivate
or reactivate accounts, create projects with an optional first site, and assign
or remove managers and workers. Assignments use each account's database role.
Managers and workers cannot use the admin interface or APIs. Deactivation blocks
new logins and existing sessions immediately; reactivation restores existing
project assignments. Admins cannot deactivate their own account.

Removing a project assignment or deactivating an account preserves all evidence.
Admins cannot edit submitted activities. The admin dashboard manages access;
the manager dashboard remains the interface for inspecting project evidence.

## Permissions and login

Usernames and PBKDF2 password hashes are stored in Postgres; plaintext passwords
are never stored. Login uses a signed HttpOnly, SameSite=Lax session cookie.
Forms and API writes require a CSRF token. The old X-User-Id header is ignored.
The database account role chooses the interface, and project membership controls
which projects and activities the user can access.

Farmers can submit batches for their assigned projects, retry their own immutable
submissions, and read their own activities. Managers can create projects/sites
and view all submissions in projects they manage, including previously collected
records. The dashboard offers project, site and status filters, quantity totals,
and details including notes and capture location. Managers can delegate reviews to active project managers, accept or reject reports,
and add issue flags with severity, resolution status, and notes. Open flags must be
resolved or dismissed before acceptance. Concurrent review edits require a refresh.
Workers can open **View my past reports** to see their own evidence and review results.

Field drafts, photos, project/site lists, and pending requests are saved in IndexedDB
by user ID. Open the form online once to install its offline shell. You can then
reload `/field` offline, save evidence, and queue a submission. Returning online
retries a pending request; the Retry button also sends the same UUID and payload.
Only server acknowledgement clears a pending record. An expired session preserves
the record: sign in as the same worker and retry. Only one draft/pending record per
account is supported; confirm it before starting the next record.

Draft changes automatically sync to a private account draft while connected (after
about one second of inactivity). Photos, GPS and pending requests are included.
Opening the form on another device restores the account draft without selecting a
file. A save-status message distinguishes device-only saving from account saving.
Offline edits sync on reconnect and retry periodically while the form is open.
Only changes confirmed as **Saved to your account** are available on another device.

Different devices use revision checks; conflicting edits preserve the local copy
and ask whether to use the account draft or keep the device's draft. Submitted
activities remain immutable. Confirmation clears the matching server draft using a
revision tombstone so older devices cannot silently restore it as a new draft.
Draft APIs are private to the signed-in worker, require CSRF for writes, and accept
incomplete forms while enforcing project access, safe sizes and photo formats.

File export/restore remains available under **Optional file backup**, but is no
longer required for normal recovery. Browser storage can still be cleared or evicted
before offline changes reach the server. Use a dedicated browser profile on shared
devices; signing out does not delete offline drafts.

For an existing installation, activate account draft saving once:

```bash
cd backend
source .venv/bin/activate
flask --app app db upgrade
```

Restart Flask and reload the field form online. The new service worker updates the
offline shell. The account currently stores one draft/pending record per worker.

See [phone and offline testing](docs/phone-offline-testing.md) for the manual checks.
GPS and service workers require localhost or HTTPS; a phone accessing a laptop's
LAN HTTP address cannot use these features.

Use these demo accounts locally. Before deployment, replace demo
credentials, use HTTPS with SESSION_COOKIE_SECURE, configure a strong SECRET_KEY,
and add login rate limiting and account/password management.

## Tests

```bash
cd backend
source .venv/bin/activate
python -m pytest -q
```

Tests use SQLite and cover login/logout, CSRF, role and project permissions,
worker record isolation, project-specific validation, photo access/limits, submission retries, repeatable seeding, admin-only access,
account activation, password validation/hashing, and project assignment/removal.

## Neon

Set DATABASE_URL in backend/.env using a postgresql+psycopg:// connection string
and sslmode=require, then run the migration and seed commands.


## Collection requirements

These templates define collection requirements, not certification against a carbon
credit methodology. Confirm protocol-specific measurements with the project manager
before using them for verification. Admin project creation supports all four types;
`flask --app app seed` creates assigned demo projects/sites for each type.

| Type | Required data | Required photo categories |
| --- | --- | --- |
| Biochar | Production date, feedstock, method, produced kg | Production, finished biochar |
| Forestry | Planting date, species, whole tree count, planted ha | Site, planted trees |
| Soil carbon | Activity date, practice, treated ha, sample reference, sample depth cm | Treated plot, soil sample |
| Cookstoves | Installation date, model, whole stove count, household and serial references | Installed stove, serial label |

Every submission requires site/project membership and a
capture timestamp with timezone. Dates must be valid and not in the future; capture
timestamps allow five minutes of clock drift. Quantities are finite, positive, and
at most one billion; counts must be whole numbers. GPS ranges are −90…90 and −180…180.
Text fields allow 200 characters; notes allow 4000. Project `evidence_config` can
increase `min_photos` (up to eight) and require supported optional fields.

Photos must cover every category with distinct files, two minimum by default, eight
maximum, each at most 10 MB. JPEG/PNG/WebP MIME and file signatures are checked.
Photo EXIF GPS is extracted and compared with the saved site point and allowed
distance. Browser GPS is optional and never substitutes for missing photo metadata.
Evidence is stored in the existing photos table as bounded base64 data, committing
atomically with the activity. Downloads enforce the same membership/worker ownership
rules as activity details. Managers see photos in record details. For large-scale
operation, replace this database storage with a durable object-store integration.

Run the frontend recovery tests from the repository root (requires Node):

```bash
node --test backend/tests/js/offline.test.cjs
```

## Project fields and invitations

Managers can use **Farmer form fields** in their dashboard to add, remove, or edit
project fields and mark them required or optional. Types are text, date, positive
number, and positive whole number. Keys must be unique lowercase identifiers;
labels are shown to workers. Photo evidence requirements and photo GPS checks remain enforced.
Field changes apply when workers refresh online; offline devices use their saved
configuration until reconnecting. Previously submitted report data is preserved.

Admins can invite up to 100 email addresses at once, select an account role, and
optionally assign projects. Recipients choose their own username and password.
Links expire after seven days, can be used once, and their tokens are stored only
as hashes. The invitation panel reports delivery results for each address; failed
addresses can be retried. Existing registered addresses are skipped.

Configure `PUBLIC_BASE_URL`, `SMTP_HOST`, `SMTP_FROM`, and your SMTP credentials
in `backend/.env`. SMTP uses STARTTLS on port 587 by default; set `SMTP_SSL=true`
and `SMTP_PORT=465` for implicit TLS. A configured mail service is needed for actual
email delivery. No emails are sent until an admin submits the invitation form.

Apply the new schema before starting the updated app:

```bash
cd backend
source .venv/bin/activate
flask --app app db upgrade
```

## Review history, corrections, and report exports

Install the updated requirements and apply all migrations (currently through `0009`) before running:

```bash
cd backend
source .venv/bin/activate
pip install -r requirements.txt
flask --app app db upgrade
```

Workers can flag issues on their own reports. Managers can add flags, delegate
reviews, request corrections by rejecting with instructions, and resolve/dismiss
flags with a note. Existing flags retain their IDs, creation details, and resolution
metadata. Unrelated review edits preserve earlier resolvers/timestamps. Every
submission, review, worker flag, and correction records an append-only timeline.
Legacy actions before this migration cannot be reconstructed and are identified
as such. Review revisions prevent stale edits from overwriting another reviewer.

A flagged or rejected report can be corrected using **My past reports**. The form
loads its data and photos for editing; individual photos can be added, previewed,
replaced, or removed. Submitting creates a linked new report and preserves the
original evidence. Each report can have one direct correction; later corrections
form a chain. Accepted reports must first be reopened for correction. New photo
GPS checks and a fresh review apply to the corrected report.

JPG/JPEG, PNG, WebP, and HEIC/HEIF originals are supported up to 10 MB per file and eight
photos per report. MIME aliases and missing browser MIME labels are normalized
using file signatures. HEIC/HEIF originals are preserved, with JPEG display previews generated after upload. Photo bytes
and metadata are preserved instead of recompressing them. A request is capped at
112 MB to accommodate base64 evidence; backups store photo bytes once and support
restoring large pending requests without changing their UUIDs.

Managers can export the current project/site/status view as CSV or PDF. Workers
can export their own reports. Exports include data, review history, flags and
resolutions, correction references, photo IDs, authenticated evidence URLs,
SHA-256 hashes, and GPS comparison snapshots. CSV cells protect against spreadsheet
formula injection. PDF notes and long text wrap across pages. Configure
`PUBLIC_BASE_URL` for evidence links that work outside the local machine.

An optional AI reviewer is available to managers and is disabled by default. It
suggests evidence-linked flags, records model/prompt provenance, and leaves final
decisions to humans. Photo contents are opt-in. See [AI reviewer setup and tests](docs/ai-reviewer.md).

See [the verification record](docs/verification-2026-10-27.md) for automated results,
repeatable browser tests, and the physical-phone checks that still need a device.

## Pilot readiness additions

Workers can queue up to eight reports on their current device, continue another
form offline, and resume submission photo uploads from the last acknowledged
chunk. Queued reports retain their UUID across retries. The active unfinished
draft can sync to the account; the queue remains device-only until confirmed.
Keep a draft backup and do not clear browser storage before confirmation.

Managers can configure numeric bounds, units and field help, target feedback to
specific fields or photos, and return reports for correction. Workers receive a
private inbox notification. Optional review emails use the retrying outbox worker;
enable and operate it using the deployment instructions. Photo decoding rejects
corrupt or oversized images, and review flags identify reused evidence and
suspicious photo dates. These warnings require human review.

Password recovery uses expiring single-use links and invalidates earlier sessions.
Authentication rate limits and deployment security headers are enabled. Apply
migration `0009` before starting the updated app.

See [HTTPS deployment and backup/restore](deployment/README.md), the
[synthetic evaluation protocol](evaluation/protocol.md), and
[final deliverables checklist](evaluation/final-deliverables.md).
Real phone testing, observed participant sessions, and a public hosting/domain
setup remain necessary. The synthetic rules baseline is a diagnostic, not a
measurement of real-world accuracy or participant performance.

## Translation API, photo storage and user trials

See [translation and storage setup](docs/translations-and-storage.md) for the server-side translation generator, native-speaker review export, offline catalog caching, and device storage controls. [User-trial materials](docs/user-trials/README.md) include role-specific tasks and an organization outreach draft. Provider configuration, native-speaker reviews, and real participant trials remain required.

## Guided reports and review queues

The farmer form now offers four guided steps, a pre-submission summary, local photo metadata previews and server-confirmed receipts. Managers have attention queues and project setup checks. See [workflow changes and verification](docs/workflow-improvements.md). No database migration is required.
