#!/usr/bin/env python3
"""Institutional Multi-Variant A/B 4K 16:9 (3840x2160) Arabic Thumbnail Generator (Alfarqadi Aliraqi).

Strict `shuhra` thumbnail rules enforced programmatically:
- Exact 4K 16:9 resolution: 3840x2160.
- Dark indigo `#12002B` base with institutional radial studio lighting (never flat, never pure black).
- Multi-variant A/B/C high-CTR generation (`variant_a`, `variant_b`, `variant_c`) with distinct
  left-side visual heroes (`medallion`, `stat_gauge`, `comparison_bars`) and manifest metadata.
- Strictly NO channel logo: forbids `assets/brand/logo_nobg.svg`, `logo_nobg.png`, `logo_final.svg`,
  or any logo compositing.
- Two large emotional questions in crisp, bold, properly shaped RTL `Noto Kufi Arabic`
  (via Pillow RAQM / HarfBuzz + FriBidi — zero fallback to DejaVu/Arial/default bitmap fonts).
- Programmatic WCAG 2.2 AA/AAA contrast verified at pixel level using canonical `theme.py` helpers.
- 10% safe margins (80% content zone) and bottom-right YouTube timestamp badge zone kept clear.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

_MISSING_RENDER_DEPS: list[str] = []

try:
    import numpy as np
except ImportError:  # pragma: no cover - exercised by stdlib-only --help CLI test
    np = None  # type: ignore[assignment]
    _MISSING_RENDER_DEPS.append("numpy")

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont, features
except ImportError:  # pragma: no cover - exercised by stdlib-only --help CLI test
    Image = ImageDraw = ImageFilter = ImageFont = features = None  # type: ignore[assignment]
    _MISSING_RENDER_DEPS.append("Pillow")

try:
    from pipeline.arabic_text import AR_FONT, load_kufi_pil_font, resolve_kufi_font_path
except ImportError:  # pragma: no cover - exercised by stdlib-only --help CLI test
    AR_FONT = "Noto Kufi Arabic"
    load_kufi_pil_font = None  # type: ignore[assignment]
    resolve_kufi_font_path = None  # type: ignore[assignment]
    _MISSING_RENDER_DEPS.append("arabic_text")

from pipeline.episode_facts import (
    CASH_OUTSIDE_BANKS_AR,
    CASH_OUTSIDE_BANKS_FRACTION,
    ECOMMERCE_SALES_AR,
    ECOMMERCE_SALES_BILLIONS,
    PROFIT_TAX_HIGH_MILLIONS,
    PROFIT_TAX_RANGE_AR,
    find_stale_figures,
)

from pipeline.theme import (
    C as _ROOT_C,
    contrast_ratio as contrast_ratio,
    contrast_ratio_rgb as contrast_ratio_rgb,
    hex_to_rgb as hex_to_rgb,
    luminance as luminance,
    rgb_luminance as rgb_luminance,
    wcag_ok as wcag_ok,
)


def _require_render_deps() -> None:
    """Raise a clear ImportError if rendering is invoked without numpy/Pillow/manim."""
    if _MISSING_RENDER_DEPS:
        deps = ", ".join(_MISSING_RENDER_DEPS)
        raise ImportError(
            f"Thumbnail rendering requires optional dependencies not installed in this Python environment: {deps}. "
            "Activate the project virtual environment (with numpy, Pillow, and manim) to render thumbnails."
        )

REPO_ROOT = Path(__file__).resolve().parent.parent
ICONS_ROOT = REPO_ROOT / "assets" / "icons"
OFFICIAL_MODEG_EMBLEM = REPO_ROOT / "assets" / "emblems" / "modeg-icon.jpg"
OFFICIAL_MODEG_BANNER = REPO_ROOT / "assets" / "emblems" / "modeg-bg.png"
OFFICIAL_MINISTRY_EMBLEM = OFFICIAL_MODEG_EMBLEM
DEFAULT_OUTPUT_DIR = REPO_ROOT / "dist" / "thumbnails"
DEFAULT_OUTPUT_PNG = DEFAULT_OUTPUT_DIR / "iraq_trillion_4k.png"
DEFAULT_COVER_PNG = REPO_ROOT / "videos" / "iraq-digital-govt" / "cover.png"
DEFAULT_MANIFEST_JSON = DEFAULT_OUTPUT_DIR / "manifest.json"

THUMB_WIDTH = 3840
THUMB_HEIGHT = 2160
PNG_COMPRESS_LEVEL = 1
FAST_BLUR_DOWNSCALE = 4

DARK_INDIGO = _ROOT_C.BG
INDIGO = _ROOT_C.INDIGO
GOLD = _ROOT_C.GOLD
CREAM = _ROOT_C.CREAM
WHITE = _ROOT_C.TEXT
CORAL = _ROOT_C.CORAL
BLUE = _ROOT_C.ACCENT
GREEN = _ROOT_C.GOOD
SURFACE_BADGE = _ROOT_C.SURFACE_BADGE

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
_WESTERN_DIGIT_RE = re.compile(r"[0-9]")
_EASTERN_ARABIC_DIGIT_RE = re.compile(r"[\u0660-\u0669]")
_FORBIDDEN_LOGO_PATTERNS = ("logo", "brand/", "brand\\")
VALID_HERO_STYLES = ("medallion", "stat_gauge", "comparison_bars")
HERO_RENDER_MODE = "manim_3d"
HERO_THREE_D_COMPONENTS: dict[str, str] = {
    "medallion": "institutional_plaque_3d",
    "stat_gauge": "radial_gauge_3d",
    "comparison_bars": "bar_chart_3d",
}
_HERO_3D_CACHE: dict[tuple[str, str | None, str, str], Image.Image] = {}


def _to_portable_path(path: Path, repo_root: Path = REPO_ROOT) -> str:
    """Return a POSIX repo-relative path when inside `repo_root`, else POSIX path."""
    resolved = Path(path).resolve()
    root_resolved = Path(repo_root).resolve()
    try:
        return resolved.relative_to(root_resolved).as_posix()
    except ValueError:
        return Path(path).as_posix()


# ---------------------------------------------------------------------------
# WCAG 2.2 Contrast Helpers (reusing canonical theme.py math)
# ---------------------------------------------------------------------------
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


def _prepare_pil_kufi_render_text(text: str) -> str:
    """Map characters absent from NotoKufiArabic-Bold.ttf (`.`, `–`, `-`, `%`) to native
    Arabic glyphs (`٫`, `إلى`, `٪`) for zero-tofu Pillow RAQM rendering while preserving
    canonical strings in `ThumbnailSpec` and `manifest.json`."""
    rendered = re.sub(r"(\d)\.(\d)", "\\1\u066B\\2", text)
    rendered = re.sub(r"(\d+)\s*[–—-]\s*(\d+)", r"\1 إلى \2", rendered)
    rendered = rendered.replace("%", "٪")
    return rendered


def _boxes_intersect(a: tuple[int, int, int, int], b: tuple[int, int, int, int]) -> bool:
    return not (a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1])


# ---------------------------------------------------------------------------
# Spec & Multi-Variant A/B/C Presets
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ThumbnailSpec:
    """Parameterized specification for a 4K 16:9 institutional thumbnail (strictly 2 questions)."""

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
    hero_metric_text: str | None = None
    icon_path: str | None = "assets/icons/fa_pro/duotone/mobile-screen-button.svg"
    secondary_icon_path: str | None = "assets/icons/fa_pro/duotone/file-lines.svg"
    backdrop_image_path: str | None = None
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
        for p_attr in (self.icon_path, self.secondary_icon_path, self.backdrop_image_path):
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
        for field_name, value in (
            ("question_primary", self.question_primary),
            ("question_secondary", self.question_secondary),
            ("hero_metric_text", self.hero_metric_text or ""),
        ):
            stale = find_stale_figures(value)
            if stale:
                raise ValueError(
                    f"Stale pre-round-36 figure(s) forbidden in ThumbnailSpec.{field_name}: {stale}. "
                    f"Use canonical episode_facts.py figures ({ECOMMERCE_SALES_AR} / {PROFIT_TAX_RANGE_AR})."
                )
        combined_text = f"{self.question_primary} {self.question_secondary} {self.hero_metric_text or ''}"
        if "\u063a\u0648\u063a\u0644" in combined_text:
            raise ValueError("Use 'كوكل' (standard Iraqi transliteration) in Arabic thumbnail copy.")
        if _WESTERN_DIGIT_RE.search(combined_text) and _EASTERN_ARABIC_DIGIT_RE.search(combined_text):
            raise ValueError(
                "Mixed Western (0-9) and Eastern Arabic (٠-٩) numerals are forbidden in ThumbnailSpec; "
                "use uniform numeral styling across all thumbnail text."
            )
        if not features.check("raqm"):
            raise RuntimeError(
                "Pillow RAQM (HarfBuzz/FriBidi) support is required for crisp Arabic RTL shaping."
            )


def build_default_ab_specs(output_dir: Path = DEFAULT_OUTPUT_DIR) -> tuple[ThumbnailSpec, ...]:
    """Return 3 distinct high-CTR institutional 4K A/B/C thumbnail specs (strictly 2 questions each)."""
    out_dir = Path(output_dir)
    return (
        ThumbnailSpec(
            variant_id="variant_a",
            hero_style="medallion",
            question_primary="تخلصك من الورق؟",
            question_secondary="لو ضرائب عالتوصيل؟",
            primary_color=GOLD,
            secondary_color=CREAM,
            accent_color=INDIGO,
            icon_path="assets/icons/fa_pro/duotone/mobile-screen-button.svg",
            secondary_icon_path="assets/icons/fa_pro/duotone/file-lines.svg",
            output_path=out_dir / "iraq_trillion_4k_variant_a.png",
            manifest_path=None,
            include_logo=False,
        ),
        ThumbnailSpec(
            variant_id="variant_b",
            hero_style="stat_gauge",
            question_primary=f"{CASH_OUTSIDE_BANKS_AR} كاش خارج المصارف؟",
            question_secondary="منو يدفع الفاتورة بالأخير؟",
            hero_metric_text=CASH_OUTSIDE_BANKS_AR,
            primary_color=GOLD,
            secondary_color=WHITE,
            accent_color=_ROOT_C.INDIGO_ACCENT,
            icon_path="assets/icons/fa_pro/duotone/coins.svg",
            secondary_icon_path="assets/icons/fa_pro/duotone/wallet.svg",
            output_path=out_dir / "iraq_trillion_4k_variant_b.png",
            manifest_path=None,
            include_logo=False,
        ),
        ThumbnailSpec(
            variant_id="variant_c",
            hero_style="comparison_bars",
            question_primary=f"{ECOMMERCE_SALES_AR} مقابل {PROFIT_TAX_RANGE_AR}؟",
            question_secondary="وين تروح فلوسك بالضبط؟",
            hero_metric_text=ECOMMERCE_SALES_AR,
            primary_color=GOLD,
            secondary_color=CREAM,
            accent_color=_ROOT_C.INDIGO_DEEP,
            icon_path="assets/icons/fa_pro/duotone/scale-balanced.svg",
            secondary_icon_path="assets/icons/fa_pro/duotone/chart-column.svg",
            output_path=out_dir / "iraq_trillion_4k_variant_c.png",
            manifest_path=None,
            include_logo=False,
        ),
    )


DEFAULT_AB_VARIANTS: tuple[ThumbnailSpec, ...] = build_default_ab_specs()


# ---------------------------------------------------------------------------
# Fast Blur & Photographic Studio Backdrop Helpers
# ---------------------------------------------------------------------------
def _fast_blur(img: Image.Image, radius: float, downscale: int = FAST_BLUR_DOWNSCALE) -> Image.Image:
    """Fast 1/N-resolution downscale -> GaussianBlur -> bilinear upscale (avoids full-4K blur)."""
    if radius <= 0.5:
        return img
    scale = max(1, int(downscale))
    if scale == 1 or img.width < scale * 16 or img.height < scale * 16:
        return img.filter(ImageFilter.GaussianBlur(radius=radius))
    small_w = max(1, img.width // scale)
    small_h = max(1, img.height // scale)
    small = img.resize((small_w, small_h), resample=Image.Resampling.BILINEAR)
    blurred = small.filter(ImageFilter.GaussianBlur(radius=max(0.5, float(radius) / scale)))
    return blurred.resize(img.size, resample=Image.Resampling.BILINEAR)


def _resolve_backdrop_photo_path(backdrop_image_path: str | None = None) -> Path | None:
    """Resolve the concrete photographic backdrop path (explicit override or official MoDEG architectural banner)."""
    if backdrop_image_path:
        cand = Path(backdrop_image_path)
        if not cand.is_absolute():
            cand = REPO_ROOT / cand
        if cand.is_file():
            return cand
    if OFFICIAL_MODEG_BANNER.is_file():
        return OFFICIAL_MODEG_BANNER
    return None


def _load_photographic_backdrop_plate(
    photo_path: Path,
    target_w: int,
    target_h: int,
) -> np.ndarray | None:
    """Load and cover-crop a concrete photographic backdrop at `(target_w, target_h)` as float32 RGB.

    For `assets/emblems/modeg-bg.png`, extracts the clean text-free Babylonian Ishtar Gate
    architectural relief panel on the left so zero competing text appears behind Arabic copy.
    """
    try:
        with Image.open(photo_path) as raw:
            im = raw.convert("RGB")
        iw, ih = im.size
        if photo_path.name.lower() == "modeg-bg.png" and iw > ih * 2:
            # Clean text-free Babylonian Ishtar Gate relief & arch (blue banner text begins at x=423 for y<360)
            crop_x1 = min(iw, int(iw * 0.252))  # ~413px (strictly left of all banner text)
            crop_y1 = min(ih, int(ih * 0.56))   # ~349px (above bottom subtitle & flag stripe)
            im = im.crop((0, 0, crop_x1, crop_y1))
            iw, ih = im.size

        target_aspect = target_w / float(target_h)
        cur_aspect = iw / float(max(1, ih))
        if cur_aspect > target_aspect:
            new_w = max(1, int(round(ih * target_aspect)))
            x0 = (iw - new_w) // 2
            im = im.crop((x0, 0, x0 + new_w, ih))
        elif cur_aspect < target_aspect:
            new_h = max(1, int(round(iw / target_aspect)))
            y0 = max(0, (ih - new_h) // 2)
            im = im.crop((0, y0, iw, min(ih, y0 + new_h)))

        resized = im.resize((target_w, target_h), resample=Image.Resampling.LANCZOS)
        return np.asarray(resized, dtype=np.float32)
    except Exception:
        return None


def _build_studio_backdrop(
    width: int,
    height: int,
    bg_hex: str,
    accent_hex: str,
    gold_hex: str,
    hero_style: str = "medallion",
    backdrop_image_path: str | None = None,
) -> tuple[Image.Image, str, str | None]:
    """Create a 4K photographic institutional backdrop with deep indigo #12002B scrim and lighting.

    Returns `(rgba_canvas, backdrop_mode, backdrop_source_rel)`.
    """
    bg_rgb = np.array(hex_to_rgb(bg_hex), dtype=np.float32)
    accent_rgb = np.array(hex_to_rgb(accent_hex), dtype=np.float32)
    gold_rgb = np.array(hex_to_rgb(gold_hex), dtype=np.float32)

    gw, gh = width // 4, height // 4
    yy, xx = np.mgrid[0:gh, 0:gw].astype(np.float32)
    xn = xx / float(gw)
    yn = yy / float(gh)

    # Subtle lighting position variation per A/B variant while keeping #12002B base
    key_y = 0.48 if hero_style == "medallion" else (0.52 if hero_style == "stat_gauge" else 0.44)
    d_left = np.sqrt(((xn - 0.25) * 1.35) ** 2 + ((yn - key_y) * 1.15) ** 2)
    glow_left = np.exp(-(d_left ** 2) / 0.24) * 0.40

    d_tr = np.sqrt(((xn - 0.80) * 1.3) ** 2 + ((yn - 0.20) * 1.2) ** 2)
    glow_tr = np.exp(-(d_tr ** 2) / 0.28) * 0.18

    d_gold = np.sqrt(((xn - 0.24) * 1.75) ** 2 + ((yn - key_y) * 1.35) ** 2)
    glow_gold = np.exp(-(d_gold ** 2) / 0.09) * 0.16

    d_center = np.sqrt((xn - 0.5) ** 2 + (yn - 0.5) ** 2)
    vignette = np.clip(1.0 - 0.30 * (d_center ** 2), 0.76, 1.0)

    studio_base = np.zeros((gh, gw, 3), dtype=np.float32)
    for c in range(3):
        val = (
            bg_rgb[c]
            + (accent_rgb[c] - bg_rgb[c]) * (glow_left + glow_tr)
            + (gold_rgb[c] - bg_rgb[c]) * glow_gold
        ) * vignette
        studio_base[:, :, c] = np.clip(val, 0, 255)

    photo_path = _resolve_backdrop_photo_path(backdrop_image_path)
    photo_arr = (
        _load_photographic_backdrop_plate(photo_path, gw, gh)
        if photo_path is not None
        else None
    )

    if photo_arr is not None and photo_path is not None:
        # Enhance local architectural relief contrast, then grade into deep institutional indigo + warm gold highlights
        lum = (
            0.299 * photo_arr[:, :, 0]
            + 0.587 * photo_arr[:, :, 1]
            + 0.114 * photo_arr[:, :, 2]
        )
        p5, p95 = float(np.percentile(lum, 5)), float(np.percentile(lum, 95))
        norm_lum = np.clip((lum - p5) / max(12.0, p95 - p5), 0.0, 1.0)
        # Blend natural photo chroma with institutional indigo-gold cinematic grade
        photo_graded = np.zeros_like(photo_arr)
        tint_hi = np.array([156.0, 128.0, 214.0], dtype=np.float32)
        for c in range(3):
            graded = bg_rgb[c] + (tint_hi[c] - bg_rgb[c]) * (norm_lum ** 0.85)
            photo_graded[:, :, c] = 0.55 * graded + 0.45 * photo_arr[:, :, c] * (0.42 + 0.35 * norm_lum)

        # Directional visibility mask:
        # - Strongest photographic relief across left/mid hero zone (x in 0.08..0.56)
        # - Clean dark indigo scrim over right-hand Arabic text column (x > 0.46) for AAA mobile contrast
        # - Clean dark indigo corners (top-left #12002B signature & bottom-right YouTube timestamp clearance)
        right_scrim = np.clip((xn - 0.34) / 0.28, 0.0, 1.0)
        tl_corner = np.exp(-((xn / 0.11) ** 2 + (yn / 0.14) ** 2))
        br_corner = np.exp(-(((1.0 - xn) / 0.24) ** 2 + ((1.0 - yn) / 0.26) ** 2))
        photo_weight = (0.58 - 0.48 * right_scrim) * (1.0 - 0.92 * tl_corner) * (1.0 - 0.90 * br_corner)
        photo_weight = np.clip(photo_weight, 0.04, 0.62)[:, :, None]

        blended = studio_base * (1.0 - photo_weight) + photo_graded * photo_weight
        # Reinforce corner dark indigo signature cleanly
        corner_dark = np.clip(0.88 * tl_corner + 0.72 * br_corner, 0.0, 0.92)[:, :, None]
        blended = blended * (1.0 - corner_dark) + bg_rgb[None, None, :] * corner_dark
        canvas_arr = np.clip(blended, 0, 255).astype(np.uint8)
        backdrop_mode = "photographic_scrim"
        backdrop_source_rel = _to_portable_path(photo_path)
    else:
        canvas_arr = studio_base.astype(np.uint8)
        backdrop_mode = "studio_indigo"
        backdrop_source_rel = None

    img = Image.fromarray(canvas_arr, mode="RGB").resize(
        (width, height), resample=Image.Resampling.BICUBIC
    ).convert("RGBA")

    # Minimal institutional framing accents (no flat grid plate)
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    div_x = int(width * 0.425)
    od.line([(div_x, 300), (div_x, height - 300)], fill=(*hex_to_rgb(gold_hex), 115), width=6)
    od.rectangle(
        [(SAFE_MARGIN_X, 130), (width - SAFE_MARGIN_X, 140)],
        fill=(*hex_to_rgb(gold_hex), 125),
    )

    img.alpha_composite(overlay)
    return img, backdrop_mode, backdrop_source_rel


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


def _build_3d_hero_mobject(spec: ThumbnailSpec):
    """Build a true-3D Manim hero mobject from `components/three_d.py` for the given variant.

    Strictly omits extra embedded Arabic text inside the 3D hero mobjects so every
    thumbnail obeys the two-question rule (`question_count: 2`) with zero word
    repetition against the primary YouTube title.
    """
    from components.three_d import (
        _apply_tilt,
        bar_chart_3d,
        frame_3d_safe,
        institutional_plaque_3d,
        radial_gauge_3d,
    )

    if spec.hero_style == "stat_gauge":
        hero = radial_gauge_3d(
            fraction=CASH_OUTSIDE_BANKS_FRACTION,
            outer_radius=2.20,
            inner_radius=1.45,
            depth=0.52,
            color=spec.primary_color,
            track_color=_ROOT_C.TRACK_DARK,
            center_label=None,
            subtitle=None,
            label_size=68,
            tilt_deg=(15, -14),
        )
        # Honor hero_embedded_text=False: hide embedded %94 readout and darken inner core
        if hasattr(hero, "readout") and hero.readout in hero.submobjects:
            hero.remove(hero.readout)
        if hasattr(hero, "core"):
            hero.core.set_fill(_ROOT_C.BG_DEEP, opacity=1.0)
            hero.core.set_shade_in_3d(False)
    elif spec.hero_style == "comparison_bars":
        hero = bar_chart_3d(
            values=[ECOMMERCE_SALES_BILLIONS, round(PROFIT_TAX_HIGH_MILLIONS / 1000.0, 3)],
            labels=None,
            colors=[spec.primary_color, CORAL],
            max_value=ECOMMERCE_SALES_BILLIONS,
            bar_width=1.18,
            bar_depth=0.90,
            max_height=3.65,
            spacing=0.95,
            rtl=True,
            label_size=42,
            value_size=42,
            tilt_deg=(14, -16),
        )
        # Hide numeric callouts so the 3D bar comparison stands purely visual with zero extra text
        hero.callouts.set_opacity(0.0)
    else:
        hero = institutional_plaque_3d(
            title="·",
            subtitle=None,
            value_text=None,
            icon_name="mobile-screen-button",
            width=5.4,
            height=4.0,
            depth=0.48,
            accent=spec.primary_color,
            body_color=_ROOT_C.BODY_DARK,
            title_size=40,
            tilt_deg=None,
        )
        # Remove placeholder text mobject so zero embedded text appears on the 3D plaque,
        # leaving a bold, centered 3D duotone mobile icon on the beveled institutional slab.
        if len(hero.content.submobjects) > 1:
            hero.content.remove(hero.content.submobjects[-1])
        if hero.content.submobjects:
            icon_mob = hero.content.submobjects[0]
            icon_mob.scale_to_fit_height(2.15)
            icon_mob.move_to([0.0, 0.0, 0.48 / 2.0 + 0.06])
        _apply_tilt(hero, (12, -16))
        frame_3d_safe(hero)
    hero.move_to([0.0, 0.0, 0.0])
    return hero


def _mobject_has_embedded_text(mob: object) -> bool:
    """Return True if a Manim mobject tree contains any visible Text/MarkupText/Tex/Paragraph."""
    from manim import MarkupText, MathTex, Paragraph, Tex, Text

    text_types = (Text, MarkupText, Tex, MathTex, Paragraph)
    stack = [mob]
    seen: set[int] = set()
    while stack:
        cur = stack.pop()
        obj_id = id(cur)
        if obj_id in seen:
            continue
        seen.add(obj_id)
        if isinstance(cur, text_types):
            fill_op = float(getattr(cur, "fill_opacity", 0.0) or 0.0)
            stroke_op = float(getattr(cur, "stroke_opacity", 0.0) or 0.0)
            has_points = bool(getattr(cur, "points", None) is not None and len(getattr(cur, "points", ())) > 0)
            if fill_op > 0.0 or stroke_op > 0.0 or has_points:
                return True
        submobs = getattr(cur, "submobjects", None)
        if submobs:
            stack.extend(submobs)
    return False


_HERO_3D_EMBEDDED_TEXT_CACHE: dict[tuple[str, str, str, str], bool] = {}


def _render_3d_hero_plate(spec: ThumbnailSpec, plate_size: int = 1360) -> Image.Image:
    """Render a deterministic offline Manim `ThreeDScene` hero plate (RGBA) from `components/three_d.py`."""
    cache_key = (spec.hero_style, spec.hero_metric_text, spec.primary_color, spec.accent_color)
    cached = _HERO_3D_CACHE.get(cache_key)
    if cached is not None:
        return cached.copy()

    from manim import ThreeDScene, tempconfig

    inspected_embedded_text: list[bool] = []

    class _ThumbnailHero3DScene(ThreeDScene):
        def construct(self) -> None:
            hero_mob = _build_3d_hero_mobject(spec)
            has_text = _mobject_has_embedded_text(hero_mob)
            inspected_embedded_text.append(has_text)
            if has_text:
                raise ValueError(
                    f"3D hero mobject for {spec.variant_id!r} ({spec.hero_style!r}) "
                    "contains embedded text/readout mobjects; strip all embedded text before rendering."
                )
            if hero_mob.width > 6.6 and hero_mob.width > 0:
                hero_mob.scale(6.6 / hero_mob.width)
            if hero_mob.height > 6.4 and hero_mob.height > 0:
                hero_mob.scale(6.4 / hero_mob.height)
            hero_mob.move_to([0.0, 0.0, 0.0])
            self.add(hero_mob)

    with tempconfig(
        {
            "pixel_width": plate_size,
            "pixel_height": plate_size,
            "frame_width": 7.6,
            "frame_height": 7.6,
            "background_color": spec.bg_color,
            "background_opacity": 0.0,
            "disable_caching": True,
            "write_to_movie": False,
        }
    ):
        scene = _ThumbnailHero3DScene()
        scene.setup()
        scene.construct()
        scene.camera.reset()
        scene.camera.capture_mobjects(scene.mobjects)
        plate = scene.camera.get_image().convert("RGBA")

    _HERO_3D_CACHE[cache_key] = plate.copy()
    _HERO_3D_EMBEDDED_TEXT_CACHE[cache_key] = bool(inspected_embedded_text and inspected_embedded_text[0])
    return plate


def _load_official_emblem(
    emblem_path: Path,
    max_w: int = 264,
    max_h: int = 308,
) -> Image.Image | None:
    """Load the official MoDEG emblem image, auto-trim excess white margin, and scale crisply."""
    if not emblem_path.is_file():
        return None
    try:
        with Image.open(emblem_path) as raw:
            im = raw.convert("RGBA")
        arr = np.asarray(im)
        non_white = (arr[:, :, 0] < 245) | (arr[:, :, 1] < 245) | (arr[:, :, 2] < 245)
        ys, xs = np.where(non_white)
        if xs.size > 0 and ys.size > 0:
            im = im.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))
        scale = min(max_w / max(1, im.width), max_h / max(1, im.height))
        new_w = max(1, int(round(im.width * scale)))
        new_h = max(1, int(round(im.height * scale)))
        return im.resize((new_w, new_h), Image.Resampling.LANCZOS)
    except Exception:
        return None


def _draw_ministry_emblem_badge(canvas: Image.Image, spec: ThumbnailSpec) -> str | None:
    """Composite the official Iraqi Ministry of Digital Economy & Governance (MoDEG) emblem in a crisp badge."""
    emblem = _load_official_emblem(OFFICIAL_MODEG_EMBLEM, max_w=264, max_h=308)
    if emblem is None:
        return None

    card_w = 328
    card_h = 372
    radius = 40
    pad = 44
    badge_w = card_w + pad * 2
    badge_h = card_h + pad * 2
    badge = Image.new("RGBA", (badge_w, badge_h), (0, 0, 0, 0))

    # Soft studio drop shadow behind the institutional MoDEG badge (fast 1/4-res blur)
    shadow = Image.new("RGBA", (badge_w, badge_h), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        (pad + 8, pad + 14, pad + card_w + 8, pad + card_h + 14),
        radius=radius,
        fill=(*hex_to_rgb(_ROOT_C.BG_DEEP), 215),
    )
    badge = Image.alpha_composite(badge, _fast_blur(shadow, radius=18))

    # Pure white institutional card matching modeg-icon.jpg ground + primary-color accent rim
    bd = ImageDraw.Draw(badge)
    bd.rounded_rectangle(
        (pad, pad, pad + card_w, pad + card_h),
        radius=radius,
        fill=(255, 255, 255, 255),
        outline=(*hex_to_rgb(spec.primary_color), 255),
        width=10,
    )
    bd.rounded_rectangle(
        (pad + 14, pad + 14, pad + card_w - 14, pad + card_h - 14),
        radius=max(12, radius - 12),
        outline=(*hex_to_rgb(DARK_INDIGO), 75),
        width=3,
    )

    ex = pad + (card_w - emblem.width) // 2
    ey = pad + (card_h - emblem.height) // 2
    badge.alpha_composite(emblem, (ex, ey))

    # Position cleanly in the upper-left safe zone above the 3D hero plate
    paste_x = SAFE_MARGIN_X - 10
    paste_y = SAFE_MARGIN_Y - 12
    canvas.alpha_composite(badge, (paste_x, paste_y))
    return _to_portable_path(OFFICIAL_MODEG_EMBLEM)


def _draw_left_visual_hero(
    canvas: Image.Image,
    spec: ThumbnailSpec,
    font_path: Path,
) -> None:
    """Composite a true-3D Manim `ThreeDScene` hero plate onto the left studio zone."""
    del font_path  # 3D hero typography is rendered natively inside Manim in Noto Kufi Arabic
    cx, cy = 960, 1080
    plate = _render_3d_hero_plate(spec, plate_size=1360)

    # Subtle radial studio backlight halo rendered at 1/4 resolution for fast blur
    scale = FAST_BLUR_DOWNSCALE
    small_w = max(1, canvas.width // scale)
    small_h = max(1, canvas.height // scale)
    halo_small = Image.new("RGBA", (small_w, small_h), (0, 0, 0, 0))
    hd = ImageDraw.Draw(halo_small)
    halo_hex = CORAL if spec.hero_style == "stat_gauge" else INDIGO
    r_halo = 540 // scale
    scx, scy = cx // scale, cy // scale
    hd.ellipse(
        (scx - r_halo, scy - r_halo, scx + r_halo, scy + r_halo),
        fill=(*hex_to_rgb(halo_hex), 105),
    )
    halo_small = halo_small.filter(ImageFilter.GaussianBlur(radius=85.0 / scale))
    halo = halo_small.resize(canvas.size, resample=Image.Resampling.BILINEAR)

    canvas.alpha_composite(halo)
    paste_x = max(SAFE_MARGIN_X - 100, cx - plate.width // 2)
    paste_y = max(SAFE_MARGIN_Y - 60, cy - plate.height // 2)
    canvas.alpha_composite(plate, (paste_x, paste_y))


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
    """Draw crisp RTL Arabic text right-aligned at (right_x, top_y) with fast tight-bbox drop shadow."""
    probe = ImageDraw.Draw(canvas)
    rel = probe.textbbox((0, 0), text, font=font, direction="rtl", language="ar")
    tw = rel[2] - rel[0]
    x = right_x - tw - rel[0]
    y = top_y - rel[1]
    abs_bbox = (int(x + rel[0]), int(y + rel[1]), int(x + rel[2]), int(y + rel[3]))

    # Render drop shadow only inside a tight padded bounding box using 1/4-res blur
    pad = 48
    sx0 = max(0, abs_bbox[0] - pad)
    sy0 = max(0, abs_bbox[1] - pad)
    sx1 = min(canvas.width, abs_bbox[2] + pad + 16)
    sy1 = min(canvas.height, abs_bbox[3] + pad + 20)
    sw, sh = max(1, sx1 - sx0), max(1, sy1 - sy0)

    shadow = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.text(
        (x - sx0 + 10, y - sy0 + 14),
        text,
        font=font,
        fill=(8, 0, 22, 215),
        direction="rtl",
        language="ar",
    )
    shadow = _fast_blur(shadow, radius=14)
    canvas.alpha_composite(shadow, (sx0, sy0))

    # Draw crisp foreground Arabic text directly onto the RGBA canvas (zero extra 4K layer allocation)
    fd = ImageDraw.Draw(canvas)
    fd.text(
        (x, y),
        text,
        font=font,
        fill=(*hex_to_rgb(fill_hex), 255),
        direction="rtl",
        language="ar",
    )
    return abs_bbox


# ---------------------------------------------------------------------------
# Main Generator API (Single + Multi-Variant A/B/C)
# ---------------------------------------------------------------------------
def generate_thumbnail(spec: ThumbnailSpec) -> dict:
    """Generate a deterministic 4K 16:9 institutional thumbnail and verify WCAG & safe zones."""
    _require_render_deps()
    spec.validate()
    font_path = resolve_noto_kufi_bold()

    q1 = normalize_arabic_thumbnail_text(spec.question_primary)
    q2 = normalize_arabic_thumbnail_text(spec.question_secondary)
    q1_draw = _prepare_pil_kufi_render_text(q1)
    q2_draw = _prepare_pil_kufi_render_text(q2)

    canvas, backdrop_mode, backdrop_source_rel = _build_studio_backdrop(
        spec.width,
        spec.height,
        spec.bg_color,
        spec.accent_color,
        spec.primary_color,
        hero_style=spec.hero_style,
        backdrop_image_path=spec.backdrop_image_path,
    )
    _draw_left_visual_hero(canvas, spec, font_path)
    emblem_rel = _draw_ministry_emblem_badge(canvas, spec)

    # Snapshot rendered background BEFORE drawing text so WCAG contrast measurement is exact
    bg_snapshot = canvas.convert("RGB")
    probe_draw = ImageDraw.Draw(canvas)

    right_edge_x = SAFE_BOX[2]  # 3456 (10% right margin)
    text_max_width = 1760       # Mobile-first wide Arabic text column right of 3D hero (x=1696..3456)

    font_q1, bbox_q1 = _fit_arabic_font(
        probe_draw, q1_draw, font_path, start_size=232, min_size=96, max_width=text_max_width
    )
    font_q2, bbox_q2 = _fit_arabic_font(
        probe_draw, q2_draw, font_path, start_size=208, min_size=96, max_width=text_max_width
    )

    h1 = bbox_q1[3] - bbox_q1[1]
    h2 = bbox_q2[3] - bbox_q2[1]
    gap_questions = 130

    total_block_h = h1 + gap_questions + h2
    block_top = max(SAFE_BOX[1] + 80, int((spec.height - total_block_h) / 2) - 40)

    rendered_boxes: dict[str, tuple[int, int, int, int]] = {}
    contrast_report: dict[str, float] = {}

    cur_y = block_top

    q1_box = _draw_rtl_text_with_shadow(canvas, q1_draw, right_edge_x, cur_y, font_q1, spec.primary_color)
    rendered_boxes["question_primary"] = q1_box
    contrast_report["question_primary"] = round(
        measure_region_contrast(bg_snapshot, q1_box, spec.primary_color), 2
    )

    rule_y = q1_box[3] + gap_questions // 2
    rd = ImageDraw.Draw(canvas)
    rd.rounded_rectangle(
        (right_edge_x - 520, rule_y - 6, right_edge_x, rule_y + 6),
        radius=6,
        fill=(*hex_to_rgb(spec.primary_color), 235),
    )

    q2_top = q1_box[3] + gap_questions
    q2_box = _draw_rtl_text_with_shadow(canvas, q2_draw, right_edge_x, q2_top, font_q2, spec.secondary_color)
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
    canvas.convert("RGB").save(
        out_path,
        format="PNG",
        compress_level=PNG_COMPRESS_LEVEL,
        optimize=False,
    )

    cache_key = (spec.hero_style, spec.hero_metric_text, spec.primary_color, spec.accent_color)
    hero_embedded_text = _HERO_3D_EMBEDDED_TEXT_CACHE.get(cache_key, False)

    metadata = {
        "variant_id": spec.variant_id,
        "hero_style": spec.hero_style,
        "hero_render_mode": HERO_RENDER_MODE,
        "hero_three_d_component": HERO_THREE_D_COMPONENTS[spec.hero_style],
        "hero_embedded_text": hero_embedded_text,
        "backdrop_mode": backdrop_mode,
        "backdrop_source": backdrop_source_rel,
        "output_path": _to_portable_path(out_path),
        "width": spec.width,
        "height": spec.height,
        "aspect_ratio": "16:9",
        "bg_color": spec.bg_color,
        "has_channel_logo": False,
        "ministry_emblem": emblem_rel,
        "ministry_emblem_banner": (
            _to_portable_path(OFFICIAL_MODEG_BANNER) if OFFICIAL_MODEG_BANNER.is_file() else None
        ),
        "font_family": REQUIRED_FONT_FAMILY,
        "font_file": font_path.name,
        "question_count": 2,
        "question_primary": q1,
        "question_secondary": q2,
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
    cover_output_path: Path | None = None,
) -> dict:
    """Generate multi-variant A/B/C 4K thumbnails and write a unified A/B manifest."""
    variant_specs = tuple(specs) if specs is not None else build_default_ab_specs(output_dir=output_dir)
    if len(variant_specs) < 2:
        raise ValueError("A/B thumbnail generation requires at least 2 distinct variants.")

    variants_meta: dict[str, dict] = {}
    spec_paths: dict[str, Path] = {}
    for spec in variant_specs:
        meta = generate_thumbnail(spec)
        variants_meta[spec.variant_id] = meta
        spec_paths[spec.variant_id] = Path(spec.output_path)

    first_id = variant_specs[0].variant_id
    primary_meta = dict(variants_meta[first_id])
    if primary_output_path is not None:
        p_out = Path(primary_output_path)
        p_out.parent.mkdir(parents=True, exist_ok=True)
        src = spec_paths[first_id]
        if src.resolve() != p_out.resolve():
            shutil.copy2(src, p_out)
        primary_meta["output_path"] = _to_portable_path(p_out)

    effective_cover = cover_output_path
    if effective_cover is None and Path(output_dir).resolve() == DEFAULT_OUTPUT_DIR.resolve():
        effective_cover = DEFAULT_COVER_PNG
    if effective_cover is not None:
        c_out = Path(effective_cover)
        c_out.parent.mkdir(parents=True, exist_ok=True)
        src = spec_paths[first_id]
        if src.resolve() != c_out.resolve():
            shutil.copy2(src, c_out)
        primary_meta["cover_output_path"] = _to_portable_path(c_out)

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
        help="Generate all default A/B/C 4K variants and update dist/thumbnails/manifest.json.",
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
    parser.add_argument("--icon", default="assets/icons/fa_pro/duotone/mobile-screen-button.svg", help="Primary SVG icon under assets/icons/.")
    parser.add_argument("--secondary-icon", default="assets/icons/fa_pro/duotone/file-lines.svg", help="Secondary SVG icon under assets/icons/.")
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
