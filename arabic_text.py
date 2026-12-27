"""Arabic helpers for Manim Community >= 0.21:  from arabic_text import ar, write_rtl

Canonical implementation lives in `components.arabic` so `components/` maintains
a strict acyclic dependency graph with zero upward imports. This root module
re-exports the full public API for backward compatibility.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from components.arabic import (
    AR_FONT,
    DEFAULT_FONT_MATCH_TIMEOUT,
    FONT,
    _KUFI_WEIGHT_FILES,
    _lines,
    _nest_ba_dot,
    _nest_kaf_hamza,
    _nest_marks,
    _normalize_word_timestamps,
    _partition_glyphs_into_words,
    ar,
    load_kufi_pil_font,
    pop_in,
    resolve_kufi_font_path,
    shift_glyph_subpath,
    write_rtl,
)


def verify_kufi_font_installed(weight: str = "Bold") -> bool:
    """Verify via fontconfig (`fc-match` with explicit timeout) that Noto Kufi Arabic is installed."""
    if not shutil.which("fc-match"):
        try:
            return Path(resolve_kufi_font_path(weight=weight)).is_file()
        except FileNotFoundError:
            return False
    query = f"{AR_FONT}:style={weight}" if weight else AR_FONT
    res = subprocess.run(
        ["fc-match", "-f", "%{file}\n%{family}", query],
        capture_output=True,
        text=True,
        check=False,
        timeout=DEFAULT_FONT_MATCH_TIMEOUT,
    )
    lines = [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]
    return len(lines) >= 2 and AR_FONT.lower() in lines[1].lower() and Path(lines[0]).is_file()


def __getattr__(name: str):
    if name in ("WriteRTL", "PopIn"):
        import components.arabic as _ar

        return getattr(_ar, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "AR_FONT",
    "DEFAULT_FONT_MATCH_TIMEOUT",
    "FONT",
    "PopIn",
    "WriteRTL",
    "_KUFI_WEIGHT_FILES",
    "_lines",
    "_nest_ba_dot",
    "_nest_kaf_hamza",
    "_nest_marks",
    "_normalize_word_timestamps",
    "_partition_glyphs_into_words",
    "ar",
    "load_kufi_pil_font",
    "pop_in",
    "resolve_kufi_font_path",
    "shift_glyph_subpath",
    "verify_kufi_font_installed",
    "write_rtl",
]
