#!/usr/bin/env python3
"""Audio Mastering, Voiceover Word-Cue Sync, Procedural Institutional SFX,
Chapter Timeline Merging, Lossless Mezzanine Concatenation, Loudness Normalization
(-14 LUFS), 4K60/8K60 Master & Standalone Multi-Language Audio (MLA) Export.

Canonical unified FFmpeg command builder and audio/video mastering engine for the
institutional Arabic Manim pipeline (zero external finalize script duplication).
"""
from __future__ import annotations

import argparse
import array
import base64
import binascii
import concurrent.futures
import contextlib
import copy
import functools
import hashlib
import io
import json
import math
import os
import random
import re
import shutil
import site
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

_DEFAULT_URLLIB_URLOPEN = urllib.request.urlopen
import warnings
import wave
from collections import OrderedDict
from collections.abc import Iterator, Mapping, Sequence
from fractions import Fraction
from pathlib import Path

try:
    import numpy as _np
except ImportError:  # pragma: no cover
    _np = None

if __package__ in (None, ""):
    site.addsitedir(str(Path(__file__).resolve().parent.parent))

from components.tokens import SFX_PRESETS as SFX_PRESETS
from pipeline import align as align_mod
from pipeline import captions as cap_mod
from pipeline import localization_and_publish as _lap
from pipeline import qc_core as _qc_core
from pipeline.common import (
    DEFAULT_PACKAGE_TIMEOUT,
    DUBBING_SFX_GAIN_BOUNDS_DB,
    EXPORT_PROFILE_ALIASES,
    FFMPEG_LOCAL_PROTOCOL_WHITELIST,
    TTML_1_0_NAMESPACE,
    TTML_1_0_VERSION,
    WCAG_BG_HEADROOM_DB,
    parse_loudnorm_json_stderr,
    atomic_temp_output,
    atomic_write_bytes,
    atomic_write_json,
    safe_ffmpeg_io_path,
    unique_temp_path,
    bootstrap_cli_package as _bootstrap_cli_package,
    ffmpeg_has_feature,
    ffprobe_json,
    ffprobe_typed,
    probe_media,
    read_json_file,
    require_online,
    resolve_export_profile_name,
    run as _run_cmd,
    run_subprocess,
    sha256_file,
)

_bootstrap_cli_package(__package__, __file__)
from pipeline.episode import (
    BUILD_DIR,
    DEFAULT_DUBBING_STEMS_DIR,
    DEFAULT_EPISODE_SLUG,
    DEFAULT_FFPROBE_TIMEOUT,
    DEFAULT_MASTERING_FFMPEG_TIMEOUT as DEFAULT_FFMPEG_TIMEOUT,
    DELIVER_DIR,
    DIST_DIR as DIST_DIR,
    EXPORT_PROFILES,
    REPO_ROOT,
    SCRIPT_PATH,
    resolve_episode_dist_dir,
    resolve_episode_script_path,
)

PIPELINE_PACKAGE_SCRIPT = REPO_ROOT / "pipeline" / "package_delivery.py"
SFX_DIR = REPO_ROOT / "assets" / "sfx"

# Strict institutional Arabic font (never falls back to system sans-serif/DejaVu)
AR_FONT = "Noto Kufi Arabic"

# Explicit subprocess timeout defaults (seconds) — prevents hung FFmpeg/ffprobe stalls
DEFAULT_FINALIZE_TIMEOUT = 1800

# Supported lossless / mezzanine intermediate codecs to avoid double lossy H.264 re-encoding
MEZZANINE_CODECS = ("ffv1", "prores", "h264_lossless")

# Gain bounds for SFX and music beds
MIN_GAIN_DB = -60.0
MAX_GAIN_DB = 24.0
_SOXR_FALLBACK_WARNED = False
_UNSET_BASE_DIR: object = object()


def is_riff_wav_file(path: Path) -> bool:
    """Return True when ``path`` is an existing RIFF/WAVE file (never raw headerless PCM)."""
    if not path.is_file():
        return path.suffix.lower() == ".wav"
    try:
        with open(path, "rb") as fh:
            hdr = fh.read(12)
        return len(hdr) >= 12 and hdr[:4] == b"RIFF" and hdr[8:12] == b"WAVE"
    except OSError:
        return False


_CONTAINER_AUDIO_SUFFIXES = frozenset({".wav", ".m4a", ".mp4", ".flac", ".aac", ".mp3", ".ogg", ".opus", ".webm", ".mkv", ".mov"})


def _is_raw_pcm_input(path: str | Path, *, voice_pcm: bool = False) -> bool:
    """Unified raw-PCM detector shared across mastering, mixing, MLA, and profile export.

    Returns True when ``path`` should be ingested as raw headerless 24 kHz 16-bit mono
    PCM (``s16le``): honors ``voice_pcm=True`` (including ``.wav``-named raw PCM files),
    recognizes ``.pcm``/``.raw`` suffixes, and never misclassifies valid RIFF/WAVE files.
    """
    p = Path(path)
    if p.is_file() and is_riff_wav_file(p):
        return False
    if bool(voice_pcm) or p.suffix.lower() in {".pcm", ".raw"}:
        return True
    if p.is_file() and p.suffix.lower() not in _CONTAINER_AUDIO_SUFFIXES:
        return True
    return False


def _raw_pcm_ffmpeg_input_args() -> list[str]:
    """Return explicit FFmpeg input demuxer flags for raw Gemini 3.8 Flash TTS 24 kHz mono PCM."""
    return [
        "-f", "s16le",
        "-ar", str(int(GEMINI_TTS_AUDIO_SPEC["ingest_sample_rate_hz"])),
        "-ac", str(int(GEMINI_TTS_AUDIO_SPEC["ingest_channels"])),
    ]


def _ffmpeg_base_cmd(
    *,
    loglevel: str | None = "error",
    vn: bool = False,
    overwrite: bool = True,
    hide_banner: bool = True,
) -> list[str]:
    """Return a canonical FFmpeg command prefix with consistent banner/loglevel/overwrite flags."""
    cmd = ["ffmpeg"]
    if hide_banner:
        cmd.append("-hide_banner")
    if loglevel is not None:
        cmd.extend(["-v", loglevel])
    if overwrite:
        cmd.append("-y")
    if vn:
        cmd.append("-vn")
    return cmd


def _ffmpeg_local_input(path: str | Path, *, pre_args: Sequence[str] = ()) -> list[str]:
    """Return hardened local-file FFmpeg input flags with strict protocol whitelist."""
    return ["-protocol_whitelist", FFMPEG_LOCAL_PROTOCOL_WHITELIST, *pre_args, "-i", str(path)]


def _am_parse_positive_duration(value: object, *, label: str = "duration") -> float:
    """Validate that a duration argument is a finite positive real number (rejecting booleans)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"Invalid {label}: {value!r}")
    dur = float(value)
    if not math.isfinite(dur) or dur <= 0.0:
        raise ValueError(f"{label} must be finite and > 0, got {value!r}")
    return dur


_MEZZANINE_CODEC_ARGS: dict[str, tuple[str, ...]] = {
    "ffv1": ("-c:v", "ffv1", "-level", "3", "-g", "1", "-pix_fmt", "yuv422p10le"),
    "prores": ("-c:v", "prores_ks", "-profile:v", "3", "-vendor", "apl0", "-pix_fmt", "yuv422p10le"),
    "h264_lossless": ("-c:v", "libx264", "-crf", "0", "-preset", "ultrafast", "-pix_fmt", "yuv420p"),
}

# 48 kHz 24-bit stereo WAV dubbing stem contract (videos/iraq-digital-govt/localization_manifest.json)
DUBBING_STEM_SAMPLE_RATE = 48000
DUBBING_STEM_BIT_DEPTH = 24
DUBBING_STEM_CHANNELS = 2
DUBBING_STEM_CODEC = "pcm_s24le"
# WCAG 2.2 SC 1.4.7 / G56 headroom (WCAG_BG_HEADROOM_DB & DUBBING_SFX_GAIN_BOUNDS_DB imported from pipeline.common)
# Extra attenuation per stem when combining music + SFX so their sum stays <= -20 dB (not -17 dB)
WCAG_COMBINED_STEM_OFFSET_DB = -3.5
WCAG_BG_LIMITER_FILTER = "alimiter=limit=0.1:attack=5:release=50:level=disabled"
_ALIMITER_MIN_LIMIT = 0.0625
_ALIMITER_MIN_DB = 20.0 * math.log10(_ALIMITER_MIN_LIMIT)  # ~= -24.0824 dBFS
DUBBING_ME_DUCKING_HEADROOM_DB = WCAG_BG_HEADROOM_DB


def _build_safe_bg_limiter_filter(ceiling_db: float) -> str:
    """Build a crash-free FFmpeg background-bus limiter filter keeping ``alimiter`` ``limit`` in ``[0.0625, 1.0]``.

    When ``ceiling_db < -24.08 dB`` (FFmpeg ``alimiter`` lower bound ``0.0625``), applies
    excess attenuation via a ``volume`` stage after ``alimiter=limit=0.0625``.
    """
    val = float(ceiling_db)
    if not math.isfinite(val):
        raise ValueError(f"ceiling_db must be finite, got {ceiling_db!r}")
    eff_db = min(0.0, val)
    if eff_db < _ALIMITER_MIN_DB:
        excess_db = eff_db - _ALIMITER_MIN_DB
        return (
            f"alimiter=limit={_ALIMITER_MIN_LIMIT:.4f}:attack=5:release=50:level=disabled,"
            f"volume={excess_db:.2f}dB"
        )
    bg_limit_lin = max(_ALIMITER_MIN_LIMIT, min(1.0, 10.0 ** (eff_db / 20.0)))
    return f"alimiter=limit={bg_limit_lin:.4f}:attack=5:release=50:level=disabled"
# Canonical Arabic caption CPS limit matching pipeline/qc_local.py (MAX_CAPTION_CPS = 17.0)
CANONICAL_AR_MAX_CPS = 17.0
# Canonical -1.0 dBFS peak limiter (10^(-1/20) ~= 0.8913)
PEAK_LIMITER_FILTER = "alimiter=limit=0.8913:attack=5:release=50:level=disabled"
# Pre-mix safety limiter (-3.0 dBFS, 10^(-3/20) ~= 0.7079) keeping voice peaks below -2.8 dBTP before loudnorm
PREMIX_SAFETY_LIMITER_FILTER = "alimiter=limit=0.7079:attack=5:release=50:level=disabled"
# Lossy AAC-LC delivery true-peak headroom (-1.5 dBTP, 10^(-1.5/20) ~= 0.8414) to prevent inter-sample overshoot
AAC_TRUE_PEAK_HEADROOM_DB = -1.5
AAC_PEAK_LIMITER_FILTER = "alimiter=limit=0.8414:attack=5:release=50:level=disabled"
# Uncompressed 48 kHz PCM true-peak headroom (-1.2 dBTP in loudnorm + -1.1 dBFS, 10^(-1.1/20) ~= 0.8810 post-resample)
PCM_TRUE_PEAK_HEADROOM_DB = -1.2
PCM_PEAK_LIMITER_FILTER = "alimiter=limit=0.8810:attack=5:release=50:level=disabled"


def _effective_true_peak_dbtp(true_peak_dbtp: float, *, aac_headroom: bool) -> float:
    """Return effective loudnorm true-peak ceiling (`-1.5 dBTP` for AAC-LC, `-1.2 dBTP` for PCM)."""
    tp = float(true_peak_dbtp)
    ceiling = AAC_TRUE_PEAK_HEADROOM_DB if aac_headroom else PCM_TRUE_PEAK_HEADROOM_DB
    return min(tp, ceiling)


def _post_resample_peak_limiter(*, aac_headroom: bool) -> str:
    """Return post-resample peak limiter (`-1.5 dBFS` for AAC-LC, `-1.1 dBFS` for PCM)."""
    return AAC_PEAK_LIMITER_FILTER if aac_headroom else PCM_PEAK_LIMITER_FILTER


def _profile_uses_aac_headroom(spec: Mapping[str, object]) -> bool:
    """Return True when an export profile encodes audio with lossy AAC-LC."""
    return str(spec.get("audio_codec") or "").strip().lower() == "aac"
DEFAULT_TENSION_SWELL_DB = 2.5
DEFAULT_TENSION_RISER_LEAD_S = 1.0
DEFAULT_TENSION_SEGMENTS_PER_STAGE = 20
MAX_INLINE_FILTER_COMPLEX_CHARS = 16384
# Minimum duration (s) for EBU R128 400 ms momentary loudness window & 3.0 s short-term stem window
MIN_LOUDNORM_DURATION_S = 0.4
LOUDNORM_SHORT_CLIP_PAD_S = 0.45
MIN_LOUDNORM_STEM_DURATION_S = 3.0
LOUDNORM_SHORT_STEM_PAD_S = 3.1
DUBBING_STEM_FILENAMES = {
    "dialogue_ar_iq": "dialogue_ar_iq.wav",
    "sfx_bus_48khz": "sfx_bus_48khz.wav",
    "me_stem_48khz": "me_stem_48khz.wav",
    "dub_en_guide": "dub_en_guide_48khz.wav",
}

_KNOWN_SFX_FILENAMES = frozenset(cfg["file"] for cfg in SFX_PRESETS.values())

TENSION_SFX_PRESETS = frozenset({
    "riser",
    "loop_bridge_riser",
    "tension_swell",
    "tension_riser",
    "alert",
    "stinger",
    "payoff_stinger",
    "sub_drop",
})
_TENSION_RISER_PRESETS = frozenset({"riser", "loop_bridge_riser", "tension_swell", "tension_riser"})
_TENSION_IMPACT_PRESETS = frozenset({"alert", "stinger", "payoff_stinger", "hero_pop", "sub_drop"})

_PRESET_SYNTH_ALIASES = {
    "whoosh": "transition",
    "whoosh_soft": "transition",
    "pop": "hero_pop",
    "pop_subtle": "hero_pop",
    "tick": "counter_tick",
    "tick_clean": "counter_tick",
    "chime": "alert",
    "chime_low": "alert",
    "stinger_subtle": "stinger",
    "riser_swell": "riser",
    "bridge_riser": "loop_bridge_riser",
    "loop_riser": "loop_bridge_riser",
    "swell": "tension_swell",
    "tension": "tension_swell",
    "tension_rise": "tension_riser",
    "payoff": "payoff_stinger",
    "seamless_return": "loop_seamless_return",
    "loop_return": "loop_seamless_return",
    "loop_return_chime": "loop_seamless_return",
    "subdrop": "sub_drop",
    "bass_drop": "sub_drop",
}

LOUDNESS_TARGETS = {"youtube": {"lufs": -14.0, "tp": -1.0}, "ebu": {"lufs": -23.0, "tp": -1.0}, "atsc": {"lufs": -24.0, "tp": -2.0}}

# BT.709 explicit color metadata flags for SDR delivery and mezzanine outputs
BT709_COLOR_FLAGS = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]

# Canonical SDR ITU-R BT.709 delivery & audio constants
BT709_STANDARD = "ITU-R BT.709"
YOUTUBE_VERIFIED_AUDIO_CODECS: tuple[str, ...] = ("AAC-LC", "Opus", "Eclipsa Audio (AOMedia IAMF)")
# Eclipsa Audio / AOMedia IAMF (spatial-only 3D audio; stereo social masters stay on AAC-LC 48 kHz)
ECLIPSA_AUDIO_STANDARD = "AOMedia IAMF v1.0.0 / v1.1.0"
PLATFORM_DELIVERY_AUDIO_CODEC = "AAC-LC"

# Explicitly excluded cinema/broadcast standards (unsuitable for direct MP4 social delivery):
# - SMPTE ST 2067-204 (IMF): cinema/broadcast MXF interchange package
# - ITU-R BS.2076-3 (ADM): object-based 3D audio metadata
EXCLUDED_DELIVERY_STANDARDS: dict[str, str] = {
    "SMPTE ST 2067-204": "Excluded (IMF cinema/broadcast MXF package; unsuitable for direct MP4 social delivery)",
    "ITU-R BS.2076-3": "Excluded (ADM object-based 3D audio metadata; keep 48 kHz 24-bit PCM M&E stems + AAC-LC 48 kHz)",
}

# Canonical optimal SDR BT.709, perceptual QC, WCAG 3.0 + 2.2 AA contrast/safe-zone, audio & caption stack
OPTIMAL_MASTERING_STACK: dict[str, object] = {
    "youtube_8k60": {
        "color_standard": BT709_STANDARD,
        "primaries": "bt709",
        "color_space": "bt709",
        "transfer": "bt709",
        "color_range": "tv",
        "pix_fmt": "yuv420p",
        "bit_depth": 8,
        "preferred_codecs": ("hevc",),
        "upload_codec": "hevc",
        "upload_encoder": "libx265",
        "codec": "hevc",
        "codec_hevc": "libx265",
        "video_tag": "hvc1",
        "optional_mezzanine_codec": "prores_ks (Apple ProRes 422 HQ)",
        "profile": "Main",
        "level": "6.2",
        "bitrate_mbps_range": (80, 120),
        "perceptual_qc": "VMAF / XPSNR (gracefully optional when libvmaf unavailable)",
    },
    "facebook_1080p60": {
        "color_standard": BT709_STANDARD,
        "primaries": "bt709",
        "color_space": "bt709",
        "transfer": "bt709",
        "pix_fmt": "yuv420p",
        "bit_depth": 8,
        "color_range": "tv",
        "upload_codec": "h264",
        "upload_encoder": "libx264",
        "codec": "h264",
        "video_tag": "avc1",
        "accepted_secondary_codecs": (),
        "profile": "High",
        "level": "4.2",
        "bitrate_mbps_range": (10, 12),
    },
    "images": {
        "clips_format": "PNG",
        "thumbnails_format": "PNG",
        "experimental_formats": ("JXL", "AVIF"),
        "experimental_jxl_encoder": "cjxl / libjxl",
        "experimental_avif_encoder": "avifenc / libaom-av1",
        "lossless_policy": "Strictly keep lossless PNG for clips/ and thumbnails/",
        "youtube_thumbnail_size": (3840, 2160),
        "facebook_thumbnail_size": (1920, 1080),
        "perceptual_qc": "SSIMULACRA2 (with FFmpeg SSIM perceptual fallback)",
    },
    "contrast_and_safe_zones": {
        "wcag_2_2_aa_min_ratio": 4.5,
        "wcag_3_0_working_draft": True,
        "apca_fluent_body_min_lc": 75.0,
        "apca_body_min_lc": 60.0,
        "apca_large_title_min_lc": 45.0,
        "visual_hierarchy": "Primary > Secondary",
        "safe_margin_standards": ("EBU R95", "SMPTE ST 2046-1"),
        "safe_margin_side_frac": 0.10,
        "safe_width_frac": 0.80,
    },
    "audio": {
        "loudness_standards": ("ITU-R BS.1770-6", "EBU R128"),
        "speech_to_sfx_standard": "WCAG 2.2 SC 1.4.7",
        "min_speech_to_sfx_separation_db": 20.0,
        "dubbing_stems": "48 kHz 24-bit PCM (pcm_s24le)",
        "delivery_codec": "AAC-LC 48 kHz",
        "delivery_bitrate": "384k",
        "platform_delivery_fallback": "AAC-LC 48 kHz",
        "youtube_verified_codecs": YOUTUBE_VERIFIED_AUDIO_CODECS,
        "eclipsa_audio_standard": ECLIPSA_AUDIO_STANDARD,
        "loudness_lufs": -14.0,
        "true_peak_dbtp": -1.0,
    },
    "captions": {
        "formats": ("SRT", "WebVTT", TTML_1_0_VERSION),
        "bidi_isolates": ("RLM", "RLI", "LRI", "PDI"),
        "ttml_ready": True,
        "ttml_version": TTML_1_0_VERSION,
        "ttml_namespace": TTML_1_0_NAMESPACE,
    },
    "excluded_standards": tuple(EXCLUDED_DELIVERY_STANDARDS.keys()),
}


def _color_flags_for_spec(spec: Mapping[str, object] | None = None) -> list[str]:
    """Return explicit FFmpeg SDR ITU-R BT.709 limited-range output color metadata flags."""
    del spec
    return list(BT709_COLOR_FLAGS)


# Optimal Gemini 3.8 Flash TTS audio ingest, resampling, broadcast voice clarity,
# two-pass EBU R128 loudness normalization, and AAC-LC delivery specification.
GEMINI_TTS_AUDIO_SPEC: dict[str, object] = {
    "model": "gemini-3.8-flash-tts",
    "ingest_format": "pcm_s16le",
    "ingest_container": "wav",
    "ingest_sample_rate_hz": 24000,
    "ingest_bit_depth": 16,
    "ingest_channels": 1,
    "zero_lossy_intermediate": True,
    "target_sample_rate_hz": 48000,
    "target_channels": 2,
    "target_channel_layout": "stereo",
    "resampler_soxr": "aresample=48000:resampler=soxr:precision=28:dither_method=triangular",
    "resampler_fallback": "aresample=48000:filter_size=256",
    "highpass_hz": 80,
    "highpass_filter": "highpass=f=80",
    "eq_deharsh_filter": "equalizer=f=3200:t=q:w=1.4:g=-1.5",
    "eq_presence_filter": "equalizer=f=5200:t=q:w=1.2:g=1.2",
    "deesser_filter": "deesser=i=0.4:m=0.5:f=0.5:s=o",
    "compressor_filter": "acompressor=threshold=-18dB:ratio=2.5:attack=10:release=120:makeup=1.5",
    "limiter_filter": PEAK_LIMITER_FILTER,
    "loudness_standard": "youtube",
    "loudness_lufs": -14.0,
    "true_peak_dbtp": -1.0,
    "loudness_lra": 11.0,
    "two_pass_loudnorm": True,
    "delivery_codec": "aac",
    "delivery_profile": "aac_low",
    "delivery_sample_rate_hz": 48000,
    "delivery_channels": 2,
    "delivery_bitrates": {"youtube-8k60": "384k", "facebook-1080p60": "256k"},
}


# Standalone YouTube Studio Multi-Language Audio (MLA) delivery specification:
# two-pass EBU R128 loudness normalization (-14.0 LUFS / -1.0 dBTP) + AAC-LC 48 kHz stereo.
MLA_AUDIO_SPEC: dict[str, object] = {
    "codec": "aac",
    "audio_profile": "aac_low",
    "sample_rate": DUBBING_STEM_SAMPLE_RATE,
    "channels": DUBBING_STEM_CHANNELS,
    "audio_bitrate": "256k",
    "loudness_standard": "youtube",
    "loudness_lufs": -14.0,
    "true_peak_dbtp": -1.0,
    "loudness_lra": 11.0,
    "two_pass_loudnorm": True,
}

_ISO639_1_TO_2: dict[str, str] = {
    "ar": "ara",
    "de": "deu",
    "en": "eng",
    "es": "spa",
    "fa": "fas",
    "fr": "fra",
    "hi": "hin",
    "id": "ind",
    "it": "ita",
    "ja": "jpn",
    "ko": "kor",
    "ku": "kur",
    "pt": "por",
    "ru": "rus",
    "tr": "tur",
    "ur": "urd",
    "zh": "zho",
}
_MLA_LANG_RE = re.compile(r"^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,4})?$")

def _normalize_preset_key(preset_name: str, file_hint: str | None = None) -> str:
    key = str(preset_name or "").strip().lower()
    if key in SFX_PRESETS:
        return key
    if key in _PRESET_SYNTH_ALIASES:
        return _PRESET_SYNTH_ALIASES[key]
    if file_hint:
        stem = Path(file_hint).stem.lower()
        if stem in SFX_PRESETS:
            return stem
        if stem in _PRESET_SYNTH_ALIASES:
            return _PRESET_SYNTH_ALIASES[stem]
        for token, target in (
            ("loop_bridge", "loop_bridge_riser"),
            ("bridge_riser", "loop_bridge_riser"),
            ("tension_riser", "tension_riser"),
            ("payoff_stinger", "payoff_stinger"),
            ("payoff", "payoff_stinger"),
            ("tension", "tension_swell"),
            ("riser", "riser"),
            ("swell", "tension_swell"),
            ("seamless_return", "loop_seamless_return"),
            ("loop_return", "loop_seamless_return"),
            ("sub_drop", "sub_drop"),
            ("subdrop", "sub_drop"),
            ("bass_drop", "sub_drop"),
            ("whoosh", "transition"),
            ("transition", "transition"),
            ("pop", "hero_pop"),
            ("tick", "counter_tick"),
            ("chime", "alert"),
            ("alert", "alert"),
            ("stinger", "stinger"),
        ):
            if token in stem:
                return target
    return "transition"


_LCG_BLOCK_SIZE = 256
_LCG_BLOCK_TABLES: tuple | None = None


def _get_lcg_block_tables():
    global _LCG_BLOCK_TABLES
    if _LCG_BLOCK_TABLES is None:
        a_step = 1664525
        c_step = 1013904223
        mask = 0xFFFFFFFF
        a_pows = _np.empty(_LCG_BLOCK_SIZE, dtype=_np.uint64)
        c_pows = _np.empty(_LCG_BLOCK_SIZE, dtype=_np.uint64)
        a_cur = 1
        c_cur = 0
        for j in range(_LCG_BLOCK_SIZE):
            a_cur = (a_cur * a_step) & mask
            c_cur = (c_cur * a_step + c_step) & mask
            a_pows[j] = a_cur
            c_pows[j] = c_cur
        _LCG_BLOCK_TABLES = (a_pows, c_pows, int(a_pows[-1]), int(c_pows[-1]))
    return _LCG_BLOCK_TABLES


def _lcg_white_noise_np(n: int, seed: int):
    """Bit-exact block-vectorized LCG white noise in [-1.0, 1.0)."""
    if n <= 0:
        return _np.empty(0, dtype=_np.float64)
    a_pows, c_pows, a_blk, c_blk = _get_lcg_block_tables()
    mask = 0xFFFFFFFF
    num_blocks = (n + _LCG_BLOCK_SIZE - 1) // _LCG_BLOCK_SIZE
    seeds = _np.empty(num_blocks, dtype=_np.uint64)
    st = seed & mask
    for b in range(num_blocks):
        seeds[b] = st
        st = (st * a_blk + c_blk) & mask
    states = (seeds[:, None] * a_pows[None, :] + c_pows[None, :]) & _np.uint64(mask)
    return (states.ravel()[:n].astype(_np.float64) / 2147483648.0) - 1.0


def _tv_lowpass_np(white, cutoff):
    """256-sample block-vectorized time-varying single-pole low-pass filter:
    lp[i] = (1 - cutoff[i]) * lp[i - 1] + cutoff[i] * white[i], lp[-1] = 0.0."""
    n = white.size
    if n == 0:
        return _np.empty(0, dtype=_np.float64)
    block = _LCG_BLOCK_SIZE
    pad = (-n) % block
    if pad:
        alpha = _np.concatenate((1.0 - cutoff, _np.ones(pad, dtype=_np.float64)))
        x = _np.concatenate((cutoff * white, _np.zeros(pad, dtype=_np.float64)))
    else:
        alpha = 1.0 - cutoff
        x = cutoff * white

    num_blocks = alpha.size // block
    alpha_2d = alpha.reshape(num_blocks, block)
    x_2d = x.reshape(num_blocks, block)

    p_2d = _np.cumprod(alpha_2d, axis=1)
    y_zero = p_2d * _np.cumsum(x_2d / p_2d, axis=1)

    if num_blocks > 1:
        p_end = p_2d[:, -1]
        y_end = y_zero[:, -1]
        y_prev = _np.empty(num_blocks, dtype=_np.float64)
        carry = 0.0
        for b in range(num_blocks):
            y_prev[b] = carry
            carry = p_end[b] * carry + y_end[b]
        y_2d = y_zero + p_2d * y_prev[:, None]
    else:
        y_2d = y_zero
    return y_2d.ravel()[:n]


_AM_RISER_SPECS: dict[str, tuple] = {
    # (dur, tail_start, tail_span, env_base, env_exp, seed, cut_base, cut_scale, cut_exp, f0, f_ratio, f_exp, r2, r3, w_lp, w_tone, t_weights, mul_u_third, vib_third)
    "riser": (1.10, 0.975, 0.025, 0.08, 1.75, 0x5A6B7C8D, 0.02, 0.28, 1.5, 110.0, 2.0, 2.25, 1.5, None, 0.45, 0.55, (0.55, 0.28, 0.0), False, False),
    "loop_bridge_riser": (1.05, 0.98, 0.02, 0.10, 1.55, 0x3C4D5E6F, 0.03, 0.24, 1.4, 146.83, 440.0 / 146.83, 1.15, 1.4983, 2.0, 0.35, 0.65, (0.52, 0.30, 0.18), True, False),
    "tension_swell": (1.40, 0.97, 0.03, 0.06, 2.0, 0x7E8F9A0B, 0.015, 0.16, 1.6, 65.41, 2.0, 1.0, 1.4983, 2.0, 0.32, 0.68, (0.50, 0.30, 0.20), False, True),
    "tension_riser": (1.25, 0.975, 0.025, 0.07, 1.85, 0x9B8C7D6E, 0.02, 0.22, 1.55, 73.42, 2.0, 1.5, 1.4983, 2.0, 0.38, 0.62, (0.48, 0.32, 0.20), True, False),
}


def _synthesize_riser_or_swell_np(preset_key: str, sr: int, two_pi: float):
    """Synthesize riser and tension-swell SFX presets using vectorized NumPy."""
    (
        dur, tail_s, tail_w, env_b, env_e, seed, cut_b, cut_s, cut_e,
        f0, f_ratio, f_exp, r2, r3, w_lp, w_tone, (w1, w2, w3), mul_u3, vib3,
    ) = _AM_RISER_SPECS.get(preset_key, _AM_RISER_SPECS["tension_riser"])
    n = int(sr * dur)
    u = _np.arange(n, dtype=_np.float64) / max(1, n - 1)
    tail = _np.where(u > tail_s, _np.minimum(1.0, (1.0 - u) / tail_w), 1.0)
    env = (env_b + (1.0 - env_b) * (u * u if env_e == 2.0 else _np.power(u, env_e))) * tail
    lp = _tv_lowpass_np(_lcg_white_noise_np(n, seed), cut_b + cut_s * _np.power(u, cut_e))
    f_pow = _np.power(u, f_exp) if preset_key == "loop_bridge_riser" else (f_exp * u)
    f1 = f0 * _np.power(f_ratio, f_pow)
    tone = w1 * _np.sin(_np.cumsum(two_pi * f1 / sr)) + w2 * _np.sin(_np.cumsum(two_pi * (f1 * r2) / sr))
    if r3 is not None:
        f3 = f1 * r3 + (1.5 * _np.sin(two_pi * 3.0 * u) if vib3 else 0.0)
        p3 = w3 * _np.sin(_np.cumsum(two_pi * f3 / sr))
        tone = tone + (p3 * u if mul_u3 else p3)
    return (w_lp * lp + w_tone * tone) * env


def _am_harmonic_note(t, two_pi: float, offset: float, attack: float, decay: float, f0: float, a1: float, a2: float):
    dt = _np.maximum(0.0, t - offset) if offset else t
    env = _np.minimum(1.0, dt / attack) * _np.exp(-dt * decay)
    if offset:
        env = _np.where(t >= offset, env, 0.0)
    return (a1 * _np.sin(two_pi * f0 * dt) + a2 * _np.sin(two_pi * (2.0 * f0) * dt)) * env


def _synthesize_accent_or_stinger_np(preset_key: str, sr: int, two_pi: float):
    """Synthesize payoff, return-chime, sub-drop, and stinger presets using NumPy."""
    if preset_key == "payoff_stinger":
        t = _np.arange(int(sr * 0.78), dtype=_np.float64) / sr
        return (
            _am_harmonic_note(t, two_pi, 0.0, 0.008, 6.0, 293.66, 0.48, 0.18)
            + _am_harmonic_note(t, two_pi, 0.09, 0.008, 5.2, 440.0, 0.50, 0.18)
            + _am_harmonic_note(t, two_pi, 0.18, 0.010, 4.5, 587.33, 0.56, 0.20)
        )

    if preset_key == "loop_seamless_return":
        t = _np.arange(int(sr * 0.28), dtype=_np.float64) / sr
        env = _np.minimum(1.0, t / 0.008) * _np.exp(-t * 11.0)
        return (0.62 * _np.sin(two_pi * 440.0 * t) + 0.30 * _np.sin(two_pi * 659.25 * t) * _np.exp(-t * 4.0)) * env

    if preset_key == "sub_drop":
        t = _np.arange(int(sr * 0.65), dtype=_np.float64) / sr
        env = _np.minimum(1.0, t / 0.005) * _np.exp(-t * 5.2)
        phase = _np.cumsum(two_pi * (38.0 + 97.0 * _np.exp(-t * 14.0)) / sr)
        return (0.82 * _np.tanh(1.4 * _np.sin(phase)) + 0.22 * _np.sin(2.0 * phase) * _np.exp(-t * 18.0)) * env

    # "stinger" — refined 2-note institutional documentary accent (D4 -> A4)
    t = _np.arange(int(sr * 0.65), dtype=_np.float64) / sr
    return (
        _am_harmonic_note(t, two_pi, 0.0, 0.01, 7.0, 293.66, 0.55, 0.20)
        + _am_harmonic_note(t, two_pi, 0.12, 0.01, 5.5, 440.0, 0.60, 0.22)
    )


def _synthesize_mono_array(preset_key: str, sample_rate: int = 48000):
    """Vectorized NumPy implementation of institutional SFX synthesis returning float64 array."""
    sr = int(sample_rate)
    if sr <= 0:
        raise ValueError(f"sample_rate must be positive, got {sample_rate!r}")
    two_pi = 2.0 * math.pi

    if preset_key == "transition":
        n = int(sr * 0.36)
        idx = _np.arange(n, dtype=_np.float64)
        t = idx / sr
        u = idx / max(1, n - 1)
        sin_pi_u = _np.sin(math.pi * u)
        env = _np.power(_np.maximum(0.0, sin_pi_u), 1.5)
        white = _lcg_white_noise_np(n, 0x1A2B3C4D)
        cutoff = 0.04 + 0.14 * sin_pi_u
        lp = _tv_lowpass_np(white, cutoff)
        freq = 120.0 + 180.0 * sin_pi_u
        body = 0.28 * _np.sin(two_pi * freq * t)
        return (0.72 * lp + body) * env

    if preset_key == "hero_pop":
        n = int(sr * 0.18)
        t = _np.arange(n, dtype=_np.float64) / sr
        env = _np.minimum(1.0, t / 0.004) * _np.exp(-t * 26.0)
        f0 = 175.0 + 85.0 * _np.exp(-t * 45.0)
        sig = (
            0.70 * _np.sin(two_pi * f0 * t)
            + 0.25 * _np.sin(two_pi * (f0 * 2.0) * t) * _np.exp(-t * 35.0)
            + 0.10 * _np.sin(two_pi * (f0 * 3.0) * t) * _np.exp(-t * 50.0)
        )
        return sig * env

    if preset_key == "counter_tick":
        n = int(sr * 0.045)
        t = _np.arange(n, dtype=_np.float64) / sr
        env = _np.minimum(1.0, t / 0.0015) * _np.exp(-t * 115.0)
        sig = (
            0.65 * _np.sin(two_pi * 1650.0 * t)
            + 0.35 * _np.sin(two_pi * 3300.0 * t)
        )
        return sig * env

    if preset_key == "alert":
        n = int(sr * 0.55)
        t = _np.arange(n, dtype=_np.float64) / sr
        env = _np.minimum(1.0, t / 0.008) * _np.exp(-t * 6.5)
        sig = (
            0.62 * _np.sin(two_pi * 329.63 * t)
            + 0.28 * _np.sin(two_pi * 493.88 * t) * _np.exp(-t * 2.0)
            + 0.12 * _np.sin(two_pi * 659.25 * t) * _np.exp(-t * 5.0)
        )
        return sig * env

    if preset_key in ("riser", "loop_bridge_riser", "tension_swell", "tension_riser"):
        return _synthesize_riser_or_swell_np(preset_key, sr, two_pi)
    return _synthesize_accent_or_stinger_np(preset_key, sr, two_pi)


def _synthesize_mono_samples_stdlib(preset_key: str, sample_rate: int = 48000) -> list[float]:
    """Compact stdlib fallback for SFX synthesis when NumPy is unavailable."""
    sr = int(sample_rate)
    if sr <= 0:
        raise ValueError(f"sample_rate must be positive, got {sample_rate!r}")
    dur = 0.36 if preset_key == "transition" else 0.28
    n = int(sr * dur)
    f0 = 180.0 if preset_key == "transition" else 440.0
    two_pi = 2.0 * math.pi
    return [
        math.sin(two_pi * f0 * (i / sr)) * min(1.0, (i / sr) / 0.008) * math.exp(-(i / sr) * 8.0)
        for i in range(n)
    ]


def synthesize_sfx_wav(preset_name: str, out_path: str | Path,
                       sample_rate: int = 48000, channels: int = 2,
                       peak_dbfs: float = -3.0) -> Path:
    """Synthesize a valid 16-bit PCM WAV institutional SFX asset with bulk PCM packing."""
    if channels not in (1, 2):
        raise ValueError(f"channels must be 1 or 2, got {channels!r}")
    sr = int(sample_rate)
    if sr <= 0:
        raise ValueError(f"sample_rate must be positive, got {sample_rate!r}")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    preset_key = _normalize_preset_key(preset_name, file_hint=out_path.name)
    target_amp = 10.0 ** (float(peak_dbfs) / 20.0)

    if _np is not None:
        mono_arr = _synthesize_mono_array(preset_key, sample_rate=sr)
        fade_n = min(max(1, int(sr * 0.002)), mono_arr.size // 4)
        if fade_n > 0:
            ramp = _np.arange(fade_n, dtype=_np.float64) / fade_n
            mono_arr[:fade_n] *= ramp
            mono_arr[-fade_n:] *= ramp[::-1]
        max_abs = float(_np.max(_np.abs(mono_arr))) if mono_arr.size else 1.0
        scale = (target_amp / max_abs) if max_abs > 1e-9 else 0.0
        pcm_mono = _np.clip(_np.rint(mono_arr * (scale * 32767.0)), -32767.0, 32767.0).astype("<i2")
        pcm = _np.repeat(pcm_mono, 2) if channels == 2 else pcm_mono
        raw_bytes = pcm.tobytes()
    else:
        mono = _synthesize_mono_samples_stdlib(preset_key, sample_rate=sr)
        fade_n = min(max(1, int(sr * 0.002)), len(mono) // 4)
        for i in range(fade_n):
            g = i / fade_n
            mono[i] *= g
            mono[-(i + 1)] *= g
        max_abs = max((abs(x) for x in mono), default=1.0)
        scale = (target_amp / max_abs) if max_abs > 1e-9 else 0.0
        scale_int16 = scale * 32767.0
        vals = [max(-32767, min(32767, int(round(s * scale_int16)))) for s in mono]
        if channels == 2:
            mono_arr_std = array.array("h", vals)
            pcm_arr = array.array("h", [0]) * (len(vals) * 2)
            pcm_arr[0::2] = mono_arr_std
            pcm_arr[1::2] = mono_arr_std
        else:
            pcm_arr = array.array("h", vals)
        if sys.byteorder != "little":
            pcm_arr.byteswap()
        raw_bytes = pcm_arr.tobytes()

    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)  # 16-bit signed PCM
        wf.setframerate(sr)
        wf.writeframes(raw_bytes)

    return out_path


def ensure_sfx_asset(sfx_path: str | Path, preset_name: str = "transition",
                     sample_rate: int = 48000) -> Path:
    """Ensure an SFX WAV file exists on disk, synthesizing it on demand if missing/empty."""
    path = Path(sfx_path)
    if path.is_file() and path.stat().st_size > 44:
        return path
    return synthesize_sfx_wav(preset_name, path, sample_rate=sample_rate)


def ensure_all_sfx_assets(sfx_dir: str | Path = SFX_DIR,
                          sample_rate: int = 48000) -> dict[str, Path]:
    """Ensure every institutional SFX preset in `SFX_PRESETS` exists in `sfx_dir`."""
    sfx_dir = Path(sfx_dir)
    sfx_dir.mkdir(parents=True, exist_ok=True)
    resolved: dict[str, Path] = {}
    for preset_name, cfg in SFX_PRESETS.items():
        resolved[preset_name] = ensure_sfx_asset(sfx_dir / cfg["file"], preset_name=preset_name, sample_rate=sample_rate)
    return resolved


# ---------------------------------------------------------------------------
# Voiceover Alignment & Chapter SFX Timeline Mapping
# ---------------------------------------------------------------------------

def _validate_gain_db(value: float, label: str = "gain_db") -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"Invalid {label}: expected finite number, got {value!r}")
    val = float(value)
    if not math.isfinite(val) or val < MIN_GAIN_DB or val > MAX_GAIN_DB:
        raise ValueError(f"Out-of-range {label}: {val} dB (allowed [{MIN_GAIN_DB}, {MAX_GAIN_DB}])")
    return val


def _validate_timestamp(value: float, label: str = "t") -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"Invalid {label}: expected finite non-negative number, got {value!r}")
    val = float(value)
    if not math.isfinite(val) or val < 0.0:
        raise ValueError(f"Invalid {label}: must be finite and >= 0, got {val!r}")
    return val


def align_voiceover_cues(words_path, script_path=SCRIPT_PATH, audio_duration=None,
                         out_ledger=BUILD_DIR / "ledger.json"):
    """Align Iraqi voiceover word timestamps (WhisperX / faster-whisper / CTC)
    to script sentences and write an absolute timing ledger JSON."""
    words = align_mod.load_words(words_path)
    if not words:
        raise ValueError(f"No timestamped words found in {words_path}")
    lines = [ln.strip() for ln in Path(script_path).read_text(encoding="utf-8").splitlines() if ln.strip()]
    sentences = [ln.split("\t")[0].strip() for ln in lines]
    dur = float(audio_duration) if audio_duration is not None else max(w["end"] for w in words)
    rows = align_mod.align(sentences, words, dur)
    ledger = {"audio_duration": round(dur, 3), "starts": [r["start"] for r in rows], "sentences": rows}
    out_ledger = Path(out_ledger)
    atomic_write_json(out_ledger, ledger)
    return ledger, out_ledger


def build_sfx_timeline(cue_events, sfx_dir=SFX_DIR, out_path=BUILD_DIR / "sfx.timeline.json",
                       require_files=False, ensure_assets=True):
    """Build a `finalize.py`-compatible timeline JSON (`{"sounds": [...]}`) from
    semantic cue events: list of `{"t": float, "preset": str}` or explicit `{"t", "file", "gain_db"}`.

    When `ensure_assets=True` (default), missing institutional SFX WAV files are
    procedurally synthesized on demand so cues are never dropped due to missing files.
    """
    sfx_dir = Path(sfx_dir)
    sounds = []
    for idx, ev in enumerate(cue_events):
        t_val = _validate_timestamp(ev["t"], label=f"cue_events[{idx}].t")
        preset_name = ev.get("preset", "transition")
        preset = SFX_PRESETS.get(preset_name, SFX_PRESETS["transition"])
        gain_db = _validate_gain_db(ev.get("gain_db", preset["gain_db"]), label=f"cue_events[{idx}].gain_db")
        rel_or_abs = ev.get("file") or preset["file"]
        sfx_path = Path(rel_or_abs) if Path(rel_or_abs).is_absolute() else (sfx_dir / rel_or_abs)

        if ensure_assets and not sfx_path.exists():
            ensure_sfx_asset(sfx_path, preset_name=preset_name)
        if require_files and not sfx_path.exists():
            raise FileNotFoundError(f"Missing SFX asset: {sfx_path}")

        entry = {"t": round(t_val, 4), "file": str(sfx_path), "gain_db": gain_db, "preset": preset_name}
        if "label" in ev:
            entry["label"] = str(ev["label"])
        if "chapter" in ev:
            entry["chapter"] = ev["chapter"]
        if "local_t" in ev:
            entry["local_t"] = round(float(ev["local_t"]), 4)
        sounds.append(entry)

    sounds.sort(key=lambda s: s["t"])
    payload = {"sounds": sounds}
    out_path = Path(out_path)
    atomic_write_json(out_path, payload)
    return payload, out_path


def compute_chapter_offsets(chapter_durations: Sequence[float],
                            xfade_dur: float = 0.45) -> tuple[list[float], float]:
    """Compute exact master timeline start offsets for concatenated chapters with crossfades.

    Matches FFmpeg `xfade` semantics:
      offset_0 = 0.0
      offset_i = offset_{i-1} + dur_{i-1} - eff_xfade_i
    where `eff_xfade_i` is clamped strictly below `min(dur_{i-1}, dur_i)` when chapters are short.
    Returns `(offsets, total_master_duration)`.
    """
    if not chapter_durations:
        return [], 0.0
    xfade = float(xfade_dur)
    if not math.isfinite(xfade) or xfade < 0.0:
        raise ValueError(f"xfade_dur must be finite and >= 0, got {xfade_dur!r}")

    durs = []
    for i, d in enumerate(chapter_durations):
        val = float(d)
        if not math.isfinite(val) or val <= 0.0:
            raise ValueError(f"chapter_durations[{i}] must be positive, got {d!r}")
        durs.append(val)

    offsets = [0.0]
    for i in range(1, len(durs)):
        eff_xfade = min(xfade, durs[i - 1] * 0.5, durs[i] * 0.5)
        next_off = max(0.0, offsets[-1] + durs[i - 1] - eff_xfade)
        offsets.append(round(next_off, 6))

    total_dur = round(offsets[-1] + durs[-1], 6)
    return offsets, total_dur


def _load_chapter_sfx_entry(ch: Mapping) -> tuple[list[dict], list[object], list[object], bool]:
    """Load raw SFX events, layout issues, late cues, and global-timestamp flag for one chapter."""
    raw_events: list[dict] = []
    layout_issues: list[object] = []
    late_cues: list[object] = []
    file_global_flag = False
    tl_path = ch.get("timeline_path")
    if tl_path is not None:
        p = Path(tl_path)
        if p.is_file():
            data = read_json_file(p)
            if isinstance(data, Mapping):
                raw_events.extend(data.get("sounds", []) or [])
                if (
                    bool(data.get("global_timestamps"))
                    or str(data.get("timestamp_mode") or "").strip().lower() == "global"
                    or bool(data.get("chapters"))
                ):
                    file_global_flag = True
                if isinstance(data.get("layout_issues"), list):
                    layout_issues.extend(data["layout_issues"])
                if isinstance(data.get("late_cues"), list):
                    late_cues.extend(data["late_cues"])
    for key in ("events", "sounds"):
        if ch.get(key):
            raw_events.extend(ch[key])
    if ch.get("layout_issues"):
        layout_issues.extend(ch["layout_issues"])
    if ch.get("late_cues"):
        late_cues.extend(ch["late_cues"])
    return raw_events, layout_issues, late_cues, file_global_flag


def _am_parse_finite_ts(val: object, label: str) -> float:
    try:
        f = float(val)  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid {label}: must be finite, got {val!r}") from exc
    if not math.isfinite(f):
        raise ValueError(f"Invalid {label}: must be finite, got {val!r}")
    return f


def _map_chapter_sfx_cue(
    ev: Mapping,
    raw_t: float,
    *,
    idx: int,
    ch_id: str,
    ch_dur: float,
    ch_off: float,
    total_dur: float,
    chapter_is_global: bool,
    sfx_dir: str | Path,
    warnings_out: list[dict] | None = None,
) -> dict:
    """Resolve one chapter SFX event to master timeline coordinates and asset path."""
    ch_lo = max(0.0, float(ch_off))
    ch_hi = min(float(total_dur), float(ch_off) + max(0.0, float(ch_dur)))

    def _clamp_coords(orig_t: float, *, is_global: bool, reason: str) -> tuple[float, float]:
        if is_global:
            c_master = min(ch_hi, max(ch_lo, orig_t))
            c_local = min(ch_dur, max(0.0, c_master - ch_off))
            delta = abs(c_master - orig_t)
        else:
            c_local = min(ch_dur, max(0.0, orig_t))
            c_master = min(ch_hi, max(ch_lo, ch_off + c_local))
            delta = abs(c_local - orig_t)
        if delta > 1e-4 and warnings_out is not None:
            warnings_out.append({
                "chapter": ch_id,
                "label": str(ev.get("label") or ev.get("preset") or ""),
                "raw_t": round(float(orig_t), 4),
                "clamped_master_t": round(float(c_master), 4),
                "clamped_local_t": round(float(c_local), 4),
                "chapter_span": [round(ch_lo, 4), round(ch_hi, 4)],
                "reason": reason,
            })
        return round(c_master, 4), c_local

    has_local, has_global = ev.get("local_t") is not None, ev.get("global_t") is not None
    ev_explicit_global = (
        bool(ev.get("is_global"))
        or bool(ev.get("global_timestamps"))
        or str(ev.get("timestamp_mode") or "").strip().lower() == "global"
    )
    if has_local and has_global:
        ev_local = _am_parse_finite_ts(ev["local_t"], f"{ch_id}.local_t")
        ev_global = _am_parse_finite_ts(ev["global_t"], f"{ch_id}.global_t")
        if (ch_lo - 1.0) <= ev_global <= (ch_hi + 1.0):
            master_t, local_t = _clamp_coords(ev_global, is_global=True, reason="global_t_boundary_clamp")
        else:
            master_t, local_t = _clamp_coords(ev_local, is_global=False, reason="local_t_boundary_clamp")
    elif has_global and (chapter_is_global or ev_explicit_global):
        master_t, local_t = _clamp_coords(_am_parse_finite_ts(ev["global_t"], f"{ch_id}.global_t"), is_global=True, reason="global_t_boundary_clamp")
    elif has_local and not (chapter_is_global or ev_explicit_global):
        master_t, local_t = _clamp_coords(_am_parse_finite_ts(ev["local_t"], f"{ch_id}.local_t"), is_global=False, reason="local_t_boundary_clamp")
    else:
        in_span = (ch_lo - 1.0) <= raw_t <= (ch_hi + 1.0)
        if chapter_is_global or ev_explicit_global or (has_local and in_span):
            master_t, local_t = _clamp_coords(raw_t, is_global=True, reason="global_cue_boundary_clamp")
        elif raw_t > ch_dur + 0.5 and idx > 0 and in_span:
            master_t, local_t = _clamp_coords(raw_t, is_global=True, reason="inferred_global_boundary_clamp")
        else:
            master_t, local_t = _clamp_coords(raw_t, is_global=False, reason="local_cue_boundary_clamp")

    preset_name = ev.get("preset", "transition")
    preset = SFX_PRESETS.get(preset_name, SFX_PRESETS["transition"])
    ev_file = ev.get("file")
    if ev_file:
        ep = Path(ev_file)
        if not ep.is_absolute():
            resolved_file = str(Path(sfx_dir) / ep)
        elif not ep.exists() and ep.name in _KNOWN_SFX_FILENAMES:
            resolved_file = str(Path(sfx_dir) / ep.name)
        else:
            resolved_file = str(ep)
    else:
        resolved_file = str(Path(sfx_dir) / preset["file"])

    mapped = {
        "t": master_t,
        "local_t": round(local_t, 4),
        "chapter": ch_id,
        "preset": preset_name,
        "file": resolved_file,
        "gain_db": _validate_gain_db(ev.get("gain_db", preset["gain_db"]), label=f"{ch_id}.gain_db"),
    }
    if "label" in ev:
        mapped["label"] = str(ev["label"])
    return mapped


def _am_infer_chapter_is_global(
    ch: Mapping,
    validated_ts: list[float],
    *,
    idx: int,
    ch_off: float,
    ch_dur: float,
    file_global_flag: bool,
) -> bool:
    explicit_global_raw = ch.get("global_timestamps")
    ts_mode_str = str(ch.get("timestamp_mode") or "").strip().lower()
    if explicit_global_raw is False or ts_mode_str == "local":
        return False
    in_global_span = bool(validated_ts) and all((ch_off - 1.0) <= t <= (ch_off + ch_dur + 1.0) for t in validated_ts)
    ts_min, ts_max = (min(validated_ts), max(validated_ts)) if validated_ts else (0.0, 0.0)
    heuristic_global = (
        idx > 0
        and ch_off > 0.0
        and in_global_span
        and (
            any(t > ch_dur + 0.5 for t in validated_ts)
            or (
                ch_off >= 2.0
                and len(validated_ts) >= 3
                and ts_min >= (ch_off - 0.5)
                and (ts_min - ch_off) <= min(5.0, ch_dur * 0.15)
                and (ts_max - ts_min) >= (ch_dur * 0.25)
            )
        )
    )
    return bool(explicit_global_raw) or file_global_flag or ts_mode_str == "global" or heuristic_global


def merge_chapter_sfx_timelines(
    chapters: Sequence[Mapping],
    xfade_dur: float = 0.45,
    sfx_dir: str | Path = SFX_DIR,
    out_path: str | Path = BUILD_DIR / "sfx.timeline.json",
    add_chapter_transitions: bool = False,
    ensure_assets: bool = True,
    dedupe_epsilon: float = 0.05,
) -> tuple[dict, Path]:
    """Offset, merge, validate, and synthesize per-chapter SFX timelines into a master timeline JSON."""
    merged_events: list[dict] = []
    merged_layout_issues: list[object] = []
    merged_late_cues: list[object] = []
    clamped_warnings: list[dict] = []
    chapter_summary: list[dict] = []
    total_dur = 0.0

    if chapters:
        durations = [float(ch["duration"]) for ch in chapters]
        offsets, total_dur = compute_chapter_offsets(durations, xfade_dur=xfade_dur)
        for idx, ch in enumerate(chapters):
            ch_id = str(ch.get("chapter_id") or f"ch{idx + 1:02d}")
            ch_dur, ch_off = durations[idx], offsets[idx]
            raw_events, ch_layout_issues, ch_late_cues, file_global_flag = _load_chapter_sfx_entry(ch)
            for target_list, items in ((merged_layout_issues, ch_layout_issues), (merged_late_cues, ch_late_cues)):
                target_list.extend(
                    {**item, "chapter": item.get("chapter", ch_id)} if isinstance(item, Mapping) else item
                    for item in items
                )
            validated_ts = [_validate_timestamp(ev["t"], label=f"{ch_id}.t") for ev in raw_events]
            chapter_is_global = _am_infer_chapter_is_global(
                ch, validated_ts, idx=idx, ch_off=ch_off, ch_dur=ch_dur, file_global_flag=file_global_flag,
            )
            for ev, raw_t in zip(raw_events, validated_ts):
                merged_events.append(
                    _map_chapter_sfx_cue(
                        ev, raw_t, idx=idx, ch_id=ch_id, ch_dur=ch_dur, ch_off=ch_off,
                        total_dur=total_dur, chapter_is_global=chapter_is_global, sfx_dir=sfx_dir,
                        warnings_out=clamped_warnings,
                    )
                )
            if add_chapter_transitions and idx > 0 and not any(
                abs(e["t"] - ch_off) <= dedupe_epsilon and e.get("preset") == "transition"
                for e in merged_events
            ):
                merged_events.append({
                    "t": round(ch_off, 4),
                    "local_t": 0.0,
                    "chapter": ch_id,
                    "preset": "transition",
                    "file": str(Path(sfx_dir) / SFX_PRESETS["transition"]["file"]),
                    "gain_db": SFX_PRESETS["transition"]["gain_db"],
                    "label": f"chapter_boundary->{ch_id}",
                })
            chapter_summary.append({
                "chapter_id": ch_id,
                "duration": round(ch_dur, 4),
                "master_offset": round(ch_off, 4),
                "cues": len(raw_events),
                "layout_issues": len(ch_layout_issues),
                "late_cues": len(ch_late_cues),
            })

    payload, out_file = build_sfx_timeline(merged_events, sfx_dir=sfx_dir, out_path=out_path, ensure_assets=ensure_assets)
    payload.update({
        "timestamp_mode": "global",
        "xfade_dur": round(float(xfade_dur), 4),
        "total_duration": round(total_dur, 4),
        "chapters": chapter_summary,
        "layout_issues": merged_layout_issues,
        "late_cues": merged_late_cues,
        "clamped_warnings": clamped_warnings,
    })
    atomic_write_json(out_file, payload)
    return payload, out_file


# ---------------------------------------------------------------------------
# Arabic Captions Generation (WebVTT Language: ar + RTL Marks + Zero Drift)
# ---------------------------------------------------------------------------

def script_to_word_timings(script_path=SCRIPT_PATH, wps=3.2, max_sec=None,
                           para_pause=0.35, target_duration=None):
    """Convert an Arabic script into provisional word-level timings tuned for
    natural Arabic broadcast pacing within Netflix Arabic Timed Text <=20 CPS."""
    raw = Path(script_path).read_text(encoding="utf-8")
    paragraphs = [p.strip() for p in raw.splitlines() if p.strip()]
    words = []
    t = 0.0
    for pi, para in enumerate(paragraphs):
        for tok in [x for x in re.split(r"\s+", para) if x]:
            dur = max(0.18, len(tok) / 16.5, 0.72 / max(0.5, float(wps)))
            if max_sec is not None and t + dur > max_sec:
                return words
            words.append({"word": tok, "start": round(t, 3), "end": round(t + dur, 3)})
            t += dur + 0.02
        if pi < len(paragraphs) - 1:
            t += para_pause
            if max_sec is not None and t >= max_sec:
                return words

    if target_duration is not None and words and words[-1]["end"] > 0:
        scale = float(target_duration) / words[-1]["end"]
        words = [
            {"word": w["word"], "start": round(w["start"] * scale, 3), "end": round(w["end"] * scale, 3)}
            for w in words
        ]
    return words


def write_vtt_ar(cues: Sequence[Mapping], path: str | Path, language: str = "ar") -> Path:
    """Write a WebVTT file with explicit `WEBVTT`, `Kind: captions`, `Language: <lang>`, and 10% safe-margin cue settings."""
    dest = Path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    cap_mod.write_vtt(cues, dest, language=language, include_style=False)
    return dest


def generate_captions_for_profile(script_path=SCRIPT_PATH, out_dir=DELIVER_DIR,
                                  stem="captions", max_cpl=42, max_cps=CANONICAL_AR_MAX_CPS,
                                  wps=3.2, max_sec=None, para_pause=0.35,
                                  target_duration=None, episode_slug=None, shot_cuts=None):
    """Single parameterized Arabic SRT + WebVTT + TTML 1.0 generator for 16:9 long-form
    captions (<=42 CPL) with `Language: ar` VTT header and strict RTL directional marks.

    When a canonical ``script_segments.json`` exists alongside ``script_path``, delegates
    to ``pipeline.localization_and_publish.compile_ar_captions_from_script`` so SDH cues, 1:1 bilingual
    timing parity, paragraph-level TTML styles, and zero line-break violations are preserved.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    srt_path = out_dir / f"{stem}.ar.srt"
    vtt_path = out_dir / f"{stem}.ar.vtt"
    ttml_path = out_dir / f"{stem}.ar.ttml"

    script_p = Path(script_path)
    seg_path = script_p.parent / "script_segments.json"

    if seg_path.is_file() and max_sec is None and target_duration is None:
        ep_slug = str(episode_slug or script_p.parent.name or DEFAULT_EPISODE_SLUG)
        report = _lap.compile_ar_captions_from_script(
            script_path=script_p,
            ar_srt_path=srt_path,
            ar_vtt_path=vtt_path,
            ar_ttml_path=ttml_path,
            max_cpl=max_cpl,
            max_cps=max_cps,
            segments_path=seg_path,
            episode_slug=ep_slug,
            shot_cuts=shot_cuts,
        )
        return srt_path, vtt_path, int(report["cue_count"]), []

    words = script_to_word_timings(
        script_path=script_path, wps=wps, max_sec=max_sec,
        para_pause=para_pause, target_duration=target_duration,
    )
    safe_cps = max(1.0, float(max_cps) - 0.25)
    cues = cap_mod.build_cues(words, max_cpl=max_cpl, max_cps=safe_cps, apply_rtl=True, shot_cuts=shot_cuts)
    problems = cap_mod.validate(cues, max_cpl=max_cpl, max_cps=max_cps, require_rtl_marks=True, shot_cuts=shot_cuts)
    cap_mod.write_srt(cues, srt_path)
    write_vtt_ar(cues, vtt_path, language="ar")
    _lap.write_ttml(cues, ttml_path, language="ar", direction="rtl", apply_rtl=True)
    return srt_path, vtt_path, len(cues), problems


# ---------------------------------------------------------------------------
# FFmpeg Subtitle Filter Escaping & Lossless Mezzanine Chapter Concatenation
# ---------------------------------------------------------------------------

def escape_ffmpeg_filter_path(path: str | Path) -> str:
    """Safely escape a filesystem path for FFmpeg filtergraph options (`subtitles=filename=...`).

    - Rejects ASCII control characters (including `\\n`, `\\r`, `\\t`, `\\0`) to prevent
      filtergraph injection.
    - Escapes `\\`, `:`, `'`, `,`, `;`, `[`, and `]` in deterministic order (`\\` first).
    """
    raw = str(path)
    if not raw:
        raise ValueError("FFmpeg filter path must not be empty")
    for ch in raw:
        code = ord(ch)
        if code < 32 or code == 127:
            raise ValueError(f"Control character {ch!r} is forbidden in FFmpeg filter path: {raw!r}")

    escaped = raw.replace("\\", "\\\\")
    for special in (":", "'", ",", ";", "[", "]"):
        escaped = escaped.replace(special, f"\\{special}")
    return escaped


def probe_media_duration(media_path: str | Path, timeout: float = DEFAULT_FFPROBE_TIMEOUT) -> float:
    """Probe media duration in seconds via shared ``ffprobe_typed`` helper."""
    safe_media = _guard_media_path(media_path, label="media_path")
    return ffprobe_typed(safe_media, "format=duration", cast=float, timeout=timeout, check=True, runner=run_subprocess)


def probe_video_color_space(media_path: str | Path, timeout: float = DEFAULT_FFPROBE_TIMEOUT) -> str:
    """Probe the primary video stream color_space via shared ``ffprobe_typed`` helper."""
    safe_media = _guard_media_path(media_path, label="media_path")
    return ffprobe_typed(
        safe_media, "stream=color_space", select_streams="v:0", lowercase=True, timeout=timeout, check=False, runner=run_subprocess
    )


def probe_video_color_range(media_path: str | Path, timeout: float = DEFAULT_FFPROBE_TIMEOUT) -> str:
    """Probe the primary video stream color_range via shared ``ffprobe_typed`` helper."""
    safe_media = _guard_media_path(media_path, label="media_path")
    return ffprobe_typed(
        safe_media, "stream=color_range", select_streams="v:0", lowercase=True, timeout=timeout, check=False, runner=run_subprocess
    )


def _resolve_input_color_range(input_color_range: str | None) -> str:
    """Normalize input color_range to FFmpeg scale in_range ('full' for pc/full/jpeg, 'tv' for limited)."""
    cr = (input_color_range or "").strip().lower()
    if cr in ("pc", "full", "jpeg"):
        return "full"
    return "tv"


def _bt709_conversion_filter(
    pix_fmt: str,
    input_color_space: str | None,
    input_color_range: str | None = None,
) -> str | None:
    """Return a BT.601/full-range -> limited BT.709 conversion filter chain when needed."""
    cs = (input_color_space or "").strip().lower()
    in_range = _resolve_input_color_range(input_color_range)
    if cs == "bt709" and in_range == "tv":
        return None
    if cs == "bt709":
        return f"scale=in_color_matrix=bt709:in_range={in_range}:out_color_matrix=bt709:out_range=tv,format={pix_fmt}"
    return (
        f"scale=in_color_matrix=bt601:in_range={in_range},"
        f"format=gbrp,"
        f"scale=out_color_matrix=bt709:out_range=tv,"
        f"format={pix_fmt}"
    )


def _validate_safe_path(
    path: str | Path,
    label: str = "path",
    base_dir: str | Path | None = None,
) -> Path:
    """Validate a filesystem path against option injection (`-`), directory traversal (`..`),
    control chars, and optional base_dir containment."""
    raw = str(path)
    if not raw or not raw.strip():
        raise ValueError(f"Unsafe or empty {label}: {path!r}")
    for ch in raw:
        code = ord(ch)
        if code < 32 or code == 127:
            raise ValueError(f"Control character {ch!r} is forbidden in {label}: {raw!r}")
    if raw.lstrip().startswith("-"):
        raise ValueError(f"Unsafe {label} {path!r}: leading '-' option injection is forbidden")
    p = Path(raw)
    if ".." in p.parts:
        raise ValueError(f"Unsafe {label} {path!r}: parent directory traversal ('..') is forbidden")
    if base_dir is not None:
        base = Path(base_dir).resolve()
        candidate = (p if p.is_absolute() else base / p).resolve()
        try:
            candidate.relative_to(base)
        except ValueError as exc:
            raise ValueError(f"Unsafe {label} {path!r}: resolves to {candidate}, outside allowed base directory {base}") from exc
        return candidate
    return p


def _guard_media_path(path: str | Path, *, label: str = "media_path") -> str:
    """Validate and resolve a media path for safe ``ffprobe``/``ffmpeg`` subprocess invocation."""
    return str(_validate_safe_path(path, label=label).resolve())


def probe_audio_stream(
    media_path: str | Path,
    timeout: float = DEFAULT_FFPROBE_TIMEOUT,
) -> dict[str, object]:
    """Probe primary audio stream metadata (`codec_name`, `sample_rate`, `channels`,
    `bit_depth`, `duration`) via shared ``ffprobe_json`` helper."""
    safe_media = _guard_media_path(media_path, label="media_path")
    payload = ffprobe_json(
        safe_media,
        select_streams="a:0",
        entries=("stream=codec_name,sample_rate,channels,bits_per_raw_sample,bits_per_sample,duration", "format=duration",),
        timeout=timeout,
        check=True,
        runner=run_subprocess,
    )
    streams = payload.get("streams") or []
    if not streams:
        raise RuntimeError(f"No audio stream found in {media_path}")
    st = streams[0]
    fmt = payload.get("format") or {}
    dur_raw = st.get("duration") or fmt.get("duration")
    if dur_raw is None:
        raise RuntimeError(f"Could not determine audio duration for {media_path}")
    bit_depth = int(st.get("bits_per_raw_sample") or st.get("bits_per_sample") or 0)
    if bit_depth == 0 and st.get("codec_name") == "pcm_s24le":
        bit_depth = 24
    return {
        "codec_name": str(st.get("codec_name") or ""),
        "sample_rate": int(st.get("sample_rate") or 0),
        "channels": int(st.get("channels") or 0),
        "bit_depth": bit_depth,
        "duration": float(dur_raw),
    }


def _is_valid_loudnorm_stats(measured: object) -> bool:
    """Return True iff ``measured`` is a dict whose 5 loudnorm numeric fields are all finite."""
    if not isinstance(measured, Mapping):
        return False
    try:
        vals = [
            float(measured[k])
            for k in ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset")
        ]
    except (ValueError, KeyError, TypeError):
        return False
    return all(math.isfinite(v) for v in vals)


def _am_extract_valid_loudnorm(stderr_text: str) -> dict[str, object] | None:
    """Parse Pass-1 loudnorm JSON from FFmpeg stderr and return it only if all fields are finite."""
    cand = parse_loudnorm_json_stderr(stderr_text)
    return cand if _is_valid_loudnorm_stats(cand) else None


def _am_dubbing_wav_out_args(safe_out: str) -> list[str]:
    """Canonical 48 kHz 24-bit stereo WAV output flags for dubbing stems."""
    return ["-c:a", DUBBING_STEM_CODEC, "-ar", str(DUBBING_STEM_SAMPLE_RATE), "-ac", str(DUBBING_STEM_CHANNELS), safe_out]


def _am_append_deduped_sfx(
    cmd: list[str],
    graph: list[str],
    labels: list[str],
    grouped_sfx: OrderedDict[str, list[tuple[int, float]]],
    pre_filter: str,
    *,
    start_input_idx: int = 1,
    gain_fmt: str = ".2f",
) -> int:
    """Append deduplicated SFX `-i` inputs and `asplit`/delay/volume filter stages, returning next input index."""
    in_idx = start_input_idx
    cue_counter = 0
    for u_idx, (file_key, instances) in enumerate(grouped_sfx.items()):
        cmd.extend(_ffmpeg_local_input(safe_ffmpeg_io_path(file_key, label=f"sfx[{u_idx}].file")))
        if len(instances) == 1:
            delay_ms, gain_db = instances[0]
            cue_counter += 1
            graph.append(f"[{in_idx}:a]{pre_filter}," f"adelay={delay_ms}:all=1,volume={gain_db:{gain_fmt}}dB[s{cue_counter}]")
            labels.append(f"[s{cue_counter}]")
        else:
            split_labels = [f"[u{u_idx}_{j}]" for j in range(len(instances))]
            graph.append(f"[{in_idx}:a]{pre_filter},asplit={len(instances)}{''.join(split_labels)}")
            for j, (delay_ms, gain_db) in enumerate(instances):
                cue_counter += 1
                graph.append(f"[u{u_idx}_{j}]adelay={delay_ms}:all=1,volume={gain_db:{gain_fmt}}dB[s{cue_counter}]")
                labels.append(f"[s{cue_counter}]")
        in_idx += 1
    return in_idx


def _build_silent_wav_cmd(out_wav: Path, duration: float) -> list[str]:
    """Build an FFmpeg command for a silent 48 kHz 24-bit stereo WAV of exact `duration`."""
    return [
        *_ffmpeg_base_cmd(),
        "-f", "lavfi",
        "-i", f"anullsrc=r={DUBBING_STEM_SAMPLE_RATE}:cl=stereo",
        "-t", f"{duration:.6f}",
        *_am_dubbing_wav_out_args(safe_ffmpeg_io_path(out_wav, label="out_wav")),
    ]


def _render_dialogue_stem(
    voice_path: Path,
    out_wav: Path,
    *,
    duration: float,
    lufs: float,
    tp: float,
    timeout: float,
    use_soxr: bool | None = None,
    tts_mastering: bool = False,
    voice_pcm: bool = False,
) -> None:
    """Render dry 48 kHz 24-bit stereo dialogue stem normalized to target LUFS/dBTP.

    When ``tts_mastering=True``, routes voice through ``build_tts_mastering_filter``
    (``soxr 48 kHz`` + HPF + de-harsh/presence EQ + de-esser + compressor + limiter)
    before 2-pass ``loudnorm`` so dialogue stems match the main mastered voice chain.
    When ``voice_pcm=True`` or ``voice_path`` is raw ``.pcm``/``.raw`` without a RIFF
    header, supplies explicit ``-f s16le -ar 24000 -ac 1`` FFmpeg input flags.
    """
    safe_voice = safe_ffmpeg_io_path(voice_path, label="voice_path")
    safe_out = safe_ffmpeg_io_path(out_wav, label="out_wav")
    pcm_in_args = _raw_pcm_ffmpeg_input_args() if _is_raw_pcm_input(voice_path, voice_pcm=voice_pcm) else []
    dlg_fmt = _mix_format_filter(use_soxr=use_soxr)
    trim_stage = f"apad=whole_dur={duration:.6f},atrim=0:{duration:.6f},asetpts=PTS-STARTPTS"

    # For short stems (< 3.0s), pad shorter voice clips with digital silence to `duration`
    # first in `trim_stage`, then loop that full `duration` segment (speech + trailing silence)
    # to `LOUDNORM_SHORT_STEM_PAD_S` so EBU R128 Pass-1/Pass-2 measurement stays accurate
    # without repeating speech over the silent tail.
    needs_pad = duration < MIN_LOUDNORM_STEM_DURATION_S
    pad_target_s = max(duration, LOUDNORM_SHORT_STEM_PAD_S) if needs_pad else None
    if pad_target_s is not None:
        loop_samples = max(1, int(math.ceil(duration * DUBBING_STEM_SAMPLE_RATE)))
        loop_count = max(1, int(math.ceil(pad_target_s / max(duration, 0.05))) - 1)
        pad_stage = f",aloop=loop={loop_count}:size={loop_samples},atrim=0:{pad_target_s:.6f},asetpts=PTS-STARTPTS"
    else:
        pad_stage = ""

    voice_align_db = probe_voice_alignment_gain_db(
        voice_path,
        target_lufs=lufs,
        use_soxr=use_soxr,
        tts_mastering=tts_mastering,
        voice_pcm=voice_pcm,
        pad_duration_s=LOUDNORM_SHORT_CLIP_PAD_S if duration < MIN_LOUDNORM_DURATION_S else None,
        timeout=timeout,
    )
    pre_chain = _build_voice_prep_chain(use_soxr=use_soxr, tts_mastering=tts_mastering, voice_align_db=voice_align_db)
    eff_tp = _effective_true_peak_dbtp(tp, aac_headroom=False)
    pass1_ln = _build_loudnorm_filter(target_lufs=lufs, true_peak_dbtp=eff_tp, lra=11, print_format="json")

    pass1 = run_subprocess(
        [
            *_ffmpeg_base_cmd(loglevel=None, vn=True),
            *_ffmpeg_local_input(safe_voice, pre_args=pcm_in_args),
            "-af", f"{pre_chain},{trim_stage}{pad_stage},{pass1_ln}",
            "-f", "null", "-",
        ],
        check=True,
        on_error="raise",
        timeout=timeout,
    )
    measured = _am_extract_valid_loudnorm(pass1.stderr or "")

    if measured is not None:
        ln_filter = _build_loudnorm_filter(target_lufs=lufs, true_peak_dbtp=eff_tp, lra=11, measured_loudnorm=measured)
        af = (
            f"{pre_chain},{trim_stage}{pad_stage},{ln_filter},{dlg_fmt},{PCM_PEAK_LIMITER_FILTER},"
            f"apad=whole_dur={duration:.6f},atrim=0:{duration:.6f},asetpts=PTS-STARTPTS"
        )
    else:
        # Guard against FFmpeg 6.1.1 single-pass loudnorm hangs on silent clips
        af = (
            f"{pre_chain},{trim_stage},{PCM_PEAK_LIMITER_FILTER},"
            f"apad=whole_dur={duration:.6f},atrim=0:{duration:.6f},asetpts=PTS-STARTPTS"
        )
    run_subprocess(
        [
            *_ffmpeg_base_cmd(),
            *_ffmpeg_local_input(safe_voice, pre_args=pcm_in_args),
            "-vn",
            "-af", af,
            *_am_dubbing_wav_out_args(safe_out),
        ],
        check=True,
        on_error="raise",
        timeout=timeout,
    )


def _append_hierarchical_amix(
    graph: list[str],
    labels: Sequence[str],
    out_label: str,
    *,
    post_filter: str = "",
    chunk_size: int = 32,
) -> None:
    """Mix an arbitrary number of labeled audio streams via a bounded-fan-in `amix` tree."""
    cur = list(labels)
    stage = 0
    while len(cur) > chunk_size:
        next_cur: list[str] = []
        for c_idx in range(0, len(cur), chunk_size):
            group = cur[c_idx: c_idx + chunk_size]
            if len(group) == 1:
                next_cur.append(group[0])
            else:
                mid_label = f"[amix_s{stage}_{c_idx // chunk_size}]"
                graph.append(f"{''.join(group)}amix=inputs={len(group)}:normalize=0:duration=longest{mid_label}")
                next_cur.append(mid_label)
        cur = next_cur
        stage += 1

    suffix = f",{post_filter}" if post_filter else ""
    if len(cur) == 1:
        graph.append(f"{cur[0]}{post_filter or 'anull'}{out_label}")
    else:
        graph.append(f"{''.join(cur)}amix=inputs={len(cur)}:normalize=0:duration=longest{suffix}{out_label}")


def _render_sfx_bus_stem(
    cue_items: Sequence[dict],
    out_wav: Path,
    *,
    duration: float,
    timeout: float,
    use_soxr: bool | None = None,
) -> None:
    """Render isolated 48 kHz 24-bit stereo procedural SFX bus mixed in float32 with WCAG -20 dBFS limiting.

    Deduplicates repeated SFX file paths into a single FFmpeg `-i` input per unique file
    using `asplit`, eliminating the 142-input explosion on full-episode timelines.
    """
    if not cue_items:
        run_subprocess(_build_silent_wav_cmd(out_wav, duration), check=True, on_error="raise", timeout=timeout)
        return

    grouped: OrderedDict[str, list[tuple[int, float]]] = OrderedDict()
    for cue in cue_items:
        file_key = str(cue["file"])
        delay_ms = int(round(resolve_sfx_playback_start_s(cue) * 1000.0))
        gain_db = float(cue["gain_db"])
        grouped.setdefault(file_key, []).append((delay_ms, gain_db))

    mix_fmt = _mix_format_filter(use_soxr=use_soxr)
    # Anchor the amix timeline with a finite silent stereo bed of exact `duration` so
    # FFmpeg 6.1.1 never truncates the SFX stem when `asplit` cues end earlier than `duration`.
    cmd = [*_ffmpeg_base_cmd(), "-f", "lavfi", "-t", f"{duration:.6f}", "-i", f"anullsrc=r={DUBBING_STEM_SAMPLE_RATE}:cl=stereo"]
    graph: list[str] = [f"[0:a]{mix_fmt},atrim=0:{duration:.6f}[base]"]
    labels: list[str] = ["[base]"]
    _am_append_deduped_sfx(cmd, graph, labels, grouped, mix_fmt, start_input_idx=1, gain_fmt=".2f")

    post = f"atrim=0:{duration:.6f},{WCAG_BG_LIMITER_FILTER}"
    _append_hierarchical_amix(graph, labels, "[sfxout]", post_filter=post)

    cmd.extend([
        "-filter_complex", ";".join(graph),
        "-map", "[sfxout]",
        *_am_dubbing_wav_out_args(safe_ffmpeg_io_path(out_wav, label="out_wav")),
    ])
    with ffmpeg_filter_script_cmd(cmd) as exec_cmd:
        run_subprocess(exec_cmd, check=True, on_error="raise", timeout=timeout)


@contextlib.contextmanager
def ffmpeg_filter_script_cmd(
    cmd: Sequence[str],
    *,
    max_inline_chars: int = MAX_INLINE_FILTER_COMPLEX_CHARS,
) -> Iterator[list[str]]:
    """Replace an oversized inline `-filter_complex` argument with a temporary
    `-filter_complex_script` file inside an isolated `TemporaryDirectory`."""
    cmd_list = list(cmd)
    if "-filter_complex" in cmd_list:
        idx = cmd_list.index("-filter_complex")
        if idx + 1 < len(cmd_list) and len(cmd_list[idx + 1]) > max_inline_chars:
            with tempfile.TemporaryDirectory(prefix="ffmpeg_fc_") as tmp_dir:
                tmp_script = Path(tmp_dir) / "filter_complex.txt"
                atomic_write_bytes(tmp_script, cmd_list[idx + 1].encode("utf-8"))
                cmd_list[idx] = "-filter_complex_script"
                cmd_list[idx + 1] = str(tmp_script)
                yield cmd_list
            return
    yield cmd_list


def resolve_sfx_playback_start_s(
    cue: Mapping[str, object] | None = None,
    *,
    t_impact: float | None = None,
    preset: str = "",
    file_hint: str | None = None,
    lead_s: float = DEFAULT_TENSION_RISER_LEAD_S,
) -> float:
    """Resolve the FFmpeg `adelay` playback start time (seconds) for an SFX cue.

    Under the canonical event-time contract, `cue["t"]` represents the target event or
    impact timestamp (`t_impact`). Presets in `_TENSION_RISER_PRESETS` start `lead_s`
    seconds before `t_impact` (clamped at `0.0`), while all other presets start directly
    at `t_impact`.
    """
    raw_t = t_impact if t_impact is not None else (
        cue.get("t", cue.get("time_s", 0.0)) if cue is not None else 0.0
    )
    impact_s = _validate_timestamp(raw_t, label="t_impact")
    raw_preset = preset or (str(cue.get("preset") or cue.get("type") or "") if cue is not None else "")
    raw_file = file_hint if file_hint is not None else (str(cue.get("file") or "") if cue is not None else "")
    preset_key = _normalize_preset_key(raw_preset, file_hint=raw_file)
    if preset_key in _TENSION_RISER_PRESETS:
        return max(0.0, impact_s - max(0.0, float(lead_s)))
    return impact_s


def _has_tension_cues(tension_events: Sequence[Mapping] | None) -> bool:
    """Return True if any event in `tension_events` matches a registered tension riser or impact preset."""
    if not tension_events:
        return False
    for ev in tension_events:
        preset_key = _normalize_preset_key(str(ev.get("preset") or ev.get("type") or ""), file_hint=str(ev.get("file") or ""))
        if preset_key in TENSION_SFX_PRESETS or preset_key in _TENSION_IMPACT_PRESETS:
            return True
    return False


def resolve_music_headroom_db(
    *,
    requested_music_db: float | None = None,
    has_sfx: bool = False,
    tension_events: Sequence[Mapping] | None = None,
    wcag_headroom_db: float | None = WCAG_BG_HEADROOM_DB,
    swell_db: float = DEFAULT_TENSION_SWELL_DB,
) -> tuple[float, float | None, float | None]:
    """Unified music bed headroom resolver shared across main, profile, and M&E exports.

    Returns ``(eff_music_db, per_stem_ceiling_db, ceiling_db)``. Whenever tension cues are
    present, explicitly reserves ``swell_db`` below ``per_stem_ceiling_db`` (e.g. ``-26.0 dB``
    when combined with SFX under WCAG 2.2 SC 1.4.7 ``-20.0 dB`` ceiling and ``+2.5 dB`` swells)
    so tension swells preserve ``max_mod > 1.0`` without exceeding combined ``-20.0 dB``."""
    if wcag_headroom_db is None:
        base_req = WCAG_BG_HEADROOM_DB if requested_music_db is None else requested_music_db
        return _validate_gain_db(base_req, label="music_db"), None, None

    ceiling_db = _validate_gain_db(wcag_headroom_db, label="wcag_headroom_db")
    per_stem_ceiling_db = (
        max(MIN_GAIN_DB, ceiling_db + WCAG_COMBINED_STEM_OFFSET_DB)
        if has_sfx
        else ceiling_db
    )
    swell_reserve = max(0.0, float(swell_db)) if _has_tension_cues(tension_events) else 0.0
    swell_safe_base_db = max(MIN_GAIN_DB, per_stem_ceiling_db - swell_reserve)
    if requested_music_db is None:
        eff_music_db = swell_safe_base_db
    else:
        eff_music_db = min(_validate_gain_db(requested_music_db, label="music_db"), swell_safe_base_db)
    return eff_music_db, per_stem_ceiling_db, ceiling_db


def _am_coalesce_windows(windows: list[tuple[float, float]], gap: float) -> list[tuple[float, float]]:
    if not windows:
        return []
    ordered = sorted(windows, key=lambda w: (w[0], w[1]))
    merged: list[tuple[float, float]] = [ordered[0]]
    for s_t, e_t in ordered[1:]:
        prev_s, prev_e = merged[-1]
        if s_t <= prev_e + gap:
            merged[-1] = (prev_s, max(prev_e, e_t))
        else:
            merged.append((s_t, e_t))
    return merged


def _am_ramped_trapezoid(t_start: float, t_end: float, delta: float, rise: float, rel: float) -> str:
    return (
        f"if(between(t,{t_start:.3f},{t_end:.3f}),"
        f"{delta:.4f}*min(1,min((t-{t_start:.3f})/{rise:.3f},({t_end:.3f}-t)/{rel:.3f})),0)"
    )


def build_tension_ducking_filter(
    tension_events: Sequence[Mapping] | None,
    *,
    base_db: float = WCAG_BG_HEADROOM_DB,
    swell_db: float = DEFAULT_TENSION_SWELL_DB,
    dip_db: float = -5.5,
    swell_window_s: float = DEFAULT_TENSION_RISER_LEAD_S,
    dip_window_s: float = 0.45,
    attack_s: float = 0.04,
    release_s: float = 0.08,
    wcag_ceiling_db: float | None = None,
    coalesce_gap_s: float = 0.35,
    segments_per_stage: int = DEFAULT_TENSION_SEGMENTS_PER_STAGE,
) -> str:
    """Build a click-free, multi-stage FFmpeg `volume` filter chain around SFX tension peaks."""
    base_val = _validate_gain_db(base_db, label="base_db")
    if wcag_ceiling_db is not None:
        base_val = min(base_val, _validate_gain_db(wcag_ceiling_db, label="wcag_ceiling_db"))
    if not tension_events:
        return f"volume={base_val:.2f}dB"

    base_lin = 10.0 ** (base_val / 20.0)
    swell_delta = (10.0 ** (float(swell_db) / 20.0)) - 1.0
    dip_delta = (10.0 ** (float(dip_db) / 20.0)) - 1.0
    sw_win, dp_win = max(0.1, float(swell_window_s)), max(0.1, float(dip_window_s))
    atk_req, rel_req = max(0.005, float(attack_s)), max(0.005, float(release_s))
    gap_merge, stage_size = max(0.0, float(coalesce_gap_s)), max(1, int(segments_per_stage))

    raw_swells: list[tuple[float, float]] = []
    raw_dips: list[tuple[float, float]] = []
    for idx, ev in enumerate(tension_events):
        preset_key = _normalize_preset_key(str(ev.get("preset") or ev.get("type") or ""), file_hint=str(ev.get("file") or ""))
        if preset_key not in TENSION_SFX_PRESETS and preset_key not in _TENSION_IMPACT_PRESETS:
            continue
        t0 = _validate_timestamp(ev.get("t", ev.get("time_s", 0.0)), label=f"tension_events[{idx}].t")
        if preset_key in _TENSION_RISER_PRESETS:
            t_swell_start = round(resolve_sfx_playback_start_s(ev, t_impact=t0, preset=preset_key, lead_s=sw_win), 3)
            t_impact = round(t0, 3)
            if t_impact - t_swell_start >= 0.02:
                raw_swells.append((t_swell_start, t_impact))
            raw_dips.append((t_impact, round(t_impact + dp_win, 3)))
        else:
            raw_dips.append((round(t0, 3), round(t0 + dp_win, 3)))

    if not raw_swells and not raw_dips:
        return f"volume={base_val:.2f}dB"

    timed_terms: list[tuple[float, float, str]] = []
    for t_s, t_e in _am_coalesce_windows(raw_swells, gap_merge):
        dur = max(0.02, t_e - t_s)
        sw_rel = max(0.01, min(atk_req, dur * 0.2))
        timed_terms.append((t_s, t_e, _am_ramped_trapezoid(t_s, t_e, swell_delta, max(0.02, dur - sw_rel), sw_rel)))
    for t_s, t_e in _am_coalesce_windows(raw_dips, gap_merge):
        dur = max(0.02, t_e - t_s)
        timed_terms.append((t_s, t_e, _am_ramped_trapezoid(t_s, t_e, dip_delta, max(0.005, min(atk_req, dur * 0.45)), max(0.005, min(rel_req, dur * 0.45)))))
    if not timed_terms:
        return f"volume={base_val:.2f}dB"

    timed_terms.sort(key=lambda item: (item[0], item[1]))
    max_mod = 2.0 if wcag_ceiling_db is None else max(0.15, min(2.0, 10.0 ** ((float(wcag_ceiling_db) - base_val) / 20.0)))
    stages = []
    for start_idx in range(0, len(timed_terms), stage_size):
        mod_expr = "+".join(["1.0", *(term for _, _, term in timed_terms[start_idx:start_idx + stage_size])])
        clamped_mod = f"max(0.15,min({max_mod:.4f},{mod_expr}))"
        expr = f"{base_lin:.6f}*{clamped_mod}" if start_idx == 0 else clamped_mod
        stages.append(f"volume='{expr}':eval=frame")
    return ",".join(stages)


def build_dynamic_ducked_mix_cmd(
    voice_path: str | Path,
    out_wav: str | Path,
    *,
    duration: float,
    music_path: str | Path | None = None,
    sounds: Sequence[Mapping] | None = None,
    music_db: float | None = None,
    voice_align_db: float = 0.0,
    base_dir: str | Path | None = None,
    voice_base_dir: str | Path | None | object = _UNSET_BASE_DIR,
    wcag_headroom_db: float | None = WCAG_BG_HEADROOM_DB,
    use_soxr: bool | None = None,
    voice_pcm: bool = False,
    tts_mastering: bool = False,
) -> list[str]:
    """Build a float32 FFmpeg mix command combining pre-mix voice alignment, voiceover
    sidechain compression, click-free staged tension-synced music bed modulation, unified
    WCAG 2.2 SC 1.4.7 (-20 dB) swell-aware background headroom enforcement, deduplicated
    SFX inputs via `asplit`, raw PCM ingest flags when needed, and -1.0 dBFS peak limiting."""
    eff_voice_base = base_dir if voice_base_dir is _UNSET_BASE_DIR else voice_base_dir
    v_path = _validate_safe_path(voice_path, label="voice_path", base_dir=eff_voice_base)
    o_path = _validate_safe_path(out_wav, label="out_wav", base_dir=base_dir)
    m_path = _validate_safe_path(music_path, label="music_path", base_dir=base_dir) if music_path else None
    dur = float(duration)
    if not math.isfinite(dur) or dur <= 0.0:
        raise ValueError(f"duration must be finite and > 0, got {duration!r}")
    cue_list = list(sounds or ())
    eff_music_db, per_stem_ceiling_db, ceiling_db = resolve_music_headroom_db(
        requested_music_db=music_db,
        has_sfx=(m_path is not None and bool(cue_list)),
        tension_events=cue_list if m_path is not None else None,
        wcag_headroom_db=wcag_headroom_db,
    )

    mix_fmt = _mix_format_filter(use_soxr=use_soxr)
    pcm_input_args = _raw_pcm_ffmpeg_input_args() if _is_raw_pcm_input(v_path, voice_pcm=voice_pcm) else []
    cmd = [*_ffmpeg_base_cmd(), *_ffmpeg_local_input(safe_ffmpeg_io_path(v_path, label="voice_path"), pre_args=pcm_input_args)]
    graph: list[str] = []
    bg_labels: list[str] = []
    # Align dry voice loudness inline BEFORE sidechaincompress and pad to full duration so
    # quiet speech triggers sidechain ducking cleanly and never truncates outro music.
    voice_prep = _build_voice_prep_chain(use_soxr=use_soxr, tts_mastering=tts_mastering, voice_align_db=voice_align_db)
    voice_pad = f"{voice_prep},apad=whole_dur={dur:.6f},atrim=0:{dur:.6f}"
    if m_path is not None:
        graph.append(f"[0:a]{voice_pad},asplit=2[v][vkey]")
    else:
        graph.append(f"[0:a]{voice_pad}[v]")

    grouped_sfx: OrderedDict[str, list[tuple[int, float]]] = OrderedDict()
    for idx, cue in enumerate(cue_list):
        c_file = _validate_safe_path(cue["file"], label=f"sounds[{idx}].file", base_dir=base_dir)
        c_t = _validate_timestamp(cue["t"], label=f"sounds[{idx}].t")
        c_gain = _validate_gain_db(cue.get("gain_db", WCAG_BG_HEADROOM_DB), label=f"sounds[{idx}].gain_db")
        if per_stem_ceiling_db is not None:
            c_gain = min(c_gain, per_stem_ceiling_db)
        start_s = resolve_sfx_playback_start_s(cue, t_impact=c_t)
        delay_ms = int(round(start_s * 1000.0))
        grouped_sfx.setdefault(str(c_file), []).append((delay_ms, c_gain))

    k = _am_append_deduped_sfx(cmd, graph, bg_labels, grouped_sfx, mix_fmt, start_input_idx=1, gain_fmt=".2f")

    if m_path is not None:
        cmd.extend(_ffmpeg_local_input(safe_ffmpeg_io_path(m_path, label="music_path"), pre_args=("-stream_loop", "-1")))
        dyn_vol = build_tension_ducking_filter(cue_list, base_db=eff_music_db, wcag_ceiling_db=per_stem_ceiling_db)
        graph.append(f"[{k}:a]{mix_fmt}," f"atrim=0:{dur:.6f},{dyn_vol}[bed]")
        graph.append("[bed][vkey]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=400[duck]")
        bg_labels.append("[duck]")

    post = f"apad=whole_dur={dur:.6f},atrim=0:{dur:.6f},{PEAK_LIMITER_FILTER}"
    if bg_labels:
        bg_post = _build_safe_bg_limiter_filter(ceiling_db) if ceiling_db is not None else ""
        _append_hierarchical_amix(graph, bg_labels, "[bg]", post_filter=bg_post)
        _append_hierarchical_amix(graph, ["[v]", "[bg]"], "[m]", post_filter=post)
    else:
        _append_hierarchical_amix(graph, ["[v]"], "[m]", post_filter=post)
    cmd.extend([
        "-filter_complex", ";".join(graph),
        "-map", "[m]",
        "-c:a", "pcm_f32le",
        "-ar", str(DUBBING_STEM_SAMPLE_RATE),
        safe_ffmpeg_io_path(o_path, label="out_wav"),
    ])
    return cmd


def _render_me_stem(
    sfx_wav: Path,
    out_wav: Path,
    *,
    music_path: Path | None,
    music_db: float | None,
    duration: float,
    timeout: float,
    tension_events: Sequence[Mapping] | None = None,
    use_soxr: bool | None = None,
) -> None:
    """Render 48 kHz 24-bit stereo M&E stem mixed in float32 with unified swell-aware
    WCAG <= -20 dB ceiling & peak limiting so music + SFX preserve +2.5 dB swells while
    never summing above -20 dB below speech."""
    mix_fmt = _mix_format_filter(use_soxr=use_soxr)
    safe_sfx = safe_ffmpeg_io_path(sfx_wav, label="sfx_wav")
    safe_out = safe_ffmpeg_io_path(out_wav, label="out_wav")
    if music_path is not None:
        safe_music = safe_ffmpeg_io_path(music_path, label="music_path")
        eff_music_db, combined_ceiling_db, _ = resolve_music_headroom_db(
            requested_music_db=music_db,
            has_sfx=True,
            tension_events=tension_events,
            wcag_headroom_db=WCAG_BG_HEADROOM_DB,
        )
        bed_vol = build_tension_ducking_filter(tension_events, base_db=eff_music_db, wcag_ceiling_db=combined_ceiling_db)
        graph = (
            f"[0:a]{mix_fmt},"
            f"atrim=0:{duration:.6f},{bed_vol}[bed];"
            f"[1:a]{mix_fmt},"
            f"volume={WCAG_COMBINED_STEM_OFFSET_DB:.2f}dB,"
            f"apad=whole_dur={duration:.6f},atrim=0:{duration:.6f}[sfx];"
            f"[bed][sfx]amix=inputs=2:normalize=0:duration=longest,"
            f"apad=whole_dur={duration:.6f},atrim=0:{duration:.6f},{WCAG_BG_LIMITER_FILTER}[me]"
        )
        cmd = [
            *_ffmpeg_base_cmd(),
            *_ffmpeg_local_input(safe_music, pre_args=("-stream_loop", "-1")),
            *_ffmpeg_local_input(safe_sfx),
            "-filter_complex", graph,
            "-map", "[me]",
            *_am_dubbing_wav_out_args(safe_out),
        ]
    else:
        cmd = [
            *_ffmpeg_base_cmd(),
            *_ffmpeg_local_input(safe_sfx),
            "-af", f"{mix_fmt},apad=whole_dur={duration:.6f},atrim=0:{duration:.6f},{WCAG_BG_LIMITER_FILTER}",
            *_am_dubbing_wav_out_args(safe_out),
        ]
    with ffmpeg_filter_script_cmd(cmd) as exec_cmd:
        run_subprocess(exec_cmd, check=True, on_error="raise", timeout=timeout)


def _prepare_voice_input(
    voice_path: str | Path,
    tmp_dir: Path,
    *,
    label: str = "voice_path",
    base_dir: str | Path | None = None,
    force_pcm: bool = False,
    out_name: str = "voice_24k.wav",
) -> tuple[Path, bool]:
    """Validate path containment and wrap raw `.pcm`/`.raw` inputs into 24 kHz 16-bit mono WAV.

    Returns ``(resolved_path, was_wrapped)``.
    """
    validated = _validate_safe_path(voice_path, label=label, base_dir=base_dir)
    if not validated.is_file():
        raise FileNotFoundError(f"Missing {label}: {validated}")
    if _is_raw_pcm_input(validated, voice_pcm=force_pcm):
        return _wrap_gemini_pcm_default(validated, tmp_dir / out_name), True
    return validated, False


def _am_validate_dubbing_stem_params(
    *,
    out_dir: str | Path,
    timeline_path: str | Path | None,
    music_path: str | Path | None,
    reference_media: str | Path | None,
    music_db: float,
    standard: str,
    sfx_gain_bounds_db: tuple[float, float],
    base_dir: str | Path | None,
) -> tuple[float, float, float, Path, Path | None, Path | None, Path | None]:
    if standard not in LOUDNESS_TARGETS:
        raise ValueError(f"Unsupported loudness standard: {standard!r}")
    validated_music_db = min(_validate_gain_db(music_db, label="music_db"), WCAG_BG_HEADROOM_DB)
    sfx_min_db = _validate_gain_db(sfx_gain_bounds_db[0], label="sfx_gain_bounds_db[0]")
    sfx_max_db = _validate_gain_db(sfx_gain_bounds_db[1], label="sfx_gain_bounds_db[1]")
    if sfx_min_db > sfx_max_db:
        raise ValueError(f"Invalid sfx_gain_bounds_db: min {sfx_min_db} > max {sfx_max_db}")
    # Enforce WCAG 2.2 SC 1.4.7 -20.0 dB ceiling on dubbing SFX stems
    sfx_max_db = min(sfx_max_db, WCAG_BG_HEADROOM_DB)
    sfx_min_db = min(sfx_min_db, sfx_max_db)
    dest_dir = _validate_safe_path(out_dir, label="out_dir", base_dir=base_dir)
    tl_path = _validate_safe_path(timeline_path, label="timeline_path", base_dir=base_dir) if timeline_path is not None else None
    m_path = _validate_safe_path(music_path, label="music_path", base_dir=base_dir) if music_path is not None else None
    ref_path = _validate_safe_path(reference_media, label="reference_media", base_dir=base_dir) if reference_media is not None else None
    if m_path is not None and not m_path.is_file():
        raise FileNotFoundError(f"Missing music bed audio: {m_path}")
    if tl_path is not None and not tl_path.is_file():
        raise FileNotFoundError(f"Missing SFX timeline: {tl_path}")
    return validated_music_db, sfx_min_db, sfx_max_db, dest_dir, tl_path, m_path, ref_path


def export_dubbing_stems(
    voice_path: str | Path,
    out_dir: str | Path,
    *,
    timeline_path: str | Path | None = None,
    sounds: Sequence[Mapping] | None = None,
    music_path: str | Path | None = None,
    music_db: float = DUBBING_ME_DUCKING_HEADROOM_DB,
    duration: float | None = None,
    reference_media: str | Path | None = None,
    standard: str = "youtube",
    sfx_gain_bounds_db: tuple[float, float] = DUBBING_SFX_GAIN_BOUNDS_DB,
    duration_tolerance_s: float = 0.05,
    base_dir: str | Path | None = None,
    voice_base_dir: str | Path | None | object = _UNSET_BASE_DIR,
    timeout: float = DEFAULT_FFMPEG_TIMEOUT,
    probe_timeout: float = DEFAULT_FFPROBE_TIMEOUT,
    dub_voice_path: str | Path | None = None,
    include_dub_guide: bool = False,
    ensure_assets: bool = True,
    voice_pcm: bool = False,
    tts_mastering: bool = False,
) -> dict[str, object]:
    """Export 48 kHz 24-bit stereo WAV dubbing stems matching `videos/<episode>/localization_manifest.json`:

      - `dialogue_ar_iq.wav`: dry narration normalized to `-14.0 LUFS` / `-1.0 dBTP`.
      - `sfx_bus_48khz.wav`: isolated procedural SFX bus bounded to `[-22.0, -20.0] dB` (WCAG 2.2 SC 1.4.7).
      - `me_stem_48khz.wav`: music bed at `-20.0 dB` ducking headroom + synced SFX (zero narration).

    Pads and trims all stems to exact master duration, verifies every stem via `ffprobe`,
    and writes `stems_manifest.json` with SHA-256 checksums and stream metadata.
    """
    validated_music_db, sfx_min_db, sfx_max_db, dest_dir, tl_path, m_path, ref_path = _am_validate_dubbing_stem_params(
        out_dir=out_dir, timeline_path=timeline_path, music_path=music_path, reference_media=reference_media,
        music_db=music_db, standard=standard, sfx_gain_bounds_db=sfx_gain_bounds_db, base_dir=base_dir,
    )
    eff_voice_base = base_dir if voice_base_dir is _UNSET_BASE_DIR else voice_base_dir

    with tempfile.TemporaryDirectory(prefix="stems_pcm_") as tmp_dir_str:
        tmp_dir = Path(tmp_dir_str)
        v_path, _ = _prepare_voice_input(
            voice_path, tmp_dir, label="voice_path", base_dir=eff_voice_base,
            force_pcm=voice_pcm, out_name="voice_24k.wav",
        )
        dub_v_path: Path | None = None
        if dub_voice_path is not None:
            dub_v_path, _ = _prepare_voice_input(
                dub_voice_path, tmp_dir, label="dub_voice_path", base_dir=base_dir,
                force_pcm=voice_pcm, out_name="dub_voice_24k.wav",
            )
        return _export_dubbing_stems_impl(
            v_path=v_path, dest_dir=dest_dir, tl_path=tl_path, m_path=m_path, ref_path=ref_path,
            sounds=sounds, validated_music_db=validated_music_db, duration=duration, standard=standard,
            sfx_min_db=sfx_min_db, sfx_max_db=sfx_max_db, duration_tolerance_s=duration_tolerance_s,
            base_dir=base_dir, timeout=timeout, probe_timeout=probe_timeout, dub_v_path=dub_v_path,
            include_dub_guide=include_dub_guide, ensure_assets=ensure_assets, tts_mastering=tts_mastering,
        )


def _resolve_dubbing_stem_cues(
    *,
    tl_path: Path | None,
    sounds: Sequence[Mapping] | None,
    dest_dir: Path,
    sfx_min_db: float,
    sfx_max_db: float,
    base_dir: str | Path | None,
    ensure_assets: bool,
) -> list[dict]:
    """Load, validate, and synthesize procedural SFX cues for dubbing stem rendering."""
    raw_cues: list[Mapping] = []
    if tl_path is not None:
        raw_cues.extend(read_json_file(tl_path).get("sounds") or [])
    if sounds is not None:
        raw_cues.extend(sounds)

    validated_cues: list[dict] = []
    for idx, ev in enumerate(raw_cues):
        t_val = _validate_timestamp(ev["t"], label=f"sounds[{idx}].t")
        raw_gain = _validate_gain_db(ev.get("gain_db", SFX_PRESETS["transition"]["gain_db"]), label=f"sounds[{idx}].gain_db")
        cue_file_raw = ev.get("file")
        preset_raw = str(ev.get("preset") or "")
        preset_key = _normalize_preset_key(preset_raw, file_hint=str(cue_file_raw or ""))
        if not cue_file_raw:
            default_cand = SFX_DIR / SFX_PRESETS[preset_key]["file"]
            if base_dir is not None and not default_cand.resolve().is_relative_to(Path(base_dir).resolve()):
                cue_file_raw = str(dest_dir / ".sfx_cache" / SFX_PRESETS[preset_key]["file"])
            else:
                cue_file_raw = str(default_cand)
        cue_p = _validate_safe_path(cue_file_raw, label=f"sounds[{idx}].file", base_dir=base_dir)
        if not cue_p.is_file() and tl_path is not None and not Path(cue_file_raw).is_absolute():
            alt = _validate_safe_path(tl_path.parent / cue_file_raw, label=f"sounds[{idx}].file", base_dir=base_dir)
            if alt.is_file():
                cue_p = alt
        if not cue_p.is_file() and ensure_assets and (
            bool(preset_raw)
            or not ev.get("file")
            or cue_p.name in _KNOWN_SFX_FILENAMES
            or cue_p.stem.lower() in SFX_PRESETS
            or cue_p.stem.lower() in _PRESET_SYNTH_ALIASES
        ):
            cue_p = ensure_sfx_asset(cue_p, preset_name=preset_key, sample_rate=DUBBING_STEM_SAMPLE_RATE)
        if not cue_p.is_file():
            raise FileNotFoundError(f"Missing SFX asset for cue {idx}: {cue_p}")
        validated_cues.append({
            "t": t_val,
            "file": cue_p,
            "gain_db": max(sfx_min_db, min(sfx_max_db, raw_gain)),
            "preset": preset_key,
        })
    return validated_cues


def _measure_wav_loudness_and_true_peak(
    wav_path: Path,
    *,
    timeout: float = DEFAULT_FFMPEG_TIMEOUT,
) -> tuple[float | None, float | None]:
    """Measure integrated loudness (LUFS) and true peak (dBTP) of a WAV file via FFmpeg ``ebur128``."""
    proc = run_subprocess(
        [
            *_ffmpeg_base_cmd(loglevel=None, vn=True),
            *_ffmpeg_local_input(safe_ffmpeg_io_path(wav_path, label="wav_path")),
            "-af", "ebur128=framelog=quiet:peak=true",
            "-f", "null", "-",
        ],
        check=True,
        on_error="raise",
        timeout=timeout,
    )
    return _parse_ebur128_lufs_and_true_peak(proc.stderr or "")


def _measure_wav_integrated_lufs(wav_path: Path, *, timeout: float = DEFAULT_FFMPEG_TIMEOUT) -> float | None:
    """Measure integrated loudness (LUFS) of a WAV file via FFmpeg ``ebur128``."""
    return _measure_wav_loudness_and_true_peak(wav_path, timeout=timeout)[0]


def _enforce_bg_stem_lufs_ceiling(
    wav_path: Path,
    *,
    max_lufs: float,
    timeout: float = DEFAULT_FFMPEG_TIMEOUT,
    safety_margin_db: float = 0.2,
) -> float | None:
    """Measure integrated LUFS of a background stem and atomically attenuate if above ``max_lufs``."""
    measured_lufs = _measure_wav_integrated_lufs(wav_path, timeout=timeout)
    if measured_lufs is None or measured_lufs <= max_lufs:
        return measured_lufs
    gain_db = (max_lufs - measured_lufs) - float(safety_margin_db)
    with atomic_temp_output(wav_path, prefix=f".{wav_path.stem}_lufs_att.", suffix=".wav") as tmp_wav:
        cmd = [
            *_ffmpeg_base_cmd(),
            *_ffmpeg_local_input(safe_ffmpeg_io_path(wav_path, label="wav_path")),
            "-vn",
            "-af", f"volume={gain_db:.4f}dB",
            *_am_dubbing_wav_out_args(safe_ffmpeg_io_path(tmp_wav, label="tmp_wav")),
        ]
        run_subprocess(cmd, check=True, on_error="raise", timeout=timeout)
    return _measure_wav_integrated_lufs(wav_path, timeout=timeout)


def _verify_and_hash_dubbing_stem(
    pair: tuple[str, Path],
    *,
    target_dur: float,
    duration_tolerance_s: float,
    probe_timeout: float,
    measure_timeout: float = DEFAULT_FFMPEG_TIMEOUT,
    max_true_peak_dbtp: float | None = None,
) -> tuple[str, dict[str, object]]:
    """Verify an exported dubbing stem WAV via ffprobe, measure LUFS & true peak, and compute SHA-256."""
    stem_id, wav_path = pair
    info = probe_audio_stream(wav_path, timeout=probe_timeout)
    errors: list[str] = []
    for field, expected in (
        ("codec_name", DUBBING_STEM_CODEC),
        ("sample_rate", DUBBING_STEM_SAMPLE_RATE),
        ("channels", DUBBING_STEM_CHANNELS),
    ):
        if info[field] != expected:
            errors.append(f"{field.removesuffix('_name')}={info[field]!r} != {expected!r}")
    dur_delta = abs(float(info["duration"]) - target_dur)
    if dur_delta > duration_tolerance_s:
        errors.append(f"duration={info['duration']:.4f}s differs from target {target_dur:.4f}s by {dur_delta:.4f}s")
    if errors:
        raise RuntimeError(f"Exported stem {stem_id} ({wav_path}) failed ffprobe verification: {'; '.join(errors)}")
    integrated_lufs, true_peak_dbtp = _measure_wav_loudness_and_true_peak(wav_path, timeout=measure_timeout)
    if integrated_lufs is not None and max_true_peak_dbtp is not None:
        if true_peak_dbtp is None or not math.isfinite(true_peak_dbtp):
            raise RuntimeError(
                f"Exported stem {stem_id} ({wav_path}) has unmeasurable true peak "
                f"(non-silent {integrated_lufs:.2f} LUFS; ceiling {float(max_true_peak_dbtp):.2f} dBTP)"
            )
        if true_peak_dbtp > float(max_true_peak_dbtp) + 1e-6:
            raise RuntimeError(
                f"Exported stem {stem_id} ({wav_path}) true peak {true_peak_dbtp:.2f} dBTP "
                f"exceeds ceiling {float(max_true_peak_dbtp):.2f} dBTP"
            )
    eff_tp = (
        round(true_peak_dbtp, 2)
        if (integrated_lufs is not None and true_peak_dbtp is not None and math.isfinite(true_peak_dbtp))
        else None
    )
    return stem_id, {
        "stem_id": stem_id,
        "filename": wav_path.name,
        "sha256": sha256_file(wav_path),
        "codec": info["codec_name"],
        "sample_rate_hz": info["sample_rate"],
        "channels": info["channels"],
        "bit_depth": info["bit_depth"] or DUBBING_STEM_BIT_DEPTH,
        "duration_s": round(float(info["duration"]), 4),
        "size_bytes": wav_path.stat().st_size,
        "integrated_lufs": round(integrated_lufs, 2) if integrated_lufs is not None else None,
        "true_peak_dbtp": eff_tp,
    }


def _verify_wcag_stem_separation(
    stem_records: dict[str, dict[str, object]],
    *,
    target_lufs: float,
) -> None:
    """Enforce WCAG 2.2 AAA SC 1.4.7 (>= 20.0 dB speech-to-background separation) on bg stems."""
    min_sep_db = abs(float(WCAG_BG_HEADROOM_DB))
    dialogue_ref_raw = stem_records["dialogue_ar_iq"].get("integrated_lufs")
    ref_speech_lufs = float(dialogue_ref_raw) if isinstance(dialogue_ref_raw, (int, float)) else target_lufs
    for bg_stem_id in ("sfx_bus_48khz", "me_stem_48khz"):
        bg_lufs_raw = stem_records[bg_stem_id].get("integrated_lufs")
        if bg_lufs_raw is None:
            stem_records[bg_stem_id]["wcag_separation_db"] = None
            continue
        bg_lufs_val = float(bg_lufs_raw)
        sep_db = round(ref_speech_lufs - bg_lufs_val, 2)
        stem_records[bg_stem_id]["wcag_separation_db"] = sep_db
        if (ref_speech_lufs - bg_lufs_val) < min_sep_db - 1e-6:
            raise RuntimeError(
                f"WCAG 2.2 AAA SC 1.4.7 separation gate failed for {bg_stem_id}: "
                f"measured {bg_lufs_val:.2f} LUFS vs dialogue {ref_speech_lufs:.2f} LUFS "
                f"(separation {sep_db:.2f} dB < {min_sep_db:.1f} dB)"
            )


def _am_build_stems_manifest(
    *,
    target_spec: Mapping[str, object],
    eff_me_music_db: float,
    sfx_min_db: float,
    sfx_max_db: float,
    target_dur: float,
    sfx_cue_count: int,
    has_music_bed: bool,
    stem_records: dict[str, dict[str, object]],
) -> dict[str, object]:
    return {
        "schema_version": "1.0.0",
        "spec": {
            "codec": DUBBING_STEM_CODEC,
            "sample_rate_hz": DUBBING_STEM_SAMPLE_RATE,
            "bit_depth": DUBBING_STEM_BIT_DEPTH,
            "channels": DUBBING_STEM_CHANNELS,
            "channel_layout": "stereo",
            "loudness_target_lufs": target_spec["lufs"],
            "true_peak_max_dbtp": target_spec["tp"],
            "ducking_headroom_db": eff_me_music_db,
            "sfx_gain_bounds_db": [sfx_min_db, sfx_max_db],
        },
        "target_duration_s": round(target_dur, 4),
        "sfx_cue_count": sfx_cue_count,
        "has_music_bed": has_music_bed,
        "stems": stem_records,
    }


def _am_verify_and_write_stems_manifest(
    *,
    dest_dir: Path,
    exported_pairs: list[tuple[str, Path]],
    target_spec: Mapping[str, object],
    target_lufs: float,
    eff_me_music_db: float,
    sfx_min_db: float,
    sfx_max_db: float,
    target_dur: float,
    sfx_cue_count: int,
    has_music_bed: bool,
    duration_tolerance_s: float,
    probe_timeout: float,
    timeout: float,
) -> dict[str, object]:
    verify_fn = functools.partial(
        _verify_and_hash_dubbing_stem,
        target_dur=target_dur, duration_tolerance_s=duration_tolerance_s,
        probe_timeout=probe_timeout, measure_timeout=timeout,
        max_true_peak_dbtp=float(target_spec["tp"]),
    )
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(4, len(exported_pairs)))) as pool:
        stem_records: dict[str, dict[str, object]] = dict(pool.map(verify_fn, exported_pairs))
    _verify_wcag_stem_separation(stem_records, target_lufs=target_lufs)
    manifest = _am_build_stems_manifest(
        target_spec=target_spec, eff_me_music_db=eff_me_music_db,
        sfx_min_db=sfx_min_db, sfx_max_db=sfx_max_db, target_dur=target_dur,
        sfx_cue_count=sfx_cue_count, has_music_bed=has_music_bed, stem_records=stem_records,
    )
    manifest_path = dest_dir / "stems_manifest.json"
    atomic_write_json(manifest_path, manifest)
    return {"out_dir": dest_dir, "manifest_path": manifest_path, "manifest": manifest, "stems": dict(exported_pairs)}


def _export_dubbing_stems_impl(
    *,
    v_path: Path, dest_dir: Path, tl_path: Path | None, m_path: Path | None,
    ref_path: Path | None, sounds: Sequence[Mapping] | None, validated_music_db: float,
    duration: float | None, standard: str, sfx_min_db: float, sfx_max_db: float,
    duration_tolerance_s: float, base_dir: str | Path | None, timeout: float,
    probe_timeout: float, dub_v_path: Path | None, include_dub_guide: bool,
    ensure_assets: bool, tts_mastering: bool = False,
) -> dict[str, object]:
    target_dur = (
        _am_parse_positive_duration(duration, label="duration")
        if duration is not None
        else probe_media_duration(ref_path or v_path, timeout=probe_timeout)
    )
    validated_cues = _resolve_dubbing_stem_cues(
        tl_path=tl_path, sounds=sounds, dest_dir=dest_dir,
        sfx_min_db=sfx_min_db, sfx_max_db=sfx_max_db, base_dir=base_dir, ensure_assets=ensure_assets,
    )
    eff_me_music_db = (
        resolve_music_headroom_db(
            requested_music_db=validated_music_db, has_sfx=True,
            tension_events=validated_cues, wcag_headroom_db=WCAG_BG_HEADROOM_DB,
        )[0]
        if m_path is not None
        else validated_music_db
    )
    dest_dir.mkdir(parents=True, exist_ok=True)
    dialogue_wav = dest_dir / DUBBING_STEM_FILENAMES["dialogue_ar_iq"]
    sfx_wav = dest_dir / DUBBING_STEM_FILENAMES["sfx_bus_48khz"]
    me_wav = dest_dir / DUBBING_STEM_FILENAMES["me_stem_48khz"]
    dub_en_wav = dest_dir / DUBBING_STEM_FILENAMES["dub_en_guide"]
    target_spec = LOUDNESS_TARGETS[standard]
    target_lufs = float(target_spec["lufs"])
    bg_target_ceiling_lufs = target_lufs + float(WCAG_BG_HEADROOM_DB)
    dialogue_kwargs = {
        "duration": target_dur, "lufs": target_spec["lufs"], "tp": target_spec["tp"],
        "timeout": timeout, "tts_mastering": tts_mastering,
    }

    def _render_sfx_and_me() -> None:
        _render_sfx_bus_stem(validated_cues, sfx_wav, duration=target_dur, timeout=timeout)
        _enforce_bg_stem_lufs_ceiling(sfx_wav, max_lufs=bg_target_ceiling_lufs, timeout=timeout)
        _render_me_stem(
            sfx_wav, me_wav, music_path=m_path, music_db=eff_me_music_db,
            duration=target_dur, timeout=timeout, tension_events=validated_cues if m_path is not None else None,
        )
        _enforce_bg_stem_lufs_ceiling(me_wav, max_lufs=bg_target_ceiling_lufs, timeout=timeout)

    exported_pairs: list[tuple[str, Path]] = [
        ("dialogue_ar_iq", dialogue_wav), ("sfx_bus_48khz", sfx_wav), ("me_stem_48khz", me_wav),
    ]
    render_tasks: list[tuple[object, tuple, dict]] = [
        (_render_dialogue_stem, (v_path, dialogue_wav), dialogue_kwargs),
        (_render_sfx_and_me, (), {}),
    ]
    if dub_v_path is not None:
        render_tasks.append((_render_dialogue_stem, (dub_v_path, dub_en_wav), dialogue_kwargs))
        exported_pairs.append(("dub_en_guide", dub_en_wav))
    elif include_dub_guide:
        render_tasks.append((run_subprocess, (_build_silent_wav_cmd(dub_en_wav, target_dur),), {"check": True, "on_error": "raise", "timeout": timeout}))
        exported_pairs.append(("dub_en_guide", dub_en_wav))

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(3, os.cpu_count() or 2, len(render_tasks)))) as pool:
        for fut in [pool.submit(fn, *fn_args, **fn_kwargs) for fn, fn_args, fn_kwargs in render_tasks]:
            fut.result()

    measured_dialogue_lufs = _measure_wav_integrated_lufs(dialogue_wav, timeout=timeout)
    if measured_dialogue_lufs is not None:
        eff_bg_ceiling_lufs = min(bg_target_ceiling_lufs, measured_dialogue_lufs + float(WCAG_BG_HEADROOM_DB))
        if eff_bg_ceiling_lufs < bg_target_ceiling_lufs:
            _enforce_bg_stem_lufs_ceiling(sfx_wav, max_lufs=eff_bg_ceiling_lufs, timeout=timeout)
            _enforce_bg_stem_lufs_ceiling(me_wav, max_lufs=eff_bg_ceiling_lufs, timeout=timeout)

    return _am_verify_and_write_stems_manifest(
        dest_dir=dest_dir, exported_pairs=exported_pairs, target_spec=target_spec, target_lufs=target_lufs,
        eff_me_music_db=eff_me_music_db, sfx_min_db=sfx_min_db, sfx_max_db=sfx_max_db, target_dur=target_dur,
        sfx_cue_count=len(validated_cues), has_music_bed=m_path is not None,
        duration_tolerance_s=duration_tolerance_s, probe_timeout=probe_timeout, timeout=timeout,
    )


def _normalize_mla_lang(dub_lang: str) -> tuple[str, str]:
    """Validate and normalize `--dub-lang` into `(bcp47_tag, iso_639_2_code)`."""
    raw = str(dub_lang or "").strip()
    if not _MLA_LANG_RE.match(raw):
        raise ValueError(f"Invalid --dub-lang {dub_lang!r}; expected ISO-639 code such as 'en', 'eng', 'ar-IQ', or 'fr'")
    parts = raw.split("-", 1)
    primary = parts[0].lower()
    bcp47 = f"{primary}-{parts[1].upper()}" if len(parts) == 2 else primary
    iso2 = _ISO639_1_TO_2.get(primary, primary if len(primary) == 3 else "und")
    return bcp47, iso2


MLA_PREMIX_GAIN_MIN_DB = -30.0
MLA_PREMIX_GAIN_MAX_DB = 36.0
_EBUR128_SILENCE_FLOOR_LUFS = -69.9


def _parse_ebur128_lufs_and_true_peak(stderr_text: str) -> tuple[float | None, float | None]:
    """Extract ``(integrated_lufs, true_peak_dbtp)`` from FFmpeg ``ebur128`` Summary stderr.

    Returns ``None`` for missing, non-finite, or digital-silence (``<= -69.9 LUFS``) readings.
    """
    err = stderr_text or ""
    idx = err.rfind("Summary:")
    tail = err[idx:] if idx >= 0 else err
    lufs: float | None = None
    m_i = re.search(r"I:\s+(-?[\d.]+|-?inf|nan)\s+LUFS", tail, re.IGNORECASE)
    if m_i:
        try:
            val_i = float(m_i.group(1))
            if math.isfinite(val_i) and val_i > _EBUR128_SILENCE_FLOOR_LUFS:
                lufs = val_i
        except ValueError:
            lufs = None
    true_peak: float | None = None
    m_tp = re.search(r"Peak:\s+(-?[\d.]+|-?inf|nan)\s+dBFS", tail, re.IGNORECASE)
    if m_tp:
        try:
            val_tp = float(m_tp.group(1))
            if math.isfinite(val_tp):
                true_peak = val_tp
        except ValueError:
            true_peak = None
    return lufs, true_peak


def _parse_ebur128_integrated_lufs(stderr_text: str) -> float | None:
    """Extract integrated loudness (``I: <val> LUFS``) from FFmpeg ``ebur128`` stderr."""
    return _parse_ebur128_lufs_and_true_peak(stderr_text)[0]


def _build_pre_loudnorm_conditioning_chain(
    *,
    use_soxr: bool | None = None,
    pre_loudnorm_gain_db: float = 0.0,
    include_limiter: bool = True,
) -> str:
    """Build the canonical 48 kHz stereo float pre-loudnorm conditioning chain.

    Applies ``_mix_format_filter`` (48 kHz resample + stereo float upmix) strictly before any
    linear gain or safety limiter so Pass 1 and Pass 2 share the exact ``-3.01 dB`` mono-to-stereo pan law.
    """
    stages = [_mix_format_filter(use_soxr=use_soxr)]
    if abs(float(pre_loudnorm_gain_db)) >= 0.005:
        stages.append(f"volume={float(pre_loudnorm_gain_db):.2f}dB")
    if include_limiter:
        stages.append(PREMIX_SAFETY_LIMITER_FILTER)
    return ",".join(stages)


def probe_voice_alignment_gain_db(
    voice_path: str | Path,
    *,
    target_lufs: float = -14.0,
    use_soxr: bool | None = None,
    tts_mastering: bool = False,
    voice_pcm: bool = False,
    base_dir: str | Path | None = None,
    pad_duration_s: float | None = None,
    timeout: float = DEFAULT_FFMPEG_TIMEOUT,
) -> float:
    """Probe pre-dynamics voice integrated loudness via ``ebur128`` (48 kHz stereo + optional EQ/deesser)
    and return a bounded linear gain in ``[-30.0, +36.0] dB`` (or ``0.0 dB`` for silent/unmeasurable inputs).

    For high-crest dry inputs (``tts_mastering=False``) whose projected peak exceeds the ``-3.0 dBFS``
    pre-mix safety limiter ceiling, refines the gain against post-limiter integrated loudness so brief
    plosive bursts do not pull Pass-1 ``input_i`` down into dynamic ``loudnorm`` fallback.
    """
    voice_p = (
        validate_contained_path(voice_path, base_dir, label="voice_path")
        if base_dir is not None
        else _validate_safe_path(voice_path, label="voice_path")
    )
    pre_dyn = (
        ",".join(_build_tts_predynamics_stages(use_soxr=use_soxr))
        if tts_mastering
        else _build_pre_loudnorm_conditioning_chain(use_soxr=use_soxr, pre_loudnorm_gain_db=0.0, include_limiter=False)
    )
    pad_stage = [f"apad=whole_dur={float(pad_duration_s):.6f}"] if (pad_duration_s is not None and pad_duration_s > 0.0) else []
    pcm_in_args = _raw_pcm_ffmpeg_input_args() if _is_raw_pcm_input(voice_p, voice_pcm=voice_pcm) else []
    safe_voice = safe_ffmpeg_io_path(voice_p, label="voice_path")
    cmd = [
        *_ffmpeg_base_cmd(loglevel=None),
        *_ffmpeg_local_input(safe_voice, pre_args=pcm_in_args),
        "-vn", "-af", ",".join([pre_dyn, *pad_stage, "ebur128=framelog=quiet:peak=true"]),
        "-f", "null", "-",
    ]
    proc = run_subprocess(cmd, check=True, on_error="raise", timeout=timeout)
    if proc is None:
        return 0.0
    measured_i, measured_tp = _parse_ebur128_lufs_and_true_peak(proc.stderr or "")
    if measured_i is None:
        return 0.0
    clamped = max(MLA_PREMIX_GAIN_MIN_DB, min(MLA_PREMIX_GAIN_MAX_DB, float(target_lufs) - measured_i))
    if not tts_mastering and measured_tp is not None and (measured_tp + clamped) > -3.0:
        for _ in range(2):
            cond = _build_pre_loudnorm_conditioning_chain(use_soxr=use_soxr, pre_loudnorm_gain_db=clamped, include_limiter=True)
            p_ref = run_subprocess(
                [
                    *_ffmpeg_base_cmd(loglevel=None),
                    *_ffmpeg_local_input(safe_voice, pre_args=pcm_in_args),
                    "-vn", "-af", ",".join([cond, *pad_stage, "ebur128=framelog=quiet"]),
                    "-f", "null", "-",
                ],
                check=True, on_error="raise", timeout=timeout,
            )
            post_i = _parse_ebur128_integrated_lufs((p_ref.stderr or "") if p_ref is not None else "")
            if post_i is None:
                break
            delta = float(target_lufs) - post_i
            if delta <= 0.5:
                break
            clamped = max(MLA_PREMIX_GAIN_MIN_DB, min(MLA_PREMIX_GAIN_MAX_DB, clamped + delta))
    return round(clamped, 2)


def build_mla_standalone_export_cmd(
    dub_voice_path: str | Path, out_path: str | Path, *,
    dub_lang: str = "en", me_stem_path: str | Path | None = None,
    standard: str = "youtube", me_gain_db: float = 0.0, voice_align_db: float = 0.0,
    audio_bitrate: str = "256k", use_soxr: bool | None = None, tts_mastering: bool = False,
    measured_loudnorm: Mapping[str, object] | None = None, pass1_only: bool = False,
    apply_loudnorm: bool = True, pad_duration_s: float | None = None,
    trim_duration_s: float | None = None,
) -> list[str]:
    """Build an FFmpeg command for standalone YouTube Studio Multi-Language Audio (MLA)
    track export with pre-dynamics linear voice alignment, sidechain ducking, two-pass
    linear loudnorm, and `-1.5 dBTP` AAC-LC delivery headroom."""
    if standard not in LOUDNESS_TARGETS:
        raise ValueError(f"Unsupported loudness standard {standard!r}")
    bcp47, iso2 = _normalize_mla_lang(dub_lang)
    target = LOUDNESS_TARGETS[standard]
    gain = _validate_gain_db(me_gain_db, label="me_gain_db")
    if isinstance(voice_align_db, bool) or not isinstance(voice_align_db, (int, float)) or not math.isfinite(float(voice_align_db)):
        raise ValueError(f"voice_align_db must be a finite number, got {voice_align_db!r}")
    align_db = max(MLA_PREMIX_GAIN_MIN_DB, min(MLA_PREMIX_GAIN_MAX_DB, float(voice_align_db)))
    dub_p = _validate_safe_path(dub_voice_path, label="dub_voice_path")
    me_p = _validate_safe_path(me_stem_path, label="me_stem_path") if me_stem_path is not None else None
    out_p = Path(os.devnull) if pass1_only else _validate_safe_path(out_path, label="out_path")

    eff_tp = _effective_true_peak_dbtp(float(target["tp"]), aac_headroom=True)
    mix_fmt = f"{_resample_48k_filter(use_soxr=use_soxr)},aformat=sample_fmts=fltp:channel_layouts=stereo"
    dub_chain = _build_voice_prep_chain(use_soxr=use_soxr, tts_mastering=tts_mastering, voice_align_db=align_db)
    ln = (
        _build_loudnorm_filter(
            target_lufs=float(target["lufs"]), true_peak_dbtp=eff_tp, lra=float(MLA_AUDIO_SPEC["loudness_lra"]),
            measured_loudnorm=None if pass1_only else measured_loudnorm,
            print_format="json" if pass1_only else None,
        )
        if (pass1_only or apply_loudnorm)
        else None
    )
    post_parts: list[str] = [f"apad=whole_dur={float(pad_duration_s):.6f}"] if (pad_duration_s and pad_duration_s > 0.0) else []
    if pass1_only:
        if ln is not None:
            post_parts.append(ln)
    else:
        post_parts.extend([ln, mix_fmt, AAC_PEAK_LIMITER_FILTER] if ln is not None else [AAC_PEAK_LIMITER_FILTER, mix_fmt])
        if trim_duration_s and trim_duration_s > 0.0:
            post_parts.extend([f"atrim=0:{float(trim_duration_s):.6f}", "asetpts=PTS-STARTPTS"])

    cmd: list[str] = [*_ffmpeg_base_cmd(loglevel=None), *_ffmpeg_local_input(safe_ffmpeg_io_path(dub_p, label="dub_voice_path"))]
    if me_p is not None:
        cmd.extend(_ffmpeg_local_input(safe_ffmpeg_io_path(me_p, label="me_stem_path")))
        filt = (
            f"[0:a]{dub_chain},asplit=2[vfg][vkey_raw];[vkey_raw]apad[vkey];"
            f"[1:a]{mix_fmt},volume={gain:.2f}dB,{WCAG_BG_LIMITER_FILTER}[me];"
            "[me][vkey]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=400[me_duck];"
            f"[vfg][me_duck]amix=inputs=2:duration=longest:normalize=0[mixed];[mixed]{','.join(post_parts)}[outa]"
        )
        cmd.extend(["-vn", "-filter_complex", filt, "-map", "[outa]"])
    else:
        cmd.extend(["-vn", "-af", ",".join([dub_chain, *post_parts])])

    if pass1_only:
        return cmd + ["-f", "null", "-"]
    cmd.extend([
        "-c:a", str(MLA_AUDIO_SPEC["codec"]), "-profile:a", str(MLA_AUDIO_SPEC["audio_profile"]),
        "-b:a", str(audio_bitrate), "-ar", str(DUBBING_STEM_SAMPLE_RATE), "-ac", str(DUBBING_STEM_CHANNELS),
        "-map_metadata", "-1", "-metadata:s:a:0", f"language={iso2}", "-metadata:s:a:0", f"title=Dub ({bcp47})",
    ])
    if out_p.suffix.lower() != ".aac":
        cmd.extend(["-use_editlist", "0", "-movflags", "+faststart+negative_cts_offsets"])
    cmd.append(safe_ffmpeg_io_path(out_p, label="out_path"))
    return cmd


def _am_run_mla_two_pass_loudnorm(
    *,
    effective_dub: Path,
    dest: Path,
    bcp47: str,
    me_stem_path: str | Path | None,
    standard: str,
    target_lufs: float,
    me_gain_db: float,
    audio_bitrate: str,
    soxr_enabled: bool,
    tts_mastering: bool,
    timeout: float,
) -> tuple[float, dict[str, float] | None]:
    dub_dur = _probe_audio_duration_safe(effective_dub)
    me_dur = _probe_audio_duration_safe(Path(me_stem_path)) if me_stem_path is not None else None
    probed_durs = [d for d in (dub_dur, me_dur) if d is not None and math.isfinite(d) and d > 0.0]
    effective_dur = max(probed_durs) if probed_durs else dub_dur
    dub_pad_s = LOUDNORM_SHORT_CLIP_PAD_S if (dub_dur is not None and dub_dur < MIN_LOUDNORM_DURATION_S) else None
    out_is_short = effective_dur is not None and effective_dur < MIN_LOUDNORM_DURATION_S
    mix_pad_s = LOUDNORM_SHORT_CLIP_PAD_S if out_is_short else None

    voice_align_db = probe_voice_alignment_gain_db(
        effective_dub, target_lufs=target_lufs, use_soxr=soxr_enabled,
        tts_mastering=tts_mastering, pad_duration_s=dub_pad_s, timeout=timeout,
    )
    common_kw = dict(
        dub_lang=bcp47, me_stem_path=me_stem_path, standard=standard, me_gain_db=me_gain_db,
        voice_align_db=voice_align_db, audio_bitrate=audio_bitrate, use_soxr=soxr_enabled,
        tts_mastering=tts_mastering,
    )
    pass1_cmd = build_mla_standalone_export_cmd(effective_dub, dest, pass1_only=True, pad_duration_s=mix_pad_s, **common_kw)
    p1 = run_subprocess(pass1_cmd, check=True, on_error="raise", timeout=timeout)
    measured = _am_extract_valid_loudnorm(p1.stderr or "")
    pass2_cmd = build_mla_standalone_export_cmd(
        effective_dub, dest, measured_loudnorm=measured, pass1_only=False, apply_loudnorm=measured is not None,
        pad_duration_s=mix_pad_s if measured is not None else None,
        trim_duration_s=effective_dur if (out_is_short and measured is not None) else None,
        **common_kw,
    )
    run_subprocess(pass2_cmd, check=True, on_error="raise", timeout=timeout)
    return voice_align_db, measured


def export_mla_audio_track(
    dub_voice_path: str | Path,
    out_path: str | Path | None = None,
    *,
    dub_lang: str = "en",
    me_stem_path: str | Path | None = None,
    standard: str = "youtube",
    me_gain_db: float = 0.0,
    audio_bitrate: str = "256k",
    use_soxr: bool | None = None,
    tts_mastering: bool = False,
    voice_pcm: bool = False,
    episode_slug: str = DEFAULT_EPISODE_SLUG,
    timeout: float = DEFAULT_FFMPEG_TIMEOUT,
) -> dict[str, object]:
    """Export a standalone YouTube Studio Multi-Language Audio (MLA) track using a lightweight
    pre-mix ``ebur128`` speech alignment probe and a single two-pass linear EBU R128 loudnorm
    stage on the post-ducking mixed bus (`-14.0 LUFS` / `<= -1.0 dBTP`)."""
    bcp47, iso2 = _normalize_mla_lang(dub_lang)
    target = LOUDNESS_TARGETS[standard] if standard in LOUDNESS_TARGETS else None
    if target is None:
        raise ValueError(f"Unsupported loudness standard {standard!r}")
    dest = (
        _validate_safe_path(out_path, label="out_path")
        if out_path is not None
        else resolve_episode_dist_dir(episode_slug) / f"mla_audio_{bcp47.lower()}.m4a"
    )
    safe_ffmpeg_io_path(dest, label="out_path")
    dest.parent.mkdir(parents=True, exist_ok=True)

    soxr_enabled = _resolve_soxr_flag(use_soxr)
    tmp_dir: tempfile.TemporaryDirectory[str] | None = None
    effective_dub = Path(dub_voice_path)
    try:
        if _is_raw_pcm_input(effective_dub, voice_pcm=voice_pcm):
            tmp_dir = tempfile.TemporaryDirectory(prefix="mla_tts_")
            effective_dub = _wrap_gemini_pcm_default(effective_dub, Path(tmp_dir.name) / "dub_gemini_24k.wav")
        voice_align_db, measured = _am_run_mla_two_pass_loudnorm(
            effective_dub=effective_dub, dest=dest, bcp47=bcp47, me_stem_path=me_stem_path,
            standard=standard, target_lufs=float(target["lufs"]), me_gain_db=me_gain_db,
            audio_bitrate=audio_bitrate, soxr_enabled=soxr_enabled, tts_mastering=bool(tts_mastering),
            timeout=timeout,
        )
    finally:
        if tmp_dir is not None:
            tmp_dir.cleanup()

    return {
        "out_path": str(dest), "dub_lang": bcp47, "iso_639_2": iso2,
        "codec": str(MLA_AUDIO_SPEC["codec"]), "audio_profile": str(MLA_AUDIO_SPEC["audio_profile"]),
        "audio_bitrate": str(audio_bitrate), "sample_rate": DUBBING_STEM_SAMPLE_RATE,
        "channels": DUBBING_STEM_CHANNELS, "target_lufs": float(target["lufs"]),
        "true_peak_dbtp": float(target["tp"]), "voice_align_db": voice_align_db,
        "two_pass_loudnorm": measured is not None, "pass1_measured": measured,
        "used_me_stem": me_stem_path is not None, "tts_mastering": bool(tts_mastering),
    }


def _am_build_concat_filter_args(
    safe_inputs: list[str],
    durations: Sequence[float] | None,
    *,
    eff_fps: int,
    xfade_dur: float,
    post_vf: str | None,
) -> list[str]:
    if len(safe_inputs) == 1:
        single_vf = f"fps={eff_fps},settb=1/60000,setpts=PTS-STARTPTS"
        return ["-vf", f"{single_vf},{post_vf}" if post_vf is not None else single_vf]
    if durations is None or len(durations) != len(safe_inputs):
        raise ValueError("durations must be provided with the same length as video_paths for multi-chapter concat")
    offsets, _ = compute_chapter_offsets(durations, xfade_dur=xfade_dur)
    min_xfade_s = max(1.0 / float(eff_fps), 0.0005)
    eff_xfades = [
        min(float(xfade_dur), float(durations[i - 1]) * 0.5, float(durations[i]) * 0.5)
        for i in range(1, len(safe_inputs))
    ]
    filters = [f"[{idx}:v]fps={eff_fps},settb=1/60000,setpts=PTS-STARTPTS[vin{idx}]" for idx in range(len(safe_inputs))]
    if all(d < min_xfade_s for d in eff_xfades):
        concat_inputs = "".join(f"[vin{idx}]" for idx in range(len(safe_inputs)))
        filters.append(f"{concat_inputs}concat=n={len(safe_inputs)}:v=1:a=0[vout]")
    else:
        cur_label = "[vin0]"
        for i, eff_xfade in enumerate(eff_xfades, start=1):
            next_label = f"[v{i}]" if i < len(safe_inputs) - 1 else "[vout]"
            if eff_xfade < min_xfade_s:
                filters.append(f"{cur_label}[vin{i}]concat=n=2:v=1:a=0{next_label}")
            else:
                filters.append(f"{cur_label}[vin{i}]xfade=transition=fade:duration={eff_xfade:.3f}:offset={offsets[i]:.3f}{next_label}")
            cur_label = next_label
    out_map = "[vout]"
    if post_vf is not None:
        filters.append(f"[vout]{post_vf}[vout_bt709]")
        out_map = "[vout_bt709]"
    return ["-filter_complex", ";".join(filters), "-map", out_map]


def build_concat_chapters_cmd(
    video_paths: Sequence[str | Path],
    out_path: str | Path,
    durations: Sequence[float] | None = None,
    xfade_dur: float = 0.45,
    mezzanine_codec: str = "ffv1",
    delivery: bool = False,
    crf: int = 16,
    preset: str = "slow",
    fps: int = 60,
    input_color_space: str | None = None,
    input_color_range: str | None = None,
    profile: str | None = None,
    codec: str | None = None,
    width: int | None = None,
    height: int | None = None,
) -> list[str]:
    """Construct a chapter-concatenation FFmpeg command normalizing fps/timebase before `concat` (hard cuts) or `xfade`."""
    if not video_paths:
        raise ValueError("video_paths must contain at least one chapter video")
    if not delivery and mezzanine_codec not in MEZZANINE_CODECS:
        raise ValueError(f"Unsupported mezzanine_codec {mezzanine_codec!r}; expected one of {MEZZANINE_CODECS}")

    spec: Mapping[str, object] | None = get_export_profile(profile) if (delivery and profile is not None) else None
    eff_fps = int(spec["fps"]) if spec is not None else int(fps)
    if eff_fps <= 0:
        raise ValueError(f"fps must be positive, got {eff_fps!r}")

    safe_inputs = [
        safe_ffmpeg_io_path(_validate_safe_path(vp, label=f"video_paths[{idx}]"), label=f"video_paths[{idx}]")
        for idx, vp in enumerate(video_paths)
    ]
    safe_out = safe_ffmpeg_io_path(_validate_safe_path(out_path, label="out_path"), label="out_path")

    target_pix_fmt = (
        str(spec["pix_fmt"])
        if spec is not None
        else ("yuv420p" if (delivery or mezzanine_codec not in ("ffv1", "prores")) else "yuv422p10le")
    )
    post_vf = (
        _build_video_filter_chain(
            width=int(spec["width"]) if spec is not None else None,
            height=int(spec["height"]) if spec is not None else None,
            fps=None, pix_fmt=target_pix_fmt,
            input_color_space=input_color_space, input_color_range=input_color_range,
        )
        if delivery
        else _bt709_conversion_filter(target_pix_fmt, input_color_space, input_color_range=input_color_range)
    )

    cmd = _ffmpeg_base_cmd(hide_banner=False, loglevel=None)
    for vp in safe_inputs:
        cmd.extend(_ffmpeg_local_input(vp))
    cmd.extend(_am_build_concat_filter_args(safe_inputs, durations, eff_fps=eff_fps, xfade_dur=xfade_dur, post_vf=post_vf))

    if delivery:
        gop_frames = int(spec["gop_frames"]) if spec is not None else max(1, int(round(float(eff_fps) * 2.0)))
        v_args = _build_video_encoder_args(
            preset=str(preset if (spec is None or preset != "slow") else spec["preset"]),
            gop_frames=gop_frames, spec=spec,
            codec=codec if spec is not None else (codec or "h264"),
            crf=None if spec is not None else crf,
            width=width if spec is None else None,
            height=height if spec is None else None,
            fps=eff_fps if spec is None else None,
        )
        cmd.extend([*v_args, "-pix_fmt", target_pix_fmt, *_color_flags_for_spec(spec), *_build_mp4_muxer_flags(has_audio=False), safe_out])
    else:
        cmd.extend([*_MEZZANINE_CODEC_ARGS[mezzanine_codec], *BT709_COLOR_FLAGS, safe_out])
    return cmd


def concat_chapters_mezzanine(
    video_paths: Sequence[str | Path],
    out_path: str | Path,
    xfade_dur: float = 0.45,
    mezzanine_codec: str = "ffv1",
    delivery: bool = False,
    timeout: float = DEFAULT_FFMPEG_TIMEOUT,
    probe_timeout: float = DEFAULT_FFPROBE_TIMEOUT,
    profile: str | None = None,
    codec: str | None = None,
    fps: int = 60,
) -> Path:
    """Concatenate chapter renders into a lossless mezzanine (or single-pass delivery) with timeouts."""
    out_file = Path(out_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    if len(video_paths) > 1:
        probe_workers = min(8, len(video_paths))
        with concurrent.futures.ThreadPoolExecutor(max_workers=probe_workers) as pool:
            durations = list(pool.map(lambda vp: probe_media_duration(vp, timeout=probe_timeout), video_paths))
    else:
        durations = None
    in_color_space: str | None = None
    in_color_range: str | None = None
    in_width: int | None = None
    in_height: int | None = None
    if video_paths:
        try:
            v_probe = probe_media(video_paths[0], timeout=probe_timeout)
            v_st = v_probe.get("video") if isinstance(v_probe.get("video"), Mapping) else {}
            in_color_space = str(v_st.get("color_space") or "").strip().lower() or None
            in_color_range = str(v_st.get("color_range") or "").strip().lower() or None
            if v_st.get("width") and v_st.get("height"):
                in_width, in_height = int(v_st["width"]), int(v_st["height"])
        except Exception:
            try:
                in_color_space = probe_video_color_space(video_paths[0], timeout=probe_timeout) or None
            except Exception:
                in_color_space = None
            try:
                in_color_range = probe_video_color_range(video_paths[0], timeout=probe_timeout) or None
            except Exception:
                in_color_range = None
    cmd = build_concat_chapters_cmd(
        video_paths,
        out_file,
        durations=durations,
        xfade_dur=xfade_dur,
        mezzanine_codec=mezzanine_codec,
        delivery=delivery,
        fps=fps,
        input_color_space=in_color_space,
        input_color_range=in_color_range,
        profile=profile,
        codec=codec,
        width=in_width,
        height=in_height,
    )
    run_subprocess(cmd, cwd=str(REPO_ROOT), check=True, capture_output=False, on_error="raise", timeout=timeout)
    return out_file


# ---------------------------------------------------------------------------
# Loudness Mastering & Auto-Discovery
# ---------------------------------------------------------------------------

def discover_sfx_timeline(build_dir: str | Path | None = None) -> Path | None:
    """Auto-discover the exported master SFX timeline (`build/sfx.timeline.json`)
    if present and readable."""
    bdir = Path(build_dir) if build_dir is not None else Path(BUILD_DIR)
    cand = bdir / "sfx.timeline.json"
    if cand.is_file() and cand.stat().st_size > 0:
        return cand
    return None


def _load_timeline_sounds(timeline_path: str | Path | None) -> list[dict]:
    """Load sound cue dicts from an exported SFX timeline JSON (empty list if missing)."""
    if timeline_path is None:
        return []
    p = Path(timeline_path)
    if not p.is_file():
        return []
    try:
        payload = read_json_file(p)
    except Exception:
        return []
    if isinstance(payload, dict) and isinstance(payload.get("sounds"), list):
        return [ev for ev in payload["sounds"] if isinstance(ev, dict)]
    if isinstance(payload, list):
        return [ev for ev in payload if isinstance(ev, dict)]
    return []


def _am_resolve_safe_path(path: str | Path, base_dir: str | Path | None, label: str = "path") -> Path:
    return validate_contained_path(path, base_dir, label=label) if base_dir is not None else _validate_safe_path(path, label=label)


def _am_validate_positive_float(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"Invalid {name}: {value!r}")
    val = float(value)
    if not math.isfinite(val) or val <= 0.0:
        raise ValueError(f"{name} must be finite and > 0, got {value!r}")
    return val


def _am_validate_two_pass_args(
    pass_num: int | None = None,
    passlogfile: str | Path | None = None,
    *,
    two_pass: bool = False,
    crf: object = None,
    check_crf: bool = False,
) -> None:
    if pass_num is not None and pass_num not in (1, 2):
        raise ValueError(f"pass_num must be 1, 2, or None, got {pass_num!r}")
    if pass_num is not None and passlogfile is None:
        raise ValueError("passlogfile is required when pass_num is 1 or 2")
    if crf is not None and (two_pass or (check_crf and pass_num is not None)):
        raise ValueError("two_pass/pass_num cannot be combined with explicit crf; use profile/bitrate VBR instead")


def _am_validate_finalize_two_pass(two_pass: bool, codec: str, crf: object) -> None:
    if not two_pass:
        return
    if codec not in ("h264", "hevc"):
        raise ValueError(f"two_pass=True is only supported for 'h264' and 'hevc' codecs, got {codec!r}")
    _am_validate_two_pass_args(two_pass=True, crf=crf, check_crf=True)


def validate_contained_path(path: str | Path, base_dir: str | Path, label: str = "path") -> Path:
    """Resolve ``path`` against ``base_dir`` and reject traversal or symlinks escaping ``base_dir``."""
    base = Path(base_dir).resolve()
    raw = Path(path)
    candidate = (raw if raw.is_absolute() else base / raw).resolve()
    try:
        candidate.relative_to(base)
    except ValueError as exc:
        raise ValueError(f"Unsafe {label} {path!r}: resolves to {candidate}, outside allowed base directory {base}") from exc
    return candidate


def validate_gain_db(
    value: float,
    label: str = "gain_db",
    min_db: float = MIN_GAIN_DB,
    max_db: float = MAX_GAIN_DB,
) -> float:
    """Validate an audio gain value in dB: finite float within ``[min_db, max_db]``."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"Invalid {label}: expected finite number, got {value!r}")
    val = float(value)
    if not math.isfinite(val) or val < min_db or val > max_db:
        raise ValueError(f"Invalid {label}: {val} dB outside [{min_db}, {max_db}]")
    return val


def build_mix_cmd(
    voice: str | Path,
    sounds: Sequence[Mapping[str, object]],
    music: str | Path | None,
    music_db: float | None,
    dur: float,
    wav: str | Path,
    base_dir: str | Path | None = None,
    *,
    voice_base_dir: str | Path | None | object = _UNSET_BASE_DIR,
    use_soxr: bool | None = None,
    tts_mastering: bool = False,
    voice_pcm: bool = False,
    voice_align_db: float = 0.0,
    wcag_headroom_db: float | None = WCAG_BG_HEADROOM_DB,
) -> list[str]:
    """Build the canonical FFmpeg amix command writing 32-bit float WAV (``pcm_f32le``)
    with pre-mix voice alignment, deduplicated SFX, WCAG 2.2 SC 1.4.7 (-20 dB) background
    headroom enforcement, and true-peak limiting."""
    eff_voice_base = base_dir if voice_base_dir is _UNSET_BASE_DIR else voice_base_dir
    voice_s = str(_am_resolve_safe_path(voice, eff_voice_base, label="voice"))
    resample = _resample_48k_filter(use_soxr=use_soxr)
    pcm_in_args = _raw_pcm_ffmpeg_input_args() if _is_raw_pcm_input(voice_s, voice_pcm=voice_pcm) else []
    cmd: list[str] = [
        *_ffmpeg_base_cmd(hide_banner=False, loglevel=None),
        *_ffmpeg_local_input(safe_ffmpeg_io_path(voice_s, label="voice"), pre_args=pcm_in_args),
    ]
    graph: list[str] = []
    bg_labels: list[str] = []

    voice_prep = _build_voice_prep_chain(use_soxr=use_soxr, tts_mastering=tts_mastering, voice_align_db=voice_align_db)
    voice_pad = f"{voice_prep},apad=whole_dur={dur},atrim=0:{dur}"

    eff_music_db, per_stem_ceiling_db, ceiling_db = resolve_music_headroom_db(
        requested_music_db=music_db,
        has_sfx=bool(music and sounds),
        tension_events=None,
        wcag_headroom_db=wcag_headroom_db,
    )

    music_s: str | None = None
    music_gain = 0.0
    if music:
        music_gain = eff_music_db
        music_s = str(_am_resolve_safe_path(music, base_dir, label="music"))
        graph.append(f"[0:a]{voice_pad},asplit=2[v][vkey]")
    else:
        graph.append(f"[0:a]{voice_pad}[v]")

    grouped: OrderedDict[str, list[tuple[int, float]]] = OrderedDict()
    for idx, s in enumerate(sounds):
        sf = str(_am_resolve_safe_path(str(s["file"]), base_dir, label=f"sounds[{idx}].file"))
        gain = validate_gain_db(float(s.get("gain_db", WCAG_BG_HEADROOM_DB)), label=f"sounds[{idx}].gain_db")
        if per_stem_ceiling_db is not None:
            gain = min(gain, per_stem_ceiling_db)
        c_t = _validate_timestamp(s["t"], label=f"sounds[{idx}].t")
        delay_ms = int(round(resolve_sfx_playback_start_s(s, t_impact=c_t) * 1000.0))
        grouped.setdefault(sf, []).append((delay_ms, gain))

    k = _am_append_deduped_sfx(
        cmd, graph, bg_labels, grouped, f"{resample},aformat=channel_layouts=stereo", start_input_idx=1, gain_fmt="",
    )

    if music_s is not None:
        cmd.extend(_ffmpeg_local_input(safe_ffmpeg_io_path(music_s, label="music"), pre_args=("-stream_loop", "-1")))
        graph.append(f"[{k}:a]{resample},aformat=channel_layouts=stereo,volume={music_gain}dB,atrim=0:{dur}[bed]")
        graph.append("[bed][vkey]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=400[duck]")
        bg_labels.append("[duck]")

    post = f"apad=whole_dur={dur},atrim=0:{dur},{PEAK_LIMITER_FILTER}"
    if bg_labels:
        bg_post = f",{_build_safe_bg_limiter_filter(ceiling_db)}" if ceiling_db is not None else ""
        if len(bg_labels) == 1:
            graph.append(f"{bg_labels[0]}anull{bg_post}[bg]")
        else:
            graph.append(f"{''.join(bg_labels)}amix=inputs={len(bg_labels)}:normalize=0:duration=longest{bg_post}[bg]")
        graph.append(f"[v][bg]amix=inputs=2:normalize=0:duration=longest,{post}[m]")
    else:
        graph.append(f"[v]{post}[m]")
    return cmd + [
        "-filter_complex", ";".join(graph),
        "-map", "[m]",
        "-c:a", "pcm_f32le",
        "-ar", "48000",
        safe_ffmpeg_io_path(wav, label="wav"),
    ]


def _build_loudnorm_filter(
    *,
    target_lufs: float = -14.0,
    true_peak_dbtp: float = -1.0,
    lra: float = 11.0,
    measured_loudnorm: Mapping[str, object] | None = None,
    print_format: str | None = None,
) -> str:
    """Build the single canonical FFmpeg EBU R128 `loudnorm` filter stage (-14.0 LUFS / -1.0 dBTP)."""
    ln = f"loudnorm=I={float(target_lufs):.1f}:TP={float(true_peak_dbtp):.1f}:LRA={float(lra):.0f}"
    if measured_loudnorm is not None:
        ln += (
            f":measured_I={measured_loudnorm['input_i']}"
            f":measured_TP={measured_loudnorm['input_tp']}"
            f":measured_LRA={measured_loudnorm['input_lra']}"
            f":measured_thresh={measured_loudnorm['input_thresh']}"
            f":offset={measured_loudnorm['target_offset']}"
            ":linear=true"
        )
    if print_format:
        ln += f":print_format={print_format}"
    return ln


def build_normalise_pass2_cmd(
    src: str | Path,
    dst: str | Path,
    lufs: float,
    tp: float,
    measured: Mapping[str, object],
    lra: float = 11,
    *,
    use_soxr: bool | None = None,
    pad_duration_s: float | None = None,
    trim_duration_s: float | None = None,
    aac_headroom: bool = False,
) -> list[str]:
    """Build pass-2 linear loudnorm command outputting 48 kHz stereo 32-bit float WAV (``pcm_f32le``).

    Prepends the canonical ``_build_pre_loudnorm_conditioning_chain(use_soxr=use_soxr, include_limiter=True)``
    so pass 2 processes the exact same 48 kHz stereo float conditioned signal measured in pass 1.
    When ``aac_headroom=True`` (lossy AAC-LC delivery), targets ``min(tp, -1.5 dBTP)`` and
    appends ``AAC_PEAK_LIMITER_FILTER`` (``0.8414``) so post-AAC decoded peaks stay ``<= -1.0 dBTP``."""
    resample = _resample_48k_filter(use_soxr=use_soxr)
    eff_tp = _effective_true_peak_dbtp(tp, aac_headroom=aac_headroom)
    stages: list[str] = [_build_pre_loudnorm_conditioning_chain(use_soxr=use_soxr, include_limiter=True)]
    if pad_duration_s is not None and pad_duration_s > 0.0:
        stages.append(f"apad=whole_dur={float(pad_duration_s):.6f}")
    stages.append(_build_loudnorm_filter(target_lufs=lufs, true_peak_dbtp=eff_tp, lra=lra, measured_loudnorm=measured))
    stages.append(resample)
    stages.append(_post_resample_peak_limiter(aac_headroom=aac_headroom))
    if trim_duration_s is not None and trim_duration_s > 0.0:
        stages.extend([f"atrim=0:{float(trim_duration_s):.6f}", "asetpts=PTS-STARTPTS"])
    return [
        *_ffmpeg_base_cmd(hide_banner=False, loglevel=None),
        *_ffmpeg_local_input(safe_ffmpeg_io_path(src, label="src")),
        "-af", ",".join(stages),
        "-c:a", "pcm_f32le",
        "-ar", "48000",
        "-ac", "2",
        safe_ffmpeg_io_path(dst, label="dst"),
    ]


def _normalise_mix_wav_in_process(
    src: Path,
    dst: Path,
    lufs: float,
    tp: float,
    *,
    use_soxr: bool | None = None,
    timeout: float = DEFAULT_FINALIZE_TIMEOUT,
    aac_headroom: bool = False,
) -> None:
    """Execute 2-pass linear loudnorm from ``src`` to 48 kHz stereo ``pcm_f32le`` ``dst``."""
    eff_tp = _effective_true_peak_dbtp(tp, aac_headroom=aac_headroom)
    measured = _measure_loudnorm_pass1(
        src, target_lufs=lufs, true_peak_dbtp=eff_tp, use_soxr=use_soxr, timeout=timeout
    )
    if measured is not None:
        _run_cmd(
            build_normalise_pass2_cmd(src, dst, lufs, eff_tp, measured, use_soxr=use_soxr, aac_headroom=aac_headroom),
            timeout=timeout,
        )
        return
    src_dur = _probe_audio_duration_safe(src)
    if src_dur is not None and src_dur < MIN_LOUDNORM_DURATION_S:
        measured_pad = _measure_loudnorm_pass1(
            src,
            target_lufs=lufs,
            true_peak_dbtp=eff_tp,
            pad_duration_s=LOUDNORM_SHORT_CLIP_PAD_S,
            use_soxr=use_soxr,
            timeout=timeout,
        )
        if measured_pad is not None:
            _run_cmd(
                build_normalise_pass2_cmd(
                    src, dst, lufs, eff_tp, measured_pad,
                    use_soxr=use_soxr,
                    pad_duration_s=LOUDNORM_SHORT_CLIP_PAD_S,
                    trim_duration_s=src_dur,
                    aac_headroom=aac_headroom,
                ),
                timeout=timeout,
            )
            return
    fallback_chain = ",".join([
        _build_pre_loudnorm_conditioning_chain(use_soxr=use_soxr, include_limiter=True),
        _post_resample_peak_limiter(aac_headroom=aac_headroom),
    ])
    _run_cmd(
        [*_ffmpeg_base_cmd(hide_banner=False, loglevel=None),
         *_ffmpeg_local_input(safe_ffmpeg_io_path(src, label="src")),
         "-af", fallback_chain, "-c:a", "pcm_f32le", "-ar", "48000", "-ac", "2",
         safe_ffmpeg_io_path(dst, label="dst")],
        timeout=timeout,
    )


def _validate_tolerance_frames(tolerance_frames: int) -> int:
    """Validate that `tolerance_frames` is a non-negative integer."""
    if isinstance(tolerance_frames, bool) or not isinstance(tolerance_frames, int) or tolerance_frames < 0:
        raise ValueError(f"tolerance_frames must be a non-negative integer, got {tolerance_frames!r}")
    return tolerance_frames


def _parse_stream_fps(video_info: Mapping[str, object] | None, *, profile: str | None = None) -> float:
    """Resolve positive frames-per-second from ffprobe video metadata or export profile."""
    if isinstance(video_info, Mapping):
        for key in ("avg_frame_rate", "r_frame_rate"):
            raw = str(video_info.get(key) or "").strip()
            if not raw or raw in ("0/0", "0"):
                continue
            try:
                if "/" in raw:
                    num, den = raw.split("/", 1)
                    den_f = float(den)
                    if den_f > 0:
                        val = float(num) / den_f
                        if math.isfinite(val) and val > 0:
                            return val
                else:
                    val = float(raw)
                    if math.isfinite(val) and val > 0:
                        return val
            except ValueError:
                continue
    if profile and profile in EXPORT_PROFILES:
        prof_fps = float(EXPORT_PROFILES[profile].get("fps") or 60.0)
        if prof_fps > 0:
            return prof_fps
    return 60.0


def _verify_post_encode_av_parity(
    out_file: Path,
    *,
    tolerance_frames: int,
    src_video_info: Mapping[str, object] | None = None,
    profile: str | None = None,
) -> None:
    """Enforce post-encode audio-video duration parity against `tolerance_frames / fps`."""
    if not (out_file.is_file() and out_file.stat().st_size > 0):
        return
    out_probe = probe_media(out_file)
    out_v = out_probe.get("video") if isinstance(out_probe.get("video"), Mapping) else None
    out_a = out_probe.get("audio") if isinstance(out_probe.get("audio"), Mapping) else None
    if not (isinstance(out_v, Mapping) and isinstance(out_a, Mapping)):
        return
    v_raw, a_raw = out_v.get("duration"), out_a.get("duration")
    if v_raw is None or a_raw is None:
        return
    try:
        v_dur, a_dur = float(v_raw), float(a_raw)
    except (TypeError, ValueError):
        return
    if not (math.isfinite(v_dur) and math.isfinite(a_dur)):
        return
    fps = _parse_stream_fps(out_v or src_video_info, profile=profile)
    max_drift_s = float(tolerance_frames) / fps
    drift_s = abs(v_dur - a_dur)
    if drift_s > max_drift_s + 1e-6:
        raise RuntimeError(
            f"Post-encode audio-video duration drift ({drift_s:.4f}s; video={v_dur:.4f}s, "
            f"audio={a_dur:.4f}s) exceeds tolerance ({tolerance_frames} frames @ {fps:.3f} fps "
            f"= {max_drift_s:.4f}s): {out_file}"
        )


def _run_finalize_pipeline(
    video_path: str | Path,
    voice_path: str | Path,
    out_path: str | Path,
    *,
    sounds: Sequence[Mapping[str, object]],
    music_path: str | Path | None,
    music_db: float,
    standard: str,
    codec: str,
    crf: int | str | None,
    preset: str,
    profile: str | None,
    voice_pcm: bool,
    tts_mastering: bool,
    base_dir: str | Path | None,
    voice_base_dir: str | Path | None | object = _UNSET_BASE_DIR,
    timeout: float,
    already_mixed: bool = False,
    tolerance_frames: int = 14,
    two_pass: bool = False,
) -> Path:
    """In-process unified mix -> 2-pass loudnorm -> canonical (1- or 2-pass) encode pipeline."""
    tolerance_frames = _validate_tolerance_frames(tolerance_frames)
    _am_validate_finalize_two_pass(two_pass, codec, crf)

    eff_voice_base = base_dir if voice_base_dir is _UNSET_BASE_DIR else voice_base_dir
    vid_file = _am_resolve_safe_path(video_path, base_dir, label="video")
    out_file = _am_resolve_safe_path(out_path, base_dir, label="out")
    eff_voice = _am_resolve_safe_path(voice_path, eff_voice_base, label="voice")
    out_file.parent.mkdir(parents=True, exist_ok=True)
    src_probe = probe_media(vid_file)
    vdur = float(src_probe["duration"])
    src_video_info = src_probe.get("video") if isinstance(src_probe.get("video"), Mapping) else None
    target = LOUDNESS_TARGETS[standard]
    lufs, tp = float(target["lufs"]), float(target["tp"])

    with tempfile.TemporaryDirectory(prefix="audio_finalize_") as tmp:
        mixed, final_wav = Path(tmp, "mix.wav"), Path(tmp, "final.wav")
        mix_voice_base = eff_voice_base
        if _is_raw_pcm_input(eff_voice, voice_pcm=voice_pcm):
            eff_voice = wrap_gemini_tts_pcm_to_wav(eff_voice, Path(tmp, "voice_24k.wav"))
            mix_voice_base = Path(tmp)
        if already_mixed:
            mix_source = eff_voice
        else:
            voice_align_db = probe_voice_alignment_gain_db(
                eff_voice,
                target_lufs=lufs,
                tts_mastering=tts_mastering,
                voice_pcm=False,
                base_dir=mix_voice_base,
                pad_duration_s=None,
                timeout=timeout,
            )
            mix_cmd = build_mix_cmd(
                eff_voice, sounds, music_path, music_db, vdur, mixed,
                base_dir=base_dir, voice_base_dir=mix_voice_base,
                tts_mastering=tts_mastering, voice_align_db=voice_align_db,
            )
            with ffmpeg_filter_script_cmd(mix_cmd) as exec_cmd:
                _run_cmd(exec_cmd, timeout=timeout)
            mix_source = mixed
        aac_delivery = codec in ("h264", "hevc")
        _normalise_mix_wav_in_process(mix_source, final_wav, lufs, tp, timeout=timeout, aac_headroom=aac_delivery)
        if two_pass:
            passlog = Path(tmp, "ffmpeg2pass")
            for p_num in (1, 2):
                _run_cmd(
                    build_encode_cmd(
                        vid_file, final_wav, out_file, codec, None, preset, vdur,
                        video_info=src_video_info, profile=profile,
                        pass_num=p_num, passlogfile=passlog,
                    ),
                    timeout=timeout,
                )
        else:
            _run_cmd(
                build_encode_cmd(
                    vid_file, final_wav, out_file, codec, 16 if crf is None else crf, preset, vdur,
                    video_info=src_video_info, profile=profile,
                ),
                timeout=timeout,
            )
    _verify_post_encode_av_parity(out_file, tolerance_frames=tolerance_frames, src_video_info=src_video_info, profile=profile)
    return out_file


def _wrap_gemini_pcm_default(
    src: bytes | bytearray | str | Path,
    dst: str | Path,
    *,
    base_dir: str | Path | None = None,
) -> Path:
    """Wrap raw Gemini TTS 24 kHz 16-bit mono PCM bytes/file into a RIFF WAV container."""
    return wrap_gemini_tts_pcm_to_wav(
        src,
        dst,
        sample_rate=int(GEMINI_TTS_AUDIO_SPEC["ingest_sample_rate_hz"]),
        channels=int(GEMINI_TTS_AUDIO_SPEC["ingest_channels"]),
        sample_width=int(GEMINI_TTS_AUDIO_SPEC["ingest_bit_depth"]) // 8,
        base_dir=base_dir,
    )


def _validate_finalize_paths(
    base_dir: str | Path | None,
    *,
    video_path,
    voice_path,
    out_path,
    music_path,
    timeline_path,
    export_stems_dir,
    sounds: Sequence[Mapping],
) -> None:
    """Enforce base_dir containment across all finalize_master input/output paths."""
    if base_dir is None:
        return
    for label, p in (
        ("video", video_path),
        ("voice", voice_path),
        ("out", out_path),
        ("music", music_path),
        ("timeline", timeline_path),
        ("export_stems_dir", export_stems_dir),
    ):
        if p is not None:
            validate_contained_path(p, base_dir, label=label)
    for idx, s in enumerate(sounds):
        validate_contained_path(str(s["file"]), base_dir, label=f"sounds[{idx}].file")


def _am_run_tension_ducking_premix(
    video_path: str | Path,
    eff_voice: str | Path,
    out_path: str | Path,
    *,
    music_path: str | Path | None,
    sounds: list[dict],
    music_db: float,
    standard: str,
    base_dir: str | Path | None,
    eff_voice_base_dir: str | Path | None,
    voice_pcm_flag: bool,
    tts_mastering_flag: bool,
    timeout: float,
    duration: float | None = None,
    tension_ducking: bool = True,
    use_soxr: bool | None = None,
) -> Path:
    probed_durs = [
        d for p in (video_path, eff_voice)
        for d in (_probe_audio_duration_safe(Path(p)),)
        if d is not None and math.isfinite(d) and d > 0.0
    ]
    if duration is not None and math.isfinite(float(duration)) and float(duration) > 0.0:
        probed_durs.append(float(duration))
    if not probed_durs:
        raise RuntimeError(f"Could not probe duration for video {video_path} or voice {eff_voice}")
    tmp_dir = Path(out_path).parent
    tmp_ducked_wav = unique_temp_path(
        tmp_dir,
        prefix=f".{Path(out_path).stem}_tension_ducked_mix.",
        suffix=".wav",
    )
    try:
        voice_align_db = probe_voice_alignment_gain_db(
            eff_voice, target_lufs=float(LOUDNESS_TARGETS[standard]["lufs"]),
            use_soxr=use_soxr,
            tts_mastering=tts_mastering_flag, voice_pcm=voice_pcm_flag,
            base_dir=eff_voice_base_dir, timeout=timeout,
        )
        if tension_ducking:
            mix_cmd = build_dynamic_ducked_mix_cmd(
                eff_voice, tmp_ducked_wav, duration=max(probed_durs),
                music_path=music_path, sounds=sounds, music_db=music_db,
                voice_align_db=voice_align_db, base_dir=base_dir, voice_base_dir=eff_voice_base_dir,
                use_soxr=use_soxr, voice_pcm=voice_pcm_flag, tts_mastering=tts_mastering_flag,
            )
        else:
            mix_cmd = build_mix_cmd(
                eff_voice, sounds, music_path, music_db, max(probed_durs), tmp_ducked_wav,
                base_dir=base_dir, voice_base_dir=eff_voice_base_dir,
                use_soxr=use_soxr, tts_mastering=tts_mastering_flag, voice_align_db=voice_align_db,
            )
        with ffmpeg_filter_script_cmd(mix_cmd) as exec_cmd:
            run_subprocess(exec_cmd, cwd=str(REPO_ROOT), check=True, capture_output=False, on_error="raise", timeout=timeout)
    except Exception:
        tmp_ducked_wav.unlink(missing_ok=True)
        raise
    return tmp_ducked_wav


def finalize_master(video_path, voice_path, out_path, timeout=DEFAULT_FINALIZE_TIMEOUT,
                    export_stems_dir=None, tension_ducking=True, base_dir=None,
                    tolerance_frames: int = 14, two_pass: bool = False, **kwargs):
    """Execute unified 2-pass loudness normalization + BT.709 color tagging + canonical encode."""
    tolerance_frames = _validate_tolerance_frames(tolerance_frames)
    standard = str(kwargs.get("standard", "youtube"))
    profile = resolve_export_profile_name(str(kwargs["profile"])) if kwargs.get("profile") is not None else None
    codec = str(kwargs["codec"]) if kwargs.get("codec") is not None else (str(EXPORT_PROFILES[profile]["codec_name"]) if profile is not None else "hevc")
    if standard not in LOUDNESS_TARGETS:
        raise ValueError(f"Unsupported loudness standard: {standard}")
    if codec not in ("h264", "hevc", "prores"):
        raise ValueError(f"Unsupported codec: {codec}")
    explicit_crf = kwargs["crf"] if kwargs.get("crf") is not None else None
    _am_validate_finalize_two_pass(two_pass, codec, explicit_crf)

    timeline_path = kwargs.get("timeline_path")
    if timeline_path is None and kwargs.get("auto_discover_timeline", True):
        timeline_path = discover_sfx_timeline()
    music_path = kwargs.get("music_path")
    sounds = _load_timeline_sounds(timeline_path)
    requested_music_db = kwargs.get("music_db")
    music_db, _, _ = resolve_music_headroom_db(
        requested_music_db=float(requested_music_db) if requested_music_db is not None else None,
        has_sfx=(music_path is not None and bool(sounds)),
        tension_events=sounds if music_path is not None else None, wcag_headroom_db=WCAG_BG_HEADROOM_DB,
    )
    _validate_finalize_paths(
        base_dir, video_path=video_path, voice_path=voice_path, out_path=out_path,
        music_path=music_path, timeline_path=timeline_path, export_stems_dir=export_stems_dir, sounds=sounds,
    )
    voice_pcm_flag, tts_mastering_flag = bool(kwargs.get("voice_pcm", False)), bool(kwargs.get("tts_mastering", False))
    tmp_pcm_dir: tempfile.TemporaryDirectory[str] | None = None
    tmp_ducked_wav: Path | None = None
    eff_voice = eff_voice_for_stems = voice_path
    eff_voice_base_dir, eff_sounds, eff_music = base_dir, sounds, music_path
    try:
        if _is_raw_pcm_input(Path(voice_path), voice_pcm=voice_pcm_flag):
            validated_pcm = _am_resolve_safe_path(Path(voice_path), base_dir, label="voice")
            tmp_pcm_dir = tempfile.TemporaryDirectory(prefix="finalize_pcm_")
            eff_voice = eff_voice_for_stems = _wrap_gemini_pcm_default(validated_pcm, Path(tmp_pcm_dir.name) / "voice_24k.wav")
            voice_pcm_flag, eff_voice_base_dir = False, Path(tmp_pcm_dir.name)

        stems_voice_base_dir, stems_tts_mastering, already_mixed = eff_voice_base_dir, tts_mastering_flag, False
        if tension_ducking and (music_path is not None or bool(sounds)):
            tmp_ducked_wav = _am_run_tension_ducking_premix(
                video_path, eff_voice, out_path, music_path=music_path, sounds=sounds, music_db=music_db,
                standard=standard, base_dir=base_dir, eff_voice_base_dir=eff_voice_base_dir,
                voice_pcm_flag=voice_pcm_flag, tts_mastering_flag=tts_mastering_flag, timeout=timeout,
            )
            eff_voice, eff_sounds, eff_music = tmp_ducked_wav, [], None
            eff_voice_base_dir, tts_mastering_flag, already_mixed = base_dir, False, True

        run_kwargs = dict(
            sounds=eff_sounds, music_path=eff_music, music_db=music_db, standard=standard, codec=codec,
            crf=None if two_pass else (16 if explicit_crf is None else explicit_crf),
            preset=str(kwargs.get("preset", "slow")), profile=profile, voice_pcm=voice_pcm_flag,
            tts_mastering=tts_mastering_flag, base_dir=base_dir, voice_base_dir=eff_voice_base_dir,
            timeout=timeout, already_mixed=already_mixed, tolerance_frames=tolerance_frames, two_pass=bool(two_pass),
        )
        if export_stems_dir is not None:
            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                fut_fin = pool.submit(_run_finalize_pipeline, video_path, eff_voice, out_path, **run_kwargs)
                fut_stems = pool.submit(
                    export_dubbing_stems, eff_voice_for_stems, export_stems_dir,
                    timeline_path=timeline_path, music_path=music_path, music_db=music_db,
                    reference_media=video_path, standard=standard, base_dir=base_dir,
                    voice_base_dir=stems_voice_base_dir, timeout=timeout, tts_mastering=stems_tts_mastering,
                )
                fut_fin.result()
                fut_stems.result()
        else:
            _run_finalize_pipeline(video_path, eff_voice, out_path, **run_kwargs)
    finally:
        if tmp_ducked_wav is not None and tmp_ducked_wav.exists():
            with contextlib.suppress(OSError):
                tmp_ducked_wav.unlink()
        if tmp_pcm_dir is not None:
            tmp_pcm_dir.cleanup()
    return Path(out_path)


@functools.lru_cache(maxsize=1)
def ffmpeg_supports_soxr(timeout: float = DEFAULT_FFPROBE_TIMEOUT) -> bool:
    """Return True if the installed FFmpeg build was compiled with `--enable-libsoxr`."""
    return ffmpeg_has_feature(["-buildconf"], "--enable-libsoxr", timeout=timeout, is_regex=False)


def ffmpeg_supports_libx265(timeout: float = DEFAULT_FFPROBE_TIMEOUT) -> bool:
    """Return True if the installed FFmpeg build includes the `libx265` HEVC encoder
    for 8-bit SDR ITU-R BT.709 HEVC Main encoding."""
    return ffmpeg_has_feature(["-encoders"], r"\blibx265\b", timeout=timeout)


def detect_youtube_audio_codec_readiness(
    *,
    which_fn=shutil.which,
    timeout: float = DEFAULT_FFPROBE_TIMEOUT,
) -> dict[str, object]:
    """Report 2026 YouTube verified audio codec readiness: locked `AAC-LC 48 kHz` stereo
    (384 kbps) baseline alongside verified YouTube `Opus` (`libopus`) and `Eclipsa Audio`
    (`AOMedia IAMF v1.0.0 / v1.1.0`) readiness without requiring multichannel stems."""
    has_aac = False
    has_opus = False
    has_iamf = False
    if callable(which_fn) and which_fn("ffmpeg"):
        try:
            proc_enc = run_subprocess(["ffmpeg", "-hide_banner", "-encoders"], check=False, timeout=timeout)
            enc_out = f"{proc_enc.stdout or ''}\n{proc_enc.stderr or ''}"
            has_aac = bool(re.search(r"\baac\b", enc_out))
            has_opus = bool(re.search(r"\blibopus\b", enc_out))
            proc_mux = run_subprocess(["ffmpeg", "-hide_banner", "-muxers"], check=False, timeout=timeout)
            mux_out = f"{proc_mux.stdout or ''}\n{proc_mux.stderr or ''}"
            has_iamf = bool(re.search(r"\biamf\b", mux_out))
        except (OSError, subprocess.SubprocessError):
            pass
    return {
        "canonical_delivery_codec": f"{PLATFORM_DELIVERY_AUDIO_CODEC} 48 kHz",
        "canonical_delivery_bitrate": "384k",
        "canonical_channels": 2,
        "aac_lc_available": has_aac,
        "opus_available": has_opus,
        "eclipsa_audio_standard": ECLIPSA_AUDIO_STANDARD,
        "eclipsa_iamf_muxer_available": has_iamf,
        "multichannel_stems_required": False,
        "youtube_verified_codecs": YOUTUBE_VERIFIED_AUDIO_CODECS,
        "mandatory_platform_fallback": f"{PLATFORM_DELIVERY_AUDIO_CODEC} 48 kHz",
    }


def _resolve_soxr_flag(use_soxr: bool | None = None, *, require_soxr: bool = False) -> bool:
    """Resolve libsoxr availability explicitly, emitting at most one fallback warning per process."""
    global _SOXR_FALLBACK_WARNED
    if use_soxr is False:
        if require_soxr:
            raise RuntimeError("libsoxr resampling is required (require_soxr=True), cannot disable soxr.")
        return False
    supported = ffmpeg_supports_soxr()
    if supported:
        return True
    if use_soxr is True or require_soxr:
        raise RuntimeError("FFmpeg build lacks --enable-libsoxr; refusing silent degraded resampling fallback.")
    if not _SOXR_FALLBACK_WARNED:
        _SOXR_FALLBACK_WARNED = True
        warnings.warn(
            "FFmpeg build lacks --enable-libsoxr; falling back to swr filter_size=256 resampling.",
            RuntimeWarning,
            stacklevel=3,
        )
    return False


def _resample_48k_filter(use_soxr: bool | None = None, *, require_soxr: bool = False) -> str:
    soxr = _resolve_soxr_flag(use_soxr, require_soxr=require_soxr)
    return str(GEMINI_TTS_AUDIO_SPEC["resampler_soxr"] if soxr else GEMINI_TTS_AUDIO_SPEC["resampler_fallback"])


def _mix_format_filter(use_soxr: bool | None = None, *, require_soxr: bool = False) -> str:
    resample = _resample_48k_filter(use_soxr=use_soxr, require_soxr=require_soxr)
    return f"{resample},aformat=sample_fmts=fltp:channel_layouts=stereo"


def _probe_audio_duration_safe(path: Path, timeout: float = DEFAULT_FFPROBE_TIMEOUT) -> float | None:
    """Return duration in seconds via fast WAV header read, falling back to ffprobe for real non-WAV files."""
    dur = _read_wav_duration_seconds(path)
    if dur is not None:
        return dur
    if not path.is_file() or path.stat().st_size < 44:
        return None
    try:
        probed = probe_media_duration(path, timeout=timeout)
        return probed if (math.isfinite(probed) and probed > 0.0) else None
    except Exception:
        return None


def _read_wav_duration_seconds(path: Path) -> float | None:
    """Read uncompressed WAV duration in seconds from header only (zero full decode / zero ffprobe)."""
    if not path.is_file():
        return None
    try:
        with wave.open(str(path), "rb") as wf:
            sr = wf.getframerate()
            if sr <= 0:
                return None
            return wf.getnframes() / float(sr)
    except (OSError, wave.Error, EOFError):
        return None


MAX_GEMINI_TTS_RESPONSE_BYTES = 32 * 1024 * 1024
DEFAULT_GEMINI_TTS_MAX_CHUNK_CHARS = 3000
DEFAULT_GEMINI_TTS_MAX_RETRIES = 3
_GEMINI_TTS_ALLOWED_PREFIX = "https://generativelanguage.googleapis.com/"
_GEMINI_TTS_RETRYABLE_STATUS_CODES: frozenset[int] = frozenset({429, 500, 502, 503, 504})
_GEMINI_TTS_MAX_RETRY_AFTER_S = 60.0
_GEMINI_TTS_BASE_BACKOFF_S = 1.0
_GEMINI_TTS_MAX_BACKOFF_S = 30.0
_GEMINI_TTS_WAV_MIMES: frozenset[str] = frozenset({"audio/wav", "audio/x-wav", "audio/wave"})
_GEMINI_TTS_PCM_MIMES: frozenset[str] = frozenset({"audio/l16", "audio/pcm", "audio/raw"})
_TTS_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?؟؛])\s+")


def _split_oversized_tts_text(text: str, max_chunk_chars: int) -> list[str]:
    """Split an oversized TTS text block on line, sentence, whitespace, or char boundaries."""
    cleaned = text.strip()
    if not cleaned:
        return []
    if len(cleaned) <= max_chunk_chars:
        return [cleaned]

    parts: list[str] = []
    # 1. Split on explicit newlines first
    for raw_line in cleaned.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if len(line) <= max_chunk_chars:
            if parts and len(parts[-1]) + 1 + len(line) <= max_chunk_chars:
                parts[-1] = f"{parts[-1]}\n{line}"
            else:
                parts.append(line)
            continue

        # 2. Split oversized line on sentence boundaries
        sentences = [s.strip() for s in _TTS_SENTENCE_SPLIT_RE.split(line) if s.strip()]
        for sent in sentences:
            if len(sent) <= max_chunk_chars:
                if parts and len(parts[-1]) + 1 + len(sent) <= max_chunk_chars:
                    parts[-1] = f"{parts[-1]} {sent}"
                else:
                    parts.append(sent)
                continue

            # 3. Split oversized sentence on whitespace, falling back to hard slices
            words = sent.split()
            buf = ""
            for word in words:
                if len(word) > max_chunk_chars:
                    if buf:
                        parts.append(buf)
                        buf = ""
                    for i in range(0, len(word), max_chunk_chars):
                        parts.append(word[i : i + max_chunk_chars])
                elif not buf:
                    buf = word
                elif len(buf) + 1 + len(word) <= max_chunk_chars:
                    buf = f"{buf} {word}"
                else:
                    parts.append(buf)
                    buf = word
            if buf:
                parts.append(buf)
    return parts


def _partition_gemini_tts_chunks(
    entries: Sequence[tuple[object, object, str]],
    max_chunk_chars: int,
) -> list[dict[str, object]]:
    """Partition ``(chapter, paragraph, text)`` entries into chapter/paragraph-aligned TTS chunks
    bounded by ``max_chunk_chars``."""
    # Group consecutive entries by (chapter, paragraph) without crossing chapter boundaries
    para_groups: list[tuple[object, object, list[str]]] = []
    for chapter, paragraph, line in entries:
        if para_groups and para_groups[-1][0] == chapter and para_groups[-1][1] == paragraph:
            para_groups[-1][2].append(line)
        else:
            para_groups.append((chapter, paragraph, [line]))

    chunks: list[dict[str, object]] = []
    cur_chapter: object = None
    cur_lines: list[str] = []
    cur_chars = 0
    cur_seg_count = 0

    def _flush() -> None:
        nonlocal cur_lines, cur_chars, cur_seg_count
        if cur_lines:
            chunks.append({"chapter": cur_chapter, "text": "\n".join(cur_lines), "segment_count": cur_seg_count})
            cur_lines = []
            cur_chars = 0
            cur_seg_count = 0

    for chapter, _paragraph, lines in para_groups:
        # Never merge across chapter boundaries
        if cur_lines and chapter != cur_chapter:
            _flush()
        cur_chapter = chapter

        para_text = "\n".join(lines)
        if len(para_text) <= max_chunk_chars:
            added_len = len(para_text) + (1 if cur_lines else 0)
            if cur_lines and cur_chars + added_len > max_chunk_chars:
                _flush()
                cur_chapter = chapter
            cur_lines.extend(lines)
            cur_chars = (cur_chars + 1 + len(para_text)) if cur_chars else len(para_text)
            cur_seg_count += len(lines)
            continue

        # Oversized paragraph: flush prior chunk, then pack line-by-line (splitting lines if needed)
        _flush()
        cur_chapter = chapter
        for line in lines:
            if len(line) <= max_chunk_chars:
                added_len = len(line) + (1 if cur_lines else 0)
                if cur_lines and cur_chars + added_len > max_chunk_chars:
                    _flush()
                    cur_chapter = chapter
                cur_lines.append(line)
                cur_chars = (cur_chars + 1 + len(line)) if cur_chars else len(line)
                cur_seg_count += 1
            else:
                _flush()
                cur_chapter = chapter
                sub_parts = _split_oversized_tts_text(line, max_chunk_chars)
                for sub_idx, sub in enumerate(sub_parts):
                    chunks.append({"chapter": chapter, "text": sub, "segment_count": 1 if sub_idx == 0 else 0})

    _flush()
    return chunks


class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Reject all HTTP 3xx redirects before any secondary host is contacted."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise RuntimeError(f"Unsafe Gemini TTS HTTP redirect ({code}) blocked before contact: {newurl!r}")


def _build_gemini_tts_opener() -> urllib.request.OpenerDirector:
    """Build a hardened urllib opener with proxy env overrides disabled and 3xx redirects blocked."""
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirectHandler())


def _parse_gemini_tts_mime_type(mime_type: str | None) -> tuple[str, dict[str, str]]:
    """Parse an inlineData.mimeType into lowercase media type and parameter dict."""
    raw = str(mime_type or "").strip()
    if not raw:
        return "audio/pcm", {}
    parts = [p.strip() for p in raw.split(";") if p.strip()]
    media_type = parts[0].lower()
    params: dict[str, str] = {}
    for item in parts[1:]:
        if "=" in item:
            k, v = item.split("=", 1)
            params[k.strip().lower()] = v.strip().strip('"').strip("'").lower()
    return media_type, params


def _resample_pcm_to_target(
    pcm_bytes: bytes,
    *,
    src_rate: int,
    src_channels: int,
    target_rate: int,
    target_channels: int,
    use_soxr: bool | None = None,
    timeout: float = DEFAULT_FFMPEG_TIMEOUT,
) -> bytes:
    """Resample 16-bit signed little-endian PCM to target_rate/target_channels via FFmpeg
    (libsoxr when available, else high-precision aresample filter_size=256 fallback)."""
    soxr_enabled = _resolve_soxr_flag(use_soxr)
    resample_filter = (
        f"aresample={target_rate}:resampler=soxr:precision=28:dither_method=triangular"
        if soxr_enabled
        else f"aresample={target_rate}:filter_size=256:dither_method=triangular"
    )
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-protocol_whitelist",
        FFMPEG_LOCAL_PROTOCOL_WHITELIST,
        "-f",
        "s16le",
        "-ar",
        str(src_rate),
        "-ac",
        str(src_channels),
        "-i",
        "pipe:0",
        "-af",
        resample_filter,
        "-ac",
        str(target_channels),
        "-f",
        "s16le",
        "pipe:1",
    ]
    proc = run_subprocess(cmd, input=pcm_bytes, text=False, capture_output=True, check=False, timeout=timeout)
    if proc.returncode != 0:
        stderr_txt = (proc.stderr or b"").decode("utf-8", errors="replace").strip()
        raise RuntimeError(
            f"FFmpeg PCM resampling failed ({src_rate} Hz {src_channels}ch -> "
            f"{target_rate} Hz {target_channels}ch): {stderr_txt}"
        )
    out_pcm = bytes(proc.stdout or b"")
    target_frame_bytes = target_channels * 2
    if not out_pcm or len(out_pcm) % target_frame_bytes != 0:
        raise ValueError(
            f"Resampled PCM output ({len(out_pcm)} bytes) is empty or not aligned to "
            f"{target_frame_bytes}-byte frames"
        )
    return out_pcm


_MPEG_BITRATES_KBPS: dict[tuple[int, int], tuple[int, ...]] = {
    (3, 3): (0, 32, 64, 96, 128, 160, 192, 224, 256, 288, 320, 352, 384, 416, 448, 0),  # MPEG1 L1
    (3, 2): (0, 32, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 384, 0),     # MPEG1 L2
    (3, 1): (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 0),      # MPEG1 L3
    (2, 3): (0, 32, 48, 56, 64, 80, 96, 112, 128, 144, 160, 176, 192, 224, 256, 0),     # MPEG2/2.5 L1
    (2, 2): (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160, 0),          # MPEG2/2.5 L2/L3
    (2, 1): (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160, 0),
}
_MPEG_SAMPLE_RATES_HZ: dict[int, tuple[int, ...]] = {
    3: (44100, 48000, 32000),  # MPEG1
    2: (22050, 24000, 16000),  # MPEG2
    0: (11025, 12000, 8000),   # MPEG2.5
}


def _parse_mpeg_frame_header(raw_bytes: bytes, offset: int) -> tuple[int, int, int] | None:
    """Parse a 4-byte MPEG audio frame header at `offset`; return `(ver, layer, frame_len)` or None."""
    if offset < 0 or offset + 4 > len(raw_bytes):
        return None
    b0, b1, b2, _b3 = raw_bytes[offset : offset + 4]
    if b0 != 0xFF or (b1 & 0xE0) != 0xE0:
        return None
    ver = (b1 >> 3) & 0x03
    layer = (b1 >> 1) & 0x03
    br_idx = (b2 >> 4) & 0x0F
    sr_idx = (b2 >> 2) & 0x03
    pad = (b2 >> 1) & 0x01
    if ver == 1 or layer == 0 or br_idx in (0, 15) or sr_idx == 3:
        return None
    br_key = (3 if ver == 3 else 2, layer)
    bitrate_kbps = _MPEG_BITRATES_KBPS[br_key][br_idx]
    sample_rate = _MPEG_SAMPLE_RATES_HZ[ver][sr_idx]
    if bitrate_kbps <= 0 or sample_rate <= 0:
        return None
    if layer == 3:
        frame_len = (12 * bitrate_kbps * 1000 // sample_rate + pad) * 4
    elif layer == 2:
        frame_len = 144 * bitrate_kbps * 1000 // sample_rate + pad
    else:
        coef = 144 if ver == 3 else 72
        frame_len = coef * bitrate_kbps * 1000 // sample_rate + pad
    if frame_len < 4:
        return None
    return ver, layer, frame_len


def _has_compressed_audio_container_signature(raw_bytes: bytes, *, is_pcm_mime: bool) -> bool:
    """Detect compressed audio container magic bytes without falsely rejecting raw s16le PCM samples."""
    if raw_bytes[:4] in (b"OggS", b"fLaC"):
        return True
    # Valid ID3v2 header: "ID3" + version bytes (< 0xFF) + flags (low 4 bits 0) + 4 synchsafe size bytes
    if len(raw_bytes) >= 10 and raw_bytes[:3] == b"ID3":
        if (
            raw_bytes[3] < 0xFF
            and raw_bytes[4] < 0xFF
            and (raw_bytes[5] & 0x0F) == 0
            and all((b & 0x80) == 0 for b in raw_bytes[6:10])
        ):
            return True
    elif not is_pcm_mime and raw_bytes[:3] == b"ID3":
        return True
    # Valid ISO BMFF / MP4 / M4A ftyp box
    if len(raw_bytes) >= 12 and raw_bytes[4:8] == b"ftyp":
        box_size = int.from_bytes(raw_bytes[:4], "big")
        if box_size >= 16 and all(32 <= b < 127 for b in raw_bytes[8:12]):
            return True
    # Headerless MPEG audio: on raw PCM MIME types require a valid 4-byte MPEG header AND
    # a matching second MPEG frame header at the computed frame offset so quiet s16le PCM
    # samples starting with 0xFFFB / 0xFFF3 / 0xFFF2 are never falsely rejected.
    first_hdr = _parse_mpeg_frame_header(raw_bytes, 0)
    if first_hdr is not None:
        if not is_pcm_mime:
            return True
        ver, layer, frame_len = first_hdr
        second_hdr = _parse_mpeg_frame_header(raw_bytes, frame_len)
        if second_hdr is not None and second_hdr[0] == ver and second_hdr[1] == layer:
            return True
    return False


def _decode_gemini_wav_payload(
    raw_bytes: bytes, mime_type: str | None, *, chunk_label: str, target_sample_width: int,
) -> tuple[bytes, int, int]:
    if len(raw_bytes) < 12 or raw_bytes[:4] != b"RIFF" or raw_bytes[8:12] != b"WAVE":
        raise ValueError(f"{chunk_label} has malformed RIFF/WAVE container header (declared MIME {mime_type!r})")
    try:
        with wave.open(io.BytesIO(raw_bytes), "rb") as wf_in:
            if wf_in.getcomptype() != "NONE":
                raise ValueError(f"{chunk_label} WAV container is compressed (comptype={wf_in.getcomptype()!r})")
            if wf_in.getsampwidth() != target_sample_width:
                raise ValueError(f"{chunk_label} WAV bit depth must be {target_sample_width * 8}-bit, got {wf_in.getsampwidth() * 8}-bit")
            src_channels = wf_in.getnchannels()
            if src_channels not in (1, 2):
                raise ValueError(f"{chunk_label} WAV channel count must be 1 or 2, got {src_channels}")
            src_rate = wf_in.getframerate()
            if src_rate <= 0:
                raise ValueError(f"{chunk_label} WAV sample rate must be positive, got {src_rate}")
            pcm_frames = wf_in.readframes(wf_in.getnframes())
    except (wave.Error, EOFError, struct.error) as exc:
        raise ValueError(f"{chunk_label} has malformed RIFF/WAVE container: {exc}") from exc
    if not pcm_frames:
        raise ValueError(f"{chunk_label} WAV container contains 0 PCM frames")
    return pcm_frames, src_rate, src_channels


def _parse_gemini_raw_pcm_params(
    params: Mapping[str, str], mime_type: str | None, *,
    chunk_label: str, target_rate: int, target_channels: int, target_sample_width: int,
) -> tuple[int, int]:
    codec_param = params.get("codec")
    if codec_param and codec_param not in ("pcm", "l16", "s16le", "pcm_s16le"):
        raise ValueError(f"{chunk_label} specifies unsupported PCM codec parameter {codec_param!r} in {mime_type!r}")

    def _parse_int(raw_val: str | None, label: str, default: int) -> int:
        if raw_val is None:
            return default
        try:
            return int(raw_val)
        except ValueError as exc:
            raise ValueError(f"{chunk_label} has invalid {label} parameter {raw_val!r}") from exc

    bits_val = _parse_int(params.get("bits") or params.get("bit_depth") or params.get("bitdepth"), "bit depth", target_sample_width * 8)
    if bits_val != target_sample_width * 8:
        raise ValueError(f"{chunk_label} PCM bit depth must be {target_sample_width * 8}-bit, got {bits_val}-bit")
    src_rate = _parse_int(params.get("rate") or params.get("samplerate"), "sample rate", target_rate)
    if src_rate <= 0:
        raise ValueError(f"{chunk_label} PCM sample rate must be positive, got {src_rate}")
    src_channels = _parse_int(params.get("channels") or params.get("channel"), "channels", target_channels)
    if src_channels not in (1, 2):
        raise ValueError(f"{chunk_label} PCM channel count must be 1 or 2, got {src_channels}")
    return src_rate, src_channels


def _decode_and_normalize_gemini_tts_part(
    raw_bytes: bytes, mime_type: str | None, *, chunk_label: str,
    target_rate: int, target_channels: int, target_sample_width: int,
    use_soxr: bool | None = None, timeout: float = DEFAULT_FFMPEG_TIMEOUT,
) -> tuple[bytes, int]:
    """Inspect inlineData MIME type and payload bytes, strip RIFF/WAVE headers when present,
    reject unsupported/compressed formats or malformed containers, and normalize PCM."""
    if not raw_bytes:
        raise ValueError(f"{chunk_label} contains empty audio payload")
    media_type, params = _parse_gemini_tts_mime_type(mime_type)
    is_wav_mime, is_pcm_mime = media_type in _GEMINI_TTS_WAV_MIMES, media_type in _GEMINI_TTS_PCM_MIMES
    if not (is_wav_mime or is_pcm_mime):
        raise ValueError(
            f"{chunk_label} returned unsupported or compressed audio MIME type {mime_type!r}; "
            "expected uncompressed audio/wav, audio/L16, or audio/pcm"
        )
    if _has_compressed_audio_container_signature(raw_bytes, is_pcm_mime=is_pcm_mime):
        raise ValueError(f"{chunk_label} payload starts with compressed audio container magic bytes (declared MIME {mime_type!r})")

    if is_wav_mime or raw_bytes[:4] == b"RIFF":
        pcm_frames, src_rate, src_channels = _decode_gemini_wav_payload(
            raw_bytes, mime_type, chunk_label=chunk_label, target_sample_width=target_sample_width,
        )
        fmt_tag = "WAV PCM"
    else:
        src_rate, src_channels = _parse_gemini_raw_pcm_params(
            params, mime_type, chunk_label=chunk_label,
            target_rate=target_rate, target_channels=target_channels, target_sample_width=target_sample_width,
        )
        pcm_frames, fmt_tag = raw_bytes, "PCM"

    src_frame_bytes = src_channels * target_sample_width
    if len(pcm_frames) % src_frame_bytes != 0:
        raise ValueError(f"{chunk_label} {fmt_tag} byte length ({len(pcm_frames)}) is not aligned to {src_frame_bytes}-byte frames")
    if src_rate != target_rate or src_channels != target_channels:
        pcm_frames = _resample_pcm_to_target(
            pcm_frames, src_rate=src_rate, src_channels=src_channels,
            target_rate=target_rate, target_channels=target_channels, use_soxr=use_soxr, timeout=timeout,
        )
    return pcm_frames, src_rate


def _parse_retry_after_seconds(headers: object) -> float | None:
    """Extract and cap a numeric Retry-After header value (in seconds)."""
    if headers is None:
        return None
    raw_val: object = None
    getter = getattr(headers, "get", None)
    if callable(getter):
        raw_val = getter("Retry-After")
        if raw_val is None:
            raw_val = getter("retry-after")
    if raw_val is None and hasattr(headers, "items"):
        for k, v in headers.items():
            if str(k).strip().lower() == "retry-after":
                raw_val = v
                break
    if raw_val is None:
        return None
    try:
        secs = float(str(raw_val).strip())
    except ValueError:
        return None
    if not math.isfinite(secs):
        return None
    return min(max(0.0, secs), _GEMINI_TTS_MAX_RETRY_AFTER_S)


def _compute_tts_retry_delay(attempt: int, *, retry_after: float | None = None) -> float:
    """Return bounded retry sleep duration (capped Retry-After or exponential backoff + jitter)."""
    if retry_after is not None:
        return min(max(0.0, float(retry_after)), _GEMINI_TTS_MAX_RETRY_AFTER_S)
    base = min(_GEMINI_TTS_BASE_BACKOFF_S * (2 ** max(0, attempt)), _GEMINI_TTS_MAX_BACKOFF_S)
    jitter = random.uniform(0.0, base * 0.25)
    return min(base + jitter, _GEMINI_TTS_MAX_BACKOFF_S)


def _is_retryable_tts_error(exc: BaseException) -> tuple[bool, float | None]:
    """Return (is_retryable, retry_after_seconds) for HTTP 429/5xx and transient timeouts."""
    if isinstance(exc, urllib.error.HTTPError):
        if int(getattr(exc, "code", 0) or 0) in _GEMINI_TTS_RETRYABLE_STATUS_CODES:
            return True, _parse_retry_after_seconds(getattr(exc, "headers", None))
        return False, None
    if isinstance(exc, (TimeoutError, socket.timeout)):
        return True, None
    if isinstance(exc, urllib.error.URLError):
        reason = getattr(exc, "reason", None)
        if isinstance(reason, (TimeoutError, socket.timeout)) or "timed out" in str(reason).lower():
            return True, None
    return False, None


def _request_gemini_tts_chunk(
    url: str,
    req_payload: dict[str, object],
    headers: dict[str, str],
    *,
    timeout: float,
    max_retries: int,
    transport=None,
    chunk_label: str,
) -> tuple[dict[str, object], int]:
    """Execute one Gemini TTS chunk request with bounded retries and full transport security guards."""
    retries_used = 0
    for attempt in range(max_retries + 1):
        try:
            if transport is not None:
                resp_obj = transport(url, req_payload, headers, timeout)
            else:
                req = urllib.request.Request(url, data=json.dumps(req_payload).encode("utf-8"), headers=headers, method="POST")
                opener_ctx = (
                    urllib.request.urlopen(req, timeout=timeout)
                    if urllib.request.urlopen is not _DEFAULT_URLLIB_URLOPEN
                    else _build_gemini_tts_opener().open(req, timeout=timeout)
                )
                with opener_ctx as resp:
                    geturl = getattr(resp, "geturl", None)
                    final_url = str(geturl() if callable(geturl) else url)
                    if not final_url.startswith(_GEMINI_TTS_ALLOWED_PREFIX):
                        raise RuntimeError(f"Unsafe Gemini TTS redirect target URL: {final_url!r}")
                    raw_body = resp.read(MAX_GEMINI_TTS_RESPONSE_BYTES + 1)
                    if len(raw_body) > MAX_GEMINI_TTS_RESPONSE_BYTES:
                        raise RuntimeError(
                            f"Gemini TTS response exceeded maximum allowed size "
                            f"({MAX_GEMINI_TTS_RESPONSE_BYTES} bytes)"
                        )
                    resp_obj = json.loads(raw_body.decode("utf-8"))
            return resp_obj, retries_used
        except Exception as exc:
            retryable, retry_after = _is_retryable_tts_error(exc)
            if not retryable or attempt >= max_retries:
                raise
            delay = _compute_tts_retry_delay(attempt, retry_after=retry_after)
            retries_used += 1
            time.sleep(delay)
    raise RuntimeError(f"{chunk_label} failed unexpectedly after {max_retries} retries")


def _gemini_tts_chunk_cache_key(
    *,
    model: str,
    voice_name: str,
    language: str,
    text: str,
) -> str:
    """Compute a stable SHA-256 digest keying a cached Gemini TTS chunk by model, voice, language, and text."""
    canonical = json.dumps(
        {"language": str(language), "model": str(model), "text": str(text), "voice_name": str(voice_name)},
        ensure_ascii=False,
        sort_keys=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _load_gemini_tts_checkpoint(
    ckpt_dir: Path,
    cache_key: str,
    *,
    frame_bytes: int,
    chunk_label: str,
) -> bytes | None:
    """Load a cached 24 kHz mono s16le PCM chunk if present, verifying frame alignment."""
    ckpt_file = ckpt_dir / f"chunk_{cache_key}.pcm"
    if not ckpt_file.is_file():
        return None
    cached = ckpt_file.read_bytes()
    if not cached or len(cached) % frame_bytes != 0:
        raise ValueError(
            f"{chunk_label} checkpoint {ckpt_file.name} is empty or not aligned to "
            f"{frame_bytes}-byte frames ({len(cached)} bytes)"
        )
    return cached


def _save_gemini_tts_checkpoint_atomic(
    ckpt_dir: Path,
    cache_key: str,
    pcm_bytes: bytes,
) -> Path:
    """Atomically write a normalized 24 kHz mono s16le PCM chunk to checkpoint_dir via temp rename."""
    dest = ckpt_dir / f"chunk_{cache_key}.pcm"
    atomic_write_bytes(dest, pcm_bytes)
    return dest


def _load_gemini_tts_narration_entries(
    *,
    text: str | None,
    script_segments_path: str | Path | None,
    language: str,
    base_dir: str | Path | None,
) -> tuple[list[tuple[object, object, str]], int]:
    """Load narration entries from ``script_segments_path`` or raw ``text``, skipping SDH lines."""
    narration_entries: list[tuple[object, object, str]] = []
    skipped_sdh = 0

    if script_segments_path is not None:
        seg_path = _validate_safe_path(script_segments_path, label="script_segments_path", base_dir=base_dir)
        seg_payload = read_json_file(seg_path)
        segments = seg_payload.get("segments") if isinstance(seg_payload, Mapping) else seg_payload
        lang_key = "en" if str(language or "ar").strip().lower().startswith("en") else "ar"
        for seg in segments or ():
            if not isinstance(seg, Mapping):
                continue
            kind = str(seg.get("kind") or "narration").strip().lower()
            if kind == "sdh":
                skipped_sdh += 1
                continue
            if kind != "narration":
                continue
            line = str(seg.get(lang_key) or "").strip()
            if line:
                narration_entries.append((seg.get("chapter"), seg.get("paragraph"), line))
    elif text is not None and str(text).strip():
        narration_entries.append((None, None, str(text).strip()))
    else:
        raise ValueError("synthesize_gemini_tts requires either non-empty text or script_segments_path")

    if not narration_entries:
        raise ValueError("No narration text found to synthesize")
    return narration_entries, skipped_sdh


def _synthesize_gemini_tts_chunk(
    chunk_text: str,
    *,
    chunk_label: str,
    url: str,
    headers: Mapping[str, str],
    voice_name: str,
    model_slug: str,
    language: str,
    ckpt_path: Path | None,
    sr_in: int,
    ch_in: int,
    sw_in: int,
    frame_bytes: int,
    timeout: float,
    max_retries: int,
    use_soxr: bool | None,
    transport,
) -> tuple[bytes, int, int, bool]:
    """Synthesize or load a single Gemini TTS chunk and return ``(pcm, src_rate, retries, hit)``."""
    cache_key = (
        _gemini_tts_chunk_cache_key(model=model_slug, voice_name=str(voice_name), language=str(language), text=chunk_text)
        if ckpt_path is not None
        else None
    )

    if ckpt_path is not None and cache_key is not None:
        cached_pcm = _load_gemini_tts_checkpoint(ckpt_path, cache_key, frame_bytes=frame_bytes, chunk_label=chunk_label)
        if cached_pcm is not None:
            return cached_pcm, sr_in, 0, True

    req_payload = {
        "contents": [{"parts": [{"text": chunk_text}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": str(voice_name)}}},
        },
    }
    resp_obj, chunk_retries = _request_gemini_tts_chunk(
        url,
        req_payload,
        headers,
        timeout=float(timeout),
        max_retries=max_retries,
        transport=transport,
        chunk_label=chunk_label,
    )

    chunk_pcm_list: list[bytes] = []
    chunk_src_rates: list[int] = []
    for cand in (resp_obj or {}).get("candidates") or ():
        parts = ((cand or {}).get("content") or {}).get("parts") or ()
        for part in parts:
            inline = (part or {}).get("inlineData") or (part or {}).get("inline_data") or {}
            b64_data = inline.get("data")
            if isinstance(b64_data, str) and b64_data:
                part_mime = inline.get("mimeType") or inline.get("mime_type")
                try:
                    raw_part = base64.b64decode(b64_data, validate=True)
                except (binascii.Error, ValueError) as exc:
                    raise ValueError(f"{chunk_label} contains invalid base64 audio data: {exc}") from exc
                norm_pcm, src_rate = _decode_and_normalize_gemini_tts_part(
                    raw_part,
                    part_mime,
                    chunk_label=chunk_label,
                    target_rate=sr_in,
                    target_channels=ch_in,
                    target_sample_width=sw_in,
                    use_soxr=use_soxr,
                    timeout=float(timeout),
                )
                chunk_pcm_list.append(norm_pcm)
                chunk_src_rates.append(src_rate)

    chunk_pcm = b"".join(chunk_pcm_list)
    if not chunk_pcm:
        raise RuntimeError(f"{chunk_label} contained no audio inlineData PCM bytes")
    if len(chunk_pcm) % frame_bytes != 0:
        raise ValueError(f"{chunk_label} PCM byte length ({len(chunk_pcm)}) " f"is not aligned to {frame_bytes}-byte frames")

    if ckpt_path is not None and cache_key is not None:
        _save_gemini_tts_checkpoint_atomic(ckpt_path, cache_key, chunk_pcm)

    return chunk_pcm, (chunk_src_rates[0] if chunk_src_rates else sr_in), chunk_retries, False


def _am_resolve_gemini_tts_endpoint(model: str, api_key: str | None, transport: object) -> tuple[str, str, dict[str, str]]:
    model_slug = str(model or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9._-]+", model_slug):
        raise ValueError(f"Invalid Gemini TTS model identifier: {model!r}")
    require_online("Gemini TTS synthesis")
    eff_key = api_key if api_key is not None else os.environ.get("GEMINI_API_KEY")
    if transport is None and not eff_key:
        raise RuntimeError("GEMINI_API_KEY environment variable is required for live Gemini 3.8 Flash TTS synthesis")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_slug}:generateContent"
    parsed_url = urllib.parse.urlparse(url)
    if parsed_url.scheme != "https" or parsed_url.netloc != "generativelanguage.googleapis.com":
        raise ValueError(f"Unsafe Gemini TTS endpoint URL: {url!r}")
    return model_slug, url, {"Content-Type": "application/json", "x-goog-api-key": str(eff_key or "")}


def synthesize_gemini_tts(
    out_wav: str | Path,
    *,
    text: str | None = None,
    script_segments_path: str | Path | None = None,
    language: str = "ar",
    voice_name: str = "Kore",
    model: str = "gemini-3.8-flash-tts",
    api_key: str | None = None,
    master_48k: bool = False,
    standard: str = "youtube",
    use_soxr: bool | None = None,
    base_dir: str | Path | None = None,
    timeout: float = 60.0,
    max_chunk_chars: int = DEFAULT_GEMINI_TTS_MAX_CHUNK_CHARS,
    max_retries: int = DEFAULT_GEMINI_TTS_MAX_RETRIES,
    checkpoint_dir: str | Path | None = None,
    transport=None,
) -> dict[str, object]:
    """Synthesize narration audio via Gemini 3.8 Flash TTS (24 kHz PCM -> WAV), optionally mastering to 48 kHz."""
    if isinstance(max_chunk_chars, bool) or not isinstance(max_chunk_chars, int) or max_chunk_chars <= 0:
        raise ValueError(f"max_chunk_chars must be a positive integer, got {max_chunk_chars!r}")
    if isinstance(max_retries, bool) or not isinstance(max_retries, int) or max_retries < 0:
        raise ValueError(f"max_retries must be a non-negative integer, got {max_retries!r}")
    _am_parse_positive_duration(timeout, label="timeout")

    out_path = _validate_safe_path(out_wav, label="out_wav", base_dir=base_dir)
    ckpt_path = _validate_safe_path(checkpoint_dir, label="checkpoint_dir", base_dir=base_dir) if checkpoint_dir is not None else None
    narration_entries, skipped_sdh = _load_gemini_tts_narration_entries(
        text=text, script_segments_path=script_segments_path, language=language, base_dir=base_dir,
    )
    model_slug, url, headers = _am_resolve_gemini_tts_endpoint(model, api_key, transport)

    chunks = _partition_gemini_tts_chunks(narration_entries, max_chunk_chars=max_chunk_chars)
    sr_in = int(GEMINI_TTS_AUDIO_SPEC["ingest_sample_rate_hz"])
    ch_in = int(GEMINI_TTS_AUDIO_SPEC["ingest_channels"])
    sw_in = int(GEMINI_TTS_AUDIO_SPEC["ingest_bit_depth"]) // 8
    frame_bytes = ch_in * sw_in

    pcm_parts: list[bytes] = []
    normalized_chunk_rates: list[int] = []
    total_retries = checkpoint_hits = 0
    for chunk_idx, chunk in enumerate(chunks):
        chunk_pcm, src_rate, chunk_retries, cache_hit = _synthesize_gemini_tts_chunk(
            str(chunk["text"]), chunk_label=f"Gemini TTS chunk {chunk_idx + 1}/{len(chunks)}",
            url=url, headers=headers, voice_name=voice_name, model_slug=model_slug,
            language=language, ckpt_path=ckpt_path, sr_in=sr_in, ch_in=ch_in, sw_in=sw_in,
            frame_bytes=frame_bytes, timeout=float(timeout), max_retries=max_retries,
            use_soxr=use_soxr, transport=transport,
        )
        total_retries += chunk_retries
        checkpoint_hits += int(bool(cache_hit))
        normalized_chunk_rates.append(src_rate)
        pcm_parts.append(chunk_pcm)

    pcm_bytes = b"".join(pcm_parts)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    master_report: dict[str, object] | None = None
    if master_48k:
        with tempfile.TemporaryDirectory(prefix="gemini_tts_") as tmp_dir_str:
            raw_wav = _wrap_gemini_pcm_default(pcm_bytes, Path(tmp_dir_str) / "raw_24k.wav")
            master_report = master_gemini_tts_wav(raw_wav, out_path, standard=standard, output_format="wav", use_soxr=use_soxr)
    else:
        _wrap_gemini_pcm_default(pcm_bytes, out_path, base_dir=base_dir)

    return {
        "out_wav": str(out_path), "model": model, "voice_name": voice_name, "language": language,
        "narration_segments": len(narration_entries), "skipped_sdh_segments": skipped_sdh,
        "chunk_count": len(chunks), "chunk_segment_counts": [int(c["segment_count"]) for c in chunks],
        "max_chunk_chars": max_chunk_chars, "max_retries": max_retries, "retry_count": total_retries,
        "normalized_chunk_rates": normalized_chunk_rates, "checkpoint_hits": checkpoint_hits,
        "checkpoint_dir": str(ckpt_path) if ckpt_path is not None else None,
        "pcm_bytes": len(pcm_bytes), "ingest_sample_rate_hz": sr_in,
        "mastered_48k": bool(master_48k), "master_report": master_report,
    }


def _build_tts_predynamics_stages(*, use_soxr: bool | None = None) -> list[str]:
    """Return pre-dynamics TTS voice stages (48 kHz resample, stereo float, HPF, EQ, deesser)."""
    resample = _resample_48k_filter(use_soxr=use_soxr)
    return [
        resample,
        "aformat=sample_fmts=fltp:channel_layouts=stereo",
        str(GEMINI_TTS_AUDIO_SPEC["highpass_filter"]),
        str(GEMINI_TTS_AUDIO_SPEC["eq_deharsh_filter"]),
        str(GEMINI_TTS_AUDIO_SPEC["eq_presence_filter"]),
        str(GEMINI_TTS_AUDIO_SPEC["deesser_filter"]),
    ]


def _build_voice_prep_chain(
    *,
    use_soxr: bool | None = None,
    tts_mastering: bool = False,
    voice_align_db: float = 0.0,
) -> str:
    """Build the unified pre-mix voice preparation chain with linear alignment gain applied
    strictly before dynamics (`acompressor` + `-3.0 dBFS` safety limiter)."""
    if isinstance(voice_align_db, bool) or not isinstance(voice_align_db, (int, float)) or not math.isfinite(float(voice_align_db)):
        raise ValueError(f"voice_align_db must be a finite number, got {voice_align_db!r}")
    align_db = max(MLA_PREMIX_GAIN_MIN_DB, min(MLA_PREMIX_GAIN_MAX_DB, float(voice_align_db)))
    if tts_mastering:
        return build_tts_mastering_filter(use_soxr=use_soxr, voice_align_db=align_db, include_loudnorm=False)
    return _build_pre_loudnorm_conditioning_chain(use_soxr=use_soxr, pre_loudnorm_gain_db=align_db, include_limiter=True)


def build_tts_mastering_filter(
    *,
    use_soxr: bool | None = None,
    voice_align_db: float = 0.0,
    measured_loudnorm: Mapping[str, object] | None = None,
    target_lufs: float = -14.0,
    true_peak_dbtp: float = -1.0,
    lra: float = 11.0,
    include_loudnorm: bool = True,
    print_format: str | None = None,
    include_post_loudnorm_resample: bool | None = None,
    pad_duration_s: float | None = None,
    aac_headroom: bool = False,
) -> str:
    """Build the broadcast voice mastering filter chain for Gemini 3.8 Flash TTS PCM WAV
    in clean pre-dynamics and dynamics stages:

    1. Pre-dynamics: 48 kHz resample (`soxr` when available), stereo float, 80 Hz HPF, EQ, deesser.
    2. Optional linear alignment gain (`volume={align_db}dB`), strictly BEFORE dynamics.
    3. Dynamics: transparent `acompressor` + `-3.0 dBFS` pre-mix safety limiter (`0.7079`).
    4. Optional EBU R128 `loudnorm` + 48 kHz resample (+ `AAC_PEAK_LIMITER_FILTER` when `aac_headroom=True`).
    """
    if isinstance(voice_align_db, bool) or not isinstance(voice_align_db, (int, float)) or not math.isfinite(float(voice_align_db)):
        raise ValueError(f"voice_align_db must be a finite number, got {voice_align_db!r}")
    align_db = max(MLA_PREMIX_GAIN_MIN_DB, min(MLA_PREMIX_GAIN_MAX_DB, float(voice_align_db)))
    resample = _resample_48k_filter(use_soxr=use_soxr)
    stages = _build_tts_predynamics_stages(use_soxr=use_soxr)
    if abs(align_db) >= 0.005:
        stages.append(f"volume={align_db:.2f}dB")
    stages.extend([str(GEMINI_TTS_AUDIO_SPEC["compressor_filter"]), PREMIX_SAFETY_LIMITER_FILTER])
    if include_loudnorm:
        eff_tp = _effective_true_peak_dbtp(true_peak_dbtp, aac_headroom=aac_headroom)
        if pad_duration_s is not None and pad_duration_s > 0.0:
            stages.append(f"apad=whole_dur={float(pad_duration_s):.6f}")
        stages.append(
            _build_loudnorm_filter(
                target_lufs=target_lufs,
                true_peak_dbtp=eff_tp,
                lra=lra,
                measured_loudnorm=measured_loudnorm,
                print_format=print_format,
            )
        )
        need_post_resample = (
            (print_format != "json")
            if include_post_loudnorm_resample is None
            else bool(include_post_loudnorm_resample)
        )
        if need_post_resample:
            # loudnorm internally upsamples to 192 kHz; resample back cleanly to 48 kHz and apply post-resample limiter
            stages.append(resample)
            stages.append("aformat=sample_fmts=fltp:channel_layouts=stereo")
            stages.append(_post_resample_peak_limiter(aac_headroom=aac_headroom))
    return ",".join(stages)


def wrap_gemini_tts_pcm_to_wav(
    pcm_input: bytes | bytearray | memoryview | str | Path,
    out_wav: str | Path,
    *,
    sample_rate: int = 24000,
    channels: int = 1,
    sample_width: int = 2,
    base_dir: str | Path | None = None,
) -> Path:
    """Wrap raw Gemini 3.8 Flash TTS 24 kHz 16-bit signed little-endian PCM
    (`pcm_s16le`) into an uncompressed RIFF WAVE (`.wav`) file without any lossy
    transcoding. If `pcm_input` is already a valid uncompressed WAV matching the
    requested format, validates and copies its PCM payload cleanly."""
    if sample_rate <= 0:
        raise ValueError(f"sample_rate must be positive, got {sample_rate!r}")
    if channels not in (1, 2):
        raise ValueError(f"channels must be 1 or 2, got {channels!r}")
    if sample_width != 2:
        raise ValueError(f"Gemini TTS PCM requires 16-bit (sample_width=2), got {sample_width!r}")

    def _resolve_target(p: str | Path, label: str) -> Path:
        return validate_contained_path(p, base_dir, label=label) if base_dir is not None else _validate_safe_path(p, label=label)

    dest = _resolve_target(out_wav, "out_wav")
    dest.parent.mkdir(parents=True, exist_ok=True)

    if isinstance(pcm_input, (bytes, bytearray, memoryview)):
        raw = bytes(pcm_input)
    else:
        src = _resolve_target(pcm_input, "pcm_input")
        if not src.is_file():
            raise FileNotFoundError(f"Gemini TTS PCM input not found: {src}")
        raw = src.read_bytes()

    if not raw:
        raise ValueError("Gemini TTS PCM input is empty")

    # If already a RIFF/WAVE container, validate PCM parameters and extract frames
    if len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WAVE":
        with wave.open(io.BytesIO(raw), "rb") as wf_in:
            if wf_in.getcomptype() != "NONE":
                raise ValueError(f"Expected uncompressed PCM WAV, got comptype={wf_in.getcomptype()!r}")
            if wf_in.getsampwidth() != sample_width:
                raise ValueError(f"Expected {sample_width * 8}-bit WAV, got {wf_in.getsampwidth() * 8}-bit")
            if wf_in.getnchannels() != channels:
                raise ValueError(f"Expected {channels} channel(s), got {wf_in.getnchannels()}")
            if wf_in.getframerate() != sample_rate:
                raise ValueError(f"Expected {sample_rate} Hz WAV, got {wf_in.getframerate()} Hz")
            pcm_frames = wf_in.readframes(wf_in.getnframes())
    else:
        frame_bytes = channels * sample_width
        if len(raw) % frame_bytes != 0:
            raise ValueError(f"Raw PCM byte length ({len(raw)}) is not aligned to {frame_bytes}-byte frames")
        pcm_frames = raw

    with wave.open(str(dest), "wb") as wf_out:
        wf_out.setnchannels(channels)
        wf_out.setsampwidth(sample_width)
        wf_out.setframerate(sample_rate)
        wf_out.writeframes(pcm_frames)

    return dest


def _run_tts_loudnorm_pass1(
    ffmpeg_src: Path,
    *,
    safe_ffmpeg_src: str,
    soxr_enabled: bool,
    target_lufs: float,
    eff_tp: float,
    short_pad_s: float | None,
    use_aac_headroom: bool,
    timeout: float,
) -> tuple[float, dict[str, object] | None]:
    """Measure TTS voice alignment gain and Pass 1 EBU R128 loudness stats."""
    voice_align_db = probe_voice_alignment_gain_db(
        ffmpeg_src,
        target_lufs=target_lufs,
        use_soxr=soxr_enabled,
        tts_mastering=True,
        pad_duration_s=short_pad_s,
        timeout=timeout,
    )
    pass1_af = build_tts_mastering_filter(
        use_soxr=soxr_enabled,
        voice_align_db=voice_align_db,
        target_lufs=target_lufs,
        true_peak_dbtp=eff_tp,
        include_loudnorm=True,
        print_format="json",
        pad_duration_s=short_pad_s,
        aac_headroom=use_aac_headroom,
    )
    pass1 = run_subprocess(
        [*_ffmpeg_base_cmd(loglevel=None, vn=True), *_ffmpeg_local_input(safe_ffmpeg_src), "-af", pass1_af, "-f", "null", "-"],
        check=True,
        on_error="raise",
        timeout=timeout,
    )
    return voice_align_db, _am_extract_valid_loudnorm(pass1.stderr or "")


def _build_tts_master_encode_cmd(
    *,
    safe_ffmpeg_src: str,
    safe_dest: str,
    dest: Path,
    pass2_af: str,
    fmt: str,
    resolved_profile: str | None,
    audio_bitrate: str | None,
    iso2: str,
) -> tuple[list[str], str, str | None]:
    """Build the Pass 2 FFmpeg encode command for WAV or AAC-LC TTS mastering."""
    cmd: list[str] = [*_ffmpeg_base_cmd(), *_ffmpeg_local_input(safe_ffmpeg_src), "-vn", "-af", pass2_af]
    if fmt == "wav":
        cmd.extend(_am_dubbing_wav_out_args(safe_dest))
        return cmd, DUBBING_STEM_CODEC, None

    codec = str(GEMINI_TTS_AUDIO_SPEC["delivery_codec"])
    bitrates = GEMINI_TTS_AUDIO_SPEC["delivery_bitrates"]
    default_br = (
        str(bitrates[resolved_profile])
        if (resolved_profile and isinstance(bitrates, Mapping) and resolved_profile in bitrates)
        else "384k"
    )
    bitrate_used = str(audio_bitrate or default_br)
    cmd.extend([
        "-c:a", codec,
        "-profile:a", str(GEMINI_TTS_AUDIO_SPEC["delivery_profile"]),
        "-b:a", bitrate_used,
        "-ar", str(DUBBING_STEM_SAMPLE_RATE),
        "-ac", str(DUBBING_STEM_CHANNELS),
        "-map_metadata", "-1",
    ])
    # Only emit MP4/MOV muxer & stream language flags for container outputs (.m4a/.mp4/.mov), never raw ADTS .aac
    if dest.suffix.lower() != ".aac":
        cmd.extend(["-metadata:s:a:0", f"language={iso2}", "-use_editlist", "0", "-movflags", "+faststart+negative_cts_offsets"])
    cmd.append(safe_dest)
    return cmd, codec, bitrate_used


def master_gemini_tts_wav(
    input_wav: str | Path, out_path: str | Path, *,
    profile_name: str | None = None, standard: str = "youtube", output_format: str = "wav",
    audio_bitrate: str | None = None, use_soxr: bool | None = None, voice_pcm: bool = False,
    language: str = "ara", aac_headroom: bool | None = None, timeout: float = DEFAULT_FFMPEG_TIMEOUT,
) -> dict[str, object]:
    """Master an uncompressed Gemini 3.8 Flash TTS PCM WAV (or raw 24 kHz s16le PCM)
    using two-pass EBU R128 loudness normalization (-14.0 LUFS / <= -1.0 dBTP) and
    high-precision 48 kHz resampling into 24-bit WAV or stereo AAC-LC."""
    if standard not in LOUDNESS_TARGETS:
        raise ValueError(f"Unsupported loudness standard: {standard!r}")
    fmt = str(output_format or "wav").strip().lower()
    if fmt not in ("wav", "aac"):
        raise ValueError(f"Unsupported output_format {output_format!r}; expected 'wav' or 'aac'")
    _, iso2 = _normalize_mla_lang(language)
    resolved_profile = resolve_export_profile_name(profile_name) if profile_name is not None else None
    src = _validate_safe_path(input_wav, label="input_wav")
    dest = _validate_safe_path(out_path, label="out_path")
    dest.parent.mkdir(parents=True, exist_ok=True)

    target = LOUDNESS_TARGETS[standard]
    target_lufs, target_tp = float(target["lufs"]), float(target["tp"])
    use_aac_headroom = (fmt == "aac") if aac_headroom is None else bool(aac_headroom)
    eff_tp = _effective_true_peak_dbtp(target_tp, aac_headroom=use_aac_headroom)
    soxr_enabled = _resolve_soxr_flag(use_soxr)

    tmp_pcm_dir: tempfile.TemporaryDirectory[str] | None = None
    ffmpeg_src = src
    try:
        if _is_raw_pcm_input(src, voice_pcm=voice_pcm):
            tmp_pcm_dir = tempfile.TemporaryDirectory(prefix="gemini_tts_pcm_")
            ffmpeg_src = _wrap_gemini_pcm_default(src, Path(tmp_pcm_dir.name) / "gemini_tts_24k.wav")
        clip_duration_s = _probe_audio_duration_safe(ffmpeg_src)
        is_short_clip = clip_duration_s is not None and clip_duration_s < MIN_LOUDNORM_DURATION_S
        short_pad_s = LOUDNORM_SHORT_CLIP_PAD_S if is_short_clip else None

        safe_ffmpeg_src, safe_dest = safe_ffmpeg_io_path(ffmpeg_src, label="input_wav"), safe_ffmpeg_io_path(dest, label="out_path")
        voice_align_db, measured = _run_tts_loudnorm_pass1(
            ffmpeg_src, safe_ffmpeg_src=safe_ffmpeg_src, soxr_enabled=soxr_enabled,
            target_lufs=target_lufs, eff_tp=eff_tp, short_pad_s=short_pad_s,
            use_aac_headroom=use_aac_headroom, timeout=timeout,
        )
        use_linear_loudnorm = measured is not None
        pass2_af = build_tts_mastering_filter(
            use_soxr=soxr_enabled, voice_align_db=voice_align_db, measured_loudnorm=measured,
            target_lufs=target_lufs, true_peak_dbtp=eff_tp, include_loudnorm=use_linear_loudnorm,
            pad_duration_s=short_pad_s if use_linear_loudnorm else None, aac_headroom=use_aac_headroom,
        )
        if is_short_clip and use_linear_loudnorm and clip_duration_s is not None:
            pass2_af = f"{pass2_af},atrim=0:{clip_duration_s:.6f},asetpts=PTS-STARTPTS"
        cmd, codec, bitrate_used = _build_tts_master_encode_cmd(
            safe_ffmpeg_src=safe_ffmpeg_src, safe_dest=safe_dest, dest=dest, pass2_af=pass2_af,
            fmt=fmt, resolved_profile=resolved_profile, audio_bitrate=audio_bitrate, iso2=iso2,
        )
        run_subprocess(cmd, check=True, on_error="raise", timeout=timeout)
    finally:
        if tmp_pcm_dir is not None:
            tmp_pcm_dir.cleanup()

    return {
        "out_path": dest, "iso_639_2": iso2, "used_soxr": soxr_enabled, "output_format": fmt,
        "codec": codec, "audio_profile": str(GEMINI_TTS_AUDIO_SPEC["delivery_profile"]) if fmt == "aac" else None,
        "audio_bitrate": bitrate_used, "sample_rate": DUBBING_STEM_SAMPLE_RATE, "channels": DUBBING_STEM_CHANNELS,
        "target_lufs": target_lufs, "true_peak_dbtp": target_tp,
        "pass1_measured": measured, "loudnorm_fallback": not use_linear_loudnorm,
    }


def probe_video_field_order(
    video_path: str | Path,
    timeout: float = DEFAULT_FFPROBE_TIMEOUT,
) -> str:
    """Return the ffprobe `field_order` of stream `v:0` via shared ``ffprobe_typed`` helper."""
    safe_video = _guard_media_path(video_path, label="video_path")
    return ffprobe_typed(
        safe_video, "stream=field_order", select_streams="v:0", lowercase=True, timeout=timeout, check=True, runner=run_subprocess
    )


def _is_interlaced_field_order(field_order: str | None) -> bool:
    return (field_order or "").strip().lower() in {"tt", "bb", "tb", "bt"}


def get_export_profile(
    profile_name: str,
    *,
    video_codec: str | None = None,
) -> dict[str, object]:
    """Return a deep copy of a canonical main 16:9 SDR ITU-R BT.709 export profile specification
    (`youtube-8k60` [H.265 / HEVC Main] or `facebook-1080p60` [H.264 High@L4.2])."""
    key = str(profile_name or "").strip().lower()
    canonical = EXPORT_PROFILE_ALIASES.get(key, key)
    if canonical in EXPORT_PROFILES:
        if video_codec is not None:
            vc = str(video_codec).strip().lower()
            if vc not in {"hevc", "h265", "libx265", "h264", "libx264"}:
                raise ValueError(f"Unsupported video_codec override {video_codec!r}")
        return copy.deepcopy(EXPORT_PROFILES[canonical])
    supported = ", ".join(EXPORT_PROFILES.keys())
    raise ValueError(f"Unsupported export profile {profile_name!r}; expected one of: {supported}")


def probe_has_audio_stream(
    media_path: str | Path,
    timeout: float = DEFAULT_FFPROBE_TIMEOUT,
) -> bool:
    """Return True if `media_path` contains at least one audio stream via shared ``ffprobe_json``."""
    safe_media = _guard_media_path(media_path, label="media_path")
    payload = ffprobe_json(
        safe_media,
        select_streams="a",
        entries=("stream=index",),
        timeout=timeout,
        check=False,
        runner=run_subprocess,
    )
    streams = payload.get("streams")
    if isinstance(streams, list):
        return len(streams) > 0
    return True


def _measure_loudnorm_pass1(
    media_path: str | Path,
    *,
    target_lufs: float = -14.0,
    true_peak_dbtp: float = -1.0,
    lra: float = 11.0,
    pad_duration_s: float | None = None,
    pre_loudnorm_gain_db: float = 0.0,
    use_soxr: bool | None = None,
    timeout: float = DEFAULT_FFMPEG_TIMEOUT,
) -> dict[str, object] | None:
    """Run pass-1 EBU R128 loudnorm analysis (`-vn`, `-f null -`) with unified 48 kHz stereo pre-conditioning."""
    safe_media = _guard_media_path(media_path, label="media_path")
    base_ln = _build_loudnorm_filter(target_lufs=target_lufs, true_peak_dbtp=true_peak_dbtp, lra=lra, print_format="json")
    af_parts: list[str] = [
        _build_pre_loudnorm_conditioning_chain(
            use_soxr=use_soxr,
            pre_loudnorm_gain_db=pre_loudnorm_gain_db,
            include_limiter=True,
        )
    ]
    if pad_duration_s and pad_duration_s > 0.0:
        af_parts.append(f"apad=whole_dur={float(pad_duration_s):.6f}")
    af_parts.append(base_ln)
    af = ",".join(af_parts)
    proc = run_subprocess(
        [*_ffmpeg_base_cmd(loglevel=None, vn=True), *_ffmpeg_local_input(safe_media), "-af", af, "-f", "null", "-"],
        check=True,
        on_error="raise",
        timeout=timeout,
    )
    cand = parse_loudnorm_json_stderr(proc.stderr or "")
    return cand if _is_valid_loudnorm_stats(cand) else None


def _extract_input_color_kwargs(v_meta: Mapping[str, object]) -> dict[str, str | None]:
    """Extract canonical SDR `input_color_*` keyword arguments from an ffprobe video stream dict."""
    return {
        "input_color_space": str(v_meta.get("color_space") or "").strip().lower() or None,
        "input_color_range": str(v_meta.get("color_range") or "").strip().lower() or None,
    }


def _build_video_filter_chain(
    *,
    width: int | None,
    height: int | None,
    fps: int | None,
    pix_fmt: str,
    input_color_space: str | None = None,
    input_color_range: str | None = None,
    input_interlaced: bool = False,
    custom_vf: str | None = None,
) -> str:
    """Build canonical progressive limited-range SDR ITU-R BT.709 video filter chain."""
    cs = (input_color_space or "").strip().lower()
    in_range = _resolve_input_color_range(input_color_range)
    vf_parts: list[str] = [p for p in (custom_vf, "yadif=mode=0:parity=auto:deint=1" if input_interlaced else None) if p]
    if width is not None and height is not None:
        if cs == "bt709":
            vf_parts.append(
                f"scale={width}:{height}:flags=lanczos:in_color_matrix=bt709:in_range=full:out_color_matrix=bt709:out_range=tv"
                if in_range == "full"
                else f"scale={width}:{height}:flags=lanczos"
            )
        else:
            vf_parts.extend([
                f"scale={width}:{height}:flags=lanczos:in_color_matrix=bt601:in_range={in_range}",
                "format=gbrp",
                "scale=out_color_matrix=bt709:out_range=tv",
            ])
    else:
        if cs == "bt709":
            if in_range == "full":
                vf_parts.append("scale=in_color_matrix=bt709:in_range=full:out_color_matrix=bt709:out_range=tv")
        else:
            vf_parts.extend([
                f"scale=in_color_matrix=bt601:in_range={in_range}",
                "format=gbrp",
                "scale=out_color_matrix=bt709:out_range=tv",
            ])
    vf_parts.append("setsar=1")
    if fps is not None:
        vf_parts.append(f"fps={fps}")
    vf_parts.extend([
        "setparams=field_mode=prog:color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv",
        f"format={pix_fmt}",
    ])
    return ",".join(vf_parts)


def _build_x265_video_args(
    *,
    preset: str,
    gop_frames: int,
    spec: Mapping[str, object],
    crf: int | float | str | None = None,
    pass_num: int | None = None,
    passlogfile: str | Path | None = None,
) -> list[str]:
    """Build canonical 8-bit SDR `libx265` (HEVC Main) ITU-R BT.709 encoder flags."""
    refs = int(spec["refs"])
    video_tag = str(spec.get("video_tag") or "hvc1").strip()
    x265_items = [
        "aud=1",
        "hrd=1",
        *([] if video_tag.lower() == "hvc1" else ["repeat-headers=1"]),
        "overscan=show",
        "sar=1",
        "colorprim=bt709",
        "transfer=bt709",
        "colormatrix=bt709",
        "range=limited",
        "chromaloc=0",
        "open-gop=0",
        "scenecut=0",
        f"keyint={gop_frames}",
        f"min-keyint={gop_frames}",
        f"bframes={int(spec['b_frames'])}",
        f"ref={refs}",
        f"aq-mode={int(spec['aq_mode'])}",
        f"level-idc={spec['video_level']}",
    ]
    deblock = spec.get("deblock")
    if deblock:
        x265_items.append(f"deblock={deblock}")
    if pass_num is not None:
        safe_stats = (
            safe_ffmpeg_io_path(passlogfile, label="passlogfile") .replace("\\", "\\\\") .replace(":", "\\:")
        )
        x265_items.extend([f"pass={int(pass_num)}", f"stats={safe_stats}.log"])

    rate_args = ["-crf", str(crf)] if crf is not None else ["-b:v", str(spec["video_bitrate"])]
    tune = spec.get("tune")
    tune_args = ["-tune", str(tune)] if tune else []
    fps_args = ["-r", str(int(spec["fps"]))] if spec.get("fps") else []
    return [
        "-c:v", "libx265",
        "-profile:v", str(spec["video_profile"]),
        "-preset", preset,
        *tune_args,
        "-tag:v", video_tag,
        *fps_args,
        "-g", str(gop_frames),
        "-keyint_min", str(gop_frames),
        "-x265-params", ":".join(x265_items),
        *rate_args,
        "-maxrate", str(spec["maxrate"]),
        "-bufsize", str(spec["bufsize"]),
    ]


def _default_hevc_bt709_spec(*, fps: int | None = None) -> dict[str, object]:
    """Return explicit SDR ITU-R BT.709 HEVC Main defaults for profile-free `codec='hevc'` encodes."""
    base = EXPORT_PROFILES["youtube-8k60"]
    return {
        "video_codec": "libx265",
        "codec_name": "hevc",
        "video_tag": "hvc1",
        "video_profile": "main",
        "video_level": str(base["video_level"]),
        "pix_fmt": "yuv420p",
        "fps": int(fps) if fps else None,
        "sc_threshold": int(base["sc_threshold"]),
        "b_frames": int(base["b_frames"]),
        "refs": int(base["refs"]),
        "aq_mode": int(base["aq_mode"]),
        "tune": str(base["tune"]),
        "deblock": str(base["deblock"]),
        "video_bitrate": str(base["video_bitrate"]),
        "maxrate": str(base["maxrate"]),
        "bufsize": str(base["bufsize"]),
        "color_standard": BT709_STANDARD,
    }


# ITU-T H.264 Annex A High Profile level tiers: (level, max_fs_mbs, max_dpb_mbs, max_mbps, bitrate, maxrate, bufsize)
_H264_ANNEX_A_TIERS: tuple[tuple[str, int, int, int, str, str, str], ...] = (
    ("4.2", 8704, 34816, 522240, "10M", "12M", "20M"),
    ("5.0", 22080, 110400, 589824, "20M", "25M", "40M"),
    ("5.1", 36864, 184320, 983040, "35M", "45M", "70M"),
    ("5.2", 36864, 184320, 2073600, "50M", "68M", "100M"),
    ("6.0", 139264, 696320, 4177920, "80M", "120M", "240M"),
    ("6.1", 139264, 696320, 8355840, "80M", "120M", "240M"),
    ("6.2", 139264, 696320, 16711680, "80M", "120M", "240M"),
)


def _select_h264_level_and_vbv(
    width: int | None,
    height: int | None,
    fps: int | float | Fraction | None,
    *,
    refs: int = 4,
) -> tuple[str, str, str, str]:
    """Select H.264 Annex A High Profile level and VBV budgets from frame size and rate."""
    if width is None or height is None:
        return ("4.2", "10M", "12M", "20M")
    w, h = int(width), int(height)
    if w <= 0 or h <= 0:
        raise ValueError(f"Video dimensions must be positive for H.264 encoding, got {w}x{h}")
    eff_fps = float(fps) if fps is not None else 60.0
    if not math.isfinite(eff_fps) or eff_fps <= 0.0:
        raise ValueError(f"Video frame rate must be positive for H.264 encoding, got {fps!r}")
    frame_mbs = math.ceil(w / 16) * math.ceil(h / 16)
    dpb_mbs = frame_mbs * max(1, int(refs))
    mb_rate = frame_mbs * eff_fps
    for lvl, max_fs, max_dpb, max_mbps, br, maxrate, bufsize in _H264_ANNEX_A_TIERS:
        if frame_mbs <= max_fs and dpb_mbs <= max_dpb and mb_rate <= max_mbps:
            return (lvl, br, maxrate, bufsize)
    raise ValueError(
        f"Resolution {w}x{h}@{eff_fps:g}fps exceeds H.264 High Profile Level 6.2 limits "
        f"(frame_mbs={frame_mbs}, mb_rate={mb_rate:.0f}/s); use HEVC (`--profile youtube-8k60`) instead."
    )


def _default_h264_bt709_spec(
    *,
    width: int | None = None,
    height: int | None = None,
    fps: int | float | Fraction | None = None,
) -> dict[str, object]:
    """Return explicit SDR ITU-R BT.709 H.264 High defaults scaled dynamically to frame size and rate."""
    base = EXPORT_PROFILES["facebook-1080p60"]
    refs = int(base["refs"])
    level, video_bitrate, maxrate, bufsize = _select_h264_level_and_vbv(width, height, fps, refs=refs)
    spec_fps: int | None = None
    if fps is not None:
        fps_f = float(fps)
        if fps_f.is_integer():
            spec_fps = int(fps_f)
    return {
        "video_codec": "libx264",
        "codec_name": "h264",
        "video_tag": str(base["video_tag"]),
        "video_profile": str(base["video_profile"]),
        "video_level": level,
        "pix_fmt": str(base["pix_fmt"]),
        "fps": spec_fps,
        "coder": int(base["coder"]),
        "sc_threshold": int(base["sc_threshold"]),
        "b_frames": int(base["b_frames"]),
        "refs": refs,
        "aq_mode": int(base["aq_mode"]),
        "tune": str(base["tune"]),
        "deblock": str(base["deblock"]),
        "video_bitrate": video_bitrate,
        "maxrate": maxrate,
        "bufsize": bufsize,
        "color_standard": BT709_STANDARD,
    }


def _build_video_encoder_args(
    *,
    preset: str,
    gop_frames: int,
    spec: Mapping[str, object] | None = None,
    codec: str | None = None,
    crf: int | float | str | None = None,
    pass_num: int | None = None,
    passlogfile: str | Path | None = None,
    width: int | None = None,
    height: int | None = None,
    fps: int | float | Fraction | None = None,
) -> list[str]:
    """Dispatch canonical SDR ITU-R BT.709 video encoder flags (`libx265` or `libx264`)."""
    v_codec = str(spec.get("video_codec") or "").strip().lower() if spec is not None else ""
    req_codec = str(codec or "").strip().lower()
    if spec is not None and req_codec:
        expected_codec = str(spec.get("codec_name") or "").strip().lower()
        codec_aliases = {"h264": {"h264", "avc", "avc1", "libx264"}, "hevc": {"hevc", "h265", "hvc1", "libx265"}}
        allowed = codec_aliases.get(expected_codec, {expected_codec, v_codec})
        if expected_codec and req_codec not in allowed:
            raise ValueError(f"Export profile {spec.get('name', '<custom>')!r} requires codec {expected_codec!r}, got {codec!r}")
    if (spec is not None and v_codec == "libx265") or (spec is None and req_codec in ("hevc", "h265", "libx265")):
        eff_spec = spec if (spec is not None and v_codec == "libx265") else _default_hevc_bt709_spec()
        return _build_x265_video_args(
            preset=preset,
            gop_frames=gop_frames,
            spec=eff_spec,
            crf=crf,
            pass_num=pass_num,
            passlogfile=passlogfile,
        )
    eff_spec = spec if spec is not None else _default_h264_bt709_spec(width=width, height=height, fps=fps)
    return _build_x264_video_args(
        preset=preset,
        gop_frames=gop_frames,
        spec=eff_spec,
        crf=crf,
        pass_num=pass_num,
        passlogfile=passlogfile,
        width=width,
        height=height,
        fps=fps,
    )


def _build_x264_video_args(
    *,
    preset: str,
    gop_frames: int,
    spec: Mapping[str, object] | None = None,
    crf: int | float | str | None = None,
    pass_num: int | None = None,
    passlogfile: str | Path | None = None,
    width: int | None = None,
    height: int | None = None,
    fps: int | float | Fraction | None = None,
) -> list[str]:
    """Build canonical libx264 SDR ITU-R BT.709 encoder flags shared across profile and master exports."""
    if crf is not None and pass_num is not None:
        raise ValueError("crf cannot be combined with 2-pass bitrate encoding (pass_num)")
    eff_spec = spec if spec is not None else _default_h264_bt709_spec(width=width, height=height, fps=fps)
    refs = int(eff_spec["refs"])
    x264_params = (
        f"open-gop=0:scenecut=0:interlaced=0:tff=0:cabac=1:8x8dct=1:"
        f"aq-mode={int(eff_spec['aq_mode'])}:deblock={eff_spec['deblock']}:ref={refs}:"
        "colorprim=bt709:transfer=bt709:colormatrix=bt709:"
        "chromaloc=0:aud=1:nal-hrd=vbr:fullrange=off"
    )
    rate_args = ["-crf", str(crf)] if crf is not None else ["-b:v", str(eff_spec["video_bitrate"])]
    tag_args = ["-tag:v", str(eff_spec["video_tag"])] if eff_spec.get("video_tag") else []
    fps_args = ["-r", str(int(eff_spec["fps"]))] if eff_spec.get("fps") else []
    args = [
        "-c:v", str(eff_spec["video_codec"]),
        "-profile:v", str(eff_spec["video_profile"]),
        "-level:v", str(eff_spec["video_level"]),
        "-preset", preset,
        "-tune", str(eff_spec["tune"]),
        *tag_args,
        "-coder", str(int(eff_spec["coder"])),
        "-flags", "+cgop-ildct-ilme",
        *fps_args,
        "-g", str(gop_frames),
        "-keyint_min", str(gop_frames),
        "-sc_threshold", str(int(eff_spec["sc_threshold"])),
        "-bf", str(int(eff_spec["b_frames"])),
        "-refs", str(refs),
        "-x264-params", x264_params,
        *rate_args,
        "-maxrate", str(eff_spec["maxrate"]),
        "-bufsize", str(eff_spec["bufsize"]),
    ]
    if pass_num != 1:
        args.extend([
            "-bsf:v",
            "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0:chroma_sample_loc_type=0",
        ])
    if pass_num is not None:
        args.extend(["-pass", str(pass_num), "-passlogfile", safe_ffmpeg_io_path(passlogfile, label="passlogfile")])
    return args


def probe_video_stream_duration(
    video_path: str | Path,
    timeout: float = DEFAULT_FFPROBE_TIMEOUT,
) -> float | None:
    """Probe the exact video stream (`v:0`) duration in seconds via shared ``ffprobe_json``."""
    safe_video = _guard_media_path(video_path, label="video_path")
    payload = ffprobe_json(
        safe_video,
        select_streams="v:0",
        entries=("stream=duration:format=duration",),
        timeout=timeout,
        check=False,
        runner=run_subprocess,
    )
    if not payload:
        return None
    streams = payload.get("streams") or []
    fmt = payload.get("format") or {}
    for candidate in (
        (streams[0].get("duration") if streams and isinstance(streams[0], Mapping) else None),
        fmt.get("duration") if isinstance(fmt, Mapping) else None,
    ):
        if candidate in (None, "", "N/A"):
            continue
        try:
            val = float(candidate)
        except (TypeError, ValueError):
            continue
        if math.isfinite(val) and val > 0.0:
            return val
    return None


def _build_export_audio_filter(
    *,
    apply_loudnorm: bool,
    lufs: float,
    tp: float,
    use_soxr: bool | None,
    measured_loudnorm: Mapping[str, object] | None,
    loudnorm_pad_duration_s: float | None,
    audio_duration: float | None,
    video_duration: float | None,
    aac_headroom: bool = True,
    require_measured_loudnorm: bool = False,
    pre_loudnorm_gain_db: float = 0.0,
) -> tuple[str, list[str]]:
    """Build canonical 48 kHz audio filter chain (2-pass or single-pass loudnorm with
    `-1.5 dBTP` AAC-LC headroom and post-loudnorm peak limiting, video-duration pad/trim,
    and mandatory `-shortest`)."""
    af_stages: list[str] = []
    resample = _resample_48k_filter(use_soxr=use_soxr)
    eff_tp = _effective_true_peak_dbtp(tp, aac_headroom=aac_headroom)
    if apply_loudnorm:
        if measured_loudnorm is None and require_measured_loudnorm:
            raise ValueError("measured_loudnorm stats are required when apply_loudnorm=True and require_measured_loudnorm=True")
        ln = _build_loudnorm_filter(target_lufs=lufs, true_peak_dbtp=eff_tp, measured_loudnorm=measured_loudnorm)
        af_stages.append(
            _build_pre_loudnorm_conditioning_chain(
                use_soxr=use_soxr,
                pre_loudnorm_gain_db=pre_loudnorm_gain_db,
                include_limiter=True,
            )
        )
        if loudnorm_pad_duration_s is not None and loudnorm_pad_duration_s > 0.0:
            af_stages.append(f"apad=whole_dur={float(loudnorm_pad_duration_s):.6f}")
        af_stages.extend([ln, resample, _post_resample_peak_limiter(aac_headroom=aac_headroom)])
        if loudnorm_pad_duration_s is not None and audio_duration is not None and audio_duration > 0.0:
            af_stages.extend([f"atrim=0:{float(audio_duration):.6f}", "asetpts=PTS-STARTPTS"])
    else:
        af_stages.extend([resample, _post_resample_peak_limiter(aac_headroom=aac_headroom)])

    if video_duration is not None:
        vdur = float(video_duration)
        af_stages.extend([f"apad=whole_dur={vdur:.6f}", f"atrim=0:{vdur:.6f}", "asetpts=PTS-STARTPTS"])
        return ",".join(af_stages), ["-shortest"]
    af_stages.append("apad")
    return ",".join(af_stages), ["-shortest"]


def _build_mp4_muxer_flags(
    *,
    has_audio: bool = True,
    language: str = "ara",
    extra_flags: Sequence[str] = (),
) -> list[str]:
    """Assemble canonical MP4 container hygiene flags shared across all MP4 export builders."""
    flags: list[str] = ["-map_metadata", "-1", "-metadata:s:v:0", f"language={language}"]
    if has_audio:
        flags.extend(["-metadata:s:a:0", f"language={language}"])
    flags.extend(["-use_editlist", "0", "-movflags", "+faststart+negative_cts_offsets", *extra_flags])
    return flags


def build_export_profile_cmd(
    video_path: str | Path, out_path: str | Path, profile_name: str, *,
    audio_path: str | Path | None = None, preset: str | None = None, crf: int | float | None = None,
    input_color_space: str | None = None, input_color_range: str | None = None,
    input_interlaced: bool = False, apply_loudnorm: bool = True, use_soxr: bool | None = None,
    measured_loudnorm: Mapping[str, object] | None = None, pass_num: int | None = None,
    passlogfile: str | Path | None = None, has_audio: bool = True, video_duration: float | None = None,
    loudnorm_pad_duration_s: float | None = None, audio_duration: float | None = None,
    require_measured_loudnorm: bool = False, pre_loudnorm_gain_db: float = 0.0,
    standard: str | None = None,
) -> list[str]:
    """Construct the canonical FFmpeg command for a 16:9 SDR ITU-R BT.709 export profile
    (`youtube-8k60` or `facebook-1080p60`)."""
    _am_validate_two_pass_args(pass_num, passlogfile, crf=crf, check_crf=True)
    if video_duration is not None:
        _am_validate_positive_float(video_duration, "video_duration")
    if standard is not None and standard not in LOUDNESS_TARGETS:
        raise ValueError(f"Unsupported loudness standard: {standard}")
    spec = get_export_profile(profile_name)
    v_path = _validate_safe_path(video_path, label="video_path")
    o_path = Path(os.devnull) if pass_num == 1 else _validate_safe_path(out_path, label="out_path")
    a_path = _validate_safe_path(audio_path, label="audio_path") if (audio_path is not None and pass_num != 1) else None
    safe_v = safe_ffmpeg_io_path(v_path, label="video_path")
    safe_o = os.devnull if pass_num == 1 else safe_ffmpeg_io_path(o_path, label="out_path")

    pix_fmt = str(spec["pix_fmt"])
    vf = _build_video_filter_chain(
        width=int(spec["width"]), height=int(spec["height"]), fps=int(spec["fps"]), pix_fmt=pix_fmt,
        input_color_space=input_color_space, input_color_range=input_color_range, input_interlaced=input_interlaced,
    )
    video_args = _build_video_encoder_args(
        preset=str(preset or spec["preset"]), gop_frames=int(spec["gop_frames"]),
        spec=spec, crf=crf, pass_num=pass_num, passlogfile=passlogfile,
    )
    cmd: list[str] = [*_ffmpeg_base_cmd(hide_banner=False, loglevel=None), *_ffmpeg_local_input(safe_v)]
    if a_path is not None:
        cmd.extend([*_ffmpeg_local_input(safe_ffmpeg_io_path(a_path, label="audio_path")), "-map", "0:v:0", "-map", "1:a:0"])
    cmd.extend(["-vf", vf, *video_args, "-pix_fmt", pix_fmt, *_color_flags_for_spec(spec)])
    if pass_num == 1:
        return cmd + ["-an", "-f", "null", "-"]
    if not has_audio and a_path is None:
        return cmd + ["-an", *_build_mp4_muxer_flags(has_audio=False), safe_o]

    eff_lufs = float(LOUDNESS_TARGETS[standard]["lufs"]) if standard is not None else float(spec["loudness_lufs"])
    eff_tp_val = float(LOUDNESS_TARGETS[standard]["tp"]) if standard is not None else float(spec["true_peak_dbtp"])
    af_chain, shortest_flags = _build_export_audio_filter(
        apply_loudnorm=apply_loudnorm, lufs=eff_lufs, tp=eff_tp_val,
        use_soxr=use_soxr, measured_loudnorm=measured_loudnorm, loudnorm_pad_duration_s=loudnorm_pad_duration_s,
        audio_duration=audio_duration, video_duration=video_duration, aac_headroom=_profile_uses_aac_headroom(spec),
        require_measured_loudnorm=require_measured_loudnorm, pre_loudnorm_gain_db=pre_loudnorm_gain_db,
    )
    return cmd + [
        "-af", af_chain, "-c:a", str(spec["audio_codec"]), "-profile:a", str(spec["audio_profile"]),
        "-b:a", str(spec["audio_bitrate"]), "-ar", str(int(spec["audio_sample_rate"])),
        "-ac", str(int(spec["audio_channels"])),
        *_build_mp4_muxer_flags(has_audio=True, extra_flags=shortest_flags), safe_o,
    ]


def build_encode_cmd(
    video: str | Path, audio: str | Path, out: str | Path, codec: str,
    crf: int | str | None, preset: str, vdur: float, *,
    video_info: Mapping[str, object] | None = None, fps: int | str | Fraction | None = None,
    vf: str | None = None, profile: str | None = None,
    pass_num: int | None = None, passlogfile: str | Path | None = None,
) -> list[str]:
    """Unified SDR ITU-R BT.709 master encode builder (HEVC Main / H.264 High / ProRes)."""
    _am_validate_two_pass_args(pass_num, passlogfile)
    spec: Mapping[str, object] | None = None
    if profile is not None:
        spec = get_export_profile(profile)
        expected_codec = str(spec.get("codec_name") or "h264").strip().lower()
        if str(codec or "").strip().lower() != expected_codec:
            raise ValueError(f"--profile {spec['name']!r} requires --codec {expected_codec!r}, got {codec!r}")

    v_meta = video_info if video_info is not None else (probe_media(video).get("video") or {})
    eff_fps = Fraction(int(spec["fps"])) if spec is not None else (Fraction(fps) if fps is not None else Fraction(str(v_meta.get("r_frame_rate", "60/1"))))
    gop_frames = max(1, round(eff_fps * 2))
    color_kw = _extract_input_color_kwargs(v_meta)
    cspace, crange = color_kw["input_color_space"] or "unknown", color_kw["input_color_range"]
    color_flags = _color_flags_for_spec(spec)
    af_pad = f"apad=whole_dur={vdur:.6f},atrim=0:{vdur:.6f}"

    if codec in ("h264", "hevc"):
        pix = str(spec["pix_fmt"]) if spec is not None else "yuv420p"
        eff_vf = _build_video_filter_chain(
            width=int(spec["width"]) if spec is not None else None,
            height=int(spec["height"]) if spec is not None else None,
            fps=int(spec["fps"]) if spec is not None else None,
            pix_fmt=pix, input_color_space=cspace, input_color_range=crange, custom_vf=vf,
        )
        v_args = _build_video_encoder_args(
            preset=str(preset), gop_frames=gop_frames, spec=spec, codec=codec,
            crf=None if spec is not None else crf, pass_num=pass_num, passlogfile=passlogfile,
            width=int(v_meta["width"]) if (spec is None and v_meta.get("width")) else None,
            height=int(v_meta["height"]) if (spec is None and v_meta.get("height")) else None,
            fps=eff_fps if spec is None else None,
        )
        if pass_num == 1:
            return [
                *_ffmpeg_base_cmd(hide_banner=False, loglevel=None),
                *_ffmpeg_local_input(safe_ffmpeg_io_path(video, label="video")),
                "-map", "0:v:0", "-vf", eff_vf, *v_args, "-pix_fmt", pix, *color_flags, "-an", "-f", "null", "-",
            ]
        a_args = [
            "-af", af_pad, "-c:a", "aac", "-profile:a", str(spec["audio_profile"]) if spec else "aac_low",
            "-b:a", str(spec["audio_bitrate"]) if spec else "384k", "-ac", str(spec["audio_channels"]) if spec else "2",
        ]
        audio_sr = str(spec["audio_sample_rate"]) if spec else "48000"
        mux_flags = _build_mp4_muxer_flags(has_audio=True, extra_flags=("-shortest",))
    else:
        pix = "yuv422p10le"
        eff_vf = _build_video_filter_chain(width=None, height=None, fps=None, pix_fmt=pix, input_color_space=cspace, input_color_range=crange, custom_vf=vf)
        v_args = ["-c:v", "prores_ks", "-profile:v", "3", "-vendor", "apl0"]
        a_args, audio_sr = ["-af", af_pad, "-c:a", "pcm_s24le", "-ac", "2"], "48000"
        mux_flags = ["-map_metadata", "-1", "-metadata:s:v:0", "language=ara", "-metadata:s:a:0", "language=ara", "-use_editlist", "0", "-shortest"]

    return [
        *_ffmpeg_base_cmd(hide_banner=False, loglevel=None),
        *_ffmpeg_local_input(safe_ffmpeg_io_path(video, label="video")),
        *_ffmpeg_local_input(safe_ffmpeg_io_path(audio, label="audio")),
        "-map", "0:v:0", "-map", "1:a:0", "-vf", eff_vf, *v_args, "-pix_fmt", pix, *color_flags,
        *a_args, "-ar", audio_sr, *mux_flags, safe_ffmpeg_io_path(out, label="out"),
    ]


def build_export_profile_two_pass_cmds(
    video_path: str | Path,
    out_path: str | Path,
    profile_name: str,
    *,
    passlogfile: str | Path,
    audio_path: str | Path | None = None,
    preset: str | None = None,
    input_color_space: str | None = None,
    input_color_range: str | None = None,
    input_interlaced: bool = False,
    apply_loudnorm: bool = True,
    use_soxr: bool | None = None,
    measured_loudnorm: Mapping[str, object] | None = None,
    has_audio: bool = True,
    video_duration: float | None = None,
    loudnorm_pad_duration_s: float | None = None,
    audio_duration: float | None = None,
    pre_loudnorm_gain_db: float = 0.0,
    standard: str | None = None,
) -> tuple[list[str], list[str]]:
    """Construct the `(pass1_cmd, pass2_cmd)` pair for true 2-pass VBR export."""
    shared_kw = dict(
        preset=preset,
        input_color_space=input_color_space,
        input_color_range=input_color_range,
        input_interlaced=input_interlaced,
        passlogfile=passlogfile,
    )
    pass1_cmd = build_export_profile_cmd(
        video_path, out_path, profile_name,
        apply_loudnorm=False, pass_num=1, has_audio=False, **shared_kw,
    )
    pass2_cmd = build_export_profile_cmd(
        video_path, out_path, profile_name,
        audio_path=audio_path, apply_loudnorm=apply_loudnorm, use_soxr=use_soxr,
        measured_loudnorm=measured_loudnorm, pass_num=2, has_audio=has_audio,
        video_duration=video_duration, loudnorm_pad_duration_s=loudnorm_pad_duration_s,
        audio_duration=audio_duration, pre_loudnorm_gain_db=pre_loudnorm_gain_db,
        standard=standard, **shared_kw,
    )
    return pass1_cmd, pass2_cmd


def _validate_profile_ffmpeg_capabilities(
    spec: Mapping[str, object],
    *,
    probe_timeout: float,
) -> None:
    """Verify FFmpeg supports the required video encoder for an export profile."""
    req_codec = str(spec.get("video_codec") or "").strip().lower()
    if req_codec == "libx265":
        if not ffmpeg_supports_libx265(timeout=probe_timeout):
            raise RuntimeError(f"Profile {spec['name']!r} requires FFmpeg with `libx265` for HEVC Main SDR encoding.")


def _probe_export_input_media(
    video_path: Path,
    *,
    audio_path: Path | None,
    probe_timeout: float,
) -> tuple[dict[str, str | None], bool, bool]:
    """Probe input video color tags, interlaced status, and audio presence with safe fallbacks."""
    color_kw: dict[str, str | None] = {"input_color_space": None, "input_color_range": None}
    in_interlaced = False
    has_audio = audio_path is not None
    try:
        v_probe = probe_media(video_path, timeout=probe_timeout)
        v_st = v_probe.get("video") if isinstance(v_probe.get("video"), Mapping) else {}
        color_kw = _extract_input_color_kwargs(v_st)
        in_interlaced = _is_interlaced_field_order(str(v_st.get("field_order") or ""))
        if audio_path is None:
            has_audio = v_probe.get("audio") is not None
    except Exception:
        try:
            color_kw["input_color_space"] = probe_video_color_space(video_path, timeout=probe_timeout) or None
        except Exception:
            pass
        try:
            in_interlaced = _is_interlaced_field_order(probe_video_field_order(video_path, timeout=probe_timeout))
        except Exception:
            pass
        if audio_path is None:
            try:
                has_audio = probe_has_audio_stream(video_path, timeout=probe_timeout)
            except Exception:
                has_audio = True
    return color_kw, in_interlaced, has_audio


def _am_probe_export_durations_and_loudnorm(
    video_path: Path,
    eff_audio_path: Path | None,
    *,
    has_audio: bool,
    video_duration: float | None,
    eff_apply_loudnorm: bool,
    eff_measured: Mapping[str, object] | None,
    spec: Mapping[str, object],
    eff_tp: float,
    probe_timeout: float,
    timeout: float,
    use_soxr: bool | None = None,
    target_lufs: float | None = None,
) -> tuple[float | None, float | None, float | None, bool, Mapping[str, object] | None, float]:
    eff_video_dur = video_duration
    if eff_video_dur is None:
        try:
            eff_video_dur = probe_video_stream_duration(video_path, timeout=probe_timeout)
        except Exception:
            eff_video_dur = None
        if eff_video_dur is None:
            eff_video_dur = _probe_audio_duration_safe(video_path, timeout=probe_timeout)
    eff_audio_dur: float | None = None
    if has_audio:
        audio_src_p = Path(eff_audio_path) if eff_audio_path is not None else video_path
        eff_audio_dur = _probe_audio_duration_safe(audio_src_p, timeout=probe_timeout) or eff_video_dur

    eff_target_lufs = float(spec["loudness_lufs"]) if target_lufs is None else float(target_lufs)
    short_pad_s = LOUDNORM_SHORT_CLIP_PAD_S if (eff_audio_dur is not None and eff_audio_dur < MIN_LOUDNORM_DURATION_S) else None
    pre_loudnorm_gain_db = 0.0
    if has_audio and eff_apply_loudnorm and eff_measured is None:
        audio_src = eff_audio_path if eff_audio_path is not None else video_path
        try:
            probed_gain = probe_voice_alignment_gain_db(
                audio_src,
                target_lufs=eff_target_lufs,
                use_soxr=use_soxr,
                pad_duration_s=short_pad_s,
                timeout=timeout,
            )
            if abs(probed_gain) >= 0.5:
                pre_loudnorm_gain_db = probed_gain
        except (OSError, RuntimeError, subprocess.SubprocessError, ValueError, TypeError, AttributeError):
            pre_loudnorm_gain_db = 0.0
        pad_candidates = (short_pad_s, LOUDNORM_SHORT_CLIP_PAD_S) if (short_pad_s is None and eff_audio_dur is not None) else (short_pad_s,)
        try:
            for pad_try in pad_candidates:
                short_pad_s = pad_try
                pass1_kw: dict[str, object] = dict(
                    target_lufs=eff_target_lufs,
                    true_peak_dbtp=eff_tp,
                    pad_duration_s=short_pad_s,
                    use_soxr=use_soxr,
                    timeout=timeout,
                )
                if abs(pre_loudnorm_gain_db) >= 0.005:
                    pass1_kw["pre_loudnorm_gain_db"] = pre_loudnorm_gain_db
                eff_measured = _measure_loudnorm_pass1(audio_src, **pass1_kw)
                if eff_measured is not None:
                    break
        except TypeError:
            eff_measured = None
        if eff_measured is None:
            eff_apply_loudnorm = False
            pre_loudnorm_gain_db = 0.0
    return eff_video_dur, eff_audio_dur, short_pad_s, eff_apply_loudnorm, eff_measured, pre_loudnorm_gain_db


def _am_prepare_export_audio(
    video_path: Path,
    out_file: Path,
    spec: Mapping[str, object],
    *,
    audio_path: Path | None,
    music_path: Path | None,
    timeline_path: Path | None,
    music_db: float | None,
    eff_standard: str,
    tension_ducking: bool,
    auto_discover_timeline: bool,
    apply_loudnorm: bool,
    measured_loudnorm: Mapping[str, object] | None,
    use_soxr: bool | None,
    tts_mastering: bool,
    voice_pcm: bool,
    video_duration: float | None,
    aac_headroom: bool,
    has_audio: bool,
    timeout: float,
) -> tuple[Path | None, bool, Mapping[str, object] | None, tempfile.TemporaryDirectory[str] | None, Path | None]:
    """Prepare mixed, mastered, or PCM-wrapped audio track for export_for_profile."""
    tmp_tts_dir: tempfile.TemporaryDirectory[str] | None = None
    tmp_mix_wav: Path | None = None
    eff_audio_path, eff_apply_loudnorm, eff_measured = audio_path, bool(apply_loudnorm), measured_loudnorm
    eff_voice_pcm = bool(voice_pcm)
    eff_timeline = timeline_path
    if eff_audio_path is not None and eff_timeline is None and auto_discover_timeline:
        eff_timeline = discover_sfx_timeline()
    sounds = _load_timeline_sounds(eff_timeline) if eff_audio_path is not None else []
    needs_mix = eff_audio_path is not None and (music_path is not None or bool(sounds))

    if has_audio:
        if needs_mix:
            if _is_raw_pcm_input(Path(eff_audio_path), voice_pcm=eff_voice_pcm):
                tmp_tts_dir = tempfile.TemporaryDirectory(prefix="export_tts_")
                eff_audio_path = _wrap_gemini_pcm_default(Path(eff_audio_path), Path(tmp_tts_dir.name) / "tts_24k.wav")
                eff_voice_pcm = False
            eff_music_db, _, _ = resolve_music_headroom_db(
                requested_music_db=float(music_db) if music_db is not None else None,
                has_sfx=(music_path is not None and bool(sounds)),
                tension_events=sounds if music_path is not None else None,
                wcag_headroom_db=WCAG_BG_HEADROOM_DB,
            )
            tmp_mix_wav = _am_run_tension_ducking_premix(
                video_path, eff_audio_path, out_file,
                music_path=music_path, sounds=sounds, music_db=eff_music_db, standard=eff_standard,
                base_dir=None, eff_voice_base_dir=None, voice_pcm_flag=eff_voice_pcm,
                tts_mastering_flag=bool(tts_mastering), timeout=timeout, duration=video_duration,
                tension_ducking=bool(tension_ducking), use_soxr=use_soxr,
            )
            eff_audio_path = tmp_mix_wav
        elif tts_mastering:
            tmp_tts_dir = tempfile.TemporaryDirectory(prefix="export_tts_")
            mastered_wav = Path(tmp_tts_dir.name) / "tts_mastered.wav"
            tts_src = Path(eff_audio_path) if eff_audio_path is not None else video_path
            master_gemini_tts_wav(
                tts_src, mastered_wav, profile_name=str(spec["name"]),
                standard=eff_standard, output_format="wav", use_soxr=use_soxr,
                voice_pcm=eff_voice_pcm if eff_audio_path is not None else False,
                aac_headroom=aac_headroom, timeout=timeout,
            )
            eff_audio_path, eff_apply_loudnorm, eff_measured = mastered_wav, False, None
        elif eff_audio_path is not None and _is_raw_pcm_input(Path(eff_audio_path), voice_pcm=eff_voice_pcm):
            tmp_tts_dir = tempfile.TemporaryDirectory(prefix="export_tts_")
            eff_audio_path = _wrap_gemini_pcm_default(Path(eff_audio_path), Path(tmp_tts_dir.name) / "tts_24k.wav")
    return eff_audio_path, eff_apply_loudnorm, eff_measured, tmp_tts_dir, tmp_mix_wav


def export_for_profile(
    video_path: str | Path,
    out_path: str | Path,
    profile_name: str,
    *,
    audio_path: str | Path | None = None,
    music_path: str | Path | None = None,
    timeline_path: str | Path | None = None,
    music_db: float | None = None,
    standard: str | None = None,
    tension_ducking: bool = True,
    auto_discover_timeline: bool = True,
    tolerance_frames: int = 14,
    preset: str | None = None,
    crf: int | float | None = None,
    apply_loudnorm: bool = True,
    measured_loudnorm: Mapping[str, object] | None = None,
    two_pass: bool = False,
    use_soxr: bool | None = None,
    tts_mastering: bool = False,
    voice_pcm: bool = False,
    video_duration: float | None = None,
    timeout: float = DEFAULT_FINALIZE_TIMEOUT,
    probe_timeout: float = DEFAULT_FFPROBE_TIMEOUT,
) -> Path:
    """Export a video using a canonical main 16:9 SDR ITU-R BT.709 profile."""
    tolerance_frames = _validate_tolerance_frames(tolerance_frames)
    _am_validate_two_pass_args(two_pass=bool(two_pass), crf=crf, check_crf=True)
    spec = get_export_profile(profile_name)
    eff_standard = str(standard) if standard is not None else str(spec.get("loudness_standard") or "youtube")
    if eff_standard not in LOUDNESS_TARGETS:
        raise ValueError(f"Unsupported loudness standard: {eff_standard}")
    _validate_profile_ffmpeg_capabilities(spec, probe_timeout=probe_timeout)
    video_path = _validate_safe_path(video_path, label="video_path").resolve()
    out_file = _validate_safe_path(out_path, label="out_path").resolve()
    audio_path = _validate_safe_path(audio_path, label="audio_path").resolve() if audio_path is not None else None
    music_path = _validate_safe_path(music_path, label="music_path").resolve() if music_path is not None else None
    timeline_path = _validate_safe_path(timeline_path, label="timeline_path").resolve() if timeline_path is not None else None
    out_file.parent.mkdir(parents=True, exist_ok=True)

    color_kw, in_interlaced, has_audio = _probe_export_input_media(video_path, audio_path=audio_path, probe_timeout=probe_timeout)
    src_video_info: Mapping[str, object] | None = None
    try:
        src_probe = probe_media(video_path, timeout=probe_timeout)
        if isinstance(src_probe.get("video"), Mapping):
            src_video_info = src_probe["video"]
    except Exception:
        src_video_info = None

    aac_headroom = _profile_uses_aac_headroom(spec)
    target_lufs = float(LOUDNESS_TARGETS[eff_standard]["lufs"]) if standard is not None else float(spec["loudness_lufs"])
    target_tp = float(LOUDNESS_TARGETS[eff_standard]["tp"]) if standard is not None else float(spec["true_peak_dbtp"])
    eff_tp = _effective_true_peak_dbtp(target_tp, aac_headroom=aac_headroom)
    tmp_tts_dir: tempfile.TemporaryDirectory[str] | None = None
    tmp_mix_wav: Path | None = None
    try:
        eff_audio_path, eff_apply_loudnorm, eff_measured, tmp_tts_dir, tmp_mix_wav = _am_prepare_export_audio(
            video_path, out_file, spec,
            audio_path=audio_path, music_path=music_path, timeline_path=timeline_path, music_db=music_db,
            eff_standard=eff_standard, tension_ducking=tension_ducking, auto_discover_timeline=auto_discover_timeline,
            apply_loudnorm=apply_loudnorm, measured_loudnorm=measured_loudnorm, use_soxr=use_soxr,
            tts_mastering=tts_mastering, voice_pcm=voice_pcm, video_duration=video_duration,
            aac_headroom=aac_headroom, has_audio=has_audio, timeout=timeout,
        )
        eff_video_dur, eff_audio_dur, short_pad_s, eff_apply_loudnorm, eff_measured, pre_loudnorm_gain_db = _am_probe_export_durations_and_loudnorm(
            video_path, Path(eff_audio_path) if eff_audio_path is not None else None,
            has_audio=has_audio, video_duration=video_duration, eff_apply_loudnorm=eff_apply_loudnorm,
            eff_measured=eff_measured, spec=spec, eff_tp=eff_tp, probe_timeout=probe_timeout, timeout=timeout,
            use_soxr=use_soxr, target_lufs=target_lufs,
        )
        cmd_kwargs: dict[str, object] = dict(
            audio_path=eff_audio_path, preset=preset, input_interlaced=in_interlaced,
            apply_loudnorm=eff_apply_loudnorm, use_soxr=use_soxr, measured_loudnorm=eff_measured,
            has_audio=has_audio, video_duration=eff_video_dur,
            loudnorm_pad_duration_s=short_pad_s if eff_measured is not None else None,
            audio_duration=eff_audio_dur, **color_kw,
        )
        if standard is not None:
            cmd_kwargs["standard"] = eff_standard
        if abs(pre_loudnorm_gain_db) >= 0.005:
            cmd_kwargs["pre_loudnorm_gain_db"] = pre_loudnorm_gain_db
        if two_pass:
            with tempfile.TemporaryDirectory(prefix="ffmpeg_2pass_") as tmp_dir:
                is_x265 = str(spec.get("video_codec") or "").lower() == "libx265"
                passlog = Path(tmp_dir) / ("x265_2pass" if is_x265 else "x264_2pass")
                for cmd in build_export_profile_two_pass_cmds(video_path, out_file, profile_name, passlogfile=passlog, **cmd_kwargs):
                    run_subprocess(cmd, cwd=str(REPO_ROOT), check=True, capture_output=False, on_error="raise", timeout=timeout)
        else:
            cmd = build_export_profile_cmd(video_path, out_file, profile_name, crf=crf, **cmd_kwargs)
            run_subprocess(cmd, cwd=str(REPO_ROOT), check=True, capture_output=False, on_error="raise", timeout=timeout)
    finally:
        if tmp_mix_wav is not None:
            tmp_mix_wav.unlink(missing_ok=True)
        if tmp_tts_dir is not None:
            tmp_tts_dir.cleanup()
    _verify_post_encode_av_parity(
        out_file, tolerance_frames=tolerance_frames, src_video_info=src_video_info, profile=str(spec["name"]),
    )
    return out_file


# Re-export canonical loudness measurement from pipeline.qc_core (no duplicate top-level def)
measure_loudness = _qc_core.measure_loudness


def package_release(out_dir, files, qc_json=None, meta=None,
                    chapters=None, metadata=None, sources=None,
                    allow_missing_masters=False,
                    timeout=DEFAULT_PACKAGE_TIMEOUT):
    """Bundle final deliverables with SHA-256 checksums, chapters, metadata, sources & manifest.json."""
    cmd = [sys.executable, str(PIPELINE_PACKAGE_SCRIPT), "--out", str(out_dir), "--files", *[str(f) for f in files]]
    if chapters:
        cmd.extend(["--chapters", str(chapters)])
    if metadata:
        cmd.extend(["--metadata", str(metadata)])
    if sources:
        cmd.extend(["--sources", str(sources)])
    if qc_json:
        cmd.extend(["--qc", str(qc_json)])
    if allow_missing_masters:
        cmd.append("--allow-missing-masters")
    for k, v in (meta or {}).items():
        cmd.extend(["--meta", f"{k}={v}"])
    run_subprocess(cmd, cwd=str(REPO_ROOT), check=True, capture_output=False, on_error="raise", timeout=timeout)
    return Path(out_dir)


def _am_add_tts_flags(p: argparse.ArgumentParser, *, voice_opt: str = "--voice") -> None:
    p.add_argument("--voice-pcm", action="store_true", help=f"Treat {voice_opt} as raw Gemini 3.8 Flash TTS 24 kHz PCM")
    p.add_argument("--tts-mastering", action="store_true", help="Apply Gemini 3.8 Flash TTS voice mastering chain")


def _am_add_mla_args(p: argparse.ArgumentParser, *, voice_required: bool) -> None:
    p.add_argument("--voice", type=Path, required=voice_required, default=None, help="Dubbing voiceover audio file")
    p.add_argument("--dub-lang", type=str, default="en", help="Target dubbing language code (default: en)")
    p.add_argument("--me-stem", type=Path, default=None, help="Optional 48 kHz M&E stem WAV")
    p.add_argument("--out", type=Path, default=None, help="Output M4A/AAC path")
    p.add_argument("--standard", choices=sorted(LOUDNESS_TARGETS), default="youtube")
    p.add_argument("--bitrate", type=str, default="256k")
    p.add_argument("--me-gain-db", type=float, default=0.0)
    p.add_argument("--episode", type=str, default=DEFAULT_EPISODE_SLUG, help="Episode slug under videos/<episode>/")
    _am_add_tts_flags(p)


def build_arg_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser for `pipeline/audio_master.py`."""
    parser = argparse.ArgumentParser(
        prog="audio_master.py",
        description=(
            "Audio mastering, procedural institutional SFX synthesis, chapter SFX "
            "timeline merging, 48 kHz 24-bit dubbing stems, standalone YouTube Studio "
            "Multi-Language Audio (MLA) export, and loudness verification."
        ),
    )
    parser.add_argument(
        "--export-mla",
        action="store_true",
        help="Export a standalone YouTube Studio Multi-Language Audio (MLA) AAC-LC 48 kHz track with two-pass -14 LUFS loudness normalization.",
    )
    _am_add_mla_args(parser, voice_required=False)
    sub = parser.add_subparsers(dest="command")

    p_sfx = sub.add_parser("synthesize-sfx", help="Synthesize missing procedural institutional SFX WAV assets")
    p_sfx.add_argument("--sfx-dir", type=Path, default=SFX_DIR, help="Output directory for SFX WAV files")
    p_sfx.add_argument("--preset", type=str, default=None, help="Single preset name (default: all presets)")
    p_sfx.add_argument("--sample-rate", type=int, default=DUBBING_STEM_SAMPLE_RATE, help="Sample rate in Hz")

    p_merge = sub.add_parser("merge-sfx", help="Merge per-chapter SFX timelines into a master timeline JSON")
    p_merge.add_argument("--chapters-json", type=Path, required=True, help="JSON list of chapter specs")
    p_merge.add_argument("--out", type=Path, default=BUILD_DIR / "sfx.timeline.json", help="Output master timeline")
    p_merge.add_argument("--sfx-dir", type=Path, default=SFX_DIR, help="SFX asset directory")
    p_merge.add_argument("--xfade-dur", type=float, default=0.45, help="Inter-chapter crossfade duration (s)")
    p_merge.add_argument("--add-transitions", action="store_true", help="Insert transition SFX at boundaries")

    p_stems = sub.add_parser("export-stems", help="Export 48 kHz 24-bit stereo WAV dubbing stems")
    p_stems.add_argument("--voice", type=Path, required=True, help="Narration audio file")
    p_stems.add_argument("--out-dir", type=Path, default=DEFAULT_DUBBING_STEMS_DIR, help="Stems output directory")
    p_stems.add_argument("--timeline", type=Path, default=None, help="Optional SFX timeline JSON")
    p_stems.add_argument("--music", type=Path, default=None, help="Optional music bed audio file")
    p_stems.add_argument("--duration", type=float, default=None, help="Target master duration (s)")
    p_stems.add_argument("--standard", choices=sorted(LOUDNESS_TARGETS), default="youtube")
    _am_add_tts_flags(p_stems)

    p_mla = sub.add_parser("export-mla", help="Export standalone YouTube Studio Multi-Language Audio (MLA) AAC-LC 48 kHz track")
    _am_add_mla_args(p_mla, voice_required=True)

    p_tts = sub.add_parser("master-tts", help="Master Gemini 3.8 Flash TTS PCM/WAV to 48 kHz -14 LUFS WAV or AAC-LC")
    p_tts.add_argument("--input", type=Path, required=True, help="Input 24 kHz PCM/WAV TTS file")
    p_tts.add_argument("--out", type=Path, required=True, help="Output WAV or M4A/AAC file")
    p_tts.add_argument("--format", dest="output_format", choices=("wav", "aac"), default="wav")
    p_tts.add_argument("--profile", choices=tuple(EXPORT_PROFILES.keys()), default=None)
    p_tts.add_argument("--standard", choices=sorted(LOUDNESS_TARGETS), default="youtube")
    p_tts.add_argument("--bitrate", type=str, default=None)
    p_tts.add_argument("--voice-pcm", action="store_true", help="Treat --input as raw Gemini 3.8 Flash TTS 24 kHz PCM")
    p_tts.add_argument("--language", type=str, default="ara", help="ISO-639 audio stream language tag for AAC/M4A outputs (default: ara)")

    p_loud = sub.add_parser("measure-loudness", help="Measure integrated LUFS and true peak (dBTP)")
    p_loud.add_argument("--media", type=Path, required=True, help="Input audio/video media file")
    p_loud.add_argument("--standard", choices=sorted(LOUDNESS_TARGETS), default="youtube")
    p_loud.add_argument("--max-lra", type=float, default=_qc_core.DEFAULT_MAX_SPEECH_LRA_LU, help="Maximum speech LRA ceiling in LU")

    p_fin = sub.add_parser("finalize", help="Master video + audio with 2-pass loudness normalization")
    p_fin.add_argument("--video", type=Path, required=True, help="Input video file")
    p_fin.add_argument("--voice", type=Path, required=True, help="Narration audio file")
    p_fin.add_argument("--out", type=Path, required=True, help="Output mastered video path")
    p_fin.add_argument("--timeline", type=Path, default=None, help="Optional SFX timeline JSON")
    p_fin.add_argument("--music", type=Path, default=None, help="Optional music bed audio file")
    p_fin.add_argument("--music-db", type=float, default=-26.0, help="Music bed level in dB")
    p_fin.add_argument("--standard", choices=sorted(LOUDNESS_TARGETS), default="youtube")
    p_fin.add_argument("--codec", choices=("h264", "hevc", "prores"), default=None, help="Output video codec (default: profile codec, or hevc when no profile is specified)")
    p_fin.add_argument("--crf", type=int, default=None, help="H.264/HEVC CRF quality target (default: 16; omitted with --two-pass)")
    p_fin.add_argument("--two-pass", action="store_true", help="Enable true 2-pass Constrained VBR encoding (h264/hevc only; mutually exclusive with --crf)")
    p_fin.add_argument("--preset", type=str, default="slow", help="x264/x265 encoder preset (default: slow)")
    p_fin.add_argument("--tolerance-frames", type=int, default=14, help="A/V duration parity tolerance in frames")
    p_fin.add_argument("--base-dir", type=Path, default=None, help="Optional strict containment root for all paths")
    p_fin.add_argument("--export-stems-dir", type=Path, default=None, help="Optional dubbing stems output dir")
    _am_add_tts_flags(p_fin)
    p_fin.add_argument("--profile", choices=tuple(EXPORT_PROFILES.keys()), default=None)

    p_synth = sub.add_parser("synthesize-tts", help="Synthesize 24 kHz PCM WAV narration via Gemini 3.8 Flash TTS")
    p_synth.add_argument("--out", type=Path, required=True, help="Output WAV path")
    p_synth.add_argument("--script-segments", type=Path, default=None, help="Path to videos/<episode>/script_segments.json")
    p_synth.add_argument("--text", type=str, default=None, help="Direct narration text to synthesize")
    p_synth.add_argument("--language", choices=("ar", "en"), default="ar", help="Script language key (default: ar)")
    p_synth.add_argument("--voice-name", type=str, default="Kore", help="Gemini TTS prebuilt voice name (default: Kore)")
    p_synth.add_argument("--model", type=str, default="gemini-3.8-flash-tts", help="Gemini TTS model ID")
    p_synth.add_argument("--master-48k", action="store_true", help="Master synthesized 24 kHz PCM to 48 kHz -14 LUFS WAV")
    p_synth.add_argument("--standard", choices=sorted(LOUDNESS_TARGETS), default="youtube")
    p_synth.add_argument("--max-chunk-chars", type=int, default=DEFAULT_GEMINI_TTS_MAX_CHUNK_CHARS, help="Max characters per TTS request chunk")
    p_synth.add_argument("--timeout", type=float, default=60.0, help="Per-chunk HTTP timeout in seconds")
    p_synth.add_argument("--max-retries", type=int, default=DEFAULT_GEMINI_TTS_MAX_RETRIES, help="Max retries on HTTP 429/5xx or transient timeout")
    p_synth.add_argument("--checkpoint-dir", type=Path, default=None, help="Optional directory for SHA-256 keyed atomic chunk checkpoints")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for `pipeline/audio_master.py`."""
    parser = build_arg_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    if args.export_mla or args.command == "export-mla":
        if args.voice is None:
            parser.error("--voice is required with --export-mla / export-mla")
        report = export_mla_audio_track(
            args.voice, out_path=args.out, dub_lang=args.dub_lang, me_stem_path=args.me_stem,
            standard=args.standard, me_gain_db=args.me_gain_db, audio_bitrate=args.bitrate,
            voice_pcm=bool(getattr(args, "voice_pcm", False)),
            tts_mastering=bool(getattr(args, "tts_mastering", False)), episode_slug=args.episode,
        )
        print(json.dumps(report, indent=2))
        return 0
    cmd = args.command
    if cmd == "master-tts":
        report = master_gemini_tts_wav(
            args.input, args.out, profile_name=args.profile, standard=args.standard,
            output_format=args.output_format, audio_bitrate=args.bitrate,
            voice_pcm=bool(getattr(args, "voice_pcm", False)), language=str(getattr(args, "language", "ara")),
        )
        print(json.dumps({k: (str(v) if isinstance(v, Path) else v) for k, v in report.items()}, indent=2))
        return 0
    if cmd == "synthesize-sfx":
        if args.preset:
            cfg = SFX_PRESETS.get(args.preset)
            out = ensure_sfx_asset(args.sfx_dir / (cfg["file"] if cfg else f"{args.preset}.wav"), preset_name=args.preset, sample_rate=args.sample_rate)
            print(json.dumps({"preset": args.preset, "path": str(out)}, indent=2))
        else:
            print(json.dumps({k: str(v) for k, v in ensure_all_sfx_assets(sfx_dir=args.sfx_dir, sample_rate=args.sample_rate).items()}, indent=2))
        return 0
    if cmd == "merge-sfx":
        payload, out_file = merge_chapter_sfx_timelines(
            read_json_file(args.chapters_json), xfade_dur=args.xfade_dur,
            sfx_dir=args.sfx_dir, out_path=args.out, add_chapter_transitions=args.add_transitions,
        )
        print(json.dumps({"out": str(out_file), "sounds": len(payload["sounds"])}, indent=2))
        return 0
    if cmd == "export-stems":
        res = export_dubbing_stems(
            args.voice, args.out_dir, timeline_path=args.timeline, music_path=args.music,
            duration=args.duration, standard=args.standard,
            voice_pcm=bool(getattr(args, "voice_pcm", False)), tts_mastering=bool(getattr(args, "tts_mastering", False)),
        )
        print(json.dumps({"manifest": str(res["manifest_path"])}, indent=2))
        return 0
    if cmd == "synthesize-tts":
        report = synthesize_gemini_tts(
            args.out, text=args.text, script_segments_path=args.script_segments,
            language=args.language, voice_name=args.voice_name, model=args.model,
            master_48k=bool(args.master_48k), standard=args.standard, max_chunk_chars=args.max_chunk_chars,
            timeout=args.timeout, max_retries=args.max_retries, checkpoint_dir=args.checkpoint_dir,
        )
        print(json.dumps(report, indent=2, default=str))
        return 0
    if cmd == "measure-loudness":
        report = measure_loudness(args.media, standard=args.standard, max_lra_lu=args.max_lra)
        print(json.dumps(report, indent=2))
        return 0 if report["within_target"] else 1
    if cmd == "finalize":
        if args.two_pass and args.crf is not None:
            parser.error("--two-pass cannot be combined with --crf")
        out = finalize_master(
            args.video, args.voice, args.out, timeline_path=args.timeline, music_path=args.music,
            music_db=args.music_db, standard=args.standard, codec=args.codec, crf=args.crf,
            preset=args.preset, base_dir=args.base_dir, export_stems_dir=args.export_stems_dir,
            voice_pcm=bool(args.voice_pcm), tts_mastering=bool(args.tts_mastering),
            profile=args.profile, tolerance_frames=args.tolerance_frames, two_pass=bool(args.two_pass),
        )
        print(json.dumps({"out": str(out)}, indent=2))
        return 0
    parser.print_help()
    return 0


__all__ = [
    "AR_FONT", "SFX_DIR", "BUILD_DIR", "DELIVER_DIR",
    "SFX_PRESETS", "TENSION_SFX_PRESETS", "LOUDNESS_TARGETS", "MEZZANINE_CODECS", "BT709_COLOR_FLAGS", "BT709_STANDARD",
    "YOUTUBE_VERIFIED_AUDIO_CODECS", "ECLIPSA_AUDIO_STANDARD", "PLATFORM_DELIVERY_AUDIO_CODEC",
    "EXCLUDED_DELIVERY_STANDARDS", "OPTIMAL_MASTERING_STACK",
    "EXPORT_PROFILES",
    "EXPORT_PROFILE_ALIASES",
    "GEMINI_TTS_AUDIO_SPEC", "MAX_GEMINI_TTS_RESPONSE_BYTES",
    "DEFAULT_FFPROBE_TIMEOUT", "DEFAULT_FFMPEG_TIMEOUT",
    "DEFAULT_FINALIZE_TIMEOUT", "DEFAULT_PACKAGE_TIMEOUT",
    "DUBBING_STEM_SAMPLE_RATE", "DUBBING_STEM_BIT_DEPTH", "DUBBING_STEM_CHANNELS",
    "DUBBING_STEM_CODEC", "DUBBING_ME_DUCKING_HEADROOM_DB",
    "DUBBING_SFX_GAIN_BOUNDS_DB", "WCAG_BG_HEADROOM_DB", "WCAG_COMBINED_STEM_OFFSET_DB", "WCAG_BG_LIMITER_FILTER", "CANONICAL_AR_MAX_CPS",
    "PEAK_LIMITER_FILTER", "PREMIX_SAFETY_LIMITER_FILTER",
    "AAC_TRUE_PEAK_HEADROOM_DB", "AAC_PEAK_LIMITER_FILTER",
    "PCM_TRUE_PEAK_HEADROOM_DB", "PCM_PEAK_LIMITER_FILTER",
    "DEFAULT_TENSION_SWELL_DB", "DEFAULT_TENSION_RISER_LEAD_S", "DEFAULT_TENSION_SEGMENTS_PER_STAGE", "MAX_INLINE_FILTER_COMPLEX_CHARS",
    "DUBBING_STEM_FILENAMES",
    "MIN_LOUDNORM_DURATION_S", "LOUDNORM_SHORT_CLIP_PAD_S",
    "MIN_LOUDNORM_STEM_DURATION_S", "LOUDNORM_SHORT_STEM_PAD_S",
    "DEFAULT_DUBBING_STEMS_DIR", "DEFAULT_EPISODE_SLUG", "MLA_AUDIO_SPEC",
    "resolve_episode_script_path", "resolve_episode_dist_dir",
    "build_mla_standalone_export_cmd", "export_mla_audio_track",
    "synthesize_sfx_wav", "ensure_sfx_asset", "ensure_all_sfx_assets",
    "align_voiceover_cues", "build_sfx_timeline",
    "compute_chapter_offsets", "merge_chapter_sfx_timelines",
    "ffmpeg_filter_script_cmd", "resolve_sfx_playback_start_s", "resolve_music_headroom_db", "probe_voice_alignment_gain_db",
    "build_tension_ducking_filter", "build_dynamic_ducked_mix_cmd",
    "script_to_word_timings", "write_vtt_ar",
    "generate_captions_for_profile",
    "escape_ffmpeg_filter_path",
    "probe_media_duration", "probe_video_stream_duration", "probe_audio_stream", "probe_video_color_space", "probe_video_color_range", "probe_video_field_order", "probe_has_audio_stream", "export_dubbing_stems",
    "ffmpeg_supports_soxr", "ffmpeg_supports_libx265", "detect_youtube_audio_codec_readiness", "build_tts_mastering_filter", "wrap_gemini_tts_pcm_to_wav", "master_gemini_tts_wav", "synthesize_gemini_tts",
    "build_concat_chapters_cmd", "concat_chapters_mezzanine",
    "validate_contained_path", "validate_gain_db",
    "build_mix_cmd", "build_normalise_pass2_cmd", "build_encode_cmd",
    "finalize_master",
    "get_export_profile", "build_export_profile_cmd", "build_export_profile_two_pass_cmds", "export_for_profile",
    "measure_loudness", "package_release",
    "build_arg_parser", "main",
]


if __name__ == "__main__":
    raise SystemExit(main())
