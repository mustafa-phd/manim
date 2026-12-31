"""Consolidated channel branding SVG compiler, sRGB PNG master exporter & QC gate.

Headless-safe single module (never imports ``manim`` at module import time) that:
1. Parametrically compiles ``assets/brand/banner_youtube.svg`` (2560x1440),
   ``assets/brand/banner_facebook.svg`` (1640x924), ``assets/brand/logo_final.svg``
   (1080x1080), and ``assets/brand/logo_nobg.svg`` (1080x1080) cleanly from scratch
   using canonical design tokens from ``components/tokens.py`` and HarfBuzz-shaped
   RTL Noto Kufi Arabic ``<path>`` outlines (zero live ``<text>`` or ``font-family``).
2. Sanitizes every SVG via ``components.icons.sanitize_svg_markup`` and deterministically
   exports ITU-R BT.709 sRGB ICC-profile-embedded PNG masters in ``assets/brand/``:
   - ``logo_avatar_1080.png`` (1080x1080)
   - ``banner_youtube.png`` (2560x1440)
   - ``banner_facebook.png`` (1640x924)
   - ``logo_nobg.png`` (1080x1080 transparent RGBA)
3. Runs a 7-dimension ``--qc`` gate validating deliverables & sRGB ICC profiles,
   SVG hygiene & zero unused ``<defs>``, font portability, standard Arabic letters,
   multi-device safe zones, dual WCAG 2.2 + APCA contrast (including dark UI
   backgrounds ``#0F0F0F`` and ``#18191A``), and downscale stroke/sharpness legibility.
"""
from __future__ import annotations

import argparse
import importlib.util
import io
import json
import math
import random
import re
import shutil
import site
import struct
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    site.addsitedir(str(Path(__file__).resolve().parent.parent))

from components.arabic import _inspect_sfnt_weight, resolve_kufi_font_path
from components.icons import sanitize_svg_markup
from pipeline.common import (
    PNG_CICP_SRGB_PAYLOAD,
    _atomic_write_text,
    inject_png_cicp,
    rasterize_svg,
    read_png_cicp,
    run_subprocess,
)
from components.tokens import (
    APCA_LC_BODY,
    APCA_LC_FLUENT_BODY,
    APCA_LC_LARGE,
    WCAG_AA_LARGE,
    WCAG_AA_NORMAL,
    C,
    apca_contrast,
    contrast_ratio,
    safe_open_image,
)

BRAND_REPO_ROOT = Path(__file__).resolve().parent.parent
BRAND_ASSETS_DIR = BRAND_REPO_ROOT / "assets" / "brand"

# Canonical channel copy (strictly standard Arabic letters only; pure-tech sections, NO banner description)
BRAND_CHANNEL_TITLE_AR = "الفرقدي العراقي"
BRAND_LEGACY_TAGLINE_AR = "تحليل بصري معمّق للتحول الرقمي في العراق"
BRAND_PILLARS_AR: tuple[str, ...] = ("الخدمات الرقمية", "الدفع الإلكتروني", "المنصات")
BRAND_PILLARS_LABEL_AR = " • ".join(BRAND_PILLARS_AR)
BRAND_LEGACY_SCHEDULE_TEXT_AR = "فيديو جديد: الثلاثاء والسبت"
BRAND_FORBIDDEN_BANNER_TOPICS_AR: tuple[str, ...] = ("تحليل", "اقتصاد")

# Forbidden non-standard Arabic letters and disallowed transliteration
BRAND_FORBIDDEN_ARABIC_CHARS = ("پ", "چ", "گ", "ژ", "ڤ")
BRAND_FORBIDDEN_SUBSTRINGS = ("غوغل",)

# Dark & Light UI feed backgrounds for avatar perimeter contrast verification
YOUTUBE_DARK_UI_BG = "#0F0F0F"
FACEBOOK_DARK_UI_BG = "#18191A"
LIGHT_UI_BG = "#FFFFFF"

# Canonical brand palette tokens (100% solid flat colors; zero gradients/glow)
# Deep Indigo canvas + 100% solid pure blue (#0000FF) 5-pointed star + canonical Lavender-Violet (#C6B4FC) orbital ring
BRAND_COLOR_BG_CORE = C.BG                   # #12002B (full-canvas deep indigo)
BRAND_COLOR_WALL_BG = C.SURFACE_DEEP         # #160836 (flat 2D architectural safe-zone band)
BRAND_COLOR_SURFACE = C.SURFACE              # #241047 (flat 2D architectural planes & coordinate grid)
BRAND_COLOR_INDIGO = C.INDIGO                # #4B0082 (canonical primary royal indigo)
BRAND_COLOR_BORDER = C.BORDER                # #B5A6D4 (crisp banner horizontal rules)
BRAND_COLOR_AVATAR_BG = C.BG                 # #12002B (WCAG 19.80:1, APCA 105.4 on #FFFFFF)
BRAND_COLOR_GOLD = C.GOLD                    # #F0B429 (architectural divider & accents; WCAG 10.62:1, APCA 67.1 on #12002B)
BRAND_COLOR_GOLD_LIGHT = C.GOLD_LIGHT        # #FFD166 (pure-tech pillars & satellite; WCAG 13.73:1, APCA 81.9 on #12002B)
BRAND_COLOR_VIOLET = C.VIOLET                # #C6B4FC (canonical orbital ring & accents; WCAG 10.69:1, APCA 67.2 on #12002B)
BRAND_COLOR_STAR_BLUE = "#0000FF"            # User-mandated 100% solid pure blue 5-pointed star (exact #0000FF, NOT sky-blue #4DA6FF)
BRAND_COLOR_STAR_OUTER = C.CREAM             # #FFF7E6 (warm cream star glint; WCAG 18.57:1, APCA 102.5 on #12002B)
BRAND_COLOR_PAPER = C.PAPER                  # #F6E8C8 (warm archival paper bridge tone)
BRAND_COLOR_SAND = C.SAND                    # #D8C9A3 (warm sandstone bridge tone)
BRAND_COLOR_ORBIT_RING = C.VIOLET            # #C6B4FC (canonical lavender-violet ring kept as-is)
BRAND_COLOR_STAR_STROKE = BRAND_COLOR_VIOLET # #C6B4FC (canonical secondary-color border/stroke on 5-pointed star)
BRAND_COLOR_SATELLITE = C.GOLD_LIGHT         # #FFD166 (canonical gold companion orbital node)
BRAND_COLOR_SATELLITE_GLINT = BRAND_COLOR_STAR_BLUE  # #0000FF (user-mandated pure blue 5-point star inside orbital ring circle; WCAG 5.96:1, APCA 62.49 on #FFD166)
BRAND_COLOR_HERO_TEXT = "#F5F2FF"            # WCAG 16.96:1, APCA 99.6 on #160836
BRAND_COLOR_PILLARS = BRAND_COLOR_GOLD_LIGHT # #FFD166 (WCAG 12.98:1, APCA 81.5 on #160836)
BRAND_COLOR_PILLAR_DOT = BRAND_COLOR_VIOLET  # #C6B4FC (high-contrast lavender-violet circular dot • separator; WCAG 10.10:1, APCA 66.87 on #160836)

# Disallowed off-palette green/teal/sky-blue hex colors (exact pure blue #0000FF is explicitly required for the 5-pointed star)
BRAND_FORBIDDEN_OFF_PALETTE_HEX: tuple[str, ...] = (
    "#4ADE80",
    "#2DD4BF",
    "#63D1B3",
    "#4DA6FF",
)

# W3C PNG Third Edition cICP chunk payload: BT.709 primaries (1), sRGB transfer (13), RGB matrix (0), full range (1)
BRAND_PNG_CICP_SRGB: bytes = PNG_CICP_SRGB_PAYLOAD

# Mobile 360px viewport legibility floor
MOBILE_VIEWPORT_WIDTH_PX = 360.0
MOBILE_MIN_GLYPH_HEIGHT_PX = 12.0

# Safe-zone bounds
YT_CANVAS = (2560, 1440)
YT_MOBILE_SAFE = (507.0, 508.5, 2053.0, 931.5)   # 1546x423 centered
YT_TV_SAFE = (256.0, 144.0, 2304.0, 1296.0)      # 10% EBU R95 / SMPTE ST 2046-1

FB_CANVAS = (1640, 924)
FB_SAFE = (180.0, 150.0, 1460.0, 774.0)

# Banner safe-zone horizontal breathing-room & left-right balance guards
BANNER_SAFE_MIN_HORIZONTAL_INSET_PCT = 2.0
BANNER_SAFE_MAX_HORIZONTAL_ASYMMETRY_PCT = 1.5
# Hero title «الفرقدي العراقي» minimum width/height ratio guard against Regular-weight degradation
# (Regular=5.94, Bold=6.44, ExtraBold=6.61, Black=6.77 — scale-invariant across 98px FB & 114px YT)
BANNER_HERO_TITLE_MIN_WIDTH_HEIGHT_RATIO = 6.35
# Editorial pillars «الخدمات الرقمية • الدفع الإلكتروني • المنصات» minimum Alif stem/height ratio guard
# against Regular-weight degradation (Regular=0.1435, Bold=0.1961 — scale-invariant across 37.5px FB & 44px YT)
BANNER_PILLARS_MIN_STEM_HEIGHT_RATIO = 0.175
# Editorial pillars cross-pillar Alif baseline drift, .pillarDot optical centering & horizontal clearance guards
BANNER_PILLARS_MAX_BASELINE_DRIFT_PX = 0.5
BANNER_PILLARS_MAX_DOT_OFFSET_PX = 2.0
BANNER_PILLARS_MIN_DOT_CLEARANCE_PX = 12.0

AVATAR_CANVAS = (1080, 1080)
AVATAR_RADIUS = 540.0
AVATAR_MAX_RADIAL_OCCUPANCY_PCT = 85.0
AVATAR_MAX_VERTICAL_OFFSET_PCT = 3.0
AVATAR_MIN_STROKE_PX = 30.0
AVATAR_STAR_STROKE_WIDTH = 32.0  # Drawn with paint-order="stroke fill" (16px crisp outer border around full-size blue star)
AVATAR_ORBIT_STROKE_WIDTH = 36.0  # Shared stroke width for both #orbitBack and #orbitFront (eliminates step notch at joins)

# Canonical ascending orbital trajectory for the channel emblem (shared with components/layout.py)
AVATAR_ORBIT_CX = 540.0
AVATAR_ORBIT_CY = 540.0
AVATAR_ORBIT_RX = 408.0
AVATAR_ORBIT_RY = 148.0
AVATAR_ORBIT_ROT_DEG = -24.0
AVATAR_ORBIT_START_THETA_DEG = 26.0

BRAND_PNG_SPECS: tuple[tuple[str, str, int, int, bool], ...] = (
    ("logo_final.svg", "logo_avatar_1080.png", 1080, 1080, False),
    ("banner_youtube.svg", "banner_youtube.png", 2560, 1440, False),
    ("banner_facebook.svg", "banner_facebook.png", 1640, 924, False),
    ("logo_nobg.svg", "logo_nobg.png", 1080, 1080, True),
)

BRAND_SVG_FILES: tuple[str, ...] = (
    "logo_final.svg",
    "logo_nobg.svg",
    "banner_youtube.svg",
    "banner_facebook.svg",
)

# YouTube Studio upload byte-size caps (enforced during branding QC)
YOUTUBE_BANNER_MAX_BYTES = 6 * 1024 * 1024  # 6 MB YouTube Studio channel banner cap
YOUTUBE_AVATAR_MAX_BYTES = 4 * 1024 * 1024  # 4 MB YouTube Studio channel avatar cap
BRAND_PNG_MAX_BYTES: dict[str, int] = {
    "banner_youtube.png": YOUTUBE_BANNER_MAX_BYTES,
    "logo_avatar_1080.png": YOUTUBE_AVATAR_MAX_BYTES,
}

BRAND_SUBPROCESS_TIMEOUT = 60

# ---------------------------------------------------------------------------
# 1. Arabic Font Resolution & HarfBuzz RTL Path Outlining
# ---------------------------------------------------------------------------

_KUFI_WEIGHT_WGHT_AXIS: dict[str, int] = {
    "black": 900,
    "extrabold": 800,
    "bold": 700,
    "semibold": 600,
    "medium": 500,
    "regular": 400,
}


def _brand_find_kufi_font(weight: str) -> Path:
    """Locate Noto Kufi Arabic TTF font for the requested weight via portable cross-platform resolution."""
    weight_norm = weight.strip().lower()
    if weight_norm not in _KUFI_WEIGHT_WGHT_AXIS:
        raise ValueError(f"Unsupported Noto Kufi Arabic weight: {weight!r}")
    cap = {
        "black": "Black",
        "extrabold": "ExtraBold",
        "bold": "Bold",
        "semibold": "SemiBold",
        "medium": "Medium",
        "regular": "Regular",
    }[weight_norm]
    font_path = Path(resolve_kufi_font_path(cap))
    if weight_norm in ("black", "extrabold", "bold"):
        us_weight, is_var = _inspect_sfnt_weight(font_path)
        if not is_var and us_weight is not None and us_weight < 700:
            raise ValueError(
                f"Resolved Noto Kufi Arabic font {font_path.name!r} has OS/2 usWeightClass={us_weight} < 700 "
                f"for requested weight {cap!r} (refusing to silently degrade to Regular)"
            )
    return font_path


def brand_shape_arabic_to_svg_paths(
    text: str,
    *,
    font_weight: str = "Black",
    font_size: float = 100.0,
    center_x: float = 0.0,
    center_y: float = 0.0,
    baseline_y: float | None = None,
) -> tuple[list[str], tuple[float, float, float, float]]:
    """Shape Arabic RTL text via HarfBuzz + fontTools into connected SVG ``<path>`` d strings.

    Returns ``(path_d_list, (x0, y0, x1, y1))`` centered optically on ``(center_x, center_y)``,
    or aligned to typographic baseline ``baseline_y`` when ``baseline_y`` is provided.
    """
    import uharfbuzz as hb
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.ttLib import TTFont

    weight_norm = font_weight.strip().lower()
    target_wght = _KUFI_WEIGHT_WGHT_AXIS.get(weight_norm)
    if target_wght is None:
        raise ValueError(f"Unsupported Noto Kufi Arabic weight: {font_weight!r}")

    font_path = _brand_find_kufi_font(font_weight)
    font_bytes = font_path.read_bytes()

    tt_font = TTFont(io.BytesIO(font_bytes))
    hb_blob = hb.Blob(font_bytes)
    hb_face = hb.Face(hb_blob)
    hb_font = hb.Font(hb_face)
    upem = hb_face.upem
    hb_font.scale = (upem, upem)

    if "fvar" in tt_font:
        wght_axis = next((ax for ax in tt_font["fvar"].axes if ax.axisTag == "wght"), None)
        if wght_axis is not None:
            if weight_norm in ("black", "extrabold", "bold") and wght_axis.maxValue < 700:
                raise ValueError(
                    f"Variable font {font_path.name!r} max wght={wght_axis.maxValue} < 700 "
                    f"for requested weight {font_weight!r}"
                )
            clamped_wght = max(float(wght_axis.minValue), min(float(wght_axis.maxValue), float(target_wght)))
            hb_font.set_variations({"wght": clamped_wght})
            from fontTools.varLib.instancer import instantiateVariableFont

            tt_font = instantiateVariableFont(tt_font, {"wght": clamped_wght}, inplace=False)
    elif weight_norm in ("black", "extrabold", "bold") and "OS/2" in tt_font:
        us_weight = int(tt_font["OS/2"].usWeightClass)
        if us_weight < 700:
            raise ValueError(
                f"Static font {font_path.name!r} has OS/2 usWeightClass={us_weight} < 700 "
                f"for requested weight {font_weight!r} (refusing to render thin hero/bold text)"
            )

    buf = hb.Buffer()
    buf.add_str(text)
    buf.direction = "rtl"
    buf.script = "Arab"
    buf.language = "ar"
    hb.shape(hb_font, buf)

    glyph_set = tt_font.getGlyphSet()
    scale = float(font_size) / float(upem)

    # First pass: compute exact combined bounding box in scaled SVG coordinates
    cursor_x = 0.0
    cursor_y = 0.0
    raw_items: list[tuple[str | None, float, float, float]] = []
    min_x = float("inf")
    min_y = float("inf")
    max_x = float("-inf")
    max_y = float("-inf")

    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        gx = (cursor_x + pos.x_offset) * scale
        gy = -(cursor_y + pos.y_offset) * scale
        if info.codepoint == 0:
            src_ch = text[info.cluster] if 0 <= info.cluster < len(text) else ""
            if src_ch == ":":
                # NotoKufiArabic omits ASCII ':'; synthesize a crisp geometric Kufi colon
                adv = max(pos.x_advance * scale, font_size * 0.28)
                dot_s = font_size * 0.145
                cx_dot = gx + adv * 0.50
                top_y = gy - font_size * 0.48
                bot_y = gy - font_size * 0.14
                min_x = min(min_x, cx_dot - dot_s / 2.0)
                max_x = max(max_x, cx_dot + dot_s / 2.0)
                min_y = min(min_y, top_y - dot_s / 2.0)
                max_y = max(max_y, bot_y + dot_s / 2.0)
                raw_items.append((None, cx_dot, top_y, dot_s))
                raw_items.append((None, cx_dot, bot_y, dot_s))
                cursor_x += max(pos.x_advance, upem * 0.28)
                cursor_y += pos.y_advance
                continue
            raise ValueError(f"Missing glyph (.notdef) for character {src_ch!r} in {font_path.name}")

        gname = tt_font.getGlyphName(info.codepoint)
        bpen = BoundsPen(glyph_set)
        tpen = TransformPen(bpen, (scale, 0.0, 0.0, -scale, gx, gy))
        glyph_set[gname].draw(tpen)
        if bpen.bounds is not None:
            bx0, by0, bx1, by1 = bpen.bounds
            min_x = min(min_x, bx0)
            min_y = min(min_y, by0)
            max_x = max(max_x, bx1)
            max_y = max(max_y, by1)
            raw_items.append((gname, gx, gy, 0.0))
        cursor_x += pos.x_advance
        cursor_y += pos.y_advance

    if not raw_items or not math.isfinite(min_x):
        empty_y = float(baseline_y) if baseline_y is not None else center_y
        return [], (center_x, empty_y, center_x, empty_y)

    raw_cx = (min_x + max_x) / 2.0
    raw_cy = (min_y + max_y) / 2.0
    dx = center_x - raw_cx
    dy = float(baseline_y) if baseline_y is not None else (center_y - raw_cy)

    paths: list[str] = []
    for gname, gx, gy, dot_s in raw_items:
        if gname is None:
            half = dot_s / 2.0
            x0, y0 = gx + dx - half, gy + dy - half
            x1, y1 = gx + dx + half, gy + dy + half
            paths.append(f"M {x0:.2f} {y0:.2f} L {x1:.2f} {y0:.2f} L {x1:.2f} {y1:.2f} L {x0:.2f} {y1:.2f} Z")
            continue
        spen = SVGPathPen(glyph_set, ntos=lambda v: f"{v:.2f}")
        tpen = TransformPen(spen, (scale, 0.0, 0.0, -scale, gx + dx, gy + dy))
        glyph_set[gname].draw(tpen)
        d = spen.getCommands().strip()
        if d:
            paths.append(d)

    bbox = (
        round(min_x + dx, 2),
        round(min_y + dy, 2),
        round(max_x + dx, 2),
        round(max_y + dy, 2),
    )
    return paths, bbox


def _brand_render_outlined_text_group(
    text: str,
    *,
    group_id: str,
    fill: str,
    font_weight: str,
    font_size: float,
    center_x: float,
    center_y: float,
    aria_hidden: bool = False,
    indent: str = "    ",
) -> tuple[str, tuple[float, float, float, float]]:
    """Render HarfBuzz-shaped Arabic text into an accessible ``<g>`` of ``<path>`` nodes."""
    paths, bbox = brand_shape_arabic_to_svg_paths(
        text,
        font_weight=font_weight,
        font_size=font_size,
        center_x=center_x,
        center_y=center_y,
    )
    x0, y0, x1, y1 = bbox
    attrs = [
        f'id="{group_id}"',
        f'fill="{fill}"',
        f'data-bbox="{x0:.2f},{y0:.2f},{x1:.2f},{y1:.2f}"',
    ]
    if aria_hidden:
        attrs.append('aria-hidden="true"')
    else:
        attrs.append('role="group"')
        attrs.append(f'aria-label="{text}"')
    lines = [f'{indent}<g {" ".join(attrs)}>']
    for d in paths:
        lines.append(f'{indent}  <path d="{d}" />')
    lines.append(f"{indent}</g>")
    return "\n".join(lines), bbox


# ---------------------------------------------------------------------------
# 2. Parametric Avatar Compiler (logo_final.svg & logo_nobg.svg)
# ---------------------------------------------------------------------------

def _brand_orbit_point(cx: float, cy: float, rx: float, ry: float, rot_deg: float, theta_deg: float) -> tuple[float, float]:
    """Return (x, y) on a rotated ellipse at parametric angle ``theta_deg``."""
    rot = math.radians(rot_deg)
    th = math.radians(theta_deg)
    ex = rx * math.cos(th)
    ey = ry * math.sin(th)
    x = cx + ex * math.cos(rot) - ey * math.sin(rot)
    y = cy + ex * math.sin(rot) + ey * math.cos(rot)
    return round(x, 2), round(y, 2)


AVATAR_ORBIT_START_X, AVATAR_ORBIT_START_Y = _brand_orbit_point(
    AVATAR_ORBIT_CX,
    AVATAR_ORBIT_CY,
    AVATAR_ORBIT_RX,
    AVATAR_ORBIT_RY,
    AVATAR_ORBIT_ROT_DEG,
    AVATAR_ORBIT_START_THETA_DEG,
)


def _pts_str(pts: list[tuple[float, float]]) -> str:
    """Format a sequence of 2D points for an SVG ``polygon`` points attribute."""
    return " ".join(f"{x:.2f},{y:.2f}" for x, y in pts)


def _five_point_star_points(
    cx: float,
    cy: float,
    *,
    r_outer: float,
    r_inner: float,
    start_deg: float = -90.0,
) -> str:
    """Return a crisp flat 2D 5-pointed star polygon (10 vertices) centered on ``(cx, cy)``."""
    pts: list[tuple[float, float]] = []
    for i in range(10):
        ang = math.radians(start_deg + i * 36.0)
        r = r_outer if i % 2 == 0 else r_inner
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    return _pts_str(pts)


def _brand_avatar_geometry_tokens() -> dict[str, Any]:
    """Compute pure 2D flat geometric 100% solid blue 5-pointed star & canonical violet orbital ring for 1080x1080."""
    cx, star_cy = 540.0, 562.0
    ocx, ocy = AVATAR_ORBIT_CX, AVATAR_ORBIT_CY
    rx, ry, rot_deg = AVATAR_ORBIT_RX, AVATAR_ORBIT_RY, AVATAR_ORBIT_ROT_DEG
    lx, ly = _brand_orbit_point(ocx, ocy, rx, ry, rot_deg, 180.0)
    rx_pt, ry_pt = _brand_orbit_point(ocx, ocy, rx, ry, rot_deg, 0.0)
    cut_start_x, cut_start_y = _brand_orbit_point(ocx, ocy, rx, ry, rot_deg, 8.0)
    cut_end_x, cut_end_y = _brand_orbit_point(ocx, ocy, rx, ry, rot_deg, 174.0)
    sx, sy = AVATAR_ORBIT_START_X, AVATAR_ORBIT_START_Y

    return {
        "rx": rx, "ry": ry, "rot_deg": rot_deg,
        "lx": lx, "ly": ly, "rx_pt": rx_pt, "ry_pt": ry_pt,
        "cut_start_x": cut_start_x, "cut_start_y": cut_start_y,
        "cut_end_x": cut_end_x, "cut_end_y": cut_end_y,
        "sx": sx, "sy": sy,
        "star_outer_pts": _five_point_star_points(cx, star_cy, r_outer=296.0, r_inner=118.0),
        "sat_star_pts": _five_point_star_points(0.0, 0.0, r_outer=24.0, r_inner=10.0),
    }


def brand_compile_avatar_svg(*, transparent: bool = False) -> str:
    """Compile pure 2D flat geometric solid blue 5-pointed star + canonical violet ring ``logo_final.svg`` / ``logo_nobg.svg``."""
    g = _brand_avatar_geometry_tokens()
    title_text = (
        "شعار قناة الفرقدي العراقي (خلفية شفافة)"
        if transparent
        else "شعار قناة الفرقدي العراقي"
    )
    desc_text = (
        "شعار الفرقدي العراقي بخلفية شفافة: نجمة خماسية هندسية مسطحة ثنائية الأبعاد زرقاء تماماً تحيط بها حلقة مدارية بنفسجية فاتحة."
        if transparent
        else "شعار الفرقدي العراقي: نجمة خماسية هندسية مسطحة ثنائية الأبعاد زرقاء تماماً تحيط بها حلقة مدارية بنفسجية فاتحة على خلفية نيلية داكنة مسطحة."
    )
    bg_layer = ""
    if not transparent:
        bg_layer = f"""
  <!-- 1. SOLID FLAT DEEP INDIGO BACKDROP (Zero Gradients, Zero Glow) -->
  <g id="flatBackdrop">
    <rect width="1080" height="1080" fill="{BRAND_COLOR_AVATAR_BG}" />
  </g>"""

    return f"""<svg
  xmlns="http://www.w3.org/2000/svg"
  viewBox="0 0 1080 1080"
  width="1080"
  height="1080"
  role="img"
  xml:lang="ar"
  lang="ar"
  aria-labelledby="logoTitle logoDesc"
>
  <title id="logoTitle">{title_text}</title>
  <desc id="logoDesc">{desc_text}</desc>

  <defs>
    <!-- True SVG Alpha Knockout Masks (zero opaque collar fills/strokes, zero gradients) -->
    <mask id="orbitKnockoutMask" maskUnits="userSpaceOnUse" x="0" y="0" width="1080" height="1080">
      <rect x="0" y="0" width="1080" height="1080" fill="#FFFFFF" />
      <path
        d="M {g['cut_start_x']:.2f} {g['cut_start_y']:.2f} A {g['rx']:.0f} {g['ry']:.0f} {g['rot_deg']:.0f} 0 1 {g['cut_end_x']:.2f} {g['cut_end_y']:.2f}"
        fill="none"
        stroke="#000000"
        stroke-width="64"
        stroke-linecap="round"
      />
    </mask>
    <mask id="satelliteKnockoutMask" maskUnits="userSpaceOnUse" x="0" y="0" width="1080" height="1080">
      <rect x="0" y="0" width="1080" height="1080" fill="#FFFFFF" />
      <circle cx="{g['sx']:.2f}" cy="{g['sy']:.2f}" r="58" fill="#000000" />
    </mask>
  </defs>{bg_layer}

  <!-- 2. CANONICAL LAVENDER-VIOLET 2D ORBIT RING: BACK ARC (Passes behind the 5-pointed star) -->
  <g id="orbitBack">
    <path
      d="M {g['lx']:.2f} {g['ly']:.2f} A {g['rx']:.0f} {g['ry']:.0f} {g['rot_deg']:.0f} 0 1 {g['rx_pt']:.2f} {g['ry_pt']:.2f}"
      fill="none"
      stroke="{BRAND_COLOR_ORBIT_RING}"
      stroke-width="{AVATAR_ORBIT_STROKE_WIDTH:.0f}"
      stroke-linecap="round"
    />
  </g>

  <!-- 3. ICONIC 5-POINTED STAR (100% Solid Pure 2D Flat Vivid Blue with Canonical Secondary-Color Border) -->
  <g id="emblemCore" mask="url(#orbitKnockoutMask)">
    <polygon
      id="fivePointStarOuter"
      points="{g['star_outer_pts']}"
      fill="{BRAND_COLOR_STAR_BLUE}"
      stroke="{BRAND_COLOR_STAR_STROKE}"
      stroke-width="{AVATAR_STAR_STROKE_WIDTH:.0f}"
      stroke-linejoin="round"
      paint-order="stroke fill"
    />
  </g>

  <!-- 4. CANONICAL LAVENDER-VIOLET 2D ORBIT RING: FRONT ARC (True alpha gap around companion node) -->
  <g id="orbitFront" mask="url(#satelliteKnockoutMask)">
    <path
      d="M {g['rx_pt']:.2f} {g['ry_pt']:.2f} A {g['rx']:.0f} {g['ry']:.0f} {g['rot_deg']:.0f} 0 1 {g['lx']:.2f} {g['ly']:.2f}"
      fill="none"
      stroke="{BRAND_COLOR_ORBIT_RING}"
      stroke-width="{AVATAR_ORBIT_STROKE_WIDTH:.0f}"
      stroke-linecap="round"
    />
  </g>

  <!-- 5. COMPANION ORBITAL NODE (Canonical Gold Light Sphere & Pure Blue 5-Point Star) -->
  <g id="satelliteNode" transform="translate({g['sx']:.2f}, {g['sy']:.2f})">
    <circle cx="0" cy="0" r="44" fill="{BRAND_COLOR_SATELLITE}" />
    <polygon id="satelliteStar" points="{g['sat_star_pts']}" fill="{BRAND_COLOR_SATELLITE_GLINT}" />
  </g>
</svg>
"""


# ---------------------------------------------------------------------------
# 3. Parametric Flat 2D Banner Compiler (banner_youtube.svg & banner_facebook.svg)
# ---------------------------------------------------------------------------

def _brand_compass_emblem_markup(
    cx: float,
    cy: float,
    scale: float,
    *,
    suffix: str,
) -> tuple[str, str, tuple[float, float, float, float]]:
    """Render the unified pure 2D flat 5-pointed star & completely blue ring emblem in native coordinates.

    Returns ``(mask_defs_xml, emblem_group_xml, (x0, y0, x1, y1))`` with zero gradients and zero glows.
    """
    def _tx(x: float) -> float:
        return round(cx + (x - 540.0) * scale, 2)

    def _ty(y: float) -> float:
        return round(cy + (y - 540.0) * scale, 2)

    ocx, ocy = AVATAR_ORBIT_CX, AVATAR_ORBIT_CY
    rx_raw, ry_raw, rot_deg = AVATAR_ORBIT_RX, AVATAR_ORBIT_RY, AVATAR_ORBIT_ROT_DEG
    rx = round(rx_raw * scale, 2)
    ry = round(ry_raw * scale, 2)
    lx, ly = _brand_orbit_point(ocx, ocy, rx_raw, ry_raw, rot_deg, 180.0)
    rx_pt, ry_pt = _brand_orbit_point(ocx, ocy, rx_raw, ry_raw, rot_deg, 0.0)
    cs_x, cs_y = _brand_orbit_point(ocx, ocy, rx_raw, ry_raw, rot_deg, 8.0)
    ce_x, ce_y = _brand_orbit_point(ocx, ocy, rx_raw, ry_raw, rot_deg, 174.0)
    sx_raw, sy_raw = AVATAR_ORBIT_START_X, AVATAR_ORBIT_START_Y

    sw_back = round(32.0 * scale, 2)
    sw_front = round(36.0 * scale, 2)
    sw_cut = round(64.0 * scale, 2)
    sw_star = round(AVATAR_STAR_STROKE_WIDTH * scale, 2)
    sat_r = round(44.0 * scale, 2)
    sat_cut_r = round(58.0 * scale, 2)

    bb_x0 = round(_tx(140.0), 2)
    bb_y0 = round(_ty(240.0), 2)
    bb_x1 = round(_tx(940.0), 2)
    bb_y1 = round(_ty(840.0), 2)
    bbox = (bb_x0, bb_y0, bb_x1, bb_y1)
    mask_pad = round(64.0 * scale, 2)
    mx0, my0 = round(bb_x0 - mask_pad, 2), round(bb_y0 - mask_pad, 2)
    mw, mh = round((bb_x1 - bb_x0) + 2.0 * mask_pad, 2), round((bb_y1 - bb_y0) + 2.0 * mask_pad, 2)

    star_cx, star_cy = _tx(540.0), _ty(562.0)
    star_outer = _five_point_star_points(star_cx, star_cy, r_outer=296.0 * scale, r_inner=118.0 * scale)
    sat_cx, sat_cy = _tx(sx_raw), _ty(sy_raw)
    sat_star = _five_point_star_points(sat_cx, sat_cy, r_outer=24.0 * scale, r_inner=10.0 * scale)

    mask_orbit_id = f"bannerOrbitKnockout{suffix}"
    mask_sat_id = f"bannerSatKnockout{suffix}"

    defs_xml = f"""    <mask id="{mask_orbit_id}" maskUnits="userSpaceOnUse" x="{mx0:.2f}" y="{my0:.2f}" width="{mw:.2f}" height="{mh:.2f}">
      <rect x="{mx0:.2f}" y="{my0:.2f}" width="{mw:.2f}" height="{mh:.2f}" fill="#FFFFFF" />
      <path
        d="M {_tx(cs_x):.2f} {_ty(cs_y):.2f} A {rx:.2f} {ry:.2f} {rot_deg:.0f} 0 1 {_tx(ce_x):.2f} {_ty(ce_y):.2f}"
        fill="none"
        stroke="#000000"
        stroke-width="{sw_cut:.2f}"
        stroke-linecap="round"
      />
    </mask>
    <mask id="{mask_sat_id}" maskUnits="userSpaceOnUse" x="{mx0:.2f}" y="{my0:.2f}" width="{mw:.2f}" height="{mh:.2f}">
      <rect x="{mx0:.2f}" y="{my0:.2f}" width="{mw:.2f}" height="{mh:.2f}" fill="#FFFFFF" />
      <circle cx="{sat_cx:.2f}" cy="{sat_cy:.2f}" r="{sat_cut_r:.2f}" fill="#000000" />
    </mask>"""

    emblem_xml = f"""    <g id="bannerEmblem" data-bbox="{bb_x0:.2f},{bb_y0:.2f},{bb_x1:.2f},{bb_y1:.2f}">
      <path
        d="M {_tx(lx):.2f} {_ty(ly):.2f} A {rx:.2f} {ry:.2f} {rot_deg:.0f} 0 1 {_tx(rx_pt):.2f} {_ty(ry_pt):.2f}"
        fill="none"
        stroke="{BRAND_COLOR_ORBIT_RING}"
        stroke-width="{sw_back:.2f}"
        stroke-linecap="round"
      />
      <g mask="url(#{mask_orbit_id})">
        <polygon
          points="{star_outer}"
          fill="{BRAND_COLOR_STAR_BLUE}"
          stroke="{BRAND_COLOR_STAR_STROKE}"
          stroke-width="{sw_star:.2f}"
          stroke-linejoin="round"
          paint-order="stroke fill"
        />
      </g>
      <g mask="url(#{mask_sat_id})">
        <path
          d="M {_tx(rx_pt):.2f} {_ty(ry_pt):.2f} A {rx:.2f} {ry:.2f} {rot_deg:.0f} 0 1 {_tx(lx):.2f} {_ty(ly):.2f}"
          fill="none"
          stroke="{BRAND_COLOR_ORBIT_RING}"
          stroke-width="{sw_front:.2f}"
          stroke-linecap="round"
        />
      </g>
      <circle cx="{sat_cx:.2f}" cy="{sat_cy:.2f}" r="{sat_r:.2f}" fill="{BRAND_COLOR_SATELLITE}" />
      <polygon points="{sat_star}" fill="{BRAND_COLOR_SATELLITE_GLINT}" />
    </g>"""

    return defs_xml, emblem_xml, bbox


def _brand_starfield_markup(width: int, height: int, band_y0: float, band_y1: float) -> str:
    """Generate deterministic flat 2D architectural coordinate grid & celestial nodes outside the band."""
    rng = random.Random(20260401 + width * 13 + height)
    grid_step = 80 if width >= 2000 else 64
    lines = ['    <g id="editorialGridAndNodes">']
    for x in range(grid_step, width, grid_step):
        lines.append(f'      <line x1="{x}" y1="0" x2="{x}" y2="{band_y0:.1f}" stroke="{BRAND_COLOR_SURFACE}" stroke-width="1" />')
        lines.append(f'      <line x1="{x}" y1="{band_y1:.1f}" x2="{x}" y2="{height}" stroke="{BRAND_COLOR_SURFACE}" stroke-width="1" />')
    for y in range(grid_step, int(band_y0), grid_step):
        lines.append(f'      <line x1="0" y1="{y}" x2="{width}" y2="{y}" stroke="{BRAND_COLOR_SURFACE}" stroke-width="1" />')
    for y in range(int(band_y1) + grid_step, height, grid_step):
        lines.append(f'      <line x1="0" y1="{y}" x2="{width}" y2="{y}" stroke="{BRAND_COLOR_SURFACE}" stroke-width="1" />')

    for idx in range(52):
        sx = round(rng.uniform(56.0, width - 56.0), 1)
        if idx % 2 == 0:
            sy = round(rng.uniform(28.0, max(44.0, band_y0 - 34.0)), 1)
        else:
            sy = round(rng.uniform(band_y1 + 34.0, max(band_y1 + 48.0, height - 28.0)), 1)
        r = round(rng.uniform(1.6, 3.2), 1)
        op = round(rng.uniform(0.22, 0.48), 2)
        col = BRAND_COLOR_VIOLET if idx % 4 == 0 else (BRAND_COLOR_GOLD if idx % 6 == 0 else BRAND_COLOR_STAR_OUTER)
        lines.append(f'      <circle cx="{sx}" cy="{sy}" r="{r:.1f}" fill="{col}" opacity="{op:.2f}" />')
    lines.append("    </g>")
    return "\n".join(lines)


def _brand_banner_tv_architecture_markup(cfg: dict[str, Any]) -> str:
    """Build flat 2D Swiss-editorial architectural planes, corner brackets, and telemetry traces for TV bleed."""
    w, h = float(cfg["width"]), float(cfg["height"])
    by0, by1 = float(cfg["band_y"]), float(cfg["band_y"] + cfg["band_h"])
    lines = ['  <!-- 1B. FLAT 2D SWISS-EDITORIAL ARCHITECTURAL PLANES & TELEMETRY (Zero Gradients) -->', '  <g id="tvArchitecture">']

    if by0 >= 140.0:
        plane_h = round(min(176.0, by0 * 0.42), 1)
        plane_w = round(w * 0.24, 1)
        diag = round(plane_h * 0.65, 1)
        tl_pts = _pts_str([(0.0, 0.0), (plane_w, 0.0), (plane_w - diag, plane_h), (0.0, plane_h)])
        br_pts = _pts_str([(w, h), (w - plane_w, h), (w - plane_w + diag, h - plane_h), (w, h - plane_h)])
        lines.append(f'    <polygon id="tvPlaneTopLeft" points="{tl_pts}" fill="{BRAND_COLOR_WALL_BG}" />')
        lines.append(f'    <polygon id="tvPlaneBotRight" points="{br_pts}" fill="{BRAND_COLOR_WALL_BG}" />')
        lines.append(f'    <polyline points="{plane_w:.1f},0.0 {plane_w - diag:.1f},{plane_h:.1f} 0.0,{plane_h:.1f}" fill="none" stroke="{BRAND_COLOR_GOLD}" stroke-width="2" opacity="0.45" />')
        lines.append(f'    <polyline points="{w - plane_w:.1f},{h:.1f} {w - plane_w + diag:.1f},{h - plane_h:.1f} {w:.1f},{h - plane_h:.1f}" fill="none" stroke="{BRAND_COLOR_VIOLET}" stroke-width="2" opacity="0.45" />')

    if by0 >= 200.0:
        m_x, m_y, arm = 256.0, 144.0, 44.0
        for bx, by, sx, sy, col in (
            (m_x, m_y, 1.0, 1.0, BRAND_COLOR_GOLD),
            (w - m_x, m_y, -1.0, 1.0, BRAND_COLOR_VIOLET),
            (m_x, h - m_y, 1.0, -1.0, BRAND_COLOR_VIOLET),
            (w - m_x, h - m_y, -1.0, -1.0, BRAND_COLOR_GOLD),
        ):
            lines.append(
                f'    <path d="M {bx + sx * arm:.1f} {by:.1f} H {bx:.1f} V {by + sy * arm:.1f}" '
                f'fill="none" stroke="{col}" stroke-width="3" opacity="0.55" />'
            )

        for idx, frac in enumerate((0.30, 0.62, 0.82)):
            ty = round(by0 * frac, 1)
            by = round(by1 + (h - by1) * (1.0 - frac), 1)
            span = round(w * (0.20 + idx * 0.09), 1)
            col = BRAND_COLOR_VIOLET if idx % 2 == 0 else BRAND_COLOR_GOLD
            op = 0.34 if idx == 0 else 0.24
            lines.append(f'    <path d="M 0 {ty} H {span} L {span + 28:.1f} {ty + 28:.1f} H {span + 140:.1f}" fill="none" stroke="{col}" stroke-width="2" opacity="{op:.2f}" />')
            lines.append(f'    <rect x="{span + 136:.1f}" y="{ty + 24:.1f}" width="8" height="8" fill="{col}" opacity="{op + 0.22:.2f}" />')
            lines.append(f'    <path d="M {w:.1f} {by} H {w - span:.1f} L {w - span - 28:.1f} {by - 28:.1f} H {w - span - 140:.1f}" fill="none" stroke="{col}" stroke-width="2" opacity="{op:.2f}" />')
            lines.append(f'    <rect x="{w - span - 144:.1f}" y="{by - 32:.1f}" width="8" height="8" fill="{col}" opacity="{op + 0.22:.2f}" />')

        tick_step = 64.0
        for tx in range(int(tick_step), int(w), int(tick_step)):
            th = 12.0 if tx % 256 == 0 else 6.0
            col = BRAND_COLOR_GOLD if tx % 256 == 0 else BRAND_COLOR_BORDER
            lines.append(f'    <line x1="{tx}" y1="{by0 - th:.1f}" x2="{tx}" y2="{by0:.1f}" stroke="{col}" stroke-width="2" opacity="0.34" />')
            lines.append(f'    <line x1="{tx}" y1="{by1:.1f}" x2="{tx}" y2="{by1 + th:.1f}" stroke="{col}" stroke-width="2" opacity="0.34" />')

    lines.append("  </g>")
    return "\n".join(lines)


def _brand_banner_desktop_wings_markup(cfg: dict[str, Any]) -> str:
    """Build cohesive flat 2D analytical data-horizon (left wing) & orbital-arc echoes (right wing)."""
    w = float(cfg["width"])
    by0, bh = float(cfg["band_y"]), float(cfg["band_h"])
    mid_y = by0 + bh / 2.0
    left_limit = float(cfg["wing_left_x1"])
    right_start = float(cfg["wing_right_x0"])
    ecx, ecy = float(cfg["emblem_cx"]), float(cfg["emblem_cy"])
    esc = float(cfg["emblem_scale"])
    lines = ['  <!-- 1C. DESKTOP / TABLET WINGS & FLAT 2D COMPASS RETICLE (Zero Gradients) -->', '  <g id="desktopWings">']

    ret_r = round(392.0 * esc, 1)
    ret_pts = _pts_str([(ecx, ecy - ret_r), (ecx + ret_r, ecy), (ecx, ecy + ret_r), (ecx - ret_r, ecy)])
    lines.append(f'    <polygon points="{ret_pts}" fill="none" stroke="{BRAND_COLOR_SURFACE}" stroke-width="3" />')
    lines.append(f'    <circle cx="{ecx:.1f}" cy="{ecy:.1f}" r="{ret_r * 0.92:.1f}" fill="none" stroke="{BRAND_COLOR_SURFACE}" stroke-width="2" />')

    if left_limit >= 140.0:
        bar_heights = (54.0, 92.0, 68.0, 128.0, 98.0, 152.0, 112.0)
        bar_w = max(14.0, min(24.0, (left_limit - 76.0) / (len(bar_heights) * 2.05)))
        gap = bar_w * 0.90
        base_y = by0 + bh - 52.0
        start_x = 34.0
        lines.append(f'    <line x1="24.0" y1="{base_y:.1f}" x2="{left_limit - 18.0:.1f}" y2="{base_y:.1f}" stroke="{BRAND_COLOR_SURFACE}" stroke-width="2" />')
        for idx, bar_h in enumerate(bar_heights):
            bx = start_x + idx * (bar_w + gap)
            if bx + bar_w > left_limit - 24.0:
                break
            col = BRAND_COLOR_GOLD if idx in (3, 5) else (BRAND_COLOR_VIOLET if idx % 2 == 1 else BRAND_COLOR_SURFACE)
            op = 0.42 if col != BRAND_COLOR_SURFACE else 0.95
            lines.append(f'    <rect x="{bx:.1f}" y="{base_y - bar_h:.1f}" width="{bar_w:.1f}" height="{bar_h:.1f}" fill="{col}" opacity="{op:.2f}" />')
            lines.append(f'    <rect x="{bx:.1f}" y="{base_y - bar_h - 10.0:.1f}" width="{bar_w:.1f}" height="4" fill="{BRAND_COLOR_GOLD if idx % 2 == 0 else BRAND_COLOR_VIOLET}" opacity="0.65" />')
        for idx, dy in enumerate((-124.0, -64.0, 12.0, 86.0)):
            ty = round(mid_y + dy, 1)
            tx = round(left_limit - 22.0 - (idx % 2) * 54.0, 1)
            col = BRAND_COLOR_VIOLET if idx % 2 == 0 else BRAND_COLOR_GOLD
            lines.append(f'    <line x1="0" y1="{ty}" x2="{tx}" y2="{ty}" stroke="{col}" stroke-width="2" opacity="0.28" />')
            lines.append(f'    <rect x="{tx - 4.0:.1f}" y="{ty - 4.0:.1f}" width="8" height="8" fill="{col}" opacity="0.58" />')

    wing_w = w - right_start
    if wing_w >= 140.0:
        max_arc_r = min(wing_w * 0.88, bh * 0.44)
        for idx, frac in enumerate((0.52, 0.76, 1.0)):
            r_arc = max_arc_r * frac
            col = BRAND_COLOR_GOLD if idx == 1 else BRAND_COLOR_VIOLET
            lines.append(
                f'    <path d="M {w:.1f} {mid_y - r_arc:.1f} '
                f'A {r_arc:.1f} {r_arc:.1f} 0 0 0 {w:.1f} {mid_y + r_arc:.1f}" '
                f'fill="none" stroke="{col}" stroke-width="2.2" opacity="{0.34 - idx * 0.06:.2f}" />'
            )
        for idx, dy in enumerate((-116.0, -40.0, 40.0, 116.0)):
            ty = round(mid_y + dy, 1)
            x0 = round(right_start + 32.0 + (idx % 2) * 46.0, 1)
            col = BRAND_COLOR_GOLD if idx in (1, 2) else BRAND_COLOR_VIOLET
            lines.append(f'    <path d="M {w:.1f} {ty} H {x0 + 24.0:.1f} L {x0:.1f} {ty - 14.0:.1f}" fill="none" stroke="{col}" stroke-width="2" opacity="0.32" />')
            lines.append(f'    <rect x="{x0 - 4.0:.1f}" y="{ty - 18.0:.1f}" width="8" height="8" fill="{col}" opacity="0.58" />')

    safe_x0 = YT_MOBILE_SAFE[0] if w >= 2000 else FB_SAFE[0]
    safe_x1 = YT_MOBILE_SAFE[2] if w >= 2000 else FB_SAFE[2]
    lines.append(f'    <rect x="{safe_x0:.1f}" y="{by0 + 4.0:.1f}" width="{safe_x1 - safe_x0:.1f}" height="3" fill="{BRAND_COLOR_GOLD}" />')
    lines.append(f'    <rect x="{safe_x0:.1f}" y="{by0 + bh - 7.0:.1f}" width="{safe_x1 - safe_x0:.1f}" height="3" fill="{BRAND_COLOR_GOLD}" />')
    lines.append("  </g>")
    return "\n".join(lines)


def _brand_banner_platform_spec(platform: str) -> dict[str, Any]:
    """Return parametric canvas, safe-zone band, RTL editorial typography (no description), and wing config."""
    plat = platform.strip().lower()
    if plat == "youtube":
        return {
            "width": YT_CANVAS[0], "height": YT_CANVAS[1], "suffix": "Yt",
            "title_id": "bannerTitle", "desc_id": "bannerDesc",
            "title_ar": "الفرقدي العراقي — بانر يوتيوب الرسمي",
            "desc_ar": (
                "بانر قناة الفرقدي العراقي بهوية هندسية مسطحة ثنائية الأبعاد بدون تدرجات: شعار النجمة الخماسية الزرقاء تماماً والحلقة البنفسجية "
                "يميناً وعنوان القناة والأقسام التكنولوجية مفصولة بدوائر يساراً ضمن مناطق أمان يوتيوب 2560×1440."
            ),
            "band_y": 508.5, "band_h": 423.0,
            "wing_left_x1": 492.0, "wing_right_x0": 2068.0,
            "emblem_cx": 1812.0, "emblem_cy": 720.0, "emblem_scale": 0.45,
            "divider_x": 1596.0, "divider_y0": 594.0, "divider_y1": 846.0,
            "text_right_edge": 1556.0,
            "hero_font_size": 114.0, "hero_cy": 670.0,
            "pillars_font_size": 44.0, "pillars_cy": 792.0,
            "pillar_sep_gap": 48.0,
            "star_main_cfg": (388.0, 268.0, 44.0, 18.0),
            "star_comp_cfg": (482.0, 218.0, 24.0, 10.0),
        }
    if plat == "facebook":
        return {
            "width": FB_CANVAS[0], "height": FB_CANVAS[1], "suffix": "Fb",
            "title_id": "fbCoverTitle", "desc_id": "fbCoverDesc",
            "title_ar": "الفرقدي العراقي — غلاف فيسبوك الرسمي",
            "desc_ar": (
                "غلاف فيسبوك لقناة الفرقدي العراقي بهوية هندسية مسطحة ثنائية الأبعاد بدون تدرجات: شعار النجمة الخماسية الزرقاء تماماً والحلقة البنفسجية "
                "يميناً وعنوان القناة والأقسام التكنولوجية مفصولة بدوائر يساراً بإحداثيات أصلية 1640×924."
            ),
            "band_y": 150.0, "band_h": 624.0,
            "wing_left_x1": 172.0, "wing_right_x0": 1468.0,
            "emblem_cx": 1272.0, "emblem_cy": 462.0, "emblem_scale": 0.35,
            "divider_x": 1108.0, "divider_y0": 342.0, "divider_y1": 582.0,
            "text_right_edge": 1076.0,
            "hero_font_size": 98.0, "hero_cy": 414.0,
            "pillars_font_size": 37.5, "pillars_cy": 524.0,
            "pillar_sep_gap": 42.0,
            "star_main_cfg": (254.0, 224.0, 30.0, 12.5),
            "star_comp_cfg": (322.0, 196.0, 17.0, 7.2),
        }
    raise ValueError(f"Unsupported banner platform: {platform!r}")


def _brand_render_right_aligned_text_group(
    text: str,
    *,
    group_id: str,
    fill: str,
    font_weight: str,
    font_size: float,
    right_edge: float,
    center_y: float,
    indent: str = "    ",
) -> tuple[str, tuple[float, float, float, float]]:
    """Shape and render Arabic RTL text strictly right-aligned to ``right_edge``."""
    _, raw_bb = brand_shape_arabic_to_svg_paths(
        text, font_weight=font_weight, font_size=font_size, center_x=0.0, center_y=0.0,
    )
    cx = right_edge - (raw_bb[2] - raw_bb[0]) / 2.0
    return _brand_render_outlined_text_group(
        text,
        group_id=group_id,
        fill=fill,
        font_weight=font_weight,
        font_size=font_size,
        center_x=cx,
        center_y=center_y,
        aria_hidden=False,
        indent=indent,
    )


def _brand_render_editorial_pillars_group(cfg: dict[str, Any]) -> str:
    """Render right-aligned boxless pure-tech Arabic pillars on one shared baseline with centered dots (•)."""
    font_size = float(cfg["pillars_font_size"])
    cy = float(cfg["pillars_cy"])
    sep_gap = float(cfg["pillar_sep_gap"])
    cursor_right = float(cfg["text_right_edge"])
    dot_r = round(max(6.0, font_size * 0.145), 2)

    # Pass 1: measure all pillar phrases at baseline_y=0.0 to share one typographic baseline and Alif midline
    raw_metrics: list[tuple[str, float, tuple[float, float, float, float]]] = []
    alif_mid_ys_at_zero: list[float] = []
    for pillar in BRAND_PILLARS_AR:
        raw_paths, raw_bb = brand_shape_arabic_to_svg_paths(
            pillar, font_weight="Bold", font_size=font_size, center_x=0.0, baseline_y=0.0,
        )
        raw_metrics.append((pillar, raw_bb[2] - raw_bb[0], raw_bb))
        for d in raw_paths:
            rect = _brand_parse_alif_rect(d)
            if rect is not None:
                alif_mid_ys_at_zero.append((rect[1] + rect[3]) / 2.0)

    combined_min_y = min(bb[1] for _, _, bb in raw_metrics)
    combined_max_y = max(bb[3] for _, _, bb in raw_metrics)
    shared_baseline_y = cy - (combined_min_y + combined_max_y) / 2.0
    if alif_mid_ys_at_zero:
        dot_cy = round(shared_baseline_y + sum(alif_mid_ys_at_zero) / len(alif_mid_ys_at_zero), 2)
    else:
        dot_cy = round(cy, 2)

    # Pass 2: render all pillars onto shared_baseline_y with .pillarDot centered on the Alif midpoint
    pillar_nodes: list[str] = []
    min_x, min_y, max_x, max_y = float("inf"), float("inf"), float("-inf"), float("-inf")
    for idx, (pillar, pw, _) in enumerate(raw_metrics):
        cx = cursor_right - pw / 2.0
        paths, bb = brand_shape_arabic_to_svg_paths(
            pillar, font_weight="Bold", font_size=font_size, center_x=cx, baseline_y=shared_baseline_y,
        )
        min_x, min_y = min(min_x, bb[0]), min(min_y, bb[1])
        max_x, max_y = max(max_x, bb[2]), max(max_y, bb[3])
        for d in paths:
            pillar_nodes.append(f'      <path d="{d}" />')
        if idx < len(raw_metrics) - 1:
            sep_x = bb[0] - sep_gap / 2.0
            pillar_nodes.append(
                f'      <circle class="pillarDot" cx="{sep_x:.2f}" cy="{dot_cy:.2f}" '
                f'r="{dot_r:.2f}" fill="{BRAND_COLOR_PILLAR_DOT}" />'
            )
            cursor_right = bb[0] - sep_gap

    bbox_attr = f"{min_x:.2f},{min_y:.2f},{max_x:.2f},{max_y:.2f}"
    header = (
        f'    <g id="editorialPillarsText" fill="{BRAND_COLOR_PILLARS}" '
        f'data-bbox="{bbox_attr}" role="group" aria-label="{BRAND_PILLARS_LABEL_AR}">'
    )
    return "\n".join([header, *pillar_nodes, "    </g>"])


def _brand_banner_typography_and_stars(cfg: dict[str, Any]) -> dict[str, Any]:
    """Build strictly right-aligned outlined Arabic typography (title + pure-tech pillars only) and 5-pointed guiding stars."""
    hero_main_svg, _ = _brand_render_right_aligned_text_group(
        BRAND_CHANNEL_TITLE_AR,
        group_id="heroTitleText",
        fill=BRAND_COLOR_HERO_TEXT,
        font_weight="Black",
        font_size=cfg["hero_font_size"],
        right_edge=cfg["text_right_edge"],
        center_y=cfg["hero_cy"],
        indent="    ",
    )
    pillars_svg = _brand_render_editorial_pillars_group(cfg)
    sm_x, sm_y, sm_ro, sm_ri = cfg["star_main_cfg"]
    sc_x, sc_y, sc_ro, sc_ri = cfg["star_comp_cfg"]
    return {
        "hero_main_svg": hero_main_svg,
        "pillars_svg": pillars_svg,
        "sm_x": sm_x, "sm_y": sm_y, "sc_x": sc_x, "sc_y": sc_y,
        "sm_bbox": f"{sm_x - sm_ro:.2f},{sm_y - sm_ro:.2f},{sm_x + sm_ro:.2f},{sm_y + sm_ro:.2f}",
        "sc_bbox": f"{sc_x - sc_ro:.2f},{sc_y - sc_ro:.2f},{sc_x + sc_ro:.2f},{sc_y + sc_ro:.2f}",
        "star_main_outer": _five_point_star_points(sm_x, sm_y, r_outer=sm_ro, r_inner=sm_ri),
        "star_main_core": _five_point_star_points(sm_x, sm_y, r_outer=sm_ro * 0.44, r_inner=sm_ri * 0.44),
        "star_comp_outer": _five_point_star_points(sc_x, sc_y, r_outer=sc_ro, r_inner=sc_ri),
        "star_comp_core": _five_point_star_points(sc_x, sc_y, r_outer=sc_ro * 0.44, r_inner=sc_ri * 0.44),
    }


def brand_compile_banner_svg(platform: str) -> str:
    """Parametrically compile pure 2D flat editorial ``banner_youtube.svg`` or ``banner_facebook.svg`` (zero gradients)."""
    cfg = _brand_banner_platform_spec(platform)
    width, height = cfg["width"], cfg["height"]
    band_y, band_h = cfg["band_y"], cfg["band_h"]
    emblem_defs_xml, emblem_group_xml, _ = _brand_compass_emblem_markup(
        cfg["emblem_cx"], cfg["emblem_cy"], cfg["emblem_scale"], suffix=cfg["suffix"],
    )
    parts = _brand_banner_typography_and_stars(cfg)
    starfield_svg = _brand_starfield_markup(width, height, band_y, band_y + band_h)
    tv_arch_svg = _brand_banner_tv_architecture_markup(cfg)
    wings_svg = _brand_banner_desktop_wings_markup(cfg)
    div_x, div_y0, div_y1 = cfg["divider_x"], cfg["divider_y0"], cfg["divider_y1"]
    div_top_cap = _five_point_star_points(div_x, div_y0 - 12.0, r_outer=7.0, r_inner=3.0)
    div_bot_cap = _five_point_star_points(div_x, div_y1 + 12.0, r_outer=7.0, r_inner=3.0)

    return f"""<svg
  xmlns="http://www.w3.org/2000/svg"
  viewBox="0 0 {width} {height}"
  width="{width}"
  height="{height}"
  role="img"
  xml:lang="ar"
  lang="ar"
  aria-labelledby="{cfg['title_id']} {cfg['desc_id']}"
>
  <title id="{cfg['title_id']}">{cfg['title_ar']}</title>
  <desc id="{cfg['desc_id']}">{cfg['desc_ar']}</desc>

  <defs>
{emblem_defs_xml}
  </defs>

  <!-- 1. PURE 2D SOLID FLAT ARCHITECTURAL CANVAS ({width} x {height}, Zero Gradients) -->
  <g id="bannerCanvas">
    <rect id="canvasBase" width="{width}" height="{height}" fill="{BRAND_COLOR_BG_CORE}" />
{starfield_svg}
    <rect id="bannerBand" x="0" y="{band_y:.1f}" width="{width}" height="{band_h:.1f}" fill="{BRAND_COLOR_WALL_BG}" />
    <rect id="bandRuleTop" x="0" y="{band_y:.1f}" width="{width}" height="4" fill="{BRAND_COLOR_BORDER}" />
    <rect id="bandRuleBottom" x="0" y="{band_y + band_h - 4.0:.1f}" width="{width}" height="4" fill="{BRAND_COLOR_BORDER}" />
  </g>

{tv_arch_svg}

{wings_svg}

  <!-- 2. GUIDING 5-POINTED STARS ("الفرقدان") INSIDE SAFE ZONE -->
  <g id="guidingStars">
    <line x1="{parts['sm_x']:.1f}" y1="{parts['sm_y']:.1f}" x2="{parts['sc_x']:.1f}" y2="{parts['sc_y']:.1f}" stroke="{BRAND_COLOR_ORBIT_RING}" stroke-width="2" opacity="0.45" />
    <g id="starMain" data-bbox="{parts['sm_bbox']}">
      <polygon points="{parts['star_main_outer']}" fill="{BRAND_COLOR_STAR_BLUE}" />
    </g>
    <g id="starCompanion" data-bbox="{parts['sc_bbox']}">
      <polygon points="{parts['star_comp_outer']}" fill="{BRAND_COLOR_ORBIT_RING}" />
      <polygon points="{parts['star_comp_core']}" fill="{BRAND_COLOR_STAR_OUTER}" />
    </g>
  </g>

  <!-- 3. BOXLESS RTL HERO COMPOSITION (Solid Blue 5-Pointed Star & Violet Ring Emblem RIGHT, Gold Divider, Title + Pure-Tech Pillars LEFT) -->
  <g id="bannerHero">
{emblem_group_xml}
    <polygon points="{div_top_cap}" fill="{BRAND_COLOR_GOLD_LIGHT}" />
    <rect
      id="rtlDivider"
      x="{div_x - 2.0:.1f}"
      y="{div_y0:.1f}"
      width="4"
      height="{div_y1 - div_y0:.1f}"
      fill="{BRAND_COLOR_GOLD}"
    />
    <polygon points="{div_bot_cap}" fill="{BRAND_COLOR_GOLD_LIGHT}" />
  </g>

  <!-- 4. OUTLINED ARABIC EDITORIAL TYPOGRAPHY (Hero Title + Pure-Tech Circle-Separated Pillars, NO Description) -->
  <g id="outlinedTypography">
{parts['hero_main_svg']}
{parts['pillars_svg']}
  </g>
</svg>
"""


def brand_compile_avatar_svgs(brand_dir: Path = BRAND_ASSETS_DIR) -> dict[str, Path]:
    """Deterministically compile ``logo_final.svg`` and ``logo_nobg.svg`` (zero font dependency)."""
    outputs = {
        "logo_final.svg": brand_compile_avatar_svg(transparent=False),
        "logo_nobg.svg": brand_compile_avatar_svg(transparent=True),
    }
    written: dict[str, Path] = {}
    for fname, svg_markup in outputs.items():
        sanitize_svg_markup(svg_markup, reject_dtd=True)
        dest = brand_dir / fname
        _atomic_write_text(dest, svg_markup)
        written[fname] = dest
    return written


def brand_compile_all_svgs(brand_dir: Path = BRAND_ASSETS_DIR) -> dict[str, Path]:
    """Compile all 4 canonical channel brand SVGs cleanly from scratch."""
    written = brand_compile_avatar_svgs(brand_dir)
    banner_outputs = {
        "banner_youtube.svg": brand_compile_banner_svg("youtube"),
        "banner_facebook.svg": brand_compile_banner_svg("facebook"),
    }
    for fname, svg_markup in banner_outputs.items():
        # Verify sanitizer accepts our generated SVG cleanly
        sanitize_svg_markup(svg_markup, reject_dtd=True)
        dest = brand_dir / fname
        _atomic_write_text(dest, svg_markup)
        written[fname] = dest
    return written


# ---------------------------------------------------------------------------
# 4. Deterministic sRGB ICC + W3C PNG Third Edition cICP Master Exporter
# ---------------------------------------------------------------------------

_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
_PNG_COLOR_TYPE_MODES: dict[int, str] = {0: "L", 2: "RGB", 3: "P", 4: "LA", 6: "RGBA"}


def _brand_has_pil() -> bool:
    """Return True when Pillow (``PIL``) is importable in the current Python environment."""
    if sys.modules.get("PIL", True) is None:
        return False
    try:
        return importlib.util.find_spec("PIL") is not None
    except (ImportError, ValueError):
        return False


def _brand_read_png_header_chunks(png_path: Path) -> dict[str, Any]:
    """Read PNG dimensions, color mode, iCCP, sRGB intent, dual iCCP+sRGB, and cICP using pure stdlib."""
    data = png_path.read_bytes()
    if len(data) < 8 or data[:8] != _PNG_SIGNATURE:
        return {
            "valid": False,
            "size": [0, 0],
            "mode": "",
            "icc_bytes": 0,
            "has_iccp": False,
            "has_srgb": False,
            "srgb_intent": None,
            "dual_iccp_srgb": False,
            "cicp": None,
        }
    w = h = icc_bytes = 0
    mode = ""
    has_iccp = False
    has_srgb = False
    srgb_intent: int | None = None
    cicp: bytes | None = None
    pos = 8
    while pos + 12 <= len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        ctype = data[pos + 4 : pos + 8]
        data_end = pos + 8 + length
        if data_end + 4 > len(data):
            break
        payload = data[pos + 8 : data_end]
        if ctype == b"IHDR" and len(payload) >= 10:
            w, h, _bit_depth, color_type = struct.unpack(">IIBB", payload[:10])
            mode = _PNG_COLOR_TYPE_MODES.get(color_type, f"color_type_{color_type}")
        elif ctype == b"iCCP":
            has_iccp = True
            icc_bytes = len(payload)
        elif ctype == b"sRGB":
            has_srgb = True
            srgb_intent = payload[0] if len(payload) == 1 else None
        elif ctype == b"cICP":
            cicp = payload
        elif ctype == b"IEND":
            break
        pos = data_end + 4
    return {
        "valid": w > 0 and h > 0,
        "size": [w, h],
        "mode": mode,
        "icc_bytes": icc_bytes,
        "has_iccp": has_iccp,
        "has_srgb": has_srgb,
        "srgb_intent": srgb_intent,
        "dual_iccp_srgb": bool(has_iccp and has_srgb),
        "cicp": cicp,
    }


def _brand_read_png_cicp(png_path: Path) -> bytes | None:
    """Return the raw 4-byte W3C PNG Third Edition ``cICP`` chunk payload if present, else None."""
    return read_png_cicp(png_path)


def _brand_inject_png_cicp(png_path: Path, cicp_payload: bytes = BRAND_PNG_CICP_SRGB) -> None:
    """Atomically inject (or replace) a W3C PNG Third Edition ``cICP`` chunk immediately after ``IHDR``."""
    inject_png_cicp(png_path, cicp_payload=cicp_payload)


def brand_export_all_pngs(brand_dir: Path = BRAND_ASSETS_DIR) -> dict[str, Path]:
    """Export all 4 canonical W3C PNG Third Edition cICP + sRGB PNG masters in ``assets/brand/``."""
    exported: dict[str, Path] = {}
    for svg_name, png_name, w, h, transparent in BRAND_PNG_SPECS:
        svg_path = brand_dir / svg_name
        if not svg_path.is_file():
            raise FileNotFoundError(f"Missing brand SVG source: {svg_path}")
        png_path = brand_dir / png_name
        rasterize_svg(
            svg_path,
            png_path,
            width=w,
            height=h,
            transparent=transparent,
            timeout=BRAND_SUBPROCESS_TIMEOUT,
        )
        _brand_inject_png_cicp(png_path, BRAND_PNG_CICP_SRGB)
        exported[png_name] = png_path
    return exported


# ---------------------------------------------------------------------------
# 5. Seven-Dimension Automated Branding QC Gate
# ---------------------------------------------------------------------------

def _brand_local_tag(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def _brand_parse_use_star_bbox(use_elem: ET.Element, unit_radius: float = 100.0) -> tuple[float, float, float, float] | None:
    tr = use_elem.attrib.get("transform", "")
    m_tr = re.search(r"translate\(\s*([-+]?\d*\.?\d+)\s*[,\s]\s*([-+]?\d*\.?\d+)\s*\)", tr)
    m_sc = re.search(r"scale\(\s*([-+]?\d*\.?\d+)", tr)
    if not m_tr:
        return None
    tx, ty = float(m_tr.group(1)), float(m_tr.group(2))
    sc = float(m_sc.group(1)) if m_sc else 1.0
    r = unit_radius * sc
    return tx - r, ty - r, tx + r, ty + r


def _brand_bbox_inside(
    bbox: tuple[float, float, float, float],
    safe: tuple[float, float, float, float],
    tol: float = 0.5,
) -> bool:
    x0, y0, x1, y1 = bbox
    sx0, sy0, sx1, sy1 = safe
    return x0 >= sx0 - tol and y0 >= sy0 - tol and x1 <= sx1 + tol and y1 <= sy1 + tol


def _brand_parse_svg_safe(raw: str) -> ET.Element:
    """Sanitize SVG markup (rejecting DTD/ENTITY/XXE) before parsing with ElementTree."""
    clean = sanitize_svg_markup(raw, reject_dtd=True)
    return ET.fromstring(clean)


def _brand_audit_avatar_emblem_spec(root: ET.Element, svg_name: str, violations: list[str]) -> None:
    """Verify avatar SVGs feature a pure blue 5-pointed star with #C6B4FC stroke, violet orbit ring, and blue companion star."""
    by_id = {e.attrib["id"]: e for e in root.iter() if "id" in e.attrib}
    core = by_id.get("emblemCore")
    has_blue_5pt = False
    has_star_stroke = False
    if core is not None:
        polys = [p for p in core.iter() if _brand_local_tag(p.tag) == "polygon"]
        for poly in polys:
            nums = re.findall(r"[-+]?\d*\.?\d+", poly.attrib.get("points", ""))
            fill_col = str(poly.attrib.get("fill", "")).strip().upper()
            stroke_col = str(poly.attrib.get("stroke", "")).strip().upper()
            sw_raw = poly.attrib.get("stroke-width")
            if len(nums) == 20 and fill_col == BRAND_COLOR_STAR_BLUE.upper():
                has_blue_5pt = True
                if stroke_col == BRAND_COLOR_STAR_STROKE.upper() and sw_raw is not None:
                    try:
                        if float(str(sw_raw).strip().rstrip("px")) > 0.0:
                            has_star_stroke = True
                    except ValueError:
                        pass
            elif fill_col != BRAND_COLOR_STAR_BLUE.upper():
                violations.append(
                    f"{svg_name}: #emblemCore polygon must be 100% solid blue {BRAND_COLOR_STAR_BLUE} (got {fill_col})"
                )
    if not has_blue_5pt:
        violations.append(
            f"{svg_name}: missing 100% solid blue ({BRAND_COLOR_STAR_BLUE}) 5-pointed star (10-vertex polygon) in #emblemCore"
        )
    elif not has_star_stroke:
        violations.append(
            f"{svg_name}: #emblemCore 5-pointed star missing required secondary-color stroke {BRAND_COLOR_STAR_STROKE}"
        )
    if "polarBeaconStar" in by_id or "fivePointStarInner" in by_id:
        violations.append(f"{svg_name}: forbidden inner jewel (#polarBeaconStar/#fivePointStarInner) breaking solid blue star")
    for oid in ("orbitBack", "orbitFront"):
        grp = by_id.get(oid)
        strokes = (
            [str(n.attrib.get("stroke", "")).strip().upper() for n in grp.iter() if n.attrib.get("stroke")]
            if grp is not None
            else []
        )
        if not strokes or any(s != BRAND_COLOR_ORBIT_RING.upper() for s in strokes):
            violations.append(
                f"{svg_name}: #{oid} must keep canonical ring stroke {BRAND_COLOR_ORBIT_RING} (got {strokes})"
            )
    sat_grp = by_id.get("satelliteNode")
    has_blue_sat_star = False
    if sat_grp is not None:
        for poly in sat_grp.iter():
            if _brand_local_tag(poly.tag) != "polygon":
                continue
            nums = re.findall(r"[-+]?\d*\.?\d+", poly.attrib.get("points", ""))
            fill_col = str(poly.attrib.get("fill", "")).strip().upper()
            if len(nums) == 20 and fill_col == BRAND_COLOR_STAR_BLUE.upper():
                has_blue_sat_star = True
    if not has_blue_sat_star:
        violations.append(
            f"{svg_name}: #satelliteNode missing pure blue ({BRAND_COLOR_STAR_BLUE}) 5-pointed companion star"
        )


def brand_audit_svg_hygiene(svg_path: Path) -> dict[str, Any]:
    """Validate XML, sanitization, zero unused <defs>, zero <text>/font-family, and Arabic policy."""
    violations: list[str] = []
    if not svg_path.is_file():
        return {"ok": False, "file": svg_path.name, "violations": [f"Missing SVG: {svg_path}"]}

    raw = svg_path.read_text(encoding="utf-8")
    try:
        root = _brand_parse_svg_safe(raw)
    except ET.ParseError as exc:
        return {"ok": False, "file": svg_path.name, "violations": [f"Invalid XML: {exc}"]}
    except Exception as exc:
        return {"ok": False, "file": svg_path.name, "violations": [f"SVG sanitization failed: {exc}"]}

    # 1. Unused <defs> IDs
    defined_ids: list[str] = []
    for elem in root.iter():
        if _brand_local_tag(elem.tag) == "defs":
            for child in elem:
                cid = child.attrib.get("id")
                if cid:
                    defined_ids.append(cid)

    referenced_ids = set(re.findall(r"url\(\s*['\"]?#([^)'\"]+)['\"]?\s*\)", raw))
    referenced_ids.update(re.findall(r"""(?:xlink:)?href\s*=\s*['"]#([^'"]+)['"]""", raw))
    unused_defs = [did for did in defined_ids if did not in referenced_ids]
    if unused_defs:
        violations.append(f"Unused <defs> IDs: {unused_defs}")

    # 2. Zero live <text> elements and zero font-family attributes
    live_texts = [e for e in root.iter() if _brand_local_tag(e.tag) == "text"]
    if live_texts:
        violations.append(f"Found {len(live_texts)} live <text> elements (must be outlined <path>)")
    if "font-family" in raw:
        violations.append("Found font-family attribute (zero font dependency required)")

    # 3. Standard Arabic letters only (reject non-standard chars & forbidden transliteration)
    for bad_ch in BRAND_FORBIDDEN_ARABIC_CHARS:
        if bad_ch in raw:
            violations.append(f"Forbidden non-standard Arabic character found: {bad_ch!r}")
    for bad_sub in BRAND_FORBIDDEN_SUBSTRINGS:
        if bad_sub in raw:
            violations.append(f"Forbidden Arabic transliteration found: {bad_sub!r}")

    # 4. Strict zero-gradient, zero-glow, zero-Ziggurat, strict canonical palette across ALL brand SVGs
    for grad_tag in ("linearGradient", "radialGradient"):
        grads = [e for e in root.iter() if _brand_local_tag(e.tag) == grad_tag]
        if grads:
            violations.append(f"Forbidden <{grad_tag}> elements in pure flat 2D brand SVG: {len(grads)}")
    for banned_legacy in ("ziggurat", "goldEmblemGlow", "goldGlowLayer", "goldBannerGlow", "indigoAtmosphereGlow", "wingAccentGlow"):
        if banned_legacy.lower() in raw.lower():
            violations.append(f"Forbidden legacy Ziggurat/glow token found: {banned_legacy}")
    raw_upper = raw.upper()
    for banned_hex in BRAND_FORBIDDEN_OFF_PALETTE_HEX:
        if banned_hex in raw_upper:
            violations.append(f"Forbidden off-palette color found: {banned_hex}")

    # 5. Avatar-specific hygiene: 5-pointed star + completely blue ring, no #avatarPerimeterRing, pure alpha on logo_nobg
    if svg_path.name in ("logo_final.svg", "logo_nobg.svg"):
        _brand_audit_avatar_emblem_spec(root, svg_path.name, violations)
    if svg_path.name == "logo_final.svg":
        if any(e.attrib.get("id") == "avatarPerimeterRing" for e in root.iter()):
            violations.append("Forbidden outer circular band #avatarPerimeterRing found in logo_final.svg")

    if svg_path.name == "logo_nobg.svg":
        opaque_collars = [
            e.attrib.get("id", _brand_local_tag(e.tag))
            for e in root.iter()
            if str(e.attrib.get("fill", "")).strip().upper() == BRAND_COLOR_BG_CORE
            or str(e.attrib.get("stroke", "")).strip().upper() == BRAND_COLOR_BG_CORE
        ]
        if opaque_collars:
            violations.append(
                f"Opaque {BRAND_COLOR_BG_CORE} collar fill/stroke found in logo_nobg.svg: {opaque_collars}"
            )
        has_mask = any(_brand_local_tag(e.tag) == "mask" for e in root.iter())
        if not has_mask:
            violations.append("Missing SVG <mask> alpha knockout definition in logo_nobg.svg")

    # 6. Banner-specific checks: NO description (#taglineText), pure-tech pillars with <circle> dots (not <rect> pipes)
    if svg_path.name.startswith("banner_"):
        aria_labels = [e.attrib.get("aria-label", "") for e in root.iter() if e.attrib.get("aria-label")]
        for req_label, kind in (
            (BRAND_CHANNEL_TITLE_AR, "outlined title"),
            (BRAND_PILLARS_LABEL_AR, "outlined pure-tech pillars"),
        ):
            if req_label not in aria_labels:
                violations.append(f"Missing aria-label={req_label!r} on {kind} group")
        if any(e.attrib.get("id") == "taglineText" for e in root.iter()) or BRAND_LEGACY_TAGLINE_AR in raw:
            violations.append("Forbidden banner description (#taglineText / legacy tagline) found on banner")
        if BRAND_LEGACY_SCHEDULE_TEXT_AR in raw:
            violations.append(f"Forbidden bare schedule filler found: {BRAND_LEGACY_SCHEDULE_TEXT_AR!r}")
        for bad_topic in BRAND_FORBIDDEN_BANNER_TOPICS_AR:
            if bad_topic in raw:
                violations.append(f"Forbidden non-tech banner topic found: {bad_topic!r}")
        pillars_grp = next((e for e in root.iter() if e.attrib.get("id") == "editorialPillarsText"), None)
        if pillars_grp is not None:
            pipe_rects = [c for c in pillars_grp.iter() if _brand_local_tag(c.tag) == "rect"]
            dot_circles = [c for c in pillars_grp.iter() if _brand_local_tag(c.tag) == "circle"]
            if pipe_rects:
                violations.append(f"Forbidden vertical pipe <rect> separator in #editorialPillarsText: {len(pipe_rects)}")
            if len(dot_circles) < len(BRAND_PILLARS_AR) - 1:
                violations.append(
                    f"Missing circular dot <circle> separators in #editorialPillarsText "
                    f"(expected >= {len(BRAND_PILLARS_AR) - 1}, found {len(dot_circles)})"
                )
        for banned_token in ("starHalo", "greenOrbGlow", "heroTitleExtrusion", "metopeFrames"):
            if banned_token in raw:
                violations.append(f"Forbidden legacy banner element found: {banned_token}")
    if svg_path.name == "banner_facebook.svg":
        if "scale(0.640625)" in raw:
            violations.append("Legacy global scale(0.640625) wrapper found on banner_facebook.svg")
        for child in root:
            if _brand_local_tag(child.tag) == "g" and "scale(" in child.attrib.get("transform", ""):
                violations.append(
                    f"Top-level scale wrapper found on banner_facebook.svg: {child.attrib.get('transform')}"
                )

    return {
        "ok": len(violations) == 0,
        "file": svg_path.name,
        "defined_defs_count": len(defined_ids),
        "unused_defs": unused_defs,
        "live_text_count": len(live_texts),
        "violations": violations,
    }


def _brand_parse_data_bbox(elem: ET.Element | None) -> tuple[float, float, float, float] | None:
    """Parse comma-separated ``data-bbox="x0,y0,x1,y1"`` attribute from an SVG element."""
    if elem is None:
        return None
    bb_str = elem.attrib.get("data-bbox", "").strip()
    if not bb_str:
        return None
    try:
        parts = [float(x) for x in bb_str.split(",")]
    except ValueError:
        return None
    if len(parts) != 4:
        return None
    return parts[0], parts[1], parts[2], parts[3]


_PILLAR_ALIF_RECT_RE = re.compile(
    r"^\s*M\s*([-+]?\d*\.?\d+)[,\s]+([-+]?\d*\.?\d+)\s*"
    r"H\s*([-+]?\d*\.?\d+)\s*"
    r"V\s*([-+]?\d*\.?\d+)\s*"
    r"H\s*([-+]?\d*\.?\d+)\s*Z\s*$",
    re.IGNORECASE,
)


def _brand_parse_alif_rect(d: str) -> tuple[float, float, float, float] | None:
    """Parse a standalone vertical Alif rectangle ``<path d=...>`` into ``(x_left, y_top, x_right, y_bot)``."""
    m = _PILLAR_ALIF_RECT_RE.match(d)
    if not m:
        return None
    x0, y0, x1, y1, x2 = (float(g) for g in m.groups())
    if abs(x2 - x0) > 0.05:
        return None
    w = abs(x1 - x0)
    h = abs(y1 - y0)
    if w <= 0.0 or h <= 0.0 or w >= h * 0.5:
        return None
    return min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)


def _brand_measure_pillars_alif_stem_ratio(pillars_grp: ET.Element | None) -> float | None:
    """Measure the rightmost vertical Alif glyph stem-to-height ratio inside ``#editorialPillarsText``."""
    if pillars_grp is None:
        return None
    best_x1 = float("-inf")
    best_ratio: float | None = None
    for elem in pillars_grp.iter():
        if _brand_local_tag(elem.tag) != "path":
            continue
        rect = _brand_parse_alif_rect(elem.attrib.get("d", ""))
        if rect is None:
            continue
        x_left, y_top, x_right, y_bot = rect
        if x_right > best_x1:
            best_x1 = x_right
            best_ratio = round((x_right - x_left) / (y_bot - y_top), 4)
    return best_ratio


_SVG_PATH_TOKEN_RE = re.compile(r"[A-Za-z]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")


def _brand_parse_path_x_bounds(d: str) -> tuple[float, float] | None:
    """Parse horizontal ``(min_x, max_x)`` bounds from SVG ``<path d=...>`` absolute/relative commands."""
    tokens = _SVG_PATH_TOKEN_RE.findall(d)
    if not tokens:
        return None
    xs: list[float] = []
    cur_x = 0.0
    start_x = 0.0
    cmd = ""
    idx = 0
    while idx < len(tokens):
        tok = tokens[idx]
        if tok.isalpha():
            cmd = tok
            idx += 1
            if cmd in ("Z", "z"):
                cur_x = start_x
                continue
        if not cmd:
            return None
        upper = cmd.upper()
        rel = cmd.islower()
        if upper in ("M", "L", "T"):
            if idx + 1 >= len(tokens):
                break
            x = float(tokens[idx]) + (cur_x if rel else 0.0)
            idx += 2
            cur_x = x
            if upper == "M":
                start_x = x
                cmd = "l" if rel else "L"
            xs.append(x)
        elif upper == "H":
            x = float(tokens[idx]) + (cur_x if rel else 0.0)
            idx += 1
            cur_x = x
            xs.append(x)
        elif upper == "V":
            idx += 1
        elif upper in ("Q", "S"):
            if idx + 3 >= len(tokens):
                break
            x1 = float(tokens[idx]) + (cur_x if rel else 0.0)
            x = float(tokens[idx + 2]) + (cur_x if rel else 0.0)
            idx += 4
            cur_x = x
            xs.extend((x1, x))
        elif upper == "C":
            if idx + 5 >= len(tokens):
                break
            x1 = float(tokens[idx]) + (cur_x if rel else 0.0)
            x2 = float(tokens[idx + 2]) + (cur_x if rel else 0.0)
            x = float(tokens[idx + 4]) + (cur_x if rel else 0.0)
            idx += 6
            cur_x = x
            xs.extend((x1, x2, x))
        elif upper == "A":
            if idx + 6 >= len(tokens):
                break
            x = float(tokens[idx + 5]) + (cur_x if rel else 0.0)
            idx += 7
            cur_x = x
            xs.append(x)
        else:
            break
    if not xs:
        return None
    return min(xs), max(xs)


def _brand_audit_pillars_baseline_and_dots(
    pillars_grp: ET.Element | None,
    violations: list[str],
) -> dict[str, Any]:
    """Verify all pillar phrases share one Alif baseline (<= 0.5px), centered .pillarDot circles (<= 2.0px), and horizontal dot clearance (>= 12.0px)."""
    if pillars_grp is None:
        return {}
    pillar_groups: list[list[tuple[float, float, float, float]]] = [[]]
    pillar_x_bounds: list[tuple[float, float] | None] = [None]
    dot_cys: list[float] = []
    dot_horiz: list[tuple[float, float] | None] = []
    for child in list(pillars_grp):
        tag = _brand_local_tag(child.tag)
        if tag == "circle" and "pillarDot" in child.attrib.get("class", "").split():
            try:
                dot_cys.append(float(child.attrib["cy"]))
            except (KeyError, ValueError):
                violations.append("Pillar dot alignment failed: .pillarDot missing numeric cy attribute")
            try:
                cx_val = float(child.attrib["cx"])
                r_val = float(child.attrib["r"])
                if not (math.isfinite(cx_val) and math.isfinite(r_val) and r_val > 0.0):
                    raise ValueError("non-positive or non-finite cx/r")
                dot_horiz.append((cx_val, r_val))
            except (KeyError, ValueError):
                violations.append("Pillar dot clearance failed: .pillarDot missing valid numeric cx/r attributes")
                dot_horiz.append(None)
            pillar_groups.append([])
            pillar_x_bounds.append(None)
        elif tag == "path":
            d_str = child.attrib.get("d", "")
            rect = _brand_parse_alif_rect(d_str)
            if rect is not None:
                pillar_groups[-1].append(rect)
            xb = _brand_parse_path_x_bounds(d_str)
            if xb is not None:
                cur_xb = pillar_x_bounds[-1]
                pillar_x_bounds[-1] = xb if cur_xb is None else (min(cur_xb[0], xb[0]), max(cur_xb[1], xb[1]))

    pillar_baselines: list[float] = []
    pillar_midpoints: list[float] = []
    missing_groups: list[int] = []
    for idx, rects in enumerate(pillar_groups):
        if not rects:
            missing_groups.append(idx + 1)
            continue
        pillar_baselines.append(round(sum(r[3] for r in rects) / len(rects), 2))
        pillar_midpoints.append(round(sum((r[1] + r[3]) / 2.0 for r in rects) / len(rects), 2))

    if len(pillar_groups) < 2 or missing_groups:
        violations.append(
            f"Pillar baseline audit failed: #editorialPillarsText missing standalone vertical Alif glyph path "
            f"in pillar group(s) {missing_groups or ['all']}"
        )
        return {
            "pillar_baselines": pillar_baselines,
            "pillar_midpoints": pillar_midpoints,
            "dot_cys": dot_cys,
            "baseline_drift_px": None,
            "alif_midpoint_y": None,
            "max_dot_offset_px": None,
            "dot_clearances_px": [],
            "min_dot_clearance_px": None,
        }

    baseline_drift_px = round(max(pillar_baselines) - min(pillar_baselines), 2)
    alif_midpoint_y = round(sum(pillar_midpoints) / len(pillar_midpoints), 2)
    if baseline_drift_px > BANNER_PILLARS_MAX_BASELINE_DRIFT_PX:
        violations.append(
            f"Pillar baseline drift: #editorialPillarsText cross-pillar Alif baseline spread "
            f"{baseline_drift_px:.2f}px > {BANNER_PILLARS_MAX_BASELINE_DRIFT_PX:.2f}px "
            f"(baselines={pillar_baselines})"
        )

    max_dot_offset_px: float | None = None
    if not dot_cys:
        violations.append("Pillar dot alignment failed: #editorialPillarsText missing .pillarDot circles")
    else:
        max_dot_offset_px = round(max(abs(dcy - alif_midpoint_y) for dcy in dot_cys), 2)
        if max_dot_offset_px > BANNER_PILLARS_MAX_DOT_OFFSET_PX:
            violations.append(
                f"Pillar dot misalignment: #editorialPillarsText .pillarDot vertical offset "
                f"{max_dot_offset_px:.2f}px > {BANNER_PILLARS_MAX_DOT_OFFSET_PX:.2f}px "
                f"from Alif midpoint {alif_midpoint_y:.2f} (dot_cys={dot_cys})"
            )

    dot_clearances_px: list[float] = []
    for dot_idx, dot_spec in enumerate(dot_horiz):
        if dot_spec is None:
            continue
        prev_xb = pillar_x_bounds[dot_idx]
        next_xb = pillar_x_bounds[dot_idx + 1] if dot_idx + 1 < len(pillar_x_bounds) else None
        if prev_xb is None or next_xb is None:
            violations.append(
                f"Pillar dot clearance failed: missing pillar path bounds adjacent to .pillarDot #{dot_idx + 1}"
            )
            continue
        dot_cx, dot_r = dot_spec
        if (prev_xb[0] + prev_xb[1]) >= (next_xb[0] + next_xb[1]):
            right_clear = prev_xb[0] - (dot_cx + dot_r)
            left_clear = (dot_cx - dot_r) - next_xb[1]
        else:
            left_clear = (dot_cx - dot_r) - prev_xb[1]
            right_clear = next_xb[0] - (dot_cx + dot_r)
        dot_clearances_px.extend((round(right_clear, 2), round(left_clear, 2)))

    min_dot_clearance_px: float | None = round(min(dot_clearances_px), 2) if dot_clearances_px else None
    if min_dot_clearance_px is not None and min_dot_clearance_px < BANNER_PILLARS_MIN_DOT_CLEARANCE_PX:
        violations.append(
            f"Pillar dot crowding: #editorialPillarsText .pillarDot horizontal clearance "
            f"{min_dot_clearance_px:.2f}px < {BANNER_PILLARS_MIN_DOT_CLEARANCE_PX:.2f}px "
            f"(clearances={dot_clearances_px})"
        )

    return {
        "pillar_baselines": pillar_baselines,
        "pillar_midpoints": pillar_midpoints,
        "dot_cys": dot_cys,
        "baseline_drift_px": baseline_drift_px,
        "alif_midpoint_y": alif_midpoint_y,
        "max_dot_offset_px": max_dot_offset_px,
        "dot_clearances_px": dot_clearances_px,
        "min_dot_clearance_px": min_dot_clearance_px,
    }


def _brand_audit_banner_horizontal_balance(
    primary_safe: tuple[float, float, float, float],
    lockup_bboxes: list[tuple[float, float, float, float]],
    violations: list[str],
) -> dict[str, float]:
    """Check horizontal safe-zone inset margin & left-right symmetry for critical lockup union."""
    if len(lockup_bboxes) != 3:
        return {}
    safe_w = primary_safe[2] - primary_safe[0]
    union_x0 = min(bb[0] for bb in lockup_bboxes)
    union_x1 = max(bb[2] for bb in lockup_bboxes)
    left_inset = union_x0 - primary_safe[0]
    right_inset = primary_safe[2] - union_x1
    asymmetry = abs(left_inset - right_inset)
    min_inset_px = safe_w * (BANNER_SAFE_MIN_HORIZONTAL_INSET_PCT / 100.0)
    max_asym_px = safe_w * (BANNER_SAFE_MAX_HORIZONTAL_ASYMMETRY_PCT / 100.0)
    if left_inset < min_inset_px:
        violations.append(
            f"Safe-zone left horizontal inset {left_inset:.2f}px ({left_inset / safe_w * 100.0:.2f}%) "
            f"< {min_inset_px:.2f}px ({BANNER_SAFE_MIN_HORIZONTAL_INSET_PCT:.1f}% of {safe_w:.0f}px safe width)"
        )
    if right_inset < min_inset_px:
        violations.append(
            f"Safe-zone right horizontal inset {right_inset:.2f}px ({right_inset / safe_w * 100.0:.2f}%) "
            f"< {min_inset_px:.2f}px ({BANNER_SAFE_MIN_HORIZONTAL_INSET_PCT:.1f}% of {safe_w:.0f}px safe width)"
        )
    if asymmetry > max_asym_px:
        violations.append(
            f"Safe-zone horizontal asymmetry {asymmetry:.2f}px ({asymmetry / safe_w * 100.0:.2f}%) "
            f"> {max_asym_px:.2f}px ({BANNER_SAFE_MAX_HORIZONTAL_ASYMMETRY_PCT:.1f}% of {safe_w:.0f}px safe width)"
        )
    return {
        "safe_width_px": round(safe_w, 2),
        "union_x0": round(union_x0, 2),
        "union_x1": round(union_x1, 2),
        "left_inset_px": round(left_inset, 2),
        "right_inset_px": round(right_inset, 2),
        "left_inset_pct": round((left_inset / safe_w) * 100.0, 2),
        "right_inset_pct": round((right_inset / safe_w) * 100.0, 2),
        "asymmetry_px": round(asymmetry, 2),
        "asymmetry_pct": round((asymmetry / safe_w) * 100.0, 2),
        "min_inset_px": round(min_inset_px, 2),
        "max_asymmetry_px": round(max_asym_px, 2),
    }


def brand_audit_banner_safe_zones(svg_path: Path, platform: str) -> dict[str, Any]:
    """Verify viewBox, flat-2D RTL safe zones, and 360px mobile glyph legibility (>= 12px)."""
    violations: list[str] = []
    mobile_legibility: dict[str, float] = {}
    if not svg_path.is_file():
        return {"ok": False, "platform": platform, "violations": [f"Missing SVG: {svg_path}"]}

    try:
        root = _brand_parse_svg_safe(svg_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"ok": False, "platform": platform, "violations": [f"Unsafe or invalid SVG: {exc}"]}
    exp_w, exp_h = YT_CANVAS if platform == "youtube" else FB_CANVAS
    vb = root.attrib.get("viewBox", "")
    if vb != f"0 0 {exp_w} {exp_h}":
        violations.append(f"Expected viewBox '0 0 {exp_w} {exp_h}', got {vb!r}")

    primary_safe = YT_MOBILE_SAFE if platform == "youtube" else FB_SAFE
    stars_safe = YT_TV_SAFE if platform == "youtube" else FB_SAFE
    # Mobile 360px scale factor: both platforms crop to their primary safe width (1546px YouTube, 1280px Facebook)
    mobile_ref_width = float(primary_safe[2] - primary_safe[0])
    mobile_scale = MOBILE_VIEWPORT_WIDTH_PX / mobile_ref_width

    by_id = {e.attrib["id"]: e for e in root.iter() if "id" in e.attrib}

    # 1. Unified flat 2D Compass-Diamond emblem inside safe zone (RTL RIGHT of title)
    emblem_bb = _brand_parse_data_bbox(by_id.get("bannerEmblem"))
    if emblem_bb is None:
        violations.append("Missing #bannerEmblem group or data-bbox")
    elif not _brand_bbox_inside(emblem_bb, primary_safe):
        violations.append(f"#bannerEmblem bbox {emblem_bb} outside safe zone {primary_safe}")

    # 2. Outlined title & pure-tech pillars inside safe zone + 360px mobile legibility (>= 12px) + hierarchy (NO #taglineText)
    if "taglineText" in by_id:
        violations.append("Forbidden #taglineText description group found on banner")
    text_bboxes: dict[str, tuple[float, float, float, float]] = {}
    for gid in ("heroTitleText", "editorialPillarsText"):
        grp = by_id.get(gid)
        if grp is None:
            violations.append(f"Missing #{gid} group")
            continue
        bb = _brand_parse_data_bbox(grp)
        if bb is None:
            violations.append(f"Missing data-bbox on #{gid}")
        else:
            text_bboxes[gid] = bb
            if not _brand_bbox_inside(bb, primary_safe):
                violations.append(f"#{gid} bbox {bb} outside safe zone {primary_safe}")
            scaled_h = round((bb[3] - bb[1]) * mobile_scale, 2)
            mobile_legibility[gid] = scaled_h
            if scaled_h < MOBILE_MIN_GLYPH_HEIGHT_PX:
                violations.append(
                    f"#{gid} 360px mobile glyph height {scaled_h:.2f}px < {MOBILE_MIN_GLYPH_HEIGHT_PX:.1f}px"
                )

    title_bb = text_bboxes.get("heroTitleText")
    # 3. Verify RTL layout (emblem RIGHT of title) and clear Primary > Secondary hierarchy
    if emblem_bb is not None and title_bb is not None:
        emblem_cx = (emblem_bb[0] + emblem_bb[2]) / 2.0
        title_cx = (title_bb[0] + title_bb[2]) / 2.0
        if emblem_cx <= title_cx:
            violations.append(
                f"RTL layout violation: #bannerEmblem cx={emblem_cx:.1f} must be right of #heroTitleText cx={title_cx:.1f}"
            )
    hero_title_wh_ratio: float | None = None
    if title_bb is not None:
        title_w = title_bb[2] - title_bb[0]
        title_h = title_bb[3] - title_bb[1]
        if title_h > 0.0:
            hero_title_wh_ratio = round(title_w / title_h, 3)
            if hero_title_wh_ratio < BANNER_HERO_TITLE_MIN_WIDTH_HEIGHT_RATIO:
                violations.append(
                    f"Hero title weight regression: #heroTitleText width/height ratio {hero_title_wh_ratio:.3f} "
                    f"< {BANNER_HERO_TITLE_MIN_WIDTH_HEIGHT_RATIO:.2f} (indicates Regular weight degradation)"
                )
        for sec_id in ("editorialPillarsText",):
            sec_bb = text_bboxes.get(sec_id)
            if sec_bb is not None and (sec_bb[3] - sec_bb[1]) > title_h * 0.67:
                violations.append(
                    f"Hierarchy violation: #{sec_id} height {sec_bb[3] - sec_bb[1]:.1f}px exceeds 2/3 of #heroTitleText ({title_h:.1f}px)"
                )
            if sec_bb is not None and (sec_bb[2] - sec_bb[0]) > title_w:
                violations.append(
                    f"Hierarchy violation: #{sec_id} width {sec_bb[2] - sec_bb[0]:.2f}px exceeds #heroTitleText width ({title_w:.2f}px)"
                )

    pillars_grp = by_id.get("editorialPillarsText")
    pillars_stem_ratio = _brand_measure_pillars_alif_stem_ratio(pillars_grp)
    if pillars_grp is not None:
        if pillars_stem_ratio is None:
            violations.append(
                "Pillar weight regression: #editorialPillarsText missing vertical Alif glyph path for stem-ratio check"
            )
        elif pillars_stem_ratio < BANNER_PILLARS_MIN_STEM_HEIGHT_RATIO:
            violations.append(
                f"Pillar weight regression: #editorialPillarsText Alif stem/height ratio {pillars_stem_ratio:.4f} "
                f"< {BANNER_PILLARS_MIN_STEM_HEIGHT_RATIO:.3f} (indicates Regular weight degradation)"
            )
    pillars_alignment = _brand_audit_pillars_baseline_and_dots(pillars_grp, violations)

    # 4. Guiding 4-point Polar Stars inside TV 10% (YouTube) or universal safe zone (Facebook)
    for star_id in ("starMain", "starCompanion"):
        star_el = by_id.get(star_id)
        if star_el is None:
            violations.append(f"Missing #{star_id} guiding star")
            continue
        bb = _brand_parse_data_bbox(star_el) or _brand_parse_use_star_bbox(star_el)
        if bb is None:
            violations.append(f"Could not parse bounds on #{star_id}")
        elif not _brand_bbox_inside(bb, stars_safe):
            violations.append(f"Guiding star #{star_id} bbox {bb} outside safe zone {stars_safe}")

    # 5. Horizontal safe-zone inset margin & left-right symmetry for critical lockup union
    lockup_bboxes = [
        bb
        for bb in (emblem_bb, text_bboxes.get("heroTitleText"), text_bboxes.get("editorialPillarsText"))
        if bb is not None
    ]
    horizontal_balance = _brand_audit_banner_horizontal_balance(primary_safe, lockup_bboxes, violations)

    return {
        "ok": len(violations) == 0,
        "platform": platform,
        "file": svg_path.name,
        "mobile_legibility_360px": mobile_legibility,
        "hero_title_width_height_ratio": hero_title_wh_ratio,
        "pillars_stem_height_ratio": pillars_stem_ratio,
        "pillars_alignment": pillars_alignment,
        "horizontal_balance": horizontal_balance,
        "violations": violations,
    }


def _brand_point_to_segment_dist(
    px: float,
    py: float,
    ax: float,
    ay: float,
    bx: float,
    by: float,
) -> float:
    """Return exact Euclidean distance from point ``(px, py)`` to line segment ``(ax, ay)-(bx, by)``."""
    dx = bx - ax
    dy = by - ay
    seg_len2 = dx * dx + dy * dy
    if seg_len2 <= 1e-12:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / seg_len2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def _brand_point_in_polygon(px: float, py: float, verts: list[tuple[float, float]]) -> bool:
    """Return True when ``(px, py)`` lies strictly inside the simple polygon ``verts``."""
    inside = False
    n = len(verts)
    for i in range(n):
        x1, y1 = verts[i]
        x2, y2 = verts[(i + 1) % n]
        if (y1 > py) != (y2 > py):
            x_int = x1 + (py - y1) * (x2 - x1) / (y2 - y1)
            if px < x_int:
                inside = not inside
    return inside


def _brand_star_satellite_clearance_px(root: ET.Element) -> float | None:
    """Compute signed clearance (px) between #fivePointStarOuter's outer stroke and #satelliteNode's circle.

    Returns ``None`` when either element is absent (e.g. synthetic minimal SVGs).
    Positive values indicate clean visible separation; ``<= 0.0`` indicates touching or collision.
    """
    by_id = {e.attrib["id"]: e for e in root.iter() if "id" in e.attrib}
    star_el = by_id.get("fivePointStarOuter")
    sat_grp = by_id.get("satelliteNode")
    if star_el is None or sat_grp is None:
        return None

    nums = [float(tok) for tok in re.findall(r"[-+]?\d*\.?\d+", star_el.attrib.get("points", ""))]
    if len(nums) < 6 or len(nums) % 2 != 0:
        return None
    verts = [(nums[i], nums[i + 1]) for i in range(0, len(nums), 2)]

    sw_raw = star_el.attrib.get("stroke-width", "0")
    half_stroke = float(str(sw_raw).strip().rstrip("px")) / 2.0

    sat_circle = next((el for el in sat_grp.iter() if _brand_local_tag(el.tag) == "circle"), None)
    if sat_circle is None:
        return None
    tr = sat_grp.attrib.get("transform", "")
    m_tr = re.search(r"translate\(\s*([-+]?\d*\.?\d+)(?:[\s,]+([-+]?\d*\.?\d+))?\s*\)", tr)
    tx = float(m_tr.group(1)) if m_tr else 0.0
    ty = float(m_tr.group(2)) if (m_tr and m_tr.group(2) is not None) else 0.0
    sat_cx = tx + float(sat_circle.attrib.get("cx", "0"))
    sat_cy = ty + float(sat_circle.attrib.get("cy", "0"))
    sat_r = float(sat_circle.attrib.get("r", "0"))

    min_edge_dist = min(
        _brand_point_to_segment_dist(
            sat_cx,
            sat_cy,
            verts[i][0],
            verts[i][1],
            verts[(i + 1) % len(verts)][0],
            verts[(i + 1) % len(verts)][1],
        )
        for i in range(len(verts))
    )
    signed_dist = -min_edge_dist if _brand_point_in_polygon(sat_cx, sat_cy, verts) else min_edge_dist
    return round(signed_dist - half_stroke - sat_r, 2)


def _brand_orbit_arc_stroke_widths(root: ET.Element) -> tuple[float | None, float | None]:
    """Return ``(orbit_back_stroke_px, orbit_front_stroke_px)`` from ``#orbitBack`` and ``#orbitFront`` groups."""
    by_id = {e.attrib["id"]: e for e in root.iter() if "id" in e.attrib}

    def _group_stroke(group_id: str) -> float | None:
        grp = by_id.get(group_id)
        if grp is None:
            return None
        for node in grp.iter():
            sw_raw = node.attrib.get("stroke-width")
            if sw_raw is not None:
                return float(str(sw_raw).strip().rstrip("px"))
        return None

    return _group_stroke("orbitBack"), _group_stroke("orbitFront")


def brand_audit_avatar_geometry_and_strokes(
    logo_final_svg: Path,
    logo_nobg_svg: Path,
    logo_nobg_png: Path,
) -> dict[str, Any]:
    """Validate avatar stroke widths (>= 30px), orbit arc stroke parity, star-to-satellite clearance (> 0px), occupancy (<= 85%), and vertical offset (<= 3%)."""
    violations: list[str] = []
    min_stroke_seen = float("inf")
    min_clearance_seen = float("inf")

    for svg_path in (logo_final_svg, logo_nobg_svg):
        if not svg_path.is_file():
            violations.append(f"Missing avatar SVG: {svg_path}")
            continue
        try:
            root = _brand_parse_svg_safe(svg_path.read_text(encoding="utf-8"))
        except Exception as exc:
            violations.append(f"{svg_path.name}: unsafe or invalid SVG ({exc})")
            continue
        if root.attrib.get("viewBox") != "0 0 1080 1080":
            violations.append(f"{svg_path.name}: expected viewBox '0 0 1080 1080'")
        for elem in root.iter():
            sw_raw = elem.attrib.get("stroke-width")
            if sw_raw is not None:
                sw = float(str(sw_raw).strip().rstrip("px"))
                min_stroke_seen = min(min_stroke_seen, sw)
                if sw < AVATAR_MIN_STROKE_PX:
                    violations.append(
                        f"{svg_path.name}: stroke-width={sw}px < {AVATAR_MIN_STROKE_PX}px "
                        f"({sw * 48.0 / 1080.0:.2f}px at 48x48)"
                    )
        back_sw, front_sw = _brand_orbit_arc_stroke_widths(root)
        if back_sw is not None and front_sw is not None and abs(back_sw - front_sw) > 0.01:
            violations.append(
                f"{svg_path.name}: orbit ring stroke-width mismatch "
                f"(#orbitBack={back_sw:.2f}px != #orbitFront={front_sw:.2f}px)"
            )
        clearance_px = _brand_star_satellite_clearance_px(root)
        if clearance_px is not None:
            min_clearance_seen = min(min_clearance_seen, clearance_px)
            if clearance_px <= 0.0:
                violations.append(
                    f"{svg_path.name}: star border collides with orbital companion circle "
                    f"(clearance={clearance_px:.2f}px <= 0.00px)"
                )

    radial_occupancy_pct = 0.0
    vertical_offset_pct = 0.0
    has_pil = _brand_has_pil()
    if not logo_nobg_png.is_file():
        violations.append(f"Missing {logo_nobg_png}")
    elif has_pil:
        with safe_open_image(logo_nobg_png) as img:
            rgba = img.convert("RGBA")
            w, h = rgba.size
            alpha = rgba.getchannel("A")
            bbox = alpha.getbbox()
            if not bbox:
                violations.append("logo_nobg.png has empty alpha channel")
            else:
                cx, cy = w / 2.0, h / 2.0
                radius = min(w, h) / 2.0
                # Compute exact max Euclidean distance of non-transparent pixels (alpha >= 16)
                px = alpha.load()
                max_r2 = 0.0
                y_min, y_max = h, 0
                for yy in range(bbox[1], bbox[3]):
                    for xx in range(bbox[0], bbox[2]):
                        if px[xx, yy] >= 16:
                            dx = (xx + 0.5) - cx
                            dy = (yy + 0.5) - cy
                            r2 = dx * dx + dy * dy
                            if r2 > max_r2:
                                max_r2 = r2
                            if yy < y_min:
                                y_min = yy
                            if yy > y_max:
                                y_max = yy
                max_r = math.sqrt(max_r2)
                radial_occupancy_pct = round((max_r / radius) * 100.0, 2)
                optical_cy = (y_min + y_max) / 2.0
                vertical_offset_pct = round((abs(optical_cy - cy) / h) * 100.0, 2)
                if radial_occupancy_pct > AVATAR_MAX_RADIAL_OCCUPANCY_PCT:
                    violations.append(
                        f"Avatar radial occupancy {radial_occupancy_pct:.2f}% > {AVATAR_MAX_RADIAL_OCCUPANCY_PCT:.1f}%"
                    )
                if vertical_offset_pct > AVATAR_MAX_VERTICAL_OFFSET_PCT:
                    violations.append(
                        f"Avatar vertical offset {vertical_offset_pct:.2f}% > {AVATAR_MAX_VERTICAL_OFFSET_PCT:.1f}%"
                    )

    return {
        "ok": len(violations) == 0,
        "min_stroke_px": None if not math.isfinite(min_stroke_seen) else min_stroke_seen,
        "min_star_satellite_clearance_px": None if not math.isfinite(min_clearance_seen) else min_clearance_seen,
        "radial_occupancy_pct": radial_occupancy_pct,
        "vertical_offset_pct": vertical_offset_pct,
        "raster_checks_skipped_no_pil": not has_pil,
        "violations": violations,
    }


_HEX_COLOR_RE = re.compile(r"^#(?:[0-9A-Fa-f]{3}|[0-9A-Fa-f]{6})$")


def _brand_norm_hex(raw: str | None) -> str | None:
    """Normalize a valid 3- or 6-digit hex color string to uppercase ``#RRGGBB``."""
    if not raw:
        return None
    s = str(raw).strip()
    if not _HEX_COLOR_RE.match(s):
        return None
    if len(s) == 4:
        s = "#" + "".join(ch * 2 for ch in s[1:])
    return s.upper()


def _brand_extract_rendered_colors(elem: ET.Element, *, skip_glint: bool = False) -> list[str]:
    """Collect unique rendered hex fill/stroke colors from an SVG element tree (excluding <defs>)."""
    seen: list[str] = []
    for node in elem.iter():
        tag = _brand_local_tag(node.tag)
        if tag in ("defs", "mask"):
            continue
        for attr in ("fill", "stroke"):
            col = _brand_norm_hex(node.attrib.get(attr))
            if col and (not skip_glint or col != "#ECFDF5") and col not in seen:
                seen.append(col)
    return seen


_BRAND_AVATAR_INTERNAL_GROUPS: tuple[str, ...] = (
    "orbitBack",
    "emblemCore",
    "orbitFront",
    "satelliteNode",
)


def brand_audit_emblem_color_parity(brand_dir: Path = BRAND_ASSETS_DIR) -> dict[str, Any]:
    """Verify #bannerEmblem rendered colors in both banner SVGs match logo_final.svg's emblem colors."""
    violations: list[str] = []
    logo_svg = brand_dir / "logo_final.svg"
    if not logo_svg.is_file():
        return {"ok": False, "logo_colors": [], "banner_colors": {}, "violations": [f"Missing {logo_svg}"]}
    try:
        logo_root = _brand_parse_svg_safe(logo_svg.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"ok": False, "logo_colors": [], "banner_colors": {}, "violations": [f"logo_final.svg invalid: {exc}"]}

    logo_by_id = {e.attrib["id"]: e for e in logo_root.iter() if "id" in e.attrib}
    logo_colors_set: set[str] = set()
    for gid in _BRAND_AVATAR_INTERNAL_GROUPS:
        grp = logo_by_id.get(gid)
        if grp is not None:
            logo_colors_set.update(_brand_extract_rendered_colors(grp))
    if not logo_colors_set:
        violations.append("logo_final.svg: no internal emblem colors found for parity check")

    banner_colors: dict[str, list[str]] = {}
    for fname in ("banner_youtube.svg", "banner_facebook.svg"):
        b_svg = brand_dir / fname
        if not b_svg.is_file():
            violations.append(f"Missing {fname} for emblem color parity check")
            continue
        try:
            b_root = _brand_parse_svg_safe(b_svg.read_text(encoding="utf-8"))
        except Exception as exc:
            violations.append(f"{fname}: unsafe or invalid SVG ({exc})")
            continue
        b_by_id = {e.attrib["id"]: e for e in b_root.iter() if "id" in e.attrib}
        emb = b_by_id.get("bannerEmblem")
        if emb is None:
            violations.append(f"{fname}: missing #bannerEmblem for emblem color parity check")
            continue
        b_set = set(_brand_extract_rendered_colors(emb))
        banner_colors[fname] = sorted(b_set)
        if BRAND_COLOR_STAR_BLUE.upper() not in b_set:
            violations.append(
                f"{fname}: #bannerEmblem missing required exact pure blue {BRAND_COLOR_STAR_BLUE} star fill"
            )
        emb_polys = [p for p in emb.iter() if _brand_local_tag(p.tag) == "polygon"]
        has_stroked_main_star = False
        has_blue_companion_star = False
        for poly in emb_polys:
            nums = re.findall(r"[-+]?\d*\.?\d+", poly.attrib.get("points", ""))
            if len(nums) != 20:
                continue
            p_fill = str(poly.attrib.get("fill", "")).strip().upper()
            p_stroke = str(poly.attrib.get("stroke", "")).strip().upper()
            if p_fill == BRAND_COLOR_STAR_BLUE.upper() and p_stroke == BRAND_COLOR_STAR_STROKE.upper():
                has_stroked_main_star = True
            elif p_fill == BRAND_COLOR_STAR_BLUE.upper() and not p_stroke:
                has_blue_companion_star = True
        if not has_stroked_main_star:
            violations.append(
                f"{fname}: #bannerEmblem 5-pointed star missing {BRAND_COLOR_STAR_BLUE} fill + {BRAND_COLOR_STAR_STROKE} stroke"
            )
        if not has_blue_companion_star:
            violations.append(
                f"{fname}: #bannerEmblem missing pure blue ({BRAND_COLOR_STAR_BLUE}) companion star inside orbital ring circle"
            )
        if logo_colors_set and b_set != logo_colors_set:
            missing = sorted(logo_colors_set - b_set)
            extra = sorted(b_set - logo_colors_set)
            violations.append(
                f"{fname}: #bannerEmblem color drift vs logo_final.svg "
                f"(missing={missing}, extra={extra})"
            )

    return {
        "ok": len(violations) == 0,
        "logo_colors": sorted(logo_colors_set),
        "banner_colors": banner_colors,
        "violations": violations,
    }


def brand_audit_contrast_pairs(brand_dir: Path = BRAND_ASSETS_DIR) -> dict[str, Any]:
    """Parse actual rendered SVG fill/stroke colors and validate dual WCAG 2.2 + APCA contrast."""
    pairs: list[tuple[str, str, str, float, float]] = []
    violations: list[str] = []

    # 1. Avatar SVG (logo_final.svg): real backdrop, real perimeter ring (or unbordered backdrop), and all internal fills
    logo_svg = brand_dir / "logo_final.svg"
    if not logo_svg.is_file():
        violations.append(f"Missing SVG for contrast audit: {logo_svg}")
    else:
        try:
            av_root = _brand_parse_svg_safe(logo_svg.read_text(encoding="utf-8"))
        except Exception as exc:
            violations.append(f"logo_final.svg: unsafe or invalid SVG ({exc})")
            av_root = None

        if av_root is not None:
            av_by_id = {e.attrib["id"]: e for e in av_root.iter() if "id" in e.attrib}
            bg_group = av_by_id.get("flatBackdrop")
            av_bg: str | None = None
            if bg_group is not None:
                for child in bg_group:
                    if _brand_local_tag(child.tag) == "rect":
                        av_bg = _brand_norm_hex(child.attrib.get("fill"))
                        if av_bg:
                            break
            if av_bg is None:
                for child in av_root:
                    if _brand_local_tag(child.tag) == "rect":
                        av_bg = _brand_norm_hex(child.attrib.get("fill"))
                        if av_bg:
                            break
            if av_bg is None:
                violations.append("logo_final.svg: missing solid hex backdrop fill")
            else:
                pairs.append(("avatar_backdrop_on_light_ui", av_bg, LIGHT_UI_BG, WCAG_AA_LARGE, APCA_LC_LARGE))

                seen_internal: list[str] = []
                for gid in _BRAND_AVATAR_INTERNAL_GROUPS:
                    grp = av_by_id.get(gid)
                    if grp is not None:
                        for col in _brand_extract_rendered_colors(grp):
                            if col not in seen_internal:
                                seen_internal.append(col)
                if not seen_internal:
                    violations.append("logo_final.svg: no internal emblem colors found")
                for col in seen_internal:
                    slug = col.lstrip("#").lower()
                    pairs.append((f"avatar_fill_{slug}_on_bg", col, av_bg, WCAG_AA_LARGE, APCA_LC_LARGE))
                    pairs.append((f"avatar_fill_{slug}_on_youtube_dark", col, YOUTUBE_DARK_UI_BG, WCAG_AA_LARGE, APCA_LC_LARGE))
                    pairs.append((f"avatar_fill_{slug}_on_facebook_dark", col, FACEBOOK_DARK_UI_BG, WCAG_AA_LARGE, APCA_LC_LARGE))

                sat_grp = av_by_id.get("satelliteNode")
                if sat_grp is not None:
                    sat_circle = next((n for n in sat_grp.iter() if _brand_local_tag(n.tag) == "circle"), None)
                    sat_poly = next((n for n in sat_grp.iter() if _brand_local_tag(n.tag) == "polygon"), None)
                    sat_bg = _brand_norm_hex(sat_circle.attrib.get("fill")) if sat_circle is not None else None
                    sat_fg = _brand_norm_hex(sat_poly.attrib.get("fill")) if sat_poly is not None else None
                    if sat_fg and sat_bg:
                        pairs.append(("avatar_satellite_star_on_circle", sat_fg, sat_bg, WCAG_AA_LARGE, APCA_LC_LARGE))

    # 2. Banner SVGs (banner_youtube.svg & banner_facebook.svg): actual rendered band, title, schedule, rule/divider
    for plat, fname in (("youtube", "banner_youtube.svg"), ("facebook", "banner_facebook.svg")):
        b_svg = brand_dir / fname
        if not b_svg.is_file():
            violations.append(f"Missing SVG for contrast audit: {b_svg}")
            continue
        try:
            b_root = _brand_parse_svg_safe(b_svg.read_text(encoding="utf-8"))
        except Exception as exc:
            violations.append(f"{fname}: unsafe or invalid SVG ({exc})")
            continue
        b_by_id = {e.attrib["id"]: e for e in b_root.iter() if "id" in e.attrib}
        band_el = b_by_id.get("bannerBand")
        if band_el is None:
            band_el = b_by_id.get("canvasBase")
        band_bg = _brand_norm_hex(band_el.attrib.get("fill")) if band_el is not None else None
        if band_bg is None:
            violations.append(f"{fname}: missing solid hex #bannerBand/#canvasBase fill")
            continue

        for gid, pair_slug, min_w, min_a in (
            ("heroTitleText", "hero_title", 7.0, APCA_LC_FLUENT_BODY),
            ("editorialPillarsText", "pillars", WCAG_AA_NORMAL, APCA_LC_BODY),
        ):
            el = b_by_id.get(gid)
            fg = _brand_norm_hex(el.attrib.get("fill")) if el is not None else None
            if fg is None:
                violations.append(f"{fname}: missing hex fill on #{gid}")
            else:
                pairs.append((f"banner_{plat}_{pair_slug}_on_band", fg, band_bg, min_w, min_a))

        for acc_id in ("bandRuleTop", "rtlDivider"):
            acc_el = b_by_id.get(acc_id)
            acc_fg = _brand_norm_hex(acc_el.attrib.get("fill")) if acc_el is not None else None
            if acc_fg is not None:
                pairs.append((f"banner_{plat}_{acc_id}_on_band", acc_fg, band_bg, WCAG_AA_LARGE, APCA_LC_LARGE))

        pillar_dots = [
            elem
            for elem in b_root.iter()
            if _brand_local_tag(elem.tag) == "circle"
            and "pillarDot" in elem.attrib.get("class", "").split()
        ]
        if not pillar_dots:
            violations.append(f"{fname}: missing .pillarDot <circle> separator elements")
        else:
            seen_dot_fills: list[str] = []
            for dot_el in pillar_dots:
                dot_fg = _brand_norm_hex(dot_el.attrib.get("fill"))
                if dot_fg is None:
                    violations.append(f"{fname}: .pillarDot <circle> missing solid hex fill")
                elif dot_fg not in seen_dot_fills:
                    seen_dot_fills.append(dot_fg)
            for dot_idx, dot_fg in enumerate(seen_dot_fills):
                dot_label = (
                    f"banner_{plat}_pillar_dot_on_band"
                    if dot_idx == 0
                    else f"banner_{plat}_pillar_dot_{dot_fg.lstrip('#').lower()}_on_band"
                )
                pairs.append((dot_label, dot_fg, band_bg, WCAG_AA_LARGE, APCA_LC_LARGE))

    results: list[dict[str, Any]] = []
    exempt_star_blue = BRAND_COLOR_STAR_BLUE.upper()
    for label, fg, bg, min_wcag, min_apca in pairs:
        wcag = round(contrast_ratio(fg, bg), 2)
        apca = round(abs(apca_contrast(fg, bg)), 2)
        is_exempt = label.startswith("avatar_fill_") and fg.upper() == exempt_star_blue
        ok = True if is_exempt else (wcag >= min_wcag and apca >= min_apca)
        entry: dict[str, Any] = {
            "pair": label,
            "fg": fg,
            "bg": bg,
            "wcag": wcag,
            "apca_abs": apca,
            "min_wcag": min_wcag,
            "min_apca": min_apca,
            "ok": ok,
        }
        if is_exempt:
            entry["exempt"] = True
            entry["exempt_reason"] = f"user-mandated exact pure blue {BRAND_COLOR_STAR_BLUE} 5-pointed star fill"
        results.append(entry)
        if not ok:
            violations.append(
                f"{label} ({fg} on {bg}): WCAG={wcag:.2f} (need >= {min_wcag}), "
                f"APCA |Lc|={apca:.2f} (need >= {min_apca})"
            )
    return {"ok": len(violations) == 0, "pairs": results, "violations": violations}


def brand_audit_png_masters_and_downscale(brand_dir: Path = BRAND_ASSETS_DIR) -> dict[str, Any]:
    """Verify all 4 PNG masters exist with exact dimensions, sRGB ICC profiles, and crisp downscale legibility."""
    violations: list[str] = []
    files_report: dict[str, Any] = {}
    has_pil = _brand_has_pil()

    for _svg_name, png_name, exp_w, exp_h, expect_alpha in BRAND_PNG_SPECS:
        png_path = brand_dir / png_name
        if not png_path.is_file():
            violations.append(f"Missing PNG master: {png_name}")
            files_report[png_name] = {"ok": False, "exists": False}
            continue
        hdr = _brand_read_png_header_chunks(png_path)
        if has_pil:
            with safe_open_image(png_path) as img:
                w, h = img.size
                mode = img.mode
                icc_bytes = len(img.info.get("icc_profile") or b"") or int(hdr["icc_bytes"])
        else:
            w, h = hdr["size"]
            mode = hdr["mode"]
            icc_bytes = int(hdr["icc_bytes"])
        cicp = hdr["cicp"]
        has_icc = bool(hdr["has_iccp"]) or icc_bytes > 0
        has_srgb = bool(hdr["has_srgb"])
        srgb_intent = hdr["srgb_intent"]
        valid_srgb = has_srgb and isinstance(srgb_intent, int) and 0 <= srgb_intent <= 3
        dual_iccp_srgb = bool(hdr["dual_iccp_srgb"]) or (has_icc and has_srgb)
        has_cicp = cicp == BRAND_PNG_CICP_SRGB
        f_ok = True
        if (w, h) != (exp_w, exp_h):
            violations.append(f"{png_name}: expected {exp_w}x{exp_h}, got {w}x{h}")
            f_ok = False
        if dual_iccp_srgb:
            violations.append(f"{png_name}: invalid PNG with both iCCP and sRGB chunks (W3C PNG forbids dual iCCP+sRGB)")
            f_ok = False
        elif has_srgb and not valid_srgb:
            violations.append(f"{png_name}: invalid PNG sRGB chunk rendering intent (expected 0..3, got {srgb_intent!r})")
            f_ok = False
        elif not valid_srgb and not has_icc:
            violations.append(f"{png_name}: missing PNG sRGB fallback chunk or embedded sRGB ICC profile")
            f_ok = False
        if not has_cicp:
            violations.append(
                f"{png_name}: missing or non-sRGB PNG Third Edition cICP chunk "
                f"(expected {list(BRAND_PNG_CICP_SRGB)}, got {list(cicp) if cicp else None})"
            )
            f_ok = False
        if expect_alpha and mode != "RGBA":
            violations.append(f"{png_name}: expected RGBA transparency, got {mode}")
            f_ok = False
        size_bytes = png_path.stat().st_size
        max_bytes = BRAND_PNG_MAX_BYTES.get(png_name)
        if max_bytes is not None and size_bytes > max_bytes:
            violations.append(
                f"{png_name}: file size {size_bytes:,} bytes ({size_bytes / (1024 * 1024):.2f} MB) "
                f"exceeds YouTube Studio cap of {max_bytes:,} bytes ({max_bytes // (1024 * 1024)} MB)"
            )
            f_ok = False
        files_report[png_name] = {
            "ok": f_ok,
            "size": [w, h],
            "mode": mode,
            "size_bytes": size_bytes,
            "max_bytes": max_bytes,
            "icc_bytes": icc_bytes,
            "has_srgb": has_srgb,
            "srgb_intent": srgb_intent,
            "dual_iccp_srgb": dual_iccp_srgb,
            "cicp_srgb": has_cicp,
        }

    # Multi-scale Lanczos downscale sharpness check on avatar (48x48 and 98x98)
    downscale_metrics: dict[str, Any] = {}
    avatar_png = brand_dir / "logo_avatar_1080.png"
    if has_pil and avatar_png.is_file():
        from PIL import Image, ImageFilter

        with safe_open_image(avatar_png) as img:
            rgb = img.convert("RGB")
            for sz in (48, 98):
                ds = rgb.resize((sz, sz), Image.Resampling.LANCZOS)
                ch_edges = [ch.filter(ImageFilter.FIND_EDGES).tobytes() for ch in ds.split()]
                edge_vals = [max(r, g, b) for r, g, b in zip(*ch_edges)]
                mean_edge = sum(edge_vals) / max(1, len(edge_vals))
                downscale_metrics[f"{sz}x{sz}"] = {"mean_edge_energy": round(mean_edge, 2)}
                if mean_edge < 12.0:
                    violations.append(
                        f"logo_avatar_1080.png downscale {sz}x{sz} mean_edge_energy={mean_edge:.2f} < 12.0"
                    )

            # Optional SSIMULACRA2 check when binary is installed
            s2_bin = shutil.which("ssimulacra2")
            if s2_bin:
                tmp_ref: Path | None = None
                tmp_rt: Path | None = None
                try:
                    ds98 = rgb.resize((98, 98), Image.Resampling.LANCZOS)
                    rt98 = ds98.resize((1080, 1080), Image.Resampling.LANCZOS)
                    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f1:
                        tmp_ref = Path(f1.name)
                    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f2:
                        tmp_rt = Path(f2.name)
                    rgb.save(tmp_ref)
                    rt98.save(tmp_rt)
                    res = run_subprocess(
                        [s2_bin, str(tmp_ref), str(tmp_rt)],
                        check=False,
                        timeout=BRAND_SUBPROCESS_TIMEOUT,
                    )
                    if res.returncode == 0 and res.stdout.strip():
                        downscale_metrics["ssimulacra2_98_roundtrip"] = float(res.stdout.strip().splitlines()[-1])
                except Exception:
                    pass
                finally:
                    if tmp_ref is not None:
                        tmp_ref.unlink(missing_ok=True)
                    if tmp_rt is not None:
                        tmp_rt.unlink(missing_ok=True)

    return {
        "ok": len(violations) == 0,
        "files": files_report,
        "downscale": downscale_metrics,
        "raster_checks_skipped_no_pil": not has_pil,
        "violations": violations,
    }


def brand_run_qc(brand_dir: Path = BRAND_ASSETS_DIR) -> dict[str, Any]:
    """Run the full 7-dimension channel branding QC gate and return a structured report."""
    hygiene = {name: brand_audit_svg_hygiene(brand_dir / name) for name in BRAND_SVG_FILES}
    yt_safe = brand_audit_banner_safe_zones(brand_dir / "banner_youtube.svg", "youtube")
    fb_safe = brand_audit_banner_safe_zones(brand_dir / "banner_facebook.svg", "facebook")
    avatar_geo = brand_audit_avatar_geometry_and_strokes(
        brand_dir / "logo_final.svg",
        brand_dir / "logo_nobg.svg",
        brand_dir / "logo_nobg.png",
    )
    contrast = brand_audit_contrast_pairs(brand_dir)
    emblem_parity = brand_audit_emblem_color_parity(brand_dir)
    masters = brand_audit_png_masters_and_downscale(brand_dir)

    all_violations: list[str] = []
    for name, rep in hygiene.items():
        all_violations.extend(f"[{name}] {v}" for v in rep["violations"])
    all_violations.extend(f"[banner_youtube safe-zone] {v}" for v in yt_safe["violations"])
    all_violations.extend(f"[banner_facebook safe-zone] {v}" for v in fb_safe["violations"])
    all_violations.extend(f"[avatar geometry] {v}" for v in avatar_geo["violations"])
    all_violations.extend(f"[contrast] {v}" for v in contrast["violations"])
    all_violations.extend(f"[emblem parity] {v}" for v in emblem_parity["violations"])
    all_violations.extend(f"[png masters] {v}" for v in masters["violations"])

    return {
        "ok": len(all_violations) == 0,
        "brand_dir": str(brand_dir),
        "hygiene": hygiene,
        "safe_zones": {"youtube": yt_safe, "facebook": fb_safe},
        "avatar_geometry": avatar_geo,
        "contrast": contrast,
        "emblem_parity": emblem_parity,
        "png_masters": masters,
        "raster_checks_skipped_no_pil": bool(
            avatar_geo.get("raster_checks_skipped_no_pil")
            or masters.get("raster_checks_skipped_no_pil")
        ),
        "violations": all_violations,
    }


# ---------------------------------------------------------------------------
# 6. CLI Entry Point (`manim-brand` / `python3 pipeline/brand_assets.py`)
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Channel branding SVG compiler, sRGB PNG master exporter & automated QC gate."
    )
    parser.add_argument(
        "--brand-dir",
        type=Path,
        default=BRAND_ASSETS_DIR,
        help="Path to channel branding assets directory (default: assets/brand).",
    )
    parser.add_argument(
        "--compile-svgs",
        action="store_true",
        help="Parametrically compile all 4 brand SVGs cleanly from scratch with outlined Arabic typography.",
    )
    parser.add_argument(
        "--export",
        action="store_true",
        help="Export all 4 sRGB ICC-profile-embedded PNG masters in assets/brand/.",
    )
    parser.add_argument(
        "--qc",
        action="store_true",
        help="Run the 7-dimension channel branding QC gate (exits non-zero on any failure).",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print machine-readable JSON output for --qc.",
    )
    args = parser.parse_args(argv)

    do_compile = args.compile_svgs
    do_export = args.export
    do_qc = args.qc
    if not (do_compile or do_export or do_qc):
        do_export = True

    if do_compile:
        written = brand_compile_all_svgs(args.brand_dir)
        if not args.json:
            for name, path in written.items():
                print(f"[brand-assets] Compiled SVG: {name} -> {path}")

    if do_export:
        if not do_compile:
            written = brand_compile_avatar_svgs(args.brand_dir)
            if not args.json:
                for name, path in written.items():
                    print(f"[brand-assets] Compiled SVG: {name} -> {path}")
        exported = brand_export_all_pngs(args.brand_dir)
        if not args.json:
            for name, path in exported.items():
                print(f"[brand-assets] Exported sRGB PNG: {name} -> {path}")

    if do_qc:
        report = brand_run_qc(args.brand_dir)
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            av = report["avatar_geometry"]
            print(
                f"[qc-brand] Avatar radial occupancy: {av['radial_occupancy_pct']:.2f}% "
                f"(max {AVATAR_MAX_RADIAL_OCCUPANCY_PCT:.1f}%), "
                f"vertical offset: {av['vertical_offset_pct']:.2f}% "
                f"(max {AVATAR_MAX_VERTICAL_OFFSET_PCT:.1f}%), "
                f"min stroke: {av['min_stroke_px']}px"
            )
            if report["ok"]:
                print("[qc-brand] PASS — all 7 channel branding quality dimensions passed.")
            else:
                print(f"[qc-brand] FAIL — {len(report['violations'])} violation(s):")
                for v in report["violations"]:
                    print(f"  - {v}")
        return 0 if report["ok"] else 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
