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
to a vendored copy of the same algorithm, refined with one additional signal
(`passive_voice_density`) added during this build, so YanaAIDetection never hard-depends on a
specific sibling path and works fully standalone.
"""
from __future__ import annotations

import re
import statistics
import sys
import zlib
from dataclasses import dataclass, field
from pathlib import Path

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
]

_TRANSITIONS = [
    "first", "second", "third", "moreover", "furthermore", "however", "therefore",
    "ultimately", "additionally", "in summary", "in conclusion", "on the other hand",
]

# Refinement added in this build: passive constructions ("was conducted", "has been shown",
# "is considered") are over-represented in unedited LLM prose relative to active-voice human
# writing on the same subject matter — a signal absent from the originally-imported skill.
_PASSIVE_PATTERN = re.compile(
    r"\b(is|are|was|were|be|been|being)\s+\w+ed\b|\b(is|are|was|were|be|been|being)\s+\w+en\b",
    re.I,
)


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
    signals: list[Signal]
    caveats: list[str]
    source: str  # "aidetect (installed package)" or "vendored fallback"

    def strongest_signals(self, limit: int = 4) -> list[Signal]:
        return sorted(self.signals, key=lambda s: (s.value * s.weight, s.weight), reverse=True)[:limit]


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?。！？])\s+|[\n]+", text) if s.strip()]


def _words(text: str) -> list[str]:
    return re.findall(r"[A-Za-z][A-Za-z'\-]*|[一-鿿]", text.lower())


def _clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def _score_to_verdict(score: int) -> str:
    if score >= 70:
        return "high_ai_likelihood"
    if score >= 45:
        return "mixed_or_uncertain"
    return "low_ai_likelihood"


def _try_installed_analyze():
    """Prefer the actual installed `aidetect` package (tools/ai-detector in this repo) so
    Stage 3 stays byte-for-byte identical to the imported skill wherever it's available."""
    try:
        from aidetect.core import analyze_text  # type: ignore
        return analyze_text
    except ImportError:
        return None


def _vendored_analyze(text: str) -> Stage3Result:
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

    signals = [
        Signal("low_burstiness", _clamp01((0.62 - burstiness) / 0.62), 0.18,
               f"Sentence-length variation is {'low' if burstiness < 0.35 else 'normal'}; burstiness={burstiness:.2f}."),
        Signal("formulaic_markers", _clamp01(marker_hits / 5), 0.20,
               f"Matched {marker_hits} common AI-like phrase patterns."),
        Signal("transition_density", _clamp01((transition_hits / max(1, word_count)) * 55), 0.12,
               f"Found {transition_hits} explicit discourse transitions across {word_count} words."),
        Signal("lexical_smoothness", _clamp01((0.62 - unique_ratio) / 0.32), 0.16,
               f"Unique-token ratio={unique_ratio:.2f}; lower values can indicate templated prose."),
        Signal("structured_answer_shape", _clamp01((listish_lines + headingish_lines) / 8), 0.10,
               f"Detected {listish_lines} list-like lines and {headingish_lines} heading-like lines."),
        Signal("compressibility", _clamp01((0.55 - compression_ratio) / 0.28), 0.12,
               f"Compression ratio={compression_ratio:.2f}; highly compressible text may be repetitive."),
        Signal("passive_voice_density", _clamp01((passive_density - 0.15) / 0.5), 0.12,
               f"Passive-construction density={passive_density:.2f} per sentence."),
    ]

    score = round(sum(s.value * s.weight for s in signals) / sum(s.weight for s in signals) * 100)
    verdict = _score_to_verdict(score)
    confidence = "medium" if word_count >= 250 else "low"

    caveats = [
        "Do not use this as proof of authorship or misconduct.",
        "Paraphrasing, editing, domain style, ESL writing, templates, and short samples can distort results.",
        "For high-stakes use, compare against known writing samples and require human review.",
    ]
    conclusion = {
        "high_ai_likelihood": f"AI-like signals are present, but this {confidence}-confidence score is a risk estimate rather than proof.",
        "mixed_or_uncertain": f"The sample shows mixed AI-like and human-like signals, so the result is uncertain at {score}/100.",
        "low_ai_likelihood": "AI-like signals are limited in this sample, though the result remains an imperfect estimate.",
    }[verdict]

    return Stage3Result(
        score=score, verdict=verdict, confidence=confidence, word_count=word_count,
        conclusion=conclusion, signals=signals, caveats=caveats, source="vendored fallback",
    )


def analyze(text: str) -> Stage3Result:
    installed = _try_installed_analyze()
    if installed is None:
        return _vendored_analyze(text)

    result = installed(text)
    signals = [Signal(s.name, s.value, s.weight, s.note) for s in result.signals]
    return Stage3Result(
        score=result.score, verdict=result.verdict, confidence=result.confidence,
        word_count=result.word_count, conclusion=result.conclusion, signals=signals,
        caveats=result.caveats, source="aidetect (installed package)",
    )
