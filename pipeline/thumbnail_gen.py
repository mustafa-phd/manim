#!/usr/bin/env python3
"""MoDEG Indigo Identity 4K 16:9 (3840x2160) Arabic Cover & Thumbnail Generator.

Owner-mandated visual specification modeled directly on `assets/emblems/modeg-bg.png`
in deep platform indigo (`#12002B`):
- Platform profiles: `youtube-4k` (3840x2160), `facebook-1080p` (1920x1080), and
  future-only `vertical-9x16` (1080x1920 — strictly disabled for `iraq-digital-govt`).
- Deep platform indigo (`#12002B`) ground with subtle, understated architectural Ishtar Gate
  relief texture from `assets/emblems/modeg-bg.png` (or `assets/cover_plates/ishtar_gate_relief_4k.jpg`)
  softly blended at low opacity on the left side.
- Official Ministry of Digital Economy & Governance emblem (`assets/emblems/modeg-icon.jpg`)
  placed on the right side inside a clean, crisp pure-white square (`#FFFFFF`, zero inversion
  or darkening), generously proportioned and cleanly clear of the bottom-right YouTube timestamp
  exclusion zone.
- Sleek, ultra-clean thin Iraqi tricolor accent strip (black / green / red, matching `modeg-bg.png`)
  along the very bottom edge, outside the 10% safe zone.
- Strictly NO channel logo: forbids `assets/brand/logo_nobg.svg`, `logo_nobg.png`, `logo_final.svg`,
  or any logo compositing.
- Bold, mobile-first Arabic RTL display typography (`Noto Kufi Arabic Bold` via Pillow RAQM /
  HarfBuzz + FriBidi — zero fallback) with `<= 4` words per line (`<= 7` total cover words).
- Programmatic WCAG 2.2 AA/AAA contrast verified at pixel level using canonical `theme.py` helpers.
- 10% safe margins (80% content zone) and bottom-right YouTube timestamp exclusion zone kept dark.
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
DEFAULT_FACEBOOK_OUTPUT_PNG = DEFAULT_OUTPUT_DIR / "iraq_trillion_facebook_1080p.png"
DEFAULT_FACEBOOK_COVER_PNG = REPO_ROOT / "videos" / "iraq-digital-govt" / "cover_facebook_1080p.png"
DEFAULT_MANIFEST_JSON = DEFAULT_OUTPUT_DIR / "manifest.json"

THUMB_WIDTH = 3840
THUMB_HEIGHT = 2160
FACEBOOK_THUMB_WIDTH = 1920
FACEBOOK_THUMB_HEIGHT = 1080
VERTICAL_COVER_WIDTH = 1080
VERTICAL_COVER_HEIGHT = 1920

DEFAULT_COVER_PROFILE = "youtube-4k"
COVER_PROFILES: dict[str, dict[str, object]] = {
    "youtube-4k": {
        "name": "youtube-4k",
        "platform": "youtube",
        "width": THUMB_WIDTH,
        "height": THUMB_HEIGHT,
        "aspect_ratio": "16:9",
        "orientation": "landscape",
        "future_episodes_only": False,
        "enabled_for_current_episode": True,
    },
    "facebook-1080p": {
        "name": "facebook-1080p",
        "platform": "facebook",
        "width": FACEBOOK_THUMB_WIDTH,
        "height": FACEBOOK_THUMB_HEIGHT,
        "aspect_ratio": "16:9",
        "orientation": "landscape",
        "future_episodes_only": False,
        "enabled_for_current_episode": True,
    },
    "vertical-9x16": {
        "name": "vertical-9x16",
        "platform": "vertical",
        "width": VERTICAL_COVER_WIDTH,
        "height": VERTICAL_COVER_HEIGHT,
        "aspect_ratio": "9:16",
        "orientation": "portrait",
        "future_episodes_only": True,
        "enabled_for_current_episode": False,
    },
}


def get_cover_profile(profile_name: str = DEFAULT_COVER_PROFILE) -> dict[str, object]:
    """Return a copy of the canonical cover profile metadata."""
    if profile_name not in COVER_PROFILES:
        raise ValueError(
            f"Unknown cover profile {profile_name!r}; expected one of {tuple(COVER_PROFILES.keys())}."
        )
    return dict(COVER_PROFILES[profile_name])


def compute_safe_box(
    width: int,
    height: int,
    profile: str = DEFAULT_COVER_PROFILE,
) -> tuple[int, int, int, int]:
    """Compute safe content box for 16:9 (10% margins) or 9:16 (top 15%, bottom 35%, sides 10%)."""
    if profile == "vertical-9x16" or height > width:
        mx = int(width * 0.10)
        top = int(height * 0.15)
        bottom = height - int(height * 0.35)
        return (mx, top, width - mx, bottom)
    mx = int(width * 0.10)
    my = int(height * 0.10)
    return (mx, my, width - mx, height - my)


def compute_timestamp_exclusion_box(
    width: int,
    height: int,
    profile: str = DEFAULT_COVER_PROFILE,
) -> tuple[int, int, int, int]:
    """Compute platform UI / timestamp exclusion box scaled to target resolution."""
    if profile == "vertical-9x16" or height > width:
        return (0, height - int(height * 0.35), width, height)
    tx0 = int(round(width * (3120.0 / THUMB_WIDTH)))
    ty0 = int(round(height * (1760.0 / THUMB_HEIGHT)))
    return (tx0, ty0, width, height)


PNG_COMPRESS_LEVEL = 1
FAST_BLUR_DOWNSCALE = 4

DARK_INDIGO = _ROOT_C.BG
INDIGO = _ROOT_C.INDIGO
GOLD = _ROOT_C.GOLD
GREEN = _ROOT_C.GOOD
BLUE = _ROOT_C.ACCENT
CORAL = _ROOT_C.CORAL
CREAM = _ROOT_C.CREAM
WHITE = _ROOT_C.TEXT
PURE_WHITE = _ROOT_C.TEXT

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

HERO_RENDER_MODE = "modeg_indigo_identity"
EMBLEM_STYLE = "clean_white_square"
BACKDROP_MODE = "indigo_ishtar_relief"
VALID_HERO_STYLES = (
    "modeg_indigo_ishtar",
    "modeg_indigo_relief_4k",
    "modeg_indigo_gold",
    # Backward-compatible CLI aliases mapped to the MoDEG Indigo Identity presets
    "editorial_skyline",
    "editorial_orbital",
    "editorial_heritage",
    "medallion",
    "stat_gauge",
    "comparison_bars",
)
_HERO_STYLE_ALIASES: dict[str, str] = {
    "editorial_skyline": "modeg_indigo_ishtar",
    "editorial_orbital": "modeg_indigo_relief_4k",
    "editorial_heritage": "modeg_indigo_gold",
    "medallion": "modeg_indigo_ishtar",
    "stat_gauge": "modeg_indigo_relief_4k",
    "comparison_bars": "modeg_indigo_gold",
}
_HERO_DEFAULT_PLATES: dict[str, Path] = {
    "modeg_indigo_ishtar": OFFICIAL_MODEG_BANNER,
    "modeg_indigo_relief_4k": DEFAULT_PLATE_HERITAGE,
    "modeg_indigo_gold": OFFICIAL_MODEG_BANNER,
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
    """Parameterized specification for a cinematic editorial documentary cover.

    Supports platform profiles:
    - `youtube-4k` (3840x2160, 16:9 — primary YouTube cover)
    - `facebook-1080p` (1920x1080, 16:9 — Facebook cover)
    - `vertical-9x16` (1080x1920, 9:16 — future episodes only; disabled for `iraq-digital-govt`)
    """

    variant_id: str = "variant_a"
    hero_style: str = "modeg_indigo_ishtar"
    question_primary: str = "تخلصك من الورق؟"
    question_secondary: str = "لو ضرائب عالتوصيل؟"
    output_path: Path = DEFAULT_OUTPUT_PNG
    manifest_path: Path | None = DEFAULT_MANIFEST_JSON
    profile: str = DEFAULT_COVER_PROFILE
    width: int | None = None
    height: int | None = None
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

    def __post_init__(self) -> None:
        prof = COVER_PROFILES.get(self.profile)
        default_w = int(prof["width"]) if prof is not None else THUMB_WIDTH
        default_h = int(prof["height"]) if prof is not None else THUMB_HEIGHT
        if self.width is None:
            object.__setattr__(self, "width", default_w)
        if self.height is None:
            object.__setattr__(self, "height", default_h)

    def validate(self) -> None:
        if self.include_logo:
            raise ValueError(
                "Channel logo is strictly forbidden on thumbnails (shuhra rule: no logo on thumbnail)."
            )
        if self.profile not in COVER_PROFILES:
            raise ValueError(
                f"Invalid cover profile {self.profile!r}; expected one of {tuple(COVER_PROFILES.keys())}."
            )
        prof = COVER_PROFILES[self.profile]
        expected_w = int(prof["width"])
        expected_h = int(prof["height"])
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
        if self.width != expected_w or self.height != expected_h:
            raise ValueError(
                f"Cover profile {self.profile!r} requires exact resolution {expected_w}x{expected_h}, "
                f"got {self.width}x{self.height}."
            )
        if self.profile == "vertical-9x16":
            out_resolved = Path(self.output_path).resolve()
            forbidden_dirs = (
                (REPO_ROOT / "dist").resolve(),
                (REPO_ROOT / "videos" / "iraq-digital-govt").resolve(),
            )
            for fdir in forbidden_dirs:
                if out_resolved == fdir or fdir in out_resolved.parents:
                    raise ValueError(
                        "Cover profile 'vertical-9x16' is for future episodes only and is strictly "
                        f"disabled for iraq-digital-govt / dist/: {self.output_path}"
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
    """Return 3 distinct MoDEG Indigo Identity 4K A/B/C thumbnail specs."""
    out_dir = Path(output_dir)
    return (
        ThumbnailSpec(
            variant_id="variant_a",
            hero_style="modeg_indigo_ishtar",
            question_primary="تخلصك من الورق؟",
            question_secondary="لو ضرائب عالتوصيل؟",
            primary_color=PURE_WHITE,
            secondary_color=GOLD,
            accent_color=GOLD,
            backdrop_image_path=_to_portable_path(OFFICIAL_MODEG_BANNER),
            output_path=out_dir / "iraq_trillion_4k_variant_a.png",
            manifest_path=None,
            include_logo=False,
        ),
        ThumbnailSpec(
            variant_id="variant_b",
            hero_style="modeg_indigo_relief_4k",
            question_primary=f"{CASH_OUTSIDE_BANKS_AR} كاش خارج المصارف؟",
            question_secondary="منو يدفع الفاتورة؟",
            hero_metric_text=CASH_OUTSIDE_BANKS_AR,
            primary_color=GOLD,
            secondary_color=PURE_WHITE,
            accent_color=GOLD,
            backdrop_image_path=_to_portable_path(DEFAULT_PLATE_HERITAGE),
            output_path=out_dir / "iraq_trillion_4k_variant_b.png",
            manifest_path=None,
            include_logo=False,
        ),
        ThumbnailSpec(
            variant_id="variant_c",
            hero_style="modeg_indigo_gold",
            question_primary=f"{ECOMMERCE_SALES_AR}؟",
            question_secondary=f"لو {PROFIT_TAX_RANGE_AR} بس؟",
            hero_metric_text=ECOMMERCE_SALES_AR,
            primary_color=GOLD,
            secondary_color=PURE_WHITE,
            accent_color=GOLD,
            backdrop_image_path=_to_portable_path(OFFICIAL_MODEG_BANNER),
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
    hero_style: str = "modeg_indigo_ishtar",
) -> Path:
    """Resolve the Ishtar Gate architectural relief source on disk."""
    if backdrop_image_path:
        cand = Path(backdrop_image_path)
        if not cand.is_absolute():
            cand = REPO_ROOT / cand
        if cand.is_file():
            return cand
        raise FileNotFoundError(f"Explicit backdrop_image_path not found: {cand}")

    canonical = _canonical_hero_style(hero_style)
    default_plate = _HERO_DEFAULT_PLATES.get(canonical, OFFICIAL_MODEG_BANNER)
    if default_plate.is_file():
        return default_plate
    if DEFAULT_PLATE_HERITAGE.is_file():
        return DEFAULT_PLATE_HERITAGE
    raise FileNotFoundError(
        f"Ishtar Gate relief source missing at {default_plate} and {DEFAULT_PLATE_HERITAGE}."
    )


def _extract_ishtar_relief_field(
    source_path: Path,
    target_w: int,
    target_h: int,
) -> np.ndarray:
    """Extract normalized [0, 1] architectural Ishtar Gate relief intensity for blending on indigo."""
    with Image.open(source_path) as raw:
        im = raw.convert("RGB")

    is_modeg_banner = source_path.resolve() == OFFICIAL_MODEG_BANNER.resolve()
    if is_modeg_banner:
        # Crop strictly the 100% text-free left Ishtar Gate bull & Sirrush relief column
        # (blue headline/subtitle text in modeg-bg.png begins at x=270, tricolor strip at y=614)
        bw, bh = im.size
        crop_x1 = min(bw, int(round(bw * (266.0 / 1640.0))))
        crop_y1 = min(bh, int(round(bh * (610.0 / 624.0))))
        im = im.crop((0, 0, crop_x1, crop_y1))
        gray = im.convert("L").resize((target_w, target_h), resample=Image.Resampling.LANCZOS)
        arr = np.asarray(gray, dtype=np.float32) / 255.0
        # In modeg-bg.png, the raised Ishtar Gate bull/Sirrush contours are bright highlights
        # against shaded grey masonry, so stretching (arr - p_lo) / span makes the architectural
        # relief emerge as subtle luminous stonework on deep #12002B indigo.
        p_lo, p_hi = float(np.percentile(arr, 6)), float(np.percentile(arr, 97))
        span = max(0.05, p_hi - p_lo)
        relief = np.clip((arr - p_lo) / span, 0.0, 1.0)
        return relief ** 1.15

    # Native 4K Ishtar Gate relief photo (or custom architectural plate): cover-crop to target zone
    iw, ih = im.size
    target_aspect = target_w / float(max(1, target_h))
    cur_aspect = iw / float(max(1, ih))
    if cur_aspect > target_aspect:
        new_w = max(1, int(round(ih * target_aspect)))
        im = im.crop((0, 0, new_w, ih))
    elif cur_aspect < target_aspect:
        new_h = max(1, int(round(iw / target_aspect)))
        y0 = max(0, (ih - new_h) // 2)
        im = im.crop((0, y0, iw, min(ih, y0 + new_h)))
    gray = im.convert("L").resize((target_w, target_h), resample=Image.Resampling.LANCZOS)
    arr = np.asarray(gray, dtype=np.float32) / 255.0
    p_lo, p_hi = float(np.percentile(arr, 5)), float(np.percentile(arr, 95))
    span = max(0.08, p_hi - p_lo)
    relief = np.clip((arr - p_lo) / span, 0.0, 1.0)
    return relief ** 1.05


def _build_editorial_backdrop(
    width: int,
    height: int,
    bg_hex: str,
    hero_style: str = "modeg_indigo_ishtar",
    backdrop_image_path: str | None = None,
    orientation: str = "landscape",
) -> tuple[Image.Image, str, str]:
    """Render deep platform indigo (`#12002B`) with subtle architectural Ishtar Gate relief
    on the left side (modeled directly on `assets/emblems/modeg-bg.png`) and an ultra-clean
    thin Iraqi tricolor accent strip along the very bottom edge.
    """
    canonical = _canonical_hero_style(hero_style)
    source_path = _resolve_backdrop_photo_path(backdrop_image_path, hero_style=canonical)
    is_portrait = orientation == "portrait" or height > width

    bg_rgb = np.array(hex_to_rgb(bg_hex), dtype=np.float32)  # (18, 0, 43) -> #12002B
    # Soft architectural relief highlight tint (refined lavender-indigo harmonizing with #12002B)
    relief_tint = np.array([148.0, 124.0, 198.0], dtype=np.float32)

    canvas_arr = np.broadcast_to(bg_rgb[None, None, :], (height, width, 3)).copy()

    def _smoothstep(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
        t = np.clip((x - edge0) / max(1e-5, edge1 - edge0), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

    if is_portrait:
        # Portrait 9:16 (future episodes only): subtle Ishtar relief across upper 46% fading into #12002B
        relief_h = int(round(height * 0.48))
        relief = _extract_ishtar_relief_field(source_path, width, relief_h)
        yn = np.linspace(0.0, 1.0, relief_h, dtype=np.float32)[:, None]
        fade_y = 1.0 - _smoothstep(0.45, 1.0, yn)
        alpha = np.clip(relief * fade_y * 0.24, 0.0, 0.26)[:, :, None]
        canvas_arr[:relief_h, :, :] = (
            canvas_arr[:relief_h, :, :] * (1.0 - alpha) + relief_tint[None, None, :] * alpha
        )
    else:
        # Landscape 16:9: mirror modeg-bg.png's understated left architectural Ishtar Gate relief
        # occupying the left ~38% of the frame and feathering seamlessly into pure #12002B indigo
        relief_w = int(round(width * 0.40))
        relief = _extract_ishtar_relief_field(source_path, relief_w, height)
        xn = np.linspace(0.0, 1.0, relief_w, dtype=np.float32)[None, :]
        # Smooth horizontal fade-out so relief dissolves effortlessly before the headline
        fade_x = 1.0 - _smoothstep(0.32, 0.98, xn)
        # Subtle radial breathing toward top/bottom edges
        yn = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None]
        fade_v = 0.88 + 0.12 * (1.0 - np.abs(yn - 0.5) * 2.0)
        peak_opacity = 0.22 if source_path.resolve() == OFFICIAL_MODEG_BANNER.resolve() else 0.19
        alpha = np.clip(relief * fade_x * fade_v * peak_opacity, 0.0, 0.28)[:, :, None]
        canvas_arr[:, :relief_w, :] = (
            canvas_arr[:, :relief_w, :] * (1.0 - alpha) + relief_tint[None, None, :] * alpha
        )

    # Subtle radial indigo depth glow behind headline zone (keeps #12002B pure & prevents banding)
    gw, gh = max(64, width // 8), max(64, height // 8)
    rng = np.random.default_rng(42)
    grain_small = rng.normal(0.0, 0.85, size=(gh, gw)).astype(np.float32)
    grain_u8 = np.clip(128.0 + grain_small * 16.0, 0.0, 255.0).astype(np.uint8)
    grain = (
        np.asarray(
            Image.fromarray(grain_u8, mode="L").resize((width, height), resample=Image.Resampling.BILINEAR),
            dtype=np.float32,
        )[:, :, None]
        - 128.0
    ) / 16.0

    final_arr = np.clip(canvas_arr + grain, 0.0, 255.0).astype(np.uint8)
    canvas = Image.fromarray(final_arr, mode="RGB").convert("RGBA")

    # Sleek, ultra-clean thin Iraqi tricolor accent strip along the very bottom edge (matching modeg-bg.png)
    # Kept thin (~0.8% height, 18px at 4K / 9px at 1080p) so safe margins & bottom-right timestamp stay untouched.
    strip_h = max(6, int(round(height * (18.0 / THUMB_HEIGHT))))
    draw = ImageDraw.Draw(canvas)
    third = width // 3
    y0_strip = height - strip_h
    draw.rectangle((0, y0_strip, third, height), fill=(10, 10, 14, 255))
    draw.rectangle((third, y0_strip, third * 2, height), fill=(0, 122, 61, 255))
    draw.rectangle((third * 2, y0_strip, width, height), fill=(206, 17, 38, 255))

    return canvas, BACKDROP_MODE, _to_portable_path(source_path)


# ---------------------------------------------------------------------------
# Clean White Square Ministry Emblem (Authentic MoDEG Identity)
# ---------------------------------------------------------------------------
def _draw_ministry_emblem_square(
    canvas: Image.Image,
    x0: int,
    y0: int,
    square_size: int,
    scale: float = 1.0,
) -> tuple[str | None, tuple[int, int, int, int] | None]:
    """Place the official MoDEG emblem (`assets/emblems/modeg-icon.jpg`) inside a clean,
    crisp pure-white square (`#FFFFFF`) preserving its authentic blue circuit lines,
    red/green Arabic ministry title, and black `M O D E G` lettering without inversion."""
    if not OFFICIAL_MODEG_EMBLEM.is_file():
        return None, None

    with Image.open(OFFICIAL_MODEG_EMBLEM) as raw:
        emblem_rgb = raw.convert("RGB")

    # Auto-trim excessive outer white margin while keeping balanced breathing room inside the white square
    arr = np.asarray(emblem_rgb, dtype=np.uint8)
    non_white = (arr[:, :, 0] < 245) | (arr[:, :, 1] < 245) | (arr[:, :, 2] < 245)
    ys, xs = np.where(non_white)
    if xs.size > 0 and ys.size > 0:
        emblem_rgb = emblem_rgb.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))

    # Crisp pure-white square (#FFFFFF) with subtle soft ambient shadow on the #12002B ground
    pad = max(16, int(round(56 * scale)))
    layer_dim = square_size + pad * 2
    layer = Image.new("RGBA", (layer_dim, layer_dim), (0, 0, 0, 0))

    shadow = Image.new("RGBA", (layer_dim, layer_dim), (0, 0, 0, 0))
    sh_dx = max(2, int(round(6 * scale)))
    sh_dy = max(4, int(round(18 * scale)))
    ImageDraw.Draw(shadow).rectangle(
        (pad + sh_dx, pad + sh_dy, pad + square_size + sh_dx, pad + square_size + sh_dy),
        fill=(4, 0, 12, 165),
    )
    layer = Image.alpha_composite(layer, _fast_blur(shadow, radius=max(6.0, 26.0 * scale)))

    # Pure crisp #FFFFFF white square (sharp architectural corners matching official MoDEG identity)
    ld = ImageDraw.Draw(layer)
    ld.rectangle(
        (pad, pad, pad + square_size, pad + square_size),
        fill=(255, 255, 255, 255),
    )

    # Fit authentic MoDEG artwork cleanly inside the white square with generous ~11% internal padding
    inner_max = int(round(square_size * 0.78))
    fit_scale = min(inner_max / max(1, emblem_rgb.width), inner_max / max(1, emblem_rgb.height))
    ew = max(1, int(round(emblem_rgb.width * fit_scale)))
    eh = max(1, int(round(emblem_rgb.height * fit_scale)))
    emblem_resized = emblem_rgb.resize((ew, eh), resample=Image.Resampling.LANCZOS).convert("RGBA")

    ex = pad + (square_size - ew) // 2
    ey = pad + (square_size - eh) // 2
    layer.alpha_composite(emblem_resized, (ex, ey))

    canvas.alpha_composite(layer, (x0 - pad, y0 - pad))
    return _to_portable_path(OFFICIAL_MODEG_EMBLEM), (x0, y0, x0 + square_size, y0 + square_size)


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
    scale: float = 1.0,
) -> tuple[int, int, int, int]:
    """Draw crisp RTL Arabic display text right-aligned at (right_x, top_y) with soft cinema shadow."""
    probe = ImageDraw.Draw(canvas)
    rel = probe.textbbox((0, 0), text, font=font, direction="rtl", language="ar")
    tw = rel[2] - rel[0]
    x = right_x - tw - rel[0]
    y = top_y - rel[1]
    abs_bbox = (int(x + rel[0]), int(y + rel[1]), int(x + rel[2]), int(y + rel[3]))

    # Soft, diffused cinematic shadow (never harsh outline or fake neon glow)
    pad = max(18, int(round(72 * scale)))
    sh_dx = max(2, int(round(6 * scale)))
    sh_dy = max(4, int(round(18 * scale)))
    sx0 = max(0, abs_bbox[0] - pad)
    sy0 = max(0, abs_bbox[1] - pad)
    sx1 = min(canvas.width, abs_bbox[2] + pad + max(4, int(round(18 * scale))))
    sy1 = min(canvas.height, abs_bbox[3] + pad + max(6, int(round(28 * scale))))
    sw, sh = max(1, sx1 - sx0), max(1, sy1 - sy0)

    shadow = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.text(
        (x - sx0 + sh_dx, y - sy0 + sh_dy),
        text,
        font=font,
        fill=(4, 1, 14, 195),
        direction="rtl",
        language="ar",
    )
    shadow = _fast_blur(shadow, radius=max(5.0, 24.0 * scale))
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
# Main Generator API (Single + Multi-Variant A/B/C + Platform Profiles)
# ---------------------------------------------------------------------------
def generate_thumbnail(spec: ThumbnailSpec) -> dict:
    """Generate a deterministic cinematic editorial documentary cover and verify WCAG."""
    _require_render_deps()
    spec.validate()
    font_path = resolve_noto_kufi_bold()

    prof = COVER_PROFILES[spec.profile]
    width = int(spec.width or prof["width"])
    height = int(spec.height or prof["height"])
    orientation = str(prof["orientation"])
    is_portrait = orientation == "portrait"
    safe_box = compute_safe_box(width, height, profile=spec.profile)
    ts_box = compute_timestamp_exclusion_box(width, height, profile=spec.profile)

    q1 = normalize_arabic_thumbnail_text(spec.question_primary)
    q2 = normalize_arabic_thumbnail_text(spec.question_secondary)
    q1_draw = _prepare_pil_kufi_render_text(q1)
    q2_draw = _prepare_pil_kufi_render_text(q2)

    canvas, backdrop_mode, backdrop_source_rel = _build_editorial_backdrop(
        width,
        height,
        spec.bg_color,
        hero_style=spec.hero_style,
        backdrop_image_path=spec.backdrop_image_path,
        orientation=orientation,
    )

    # Snapshot rendered indigo+relief backdrop BEFORE drawing emblem & text so WCAG contrast is exact
    bg_snapshot = canvas.convert("RGB")
    probe_draw = ImageDraw.Draw(canvas)

    rendered_boxes: dict[str, tuple[int, int, int, int]] = {}
    contrast_report: dict[str, float] = {}

    if is_portrait:
        scale = 0.45
        square_size = 380
        emblem_x0 = (width - square_size) // 2
        emblem_y0 = safe_box[1] + 52
        emblem_rel, emblem_box = _draw_ministry_emblem_square(
            canvas, emblem_x0, emblem_y0, square_size=square_size, scale=scale
        )

        text_right_x = safe_box[2]
        text_max_width = safe_box[2] - safe_box[0]  # 864px on 1080x1920
        q1_start = 112 if count_cover_words(q1) <= 2 else 98
        q2_start = 98 if count_cover_words(q2) <= 3 else 88
        min_q1, min_q2 = 54, 48
        gap_lines = 34

        font_q1, bbox_q1 = _fit_arabic_font(
            probe_draw, q1_draw, font_path, start_size=q1_start, min_size=min_q1, max_width=text_max_width
        )
        font_q2, bbox_q2 = _fit_arabic_font(
            probe_draw, q2_draw, font_path, start_size=q2_start, min_size=min_q2, max_width=text_max_width
        )
        q1_top = emblem_y0 + square_size + 76
    else:
        # Landscape 16:9 modeled directly on modeg-bg.png:
        # - Right side: generous clean white square MoDEG emblem (clear of bottom-right timestamp zone)
        # - Left / Center-Left: bold RTL Arabic display headline right-aligned facing the MoDEG square
        scale = width / float(THUMB_WIDTH)  # 1.0 for 4K, 0.5 for 1080p
        square_size = int(round(1120 * scale))
        emblem_x0 = safe_box[2] - square_size
        # Vertically centered slightly above midline so bottom edge (1580 at 4K) leaves 180px above
        # YouTube's bottom-right timestamp zone (y >= 1760 at 4K).
        emblem_center_y = int(round(1010 * scale))
        emblem_y0 = max(safe_box[1], emblem_center_y - square_size // 2)
        emblem_rel, emblem_box = _draw_ministry_emblem_square(
            canvas, emblem_x0, emblem_y0, square_size=square_size, scale=scale
        )

        gap_text_to_emblem = int(round(156 * scale))
        text_right_x = emblem_x0 - gap_text_to_emblem
        text_max_width = max(int(round(640 * scale)), text_right_x - safe_box[0])
        q1_start = int(round((256 if count_cover_words(q1) <= 2 else 224) * scale))
        q2_start = int(round((224 if count_cover_words(q2) <= 3 else 204) * scale))
        min_q1 = max(48, int(round(124 * scale)))
        min_q2 = max(44, int(round(116 * scale)))
        gap_lines = max(24, int(round(82 * scale)))

        font_q1, bbox_q1 = _fit_arabic_font(
            probe_draw, q1_draw, font_path, start_size=q1_start, min_size=min_q1, max_width=text_max_width
        )
        font_q2, bbox_q2 = _fit_arabic_font(
            probe_draw, q2_draw, font_path, start_size=q2_start, min_size=min_q2, max_width=text_max_width
        )
        h1 = bbox_q1[3] - bbox_q1[1]
        h2 = bbox_q2[3] - bbox_q2[1]
        total_text_h = h1 + gap_lines + h2
        q1_top = max(
            safe_box[1] + int(round(32 * scale)),
            emblem_center_y - total_text_h // 2,
        )

    # Bold two-line Arabic display typography (ZERO divider lines, ZERO boxes/clip-art)
    q1_box = _draw_rtl_text_with_shadow(
        canvas, q1_draw, text_right_x, q1_top, font_q1, spec.primary_color, scale=scale
    )
    rendered_boxes["question_primary"] = q1_box
    contrast_report["question_primary"] = round(
        measure_region_contrast(bg_snapshot, q1_box, spec.primary_color), 2
    )

    q2_top = q1_box[3] + gap_lines
    q2_box = _draw_rtl_text_with_shadow(
        canvas, q2_draw, text_right_x, q2_top, font_q2, spec.secondary_color, scale=scale
    )
    rendered_boxes["question_secondary"] = q2_box
    contrast_report["question_secondary"] = round(
        measure_region_contrast(bg_snapshot, q2_box, spec.secondary_color), 2
    )

    if emblem_box is not None and _boxes_intersect(emblem_box, ts_box):
        raise ValueError(
            f"Ministry emblem white square {emblem_box} invades platform exclusion zone {ts_box}."
        )

    for key, ratio in contrast_report.items():
        if ratio < 4.5:
            raise ValueError(
                f"WCAG 2.2 AA contrast failure on thumbnail region {key!r}: {ratio:.2f}:1 < 4.5:1."
            )

    for key, bx in rendered_boxes.items():
        if bx[0] < safe_box[0] or bx[1] < safe_box[1] or bx[2] > safe_box[2] or bx[3] > safe_box[3]:
            raise ValueError(f"Thumbnail element {key!r} box {bx} exceeds safe zone {safe_box}.")
        if _boxes_intersect(bx, ts_box):
            raise ValueError(
                f"Thumbnail element {key!r} box {bx} invades platform exclusion zone {ts_box}."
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
        "profile": spec.profile,
        "platform": str(prof["platform"]),
        "variant_id": spec.variant_id,
        "hero_style": canonical_style,
        "hero_render_mode": HERO_RENDER_MODE,
        "hero_embedded_text": False,
        "backdrop_mode": backdrop_mode,
        "backdrop_source": backdrop_source_rel,
        "emblem_style": EMBLEM_STYLE,
        "divider_lines": 0,
        "output_path": _to_portable_path(out_path),
        "width": width,
        "height": height,
        "aspect_ratio": str(prof["aspect_ratio"]),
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
        "safe_box": list(safe_box),
        "timestamp_exclusion_box": list(ts_box),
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
    facebook_output_path: Path | None = None,
    facebook_cover_output_path: Path | None = None,
) -> dict:
    """Generate multi-variant A/B/C YouTube 4K covers + Facebook 1080p cover and write manifest.

    Note: `vertical-9x16` (1080x1920) is strictly for future episodes only and is NEVER emitted here.
    """
    variant_specs = tuple(specs) if specs is not None else build_default_ab_specs(output_dir=output_dir)
    if len(variant_specs) < 2:
        raise ValueError("A/B thumbnail generation requires at least 2 distinct variants.")

    variants_meta: dict[str, dict] = {}
    spec_paths: dict[str, Path] = {}
    for spec in variant_specs:
        meta = generate_thumbnail(spec)
        variants_meta[spec.variant_id] = meta
        spec_paths[spec.variant_id] = Path(spec.output_path)

    first_spec = variant_specs[0]
    first_id = first_spec.variant_id
    primary_meta = dict(variants_meta[first_id])
    if primary_output_path is not None:
        p_out = Path(primary_output_path)
        p_out.parent.mkdir(parents=True, exist_ok=True)
        src = spec_paths[first_id]
        if src.resolve() != p_out.resolve():
            shutil.copy2(src, p_out)
        primary_meta["output_path"] = _to_portable_path(p_out)

    is_default_dir = Path(output_dir).resolve() == DEFAULT_OUTPUT_DIR.resolve()
    effective_cover = cover_output_path
    if effective_cover is None and is_default_dir:
        effective_cover = DEFAULT_COVER_PNG
    if effective_cover is not None:
        c_out = Path(effective_cover)
        c_out.parent.mkdir(parents=True, exist_ok=True)
        src = spec_paths[first_id]
        if src.resolve() != c_out.resolve():
            shutil.copy2(src, c_out)
        primary_meta["cover_output_path"] = _to_portable_path(c_out)

    # Render native 1080p Facebook cover (`facebook-1080p`, 1920x1080) from the primary variant
    fb_out = (
        Path(facebook_output_path)
        if facebook_output_path is not None
        else Path(output_dir) / "iraq_trillion_facebook_1080p.png"
    )
    fb_spec = ThumbnailSpec(
        variant_id=f"{first_id}_facebook_1080p",
        hero_style=first_spec.hero_style,
        question_primary=first_spec.question_primary,
        question_secondary=first_spec.question_secondary,
        output_path=fb_out,
        manifest_path=None,
        profile="facebook-1080p",
        bg_color=first_spec.bg_color,
        accent_color=first_spec.accent_color,
        primary_color=first_spec.primary_color,
        secondary_color=first_spec.secondary_color,
        hero_metric_text=first_spec.hero_metric_text,
        backdrop_image_path=first_spec.backdrop_image_path,
        include_logo=False,
    )
    fb_meta = generate_thumbnail(fb_spec)

    effective_fb_cover = facebook_cover_output_path
    if effective_fb_cover is None and is_default_dir:
        effective_fb_cover = DEFAULT_FACEBOOK_COVER_PNG
    if effective_fb_cover is not None:
        fc_out = Path(effective_fb_cover)
        fc_out.parent.mkdir(parents=True, exist_ok=True)
        if fb_out.resolve() != fc_out.resolve():
            shutil.copy2(fb_out, fc_out)
        fb_meta["cover_output_path"] = _to_portable_path(fc_out)

    platform_covers = {
        "youtube-4k": dict(primary_meta),
        "facebook-1080p": fb_meta,
    }

    manifest = {
        **primary_meta,
        "ab_test_ready": True,
        "primary_variant": first_id,
        "variant_count": len(variants_meta),
        "platform_covers": platform_covers,
        "variants": variants_meta,
    }

    if manifest_path is not None:
        mpath = Path(manifest_path)
        mpath.parent.mkdir(parents=True, exist_ok=True)
        mpath.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return manifest


def _build_cli() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Generate cinematic editorial Arabic documentary covers "
            "(youtube-4k 3840x2160, facebook-1080p 1920x1080, future-only vertical-9x16 1080x1920)."
        )
    )
    parser.add_argument(
        "--ab-variants",
        action="store_true",
        help=(
            "Generate all default A/B/C YouTube 4K variants + Facebook 1080p cover "
            "and update dist/thumbnails/manifest.json."
        ),
    )
    parser.add_argument(
        "--profile",
        default=DEFAULT_COVER_PROFILE,
        choices=tuple(COVER_PROFILES.keys()),
        help="Target platform cover profile (vertical-9x16 is for future episodes only).",
    )
    parser.add_argument("--variant-id", default="variant_a", help="Variant identifier.")
    parser.add_argument(
        "--hero-style",
        default="modeg_indigo_ishtar",
        choices=VALID_HERO_STYLES,
        help="MoDEG Indigo Identity cover preset.",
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
            profile=args.profile,
            include_logo=False,
        )
        meta = generate_thumbnail(spec)
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
