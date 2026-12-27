"""Design tokens: colour, type, spacing, motion, safe areas.

Edit `components/tokens.py` (canonical leaf) to re-brand:
    from pipeline.theme import C, SIZE, SP, DUR, EASE, safe_bounds
Contrast WCAG 2.2 AA (4.5:1 text, 3:1 large); data palette Okabe-Ito;
motion IBM Carbon tokens; safe areas SMPTE 80 % / title-safe 80 % / action-safe 93 %.

This module is intentionally headless-safe and can be imported without Manim installed.
"""
from __future__ import annotations

from components.tokens import (
    ACTION_SAFE,
    ALL_WCAG_PAIRS,
    AR_FONT,
    C,
    DANGER_PAIRS,
    DARK_INDIGO,
    DATA_BACKGROUNDS,
    DUR,
    EASE,
    FONT,
    HEADLINE_MAX_WIDTH,
    INDIGO,
    INDIGO_AND_SURFACE_PAIRS,
    MIN_FONT_SIZE,
    SIZE,
    SIZE_VERTICAL,
    SMPTE_SAFE_RATIO,
    SP,
    TITLE_SAFE,
    UI_PAIRS,
    WCAG_AA_LARGE,
    WCAG_AA_NORMAL,
    WCAG_PALETTE_PAIRS,
    _DEFAULT_FRAME_HEIGHT,
    _DEFAULT_FRAME_WIDTH,
    _get_frame_dimensions,
    _lin,
    alpha_composite_hex,
    best_text_color,
    contrast_ratio,
    contrast_ratio_rgb,
    cubic_bezier,
    ensure_contrast,
    hex_to_rgb,
    luminance,
    rgb_luminance,
    rgb_to_hex,
    safe_bounds,
    size,
    validate_all_wcag_pairs,
    validate_palette,
    wcag_ok,
)

__all__ = [
    "ACTION_SAFE",
    "ALL_WCAG_PAIRS",
    "AR_FONT",
    "C",
    "DANGER_PAIRS",
    "DARK_INDIGO",
    "DATA_BACKGROUNDS",
    "DUR",
    "EASE",
    "FONT",
    "HEADLINE_MAX_WIDTH",
    "INDIGO",
    "INDIGO_AND_SURFACE_PAIRS",
    "MIN_FONT_SIZE",
    "SIZE",
    "SIZE_VERTICAL",
    "SMPTE_SAFE_RATIO",
    "SP",
    "TITLE_SAFE",
    "UI_PAIRS",
    "WCAG_AA_LARGE",
    "WCAG_AA_NORMAL",
    "WCAG_PALETTE_PAIRS",
    "_DEFAULT_FRAME_HEIGHT",
    "_DEFAULT_FRAME_WIDTH",
    "_get_frame_dimensions",
    "_lin",
    "alpha_composite_hex",
    "best_text_color",
    "contrast_ratio",
    "contrast_ratio_rgb",
    "cubic_bezier",
    "ensure_contrast",
    "hex_to_rgb",
    "luminance",
    "rgb_luminance",
    "rgb_to_hex",
    "safe_bounds",
    "size",
    "validate_all_wcag_pairs",
    "validate_palette",
    "wcag_ok",
]


if __name__ == "__main__":
    for f, b, ratio, large in validate_palette():
        tag = "AA-large" if large else "AA-normal"
        print(f"{f:10s} on {b:8s} {ratio:5.2f}:1  [{tag}]")
