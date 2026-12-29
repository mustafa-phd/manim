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
import io
import json
import math
import random
import re
import shutil
import site
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    site.addsitedir(str(Path(__file__).resolve().parent.parent))

from components.icons import sanitize_svg_markup
from pipeline.common import _atomic_write_text, rasterize_svg, run_subprocess
from components.tokens import (
    APCA_LC_BODY,
    APCA_LC_FLUENT_BODY,
    APCA_LC_LARGE,
    WCAG_AA_LARGE,
    WCAG_AA_NORMAL,
    C,
    apca_contrast,
    contrast_ratio,
)

BRAND_REPO_ROOT = Path(__file__).resolve().parent.parent
BRAND_ASSETS_DIR = BRAND_REPO_ROOT / "assets" / "brand"

# Canonical channel copy (strictly standard Arabic letters only)
BRAND_CHANNEL_TITLE_AR = "الفرقدي العراقي"
BRAND_SCHEDULE_TEXT_AR = "فيديو جديد: الثلاثاء والسبت"

# Forbidden non-standard Arabic letters and disallowed transliteration
BRAND_FORBIDDEN_ARABIC_CHARS = ("پ", "چ", "گ", "ژ", "ڤ")
BRAND_FORBIDDEN_SUBSTRINGS = ("غوغل",)

# Dark & Light UI feed backgrounds for avatar perimeter contrast verification
YOUTUBE_DARK_UI_BG = "#0F0F0F"
FACEBOOK_DARK_UI_BG = "#18191A"
LIGHT_UI_BG = "#FFFFFF"

# Canonical brand palette tokens (sourced from components/tokens.py)
BRAND_COLOR_BG_CORE = C.BG                  # #12002B
BRAND_COLOR_WALL_BG = "#1B063B"             # Flat 2D architectural banner safe-zone band
BRAND_COLOR_BORDER = C.BORDER               # #B5A6D4 (banner rules)
BRAND_COLOR_AVATAR_BG = C.BG                # #12002B (WCAG 19.80:1, APCA 107.4 on #FFFFFF)
BRAND_COLOR_TIER1 = C.GOLD                  # #F0B429 (canonical secondary gold; WCAG 10.62:1, APCA 67.1 on #12002B)
BRAND_COLOR_RELIEF_LIT = "#D09B8A"          # Luminous warm gold-to-indigo bridge (WCAG 8.24:1, APCA 54.3 on #12002B)
BRAND_COLOR_RIM = "#A78BFA"                 # Luminous indigo summit (WCAG 7.28:1, APCA 48.9 on #12002B)
BRAND_COLOR_GOLD_GLOW = C.GOLD_LIGHT        # #FFD166 (inner stop for secondary gold radial glow behind emblem)
BRAND_COLOR_STAR_OUTER = C.CREAM            # #FFF7E6 (WCAG 18.57:1, APCA 102.5 on #12002B)
BRAND_COLOR_ORBIT_RING = BRAND_COLOR_RIM    # #A78BFA (matches Tier 3 summit; WCAG 7.28:1, APCA 48.9 on #12002B)
BRAND_COLOR_ORBIT = C.ACCENT                # #80C7EE
BRAND_COLOR_ORBIT_LIGHT = C.SKY_LIGHT       # #7DD3FC (WCAG 11.88:1, APCA 73.2 on #12002B)
BRAND_COLOR_SATELLITE = "#4DA6FF"           # Vivid royal blue node (WCAG 7.74:1, APCA 51.8 on #12002B; APCA 49.7 on #FFFFFF)
BRAND_COLOR_SATELLITE_GLINT = "#F0F9FF"     # Crisp ice-white inner 4-point star glint
BRAND_COLOR_GREEN = C.GREEN                 # #4ADE80 (banner schedule text/dot)
BRAND_COLOR_HERO_TEXT = "#F5F2FF"           # WCAG 12.57:1, APCA 95.6 on #37196B

# Mobile 360px viewport legibility floor
MOBILE_VIEWPORT_WIDTH_PX = 360.0
MOBILE_MIN_GLYPH_HEIGHT_PX = 12.0

# Safe-zone bounds
YT_CANVAS = (2560, 1440)
YT_MOBILE_SAFE = (507.0, 508.5, 2053.0, 931.5)   # 1546x423 centered
YT_TV_SAFE = (256.0, 144.0, 2304.0, 1296.0)      # 10% EBU R95 / SMPTE ST 2046-1

FB_CANVAS = (1640, 924)
FB_SAFE = (180.0, 150.0, 1460.0, 774.0)

AVATAR_CANVAS = (1080, 1080)
AVATAR_RADIUS = 540.0
AVATAR_MAX_RADIAL_OCCUPANCY_PCT = 85.0
AVATAR_MAX_VERTICAL_OFFSET_PCT = 3.0
AVATAR_MIN_STROKE_PX = 24.0

# Canonical ascending orbital trajectory for the channel emblem (shared with components/layout.py)
AVATAR_ORBIT_CX = 540.0
AVATAR_ORBIT_CY = 564.0
AVATAR_ORBIT_RX = 406.0
AVATAR_ORBIT_RY = 130.0
AVATAR_ORBIT_ROT_DEG = -22.0
AVATAR_ORBIT_START_THETA_DEG = 42.0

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

BRAND_SUBPROCESS_TIMEOUT = 60

# ---------------------------------------------------------------------------
# 1. Arabic Font Resolution & HarfBuzz RTL Path Outlining
# ---------------------------------------------------------------------------

def _brand_find_kufi_font(weight: str) -> Path:
    """Locate Noto Kufi Arabic TTF font for the requested weight (Black or Bold)."""
    weight_norm = weight.strip().lower()
    if weight_norm not in ("black", "bold", "extrabold", "regular"):
        raise ValueError(f"Unsupported Noto Kufi Arabic weight: {weight!r}")
    cap = {
        "black": "Black",
        "bold": "Bold",
        "extrabold": "ExtraBold",
        "regular": "Regular",
    }[weight_norm]
    candidates = [
        Path(f"/usr/share/fonts/truetype/noto/NotoKufiArabic-{cap}.ttf"),
        Path(f"/usr/local/share/fonts/NotoKufiArabic-{cap}.ttf"),
        BRAND_REPO_ROOT / "assets" / "fonts" / f"NotoKufiArabic-{cap}.ttf",
    ]
    for cand in candidates:
        if cand.is_file():
            return cand
    fc_list = shutil.which("fc-list")
    if fc_list:
        res = run_subprocess(
            [fc_list, ":family=Noto Kufi Arabic", "file", "style"],
            check=False,
            timeout=15,
        )
        if res.returncode == 0:
            for line in res.stdout.splitlines():
                if cap.lower() in line.lower():
                    fpath = Path(line.split(":", 1)[0].strip())
                    if fpath.is_file():
                        return fpath
    raise FileNotFoundError(
        f"NotoKufiArabic-{cap}.ttf not found. Install fonts-noto-core / fonts-noto-extra."
    )


def brand_shape_arabic_to_svg_paths(
    text: str,
    *,
    font_weight: str = "Black",
    font_size: float = 100.0,
    center_x: float = 0.0,
    center_y: float = 0.0,
) -> tuple[list[str], tuple[float, float, float, float]]:
    """Shape Arabic RTL text via HarfBuzz + fontTools into connected SVG ``<path>`` d strings.

    Returns ``(path_d_list, (x0, y0, x1, y1))`` centered optically on ``(center_x, center_y)``.
    """
    import uharfbuzz as hb
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.ttLib import TTFont

    font_path = _brand_find_kufi_font(font_weight)
    font_bytes = font_path.read_bytes()

    hb_blob = hb.Blob(font_bytes)
    hb_face = hb.Face(hb_blob)
    hb_font = hb.Font(hb_face)
    upem = hb_face.upem
    hb_font.scale = (upem, upem)

    buf = hb.Buffer()
    buf.add_str(text)
    buf.direction = "rtl"
    buf.script = "Arab"
    buf.language = "ar"
    hb.shape(hb_font, buf)

    tt_font = TTFont(io.BytesIO(font_bytes))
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
        return [], (center_x, center_y, center_x, center_y)

    raw_cx = (min_x + max_x) / 2.0
    raw_cy = (min_y + max_y) / 2.0
    dx = center_x - raw_cx
    dy = center_y - raw_cy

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


def _polar_star_points(
    cx: float,
    cy: float,
    *,
    rx: float,
    ry: float,
    waist: float,
) -> str:
    """Return a crisp flat 2D 4-point Polar Star polygon centered on ``(cx, cy)``."""
    return _pts_str([
        (cx, cy - ry),
        (cx + waist, cy - waist),
        (cx + rx, cy),
        (cx + waist, cy + waist),
        (cx, cy + ry),
        (cx - waist, cy + waist),
        (cx - rx, cy),
        (cx - waist, cy - waist),
    ])


def _brand_avatar_geometry_tokens() -> dict[str, Any]:
    """Compute flat 2D Ziggurat, ascending orbit, and twin polar star geometry for the 1080x1080 emblem."""
    cx = 540.0
    ocx, ocy = AVATAR_ORBIT_CX, AVATAR_ORBIT_CY
    rx, ry, rot_deg = AVATAR_ORBIT_RX, AVATAR_ORBIT_RY, AVATAR_ORBIT_ROT_DEG
    lx, ly = _brand_orbit_point(ocx, ocy, rx, ry, rot_deg, 180.0)
    rx_pt, ry_pt = _brand_orbit_point(ocx, ocy, rx, ry, rot_deg, 0.0)
    cut_start_x, cut_start_y = _brand_orbit_point(ocx, ocy, rx, ry, rot_deg, 68.0)
    cut_end_x, cut_end_y = _brand_orbit_point(ocx, ocy, rx, ry, rot_deg, 134.0)
    sx, sy = AVATAR_ORBIT_START_X, AVATAR_ORBIT_START_Y

    tier3_path = (
        "M 454.00 372.00 H 626.00 L 648.00 486.00 H 566.00 "
        "V 418.00 H 514.00 V 486.00 H 432.00 Z"
    )
    tier2_left = _pts_str([(366.0, 510.0), (506.0, 510.0), (506.0, 654.0), (340.0, 654.0)])
    tier2_right = _pts_str([(574.0, 510.0), (714.0, 510.0), (740.0, 654.0), (574.0, 654.0)])
    tier1_path = (
        "M 304.00 678.00 H 776.00 L 802.00 884.00 H 616.00 "
        "V 732.00 H 464.00 V 884.00 H 278.00 Z"
    )
    portal_obelisk_pts = _pts_str([
        (cx, 756.0), (566.0, 788.0), (566.0, 884.0), (514.0, 884.0), (514.0, 788.0),
    ])
    return {
        "rx": rx, "ry": ry, "rot_deg": rot_deg,
        "lx": lx, "ly": ly, "rx_pt": rx_pt, "ry_pt": ry_pt,
        "cut_start_x": cut_start_x, "cut_start_y": cut_start_y,
        "cut_end_x": cut_end_x, "cut_end_y": cut_end_y,
        "sx": sx, "sy": sy,
        "tier1_path": tier1_path, "tier2_left": tier2_left,
        "tier2_right": tier2_right, "tier3_path": tier3_path,
        "portal_obelisk_pts": portal_obelisk_pts,
        "star_outer_pts": _polar_star_points(cx, 266.0, rx=62.0, ry=72.0, waist=17.0),
        "star_core_pts": _polar_star_points(cx, 266.0, rx=24.0, ry=28.0, waist=8.0),
        "sat_star_pts": _polar_star_points(0.0, 0.0, rx=24.0, ry=24.0, waist=7.0),
    }


def brand_compile_avatar_svg(*, transparent: bool = False) -> str:
    """Compile ``logo_final.svg`` or ``logo_nobg.svg`` (1080x1080) cleanly from scratch."""
    g = _brand_avatar_geometry_tokens()
    title_text = (
        "شعار قناة الفرقدي العراقي (خلفية شفافة)"
        if transparent
        else "شعار قناة الفرقدي العراقي"
    )
    desc_text = (
        "شعار الفرقدي العراقي بخلفية شفافة: زقورة معمارية هندسية مسطحة ثنائية الأبعاد بتدرج من الذهبي الثانوي إلى النيلي يعلوها نجم الفرقد القطبي ويحيط بها مدار نيلي صاعد بلون الصف الأخير وكرة زرقاء."
        if transparent
        else "شعار الفرقدي العراقي: زقورة معمارية هندسية مسطحة ثنائية الأبعاد بتدرج من الذهبي الثانوي إلى النيلي يعلوها نجم الفرقد القطبي ويحيط بها مدار نيلي صاعد بلون الصف الأخير وكرة زرقاء مع توهج ذهبي ثانوي ناعم على خلفية نيلية داكنة."
    )
    glow_defs = ""
    bg_layer = ""
    if not transparent:
        glow_defs = f"""
    <!-- Soft Secondary Gold Radial Glow behind the Ziggurat Emblem -->
    <radialGradient id="goldEmblemGlow" cx="50%" cy="52%" r="48%" fx="50%" fy="52%">
      <stop offset="0%" stop-color="{BRAND_COLOR_GOLD_GLOW}" stop-opacity="0.34" />
      <stop offset="36%" stop-color="{BRAND_COLOR_TIER1}" stop-opacity="0.20" />
      <stop offset="68%" stop-color="{BRAND_COLOR_TIER1}" stop-opacity="0.06" />
      <stop offset="100%" stop-color="{BRAND_COLOR_AVATAR_BG}" stop-opacity="0" />
    </radialGradient>"""
        bg_layer = f"""
  <!-- 1. DARK INDIGO BACKDROP & SOFT SECONDARY GOLD RADIAL GLOW -->
  <g id="flatBackdrop">
    <rect width="1080" height="1080" fill="{BRAND_COLOR_AVATAR_BG}" />
    <rect id="goldGlowLayer" width="1080" height="1080" fill="url(#goldEmblemGlow)" />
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

  <defs>{glow_defs}
    <!-- True SVG Alpha Knockout Masks (zero opaque collar fills/strokes) -->
    <mask id="orbitKnockoutMask" maskUnits="userSpaceOnUse" x="0" y="0" width="1080" height="1080">
      <rect x="0" y="0" width="1080" height="1080" fill="#FFFFFF" />
      <path
        d="M {g['cut_start_x']:.2f} {g['cut_start_y']:.2f} A {g['rx']:.0f} {g['ry']:.0f} {g['rot_deg']:.0f} 0 1 {g['cut_end_x']:.2f} {g['cut_end_y']:.2f}"
        fill="none"
        stroke="#000000"
        stroke-width="50"
        stroke-linecap="round"
      />
    </mask>
    <mask id="satelliteKnockoutMask" maskUnits="userSpaceOnUse" x="0" y="0" width="1080" height="1080">
      <rect x="0" y="0" width="1080" height="1080" fill="#FFFFFF" />
      <circle cx="{g['sx']:.2f}" cy="{g['sy']:.2f}" r="54" fill="#000000" />
    </mask>
  </defs>{bg_layer}

  <!-- 2. ASCENDING 2D ORBIT RING: BACK ARC (Passes behind the upper Ziggurat) -->
  <g id="orbitBack">
    <path
      d="M {g['lx']:.2f} {g['ly']:.2f} A {g['rx']:.0f} {g['ry']:.0f} {g['rot_deg']:.0f} 0 1 {g['rx_pt']:.2f} {g['ry_pt']:.2f}"
      fill="none"
      stroke="{BRAND_COLOR_ORBIT_RING}"
      stroke-width="28"
      stroke-linecap="round"
    />
  </g>

  <!-- 3. PURE 2D FLAT ARCHITECTURAL MESOPOTAMIAN ZIGGURAT SILHOUETTE -->
  <g id="zigguratTier1" mask="url(#orbitKnockoutMask)">
    <path d="{g['tier1_path']}" fill="{BRAND_COLOR_TIER1}" />
    <!-- Luminous 2D Pointed Digital Obelisk Beacon inside the Grand Sanctuary Portal -->
    <polygon points="{g['portal_obelisk_pts']}" fill="{BRAND_COLOR_ORBIT_LIGHT}" />
  </g>

  <g id="zigguratTier2" mask="url(#orbitKnockoutMask)">
    <polygon points="{g['tier2_left']}" fill="{BRAND_COLOR_RELIEF_LIT}" />
    <polygon points="{g['tier2_right']}" fill="{BRAND_COLOR_RELIEF_LIT}" />
  </g>

  <g id="zigguratTier3">
    <path d="{g['tier3_path']}" fill="{BRAND_COLOR_RIM}" />
  </g>

  <!-- 4. CROWNING 2D POLAR BEACON STAR ("الفرقد الأكبر" — Primary Guiding Star) -->
  <g id="polarBeaconStar">
    <polygon points="{g['star_outer_pts']}" fill="{BRAND_COLOR_STAR_OUTER}" />
    <polygon points="{g['star_core_pts']}" fill="{BRAND_COLOR_ORBIT_LIGHT}" />
  </g>

  <!-- 5. ASCENDING 2D ORBIT RING: FRONT ARC (True alpha gap around satellite node) -->
  <g id="orbitFront" mask="url(#satelliteKnockoutMask)">
    <path
      d="M {g['rx_pt']:.2f} {g['ry_pt']:.2f} A {g['rx']:.0f} {g['ry']:.0f} {g['rot_deg']:.0f} 0 1 {g['lx']:.2f} {g['ly']:.2f}"
      fill="none"
      stroke="{BRAND_COLOR_ORBIT_RING}"
      stroke-width="32"
      stroke-linecap="round"
    />
  </g>

  <!-- 6. COMPANION FARQAD ORBITAL NODE ("الفرقد الثاني" — Flat 2D Blue Satellite) -->
  <g id="satelliteNode" transform="translate({g['sx']:.2f}, {g['sy']:.2f})">
    <circle cx="0" cy="0" r="42" fill="{BRAND_COLOR_SATELLITE}" />
    <polygon points="{g['sat_star_pts']}" fill="{BRAND_COLOR_SATELLITE_GLINT}" />
  </g>
</svg>
"""


# ---------------------------------------------------------------------------
# 3. Parametric Flat 2D Banner Compiler (banner_youtube.svg & banner_facebook.svg)
# ---------------------------------------------------------------------------

def _brand_ziggurat_emblem_markup(
    cx: float,
    cy: float,
    scale: float,
    *,
    suffix: str,
) -> tuple[str, str, tuple[float, float, float, float]]:
    """Render the unified flat 2D Ziggurat + 4-point Polar Star + Orbit emblem in native coordinates.

    Returns ``(mask_defs_xml, emblem_group_xml, (x0, y0, x1, y1))`` with zero gradients and zero glows.
    """
    def _tx(x: float) -> float:
        return round(cx + (x - 540.0) * scale, 2)

    def _ty(y: float) -> float:
        return round(cy + (y - 539.0) * scale, 2)

    def _tpts(pts: list[tuple[float, float]]) -> str:
        return _pts_str([(_tx(px), _ty(py)) for px, py in pts])

    ocx, ocy = AVATAR_ORBIT_CX, AVATAR_ORBIT_CY
    rx_raw, ry_raw, rot_deg = AVATAR_ORBIT_RX, AVATAR_ORBIT_RY, AVATAR_ORBIT_ROT_DEG
    rx = round(rx_raw * scale, 2)
    ry = round(ry_raw * scale, 2)
    lx, ly = _brand_orbit_point(ocx, ocy, rx_raw, ry_raw, rot_deg, 180.0)
    rx_pt, ry_pt = _brand_orbit_point(ocx, ocy, rx_raw, ry_raw, rot_deg, 0.0)
    cs_x, cs_y = _brand_orbit_point(ocx, ocy, rx_raw, ry_raw, rot_deg, 68.0)
    ce_x, ce_y = _brand_orbit_point(ocx, ocy, rx_raw, ry_raw, rot_deg, 134.0)
    sx_raw, sy_raw = AVATAR_ORBIT_START_X, AVATAR_ORBIT_START_Y

    sw_back = round(28.0 * scale, 2)
    sw_front = round(32.0 * scale, 2)
    sw_cut = round(50.0 * scale, 2)
    sat_r = round(42.0 * scale, 2)
    sat_cut_r = round(54.0 * scale, 2)

    # Exact bounding box of the scaled emblem in native banner coordinates
    bb_x0 = round(_tx(144.0), 2)
    bb_y0 = round(_ty(194.0), 2)
    bb_x1 = round(_tx(936.0), 2)
    bb_y1 = round(_ty(884.0), 2)
    bbox = (bb_x0, bb_y0, bb_x1, bb_y1)
    mask_pad = round(60.0 * scale, 2)
    mx0, my0 = round(bb_x0 - mask_pad, 2), round(bb_y0 - mask_pad, 2)
    mw, mh = round((bb_x1 - bb_x0) + 2.0 * mask_pad, 2), round((bb_y1 - bb_y0) + 2.0 * mask_pad, 2)

    tier3_pts = _tpts([
        (454.0, 372.0), (626.0, 372.0), (648.0, 486.0), (566.0, 486.0),
        (566.0, 418.0), (514.0, 418.0), (514.0, 486.0), (432.0, 486.0),
    ])
    tier2_left = _tpts([(366.0, 510.0), (506.0, 510.0), (506.0, 654.0), (340.0, 654.0)])
    tier2_right = _tpts([(574.0, 510.0), (714.0, 510.0), (740.0, 654.0), (574.0, 654.0)])
    tier1_pts = _tpts([
        (304.0, 678.0), (776.0, 678.0), (802.0, 884.0), (616.0, 884.0),
        (616.0, 732.0), (464.0, 732.0), (464.0, 884.0), (278.0, 884.0),
    ])
    obelisk_pts = _tpts([
        (540.0, 756.0), (566.0, 788.0), (566.0, 884.0), (514.0, 884.0), (514.0, 788.0),
    ])
    star_outer = _polar_star_points(_tx(540.0), _ty(266.0), rx=62.0 * scale, ry=72.0 * scale, waist=17.0 * scale)
    star_core = _polar_star_points(_tx(540.0), _ty(266.0), rx=24.0 * scale, ry=28.0 * scale, waist=8.0 * scale)
    sat_cx, sat_cy = _tx(sx_raw), _ty(sy_raw)
    sat_star = _polar_star_points(sat_cx, sat_cy, rx=24.0 * scale, ry=24.0 * scale, waist=7.0 * scale)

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
        <polygon points="{tier1_pts}" fill="{BRAND_COLOR_TIER1}" />
        <polygon points="{obelisk_pts}" fill="{BRAND_COLOR_ORBIT_LIGHT}" />
        <polygon points="{tier2_left}" fill="{BRAND_COLOR_RELIEF_LIT}" />
        <polygon points="{tier2_right}" fill="{BRAND_COLOR_RELIEF_LIT}" />
      </g>
      <polygon points="{tier3_pts}" fill="{BRAND_COLOR_RIM}" />
      <polygon points="{star_outer}" fill="{BRAND_COLOR_STAR_OUTER}" />
      <polygon points="{star_core}" fill="{BRAND_COLOR_ORBIT_LIGHT}" />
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
    """Generate deterministic flat 2D ambient stars strictly outside the central safe band."""
    rng = random.Random(20260401 + width * 13 + height)
    lines = [f'    <g id="ambientStars" fill="{BRAND_COLOR_HERO_TEXT}">']
    for idx in range(56):
        sx = round(rng.uniform(40.0, width - 40.0), 1)
        if idx % 2 == 0:
            sy = round(rng.uniform(24.0, max(40.0, band_y0 - 28.0)), 1)
        else:
            sy = round(rng.uniform(band_y1 + 28.0, max(band_y1 + 40.0, height - 24.0)), 1)
        r = round(rng.uniform(1.8, 3.4), 1)
        op = round(rng.uniform(0.20, 0.46), 2)
        lines.append(f'      <circle cx="{sx}" cy="{sy}" r="{r:.1f}" opacity="{op:.2f}" />')
    lines.append("    </g>")
    return "\n".join(lines)


def _brand_banner_platform_spec(platform: str) -> dict[str, Any]:
    """Return parametric canvas, safe-zone band, typography, and star layout config for YouTube or Facebook."""
    plat = platform.strip().lower()
    if plat == "youtube":
        return {
            "width": YT_CANVAS[0], "height": YT_CANVAS[1], "suffix": "Yt",
            "title_id": "bannerTitle", "desc_id": "bannerDesc",
            "title_ar": "الفرقدي العراقي — بانر يوتيوب الرسمي",
            "desc_ar": (
                "بانر قناة الفرقدي العراقي بهوية هندسية مسطحة ثنائية الأبعاد: شعار الزقورة ونجم الفرقد الرباعي "
                "يميناً وعنوان القناة وموعد النشر يساراً ضمن مناطق أمان يوتيوب الرسمية 2560×1440."
            ),
            "band_y": 508.5, "band_h": 423.0,
            "emblem_cx": 1810.0, "emblem_cy": 720.0, "emblem_scale": 0.46,
            "divider_x": 1584.0, "divider_y0": 588.0, "divider_y1": 852.0,
            "hero_font_size": 108.0, "hero_cx": 1045.0, "hero_cy": 668.0,
            "schedule_font_size": 56.0, "schedule_right_edge": 1512.0, "schedule_cy": 812.0,
            "dot_r": 10.0,
            "star_main_cfg": (376.0, 260.0, 44.0, 52.0, 12.0),
            "star_comp_cfg": (468.0, 212.0, 24.0, 28.0, 7.0),
        }
    if plat == "facebook":
        return {
            "width": FB_CANVAS[0], "height": FB_CANVAS[1], "suffix": "Fb",
            "title_id": "fbCoverTitle", "desc_id": "fbCoverDesc",
            "title_ar": "الفرقدي العراقي — غلاف فيسبوك الرسمي",
            "desc_ar": (
                "غلاف فيسبوك لقناة الفرقدي العراقي بهوية هندسية مسطحة ثنائية الأبعاد: شعار الزقورة ونجم الفرقد الرباعي "
                "يميناً وعنوان القناة وموعد النشر يساراً بإحداثيات أصلية 1640×924."
            ),
            "band_y": 150.0, "band_h": 624.0,
            "emblem_cx": 1260.0, "emblem_cy": 462.0, "emblem_scale": 0.44,
            "divider_x": 1048.0, "divider_y0": 334.0, "divider_y1": 590.0,
            "hero_font_size": 92.0, "hero_cx": 612.0, "hero_cy": 414.0,
            "schedule_font_size": 56.0, "schedule_right_edge": 1010.0, "schedule_cy": 536.0,
            "dot_r": 9.0,
            "star_main_cfg": (254.0, 224.0, 32.0, 38.0, 9.0),
            "star_comp_cfg": (324.0, 196.0, 18.0, 21.0, 5.5),
        }
    raise ValueError(f"Unsupported banner platform: {platform!r}")


def _brand_banner_typography_and_stars(cfg: dict[str, Any]) -> dict[str, Any]:
    """Build outlined Arabic typography groups and 4-point guiding Polar Star polygon strings."""
    hero_main_svg, _ = _brand_render_outlined_text_group(
        BRAND_CHANNEL_TITLE_AR,
        group_id="heroTitleText",
        fill=BRAND_COLOR_HERO_TEXT,
        font_weight="Black",
        font_size=cfg["hero_font_size"],
        center_x=cfg["hero_cx"],
        center_y=cfg["hero_cy"],
        aria_hidden=False,
        indent="    ",
    )
    _, raw_sched_bb = brand_shape_arabic_to_svg_paths(
        BRAND_SCHEDULE_TEXT_AR,
        font_weight="Bold",
        font_size=cfg["schedule_font_size"],
        center_x=0.0,
        center_y=0.0,
    )
    sched_w = raw_sched_bb[2] - raw_sched_bb[0]
    dot_r = cfg["dot_r"]
    dot_cx = cfg["schedule_right_edge"] - dot_r
    sched_cx = dot_cx - dot_r - 18.0 - (sched_w / 2.0)
    sched_text_svg, _ = _brand_render_outlined_text_group(
        BRAND_SCHEDULE_TEXT_AR,
        group_id="schedulePillText",
        fill=BRAND_COLOR_GREEN,
        font_weight="Bold",
        font_size=cfg["schedule_font_size"],
        center_x=sched_cx,
        center_y=cfg["schedule_cy"],
        aria_hidden=False,
        indent="      ",
    )
    sm_x, sm_y, sm_rx, sm_ry, sm_w = cfg["star_main_cfg"]
    sc_x, sc_y, sc_rx, sc_ry, sc_w = cfg["star_comp_cfg"]
    return {
        "hero_main_svg": hero_main_svg,
        "dot_cx": dot_cx,
        "sched_text_svg": sched_text_svg,
        "sm_bbox": f"{sm_x - sm_rx:.2f},{sm_y - sm_ry:.2f},{sm_x + sm_rx:.2f},{sm_y + sm_ry:.2f}",
        "sc_bbox": f"{sc_x - sc_rx:.2f},{sc_y - sc_ry:.2f},{sc_x + sc_rx:.2f},{sc_y + sc_ry:.2f}",
        "star_main_outer": _polar_star_points(sm_x, sm_y, rx=sm_rx, ry=sm_ry, waist=sm_w),
        "star_main_core": _polar_star_points(sm_x, sm_y, rx=sm_rx * 0.38, ry=sm_ry * 0.38, waist=sm_w * 0.45),
        "star_comp_outer": _polar_star_points(sc_x, sc_y, rx=sc_rx, ry=sc_ry, waist=sc_w),
        "star_comp_core": _polar_star_points(sc_x, sc_y, rx=sc_rx * 0.40, ry=sc_ry * 0.40, waist=sc_w * 0.45),
    }


def brand_compile_banner_svg(platform: str) -> str:
    """Parametrically compile flat 2D ``banner_youtube.svg`` or ``banner_facebook.svg``."""
    cfg = _brand_banner_platform_spec(platform)
    width, height = cfg["width"], cfg["height"]
    band_y, band_h = cfg["band_y"], cfg["band_h"]
    emblem_defs_xml, emblem_group_xml, _ = _brand_ziggurat_emblem_markup(
        cfg["emblem_cx"], cfg["emblem_cy"], cfg["emblem_scale"], suffix=cfg["suffix"],
    )
    parts = _brand_banner_typography_and_stars(cfg)
    starfield_svg = _brand_starfield_markup(width, height, band_y, band_y + band_h)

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

  <!-- 1. FLAT 2D COSMIC CANVAS ({width} x {height}) -->
  <g id="bannerCanvas">
    <rect id="canvasBase" width="{width}" height="{height}" fill="{BRAND_COLOR_BG_CORE}" />
{starfield_svg}
    <rect id="bannerBand" x="0" y="{band_y:.1f}" width="{width}" height="{band_h:.1f}" fill="{BRAND_COLOR_WALL_BG}" />
    <rect id="bandRuleTop" x="0" y="{band_y:.1f}" width="{width}" height="4" fill="{BRAND_COLOR_BORDER}" />
    <rect id="bandRuleBottom" x="0" y="{band_y + band_h - 4.0:.1f}" width="{width}" height="4" fill="{BRAND_COLOR_BORDER}" />
  </g>

  <!-- 2. GUIDING 4-POINT POLAR STARS ("الفرقدان") INSIDE SAFE ZONE -->
  <g id="guidingStars">
    <g id="starMain" data-bbox="{parts['sm_bbox']}">
      <polygon points="{parts['star_main_outer']}" fill="{BRAND_COLOR_HERO_TEXT}" />
      <polygon points="{parts['star_main_core']}" fill="{BRAND_COLOR_ORBIT_LIGHT}" />
    </g>
    <g id="starCompanion" data-bbox="{parts['sc_bbox']}">
      <polygon points="{parts['star_comp_outer']}" fill="{BRAND_COLOR_ORBIT_LIGHT}" />
      <polygon points="{parts['star_comp_core']}" fill="{BRAND_COLOR_HERO_TEXT}" />
    </g>
  </g>

  <!-- 3. BOXLESS RTL HERO COMPOSITION (Ziggurat Emblem RIGHT, Divider, Typography LEFT) -->
  <g id="bannerHero">
{emblem_group_xml}
    <rect
      id="rtlDivider"
      x="{cfg['divider_x'] - 2.0:.1f}"
      y="{cfg['divider_y0']:.1f}"
      width="4"
      height="{cfg['divider_y1'] - cfg['divider_y0']:.1f}"
      rx="2"
      fill="{BRAND_COLOR_ORBIT_LIGHT}"
    />
  </g>

  <!-- 4. OUTLINED ARABIC TYPOGRAPHY (Self-Contained HarfBuzz Vector Paths) -->
  <g id="outlinedTypography">
{parts['hero_main_svg']}
    <g id="scheduleLine">
      <circle id="scheduleDot" cx="{parts['dot_cx']:.2f}" cy="{cfg['schedule_cy']:.2f}" r="{cfg['dot_r']:.1f}" fill="{BRAND_COLOR_GREEN}" />
{parts['sched_text_svg']}
    </g>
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
# 4. Deterministic sRGB ICC-Embedded PNG Master Exporter
# ---------------------------------------------------------------------------

def brand_export_all_pngs(brand_dir: Path = BRAND_ASSETS_DIR) -> dict[str, Path]:
    """Export all 4 canonical sRGB ICC-profile-embedded PNG masters in ``assets/brand/``."""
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
            embed_srgb_icc=True,
            timeout=BRAND_SUBPROCESS_TIMEOUT,
        )
        exported[png_name] = png_path
    return exported


# ---------------------------------------------------------------------------
# 5. Seven-Dimension Automated Branding QC Gate
# ---------------------------------------------------------------------------

def _brand_local_tag(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def _brand_parse_float_attr(elem: ET.Element, name: str, default: float = 0.0) -> float:
    val = elem.attrib.get(name)
    if val is None:
        return default
    try:
        return float(str(val).strip().rstrip("px"))
    except ValueError:
        return default


def _brand_parse_points_bbox(points_str: str) -> tuple[float, float, float, float] | None:
    nums = [float(x) for x in re.findall(r"[-+]?\d*\.?\d+", points_str)]
    if len(nums) < 4:
        return None
    xs = nums[0::2]
    ys = nums[1::2]
    return min(xs), min(ys), max(xs), max(ys)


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

    # 4. Avatar-specific hygiene: no #avatarPerimeterRing band, gold radial glow on logo_final, pure alpha on logo_nobg
    if svg_path.name == "logo_final.svg":
        if any(e.attrib.get("id") == "avatarPerimeterRing" for e in root.iter()):
            violations.append("Forbidden outer circular band #avatarPerimeterRing found in logo_final.svg")
        has_radial_glow = any(_brand_local_tag(e.tag) == "radialGradient" for e in root.iter())
        if not has_radial_glow:
            violations.append("Missing secondary gold <radialGradient> glow in logo_final.svg")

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

    # 5. Banner-specific checks: aria-label, strict flat 2D (zero gradients/glows/5-pt stars/metopes), zero global scale
    if svg_path.name.startswith("banner_"):
        aria_labels = [e.attrib.get("aria-label", "") for e in root.iter() if e.attrib.get("aria-label")]
        if BRAND_CHANNEL_TITLE_AR not in aria_labels:
            violations.append(f"Missing aria-label={BRAND_CHANNEL_TITLE_AR!r} on outlined title group")
        if BRAND_SCHEDULE_TEXT_AR not in aria_labels:
            violations.append(f"Missing aria-label={BRAND_SCHEDULE_TEXT_AR!r} on outlined schedule group")
        grad_tags = [
            _brand_local_tag(e.tag)
            for e in root.iter()
            if _brand_local_tag(e.tag) in ("linearGradient", "radialGradient")
        ]
        if grad_tags:
            violations.append(f"Forbidden gradient elements in flat 2D banner: {len(grad_tags)}")
        for banned_token in ("fivePointStar", "starHalo", "greenOrbGlow", "heroTitleExtrusion", "metopeFrames"):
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
    # Mobile 360px scale factor: YouTube displays 1546px mobile safe strip; Facebook displays 1640px canvas
    mobile_ref_width = (YT_MOBILE_SAFE[2] - YT_MOBILE_SAFE[0]) if platform == "youtube" else float(FB_CANVAS[0])
    mobile_scale = MOBILE_VIEWPORT_WIDTH_PX / mobile_ref_width

    by_id = {e.attrib["id"]: e for e in root.iter() if "id" in e.attrib}

    # 1. Unified flat 2D Ziggurat emblem inside safe zone (RTL RIGHT of title)
    emblem_bb = _brand_parse_data_bbox(by_id.get("bannerEmblem"))
    if emblem_bb is None:
        violations.append("Missing #bannerEmblem group or data-bbox")
    elif not _brand_bbox_inside(emblem_bb, primary_safe):
        violations.append(f"#bannerEmblem bbox {emblem_bb} outside safe zone {primary_safe}")

    # 2. Outlined title & schedule text bounding boxes inside safe zone + 360px mobile legibility (>= 12px)
    title_bb: tuple[float, float, float, float] | None = None
    for gid in ("heroTitleText", "schedulePillText"):
        grp = by_id.get(gid)
        if grp is None:
            violations.append(f"Missing #{gid} group")
            continue
        bb = _brand_parse_data_bbox(grp)
        if bb is None:
            violations.append(f"Missing data-bbox on #{gid}")
        else:
            if gid == "heroTitleText":
                title_bb = bb
            if not _brand_bbox_inside(bb, primary_safe):
                violations.append(f"#{gid} bbox {bb} outside safe zone {primary_safe}")
            scaled_h = round((bb[3] - bb[1]) * mobile_scale, 2)
            mobile_legibility[gid] = scaled_h
            if scaled_h < MOBILE_MIN_GLYPH_HEIGHT_PX:
                violations.append(
                    f"#{gid} 360px mobile glyph height {scaled_h:.2f}px < {MOBILE_MIN_GLYPH_HEIGHT_PX:.1f}px"
                )

    # 3. Verify RTL layout: primary Ziggurat emblem on RIGHT, channel title on LEFT
    if emblem_bb is not None and title_bb is not None:
        emblem_cx = (emblem_bb[0] + emblem_bb[2]) / 2.0
        title_cx = (title_bb[0] + title_bb[2]) / 2.0
        if emblem_cx <= title_cx:
            violations.append(
                f"RTL layout violation: #bannerEmblem cx={emblem_cx:.1f} must be right of #heroTitleText cx={title_cx:.1f}"
            )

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

    return {
        "ok": len(violations) == 0,
        "platform": platform,
        "file": svg_path.name,
        "mobile_legibility_360px": mobile_legibility,
        "violations": violations,
    }


def brand_audit_avatar_geometry_and_strokes(
    logo_final_svg: Path,
    logo_nobg_svg: Path,
    logo_nobg_png: Path,
) -> dict[str, Any]:
    """Validate avatar stroke widths (>= 24px), circular-crop radial occupancy (<= 85%), and vertical offset (<= 3%)."""
    violations: list[str] = []
    min_stroke_seen = float("inf")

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

    radial_occupancy_pct = 0.0
    vertical_offset_pct = 0.0
    if not logo_nobg_png.is_file():
        violations.append(f"Missing {logo_nobg_png}")
    else:
        from PIL import Image

        with Image.open(logo_nobg_png) as img:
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
        "radial_occupancy_pct": radial_occupancy_pct,
        "vertical_offset_pct": vertical_offset_pct,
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


def _brand_extract_rendered_colors(elem: ET.Element, *, skip_glint: bool = True) -> list[str]:
    """Collect unique rendered hex fill/stroke colors from an SVG element tree (excluding <defs>)."""
    seen: list[str] = []
    for node in elem.iter():
        tag = _brand_local_tag(node.tag)
        if tag in ("defs", "mask"):
            continue
        for attr in ("fill", "stroke"):
            col = _brand_norm_hex(node.attrib.get(attr))
            if col and (not skip_glint or col not in ("#ECFDF5", BRAND_COLOR_SATELLITE_GLINT)) and col not in seen:
                seen.append(col)
    return seen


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

                internal_groups = (
                    "orbitBack",
                    "zigguratTier1",
                    "zigguratTier2",
                    "zigguratTier3",
                    "polarBeaconStar",
                    "orbitFront",
                    "satelliteNode",
                )
                seen_internal: list[str] = []
                for gid in internal_groups:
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

        title_el = b_by_id.get("heroTitleText")
        title_fg = _brand_norm_hex(title_el.attrib.get("fill")) if title_el is not None else None
        if title_fg is None:
            violations.append(f"{fname}: missing hex fill on #heroTitleText")
        else:
            pairs.append((f"banner_{plat}_hero_title_on_band", title_fg, band_bg, 7.0, APCA_LC_FLUENT_BODY))

        sched_el = b_by_id.get("schedulePillText")
        sched_fg = _brand_norm_hex(sched_el.attrib.get("fill")) if sched_el is not None else None
        if sched_fg is None:
            violations.append(f"{fname}: missing hex fill on #schedulePillText")
        else:
            pairs.append((f"banner_{plat}_schedule_on_band", sched_fg, band_bg, WCAG_AA_NORMAL, APCA_LC_BODY))

        for acc_id in ("bandRuleTop", "rtlDivider"):
            acc_el = b_by_id.get(acc_id)
            acc_fg = _brand_norm_hex(acc_el.attrib.get("fill")) if acc_el is not None else None
            if acc_fg is not None:
                pairs.append((f"banner_{plat}_{acc_id}_on_band", acc_fg, band_bg, WCAG_AA_LARGE, APCA_LC_LARGE))

    results: list[dict[str, Any]] = []
    for label, fg, bg, min_wcag, min_apca in pairs:
        wcag = round(contrast_ratio(fg, bg), 2)
        apca = round(abs(apca_contrast(fg, bg)), 2)
        ok = wcag >= min_wcag and apca >= min_apca
        results.append({
            "pair": label,
            "fg": fg,
            "bg": bg,
            "wcag": wcag,
            "apca_abs": apca,
            "min_wcag": min_wcag,
            "min_apca": min_apca,
            "ok": ok,
        })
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

    for _svg_name, png_name, exp_w, exp_h, expect_alpha in BRAND_PNG_SPECS:
        png_path = brand_dir / png_name
        if not png_path.is_file():
            violations.append(f"Missing PNG master: {png_name}")
            files_report[png_name] = {"ok": False, "exists": False}
            continue
        from PIL import Image

        with Image.open(png_path) as img:
            w, h = img.size
            mode = img.mode
            icc = img.info.get("icc_profile") or b""
            has_icc = len(icc) > 0
            f_ok = True
            if (w, h) != (exp_w, exp_h):
                violations.append(f"{png_name}: expected {exp_w}x{exp_h}, got {w}x{h}")
                f_ok = False
            if not has_icc:
                violations.append(f"{png_name}: missing embedded sRGB ICC profile")
                f_ok = False
            if expect_alpha and mode != "RGBA":
                violations.append(f"{png_name}: expected RGBA transparency, got {mode}")
                f_ok = False
            files_report[png_name] = {
                "ok": f_ok,
                "size": [w, h],
                "mode": mode,
                "icc_bytes": len(icc),
            }

    # Multi-scale Lanczos downscale sharpness check on avatar (48x48 and 98x98)
    downscale_metrics: dict[str, Any] = {}
    avatar_png = brand_dir / "logo_avatar_1080.png"
    if avatar_png.is_file():
        from PIL import Image, ImageFilter

        with Image.open(avatar_png) as img:
            rgb = img.convert("RGB")
            for sz in (48, 98):
                ds = rgb.resize((sz, sz), Image.Resampling.LANCZOS)
                edges = ds.convert("L").filter(ImageFilter.FIND_EDGES)
                edge_vals = edges.tobytes()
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
    masters = brand_audit_png_masters_and_downscale(brand_dir)

    all_violations: list[str] = []
    for name, rep in hygiene.items():
        all_violations.extend(f"[{name}] {v}" for v in rep["violations"])
    all_violations.extend(f"[banner_youtube safe-zone] {v}" for v in yt_safe["violations"])
    all_violations.extend(f"[banner_facebook safe-zone] {v}" for v in fb_safe["violations"])
    all_violations.extend(f"[avatar geometry] {v}" for v in avatar_geo["violations"])
    all_violations.extend(f"[contrast] {v}" for v in contrast["violations"])
    all_violations.extend(f"[png masters] {v}" for v in masters["violations"])

    return {
        "ok": len(all_violations) == 0,
        "brand_dir": str(brand_dir),
        "hygiene": hygiene,
        "safe_zones": {"youtube": yt_safe, "facebook": fb_safe},
        "avatar_geometry": avatar_geo,
        "contrast": contrast,
        "png_masters": masters,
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
