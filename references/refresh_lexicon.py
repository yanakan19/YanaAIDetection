#!/usr/bin/env python3
"""Offline-safe Stage 1 lexicon refresh helper.

Regenerates candidate word/phrase lists for `ai_detector/stage1_lexicon.py` from a LOCALLY
SAVED copy of the Wikipedia essay "Wikipedia:Signs of AI writing" — never from the network.

WHY THIS EXISTS
    The essay is community-maintained and shifts as model behaviour changes (e.g. "delve"
    spiked in 2023-2024, then declined). Rather than hand-editing the Python lists blind, an
    editor can save the current essay text to a local file, run this script, and diff the
    suggested terms against what stage1_lexicon.py already ships.

HARD RULES (match the project's constraints)
    * NO network calls, ever — not at import, not at run. You fetch/save the essay yourself
      (browser "Save as", or copy-paste the article body) into a local file. This script only
      reads that local file.
    * This module performs NOTHING at import time, and the detector never imports it. It is a
      standalone maintenance tool, run by hand.
    * If no local essay copy is found, it prints a short note explaining how to provide one
      and exits 0 (graceful no-op) — it never errors and never blocks anything.

USAGE
    # 1. Save the essay body to one of the default paths (see LOCAL_ESSAY_CANDIDATES), or:
    python3 references/refresh_lexicon.py --essay path/to/saved_essay.txt
    # 2. Read the printed suggestions and update ai_detector/stage1_lexicon.py by hand —
    #    this tool suggests, it never auto-writes the detector (curation stays human).

    python3 references/refresh_lexicon.py --json      # emit suggestions as JSON
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List

_HERE = Path(__file__).resolve().parent

# Where we look for a locally-saved copy of the essay, in order. None of these are shipped;
# an editor drops one in when they want to refresh. (.md/.txt/.wiki plain-text copies work.)
LOCAL_ESSAY_CANDIDATES: List[Path] = [
    _HERE / "wikipedia_signs_of_ai_writing_essay.txt",
    _HERE / "wikipedia_signs_of_ai_writing_essay.md",
    _HERE / "wikipedia_signs_of_ai_writing_essay.wiki",
    _HERE / "_wikipedia_essay_local.txt",
]

# Very common English words we never want to promote into the lexicon even if the essay
# quotes them in passing — they would wreck precision.
_STOPish = frozenset("""
the a an and or but of to in on at by for with from into is are was were be this that it as
word words phrase phrases text writing example examples use used using like such more most
""".split())


def _find_local_essay(explicit: str | None) -> Path | None:
    if explicit:
        p = Path(explicit).expanduser()
        return p if p.is_file() else None
    for cand in LOCAL_ESSAY_CANDIDATES:
        if cand.is_file():
            return cand
    return None


def _extract_terms(essay_text: str) -> Dict[str, List[str]]:
    """Pull candidate terms from the saved essay. Two cheap, deterministic heuristics:
      * backtick / quote-marked terms (`delve`, "tapestry"), and
      * italic/bold wiki-markup terms (''delve'', '''tapestry''').
    Split by rough length into single-word vs multi-word (phrase) buckets. This is a
    SUGGESTION generator — a human still curates the result into the right category.
    """
    candidates: List[str] = []
    candidates += re.findall(r"`([^`]{2,40})`", essay_text)
    candidates += re.findall(r'"([A-Za-z][A-Za-z \'\-]{1,38})"', essay_text)
    candidates += re.findall(r"''+([A-Za-z][A-Za-z '\-]{1,38}?)''+", essay_text)  # wiki italics/bold

    singles: List[str] = []
    phrases: List[str] = []
    seen = set()
    for raw in candidates:
        term = raw.strip().lower().strip(".,;:")
        if not term or term in seen:
            continue
        seen.add(term)
        parts = term.split()
        if len(parts) == 1:
            if term not in _STOPish and re.fullmatch(r"[a-z][a-z'\-]+", term):
                singles.append(term)
        elif 2 <= len(parts) <= 6:
            phrases.append(term)
    return {"single_words": sorted(singles), "phrases": sorted(phrases)}


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Offline Stage 1 lexicon refresh (suggestions only).")
    ap.add_argument("--essay", help="path to a locally-saved copy of the essay text")
    ap.add_argument("--json", action="store_true", help="emit suggestions as JSON")
    args = ap.parse_args(argv)

    essay_path = _find_local_essay(args.essay)
    if essay_path is None:
        print("[refresh_lexicon] No local essay copy found — nothing to do (graceful no-op).")
        print("  Provide one by saving the essay body to one of:")
        for cand in LOCAL_ESSAY_CANDIDATES:
            print(f"    - {cand}")
        print("  or pass --essay path/to/saved_essay.txt . This tool NEVER fetches from the network.")
        return 0

    terms = _extract_terms(essay_path.read_text(encoding="utf-8", errors="ignore"))
    if args.json:
        print(json.dumps({"source": str(essay_path), **terms}, indent=2, ensure_ascii=False))
        return 0

    print(f"[refresh_lexicon] Parsed local copy: {essay_path}")
    print(f"  {len(terms['single_words'])} candidate single words, {len(terms['phrases'])} candidate phrases.")
    print("\n# Suggested single-word candidates (curate into _OVERUSED_WORDS / _GRANDEUR_NOUNS / etc.):")
    print("[" + ", ".join(f'"{w}"' for w in terms["single_words"]) + "]")
    print("\n# Suggested phrase candidates (curate into _STOCK_PHRASES):")
    print("[" + ", ".join(f'"{p}"' for p in terms["phrases"]) + "]")
    print("\nReview against ai_detector/stage1_lexicon.py and update by hand — curation stays human.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
