"""Reusable, parameterized Manim CE 0.22 component library for Arabic RTL explainers.

PEP 562 lazy package initializer: importing `components` or lightweight leaf
submodules (`components.tokens`, `components.icons`, `components.cues`) NEVER
eagerly imports `manim` or `numpy`.
"""
from __future__ import annotations

import importlib

_EXPORT_MAP: dict[str, tuple[str, str]] = {
    # tokens
    "C": ("components.tokens", "C"),
    "AR_FONT": ("components.tokens", "AR_FONT"),
    "SIZE": ("components.tokens", "SIZE"),
    "TYPOGRAPHY_TIERS": ("components.tokens", "TYPOGRAPHY_TIERS"),
    "MOBILE_CAPTION_FLOOR_Y": ("components.tokens", "MOBILE_CAPTION_FLOOR_Y"),
    "SP": ("components.tokens", "SP"),
    "EASE": ("components.tokens", "EASE"),
    "SAFE_CONTENT_WIDTH": ("components.tokens", "SAFE_CONTENT_WIDTH"),
    "SIDE_MARGIN": ("components.tokens", "SIDE_MARGIN"),
    "WCAG_30_STANDARDS": ("components.tokens", "WCAG_30_STANDARDS"),
    "WCAG_30_COGNITIVE_BUDGET": ("components.tokens", "WCAG_30_COGNITIVE_BUDGET"),
    "validate_wcag30_hierarchy": ("components.tokens", "validate_wcag30_hierarchy"),
    "validate_all_apca_pairs": ("components.tokens", "validate_all_apca_pairs"),
    "hex_to_rgb": ("components.tokens", "hex_to_rgb"),
    "rgb_luminance": ("components.tokens", "rgb_luminance"),
    "contrast_ratio": ("components.tokens", "contrast_ratio"),
    "contrast_ratio_rgb": ("components.tokens", "contrast_ratio_rgb"),
    # arabic
    "ar": ("components.arabic", "ar"),
    "ar_text": ("components.arabic", "ar_text"),
    "ar_lines": ("components.arabic", "ar_lines"),
    "ar_paragraph": ("components.arabic", "ar_paragraph"),
    "ar_title": ("components.arabic", "ar_title"),
    "ar_bullets": ("components.arabic", "ar_bullets"),
    "ar_numbered_list": ("components.arabic", "ar_numbered_list"),
    "ar_stat": ("components.arabic", "ar_stat"),
    # badges
    "big": ("components.badges", "big"),
    "headline": ("components.badges", "headline"),
    "label_plate": ("components.badges", "label_plate"),
    "status_chip": ("components.badges", "status_chip"),
    "icon_label_block": ("components.badges", "icon_label_block"),
    "icon_label_list": ("components.badges", "icon_label_list"),
    "kpi_badge": ("components.badges", "kpi_badge"),
    "build_inline_metric_unit": ("components.badges", "build_inline_metric_unit"),
    "divider": ("components.badges", "divider"),
    # cards
    "info_card": ("components.cards", "info_card"),
    "glass_card": ("components.cards", "glass_card"),
    "stat_card": ("components.cards", "stat_card"),
    "comparison_columns": ("components.cards", "comparison_columns"),
    "equalize_card_heights": ("components.cards", "equalize_card_heights"),
    # charts
    "progress_bar_rtl": ("components.charts", "progress_bar_rtl"),
    "timeline_nodes_rtl": ("components.charts", "timeline_nodes_rtl"),
    "bar_chart_rtl": ("components.charts", "bar_chart_rtl"),
    "gauge_rtl": ("components.charts", "gauge_rtl"),
    "speedometer_gauge": ("components.charts", "speedometer_gauge"),
    "animate_speedometer_gauge": ("components.charts", "animate_speedometer_gauge"),
    "kpi_row_rtl": ("components.charts", "kpi_row_rtl"),
    # icons
    "paired_icon_height": ("components.icons", "paired_icon_height"),
    "load_icon": ("components.icons", "load_icon"),
    # layout
    "SAFE_X": ("components.layout", "SAFE_X"),
    "SAFE_Y": ("components.layout", "SAFE_Y"),
    "rtl_row": ("components.layout", "rtl_row"),
    "rtl_stack": ("components.layout", "rtl_stack"),
    "place_rtl": ("components.layout", "place_rtl"),
    "RTLGrid": ("components.layout", "RTLGrid"),
    "rtl_grid": ("components.layout", "rtl_grid"),
    "clamp_safe": ("components.layout", "clamp_safe"),
    "mark_lint_ignore": ("components.layout", "mark_lint_ignore"),
    "v_divider": ("components.layout", "v_divider"),
    "h_divider": ("components.layout", "h_divider"),
    "accent_rule": ("components.layout", "accent_rule"),
    "editorial_line": ("components.layout", "editorial_line"),
    "bottom_strip": ("components.layout", "bottom_strip"),
    # plates
    "ChapterPlateEngine": ("components.plates", "ChapterPlateEngine"),
    "atomic_save_image": ("components.plates", "atomic_save_image"),
    "register_asset_resolver": ("components.plates", "register_asset_resolver"),
    # cues & sync
    "align_chapters_word_cues": ("components.cues", "align_chapters_word_cues"),
    "FrameLinter": ("components.sync", "FrameLinter"),
    "ShotScene": ("components.sync", "ShotScene"),
    "SyncedChapterScene": ("components.sync", "SyncedChapterScene"),
    "WordCuedScene": ("components.sync", "WordCuedScene"),
    # three_d
    "radial_gauge_3d": ("components.three_d", "radial_gauge_3d"),
    "frame_3d_safe": ("components.three_d", "frame_3d_safe"),
}

_SUBMODULES = frozenset({
    "arabic",
    "badges",
    "cards",
    "charts",
    "cues",
    "icons",
    "layout",
    "plates",
    "realmedia",
    "shot_helpers",
    "sync",
    "three_d",
    "tokens",
})

__all__ = sorted(_EXPORT_MAP)


def __getattr__(name: str):
    if name in _EXPORT_MAP:
        mod_name, attr_name = _EXPORT_MAP[name]
        mod = importlib.import_module(mod_name)
        val = getattr(mod, attr_name)
        globals()[name] = val
        return val
    if name in _SUBMODULES:
        mod = importlib.import_module(f"components.{name}")
        globals()[name] = mod
        return mod
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__) | set(_SUBMODULES))
