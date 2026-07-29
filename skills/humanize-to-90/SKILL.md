---
name: YanaAIDetection
description: Take any piece of text, run it through the YanaAIDetection 3-stage pipeline (Wikipedia lexicon filter, soft stylistic self-check, hard statistical detector), and iteratively rewrite it until the combined human-writing confidence score is above 90%. Use when the user pastes text and asks to "humanize this", "make this pass AI detection", "get this above 90", or "fix this until it doesn't read as AI-written".
---

# humanize-to-90 — iterate text against the 3-stage detector until it scores >90

This skill wraps the sibling `YanaAIDetection` pipeline (`ai_detector/pipeline.py`,
`run_pipeline`) in a **score → rewrite → rescore** loop. It does not invent its own AI
detector — it reuses the same three stages the base skill reports on (Wikipedia lexicon
filter, soft stylistic self-check, hard statistical detector), and treats their combined
`human_confidence_pct` as the pass/fail gate.

**Goal: `human_confidence_pct > 90` (i.e. 91 or higher).** Below that, keep rewriting the
specific flagged spots — never declare success early, and never fabricate a passing score.

## Prerequisites

This skill must live alongside (or be pointed at) the `YanaAIDetection` repo root — the
folder containing `cli.py` and `ai_detector/`. If run from a different location, resolve
the repo path first (e.g. sibling checkout, or ask the user where it's checked out).

## Execution flow

1. **Get the candidate text.** A pasted passage or a file path. Write it to a temp file if
   working via the CLI (e.g. `/tmp/humanize_draft.txt`), or call `run_pipeline` directly
   from Python if scripting.

2. **Score it.**
   ```bash
   python3 cli.py /tmp/humanize_draft.txt --json
   ```
   or
   ```python
   from ai_detector import run_pipeline
   report = run_pipeline(text)
   report.human_confidence_pct   # the gate: must be > 90
   ```

3. **Check the gate.** If `human_confidence_pct > 90`: stop, report success with the final
   score and the (now-passing) 3-stage breakdown. Done.

4. **If not yet passing, rewrite — don't just delete.** Read the JSON/report output for
   concrete, per-stage reasons, and fix each one with real content, not by hollowing the
   text out:
   - **Stage 1 hits** (`stage1_lexicon`): swap every named word/phrase/pattern hit
     (`delve`, `tapestry`, `underscore`, rule-of-three lists, "not only X but also Y",
     em-dash overuse, etc.) for plain, specific alternatives. Each hit names the exact
     marker and its context — fix that exact spot.
   - **Stage 2 findings** (`stage2_soft`): vary sentence length (mix short and long,
     avoid uniform rhythm = low burstiness), vary sentence openings (don't start every
     sentence the same way), replace vague/generic claims with concrete specifics (real
     names, numbers, tools, outcomes), and cut filler/hedge phrases
     ("it's worth noting", "in today's world", "arguably", etc.) rather than padding
     around them.
   - **Stage 3 signals** (`stage3_hard`): the strongest signals point at what's most
     detector-flagged — burstiness, formulaic-phrase density, transition density, lexical
     smoothness, structured-answer shape (e.g. rigid intro/body/conclusion or heavy list
     structure), compressibility, passive-voice density. Break up rigid structure, cut
     stock transitions ("furthermore", "moreover", "in conclusion"), prefer active voice,
     and let word choice be less uniformly "smooth" — real human prose repeats words and
     has rough edges.

5. **Rescore after every rewrite pass.** Re-run step 2 on the new draft. Do not skip
   straight to declaring victory — always show the actual recomputed score.

6. **Loop.** Repeat steps 3–5. Cap at **5 rewrite passes**. If still below 91 after 5
   passes, stop and report honestly: show the current score, what's still flagged, and
   that further automated rewriting is diminishing-returns — suggest the user weigh in on
   tone/content tradeoffs rather than silently continuing forever or fudging the number.

7. **Never fabricate or round up a score.** Only report the number `run_pipeline` actually
   returned. If a rewrite accidentally makes things worse (lower score than the previous
   pass), say so and revert to the better draft before continuing.

## Output guidance

On success:
- Show the final headline (e.g. "93% — Low (combined AI-likelihood 7/100)").
- Show the final rewritten text.
- Note how many passes it took and briefly what changed (e.g. "swapped 3 Wikipedia-flagged
  words, broke up 2 uniform-length sentence runs, cut 4 filler phrases").
- Repeat the standing caveat: this is a risk-estimate heuristic, not proof of human
  authorship — useful for self-review before sending/submitting text, not for accusing
  anyone else.

On hitting the 5-pass cap without reaching 91:
- Show the current score and the specific remaining flags (by stage).
- Explain plainly why (e.g. topic forces technical/formulaic phrasing, text is too short
  for Stage 3's statistics to stabilize — under ~80 words is noisy).
- Ask the user how they'd like to proceed (accept the current draft, provide more
  domain-specific detail to work with, or relax which stages to optimize against).

## What this skill must not do

- Must not claim a text is "guaranteed" to pass any external, real-world AI detector —
  this pipeline is this repo's own 3-stage heuristic, not a universal ground truth.
- Must not strip content down to near-nothing just to dodge lexicon hits; every fix should
  preserve or improve the substance of the writing.
- Must not silently stop before 91 without saying so and explaining why.
