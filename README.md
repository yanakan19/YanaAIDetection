# YanaAIDetection

A **local, offline, zero-cost** pipeline for screening any prose for AI-writing signals. It
reports one headline number — a **human-writing confidence percentage** with a named risk band
— backed by three independently-inspectable checks. No network, no model calls, no paid API,
no dependencies beyond the Python 3.9+ standard library. The whole thing runs on your machine
for free, and every flag is traceable to a named word, metric, or statistic.

This started as two rules built into a CV/cover-letter tailoring toolkit (`R7a` and `R10`): a
Wikipedia-sourced banned-word list, a soft self-assessment, and an imported statistical
detector. This repo generalises all three into a standalone tool that works on any text.

## Why three stages, in this order

| Stage | What it checks | Why it runs where it does |
|---|---|---|
| **1. Wikipedia lexicon/pattern filter** | Exact words/phrases/patterns documented by the Wikipedia essay ["Signs of AI writing"](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing) — overused vocabulary, grandeur nouns, stock phrases, rule-of-three, `not only…but also`, false ranges, stacked hedging, em-dash and bold-emphasis overuse | Runs FIRST — pure pattern matching, no statistics, every hit independently citable. Cheapest and most explainable, so it filters first. |
| **2. Soft stylistic self-check** | Sentence-length variance (burstiness), opening-word variety, concrete-detail specificity, punctuation-rhythm regularity, filler/hedge density | Runs SECOND — measures the shape/texture of the writing rather than exact words. Deterministic and reproducible: same text, same score. |
| **3. Hard statistical detector** | Burstiness, formulaic-phrase density, transition density, lexical smoothness, structured-answer shape, compressibility, passive-voice density, plus offline perplexity proxies: n-gram repetition, sentence-length entropy, function-word regularity | Runs LAST — the most holistically-tuned signal set. |

Each stage is independently callable. The combined pipeline weights them (default **25% /
30% / 45%**, Stage 3 heaviest) into one AI-likelihood score, converted to
`human_confidence_pct = 100 − combined_score`, and banded:

| Human-writing % | Band |
|---|---|
| 95–100% | Very Low |
| 90–94% | Low |
| 80–89% | Moderate |
| 70–79% | Elevated |
| < 70% | High |

Whenever Stage 1 finds an exact documented marker, the report also flags **"review
recommended"** independent of the numeric score.

## False-positive dampening

A single `detect_context(text)` pass classifies text as **short**, **technical/scientific/code**
(code fences, `[1]`/`(Smith, 2020)` citations, high numeric-symbol density), and/or
**ESL/informal**, and scales *down* the weights of signals that over-flag such writing —
passive voice and low burstiness for technical prose, lexical smoothness for ESL prose, density
metrics for short text. Raw signal values stay inspectable, and every report prints a
**"False-positive dampening applied"** section naming exactly what was adjusted. Nothing is
fudged silently.

## Usage

Standalone, no dependencies beyond Python 3.9+:

```bash
python3 cli.py path/to/text.txt          # plain-text report
python3 cli.py path/to/text.txt --json   # machine-readable
python3 cli.py -                          # read from stdin
```

Or from Python:

```python
from ai_detector import run_pipeline
report = run_pipeline(some_text)
print(report.headline)        # "82% — Moderate (combined AI-likelihood 18/100)"
print(report.render())        # full 3-stage breakdown
```

Or call a single stage directly:

```python
from ai_detector import stage1_lexicon, stage2_soft, stage3_hard
stage1_lexicon.analyze(text)   # lexicon/pattern hits + score
stage2_soft.analyze(text)      # burstiness/opening/specificity/rhythm/filler + score
stage3_hard.analyze(text)      # weighted-signal score + verdict + confidence
```

Install as a package (optional — the CLI runs fine without it):

```bash
python3 -m pip install .        # provides the `yanaaidetection` console command
yanaaidetection path/to/text.txt
```

## Tuning (`ai_detector/weights.json` + calibration)

The stage-combination weights and band thresholds live in `ai_detector/weights.json`, re-read
on every call. The shipped default is the balanced `25/30/45`; a missing or malformed file
falls back to the same built-in defaults. To re-derive weights from a labeled corpus:

```bash
python3 calibration/calibrate.py     # grid-searches weights, writes weights.json + report.md
```

See **`CALIBRATION.md`** for the corpus format, how to add samples, and the produce/consume
contract. Note: on a small or synthetic corpus, tuned weights tend to overfit toward the
lexicon stage — grow the corpus with naturalistic samples before trusting them over the
balanced default.

## Testing

```bash
python3 tests/test_pipeline.py       # original pipeline sanity checks (7)
python3 tests/test_stages.py         # per-stage unit tests (12)
python3 tests/test_calibration.py    # invariants, band monotonicity, loader, corpus accuracy (9)
```

## Provenance and honesty constraints

- **Never proof, always a risk estimate.** Every report ships the same caveats: don't use this
  as proof of authorship or misconduct; paraphrasing, editing, domain style, ESL writing,
  templates, and short samples all distort results; for high-stakes use, compare against known
  writing samples and require human review.
- **Every flag is independently verifiable.** A Stage 1 hit names the exact word/phrase and
  quotes its context; a Stage 2 finding names the metric and its value; a Stage 3 signal names
  the statistic driving it. Nothing here is a black-box score.
- **Sourced, not invented.** Stage 1's word list is drawn from a real, citable, community-
  maintained source (see `references/wikipedia_signs_of_ai_writing.md`) and should be
  periodically re-checked against it as the essay and model behaviour evolve.

## Scope

This is a **detector** and an honest writing-improvement aid. "Humanising" a draft here means
making it genuinely better — more specific, more varied, less templated — not laundering
AI-generated text past an integrity system or stripping watermarks to disguise authorship.
(Ordinary pasted LLM text carries no hidden watermark to remove; mainstream detectors are
statistical classifiers, not watermark readers.)

## Transferability

This folder has no dependency on any parent repo — copy the whole `YanaAIDetection/` folder
into any repo or Claude Skill directory and it works unchanged. Stage 3 optionally prefers a
sibling `tools/ai-detector/src` package if one is present, and silently uses its vendored
equivalent otherwise.
