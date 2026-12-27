"""Arabic RTL helpers for template scenes (single source of truth in ``template/arabic_text.py``).

Usage:
    from arabic_text import ar, reveal_rtl, pop_in, ensure_contrast
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

_CANONICAL = Path(__file__).resolve().parent.parent / "arabic_text.py"
_SPEC = importlib.util.spec_from_file_location("_template_arabic_text_canonical", _CANONICAL)
assert _SPEC is not None and _SPEC.loader is not None
_MOD = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_MOD)

AR_FONT = _MOD.AR_FONT
RLM = _MOD.RLM
LRI = _MOD.LRI
PDI = _MOD.PDI
ar = _MOD.ar
prepare_arabic_text = _MOD.prepare_arabic_text
isolate_bidi = _MOD.isolate_bidi
shape_arabic = _MOD.shape_arabic
luminance = _MOD.luminance
contrast_ratio = _MOD.contrast_ratio
wcag_ok = _MOD.wcag_ok
best_text_color = _MOD.best_text_color
ensure_contrast = _MOD.ensure_contrast
RevealRTL = _MOD.RevealRTL
reveal_rtl = _MOD.reveal_rtl
PopIn = _MOD.PopIn
pop_in = _MOD.pop_in

__all__ = [
    "AR_FONT",
    "RLM",
    "LRI",
    "PDI",
    "ar",
    "prepare_arabic_text",
    "isolate_bidi",
    "shape_arabic",
    "luminance",
    "contrast_ratio",
    "wcag_ok",
    "best_text_color",
    "ensure_contrast",
    "RevealRTL",
    "reveal_rtl",
    "PopIn",
    "pop_in",
]
