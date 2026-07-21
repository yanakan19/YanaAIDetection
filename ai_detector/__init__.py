"""YanaAIDetection — a 3-stage AI-writing detection pipeline.

Stage 1: Wikipedia "Signs of AI writing" lexicon/pattern filter (stage1_lexicon).
Stage 2: Soft stylistic self-check (stage2_soft).
Stage 3: Hard statistical detector (stage3_hard).

Use `run_pipeline(text)` from `pipeline` for the combined report, or call any stage's
`analyze(text)` directly for a single check.
"""
from .pipeline import PipelineReport, run_pipeline

__all__ = ["run_pipeline", "PipelineReport"]
