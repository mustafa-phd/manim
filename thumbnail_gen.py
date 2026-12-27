#!/usr/bin/env python3
"""Institutional 4K 16:9 (3840x2160) Arabic Thumbnail Generator (Alfarqadi Aliraqi).

Strict `shuhra` thumbnail rules enforced programmatically:
- Exact 4K 16:9 resolution: 3840x2160.
- Dark indigo `#12002B` base with institutional radial studio lighting (never flat, never pure black).
- Strictly NO channel logo: forbids `brand/logo_nobg.svg`, `logo_final.svg`, or any logo compositing.
- Two large emotional questions in crisp, bold, properly shaped RTL Noto Kufi Arabic
  (via Pillow RAQM / HarfBuzz + FriBidi — zero broken/disconnected Arabic letters).
- Programmatic WCAG 2.2 AA/AAA contrast verified against actual rendered background pixels.
- 10% safe margins (80% content zone) and bottom-right YouTube timestamp badge zone kept clear.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import tempfile
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, features

from arabic_text import AR_FONT, load_kufi_pil_font, resolve_kufi_font_path

REPO_ROOT = Path(__file__).resolve().parent
ICONS_ROOT = REPO_ROOT / "icons"
DEFAULT_OUTPUT_DIR = REPO_ROOT / "deliver" / "thumbnails"
DEFAULT_OUTPUT_PNG = DEFAULT_OUTPUT_DIR / "iraq_trillion_4k.png"
DEFAULT_MANIFEST_JSON = DEFAULT_OUTPUT_DIR / "manifest.json"

THUMB_WIDTH = 3840
THUMB_HEIGHT = 2160

DARK_INDIGO = "#12002B"
INDIGO = "#4B0082"
GOLD = "#F5B82E"
CREAM = "#FFF7E6"
WHITE = "#FFFFFF"
CORAL = "#FF7A90"
BLUE = "#38BDF8"
GREEN = "#10B981"
SURFACE_BADGE = "#26104D"

# Safe margins: 10% all sides (80% content zone)
SAFE_MARGIN_X = int(THUMB_WIDTH * 0.10)   # 384
SAFE_MARGIN_Y = int(THUMB_HEIGHT * 0.10)  # 216
SAFE_BOX = (
    SAFE_MARGIN_X,
    SAFE_MARGIN_Y,
    THUMB_WIDTH - SAFE_MARGIN_X,
    THUMB_HEIGHT - SAFE_MARGIN_Y,
)

# Bottom-right YouTube timestamp exclusion zone (kept strictly clear of text/badges)
TIMESTAMP_EXCLUSION_BOX = (3120, 1760, THUMB_WIDTH, THUMB_HEIGHT)

_DIACRITICS_RE = re.compile(r"[\u064B-\u0652\u0670\u06D6-\u06DC\u06DF-\u06E4\u06E7\u06E8\u06EA-\u06ED]")
_FORBIDDEN_LOGO_PATTERNS = ("logo", "brand/", "brand\\")


# ---------------------------------------------------------------------------
# WCAG 2.2 Contrast Helpers
# ---------------------------------------------------------------------------
def _srgb_to_linear(c: float) -> float:
    x = c / 255.0
    return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4


def hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    h = hex_color.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    if len(h) != 6:
        raise ValueError(f"Invalid hex color: {hex_color!r}")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def rgb_luminance(rgb: Sequence[float]) -> float:
    return (
        0.2126 * _srgb_to_linear(float(rgb[0]))
        + 0.7152 * _srgb_to_linear(float(rgb[1]))
        + 0.0722 * _srgb_to_linear(float(rgb[2]))
    )


def contrast_ratio_rgb(fg_rgb: Sequence[float], bg_rgb: Sequence[float]) -> float:
    l1, l2 = sorted((rgb_luminance(fg_rgb), rgb_luminance(bg_rgb)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def measure_region_contrast(
    background_img: Image.Image,
    bbox: Tuple[int, int, int, int],
    fg_hex: str,
) -> float:
    """Measure WCAG 2.2 contrast ratio of fg_hex against rendered background pixels in bbox."""
    x0 = max(0, int(bbox[0]))
    y0 = max(0, int(bbox[1]))
    x1 = min(background_img.width, int(bbox[2]))
    y1 = min(background_img.height, int(bbox[3]))
    if x1 <= x0 or y1 <= y0:
        raise ValueError(f"Empty bounding box for contrast measurement: {bbox}")
    crop = np.asarray(background_img.crop((x0, y0, x1, y1)).convert("RGB"), dtype=np.float64)
    # Use 90th-percentile brightest background pixel in the region for conservative WCAG check
    mean_rgb = crop.mean(axis=(0, 1))
    p90_rgb = np.percentile(crop.reshape(-1, 3), 90, axis=0)
    fg_rgb = hex_to_rgb(fg_hex)
    return min(contrast_ratio_rgb(fg_rgb, mean_rgb), contrast_ratio_rgb(fg_rgb, p90_rgb))


# ---------------------------------------------------------------------------
# Font & Arabic Text Preparation (Pillow RAQM / HarfBuzz + FriBidi)
# ---------------------------------------------------------------------------
REQUIRED_FONT_FAMILY = AR_FONT


def _is_valid_noto_kufi_path(path: Path) -> bool:
    return path.is_file() and "notokufiarabic" in path.name.lower()


def resolve_noto_kufi_bold(
    search_paths: Optional[Sequence[Path]] = None,
) -> Path:
    """Strictly locate NotoKufiArabic-Bold.ttf on the system (zero fallback allowed)."""
    if search_paths is None:
        return Path(resolve_kufi_font_path("Bold"))

    for p in tuple(search_paths):
        candidate = Path(p)
        if _is_valid_noto_kufi_path(candidate):
            return candidate
    try:
        out = subprocess.check_output(
            ["fc-match", "-f", "%{family}\t%{file}\n", f"{REQUIRED_FONT_FAMILY}:style=Bold"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except Exception as exc:
        raise FileNotFoundError(
            f"Strict font requirement failed: {REQUIRED_FONT_FAMILY!r} Bold font not found "
            f"(fc-match unavailable: {exc}). Install `fonts-noto-core`."
        ) from exc

    if "\t" in out:
        raw_family, raw_file = out.split("\t", 1)
        families = [f.strip().lower() for f in raw_family.split(",") if f.strip()]
        matched = Path(raw_file.strip())
        if REQUIRED_FONT_FAMILY.lower() in families and _is_valid_noto_kufi_path(matched):
            return matched

    raise FileNotFoundError(
        f"Strict font requirement failed: {REQUIRED_FONT_FAMILY!r} Bold font not found "
        f"(fontconfig resolved {out!r}). Fallback to any non-Kufi or default bitmap font is forbidden."
    )


def load_noto_kufi_font(font_path: Path, size: int) -> ImageFont.FreeTypeFont:
    """Strictly load a Noto Kufi Arabic TrueType font via canonical load_kufi_pil_font()."""
    path = Path(font_path)
    if not path.is_file():
        raise FileNotFoundError(
            f"Strict font requirement failed: font file does not exist: {path}"
        )
    if not _is_valid_noto_kufi_path(path):
        raise ValueError(
            f"Strict font requirement violated: font file {path.name!r} is not {REQUIRED_FONT_FAMILY!r}."
        )
    stem_parts = path.stem.split("-", 1)
    weight = stem_parts[1] if len(stem_parts) == 2 and stem_parts[1] else "Bold"
    font = load_kufi_pil_font(size=size, weight=weight)
    loaded_family = font.getname()[0]
    if loaded_family != REQUIRED_FONT_FAMILY:
        raise ValueError(
            f"Strict font requirement violated: loaded font family {loaded_family!r} from {path}, "
            f"expected {REQUIRED_FONT_FAMILY!r}."
        )
    return font


def normalize_arabic_thumbnail_text(text: str) -> str:
    """Normalize NFC, convert `?` to `؟`, and strip optional diacritics while preserving hamzas."""
    clean = unicodedata.normalize("NFC", text.strip())
    clean = clean.replace("?", "؟").replace("...", "…")
    clean = _DIACRITICS_RE.sub("", clean)
    return clean


def _boxes_intersect(a: Tuple[int, int, int, int], b: Tuple[int, int, int, int]) -> bool:
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


# ---------------------------------------------------------------------------
# Spec & Validation
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ThumbnailSpec:
    """Parameterized specification for a 4K 16:9 institutional thumbnail."""

    question_primary: str = "تخلصك من الورق؟"
    question_secondary: str = "لو ضرائب عالتوصيل؟"
    output_path: Path = DEFAULT_OUTPUT_PNG
    manifest_path: Optional[Path] = DEFAULT_MANIFEST_JSON
    width: int = THUMB_WIDTH
    height: int = THUMB_HEIGHT
    bg_color: str = DARK_INDIGO
    accent_color: str = INDIGO
    primary_color: str = GOLD
    secondary_color: str = CREAM
    highlight_badge: Optional[str] = "بالأرقام الرسمية"
    icon_path: Optional[str] = "icons/fa_pro/duotone/mobile-screen-button.svg"
    secondary_icon_path: Optional[str] = "icons/fa_pro/duotone/file-lines.svg"
    include_logo: bool = False  # Strictly forbidden — enforced below

    def validate(self) -> None:
        if self.include_logo:
            raise ValueError(
                "Channel logo is strictly forbidden on thumbnails (shuhra rule: no logo on thumbnail)."
            )
        for p_attr in (self.icon_path, self.secondary_icon_path):
            if p_attr:
                lower = str(p_attr).lower()
                if any(tok in lower for tok in _FORBIDDEN_LOGO_PATTERNS):
                    raise ValueError(
                        f"Forbidden channel logo asset referenced in thumbnail spec: {p_attr!r}"
                    )
        if self.width != THUMB_WIDTH or self.height != THUMB_HEIGHT:
            raise ValueError(
                f"Thumbnail must be exact 4K 16:9 ({THUMB_WIDTH}x{THUMB_HEIGHT}), "
                f"got {self.width}x{self.height}."
            )
        if not self.question_primary.strip() or not self.question_secondary.strip():
            raise ValueError("Both primary and secondary emotional Arabic questions are required.")
        if not features.check("raqm"):
            raise RuntimeError(
                "Pillow RAQM (HarfBuzz/FriBidi) support is required for crisp Arabic RTL shaping."
            )


# ---------------------------------------------------------------------------
# Studio Backdrop & Multicolor Vector Accent Helpers
# ---------------------------------------------------------------------------
def _build_studio_backdrop(
    width: int,
    height: int,
    bg_hex: str,
    accent_hex: str,
    gold_hex: str,
) -> Image.Image:
    """Create a rich dark indigo #12002B institutional studio backdrop with radial lighting."""
    bg_rgb = np.array(hex_to_rgb(bg_hex), dtype=np.float32)
    accent_rgb = np.array(hex_to_rgb(accent_hex), dtype=np.float32)
    gold_rgb = np.array(hex_to_rgb(gold_hex), dtype=np.float32)

    # Compute smooth radial studio glow on a 1/4-res grid then upscale with BICUBIC for speed & smoothness
    gw, gh = width // 4, height // 4
    yy, xx = np.mgrid[0:gh, 0:gw].astype(np.float32)
    xn = xx / float(gw)
    yn = yy / float(gh)

    # Primary studio key light behind left visual hero (x~0.24, y~0.48)
    d_left = np.sqrt(((xn - 0.24) * 1.45) ** 2 + ((yn - 0.48) * 1.15) ** 2)
    glow_left = np.exp(-(d_left ** 2) / 0.22) * 0.42

    # Soft institutional indigo wash top-right (subtle so text contrast remains > 10:1)
    d_tr = np.sqrt(((xn - 0.82) * 1.3) ** 2 + ((yn - 0.18) * 1.2) ** 2)
    glow_tr = np.exp(-(d_tr ** 2) / 0.28) * 0.22

    # Subtle warm gold rim behind left medallion
    d_gold = np.sqrt(((xn - 0.24) * 1.8) ** 2 + ((yn - 0.50) * 1.4) ** 2)
    glow_gold = np.exp(-(d_gold ** 2) / 0.08) * 0.14

    # Edge vignette to keep outer margins grounded near #12002B
    d_center = np.sqrt((xn - 0.5) ** 2 + (yn - 0.5) ** 2)
    vignette = np.clip(1.0 - 0.28 * (d_center ** 2), 0.78, 1.0)

    canvas = np.zeros((gh, gw, 3), dtype=np.float32)
    for c in range(3):
        val = (
            bg_rgb[c]
            + (accent_rgb[c] - bg_rgb[c]) * (glow_left + glow_tr)
            + (gold_rgb[c] - bg_rgb[c]) * glow_gold
        ) * vignette
        canvas[:, :, c] = np.clip(val, 0, 255)

    img = Image.fromarray(canvas.astype(np.uint8), mode="RGB").resize(
        (width, height), resample=Image.Resampling.BICUBIC
    )

    # Add subtle architectural grid & geometric accent arcs on RGBA overlay
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    grid_color = (*hex_to_rgb(accent_hex), 28)
    step = 192
    for gx in range(step, width, step):
        od.line([(gx, 0), (gx, height)], fill=grid_color, width=2)
    for gy in range(step, height, step):
        od.line([(0, gy), (width, gy)], fill=grid_color, width=2)

    # Subtle vertical divider glow separating visual hero (left) and Arabic questions (right)
    div_x = int(width * 0.425)
    od.line([(div_x, 300), (div_x, height - 300)], fill=(*hex_to_rgb(gold_hex), 95), width=6)

    # Top and bottom subtle institutional framing bars inside outer margin
    od.rectangle([(SAFE_MARGIN_X, 130), (width - SAFE_MARGIN_X, 140)], fill=(*hex_to_rgb(gold_hex), 110))

    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    return img


def _rasterize_colored_svg(
    svg_path: Path,
    size_px: int,
    primary_hex: str,
    secondary_hex: str,
) -> Optional[Image.Image]:
    """Rasterize a bundled SVG icon at high resolution with multicolor duotone styling."""
    if not svg_path.is_file():
        return None
    import xml.etree.ElementTree as ET

    ET.register_namespace("", "http://www.w3.org/2000/svg")
    root = ET.fromstring(svg_path.read_text(encoding="utf-8"))

    # Normalize FontAwesome Pro inverted-Y <g transform="translate(0 -384) scale(1 -1)">
    # so the flipped geometry aligns inside viewBox="0 -448 384 512" without clipping.
    has_duotone = False
    for elem in root.iter():
        tag = elem.tag.rsplit("}", 1)[-1]
        if tag == "g":
            tr = elem.attrib.get("transform", "")
            if re.search(r"translate\(0\s+-\d+\)\s+scale\(1\s+-1\)", tr):
                elem.attrib["transform"] = "scale(1 -1)"
        elif tag == "path":
            cls = elem.attrib.get("class", "")
            if "secondary" in cls:
                elem.attrib["fill"] = primary_hex
                elem.attrib["fill-opacity"] = "0.96"
                has_duotone = True
            elif "primary" in cls:
                elem.attrib["fill"] = secondary_hex
                elem.attrib["fill-opacity"] = "0.95"
                has_duotone = True
            elif "opacity" in elem.attrib:
                elem.attrib["fill"] = secondary_hex
                has_duotone = True

    if not has_duotone:
        root.attrib["fill"] = primary_hex

    styled = ET.tostring(root, encoding="unicode")

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_svg = Path(tmpdir) / "icon.svg"
        tmp_png = Path(tmpdir) / "icon.png"
        tmp_svg.write_text(styled, encoding="utf-8")
        try:
            subprocess.run(
                [
                    "rsvg-convert",
                    "-w",
                    str(size_px),
                    "-h",
                    str(size_px),
                    "--keep-aspect-ratio",
                    str(tmp_svg),
                    "-o",
                    str(tmp_png),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return Image.open(tmp_png).convert("RGBA")
        except Exception:
            return None


def _draw_left_visual_hero(
    canvas: Image.Image,
    spec: ThumbnailSpec,
) -> None:
    """Render the left-side studio visual focal medallion with multicolor SVG icons."""
    overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    cx, cy = 960, 1080
    r_outer = 470
    r_inner = 385

    # Soft outer studio halo
    halo = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    hd = ImageDraw.Draw(halo)
    hd.ellipse(
        (cx - r_outer - 70, cy - r_outer - 70, cx + r_outer + 70, cy + r_outer + 70),
        fill=(*hex_to_rgb(INDIGO), 140),
    )
    halo = halo.filter(ImageFilter.GaussianBlur(radius=65))
    overlay = Image.alpha_composite(overlay, halo)
    draw = ImageDraw.Draw(overlay)

    # Outer precision ring + inner studio plate
    draw.ellipse(
        (cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer),
        fill=(28, 10, 62, 225),
        outline=(*hex_to_rgb(spec.primary_color), 210),
        width=10,
    )
    draw.ellipse(
        (cx - r_inner, cy - r_inner, cx + r_inner, cy + r_inner),
        fill=(38, 15, 82, 235),
        outline=(*hex_to_rgb(BLUE), 150),
        width=5,
    )

    # Primary multicolor icon (center-left)
    if spec.icon_path:
        p1 = Path(spec.icon_path)
        if not p1.is_absolute():
            p1 = REPO_ROOT / p1
        ic1 = _rasterize_colored_svg(p1, 430, spec.primary_color, BLUE)
        if ic1 is not None:
            ix = cx - ic1.width // 2 - 40
            iy = cy - ic1.height // 2 - 20
            overlay.alpha_composite(ic1, (ix, iy))

    # Secondary contrasting icon badge (bottom-right of medallion)
    if spec.secondary_icon_path:
        p2 = Path(spec.secondary_icon_path)
        if not p2.is_absolute():
            p2 = REPO_ROOT / p2
        ic2 = _rasterize_colored_svg(p2, 210, CORAL, GOLD)
        if ic2 is not None:
            bx, by = cx + 250, cy + 220
            br = 155
            draw.ellipse(
                (bx - br, by - br, bx + br, by + br),
                fill=(24, 8, 54, 245),
                outline=(*hex_to_rgb(CORAL), 235),
                width=8,
            )
            overlay.alpha_composite(ic2, (bx - ic2.width // 2, by - ic2.height // 2))

    # Accent telemetry dots around medallion (pure geometric polish)
    for angle_deg, dot_hex in ((215, GOLD), (235, BLUE), (255, GREEN)):
        rad = math.radians(angle_deg)
        dx = int(cx + (r_outer + 38) * math.cos(rad))
        dy = int(cy + (r_outer + 38) * math.sin(rad))
        draw.ellipse((dx - 16, dy - 16, dx + 16, dy + 16), fill=(*hex_to_rgb(dot_hex), 240))

    canvas.paste(Image.alpha_composite(canvas.convert("RGBA"), overlay).convert("RGB"))


def _fit_arabic_font(
    draw: ImageDraw.ImageDraw,
    text: str,
    font_path: Path,
    start_size: int,
    min_size: int,
    max_width: int,
) -> Tuple[ImageFont.FreeTypeFont, Tuple[int, int, int, int]]:
    """Find the largest Noto Kufi Arabic font size that fits cleanly within max_width."""
    size = start_size
    while size >= min_size:
        font = load_noto_kufi_font(font_path, size=size)
        bbox = draw.textbbox((0, 0), text, font=font, direction="rtl", language="ar")
        if (bbox[2] - bbox[0]) <= max_width:
            return font, bbox
        size -= 6
    font = load_noto_kufi_font(font_path, size=min_size)
    bbox = draw.textbbox((0, 0), text, font=font, direction="rtl", language="ar")
    return font, bbox


def _draw_rtl_text_with_shadow(
    canvas: Image.Image,
    text: str,
    right_x: int,
    top_y: int,
    font: ImageFont.FreeTypeFont,
    fill_hex: str,
) -> Tuple[int, int, int, int]:
    """Draw crisp RTL Arabic text right-aligned at (right_x, top_y) with subtle studio drop shadow."""
    probe = ImageDraw.Draw(canvas)
    rel = probe.textbbox((0, 0), text, font=font, direction="rtl", language="ar")
    tw = rel[2] - rel[0]
    th = rel[3] - rel[1]
    x = right_x - tw - rel[0]
    y = top_y - rel[1]
    abs_bbox = (int(x + rel[0]), int(y + rel[1]), int(x + rel[2]), int(y + rel[3]))

    # Soft shadow layer for crisp visual separation
    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.text((x + 10, y + 14), text, font=font, fill=(8, 0, 22, 200), direction="rtl", language="ar")
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=14))

    fg_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    fd = ImageDraw.Draw(fg_layer)
    fd.text(
        (x, y),
        text,
        font=font,
        fill=(*hex_to_rgb(fill_hex), 255),
        direction="rtl",
        language="ar",
    )

    merged = Image.alpha_composite(canvas.convert("RGBA"), shadow)
    merged = Image.alpha_composite(merged, fg_layer)
    canvas.paste(merged.convert("RGB"))
    return abs_bbox


# ---------------------------------------------------------------------------
# Main Generator API
# ---------------------------------------------------------------------------
def generate_thumbnail(spec: ThumbnailSpec) -> dict:
    """Generate a deterministic 4K 16:9 institutional thumbnail and verify WCAG & safe zones."""
    spec.validate()
    font_path = resolve_noto_kufi_bold()

    q1 = normalize_arabic_thumbnail_text(spec.question_primary)
    q2 = normalize_arabic_thumbnail_text(spec.question_secondary)
    badge_text = normalize_arabic_thumbnail_text(spec.highlight_badge) if spec.highlight_badge else None

    canvas = _build_studio_backdrop(
        spec.width,
        spec.height,
        spec.bg_color,
        spec.accent_color,
        spec.primary_color,
    )
    _draw_left_visual_hero(canvas, spec)

    # Snapshot rendered background BEFORE drawing text so WCAG contrast measurement is exact
    bg_snapshot = canvas.copy()
    probe_draw = ImageDraw.Draw(canvas)

    right_edge_x = SAFE_BOX[2]  # 3456 (10% right margin)
    text_max_width = 1710       # Fits cleanly right of divider (x=1632..3456)

    font_q1, bbox_q1 = _fit_arabic_font(probe_draw, q1, font_path, start_size=212, min_size=120, max_width=text_max_width)
    font_q2, bbox_q2 = _fit_arabic_font(probe_draw, q2, font_path, start_size=192, min_size=110, max_width=text_max_width)

    h1 = bbox_q1[3] - bbox_q1[1]
    h2 = bbox_q2[3] - bbox_q2[1]
    badge_h = 128 if badge_text else 0
    gap_badge = 72 if badge_text else 0
    gap_questions = 110

    total_block_h = badge_h + gap_badge + h1 + gap_questions + h2
    # Center vertically inside upper-middle safe area, strictly above timestamp zone
    block_top = max(SAFE_BOX[1] + 60, int((spec.height - total_block_h) / 2) - 40)

    rendered_boxes: dict[str, Tuple[int, int, int, int]] = {}
    contrast_report: dict[str, float] = {}

    cur_y = block_top
    if badge_text:
        badge_font = load_noto_kufi_font(font_path, size=68)
        b_rel = probe_draw.textbbox((0, 0), badge_text, font=badge_font, direction="rtl", language="ar")
        bw = (b_rel[2] - b_rel[0]) + 110
        bh = max(112, (b_rel[3] - b_rel[1]) + 52)
        bx1 = right_edge_x
        bx0 = bx1 - bw
        by0 = cur_y
        by1 = by0 + bh

        overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        od = ImageDraw.Draw(overlay)
        od.rounded_rectangle(
            (bx0, by0, bx1, by1),
            radius=bh // 2,
            fill=(*hex_to_rgb(SURFACE_BADGE), 245),
            outline=(*hex_to_rgb(spec.primary_color), 240),
            width=6,
        )
        canvas.paste(Image.alpha_composite(canvas.convert("RGBA"), overlay).convert("RGB"))
        badge_bg_snap = canvas.copy()

        tx_right = bx1 - 55
        ty_top = by0 + (bh - (b_rel[3] - b_rel[1])) // 2
        b_abs = _draw_rtl_text_with_shadow(canvas, badge_text, tx_right, ty_top, badge_font, WHITE)
        rendered_boxes["badge"] = (bx0, by0, bx1, by1)
        contrast_report["badge"] = round(measure_region_contrast(badge_bg_snap, b_abs, WHITE), 2)
        cur_y = by1 + gap_badge

    # Primary emotional question (Gold hero)
    q1_box = _draw_rtl_text_with_shadow(canvas, q1, right_edge_x, cur_y, font_q1, spec.primary_color)
    rendered_boxes["question_primary"] = q1_box
    contrast_report["question_primary"] = round(
        measure_region_contrast(bg_snapshot, q1_box, spec.primary_color), 2
    )

    # Subtle gold accent bar between the two questions
    rule_y = q1_box[3] + gap_questions // 2
    rule_overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    rd = ImageDraw.Draw(rule_overlay)
    rd.rounded_rectangle(
        (right_edge_x - 520, rule_y - 6, right_edge_x, rule_y + 6),
        radius=6,
        fill=(*hex_to_rgb(spec.primary_color), 235),
    )
    canvas.paste(Image.alpha_composite(canvas.convert("RGBA"), rule_overlay).convert("RGB"))

    # Secondary emotional tension question (Crisp warm white)
    q2_top = q1_box[3] + gap_questions
    q2_box = _draw_rtl_text_with_shadow(canvas, q2, right_edge_x, q2_top, font_q2, spec.secondary_color)
    rendered_boxes["question_secondary"] = q2_box
    contrast_report["question_secondary"] = round(
        measure_region_contrast(bg_snapshot, q2_box, spec.secondary_color), 2
    )

    # Programmatic WCAG 2.2 AA verification (>= 4.5:1)
    for key, ratio in contrast_report.items():
        if ratio < 4.5:
            raise ValueError(
                f"WCAG 2.2 AA contrast failure on thumbnail region {key!r}: {ratio:.2f}:1 < 4.5:1."
            )

    # Safe margin (10%) & bottom-right YouTube timestamp exclusion zone verification
    for key, bx in rendered_boxes.items():
        if bx[0] < SAFE_BOX[0] or bx[1] < SAFE_BOX[1] or bx[2] > SAFE_BOX[2] or bx[3] > SAFE_BOX[3]:
            raise ValueError(f"Thumbnail element {key!r} box {bx} exceeds 10% safe zone {SAFE_BOX}.")
        if _boxes_intersect(bx, TIMESTAMP_EXCLUSION_BOX):
            raise ValueError(
                f"Thumbnail element {key!r} box {bx} invades bottom-right timestamp zone {TIMESTAMP_EXCLUSION_BOX}."
            )

    out_path = Path(spec.output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, format="PNG", optimize=True)

    metadata = {
        "output_path": str(out_path),
        "width": spec.width,
        "height": spec.height,
        "aspect_ratio": "16:9",
        "bg_color": spec.bg_color,
        "has_channel_logo": False,
        "font_family": REQUIRED_FONT_FAMILY,
        "font_file": font_path.name,
        "question_primary": q1,
        "question_secondary": q2,
        "highlight_badge": badge_text,
        "wcag_contrast": contrast_report,
        "safe_box": list(SAFE_BOX),
        "timestamp_exclusion_box": list(TIMESTAMP_EXCLUSION_BOX),
        "rendered_boxes": {k: list(v) for k, v in rendered_boxes.items()},
    }

    if spec.manifest_path is not None:
        mpath = Path(spec.manifest_path)
        mpath.parent.mkdir(parents=True, exist_ok=True)
        mpath.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return metadata


def _build_cli() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate a 4K 16:9 (3840x2160) institutional Arabic thumbnail (no channel logo)."
    )
    parser.add_argument("--primary", default="تخلصك من الورق؟", help="Primary emotional Arabic question.")
    parser.add_argument("--secondary", default="لو ضرائب عالتوصيل؟", help="Secondary tension Arabic question.")
    parser.add_argument("--badge", default="بالأرقام الرسمية", help="Optional short Arabic badge text (empty to omit).")
    parser.add_argument("--icon", default="icons/fa_pro/duotone/mobile-screen-button.svg", help="Primary SVG icon under icons/.")
    parser.add_argument("--secondary-icon", default="icons/fa_pro/duotone/file-lines.svg", help="Secondary SVG icon under icons/.")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT_PNG), help="Output PNG path.")
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST_JSON), help="Optional JSON manifest path.")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _build_cli().parse_args(argv)
    spec = ThumbnailSpec(
        question_primary=args.primary,
        question_secondary=args.secondary,
        highlight_badge=args.badge or None,
        icon_path=args.icon or None,
        secondary_icon_path=args.secondary_icon or None,
        output_path=Path(args.output),
        manifest_path=Path(args.manifest) if args.manifest else None,
        include_logo=False,
    )
    meta = generate_thumbnail(spec)
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
