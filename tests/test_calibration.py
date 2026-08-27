"""Pipeline-level and calibration tests.

Covers:
  - band monotonicity: higher combined AI score -> lower-or-equal human confidence, and
    the invariant human_pct == 100 - combined_ai_score;
  - the weights.json loader: a valid file is respected, a malformed / missing file falls
    back gracefully and the pipeline still runs and returns a valid report;
  - a corpus-level check: at the best swept threshold the detector classifies a reasonable
    majority (>= 70%) of the labeled corpus correctly, and humans out-score AI on average.

Plain-assert style matching tests/test_pipeline.py. Offline, deterministic, fast.
Run: python3 tests/test_calibration.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT))

from ai_detector import run_pipeline  # noqa: E402

_WEIGHTS = _ROOT / "ai_detector" / "weights.json"
_CORPUS = _ROOT / "calibration" / "corpus"
_VALID_BANDS = ("Very Low", "Low", "Moderate", "Elevated", "High")

# Graded from clearly human to clearly AI — used for monotonicity checks.
_HUMAN_TEXT = (_ROOT / "examples" / "sample_human_like.txt").read_text(encoding="utf-8")
_AI_TEXT = (_ROOT / "examples" / "sample_ai_like.txt").read_text(encoding="utf-8")
_STRONG_AI_TEXT = (
    "In today's fast-paced world, it is important to note that leaders must foster a "
    "comprehensive and nuanced approach. Moreover, they must delve into the intricate "
    "tapestry of collaboration, communication, and continuous improvement. Furthermore, "
    "this serves as a testament to the pivotal role of innovation. Ultimately, organizations "
    "must unlock their full potential to navigate the complexities of the modern landscape. "
    "In conclusion, a holistic and forward-thinking strategy underscores lasting success."
)


def test_pipeline_invariant_human_pct_complements_combined():
    for text in (_HUMAN_TEXT, _AI_TEXT, _STRONG_AI_TEXT):
        report = run_pipeline(text)
        assert report.human_confidence_pct == 100 - report.combined_ai_score
        assert 0 <= report.human_confidence_pct <= 100
        assert report.band in _VALID_BANDS


def test_band_monotonic_with_combined_score():
    # Sort three graded reports by combined AI score; human_pct must be non-increasing and the
    # band position (in the ordered band table) must not improve as AI score rises.
    reports = [run_pipeline(t) for t in (_HUMAN_TEXT, _AI_TEXT, _STRONG_AI_TEXT)]
    reports.sort(key=lambda r: r.combined_ai_score)
    for a, b in zip(reports, reports[1:]):
        assert a.human_confidence_pct >= b.human_confidence_pct
        assert _VALID_BANDS.index(a.band) <= _VALID_BANDS.index(b.band)


def test_obvious_ai_lands_below_obvious_human():
    human = run_pipeline(_HUMAN_TEXT).human_confidence_pct
    strong_ai = run_pipeline(_STRONG_AI_TEXT).human_confidence_pct
    assert strong_ai < human


def _run_with_weights_file(content, is_json=True):
    """Write a weights.json (or raw string), run the pipeline, always restore the original."""
    original = _WEIGHTS.read_text(encoding="utf-8") if _WEIGHTS.exists() else None
    try:
        if content is None:
            if _WEIGHTS.exists():
                _WEIGHTS.unlink()
        else:
            payload = json.dumps(content) if is_json else content
            _WEIGHTS.write_text(payload, encoding="utf-8")
        return run_pipeline(_AI_TEXT)
    finally:
        if original is None:
            if _WEIGHTS.exists():
                _WEIGHTS.unlink()
        else:
            _WEIGHTS.write_text(original, encoding="utf-8")


def test_valid_weights_file_is_respected():
    # A valid custom config must produce a well-formed report (loader accepts it).
    cfg = {"stage_weights": {"stage1": 0.2, "stage2": 0.3, "stage3": 0.5},
           "bands": [[95, "Very Low"], [90, "Low"], [80, "Moderate"], [70, "Elevated"], [0, "High"]]}
    report = _run_with_weights_file(cfg)
    assert 0 <= report.human_confidence_pct <= 100
    assert report.band in _VALID_BANDS


def test_malformed_weights_file_falls_back_gracefully():
    # Garbage JSON must not crash the pipeline — it should silently use defaults and still run.
    report = _run_with_weights_file("{ this is not valid json ", is_json=False)
    assert 0 <= report.human_confidence_pct <= 100
    assert report.band in _VALID_BANDS


def test_missing_weights_file_falls_back_gracefully():
    report = _run_with_weights_file(None)
    assert 0 <= report.human_confidence_pct <= 100
    assert report.band in _VALID_BANDS


def test_weights_with_bad_types_falls_back_gracefully():
    # Non-numeric weights / wrong shapes must be rejected without raising.
    cfg = {"stage_weights": {"stage1": "lots", "stage2": None, "stage3": True},
           "bands": "not-a-list"}
    report = _run_with_weights_file(cfg)
    assert 0 <= report.human_confidence_pct <= 100
    assert report.band in _VALID_BANDS


def _load_corpus_rows():
    manifest = json.loads((_CORPUS / "manifest.json").read_text(encoding="utf-8"))
    rows = []
    for entry in manifest["samples"]:
        text = (_CORPUS / entry["file"]).read_text(encoding="utf-8")
        rows.append((entry["label"], run_pipeline(text).human_confidence_pct))
    return rows


def test_corpus_majority_classified_correctly():
    rows = _load_corpus_rows()
    assert len(rows) >= 20
    # Best accuracy over a threshold sweep must comfortably clear a majority.
    best_acc = 0.0
    for thr in range(50, 97):
        acc = sum(1 for label, hp in rows if (hp < thr) == (label == "ai")) / len(rows)
        best_acc = max(best_acc, acc)
    assert best_acc >= 0.70, f"corpus best-threshold accuracy {best_acc:.3f} < 0.70"


def test_corpus_humans_outscore_ai_on_average():
    rows = _load_corpus_rows()
    human = [hp for label, hp in rows if label == "human"]
    ai = [hp for label, hp in rows if label == "ai"]
    assert human and ai
    assert sum(human) / len(human) > sum(ai) / len(ai)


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
