"""Per-stage unit tests for the 3-stage detector.

Plain-assert style matching tests/test_pipeline.py (runnable standalone, no pytest needed).
Offline, fast, deterministic. Asserts RANGES and ORDERINGS on the stable public API
(`analyze(text).score`), never brittle exact score equalities.

Run: python3 tests/test_stages.py
"""
from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT))

from ai_detector import stage1_lexicon, stage2_soft, stage3_hard  # noqa: E402

_AI_SAMPLE = (_ROOT / "examples" / "sample_ai_like.txt").read_text(encoding="utf-8")
_HUMAN_SAMPLE = (_ROOT / "examples" / "sample_human_like.txt").read_text(encoding="utf-8")


# --- generic robustness: every stage survives empty / tiny input -----------------------

def test_all_stages_handle_empty_string():
    for mod in (stage1_lexicon, stage2_soft, stage3_hard):
        result = mod.analyze("")
        assert 0 <= result.score <= 100, f"{mod.__name__} score out of range on empty input"


def test_all_stages_handle_whitespace_only():
    for mod in (stage1_lexicon, stage2_soft, stage3_hard):
        result = mod.analyze("   \n\t  ")
        assert 0 <= result.score <= 100


def test_all_stages_handle_very_short_text():
    for mod in (stage1_lexicon, stage2_soft, stage3_hard):
        result = mod.analyze("Hello there.")
        assert 0 <= result.score <= 100
        assert isinstance(result.score, int)


# --- Stage 1: exact lexicon/pattern filter ---------------------------------------------

def test_stage1_empty_is_clean():
    result = stage1_lexicon.analyze("")
    assert result.score == 0
    assert not result.has_hits()


def test_stage1_flags_documented_markers():
    text = ("This comprehensive tapestry serves as a testament to innovation, and we must "
            "delve into its nuanced intricacies to unlock its potential.")
    result = stage1_lexicon.analyze(text)
    assert result.has_hits()
    assert result.score > 0


def test_stage1_orders_ai_above_human():
    assert stage1_lexicon.analyze(_AI_SAMPLE).score >= stage1_lexicon.analyze(_HUMAN_SAMPLE).score


# --- Stage 2: soft stylistic self-check ------------------------------------------------

def test_stage2_band_is_valid_label():
    for sample in (_AI_SAMPLE, _HUMAN_SAMPLE, "", "Short."):
        result = stage2_soft.analyze(sample)
        assert result.band in ("low", "medium", "high")


def test_stage2_score_in_range_on_samples():
    for sample in (_AI_SAMPLE, _HUMAN_SAMPLE):
        result = stage2_soft.analyze(sample)
        assert 0 <= result.score <= 100


# --- Stage 3: hard statistical detector ------------------------------------------------

def test_stage3_short_text_is_insufficient():
    result = stage3_hard.analyze("Too short to analyze.")
    assert result.verdict == "insufficient_text"
    assert result.score == 0


def test_stage3_orders_obvious_ai_above_human():
    ai_score = stage3_hard.analyze(_AI_SAMPLE).score
    human_score = stage3_hard.analyze(_HUMAN_SAMPLE).score
    assert ai_score > human_score


def test_stage3_reports_a_verdict_on_long_text():
    # A long, obviously-AI paragraph should clear the word floor and produce a real verdict.
    result = stage3_hard.analyze(_AI_SAMPLE)
    assert result.verdict != "insufficient_text"
    assert result.word_count >= 80


# --- overall stage ordering on the two shipped examples --------------------------------

def test_every_stage_scores_ai_example_at_least_as_high_as_human():
    for mod in (stage1_lexicon, stage2_soft, stage3_hard):
        ai = mod.analyze(_AI_SAMPLE).score
        human = mod.analyze(_HUMAN_SAMPLE).score
        assert ai >= human, f"{mod.__name__}: expected AI example >= human example"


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
