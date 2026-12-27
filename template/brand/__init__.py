"""Template brand package: WCAG 2.2 AA design tokens, 2D components, and true-3D builders.

Headless-safe: ``theme`` and ``three_d`` can always be imported without Manim installed;
``components`` exports are attached automatically when Manim is available.
"""
from .theme import (
    ALL_WCAG_PAIRS,
    AR_FONT,
    C,
    DARK_INDIGO,
    DATA_BACKGROUNDS,
    DEFAULT_FONT_MATCH_TIMEOUT,
    DUR,
    EASE,
    FONT,
    INDIGO,
    INDIGO_PAIRS,
    PALETTE_PAIRS,
    SAFE_X,
    SAFE_Y,
    SIZE,
    SIZE_VERTICAL,
    SP,
    UI_PAIRS,
    best_text_color,
    contrast_ratio,
    ensure_contrast,
    luminance,
    require_canonical_font,
    resolve_kufi_font_path,
    safe_bounds,
    size,
    validate_palette,
    wcag_ok,
)
from .three_d import (
    arc_gauge_3d,
    bar_chart_3d,
    building_tower_3d,
    column_chart_3d,
    frame_3d_safe,
    institutional_plaque_3d,
    orbital_network_3d,
    radial_gauge_3d,
)

__all__ = [
    # theme
    "ALL_WCAG_PAIRS",
    "AR_FONT",
    "C",
    "DARK_INDIGO",
    "DATA_BACKGROUNDS",
    "DEFAULT_FONT_MATCH_TIMEOUT",
    "DUR",
    "EASE",
    "FONT",
    "INDIGO",
    "INDIGO_PAIRS",
    "PALETTE_PAIRS",
    "SAFE_X",
    "SAFE_Y",
    "SIZE",
    "SIZE_VERTICAL",
    "SP",
    "UI_PAIRS",
    "best_text_color",
    "contrast_ratio",
    "ensure_contrast",
    "luminance",
    "require_canonical_font",
    "resolve_kufi_font_path",
    "safe_bounds",
    "size",
    "validate_palette",
    "wcag_ok",
    # 3D builders
    "arc_gauge_3d",
    "bar_chart_3d",
    "building_tower_3d",
    "column_chart_3d",
    "frame_3d_safe",
    "institutional_plaque_3d",
    "orbital_network_3d",
    "radial_gauge_3d",
]

try:  # pragma: no cover - optional when Manim is not installed
    from .components import (
        big_number,
        callout,
        caption_box,
        chip,
        logo_corner,
        lower_third,
        pct_mark,
        pct_num,
        title_card,
        wrap_balanced,
    )

    __all__ += [
        "big_number",
        "callout",
        "caption_box",
        "chip",
        "logo_corner",
        "lower_third",
        "pct_mark",
        "pct_num",
        "title_card",
        "wrap_balanced",
    ]
except ImportError:
    pass
