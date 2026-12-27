"""Reusable parameterized visual component library for the Arabic Manim pipeline.

Submodules:
- components.badges: icons, Arabic display typography, BiDi-immune pct_num, badges, pills, plaques
- components.cards:  parameterized info_card, stat_card, compare_card, paper_sheet
- components.charts: RTL counters, horizontal bars, columns, clockwise rings, waffles
- components.layout: persistent brand logo, crossfade transitions, RTL rows, safe clamping
- components.plates: unified PIL cover-crop, indigo grading, vignette, scrims, photo cards
"""
from components.badges import (BRAND_MAP, BRANDS, CLAY, CORAL, CREAM, FA,
                               FA_MAP, GOLD, GREEN, ICONS, REPO_ROOT,
                               SECONDARY, SKY, TEAL, VIOLET, _flatten, arabic_question,
                               badge_clear, best_text_color, big, bignum,
                               bottom_note, deep_icon, divider,
                               emblem_medallion, ensure_contrast, headline,
                               hero_plaque, icon, icon_divider,
                               institutional_seal, label_plate, num, pct_mark,
                               pct_num, pill, qmark, secondary_lines,
                               status_chip)
from components.cards import (compare_card, decree_card, info_card,
                              paper_sheet, stat_card)
from components.charts import (RTLDecimalCounter, prime_counters, rtl_bar,
                               rtl_bar_row, rtl_column, rtl_column_sweep,
                               rtl_counter, rtl_hbar_sweep, rtl_ring,
                               rtl_ring_sweep, rtl_waffle, rtl_waffle_grid)
from components.layout import (LOGO, LOGO_CACHE_DIR, LOGO_SVG, SAFE_X, SAFE_Y,
                               WordCuedScene, _rasterize_logo_png, clamp_safe,
                               clear_of, converge_arrow, crossfade_plate,
                               ensure_logo, fit, header, load_cue_times,
                               reveal_text, rtl_row, safe_clamp, store_shot,
                               transition_plate, uniform_fit)
from components.plates import (DEFAULT_H, DEFAULT_W, INDIGO_RGB, SHADOW_HEX,
                               assemble_rgba, build_plate_mob, cache_key,
                               cover_crop, finish_plate_image, grade_image,
                               make_photo_card, open_asset_rgb, rounded_mask,
                               scrim_image, shadow_layer, vignette_image)

__all__ = [
    # Badges & typography
    "REPO_ROOT", "ICONS", "FA", "BRANDS",
    "CREAM", "GOLD", "TEAL", "CORAL", "VIOLET", "GREEN", "SKY", "CLAY",
    "SECONDARY", "BRAND_MAP", "FA_MAP",
    "ensure_contrast", "best_text_color",
    "icon", "deep_icon", "_flatten", "num", "big", "bignum", "pct_mark", "pct_num",
    "headline", "label_plate", "pill", "status_chip", "institutional_seal",
    "hero_plaque", "bottom_note", "secondary_lines", "arabic_question", "qmark",
    "badge_clear", "divider", "emblem_medallion", "icon_divider",
    # Cards
    "info_card", "stat_card", "compare_card", "paper_sheet", "decree_card",
    # Charts
    "RTLDecimalCounter", "rtl_counter", "prime_counters",
    "rtl_bar", "rtl_bar_row", "rtl_column", "rtl_ring", "rtl_waffle",
    "rtl_hbar_sweep", "rtl_ring_sweep", "rtl_waffle_grid", "rtl_column_sweep",
    # Layout & brand
    "LOGO_SVG", "LOGO_CACHE_DIR", "LOGO", "SAFE_X", "SAFE_Y",
    "_rasterize_logo_png", "header", "ensure_logo", "crossfade_plate",
    "transition_plate", "store_shot", "reveal_text", "rtl_row", "fit",
    "safe_clamp", "clamp_safe", "uniform_fit", "clear_of", "converge_arrow",
    "load_cue_times", "WordCuedScene",
    # Plates
    "INDIGO_RGB", "SHADOW_HEX", "DEFAULT_W", "DEFAULT_H",
    "open_asset_rgb", "cache_key", "cover_crop", "grade_image",
    "vignette_image", "scrim_image", "finish_plate_image",
    "build_plate_mob", "make_photo_card",
    "rounded_mask", "shadow_layer", "assemble_rgba",
]
