"""Canonical design tokens, WCAG 2.2 AA + APCA (WCAG 3.0) colour math, and
EBU R95 / SMPTE ST 2046-1 safe-zone geometry for the entire pipeline.

Single source of truth for colour (`C`), typography (`FONT`, `AR_FONT`, `SIZE`),
spacing (`SP`), motion (`DUR`, `EASE`), and safe zones (`SAFE_ZONES`).
Re-exported by `pipeline/theme.py` and consumed directly by `components/` and
`pipeline/thumbnail_gen.py` so the dependency graph stays a strict DAG with zero
upward imports.

This module is strictly headless-safe: importing it NEVER imports `manim` or `numpy`.
"""
from __future__ import annotations

import math
import os
import tempfile
from pathlib import Path
from types import SimpleNamespace

from pipeline.common import (
    CHROMIUM_SVG_ISOLATION_ARGS as CHROMIUM_SVG_ISOLATION_ARGS,
    MAX_IMAGE_PIXELS as MAX_IMAGE_PIXELS,
    OfflineModeError as OfflineModeError,
    _atomic_write_bytes as _atomic_write_bytes,
    _atomic_write_text as _atomic_write_text,
    _precheck_png_pixel_cap as _precheck_png_pixel_cap,
    enforce_pillow_pixel_cap as enforce_pillow_pixel_cap,
    is_offline_mode as is_offline_mode,
    require_online as require_online,
    safe_open_image as safe_open_image,
)

_DEFAULT_FRAME_WIDTH = 16.0 * 8.0 / 9.0  # Manim 16:9 default (14.2222...)
_DEFAULT_FRAME_HEIGHT = 8.0

REPO_ROOT = Path(__file__).resolve().parent.parent


def _lin(c: float) -> float:
    """Exact WCAG 2.2 sRGB channel linearization (0.04045 threshold)."""
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    """Convert a 3- or 6-digit hex colour string to an `(r, g, b)` tuple in 0..255."""
    h = str(hex_color).strip().lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    if len(h) != 6:
        raise ValueError(f"Invalid hex colour: {hex_color!r}")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def rgb_to_hex(rgb: tuple[float, float, float]) -> str:
    """Convert an `(r, g, b)` triple in 0..255 to an uppercase `#RRGGBB` hex string."""
    r = max(0, min(255, int(round(rgb[0]))))
    g = max(0, min(255, int(round(rgb[1]))))
    b = max(0, min(255, int(round(rgb[2]))))
    return f"#{r:02X}{g:02X}{b:02X}"


def rgb_luminance(rgb: tuple[float, float, float]) -> float:
    """WCAG 2.2 relative luminance for an `(r, g, b)` colour in 0..255."""
    r, g, b = rgb[0], rgb[1], rgb[2]
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def luminance(hex_color: str) -> float:
    """WCAG 2.2 relative luminance for a 3- or 6-digit hex colour string."""
    return rgb_luminance(hex_to_rgb(hex_color))


def contrast_ratio_rgb(fg_rgb: tuple[float, float, float], bg_rgb: tuple[float, float, float]) -> float:
    """WCAG 2.2 contrast ratio between two RGB triples (1.0 .. 21.0)."""
    a, b = sorted((rgb_luminance(fg_rgb), rgb_luminance(bg_rgb)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def contrast_ratio(fg: str, bg: str) -> float:
    """WCAG 2.2 contrast ratio between two hex colours (1.0 .. 21.0)."""
    a, b = sorted((luminance(fg), luminance(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def alpha_composite_hex(fg_hex: str, bg_hex: str, alpha: float) -> str:
    """Composite foreground hex at `alpha` (0..1) over opaque background hex."""
    a = max(0.0, min(1.0, float(alpha)))
    fr, fg_c, fb = hex_to_rgb(fg_hex)
    br, bg_c, bb = hex_to_rgb(bg_hex)
    r = round(a * fr + (1.0 - a) * br)
    g = round(a * fg_c + (1.0 - a) * bg_c)
    b = round(a * fb + (1.0 - a) * bb)
    return f"#{r:02X}{g:02X}{b:02X}"


WCAG_AA_NORMAL = 4.5
WCAG_AA_LARGE = 3.0
WCAG_AAA_NORMAL = 7.0
WCAG_AAA_LARGE = 4.5

# APCA-W3 (0.0.98G-4g / WCAG 3.0 Working Draft perceptual lightness contrast) thresholds
APCA_LC_FLUENT_BODY = 75.0  # Fluent body copy & long-form reading (|Lc| >= 75)
APCA_LC_BODY = 60.0         # Body text & standard labels (|Lc| >= 60)
APCA_LC_LARGE = 45.0        # Large titles, display metrics & prominent UI accents (|Lc| >= 45)
_APCA_SRCO = 0.2126729
_APCA_SGCO = 0.7151522
_APCA_SBCO = 0.0721750
_APCA_MAIN_TRC = 2.4
_APCA_BLK_THRS = 0.022
_APCA_BLK_CLMP = 1.414
_APCA_DELTA_Y_MIN = 0.0005
_APCA_SCALE = 1.14
_APCA_LO_CLIP = 0.1
_APCA_LO_OFFSET = 0.027


def _apca_y(rgb: tuple[float, float, float]) -> float:
    """APCA-W3 luminance Y with soft black clamp."""
    r, g, b = rgb[0], rgb[1], rgb[2]
    y = (
        _APCA_SRCO * ((max(0.0, min(255.0, float(r))) / 255.0) ** _APCA_MAIN_TRC)
        + _APCA_SGCO * ((max(0.0, min(255.0, float(g))) / 255.0) ** _APCA_MAIN_TRC)
        + _APCA_SBCO * ((max(0.0, min(255.0, float(b))) / 255.0) ** _APCA_MAIN_TRC)
    )
    return y if y > _APCA_BLK_THRS else y + ((_APCA_BLK_THRS - y) ** _APCA_BLK_CLMP)


def apca_contrast_rgb(
    fg_rgb: tuple[float, float, float],
    bg_rgb: tuple[float, float, float],
) -> float:
    """Signed APCA-W3 (0.0.98G-4g) lightness contrast Lc in ~[-108, +106].

    Positive Lc indicates dark text on light background (BoW);
    negative Lc indicates light text on dark background (WoB).
    """
    y_txt = _apca_y(fg_rgb)
    y_bg = _apca_y(bg_rgb)
    if abs(y_bg - y_txt) < _APCA_DELTA_Y_MIN:
        return 0.0
    if y_bg > y_txt:
        sapc = ((y_bg ** 0.56) - (y_txt ** 0.57)) * _APCA_SCALE
        return 0.0 if sapc < _APCA_LO_CLIP else (sapc - _APCA_LO_OFFSET) * 100.0
    sapc = ((y_bg ** 0.65) - (y_txt ** 0.62)) * _APCA_SCALE
    return 0.0 if sapc > -_APCA_LO_CLIP else (sapc + _APCA_LO_OFFSET) * 100.0


def apca_contrast(fg: str, bg: str) -> float:
    """Signed APCA-W3 (WCAG 3.0) lightness contrast Lc between two hex colours."""
    return apca_contrast_rgb(hex_to_rgb(fg), hex_to_rgb(bg))


def apca_contrast_ok(fg: str, bg: str, large: bool = False, *, fluent: bool = False) -> bool:
    """Return True if (fg, bg) meets APCA WCAG 3.0 contrast
    (|Lc| >= 75 fluent body, >= 60 body, >= 45 large titles)."""
    threshold = APCA_LC_LARGE if large else (APCA_LC_FLUENT_BODY if fluent else APCA_LC_BODY)
    return abs(apca_contrast(fg, bg)) >= threshold


def wcag_ok(fg: str, bg: str, large: bool = False) -> bool:
    """Return True if (fg, bg) meets WCAG 2.2 AA (4.5:1 normal text, 3.0:1 large/UI)."""
    return contrast_ratio(fg, bg) >= (WCAG_AA_LARGE if large else WCAG_AA_NORMAL)


def contrast_ok(fg: str, bg: str, large: bool = False, *, fluent: bool = False) -> bool:
    """Return True if (fg, bg) satisfies BOTH WCAG 2.2 AA and APCA (WCAG 3.0)."""
    return wcag_ok(fg, bg, large=large) and apca_contrast_ok(fg, bg, large=large, fluent=fluent)


INDIGO = "#4B0082"
DARK_INDIGO = "#12002B"
HEADLINE_MAX_WIDTH = 10.4
MIN_FONT_SIZE = 24
MAIN_TITLE_DEFAULT_PT = 52
MAIN_TITLE_MIN_PT = MAIN_TITLE_DEFAULT_PT
MAIN_TITLE_MAX_PT = MAIN_TITLE_DEFAULT_PT

# Broadcast Safe-Zone Geometry: EBU R95 & SMPTE ST 2046-1 (16:9 frame = 14.2222 x 8.0)
# - EBU R95 title-safe horizontal geometry: 10% left + 10% right margins -> 80% safe width (11.38)
# - SMPTE ST 2046-1 action-safe: 93% (3.5% margins); nominal title-safe: 90% (5% margins)
# - We enforce the stricter 80% EBU R95 / SMPTE title-safe content box (±5.69 x ±3.20)
EBU_R95_TITLE_SAFE_RATIO = 0.80
EBU_R95_SIDE_MARGIN_RATIO = 0.10
SMPTE_ST_2046_1_ACTION_SAFE = 0.93
SMPTE_ST_2046_1_TITLE_SAFE = 0.90
SMPTE_SAFE_RATIO = EBU_R95_TITLE_SAFE_RATIO
SAFE_X_DEFAULT = round((_DEFAULT_FRAME_WIDTH / 2.0) * EBU_R95_TITLE_SAFE_RATIO, 2)   # 5.69
SAFE_Y_DEFAULT = round((_DEFAULT_FRAME_HEIGHT / 2.0) * EBU_R95_TITLE_SAFE_RATIO, 2)  # 3.20
SAFE_CONTENT_WIDTH = round(2.0 * SAFE_X_DEFAULT, 2)                                   # 11.38 (80% EBU R95)
SIDE_MARGIN = round((_DEFAULT_FRAME_WIDTH / 2.0) - SAFE_X_DEFAULT, 2)                # 1.42 (10% each side)
TOP_MARGIN = round((_DEFAULT_FRAME_HEIGHT / 2.0) - SAFE_Y_DEFAULT, 2)                # 0.80 (10% top/bottom)
SAFE_ZONES = SimpleNamespace(
    standard="EBU R95 / SMPTE ST 2046-1",
    title_safe_ratio=EBU_R95_TITLE_SAFE_RATIO,
    side_margin_ratio=EBU_R95_SIDE_MARGIN_RATIO,
    action_safe_ratio=SMPTE_ST_2046_1_ACTION_SAFE,
    smpte_2046_1_title_safe_ratio=SMPTE_ST_2046_1_TITLE_SAFE,
    safe_x=SAFE_X_DEFAULT,
    safe_y=SAFE_Y_DEFAULT,
    safe_content_width=SAFE_CONTENT_WIDTH,
    side_margin=SIDE_MARGIN,
    top_margin=TOP_MARGIN,
)
FONT = "Noto Kufi Arabic"
AR_FONT = FONT


OPACITY = SimpleNamespace(
    glass=0.88,
    info=0.90,
    stat=0.90,
    kpi=0.88,
    plate=0.92,
    pill=0.94,
    scrim=0.92,
    min_card=0.84,
    max_card=0.94,
)

SCALE_HIERARCHY = SimpleNamespace(
    primary_ratio=0.58,
    secondary_ratio=0.42,
    max_secondary_ratio=2.0 / 3.0,
    min_font_step=6,
    min_heading_step=8,
    min_metric_step=10,
    hero_compact_ratio=1.50,
    primary_weight="Bold",
    medium_weight="Medium",
    secondary_weight="Regular",
)


def enforce_typography_hierarchy(
    primary_size: int | float,
    secondary_size: int | float,
    *,
    min_step: int = SCALE_HIERARCHY.min_font_step,
    max_secondary_ratio: float | None = SCALE_HIERARCHY.max_secondary_ratio,
    floor: int = MIN_FONT_SIZE,
) -> tuple[int, int]:
    """Guarantee strict Primary > Secondary typography scale with secondary <= 2/3 primary.

    Primary words / headings / hero metrics are ALWAYS strictly larger than secondary words /
    subtitles / captions / body text by at least `min_step` points AND keep
    `secondary <= primary * max_secondary_ratio` (default `<= 2/3`, i.e. `<= 0.67x`)
    while respecting `floor` (`MIN_FONT_SIZE`).
    """
    step = max(2, int(min_step))
    fl = max(1, int(floor))
    raw_pri = int(round(float(primary_size)))
    raw_sec = int(round(float(secondary_size)))
    pri_pt = max(fl, raw_pri)
    sec_pt = max(fl, raw_sec)

    if max_secondary_ratio is not None:
        ratio = max(0.25, min(0.95, float(max_secondary_ratio)))
        max_allowed_sec = max(fl, int(math.floor(pri_pt * ratio + 1e-9)))
        if sec_pt > max_allowed_sec:
            if raw_sec > raw_pri:
                sec_pt = max_allowed_sec
            else:
                sec_pt = max_allowed_sec
        min_pri_for_ratio = int(math.ceil(sec_pt / ratio - 1e-9))
        if pri_pt < min_pri_for_ratio:
            pri_pt = min_pri_for_ratio

    if pri_pt < sec_pt + step:
        if raw_sec > raw_pri:
            sec_pt = max(fl, pri_pt - step)
        pri_pt = max(pri_pt, sec_pt + step)
    return pri_pt, sec_pt


def resolve_card_opacity(
    opacity: float | None = None,
    default: float = OPACITY.glass,
    *,
    min_opacity: float = OPACITY.min_card,
    max_opacity: float = OPACITY.max_card,
) -> float:
    """Resolve translucent card/badge fill opacity with a gentle readability bump (+0.08..+0.10),
    clamped strictly <= `max_opacity` (0.94) so cards stay subtly translucent over 8K plates.

    Explicitly transparent wireframes (`opacity <= 0.05`) are preserved untouched.
    """
    cap = min(1.0, float(max_opacity))
    if opacity is None:
        return round(min(cap, max(0.0, float(default))), 4)
    val = float(opacity)
    if val <= 0.05:
        return max(0.0, val)
    boost = 0.10 if val < 0.80 else 0.08
    bumped = max(float(min_opacity), val + boost)
    return round(min(cap, bumped), 4)


def best_text_color(bg_hex: str, candidates: tuple[str, ...] = ("#FFFFFF", "#0B0120")) -> str:
    """Pick the candidate text colour with the highest APCA perceptual contrast (tie-broken by WCAG) on bg_hex."""
    return max(candidates, key=lambda fg: (abs(apca_contrast(fg, bg_hex)), contrast_ratio(fg, bg_hex)))


WCAG_30_STANDARDS = SimpleNamespace(
    spec="W3C WCAG 3.0 Working Draft",
    paired_baseline="W3C WCAG 2.2 AA",
    contrast_method="APCA-W3 (0.0.98G-4g)",
    apca_lc_large=APCA_LC_LARGE,
    apca_lc_body=APCA_LC_BODY,
    apca_lc_fluent_body=APCA_LC_FLUENT_BODY,
    min_font_size_pt=MIN_FONT_SIZE,
    min_hierarchy_step_pt=SCALE_HIERARCHY.min_font_step,
    clear_hierarchy_rule="Primary > Secondary",
    safe_zone_standard=SAFE_ZONES.standard,
    safe_margin_ratio=EBU_R95_SIDE_MARGIN_RATIO,
    safe_width_ratio=EBU_R95_TITLE_SAFE_RATIO,
)

WCAG_30_COGNITIVE_BUDGET = SimpleNamespace(
    max_focal_groups=3,
    max_cards_per_row=3,
    max_lines_per_caption=2,
    max_caption_cps=17.0,
    max_words_per_headline=9,
    min_primary_to_secondary_step_pt=SCALE_HIERARCHY.min_font_step,
    primary_spatial_ratio=SCALE_HIERARCHY.primary_ratio,
    secondary_spatial_ratio=SCALE_HIERARCHY.secondary_ratio,
    safe_margin_ratio=EBU_R95_SIDE_MARGIN_RATIO,
    safe_width_ratio=EBU_R95_TITLE_SAFE_RATIO,
)


def validate_wcag30_hierarchy(
    primary_size: int | float,
    secondary_size: int | float,
    *,
    focal_groups: int = 1,
    min_step: int = SCALE_HIERARCHY.min_font_step,
    max_secondary_ratio: float | None = SCALE_HIERARCHY.max_secondary_ratio,
    floor: int = MIN_FONT_SIZE,
) -> dict[str, object]:
    """Validate WCAG 3.0 Working Draft cognitive simplicity & clear Primary > Secondary hierarchy
    including secondary <= 2/3 (<= 0.67x) of paired primary heading size."""
    pri = float(primary_size)
    sec = float(secondary_size)
    step = max(2, int(min_step))
    fl = max(1, int(floor))
    groups = int(focal_groups)
    ratio = round(sec / pri, 4) if pri > 0 else float("inf")
    violations: list[str] = []
    if pri < fl:
        violations.append(f"primary_size={pri:g}pt < mobile floor {fl}pt")
    if sec < fl:
        violations.append(f"secondary_size={sec:g}pt < mobile floor {fl}pt")
    if pri < sec + step:
        violations.append(
            f"Primary > Secondary hierarchy violated: primary={pri:g}pt < secondary+step ({sec:g}+{step}pt)"
        )
    if max_secondary_ratio is not None and pri > 0 and (sec / pri) > float(max_secondary_ratio) + 1e-4:
        violations.append(
            f"Primary > Secondary ratio violated: secondary/primary={ratio:.4f} > max {float(max_secondary_ratio):.4f} "
            f"({sec:g}pt / {pri:g}pt)"
        )
    if groups < 1 or groups > WCAG_30_COGNITIVE_BUDGET.max_focal_groups:
        violations.append(
            f"focal_groups={groups} exceeds WCAG 3.0 cognitive budget [1..{WCAG_30_COGNITIVE_BUDGET.max_focal_groups}]"
        )
    return {
        "ok": len(violations) == 0,
        "standard": WCAG_30_STANDARDS.spec,
        "primary_size": pri,
        "secondary_size": sec,
        "step_pt": round(pri - sec, 2),
        "ratio": ratio,
        "focal_groups": groups,
        "violations": violations,
    }


def ensure_contrast(
    fg_hex: str,
    bg_hex: str,
    large: bool = False,
    fallbacks: tuple[str, ...] = ("#FFFFFF", "#FFF7E6", "#0B0120"),
    *,
    require_apca: bool = True,
    fluent: bool = False,
) -> str:
    """Return fg_hex if it satisfies BOTH WCAG 2.2 AA (4.5:1 normal, 3.0:1 large) AND WCAG 3.0 APCA
    (|Lc| >= 75 fluent body, >= 60 body, >= 45 large) on bg_hex, otherwise return the highest-contrast
    compliant fallback colour."""
    if wcag_ok(fg_hex, bg_hex, large=large) and (
        not require_apca or apca_contrast_ok(fg_hex, bg_hex, large=large, fluent=fluent)
    ):
        return fg_hex
    cands = (fg_hex, *fallbacks)
    if require_apca:
        passing = [c for c in cands if contrast_ok(c, bg_hex, large=large, fluent=fluent)]
        if passing:
            return max(passing, key=lambda fg: (abs(apca_contrast(fg, bg_hex)), contrast_ratio(fg, bg_hex)))
    return best_text_color(bg_hex, candidates=cands)


C = SimpleNamespace(
    # Core dark indigo surfaces & elevation ramp (shared by 16:9 Video & Thumbnails)
    BG="#12002B",
    BG_DEEP="#0A0018",
    BG_VOID="#050010",
    INDIGO="#4B0082",
    INDIGO_ACCENT="#5B128C",
    INDIGO_DEEP="#3B0B78",
    SURFACE="#241047",
    SURFACE_ALT="#2C1259",
    SURFACE_ELEVATED="#37196B",
    SURFACE_BADGE="#26104D",
    SURFACE_DEEP="#160836",
    SURFACE_CARD="#110428",
    PANEL_DARK="#160C2E",
    PANEL_SURFACE="#1E113D",
    NAVY_SURFACE="#141C38",
    INDIGO_MAP="#3730A3",
    CRIMSON_SURFACE="#351632",
    TEAL_SURFACE="#12313F",
    AMBER_SURFACE="#2D220A",
    DIAL_FACE="#150833",
    BODY_DARK="#220C48",
    SHADOW="#0B0120",
    INDIGO_SOFT="#5A4A8A",
    BORDER="#B5A6D4",      # card/badge/panel borders, bar tracks & dividers (WCAG >= 4.5:1 & APCA |Lc| >= 50 on BG/SURFACE/INDIGO)
    # Typography & light neutrals
    TEXT="#FFFFFF",
    TEXT_MUTED="#DDD6F5",
    TEXT_SOFT="#E2DCFA",
    TEXT_LAVENDER="#E6DEFF",
    MUTED="#9A92C4",
    CREAM="#FFF7E6",
    PAPER="#F6E8C8",
    SAND="#D8C9A3",
    BRONZE="#8A7648",
    INK="#12002B",
    # Semantic accents (Okabe-Ito tuned for BOTH WCAG 2.2 AA >= 4.5:1 AND APCA |Lc| >= 60 on BG/SURFACE/INDIGO)
    ACCENT="#80C7EE",
    SKY_LIGHT="#7DD3FC",
    SKY_TINT="#B8E6FF",      # WCAG >= 14.9:1 & APCA |Lc| >= 87 on BG
    WARN="#ECB63C",
    GOLD="#F0B429",
    GOLD_LIGHT="#FFD166",
    GOLD_TINT="#FBE08B",     # WCAG >= 15.2:1 & APCA |Lc| >= 88 on BG
    GOLD_PALE="#FFF3C4",     # WCAG >= 17.8:1 & APCA |Lc| >= 99 on BG
    GOLD_WARM="#B8861A",     # WCAG >= 6.1:1 on BG (UI accent)
    GOLD_DEEP="#8A5A00",
    AMBER_DARK="#3A2A12",
    GOOD="#63D1B3",        # Okabe-Ito bluish green (WCAG >= 4.5:1 & APCA |Lc| >= 60 on BG, SURFACE & INDIGO)
    GREEN="#4ADE80",
    GREEN_TINT="#86EFAC",    # WCAG >= 14.1:1 & APCA |Lc| >= 84 on BG
    TEAL="#2DD4BF",
    TEAL_LIGHT="#7CF7E3",
    TEAL_TINT="#8DF9EA",     # WCAG >= 15.9:1 & APCA |Lc| >= 92 on BG
    TEAL_DEEP="#0B4F4A",
    BAD="#F7AE7B",         # Okabe-Ito vermillion (WCAG >= 4.5:1 & APCA |Lc| >= 60 on BG, SURFACE & INDIGO)
    CORAL="#FDA7B3",
    CORAL_LIGHT="#FFB3C6",
    CORAL_TINT="#FFD6DE",    # WCAG >= 15.0:1 & APCA |Lc| >= 88 on BG
    CORAL_SOFT="#FFC8D4",    # WCAG >= 13.6:1 & APCA |Lc| >= 81 on BG
    CORAL_ROSE="#FF8FA3",    # WCAG >= 9.2:1 & APCA |Lc| >= 60 on BG
    CRIMSON_DARK="#240618",
    DANGER="#C82333",        # WCAG 2.2 AA + APCA danger surface (>= 4.5:1 & |Lc| >= 76 with TEXT & CREAM)
    DANGER_LIGHT="#FFA6B0",  # WCAG 2.2 AA + APCA danger foreground on BG, SURFACE & INDIGO (>= 4.5:1 & |Lc| >= 60)
    RED_ACCENT="#FFA7A7",    # WCAG 2.2 AA + APCA danger accent on BG, SURFACE & SURFACE_ELEVATED (>= 4.5:1 & |Lc| >= 60)
    DANGER_FILL="#C62828",   # WCAG 2.2 AA + APCA danger fill (>= 4.5:1 & |Lc| >= 76 for TEXT/CREAM on top; >= 3.0:1 UI)
    DANGER_DEEP="#922A2A",
    VIOLET="#C6B4FC",
    VIOLET_TINT="#E2D9FF",   # WCAG >= 14.7:1 & APCA |Lc| >= 86 on BG
    CLAY="#D08C60",
    NAVY_DEEP="#0D1B2E",
    SLATE="#46506B",
    SLATE_LIGHT="#8FA3C8",
    SLATE_MUTED="#6777A8",   # WCAG >= 4.5:1 on BG
    # APCA-verified partner/platform brand accents on dark BG
    BRAND_SHOPIFY="#95BF47",
    BRAND_STRIPE="#A5A0FF",
    BRAND_PAYPAL="#38B6FF",
    BRAND_META="#4A9BFF",
    BRAND_TIKTOK="#25F4EE",
    BRAND_IG="#FF6B9D",
    DATA=["#ECB63C", "#80C7EE", "#63D1B3", "#F0E442", "#88C3FF", "#F7AE7B", "#E9B0D1"],
)

UI_COLOR_FALLBACKS: tuple[str, ...] = (
    C.GOLD, C.SKY_LIGHT, C.TEAL, C.BORDER, C.CREAM, C.INK,
)
TEXT_COLOR_FALLBACKS: tuple[str, ...] = (C.TEXT, C.CREAM, C.SHADOW)


def ui_color(
    color: str,
    bg: str = C.BG,
    *,
    fallbacks: tuple[str, ...] = UI_COLOR_FALLBACKS,
) -> str:
    """Ensure a non-text UI/badge/gauge accent meets WCAG 2.2 AA SC 1.4.11 (>= 3.0:1) & APCA (|Lc| >= 45) on bg."""
    return ensure_contrast(color, bg, large=True, fallbacks=fallbacks, require_apca=True)


def text_color(
    color: str,
    bg: str = C.BG,
    large: bool = False,
    *,
    fluent: bool = False,
    fallbacks: tuple[str, ...] = TEXT_COLOR_FALLBACKS,
) -> str:
    """Ensure a text colour meets BOTH WCAG 2.2 AA (>= 4.5:1 normal, >= 3.0:1 large)
    AND APCA (|Lc| >= 75 fluent body, >= 60 body text, >= 45 large titles) on bg."""
    return ensure_contrast(color, bg, large=large, fallbacks=fallbacks, require_apca=True, fluent=fluent)


def safe_ui_opacity(fg_hex: str, bg_hex: str, opacity: float) -> float:
    """Return an opacity in [opacity, 1.0] guaranteeing >= 3.0:1 WCAG SC 1.4.11 & APCA |Lc| >= 45."""
    op = max(0.0, min(1.0, float(opacity)))
    comp = alpha_composite_hex(fg_hex, bg_hex, op)
    if contrast_ratio(comp, bg_hex) >= WCAG_AA_LARGE and apca_contrast_ok(comp, bg_hex, large=True):
        return op
    for step in range(int(math.ceil(op * 20)), 21):
        cand = step / 20.0
        comp_c = alpha_composite_hex(fg_hex, bg_hex, cand)
        if contrast_ratio(comp_c, bg_hex) >= WCAG_AA_LARGE and apca_contrast_ok(comp_c, bg_hex, large=True):
            return cand
    return 1.0


def _manim():
    """Lazily import Manim only when building scene mobjects (keeps callers headless-safe)."""
    import manim
    return manim

# Core 12 institutional WCAG 2.2 AA foreground/background pairs across dark BG,
# card/badge SURFACE, and brand INDIGO (4.5:1 normal text).
WCAG_PALETTE_PAIRS = (
    ("TEXT", "BG", False),
    ("TEXT_MUTED", "BG", False),
    ("ACCENT", "BG", False),
    ("WARN", "BG", False),
    ("GOOD", "BG", False),
    ("BAD", "BG", False),
    ("TEXT", "SURFACE", False),
    ("TEXT_MUTED", "SURFACE", False),
    ("ACCENT", "SURFACE", False),
    ("WARN", "SURFACE", False),
    ("BAD", "SURFACE", False),
    ("TEXT", "INDIGO", False),
)

# Remaining semantic foregrounds on SURFACE and brand INDIGO (>= 4.5:1 SC 1.4.3)
INDIGO_AND_SURFACE_PAIRS = (
    ("GOOD", "SURFACE", False),
    ("TEXT_MUTED", "INDIGO", False),
    ("ACCENT", "INDIGO", False),
    ("WARN", "INDIGO", False),
    ("GOOD", "INDIGO", False),
    ("BAD", "INDIGO", False),
)

# Danger / alert pairs: light text on danger surfaces & bright danger foreground on dark surfaces
DANGER_PAIRS = (
    ("TEXT", "DANGER", False),
    ("CREAM", "DANGER", False),
    ("TEXT", "DANGER_DEEP", False),
    ("CREAM", "DANGER_DEEP", False),
    ("TEXT", "DANGER_FILL", False),
    ("CREAM", "DANGER_FILL", False),
    ("DANGER_LIGHT", "BG", False),
    ("DANGER_LIGHT", "SURFACE", False),
    ("DANGER_LIGHT", "INDIGO", False),
    ("DANGER_FILL", "BG", True),
    ("DANGER_FILL", "SURFACE", True),
)

# Non-text graphical UI objects: chart tracks & borders across BG, SURFACE, INDIGO (>= 3.0:1 SC 1.4.11 & APCA |Lc| >= 45)
UI_PAIRS = (
    ("BORDER", "BG", True),
    ("BORDER", "SURFACE", True),
    ("BORDER", "INDIGO", True),
)

DATA_BACKGROUNDS = ("BG", "SURFACE", "INDIGO")
ALL_WCAG_PAIRS = WCAG_PALETTE_PAIRS + INDIGO_AND_SURFACE_PAIRS + DANGER_PAIRS + UI_PAIRS


def validate_all_wcag_pairs(palette=None):
    """Exhaustively validate all semantic, surface, indigo, non-text UI (>= 3.0:1),
    and data-series (>= 4.5:1) WCAG 2.2 AA pairs using exact 0.04045 sRGB linearization.

    Returns a list of (fg_label, bg_name, ratio, is_large) tuples.
    Raises ValueError listing every failing pair if any check falls below threshold.
    """
    pal = C if palette is None else palette
    results = []
    bad = []
    for f, b, large in ALL_WCAG_PAIRS:
        if not (hasattr(pal, f) and hasattr(pal, b)):
            continue
        fg_hex = getattr(pal, f)
        bg_hex = getattr(pal, b)
        ratio = contrast_ratio(fg_hex, bg_hex)
        results.append((f, b, ratio, large))
        if not wcag_ok(fg_hex, bg_hex, large=large):
            thresh = WCAG_AA_LARGE if large else WCAG_AA_NORMAL
            bad.append(f"{f} on {b}: {ratio:.2f}:1 (< {thresh:.1f}:1)")
    for b in DATA_BACKGROUNDS:
        if not hasattr(pal, b):
            continue
        bg_hex = getattr(pal, b)
        for idx, col in enumerate(getattr(pal, "DATA", ())):
            ratio = contrast_ratio(col, bg_hex)
            label = f"DATA[{idx}]"
            results.append((label, b, ratio, False))
            if not wcag_ok(col, bg_hex, large=False):
                bad.append(f"{label} ({col}) on {b}: {ratio:.2f}:1 (< {WCAG_AA_NORMAL:.1f}:1)")
    if bad:
        raise ValueError("WCAG contrast failures: " + "; ".join(bad))
    return results


def validate_all_apca_pairs(palette=None):
    """Exhaustively validate all text, semantic, surface, indigo, danger-text, non-text UI
    boundary (BORDER), and data-series pairs against BOTH WCAG 2.2 AA (>= 4.5:1 normal,
    >= 3.0:1 large/UI) AND WCAG 3.0 APCA (|Lc| >= 60 body, >= 45 large/UI).

    Returns a list of (fg_label, bg_name, lc_value, is_large) tuples.
    Raises ValueError listing every failing pair if either WCAG 2.2 or WCAG 3.0 APCA fails.
    """
    pal = C if palette is None else palette
    checked_pairs = (
        WCAG_PALETTE_PAIRS
        + INDIGO_AND_SURFACE_PAIRS
        + tuple(pair for pair in DANGER_PAIRS if not pair[2])
        + UI_PAIRS
    )
    results = []
    bad = []
    for f, b, large in checked_pairs:
        if not (hasattr(pal, f) and hasattr(pal, b)):
            continue
        fg_hex = getattr(pal, f)
        bg_hex = getattr(pal, b)
        lc = apca_contrast(fg_hex, bg_hex)
        results.append((f, b, lc, large))
        if not contrast_ok(fg_hex, bg_hex, large=large):
            req_lc = APCA_LC_LARGE if large else APCA_LC_BODY
            bad.append(
                f"{f} on {b}: |Lc|={abs(lc):.1f} (< {req_lc:.0f}) / WCAG={contrast_ratio(fg_hex, bg_hex):.2f}:1"
            )
    for b in DATA_BACKGROUNDS:
        if not hasattr(pal, b):
            continue
        bg_hex = getattr(pal, b)
        for idx, col in enumerate(getattr(pal, "DATA", ())):
            lc = apca_contrast(col, bg_hex)
            label = f"DATA[{idx}]"
            results.append((label, b, lc, False))
            if not contrast_ok(col, bg_hex, large=False):
                bad.append(
                    f"{label} ({col}) on {b}: |Lc|={abs(lc):.1f} (< {APCA_LC_BODY:.0f}) / "
                    f"WCAG={contrast_ratio(col, bg_hex):.2f}:1"
                )
    if bad:
        raise ValueError("APCA/WCAG contrast failures: " + "; ".join(bad))
    return results


SIZE = SimpleNamespace(
    hero_kpi=120,
    stat=96,
    display=72,
    headline=64,
    h1=60,
    main_title=MAIN_TITLE_DEFAULT_PT,
    card_title=42,
    subhead=40,
    h2=39,
    body=26,
    caption=25,
    footnote=24,
    minimum=MIN_FONT_SIZE,
)
TYPOGRAPHY_WEIGHTS = SimpleNamespace(
    hero_kpi=SCALE_HIERARCHY.primary_weight,
    stat=SCALE_HIERARCHY.primary_weight,
    display=SCALE_HIERARCHY.primary_weight,
    headline=SCALE_HIERARCHY.primary_weight,
    h1=SCALE_HIERARCHY.primary_weight,
    main_title=SCALE_HIERARCHY.primary_weight,
    card_title=SCALE_HIERARCHY.primary_weight,
    subhead=SCALE_HIERARCHY.primary_weight,
    h2=SCALE_HIERARCHY.primary_weight,
    body=SCALE_HIERARCHY.secondary_weight,
    caption=SCALE_HIERARCHY.secondary_weight,
    footnote=SCALE_HIERARCHY.secondary_weight,
)


def validate_typography_token_contrast(palette=None) -> list[tuple[str, str, str, int, str, float, float]]:
    """Validate every typography tier size & weight against BOTH WCAG 3.0 APCA
    (|Lc| >= 75 fluent body, >= 60 body, >= 45 large) AND WCAG 2.2 AA/AAA contrast.

    Returns a list of `(tier, fg_name, bg_name, size_pt, weight, wcag_ratio, apca_lc)` tuples.
    Raises ValueError if any token size/weight/colour combination fails WCAG 2.2 or APCA.
    """
    pal = C if palette is None else palette
    body_fgs = ("TEXT", "CREAM", "TEXT_LAVENDER", "TEXT_SOFT", "TEXT_MUTED")
    large_fgs = ("TEXT", "CREAM", "GOLD", "ACCENT", "TEAL", "GOOD", "BAD", "CORAL")
    surfaces = ("BG", "SURFACE", "INDIGO", "SURFACE_ELEVATED", "SURFACE_ALT")
    results: list[tuple[str, str, str, int, str, float, float]] = []
    bad: list[str] = []

    for tier in (
        "hero_kpi", "stat", "display", "headline", "h1", "main_title",
        "card_title", "subhead", "h2", "body", "caption", "footnote",
    ):
        pt = int(getattr(SIZE, tier))
        weight = str(getattr(TYPOGRAPHY_WEIGHTS, tier))
        is_body = pt <= int(SIZE.body) or weight in ("Regular", "Medium")
        req_lc = APCA_LC_FLUENT_BODY if is_body else APCA_LC_BODY
        req_wcag = WCAG_AAA_NORMAL if is_body else WCAG_AAA_LARGE
        fg_names = body_fgs if is_body else large_fgs
        for fg_name in fg_names:
            if not hasattr(pal, fg_name):
                continue
            fg_hex = getattr(pal, fg_name)
            for bg_name in surfaces:
                if not hasattr(pal, bg_name):
                    continue
                bg_hex = getattr(pal, bg_name)
                ratio = contrast_ratio(fg_hex, bg_hex)
                lc = apca_contrast(fg_hex, bg_hex)
                results.append((tier, fg_name, bg_name, pt, weight, ratio, lc))
                if abs(lc) < req_lc or ratio < req_wcag:
                    bad.append(
                        f"{tier}({pt}pt {weight}) {fg_name} on {bg_name}: "
                        f"|Lc|={abs(lc):.1f} (req >= {req_lc:.0f}), WCAG={ratio:.2f}:1 (req >= {req_wcag:.1f}:1)"
                    )
    if bad:
        raise ValueError("Typography token contrast failures: " + "; ".join(bad))
    return results
SP = SimpleNamespace(
    xs=0.125,
    sm=0.25,
    md=0.5,
    lg=1.0,
    xl=1.5,
    line=0.18,
    stack=0.26,
    section=0.48,
    card_pad_x=0.42,
    card_pad_y=0.32,
)
DUR = SimpleNamespace(
    fast_01=0.07,
    fast_02=0.11,
    moderate_01=0.15,
    moderate_02=0.24,
    slow_01=0.40,
    slow_02=0.70,
    enter=0.40,
    exit=0.24,
    emphasis=0.70,
)


def cubic_bezier(x1: float, y1: float, x2: float, y2: float):
    """CSS cubic-bezier easing as a Manim rate function."""
    def bez(a, b, s):
        return 3 * a * s * (1 - s) ** 2 + 3 * b * s ** 2 * (1 - s) + s ** 3

    def rate(t):
        if t <= 0:
            return 0.0
        if t >= 1:
            return 1.0
        lo, hi = 0.0, 1.0
        for _ in range(40):
            mid = (lo + hi) / 2
            if bez(x1, x2, mid) < t:
                lo = mid
            else:
                hi = mid
        return bez(y1, y2, (lo + hi) / 2)
    return rate


EASE = SimpleNamespace(
    standard=cubic_bezier(0.2, 0, 0.38, 0.9),
    enter=cubic_bezier(0, 0, 0.38, 0.9),
    exit=cubic_bezier(0.2, 0, 1, 0.9),
    expressive=cubic_bezier(0.4, 0.14, 0.3, 1),
    expressive_enter=cubic_bezier(0, 0, 0.3, 1),
    emphasized=cubic_bezier(0.2, 0, 0, 1),
)
TITLE_SAFE, ACTION_SAFE = EBU_R95_TITLE_SAFE_RATIO, SMPTE_ST_2046_1_ACTION_SAFE


def _boxes_overlap(a, b, pad: float = 0.0) -> bool:
    """Return True if two 2D bounding boxes ``(x0, x1, y0, y1)`` or Manim mobjects overlap."""
    if not isinstance(a, (tuple, list)):
        a = (
            float(a.get_left()[0]),
            float(a.get_right()[0]),
            float(a.get_bottom()[1]),
            float(a.get_top()[1]),
        )
    if not isinstance(b, (tuple, list)):
        b = (
            float(b.get_left()[0]),
            float(b.get_right()[0]),
            float(b.get_bottom()[1]),
            float(b.get_top()[1]),
        )
    return (
        a[0] < b[1] + pad
        and a[1] > b[0] - pad
        and a[2] < b[3] + pad
        and a[3] > b[2] - pad
    )


# Canonical institutional SFX presets (dB relative to voiceover; WCAG 2.2 SC 1.4.7 <= -20.0 dB).
# Shared single source of truth imported by both `components/sync.py` and `pipeline/audio_master.py`.
SFX_MAX_GAIN_DB = -20.0
SFX_PRESETS: dict[str, dict[str, str | float]] = {
    "transition": {"file": "whoosh_soft.wav", "gain_db": -22.0},
    "hero_pop": {"file": "pop_subtle.wav", "gain_db": -20.0},
    "counter_tick": {"file": "tick_clean.wav", "gain_db": -24.0},
    "alert": {"file": "chime_low.wav", "gain_db": -20.0},
    "stinger": {"file": "stinger_subtle.wav", "gain_db": -20.0},
    "riser": {"file": "riser_swell.wav", "gain_db": -21.0},
    "loop_bridge_riser": {"file": "loop_bridge_riser.wav", "gain_db": -21.0},
    "tension_swell": {"file": "tension_swell.wav", "gain_db": -21.0},
    "tension_riser": {"file": "tension_riser.wav", "gain_db": -21.0},
    "payoff_stinger": {"file": "payoff_stinger.wav", "gain_db": -20.0},
    "loop_seamless_return": {"file": "loop_return_chime.wav", "gain_db": -22.0},
    "sub_drop": {"file": "sub_drop.wav", "gain_db": -20.0},
}


class LayoutOverflowError(ValueError):
    """Raised when body content cannot fit between header and bottom caption floor at MIN_FONT_SIZE."""


def _text_descendants(mob):
    """Return mobjects in mob's family that carry a positive font_size attribute."""
    out = []
    for m in mob.get_family():
        fs = getattr(m, "_effective_font_size", None)
        if fs is None:
            fs = getattr(m, "_font_size", None)
        if fs is None:
            fs = getattr(m, "font_size", None)
        if isinstance(fs, (int, float)) and fs > 0:
            out.append((m, float(fs)))
    return out


def set_effective_font_size(mob, size: float):
    """Attach canonical `_effective_font_size` metadata onto `mob`."""
    if mob is not None:
        mob._effective_font_size = float(size)
    return mob


def scale_with_font_tracking(mob, scale_factor: float, *, base_font_size: float | None = None):
    """Scale `mob` by `scale_factor` and propagate `_effective_font_size` to `mob` and all text descendants."""
    sf = float(scale_factor)
    if mob is None or sf <= 0.0:
        return mob
    text_items = _text_descendants(mob)
    if abs(sf - 1.0) > 1e-12:
        mob.scale(sf)
    seen_ids: set[int] = set()
    for child, fs in text_items:
        child._effective_font_size = float(fs) * sf
        seen_ids.add(id(child))
    if id(mob) not in seen_ids:
        cur = getattr(mob, "_effective_font_size", None)
        if cur is None and base_font_size is not None:
            cur = float(base_font_size)
        if isinstance(cur, (int, float)) and cur > 0:
            mob._effective_font_size = float(cur) * sf
    return mob


def fit_box_with_font_tracking(
    mob,
    *,
    max_width: float | None = None,
    max_height: float | None = None,
    base_font_size: float | None = None,
):
    """Proportionally scale `mob` to fit within `(max_width, max_height)` while updating
    `_effective_font_size` on both `mob` and every text descendant."""
    if mob is None:
        return mob
    if max_width is not None and max_width > 0:
        w = float(getattr(mob, "width", 0.0))
        if w > max_width and w > 1e-6:
            scale_with_font_tracking(mob, float(max_width) / w, base_font_size=base_font_size)
    if max_height is not None and max_height > 0:
        h = float(getattr(mob, "height", 0.0))
        if h > max_height and h > 1e-6:
            scale_with_font_tracking(mob, float(max_height) / h, base_font_size=base_font_size)
    return mob


def fit(mob, max_width=HEADLINE_MAX_WIDTH, min_font_size=MIN_FONT_SIZE):
    """Scale mob down proportionally only if it exceeds max_width, enforcing the
    38pt minimum typography floor so text is never silently shrunk below min_font_size."""
    if max_width is None or max_width <= 0 or mob.width <= 0 or mob.width <= max_width:
        mob._fit_clamped = False
        return mob
    desired = max_width / mob.width
    text_items = _text_descendants(mob)
    scale_factor = desired
    clamped = False
    if text_items and min_font_size is not None and min_font_size > 0:
        min_pt = min(fs for _, fs in text_items)
        if min_pt * desired < min_font_size:
            floor_scale = min(1.0, float(min_font_size) / min_pt)
            scale_factor = max(desired, floor_scale)
            clamped = bool(scale_factor > desired + 1e-12)
    if scale_factor < 1.0:
        scale_with_font_tracking(mob, scale_factor)
    mob._fit_clamped = clamped
    return mob


def rtl_row(*items, buff=0.5, aligned_edge=None):
    """Row read right-to-left: first item lands rightmost.

    Defaults to automatic vertical centering (`aligned_edge=ORIGIN`) so shorter
    elements/columns automatically center vertically against taller siblings.
    """
    m = _manim()
    edge = m.ORIGIN if aligned_edge is None else aligned_edge
    cls = m.VGroup if all(isinstance(it, m.VMobject) for it in items) else m.Group
    return cls(*reversed(items)).arrange(m.RIGHT, buff=buff, aligned_edge=edge)


def atomic_save_image(img, dest_path, **save_kwargs) -> Path:
    """Write a PIL image atomically via a sibling temp file + os.replace()."""
    dest_path = Path(dest_path)
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    suffix = dest_path.suffix or ".png"
    if suffix.lower() == ".png" or str(save_kwargs.get("format", "")).upper() == "PNG":
        save_kwargs.setdefault("compress_level", 1)
    fd, tmp_name = tempfile.mkstemp(
        dir=str(dest_path.parent),
        prefix=f".{dest_path.stem}.",
        suffix=f".tmp{suffix}",
    )
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        img.save(tmp_path, **save_kwargs)
        if not tmp_path.is_file() or tmp_path.stat().st_size <= 0:
            raise OSError(f"Atomic image save produced empty file: {tmp_path}")
        os.replace(tmp_path, dest_path)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    return dest_path


def clear_fg_motion_updaters(*roots) -> None:
    """Clear active updaters on `roots` and their descendants while preserving `_is_brand_logo`."""
    for root in roots:
        if root is None:
            continue
        get_fam = getattr(root, "get_family", None)
        family = get_fam() if callable(get_fam) else (root,)
        for child in family:
            if getattr(child, "_is_brand_logo", False):
                continue
            if hasattr(child, "clear_updaters") and getattr(child, "updaters", None):
                child.clear_updaters()


def clear_scene_fg_motion(scene, *extra_mobs, scope_id: int | None = None) -> None:
    """Clear tracked foreground motion updaters on `scene` (preserving `_is_brand_logo`)."""
    ctrl = getattr(scene, "_shot_motion_controller", None)
    if ctrl is not None and callable(getattr(ctrl, "clear_scope", None)):
        ctrl.clear_scope(scope_id, *extra_mobs)
        return
    clear_fg_motion_updaters(*extra_mobs)


def is_text_mobject(
    mob,
    *,
    text_types=(),
    check_multiline: bool = False,
    check_font_size: bool = False,
) -> bool:
    """Shared predicate identifying atomic text mobjects without importing Manim eagerly."""
    if mob is None:
        return False
    if text_types and isinstance(mob, text_types):
        return True
    if getattr(mob, "_is_text", False):
        return True
    if check_multiline and (
        getattr(mob, "_is_ar_multiline", False) or getattr(mob, "_is_multiline_text", False)
    ):
        return True
    if check_font_size:
        fs = getattr(mob, "_font_size", None) or getattr(mob, "font_size", None)
        if isinstance(fs, (int, float)) and fs > 0:
            return True
    return False


def is_world_3d_mob(mob, *, three_d_types=(), recursive: bool = True) -> bool:
    """Return True if `mob` (or any descendant when `recursive=True`) is 3D or `_world_3d`."""
    if mob is None:
        return False
    if (
        getattr(mob, "_is_3d", False)
        or getattr(mob, "_world_3d", False)
        or (three_d_types and isinstance(mob, three_d_types))
    ):
        return True
    if not recursive:
        return False
    return any(
        is_world_3d_mob(c, three_d_types=three_d_types, recursive=True)
        for c in (getattr(mob, "submobjects", ()) or ())
    )


def filter_pure_2d_hud_targets(*mobs, three_d_types=(), exclude=None) -> list:
    """Partition `mobs` into highest pure-2D roots, strictly excluding 3D and `_world_3d` geometry."""
    out: list = []

    def _visit(node):
        if node is None or (exclude is not None and node is exclude):
            return
        if is_world_3d_mob(node, three_d_types=three_d_types, recursive=False):
            return
        if not is_world_3d_mob(node, three_d_types=three_d_types, recursive=True):
            out.append(node)
            return
        for child in getattr(node, "submobjects", ()) or ():
            _visit(child)

    for mob in mobs:
        _visit(mob)
    return out


def tag_ui_contrast(
    mob,
    *,
    role: str = "track",
    check_fill: bool = False,
    check_stroke: bool = False,
):
    """Attach declarative non-text UI contrast metadata inspected by `FrameLinter`."""
    mob._ui_contrast_spec = {
        "role": str(role),
        "check_fill": bool(check_fill),
        "check_stroke": bool(check_stroke),
    }
    return mob





