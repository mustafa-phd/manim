"""Reusable parameterized visual component library for the Arabic Manim pipeline.

Submodules:
- components.badges:  icons, Arabic display typography, BiDi-immune pct_num, badges, pills, plaques
- components.cards:   parameterized info_card, stat_card, compare_card, paper_sheet
- components.charts:  RTL counters, horizontal bars, columns, clockwise rings, waffles
- components.layout:  persistent brand logo, crossfade transitions, RTL rows, safe clamping
- components.plates:  unified PIL cover-crop, indigo grading, vignette, scrims, photo cards
- components.three_d: true-3D Manim CE 0.22 charts, gauges, orbital networks, plaques & towers
"""
from components.icons import (ICONS_ROOT, SUPPORTED_PACKS, index_icons,
                              load_icon, load_icon_svg_text, resolve_icon_path)
from components.plates import (CANONICAL_ASSET_PREFIXES, DEFAULT_H, DEFAULT_W,
                               INDIGO_RGB, SHADOW_HEX, VERTICAL_H, VERTICAL_W,
                               assemble_rgba, build_plate_mob, cache_key,
                               cover_crop, finish_plate_image,
                               get_frame_dimensions, grade_image,
                               make_photo_card, open_asset_rgb,
                               plate_resolution_for_frame,
                               resolve_canonical_asset_path,
                               resolve_contained_asset_path, rounded_mask,
                               scrim_image, shadow_layer, vignette_image)

try:
    from components.badges import (BRAND_MAP, BRANDS, CLAY, CORAL, CREAM, FA,
                                   FA_MAP, GOLD, GREEN, ICONS, REPO_ROOT,
                                   SECONDARY, SKY, TEAL, VIOLET, _flatten,
                                   arabic_question, badge_clear,
                                   best_text_color, big, bignum, bottom_note,
                                   deep_icon, divider, emblem_medallion,
                                   ensure_contrast, headline, hero_plaque,
                                   icon, icon_divider, institutional_seal,
                                   label_plate, num, pct_mark, pct_num, pill,
                                   qmark, secondary_lines, status_chip)
    from components.cards import (compare_card, decree_card, info_card,
                                  paper_sheet, stat_card)
    from components.charts import (RTLDecimalCounter, prime_counters, rtl_bar,
                                   rtl_bar_row, rtl_column, rtl_column_sweep,
                                   rtl_counter, rtl_hbar_sweep, rtl_ring,
                                   rtl_ring_sweep, rtl_waffle, rtl_waffle_grid)
    from components.layout import (HEADLINE_MAX_WIDTH, LOGO, LOGO_CACHE_DIR,
                                   LOGO_SVG, MIN_FONT_SIZE, SAFE_X, SAFE_Y,
                                   SMPTE_SAFE_RATIO, WordCuedScene,
                                   _rasterize_logo_png, clamp_safe, clear_of,
                                   converge_arrow, crossfade_plate,
                                   effective_font_size, ensure_logo, fit,
                                   header, reveal_text,
                                   rtl_row, safe_clamp, store_shot,
                                   transition_plate, uniform_fit)
    from components.sync import (LayoutLintError, SyncedChapterScene,
                                 clamp_camera_focus, load_cue_times)
    from components.three_d import (arc_gauge_3d, bar_chart_3d,
                                    building_tower_3d, column_chart_3d,
                                    frame_3d_safe, institutional_plaque_3d,
                                    orbital_network_3d, radial_gauge_3d)
except ImportError:  # pragma: no cover - headless import without Manim
    pass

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
    "HEADLINE_MAX_WIDTH", "MIN_FONT_SIZE", "SMPTE_SAFE_RATIO",
    "_rasterize_logo_png", "header", "ensure_logo", "crossfade_plate",
    "transition_plate", "store_shot", "reveal_text", "rtl_row",
    "effective_font_size", "fit",
    "safe_clamp", "clamp_safe", "uniform_fit", "clear_of", "converge_arrow",
    "load_cue_times", "WordCuedScene",
    # Icons
    "ICONS_ROOT", "SUPPORTED_PACKS", "index_icons",
    "resolve_icon_path", "load_icon_svg_text", "load_icon",
    # Plates
    "INDIGO_RGB", "SHADOW_HEX", "DEFAULT_W", "DEFAULT_H", "VERTICAL_W", "VERTICAL_H",
    "get_frame_dimensions", "plate_resolution_for_frame", "resolve_contained_asset_path",
    "open_asset_rgb", "cache_key", "cover_crop", "grade_image",
    "vignette_image", "scrim_image", "finish_plate_image",
    "build_plate_mob", "make_photo_card",
    "rounded_mask", "shadow_layer", "assemble_rgba",
    # True 3D components
    "frame_3d_safe", "bar_chart_3d", "column_chart_3d",
    "radial_gauge_3d", "arc_gauge_3d", "orbital_network_3d",
    "institutional_plaque_3d", "building_tower_3d",
]
