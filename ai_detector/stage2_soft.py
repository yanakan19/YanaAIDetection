"""Stage 2 — soft stylistic self-check (refined, made deterministic).

This stage generalises and formalises what the original R10 "SOFT (self)" rule asked a
model to eyeball qualitatively ("score low/med/high on sentence-length variance, opening
variety, specificity, filler presence, overall rhythm"). Turning it into fixed, reproducible
arithmetic is the refinement this build asked for: the same text now gets the same soft
score every time, from anyone running this file, instead of depending on one model's
in-context judgment call on the day it happened to read the draft.

Deliberately distinct from Stage 1 (exact lexicon/pattern matches) and Stage 3 (the
statistically-weighted hard detector): Stage 2 measures STYLE — the shape and texture of
the prose — rather than matching specific banned words or running a trained-signal model.
Zero token cost, zero external calls, same spirit as the other two stages.
"""
from __future__ import annotations

import re
import statistics
from dataclasses import dataclass, field

# Common filler/hedge phrases that pad prose without adding information — generalised from
# this repo's R7 humanisation rule (originally scoped to job-application writing) to any
# first-person or persuasive prose.
_FILLER_PHRASES = [
    "i am passionate about", "i am eager to", "i thrive in", "fast-paced environment",
    "hit the ground running", "leverage my skills", "dynamic team", "results-driven",
    "i am confident that", "at the end of the day", "when it comes to", "needless to say",
    "in today's world", "it goes without saying", "i believe that i", "i feel that i",
    "i think that i",
]

_HEDGE_OPENERS = ["i believe", "i feel", "i think", "in my opinion", "it could be argued"]


@dataclass(frozen=True)
class SoftFinding:
    metric: str
    value: float
    band: str  # low / medium / high (AI-like risk band for THIS metric)
    note: str


@dataclass(frozen=True)
class Stage2Result:
    findings: list[SoftFinding]
    filler_hits: list[str] = field(default_factory=list)
    score: int = 0  # 0-100, higher = more AI-like
    band: str = "low"
    summary: str = ""


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


def _words(s: str) -> list[str]:
    return re.findall(r"[A-Za-z][A-Za-z'\-]*", s)


def _burstiness(sentences: list[str]) -> tuple[float, str]:
    lengths = [len(_words(s)) for s in sentences if _words(s)]
    if len(lengths) < 3:
        return 0.0, "low"
    mean = statistics.mean(lengths)
    stdev = statistics.pstdev(lengths)
    burstiness = stdev / mean if mean else 0.0
    # Human prose typically bursts (short punchy sentences mixed with long ones);
    # burstiness below ~0.35 reads as suspiciously uniform sentence-to-sentence.
    band = "high" if burstiness < 0.25 else ("medium" if burstiness < 0.4 else "low")
    return round(burstiness, 3), band


def _opening_variety(sentences: list[str]) -> tuple[float, str]:
    openers = []
    for s in sentences:
        w = _words(s)
        if w:
            openers.append(" ".join(w[:2]).lower())
    if len(openers) < 3:
        return 1.0, "low"
    unique_ratio = len(set(openers)) / len(openers)
    band = "high" if unique_ratio < 0.5 else ("medium" if unique_ratio < 0.75 else "low")
    return round(unique_ratio, 3), band


def _specificity(text: str, sentences: list[str]) -> tuple[float, str]:
    """Concrete-detail density: numbers, quoted terms, and capitalised non-sentence-initial
    words (a rough proxy for named entities/proper nouns) per sentence. Low density reads
    as vague, unanchored prose — a classic AI-tell when a claim has no named tool, figure,
    date, or stakeholder attached to it."""
    numbers = len(re.findall(r"\b\d+([.,]\d+)?%?\b", text))
    quoted = len(re.findall(r'"[^"]{2,40}"|\'[^\']{2,40}\'', text))
    proper_nouns = 0
    for s in sentences:
        w = _words(s)
        proper_nouns += sum(1 for tok in w[1:] if tok[:1].isupper())
    if not sentences:
        return 0.0, "high"
    density = (numbers + quoted + proper_nouns) / len(sentences)
    band = "high" if density < 0.5 else ("medium" if density < 1.2 else "low")
    return round(density, 2), band


def _filler_hits(text: str) -> list[str]:
    lower = text.lower()
    hits = [p for p in _FILLER_PHRASES if p in lower]
    hits += [p for p in _HEDGE_OPENERS if p in lower]
    return hits


_BAND_WEIGHT = {"low": 0, "medium": 12, "high": 24}


def analyze(text: str) -> Stage2Result:
    text = text or ""
    sentences = _sentences(text)

    burstiness_val, burstiness_band = _burstiness(sentences)
    opening_val, opening_band = _opening_variety(sentences)
    specificity_val, specificity_band = _specificity(text, sentences)
    fillers = _filler_hits(text)
    filler_band = "high" if len(fillers) >= 3 else ("medium" if len(fillers) >= 1 else "low")

    findings = [
        SoftFinding("sentence_length_variance", burstiness_val, burstiness_band,
                    f"burstiness={burstiness_val} (lower = more uniform = more AI-like)"),
        SoftFinding("opening_variety", opening_val, opening_band,
                    f"unique-opener ratio={opening_val} (lower = more repetitive openings)"),
        SoftFinding("specificity", specificity_val, specificity_band,
                    f"concrete-detail density={specificity_val} per sentence (lower = vaguer)"),
        SoftFinding("filler_presence", float(len(fillers)), filler_band,
                    f"{len(fillers)} filler/hedge phrase(s) matched"),
    ]

    raw = sum(_BAND_WEIGHT[f.band] for f in findings)
    score = max(0, min(100, raw))
    band = "high" if score >= 60 else ("medium" if score >= 30 else "low")

    high_or_medium = [f.metric for f in findings if f.band != "low"]
    summary = ("Overall rhythm reads naturally; no soft-check metric flagged."
               if not high_or_medium else
               "Flagged metrics: " + ", ".join(high_or_medium) + ".")

    return Stage2Result(findings=findings, filler_hits=fillers, score=score, band=band, summary=summary)
