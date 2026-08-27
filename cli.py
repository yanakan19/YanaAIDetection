#!/usr/bin/env python3
"""YanaAIDetection CLI — run the 3-stage pipeline over a text file or stdin.

Usage:
    python3 cli.py path/to/text.txt
    python3 cli.py -              # read from stdin
    python3 cli.py path/to/text.txt --json

Zero token cost, zero network calls, zero external dependencies beyond the standard
library — runs anywhere Python 3.9+ is available.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ai_detector import run_pipeline  # noqa: E402


def _report_to_dict(report) -> dict:
    return {
        "stage1_lexicon": {
            "score": report.stage1.score,
            "summary": report.stage1.summary,
            "em_dash_per_100_words": report.stage1.em_dash_per_100_words,
            "bold_run_count": report.stage1.bold_run_count,
            "hits": [asdict(h) for h in report.stage1.hits],
            "dampening_notes": report.stage1.dampening_notes,
        },
        "stage2_soft": {
            "score": report.stage2.score,
            "band": report.stage2.band,
            "summary": report.stage2.summary,
            "findings": [asdict(f) for f in report.stage2.findings],
            "filler_hits": report.stage2.filler_hits,
            "dampening_notes": report.stage2.dampening_notes,
        },
        "stage3_hard": {
            "score": report.stage3.score,
            "verdict": report.stage3.verdict,
            "confidence": report.stage3.confidence,
            "source": report.stage3.source,
            "conclusion": report.stage3.conclusion,
            "signals": [asdict(s) for s in report.stage3.signals],
            "caveats": report.stage3.caveats,
            "dampening_notes": report.stage3.dampening_notes,
        },
        "context": asdict(report.context) if report.context is not None else None,
        "config": report.config,
        "combined_ai_score": report.combined_ai_score,
        "human_confidence_pct": report.human_confidence_pct,
        "band": report.band,
        "needs_review": report.needs_review,
        "headline": report.headline,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", help="path to a text file, or '-' to read from stdin")
    ap.add_argument("--json", action="store_true", help="emit machine-readable JSON instead of plain text")
    args = ap.parse_args()

    text = sys.stdin.read() if args.path == "-" else Path(args.path).read_text(encoding="utf-8", errors="ignore")
    report = run_pipeline(text)

    if args.json:
        print(json.dumps(_report_to_dict(report), indent=2, ensure_ascii=False))
    else:
        print(report.render())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
