---
name: YanaAIDetection
description: Screen any piece of prose for AI-writing signals with a local, zero-cost, offline pipeline — a Wikipedia-sourced lexicon/pattern filter, a deterministic stylistic self-check, and a statistical detector — reporting one human-writing confidence percentage with a named risk band, plus explicit false-positive dampening for short, technical, and ESL writing. Use when the user asks "does this sound AI-written", wants a draft checked for AI tells before sending, or wants concrete, honest guidance to genuinely improve writing that reads as machine-generated.
---

# YanaAIDetection — local 3-stage AI-writing detector

A self-contained, **offline, zero-token-cost, zero-dependency** pipeline that screens any text
for AI-writing signals and reports a single **human-writing confidence percentage** with a
named risk band. It runs entirely on the Python 3.9+ standard library — no network calls, no
model calls, no paid API, nothing to install. Every flag is traceable to a named word, metric,
or statistic a person can verify by re-reading the text.

**This is a risk estimate, not proof of authorship.** Every stage produces flags to review,
never a verdict to accuse someone with. Say so in every response that uses this skill, and
never present the percentage as forensic proof in an accusatory context.

## How to run it (from this skill directory)

The skill *is* the tool — there is no service to call. Run the CLI, or import the package:

```bash
python3 cli.py path/to/text.txt          # plain-text 3-stage report
python3 cli.py path/to/text.txt --json   # machine-readable JSON
python3 cli.py -                          # read the text from stdin
```

```python
from ai_detector import run_pipeline
report = run_pipeline(text)
print(report.headline)   # e.g. "82% — Moderate (combined AI-likelihood 18/100)"
print(report.render())   # full 3-stage breakdown
```

Or call one stage directly if that's all you need:

```python
from ai_detector import stage1_lexicon, stage2_soft, stage3_hard
stage1_lexicon.analyze(text)   # lexicon/pattern hits + score
stage2_soft.analyze(text)      # stylistic metrics + score
stage3_hard.analyze(text)      # weighted-signal score + verdict + confidence
```

## The three stages, in fixed order

1. **Wikipedia lexicon/pattern filter** (`ai_detector/stage1_lexicon.py`) — deterministic,
   exact-match, zero statistics. Scans for the specific words, phrases, and rhetorical
   patterns documented by the community essay **"Wikipedia:Signs of AI writing"**: overused
   vocabulary (`delve`, `intricate`, `underscore`, `myriad`, `multifaceted`, `leverage`),
   grandeur nouns (`tapestry`, `realm`, `crucible`, `treasure trove`), stock phrases
   (`it is important to note`, `sheds light on`, `plays a … role in`), the rule-of-three
   reflex, `not only X but also Y`, false-range claims, stacked hedging, em-dash overuse, and
   a formatting tell for repeated **bold** emphasis in prose. Runs FIRST because every hit is
   a named, citable marker needing no judgment call. Any hit trips a `needs_review` flag
   regardless of the overall score. See `references/wikipedia_signs_of_ai_writing.md`.
2. **Soft stylistic self-check** (`ai_detector/stage2_soft.py`) — deterministic, reproducible
   scoring of the *shape and texture* of the prose: sentence-length variance (burstiness),
   opening-word variety, concrete-detail specificity, **punctuation-rhythm regularity**
   (metronomic comma/dash pacing and terminal-mark monotony), and filler/hedge-phrase density.
   Same text, same score, every run.
3. **Hard statistical detector** (`ai_detector/stage3_hard.py`) — a weighted-signal score with
   a verdict and confidence: burstiness, formulaic-marker density, transition density, lexical
   smoothness, structured-answer shape, compressibility, passive-voice density, and three
   offline perplexity-proxy signals added in this build — **n-gram repetition** (bigram/trigram
   reuse), **sentence-length entropy** (uniform pacing = low entropy = machine-like), and
   **function-word regularity** (machine prose keeps function-word density near-constant).
   Below ~80 words it reports `insufficient_text` rather than guessing.

`ai_detector/pipeline.py`'s `run_pipeline(text)` runs all three, combines them into one
headline — a **human-writing confidence percentage** (`100 − combined AI score`) with a named
band (**Very Low / Low / Moderate / Elevated / High**) — and adds an explicit "review
recommended" flag whenever Stage 1 found an exact documented marker, regardless of the numeric
score.

## False-positive dampening (surfaced, never silent)

A single deterministic `detect_context(text)` pass (in `stage1_lexicon.py`, computed once by
the pipeline and shared with every stage) classifies the text as **short/very-short**,
**technical/scientific/code** (code fences, indented code, `[1]`/`(Smith, 2020)`/`et al.`/DOI
citations, high numeric-symbol density), and/or **ESL/informal**. In those contexts the stages
scale *down* the weights of signals that over-flag such writing (passive voice and low
burstiness for technical prose; lexical-smoothness and uniformity for ESL prose; density
metrics for short text). Raw signal values stay fully inspectable — only weights are scaled —
and every report prints a **"False-positive dampening applied"** section naming what was
dampened and why. Nothing is fudged silently.

## Tunable weights (`ai_detector/weights.json`)

The pipeline loads `ai_detector/weights.json` on every call (re-read each time, so edits take
effect immediately). It sets the stage-combination weights and band thresholds. **The shipped
default is the balanced `25 / 30 / 45`** (Stage 3 heaviest), which generalizes well across
varied prose. If the file is missing or malformed, the pipeline falls back to those same
built-in defaults, so it can never be left in a broken state. `calibration/calibrate.py` can
re-derive tuned weights from a labeled corpus (see `CALIBRATION.md`) — treat tuned weights as
an opt-in that's only trustworthy once the corpus is large and naturalistic; a small corpus
tends to overfit toward the lexicon stage.

## Trigger conditions

Use this skill when:
- the user pastes text and asks "does this sound AI-written" / "will this get flagged as AI" /
  "check this for AI tells"
- the user wants a draft (essay, email, cover letter, report, post) screened before sending
- the user asks to **improve** or **de-robotify** writing that reads as machine-generated — run
  the pipeline first to find what to fix, THEN suggest specific rewrites for the flagged spots

## Execution flow

1. Get the candidate text (a pasted passage or a file path). If under ~80 words, warn that
   Stage 3's statistics are noisy at that length — Stage 1's exact lexicon matches still work,
   so run all three stages, just flag the caveat.
2. Run `python3 cli.py path/to/text.txt` (or pipe via stdin), or import `run_pipeline`.
3. Report in this order, mirroring `PipelineReport.render()`:
   1. One-line headline: human-writing confidence % + band.
   2. Stage 1 findings — exact markers found, by category, with quoted context; always worth
      fixing regardless of the overall score.
   3. Stage 2 findings — which stylistic metrics flagged and why.
   4. Stage 3 findings — the strongest signals and its verdict/confidence.
   5. The dampening section, if any context adjustment was applied — so the reader knows the
      score already accounts for short/technical/ESL characteristics.
   6. If asked to fix rather than just diagnose: rewrite the flagged spots with **genuine added
      specificity** (real names, numbers, tools, dates, outcomes) and varied sentence rhythm —
      never by simply deleting the flagged words and leaving the sentence emptier of content.
4. Never present the result as proof of AI authorship. Never accuse a named person from this
   score alone. For high-stakes contexts (academic integrity, employment), explicitly recommend
   human review and comparison against known writing samples from the same author.

## What this skill does — and does not — do

This is a **detector and an honest writing-improvement aid**. When the user wants to "humanise"
a draft, that means making the writing genuinely better — more specific, more varied, less
templated — so it reads well and reads as the author's own. It does **not** exist to launder
AI-generated text past an integrity system (e.g. defeating Turnitin) or to strip watermarks so
authored-by-AI work can be passed off as a person's own. Decline that framing and offer the
genuine-improvement version instead. (There is also no hidden watermark in ordinary pasted LLM
text to remove; mainstream detectors are statistical classifiers, not watermark readers.)

## Output guidance

Good phrasing:
- "This scores 82% human-writing confidence (Moderate) — a couple of stock phrases stood out,
  but the statistics read as reasonably varied."
- "Stage 1 found 'delve' and 'tapestry' — both are Wikipedia-documented AI tells worth swapping
  even though the overall score is fine."
- "This is a risk estimate, not proof — treat it as a prompt to review, not a verdict."

Avoid:
- "This was definitely written by AI."
- Treating the combined percentage as forensic proof in any accusatory context.
- Fixing a flagged phrase by cutting it entirely rather than replacing it with real content.

## Repository layout

- `SKILL.md` — this file: skill contract and usage rules.
- `README.md` — human-facing overview and architecture rationale.
- `cli.py` — CLI entrypoint (`python3 cli.py <file|-> [--json]`; exposes `main()`).
- `ai_detector/` — the pipeline package: `stage1_lexicon.py`, `stage2_soft.py`,
  `stage3_hard.py`, `pipeline.py`, and `weights.json` (tunable combination weights/bands).
- `references/wikipedia_signs_of_ai_writing.md` — the sourced Stage 1 word/pattern list with a
  refresh workflow and update policy; `references/refresh_lexicon.py` — an offline-only helper
  that suggests lexicon updates from a locally-saved copy of the essay (no network calls).
- `calibration/` — labeled corpus + `calibrate.py` grid-search harness; see `CALIBRATION.md`.
- `examples/` — a short AI-like and human-like sample pair for smoke-testing.
- `tests/` — `test_pipeline.py`, `test_stages.py`, `test_calibration.py` (28 assertions total).

## Development notes

- Zero external dependencies beyond the Python 3.9+ standard library — no network, no model
  calls, nothing to install. This is the point: it stays free and runs anywhere.
- Keep every stage explainable: a flag should always trace to a named word, phrase, pattern, or
  metric a person can independently verify.
- Stage 1's word list should be periodically re-checked against the live Wikipedia essay (which
  evolves as model behaviour changes) — see the refresh workflow in
  `references/wikipedia_signs_of_ai_writing.md`.
- Re-run `python3 calibration/calibrate.py` after any change to a stage's scoring, so tuned
  weights (if you choose to adopt them) reflect the current code; then re-run the tests.
