# Calibration, Corpus, Tests & Packaging

This document covers the offline calibration harness, the labeled corpus, the test suite,
and packaging for **YanaAIDetection** — the 3-stage detector that flags AI-written prose.
Everything here is standard-library only, offline, and deterministic (no pip installs, no
network, no model APIs).

The detector's stable public API:

```python
from ai_detector import run_pipeline          # run_pipeline(text) -> PipelineReport
from ai_detector import stage1_lexicon, stage2_soft, stage3_hard  # each: analyze(text) -> result with .score
```

`PipelineReport` exposes `human_confidence_pct` (0-100, higher = more human), `combined_ai_score`,
`band`, `needs_review`, `headline`, and `.render()`. Each stage result exposes an integer
`.score` (0-100, higher = more AI-like).

---

## 1. Running calibration

```bash
python3 calibration/calibrate.py
```

This:

1. Loads the labeled corpus from `calibration/corpus/` via `manifest.json`.
2. Runs `run_pipeline` on every sample and records each stage's `.score` and the pipeline's
   `human_confidence_pct`.
3. Scores the human-vs-AI decision (**predict "ai" when `human_confidence_pct < threshold`**,
   positive class = "ai") and reports **precision / recall / F1 / accuracy**.
4. Sweeps the decision threshold to find the best operating point.
5. Runs a coarse **grid search over stage weights**, recombining the per-stage scores exactly
   the way the pipeline does (a normalized weighted mean), and picks the config with the best
   **F1** (tie-break: accuracy).
6. Writes the winning config to `ai_detector/weights.json` — **but only if the tuned weights
   strictly beat the shipped 25/30/45 defaults**; otherwise it writes the defaults. A valid
   `weights.json` is always left behind, so calibration can never degrade the detector.
7. Writes a human-readable `calibration/report.md` (confusion matrix, best threshold, best
   weights, threshold sweep, per-hard-case results, full per-sample table).

It prints a summary to stdout and is fully deterministic — same corpus + same detector code
gives the same output every run.

---

## 2. How `weights.json` is produced and consumed

- **Produced by** `calibration/calibrate.py` (the only writer). It is the single file inside
  `ai_detector/` that the calibration workflow owns.
- **Consumed by** `ai_detector/pipeline.py`, which loads it on every `run_pipeline` /
  `get_config()` call. Missing or malformed files fall back silently to the built-in
  25/30/45 defaults and the default band table.

Schema:

```json
{
  "stage_weights": {"stage1": 0.25, "stage2": 0.30, "stage3": 0.45},
  "bands": [[95, "Very Low"], [90, "Low"], [80, "Moderate"], [70, "Elevated"], [0, "High"]]
}
```

- `stage_weights` are non-negative **relative** weights (the pipeline normalizes them).
- `bands` map a `human_confidence_pct` floor to a named risk band. Calibration keeps these at
  the shipped defaults unless a change is clearly justified (documented in `report.md`).

Because the pipeline re-reads `weights.json` each call, regenerating it takes effect
immediately — no code changes, no restart.

> **Shipped default is the balanced `25/30/45`.** The `weights.json` committed to this repo is
> intentionally the balanced default rather than the calibrator's tuned output. On the current
> seed corpus (40 samples, partly synthetic) the grid search overfits toward the lexicon stage
> — it collapses Stage 3's weight because the author-written AI samples over-represent exact
> lexicon tells, which makes the config brittle to lightly-paraphrased AI text. The balanced
> default generalizes better and is only marginally behind on in-sample F1. Running
> `calibrate.py` will overwrite `weights.json` with tuned weights again; adopt those only once
> the corpus is larger and more naturalistic (see the overfit caveat in `report.md`).

---

## 3. The labeled corpus

Location: `calibration/corpus/`. Each `*.txt` sample is one document; `manifest.json` maps it
to a label and provenance.

Manifest schema (`calibration/corpus/manifest.json`):

```json
{
  "schema": "yanaaidetection-corpus-v1",
  "samples": [
    {"file": "human_pd_austen.txt", "label": "human", "source": "...", "notes": "...", "hard_case": false}
  ]
}
```

- `label`: `"human"` or `"ai"`.
- `source`: provenance (public-domain work + year, or "author-written synthetic AI sample").
- `notes`: what the sample demonstrates.
- `hard_case`: `true` for deliberately difficult samples (human technical/ESL/short notes,
  and subtle AI) that guard against rewarding over-flagging.

### Adding samples

1. Drop a new `*.txt` file in `calibration/corpus/` (a few sentences to a paragraph).
   - **Human** samples: clearly human, non-AI text — public-domain literature (pre-1928),
     plain personal/informal writing, or technical/ESL human prose. Always record provenance.
   - **AI** samples: realistic LLM-style paragraphs with the known tells (uniform sentence
     length, stock transitions, "delve/tapestry/underscore", rule-of-three, hedging).
2. Add a matching entry to `manifest.json` with `label`, `source`, `notes`, and `hard_case`.
3. Re-run `python3 calibration/calibrate.py` to refresh `weights.json` and `report.md`.

Keep the corpus roughly balanced between `human` and `ai`, and include some hard cases so the
metric doesn't just reward flagging everything as AI.

---

## 4. Running the tests

Plain-assert scripts (no pytest required); each is also import-safe for `unittest`/`pytest`
discovery. Run each file directly:

```bash
python3 tests/test_pipeline.py      # original pipeline sanity checks (7 assertions)
python3 tests/test_stages.py        # per-stage unit tests
python3 tests/test_calibration.py   # pipeline band monotonicity, weights loader, corpus accuracy
```

Or run all three:

```bash
for f in tests/test_*.py; do python3 "$f" || exit 1; done
```

What the new files assert (ranges and orderings, never brittle exact scores):

- **`tests/test_stages.py`** — every stage handles empty / whitespace / very-short input
  without error and returns an in-range `.score`; Stage 1 flags documented markers and stays
  clean on empty text; Stage 3 reports `insufficient_text` on short input and a real verdict
  on long input; each stage scores the obvious-AI example at least as high as the obvious-human
  example.
- **`tests/test_calibration.py`** — the invariant `human_pct == 100 - combined_ai_score`;
  band monotonicity (higher combined AI score -> lower-or-equal human %, never a better band);
  the `weights.json` loader (valid file respected; malformed, missing, and bad-typed files all
  fall back gracefully with the pipeline still running); and a corpus-level check that the
  detector classifies a reasonable majority (>= 70%) of labels correctly with humans
  out-scoring AI on average. The loader tests back up and restore `weights.json`, so running
  them leaves the calibrated file untouched.

---

## 5. Packaging (`pyproject.toml`)

The project is packaged as **`yanaaidetection`** (setuptools backend, `requires-python >=3.9`,
zero runtime dependencies).

- The importable package is `ai_detector`; the top-level `cli.py` module is shipped alongside
  it (`py-modules = ["cli"]`).
- The console entry point is **`yanaaidetection = "cli:main"`**. `cli.py` exposes
  `main() -> int` (used by both the entry point and `python3 cli.py`), so no code change is
  needed to wire the script. The `ai_detector` package data includes `weights.json` so the
  calibrated config travels with an install.

Build / install (offline, from a checkout):

```bash
python3 -m pip install .          # or:  python3 -m build   (if build is available)
yanaaidetection examples/sample_ai_like.txt
yanaaidetection - --json < some_draft.txt
```

Without installing, the CLI runs directly:

```bash
python3 cli.py examples/sample_ai_like.txt
```

> Entry-point assumption: the script target `cli:main` depends on `cli.py` keeping a
> module-level `main()` function that returns an int. That symbol exists today; if `cli.py`
> is ever refactored, update `[project.scripts]` to match the new entry symbol.
