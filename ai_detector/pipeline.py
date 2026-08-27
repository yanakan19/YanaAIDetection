"""YanaAIDetection — 3-stage pipeline orchestrator.

Runs, in this fixed order:
  Stage 1 (ai_detector.stage1_lexicon) — Wikipedia "Signs of AI writing" lexicon/pattern
           filter. Deterministic, exact-match, always runs first because it needs no
           statistics — it is a pure filter over documented tells.
  Stage 2 (ai_detector.stage2_soft)    — soft stylistic self-check: sentence-length
           variance, opening variety, specificity, punctuation rhythm, filler presence.
  Stage 3 (ai_detector.stage3_hard)    — hard statistical detector (the imported
           ai-text-detector skill, or its vendored equivalent): a trained-signal weighted
           score with verdict/confidence and perplexity-proxy signals.

Each stage is independently usable (`stage1_lexicon.analyze(text)` etc.) for callers who
only want one check; `run_pipeline` combines all three into one report with a single
headline "human-writing confidence" percentage and named band.

Stage weights and the band table are loaded from `ai_detector/weights.json` when present, so
the calibration workflow can retune them without touching code; malformed or missing config
falls back to the built-in 25/30/45 defaults (validated and clamped either way). The loaded
config is attached to every report (`report.config`) and available via `get_config()`.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Tuple

from . import stage1_lexicon, stage2_soft, stage3_hard
from .stage1_lexicon import TextContext, detect_context

_WEIGHTS_PATH = Path(__file__).with_name("weights.json")

# Built-in fallbacks — used verbatim when weights.json is absent or malformed. Mirrors this
# repo's existing R10 band table so a human-writing percentage always maps to the same band.
_DEFAULT_STAGE_WEIGHTS: Dict[str, float] = {"stage1": 0.25, "stage2": 0.30, "stage3": 0.45}
_DEFAULT_BANDS: List[Tuple[float, str]] = [
    (95.0, "Very Low"), (90.0, "Low"), (80.0, "Moderate"), (70.0, "Elevated"), (0.0, "High"),
]


def _valid_stage_weights(raw: Any) -> Tuple[Dict[str, float], bool]:
    """Accept only a dict of finite, non-negative numbers for stage1/2/3. Returns
    (weights, from_file) where from_file is False when the fallback defaults were used."""
    if not isinstance(raw, dict):
        return dict(_DEFAULT_STAGE_WEIGHTS), False
    out: Dict[str, float] = {}
    for key in ("stage1", "stage2", "stage3"):
        v = raw.get(key)
        if not isinstance(v, (int, float)) or isinstance(v, bool):
            return dict(_DEFAULT_STAGE_WEIGHTS), False
        fv = float(v)
        if fv != fv or fv in (float("inf"), float("-inf")) or fv < 0:  # NaN/inf/negative
            return dict(_DEFAULT_STAGE_WEIGHTS), False
        out[key] = min(fv, 10.0)  # clamp absurd magnitudes; normalised at use anyway
    if sum(out.values()) <= 0:
        return dict(_DEFAULT_STAGE_WEIGHTS), False
    return out, True


def _valid_bands(raw: Any) -> Tuple[List[Tuple[float, str]], bool]:
    """Accept only a list of [threshold(0-100), name] pairs; else defaults. Sorted desc.
    Returns (bands, from_file)."""
    if not isinstance(raw, list) or not raw:
        return list(_DEFAULT_BANDS), False
    out: List[Tuple[float, str]] = []
    for item in raw:
        if not isinstance(item, (list, tuple)) or len(item) != 2:
            return list(_DEFAULT_BANDS), False
        threshold, name = item
        if isinstance(threshold, bool) or not isinstance(threshold, (int, float)):
            return list(_DEFAULT_BANDS), False
        if not isinstance(name, str) or not (0 <= float(threshold) <= 100):
            return list(_DEFAULT_BANDS), False
        out.append((float(threshold), name))
    out.sort(key=lambda b: b[0], reverse=True)
    return out, True


def get_config() -> Dict[str, Any]:
    """Load and validate weights.json, returning a clean config dict. Re-reads the file every
    call so a calibration pass that regenerates it is picked up immediately; any read/parse/
    validation failure falls back silently to the built-in defaults. Keys:
      stage_weights: {stage1,stage2,stage3} floats
      bands:         list of [threshold, name]
      source:        "weights.json" or "built-in defaults"
    """
    try:
        data = json.loads(_WEIGHTS_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"stage_weights": dict(_DEFAULT_STAGE_WEIGHTS),
                "bands": [list(b) for b in _DEFAULT_BANDS], "source": "built-in defaults"}
    weights, w_from_file = _valid_stage_weights(data.get("stage_weights"))
    bands, b_from_file = _valid_bands(data.get("bands"))
    # Honest source label: "weights.json" only if at least one field was actually taken from
    # the file; if the file parsed but every field was invalid, we ran on defaults — say so.
    source = "weights.json" if (w_from_file or b_from_file) else "built-in defaults"
    return {"stage_weights": weights, "bands": [list(b) for b in bands], "source": source}


# Backwards-friendly alias — some callers may prefer a load_* name.
load_config = get_config


def _band_for(human_pct: float, bands: List[Tuple[float, str]]) -> str:
    for floor, name in bands:
        if human_pct >= floor:
            return name
    return "High"


@dataclass(frozen=True)
class PipelineReport:
    stage1: stage1_lexicon.Stage1Result
    stage2: stage2_soft.Stage2Result
    stage3: stage3_hard.Stage3Result
    combined_ai_score: int
    human_confidence_pct: int
    band: str
    needs_review: bool
    headline: str
    context: TextContext = None  # type: ignore[assignment]  # shared dampening context
    config: Dict[str, Any] = field(default_factory=dict)  # effective stage weights + bands

    def render(self) -> str:
        """Plain-text report in the same order as the 3 stages, ending with the headline —
        mirrors this project's existing "show commands + output in the transcript" style."""
        lines = [
            "=== Stage 1: Wikipedia lexicon/pattern filter ===",
            self.stage1.summary,
            f"score={self.stage1.score}/100  em_dash_density={self.stage1.em_dash_per_100_words}/100 words",
        ]
        for h in self.stage1.hits:
            lines.append(f"  - [{h.category}] {h.marker!r} x{h.count}")
        lines += [
            "",
            "=== Stage 2: Soft stylistic self-check ===",
            self.stage2.summary,
            f"score={self.stage2.score}/100  band={self.stage2.band}",
        ]
        for f in self.stage2.findings:
            lines.append(f"  - {f.metric}: {f.note} [{f.band}]")
        if self.stage2.filler_hits:
            lines.append(f"  - filler/hedge phrases: {', '.join(self.stage2.filler_hits)}")
        lines += [
            "",
            "=== Stage 3: Hard statistical detector ===",
            f"source={self.stage3.source}",
            self.stage3.conclusion,
            f"score={self.stage3.score}/100  verdict={self.stage3.verdict}  confidence={self.stage3.confidence}",
        ]
        for s in self.stage3.strongest_signals():
            lines.append(f"  - {s.name}: {s.note}")

        # False-positive dampening applied this run — surfaced, never silent.
        damp = list(getattr(self.context, "notes", []) or [])
        damp += list(self.stage1.dampening_notes) + list(self.stage2.dampening_notes) + list(self.stage3.dampening_notes)
        if damp:
            lines += ["", "=== False-positive dampening applied ==="]
            for note in dict.fromkeys(damp):  # de-dupe, preserve order
                lines.append(f"  ~ {note}")

        lines += [
            "",
            "=== Combined result ===",
            self.headline,
        ]
        if self.needs_review:
            lines.append("Review recommended: Stage 1 found explicit Wikipedia-documented AI-writing markers "
                          "regardless of the combined numeric score.")
        for c in self.stage3.caveats:
            lines.append(f"  * {c}")
        return "\n".join(lines)


def run_pipeline(text: str) -> PipelineReport:
    config = get_config()
    weights = config["stage_weights"]
    bands = [tuple(b) for b in config["bands"]]

    # Classify the sample ONCE, then hand the same context to every stage so all three dampen
    # consistently (short / ESL-or-informal / technical) instead of re-detecting three ways.
    ctx = detect_context(text)
    s1 = stage1_lexicon.analyze(text, ctx)
    s2 = stage2_soft.analyze(text, ctx)
    s3 = stage3_hard.analyze(text, ctx)

    # Weighted average of the three stage scores. Normalising by the weight sum keeps the
    # combined score in 0..100 whatever (validated) weights the calibration pass supplies.
    w_sum = weights["stage1"] + weights["stage2"] + weights["stage3"]
    combined = (
        weights["stage1"] * s1.score
        + weights["stage2"] * s2.score
        + weights["stage3"] * s3.score
    ) / (w_sum or 1.0)
    combined_score = max(0, min(100, round(combined)))
    human_pct = 100 - combined_score
    band = _band_for(human_pct, bands)
    needs_review = s1.has_hits()

    headline = f"{human_pct}% — {band} (combined AI-likelihood {combined_score}/100)"

    return PipelineReport(
        stage1=s1, stage2=s2, stage3=s3, combined_ai_score=combined_score,
        human_confidence_pct=human_pct, band=band, needs_review=needs_review, headline=headline,
        context=ctx, config=config,
    )
