"""Parameterized PIL plate grading, scrims, vignettes, and framed photo cards.

Unifies the duplicated PIL helpers previously copy-pasted across shots02,
shots05, and shots11 into a single parameterized module with deterministic
disk caching, headless importability (no top-level Manim import), strict
path containment, and dynamic aspect-aware scaling for 16:9 landscape frames.
"""
from __future__ import annotations

import hashlib
import importlib
import math
import os
import re
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

from components.tokens import (
    C,
    HEADLINE_MAX_WIDTH,
    MIN_FONT_SIZE,
    _manim,
    ensure_contrast,
    hex_to_rgb,
)

try:
    import numpy as np
except ImportError:  # pragma: no cover - optional in bare stdlib CLI environments
    np = None

try:
    from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
except ImportError:  # pragma: no cover - optional in bare stdlib CLI environments
    Image = ImageDraw = ImageEnhance = ImageFilter = None

INDIGO_RGB = (18, 0, 43)
DARK_VIGNETTE_RGB = (6, 0, 18)
SCRIM_RGB = (8, 0, 24)
SHADOW_HEX = C.BG_DEEP
DEFAULT_W, DEFAULT_H = 3840, 2160
MASTER_8K_W, MASTER_8K_H = 7680, 4320
PREVIEW_HD_W, PREVIEW_HD_H = 1280, 720
PLATE_CACHE_VER = "mustafa-dec26-4k"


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


def make_clean_indigo_backdrop(
    w: int | None = None,
    h: int | None = None,
    vignette_strength: float = 0.32,
):
    """Clean, minimal, uncluttered dark indigo backdrop (zero yellow/geometric procedural noise).

    When ``w`` or ``h`` is omitted, resolves the active target plate resolution
    (8K, 4K, or 720p HD preview) instead of hardcoding 4K.
    """
    if w is None or h is None:
        rw, rh = resolve_plate_resolution()
        w = rw if w is None else int(w)
        h = rh if h is None else int(h)
    base = Image.new("RGB", (int(w), int(h)), INDIGO_RGB)
    return vignette_image(base, strength=vignette_strength) if vignette_strength > 0 else base


def register_asset_resolver(fn):
    """Register an optional asset-resolver callback `(rel, fetch_remote=True)`."""
    global _ASSET_RESOLVER
    _ASSET_RESOLVER = fn


def _ensure_asset_via_resolver(rel: str, fetch_remote: bool = True):
    """Resolve a missing local photo via registered resolver or lazy `media_selector` import."""
    try:
        if _ASSET_RESOLVER is not None:
            return _ASSET_RESOLVER(rel, fetch_remote=fetch_remote)
        mod = importlib.import_module("pipeline.media_selector")
        return mod.ensure_asset(rel, fetch_remote=fetch_remote)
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


def plate_resolution_for_frame(frame_width=None, frame_height=None):
    """Return active master plate pixel dimensions (honoring loaded 8K Manim config, else 4K 16:9)."""
    get_frame_dimensions(frame_width, frame_height)
    cfg_size = _manim_config_pixel_size()
    if cfg_size is not None and max(cfg_size) >= MASTER_8K_W:
        return cfg_size
    return DEFAULT_W, DEFAULT_H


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
    "2160p": (DEFAULT_W, DEFAULT_H),
    "4k": (DEFAULT_W, DEFAULT_H),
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


def plate_resolution_for_profile(
    profile: str | None = None,
    *,
    preview: bool = False,
    frame_width=None,
    frame_height=None,
) -> tuple[int, int]:
    """Return target ``(w, h)`` photographic plate resolution for a render profile.

    - ``preview=True`` or preview/HD profiles -> ``(1280, 720)`` for fast, low-RAM previews.
    - ``"youtube-8k60"`` / ``"8k"`` / ``"8k60"`` / ``"4320p"`` / ``"master"`` -> ``(7680, 4320)``.
    - ``"facebook-1080p60"`` / ``"1080p"`` -> ``(1920, 1080)``.
    - ``"4k"`` / ``"2160p"`` -> ``(3840, 2160)``.
    - ``None`` / ``""`` -> delegates to ``resolve_plate_resolution(None)`` (honoring
      ``MANIM_PLATE_RESOLUTION``, ``PLATE_RESOLUTION``, and active Manim ``config.pixel_width``).
    """
    if preview:
        return PREVIEW_HD_W, PREVIEW_HD_H
    token = str(profile or "").strip().lower()
    if not token:
        return resolve_plate_resolution(
            None, frame_width=frame_width, frame_height=frame_height
        )
    if token in _RESOLUTION_PRESETS:
        pw, ph = _RESOLUTION_PRESETS[token]
        fw, fh = get_frame_dimensions(frame_width, frame_height)
        return (ph, pw) if fw < fh else (pw, ph)
    return resolve_plate_resolution(
        token, frame_width=frame_width, frame_height=frame_height
    )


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

    if respect_manim_config:
        cfg_size = _manim_config_pixel_size()
        if cfg_size is not None:
            return cfg_size

    return plate_resolution_for_frame(frame_width, frame_height)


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
    if not parts or any(p == ".." for p in parts):
        raise ValueError(f"Path traversal ('..') is forbidden: {name!r}")
    base_root = Path(base_dir).resolve()
    dest = (base_root / "/".join(parts)).resolve()
    if not dest.is_relative_to(base_root):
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


def get_asset_content_hash(path: Path | str) -> str:
    """Return SHA-256 hex digest for `path` using the bounded 5-tuple stat-keyed LRU cache."""
    p = Path(path)
    st = p.stat()
    return _hash_file_cached(str(p.resolve()), st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_ino)


def clear_fingerprint_cache() -> None:
    """Clear the in-process source file SHA-256 fingerprint cache."""
    _hash_file_cached.cache_clear()


def fingerprint_cache_info():
    """Return `CacheInfo(hits, misses, maxsize, currsize)` for the source file hash cache."""
    return _hash_file_cached.cache_info()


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


def open_asset_rgb(assets_dir, subdir_prefix, name, *, allow_remote: bool = True):
    """Open a real photographic asset under assets_dir as RGB, strictly contained via is_relative_to().

    Always loads existing local photographic files directly without procedural replacement.
    When a local photo is missing, attempts real photo resolution via `media_selector`;
    if unavailable or if only procedural geometric art is produced, falls back to a
    clean, minimal dark indigo backdrop (`make_clean_indigo_backdrop()`).
    """
    base = Path(assets_dir).resolve()
    raw = str(name).strip().replace("\\", "/")
    if subdir_prefix and base.name == subdir_prefix and (
        any(raw.startswith(pref) for pref in CANONICAL_ASSET_PREFIXES)
        or (not (base / raw).exists() and (base.parent / raw).exists())
    ):
        real_root = base.parent
        path, rel = resolve_canonical_asset_path(real_root, subdir_prefix, raw)
        if path.exists():
            return Image.open(path).convert("RGB")
        meta = _ensure_asset_via_resolver(rel, fetch_remote=allow_remote)
        path, _ = resolve_canonical_asset_path(real_root, subdir_prefix, raw)
        if _is_procedural_meta(meta):
            if path.exists():
                try:
                    path.unlink()
                except OSError:
                    pass
            return make_clean_indigo_backdrop()
        if path.exists():
            return Image.open(path).convert("RGB")
        return make_clean_indigo_backdrop()

    path = resolve_contained_asset_path(base, name)
    if path.exists():
        return Image.open(path).convert("RGB")
    rel = f"{subdir_prefix}/{name}" if subdir_prefix else str(name)
    meta = _ensure_asset_via_resolver(rel, fetch_remote=allow_remote)
    path = resolve_contained_asset_path(base, name)
    if _is_procedural_meta(meta):
        if path.exists():
            try:
                path.unlink()
            except OSError:
                pass
        return make_clean_indigo_backdrop()
    if path.exists():
        return Image.open(path).convert("RGB")
    return make_clean_indigo_backdrop()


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
REAL_PHOTO_DEFAULT_SCRIM_STRENGTH = 0.48


def _remote_photo_fetch_enabled(fetch_remote: bool | None = None) -> bool:
    """Return whether PlateBuilder should attempt remote real-photo resolution when a local asset is missing.

    Production renders allow remote real 4K photo fetches by default; deterministic
    offline fallback is used only when explicitly disabled via `fetch_remote=False`,
    `MANIM_FETCH_REMOTE_PHOTOS=0/false`, `MANIM_OFFLINE=1/true`, or during pytest
    runs unless `MANIM_FETCH_REMOTE_PHOTOS=1` or `fetch_remote=True` is explicitly set.
    """
    if fetch_remote is not None:
        return bool(fetch_remote)
    env_flag = os.environ.get("MANIM_FETCH_REMOTE_PHOTOS", "").strip().lower()
    if env_flag in {"1", "true", "yes", "on"}:
        return True
    if env_flag in {"0", "false", "no", "off"}:
        return False
    offline_flag = os.environ.get("MANIM_OFFLINE", "").strip().lower()
    if offline_flag in {"1", "true", "yes", "on"}:
        return False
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
    """Preserve real concrete 4K photo detail with a subtle neutral dark scrim for WCAG 2.2 AA contrast.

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


def grade_image(img, darken=0.60, tint=0.22, sat=1.12, con=1.08,
                tint_rgb=INDIGO_RGB, sharpen=False):
    """Apply subtle dark-indigo grading via a single-pass 3x4 color matrix transform."""
    if img.mode != "RGB":
        img = img.convert("RGB")
    darken = float(darken)
    tint = float(tint)
    sat = float(sat)
    con = float(con)
    if con != 1.0:
        hist = img.histogram()
        total = float(max(1, img.width * img.height))
        mr = sum(i * hist[i] for i in range(256)) / total
        mg = sum(i * hist[256 + i] for i in range(256)) / total
        mb = sum(i * hist[512 + i] for i in range(256)) / total
        mean = float(int(0.299 * mr + 0.587 * mg + 0.114 * mb + 0.5))
    else:
        mean = 0.0
    scale = darken * (1.0 - tint)
    a = scale * con * sat
    b = scale * con * (1.0 - sat)
    off = scale * (1.0 - con) * mean
    wr, wg, wb = 0.299, 0.587, 0.114
    tr, tg, tb = float(tint_rgb[0]), float(tint_rgb[1]), float(tint_rgb[2])
    matrix = (
        a + b * wr, b * wg, b * wb, off + tint * tr,
        b * wr, a + b * wg, b * wb, off + tint * tg,
        b * wr, b * wg, a + b * wb, off + tint * tb,
    )
    img = img.convert("RGB", matrix)
    if sharpen:
        img = img.filter(ImageFilter.UnsharpMask(2.2, 68, 2))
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
    active_scrims = [(side, float(s), float(f)) for side, s, f in (scrims or ()) if float(s) > 0 and float(f) > 0]
    vig_s = float(vignette_strength)
    if vig_s <= 0 and not active_scrims:
        return img.copy()

    # Fallback to sequential path if numpy is unavailable
    if np is None:
        out = vignette_image(img, strength=vig_s) if vig_s > 0 else img.copy()
        for side, s, f in active_scrims:
            out = scrim_image(out, side, s, f)
        return out

    # Fuse vignette + all directional scrims at 1/8 scale (4K/8K) or 1/4 scale (HD)
    max_dim = max(w, h)
    scale = 8 if max_dim >= 1600 else (4 if max_dim >= 640 else 1)
    mw, mh = max(16, w // scale), max(16, h // scale)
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
    return Image.composite(Image.new(img.mode, (w, h), fill), img, fused_mask)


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


def make_photo_card(src_img, cache_path, width, height, focus=(0.5, 0.5),
                    darken=0.92, tint=0.12, sat=1.18, con=1.04,
                    border=C.CREAM, border_width=3, rounded=False,
                    corner_radius=0.09, shadow_color=C.BG_VOID,
                    shadow_opacity=0.55, shadow_offset=(0.09, -0.09),
                    px_scale=220, sharpen=False, center_mode=False):
    """Parameterized framed photo card with depth shadow (unifies shots05 & shots11)."""
    cache_path = Path(cache_path)
    if not _is_valid_cached_file(cache_path):
        resolved_img = src_img() if callable(src_img) else src_img
        if isinstance(resolved_img, (str, Path)):
            resolved_img = Image.open(resolved_img).convert("RGB")
        px_w = max(400, round(width * px_scale))
        px_h = max(200, round(height * px_scale))
        graded = grade_image(
            cover_crop(resolved_img, px_w, px_h, focus=focus, center_mode=center_mode),
            darken=darken, tint=tint, sat=sat, con=con, sharpen=sharpen,
        )
        atomic_save_image(graded, cache_path, quality=93)
    m = _manim()
    mob = m.ImageMobject(str(cache_path))
    mob.scale_to_fit_width(width).scale_to_fit_height(height)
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


def rounded_mask(w, h, radius, blur=0):
    """L-mode rounded rectangle alpha mask with optional Gaussian feather."""
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w, h], radius, fill=255)
    return mask.filter(ImageFilter.GaussianBlur(blur)) if blur else mask


def shadow_layer(w, h, radius, blur, alpha=255):
    """Unified soft drop shadow (scales blurred alpha by alpha/255 before
    putalpha so it never leaves a solid black rectangle under images/docs)."""
    shadow = Image.new("RGBA", (w, h), (0, 0, 0, alpha))
    mask = rounded_mask(w, h, radius, blur)
    shadow.putalpha(mask.point(lambda v: v * alpha // 255))
    return shadow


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


def assemble_rgba(body, canvas_size, pos, shadow_dy, radius, blur,
                  alpha=255, tilt=0, rim=None):
    """Composite an RGBA foreground body over its unified drop shadow with
    optional rim stroke (drawn last so alpha isn't pre-blended) and tilt."""
    canvas = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
    canvas.alpha_composite(
        shadow_layer(body.width, body.height, radius, blur, alpha),
        (pos[0], pos[1] + shadow_dy),
    )
    canvas.alpha_composite(body, pos)
    if rim is not None:
        ImageDraw.Draw(canvas).rounded_rectangle(
            [pos[0], pos[1], pos[0] + body.width, pos[1] + body.height],
            radius, outline=rim, width=6,
        )
    if tilt:
        canvas = canvas.rotate(tilt, resample=Image.Resampling.BICUBIC, expand=True)
    return canvas


class ChapterPlateEngine:
    """Headless-safe, cache-before-build 4K (3840x2160) chapter plate engine.

    - Zero import-time or `__init__`-time `mkdir()` calls (directories are created
      lazily only on cache-miss writes via `atomic_save_image`).
    - Incorporates deterministic SHA-256 content hashes of source files into cache
      keys so fresh git checkouts never invalidate caches while replaced assets
      never serve stale renders.
    - Checks disk cache BEFORE decoding (`Image.open`), cropping, blurring, or
      compositing 4K plates so warm renders hit disk immediately with zero wasted work.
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
                return Image.open(src_path).convert("RGB")
            w, h = self.plate_size()
            return make_clean_indigo_backdrop(w, h)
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
        return f"{cache_key(prefix, (w, h, eff_crop, params), source_path=source_path)}.jpg"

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
        """Grade a real concrete 4K photograph with a subtle neutral dark scrim (WCAG 2.2 AA)."""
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
            (norm_name, darken, tint, focus, sat, scrims, zoom, blur, sharpen),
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
            img = fast_gaussian_blur(img, blur)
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
            (norm_name, side, frac, darken, tint, focus, zoom, blur),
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
            ph = fast_gaussian_blur(ph, blur)
        if np is not None:
            t_m = np.arange(pw, dtype=np.float32) / float(max(pw, 1))
            a = np.clip(t_m / 0.36 if side == "right" else (1.0 - t_m) / 0.36, 0.0, 1.0)
            mask_row = np.clip(255.0 * (a * a), 0, 255).astype(np.uint8)
            mask = Image.fromarray(mask_row[None, :], mode="L").filter(
                ImageFilter.GaussianBlur(24)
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
                ImageFilter.GaussianBlur(24)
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
            (right_rel, left_rel, darken, tint, seam, rfocus, lfocus, rzoom, lzoom, rsat, lsat, rblur, lblur, scrims),
            source_path=(r_src, l_src),
            size=(w, h),
        )
        out = self.cache_dir / key
        if _is_valid_cached_file(out):
            return out

        def _side(rel, focus, zoom, sat, blur):
            im = self.cover(self.open(rel), w, h, focus, zoom)
            if blur:
                im = fast_gaussian_blur(im, blur)
            return self.grade(im, darken, tint, sat)

        r_img = _side(right_rel, rfocus, rzoom, rsat, rblur)
        l_img = _side(left_rel, lfocus, lzoom, lsat, lblur)
        mask_1d = Image.new("L", (w, 1), 0)
        ImageDraw.Draw(mask_1d).rectangle([int(w * seam), 0, w, 0], fill=255)
        mask = mask_1d.filter(ImageFilter.GaussianBlur(46)).resize((w, h), Image.Resampling.NEAREST)
        img = Image.composite(r_img, l_img, mask)
        seam_1d = Image.new("RGBA", (w, 1), (0, 0, 0, 0))
        sx = int(w * seam)
        ImageDraw.Draw(seam_1d).rectangle(
            [sx - 26, 0, sx + 26, 0], fill=(4, 0, 16, 120)
        )
        seam_blurred = seam_1d.filter(ImageFilter.GaussianBlur(30))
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
            img = fast_gaussian_blur(img, blur)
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
        eff_sharpen = (max(w, h) >= DEFAULT_W) if sharpen is None else bool(sharpen)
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
            img = fast_gaussian_blur(img, blur)
        if flip:
            img = img.transpose(Image.FLIP_LEFT_RIGHT)
        img = ImageEnhance.Color(img).enhance(sat)
        img = ImageEnhance.Contrast(img).enhance(1.10)
        img = ImageEnhance.Brightness(img).enhance(darken)
        if warm:
            img = Image.blend(img, Image.new("RGB", img.size, (255, 166, 66)), warm)
        img = Image.blend(img, Image.new("RGB", img.size, INDIGO_RGB), tint)
        if eff_sharpen:
            img = img.filter(ImageFilter.UnsharpMask(2.2, 68, 2))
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
        img = self.vignette(img, strength=0.34, blur_div=9)
        for side, a, f in scrims:
            img = self.scrim(img, side, a, f)
        return self.mob(img, key)

    def glow_mob(
        self,
        color: tuple[int, int, int] = (240, 180, 41),
        width: float = 5.0,
        alpha: int = 120,
        z_index: int | None = None,
    ):
        from components.realmedia import render_glow_plate

        mob = _manim().ImageMobject(str(render_glow_plate(color=color, alpha=alpha)))
        mob.scale_to_fit_width(width)
        mob._is_ambient_glow = True
        if z_index is not None:
            mob.set_z_index(z_index)
        return mob

    def glow_ellipse(
        self,
        width: float,
        height: float,
        color: tuple[int, int, int] = (240, 180, 41),
        alpha: int = 110,
    ):
        mob = self.glow_mob(color, width, alpha)
        mob.stretch_to_fit_height(height)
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
        key = cache_key(
            f"card_{Path(name).stem}",
            (self.crop_mode, name, width, height, focal, darken, tint, border, sat),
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
            px_scale=220,
            sharpen=False,
            center_mode=True,
        )

    def fg(
        self,
        name: str,
        width: float,
        height: float,
        focus: tuple[float, float] = (0.5, 0.45),
        feather: float = 0.10,
        darken: float = 1.0,
        tint: float = 0.05,
        flip: bool = False,
        tilt: float = 0,
        sat: float = 1.12,
        shadow: bool = True,
        blur: float = 0,
    ):
        px_w, px_h = 1500, max(220, round(1500 * height / width))
        pad = 130
        src_path = self.resolve_source_path(name)
        key = cache_key(
            "fg",
            (PLATE_CACHE_VER, self.crop_mode, name, width, height, focus, feather, darken, tint, flip, tilt, sat, shadow, blur),
            source_path=src_path,
        ) + ".png"
        out = self.cache_dir / key
        if not _is_valid_cached_file(out):
            img = self.cover(self.open(name), px_w, px_h, focus)
            if flip:
                img = img.transpose(Image.FLIP_LEFT_RIGHT)
            img = self.grade(img, darken, tint, sat=sat, con=1.07, sharpen=True)
            if blur:
                img = img.filter(ImageFilter.GaussianBlur(blur))
            canvas = Image.new("RGBA", (px_w + pad * 2, px_h + pad * 2), (0, 0, 0, 0))
            mask = Image.new("L", (px_w, px_h), 0)
            inset = int(min(px_w, px_h) * feather)
            ImageDraw.Draw(mask).rounded_rectangle([inset, inset, px_w - inset, px_h - inset], inset + 30, fill=255)
            mask = mask.filter(ImageFilter.GaussianBlur(max(8, inset // 2)))
            if shadow:
                sh = Image.new("RGBA", (px_w, px_h), (2, 0, 14, 215))
                sh.putalpha(mask.filter(ImageFilter.GaussianBlur(34)))
                canvas.alpha_composite(sh, (pad + 26, pad + 42))
            photo = img.convert("RGBA")
            photo.putalpha(mask)
            canvas.alpha_composite(photo, (pad, pad))
            if tilt:
                canvas = canvas.rotate(tilt, resample=Image.Resampling.BICUBIC, expand=True)
            atomic_save_image(canvas, out)
        mob = _manim().ImageMobject(str(out))
        mob.scale_to_fit_width(width * (px_w + pad * 2) / px_w)
        return mob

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
        key = cache_key(
            "po_" + rel.replace("/", "_"),
            (self.crop_mode, rel, ratio, radius, rim_rgb, tilt, focus, zoom, darken, sat, bottom_shade),
            source_path=src_path,
        ) + ".png"
        out = self.cache_dir / key
        if _is_valid_cached_file(out):
            return self.obj_mob(None, key, width)
        w, h = 900, int(900 * ratio)
        img = self.cover(self.open(rel), w, h, focus, zoom)
        img = ImageEnhance.Color(img).enhance(sat)
        img = ImageEnhance.Contrast(img).enhance(1.08)
        img = ImageEnhance.Brightness(img).enhance(darken)
        if bottom_shade:
            img = self.scrim(img, "bottom", bottom_shade, 0.42)
        canvas = Image.new("RGBA", (w + 240, h + 240), (0, 0, 0, 0))
        glow_im = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(glow_im).rounded_rectangle([70, 70, w + 170, h + 170], radius + 30, fill=rim_rgb + (70,))
        canvas.alpha_composite(glow_im.filter(ImageFilter.GaussianBlur(46)), (0, 0))
        shadow = Image.new("RGBA", (w, h), (0, 0, 0, 215))
        sm = Image.new("L", (w, h), 0)
        ImageDraw.Draw(sm).rounded_rectangle([0, 0, w, h], radius, fill=255)
        shadow.putalpha(sm.filter(ImageFilter.GaussianBlur(34)))
        canvas.alpha_composite(shadow, (120, 148))
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, w, h], radius, fill=255)
        photo = img.convert("RGBA")
        photo.putalpha(mask)
        canvas.alpha_composite(photo, (120, 110))
        d = ImageDraw.Draw(canvas, "RGBA")
        d.rounded_rectangle([120, 110, 120 + w, 110 + h], radius, outline=rim_rgb + (240,), width=7)
        sheen = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(sheen).polygon([(0, 0), (w * 0.55, 0), (w * 0.18, h), (0, h)], fill=(255, 255, 255, 26))
        sheen.putalpha(Image.composite(sheen.split()[3], Image.new("L", (w, h), 0), mask))
        canvas.alpha_composite(sheen, (120, 110))
        if tilt:
            canvas = canvas.rotate(tilt, resample=Image.Resampling.BICUBIC, expand=True)
        return self.obj_mob(canvas, key, width)

    def phone_obj(
        self,
        width: float = 3.4,
        top: tuple[int, int, int] = (20, 90, 92),
        bottom: tuple[int, int, int] = (16, 10, 62),
        rim: tuple[int, int, int] = (45, 212, 191),
        dots: bool = True,
        tilt: float = 0,
        screen_title: str | None = "الخدمات الرقمية",
        screen_subtitle: str | None = "بوابة العراق",
        photo_path: str | Path | None = None,
    ):
        """Realistic 3D hardware smartphone with brushed metallic bezel and Noto Kufi Arabic screen."""
        if photo_path is not None:
            from components.realmedia import render_phone_plate

            out = render_phone_plate(
                tilt=tilt, top=top, bottom=bottom, rim=rim,
                dots=dots, show_cta=False, photo_path=photo_path,
            )
            mob = _manim().ImageMobject(str(out))
            mob.scale_to_fit_width(width)
            return mob

        cache_name = cache_key(
            "phone_3d_v3",
            (top, bottom, rim, dots, tilt, screen_title, screen_subtitle),
        ) + ".png"
        if _is_valid_cached_file(self.cache_dir / cache_name):
            return self.obj_mob(None, cache_name, width)

        w, h = 640, 1300
        pad_x, pad_y = 140, 130
        canvas = Image.new("RGBA", (w + pad_x * 2, h + pad_y * 2), (0, 0, 0, 0))

        shadow = Image.new("RGBA", (w, h), (0, 0, 0, 225))
        sm = Image.new("L", (w, h), 0)
        ImageDraw.Draw(sm).rounded_rectangle([0, 0, w, h], 96, fill=255)
        shadow.putalpha(sm.filter(ImageFilter.GaussianBlur(44)))
        canvas.alpha_composite(shadow, (pad_x + 14, pad_y + 38))

        glow_im = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(glow_im).rounded_rectangle(
            [pad_x - 32, pad_y - 32, pad_x + w + 32, pad_y + h + 32],
            124,
            fill=rim + (82,),
        )
        canvas.alpha_composite(glow_im.filter(ImageFilter.GaussianBlur(50)), (0, 0))

        cd = ImageDraw.Draw(canvas, "RGBA")
        cd.rounded_rectangle(
            [pad_x + 10, pad_y + 12, pad_x + w + 12, pad_y + h + 14],
            96,
            fill=(42, 46, 66, 255),
            outline=(110, 122, 152, 200),
            width=4,
        )
        cd.rounded_rectangle([pad_x - 10, pad_y + 240, pad_x + 4, pad_y + 345], 6, fill=(148, 158, 184, 245))
        cd.rounded_rectangle([pad_x - 10, pad_y + 375, pad_x + 4, pad_y + 480], 6, fill=(148, 158, 184, 245))
        cd.rounded_rectangle([pad_x + w + 4, pad_y + 310, pad_x + w + 18, pad_y + 455], 6, fill=(168, 178, 204, 245))

        body = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        bezel_grad = Image.new("RGBA", (w, h), (22, 24, 38, 255))
        bgd = ImageDraw.Draw(bezel_grad, "RGBA")
        for y in range(h):
            t = y / max(1, h - 1)
            spec = int(42 * math.sin(t * math.pi * 2.5) ** 2)
            r_c = min(255, 58 + spec + int(rim[0] * 0.14))
            g_c = min(255, 62 + spec + int(rim[1] * 0.14))
            b_c = min(255, 82 + spec + int(rim[2] * 0.16))
            bgd.line([0, y, w, y], fill=(r_c, g_c, b_c, 255))
        bmask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(bmask).rounded_rectangle([0, 0, w - 1, h - 1], 96, fill=255)
        bezel_grad.putalpha(bmask)
        body.alpha_composite(bezel_grad, (0, 0))

        bd = ImageDraw.Draw(body, "RGBA")
        bd.rounded_rectangle([12, 12, w - 13, h - 13], 86, fill=(10, 10, 22, 255),
                             outline=(196, 208, 232, 145), width=3)

        sx0, sy0 = 26, 26
        sw, sh = w - 52, h - 52
        screen = Image.new("RGB", (sw, sh))
        sd = ImageDraw.Draw(screen)
        for y in range(sh):
            t = y / max(1, sh - 1)
            sd.line([0, y, sw, y], fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
        pool = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        ImageDraw.Draw(pool).ellipse([-150, -240, sw + 150, 580], fill=(190, 255, 240, 48))
        screen = Image.alpha_composite(
            screen.convert("RGBA"), pool.filter(ImageFilter.GaussianBlur(72))
        ).convert("RGBA")

        ui_layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        scr_draw = ImageDraw.Draw(ui_layer, "RGBA")
        for bi, bh in enumerate((10, 15, 20, 25)):
            bx = sw - 92 + bi * 9
            scr_draw.rounded_rectangle([bx, 58 - bh, bx + 5, 58], 2, fill=(235, 242, 255, 215))
        scr_draw.rounded_rectangle([42, 38, 86, 56], 5, outline=(235, 242, 255, 200), width=2)
        scr_draw.rounded_rectangle([46, 42, 76, 52], 3, fill=(74, 222, 128, 230))

        from PIL import features as _pil_features
        _use_raqm = bool(_pil_features.check("raqm"))

        def _shape_ar(txt: str) -> str:
            if _use_raqm:
                return txt
            try:
                import arabic_reshaper
                from bidi.algorithm import get_display
                return get_display(arabic_reshaper.reshape(txt))
            except Exception:
                return txt

        _rtl_kw = {"direction": "rtl"} if _use_raqm else {}

        if dots and (screen_title or screen_subtitle):
            scr_draw.rounded_rectangle(
                [46, 148, sw - 46, 366], 34,
                fill=(14, 6, 38, 175),
                outline=rim + (195,),
                width=3,
            )
            try:
                from components.arabic import load_kufi_pil_font

                title_font = load_kufi_pil_font(46, weight="Bold")
                sub_font = load_kufi_pil_font(32, weight="Bold")
                if screen_title:
                    t_shaped = _shape_ar(screen_title)
                    tb = scr_draw.textbbox((0, 0), t_shaped, font=title_font, **_rtl_kw)
                    tw = tb[2] - tb[0]
                    scr_draw.text(((sw - tw) // 2, 180), t_shaped, font=title_font, fill=(255, 247, 230, 250), **_rtl_kw)
                if screen_subtitle:
                    s_shaped = _shape_ar(screen_subtitle)
                    sb = scr_draw.textbbox((0, 0), s_shaped, font=sub_font, **_rtl_kw)
                    sw_txt = sb[2] - sb[0]
                    scr_draw.text(((sw - sw_txt) // 2, 272), s_shaped, font=sub_font, fill=(124, 247, 227, 250), **_rtl_kw)
            except Exception:
                pass

            tile_accents = [
                (86, 180, 233), (240, 180, 41), (45, 212, 191),
                (167, 139, 250), (74, 222, 128), (251, 113, 133),
                (230, 159, 0), (125, 211, 252), (45, 212, 191),
            ]
            for row in range(3):
                for col in range(3):
                    tx = 54 + col * 168
                    ty = 420 + row * 184
                    acc = tile_accents[row * 3 + col]
                    scr_draw.rounded_rectangle(
                        [tx, ty, tx + 132, ty + 132], 32,
                        fill=(255, 255, 255, 32),
                        outline=(255, 255, 255, 84),
                        width=3,
                    )
                    scr_draw.rounded_rectangle([tx + 34, ty + 34, tx + 98, ty + 98], 20, fill=acc + (215,))
                    scr_draw.rounded_rectangle([tx + 24, ty + 146, tx + 108, ty + 156], 5, fill=(230, 230, 245, 145))
            scr_draw.rounded_rectangle(
                [46, sh - 178, sw - 46, sh - 66], 36,
                fill=(255, 255, 255, 28),
                outline=(255, 255, 255, 70),
                width=2,
            )
            for di, acc in enumerate(((86, 180, 233), (45, 212, 191), (240, 180, 41), (167, 139, 250))):
                dx = 76 + di * 120
                scr_draw.rounded_rectangle([dx, sh - 154, dx + 72, sh - 88], 20, fill=acc + (210,))

        screen = Image.alpha_composite(screen, ui_layer)

        sheen = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        shd = ImageDraw.Draw(sheen, "RGBA")
        shd.polygon([(0, 0), (int(sw * 0.62), 0), (int(sw * 0.16), sh), (0, sh)], fill=(255, 255, 255, 30))
        shd.polygon([(int(sw * 0.72), 0), (int(sw * 0.84), 0), (int(sw * 0.38), sh), (int(sw * 0.26), sh)],
                    fill=(255, 255, 255, 14))
        screen = Image.alpha_composite(screen, sheen)

        smask = Image.new("L", (sw, sh), 0)
        ImageDraw.Draw(smask).rounded_rectangle([0, 0, sw - 1, sh - 1], 74, fill=255)
        screen.putalpha(smask)
        body.alpha_composite(screen, (sx0, sy0))

        d = ImageDraw.Draw(body, "RGBA")
        island_l, island_t, island_r, island_b = w // 2 - 96, 46, w // 2 + 96, 94
        d.rounded_rectangle([island_l, island_t, island_r, island_b], 24,
                            fill=(5, 5, 12, 255), outline=(48, 52, 72, 220), width=2)
        d.rounded_rectangle([w // 2 - 42, 66, w // 2 + 12, 74], 4, fill=(28, 30, 44, 240))
        lx, ly = island_r - 32, (island_t + island_b) // 2
        d.ellipse([lx - 15, ly - 15, lx + 15, ly + 15], fill=(14, 18, 34, 255), outline=(72, 86, 128, 220), width=2)
        d.ellipse([lx - 9, ly - 9, lx + 9, ly + 9], fill=(24, 52, 92, 255))
        d.ellipse([lx - 5, ly - 6, lx + 1, ly], fill=(125, 211, 252, 220))

        d.rounded_rectangle([w // 2 - 118, h - 56, w // 2 + 118, h - 42], 7, fill=(235, 238, 250, 225))
        d.rounded_rectangle([1, 1, w - 2, h - 2], 96, outline=rim + (235,), width=6)
        d.rounded_rectangle([7, 7, w - 8, h - 8], 90, outline=(255, 255, 255, 95), width=2)

        body.putalpha(bmask)
        canvas.alpha_composite(body, (pad_x, pad_y))
        if tilt:
            canvas = canvas.rotate(tilt, resample=Image.Resampling.BICUBIC, expand=True)
        return self.obj_mob(canvas, cache_name, width)

    def phone_black(self, width: float = 3.2, rim: tuple[int, int, int] = (45, 212, 191), tilt: float = 0):
        return self.phone_obj(
            width=width, top=(10, 14, 34), bottom=(4, 2, 18), rim=rim,
            dots=False, tilt=tilt, screen_title=None, screen_subtitle=None,
        )

    def disc_obj(
        self,
        rel: str,
        diam: float = 2.6,
        rim: str | tuple[int, int, int] = (240, 180, 41),
        focus: tuple[float, float] = (0.5, 0.5),
        zoom: float = 1.0,
        darken: float = 1.0,
    ):
        rim_rgb = _rgb_tuple(rim)
        src_path = self.resolve_source_path(rel)
        key = cache_key(
            "disc2_" + rel.replace("/", "_"),
            (self.crop_mode, rim_rgb, focus, zoom, darken),
            source_path=src_path,
        ) + ".png"
        if _is_valid_cached_file(self.cache_dir / key):
            return self.obj_mob(None, key, diam)
        s = 800
        img = self.cover(self.open(rel), s, s, focus, zoom)
        img = ImageEnhance.Color(img).enhance(1.16)
        img = ImageEnhance.Contrast(img).enhance(1.08)
        img = ImageEnhance.Brightness(img).enhance(darken)
        canvas = Image.new("RGBA", (s + 220, s + 220), (0, 0, 0, 0))
        glow_im = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(glow_im).ellipse([40, 40, s + 180, s + 180], fill=rim_rgb + (86,))
        canvas.alpha_composite(glow_im.filter(ImageFilter.GaussianBlur(52)), (0, 0))
        mask = Image.new("L", (s, s), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, s, s], fill=255)
        photo = img.convert("RGBA")
        photo.putalpha(mask.filter(ImageFilter.GaussianBlur(2)))
        canvas.alpha_composite(photo, (110, 118))
        d = ImageDraw.Draw(canvas, "RGBA")
        d.ellipse([110, 118, 110 + s, 118 + s], outline=rim_rgb + (245,), width=10)
        d.ellipse([126, 134, 94 + s, 102 + s], outline=(255, 255, 255, 70), width=3)
        sheen = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(sheen).ellipse(
            [110 + s * 0.16, 118 + s * 0.08, 110 + s * 0.62, 118 + s * 0.36],
            fill=(255, 255, 255, 36),
        )
        canvas = Image.alpha_composite(canvas, sheen.filter(ImageFilter.GaussianBlur(24)))
        return self.obj_mob(canvas, key, diam)


def prepare_photo_background(
    src_img,
    *,
    target_size: tuple[int, int] | str | None = None,
    profile: str | None = None,
    preview: bool = False,
    darken: float = REAL_PHOTO_DEFAULT_DARKEN,
    tint: float = REAL_PHOTO_DEFAULT_TINT,
    sat: float = 1.08,
    con: float = 1.07,
    scrims: tuple[tuple[str, float, float], ...] = (("bottom", 0.72, 0.44), ("top", 0.48, 0.28)),
    vignette_strength: float = 0.45,
    focus: tuple[float, float] = (0.5, 0.5),
    zoom: float = 1.0,
    sharpen: bool | None = None,
) -> Image.Image:
    """Prepare a photographic background plate at 8K (`7680x4320`), 4K, or fast HD (`1280x720`).

    Accepts a PIL Image or filesystem path. Uses Lanczos cover-crop, neutral dark
    photo scrim grading (WCAG 2.2 AA), automatic subtle sharpening for 8K master
    plates when `sharpen is None`, radial vignette, and directional scrims.
    """
    if isinstance(src_img, (str, Path)):
        img = Image.open(src_img).convert("RGB")
    else:
        img = src_img.convert("RGB") if src_img.mode != "RGB" else src_img

    if target_size is not None:
        w, h = resolve_plate_resolution(target_size)
    elif profile is not None or preview:
        w, h = plate_resolution_for_profile(profile, preview=preview)
    else:
        w, h = resolve_plate_resolution(None)

    cropped = cover_crop(img, w, h, focus=focus, zoom=zoom)
    eff_sharpen = (max(w, h) >= 5000) if sharpen is None else bool(sharpen)
    graded = photo_scrim_grade(
        cropped,
        darken=darken,
        tint=tint,
        sat=sat,
        con=con,
        sharpen=eff_sharpen,
    )
    return finish_plate_image(graded, scrims=scrims, vignette_strength=vignette_strength)


def prepare_8k_photo_background(src_img, **kwargs) -> Image.Image:
    """Prepare a crisp 8K (`7680x4320`) master photographic background plate."""
    kwargs.setdefault("target_size", (MASTER_8K_W, MASTER_8K_H))
    return prepare_photo_background(src_img, **kwargs)


def prepare_hd_photo_background(src_img, **kwargs) -> Image.Image:
    """Prepare a fast HD (`1280x720`) preview photographic background plate."""
    kwargs.setdefault("target_size", (PREVIEW_HD_W, PREVIEW_HD_H))
    return prepare_photo_background(src_img, **kwargs)


def scrim_for_box_free_text(
    img: Image.Image,
    *,
    region: str = "center",
    strength: float = 0.68,
    frac: float = 0.55,
    vignette_strength: float = 0.45,
) -> Image.Image:
    """Apply a subtle dark vignette + soft scrim to support box-free Arabic text over a photo.

    Eliminates the need for cards/boxes/rectangles behind text while preserving
    WCAG 2.2 AA contrast (`>= 4.5:1`) and photographic depth.
    """
    out = vignette_image(img, strength=vignette_strength) if vignette_strength > 0 else img.copy()
    if strength <= 0 or frac <= 0:
        return out
    reg = str(region or "center").strip().lower()
    if reg in ("top", "bottom", "left", "right"):
        return scrim_image(out, reg, strength, frac)
    if reg == "top_bottom":
        out = scrim_image(out, "top", strength * 0.85, min(0.5, frac))
        return scrim_image(out, "bottom", strength, min(0.6, frac))

    # Soft centered elliptical dark veil (downsampled mask for fast 4K/8K execution)
    w, h = out.size
    max_dim = max(w, h)
    scale = 8 if max_dim >= 5000 else (4 if max_dim >= 1600 else 1)
    mw, mh = max(16, w // scale), max(16, h // scale)
    mask = Image.new("L", (mw, mh), 0)
    rx = mw * min(0.95, max(0.25, float(frac) * 0.85))
    ry = mh * min(0.90, max(0.22, float(frac) * 0.72))
    cx, cy = mw / 2.0, mh / 2.0
    alpha_val = max(0, min(255, int(round(255.0 * float(strength)))))
    ImageDraw.Draw(mask).ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=alpha_val)
    mask = mask.filter(ImageFilter.GaussianBlur(max(2, int(round(mw / 10.0)))))
    if scale > 1:
        mask = mask.resize((w, h), Image.Resampling.BILINEAR)
    fill = SCRIM_RGB + (255,) if out.mode == "RGBA" else SCRIM_RGB
    return Image.composite(Image.new(out.mode, (w, h), fill), out, mask)


def box_free_text(
    text: str,
    size: float = 48,
    color: str = C.TEXT,
    *,
    max_width: float = HEADLINE_MAX_WIDTH,
    shadow_color: str = C.BG_VOID,
    shadow_opacity: float = 0.82,
    shadow_offset: tuple[float, float] = (0.045, -0.055),
    shadow_layers: int = 2,
    large_text: bool = False,
    allow_latin: bool = False,
    keep_diacritics: bool = False,
    z_index: int | None = None,
):
    """Build clean, high-contrast box-free Arabic text with soft glyph drop shadow.

    Places crisp `Noto Kufi Arabic` (`MarkupText` via `components.arabic.ar`) directly
    over a scrimmed photographic background with ZERO boxes, cards, or rectangles.
    Enforces WCAG 2.2 AA contrast (`ensure_contrast`), the `>= 38pt` mobile floor,
    and SMPTE title-safe `max_width` (`10.4` default).
    """
    from components.arabic import ar

    m = _manim()
    eff_size = max(float(size), float(MIN_FONT_SIZE))
    safe_color = ensure_contrast(color, C.BG_DEEP, large=large_text)
    fg = ar(
        text,
        size=eff_size,
        color=safe_color,
        allow_latin=allow_latin,
        keep_diacritics=keep_diacritics,
    )
    if max_width is not None and float(fg.width) > float(max_width):
        fg.scale_to_fit_width(float(max_width))

    layers = []
    n_shadows = max(0, int(shadow_layers))
    if n_shadows > 0 and float(shadow_opacity) > 0.0:
        dx, dy = float(shadow_offset[0]), float(shadow_offset[1])
        for idx in range(n_shadows, 0, -1):
            frac = idx / float(n_shadows)
            sh = fg.copy()
            sh.set_color(shadow_color)
            layer_op = float(shadow_opacity) * (0.42 if idx == n_shadows and n_shadows > 1 else 0.78)
            sh.set_fill(shadow_color, opacity=min(1.0, max(0.0, layer_op)))
            sh.set_stroke(shadow_color, width=max(1.5, 3.0 * frac), opacity=min(1.0, max(0.0, layer_op * 0.85)))
            sh.shift([dx * frac, dy * frac, 0.0])
            layers.append(sh)

    group = m.VGroup(*layers, fg)
    if z_index is not None:
        group.set_z_index(z_index)
    group.text_mob = fg
    group.is_box_free = True
    group.effective_color = safe_color
    group.effective_font_size = eff_size
    return group


def box_free_headline(
    text: str,
    subtitle: str | None = None,
    *,
    size: float = 58,
    subtitle_size: float = 40,
    color: str = C.TEXT,
    subtitle_color: str = C.GOLD,
    max_width: float = HEADLINE_MAX_WIDTH,
    line_buff: float = 0.28,
    aligned_edge=None,
    allow_latin: bool = False,
    z_index: int | None = None,
):
    """Build a box-free Arabic headline (and optional subtitle) for direct photo placement."""
    m = _manim()
    title_mob = box_free_text(
        text,
        size=size,
        color=color,
        max_width=max_width,
        allow_latin=allow_latin,
        z_index=z_index,
    )
    items = [title_mob]
    sub_mob = None
    if subtitle:
        sub_mob = box_free_text(
            subtitle,
            size=subtitle_size,
            color=subtitle_color,
            max_width=max_width,
            allow_latin=allow_latin,
            z_index=z_index,
        )
        items.append(sub_mob)
    group = m.VGroup(*items)
    if len(items) > 1:
        arrange_kw = {"buff": float(line_buff)}
        if aligned_edge is not None:
            arrange_kw["aligned_edge"] = aligned_edge
        group.arrange(m.DOWN, **arrange_kw)
    if z_index is not None:
        group.set_z_index(z_index)
    group.title_mob = title_mob
    group.subtitle_mob = sub_mob
    group.is_box_free = True
    return group


def box_free_stack(
    lines,
    *,
    size: float = 44,
    color: str = C.TEXT,
    colors=None,
    max_width: float = HEADLINE_MAX_WIDTH,
    line_buff: float = 0.30,
    aligned_edge=None,
    allow_latin: bool = False,
    z_index: int | None = None,
):
    """Build a box-free vertical stack of Arabic lines directly over a photographic background."""
    m = _manim()
    line_list = [str(ln) for ln in lines if str(ln).strip()]
    if not line_list:
        raise ValueError("box_free_stack requires at least one non-empty Arabic line.")
    color_list = list(colors) if colors is not None else [color] * len(line_list)
    if len(color_list) != len(line_list):
        raise ValueError("`colors` length must match `lines` length.")
    items = [
        box_free_text(
            ln,
            size=size,
            color=col,
            max_width=max_width,
            allow_latin=allow_latin,
            z_index=z_index,
        )
        for ln, col in zip(line_list, color_list)
    ]
    group = m.VGroup(*items)
    arrange_kw = {"buff": float(line_buff)}
    if aligned_edge is not None:
        arrange_kw["aligned_edge"] = aligned_edge
    group.arrange(m.DOWN, **arrange_kw)
    if z_index is not None:
        group.set_z_index(z_index)
    group.line_mobs = items
    group.is_box_free = True
    return group


__all__ = [
    "INDIGO_RGB", "DARK_VIGNETTE_RGB", "SCRIM_RGB", "SHADOW_HEX",
    "DEFAULT_W", "DEFAULT_H", "MASTER_8K_W", "MASTER_8K_H", "PREVIEW_HD_W", "PREVIEW_HD_H",
    "CANONICAL_ASSET_PREFIXES",
    "register_asset_resolver", "composite_radial_glow", "make_radial_glow_image", "make_clean_indigo_backdrop",
    "get_frame_dimensions", "plate_resolution_for_frame", "plate_resolution_for_profile", "resolve_plate_resolution",
    "prepare_photo_background", "prepare_8k_photo_background", "prepare_hd_photo_background",
    "scrim_for_box_free_text", "box_free_text", "box_free_headline", "box_free_stack",
    "clear_fingerprint_cache",
    "resolve_contained_asset_path", "resolve_canonical_asset_path",
    "atomic_save_image", "fast_gaussian_blur", "open_asset_rgb", "cache_key", "cover_crop", "grade_image",
    "vignette_image", "scrim_image", "finish_plate_image",
    "build_plate_mob", "make_photo_card", "ChapterPlateEngine",
    "rounded_mask", "shadow_layer", "assemble_rgba",
]
