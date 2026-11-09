# Translation and storage improvements

Implemented November 8, 2026.

## Translation setup

Google Cloud Translation Basic v2 is now the default provider for the whole UI. It supports all eight target languages: Spanish, French, Hindi, Urdu, Bengali, Tamil, Telugu and Nepali. English is the original source. Official language support: https://docs.cloud.google.com/translate/docs/languages ; authentication: https://docs.cloud.google.com/docs/authentication/rest#api-keys

All built-in translations use the same catalog, `backend/app/static/translations/catalog.json`. JavaScript only displays saved translations and inserts changing values into translated instructions. It does not generate translations. The catalog and renderer are cached in the offline shell. Private reports, usernames, project names and photos are not sent to the translation provider. Visitors and language switching never trigger provider calls.

1. Create or select a project in Google Cloud Console: https://console.cloud.google.com/
2. Enable Cloud Translation API and configure billing as required by Google: https://docs.cloud.google.com/translate/docs/setup
3. Create an API key under APIs & Services → Credentials. Restrict its API access to Cloud Translation API. This is a server-side generation tool, so do not add browser/referrer restrictions that would block server calls. Keep the key out of source control and chat.
4. Add these settings to `backend/.env`:

```dotenv
TRANSLATION_PROVIDER=google
TRANSLATION_API_KEY=your-private-cloud-translation-key
```

From the repository root:

```bash
python3 backend/evaluation/collect_ui.py
cd backend
source .venv/bin/activate
# Preview volume without making calls or changing files:
flask --app app translate-ui --all --refresh --dry-run
# Replace both legacy and missing translations using Google throughout:
flask --app app translate-ui --all --refresh
flask --app app translation-status
# Refresh the offline shell cache after successful generation/review:
flask --app app translation-publish
```

Restart/redeploy the app and reload online to install the new shell; an additional refresh may be needed if an older service worker still controls the page. Drafts in IndexedDB are preserved. The key is sent only in the provider request header, not in URLs, browser code or the generation manifest.

`--all --refresh` regenerates every entry for all eight languages, including the earlier translations. It validates placeholder preservation and only replaces the catalog when every requested language succeeds. If generation fails, the prior catalog remains available. `generation.json` records provider provenance and pending native review; `translation-status` distinguishes provider-generated catalogs from legacy/unverified data. A dry run never needs credentials or makes API calls. Partial/missing-only generation is supported via `--language CODE`, but does not claim single-provider consistency.

Current expanded inventory: **698 source entries**, including static instructions, JS messages/simple templates and backend validation errors. **All 698 entries now have Google-generated translations in each target language**, with **zero missing catalog values**. The configured key was used successfully for live generation; no key is included in source or logs. Native-speaker review remains pending. The current inventory contains 209,912 source characters across all targets (before protective markup). These counts reflect inventory coverage, not linguistic quality. Complex nested dynamic messages, custom labels, browser-native controls and runtime wording still require screen-by-screen review; this is not a claim of exhaustive localization.

A self-hosted LibreTranslate-compatible server remains an explicit alternative (`TRANSLATION_PROVIDER=libretranslate`, `TRANSLATION_API_URL=...`, optional key). The command checks language support before generating and refuses unsupported targets. Use one provider for an entire refresh, not a mixture of providers for different UI sections.

## Native-speaker review

```bash
flask --app app translation-review --output ../docs/user-trials/translation-review.csv
```

The export refuses to overwrite an existing worksheet and marks every item pending. Ask fluent speakers who understand the project to review terms such as site, evidence, biochar/feedstock, review flag, returned report, correction, offline queue, GPS radius and final submission. Require them to explain a sample instruction in their own words. Record suggested wording, reviewer, date and approval notes; apply reviewed corrections to the JSON catalog and retest the actual screen. An automated translation is not a native-speaker sign-off.

## Photo/storage behavior

- Original JPEG/PNG/WebP bytes and EXIF remain intact. Automatic canvas compression would remove GPS metadata and change duplicate-evidence hashes, so it is not silently applied.
- Up to eight photos and 10 MB per image remain enforced. HEIC/HEIF originals are now supported by the server decoder; compatible JPEG previews are generated without replacing evidence.
- The photo panel shows encoded evidence usage across active and queued reports, with an approximate browser free-space estimate when supported.
- Before changing photos, the app checks its 64 MB encoded-photo budget and available browser space. It rejects additions that exceed capacity and leaves saved photos unchanged. Removing photos remains possible when space is low.
- Quota failures preserve the last successfully saved draft and explain how to export a backup. Estimates are advisory; browsers may deny a write even when estimates look sufficient.
- “Protect offline storage” requests persistent browser storage from a user click. The browser can refuse, and clearing browser data can still remove reports. Backups remain necessary.
- Existing resumable uploads and checksums continue to handle disconnections. Large report storage is bounded rather than unlimited; object storage for long-term originals is a future scaling task.

## Trial materials

See [user-trials/README.md](user-trials/README.md) for participant tasks, measurements, follow-up priorities and an organization outreach draft. Real participants and native speakers must provide actual findings; no results or outreach have been fabricated.

## Verification results

- 111 backend tests passed, including translation response validation, unchanged-catalog failures, unsupported language pairs, public catalog loading and pending review export. Provider responses were mocked.
- 28 offline/frontend tests passed, including low storage refusing a photo addition without changing saved evidence, recovery by removal, optional storage estimates and queue size accounting.
- The complete eight-script Playwright regression passed: mobile forms, manager review, offline submission, resumable queue, project settings, profiles/languages, readiness/corrections and manager translation.
- A ninth browser script checks low-storage rejection, preserved original bytes, denied storage persistence, and Spanish translations loaded from the cache offline. These are Chrome phone emulations, not physical-device or human trials.
- Coverage inventory: 608 source strings, all translated into each of eight non-English languages through Google. The static inventory does not measure translation quality or exhaustive runtime coverage.

Commands from the repository root:

```bash
PYTHONPATH=backend backend/.venv/bin/python -m pytest backend/tests -q
node --test backend/tests/js/offline.test.cjs
# Start the isolated synthetic server in another terminal:
PYTHONPATH=backend:backend/tests backend/.venv/bin/python backend/tests/browser/serve.py
npm test --prefix backend/tests/browser
npm run test:translation-storage --prefix backend/tests/browser
```

### Unified-provider follow-up verification

The Google adapter, whole-catalog refresh, all-language failure behavior, safe key headers, dry-run mode, provenance status and cache publishing are covered by 10 translation backend tests. The offline/frontend suite plus new template-rendering tests contains 31 passing tests. Provider requests in unit tests are mocked; actual Google generation has now completed successfully for all eight target languages.

### Live generation completed

The key was configured and used to regenerate all 608 entries for all eight targets (4,864 non-English values). The first plain-text attempt stopped because Google changed a variable marker; the prior catalog remained intact. The adapter now protects placeholders with non-translatable HTML spans, strips returned markup to plain text, and validates every placeholder. The successful complete run was published locally, and the offline cache fingerprint was updated. All 4,864 values passed nonempty/placeholder checks and local renderer checks. The catalog, renderer and service worker returned HTTP 200 in Flask checks. Eleven provider/CLI tests and 31 frontend/offline tests passed. Native-speaker review remains pending.

To view the update, restart your Flask server, open the same app address online, and reload (twice if the old service worker still controls the first reload). Choose a language in the header. Keep the same HTTPS address for phone/offline testing. Do not clear browser storage, since that can remove unsent drafts. No API calls are needed when users switch languages.

The guided-workflow update added 90 Google-generated entries per target while preserving the earlier 608 unchanged. Current coverage is 698 entries per target, or 5,584 non-English values. See [workflow-improvements.md](workflow-improvements.md) for the new screens and verification.
