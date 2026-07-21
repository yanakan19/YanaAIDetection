"""Stage 1 — Wikipedia "Signs of AI writing" lexicon/pattern filter.

Deterministic, regex-only, zero token cost. Runs FIRST in the pipeline because it needs no
statistics and no judgment call: every hit is an exact, named word/phrase/pattern documented
by the community-maintained Wikipedia essay "Wikipedia:Signs of AI writing" (see
references/wikipedia_signs_of_ai_writing.md for the full sourced list and category
breakdown). Treat every hit as a flag to review and likely reword, never as proof on its own
— the essay itself is a pattern catalogue, not a detector.

This is the general-purpose, domain-neutral version of the word list originally built as
rule R7a in this repo's CV/cover-letter pipeline (Source Files/command_reference.md).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

# Category 1 — overused single-word "editorial adjectives" / puffery.
_OVERUSED_WORDS = [
    "delve", "delves", "delving", "intricate", "intricacies", "pivotal", "underscore",
    "underscores", "underscoring", "crucial", "boast", "boasts", "foster", "fosters",
    "enhance", "enhances", "elevate", "elevates", "unlock", "unlocks", "garner", "garners",
    "bolstered", "meticulous", "meticulously", "nuanced", "comprehensive", "seamless",
    "seamlessly", "vibrant", "enduring", "interplay", "emphasizing", "notably",
]

# Category 2 — grandeur nouns (metaphors that lend borrowed weight to a flat subject).
_GRANDEUR_NOUNS = [
    "tapestry", "landscape", "realm", "mosaic", "ecosystem", "symphony", "labyrinth",
    "beacon", "cornerstone", "bedrock", "testament", "cacophony", "kaleidoscope", "odyssey",
]

# Category 3 — stock phrases / clichéd transitions (checked as substrings, case-insensitive).
_STOCK_PHRASES = [
    "it is important to note", "it's important to note", "in today's fast-paced world",
    "in today's ever-evolving", "stands as a testament to", "serves as a testament to",
    "plays a vital role in", "plays a pivotal role in", "navigate the complexities of",
    "cutting-edge", "at the end of the day", "in today's digital age",
]
# Fulsome self-praise adjectives, checked separately since they're single words but belong
# to the "stock phrase" spirit (flattering the subject rather than describing it).
_SELF_PRAISE_ADJECTIVES = ["fascinating", "captivating", "remarkable", "majestic", "game-changing"]

# Transition padding — flagged only when DENSITY is high (see _transition_density), not on
# a single occurrence, since these are legitimate words used sparingly by any writer.
_TRANSITION_WORDS = ["moreover", "furthermore", "in summary", "in conclusion", "overall"]

# Category 4 — rhetorical/structural regex patterns (compiled once).
_PATTERNS = {
    "not_only_but_also": re.compile(r"\bnot only\b.{0,80}?\bbut also\b", re.I | re.S),
    "not_just_its": re.compile(r"\bit'?s not just\b.{0,60}?,?\s*it'?s\b", re.I | re.S),
    "editorializing_gerund": re.compile(
        r"\b(highlighting|underscoring|showcasing|illustrating|demonstrating)\b\s*[a-z ]{0,40}[.,]?\s*$",
        re.I | re.M,
    ),
    "false_range": re.compile(r"\branging from\b.{0,60}?\bto\b", re.I | re.S),
}


@dataclass(frozen=True)
class LexiconHit:
    category: str
    marker: str
    count: int
    contexts: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Stage1Result:
    hits: list[LexiconHit]
    em_dash_count: int
    em_dash_per_100_words: float
    word_count: int
    score: int  # 0-100, higher = more AI-like lexicon signal
    summary: str

    def has_hits(self) -> bool:
        return bool(self.hits) or self.em_dash_per_100_words >= 1.0


def _context(text: str, start: int, end: int, radius: int = 30) -> str:
    lo = max(0, start - radius)
    hi = min(len(text), end + radius)
    snippet = text[lo:hi].replace("\n", " ").strip()
    return f"...{snippet}..." if (lo > 0 or hi < len(text)) else snippet


def _find_word_hits(text: str, words: list[str], category: str) -> list[LexiconHit]:
    hits = []
    for w in words:
        pattern = re.compile(r"\b" + re.escape(w) + r"\b", re.I)
        matches = list(pattern.finditer(text))
        if matches:
            contexts = [_context(text, m.start(), m.end()) for m in matches[:3]]
            hits.append(LexiconHit(category=category, marker=w, count=len(matches), contexts=contexts))
    return hits


def _find_phrase_hits(text: str, phrases: list[str], category: str) -> list[LexiconHit]:
    hits = []
    lower = text.lower()
    for p in phrases:
        count = lower.count(p.lower())
        if count:
            idx = lower.find(p.lower())
            hits.append(LexiconHit(category=category, marker=p, count=count,
                                    contexts=[_context(text, idx, idx + len(p))]))
    return hits


def _find_pattern_hits(text: str) -> list[LexiconHit]:
    hits = []
    for name, pattern in _PATTERNS.items():
        matches = list(pattern.finditer(text))
        if matches:
            contexts = [_context(text, m.start(), m.end(), radius=15) for m in matches[:3]]
            hits.append(LexiconHit(category="rhetorical_pattern", marker=name, count=len(matches), contexts=contexts))
    return hits


def _transition_density(text: str, word_count: int) -> LexiconHit | None:
    lower = text.lower()
    total = sum(lower.count(t) for t in _TRANSITION_WORDS)
    # Flag only when transitions appear denser than roughly 1 per 150 words — a couple of
    # "moreover"s in a long document is normal writing, not a tell.
    if word_count > 0 and total / word_count > (1 / 150):
        return LexiconHit(category="transition_padding", marker="high transition-word density",
                           count=total, contexts=[f"{total} transition words across {word_count} words"])
    return None


def analyze(text: str) -> Stage1Result:
    """Run the Wikipedia-sourced lexicon/pattern filter over `text`. Pure string/regex
    matching — deterministic, reproducible, zero token cost, no external calls."""
    text = text or ""
    words = re.findall(r"[A-Za-z][A-Za-z'\-]*", text)
    word_count = len(words)

    hits: list[LexiconHit] = []
    hits += _find_word_hits(text, _OVERUSED_WORDS, "overused_vocabulary")
    hits += _find_word_hits(text, _GRANDEUR_NOUNS, "grandeur_noun")
    hits += _find_phrase_hits(text, _STOCK_PHRASES, "stock_phrase")
    hits += _find_word_hits(text, _SELF_PRAISE_ADJECTIVES, "self_praise_adjective")
    hits += _find_pattern_hits(text)
    td = _transition_density(text, word_count)
    if td:
        hits.append(td)

    em_dash_count = text.count("—") + text.count("--")
    em_dash_per_100 = (em_dash_count / word_count * 100) if word_count else 0.0

    # Score: each distinct marker contributes weight by category severity, capped at 100.
    # Rhetorical patterns and grandeur nouns are the strongest tells (harder for a careless
    # editor to produce by accident); plain overused words are common enough that a single
    # hit is weighted lightly, but repeats push the score up fast.
    weights = {
        "overused_vocabulary": 6, "grandeur_noun": 10, "stock_phrase": 12,
        "self_praise_adjective": 10, "rhetorical_pattern": 14, "transition_padding": 8,
    }
    raw = sum(min(weights.get(h.category, 8) * h.count, weights.get(h.category, 8) * 3) for h in hits)
    raw += min(em_dash_per_100 * 8, 24)  # em-dash density contributes independently
    score = max(0, min(100, round(raw)))

    if not hits and em_dash_per_100 < 1.0:
        summary = "No Wikipedia-documented AI-writing markers found."
    else:
        top = sorted(hits, key=lambda h: h.count, reverse=True)[:3]
        parts = [f"{h.marker} (x{h.count})" for h in top]
        if em_dash_per_100 >= 1.0:
            parts.append(f"em dash density {em_dash_per_100:.1f}/100 words")
        summary = "Flagged: " + ", ".join(parts)

    return Stage1Result(
        hits=hits, em_dash_count=em_dash_count, em_dash_per_100_words=round(em_dash_per_100, 2),
        word_count=word_count, score=score, summary=summary,
    )
