"""YanaAIDetection — 3-stage pipeline orchestrator.

Runs, in this fixed order:
  Stage 1 (ai_detector.stage1_lexicon) — Wikipedia "Signs of AI writing" lexicon/pattern
           filter. Deterministic, exact-match, always runs first because it needs no
           statistics — it is a pure filter over documented tells.
  Stage 2 (ai_detector.stage2_soft)    — soft stylistic self-check: sentence-length
           variance, opening variety, specificity, filler presence, overall rhythm.
  Stage 3 (ai_detector.stage3_hard)    — hard statistical detector (the imported
           ai-text-detector skill, or its vendored equivalent): a trained-signal weighted
           score with verdict/confidence.

Each stage is independently usable (`stage1_lexicon.analyze(text)` etc.) for callers who
only want one check; `run_pipeline` combines all three into one report with a single
headline "human-writing confidence" percentage and named band, mirroring the convention
this project already uses for CV/cover-letter AI-detection reporting.
"""
from __future__ import annotations

from dataclasses import dataclass

from . import stage1_lexicon, stage2_soft, stage3_hard

# Mirrors this repo's existing R10 band table (Source Files/command_reference.md), so a
# human-writing percentage always maps to the same named band everywhere it's reported.
_BANDS = [
    (95, "Very Low"),
    (90, "Low"),
    (80, "Moderate"),
    (70, "Elevated"),
    (0, "High"),
]

# Stage weights for the combined headline score: the hard detector (Stage 3) carries the
# most weight since it is the most holistically tuned signal set; Stage 1's exact lexicon
# matches and Stage 2's stylistic heuristics each still meaningfully move the needle.
_WEIGHTS = {"stage1": 0.25, "stage2": 0.30, "stage3": 0.45}


def _band_for(human_pct: float) -> str:
    for floor, name in _BANDS:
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
    s1 = stage1_lexicon.analyze(text)
    s2 = stage2_soft.analyze(text)
    s3 = stage3_hard.analyze(text)

    combined = (
        _WEIGHTS["stage1"] * s1.score
        + _WEIGHTS["stage2"] * s2.score
        + _WEIGHTS["stage3"] * s3.score
    )
    combined_score = max(0, min(100, round(combined)))
    human_pct = 100 - combined_score
    band = _band_for(human_pct)
    needs_review = s1.has_hits()

    headline = f"{human_pct}% — {band} (combined AI-likelihood {combined_score}/100)"

    return PipelineReport(
        stage1=s1, stage2=s2, stage3=s3, combined_ai_score=combined_score,
        human_confidence_pct=human_pct, band=band, needs_review=needs_review, headline=headline,
    )
