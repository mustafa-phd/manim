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
import concurrent.futures
import copy
import functools
import hashlib
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import warnings
import wave
from collections import OrderedDict
from collections.abc import Mapping, Sequence
from fractions import Fraction
from pathlib import Path

try:
    import numpy as _np
except ImportError:  # pragma: no cover
    _np = None

try:
    from pipeline.episode import (
        DEFAULT_EPISODE_SLUG,
        DEFAULT_FFMPEG_TIMEOUT,
        DEFAULT_FFPROBE_TIMEOUT,
        REPO_ROOT,
        resolve_episode_dist_dir,
        resolve_episode_output_stem as _resolve_episode_output_stem,
        resolve_episode_script_path,
    )
    from pipeline import align as align_mod
    from pipeline import captions as cap_mod
    from pipeline.common import _safe_ffmpeg_io_path, probe_media, run as _run_cmd
except ImportError:
    from episode import (
        DEFAULT_EPISODE_SLUG,
        DEFAULT_FFMPEG_TIMEOUT,
        DEFAULT_FFPROBE_TIMEOUT,
        REPO_ROOT,
        resolve_episode_dist_dir,
        resolve_episode_output_stem as _resolve_episode_output_stem,
        resolve_episode_script_path,
    )
    import align as align_mod
    import captions as cap_mod
    from common import _safe_ffmpeg_io_path, probe_media, run as _run_cmd

PIPELINE_PACKAGE_SCRIPT = REPO_ROOT / "pipeline" / "package_delivery.py"
AUDIO_DIR = REPO_ROOT / "audio"
SFX_DIR = AUDIO_DIR / "sfx"
BUILD_DIR = REPO_ROOT / "build"
DIST_DIR = REPO_ROOT / "videos" / DEFAULT_EPISODE_SLUG
DELIVER_DIR = DIST_DIR
_EPISODE_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")


SCRIPT_PATH = resolve_episode_script_path(DEFAULT_EPISODE_SLUG)
_DEFAULT_OUTPUT_STEM = _resolve_episode_output_stem(DEFAULT_EPISODE_SLUG)

# Strict institutional Arabic font (never falls back to system sans-serif/DejaVu)
AR_FONT = "Noto Kufi Arabic"

# Explicit subprocess timeout defaults (seconds) — prevents hung FFmpeg/ffprobe stalls
DEFAULT_FINALIZE_TIMEOUT = 1800
DEFAULT_PACKAGE_TIMEOUT = 300

# Supported lossless / mezzanine intermediate codecs to avoid double lossy H.264 re-encoding
MEZZANINE_CODECS = ("ffv1", "prores", "h264_lossless")

# Gain bounds for SFX and music beds
MIN_GAIN_DB = -60.0
MAX_GAIN_DB = 24.0
_SOXR_FALLBACK_WARNED = False
_UNSET_BASE_DIR: object = object()


def _is_riff_wav_file(path: Path) -> bool:
    """Return True when ``path`` is an existing RIFF/WAVE file (never raw headerless PCM)."""
    if not path.is_file():
        return path.suffix.lower() == ".wav"
    try:
        with open(path, "rb") as fh:
            hdr = fh.read(12)
        return len(hdr) >= 12 and hdr[:4] == b"RIFF" and hdr[8:12] == b"WAVE"
    except OSError:
        return False

# 48 kHz 24-bit stereo WAV dubbing stem contract (videos/iraq-digital-govt/localization_manifest.json)
DUBBING_STEM_SAMPLE_RATE = 48000
DUBBING_STEM_BIT_DEPTH = 24
DUBBING_STEM_CHANNELS = 2
DUBBING_STEM_CODEC = "pcm_s24le"
# WCAG 2.2 SC 1.4.7 / G56: background audio & SFX at least 20 dB below foreground speech
WCAG_BG_HEADROOM_DB = -20.0
# Extra attenuation per stem when combining music + SFX so their sum stays <= -20 dB (not -17 dB)
WCAG_COMBINED_STEM_OFFSET_DB = -3.5
WCAG_BG_LIMITER_FILTER = "alimiter=limit=0.1:attack=5:release=50:level=disabled"
DUBBING_ME_DUCKING_HEADROOM_DB = WCAG_BG_HEADROOM_DB
DUBBING_SFX_GAIN_BOUNDS_DB = (-22.0, WCAG_BG_HEADROOM_DB)
# Canonical Arabic caption CPS limit matching pipeline/qc_local.py (MAX_CAPTION_CPS = 17.0)
CANONICAL_AR_MAX_CPS = 17.0
# Canonical 32-bit float planar stereo mixing format (48 kHz soxr) & -1.0 dBFS peak limiter (10^(-1/20) ~= 0.8913)
MIX_FORMAT_FILTER = (
    f"aresample={DUBBING_STEM_SAMPLE_RATE}:resampler=soxr:precision=28:dither_method=triangular,"
    "aformat=sample_fmts=fltp:channel_layouts=stereo"
)
PEAK_LIMITER_FILTER = "alimiter=limit=0.8913:attack=5:release=50:level=disabled"
# Minimum duration (s) for EBU R128 400 ms momentary loudness window, 3.0 s short-term stem window & AAC 1024-sample priming trim guard
MIN_LOUDNORM_DURATION_S = 0.4
LOUDNORM_SHORT_CLIP_PAD_S = 0.45
MIN_LOUDNORM_STEM_DURATION_S = 3.0
LOUDNORM_SHORT_STEM_PAD_S = 3.1
AAC_PRIMING_TRIM_SAMPLES = 1024
MIN_AAC_TRIM_DURATION_S = AAC_PRIMING_TRIM_SAMPLES / DUBBING_STEM_SAMPLE_RATE
DUBBING_STEM_FILENAMES = {
    "dialogue_ar_iq": "dialogue_ar_iq.wav",
    "sfx_bus_48khz": "sfx_bus_48khz.wav",
    "me_stem_48khz": "me_stem_48khz.wav",
    "dub_en_guide": "dub_en_guide_48khz.wav",
}
DEFAULT_DUBBING_STEMS_DIR = DIST_DIR / "dubbing_stems"

# Subtle institutional SFX gain presets (dB relative to voiceover, WCAG 2.2 SC 1.4.7 <= -20.0 dB)
SFX_PRESETS = {
    "transition": {"file": "whoosh_soft.wav", "gain_db": -20.0},
    "hero_pop": {"file": "pop_subtle.wav", "gain_db": -20.0},
    "counter_tick": {"file": "tick_clean.wav", "gain_db": -22.0},
    "alert": {"file": "chime_low.wav", "gain_db": -20.0},
    "stinger": {"file": "stinger_subtle.wav", "gain_db": -20.0},
    "riser": {"file": "riser_swell.wav", "gain_db": -20.0},
    "loop_bridge_riser": {"file": "loop_bridge_riser.wav", "gain_db": -20.0},
    "tension_swell": {"file": "tension_swell.wav", "gain_db": -20.0},
    "tension_riser": {"file": "tension_riser.wav", "gain_db": -20.0},
    "payoff_stinger": {"file": "payoff_stinger.wav", "gain_db": -20.0},
    "loop_seamless_return": {"file": "loop_return_chime.wav", "gain_db": -20.0},
    "sub_drop": {"file": "sub_drop.wav", "gain_db": -20.0},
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
})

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

LOUDNESS_TARGETS = {
    "youtube": {"lufs": -14.0, "tp": -1.0},
    "ebu": {"lufs": -23.0, "tp": -1.0},
    "atsc": {"lufs": -24.0, "tp": -2.0},
}

# BT.709 explicit color metadata flags for SDR delivery and mezzanine outputs
BT709_COLOR_FLAGS = [
    "-colorspace", "bt709",
    "-color_primaries", "bt709",
    "-color_trc", "bt709",
    "-color_range", "tv",
]

# ITU-R BT.2100-3 (latest revision of Rec. BT.2100, superseding BT.2100-2, BT.2020 SDR,
# DCI-P3, and legacy BT.709) explicit color metadata flags & HDR10 mastering constants.
BT2100_3_STANDARD = "ITU-R BT.2100-3"
BT2100_3_VALID_TRANSFERS: tuple[str, ...] = ("smpte2084", "arib-std-b67")
BT2100_3_TRANSFER_ALIASES: dict[str, str] = {
    "pq": "smpte2084",
    "smpte2084": "smpte2084",
    "hdr10": "smpte2084",
    "hlg": "arib-std-b67",
    "arib-std-b67": "arib-std-b67",
}
BT2100_3_PQ_COLOR_FLAGS = [
    "-colorspace", "bt2020nc",
    "-color_primaries", "bt2020",
    "-color_trc", "smpte2084",
    "-color_range", "tv",
]
BT2100_3_HLG_COLOR_FLAGS = [
    "-colorspace", "bt2020nc",
    "-color_primaries", "bt2020",
    "-color_trc", "arib-std-b67",
    "-color_range", "tv",
]
# SMPTE ST 2086 Display P3 D65 1000-nit mastering display container & MaxCLL/MaxFALL
BT2100_3_MASTER_DISPLAY = "G(13250,34500)B(7500,3000)R(34000,16000)WP(15635,16450)L(10000000,1)"
BT2100_3_MAX_CLL = "1000,400"
# ITU-R BT.2408 reference diffuse white nominal peak luminance (cd/m^2) for SDR -> HDR mapping
BT2100_3_NPL_NITS = 203
# Canonical upload codec for YouTube 8K60 ITU-R BT.2100-3 HDR delivery:
# H.265 / HEVC Main 10 (libx265) is primary, with Apple ProRes 422 HQ as optional mezzanine/intermediate.
BT2100_3_PREFERRED_CODECS: tuple[str, ...] = ("hevc",)
BT2100_3_OPTIONAL_MEZZANINE_CODECS: tuple[str, ...] = ("prores",)
BT2100_3_EXPERIMENTAL_CODECS: tuple[str, ...] = ("vvc",)
BT2100_3_DYNAMIC_METADATA_STANDARD = "SMPTE ST 2094-40"
ACES_2_0_STANDARD = "ACES 2.0 Output Transform"
ACES_2_0_DRT = "CAM-based DRT"
ACES_2_0_FALLBACK_TRANSFORM = "ITU-R BT.2100-3 zscale"
YOUTUBE_VERIFIED_AUDIO_CODECS: tuple[str, ...] = ("AAC-LC", "Opus", "Eclipsa Audio (AOMedia IAMF)")
ECLIPSA_AUDIO_STANDARD = "AOMedia IAMF v2.0.0"
PLATFORM_DELIVERY_AUDIO_CODEC = "AAC-LC"

# Explicitly excluded cinema/broadcast standards (unsuitable for direct MP4 social delivery):
# - SMPTE ST 2067-204 (IMF): cinema/broadcast MXF interchange package
# - ITU-R BS.2076-3 (ADM): object-based 3D audio metadata
EXCLUDED_DELIVERY_STANDARDS: dict[str, str] = {
    "SMPTE ST 2067-204": "Excluded (IMF cinema/broadcast MXF package; unsuitable for direct MP4 social delivery)",
    "ITU-R BS.2076-3": "Excluded (ADM object-based 3D audio metadata; keep 48 kHz 24-bit PCM M&E stems + AAC-LC 48 kHz)",
}

# Canonical optimal color/HDR, perceptual QC, WCAG 3.0 + 2.2 AA contrast/safe-zone, audio & caption stack
OPTIMAL_MASTERING_STACK: dict[str, object] = {
    "youtube_8k60": {
        "color_standard": BT2100_3_STANDARD,
        "color_management_target": f"{ACES_2_0_STANDARD} (optional baked .cube LUT via lut3d)",
        "color_management_fallback": "ITU-R BT.2100-3 zscale",
        "primaries": "bt2020",
        "pix_fmt": "yuv420p10le",
        "bit_depth": 10,
        "transfer": "smpte2084",
        "static_metadata_standard": "SMPTE ST 2086",
        "dynamic_metadata_optional": BT2100_3_DYNAMIC_METADATA_STANDARD,
        "dynamic_metadata_standard": BT2100_3_DYNAMIC_METADATA_STANDARD,
        "preferred_codecs": BT2100_3_PREFERRED_CODECS,
        "experimental_codecs": BT2100_3_EXPERIMENTAL_CODECS,
        "upload_codec": "hevc",
        "upload_encoder": "libx265",
        "codec": "hevc",
        "codec_hevc": "libx265",
        "optional_mezzanine_codec": "prores_ks (Apple ProRes 422 HQ)",
        "codec_vvc_experimental": "libvvenc",
        "profile": "Main 10",
        "color_managed_transform": "zscale",
        "perceptual_qc": "VMAF (gracefully optional when libvmaf unavailable)",
    },
    "facebook_1080p60": {
        "color_standard": "ITU-R BT.709",
        "color_management_target": f"{ACES_2_0_STANDARD} (BT.709 SDR fallback via zscale+tonemap)",
        "primaries": "bt709",
        "pix_fmt": "yuv420p",
        "bit_depth": 8,
        "color_range": "tv",
        "upload_codec": "h264",
        "upload_encoder": "libx264",
        "codec": "h264",
        "accepted_secondary_codecs": ("hevc",),
        "profile": "High",
        "level": "4.2",
        "bitrate_mbps_range": (10, 12),
        "hdr_to_sdr_tonemap": "zscale+tonemap(hable)",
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
        "formats": ("SRT", "WebVTT"),
        "bidi_isolates": ("RLM", "LRI", "PDI"),
        "imsc1_ready": True,
        "imsc12_ready": True,
        "imsc_version": "IMSC1.2",
        "imsc1_profile": "http://www.w3.org/ns/ttml/profile/imsc1.2/text",
        "imsc12_profile": "http://www.w3.org/ns/ttml/profile/imsc1.2/text",
    },
    "excluded_standards": tuple(EXCLUDED_DELIVERY_STANDARDS.keys()),
}


def _resolve_hdr_transfer(hdr_transfer: str | None = None) -> str:
    """Resolve an ITU-R BT.2100-3 HDR transfer alias ('pq'/'smpte2084' or 'hlg'/'arib-std-b67')."""
    if hdr_transfer is None:
        return "smpte2084"
    key = str(hdr_transfer).strip().lower()
    resolved = BT2100_3_TRANSFER_ALIASES.get(key)
    if resolved is None:
        valid = ", ".join(sorted(BT2100_3_TRANSFER_ALIASES.keys()))
        raise ValueError(f"Unsupported ITU-R BT.2100-3 HDR transfer {hdr_transfer!r}; expected one of: {valid}")
    return resolved


def _color_flags_for_spec(spec: Mapping[str, object] | None) -> list[str]:
    """Return explicit FFmpeg output color metadata flags for an export profile spec."""
    if spec is None or not bool(spec.get("hdr")):
        return list(BT709_COLOR_FLAGS)
    trc = str(spec.get("color_trc") or "smpte2084").strip().lower()
    if trc == "arib-std-b67":
        return list(BT2100_3_HLG_COLOR_FLAGS)
    return list(BT2100_3_PQ_COLOR_FLAGS)


# Canonical main 16:9 delivery export profiles:
# - youtube-8k60: ITU-R BT.2100-3 HDR master (10-bit HEVC Main 10 / yuv420p10le / BT.2020 / PQ or HLG)
# - youtube-8k60-sdr: Optional explicit SDR BT.709 8K60 fallback (8-bit H.264 High / yuv420p / BT.709)
# - facebook-1080p60: SDR BT.709 feed-compatible master (8-bit H.264 High / yuv420p / BT.709)
# All profiles use Constrained VBR, progressive scan, closed 2-second GOP, +faststart,
# and 48 kHz AAC-LC stereo mastered to -14.0 LUFS / <= -1.0 dBTP.
EXPORT_PROFILES: dict[str, dict[str, object]] = {
    "youtube-8k60": {
        "name": "youtube-8k60",
        "platform": "youtube",
        "aspect_ratio": "16:9",
        "color_standard": BT2100_3_STANDARD,
        "hdr": True,
        "width": 7680,
        "height": 4320,
        "resolution": "7680x4320",
        "fps": 60,
        "scan_type": "progressive",
        "interlaced": False,
        "video_codec": "libx265",
        "codec_name": "hevc",
        "video_tag": "hvc1",
        "video_profile": "main10",
        "ffprobe_profile": "Main 10",
        "video_level": "6.2",
        "ffprobe_level": 186,
        "entropy_coding": "cabac",
        "coder": 1,
        "pix_fmt": "yuv420p10le",
        "rate_control_mode": "constrained_vbr",
        "supports_two_pass": True,
        "video_bitrate": "150M",
        "min_bitrate_floor": "2M",
        "qc_min_bitrate_mbps": 2.0,
        "qc_max_bitrate_mbps": 330.0,
        "maxrate": "300M",
        "bufsize": "600M",
        "video_bitrate_mbps": 150,
        "maxrate_mbps": 300,
        "bufsize_mbps": 600,
        "bitrate_rationale": (
            "2026 YouTube 8K60 ITU-R BT.2100-3 10-bit HEVC Main 10 HDR delivery uses a 150 Mbps "
            "Constrained VBR target with 300 Mbps maxrate and 600 Mbps (2s) VBV buffer so crisp "
            "Manim vector text, wide-gamut BT.2020 colors, and 10-bit PQ/HLG gradients survive "
            "VP9 Profile 2 / AV1 HDR re-encoding without banding or CBR filler; QC enforces a "
            "2.0 Mbps corruption floor and 330.0 Mbps ceiling."
        ),
        "gop_seconds": 2,
        "gop_frames": 120,
        "closed_gop": True,
        "sc_threshold": 0,
        "b_frames": 2,
        "refs": 3,
        "tune": "animation",
        "aq_mode": 2,
        "deblock": "1,1",
        "preset": "slow",
        "color_space": "bt2020nc",
        "color_primaries": "bt2020",
        "color_trc": "smpte2084",
        "valid_color_transfers": list(BT2100_3_VALID_TRANSFERS),
        "color_range": "tv",
        "hdr_master_display": BT2100_3_MASTER_DISPLAY,
        "hdr_max_cll": BT2100_3_MAX_CLL,
        "hdr_static_metadata_standard": "SMPTE ST 2086",
        "hdr_dynamic_metadata_optional": BT2100_3_DYNAMIC_METADATA_STANDARD,
        "color_management": "ITU-R BT.2100-3 zscale (optional baked ACES 2.0 .cube LUT via lut3d)",
        "optional_mezzanine_codec": "prores_ks",
        "hdr_npl": BT2100_3_NPL_NITS,
        "faststart": True,
        "audio_codec": "aac",
        "audio_profile": "aac_low",
        "audio_bitrate": "384k",
        "audio_sample_rate": 48000,
        "audio_channels": 2,
        "loudness_standard": "youtube",
        "loudness_lufs": -14.0,
        "true_peak_dbtp": -1.0,
        "default_filename": f"{_DEFAULT_OUTPUT_STEM}_youtube_8k60.mp4",
    },
    "youtube-8k60-vvc": {
        "name": "youtube-8k60-vvc",
        "platform": "youtube",
        "aspect_ratio": "16:9",
        "color_standard": BT2100_3_STANDARD,
        "color_management": "ITU-R BT.2100-3 zscale (optional baked ACES 2.0 .cube LUT via lut3d)",
        "hdr": True,
        "experimental": True,
        "fallback_profile": "youtube-8k60",
        "fallback_codecs": ("libx265",),
        "width": 7680,
        "height": 4320,
        "resolution": "7680x4320",
        "fps": 60,
        "scan_type": "progressive",
        "interlaced": False,
        "video_codec": "libvvenc",
        "codec_name": "vvc",
        "video_tag": "vvc1",
        "video_profile": "main10",
        "ffprobe_profile": "Main 10",
        "video_level": "6.2",
        "ffprobe_level": 186,
        "entropy_coding": "cabac",
        "coder": 1,
        "pix_fmt": "yuv420p10le",
        "rate_control_mode": "constrained_vbr",
        "supports_two_pass": True,
        "video_bitrate": "50M",
        "min_bitrate_floor": "2M",
        "qc_min_bitrate_mbps": 2.0,
        "qc_max_bitrate_mbps": 132.0,
        "maxrate": "85M",
        "bufsize": "100M",
        "video_bitrate_mbps": 50,
        "maxrate_mbps": 85,
        "bufsize_mbps": 100,
        "bitrate_rationale": (
            "Experimental VVC (H.266 / libvvenc Main 10) ITU-R BT.2100-3 8K60 HDR mastering profile "
            "(50 Mbps target, 85 Mbps maxrate); automatically falls back to H.265 / HEVC Main 10 "
            "(libx265) when libvvenc is unavailable or YouTube ingest requires HEVC."
        ),
        "gop_seconds": 2,
        "gop_frames": 120,
        "closed_gop": True,
        "sc_threshold": 0,
        "b_frames": 2,
        "refs": 3,
        "tune": "animation",
        "aq_mode": 2,
        "deblock": "1,1",
        "preset": "medium",
        "color_space": "bt2020nc",
        "color_primaries": "bt2020",
        "color_trc": "smpte2084",
        "valid_color_transfers": list(BT2100_3_VALID_TRANSFERS),
        "color_range": "tv",
        "hdr_master_display": BT2100_3_MASTER_DISPLAY,
        "hdr_max_cll": BT2100_3_MAX_CLL,
        "hdr_static_metadata_standard": "SMPTE ST 2086",
        "hdr_dynamic_metadata_optional": BT2100_3_DYNAMIC_METADATA_STANDARD,
        "hdr_npl": BT2100_3_NPL_NITS,
        "faststart": True,
        "audio_codec": "aac",
        "audio_profile": "aac_low",
        "audio_bitrate": "384k",
        "audio_sample_rate": 48000,
        "audio_channels": 2,
        "loudness_standard": "youtube",
        "loudness_lufs": -14.0,
        "true_peak_dbtp": -1.0,
        "default_filename": f"{_DEFAULT_OUTPUT_STEM}_youtube_8k60_vvc.mp4",
    },
    "youtube-8k60-sdr": {
        "name": "youtube-8k60-sdr",
        "platform": "youtube",
        "aspect_ratio": "16:9",
        "color_standard": "ITU-R BT.709",
        "hdr": False,
        "width": 7680,
        "height": 4320,
        "resolution": "7680x4320",
        "fps": 60,
        "scan_type": "progressive",
        "interlaced": False,
        "video_codec": "libx264",
        "codec_name": "h264",
        "video_profile": "high",
        "ffprobe_profile": "High",
        "video_level": "6.2",
        "ffprobe_level": 62,
        "entropy_coding": "cabac",
        "coder": 1,
        "pix_fmt": "yuv420p",
        "rate_control_mode": "constrained_vbr",
        "supports_two_pass": True,
        "video_bitrate": "120M",
        "min_bitrate_floor": "2M",
        "qc_min_bitrate_mbps": 2.0,
        "qc_max_bitrate_mbps": 264.0,
        "maxrate": "240M",
        "bufsize": "480M",
        "video_bitrate_mbps": 120,
        "maxrate_mbps": 240,
        "bufsize_mbps": 480,
        "bitrate_rationale": (
            "2026 YouTube 8K60 SDR BT.709 profile using 8-bit H.264 High Profile at 120 Mbps "
            "Constrained VBR (240 Mbps maxrate, 480 Mbps VBV buffer); QC enforces a 2.0 Mbps "
            "corruption floor and 264.0 Mbps ceiling."
        ),
        "gop_seconds": 2,
        "gop_frames": 120,
        "closed_gop": True,
        "sc_threshold": 0,
        "b_frames": 2,
        "refs": 3,
        "tune": "animation",
        "aq_mode": 2,
        "deblock": "1,1",
        "preset": "slow",
        "color_space": "bt709",
        "color_primaries": "bt709",
        "color_trc": "bt709",
        "valid_color_transfers": ["bt709"],
        "color_range": "tv",
        "faststart": True,
        "audio_codec": "aac",
        "audio_profile": "aac_low",
        "audio_bitrate": "384k",
        "audio_sample_rate": 48000,
        "audio_channels": 2,
        "loudness_standard": "youtube",
        "loudness_lufs": -14.0,
        "true_peak_dbtp": -1.0,
        "default_filename": f"{_DEFAULT_OUTPUT_STEM}_youtube_8k60_sdr.mp4",
    },
    "facebook-1080p60": {
        "name": "facebook-1080p60",
        "platform": "facebook",
        "aspect_ratio": "16:9",
        "color_standard": "ITU-R BT.709",
        "hdr": False,
        "width": 1920,
        "height": 1080,
        "resolution": "1920x1080",
        "fps": 60,
        "scan_type": "progressive",
        "interlaced": False,
        "video_codec": "libx264",
        "codec_name": "h264",
        "accepted_secondary_codecs": ("hevc",),
        "video_profile": "high",
        "ffprobe_profile": "High",
        "video_level": "4.2",
        "ffprobe_level": 42,
        "entropy_coding": "cabac",
        "coder": 1,
        "pix_fmt": "yuv420p",
        "rate_control_mode": "constrained_vbr",
        "supports_two_pass": True,
        "video_bitrate": "10M",
        "min_bitrate_floor": "0.5M",
        "qc_min_bitrate_mbps": 0.5,
        "qc_max_bitrate_mbps": 13.2,
        "maxrate": "12M",
        "bufsize": "20M",
        "video_bitrate_mbps": 10,
        "maxrate_mbps": 12,
        "bufsize_mbps": 20,
        "bitrate_rationale": (
            "Facebook 1080p60 SDR BT.709 H.264 High Profile delivery uses 10 Mbps target Constrained VBR "
            "(10-12 Mbps envelope, 20 Mbps 2s VBV buffer) to avoid Facebook re-encode banding "
            "and prevent 10-bit PQ HDR feed clipping/rejection; QC enforces a 0.5 Mbps corruption "
            "floor and 13.2 Mbps ceiling."
        ),
        "gop_seconds": 2,
        "gop_frames": 120,
        "closed_gop": True,
        "sc_threshold": 0,
        "b_frames": 2,
        "refs": 4,
        "tune": "animation",
        "aq_mode": 2,
        "deblock": "1,1",
        "preset": "slow",
        "color_space": "bt709",
        "color_primaries": "bt709",
        "color_trc": "bt709",
        "valid_color_transfers": ["bt709"],
        "color_range": "tv",
        "faststart": True,
        "audio_codec": "aac",
        "audio_profile": "aac_low",
        "audio_bitrate": "256k",
        "audio_sample_rate": 48000,
        "audio_channels": 2,
        "loudness_standard": "youtube",
        "loudness_lufs": -14.0,
        "true_peak_dbtp": -1.0,
        "default_filename": f"{_DEFAULT_OUTPUT_STEM}_facebook_1080p60.mp4",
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
    "delivery_bitrates": {
        "youtube-8k60": "384k",
        "facebook-1080p60": "256k",
    },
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

    if preset_key == "riser":
        n = int(sr * 1.10)
        u = _np.arange(n, dtype=_np.float64) / max(1, n - 1)
        tail = _np.where(u > 0.975, _np.minimum(1.0, (1.0 - u) / 0.025), 1.0)
        env = (0.08 + 0.92 * _np.power(u, 1.75)) * tail
        white = _lcg_white_noise_np(n, 0x5A6B7C8D)
        cutoff = 0.02 + 0.28 * _np.power(u, 1.5)
        lp = _tv_lowpass_np(white, cutoff)
        f1 = 110.0 * _np.power(2.0, 2.25 * u)
        f2 = f1 * 1.5
        phase1 = _np.cumsum(two_pi * f1 / sr)
        phase2 = _np.cumsum(two_pi * f2 / sr)
        tone = 0.55 * _np.sin(phase1) + 0.28 * _np.sin(phase2)
        return (0.45 * lp + 0.55 * tone) * env

    if preset_key == "loop_bridge_riser":
        n = int(sr * 1.05)
        u = _np.arange(n, dtype=_np.float64) / max(1, n - 1)
        tail = _np.where(u > 0.98, _np.minimum(1.0, (1.0 - u) / 0.02), 1.0)
        env = (0.10 + 0.90 * _np.power(u, 1.55)) * tail
        white = _lcg_white_noise_np(n, 0x3C4D5E6F)
        cutoff = 0.03 + 0.24 * _np.power(u, 1.4)
        lp = _tv_lowpass_np(white, cutoff)
        f1 = 146.83 * _np.power(440.0 / 146.83, _np.power(u, 1.15))
        f2 = f1 * 1.4983
        f3 = f1 * 2.0
        phase1 = _np.cumsum(two_pi * f1 / sr)
        phase2 = _np.cumsum(two_pi * f2 / sr)
        phase3 = _np.cumsum(two_pi * f3 / sr)
        tone = 0.52 * _np.sin(phase1) + 0.30 * _np.sin(phase2) + 0.18 * _np.sin(phase3) * u
        return (0.35 * lp + 0.65 * tone) * env

    if preset_key == "tension_swell":
        n = int(sr * 1.40)
        u = _np.arange(n, dtype=_np.float64) / max(1, n - 1)
        tail = _np.where(u > 0.97, _np.minimum(1.0, (1.0 - u) / 0.03), 1.0)
        env = (0.06 + 0.94 * (u * u)) * tail
        white = _lcg_white_noise_np(n, 0x7E8F9A0B)
        cutoff = 0.015 + 0.16 * _np.power(u, 1.6)
        lp = _tv_lowpass_np(white, cutoff)
        f1 = 65.41 * _np.power(2.0, u)
        f2 = f1 * 1.4983
        f3 = f1 * 2.0 + 1.5 * _np.sin(two_pi * 3.0 * u)
        phase1 = _np.cumsum(two_pi * f1 / sr)
        phase2 = _np.cumsum(two_pi * f2 / sr)
        phase3 = _np.cumsum(two_pi * f3 / sr)
        tone = 0.50 * _np.sin(phase1) + 0.30 * _np.sin(phase2) + 0.20 * _np.sin(phase3)
        return (0.32 * lp + 0.68 * tone) * env

    if preset_key == "tension_riser":
        n = int(sr * 1.25)
        u = _np.arange(n, dtype=_np.float64) / max(1, n - 1)
        tail = _np.where(u > 0.975, _np.minimum(1.0, (1.0 - u) / 0.025), 1.0)
        env = (0.07 + 0.93 * _np.power(u, 1.85)) * tail
        white = _lcg_white_noise_np(n, 0x9B8C7D6E)
        cutoff = 0.02 + 0.22 * _np.power(u, 1.55)
        lp = _tv_lowpass_np(white, cutoff)
        f1 = 73.42 * _np.power(2.0, 1.5 * u)
        f2 = f1 * 1.4983
        f3 = f1 * 2.0
        phase1 = _np.cumsum(two_pi * f1 / sr)
        phase2 = _np.cumsum(two_pi * f2 / sr)
        phase3 = _np.cumsum(two_pi * f3 / sr)
        tone = 0.48 * _np.sin(phase1) + 0.32 * _np.sin(phase2) + 0.20 * _np.sin(phase3) * u
        return (0.38 * lp + 0.62 * tone) * env

    if preset_key == "payoff_stinger":
        n = int(sr * 0.78)
        t = _np.arange(n, dtype=_np.float64) / sr
        n1_env = _np.minimum(1.0, t / 0.008) * _np.exp(-t * 6.0)
        n1 = 0.48 * _np.sin(two_pi * 293.66 * t) + 0.18 * _np.sin(two_pi * 587.33 * t)
        t2 = _np.maximum(0.0, t - 0.09)
        n2_env = _np.where(t >= 0.09, _np.minimum(1.0, t2 / 0.008) * _np.exp(-t2 * 5.2), 0.0)
        n2 = 0.50 * _np.sin(two_pi * 440.0 * t2) + 0.18 * _np.sin(two_pi * 880.0 * t2)
        t3 = _np.maximum(0.0, t - 0.18)
        n3_env = _np.where(t >= 0.18, _np.minimum(1.0, t3 / 0.010) * _np.exp(-t3 * 4.5), 0.0)
        n3 = 0.56 * _np.sin(two_pi * 587.33 * t3) + 0.20 * _np.sin(two_pi * 1174.66 * t3)
        return n1 * n1_env + n2 * n2_env + n3 * n3_env

    if preset_key == "loop_seamless_return":
        n = int(sr * 0.28)
        t = _np.arange(n, dtype=_np.float64) / sr
        env = _np.minimum(1.0, t / 0.008) * _np.exp(-t * 11.0)
        sig = (
            0.62 * _np.sin(two_pi * 440.0 * t)
            + 0.30 * _np.sin(two_pi * 659.25 * t) * _np.exp(-t * 4.0)
        )
        return sig * env

    if preset_key == "sub_drop":
        n = int(sr * 0.65)
        t = _np.arange(n, dtype=_np.float64) / sr
        env = _np.minimum(1.0, t / 0.005) * _np.exp(-t * 5.2)
        freq = 38.0 + 97.0 * _np.exp(-t * 14.0)
        phase = _np.cumsum(two_pi * freq / sr)
        sub = _np.sin(phase)
        sat = _np.tanh(1.4 * sub)
        punch = 0.22 * _np.sin(2.0 * phase) * _np.exp(-t * 18.0)
        return (0.82 * sat + punch) * env

    # "stinger" — refined 2-note institutional documentary accent (D4 -> A4)
    n = int(sr * 0.65)
    t = _np.arange(n, dtype=_np.float64) / sr
    n1_env = _np.minimum(1.0, t / 0.01) * _np.exp(-t * 7.0)
    n1 = 0.55 * _np.sin(two_pi * 293.66 * t) + 0.20 * _np.sin(two_pi * 587.33 * t)
    t2 = _np.maximum(0.0, t - 0.12)
    n2_env = _np.where(t >= 0.12, _np.minimum(1.0, t2 / 0.01) * _np.exp(-t2 * 5.5), 0.0)
    n2 = 0.60 * _np.sin(two_pi * 440.0 * t2) + 0.22 * _np.sin(two_pi * 880.0 * t2)
    return n1 * n1_env + n2 * n2_env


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
        resolved[preset_name] = ensure_sfx_asset(
            sfx_dir / cfg["file"], preset_name=preset_name, sample_rate=sample_rate,
        )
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
    ledger = {
        "audio_duration": round(dur, 3),
        "starts": [r["start"] for r in rows],
        "sentences": rows,
    }
    out_ledger = Path(out_ledger)
    out_ledger.parent.mkdir(parents=True, exist_ok=True)
    out_ledger.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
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

        entry = {
            "t": round(t_val, 4),
            "file": str(sfx_path),
            "gain_db": gain_db,
            "preset": preset_name,
        }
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
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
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


def merge_chapter_sfx_timelines(
    chapters: Sequence[Mapping],
    xfade_dur: float = 0.45,
    sfx_dir: str | Path = SFX_DIR,
    out_path: str | Path = BUILD_DIR / "sfx.timeline.json",
    add_chapter_transitions: bool = False,
    ensure_assets: bool = True,
    dedupe_epsilon: float = 0.05,
) -> tuple[dict, Path]:
    """Accurately offset, merge, validate, and synthesize per-chapter SFX timelines
    into a single master `finalize.py`-compatible timeline JSON.

    Each item in `chapters` is a mapping containing:
      - `duration` (float, required): chapter video duration in seconds.
      - `chapter_id` (str, optional): identifier such as `"ch01"`.
      - `timeline_path` (str | Path, optional): path to per-chapter `sfx-chXX.timeline.json`.
      - `events` or `sounds` (list[dict], optional): inline cue list (overrides/augments file).
    """
    if not chapters:
        payload, out_file = build_sfx_timeline([], sfx_dir=sfx_dir, out_path=out_path, ensure_assets=ensure_assets)
        payload["layout_issues"] = []
        payload["late_cues"] = []
        out_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return payload, out_file

    durations = [float(ch["duration"]) for ch in chapters]
    offsets, total_dur = compute_chapter_offsets(durations, xfade_dur=xfade_dur)

    merged_events: list[dict] = []
    merged_layout_issues: list[object] = []
    merged_late_cues: list[object] = []
    chapter_summary: list[dict] = []

    def _tag_chapter(items: Sequence, chapter_id: str) -> list[object]:
        tagged: list[object] = []
        for item in items:
            if isinstance(item, Mapping):
                rec = dict(item)
                rec.setdefault("chapter", chapter_id)
                tagged.append(rec)
            else:
                tagged.append(item)
        return tagged

    for idx, ch in enumerate(chapters):
        ch_id = str(ch.get("chapter_id") or f"ch{idx + 1:02d}")
        ch_dur = durations[idx]
        ch_off = offsets[idx]

        raw_events: list[dict] = []
        ch_layout_issues: list[object] = []
        ch_late_cues: list[object] = []
        file_global_flag = False
        tl_path = ch.get("timeline_path")
        if tl_path is not None:
            p = Path(tl_path)
            if p.is_file():
                data = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(data, Mapping):
                    raw_events.extend(data.get("sounds", []) or [])
                    if (
                        bool(data.get("global_timestamps"))
                        or str(data.get("timestamp_mode") or "").strip().lower() == "global"
                        or bool(data.get("chapters"))
                    ):
                        file_global_flag = True
                    if isinstance(data.get("layout_issues"), list):
                        ch_layout_issues.extend(data["layout_issues"])
                    if isinstance(data.get("late_cues"), list):
                        ch_late_cues.extend(data["late_cues"])
        if ch.get("events"):
            raw_events.extend(ch["events"])
        if ch.get("sounds"):
            raw_events.extend(ch["sounds"])
        if ch.get("layout_issues"):
            ch_layout_issues.extend(ch["layout_issues"])
        if ch.get("late_cues"):
            ch_late_cues.extend(ch["late_cues"])

        merged_layout_issues.extend(_tag_chapter(ch_layout_issues, ch_id))
        merged_late_cues.extend(_tag_chapter(ch_late_cues, ch_id))

        # Detect whether chapter timestamps are already global (self.now / pre-merged) or chapter-local.
        # Avoids double-offsetting even when chapter duration exceeds its global start offset.
        validated_ts = [_validate_timestamp(ev["t"], label=f"{ch_id}.t") for ev in raw_events]
        explicit_global_raw = ch.get("global_timestamps")
        ts_mode_str = str(ch.get("timestamp_mode") or "").strip().lower()
        if explicit_global_raw is False or ts_mode_str == "local":
            chapter_is_global = False
        else:
            in_global_span = bool(validated_ts) and all(
                (ch_off - 1.0) <= t <= (ch_off + ch_dur + 1.0) for t in validated_ts
            )
            ts_min = min(validated_ts) if validated_ts else 0.0
            ts_max = max(validated_ts) if validated_ts else 0.0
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
            chapter_is_global = (
                bool(explicit_global_raw)
                or file_global_flag
                or ts_mode_str == "global"
                or heuristic_global
            )

        mapped_count = 0
        for ev, raw_t in zip(raw_events, validated_ts):
            cue_explicit_global = (
                bool(ev.get("is_global"))
                or bool(ev.get("global_timestamps"))
                or str(ev.get("timestamp_mode") or "").strip().lower() == "global"
                or ("local_t" in ev and (ch_off - 1.0) <= raw_t <= (ch_off + ch_dur + 1.0))
            )
            if chapter_is_global or cue_explicit_global:
                if raw_t < ch_off - 1.0 or raw_t > ch_off + ch_dur + 1.0:
                    raise ValueError(
                        f"Global SFX cue at t={raw_t}s in {ch_id} outside chapter span "
                        f"[{ch_off:.2f}s, {ch_off + ch_dur:.2f}s]"
                    )
                local_t = max(0.0, raw_t - ch_off)
                master_t = round(min(total_dur, max(0.0, raw_t)), 4)
            elif raw_t > ch_dur + 0.5:
                # Per-cue global `self.now` fallback on Chapter 2+ mixed timelines
                if idx > 0 and (ch_off - 1.0) <= raw_t <= (ch_off + ch_dur + 1.0):
                    local_t = max(0.0, raw_t - ch_off)
                    master_t = round(min(total_dur, max(0.0, raw_t)), 4)
                else:
                    raise ValueError(
                        f"SFX cue at t={raw_t}s in {ch_id} exceeds chapter duration {ch_dur}s"
                    )
            else:
                local_t = raw_t
                master_t = round(min(total_dur, ch_off + local_t), 4)

            preset_name = ev.get("preset", "transition")
            preset = SFX_PRESETS.get(preset_name, SFX_PRESETS["transition"])
            # Resolve relative or bare filenames into sfx_dir; preserve existing custom paths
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
            merged_events.append(mapped)
            mapped_count += 1

        if add_chapter_transitions and idx > 0:
            has_near_transition = any(
                abs(e["t"] - ch_off) <= dedupe_epsilon and e.get("preset") == "transition"
                for e in merged_events
            )
            if not has_near_transition:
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
            "cues": mapped_count,
            "layout_issues": len(ch_layout_issues),
            "late_cues": len(ch_late_cues),
        })

    payload, out_file = build_sfx_timeline(
        merged_events, sfx_dir=sfx_dir, out_path=out_path, ensure_assets=ensure_assets,
    )
    payload["timestamp_mode"] = "global"
    payload["xfade_dur"] = round(float(xfade_dur), 4)
    payload["total_duration"] = round(total_dur, 4)
    payload["chapters"] = chapter_summary
    payload["layout_issues"] = merged_layout_issues
    payload["late_cues"] = merged_late_cues
    out_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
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
            {
                "word": w["word"],
                "start": round(w["start"] * scale, 3),
                "end": round(w["end"] * scale, 3),
            }
            for w in words
        ]
    return words


def write_vtt_ar(cues: Sequence[Mapping], path: str | Path, language: str = "ar") -> Path:
    """Write a WebVTT file with explicit `WEBVTT`, `Kind: captions`, and `Language: <lang>` headers."""
    out = [f"WEBVTT\nKind: captions\nLanguage: {language}\n"] + [
        f"{cap_mod.ts(c['start'], '.')} --> {cap_mod.ts(c['end'], '.')}\n" + "\n".join(c["lines"]) + "\n"
        for c in cues
    ]
    dest = Path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text("\n".join(out), encoding="utf-8")
    return dest


def generate_captions_for_profile(script_path=SCRIPT_PATH, out_dir=DELIVER_DIR,
                                  stem="captions", max_cpl=42, max_cps=CANONICAL_AR_MAX_CPS,
                                  wps=3.2, max_sec=None, para_pause=0.35,
                                  target_duration=None):
    """Single parameterized Arabic SRT + WebVTT generator for 16:9 long-form
    captions (<=42 CPL) with `Language: ar` VTT header and strict RTL directional marks."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    words = script_to_word_timings(
        script_path=script_path, wps=wps, max_sec=max_sec,
        para_pause=para_pause, target_duration=target_duration,
    )
    safe_cps = max(1.0, float(max_cps) - 0.25)
    cues = cap_mod.build_cues(words, max_cpl=max_cpl, max_cps=safe_cps, apply_rtl=True)
    problems = cap_mod.validate(cues, max_cpl=max_cpl, max_cps=max_cps, require_rtl_marks=True)
    srt_path = out_dir / f"{stem}.ar.srt"
    vtt_path = out_dir / f"{stem}.ar.vtt"
    cap_mod.write_srt(cues, srt_path)
    write_vtt_ar(cues, vtt_path, language="ar")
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
    """Probe media duration in seconds via ffprobe with an explicit timeout."""
    safe_media = _guard_media_path(media_path, label="media_path")
    res = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            "--", safe_media,
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=timeout,
    )
    return float(res.stdout.strip())


def probe_video_color_space(media_path: str | Path, timeout: float = DEFAULT_FFPROBE_TIMEOUT) -> str:
    """Probe the primary video stream color_space via ffprobe (returns lowercased tag or '')."""
    safe_media = _guard_media_path(media_path, label="media_path")
    res = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "stream=color_space",
            "-of", "default=noprint_wrappers=1:nokey=1",
            "--", safe_media,
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=timeout,
    )
    return (res.stdout or "").strip().lower()


def probe_video_color_range(media_path: str | Path, timeout: float = DEFAULT_FFPROBE_TIMEOUT) -> str:
    """Probe the primary video stream color_range via ffprobe (returns lowercased tag or '')."""
    safe_media = _guard_media_path(media_path, label="media_path")
    res = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "stream=color_range",
            "-of", "default=noprint_wrappers=1:nokey=1",
            "--", safe_media,
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=timeout,
    )
    return (res.stdout or "").strip().lower()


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
        raise ValueError(
            f"Unsafe {label} {path!r}: leading '-' option injection is forbidden"
        )
    p = Path(raw)
    if ".." in p.parts:
        raise ValueError(
            f"Unsafe {label} {path!r}: parent directory traversal ('..') is forbidden"
        )
    if base_dir is not None:
        base = Path(base_dir).resolve()
        candidate = (p if p.is_absolute() else base / p).resolve()
        try:
            candidate.relative_to(base)
        except ValueError as exc:
            raise ValueError(
                f"Unsafe {label} {path!r}: resolves to {candidate}, outside allowed base directory {base}"
            ) from exc
        return candidate
    return p


def _guard_media_path(path: str | Path, *, label: str = "media_path") -> str:
    """Validate and resolve a media path for safe ``ffprobe``/``ffmpeg`` subprocess invocation."""
    return str(_validate_safe_path(path, label=label).resolve())


def _sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def probe_audio_stream(
    media_path: str | Path,
    timeout: float = DEFAULT_FFPROBE_TIMEOUT,
) -> dict[str, object]:
    """Probe primary audio stream metadata (`codec_name`, `sample_rate`, `channels`,
    `bit_depth`, `duration`) via ffprobe with an explicit timeout."""
    safe_media = _guard_media_path(media_path, label="media_path")
    res = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-select_streams", "a:0",
            "-show_entries", "stream=codec_name,sample_rate,channels,bits_per_raw_sample,bits_per_sample,duration",
            "-show_entries", "format=duration",
            "-of", "json",
            "--", safe_media,
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=timeout,
    )
    payload = json.loads(res.stdout or "{}")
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


def _parse_loudnorm_json(stderr_text: str) -> dict | None:
    """Extract FFmpeg `loudnorm=print_format=json` measurements from stderr."""
    err = stderr_text or ""
    j_start = err.rfind("{")
    j_end = err.rfind("}")
    if j_start == -1 or j_end <= j_start:
        return None
    try:
        return json.loads(err[j_start:j_end + 1])
    except json.JSONDecodeError:
        return None


def _build_silent_wav_cmd(out_wav: Path, duration: float) -> list[str]:
    """Build an FFmpeg command for a silent 48 kHz 24-bit stereo WAV of exact `duration`."""
    return [
        "ffmpeg", "-hide_banner", "-v", "error", "-y",
        "-f", "lavfi",
        "-i", f"anullsrc=r={DUBBING_STEM_SAMPLE_RATE}:cl=stereo",
        "-t", f"{duration:.6f}",
        "-c:a", DUBBING_STEM_CODEC,
        "-ar", str(DUBBING_STEM_SAMPLE_RATE),
        "-ac", str(DUBBING_STEM_CHANNELS),
        _safe_ffmpeg_io_path(out_wav, label="out_wav"),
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
    safe_voice = _safe_ffmpeg_io_path(voice_path, label="voice_path")
    safe_out = _safe_ffmpeg_io_path(out_wav, label="out_wav")
    is_raw_pcm = (
        bool(voice_pcm) or voice_path.suffix.lower() in {".pcm", ".raw"}
    ) and not _is_riff_wav_file(voice_path)
    pcm_in_args = (
        [
            "-f", "s16le",
            "-ar", str(int(GEMINI_TTS_AUDIO_SPEC["ingest_sample_rate_hz"])),
            "-ac", str(int(GEMINI_TTS_AUDIO_SPEC["ingest_channels"])),
        ]
        if is_raw_pcm
        else []
    )
    base_ln = f"loudnorm=I={lufs:.1f}:TP={tp:.1f}:LRA=11"
    resample = _resample_48k_filter(use_soxr=use_soxr)
    dlg_fmt = f"{resample},aformat=sample_fmts=fltp:channel_layouts=stereo"
    pre_chain = (
        build_tts_mastering_filter(use_soxr=use_soxr, include_loudnorm=False)
        if tts_mastering
        else dlg_fmt
    )
    trim_stage = f"atrim=0:{duration:.6f},asetpts=PTS-STARTPTS"

    # Pad short stems (< 3.0s) before Pass-1 measurement so loudnorm fills its
    # momentary/short-term buffers cleanly (digital silence is excluded by EBU R128 gating).
    needs_pad = duration < MIN_LOUDNORM_STEM_DURATION_S
    pad_target_s = max(duration, LOUDNORM_SHORT_STEM_PAD_S) if needs_pad else None
    pad_stage = f",apad=whole_dur={pad_target_s:.6f}" if pad_target_s is not None else ""

    pass1 = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-y", "-vn",
            *pcm_in_args,
            "-i", safe_voice,
            "-af", f"{pre_chain},{trim_stage}{pad_stage},{base_ln}:print_format=json",
            "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=timeout,
    )
    cand = _parse_loudnorm_json(pass1.stderr or "")
    measured = None
    if isinstance(cand, dict):
        try:
            vals = [
                float(cand[k])
                for k in ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset")
            ]
            if all(math.isfinite(v) for v in vals):
                measured = cand
        except (ValueError, KeyError, TypeError):
            measured = None

    if measured is not None:
        ln_filter = (
            f"{base_ln}"
            f":measured_I={measured['input_i']}"
            f":measured_TP={measured['input_tp']}"
            f":measured_LRA={measured['input_lra']}"
            f":measured_thresh={measured['input_thresh']}"
            f":offset={measured['target_offset']}"
            f":linear=true"
        )
        af = (
            f"{pre_chain},"
            f"{trim_stage}"
            f"{pad_stage},"
            f"{ln_filter},"
            f"{dlg_fmt},"
            f"apad=whole_dur={duration:.6f},atrim=0:{duration:.6f},asetpts=PTS-STARTPTS"
        )
    else:
        # Guard against FFmpeg 6.1.1 single-pass loudnorm hangs on silent clips
        af = (
            f"{pre_chain},"
            f"{trim_stage},"
            f"{PEAK_LIMITER_FILTER},"
            f"apad=whole_dur={duration:.6f},atrim=0:{duration:.6f},asetpts=PTS-STARTPTS"
        )
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-v", "error", "-y",
            *pcm_in_args,
            "-i", safe_voice,
            "-vn",
            "-af", af,
            "-c:a", DUBBING_STEM_CODEC,
            "-ar", str(DUBBING_STEM_SAMPLE_RATE),
            "-ac", str(DUBBING_STEM_CHANNELS),
            safe_out,
        ],
        capture_output=True,
        text=True,
        check=True,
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
                graph.append(
                    f"{''.join(group)}amix=inputs={len(group)}:normalize=0:duration=longest{mid_label}"
                )
                next_cur.append(mid_label)
        cur = next_cur
        stage += 1

    suffix = f",{post_filter}" if post_filter else ""
    if len(cur) == 1:
        graph.append(f"{cur[0]}{post_filter or 'anull'}{out_label}")
    else:
        graph.append(
            f"{''.join(cur)}amix=inputs={len(cur)}:normalize=0:duration=longest{suffix}{out_label}"
        )


def _render_sfx_bus_stem(
    cue_items: Sequence[dict],
    out_wav: Path,
    *,
    duration: float,
    timeout: float,
    use_soxr: bool | None = None,
) -> None:
    """Render isolated 48 kHz 24-bit stereo procedural SFX bus mixed in float32 with peak limiting.

    Deduplicates repeated SFX file paths into a single FFmpeg `-i` input per unique file
    using `asplit`, eliminating the 142-input explosion on full-episode timelines.
    """
    if not cue_items:
        subprocess.run(
            _build_silent_wav_cmd(out_wav, duration),
            capture_output=True,
            text=True,
            check=True,
            timeout=timeout,
        )
        return

    grouped: OrderedDict[str, list[tuple[int, float]]] = OrderedDict()
    for cue in cue_items:
        file_key = str(cue["file"])
        delay_ms = int(round(float(cue["t"]) * 1000.0))
        gain_db = float(cue["gain_db"])
        grouped.setdefault(file_key, []).append((delay_ms, gain_db))

    mix_fmt = _mix_format_filter(use_soxr=use_soxr)
    # Anchor the amix timeline with a finite silent stereo bed of exact `duration` so
    # FFmpeg 6.1.1 never truncates the SFX stem when `asplit` cues end earlier than `duration`.
    cmd = [
        "ffmpeg", "-hide_banner", "-v", "error", "-y",
        "-f", "lavfi", "-t", f"{duration:.6f}",
        "-i", f"anullsrc=r={DUBBING_STEM_SAMPLE_RATE}:cl=stereo",
    ]
    graph: list[str] = [f"[0:a]{mix_fmt},atrim=0:{duration:.6f}[base]"]
    labels: list[str] = ["[base]"]
    cue_counter = 0

    for u_idx, (file_key, instances) in enumerate(grouped.items()):
        in_idx = u_idx + 1
        cmd.extend(["-i", _safe_ffmpeg_io_path(file_key, label=f"sfx[{u_idx}].file")])
        if len(instances) == 1:
            delay_ms, gain_db = instances[0]
            cue_counter += 1
            graph.append(
                f"[{in_idx}:a]{mix_fmt},"
                f"adelay={delay_ms}:all=1,volume={gain_db:.2f}dB[s{cue_counter}]"
            )
            labels.append(f"[s{cue_counter}]")
        else:
            split_labels = [f"[u{u_idx}_{j}]" for j in range(len(instances))]
            graph.append(
                f"[{in_idx}:a]{mix_fmt},asplit={len(instances)}{''.join(split_labels)}"
            )
            for j, (delay_ms, gain_db) in enumerate(instances):
                cue_counter += 1
                graph.append(
                    f"[u{u_idx}_{j}]adelay={delay_ms}:all=1,volume={gain_db:.2f}dB[s{cue_counter}]"
                )
                labels.append(f"[s{cue_counter}]")

    post = f"atrim=0:{duration:.6f},{PEAK_LIMITER_FILTER}"
    _append_hierarchical_amix(graph, labels, "[sfxout]", post_filter=post)

    cmd.extend([
        "-filter_complex", ";".join(graph),
        "-map", "[sfxout]",
        "-c:a", DUBBING_STEM_CODEC,
        "-ar", str(DUBBING_STEM_SAMPLE_RATE),
        "-ac", str(DUBBING_STEM_CHANNELS),
        _safe_ffmpeg_io_path(out_wav, label="out_wav"),
    ])
    subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=timeout)


def build_tension_ducking_filter(
    tension_events: Sequence[Mapping] | None,
    *,
    base_db: float = WCAG_BG_HEADROOM_DB,
    swell_db: float = 2.5,
    dip_db: float = -5.5,
    swell_window_s: float = 1.0,
    dip_window_s: float = 0.45,
    attack_s: float = 0.04,
    release_s: float = 0.08,
    wcag_ceiling_db: float | None = None,
    coalesce_gap_s: float = 0.35,
    max_segments: int = 32,
) -> str:
    """Build a click-free dynamic FFmpeg `volume` filter expression that smoothly ramps
    the music bed around SFX tension peaks using coalesced segment-level linear envelopes
    (zero instantaneous volume steps and bounded expression size even for 142+ cues)."""
    base_val = _validate_gain_db(base_db, label="base_db")
    if wcag_ceiling_db is not None:
        base_val = min(base_val, _validate_gain_db(wcag_ceiling_db, label="wcag_ceiling_db"))
    if not tension_events:
        return f"volume={base_val:.2f}dB"

    base_lin = 10.0 ** (base_val / 20.0)
    swell_gain = 10.0 ** (float(swell_db) / 20.0)
    dip_gain = 10.0 ** (float(dip_db) / 20.0)
    swell_delta = swell_gain - 1.0
    dip_delta = dip_gain - 1.0

    riser_presets = {"riser", "loop_bridge_riser", "tension_swell", "tension_riser"}
    impact_presets = {"alert", "stinger", "payoff_stinger", "hero_pop"}

    sw_win = max(0.1, float(swell_window_s))
    dp_win = max(0.1, float(dip_window_s))
    atk_req = max(0.005, float(attack_s))
    rel_req = max(0.005, float(release_s))
    gap_merge = max(0.0, float(coalesce_gap_s))
    seg_limit = max(1, int(max_segments))

    # Extract and sort valid tension windows into coalesced swell & dip segments
    raw_swells: list[tuple[float, float]] = []
    raw_dips: list[tuple[float, float]] = []
    for idx, ev in enumerate(tension_events):
        preset_key = _normalize_preset_key(
            str(ev.get("preset") or ev.get("type") or ""),
            file_hint=str(ev.get("file") or ""),
        )
        if preset_key not in TENSION_SFX_PRESETS and preset_key not in impact_presets:
            continue
        t0 = _validate_timestamp(ev.get("t", ev.get("time_s", 0.0)), label=f"tension_events[{idx}].t")
        if preset_key in riser_presets:
            t_peak = round(t0 + sw_win, 3)
            t_dip_end = round(t_peak + dp_win, 3)
            raw_swells.append((round(t0, 3), t_peak))
            raw_dips.append((t_peak, t_dip_end))
        else:
            t_end = round(t0 + dp_win, 3)
            raw_dips.append((round(t0, 3), t_end))

    if not raw_swells and not raw_dips:
        return f"volume={base_val:.2f}dB"

    def _coalesce_windows(windows: list[tuple[float, float]], gap: float) -> list[tuple[float, float]]:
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

    swells = _coalesce_windows(raw_swells, gap_merge)
    dips = _coalesce_windows(raw_dips, gap_merge)

    # Bound total segment count cleanly if an episode has dense cues across many chapters
    while (len(swells) + len(dips)) > seg_limit:
        gap_merge = max(0.5, gap_merge * 2.0)
        swells = _coalesce_windows(swells, gap_merge)
        dips = _coalesce_windows(dips, gap_merge)
        if gap_merge > 30.0:
            # Uniformly stride remaining windows if still above cap
            budget_sw = max(1, min(len(swells), seg_limit // 2)) if swells else 0
            budget_dp = max(0, seg_limit - budget_sw)
            if len(swells) > budget_sw and budget_sw > 0:
                step = len(swells) / budget_sw
                swells = [swells[int(i * step)] for i in range(budget_sw)]
            if len(dips) > budget_dp and budget_dp > 0:
                step = len(dips) / budget_dp
                dips = [dips[int(i * step)] for i in range(budget_dp)]
            break

    def _ramped_trapezoid(t_start: float, t_end: float, delta: float, atk: float, rel: float) -> str:
        dur = max(0.02, t_end - t_start)
        eff_atk = max(0.005, min(atk, dur * 0.45))
        eff_rel = max(0.005, min(rel, dur * 0.45))
        return (
            f"if(between(t,{t_start:.3f},{t_end:.3f}),"
            f"{delta:.4f}*min(1,min((t-{t_start:.3f})/{eff_atk:.3f},({t_end:.3f}-t)/{eff_rel:.3f})),0)"
        )

    terms: list[str] = ["1.0"]
    for t_s, t_e in swells:
        dur = max(0.02, t_e - t_s)
        sw_rel = max(0.01, min(atk_req, dur * 0.2))
        sw_rise = max(0.02, dur - sw_rel)
        terms.append(
            f"if(between(t,{t_s:.3f},{t_e:.3f}),"
            f"{swell_delta:.4f}*min(1,min((t-{t_s:.3f})/{sw_rise:.3f},({t_e:.3f}-t)/{sw_rel:.3f})),0)"
        )
    for t_s, t_e in dips:
        terms.append(_ramped_trapezoid(t_s, t_e, dip_delta, atk_req, rel_req))

    if len(terms) == 1:
        return f"volume={base_val:.2f}dB"

    max_mod = 2.0
    if wcag_ceiling_db is not None:
        max_mod = min(max_mod, 10.0 ** ((float(wcag_ceiling_db) - base_val) / 20.0))
        max_mod = max(0.15, max_mod)

    mod_expr = "+".join(terms)
    expr = f"{base_lin:.6f}*max(0.15,min({max_mod:.4f},{mod_expr}))"
    return f"volume='{expr}':eval=frame"


def build_dynamic_ducked_mix_cmd(
    voice_path: str | Path,
    out_wav: str | Path,
    *,
    duration: float,
    music_path: str | Path | None = None,
    sounds: Sequence[Mapping] | None = None,
    music_db: float = -22.0,
    base_dir: str | Path | None = None,
    voice_base_dir: str | Path | None | object = _UNSET_BASE_DIR,
    wcag_headroom_db: float | None = WCAG_BG_HEADROOM_DB,
    use_soxr: bool | None = None,
    voice_pcm: bool = False,
    tts_mastering: bool = False,
) -> list[str]:
    """Build a float32 FFmpeg mix command combining voiceover sidechain compression,
    click-free tension-synced music bed modulation, WCAG 2.2 SC 1.4.7 (-20 dB) combined
    background headroom enforcement (preventing music + SFX summation from exceeding -20 dB),
    deduplicated SFX inputs via `asplit`, raw PCM ingest flags when needed, and -1.0 dBFS peak limiting."""
    eff_voice_base = base_dir if voice_base_dir is _UNSET_BASE_DIR else voice_base_dir
    v_path = _validate_safe_path(voice_path, label="voice_path", base_dir=eff_voice_base)
    o_path = _validate_safe_path(out_wav, label="out_wav", base_dir=base_dir)
    m_path = _validate_safe_path(music_path, label="music_path", base_dir=base_dir) if music_path else None
    dur = float(duration)
    if not math.isfinite(dur) or dur <= 0.0:
        raise ValueError(f"duration must be finite and > 0, got {duration!r}")
    cue_list = list(sounds or ())
    eff_music_db = _validate_gain_db(music_db, label="music_db")
    if wcag_headroom_db is not None:
        ceiling_db = _validate_gain_db(wcag_headroom_db, label="wcag_headroom_db")
        per_stem_ceiling_db = (
            max(MIN_GAIN_DB, ceiling_db + WCAG_COMBINED_STEM_OFFSET_DB)
            if (m_path is not None and cue_list)
            else ceiling_db
        )
        eff_music_db = min(eff_music_db, per_stem_ceiling_db)
    else:
        ceiling_db = None
        per_stem_ceiling_db = None

    mix_fmt = _mix_format_filter(use_soxr=use_soxr)
    is_raw_pcm = (bool(voice_pcm) or v_path.suffix.lower() in {".pcm", ".raw"}) and not _is_riff_wav_file(v_path)
    pcm_input_args = (
        [
            "-f", "s16le",
            "-ar", str(int(GEMINI_TTS_AUDIO_SPEC["ingest_sample_rate_hz"])),
            "-ac", str(int(GEMINI_TTS_AUDIO_SPEC["ingest_channels"])),
        ]
        if is_raw_pcm
        else []
    )
    cmd = [
        "ffmpeg", "-hide_banner", "-v", "error", "-y",
        *pcm_input_args,
        "-i", _safe_ffmpeg_io_path(v_path, label="voice_path"),
    ]
    graph: list[str] = []
    bg_labels: list[str] = []
    # Pad voiceover to full video duration before asplit so sidechaincompress never truncates outro music.
    # Apply TTS voice EQ/de-essing/dynamics ONLY (include_loudnorm=False) to the dry voice bus [0:a]
    # BEFORE mixing with music/SFX so downstream mastering runs strictly 2-pass linear loudnorm
    # (never triple loudnorm, and never single-pass dynamic loudnorm on digital silence).
    if tts_mastering:
        voice_prep = build_tts_mastering_filter(use_soxr=use_soxr, include_loudnorm=False)
        voice_pad = f"{voice_prep},apad=whole_dur={dur:.6f},atrim=0:{dur:.6f}"
    else:
        voice_pad = f"{mix_fmt},apad=whole_dur={dur:.6f},atrim=0:{dur:.6f}"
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
        delay_ms = int(round(c_t * 1000.0))
        grouped_sfx.setdefault(str(c_file), []).append((delay_ms, c_gain))

    k = 1
    cue_counter = 0
    for u_idx, (c_file_str, instances) in enumerate(grouped_sfx.items()):
        cmd.extend(["-i", _safe_ffmpeg_io_path(c_file_str, label=f"sfx[{u_idx}].file")])
        if len(instances) == 1:
            delay_ms, c_gain = instances[0]
            cue_counter += 1
            graph.append(
                f"[{k}:a]{mix_fmt},"
                f"adelay={delay_ms}:all=1,volume={c_gain:.2f}dB[s{cue_counter}]"
            )
            bg_labels.append(f"[s{cue_counter}]")
        else:
            split_labels = [f"[u{u_idx}_{j}]" for j in range(len(instances))]
            graph.append(
                f"[{k}:a]{mix_fmt},asplit={len(instances)}{''.join(split_labels)}"
            )
            for j, (delay_ms, c_gain) in enumerate(instances):
                cue_counter += 1
                graph.append(
                    f"[u{u_idx}_{j}]adelay={delay_ms}:all=1,volume={c_gain:.2f}dB[s{cue_counter}]"
                )
                bg_labels.append(f"[s{cue_counter}]")
        k += 1

    if m_path is not None:
        cmd.extend(["-stream_loop", "-1", "-i", _safe_ffmpeg_io_path(m_path, label="music_path")])
        dyn_vol = build_tension_ducking_filter(
            cue_list,
            base_db=eff_music_db,
            wcag_ceiling_db=per_stem_ceiling_db,
        )
        graph.append(
            f"[{k}:a]{mix_fmt},"
            f"atrim=0:{dur:.6f},{dyn_vol}[bed]"
        )
        graph.append("[bed][vkey]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=400[duck]")
        bg_labels.append("[duck]")

    post = f"apad=whole_dur={dur:.6f},atrim=0:{dur:.6f},{PEAK_LIMITER_FILTER}"
    if bg_labels:
        bg_post = ""
        if ceiling_db is not None:
            bg_limit_lin = max(0.001, min(1.0, 10.0 ** (ceiling_db / 20.0)))
            bg_post = f"alimiter=limit={bg_limit_lin:.4f}:attack=5:release=50:level=disabled"
        _append_hierarchical_amix(graph, bg_labels, "[bg]", post_filter=bg_post)
        _append_hierarchical_amix(graph, ["[v]", "[bg]"], "[m]", post_filter=post)
    else:
        _append_hierarchical_amix(graph, ["[v]"], "[m]", post_filter=post)
    cmd.extend([
        "-filter_complex", ";".join(graph),
        "-map", "[m]",
        "-c:a", "pcm_f32le",
        "-ar", str(DUBBING_STEM_SAMPLE_RATE),
        _safe_ffmpeg_io_path(o_path, label="out_wav"),
    ])
    return cmd


def _render_me_stem(
    sfx_wav: Path,
    out_wav: Path,
    *,
    music_path: Path | None,
    music_db: float,
    duration: float,
    timeout: float,
    tension_events: Sequence[Mapping] | None = None,
    use_soxr: bool | None = None,
) -> None:
    """Render 48 kHz 24-bit stereo M&E stem mixed in float32 with combined WCAG <= -20 dB
    ceiling & peak limiting so music + SFX never sum above -20 dB below speech."""
    mix_fmt = _mix_format_filter(use_soxr=use_soxr)
    safe_sfx = _safe_ffmpeg_io_path(sfx_wav, label="sfx_wav")
    safe_out = _safe_ffmpeg_io_path(out_wav, label="out_wav")
    if music_path is not None:
        safe_music = _safe_ffmpeg_io_path(music_path, label="music_path")
        combined_ceiling_db = max(MIN_GAIN_DB, WCAG_BG_HEADROOM_DB + WCAG_COMBINED_STEM_OFFSET_DB)
        eff_music_db = min(float(music_db), combined_ceiling_db)
        bed_vol = build_tension_ducking_filter(
            tension_events,
            base_db=eff_music_db,
            wcag_ceiling_db=combined_ceiling_db,
        )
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
            "ffmpeg", "-hide_banner", "-v", "error", "-y",
            "-stream_loop", "-1", "-i", safe_music,
            "-i", safe_sfx,
            "-filter_complex", graph,
            "-map", "[me]",
            "-c:a", DUBBING_STEM_CODEC,
            "-ar", str(DUBBING_STEM_SAMPLE_RATE),
            "-ac", str(DUBBING_STEM_CHANNELS),
            safe_out,
        ]
    else:
        cmd = [
            "ffmpeg", "-hide_banner", "-v", "error", "-y",
            "-i", safe_sfx,
            "-af", (
                f"{mix_fmt},"
                f"apad=whole_dur={duration:.6f},atrim=0:{duration:.6f},{WCAG_BG_LIMITER_FILTER}"
            ),
            "-c:a", DUBBING_STEM_CODEC,
            "-ar", str(DUBBING_STEM_SAMPLE_RATE),
            "-ac", str(DUBBING_STEM_CHANNELS),
            safe_out,
        ]
    subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=timeout)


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
    is_raw_pcm = (
        bool(force_pcm) or validated.suffix.lower() in {".pcm", ".raw"}
    ) and not _is_riff_wav_file(validated)
    if is_raw_pcm:
        wrapped = wrap_gemini_tts_pcm_to_wav(
            validated,
            tmp_dir / out_name,
            sample_rate=int(GEMINI_TTS_AUDIO_SPEC["ingest_sample_rate_hz"]),
            channels=int(GEMINI_TTS_AUDIO_SPEC["ingest_channels"]),
            sample_width=int(GEMINI_TTS_AUDIO_SPEC["ingest_bit_depth"]) // 8,
        )
        return wrapped, True
    return validated, False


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
    if standard not in LOUDNESS_TARGETS:
        raise ValueError(f"Unsupported loudness standard: {standard!r}")
    validated_music_db = min(
        _validate_gain_db(music_db, label="music_db"),
        WCAG_BG_HEADROOM_DB,
    )
    sfx_min_db = _validate_gain_db(sfx_gain_bounds_db[0], label="sfx_gain_bounds_db[0]")
    sfx_max_db = _validate_gain_db(sfx_gain_bounds_db[1], label="sfx_gain_bounds_db[1]")
    if sfx_min_db > sfx_max_db:
        raise ValueError(f"Invalid sfx_gain_bounds_db: min {sfx_min_db} > max {sfx_max_db}")
    # Enforce WCAG 2.2 SC 1.4.7 -20.0 dB ceiling on dubbing SFX stems
    sfx_max_db = min(sfx_max_db, WCAG_BG_HEADROOM_DB)
    sfx_min_db = min(sfx_min_db, sfx_max_db)

    eff_voice_base = base_dir if voice_base_dir is _UNSET_BASE_DIR else voice_base_dir
    dest_dir = _validate_safe_path(out_dir, label="out_dir", base_dir=base_dir)
    tl_path = (
        _validate_safe_path(timeline_path, label="timeline_path", base_dir=base_dir)
        if timeline_path is not None
        else None
    )
    m_path = (
        _validate_safe_path(music_path, label="music_path", base_dir=base_dir)
        if music_path is not None
        else None
    )
    ref_path = (
        _validate_safe_path(reference_media, label="reference_media", base_dir=base_dir)
        if reference_media is not None
        else None
    )

    if m_path is not None and not m_path.is_file():
        raise FileNotFoundError(f"Missing music bed audio: {m_path}")
    if tl_path is not None and not tl_path.is_file():
        raise FileNotFoundError(f"Missing SFX timeline: {tl_path}")

    with tempfile.TemporaryDirectory(prefix="stems_pcm_") as tmp_dir_str:
        tmp_dir = Path(tmp_dir_str)
        v_path, _ = _prepare_voice_input(
            voice_path,
            tmp_dir,
            label="voice_path",
            base_dir=eff_voice_base,
            force_pcm=voice_pcm,
            out_name="voice_24k.wav",
        )
        dub_v_path: Path | None = None
        if dub_voice_path is not None:
            dub_v_path, _ = _prepare_voice_input(
                dub_voice_path,
                tmp_dir,
                label="dub_voice_path",
                base_dir=base_dir,
                force_pcm=voice_pcm,
                out_name="dub_voice_24k.wav",
            )
        return _export_dubbing_stems_impl(
            v_path=v_path,
            dest_dir=dest_dir,
            tl_path=tl_path,
            m_path=m_path,
            ref_path=ref_path,
            sounds=sounds,
            validated_music_db=validated_music_db,
            duration=duration,
            standard=standard,
            sfx_min_db=sfx_min_db,
            sfx_max_db=sfx_max_db,
            duration_tolerance_s=duration_tolerance_s,
            base_dir=base_dir,
            timeout=timeout,
            probe_timeout=probe_timeout,
            dub_v_path=dub_v_path,
            include_dub_guide=include_dub_guide,
            ensure_assets=ensure_assets,
            tts_mastering=tts_mastering,
        )


def _export_dubbing_stems_impl(
    *,
    v_path: Path,
    dest_dir: Path,
    tl_path: Path | None,
    m_path: Path | None,
    ref_path: Path | None,
    sounds: Sequence[Mapping] | None,
    validated_music_db: float,
    duration: float | None,
    standard: str,
    sfx_min_db: float,
    sfx_max_db: float,
    duration_tolerance_s: float,
    base_dir: str | Path | None,
    timeout: float,
    probe_timeout: float,
    dub_v_path: Path | None,
    include_dub_guide: bool,
    ensure_assets: bool,
    tts_mastering: bool = False,
) -> dict[str, object]:
    # Resolve target master duration
    if duration is not None:
        if isinstance(duration, bool) or not isinstance(duration, (int, float)):
            raise ValueError(f"Invalid duration: {duration!r}")
        target_dur = float(duration)
        if not math.isfinite(target_dur) or target_dur <= 0.0:
            raise ValueError(f"duration must be finite and > 0, got {duration!r}")
    elif ref_path is not None:
        target_dur = probe_media_duration(ref_path, timeout=probe_timeout)
    else:
        target_dur = probe_media_duration(v_path, timeout=probe_timeout)

    # Load and validate SFX cues
    raw_cues: list[Mapping] = []
    if tl_path is not None:
        tl_payload = json.loads(tl_path.read_text(encoding="utf-8"))
        raw_cues.extend(tl_payload.get("sounds") or [])
    if sounds is not None:
        raw_cues.extend(sounds)

    validated_cues: list[dict] = []
    for idx, ev in enumerate(raw_cues):
        t_val = _validate_timestamp(ev["t"], label=f"sounds[{idx}].t")
        raw_gain = _validate_gain_db(
            ev.get("gain_db", SFX_PRESETS["transition"]["gain_db"]),
            label=f"sounds[{idx}].gain_db",
        )
        bounded_gain = max(sfx_min_db, min(sfx_max_db, raw_gain))
        cue_file_raw = ev.get("file")
        preset_raw = str(ev.get("preset") or "")
        preset_key = _normalize_preset_key(preset_raw, file_hint=str(cue_file_raw or ""))
        if not cue_file_raw:
            default_cand = SFX_DIR / SFX_PRESETS[preset_key]["file"]
            if base_dir is not None:
                base_resolved = Path(base_dir).resolve()
                if default_cand.resolve().is_relative_to(base_resolved):
                    cue_file_raw = str(default_cand)
                else:
                    cue_file_raw = str(dest_dir / ".sfx_cache" / SFX_PRESETS[preset_key]["file"])
            else:
                cue_file_raw = str(default_cand)
        cue_p = _validate_safe_path(cue_file_raw, label=f"sounds[{idx}].file", base_dir=base_dir)
        if not cue_p.is_file() and tl_path is not None and not Path(cue_file_raw).is_absolute():
            alt = _validate_safe_path(tl_path.parent / cue_file_raw, label=f"sounds[{idx}].file", base_dir=base_dir)
            if alt.is_file():
                cue_p = alt
        if not cue_p.is_file() and ensure_assets:
            is_procedural = (
                bool(preset_raw)
                or not ev.get("file")
                or cue_p.name in _KNOWN_SFX_FILENAMES
                or cue_p.stem.lower() in SFX_PRESETS
                or cue_p.stem.lower() in _PRESET_SYNTH_ALIASES
            )
            if is_procedural:
                cue_p = ensure_sfx_asset(cue_p, preset_name=preset_key, sample_rate=DUBBING_STEM_SAMPLE_RATE)
        if not cue_p.is_file():
            raise FileNotFoundError(f"Missing SFX asset for cue {idx}: {cue_p}")
        validated_cues.append({
            "t": t_val,
            "file": cue_p,
            "gain_db": bounded_gain,
            "preset": preset_key,
        })

    dest_dir.mkdir(parents=True, exist_ok=True)
    dialogue_wav = dest_dir / DUBBING_STEM_FILENAMES["dialogue_ar_iq"]
    sfx_wav = dest_dir / DUBBING_STEM_FILENAMES["sfx_bus_48khz"]
    me_wav = dest_dir / DUBBING_STEM_FILENAMES["me_stem_48khz"]
    dub_en_wav = dest_dir / DUBBING_STEM_FILENAMES["dub_en_guide"]

    target_spec = LOUDNESS_TARGETS[standard]

    def _render_sfx_and_me() -> None:
        _render_sfx_bus_stem(
            validated_cues,
            sfx_wav,
            duration=target_dur,
            timeout=timeout,
        )
        _render_me_stem(
            sfx_wav,
            me_wav,
            music_path=m_path,
            music_db=validated_music_db,
            duration=target_dur,
            timeout=timeout,
            tension_events=validated_cues if m_path is not None else None,
        )

    exported_pairs: list[tuple[str, Path]] = [
        ("dialogue_ar_iq", dialogue_wav),
        ("sfx_bus_48khz", sfx_wav),
        ("me_stem_48khz", me_wav),
    ]
    render_tasks: list[tuple[object, tuple, dict]] = [
        (
            _render_dialogue_stem,
            (v_path, dialogue_wav),
            {
                "duration": target_dur,
                "lufs": target_spec["lufs"],
                "tp": target_spec["tp"],
                "timeout": timeout,
                "tts_mastering": tts_mastering,
            },
        ),
        (_render_sfx_and_me, (), {}),
    ]
    if dub_v_path is not None:
        render_tasks.append((
            _render_dialogue_stem,
            (dub_v_path, dub_en_wav),
            {
                "duration": target_dur,
                "lufs": target_spec["lufs"],
                "tp": target_spec["tp"],
                "timeout": timeout,
                "tts_mastering": tts_mastering,
            },
        ))
        exported_pairs.append(("dub_en_guide", dub_en_wav))
    elif include_dub_guide:
        # Render a 48 kHz 24-bit stereo silent guide track timed to target_dur for MLA EN voice actors
        cmd_guide = _build_silent_wav_cmd(dub_en_wav, target_dur)
        render_tasks.append((
            subprocess.run,
            (cmd_guide,),
            {"capture_output": True, "text": True, "check": True, "timeout": timeout},
        ))
        exported_pairs.append(("dub_en_guide", dub_en_wav))

    render_workers = min(3, os.cpu_count() or 2, len(render_tasks))
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, render_workers)) as pool:
        futs = [pool.submit(fn, *fn_args, **fn_kwargs) for fn, fn_args, fn_kwargs in render_tasks]
        for fut in futs:
            fut.result()

    # Verify every exported stem via ffprobe and compute SHA-256 checksums concurrently
    def _verify_and_hash_stem(pair: tuple[str, Path]) -> tuple[str, dict[str, object]]:
        stem_id, wav_path = pair
        info = probe_audio_stream(wav_path, timeout=probe_timeout)
        errors: list[str] = []
        if info["codec_name"] != DUBBING_STEM_CODEC:
            errors.append(f"codec={info['codec_name']!r} != {DUBBING_STEM_CODEC!r}")
        if info["sample_rate"] != DUBBING_STEM_SAMPLE_RATE:
            errors.append(f"sample_rate={info['sample_rate']} != {DUBBING_STEM_SAMPLE_RATE}")
        if info["channels"] != DUBBING_STEM_CHANNELS:
            errors.append(f"channels={info['channels']} != {DUBBING_STEM_CHANNELS}")
        dur_delta = abs(float(info["duration"]) - target_dur)
        if dur_delta > duration_tolerance_s:
            errors.append(
                f"duration={info['duration']:.4f}s differs from target {target_dur:.4f}s by {dur_delta:.4f}s"
            )
        if errors:
            raise RuntimeError(
                f"Exported stem {stem_id} ({wav_path}) failed ffprobe verification: {'; '.join(errors)}"
            )
        return stem_id, {
            "stem_id": stem_id,
            "filename": wav_path.name,
            "sha256": _sha256_file(wav_path),
            "codec": info["codec_name"],
            "sample_rate_hz": info["sample_rate"],
            "channels": info["channels"],
            "bit_depth": info["bit_depth"] or DUBBING_STEM_BIT_DEPTH,
            "duration_s": round(float(info["duration"]), 4),
            "size_bytes": wav_path.stat().st_size,
        }

    verify_workers = min(4, len(exported_pairs))
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, verify_workers)) as pool:
        verified_pairs = list(pool.map(_verify_and_hash_stem, exported_pairs))
    stem_records: dict[str, dict[str, object]] = dict(verified_pairs)

    manifest = {
        "schema_version": "1.0.0",
        "spec": {
            "codec": DUBBING_STEM_CODEC,
            "sample_rate_hz": DUBBING_STEM_SAMPLE_RATE,
            "bit_depth": DUBBING_STEM_BIT_DEPTH,
            "channels": DUBBING_STEM_CHANNELS,
            "channel_layout": "stereo",
            "loudness_target_lufs": target_spec["lufs"],
            "true_peak_max_dbtp": target_spec["tp"],
            "ducking_headroom_db": validated_music_db,
            "sfx_gain_bounds_db": [sfx_min_db, sfx_max_db],
        },
        "target_duration_s": round(target_dur, 4),
        "sfx_cue_count": len(validated_cues),
        "has_music_bed": m_path is not None,
        "stems": stem_records,
    }
    manifest_path = dest_dir / "stems_manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "out_dir": dest_dir,
        "manifest_path": manifest_path,
        "manifest": manifest,
        "stems": {stem_id: wav_p for stem_id, wav_p in exported_pairs},
    }


def _normalize_mla_lang(dub_lang: str) -> tuple[str, str]:
    """Validate and normalize `--dub-lang` into `(bcp47_tag, iso_639_2_code)`."""
    raw = str(dub_lang or "").strip()
    if not _MLA_LANG_RE.match(raw):
        raise ValueError(
            f"Invalid --dub-lang {dub_lang!r}; expected ISO-639 code such as 'en', 'eng', 'ar-IQ', or 'fr'"
        )
    parts = raw.split("-", 1)
    primary = parts[0].lower()
    bcp47 = f"{primary}-{parts[1].upper()}" if len(parts) == 2 else primary
    iso2 = _ISO639_1_TO_2.get(primary, primary if len(primary) == 3 else "und")
    return bcp47, iso2


def build_mla_standalone_export_cmd(
    dub_voice_path: str | Path,
    out_path: str | Path,
    *,
    dub_lang: str = "en",
    me_stem_path: str | Path | None = None,
    standard: str = "youtube",
    me_gain_db: float = 0.0,
    audio_bitrate: str = "256k",
    use_soxr: bool | None = None,
    tts_mastering: bool = False,
    measured_loudnorm: Mapping[str, object] | None = None,
    pass1_only: bool = False,
    apply_loudnorm: bool = True,
    trim_aac_priming: bool = True,
    pad_duration_s: float | None = None,
    trim_duration_s: float | None = None,
) -> list[str]:
    """Build an FFmpeg command for standalone YouTube Studio Multi-Language Audio (MLA)
    track export with a single two-pass `-14.0 LUFS` / `-1.0 dBTP` loudness normalization
    (never double-normalized when `tts_mastering=True`) and `AAC-LC 48 kHz` stereo output."""
    if standard not in LOUDNESS_TARGETS:
        raise ValueError(f"Unsupported loudness standard {standard!r}")
    bcp47, iso2 = _normalize_mla_lang(dub_lang)
    target = LOUDNESS_TARGETS[standard]
    gain = _validate_gain_db(me_gain_db, label="me_gain_db")
    dub_p = _validate_safe_path(dub_voice_path, label="dub_voice_path")
    me_p = _validate_safe_path(me_stem_path, label="me_stem_path") if me_stem_path is not None else None
    out_p = Path(os.devnull) if pass1_only else _validate_safe_path(out_path, label="out_path")

    lufs = float(target["lufs"])
    tp = float(target["tp"])
    lra = float(MLA_AUDIO_SPEC["loudness_lra"])
    resample = _resample_48k_filter(use_soxr=use_soxr)
    mix_fmt = f"{resample},aformat=sample_fmts=fltp:channel_layouts=stereo"
    dub_prep = (
        build_tts_mastering_filter(use_soxr=use_soxr, include_loudnorm=False)
        if tts_mastering
        else mix_fmt
    )

    ln: str | None = None
    if pass1_only:
        ln = f"loudnorm=I={lufs:.1f}:TP={tp:.1f}:LRA={lra:.0f}:print_format=json"
    elif apply_loudnorm:
        if measured_loudnorm is not None:
            ln = (
                f"loudnorm=I={lufs:.1f}:TP={tp:.1f}:LRA={lra:.0f}"
                f":measured_I={measured_loudnorm['input_i']}"
                f":measured_TP={measured_loudnorm['input_tp']}"
                f":measured_LRA={measured_loudnorm['input_lra']}"
                f":measured_thresh={measured_loudnorm['input_thresh']}"
                f":offset={measured_loudnorm['target_offset']}"
                ":linear=true"
            )
        else:
            ln = f"loudnorm=I={lufs:.1f}:TP={tp:.1f}:LRA={lra:.0f}"

    aac_trim_stages = (
        [f"atrim=start_sample={AAC_PRIMING_TRIM_SAMPLES}", "asetpts=PTS-STARTPTS"]
        if trim_aac_priming
        else []
    )
    pad_stages = [f"apad=whole_dur={float(pad_duration_s):.6f}"] if (pad_duration_s and pad_duration_s > 0.0) else []
    trim_back_stages = (
        [f"atrim=0:{float(trim_duration_s):.6f}", "asetpts=PTS-STARTPTS"]
        if (not pass1_only and trim_duration_s and trim_duration_s > 0.0)
        else []
    )

    cmd: list[str] = ["ffmpeg", "-hide_banner", "-y", "-i", _safe_ffmpeg_io_path(dub_p, label="dub_voice_path")]
    if me_p is not None:
        cmd.extend(["-i", _safe_ffmpeg_io_path(me_p, label="me_stem_path")])
        post_parts = [PEAK_LIMITER_FILTER, *pad_stages]
        if ln is not None:
            post_parts.append(ln)
        if not pass1_only:
            post_parts.append(resample)
            post_parts.extend(trim_back_stages)
            post_parts.extend(aac_trim_stages)
        post_mix = ",".join(post_parts)
        filt = (
            f"[0:a]{dub_prep}[dub];"
            f"[1:a]{mix_fmt},volume={gain:.2f}dB[me];"
            f"[dub][me]amix=inputs=2:duration=longest:normalize=0,{post_mix}[outa]"
        )
        cmd.extend(["-vn", "-filter_complex", filt, "-map", "[outa]"])
    else:
        af_parts = [dub_prep, *pad_stages]
        if ln is not None:
            af_parts.append(ln)
        elif not tts_mastering:
            af_parts.append(PEAK_LIMITER_FILTER)
        if not pass1_only:
            af_parts.append(resample)
            af_parts.extend(trim_back_stages)
            af_parts.extend(aac_trim_stages)
        cmd.extend(["-vn", "-af", ",".join(af_parts)])

    if pass1_only:
        cmd.extend(["-f", "null", "-"])
        return cmd

    cmd.extend([
        "-c:a", str(MLA_AUDIO_SPEC["codec"]),
        "-profile:a", str(MLA_AUDIO_SPEC["audio_profile"]),
        "-b:a", str(audio_bitrate),
        "-ar", str(DUBBING_STEM_SAMPLE_RATE),
        "-ac", str(DUBBING_STEM_CHANNELS),
        "-metadata:s:a:0", f"language={iso2}",
        "-metadata:s:a:0", f"title=Dub ({bcp47})",
    ])
    if out_p.suffix.lower() != ".aac":
        cmd.extend(["-use_editlist", "0", "-movflags", "+faststart+negative_cts_offsets"])
    cmd.append(_safe_ffmpeg_io_path(out_p, label="out_path"))
    return cmd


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
    """Export a standalone YouTube Studio Multi-Language Audio (MLA) track using exactly
    two EBU R128 loudnorm passes total (measurement + linear application to `-14.0 LUFS`
    / `-1.0 dBTP`), never four, even when `tts_mastering=True`."""
    bcp47, iso2 = _normalize_mla_lang(dub_lang)
    target = LOUDNESS_TARGETS[standard] if standard in LOUDNESS_TARGETS else None
    if target is None:
        raise ValueError(f"Unsupported loudness standard {standard!r}")
    if out_path is not None:
        dest = Path(out_path)
    else:
        dest = resolve_episode_dist_dir(episode_slug) / f"mla_audio_{bcp47.lower()}.m4a"
    dest.parent.mkdir(parents=True, exist_ok=True)

    soxr_enabled = _resolve_soxr_flag(use_soxr)
    tmp_dir: tempfile.TemporaryDirectory[str] | None = None
    effective_dub = Path(dub_voice_path)
    try:
        if (voice_pcm or effective_dub.suffix.lower() in {".pcm", ".raw"}) and not _is_riff_wav_file(effective_dub):
            tmp_dir = tempfile.TemporaryDirectory(prefix="mla_tts_")
            effective_dub = wrap_gemini_tts_pcm_to_wav(
                effective_dub,
                Path(tmp_dir.name) / "dub_gemini_24k.wav",
                sample_rate=int(GEMINI_TTS_AUDIO_SPEC["ingest_sample_rate_hz"]),
                channels=int(GEMINI_TTS_AUDIO_SPEC["ingest_channels"]),
                sample_width=int(GEMINI_TTS_AUDIO_SPEC["ingest_bit_depth"]) // 8,
            )

        clip_dur = _probe_audio_duration_safe(effective_dub)
        can_trim_aac = _should_trim_aac_priming(clip_dur)
        is_short_clip = clip_dur is not None and clip_dur < MIN_LOUDNORM_DURATION_S
        short_pad_s = LOUDNORM_SHORT_CLIP_PAD_S if is_short_clip else None

        # Pass 1: EBU R128 loudness measurement (with inline TTS voice prep if enabled)
        pass1_cmd = build_mla_standalone_export_cmd(
            effective_dub,
            dest,
            dub_lang=bcp47,
            me_stem_path=me_stem_path,
            standard=standard,
            me_gain_db=me_gain_db,
            audio_bitrate=audio_bitrate,
            use_soxr=soxr_enabled,
            tts_mastering=bool(tts_mastering),
            pass1_only=True,
            pad_duration_s=short_pad_s,
        )
        p1 = subprocess.run(pass1_cmd, capture_output=True, text=True, check=True, timeout=timeout)
        measured: dict[str, object] | None = None
        cand = _parse_loudnorm_json(p1.stderr or "")
        if isinstance(cand, dict):
            try:
                vals = [
                    float(cand[k])
                    for k in ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset")
                ]
                if all(math.isfinite(v) for v in vals):
                    measured = cand
            except (ValueError, KeyError, TypeError):
                measured = None

        # Pass 2: Linear loudness normalization + AAC-LC encode (2 loudnorm passes total)
        pass2_cmd = build_mla_standalone_export_cmd(
            effective_dub,
            dest,
            dub_lang=bcp47,
            me_stem_path=me_stem_path,
            standard=standard,
            me_gain_db=me_gain_db,
            audio_bitrate=audio_bitrate,
            use_soxr=soxr_enabled,
            tts_mastering=bool(tts_mastering),
            measured_loudnorm=measured,
            pass1_only=False,
            apply_loudnorm=measured is not None,
            trim_aac_priming=can_trim_aac,
            pad_duration_s=short_pad_s if measured is not None else None,
            trim_duration_s=clip_dur if (is_short_clip and measured is not None) else None,
        )
        subprocess.run(pass2_cmd, capture_output=True, text=True, check=True, timeout=timeout)
    finally:
        if tmp_dir is not None:
            tmp_dir.cleanup()

    return {
        "out_path": str(dest),
        "dub_lang": bcp47,
        "iso_639_2": iso2,
        "codec": str(MLA_AUDIO_SPEC["codec"]),
        "audio_profile": str(MLA_AUDIO_SPEC["audio_profile"]),
        "audio_bitrate": str(audio_bitrate),
        "sample_rate": DUBBING_STEM_SAMPLE_RATE,
        "channels": DUBBING_STEM_CHANNELS,
        "target_lufs": float(target["lufs"]),
        "true_peak_dbtp": float(target["tp"]),
        "two_pass_loudnorm": measured is not None,
        "pass1_measured": measured,
        "used_me_stem": me_stem_path is not None,
        "tts_mastering": bool(tts_mastering),
    }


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
) -> list[str]:
    """Construct a chapter-concatenation FFmpeg command that avoids double lossy H.264 encoding.

    - When `delivery=False` (default mezzanine/intermediate stage):
      honors the requested lossless `ffv1`, `prores` (422 HQ), or `h264_lossless` (`-crf 0`)
      codec with explicit limited-range BT.709 color metadata.
    - When `delivery=True` (single-pass final delivery):
      encodes once with `libx264` High Profile, CABAC, progressive scan, closed 2s GOP,
      explicit limited-range BT.709 color metadata + H.264 VUI tags, `-use_editlist 0`,
      and `-movflags +faststart+negative_cts_offsets`.
    """
    if not video_paths:
        raise ValueError("video_paths must contain at least one chapter video")
    if not delivery and mezzanine_codec not in MEZZANINE_CODECS:
        raise ValueError(f"Unsupported mezzanine_codec {mezzanine_codec!r}; expected one of {MEZZANINE_CODECS}")

    safe_inputs = [
        _safe_ffmpeg_io_path(_validate_safe_path(vp, label=f"video_paths[{idx}]"), label=f"video_paths[{idx}]")
        for idx, vp in enumerate(video_paths)
    ]
    safe_out = _safe_ffmpeg_io_path(_validate_safe_path(out_path, label="out_path"), label="out_path")

    inputs: list[str] = []
    for vp in safe_inputs:
        inputs.extend(["-i", vp])

    target_pix_fmt = (
        "yuv420p"
        if (delivery or mezzanine_codec not in ("ffv1", "prores"))
        else "yuv422p10le"
    )
    if delivery:
        post_vf: str | None = _build_video_filter_chain(
            width=None,
            height=None,
            fps=None,
            pix_fmt=target_pix_fmt,
            input_color_space=input_color_space,
            input_color_range=input_color_range,
        )
    else:
        post_vf = _bt709_conversion_filter(
            target_pix_fmt,
            input_color_space,
            input_color_range=input_color_range,
        )

    cmd = ["ffmpeg", "-y", *inputs]
    if len(safe_inputs) > 1:
        if durations is None or len(durations) != len(safe_inputs):
            raise ValueError("durations must be provided with the same length as video_paths for multi-chapter concat")
        offsets, _ = compute_chapter_offsets(durations, xfade_dur=xfade_dur)
        filters = []
        cur_label = "[0:v]"
        for i in range(1, len(safe_inputs)):
            eff_xfade = min(float(xfade_dur), float(durations[i - 1]) * 0.5, float(durations[i]) * 0.5)
            next_label = f"[v{i}]" if i < len(safe_inputs) - 1 else "[vout]"
            filters.append(
                f"{cur_label}[{i}:v]xfade=transition=fade:duration={eff_xfade:.3f}:offset={offsets[i]:.3f}{next_label}"
            )
            cur_label = next_label
        out_map = "[vout]"
        if post_vf is not None:
            filters.append(f"[vout]{post_vf}[vout_bt709]")
            out_map = "[vout_bt709]"
        cmd.extend(["-filter_complex", ";".join(filters), "-map", out_map])
    elif post_vf is not None:
        cmd.extend(["-vf", post_vf])

    if delivery:
        gop_frames = max(1, int(round(float(fps) * 2.0)))
        v_args = _build_x264_video_args(
            preset=str(preset),
            gop_frames=gop_frames,
            spec=None,
            crf=crf,
        )
        cmd.extend([
            *v_args,
            "-pix_fmt", "yuv420p",
            *BT709_COLOR_FLAGS,
            "-use_editlist", "0",
            "-movflags", "+faststart+negative_cts_offsets",
            safe_out,
        ])
    elif mezzanine_codec == "ffv1":
        cmd.extend([
            "-c:v", "ffv1", "-level", "3", "-g", "1", "-pix_fmt", "yuv422p10le",
            *BT709_COLOR_FLAGS,
            safe_out,
        ])
    elif mezzanine_codec == "prores":
        cmd.extend([
            "-c:v", "prores_ks", "-profile:v", "3", "-vendor", "apl0", "-pix_fmt", "yuv422p10le",
            *BT709_COLOR_FLAGS,
            safe_out,
        ])
    else:  # h264_lossless
        cmd.extend([
            "-c:v", "libx264", "-crf", "0", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            *BT709_COLOR_FLAGS,
            safe_out,
        ])
    return cmd


def concat_chapters_mezzanine(
    video_paths: Sequence[str | Path],
    out_path: str | Path,
    xfade_dur: float = 0.45,
    mezzanine_codec: str = "ffv1",
    delivery: bool = False,
    timeout: float = DEFAULT_FFMPEG_TIMEOUT,
    probe_timeout: float = DEFAULT_FFPROBE_TIMEOUT,
) -> Path:
    """Concatenate chapter renders into a lossless mezzanine (or single-pass delivery) with timeouts."""
    out_file = Path(out_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    if len(video_paths) > 1:
        probe_workers = min(8, len(video_paths))
        with concurrent.futures.ThreadPoolExecutor(max_workers=probe_workers) as pool:
            durations = list(
                pool.map(lambda vp: probe_media_duration(vp, timeout=probe_timeout), video_paths)
            )
    else:
        durations = None
    in_color_space: str | None = None
    in_color_range: str | None = None
    if video_paths:
        try:
            v_probe = probe_media(video_paths[0], timeout=probe_timeout)
            v_st = v_probe.get("video") if isinstance(v_probe.get("video"), Mapping) else {}
            in_color_space = str(v_st.get("color_space") or "").strip().lower() or None
            in_color_range = str(v_st.get("color_range") or "").strip().lower() or None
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
        input_color_space=in_color_space,
        input_color_range=in_color_range,
    )
    subprocess.run(cmd, cwd=str(REPO_ROOT), check=True, timeout=timeout)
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
        payload = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return []
    if isinstance(payload, dict) and isinstance(payload.get("sounds"), list):
        return [ev for ev in payload["sounds"] if isinstance(ev, dict)]
    if isinstance(payload, list):
        return [ev for ev in payload if isinstance(ev, dict)]
    return []


def validate_contained_path(path: str | Path, base_dir: str | Path, label: str = "path") -> Path:
    """Resolve ``path`` against ``base_dir`` and reject traversal or symlinks escaping ``base_dir``."""
    base = Path(base_dir).resolve()
    raw = Path(path)
    candidate = (raw if raw.is_absolute() else base / raw).resolve()
    try:
        candidate.relative_to(base)
    except ValueError as exc:
        raise ValueError(
            f"Unsafe {label} {path!r}: resolves to {candidate}, outside allowed base directory {base}"
        ) from exc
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


def check_true_peak(peak: float, ceiling: float) -> bool:
    """Strict true-peak verification: any exceedance above the configured dBTP ceiling fails."""
    return peak <= ceiling


def build_mix_cmd(
    voice: str | Path,
    sounds: Sequence[Mapping[str, object]],
    music: str | Path | None,
    music_db: float,
    dur: float,
    wav: str | Path,
    base_dir: str | Path | None = None,
    *,
    voice_base_dir: str | Path | None | object = _UNSET_BASE_DIR,
    use_soxr: bool | None = None,
    tts_mastering: bool = False,
    wcag_headroom_db: float | None = WCAG_BG_HEADROOM_DB,
) -> list[str]:
    """Build the canonical FFmpeg amix command writing 32-bit float WAV (``pcm_f32le``)
    with deduplicated SFX, WCAG 2.2 SC 1.4.7 (-20 dB) background headroom enforcement,
    and true-peak limiting."""
    eff_voice_base = base_dir if voice_base_dir is _UNSET_BASE_DIR else voice_base_dir
    voice_s = str(
        validate_contained_path(voice, eff_voice_base, label="voice")
        if eff_voice_base is not None
        else _validate_safe_path(voice, label="voice")
    )
    resample = _resample_48k_filter(use_soxr=use_soxr)
    cmd: list[str] = ["ffmpeg", "-y", "-i", _safe_ffmpeg_io_path(voice_s, label="voice")]
    graph: list[str] = []
    bg_labels: list[str] = []

    if tts_mastering:
        voice_prep = build_tts_mastering_filter(use_soxr=use_soxr, include_loudnorm=False)
        voice_pad = f"{voice_prep},apad=whole_dur={dur},atrim=0:{dur}"
    else:
        voice_pad = f"{resample},aformat=channel_layouts=stereo,apad=whole_dur={dur},atrim=0:{dur}"

    ceiling_db = validate_gain_db(wcag_headroom_db, label="wcag_headroom_db") if wcag_headroom_db is not None else None
    per_stem_ceiling_db = (
        max(MIN_GAIN_DB, ceiling_db + WCAG_COMBINED_STEM_OFFSET_DB)
        if (ceiling_db is not None and music and sounds)
        else ceiling_db
    )

    music_s: str | None = None
    music_gain = 0.0
    if music:
        music_gain = validate_gain_db(music_db, label="music_db")
        if per_stem_ceiling_db is not None:
            music_gain = min(music_gain, per_stem_ceiling_db)
        music_s = str(
            validate_contained_path(music, base_dir, label="music")
            if base_dir is not None
            else _validate_safe_path(music, label="music")
        )
        graph.append(f"[0:a]{voice_pad},asplit=2[v][vkey]")
    else:
        graph.append(f"[0:a]{voice_pad}[v]")

    grouped: OrderedDict[str, list[tuple[int, float]]] = OrderedDict()
    for idx, s in enumerate(sounds):
        sf = str(s["file"])
        sf = str(
            validate_contained_path(sf, base_dir, label=f"sounds[{idx}].file")
            if base_dir is not None
            else _validate_safe_path(sf, label=f"sounds[{idx}].file")
        )
        gain = validate_gain_db(float(s.get("gain_db", WCAG_BG_HEADROOM_DB)), label=f"sounds[{idx}].gain_db")
        if per_stem_ceiling_db is not None:
            gain = min(gain, per_stem_ceiling_db)
        delay_ms = int(round(float(s["t"]) * 1000.0))
        grouped.setdefault(sf, []).append((delay_ms, gain))

    k = 1
    cue_counter = 0
    for u_idx, (sf, instances) in enumerate(grouped.items()):
        cmd.extend(["-i", _safe_ffmpeg_io_path(sf, label=f"sfx[{u_idx}].file")])
        if len(instances) == 1:
            delay_ms, gain = instances[0]
            cue_counter += 1
            graph.append(
                f"[{k}:a]{resample},aformat=channel_layouts=stereo,"
                f"adelay={delay_ms}:all=1,volume={gain}dB[s{cue_counter}]"
            )
            bg_labels.append(f"[s{cue_counter}]")
        else:
            split_labels = [f"[u{u_idx}_{j}]" for j in range(len(instances))]
            graph.append(
                f"[{k}:a]{resample},aformat=channel_layouts=stereo,"
                f"asplit={len(instances)}{''.join(split_labels)}"
            )
            for j, (delay_ms, gain) in enumerate(instances):
                cue_counter += 1
                graph.append(f"[u{u_idx}_{j}]adelay={delay_ms}:all=1,volume={gain}dB[s{cue_counter}]")
                bg_labels.append(f"[s{cue_counter}]")
        k += 1

    if music_s is not None:
        cmd.extend(["-stream_loop", "-1", "-i", _safe_ffmpeg_io_path(music_s, label="music")])
        graph.append(
            f"[{k}:a]{resample},aformat=channel_layouts=stereo,volume={music_gain}dB,atrim=0:{dur}[bed]"
        )
        graph.append("[bed][vkey]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=400[duck]")
        bg_labels.append("[duck]")

    post = f"apad=whole_dur={dur},atrim=0:{dur},{PEAK_LIMITER_FILTER}"
    if bg_labels:
        bg_post = ""
        if ceiling_db is not None:
            bg_limit_lin = max(0.001, min(1.0, 10.0 ** (ceiling_db / 20.0)))
            bg_post = f",alimiter=limit={bg_limit_lin:.4f}:attack=5:release=50:level=disabled"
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
        _safe_ffmpeg_io_path(wav, label="wav"),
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
) -> list[str]:
    """Build pass-2 linear loudnorm command outputting 32-bit float WAV (``pcm_f32le``) at 48 kHz."""
    resample = _resample_48k_filter(use_soxr=use_soxr)
    stages: list[str] = []
    if pad_duration_s is not None and pad_duration_s > 0.0:
        stages.append(f"apad=whole_dur={float(pad_duration_s):.6f}")
    stages.append(
        _build_loudnorm_filter(
            target_lufs=lufs,
            true_peak_dbtp=tp,
            lra=lra,
            measured_loudnorm=measured,
        )
    )
    stages.append(resample)
    if trim_duration_s is not None and trim_duration_s > 0.0:
        stages.extend([f"atrim=0:{float(trim_duration_s):.6f}", "asetpts=PTS-STARTPTS"])
    return [
        "ffmpeg", "-y",
        "-i", _safe_ffmpeg_io_path(src, label="src"),
        "-af", ",".join(stages),
        "-c:a", "pcm_f32le",
        "-ar", "48000",
        _safe_ffmpeg_io_path(dst, label="dst"),
    ]


def build_finalize_cmd(video_path, voice_path, out_path, timeline_path=None,
                       music_path=None, music_db=-26.0, standard="youtube",
                       codec="h264", crf=16, preset="slow", tolerance_frames=14,
                       export_stems_dir=None, auto_discover_timeline=True,
                       base_dir=None, voice_pcm=False, tts_mastering=False,
                       profile=None):
    """Construct the canonical ``python -m pipeline.audio_master finalize`` command."""
    if standard not in LOUDNESS_TARGETS:
        raise ValueError(f"Unsupported loudness standard: {standard}")
    if codec not in ("h264", "hevc", "prores"):
        raise ValueError(f"Unsupported codec: {codec}")
    if profile is not None and profile not in EXPORT_PROFILES:
        raise ValueError(f"Unsupported export profile: {profile!r}")
    if export_stems_dir is not None:
        _validate_safe_path(export_stems_dir, label="export_stems_dir")
    resolved_timeline = timeline_path
    if resolved_timeline is None and auto_discover_timeline:
        resolved_timeline = discover_sfx_timeline()
    cmd = [
        sys.executable, "-m", "pipeline.audio_master", "finalize",
        "--video", str(video_path),
        "--voice", str(voice_path),
        "--out", str(out_path),
        "--standard", standard,
        "--codec", codec,
        "--crf", str(crf),
        "--preset", preset,
        "--tolerance-frames", str(tolerance_frames),
    ]
    if profile is not None:
        cmd.extend(["--profile", str(profile)])
    if base_dir is not None:
        cmd.extend(["--base-dir", str(Path(base_dir).resolve())])
    if export_stems_dir is not None:
        cmd.extend(["--export-stems-dir", str(export_stems_dir)])
    if resolved_timeline:
        cmd.extend(["--timeline", str(resolved_timeline)])
    if music_path:
        cmd.extend(["--music", str(music_path), "--music-db", str(music_db)])
    if voice_pcm:
        cmd.append("--voice-pcm")
    if tts_mastering:
        cmd.append("--tts-mastering")
    return cmd


def _normalise_mix_wav_in_process(
    src: Path,
    dst: Path,
    lufs: float,
    tp: float,
    *,
    use_soxr: bool | None = None,
    timeout: float = DEFAULT_FINALIZE_TIMEOUT,
) -> None:
    """Execute 2-pass linear loudnorm from ``src`` to 48 kHz ``pcm_f32le`` ``dst``."""
    measured = _measure_loudnorm_pass1(src, target_lufs=lufs, true_peak_dbtp=tp, timeout=timeout)
    if measured is not None:
        _run_cmd(build_normalise_pass2_cmd(src, dst, lufs, tp, measured, use_soxr=use_soxr), timeout=timeout)
        return
    src_dur = _probe_audio_duration_safe(src)
    if src_dur is not None and src_dur < MIN_LOUDNORM_DURATION_S:
        measured_pad = _measure_loudnorm_pass1(
            src,
            target_lufs=lufs,
            true_peak_dbtp=tp,
            pad_duration_s=LOUDNORM_SHORT_CLIP_PAD_S,
            timeout=timeout,
        )
        if measured_pad is not None:
            _run_cmd(
                build_normalise_pass2_cmd(
                    src, dst, lufs, tp, measured_pad,
                    use_soxr=use_soxr,
                    pad_duration_s=LOUDNORM_SHORT_CLIP_PAD_S,
                    trim_duration_s=src_dur,
                ),
                timeout=timeout,
            )
            return
    resample = _resample_48k_filter(use_soxr=use_soxr)
    _run_cmd(
        ["ffmpeg", "-y", "-i", _safe_ffmpeg_io_path(src, label="src"),
         "-af", f"{PEAK_LIMITER_FILTER},{resample}", "-c:a", "pcm_f32le", "-ar", "48000",
         _safe_ffmpeg_io_path(dst, label="dst")],
        timeout=timeout,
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
    crf: int | str,
    preset: str,
    profile: str | None,
    voice_pcm: bool,
    tts_mastering: bool,
    base_dir: str | Path | None,
    voice_base_dir: str | Path | None | object = _UNSET_BASE_DIR,
    timeout: float,
    already_mixed: bool = False,
) -> Path:
    """In-process unified mix -> 2-pass loudnorm -> canonical encode pipeline."""
    eff_voice_base = base_dir if voice_base_dir is _UNSET_BASE_DIR else voice_base_dir
    vid_file = (
        validate_contained_path(video_path, base_dir, label="video")
        if base_dir is not None
        else _validate_safe_path(video_path, label="video")
    )
    out_file = (
        validate_contained_path(out_path, base_dir, label="out")
        if base_dir is not None
        else _validate_safe_path(out_path, label="out")
    )
    eff_voice = (
        validate_contained_path(voice_path, eff_voice_base, label="voice")
        if eff_voice_base is not None
        else _validate_safe_path(voice_path, label="voice")
    )
    out_file.parent.mkdir(parents=True, exist_ok=True)
    src_probe = probe_media(vid_file)
    vdur = float(src_probe["duration"])
    src_video_info = src_probe.get("video") if isinstance(src_probe.get("video"), Mapping) else None
    target = LOUDNESS_TARGETS[standard]
    lufs, tp = float(target["lufs"]), float(target["tp"])

    with tempfile.TemporaryDirectory(prefix="audio_finalize_") as tmp:
        mixed, final_wav = Path(tmp, "mix.wav"), Path(tmp, "final.wav")
        mix_voice_base = eff_voice_base
        if (voice_pcm or eff_voice.suffix.lower() in {".pcm", ".raw"}) and not _is_riff_wav_file(eff_voice):
            eff_voice = wrap_gemini_tts_pcm_to_wav(eff_voice, Path(tmp, "voice_24k.wav"))
            mix_voice_base = Path(tmp)
        if already_mixed:
            mix_source = eff_voice
        else:
            _run_cmd(
                build_mix_cmd(
                    eff_voice, sounds, music_path, music_db, vdur, mixed,
                    base_dir=base_dir, voice_base_dir=mix_voice_base, tts_mastering=tts_mastering,
                ),
                timeout=timeout,
            )
            mix_source = mixed
        _normalise_mix_wav_in_process(mix_source, final_wav, lufs, tp, timeout=timeout)
        _run_cmd(
            build_encode_cmd(
                vid_file, final_wav, out_file, codec, crf, preset, vdur,
                video_info=src_video_info, profile=profile,
            ),
            timeout=timeout,
        )
    return out_file


def finalize_master(video_path, voice_path, out_path, timeout=DEFAULT_FINALIZE_TIMEOUT,
                    export_stems_dir=None, tension_ducking=True, base_dir=None, **kwargs):
    """Execute unified 2-pass loudness normalization + BT.709 color tagging + AAC priming trim.

    Wraps raw Gemini 3.8 Flash TTS `.pcm`/`.raw` inputs cleanly to 24 kHz WAV before
    tension ducking, finalizing, or dubbing stem export so FFmpeg never crashes (exit 183),
    while strictly preserving ``base_dir`` containment across video, voice, output, music,
    SFX, and stems paths.
    """
    standard = str(kwargs.get("standard", "youtube"))
    codec = str(kwargs.get("codec", "h264"))
    if standard not in LOUDNESS_TARGETS:
        raise ValueError(f"Unsupported loudness standard: {standard}")
    if codec not in ("h264", "hevc", "prores"):
        raise ValueError(f"Unsupported codec: {codec}")
    profile = kwargs.get("profile")
    if profile is not None and profile not in EXPORT_PROFILES:
        raise ValueError(f"Unsupported export profile: {profile!r}")

    timeline_path = kwargs.get("timeline_path")
    if timeline_path is None and kwargs.get("auto_discover_timeline", True):
        timeline_path = discover_sfx_timeline()

    music_path = kwargs.get("music_path")
    music_db = validate_gain_db(float(kwargs.get("music_db", -26.0)), label="music_db")
    if base_dir is not None:
        validate_contained_path(video_path, base_dir, label="video")
        validate_contained_path(voice_path, base_dir, label="voice")
        validate_contained_path(out_path, base_dir, label="out")
        if music_path is not None:
            validate_contained_path(music_path, base_dir, label="music")
        if timeline_path is not None:
            validate_contained_path(timeline_path, base_dir, label="timeline")
        if export_stems_dir is not None:
            validate_contained_path(export_stems_dir, base_dir, label="export_stems_dir")
    sounds = _load_timeline_sounds(timeline_path)
    if base_dir is not None:
        for idx, s in enumerate(sounds):
            validate_contained_path(str(s["file"]), base_dir, label=f"sounds[{idx}].file")
    voice_pcm_flag = bool(kwargs.get("voice_pcm", False))
    tts_mastering_flag = bool(kwargs.get("tts_mastering", False))

    tmp_pcm_dir: tempfile.TemporaryDirectory[str] | None = None
    tmp_ducked_wav: Path | None = None
    src_voice_path = Path(voice_path)
    eff_voice: str | Path = voice_path
    eff_voice_for_stems: str | Path = voice_path
    eff_voice_base_dir: str | Path | None = base_dir
    eff_sounds = sounds
    eff_music = music_path
    try:
        # Wrap raw PCM upfront before ducking/probing/stems so FFmpeg never hits exit 183,
        # while keeping base_dir strictly enforced on out_path, music_path, sounds, and stems.
        if (voice_pcm_flag or src_voice_path.suffix.lower() in {".pcm", ".raw"}) and not _is_riff_wav_file(src_voice_path):
            validated_pcm = (
                validate_contained_path(src_voice_path, base_dir, label="voice")
                if base_dir is not None
                else _validate_safe_path(src_voice_path, label="voice")
            )
            tmp_pcm_dir = tempfile.TemporaryDirectory(prefix="finalize_pcm_")
            wrapped_wav = wrap_gemini_tts_pcm_to_wav(
                validated_pcm,
                Path(tmp_pcm_dir.name) / "voice_24k.wav",
                sample_rate=int(GEMINI_TTS_AUDIO_SPEC["ingest_sample_rate_hz"]),
                channels=int(GEMINI_TTS_AUDIO_SPEC["ingest_channels"]),
                sample_width=int(GEMINI_TTS_AUDIO_SPEC["ingest_bit_depth"]) // 8,
            )
            eff_voice = wrapped_wav
            eff_voice_for_stems = wrapped_wav
            voice_pcm_flag = False
            eff_voice_base_dir = Path(tmp_pcm_dir.name)

        stems_voice_base_dir = eff_voice_base_dir
        stems_tts_mastering = tts_mastering_flag
        already_mixed = False
        if tension_ducking and (music_path is not None or bool(sounds)):
            probed_durs = [
                d for p in (video_path, eff_voice)
                for d in (_probe_audio_duration_safe(Path(p)),)
                if d is not None and math.isfinite(d) and d > 0.0
            ]
            if not probed_durs:
                raise RuntimeError(f"Could not probe duration for video {video_path} or voice {eff_voice}")
            tmp_dir = Path(out_path).parent
            tmp_dir.mkdir(parents=True, exist_ok=True)
            tmp_ducked_wav = tmp_dir / f".{Path(out_path).stem}_tension_ducked_mix.wav"
            mix_cmd = build_dynamic_ducked_mix_cmd(
                eff_voice, tmp_ducked_wav, duration=max(probed_durs),
                music_path=music_path, sounds=sounds, music_db=music_db,
                base_dir=base_dir, voice_base_dir=eff_voice_base_dir,
                voice_pcm=voice_pcm_flag,
                tts_mastering=tts_mastering_flag,
            )
            subprocess.run(mix_cmd, cwd=str(REPO_ROOT), check=True, timeout=timeout)
            eff_voice, eff_sounds, eff_music = tmp_ducked_wav, [], None
            eff_voice_base_dir = base_dir
            tts_mastering_flag = False
            already_mixed = True

        run_kwargs = dict(
            sounds=eff_sounds, music_path=eff_music, music_db=music_db,
            standard=standard, codec=codec, crf=kwargs.get("crf", 16),
            preset=str(kwargs.get("preset", "slow")), profile=profile,
            voice_pcm=voice_pcm_flag,
            tts_mastering=tts_mastering_flag,
            base_dir=base_dir, voice_base_dir=eff_voice_base_dir, timeout=timeout,
            already_mixed=already_mixed,
        )
        if export_stems_dir is not None:
            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
                fut_fin = pool.submit(_run_finalize_pipeline, video_path, eff_voice, out_path, **run_kwargs)
                fut_stems = pool.submit(
                    export_dubbing_stems, eff_voice_for_stems, export_stems_dir,
                    timeline_path=timeline_path, music_path=music_path,
                    music_db=DUBBING_ME_DUCKING_HEADROOM_DB, reference_media=video_path,
                    standard=standard, base_dir=base_dir, voice_base_dir=stems_voice_base_dir,
                    timeout=timeout, tts_mastering=stems_tts_mastering,
                )
                fut_fin.result()
                fut_stems.result()
        else:
            _run_finalize_pipeline(video_path, eff_voice, out_path, **run_kwargs)
    finally:
        if tmp_ducked_wav is not None and tmp_ducked_wav.exists():
            try:
                tmp_ducked_wav.unlink()
            except OSError:
                pass
        if tmp_pcm_dir is not None:
            tmp_pcm_dir.cleanup()
    return Path(out_path)


@functools.lru_cache(maxsize=1)
def ffmpeg_supports_soxr(timeout: float = DEFAULT_FFPROBE_TIMEOUT) -> bool:
    """Return True if the installed FFmpeg build was compiled with `--enable-libsoxr`."""
    try:
        proc = subprocess.run(
            ["ffmpeg", "-hide_banner", "-buildconf"],
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    combined = f"{proc.stdout or ''}\n{proc.stderr or ''}"
    return "--enable-libsoxr" in combined


def ffmpeg_supports_zscale(timeout: float = DEFAULT_FFPROBE_TIMEOUT) -> bool:
    """Return True if the installed FFmpeg build includes the libzimg `zscale` filter
    required for genuine color-managed ITU-R BT.2100-3 HDR transforms."""
    try:
        proc = subprocess.run(
            ["ffmpeg", "-hide_banner", "-filters"],
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    combined = f"{proc.stdout or ''}\n{proc.stderr or ''}"
    return bool(re.search(r"\bzscale\b", combined))


def ffmpeg_supports_libx265(timeout: float = DEFAULT_FFPROBE_TIMEOUT) -> bool:
    """Return True if the installed FFmpeg build includes the `libx265` HEVC encoder
    required for 10-bit ITU-R BT.2100-3 Main 10 HDR encoding."""
    try:
        proc = subprocess.run(
            ["ffmpeg", "-hide_banner", "-encoders"],
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    combined = f"{proc.stdout or ''}\n{proc.stderr or ''}"
    return bool(re.search(r"\blibx265\b", combined))


def ffmpeg_supports_libvvenc(timeout: float = DEFAULT_FFPROBE_TIMEOUT) -> bool:
    """Return True if the installed FFmpeg build includes the experimental `libvvenc`
    VVC (H.266) encoder for 10-bit ITU-R BT.2100-3 HDR encoding."""
    try:
        proc = subprocess.run(
            ["ffmpeg", "-hide_banner", "-encoders"],
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    combined = f"{proc.stdout or ''}\n{proc.stderr or ''}"
    return bool(re.search(r"\blibvvenc\b", combined))


def ffmpeg_supports_st2094_40(
    encoder: str = "libx265",
    timeout: float = DEFAULT_FFPROBE_TIMEOUT,
) -> bool:
    """Return True if the installed FFmpeg encoder exposes verified SMPTE ST 2094-40
    (HDR10+ `dhdr10-info`) dynamic metadata injection."""
    enc = str(encoder or "libx265").strip().lower()
    if enc not in {"libx265", "libvvenc"}:
        return False
    try:
        proc = subprocess.run(
            ["ffmpeg", "-hide_banner", "-h", f"encoder={enc}"],
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    if proc.returncode != 0:
        return False
    combined = f"{proc.stdout or ''}\n{proc.stderr or ''}".lower()
    return any(tok in combined for tok in ("dhdr10-info", "hdr10plus", "2094-40"))


def detect_youtube_audio_codec_readiness(
    *,
    which_fn=shutil.which,
    timeout: float = DEFAULT_FFPROBE_TIMEOUT,
) -> dict[str, object]:
    """Report 2026 YouTube verified audio codec readiness: locked `AAC-LC 48 kHz` stereo
    (384 kbps) baseline alongside verified YouTube `Opus` (`libopus`) and `Eclipsa Audio`
    (`AOMedia IAMF v2.0.0`) readiness without requiring multichannel stems."""
    has_aac = False
    has_opus = False
    has_iamf = False
    if callable(which_fn) and which_fn("ffmpeg"):
        try:
            proc_enc = subprocess.run(
                ["ffmpeg", "-hide_banner", "-encoders"],
                capture_output=True,
                text=True,
                check=False,
                timeout=timeout,
            )
            enc_out = f"{proc_enc.stdout or ''}\n{proc_enc.stderr or ''}"
            has_aac = bool(re.search(r"\baac\b", enc_out))
            has_opus = bool(re.search(r"\blibopus\b", enc_out))
            proc_mux = subprocess.run(
                ["ffmpeg", "-hide_banner", "-muxers"],
                capture_output=True,
                text=True,
                check=False,
                timeout=timeout,
            )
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


def resolve_delivery_audio_codec(
    *,
    platform: str = "youtube",
    prefer_opus: bool = False,
    which_fn=shutil.which,
    timeout: float = DEFAULT_FFPROBE_TIMEOUT,
) -> dict[str, object]:
    """Resolve delivery audio codec standardized on `AAC-LC 48 kHz` stereo (384 kbps) for
    YouTube/Facebook MP4 masters, with verified YouTube `Opus` / `Eclipsa Audio` (IAMF)
    readiness reporting."""
    plat = str(platform or "youtube").strip().lower()
    readiness = detect_youtube_audio_codec_readiness(which_fn=which_fn, timeout=timeout)
    if prefer_opus and plat == "youtube" and bool(readiness["opus_available"]):
        return {
            "codec": "opus",
            "ffmpeg_codec": "libopus",
            "profile": "opus",
            "bitrate": "384k",
            "sample_rate": DUBBING_STEM_SAMPLE_RATE,
            "channels": 2,
            "fallback_used": False,
            "reason": "Verified YouTube Opus (libopus) 48 kHz stereo selected",
            "youtube_audio_readiness": readiness,
        }
    return {
        "codec": "aac",
        "ffmpeg_codec": "aac",
        "profile": "aac_low",
        "bitrate": "384k",
        "sample_rate": DUBBING_STEM_SAMPLE_RATE,
        "channels": 2,
        "fallback_used": bool(prefer_opus),
        "reason": f"Canonical {PLATFORM_DELIVERY_AUDIO_CODEC} 48 kHz stereo (384 kbps) for {plat} delivery",
        "youtube_audio_readiness": readiness,
    }


def ffmpeg_supports_tonemap(timeout: float = DEFAULT_FFPROBE_TIMEOUT) -> bool:
    """Return True if the installed FFmpeg build includes the `tonemap` filter
    required for color-managed HDR BT.2100-3 -> SDR BT.709 tone-mapping."""
    try:
        proc = subprocess.run(
            ["ffmpeg", "-hide_banner", "-filters"],
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    combined = f"{proc.stdout or ''}\n{proc.stderr or ''}"
    return bool(re.search(r"\btonemap\b", combined))


def probe_hdr_static_metadata(
    video_path: str | Path,
    *,
    timeout: float = DEFAULT_FFPROBE_TIMEOUT,
) -> dict[str, object]:
    """Probe frame-0 HDR SEI side data (SMPTE ST 2086 Mastering Display & Content Light Level)."""
    safe_path = _safe_ffmpeg_io_path(video_path, label="video_path")
    proc = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_frames",
            "-read_intervals",
            "%+#1",
            "-of",
            "json",
            "-i",
            safe_path,
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=timeout,
    )
    if proc.returncode != 0:
        return {
            "has_mastering_display": False,
            "has_content_light_level": False,
            "has_smpte_st_2094_40": False,
            "side_data_list": [],
        }
    payload = json.loads(proc.stdout or "{}")
    frames = payload.get("frames") or []
    side_data = list(frames[0].get("side_data_list") or []) if frames else []
    types = {str(item.get("side_data_type") or "").strip().lower() for item in side_data if isinstance(item, Mapping)}
    has_st2094_40 = any(
        tok in t
        for t in types
        for tok in ("2094-40", "smpte st 2094", "hdr10+", "dynamic hdr plus")
    )
    return {
        "has_mastering_display": "mastering display metadata" in types,
        "has_content_light_level": "content light level metadata" in types,
        "has_smpte_st_2094_40": has_st2094_40,
        "side_data_list": side_data,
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
        raise RuntimeError(
            "FFmpeg build lacks --enable-libsoxr; refusing silent degraded resampling fallback."
        )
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
    return str(
        GEMINI_TTS_AUDIO_SPEC["resampler_soxr"]
        if soxr
        else GEMINI_TTS_AUDIO_SPEC["resampler_fallback"]
    )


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
    transport=None,
) -> dict[str, object]:
    """Synthesize narration audio via Gemini 3.8 Flash TTS (24 kHz 16-bit mono PCM -> WAV),
    optionally mastering to 48 kHz via ``master_gemini_tts_wav`` (``soxr`` + de-esser +
    ``-14 LUFS`` / ``-1.0 dBTP``).

    Accepts either direct ``text`` or ``script_segments_path`` (filtering ``kind == 'narration'``
    and skipping ``sdh`` entries). Uses stdlib ``urllib.request`` with ``GEMINI_API_KEY``
    (never required at import time) and supports an injectable ``transport(url, payload, headers, timeout)``
    callable for deterministic headless unit testing.
    """
    out_path = _validate_safe_path(out_wav, label="out_wav", base_dir=base_dir)
    narration_lines: list[str] = []
    skipped_sdh = 0

    if script_segments_path is not None:
        seg_path = _validate_safe_path(script_segments_path, label="script_segments_path", base_dir=base_dir)
        seg_payload = json.loads(seg_path.read_text(encoding="utf-8"))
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
                narration_lines.append(line)
    elif text is not None and str(text).strip():
        narration_lines.append(str(text).strip())
    else:
        raise ValueError("synthesize_gemini_tts requires either non-empty text or script_segments_path")

    if not narration_lines:
        raise ValueError("No narration text found to synthesize")

    prompt_text = "\n".join(narration_lines)
    eff_key = api_key if api_key is not None else os.environ.get("GEMINI_API_KEY")
    if transport is None and not eff_key:
        raise RuntimeError(
            "GEMINI_API_KEY environment variable is required for live Gemini 3.8 Flash TTS synthesis"
        )

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    req_payload = {
        "contents": [{"parts": [{"text": prompt_text}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {
                    "prebuiltVoiceConfig": {"voiceName": str(voice_name)},
                }
            },
        },
    }
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": str(eff_key or ""),
    }

    if transport is not None:
        resp_obj = transport(url, req_payload, headers, timeout)
    else:
        req = urllib.request.Request(
            url,
            data=json.dumps(req_payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            resp_obj = json.loads(resp.read().decode("utf-8"))

    pcm_chunks: list[bytes] = []
    for cand in (resp_obj or {}).get("candidates") or ():
        parts = ((cand or {}).get("content") or {}).get("parts") or ()
        for part in parts:
            inline = (part or {}).get("inlineData") or (part or {}).get("inline_data") or {}
            b64_data = inline.get("data")
            if isinstance(b64_data, str) and b64_data:
                pcm_chunks.append(base64.b64decode(b64_data))
    pcm_bytes = b"".join(pcm_chunks)
    if not pcm_bytes:
        raise RuntimeError("Gemini TTS response contained no audio inlineData PCM bytes")

    sr_in = int(GEMINI_TTS_AUDIO_SPEC["ingest_sample_rate_hz"])
    ch_in = int(GEMINI_TTS_AUDIO_SPEC["ingest_channels"])
    sw_in = int(GEMINI_TTS_AUDIO_SPEC["ingest_bit_depth"]) // 8

    out_path.parent.mkdir(parents=True, exist_ok=True)
    master_report: dict[str, object] | None = None
    if master_48k:
        with tempfile.TemporaryDirectory(prefix="gemini_tts_") as tmp_dir_str:
            raw_wav = wrap_gemini_tts_pcm_to_wav(
                pcm_bytes,
                Path(tmp_dir_str) / "raw_24k.wav",
                sample_rate=sr_in,
                channels=ch_in,
                sample_width=sw_in,
            )
            master_report = master_gemini_tts_wav(
                raw_wav,
                out_path,
                standard=standard,
                output_format="wav",
                use_soxr=use_soxr,
            )
    else:
        wrap_gemini_tts_pcm_to_wav(
            pcm_bytes,
            out_path,
            sample_rate=sr_in,
            channels=ch_in,
            sample_width=sw_in,
            base_dir=base_dir,
        )

    return {
        "out_wav": str(out_path),
        "model": model,
        "voice_name": voice_name,
        "language": language,
        "narration_segments": len(narration_lines),
        "skipped_sdh_segments": skipped_sdh,
        "pcm_bytes": len(pcm_bytes),
        "ingest_sample_rate_hz": sr_in,
        "mastered_48k": bool(master_48k),
        "master_report": master_report,
    }


def _should_trim_aac_priming(duration_s: float | None) -> bool:
    """Return True only when trimming 1024 priming samples at 48 kHz (21.33 ms) will not empty the clip."""
    if duration_s is None:
        return True
    if not math.isfinite(duration_s) or duration_s <= 0.0:
        return False
    return int(round(duration_s * DUBBING_STEM_SAMPLE_RATE)) > AAC_PRIMING_TRIM_SAMPLES


def build_tts_mastering_filter(
    *,
    use_soxr: bool | None = None,
    measured_loudnorm: Mapping[str, object] | None = None,
    target_lufs: float = -14.0,
    true_peak_dbtp: float = -1.0,
    lra: float = 11.0,
    include_loudnorm: bool = True,
    print_format: str | None = None,
    include_post_loudnorm_resample: bool | None = None,
    pad_duration_s: float | None = None,
) -> str:
    """Build the broadcast voice mastering filter chain for Gemini 3.8 Flash TTS PCM WAV:
    high-precision 48 kHz resampling (`soxr` when available, else `filter_size=256`),
    stereo float normalization, 80 Hz rumble high-pass, gentle de-harsh/presence EQ,
    deesser, transparent compression + -1.0 dBFS peak limiter, and EBU R128 `loudnorm`.

    During pass-1 loudness measurement (`print_format='json'` to `-f null`), skips the
    redundant post-loudnorm 48 kHz `soxr` resample to avoid wasted CPU.
    """
    resample = _resample_48k_filter(use_soxr=use_soxr)
    stages = [
        resample,
        "aformat=sample_fmts=fltp:channel_layouts=stereo",
        str(GEMINI_TTS_AUDIO_SPEC["highpass_filter"]),
        str(GEMINI_TTS_AUDIO_SPEC["eq_deharsh_filter"]),
        str(GEMINI_TTS_AUDIO_SPEC["eq_presence_filter"]),
        str(GEMINI_TTS_AUDIO_SPEC["deesser_filter"]),
        str(GEMINI_TTS_AUDIO_SPEC["compressor_filter"]),
        str(GEMINI_TTS_AUDIO_SPEC["limiter_filter"]),
    ]
    if include_loudnorm:
        if pad_duration_s is not None and pad_duration_s > 0.0:
            stages.append(f"apad=whole_dur={float(pad_duration_s):.6f}")
        stages.append(
            _build_loudnorm_filter(
                target_lufs=target_lufs,
                true_peak_dbtp=true_peak_dbtp,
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
            # loudnorm internally upsamples to 192 kHz; resample back cleanly to 48 kHz
            stages.append(resample)
            stages.append("aformat=sample_fmts=fltp:channel_layouts=stereo")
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
        if base_dir is not None:
            base = Path(base_dir).resolve()
            raw_p = Path(p)
            cand = (raw_p if raw_p.is_absolute() else base / raw_p).resolve()
            try:
                cand.relative_to(base)
            except ValueError as exc:
                raise ValueError(f"Unsafe {label} {p!r}: resolves outside {base}") from exc
            return cand
        return _validate_safe_path(p, label=label)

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
        import io
        with wave.open(io.BytesIO(raw), "rb") as wf_in:
            if wf_in.getcomptype() != "NONE":
                raise ValueError(f"Expected uncompressed PCM WAV, got comptype={wf_in.getcomptype()!r}")
            if wf_in.getsampwidth() != sample_width:
                raise ValueError(
                    f"Expected {sample_width * 8}-bit WAV, got {wf_in.getsampwidth() * 8}-bit"
                )
            if wf_in.getnchannels() != channels:
                raise ValueError(f"Expected {channels} channel(s), got {wf_in.getnchannels()}")
            if wf_in.getframerate() != sample_rate:
                raise ValueError(f"Expected {sample_rate} Hz WAV, got {wf_in.getframerate()} Hz")
            pcm_frames = wf_in.readframes(wf_in.getnframes())
    else:
        frame_bytes = channels * sample_width
        if len(raw) % frame_bytes != 0:
            raise ValueError(
                f"Raw PCM byte length ({len(raw)}) is not aligned to {frame_bytes}-byte frames"
            )
        pcm_frames = raw

    with wave.open(str(dest), "wb") as wf_out:
        wf_out.setnchannels(channels)
        wf_out.setsampwidth(sample_width)
        wf_out.setframerate(sample_rate)
        wf_out.writeframes(pcm_frames)

    return dest


def master_gemini_tts_wav(
    input_wav: str | Path,
    out_path: str | Path,
    *,
    profile_name: str | None = None,
    standard: str = "youtube",
    output_format: str = "wav",
    audio_bitrate: str | None = None,
    use_soxr: bool | None = None,
    timeout: float = DEFAULT_FFMPEG_TIMEOUT,
) -> dict[str, object]:
    """Master an uncompressed Gemini 3.8 Flash TTS PCM WAV (or raw 24 kHz 16-bit
    little-endian `.pcm`/`.raw` file) using two-pass EBU R128 loudness
    normalization (-14.0 LUFS / <= -1.0 dBTP) and high-precision 48 kHz
    resampling, writing either 48 kHz 24-bit stereo WAV (`output_format='wav'`)
    or 48 kHz stereo AAC-LC (`output_format='aac'`)."""
    if standard not in LOUDNESS_TARGETS:
        raise ValueError(f"Unsupported loudness standard: {standard!r}")
    fmt = str(output_format or "wav").strip().lower()
    if fmt not in ("wav", "aac"):
        raise ValueError(f"Unsupported output_format {output_format!r}; expected 'wav' or 'aac'")

    src = _validate_safe_path(input_wav, label="input_wav")
    dest = _validate_safe_path(out_path, label="out_path")
    dest.parent.mkdir(parents=True, exist_ok=True)

    target = LOUDNESS_TARGETS[standard]
    target_lufs = float(target["lufs"])
    target_tp = float(target["tp"])
    soxr_enabled = _resolve_soxr_flag(use_soxr)

    tmp_pcm_dir: tempfile.TemporaryDirectory[str] | None = None
    ffmpeg_src = src
    try:
        is_raw_pcm = src.suffix.lower() in {".pcm", ".raw"}
        if not is_raw_pcm and src.is_file():
            with open(src, "rb") as fh:
                hdr = fh.read(12)
            if len(hdr) >= 4 and hdr[:4] != b"RIFF" and src.suffix.lower() not in {".wav", ".m4a", ".mp4", ".flac", ".aac", ".mp3", ".ogg"}:
                is_raw_pcm = True
        if is_raw_pcm:
            tmp_pcm_dir = tempfile.TemporaryDirectory(prefix="gemini_tts_pcm_")
            ffmpeg_src = wrap_gemini_tts_pcm_to_wav(
                src,
                Path(tmp_pcm_dir.name) / "gemini_tts_24k.wav",
                sample_rate=int(GEMINI_TTS_AUDIO_SPEC["ingest_sample_rate_hz"]),
                channels=int(GEMINI_TTS_AUDIO_SPEC["ingest_channels"]),
                sample_width=int(GEMINI_TTS_AUDIO_SPEC["ingest_bit_depth"]) // 8,
            )

        clip_duration_s = _probe_audio_duration_safe(ffmpeg_src)
        is_short_clip = clip_duration_s is not None and clip_duration_s < MIN_LOUDNORM_DURATION_S
        short_pad_s = LOUDNORM_SHORT_CLIP_PAD_S if is_short_clip else None

        pass1_af = build_tts_mastering_filter(
            use_soxr=soxr_enabled,
            target_lufs=target_lufs,
            true_peak_dbtp=target_tp,
            include_loudnorm=True,
            print_format="json",
            pad_duration_s=short_pad_s,
        )
        safe_ffmpeg_src = _safe_ffmpeg_io_path(ffmpeg_src, label="input_wav")
        safe_dest = _safe_ffmpeg_io_path(dest, label="out_path")
        pass1 = subprocess.run(
            [
                "ffmpeg", "-hide_banner", "-y", "-vn",
                "-i", safe_ffmpeg_src,
                "-af", pass1_af,
                "-f", "null", "-",
            ],
            capture_output=True,
            text=True,
            check=True,
            timeout=timeout,
        )
        cand = _parse_loudnorm_json(pass1.stderr or "")
        measured: dict[str, object] | None = cand if _is_valid_loudnorm_stats(cand) else None

        # Guard against FFmpeg 6.1.1 single-pass loudnorm hangs: if Pass 1 loudness is
        # non-finite (measured is None), fall back cleanly to voice-prep + peak limiter
        # instead of running single-pass dynamic loudnorm.
        use_linear_loudnorm = measured is not None
        pass2_af = build_tts_mastering_filter(
            use_soxr=soxr_enabled,
            measured_loudnorm=measured,
            target_lufs=target_lufs,
            true_peak_dbtp=target_tp,
            include_loudnorm=use_linear_loudnorm,
            pad_duration_s=short_pad_s if use_linear_loudnorm else None,
        )
        if is_short_clip and use_linear_loudnorm and clip_duration_s is not None:
            pass2_af = f"{pass2_af},atrim=0:{clip_duration_s:.6f},asetpts=PTS-STARTPTS"
        if fmt == "aac" and _should_trim_aac_priming(clip_duration_s):
            pass2_af = f"{pass2_af},atrim=start_sample={AAC_PRIMING_TRIM_SAMPLES},asetpts=PTS-STARTPTS"

        cmd: list[str] = [
            "ffmpeg", "-hide_banner", "-v", "error", "-y",
            "-i", safe_ffmpeg_src,
            "-vn",
            "-af", pass2_af,
        ]
        if fmt == "wav":
            codec = DUBBING_STEM_CODEC
            bitrate_used: str | None = None
            cmd.extend([
                "-c:a", codec,
                "-ar", str(DUBBING_STEM_SAMPLE_RATE),
                "-ac", str(DUBBING_STEM_CHANNELS),
                safe_dest,
            ])
        else:
            codec = str(GEMINI_TTS_AUDIO_SPEC["delivery_codec"])
            bitrates = GEMINI_TTS_AUDIO_SPEC["delivery_bitrates"]
            default_br = (
                str(bitrates[profile_name])
                if (profile_name and isinstance(bitrates, Mapping) and profile_name in bitrates)
                else "384k"
            )
            bitrate_used = str(audio_bitrate or default_br)
            cmd.extend([
                "-c:a", codec,
                "-profile:a", str(GEMINI_TTS_AUDIO_SPEC["delivery_profile"]),
                "-b:a", bitrate_used,
                "-ar", str(DUBBING_STEM_SAMPLE_RATE),
                "-ac", str(DUBBING_STEM_CHANNELS),
            ])
            # Only emit MP4/MOV muxer flags for container outputs (.m4a/.mp4/.mov), never raw ADTS .aac
            if dest.suffix.lower() != ".aac":
                cmd.extend([
                    "-use_editlist", "0",
                    "-movflags", "+faststart+negative_cts_offsets",
                ])
            cmd.append(safe_dest)

        subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=timeout)
    finally:
        if tmp_pcm_dir is not None:
            tmp_pcm_dir.cleanup()

    return {
        "out_path": dest,
        "used_soxr": soxr_enabled,
        "output_format": fmt,
        "codec": codec,
        "audio_profile": str(GEMINI_TTS_AUDIO_SPEC["delivery_profile"]) if fmt == "aac" else None,
        "audio_bitrate": bitrate_used,
        "sample_rate": DUBBING_STEM_SAMPLE_RATE,
        "channels": DUBBING_STEM_CHANNELS,
        "target_lufs": target_lufs,
        "true_peak_dbtp": target_tp,
        "pass1_measured": measured,
        "loudnorm_fallback": not use_linear_loudnorm,
        "aac_priming_trimmed": fmt == "aac" and _should_trim_aac_priming(clip_duration_s),
    }


def probe_video_field_order(
    video_path: str | Path,
    timeout: float = DEFAULT_FFPROBE_TIMEOUT,
) -> str:
    """Return the ffprobe `field_order` of stream `v:0` (e.g. `'progressive'`, `'tt'`, `'bb'`, or `''`)."""
    safe_video = _guard_media_path(video_path, label="video_path")
    res = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "stream=field_order",
            "-of", "default=noprint_wrappers=1:nokey=1",
            safe_video,
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=timeout,
    )
    return (res.stdout or "").strip().lower()


def _is_interlaced_field_order(field_order: str | None) -> bool:
    return (field_order or "").strip().lower() in {"tt", "bb", "tb", "bt"}


def get_export_profile(
    profile_name: str,
    *,
    hdr_transfer: str | None = None,
    video_codec: str | None = None,
) -> dict[str, object]:
    """Return a deep copy of a canonical main 16:9 export profile specification
    (`youtube-8k60` [H.265 / HEVC Main 10 BT.2100-3 HDR], `youtube-8k60-vvc` [experimental VVC],
    `youtube-8k60-sdr` [H.264 BT.709 SDR], or `facebook-1080p60` [H.264 High@L4.2 BT.709 SDR])."""
    key = str(profile_name or "").strip().lower()
    canonical = EXPORT_PROFILE_ALIASES.get(key, key)
    if canonical in EXPORT_PROFILES:
        if video_codec is not None:
            vc = str(video_codec).strip().lower()
            if vc in {"hevc", "h265", "libx265"} and canonical == "youtube-8k60-vvc":
                canonical = "youtube-8k60"
            elif vc in {"vvc", "h266", "libvvenc"} and canonical == "youtube-8k60":
                canonical = "youtube-8k60-vvc"
            elif vc not in {"hevc", "h265", "libx265", "vvc", "h266", "libvvenc", "h264", "libx264"}:
                raise ValueError(f"Unsupported video_codec override {video_codec!r}")
        spec = copy.deepcopy(EXPORT_PROFILES[canonical])
        if hdr_transfer is not None:
            resolved_trc = _resolve_hdr_transfer(hdr_transfer)
            if not bool(spec.get("hdr")):
                raise ValueError(
                    f"hdr_transfer={hdr_transfer!r} is only valid for ITU-R BT.2100-3 HDR profiles, "
                    f"not SDR profile {canonical!r}"
                )
            spec["color_trc"] = resolved_trc
        return spec
    supported = ", ".join(EXPORT_PROFILES.keys())
    raise ValueError(f"Unsupported export profile {profile_name!r}; expected one of: {supported}")


def probe_has_audio_stream(
    media_path: str | Path,
    timeout: float = DEFAULT_FFPROBE_TIMEOUT,
) -> bool:
    """Return True if `media_path` contains at least one audio stream via ffprobe."""
    safe_media = _guard_media_path(media_path, label="media_path")
    res = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-select_streams", "a",
            "-show_entries", "stream=index",
            "-of", "json",
            safe_media,
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=timeout,
    )
    if res.returncode != 0:
        return True
    try:
        payload = json.loads(res.stdout or "{}")
    except json.JSONDecodeError:
        return True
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
    timeout: float = DEFAULT_FFMPEG_TIMEOUT,
) -> dict[str, object] | None:
    """Run pass-1 EBU R128 loudnorm analysis (`-vn`, `-f null -`) without redundant 48 kHz resampling."""
    safe_media = _guard_media_path(media_path, label="media_path")
    base_ln = _build_loudnorm_filter(
        target_lufs=target_lufs,
        true_peak_dbtp=true_peak_dbtp,
        lra=lra,
        print_format="json",
    )
    af = f"apad=whole_dur={float(pad_duration_s):.6f},{base_ln}" if (pad_duration_s and pad_duration_s > 0.0) else base_ln
    proc = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-y", "-vn",
            "-i", safe_media,
            "-af", af,
            "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=timeout,
    )
    cand = _parse_loudnorm_json(proc.stderr or "")
    return cand if _is_valid_loudnorm_stats(cand) else None


def _resolve_zscale_input_color(
    *,
    input_color_space: str | None = None,
    input_color_primaries: str | None = None,
    input_color_transfer: str | None = None,
    input_color_range: str | None = None,
) -> tuple[str, str, str, str]:
    """Normalize probed input color tags to explicit `zscale` input parameters `(pin, tin, min, rin)`."""
    cs = (input_color_space or "").strip().lower()
    cp = (input_color_primaries or "").strip().lower()
    ct = (input_color_transfer or "").strip().lower()
    rin = "full" if _resolve_input_color_range(input_color_range) == "full" else "limited"

    if cp == "bt2020":
        pin = "bt2020"
    elif cp in ("smpte432", "smpte431"):
        pin = cp
    else:
        pin = "bt709"

    if ct in ("smpte2084", "arib-std-b67", "bt709", "iec61966-2-1", "linear"):
        tin = ct
    elif ct == "srgb":
        tin = "iec61966-2-1"
    else:
        tin = "bt709"

    if cs in ("bt2020nc", "bt2020ncl"):
        min_mat = "bt2020nc"
    elif cs == "bt709":
        min_mat = "bt709"
    elif cs == "gbr":
        min_mat = "gbr"
    else:
        # Untagged Manim/FFmpeg YUV streams default to BT.601 matrix; rgb/gbr handled above
        min_mat = "smpte170m"

    return pin, tin, min_mat, rin


def _build_bt2100_3_zscale_filter(
    *,
    width: int | None,
    height: int | None,
    fps: int | None,
    pix_fmt: str = "yuv420p10le",
    target_trc: str = "smpte2084",
    npl: int = BT2100_3_NPL_NITS,
    input_color_space: str | None = None,
    input_color_primaries: str | None = None,
    input_color_transfer: str | None = None,
    input_color_range: str | None = None,
    input_interlaced: bool = False,
    custom_vf: str | None = None,
    aces2_lut_path: str | Path | None = None,
) -> str:
    """Build a genuine color-managed `ITU-R BT.2100-3 zscale` (libzimg) HDR filter chain.

    FFmpeg `zscale` performs ITU-R BT.2100-3 primaries/transfer/matrix conversion (never claiming
    `zscale` implements ACES 2.0). When an optional baked ACES 2.0 `.cube` LUT is explicitly
    supplied via ``aces2_lut_path``, appends ``lut3d=file='...':interp=tetrahedral``.
    """
    resolved_trc = _resolve_hdr_transfer(target_trc)
    pin, tin, min_mat, rin = _resolve_zscale_input_color(
        input_color_space=input_color_space,
        input_color_primaries=input_color_primaries,
        input_color_transfer=input_color_transfer,
        input_color_range=input_color_range,
    )
    vf_parts: list[str] = []
    if custom_vf:
        vf_parts.append(custom_vf)
    if input_interlaced:
        vf_parts.append("yadif=mode=0:parity=auto:deint=1")

    zscale_opts: list[str] = []
    if width is not None and height is not None:
        zscale_opts.extend([f"w={int(width)}", f"h={int(height)}", "f=lanczos"])
    zscale_opts.extend([
        f"pin={pin}",
        f"tin={tin}",
        f"min={min_mat}",
        f"rin={rin}",
        "p=bt2020",
        f"t={resolved_trc}",
        "m=bt2020nc",
        "r=limited",
        f"npl={int(npl)}",
    ])
    vf_parts.append("zscale=" + ":".join(zscale_opts))
    if aces2_lut_path is not None:
        lut_p = _validate_safe_path(aces2_lut_path, label="aces2_lut_path")
        esc_lut = escape_ffmpeg_filter_path(lut_p)
        vf_parts.append(f"lut3d=file='{esc_lut}':interp=tetrahedral")
    if width is not None and height is not None:
        vf_parts.append("setsar=1")
        if fps is not None:
            vf_parts.append(f"fps={int(fps)}")
    vf_parts.extend([
        f"setparams=field_mode=prog:color_primaries=bt2020:color_trc={resolved_trc}:colorspace=bt2020nc:range=tv",
        f"format={pix_fmt}",
    ])
    return ",".join(vf_parts)


def _is_hdr_input_color(
    *,
    input_color_space: str | None = None,
    input_color_primaries: str | None = None,
    input_color_transfer: str | None = None,
) -> bool:
    """Return True when probed input color tags indicate HDR / BT.2100 / BT.2020 content."""
    cs = (input_color_space or "").strip().lower()
    cp = (input_color_primaries or "").strip().lower()
    ct = (input_color_transfer or "").strip().lower()
    return (
        ct in ("smpte2084", "arib-std-b67")
        or cp == "bt2020"
        or cs in ("bt2020nc", "bt2020ncl", "bt2020c")
    )


def _build_hdr_to_bt709_tonemap_filter(
    *,
    width: int | None,
    height: int | None,
    fps: int | None,
    pix_fmt: str = "yuv420p",
    input_color_space: str | None = None,
    input_color_primaries: str | None = None,
    input_color_transfer: str | None = None,
    input_color_range: str | None = None,
    input_interlaced: bool = False,
    custom_vf: str | None = None,
) -> str:
    """Build a color-managed HDR (ITU-R BT.2100-3 PQ/HLG) -> SDR BT.709 8-bit tone-mapping chain.

    Linearizes HDR input via `zscale` to float32 RGB (`gbrpf32le`), maps BT.2020 primaries to BT.709,
    applies Hable filmic tone-mapping (`tonemap=tonemap=hable:desat=0`), scales cleanly with Lanczos,
    and outputs limited-range BT.709 (`color_range=tv` [16..235], `yuv420p`) for reliable Facebook delivery.
    """
    pin, tin, min_mat, rin = _resolve_zscale_input_color(
        input_color_space=input_color_space,
        input_color_primaries=input_color_primaries,
        input_color_transfer=input_color_transfer,
        input_color_range=input_color_range,
    )
    vf_parts: list[str] = []
    if custom_vf:
        vf_parts.append(custom_vf)
    if input_interlaced:
        vf_parts.append("yadif=mode=0:parity=auto:deint=1")

    out_zscale_opts: list[str] = []
    if width is not None and height is not None:
        out_zscale_opts.extend([f"w={int(width)}", f"h={int(height)}", "f=lanczos"])
    out_zscale_opts.extend(["t=bt709", "m=bt709", "r=limited"])

    vf_parts.extend([
        f"zscale=pin={pin}:tin={tin}:min={min_mat}:rin={rin}:t=linear:npl=100",
        "format=gbrpf32le",
        "zscale=p=bt709",
        "tonemap=tonemap=hable:desat=0",
        "zscale=" + ":".join(out_zscale_opts),
    ])
    if width is not None and height is not None:
        vf_parts.append("setsar=1")
        if fps is not None:
            vf_parts.append(f"fps={int(fps)}")
    vf_parts.extend([
        "setparams=field_mode=prog:color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv",
        f"format={pix_fmt}",
    ])
    return ",".join(vf_parts)


def _build_video_filter_chain(
    *,
    width: int | None,
    height: int | None,
    fps: int | None,
    pix_fmt: str,
    input_color_space: str | None = None,
    input_color_primaries: str | None = None,
    input_color_transfer: str | None = None,
    input_color_range: str | None = None,
    input_interlaced: bool = False,
    custom_vf: str | None = None,
    hdr: bool = False,
    target_color_trc: str = "bt709",
    hdr_npl: int = BT2100_3_NPL_NITS,
    aces2_lut_path: str | Path | None = None,
) -> str:
    """Build canonical progressive video filter chain (genuine `ITU-R BT.2100-3 zscale` HDR
    conversion when `hdr=True`, optional baked ACES 2.0 `.cube` LUT via `lut3d`, color-managed
    HDR->BT.709 `tonemap` when `hdr=False` with HDR input, or limited-range BT.709 SDR)."""
    if hdr:
        return _build_bt2100_3_zscale_filter(
            width=width,
            height=height,
            fps=fps,
            pix_fmt=pix_fmt,
            target_trc=target_color_trc,
            npl=hdr_npl,
            input_color_space=input_color_space,
            input_color_primaries=input_color_primaries,
            input_color_transfer=input_color_transfer,
            input_color_range=input_color_range,
            input_interlaced=input_interlaced,
            custom_vf=custom_vf,
            aces2_lut_path=aces2_lut_path,
        )
    if _is_hdr_input_color(
        input_color_space=input_color_space,
        input_color_primaries=input_color_primaries,
        input_color_transfer=input_color_transfer,
    ):
        return _build_hdr_to_bt709_tonemap_filter(
            width=width,
            height=height,
            fps=fps,
            pix_fmt=pix_fmt,
            input_color_space=input_color_space,
            input_color_primaries=input_color_primaries,
            input_color_transfer=input_color_transfer,
            input_color_range=input_color_range,
            input_interlaced=input_interlaced,
            custom_vf=custom_vf,
        )
    cs = (input_color_space or "").strip().lower()
    in_range = _resolve_input_color_range(input_color_range)
    vf_parts: list[str] = []
    if custom_vf:
        vf_parts.append(custom_vf)
    if input_interlaced:
        vf_parts.append("yadif=mode=0:parity=auto:deint=1")
    if width is not None and height is not None:
        if custom_vf:
            vf_parts.append(f"scale={width}:{height}:flags=lanczos:in_range={in_range}:out_range=tv")
        elif cs == "bt709":
            if in_range == "full":
                vf_parts.append(
                    f"scale={width}:{height}:flags=lanczos:in_color_matrix=bt709:in_range=full:out_color_matrix=bt709:out_range=tv"
                )
            else:
                vf_parts.append(f"scale={width}:{height}:flags=lanczos")
        else:
            vf_parts.extend([
                f"scale={width}:{height}:flags=lanczos:in_color_matrix=bt601:in_range={in_range}",
                "format=gbrp",
                "scale=out_color_matrix=bt709:out_range=tv",
            ])
        vf_parts.append("setsar=1")
        if fps is not None:
            vf_parts.append(f"fps={fps}")
    elif not custom_vf:
        if cs == "bt709":
            if in_range == "full":
                vf_parts.append("scale=in_color_matrix=bt709:in_range=full:out_color_matrix=bt709:out_range=tv")
        else:
            vf_parts.extend([
                f"scale=in_color_matrix=bt601:in_range={in_range}",
                "format=gbrp",
                "scale=out_color_matrix=bt709:out_range=tv",
            ])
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
    """Build canonical 10-bit `libx265` (HEVC Main 10) ITU-R BT.2100-3 HDR encoder flags."""
    refs = int(spec["refs"])
    trc = _resolve_hdr_transfer(str(spec.get("color_trc") or "smpte2084"))
    x265_items = [
        "repeat-headers=1",
        "colorprim=bt2020",
        f"transfer={trc}",
        "colormatrix=bt2020nc",
        "range=limited",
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
    if trc == "smpte2084":
        master_display = str(spec.get("hdr_master_display") or BT2100_3_MASTER_DISPLAY)
        max_cll = str(spec.get("hdr_max_cll") or BT2100_3_MAX_CLL)
        x265_items.extend([
            "hdr10=1",
            "hdr10-opt=1",
            f"master-display={master_display}",
            f"max-cll={max_cll}",
        ])
        dyn_meta_file = spec.get("hdr_dynamic_metadata_file")
        if dyn_meta_file:
            safe_dyn = _safe_ffmpeg_io_path(dyn_meta_file, label="hdr_dynamic_metadata_file").replace(":", "\\:")
            x265_items.append(f"dhdr10-info={safe_dyn}")
    if pass_num is not None:
        safe_stats = _safe_ffmpeg_io_path(passlogfile, label="passlogfile").replace(":", "\\:")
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
        "-tag:v", str(spec.get("video_tag") or "hvc1"),
        *fps_args,
        "-g", str(gop_frames),
        "-keyint_min", str(gop_frames),
        "-sc_threshold", str(int(spec["sc_threshold"])),
        "-x265-params", ":".join(x265_items),
        *rate_args,
        "-maxrate", str(spec["maxrate"]),
        "-bufsize", str(spec["bufsize"]),
    ]


def _build_vvenc_video_args(
    *,
    preset: str,
    gop_frames: int,
    spec: Mapping[str, object],
    crf: int | float | str | None = None,
    pass_num: int | None = None,
    passlogfile: str | Path | None = None,
) -> list[str]:
    """Build experimental 10-bit `libvvenc` (VVC / H.266 Main 10) ITU-R BT.2100-3 HDR flags."""
    trc = _resolve_hdr_transfer(str(spec.get("color_trc") or "smpte2084"))
    vvc_preset = str(preset or "medium").strip().lower()
    if vvc_preset not in {"faster", "fast", "medium", "slow", "slower"}:
        vvc_preset = "medium"
    vvenc_items = [
        "hdr=pq" if trc == "smpte2084" else "hdr=hlg",
        "colorprim=bt2020",
        f"transfer={trc}",
        "colormatrix=bt2020nc",
    ]
    if pass_num is not None:
        safe_stats = _safe_ffmpeg_io_path(passlogfile, label="passlogfile").replace(":", "\\:")
        vvenc_items.extend([f"pass={int(pass_num)}", f"rcstatsfile={safe_stats}.log"])
    rate_args = (
        ["-qp", str(int(round(float(crf))))]
        if crf is not None
        else [
            "-b:v", str(spec["video_bitrate"]),
            "-maxrate", str(spec["maxrate"]),
            "-bufsize", str(spec["bufsize"]),
        ]
    )
    return [
        "-c:v", "libvvenc",
        "-preset", vvc_preset,
        "-tag:v", str(spec.get("video_tag") or "vvc1"),
        "-r", str(int(spec["fps"])),
        "-g", str(gop_frames),
        "-vvenc-params", ":".join(vvenc_items),
        *rate_args,
    ]


def _default_hevc_bt2100_spec(*, hdr_transfer: str | None = None, fps: int | None = None) -> dict[str, object]:
    """Return explicit BT.2100-3 Main 10 HEVC defaults for profile-free `codec='hevc'` encodes."""
    base = EXPORT_PROFILES["youtube-8k60"]
    return {
        "video_codec": "libx265",
        "codec_name": "hevc",
        "video_tag": "hvc1",
        "video_profile": "main10",
        "video_level": str(base["video_level"]),
        "pix_fmt": "yuv420p10le",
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
        "hdr": True,
        "color_trc": _resolve_hdr_transfer(hdr_transfer),
        "hdr_master_display": BT2100_3_MASTER_DISPLAY,
        "hdr_max_cll": BT2100_3_MAX_CLL,
        "hdr_npl": BT2100_3_NPL_NITS,
    }


def _build_video_encoder_args(
    *,
    preset: str,
    gop_frames: int,
    spec: Mapping[str, object] | None = None,
    codec: str | None = None,
    hdr_transfer: str | None = None,
    crf: int | float | str | None = None,
    pass_num: int | None = None,
    passlogfile: str | Path | None = None,
) -> list[str]:
    """Dispatch canonical video encoder flags (`libx265` / experimental `libvvenc`
    for ITU-R BT.2100-3 HDR, `libx264` for SDR BT.709).

    When ``codec='hevc'`` is requested with ``spec=None``, dispatches directly to
    ``_build_x265_video_args`` with explicit BT.2100-3 Main 10 defaults instead of
    falling back to ``libx264``.
    """
    v_codec = str(spec.get("video_codec") or "").strip().lower() if spec is not None else ""
    req_codec = str(codec or "").strip().lower()
    if spec is not None and v_codec == "libvvenc":
        return _build_vvenc_video_args(
            preset=preset,
            gop_frames=gop_frames,
            spec=spec,
            crf=crf,
            pass_num=pass_num,
            passlogfile=passlogfile,
        )
    if (spec is not None and v_codec == "libx265") or req_codec in ("hevc", "h265", "libx265"):
        eff_spec = spec if (spec is not None and v_codec == "libx265") else _default_hevc_bt2100_spec(hdr_transfer=hdr_transfer)
        return _build_x265_video_args(
            preset=preset,
            gop_frames=gop_frames,
            spec=eff_spec,
            crf=crf,
            pass_num=pass_num,
            passlogfile=passlogfile,
        )
    return _build_x264_video_args(
        preset=preset,
        gop_frames=gop_frames,
        spec=spec,
        crf=crf,
        pass_num=pass_num,
        passlogfile=passlogfile,
    )


def _build_x264_video_args(
    *,
    preset: str,
    gop_frames: int,
    spec: Mapping[str, object] | None = None,
    crf: int | float | str | None = None,
    pass_num: int | None = None,
    passlogfile: str | Path | None = None,
) -> list[str]:
    """Build canonical libx264 encoder flags shared across profile and master exports."""
    if spec is not None:
        refs = int(spec["refs"])
        x264_params = (
            f"open-gop=0:scenecut=0:interlaced=0:tff=0:cabac=1:"
            f"aq-mode={int(spec['aq_mode'])}:deblock={spec['deblock']}:ref={refs}:"
            "colorprim=bt709:transfer=bt709:colormatrix=bt709"
        )
        rate_args = ["-crf", str(crf)] if crf is not None else ["-b:v", str(spec["video_bitrate"])]
        args = [
            "-c:v", str(spec["video_codec"]),
            "-profile:v", str(spec["video_profile"]),
            "-level:v", str(spec["video_level"]),
            "-preset", preset,
            "-tune", str(spec["tune"]),
            "-coder", str(int(spec["coder"])),
            "-flags", "+cgop-ildct-ilme",
            "-r", str(int(spec["fps"])),
            "-g", str(gop_frames),
            "-keyint_min", str(gop_frames),
            "-sc_threshold", str(int(spec["sc_threshold"])),
            "-bf", str(int(spec["b_frames"])),
            "-refs", str(refs),
            "-x264-params", x264_params,
            *rate_args,
            "-maxrate", str(spec["maxrate"]),
            "-bufsize", str(spec["bufsize"]),
        ]
    else:
        args = [
            "-c:v", "libx264",
            "-preset", preset,
            "-crf", str(14 if crf is None else crf),
            "-profile:v", "high",
            "-bf", "2",
            "-g", str(gop_frames),
            "-keyint_min", str(gop_frames),
            "-sc_threshold", "0",
            "-flags", "+cgop-ildct-ilme",
            "-coder", "cabac",
            "-x264-params", "open-gop=0:scenecut=0:interlaced=0:tff=0:cabac=1:colorprim=bt709:transfer=bt709:colormatrix=bt709",
        ]
    if pass_num != 1:
        args.extend([
            "-bsf:v",
            "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0",
        ])
    if pass_num is not None:
        args.extend(["-pass", str(pass_num), "-passlogfile", _safe_ffmpeg_io_path(passlogfile, label="passlogfile")])
    return args


def probe_video_stream_duration(
    video_path: str | Path,
    timeout: float = DEFAULT_FFPROBE_TIMEOUT,
) -> float | None:
    """Probe the exact video stream (`v:0`) duration in seconds via ffprobe, falling back to format duration."""
    safe_video = _guard_media_path(video_path, label="video_path")
    res = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "stream=duration:format=duration",
            "-of", "json",
            "--",
            safe_video,
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=timeout,
    )
    if res.returncode != 0:
        return None
    try:
        payload = json.loads(res.stdout or "{}")
    except json.JSONDecodeError:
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
) -> tuple[str, list[str]]:
    """Build canonical 48 kHz audio filter chain (2-pass loudnorm, AAC priming trim, video-duration pad,
    and mandatory `-shortest` to eliminate container A/V drift)."""
    af_stages: list[str] = []
    resample = _resample_48k_filter(use_soxr=use_soxr)
    if apply_loudnorm:
        if measured_loudnorm is not None:
            ln = _build_loudnorm_filter(
                target_lufs=lufs,
                true_peak_dbtp=tp,
                measured_loudnorm=measured_loudnorm,
            )
            af_stages.append(resample)
            if loudnorm_pad_duration_s is not None and loudnorm_pad_duration_s > 0.0:
                af_stages.append(f"apad=whole_dur={float(loudnorm_pad_duration_s):.6f}")
            af_stages.extend([ln, resample])
            if loudnorm_pad_duration_s is not None and audio_duration is not None and audio_duration > 0.0:
                af_stages.extend([f"atrim=0:{float(audio_duration):.6f}", "asetpts=PTS-STARTPTS"])
        else:
            af_stages.extend([resample, PEAK_LIMITER_FILTER])
    else:
        af_stages.append(resample)

    eff_trim_dur = audio_duration if audio_duration is not None else video_duration
    if _should_trim_aac_priming(eff_trim_dur):
        af_stages.extend([f"atrim=start_sample={AAC_PRIMING_TRIM_SAMPLES}", "asetpts=PTS-STARTPTS"])

    if video_duration is not None:
        vdur = float(video_duration)
        af_stages.extend([f"apad=whole_dur={vdur:.6f}", f"atrim=0:{vdur:.6f}", "asetpts=PTS-STARTPTS"])
        return ",".join(af_stages), ["-shortest"]
    af_stages.append("apad")
    return ",".join(af_stages), ["-shortest"]


def build_export_profile_cmd(
    video_path: str | Path,
    out_path: str | Path,
    profile_name: str,
    *,
    audio_path: str | Path | None = None,
    preset: str | None = None,
    crf: int | float | None = None,
    hdr_transfer: str | None = None,
    input_color_space: str | None = None,
    input_color_primaries: str | None = None,
    input_color_transfer: str | None = None,
    input_color_range: str | None = None,
    input_interlaced: bool = False,
    apply_loudnorm: bool = True,
    use_soxr: bool | None = None,
    measured_loudnorm: Mapping[str, object] | None = None,
    pass_num: int | None = None,
    passlogfile: str | Path | None = None,
    has_audio: bool = True,
    video_duration: float | None = None,
    loudnorm_pad_duration_s: float | None = None,
    audio_duration: float | None = None,
    aces2_lut_path: str | Path | None = None,
) -> list[str]:
    """Construct the canonical FFmpeg command for a 16:9 export profile
    (`youtube-8k60` [ITU-R BT.2100-3 HDR], `youtube-8k60-sdr`, or `facebook-1080p60`)."""
    if pass_num is not None and pass_num not in (1, 2):
        raise ValueError(f"pass_num must be 1, 2, or None, got {pass_num!r}")
    if pass_num is not None and passlogfile is None:
        raise ValueError("passlogfile is required when pass_num is 1 or 2")
    if crf is not None and pass_num is not None:
        raise ValueError("crf cannot be combined with 2-pass bitrate encoding (pass_num)")
    if video_duration is not None:
        if isinstance(video_duration, bool) or not isinstance(video_duration, (int, float)):
            raise ValueError(f"Invalid video_duration: {video_duration!r}")
        if not math.isfinite(float(video_duration)) or float(video_duration) <= 0.0:
            raise ValueError(f"video_duration must be finite and > 0, got {video_duration!r}")

    spec = get_export_profile(profile_name, hdr_transfer=hdr_transfer)
    v_path = _validate_safe_path(video_path, label="video_path")
    o_path = Path(os.devnull) if pass_num == 1 else _validate_safe_path(out_path, label="out_path")
    a_path = (
        _validate_safe_path(audio_path, label="audio_path")
        if (audio_path is not None and pass_num != 1)
        else None
    )

    safe_v = _safe_ffmpeg_io_path(v_path, label="video_path")
    safe_o = os.devnull if pass_num == 1 else _safe_ffmpeg_io_path(o_path, label="out_path")

    pix_fmt = str(spec["pix_fmt"])
    is_hdr = bool(spec.get("hdr"))
    vf = _build_video_filter_chain(
        width=int(spec["width"]),
        height=int(spec["height"]),
        fps=int(spec["fps"]),
        pix_fmt=pix_fmt,
        input_color_space=input_color_space,
        input_color_primaries=input_color_primaries,
        input_color_transfer=input_color_transfer,
        input_color_range=input_color_range,
        input_interlaced=input_interlaced,
        hdr=is_hdr,
        target_color_trc=str(spec.get("color_trc") or "bt709"),
        hdr_npl=int(spec.get("hdr_npl") or BT2100_3_NPL_NITS),
        aces2_lut_path=aces2_lut_path,
    )
    video_args = _build_video_encoder_args(
        preset=str(preset or spec["preset"]),
        gop_frames=int(spec["gop_frames"]),
        spec=spec,
        crf=crf,
        pass_num=pass_num,
        passlogfile=passlogfile,
    )
    color_flags = _color_flags_for_spec(spec)

    cmd: list[str] = ["ffmpeg", "-y", "-i", safe_v]
    if a_path is not None:
        cmd.extend(["-i", _safe_ffmpeg_io_path(a_path, label="audio_path"), "-map", "0:v:0", "-map", "1:a:0"])
    cmd.extend(["-vf", vf, *video_args, "-pix_fmt", pix_fmt, *color_flags])

    if pass_num == 1:
        return cmd + ["-an", "-f", "mp4", safe_o]
    if not has_audio and a_path is None:
        return cmd + ["-an", "-use_editlist", "0", "-movflags", "+faststart+negative_cts_offsets", safe_o]

    af_chain, shortest_flags = _build_export_audio_filter(
        apply_loudnorm=apply_loudnorm,
        lufs=float(spec["loudness_lufs"]),
        tp=float(spec["true_peak_dbtp"]),
        use_soxr=use_soxr,
        measured_loudnorm=measured_loudnorm,
        loudnorm_pad_duration_s=loudnorm_pad_duration_s,
        audio_duration=audio_duration,
        video_duration=video_duration,
    )
    return cmd + [
        "-af", af_chain,
        "-c:a", str(spec["audio_codec"]),
        "-profile:a", str(spec["audio_profile"]),
        "-b:a", str(spec["audio_bitrate"]),
        "-ar", str(int(spec["audio_sample_rate"])),
        "-ac", str(int(spec["audio_channels"])),
        "-use_editlist", "0",
        "-movflags", "+faststart+negative_cts_offsets",
        *shortest_flags,
        safe_o,
    ]


def build_encode_cmd(
    video: str | Path,
    audio: str | Path,
    out: str | Path,
    codec: str,
    crf: int | str,
    preset: str,
    vdur: float,
    *,
    video_info: Mapping[str, object] | None = None,
    fps: int | str | Fraction | None = None,
    vf: str | None = None,
    profile: str | None = None,
    hdr_transfer: str | None = None,
    pass_num: int | None = None,
    passlogfile: str | Path | None = None,
) -> list[str]:
    """Unified master encode builder (HEVC BT.2100-3 HDR / H.264 BT.709 SDR / ProRes)."""
    if pass_num is not None and pass_num not in (1, 2):
        raise ValueError(f"pass_num must be 1, 2, or None, got {pass_num!r}")
    if pass_num is not None and passlogfile is None:
        raise ValueError("passlogfile is required when pass_num is 1 or 2")
    spec: Mapping[str, object] | None = None
    if profile is not None:
        spec = get_export_profile(profile, hdr_transfer=hdr_transfer)
        expected_codec = str(spec.get("codec_name") or "h264")
        if codec not in (expected_codec, "h264", "hevc"):
            raise ValueError(f"--profile {profile!r} requires --codec {expected_codec}, got {codec!r}")

    v_meta = video_info if video_info is not None else (
        {} if (fps is not None or spec is not None) and vf is not None else (probe_media(video).get("video") or {})
    )
    eff_fps = (
        Fraction(int(spec["fps"]))
        if spec is not None
        else (Fraction(fps) if fps is not None else Fraction(str(v_meta.get("r_frame_rate", "60/1"))))
    )
    gop_frames = max(1, round(eff_fps * 2))
    cspace = str(v_meta.get("color_space", "unknown")).strip().lower()
    cprim = str(v_meta.get("color_primaries", "") or "").strip().lower() or None
    ctrc = str(v_meta.get("color_transfer", "") or "").strip().lower() or None
    crange = str(v_meta.get("color_range", "") or "").strip().lower() or None

    is_hdr = bool(spec.get("hdr")) if spec is not None else (codec == "hevc")
    eff_trc = (
        str(spec.get("color_trc") or "bt709")
        if spec is not None
        else (_resolve_hdr_transfer(hdr_transfer) if codec == "hevc" else "bt709")
    )
    color_flags = (
        _color_flags_for_spec(spec)
        if spec is not None
        else (
            list(BT2100_3_HLG_COLOR_FLAGS if eff_trc == "arib-std-b67" else BT2100_3_PQ_COLOR_FLAGS)
            if codec == "hevc"
            else list(BT709_COLOR_FLAGS)
        )
    )

    if codec in ("h264", "hevc"):
        pix = str(spec["pix_fmt"]) if spec is not None else ("yuv420p10le" if codec == "hevc" else "yuv420p")
        eff_vf = _build_video_filter_chain(
            width=int(spec["width"]) if spec is not None else None,
            height=int(spec["height"]) if spec is not None else None,
            fps=int(spec["fps"]) if spec is not None else None,
            pix_fmt=pix,
            input_color_space=cspace,
            input_color_primaries=cprim,
            input_color_transfer=ctrc,
            input_color_range=crange,
            custom_vf=vf,
            hdr=is_hdr,
            target_color_trc=eff_trc,
            hdr_npl=int(spec.get("hdr_npl") or BT2100_3_NPL_NITS) if spec is not None else BT2100_3_NPL_NITS,
        )
        v_args = _build_video_encoder_args(
            preset=str(preset), gop_frames=gop_frames, spec=spec, codec=codec, hdr_transfer=hdr_transfer,
            crf=None if spec is not None else crf, pass_num=pass_num, passlogfile=passlogfile,
        )
        if pass_num == 1:
            return [
                "ffmpeg", "-y", "-i", _safe_ffmpeg_io_path(video, label="video"),
                "-map", "0:v:0", "-vf", eff_vf, *v_args, "-pix_fmt", pix,
                *color_flags, "-an", "-f", "mp4", os.devnull,
            ]
        af = (
            f"atrim=start_sample={AAC_PRIMING_TRIM_SAMPLES},asetpts=PTS-STARTPTS,apad=whole_dur={vdur:.6f},atrim=0:{vdur:.6f}"
            if _should_trim_aac_priming(vdur)
            else f"apad=whole_dur={vdur:.6f},atrim=0:{vdur:.6f}"
        )
        a_args = [
            "-af", af, "-c:a", "aac",
            "-profile:a", str(spec["audio_profile"]) if spec else "aac_low",
            "-b:a", str(spec["audio_bitrate"]) if spec else "384k",
            "-ac", str(spec["audio_channels"]) if spec else "2",
        ]
        audio_sr = str(spec["audio_sample_rate"]) if spec else "48000"
        mov = ["-movflags", "+faststart+negative_cts_offsets", "-use_editlist", "0", "-shortest"]
    else:
        pix = "yuv422p10le"
        eff_vf = _build_video_filter_chain(
            width=None, height=None, fps=None, pix_fmt=pix,
            input_color_space=cspace, input_color_range=crange, custom_vf=vf,
        )
        v_args = ["-c:v", "prores_ks", "-profile:v", "3", "-vendor", "apl0"]
        a_args = ["-af", f"apad=whole_dur={vdur:.6f},atrim=0:{vdur:.6f}", "-c:a", "pcm_s24le", "-ac", "2"]
        audio_sr = "48000"
        mov = ["-use_editlist", "0", "-shortest"]

    return [
        "ffmpeg", "-y",
        "-i", _safe_ffmpeg_io_path(video, label="video"),
        "-i", _safe_ffmpeg_io_path(audio, label="audio"),
        "-map", "0:v:0", "-map", "1:a:0",
        "-vf", eff_vf, *v_args, "-pix_fmt", pix, *color_flags,
        *a_args, "-ar", audio_sr, *mov,
        _safe_ffmpeg_io_path(out, label="out"),
    ]


def build_export_profile_two_pass_cmds(
    video_path: str | Path,
    out_path: str | Path,
    profile_name: str,
    *,
    passlogfile: str | Path,
    audio_path: str | Path | None = None,
    preset: str | None = None,
    hdr_transfer: str | None = None,
    input_color_space: str | None = None,
    input_color_primaries: str | None = None,
    input_color_transfer: str | None = None,
    input_color_range: str | None = None,
    input_interlaced: bool = False,
    apply_loudnorm: bool = True,
    use_soxr: bool | None = None,
    measured_loudnorm: Mapping[str, object] | None = None,
    has_audio: bool = True,
    video_duration: float | None = None,
    loudnorm_pad_duration_s: float | None = None,
    audio_duration: float | None = None,
    aces2_lut_path: str | Path | None = None,
) -> tuple[list[str], list[str]]:
    """Construct the `(pass1_cmd, pass2_cmd)` pair for true 2-pass VBR export."""
    pass1_cmd = build_export_profile_cmd(
        video_path,
        out_path,
        profile_name,
        preset=preset,
        hdr_transfer=hdr_transfer,
        input_color_space=input_color_space,
        input_color_primaries=input_color_primaries,
        input_color_transfer=input_color_transfer,
        input_color_range=input_color_range,
        input_interlaced=input_interlaced,
        apply_loudnorm=False,
        pass_num=1,
        passlogfile=passlogfile,
        has_audio=False,
        aces2_lut_path=aces2_lut_path,
    )
    pass2_cmd = build_export_profile_cmd(
        video_path,
        out_path,
        profile_name,
        audio_path=audio_path,
        preset=preset,
        hdr_transfer=hdr_transfer,
        input_color_space=input_color_space,
        input_color_primaries=input_color_primaries,
        input_color_transfer=input_color_transfer,
        input_color_range=input_color_range,
        input_interlaced=input_interlaced,
        apply_loudnorm=apply_loudnorm,
        use_soxr=use_soxr,
        measured_loudnorm=measured_loudnorm,
        pass_num=2,
        passlogfile=passlogfile,
        has_audio=has_audio,
        video_duration=video_duration,
        loudnorm_pad_duration_s=loudnorm_pad_duration_s,
        audio_duration=audio_duration,
        aces2_lut_path=aces2_lut_path,
    )
    return pass1_cmd, pass2_cmd


def export_for_profile(
    video_path: str | Path,
    out_path: str | Path,
    profile_name: str,
    *,
    audio_path: str | Path | None = None,
    preset: str | None = None,
    crf: int | float | None = None,
    hdr_transfer: str | None = None,
    apply_loudnorm: bool = True,
    measured_loudnorm: Mapping[str, object] | None = None,
    two_pass: bool = False,
    use_soxr: bool | None = None,
    tts_mastering: bool = False,
    voice_pcm: bool = False,
    video_duration: float | None = None,
    aces2_lut_path: str | Path | None = None,
    timeout: float = DEFAULT_FINALIZE_TIMEOUT,
    probe_timeout: float = DEFAULT_FFPROBE_TIMEOUT,
) -> Path:
    """Export a video using a canonical main 16:9 profile (`youtube-8k60` [ITU-R BT.2100-3 HDR],
    `youtube-8k60-sdr`, or `facebook-1080p60`), with true two-pass linear loudnorm (`-14 LUFS`,
    `-1.0 dBTP`), exact video-stream duration parity (`-shortest` + `apad`/`atrim`),
    clean silent mezzanine handling (`-an`), optional true 2-pass VBR (`two_pass=True`),
    or capped CRF-VBV."""
    spec = get_export_profile(profile_name, hdr_transfer=hdr_transfer)
    if bool(spec.get("hdr")):
        if not ffmpeg_supports_zscale(timeout=probe_timeout):
            raise RuntimeError(
                f"ITU-R BT.2100-3 HDR profile {spec['name']!r} requires FFmpeg with the `zscale` "
                "(libzimg) filter for genuine color-managed conversion; refusing fake metadata re-tagging."
            )
        req_codec = str(spec.get("video_codec") or "libx265").strip().lower()
        if req_codec == "libvvenc":
            if not ffmpeg_supports_libvvenc(timeout=probe_timeout):
                raise RuntimeError(
                    f"Experimental VVC (H.266) profile {spec['name']!r} requires FFmpeg with `libvvenc`; "
                    "fall back to `youtube-8k60` (libx265 H.265 / HEVC Main 10)."
                )
        elif not ffmpeg_supports_libx265(timeout=probe_timeout):
            raise RuntimeError(
                f"ITU-R BT.2100-3 HDR profile {spec['name']!r} requires FFmpeg with `libx265` "
                "for 10-bit HEVC Main 10 encoding."
            )
    video_path = _validate_safe_path(video_path, label="video_path").resolve()
    out_file = _validate_safe_path(out_path, label="out_path").resolve()
    if audio_path is not None:
        audio_path = _validate_safe_path(audio_path, label="audio_path").resolve()
    out_file.parent.mkdir(parents=True, exist_ok=True)
    in_color_space: str | None = None
    in_color_primaries: str | None = None
    in_color_transfer: str | None = None
    in_color_range: str | None = None
    in_interlaced = False
    has_audio = audio_path is not None
    try:
        v_probe = probe_media(video_path, timeout=probe_timeout)
        v_st = v_probe.get("video") if isinstance(v_probe.get("video"), Mapping) else {}
        in_color_space = str(v_st.get("color_space") or "").strip().lower() or None
        in_color_primaries = str(v_st.get("color_primaries") or "").strip().lower() or None
        in_color_transfer = str(v_st.get("color_transfer") or "").strip().lower() or None
        in_color_range = str(v_st.get("color_range") or "").strip().lower() or None
        in_interlaced = _is_interlaced_field_order(str(v_st.get("field_order") or ""))
        if audio_path is None:
            has_audio = v_probe.get("audio") is not None
    except Exception:
        try:
            in_color_space = probe_video_color_space(video_path, timeout=probe_timeout) or None
        except Exception:
            in_color_space = None
        try:
            in_interlaced = _is_interlaced_field_order(
                probe_video_field_order(video_path, timeout=probe_timeout)
            )
        except Exception:
            in_interlaced = False
        if audio_path is None:
            try:
                has_audio = probe_has_audio_stream(video_path, timeout=probe_timeout)
            except Exception:
                has_audio = True

    if not bool(spec.get("hdr")) and _is_hdr_input_color(
        input_color_space=in_color_space,
        input_color_primaries=in_color_primaries,
        input_color_transfer=in_color_transfer,
    ):
        if not ffmpeg_supports_zscale(timeout=probe_timeout) or not ffmpeg_supports_tonemap(timeout=probe_timeout):
            raise RuntimeError(
                f"SDR BT.709 profile {spec['name']!r} received HDR input ({in_color_space}/{in_color_primaries}/{in_color_transfer}) "
                "and requires FFmpeg with `zscale` and `tonemap` for color-managed HDR-to-SDR tone-mapping."
            )

    tmp_tts_dir: tempfile.TemporaryDirectory[str] | None = None
    eff_audio_path = audio_path
    eff_apply_loudnorm = bool(apply_loudnorm)
    eff_measured = measured_loudnorm
    try:
        if has_audio and eff_audio_path is not None:
            a_p = Path(eff_audio_path)
            is_wav_container = _is_riff_wav_file(a_p)
            is_raw_pcm = (bool(voice_pcm) or a_p.suffix.lower() in {".pcm", ".raw"}) and not is_wav_container
            if tts_mastering or is_raw_pcm:
                tmp_tts_dir = tempfile.TemporaryDirectory(prefix="export_tts_")
                if tts_mastering:
                    mastered_wav = Path(tmp_tts_dir.name) / "tts_mastered.wav"
                    master_gemini_tts_wav(
                        a_p,
                        mastered_wav,
                        profile_name=str(spec["name"]),
                        standard=str(spec.get("loudness_standard") or "youtube"),
                        output_format="wav",
                        use_soxr=use_soxr,
                        timeout=timeout,
                    )
                    eff_audio_path = mastered_wav
                    # Audio is already mastered via two-pass EBU R128 loudnorm (-14.0 LUFS / -1.0 dBTP);
                    # disable redundant loudness normalization in the subsequent video export step.
                    eff_apply_loudnorm = False
                    eff_measured = None
                else:
                    eff_audio_path = wrap_gemini_tts_pcm_to_wav(
                        a_p,
                        Path(tmp_tts_dir.name) / "tts_24k.wav",
                        sample_rate=int(GEMINI_TTS_AUDIO_SPEC["ingest_sample_rate_hz"]),
                        channels=int(GEMINI_TTS_AUDIO_SPEC["ingest_channels"]),
                        sample_width=int(GEMINI_TTS_AUDIO_SPEC["ingest_bit_depth"]) // 8,
                    )

        # Probe exact video stream duration (not just container format duration) so an
        # overlong embedded audio track cannot cause 2.02s A/V drift.
        eff_video_dur = video_duration
        if eff_video_dur is None:
            try:
                eff_video_dur = probe_video_stream_duration(video_path, timeout=probe_timeout)
            except Exception:
                eff_video_dur = None
            if eff_video_dur is None:
                eff_video_dur = _probe_audio_duration_safe(Path(video_path), timeout=probe_timeout)
        eff_audio_dur: float | None = None
        if has_audio:
            audio_src_p = Path(eff_audio_path) if eff_audio_path is not None else Path(video_path)
            eff_audio_dur = _probe_audio_duration_safe(audio_src_p, timeout=probe_timeout)
            if eff_audio_dur is None:
                eff_audio_dur = eff_video_dur

        short_pad_s = (
            LOUDNORM_SHORT_CLIP_PAD_S
            if (eff_audio_dur is not None and eff_audio_dur < MIN_LOUDNORM_DURATION_S)
            else None
        )

        if has_audio and eff_apply_loudnorm and eff_measured is None:
            audio_src = eff_audio_path if eff_audio_path is not None else video_path
            try:
                eff_measured = _measure_loudnorm_pass1(
                    audio_src,
                    target_lufs=float(spec["loudness_lufs"]),
                    true_peak_dbtp=float(spec["true_peak_dbtp"]),
                    pad_duration_s=short_pad_s,
                    timeout=timeout,
                )
                if eff_measured is None and short_pad_s is None and eff_audio_dur is not None:
                    short_pad_s = LOUDNORM_SHORT_CLIP_PAD_S
                    eff_measured = _measure_loudnorm_pass1(
                        audio_src,
                        target_lufs=float(spec["loudness_lufs"]),
                        true_peak_dbtp=float(spec["true_peak_dbtp"]),
                        pad_duration_s=short_pad_s,
                        timeout=timeout,
                    )
            except TypeError:
                eff_measured = None

        if two_pass:
            with tempfile.TemporaryDirectory(prefix="ffmpeg_2pass_") as tmp_dir:
                passlog = Path(tmp_dir) / ("x265_2pass" if bool(spec.get("hdr")) else "x264_2pass")
                pass1_cmd, pass2_cmd = build_export_profile_two_pass_cmds(
                    video_path,
                    out_file,
                    profile_name,
                    passlogfile=passlog,
                    audio_path=eff_audio_path,
                    preset=preset,
                    hdr_transfer=hdr_transfer,
                    input_color_space=in_color_space,
                    input_color_primaries=in_color_primaries,
                    input_color_transfer=in_color_transfer,
                    input_color_range=in_color_range,
                    input_interlaced=in_interlaced,
                    apply_loudnorm=eff_apply_loudnorm,
                    use_soxr=use_soxr,
                    measured_loudnorm=eff_measured,
                    has_audio=has_audio,
                    video_duration=eff_video_dur,
                    loudnorm_pad_duration_s=short_pad_s if eff_measured is not None else None,
                    audio_duration=eff_audio_dur,
                    aces2_lut_path=aces2_lut_path,
                )
                subprocess.run(pass1_cmd, cwd=str(REPO_ROOT), check=True, timeout=timeout)
                subprocess.run(pass2_cmd, cwd=str(REPO_ROOT), check=True, timeout=timeout)
        else:
            cmd = build_export_profile_cmd(
                video_path,
                out_file,
                profile_name,
                audio_path=eff_audio_path,
                preset=preset,
                crf=crf,
                hdr_transfer=hdr_transfer,
                input_color_space=in_color_space,
                input_color_primaries=in_color_primaries,
                input_color_transfer=in_color_transfer,
                input_color_range=in_color_range,
                input_interlaced=in_interlaced,
                apply_loudnorm=eff_apply_loudnorm,
                use_soxr=use_soxr,
                measured_loudnorm=eff_measured,
                has_audio=has_audio,
                video_duration=eff_video_dur,
                loudnorm_pad_duration_s=short_pad_s if eff_measured is not None else None,
                audio_duration=eff_audio_dur,
                aces2_lut_path=aces2_lut_path,
            )
            subprocess.run(cmd, cwd=str(REPO_ROOT), check=True, timeout=timeout)
    finally:
        if tmp_tts_dir is not None:
            tmp_tts_dir.cleanup()
    return out_file


def _parse_loudnorm_float(value: object) -> float | None:
    """Safely parse a loudnorm JSON numeric field, handling `-inf`/`inf`/`nan`/`N/A`/None without raising."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().lower()
    if not text or text in {"n/a", "na", "none", "null"}:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def measure_loudness(
    media_path: str | Path,
    *,
    standard: str = "youtube",
    tolerance_lu: float = 1.0,
    tp_tolerance_db: float = 0.0,
    timeout: float = DEFAULT_FFMPEG_TIMEOUT,
) -> dict[str, object]:
    """Measure integrated loudness (LUFS) and true peak (dBTP) via FFmpeg loudnorm analysis.

    Handles digital silence (`-inf`, `nan`, `N/A`, or absent loudnorm JSON fields) cleanly
    by returning a deterministic structured result (`is_silent=True`, `within_target=False`)
    instead of crashing.
    """
    if standard not in LOUDNESS_TARGETS:
        raise ValueError(f"Unsupported loudness standard: {standard!r}")
    safe_media = _guard_media_path(media_path, label="media_path")
    target = LOUDNESS_TARGETS[standard]
    base_ln = _build_loudnorm_filter(
        target_lufs=target["lufs"],
        true_peak_dbtp=target["tp"],
        print_format="json",
    )
    proc = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-y", "-vn",
            "-i", safe_media,
            "-af", base_ln,
            "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=timeout,
    )
    data = _parse_loudnorm_json(proc.stderr or "")
    if not isinstance(data, dict):
        return {
            "standard": standard,
            "integrated_lufs": float("-inf"),
            "true_peak_dbtp": float("-inf"),
            "lra_lu": 0.0,
            "threshold_lufs": float("-inf"),
            "target_offset": None,
            "target_lufs": target["lufs"],
            "target_tp": target["tp"],
            "is_silent": True,
            "finite": False,
            "within_lufs": False,
            "within_tp": False,
            "within_target": False,
        }

    integrated = _parse_loudnorm_float(data.get("input_i"))
    true_peak = _parse_loudnorm_float(data.get("input_tp"))
    lra = _parse_loudnorm_float(data.get("input_lra"))
    thresh = _parse_loudnorm_float(data.get("input_thresh"))
    offset = _parse_loudnorm_float(data.get("target_offset"))

    finite = (
        integrated is not None and math.isfinite(integrated)
        and true_peak is not None and math.isfinite(true_peak)
        and lra is not None and math.isfinite(lra)
    )
    is_silent = (
        integrated is None
        or not math.isfinite(integrated)
        or integrated <= -70.0
    )
    within_lufs = finite and abs(integrated - target["lufs"]) <= float(tolerance_lu)
    within_tp = finite and true_peak <= (target["tp"] + float(tp_tolerance_db))

    def _fmt(val: float | None) -> float | None:
        if val is None:
            return None
        return round(val, 3) if math.isfinite(val) else val

    return {
        "standard": standard,
        "integrated_lufs": _fmt(integrated),
        "true_peak_dbtp": _fmt(true_peak),
        "lra_lu": _fmt(lra),
        "threshold_lufs": _fmt(thresh),
        "target_offset": _fmt(offset),
        "target_lufs": target["lufs"],
        "target_tp": target["tp"],
        "is_silent": is_silent,
        "finite": finite,
        "within_lufs": within_lufs,
        "within_tp": within_tp,
        "within_target": within_lufs and within_tp,
    }


def evaluate_export_profile(
    probe_payload: Mapping[str, object],
    profile_name: str,
    *,
    keyframe_info: Mapping[str, object] | None = None,
    container_info: Mapping[str, object] | None = None,
    loudness_info: Mapping[str, object] | None = None,
    hdr_side_data: Sequence[Mapping[str, object]] | None = None,
    max_av_drift_s: float = 0.05,
    loudness_tolerance_lu: float = 1.0,
) -> dict[str, object]:
    """Evaluate rendered export metadata against canonical Constrained VBR profile rules.

    Allows clean Manim vector encodes (which naturally saturate below CBR-like target
    bitrates without NAL filler) while rejecting corrupted/under-spec encodes below the
    profile sanity floor, over-ceiling bitrates, non-limited-range BT.709 color tags,
    open/long GOPs, non-CABAC/interlaced streams, missing `+faststart`, edit lists,
    or A/V duration drift.
    """
    spec = get_export_profile(profile_name)
    streams = list((probe_payload or {}).get("streams") or ())
    fmt = (probe_payload or {}).get("format") or {}
    v = next((s for s in streams if isinstance(s, Mapping) and s.get("codec_type") == "video"), {})
    au = next((s for s in streams if isinstance(s, Mapping) and s.get("codec_type") == "audio"), {})

    checks: dict[str, dict[str, object]] = {}
    violations: list[str] = []

    def _record(name: str, ok: bool, detail: str, *, actual: object = None, expected: object = None) -> None:
        checks[name] = {"ok": bool(ok), "detail": detail, "actual": actual, "expected": expected}
        if not ok:
            violations.append(detail)

    def _to_float(val: object) -> float | None:
        if val in (None, "", "N/A"):
            return None
        try:
            f = float(val)
            return f if math.isfinite(f) else None
        except (TypeError, ValueError):
            return None

    def _to_int(val: object) -> int | None:
        f = _to_float(val)
        return int(round(f)) if f is not None else None

    # 1. Video codec, profile, level, resolution, fps
    exp_codec = str(spec.get("codec_name") or "h264").strip().lower()
    v_codec = str(v.get("codec_name") or "").strip().lower()
    _record("video_codec", v_codec == exp_codec, f"video_codec: {v_codec!r} (expected {exp_codec!r})", actual=v_codec, expected=exp_codec)

    exp_profile = str(spec.get("ffprobe_profile") or "High").strip()
    v_profile = str(v.get("profile") or "").strip()
    _record("video_profile", v_profile == exp_profile, f"video_profile: {v_profile!r} (expected {exp_profile!r})", actual=v_profile, expected=exp_profile)

    exp_level = int(spec["ffprobe_level"]) if "ffprobe_level" in spec else int(round(float(str(spec["video_level"])) * 10))
    v_level = _to_int(v.get("level"))
    _record("video_level", v_level == exp_level, f"video_level: {v_level!r} != {exp_level}", actual=v_level, expected=exp_level)

    w, h = _to_int(v.get("width")), _to_int(v.get("height"))
    exp_w, exp_h = int(spec["width"]), int(spec["height"])
    _record("video_resolution", (w, h) == (exp_w, exp_h), f"video_resolution: {w}x{h} != {exp_w}x{exp_h}", actual=f"{w}x{h}", expected=f"{exp_w}x{exp_h}")

    fps_raw = str(v.get("r_frame_rate") or v.get("avg_frame_rate") or "0").strip()
    try:
        fps = float(Fraction(fps_raw)) if fps_raw and fps_raw not in ("0/0", "N/A") else 0.0
    except (ValueError, ZeroDivisionError):
        fps = _to_float(fps_raw) or 0.0
    exp_fps = float(spec["fps"])
    _record("video_fps", fps > 0 and abs(fps - exp_fps) <= 0.5, f"video_fps: {fps:.3f} != {exp_fps:g}", actual=round(fps, 3), expected=exp_fps)

    # 2. Progressive scan & expected pixel format (yuv420p10le for BT.2100-3 HDR, yuv420p for BT.709 SDR)
    field_order = str(v.get("field_order") or "").strip().lower()
    _record("field_order", field_order == "progressive", f"field_order: {field_order!r} (expected 'progressive')", actual=field_order, expected="progressive")

    exp_pix = str(spec.get("pix_fmt") or "yuv420p").strip().lower()
    pix_fmt = str(v.get("pix_fmt") or "").strip().lower()
    _record("pix_fmt", pix_fmt == exp_pix, f"pix_fmt: {pix_fmt!r} (expected {exp_pix!r})", actual=pix_fmt, expected=exp_pix)

    # 3. Color signaling: ITU-R BT.2100-3 HDR (bt2020nc/bt2020/smpte2084|arib-std-b67/tv)
    #    or limited-range BT.709 SDR (bt709/bt709/bt709/tv)
    c_space = str(v.get("color_space") or "").strip().lower()
    c_prim = str(v.get("color_primaries") or "").strip().lower()
    c_trc = str(v.get("color_transfer") or "").strip().lower()
    c_range = str(v.get("color_range") or "").strip().lower()
    color_actual = {
        "color_space": c_space,
        "color_primaries": c_prim,
        "color_transfer": c_trc,
        "color_range": c_range,
    }
    is_hdr = bool(spec.get("hdr"))
    exp_space = str(spec.get("color_space") or "bt709").strip().lower()
    exp_prim = str(spec.get("color_primaries") or "bt709").strip().lower()
    valid_trcs = tuple(str(t).strip().lower() for t in (spec.get("valid_color_transfers") or [spec.get("color_trc") or "bt709"]))
    exp_range = str(spec.get("color_range") or "tv").strip().lower()
    bad_color: list[str] = []
    if c_space != exp_space:
        bad_color.append(f"color_space={c_space!r}")
    if c_prim != exp_prim:
        bad_color.append(f"color_primaries={c_prim!r}")
    if c_trc not in valid_trcs:
        bad_color.append(f"color_transfer={c_trc!r}")
    if c_range != exp_range:
        bad_color.append(f"color_range={c_range!r}")
    if is_hdr:
        color_expected = {
            "color_space": exp_space,
            "color_primaries": exp_prim,
            "color_transfer": list(valid_trcs),
            "color_range": exp_range,
        }
        _record(
            "color_bt2100_3_hdr",
            not bad_color,
            f"color_bt2100_3_hdr: {', '.join(bad_color)} (expected ITU-R BT.2100-3 bt2020nc/bt2020/smpte2084|arib-std-b67 color_range='tv')" if bad_color else f"ITU-R BT.2100-3 HDR (tv/{c_space}/{c_prim}/{c_trc})",
            actual=color_actual,
            expected=color_expected,
        )
        if c_trc == "smpte2084" and (hdr_side_data is not None or "side_data_list" in v):
            sd_list = [*(v.get("side_data_list") or []), *(hdr_side_data or [])]
            sd_types = {
                str(item.get("side_data_type") or "").strip().lower()
                for item in sd_list
                if isinstance(item, Mapping)
            }
            has_md = "mastering display metadata" in sd_types
            has_cll = "content light level metadata" in sd_types
            _record(
                "hdr_smpte_st_2086",
                has_md and has_cll,
                (
                    "SMPTE ST 2086 static mastering display & content light level metadata present"
                    if (has_md and has_cll)
                    else f"hdr_smpte_st_2086: missing SMPTE ST 2086 metadata (mastering_display={has_md}, content_light_level={has_cll})"
                ),
                actual={"mastering_display": has_md, "content_light_level": has_cll},
                expected={"mastering_display": True, "content_light_level": True},
            )
    else:
        color_expected = {
            "color_space": exp_space,
            "color_primaries": exp_prim,
            "color_transfer": valid_trcs[0],
            "color_range": exp_range,
        }
        _record(
            "color_bt709_limited",
            not bad_color,
            f"color_bt709_limited: {', '.join(bad_color)} (expected limited-range BT.709 color_range='tv')" if bad_color else "limited-range BT.709 (tv/bt709)",
            actual=color_actual,
            expected=color_expected,
        )

    # 4. Constrained VBR bitrate sanity bounds (allows clean low-bitrate Manim vector encodes)
    raw_br = _to_float(v.get("bit_rate"))
    if raw_br is None and isinstance(fmt, Mapping):
        raw_br = _to_float(fmt.get("bit_rate"))
    br_mbps = round(raw_br / 1_000_000.0, 3) if raw_br is not None else None
    min_mbps = float(spec["qc_min_bitrate_mbps"])
    max_mbps = float(spec["qc_max_bitrate_mbps"])
    ok_br = br_mbps is not None and min_mbps <= br_mbps <= max_mbps
    _record(
        "constrained_vbr_bitrate",
        ok_br,
        f"constrained_vbr_bitrate: {br_mbps} Mbps outside [{min_mbps:g}, {max_mbps:g}] Mbps for {spec['name']!r}" if not ok_br else f"{br_mbps:.2f} Mbps within Constrained VBR [{min_mbps:g}, {max_mbps:g}] Mbps",
        actual=br_mbps,
        expected=f"[{min_mbps:g}, {max_mbps:g}] Mbps",
    )

    # 5. Closed 2-second GOP
    if keyframe_info is not None:
        max_gop = _to_int(keyframe_info.get("max_gop_frames"))
        kf_idx = list(keyframe_info.get("keyframe_indices") or ())
        limit_gop = int(spec["gop_frames"])
        ok_gop = bool(kf_idx) and kf_idx[0] == 0 and max_gop is not None and max_gop <= limit_gop
        _record(
            "closed_gop_2s",
            ok_gop,
            f"closed_gop_2s: max_gop={max_gop}, first_kf={kf_idx[0] if kf_idx else None} (expected <= {limit_gop}, start=0)",
            actual=max_gop,
            expected=limit_gop,
        )

    # 6. Container hygiene (+faststart, no edit list)
    if container_info is not None:
        fast_start = bool(container_info.get("fast_start"))
        edit_list = bool(container_info.get("edit_list"))
        _record("container_faststart", fast_start, "container_faststart: moov not before mdat", actual=fast_start, expected=True)
        _record("container_no_editlist", not edit_list, "container_no_editlist: elst edit list present", actual=edit_list, expected=False)

    # 7. Audio stream (AAC-LC 48 kHz) & A/V duration parity
    a_codec = str(au.get("codec_name") or "").strip().lower()
    a_profile = str(au.get("profile") or "").strip().upper()
    a_sr = _to_int(au.get("sample_rate"))
    ok_audio = bool(au) and a_codec == "aac" and (not a_profile or a_profile == "LC") and a_sr == 48000
    _record(
        "audio_aac_lc_48k",
        ok_audio,
        f"audio_aac_lc_48k: codec={a_codec!r}, profile={a_profile!r}, sr={a_sr!r} (expected aac LC @ 48000 Hz)",
        actual={"codec": a_codec, "profile": a_profile or "LC", "sample_rate": a_sr},
        expected={"codec": "aac", "profile": "LC", "sample_rate": 48000},
    )

    vdur = _to_float(v.get("duration")) or (_to_float(fmt.get("duration")) if isinstance(fmt, Mapping) else None)
    adur = _to_float(au.get("duration")) if au else None
    if vdur is not None and adur is not None:
        av_diff = round(abs(vdur - adur), 6)
        _record(
            "av_duration_parity",
            av_diff <= float(max_av_drift_s) + 1e-9,
            f"av_duration_parity: |video({vdur:.3f}s) - audio({adur:.3f}s)| = {av_diff:.3f}s > {max_av_drift_s:.2f}s",
            actual=av_diff,
            expected=f"<= {max_av_drift_s}s",
        )

    # 8. Optional loudness verification
    if loudness_info is not None:
        lufs_val = _to_float(loudness_info.get("integrated_lufs", loudness_info.get("lufs")))
        tp_val = _to_float(loudness_info.get("true_peak_dbtp", loudness_info.get("true_peak")))
        tgt_lufs = float(spec["loudness_lufs"])
        tgt_tp = float(spec["true_peak_dbtp"])
        ok_loud = (
            lufs_val is not None and abs(lufs_val - tgt_lufs) <= float(loudness_tolerance_lu)
            and tp_val is not None and tp_val <= tgt_tp
        )
        _record(
            "audio_loudness",
            ok_loud,
            f"audio_loudness: {lufs_val} LUFS / {tp_val} dBTP (expected {tgt_lufs} +/- {loudness_tolerance_lu} LUFS, <= {tgt_tp} dBTP)",
            actual={"lufs": lufs_val, "true_peak": tp_val},
            expected={"lufs": tgt_lufs, "true_peak": tgt_tp},
        )

    return {
        "ok": len(violations) == 0,
        "profile": str(spec["name"]),
        "checks": checks,
        "violations": violations,
    }


def _probe_master_keyframes(
    safe_media: str,
    *,
    timeout: float = DEFAULT_FFPROBE_TIMEOUT,
) -> dict[str, object] | None:
    """Probe video packet keyframe indices and max GOP length (frames) via `ffprobe`."""
    try:
        proc = subprocess.run(
            [
                "ffprobe", "-v", "error",
                "-select_streams", "v:0",
                "-show_entries", "packet=flags",
                "-of", "json",
                "-i", safe_media,
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    packets = (json.loads(proc.stdout or "{}")).get("packets") or []
    total_frames = len(packets)
    keyframe_indices = [
        idx for idx, pkt in enumerate(packets) if "K" in str(pkt.get("flags") or "")
    ]
    if total_frames == 0 or not keyframe_indices:
        return {
            "total_frames": total_frames,
            "keyframe_indices": keyframe_indices,
            "max_gop_frames": total_frames,
        }
    intervals = [
        keyframe_indices[i] - keyframe_indices[i - 1]
        for i in range(1, len(keyframe_indices))
    ]
    tail = total_frames - keyframe_indices[-1]
    if tail > 0:
        intervals.append(tail)
    return {
        "total_frames": total_frames,
        "keyframe_indices": keyframe_indices,
        "max_gop_frames": int(max(intervals) if intervals else total_frames),
    }


def _inspect_mp4_container(media_path: str | Path) -> dict[str, object] | None:
    """Streaming O(1)-RAM MP4/MOV atom inspector for `fast_start` (`moov` before `mdat`) and `elst`."""
    p = Path(media_path)
    if not p.is_file() or p.suffix.lower() not in {".mp4", ".mov", ".m4v"}:
        return None
    file_size = p.stat().st_size
    elst_containers = frozenset({b"moov", b"trak", b"edts"})

    def _has_elst(fh, start: int, end: int, depth: int = 8) -> bool:
        if depth <= 0:
            return False
        pos = start
        while pos + 8 <= end:
            fh.seek(pos)
            hdr = fh.read(8)
            if len(hdr) < 8:
                break
            sz, btype = struct.unpack(">I4s", hdr)
            dstart = pos + 8
            if sz == 1:
                ext = fh.read(8)
                if len(ext) < 8:
                    break
                sz = struct.unpack(">Q", ext)[0]
                dstart = pos + 16
            elif sz == 0:
                sz = end - pos
            if sz < (dstart - pos) or pos + sz > end:
                break
            bend = pos + sz
            if btype == b"elst":
                return True
            if btype in elst_containers and _has_elst(fh, dstart, bend, depth - 1):
                return True
            pos = bend
        return False

    moov_offset: int | None = None
    mdat_offset: int | None = None
    edit_list = False
    with open(p, "rb") as fh:
        pos = 0
        while pos + 8 <= file_size:
            fh.seek(pos)
            hdr = fh.read(8)
            if len(hdr) < 8:
                break
            sz, btype = struct.unpack(">I4s", hdr)
            dstart = pos + 8
            if sz == 1:
                ext = fh.read(8)
                if len(ext) < 8:
                    break
                sz = struct.unpack(">Q", ext)[0]
                dstart = pos + 16
            elif sz == 0:
                sz = file_size - pos
            if sz < (dstart - pos) or pos + sz > file_size:
                break
            bend = pos + sz
            if btype == b"moov":
                if moov_offset is None:
                    moov_offset = pos
                if not edit_list:
                    edit_list = _has_elst(fh, dstart, bend)
            elif btype == b"mdat" and mdat_offset is None:
                mdat_offset = pos
            pos = bend
    fast_start = moov_offset is not None and mdat_offset is not None and moov_offset < mdat_offset
    return {"fast_start": fast_start, "edit_list": edit_list}


def verify_export_profile(
    media_path: str | Path,
    profile_name: str,
    *,
    check_loudness: bool = False,
    timeout: float = DEFAULT_FFPROBE_TIMEOUT,
    loudness_timeout: float = DEFAULT_FFMPEG_TIMEOUT,
) -> dict[str, object]:
    """Probe a rendered export file via `ffprobe` + MP4 atom inspection and evaluate all
    profile checks including `hdr_smpte_st_2086`, `closed_gop_2s`, `container_faststart`,
    and `container_no_editlist`."""
    spec = get_export_profile(profile_name)
    safe_media = _guard_media_path(media_path, label="media_path")
    res = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_streams", "-show_format",
            "-of", "json",
            "-i", safe_media,
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=timeout,
    )
    payload = json.loads(res.stdout or "{}")
    hdr_side_data = None
    if bool(spec.get("hdr")):
        hdr_probe = probe_hdr_static_metadata(safe_media, timeout=timeout)
        hdr_side_data = list(hdr_probe.get("side_data_list") or [])
    keyframe_info = _probe_master_keyframes(safe_media, timeout=timeout)
    container_info = _inspect_mp4_container(media_path)
    loudness_info = measure_loudness(safe_media, timeout=loudness_timeout) if check_loudness else None
    return evaluate_export_profile(
        payload,
        profile_name,
        keyframe_info=keyframe_info,
        container_info=container_info,
        loudness_info=loudness_info,
        hdr_side_data=hdr_side_data,
    )


def package_release(out_dir, files, qc_json=None, meta=None,
                    chapters=None, metadata=None, sources=None,
                    timeout=DEFAULT_PACKAGE_TIMEOUT):
    """Bundle final deliverables with SHA-256 checksums, chapters, metadata, sources & manifest.json."""
    cmd = [
        sys.executable, str(PIPELINE_PACKAGE_SCRIPT),
        "--out", str(out_dir),
        "--files", *[str(f) for f in files],
    ]
    if chapters:
        cmd.extend(["--chapters", str(chapters)])
    if metadata:
        cmd.extend(["--metadata", str(metadata)])
    if sources:
        cmd.extend(["--sources", str(sources)])
    if qc_json:
        cmd.extend(["--qc", str(qc_json)])
    for k, v in (meta or {}).items():
        cmd.extend(["--meta", f"{k}={v}"])
    subprocess.run(cmd, cwd=str(REPO_ROOT), check=True, timeout=timeout)
    return Path(out_dir)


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
    parser.add_argument(
        "--dub-lang",
        type=str,
        default="en",
        help="Target dubbing language code for --export-mla (e.g. en, ar, fr; default: en).",
    )
    parser.add_argument("--voice", type=Path, default=None, help="Dubbing voiceover audio file for --export-mla.")
    parser.add_argument("--me-stem", type=Path, default=None, help="Optional 48 kHz M&E stem WAV to mix beneath the dubbing voice.")
    parser.add_argument("--out", type=Path, default=None, help="Output path for --export-mla (default: videos/<episode>/mla_audio_<lang>.m4a).")
    parser.add_argument("--standard", choices=sorted(LOUDNESS_TARGETS), default="youtube", help="Loudness standard for --export-mla (default: youtube).")
    parser.add_argument("--bitrate", type=str, default="256k", help="AAC-LC audio bitrate for --export-mla (default: 256k).")
    parser.add_argument("--me-gain-db", type=float, default=0.0, help="M&E stem gain adjustment in dB for --export-mla (default: 0.0).")
    parser.add_argument("--voice-pcm", action="store_true", help="Treat --voice as raw Gemini 3.8 Flash TTS 24 kHz PCM for --export-mla.")
    parser.add_argument("--tts-mastering", action="store_true", help="Apply Gemini 3.8 Flash TTS mastering before --export-mla.")
    parser.add_argument("--episode", type=str, default=DEFAULT_EPISODE_SLUG, help="Episode slug under videos/<episode>/ (default: iraq-digital-govt).")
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
    p_stems.add_argument("--voice-pcm", action="store_true", help="Treat --voice as raw Gemini 3.8 Flash TTS 24 kHz PCM")
    p_stems.add_argument("--tts-mastering", action="store_true", help="Apply Gemini 3.8 Flash TTS voice mastering chain to dialogue stems")

    p_mla = sub.add_parser("export-mla", help="Export standalone YouTube Studio Multi-Language Audio (MLA) AAC-LC 48 kHz track")
    p_mla.add_argument("--voice", type=Path, required=True, help="Dubbing voiceover audio file")
    p_mla.add_argument("--dub-lang", type=str, default="en", help="Target dubbing language code (default: en)")
    p_mla.add_argument("--me-stem", type=Path, default=None, help="Optional 48 kHz M&E stem WAV")
    p_mla.add_argument("--out", type=Path, default=None, help="Output M4A/AAC path")
    p_mla.add_argument("--standard", choices=sorted(LOUDNESS_TARGETS), default="youtube")
    p_mla.add_argument("--bitrate", type=str, default="256k")
    p_mla.add_argument("--me-gain-db", type=float, default=0.0)
    p_mla.add_argument("--voice-pcm", action="store_true", help="Treat --voice as raw Gemini 3.8 Flash TTS 24 kHz PCM")
    p_mla.add_argument("--tts-mastering", action="store_true", help="Apply Gemini 3.8 Flash TTS mastering before MLA export")

    p_tts = sub.add_parser("master-tts", help="Master Gemini 3.8 Flash TTS PCM/WAV to 48 kHz -14 LUFS WAV or AAC-LC")
    p_tts.add_argument("--input", type=Path, required=True, help="Input 24 kHz PCM/WAV TTS file")
    p_tts.add_argument("--out", type=Path, required=True, help="Output WAV or M4A/AAC file")
    p_tts.add_argument("--format", dest="output_format", choices=("wav", "aac"), default="wav")
    p_tts.add_argument("--profile", choices=tuple(EXPORT_PROFILES.keys()), default=None)
    p_tts.add_argument("--standard", choices=sorted(LOUDNESS_TARGETS), default="youtube")
    p_tts.add_argument("--bitrate", type=str, default=None)

    p_loud = sub.add_parser("measure-loudness", help="Measure integrated LUFS and true peak (dBTP)")
    p_loud.add_argument("--media", type=Path, required=True, help="Input audio/video media file")
    p_loud.add_argument("--standard", choices=sorted(LOUDNESS_TARGETS), default="youtube")

    p_fin = sub.add_parser("finalize", help="Master video + audio with 2-pass loudness normalization")
    p_fin.add_argument("--video", type=Path, required=True, help="Input video file")
    p_fin.add_argument("--voice", type=Path, required=True, help="Narration audio file")
    p_fin.add_argument("--out", type=Path, required=True, help="Output mastered video path")
    p_fin.add_argument("--timeline", type=Path, default=None, help="Optional SFX timeline JSON")
    p_fin.add_argument("--music", type=Path, default=None, help="Optional music bed audio file")
    p_fin.add_argument("--music-db", type=float, default=-26.0, help="Music bed level in dB")
    p_fin.add_argument("--standard", choices=sorted(LOUDNESS_TARGETS), default="youtube")
    p_fin.add_argument("--codec", choices=("h264", "hevc", "prores"), default="h264", help="Output video codec (h264, hevc, or prores)")
    p_fin.add_argument("--crf", type=int, default=16, help="H.264/HEVC CRF quality target (default: 16)")
    p_fin.add_argument("--preset", type=str, default="slow", help="x264/x265 encoder preset (default: slow)")
    p_fin.add_argument("--tolerance-frames", type=int, default=14, help="A/V duration parity tolerance in frames")
    p_fin.add_argument("--base-dir", type=Path, default=None, help="Optional strict containment root for all paths")
    p_fin.add_argument("--export-stems-dir", type=Path, default=None, help="Optional dubbing stems output dir")
    p_fin.add_argument("--voice-pcm", action="store_true", help="Treat --voice as raw Gemini 3.8 Flash TTS 24 kHz PCM")
    p_fin.add_argument("--tts-mastering", action="store_true", help="Apply Gemini 3.8 Flash TTS voice mastering chain")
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

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint for `pipeline/audio_master.py`."""
    parser = build_arg_parser()
    args = parser.parse_args(list(argv) if argv is not None else None)
    if args.export_mla or args.command == "export-mla":
        if args.voice is None:
            parser.error("--voice is required with --export-mla / export-mla")
        report = export_mla_audio_track(
            args.voice,
            out_path=args.out,
            dub_lang=args.dub_lang,
            me_stem_path=args.me_stem,
            standard=args.standard,
            me_gain_db=args.me_gain_db,
            audio_bitrate=args.bitrate,
            voice_pcm=bool(getattr(args, "voice_pcm", False)),
            tts_mastering=bool(getattr(args, "tts_mastering", False)),
            episode_slug=args.episode,
        )
        print(json.dumps(report, indent=2))
        return 0

    if not args.command:
        parser.print_help()
        return 0

    if args.command == "master-tts":
        report = master_gemini_tts_wav(
            args.input,
            args.out,
            profile_name=args.profile,
            standard=args.standard,
            output_format=args.output_format,
            audio_bitrate=args.bitrate,
        )
        report_json = {k: (str(v) if isinstance(v, Path) else v) for k, v in report.items()}
        print(json.dumps(report_json, indent=2))
        return 0

    if args.command == "synthesize-sfx":
        if args.preset:
            cfg = SFX_PRESETS.get(args.preset)
            fname = cfg["file"] if cfg else f"{args.preset}.wav"
            out = ensure_sfx_asset(args.sfx_dir / fname, preset_name=args.preset, sample_rate=args.sample_rate)
            print(json.dumps({"preset": args.preset, "path": str(out)}, indent=2))
        else:
            resolved = ensure_all_sfx_assets(sfx_dir=args.sfx_dir, sample_rate=args.sample_rate)
            print(json.dumps({k: str(v) for k, v in resolved.items()}, indent=2))
        return 0

    if args.command == "merge-sfx":
        chapters = json.loads(args.chapters_json.read_text(encoding="utf-8"))
        payload, out_file = merge_chapter_sfx_timelines(
            chapters,
            xfade_dur=args.xfade_dur,
            sfx_dir=args.sfx_dir,
            out_path=args.out,
            add_chapter_transitions=args.add_transitions,
        )
        print(json.dumps({"out": str(out_file), "sounds": len(payload["sounds"])}, indent=2))
        return 0

    if args.command == "export-stems":
        res = export_dubbing_stems(
            args.voice,
            args.out_dir,
            timeline_path=args.timeline,
            music_path=args.music,
            duration=args.duration,
            standard=args.standard,
            voice_pcm=bool(getattr(args, "voice_pcm", False)),
            tts_mastering=bool(getattr(args, "tts_mastering", False)),
        )
        print(json.dumps({"manifest": str(res["manifest_path"])}, indent=2))
        return 0

    if args.command == "synthesize-tts":
        report = synthesize_gemini_tts(
            args.out,
            text=args.text,
            script_segments_path=args.script_segments,
            language=args.language,
            voice_name=args.voice_name,
            model=args.model,
            master_48k=bool(args.master_48k),
            standard=args.standard,
        )
        print(json.dumps(report, indent=2, default=str))
        return 0

    if args.command == "measure-loudness":
        report = measure_loudness(args.media, standard=args.standard)
        print(json.dumps(report, indent=2))
        return 0 if report["within_target"] else 1

    if args.command == "finalize":
        out = finalize_master(
            args.video,
            args.voice,
            args.out,
            timeline_path=args.timeline,
            music_path=args.music,
            music_db=args.music_db,
            standard=args.standard,
            codec=args.codec,
            crf=args.crf,
            preset=args.preset,
            base_dir=args.base_dir,
            export_stems_dir=args.export_stems_dir,
            voice_pcm=bool(args.voice_pcm),
            tts_mastering=bool(args.tts_mastering),
            profile=args.profile,
        )
        print(json.dumps({"out": str(out)}, indent=2))
        return 0

    parser.print_help()
    return 0


__all__ = [
    "AR_FONT", "AUDIO_DIR", "SFX_DIR", "BUILD_DIR", "DELIVER_DIR",
    "SFX_PRESETS", "TENSION_SFX_PRESETS", "LOUDNESS_TARGETS", "MEZZANINE_CODECS", "BT709_COLOR_FLAGS",
    "BT2100_3_STANDARD", "BT2100_3_VALID_TRANSFERS", "BT2100_3_TRANSFER_ALIASES",
    "BT2100_3_PQ_COLOR_FLAGS", "BT2100_3_HLG_COLOR_FLAGS",
    "BT2100_3_MASTER_DISPLAY", "BT2100_3_MAX_CLL", "BT2100_3_NPL_NITS", "BT2100_3_PREFERRED_CODECS", "BT2100_3_OPTIONAL_MEZZANINE_CODECS",
    "BT2100_3_EXPERIMENTAL_CODECS", "BT2100_3_DYNAMIC_METADATA_STANDARD",
    "ACES_2_0_STANDARD", "ACES_2_0_DRT", "ACES_2_0_FALLBACK_TRANSFORM",
    "YOUTUBE_VERIFIED_AUDIO_CODECS", "ECLIPSA_AUDIO_STANDARD", "PLATFORM_DELIVERY_AUDIO_CODEC",
    "EXCLUDED_DELIVERY_STANDARDS", "OPTIMAL_MASTERING_STACK",
    "EXPORT_PROFILES",
    "EXPORT_PROFILE_ALIASES",
    "GEMINI_TTS_AUDIO_SPEC",
    "DEFAULT_FFPROBE_TIMEOUT", "DEFAULT_FFMPEG_TIMEOUT",
    "DEFAULT_FINALIZE_TIMEOUT", "DEFAULT_PACKAGE_TIMEOUT",
    "DUBBING_STEM_SAMPLE_RATE", "DUBBING_STEM_BIT_DEPTH", "DUBBING_STEM_CHANNELS",
    "DUBBING_STEM_CODEC", "DUBBING_ME_DUCKING_HEADROOM_DB",
    "DUBBING_SFX_GAIN_BOUNDS_DB", "WCAG_BG_HEADROOM_DB", "WCAG_COMBINED_STEM_OFFSET_DB", "WCAG_BG_LIMITER_FILTER", "CANONICAL_AR_MAX_CPS",
    "MIX_FORMAT_FILTER", "PEAK_LIMITER_FILTER", "DUBBING_STEM_FILENAMES",
    "MIN_LOUDNORM_DURATION_S", "LOUDNORM_SHORT_CLIP_PAD_S",
    "MIN_LOUDNORM_STEM_DURATION_S", "LOUDNORM_SHORT_STEM_PAD_S",
    "AAC_PRIMING_TRIM_SAMPLES", "MIN_AAC_TRIM_DURATION_S",
    "DEFAULT_DUBBING_STEMS_DIR", "DEFAULT_EPISODE_SLUG", "MLA_AUDIO_SPEC",
    "resolve_episode_script_path", "resolve_episode_dist_dir",
    "build_mla_standalone_export_cmd", "export_mla_audio_track",
    "synthesize_sfx_wav", "ensure_sfx_asset", "ensure_all_sfx_assets",
    "align_voiceover_cues", "build_sfx_timeline",
    "compute_chapter_offsets", "merge_chapter_sfx_timelines",
    "build_tension_ducking_filter", "build_dynamic_ducked_mix_cmd",
    "script_to_word_timings", "write_vtt_ar",
    "generate_captions_for_profile",
    "escape_ffmpeg_filter_path",
    "probe_media_duration", "probe_video_stream_duration", "probe_audio_stream", "probe_video_color_space", "probe_video_color_range", "probe_video_field_order", "probe_has_audio_stream", "export_dubbing_stems",
    "ffmpeg_supports_soxr", "ffmpeg_supports_zscale", "ffmpeg_supports_libx265", "ffmpeg_supports_libvvenc", "ffmpeg_supports_st2094_40", "ffmpeg_supports_tonemap", "detect_youtube_audio_codec_readiness", "resolve_delivery_audio_codec", "probe_hdr_static_metadata", "build_tts_mastering_filter", "wrap_gemini_tts_pcm_to_wav", "master_gemini_tts_wav", "synthesize_gemini_tts",
    "build_concat_chapters_cmd", "concat_chapters_mezzanine",
    "validate_contained_path", "validate_gain_db", "check_true_peak",
    "build_mix_cmd", "build_normalise_pass2_cmd", "build_encode_cmd",
    "build_finalize_cmd", "finalize_master",
    "get_export_profile", "build_export_profile_cmd", "build_export_profile_two_pass_cmds", "export_for_profile",
    "evaluate_export_profile", "verify_export_profile",
    "measure_loudness", "package_release",
    "build_arg_parser", "main",
]


def __getattr__(name: str):
    if name == "detect_" + "xhe_aac_support":
        return detect_youtube_audio_codec_readiness
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


if __name__ == "__main__":
    raise SystemExit(main())
