# Verification record - October 27, 2026

## Pilot follow-up

- **96 API tests passed** and **25 frontend/offline tests passed** after the pilot
  additions. New coverage includes chunk offsets and replay, checksums, expiry,
  ownership, immutable finalization, image decoding, configurable bounds, evidence
  reuse and dates, targeted review feedback, private notifications, mocked email
  outbox delivery, password-reset replay/session invalidation, login limits,
  production settings and administrator bootstrap.
- All migrations **0001–0009** and the existing plus five new pilot workflows
  passed against a disposable PostgreSQL database, which was then removed.
  Migration 0009 was also applied to the local development database.
- The complete checked-in Chrome mobile suite passed: three touch layouts,
  worker correction/photos/PDF, manager map/review/CSV, offline reload/retry,
  two-report queue persistence, interrupted chunk resume without retransmitting
  chunk zero, configurable field bounds/site creation, targeted feedback and
  worker inbox. These are emulated devices, not physical-phone results.
- The production container built successfully and its health endpoint, non-root
  process and security headers passed a local smoke check. Public TLS/DNS hosting
  has not been configured or verified.
- A private development database backup was restored into a temporary database:
  four reports, four photos, migration 0009, and zero photo-hash mismatches.
  The rehearsal did not replace the live database.
- The deterministic 40-case synthetic rules evaluation produced TP=32, FP=0,
  FN=4, TN=4 (precision 1.00, recall 0.889). The four misses were contradictory
  free-text notes. No live AI calls or participant observations are represented.
  See [protocol and limits](../evaluation/protocol.md).

The earlier record below describes the pre-pilot baseline; its test counts are
superseded by the follow-up above. Physical iPhone/Safari and Android/Chrome
checks and real participant sessions remain outstanding.

## Verified automatically

- **85 API tests passed** against SQLite: authentication, CSRF, project/worker
  isolation, data validation, GPS extraction/comparison, idempotent submissions,
  flags and resolution history, corrections, account drafts, invitations, exports,
  CSV formula protection, and long/empty PDF reports.
- **22 frontend/offline tests passed**: reload recovery, account-draft conflicts,
  lost acknowledgements, photo additions/replacements/removals, duplicate/count
  limits, stale correction recovery, and large pending-backup rehydration.
- **PostgreSQL:** all migrations (0001-0008) applied to an empty disposable local
  database. Correction/retry, stable flag history and reopening, human-flag
  permission/idempotency, and export isolation workflows passed against PostgreSQL.
  Mocked AI idempotency, stale-result handling, and running-request leases also
  passed against PostgreSQL. The temporary database was then removed. Migration 0007 also applies to existing
  version-0006 installations without rewriting their submitted evidence.
- **Chrome touch/mobile emulation:** 360x740, iPhone-13-sized and 768x1024 layouts
  passed JPG upload, uppercase `.JPG` replacement, preview, and removal with no
  page JavaScript errors or horizontal overflow in the tested field layout.
- **Worker mobile workflow:** correction load, quantity edit, photo replacement,
  linked resubmission, human flag, and PDF download passed.
- **Manager mobile workflow:** site map pin/save, human flag resolution, report
  acceptance, resolution timeline, and filtered project CSV download passed.
- **Offline mobile workflow:** cached form reload, retained fields/photos, queued
  request surviving another reload, and confirmation after reconnect passed.
- **PDF visual inspection:** a two-page report containing long notes, accented
  names, literal HTML-like characters, flags, hashes, GPS results, and evidence
  links was rendered and inspected. Notes split across pages without clipping;
  headings, reference text, page numbering and footer remained legible.

These checks use synthetic users and evidence. Automated invitation tests mock
email delivery; these test runs do not send emails.

## Repeatable commands

From the repository root:

```bash
PYTHONPATH=backend backend/.venv/bin/python -m pytest -q
node --test backend/tests/js/offline.test.cjs
```

For the optional PostgreSQL integration checks, start Docker Desktop and the local
PostgreSQL service first. The script refuses a configured remote database, creates
its own uniquely named database, runs migrations and critical tests there, and
removes that database in a `finally` block:

```bash
docker compose up -d
PYTHONPATH=backend:backend/tests backend/.venv/bin/python backend/tests/postgres_check.py
```

For browser checks, install Node.js and Google Chrome, then install the test-only
dependency:

```bash
npm --prefix backend/tests/browser install
```

In one terminal, run the isolated fixture. It uses a temporary SQLite database,
synthetic demo accounts, and a mocked email sender. It binds only to localhost
port 5063 and writes fixtures/screenshots/downloads under `/tmp/fieldmrv-browser`.
Restart this fixture before each complete browser-suite run:

```bash
PYTHONPATH=backend:backend/tests backend/.venv/bin/python backend/tests/browser/serve.py
```

In another terminal:

```bash
npm --prefix backend/tests/browser test
```

Set `CHROME_PATH` if Chrome is installed in an unusual location. Set
`FIELD_MRV_TEST_DIR` consistently in both terminals to change the artifact folder.
The suite intentionally runs worker, manager, and offline flows in that order.

## Physical phone checks still outstanding

Chrome emulation is not real iPhone/Safari or Android camera testing. Use the
[phone checklist](phone-offline-testing.md) on a trusted HTTPS deployment and
record actual phone model, OS/browser, project type, record ID, and pass/fail.
Camera permissions, native gallery/file pickers, EXIF retention, HEIC handling,
iOS downloads/share sheets, browser storage eviction, and real network switching
still require physical devices. JPEG/PNG/WebP originals are supported; HEIC must
be exported as JPEG. Missing metadata produces a review flag, never a false GPS
match.

## Optional AI reviewer follow-up

The optional AI reviewer is implemented and defaults to disabled. Nineteen new API
cases cover manager authorization, CSRF, configuration, photo opt-in, structured
findings, actual evidence references, refusal/partial/invalid responses, idempotent
requests, a single running lease, stale results, revoked access, reserved flag
prefixes, and human resolution. All provider calls are mocked.

The phone-sized AI browser test passed disabled setup, metadata-only default,
mocked finding display, a human acceptance guard, dismissal with a note, and model/
prompt provenance in the timeline. It also verifies manual review controls remain
usable after an AI result reloads the report.

Migration 0008 was verified on disposable PostgreSQL and applied locally. No real
provider request was made: `OPENAI_API_KEY` is not configured locally and AI review
remains disabled. See [setup, data sharing, and AI tests](ai-reviewer.md). These
checks verify integration behavior; representative real-model evaluations are
still needed before relying on suggestion quality.
