# Source list: Wikipedia's "Signs of AI writing"

Stage 1 of YanaAIDetection is a deterministic lexicon/pattern filter drawn from the English
Wikipedia essay **"Wikipedia:Signs of AI writing"** (`en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing`),
a community-maintained catalogue of the vocabulary and structural tics that recur in
unedited large-language-model prose (originally compiled from GPT-4-era output, 2023 to
mid-2024, and updated as models change). It is an essay, not policy — a documented pattern
list, not a proof of authorship — and this tool treats it exactly that way: matches are
FLAGS to review, never a verdict on their own.

This file records the concrete words/phrases/patterns this project draws from that essay,
organised by the same categories, so the source is auditable and re-updatable as the essay
changes. `ai_detector/stage1_lexicon.py` implements the checks below as regex/string
matching — no statistics, no model call, just exact pattern detection.

## Category 1 — Overused vocabulary ("editorial adjectives" / "puffery" words)

Single words that a genuine subject-matter expert would rarely reach for twice in one
document, but that LLMs default to as "safe," impressive-sounding choices:

`delve`, `intricate` / `intricacies`, `pivotal`, `underscore` / `underscores` (used as a
verb), `crucial`, `boast` / `boasts`, `foster`, `enhance`, `elevate`, `unlock`, `garner`,
`bolstered`, `meticulous` / `meticulously`, `nuanced`, `comprehensive`, `robust` (when used
as content-free filler rather than a real measured property), `seamless` / `seamlessly`,
`vibrant`, `valuable`, `enduring`, `interplay`, `emphasizing`, `notable` / `notably`, `key`
(as a vague qualifier — "a key factor" — rather than a specific one).

## Category 2 — Grandeur nouns (borrowed weight for a flat subject)

Metaphor nouns reached for to make an ordinary subject sound more significant than the
surrounding evidence supports: `tapestry` (esp. "rich tapestry"), `landscape`, `realm`,
`mosaic`, `ecosystem`, `symphony`, `labyrinth`, `beacon`, `cornerstone`, `bedrock`,
`testament` (esp. "a testament to"), `cacophony`, `kaleidoscope`, `odyssey`.

## Category 3 — Stock phrases / clichéd transitions

`it is important to note (that)`, `in today's fast-paced world` / `in today's ever-evolving`,
`stands as a testament to`, `serves as a`, `plays a vital/pivotal role in`, `navigate the
complexities of`, `cutting-edge`, `at the end of the day`, `moreover`, `furthermore`, `in
summary`, `in conclusion`, `overall` (as a paragraph-opening throat-clear rather than a real
summary), fulsome self-praise adjectives applied to one's own work (`fascinating`,
`captivating`, `remarkable`, `majestic`, `game-changing`).

## Category 4 — Rhetorical/structural patterns (not single words — shapes of sentences)

- **The rule-of-three reflex** — a three-item list assembled because three items "sounds
  complete" rather than because exactly three genuine things exist to list.
- **"Not only X, but also Y"** and its cousin **"it's not just X, it's Y"** — a
  contrast-reframe used to manufacture the appearance of depth or nuance where the two
  halves don't actually contrast.
- **Editorializing gerund tack-ons** — a clause ending in `-ing` that inflates a plain fact's
  significance rather than adding new information: `highlighting...`, `underscoring...`,
  `showcasing...`, `illustrating...`, `demonstrating...` used as a sentence-final flourish.
- **False-range claims** — `"ranging from X to Y"` when only two discrete things are being
  described, not a genuine spectrum.
- **Transition padding** — `moreover` / `furthermore` used to restate the previous sentence
  rather than to add a genuinely new point.
- **Excessive hedging softeners stacked together** — `"it could be argued that..., in some
  ways, to a certain extent"` piled up in one sentence rather than one clean claim.

## Category 5 — Formatting tells (structure, not vocabulary)

The essay also documents non-lexical tells common in unedited LLM output: heavy unwarranted
use of **bold text** for emphasis inside prose (not just headers/terms-of-art), a
**bullet-list shape imposed on prose that reads better as sentences**, and a **rigid
three-part essay structure** (intro paragraph restating the question, three body points,
"in conclusion" close) applied even to short, informal answers where no human would
naturally impose that scaffold.

## Category 6 — Punctuation

**Em dash overuse** — LLMs lean on the em dash (—) far more than typical human prose uses
it, often as a substitute for a comma, colon, or new sentence, sometimes multiple per
sentence. A high em-dash-per-sentence rate is one of the most cited tells (and needs no
semantic understanding to check — pure counting).

## Provenance and update policy

This list mirrors and extends the banned-word set originally curated for this repo's
`Source Files/command_reference.md` **R7a** rule (added when the AI-writing-signs checklist
was first built into the CV/cover-letter pipeline). YanaAIDetection generalises that
CV-specific version into a domain-neutral list usable on any prose. Wikipedia's essay is
community-edited and evolves as model behaviour shifts (the essay itself notes "delve" was
heavily overused in 2023 to early 2024 but declined sharply through 2025 as models were
retrained away from it) — re-check the source page periodically and update
`ai_detector/stage1_lexicon.py`'s lists to match; do not treat this file as permanently fixed.

### Refresh workflow (offline, human-curated)

`references/refresh_lexicon.py` is an optional maintenance helper for this re-check. It is
**offline-only and does nothing at import** — the detector never imports it, and it makes no
network calls. The update loop is:

1. Save the current essay body from `en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing`
   (browser "Save as", or copy-paste the article text) into a local file — either one of the
   default paths the script lists (e.g. `references/wikipedia_signs_of_ai_writing_essay.txt`)
   or any path you pass with `--essay`. That local copy is **not committed**; it is your
   working input.
2. Run `python3 references/refresh_lexicon.py` (add `--json` for machine-readable output). It
   extracts backtick-/quote-/wiki-markup-quoted candidate single words and phrases from your
   local copy and prints them, split into single-word vs phrase buckets.
3. **Curate by hand.** The script only *suggests*; a human decides which candidates belong in
   which category (`_OVERUSED_WORDS`, `_SOFT_OVERUSED_WORDS`, `_GRANDEUR_NOUNS`,
   `_STOCK_PHRASES`, `_SELF_PRAISE_ADJECTIVES`) and which are too common to include (e.g.
   `key`, `robust`, `valuable` go to the low-weight `_SOFT_OVERUSED_WORDS` bucket, which is
   further dampened in technical context, precisely because they occur in honest prose).
4. Update `ai_detector/stage1_lexicon.py`'s lists and this file's category sections together,
   so the source doc and the code stay in step.

If no local essay copy is present, the script prints how to provide one and exits cleanly
(0) — it is a no-op, never a failure, so it is safe to keep in the repo permanently.

## Update policy

- **Cadence:** re-check the essay roughly quarterly, or whenever a new model generation
  visibly shifts the tells (a word the essay demotes should be demoted here too).
- **Curation stays human:** never auto-write the detector from the essay; run the helper,
  read the diff, decide category and weight per term.
- **Precision over recall for common words:** a term that also appears frequently in ordinary
  or technical writing belongs in `_SOFT_OVERUSED_WORDS` (low weight, technical-dampened), or
  not at all — one false flag on a real expert's prose costs more than one missed tell.
