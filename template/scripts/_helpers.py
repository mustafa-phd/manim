"""Shared path-safety, subprocess, alignment, and brand-theme helpers for ``template/scripts/``.

Delegates canonical path-safety, subprocess, and word-loading helpers to ``pipeline.*``.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

from pipeline.align_sentences import load_words
from pipeline.episode import DEFAULT_FFMPEG_TIMEOUT as DEFAULT_SUBPROCESS_TIMEOUT
from pipeline.finalize import (
    _reject_traversal as reject_traversal,
    _safe_ffmpeg_io_path as safe_ffmpeg_io_path,
    validate_contained_path,
)
from pipeline.qc_core import run_subprocess

__all__ = [
    "DEFAULT_SUBPROCESS_TIMEOUT",
    "load_brand_theme",
    "load_words",
    "reject_traversal",
    "run_subprocess",
    "safe_ffmpeg_io_path",
    "validate_contained_path",
]


def load_brand_theme(
    template_root: str | Path | None = None,
    *,
    module_name: str = "_template_brand_theme",
) -> ModuleType:
    """Load ``template/brand/theme.py`` directly by file path without mutating ``sys.path``."""
    root = Path(template_root) if template_root is not None else Path(__file__).resolve().parent.parent
    brand_theme = root / "brand" / "theme.py"
    spec = importlib.util.spec_from_file_location(module_name, brand_theme)
    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to load template brand theme from {brand_theme}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
