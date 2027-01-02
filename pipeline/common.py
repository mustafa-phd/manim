"""Shared building blocks & canonical subprocess/ffprobe/IO helpers for the Arabic Manim pipeline.

Pure-stdlib helpers (`run_subprocess`, `run`, `probe_media`, `probe`, `_safe_ffmpeg_io_path`,
`_atomic_write_text`, `_atomic_copy_file`) load with zero eager `manim` imports so headless
QC/tooling stays fast.
"""
from __future__ import annotations

import ast
import contextlib
import hashlib
import io
import json
import math
import os
import re
import select
import shutil
import site
import struct
import subprocess
import sys
import tempfile
import threading
import time
import xml.etree.ElementTree as ET
import zlib
from collections.abc import Callable, Collection, Iterator, Mapping, Sequence
from dataclasses import dataclass
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from xml.sax.saxutils import escape as _xml_escape


def bootstrap_cli_package(package: str | None, module_file: str | Path | None = None) -> Path | None:
    """Ensure the repository root is importable when a pipeline module runs directly as a CLI script."""
    if package not in (None, ""):
        return None
    repo_root = (
        Path(module_file).resolve().parent.parent
        if module_file is not None
        else Path(__file__).resolve().parent.parent
    )
    site.addsitedir(str(repo_root))
    return repo_root


bootstrap_cli_package(__package__, __file__)

# Canonical decompression-bomb cap, FFmpeg local protocol whitelist & headless Chromium SVG isolation flags
MAX_IMAGE_PIXELS = 120_000_000  # 120 MP decompression-bomb cap (supports native 8K 3:2 DSLR photos)
FFMPEG_LOCAL_PROTOCOL_WHITELIST = "file,pipe"

CHROMIUM_SVG_ISOLATION_ARGS: tuple[str, ...] = (
    "--no-sandbox",
    "--disable-gpu",
    "--disable-javascript",
    "--disable-extensions",
    "--disable-background-networking",
    "--disable-default-apps",
    "--disable-sync",
    "--metrics-recording-only",
    "--no-first-run",
    "--proxy-server=http://127.0.0.1:0",
    "--proxy-bypass-list=<-loopback>",
    "--host-resolver-rules=MAP * ~NOTFOUND, MAP localhost ~NOTFOUND, MAP 127.0.0.1 ~NOTFOUND, MAP [::1] ~NOTFOUND",
)


class OfflineModeError(RuntimeError):
    """Raised when an outbound network operation is attempted while MANIM_OFFLINE is enabled."""


def is_offline_mode() -> bool:
    """Return True when ``MANIM_OFFLINE`` is set to a truthy value (1/true/yes/on)."""
    return os.environ.get("MANIM_OFFLINE", "").strip().lower() in {"1", "true", "yes", "on"}


def is_bare_homepage_url(url: str | None) -> bool:
    """Return True if URL is empty, non-HTTPS, or points to a bare domain root."""
    if not url or not isinstance(url, str):
        return True
    parsed = urlparse(url.strip())
    if parsed.scheme != "https" or not parsed.netloc:
        return True
    return parsed.path in ("", "/")


def require_online(operation: str = "network request") -> None:
    """Raise ``OfflineModeError`` immediately if ``MANIM_OFFLINE`` is active."""
    if is_offline_mode():
        raise OfflineModeError(f"Offline mode (MANIM_OFFLINE=1) blocks {operation}; no outbound network sockets allowed.")


def enforce_pillow_pixel_cap(image_mod=None, *, max_pixels: int = MAX_IMAGE_PIXELS) -> int:
    """Enforce the canonical Pillow ``MAX_IMAGE_PIXELS`` decompression-bomb cap consistently."""
    cap = int(max_pixels)
    if cap <= 0:
        raise ValueError(f"max_pixels must be positive, got {max_pixels!r}")
    if image_mod is None:
        from PIL import Image as image_mod  # type: ignore[no-redef]
    image_mod.MAX_IMAGE_PIXELS = cap
    return cap


def _precheck_png_pixel_cap(path: str | Path, cap: int) -> None:
    """Reject oversized PNG decompression bombs via pure-stdlib IHDR parsing before Pillow loads."""
    if not isinstance(path, (str, os.PathLike)):
        return
    p = Path(path)
    if not p.is_file():
        return
    with p.open("rb") as fh:
        hdr = fh.read(24)
    if len(hdr) >= 24 and hdr[:8] == b"\x89PNG\r\n\x1a\n" and hdr[12:16] == b"IHDR":
        w, h = struct.unpack(">II", hdr[16:24])
        if w <= 0 or h <= 0 or (w * h) > cap:
            raise ValueError(
                f"Image exceeds max pixel cap ({w}x{h} = {w * h:,} px > {cap:,} px): {path}"
            )


def _png_has_exif_chunk(source) -> bool:
    """Return True if a PNG path or seekable stream contains any ``eXIf`` chunk without decoding IDAT."""
    if isinstance(source, (str, os.PathLike)):
        p = Path(source)
        if not p.is_file():
            return False
        try:
            with p.open("rb") as fh:
                return _png_stream_has_exif_chunk(fh)
        except OSError:
            return False
    if hasattr(source, "read") and hasattr(source, "seek") and hasattr(source, "tell"):
        seekable = getattr(source, "seekable", None)
        if callable(seekable) and not seekable():
            return True
        orig_pos = source.tell()
        try:
            source.seek(0)
            return _png_stream_has_exif_chunk(source)
        except OSError:
            return False
        finally:
            try:
                source.seek(orig_pos)
            except OSError:
                pass
    return True


def _png_stream_has_exif_chunk(fh) -> bool:
    """Scan PNG chunk headers in a binary stream for an ``eXIf`` chunk without reading IDAT payloads."""
    if fh.read(8) != b"\x89PNG\r\n\x1a\n":
        return False
    while True:
        hdr = fh.read(8)
        if len(hdr) < 8:
            return False
        length, ctype = struct.unpack(">I4s", hdr)
        if ctype == b"eXIf":
            return True
        if ctype == b"IEND":
            return False
        if length > (1 << 31):
            return False
        fh.seek(length + 4, os.SEEK_CUR)


def _should_read_exif(im, source) -> bool:
    """Return True when EXIF metadata should be read without forcing unnecessary PNG pixel decompression."""
    if getattr(im, "format", None) != "PNG":
        return True
    info = getattr(im, "info", None)
    if isinstance(info, dict) and "exif" in info:
        return True
    return _png_has_exif_chunk(source if isinstance(source, (str, os.PathLike)) or hasattr(source, "seek") else getattr(im, "fp", None))


def safe_open_image(
    path: str | Path,
    *,
    max_pixels: int = MAX_IMAGE_PIXELS,
    formats=None,
    apply_exif_transpose: bool = True,
):
    """Open a raster image via Pillow with strict ``MAX_IMAGE_PIXELS`` cap enforcement and optional EXIF transpose."""
    cap = int(max_pixels)
    if cap <= 0:
        raise ValueError(f"max_pixels must be positive, got {max_pixels!r}")
    _precheck_png_pixel_cap(path, cap)

    from PIL import Image, ImageOps

    enforce_pillow_pixel_cap(Image, max_pixels=cap)
    kwargs = {"formats": list(formats)} if formats is not None else {}
    try:
        im = Image.open(path, **kwargs)
    except Image.DecompressionBombError as exc:
        raise ValueError(
            f"Image exceeds max pixel cap (> {cap:,} px decompression bomb): {path}"
        ) from exc
    w, h = im.size if hasattr(im, "size") else (im.width, im.height)
    if w <= 0 or h <= 0 or (int(w) * int(h)) > cap:
        close_fn = getattr(im, "close", None)
        if callable(close_fn):
            close_fn()
        raise ValueError(
            f"Image exceeds max pixel cap ({w}x{h} = {int(w) * int(h):,} px > {cap:,} px): {path}"
        )
    if not apply_exif_transpose:
        return im
    orientation = None
    if _should_read_exif(im, path):
        try:
            getexif_fn = getattr(im, "getexif", None)
            exif = getexif_fn() if callable(getexif_fn) else None
            orientation = exif.get(274) if exif else None
        except Exception:
            orientation = None
    if orientation in (2, 3, 4, 5, 6, 7, 8):
        orig_format = getattr(im, "format", None)
        transposed = ImageOps.exif_transpose(im)
        if transposed is not None and transposed is not im:
            if getattr(transposed, "format", None) is None and orig_format is not None:
                transposed.format = orig_format
            close_fn = getattr(im, "close", None)
            if callable(close_fn):
                close_fn()
            im = transposed
        tw, th = im.size if hasattr(im, "size") else (im.width, im.height)
        if tw <= 0 or th <= 0 or (int(tw) * int(th)) > cap:
            close_fn = getattr(im, "close", None)
            if callable(close_fn):
                close_fn()
            raise ValueError(
                f"Image exceeds max pixel cap ({tw}x{th} = {int(tw) * int(th):,} px > {cap:,} px): {path}"
            )
    return im


def atomic_write_text(path: str | Path, content: str, encoding: str = "utf-8") -> Path:
    """Atomically write text via same-directory temp file + fsync + ``os.replace``."""
    dest = Path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding=encoding, dir=str(dest.parent),
            prefix=f".{dest.name}.", suffix=".tmp", delete=False,
        ) as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
            tmp_path = Path(fh.name)
        os.chmod(tmp_path, 0o644)
        os.replace(tmp_path, dest)
        tmp_path = None
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
    return dest


def stable_json_digest(payload: Any, *, length: int = 24) -> str:
    """Return a deterministic lowercase hex SHA-256 prefix for a JSON-serializable payload."""
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()[:length]


def read_json_file(path: str | Path) -> Any:
    """Read and parse a UTF-8 JSON file from ``path``."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def atomic_write_json(
    path: str | Path, payload: Any, *, indent: int | None = 2, ensure_ascii: bool = False,
    sort_keys: bool = False, separators: tuple[str, str] | None = None,
) -> Path:
    """Atomically write ``payload`` as UTF-8 JSON with ``0644`` permissions and trailing newline."""
    text = json.dumps(payload, indent=indent, ensure_ascii=ensure_ascii, sort_keys=sort_keys, separators=separators)
    return atomic_write_text(path, text + "\n", encoding="utf-8")


def atomic_write_bytes(path: str | Path, data: bytes) -> int:
    """Atomically write binary bytes via same-directory temp file + fsync + ``os.replace``."""
    dest = Path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=str(dest.parent),
            prefix=f".{dest.name}.", suffix=".tmp", delete=False,
        ) as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
            tmp_path = Path(fh.name)
        os.chmod(tmp_path, 0o644)
        os.replace(tmp_path, dest)
        tmp_path = None
        return len(data)
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)

# Canonical FFmpeg / ffprobe timeout constants (seconds) — single source of truth
DEFAULT_FFPROBE_TIMEOUT = 30.0
DEFAULT_FFMPEG_TIMEOUT = 300.0
DEFAULT_QC_FFMPEG_TIMEOUT = 120.0
DEFAULT_MASTERING_FFMPEG_TIMEOUT = 600.0
DEFAULT_PACKAGE_TIMEOUT = 300

# Canonical caption timing, audio headroom, native media resolution & Arabic diacritic constants
MIN_CAPTION_DUR_S = 0.833
MAX_CAPTION_DUR_S = 7.0
MIN_CAPTION_GAP_S = 0.083
WCAG_BG_HEADROOM_DB = -20.0
DUBBING_SFX_GAIN_BOUNDS_DB: tuple[float, float] = (-22.0, WCAG_BG_HEADROOM_DB)
MIN_MANIFEST_NATIVE_WIDTH = 3840
MIN_MANIFEST_NATIVE_HEIGHT = 2160
STRICT_8K_NATIVE_WIDTH = 7680
STRICT_8K_NATIVE_HEIGHT = 4320
MIN_MANIFEST_NATIVE_8K_RATIO = 1.00
CANONICAL_MANIFEST_NATIVE_8K_RATIO = MIN_MANIFEST_NATIVE_8K_RATIO

# Canonical YouTube metadata & chapter limits (single source of truth)
MAX_YT_TITLE_CHARS = 70
MAX_YT_DESCRIPTION_CHARS = 5000
MAX_YT_TAGS_CHARS = 500
MAX_YT_THUMBNAIL_BYTES = 2 * 1024 * 1024
MAX_CHAPTER_TITLE_WORDS = 4
MAX_CHAPTER_TITLE_CHARS = 30
ARABIC_DIACRITICS_RE = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")

# Canonical shared editorial/chapter regexes (single source of truth across episode, qc_core, qc_local)
CHAPTER_LINE_RE = re.compile(r"^(\d{1,2}:\d{2}(?::\d{2})?)\s+(.+)$")
CHAPTER_LINE_MULTILINE_RE = re.compile(CHAPTER_LINE_RE.pattern, re.MULTILINE)
BIDI_CONTROL_CHARS_RE = re.compile(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069]")
URL_STRIP_RE = re.compile(r"https?://\S+")

# Strict FFmpeg protocol prefix detector (e.g. http://, concat:, pipe:, subfile,,start,0:, crypto:, data:)
# Matches optional comma-separated protocol options before ':' without crossing '/' or '\'.
# Ignores single-letter Windows drive prefixes like C:\ or C:/
_FFMPEG_PROTOCOL_RE = re.compile(r"^([A-Za-z][A-Za-z0-9+.-]{1,31})(,[^/\\:]*)?:")



# Canonical YouTube-compatible TTML 1.0 timed-text constants (shared across captions, mastering & QC)
TTML_1_0_NAMESPACE = "http://www.w3.org/ns/ttml"
TTML_1_0_PARAMETER_NAMESPACE = "http://www.w3.org/ns/ttml#parameter"
TTML_1_0_STYLING_NAMESPACE = "http://www.w3.org/ns/ttml#styling"
TTML_1_0_VERSION = "TTML 1.0"
TTML_RTL_LANGUAGES: tuple[str, ...] = ("ar", "he", "fa", "ur")
TTML_RTL_FONT_FAMILY = "Noto Kufi Arabic, sans-serif"
TTML_LTR_FONT_FAMILY = '"Inter", "Segoe UI", "Roboto", Arial, sans-serif'

# Canonical single source of truth for main 16:9 export profiles across mastering, QC & pre-upload
CANONICAL_EXPORT_PROFILES: dict[str, dict[str, object]] = {
    "youtube-8k60": {
        "name": "youtube-8k60",
        "platform": "youtube",
        "platform_label": "YouTube",
        "aspect_ratio": "16:9",
        "width": 7680,
        "height": 4320,
        "resolution": "7680x4320",
        "fps": 60,
        "experimental": False,
        "color_standard": "ITU-R BT.709",
        "video_codec": "libx265",
        "codec_name": "hevc",
        "video_tag": "hvc1",
        "video_profile": "main",
        "ffprobe_profile": "Main",
        "video_level": "6.2",
        "ffprobe_level": 186,
        "pix_fmt": "yuv420p",
        "preset": "slow",
        "refs": 3,
        "color_space": "bt709",
        "color_primaries": "bt709",
        "color_trc": "bt709",
        "valid_color_transfers": ("bt709",),
        "color_range": "tv",
        "video_bitrate": "80M",
        "maxrate": "120M",
        "bufsize": "240M",
        "min_bitrate_floor": "2M",
        "video_bitrate_mbps": 80,
        "maxrate_mbps": 120,
        "bufsize_mbps": 240,
        "qc_min_bitrate_mbps": 2.0,
        "target_bitrate_mbps": 80.0,
        "qc_max_bitrate_mbps": 132.0,
        "audio_bitrate": "384k",
        "audio_channels": 2,
        "qc_min_audio_bitrate_bps": 160000,
        "audio_sample_rate": 48000,
        "loudness_standard": "ITU-R BS.1770-6",
        "loudness_lufs": -14.0,
        "loudness_tolerance_lu": 1.0,
        "true_peak_dbtp": -1.0,
        "optional_mezzanine_codec": "prores_ks",
        "qc_optional_mezzanine_codec": "prores",
        "accepted_pre_upload_codecs": ("hevc", "hvc1", "hev1", "h265"),
        "codec_label": "H.265 / HEVC Main (hevc/hvc1)",
        "fix_codec": (
            "Encode with `-c:v libx265 -tag:v hvc1 -profile:v main -pix_fmt yuv420p` "
            "(canonical YouTube 8K60 SDR BT.709)."
        ),
        "fix_resolution": "Export canonical YouTube master at native 7680x4320 (8K60 16:9).",
        "bitrate_rationale": (
            "YouTube 8K60 ITU-R BT.709 8-bit SDR HEVC Main delivery uses an 80 Mbps "
            "Constrained VBR target with 120 Mbps maxrate and 240 Mbps (2s) VBV buffer so crisp "
            "Manim vector typography and clean SDR gradients survive YouTube VP9/AV1 re-encoding "
            "without inflated file sizes; QC enforces a 2.0 Mbps corruption floor and 132.0 Mbps ceiling."
        ),
        "filename_suffix": "youtube_8k60",
    },
    "facebook-1080p60": {
        "name": "facebook-1080p60",
        "platform": "facebook",
        "platform_label": "Facebook",
        "aspect_ratio": "16:9",
        "width": 1920,
        "height": 1080,
        "resolution": "1920x1080",
        "fps": 60,
        "experimental": False,
        "color_standard": "ITU-R BT.709",
        "video_codec": "libx264",
        "codec_name": "h264",
        "video_tag": "avc1",
        "video_profile": "high",
        "ffprobe_profile": "High",
        "video_level": "4.2",
        "ffprobe_level": 42,
        "pix_fmt": "yuv420p",
        "preset": "slow",
        "refs": 4,
        "accepted_secondary_codecs": (),
        "color_space": "bt709",
        "color_primaries": "bt709",
        "color_trc": "bt709",
        "valid_color_transfers": ("bt709",),
        "color_range": "tv",
        "video_bitrate": "10M",
        "maxrate": "12M",
        "bufsize": "20M",
        "min_bitrate_floor": "0.5M",
        "video_bitrate_mbps": 10,
        "maxrate_mbps": 12,
        "bufsize_mbps": 20,
        "qc_min_bitrate_mbps": 0.5,
        "target_bitrate_mbps": 10.0,
        "qc_max_bitrate_mbps": 13.2,
        "audio_bitrate": "256k",
        "audio_channels": 2,
        "qc_min_audio_bitrate_bps": 128000,
        "audio_sample_rate": 48000,
        "loudness_standard": "ITU-R BS.1770-6",
        "loudness_lufs": -14.0,
        "loudness_tolerance_lu": 1.0,
        "true_peak_dbtp": -1.0,
        "accepted_pre_upload_codecs": ("h264", "avc1"),
        "codec_label": "H.264 High@L4.2 (h264/avc1)",
        "fix_codec": (
            "Encode with `-c:v libx264 -tag:v avc1 -profile:v high -level 4.2 -pix_fmt yuv420p` "
            "(canonical Facebook 1080p60 SDR BT.709)."
        ),
        "fix_resolution": "Export canonical Facebook master at native 1920x1080 (1080p60 16:9).",
        "bitrate_rationale": (
            "Facebook 1080p60 SDR BT.709 H.264 High Profile delivery uses 10 Mbps target Constrained VBR "
            "(10-12 Mbps envelope, 20 Mbps 2s VBV buffer) for crisp Manim graphics and clean mobile/web "
            "playback; QC enforces a 0.5 Mbps corruption floor and 13.2 Mbps ceiling."
        ),
        "filename_suffix": "facebook_1080p60",
    },
}

EXPORT_PROFILE_ALIASES: dict[str, str] = {
    "youtube": "youtube-8k60",
    "youtube-8k": "youtube-8k60",
    "youtube_8k60": "youtube-8k60",
    "youtube-hevc": "youtube-8k60",
    "youtube-h265": "youtube-8k60",
    "8k": "youtube-8k60",
    "facebook": "facebook-1080p60",
    "facebook-1080p": "facebook-1080p60",
    "facebook_1080p60": "facebook-1080p60",
    "fb": "facebook-1080p60",
}


_MASTERING_PROFILE_DEFAULTS: dict[str, object] = {
    "scan_type": "progressive",
    "interlaced": False,
    "entropy_coding": "cabac",
    "coder": 1,
    "rate_control_mode": "constrained_vbr",
    "supports_two_pass": True,
    "gop_seconds": 2,
    "gop_frames": 120,
    "closed_gop": True,
    "sc_threshold": 0,
    "b_frames": 2,
    "tune": "animation",
    "aq_mode": 2,
    "deblock": "1,1",
    "faststart": True,
    "audio_codec": "aac",
    "audio_profile": "aac_low",
    "audio_channels": 2,
    "loudness_standard": "youtube",
}
_MASTERING_OMIT_KEYS = frozenset({
    "platform_label",
    "accepted_pre_upload_codecs",
    "codec_label",
    "fix_codec",
    "fix_resolution",
    "qc_optional_mezzanine_codec",
    "filename_suffix",
})
_PRE_UPLOAD_MIN_FPS = 59.94


def resolve_export_profile_name(profile: str) -> str:
    """Resolve an export profile name or alias to its canonical key in ``CANONICAL_EXPORT_PROFILES``."""
    key = str(profile or "").strip().lower()
    canonical = EXPORT_PROFILE_ALIASES.get(key, key)
    if canonical not in CANONICAL_EXPORT_PROFILES:
        valid = ", ".join(sorted(CANONICAL_EXPORT_PROFILES.keys()))
        raise ValueError(f"Unsupported export profile {profile!r}; expected one of: {valid}")
    return canonical


_PROFILE_VIEW_MAPS: dict[str, tuple[tuple[str, str], ...]] = {
    "pre_upload": (
        ("name", "name"), ("platform", "platform_label"), ("width", "width"), ("height", "height"),
        ("codecs", "accepted_pre_upload_codecs"), ("preferred_codec", "codec_name"),
        ("codec_label", "codec_label"), ("color", "color_space"), ("audio_sample_rate", "audio_sample_rate"),
        ("loudness_lufs", "loudness_lufs"), ("loudness_tolerance_lu", "loudness_tolerance_lu"),
        ("true_peak_dbtp", "true_peak_dbtp"), ("fix_codec", "fix_codec"), ("fix_resolution", "fix_resolution"),
    ),
    "qc_core": (
        ("name", "name"), ("width", "width"), ("height", "height"), ("fps", "fps"),
        ("codec_name", "codec_name"), ("profile", "ffprobe_profile"), ("level", "ffprobe_level"),
        ("pix_fmt", "pix_fmt"), ("video_tag", "video_tag"), ("color_space", "color_space"),
        ("color_primaries", "color_primaries"), ("color_range", "color_range"),
        ("min_bitrate_mbps", "qc_min_bitrate_mbps"), ("target_bitrate_mbps", "target_bitrate_mbps"),
        ("max_bitrate_mbps", "qc_max_bitrate_mbps"), ("audio_channels", "audio_channels"),
        ("audio_sample_rate", "audio_sample_rate"), ("audio_bitrate", "audio_bitrate"),
        ("min_audio_bitrate_bps", "qc_min_audio_bitrate_bps"),
    ),
    "qc_local": (
        ("name", "name"), ("color_standard", "color_standard"), ("codec_name", "codec_name"),
        ("profile", "ffprobe_profile"), ("pix_fmt", "pix_fmt"), ("color_space", "color_space"),
        ("color_primaries", "color_primaries"), ("color_transfer", "color_trc"),
        ("color_range", "color_range"), ("width", "width"), ("height", "height"),
        ("fps", "fps"), ("level", "ffprobe_level"), ("min_bitrate_mbps", "qc_min_bitrate_mbps"),
        ("target_bitrate_mbps", "target_bitrate_mbps"), ("max_bitrate_mbps", "qc_max_bitrate_mbps"),
        ("audio_sample_rate", "audio_sample_rate"), ("loudness_standard", "loudness_standard"),
        ("loudness_lufs", "loudness_lufs"), ("loudness_tolerance_lu", "loudness_tolerance_lu"),
        ("true_peak_max_dbtp", "true_peak_dbtp"),
    ),
}


def project_export_profile(
    profile: str | Mapping[str, object],
    *,
    view: str = "canonical",
    output_stem: str | None = None,
) -> dict[str, object]:
    """Project a canonical export profile into a consumer-specific dictionary view.

    Supported ``view`` values: ``"canonical"``, ``"mastering"``, ``"pre_upload"``,
    ``"qc_core"``, and ``"qc_local"``.
    """
    canonical = (
        CANONICAL_EXPORT_PROFILES[resolve_export_profile_name(profile)]
        if isinstance(profile, str)
        else profile
    )
    if view == "canonical":
        return dict(canonical)
    if view == "mastering":
        spec: dict[str, object] = dict(_MASTERING_PROFILE_DEFAULTS)
        for k, v in canonical.items():
            if k not in _MASTERING_OMIT_KEYS:
                spec[k] = list(v) if isinstance(v, tuple) and k == "valid_color_transfers" else v
        spec["loudness_standard"] = "youtube"
        if output_stem:
            spec["default_filename"] = f"{output_stem}_{canonical['filename_suffix']}.mp4"
        return spec
    field_map = _PROFILE_VIEW_MAPS.get(view)
    if field_map is None:
        raise ValueError(f"Unsupported export profile view {view!r}")
    out: dict[str, object] = {dst: canonical[src] for dst, src in field_map}
    if view == "pre_upload":
        out["min_fps"] = _PRE_UPLOAD_MIN_FPS
    elif view == "qc_core":
        out["valid_color_transfers"] = tuple(canonical["valid_color_transfers"])
    elif view == "qc_local":
        out["color_transfers"] = tuple(canonical["valid_color_transfers"])
        if canonical.get("video_tag"):
            out["codec_tag_string"] = canonical["video_tag"]
        if canonical.get("qc_optional_mezzanine_codec"):
            out["optional_mezzanine_codec"] = canonical["qc_optional_mezzanine_codec"]
        if canonical.get("experimental"):
            out["experimental"] = True
    return out


def resolve_export_profile(
    profile: str | None = None,
    *,
    width: int | None = None,
    height: int | None = None,
    view: str = "canonical",
    output_stem: str | None = None,
    allow_auto: bool = True,
    allowed_profiles: Collection[str] | None = None,
    default_on_auto_miss: str | None = None,
) -> dict[str, object] | None:
    """Resolve an explicit or geometry-inferred export profile and return its projected view."""
    norm = str(profile).strip().lower() if profile is not None else ""
    if norm and not (allow_auto and norm == "auto"):
        canonical = resolve_export_profile_name(norm)
        if allowed_profiles is not None and canonical not in allowed_profiles:
            supported = ", ".join(sorted(allowed_profiles))
            raise ValueError(f"Unsupported export profile {profile!r}; expected one of: {supported}")
        return project_export_profile(canonical, view=view, output_stem=output_stem)

    if not allow_auto:
        return None
    if (width, height) == (STRICT_8K_NATIVE_WIDTH, STRICT_8K_NATIVE_HEIGHT):
        inferred = "youtube-8k60"
    elif (width, height) == (1920, 1080):
        inferred = "facebook-1080p60"
    else:
        inferred = default_on_auto_miss
    if not inferred:
        return None
    if allowed_profiles is not None and inferred not in allowed_profiles:
        return None
    return project_export_profile(inferred, view=view, output_stem=output_stem)


def read_png_dimensions(path: str | Path) -> tuple[int, int]:
    """Read ``(width, height)`` from a PNG via pure-stdlib IHDR parsing (Pillow fallback for non-PNG)."""
    p = Path(path)
    with p.open("rb") as fh:
        hdr = fh.read(24)
    if len(hdr) >= 24 and hdr[:8] == b"\x89PNG\r\n\x1a\n" and hdr[12:16] == b"IHDR":
        w, h = struct.unpack(">II", hdr[16:24])
        if w > 0 and h > 0:
            return int(w), int(h)
    with safe_open_image(p) as im:
        return int(im.width), int(im.height)


_SVG_NS = "http://www.w3.org/2000/svg"
_SVG_DANGEROUS_TAGS = frozenset({
    "script", "foreignobject", "iframe", "object", "embed",
    "applet", "base", "meta", "link", "handler", "listener",
})
_SVG_SMIL_TAGS = frozenset({"set", "animate", "animatemotion", "animatetransform", "animatecolor", "discard", "mpath"})
_SVG_URI_ATTRS = frozenset({
    "href", "src", "action", "formaction", "poster", "data", "codebase", "cite", "longdesc",
    "role", "arcrole", "about", "resource", "profile", "ping",
})
_SVG_FORBIDDEN_ATTRS = frozenset({"base"})
_SVG_DTD_RE = re.compile(r"(?:<!\s*(?:DOCTYPE|ENTITY|ELEMENT|ATTLIST|NOTATION)\b|<\?\s*xml-stylesheet\b)", flags=re.IGNORECASE)
_SVG_EXTERNAL_HREF_RE = re.compile(
    r"""(?:\bxlink:href|\bhref)\s*=\s*["']\s*(?:https?|file|javascript|vbscript|data)\s*:""",
    flags=re.IGNORECASE,
)
_SVG_SCRIPT_TAG_RE = re.compile(r"<\s*(?:[A-Za-z0-9_.-]+:)?script\b", flags=re.IGNORECASE)
_SVG_XMLNS_ATTR_RE = re.compile(
    r"""\bxmlns(?::[A-Za-z0-9_.-]+)?\s*=\s*(?:"[^"]*"|'[^']*')""",
    flags=re.IGNORECASE,
)
_SVG_EXTERNAL_SCHEME_RE = re.compile(r"(?:https?|file)\s*://", flags=re.IGNORECASE)


class _SvgSanitizationRegexes:
    """Lazily compiled SVG/CSS sanitization regex bundle (zero import-time compilation cost)."""

    __slots__ = (
        "dtd_check",
        "doctype_strip",
        "entity_strip",
        "pi_strip",
        "ctrl_ws",
        "unsafe_uri",
        "safe_fragment",
        "css_comment",
        "css_hex_escape",
        "css_char_escape",
        "css_url",
        "css_unclosed_url",
        "css_image_set_start",
        "css_dangerous",
    )

    def __init__(self) -> None:
        self.dtd_check = _SVG_DTD_RE
        self.doctype_strip = re.compile(r"<!\s*DOCTYPE\b[^>\[]*(?:\[[^\]]*\])?\s*>", flags=re.IGNORECASE | re.DOTALL)
        self.entity_strip = re.compile(r"<!\s*(?:ENTITY|ELEMENT|ATTLIST|NOTATION)\b[^>]*>", flags=re.IGNORECASE | re.DOTALL)
        self.pi_strip = re.compile(r"<\?\s*xml-stylesheet\b.*?\?>", flags=re.IGNORECASE | re.DOTALL)
        self.ctrl_ws = re.compile(r"[\x00-\x20]+")
        self.unsafe_uri = re.compile(
            r"""(?:javascript|vbscript|data|file)\s*:""",
            flags=re.IGNORECASE,
        )
        self.safe_fragment = re.compile(r"^#[A-Za-z0-9_.:-]+$")
        self.css_comment = re.compile(r"/\*.*?(?:\*/|$)", flags=re.DOTALL)
        self.css_hex_escape = re.compile(r"\\([0-9a-fA-F]{1,6})[ \t\r\n\f]?")
        self.css_char_escape = re.compile(r"\\([^\r\n\f])")
        self.css_url = re.compile(
            r"""url\s*\(\s*(?:"([^"]*)"|'([^']*)'|([^)]*))\s*\)""",
            flags=re.IGNORECASE | re.DOTALL,
        )
        self.css_unclosed_url = re.compile(r"url\s*\([^)]*$", flags=re.IGNORECASE | re.DOTALL)
        self.css_image_set_start = re.compile(r"(?:-webkit-)?image-set\s*\(", flags=re.IGNORECASE)
        self.css_dangerous = re.compile(
            r"(?:@import\b[^;{}]*(?:;|$)|@charset\b[^;{}]*(?:;|$)|"
            r"expression\s*\((?:[^()]*|\([^()]*\))*\)|expression\s*\([^;{}]*|"
            r"-moz-binding\s*:[^;{}]*(?:;|$)|behavior\s*:[^;{}]*(?:;|$))",
            flags=re.IGNORECASE | re.DOTALL,
        )


@lru_cache(maxsize=1)
def _svg_sanitization_regexes() -> _SvgSanitizationRegexes:
    return _SvgSanitizationRegexes()


def _svg_local_name(name: str) -> str:
    s = str(name or "").strip()
    if "}" in s:
        s = s.split("}", 1)[-1]
    if ":" in s:
        s = s.split(":", 1)[-1]
    return s.strip().lower()


def _svg_has_unsafe_uri(value: str) -> bool:
    rx = _svg_sanitization_regexes()
    return bool(rx.unsafe_uri.search(rx.ctrl_ws.sub("", str(value or ""))))


def _svg_is_safe_fragment_ref(value: str) -> bool:
    rx = _svg_sanitization_regexes()
    stripped = str(value or "").strip()
    return bool(rx.safe_fragment.fullmatch(stripped)) and not _svg_has_unsafe_uri(stripped)


def _svg_decode_css_escapes(css: str) -> str:
    rx = _svg_sanitization_regexes()

    def _hex_repl(match: re.Match[str]) -> str:
        code = int(match.group(1), 16)
        if code == 0 or code > 0x10FFFF or 0xD800 <= code <= 0xDFFF:
            return " "
        return chr(code)

    return rx.css_char_escape.sub(r"\1", rx.css_hex_escape.sub(_hex_repl, css))


def _svg_sanitize_css_url_match(match: re.Match[str]) -> str:
    raw_inner = next((g for g in match.groups() if g is not None), "")
    inner = raw_inner.strip().strip("'\"").strip()
    return f"url({inner})" if _svg_is_safe_fragment_ref(inner) else "none"


def _svg_strip_css_image_set(css: str) -> str:
    rx = _svg_sanitization_regexes()
    out: list[str] = []
    pos, n = 0, len(css)
    while pos < n:
        match = rx.css_image_set_start.search(css, pos)
        if match is None:
            out.append(css[pos:])
            break
        out.append(css[pos:match.start()])
        idx, depth, quote = match.end(), 1, None
        while idx < n and depth > 0:
            ch = css[idx]
            if quote is not None:
                if ch == "\\" and idx + 1 < n:
                    idx += 2
                    continue
                if ch == quote:
                    quote = None
            else:
                if ch in ("'", '"'):
                    quote = ch
                elif ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
            idx += 1
        out.append("none")
        pos = idx
    return "".join(out)


def _svg_sanitize_css_text(css: str) -> str:
    rx = _svg_sanitization_regexes()
    cleaned = str(css or "")
    for _ in range(6):
        prev = cleaned
        cleaned = rx.css_comment.sub("", cleaned)
        cleaned = _svg_decode_css_escapes(cleaned)
        cleaned = rx.css_dangerous.sub("", cleaned)
        cleaned = _svg_strip_css_image_set(cleaned)
        cleaned = rx.css_url.sub(_svg_sanitize_css_url_match, cleaned)
        cleaned = rx.css_unclosed_url.sub("none", cleaned)
        if _svg_has_unsafe_uri(cleaned):
            cleaned = rx.unsafe_uri.sub("", cleaned)
        cleaned = cleaned.replace("\\", "")
        if cleaned == prev:
            break
    return cleaned


def _svg_preclean_text(svg_markup: str, *, reject_dtd: bool = True) -> str:
    if not isinstance(svg_markup, str) or not svg_markup.strip():
        raise ValueError("SVG markup must be a non-empty string")
    rx = _svg_sanitization_regexes()
    if reject_dtd:
        if rx.dtd_check.search(svg_markup):
            raise ValueError("Forbidden DTD/ENTITY/xml-stylesheet declaration in SVG markup")
        return svg_markup
    text = rx.pi_strip.sub("", rx.entity_strip.sub("", rx.doctype_strip.sub("", svg_markup)))
    if rx.dtd_check.search(text):
        raise ValueError("Forbidden DTD/ENTITY/xml-stylesheet declaration in SVG markup")
    return text


def _svg_sanitize_element_tree(root) -> None:
    rx = _svg_sanitization_regexes()
    for parent in list(root.iter()):
        for child in list(parent):
            ctag = _svg_local_name(child.tag)
            if ctag in _SVG_DANGEROUS_TAGS or ctag in _SVG_SMIL_TAGS:
                parent.remove(child)
                continue
            has_bad_target = any(
                (t := _svg_local_name(rx.ctrl_ws.sub("", str(v or ""))))
                and (t.startswith("on") or t == "style" or t in _SVG_URI_ATTRS)
                for k, v in child.attrib.items()
                if _svg_local_name(k) == "attributename"
            )
            if has_bad_target:
                parent.remove(child)
                continue
            if ctag == "use" and any(
                not _svg_is_safe_fragment_ref(v)
                for k, v in child.attrib.items()
                if _svg_local_name(k) == "href"
            ):
                parent.remove(child)
                continue
        if _svg_local_name(parent.tag) == "style":
            raw_css = "".join(parent.itertext())
            for style_child in list(parent):
                parent.remove(style_child)
            parent.text = _svg_sanitize_css_text(raw_css) if raw_css else ""
        for attr in list(parent.attrib):
            local_attr = _svg_local_name(attr)
            val = parent.attrib[attr]
            if local_attr.startswith("on") or local_attr in _SVG_FORBIDDEN_ATTRS:
                del parent.attrib[attr]
            elif local_attr in _SVG_URI_ATTRS:
                if not _svg_is_safe_fragment_ref(val):
                    del parent.attrib[attr]
            elif local_attr == "style":
                parent.attrib[attr] = _svg_sanitize_css_text(val)
            elif _svg_has_unsafe_uri(val):
                del parent.attrib[attr]
            elif "url" in val.lower() or "image-set" in val.lower() or "\\" in val:
                sanitized_val = _svg_sanitize_css_text(val)
                if sanitized_val != val:
                    parent.attrib[attr] = sanitized_val


def _sanitize_svg_markup_common(svg_text: str, *, reject_dtd: bool = True) -> str:
    """Strictly sanitize SVG markup: reject XXE/DTD declarations and strip scripts, SMIL, and external hrefs."""
    text = _svg_preclean_text(svg_text, reject_dtd=reject_dtd)
    ET.register_namespace("", _SVG_NS)
    ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise ValueError(f"Malformed SVG XML: {exc}") from exc
    if _svg_local_name(root.tag) != "svg":
        raise ValueError(f"Expected <svg> root element, got <{root.tag}>")
    _svg_sanitize_element_tree(root)
    cleaned = ET.tostring(root, encoding="unicode")
    if _SVG_SCRIPT_TAG_RE.search(cleaned):
        raise ValueError("Sanitized SVG markup still contains <script> element")
    if _SVG_EXTERNAL_HREF_RE.search(cleaned):
        raise ValueError("Sanitized SVG markup still contains external href/xlink:href reference")
    return cleaned


sanitize_svg_markup = _sanitize_svg_markup_common


def validate_and_sanitize_svg_strict(raw_markup: str) -> str:
    """Strictly reject DTD/ENTITY, <script>, and external http/https/file URIs before sanitizing SVG."""
    text = str(raw_markup or "")
    if not text.strip():
        raise ValueError("SVG markup must be a non-empty string.")
    if _SVG_DTD_RE.search(text):
        raise ValueError("SVG markup rejected: <!DOCTYPE> / <!ENTITY> declarations are forbidden.")
    if _SVG_SCRIPT_TAG_RE.search(text):
        raise ValueError("SVG markup rejected: <script> elements are forbidden.")
    without_xmlns = _SVG_XMLNS_ATTR_RE.sub("", text)
    if _SVG_EXTERNAL_SCHEME_RE.search(without_xmlns):
        raise ValueError("SVG markup rejected: external http://, https://, or file:// references are forbidden.")
    return sanitize_svg_markup(text, reject_dtd=True)


# W3C PNG Third Edition (REC 24 June 2025, Section 11.3.2.6) sRGB cICP chunk payload:
# ITU-T H.273 primaries=1 (BT.709/sRGB), transfer=13 (sRGB), matrix=0 (RGB), full_range=1.
_PNG_SIGNATURE: bytes = b"\x89PNG\r\n\x1a\n"
PNG_CICP_SRGB_PAYLOAD: bytes = b"\x01\x0d\x00\x01"


def read_png_cicp_bytes(data: bytes) -> bytes | None:
    """Return the raw 4-byte W3C PNG Third Edition ``cICP`` chunk payload from PNG bytes, or None."""
    if not isinstance(data, (bytes, bytearray, memoryview)):
        return None
    raw = bytes(data)
    if len(raw) < 8 or raw[:8] != _PNG_SIGNATURE:
        return None
    pos = 8
    n = len(raw)
    while pos + 12 <= n:
        length = struct.unpack(">I", raw[pos : pos + 4])[0]
        ctype = raw[pos + 4 : pos + 8]
        data_end = pos + 8 + length
        crc_end = data_end + 4
        if crc_end > n:
            return None
        if ctype == b"cICP":
            payload = raw[pos + 8 : data_end]
            stored_crc = struct.unpack(">I", raw[data_end:crc_end])[0]
            calc_crc = zlib.crc32(ctype + payload) & 0xFFFFFFFF
            if len(payload) != 4 or stored_crc != calc_crc:
                return None
            return payload
        if ctype == b"IEND":
            break
        pos = crc_end
    return None


def read_png_cicp(png_path: str | Path) -> bytes | None:
    """Return the raw 4-byte W3C PNG Third Edition ``cICP`` chunk payload from a PNG file, or None."""
    p = Path(png_path)
    if not p.is_file():
        return None
    return read_png_cicp_bytes(p.read_bytes())


def inject_png_cicp_bytes(
    data: bytes,
    cicp_payload: bytes = PNG_CICP_SRGB_PAYLOAD,
) -> bytes:
    """Return PNG bytes with a W3C PNG Third Edition ``cICP`` chunk placed right after ``IHDR``.

    When ``cicp_payload`` is sRGB (default), also injects a standard 13-byte ``sRGB`` fallback chunk
    (perceptual intent ``0``) and strips any ``iCCP`` / prior ``sRGB`` chunks so legacy PNG decoders
    such as Pillow recognize sRGB without violating the PNG prohibition on dual ``iCCP`` + ``sRGB``.
    Idempotent: strips any prior ``cICP`` chunks before inserting the new chunk(s) with valid CRC32.
    Fails closed on malformed PNG signatures, truncated chunks, missing ``IHDR``, or invalid payload length.
    """
    if not isinstance(cicp_payload, (bytes, bytearray)) or len(cicp_payload) != 4:
        raise ValueError(f"cICP payload must be exactly 4 bytes, got {len(cicp_payload) if isinstance(cicp_payload, (bytes, bytearray)) else type(cicp_payload).__name__}")
    raw = bytes(data)
    if len(raw) < 8 or raw[:8] != _PNG_SIGNATURE:
        raise ValueError("Invalid PNG signature")
    payload_b = bytes(cicp_payload)
    crc = zlib.crc32(b"cICP" + payload_b) & 0xFFFFFFFF
    cicp_chunk = struct.pack(">I", 4) + b"cICP" + payload_b + struct.pack(">I", crc)
    is_srgb = payload_b == PNG_CICP_SRGB_PAYLOAD
    srgb_chunk = (
        struct.pack(">I", 1) + b"sRGB" + b"\x00" + struct.pack(">I", zlib.crc32(b"sRGB\x00") & 0xFFFFFFFF)
        if is_srgb
        else b""
    )
    strip_types = (b"cICP", b"sRGB", b"iCCP") if is_srgb else (b"cICP",)

    out = bytearray(_PNG_SIGNATURE)
    pos = 8
    n = len(raw)
    inserted = False
    saw_iend = False
    while pos + 12 <= n:
        length = struct.unpack(">I", raw[pos : pos + 4])[0]
        ctype = raw[pos + 4 : pos + 8]
        chunk_end = pos + 12 + length
        if chunk_end > n:
            raise ValueError(f"Truncated PNG chunk {ctype!r}")
        if ctype in strip_types:
            pos = chunk_end
            continue
        out.extend(raw[pos:chunk_end])
        if ctype == b"IHDR" and not inserted:
            out.extend(cicp_chunk)
            if srgb_chunk:
                out.extend(srgb_chunk)
            inserted = True
        pos = chunk_end
        if ctype == b"IEND":
            saw_iend = True
            break
    if not inserted:
        raise ValueError("Missing IHDR chunk in PNG stream")
    if not saw_iend:
        raise ValueError("Missing IEND chunk in PNG stream")
    return bytes(out)


def inject_png_cicp(
    png_path: str | Path,
    cicp_payload: bytes = PNG_CICP_SRGB_PAYLOAD,
) -> Path:
    """Atomically inject (or replace) a W3C PNG Third Edition ``cICP`` chunk immediately after ``IHDR``."""
    p = Path(png_path)
    updated = inject_png_cicp_bytes(p.read_bytes(), cicp_payload=cicp_payload)
    return atomic_write_bytes(p, updated)


def _srgb_icc_bytes() -> bytes:
    """Return canonical ITU-R BT.709 sRGB ICC profile bytes via Pillow ImageCms."""
    from PIL import ImageCms

    return ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def _cmn_try_rasterize_svg_backend(
    backend: str,
    *,
    sanitized_svg: str,
    tmp_dir_p: Path,
    tmp_svg: Path,
    tmp_raw_png: Path,
    w: int,
    h: int,
    transparent: bool,
    embed_srgb_icc: bool,
    timeout: float,
    chromium_bin: str | None,
) -> bool:
    """Attempt SVG rasterization with a single backend and return True if output PNG is non-empty."""
    if backend == "rsvg-convert":
        rsvg_bin = shutil.which("rsvg-convert")
        if not rsvg_bin:
            return False
        res = run_subprocess(
            [rsvg_bin, "-w", str(w), "-h", str(h), "-o", str(tmp_raw_png), "--", str(tmp_svg)],
            check=False,
            timeout=timeout,
            text=False,
        )
        return res.returncode == 0 and tmp_raw_png.is_file() and tmp_raw_png.stat().st_size > 0
    if backend == "cairosvg":
        try:
            import cairosvg

            cairosvg.svg2png(bytestring=sanitized_svg.encode("utf-8"), write_to=str(tmp_raw_png), output_width=w, output_height=h)
            return tmp_raw_png.is_file() and tmp_raw_png.stat().st_size > 0
        except Exception:
            return False
    if backend == "chromium":
        chrome = (
            chromium_bin
            or shutil.which("google-chrome")
            or shutil.which("chromium")
            or shutil.which("chromium-browser")
        )
        if not chrome:
            return False
        target_uri = tmp_svg.as_uri()
        if embed_srgb_icc:
            tmp_html = (tmp_dir_p / "render.html").resolve()
            tmp_html.write_text(
                "<!doctype html><html><head><meta charset='utf-8'>"
                f"<style>html,body{{margin:0;padding:0;width:{w}px;height:{h}px;"
                "overflow:hidden;background:transparent;}</style></head>"
                f"<body>{sanitized_svg}</body></html>",
                encoding="utf-8",
            )
            target_uri = tmp_html.as_uri()
        cmd = [
            chrome,
            "--headless=new",
            *CHROMIUM_SVG_ISOLATION_ARGS,
            f"--window-size={w},{h}",
            "--hide-scrollbars",
            f"--screenshot={tmp_raw_png}",
        ]
        if transparent or not embed_srgb_icc:
            cmd.append("--default-background-color=00000000")
        cmd.append(target_uri)
        res = run_subprocess(cmd, check=False, timeout=timeout, text=False)
        return res.returncode == 0 and tmp_raw_png.is_file() and tmp_raw_png.stat().st_size > 0
    return False


def _cmn_finalize_rasterized_png(
    tmp_raw_png: Path,
    tmp_dir_p: Path,
    dest: Path,
    *,
    w: int,
    h: int,
    transparent: bool,
) -> Path:
    """Resize if needed, embed sRGB ICC + cICP metadata, and atomically write the final PNG."""
    from PIL import Image

    with safe_open_image(tmp_raw_png) as img:
        out_img = img.convert("RGBA") if (transparent or img.mode == "RGBA") else img.convert("RGB")
        if out_img.size != (w, h):
            out_img = out_img.resize((w, h), Image.Resampling.LANCZOS)
        tmp_final = (tmp_dir_p / "final.png").resolve()
        out_img.save(tmp_final, format="PNG", icc_profile=_srgb_icc_bytes(), optimize=True)
        inject_png_cicp(tmp_final, PNG_CICP_SRGB_PAYLOAD)
    return atomic_copy_file(tmp_final, dest)


def rasterize_svg(
    svg_source: str | Path,
    out_png: str | Path,
    *,
    width: int = 1024,
    height: int = 1024,
    transparent: bool = False,
    embed_srgb_icc: bool = False,
    timeout: float = DEFAULT_FFPROBE_TIMEOUT,
    backends: Sequence[str] = ("rsvg-convert", "cairosvg", "chromium"),
    chromium_bin: str | None = None,
) -> Path:
    """Strictly validate/sanitize SVG (path or markup), rasterize via backend chain, and write atomically.

    Supports ``rsvg-convert``, ``cairosvg``, and isolated headless Chromium (all external commands
    routed through ``run_subprocess``), with optional exact Lanczos sizing and sRGB ICC embedding.
    """
    if isinstance(svg_source, Path) or (
        isinstance(svg_source, str) and not svg_source.lstrip().startswith("<")
    ):
        src = Path(svg_source).resolve()
        if not src.is_file():
            raise FileNotFoundError(f"SVG source not found: {src}")
        raw_svg, source_label = src.read_text(encoding="utf-8"), str(src)
    else:
        raw_svg, source_label = str(svg_source), str(out_png)

    sanitized_svg = validate_and_sanitize_svg_strict(raw_svg)
    dest = Path(out_png)
    dest.parent.mkdir(parents=True, exist_ok=True)
    w, h = int(width), int(height)

    with tempfile.TemporaryDirectory(prefix="svg_raster_") as tmp_dir:
        tmp_dir_p = Path(tmp_dir)
        tmp_svg = (tmp_dir_p / "sanitized.svg").resolve()
        tmp_svg.write_text(sanitized_svg, encoding="utf-8")
        tmp_raw_png = (tmp_dir_p / "render.png").resolve()
        rendered = any(
            _cmn_try_rasterize_svg_backend(
                backend,
                sanitized_svg=sanitized_svg,
                tmp_dir_p=tmp_dir_p,
                tmp_svg=tmp_svg,
                tmp_raw_png=tmp_raw_png,
                w=w,
                h=h,
                transparent=transparent,
                embed_srgb_icc=embed_srgb_icc,
                timeout=timeout,
                chromium_bin=chromium_bin,
            )
            for backend in backends
        )
        if not rendered:
            raise RuntimeError(f"Failed to rasterize SVG ({source_label}) via backends {tuple(backends)}")
        if not embed_srgb_icc:
            return atomic_copy_file(tmp_raw_png, dest)
        return _cmn_finalize_rasterized_png(tmp_raw_png, tmp_dir_p, dest, w=w, h=h, transparent=transparent)



def safe_ffmpeg_io_path(
    path: str | Path,
    label: str = "path",
    *,
    allowed_protocols: Collection[str] = ("file",),
) -> str:
    """Reject ASCII control characters, disallowed FFmpeg protocols, and leading-hyphen option injection."""
    raw = str(path)
    if not raw or not raw.strip():
        raise ValueError(f"Empty {label}: {path!r}")
    if any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in raw):
        raise ValueError(f"Unsafe {label} {raw!r}: ASCII control characters are forbidden")
    m_proto = _FFMPEG_PROTOCOL_RE.match(raw.lstrip())
    if m_proto:
        proto = m_proto.group(1).lower()
        proto_opts = m_proto.group(2)
        allowed = {str(p).strip().lower() for p in allowed_protocols}
        if proto_opts is not None:
            raise ValueError(f"Unsafe {label} {raw!r}: FFmpeg protocol options {proto_opts!r} on protocol {proto!r} are forbidden")
        if proto not in allowed:
            raise ValueError(f"Unsafe {label} {raw!r}: FFmpeg protocol {proto!r} is not in allowed protocols {sorted(allowed)}")
    if raw.startswith("-") and raw != "-":
        return f"./{raw}"
    return raw


def sha256_file_and_size(path: str | Path, *, chunk_size: int = 1 << 20) -> tuple[int, str]:
    """Compute ``(file_size_bytes, lowercase_hex_sha256)`` using bounded streaming reads."""
    h = hashlib.sha256()
    total = 0
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(chunk_size), b""):
            total += len(chunk)
            h.update(chunk)
    return total, h.hexdigest()


def sha256_file(path: str | Path, *, chunk_size: int = 1 << 20) -> str:
    """Compute the lowercase hex SHA-256 digest of a file using bounded streaming reads."""
    return sha256_file_and_size(path, chunk_size=chunk_size)[1]


def format_chapters_txt(
    chapters: Sequence[object],
    *,
    title_key: str = "title",
    trailing_newline: bool = True,
) -> str:
    """Format parsed chapter dicts or ``(timestamp, title)`` tuples into YouTube-ready plain-text ``chapters.txt``."""
    lines: list[str] = []
    for entry in chapters:
        if isinstance(entry, Mapping):
            ts_str = str(entry["timestamp"])
            title_val = str(entry[title_key])
        else:
            ts_str, title_val = entry  # type: ignore[misc]
        lines.append(f"{ts_str} {title_val}")
    body = "\n".join(lines)
    return f"{body}\n" if trailing_newline else body


def parse_frame_rate(raw: object) -> float:
    """Parse an ffprobe frame-rate fraction string (e.g. '60/1', '30000/1001') to float."""
    if raw is None:
        return 0.0
    text = str(raw).strip()
    if not text or text in ("0/0", "N/A"):
        return 0.0
    try:
        return float(Fraction(text))
    except (ValueError, ZeroDivisionError):
        try:
            val = float(text)
            return val if math.isfinite(val) else 0.0
        except ValueError:
            return 0.0


def safe_float(raw: object) -> float | None:
    """Parse a finite float from an ffprobe/JSON scalar, returning None for empty/'N/A'/NaN."""
    if raw is None:
        return None
    text = str(raw).strip()
    if not text or text == "N/A":
        return None
    try:
        val = float(text)
        return val if math.isfinite(val) else None
    except ValueError:
        return None


def safe_int(raw: object) -> int | None:
    """Parse an int from an ffprobe/JSON scalar, returning None for empty/'N/A'/non-numeric."""
    if raw is None:
        return None
    text = str(raw).strip()
    if not text or text == "N/A":
        return None
    try:
        return int(text)
    except ValueError:
        try:
            val = float(text)
            return int(val) if math.isfinite(val) else None
        except ValueError:
            return None


def run_subprocess(
    cmd: Sequence[object],
    *,
    check: bool = True,
    timeout: float = DEFAULT_FFMPEG_TIMEOUT,
    stderr_tail: int = 1800,
    cwd: str | Path | None = None,
    env: Mapping[str, str] | None = None,
    text: bool = True,
    input: str | bytes | None = None,
    capture_output: bool = True,
    on_error: str = "exit",
) -> subprocess.CompletedProcess:
    """Run an external command with mandatory timeout enforcement and formatted failure diagnostics.

    Parameters
    ----------
    on_error:
        When ``check=True`` and the process exits non-zero, ``"exit"`` (default) calls
        ``sys.exit(...)`` with a formatted stderr tail while ``"raise"`` raises
        ``subprocess.CalledProcessError``.
    """
    extra_kwargs: dict[str, object] = {}
    if cwd is not None:
        extra_kwargs["cwd"] = cwd
    if env is not None:
        extra_kwargs["env"] = env
    if input is not None:
        extra_kwargs["input"] = input
    if capture_output:
        extra_kwargs["capture_output"] = True
        extra_kwargs["text"] = text
    elif input is not None:
        extra_kwargs["text"] = text
    if check and on_error == "raise" and not capture_output:
        extra_kwargs["check"] = True
    str_cmd = [str(c) for c in cmd]
    proc = subprocess.run(str_cmd, timeout=timeout, **extra_kwargs)
    if proc is None:
        return subprocess.CompletedProcess(str_cmd, 0, stdout="", stderr="")
    if check and proc.returncode:
        if on_error == "raise":
            raise subprocess.CalledProcessError(proc.returncode, str_cmd, output=proc.stdout, stderr=proc.stderr)
        raw_err = proc.stderr or ("" if text else b"")
        err_text = raw_err if isinstance(raw_err, str) else raw_err.decode("utf-8", errors="replace")
        tail = err_text[-stderr_tail:]
        sys.exit(f"FAILED: {' '.join(str_cmd)}\n{tail}")
    return proc


def ffmpeg_has_feature(
    args: Sequence[str],
    pattern: str,
    *,
    timeout: float = DEFAULT_FFPROBE_TIMEOUT,
    is_regex: bool = True,
) -> bool:
    """Probe FFmpeg CLI output for a build flag, filter, or encoder token."""
    try:
        proc = run_subprocess(["ffmpeg", "-hide_banner", *args], check=False, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return False
    combined = f"{proc.stdout or ''}\n{proc.stderr or ''}"
    return bool(re.search(pattern, combined)) if is_regex else (pattern in combined)


def _read_exact_with_deadline(
    stream: io.BufferedIOBase | object,
    n_bytes: int,
    deadline: float,
    cmd: Sequence[str],
    timeout: float,
) -> bytes:
    """Read up to ``n_bytes`` from ``stream`` enforcing a strict wall-clock ``deadline``."""
    fd = None
    try:
        fd = stream.fileno()  # type: ignore[attr-defined]
    except (AttributeError, OSError, io.UnsupportedOperation, ValueError):
        fd = None

    if fd is not None and os.name != "nt":
        buf = bytearray()
        while len(buf) < n_bytes:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise subprocess.TimeoutExpired(cmd, timeout)
            try:
                ready, _, _ = select.select([fd], [], [], remaining)
            except (OSError, ValueError):
                break
            if not ready:
                raise subprocess.TimeoutExpired(cmd, timeout)
            chunk = os.read(fd, n_bytes - len(buf))
            if not chunk:
                break
            buf.extend(chunk)
        return bytes(buf)

    if time.monotonic() > deadline:
        raise subprocess.TimeoutExpired(cmd, timeout)
    data = stream.read(n_bytes)  # type: ignore[attr-defined]
    if time.monotonic() > deadline:
        raise subprocess.TimeoutExpired(cmd, timeout)
    return data


def stream_subprocess_chunks(
    cmd: Sequence[object],
    chunk_size: int,
    *,
    timeout: float = DEFAULT_FFMPEG_TIMEOUT,
    stderr_chunks: list[bytes] | None = None,
    returncode_out: list[int | None] | None = None,
    check: bool = True,
    error_label: str = "subprocess",
) -> Iterator[bytes]:
    """Yield fixed-size binary chunks from a subprocess stdout stream under a strict wall-clock deadline.

    Drains stderr on a daemon thread to prevent pipe deadlocks and guarantees process
    termination and pipe cleanup on completion, generator close, or timeout.
    """
    str_cmd = [str(c) for c in cmd]
    deadline = time.monotonic() + float(timeout)
    proc = subprocess.Popen(str_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    err_buf: list[bytes] = stderr_chunks if stderr_chunks is not None else []
    stderr = getattr(proc, "stderr", None)

    def _drain_stderr() -> None:
        if stderr is None:
            return
        while True:
            chunk = stderr.read(65536)
            if not chunk:
                break
            err_buf.append(chunk)

    stderr_thread = threading.Thread(target=_drain_stderr, daemon=True)
    stderr_thread.start()
    timed_out = False
    try:
        assert proc.stdout is not None
        while True:
            try:
                buf = _read_exact_with_deadline(proc.stdout, chunk_size, deadline, str_cmd, timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                proc.kill()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    pass
                raise
            if len(buf) < chunk_size:
                break
            yield buf
    finally:
        if proc.stdout is not None:
            proc.stdout.close()
        if not timed_out:
            remaining = max(0.05, deadline - time.monotonic())
            try:
                proc.wait(timeout=remaining)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)
                raise
        stderr_thread.join(timeout=5)
        if stderr is not None:
            stderr.close()
        rc = getattr(proc, "returncode", None)
        if returncode_out is not None:
            returncode_out.append(rc)
    rc = getattr(proc, "returncode", None)
    if check and not timed_out and rc not in (0, None):
        err_tail = b"".join(err_buf).decode("utf-8", errors="replace").strip()[-1000:]
        raise RuntimeError(f"{error_label} failed (exit {rc}): {err_tail}")


def run(
    cmd: Sequence[object],
    check: bool = True,
    timeout: float = DEFAULT_FFMPEG_TIMEOUT,
    stderr_tail: int = 1800,
) -> subprocess.CompletedProcess[str]:
    """Canonical bounded subprocess runner shared across `pipeline.finalize` and `pipeline.qc_core`."""
    return run_subprocess(cmd, check=check, timeout=timeout, stderr_tail=stderr_tail)


def ffprobe_field(
    path: str | Path,
    entries: str,
    *,
    select_streams: str | None = None,
    timeout: float = DEFAULT_FFPROBE_TIMEOUT,
    check: bool = True,
    runner=None,
) -> str:
    """Query a single scalar field via ``ffprobe`` with bounded timeout and safe path handling."""
    safe_path = safe_ffmpeg_io_path(path, label="probe path")
    cmd: list[object] = ["ffprobe", "-v", "error"]
    if select_streams:
        cmd.extend(["-select_streams", select_streams])
    cmd.extend([
        "-show_entries", entries,
        "-of", "default=noprint_wrappers=1:nokey=1",
        "-protocol_whitelist", FFMPEG_LOCAL_PROTOCOL_WHITELIST,
        "-i", safe_path,
    ])
    exec_fn = runner or run_subprocess
    res = exec_fn(cmd, check=check, on_error="raise", timeout=timeout)
    return (res.stdout or "").strip()


def ffprobe_typed(
    path: str | Path,
    entries: str,
    *,
    cast: type = str,
    select_streams: str | None = None,
    lowercase: bool = False,
    timeout: float = DEFAULT_FFPROBE_TIMEOUT,
    check: bool = True,
    runner=None,
):
    """Query a single scalar ``ffprobe`` field and coerce it to ``cast`` (e.g. ``float`` or lowercased ``str``)."""
    raw = ffprobe_field(path, entries, select_streams=select_streams, timeout=timeout, check=check, runner=runner)
    if cast is str:
        return raw.lower() if lowercase else raw
    return cast(raw)


def ffprobe_json(
    path: str | Path,
    *,
    entries: Sequence[str] | None = None,
    select_streams: str | None = None,
    show_streams: bool = False,
    show_format: bool = False,
    timeout: float = DEFAULT_FFPROBE_TIMEOUT,
    check: bool = True,
    runner=None,
) -> dict[str, object]:
    """Query structured JSON metadata via ``ffprobe`` with bounded timeout and safe path handling."""
    safe_path = safe_ffmpeg_io_path(path, label="probe path")
    cmd: list[object] = ["ffprobe", "-v", "error"]
    if select_streams:
        cmd.extend(["-select_streams", select_streams])
    if show_streams:
        cmd.append("-show_streams")
    if show_format:
        cmd.append("-show_format")
    for entry in (entries or ()):
        cmd.extend(["-show_entries", entry])
    cmd.extend(["-of", "json", "-protocol_whitelist", FFMPEG_LOCAL_PROTOCOL_WHITELIST, "-i", safe_path])
    exec_fn = runner or run_subprocess
    res = exec_fn(cmd, check=check, on_error="raise", timeout=timeout)
    if not check and getattr(res, "returncode", 0) != 0:
        return {}
    try:
        parsed = json.loads(res.stdout or "{}")
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        return {}


def probe_media(path: str | Path, timeout: float = DEFAULT_FFPROBE_TIMEOUT) -> dict[str, object]:
    """Run a SINGLE consolidated `ffprobe` call returning format and video/audio stream metadata."""
    payload = ffprobe_json(path, show_format=True, show_streams=True, timeout=timeout)
    streams = payload.get("streams") or []
    fmt = payload.get("format") or {}
    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    dur_raw = fmt.get("duration") or (video_stream or {}).get("duration") or (audio_stream or {}).get("duration")
    return {
        "format": fmt,
        "streams": streams,
        "video": video_stream,
        "audio": audio_stream,
        "duration": float(dur_raw) if dur_raw is not None else 0.0,
    }


def probe(
    path: str | Path,
    stream: str | None = None,
    fields: str | None = None,
    timeout: float = DEFAULT_FFPROBE_TIMEOUT,
):
    """Canonical ffprobe helper supporting both `(fmt, video, audio)` (when `stream is None`)
    and single-stream dict lookup (when `stream` is `'v:0'`, `'a:0'`, etc.)."""
    info = probe_media(path, timeout=timeout)
    if stream is None:
        return info["format"], info["video"] or {}, info["audio"] or {}
    if stream.startswith("v"):
        st = info["video"]
    elif stream.startswith("a"):
        st = info["audio"]
    else:
        st = (info["streams"] or [None])[0]  # type: ignore[index]
    if not isinstance(st, dict):
        raise RuntimeError(f"Stream {stream!r} not found in {path}")
    return st



def unique_temp_path(directory: str | Path, *, prefix: str = ".", suffix: str = ".tmp") -> Path:
    """Allocate a unique same-directory temporary file via ``tempfile.mkstemp`` and close its fd."""
    dir_path = Path(directory)
    dir_path.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(dir_path), prefix=prefix, suffix=suffix)
    os.close(fd)
    return Path(tmp_name)


@contextlib.contextmanager
def atomic_temp_output(
    dest: str | Path,
    *,
    prefix: str | None = None,
    suffix: str | None = None,
    mode: int = 0o644,
) -> Iterator[Path]:
    """Stage output into a unique same-directory temp file, normalize mode to ``0o644``, and commit via ``os.replace``."""
    dest_p = Path(dest)
    tmp_path = unique_temp_path(
        dest_p.parent,
        prefix=prefix if prefix is not None else f".{dest_p.name}.",
        suffix=suffix if suffix is not None else (dest_p.suffix or ".tmp"),
    )
    committed = False
    try:
        yield tmp_path
        os.chmod(tmp_path, mode)
        os.replace(tmp_path, dest_p)
        committed = True
    finally:
        if not committed:
            tmp_path.unlink(missing_ok=True)


def atomic_copy_file(src: str | Path, dst: str | Path) -> Path:
    """Atomically copy `src` to `dst` via same-directory temp file + `os.replace`."""
    src_p, dst_p = Path(src), Path(dst)
    if src_p.resolve() == dst_p.resolve():
        return dst_p
    dst_p.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=str(dst_p.parent),
            prefix=f".{dst_p.name}.", suffix=".tmp", delete=False,
        ) as fh:
            tmp_path = Path(fh.name)
        shutil.copy2(src_p, tmp_path)
        os.chmod(tmp_path, 0o644)
        os.replace(tmp_path, dst_p)
        tmp_path = None
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
    return dst_p


def parse_loudnorm_json_stderr(stderr_text: str) -> dict[str, object] | None:
    """Parse FFmpeg ``loudnorm=print_format=json`` measurement block from stderr."""
    err = stderr_text or ""
    matches = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", err, flags=re.DOTALL)
    if matches:
        try:
            data = json.loads(matches[-1])
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            pass
    j_start = err.rfind("{")
    j_end = err.rfind("}")
    if j_start == -1 or j_end <= j_start:
        return None
    try:
        data = json.loads(err[j_start : j_end + 1])
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        return None


_AST_PARSE_CACHE: dict[tuple[str, int, int], tuple[ast.AST, str]] = {}


def parse_ast_and_source_cached(py_path: str | Path, filename: str | None = None) -> tuple[ast.AST, str]:
    """Parse a Python source file into `(tree, src_text)`, caching by `(resolved_path, mtime_ns, size)`."""
    p = Path(py_path)
    st = p.stat()
    key = (str(p.resolve()), int(st.st_mtime_ns), int(st.st_size))
    cached = _AST_PARSE_CACHE.get(key)
    if cached is not None:
        return cached
    src_text = p.read_text(encoding="utf-8")
    tree = ast.parse(src_text, filename=filename or str(p))
    if len(_AST_PARSE_CACHE) >= 256:
        _AST_PARSE_CACHE.clear()
    pair = (tree, src_text)
    _AST_PARSE_CACHE[key] = pair
    return pair


def parse_ast_cached(py_path: str | Path, filename: str | None = None) -> ast.AST:
    """Parse a Python source file into an AST, caching by `(resolved_path, mtime_ns, size)`."""
    return parse_ast_and_source_cached(py_path, filename=filename)[0]


# ---------------------------------------------------------------------------
# Pure-stdlib caption serialization primitives (shared by episode & captions)
# ---------------------------------------------------------------------------

WEBVTT_CUE_SETTINGS = "line:90%,end position:50% size:80% align:center"
WEBVTT_TOP_CUE_SETTINGS = "line:10%,start position:50% size:80% align:center"
WEBVTT_STYLE_BLOCK = (
    "STYLE\n"
    "::cue {\n"
    "  background-color: rgba(10, 14, 24, 0.85);\n"
    "  color: #F4F6FA;\n"
    '  font-family: "Noto Kufi Arabic", sans-serif;\n'
    "  line-height: 1.4;\n"
    "}\n"
)
WEBVTT_STYLE_BLOCK_EN = (
    "STYLE\n"
    "::cue {\n"
    "  background-color: rgba(10, 14, 24, 0.85);\n"
    "  color: #F4F6FA;\n"
    '  font-family: "Inter", "Segoe UI", "Roboto", Arial, sans-serif;\n'
    "  line-height: 1.4;\n"
    "}\n"
)
_TTML_CLOCK_TIME_RE = re.compile(r"^(\d{2,}):(\d{2}):(\d{2})(?:\.(\d+))?$")
_SIMPLE_TRAILING_NEUTRAL_RE = re.compile(r"[\s.!?,;:؟،؛…\"'»«()\[\]{}\-–—/\\]+$")


def wrap_simple_rtl_marks(line: str) -> str:
    """Wrap a pure Arabic line (no embedded LTR runs) in RLI/RLM/PDI isolates."""
    clean = BIDI_CONTROL_CHARS_RE.sub("", line)
    if not clean:
        return clean
    inner = f"\u200f{clean}"
    if _SIMPLE_TRAILING_NEUTRAL_RE.search(inner):
        inner = f"{inner}\u200f"
    return f"\u2067{inner}\u2069"


def webvtt_style_block(language: str = "ar") -> str:
    """Return language-appropriate WebVTT STYLE block (Noto Kufi Arabic for RTL, Latin sans-serif otherwise)."""
    lang = str(language or "ar").strip().lower()
    if lang.startswith(("ar", "he", "fa", "ur")):
        return WEBVTT_STYLE_BLOCK
    return WEBVTT_STYLE_BLOCK_EN


def escape_vtt_cue_text(text: str) -> str:
    """Escape raw WebVTT cue text characters (``&``, ``<``, ``>``) per W3C WebVTT."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def parse_ttml_clock_seconds(raw: str) -> float:
    """Parse strict W3C TTML 1.0 Section 10.3.1 clock-time (``HH:MM:SS(.fraction)?``) to seconds."""
    norm = raw.strip()
    m = _TTML_CLOCK_TIME_RE.fullmatch(norm)
    if not m:
        raise ValueError(f"Invalid TTML 1.0 clock-time {raw!r} (expected HH:MM:SS[.fraction])")
    hours, minutes, seconds = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if minutes >= 60 or seconds >= 60:
        raise ValueError(f"Out-of-range TTML 1.0 clock-time {raw!r} (minutes and seconds must be < 60)")
    frac = float(f"0.{m.group(4)}") if m.group(4) is not None else 0.0
    return hours * 3600.0 + minutes * 60.0 + seconds + frac


def ts(t: float, sep: str) -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


@dataclass(frozen=True)
class SubtitleCue:
    """Single timed subtitle cue."""

    index: int
    start_srt: str
    end_srt: str
    text: str

    @property
    def start_vtt(self) -> str:
        return self.start_srt.replace(",", ".")

    @property
    def end_vtt(self) -> str:
        return self.end_srt.replace(",", ".")


def format_srt(cues: Sequence[SubtitleCue]) -> str:
    """Serialize SubtitleCue sequence to canonical SubRip (.srt)."""
    if not cues:
        raise ValueError("Cannot format empty cue list to SRT.")
    out: list[str] = []
    for cue in cues:
        out.append(str(cue.index))
        out.append(f"{cue.start_srt} --> {cue.end_srt}")
        out.append(cue.text.strip())
        out.append("")
    return "\n".join(out)


def format_vtt(
    cues: Sequence[SubtitleCue],
    language: str = "en",
    kind: str = "captions",
    *,
    include_style: bool = True,
    cue_settings: str = WEBVTT_CUE_SETTINGS,
    end_screen_start_s: float | None = None,
    top_cue_settings: str = WEBVTT_TOP_CUE_SETTINGS,
) -> str:
    """Serialize SubtitleCue sequence to standards-compliant WebVTT (.vtt)."""
    if not cues:
        raise ValueError("Cannot format empty cue list to WebVTT.")
    out: list[str] = ["WEBVTT", f"Kind: {kind}", f"Language: {language}", ""]
    if include_style:
        out.append(webvtt_style_block(language).rstrip("\n"))
        out.append("")
    settings_suffix = f" {cue_settings.strip()}" if cue_settings and cue_settings.strip() else ""
    top_suffix = f" {top_cue_settings.strip()}" if top_cue_settings and top_cue_settings.strip() else ""
    for cue in cues:
        use_top = end_screen_start_s is not None and parse_ttml_clock_seconds(cue.end_vtt) > end_screen_start_s
        suffix = top_suffix if use_top else settings_suffix
        out.append(f"{cue.start_vtt} --> {cue.end_vtt}{suffix}")
        out.append(escape_vtt_cue_text(cue.text.strip()))
        out.append("")
    return "\n".join(out)


def ttml_font_family_for_language(language: str = "ar") -> str:
    """Return language-aware TTML font family (Noto Kufi Arabic for RTL, Latin sans-serif for LTR)."""
    lang = str(language or "ar").strip().lower()
    return TTML_RTL_FONT_FAMILY if lang.startswith(TTML_RTL_LANGUAGES) else TTML_LTR_FONT_FAMILY


def _infer_end_screen_start_from_vtt(vtt_path: Path) -> float | None:
    """Infer end-screen threshold from a sibling WebVTT file that already marks top safe-margin cues."""
    if not vtt_path.is_file():
        return None
    vtt_line_re = re.compile(r"^\d{2}:\d{2}:\d{2}\.\d{3}\s+-->\s+(\d{2}:\d{2}:\d{2}\.\d{3})(.*)$")
    last_bottom_end: float | None = None
    first_top_end: float | None = None
    for ln in vtt_path.read_text(encoding="utf-8").splitlines():
        m = vtt_line_re.match(ln.strip())
        if not m:
            continue
        end_s = parse_ttml_clock_seconds(m.group(1))
        if "line:10%,start" in m.group(2):
            if first_top_end is None:
                first_top_end = end_s
        elif first_top_end is None:
            last_bottom_end = end_s
    if first_top_end is None:
        return None
    return last_bottom_end if last_bottom_end is not None else max(0.0, first_top_end - 1e-3)


def render_ttml_xml(
    cues,
    *,
    language: str = "ar",
    direction: str | None = None,
    apply_rtl: bool = True,
    end_screen_start_s: float | None = None,
    rtl_mark_fn: Callable[[str], str] | None = None,
) -> str:
    """Render cues to YouTube-compatible TTML 1.0 XML with language-aware fonts and RTL BiDi isolates."""
    lang = str(language or "ar").strip()
    is_rtl = (direction or ("rtl" if lang.lower().startswith(TTML_RTL_LANGUAGES) else "ltr")).strip().lower()
    text_dir = "rtl" if is_rtl == "rtl" else "ltr"
    unicode_bidi = "embed" if text_dir == "rtl" else "normal"
    font_family = _xml_escape(ttml_font_family_for_language(lang), {'"': "&quot;"})
    mark_fn = rtl_mark_fn or wrap_simple_rtl_marks
    layout_lines = [
        '      <region xml:id="bottomRegion"',
        '              tts:origin="10% 75%"',
        '              tts:extent="80% 15%"',
        '              tts:displayAlign="after"/>',
    ]
    if end_screen_start_s is not None:
        layout_lines.extend([
            '      <region xml:id="topRegion"',
            '              tts:origin="10% 10%"',
            '              tts:extent="80% 15%"',
            '              tts:displayAlign="before"/>',
        ])
    lines_out = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<tt xmlns="{TTML_1_0_NAMESPACE}"',
        f'    xmlns:ttp="{TTML_1_0_PARAMETER_NAMESPACE}"',
        f'    xmlns:tts="{TTML_1_0_STYLING_NAMESPACE}"',
        f'    xml:lang="{_xml_escape(lang)}"',
        '    ttp:timeBase="media">',
        "  <head>",
        "    <styling>",
        '      <style xml:id="bodyStyle"',
        f'             tts:fontFamily="{font_family}"',
        '             tts:color="#F4F6FA"',
        '             tts:textAlign="center"',
        f'             tts:direction="{text_dir}"/>',
        '      <style xml:id="defaultStyle"',
        '             tts:backgroundColor="rgba(10, 14, 24, 217)"',
        f'             tts:unicodeBidi="{unicode_bidi}"/>',
        "    </styling>",
        "    <layout>",
        *layout_lines,
        "    </layout>",
        "  </head>",
        '  <body region="bottomRegion" style="bodyStyle">',
        "    <div>",
    ]
    for c in cues:
        begin = ts(c["start"], ".")
        end = ts(c["end"], ".")
        raw_lines = [mark_fn(ln) if (apply_rtl and text_dir == "rtl") else ln for ln in c["lines"]]
        escaped = "<br/>".join(_xml_escape(ln) for ln in raw_lines)
        region_attr = ' region="topRegion"' if (end_screen_start_s is not None and float(c["end"]) > end_screen_start_s) else ""
        lines_out.append(f'      <p begin="{begin}" end="{end}"{region_attr} style="defaultStyle">{escaped}</p>')
    lines_out.extend(["    </div>", "  </body>", "</tt>", ""])
    return "\n".join(lines_out)


def write_ttml(
    cues,
    path,
    *,
    language: str = "ar",
    direction: str | None = None,
    apply_rtl: bool = True,
    end_screen_start_s: float | None = None,
    rtl_mark_fn: Callable[[str], str] | None = None,
) -> Path:
    """Write YouTube-compatible TTML 1.0 XML timed-text file with language-aware fonts and RTL BiDi isolates."""
    out_p = Path(path)
    eff_start = end_screen_start_s if end_screen_start_s is not None else _infer_end_screen_start_from_vtt(out_p.with_suffix(".vtt"))
    xml = render_ttml_xml(
        cues,
        language=language,
        direction=direction,
        apply_rtl=apply_rtl,
        end_screen_start_s=eff_start,
        rtl_mark_fn=rtl_mark_fn,
    )
    atomic_write_text(out_p, xml, encoding="utf-8")
    return out_p


__all__ = sorted({
    "ARABIC_DIACRITICS_RE",
    "BIDI_CONTROL_CHARS_RE",
    "CANONICAL_EXPORT_PROFILES",
    "CANONICAL_MANIFEST_NATIVE_8K_RATIO",
    "CHAPTER_LINE_MULTILINE_RE",
    "CHAPTER_LINE_RE",
    "CHROMIUM_SVG_ISOLATION_ARGS",
    "DEFAULT_FFMPEG_TIMEOUT",
    "DEFAULT_FFPROBE_TIMEOUT",
    "DEFAULT_MASTERING_FFMPEG_TIMEOUT",
    "DEFAULT_PACKAGE_TIMEOUT",
    "DEFAULT_QC_FFMPEG_TIMEOUT",
    "DUBBING_SFX_GAIN_BOUNDS_DB",
    "EXPORT_PROFILE_ALIASES",
    "FFMPEG_LOCAL_PROTOCOL_WHITELIST",
    "MAX_CAPTION_DUR_S",
    "MAX_CHAPTER_TITLE_CHARS",
    "MAX_CHAPTER_TITLE_WORDS",
    "MAX_IMAGE_PIXELS",
    "MAX_YT_DESCRIPTION_CHARS",
    "MAX_YT_TAGS_CHARS",
    "MAX_YT_THUMBNAIL_BYTES",
    "MAX_YT_TITLE_CHARS",
    "MIN_CAPTION_DUR_S",
    "MIN_CAPTION_GAP_S",
    "MIN_MANIFEST_NATIVE_8K_RATIO",
    "MIN_MANIFEST_NATIVE_HEIGHT",
    "MIN_MANIFEST_NATIVE_WIDTH",
    "OfflineModeError",
    "PNG_CICP_SRGB_PAYLOAD",
    "STRICT_8K_NATIVE_HEIGHT",
    "STRICT_8K_NATIVE_WIDTH",
    "TTML_1_0_NAMESPACE",
    "TTML_1_0_PARAMETER_NAMESPACE",
    "TTML_1_0_STYLING_NAMESPACE",
    "TTML_1_0_VERSION",
    "TTML_LTR_FONT_FAMILY",
    "TTML_RTL_FONT_FAMILY",
    "TTML_RTL_LANGUAGES",
    "URL_STRIP_RE",
    "WCAG_BG_HEADROOM_DB",
    "atomic_copy_file",
    "atomic_write_bytes",
    "atomic_write_json",
    "atomic_write_text",
    "bootstrap_cli_package",
    "enforce_pillow_pixel_cap",
    "ffmpeg_has_feature",
    "ffprobe_field",
    "ffprobe_json",
    "ffprobe_typed",
    "format_chapters_txt",
    "inject_png_cicp",
    "inject_png_cicp_bytes",
    "is_bare_homepage_url",
    "is_offline_mode",
    "parse_ast_and_source_cached",
    "parse_ast_cached",
    "parse_frame_rate",
    "parse_loudnorm_json_stderr",
    "probe",
    "probe_media",
    "project_export_profile",
    "rasterize_svg",
    "read_json_file",
    "read_png_cicp",
    "read_png_cicp_bytes",
    "read_png_dimensions",
    "require_online",
    "resolve_export_profile",
    "resolve_export_profile_name",
    "run",
    "run_subprocess",
    "safe_ffmpeg_io_path",
    "safe_float",
    "safe_int",
    "safe_open_image",
    "sanitize_svg_markup",
    "sha256_file",
    "sha256_file_and_size",
    "stable_json_digest",
    "validate_and_sanitize_svg_strict",
})


def __getattr__(name: str):
    if name == "_atomic_write_text":
        return atomic_write_text
    if name == "_atomic_write_bytes":
        return atomic_write_bytes
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
