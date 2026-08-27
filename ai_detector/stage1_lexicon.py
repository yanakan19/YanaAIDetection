"""Stage 1 — Wikipedia "Signs of AI writing" lexicon/pattern filter.

Deterministic, regex-only, zero token cost. Runs FIRST in the pipeline because it needs no
statistics and no judgment call: every hit is an exact, named word/phrase/pattern documented
by the community-maintained Wikipedia essay "Wikipedia:Signs of AI writing" (see
references/wikipedia_signs_of_ai_writing.md for the full sourced list and category
breakdown). Treat every hit as a flag to review and likely reword, never as proof on its own
— the essay itself is a pattern catalogue, not a detector.

This is the general-purpose, domain-neutral version of the word list originally built as
rule R7a in this repo's CV/cover-letter pipeline (Source Files/command_reference.md).

This module also hosts the shared, dependency-free `TextContext` detector (`detect_context`)
used by all three stages for false-positive dampening on short / ESL-or-informal /
technical-scientific prose. It lives here because Stage 1 imports nothing from its sibling
stages, so every other stage (and the pipeline) can import the detector from here without a
circular dependency.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional

# ---------------------------------------------------------------------------------------
# Shared text-context detector (false-positive dampening — item 4)
# ---------------------------------------------------------------------------------------
# One deterministic pass that classifies the sample so every stage can dampen the SAME way:
#   - short / very-short text (burstiness & density metrics are noisy on tiny samples)
#   - technical/scientific/code-containing prose (legitimately passive, uniform, list-heavy,
#     symbol- and citation-dense — must NOT be penalised as if it were chatty LLM filler)
#   - ESL / informal writing (small human grammar/spelling irregularities that clean LLM
#     output rarely contains — their presence is evidence a person wrote it)
# Every dampening a stage applies is recorded as a human-readable note so it surfaces in the
# report rather than acting as a silent fudge.

_CITATION_PATTERNS = [
    re.compile(r"\[\d{1,3}\]"),                                        # [1], [12] numeric refs
    re.compile(r"\([A-Z][A-Za-z'-]+(?:\s+(?:et al\.?|and|&)\s+[A-Z][A-Za-z'-]+)?,?\s*\d{4}[a-z]?\)"),  # (Smith, 2020)
    re.compile(r"\bet al\.?", re.I),                                   # et al.
    re.compile(r"\b10\.\d{4,9}/\S+\b"),                               # bare DOI
    re.compile(r"\bdoi:\s*\S+", re.I),                                 # doi: ...
    re.compile(r"\bp\s*[<=>]\s*0?\.\d+"),                             # p < 0.05 stats reporting
]

# Symbols that concentrate in code / math / data, not in ordinary prose.
_TECHNICAL_SYMBOLS = set("{}[]<>=+*/\\|^~_#$%@`")

_FUNCTION_WORDS = frozenset("""
a an the of to in on at by for with from into onto up down over under again further then once
and but or nor so yet as if because while although though unless until whether
is are was were be been being am do does did have has had having
i you he she it we they me him her us them my your his its our their this that these those
not no can could will would shall should may might must
about above across after against along among around before behind below beneath beside
between beyond during except inside near off out outside per since through throughout toward
towards upon within without
""".split())


@dataclass(frozen=True)
class TextContext:
    """Deterministic classification of a sample, shared by all three stages for dampening.

    Booleans are the "apply dampening?" switches; the raw counts/ratios behind them are kept
    so a report can explain WHY a given dampener fired.
    """
    word_count: int
    is_short: bool             # < 80 words — density/burstiness metrics get noisy
    is_very_short: bool        # < 40 words — treat statistical tells as near-uninformative
    code_block_lines: int      # lines inside ``` fences or clearly code-shaped
    inline_code_spans: int     # `backtick` spans
    citation_markers: int      # [1], (Smith, 2020), et al., DOI, p<0.05
    numeric_symbol_ratio: float  # digits+technical-symbols / non-space chars
    is_technical: bool         # code / heavy citations / high symbol density present
    esl_informal_markers: int  # count of small human grammar/spelling irregularities
    is_esl_or_informal: bool   # >= 2 such markers → likely a (possibly non-native) human
    notes: List[str] = field(default_factory=list)  # human-readable, one per active dampener


def _count_code_block_lines(text: str) -> int:
    """Lines fenced in ``` blocks, plus indented/brace-heavy lines that read as code."""
    total = 0
    # Fenced code blocks (```...```): count the lines strictly between fence markers.
    for block in re.findall(r"```.*?```", text, re.S):
        total += max(0, block.count("\n") - 1)
    # 4-space / tab indented lines that are not just wrapped prose (contain code-ish glyphs).
    for line in text.splitlines():
        if re.match(r"^(?: {4,}|\t)", line) and re.search(r"[=;{}()\[\]]|def |class |import ", line):
            total += 1
    return total


def _numeric_symbol_ratio(text: str) -> float:
    non_space = [c for c in text if not c.isspace()]
    if not non_space:
        return 0.0
    hits = sum(1 for c in non_space if c.isdigit() or c in _TECHNICAL_SYMBOLS)
    return hits / len(non_space)


def _esl_informal_markers(text: str, words: List[str]) -> int:
    """Small irregularities a person leaves and polished LLM prose almost never does.

    Deliberately conservative and clearly a PROXY (it also fires on casual/first-draft human
    writing, which is exactly the over-flagging we want to dampen). Never claims to *identify*
    a non-native writer — only that the tell-tale cleanliness of machine prose is absent.
    """
    markers = 0
    # Standalone lowercase "i" used as the pronoun ("i think", "and i said").
    if re.search(r"(?:^|[^\w'])i(?:[^\w']|$)", text):
        markers += 1
    # A sentence that opens with a lowercase letter (after . ! ?).
    if re.search(r"[.!?]\s+[a-z]", text):
        markers += 1
    # Missing space after terminal punctuation ("done.Next thing").
    if re.search(r"[a-z]{2}[.!?][A-Z][a-z]", text):
        markers += 1
    # Immediately repeated word ("the the", "is is") — a typo/dictation tell.
    if re.search(r"\b(\w+)\s+\1\b", text, re.I):
        markers += 1
    # Very simple vocabulary: short mean word length is characteristic of learner/plain prose.
    if words:
        mean_len = sum(len(w) for w in words) / len(words)
        if mean_len < 4.0:
            markers += 1
    # Repeated basic connectors with little variety (very high "and"/"but"/"so" share).
    if words:
        basic = sum(1 for w in words if w.lower() in ("and", "but", "so", "because", "then"))
        if basic / len(words) > 0.06:
            markers += 1
    return markers


def detect_context(text: str) -> TextContext:
    """Classify `text` once for dampening. Pure, deterministic, no external calls."""
    text = text or ""
    words = re.findall(r"[A-Za-z][A-Za-z'\-]*", text)
    wc = len(words)

    code_lines = _count_code_block_lines(text)
    inline_code = len(re.findall(r"`[^`]+`", text))
    citations = sum(len(p.findall(text)) for p in _CITATION_PATTERNS)
    ns_ratio = _numeric_symbol_ratio(text)

    is_short = wc < 80
    is_very_short = wc < 40
    is_technical = bool(code_lines) or inline_code >= 2 or citations >= 2 or ns_ratio >= 0.08
    esl_markers = _esl_informal_markers(text, words)
    is_esl_informal = esl_markers >= 2

    notes: List[str] = []
    if is_very_short:
        notes.append(f"Very short sample ({wc} words): statistical tells treated as near-uninformative.")
    elif is_short:
        notes.append(f"Short sample ({wc} words): density/burstiness metrics dampened as noisy.")
    if is_technical:
        why = []
        if code_lines or inline_code:
            why.append("code")
        if citations >= 2:
            why.append(f"{citations} citation/stat markers")
        if ns_ratio >= 0.08:
            why.append(f"symbol density {ns_ratio:.0%}")
        notes.append("Technical/scientific prose detected (" + ", ".join(why) +
                     "): passive-voice, uniformity and list-shape penalties dampened.")
    if is_esl_informal:
        notes.append(f"ESL/informal markers present ({esl_markers}): clean-machine-prose "
                     "assumptions relaxed (uniformity/smoothness penalties dampened).")

    return TextContext(
        word_count=wc, is_short=is_short, is_very_short=is_very_short,
        code_block_lines=code_lines, inline_code_spans=inline_code, citation_markers=citations,
        numeric_symbol_ratio=round(ns_ratio, 4), is_technical=is_technical,
        esl_informal_markers=esl_markers, is_esl_or_informal=is_esl_informal, notes=notes,
    )


# ---------------------------------------------------------------------------------------
# Stage 1 lexicon / pattern data
# ---------------------------------------------------------------------------------------

# Category 1 — overused single-word "editorial adjectives" / puffery. Strong tells: words a
# subject-matter expert rarely reaches for, that LLMs default to as "safe" impressive picks.
_OVERUSED_WORDS = [
    "delve", "delves", "delving", "intricate", "intricacies", "pivotal", "underscore",
    "underscores", "underscoring", "crucial", "boast", "boasts", "foster", "fosters",
    "fostering", "enhance", "enhances", "enhancing", "elevate", "elevates", "unlock",
    "unlocks", "unlocking", "garner", "garners", "bolstered", "bolster", "meticulous",
    "meticulously", "nuanced", "comprehensive", "seamless", "seamlessly", "vibrant",
    "enduring", "interplay", "emphasizing", "notably", "myriad", "multifaceted",
    "unparalleled", "unprecedented", "harness", "harnessing", "leverage", "leveraging",
    "streamline", "streamlined", "holistic", "invaluable",
]

# Category 1b — "soft" overused words that ALSO occur legitimately in ordinary/technical
# prose ("robust results", "key factor", "valuable data"). Kept in a separate low-weight
# bucket and dampened in technical context so a single honest use barely moves the score;
# only repeats stack up. (Wikipedia essay flags these only "when used as content-free filler".)
_SOFT_OVERUSED_WORDS = [
    "robust", "valuable", "notable", "vital", "essential", "significant", "innovative",
    "cutting", "profound", "remarkable",
]

# Category 2 — grandeur nouns (metaphors that lend borrowed weight to a flat subject).
_GRANDEUR_NOUNS = [
    "tapestry", "landscape", "realm", "mosaic", "ecosystem", "symphony", "labyrinth",
    "beacon", "cornerstone", "bedrock", "testament", "cacophony", "kaleidoscope", "odyssey",
    "treasure trove", "melting pot", "crucible", "juggernaut",
]

# Category 3 — stock phrases / clichéd transitions (checked as substrings, case-insensitive).
_STOCK_PHRASES = [
    "it is important to note", "it's important to note", "it is worth noting",
    "in today's fast-paced world", "in today's ever-evolving", "in today's digital age",
    "in the ever-evolving", "stands as a testament to", "serves as a testament to",
    "serves as a", "plays a vital role in", "plays a pivotal role in", "plays a crucial role in",
    "plays a key role in", "navigate the complexities of", "navigating the complexities",
    "cutting-edge", "at the end of the day", "when it comes to", "a testament to",
    "the world of", "in the realm of", "a rich tapestry", "a wide range of",
    "it is essential to", "it is crucial to", "sheds light on",
]
# Fulsome self-praise adjectives, checked separately since they're single words but belong
# to the "stock phrase" spirit (flattering the subject rather than describing it).
_SELF_PRAISE_ADJECTIVES = ["fascinating", "captivating", "remarkable", "majestic",
                            "game-changing", "groundbreaking", "revolutionary", "transformative"]

# Transition padding — flagged only when DENSITY is high (see _transition_density), not on
# a single occurrence, since these are legitimate words used sparingly by any writer.
_TRANSITION_WORDS = ["moreover", "furthermore", "in summary", "in conclusion", "overall",
                     "additionally", "consequently", "notably", "importantly"]

# Category 4 — rhetorical/structural regex patterns (compiled once).
_PATTERNS = {
    "not_only_but_also": re.compile(r"\bnot only\b.{0,80}?\bbut also\b", re.I | re.S),
    "not_just_its": re.compile(r"\bit'?s not just\b.{0,60}?,?\s*it'?s\b", re.I | re.S),
    "editorializing_gerund": re.compile(
        r"\b(highlighting|underscoring|showcasing|illustrating|demonstrating|reflecting|"
        r"emphasizing|showcasing|signaling|ensuring)\b\s*[a-z ]{0,40}[.,]?\s*$",
        re.I | re.M,
    ),
    "false_range": re.compile(r"\brang(?:e|es|ing) from\b.{0,60}?\bto\b", re.I | re.S),
    # Stacked hedging softeners piled into one clause ("it could be argued that, in some
    # ways, to a certain extent") — the essay's "excessive hedging" tell.
    "stacked_hedging": re.compile(
        r"\b(?:in some ways|to (?:a|some) (?:certain )?extent|arguably|it could be argued|"
        r"one might say|in many respects)\b.{0,60}?\b(?:in some ways|to (?:a|some) "
        r"(?:certain )?extent|arguably|somewhat|perhaps|to some degree)\b",
        re.I | re.S,
    ),
}


@dataclass(frozen=True)
class LexiconHit:
    category: str
    marker: str
    count: int
    contexts: List[str] = field(default_factory=list)


@dataclass(frozen=True)
class Stage1Result:
    hits: List[LexiconHit]
    em_dash_count: int
    em_dash_per_100_words: float
    word_count: int
    score: int  # 0-100, higher = more AI-like lexicon signal
    summary: str
    bold_run_count: int = 0            # markdown **bold** emphasis runs (formatting tell)
    dampening_notes: List[str] = field(default_factory=list)  # explain any FP dampening applied

    def has_hits(self) -> bool:
        return bool(self.hits) or self.em_dash_per_100_words >= 1.0


def _context(text: str, start: int, end: int, radius: int = 30) -> str:
    lo = max(0, start - radius)
    hi = min(len(text), end + radius)
    snippet = text[lo:hi].replace("\n", " ").strip()
    return f"...{snippet}..." if (lo > 0 or hi < len(text)) else snippet


def _find_word_hits(text: str, words: List[str], category: str) -> List[LexiconHit]:
    hits: List[LexiconHit] = []
    for w in words:
        pattern = re.compile(r"\b" + re.escape(w) + r"\b", re.I)
        matches = list(pattern.finditer(text))
        if matches:
            contexts = [_context(text, m.start(), m.end()) for m in matches[:3]]
            hits.append(LexiconHit(category=category, marker=w, count=len(matches), contexts=contexts))
    return hits


def _find_phrase_hits(text: str, phrases: List[str], category: str) -> List[LexiconHit]:
    hits: List[LexiconHit] = []
    lower = text.lower()
    for p in phrases:
        count = lower.count(p.lower())
        if count:
            idx = lower.find(p.lower())
            hits.append(LexiconHit(category=category, marker=p, count=count,
                                    contexts=[_context(text, idx, idx + len(p))]))
    return hits


def _find_pattern_hits(text: str) -> List[LexiconHit]:
    hits: List[LexiconHit] = []
    for name, pattern in _PATTERNS.items():
        matches = list(pattern.finditer(text))
        if matches:
            contexts = [_context(text, m.start(), m.end(), radius=15) for m in matches[:3]]
            hits.append(LexiconHit(category="rhetorical_pattern", marker=name, count=len(matches), contexts=contexts))
    return hits


def _transition_density(text: str, word_count: int) -> Optional[LexiconHit]:
    lower = text.lower()
    total = sum(len(re.findall(r"\b" + re.escape(t) + r"\b", lower)) for t in _TRANSITION_WORDS)
    # Flag only when transitions appear denser than roughly 1 per 120 words — a couple of
    # "moreover"s in a long document is normal writing, not a tell.
    if word_count > 0 and total / word_count > (1 / 120):
        return LexiconHit(category="transition_padding", marker="high transition-word density",
                           count=total, contexts=[f"{total} transition words across {word_count} words"])
    return None


def _bold_run_hit(text: str) -> Optional[LexiconHit]:
    """Markdown **bold** used for in-prose emphasis (Category 5 formatting tell). Flagged only
    when it appears repeatedly, since one bolded term is normal."""
    runs = re.findall(r"\*\*[^*\n]{1,60}\*\*", text)
    if len(runs) >= 3:
        return LexiconHit(category="formatting_tell", marker="repeated **bold** emphasis in prose",
                           count=len(runs), contexts=[r.replace("\n", " ") for r in runs[:3]])
    return None


# Per-category severity weights. Rhetorical patterns / grandeur nouns / stock phrases are the
# strongest tells; plain overused words are common enough that a single hit is light; "soft"
# overused words are lighter still (they occur in honest prose too).
_WEIGHTS = {
    "overused_vocabulary": 6, "soft_overused_vocabulary": 3, "grandeur_noun": 10,
    "stock_phrase": 12, "self_praise_adjective": 10, "rhetorical_pattern": 14,
    "transition_padding": 8, "formatting_tell": 9,
}


def analyze(text: str, context: Optional[TextContext] = None) -> Stage1Result:
    """Run the Wikipedia-sourced lexicon/pattern filter over `text`. Pure string/regex
    matching — deterministic, reproducible, zero token cost, no external calls.

    `context` (a `TextContext`) is optional: the pipeline computes it once and passes it in;
    a direct caller gets it auto-detected. It only drives explainable false-positive dampening
    (em-dash / transition / soft-word penalties on short or technical prose) — exact,
    citable lexicon hits are NEVER suppressed, only these density-based penalties are eased.
    """
    text = text or ""
    ctx = context if context is not None else detect_context(text)
    words = re.findall(r"[A-Za-z][A-Za-z'\-]*", text)
    word_count = len(words)

    hits: List[LexiconHit] = []
    hits += _find_word_hits(text, _OVERUSED_WORDS, "overused_vocabulary")
    hits += _find_word_hits(text, _SOFT_OVERUSED_WORDS, "soft_overused_vocabulary")
    hits += _find_word_hits(text, _GRANDEUR_NOUNS, "grandeur_noun")  # \b..\b handles multi-word too
    hits += _find_phrase_hits(text, _STOCK_PHRASES, "stock_phrase")
    hits += _find_word_hits(text, _SELF_PRAISE_ADJECTIVES, "self_praise_adjective")
    hits += _find_pattern_hits(text)
    td = _transition_density(text, word_count)
    if td:
        hits.append(td)
    bold = _bold_run_hit(text)
    if bold:
        hits.append(bold)

    em_dash_count = text.count("—") + len(re.findall(r"(?<!-)--(?!-)", text))
    em_dash_per_100 = (em_dash_count / word_count * 100) if word_count else 0.0

    # ---- scoring, with explainable dampening -------------------------------------------
    dampening_notes: List[str] = []
    soft_factor = 1.0        # soft-overused words: eased in technical prose (legit there)
    density_factor = 1.0     # em-dash & transition density: eased when noisy/technical
    if ctx.is_technical:
        soft_factor = 0.4
        density_factor = 0.5
        dampening_notes.append("Technical context: 'soft' overused-word and em-dash/transition "
                               "density penalties reduced (these are legitimate in technical prose).")
    if ctx.is_very_short:
        density_factor = min(density_factor, 0.4)
        dampening_notes.append("Very short sample: em-dash/transition density penalty reduced (noisy).")
    elif ctx.is_short:
        density_factor = min(density_factor, 0.7)
        dampening_notes.append("Short sample: em-dash/transition density penalty reduced (noisy).")

    raw = 0.0
    for h in hits:
        w = _WEIGHTS.get(h.category, 8)
        contribution = min(w * h.count, w * 3)  # cap runaway repeats per marker
        if h.category == "soft_overused_vocabulary":
            contribution *= soft_factor
        if h.category == "transition_padding":
            contribution *= density_factor
        raw += contribution
    raw += min(em_dash_per_100 * 8, 24) * density_factor  # em-dash density, dampened if noisy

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
        bold_run_count=len(re.findall(r"\*\*[^*\n]{1,60}\*\*", text)), dampening_notes=dampening_notes,
    )
