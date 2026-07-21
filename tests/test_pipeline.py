"""Sanity tests for the 3-stage pipeline. Run with: python3 -m pytest YanaAIDetection/tests
or standalone: python3 YanaAIDetection/tests/test_pipeline.py
"""
from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT))

from ai_detector import run_pipeline  # noqa: E402
from ai_detector import stage1_lexicon, stage2_soft, stage3_hard  # noqa: E402

_AI_SAMPLE = (_ROOT / "examples" / "sample_ai_like.txt").read_text(encoding="utf-8")
_HUMAN_SAMPLE = (_ROOT / "examples" / "sample_human_like.txt").read_text(encoding="utf-8")


def test_stage1_flags_known_ai_markers():
    result = stage1_lexicon.analyze(_AI_SAMPLE)
    assert result.has_hits()
    markers = {h.marker for h in result.hits}
    assert "unlock" in markers or "nuanced" in markers or "comprehensive" in markers


def test_stage1_clean_on_plain_human_prose():
    result = stage1_lexicon.analyze(_HUMAN_SAMPLE)
    assert result.score < stage1_lexicon.analyze(_AI_SAMPLE).score


def test_stage2_runs_without_error_on_both_samples():
    for sample in (_AI_SAMPLE, _HUMAN_SAMPLE):
        result = stage2_soft.analyze(sample)
        assert 0 <= result.score <= 100
        assert result.band in ("low", "medium", "high")


def test_stage3_short_text_reports_insufficient():
    result = stage3_hard.analyze("Too short to analyze.")
    assert result.verdict == "insufficient_text"


def test_stage3_differentiates_ai_and_human_samples():
    ai_result = stage3_hard.analyze(_AI_SAMPLE)
    human_result = stage3_hard.analyze(_HUMAN_SAMPLE)
    assert ai_result.score > human_result.score


def test_pipeline_combined_report_shape():
    report = run_pipeline(_AI_SAMPLE)
    assert 0 <= report.combined_ai_score <= 100
    assert 0 <= report.human_confidence_pct <= 100
    assert report.band in ("Very Low", "Low", "Moderate", "Elevated", "High")
    assert report.human_confidence_pct == 100 - report.combined_ai_score
    rendered = report.render()
    assert "Stage 1" in rendered and "Stage 2" in rendered and "Stage 3" in rendered


def test_pipeline_ai_sample_scores_worse_than_human_sample():
    ai_report = run_pipeline(_AI_SAMPLE)
    human_report = run_pipeline(_HUMAN_SAMPLE)
    assert ai_report.human_confidence_pct < human_report.human_confidence_pct


if __name__ == "__main__":
    tests = [v for k, v in list(globals().items()) if k.startswith("test_") and callable(v)]
    failures = 0
    for t in tests:
        try:
            t()
            print(f"PASS {t.__name__}")
        except AssertionError as exc:
            failures += 1
            print(f"FAIL {t.__name__}: {exc}")
    print(f"\n{len(tests) - failures}/{len(tests)} passed")
    raise SystemExit(1 if failures else 0)
