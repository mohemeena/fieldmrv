# Workflow improvements — November 8, 2026

## Farmer reporting

The form starts in four guided steps: project/site, activity details, photo evidence, then a review summary. “Show all sections” retains the full-form option and remembers this browser's preference. Guided navigation validates each step before continuing; native invalid controls are revealed before focus. Unsent drafts and queued evidence continue to use the same account-scoped IndexedDB store and immutable submission IDs.

“Report delivery” separates device saving, waiting reports, uploading evidence and server confirmation. A receipt is added only after an activity response confirms the ID. The most recent ten receipt IDs stay with the local account draft; up to three links are displayed and survive account-draft refreshes and offline reloads. Receipts do not contain photo bytes or enter the account draft API payload. A newly typed draft remains unsent even if a prior report has a receipt.

Connection and timeout failures use plain-language recovery instructions. Queue-level failures remain visible instead of being overwritten with a generic saved message. Retries retain report IDs. Changing projects now requires confirmation when it would discard an unfinished report or photos. Confirmed submission also preserves the selected project and site for the next report.

Offline readiness shows one next action: use HTTPS, wait for initialization, select project/site, check device saving, or download app files. The detailed checklist is expandable to reduce page length. A stable HTTPS origin is still needed; changing a temporary tunnel address creates separate browser storage.

Photo cards show MIME, original size and a local GPS metadata preview for JPEG, PNG eXIf and WebP EXIF. This preview is read-only; the server still verifies image validity, coordinates, timestamps and site distance. Missing or unreadable GPS is explained without rejecting a photo solely on the client. Original bytes are preserved. HEIC/HEIF original uploads and JPEG display previews were added on November 9. Image recompression of stored originals and long-term object storage were not added.

## Manager reporting

“Needs attention” counts and filters the latest version of each report into:

- Awaiting review: submitted or flagged reports.
- Open issues: awaiting review with at least one open issue flag.
- Awaiting farmer changes: rejected reports without a newer correction.
- Corrections to review: awaiting review with a correction parent.
- No delegate assigned: awaiting review with no delegate; these remain reviewable by authorized project managers.
- Waiting over 7 days: awaiting review received at least seven days ago.

Queues can overlap. Counts use the selected project and site, independently of the ordinary status filter. Selecting a queue clears the status filter; manually changing status returns to the standard view. Focused queue results are oldest first. Historical versions remain in the normal view and timeline. The queue view explicitly directs users back to All reports for CSV/PDF export rather than exporting an unexpectedly broader result.

The setup checklist checks sites, saved coordinates, active worker assignments and required fields. It offers a project-settings shortcut; worker assignments remain an administrator action. These are advisory checks and do not invent new submission requirements. Site coordinates at zero latitude/longitude are valid.

`GET /projects/<id>/workflow` and queue filters require project-manager membership. Workers and unrelated managers cannot read them. No database migration is required.

## Deployment and trials

The existing deployment configuration remains available under `deployment/`. This update does not provision a hosted service, obtain a domain, or claim that real users have completed trials. A stable deployment requires the chosen hosting account and configuration; native-speaker review and physical-device user trials remain external follow-up work.

## Review locations

- `backend/app/workflow.py`: scoped queue filters and setup status.
- `backend/app/static/report-workflow.js`: guided form, summary and delivery UI.
- `backend/app/static/photo-info.js`: non-mutating metadata preview.
- `backend/app/static/field.js`: receipt persistence, network recovery and upload state.
- `backend/app/static/manager.js`: attention filters and setup display.

Verification completed:

- Full backend suite: 120 tests passed, including project-scoped queues, permission denials, active-worker checks, zero-coordinate sites and exclusion of superseded reports.
- After improving offline cache fingerprints, all 12 translation/provider/CLI tests passed; unchanged files keep the same fingerprint and UI changes produce a new one.
- Frontend/offline tests: 35 passed, including confirmed receipt preservation and JPEG/PNG/WebP EXIF parsing without modifying original bytes.
- All eight existing browser regression scripts passed. Two old test expectations were updated for the new connection message and a catalog-key capitalization.
- The additional storage/translation browser script passed.
- The guided workflow script passed offline queueing, reconnect confirmation, receipt persistence across reload, and manager queues/setup checks; a follow-up also passed cancelled project switching and keeping the selected project/site after confirmation.
- Layout audit: 60 rendered states across four screen sizes passed minimum touch size, spacing, overlap and overflow checks, including Urdu layouts.
- Google generated 90 new entries in each target language. Earlier Google translations were verified unchanged. The catalog now contains 698 entries with no missing values across eight target languages. Native-speaker review is pending.

The local browser checks use synthetic data and phone emulation. They are not physical-device user trials. No production reports or account assignments were changed by the tests.
