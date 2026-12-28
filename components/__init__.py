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
    "FONT": ("components.tokens", "FONT"),
    "AR_FONT": ("components.tokens", "AR_FONT"),
    "SIZE": ("components.tokens", "SIZE"),
    "TYPOGRAPHY_TIERS": ("components.tokens", "TYPOGRAPHY_TIERS"),
    "MOBILE_CAPTION_FLOOR_Y": ("components.tokens", "MOBILE_CAPTION_FLOOR_Y"),
    "SMPTE_SAFE_MAX_X": ("components.tokens", "SMPTE_SAFE_MAX_X"),
    "SMPTE_SAFE_MAX_Y": ("components.tokens", "SMPTE_SAFE_MAX_Y"),
    "SP": ("components.tokens", "SP"),
    # arabic
    "ar": ("components.arabic", "ar"),
    "ar_text": ("components.arabic", "ar_text"),
    "ar_lines": ("components.arabic", "ar_lines"),
    "ar_paragraph": ("components.arabic", "ar_paragraph"),
    "ar_role": ("components.arabic", "ar_role"),
    "ar_title": ("components.arabic", "ar_title"),
    "ar_bullets": ("components.arabic", "ar_bullets"),
    "ar_numbered_list": ("components.arabic", "ar_numbered_list"),
    "ar_stat": ("components.arabic", "ar_stat"),
    "split_arabic_lines": ("components.arabic", "split_arabic_lines"),
    "DUR": ("components.tokens", "DUR"),
    "EASE": ("components.tokens", "EASE"),
    "safe_bounds": ("components.tokens", "safe_bounds"),
    "hex_to_rgb": ("components.tokens", "hex_to_rgb"),
    "rgb_to_hex": ("components.tokens", "rgb_to_hex"),
    "rgb_luminance": ("components.tokens", "rgb_luminance"),
    "contrast_ratio": ("components.tokens", "contrast_ratio"),
    "contrast_ratio_rgb": ("components.tokens", "contrast_ratio_rgb"),
    "alpha_composite_hex": ("components.tokens", "alpha_composite_hex"),
    "ensure_contrast": ("components.tokens", "ensure_contrast"),
    "best_text_color": ("components.tokens", "best_text_color"),
    # badges
    "big": ("components.badges", "big"),
    "bignum": ("components.badges", "bignum"),
    "pct_num": ("components.badges", "pct_num"),
    "headline": ("components.badges", "headline"),
    "label_plate": ("components.badges", "label_plate"),
    "pill": ("components.badges", "pill"),
    "status_chip": ("components.badges", "status_chip"),
    "institutional_seal": ("components.badges", "institutional_seal"),
    "bottom_note": ("components.badges", "bottom_note"),
    "icon_label_block": ("components.badges", "icon_label_block"),
    "icon_label_list": ("components.badges", "icon_label_list"),
    "kpi_badge": ("components.badges", "kpi_badge"),
    "icon": ("components.badges", "icon"),
    "deep_icon": ("components.badges", "deep_icon"),
    "icon_badge": ("components.badges", "icon_badge"),
    "emblem_medallion": ("components.badges", "emblem_medallion"),
    "divider": ("components.badges", "divider"),
    "pct_mark": ("components.badges", "pct_mark"),
    "qmark": ("components.badges", "qmark"),
    # cards
    "info_card": ("components.cards", "info_card"),
    "glass_card": ("components.cards", "glass_card"),
    "stat_card": ("components.cards", "stat_card"),
    "comparison_columns": ("components.cards", "comparison_columns"),
    "compare_card": ("components.cards", "compare_card"),
    "card_row": ("components.cards", "card_row"),
    "equalize_card_heights": ("components.cards", "equalize_card_heights"),
    "paper_sheet": ("components.cards", "paper_sheet"),
    # charts
    "rtl_timeline_3d": ("components.charts", "rtl_timeline_3d"),
    "progress_bar_rtl": ("components.charts", "progress_bar_rtl"),
    "timeline_nodes_rtl": ("components.charts", "timeline_nodes_rtl"),
    "bar_chart_rtl": ("components.charts", "bar_chart_rtl"),
    "gauge_rtl": ("components.charts", "gauge_rtl"),
    "kpi_row_rtl": ("components.charts", "kpi_row_rtl"),
    # icons
    "SUPPORTED_PACKS": ("components.icons", "SUPPORTED_PACKS"),
    "PAIRED_ICON_SCALE": ("components.icons", "PAIRED_ICON_SCALE"),
    "paired_icon_height": ("components.icons", "paired_icon_height"),
    "load_icon": ("components.icons", "load_icon"),
    "simple_icon": ("components.icons", "simple_icon"),
    "load_icon_svg_text": ("components.icons", "load_icon_svg_text"),
    "resolve_icon_path": ("components.icons", "resolve_icon_path"),
    # layout
    "SAFE_X": ("components.layout", "SAFE_X"),
    "SAFE_Y": ("components.layout", "SAFE_Y"),
    "HEADLINE_MAX_WIDTH": ("components.layout", "HEADLINE_MAX_WIDTH"),
    "MIN_FONT_SIZE": ("components.layout", "MIN_FONT_SIZE"),
    "SMPTE_SAFE_RATIO": ("components.layout", "SMPTE_SAFE_RATIO"),
    "header": ("components.layout", "header"),
    "ensure_logo": ("components.layout", "ensure_logo"),
    "crossfade_plate": ("components.layout", "crossfade_plate"),
    "transition_plate": ("components.layout", "transition_plate"),
    "store_shot": ("components.layout", "store_shot"),
    "reveal_text": ("components.layout", "reveal_text"),
    "rtl_row": ("components.layout", "rtl_row"),
    "rtl_stack": ("components.layout", "rtl_stack"),
    "place_rtl": ("components.layout", "place_rtl"),
    "RTLGrid": ("components.layout", "RTLGrid"),
    "rtl_grid": ("components.layout", "rtl_grid"),
    "clamp_safe": ("components.layout", "clamp_safe"),
    "uniform_fit": ("components.layout", "uniform_fit"),
    # plates
    "ChapterPlateEngine": ("components.plates", "ChapterPlateEngine"),
    "atomic_save_image": ("components.plates", "atomic_save_image"),
    "make_radial_glow_image": ("components.plates", "make_radial_glow_image"),
    "assemble_rgba": ("components.plates", "assemble_rgba"),
    "build_plate_mob": ("components.plates", "build_plate_mob"),
    "cover_crop": ("components.plates", "cover_crop"),
    "finish_plate_image": ("components.plates", "finish_plate_image"),
    "grade_image": ("components.plates", "grade_image"),
    "make_photo_card": ("components.plates", "make_photo_card"),
    "open_asset_rgb": ("components.plates", "open_asset_rgb"),
    "register_asset_resolver": ("components.plates", "register_asset_resolver"),
    "rounded_mask": ("components.plates", "rounded_mask"),
    "scrim_image": ("components.plates", "scrim_image"),
    "shadow_layer": ("components.plates", "shadow_layer"),
    "vignette_image": ("components.plates", "vignette_image"),
    # cues & sync
    "ALIGNMENT_ENV_VAR": ("components.cues", "ALIGNMENT_ENV_VAR"),
    "DEFAULT_CHAPTER_XFADE_SEC": ("components.cues", "DEFAULT_CHAPTER_XFADE_SEC"),
    "align_word_cues_to_words": ("components.cues", "align_word_cues_to_words"),
    "align_chapters_word_cues": ("components.cues", "align_chapters_word_cues"),
    "compensate_crossfade_duration": ("components.cues", "compensate_crossfade_duration"),
    "load_cue_times": ("components.sync", "load_cue_times"),
    "CAMERA_FOCUS_BOUNDS": ("components.sync", "CAMERA_FOCUS_BOUNDS"),
    "FrameLinter": ("components.sync", "FrameLinter"),
    "LayoutLintError": ("components.sync", "LayoutLintError"),
    "ShotScene": ("components.sync", "ShotScene"),
    "SyncedChapterScene": ("components.sync", "SyncedChapterScene"),
    "WordCuedScene": ("components.sync", "WordCuedScene"),
    "clamp_camera_focus": ("components.sync", "clamp_camera_focus"),
    # three_d
    "radial_gauge_3d": ("components.three_d", "radial_gauge_3d"),
    "arc_gauge_3d": ("components.three_d", "arc_gauge_3d"),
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
