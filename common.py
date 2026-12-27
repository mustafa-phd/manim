"""Shared building blocks for the institutional Arabic Manim pipeline.

Backwards-compatible facade re-exporting all reusable parameterized components
from the `components/` package (`components.badges`, `components.cards`,
`components.charts`, `components.layout`, `components.plates`).
"""
from components import (BRAND_MAP, BRANDS, CLAY, CORAL, CREAM, DEFAULT_H,
                        DEFAULT_W, FA, FA_MAP, GOLD, GREEN, ICONS, INDIGO_RGB,
                        LOGO, LOGO_CACHE_DIR, LOGO_SVG, REPO_ROOT, SAFE_X,
                        SAFE_Y, SECONDARY, SHADOW_HEX, SKY, TEAL, VIOLET,
                        RTLDecimalCounter, _flatten, _rasterize_logo_png,
                        arabic_question, badge_clear, best_text_color, big,
                        bignum, bottom_note, build_plate_mob, cache_key,
                        clamp_safe, clear_of, compare_card, converge_arrow,
                        cover_crop, crossfade_plate, deep_icon, divider,
                        ensure_contrast, ensure_logo, finish_plate_image, fit,
                        grade_image, header, headline, hero_plaque, icon,
                        info_card, label_plate, make_photo_card, num,
                        open_asset_rgb, paper_sheet, pct_mark, pct_num, pill,
                        prime_counters, qmark, reveal_text, rtl_bar,
                        rtl_bar_row, rtl_column, rtl_counter, rtl_ring,
                        rtl_row, rtl_waffle, safe_clamp, scrim_image,
                        secondary_lines, stat_card, status_chip, store_shot,
                        transition_plate, uniform_fit, vignette_image)
from theme import HEADLINE_MAX_WIDTH

__all__ = [
    "REPO_ROOT", "ICONS", "FA", "BRANDS", "LOGO_SVG", "LOGO_CACHE_DIR", "LOGO",
    "CREAM", "GOLD", "TEAL", "CORAL", "VIOLET", "GREEN", "SKY", "CLAY",
    "SAFE_X", "SAFE_Y", "HEADLINE_MAX_WIDTH", "SECONDARY", "BRAND_MAP", "FA_MAP",
    "INDIGO_RGB", "SHADOW_HEX", "DEFAULT_W", "DEFAULT_H",
    "ensure_contrast", "best_text_color",
    "icon", "deep_icon", "_flatten", "num", "big", "bignum", "pct_mark", "pct_num",
    "fit", "headline", "header", "ensure_logo", "_rasterize_logo_png",
    "crossfade_plate", "transition_plate", "store_shot", "reveal_text", "rtl_row",
    "label_plate", "badge_clear", "divider", "safe_clamp", "clamp_safe",
    "uniform_fit", "clear_of", "pill", "status_chip", "hero_plaque",
    "bottom_note", "secondary_lines", "arabic_question", "qmark", "converge_arrow",
    "info_card", "stat_card", "compare_card", "paper_sheet",
    "RTLDecimalCounter", "rtl_counter", "prime_counters",
    "rtl_bar", "rtl_bar_row", "rtl_column", "rtl_ring", "rtl_waffle",
    "open_asset_rgb", "cache_key", "cover_crop", "grade_image",
    "vignette_image", "scrim_image", "finish_plate_image",
    "build_plate_mob", "make_photo_card",
]
