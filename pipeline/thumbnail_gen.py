#!/usr/bin/env python3
"""Cinematic Editorial 4K 16:9 (3840x2160) Arabic Documentary Cover & Thumbnail Generator.

Flagship Netflix / Vox / Apple Editorial documentary cover standard (Alfarqadi Aliraqi):
- Exact 4K 16:9 resolution: 3840x2160.
- Real 4K watermark-free documentary photography (`assets/cover_plates/*.jpg`) with filmic
  chiaroscuro color grading, subtle depth-of-field separation, and smooth directional editorial
  scrim into deep obsidian-indigo (`#12002B` corner/scrim tonal anchor).
- ZERO cartoon/clip-art icons, ZERO crooked 3D boxes/plaques, ZERO thin divider lines,
  ZERO floating white-sticker emblem boxes, ZERO muddy flat purple overlays.
- Seamless, museum-grade integration of the official Ministry of Digital Economy & Governance
  emblem (`assets/emblems/modeg-icon.jpg`) matted onto a compact obsidian-glass & hairline-gold crest.
- Strictly NO channel logo: forbids `assets/brand/logo_nobg.svg`, `logo_nobg.png`, `logo_final.svg`,
  or any logo compositing.
- Punchy, mobile-first Arabic RTL display typography (`Noto Kufi Arabic Bold` via Pillow RAQM /
  HarfBuzz + FriBidi — zero fallback) with `<= 4` words per line (`<= 7` total cover words).
- Programmatic WCAG 2.2 AA/AAA contrast verified at pixel level using canonical `theme.py` helpers.
- 10% safe margins (80% content zone) and bottom-right YouTube timestamp exclusion zone kept clear.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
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
    ECOMMERCE_SALES_AR,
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
    """Raise a clear ImportError if rendering is invoked without numpy/Pillow."""
    if _MISSING_RENDER_DEPS:
        deps = ", ".join(_MISSING_RENDER_DEPS)
        raise ImportError(
            f"Thumbnail rendering requires optional dependencies not installed in this Python environment: {deps}. "
            "Activate the project virtual environment (with numpy and Pillow) to render thumbnails."
        )


COVER_PLATES_DIR = REPO_ROOT / "assets" / "cover_plates"
DEFAULT_PLATE_SKYLINE = COVER_PLATES_DIR / "baghdad_tigris_dusk_4k.jpg"
DEFAULT_PLATE_ORBITAL = COVER_PLATES_DIR / "baghdad_orbital_night_4k.jpg"
DEFAULT_PLATE_HERITAGE = COVER_PLATES_DIR / "ishtar_gate_relief_4k.jpg"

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
WHITE = "#F8F7F4"
PURE_WHITE = "#FFFFFF"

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

# Editorial brevity & quality constants
MAX_HEADLINE_WORDS_PER_LINE = 4
MAX_TOTAL_COVER_WORDS = 7

_DIACRITICS_RE = re.compile(
    r"[\u064B-\u0652\u0670\u06D6-\u06DC\u06DF-\u06E4\u06E7\u06E8\u06EA-\u06ED]"
)
_WESTERN_DIGIT_RE = re.compile(r"[0-9]")
_EASTERN_ARABIC_DIGIT_RE = re.compile(r"[\u0660-\u0669]")
_FORBIDDEN_LOGO_PATTERNS = ("logo", "brand/", "brand\\")

HERO_RENDER_MODE = "cinematic_editorial"
EMBLEM_STYLE = "obsidian_glass_crest"
VALID_HERO_STYLES = (
    "editorial_skyline",
    "editorial_orbital",
    "editorial_heritage",
    # Backward-compatible CLI aliases mapped to the editorial plates
    "medallion",
    "stat_gauge",
    "comparison_bars",
)
_HERO_STYLE_ALIASES: dict[str, str] = {
    "medallion": "editorial_skyline",
    "stat_gauge": "editorial_orbital",
    "comparison_bars": "editorial_heritage",
}
_HERO_DEFAULT_PLATES: dict[str, Path] = {
    "editorial_skyline": DEFAULT_PLATE_SKYLINE,
    "editorial_orbital": DEFAULT_PLATE_ORBITAL,
    "editorial_heritage": DEFAULT_PLATE_HERITAGE,
}


def _canonical_hero_style(hero_style: str) -> str:
    return _HERO_STYLE_ALIASES.get(hero_style, hero_style)


def _to_portable_path(path: Path, repo_root: Path = REPO_ROOT) -> str:
    """Return a POSIX repo-relative path when inside `repo_root`, else POSIX path."""
    resolved = Path(path).resolve()
    root_resolved = Path(repo_root).resolve()
    try:
        return resolved.relative_to(root_resolved).as_posix()
    except ValueError:
        return Path(path).as_posix()


def count_cover_words(text: str) -> int:
    """Count display words in an Arabic/numeric thumbnail headline line."""
    tokens = [tok for tok in re.split(r"\s+", text.strip()) if tok]
    return len(tokens)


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
# Spec & Multi-Variant A/B/C Documentary Presets
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ThumbnailSpec:
    """Parameterized specification for a 4K 16:9 cinematic editorial documentary cover."""

    variant_id: str = "variant_a"
    hero_style: str = "editorial_skyline"
    question_primary: str = "تخلصك من الورق؟"
    question_secondary: str = "لو ضرائب عالتوصيل؟"
    output_path: Path = DEFAULT_OUTPUT_PNG
    manifest_path: Path | None = DEFAULT_MANIFEST_JSON
    width: int = THUMB_WIDTH
    height: int = THUMB_HEIGHT
    bg_color: str = DARK_INDIGO
    accent_color: str = GOLD
    primary_color: str = PURE_WHITE
    secondary_color: str = GOLD
    hero_metric_text: str | None = None
    # Deprecated optional icon paths: never rendered (zero clip-art), still validated against logo leaks
    icon_path: str | None = None
    secondary_icon_path: str | None = None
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
        q1_clean = self.question_primary.strip()
        q2_clean = self.question_secondary.strip()
        if not q1_clean or not q2_clean:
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

        q1_words = count_cover_words(q1_clean)
        q2_words = count_cover_words(q2_clean)
        if q1_words > MAX_HEADLINE_WORDS_PER_LINE:
            raise ValueError(
                f"Primary headline exceeds {MAX_HEADLINE_WORDS_PER_LINE} words ({q1_words} words): {q1_clean!r}"
            )
        if q2_words > MAX_HEADLINE_WORDS_PER_LINE:
            raise ValueError(
                f"Secondary headline exceeds {MAX_HEADLINE_WORDS_PER_LINE} words ({q2_words} words): {q2_clean!r}"
            )
        if (q1_words + q2_words) > MAX_TOTAL_COVER_WORDS:
            raise ValueError(
                f"Total cover word count exceeds {MAX_TOTAL_COVER_WORDS} words "
                f"({q1_words + q2_words} words): {q1_clean!r} / {q2_clean!r}"
            )
        if not features.check("raqm"):
            raise RuntimeError(
                "Pillow RAQM (HarfBuzz/FriBidi) support is required for crisp Arabic RTL shaping."
            )


def build_default_ab_specs(output_dir: Path = DEFAULT_OUTPUT_DIR) -> tuple[ThumbnailSpec, ...]:
    """Return 3 distinct flagship 4K documentary A/B/C thumbnail specs."""
    out_dir = Path(output_dir)
    return (
        ThumbnailSpec(
            variant_id="variant_a",
            hero_style="editorial_skyline",
            question_primary="تخلصك من الورق؟",
            question_secondary="لو ضرائب عالتوصيل؟",
            primary_color=PURE_WHITE,
            secondary_color=GOLD,
            accent_color=GOLD,
            backdrop_image_path=_to_portable_path(DEFAULT_PLATE_SKYLINE),
            output_path=out_dir / "iraq_trillion_4k_variant_a.png",
            manifest_path=None,
            include_logo=False,
        ),
        ThumbnailSpec(
            variant_id="variant_b",
            hero_style="editorial_orbital",
            question_primary=f"{CASH_OUTSIDE_BANKS_AR} كاش خارج المصارف؟",
            question_secondary="منو يدفع الفاتورة؟",
            hero_metric_text=CASH_OUTSIDE_BANKS_AR,
            primary_color=GOLD,
            secondary_color=PURE_WHITE,
            accent_color=GOLD,
            backdrop_image_path=_to_portable_path(DEFAULT_PLATE_ORBITAL),
            output_path=out_dir / "iraq_trillion_4k_variant_b.png",
            manifest_path=None,
            include_logo=False,
        ),
        ThumbnailSpec(
            variant_id="variant_c",
            hero_style="editorial_heritage",
            question_primary=f"{ECOMMERCE_SALES_AR}؟",
            question_secondary=f"لو {PROFIT_TAX_RANGE_AR} بس؟",
            hero_metric_text=ECOMMERCE_SALES_AR,
            primary_color=GOLD,
            secondary_color=PURE_WHITE,
            accent_color=GOLD,
            backdrop_image_path=_to_portable_path(DEFAULT_PLATE_HERITAGE),
            output_path=out_dir / "iraq_trillion_4k_variant_c.png",
            manifest_path=None,
            include_logo=False,
        ),
    )


DEFAULT_AB_VARIANTS: tuple[ThumbnailSpec, ...] = build_default_ab_specs()


# ---------------------------------------------------------------------------
# Fast Blur & Cinematic 4K Photographic Grading Engine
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


def _resolve_backdrop_photo_path(
    backdrop_image_path: str | None = None,
    hero_style: str = "editorial_skyline",
) -> Path:
    """Resolve the verified 4K documentary photographic plate on disk (no flat fallback)."""
    if backdrop_image_path:
        cand = Path(backdrop_image_path)
        if not cand.is_absolute():
            cand = REPO_ROOT / cand
        if cand.is_file():
            return cand
        raise FileNotFoundError(f"Explicit backdrop_image_path not found: {cand}")

    canonical = _canonical_hero_style(hero_style)
    default_plate = _HERO_DEFAULT_PLATES.get(canonical, DEFAULT_PLATE_SKYLINE)
    if default_plate.is_file():
        return default_plate
    if DEFAULT_PLATE_SKYLINE.is_file():
        return DEFAULT_PLATE_SKYLINE
    raise FileNotFoundError(
        f"Real 4K documentary cover plate missing at {default_plate}. "
        "Flat procedural/indigo-only covers are strictly forbidden."
    )


def _load_photographic_backdrop_plate(
    photo_path: Path,
    target_w: int,
    target_h: int,
) -> np.ndarray:
    """Load and cover-crop a real 4K documentary photograph at exact `(target_w, target_h)`."""
    with Image.open(photo_path) as raw:
        im = raw.convert("RGB")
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
    if im.size != (target_w, target_h):
        im = im.resize((target_w, target_h), resample=Image.Resampling.LANCZOS)
    return np.asarray(im, dtype=np.float32)


def _apply_filmic_grade(
    arr: np.ndarray,
    canonical_style: str,
) -> np.ndarray:
    """Apply Netflix / Apple TV+ documentary chiaroscuro film grading (zero muddy wash)."""
    img = arr / 255.0

    # 1. Filmic S-curve contrast + rich shadow depth
    if canonical_style == "editorial_orbital":
        # NASA Baghdad at night: make city veins glow luminous gold/silver against velvety cosmos
        img = np.clip((img - 0.015) * 1.38, 0.0, 1.0) ** 0.86
        # Warm golden boost in mid-highlights + cool deep sapphire-indigo shadows
        lum = 0.299 * img[:, :, 0] + 0.587 * img[:, :, 1] + 0.114 * img[:, :, 2]
        hi = np.clip((lum - 0.18) / 0.55, 0.0, 1.0)
        sh = 1.0 - np.clip(lum / 0.35, 0.0, 1.0)
        img[:, :, 0] = np.clip(img[:, :, 0] * (1.0 + 0.24 * hi) + 0.035 * sh, 0.0, 1.0)
        img[:, :, 1] = np.clip(img[:, :, 1] * (1.0 + 0.10 * hi) + 0.010 * sh, 0.0, 1.0)
        img[:, :, 2] = np.clip(img[:, :, 2] * (1.0 - 0.06 * hi) + 0.095 * sh, 0.0, 1.0)
    elif canonical_style == "editorial_heritage":
        # Babylonian Ishtar Gate relief: deep lapis-lazuli cobalt & warm museum spotlight gold
        img = np.clip((img - 0.04) * 1.24, 0.0, 1.0)
        # Smooth filmic S-curve
        img = img * img * (3.0 - 2.0 * img) * 0.45 + img * 0.55
        lum = 0.299 * img[:, :, 0] + 0.587 * img[:, :, 1] + 0.114 * img[:, :, 2]
        # Preserve rich warm ochre/gold on relief, cool deep cobalt in shadows
        warm = np.clip((img[:, :, 0] - img[:, :, 2]) * 1.5, 0.0, 1.0)
        sh = 1.0 - np.clip(lum / 0.48, 0.0, 1.0)
        img[:, :, 0] = np.clip(img[:, :, 0] * (1.04 + 0.18 * warm) * (1.0 - 0.18 * sh), 0.0, 1.0)
        img[:, :, 1] = np.clip(img[:, :, 1] * (0.98 + 0.10 * warm) * (1.0 - 0.22 * sh), 0.0, 1.0)
        img[:, :, 2] = np.clip(img[:, :, 2] * (1.10 - 0.10 * warm) + 0.055 * sh, 0.0, 1.0)
    else:
        # Baghdad Tigris dusk skyline: dramatic golden-hour bridge lights + moody twilight river
        # Contrast stretch anchored to natural darks & glowing streetlights
        img = np.clip((img - 0.045) * 1.26, 0.0, 1.0)
        # Filmic S-curve for cinema depth
        img = (img * img * (3.0 - 2.0 * img)) * 0.52 + img * 0.48
        lum = 0.299 * img[:, :, 0] + 0.587 * img[:, :, 1] + 0.114 * img[:, :, 2]
        # Detect warm streetlights & golden Tigris reflections (high R, lower B)
        warmth = np.clip((img[:, :, 0] - img[:, :, 2]) * 2.2, 0.0, 1.0)
        hi = np.clip((lum - 0.55) / 0.45, 0.0, 1.0)
        sh = 1.0 - np.clip(lum / 0.50, 0.0, 1.0)
        # Cool deep slate-indigo twilight in sky/shadows + luminous amber-gold on bridge/water lights
        img[:, :, 0] = np.clip(img[:, :, 0] * (0.86 + 0.36 * warmth + 0.14 * hi), 0.0, 1.0)
        img[:, :, 1] = np.clip(img[:, :, 1] * (0.84 + 0.18 * warmth + 0.06 * hi), 0.0, 1.0)
        img[:, :, 2] = np.clip(img[:, :, 2] * (1.04 - 0.14 * warmth) + 0.065 * sh, 0.0, 1.0)

    return np.clip(img * 255.0, 0.0, 255.0)


def _build_editorial_backdrop(
    width: int,
    height: int,
    bg_hex: str,
    hero_style: str = "editorial_skyline",
    backdrop_image_path: str | None = None,
) -> tuple[Image.Image, str, str]:
    """Render a 4K cinematic documentary photographic backdrop with directional editorial scrim.

    - Keeps the left focal hero (Baghdad skyline / orbital lights / Ishtar relief) sharp and luminous.
    - Smoothly transitions via optical depth-of-field + directional obsidian-indigo scrim on the right
      for effortless AAA Arabic typography legibility.
    - ZERO flat purple washes, ZERO divider lines, ZERO geometric clutter.
    """
    canonical = _canonical_hero_style(hero_style)
    photo_path = _resolve_backdrop_photo_path(backdrop_image_path, hero_style=canonical)
    raw_arr = _load_photographic_backdrop_plate(photo_path, width, height)
    graded_arr = _apply_filmic_grade(raw_arr, canonical)

    # Subtle atmospheric depth-of-field: keep left focal hero razor-sharp, gently soften right typography side
    sharp_img = Image.fromarray(graded_arr.astype(np.uint8), mode="RGB")
    soft_img = _fast_blur(sharp_img, radius=10.0, downscale=4)
    soft_arr = np.asarray(soft_img, dtype=np.float32)

    # Compute smooth spatial lighting, DoF, scrim, and vignette masks at 1/4 res then upscale bilinearly
    gw, gh = width // 4, height // 4
    yy, xx = np.mgrid[0:gh, 0:gw].astype(np.float32)
    xn = xx / float(gw)
    yn = yy / float(gh)

    # Smooth cubic ease helper
    def _smoothstep(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
        t = np.clip((x - edge0) / max(1e-5, edge1 - edge0), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

    # 1. Optical DoF blend: 0% blur on left hero (x < 0.44), gentle 55% optical falloff on right (x > 0.68)
    dof_small = (_smoothstep(0.44, 0.72, xn) * 0.55)
    dof_mask = np.asarray(
        Image.fromarray((dof_small * 255.0).astype(np.uint8), mode="L").resize(
            (width, height), resample=Image.Resampling.BILINEAR
        ),
        dtype=np.float32,
    )[:, :, None] / 255.0

    photo_dof = graded_arr * (1.0 - dof_mask) + soft_arr * dof_mask

    # 2. Chiaroscuro directional key-light lift on left focal third + smooth dark editorial scrim on right
    focal_cx = 0.26 if canonical != "editorial_orbital" else 0.30
    focal_cy = 0.54 if canonical == "editorial_skyline" else 0.50
    d_focal = np.sqrt(((xn - focal_cx) * 1.45) ** 2 + ((yn - focal_cy) * 1.25) ** 2)
    focal_lift = np.exp(-(d_focal ** 2) / 0.28) * 0.16  # gentle chiaroscuro key light

    # Smooth horizontal editorial scrim on right side for effortless AAA Arabic readability
    # Left focal hero stays crisp and luminous; silky cubic melt from 0.28..0.60 into rich dark scrim
    right_scrim = _smoothstep(0.28, 0.60, xn) * 0.92
    # Radial editorial readability cushion centered behind the right-hand headline block
    d_text = np.sqrt(((xn - 0.72) * 1.40) ** 2 + ((yn - 0.55) * 1.35) ** 2)
    text_cushion = np.exp(-(d_text ** 2) / 0.32) * 0.93

    # Seamless full-width graduated cinema ND filter across upper sky (zero localized corner blob!)
    # Naturally reaches deep twilight #12002B along the very top edge and fades silkily into the sky
    top_nd = (1.0 - _smoothstep(0.0, 0.30, yn)) * 0.92
    bottom_vignette = _smoothstep(0.76, 1.0, yn) * 0.40
    left_edge = (1.0 - _smoothstep(0.0, 0.14, xn)) * 0.16

    # Clean dark bottom-right YouTube timestamp exclusion zone
    br_corner = _smoothstep(0.68, 0.92, xn) * _smoothstep(0.66, 0.92, yn) * 0.96

    scrim_alpha_small = np.clip(
        np.maximum.reduce([right_scrim, text_cushion, top_nd, br_corner])
        + bottom_vignette * 0.45
        + left_edge * 0.35,
        0.0,
        0.96,
    )
    # Deep obsidian-indigo scrim color derived from canonical DARK_INDIGO (#12002B)
    bg_rgb = np.array(hex_to_rgb(bg_hex), dtype=np.float32)  # (18, 0, 43)
    scrim_rgb = np.array(
        [bg_rgb[0] * 0.82, bg_rgb[1] + 1.5, bg_rgb[2] * 0.80], dtype=np.float32
    )  # deep obsidian-indigo (~#0F0222)

    scrim_alpha = np.asarray(
        Image.fromarray((scrim_alpha_small * 255.0).astype(np.uint8), mode="L").resize(
            (width, height), resample=Image.Resampling.BILINEAR
        ),
        dtype=np.float32,
    )[:, :, None] / 255.0

    lift_full = np.asarray(
        Image.fromarray((np.clip(focal_lift * 4.0, 0.0, 1.0) * 255.0).astype(np.uint8), mode="L").resize(
            (width, height), resample=Image.Resampling.BILINEAR
        ),
        dtype=np.float32,
    )[:, :, None] / (255.0 * 4.0)

    top_band_full = np.asarray(
        Image.fromarray(((1.0 - _smoothstep(0.0, 0.14, yn)) * 255.0).astype(np.uint8), mode="L").resize(
            (width, height), resample=Image.Resampling.BILINEAR
        ),
        dtype=np.float32,
    )[:, :, None] / 255.0

    # Composite chiaroscuro lift + smooth editorial scrim + seamless top twilight #12002B cinema ND
    lit = np.clip(photo_dof * (1.0 + lift_full), 0.0, 255.0)
    blended = lit * (1.0 - scrim_alpha) + scrim_rgb[None, None, :] * scrim_alpha
    blended = blended * (1.0 - top_band_full * 0.85) + bg_rgb[None, None, :] * (top_band_full * 0.85)

    # Subtle 35mm fine film grain (prevents 8-bit gradient banding, deterministic seed)
    rng = np.random.default_rng(42)
    grain_small = rng.normal(0.0, 1.6, size=(gh, gw, 1)).astype(np.float32)
    grain_u8 = np.clip(128.0 + grain_small * 12.0, 0.0, 255.0).astype(np.uint8)[:, :, 0]
    grain = (
        np.asarray(
            Image.fromarray(grain_u8, mode="L").resize((width, height), resample=Image.Resampling.BILINEAR),
            dtype=np.float32,
        )[:, :, None]
        - 128.0
    ) / 12.0

    final_arr = np.clip(blended + grain, 0.0, 255.0).astype(np.uint8)
    canvas = Image.fromarray(final_arr, mode="RGB").convert("RGBA")
    return canvas, "photographic_scrim", _to_portable_path(photo_path)


# ---------------------------------------------------------------------------
# Museum-Grade Seamless Ministry Emblem Integration (Zero White Sticker)
# ---------------------------------------------------------------------------
def _load_matted_official_emblem(
    emblem_path: Path,
    max_w: int = 188,
    max_h: int = 216,
) -> Image.Image | None:
    """Load official MoDEG emblem, cleanly alpha-matte out its white background, and lift
    dark strokes for crisp luxury legibility on a dark obsidian-glass crest (zero white box)."""
    if not emblem_path.is_file():
        return None
    try:
        with Image.open(emblem_path) as raw:
            im = raw.convert("RGB")
        arr = np.asarray(im, dtype=np.float32)

        # Auto-trim pure white outer margin
        non_white = (arr[:, :, 0] < 242) | (arr[:, :, 1] < 242) | (arr[:, :, 2] < 242)
        ys, xs = np.where(non_white)
        if xs.size > 0 and ys.size > 0:
            im = im.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))

        scale = min(max_w / max(1, im.width), max_h / max(1, im.height))
        new_w = max(1, int(round(im.width * scale)))
        new_h = max(1, int(round(im.height * scale)))
        im = im.resize((new_w, new_h), resample=Image.Resampling.LANCZOS)

        rgb = np.asarray(im, dtype=np.float32)
        r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]

        # Smooth alpha key from distance to white (255, 255, 255)
        dist_white = np.sqrt((255.0 - r) ** 2 + (255.0 - g) ** 2 + (255.0 - b) ** 2)
        alpha = np.clip((dist_white - 26.0) / 110.0, 0.0, 1.0)

        # Lift dark strokes for dark obsidian-glass ground while preserving official colors:
        # - Near-black neutral strokes ("M O D E G") -> crisp warm ivory (#F4F1EA)
        # - Royal blue circuit lines -> luminous editorial cobalt-silver (#7CB3FF)
        # - Official crimson ("وزارة الاقتصاد") -> luminous ruby (#F26D6D)
        # - Official emerald ("الرقمي والحوكمة") -> luminous jade (#4AD68A)
        cmax = np.maximum(np.maximum(r, g), b)
        cmin = np.minimum(np.minimum(r, g), b)
        sat = (cmax - cmin) / np.maximum(1.0, cmax)

        out_r = r.copy()
        out_g = g.copy()
        out_b = b.copy()

        # Neutral dark lettering (M O D E G)
        is_neutral_dark = (sat < 0.22) & (cmax < 150.0)
        out_r = np.where(is_neutral_dark, 245.0, out_r)
        out_g = np.where(is_neutral_dark, 241.0, out_g)
        out_b = np.where(is_neutral_dark, 232.0, out_b)

        # Colored strokes: gently brighten and warm-balance for dark glass contrast
        is_colored = ~is_neutral_dark
        is_blue = is_colored & (b > r + 25.0) & (b > g + 15.0)
        is_red = is_colored & (r > g + 25.0) & (r > b + 25.0)
        is_green = is_colored & (g > r + 15.0) & (g >= b)

        out_r = np.where(is_blue, np.clip(r * 1.65 + 75.0, 0, 255), out_r)
        out_g = np.where(is_blue, np.clip(g * 1.65 + 95.0, 0, 255), out_g)
        out_b = np.where(is_blue, np.clip(b * 1.35 + 85.0, 0, 255), out_b)

        out_r = np.where(is_red, np.clip(r * 1.35 + 55.0, 0, 255), out_r)
        out_g = np.where(is_red, np.clip(g * 1.45 + 58.0, 0, 255), out_g)
        out_b = np.where(is_red, np.clip(b * 1.45 + 58.0, 0, 255), out_b)

        out_r = np.where(is_green, np.clip(r * 1.40 + 48.0, 0, 255), out_r)
        out_g = np.where(is_green, np.clip(g * 1.55 + 72.0, 0, 255), out_g)
        out_b = np.where(is_green, np.clip(b * 1.40 + 55.0, 0, 255), out_b)

        rgba = np.stack(
            [
                np.clip(out_r, 0, 255),
                np.clip(out_g, 0, 255),
                np.clip(out_b, 0, 255),
                np.clip(alpha * 255.0, 0, 255),
            ],
            axis=-1,
        ).astype(np.uint8)
        return Image.fromarray(rgba, mode="RGBA")
    except Exception:
        return None


def _draw_ministry_emblem_crest(
    canvas: Image.Image,
    right_x: int,
    top_y: int,
) -> tuple[str | None, tuple[int, int, int, int] | None]:
    """Composite the official MoDEG emblem as a restrained obsidian-glass & hairline-gold crest.

    Right-aligned above the Arabic display headline so the entire left photographic hero
    remains 100% pure and unobstructed (ZERO jarring white rounded-square sticker).
    """
    emblem = _load_matted_official_emblem(OFFICIAL_MODEG_EMBLEM, max_w=192, max_h=220)
    if emblem is None:
        return None, None

    card_w = 258
    card_h = 284
    radius = 36
    pad = 40
    layer_w = card_w + pad * 2
    layer_h = card_h + pad * 2
    crest = Image.new("RGBA", (layer_w, layer_h), (0, 0, 0, 0))

    # Soft ambient cinematic drop shadow
    shadow = Image.new("RGBA", (layer_w, layer_h), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        (pad + 4, pad + 12, pad + card_w + 4, pad + card_h + 12),
        radius=radius,
        fill=(4, 1, 14, 170),
    )
    crest = Image.alpha_composite(crest, _fast_blur(shadow, radius=18))

    # Smoked obsidian frosted-glass architectural crest + whisper-thin brushed gold hairline
    cd = ImageDraw.Draw(crest)
    cd.rounded_rectangle(
        (pad, pad, pad + card_w, pad + card_h),
        radius=radius,
        fill=(14, 7, 30, 178),
        outline=(*hex_to_rgb(GOLD), 145),
        width=3,
    )
    # Subtle inner specular rim
    cd.rounded_rectangle(
        (pad + 5, pad + 5, pad + card_w - 5, pad + card_h - 5),
        radius=max(10, radius - 5),
        outline=(255, 255, 255, 26),
        width=1,
    )

    ex = pad + (card_w - emblem.width) // 2
    ey = pad + (card_h - emblem.height) // 2
    crest.alpha_composite(emblem, (ex, ey))

    paste_x = right_x - card_w - pad
    paste_y = top_y - pad
    canvas.alpha_composite(crest, (paste_x, paste_y))
    crest_box = (right_x - card_w, top_y, right_x, top_y + card_h)
    return _to_portable_path(OFFICIAL_MODEG_EMBLEM), crest_box


# ---------------------------------------------------------------------------
# Mobile-First Arabic Display Typography Helpers
# ---------------------------------------------------------------------------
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
    """Draw crisp RTL Arabic display text right-aligned at (right_x, top_y) with soft cinema shadow."""
    probe = ImageDraw.Draw(canvas)
    rel = probe.textbbox((0, 0), text, font=font, direction="rtl", language="ar")
    tw = rel[2] - rel[0]
    x = right_x - tw - rel[0]
    y = top_y - rel[1]
    abs_bbox = (int(x + rel[0]), int(y + rel[1]), int(x + rel[2]), int(y + rel[3]))

    # Soft, diffused cinematic shadow (never harsh outline or fake neon glow)
    pad = 72
    sx0 = max(0, abs_bbox[0] - pad)
    sy0 = max(0, abs_bbox[1] - pad)
    sx1 = min(canvas.width, abs_bbox[2] + pad + 18)
    sy1 = min(canvas.height, abs_bbox[3] + pad + 28)
    sw, sh = max(1, sx1 - sx0), max(1, sy1 - sy0)

    shadow = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.text(
        (x - sx0 + 6, y - sy0 + 18),
        text,
        font=font,
        fill=(4, 1, 14, 195),
        direction="rtl",
        language="ar",
    )
    shadow = _fast_blur(shadow, radius=24)
    canvas.alpha_composite(shadow, (sx0, sy0))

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
    """Generate a deterministic 4K 16:9 cinematic editorial documentary cover and verify WCAG."""
    _require_render_deps()
    spec.validate()
    font_path = resolve_noto_kufi_bold()

    q1 = normalize_arabic_thumbnail_text(spec.question_primary)
    q2 = normalize_arabic_thumbnail_text(spec.question_secondary)
    q1_draw = _prepare_pil_kufi_render_text(q1)
    q2_draw = _prepare_pil_kufi_render_text(q2)

    canvas, backdrop_mode, backdrop_source_rel = _build_editorial_backdrop(
        spec.width,
        spec.height,
        spec.bg_color,
        hero_style=spec.hero_style,
        backdrop_image_path=spec.backdrop_image_path,
    )

    # Snapshot rendered photographic backdrop BEFORE drawing text so WCAG contrast is exact
    bg_snapshot = canvas.convert("RGB")
    probe_draw = ImageDraw.Draw(canvas)

    right_edge_x = SAFE_BOX[2]  # 3456 (10% right margin)
    text_max_width = 1820       # Crisp right-half RTL column (leaves >= 45% pure left photographic hero)

    # Size display typography boldly for instant 320x180 mobile feed impact
    q1_start = 272 if count_cover_words(q1) <= 2 else 236
    q2_start = 236 if count_cover_words(q2) <= 3 else 214
    font_q1, bbox_q1 = _fit_arabic_font(
        probe_draw, q1_draw, font_path, start_size=q1_start, min_size=128, max_width=text_max_width
    )
    font_q2, bbox_q2 = _fit_arabic_font(
        probe_draw, q2_draw, font_path, start_size=q2_start, min_size=120, max_width=text_max_width
    )

    h1 = bbox_q1[3] - bbox_q1[1]
    h2 = bbox_q2[3] - bbox_q2[1]
    gap_crest_to_text = 88
    crest_h = 284
    gap_lines = 74

    total_lockup_h = crest_h + gap_crest_to_text + h1 + gap_lines + h2
    lockup_top = max(SAFE_BOX[1] + 24, int((spec.height - total_lockup_h) / 2) - 44)

    # 1. Seamless obsidian-glass Ministry crest right-aligned at top of editorial lockup
    emblem_rel, _ = _draw_ministry_emblem_crest(canvas, right_edge_x, lockup_top)

    # 2. Ultra-bold two-line Arabic display typography (ZERO divider lines between lines)
    rendered_boxes: dict[str, tuple[int, int, int, int]] = {}
    contrast_report: dict[str, float] = {}

    q1_top = lockup_top + crest_h + gap_crest_to_text
    q1_box = _draw_rtl_text_with_shadow(canvas, q1_draw, right_edge_x, q1_top, font_q1, spec.primary_color)
    rendered_boxes["question_primary"] = q1_box
    contrast_report["question_primary"] = round(
        measure_region_contrast(bg_snapshot, q1_box, spec.primary_color), 2
    )

    q2_top = q1_box[3] + gap_lines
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

    canonical_style = _canonical_hero_style(spec.hero_style)
    metadata = {
        "variant_id": spec.variant_id,
        "hero_style": canonical_style,
        "hero_render_mode": HERO_RENDER_MODE,
        "hero_embedded_text": False,
        "backdrop_mode": backdrop_mode,
        "backdrop_source": backdrop_source_rel,
        "emblem_style": EMBLEM_STYLE,
        "divider_lines": 0,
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
        "headline_word_counts": {
            "question_primary": count_cover_words(q1),
            "question_secondary": count_cover_words(q2),
            "total": count_cover_words(q1) + count_cover_words(q2),
        },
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
    """Generate multi-variant A/B/C 4K documentary covers and write a unified A/B manifest."""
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
        description="Generate cinematic editorial 4K 16:9 (3840x2160) Arabic documentary thumbnails."
    )
    parser.add_argument(
        "--ab-variants",
        action="store_true",
        help="Generate all default A/B/C 4K variants and update dist/thumbnails/manifest.json.",
    )
    parser.add_argument("--variant-id", default="variant_a", help="Variant identifier.")
    parser.add_argument(
        "--hero-style",
        default="editorial_skyline",
        choices=VALID_HERO_STYLES,
        help="Editorial photographic composition preset.",
    )
    parser.add_argument("--primary", default="تخلصك من الورق؟", help="Primary emotional Arabic headline (<= 4 words).")
    parser.add_argument("--secondary", default="لو ضرائب عالتوصيل؟", help="Secondary tension Arabic line (<= 4 words).")
    parser.add_argument("--backdrop", default=None, help="Optional explicit 4K photographic backdrop image path.")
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
            backdrop_image_path=args.backdrop,
            output_path=Path(args.output),
            manifest_path=Path(args.manifest) if args.manifest else None,
            include_logo=False,
        )
        meta = generate_thumbnail(spec)
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
