"""YanaAIDetection — a 3-stage AI-writing detection pipeline.

Stage 1: Wikipedia "Signs of AI writing" lexicon/pattern filter (stage1_lexicon).
Stage 2: Soft stylistic self-check (stage2_soft).
Stage 3: Hard statistical detector (stage3_hard).

Use `run_pipeline(text)` from `pipeline` for the combined report, or call any stage's
`analyze(text)` directly for a single check. `get_config()` exposes the effective stage
weights / band table loaded from `weights.json` (falling back to built-in defaults).
"""
from . import stage1_lexicon, stage2_soft, stage3_hard
from .pipeline import PipelineReport, get_config, load_config, run_pipeline
from .stage1_lexicon import TextContext, detect_context

__all__ = [
    "run_pipeline", "PipelineReport", "get_config", "load_config",
    "stage1_lexicon", "stage2_soft", "stage3_hard", "TextContext", "detect_context",
]
