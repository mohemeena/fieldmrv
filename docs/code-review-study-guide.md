# FieldMRV code review study guide

## Your opening explanation

“FieldMRV collects field evidence for small climate projects. A worker selects an assigned project and site, fills in a project-specific form, and attaches original photos. The browser can save and queue reports offline. Once connected, Flask validates the evidence and writes a report, its photos, and any automatic flags to PostgreSQL. Managers use a separate dashboard to review evidence, add feedback, and accept or return reports. A correction creates a linked report so the original evidence and review history remain available. Admins manage accounts and project access.”

For any “how does this work?” question, point to the UI entry point, name the request and data it sends, show the Flask handler and checks, identify what it reads or writes, and describe what the user sees if it fails.

## Architecture and entry points

```mermaid
flowchart LR
    F["Worker form and history"]
    M["Manager dashboard"]
    A["Admin dashboard"]
    L["IndexedDB: draft, catalog, queue"]
    S["Service worker: offline shell"]
    B["Flask: sessions, APIs, validation"]
    D["PostgreSQL: reports, photos, access, history"]
    F <--> L
    S --> F
    F <-->|HTTP and JSON| B
    M <-->|HTTP and JSON| B
    A <-->|HTTP and JSON| B
    B <-->|SQLAlchemy| D
```

| Area | Starting point | Interface |
| --- | --- | --- |
| Application and pages | [app factory](../backend/app/__init__.py), [templates](../backend/app/templates) | Initializes Flask, SQLAlchemy and migrations, registers blueprints, renders role-specific Jinja HTML |
| Worker form | [index.html](../backend/app/templates/index.html), [field-v15.js](../backend/app/static/field-v15.js) | Plain JavaScript uses fetch, IndexedDB and browser APIs |
| Guided steps | [report-workflow.js](../backend/app/static/report-workflow.js), [photo-info.js](../backend/app/static/photo-info.js), [offline-status.js](../backend/app/static/offline-status.js) | Connects the form, photo preview and readiness UI to local state |
| Worker history | [history.js](../backend/app/static/history.js), [report-ui.js](../backend/app/static/report-ui.js) | Loads private reports, correction requests, timeline and inbox |
| Manager | [manager.js](../backend/app/static/manager.js), [manager.html](../backend/app/templates/manager.html) | Project configuration, site maps, report lists, review and exports |
| Admin | [admin.js](../backend/app/static/admin.js), [admin.py](../backend/app/admin.py) | Account activation, project creation and membership management |
| Persistence | [models.py](../backend/app/models.py), [migration history](../backend/migrations/versions) | ORM and Alembic migrations through 0009 |

The field template and offline shell load `field-v15.js`. Older script copies exist. Start with the template when you need to find which frontend code runs.

## 1. Sign-in and project access

1. A login POST sends the username, password and CSRF token to `auth.login`. It checks rate limits, a PBKDF2 password hash and active status.
2. Flask creates a signed session cookie with the user ID and authentication version. The home route reads the database role and redirects to the correct interface.
3. On protected requests, `current_user()` reloads the account and checks active status and the authentication version. The application-wide write hook checks the CSRF token in a form field or the `X-CSRF-Token` header.
4. A role check answers “what kind of action can this account perform?” The `ProjectMember` lookup answers “does it have access to this project?” Worker report and photo reads also check ownership. Managers can see project members' reports for projects they manage. Admin's interface manages access.
5. Password recovery uses an expiring single-use token, stores its hash and increments the user's authentication version on reset. Invitations likewise use hashed, expiring single-use tokens and can carry project assignments. Removing an assignment or deactivating an account preserves evidence.

**Likely question.** “A worker knows someone else's report UUID. Can they open it?” Membership and ownership checks still run on the report and photo endpoints. The UUID identifies the row and the session identifies the requester. [auth.py](../backend/app/auth.py) · [routes.py](../backend/app/routes.py) · [recovery.py](../backend/app/recovery.py) · [invitations.py](../backend/app/invitations.py)

## 2. How the field form becomes a report

1. The browser loads projects and sites using `GET /projects` and `GET /projects/<id>/sites`. Project JSON includes `requirements`, built by `evidence.requirements()` from the project type and its stored configuration. That same requirements logic feeds final submission validation.
2. The guided UI moves through project and site, report details, evidence and a pre-send review. The browser renders fields and photo categories dynamically. Example requirements for biochar include production date, feedstock, method and quantity in kilograms, plus production and finished-biochar photos. Forestry, soil carbon and cookstoves have their own fields and photo categories. Managers can configure supported field types, requiredness, bounds, units and help text.
3. `preparePending()` assembles the project and site IDs, structured data, capture time, optional browser coordinates, photos and correction metadata when applicable. It saves the request on the device with a client-generated activity UUID before attempting network delivery.
4. `deliverActivity()` checks whether the report already exists, resumes photo uploads where applicable, then sends `PUT /activities/<activity_id>`. The server accepts completed upload IDs on the resumable path and also supports inline photo data.
5. `routes.upsert_activity()` checks the field-worker role, membership, site/project relationship, current requirements and verified photo inputs. It writes the activity, photos, flags and audit event in one transaction. It returns 201 for creation or 200 for a retry of the worker's existing report.
6. The browser records a receipt after the server responds. A final request may commit even when the response is lost. The same UUID allows the device to recover the result without inserting another report.

**Likely question.** “What if the manager changes required fields while the device is offline?” The device uses its cached requirements while offline. On reconnect, Flask validates against current project rules, and the queue can mark validation failures as needing changes. [field-v15.js](../backend/app/static/field-v15.js) · [evidence.py](../backend/app/evidence.py) · [routes.py](../backend/app/routes.py)

## 3. Offline, draft sync and uploads

| State | Location and behavior |
| --- | --- |
| Offline shell | Service-worker Cache Storage holds static assets. A failed navigation to the field page can load neutral `offline.html`. Authenticated page responses and private API data stay out of that cache. |
| Device draft and cached project catalog | IndexedDB, keyed by account. It can hold fields, photos, location, pending requests and project/site choices. Returning to the form restores context on that browser. |
| Account draft | One private server draft per worker via `GET/PUT /draft`. The browser debounces writes and includes a revision and mutation UUID. Account sync lets the worker recover acknowledged draft data on another device. |
| Device queue | Up to eight queued reports with an additional aggregate photo storage limit. It stays in IndexedDB and can flush while the page is open and connected. A queued report keeps its UUID and local evidence until delivery is acknowledged. |
| Upload staging | `UploadSession` and `UploadChunk` hold partially or fully transferred bytes before final submission. A report is available to a manager after the final activity commit. |
| Submitted evidence | PostgreSQL `Activity` and `Photo` rows. This is what history, manager review and exports read. |

**Two devices editing.** The account draft endpoint compares the expected revision with the stored revision. A duplicate mutation ID can return the previous result. A concurrent change returns 409 and the UI asks which copy to keep. After submission, the server clears the matching draft using a revisioned empty row so a stale browser cannot quietly resurrect it. The active draft can sync across devices and queued items remain local.

**Interrupted upload.** The browser computes SHA-256 and saves an upload UUID mapping locally. It starts or retrieves a session, sends chunks at the server's acknowledged offset, and calls `/complete` to verify the assembled bytes. Final report creation consumes the staged uploads. If the upload expired, the client can start a fresh upload session using the same report UUID. If authentication expires, the local request survives and the same worker can sign in and retry.

**Three identifiers to remember.** The activity UUID deduplicates a report, the upload UUID identifies one staged transfer, and the mutation UUID deduplicates an account draft save. Draft revisions and report review revisions track different database state. [sw.js](../backend/app/static/sw.js) · [field-v15.js](../backend/app/static/field-v15.js) · [drafts.py](../backend/app/drafts.py) · [uploads.py](../backend/app/uploads.py)

## 4. Evidence validation and photo location

- `evidence.py` validates the report fields, date, quantities, category coverage, distinct photos and evidence limits. Mandatory report structure and invalid files can block submission.
- `media.py` identifies and verifies JPEG, PNG, WebP and HEIC/HEIF, checks size and image dimensions, and provides a display conversion where needed. The app preserves original bytes and can serve a JPEG display preview of HEIC/HEIF. The per-photo limit is 10 MB with up to eight photos.
- `photo-info.js` gives the worker a local preview. The server extracts EXIF coordinates from the original bytes and measures distance to the stored site point using the haversine formula. It stores the verification snapshot. Browser capture GPS is a separate signal. A photo without EXIF can be accepted for review with a flag under the location rules.
- `quality.py` adds warnings for issues like reused photos and suspicious photo dates. A SHA-256 digest fingerprints exact bytes. A flag is a reason for a human to investigate. It cannot establish that an activity happened or qualify it for carbon credits.
- Original photos are stored as bounded base64 in the database alongside reports and served through authenticated endpoints. Atomic storage simplifies consistent commits. It increases database size and backup costs as photo volume grows.

**Likely question.** “Why compare photo GPS with the site instead of just reading phone GPS?” EXIF describes the original photo metadata, while browser GPS describes the device when it requested its location. The comparison tests whether the photo metadata matches the expected site within its configured distance. [evidence.py](../backend/app/evidence.py) · [media.py](../backend/app/media.py) · [photo_gps.py](../backend/app/photo_gps.py) · [quality.py](../backend/app/quality.py)

## 5. Manager review, corrections and exports

1. `manager.js` gets the project, site and activity lists. `workflow.py` provides setup checks and counts for review, flagged, returned, resubmitted, unassigned and overdue queues. These queues work on the latest report in each correction chain. The checks consider sites, missing coordinates, active assigned workers and required fields.
2. `PATCH /activities/<id>/review` sends the expected review revision, decision, assignee, note and flags. The server verifies project access and reviewer eligibility. The database update matches both ID and expected revision, so a competing edit causes 409. Flags can target the report, a field or a photo. Acceptance (`approved` in the database) requires closed or dismissed issues. Returning a report (`rejected`) requires instructions.
3. `audit.py` records append-only events with before/after review snapshots. Existing evidence is preserved while review status and flag resolutions can change. On relevant review changes, the transaction adds a private inbox notification. Optional email is dispatched later from a retrying outbox worker.
4. Worker history loads pending corrections from `/my/corrections`. The correction endpoint preloads the original data, photos and revision. Submission creates a fresh activity UUID linked by `correction_of`, with its own validation and flags. A parent can have one direct successor. The review queue moves to the latest report, and the timeline preserves the chain.
5. `exports.py` generates CSV or PDF after checking the requester's access. Exports can include review history, flag notes, photo hashes, authenticated evidence links and location snapshots. CSV cells are protected against formula interpretation.

**Likely question.** “Why create a correction record instead of updating the first report?” It preserves the exact evidence previously reviewed, shows what arrived in each round and supports an audit trail. [manager.js](../backend/app/static/manager.js) · [workflow.py](../backend/app/workflow.py) · [reviews.py](../backend/app/reviews.py) · [audit.py](../backend/app/audit.py) · [notifications.py](../backend/app/notifications.py) · [exports.py](../backend/app/exports.py)

## 6. Optional AI review and localization

- **AI.** A manager starts an optional run using a request UUID, current review revision and a choice about sending photos. The server builds evidence references and a project rubric, calls the provider, validates structured findings and stores run provenance such as model and prompt version. It rechecks access, review revision and input digest before applying suggestions. Provider failure or a stale report can stop findings from being applied. Results become advisory flags and a human controls final disposition. [ai_reviewer.py](../backend/app/ai_reviewer.py) · [AI reviewer documentation](ai-reviewer.md)
- **Languages.** `languages.js` and `translation-core.js` use a committed catalog and preserve dynamic values in translated templates, falling back to source text when needed. The field shell caches the catalog. `translations.py` provides server-side generation tooling. User-entered evidence and machine-generated UI translations have separate roles, and native-speaker review is tracked in the project materials. [languages.js](../backend/app/static/languages.js) · [translation-core.js](../backend/app/static/translation-core.js) · [translations and storage](translations-and-storage.md)
- **People and profiles.** The profile API checks visibility based on role and shared project access. It returns identities and summaries scoped to the viewer. Profile editing goes through a dedicated endpoint for the signed-in account. [profiles.py](../backend/app/profiles.py) · [profiles.js](../backend/app/static/profiles.js)

## 7. Database and operations

| Tables | Relationship worth explaining |
| --- | --- |
| User, ProjectMember, Project, Site | ProjectMember links user and project using a composite key. One project can have many sites. |
| Activity, Photo | Activity points to project, site and submitting user. One activity has many photos and can point to an older activity. |
| ReviewFlag, ReviewEvent, AIReviewRun | Flags store issues and resolutions. Events preserve the review timeline. AI runs store provider provenance and run state. |
| Draft, UploadSession, UploadChunk | Draft is keyed by worker. Upload sessions track staged photos and chunks track offsets and bytes. |
| Invitation, PasswordReset, RateBucket | Account onboarding, recovery and rate limits. |
| Notification, EmailOutbox | Worker inbox and separately dispatched review email. |

Local Compose runs PostgreSQL. The deployment Compose stack runs migrations before Gunicorn starts serving Flask, places Caddy in front for HTTPS, checks application readiness, and runs a worker for review emails and upload cleanup. `deployment/` contains backup and restore tooling. The migrations are the schema evolution path. Python API tests use SQLite for fast behavior checks. There is a separate PostgreSQL check and browser automation for frontend workflows. The Node offline harness loads the older `field.js` copy, so use the app-loaded browser scenarios to demonstrate the current `field-v15.js` path. Synthetic evaluations measure behavior under the supplied cases. Real device and participant results require separate evidence. [deployment README](../deployment/README.md) · [models.py](../backend/app/models.py) · [tests](../backend/tests) · [evaluation protocol](../evaluation/protocol.md)

## One report to trace in the editor

Imagine a worker records 18 kg of biochar and the finished-product photo has no EXIF GPS.

| What the reviewer sees | What to show in the code |
| --- | --- |
| The form asks for quantity and two photo categories. | Search for `renderFields` and `renderPhotos` in the worker script, then `requirements` in `evidence.py`. |
| The form shows that the report is waiting for a receipt. | Show `preparePending`, `saveDraft` and `deliverActivity`. Explain when IndexedDB is written and when fetch runs. |
| The dashboard shows a flagged report. | Follow `upsert_activity` to `verify_photo` and `flag_for`. Inspect the activity, photo and flag records, then the manager's `loadRecords` and `showDetail`. |
| The manager asks for a replacement photo. | Show `review` and `claim_revision`. Explain how an issue can reference a photo ID and how the worker gets an inbox entry. |
| The worker replaces the photo and resubmits. | Show `loadCorrection`, `prepare_correction` and the new activity's `correction_of` field. Point to `current_condition` in `workflow.py` to explain why the corrected report appears in the active queue. |

## Office-hour rehearsal

1. **Two minutes.** Give the opening explanation and draw browser, Flask and Postgres. Add IndexedDB next to the browser. Explain the three roles.
2. **Five minutes.** Submit one synthetic biochar report. Open the form's active script and point to `preparePending()` and `deliverActivity()`. In Flask, show `upsert_activity()`, `validate_activity()` and the commit. Keep a prepared report as a backup if the local demo has a setup issue.
3. **Three minutes.** Show the report in the manager dashboard. Return it with a note, open worker history, and submit a correction. Follow the link to the preserved original and show the timeline.
4. **Three minutes.** Explain what survives a lost response, a dropped upload and a conflicting draft edit. Point to the relevant IDs, offsets and revisions. If time allows, open the worker form online before using browser offline mode, queue a draft, reconnect and confirm the server receipt.
5. **Two minutes.** Cover access checks and tests. Be ready to explain the limits of photo GPS, the storage tradeoff and why the AI feature stays advisory.

### Practice without notes

- Where would you change a project-specific field requirement? Trace it from the manager editor to server validation to the worker form.
- Why can a worker see a cached form after losing connectivity? Where are its assets, data, and auth state stored?
- The final PUT succeeds but the response is lost. Walk through the exact retry path.
- The network dies halfway through the second photo. What does the next upload request know?
- What happens if the same user edits the account draft on two phones? How does that differ from two managers reviewing one report?
- What is the difference between a rejected upload, an automatically flagged report and a manager returning a report?
- How does a worker's correction get back into the manager's queue?
- What stops a stale AI result from adding flags? What happens when the provider fails?
- If asked to show one test per risk, where would you look? Start in `test_api.py`, `test_pilot.py`, `test_review_exports.py`, `test_ai_reviewer.py` and `tests/js/offline.test.cjs`.

Use the local setup in the [repository README](../README.md). Run Python tests from `backend/` using `.venv/bin/python -m pytest -q`. Run `node --test backend/tests/js/*.test.cjs` from the repository root. For your appointment, use your course's office-hour booking channel with either reviewer and ask for a slot for the FieldMRV code review.
