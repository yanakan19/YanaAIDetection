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

Signals: sentence-length variance (burstiness), opening-word variety, concrete-detail
specificity, filler/hedge presence, and — added in this build — punctuation-rhythm
regularity (how mechanically even the clause-to-clause pacing is). All five are dampened,
explainably, on short / ESL-or-informal / technical prose (see stage1_lexicon.detect_context).
"""
from __future__ import annotations

import re
import statistics
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from .stage1_lexicon import TextContext, detect_context

# Common filler/hedge phrases that pad prose without adding information — generalised from
# this repo's R7 humanisation rule (originally scoped to job-application writing) to any
# first-person or persuasive prose.
_FILLER_PHRASES = [
    "i am passionate about", "i am eager to", "i thrive in", "fast-paced environment",
    "hit the ground running", "leverage my skills", "dynamic team", "results-driven",
    "i am confident that", "at the end of the day", "when it comes to", "needless to say",
    "in today's world", "it goes without saying", "i believe that i", "i feel that i",
    "i think that i", "in order to", "it is worth noting", "it should be noted",
    "a wide range of", "play a crucial role", "when it comes down to it",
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
    findings: List[SoftFinding]
    filler_hits: List[str] = field(default_factory=list)
    score: int = 0  # 0-100, higher = more AI-like
    band: str = "low"
    summary: str = ""
    dampening_notes: List[str] = field(default_factory=list)  # explain any FP dampening applied


def _sentences(text: str) -> List[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


def _words(s: str) -> List[str]:
    return re.findall(r"[A-Za-z][A-Za-z'\-]*", s)


def _burstiness(sentences: List[str]) -> Tuple[float, str]:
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


def _opening_variety(sentences: List[str]) -> Tuple[float, str]:
    openers: List[str] = []
    for s in sentences:
        w = _words(s)
        if w:
            openers.append(" ".join(w[:2]).lower())
    if len(openers) < 3:
        return 1.0, "low"
    unique_ratio = len(set(openers)) / len(openers)
    band = "high" if unique_ratio < 0.5 else ("medium" if unique_ratio < 0.75 else "low")
    return round(unique_ratio, 3), band


def _specificity(text: str, sentences: List[str]) -> Tuple[float, str]:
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


def _punctuation_rhythm(text: str, sentences: List[str]) -> Tuple[float, str]:
    """New signal — punctuation-rhythm regularity.

    Two things at once: (a) how EVEN the gaps between punctuation marks are (LLM prose tends
    to place commas/dashes on a metronomic beat, so the coefficient of variation of the
    word-gaps between marks is low), and (b) how little variety there is in terminal marks
    (machine prose is almost all '.'; humans mix '?', '!', ';', ':', '—'). We combine them
    into one 0..1 regularity score — higher = more mechanically even = more AI-like.
    """
    # (a) gaps (in words) between successive in-sentence punctuation marks.
    tokens = re.findall(r"[A-Za-z][A-Za-z'\-]*|[,;:—]|--", text)
    gaps: List[int] = []
    run = 0
    for tok in tokens:
        if tok in (",", ";", ":", "—", "--"):
            gaps.append(run)
            run = 0
        else:
            run += 1
    if len(gaps) >= 3:
        mean = statistics.mean(gaps)
        cov = (statistics.pstdev(gaps) / mean) if mean else 0.0
        # Low CoV → even rhythm → AI-like. Map CoV in [0, 0.8] to regularity in [1, 0].
        gap_regularity = max(0.0, min(1.0, (0.8 - cov) / 0.8))
    else:
        gap_regularity = 0.0  # too few marks to judge — do not penalise

    # (b) terminal-mark variety across sentences (fraction that are NOT a plain period).
    terminals = [s[-1] for s in sentences if s and s[-1] in ".!?"]
    if terminals:
        non_period = sum(1 for t in terminals if t != ".")
        variety = non_period / len(terminals)
    else:
        variety = 0.0
    monotony = 1.0 - min(1.0, variety * 3)  # any decent share of ? / ! pulls monotony down

    regularity = round(0.65 * gap_regularity + 0.35 * monotony, 3)
    band = "high" if regularity > 0.75 else ("medium" if regularity > 0.55 else "low")
    return regularity, band


def _filler_hits(text: str) -> List[str]:
    lower = text.lower()
    hits = [p for p in _FILLER_PHRASES if p in lower]
    hits += [p for p in _HEDGE_OPENERS if p in lower]
    return hits


_BAND_WEIGHT = {"low": 0, "medium": 12, "high": 24}
# One notch down the band ladder, used when a dampener eases a metric on short/ESL/technical
# text rather than zeroing it outright.
_BAND_DOWN = {"high": "medium", "medium": "low", "low": "low"}


def _damp(band: str) -> str:
    return _BAND_DOWN[band]


def analyze(text: str, context: Optional[TextContext] = None) -> Stage2Result:
    """Score the soft stylistic self-check. `context` is optional (auto-detected when a single
    stage is called directly; passed in by the pipeline). Dampening is explicit: on short,
    ESL/informal, or technical prose the relevant metric is stepped down one band and the
    reason recorded in `dampening_notes`, never silently zeroed."""
    text = text or ""
    ctx = context if context is not None else detect_context(text)
    sentences = _sentences(text)

    burstiness_val, burstiness_band = _burstiness(sentences)
    opening_val, opening_band = _opening_variety(sentences)
    specificity_val, specificity_band = _specificity(text, sentences)
    punct_val, punct_band = _punctuation_rhythm(text, sentences)
    fillers = _filler_hits(text)
    filler_band = "high" if len(fillers) >= 3 else ("medium" if len(fillers) >= 1 else "low")

    # ---- explainable dampening ---------------------------------------------------------
    dampening_notes: List[str] = []
    # Short text: burstiness / opening / punctuation rhythm are noisy with few sentences.
    if ctx.is_short and len([s for s in sentences if _words(s)]) < 5:
        burstiness_band = _damp(burstiness_band)
        opening_band = _damp(opening_band)
        punct_band = _damp(punct_band)
        specificity_band = _damp(specificity_band)
        dampening_notes.append("Short sample: burstiness / opening / rhythm / specificity bands "
                               "each eased one step (too few sentences to judge reliably).")
    # Technical/scientific: legitimately uniform sentence length and even punctuation.
    if ctx.is_technical:
        burstiness_band = _damp(burstiness_band)
        punct_band = _damp(punct_band)
        dampening_notes.append("Technical context: uniform-sentence-length and punctuation-rhythm "
                               "penalties eased (both are normal in technical/scientific prose).")
    # ESL / informal: uniformity and low specificity are unreliable tells here.
    if ctx.is_esl_or_informal:
        burstiness_band = _damp(burstiness_band)
        specificity_band = _damp(specificity_band)
        dampening_notes.append("ESL/informal markers present: uniformity and specificity penalties "
                               "eased (these do not reliably indicate AI authorship here).")

    findings = [
        SoftFinding("sentence_length_variance", burstiness_val, burstiness_band,
                    f"burstiness={burstiness_val} (lower = more uniform = more AI-like)"),
        SoftFinding("opening_variety", opening_val, opening_band,
                    f"unique-opener ratio={opening_val} (lower = more repetitive openings)"),
        SoftFinding("specificity", specificity_val, specificity_band,
                    f"concrete-detail density={specificity_val} per sentence (lower = vaguer)"),
        SoftFinding("punctuation_rhythm", punct_val, punct_band,
                    f"rhythm regularity={punct_val} (higher = more metronomic punctuation = more AI-like)"),
        SoftFinding("filler_presence", float(len(fillers)), filler_band,
                    f"{len(fillers)} filler/hedge phrase(s) matched"),
    ]

    raw = sum(_BAND_WEIGHT[f.band] for f in findings)
    # Five metrics now instead of four; renormalise so a saturated score still approaches 100
    # (5 * 24 = 120) and the historical "60 = high" threshold keeps its meaning.
    score = max(0, min(100, round(raw / 120 * 100)))
    band = "high" if score >= 60 else ("medium" if score >= 30 else "low")

    high_or_medium = [f.metric for f in findings if f.band != "low"]
    summary = ("Overall rhythm reads naturally; no soft-check metric flagged."
               if not high_or_medium else
               "Flagged metrics: " + ", ".join(high_or_medium) + ".")

    return Stage2Result(findings=findings, filler_hits=fillers, score=score, band=band,
                        summary=summary, dampening_notes=dampening_notes)
