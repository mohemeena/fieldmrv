# Languages, profiles and review workflow — November 2, 2026

Restart the application after updating. These changes use existing account columns
and project JSON configuration; no migration beyond 0009 is needed.

## Language selection

The header offers English, Spanish, French, Hindi, Urdu, Bengali, Tamil, Telugu and
Nepali. Selection persists in this browser, including on login and cached offline
forms. Urdu switches the page to right-to-left layout. The generated UI catalog is cached
locally; no report content is sent to a translation provider. Online preparation
is still needed before first offline use.

Core navigation, form labels, template fields, actions, report statuses and common
counts are translated. This is an initial localization pass, not complete coverage
of every sentence. Detailed help, server validation errors, custom project labels,
user names, report data, review notes and AI output may remain in English or their
original language. Native-speaker terminology/accessibility review is outstanding.
Changing language never changes stored field keys, units, evidence or API values.

Translations now live in `backend/app/static/translations/catalog.json`; `languages.js` displays the catalog. See `docs/translations-and-storage.md` for API generation and native review. Add English source text to the catalog and regenerate all targets through the selected API; unknown text falls back to its original value.
Do not translate entered report contents. Browser storage failure does not prevent
selection for the current page, although persistence then cannot be guaranteed.

## People and profiles

Use **People & profiles** in the header, or click a farmer's name in manager
records or a person's name in the admin account list. The profile shows assigned
projects, reports submitted in the last seven days, current reports awaiting
corrections, and recent report status, review notes and last action actor. Choose
past week, past 30 days or all time. Recently updated older reports also appear.
Lists display at most the latest 100 matching reports with an explicit limit note.
The weekly count always uses submission time over the preceding seven days;
the awaiting-corrections count reflects current rejected reports in scope.

- Managers see people in their projects and reports only for shared projects.
- Farmers see themselves and managers in their projects; all report lists stay
  restricted to that farmer's own reports. A manager's profile shows their
  assigned/reviewed reports involving the current farmer.
- Admins can inspect active and inactive accounts, assignments and report summaries.
- Email is visible only on your own profile or to an admin.
- **Edit profile** changes your own display name, never roles or memberships.

Profile pages require connectivity. Offline collection remains in the field form.
Manager/worker report links open the existing authorized review/history screens;
admins see report references without gaining manager review powers.

## AI reviewer criteria

Open **Project settings → AI review criteria** in the manager dashboard. Select
completeness, consistency, configured quantities, dates or photo support, and add
up to 2,000 characters of project guidance. Save applies to subsequent reviews.
Hard numeric limits belong in the field settings and are validated independently.
An empty checklist requests no findings. Settings alone do not enable live AI.

Prompt version `fieldmrv-advisory-v2` instructs the reviewer to use explicit project
requirements, avoid invented yield thresholds, ignore optional missing fields,
avoid duplicate GPS flags, state uncertainty, link evidence and suggest what to
check. Photo judgments require the manager's explicit image opt-in. Guidance and
report text are untrusted context; they cannot override the advisory-only rules.
Results can still be wrong and require a human decision.

If report access, review revision, or project criteria change during a provider
call, results are not applied. Successful reviews retain their selected criteria
and guidance in the immutable review history alongside model/prompt provenance.
The OpenAI integration remains opt-in; tests mock the provider and send no email.

## Verification

- Full API regression: 103 tests passed before the final additional stale-criteria
  test; the final 24 AI/profile checks passed separately, including that case.
- Final profile checks: five passed, covering shared-project scoping, other-worker
  denial, administrator access to inactive accounts, editing, time filters,
  revoked membership, rubric validation and stale AI criteria.
- All 25 offline/frontend tests passed.
- Complete Chrome suite passed: touch layouts, corrections, photos, map/review,
  CSV/PDF, offline reload, queue recovery, resumed chunks, nine language switches,
  Urdu RTL, selection persistence, Nepali offline reload, preserved report input,
  role profiles, direct report links and persisted AI criteria.

Real iPhone/Safari and Android/Chrome checks, native-speaker review and live model
quality evaluation remain outstanding. Automated language checks verify controls
and persistence, not linguistic quality.

Repeat API/frontend checks from the repository root:

```sh
PYTHONPATH=backend backend/.venv/bin/python -m pytest -q
node --test backend/tests/js/offline.test.cjs
```

For browser checks, start `backend/tests/browser/serve.py` with
`PYTHONPATH=backend:backend/tests`, then run `npm ci --prefix backend/tests/browser`
and `npm test --prefix backend/tests/browser`. Chrome must be installed. The
fixture is isolated SQLite with synthetic users/evidence; do not point it at
the live database. Restart the fixture for a fresh complete run.
