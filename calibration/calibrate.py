#!/usr/bin/env python3
"""Calibration harness for the YanaAIDetection 3-stage pipeline.

What it does, deterministically and fully offline (stdlib only):
  1. Loads the labeled corpus under calibration/corpus/ via manifest.json.
  2. Runs `ai_detector.run_pipeline` on every sample and records each stage's stable
     integer `.score` plus the pipeline's shipped `human_confidence_pct`.
  3. Treats the human-vs-AI call as: predict "ai" when human_confidence_pct < threshold,
     else "human" (positive class = "ai"). Reports precision / recall / F1 / accuracy.
  4. Sweeps the decision threshold to find the best operating point.
  5. Runs a coarse grid search over stage_weights (recombining the per-stage scores the
     same way the pipeline does — a normalized weighted mean), picking the config with the
     best F1 (tie-break: accuracy).
  6. Writes the winning config to ai_detector/weights.json — but only if the tuned weights
     strictly beat the 25/30/45 defaults; otherwise it writes the defaults, so calibration
     can never degrade the detector. A valid weights.json is always left behind.
  7. Writes a human-readable calibration/report.md (confusion matrix, best threshold, best
     weights, threshold sweep, per-hard-case results).

Run:  python3 calibration/calibrate.py
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT))

from ai_detector import run_pipeline  # noqa: E402

_CORPUS_DIR = _ROOT / "calibration" / "corpus"
_MANIFEST = _CORPUS_DIR / "manifest.json"
_WEIGHTS_OUT = _ROOT / "ai_detector" / "weights.json"
_REPORT_OUT = _ROOT / "calibration" / "report.md"

# Kept identical to the pipeline's shipped defaults so calibration compares like with like.
_DEFAULT_WEIGHTS = {"stage1": 0.25, "stage2": 0.30, "stage3": 0.45}
_DEFAULT_BANDS = [[95, "Very Low"], [90, "Low"], [80, "Moderate"], [70, "Elevated"], [0, "High"]]

# Thresholds swept over human_confidence_pct (predict "ai" when hp < threshold).
_THRESHOLDS = list(range(50, 97))


@dataclass(frozen=True)
class Sample:
    file: str
    label: str          # "human" or "ai"
    hard: bool
    s1: int
    s2: int
    s3: int
    shipped_hp: int     # human_confidence_pct as produced by the shipped pipeline


@dataclass(frozen=True)
class Metrics:
    threshold: int
    tp: int
    fp: int
    fn: int
    tn: int
    precision: float
    recall: float
    f1: float
    accuracy: float


def load_samples() -> List[Sample]:
    manifest = json.loads(_MANIFEST.read_text(encoding="utf-8"))
    samples: List[Sample] = []
    for entry in sorted(manifest["samples"], key=lambda e: e["file"]):
        text = (_CORPUS_DIR / entry["file"]).read_text(encoding="utf-8")
        report = run_pipeline(text)
        samples.append(Sample(
            file=entry["file"], label=entry["label"], hard=bool(entry.get("hard_case")),
            s1=report.stage1.score, s2=report.stage2.score, s3=report.stage3.score,
            shipped_hp=report.human_confidence_pct,
        ))
    return samples


def normalize(weights: Dict[str, float]) -> Dict[str, float]:
    total = sum(weights.values())
    if total <= 0:
        raise ValueError("stage weights must sum to a positive value")
    return {k: v / total for k, v in weights.items()}


def combined_human_pct(sample: Sample, weights: Dict[str, float]) -> int:
    """Recombine per-stage scores exactly the way the pipeline does: a weighted mean of the
    three stage scores -> combined AI score -> human_confidence_pct = 100 - combined."""
    w = normalize(weights)
    combined = w["stage1"] * sample.s1 + w["stage2"] * sample.s2 + w["stage3"] * sample.s3
    combined_score = max(0, min(100, round(combined)))
    return 100 - combined_score


def evaluate(hps: List[Tuple[str, int]], threshold: int) -> Metrics:
    """hps: list of (label, human_pct). Positive class = 'ai'; predict 'ai' if hp<threshold."""
    tp = fp = fn = tn = 0
    for label, hp in hps:
        predicted_ai = hp < threshold
        is_ai = label == "ai"
        if predicted_ai and is_ai:
            tp += 1
        elif predicted_ai and not is_ai:
            fp += 1
        elif not predicted_ai and is_ai:
            fn += 1
        else:
            tn += 1
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    accuracy = (tp + tn) / len(hps) if hps else 0.0
    return Metrics(threshold, tp, fp, fn, tn, precision, recall, f1, accuracy)


def best_threshold(hps: List[Tuple[str, int]]) -> Metrics:
    """Best operating point over the threshold sweep, ranked by (F1, accuracy, then the
    threshold value for a stable deterministic tie-break)."""
    best = None
    for t in _THRESHOLDS:
        m = evaluate(hps, t)
        key = (round(m.f1, 6), round(m.accuracy, 6), t)
        if best is None or key > (round(best.f1, 6), round(best.accuracy, 6), best.threshold):
            best = m
    return best


def weight_grid() -> List[Dict[str, float]]:
    """Coarse, deterministic grid. The shipped default is always included first so it is a
    genuine candidate and an exact baseline for the 'don't degrade' rule."""
    levels = [0.10, 0.15, 0.20, 0.25, 0.30, 0.40, 0.50]
    grid: List[Dict[str, float]] = [dict(_DEFAULT_WEIGHTS)]
    seen = {tuple(round(v, 4) for v in normalize(_DEFAULT_WEIGHTS).values())}
    for w1 in levels:
        for w2 in levels:
            for w3 in levels:
                cand = normalize({"stage1": w1, "stage2": w2, "stage3": w3})
                key = tuple(round(cand[k], 4) for k in ("stage1", "stage2", "stage3"))
                if key not in seen:
                    seen.add(key)
                    grid.append(cand)
    return grid


def grid_search(samples: List[Sample]) -> Tuple[Dict[str, float], Metrics, Dict[str, float], Metrics]:
    """Returns (best_weights, best_metrics, default_weights, default_metrics)."""
    default_hps = [(s.label, combined_human_pct(s, _DEFAULT_WEIGHTS)) for s in samples]
    default_metrics = best_threshold(default_hps)

    best_weights = normalize(_DEFAULT_WEIGHTS)
    best_metrics = default_metrics
    for weights in weight_grid():
        hps = [(s.label, combined_human_pct(s, weights)) for s in samples]
        m = best_threshold(hps)
        # Strictly beat the incumbent on (F1, accuracy). The default is evaluated first, so a
        # tie never displaces it: tuned weights must genuinely improve the metric to win.
        if (round(m.f1, 6), round(m.accuracy, 6)) > (round(best_metrics.f1, 6), round(best_metrics.accuracy, 6)):
            best_metrics = m
            best_weights = weights
    return best_weights, best_metrics, normalize(_DEFAULT_WEIGHTS), default_metrics


def _fmt_w(w: Dict[str, float]) -> str:
    return "{" + ", ".join(f"{k}={w[k]:.3f}" for k in ("stage1", "stage2", "stage3")) + "}"


def write_weights(weights: Dict[str, float]) -> None:
    payload = {
        "stage_weights": {k: round(weights[k], 4) for k in ("stage1", "stage2", "stage3")},
        "bands": [list(b) for b in _DEFAULT_BANDS],
    }
    _WEIGHTS_OUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def write_report(samples, chosen_weights, chosen_metrics, default_weights, default_metrics, used_tuned):
    hps = [(s.label, combined_human_pct(s, chosen_weights)) for s in samples]
    final = evaluate(hps, chosen_metrics.threshold)

    lines: List[str] = []
    lines.append("# YanaAIDetection — Calibration Report")
    lines.append("")
    lines.append("Deterministic, offline calibration of the 3-stage pipeline against the labeled")
    lines.append(f"corpus in `calibration/corpus/` ({len(samples)} samples). Regenerate with")
    lines.append("`python3 calibration/calibrate.py`.")
    lines.append("")
    n_human = sum(1 for s in samples if s.label == "human")
    n_ai = sum(1 for s in samples if s.label == "ai")
    n_hard = sum(1 for s in samples if s.hard)
    lines.append("## Corpus")
    lines.append("")
    lines.append(f"- Total samples: {len(samples)} (human={n_human}, ai={n_ai})")
    lines.append(f"- Hard cases: {n_hard} (technical / ESL / short human notes, and subtle AI)")
    lines.append("")
    lines.append("## Decision rule")
    lines.append("")
    lines.append("Predict **ai** when `human_confidence_pct < threshold`, else **human**")
    lines.append("(positive class = ai). Metrics: precision/recall/F1 for the ai class, plus")
    lines.append("overall accuracy.")
    lines.append("")
    lines.append("## Chosen configuration")
    lines.append("")
    lines.append(f"- Stage weights written to `ai_detector/weights.json`: `{_fmt_w(chosen_weights)}`")
    lines.append(f"- Best decision threshold (human_confidence_pct): **{chosen_metrics.threshold}**")
    lines.append(f"- Tuned weights beat the 25/30/45 defaults? **{'yes' if used_tuned else 'no — defaults written'}**")
    lines.append(f"- Default weights best F1={default_metrics.f1:.3f} (thr={default_metrics.threshold}); "
                 f"chosen best F1={chosen_metrics.f1:.3f} (thr={chosen_metrics.threshold})")
    lines.append("")
    lines.append("## Metrics at the chosen operating point")
    lines.append("")
    lines.append("| precision | recall | F1 | accuracy |")
    lines.append("|-----------|--------|----|----------|")
    lines.append(f"| {final.precision:.3f} | {final.recall:.3f} | {final.f1:.3f} | {final.accuracy:.3f} |")
    lines.append("")
    lines.append("### Confusion matrix (positive = ai)")
    lines.append("")
    lines.append("|                 | actual ai | actual human |")
    lines.append("|-----------------|-----------|--------------|")
    lines.append(f"| predicted ai    | {final.tp} (TP)     | {final.fp} (FP)        |")
    lines.append(f"| predicted human | {final.fn} (FN)     | {final.tn} (TN)        |")
    lines.append("")
    lines.append("## Threshold sweep (chosen weights)")
    lines.append("")
    lines.append("| threshold | precision | recall | F1 | accuracy |")
    lines.append("|-----------|-----------|--------|----|----------|")
    for t in range(55, 91, 5):
        m = evaluate(hps, t)
        star = "  <- chosen" if t == chosen_metrics.threshold else ""
        lines.append(f"| {t} | {m.precision:.3f} | {m.recall:.3f} | {m.f1:.3f} | {m.accuracy:.3f} |{star}")
    if chosen_metrics.threshold % 5 != 0:
        m = evaluate(hps, chosen_metrics.threshold)
        lines.append(f"| {chosen_metrics.threshold} | {m.precision:.3f} | {m.recall:.3f} | "
                     f"{m.f1:.3f} | {m.accuracy:.3f} |  <- chosen")
    lines.append("")
    lines.append("## Per-hard-case results")
    lines.append("")
    lines.append("Hard cases stress the detector against over-flagging (human technical/ESL/short")
    lines.append("prose) and under-flagging (subtle AI). `correct` uses the chosen threshold.")
    lines.append("")
    lines.append("| file | label | human_pct | predicted | correct |")
    lines.append("|------|-------|-----------|-----------|---------|")
    for s in sorted(samples, key=lambda s: s.file):
        if not s.hard:
            continue
        hp = combined_human_pct(s, chosen_weights)
        predicted = "ai" if hp < chosen_metrics.threshold else "human"
        correct = "yes" if predicted == s.label else "NO"
        lines.append(f"| {s.file} | {s.label} | {hp} | {predicted} | {correct} |")
    lines.append("")
    lines.append("## Full per-sample table")
    lines.append("")
    lines.append("| file | label | s1 | s2 | s3 | human_pct | predicted |")
    lines.append("|------|-------|----|----|----|-----------|-----------|")
    for s in sorted(samples, key=lambda s: (s.label, s.file)):
        hp = combined_human_pct(s, chosen_weights)
        predicted = "ai" if hp < chosen_metrics.threshold else "human"
        lines.append(f"| {s.file} | {s.label} | {s.s1} | {s.s2} | {s.s3} | {hp} | {predicted} |")
    lines.append("")
    lines.append("## Caveats")
    lines.append("")
    lines.append("- The grid search fits weights and threshold on this ~40-sample corpus with no")
    lines.append("  held-out split, so the reported F1/accuracy are in-sample and optimistic. The")
    lines.append("  chosen config is only written when it strictly beats the shipped 25/30/45")
    lines.append("  defaults, and the bands are left at their defaults, to limit overfitting.")
    lines.append("- This calibrates the human-vs-AI *decision*, not proof of authorship. The")
    lines.append("  detector remains an estimate; treat borderline `human_pct` values as review flags.")
    lines.append("- Re-run after any change to the corpus or the `ai_detector` stages, since the")
    lines.append("  per-stage scores (and therefore the best weights) can shift.")
    lines.append("")
    _REPORT_OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    samples = load_samples()
    best_weights, best_metrics, default_weights, default_metrics = grid_search(samples)

    used_tuned = (round(best_metrics.f1, 6), round(best_metrics.accuracy, 6)) > (
        round(default_metrics.f1, 6), round(default_metrics.accuracy, 6))
    chosen_weights = best_weights if used_tuned else default_weights
    chosen_metrics = best_metrics if used_tuned else default_metrics

    write_weights(chosen_weights)
    write_report(samples, chosen_weights, chosen_metrics, default_weights, default_metrics, used_tuned)

    n_human = sum(1 for s in samples if s.label == "human")
    n_ai = sum(1 for s in samples if s.label == "ai")
    print(f"Corpus: {len(samples)} samples (human={n_human}, ai={n_ai}, "
          f"hard={sum(1 for s in samples if s.hard)})")
    print(f"Default weights: best F1={default_metrics.f1:.3f} acc={default_metrics.accuracy:.3f} "
          f"thr={default_metrics.threshold}")
    print(f"Best grid weights: {_fmt_w(chosen_weights)}")
    print(f"Tuned beat defaults? {'YES' if used_tuned else 'no (defaults written)'}")
    print(f"Chosen: thr={chosen_metrics.threshold} "
          f"precision={chosen_metrics.precision:.3f} recall={chosen_metrics.recall:.3f} "
          f"F1={chosen_metrics.f1:.3f} accuracy={chosen_metrics.accuracy:.3f}")
    print(f"Confusion (positive=ai): TP={chosen_metrics.tp} FP={chosen_metrics.fp} "
          f"FN={chosen_metrics.fn} TN={chosen_metrics.tn}")
    print(f"Wrote {_WEIGHTS_OUT.relative_to(_ROOT)} and {_REPORT_OUT.relative_to(_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
