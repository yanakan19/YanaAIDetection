"""Stage 3 — hard statistical detector ("the imported skill").

This is the third and final stage: a trained-signal, weighted statistical detector, as
distinct from Stage 1's exact lexicon matches and Stage 2's stylistic self-check heuristics.

Provenance: this repo previously imported a third-party Claude/Codex skill,
`tools/ai-detector` (package name `aidetect`, skill id `ai-text-detector-github`), which
implements a lightweight, explainable, fully-offline AI-likeness scorer (burstiness,
formulaic-phrase matching, transition density, lexical smoothness, structured-answer shape,
compressibility). When that package is importable (this repo, or anywhere the ai-detector
skill has been installed alongside this one), Stage 3 calls it directly so the two skills
never drift out of sync. When it is NOT importable — e.g. this folder has been copied out to
its own repo/skill install with no sibling `tools/ai-detector` present — Stage 3 falls back
to a vendored copy of the same algorithm, refined in this build with four extra signals:
`passive_voice_density` plus three offline "perplexity-proxy" measures that free detectors
approximate — `ngram_repetition`, `sentence_length_entropy`, and `function_word_regularity`.
It also dampens the passive/uniformity/structure penalties, explainably, on technical and
ESL/informal prose so YanaAIDetection over-flags those far less.
"""
from __future__ import annotations

import math
import re
import statistics
import sys
import zlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from .stage1_lexicon import TextContext, detect_context

# Best-effort: if this folder is still sitting inside the original YanaCustom repo (sibling
# `tools/ai-detector/src`), add that path so the real imported skill is used instead of the
# vendored fallback below. Silently skipped once this folder is copied out on its own — no
# hard dependency, just a nicety while both live in the same checkout.
_SIBLING_AIDETECT_SRC = Path(__file__).resolve().parents[2] / "tools" / "ai-detector" / "src"
if _SIBLING_AIDETECT_SRC.is_dir() and str(_SIBLING_AIDETECT_SRC) not in sys.path:
    sys.path.insert(0, str(_SIBLING_AIDETECT_SRC))

_AI_MARKERS = [
    r"\bas an ai\b", r"\bi cannot\b", r"\bit is important to note\b",
    r"\bdelve\b", r"\bnuanced\b", r"\btestament to\b", r"\bunlock\b",
    r"\bcomprehensive\b", r"\bin conclusion\b", r"\boverall\b",
    r"\bnot only .* but also\b", r"\bwhile .* it is also\b",
    r"\bit'?s not just .*,? it'?s\b", r"\bwhen it comes to\b", r"\bin today'?s\b",
]

_TRANSITIONS = [
    "first", "second", "third", "moreover", "furthermore", "however", "therefore",
    "ultimately", "additionally", "in summary", "in conclusion", "on the other hand",
    "consequently", "importantly", "notably",
]

# Refinement added in this build: passive constructions ("was conducted", "has been shown",
# "is considered") are over-represented in unedited LLM prose relative to active-voice human
# writing on the same subject matter — a signal absent from the originally-imported skill.
_PASSIVE_PATTERN = re.compile(
    r"\b(is|are|was|were|be|been|being)\s+\w+ed\b|\b(is|are|was|were|be|been|being)\s+\w+en\b",
    re.I,
)

# Function words for the distribution-regularity signal. A closed-class list is stable and
# language-model-independent, so the measure stays fully deterministic and offline.
_FUNCTION_WORDS = frozenset("""
a an the of to in on at by for with from into onto up down over under again then once and but
or nor so yet as if because while although though unless until whether is are was were be been
being am do does did have has had having i you he she it we they me him her us them my your his
its our their this that these those not no can could will would shall should may might must about
above across after against along among around before behind below beneath beside between beyond
during except inside near off out outside per since through throughout toward towards upon within
without also more most such very than too much many few
""".split())


@dataclass(frozen=True)
class Signal:
    name: str
    value: float
    weight: float
    note: str


@dataclass(frozen=True)
class Stage3Result:
    score: int
    verdict: str
    confidence: str
    word_count: int
    conclusion: str
    signals: List[Signal]
    caveats: List[str]
    source: str  # "aidetect (installed package)" or "vendored fallback"
    dampening_notes: List[str] = field(default_factory=list)  # explain any FP dampening applied

    def strongest_signals(self, limit: int = 4) -> List[Signal]:
        return sorted(self.signals, key=lambda s: (s.value * s.weight, s.weight), reverse=True)[:limit]


def _sentences(text: str) -> List[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?。！？])\s+|[\n]+", text) if s.strip()]


def _words(text: str) -> List[str]:
    return re.findall(r"[A-Za-z][A-Za-z'\-]*|[一-鿿]", text.lower())


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def _score_to_verdict(score: int) -> str:
    if score >= 70:
        return "high_ai_likelihood"
    if score >= 45:
        return "mixed_or_uncertain"
    return "low_ai_likelihood"


def _ngram_repetition(words: List[str]) -> float:
    """Perplexity proxy — fraction of bigrams+trigrams that are repeats. Low-perplexity
    (templated/machine) text reuses its own n-grams more than varied human prose does."""
    def repeat_rate(n: int) -> float:
        if len(words) < n + 1:
            return 0.0
        grams = [tuple(words[i:i + n]) for i in range(len(words) - n + 1)]
        return 1.0 - (len(set(grams)) / len(grams))
    return 0.5 * repeat_rate(2) + 0.5 * repeat_rate(3)


def _sentence_length_entropy(sentence_lengths: List[int]) -> float:
    """Normalised Shannon entropy of the sentence-length distribution (bucketed by 3 words).
    Returns 0..1 where HIGHER = more varied = more human. Machine prose clusters lengths, so
    its entropy is lower."""
    if len(sentence_lengths) < 3:
        return 1.0  # too few sentences to judge — treat as maximally varied (no penalty)
    buckets: Dict[int, int] = {}
    for length in sentence_lengths:
        b = length // 3
        buckets[b] = buckets.get(b, 0) + 1
    total = sum(buckets.values())
    entropy = -sum((c / total) * math.log2(c / total) for c in buckets.values())
    max_entropy = math.log2(len(buckets)) if len(buckets) > 1 else 1.0
    return entropy / max_entropy if max_entropy else 1.0


def _function_word_regularity(sentences: List[str]) -> float:
    """Function-word distribution regularity — coefficient of variation of the function-word
    ratio from sentence to sentence. Returns 0..1 where HIGHER = more uniform = more AI-like
    (machine prose keeps a near-constant function-word density; humans vary it a lot)."""
    ratios: List[float] = []
    for s in sentences:
        w = _words(s)
        if len(w) >= 4:
            ratios.append(sum(1 for t in w if t in _FUNCTION_WORDS) / len(w))
    if len(ratios) < 3:
        return 0.0  # too few usable sentences — do not penalise
    mean = statistics.mean(ratios)
    cov = (statistics.pstdev(ratios) / mean) if mean else 0.0
    # CoV of ~0 → perfectly regular → 1.0; CoV of ~0.5+ → human-variable → 0.0.
    return _clamp01((0.5 - cov) / 0.5)


def _try_installed_analyze():
    """Prefer the actual installed `aidetect` package (tools/ai-detector in this repo) so
    Stage 3 stays byte-for-byte identical to the imported skill wherever it's available."""
    try:
        from aidetect.core import analyze_text  # type: ignore
        return analyze_text
    except ImportError:
        return None


def _vendored_analyze(text: str, ctx: TextContext) -> Stage3Result:
    raw = text or ""
    normalized = re.sub(r"\s+", " ", raw).strip()
    words = _words(normalized)
    sentences = _sentences(raw)
    word_count = len(words)

    if word_count < 80:
        return Stage3Result(
            score=0, verdict="insufficient_text", confidence="low", word_count=word_count,
            conclusion="The sample is too short for a meaningful hard-detector estimate.",
            signals=[], caveats=["Provide at least ~80 words for a less noisy estimate."],
            source="vendored fallback",
            dampening_notes=["Below 80 words: hard-detector statistics suppressed entirely (too noisy)."],
        )

    sentence_lengths = [max(1, len(_words(s))) for s in sentences] or [word_count]
    avg_len = statistics.mean(sentence_lengths)
    stdev_len = statistics.pstdev(sentence_lengths) if len(sentence_lengths) > 1 else 0.0
    burstiness = stdev_len / avg_len if avg_len else 0.0

    unique_ratio = len(set(words)) / word_count
    marker_hits = sum(1 for p in _AI_MARKERS if re.search(p, normalized, re.I | re.S))
    transition_hits = sum(normalized.lower().count(t) for t in _TRANSITIONS)
    listish_lines = len(re.findall(r"(?m)^\s*(?:[-*•]|\d+[.)])\s+", raw))
    headingish_lines = len(re.findall(r"(?m)^\s{0,3}#{1,3}\s+|^\s{0,3}[A-Z][A-Za-z ]{3,}:\s*$", raw))
    compressed = len(zlib.compress(normalized.encode("utf-8")))
    compression_ratio = compressed / max(1, len(normalized.encode("utf-8")))
    passive_hits = len(_PASSIVE_PATTERN.findall(normalized))
    passive_density = passive_hits / max(1, len(sentences))
    ngram_rep = _ngram_repetition(words)
    length_entropy = _sentence_length_entropy(sentence_lengths)
    fw_regularity = _function_word_regularity(sentences)

    signals = [
        Signal("low_burstiness", _clamp01((0.62 - burstiness) / 0.62), 0.16,
               f"Sentence-length variation is {'low' if burstiness < 0.35 else 'normal'}; burstiness={burstiness:.2f}."),
        Signal("formulaic_markers", _clamp01(marker_hits / 5), 0.18,
               f"Matched {marker_hits} common AI-like phrase patterns."),
        Signal("transition_density", _clamp01((transition_hits / max(1, word_count)) * 55), 0.10,
               f"Found {transition_hits} explicit discourse transitions across {word_count} words."),
        Signal("lexical_smoothness", _clamp01((0.62 - unique_ratio) / 0.32), 0.13,
               f"Unique-token ratio={unique_ratio:.2f}; lower values can indicate templated prose."),
        Signal("structured_answer_shape", _clamp01((listish_lines + headingish_lines) / 8), 0.08,
               f"Detected {listish_lines} list-like lines and {headingish_lines} heading-like lines."),
        Signal("compressibility", _clamp01((0.55 - compression_ratio) / 0.28), 0.10,
               f"Compression ratio={compression_ratio:.2f}; highly compressible text may be repetitive."),
        Signal("passive_voice_density", _clamp01((passive_density - 0.15) / 0.5), 0.10,
               f"Passive-construction density={passive_density:.2f} per sentence."),
        # --- perplexity-proxy signals added in this build -------------------------------
        Signal("ngram_repetition", _clamp01((ngram_rep - 0.05) / 0.30), 0.13,
               f"Bigram/trigram repeat rate={ngram_rep:.2f}; higher = lower perplexity = more machine-like."),
        Signal("sentence_length_entropy", _clamp01((0.85 - length_entropy) / 0.55), 0.10,
               f"Sentence-length entropy={length_entropy:.2f} (normalised); lower = more uniform pacing."),
        Signal("function_word_regularity", fw_regularity, 0.08,
               f"Function-word density regularity={fw_regularity:.2f}; higher = machine-even function-word use."),
    ]

    # ---- explainable dampening on technical / ESL prose (item 4) -----------------------
    # These are exactly the signals that fire on legitimate technical or non-native writing:
    # scale their WEIGHTS down (never touch the raw values, which stay inspectable) so the
    # weighted average is pulled toward the un-dampened signals. Every reduction is recorded.
    dampening_notes: List[str] = []
    factors: Dict[str, float] = {}
    if ctx.is_technical:
        factors.update({
            "passive_voice_density": 0.35, "low_burstiness": 0.5,
            "structured_answer_shape": 0.3, "transition_density": 0.6,
        })
        dampening_notes.append("Technical/scientific context: weights for passive-voice, "
                               "low-burstiness, list-shape and transition-density reduced.")
    if ctx.is_esl_or_informal:
        for k, v in {"lexical_smoothness": 0.5, "low_burstiness": 0.6,
                     "compressibility": 0.6, "function_word_regularity": 0.6}.items():
            factors[k] = min(factors.get(k, 1.0), v)
        dampening_notes.append("ESL/informal context: weights for lexical-smoothness, "
                               "low-burstiness, compressibility and function-word regularity reduced.")

    eff_weights = [s.weight * factors.get(s.name, 1.0) for s in signals]
    total_w = sum(eff_weights) or 1.0
    score = round(sum(s.value * w for s, w in zip(signals, eff_weights)) / total_w * 100)
    score = max(0, min(100, score))
    verdict = _score_to_verdict(score)
    confidence = "medium" if word_count >= 250 else "low"

    caveats = [
        "Do not use this as proof of authorship or misconduct.",
        "Paraphrasing, editing, domain style, ESL writing, templates, and short samples can distort results.",
        "For high-stakes use, compare against known writing samples and require human review.",
    ]
    caveats += dampening_notes  # surface the dampening in the shipped caveats, not silently
    conclusion = {
        "high_ai_likelihood": f"AI-like signals are present, but this {confidence}-confidence score is a risk estimate rather than proof.",
        "mixed_or_uncertain": f"The sample shows mixed AI-like and human-like signals, so the result is uncertain at {score}/100.",
        "low_ai_likelihood": "AI-like signals are limited in this sample, though the result remains an imperfect estimate.",
    }[verdict]

    return Stage3Result(
        score=score, verdict=verdict, confidence=confidence, word_count=word_count,
        conclusion=conclusion, signals=signals, caveats=caveats, source="vendored fallback",
        dampening_notes=dampening_notes,
    )


def analyze(text: str, context: Optional[TextContext] = None) -> Stage3Result:
    """Hard statistical estimate. `context` optional (auto-detected for direct single-stage
    callers; supplied by the pipeline). Dampening applies only in the vendored path; when the
    installed `aidetect` package is used it is returned verbatim to stay in sync with it."""
    ctx = context if context is not None else detect_context(text)
    installed = _try_installed_analyze()
    if installed is None:
        return _vendored_analyze(text, ctx)

    result = installed(text)
    signals = [Signal(s.name, s.value, s.weight, s.note) for s in result.signals]
    return Stage3Result(
        score=result.score, verdict=result.verdict, confidence=result.confidence,
        word_count=result.word_count, conclusion=result.conclusion, signals=signals,
        caveats=result.caveats, source="aidetect (installed package)",
    )
