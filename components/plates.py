"""Parameterized PIL plate grading, scrims, vignettes, and framed photo cards.

Unifies the duplicated PIL helpers previously copy-pasted across shots02,
shots05, and shots11 into a single parameterized module with deterministic
disk caching, headless importability (no top-level Manim import), strict
path containment, and dynamic aspect-aware scaling for 16:9 landscape frames.
"""
from __future__ import annotations

import hashlib
import math
import os
import re
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

from components.tokens import (
    C,
    REPO_ROOT,
    _manim,
    hex_to_rgb,
    is_offline_mode,
    safe_open_image,
)

try:
    import numpy as np
except ImportError:  # pragma: no cover - optional in bare stdlib CLI environments
    np = None

try:
    from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter
except ImportError:  # pragma: no cover - optional in bare stdlib CLI environments
    Image = ImageChops = ImageDraw = ImageEnhance = ImageFilter = None

INDIGO_RGB = (18, 0, 43)
DARK_VIGNETTE_RGB = (6, 0, 18)
SCRIM_RGB = (8, 0, 24)
UHD_4K_W, UHD_4K_H = 3840, 2160
MASTER_8K_W, MASTER_8K_H = 7680, 4320
DEFAULT_W, DEFAULT_H = MASTER_8K_W, MASTER_8K_H
PREVIEW_HD_W, PREVIEW_HD_H = 1280, 720
FILTER_REF_W = UHD_4K_W
PLATE_CACHE_VER = "mustafa-dec30-8k-tonemap3"


def _rgb_tuple(color: str | tuple[int, int, int]) -> tuple[int, int, int]:
    return hex_to_rgb(color) if isinstance(color, str) else tuple(color)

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
        cfg = _manim().config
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


def _compensated_canvas_width(target_width: float, visible_px_w: int, canvas_px_w: int) -> float:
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
    h = hashlib.sha256()
    with Path(resolved_path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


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


def _is_valid_cached_file(path: Path) -> bool:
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


def atomic_save_image(img, dest_path, **save_kwargs):
    """Write a PIL image atomically via a sibling temp file + os.replace()."""
    dest_path = Path(dest_path)
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    suffix = dest_path.suffix or ".png"
    if suffix.lower() == ".png" or str(save_kwargs.get("format", "")).upper() == "PNG":
        save_kwargs.setdefault("compress_level", 1)
    fd, tmp_name = tempfile.mkstemp(
        dir=str(dest_path.parent),
        prefix=f".{dest_path.stem}.",
        suffix=f".tmp{suffix}",
    )
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        img.save(tmp_path, **save_kwargs)
        if not tmp_path.is_file() or tmp_path.stat().st_size <= 0:
            raise OSError(f"Atomic image save produced empty file: {tmp_path}")
        os.replace(tmp_path, dest_path)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    return dest_path


CANONICAL_ASSET_PREFIXES = ("ch02_04/", "ch05_07/", "ch08_10/", "ch11_14/", "extra-sources/")


def resolve_canonical_asset_path(real_dir, chapter_subdir, name):
    """Resolve a canonical asset key strictly inside `real_dir` with zero `..` traversal.

    Resolution order:
    1. Reject absolute paths, null bytes, and any `..` segments via `resolve_contained_asset_path`.
    2. If `name` starts with a known root prefix (`ch02_04/`, `ch05_07/`, `ch08_10/`,
       `ch11_14/`, `extra-sources/`), resolve relative to `real_dir`.
    3. If `chapter_subdir` is provided, check `real_dir / chapter_subdir / name`; if missing
       but `real_dir / name` exists, resolve to `real_dir / name` (root-level canonical asset).
    4. Return `(resolved_path, canonical_rel_posix)` strictly contained in `real_dir`.
    """
    real_root = Path(real_dir).resolve()
    raw = str(name).strip().replace("\\", "/")
    # Validate syntax & containment on raw token first (blocks '..', '/', drive letters, null bytes)
    _ = resolve_contained_asset_path(real_root, raw)

    if any(raw.startswith(pref) for pref in CANONICAL_ASSET_PREFIXES) or not chapter_subdir:
        dest = resolve_contained_asset_path(real_root, raw)
    else:
        sub_dest = resolve_contained_asset_path(real_root, f"{chapter_subdir}/{raw}")
        root_dest = resolve_contained_asset_path(real_root, raw)
        dest = sub_dest if sub_dest.exists() or not root_dest.exists() else root_dest
    return dest, dest.relative_to(real_root).as_posix()


def open_asset_rgb(assets_dir, subdir_prefix, name, *, allow_remote: bool | None = None):
    """Open a real photographic asset under `assets_dir` as RGB, strictly contained via `is_relative_to()`.

    Fail-fast photographic contract: never silently falls back to a flat indigo plate.
    When a local photo is missing, invokes any resolver registered via `register_asset_resolver`
    only when remote fetches are allowed by both `allow_remote` and offline environment guards;
    if the file is still unavailable or only procedural metadata is returned, raises a
    descriptive `FileNotFoundError` naming the missing asset key and path.
    """
    eff_remote = _remote_photo_fetch_enabled(allow_remote)
    base = Path(assets_dir).resolve()
    raw = str(name).strip().replace("\\", "/")
    if subdir_prefix and base.name == subdir_prefix and (
        any(raw.startswith(pref) for pref in CANONICAL_ASSET_PREFIXES)
        or (not (base / raw).exists() and (base.parent / raw).exists())
    ):
        real_root = base.parent
        path, rel = resolve_canonical_asset_path(real_root, subdir_prefix, raw)
        if path.exists():
            with safe_open_image(path) as im:
                return im.convert("RGB")
        meta = _ensure_asset_via_resolver(rel, fetch_remote=eff_remote) if eff_remote else None
        path, _ = resolve_canonical_asset_path(real_root, subdir_prefix, raw)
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


NEUTRAL_SCRIM_RGB = (6, 9, 20)
REAL_PHOTO_DEFAULT_DARKEN = 0.50
REAL_PHOTO_DEFAULT_TINT = 0.12
# SDR ITU-R BT.709 luminance-preserving background-plate tone-mapping parameters.
# Smooth C1 transition over [0.60, 0.95] removes the old 0.85 step discontinuity,
# preserves dark/dusk architectural detail on mobile screens, and keeps bright
# highlights bounded for WCAG 2.2 AA/AAA and WCAG 3.0 APCA compliance.
BT709_LUMA_WEIGHTS = (0.2126, 0.7152, 0.0722)
BG_PLATE_DARKEN_LIFT = 1.12
BG_PLATE_TONEMAP_KNEE = 44.0
BG_PLATE_TONEMAP_CEIL = 84.0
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
    wr, wg, wb = BT709_LUMA_WEIGHTS
    if np is not None:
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

    # Pillow-only C-level fallback: compute BT.709 luma via matrix convert, then multiply RGB by ratio LUT
    luma_mat = (wr, wg, wb, 0.0, wr, wg, wb, 0.0, wr, wg, wb, 0.0)
    luma_ch = img.convert("RGB", luma_mat).getchannel(0)
    ratio_lut = [255] + [
        max(0, min(255, int(round(255.0 * (_tone_map_shoulder_luma(float(v), weight) / float(v))))))
        for v in range(1, 256)
    ]
    scale_ch = luma_ch.point(ratio_lut)
    return ImageChops.multiply(img, Image.merge("RGB", (scale_ch, scale_ch, scale_ch)))


def _remote_photo_fetch_enabled(fetch_remote: bool | None = None) -> bool:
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


def photo_scrim_grade(
    img,
    darken=REAL_PHOTO_DEFAULT_DARKEN,
    tint=REAL_PHOTO_DEFAULT_TINT,
    sat=1.08,
    con=1.07,
    tint_rgb=NEUTRAL_SCRIM_RGB,
    sharpen=False,
):
    """Preserve real concrete 8K photo detail with a subtle neutral dark scrim for WCAG 2.2 AA contrast.

    Unlike heavy indigo/yellow procedural washes, this keeps photographic textures and
    natural colors clearly recognizable while keeping text contrast >= 4.5:1.
    """
    return grade_image(
        img,
        darken=darken,
        tint=tint,
        sat=sat,
        con=con,
        tint_rgb=tint_rgb,
        sharpen=sharpen,
    )


_WARM_RGB = (255.0, 166.0, 66.0)


def grade_image(img, darken=0.60, tint=0.22, sat=1.12, con=1.08,
                tint_rgb=INDIGO_RGB, sharpen=False, warm=0.0):
    """Apply saturation, contrast, brightness, optional warm glow, and dark-indigo tint
    in a single-pass C-level 3x4 affine color matrix transform (zero intermediate 8K copies)."""
    if img.mode != "RGB":
        img = img.convert("RGB")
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
    if sharpen:
        usm_radius = scale_filter_radius(2.2, img.width, min_radius=0.35)
        img = img.filter(ImageFilter.UnsharpMask(usm_radius, 68, 2))
    return img


def vignette_image(img, strength=0.5, blur_div=8):
    """Vectorized/fast soft radial dark-indigo vignette framing the focal center."""
    w, h = img.size
    if strength <= 0:
        return img.copy()
    # Compute smooth radial mask at 1/8 (8K) or 1/4 (4K) resolution for speed & low RAM
    max_dim = max(w, h)
    scale = 8 if max_dim >= 5000 else (4 if max_dim >= 1600 else 1)
    mw, mh = max(16, w // scale), max(16, h // scale)
    mask = Image.new("L", (mw, mh), 0)
    ImageDraw.Draw(mask).ellipse([-mw * 0.25, -mh * 0.35, mw * 1.25, mh * 1.35], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(max(1, mw // blur_div)))
    if scale > 1:
        mask = mask.resize((w, h), Image.Resampling.BILINEAR)
    dark = Image.blend(img, Image.new("RGB", (w, h), DARK_VIGNETTE_RGB), strength)
    return Image.composite(img, dark, mask)


def scrim_image(img, side, strength, frac):
    """Vectorized (with Pillow-only fallback) quadratic edge scrim (top/bottom/left/right)."""
    w, h = img.size
    if frac <= 0 or strength <= 0:
        return img.copy()
    if np is not None:
        if side in ("left", "right"):
            t = np.arange(w, dtype=np.float32) / float(w)
            a = np.clip(
                (frac - t) / frac if side == "left" else (t - (1.0 - frac)) / frac,
                0.0,
                1.0,
            )
            alpha_1d = np.clip(255.0 * strength * (a * a), 0.0, 255.0).astype(np.uint8)
            grad = Image.fromarray(alpha_1d[None, :], mode="L").resize((w, h), Image.Resampling.NEAREST)
        else:
            t = np.arange(h, dtype=np.float32) / float(h)
            a = np.clip(
                (t - (1.0 - frac)) / frac if side == "bottom" else (frac - t) / frac,
                0.0,
                1.0,
            )
            alpha_1d = np.clip(255.0 * strength * (a * a), 0.0, 255.0).astype(np.uint8)
            grad = Image.fromarray(alpha_1d[:, None], mode="L").resize((w, h), Image.Resampling.NEAREST)
    else:
        n = w if side in ("left", "right") else h
        vals = bytearray(n)
        inv_n = 1.0 / float(max(1, n))
        for i in range(n):
            t = i * inv_n
            if side in ("left", "top"):
                a = (frac - t) / frac
            else:
                a = (t - (1.0 - frac)) / frac
            if a <= 0.0:
                vals[i] = 0
            elif a >= 1.0:
                vals[i] = min(255, int(255.0 * strength))
            else:
                vals[i] = min(255, max(0, int(255.0 * strength * a * a)))
        strip_size = (w, 1) if side in ("left", "right") else (1, h)
        grad = Image.frombytes("L", strip_size, bytes(vals)).resize((w, h), Image.Resampling.NEAREST)
    fill = SCRIM_RGB + (255,) if img.mode == "RGBA" else SCRIM_RGB
    return Image.composite(Image.new(img.mode, (w, h), fill), img, grad)


def finish_plate_image(img, scrims=(("bottom", 0.75, 0.45), ("top", 0.55, 0.32)),
                       vignette_strength=0.5):
    """Apply fused radial vignette + ordered edge scrims in a single 1/8-scale mask composite."""
    w, h = img.size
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
        keep_im = Image.new("L", (mw, mh), 255)
        if vig_s > 0:
            vig_mask = Image.new("L", (mw, mh), 0)
            ImageDraw.Draw(vig_mask).ellipse([-mw * 0.25, -mh * 0.35, mw * 1.25, mh * 1.35], fill=255)
            vig_mask = vig_mask.filter(ImageFilter.GaussianBlur(max(1, mw // 8)))
            vig_lut = [
                max(0, min(255, int(round(255.0 * (1.0 - vig_s * (1.0 - v / 255.0))))))
                for v in range(256)
            ]
            keep_im = ImageChops.multiply(keep_im, vig_mask.point(vig_lut))
        for side, s, f in active_scrims:
            n = mw if side in ("left", "right") else mh
            vals = bytearray(n)
            inv_n = 1.0 / float(max(1, n))
            for i in range(n):
                t = i * inv_n
                a = (f - t) / f if side in ("left", "top") else (t - (1.0 - f)) / f
                if a <= 0.0:
                    vals[i] = 255
                elif a >= 1.0:
                    vals[i] = max(0, min(255, int(round(255.0 * (1.0 - s)))))
                else:
                    vals[i] = max(0, min(255, int(round(255.0 * (1.0 - min(1.0, s * a * a))))))
            strip_size = (mw, 1) if side in ("left", "right") else (1, mh)
            strip_im = Image.frombytes("L", strip_size, bytes(vals)).resize((mw, mh), Image.Resampling.NEAREST)
            keep_im = ImageChops.multiply(keep_im, strip_im)
        fused_mask = ImageChops.invert(keep_im)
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
    return out


def build_plate_mob(img, cache_path, width=None, height=None, quality=92, z_index=None, cover=True):
    """Save atomically (if needed) and wrap a graded PIL image as a full-frame ImageMobject.

    Checks the disk cache before invoking `img` when a lazy callable builder is provided,
    and writes via `atomic_save_image()` (temp file + os.replace) to prevent corruption.
    Dynamically adapts to `config.frame_width` and `config.frame_height` whenever
    `width`/`height` are omitted.
    """
    cache_path = Path(cache_path)
    if not _is_valid_cached_file(cache_path) and img is not None:
        built = img() if callable(img) else img
        if built is not None:
            atomic_save_image(built, cache_path, quality=quality)
    m = _manim()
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


def _resolve_target_px_scale(
    target_size=None,
    *,
    profile: str | None = None,
    respect_manim_config: bool = True,
    min_scale: int = 220,
) -> int:
    """Derive pixels-per-Manim-unit from active render resolution so 4K/8K photo cards stay crisp."""
    plate_w, _ = resolve_plate_resolution(
        target_size,
        profile=profile,
        respect_manim_config=respect_manim_config,
    )
    frame_w, _ = get_frame_dimensions()
    return max(int(min_scale), round(float(plate_w) / max(1e-6, float(frame_w))))


def _aspect_locked_card_pixels(width: float, height: float, px_scale: int) -> tuple[int, int]:
    """Compute `(px_w, px_h)` locked to exact `width / height` even when clamping minimum pixel floors."""
    target_ratio = float(width) / max(1e-6, float(height))
    px_w = max(400, round(float(width) * int(px_scale)))
    px_h = round(px_w / target_ratio)
    if px_h < 200:
        px_h = 200
        px_w = max(400, round(px_h * target_ratio))
    return int(px_w), int(px_h)


def make_photo_card(src_img, cache_path, width, height, focus=(0.5, 0.5),
                    darken=0.92, tint=0.12, sat=1.18, con=1.04,
                    border=C.CREAM, border_width=3, rounded=False,
                    corner_radius=0.09, shadow_color=C.BG_VOID,
                    shadow_opacity=0.55, shadow_offset=(0.09, -0.09),
                    px_scale=None, sharpen=False, center_mode=False,
                    target_size=None):
    """Parameterized framed photo card with depth shadow (unifies shots05 & shots11)."""
    cache_path = Path(cache_path)
    eff_px_scale = int(px_scale) if px_scale is not None else _resolve_target_px_scale(target_size)
    if not _is_valid_cached_file(cache_path):
        resolved_img = src_img() if callable(src_img) else src_img
        if isinstance(resolved_img, (str, Path)):
            with safe_open_image(resolved_img) as _opened_img:
                resolved_img = _opened_img.convert("RGB")
        px_w, px_h = _aspect_locked_card_pixels(width, height, eff_px_scale)
        graded = grade_image(
            cover_crop(resolved_img, px_w, px_h, focus=focus, center_mode=center_mode),
            darken=darken, tint=tint, sat=sat, con=con, sharpen=sharpen,
        )
        atomic_save_image(graded, cache_path, quality=93)
    m = _manim()
    mob = m.ImageMobject(str(cache_path))
    # Single isotropic scale: raster pixels are aspect-locked to width / height
    mob.scale_to_fit_width(width)
    if rounded:
        frame = m.RoundedRectangle(
            corner_radius=corner_radius, width=width + 0.07, height=height + 0.07,
            fill_opacity=0, stroke_color=border, stroke_width=border_width,
        )
        shadow = m.RoundedRectangle(
            corner_radius=corner_radius, width=width + 0.07, height=height + 0.07,
            fill_color=shadow_color, fill_opacity=shadow_opacity, stroke_width=0,
        )
    else:
        frame = m.Rectangle(
            width=width, height=height, stroke_color=border,
            stroke_width=border_width, stroke_opacity=0.85,
        )
        shadow = m.Rectangle(
            width=width, height=height, fill_color=shadow_color,
            fill_opacity=shadow_opacity, stroke_width=0,
        )
    shadow.shift([shadow_offset[0], shadow_offset[1], 0])
    return m.Group(shadow, mob, frame)


def _shadow_blur_pad(blur: float) -> int:
    """Return transparent blur margin (pixels per side) so Gaussian tails feather to 0 alpha."""
    r = float(blur or 0.0)
    if r <= 0.0:
        return 0
    return int(math.ceil(r * 3.0)) + 2


def rounded_mask(w, h, radius, blur=0):
    """L-mode rounded rectangle alpha mask with optional fast Gaussian feather."""
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w, h], radius, fill=255)
    return fast_gaussian_blur(mask, blur) if blur else mask


def shadow_layer(w, h, radius, blur, alpha=255):
    """Unified soft drop shadow with transparent blur padding and alpha/255 scaling.

    Adds transparent blur margins around the rounded rectangle before Gaussian blurring
    so all four outer edges feather cleanly to 0 alpha and translucent shadows never
    become opaque black.
    """
    eff_alpha = max(0, min(255, int(alpha)))
    pad = _shadow_blur_pad(blur)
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
    if not _is_valid_cached_file(out):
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
    base_rgb = img if img.mode == "RGB" else img.convert("RGB")
    glow_rgb = Image.new("RGB", (w, h), tuple(color[:3]))
    return Image.composite(glow_rgb, base_rgb, mask)


def make_radial_glow_image(color=(240, 180, 41), alpha: int = 110, size: int = 900, blur: int = 40):
    """Canonical vectorized (with Pillow-only fallback) PIL RGBA radial glow generator."""
    if np is not None:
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

    # Pillow-only fallback (no NumPy required)
    small = max(32, min(size, 128))
    half = small / 2.0
    a_bytes = bytearray(small * small)
    for y in range(small):
        dy = (y - half) / half
        dy2 = dy * dy
        row_off = y * small
        for x in range(small):
            dx = (x - half) / half
            dist = math.hypot(dx, dy) if (dx * dx + dy2) < 1.0 else 1.0
            falloff = max(0.0, 1.0 - dist)
            a_bytes[row_off + x] = min(255, max(0, int(alpha * falloff * falloff)))
    mask = Image.frombytes("L", (small, small), bytes(a_bytes))
    if small != size:
        mask = mask.resize((size, size), Image.Resampling.BILINEAR)
    img = Image.new("RGBA", (size, size), (int(color[0]), int(color[1]), int(color[2]), 255))
    img.putalpha(mask)
    return img.filter(ImageFilter.GaussianBlur(blur))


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
        return _remote_photo_fetch_enabled(self.fetch_remote)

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
        if self.subdir and base.name == self.subdir and (
            any(raw.startswith(pref) for pref in CANONICAL_ASSET_PREFIXES)
            or (not (base / raw).exists() and (base.parent / raw).exists())
        ):
            path, rel = resolve_canonical_asset_path(base.parent, self.subdir, raw)
            if path.exists() or self.offline:
                return path
            meta = _ensure_asset_via_resolver(rel, fetch_remote=should_fetch)
            path, _ = resolve_canonical_asset_path(base.parent, self.subdir, raw)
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

    def grade_real_photo(
        self,
        img: Image.Image,
        darken: float = REAL_PHOTO_DEFAULT_DARKEN,
        tint: float = REAL_PHOTO_DEFAULT_TINT,
        sat: float = 1.08,
        con: float = 1.07,
        sharpen: bool = False,
    ) -> Image.Image:
        """Grade a real concrete 8K photograph with a subtle neutral dark scrim (WCAG 2.2 AA)."""
        return photo_scrim_grade(
            img,
            darken=darken,
            tint=tint,
            sat=sat,
            con=con,
            tint_rgb=NEUTRAL_SCRIM_RGB,
            sharpen=sharpen,
        )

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

    def vignette(self, img: Image.Image, strength: float = 0.5, blur_div: int = 8) -> Image.Image:
        return vignette_image(img, strength=strength, blur_div=blur_div)

    def scrim(self, img: Image.Image, side: str, strength: float, frac: float) -> Image.Image:
        return scrim_image(img, side, strength, frac)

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

    def obj_mob(self, img: Image.Image | None, key: str, width: float):
        out = self.cache_dir / key
        if not _is_valid_cached_file(out) and img is not None:
            built = img() if callable(img) else img
            if built is not None:
                atomic_save_image(built, out)
        mob = _manim().ImageMobject(str(out))
        mob.scale_to_fit_width(width)
        return mob

    def glow_at(
        self,
        img: Image.Image,
        cx: int,
        cy: int,
        r: int,
        color: tuple[int, int, int],
        alpha: int = 110,
    ) -> Image.Image:
        return composite_radial_glow(
            img,
            (cx - r, cy - r, cx + r, cy + r),
            color,
            alpha=alpha,
            blur_radius=max(1, r // 2),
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
        if _is_valid_cached_file(out):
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
        if _is_valid_cached_file(out):
            return out
        if np is not None:
            t_bg = np.arange(w, dtype=np.float32) / float(w)
            bg_row = np.stack([
                np.clip(13.0 + 20.0 * t_bg, 0, 255).astype(np.uint8),
                np.clip(1.0 + 7.0 * t_bg, 0, 255).astype(np.uint8),
                np.clip(34.0 + 30.0 * t_bg, 0, 255).astype(np.uint8),
            ], axis=-1)
            base_img = Image.fromarray(bg_row[None, :, :], mode="RGB").resize(
                (w, h), Image.Resampling.NEAREST
            )
        else:
            bg_bytes = bytearray(w * 3)
            inv_w = 1.0 / float(max(1, w))
            for i in range(w):
                t = i * inv_w
                bg_bytes[3 * i] = min(255, int(13.0 + 20.0 * t))
                bg_bytes[3 * i + 1] = min(255, int(1.0 + 7.0 * t))
                bg_bytes[3 * i + 2] = min(255, int(34.0 + 30.0 * t))
            base_img = Image.frombytes("RGB", (w, 1), bytes(bg_bytes)).resize(
                (w, h), Image.Resampling.NEAREST
            )
        pw = int(w * frac)
        ph = self.grade(self.cover(self.open(name), pw, h, focus, zoom), darken, tint, sat=1.18)
        if blur:
            ph = fast_gaussian_blur(ph, scale_filter_radius(blur, w))
        seam_blur = scale_filter_radius(24.0, w, min_radius=1.0)
        if np is not None:
            t_m = np.arange(pw, dtype=np.float32) / float(max(pw, 1))
            a = np.clip(t_m / 0.36 if side == "right" else (1.0 - t_m) / 0.36, 0.0, 1.0)
            mask_row = np.clip(255.0 * (a * a), 0, 255).astype(np.uint8)
            mask = Image.fromarray(mask_row[None, :], mode="L").filter(
                ImageFilter.GaussianBlur(seam_blur)
            ).resize((pw, h), Image.Resampling.NEAREST)
        else:
            m_bytes = bytearray(pw)
            inv_pw = 1.0 / float(max(pw, 1))
            for i in range(pw):
                t = i * inv_pw
                a = t / 0.36 if side == "right" else (1.0 - t) / 0.36
                a = 0.0 if a < 0.0 else (1.0 if a > 1.0 else a)
                m_bytes[i] = min(255, max(0, int(255.0 * a * a)))
            mask = Image.frombytes("L", (pw, 1), bytes(m_bytes)).filter(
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
        if _is_valid_cached_file(out):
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
        if _is_valid_cached_file(self.cache_dir / key):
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
        if _is_valid_cached_file(self.cache_dir / key):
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
        mob = _manim().ImageMobject(str(render_glow_plate(color=color, alpha=alpha)))
        mob.scale_to_fit_width(width)
        mob._is_ambient_glow = True
        if z_index is not None:
            mob.set_z_index(z_index)
        return mob

    def photo_card_framed(
        self,
        name: str,
        width: float,
        height: float,
        focal: tuple[float, float] = (0.5, 0.5),
        darken: float = 0.92,
        tint: float = 0.12,
        border: str = C.CREAM,
        sat: float = 1.18,
    ):
        src_path = self.resolve_source_path(name)
        eff_px_scale = _resolve_target_px_scale(
            self.target_size,
            profile=self.profile,
            respect_manim_config=self.respect_manim_config,
        )
        key = cache_key(
            f"card_{Path(name).stem}",
            (PLATE_CACHE_VER, self.crop_mode, name, width, height, eff_px_scale, focal, darken, tint, border, sat),
            source_path=src_path,
        )
        out = self.cache_dir / f"{key}.jpg"
        return make_photo_card(
            None if _is_valid_cached_file(out) else self.open(name),
            out,
            width,
            height,
            focus=focal,
            darken=darken,
            tint=tint,
            sat=sat,
            con=1.08,
            border=border,
            border_width=3,
            rounded=False,
            shadow_color=C.SHADOW,
            shadow_opacity=0.55,
            shadow_offset=(0.09, -0.09),
            px_scale=eff_px_scale,
            sharpen=False,
            center_mode=True,
        )

    def photo_obj(
        self,
        rel: str,
        width: float = 4.0,
        ratio: float = 1.25,
        radius: int = 44,
        rim: str | tuple[int, int, int] = (240, 180, 41),
        tilt: float = 0,
        focus: tuple[float, float] = (0.5, 0.5),
        zoom: float = 1.0,
        darken: float = 0.96,
        sat: float = 1.14,
        bottom_shade: float = 0.55,
    ):
        rim_rgb = _rgb_tuple(rim)
        src_path = self.resolve_source_path(rel)
        eff_px_scale = _resolve_target_px_scale(
            self.target_size,
            profile=self.profile,
            respect_manim_config=self.respect_manim_config,
        )
        w = max(900, round(float(width) * eff_px_scale))
        h = max(200, round(w * ratio))
        res_scale = w / 900.0
        scaled_radius = max(8, round(radius * res_scale))
        pad = round(240 * res_scale)
        glow_in = round(70 * res_scale)
        glow_out = round(170 * res_scale)
        glow_rad = scaled_radius + round(30 * res_scale)
        glow_blur = max(1, round(46 * res_scale))
        sh_blur = max(1, round(30 * res_scale))
        sh_pad = _shadow_blur_pad(sh_blur)
        ox = round(120 * res_scale)
        oy = round(104 * res_scale)
        sh_oy = oy + round(28 * res_scale)
        rim_w = max(2, round(7 * res_scale))
        key = cache_key(
            "po_" + rel.replace("/", "_"),
            (PLATE_CACHE_VER, self.crop_mode, rel, w, h, ratio, scaled_radius, rim_rgb, tilt, focus, zoom, darken, sat, bottom_shade),
            source_path=src_path,
        ) + ".png"
        out = self.cache_dir / key
        if _is_valid_cached_file(out):
            if tilt:
                with safe_open_image(out) as _im:
                    canvas_w = _im.size[0]
            else:
                canvas_w = w + pad
            mob = self.obj_mob(None, key, _compensated_canvas_width(width, w, canvas_w))
            mob.visible_width = float(width)
            mob.visible_height = float(width) * (float(h) / float(w))
            return mob
        img = grade_image(
            self.cover(self.open(rel), w, h, focus, zoom),
            darken=darken,
            tint=0.0,
            sat=sat,
            con=1.08,
        )
        if bottom_shade:
            img = self.scrim(img, "bottom", bottom_shade, 0.42)
        canvas = Image.new("RGBA", (w + pad, h + pad), (0, 0, 0, 0))
        glow_im = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(glow_im).rounded_rectangle([glow_in, glow_in, w + glow_out, h + glow_out], glow_rad, fill=rim_rgb + (70,))
        canvas.alpha_composite(fast_gaussian_blur(glow_im, glow_blur), (0, 0))
        shadow = shadow_layer(w, h, scaled_radius, sh_blur, alpha=215)
        canvas.alpha_composite(shadow, (ox - sh_pad, sh_oy - sh_pad))
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, w, h], scaled_radius, fill=255)
        photo = img.convert("RGBA")
        photo.putalpha(mask)
        canvas.alpha_composite(photo, (ox, oy))
        d = ImageDraw.Draw(canvas, "RGBA")
        d.rounded_rectangle([ox, oy, ox + w - 1, oy + h - 1], scaled_radius, outline=rim_rgb + (240,), width=rim_w)
        sheen = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(sheen).polygon([(0, 0), (w * 0.55, 0), (w * 0.18, h), (0, h)], fill=(255, 255, 255, 26))
        sheen.putalpha(Image.composite(sheen.split()[3], Image.new("L", (w, h), 0), mask))
        canvas.alpha_composite(sheen, (ox, oy))
        if tilt:
            canvas = canvas.rotate(tilt, resample=Image.Resampling.BICUBIC, expand=True)
        mob = self.obj_mob(canvas, key, _compensated_canvas_width(width, w, canvas.width))
        mob.visible_width = float(width)
        mob.visible_height = float(width) * (float(h) / float(w))
        return mob


__all__ = [
    "INDIGO_RGB", "DARK_VIGNETTE_RGB", "SCRIM_RGB",
    "DEFAULT_W", "DEFAULT_H", "UHD_4K_W", "UHD_4K_H", "MASTER_8K_W", "MASTER_8K_H", "PREVIEW_HD_W", "PREVIEW_HD_H",
    "FILTER_REF_W", "CANONICAL_ASSET_PREFIXES",
    "register_asset_resolver", "composite_radial_glow", "make_radial_glow_image", "render_glow_plate",
    "get_frame_dimensions", "plate_resolution_for_frame", "resolve_plate_resolution", "scale_filter_radius",
    "resolve_contained_asset_path", "resolve_canonical_asset_path",
    "atomic_save_image", "fast_gaussian_blur", "open_asset_rgb", "cache_key", "cover_crop", "grade_image",
    "vignette_image", "scrim_image", "finish_plate_image",
    "build_plate_mob", "make_photo_card", "ChapterPlateEngine",
    "rounded_mask", "shadow_layer",
]
