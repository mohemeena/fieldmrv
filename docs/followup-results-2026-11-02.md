# Follow-up results — November 2, 2026

## Implemented

- The collection page shows offline readiness from the current cached app shell,
  saved project/site catalogue and successful IndexedDB saving. It displays the
  last successful account-draft sync, waiting report count and draft conflicts.
  It does not equate internet connectivity with offline readiness. Readiness is
  not a guarantee against future browser storage eviction; backups remain needed.
- Service-worker updates use only the current shell cache and remove older app
  shell caches, leaving drafts and unrelated caches alone.
- **My past reports → Reports needing changes** lists current rejected reports
  across assigned projects, with manager instructions, returner and report/correction
  links. Superseded originals, other workers and revoked projects are excluded.
  Up to 100 requests are shown, with an explicit limit message.
- Offline readiness, correction actions, storage failures, login errors and
  recovery controls have expanded translations. The dictionary now has 166
  entries across nine languages. Static fallback candidates are inventoried in
  `evaluation/results/2026-11-02-localization.json`; this is not full localization
  or linguistic-quality certification. Dynamic API errors and custom text also
  need review. Native-speaker review remains necessary.
- `/ready` verifies the database/schema, while `/health` remains process liveness.
  Unexpected errors have request references and sanitized logs. Compose uses the
  database readiness check. External uptime alerts have not been configured.
- Project settings are disabled while loading another project, preventing edits
  from being applied while the displayed settings still belong to the old project.

## Verification results

- **106 API tests passed**, including correction privacy/membership/supersession,
  readiness failure, request references and checks that private exception messages
  are not logged.
- **25 frontend/offline tests passed**, including neutral offline shells, current
  cache selection and removal of only obsolete app shell caches.
- Chrome touch/mobile workflows passed for photo replacement, corrections,
  manager review/map/exports, offline recovery, multiple queued reports, chunk
  resume, nine language options, Urdu RTL, offline language persistence, profiles
  and AI criteria. Additional readiness tests remove a cached asset, simulate
  IndexedDB quota errors, restore saving, reload offline and inspect the current
  correction requests. These are emulated devices, not physical iPhone/Android tests.
- Final Docker image built. Local container checks: non-root UID 10001, liveness
  200, missing-schema readiness 503, initialized-schema readiness 200, request
  reference header present. Deployment Compose configuration validates.
- The configured Neon database passed readiness. Encrypted SMTP connection and
  authentication passed. **No email was sent**, so inbox delivery and public link
  behavior are not established by this check. Automated invitation/reset tests
  mock delivery.
- A private cloud database backup restored successfully in a disposable database:
  **one report, two photos, migration 0009, zero photo-hash mismatches**. Verified
  archive: `backups/neon-2026-11-02-verified.dump` (private and gitignored). The first
  rehearsal required a portability fix to exclude source ownership/ACLs; the
  successful rehearsal used a fresh archive and did not modify Neon.

## AI evaluation

The 40-case synthetic rules benchmark was rerun through the actual APIs in an
isolated database: TP=32, FP=0, FN=4, TN=4; precision=1.00, recall=0.889, F1=0.941.
All four misses were contradictory-note cases. There are only four clean cases,
so zero false flags here cannot establish a real-world false-positive rate.

The evaluation now separates rule detections and additional AI detections, records
provider failures, breaks results down by case/project type and lists misses.
See `evaluation/results/2026-11-02-rules.json`. This is report-level detection;
an unrelated flag can count, so it does not measure correctness of every finding.
The API key is not configured and AI is disabled: **no live model accuracy was
measured and no live model calls were made**. Mocked tests verify integration,
evidence references, permissions and stale criteria, not semantic accuracy.

## Still needs external setup or people

- Physical iPhone/Safari and Android/Chrome camera, GPS, storage and connection tests.
- Native-speaker review and remaining English help/error translations.
- A configured API key and an explicitly enabled live synthetic AI evaluation.
- A public HTTPS deployment/domain: the configured public base URL is still local.
- Invitation/reset inbox delivery checks on that deployed URL, and external uptime
  alerts. SMTP authentication alone does not prove delivery.
- Observed farmer/PM usability sessions, participant consent and actual results.

No new schema migration is required beyond 0009. Restart the app and reload online
to install the updated service worker before checking offline readiness.
