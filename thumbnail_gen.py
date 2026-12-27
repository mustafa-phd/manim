#!/usr/bin/env python3
"""Institutional Multi-Variant A/B 4K 16:9 (3840x2160) Arabic Thumbnail Generator (Alfarqadi Aliraqi).

Strict `shuhra` thumbnail rules enforced programmatically:
- Exact 4K 16:9 resolution: 3840x2160.
- Dark indigo `#12002B` base with institutional radial studio lighting (never flat, never pure black).
- Multi-variant A/B/C high-CTR generation (`variant_a`, `variant_b`, `variant_c`) with distinct
  left-side visual heroes (`medallion`, `stat_gauge`, `comparison_bars`) and manifest metadata.
- Strictly NO channel logo: forbids `brand/logo_nobg.svg`, `logo_nobg.png`, `logo_final.svg`,
  or any logo compositing.
- Two large emotional questions in crisp, bold, properly shaped RTL `Noto Kufi Arabic`
  (via Pillow RAQM / HarfBuzz + FriBidi — zero fallback to DejaVu/Arial/default bitmap fonts).
- Programmatic WCAG 2.2 AA/AAA contrast verified at pixel level using canonical `theme.py` helpers.
- 10% safe margins (80% content zone) and bottom-right YouTube timestamp badge zone kept clear.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import tempfile
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, features

from arabic_text import AR_FONT, load_kufi_pil_font, resolve_kufi_font_path
from theme import _lin as _canonical_srgb_to_linear, contrast_ratio, luminance, wcag_ok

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

_DIACRITICS_RE = re.compile(
    r"[\u064B-\u0652\u0670\u06D6-\u06DC\u06DF-\u06E4\u06E7\u06E8\u06EA-\u06ED]"
)
_FORBIDDEN_LOGO_PATTERNS = ("logo", "brand/", "brand\\")
VALID_HERO_STYLES = ("medallion", "stat_gauge", "comparison_bars")


# ---------------------------------------------------------------------------
# WCAG 2.2 Contrast Helpers (reusing canonical theme.py math)
# ---------------------------------------------------------------------------
def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    if len(h) != 6:
        raise ValueError(f"Invalid hex color: {hex_color!r}")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def rgb_luminance(rgb: Sequence[float]) -> float:
    """Compute WCAG 2.2 relative luminance using canonical `theme._lin`."""
    return (
        0.2126 * _canonical_srgb_to_linear(float(rgb[0]))
        + 0.7152 * _canonical_srgb_to_linear(float(rgb[1]))
        + 0.0722 * _canonical_srgb_to_linear(float(rgb[2]))
    )


def contrast_ratio_rgb(fg_rgb: Sequence[float], bg_rgb: Sequence[float]) -> float:
    l1, l2 = sorted((rgb_luminance(fg_rgb), rgb_luminance(bg_rgb)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def measure_region_contrast(
    background_img: Image.Image,
    bbox: tuple[int, int, int, int],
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
    mean_rgb = crop.mean(axis=(0, 1))
    p90_rgb = np.percentile(crop.reshape(-1, 3), 90, axis=0)
    fg_rgb = hex_to_rgb(fg_hex)
    return min(contrast_ratio_rgb(fg_rgb, mean_rgb), contrast_ratio_rgb(fg_rgb, p90_rgb))


# ---------------------------------------------------------------------------
# Font & Arabic Text Preparation (Pillow RAQM / HarfBuzz + FriBidi)
# ---------------------------------------------------------------------------
REQUIRED_FONT_FAMILY = AR_FONT
DEFAULT_SUBPROCESS_TIMEOUT = 30


def _is_valid_noto_kufi_path(path: Path) -> bool:
    return path.is_file() and "notokufiarabic" in path.name.lower()


def resolve_noto_kufi_bold(
    search_paths: Sequence[Path] | None = None,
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
            timeout=DEFAULT_SUBPROCESS_TIMEOUT,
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


def _boxes_intersect(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> bool:
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


# ---------------------------------------------------------------------------
# Spec & Multi-Variant A/B/C Presets
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ThumbnailSpec:
    """Parameterized specification for a 4K 16:9 institutional thumbnail."""

    variant_id: str = "variant_a"
    hero_style: str = "medallion"
    question_primary: str = "تخلصك من الورق؟"
    question_secondary: str = "لو ضرائب عالتوصيل؟"
    output_path: Path = DEFAULT_OUTPUT_PNG
    manifest_path: Path | None = DEFAULT_MANIFEST_JSON
    width: int = THUMB_WIDTH
    height: int = THUMB_HEIGHT
    bg_color: str = DARK_INDIGO
    accent_color: str = INDIGO
    primary_color: str = GOLD
    secondary_color: str = CREAM
    highlight_badge: str | None = "بالأرقام الرسمية"
    hero_metric_text: str | None = None
    icon_path: str | None = "icons/fa_pro/duotone/mobile-screen-button.svg"
    secondary_icon_path: str | None = "icons/fa_pro/duotone/file-lines.svg"
    include_logo: bool = False  # Strictly forbidden — enforced below

    def validate(self) -> None:
        if self.include_logo:
            raise ValueError(
                "Channel logo is strictly forbidden on thumbnails (shuhra rule: no logo on thumbnail)."
            )
        if self.hero_style not in VALID_HERO_STYLES:
            raise ValueError(
                f"Invalid hero_style {self.hero_style!r}; expected one of {VALID_HERO_STYLES}."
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


def build_default_ab_specs(output_dir: Path = DEFAULT_OUTPUT_DIR) -> tuple[ThumbnailSpec, ...]:
    """Return 3 distinct high-CTR institutional 4K A/B/C thumbnail specs."""
    out_dir = Path(output_dir)
    return (
        ThumbnailSpec(
            variant_id="variant_a",
            hero_style="medallion",
            question_primary="تخلصك من الورق؟",
            question_secondary="لو ضرائب عالتوصيل؟",
            highlight_badge="بالأرقام الرسمية",
            primary_color=GOLD,
            secondary_color=CREAM,
            accent_color=INDIGO,
            icon_path="icons/fa_pro/duotone/mobile-screen-button.svg",
            secondary_icon_path="icons/fa_pro/duotone/file-lines.svg",
            output_path=out_dir / "iraq_trillion_4k_variant_a.png",
            manifest_path=None,
            include_logo=False,
        ),
        ThumbnailSpec(
            variant_id="variant_b",
            hero_style="stat_gauge",
            question_primary="٩٤٪ كاش خارج المصارف؟",
            question_secondary="منو يدفع ضريبة التطبيقات؟",
            highlight_badge="بيانات البنك المركزي",
            hero_metric_text="٩٤٪",
            primary_color=GOLD,
            secondary_color=WHITE,
            accent_color="#5B128C",
            icon_path="icons/fa_pro/duotone/coins.svg",
            secondary_icon_path="icons/fa_pro/duotone/wallet.svg",
            output_path=out_dir / "iraq_trillion_4k_variant_b.png",
            manifest_path=None,
            include_logo=False,
        ),
        ThumbnailSpec(
            variant_id="variant_c",
            hero_style="comparison_bars",
            question_primary="٥ مليارات مقابل ٨٢ مليون؟",
            question_secondary="وين تروح فلوسك بالضبط؟",
            highlight_badge="تحقيق بالأرقام الرسمية",
            hero_metric_text="٥ مليارات",
            primary_color=GOLD,
            secondary_color=CREAM,
            accent_color="#3B0B78",
            icon_path="icons/fa_pro/duotone/scale-balanced.svg",
            secondary_icon_path="icons/fa_pro/duotone/chart-column.svg",
            output_path=out_dir / "iraq_trillion_4k_variant_c.png",
            manifest_path=None,
            include_logo=False,
        ),
    )


DEFAULT_AB_VARIANTS: tuple[ThumbnailSpec, ...] = build_default_ab_specs()


# ---------------------------------------------------------------------------
# Studio Backdrop & Multicolor Vector Accent Helpers
# ---------------------------------------------------------------------------
def _build_studio_backdrop(
    width: int,
    height: int,
    bg_hex: str,
    accent_hex: str,
    gold_hex: str,
    hero_style: str = "medallion",
) -> Image.Image:
    """Create a rich dark indigo #12002B institutional studio backdrop with radial lighting."""
    bg_rgb = np.array(hex_to_rgb(bg_hex), dtype=np.float32)
    accent_rgb = np.array(hex_to_rgb(accent_hex), dtype=np.float32)
    gold_rgb = np.array(hex_to_rgb(gold_hex), dtype=np.float32)

    gw, gh = width // 4, height // 4
    yy, xx = np.mgrid[0:gh, 0:gw].astype(np.float32)
    xn = xx / float(gw)
    yn = yy / float(gh)

    # Subtle lighting position variation per A/B variant while keeping #12002B base
    key_y = 0.48 if hero_style == "medallion" else (0.52 if hero_style == "stat_gauge" else 0.44)
    d_left = np.sqrt(((xn - 0.24) * 1.45) ** 2 + ((yn - key_y) * 1.15) ** 2)
    glow_left = np.exp(-(d_left ** 2) / 0.22) * 0.42

    d_tr = np.sqrt(((xn - 0.82) * 1.3) ** 2 + ((yn - 0.18) * 1.2) ** 2)
    glow_tr = np.exp(-(d_tr ** 2) / 0.28) * 0.22

    d_gold = np.sqrt(((xn - 0.24) * 1.8) ** 2 + ((yn - key_y) * 1.4) ** 2)
    glow_gold = np.exp(-(d_gold ** 2) / 0.08) * 0.14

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

    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    grid_color = (*hex_to_rgb(accent_hex), 28)
    step = 192
    for gx in range(step, width, step):
        od.line([(gx, 0), (gx, height)], fill=grid_color, width=2)
    for gy in range(step, height, step):
        od.line([(0, gy), (width, gy)], fill=grid_color, width=2)

    div_x = int(width * 0.425)
    od.line([(div_x, 300), (div_x, height - 300)], fill=(*hex_to_rgb(gold_hex), 95), width=6)
    od.rectangle(
        [(SAFE_MARGIN_X, 130), (width - SAFE_MARGIN_X, 140)],
        fill=(*hex_to_rgb(gold_hex), 110),
    )

    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    return img


def _rasterize_colored_svg(
    svg_path: Path,
    size_px: int,
    primary_hex: str,
    secondary_hex: str,
) -> Image.Image | None:
    """Rasterize a bundled SVG icon at high resolution with multicolor duotone styling."""
    if not svg_path.is_file():
        return None
    import xml.etree.ElementTree as ET

    ET.register_namespace("", "http://www.w3.org/2000/svg")
    root = ET.fromstring(svg_path.read_text(encoding="utf-8"))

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
                timeout=DEFAULT_SUBPROCESS_TIMEOUT,
            )
            return Image.open(tmp_png).convert("RGBA")
        except Exception:
            return None


def _draw_left_visual_hero(
    canvas: Image.Image,
    spec: ThumbnailSpec,
    font_path: Path,
) -> None:
    """Render distinct left-side studio visual focal graphic based on spec.hero_style."""
    if spec.hero_style == "stat_gauge":
        _draw_stat_gauge_hero(canvas, spec, font_path)
    elif spec.hero_style == "comparison_bars":
        _draw_comparison_bars_hero(canvas, spec, font_path)
    else:
        _draw_medallion_hero(canvas, spec)


def _draw_medallion_hero(canvas: Image.Image, spec: ThumbnailSpec) -> None:
    """Variant A hero: Institutional studio medallion with multicolor SVG icons."""
    overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    cx, cy = 960, 1080
    r_outer, r_inner = 470, 385

    halo = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    hd = ImageDraw.Draw(halo)
    hd.ellipse(
        (cx - r_outer - 70, cy - r_outer - 70, cx + r_outer + 70, cy + r_outer + 70),
        fill=(*hex_to_rgb(INDIGO), 140),
    )
    halo = halo.filter(ImageFilter.GaussianBlur(radius=65))
    overlay = Image.alpha_composite(overlay, halo)
    draw = ImageDraw.Draw(overlay)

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

    if spec.icon_path:
        p1 = Path(spec.icon_path)
        if not p1.is_absolute():
            p1 = REPO_ROOT / p1
        ic1 = _rasterize_colored_svg(p1, 430, spec.primary_color, BLUE)
        if ic1 is not None:
            overlay.alpha_composite(ic1, (cx - ic1.width // 2 - 40, cy - ic1.height // 2 - 20))

    if spec.secondary_icon_path:
        p2 = Path(spec.secondary_icon_path)
        if not p2.is_absolute():
            p2 = REPO_ROOT / p2
        ic2 = _rasterize_colored_svg(p2, 210, CORAL, GOLD)
        if ic2 is not None:
            bx, by, br = cx + 250, cy + 220, 155
            draw.ellipse(
                (bx - br, by - br, bx + br, by + br),
                fill=(24, 8, 54, 245),
                outline=(*hex_to_rgb(CORAL), 235),
                width=8,
            )
            overlay.alpha_composite(ic2, (bx - ic2.width // 2, by - ic2.height // 2))

    for angle_deg, dot_hex in ((215, GOLD), (235, BLUE), (255, GREEN)):
        rad = math.radians(angle_deg)
        dx = int(cx + (r_outer + 38) * math.cos(rad))
        dy = int(cy + (r_outer + 38) * math.sin(rad))
        draw.ellipse((dx - 16, dy - 16, dx + 16, dy + 16), fill=(*hex_to_rgb(dot_hex), 240))

    canvas.paste(Image.alpha_composite(canvas.convert("RGBA"), overlay).convert("RGB"))


def _draw_stat_gauge_hero(canvas: Image.Image, spec: ThumbnailSpec, font_path: Path) -> None:
    """Variant B hero: High-CTR 94% radial data gauge with bold Noto Kufi Arabic numeral."""
    overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    cx, cy = 960, 1080
    r_outer = 485

    halo = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    hd = ImageDraw.Draw(halo)
    hd.ellipse(
        (cx - r_outer - 80, cy - r_outer - 80, cx + r_outer + 80, cy + r_outer + 80),
        fill=(*hex_to_rgb(CORAL), 95),
    )
    halo = halo.filter(ImageFilter.GaussianBlur(radius=75))
    overlay = Image.alpha_composite(overlay, halo)
    draw = ImageDraw.Draw(overlay)

    # Dark studio disc backing
    draw.ellipse(
        (cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer),
        fill=(24, 7, 54, 242),
        outline=(*hex_to_rgb(INDIGO), 200),
        width=8,
    )

    # Full 360 track ring + 94% active gold-to-coral arc
    ring_box = (cx - 410, cy - 410, cx + 410, cy + 410)
    draw.arc(ring_box, start=0, end=360, fill=(58, 28, 108, 220), width=66)
    draw.arc(ring_box, start=-90, end=248, fill=(*hex_to_rgb(GOLD), 255), width=66)
    draw.arc(ring_box, start=248, end=270, fill=(*hex_to_rgb(CORAL), 240), width=40)

    # Top coins duotone icon inside gauge
    if spec.icon_path:
        p1 = Path(spec.icon_path)
        if not p1.is_absolute():
            p1 = REPO_ROOT / p1
        ic1 = _rasterize_colored_svg(p1, 210, GOLD, BLUE)
        if ic1 is not None:
            overlay.alpha_composite(ic1, (cx - ic1.width // 2, cy - 265))

    # Big bold ٩٤٪ numeral in strict Noto Kufi Arabic (native Arabic-Indic glyphs, zero tofu)
    metric_label = spec.hero_metric_text or "٩٤٪"
    num_font = load_noto_kufi_font(font_path, size=210)
    nb = draw.textbbox((0, 0), metric_label, font=num_font, direction="rtl", language="ar")
    nw, nh = nb[2] - nb[0], nb[3] - nb[1]
    draw.text(
        (cx - nw // 2 - nb[0], cy + 75 - nh // 2 - nb[1]),
        metric_label,
        font=num_font,
        fill=(*hex_to_rgb(WHITE), 255),
        direction="rtl",
        language="ar",
    )

    # Secondary badge icon bottom-left of gauge
    if spec.secondary_icon_path:
        p2 = Path(spec.secondary_icon_path)
        if not p2.is_absolute():
            p2 = REPO_ROOT / p2
        ic2 = _rasterize_colored_svg(p2, 165, BLUE, GOLD)
        if ic2 is not None:
            bx, by, br = cx - 320, cy + 320, 125
            draw.ellipse(
                (bx - br, by - br, bx + br, by + br),
                fill=(22, 8, 52, 245),
                outline=(*hex_to_rgb(BLUE), 230),
                width=7,
            )
            overlay.alpha_composite(ic2, (bx - ic2.width // 2, by - ic2.height // 2))

    canvas.paste(Image.alpha_composite(canvas.convert("RGBA"), overlay).convert("RGB"))


def _draw_comparison_bars_hero(canvas: Image.Image, spec: ThumbnailSpec, font_path: Path) -> None:
    """Variant C hero: Architectural dual scale-contrast pillars (5.5B vs 82.5M)."""
    overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Architectural card frame on the left half
    card_box = (430, 420, 1490, 1740)
    draw.rounded_rectangle(
        card_box,
        radius=56,
        fill=(28, 10, 62, 232),
        outline=(*hex_to_rgb(GOLD), 215),
        width=8,
    )

    # Top duotone emblem
    if spec.icon_path:
        p1 = Path(spec.icon_path)
        if not p1.is_absolute():
            p1 = REPO_ROOT / p1
        ic1 = _rasterize_colored_svg(p1, 210, GOLD, GREEN)
        if ic1 is not None:
            overlay.alpha_composite(ic1, (960 - ic1.width // 2, 480))

    # Baseline plinth
    base_y = 1520
    draw.rounded_rectangle(
        (530, base_y, 1390, base_y + 34),
        radius=16,
        fill=(*hex_to_rgb(INDIGO), 240),
        outline=(*hex_to_rgb(GOLD), 180),
        width=4,
    )

    # Right tall gold pillar (5.5B) + 3D extruded bevel side
    draw.rounded_rectangle(
        (1030, 820, 1290, base_y),
        radius=26,
        fill=(*hex_to_rgb(GOLD), 248),
    )
    draw.polygon(
        [(1290, 845), (1335, 815), (1335, base_y - 10), (1290, base_y)],
        fill=(186, 132, 24, 240),
    )

    # Left short coral pillar (82.5M) + 3D extruded bevel side
    draw.rounded_rectangle(
        (610, 1340, 870, base_y),
        radius=24,
        fill=(*hex_to_rgb(CORAL), 248),
    )
    draw.polygon(
        [(870, 1356), (912, 1332), (912, base_y - 10), (870, base_y)],
        fill=(180, 64, 88, 240),
    )

    # Crisp Arabic numeric labels above pillars in strict Noto Kufi Arabic (zero tofu)
    lbl_font = load_noto_kufi_font(font_path, size=74)
    for txt, cx_p, top_y, col in (("٥ مليارات", 1160, 710, GOLD), ("٨٢ مليون", 740, 1230, CORAL)):
        tb = draw.textbbox((0, 0), txt, font=lbl_font, direction="rtl", language="ar")
        tw = tb[2] - tb[0]
        draw.text(
            (cx_p - tw // 2 - tb[0], top_y),
            txt,
            font=lbl_font,
            fill=(*hex_to_rgb(col), 255),
            direction="rtl",
            language="ar",
        )

    canvas.paste(Image.alpha_composite(canvas.convert("RGBA"), overlay).convert("RGB"))


def _fit_arabic_font(
    draw: ImageDraw.ImageDraw,
    text: str,
    font_path: Path,
    start_size: int,
    min_size: int,
    max_width: int,
) -> tuple[ImageFont.FreeTypeFont, tuple[int, int, int, int]]:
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
) -> tuple[int, int, int, int]:
    """Draw crisp RTL Arabic text right-aligned at (right_x, top_y) with subtle studio drop shadow."""
    probe = ImageDraw.Draw(canvas)
    rel = probe.textbbox((0, 0), text, font=font, direction="rtl", language="ar")
    tw = rel[2] - rel[0]
    x = right_x - tw - rel[0]
    y = top_y - rel[1]
    abs_bbox = (int(x + rel[0]), int(y + rel[1]), int(x + rel[2]), int(y + rel[3]))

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
# Main Generator API (Single + Multi-Variant A/B/C)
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
        hero_style=spec.hero_style,
    )
    _draw_left_visual_hero(canvas, spec, font_path)

    # Snapshot rendered background BEFORE drawing text so WCAG contrast measurement is exact
    bg_snapshot = canvas.copy()
    probe_draw = ImageDraw.Draw(canvas)

    right_edge_x = SAFE_BOX[2]  # 3456 (10% right margin)
    text_max_width = 1710       # Fits cleanly right of divider (x=1632..3456)

    font_q1, bbox_q1 = _fit_arabic_font(
        probe_draw, q1, font_path, start_size=212, min_size=110, max_width=text_max_width
    )
    font_q2, bbox_q2 = _fit_arabic_font(
        probe_draw, q2, font_path, start_size=192, min_size=104, max_width=text_max_width
    )

    h1 = bbox_q1[3] - bbox_q1[1]
    h2 = bbox_q2[3] - bbox_q2[1]
    badge_h = 128 if badge_text else 0
    gap_badge = 72 if badge_text else 0
    gap_questions = 110

    total_block_h = badge_h + gap_badge + h1 + gap_questions + h2
    block_top = max(SAFE_BOX[1] + 60, int((spec.height - total_block_h) / 2) - 40)

    rendered_boxes: dict[str, tuple[int, int, int, int]] = {}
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

    q1_box = _draw_rtl_text_with_shadow(canvas, q1, right_edge_x, cur_y, font_q1, spec.primary_color)
    rendered_boxes["question_primary"] = q1_box
    contrast_report["question_primary"] = round(
        measure_region_contrast(bg_snapshot, q1_box, spec.primary_color), 2
    )

    rule_y = q1_box[3] + gap_questions // 2
    rule_overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    rd = ImageDraw.Draw(rule_overlay)
    rd.rounded_rectangle(
        (right_edge_x - 520, rule_y - 6, right_edge_x, rule_y + 6),
        radius=6,
        fill=(*hex_to_rgb(spec.primary_color), 235),
    )
    canvas.paste(Image.alpha_composite(canvas.convert("RGBA"), rule_overlay).convert("RGB"))

    q2_top = q1_box[3] + gap_questions
    q2_box = _draw_rtl_text_with_shadow(canvas, q2, right_edge_x, q2_top, font_q2, spec.secondary_color)
    rendered_boxes["question_secondary"] = q2_box
    contrast_report["question_secondary"] = round(
        measure_region_contrast(bg_snapshot, q2_box, spec.secondary_color), 2
    )

    for key, ratio in contrast_report.items():
        if ratio < 4.5:
            raise ValueError(
                f"WCAG 2.2 AA contrast failure on thumbnail region {key!r}: {ratio:.2f}:1 < 4.5:1."
            )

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
        "variant_id": spec.variant_id,
        "hero_style": spec.hero_style,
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


def generate_ab_variants(
    specs: Sequence[ThumbnailSpec] | None = None,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    primary_output_path: Path | None = DEFAULT_OUTPUT_PNG,
    manifest_path: Path | None = DEFAULT_MANIFEST_JSON,
) -> dict:
    """Generate multi-variant A/B/C 4K thumbnails and write a unified A/B manifest."""
    variant_specs = tuple(specs) if specs is not None else build_default_ab_specs(output_dir=output_dir)
    if len(variant_specs) < 2:
        raise ValueError("A/B thumbnail generation requires at least 2 distinct variants.")

    variants_meta: dict[str, dict] = {}
    for spec in variant_specs:
        meta = generate_thumbnail(spec)
        variants_meta[spec.variant_id] = meta

    first_id = variant_specs[0].variant_id
    primary_meta = dict(variants_meta[first_id])
    if primary_output_path is not None:
        p_out = Path(primary_output_path)
        p_out.parent.mkdir(parents=True, exist_ok=True)
        src = Path(primary_meta["output_path"])
        if src.resolve() != p_out.resolve():
            shutil.copy2(src, p_out)
        primary_meta["output_path"] = str(p_out)

    manifest = {
        **primary_meta,
        "ab_test_ready": True,
        "primary_variant": first_id,
        "variant_count": len(variants_meta),
        "variants": variants_meta,
    }

    if manifest_path is not None:
        mpath = Path(manifest_path)
        mpath.parent.mkdir(parents=True, exist_ok=True)
        mpath.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return manifest


def _build_cli() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate multi-variant A/B 4K 16:9 (3840x2160) institutional Arabic thumbnails."
    )
    parser.add_argument(
        "--ab-variants",
        action="store_true",
        help="Generate all default A/B/C 4K variants and update deliver/thumbnails/manifest.json.",
    )
    parser.add_argument("--variant-id", default="variant_a", help="Variant identifier.")
    parser.add_argument(
        "--hero-style",
        default="medallion",
        choices=VALID_HERO_STYLES,
        help="Left visual hero composition style.",
    )
    parser.add_argument("--primary", default="تخلصك من الورق؟", help="Primary emotional Arabic question.")
    parser.add_argument("--secondary", default="لو ضرائب عالتوصيل؟", help="Secondary tension Arabic question.")
    parser.add_argument("--badge", default="بالأرقام الرسمية", help="Optional short Arabic badge text (empty to omit).")
    parser.add_argument("--icon", default="icons/fa_pro/duotone/mobile-screen-button.svg", help="Primary SVG icon under icons/.")
    parser.add_argument("--secondary-icon", default="icons/fa_pro/duotone/file-lines.svg", help="Secondary SVG icon under icons/.")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT_PNG), help="Output PNG path (single mode).")
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR), help="Output directory (A/B mode).")
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST_JSON), help="Optional JSON manifest path.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_cli().parse_args(argv)
    if args.ab_variants:
        meta = generate_ab_variants(
            output_dir=Path(args.output_dir),
            primary_output_path=Path(args.output),
            manifest_path=Path(args.manifest) if args.manifest else None,
        )
    else:
        spec = ThumbnailSpec(
            variant_id=args.variant_id,
            hero_style=args.hero_style,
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
