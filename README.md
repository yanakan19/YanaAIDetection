# YanaAIDetection

A 3-stage, offline, zero-token-cost pipeline for screening any prose for AI-writing
signals. It reports one headline number — a **human-writing confidence percentage** with a
named risk band — backed by three independently-inspectable checks.

This started as two rules built into a CV/cover-letter tailoring toolkit (`R7a` and `R10` in
that project's `command_reference.md`): a Wikipedia-sourced banned-word list, a soft
self-assessment, and an imported statistical detector skill. This folder generalises all
three into a standalone tool that works on any text, so it can be lifted out into its own
repo/skill install without carrying the original job-application-specific baggage.

## Why three stages, in this order

| Stage | What it checks | Why it runs where it does |
|---|---|---|
| **1. Wikipedia lexicon/pattern filter** | Exact words/phrases/patterns documented by the Wikipedia essay ["Signs of AI writing"](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing) | Runs FIRST — it's pure pattern matching, needs no statistics, and every hit is independently citable against a public source. Cheapest and most explainable check, so it filters first. |
| **2. Soft stylistic self-check** | Sentence-length variance (burstiness), opening-word variety, concrete-detail specificity, filler/hedge-phrase density | Runs SECOND — measures the shape/texture of the writing rather than exact words. Deterministic and reproducible (a refinement over the original version of this check, which asked a model to eyeball the same five qualities and assign a low/med/high score by judgment). |
| **3. Hard statistical detector** | A trained-signal weighted score: burstiness, formulaic-phrase density, transition density, lexical smoothness, structured-answer shape, compressibility, passive-voice density | Runs LAST — the most holistically-tuned check, reusing (or, standalone, replicating) the previously-imported `ai-text-detector-github` skill, refined here with an added passive-voice-density signal. |

Each stage is independently callable. The combined pipeline weights them **25% / 30% / 45%**
(Stage 3 carries the most weight as the most holistically tuned signal set) into one
combined AI-likelihood score, converted to `human_confidence_pct = 100 − combined_score`,
and banded:

| Human-writing % | Band |
|---|---|
| 95–100% | Very Low |
| 90–94% | Low |
| 80–89% | Moderate |
| 70–79% | Elevated |
| < 70% | High |

Whenever Stage 1 finds an exact documented marker, the report also flags **"review
recommended"** independent of the numeric score — an exact, citable tell is worth surfacing
even when the statistics alone look fine.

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
print(report.headline)        # "91% — Low (combined AI-likelihood 9/100)"
print(report.render())        # full 3-stage breakdown
```

Or call a single stage directly if you only need one check:

```python
from ai_detector import stage1_lexicon, stage2_soft, stage3_hard

stage1_lexicon.analyze(text)   # lexicon/pattern hits + score
stage2_soft.analyze(text)      # burstiness/opening/specificity/filler findings + score
stage3_hard.analyze(text)      # weighted-signal score + verdict + confidence
```

## Testing

```bash
python3 tests/test_pipeline.py
```

Sanity-checks the pipeline against the two short samples in `examples/` (one written to read
as AI-generated, one written to read as plainly human) and asserts the AI-like sample scores
worse than the human-like one at every stage.

## Provenance and honesty constraints

- **Never proof, always a risk estimate.** Every report includes the same caveats the
  original detector shipped with: don't use this as proof of authorship or misconduct;
  paraphrasing, editing, domain style, ESL writing, templates, and short samples all distort
  results; for high-stakes use, compare against known writing samples and require human
  review.
- **Every flag is independently verifiable.** A Stage 1 hit names the exact word/phrase
  matched and quotes its context; a Stage 2 finding names the metric and its computed value;
  a Stage 3 signal names the statistic driving it. Nothing in this pipeline is a black-box
  score with no explanation.
- **Sourced, not invented.** Stage 1's word list is drawn from a real, citable, community-
  maintained source (see `references/wikipedia_signs_of_ai_writing.md`) and should be
  periodically re-checked against it as the essay (and model behaviour) evolves.

## Transferability

This folder has no dependency on the rest of the `YanaCustom` repo. The only convenience
cross-link is Stage 3's optional check for a sibling `tools/ai-detector/src` folder (used to
prefer the original imported detector package when both live in the same checkout) — that
check silently no-ops if the sibling isn't present, and a self-contained vendored equivalent
runs instead. Copy this whole `YanaAIDetection/` folder into any other repo or Claude Skill
directory and it works unchanged.
