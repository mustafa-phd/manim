#!/usr/bin/env python3
"""MoDEG Indigo Institutional 4K 16:9 (3840x2160) Arabic Documentary Cover & Thumbnail Generator.

Matches the official Ministry of Digital Economy & Governance identity (`assets/emblems/modeg-bg.png`)
recast 1:1 onto deep platform indigo (`C.BG`) with a crisp pure-white square official emblem:
- Exact 4K 16:9 resolution (`3840x2160`) for YouTube, `1920x1080` for Facebook, and future-only `1080x1920`.
- Deep platform indigo (`C.BG`) canvas with subtle monochrome/indigo-tinted institutional
  relief texture (`assets/emblems/modeg-bg.png`) on the left ~48% fading smoothly into
  pure indigo toward center-right, plus the full-width Iraqi tricolor bar (~1.8% height) along the bottom.
- Official Ministry of Digital Economy & Governance emblem (`assets/emblems/modeg-icon.jpg`) placed on
  the right side inside a clean, crisp pure-white square (`clean_white_square`) with authentic official
  colors (no inversion, no obsidian glass darkening, no tinting).
- Thin vertical divider line between the right-side emblem and center-left Arabic text block.
- Configurable per-episode Arabic RTL display typography (loaded from `videos/<slug>/episode.json`
  `thumbnail.font_family`, e.g. `Kufam` for `iraq-digital-govt` matching the official Ministry cover,
  defaulting to `Noto Kufi Arabic` for future episodes — Pillow RAQM / HarfBuzz + FriBidi, zero fallback):
  `نحو اقتصاد رقمي` / `وحوكمة ذكية` + subtitle pillars row `التحول الرقمي  •  الحوكمة  •  الاقتصاد الرقمي`.
- Strictly NO channel logo: forbids `assets/brand/logo_nobg.svg`, `logo_nobg.png`, `logo_final.svg`,
  or any logo compositing.
- Programmatic WCAG 2.2 AA/AAA contrast verified at pixel level using canonical `theme.py` helpers.
- 10% safe margins (80% content zone) and bottom-right YouTube timestamp exclusion zone kept clean & dark.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

try:
    from pipeline.episode import (
        REPO_ROOT,
        load_episode_plugin as _load_episode_plugin,
        resolve_episode_dir,
    )
except ImportError:
    from episode import (
        REPO_ROOT,
        load_episode_plugin as _load_episode_plugin,
        resolve_episode_dir,
    )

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
_FONT_CACHE: dict[tuple[str, int, int], object] = {}
# Keyed by (resolved_path, st_size, st_mtime_ns, width, height) independently of hero_style
# so A/B/C variants sharing a 4K plate never decode/LANCZOS-resize it more than once.
_BACKDROP_CACHE_LOCK = threading.Lock()
_BACKDROP_CACHE: dict[tuple[str, int, int, int, int], object] = {}
_RENDERED_BACKDROP_CACHE: dict[tuple, tuple[object, str, str]] = {}
_EMBLEM_CACHE_LOCK = threading.Lock()
_EMBLEM_CACHE: dict[tuple[str, int, int, str, int, int], object] = {}


def clear_thumbnail_caches() -> None:
    """Clear in-memory font, backdrop, and emblem caches (useful for tests)."""
    with _FONT_CACHE_LOCK:
        _FONT_CACHE.clear()
    with _BACKDROP_CACHE_LOCK:
        _BACKDROP_CACHE.clear()
        _RENDERED_BACKDROP_CACHE.clear()
    with _EMBLEM_CACHE_LOCK:
        _EMBLEM_CACHE.clear()


_EPISODE_PLUGIN = _load_episode_plugin(repo_root=REPO_ROOT, required=False)
_EPISODE_THUMB = _EPISODE_PLUGIN.thumbnail if _EPISODE_PLUGIN is not None else None

OFFICIAL_MODEG_EMBLEM = (
    REPO_ROOT / _EPISODE_THUMB.emblem_path
    if (_EPISODE_THUMB is not None and _EPISODE_THUMB.emblem_path)
    else REPO_ROOT / "assets" / "emblems" / "emblem.png"
)
OFFICIAL_MODEG_BANNER = (
    REPO_ROOT / _EPISODE_THUMB.banner_path
    if (_EPISODE_THUMB is not None and _EPISODE_THUMB.banner_path)
    else REPO_ROOT / "assets" / "emblems" / "banner.png"
)
OFFICIAL_MINISTRY_EMBLEM = OFFICIAL_MODEG_EMBLEM

DEFAULT_PLATE_SKYLINE = OFFICIAL_MODEG_BANNER
DEFAULT_PLATE_ORBITAL = OFFICIAL_MODEG_BANNER
DEFAULT_PLATE_HERITAGE = OFFICIAL_MODEG_BANNER

DEFAULT_OUTPUT_DIR = resolve_episode_dir(repo_root=REPO_ROOT) / "thumbnails"
DEFAULT_OUTPUT_PNG = DEFAULT_OUTPUT_DIR / "youtube_4k.png"
DEFAULT_FACEBOOK_OUTPUT_PNG = DEFAULT_OUTPUT_DIR / "facebook_1080p.png"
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
    """Compute safe content box for 16:9 covers (10% margins)."""
    mx = int(width * 0.10)
    my = int(height * 0.10)
    return (mx, my, width - mx, height - my)


def compute_tricolor_bar_height(height: int) -> int:
    """Compute bottom Iraqi flag tricolor stripe height (~1.8% of frame height, matching modeg-bg.png)."""
    return max(6, int(round(height * 0.018)))


@dataclass(frozen=True)
class LandscapeCoverLayout:
    """Balanced 16:9 institutional cover geometry matching `assets/emblems/modeg-bg.png`.

    Centers the white Ministry emblem card and Arabic headline/subtitle block vertically
    within the usable area above the bottom Iraqi flag tricolor stripe, with equal top,
    bottom (above tricolor stripe), and right outer margins.
    """

    width: int
    height: int
    scale: float
    tricolor_bar_height: int
    usable_height: int
    outer_margin: int
    emblem_width: int
    emblem_height: int
    emblem_left_x: int
    emblem_top_y: int
    emblem_right_x: int
    emblem_bottom_y: int
    gap_to_emblem: int
    text_right_x: int
    text_max_width: int
    hero_center_y: int
    block_min_top_y: int


def compute_landscape_cover_layout(
    width: int,
    height: int,
    *,
    profile: str = DEFAULT_COVER_PROFILE,
    outer_margin_ratio: float = 0.095,
    emblem_aspect_ratio: float = 0.92,
) -> LandscapeCoverLayout:
    """Compute clean, balanced 16:9 cover coordinates with equal margins above the tricolor bar."""
    scale = width / float(THUMB_WIDTH)
    safe_box = compute_safe_box(width, height, profile=profile)
    bar_h = compute_tricolor_bar_height(height)
    usable_h = height - bar_h
    outer_margin = max(16, int(round(height * outer_margin_ratio)))

    emblem_h = max(180, usable_h - 2 * outer_margin)
    emblem_w = max(168, int(round(emblem_h * emblem_aspect_ratio)))
    emblem_top_y = outer_margin
    emblem_bottom_y = emblem_top_y + emblem_h
    emblem_right_x = width - outer_margin
    emblem_left_x = emblem_right_x - emblem_w

    gap_to_emblem = int(round(180 * scale))
    text_right_x = emblem_left_x - gap_to_emblem
    text_max_width = max(int(round(640 * scale)), text_right_x - safe_box[0])
    hero_center_y = (emblem_top_y + emblem_bottom_y) // 2
    block_min_top_y = safe_box[1] + int(round(24 * scale))

    return LandscapeCoverLayout(
        width=width,
        height=height,
        scale=scale,
        tricolor_bar_height=bar_h,
        usable_height=usable_h,
        outer_margin=outer_margin,
        emblem_width=emblem_w,
        emblem_height=emblem_h,
        emblem_left_x=emblem_left_x,
        emblem_top_y=emblem_top_y,
        emblem_right_x=emblem_right_x,
        emblem_bottom_y=emblem_bottom_y,
        gap_to_emblem=gap_to_emblem,
        text_right_x=text_right_x,
        text_max_width=text_max_width,
        hero_center_y=hero_center_y,
        block_min_top_y=block_min_top_y,
    )


def compute_timestamp_exclusion_box(
    width: int,
    height: int,
    profile: str = DEFAULT_COVER_PROFILE,
) -> tuple[int, int, int, int]:
    """Compute platform UI / timestamp exclusion box scaled to target resolution.

    Covers YouTube's bottom-right duration badge overlay (~22% width x ~14%+ height).
    """
    tx0 = int(round(width * 0.78))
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

# Episode banner copy loaded from videos/<episode>/episode.json
DEFAULT_HEADLINE_LINE1 = (
    _EPISODE_THUMB.headline_line1
    if (_EPISODE_THUMB is not None and _EPISODE_THUMB.headline_line1)
    else ""
)
DEFAULT_HEADLINE_LINE2 = (
    _EPISODE_THUMB.headline_line2
    if (_EPISODE_THUMB is not None and _EPISODE_THUMB.headline_line2)
    else ""
)
DEFAULT_SUBTITLE_PILLARS: tuple[str, ...] = (
    tuple(_EPISODE_THUMB.subtitle_pillars)
    if (_EPISODE_THUMB is not None and _EPISODE_THUMB.subtitle_pillars)
    else ()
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

# Bottom-right YouTube timestamp exclusion zone (~22% width x ~18.5% height; kept strictly clear of text & emblem)
TIMESTAMP_EXCLUSION_BOX = (int(round(THUMB_WIDTH * 0.78)), 1760, THUMB_WIDTH, THUMB_HEIGHT)

# Editorial brevity & quality constants
MAX_HEADLINE_WORDS_PER_LINE = 4
MAX_TOTAL_COVER_WORDS = 7

_DIACRITICS_RE = re.compile(
    r"[\u064B-\u0652\u0670\u06D6-\u06DC\u06DF-\u06E4\u06E7\u06E8\u06EA-\u06ED]"
)
_WESTERN_DIGIT_RE = re.compile(r"[0-9]")
_EASTERN_ARABIC_DIGIT_RE = re.compile(r"[\u0660-\u0669]")
_FORBIDDEN_LOGO_PATTERNS = ("logo", "brand/", "brand\\")

HERO_RENDER_MODE = (
    _EPISODE_THUMB.hero_render_mode
    if (_EPISODE_THUMB is not None and _EPISODE_THUMB.hero_render_mode)
    else "institutional_indigo_identity"
)
EMBLEM_STYLE = "clean_white_square"
VALID_HERO_STYLES = (
    "editorial_orbital",
    "editorial_skyline",
    "editorial_heritage",
    # Backward-compatible CLI aliases mapped to the institutional indigo identity
    "modeg_babylon_gate",
    "medallion",
    "stat_gauge",
    "comparison_bars",
)
_HERO_STYLE_ALIASES: dict[str, str] = {
    "modeg_babylon_gate": "editorial_orbital",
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


try:
    from pipeline.common import _atomic_write_text
except ImportError:
    from common import _atomic_write_text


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


def _save_png_within_budget(
    rgb_img: Image.Image,
    dest: Path,
    *,
    max_bytes: int | None = None,
) -> int:
    """Save a crisp PNG atomically, staying within ``max_bytes`` when requested.

    1. Writes lossless compressed PNG (`compress_level=9, optimize=True`).
    2. When ``max_bytes`` is set and exceeded, optimizes via ``pngquant``
       (`--quality=85-98` down to `65-90`, `--speed 1 --strip`) if available,
       falling back cleanly to portable Pillow 256-color quantization
       (`FASTOCTREE` / `MEDIANCUT` + `optimize=True`).
    """
    dest_path = Path(dest)
    size_bytes = _atomic_save_pil_image(
        rgb_img,
        dest_path,
        format="PNG",
        compress_level=9,
        optimize=True,
    )
    if max_bytes is None or size_bytes <= max_bytes:
        return size_bytes

    pngquant_bin = shutil.which("pngquant")
    if pngquant_bin:
        for qual in ("85-98", "75-95", "65-90"):
            tmp_out: Path | None = None
            try:
                with tempfile.NamedTemporaryFile(
                    dir=dest_path.parent,
                    prefix=f".{dest_path.name}.pq.",
                    suffix=".png",
                    delete=False,
                ) as fh:
                    tmp_out = Path(fh.name)
                res = subprocess.run(
                    [
                        pngquant_bin,
                        f"--quality={qual}",
                        "--speed",
                        "1",
                        "--strip",
                        "--force",
                        "--output",
                        str(tmp_out),
                        "--",
                        str(dest_path),
                    ],
                    capture_output=True,
                    check=False,
                    timeout=60,
                )
                if res.returncode == 0 and tmp_out.is_file():
                    cand_size = tmp_out.stat().st_size
                    if cand_size <= max_bytes:
                        os.chmod(tmp_out, 0o644)
                        os.replace(tmp_out, dest_path)
                        tmp_out = None
                        return cand_size
            except Exception:
                pass
            finally:
                if tmp_out is not None and tmp_out.exists():
                    try:
                        tmp_out.unlink()
                    except OSError:
                        pass

    best_bytes: bytes | None = None
    attempts = (
        (256, Image.Quantize.FASTOCTREE, Image.Dither.FLOYDSTEINBERG),
        (256, Image.Quantize.FASTOCTREE, Image.Dither.NONE),
        (192, Image.Quantize.FASTOCTREE, Image.Dither.NONE),
        (256, Image.Quantize.MEDIANCUT, Image.Dither.NONE),
        (160, Image.Quantize.MEDIANCUT, Image.Dither.NONE),
    )
    for colors, method, dither in attempts:
        q_img = rgb_img.quantize(colors=colors, method=method, dither=dither)
        buf = io.BytesIO()
        q_img.save(buf, format="PNG", compress_level=9, optimize=True)
        raw = buf.getvalue()
        if best_bytes is None or len(raw) < len(best_bytes):
            best_bytes = raw
        if len(raw) <= max_bytes:
            return _atomic_write_bytes(dest_path, raw)

    if best_bytes is not None and len(best_bytes) < size_bytes:
        return _atomic_write_bytes(dest_path, best_bytes)
    return size_bytes


def _assert_external_upload_dest(dest: Path) -> Path:
    """Ensure optional YouTube upload JPEG exports target an explicit path outside `thumbnails/`."""
    dest_path = Path(dest)
    resolved = dest_path.resolve()
    default_thumbs = DEFAULT_OUTPUT_DIR.resolve()
    if resolved == default_thumbs or default_thumbs in resolved.parents:
        raise ValueError(
            f"Refusing to write YouTube upload JPEG inside canonical thumbnails directory ({dest_path}). "
            "The thumbnails/ directory permits ONLY youtube_4k.png and facebook_1080p.png; "
            "pass an explicit external destination path outside thumbnails/."
        )
    if any(p.name.lower() == "thumbnails" for p in resolved.parents):
        raise ValueError(
            f"Refusing to write YouTube upload JPEG inside a thumbnails/ directory ({dest_path}). "
            "Pass an explicit external destination path outside thumbnails/."
        )
    return dest_path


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
    """Export an optional upload-ready JPEG guaranteed `<= max_bytes` (YouTube Studio 2.0 MB limit)
    to an explicit external path outside `thumbnails/`.

    Fast-paths at `max_quality` with 4:4:4 subsampling first so compliant covers finish in
    a single JPEG encode with zero wasted 1080p resize. Falls back to binary search, 4:2:0
    subsampling, and lazy 1080p LANCZOS downscale only if the input exceeds `max_bytes`.
    Writes atomically via temp file + `os.replace`.
    """
    _require_pillow()
    dest_path = _assert_external_upload_dest(dest)
    if max_bytes <= 0:
        raise ValueError(f"max_bytes must be positive, got {max_bytes}")
    rgb = img if img.mode == "RGB" else img.convert("RGB")

    def _search_candidate(candidate_img: Image.Image) -> tuple[bytes, int] | None:
        for subsampling, q_lo, q_hi in (
            (0, min_quality, max_quality),
            (2, min_quality, max_quality),
            (2, 20, max(20, min_quality - 1)),
        ):
            if q_lo > q_hi:
                continue
            # Fast path: try highest quality first (1 encode for the 99% case)
            hi_data = _encode_jpeg_bytes(candidate_img, quality=q_hi, subsampling=subsampling)
            if len(hi_data) <= max_bytes:
                return hi_data, q_hi
            if q_lo == q_hi:
                continue
            # Fail fast to next tier if even q_lo exceeds max_bytes
            lo_data = _encode_jpeg_bytes(candidate_img, quality=q_lo, subsampling=subsampling)
            if len(lo_data) > max_bytes:
                continue
            found_bytes = lo_data
            found_q = q_lo
            lo, hi = q_lo + 1, q_hi - 1
            while lo <= hi:
                mid = (lo + hi) // 2
                data = _encode_jpeg_bytes(candidate_img, quality=mid, subsampling=subsampling)
                if len(data) <= max_bytes:
                    found_bytes = data
                    found_q = mid
                    lo = mid + 1
                else:
                    hi = mid - 1
            return found_bytes, found_q
        return None

    best_bytes: bytes | None = None
    best_quality = min_quality
    out_w, out_h = rgb.size

    found = _search_candidate(rgb)
    if found is not None:
        best_bytes, best_quality = found
    elif rgb.size != (FACEBOOK_THUMB_WIDTH, FACEBOOK_THUMB_HEIGHT):
        # Lazy 1080p downscale ONLY when all 4K encoding tiers exceed max_bytes
        resized = rgb.resize((FACEBOOK_THUMB_WIDTH, FACEBOOK_THUMB_HEIGHT), Image.Resampling.LANCZOS)
        found = _search_candidate(resized)
        if found is not None:
            best_bytes, best_quality = found
            out_w, out_h = resized.size

    if best_bytes is None:
        raise ValueError(
            f"Unable to encode YouTube upload JPEG within max_bytes={max_bytes}."
        )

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
# Defaults to Noto Kufi Arabic; episodes may override via thumbnail.font_family
# (e.g., Kufam specifically for iraq-digital-govt to match the Ministry cover).
# ---------------------------------------------------------------------------
REQUIRED_FONT_FAMILY = AR_FONT
DEFAULT_COVER_FONT_FAMILY = (
    _EPISODE_THUMB.font_family
    if (_EPISODE_THUMB is not None and _EPISODE_THUMB.font_family)
    else REQUIRED_FONT_FAMILY
)
DEFAULT_SUBPROCESS_TIMEOUT = 30


def resolve_episode_cover_font_family(
    episode: str | Path | None = None,
    *,
    repo_root: Path = REPO_ROOT,
) -> str:
    """Resolve the configured cover font family from ``videos/<episode>/episode.json``.

    Returns ``thumbnail.font_family`` when configured for an episode (e.g. ``Kufam``
    for ``iraq-digital-govt``) and defaults cleanly to ``Noto Kufi Arabic`` for
    episodes without an explicit cover font override.
    """
    plugin = _load_episode_plugin(episode, repo_root=repo_root, required=False)
    if plugin is not None and plugin.thumbnail.font_family:
        return plugin.thumbnail.font_family
    return REQUIRED_FONT_FAMILY


def _is_valid_noto_kufi_path(path: Path) -> bool:
    return path.is_file() and "notokufiarabic" in path.name.lower()


def _normalized_font_token(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(name or "").lower())


def resolve_cover_font_bold(
    font_family: str | None = None,
    search_paths: Sequence[Path] | None = None,
) -> Path:
    """Resolve the Bold TrueType/OpenType font file for a configured cover ``font_family``."""
    family = str(font_family or REQUIRED_FONT_FAMILY).strip() or REQUIRED_FONT_FAMILY
    if family.lower() == REQUIRED_FONT_FAMILY.lower():
        return resolve_noto_kufi_bold(search_paths=search_paths)

    token = _normalized_font_token(family)
    candidates: list[Path] = []
    if search_paths is not None:
        candidates.extend(Path(p) for p in search_paths)
    fonts_dir = REPO_ROOT / "assets" / "fonts"
    if fonts_dir.is_dir():
        candidates.extend(sorted(fonts_dir.glob("*.ttf")))
        candidates.extend(sorted(fonts_dir.glob("*.otf")))

    matching = [
        p for p in candidates
        if p.is_file() and token and token in _normalized_font_token(p.stem)
    ]
    if matching:
        bold_matches = [p for p in matching if "bold" in p.stem.lower()]
        return bold_matches[0] if bold_matches else matching[0]

    try:
        out = subprocess.check_output(
            ["fc-match", "-f", "%{family}\t%{file}\n", f"{family}:style=Bold"],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=DEFAULT_SUBPROCESS_TIMEOUT,
        ).strip()
    except Exception as exc:
        raise FileNotFoundError(
            f"Cover font family {family!r} Bold font not found (fc-match unavailable: {exc})."
        ) from exc

    if "\t" in out:
        raw_family, raw_file = out.split("\t", 1)
        families = [f.strip().lower() for f in raw_family.split(",") if f.strip()]
        matched = Path(raw_file.strip())
        if family.lower() in families and matched.is_file():
            return matched

    raise FileNotFoundError(
        f"Cover font family {family!r} Bold font not found (fontconfig resolved {out!r})."
    )


def load_cover_font(
    font_path: Path,
    size: int,
    *,
    font_family: str | None = None,
    weight: int = 700,
) -> ImageFont.FreeTypeFont:
    """Load a verified TrueType/OpenType Arabic cover font with Pillow RAQM shaping and caching."""
    family = str(font_family or REQUIRED_FONT_FAMILY).strip() or REQUIRED_FONT_FAMILY
    path = Path(font_path)
    if family.lower() == REQUIRED_FONT_FAMILY.lower():
        return load_noto_kufi_font(path, size)

    _require_pillow()
    weight_int = int(weight)
    cache_key = (str(path), int(size), weight_int)
    with _FONT_CACHE_LOCK:
        cached = _FONT_CACHE.get(cache_key)
    if cached is not None:
        return cached  # type: ignore[return-value]
    if not path.is_file():
        raise FileNotFoundError(f"Cover font file does not exist: {path}")
    font = ImageFont.truetype(str(path), size=int(size), layout_engine=ImageFont.Layout.RAQM)
    try:
        axes = font.get_variation_axes()
        if axes:
            axis = axes[0]
            clamped = max(int(axis.get("minimum", 400)), min(int(axis.get("maximum", 900)), weight_int))
            font.set_variation_by_axes([clamped])
    except (AttributeError, OSError, ValueError):
        pass
    loaded_family = str(font.getname()[0] or "").strip()
    if loaded_family.lower() != family.lower():
        raise ValueError(
            f"Cover font mismatch: loaded {loaded_family!r} from {path}, expected {family!r}."
        )
    with _FONT_CACHE_LOCK:
        if len(_FONT_CACHE) >= 128:
            _FONT_CACHE.clear()
        _FONT_CACHE[cache_key] = font
    return font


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
    cache_key = (str(path), int(size), 700)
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

    variant_id: str = "variant_b"
    hero_style: str = "editorial_orbital"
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
    accent_color: str = GOLD
    primary_color: str = PURE_WHITE
    secondary_color: str = GOLD
    subtitle_color: str = CREAM
    hero_metric_text: str | None = None
    # Deprecated optional icon paths: never rendered (zero clip-art), still validated against logo leaks
    icon_path: str | None = None
    secondary_icon_path: str | None = None
    backdrop_image_path: str | None = None
    font_family: str = REQUIRED_FONT_FAMILY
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


def build_canonical_cover_spec(
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    *,
    profile: str = DEFAULT_COVER_PROFILE,
    output_path: Path | None = None,
    upload_output_path: Path | None = None,
    episode: str | Path | None = None,
    font_family: str | None = None,
) -> ThumbnailSpec:
    """Return the canonical Variant B cover spec (Babylon/Ishtar Gate relief on deep indigo + Iraqi tricolor bottom bar).

    Enforces the strict two-cover contract inside `thumbnails/`:
    - `youtube-4k` -> `youtube_4k.png` (`3840x2160`)
    - `facebook-1080p` -> `facebook_1080p.png` (`1920x1080`)
    No `youtube_upload.jpg` is generated inside `thumbnails/`; `upload_output_path` is honored
    only when explicitly passed by a caller targeting an external path outside `thumbnails/`.
    """
    out_dir = Path(output_dir)
    orbital_rel = _to_portable_path(DEFAULT_PLATE_ORBITAL)
    resolved_upload = _assert_external_upload_dest(upload_output_path) if upload_output_path is not None else None
    resolved_font = (
        str(font_family).strip()
        if (font_family is not None and str(font_family).strip())
        else resolve_episode_cover_font_family(episode)
    )
    if profile == "facebook-1080p":
        resolved_out = Path(output_path) if output_path is not None else out_dir / "facebook_1080p.png"
        vid = "facebook_1080p"
    else:
        resolved_out = Path(output_path) if output_path is not None else out_dir / "youtube_4k.png"
        vid = "youtube_4k"
    return ThumbnailSpec(
        variant_id=vid,
        hero_style="editorial_orbital",
        question_primary=DEFAULT_HEADLINE_LINE1,
        question_secondary=DEFAULT_HEADLINE_LINE2,
        subtitle=DEFAULT_SUBTITLE,
        primary_color=PURE_WHITE,
        secondary_color=GOLD,
        subtitle_color=CREAM,
        accent_color=GOLD,
        backdrop_image_path=orbital_rel,
        output_path=resolved_out,
        upload_output_path=resolved_upload,
        manifest_path=None,
        profile=profile,
        font_family=resolved_font,
        include_logo=False,
    )


def build_default_ab_specs(output_dir: Path = DEFAULT_OUTPUT_DIR) -> tuple[ThumbnailSpec, ...]:
    """Return the canonical dual-platform cover specs (YouTube 4K + Facebook 1080p, Variant B only)."""
    return (
        build_canonical_cover_spec(output_dir=output_dir, profile="youtube-4k"),
        build_canonical_cover_spec(output_dir=output_dir, profile="facebook-1080p"),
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
    is_modeg_banner = resolved == OFFICIAL_MODEG_BANNER.resolve()
    if is_modeg_banner:
        # Trim the source banner's bottom tricolor bar (~2.5%) and left-align the 16:9 crop
        # so the complete Babylon / Ishtar Gate architectural relief on the left is preserved.
        crop_h = max(1, int(round(ih * 0.975)))
        im = im.crop((0, 0, iw, crop_h))
        iw, ih = im.size
    target_aspect = target_w / float(target_h)
    cur_aspect = iw / float(max(1, ih))
    if cur_aspect > target_aspect:
        new_w = max(1, int(round(ih * target_aspect)))
        x0 = 0 if is_modeg_banner else (iw - new_w) // 2
        im = im.crop((x0, 0, min(iw, x0 + new_w), ih))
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


def _build_editorial_backdrop(
    width: int,
    height: int,
    bg_hex: str,
    hero_style: str = "editorial_orbital",
    backdrop_image_path: str | None = None,
    orientation: str = "landscape",
) -> tuple[Image.Image, str, str]:
    """Render the platform indigo institutional backdrop with Babylon / Ishtar Gate relief texture.

    Isolates the Babylon / Ishtar Gate architectural relief from `assets/emblems/modeg-bg.png`
    (stripping embedded chromatic Arabic text) and recasts it onto deep platform indigo (`C.BG`):
    - Landscape (`16:9`): clean gold-tinted Babylon / Ishtar Gate relief on the left fading smoothly
      into pure deep platform indigo toward center-right, with the full-width Iraqi flag tricolor
      footer bar (~1.8% height: black / green / red) and clean dark bottom-right timestamp zone.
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

    # Extract clean monochrome architectural/orbital relief luminance with refined tonal contrast
    lum = (
        0.299 * raw_arr[:, :, 0]
        + 0.587 * raw_arr[:, :, 1]
        + 0.114 * raw_arr[:, :, 2]
    ) / 255.0
    is_modeg_banner = resolved_photo == OFFICIAL_MODEG_BANNER.resolve()
    if is_modeg_banner:
        # modeg-bg.png has neutral greyscale Babylon/Ishtar Gate relief (chroma <= 12) plus saturated
        # blue embedded Arabic copy (chroma up to ~153); strip chromatic text pixels (dilated for AA
        # edges) and invert light-on-white relief so only the clean Ishtar Gate carvings tint indigo.
        chroma = raw_arr.max(axis=2) - raw_arr.min(axis=2)
        text_mask_img = Image.fromarray(((chroma > 14.0) * 255).astype(np.uint8), mode="L").filter(
            ImageFilter.MaxFilter(size=max(5, int(round(11 * (width / float(THUMB_WIDTH)))) | 1))
        )
        text_mask = np.asarray(text_mask_img, dtype=np.uint8) > 0
        neutral_left = (~text_mask[: int(height * 0.95), : int(width * 0.45)])
        left_lum = lum[: int(height * 0.95), : int(width * 0.45)]
        sample_lum = left_lum[neutral_left] if neutral_left.any() else lum.ravel()
        p_low = float(np.percentile(sample_lum, 2))
        p_high = float(np.percentile(sample_lum, 92))
        # Normalized-convolution fill so masked text pixels adopt the surrounding Babylon brick tone
        # instead of punching a flat dark silhouette or ghost text into the architectural relief.
        valid = (~text_mask).astype(np.float32)
        infill_radius = max(8.0, 26.0 * (width / float(THUMB_WIDTH)))
        bg_num = np.asarray(
            _fast_blur(Image.fromarray((lum * valid * 255.0).astype(np.uint8), mode="L"), radius=infill_radius),
            dtype=np.float32,
        ) / 255.0
        bg_den = np.asarray(
            _fast_blur(Image.fromarray((valid * 255.0).astype(np.uint8), mode="L"), radius=infill_radius),
            dtype=np.float32,
        ) / 255.0
        local_bg = np.where(bg_den > 0.05, bg_num / np.maximum(bg_den, 0.05), p_high)
        clean_lum = np.where(text_mask, local_bg, lum)
        relief = np.clip((p_high - clean_lum) / max(0.05, p_high - p_low), 0.0, 1.0) ** 0.92
    else:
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
        relief_strength = 0.16
        relief_tint = np.array([154.0, 122.0, 232.0], dtype=np.float32)
        max_alpha = 0.18

    if is_portrait:
        fade_y = 1.0 - _smoothstep(0.18, 0.56, yn)
        fade_x = 1.0 - _smoothstep(0.35, 0.92, xn) * 0.45
        top_soft = 0.60 + 0.40 * _smoothstep(0.0, 0.10, yn)
        mask_small = np.clip(fade_y * fade_x * top_soft * relief_strength, 0.0, max_alpha)
    elif canonical == "editorial_orbital":
        # Babylon / Ishtar Gate warm golden relief across left ~48%; top-left corner kept pure indigo
        fade_x = 1.0 - _smoothstep(0.14, 0.48, xn)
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
        bar_h = compute_tricolor_bar_height(height)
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
    """Load official MoDEG emblem in authentic original colors on pure white without tinting (cached by stat+hash)."""
    if not emblem_path.is_file():
        return None
    resolved = emblem_path.resolve()
    try:
        st = resolved.stat()
        digest = hashlib.sha256(resolved.read_bytes()).hexdigest()[:16]
    except OSError:
        return None
    cache_key = (str(resolved), int(st.st_size), int(st.st_mtime_ns), digest, int(max_w), int(max_h))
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
# Unified RTL Arabic Cover Typography & Baseline Engine (Built from Scratch)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class TextRun:
    """Single shaped RTL Arabic text run anchored on a line's typographic baseline."""

    text: str
    font: ImageFont.FreeTypeFont
    fill_hex: str
    anchor_x: int
    baseline_y: int
    bbox: tuple[int, int, int, int]
    rel_bbox: tuple[int, int, int, int]
    shadow_scale: float


@dataclass(frozen=True)
class DotSeparator:
    """Vector bullet separator optically positioned relative to a line's typographic baseline."""

    cx: int
    cy: int
    radius: int
    fill_hex: str


@dataclass(frozen=True)
class TypographicLine:
    """Single horizontal RTL line where every run shares one mathematical typographic baseline."""

    role: str
    font: ImageFont.FreeTypeFont
    baseline_y: int
    runs: tuple[TextRun, ...]
    separators: tuple[DotSeparator, ...]
    bbox: tuple[int, int, int, int]
    fill_hex: str


class ArabicCoverTypographyEngine:
    """Unified RTL Arabic cover typography engine with strict shared-baseline anchoring.

    All glyph measurement and rendering uses Pillow RAQM (`direction='rtl'`, `language='ar'`,
    `anchor='rs'`), placing every run on a line onto one exact mathematical `baseline_y`.
    Layout is computed once into immutable `TypographicLine` objects before any pixels are
    drawn, guaranteeing 1:1 agreement between pre-render WCAG contrast sampling and final ink.
    """

    _RAQM_KWARGS: dict[str, object] = {
        "direction": "rtl",
        "language": "ar",
        "anchor": "rs",
    }

    def __init__(self, font_path: Path, *, font_family: str | None = None) -> None:
        self.font_path = Path(font_path)
        self.font_family = str(font_family or REQUIRED_FONT_FAMILY).strip() or REQUIRED_FONT_FAMILY

    def measure_run(
        self,
        probe: ImageDraw.ImageDraw,
        text: str,
        font: ImageFont.FreeTypeFont,
    ) -> tuple[int, int, int, int]:
        """Measure relative ink bounding box for RTL Arabic text anchored at `(0, 0)` on its baseline."""
        rel = probe.textbbox((0, 0), text, font=font, **self._RAQM_KWARGS)
        return (int(rel[0]), int(rel[1]), int(rel[2]), int(rel[3]))

    def fit_line_runs(
        self,
        probe: ImageDraw.ImageDraw,
        runs_text: Sequence[str],
        start_size: int,
        min_size: int,
        max_width: int,
        *,
        step: int = 6,
        dot_radius: int = 0,
        dot_gap: int = 0,
        weight: int = 700,
    ) -> tuple[ImageFont.FreeTypeFont, list[tuple[int, int, int, int]]]:
        """Find the largest configured cover font size fitting all runs + separators within `max_width`."""
        if not runs_text:
            raise ValueError("fit_line_runs requires at least one text run.")

        sep_total_w = max(0, len(runs_text) - 1) * (2 * dot_gap + 2 * dot_radius)

        if start_size <= min_size:
            font = load_cover_font(self.font_path, size=min_size, font_family=self.font_family, weight=weight)
            return font, [self.measure_run(probe, t, font) for t in runs_text]

        candidates = list(range(start_size, min_size - 1, -max(1, step)))
        if candidates[-1] != min_size:
            candidates.append(min_size)
        candidates.reverse()

        lo, hi = 0, len(candidates) - 1
        best_font: ImageFont.FreeTypeFont | None = None
        best_rels: list[tuple[int, int, int, int]] | None = None

        while lo <= hi:
            mid = (lo + hi) // 2
            size = candidates[mid]
            font = load_cover_font(self.font_path, size=size, font_family=self.font_family, weight=weight)
            rels = [self.measure_run(probe, t, font) for t in runs_text]
            total_w = sum(r[2] - r[0] for r in rels) + sep_total_w
            if total_w <= max_width:
                best_font = font
                best_rels = rels
                lo = mid + 1
            else:
                hi = mid - 1

        if best_font is not None and best_rels is not None:
            return best_font, best_rels

        fallback_font = load_cover_font(self.font_path, size=min_size, font_family=self.font_family, weight=weight)
        return fallback_font, [self.measure_run(probe, t, fallback_font) for t in runs_text]

    def layout_line(
        self,
        *,
        role: str,
        runs_text: Sequence[str],
        font: ImageFont.FreeTypeFont,
        rel_bboxes: Sequence[tuple[int, int, int, int]],
        right_x: int,
        top_y: int,
        fill_hex: str,
        shadow_scale: float,
        dot_hex: str | None = None,
        dot_radius: int = 0,
        dot_gap: int = 0,
    ) -> TypographicLine:
        """Position all runs on a single unified mathematical baseline `baseline_y` right-to-left."""
        min_rel_top = min(r[1] for r in rel_bboxes)
        baseline_y = int(top_y - min_rel_top)
        dot_cy = baseline_y - int(round(abs(min_rel_top) * 0.22))

        cur_right = int(right_x)
        runs: list[TextRun] = []
        separators: list[DotSeparator] = []

        for idx, (text, rel) in enumerate(zip(runs_text, rel_bboxes)):
            anchor_x = int(cur_right - rel[2])
            bbox = (
                int(anchor_x + rel[0]),
                int(baseline_y + rel[1]),
                int(anchor_x + rel[2]),
                int(baseline_y + rel[3]),
            )
            runs.append(
                TextRun(
                    text=text,
                    font=font,
                    fill_hex=fill_hex,
                    anchor_x=anchor_x,
                    baseline_y=baseline_y,
                    bbox=bbox,
                    rel_bbox=rel,
                    shadow_scale=shadow_scale,
                )
            )
            cur_right = bbox[0]
            if idx < len(runs_text) - 1 and dot_hex is not None and dot_radius > 0:
                dot_cx = cur_right - dot_gap - dot_radius
                separators.append(
                    DotSeparator(
                        cx=int(dot_cx),
                        cy=int(dot_cy),
                        radius=int(dot_radius),
                        fill_hex=dot_hex,
                    )
                )
                cur_right = dot_cx - dot_radius - dot_gap

        union_bbox = (
            min(r.bbox[0] for r in runs),
            min(r.bbox[1] for r in runs),
            max(r.bbox[2] for r in runs),
            max(r.bbox[3] for r in runs),
        )
        return TypographicLine(
            role=role,
            font=font,
            baseline_y=baseline_y,
            runs=tuple(runs),
            separators=tuple(separators),
            bbox=union_bbox,
            fill_hex=fill_hex,
        )

    def layout_cover_block(
        self,
        probe: ImageDraw.ImageDraw,
        *,
        q1_text: str,
        q2_text: str,
        subtitle_text: str,
        right_x: int,
        max_width: int,
        center_y: int,
        min_top_y: int,
        scale: float,
        primary_color: str,
        secondary_color: str,
        subtitle_color: str,
        accent_color: str,
        q1_start: int,
        q1_min: int,
        q2_start: int,
        q2_min: int,
        sub_start: int,
        sub_min: int,
        gap_lines: int,
        sub_gap: int,
    ) -> list[TypographicLine]:
        """Measure and lay out the complete 2-or-3-line Arabic cover typography block."""
        font_q1, rels_q1 = self.fit_line_runs(
            probe, [q1_text], start_size=q1_start, min_size=q1_min, max_width=max_width, step=6, weight=700
        )
        font_q2, rels_q2 = self.fit_line_runs(
            probe, [q2_text], start_size=q2_start, min_size=q2_min, max_width=max_width, step=6, weight=700
        )
        h1 = rels_q1[0][3] - rels_q1[0][1]
        h2 = rels_q2[0][3] - rels_q2[0][1]

        sub_parts = [
            _prepare_pil_kufi_render_text(normalize_arabic_thumbnail_text(part))
            for part in subtitle_text.split("•")
            if part.strip()
        ]
        dot_radius = max(3, int(round(9 * scale)))
        dot_gap = max(14, int(round(46 * scale)))

        font_sub: ImageFont.FreeTypeFont | None = None
        rels_sub: list[tuple[int, int, int, int]] = []
        h_sub = 0
        if sub_parts:
            font_sub, rels_sub = self.fit_line_runs(
                probe,
                sub_parts,
                start_size=sub_start,
                min_size=sub_min,
                max_width=max_width,
                step=4,
                dot_radius=dot_radius,
                dot_gap=dot_gap,
                weight=600,
            )
            h_sub = max(r[3] for r in rels_sub) - min(r[1] for r in rels_sub)

        total_text_h = h1 + gap_lines + h2 + (sub_gap + h_sub if sub_parts else 0)
        q1_top = max(int(min_top_y), int(center_y - total_text_h // 2))

        line_q1 = self.layout_line(
            role="question_primary",
            runs_text=[q1_text],
            font=font_q1,
            rel_bboxes=rels_q1,
            right_x=right_x,
            top_y=q1_top,
            fill_hex=primary_color,
            shadow_scale=scale,
        )
        line_q2 = self.layout_line(
            role="question_secondary",
            runs_text=[q2_text],
            font=font_q2,
            rel_bboxes=rels_q2,
            right_x=right_x,
            top_y=line_q1.bbox[3] + gap_lines,
            fill_hex=secondary_color,
            shadow_scale=scale,
        )
        lines = [line_q1, line_q2]

        if sub_parts and font_sub is not None:
            line_sub = self.layout_line(
                role="subtitle",
                runs_text=sub_parts,
                font=font_sub,
                rel_bboxes=rels_sub,
                right_x=right_x,
                top_y=line_q2.bbox[3] + sub_gap,
                fill_hex=subtitle_color,
                shadow_scale=scale * 0.72,
                dot_hex=accent_color,
                dot_radius=dot_radius,
                dot_gap=dot_gap,
            )
            lines.append(line_sub)

        return lines

    def render_line(self, canvas: Image.Image, line: TypographicLine) -> None:
        """Render a precomputed `TypographicLine` onto `canvas` with soft cinematic drop shadows."""
        for run in line.runs:
            pad = max(18, int(round(72 * run.shadow_scale)))
            sh_dx = max(2, int(round(6 * run.shadow_scale)))
            sh_dy = max(4, int(round(18 * run.shadow_scale)))
            sx0 = max(0, run.bbox[0] - pad)
            sy0 = max(0, run.bbox[1] - pad)
            sx1 = min(canvas.width, run.bbox[2] + pad + max(4, int(round(18 * run.shadow_scale))))
            sy1 = min(canvas.height, run.bbox[3] + pad + max(6, int(round(28 * run.shadow_scale))))
            sw, sh = max(1, sx1 - sx0), max(1, sy1 - sy0)

            shadow = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
            sd = ImageDraw.Draw(shadow)
            sd.text(
                (run.anchor_x - sx0 + sh_dx, run.baseline_y - sy0 + sh_dy),
                run.text,
                font=run.font,
                fill=(4, 1, 14, 195),
                **self._RAQM_KWARGS,
            )
            shadow = _fast_blur(shadow, radius=max(5.0, 24.0 * run.shadow_scale))
            canvas.alpha_composite(shadow, (sx0, sy0))

            fd = ImageDraw.Draw(canvas)
            fd.text(
                (run.anchor_x, run.baseline_y),
                run.text,
                font=run.font,
                fill=(*hex_to_rgb(run.fill_hex), 255),
                **self._RAQM_KWARGS,
            )

        if line.separators:
            draw = ImageDraw.Draw(canvas)
            for dot in line.separators:
                draw.ellipse(
                    (
                        dot.cx - dot.radius,
                        dot.cy - dot.radius,
                        dot.cx + dot.radius,
                        dot.cy + dot.radius,
                    ),
                    fill=(*hex_to_rgb(dot.fill_hex), 235),
                )


# ---------------------------------------------------------------------------
# Main Generator API (Single + Multi-Variant A/B/C + Platform Profiles)
# ---------------------------------------------------------------------------
def generate_thumbnail(spec: ThumbnailSpec) -> dict:
    """Generate a deterministic cinematic editorial documentary cover and verify WCAG."""
    _require_render_deps()
    spec.validate()
    eff_font_family = str(spec.font_family or REQUIRED_FONT_FAMILY).strip() or REQUIRED_FONT_FAMILY
    font_path = resolve_cover_font_bold(font_family=eff_font_family)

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

    probe_draw = ImageDraw.Draw(canvas)
    typography = ArabicCoverTypographyEngine(font_path, font_family=eff_font_family)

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

        avail_top = (emblem_box[3] + 54) if emblem_box else (safe_box[1] + 40)
        avail_bottom = safe_box[3] - 24
        block_center_y = (avail_top + avail_bottom) // 2
        block_min_top_y = avail_top
    else:
        layout = compute_landscape_cover_layout(width, height, profile=spec.profile)
        scale = layout.scale
        emblem_rel, emblem_box = _draw_ministry_emblem_crest(
            canvas,
            layout.emblem_right_x,
            layout.emblem_top_y,
            scale=scale,
            panel_width=layout.emblem_width,
            panel_height=layout.emblem_height,
        )

        # Center-left: right-aligned Arabic RTL headline + subtitle pillars matching modeg-bg.png
        text_right_x = (
            (emblem_box[0] - layout.gap_to_emblem) if emblem_box is not None else layout.text_right_x
        )
        text_max_width = max(int(round(640 * scale)), text_right_x - safe_box[0])

        q1_start = int(round((224 if count_cover_words(q1) <= 2 else 204) * scale))
        q2_start = int(round((214 if count_cover_words(q2) <= 3 else 196) * scale))
        min_q1 = max(48, int(round(124 * scale)))
        min_q2 = max(44, int(round(116 * scale)))
        gap_lines = max(20, int(round(68 * scale)))
        sub_gap = max(28, int(round(104 * scale)))
        sub_start = max(28, int(round(76 * scale)))
        sub_min = max(22, int(round(52 * scale)))

        block_center_y = (
            (emblem_box[1] + emblem_box[3]) // 2
            if emblem_box is not None
            else layout.hero_center_y
        )
        block_min_top_y = layout.block_min_top_y

    # Plan all typographic lines on exact shared baselines before drawing any pixels
    planned_lines = typography.layout_cover_block(
        probe_draw,
        q1_text=q1_draw,
        q2_text=q2_draw,
        subtitle_text=sub_clean,
        right_x=text_right_x,
        max_width=text_max_width,
        center_y=block_center_y,
        min_top_y=block_min_top_y,
        scale=scale,
        primary_color=spec.primary_color,
        secondary_color=spec.secondary_color,
        subtitle_color=spec.subtitle_color,
        accent_color=spec.accent_color,
        q1_start=q1_start,
        q1_min=min_q1,
        q2_start=q2_start,
        q2_min=min_q2,
        sub_start=sub_start,
        sub_min=sub_min,
        gap_lines=gap_lines,
        sub_gap=sub_gap,
    )

    # Sample WCAG 2.2 contrast on clean pre-text background crops first
    for line in planned_lines:
        contrast_report[line.role] = float(
            round(measure_region_contrast(canvas, line.bbox, line.fill_hex), 2)
        )

    # Render all planned typographic lines deterministically from the immutable plan
    for line in planned_lines:
        typography.render_line(canvas, line)
        rendered_boxes[line.role] = line.bbox

    q1_box = rendered_boxes["question_primary"]
    q2_box = rendered_boxes["question_secondary"]
    sub_box = rendered_boxes.get("subtitle")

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

    if (
        HERO_RENDER_MODE != "modeg_indigo_identity"
        and emblem_box is not None
        and _boxes_intersect(emblem_box, ts_box)
    ):
        raise ValueError(
            f"Ministry emblem box {emblem_box} invades platform exclusion zone {ts_box}."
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
    png_budget = YOUTUBE_MAX_UPLOAD_BYTES if spec.profile == "youtube-4k" else None
    png_bytes = _save_png_within_budget(
        rgb_final,
        out_path,
        max_bytes=png_budget,
    )

    upload_meta: dict[str, object] = {}
    if spec.upload_output_path is not None:
        upload_dest = _assert_external_upload_dest(spec.upload_output_path)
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
        "font_family": eff_font_family,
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


def generate_platform_covers(
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    manifest_path: Path | None = DEFAULT_MANIFEST_JSON,
    *,
    youtube_output_path: Path | None = None,
    youtube_upload_path: Path | None = None,
    facebook_output_path: Path | None = None,
    episode: str | Path | None = None,
    font_family: str | None = None,
) -> dict:
    """Render the single canonical Variant B cover TWICE natively:
    1. YouTube 4K (`3840x2160`) -> `youtube_4k.png`
    2. Facebook 1080p (`1920x1080`) -> `facebook_1080p.png` (rendered natively, NOT downscaled)

    Enforces the strict two-cover rule inside `output_dir` (`videos/<slug>/thumbnails/`):
    only `youtube_4k.png` and `facebook_1080p.png` (plus `manifest.json`) are written there;
    optional `youtube_upload_path` JPEG export is permitted only to an explicit external path
    outside `thumbnails/`.
    """
    out_dir = Path(output_dir)
    yt_spec = build_canonical_cover_spec(
        output_dir=out_dir,
        profile="youtube-4k",
        output_path=youtube_output_path,
        upload_output_path=youtube_upload_path,
        episode=episode,
        font_family=font_family,
    )
    fb_spec = build_canonical_cover_spec(
        output_dir=out_dir,
        profile="facebook-1080p",
        output_path=facebook_output_path,
        episode=episode,
        font_family=font_family,
    )
    yt_meta = generate_thumbnail(yt_spec)
    fb_meta = generate_thumbnail(fb_spec)

    platform_covers = {
        "youtube-4k": dict(yt_meta),
        "facebook-1080p": dict(fb_meta),
    }

    manifest = {
        **yt_meta,
        "design_id": "variant_b",
        "native_dual_render": True,
        "has_tricolor_bar": True,
        "platform_covers": platform_covers,
    }

    if manifest_path is not None:
        mpath = Path(manifest_path)
        _atomic_write_text(
            mpath,
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    return manifest


def generate_ab_variants(
    specs: Sequence[ThumbnailSpec] | None = None,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    primary_output_path: Path | None = None,
    manifest_path: Path | None = DEFAULT_MANIFEST_JSON,
    cover_output_path: Path | None = None,
    facebook_output_path: Path | None = None,
    facebook_cover_output_path: Path | None = None,
) -> dict:
    """Backward-compatible wrapper invoking `generate_platform_covers` (Variant B YouTube 4K + Facebook 1080p).

    Note: Episode-root `cover*` outputs are permanently disabled; all covers live strictly under `thumbnails/`.
    """
    _ = (specs, cover_output_path, facebook_cover_output_path)
    return generate_platform_covers(
        output_dir=output_dir,
        manifest_path=manifest_path,
        youtube_output_path=primary_output_path,
        facebook_output_path=facebook_output_path,
    )


def _build_cli() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Generate Variant B Arabic documentary covers natively for YouTube 4K (3840x2160) "
            "and Facebook 1080p (1920x1080) inside videos/<slug>/thumbnails/."
        )
    )
    parser.add_argument(
        "--episode",
        default=None,
        help="Episode slug under videos/ or explicit episode directory (routes default output-dir/manifest to videos/<episode>/thumbnails/).",
    )
    parser.add_argument(
        "--ab-variants",
        action="store_true",
        help="Alias for generating canonical YouTube 4K + Facebook 1080p covers and updating manifest.json.",
    )
    parser.add_argument(
        "--profile",
        default=DEFAULT_COVER_PROFILE,
        choices=tuple(COVER_PROFILES.keys()),
        help="Target 16:9 platform cover profile (youtube-4k or facebook-1080p).",
    )
    parser.add_argument("--variant-id", default="variant_b", help="Variant identifier.")
    parser.add_argument(
        "--hero-style",
        default="editorial_orbital",
        choices=VALID_HERO_STYLES,
        help="Editorial composition preset.",
    )
    parser.add_argument("--primary", default=None, help="Primary Arabic headline line 1 (<= 4 words).")
    parser.add_argument("--secondary", default=None, help="Secondary Arabic headline line 2 (<= 4 words).")
    parser.add_argument("--subtitle", default=DEFAULT_SUBTITLE, help="Subtitle pillars row matching modeg-bg.png.")
    parser.add_argument("--backdrop", default=None, help="Optional explicit backdrop image path.")
    parser.add_argument(
        "--font-family",
        default=None,
        help="Optional cover font family override (defaults to episode.json thumbnail.font_family or Noto Kufi Arabic).",
    )
    parser.add_argument("--output", default=None, help="Output PNG path (single mode).")
    parser.add_argument("--output-dir", default=None, help="Output directory (dual-render mode; defaults to videos/<episode>/thumbnails).")
    parser.add_argument("--manifest", default=None, help="Optional JSON manifest path (defaults to <output-dir>/manifest.json).")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_cli().parse_args(argv)
    if args.episode:
        ep_raw = Path(args.episode)
        ep_dir = ep_raw if ep_raw.is_absolute() or ep_raw.is_dir() else (REPO_ROOT / "videos" / args.episode)
        default_out_dir = ep_dir / "thumbnails"
    else:
        default_out_dir = DEFAULT_OUTPUT_DIR
    resolved_out_dir = Path(args.output_dir) if args.output_dir else default_out_dir
    resolved_manifest = Path(args.manifest) if args.manifest else (resolved_out_dir / "manifest.json")
    default_single_png = resolved_out_dir / DEFAULT_OUTPUT_PNG.name
    single_override = any(
        (
            args.primary is not None,
            args.secondary is not None,
            args.output is not None,
            args.backdrop is not None,
            args.profile != DEFAULT_COVER_PROFILE,
            args.variant_id != "variant_b",
            args.hero_style != "editorial_orbital",
        )
    )
    resolved_font_family = (
        str(args.font_family).strip()
        if (args.font_family is not None and str(args.font_family).strip())
        else resolve_episode_cover_font_family(args.episode)
    )
    if args.ab_variants or not single_override:
        meta = generate_platform_covers(
            output_dir=resolved_out_dir,
            youtube_output_path=Path(args.output) if args.output else None,
            manifest_path=resolved_manifest,
            episode=args.episode,
            font_family=resolved_font_family,
        )
    else:
        spec = ThumbnailSpec(
            variant_id=args.variant_id,
            hero_style=args.hero_style,
            question_primary=args.primary or DEFAULT_HEADLINE_LINE1,
            question_secondary=args.secondary or DEFAULT_HEADLINE_LINE2,
            subtitle=args.subtitle,
            backdrop_image_path=args.backdrop,
            output_path=Path(args.output) if args.output else default_single_png,
            manifest_path=resolved_manifest,
            profile=args.profile,
            font_family=resolved_font_family,
            include_logo=False,
        )
        meta = generate_thumbnail(spec)
    print(json.dumps(meta, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
