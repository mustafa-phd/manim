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
import os
import random
import re
import shutil
import site
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    site.addsitedir(str(Path(__file__).resolve().parent.parent))

from components.icons import sanitize_svg_markup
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

# Dark UI feed backgrounds for avatar perimeter contrast verification
YOUTUBE_DARK_UI_BG = "#0F0F0F"
FACEBOOK_DARK_UI_BG = "#18191A"

# Canonical brand palette tokens (sourced from components/tokens.py)
BRAND_COLOR_BG_CORE = C.BG                  # #12002B
BRAND_COLOR_WALL_BG = "#150030"
BRAND_COLOR_METOPE_BG = "#0E0020"
BRAND_COLOR_HERO_BG = "#0B001C"
BRAND_COLOR_PILL_BG = "#090016"
BRAND_COLOR_BORDER = C.BORDER               # #B5A6D4 (WCAG >= 7.3:1, APCA >= 53 on #0F0F0F/#18191A/#150030)
BRAND_COLOR_RELIEF_LIT = C.VIOLET           # #C6B4FC (WCAG 10.90:1, APCA 67.5 on #0E0020)
BRAND_COLOR_RELIEF_SHADE = "#A78BFA"        # WCAG 7.42:1, APCA 49.1 on #0E0020
BRAND_COLOR_RIM = C.TEXT_LAVENDER           # #E6DEFF (WCAG 15.33:1, APCA 88.9 on #12002B)
BRAND_COLOR_ORBIT = C.ACCENT                # #80C7EE (WCAG 10.67:1, APCA 67.3 on #12002B)
BRAND_COLOR_ORBIT_LIGHT = C.SKY_LIGHT       # #7DD3FC
BRAND_COLOR_GREEN = C.GREEN                 # #4ADE80 (WCAG 11.36:1, APCA 71.0 on #12002B)
BRAND_COLOR_HERO_TEXT = "#F5F2FF"           # WCAG > 17:1, APCA > 98 on #0B001C
BRAND_COLOR_EXTRUSION = "#3B0764"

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
AVATAR_ORBIT_CY = 532.0
AVATAR_ORBIT_RX = 408.0
AVATAR_ORBIT_RY = 130.0
AVATAR_ORBIT_ROT_DEG = -22.0
AVATAR_ORBIT_START_THETA_DEG = 46.0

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
        res = subprocess.run(
            [fc_list, ":family=Noto Kufi Arabic", "file", "style"],
            capture_output=True,
            text=True,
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


def _iso_pt(cx: float, cy_base: float, u: float, v: float, z: float) -> tuple[float, float]:
    """Project 3D isometric coordinate ``(u, v, z)`` onto 2D SVG canvas space.

    ``u`` runs down-left (150 deg), ``v`` runs down-right (30 deg), ``z`` runs vertically up.
    """
    cos30 = 0.8660254037844386
    sin30 = 0.5
    x = cx + (v - u) * cos30
    y = cy_base + (u + v) * sin30 - z
    return round(x, 2), round(y, 2)


def _pts_str(pts: list[tuple[float, float]]) -> str:
    """Format a sequence of 2D points for an SVG ``polygon`` points attribute."""
    return " ".join(f"{x:.2f},{y:.2f}" for x, y in pts)


def _iso_tier_faces(
    cx: float,
    cy_base: float,
    wb: float,
    wt: float,
    z0: float,
    z1: float,
) -> dict[str, str]:
    """Compute the 3 visible architectural faces of a battered isometric Ziggurat tier."""
    # Top terrace diamond (back, right, front, left)
    t_back = _iso_pt(cx, cy_base, -wt, -wt, z1)
    t_right = _iso_pt(cx, cy_base, -wt, wt, z1)
    t_front = _iso_pt(cx, cy_base, wt, wt, z1)
    t_left = _iso_pt(cx, cy_base, wt, -wt, z1)

    # Bottom base corners (right, front, left)
    b_right = _iso_pt(cx, cy_base, -wb, wb, z0)
    b_front = _iso_pt(cx, cy_base, wb, wb, z0)
    b_left = _iso_pt(cx, cy_base, wb, -wb, z0)

    return {
        "top": _pts_str([t_back, t_right, t_front, t_left]),
        "left": _pts_str([t_left, t_front, b_front, b_left]),
        "right": _pts_str([t_front, t_right, b_right, b_front]),
        "spine": _pts_str([
            _iso_pt(cx, cy_base, wt - 6.0, wt, z1),
            t_front,
            _iso_pt(cx, cy_base, wt, wt - 6.0, z1),
            _iso_pt(cx, cy_base, wb, wb - 6.0, z0),
            b_front,
            _iso_pt(cx, cy_base, wb - 6.0, wb, z0),
        ]),
    }


def _iso_wall_quad(
    cx: float,
    cy_base: float,
    *,
    face: str,
    wb: float,
    wt: float,
    z0: float,
    z1: float,
    s0: float,
    s1: float,
    zf0: float,
    zf1: float,
) -> str:
    """Compute a recessed architectural polygon on the ``left`` or ``right`` battered wall.

    ``s0, s1`` are normalized horizontal positions in ``[-1, 1]`` along the wall face;
    ``zf0, zf1`` are normalized heights in ``[0, 1]`` from ``z0`` to ``z1``.
    """
    def _pt(s: float, zf: float) -> tuple[float, float]:
        w = wb + (wt - wb) * zf
        z = z0 + (z1 - z0) * zf
        if face == "left":
            # Left wall has u = +w, v in [-w, +w]
            return _iso_pt(cx, cy_base, w, s * w, z)
        # Right wall has v = +w, u in [-w, +w]
        return _iso_pt(cx, cy_base, s * w, w, z)

    return _pts_str([_pt(s0, zf1), _pt(s1, zf1), _pt(s1, zf0), _pt(s0, zf0)])


def brand_compile_avatar_svg(*, transparent: bool = False) -> str:
    """Compile ``logo_final.svg`` or ``logo_nobg.svg`` (1080x1080) cleanly from scratch.

    Ground-up sculptural institutional emblem for "الفرقدي العراقي" (Al-Farqadi Al-Iraqi):
    - True 3/4 isometric 3-tier battered Mesopotamian Ziggurat monolith with sunlit
      alabaster-lavender left walls, sculpted royal-violet right walls, luminous top
      terrace caps, architectural buttresses, and a carved obsidian-cyan sanctuary portal.
    - Twin guiding polar stars ("الفرقدان"): a razor-sharp 4-point faceted Polar Beacon
      Star crowning the summit terrace, paired with a faceted emerald-mint orbital core
      (``#satelliteNode``) along an ascending -22 deg precision orbital trajectory.
    - Architectural faceted dark-cosmic backdrop on ``logo_final.svg`` (zero blurry radial
      fog halo, zero decorative outer circle frame) with crisp faceted royal-violet edge
      planes that separate cleanly from YouTube Dark (``#0F0F0F``), Facebook Dark
      (``#18191A``), and Light (``#FFFFFF``) UIs.
    - Optically centered on ``(540, 540)`` (<= 1.5% vertical offset) within 76%–82%
      circular-crop radial occupancy, every stroke >= 28px (zero hairlines), zero unused
      ``<defs>``, and 100% compatible with ``components/layout.py`` 3-layer orbit animation.
    """
    cx = 540.0
    cy_base = 736.0

    # Ascending orbital ellipse (-22 deg): max radial extent ~426px (78.9% of 540px radius)
    ocx, ocy = AVATAR_ORBIT_CX, AVATAR_ORBIT_CY
    rx, ry, rot_deg = AVATAR_ORBIT_RX, AVATAR_ORBIT_RY, AVATAR_ORBIT_ROT_DEG
    lx, ly = _brand_orbit_point(ocx, ocy, rx, ry, rot_deg, 180.0)
    rx_pt, ry_pt = _brand_orbit_point(ocx, ocy, rx, ry, rot_deg, 0.0)
    # Trimmed dark depth-cutout strictly where the front arc crosses over the Ziggurat monolith
    cut_start_x, cut_start_y = _brand_orbit_point(ocx, ocy, rx, ry, rot_deg, 46.0)
    cut_end_x, cut_end_y = _brand_orbit_point(ocx, ocy, rx, ry, rot_deg, 146.0)
    # Companion Farqad emerald orbital core on front-right arc (theta = 46 deg, sin > 0)
    sx, sy = AVATAR_ORBIT_START_X, AVATAR_ORBIT_START_Y

    # 3 stepped isometric Ziggurat tiers (y_max = 736 + 180 = 916; star y_min = 160 -> midpoint 538.0)
    t1 = _iso_tier_faces(cx, cy_base, wb=180.0, wt=166.0, z0=0.0, z1=128.0)
    t2 = _iso_tier_faces(cx, cy_base, wb=128.0, wt=116.0, z0=128.0, z1=248.0)
    t3 = _iso_tier_faces(cx, cy_base, wb=78.0, wt=68.0, z0=248.0, z1=356.0)

    # Grand Mesopotamian Sanctuary Portal on Tier 1 sunlit left wall (sits cleanly below orbit arc)
    portal_outer = _iso_wall_quad(cx, cy_base, face="left", wb=180.0, wt=166.0, z0=0.0, z1=128.0, s0=-0.28, s1=0.28, zf0=0.0, zf1=0.76)
    portal_core = _iso_wall_quad(cx, cy_base, face="left", wb=180.0, wt=166.0, z0=0.0, z1=128.0, s0=-0.11, s1=0.11, zf0=0.0, zf1=0.64)
    # Sculpted stone-relief vertical fluting on Tier 1 & Tier 2 shadowed right walls (subtle architectural rhythm)
    t1_right_rib_a = _iso_wall_quad(cx, cy_base, face="right", wb=180.0, wt=166.0, z0=0.0, z1=128.0, s0=-0.72, s1=-0.46, zf0=0.12, zf1=0.84)
    t1_right_rib_b = _iso_wall_quad(cx, cy_base, face="right", wb=180.0, wt=166.0, z0=0.0, z1=128.0, s0=-0.14, s1=0.14, zf0=0.12, zf1=0.84)
    t1_right_rib_c = _iso_wall_quad(cx, cy_base, face="right", wb=180.0, wt=166.0, z0=0.0, z1=128.0, s0=0.46, s1=0.72, zf0=0.12, zf1=0.84)

    # Tier 2 subtle sunlit pilaster & right wall relief fluting (clean monolithic silhouette)
    t2_left_flute_a = _iso_wall_quad(cx, cy_base, face="left", wb=128.0, wt=116.0, z0=128.0, z1=248.0, s0=-0.62, s1=-0.34, zf0=0.14, zf1=0.84)
    t2_left_flute_b = _iso_wall_quad(cx, cy_base, face="left", wb=128.0, wt=116.0, z0=128.0, z1=248.0, s0=0.34, s1=0.62, zf0=0.14, zf1=0.84)
    t2_right_rib_a = _iso_wall_quad(cx, cy_base, face="right", wb=128.0, wt=116.0, z0=128.0, z1=248.0, s0=-0.56, s1=-0.22, zf0=0.14, zf1=0.84)
    t2_right_rib_b = _iso_wall_quad(cx, cy_base, face="right", wb=128.0, wt=116.0, z0=128.0, z1=248.0, s0=0.22, s1=0.56, zf0=0.14, zf1=0.84)

    # Tier 3 summit sanctuary aperture (single luminous zenith beacon slit)
    t3_left_portal = _iso_wall_quad(cx, cy_base, face="left", wb=78.0, wt=68.0, z0=248.0, z1=356.0, s0=-0.24, s1=0.24, zf0=0.14, zf1=0.78)
    t3_left_glow = _iso_wall_quad(cx, cy_base, face="left", wb=78.0, wt=68.0, z0=248.0, z1=356.0, s0=-0.10, s1=0.10, zf0=0.22, zf1=0.70)

    # Summit top terrace recessed inner diamond (anchors the floating Polar Beacon Star)
    summit_inner = _pts_str([
        _iso_pt(cx, cy_base, -36.0, -36.0, 356.0),
        _iso_pt(cx, cy_base, -36.0, 36.0, 356.0),
        _iso_pt(cx, cy_base, 36.0, 36.0, 356.0),
        _iso_pt(cx, cy_base, 36.0, -36.0, 356.0),
    ])

    # Crowning Polar Beacon Star ("الفرقد الأكبر") floating cleanly above summit apex (y=312)
    # Centered at (540, 230): top y=160, bottom y=300 (12px crisp breathing gap above summit)
    star_cx, star_cy = 540.0, 230.0
    sh, sw, waist = 70.0, 56.0, 16.0
    s_top = (star_cx, star_cy - sh)
    s_right = (star_cx + sw, star_cy)
    s_bot = (star_cx, star_cy + sh)
    s_left = (star_cx - sw, star_cy)
    s_ne = (star_cx + waist, star_cy - waist)
    s_se = (star_cx + waist, star_cy + waist)
    s_sw = (star_cx - waist, star_cy + waist)
    s_nw = (star_cx - waist, star_cy - waist)
    s_ctr = (star_cx, star_cy)

    star_quad_nw = _pts_str([s_ctr, s_top, s_nw, s_left])
    star_quad_ne = _pts_str([s_ctr, s_top, s_ne, s_right])
    star_quad_se = _pts_str([s_ctr, s_right, s_se, s_bot])
    star_quad_sw = _pts_str([s_ctr, s_bot, s_sw, s_left])

    title_text = (
        "شعار قناة الفرقدي العراقي (خلفية شفافة)"
        if transparent
        else "شعار قناة الفرقدي العراقي"
    )
    desc_text = (
        "شعار الفرقدي العراقي بخلفية شفافة: زقورة بلاد الرافدين المنحوتة بمنظور أيزومتري ثلاثي الأبعاد يعلوها نجم الفرقد القطبي ويحيط بها مدار سماوي صاعد وقمر أخضر زمردي."
        if transparent
        else "شعار الفرقدي العراقي: زقورة بلاد الرافدين المنحوتة بمنظور أيزومتري ثلاثي الأبعاد يعلوها نجم الفرقد القطبي ويحيط بها مدار سماوي صاعد وقمر أخضر زمردي على خلفية معمارية كونية داكنة."
    )

    bg_defs = ""
    bg_layer = ""
    if not transparent:
        bg_defs = f"""
    <!-- Architectural Dark-Cosmic Backdrop Gradients (Zero Blurry Fog Vignette) -->
    <linearGradient id="bgField" x1="10%" y1="0%" x2="90%" y2="100%">
      <stop offset="0%" stop-color="#331675" />
      <stop offset="48%" stop-color="#17043B" />
      <stop offset="100%" stop-color="#291063" />
    </linearGradient>

    <linearGradient id="bgFacetTop" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{BRAND_COLOR_BORDER}" stop-opacity="0.44" />
      <stop offset="52%" stop-color="#6D28D9" stop-opacity="0.22" />
      <stop offset="100%" stop-color="#17043B" stop-opacity="0" />
    </linearGradient>

    <linearGradient id="bgFacetBottom" x1="100%" y1="100%" x2="0%" y2="0%">
      <stop offset="0%" stop-color="{BRAND_COLOR_ORBIT}" stop-opacity="0.30" />
      <stop offset="46%" stop-color="#5B21B6" stop-opacity="0.24" />
      <stop offset="100%" stop-color="#17043B" stop-opacity="0" />
    </linearGradient>

    <linearGradient id="bgZenithBeam" x1="50%" y1="0%" x2="50%" y2="100%">
      <stop offset="0%" stop-color="{BRAND_COLOR_RELIEF_LIT}" stop-opacity="0.36" />
      <stop offset="45%" stop-color="#6D28D9" stop-opacity="0.16" />
      <stop offset="100%" stop-color="#17043B" stop-opacity="0" />
    </linearGradient>"""
        bg_layer = """
  <!-- 1. ARCHITECTURAL FACETED COSMIC BACKDROP (No decorative circle frame, no blurry fog) -->
  <g id="architecturalBackdrop">
    <rect width="1080" height="1080" fill="url(#bgField)" />
    <!-- Crisp diagonal architectural light-planes spanning circular-crop perimeter -->
    <polygon points="0,0 900,0 0,900" fill="url(#bgFacetTop)" />
    <polygon points="1080,1080 180,1080 1080,180" fill="url(#bgFacetBottom)" />
    <!-- Sculpted zenith architectural light-prism behind Polar Star -->
    <polygon points="240,0 840,0 540,560" fill="url(#bgZenithBeam)" />
    <!-- Crisp isometric outer architectural chevron planes for dark-UI edge separation -->
    <polygon points="540,0 1080,0 1080,320 540,120" fill="#7C3AED" opacity="0.24" />
    <polygon points="0,760 540,960 540,1080 0,1080" fill="#7C3AED" opacity="0.22" />
    <!-- Subtle architectural isometric ground plinth shadow beneath monolith -->
    <polygon points="540,746 854,928 540,1044 226,928" fill="#090018" opacity="0.55" />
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
  <defs>{bg_defs}
    <!-- Top Terrace Alabaster-Lavender Plane (First stop = C.TEXT_LAVENDER #E6DEFF) -->
    <linearGradient id="zigTopPlane" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{BRAND_COLOR_HERO_TEXT}" />
      <stop offset="55%" stop-color="{BRAND_COLOR_RIM}" />
      <stop offset="100%" stop-color="{BRAND_COLOR_RELIEF_LIT}" />
    </linearGradient>

    <!-- Sunlit Left Architectural Wall (First stop = C.VIOLET #C6B4FC) -->
    <linearGradient id="zigLeftWall" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{BRAND_COLOR_RELIEF_LIT}" />
      <stop offset="52%" stop-color="#B79DFB" />
      <stop offset="100%" stop-color="{BRAND_COLOR_RELIEF_SHADE}" />
    </linearGradient>

    <!-- Sculpted Right Shadowed Wall (Deep Royal Amethyst, high chiaroscuro depth) -->
    <linearGradient id="zigRightWall" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#7C5CE6" />
      <stop offset="55%" stop-color="#5B35C9" />
      <stop offset="100%" stop-color="#43209E" />
    </linearGradient>

    <!-- Sanctuary Digital Light-Core Gradient (Sky Cyan -> Luminous Ice) -->
    <linearGradient id="portalGlow" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="{BRAND_COLOR_HERO_TEXT}" />
      <stop offset="45%" stop-color="{BRAND_COLOR_ORBIT_LIGHT}" />
      <stop offset="100%" stop-color="{BRAND_COLOR_GREEN}" />
    </linearGradient>

    <!-- Ascending Orbital Trajectory Gradients (Endpoint-matched for seamless continuous loop) -->
    <linearGradient id="orbitBackGrad" x1="0%" y1="100%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#38BDF8" />
      <stop offset="50%" stop-color="{BRAND_COLOR_ORBIT}" />
      <stop offset="100%" stop-color="{BRAND_COLOR_ORBIT_LIGHT}" />
    </linearGradient>

    <linearGradient id="orbitFrontGrad" x1="0%" y1="100%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="#38BDF8" />
      <stop offset="50%" stop-color="#BAE6FD" />
      <stop offset="100%" stop-color="{BRAND_COLOR_ORBIT_LIGHT}" />
    </linearGradient>

    <!-- Companion Farqad Emerald Orbital Core Gradient (First stop = C.GREEN #4ADE80) -->
    <radialGradient id="satGrad" cx="34%" cy="30%" r="70%">
      <stop offset="0%" stop-color="{BRAND_COLOR_GREEN}" />
      <stop offset="52%" stop-color="#22C55E" />
      <stop offset="100%" stop-color="#059669" />
    </radialGradient>
  </defs>{bg_layer}

  <!-- 2. ASCENDING ORBIT RING: BACK ARC (Passes BEHIND the Upper Ziggurat & Polar Star) -->
  <g id="orbitBack">
    <path
      d="M {lx:.2f} {ly:.2f} A {rx:.0f} {ry:.0f} {rot_deg:.0f} 0 1 {rx_pt:.2f} {ry_pt:.2f}"
      fill="none"
      stroke="url(#orbitBackGrad)"
      stroke-width="28"
      stroke-linecap="round"
    />
  </g>

  <!-- 3. SCULPTURAL 3/4 ISOMETRIC MESOPOTAMIAN ZIGGURAT MONOLITH -->
  <g id="zigguratTier1">
    <polygon points="{t1['left']}" fill="url(#zigLeftWall)" />
    <polygon points="{t1['right']}" fill="url(#zigRightWall)" />
    <polygon points="{t1['top']}" fill="url(#zigTopPlane)" />
    <polygon points="{t1['spine']}" fill="{BRAND_COLOR_HERO_TEXT}" opacity="0.72" />
    <!-- Grand Mesopotamian Sanctuary Portal & Digital Core -->
    <polygon points="{portal_outer}" fill="{BRAND_COLOR_BG_CORE}" />
    <polygon points="{portal_core}" fill="url(#portalGlow)" />
    <!-- Sculpted Stone-Relief Buttresses -->
    <polygon points="{t1_right_rib_a}" fill="{BRAND_COLOR_BG_CORE}" opacity="0.26" />
    <polygon points="{t1_right_rib_b}" fill="{BRAND_COLOR_BG_CORE}" opacity="0.26" />
    <polygon points="{t1_right_rib_c}" fill="{BRAND_COLOR_BG_CORE}" opacity="0.26" />
  </g>

  <g id="zigguratTier2">
    <polygon points="{t2['left']}" fill="url(#zigLeftWall)" />
    <polygon points="{t2['right']}" fill="url(#zigRightWall)" />
    <polygon points="{t2['top']}" fill="url(#zigTopPlane)" />
    <polygon points="{t2['spine']}" fill="{BRAND_COLOR_HERO_TEXT}" opacity="0.78" />
    <polygon points="{t2_left_flute_a}" fill="{BRAND_COLOR_HERO_TEXT}" opacity="0.18" />
    <polygon points="{t2_left_flute_b}" fill="{BRAND_COLOR_HERO_TEXT}" opacity="0.18" />
    <polygon points="{t2_right_rib_a}" fill="{BRAND_COLOR_BG_CORE}" opacity="0.26" />
    <polygon points="{t2_right_rib_b}" fill="{BRAND_COLOR_BG_CORE}" opacity="0.26" />
  </g>

  <g id="zigguratTier3">
    <polygon points="{t3['left']}" fill="url(#zigLeftWall)" />
    <polygon points="{t3['right']}" fill="url(#zigRightWall)" />
    <polygon points="{t3['top']}" fill="url(#zigTopPlane)" />
    <polygon points="{t3['spine']}" fill="{BRAND_COLOR_HERO_TEXT}" opacity="0.86" />
    <polygon points="{summit_inner}" fill="{BRAND_COLOR_BG_CORE}" opacity="0.24" />
    <polygon points="{t3_left_portal}" fill="{BRAND_COLOR_BG_CORE}" />
    <polygon points="{t3_left_glow}" fill="{BRAND_COLOR_HERO_TEXT}" />
  </g>

  <!-- 4. CROWNING POLAR BEACON STAR ("الفرقد الأكبر" — Primary Guiding Star) -->
  <g id="polarBeaconStar">
    <polygon points="{star_quad_nw}" fill="{BRAND_COLOR_HERO_TEXT}" />
    <polygon points="{star_quad_ne}" fill="{BRAND_COLOR_ORBIT_LIGHT}" />
    <polygon points="{star_quad_se}" fill="{BRAND_COLOR_RELIEF_LIT}" />
    <polygon points="{star_quad_sw}" fill="{BRAND_COLOR_RIM}" />
  </g>

  <!-- 5. ASCENDING ORBIT RING: FRONT ARC (Sweeps IN FRONT OF the Lower Monolith) -->
  <g id="orbitFront">
    <path
      d="M {cut_start_x:.2f} {cut_start_y:.2f} A {rx:.0f} {ry:.0f} {rot_deg:.0f} 0 1 {cut_end_x:.2f} {cut_end_y:.2f}"
      fill="none"
      stroke="{BRAND_COLOR_BG_CORE}"
      stroke-width="48"
      stroke-opacity="0.92"
      stroke-linecap="round"
    />
    <path
      d="M {rx_pt:.2f} {ry_pt:.2f} A {rx:.0f} {ry:.0f} {rot_deg:.0f} 0 1 {lx:.2f} {ly:.2f}"
      fill="none"
      stroke="url(#orbitFrontGrad)"
      stroke-width="32"
      stroke-linecap="round"
    />
  </g>

  <!-- 6. COMPANION FARQAD ORBITAL CORE ("الفرقد الثاني" — Orbiting Emerald Satellite Node) -->
  <g id="satelliteNode" transform="translate({sx:.2f}, {sy:.2f})">
    <circle cx="0" cy="0" r="56" fill="{BRAND_COLOR_BG_CORE}" />
    <circle cx="0" cy="0" r="42" fill="url(#satGrad)" />
    <!-- Faceted inner 4-point star glint echoing the Polar Beacon Star -->
    <polygon points="0,-24 7,-7 24,0 7,7 0,24 -7,7 -24,0 -7,-7" fill="#ECFDF5" opacity="0.92" />
  </g>
</svg>
"""


# ---------------------------------------------------------------------------
# 3. Parametric Banner Compiler (banner_youtube.svg & banner_facebook.svg)
# ---------------------------------------------------------------------------

def _brand_relief_icon_markup(index: int, cx: float, cy: float, scale: float, *, suffix: str) -> str:
    """Render one of the 8 Mesopotamian-to-Future relief icons in token-compliant colors."""
    lit = f"url(#reliefLit{suffix})"
    shade = f"url(#reliefShade{suffix})"
    rim = f"url(#indigoRim{suffix})"
    s = f"{scale:.4f}"
    t = f"translate({cx:.2f}, {cy:.2f}) scale({s})"

    if index == 0:
        # 1. Mesopotamian Cuneiform Tablet
        return f"""      <g id="relief1_cuneiform" transform="{t}">
        <rect x="-56" y="-44" width="112" height="88" rx="10" fill="{lit}" stroke="{rim}" stroke-width="6" />
        <rect x="-42" y="-32" width="84" height="64" rx="5" fill="{BRAND_COLOR_METOPE_BG}" stroke="{BRAND_COLOR_BORDER}" stroke-width="2.5" />
        <g fill="{BRAND_COLOR_RIM}">
          <polygon points="-32,-22 -18,-22 -25,-8" />
          <polygon points="-7,-22 7,-22 0,-8" />
          <polygon points="18,-22 32,-22 25,-8" />
          <polygon points="-32,-2 -18,-2 -25,12" />
          <polygon points="-7,-2 7,-2 0,12" />
          <polygon points="18,-2 32,-2 25,12" />
          <polygon points="-32,16 -18,16 -25,28" />
          <polygon points="-7,16 7,16 0,28" />
          <polygon points="18,16 32,16 25,28" />
        </g>
      </g>"""
    if index == 1:
        # 2. Open Book / Printing Era
        return f"""      <g id="relief2_book" transform="{t}">
        <polygon points="0,-34 -62,-44 -62,32 0,42" fill="{lit}" stroke="{rim}" stroke-width="6" stroke-linejoin="round" />
        <polygon points="0,-34 62,-44 62,32 0,42" fill="{shade}" stroke="{rim}" stroke-width="6" stroke-linejoin="round" />
        <line x1="0" y1="-34" x2="0" y2="44" stroke="{BRAND_COLOR_RIM}" stroke-width="6" stroke-linecap="round" />
        <line x1="-46" y1="-20" x2="-14" y2="-15" stroke="{BRAND_COLOR_METOPE_BG}" stroke-width="5" stroke-linecap="round" />
        <line x1="-46" y1="-4" x2="-14" y2="1" stroke="{BRAND_COLOR_METOPE_BG}" stroke-width="5" stroke-linecap="round" />
        <line x1="-46" y1="12" x2="-14" y2="17" stroke="{BRAND_COLOR_METOPE_BG}" stroke-width="5" stroke-linecap="round" />
        <line x1="14" y1="-15" x2="46" y2="-20" stroke="{BRAND_COLOR_METOPE_BG}" stroke-width="5" stroke-linecap="round" />
        <line x1="14" y1="1" x2="46" y2="-4" stroke="{BRAND_COLOR_METOPE_BG}" stroke-width="5" stroke-linecap="round" />
        <line x1="14" y1="17" x2="46" y2="12" stroke="{BRAND_COLOR_METOPE_BG}" stroke-width="5" stroke-linecap="round" />
      </g>"""
    if index == 2:
        # 3. Broadcast Radio Tower
        return f"""      <g id="relief3_radio" transform="{t}">
        <polygon points="0,-34 -34,46 34,46" fill="{lit}" stroke="{rim}" stroke-width="6" stroke-linejoin="round" />
        <line x1="-15" y1="2" x2="15" y2="2" stroke="{BRAND_COLOR_METOPE_BG}" stroke-width="5" stroke-linecap="round" />
        <line x1="-24" y1="24" x2="24" y2="24" stroke="{BRAND_COLOR_METOPE_BG}" stroke-width="5" stroke-linecap="round" />
        <circle cx="0" cy="-40" r="11" fill="{BRAND_COLOR_ORBIT}" stroke="{BRAND_COLOR_HERO_TEXT}" stroke-width="3" />
        <line x1="-20" y1="-48" x2="-34" y2="-56" stroke="{BRAND_COLOR_ORBIT}" stroke-width="5.5" stroke-linecap="round" />
        <line x1="20" y1="-48" x2="34" y2="-56" stroke="{BRAND_COLOR_ORBIT}" stroke-width="5.5" stroke-linecap="round" />
        <line x1="-22" y1="-34" x2="-38" y2="-34" stroke="{BRAND_COLOR_ORBIT_LIGHT}" stroke-width="5.5" stroke-linecap="round" />
        <line x1="22" y1="-34" x2="38" y2="-34" stroke="{BRAND_COLOR_ORBIT_LIGHT}" stroke-width="5.5" stroke-linecap="round" />
      </g>"""
    if index == 3:
        # 4. Computing Terminal
        return f"""      <g id="relief4_computer" transform="{t}">
        <rect x="-58" y="-42" width="116" height="74" rx="9" fill="{lit}" stroke="{rim}" stroke-width="6" />
        <rect x="-44" y="-30" width="88" height="50" rx="4" fill="{BRAND_COLOR_METOPE_BG}" />
        <line x1="-32" y1="-14" x2="-6" y2="-14" stroke="{BRAND_COLOR_RIM}" stroke-width="5" stroke-linecap="round" />
        <line x1="-32" y1="0" x2="22" y2="0" stroke="{BRAND_COLOR_ORBIT}" stroke-width="5" stroke-linecap="round" />
        <line x1="-32" y1="14" x2="8" y2="14" stroke="{BRAND_COLOR_GREEN}" stroke-width="5" stroke-linecap="round" />
        <polygon points="-12,32 12,32 18,50 -18,50" fill="{shade}" stroke="{rim}" stroke-width="4" />
        <line x1="-36" y1="50" x2="36" y2="50" stroke="{BRAND_COLOR_RIM}" stroke-width="6" stroke-linecap="round" />
      </g>"""
    if index == 4:
        # 5. Digital Network Hub
        return f"""      <g id="relief5_network" transform="{t}">
        <line x1="0" y1="-2" x2="-46" y2="-30" stroke="{BRAND_COLOR_ORBIT}" stroke-width="6.5" stroke-linecap="round" />
        <line x1="0" y1="-2" x2="46" y2="-30" stroke="{BRAND_COLOR_ORBIT}" stroke-width="6.5" stroke-linecap="round" />
        <line x1="0" y1="-2" x2="-44" y2="28" stroke="{BRAND_COLOR_ORBIT}" stroke-width="6.5" stroke-linecap="round" />
        <line x1="0" y1="-2" x2="44" y2="28" stroke="{BRAND_COLOR_ORBIT}" stroke-width="6.5" stroke-linecap="round" />
        <line x1="0" y1="-2" x2="0" y2="48" stroke="{BRAND_COLOR_RELIEF_LIT}" stroke-width="6" stroke-linecap="round" />
        <circle cx="-46" cy="-30" r="11" fill="{BRAND_COLOR_ORBIT}" stroke="{BRAND_COLOR_HERO_TEXT}" stroke-width="3" />
        <circle cx="46" cy="-30" r="11" fill="{BRAND_COLOR_ORBIT}" stroke="{BRAND_COLOR_HERO_TEXT}" stroke-width="3" />
        <circle cx="-44" cy="28" r="11" fill="{BRAND_COLOR_ORBIT}" stroke="{BRAND_COLOR_HERO_TEXT}" stroke-width="3" />
        <circle cx="44" cy="28" r="11" fill="{BRAND_COLOR_ORBIT}" stroke="{BRAND_COLOR_HERO_TEXT}" stroke-width="3" />
        <circle cx="0" cy="-2" r="17" fill="{lit}" stroke="{BRAND_COLOR_RIM}" stroke-width="5" />
        <circle cx="0" cy="-2" r="7" fill="{BRAND_COLOR_METOPE_BG}" />
      </g>"""
    if index == 5:
        # 6. 5G Telecom Mast
        return f"""      <g id="relief6_telecom5g" transform="{t}">
        <polygon points="-16,48 0,10 16,48" fill="{lit}" stroke="{rim}" stroke-width="5.5" stroke-linejoin="round" />
        <line x1="0" y1="-24" x2="0" y2="48" stroke="{rim}" stroke-width="7.5" stroke-linecap="round" />
        <line x1="-24" y1="48" x2="24" y2="48" stroke="{BRAND_COLOR_RIM}" stroke-width="6" stroke-linecap="round" />
        <path d="M -16 -37 A 18 18 0 0 0 -16 -11" fill="none" stroke="{BRAND_COLOR_GREEN}" stroke-width="5.5" stroke-linecap="round" />
        <path d="M 16 -37 A 18 18 0 0 1 16 -11" fill="none" stroke="{BRAND_COLOR_GREEN}" stroke-width="5.5" stroke-linecap="round" />
        <path d="M -28 -45 A 32 32 0 0 0 -28 -3" fill="none" stroke="{BRAND_COLOR_ORBIT}" stroke-width="5.5" stroke-linecap="round" />
        <path d="M 28 -45 A 32 32 0 0 1 28 -3" fill="none" stroke="{BRAND_COLOR_ORBIT}" stroke-width="5.5" stroke-linecap="round" />
        <path d="M -40 -53 A 46 46 0 0 0 -40 5" fill="none" stroke="{BRAND_COLOR_RELIEF_LIT}" stroke-width="5.5" stroke-linecap="round" />
        <path d="M 40 -53 A 46 46 0 0 1 40 5" fill="none" stroke="{BRAND_COLOR_RELIEF_LIT}" stroke-width="5.5" stroke-linecap="round" />
        <circle cx="0" cy="-24" r="10" fill="{BRAND_COLOR_GREEN}" stroke="{BRAND_COLOR_HERO_TEXT}" stroke-width="2.5" />
      </g>"""
    if index == 6:
        # 7. Orbital Satellite
        return f"""      <g id="relief7_satellite" transform="{t}">
        <line x1="-68" y1="-4" x2="68" y2="-4" stroke="{BRAND_COLOR_RIM}" stroke-width="6.5" />
        <rect x="-72" y="-24" width="42" height="40" rx="4" fill="{lit}" stroke="{rim}" stroke-width="5" />
        <line x1="-51" y1="-24" x2="-51" y2="16" stroke="{BRAND_COLOR_METOPE_BG}" stroke-width="3.5" />
        <rect x="30" y="-24" width="42" height="40" rx="4" fill="{shade}" stroke="{rim}" stroke-width="5" />
        <line x1="51" y1="-24" x2="51" y2="16" stroke="{BRAND_COLOR_METOPE_BG}" stroke-width="3.5" />
        <rect x="-22" y="-32" width="44" height="56" rx="6" fill="{lit}" stroke="{BRAND_COLOR_RIM}" stroke-width="5.5" />
        <circle cx="0" cy="-4" r="9" fill="{BRAND_COLOR_ORBIT}" stroke="{BRAND_COLOR_HERO_TEXT}" stroke-width="2.5" />
        <path d="M -18 32 Q 0 46 18 32" fill="none" stroke="{BRAND_COLOR_ORBIT}" stroke-width="5" stroke-linecap="round" />
        <line x1="0" y1="38" x2="0" y2="52" stroke="{BRAND_COLOR_ORBIT}" stroke-width="5" stroke-linecap="round" />
      </g>"""
    # 8. Future Human Figure Holding the Green Orb
    return f"""      <g id="relief8_future_human" transform="{t}">
        <circle cx="38" cy="-38" r="34" fill="url(#greenOrbGlow{suffix})" />
        <path d="M 18 2 L 36 -18" fill="none" stroke="{BRAND_COLOR_RIM}" stroke-width="8" stroke-linecap="round" />
        <path d="M -18 2 L -30 32" fill="none" stroke="{BRAND_COLOR_RELIEF_LIT}" stroke-width="8" stroke-linecap="round" />
        <circle cx="38" cy="-38" r="18" fill="{BRAND_COLOR_GREEN}" stroke="{BRAND_COLOR_HERO_TEXT}" stroke-width="3" />
        <circle cx="33" cy="-43" r="4.5" fill="#DCFCE7" />
        <polygon points="-20,-2 20,-2 30,54 -30,54" fill="{lit}" stroke="{rim}" stroke-width="5.5" stroke-linejoin="round" />
        <polygon points="0,8 9,20 0,32 -9,20" fill="{BRAND_COLOR_ORBIT}" />
        <circle cx="0" cy="-24" r="14" fill="{BRAND_COLOR_HERO_TEXT}" />
      </g>"""


def _brand_starfield_markup(width: int, height: int, band_y0: float, band_y1: float) -> str:
    """Generate deterministic ambient background stars outside the monument band."""
    rng = random.Random(20260401 + width * 13 + height)
    lines = [f'    <g fill="{BRAND_COLOR_HERO_TEXT}">']
    for idx in range(72):
        sx = round(rng.uniform(36.0, width - 36.0), 1)
        if idx % 2 == 0:
            sy = round(rng.uniform(20.0, max(36.0, band_y0 - 24.0)), 1)
        else:
            sy = round(rng.uniform(band_y1 + 24.0, max(band_y1 + 36.0, height - 20.0)), 1)
        r = round(rng.uniform(1.6, 3.6), 1)
        op = round(rng.uniform(0.18, 0.48), 2)
        lines.append(f'      <circle cx="{sx}" cy="{sy}" r="{r:.1f}" opacity="{op:.2f}" />')
    lines.append("    </g>")
    return "\n".join(lines)


def brand_compile_banner_svg(platform: str) -> str:
    """Parametrically compile ``banner_youtube.svg`` or ``banner_facebook.svg`` in native coordinates.

    Zero global scale wrappers, zero ``<text>`` nodes, zero ``font-family`` attributes,
    zero unused ``<defs>``, strict multi-device safe-zone compliance, and dual WCAG 2.2 + APCA
    contrast verified against ``components/tokens.py``.
    """
    plat = platform.strip().lower()
    if plat not in ("youtube", "facebook"):
        raise ValueError(f"Unsupported banner platform: {platform!r}")

    if plat == "youtube":
        width, height = YT_CANVAS
        suffix = ""
        title_id, desc_id = "bannerTitle", "bannerDesc"
        title_ar = "الفرقدي العراقي — بانر يوتيوب الرسمي"
        desc_ar = (
            "نصب المستقبل: جدارية تقنية تمتد من اللوح المسماري في بلاد الرافدين إلى عصر الفضاء والمستقبل، "
            "مصممة بأبعاد يوتيوب الرسمية 2560×1440 ومناطق أمان متعددة الأجهزة."
        )
        # Monument band aligned with YouTube mobile safe strip y=508.5..931.5
        band_y, band_h = 508.5, 423.0
        # Upper guiding stars strictly inside TV 10% EBU R95 safe zone (x in [256, 2304], y in [144, 1296])
        star_main = (368.0, 260.0, 0.66)       # bbox: x=[302, 434], y=[194, 326]
        star_comp = (496.0, 212.0, 0.34)       # bbox: x=[462, 530], y=[178, 246]
        # Hero nameplate strictly inside mobile safe zone (x in [507, 2053], y in [508.5, 931.5])
        plate_cx = 1280.0
        plate_x0, plate_x1 = 760.0, 1800.0
        plate_y0, plate_y1 = 524.0, 654.0
        wing_outer_dx, wing_inner_dx = 74.0, 42.0
        hero_font_size = 92.0
        hero_cy = 589.0
        # Schedule pill centered strictly inside mobile safe zone directly under nameplate
        pill_w, pill_h = 620.0, 56.0
        pill_x = plate_cx - pill_w / 2.0       # 970..1590
        pill_y = 666.0                         # 666..722
        pill_font_size = 33.0
        # 8 relief metopes: 172px cards, 18px gaps -> x in [529, 2031], y in [738, 892]
        metope_start_x = 529.0
        metope_w, metope_h, metope_gap = 172.0, 154.0, 18.0
        metope_y = 738.0
        icon_scale = 0.92
        plinth_y = 902.0
        orbit_path = "M 2300 430 Q 1340 150 450 255"
        orbit_nodes = ((1540.0, 232.0, 6.0, BRAND_COLOR_ORBIT), (940.0, 202.0, 8.0, BRAND_COLOR_GREEN))
    else:
        width, height = FB_CANVAS
        suffix = "Fb"
        title_id, desc_id = "fbCoverTitle", "fbCoverDesc"
        title_ar = "الفرقدي العراقي — غلاف فيسبوك الرسمي"
        desc_ar = (
            "نصب المستقبل: جدارية تقنية تمتد من اللوح المسماري في بلاد الرافدين إلى عصر الفضاء والمستقبل، "
            "مصممة بإحداثيات أصلية لأبعاد غلاف فيسبوك 1640×924 ومناطق أمان الحاسوب والهاتف."
        )
        # Monument band covering Facebook safe area y=150..774
        band_y, band_h = 150.0, 624.0
        # Guiding stars strictly inside Facebook safe area (x in [180, 1460], y in [150, 774])
        star_main = (256.0, 224.0, 0.48)       # bbox: x=[208, 304], y=[176, 272]
        star_comp = (340.0, 198.0, 0.25)       # bbox: x=[315, 365], y=[173, 223]
        # Hero nameplate strictly inside Facebook safe area
        plate_cx = 820.0
        plate_x0, plate_x1 = 385.0, 1255.0
        plate_y0, plate_y1 = 248.0, 392.0
        wing_outer_dx, wing_inner_dx = 54.0, 30.0
        hero_font_size = 86.0
        hero_cy = 320.0
        # Schedule pill strictly inside Facebook safe area
        pill_w, pill_h = 560.0, 60.0
        pill_x = plate_cx - pill_w / 2.0       # 540..1100
        pill_y = 412.0                         # 412..472
        pill_font_size = 31.0
        # 8 relief metopes: 140px cards, 16px gaps -> x in [204, 1436], y in [516, 706]
        metope_start_x = 204.0
        metope_w, metope_h, metope_gap = 140.0, 190.0, 16.0
        metope_y = 516.0
        icon_scale = 0.78
        plinth_y = 724.0
        orbit_path = "M 1455 245 Q 890 154 316 216"
        orbit_nodes = ((1120.0, 186.0, 5.5, BRAND_COLOR_ORBIT), (720.0, 178.0, 7.0, BRAND_COLOR_GREEN))

    # Build outlined Arabic hero title (extrusion shadow + primary fill) and schedule pill text
    hero_shadow_svg, _ = _brand_render_outlined_text_group(
        BRAND_CHANNEL_TITLE_AR,
        group_id="heroTitleExtrusion",
        fill=BRAND_COLOR_EXTRUSION,
        font_weight="Black",
        font_size=hero_font_size,
        center_x=plate_cx + 3.0,
        center_y=hero_cy + 4.0,
        aria_hidden=True,
        indent="    ",
    )
    hero_main_svg, _ = _brand_render_outlined_text_group(
        BRAND_CHANNEL_TITLE_AR,
        group_id="heroTitleText",
        fill=BRAND_COLOR_HERO_TEXT,
        font_weight="Black",
        font_size=hero_font_size,
        center_x=plate_cx,
        center_y=hero_cy,
        aria_hidden=False,
        indent="    ",
    )
    pill_cy = pill_y + pill_h / 2.0
    dot_cx = pill_x + pill_w - 30.0
    pill_text_cx = pill_x + (pill_w - 44.0) / 2.0
    pill_text_svg, _ = _brand_render_outlined_text_group(
        BRAND_SCHEDULE_TEXT_AR,
        group_id="schedulePillText",
        fill=BRAND_COLOR_GREEN,
        font_weight="Bold",
        font_size=pill_font_size,
        center_x=pill_text_cx,
        center_y=pill_cy,
        aria_hidden=False,
        indent="      ",
    )

    # Build the 8 metope frames and relief icons (RTL chronological order: right -> left)
    metope_rects: list[str] = []
    relief_icons: list[str] = []
    station_dots: list[str] = []
    for idx in range(8):
        # Rightmost slot is idx=0 (Cuneiform), leftmost slot is idx=7 (Future Human)
        slot_from_left = 7 - idx
        mx = metope_start_x + slot_from_left * (metope_w + metope_gap)
        mcx = mx + metope_w / 2.0
        mcy = metope_y + metope_h / 2.0
        metope_rects.append(
            f'      <rect x="{mx:.2f}" y="{metope_y:.2f}" width="{metope_w:.2f}" '
            f'height="{metope_h:.2f}" rx="8" />'
        )
        relief_icons.append(_brand_relief_icon_markup(idx, mcx, mcy, icon_scale, suffix=suffix))
        station_dots.append(f'      <circle cx="{mcx:.2f}" cy="{plinth_y + 4.0:.2f}" r="4.5" />')

    starfield_svg = _brand_starfield_markup(width, height, band_y, band_y + band_h)
    sm_x, sm_y, sm_s = star_main
    sc_x, sc_y, sc_s = star_comp
    halo_r = round(130.0 * sm_s / 0.66, 1)

    return f"""<svg
  xmlns="http://www.w3.org/2000/svg"
  viewBox="0 0 {width} {height}"
  width="{width}"
  height="{height}"
  role="img"
  xml:lang="ar"
  lang="ar"
  aria-labelledby="{title_id} {desc_id}"
>
  <title id="{title_id}">{title_ar}</title>
  <desc id="{desc_id}">{desc_ar}</desc>

  <defs>
    <!-- Deep Space Background Gradient -->
    <radialGradient id="cosmosBg{suffix}" cx="50%" cy="45%" r="75%" fx="30%" fy="30%">
      <stop offset="0%" stop-color="#1E0446" />
      <stop offset="50%" stop-color="{BRAND_COLOR_BG_CORE}" />
      <stop offset="100%" stop-color="#060010" />
    </radialGradient>

    <!-- Monument Wall Gradient -->
    <linearGradient id="monumentWall{suffix}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#1D0342" />
      <stop offset="50%" stop-color="{BRAND_COLOR_WALL_BG}" />
      <stop offset="100%" stop-color="{BRAND_COLOR_HERO_BG}" />
    </linearGradient>

    <!-- High-Contrast Hero Nameplate Gradient -->
    <linearGradient id="heroPlate{suffix}" x1="0%" y1="0%" x2="0%" y2="100%">
      <stop offset="0%" stop-color="#110029" />
      <stop offset="100%" stop-color="{BRAND_COLOR_HERO_BG}" />
    </linearGradient>

    <!-- Dual WCAG 2.2 + APCA Compliant Relief Gradients (C.VIOLET #C6B4FC / #A78BFA on #0E0020) -->
    <linearGradient id="reliefLit{suffix}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{BRAND_COLOR_RELIEF_LIT}" />
      <stop offset="100%" stop-color="{BRAND_COLOR_RELIEF_SHADE}" />
    </linearGradient>

    <linearGradient id="reliefShade{suffix}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{BRAND_COLOR_RELIEF_SHADE}" />
      <stop offset="100%" stop-color="{BRAND_COLOR_BORDER}" />
    </linearGradient>

    <!-- High-Contrast Lavender Rim Gradient -->
    <linearGradient id="indigoRim{suffix}" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{BRAND_COLOR_RIM}" />
      <stop offset="50%" stop-color="{BRAND_COLOR_RELIEF_LIT}" />
      <stop offset="100%" stop-color="{BRAND_COLOR_BORDER}" />
    </linearGradient>

    <!-- Horizontal Plinth Beam -->
    <linearGradient id="plinthBeam{suffix}" x1="0%" y1="0%" x2="100%" y2="0%">
      <stop offset="0%" stop-color="{BRAND_COLOR_RELIEF_SHADE}" />
      <stop offset="50%" stop-color="{BRAND_COLOR_RIM}" />
      <stop offset="100%" stop-color="{BRAND_COLOR_RELIEF_SHADE}" />
    </linearGradient>

    <!-- Orbit Trail Gradient -->
    <linearGradient id="orbitArcGrad{suffix}" x1="100%" y1="0%" x2="0%" y2="0%">
      <stop offset="0%" stop-color="{BRAND_COLOR_ORBIT}" stop-opacity="0.25" />
      <stop offset="60%" stop-color="{BRAND_COLOR_ORBIT}" stop-opacity="0.75" />
      <stop offset="100%" stop-color="{BRAND_COLOR_ORBIT_LIGHT}" stop-opacity="0.95" />
    </linearGradient>

    <!-- Guiding Star Halo & Green Orb Glow -->
    <radialGradient id="starHalo{suffix}" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{BRAND_COLOR_RELIEF_LIT}" stop-opacity="0.38" />
      <stop offset="55%" stop-color="{BRAND_COLOR_ORBIT}" stop-opacity="0.14" />
      <stop offset="100%" stop-color="{BRAND_COLOR_BG_CORE}" stop-opacity="0" />
    </radialGradient>

    <radialGradient id="greenOrbGlow{suffix}" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="{BRAND_COLOR_GREEN}" stop-opacity="0.55" />
      <stop offset="60%" stop-color="{BRAND_COLOR_GREEN}" stop-opacity="0.18" />
      <stop offset="100%" stop-color="{BRAND_COLOR_GREEN}" stop-opacity="0" />
    </radialGradient>

    <!-- Reusable 5-Pointed Geometric Guiding Star Symbols (Unit Radius = 100) -->
    <g id="fivePointStarMain{suffix}">
      <polygon
        points="0,-100 22.45,-30.90 95.11,-30.90 36.33,11.80 58.78,80.90 0,38.20 -58.78,80.90 -36.33,11.80 -95.11,-30.90 -22.45,-30.90"
        fill="{BRAND_COLOR_RELIEF_LIT}"
      />
      <polygon points="0,0 0,-100 22.45,-30.90" fill="{BRAND_COLOR_RIM}" opacity="0.75" />
      <polygon points="0,0 58.78,80.90 0,38.20" fill="{BRAND_COLOR_RELIEF_SHADE}" opacity="0.65" />
      <polygon
        points="0,-48 10.78,-14.83 45.65,-14.83 17.44,5.66 28.21,38.83 0,18.34 -28.21,38.83 -17.44,5.66 -45.65,-14.83 -10.78,-14.83"
        fill="{BRAND_COLOR_HERO_TEXT}"
      />
    </g>

    <g id="fivePointStarCompanion{suffix}">
      <polygon
        points="0,-100 22.45,-30.90 95.11,-30.90 36.33,11.80 58.78,80.90 0,38.20 -58.78,80.90 -36.33,11.80 -95.11,-30.90 -22.45,-30.90"
        fill="{BRAND_COLOR_ORBIT}"
      />
      <polygon points="0,0 0,-100 22.45,-30.90" fill="{BRAND_COLOR_ORBIT_LIGHT}" opacity="0.75" />
      <polygon
        points="0,-46 10.33,-14.21 43.75,-14.21 16.71,5.43 27.04,37.21 0,17.57 -27.04,37.21 -16.71,5.43 -43.75,-14.21 -10.33,-14.21"
        fill="{BRAND_COLOR_HERO_TEXT}"
      />
    </g>
  </defs>

  <!-- BASE CANVAS ({width} x {height}) -->
  <rect width="{width}" height="{height}" fill="{BRAND_COLOR_BG_CORE}" />
  <rect width="{width}" height="{height}" fill="url(#cosmosBg{suffix})" />

  <!-- 1. SKY & GUIDING STARS ("الفرقدان") -->
  <g id="sky">
{starfield_svg}
    <path d="{orbit_path}" fill="none" stroke="url(#orbitArcGrad{suffix})" stroke-width="5" stroke-linecap="round" />
    <circle cx="{orbit_nodes[0][0]:.1f}" cy="{orbit_nodes[0][1]:.1f}" r="{orbit_nodes[0][2]:.1f}" fill="{orbit_nodes[0][3]}" />
    <circle cx="{orbit_nodes[1][0]:.1f}" cy="{orbit_nodes[1][1]:.1f}" r="{orbit_nodes[1][2]:.1f}" fill="{orbit_nodes[1][3]}" />
  </g>

  <!-- 2. THE FRIEZE (Monument Wall, Hero Nameplate & 8 Relief Metopes) -->
  <g id="frieze">
    <rect x="0" y="{band_y:.1f}" width="{width}" height="{band_h:.1f}" fill="url(#monumentWall{suffix})" />
    <rect x="0" y="{band_y:.1f}" width="{width}" height="4" fill="{BRAND_COLOR_BORDER}" opacity="0.70" />
    <rect x="0" y="{band_y + band_h - 4.0:.1f}" width="{width}" height="4" fill="{BRAND_COLOR_BORDER}" opacity="0.50" />

    <!-- Guiding Stars ("الفرقدان") inside Safe Zone -->
    <g id="guidingStars">
      <circle cx="{sm_x:.1f}" cy="{sm_y:.1f}" r="{halo_r:.1f}" fill="url(#starHalo{suffix})" />
      <use id="starCompanion" href="#fivePointStarCompanion{suffix}" transform="translate({sc_x:.1f}, {sc_y:.1f}) scale({sc_s:.2f})" />
      <use id="starMain" href="#fivePointStarMain{suffix}" transform="translate({sm_x:.1f}, {sm_y:.1f}) scale({sm_s:.2f})" />
    </g>

    <!-- Hero Nameplate Sanctuary -->
    <g id="heroNameplate">
      <polygon
        points="{plate_x0 - wing_outer_dx:.1f},{plate_y0 + 12:.1f} {plate_x0 - wing_inner_dx + 16:.1f},{plate_y0 + 12:.1f} {plate_x0 - wing_inner_dx:.1f},{plate_y1:.1f} {plate_x0 - wing_outer_dx - 16:.1f},{plate_y1:.1f}"
        fill="#241047"
        stroke="{BRAND_COLOR_BORDER}"
        stroke-width="3"
      />
      <polygon
        points="{plate_x1 + wing_outer_dx:.1f},{plate_y0 + 12:.1f} {plate_x1 + wing_inner_dx - 16:.1f},{plate_y0 + 12:.1f} {plate_x1 + wing_inner_dx:.1f},{plate_y1:.1f} {plate_x1 + wing_outer_dx + 16:.1f},{plate_y1:.1f}"
        fill="#241047"
        stroke="{BRAND_COLOR_BORDER}"
        stroke-width="3"
      />
      <polygon
        points="{plate_x0:.1f},{plate_y0:.1f} {plate_x1:.1f},{plate_y0:.1f} {plate_x1 + 18:.1f},{plate_y1:.1f} {plate_x0 - 18:.1f},{plate_y1:.1f}"
        fill="url(#heroPlate{suffix})"
        stroke="url(#indigoRim{suffix})"
        stroke-width="5"
        stroke-linejoin="round"
      />
      <polygon
        points="{plate_x0 + 14:.1f},{plate_y0 + 10:.1f} {plate_x1 - 14:.1f},{plate_y0 + 10:.1f} {plate_x1 + 2:.1f},{plate_y1 - 10:.1f} {plate_x0 - 2:.1f},{plate_y1 - 10:.1f}"
        fill="none"
        stroke="{BRAND_COLOR_ORBIT}"
        stroke-width="2"
        opacity="0.60"
      />
    </g>

    <!-- 8 Sculpted Relief Metopes (Strictly Inside Safe Zone) -->
    <g id="metopeFrames" fill="{BRAND_COLOR_METOPE_BG}" stroke="{BRAND_COLOR_BORDER}" stroke-width="3">
{chr(10).join(metope_rects)}
    </g>

    <g id="reliefIcons">
{chr(10).join(relief_icons)}
    </g>

    <!-- Monument Plinth & Era Station Markers -->
    <rect x="{metope_start_x:.1f}" y="{plinth_y:.1f}" width="{8 * metope_w + 7 * metope_gap:.1f}" height="8" rx="4" fill="url(#plinthBeam{suffix})" />
    <g id="stationMarkers" fill="{BRAND_COLOR_GREEN}">
{chr(10).join(station_dots)}
    </g>
  </g>

  <!-- 3. OUTLINED ARABIC TYPOGRAPHY (Self-Contained Vector Paths) -->
  <g id="outlinedTypography">
{hero_shadow_svg}
{hero_main_svg}
    <g id="schedulePill">
      <rect
        x="{pill_x:.2f}"
        y="{pill_y:.2f}"
        width="{pill_w:.2f}"
        height="{pill_h:.2f}"
        rx="14"
        fill="{BRAND_COLOR_PILL_BG}"
        stroke="{BRAND_COLOR_GREEN}"
        stroke-width="3"
      />
      <circle cx="{dot_cx:.2f}" cy="{pill_cy:.2f}" r="8" fill="{BRAND_COLOR_GREEN}" />
{pill_text_svg}
    </g>
  </g>
</svg>
"""


def _brand_atomic_write_text(path: Path, content: str) -> Path:
    """Atomically write UTF-8 text via sibling temp file + os.replace()."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            dir=path.parent,
            prefix=f".{path.stem}.",
            suffix=".tmp.svg",
            encoding="utf-8",
            delete=False,
        ) as fh:
            fh.write(content)
            tmp_path = Path(fh.name)
        os.replace(tmp_path, path)
        tmp_path = None
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
    return path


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
        _brand_atomic_write_text(dest, svg_markup)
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
        _brand_atomic_write_text(dest, svg_markup)
        written[fname] = dest
    return written


# ---------------------------------------------------------------------------
# 4. Deterministic sRGB ICC-Embedded PNG Master Exporter
# ---------------------------------------------------------------------------

def _brand_srgb_icc_bytes() -> bytes:
    """Return canonical ITU-R BT.709 sRGB ICC profile bytes via Pillow ImageCms."""
    from PIL import ImageCms

    profile = ImageCms.createProfile("sRGB")
    return ImageCms.ImageCmsProfile(profile).tobytes()


def _brand_rasterize_svg_exact(
    svg_markup: str,
    out_png: Path,
    width: int,
    height: int,
    *,
    transparent: bool = False,
    timeout: int = BRAND_SUBPROCESS_TIMEOUT,
) -> Path:
    """Sanitize SVG markup, rasterize at exact ``(width, height)``, embed sRGB ICC profile, and write atomically."""
    from PIL import Image

    clean_svg = sanitize_svg_markup(svg_markup, reject_dtd=True)
    out_png.parent.mkdir(parents=True, exist_ok=True)

    tmp_svg: Path | None = None
    tmp_raw_png: Path | None = None
    tmp_final_png: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".svg", encoding="utf-8", delete=False) as fh:
            fh.write(clean_svg)
            tmp_svg = Path(fh.name).resolve()

        with tempfile.NamedTemporaryFile(
            dir=out_png.parent,
            prefix=f".{out_png.stem}.raw.",
            suffix=".tmp.png",
            delete=False,
        ) as fh:
            tmp_raw_png = Path(fh.name).resolve()

        rendered = False
        # 1. Preferred: rsvg-convert (librsvg2-bin — fast, accurate gradients/strokes)
        rsvg_bin = shutil.which("rsvg-convert")
        if rsvg_bin and not rendered:
            res = subprocess.run(
                [
                    rsvg_bin,
                    "-w", str(width),
                    "-h", str(height),
                    "-o", str(tmp_raw_png),
                    "--", str(tmp_svg),
                ],
                capture_output=True,
                check=False,
                timeout=timeout,
            )
            rendered = res.returncode == 0 and tmp_raw_png.exists() and tmp_raw_png.stat().st_size > 0

        # 2. Fallback: cairosvg
        if not rendered:
            try:
                import cairosvg

                cairosvg.svg2png(
                    bytestring=clean_svg.encode("utf-8"),
                    write_to=str(tmp_raw_png),
                    output_width=width,
                    output_height=height,
                )
                rendered = tmp_raw_png.exists() and tmp_raw_png.stat().st_size > 0
            except Exception:
                rendered = False

        # 3. Fallback: isolated headless Chromium (JS disabled, offline proxy)
        if not rendered:
            chrome_bin = (
                shutil.which("google-chrome")
                or shutil.which("chromium")
                or shutil.which("chromium-browser")
            )
            if chrome_bin:
                tmp_html: Path | None = None
                try:
                    html = (
                        "<!doctype html><html><head><meta charset='utf-8'>"
                        f"<style>html,body{{margin:0;padding:0;width:{width}px;height:{height}px;"
                        "overflow:hidden;background:transparent;}</style></head>"
                        f"<body>{clean_svg}</body></html>"
                    )
                    with tempfile.NamedTemporaryFile(mode="w", suffix=".html", encoding="utf-8", delete=False) as hfh:
                        hfh.write(html)
                        tmp_html = Path(hfh.name).resolve()
                    cmd = [
                        chrome_bin,
                        "--headless=new",
                        "--no-sandbox",
                        "--disable-gpu",
                        "--disable-javascript",
                        "--proxy-server=http://127.0.0.1:0",
                        "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost",
                        f"--window-size={width},{height}",
                        "--hide-scrollbars",
                        f"--screenshot={tmp_raw_png}",
                    ]
                    if transparent:
                        cmd.append("--default-background-color=00000000")
                    cmd.append(tmp_html.as_uri())
                    res = subprocess.run(cmd, capture_output=True, check=False, timeout=timeout)
                    rendered = res.returncode == 0 and tmp_raw_png.exists() and tmp_raw_png.stat().st_size > 0
                finally:
                    if tmp_html is not None:
                        tmp_html.unlink(missing_ok=True)

        if not rendered:
            raise RuntimeError(
                f"Failed to rasterize SVG to {out_png.name}: install librsvg2-bin, cairosvg, or chromium."
            )

        with Image.open(tmp_raw_png) as img:
            if transparent:
                out_img = img.convert("RGBA")
            else:
                out_img = img.convert("RGBA") if img.mode == "RGBA" else img.convert("RGB")
            if out_img.size != (width, height):
                out_img = out_img.resize((width, height), Image.Resampling.LANCZOS)

            icc_bytes = _brand_srgb_icc_bytes()
            with tempfile.NamedTemporaryFile(
                dir=out_png.parent,
                prefix=f".{out_png.stem}.",
                suffix=".tmp.png",
                delete=False,
            ) as fh:
                tmp_final_png = Path(fh.name).resolve()
            out_img.save(tmp_final_png, format="PNG", icc_profile=icc_bytes, optimize=True)

        os.replace(tmp_final_png, out_png)
        tmp_final_png = None
        return out_png
    finally:
        for p in (tmp_svg, tmp_raw_png, tmp_final_png):
            if p is not None:
                p.unlink(missing_ok=True)


def brand_export_all_pngs(brand_dir: Path = BRAND_ASSETS_DIR) -> dict[str, Path]:
    """Export all 4 canonical sRGB ICC-profile-embedded PNG masters in ``assets/brand/``."""
    exported: dict[str, Path] = {}
    for svg_name, png_name, w, h, transparent in BRAND_PNG_SPECS:
        svg_path = brand_dir / svg_name
        if not svg_path.is_file():
            raise FileNotFoundError(f"Missing brand SVG source: {svg_path}")
        png_path = brand_dir / png_name
        _brand_rasterize_svg_exact(
            svg_path.read_text(encoding="utf-8"),
            png_path,
            w,
            h,
            transparent=transparent,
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


def brand_audit_svg_hygiene(svg_path: Path) -> dict[str, Any]:
    """Validate XML, sanitization, zero unused <defs>, zero <text>/font-family, and Arabic policy."""
    violations: list[str] = []
    if not svg_path.is_file():
        return {"ok": False, "file": svg_path.name, "violations": [f"Missing SVG: {svg_path}"]}

    raw = svg_path.read_text(encoding="utf-8")
    try:
        sanitize_svg_markup(raw, reject_dtd=True)
    except Exception as exc:
        violations.append(f"SVG sanitization failed: {exc}")

    try:
        root = ET.fromstring(raw)
    except ET.ParseError as exc:
        return {"ok": False, "file": svg_path.name, "violations": [f"Invalid XML: {exc}"]}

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

    # 4. Banner-specific checks: aria-label on outlined text + zero global scale wrapper on Facebook
    if svg_path.name.startswith("banner_"):
        aria_labels = [e.attrib.get("aria-label", "") for e in root.iter() if e.attrib.get("aria-label")]
        if BRAND_CHANNEL_TITLE_AR not in aria_labels:
            violations.append(f"Missing aria-label={BRAND_CHANNEL_TITLE_AR!r} on outlined title group")
        if BRAND_SCHEDULE_TEXT_AR not in aria_labels:
            violations.append(f"Missing aria-label={BRAND_SCHEDULE_TEXT_AR!r} on outlined schedule group")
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


def brand_audit_banner_safe_zones(svg_path: Path, platform: str) -> dict[str, Any]:
    """Verify viewBox and all critical banner elements against multi-device safe zones."""
    violations: list[str] = []
    if not svg_path.is_file():
        return {"ok": False, "platform": platform, "violations": [f"Missing SVG: {svg_path}"]}

    root = ET.fromstring(svg_path.read_text(encoding="utf-8"))
    exp_w, exp_h = YT_CANVAS if platform == "youtube" else FB_CANVAS
    vb = root.attrib.get("viewBox", "")
    if vb != f"0 0 {exp_w} {exp_h}":
        violations.append(f"Expected viewBox '0 0 {exp_w} {exp_h}', got {vb!r}")

    primary_safe = YT_MOBILE_SAFE if platform == "youtube" else FB_SAFE
    stars_safe = YT_TV_SAFE if platform == "youtube" else FB_SAFE

    by_id = {e.attrib["id"]: e for e in root.iter() if "id" in e.attrib}

    # 1. Hero nameplate polygons
    hero_group = by_id.get("heroNameplate")
    if hero_group is None:
        violations.append("Missing #heroNameplate group")
    else:
        for poly in hero_group.iter():
            if _brand_local_tag(poly.tag) == "polygon":
                bb = _brand_parse_points_bbox(poly.attrib.get("points", ""))
                if bb and not _brand_bbox_inside(bb, primary_safe):
                    violations.append(f"heroNameplate polygon {bb} outside safe zone {primary_safe}")

    # 2. Outlined title & schedule pill text bounding boxes
    for gid in ("heroTitleText", "schedulePillText"):
        grp = by_id.get(gid)
        if grp is None:
            violations.append(f"Missing #{gid} group")
            continue
        bb_str = grp.attrib.get("data-bbox", "")
        parts = [float(x) for x in bb_str.split(",")] if bb_str else []
        if len(parts) != 4:
            violations.append(f"Missing data-bbox on #{gid}")
        else:
            bb = (parts[0], parts[1], parts[2], parts[3])
            if not _brand_bbox_inside(bb, primary_safe):
                violations.append(f"#{gid} bbox {bb} outside safe zone {primary_safe}")

    # 3. Schedule pill container rect
    pill_group = by_id.get("schedulePill")
    if pill_group is None:
        violations.append("Missing #schedulePill group")
    else:
        for rect in pill_group:
            if _brand_local_tag(rect.tag) == "rect":
                x = _brand_parse_float_attr(rect, "x")
                y = _brand_parse_float_attr(rect, "y")
                w = _brand_parse_float_attr(rect, "width")
                h = _brand_parse_float_attr(rect, "height")
                bb = (x, y, x + w, y + h)
                if not _brand_bbox_inside(bb, primary_safe):
                    violations.append(f"schedulePill rect {bb} outside safe zone {primary_safe}")

    # 4. All 8 relief metopes
    metope_group = by_id.get("metopeFrames")
    if metope_group is None:
        violations.append("Missing #metopeFrames group")
    else:
        rects = [c for c in metope_group if _brand_local_tag(c.tag) == "rect"]
        if len(rects) != 8:
            violations.append(f"Expected 8 metope frames, found {len(rects)}")
        for i, rect in enumerate(rects):
            x = _brand_parse_float_attr(rect, "x")
            y = _brand_parse_float_attr(rect, "y")
            w = _brand_parse_float_attr(rect, "width")
            h = _brand_parse_float_attr(rect, "height")
            bb = (x, y, x + w, y + h)
            if not _brand_bbox_inside(bb, primary_safe):
                violations.append(f"Metope #{i + 1} rect {bb} outside safe zone {primary_safe}")

    # 5. Guiding stars inside TV 10% (YouTube) or universal safe zone (Facebook)
    for star_id in ("starMain", "starCompanion"):
        star_el = by_id.get(star_id)
        if star_el is None:
            violations.append(f"Missing #{star_id} guiding star")
            continue
        bb = _brand_parse_use_star_bbox(star_el)
        if bb is None:
            violations.append(f"Could not parse transform on #{star_id}")
        elif not _brand_bbox_inside(bb, stars_safe):
            violations.append(f"Guiding star #{star_id} bbox {bb} outside safe zone {stars_safe}")

    return {
        "ok": len(violations) == 0,
        "platform": platform,
        "file": svg_path.name,
        "violations": violations,
    }


def brand_audit_avatar_geometry_and_strokes(
    logo_final_svg: Path,
    logo_nobg_svg: Path,
    logo_nobg_png: Path,
) -> dict[str, Any]:
    """Validate avatar stroke widths (>= 24px), circular-crop radial occupancy (<= 85%), and vertical offset (<= 3%)."""
    from PIL import Image

    violations: list[str] = []
    min_stroke_seen = float("inf")

    for svg_path in (logo_final_svg, logo_nobg_svg):
        if not svg_path.is_file():
            violations.append(f"Missing avatar SVG: {svg_path}")
            continue
        root = ET.fromstring(svg_path.read_text(encoding="utf-8"))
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


def brand_audit_contrast_pairs() -> dict[str, Any]:
    """Validate all canonical brand foreground/background pairs against dual WCAG 2.2 + APCA thresholds."""
    # (label, fg, bg, min_wcag, min_apca)
    pairs: tuple[tuple[str, str, str, float, float], ...] = (
        ("avatar_perimeter_on_youtube_dark", BRAND_COLOR_BORDER, YOUTUBE_DARK_UI_BG, WCAG_AA_LARGE, APCA_LC_LARGE),
        ("avatar_perimeter_on_facebook_dark", BRAND_COLOR_BORDER, FACEBOOK_DARK_UI_BG, WCAG_AA_LARGE, APCA_LC_LARGE),
        ("avatar_ziggurat_lit_on_bg", BRAND_COLOR_RELIEF_LIT, BRAND_COLOR_BG_CORE, WCAG_AA_LARGE, APCA_LC_LARGE),
        ("avatar_ziggurat_shade_on_bg", BRAND_COLOR_RELIEF_SHADE, BRAND_COLOR_BG_CORE, WCAG_AA_LARGE, APCA_LC_LARGE),
        ("avatar_ziggurat_rim_on_bg", BRAND_COLOR_RIM, BRAND_COLOR_BG_CORE, WCAG_AA_LARGE, APCA_LC_LARGE),
        ("avatar_orbit_on_bg", BRAND_COLOR_ORBIT, BRAND_COLOR_BG_CORE, WCAG_AA_LARGE, APCA_LC_LARGE),
        ("avatar_satellite_on_bg", BRAND_COLOR_GREEN, BRAND_COLOR_BG_CORE, WCAG_AA_LARGE, APCA_LC_LARGE),
        ("banner_metope_border_on_wall", BRAND_COLOR_BORDER, BRAND_COLOR_WALL_BG, WCAG_AA_LARGE, APCA_LC_LARGE),
        ("banner_relief_lit_on_metope", BRAND_COLOR_RELIEF_LIT, BRAND_COLOR_METOPE_BG, WCAG_AA_LARGE, APCA_LC_LARGE),
        ("banner_relief_shade_on_metope", BRAND_COLOR_RELIEF_SHADE, BRAND_COLOR_METOPE_BG, WCAG_AA_LARGE, APCA_LC_LARGE),
        ("banner_hero_title_on_plate", BRAND_COLOR_HERO_TEXT, BRAND_COLOR_HERO_BG, 7.0, APCA_LC_FLUENT_BODY),
        ("banner_schedule_text_on_pill", BRAND_COLOR_GREEN, BRAND_COLOR_PILL_BG, WCAG_AA_NORMAL, APCA_LC_BODY),
    )
    results: list[dict[str, Any]] = []
    violations: list[str] = []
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
    from PIL import Image, ImageFilter

    violations: list[str] = []
    files_report: dict[str, Any] = {}

    for _svg_name, png_name, exp_w, exp_h, expect_alpha in BRAND_PNG_SPECS:
        png_path = brand_dir / png_name
        if not png_path.is_file():
            violations.append(f"Missing PNG master: {png_name}")
            files_report[png_name] = {"ok": False, "exists": False}
            continue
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
                    res = subprocess.run(
                        [s2_bin, str(tmp_ref), str(tmp_rt)],
                        capture_output=True,
                        text=True,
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
    contrast = brand_audit_contrast_pairs()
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
