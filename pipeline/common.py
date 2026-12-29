"""Shared building blocks & canonical subprocess/ffprobe/IO helpers for the Arabic Manim pipeline.

Pure-stdlib helpers (`run_subprocess`, `run`, `probe_media`, `probe`, `_safe_ffmpeg_io_path`,
`_atomic_write_text`, `_atomic_copy_file`) load with zero eager `manim` imports so headless
QC/tooling stays fast; Manim-backed `components.*` symbols are resolved lazily via PEP 562.
"""
from __future__ import annotations

import hashlib
import importlib
import io
import json
import math
import os
import re
import select
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Collection, Iterator, Mapping, Sequence
from fractions import Fraction
from pathlib import Path

DEFAULT_FFPROBE_TIMEOUT = 30.0
DEFAULT_FFMPEG_TIMEOUT = 300.0
MAX_IMAGE_PIXELS = 64_000_000  # 64 MP decompression-bomb cap (8000x8000)

# Strict FFmpeg protocol prefix detector (e.g. http://, concat:, pipe:, subfile:, crypto:, data:)
# Ignores single-letter Windows drive prefixes like C:\ or C:/
_FFMPEG_PROTOCOL_RE = re.compile(r"^([A-Za-z][A-Za-z0-9+.-]{1,31}):")

# Strict headless Chromium flags blocking ALL network including localhost/loopback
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
    "--proxy-server=http://0.0.0.0:1",
    "--proxy-bypass-list=",
    "--host-resolver-rules=MAP * ~NOTFOUND, MAP localhost ~NOTFOUND, MAP 127.0.0.1 ~NOTFOUND, MAP [::1] ~NOTFOUND",
)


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
        "hdr": True,
        "experimental": False,
        "color_standard": "ITU-R BT.2100-3",
        "color_management": "ITU-R BT.2100-3 zscale (optional baked ACES 2.0 .cube LUT via lut3d)",
        "video_codec": "libx265",
        "codec_name": "hevc",
        "video_tag": "hvc1",
        "video_profile": "main10",
        "ffprobe_profile": "Main 10",
        "video_level": "6.2",
        "ffprobe_level": 186,
        "pix_fmt": "yuv420p10le",
        "preset": "slow",
        "refs": 3,
        "color_space": "bt2020nc",
        "color_primaries": "bt2020",
        "color_trc": "smpte2084",
        "valid_color_transfers": ("smpte2084", "arib-std-b67"),
        "color_range": "tv",
        "video_bitrate": "150M",
        "maxrate": "300M",
        "bufsize": "600M",
        "min_bitrate_floor": "2M",
        "video_bitrate_mbps": 150,
        "maxrate_mbps": 300,
        "bufsize_mbps": 600,
        "qc_min_bitrate_mbps": 2.0,
        "target_bitrate_mbps": 150.0,
        "qc_max_bitrate_mbps": 330.0,
        "audio_bitrate": "384k",
        "audio_sample_rate": 48000,
        "loudness_standard": "ITU-R BS.1770-6",
        "loudness_lufs": -14.0,
        "loudness_tolerance_lu": 1.0,
        "true_peak_dbtp": -1.0,
        "optional_mezzanine_codec": "prores_ks",
        "qc_optional_mezzanine_codec": "prores",
        "accepted_pre_upload_codecs": ("hevc", "hvc1", "hev1", "h265", "h264", "avc1"),
        "codec_label": "H.265 / HEVC Main 10 (hevc/hvc1; H.264 SDR fallback)",
        "fix_codec": (
            "Encode with `-c:v libx265 -tag:v hvc1 -profile:v main10 -pix_fmt yuv420p10le` "
            "(canonical YouTube 8K60 HDR)."
        ),
        "fix_resolution": "Export canonical YouTube master at native 7680x4320 (8K60 16:9).",
        "bitrate_rationale": (
            "2026 YouTube 8K60 ITU-R BT.2100-3 10-bit HEVC Main 10 HDR delivery uses a 150 Mbps "
            "Constrained VBR target with 300 Mbps maxrate and 600 Mbps (2s) VBV buffer so crisp "
            "Manim vector text, wide-gamut BT.2020 colors, and 10-bit PQ/HLG gradients survive "
            "VP9 Profile 2 / AV1 HDR re-encoding without banding or CBR filler; QC enforces a "
            "2.0 Mbps corruption floor and 330.0 Mbps ceiling."
        ),
        "filename_suffix": "youtube_8k60",
    },
    "youtube-8k60-vvc": {
        "name": "youtube-8k60-vvc",
        "platform": "youtube",
        "platform_label": "YouTube",
        "aspect_ratio": "16:9",
        "width": 7680,
        "height": 4320,
        "resolution": "7680x4320",
        "fps": 60,
        "hdr": True,
        "experimental": True,
        "fallback_profile": "youtube-8k60",
        "fallback_codecs": ("libx265",),
        "color_standard": "ITU-R BT.2100-3",
        "color_management": "ITU-R BT.2100-3 zscale (optional baked ACES 2.0 .cube LUT via lut3d)",
        "video_codec": "libvvenc",
        "codec_name": "vvc",
        "video_tag": "vvc1",
        "video_profile": "main10",
        "ffprobe_profile": "Main 10",
        "video_level": "6.2",
        "ffprobe_level": 186,
        "pix_fmt": "yuv420p10le",
        "preset": "medium",
        "refs": 3,
        "color_space": "bt2020nc",
        "color_primaries": "bt2020",
        "color_trc": "smpte2084",
        "valid_color_transfers": ("smpte2084", "arib-std-b67"),
        "color_range": "tv",
        "video_bitrate": "50M",
        "maxrate": "85M",
        "bufsize": "100M",
        "min_bitrate_floor": "2M",
        "video_bitrate_mbps": 50,
        "maxrate_mbps": 85,
        "bufsize_mbps": 100,
        "qc_min_bitrate_mbps": 2.0,
        "target_bitrate_mbps": 50.0,
        "qc_max_bitrate_mbps": 132.0,
        "audio_bitrate": "384k",
        "audio_sample_rate": 48000,
        "loudness_standard": "ITU-R BS.1770-6",
        "loudness_lufs": -14.0,
        "loudness_tolerance_lu": 1.0,
        "true_peak_dbtp": -1.0,
        "bitrate_rationale": (
            "Experimental VVC (H.266 / libvvenc Main 10) ITU-R BT.2100-3 8K60 HDR mastering profile "
            "(50 Mbps target, 85 Mbps maxrate); automatically falls back to H.265 / HEVC Main 10 "
            "(libx265) when libvvenc is unavailable or YouTube ingest requires HEVC."
        ),
        "filename_suffix": "youtube_8k60_vvc",
    },
    "youtube-8k60-sdr": {
        "name": "youtube-8k60-sdr",
        "platform": "youtube",
        "platform_label": "YouTube",
        "aspect_ratio": "16:9",
        "width": 7680,
        "height": 4320,
        "resolution": "7680x4320",
        "fps": 60,
        "hdr": False,
        "experimental": False,
        "color_standard": "ITU-R BT.709",
        "video_codec": "libx264",
        "codec_name": "h264",
        "video_tag": None,
        "video_profile": "high",
        "ffprobe_profile": "High",
        "video_level": "6.2",
        "ffprobe_level": 62,
        "pix_fmt": "yuv420p",
        "preset": "slow",
        "refs": 3,
        "color_space": "bt709",
        "color_primaries": "bt709",
        "color_trc": "bt709",
        "valid_color_transfers": ("bt709",),
        "color_range": "tv",
        "video_bitrate": "120M",
        "maxrate": "240M",
        "bufsize": "480M",
        "min_bitrate_floor": "2M",
        "video_bitrate_mbps": 120,
        "maxrate_mbps": 240,
        "bufsize_mbps": 480,
        "qc_min_bitrate_mbps": 2.0,
        "target_bitrate_mbps": 120.0,
        "qc_max_bitrate_mbps": 264.0,
        "audio_bitrate": "384k",
        "audio_sample_rate": 48000,
        "loudness_standard": "ITU-R BS.1770-6",
        "loudness_lufs": -14.0,
        "loudness_tolerance_lu": 1.0,
        "true_peak_dbtp": -1.0,
        "bitrate_rationale": (
            "2026 YouTube 8K60 SDR BT.709 profile using 8-bit H.264 High Profile at 120 Mbps "
            "Constrained VBR (240 Mbps maxrate, 480 Mbps VBV buffer); QC enforces a 2.0 Mbps "
            "corruption floor and 264.0 Mbps ceiling."
        ),
        "filename_suffix": "youtube_8k60_sdr",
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
        "hdr": False,
        "experimental": False,
        "color_standard": "ITU-R BT.709",
        "video_codec": "libx264",
        "codec_name": "h264",
        "video_tag": None,
        "video_profile": "high",
        "ffprobe_profile": "High",
        "video_level": "4.2",
        "ffprobe_level": 42,
        "pix_fmt": "yuv420p",
        "preset": "slow",
        "refs": 4,
        "accepted_secondary_codecs": ("hevc",),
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
        "audio_sample_rate": 48000,
        "loudness_standard": "ITU-R BS.1770-6",
        "loudness_lufs": -14.0,
        "loudness_tolerance_lu": 1.0,
        "true_peak_dbtp": -1.0,
        "accepted_pre_upload_codecs": ("h264", "avc1", "hevc", "hvc1", "hev1"),
        "codec_label": "H.264 High@L4.2 (h264/avc1; HEVC also accepted)",
        "fix_codec": (
            "Encode with `-c:v libx264 -profile:v high -level 4.2 -pix_fmt yuv420p` "
            "(canonical Facebook 1080p60 SDR)."
        ),
        "fix_resolution": "Export canonical Facebook master at native 1920x1080 (1080p60 16:9).",
        "bitrate_rationale": (
            "Facebook 1080p60 SDR BT.709 H.264 High Profile delivery uses 10 Mbps target Constrained VBR "
            "(10-12 Mbps envelope, 20 Mbps 2s VBV buffer) to avoid Facebook re-encode banding "
            "and prevent 10-bit PQ HDR feed clipping/rejection; QC enforces a 0.5 Mbps corruption "
            "floor and 13.2 Mbps ceiling."
        ),
        "filename_suffix": "facebook_1080p60",
    },
}

EXPORT_PROFILE_ALIASES: dict[str, str] = {
    "youtube": "youtube-8k60",
    "youtube-8k": "youtube-8k60",
    "youtube_8k60": "youtube-8k60",
    "youtube-hdr": "youtube-8k60",
    "youtube-8k60-hdr": "youtube-8k60",
    "youtube-hevc": "youtube-8k60",
    "youtube-h265": "youtube-8k60",
    "8k": "youtube-8k60",
    "youtube-vvc": "youtube-8k60-vvc",
    "youtube-8k-vvc": "youtube-8k60-vvc",
    "youtube_8k60_vvc": "youtube-8k60-vvc",
    "8k-vvc": "youtube-8k60-vvc",
    "vvc-hdr": "youtube-8k60-vvc",
    "h266": "youtube-8k60-vvc",
    "youtube-sdr": "youtube-8k60-sdr",
    "youtube-8k-sdr": "youtube-8k60-sdr",
    "youtube_8k60_sdr": "youtube-8k60-sdr",
    "8k-sdr": "youtube-8k60-sdr",
    "facebook": "facebook-1080p60",
    "facebook-1080p": "facebook-1080p60",
    "facebook_1080p60": "facebook-1080p60",
    "fb": "facebook-1080p60",
}


def resolve_export_profile_name(profile: str) -> str:
    """Resolve an export profile name or alias to its canonical key in ``CANONICAL_EXPORT_PROFILES``."""
    key = str(profile or "").strip().lower()
    canonical = EXPORT_PROFILE_ALIASES.get(key, key)
    if canonical not in CANONICAL_EXPORT_PROFILES:
        valid = ", ".join(sorted(CANONICAL_EXPORT_PROFILES.keys()))
        raise ValueError(f"Unsupported export profile {profile!r}; expected one of: {valid}")
    return canonical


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


_SVG_DTD_RE = re.compile(
    r"(?:<!\s*(?:DOCTYPE|ENTITY|ELEMENT|ATTLIST|NOTATION)\b|<\?\s*xml-stylesheet\b)",
    flags=re.IGNORECASE,
)
_SVG_EXTERNAL_HREF_RE = re.compile(
    r"""(?:\bxlink:href|\bhref)\s*=\s*["']\s*(?:https?|file|javascript|vbscript|data)\s*:""",
    flags=re.IGNORECASE,
)
_SVG_SCRIPT_TAG_RE = re.compile(r"<\s*(?:[A-Za-z0-9_.-]+:)?script\b", flags=re.IGNORECASE)


def _sanitize_svg_markup_common(svg_text: str, *, reject_dtd: bool = True) -> str:
    """Strictly sanitize SVG markup: reject XXE/DTD declarations and strip scripts and external hrefs.

    Delegates to ``components.icons.sanitize_svg_markup`` and enforces defense-in-depth checks so
    ``<!DOCTYPE`` / ``<!ENTITY``, ``<script>`` elements, and external ``http(s)://`` / ``file://``
    ``href`` / ``xlink:href`` targets can never survive sanitization.
    """
    if not isinstance(svg_text, str) or not svg_text.strip():
        raise ValueError("SVG markup must be a non-empty string")
    if reject_dtd and _SVG_DTD_RE.search(svg_text):
        raise ValueError("Forbidden DTD/ENTITY/xml-stylesheet declaration in SVG markup")
    from components.icons import sanitize_svg_markup as _icons_sanitize_svg

    cleaned = _icons_sanitize_svg(svg_text, reject_dtd=reject_dtd)
    if _SVG_SCRIPT_TAG_RE.search(cleaned):
        raise ValueError("Sanitized SVG markup still contains <script> element")
    if _SVG_EXTERNAL_HREF_RE.search(cleaned):
        raise ValueError("Sanitized SVG markup still contains external href/xlink:href reference")
    return cleaned


sanitize_svg_markup = _sanitize_svg_markup_common


def enforce_pillow_pixel_cap(image_mod=None, *, max_pixels: int = MAX_IMAGE_PIXELS) -> int:
    """Enforce the canonical 64 MP Pillow ``MAX_IMAGE_PIXELS`` cap consistently."""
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


def safe_open_image(path: str | Path, *, max_pixels: int = MAX_IMAGE_PIXELS, formats=None):
    """Open a raster image via Pillow with strict 64 MP ``MAX_IMAGE_PIXELS`` cap enforcement."""
    cap = int(max_pixels)
    if cap <= 0:
        raise ValueError(f"max_pixels must be positive, got {max_pixels!r}")
    _precheck_png_pixel_cap(path, cap)

    from PIL import Image

    enforce_pillow_pixel_cap(Image, max_pixels=cap)
    kwargs = {"formats": list(formats)} if formats is not None else {}
    try:
        im = Image.open(path, **kwargs)
    except Image.DecompressionBombError as exc:
        raise ValueError(
            f"Image exceeds max pixel cap (> {cap:,} px decompression bomb): {path}"
        ) from exc
    if im.width <= 0 or im.height <= 0 or (im.width * im.height) > cap:
        w, h = im.width, im.height
        im.close()
        raise ValueError(
            f"Image exceeds max pixel cap ({w}x{h} = {w * h:,} px > {cap:,} px): {path}"
        )
    return im


def _safe_ffmpeg_io_path(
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
        allowed = {str(p).strip().lower() for p in allowed_protocols}
        if proto not in allowed:
            raise ValueError(
                f"Unsafe {label} {raw!r}: FFmpeg protocol {proto!r} is not in allowed protocols {sorted(allowed)}"
            )
    if raw.startswith("-") and raw != "-":
        return f"./{raw}"
    return raw


def sha256_file(path: str | Path, *, chunk_size: int = 1 << 20) -> str:
    """Compute the lowercase hex SHA-256 digest of a file using bounded streaming reads."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(chunk_size), b""):
            h.update(chunk)
    return h.hexdigest()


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
    proc = subprocess.run(
        str_cmd,
        timeout=timeout,
        **extra_kwargs,
    )
    if proc is None:
        return subprocess.CompletedProcess(str_cmd, 0, stdout="", stderr="")
    if check and proc.returncode:
        if on_error == "raise":
            raise subprocess.CalledProcessError(
                proc.returncode,
                str_cmd,
                output=proc.stdout,
                stderr=proc.stderr,
            )
        raw_err = proc.stderr or ("" if text else b"")
        err_text = raw_err if isinstance(raw_err, str) else raw_err.decode("utf-8", errors="replace")
        tail = err_text[-stderr_tail:]
        sys.exit(f"FAILED: {' '.join(str_cmd)}\n{tail}")
    return proc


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


def probe_media(path: str | Path, timeout: float = DEFAULT_FFPROBE_TIMEOUT) -> dict[str, object]:
    """Run a SINGLE consolidated `ffprobe` call returning format and video/audio stream metadata."""
    out = run(
        [
            "ffprobe", "-v", "error",
            "-show_format", "-show_streams",
            "-of", "json",
            "-i", _safe_ffmpeg_io_path(path, label="probe path"),
        ],
        timeout=timeout,
    ).stdout
    payload = json.loads(out or "{}")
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


def _atomic_write_text(path: str | Path, content: str, encoding: str = "utf-8") -> Path:
    """Atomically write text via same-directory temp file + `os.replace`."""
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
        os.replace(tmp_path, dest)
        tmp_path = None
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
    return dest


def _atomic_write_bytes(path: str | Path, data: bytes) -> int:
    """Atomically write binary bytes via same-directory temp file + fsync + `os.replace`."""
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


def _atomic_copy_file(src: str | Path, dst: str | Path) -> Path:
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
        os.replace(tmp_path, dst_p)
        tmp_path = None
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
    return dst_p


_LAZY_EXPORTS: dict[str, str] = {
    **{
        k: "components.badges"
        for k in (
            "CORAL", "FA", "GOLD", "GREEN", "SKY", "TEAL", "VIOLET",
            "_flatten", "big", "bignum",
            "bottom_note", "deep_icon", "divider", "headline", "icon",
            "label_plate", "num", "pct_mark", "pct_num",
            "pill", "qmark", "status_chip",
        )
    },
    "WordCuedScene": "components.sync",
    "load_cue_times": "components.sync",
    "load_icon": "components.icons",
    **{
        k: "components.layout"
        for k in (
            "HEADLINE_MAX_WIDTH", "LOGO_SVG", "_rasterize_logo_png",
            "clamp_safe", "crossfade_plate", "ensure_logo",
            "fit", "header", "reveal_text", "rtl_row", "store_shot", "transition_plate",
        )
    },
    "INDIGO_RGB": "components.plates",
    "make_photo_card": "components.plates",
    **{
        k: "components.three_d"
        for k in ("frame_3d_safe", "radial_gauge_3d")
    },
}


def __getattr__(name: str):
    mod_name = _LAZY_EXPORTS.get(name)
    if mod_name is not None:
        val = getattr(importlib.import_module(mod_name), name)
        globals()[name] = val
        return val
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = sorted({
    "CANONICAL_EXPORT_PROFILES",
    "CHROMIUM_SVG_ISOLATION_ARGS",
    "DEFAULT_FFMPEG_TIMEOUT",
    "DEFAULT_FFPROBE_TIMEOUT",
    "EXPORT_PROFILE_ALIASES",
    "MAX_IMAGE_PIXELS",
    "TTML_1_0_NAMESPACE",
    "TTML_1_0_PARAMETER_NAMESPACE",
    "TTML_1_0_STYLING_NAMESPACE",
    "TTML_1_0_VERSION",
    "TTML_LTR_FONT_FAMILY",
    "TTML_RTL_FONT_FAMILY",
    "TTML_RTL_LANGUAGES",
    "_atomic_copy_file",
    "_atomic_write_bytes",
    "_atomic_write_text",
    "_safe_ffmpeg_io_path",
    "enforce_pillow_pixel_cap",
    "parse_frame_rate",
    "probe",
    "probe_media",
    "read_png_dimensions",
    "resolve_export_profile_name",
    "run",
    "run_subprocess",
    "safe_float",
    "safe_int",
    "safe_open_image",
    "sanitize_svg_markup",
    "sha256_file",
    *_LAZY_EXPORTS,
})
