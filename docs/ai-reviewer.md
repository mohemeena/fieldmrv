# Optional AI reviewer

Project managers can run an advisory AI review from a report's detail dialog. It
suggests up to eight issue flags with references to actual report fields or photo
IDs. Existing report data, photos, status, and human notes are preserved. A human
manager resolves/dismisses AI flags and decides whether to accept or reject.

## Enable locally

Add these settings to `backend/.env`, then restart Flask:

```dotenv
AI_REVIEW_ENABLED=true
OPENAI_API_KEY=your_openai_api_key
AI_REVIEW_MODEL=gpt-4.1-mini-2025-04-14
```

Keep the key in `.env`; never put it in browser JavaScript or commit it. The
integration defaults to disabled, and a missing key disables it even when the
switch is true. The model is configurable; use one supporting Responses, image
inputs, and strict structured JSON output. The default is a pinned GPT-4.1 mini
snapshot, not a claim that it is the latest model.

Apply the migration before starting the updated app:

```bash
cd backend
source .venv/bin/activate
flask --app app db upgrade
flask --app app run --port 5001
```

This uses the OpenAI API and its separate API billing. A successful local mocked
test does not establish API-key validity, account access, or model review quality.
Live calls start only when a manager clicks **Run AI review** on a report.

## Manager workflow

1. Open an assigned project's report and save any pending human review edits.
2. Review the sharing description. Report fields, project requirements, existing
   issue descriptions, and photo GPS comparison metadata are sent to OpenAI.
   Worker names and email addresses are not explicitly included, but free-text
   report fields may contain personal information.
3. Leave **Include photo contents** unchecked for a metadata-only review, or
   select it to include the original uploaded images for visual checks.
4. Click **Run AI review**. Inspect the clearly labeled AI suggestions and their
   evidence references. An empty result is not acceptance or proof of correctness.
5. Resolve or dismiss findings with a human resolution note before accepting.

Accepted reports and original reports replaced by a correction are not eligible.
Reports awaiting review, flagged reports, and rejected reports can be reviewed.
The provider never gets tools or authority to change platform records. Report
notes and image text are treated as untrusted evidence in the reviewer prompt.

## History and failure behavior

The completed run records its requester, report revision, input fingerprint,
model, prompt version, summary, findings, whether photos were included, and time.
It appears in the review timeline and CSV/PDF history exports. Findings use
`source=llm`; humans cannot forge flags using the reserved AI rule prefix.

Client request IDs make retries idempotent. A partial unique index permits only
one running request per report. A 90-second lease recovers abandoned work; the
provider request has a 30-second socket timeout and bounded response size. If a
human changes the report or loses project access during a run, its findings are
discarded. Refusals, incomplete responses, invalid evidence IDs, and invalid JSON
never become a successful review. Failed requests can be retried explicitly.

OpenAI receives `store: false` in the Responses request. This is a request storage
setting, not a promise of zero retention under all provider account policies.
Reference: [Responses structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs),
[GPT-4.1 mini model](https://developers.openai.com/api/docs/models/gpt-4.1-mini).

## Tests

```bash
PYTHONPATH=backend backend/.venv/bin/python -m pytest -q backend/tests/test_ai_reviewer.py
```

All provider interactions in these tests are mocked. Tests cover authorization,
CSRF, configuration, photo opt-in, valid references, refusal/incomplete/invalid
responses, duplicate and expired requests, stale edits, revoked access, and human
resolution. No real report is transmitted and no API credits are used.

For the phone-sized browser check, start a fresh isolated fixture with the mock
provider (do not run the regular browser suite against this same fixture first):

```bash
FIELD_MRV_MOCK_AI=true PYTHONPATH=backend:backend/tests backend/.venv/bin/python backend/tests/browser/serve.py
```

In another terminal, after installing the browser test dependency as described in
[the verification record](verification-2026-10-27.md):

```bash
node backend/tests/browser/ai.cjs
```

This verifies disabled setup, metadata-only defaults, a mocked AI suggestion,
human dismissal, an acceptance guard, and timeline display. It is UI verification,
not a real-model evaluation. Before wider use, assess real model suggestions
against representative, manually labeled examples from all four project types.
