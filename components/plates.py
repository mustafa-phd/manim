"""Parameterized PIL plate grading, scrims, vignettes, and framed photo cards.

Unifies the duplicated PIL helpers previously copy-pasted across shots02,
shots05, and shots11 into a single parameterized module with deterministic
disk caching, headless importability (no top-level Manim import), strict
path containment, and dynamic aspect-aware scaling for 16:9 landscape frames.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sys
from functools import lru_cache
from pathlib import Path

try:
    import numpy as np
except ImportError:  # pragma: no cover - headless pytest collection guard
    np = None

from components.tokens import (
    REPO_ROOT,
    manim_mod,
    atomic_save_image,
    is_offline_mode,
    safe_open_image,
)
from pipeline.common import sha256_file

try:
    from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageOps
except ImportError:  # pragma: no cover - optional in bare stdlib CLI environments
    Image = ImageChops = ImageDraw = ImageEnhance = ImageFilter = ImageOps = None

INDIGO_RGB = (18, 0, 43)
DARK_VIGNETTE_RGB = (6, 0, 18)
SCRIM_RGB = (8, 0, 24)
UHD_4K_W, UHD_4K_H = 3840, 2160
MASTER_8K_W, MASTER_8K_H = 7680, 4320
DEFAULT_W, DEFAULT_H = MASTER_8K_W, MASTER_8K_H
PREVIEW_HD_W, PREVIEW_HD_H = 1280, 720
FILTER_REF_W = UHD_4K_W
PLATE_CACHE_VER = "mustafa-dec31-8k-lumafloor5"


_ASSET_RESOLVER = None


_PROCEDURAL_SOURCE_TYPES = frozenset({
    "procedural_4k_plate",
    "procedural-cinematic",
    "ai_4k_plate",
    "indigo_backdrop",
})


def _is_procedural_meta(meta) -> bool:
    """Return True if a media_selector metadata dict indicates procedural art instead of a real photo."""
    if not isinstance(meta, dict):
        return False
    src_type = str(meta.get("source_type", "")).strip().lower()
    if src_type in _PROCEDURAL_SOURCE_TYPES:
        return True
    if src_type in ("remote", "real_photo", "cached"):
        return False
    return bool(meta.get("ai_fallback"))


def register_asset_resolver(fn):
    """Register an optional asset-resolver callback `(rel, fetch_remote=True)`."""
    global _ASSET_RESOLVER
    _ASSET_RESOLVER = fn


def _ensure_asset_via_resolver(rel: str, fetch_remote: bool = True):
    """Resolve a missing local photo strictly via callback registered with `register_asset_resolver`."""
    if _ASSET_RESOLVER is None:
        return None
    try:
        return _ASSET_RESOLVER(rel, fetch_remote=fetch_remote)
    except Exception:
        return None

_DEFAULT_FRAME_W = 16.0 * 8.0 / 9.0
_DEFAULT_FRAME_H = 8.0


def get_frame_dimensions(width=None, height=None):
    """Return active (frame_width, frame_height) from Manim config when available."""
    if width is not None and height is not None:
        return float(width), float(height)
    try:
        cfg = manim_mod().config
        fw = float(cfg.frame_width) if width is None else float(width)
        fh = float(cfg.frame_height) if height is None else float(height)
        return fw, fh
    except Exception:
        fw = _DEFAULT_FRAME_W if width is None else float(width)
        fh = _DEFAULT_FRAME_H if height is None else float(height)
        return fw, fh


def _manim_config_pixel_size() -> tuple[int, int] | None:
    """Lazily read active Manim ``config.pixel_width x pixel_height`` without importing Manim."""
    try:
        manim_mod = sys.modules.get("manim")
        cfg = getattr(manim_mod, "config", None) if manim_mod is not None else None
        pw = int(getattr(cfg, "pixel_width", 0) or 0)
        ph = int(getattr(cfg, "pixel_height", 0) or 0)
        if pw > 0 and ph > 0:
            return pw, ph
    except Exception:
        pass
    return None


def plate_resolution_for_frame(
    frame_width=None,
    frame_height=None,
    *,
    respect_manim_config: bool = False,
) -> tuple[int, int]:
    """Return master plate pixel dimensions (8K 7680x4320 landscape default).

    Reads active Manim ``config.pixel_width x pixel_height`` ONLY when
    ``respect_manim_config=True``; otherwise returns native 8K dimensions
    for the frame aspect ratio even under a 720p Manim preview config.
    """
    if respect_manim_config:
        cfg_size = _manim_config_pixel_size()
        if cfg_size is not None:
            return cfg_size
    fw, fh = get_frame_dimensions(frame_width, frame_height)
    return (DEFAULT_H, DEFAULT_W) if fw < fh else (DEFAULT_W, DEFAULT_H)


_RESOLUTION_PRESETS: dict[str, tuple[int, int]] = {
    "draft": (854, 480),
    "480p": (854, 480),
    "preview": (PREVIEW_HD_W, PREVIEW_HD_H),
    "hd": (PREVIEW_HD_W, PREVIEW_HD_H),
    "720p": (PREVIEW_HD_W, PREVIEW_HD_H),
    "clips": (PREVIEW_HD_W, PREVIEW_HD_H),
    "smoke": (PREVIEW_HD_W, PREVIEW_HD_H),
    "1080p": (1920, 1080),
    "facebook-1080p60": (1920, 1080),
    "facebook_1080p60": (1920, 1080),
    "1440p": (2560, 1440),
    "2160p": (UHD_4K_W, UHD_4K_H),
    "4k": (UHD_4K_W, UHD_4K_H),
    "4320p": (MASTER_8K_W, MASTER_8K_H),
    "8k": (MASTER_8K_W, MASTER_8K_H),
    "8k60": (MASTER_8K_W, MASTER_8K_H),
    "8k-60": (MASTER_8K_W, MASTER_8K_H),
    "youtube-8k": (MASTER_8K_W, MASTER_8K_H),
    "youtube_8k": (MASTER_8K_W, MASTER_8K_H),
    "youtube-8k60": (MASTER_8K_W, MASTER_8K_H),
    "youtube_8k60": (MASTER_8K_W, MASTER_8K_H),
    "master-8k": (MASTER_8K_W, MASTER_8K_H),
    "master_8k": (MASTER_8K_W, MASTER_8K_H),
    "master": (MASTER_8K_W, MASTER_8K_H),
}


def resolve_plate_resolution(
    target_size=None,
    *,
    profile: str | None = None,
    preview: bool = False,
    frame_width=None,
    frame_height=None,
    respect_manim_config: bool = True,
) -> tuple[int, int]:
    """Resolve plate pixel dimensions (w, h) without silently degrading 8K requests to 4K.

    Resolution precedence:
    1. Explicit ``target_size`` tuple ``(w, h)`` or preset/``WxH`` string.
    2. ``preview=True`` -> fast HD preview ``(1280, 720)``.
    3. Explicit ``profile`` (e.g. ``"8k"``, ``"youtube-8k60"``, ``"4k"``, ``"720p"``).
    4. ``MANIM_PLATE_RESOLUTION`` or ``PLATE_RESOLUTION`` environment variable.
    5. Active Manim ``config.pixel_width x pixel_height`` when ``respect_manim_config=True``
       and ``manim`` is already loaded in ``sys.modules`` (never triggers a lazy Manim import).
    6. Fallback ``plate_resolution_for_frame(frame_width, frame_height)``.
    """
    spec = target_size
    if spec is None and preview:
        return PREVIEW_HD_W, PREVIEW_HD_H
    if spec is None and profile is not None and str(profile).strip():
        spec = str(profile).strip()
    if spec is None:
        env_spec = (
            os.environ.get("MANIM_PLATE_RESOLUTION", "").strip()
            or os.environ.get("PLATE_RESOLUTION", "").strip()
        )
        if env_spec:
            spec = env_spec

    if spec is not None:
        if isinstance(spec, (tuple, list)) and len(spec) == 2:
            w, h = int(spec[0]), int(spec[1])
            if w <= 0 or h <= 0:
                raise ValueError(f"target_size dimensions must be positive (got {spec!r})")
            return w, h
        if isinstance(spec, str):
            token = spec.strip().lower()
            if token in _RESOLUTION_PRESETS:
                pw, ph = _RESOLUTION_PRESETS[token]
                fw, fh = get_frame_dimensions(frame_width, frame_height)
                return (ph, pw) if fw < fh else (pw, ph)
            m = re.fullmatch(r"(\d+)\s*[xX×]\s*(\d+)", token)
            if m:
                w, h = int(m.group(1)), int(m.group(2))
                if w <= 0 or h <= 0:
                    raise ValueError(f"target_size dimensions must be positive (got {spec!r})")
                return w, h
        raise ValueError(f"Unsupported target_size specification: {spec!r}")

    return plate_resolution_for_frame(
        frame_width,
        frame_height,
        respect_manim_config=respect_manim_config,
    )


def scale_filter_radius(
    radius: float,
    width: int,
    *,
    ref_width: int = FILTER_REF_W,
    min_radius: float = 0.0,
) -> float:
    """Scale a pixel filter radius proportionally to output width against a canonical reference width."""
    r = float(radius)
    if r <= 0.0:
        return 0.0
    scaled = r * (float(max(1, int(width))) / float(max(1, int(ref_width))))
    return max(float(min_radius), scaled)


def compensated_canvas_width(target_width: float, visible_px_w: int, canvas_px_w: int) -> float:
    """Compensate Manim width for transparent shadow/glow padding so visible subject matches target_width."""
    return float(target_width) * (float(canvas_px_w) / float(max(1, int(visible_px_w))))


def resolve_contained_asset_path(base_dir, name):
    """Strictly validate that `name` resolves inside `base_dir` via Path.resolve().is_relative_to()."""
    if not isinstance(name, (str, Path)):
        raise ValueError(f"Invalid asset path type: {type(name).__name__}")
    raw = str(name).strip()
    if not raw or "\x00" in raw:
        raise ValueError(f"Invalid or empty asset path: {name!r}")
    if raw.startswith(("/", "\\")) or Path(raw).is_absolute() or re.match(r"^[a-zA-Z]:", raw):
        raise ValueError(f"Absolute asset path is forbidden: {name!r}")
    parts = [p for p in re.split(r"[/\\]+", raw) if p]
    if not parts or any(p in (".", "..") for p in parts):
        raise ValueError(f"Path traversal ('.' or '..') is forbidden: {name!r}")
    base_root = Path(base_dir).resolve()
    dest = (base_root / "/".join(parts)).resolve()
    if dest == base_root or not dest.is_relative_to(base_root):
        raise ValueError(f"Asset path escapes {base_root}: {name!r}")
    return dest


@lru_cache(maxsize=512)
def _hash_file_cached(
    resolved_path: str,
    st_size: int,
    st_mtime_ns: int,
    st_ctime_ns: int,
    st_ino: int,
) -> str:
    """Stream-hash a file with SHA-256, cached by full 5-tuple stat identity."""
    return sha256_file(resolved_path)


def _source_fingerprint(source_path):
    """Return a deterministic content-based fingerprint (size, sha256) for a source file.

    Uses a bounded stat-keyed LRU cache `(resolved_path, size, mtime_ns, ctime_ns, ino)`
    so warm cache hits avoid re-reading and re-hashing unchanged source files while
    keeping the returned cache-key fingerprint purely `(st_size, sha256)` — immune to
    `os.utime()` or fresh checkouts, yet immediately sensitive to any byte-level edits.
    """
    if source_path is None:
        return None
    if isinstance(source_path, (list, tuple)):
        return tuple(_source_fingerprint(p) for p in source_path)
    p = Path(source_path)
    if not p.exists() or not p.is_file():
        return ("missing", str(p))
    st = p.stat()
    digest = _hash_file_cached(str(p.resolve()), st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_ino)
    return (st.st_size, digest)


def is_valid_cached_file(path: Path) -> bool:
    """Return True when `path` is an existing, non-empty, structurally intact cached render file.

    Performs fast O(1) header/trailer magic-byte validation for PNG/JPEG/SVG without
    decoding pixels so 0-byte or truncated/corrupted cache files are never treated as hits.
    """
    try:
        if not path.is_file():
            return False
        size = path.stat().st_size
        if size <= 0:
            return False
        ext = path.suffix.lower()
        if ext == ".png":
            if size < 24:
                return False
            with path.open("rb") as fh:
                head = fh.read(8)
                if head != b"\x89PNG\r\n\x1a\n":
                    return False
                fh.seek(max(0, size - 16))
                tail = fh.read(16)
                return b"IEND" in tail
        if ext in (".jpg", ".jpeg"):
            if size < 16:
                return False
            with path.open("rb") as fh:
                head = fh.read(3)
                if head != b"\xff\xd8\xff":
                    return False
                fh.seek(max(0, size - 4))
                tail = fh.read(4)
                return b"\xff\xd9" in tail
        if ext == ".svg":
            text = path.read_text(encoding="utf-8", errors="ignore").lower()
            return "<svg" in text and "</svg>" in text
        return True
    except OSError:
        return False


def fast_gaussian_blur(img, radius: float, *, scale_threshold: int = 1600, scale: int = 4):
    """Fast downsampled Gaussian blur for 4K/8K large images (visually equivalent, ~10x faster)."""
    if not radius or float(radius) <= 0.0:
        return img
    w, h = img.size
    max_dim = max(w, h)
    eff_scale = max(scale, 8) if (max_dim >= 5000 and float(radius) >= 4.0) else scale
    if max_dim >= scale_threshold and float(radius) >= 2.0 and eff_scale > 1:
        sw, sh = max(16, w // eff_scale), max(16, h // eff_scale)
        scaled_r = max(0.5, float(radius) / float(eff_scale))
        small = img.resize((sw, sh), Image.Resampling.BILINEAR)
        small = small.filter(ImageFilter.GaussianBlur(scaled_r))
        return small.resize((w, h), Image.Resampling.BILINEAR)
    return img.filter(ImageFilter.GaussianBlur(float(radius)))


@lru_cache(maxsize=1)
def _default_canonical_asset_prefixes() -> tuple[str, ...]:
    """Load canonical episode asset prefixes from episode.json without importing pipeline.episode."""
    videos_dir = REPO_ROOT / "videos"
    if not videos_dir.is_dir():
        return ()
    candidates: list[Path] = []
    env_slug = os.environ.get("MANIM_EPISODE", "").strip()
    if env_slug:
        candidates.append(videos_dir / env_slug / "episode.json")
    candidates.extend(sorted(videos_dir.glob("*/episode.json")))
    for meta_path in candidates:
        if not meta_path.is_file():
            continue
        try:
            data = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        raw = data.get("canonical_asset_prefixes")
        if raw:
            prefixes = tuple(str(x).strip() for x in raw if str(x).strip())
            if prefixes:
                return prefixes
    return ()


def resolve_canonical_asset_path(real_dir, chapter_subdir, name, *, canonical_prefixes=None):
    """Resolve a canonical asset key strictly inside `real_dir` with zero `..` traversal."""
    real_root = Path(real_dir).resolve()
    raw = str(name).strip().replace("\\", "/")
    _ = resolve_contained_asset_path(real_root, raw)
    prefixes = tuple(canonical_prefixes) if canonical_prefixes is not None else _default_canonical_asset_prefixes()

    if any(raw.startswith(pref) for pref in prefixes) or not chapter_subdir:
        dest = resolve_contained_asset_path(real_root, raw)
    else:
        sub_dest = resolve_contained_asset_path(real_root, f"{chapter_subdir}/{raw}")
        root_dest = resolve_contained_asset_path(real_root, raw)
        dest = sub_dest if sub_dest.exists() or not root_dest.exists() else root_dest
    return dest, dest.relative_to(real_root).as_posix()


def open_asset_rgb(assets_dir, subdir_prefix, name, *, allow_remote: bool | None = None, canonical_prefixes=None):
    """Open a real photographic asset under `assets_dir` as RGB, strictly contained via `is_relative_to()`."""
    eff_remote = remote_photo_fetch_enabled(allow_remote)
    base = Path(assets_dir).resolve()
    raw = str(name).strip().replace("\\", "/")
    prefixes = tuple(canonical_prefixes) if canonical_prefixes is not None else _default_canonical_asset_prefixes()
    if subdir_prefix and base.name == subdir_prefix and (
        any(raw.startswith(pref) for pref in prefixes)
        or (not (base / raw).exists() and (base.parent / raw).exists())
    ):
        real_root = base.parent
        path, rel = resolve_canonical_asset_path(real_root, subdir_prefix, raw, canonical_prefixes=prefixes)
        if path.exists():
            with safe_open_image(path) as im:
                return im.convert("RGB")
        meta = _ensure_asset_via_resolver(rel, fetch_remote=eff_remote) if eff_remote else None
        path, _ = resolve_canonical_asset_path(real_root, subdir_prefix, raw, canonical_prefixes=prefixes)
        if _is_procedural_meta(meta):
            if path.exists():
                try:
                    path.unlink()
                except OSError:
                    pass
            raise FileNotFoundError(
                f"Photographic asset {rel!r} resolved only to a procedural fallback (expected real photo at {path})"
            )
        if path.exists():
            with safe_open_image(path) as im:
                return im.convert("RGB")
        raise FileNotFoundError(
            f"Photographic asset not found: {rel!r} (expected at {path})"
        )

    path = resolve_contained_asset_path(base, name)
    if path.exists():
        with safe_open_image(path) as im:
            return im.convert("RGB")
    rel = f"{subdir_prefix}/{name}" if subdir_prefix else str(name)
    meta = _ensure_asset_via_resolver(rel, fetch_remote=eff_remote) if eff_remote else None
    path = resolve_contained_asset_path(base, name)
    if _is_procedural_meta(meta):
        if path.exists():
            try:
                path.unlink()
            except OSError:
                pass
        raise FileNotFoundError(
            f"Photographic asset {rel!r} resolved only to a procedural fallback (expected real photo at {path})"
        )
    if path.exists():
        with safe_open_image(path) as im:
            return im.convert("RGB")
    raise FileNotFoundError(
        f"Photographic asset not found: {rel!r} (expected at {path})"
    )


def cache_key(prefix, params, length=16, source_path=None):
    """Deterministic SHA-256 cache key incorporating params and optional source file identity."""
    payload = repr(params)
    if source_path is not None:
        payload = f"{payload}|src={_source_fingerprint(source_path)!r}"
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:length]
    return f"{prefix}_{digest}" if prefix else digest


def cover_crop(img, w, h, focus=(0.5, 0.5), zoom=1.0, center_mode=False):
    """Cover-crop image to (w, h) preserving aspect ratio around focus/focal point.

    Pre-crops in source pixel space (combining `zoom` and target aspect-ratio crop
    into a single crop) BEFORE resizing to `(w, h)` so off-frame pixels are never
    upscaled to 4K/8K only to be discarded.
    """
    iw, ih = img.size
    fx, fy = float(focus[0]), float(focus[1])
    zx0, zy0, zw, zh = 0, 0, iw, ih
    if zoom > 1.0:
        zw_f, zh_f = iw / float(zoom), ih / float(zoom)
        zw_i, zh_i = max(1, int(zw_f)), max(1, int(zh_f))
        if center_mode:
            zx0 = min(max(round(fx * iw - zw_f / 2.0), 0), max(0, iw - zw_i))
            zy0 = min(max(round(fy * ih - zh_f / 2.0), 0), max(0, ih - zh_i))
        else:
            zx0 = int((iw - zw_f) * fx)
            zy0 = int((ih - zh_f) * fy)
        zw = max(1, min(iw - zx0, zw_i))
        zh = max(1, min(ih - zy0, zh_i))

    # Compute exact source-space aspect-ratio crop before resizing to (w, h)
    target_aspect = float(w) / float(h)
    src_aspect = float(zw) / float(zh)
    if src_aspect > target_aspect:
        cw = max(1, min(zw, round(zh * target_aspect)))
        ch = zh
    elif src_aspect < target_aspect:
        cw = zw
        ch = max(1, min(zh, round(zw / target_aspect)))
    else:
        cw, ch = zw, zh

    if center_mode:
        cx = min(max(round(fx * zw - cw / 2.0), 0), max(0, zw - cw))
        cy = min(max(round(fy * zh - ch / 2.0), 0), max(0, zh - ch))
    else:
        cx = round((zw - cw) * fx)
        cy = round((zh - ch) * fy)

    x0 = max(0, min(iw - 1, zx0 + cx))
    y0 = max(0, min(ih - 1, zy0 + cy))
    x1 = max(x0 + 1, min(iw, x0 + cw))
    y1 = max(y0 + 1, min(ih, y0 + ch))

    if (x0, y0, x1, y1) != (0, 0, iw, ih):
        img = img.crop((x0, y0, x1, y1))
    if img.size != (w, h):
        img = img.resize((w, h), Image.Resampling.LANCZOS)
    return img


# SDR ITU-R BT.709 luminance-preserving background-plate tone-mapping parameters.
# Smooth C1 transition over [0.60, 0.95] removes the old 0.85 step discontinuity,
# preserves dark/dusk architectural detail on mobile screens, and keeps bright
# highlights bounded for WCAG 2.2 AA/AAA and WCAG 3.0 APCA compliance.
BT709_LUMA_WEIGHTS = (0.2126, 0.7152, 0.0722)
BG_PLATE_DARKEN_LIFT = 1.12
BG_PLATE_TONEMAP_KNEE = 44.0
BG_PLATE_TONEMAP_CEIL = 84.0
BG_PLATE_SHADOW_FLOOR = 16.0
BG_PLATE_POST_SCRIM_LUMA_FLOOR = 16.0
BG_PLATE_TONEMAP_BLEND_LOW = 0.60
BG_PLATE_TONEMAP_BLEND_HIGH = 0.95
BG_PLATE_SCRIM_SCALE = 0.88
BG_PLATE_VIGNETTE_SCALE = 0.85


def _bg_plate_tonemap_weight(darken: float) -> float:
    """C1-smooth cubic smoothstep weight in [0, 1]: 1.0 for dark plates, 0.0 for foreground cards."""
    lo = BG_PLATE_TONEMAP_BLEND_LOW
    hi = BG_PLATE_TONEMAP_BLEND_HIGH
    t = max(0.0, min(1.0, (hi - float(darken)) / max(1e-6, hi - lo)))
    return t * t * (3.0 - 2.0 * t)


def _tone_map_shoulder_luma(luma: float, weight: float) -> float:
    """Smooth C1 rational highlight shoulder blended continuously by `weight` in [0, 1]."""
    if weight <= 0.0 or luma <= BG_PLATE_TONEMAP_KNEE:
        return luma
    d = luma - BG_PLATE_TONEMAP_KNEE
    headroom = BG_PLATE_TONEMAP_CEIL - BG_PLATE_TONEMAP_KNEE
    mapped = BG_PLATE_TONEMAP_KNEE + headroom * (d / (d + headroom))
    return (1.0 - weight) * luma + weight * mapped


def _apply_bt709_tonemap_shoulder(img, weight: float):
    """Apply luminance-preserving SDR BT.709 smooth highlight shoulder without hue shift."""
    if weight <= 1e-6:
        return img
    if np is None:
        wr, wg, wb = BT709_LUMA_WEIGHTS
        rgb = img if img.mode == "RGB" else img.convert("RGB")
        luma_img = rgb.convert("L", (wr, wg, wb, 0.0))
        if luma_img.getextrema()[1] <= BG_PLATE_TONEMAP_KNEE:
            return rgb
        knee = BG_PLATE_TONEMAP_KNEE
        scale_lut = [
            255
            if (lv <= knee or lv <= 0)
            else max(0, min(255, int(round(255.0 * _tone_map_shoulder_luma(float(lv), weight) / float(lv)))))
            for lv in range(256)
        ]
        scale_img = luma_img.point(scale_lut)
        scale_rgb = Image.merge("RGB", (scale_img, scale_img, scale_img))
        return ImageChops.multiply(rgb, scale_rgb)
    wr, wg, wb = BT709_LUMA_WEIGHTS
    arr = np.asarray(img, dtype=np.float32)
    luma = arr[:, :, 0] * wr + arr[:, :, 1] * wg + arr[:, :, 2] * wb
    above = luma > BG_PLATE_TONEMAP_KNEE
    if not np.any(above):
        return img
    headroom = float(BG_PLATE_TONEMAP_CEIL - BG_PLATE_TONEMAP_KNEE)
    d = np.maximum(0.0, luma - BG_PLATE_TONEMAP_KNEE)
    mapped = BG_PLATE_TONEMAP_KNEE + headroom * (d / (d + headroom))
    target = np.where(above, (1.0 - weight) * luma + weight * mapped, luma)
    scale = np.where(luma > 1e-6, target / np.maximum(luma, 1e-6), 1.0)
    out = np.clip(arr * scale[:, :, None] + 0.5, 0.0, 255.0).astype(np.uint8)
    return Image.fromarray(out, mode="RGB")


def _is_pure_black_image(img) -> bool:
    """Return True strictly when every RGB channel pixel in `img` is 0 (synthetic black mask)."""
    rgb = img if img.mode == "RGB" else img.convert("RGB")
    extrema = rgb.getextrema()
    return all(hi == 0 for _lo, hi in extrema)


def _apply_bt709_shadow_floor(img, weight: float, floor: float = BG_PLATE_SHADOW_FLOOR):
    """Apply C1-smooth BT.709 shadow lift below `BG_PLATE_TONEMAP_KNEE` without altering highlights.

    Leaves pixels with luma >= `BG_PLATE_TONEMAP_KNEE` (44.0) completely untouched so daytime plates
    and `grade_image` highlight monotonicity across `darken=0.85` remain invariant.
    """
    if weight <= 1e-6 or floor <= 0.0:
        return img
    knee = float(BG_PLATE_TONEMAP_KNEE)
    eff_floor = float(weight) * float(floor)
    wr, wg, wb = BT709_LUMA_WEIGHTS
    if np is None:
        rgb = img if img.mode == "RGB" else img.convert("RGB")
        luma_img = rgb.convert("L", (wr, wg, wb, 0.0))
        if luma_img.getextrema()[0] >= knee:
            return rgb
        delta_lut = [
            0
            if lv >= knee
            else max(0, min(255, int(round(eff_floor * ((1.0 - float(lv) / knee) ** 2)))))
            for lv in range(256)
        ]
        delta_img = luma_img.point(delta_lut)
        delta_rgb = Image.merge("RGB", (delta_img, delta_img, delta_img))
        return ImageChops.add(rgb, delta_rgb)
    arr = np.asarray(img, dtype=np.float32)
    luma = arr[:, :, 0] * wr + arr[:, :, 1] * wg + arr[:, :, 2] * wb
    below = luma < knee
    if not np.any(below):
        return img
    t = np.where(below, np.clip(1.0 - luma / knee, 0.0, 1.0), 0.0)
    delta = eff_floor * (t * t)
    out = np.clip(arr + delta[:, :, None] + 0.5, 0.0, 255.0).astype(np.uint8)
    return Image.fromarray(out, mode="RGB")


def _measure_outer_margin_luma(img) -> float:
    """Measure BT.709 mean luminance across the four 12% outer border bands of `img`."""
    wr, wg, wb = BT709_LUMA_WEIGHTS
    rgb = img if img.mode == "RGB" else img.convert("RGB")
    w, h = rgb.size
    bw = max(1, int(round(w * 0.12)))
    bh = max(1, int(round(h * 0.12)))
    if np is None:
        luma_img = rgb.convert("L", (wr, wg, wb, 0.0))
        if w <= 2 * bw or h <= 2 * bh:
            hist = luma_img.histogram()
            total = float(max(1, sum(hist)))
            return sum(i * c for i, c in enumerate(hist)) / total
        strips = (
            luma_img.crop((0, 0, w, bh)),
            luma_img.crop((0, h - bh, w, h)),
            luma_img.crop((0, bh, bw, h - bh)),
            luma_img.crop((w - bw, bh, w, h - bh)),
        )
        weighted = 0.0
        total = 0
        for strip in strips:
            hist = strip.histogram()
            cnt = sum(hist)
            weighted += sum(i * c for i, c in enumerate(hist))
            total += cnt
        return weighted / float(max(1, total))
    arr = np.asarray(rgb, dtype=np.float32)
    luma = arr[:, :, 0] * wr + arr[:, :, 1] * wg + arr[:, :, 2] * wb
    if w <= 2 * bw or h <= 2 * bh:
        return float(np.mean(luma))
    top = luma[:bh, :]
    bot = luma[h - bh:, :]
    left = luma[bh:h - bh, :bw]
    right = luma[bh:h - bh, w - bw:]
    total_px = top.size + bot.size + left.size + right.size
    total_sum = float(top.sum() + bot.sum() + left.sum() + right.sum())
    return total_sum / float(max(1, total_px))


def _apply_post_scrim_luma_floor(img, floor: float = BG_PLATE_POST_SCRIM_LUMA_FLOOR):
    """Lift crushed dark plates after scrim compositing so outer-margin luma stays above `floor`.

    Leaves plates whose outer-margin mean luma is already >= `floor` untouched and caps the
    shadow lift smoothly below `BG_PLATE_TONEMAP_CEIL` (84.0) to preserve WCAG/APCA text contrast.
    """
    outer_luma = _measure_outer_margin_luma(img)
    if outer_luma >= floor:
        return img
    ceil = float(BG_PLATE_TONEMAP_CEIL)
    deficit = float(floor) - outer_luma
    denom = max(0.25, 1.0 - min(outer_luma, ceil * 0.75) / ceil)
    lift = min(float(floor) * 1.5, deficit / denom)
    has_alpha = img.mode == "RGBA"
    alpha_band = img.getchannel("A") if has_alpha else None
    rgb = img.convert("RGB") if has_alpha or img.mode != "RGB" else img
    wr, wg, wb = BT709_LUMA_WEIGHTS
    if np is None:
        luma_img = rgb.convert("L", (wr, wg, wb, 0.0))
        delta_lut = [
            0
            if lv >= ceil
            else max(0, min(255, int(round(min(ceil - float(lv), lift * (1.0 - float(lv) / ceil))))))
            for lv in range(256)
        ]
        delta_img = luma_img.point(delta_lut)
        delta_rgb = Image.merge("RGB", (delta_img, delta_img, delta_img))
        lifted = ImageChops.add(rgb, delta_rgb)
    else:
        arr = np.asarray(rgb, dtype=np.float32)
        luma = arr[:, :, 0] * wr + arr[:, :, 1] * wg + arr[:, :, 2] * wb
        weight_map = np.clip(1.0 - luma / ceil, 0.0, 1.0)
        delta = np.minimum(np.maximum(0.0, ceil - luma), lift * weight_map)
        out = np.clip(arr + delta[:, :, None] + 0.5, 0.0, 255.0).astype(np.uint8)
        lifted = Image.fromarray(out, mode="RGB")
    if has_alpha and alpha_band is not None:
        lifted = lifted.convert("RGBA")
        lifted.putalpha(alpha_band)
    return lifted


def remote_photo_fetch_enabled(fetch_remote: bool | None = None) -> bool:
    """Return whether PlateBuilder should attempt remote real-photo resolution when a local asset is missing.

    Strictly enforces offline environment guards: `MANIM_OFFLINE=1/true/yes/on` or
    `MANIM_FETCH_REMOTE_PHOTOS=0/false/no/off` ALWAYS disable remote fetches, even if a
    caller passes `fetch_remote=True`. Pytest runs also default to offline unless
    `MANIM_FETCH_REMOTE_PHOTOS=1` or `fetch_remote=True` is explicitly requested.
    """
    if is_offline_mode():
        return False
    env_flag = os.environ.get("MANIM_FETCH_REMOTE_PHOTOS", "").strip().lower()
    if env_flag in {"0", "false", "no", "off"}:
        return False
    if fetch_remote is not None:
        return bool(fetch_remote)
    if env_flag in {"1", "true", "yes", "on"}:
        return True
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return False
    return True


_WARM_RGB = (255.0, 166.0, 66.0)


def grade_image(img, darken=0.60, tint=0.22, sat=1.12, con=1.08,
                tint_rgb=INDIGO_RGB, sharpen=False, warm=0.0):
    """Apply saturation, contrast, brightness, optional warm glow, and dark-indigo tint
    in a single-pass C-level 3x4 affine color matrix transform (zero intermediate 8K copies)."""
    if img.mode != "RGB":
        img = img.convert("RGB")
    input_is_pure_black = _is_pure_black_image(img)
    darken = float(darken)
    tint = float(tint)
    sat = float(sat)
    con = float(con)
    warm = max(0.0, min(1.0, float(warm)))
    wr, wg, wb = BT709_LUMA_WEIGHTS
    if con != 1.0:
        hist = img.histogram()
        total = float(max(1, img.width * img.height))
        mr = sum(i * hist[i] for i in range(256)) / total
        mg = sum(i * hist[256 + i] for i in range(256)) / total
        mb = sum(i * hist[512 + i] for i in range(256)) / total
        mean = float(int(wr * mr + wg * mg + wb * mb + 0.5))
    else:
        mean = 0.0
    bg_weight = _bg_plate_tonemap_weight(darken)
    eff_darken = darken * (1.0 + (BG_PLATE_DARKEN_LIFT - 1.0) * bg_weight)
    scale = eff_darken * (1.0 - warm) * (1.0 - tint)
    a = scale * con * sat
    b = scale * con * (1.0 - sat)
    off = scale * (1.0 - con) * mean
    warm_w = (1.0 - tint) * warm
    tr, tg, tb = float(tint_rgb[0]), float(tint_rgb[1]), float(tint_rgb[2])
    matrix = (
        a + b * wr, b * wg, b * wb, off + warm_w * _WARM_RGB[0] + tint * tr,
        b * wr, a + b * wg, b * wb, off + warm_w * _WARM_RGB[1] + tint * tg,
        b * wr, b * wg, a + b * wb, off + warm_w * _WARM_RGB[2] + tint * tb,
    )
    img = img.convert("RGB", matrix)
    if bg_weight > 1e-6:
        img = _apply_bt709_tonemap_shoulder(img, bg_weight)
        if not input_is_pure_black:
            img = _apply_bt709_shadow_floor(img, bg_weight)
    if sharpen:
        usm_radius = scale_filter_radius(2.2, img.width, min_radius=0.35)
        img = img.filter(ImageFilter.UnsharpMask(usm_radius, 68, 2))
    return img


def _scrim_ramp_1d_pil(length: int, reverse: bool, strength: float, frac: float) -> bytes:
    """Pure-PIL 1D quadratic scrim alpha ramp (0..255) without NumPy."""
    inv_len = 1.0 / float(max(1, length))
    inv_frac = 1.0 / float(frac)
    start = 1.0 - float(frac)
    scale = 255.0 * float(strength)
    buf = bytearray(length)
    for idx in range(length):
        t = idx * inv_len
        a = (t - start) * inv_frac if reverse else (frac - t) * inv_frac
        if a <= 0.0:
            buf[idx] = 0
        elif a >= 1.0:
            buf[idx] = min(255, int(scale))
        else:
            v = int(scale * (a * a))
            buf[idx] = 255 if v > 255 else (0 if v < 0 else v)
    return bytes(buf)


def scrim_image(img, side, strength, frac):
    """Vectorized quadratic edge scrim (top/bottom/left/right) with pure-PIL fallback."""
    w, h = img.size
    if frac <= 0 or strength <= 0:
        return img.copy()
    if side in ("left", "right"):
        if np is None:
            raw = _scrim_ramp_1d_pil(w, side == "right", float(strength), float(frac))
            grad = Image.frombytes("L", (w, 1), raw).resize((w, h), Image.Resampling.NEAREST)
        else:
            t = np.arange(w, dtype=np.float32) / float(w)
            a = np.clip(
                (frac - t) / frac if side == "left" else (t - (1.0 - frac)) / frac,
                0.0,
                1.0,
            )
            alpha_1d = np.clip(255.0 * strength * (a * a), 0.0, 255.0).astype(np.uint8)
            grad = Image.fromarray(alpha_1d[None, :], mode="L").resize((w, h), Image.Resampling.NEAREST)
    else:
        if np is None:
            raw = _scrim_ramp_1d_pil(h, side == "bottom", float(strength), float(frac))
            grad = Image.frombytes("L", (1, h), raw).resize((w, h), Image.Resampling.NEAREST)
        else:
            t = np.arange(h, dtype=np.float32) / float(h)
            a = np.clip(
                (t - (1.0 - frac)) / frac if side == "bottom" else (frac - t) / frac,
                0.0,
                1.0,
            )
            alpha_1d = np.clip(255.0 * strength * (a * a), 0.0, 255.0).astype(np.uint8)
            grad = Image.fromarray(alpha_1d[:, None], mode="L").resize((w, h), Image.Resampling.NEAREST)
    fill = SCRIM_RGB + (255,) if img.mode == "RGBA" else SCRIM_RGB
    out = img.copy()
    out.paste(fill, (0, 0), grad)
    return out


def finish_plate_image(img, scrims=(("bottom", 0.75, 0.45), ("top", 0.55, 0.32)),
                       vignette_strength=0.5):
    """Apply fused radial vignette + ordered edge scrims in a single 1/8-scale mask composite."""
    w, h = img.size
    input_is_pure_black = _is_pure_black_image(img)
    active_scrims = [
        (side, min(1.0, float(s) * BG_PLATE_SCRIM_SCALE), float(f))
        for side, s, f in (scrims or ())
        if float(s) > 0 and float(f) > 0
    ]
    vig_s = min(1.0, float(vignette_strength) * BG_PLATE_VIGNETTE_SCALE) if float(vignette_strength) > 0 else 0.0
    if vig_s <= 0 and not active_scrims:
        return img.copy()

    # Fuse vignette + all directional scrims at 1/8 scale (4K/8K) or 1/4 scale (HD)
    max_dim = max(w, h)
    scale = 8 if max_dim >= 1600 else (4 if max_dim >= 640 else 1)
    mw, mh = max(16, w // scale), max(16, h // scale)

    if np is None:
        keep_img = Image.new("L", (mw, mh), 255)
        if vig_s > 0:
            vig_mask = Image.new("L", (mw, mh), 0)
            ImageDraw.Draw(vig_mask).ellipse([-mw * 0.25, -mh * 0.35, mw * 1.25, mh * 1.35], fill=255)
            vig_mask = vig_mask.filter(ImageFilter.GaussianBlur(max(1, mw // 8)))
            vig_lut = [
                max(0, min(255, int(round(255.0 * (1.0 - vig_s * (1.0 - v / 255.0))))))
                for v in range(256)
            ]
            keep_img = ImageChops.multiply(keep_img, vig_mask.point(vig_lut))
        for side, s, f in active_scrims:
            if side in ("left", "right"):
                raw = _scrim_ramp_1d_pil(mw, side == "right", s, f)
                keep_1d = bytes(255 - b for b in raw)
                scrim_keep = Image.frombytes("L", (mw, 1), keep_1d).resize((mw, mh), Image.Resampling.NEAREST)
            else:
                raw = _scrim_ramp_1d_pil(mh, side == "bottom", s, f)
                keep_1d = bytes(255 - b for b in raw)
                scrim_keep = Image.frombytes("L", (1, mh), keep_1d).resize((mw, mh), Image.Resampling.NEAREST)
            keep_img = ImageChops.multiply(keep_img, scrim_keep)
        fused_mask = ImageOps.invert(keep_img)
    else:
        keep = np.ones((mh, mw), dtype=np.float32)

        if vig_s > 0:
            vig_mask = Image.new("L", (mw, mh), 0)
            ImageDraw.Draw(vig_mask).ellipse([-mw * 0.25, -mh * 0.35, mw * 1.25, mh * 1.35], fill=255)
            vig_mask = vig_mask.filter(ImageFilter.GaussianBlur(max(1, mw // 8)))
            vig_arr = np.asarray(vig_mask, dtype=np.float32) * (1.0 / 255.0)
            keep *= (1.0 - vig_s * (1.0 - vig_arr))

        for side, s, f in active_scrims:
            if side in ("left", "right"):
                t = np.arange(mw, dtype=np.float32) / float(mw)
                a = np.clip((f - t) / f if side == "left" else (t - (1.0 - f)) / f, 0.0, 1.0)
                keep *= (1.0 - np.clip(s * (a * a), 0.0, 1.0))[None, :]
            else:
                t = np.arange(mh, dtype=np.float32) / float(mh)
                a = np.clip((t - (1.0 - f)) / f if side == "bottom" else (f - t) / f, 0.0, 1.0)
                keep *= (1.0 - np.clip(s * (a * a), 0.0, 1.0))[:, None]

        alpha_u8 = np.clip((1.0 - keep) * 255.0, 0.0, 255.0).astype(np.uint8)
        fused_mask = Image.fromarray(alpha_u8, mode="L")

    if scale > 1:
        fused_mask = fused_mask.resize((w, h), Image.Resampling.BILINEAR)
    dark_rgb = SCRIM_RGB if active_scrims else DARK_VIGNETTE_RGB
    fill = dark_rgb + (255,) if img.mode == "RGBA" else dark_rgb
    out = img.copy()
    out.paste(fill, (0, 0), fused_mask)
    if not input_is_pure_black:
        out = _apply_post_scrim_luma_floor(out)
    return out


def build_plate_mob(img, cache_path, width=None, height=None, quality=92, z_index=None, cover=True):
    """Save atomically (if needed) and wrap a graded PIL image as a full-frame ImageMobject.

    Checks the disk cache before invoking `img` when a lazy callable builder is provided,
    and writes via `atomic_save_image()` (temp file + os.replace) to prevent corruption.
    Dynamically adapts to `config.frame_width` and `config.frame_height` whenever
    `width`/`height` are omitted.
    """
    cache_path = Path(cache_path)
    if not is_valid_cached_file(cache_path) and img is not None:
        built = img() if callable(img) else img
        if built is not None:
            atomic_save_image(built, cache_path, quality=quality)
    m = manim_mod()
    target_w, target_h = get_frame_dimensions(width=width, height=height)
    mob = m.ImageMobject(str(cache_path))
    if cover:
        mob.scale_to_fit_width(target_w)
        if mob.height < target_h:
            mob.scale_to_fit_height(target_h)
    else:
        mob.scale_to_fit_width(target_w)
        if mob.height > target_h:
            mob.scale_to_fit_height(target_h)
    if z_index is not None:
        mob.set_z_index(z_index)
    return mob


def shadow_blur_pad(blur: float) -> int:
    """Return transparent blur margin (pixels per side) so Gaussian tails feather to 0 alpha."""
    r = float(blur or 0.0)
    if r <= 0.0:
        return 0
    return int(math.ceil(r * 3.0)) + 2


def rounded_mask(w, h, radius, blur=0):
    """L-mode rounded rectangle alpha mask with optional fast Gaussian feather."""
    iw, ih = max(1, int(w)), max(1, int(h))
    mask = Image.new("L", (iw, ih), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, iw - 1, ih - 1], radius, fill=255)
    return fast_gaussian_blur(mask, blur) if blur else mask


def shadow_layer(w, h, radius, blur, alpha=255):
    """Unified soft drop shadow with transparent blur padding and alpha/255 scaling.

    Adds transparent blur margins around the rounded rectangle before Gaussian blurring
    so all four outer edges feather cleanly to 0 alpha and translucent shadows never
    become opaque black.
    """
    eff_alpha = max(0, min(255, int(alpha)))
    pad = shadow_blur_pad(blur)
    cw, ch = int(w) + 2 * pad, int(h) + 2 * pad
    mask = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [pad, pad, pad + int(w) - 1, pad + int(h) - 1],
        radius,
        fill=255,
    )
    if blur:
        mask = fast_gaussian_blur(mask, blur)
    shadow = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    shadow.putalpha(mask.point(lambda v: (v * eff_alpha) // 255))
    return shadow


def render_glow_plate(
    color: tuple[int, int, int] = (240, 180, 41),
    alpha: int = 110,
    size: int = 900,
    blur: int = 40,
    *,
    cache_dir: Path | None = None,
) -> Path:
    """Headless vectorized radial light pool generator; returns cached file Path."""
    dest_dir = (REPO_ROOT / "assets" / "real" / "graded") if cache_dir is None else Path(cache_dir)
    key = cache_key("glow", (PLATE_CACHE_VER, tuple(color), alpha, size, blur)) + ".png"
    out = dest_dir / key
    if not is_valid_cached_file(out):
        img = make_radial_glow_image(color=color, alpha=alpha, size=size, blur=blur)
        atomic_save_image(img, out)
    return out


def composite_radial_glow(
    img: Image.Image,
    bbox: tuple[float, float, float, float],
    color: tuple[int, int, int],
    alpha: int = 110,
    blur_radius: int | None = None,
) -> Image.Image:
    """Composite a soft radial glow using a downsampled L-mask blur for 4K/8K speed."""
    if alpha <= 0:
        return img.copy()
    w, h = img.size
    x0, y0, x1, y1 = bbox
    max_dim = max(w, h)
    scale = 8 if max_dim >= 5000 else (4 if max_dim >= 1600 else 1)
    mw, mh = max(16, w // scale), max(16, h // scale)
    mask = Image.new("L", (mw, mh), 0)
    clamped_alpha = max(0, min(255, int(alpha)))
    ImageDraw.Draw(mask).ellipse(
        [x0 / scale, y0 / scale, x1 / scale, y1 / scale],
        fill=clamped_alpha,
    )
    radius = max(1, int(round(abs(x1 - x0) / 4.0))) if blur_radius is None else int(blur_radius)
    if radius > 0:
        scaled_radius = max(1, radius // scale) if scale > 1 else radius
        mask = mask.filter(ImageFilter.GaussianBlur(scaled_radius))
    if scale > 1:
        mask = mask.resize((w, h), Image.Resampling.BILINEAR)
    out = (img if img.mode == "RGB" else img.convert("RGB")).copy()
    out.paste(tuple(color[:3]), (0, 0), mask)
    return out


def make_radial_glow_image(color=(240, 180, 41), alpha: int = 110, size: int = 900, blur: int = 40):
    """Canonical vectorized PIL RGBA radial glow generator with pure-PIL fallback."""
    if np is None:
        ms = min(int(size), 256)
        half = ms / 2.0
        inv_half = 1.0 / max(1e-6, half)
        eff_alpha = float(max(0, min(255, int(alpha))))
        buf = bytearray(ms * ms)
        for y in range(ms):
            dy = (y - half) * inv_half
            dy2 = dy * dy
            row_off = y * ms
            for x in range(ms):
                dx = (x - half) * inv_half
                dist = math.sqrt(dx * dx + dy2)
                if dist < 1.0:
                    falloff = 1.0 - dist
                    v = int(eff_alpha * (falloff * falloff))
                    buf[row_off + x] = 255 if v > 255 else v
        alpha_mask = Image.frombytes("L", (ms, ms), bytes(buf))
        if ms != size:
            alpha_mask = alpha_mask.resize((size, size), Image.Resampling.BILINEAR)
        if blur and blur > 0:
            alpha_mask = fast_gaussian_blur(alpha_mask, float(blur))
        rgba_img = Image.new("RGBA", (size, size), (int(color[0]), int(color[1]), int(color[2]), 0))
        rgba_img.putalpha(alpha_mask)
        return rgba_img
    half = size / 2.0
    yy, xx = np.ogrid[:size, :size]
    dist = np.hypot(xx - half, yy - half) / half
    falloff = np.clip(1.0 - dist, 0.0, 1.0)
    a_arr = np.clip(alpha * (falloff * falloff), 0.0, 255.0).astype(np.uint8)
    rgba = np.empty((size, size, 4), dtype=np.uint8)
    rgba[:, :, 0] = color[0]
    rgba[:, :, 1] = color[1]
    rgba[:, :, 2] = color[2]
    rgba[:, :, 3] = a_arr
    return Image.fromarray(rgba, mode="RGBA").filter(ImageFilter.GaussianBlur(blur))


class ChapterPlateEngine:
    """Headless-safe, cache-before-build 8K (7680x4320) chapter plate engine.

    - Zero import-time or `__init__`-time `mkdir()` calls (directories are created
      lazily only on cache-miss writes via `atomic_save_image`).
    - Incorporates deterministic SHA-256 content hashes of source files into cache
      keys so fresh git checkouts never invalidate caches while replaced assets
      never serve stale renders.
    - Checks disk cache BEFORE decoding (`Image.open`), cropping, blurring, or
      compositing 8K plates so warm renders hit disk immediately with zero wasted work.
    - Vectorizes bleed gradients and alpha masks with NumPy.
    """

    def __init__(
        self,
        subdir: str,
        cache_subdir: str = "graded",
        center_mode: bool = False,
        real_root: str | Path | None = None,
        prefer_real_photo: bool = True,
        fetch_remote: bool | None = None,
        target_size: tuple[int, int] | str | None = None,
        respect_manim_config: bool = True,
        offline: bool = False,
        crop_mode: str | None = None,
        profile: str | None = None,
    ):
        self.subdir = subdir
        base_root = (
            Path(real_root).resolve()
            if real_root is not None
            else (Path(__file__).resolve().parent.parent / "assets" / "real")
        )
        self.real_root = base_root
        self.assets_dir = base_root / subdir if subdir else base_root
        self.cache_dir = self.assets_dir / cache_subdir
        if crop_mode is not None:
            norm_crop = str(crop_mode).strip().lower()
            self.crop_mode = norm_crop
            self.center_mode = norm_crop in ("center", "centered", "focal")
        else:
            self.center_mode = bool(center_mode)
            self.crop_mode = "center" if self.center_mode else "edge"
        self.prefer_real_photo = bool(prefer_real_photo)
        self.offline = bool(offline)
        self.fetch_remote = False if self.offline else fetch_remote
        self.target_size = target_size
        self.profile = profile
        self.respect_manim_config = bool(respect_manim_config)

    def plate_size(self, target_size: tuple[int, int] | str | None = None) -> tuple[int, int]:
        """Return effective `(w, h)` pixel dimensions for plate rendering."""
        return resolve_plate_resolution(
            target_size if target_size is not None else self.target_size,
            profile=self.profile,
            respect_manim_config=self.respect_manim_config,
        )

    def _allow_remote_fetch(self) -> bool:
        if self.offline:
            return False
        return remote_photo_fetch_enabled(self.fetch_remote)

    def resolve_source_path(self, name: str) -> Path:
        """Resolve and strictly contain a source photo path without decoding pixels.

        Always preserves existing local photos under `assets/real/`. When missing
        and not offline, attempts real photo resolution via `media_selector` and
        discards procedural geometric fallbacks so callers render a clean dark
        indigo backdrop instead.
        """
        base = self.assets_dir.resolve()
        raw = str(name).strip().replace("\\", "/")
        should_fetch = self._allow_remote_fetch()
        prefixes = getattr(self, "canonical_prefixes", None)
        if prefixes is None:
            prefixes = _default_canonical_asset_prefixes()
        if self.subdir and base.name == self.subdir and (
            any(raw.startswith(pref) for pref in prefixes)
            or (not (base / raw).exists() and (base.parent / raw).exists())
        ):
            path, rel = resolve_canonical_asset_path(base.parent, self.subdir, raw, canonical_prefixes=prefixes)
            if path.exists() or self.offline:
                return path
            meta = _ensure_asset_via_resolver(rel, fetch_remote=should_fetch)
            path, _ = resolve_canonical_asset_path(base.parent, self.subdir, raw, canonical_prefixes=prefixes)
            if _is_procedural_meta(meta) and path.exists():
                try:
                    path.unlink()
                except OSError:
                    pass
            return path
        path = resolve_contained_asset_path(base, name)
        if path.exists() or self.offline:
            return path
        rel = f"{self.subdir}/{name}" if self.subdir else str(name)
        meta = _ensure_asset_via_resolver(rel, fetch_remote=should_fetch)
        path = resolve_contained_asset_path(base, name)
        if _is_procedural_meta(meta) and path.exists():
            try:
                path.unlink()
            except OSError:
                pass
        return path

    def open(self, name: str) -> Image.Image:
        if self.offline:
            src_path = self.resolve_source_path(name)
            if src_path.exists():
                with safe_open_image(src_path) as im:
                    return im.convert("RGB")
            raise FileNotFoundError(
                f"Photographic asset not found in offline mode: {name!r} (expected at {src_path})"
            )
        return open_asset_rgb(
            self.assets_dir,
            self.subdir,
            name,
            allow_remote=self._allow_remote_fetch(),
        )

    def key(
        self,
        prefix: str,
        params: object,
        source_path=None,
        *,
        size: tuple[int, int] | None = None,
        crop_mode: str | None = None,
    ) -> str:
        w, h = size if size is not None else self.plate_size()
        eff_crop = crop_mode if crop_mode is not None else self.crop_mode
        return f"{cache_key(prefix, (PLATE_CACHE_VER, w, h, eff_crop, params), source_path=source_path)}.jpg"

    def cover(
        self,
        img: Image.Image,
        w: int,
        h: int,
        focus: tuple[float, float] = (0.5, 0.5),
        zoom: float = 1.0,
    ) -> Image.Image:
        return cover_crop(img, w, h, focus=focus, zoom=zoom, center_mode=self.center_mode)

    def grade(
        self,
        img: Image.Image,
        darken: float = 0.60,
        tint: float = 0.22,
        sat: float = 1.12,
        con: float = 1.08,
        sharpen: bool = False,
    ) -> Image.Image:
        return grade_image(
            img, darken=darken, tint=tint, sat=sat, con=con,
            tint_rgb=INDIGO_RGB, sharpen=sharpen,
        )

    def finish(
        self,
        img: Image.Image,
        scrims: tuple[tuple[str, float, float], ...] = (("bottom", 0.75, 0.45), ("top", 0.55, 0.32)),
        vignette_strength: float = 0.5,
    ) -> Image.Image:
        return finish_plate_image(img, scrims=scrims, vignette_strength=vignette_strength)

    def mob(
        self,
        img: Image.Image | None,
        key: str,
        width: float | None = None,
        height: float | None = None,
        quality: int = 92,
        z_index: int | None = None,
    ):
        return build_plate_mob(
            img, self.cache_dir / key, width=width, height=height,
            quality=quality, z_index=z_index,
        )

    def render_plate_to_cache(
        self,
        name: str,
        darken: float = 0.55,
        tint: float = 0.34,
        focus: tuple[float, float] = (0.5, 0.5),
        sat: float = 1.14,
        scrims: tuple[tuple[str, float, float], ...] = (("bottom", 0.88, 0.55), ("top", 0.62, 0.38)),
        zoom: float = 1.0,
        blur: float = 0,
        sharpen: bool = False,
        quality: int = 92,
        target_size: tuple[int, int] | str | None = None,
    ) -> Path:
        """Headless cache-before-build plate renderer returning the cached Path."""
        src_path = self.resolve_source_path(name)
        w, h = self.plate_size(target_size)
        norm_name = str(name).strip().replace("\\", "/")
        key = self.key(
            f"p_{Path(name).stem}",
            (norm_name, darken, tint, focus, sat, scrims, zoom, blur, sharpen, quality),
            source_path=src_path,
            size=(w, h),
        )
        out = self.cache_dir / key
        if is_valid_cached_file(out):
            return out
        img = self.grade(
            self.cover(self.open(name), w, h, focus, zoom),
            darken, tint, sat, sharpen=sharpen,
        )
        if blur:
            img = fast_gaussian_blur(img, scale_filter_radius(blur, w))
        finished = self.finish(img, scrims)
        return atomic_save_image(finished, out, quality=quality)

    def plate(
        self,
        name: str,
        darken: float = 0.55,
        tint: float = 0.34,
        focus: tuple[float, float] = (0.5, 0.5),
        sat: float = 1.14,
        scrims: tuple[tuple[str, float, float], ...] = (("bottom", 0.88, 0.55), ("top", 0.62, 0.38)),
        zoom: float = 1.0,
        blur: float = 0,
        sharpen: bool = False,
        z_index: int | None = None,
        target_size: tuple[int, int] | str | None = None,
    ):
        out = self.render_plate_to_cache(
            name, darken=darken, tint=tint, focus=focus, sat=sat,
            scrims=scrims, zoom=zoom, blur=blur, sharpen=sharpen,
            target_size=target_size,
        )
        return build_plate_mob(None, out, z_index=z_index)

    def render_bleed_to_cache(
        self,
        name: str,
        side: str = "right",
        frac: float = 0.58,
        darken: float = 0.72,
        tint: float = 0.22,
        focus: tuple[float, float] = (0.5, 0.5),
        zoom: float = 1.0,
        blur: float = 0,
        quality: int = 92,
        target_size: tuple[int, int] | str | None = None,
    ) -> Path:
        """Vectorized cache-before-build side-bleed plate renderer."""
        src_path = self.resolve_source_path(name)
        w, h = self.plate_size(target_size)
        norm_name = str(name).strip().replace("\\", "/")
        key = self.key(
            f"b_{Path(name).stem}",
            (norm_name, side, frac, darken, tint, focus, zoom, blur, quality),
            source_path=src_path,
            size=(w, h),
        )
        out = self.cache_dir / key
        if is_valid_cached_file(out):
            return out
        if np is None:
            inv_w = 1.0 / float(max(w, 1))
            bg_bytes = bytearray(w * 3)
            for idx in range(w):
                t = idx * inv_w
                off = idx * 3
                bg_bytes[off] = min(255, int(13.0 + 20.0 * t))
                bg_bytes[off + 1] = min(255, int(1.0 + 7.0 * t))
                bg_bytes[off + 2] = min(255, int(34.0 + 30.0 * t))
            base_img = Image.frombytes("RGB", (w, 1), bytes(bg_bytes)).resize(
                (w, h), Image.Resampling.NEAREST
            )
        else:
            t_bg = np.arange(w, dtype=np.float32) / float(w)
            bg_row = np.stack([
                np.clip(13.0 + 20.0 * t_bg, 0, 255).astype(np.uint8),
                np.clip(1.0 + 7.0 * t_bg, 0, 255).astype(np.uint8),
                np.clip(34.0 + 30.0 * t_bg, 0, 255).astype(np.uint8),
            ], axis=-1)
            base_img = Image.fromarray(bg_row[None, :, :], mode="RGB").resize(
                (w, h), Image.Resampling.NEAREST
            )
        pw = int(w * frac)
        ph = self.grade(self.cover(self.open(name), pw, h, focus, zoom), darken, tint, sat=1.18)
        if blur:
            ph = fast_gaussian_blur(ph, scale_filter_radius(blur, w))
        seam_blur = scale_filter_radius(24.0, w, min_radius=1.0)
        if np is None:
            inv_pw = 1.0 / float(max(pw, 1))
            m_bytes = bytearray(pw)
            for idx in range(pw):
                tm = idx * inv_pw
                a = tm / 0.36 if side == "right" else (1.0 - tm) / 0.36
                if a <= 0.0:
                    m_bytes[idx] = 0
                elif a >= 1.0:
                    m_bytes[idx] = 255
                else:
                    m_bytes[idx] = min(255, int(255.0 * (a * a)))
            mask = Image.frombytes("L", (pw, 1), bytes(m_bytes)).filter(
                ImageFilter.GaussianBlur(seam_blur)
            ).resize((pw, h), Image.Resampling.NEAREST)
        else:
            t_m = np.arange(pw, dtype=np.float32) / float(max(pw, 1))
            a = np.clip(t_m / 0.36 if side == "right" else (1.0 - t_m) / 0.36, 0.0, 1.0)
            mask_row = np.clip(255.0 * (a * a), 0, 255).astype(np.uint8)
            mask = Image.fromarray(mask_row[None, :], mode="L").filter(
                ImageFilter.GaussianBlur(seam_blur)
            ).resize((pw, h), Image.Resampling.NEAREST)
        base_img.paste(ph, (w - pw if side == "right" else 0, 0), mask)
        finished = self.finish(base_img, (("bottom", 0.7, 0.4), ("top", 0.5, 0.32)))
        return atomic_save_image(finished, out, quality=quality)

    def bleed(
        self,
        name: str,
        side: str = "right",
        frac: float = 0.58,
        darken: float = 0.72,
        tint: float = 0.22,
        focus: tuple[float, float] = (0.5, 0.5),
        zoom: float = 1.0,
        blur: float = 0,
        z_index: int | None = None,
        target_size: tuple[int, int] | str | None = None,
    ):
        out = self.render_bleed_to_cache(
            name, side=side, frac=frac, darken=darken, tint=tint,
            focus=focus, zoom=zoom, blur=blur, target_size=target_size,
        )
        return build_plate_mob(None, out, z_index=z_index)

    def render_split_to_cache(
        self,
        right_rel: str,
        left_rel: str,
        darken: float = 0.66,
        tint: float = 0.28,
        seam: float = 0.5,
        rfocus: tuple[float, float] = (0.5, 0.5),
        lfocus: tuple[float, float] = (0.5, 0.5),
        rzoom: float = 1.0,
        lzoom: float = 1.0,
        rsat: float = 1.16,
        lsat: float = 1.16,
        rblur: float = 0,
        lblur: float = 0,
        scrims: tuple[tuple[str, float, float], ...] = (("top", 0.62, 0.36), ("bottom", 0.86, 0.46)),
        quality: int = 92,
        target_size: tuple[int, int] | str | None = None,
    ) -> Path:
        """Cache-before-build split-plate compositor."""
        r_src = self.resolve_source_path(right_rel)
        l_src = self.resolve_source_path(left_rel)
        w, h = self.plate_size(target_size)
        key = self.key(
            "xs_" + right_rel.replace("/", "_") + "_" + left_rel.replace("/", "_"),
            (right_rel, left_rel, darken, tint, seam, rfocus, lfocus, rzoom, lzoom, rsat, lsat, rblur, lblur, scrims, quality),
            source_path=(r_src, l_src),
            size=(w, h),
        )
        out = self.cache_dir / key
        if is_valid_cached_file(out):
            return out

        def _side(rel, focus, zoom, sat, blur):
            im = self.cover(self.open(rel), w, h, focus, zoom)
            if blur:
                im = fast_gaussian_blur(im, scale_filter_radius(blur, w))
            return self.grade(im, darken, tint, sat)

        r_img = _side(right_rel, rfocus, rzoom, rsat, rblur)
        l_img = _side(left_rel, lfocus, lzoom, lsat, lblur)
        res_scale = w / float(UHD_4K_W)
        mask_1d = Image.new("L", (w, 1), 0)
        ImageDraw.Draw(mask_1d).rectangle([int(w * seam), 0, w, 0], fill=255)
        mask = mask_1d.filter(ImageFilter.GaussianBlur(max(1, round(46 * res_scale)))).resize(
            (w, h), Image.Resampling.NEAREST
        )
        img = Image.composite(r_img, l_img, mask)
        seam_1d = Image.new("RGBA", (w, 1), (0, 0, 0, 0))
        sx = int(w * seam)
        seam_half = max(1, round(26 * res_scale))
        ImageDraw.Draw(seam_1d).rectangle(
            [sx - seam_half, 0, sx + seam_half, 0], fill=(4, 0, 16, 120)
        )
        seam_blurred = seam_1d.filter(ImageFilter.GaussianBlur(max(1, round(30 * res_scale))))
        bbox = seam_blurred.getbbox()
        if bbox is not None:
            x0, _, x1, _ = bbox
            seam_strip = seam_blurred.crop((x0, 0, x1, 1)).resize(
                (x1 - x0, h), Image.Resampling.NEAREST
            )
            img.paste(seam_strip, (x0, 0), seam_strip)
        finished = self.finish(img, scrims)
        return atomic_save_image(finished, out, quality=quality)

    def split_rel(
        self,
        right_rel: str,
        left_rel: str,
        darken: float = 0.66,
        tint: float = 0.28,
        seam: float = 0.5,
        rfocus: tuple[float, float] = (0.5, 0.5),
        lfocus: tuple[float, float] = (0.5, 0.5),
        rzoom: float = 1.0,
        lzoom: float = 1.0,
        rsat: float = 1.16,
        lsat: float = 1.16,
        rblur: float = 0,
        lblur: float = 0,
        scrims: tuple[tuple[str, float, float], ...] = (("top", 0.62, 0.36), ("bottom", 0.86, 0.46)),
        target_size: tuple[int, int] | str | None = None,
    ):
        out = self.render_split_to_cache(
            right_rel, left_rel, darken=darken, tint=tint, seam=seam,
            rfocus=rfocus, lfocus=lfocus, rzoom=rzoom, lzoom=lzoom,
            rsat=rsat, lsat=lsat, rblur=rblur, lblur=lblur, scrims=scrims,
            target_size=target_size,
        )
        return build_plate_mob(None, out)

    def _prep_image(
        self,
        name: str,
        darken: float = 0.55,
        tint: float = 0.34,
        focus: tuple[float, float] = (0.5, 0.5),
        zoom: float = 1.0,
        sat: float = 1.14,
        blur: float = 0,
        crop: tuple[float, float, float, float] | None = None,
        con: float = 1.09,
        sharpen: bool = False,
        target_size: tuple[int, int] | str | None = None,
    ) -> Image.Image:
        w, h = self.plate_size(target_size)
        img = self.open(name)
        if crop:
            img = img.crop((
                int(img.width * crop[0]),
                int(img.height * crop[1]),
                int(img.width * crop[2]),
                int(img.height * crop[3]),
            ))
        img = self.cover(img, w, h, focus, zoom)
        if blur:
            img = fast_gaussian_blur(img, scale_filter_radius(blur, w))
        return self.grade(img, darken=darken, tint=tint, sat=sat, con=con, sharpen=sharpen)

    def base(
        self,
        name: str,
        darken: float,
        tint: float,
        focus: tuple[float, float] = (0.5, 0.5),
        zoom: float = 1.0,
        sat: float = 1.12,
        blur: float = 0,
        crop: tuple[float, float, float, float] | None = None,
        target_size: tuple[int, int] | str | None = None,
    ) -> Image.Image:
        return self._prep_image(
            name, darken=darken, tint=tint, focus=focus, zoom=zoom,
            sat=sat, blur=blur, crop=crop, target_size=target_size,
        )

    def ext_plate(
        self,
        rel: str,
        darken: float = 0.66,
        tint: float = 0.28,
        focus: tuple[float, float] = (0.5, 0.5),
        sat: float = 1.16,
        scrims: tuple[tuple[str, float, float], ...] = (("bottom", 0.82, 0.46), ("top", 0.58, 0.34)),
        zoom: float = 1.0,
        blur: float = 0,
        crop: tuple[float, float, float, float] | None = None,
        con: float = 1.10,
        target_size: tuple[int, int] | str | None = None,
    ):
        src_path = self.resolve_source_path(rel)
        w, h = self.plate_size(target_size)
        key = self.key(
            "xp_" + rel.replace("/", "_"),
            (darken, tint, focus, sat, scrims, zoom, blur, crop, con),
            source_path=src_path,
            size=(w, h),
        )
        if is_valid_cached_file(self.cache_dir / key):
            return self.mob(None, key)
        img = self._prep_image(
            rel, darken=darken, tint=tint, focus=focus, zoom=zoom,
            sat=sat, blur=blur, crop=crop, con=con, target_size=(w, h),
        )
        return self.mob(self.finish(img, scrims), key)

    def plate2(
        self,
        name: str,
        focus: tuple[float, float] = (0.5, 0.5),
        darken: float = 0.82,
        tint: float = 0.16,
        scrims: tuple[tuple[str, float, float], ...] = (("bottom", 0.62, 0.4),),
        flip: bool = False,
        sat: float = 1.18,
        warm: float = 0.0,
        glow: tuple | None = None,
        blur: float = 0,
        w: int | None = None,
        h: int | None = None,
        crop: tuple[float, float, float, float] | None = None,
        target_size: tuple[int, int] | str | None = None,
        sharpen: bool | None = None,
    ):
        src_path = self.resolve_source_path(name)
        if w is None or h is None:
            pw, ph = self.plate_size(target_size)
            w = pw if w is None else int(w)
            h = ph if h is None else int(h)
        eff_sharpen = (max(w, h) >= UHD_4K_W) if sharpen is None else bool(sharpen)
        key = self.key(
            f"fixb_{Path(name).stem}",
            (PLATE_CACHE_VER, name, crop, focus, darken, tint, scrims, flip, sat, warm, glow, blur, w, h, eff_sharpen),
            source_path=src_path,
            size=(w, h),
        )
        if is_valid_cached_file(self.cache_dir / key):
            return self.mob(None, key)
        src = self.open(name)
        if crop:
            src = src.crop((
                round(src.width * crop[0]),
                round(src.height * crop[1]),
                round(src.width * crop[2]),
                round(src.height * crop[3]),
            ))
        img = self.cover(src, w, h, focus)
        if blur:
            img = fast_gaussian_blur(img, scale_filter_radius(blur, w))
        if flip:
            img = img.transpose(Image.FLIP_LEFT_RIGHT)
        # Single-pass 3x4 affine matrix grade (color + contrast + brightness + warm + indigo tint)
        img = grade_image(
            img,
            darken=darken,
            tint=tint,
            sat=sat,
            con=1.10,
            tint_rgb=INDIGO_RGB,
            sharpen=eff_sharpen,
            warm=warm,
        )
        if glow:
            gx, gy, col, alpha = glow
            rx, ry = int(w * 0.45), int(h * 0.50)
            img = composite_radial_glow(
                img,
                (w * gx - rx, h * gy - ry, w * gx + rx, h * gy + ry),
                col,
                alpha=alpha,
                blur_radius=int(210 * w / 2560),
            )
        # Single-pass fused vignette + directional scrim composite
        img = self.finish(img, scrims=scrims, vignette_strength=0.34)
        return self.mob(img, key)

    def glow_mob(
        self,
        color: tuple[int, int, int] = (240, 180, 41),
        width: float = 5.0,
        alpha: int = 120,
        z_index: int | None = None,
    ):
        mob = manim_mod().ImageMobject(str(render_glow_plate(color=color, alpha=alpha)))
        mob.scale_to_fit_width(width)
        mob._is_ambient_glow = True
        if z_index is not None:
            mob.set_z_index(z_index)
        return mob


__all__ = [
    "INDIGO_RGB", "DARK_VIGNETTE_RGB", "SCRIM_RGB",
    "DEFAULT_W", "DEFAULT_H", "UHD_4K_W", "UHD_4K_H", "MASTER_8K_W", "MASTER_8K_H", "PREVIEW_HD_W", "PREVIEW_HD_H",
    "FILTER_REF_W",
    "register_asset_resolver", "composite_radial_glow", "make_radial_glow_image", "render_glow_plate",
    "get_frame_dimensions", "plate_resolution_for_frame", "resolve_plate_resolution", "scale_filter_radius",
    "resolve_contained_asset_path", "resolve_canonical_asset_path",
    "atomic_save_image", "fast_gaussian_blur", "open_asset_rgb", "cache_key", "cover_crop", "grade_image",
    "scrim_image", "finish_plate_image",
    "build_plate_mob", "ChapterPlateEngine",
    "rounded_mask", "shadow_layer",
]
