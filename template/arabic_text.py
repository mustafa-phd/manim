"""Thin delegation wrapper for Arabic RTL typography, BiDi isolation, and WCAG helpers.

Delegates canonical Arabic typography, subpath fixing, font resolution, and WCAG 2.2 AA
contrast helpers to ``components.arabic`` and ``components.tokens`` without mutating
``sys.path``.
"""
from __future__ import annotations

import re
import unicodedata

from components.arabic import (
    DEFAULT_FONT_MATCH_TIMEOUT,
    _lines,  # noqa: F401
    _nest_kaf_hamza,  # noqa: F401
    _nest_marks,  # noqa: F401
    _normalize_word_timestamps,  # noqa: F401
    _partition_glyphs_into_words,  # noqa: F401
    _subpath_boxes,  # noqa: F401
    ar as _canonical_ar,
    load_kufi_pil_font,
    pop_in,
    write_rtl as _rtl_reveal_impl,
)
from components.tokens import (
    AR_FONT,
    _lin,  # noqa: F401
    best_text_color,
    contrast_ratio,
    ensure_contrast,
    luminance,
    wcag_ok,
)
from template.brand.theme import resolve_kufi_font_path

RLM = "\u200F"
LRI = "\u2066"
PDI = "\u2069"

_LATIN = re.compile(r"[A-Za-z0-9]")
_LTR_RUN = re.compile(r"[A-Za-z0-9]+(?:[A-Za-z0-9._:/%+-]*[A-Za-z0-9%])?")
_DIACRITICS = re.compile("[ً-ْٰۖ-ۜ۟-۪ۤۧۨ-ۭ]")
_BIDI_CONTROLS = re.compile(r"[\u200E\u200F\u202A-\u202E\u2066-\u2069]")
_HAMZA_GAP_EM, _DOT_GAP_EM, _DOT_ANOMALY_EM = 0.025, 0.045, 0.09
_KAF_HAMZA_DX_EM, _KAF_HAMZA_DY_EM = 0.030, -0.090


def isolate_bidi(text: str) -> str:
    """Wrap embedded Latin/digit runs in Unicode LRI..PDI isolates and anchor RTL direction with RLM."""
    clean = _BIDI_CONTROLS.sub("", text)
    if not clean:
        return clean
    isolated = _LTR_RUN.sub(lambda m: f"{LRI}{m.group(0)}{PDI}", clean)
    return f"{RLM}{isolated}" if _LATIN.search(clean) else isolated


def shape_arabic(text: str) -> str:
    """Return visually shaped & bidi-reordered Arabic text when arabic_reshaper & python-bidi are installed."""
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display

        return get_display(arabic_reshaper.reshape(text))
    except ImportError:
        return isolate_bidi(text)


def prepare_arabic_text(text: str, allow_latin: bool = False, keep_diacritics: bool = False) -> str:
    """Normalize Arabic text (NFC, Arabic punctuation, optional diacritic stripping, BiDi isolation)."""
    normalized = unicodedata.normalize("NFC", text)
    normalized = normalized.replace("...", "…").replace("?", "؟").replace("%", "٪")
    if not allow_latin and _LATIN.search(normalized):
        raise ValueError(
            f"Latin letters/digits in Arabic text {text!r}: use a separate mobject or allow_latin=True"
        )
    shown = normalized if keep_diacritics else _DIACRITICS.sub("", normalized)
    if allow_latin and _LATIN.search(shown):
        shown = isolate_bidi(shown)
    return shown


def ar(
    text: str,
    size: int = 38,
    color: str = "#FFFFFF",
    *,
    allow_latin: bool = False,
    keep_diacritics: bool = False,
    bg_color: str | None = None,
    **kw,
):
    """Build a bold Noto Kufi Arabic label delegating to ``components.arabic.ar``."""
    shown = prepare_arabic_text(text, allow_latin=allow_latin, keep_diacritics=keep_diacritics)
    resolved_color = ensure_contrast(color, bg_color) if bg_color is not None else color
    return _canonical_ar(
        shown,
        size=size,
        color=resolved_color,
        allow_latin=allow_latin,
        keep_diacritics=keep_diacritics,
        **kw,
    )


def reveal_rtl(mobject, run_time: float = 1.0, **kw):
    """Delegate RTL-safe full-opacity reveal to canonical Arabic RTL animation."""
    return _rtl_reveal_impl(mobject, run_time=run_time, **kw)


class _StubAnimation:
    def __init__(self, mobject, **kw):
        self.mobject = mobject


def __getattr__(name: str):
    if name in ("RevealRTL", "PopIn"):
        try:
            import components.arabic as _ca

            if name == "RevealRTL":
                return _ca.WriteRTL
            return _ca.PopIn
        except ImportError:
            return _StubAnimation
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "AR_FONT",
    "DEFAULT_FONT_MATCH_TIMEOUT",
    "LRI",
    "PDI",
    "RLM",
    "ar",
    "best_text_color",
    "contrast_ratio",
    "ensure_contrast",
    "isolate_bidi",
    "load_kufi_pil_font",
    "luminance",
    "pop_in",
    "prepare_arabic_text",
    "resolve_kufi_font_path",
    "reveal_rtl",
    "shape_arabic",
    "wcag_ok",
]
