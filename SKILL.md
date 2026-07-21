---
name: YanaAIDetection
description: Screen any piece of prose for AI-writing signals in three ordered stages — a Wikipedia-sourced lexicon/pattern filter, a deterministic stylistic self-check, and a hard statistical detector — and report a single human-writing confidence percentage with a named risk band. Use when the user asks "does this sound AI-written", wants a draft checked for AI tells before sending it, or wants to humanise a piece of writing.
---

# YanaAIDetection — 3-stage AI-writing detector

A self-contained, offline, zero-token-cost pipeline for screening any text for AI-writing
signals. Built by generalising a CV/cover-letter-specific detection process (originally
rules R7a and R10 in a job-application toolkit) into a domain-neutral tool usable on any
prose — essays, emails, cover letters, reports, forum posts, LinkedIn copy, anything.

**This is a risk estimate, not proof of authorship.** Every stage below produces flags to
review, never a verdict to accuse someone with. Say so in every response that uses this
skill.

## The three stages, in fixed order

1. **Wikipedia lexicon/pattern filter** (`ai_detector/stage1_lexicon.py`) — deterministic,
   exact-match, zero statistics. Scans for the specific words, phrases, and rhetorical
   patterns documented by the community-maintained Wikipedia essay **"Wikipedia:Signs of AI
   writing"** (overused vocabulary like "delve"/"intricate"/"underscore", grandeur nouns like
   "tapestry"/"landscape"/"realm", stock phrases, the rule-of-three reflex, "not only X but
   also Y", false-range claims, em-dash overuse). Runs FIRST because it needs no judgment
   call — every hit is a named, citable marker. See `references/wikipedia_signs_of_ai_writing.md`
   for the full sourced list and category breakdown.
2. **Soft stylistic self-check** (`ai_detector/stage2_soft.py`) — a deterministic,
   reproducible scoring of sentence-length variance (burstiness), opening-word variety,
   concrete-detail specificity, and filler/hedge-phrase presence. This is the "soft" pass:
   it measures the SHAPE and TEXTURE of the prose rather than matching exact banned words.
3. **Hard statistical detector** (`ai_detector/stage3_hard.py`) — a trained-signal weighted
   score (burstiness, formulaic-phrase density, transition density, lexical smoothness,
   structured-answer shape, compressibility, passive-voice density) with a verdict and
   confidence level. Wraps the imported `ai-text-detector-github` skill (package `aidetect`,
   originally vendored into this project at `tools/ai-detector`) when it's importable
   alongside this folder, falling back to an equivalent vendored copy otherwise so this skill
   never hard-depends on that sibling path once copied elsewhere.

`ai_detector/pipeline.py`'s `run_pipeline(text)` runs all three in order and combines them
into one headline: a **human-writing confidence percentage** (`100 − combined AI score`)
with a named band (**Very Low / Low / Moderate / Elevated / High**), plus an explicit
"review recommended" flag whenever Stage 1 found an exact documented marker — regardless of
the combined numeric score, since an exact Wikipedia-cited tell is worth surfacing even if
the statistics alone read as fine.

## Trigger conditions

Use this skill when:
- the user pastes text and asks "does this sound AI-written" / "will this get flagged as
  AI" / "check this for AI tells"
- the user wants a draft (essay, email, cover letter, report, social post) screened before
  sending, and wants concrete rewrite guidance rather than just a score
- the user asks to "humanise" or de-AI a piece of writing — run the pipeline first to find
  what to fix, THEN suggest specific rewrites for the flagged spots

## Execution flow

1. Get the candidate text (a pasted passage, or a file path). If under ~80 words, warn that
   Stage 3's statistics are noisy at that length before proceeding — Stage 1's exact
   lexicon matches still work fine on short text, so still run all three stages, just flag
   the caveat.
2. Run: `python3 cli.py path/to/text.txt` (or pipe via stdin: `python3 cli.py -`), or import
   directly: `from ai_detector import run_pipeline; report = run_pipeline(text)`.
3. Report in this order, mirroring `PipelineReport.render()`:
   1. One-line headline: human-writing confidence % + band (e.g. "91% — Low").
   2. Stage 1 findings — any exact markers found, by category, with a short quoted context
      for each; these are always worth fixing regardless of the overall score.
   3. Stage 2 findings — which stylistic metrics flagged (burstiness, opening repetition,
      vague/unspecific claims, filler phrases) and why.
   4. Stage 3 findings — the hard detector's strongest signals and its verdict/confidence.
   5. If asked to fix rather than just diagnose: rewrite the flagged spots using genuine
      added specificity (real names/numbers/tools/outcomes) and varied sentence rhythm —
      never by simply deleting the flagged words and leaving the sentence otherwise empty
      of content.
4. Never present the result as proof of AI authorship. Never accuse a named person of
   misconduct from this score alone. For high-stakes contexts (academic integrity,
   employment decisions), explicitly recommend human review and comparison against known
   writing samples from the same author.

## Output guidance

Good phrasing:
- "This scores 91% human-writing confidence (Low band) — a couple of stock phrases stood
  out, but the statistics read as genuinely varied."
- "Stage 1 found 'delve' and 'tapestry' — both are Wikipedia-documented AI tells worth
  swapping even though the overall score is fine."
- "This is a risk estimate, not proof — treat it as a prompt to review, not a verdict."

Avoid:
- "This was definitely written by AI."
- Treating the combined percentage as forensic proof in any accusatory context.
- Fixing a flagged phrase by cutting it entirely rather than replacing it with real content.

## Repository layout

- `SKILL.md` — this file: skill contract and usage rules.
- `README.md` — human-facing overview, architecture rationale, and standalone usage.
- `cli.py` — CLI entrypoint (`python3 cli.py <file|-> [--json]`).
- `ai_detector/` — the pipeline package (`stage1_lexicon.py`, `stage2_soft.py`,
  `stage3_hard.py`, `pipeline.py`).
- `references/wikipedia_signs_of_ai_writing.md` — the sourced Stage 1 word/pattern list,
  organised by category, with provenance and an update policy.
- `examples/` — a short AI-like and human-like sample text pair for smoke-testing.
- `tests/test_pipeline.py` — sanity tests (`python3 tests/test_pipeline.py`).

## Development notes

- Zero external dependencies beyond the Python 3.9+ standard library — no network calls, no
  model calls, nothing to install.
- Keep every stage explainable: a flag should always be traceable to a named word, phrase,
  pattern, or metric a person can independently verify by re-reading the text.
- Stage 1's word list should be periodically re-checked against the live Wikipedia essay,
  which evolves as model behaviour changes (see the update policy in
  `references/wikipedia_signs_of_ai_writing.md`).
- This folder is designed to be copied out as its own standalone repo/skill install with no
  code changes required — the only cross-repo convenience is Stage 3's optional path probe
  for a sibling `tools/ai-detector/src`, which silently no-ops when that sibling is absent.
