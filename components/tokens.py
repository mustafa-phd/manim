"""Canonical design tokens & WCAG 2.2 AA colour math for the entire pipeline.

Single source of truth for colour (`C`), typography (`FONT`, `AR_FONT`, `SIZE`),
spacing (`SP`), motion (`DUR`, `EASE`), and safe zones (`safe_bounds`).
Re-exported by `pipeline/theme.py` and consumed directly by `components/` and
`pipeline/thumbnail_gen.py` so the dependency graph stays a strict DAG with zero
upward imports.

This module is strictly headless-safe: importing it NEVER imports `manim` or `numpy`.
"""
from __future__ import annotations

import math
from types import SimpleNamespace

_DEFAULT_FRAME_WIDTH = 16.0 * 8.0 / 9.0  # Manim 16:9 default (14.2222...)
_DEFAULT_FRAME_HEIGHT = 8.0


def _get_frame_dimensions(frame_width=None, frame_height=None):
    """Return (frame_width, frame_height) from Manim config when available, else 16:9 defaults."""
    if frame_width is not None and frame_height is not None:
        return float(frame_width), float(frame_height)
    try:
        from manim import config as _manim_config
        w = _manim_config.frame_width if frame_width is None else frame_width
        h = _manim_config.frame_height if frame_height is None else frame_height
        return float(w), float(h)
    except Exception:
        w = _DEFAULT_FRAME_WIDTH if frame_width is None else frame_width
        h = _DEFAULT_FRAME_HEIGHT if frame_height is None else frame_height
        return float(w), float(h)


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


def wcag_ok(fg: str, bg: str, large: bool = False) -> bool:
    """Return True if (fg, bg) meets WCAG 2.2 AA (4.5:1 normal text, 3.0:1 large/UI)."""
    return contrast_ratio(fg, bg) >= (WCAG_AA_LARGE if large else WCAG_AA_NORMAL)


INDIGO = "#4B0082"
DARK_INDIGO = "#12002B"
HEADLINE_MAX_WIDTH = 10.4
MIN_FONT_SIZE = 38
SMPTE_SAFE_RATIO = 0.80
SAFE_X_DEFAULT = round((_DEFAULT_FRAME_WIDTH / 2.0) * SMPTE_SAFE_RATIO, 2)  # 5.69
SAFE_CONTENT_WIDTH = round(2.0 * SAFE_X_DEFAULT, 2)                         # 11.38 (80% of 14.222)
SIDE_MARGIN = round((_DEFAULT_FRAME_WIDTH / 2.0) - SAFE_X_DEFAULT, 2)       # 1.42 (~10% each side)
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
    min_font_step=4,
    min_heading_step=6,
    min_metric_step=8,
    hero_compact_ratio=1.50,
)


def enforce_typography_hierarchy(
    primary_size: int | float,
    secondary_size: int | float,
    *,
    min_step: int = SCALE_HIERARCHY.min_font_step,
    floor: int = MIN_FONT_SIZE,
) -> tuple[int, int]:
    """Guarantee strict Primary > Secondary typography scale while respecting `floor` (38pt).

    Primary words / headings / hero metrics are ALWAYS strictly larger than secondary words /
    subtitles / captions / sublabels by at least `min_step` points — never smaller or equal.
    """
    step = max(2, int(min_step))
    fl = max(1, int(floor))
    raw_pri = int(round(float(primary_size)))
    raw_sec = int(round(float(secondary_size)))
    pri_pt = max(fl, raw_pri)
    sec_pt = max(fl, raw_sec)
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
    """Pick the candidate text colour with the highest WCAG contrast ratio on bg_hex."""
    return max(candidates, key=lambda fg: contrast_ratio(fg, bg_hex))


def ensure_contrast(
    fg_hex: str,
    bg_hex: str,
    large: bool = False,
    fallbacks: tuple[str, ...] = ("#FFFFFF", "#FFF7E6", "#0B0120"),
) -> str:
    """Return fg_hex if it satisfies WCAG 2.2 AA on bg_hex (4.5:1 normal, 3.0:1 large),
    otherwise return the highest-contrast fallback colour."""
    if wcag_ok(fg_hex, bg_hex, large=large):
        return fg_hex
    return best_text_color(bg_hex, candidates=(fg_hex, *fallbacks))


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
    DIAL_FACE="#150833",
    TRACK_DARK="#2A1254",
    BODY_DARK="#220C48",
    SHADOW="#0B0120",
    INDIGO_SOFT="#5A4A8A",
    TRACK="#8B7AA8",       # chart/gauge tracks & inactive rails (>= 3.0:1 SC 1.4.11 on BG/SURFACE/INDIGO)
    BORDER="#9E8CC0",      # card/badge/panel borders & dividers (>= 3.0:1 SC 1.4.11 on BG/SURFACE/INDIGO)
    # Typography & light neutrals
    TEXT="#FFFFFF",
    TEXT_MUTED="#CFC6E6",
    TEXT_SOFT="#D9D0F2",
    TEXT_LAVENDER="#E6DEFF",
    MUTED="#9A92C4",
    CREAM="#FFF7E6",
    PAPER="#F6E8C8",
    SAND="#D8C9A3",
    BRONZE="#8A7648",
    INK="#12002B",
    # Semantic accents (Okabe-Ito tuned for WCAG 2.2 AA)
    ACCENT="#56B4E9",
    SKY_LIGHT="#7DD3FC",
    WARN="#E69F00",
    GOLD="#F0B429",
    GOLD_LIGHT="#FFD166",
    GOLD_DEEP="#8A5A00",
    AMBER_DARK="#3A2A12",
    GOOD="#00B383",        # Okabe-Ito bluish green (tuned for >= 4.5:1 WCAG AA on BG, SURFACE & INDIGO)
    GREEN="#4ADE80",
    TEAL="#2DD4BF",
    TEAL_LIGHT="#7CF7E3",
    TEAL_DEEP="#0B4F4A",
    BAD="#F27B29",         # Okabe-Ito vermillion (tuned for >= 4.5:1 WCAG AA on BG, SURFACE & INDIGO)
    CORAL="#FB7185",
    CORAL_LIGHT="#FFB3C6",
    CRIMSON_DARK="#240618",
    DANGER="#C82333",        # WCAG 2.2 AA danger surface (>= 4.5:1 with TEXT & CREAM)
    DANGER_LIGHT="#FF7080",  # WCAG 2.2 AA danger foreground on BG, SURFACE & INDIGO (>= 4.5:1)
    RED_ACCENT="#FF8585",    # WCAG 2.2 AA danger accent on BG, SURFACE & SURFACE_ELEVATED (>= 5.9:1)
    DANGER_FILL="#C62828",   # WCAG 2.2 AA danger fill (>= 4.5:1 for TEXT/CREAM on top; >= 3.0:1 UI on BG/SURFACE)
    DANGER_DEEP="#922A2A",
    VIOLET="#A78BFA",
    CLAY="#D08C60",
    NAVY_DEEP="#0D1B2E",
    SLATE="#46506B",
    SLATE_LIGHT="#8FA3C8",
    DATA=["#E69F00", "#56B4E9", "#00B383", "#F0E442", "#4AA3FF", "#F27B29", "#DB89B8"],
)

UI_COLOR_FALLBACKS: tuple[str, ...] = (
    C.GOLD, C.BORDER, C.TRACK, C.SLATE_LIGHT, C.CREAM, C.INK,
)
TEXT_COLOR_FALLBACKS: tuple[str, ...] = (C.TEXT, C.CREAM, C.SHADOW)


def ui_color(
    color: str,
    bg: str = C.BG,
    *,
    fallbacks: tuple[str, ...] = UI_COLOR_FALLBACKS,
) -> str:
    """Ensure a non-text UI/badge/track colour meets WCAG 2.2 AA SC 1.4.11 (>= 3.0:1) on bg."""
    return ensure_contrast(color, bg, large=True, fallbacks=fallbacks)


def text_color(
    color: str,
    bg: str = C.BG,
    large: bool = False,
    *,
    fallbacks: tuple[str, ...] = TEXT_COLOR_FALLBACKS,
) -> str:
    """Ensure a text colour meets WCAG 2.2 AA SC 1.4.3 (>= 4.5:1 normal, >= 3.0:1 large) on bg."""
    return ensure_contrast(color, bg, large=large, fallbacks=fallbacks)


def safe_ui_opacity(fg_hex: str, bg_hex: str, opacity: float) -> float:
    """Return an opacity in [opacity, 1.0] guaranteeing >= 3.0:1 composited SC 1.4.11 contrast."""
    op = max(0.0, min(1.0, float(opacity)))
    if contrast_ratio(alpha_composite_hex(fg_hex, bg_hex, op), bg_hex) >= WCAG_AA_LARGE:
        return op
    for step in range(int(math.ceil(op * 20)), 21):
        cand = step / 20.0
        if contrast_ratio(alpha_composite_hex(fg_hex, bg_hex, cand), bg_hex) >= WCAG_AA_LARGE:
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

# Non-text graphical UI objects: chart tracks & borders across BG, SURFACE, INDIGO (>= 3.0:1 SC 1.4.11)
UI_PAIRS = (
    ("TRACK", "BG", True),
    ("TRACK", "SURFACE", True),
    ("TRACK", "INDIGO", True),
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


SIZE = SimpleNamespace(
    hero_kpi=120,
    stat=96,
    display=72,
    headline=58,
    h1=52,
    subhead=46,
    card_title=46,
    h2=42,
    body=38,
    caption=38,
    footnote=38,
    minimum=MIN_FONT_SIZE,
)
TYPOGRAPHY_TIERS = SimpleNamespace(
    hero_kpi=SIZE.hero_kpi,
    stat=SIZE.stat,
    display=SIZE.display,
    headline=SIZE.headline,
    subhead=SIZE.subhead,
    card_title=SIZE.card_title,
    body=SIZE.body,
    footnote=SIZE.footnote,
)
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
MOBILE_CAPTION_FLOOR_Y = -2.55
SMPTE_SAFE_MAX_X = 5.8
SMPTE_SAFE_MAX_Y = 3.3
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


def size(frame_width=None, frame_height=None):
    """Type scale for the 16:9 landscape frame."""
    _get_frame_dimensions(frame_width, frame_height)
    return SIZE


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
TITLE_SAFE, ACTION_SAFE = 0.80, 0.93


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

