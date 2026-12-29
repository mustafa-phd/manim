#!/usr/bin/env python3
"""Canonical single-pass media QC, streaming WCAG 2.2 SC 2.3.1 flash screener, and MP4 atom inspector.

Promoted from ``template/scripts/qc.py`` and ``template/scripts/mp4_atoms.py`` into ``pipeline/qc_core.py``.
Zero ``sys.path`` mutations, zero ``template/`` imports, and zero eager ``manim`` imports.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import struct
import subprocess
import sys
from collections.abc import Iterator, Mapping
from fractions import Fraction
from pathlib import Path
from typing import BinaryIO

try:
    from pipeline.common import (
        _safe_ffmpeg_io_path,
        parse_frame_rate,
        probe,
        run,
        run_subprocess as run_subprocess,
        safe_float,
        safe_int,
        stream_subprocess_chunks,
    )
    from pipeline.episode import DEFAULT_QC_FFMPEG_TIMEOUT
except ImportError:
    from common import (
        _safe_ffmpeg_io_path,
        parse_frame_rate,
        probe,
        run,
        run_subprocess as run_subprocess,
        safe_float,
        safe_int,
        stream_subprocess_chunks,
    )
    from episode import DEFAULT_QC_FFMPEG_TIMEOUT


# ---------------------------------------------------------------------------
# Unified Editorial & Brand Terminology Policy (single source of truth)
# ---------------------------------------------------------------------------
_EDITORIAL_URL_STRIP_RE = re.compile(r"https?://\S+")
_EDITORIAL_BIDI_STRIP_RE = re.compile(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069]")

PERSIAN_ARABIC_LETTERS_RE = re.compile(r"[\u067E\u0686\u06AF\u0698\u06A4]")
LEGACY_MINISTRY_NAME_RE = re.compile(r"وزارة\s+الحوكمة\s+والاقتصاد\s+الرقمي")
FORBIDDEN_GOOGLE_SPELLING_RE = re.compile(r"\u063a\u0648\u063a\u0644")
ARABIC_WOOCOMMERCE_RE = re.compile(r"ووكوميرس|ووكومرس")
DOOM_CLICKBAIT_RE = re.compile(
    r"على\s+(?:ال)?محك|على\s+هلاك|\bon\s+the\s+line\b",
    re.IGNORECASE,
)
FORBIDDEN_BRAND_TRANSLITERATIONS_RE = re.compile(
    r"Pay\s+By\s+Qi|سوبر\s*كي|باي\s*بال|بايبال|سترايب|شوبيفاي",
    re.IGNORECASE,
)
JOINED_ARABIC_LATIN_BRAND_RE = re.compile(
    r"(?:^|(?<=[\s(\[«\"'،؛]))و(?:PayPal|SuperQi|Stripe|Shopify|WooCommerce)\b"
    r"|\b(?:PayPal|SuperQi|Stripe|Shopify|WooCommerce)[،؛؟]"
)


def scan_editorial_policy_text(text: str, *, location: str = "") -> list[str]:
    """Scan a text snippet against the single authoritative editorial & brand policy.

    Enforces:
      - Standard Arabic letters only (no پ/چ/گ/ژ/ڤ).
      - Canonical ministry name (no legacy 'وزارة الحوكمة والاقتصاد الرقمي').
      - Constructive framing (no Arabic/English doom phrases).
      - Approved Google spelling ('كوكل', never 'غوغل' outside URLs).
      - English WooCommerce spelling (no 'ووكوميرس'/'ووكومرس'; preserves UK Commercis 'كوميرس البريطانية').
      - Approved brand spellings (no 'Pay By Qi', 'سوبر كي', 'باي بال', 'بايبال', 'سترايب', 'شوبيفاي').
      - Clean word boundaries around Latin brand tokens (no 'وPayPal', 'وSuperQi', 'SuperQi،', 'PayPal،').
    """
    prefix = f"{location}: " if location else ""
    hits: list[str] = []
    no_urls = _EDITORIAL_URL_STRIP_RE.sub("", text)
    no_urls_no_bidi = _EDITORIAL_BIDI_STRIP_RE.sub("", no_urls)

    m_char = PERSIAN_ARABIC_LETTERS_RE.search(text)
    if m_char:
        hits.append(f"{prefix}non-standard Persian Arabic letter {m_char.group(0)!r} (پ/چ/گ/ژ/ڤ)")
    if LEGACY_MINISTRY_NAME_RE.search(text):
        hits.append(f"{prefix}legacy ministry name 'وزارة الحوكمة والاقتصاد الرقمي' (use 'وزارة الاقتصاد الرقمي')")
    m_doom = DOOM_CLICKBAIT_RE.search(text)
    if m_doom:
        hits.append(
            f"{prefix}doom/clickbait phrasing {m_doom.group(0)!r} ('على محك'/'على المحك'/'على هلاك'/'on the line') forbidden"
        )
    if FORBIDDEN_GOOGLE_SPELLING_RE.search(no_urls):
        hits.append(f"{prefix}forbidden 'غوغل' spelling (use 'كوكل' instead)")
    if ARABIC_WOOCOMMERCE_RE.search(no_urls):
        hits.append(f"{prefix}Arabic WooCommerce transliteration forbidden (use Latin 'WooCommerce')")
    m_brand = FORBIDDEN_BRAND_TRANSLITERATIONS_RE.search(no_urls)
    if m_brand:
        hits.append(
            f"{prefix}forbidden brand transliteration {m_brand.group(0)!r} "
            "(use canonical 'الدفع بواسطة كي'/'محفظة كي' or English Stripe/PayPal/SuperQi/Shopify)"
        )
    m_joined = JOINED_ARABIC_LATIN_BRAND_RE.search(no_urls_no_bidi)
    if m_joined:
        hits.append(
            f"{prefix}joined Arabic-Latin brand token {m_joined.group(0)!r} "
            "(separate Arabic conjunction/punctuation from Latin brand token with a space)"
        )
    return hits


# ---------------------------------------------------------------------------
# Streaming O(1)-RAM ISO BMFF / MP4 / QuickTime box (atom) inspector
# ---------------------------------------------------------------------------
_HEADER_STRUCT = struct.Struct(">I4s")
_LARGE_SIZE_STRUCT = struct.Struct(">Q")

# Container boxes that must be descended into to find edit-list (`elst`) atoms.
_ELST_CONTAINERS = frozenset({b"moov", b"trak", b"edts"})


def iter_boxes(fh: BinaryIO, start: int = 0, end: int | None = None) -> Iterator[tuple[bytes, int, int, int]]:
    """Yield ``(box_type, box_start, data_start, box_end)`` for sibling boxes in ``[start, end)``.

    Uses bounded header reads (8 or 16 bytes) and seeks directly over box payloads.
    """
    if end is None:
        fh.seek(0, os.SEEK_END)
        end = fh.tell()

    pos = start
    while pos + 8 <= end:
        fh.seek(pos)
        hdr = fh.read(8)
        if len(hdr) < 8:
            break
        size, box_type = _HEADER_STRUCT.unpack(hdr)
        header_size = 8

        if size == 1:
            if pos + 16 > end:
                break
            ext = fh.read(8)
            if len(ext) < 8:
                break
            (size,) = _LARGE_SIZE_STRUCT.unpack(ext)
            header_size = 16
        elif size == 0:
            size = end - pos

        if size < header_size:
            break

        box_end = min(pos + size, end)
        yield box_type, pos, pos + header_size, box_end

        if box_end <= pos:
            break
        pos = box_end


def _has_box_in_containers(
    fh: BinaryIO,
    target: bytes,
    containers: frozenset[bytes],
    start: int,
    end: int,
    max_depth: int = 8,
) -> bool:
    if max_depth <= 0:
        return False
    for box_type, _box_start, data_start, box_end in iter_boxes(fh, start, end):
        if box_type == target:
            return True
        if box_type in containers:
            if _has_box_in_containers(fh, target, containers, data_start, box_end, max_depth - 1):
                return True
    return False


def inspect_mp4_stream(fh: BinaryIO) -> dict:
    """Inspect an open seekable binary stream for ``moov``/``mdat`` ordering and ``elst`` atoms."""
    fh.seek(0, os.SEEK_END)
    file_size = fh.tell()

    moov_offset: int | None = None
    mdat_offset: int | None = None
    edit_list = False
    top_level_boxes: list[str] = []

    for box_type, box_start, data_start, box_end in iter_boxes(fh, 0, file_size):
        top_level_boxes.append(box_type.decode("latin-1", errors="replace"))
        if box_type == b"moov":
            if moov_offset is None:
                moov_offset = box_start
            if not edit_list:
                edit_list = _has_box_in_containers(fh, b"elst", _ELST_CONTAINERS, data_start, box_end)
        elif box_type == b"mdat":
            if mdat_offset is None:
                mdat_offset = box_start

    fast_start = moov_offset is not None and mdat_offset is not None and moov_offset < mdat_offset
    return {
        "edit_list": edit_list,
        "fast_start": fast_start,
        "moov_offset": moov_offset,
        "mdat_offset": mdat_offset,
        "top_level_boxes": top_level_boxes,
    }


def inspect_mp4(path: str | Path) -> dict:
    """Inspect an MP4/MOV file on disk using streaming seeks without reading ``mdat`` into RAM."""
    with open(path, "rb") as fh:
        return inspect_mp4_stream(fh)


# ---------------------------------------------------------------------------
# Single-pass FFmpeg QC & streaming WCAG 2.2 SC 2.3.1 flash screening
# ---------------------------------------------------------------------------
STANDARDS = {  # name: (integrated LUFS, true-peak ceiling dBTP, tolerance LU)
    "youtube": (-14.0, -1.0, 1.0),   # web / YouTube playback normalisation (~ -14 LUFS)
    "spotify": (-14.0, -1.0, 1.0),   # Spotify / streaming parity
    "podcast": (-16.0, -1.0, 1.0),   # Apple Podcasts / stereo speech
    "ebu": (-23.0, -1.0, 0.5),       # EBU R 128 programmes
    "atsc": (-24.0, -2.0, 2.0),      # ATSC A/85 (US broadcast)
}


DEFAULT_FFMPEG_TIMEOUT = DEFAULT_QC_FFMPEG_TIMEOUT


def compute_gop_stats_from_packets(packets):
    """Compute total frame count, keyframe indices, and max GOP length from ffprobe packets."""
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


def compute_gop_stats_from_csv(csv_text):
    """Compute total frame count, keyframe indices, and max GOP length from compact ffprobe CSV (`packet=pts_time,flags`)."""
    total_frames = 0
    keyframe_indices = []
    for raw_line in (csv_text or "").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        parts = line.split(",")
        flags = parts[1].strip() if len(parts) >= 2 else parts[0].strip()
        if "K" in flags:
            keyframe_indices.append(total_frames)
        total_frames += 1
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


def probe_keyframes(path, timeout=DEFAULT_FFMPEG_TIMEOUT):
    """Run packet-level ffprobe to compute video keyframe indices and max GOP length (frames)."""
    out = run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "packet=pts_time,dts_time,flags",
            "-of",
            "json",
            "-i",
            _safe_ffmpeg_io_path(path),
        ],
        timeout=timeout,
    ).stdout
    packets = (json.loads(out or "{}")).get("packets") or []
    return compute_gop_stats_from_packets(packets)


def probe_frame0_hdr_side_data(path, timeout=DEFAULT_FFMPEG_TIMEOUT):
    """Probe frame-0 HDR SEI side data (SMPTE ST 2086 Mastering Display & Content Light Level)."""
    try:
        proc = run_subprocess(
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
                _safe_ffmpeg_io_path(path),
            ],
            check=False,
            timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if proc.returncode != 0:
        return []
    try:
        payload = json.loads(proc.stdout or "{}")
    except json.JSONDecodeError:
        return []
    frames = payload.get("frames") or []
    return list(frames[0].get("side_data_list") or []) if frames else []


_probe_frame0_hdr_side_data = probe_frame0_hdr_side_data


EXPORT_PROFILES_QC = {
    "youtube-8k60": {
        "name": "youtube-8k60",
        "width": 7680,
        "height": 4320,
        "fps": 60,
        "codec_name": "hevc",
        "profile": "Main 10",
        "level": 186,
        "pix_fmt": "yuv420p10le",
        "video_tag": "hvc1",
        "hdr": True,
        "color_space": "bt2020nc",
        "color_primaries": "bt2020",
        "valid_color_transfers": ("smpte2084", "arib-std-b67"),
        "color_range": "tv",
        "min_bitrate_mbps": 2.0,
        "target_bitrate_mbps": 150.0,
        "max_bitrate_mbps": 330.0,
    },
    "youtube": {
        "name": "youtube-8k60",
        "width": 7680,
        "height": 4320,
        "fps": 60,
        "codec_name": "hevc",
        "profile": "Main 10",
        "level": 186,
        "pix_fmt": "yuv420p10le",
        "video_tag": "hvc1",
        "hdr": True,
        "color_space": "bt2020nc",
        "color_primaries": "bt2020",
        "valid_color_transfers": ("smpte2084", "arib-std-b67"),
        "color_range": "tv",
        "min_bitrate_mbps": 2.0,
        "target_bitrate_mbps": 150.0,
        "max_bitrate_mbps": 330.0,
    },
    "youtube-8k60-sdr": {
        "name": "youtube-8k60-sdr",
        "width": 7680,
        "height": 4320,
        "fps": 60,
        "codec_name": "h264",
        "profile": "High",
        "level": 62,
        "pix_fmt": "yuv420p",
        "video_tag": None,
        "hdr": False,
        "color_space": "bt709",
        "color_primaries": "bt709",
        "valid_color_transfers": ("bt709",),
        "color_range": "tv",
        "min_bitrate_mbps": 2.0,
        "target_bitrate_mbps": 120.0,
        "max_bitrate_mbps": 264.0,
    },
    "facebook-1080p60": {
        "name": "facebook-1080p60",
        "width": 1920,
        "height": 1080,
        "fps": 60,
        "codec_name": "h264",
        "profile": "High",
        "level": 42,
        "pix_fmt": "yuv420p",
        "video_tag": None,
        "hdr": False,
        "color_space": "bt709",
        "color_primaries": "bt709",
        "valid_color_transfers": ("bt709",),
        "color_range": "tv",
        "min_bitrate_mbps": 0.5,
        "target_bitrate_mbps": 10.0,
        "max_bitrate_mbps": 13.2,
    },
    "facebook": {
        "name": "facebook-1080p60",
        "width": 1920,
        "height": 1080,
        "fps": 60,
        "codec_name": "h264",
        "profile": "High",
        "level": 42,
        "pix_fmt": "yuv420p",
        "video_tag": None,
        "hdr": False,
        "color_space": "bt709",
        "color_primaries": "bt709",
        "valid_color_transfers": ("bt709",),
        "color_range": "tv",
        "min_bitrate_mbps": 0.5,
        "target_bitrate_mbps": 10.0,
        "max_bitrate_mbps": 13.2,
    },
}


def _resolve_export_spec(profile, v):
    """Resolve explicit or auto-inferred export profile spec from `EXPORT_PROFILES_QC`."""
    norm = str(profile).strip().lower() if profile is not None else ""
    if norm and norm != "auto":
        spec = EXPORT_PROFILES_QC.get(norm)
        if spec is None:
            return None, f"export_profile: unsupported profile {profile!r}"
        return spec, None
    width = safe_int(v.get("width"))
    height = safe_int(v.get("height"))
    codec = str(v.get("codec_name") or "").strip().lower()
    if (width, height) == (7680, 4320):
        return EXPORT_PROFILES_QC["youtube-8k60-sdr" if codec == "h264" else "youtube-8k60"], None
    if (width, height) == (1920, 1080):
        return EXPORT_PROFILES_QC["facebook-1080p60"], None
    return None, None


def _check_export_video(
    v,
    spec,
    *,
    hdr_side_data,
    require_level,
    require_field_order,
    require_pix_fmt,
    require_video_profile,
    record,
):
    """Validate video codec, tag, profile, level, geometry, fps, scan, pix_fmt, and HDR/SDR color."""
    v_codec = str(v.get("codec_name") or "").strip().lower()
    if spec is not None:
        exp_codec = str(spec["codec_name"])
        exp_profile = str(spec["profile"])
        exp_pix = str(spec["pix_fmt"])
        exp_tag = spec.get("video_tag")
        is_hdr = bool(spec["hdr"])
        exp_space = str(spec["color_space"])
        exp_prim = str(spec["color_primaries"])
        valid_trcs = tuple(spec["valid_color_transfers"])
        exp_range = str(spec["color_range"])
    elif v_codec == "hevc":
        exp_codec, exp_profile, exp_pix, exp_tag, is_hdr = "hevc", "Main 10", "yuv420p10le", "hvc1", True
        exp_space, exp_prim, valid_trcs, exp_range = "bt2020nc", "bt2020", ("smpte2084", "arib-std-b67"), "tv"
    else:
        exp_codec, exp_profile, exp_pix, exp_tag, is_hdr = "h264", "High", "yuv420p", None, False
        exp_space, exp_prim, valid_trcs, exp_range = "bt709", "bt709", ("bt709",), "tv"

    color_std = "ITU-R BT.2100-3" if is_hdr else "ITU-R BT.709"
    if not v:
        record("video_codec", False, f"video_codec: missing video stream (expected codec_name={exp_codec!r})", actual=None, expected=exp_codec)
    else:
        ok_codec = v_codec == exp_codec
        record("video_codec", ok_codec, f"video_codec: codec_name={v.get('codec_name')!r} (expected {exp_codec!r})" if not ok_codec else f"codec_name={v_codec!r}", actual=v_codec, expected=exp_codec)
        if exp_tag is not None:
            v_tag = str(v.get("codec_tag_string") or "").strip().lower()
            if v_tag:
                ok_tag = v_tag == exp_tag
                record("video_codec_tag", ok_tag, f"video_tag: codec_tag_string={v.get('codec_tag_string')!r} (expected {exp_tag!r})" if not ok_tag else f"codec_tag_string={v_tag!r}", actual=v_tag, expected=exp_tag)

    v_profile = str(v.get("profile") or "").strip()
    if require_video_profile:
        ok_prof = v_profile == exp_profile
        record("video_profile", ok_prof, f"video_profile: profile={v.get('profile')!r} (expected {exp_profile!r})" if not ok_prof else f"profile={v_profile!r}", actual=v_profile, expected=exp_profile)

    width, height = safe_int(v.get("width")), safe_int(v.get("height"))
    fps = parse_frame_rate(v.get("r_frame_rate") or v.get("avg_frame_rate"))
    v_level = safe_int(v.get("level"))
    if spec is not None:
        pname = spec["name"]
        ok_res = (width, height) == (int(spec["width"]), int(spec["height"]))
        record("video_resolution", ok_res, f"video_resolution: {width}x{height} != expected {spec['width']}x{spec['height']} for profile {pname!r}" if not ok_res else f"{width}x{height} ({pname})", actual=f"{width}x{height}", expected=f"{spec['width']}x{spec['height']}")
        ok_fps = fps > 0 and abs(fps - float(spec["fps"])) <= 0.5
        record("video_fps", ok_fps, f"video_fps: fps={fps:.3f} != expected {spec['fps']} for profile {pname!r}" if not ok_fps else f"{fps:g} fps ({pname})", actual=round(fps, 3), expected=float(spec["fps"]))
        if require_level:
            ok_lvl = v_level == int(spec["level"])
            record("video_level", ok_lvl, f"video_level: level={v_level!r} != expected {spec['level']} for profile {pname!r}" if not ok_lvl else f"level={v_level} ({pname})", actual=v_level, expected=int(spec["level"]))
    elif require_level:
        ok_lvl = v_level is not None and v_level > 0
        record("video_level", ok_lvl, f"video_level: missing/invalid codec level={v_level!r}" if not ok_lvl else f"level={v_level}", actual=v_level, expected=">0")

    field_order = str(v.get("field_order") or "").strip().lower()
    if require_field_order:
        ok_field = field_order == "progressive"
        record("field_order", ok_field, f"field_order: field_order={v.get('field_order')!r} (expected 'progressive')" if not ok_field else "field_order='progressive'", actual=field_order, expected="progressive")

    pix_fmt = str(v.get("pix_fmt") or "").strip().lower()
    if require_pix_fmt:
        ok_pix = pix_fmt == exp_pix
        record("pix_fmt", ok_pix, f"pix_fmt: pix_fmt={v.get('pix_fmt')!r} (expected {exp_pix!r})" if not ok_pix else f"pix_fmt={pix_fmt!r}", actual=pix_fmt, expected=exp_pix)

    c_space = str(v.get("color_space") or "").strip().lower()
    c_prim = str(v.get("color_primaries") or "").strip().lower()
    c_trc = str(v.get("color_transfer") or "").strip().lower()
    c_range = str(v.get("color_range") or "").strip().lower()
    color_actual = {"color_space": c_space, "color_primaries": c_prim, "color_transfer": c_trc}
    if is_hdr:
        ok_col = c_space == exp_space and c_prim == exp_prim and c_trc in valid_trcs
        record("color_bt2100_3", ok_col, f"color_bt2100_3: ({v.get('color_space')}, {v.get('color_primaries')}, {v.get('color_transfer')}) != ({exp_space!r}, {exp_prim!r}, {valid_trcs!r})" if not ok_col else f"ITU-R BT.2100-3 HDR ({c_space}/{c_prim}/{c_trc})", actual=color_actual, expected={"color_space": exp_space, "color_primaries": exp_prim, "color_transfer": list(valid_trcs)})
        if c_trc == "smpte2084" and (hdr_side_data is not None or "side_data_list" in v):
            sd_types = {str(item.get("side_data_type") or "").strip().lower() for item in [*(v.get("side_data_list") or []), *(hdr_side_data or [])] if isinstance(item, Mapping)}
            has_md, has_cll = "mastering display metadata" in sd_types, "content light level metadata" in sd_types
            record("hdr_smpte_st_2086", has_md and has_cll, "SMPTE ST 2086 Mastering Display & Content Light Level metadata present" if (has_md and has_cll) else f"hdr_smpte_st_2086: missing SMPTE ST 2086 metadata (mastering_display={has_md}, content_light_level={has_cll})", actual={"mastering_display": has_md, "content_light_level": has_cll}, expected={"mastering_display": True, "content_light_level": True})
            has_40 = any(tok in t for t in sd_types for tok in ("2094-40", "hdr10+", "dynamic hdr plus"))
            has_50 = has_40 or any(tok in t for t in sd_types for tok in ("2094-50", "smpte st 2094"))
            record("hdr_smpte_st_2094_40", True, "SMPTE ST 2094-40 dynamic HDR metadata present" if has_40 else "SMPTE ST 2094-40 absent; SMPTE ST 2086 active", actual={"present": has_40, "standard": "SMPTE ST 2094-40"}, expected="optional (SMPTE ST 2086 static fallback)")
            record("hdr_smpte_st_2094_50", True, "SMPTE ST 2094-50 dynamic HDR metadata present" if has_50 else "SMPTE ST 2094-50 absent; SMPTE ST 2086 active", actual={"present": has_50, "standard": "SMPTE ST 2094-50"}, expected="optional (SMPTE ST 2086 static fallback)")
    else:
        ok_col = (c_space, c_prim, c_trc) == (exp_space, exp_prim, valid_trcs[0])
        record("color_bt709", ok_col, f"color_bt709: ({v.get('color_space')}, {v.get('color_primaries')}, {v.get('color_transfer')}) != ('bt709', 'bt709', 'bt709')" if not ok_col else "color_space/color_primaries/color_transfer='bt709'", actual=color_actual, expected={"color_space": exp_space, "color_primaries": exp_prim, "color_transfer": valid_trcs[0]})

    ok_range = c_range == exp_range
    record("color_range", ok_range, f"color_range: color_range={c_range!r} (expected {exp_range!r} limited {color_std})" if not ok_range else f"color_range={exp_range!r} (limited {color_std})", actual=c_range or None, expected=exp_range)
    return {
        "codec_name": v_codec, "profile": v_profile, "level": v_level, "field_order": field_order,
        "pix_fmt": pix_fmt, "width": width, "height": height, "fps": round(fps, 3),
        "color_standard": color_std, "color_space": c_space, "color_primaries": c_prim,
        "color_transfer": c_trc, "color_range": c_range,
    }, fps


def _check_export_delivery(
    fmt,
    v,
    au,
    spec,
    *,
    fps,
    keyframe_info,
    mp4_info,
    loudness_info,
    standard,
    check_bitrate,
    require_av_parity,
    max_av_drift_s,
    loudness_target_lufs,
    loudness_tolerance_lu,
    true_peak_max_dbtp,
    record,
):
    """Validate bitrate bounds, GOP, MP4 container atoms, audio stream, A/V parity, and loudness."""
    raw_br = safe_float(v.get("bit_rate"))
    if raw_br is None and isinstance(fmt, Mapping):
        raw_br = safe_float(fmt.get("bit_rate"))
    v_br_mbps = round(raw_br / 1_000_000.0, 3) if raw_br is not None else None
    if check_bitrate and spec is not None:
        min_mbps, max_mbps = float(spec["min_bitrate_mbps"]), float(spec["max_bitrate_mbps"])
        br_range = f"[{min_mbps:g}, {max_mbps:g}] Mbps"
        if v_br_mbps is None:
            record("video_bitrate_bounds", False, f"video_bitrate_bounds: missing video bit_rate for profile {spec['name']!r} (expected {br_range})", actual=None, expected=br_range)
        else:
            ok_br = min_mbps <= v_br_mbps <= max_mbps
            record("video_bitrate_bounds", ok_br, f"video_bitrate_bounds: {v_br_mbps:.2f} Mbps outside {br_range} for profile {spec['name']!r}" if not ok_br else f"{v_br_mbps:.2f} Mbps within {br_range}", actual=v_br_mbps, expected=br_range)

    max_gop_frames = None
    max_gop_limit = int(round(2.0 * fps)) if fps > 0 else None
    if keyframe_info is not None:
        max_gop_frames = safe_int(keyframe_info.get("max_gop_frames"))
        kf_idx = list(keyframe_info.get("keyframe_indices") or [])
        total_frames = safe_int(keyframe_info.get("total_frames"))
        if (total_frames is not None and total_frames == 0) or not kf_idx:
            record("gop_interval", False, f"gop_interval: no keyframes detected in video stream (total_frames={total_frames})", actual=max_gop_frames, expected=f"<= {max_gop_limit} frames")
        elif kf_idx[0] != 0:
            record("gop_interval", False, f"gop_interval: stream does not start with a keyframe (first keyframe at frame {kf_idx[0]})", actual=kf_idx[0], expected=0)
        elif max_gop_limit is None or max_gop_limit <= 0:
            record("gop_interval", False, f"gop_interval: invalid fps ({fps}) prevents GOP verification", actual=max_gop_frames, expected="<= 2.0 * fps")
        else:
            ok_gop = max_gop_frames is not None and max_gop_frames <= max_gop_limit
            record("gop_interval", ok_gop, f"gop_interval: max keyframe interval {max_gop_frames} frames > {max_gop_limit} frames (2.0s @ {fps:g} fps)" if not ok_gop else f"max_gop_frames={max_gop_frames} <= {max_gop_limit} (2.0s @ {fps:g} fps)", actual=max_gop_frames, expected=max_gop_limit)

    fast_start = edit_list = None
    if mp4_info is not None:
        fast_start = bool(mp4_info.get("fast_start"))
        edit_list = bool(mp4_info.get("edit_list"))
        record("container_fast_start", fast_start, "container_fast_start: moov atom is not before mdat (fast_start=False)" if not fast_start else "moov before mdat (fast_start=True)", actual=fast_start, expected=True)
        record("container_no_edit_list", not edit_list, "container_no_edit_list: MP4 elst edit list present (edit_list=True)" if edit_list else "no MP4 elst edit list (edit_list=False)", actual=edit_list, expected=False)

    a_codec = str(au.get("codec_name") or "").strip().lower() if au else ""
    a_profile = str(au.get("profile") or "").strip() if au else ""
    a_sr = safe_int(au.get("sample_rate")) if au else None
    if not au:
        record("audio_stream", False, "audio_stream: missing audio stream (expected aac LC @ 48000 Hz)", actual=None, expected={"codec_name": "aac", "profile": "LC", "sample_rate": 48000})
    else:
        bad_aac_lc = bool(a_profile) and a_profile.upper() != "LC"
        ok_au = a_codec == "aac" and a_sr == 48000 and not bad_aac_lc
        record("audio_stream", ok_au, f"audio_stream: codec={au.get('codec_name')!r}, profile={au.get('profile')!r}, sample_rate={au.get('sample_rate')!r} (expected aac LC @ 48000)" if not ok_au else "aac LC @ 48000 Hz", actual={"codec_name": a_codec, "profile": a_profile or "LC", "sample_rate": a_sr}, expected={"codec_name": "aac", "profile": "LC", "sample_rate": 48000})

    vdur = safe_float(v.get("duration"))
    if vdur is None and isinstance(fmt, Mapping):
        vdur = safe_float(fmt.get("duration"))
    adur = safe_float(au.get("duration")) if au else None
    if adur is None and au and isinstance(fmt, Mapping):
        adur = safe_float(fmt.get("duration"))
    av_diff = None
    if require_av_parity and au:
        if vdur is not None and adur is not None:
            av_diff = round(abs(vdur - adur), 6)
            ok_av = av_diff <= float(max_av_drift_s) + 1e-9
            record("av_duration_parity", ok_av, f"av_duration_parity: |video({vdur:.3f}s) - audio({adur:.3f}s)| = {av_diff:.3f}s > {max_av_drift_s:.2f}s" if not ok_av else f"|video({vdur:.3f}s) - audio({adur:.3f}s)| = {av_diff:.3f}s <= {max_av_drift_s:.2f}s", actual=av_diff, expected=f"<= {max_av_drift_s}s")
        else:
            record("av_duration_parity", False, f"av_duration_parity: missing stream duration (video={vdur!r}, audio={adur!r})", actual=None, expected=f"<= {max_av_drift_s}s")

    lufs = true_peak = None
    if loudness_info is not None:
        lufs = safe_float(loudness_info.get("integrated_lufs", loudness_info.get("lufs")))
        true_peak = safe_float(loudness_info.get("true_peak_dbtp", loudness_info.get("true_peak")))
        std_lufs, std_tp, std_tol = STANDARDS.get(standard, STANDARDS["youtube"])
        tgt_lufs = float(std_lufs if loudness_target_lufs is None else loudness_target_lufs)
        tol_lu = float(std_tol if loudness_tolerance_lu is None else loudness_tolerance_lu)
        max_tp = float(std_tp if true_peak_max_dbtp is None else true_peak_max_dbtp)
        bad_loud = []
        if lufs is None or abs(lufs - tgt_lufs) > tol_lu:
            bad_loud.append(f"integrated loudness {lufs} LUFS outside {tgt_lufs} +/- {tol_lu} LUFS")
        if true_peak is None or true_peak > max_tp:
            bad_loud.append(f"true peak {true_peak} dBTP > ceiling {max_tp} dBTP")
        record("audio_loudness", not bad_loud, f"audio_loudness: {'; '.join(bad_loud)}" if bad_loud else f"{lufs:.2f} LUFS / {true_peak:.2f} dBTP", actual={"lufs": lufs, "true_peak": true_peak}, expected={"lufs": f"{tgt_lufs} +/- {tol_lu}", "true_peak": f"<= {max_tp}"})

    return {
        "max_gop_frames": max_gop_frames, "max_gop_limit_frames": max_gop_limit,
        "fast_start": fast_start, "edit_list": edit_list,
        "audio_codec": a_codec, "audio_sample_rate": a_sr,
        "lufs": lufs, "true_peak": true_peak,
        "video_duration": vdur, "audio_duration": adur, "av_duration_diff_s": av_diff,
        "video_bitrate_mbps": v_br_mbps,
    }


def evaluate_export_encoding(
    fmt,
    v=None,
    au=None,
    *,
    mp4_info=None,
    container_info=None,
    keyframe_info=None,
    loudness_info=None,
    hdr_side_data=None,
    profile=None,
    standard="youtube",
    check_bitrate=True,
    max_av_drift_s=0.05,
    loudness_target_lufs=None,
    loudness_tolerance_lu=None,
    true_peak_max_dbtp=None,
    require_level=True,
    require_field_order=True,
    require_pix_fmt=True,
    require_video_profile=True,
    require_av_parity=True,
):
    """Canonical export encoding evaluator shared across QC, audio mastering, and publish stages.

    Accepts either ``(fmt, v, au, ..., profile=...)``, ``(profile_name, v, au, ...)``,
    or a full ffprobe payload dict ``(probe_payload, ..., profile=...)``.
    Returns ``(issues, report_dict)`` where ``issues`` is ``[("FAIL", msg), ...]`` and
    ``report_dict`` contains ``ok``, ``profile``, ``checks``, ``violations``, and ``metrics``.
    """
    if isinstance(fmt, str) and profile is None:
        profile, fmt = fmt, {}
    elif isinstance(fmt, Mapping) and v is None and au is None and "streams" in fmt:
        streams = fmt.get("streams") or []
        v = next((s for s in streams if isinstance(s, Mapping) and s.get("codec_type") == "video"), {})
        au = next((s for s in streams if isinstance(s, Mapping) and s.get("codec_type") == "audio"), {})
        fmt = fmt.get("format") or {}

    v = v or {}
    au = au or {}
    checks: dict[str, dict[str, object]] = {}
    violations: list[str] = []

    def record(name, ok, detail, *, actual=None, expected=None):
        checks[name] = {"ok": bool(ok), "detail": detail, "actual": actual, "expected": expected}
        if not ok:
            violations.append(detail)

    spec, spec_err = _resolve_export_spec(profile, v)
    if spec_err is not None:
        record("export_profile", False, spec_err, actual=profile, expected=sorted(EXPORT_PROFILES_QC))

    video_metrics, fps = _check_export_video(
        v,
        spec,
        hdr_side_data=hdr_side_data,
        require_level=require_level,
        require_field_order=require_field_order,
        require_pix_fmt=require_pix_fmt,
        require_video_profile=require_video_profile,
        record=record,
    )
    delivery_metrics = _check_export_delivery(
        fmt,
        v,
        au,
        spec,
        fps=fps,
        keyframe_info=keyframe_info,
        mp4_info=mp4_info if mp4_info is not None else container_info,
        loudness_info=loudness_info,
        standard=standard,
        check_bitrate=check_bitrate,
        require_av_parity=require_av_parity,
        max_av_drift_s=max_av_drift_s,
        loudness_target_lufs=loudness_target_lufs,
        loudness_tolerance_lu=loudness_tolerance_lu,
        true_peak_max_dbtp=true_peak_max_dbtp,
        record=record,
    )
    report = {
        "ok": not violations,
        "profile": spec["name"] if spec else None,
        "checks": checks,
        "violations": violations,
        "metrics": {**video_metrics, **delivery_metrics},
    }
    return [("FAIL", msg) for msg in violations], report


def _parse_ebur128_stderr(err):
    """Parse integrated LUFS, LRA, and True Peak from ffmpeg ebur128=peak=true stderr."""
    idx = err.rfind("Summary:")
    tail = err[idx:] if idx >= 0 else err
    num = r"(-?[\d.]+|-?inf|nan)"
    m_i = re.search(r"I:\s+" + num + r"\s+LUFS", tail, re.IGNORECASE)
    m_lra = re.search(r"LRA:\s+" + num + r"\s+LU", tail, re.IGNORECASE)
    m_tp = re.search(r"Peak:\s+" + num + r"\s+dBFS", tail, re.IGNORECASE)
    if not m_i or not m_tp:
        return None
    return {
        "lufs": float(m_i.group(1)),
        "lra": float(m_lra.group(1)) if m_lra else 0.0,
        "true_peak": float(m_tp.group(1)),
    }


def _parse_loudnorm_json_stderr(err: str) -> dict[str, object] | None:
    """Parse FFmpeg loudnorm `print_format=json` block from stderr if present."""
    matches = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", err or "", flags=re.DOTALL)
    if not matches:
        return None
    try:
        data = json.loads(matches[-1])
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        return None


def _parse_raw_loudness_float(raw: object) -> float | None:
    """Parse finite or non-finite (`-inf`, `nan`) float from loudnorm/ebur128 fields."""
    if raw is None:
        return None
    text = str(raw).strip().lower()
    if not text or text == "n/a":
        return None
    try:
        return float(text)
    except ValueError:
        return None


def measure_loudness(
    media_path: str | Path,
    *,
    standard: str = "youtube",
    tolerance_lu: float | None = None,
    tp_tolerance_db: float = 0.0,
    timeout: float = DEFAULT_FFMPEG_TIMEOUT,
    include_silence: bool = False,
    silence_d: float = 2.0,
) -> dict[str, object]:
    """Canonical single-pass FFmpeg loudness measurement engine (silence-safe).

    Runs ``ebur128=peak=true`` (plus optional ``silencedetect``) in a single ``-vn`` pass
    via ``pipeline.common.run_subprocess``. Handles digital silence (``-inf``, ``nan``,
    ``N/A``, or absent summary) deterministically without crashing.
    """
    if standard not in STANDARDS:
        raise ValueError(f"Unsupported loudness standard: {standard!r}")
    raw_media = str(media_path)
    if raw_media.startswith("-"):
        raise ValueError(f"Unsafe media_path (leading '-' rejected for option injection safety): {raw_media!r}")
    safe_media = _safe_ffmpeg_io_path(media_path, label="media_path")
    target_lufs, target_tp, default_tol = STANDARDS[standard]
    tol_lu = float(default_tol if tolerance_lu is None else tolerance_lu)

    af_chain = (
        f"ebur128=peak=true,silencedetect=n=-50dB:d={float(silence_d):g}"
        if include_silence
        else "ebur128=peak=true"
    )
    proc = run_subprocess(
        [
            "ffmpeg", "-hide_banner", "-nostats", "-vn",
            "-i", safe_media,
            "-map", "0:a:0",
            "-af", af_chain,
            "-f", "null", "-",
        ],
        check=True,
        on_error="raise",
        timeout=timeout,
    )
    err = proc.stderr or ""
    parsed = _parse_ebur128_stderr(err)
    thresh = None
    offset = None
    if parsed is not None:
        integrated: float | None = parsed["lufs"]
        true_peak: float | None = parsed["true_peak"]
        lra: float | None = parsed["lra"]
    else:
        ln_data = _parse_loudnorm_json_stderr(err)
        if ln_data is None:
            result: dict[str, object] = {
                "standard": standard,
                "integrated_lufs": float("-inf"),
                "true_peak_dbtp": float("-inf"),
                "lra_lu": 0.0,
                "lufs": float("-inf"),
                "true_peak": float("-inf"),
                "lra": 0.0,
                "threshold_lufs": float("-inf"),
                "target_offset": None,
                "target_lufs": target_lufs,
                "target_tp": target_tp,
                "is_silent": True,
                "finite": False,
                "within_lufs": False,
                "within_tp": False,
                "within_target": False,
                "parsed": False,
            }
            if include_silence:
                _, _, silence = _parse_detector_stderr(err, 0.0)
                result["silence"] = silence
            return result
        integrated = _parse_raw_loudness_float(ln_data.get("input_i"))
        true_peak = _parse_raw_loudness_float(ln_data.get("input_tp"))
        lra = _parse_raw_loudness_float(ln_data.get("input_lra"))
        thresh = _parse_raw_loudness_float(ln_data.get("input_thresh"))
        offset = _parse_raw_loudness_float(ln_data.get("target_offset"))

    finite = (
        integrated is not None and math.isfinite(integrated)
        and true_peak is not None and math.isfinite(true_peak)
        and lra is not None and math.isfinite(lra)
    )
    is_silent = integrated is None or not math.isfinite(integrated) or integrated <= -70.0
    within_lufs = finite and abs(integrated - target_lufs) <= tol_lu
    within_tp = finite and true_peak <= (target_tp + float(tp_tolerance_db))

    def _fmt(val: float | None) -> float | None:
        if val is None:
            return None
        return round(val, 3) if math.isfinite(val) else val

    res: dict[str, object] = {
        "standard": standard,
        "integrated_lufs": _fmt(integrated),
        "true_peak_dbtp": _fmt(true_peak),
        "lra_lu": _fmt(lra),
        "lufs": _fmt(integrated),
        "true_peak": _fmt(true_peak),
        "lra": _fmt(lra),
        "threshold_lufs": _fmt(thresh),
        "target_offset": _fmt(offset),
        "target_lufs": target_lufs,
        "target_tp": target_tp,
        "is_silent": is_silent,
        "finite": finite,
        "within_lufs": within_lufs,
        "within_tp": within_tp,
        "within_target": within_lufs and within_tp,
        "parsed": True,
    }
    if include_silence:
        _, _, silence = _parse_detector_stderr(err, 0.0)
        res["silence"] = silence
    return res


def loudness(path, timeout: float = DEFAULT_FFMPEG_TIMEOUT):
    """Return ``{"lufs", "lra", "true_peak"}`` from canonical `measure_loudness`."""
    res = measure_loudness(path, timeout=timeout)
    if not res.get("parsed"):
        raise RuntimeError(f"Unable to parse ebur128 Summary from ffmpeg output for {path}")
    return {
        "lufs": res["lufs"],
        "lra": res["lra"],
        "true_peak": res["true_peak"],
    }


def _parse_detector_stderr(err, total):
    """Parse blackdetect, freezedetect, and silencedetect intervals from ffmpeg stderr."""
    black = [{"start": float(a), "end": float(b), "duration": float(c)} for a, b, c in
             re.findall(r"black_start:([\d.]+) black_end:([\d.]+) black_duration:([\d.]+)", err)]
    f_start = [float(x) for x in re.findall(r"freeze_start: ([\d.]+)", err)]
    f_dur = [float(x) for x in re.findall(r"freeze_duration: ([\d.]+)", err)]
    if len(f_start) > len(f_dur):                      # a freeze that lasts until the end prints no duration
        f_dur.append(max(0.0, float(total) - f_start[-1]))
    freeze = [{"start": s, "duration": d} for s, d in zip(f_start, f_dur)]
    s_start = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", err)]
    s_dur = [float(x) for x in re.findall(r"silence_duration: ([\d.]+)", err)]
    silence = [{"start": s, "duration": d} for s, d in zip(s_start, s_dur)]
    return black, freeze, silence


def detectors(path, black_d, freeze_d, silence_d, total):
    err = run(["ffmpeg", "-hide_banner", "-nostats", "-i", _safe_ffmpeg_io_path(path),
               "-vf", f"scale=640:-2,blackdetect=d={black_d}:pix_th=0.07:pic_th=1.0,freezedetect=n=-80dB:d={freeze_d}",
               "-af", f"silencedetect=n=-50dB:d={silence_d}", "-f", "null", "-"]).stderr
    return _parse_detector_stderr(err, total)


_SRGB_LIN_LUT = tuple(
    (c / 255.0) / 12.92 if (c / 255.0) <= 0.04045 else (((c / 255.0) + 0.055) / 1.055) ** 2.4
    for c in range(256)
)


DEFAULT_FLASH_SAMPLE_FPS = 60
FLASH_LOCAL_BLOCK_AREA_THRESHOLD = 0.25  # WCAG 2.2 SC 2.3.1: >=25% of any 10-degree visual-field window


def _resolve_flash_sample_fps(native_fps=None, sample_fps=None):
    """Resolve flash screening sample rate: never downsample below native_fps (minimum 60fps default)."""
    if sample_fps is not None:
        return int(max(1, round(float(sample_fps))))
    if native_fps is not None and float(native_fps) > 0:
        return int(max(DEFAULT_FLASH_SAMPLE_FPS, math.ceil(float(native_fps))))
    return DEFAULT_FLASH_SAMPLE_FPS


def _grid_block_slices(n_pix, width=None, height=None):
    """Return index slices for 10-degree 3x3 grid blocks + 2x2 quadrants, including
    50%-overlapping half-step windows so seam-straddling flashes are never split below threshold."""
    if width and height and int(width) * int(height) == n_pix:
        w, h = int(width), int(height)
        regions = []
        seen = set()
        for rows, cols in ((3, 3), (2, 2)):
            for r in range(rows):
                y0 = (r * h) // rows
                y1 = ((r + 1) * h) // rows
                for c in range(cols):
                    x0 = (c * w) // cols
                    x1 = ((c + 1) * w) // cols
                    if y1 > y0 and x1 > x0:
                        box = (y0, y1, x0, x1)
                        if box not in seen:
                            seen.add(box)
                            regions.append(box)
            # Half-step shifted windows covering horizontal, vertical, and intersection seams
            win_h = max(1, h // rows)
            win_w = max(1, w // cols)
            y_starts = sorted({(k * h) // (rows * 2) for k in range(rows * 2 - 1)})
            x_starts = sorted({(k * w) // (cols * 2) for k in range(cols * 2 - 1)})
            for y0 in y_starts:
                y1 = min(h, y0 + win_h)
                for x0 in x_starts:
                    x1 = min(w, x0 + win_w)
                    if y1 > y0 and x1 > x0:
                        box = (y0, y1, x0, x1)
                        if box not in seen:
                            seen.add(box)
                            regions.append(box)
        return ("2d", w, h, regions)
    # Fallback 1D 4-band + half-step overlapping spatial partition for synthetic frame buffers
    if n_pix >= 4:
        bands = []
        seen_1d = set()
        for i in range(4):
            s0 = (i * n_pix) // 4
            s1 = ((i + 1) * n_pix) // 4
            if s1 > s0 and (s0, s1) not in seen_1d:
                seen_1d.add((s0, s1))
                bands.append((s0, s1))
        win_1d = max(1, n_pix // 4)
        for k in range(1, 7, 2):
            s0 = (k * n_pix) // 8
            s1 = min(n_pix, s0 + win_1d)
            if s1 > s0 and (s0, s1) not in seen_1d:
                seen_1d.add((s0, s1))
                bands.append((s0, s1))
        return ("1d", n_pix, 1, bands)
    return ("none", n_pix, 1, [])


def _worst_1s_opposing_transitions(opposing_events, sample_fps):
    """Find the peak count of opposing transitions within any 1-second rolling window."""
    worst, worst_t = 0, 0.0
    if not opposing_events:
        return worst, worst_t
    win_len = max(1, int(sample_fps))
    n = len(opposing_events)
    cur_sum = sum(opposing_events[:win_len])
    if cur_sum > 0:
        worst = cur_sum + 1
        worst_t = 0.0
    for i in range(1, n):
        cur_sum -= opposing_events[i - 1]
        if i + win_len - 1 < n:
            cur_sum += opposing_events[i + win_len - 1]
        transitions = cur_sum + 1 if cur_sum > 0 else 0
        if transitions > worst:
            worst, worst_t = transitions, i / float(win_len)
    return worst, worst_t


def _analyze_rgb_frames_numpy(frames, np_mod, area_threshold, width=None, height=None):
    """Streaming vectorized RGB24 frame analyzer (O(1) RAM: keeps only current + previous frame).

    Tracks per-pixel opposing transitions across the whole frame AND localized 3x3 (10-degree field)
    + 2x2 quadrant blocks so opposite split-screen or localized quadrant flashes never cancel out.
    Uses identical-frame fast-skip and zero-opposing-pixel grid skip for 60fps hold-and-cut renders.
    """
    lut = np_mod.array(_SRGB_LIN_LUT, dtype=np_mod.float64)
    prev_raw = None
    prev_arr = None
    prev_lum = None
    prev_red_val = None
    prev_sat_red = None
    prev_gen_dir = None
    prev_red_dir = None
    gen_events = []
    red_events = []
    gen_block_events = None
    red_block_events = None
    grid_spec = None
    frame_count = 0

    for raw in frames:
        if prev_raw is not None and isinstance(raw, bytes) and raw == prev_raw:
            gen_events.append(0)
            red_events.append(0)
            for bi in range(len(gen_block_events)):
                gen_block_events[bi].append(0)
                red_block_events[bi].append(0)
            frame_count += 1
            continue

        arr = np_mod.frombuffer(raw, dtype=np_mod.uint8)
        if arr.size == 0 or arr.size % 3 != 0:
            continue

        if prev_arr is not None and arr.size == prev_arr.size and np_mod.array_equal(arr, prev_arr):
            gen_events.append(0)
            red_events.append(0)
            for bi in range(len(gen_block_events)):
                gen_block_events[bi].append(0)
                red_block_events[bi].append(0)
            frame_count += 1
            continue

        n_pix = arr.size // 3
        if grid_spec is None:
            grid_spec = _grid_block_slices(n_pix, width=width, height=height)
            n_blocks = len(grid_spec[3])
            gen_block_events = [[] for _ in range(n_blocks)]
            red_block_events = [[] for _ in range(n_blocks)]
        rgb = lut[arr.reshape(-1, 3)]
        r, g, b = rgb[:, 0], rgb[:, 1], rgb[:, 2]
        lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
        rgb_sum = r + g + b
        sat_red = np_mod.zeros(r.shape, dtype=bool)
        nonzero = rgb_sum > 0.0
        sat_red[nonzero] = (r[nonzero] / rgb_sum[nonzero]) >= 0.8
        red_val = np_mod.maximum(0.0, r - g - b) * 320.0

        if prev_lum is not None:
            d_lum = lum - prev_lum
            darker = np_mod.minimum(lum, prev_lum)
            pos_gen = (d_lum >= 0.10) & (darker < 0.80)
            neg_gen = (d_lum <= -0.10) & (darker < 0.80)
            opp_gen = (pos_gen & (prev_gen_dir == -1)) | (neg_gen & (prev_gen_dir == 1))
            gen_opp_count = int(opp_gen.sum())
            gen_events.append(1 if (gen_opp_count / n_pix) >= area_threshold else 0)
            prev_gen_dir[pos_gen] = 1
            prev_gen_dir[neg_gen] = -1

            d_red = red_val - prev_red_val
            red_active = sat_red | prev_sat_red
            pos_red = (d_red >= 20.0) & red_active
            neg_red = (d_red <= -20.0) & red_active
            opp_red = (pos_red & (prev_red_dir == -1)) | (neg_red & (prev_red_dir == 1))
            red_opp_count = int(opp_red.sum())
            red_events.append(1 if (red_opp_count / n_pix) >= area_threshold else 0)
            prev_red_dir[pos_red] = 1
            prev_red_dir[neg_red] = -1

            mode, gw, gh, regions = grid_spec
            if gen_opp_count == 0 and red_opp_count == 0:
                for bi in range(len(regions)):
                    gen_block_events[bi].append(0)
                    red_block_events[bi].append(0)
            elif mode == "2d":
                opp_gen_2d = opp_gen.reshape(gh, gw) if gen_opp_count else None
                opp_red_2d = opp_red.reshape(gh, gw) if red_opp_count else None
                for bi, (y0, y1, x0, x1) in enumerate(regions):
                    gen_block_events[bi].append(
                        1
                        if opp_gen_2d is not None and float(opp_gen_2d[y0:y1, x0:x1].mean()) >= FLASH_LOCAL_BLOCK_AREA_THRESHOLD
                        else 0
                    )
                    red_block_events[bi].append(
                        1
                        if opp_red_2d is not None and float(opp_red_2d[y0:y1, x0:x1].mean()) >= FLASH_LOCAL_BLOCK_AREA_THRESHOLD
                        else 0
                    )
            elif mode == "1d":
                for bi, (s0, s1) in enumerate(regions):
                    gen_block_events[bi].append(
                        1
                        if gen_opp_count and float(opp_gen[s0:s1].mean()) >= FLASH_LOCAL_BLOCK_AREA_THRESHOLD
                        else 0
                    )
                    red_block_events[bi].append(
                        1
                        if red_opp_count and float(opp_red[s0:s1].mean()) >= FLASH_LOCAL_BLOCK_AREA_THRESHOLD
                        else 0
                    )
        else:
            prev_gen_dir = np_mod.zeros(lum.shape, dtype=np_mod.int8)
            prev_red_dir = np_mod.zeros(lum.shape, dtype=np_mod.int8)
            gen_events.append(0)
            red_events.append(0)
            for bi in range(len(gen_block_events)):
                gen_block_events[bi].append(0)
                red_block_events[bi].append(0)

        prev_raw = raw if isinstance(raw, bytes) else bytes(raw)
        prev_arr = arr.copy() if not isinstance(raw, bytes) else arr
        prev_lum = lum
        prev_red_val = red_val
        prev_sat_red = sat_red
        frame_count += 1

    return gen_events, red_events, (gen_block_events or []), (red_block_events or []), frame_count


def _analyze_rgb_frames_pure(frames, area_threshold, width=None, height=None):
    """Streaming pure-Python RGB24 frame analyzer (O(1) RAM fallback when numpy is unavailable).

    Tracks per-pixel opposing transitions across the whole frame AND localized 3x3 (10-degree field)
    + 2x2 quadrant blocks so opposite split-screen or localized quadrant flashes never cancel out.
    Uses identical-frame fast-skip and zero-opposing-pixel grid skip to avoid timeouts on 60fps holds.
    """
    lut = _SRGB_LIN_LUT
    prev_raw = None
    prev_lum = None
    prev_red_val = None
    prev_sat_red = None
    prev_gen_dir = None
    prev_red_dir = None
    gen_events = []
    red_events = []
    gen_block_events = None
    red_block_events = None
    grid_spec = None
    frame_count = 0

    for raw in frames:
        n_bytes = len(raw)
        if n_bytes == 0 or n_bytes % 3 != 0:
            continue
        if prev_raw is not None and raw == prev_raw:
            gen_events.append(0)
            red_events.append(0)
            for bi in range(len(gen_block_events)):
                gen_block_events[bi].append(0)
                red_block_events[bi].append(0)
            frame_count += 1
            continue

        n_pix = n_bytes // 3
        if grid_spec is None:
            grid_spec = _grid_block_slices(n_pix, width=width, height=height)
            n_blocks = len(grid_spec[3])
            gen_block_events = [[] for _ in range(n_blocks)]
            red_block_events = [[] for _ in range(n_blocks)]
        lum = [0.0] * n_pix
        red_val = [0.0] * n_pix
        sat_red = [False] * n_pix
        mv = memoryview(raw)
        for p in range(n_pix):
            off = p * 3
            r = lut[mv[off]]
            g = lut[mv[off + 1]]
            b = lut[mv[off + 2]]
            lum[p] = 0.2126 * r + 0.7152 * g + 0.0722 * b
            s = r + g + b
            if s > 0.0 and (r / s) >= 0.8:
                sat_red[p] = True
            diff = r - g - b
            red_val[p] = diff * 320.0 if diff > 0.0 else 0.0

        if prev_lum is not None:
            gen_opp_flags = [0] * n_pix
            red_opp_flags = [0] * n_pix
            gen_opp = 0
            red_opp = 0
            for p in range(n_pix):
                dl = lum[p] - prev_lum[p]
                darker = lum[p] if lum[p] < prev_lum[p] else prev_lum[p]
                if darker < 0.80:
                    if dl >= 0.10:
                        if prev_gen_dir[p] == -1:
                            gen_opp += 1
                            gen_opp_flags[p] = 1
                        prev_gen_dir[p] = 1
                    elif dl <= -0.10:
                        if prev_gen_dir[p] == 1:
                            gen_opp += 1
                            gen_opp_flags[p] = 1
                        prev_gen_dir[p] = -1
                if sat_red[p] or prev_sat_red[p]:
                    dr = red_val[p] - prev_red_val[p]
                    if dr >= 20.0:
                        if prev_red_dir[p] == -1:
                            red_opp += 1
                            red_opp_flags[p] = 1
                        prev_red_dir[p] = 1
                    elif dr <= -20.0:
                        if prev_red_dir[p] == 1:
                            red_opp += 1
                            red_opp_flags[p] = 1
                        prev_red_dir[p] = -1
            gen_events.append(1 if (gen_opp / n_pix) >= area_threshold else 0)
            red_events.append(1 if (red_opp / n_pix) >= area_threshold else 0)

            mode, gw, _gh, regions = grid_spec
            if gen_opp == 0 and red_opp == 0:
                for bi in range(len(regions)):
                    gen_block_events[bi].append(0)
                    red_block_events[bi].append(0)
            elif mode == "2d":
                for bi, (y0, y1, x0, x1) in enumerate(regions):
                    b_size = (y1 - y0) * (x1 - x0)
                    if gen_opp:
                        b_gen = 0
                        for row in range(y0, y1):
                            base = row * gw
                            b_gen += sum(gen_opp_flags[base + x0 : base + x1])
                        gen_block_events[bi].append(1 if (b_gen / b_size) >= FLASH_LOCAL_BLOCK_AREA_THRESHOLD else 0)
                    else:
                        gen_block_events[bi].append(0)
                    if red_opp:
                        b_red = 0
                        for row in range(y0, y1):
                            base = row * gw
                            b_red += sum(red_opp_flags[base + x0 : base + x1])
                        red_block_events[bi].append(1 if (b_red / b_size) >= FLASH_LOCAL_BLOCK_AREA_THRESHOLD else 0)
                    else:
                        red_block_events[bi].append(0)
            elif mode == "1d":
                for bi, (s0, s1) in enumerate(regions):
                    b_size = s1 - s0
                    gen_block_events[bi].append(
                        1 if gen_opp and (sum(gen_opp_flags[s0:s1]) / b_size) >= FLASH_LOCAL_BLOCK_AREA_THRESHOLD else 0
                    )
                    red_block_events[bi].append(
                        1 if red_opp and (sum(red_opp_flags[s0:s1]) / b_size) >= FLASH_LOCAL_BLOCK_AREA_THRESHOLD else 0
                    )
        else:
            prev_gen_dir = [0] * n_pix
            prev_red_dir = [0] * n_pix
            gen_events.append(0)
            red_events.append(0)
            for bi in range(len(gen_block_events)):
                gen_block_events[bi].append(0)
                red_block_events[bi].append(0)

        prev_raw = raw if isinstance(raw, bytes) else bytes(raw)
        prev_lum = lum
        prev_red_val = red_val
        prev_sat_red = sat_red
        frame_count += 1

    return gen_events, red_events, (gen_block_events or []), (red_block_events or []), frame_count


def analyze_rgb_frames(
    frames,
    sample_fps=DEFAULT_FLASH_SAMPLE_FPS,
    max_transitions_per_s=6,
    area_threshold=0.028,
    width=None,
    height=None,
):
    """Streaming WCAG 2.2 SC 2.3.1 general-luminance + saturated-red flash analysis on RGB24 frames.

    - Default sampling rate: 60 fps (30 Hz Nyquist, preventing 10-30 Hz strobe aliasing on 60fps exports).
    - General flash: pixel-wise opposing relative-luminance transitions |delta_Y| >= 0.10 with
      darker state < 0.80 over >= 2.8% of the picture OR >= 25% of any 10-degree (3x3) / quadrant block.
    - Saturated red flash: R / (R + G + B) >= 0.80 (linearized sRGB) in either frame with
      pixel-wise opposing red transition |(R - G - B) * 320| delta >= 20.0 over >= 2.8% of the picture
      OR >= 25% of any 10-degree (3x3) / quadrant block.
    - Threshold: > 3 flashes (> 6 opposing transitions) in any 1-second rolling window fails.
    """
    try:
        import numpy as np_mod
    except ImportError:
        np_mod = None

    if np_mod is not None:
        gen_events, red_events, gen_blocks, red_blocks, frame_count = _analyze_rgb_frames_numpy(
            frames, np_mod, area_threshold, width=width, height=height
        )
    else:
        gen_events, red_events, gen_blocks, red_blocks, frame_count = _analyze_rgb_frames_pure(
            frames, area_threshold, width=width, height=height
        )

    worst_gen, worst_gen_t = _worst_1s_opposing_transitions(gen_events, sample_fps)
    worst_red, worst_red_t = _worst_1s_opposing_transitions(red_events, sample_fps)
    localized_triggered = False
    for b_events in gen_blocks:
        bw, bt = _worst_1s_opposing_transitions(b_events, sample_fps)
        if bw > max_transitions_per_s:
            localized_triggered = True
        if bw > worst_gen:
            worst_gen, worst_gen_t = bw, bt
    for b_events in red_blocks:
        bw, bt = _worst_1s_opposing_transitions(b_events, sample_fps)
        if bw > max_transitions_per_s:
            localized_triggered = True
        if bw > worst_red:
            worst_red, worst_red_t = bw, bt

    limit_flashes = max_transitions_per_s / 2.0
    decode_error = None
    if frame_count == 0:
        decode_error = "no frames decoded (0 frames analyzed)"
        gen_pass = False
        red_pass = False
        overall_pass = False
    else:
        gen_pass = worst_gen <= max_transitions_per_s
        red_pass = worst_red <= max_transitions_per_s
        overall_pass = gen_pass and red_pass
    worst = max(worst_gen, worst_red)
    worst_t = worst_red_t if worst_red > worst_gen else worst_gen_t

    result = {
        "max_transitions_in_1s": worst,
        "at": round(worst_t, 2),
        "limit": max_transitions_per_s,
        "pass": overall_pass,
        "frames_analyzed": frame_count,
        "sample_fps": sample_fps,
        "localized_block_triggered": localized_triggered,
        "general_flash": {
            "max_transitions_in_1s": worst_gen,
            "max_flashes_in_1s": round(worst_gen / 2.0, 2),
            "at": round(worst_gen_t, 2),
            "limit_transitions": max_transitions_per_s,
            "limit_flashes": limit_flashes,
            "pass": gen_pass,
        },
        "red_flash": {
            "max_transitions_in_1s": worst_red,
            "max_flashes_in_1s": round(worst_red / 2.0, 2),
            "at": round(worst_red_t, 2),
            "limit_transitions": max_transitions_per_s,
            "limit_flashes": limit_flashes,
            "pass": red_pass,
        },
    }
    if decode_error is not None:
        result["decode_error"] = decode_error
    return result


def _stream_rgb24_frames(path, sample_fps=DEFAULT_FLASH_SAMPLE_FPS, width=160, height=90, timeout=DEFAULT_FFMPEG_TIMEOUT):
    """Yield raw RGB24 frames from ffmpeg in O(1) memory with an enforced wall-clock deadline."""
    frame_bytes = width * height * 3
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-i",
        _safe_ffmpeg_io_path(path),
        "-vf",
        f"fps={sample_fps},scale={width}:{height},format=rgb24",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-",
    ]
    yield from stream_subprocess_chunks(
        cmd,
        frame_bytes,
        timeout=timeout,
        check=True,
        error_label=f"ffmpeg flash decode for {path}",
    )


def flash_screen(path, sample_fps=DEFAULT_FLASH_SAMPLE_FPS, max_transitions_per_s=6, width=160, height=90, timeout=DEFAULT_FFMPEG_TIMEOUT):
    """Streaming WCAG 2.2 SC 2.3.1 general-luminance + saturated-red flash screener."""
    eff_fps = _resolve_flash_sample_fps(sample_fps=sample_fps)
    return analyze_rgb_frames(
        _stream_rgb24_frames(path, sample_fps=eff_fps, width=width, height=height, timeout=timeout),
        sample_fps=eff_fps,
        max_transitions_per_s=max_transitions_per_s,
        width=width,
        height=height,
    )


def _rgb24_frame_is_uniform(raw, width=160, height=90):
    """Return True when an RGB24 frame has grayscale luma std-dev < 1.0 (flat solid color)."""
    expected = width * height * 3
    if len(raw) != expected:
        return False
    n_pix = width * height
    mv = memoryview(raw)
    total = 0.0
    sq_total = 0.0
    for i in range(0, expected, 3):
        luma = 0.299 * mv[i] + 0.587 * mv[i + 1] + 0.114 * mv[i + 2]
        total += luma
        sq_total += luma * luma
    mean = total / n_pix
    var = max(0.0, (sq_total / n_pix) - (mean * mean))
    return math.sqrt(var) < 1.0


def build_single_pass_inspection_cmd(
    path,
    black_d=0.5,
    freeze_d=6.0,
    silence_d=2.0,
    has_audio=True,
    sample_fps=DEFAULT_FLASH_SAMPLE_FPS,
    width=160,
    height=90,
    include_loudness=False,
    frames_dir=None,
):
    """Build a single-pass FFmpeg command running black/freeze/silence (+ optional ebur128 & frames) + RGB24 flash stream."""
    if frames_dir:
        fc = (
            f"[0:v]split=3[vdet][vflash][vjpg];"
            f"[vdet]scale=640:-2,blackdetect=d={black_d}:pix_th=0.07:pic_th=1.0,"
            f"freezedetect=n=-80dB:d={freeze_d}[vdet_out];"
            f"[vflash]fps={sample_fps},scale={width}:{height},format=rgb24[vflash_out];"
            f"[vjpg]fps=1[vjpg_out]"
        )
    else:
        fc = (
            f"[0:v]split=2[vdet][vflash];"
            f"[vdet]scale=640:-2,blackdetect=d={black_d}:pix_th=0.07:pic_th=1.0,"
            f"freezedetect=n=-80dB:d={freeze_d}[vdet_out];"
            f"[vflash]fps={sample_fps},scale={width}:{height},format=rgb24[vflash_out]"
        )
    cmd = [
        "ffmpeg", "-hide_banner", "-nostats", "-y",
        "-i", _safe_ffmpeg_io_path(path),
        "-filter_complex", fc,
        "-map", "[vdet_out]",
    ]
    if has_audio:
        af_chain = (
            f"silencedetect=n=-50dB:d={silence_d},ebur128=peak=true"
            if include_loudness
            else f"silencedetect=n=-50dB:d={silence_d}"
        )
        cmd.extend(["-map", "0:a:0", "-af", af_chain])
    cmd.extend([
        "-f", "null", "-",
        "-map", "[vflash_out]",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1",
    ])
    if frames_dir:
        cmd.extend([
            "-map", "[vjpg_out]",
            "-q:v", "2",
            _safe_ffmpeg_io_path(Path(frames_dir) / "%05d.jpg"),
        ])
    return cmd


def run_video_inspection_single_pass(
    path,
    black_d=0.5,
    freeze_d=6.0,
    silence_d=2.0,
    total=0.0,
    has_audio=True,
    sample_fps=DEFAULT_FLASH_SAMPLE_FPS,
    max_transitions_per_s=6,
    width=160,
    height=90,
    timeout=DEFAULT_FFMPEG_TIMEOUT,
    include_loudness=False,
    frames_dir=None,
):
    """Execute black/freeze/silence detection, optional ebur128 loudness & frame extraction,
    frame-0 uniformity, and WCAG flash screening in ONE decode pass."""
    if frames_dir:
        Path(frames_dir).mkdir(parents=True, exist_ok=True)
    eff_fps = _resolve_flash_sample_fps(sample_fps=sample_fps)
    cmd = build_single_pass_inspection_cmd(
        path,
        black_d=black_d,
        freeze_d=freeze_d,
        silence_d=silence_d,
        has_audio=has_audio,
        sample_fps=eff_fps,
        width=width,
        height=height,
        include_loudness=include_loudness,
        frames_dir=frames_dir,
    )
    frame_bytes = width * height * 3
    stderr_chunks: list[bytes] = []
    rc_out: list[int | None] = []
    frame0_raw: list[bytes] = []

    def _frame_gen():
        for buf in stream_subprocess_chunks(
            cmd,
            frame_bytes,
            timeout=timeout,
            stderr_chunks=stderr_chunks,
            returncode_out=rc_out,
            check=False,
        ):
            if not frame0_raw:
                frame0_raw.append(buf)
            yield buf

    fl = analyze_rgb_frames(
        _frame_gen(),
        sample_fps=eff_fps,
        max_transitions_per_s=max_transitions_per_s,
        width=width,
        height=height,
    )

    err_text = b"".join(stderr_chunks).decode("utf-8", errors="replace")
    if rc_out and rc_out[-1]:
        sys.exit(f"FAILED: {' '.join(map(str, cmd))}\n{err_text[-1500:]}")

    black, freeze, silence = _parse_detector_stderr(err_text, total)
    frame0_uniform = _rgb24_frame_is_uniform(frame0_raw[0], width=width, height=height) if frame0_raw else False
    ld = _parse_ebur128_stderr(err_text) if (include_loudness and has_audio) else None
    frames_count = len(list(Path(frames_dir).glob("*.jpg"))) if frames_dir else 0
    return {
        "black": black,
        "freeze": freeze,
        "silence": silence,
        "opening_frame_uniform": frame0_uniform,
        "flash_screen": fl,
        "loudness": ld,
        "frames_extracted": frames_count,
    }


def opening_frame_uniform(path, timeout=DEFAULT_FFMPEG_TIMEOUT):
    """True when frame 0 is one flat colour (an empty opening). Brand marks or background motion make it non-uniform."""
    raw = run_subprocess(
        ["ffmpeg", "-v", "error", "-i", _safe_ffmpeg_io_path(path), "-frames:v", "1", "-vf", "scale=160:90,format=gray",
         "-f", "rawvideo", "-pix_fmt", "gray", "-"],
        check=False,
        text=False,
        timeout=timeout,
    ).stdout
    if len(raw) != 160 * 90:
        return False
    mean = sum(raw) / len(raw)
    var = sum((b - mean) ** 2 for b in raw) / len(raw)
    return math.sqrt(var) < 1.0


def mp4_facts(path):
    """Inspect MP4/MOV container atoms via streaming seeks (O(1) memory, safe for multi-GB 4K60 files)."""
    atoms = inspect_mp4(path)
    return {"edit_list": atoms["edit_list"], "fast_start": atoms["fast_start"]}


def evaluate_loudness(ld, standard):
    """Evaluate integrated loudness and strict true-peak ceiling against STANDARDS[standard]."""
    lufs_t, tp_t, tol = STANDARDS[standard]
    issues = []
    if abs(ld["lufs"] - lufs_t) > tol:
        issues.append(("FAIL", f"integrated loudness {ld['lufs']} LUFS, target {lufs_t} +-{tol} ({standard})"))
    if ld["true_peak"] > tp_t:
        issues.append(("FAIL", f"true peak {ld['true_peak']} dBTP exceeds ceiling {tp_t} dBTP"))
    return issues


def evaluate_timeline(tl):
    """Evaluate SyncedScene timeline report: layout lint issues and late cues are hard FAILs."""
    issues = []
    for it in tl.get("layout_issues", []):
        issues.append(("FAIL", f"layout lint {it['kind']} at {it['time']}s: {it['detail']}"))
    for late in tl.get("late_cues", []):
        issues.append(("FAIL", f"late cue {late}"))
    return issues


def extract_frames(path, out_dir):
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    run(["ffmpeg", "-v", "error", "-y", "-i", _safe_ffmpeg_io_path(path), "-vf", "fps=1", "-q:v", "2", _safe_ffmpeg_io_path(Path(out_dir) / "%05d.jpg")])
    return len(list(Path(out_dir).glob("*.jpg")))


_DEFAULT_PROBE = probe
_DEFAULT_PROBE_KEYFRAMES = probe_keyframes
_DEFAULT_LOUDNESS = loudness
_DEFAULT_DETECTORS = detectors
_DEFAULT_OPENING_FRAME_UNIFORM = opening_frame_uniform
_DEFAULT_FLASH_SCREEN = flash_screen
_DEFAULT_EXTRACT_FRAMES = extract_frames


def audit_dubbing_stems(stems_dir, *, require_stems=False, probe_fn=None):
    """Audit dubbing WAV stems without issuing an unqualified PASS when 0 stems exist.

    - 0 WAV stems on disk + require_stems=False -> ok=True, status='SKIPPED_MISSING' (never 'PASS').
    - 0 WAV stems on disk + require_stems=True  -> ok=False, status='MISSING' (hard-fail).
    - >=1 WAV stems on disk -> verify 48 kHz PCM audio stream via probe_fn (defaults to probe).
    """
    stems_path = Path(stems_dir)
    wav_files = sorted(stems_path.glob("*.wav")) if stems_path.is_dir() else []
    if not wav_files:
        if require_stems:
            return {
                "ok": False,
                "status": "MISSING",
                "checked_count": 0,
                "stems_dir": str(stems_path),
                "violations": [
                    f"Missing required dubbing WAV stems in {stems_path} "
                    "(expected dialogue_ar_iq, me_stem_48khz, sfx_bus_48khz)"
                ],
            }
        return {
            "ok": True,
            "status": "SKIPPED_MISSING",
            "checked_count": 0,
            "stems_dir": str(stems_path),
            "violations": [],
        }

    _probe = probe_fn or probe
    violations = []
    valid_pcm = {"pcm_s16le", "pcm_s24le", "pcm_s32le", "pcm_f32le"}
    for wav in wav_files:
        try:
            _fmt, _v, au = _probe(wav)
            if not au:
                violations.append(f"{wav.name}: missing audio stream")
                continue
            codec = str(au.get("codec_name") or "").lower()
            sr = str(au.get("sample_rate") or "")
            if codec not in valid_pcm:
                violations.append(f"{wav.name}: codec={codec!r} (expected uncompressed 48 kHz PCM WAV)")
            if sr != "48000":
                violations.append(f"{wav.name}: sample_rate={sr!r} != '48000'")
        except Exception as exc:
            violations.append(f"{wav.name}: probe error: {exc}")

    return {
        "ok": not violations,
        "status": "PASS" if not violations else "FAIL",
        "checked_count": len(wav_files),
        "stems_dir": str(stems_path),
        "violations": violations,
    }


def main():
    a = argparse.ArgumentParser()
    a.add_argument("file")
    a.add_argument("--standard", choices=STANDARDS, default="youtube")
    a.add_argument(
        "--profile",
        "--export-profile",
        dest="export_profile",
        choices=("youtube-8k60", "youtube", "youtube-8k60-sdr", "facebook-1080p60", "facebook"),
        default=None,
        help="Optional export profile for strict HEVC/H.264 level, HDR/SDR color, & VBR bitrate verification.",
    )
    a.add_argument("--timeline", help="*.timeline.json from SyncedScene")
    a.add_argument("--frames", help="directory for 1 frame/s full-resolution JPEGs")
    a.add_argument("--stems-dir", help="optional directory containing 48 kHz dubbing WAV stems")
    a.add_argument("--require-stems", action="store_true", help="fail when --stems-dir has 0 WAV stems")
    a.add_argument("--json", default="qc.json")
    a.add_argument("--report", default="QC_REPORT.md")
    a.add_argument("--black", type=float, default=0.5, help="min black duration (s)")
    a.add_argument("--freeze", type=float, default=6.0, help="min freeze duration to report (s)")
    a.add_argument("--silence", type=float, default=2.0, help="min silence duration to report (s)")
    a = a.parse_args()

    fmt, v, au = probe(a.file)
    fps = Fraction(v["r_frame_rate"]) if v else Fraction(30)
    findings = []                       # (level, text)

    def add(level, text):
        findings.append((level, text))

    facts = {"container": fmt["format_name"], "duration_s": round(float(fmt["duration"]), 3), "size_mb": round(int(fmt["size"]) / 1e6, 1),
             "bitrate_mbps": round(int(fmt["bit_rate"]) / 1e6, 2), "video": f'{v.get("codec_name")} {v.get("profile", "")} {v.get("pix_fmt")} {v.get("width")}x{v.get("height")} @ {float(fps):g} fps',
             "color": f'{v.get("color_space")}/{v.get("color_primaries")}/{v.get("color_transfer")}/{v.get("color_range")}',
             "audio": f'{au.get("codec_name")} {au.get("sample_rate")} Hz {au.get("channels")} ch' if au else "none"}
    mp4_info = None
    if str(a.file).lower().endswith((".mp4", ".mov")):
        mp4_info = mp4_facts(a.file)
        facts.update(mp4_info)

    keyframe_info = None
    if v and (probe is _DEFAULT_PROBE or probe_keyframes is not _DEFAULT_PROBE_KEYFRAMES):
        keyframe_info = probe_keyframes(a.file)
        facts["max_gop_frames"] = keyframe_info.get("max_gop_frames")

    flash_fps = _resolve_flash_sample_fps(native_fps=float(fps))
    use_single_pass = (
        loudness is _DEFAULT_LOUDNESS
        and detectors is _DEFAULT_DETECTORS
        and opening_frame_uniform is _DEFAULT_OPENING_FRAME_UNIFORM
        and flash_screen is _DEFAULT_FLASH_SCREEN
        and (not a.frames or extract_frames is _DEFAULT_EXTRACT_FRAMES)
    )

    if use_single_pass:
        insp = run_video_inspection_single_pass(
            a.file,
            black_d=a.black,
            freeze_d=a.freeze,
            silence_d=a.silence,
            total=float(fmt["duration"]),
            has_audio=bool(au),
            sample_fps=flash_fps,
            include_loudness=bool(au),
            frames_dir=a.frames,
        )
        ld = insp.get("loudness")
        black, freeze, silence = insp["black"], insp["freeze"], insp["silence"]
        is_uniform = insp["opening_frame_uniform"]
        fl = insp["flash_screen"]
        if a.frames:
            facts["frames_extracted"] = insp.get("frames_extracted", 0)
    else:
        ld = loudness(a.file) if au else None
        black, freeze, silence = detectors(a.file, a.black, a.freeze, a.silence, float(fmt["duration"]))
        is_uniform = opening_frame_uniform(a.file)
        fl = flash_screen(a.file)
        if a.frames:
            facts["frames_extracted"] = extract_frames(a.file, a.frames)

    if ld:
        facts["loudness"] = ld

    hdr_side_data = None
    prof_spec = EXPORT_PROFILES_QC.get(str(a.export_profile).strip().lower()) if a.export_profile else None
    is_hdr_eval = bool(prof_spec["hdr"]) if prof_spec is not None else (str((v or {}).get("codec_name") or "").lower() == "hevc")
    if v and is_hdr_eval and probe is _DEFAULT_PROBE:
        hdr_side_data = _probe_frame0_hdr_side_data(a.file)

    export_issues, export_report = evaluate_export_encoding(
        fmt,
        v,
        au,
        mp4_info=mp4_info,
        keyframe_info=keyframe_info,
        loudness_info=ld,
        hdr_side_data=hdr_side_data,
        profile=a.export_profile,
        standard=a.standard,
        check_bitrate=bool(a.export_profile),
    )
    facts["export_encoding_ok"] = bool(export_report.get("ok"))
    for level, text in export_issues:
        add(level, text)
    if is_uniform:
        add("FAIL", "frame 0 is a uniform colour: the video must open already showing content (persistent brand mark or moving background)")
    for b in black:
        add("FAIL" if b["start"] <= 0.1 else "WARN", f"black picture {b['start']:.2f}-{b['end']:.2f}s ({b['duration']:.2f}s)" + (" at frame 0: never open with a black frame" if b["start"] <= 0.1 else ""))
    for f in freeze:
        add("WARN", f"frozen picture from {f['start']:.2f}s for {f['duration']:.1f}s (retention risk if unintended)")
    inner = [s for s in silence if s["start"] > 0.5 and s["start"] + s["duration"] < float(fmt["duration"]) - 0.5]
    for s in inner:
        add("WARN", f"silence {s['start']:.2f}s for {s['duration']:.1f}s inside the programme")

    facts["flash_screen"] = fl
    if not fl["pass"] or fl.get("frames_analyzed") == 0:
        if fl.get("decode_error") or fl.get("frames_analyzed") == 0:
            add("FAIL", f"flash screening: {fl.get('decode_error') or '0 frames decoded (decode failure)'}")
        else:
            gen = fl.get("general_flash")
            red = fl.get("red_flash")
            if gen and not gen["pass"]:
                add(
                    "FAIL",
                    f"general flash screening: {gen['max_transitions_in_1s']} luminance reversals "
                    f"({gen['max_flashes_in_1s']} flashes) within 1 s near {gen['at']}s "
                    f"(limit {gen['limit_transitions']} transitions / {gen['limit_flashes']} flashes; WCAG 2.2 SC 2.3.1)",
                )
            if red and not red["pass"]:
                add(
                    "FAIL",
                    f"saturated red flash screening: {red['max_transitions_in_1s']} red transitions "
                    f"({red['max_flashes_in_1s']} flashes) within 1 s near {red['at']}s "
                    f"(limit {red['limit_transitions']} transitions / {red['limit_flashes']} flashes; WCAG 2.2 SC 2.3.1)",
                )
            if not gen and not red:
                add("FAIL", f"flash screening: {fl['max_transitions_in_1s']} reversals within 1 s near {fl['at']}s (limit {fl['limit']}; WCAG 2.2 SC 2.3.1)")

    if a.timeline and Path(a.timeline).exists():
        tl = json.loads(Path(a.timeline).read_text(encoding="utf-8"))
        for level, text in evaluate_timeline(tl):
            add(level, text)

    if a.stems_dir or a.require_stems:
        stems_res = audit_dubbing_stems(
            a.stems_dir or (Path(a.file).parent / "dubbing_stems"),
            require_stems=a.require_stems,
        )
        facts["dubbing_stems"] = stems_res
        if stems_res["status"] == "SKIPPED_MISSING":
            add("WARN", f"dubbing_stems: SKIPPED_MISSING (0 WAV stems found in {stems_res['stems_dir']})")
        for msg in stems_res["violations"]:
            add("FAIL", f"dubbing_stems: {msg}")

    status = "FAIL" if any(l == "FAIL" for l, _ in findings) else ("WARN" if findings else "PASS")
    result = {"file": str(a.file), "standard": a.standard, "status": status, "facts": facts,
              "findings": [{"level": l, "text": t} for l, t in findings]}
    json_out = Path(a.json)
    json_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(json.dumps(result, ensure_ascii=False, indent=1))
    lines = [f"# QC report: {Path(a.file).name}", "", f"**Status: {status}**  (standard: {a.standard})", "", "## Facts"]
    lines += [f"- {k}: {val}" for k, val in facts.items()]
    lines += ["", "## Findings"] + ([f"- **{l}** {t}" for l, t in findings] or ["- none"])
    lines += ["", "Visual audit still required: view 1 frame/s at full resolution (`--frames`)."]
    report_out = Path(a.report)
    report_out.parent.mkdir(parents=True, exist_ok=True)
    report_out.write_text("\n".join(lines) + "\n")
    print(json.dumps({"status": status, "findings": result["findings"]}, ensure_ascii=False, indent=1))
    sys.exit(1 if status == "FAIL" else 0)


if __name__ == "__main__":
    main()
