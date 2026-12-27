#!/usr/bin/env python3
"""MoDEG Indigo Institutional 4K 16:9 (3840x2160) Arabic Documentary Cover & Thumbnail Generator.

Matches the official Ministry of Digital Economy & Governance identity (`assets/emblems/modeg-bg.png`)
recast 1:1 onto deep platform indigo (`C.BG`) with a crisp pure-white square official emblem:
- Exact 4K 16:9 resolution (`3840x2160`) for YouTube, `1920x1080` for Facebook, and future-only `1080x1920`.
- Deep platform indigo (`C.BG`) canvas with subtle monochrome/indigo-tinted Babylonian Ishtar Gate
  relief texture (`assets/cover_plates/ishtar_gate_relief_4k.jpg`) on the left ~48% fading smoothly into
  pure indigo toward center-right, plus the full-width Iraqi tricolor bar (~1.8% height) along the bottom.
- Official Ministry of Digital Economy & Governance emblem (`assets/emblems/modeg-icon.jpg`) placed on
  the right side inside a clean, crisp pure-white square (`clean_white_square`) with authentic official
  colors (no inversion, no obsidian glass darkening, no tinting).
- Thin vertical divider line between the right-side emblem and center-left Arabic text block.
- Exact official MoDEG right-aligned Arabic RTL display typography (`Noto Kufi Arabic Bold` via Pillow RAQM /
  HarfBuzz + FriBidi — zero fallback): `نحو اقتصاد رقمي` / `وحوكمة ذكية` + subtitle pillars row
  `التحول الرقمي  •  الحوكمة  •  الاقتصاد الرقمي`.
- Strictly NO channel logo: forbids `assets/brand/logo_nobg.svg`, `logo_nobg.png`, `logo_final.svg`,
  or any logo compositing.
- Programmatic WCAG 2.2 AA/AAA contrast verified at pixel level using canonical `theme.py` helpers.
- 10% safe margins (80% content zone) and bottom-right YouTube timestamp exclusion zone kept clean & dark.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

_SCRIPT_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
if _SCRIPT_REPO_ROOT not in sys.path:
    sys.path.insert(0, _SCRIPT_REPO_ROOT)

try:
    from pipeline.episode import REPO_ROOT, resolve_episode_dir
except ImportError:
    from episode import REPO_ROOT, resolve_episode_dir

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
    from components.arabic import AR_FONT, load_kufi_pil_font, resolve_kufi_font_path
except ImportError:  # pragma: no cover - exercised by stdlib-only --help CLI test
    AR_FONT = "Noto Kufi Arabic"
    load_kufi_pil_font = None  # type: ignore[assignment]
    resolve_kufi_font_path = None  # type: ignore[assignment]
    _MISSING_RENDER_DEPS.append("arabic_text")

from components.tokens import (
    C as _ROOT_C,
    contrast_ratio as contrast_ratio,
    contrast_ratio_rgb as contrast_ratio_rgb,
    hex_to_rgb as hex_to_rgb,
    luminance as luminance,
    rgb_luminance as rgb_luminance,
    wcag_ok as wcag_ok,
)
from pipeline.episode import load_episode_facts as _load_episode_facts

_EPISODE_FACTS = _load_episode_facts()
ECOMMERCE_SALES_AR = _EPISODE_FACTS.ECOMMERCE_SALES_AR
PROFIT_TAX_RANGE_AR = _EPISODE_FACTS.PROFIT_TAX_RANGE_AR
find_stale_figures = _EPISODE_FACTS.find_stale_figures


def _require_pillow() -> None:
    """Raise a clear ImportError when Pillow is unavailable instead of an AttributeError on None."""
    if Image is None or features is None:
        raise ImportError(
            "Pillow is required for Arabic thumbnail validation and rendering but is not installed in this Python "
            "environment. Install it with `pip install pillow` (with HarfBuzz/FriBidi RAQM support) or activate "
            "the project virtual environment."
        )


def _require_render_deps() -> None:
    """Raise a clear ImportError if rendering is invoked without numpy/Pillow."""
    _require_pillow()
    if _MISSING_RENDER_DEPS:
        deps = ", ".join(_MISSING_RENDER_DEPS)
        raise ImportError(
            f"Thumbnail rendering requires optional dependencies not installed in this Python environment: {deps}. "
            "Activate the project virtual environment (with numpy and Pillow) to render thumbnails."
        )


_FONT_CACHE_LOCK = threading.Lock()
_FONT_CACHE: dict[tuple[str, int], object] = {}
# Keyed by (resolved_path, st_size, st_mtime_ns, width, height) independently of hero_style
# so A/B/C variants sharing a 4K plate never decode/LANCZOS-resize it more than once.
_BACKDROP_CACHE_LOCK = threading.Lock()
_BACKDROP_CACHE: dict[tuple[str, int, int, int, int], object] = {}
_RENDERED_BACKDROP_CACHE: dict[tuple, tuple[object, str, str]] = {}
_EMBLEM_CACHE_LOCK = threading.Lock()
_EMBLEM_CACHE: dict[tuple[str, int, int], object] = {}


def clear_thumbnail_caches() -> None:
    """Clear in-memory font, backdrop, and emblem caches (useful for tests)."""
    with _FONT_CACHE_LOCK:
        _FONT_CACHE.clear()
    with _BACKDROP_CACHE_LOCK:
        _BACKDROP_CACHE.clear()
        _RENDERED_BACKDROP_CACHE.clear()
    with _EMBLEM_CACHE_LOCK:
        _EMBLEM_CACHE.clear()


COVER_PLATES_DIR = REPO_ROOT / "assets" / "cover_plates"
DEFAULT_PLATE_SKYLINE = COVER_PLATES_DIR / "baghdad_tigris_dusk_4k.jpg"
DEFAULT_PLATE_ORBITAL = COVER_PLATES_DIR / "baghdad_orbital_night_4k.jpg"
DEFAULT_PLATE_HERITAGE = COVER_PLATES_DIR / "ishtar_gate_relief_4k.jpg"

OFFICIAL_MODEG_EMBLEM = REPO_ROOT / "assets" / "emblems" / "modeg-icon.jpg"
OFFICIAL_MODEG_BANNER = REPO_ROOT / "assets" / "emblems" / "modeg-bg.png"
OFFICIAL_MINISTRY_EMBLEM = OFFICIAL_MODEG_EMBLEM

DEFAULT_OUTPUT_DIR = resolve_episode_dir(repo_root=REPO_ROOT) / "thumbnails"
DEFAULT_OUTPUT_PNG = DEFAULT_OUTPUT_DIR / "iraq_trillion_4k.png"
DEFAULT_YOUTUBE_UPLOAD_JPG = DEFAULT_OUTPUT_DIR / "iraq_trillion_4k_youtube_upload.jpg"
DEFAULT_COVER_PNG = resolve_episode_dir(repo_root=REPO_ROOT) / "cover.png"
DEFAULT_COVER_YOUTUBE_UPLOAD_JPG = resolve_episode_dir(repo_root=REPO_ROOT) / "cover_youtube_upload.jpg"
DEFAULT_FACEBOOK_OUTPUT_PNG = DEFAULT_OUTPUT_DIR / "iraq_trillion_facebook_1080p.png"
DEFAULT_FACEBOOK_COVER_PNG = resolve_episode_dir(repo_root=REPO_ROOT) / "cover_facebook_1080p.png"
DEFAULT_MANIFEST_JSON = DEFAULT_OUTPUT_DIR / "manifest.json"

YOUTUBE_MAX_UPLOAD_BYTES = 2_000_000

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
SUBTITLE_TEXT = _ROOT_C.TEXT_LAVENDER
DIVIDER_COLOR = _ROOT_C.BORDER
DOT_ACCENT = _ROOT_C.ACCENT

# Official MoDEG banner copy matching assets/emblems/modeg-bg.png verbatim
DEFAULT_HEADLINE_LINE1 = "نحو اقتصاد رقمي"
DEFAULT_HEADLINE_LINE2 = "وحوكمة ذكية"
DEFAULT_SUBTITLE_PILLARS: tuple[str, ...] = (
    "التحول الرقمي",
    "الحوكمة",
    "الاقتصاد الرقمي",
)
DEFAULT_SUBTITLE = "  •  ".join(DEFAULT_SUBTITLE_PILLARS)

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
VALID_HERO_STYLES = (
    "editorial_skyline",
    "editorial_orbital",
    "editorial_heritage",
    # Backward-compatible CLI aliases mapped to the institutional indigo identity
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
    "editorial_skyline": DEFAULT_PLATE_HERITAGE,
    "editorial_orbital": DEFAULT_PLATE_ORBITAL,
    "editorial_heritage": DEFAULT_PLATE_SKYLINE,
}


def _atomic_write_bytes(dest: Path, data: bytes) -> int:
    """Atomically write bytes to `dest` via a same-directory temp file + `os.replace`."""
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=dest.parent,
            prefix=f".{dest.name}.",
            suffix=".tmp",
            delete=False,
        ) as fh:
            tmp_path = Path(fh.name)
            fh.write(data)
            fh.flush()
        os.chmod(tmp_path, 0o644)
        os.replace(tmp_path, dest)
        tmp_path = None
        return len(data)
    finally:
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def _atomic_write_text(dest: Path, text: str, encoding: str = "utf-8") -> None:
    """Atomically write UTF-8 text to `dest` via temp file + `os.replace`."""
    _atomic_write_bytes(dest, text.encode(encoding))


def _atomic_save_pil_image(img: Image.Image, dest: Path, **save_kwargs: object) -> int:
    """Atomically save a Pillow Image to `dest` via a same-directory temp file + `os.replace`."""
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=dest.parent,
            prefix=f".{dest.name}.",
            suffix=".tmp",
            delete=False,
        ) as fh:
            tmp_path = Path(fh.name)
            img.save(fh, **save_kwargs)
            fh.flush()
        os.chmod(tmp_path, 0o644)
        size_bytes = tmp_path.stat().st_size
        os.replace(tmp_path, dest)
        tmp_path = None
        return size_bytes
    finally:
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def _atomic_copy_file(src: Path, dest: Path) -> None:
    """Atomically copy `src` to `dest` via a same-directory temp file + `os.replace`."""
    src_path = Path(src)
    dest_path = Path(dest)
    if src_path.resolve() == dest_path.resolve():
        return
    _atomic_write_bytes(dest_path, src_path.read_bytes())


def _default_youtube_upload_path(png_path: Path) -> Path:
    """Derive the canonical sibling YouTube upload JPEG path for a 4K PNG cover."""
    p = Path(png_path)
    return p.with_name(f"{p.stem}_youtube_upload.jpg")


def _encode_jpeg_bytes(
    rgb_img: Image.Image,
    quality: int,
    subsampling: int = 0,
) -> bytes:
    buf = io.BytesIO()
    try:
        rgb_img.save(
            buf,
            format="JPEG",
            quality=int(quality),
            optimize=True,
            progressive=True,
            subsampling=subsampling,
        )
    except OSError:
        # High-entropy images can exceed Pillow's default 2-pass Huffman/progressive buffer;
        # fall back to single-pass baseline JPEG.
        buf = io.BytesIO()
        rgb_img.save(
            buf,
            format="JPEG",
            quality=int(quality),
            optimize=False,
            progressive=False,
            subsampling=subsampling,
        )
    return buf.getvalue()


def export_youtube_upload_jpeg(
    img: Image.Image,
    dest: Path,
    *,
    max_bytes: int = YOUTUBE_MAX_UPLOAD_BYTES,
    min_quality: int = 60,
    max_quality: int = 95,
) -> dict[str, object]:
    """Export an upload-ready JPEG guaranteed `<= max_bytes` (YouTube Studio 2.0 MB limit).

    Uses binary search over JPEG quality with 4:4:4 subsampling first for razor-sharp
    Arabic display typography and emblem lines, falling back to 4:2:0 subsampling (and
    lower quality / 1080p downscale only if an extreme synthetic input still exceeds `max_bytes`).
    Writes atomically via temp file + `os.replace`.
    """
    _require_pillow()
    if max_bytes <= 0:
        raise ValueError(f"max_bytes must be positive, got {max_bytes}")
    rgb = img if img.mode == "RGB" else img.convert("RGB")

    best_bytes: bytes | None = None
    best_quality = min_quality
    out_w, out_h = rgb.size

    for candidate_img in (rgb, rgb.resize((FACEBOOK_THUMB_WIDTH, FACEBOOK_THUMB_HEIGHT), Image.Resampling.LANCZOS)):
        for subsampling, q_lo, q_hi in (
            (0, min_quality, max_quality),
            (2, min_quality, max_quality),
            (2, 20, max(20, min_quality - 1)),
        ):
            if q_lo > q_hi:
                continue
            lo, hi = q_lo, q_hi
            found_bytes: bytes | None = None
            found_q = q_lo
            while lo <= hi:
                mid = (lo + hi) // 2
                data = _encode_jpeg_bytes(candidate_img, quality=mid, subsampling=subsampling)
                if len(data) <= max_bytes:
                    found_bytes = data
                    found_q = mid
                    lo = mid + 1
                else:
                    hi = mid - 1
            if found_bytes is not None:
                best_bytes = found_bytes
                best_quality = found_q
                out_w, out_h = candidate_img.size
                break
        if best_bytes is not None:
            break

    if best_bytes is None:
        raise ValueError(
            f"Unable to encode YouTube upload JPEG within max_bytes={max_bytes}."
        )

    dest_path = Path(dest)
    written = _atomic_write_bytes(dest_path, best_bytes)
    return {
        "youtube_upload_path": _to_portable_path(dest_path),
        "youtube_upload_bytes": written,
        "youtube_upload_quality": int(best_quality),
        "youtube_upload_format": "JPEG",
        "youtube_upload_width": int(out_w),
        "youtube_upload_height": int(out_h),
        "youtube_upload_max_bytes": int(max_bytes),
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
    """Strictly load a Noto Kufi Arabic TrueType font via canonical load_kufi_pil_font() with caching."""
    _require_pillow()
    path = Path(font_path)
    cache_key = (str(path), int(size))
    with _FONT_CACHE_LOCK:
        cached = _FONT_CACHE.get(cache_key)
    if cached is not None:
        return cached  # type: ignore[return-value]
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
    with _FONT_CACHE_LOCK:
        if len(_FONT_CACHE) >= 128:
            _FONT_CACHE.clear()
        _FONT_CACHE[cache_key] = font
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
    hero_style: str = "editorial_skyline"
    question_primary: str = DEFAULT_HEADLINE_LINE1
    question_secondary: str = DEFAULT_HEADLINE_LINE2
    subtitle: str = DEFAULT_SUBTITLE
    output_path: Path = DEFAULT_OUTPUT_PNG
    upload_output_path: Path | None = None
    manifest_path: Path | None = DEFAULT_MANIFEST_JSON
    profile: str = DEFAULT_COVER_PROFILE
    width: int | None = None
    height: int | None = None
    bg_color: str = DARK_INDIGO
    accent_color: str = DOT_ACCENT
    primary_color: str = PURE_WHITE
    secondary_color: str = PURE_WHITE
    subtitle_color: str = SUBTITLE_TEXT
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
            ("subtitle", self.subtitle),
            ("hero_metric_text", self.hero_metric_text or ""),
        ):
            stale = find_stale_figures(value)
            if stale:
                raise ValueError(
                    f"Stale pre-round-36 figure(s) forbidden in ThumbnailSpec.{field_name}: {stale}. "
                    f"Use canonical episode_facts.py figures ({ECOMMERCE_SALES_AR} / {PROFIT_TAX_RANGE_AR})."
                )
        combined_text = (
            f"{self.question_primary} {self.question_secondary} "
            f"{self.subtitle} {self.hero_metric_text or ''}"
        )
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
        _require_pillow()
        if not features.check("raqm"):
            raise RuntimeError(
                "Pillow RAQM (HarfBuzz/FriBidi) support is required for crisp Arabic RTL shaping."
            )


def build_default_ab_specs(output_dir: Path = DEFAULT_OUTPUT_DIR) -> tuple[ThumbnailSpec, ...]:
    """Return 3 flagship 4K MoDEG indigo identity A/B/C specs for YouTube Test & Compare.

    - Variant A (Main Cover): Exact 1:1 approved `modeg-bg.png` identity on `#12002B` indigo
      with Ishtar Gate relief, white headlines, and full-size pure-white square MoDEG emblem.
    - Variant B (Orbital Gold Hook): Distinct NASA Baghdad orbital night 4K plate, warm Iraqi
      gold relief & secondary headline spotlight (`وحوكمة ذكية` in `C.GOLD`), cream subtitle.
    - Variant C (Tigris Cyan Hook): Distinct Baghdad Tigris dusk 4K plate, electric digital
      cyan relief & inverted primary/secondary color emphasis (`C.ACCENT` + white), emerald dots.
    """
    out_dir = Path(output_dir)
    relief_rel = _to_portable_path(DEFAULT_PLATE_HERITAGE)
    orbital_rel = _to_portable_path(DEFAULT_PLATE_ORBITAL)
    skyline_rel = _to_portable_path(DEFAULT_PLATE_SKYLINE)
    return (
        ThumbnailSpec(
            variant_id="variant_a",
            hero_style="editorial_skyline",
            question_primary=DEFAULT_HEADLINE_LINE1,
            question_secondary=DEFAULT_HEADLINE_LINE2,
            subtitle=DEFAULT_SUBTITLE,
            primary_color=PURE_WHITE,
            secondary_color=PURE_WHITE,
            subtitle_color=SUBTITLE_TEXT,
            accent_color=DOT_ACCENT,
            backdrop_image_path=relief_rel,
            output_path=out_dir / "iraq_trillion_4k_variant_a.png",
            upload_output_path=out_dir / "iraq_trillion_4k_variant_a_youtube_upload.jpg",
            manifest_path=None,
            include_logo=False,
        ),
        ThumbnailSpec(
            variant_id="variant_b",
            hero_style="editorial_orbital",
            question_primary=DEFAULT_HEADLINE_LINE1,
            question_secondary=DEFAULT_HEADLINE_LINE2,
            subtitle=DEFAULT_SUBTITLE,
            primary_color=PURE_WHITE,
            secondary_color=GOLD,
            subtitle_color=CREAM,
            accent_color=GOLD,
            backdrop_image_path=orbital_rel,
            output_path=out_dir / "iraq_trillion_4k_variant_b.png",
            upload_output_path=out_dir / "iraq_trillion_4k_variant_b_youtube_upload.jpg",
            manifest_path=None,
            include_logo=False,
        ),
        ThumbnailSpec(
            variant_id="variant_c",
            hero_style="editorial_heritage",
            question_primary=DEFAULT_HEADLINE_LINE1,
            question_secondary=DEFAULT_HEADLINE_LINE2,
            subtitle=DEFAULT_SUBTITLE,
            primary_color=BLUE,
            secondary_color=PURE_WHITE,
            subtitle_color=PURE_WHITE,
            accent_color=GREEN,
            backdrop_image_path=skyline_rel,
            output_path=out_dir / "iraq_trillion_4k_variant_c.png",
            upload_output_path=out_dir / "iraq_trillion_4k_variant_c_youtube_upload.jpg",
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
    """Load and cover-crop a real 4K documentary photograph at exact `(target_w, target_h)`.

    Cached in `_BACKDROP_CACHE` keyed by `(resolved_path, st_size, st_mtime_ns, width, height)`
    independently of `hero_style` so multi-variant batches never decode/LANCZOS-resize a shared
    4K plate more than once.
    """
    resolved = Path(photo_path).resolve()
    st = resolved.stat()
    plate_key = (
        str(resolved),
        int(st.st_size),
        int(st.st_mtime_ns),
        int(target_w),
        int(target_h),
    )
    with _BACKDROP_CACHE_LOCK:
        cached = _BACKDROP_CACHE.get(plate_key)
    if cached is not None:
        return cached  # type: ignore[return-value]

    with Image.open(resolved) as raw:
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
    arr = np.asarray(im, dtype=np.float32)
    arr.flags.writeable = False
    with _BACKDROP_CACHE_LOCK:
        if len(_BACKDROP_CACHE) >= 8:
            _BACKDROP_CACHE.clear()
        _BACKDROP_CACHE[plate_key] = arr
    return arr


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
    orientation: str = "landscape",
) -> tuple[Image.Image, str, str]:
    """Render the platform indigo institutional backdrop with subtle Ishtar Gate relief texture.

    Mirrors `assets/emblems/modeg-bg.png` recast into platform indigo (`C.BG`):
    - Landscape (`16:9`): subtle monochrome/indigo-tinted Babylonian Ishtar Gate relief on the left
      (~15-18% opacity) fading smoothly into pure deep platform indigo toward center-right, with a
      razor-thin institutional tricolor edge strip and clean dark bottom-right timestamp zone.
    - Portrait (`9:16`, future episodes only): subtle architectural relief in the upper-left zone
      fading smoothly into pure deep platform indigo across the middle and bottom UI zone.
    """
    canonical = _canonical_hero_style(hero_style)
    photo_path = _resolve_backdrop_photo_path(backdrop_image_path, hero_style=canonical)
    resolved_photo = photo_path.resolve()
    st = resolved_photo.stat()
    is_portrait = orientation == "portrait" or height > width
    rendered_key = (
        str(resolved_photo),
        int(st.st_size),
        int(st.st_mtime_ns),
        int(width),
        int(height),
        str(bg_hex).strip().upper(),
        canonical,
        bool(is_portrait),
    )
    with _BACKDROP_CACHE_LOCK:
        cached = _RENDERED_BACKDROP_CACHE.get(rendered_key)
    if cached is not None:
        cached_canvas, cached_mode, cached_src = cached
        return cached_canvas.copy(), cached_mode, cached_src  # type: ignore[union-attr]

    raw_arr = _load_photographic_backdrop_plate(resolved_photo, width, height)

    # Extract clean monochrome architectural relief luminance with refined tonal contrast
    lum = (
        0.299 * raw_arr[:, :, 0]
        + 0.587 * raw_arr[:, :, 1]
        + 0.114 * raw_arr[:, :, 2]
    ) / 255.0
    p_low = float(np.percentile(lum, 8))
    p_high = float(np.percentile(lum, 96))
    relief = np.clip((lum - p_low) / max(0.08, p_high - p_low), 0.0, 1.0) ** 0.88

    # Smooth spatial fade mask at 1/4 res then upscaled bilinearly (zero banding)
    gw, gh = max(64, width // 4), max(64, height // 4)
    yy, xx = np.mgrid[0:gh, 0:gw].astype(np.float32)
    xn = xx / float(gw)
    yn = yy / float(gh)

    def _smoothstep(edge0: float, edge1: float, x: np.ndarray) -> np.ndarray:
        t = np.clip((x - edge0) / max(1e-5, edge1 - edge0), 0.0, 1.0)
        return t * t * (3.0 - 2.0 * t)

    if canonical == "editorial_orbital":
        relief_strength = 0.25
        relief_tint = np.array([245.0, 198.0, 92.0], dtype=np.float32)
        max_alpha = 0.26
    elif canonical == "editorial_heritage":
        relief_strength = 0.27
        relief_tint = np.array([64.0, 196.0, 255.0], dtype=np.float32)
        max_alpha = 0.28
    else:
        # Variant A / main cover: exact 1:1 approved lavender-indigo Ishtar Gate relief
        relief_strength = 0.16
        relief_tint = np.array([154.0, 122.0, 232.0], dtype=np.float32)
        max_alpha = 0.18

    if is_portrait:
        fade_y = 1.0 - _smoothstep(0.18, 0.56, yn)
        fade_x = 1.0 - _smoothstep(0.35, 0.92, xn) * 0.45
        top_soft = 0.60 + 0.40 * _smoothstep(0.0, 0.10, yn)
        mask_small = np.clip(fade_y * fade_x * top_soft * relief_strength, 0.0, max_alpha)
    elif canonical == "editorial_orbital":
        # Orbital Baghdad golden arterial glow across left ~54%; top-left corner kept pure indigo
        fade_x = 1.0 - _smoothstep(0.14, 0.54, xn)
        tl_guard = _smoothstep(0.04, 0.14, yn) * 0.85 + 0.15 * _smoothstep(0.04, 0.12, xn)
        bottom_soft = 1.0 - _smoothstep(0.88, 1.0, yn) * 0.30
        mask_small = np.clip(fade_x * tl_guard * bottom_soft * relief_strength, 0.0, max_alpha)
    elif canonical == "editorial_heritage":
        # Baghdad Tigris dusk cyan skyline sweep across left/lower-left; top-left corner pure indigo
        fade_x = 1.0 - _smoothstep(0.12, 0.54, xn)
        tl_guard = _smoothstep(0.05, 0.18, yn) * 0.90 + 0.10 * _smoothstep(0.04, 0.12, xn)
        bottom_soft = 1.0 - _smoothstep(0.90, 1.0, yn) * 0.25
        mask_small = np.clip(fade_x * tl_guard * bottom_soft * relief_strength, 0.0, max_alpha)
    else:
        # Left ~48% architectural relief fading smoothly into pure indigo toward center-right
        fade_x = 1.0 - _smoothstep(0.10, 0.50, xn)
        # Keep top-left corner close to pure platform indigo while preserving crisp relief across left
        top_soft = 0.55 + 0.45 * _smoothstep(0.0, 0.10, yn)
        bottom_soft = 1.0 - _smoothstep(0.88, 1.0, yn) * 0.35
        mask_small = np.clip(fade_x * top_soft * bottom_soft * relief_strength, 0.0, max_alpha)

    relief_alpha = np.asarray(
        Image.fromarray((mask_small * 255.0).astype(np.uint8), mode="L").resize(
            (width, height), resample=Image.Resampling.BILINEAR
        ),
        dtype=np.float32,
    )[:, :, None] / 255.0

    # Deep platform indigo canvas ground (C.BG) + variant relief tint
    bg_rgb = np.array(hex_to_rgb(bg_hex), dtype=np.float32)  # (18, 0, 43)
    blended = bg_rgb[None, None, :] + relief_alpha * relief[:, :, None] * (
        relief_tint[None, None, :] - bg_rgb[None, None, :]
    )

    # Subtle deterministic micro-grain to eliminate 8-bit gradient banding
    rng = np.random.default_rng(42)
    grain_small = rng.normal(0.0, 1.1, size=(gh, gw, 1)).astype(np.float32)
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

    # Exact full-width Iraqi tricolor footer bar (~1.8% of frame height, matching modeg-bg.png)
    if not is_portrait:
        bar_h = max(6, int(round(height * 0.018)))
        y0 = height - bar_h
        third = width // 3
        bd = ImageDraw.Draw(canvas)
        bd.rectangle((0, y0, third, height), fill=(10, 8, 16, 255))
        bd.rectangle((third, y0, third * 2, height), fill=(0, 122, 61, 255))
        bd.rectangle((third * 2, y0, width, height), fill=(206, 17, 38, 255))

    src_rel = _to_portable_path(resolved_photo)
    with _BACKDROP_CACHE_LOCK:
        if len(_RENDERED_BACKDROP_CACHE) >= 8:
            _RENDERED_BACKDROP_CACHE.clear()
        _RENDERED_BACKDROP_CACHE[rendered_key] = (canvas.copy(), "modeg_indigo_relief", src_rel)
    return canvas, "modeg_indigo_relief", src_rel


# ---------------------------------------------------------------------------
# Clean Pure-White Square Official Ministry Emblem (Zero Inversion / Zero Tinting)
# ---------------------------------------------------------------------------
def _load_clean_official_emblem(
    emblem_path: Path,
    max_w: int,
    max_h: int,
) -> Image.Image | None:
    """Load official MoDEG emblem in authentic original colors on pure white without tinting (cached)."""
    if not emblem_path.is_file():
        return None
    cache_key = (str(emblem_path.resolve()), int(max_w), int(max_h))
    with _EMBLEM_CACHE_LOCK:
        cached = _EMBLEM_CACHE.get(cache_key)
    if cached is not None:
        return cached.copy()  # type: ignore[union-attr]
    try:
        with Image.open(emblem_path) as raw:
            im = raw.convert("RGB")
        arr = np.asarray(im, dtype=np.uint8)
        non_white = (arr[:, :, 0] < 245) | (arr[:, :, 1] < 245) | (arr[:, :, 2] < 245)
        ys, xs = np.where(non_white)
        if xs.size > 0 and ys.size > 0:
            im = im.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))

        scale = min(max_w / max(1, im.width), max_h / max(1, im.height))
        new_w = max(1, int(round(im.width * scale)))
        new_h = max(1, int(round(im.height * scale)))
        result = im.resize((new_w, new_h), resample=Image.Resampling.LANCZOS).convert("RGBA")
        with _EMBLEM_CACHE_LOCK:
            if len(_EMBLEM_CACHE) >= 16:
                _EMBLEM_CACHE.clear()
            _EMBLEM_CACHE[cache_key] = result.copy()
        return result
    except Exception:
        return None


def _draw_ministry_emblem_crest(
    canvas: Image.Image,
    right_x: int,
    top_y: int,
    scale: float = 1.0,
    square_size: int | None = None,
    panel_width: int | None = None,
    panel_height: int | None = None,
) -> tuple[str | None, tuple[int, int, int, int] | None]:
    """Composite the official MoDEG emblem inside a commanding pure-white panel.

    Preserves 100% authentic official colors (blue circuit lines, red/green Arabic ministry title,
    and black MODEG lettering) on pure white without inversion, tinting, or neon glow,
    matching the prominent ~78-82% frame-height visual weight of `assets/emblems/modeg-bg.png`.
    """
    card_h = (
        panel_height
        if panel_height is not None
        else (square_size if square_size is not None else max(180, int(round(1720 * scale))))
    )
    card_w = (
        panel_width
        if panel_width is not None
        else (square_size if square_size is not None else max(168, int(round(1600 * scale))))
    )
    inner_margin = max(14, int(round(min(card_w, card_h) * 0.055)))
    emblem = _load_clean_official_emblem(
        OFFICIAL_MODEG_EMBLEM,
        max_w=max(64, card_w - inner_margin * 2),
        max_h=max(64, card_h - inner_margin * 2),
    )
    if emblem is None:
        return None, None

    radius = max(8, int(round(20 * scale)))
    pad = max(16, int(round(56 * scale)))
    layer_w = card_w + pad * 2
    layer_h = card_h + pad * 2
    square_layer = Image.new("RGBA", (layer_w, layer_h), (0, 0, 0, 0))

    # Restrained soft ambient drop shadow (zero gaudy neon glow)
    shadow = Image.new("RGBA", (layer_w, layer_h), (0, 0, 0, 0))
    sh_dx = max(1, int(round(4 * scale)))
    sh_dy = max(4, int(round(14 * scale)))
    ImageDraw.Draw(shadow).rounded_rectangle(
        (pad + sh_dx, pad + sh_dy, pad + card_w + sh_dx, pad + card_h + sh_dy),
        radius=radius,
        fill=(4, 0, 12, 140),
    )
    square_layer = Image.alpha_composite(
        square_layer, _fast_blur(shadow, radius=max(6.0, 22.0 * scale))
    )

    # Pure crisp white emblem panel
    pure_white_rgba = (*hex_to_rgb(PURE_WHITE), 255)
    cd = ImageDraw.Draw(square_layer)
    cd.rounded_rectangle(
        (pad, pad, pad + card_w, pad + card_h),
        radius=radius,
        fill=pure_white_rgba,
    )

    ex = pad + (card_w - emblem.width) // 2
    ey = pad + (card_h - emblem.height) // 2
    square_layer.alpha_composite(emblem, (ex, ey))

    paste_x = right_x - card_w - pad
    paste_y = top_y - pad
    canvas.alpha_composite(square_layer, (paste_x, paste_y))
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
    """Find the largest Noto Kufi Arabic font size that fits cleanly within max_width via binary search."""
    if start_size < min_size:
        font = load_noto_kufi_font(font_path, size=min_size)
        bbox = draw.textbbox((0, 0), text, font=font, direction="rtl", language="ar")
        return font, bbox

    # Exact ascending step-6 candidate grid matching linear scan (start_size, start_size - 6, ..., >= min_size)
    candidates = list(range(start_size, min_size - 1, -6))
    candidates.reverse()

    lo = 0
    hi = len(candidates) - 1
    best_font: ImageFont.FreeTypeFont | None = None
    best_bbox: tuple[int, int, int, int] | None = None

    while lo <= hi:
        mid = (lo + hi) // 2
        size = candidates[mid]
        font = load_noto_kufi_font(font_path, size=size)
        bbox = draw.textbbox((0, 0), text, font=font, direction="rtl", language="ar")
        if (bbox[2] - bbox[0]) <= max_width:
            best_font = font
            best_bbox = bbox
            lo = mid + 1
        else:
            hi = mid - 1

    if best_font is not None and best_bbox is not None:
        return best_font, best_bbox

    font = load_noto_kufi_font(font_path, size=min_size)
    bbox = draw.textbbox((0, 0), text, font=font, direction="rtl", language="ar")
    return font, bbox


def _compute_rtl_text_bbox(
    draw: ImageDraw.ImageDraw,
    text: str,
    right_x: int,
    top_y: int,
    font: ImageFont.FreeTypeFont,
) -> tuple[int, int, int, int]:
    """Compute exact rendered bounding box for right-aligned RTL Arabic text without drawing."""
    rel = draw.textbbox((0, 0), text, font=font, direction="rtl", language="ar")
    tw = rel[2] - rel[0]
    x = right_x - tw - rel[0]
    y = top_y - rel[1]
    return (int(x + rel[0]), int(y + rel[1]), int(x + rel[2]), int(y + rel[3]))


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


def _layout_subtitle_pillars_rtl(
    probe: ImageDraw.ImageDraw,
    subtitle_text: str,
    font_path: Path,
    right_x: int,
    top_y: int,
    max_width: int,
    start_size: int,
    min_size: int,
    scale: float = 1.0,
) -> tuple[
    ImageFont.FreeTypeFont,
    list[str],
    list[tuple[int, int, int, int]],
    int,
    int,
    int,
    tuple[int, int, int, int],
] | None:
    """Measure RTL subtitle pillars layout and union bbox without mutating the canvas."""
    raw_parts = [
        _prepare_pil_kufi_render_text(normalize_arabic_thumbnail_text(part))
        for part in subtitle_text.split("•")
        if part.strip()
    ]
    if not raw_parts:
        return None

    dot_radius = max(3, int(round(9 * scale)))
    dot_gap = max(14, int(round(46 * scale)))

    size = start_size
    chosen_font: ImageFont.FreeTypeFont | None = None
    chosen_bboxes: list[tuple[int, int, int, int]] = []
    while size >= min_size:
        font = load_noto_kufi_font(font_path, size=size)
        bboxes = [probe.textbbox((0, 0), part, font=font, direction="rtl", language="ar") for part in raw_parts]
        total_w = sum(b[2] - b[0] for b in bboxes) + max(0, len(bboxes) - 1) * (2 * dot_gap + 2 * dot_radius)
        if total_w <= max_width or size == min_size:
            chosen_font = font
            chosen_bboxes = bboxes
            break
        size = max(min_size, size - 4)

    assert chosen_font is not None
    max_h = max((b[3] - b[1]) for b in chosen_bboxes)
    cur_right = right_x
    min_x, min_y = right_x, top_y + max_h
    max_x, max_y = 0, 0
    for idx, (part, rel) in enumerate(zip(raw_parts, chosen_bboxes)):
        ph = rel[3] - rel[1]
        part_top = top_y + (max_h - ph) // 2
        box = _compute_rtl_text_bbox(probe, part, cur_right, part_top, chosen_font)
        min_x = min(min_x, box[0])
        min_y = min(min_y, box[1])
        max_x = max(max_x, box[2])
        max_y = max(max_y, box[3])
        cur_right = box[0]
        if idx < len(raw_parts) - 1:
            dot_cx = cur_right - dot_gap - dot_radius
            cur_right = dot_cx - dot_radius - dot_gap

    return (chosen_font, raw_parts, chosen_bboxes, dot_radius, dot_gap, max_h, (min_x, min_y, max_x, max_y))


def _draw_subtitle_pillars_rtl(
    canvas: Image.Image,
    subtitle_text: str,
    font_path: Path,
    right_x: int,
    top_y: int,
    max_width: int,
    start_size: int,
    min_size: int,
    fill_hex: str,
    dot_hex: str,
    scale: float = 1.0,
    precomputed: tuple | None = None,
) -> tuple[int, int, int, int] | None:
    """Draw right-to-left Arabic subtitle pillars separated by crisp vector dots `•`.

    Using vector dots instead of U+2022 avoids missing-glyph tofu in `NotoKufiArabic-Bold.ttf`
    and guarantees exact RTL pillar order matching `assets/emblems/modeg-bg.png`:
    right = `التحول الرقمي`, middle = `الحوكمة`, left = `الاقتصاد الرقمي`.
    """
    layout = precomputed
    if layout is None:
        probe = ImageDraw.Draw(canvas)
        layout = _layout_subtitle_pillars_rtl(
            probe,
            subtitle_text,
            font_path=font_path,
            right_x=right_x,
            top_y=top_y,
            max_width=max_width,
            start_size=start_size,
            min_size=min_size,
            scale=scale,
        )
    if layout is None:
        return None

    chosen_font, raw_parts, chosen_bboxes, dot_radius, dot_gap, max_h, _union_box = layout
    cur_right = right_x
    min_x, min_y = canvas.width, canvas.height
    max_x, max_y = 0, 0
    dot_rgb = (*hex_to_rgb(dot_hex), 235)
    draw = ImageDraw.Draw(canvas)

    for idx, (part, rel) in enumerate(zip(raw_parts, chosen_bboxes)):
        ph = rel[3] - rel[1]
        part_top = top_y + (max_h - ph) // 2
        box = _draw_rtl_text_with_shadow(
            canvas, part, cur_right, part_top, chosen_font, fill_hex, scale=scale * 0.72
        )
        min_x = min(min_x, box[0])
        min_y = min(min_y, box[1])
        max_x = max(max_x, box[2])
        max_y = max(max_y, box[3])
        cur_right = box[0]

        if idx < len(raw_parts) - 1:
            dot_cx = cur_right - dot_gap - dot_radius
            dot_cy = top_y + max_h // 2 + max(1, int(round(4 * scale)))
            draw.ellipse(
                (dot_cx - dot_radius, dot_cy - dot_radius, dot_cx + dot_radius, dot_cy + dot_radius),
                fill=dot_rgb,
            )
            cur_right = dot_cx - dot_radius - dot_gap

    return (min_x, min_y, max_x, max_y)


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
    sub_clean = normalize_arabic_thumbnail_text(spec.subtitle) if spec.subtitle else ""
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

    # Crop-first WCAG contrast sampling directly on `canvas` before drawing text
    # (avoids allocating a 24.9 MB full-4K RGB copy just to sample 3 small regions).
    probe_draw = ImageDraw.Draw(canvas)

    rendered_boxes: dict[str, tuple[int, int, int, int]] = {}
    contrast_report: dict[str, float] = {}
    divider_lines = 0

    if is_portrait:
        scale = 0.48
        emblem_size = int(round(520 * (width / float(VERTICAL_COVER_WIDTH))))
        emblem_right_x = (width + emblem_size) // 2
        emblem_top_y = safe_box[1] + 24
        emblem_rel, emblem_box = _draw_ministry_emblem_crest(
            canvas, emblem_right_x, emblem_top_y, scale=scale, square_size=emblem_size
        )

        text_right_x = safe_box[2]
        text_max_width = safe_box[2] - safe_box[0]
        q1_start = 108 if count_cover_words(q1) <= 2 else 94
        q2_start = 94 if count_cover_words(q2) <= 3 else 84
        min_q1, min_q2 = 52, 46
        gap_lines = 32
        sub_gap = 44
        sub_start, sub_min = 42, 26

        font_q1, bbox_q1 = _fit_arabic_font(
            probe_draw, q1_draw, font_path, start_size=q1_start, min_size=min_q1, max_width=text_max_width
        )
        font_q2, bbox_q2 = _fit_arabic_font(
            probe_draw, q2_draw, font_path, start_size=q2_start, min_size=min_q2, max_width=text_max_width
        )
        h1 = bbox_q1[3] - bbox_q1[1]
        h2 = bbox_q2[3] - bbox_q2[1]
        est_sub_h = 56 if sub_clean else 0
        total_text_h = h1 + gap_lines + h2 + (sub_gap + est_sub_h if sub_clean else 0)
        avail_top = (emblem_box[3] + 54) if emblem_box else (safe_box[1] + 40)
        avail_bottom = safe_box[3] - 24
        q1_top = avail_top + max(0, (avail_bottom - avail_top - total_text_h) // 2)
    else:
        scale = width / float(THUMB_WIDTH)  # 1.0 for 4K, 0.5 for 1080p
        # Right side: commanding pure-white MoDEG emblem panel (~79.6% of frame height, 1600x1720 on 4K)
        # matching assets/emblems/modeg-bg.png's full visual weight without shrinking.
        bar_h = max(6, int(round(height * 0.018)))
        emblem_h = int(round(1720 * scale))
        emblem_w = int(round(1600 * scale))
        emblem_right_x = width - int(round(180 * scale))
        emblem_top_y = max(int(round(120 * scale)), ((height - bar_h) - emblem_h) // 2)
        emblem_rel, emblem_box = _draw_ministry_emblem_crest(
            canvas,
            emblem_right_x,
            emblem_top_y,
            scale=scale,
            panel_width=emblem_w,
            panel_height=emblem_h,
        )

        # Center-left: right-aligned Arabic RTL headline + subtitle pillars matching modeg-bg.png
        emblem_left_x = emblem_box[0] if emblem_box else (emblem_right_x - emblem_w)
        gap_to_emblem = int(round(180 * scale))
        text_right_x = emblem_left_x - gap_to_emblem
        text_max_width = max(int(round(640 * scale)), text_right_x - safe_box[0])

        q1_start = int(round((224 if count_cover_words(q1) <= 2 else 204) * scale))
        q2_start = int(round((214 if count_cover_words(q2) <= 3 else 196) * scale))
        min_q1 = max(48, int(round(124 * scale)))
        min_q2 = max(44, int(round(116 * scale)))
        gap_lines = max(20, int(round(68 * scale)))
        sub_gap = max(28, int(round(104 * scale)))
        sub_start = max(28, int(round(76 * scale)))
        sub_min = max(22, int(round(52 * scale)))

        font_q1, bbox_q1 = _fit_arabic_font(
            probe_draw, q1_draw, font_path, start_size=q1_start, min_size=min_q1, max_width=text_max_width
        )
        font_q2, bbox_q2 = _fit_arabic_font(
            probe_draw, q2_draw, font_path, start_size=q2_start, min_size=min_q2, max_width=text_max_width
        )
        h1 = bbox_q1[3] - bbox_q1[1]
        h2 = bbox_q2[3] - bbox_q2[1]
        est_sub_h = int(round(84 * scale)) if sub_clean else 0
        total_text_h = h1 + gap_lines + h2 + (sub_gap + est_sub_h if sub_clean else 0)
        emblem_center_y = (
            (emblem_box[1] + emblem_box[3]) // 2
            if emblem_box
            else (height // 2 - int(round(40 * scale)))
        )
        q1_top = max(safe_box[1] + int(round(24 * scale)), emblem_center_y - total_text_h // 2)

    # Compute exact text bboxes & sample WCAG contrast on small pre-text crops first
    planned_q1_box = _compute_rtl_text_bbox(probe_draw, q1_draw, text_right_x, q1_top, font_q1)
    q2_top = planned_q1_box[3] + gap_lines
    planned_q2_box = _compute_rtl_text_bbox(probe_draw, q2_draw, text_right_x, q2_top, font_q2)
    contrast_report["question_primary"] = float(round(
        measure_region_contrast(canvas, planned_q1_box, spec.primary_color), 2
    ))
    contrast_report["question_secondary"] = float(round(
        measure_region_contrast(canvas, planned_q2_box, spec.secondary_color), 2
    ))

    sub_layout = None
    sub_top = planned_q2_box[3] + sub_gap
    if sub_clean:
        sub_layout = _layout_subtitle_pillars_rtl(
            probe_draw,
            sub_clean,
            font_path=font_path,
            right_x=text_right_x,
            top_y=sub_top,
            max_width=text_max_width,
            start_size=sub_start,
            min_size=sub_min,
            scale=scale,
        )
        if sub_layout is not None:
            contrast_report["subtitle"] = float(round(
                measure_region_contrast(canvas, sub_layout[6], spec.subtitle_color), 2
            ))

    q1_box = _draw_rtl_text_with_shadow(
        canvas, q1_draw, text_right_x, q1_top, font_q1, spec.primary_color, scale=scale
    )
    rendered_boxes["question_primary"] = q1_box

    q2_box = _draw_rtl_text_with_shadow(
        canvas, q2_draw, text_right_x, q2_top, font_q2, spec.secondary_color, scale=scale
    )
    rendered_boxes["question_secondary"] = q2_box

    sub_box: tuple[int, int, int, int] | None = None
    if sub_clean:
        sub_box = _draw_subtitle_pillars_rtl(
            canvas,
            sub_clean,
            font_path=font_path,
            right_x=text_right_x,
            top_y=sub_top,
            max_width=text_max_width,
            start_size=sub_start,
            min_size=sub_min,
            fill_hex=spec.subtitle_color,
            dot_hex=spec.accent_color,
            scale=scale,
            precomputed=sub_layout,
        )
        if sub_box is not None:
            rendered_boxes["subtitle"] = sub_box

    # Center-right vertical divider line between pure-white square emblem and Arabic text block
    # (matching assets/emblems/modeg-bg.png 1:1) using a minimal RGBA strip (avoids 33.2 MB 4K layer)
    canonical_style = _canonical_hero_style(spec.hero_style)
    if not is_portrait and emblem_box is not None:
        divider_x = (text_right_x + emblem_box[0]) // 2
        divider_w = max(2, int(round(4 * scale)))
        div_pad = int(round(56 * scale))
        div_top = max(safe_box[1], q1_box[1] - div_pad)
        div_bot = min(safe_box[3], (sub_box[3] if sub_box is not None else q2_box[3]) + div_pad)
        div_x0 = max(0, divider_x - divider_w // 2)
        div_x1 = min(width - 1, divider_x + (divider_w - divider_w // 2))
        div_y1 = min(height - 1, div_bot)
        div_strip_w = max(1, div_x1 - div_x0 + 1)
        div_strip_h = max(1, div_y1 - div_top + 1)
        if canonical_style == "editorial_orbital":
            div_rgba = (*hex_to_rgb(GOLD), 175)
        elif canonical_style == "editorial_heritage":
            div_rgba = (*hex_to_rgb(BLUE), 175)
        else:
            div_rgba = (*hex_to_rgb(DIVIDER_COLOR), 150)
        div_strip = Image.new("RGBA", (div_strip_w, div_strip_h), div_rgba)
        canvas.alpha_composite(div_strip, (div_x0, div_top))
        divider_lines = 1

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

    rgb_final = canvas.convert("RGB")
    out_path = Path(spec.output_path)
    png_bytes = _atomic_save_pil_image(
        rgb_final,
        out_path,
        format="PNG",
        compress_level=PNG_COMPRESS_LEVEL,
        optimize=False,
    )

    upload_meta: dict[str, object] = {}
    upload_dest: Path | None = None
    if spec.upload_output_path is not None:
        upload_dest = Path(spec.upload_output_path)
    elif spec.profile == "youtube-4k":
        upload_dest = _default_youtube_upload_path(out_path)
    if upload_dest is not None:
        upload_meta = export_youtube_upload_jpeg(
            rgb_final,
            upload_dest,
            max_bytes=YOUTUBE_MAX_UPLOAD_BYTES,
        )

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
        "divider_lines": divider_lines,
        "output_path": _to_portable_path(out_path),
        "output_bytes": int(png_bytes),
        **upload_meta,
        "width": width,
        "height": height,
        "aspect_ratio": str(prof["aspect_ratio"]),
        "bg_color": spec.bg_color,
        "has_channel_logo": False,
        "ministry_emblem": emblem_rel,
        "emblem_box": list(emblem_box) if emblem_box is not None else None,
        "emblem_height_ratio": (
            round((emblem_box[3] - emblem_box[1]) / float(height), 4) if emblem_box is not None else None
        ),
        "ministry_emblem_banner": (
            _to_portable_path(OFFICIAL_MODEG_BANNER) if OFFICIAL_MODEG_BANNER.is_file() else None
        ),
        "font_family": REQUIRED_FONT_FAMILY,
        "font_file": font_path.name,
        "question_count": 2,
        "question_primary": q1,
        "question_secondary": q2,
        "subtitle": sub_clean,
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
        _atomic_write_text(
            mpath,
            json.dumps(metadata, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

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
    first_spec = variant_specs[0]
    first_id = first_spec.variant_id

    # Render primary variant first to populate shared backdrop/emblem/font caches,
    # then render remaining independent variants concurrently.
    first_meta = generate_thumbnail(first_spec)
    variants_meta[first_id] = first_meta
    spec_paths[first_id] = Path(first_spec.output_path)

    remaining_specs = variant_specs[1:]
    if len(remaining_specs) > 1:
        with ThreadPoolExecutor(max_workers=min(4, len(remaining_specs))) as pool:
            futures = [(spec, pool.submit(generate_thumbnail, spec)) for spec in remaining_specs]
            for spec, fut in futures:
                variants_meta[spec.variant_id] = fut.result()
                spec_paths[spec.variant_id] = Path(spec.output_path)
    else:
        for spec in remaining_specs:
            variants_meta[spec.variant_id] = generate_thumbnail(spec)
            spec_paths[spec.variant_id] = Path(spec.output_path)

    primary_meta = dict(variants_meta[first_id])
    first_upload_src = (
        Path(first_spec.upload_output_path)
        if first_spec.upload_output_path is not None
        else _default_youtube_upload_path(spec_paths[first_id])
    )
    if primary_output_path is not None:
        p_out = Path(primary_output_path)
        src = spec_paths[first_id]
        _atomic_copy_file(src, p_out)
        primary_meta["output_path"] = _to_portable_path(p_out)
        if first_upload_src.is_file():
            p_upload_out = _default_youtube_upload_path(p_out)
            _atomic_copy_file(first_upload_src, p_upload_out)
            primary_meta["youtube_upload_path"] = _to_portable_path(p_upload_out)

    is_default_dir = Path(output_dir).resolve() == DEFAULT_OUTPUT_DIR.resolve()
    effective_cover = cover_output_path
    if effective_cover is None and is_default_dir:
        effective_cover = DEFAULT_COVER_PNG
    if effective_cover is not None:
        c_out = Path(effective_cover)
        src = spec_paths[first_id]
        _atomic_copy_file(src, c_out)
        primary_meta["cover_output_path"] = _to_portable_path(c_out)
        if first_upload_src.is_file():
            c_upload_out = (
                DEFAULT_COVER_YOUTUBE_UPLOAD_JPG
                if (cover_output_path is None and is_default_dir)
                else _default_youtube_upload_path(c_out)
            )
            _atomic_copy_file(first_upload_src, c_upload_out)
            primary_meta["cover_youtube_upload_path"] = _to_portable_path(c_upload_out)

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
        subtitle=first_spec.subtitle,
        output_path=fb_out,
        manifest_path=None,
        profile="facebook-1080p",
        bg_color=first_spec.bg_color,
        accent_color=first_spec.accent_color,
        primary_color=first_spec.primary_color,
        secondary_color=first_spec.secondary_color,
        subtitle_color=first_spec.subtitle_color,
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
        _atomic_copy_file(fb_out, fc_out)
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
        _atomic_write_text(
            mpath,
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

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
            "and update videos/iraq-digital-govt/thumbnails/manifest.json."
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
        default="editorial_skyline",
        choices=VALID_HERO_STYLES,
        help="Editorial photographic composition preset.",
    )
    parser.add_argument("--primary", default=None, help="Primary Arabic headline line 1 (<= 4 words).")
    parser.add_argument("--secondary", default=None, help="Secondary Arabic headline line 2 (<= 4 words).")
    parser.add_argument("--subtitle", default=DEFAULT_SUBTITLE, help="Subtitle pillars row matching modeg-bg.png.")
    parser.add_argument("--backdrop", default=None, help="Optional explicit 4K photographic backdrop image path.")
    parser.add_argument("--output", default=None, help="Output PNG path (single mode).")
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR), help="Output directory (A/B mode).")
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST_JSON), help="Optional JSON manifest path.")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_cli().parse_args(argv)
    single_override = any(
        (
            args.primary is not None,
            args.secondary is not None,
            args.output is not None,
            args.backdrop is not None,
            args.profile != DEFAULT_COVER_PROFILE,
            args.variant_id != "variant_a",
            args.hero_style != "editorial_skyline",
        )
    )
    if args.ab_variants or not single_override:
        meta = generate_ab_variants(
            output_dir=Path(args.output_dir),
            primary_output_path=Path(args.output) if args.output else DEFAULT_OUTPUT_PNG,
            manifest_path=Path(args.manifest) if args.manifest else None,
        )
    else:
        spec = ThumbnailSpec(
            variant_id=args.variant_id,
            hero_style=args.hero_style,
            question_primary=args.primary or DEFAULT_HEADLINE_LINE1,
            question_secondary=args.secondary or DEFAULT_HEADLINE_LINE2,
            subtitle=args.subtitle,
            backdrop_image_path=args.backdrop,
            output_path=Path(args.output) if args.output else DEFAULT_OUTPUT_PNG,
            manifest_path=Path(args.manifest) if args.manifest else None,
            profile=args.profile,
            include_logo=False,
        )
        meta = generate_thumbnail(spec)
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
