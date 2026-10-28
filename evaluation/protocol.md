# FieldMRV pilot and evaluation protocol

## Question and scope

Does FieldMRV help workers collect complete evidence and help managers review it
more accurately and efficiently than their current workflow? Compare collection,
review, corrections and recovery. The unit tests and synthetic benchmark verify
software behavior; they do not establish usability, carbon methodology compliance,
or real-world detection accuracy.

## Materials prepared here

- `data/cases.jsonl`: 40 reproducible synthetic API submissions across biochar,
  reforestation, soil carbon and cookstoves. No real farmers or locations are used.
- `data/participant-cases.json` and `data/evidence/`: report fields and files without
  the gold labels. Evaluators may create task subsets from these materials.
- `data/gold-labels.json`: evaluator-only ground truth and controlled manipulation.
  Never include it in participant task packs.
- `results/rules-baseline.json`: actual results from running these cases through
  the rules-only API in a temporary database. This is not participant study data.
- `participant-results.csv`: an empty results template; copy it to the ignored
  `results/participant-sessions.csv` before filling it only from observed
  sessions. Do not infer participant timings or success from automated tests.

The starter set has four clean controls and 36 deliberately problematic cases.
It includes blocked-invalid records and accepted records that should need review.
Contradictory notes are intended to expose limitations of deterministic checks.
Expand the clean controls and representative domain examples before making any
statistical or generalization claims. Have a knowledgeable reviewer confirm the
labels and plausible field ranges. Agree participant numbers and study requirements
with your supervisor; this pack does not establish a powered sample size.

## Baseline workflow

Document the actual stakeholder workflow before the study (for example, a form or
spreadsheet plus a folder of photos). Supply equivalent fields, source photos,
site coordinates and review instructions in both conditions. Ask participants to:

1. Collect a clean report for a specified site and activity.
2. Spot a wrong-location or reused photo during manager review.
3. Identify incomplete or contradictory evidence and request a correction.
4. Correct the report, replace one image and resubmit.
5. Recover from an interrupted connection, preserving source evidence.
6. Produce a reviewable evidence summary/export.

Use different but comparable cases for each condition so users cannot answer from
memory. Vary which condition is used first. Give the same task instructions and
record assistance. Do not show expected findings or gold labels during tasks.
Separate the human-only/rules-assisted study from the optional AI-assisted study.
Keep the AI provider disabled unless that study condition is explicitly intended.

## Session script

- Explain the study and follow your institution's participant-consent and data
  handling process. Use synthetic data where possible; never collect passwords.
- Assign an anonymous participant ID. Record role, device and browser with consent.
- Explain that you are evaluating the platform. Allow withdrawal and record only
  the information needed for the agreed study.
- Provide a short, consistent practice task before timing.
- Start timing when the task is presented; stop when its stated outcome is reached.
- Record completion, detected issues, missed issues, incorrect flags, correction
  rounds, failed sync attempts, requests for help, and comments.
- Ask about clarity of error/flag messages, confidence in saved state, and difficulty
  replacing photos or finding requested corrections.
- Record any intervention. Separate device/network problems from usability issues.

## Metrics and analysis

For each condition report task completion counts and observed time distributions.
For labeled review cases compute true/false positives and false negatives;
precision = TP/(TP+FP), recall = TP/(TP+FN). Use null/undefined when denominators
are zero. Compare correction rounds and sync recovery separately. Keep raw,
anonymized observations so results can be checked. Explain sample size,
limitations, learning effects, and any excluded sessions.

An AI evaluation needs representative held-out examples, manual assessment of
supported findings, source references, false flags and missed issues. Mocked API
responses measure integration behavior, not model quality. Do not tune on the same
cases used to make your final quality claim.

## Real-device checklist

Test both actual iPhone/Safari and Android/Chrome on a trusted HTTPS deployment:
rear camera, gallery, uppercase JPG, unsupported HEIC, original GPS retention,
10 MB files, airplane mode, multiple queued reports, resumed chunks, expired login,
corrections, notifications, password recovery and PDF/CSV downloads. Record actual
outcomes in `device-results.csv`. Chrome emulation does not complete these rows.

## Rerun the synthetic benchmark

From the repository root:

```bash
PYTHONPATH=backend backend/.venv/bin/python backend/evaluation/generate.py
PYTHONPATH=backend backend/.venv/bin/python backend/evaluation/run.py
```

The default does not send mail or call an AI provider. To explicitly evaluate the
configured paid API on synthetic cases after adding a key:

```bash
PYTHONPATH=backend backend/.venv/bin/python backend/evaluation/run.py --enable-live-ai --output evaluation/results/rules-plus-ai.json
```

Add `--include-photos` only when visual evaluation is intended. Never substitute
real personal data into the synthetic pack without following your agreed data
handling process.
