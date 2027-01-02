#!/usr/bin/env python3
"""Canonical single-pass media QC, streaming WCAG 2.2 SC 2.3.1 flash screener, and MP4 atom inspector.

Zero ``sys.path`` mutations and zero eager ``manim`` imports.
"""
from __future__ import annotations

import argparse
import io
import json
import math
import os
import re
import select
import site
import struct
import subprocess
import sys
import time
from collections import deque
from collections.abc import Iterator, Mapping
from fractions import Fraction
from pathlib import Path
from typing import BinaryIO

if __package__ in (None, ""):
    site.addsitedir(str(Path(__file__).resolve().parent.parent))

from pipeline.common import (
    BIDI_CONTROL_CHARS_RE as _EDITORIAL_BIDI_STRIP_RE,
    CANONICAL_EXPORT_PROFILES,
    DEFAULT_QC_FFMPEG_TIMEOUT,
    EXPORT_PROFILE_ALIASES,
    FFMPEG_LOCAL_PROTOCOL_WHITELIST,
    URL_STRIP_RE as _EDITORIAL_URL_STRIP_RE,
    WCAG_BG_HEADROOM_DB,
    atomic_write_text,
    safe_ffmpeg_io_path,
    bootstrap_cli_package as _bootstrap_cli_package,
    parse_frame_rate,
    parse_loudnorm_json_stderr,
    probe,
    project_export_profile,
    resolve_export_profile,
    run,
    run_subprocess as run_subprocess,
    safe_float,
    safe_int,
    stream_subprocess_chunks,
)

_bootstrap_cli_package(__package__, __file__)


# ---------------------------------------------------------------------------
# Unified Editorial & Brand Terminology Policy (single source of truth)
# ---------------------------------------------------------------------------

PERSIAN_ARABIC_LETTERS_RE = re.compile(r"[\u067E\u0686\u06AF\u0698\u06A4]")
FORBIDDEN_GOOGLE_SPELLING_RE = re.compile(r"\u063a\u0648\u063a\u0644")
ARABIC_WOOCOMMERCE_RE = re.compile(r"ووكوميرس|ووكومرس")
DOOM_CLICKBAIT_RE = re.compile(r"على\s+(?:ال)?محك|على\s+هلاك|\bon\s+the\s+line\b", re.IGNORECASE)
FORBIDDEN_BRAND_TRANSLITERATIONS_RE = re.compile(r"Pay\s+By\s+Qi|سوبر\s*كي|باي\s*بال|بايبال|سترايب|شوبيفاي", re.IGNORECASE)
JOINED_ARABIC_LATIN_BRAND_RE = re.compile(r"(?:^|(?<=[\s(\[«\"'،؛]))و(?:PayPal|SuperQi|Stripe|Shopify|WooCommerce)\b")


def iter_episode_term_rules(editorial_rules: object, field: str = "forbidden_terms"):
    """Yield ``(pattern, label, replacement)`` triples from an ``EpisodeEditorialRules`` or mapping."""
    if editorial_rules is None:
        return
    raw_rules = (
        editorial_rules.get(field)
        if isinstance(editorial_rules, Mapping)
        else getattr(editorial_rules, field, ())
    )
    for rule in (raw_rules or ()):
        if isinstance(rule, Mapping):
            pat = str(rule.get("pattern") or "").strip()
            lbl = str(rule.get("label") or "").strip()
            repl = str(rule.get("replacement") or "").strip()
        else:
            pat = str(getattr(rule, "pattern", "") or "").strip()
            lbl = str(getattr(rule, "label", "") or "").strip()
            repl = str(getattr(rule, "replacement", "") or "").strip()
        if pat and lbl:
            yield pat, lbl, repl


_COMPILED_TERM_PATTERN_CACHE: dict[str, re.Pattern[str]] = {}
_EPISODE_RULES_COMPILED_CACHE: dict[tuple[int, str], tuple[object, tuple[tuple[re.Pattern[str], str, str], ...]]] = {}


def _compile_editorial_pattern(pat: str) -> re.Pattern[str]:
    compiled = _COMPILED_TERM_PATTERN_CACHE.get(pat)
    if compiled is None:
        compiled = re.compile(pat)
        _COMPILED_TERM_PATTERN_CACHE[pat] = compiled
    return compiled


def get_compiled_episode_term_rules(
    editorial_rules: object, field: str = "forbidden_terms"
) -> tuple[tuple[re.Pattern[str], str, str], ...]:
    if editorial_rules is None:
        return ()
    raw_rules = tuple(iter_episode_term_rules(editorial_rules, field))
    if not raw_rules:
        return ()
    key = (field, raw_rules)
    cached = _EPISODE_RULES_COMPILED_CACHE.get(key)
    if cached is not None:
        return cached
    compiled = tuple((_compile_editorial_pattern(pat), lbl, repl) for pat, lbl, repl in raw_rules)
    if len(_EPISODE_RULES_COMPILED_CACHE) >= 256:
        _EPISODE_RULES_COMPILED_CACHE.clear()
    _EPISODE_RULES_COMPILED_CACHE[key] = compiled
    return compiled


def scan_editorial_policy_text(
    text: str,
    *,
    location: str = "",
    editorial_rules: object = None,
    compiled_forbidden_terms: tuple[tuple[re.Pattern[str], str, str], ...] | None = None,
) -> list[str]:
    """Scan a text snippet against global channel editorial rules plus optional episode rules.

    Enforces:
      - Standard Arabic letters only (no پ/چ/گ/ژ/ڤ).
      - Optional episode-scoped forbidden terms declared in ``videos/<slug>/episode.json``.
      - Constructive framing (no Arabic/English doom phrases).
      - Approved Google spelling ('كوكل', never 'غوغل' outside URLs).
      - English WooCommerce spelling (no 'ووكوميرس'/'ووكومرس'; preserves UK Commercis 'كوميرس البريطانية').
      - Approved brand spellings (no 'Pay By Qi', 'سوبر كي', 'باي بال', 'بايبال', 'سترايب', 'شوبيفاي').
      - Clean word boundaries before Latin brand tokens (no 'وPayPal', 'وSuperQi').
    """
    if not text:
        return []
    prefix = f"{location}: " if location else ""
    hits: list[str] = []
    is_ascii = text.isascii()
    no_urls = _EDITORIAL_URL_STRIP_RE.sub("", text) if ("://" in text or "www." in text.lower()) else text
    no_urls_no_bidi = no_urls if is_ascii else _EDITORIAL_BIDI_STRIP_RE.sub("", no_urls)

    if not is_ascii:
        m_char = PERSIAN_ARABIC_LETTERS_RE.search(text)
        if m_char:
            hits.append(f"{prefix}non-standard Persian Arabic letter {m_char.group(0)!r} (پ/چ/گ/ژ/ڤ)")
    term_rules = (
        compiled_forbidden_terms
        if compiled_forbidden_terms is not None
        else get_compiled_episode_term_rules(editorial_rules, "forbidden_terms")
    )
    for compiled_pat, lbl, repl in term_rules:
        if compiled_pat.search(text):
            suffix = f" (use '{repl}')" if repl else ""
            hits.append(f"{prefix}{lbl}{suffix}")
    m_doom = DOOM_CLICKBAIT_RE.search(text)
    if m_doom:
        hits.append(
            f"{prefix}doom/clickbait phrasing {m_doom.group(0)!r} ('على محك'/'على المحك'/'على هلاك'/'on the line') forbidden"
        )
    if not is_ascii:
        if FORBIDDEN_GOOGLE_SPELLING_RE.search(no_urls):
            hits.append(f"{prefix}forbidden 'غوغل' spelling (use 'كوكل' instead)")
        if ARABIC_WOOCOMMERCE_RE.search(no_urls):
            hits.append(f"{prefix}Arabic WooCommerce transliteration forbidden (use Latin 'WooCommerce')")
    m_brand = FORBIDDEN_BRAND_TRANSLITERATIONS_RE.search(no_urls)
    if m_brand:
        guidance = ""
        if isinstance(editorial_rules, Mapping):
            guidance = str(editorial_rules.get("brand_transliteration_guidance") or "").strip()
        elif editorial_rules is not None:
            guidance = str(getattr(editorial_rules, "brand_transliteration_guidance", "") or "").strip()
        suffix = f" ({guidance})" if guidance else " (use canonical official brand spelling)"
        hits.append(f"{prefix}forbidden brand transliteration {m_brand.group(0)!r}{suffix}")
    if not is_ascii:
        m_joined = JOINED_ARABIC_LATIN_BRAND_RE.search(no_urls_no_bidi)
        if m_joined:
            hits.append(
                f"{prefix}joined Arabic-Latin brand token {m_joined.group(0)!r} "
                "(separate Arabic conjunction from Latin brand token with a space)"
            )
    return hits


# ---------------------------------------------------------------------------
# Streaming O(1)-RAM ISO BMFF / MP4 / QuickTime box (atom) inspector
# ---------------------------------------------------------------------------
_HEADER_STRUCT = struct.Struct(">I4s")
_LARGE_SIZE_STRUCT = struct.Struct(">Q")

# Container boxes that must be descended into to find edit-list (`elst`) atoms.
_ELST_CONTAINERS = frozenset({b"moov", b"trak", b"edts"})
_NCLX_STRUCT = struct.Struct(">HHHB")
_STSD_HEADER_STRUCT = struct.Struct(">4sI")
_VISUAL_SAMPLE_ENTRY_FIXED_BYTES = 78
_VIDEO_SAMPLE_ENTRY_TYPES = frozenset({
    b"hvc1", b"hev1", b"avc1", b"avc3", b"mp4v", b"vp09", b"av01",
    b"apch", b"apcn", b"apcs", b"apco", b"ap4h", b"encv",
})
DEFAULT_MAX_SPEECH_LRA_LU = 11.0
DEFAULT_MAX_SHORT_TERM_LUFS = -8.5
DEFAULT_MAX_MOMENTARY_LUFS = -6.0
DEFAULT_MIN_PHASE_CORRELATION = 0.0
DEFAULT_WARN_PHASE_CORRELATION = 0.25
DEFAULT_MAX_DC_OFFSET = 0.01
DEFAULT_MAX_FLAT_FACTOR = 3.0
DEFAULT_CLIPPING_PEAK_DB = -0.1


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


def _parse_colr_box(fh: BinaryIO, data_start: int, box_end: int) -> dict[str, object] | None:
    """Parse an ISO BMFF ``colr`` box payload using bounded reads (O(1) RAM)."""
    payload_len = box_end - data_start
    if payload_len < 4:
        return None
    fh.seek(data_start)
    colour_type_raw = fh.read(4)
    if len(colour_type_raw) < 4:
        return None
    colour_type = colour_type_raw.decode("latin-1", errors="replace")
    info: dict[str, object] = {"colour_type": colour_type}
    if colour_type_raw == b"nclx" and payload_len >= 11:
        raw_nclx = fh.read(7)
        if len(raw_nclx) == 7:
            primaries, transfer, matrix, flags_byte = _NCLX_STRUCT.unpack(raw_nclx)
            info.update({
                "colour_primaries": primaries,
                "transfer_characteristics": transfer,
                "matrix_coefficients": matrix,
                "full_range_flag": (flags_byte >> 7) & 1,
            })
    return info


def _find_video_colr_in_moov(fh: BinaryIO, moov_data_start: int, moov_end: int) -> dict[str, object] | None:
    """Streamingly traverse ``moov/trak/mdia/minf/stbl/stsd`` video sample entries for ``colr``."""
    for box_type, _bs, trak_ds, trak_end in iter_boxes(fh, moov_data_start, moov_end):
        if box_type != b"trak":
            continue
        for md_type, _mbs, mdia_ds, mdia_end in iter_boxes(fh, trak_ds, trak_end):
            if md_type != b"mdia":
                continue
            handler_type: bytes | None = None
            minf_span: tuple[int, int] | None = None
            for child_type, _cbs, child_ds, child_end in iter_boxes(fh, mdia_ds, mdia_end):
                if child_type == b"hdlr" and child_end - child_ds >= 12:
                    fh.seek(child_ds + 8)
                    ht = fh.read(4)
                    if len(ht) == 4:
                        handler_type = ht
                elif child_type == b"minf":
                    minf_span = (child_ds, child_end)
            if minf_span is None or (handler_type is not None and handler_type != b"vide"):
                continue
            for mn_type, _mnbs, stbl_ds, stbl_end in iter_boxes(fh, minf_span[0], minf_span[1]):
                if mn_type != b"stbl":
                    continue
                for sb_type, _sbbs, stsd_ds, stsd_end in iter_boxes(fh, stbl_ds, stbl_end):
                    if sb_type != b"stsd" or stsd_end - stsd_ds < 8:
                        continue
                    fh.seek(stsd_ds)
                    stsd_hdr = fh.read(8)
                    if len(stsd_hdr) < 8:
                        continue
                    _, entry_count = _STSD_HEADER_STRUCT.unpack(stsd_hdr)
                    seen_entries = 0
                    for entry_type, _ebs, entry_ds, entry_end in iter_boxes(fh, stsd_ds + 8, stsd_end):
                        seen_entries += 1
                        if seen_entries > entry_count and entry_count > 0:
                            break
                        if handler_type != b"vide" and entry_type not in _VIDEO_SAMPLE_ENTRY_TYPES:
                            continue
                        child_start = entry_ds + _VISUAL_SAMPLE_ENTRY_FIXED_BYTES
                        if child_start + 8 > entry_end:
                            continue
                        for v_child, _vcbs, vc_ds, vc_end in iter_boxes(fh, child_start, entry_end):
                            if v_child == b"colr":
                                colr = _parse_colr_box(fh, vc_ds, vc_end)
                                if colr is not None:
                                    return colr
    return None


def _decode_mdhd_language(fh: BinaryIO, data_start: int, box_end: int) -> str | None:
    """Decode ISO/IEC 14496-12 ``mdhd`` packed 15-bit ISO 639-2/T language code (O(1) RAM)."""
    payload_len = box_end - data_start
    if payload_len < 4:
        return None
    fh.seek(data_start)
    vf = fh.read(4)
    if len(vf) < 4:
        return None
    version = vf[0]
    if version == 0:
        lang_off = data_start + 20
    elif version == 1:
        lang_off = data_start + 32
    else:
        return None
    if lang_off + 2 > box_end:
        return None
    fh.seek(lang_off)
    raw = fh.read(2)
    if len(raw) < 2:
        return None
    (packed,) = struct.unpack(">H", raw)
    c1 = (packed >> 10) & 0x1F
    c2 = (packed >> 5) & 0x1F
    c3 = packed & 0x1F
    if 1 <= c1 <= 26 and 1 <= c2 <= 26 and 1 <= c3 <= 26:
        return chr(c1 + 0x60) + chr(c2 + 0x60) + chr(c3 + 0x60)
    return "und"


_ALLOWED_MOOV_ILST_KEYS: frozenset[bytes] = frozenset({b"\xa9too"})
_STRUCTURAL_META_BOXES: frozenset[bytes] = frozenset({b"hdlr", b"free", b"skip"})


def _format_box_tag(raw_tag: bytes) -> str:
    """Format a 4-byte ISO BMFF box/atom type for diagnostic reporting."""
    return raw_tag.decode("latin-1", errors="replace")


def _inspect_ilst_box(
    fh: BinaryIO,
    ilst_ds: int,
    ilst_end: int,
    *,
    prefix: str,
    allow_encoder_too: bool,
) -> list[str]:
    """Streamingly inspect an ISO BMFF ``ilst`` container for leaked metadata keys."""
    leaked: list[str] = []
    saw_child = False
    for item_type, _ibs, _ids, _iend in iter_boxes(fh, ilst_ds, ilst_end):
        saw_child = True
        if allow_encoder_too and item_type in _ALLOWED_MOOV_ILST_KEYS:
            continue
        leaked.append(f"{prefix}/{_format_box_tag(item_type)}")
    if not saw_child and ilst_end > ilst_ds:
        leaked.append(prefix)
    return leaked


def _inspect_meta_box(
    fh: BinaryIO,
    meta_ds: int,
    meta_end: int,
    *,
    prefix: str,
    allow_encoder_too: bool,
) -> list[str]:
    """Streamingly inspect an ISO BMFF ``meta`` FullBox (skipping its 4-byte version/flags header)."""
    meta_path = f"{prefix}/meta" if prefix else "meta"
    payload_len = meta_end - meta_ds
    if payload_len <= 0:
        return []
    if payload_len < 4:
        return [meta_path]

    child_start = meta_ds + 4
    if child_start >= meta_end:
        return []

    leaked: list[str] = []
    saw_child = False
    for child_type, _cbs, c_ds, c_end in iter_boxes(fh, child_start, meta_end):
        saw_child = True
        if child_type in _STRUCTURAL_META_BOXES:
            continue
        if child_type == b"ilst":
            leaked.extend(_inspect_ilst_box(fh, c_ds, c_end, prefix=f"{meta_path}/ilst", allow_encoder_too=allow_encoder_too))
        elif child_type == b"keys":
            # QuickTime/ISO metadata key table; actual tag values live in sibling `ilst`,
            # but flag if non-empty and top-level/strict inspection disallows metadata.
            if not allow_encoder_too and c_end > c_ds:
                leaked.append(f"{meta_path}/keys")
        elif c_end > c_ds:
            tag = _format_box_tag(child_type)
            leaked.append(meta_path if child_type == b"\x00\x00\x00\x00" else f"{meta_path}/{tag}")
    if not saw_child and meta_end > child_start:
        leaked.append(meta_path)
    return leaked


def _inspect_moov_udta_box(fh: BinaryIO, udta_ds: int, udta_end: int) -> list[str]:
    """Streamingly inspect ``moov/udta`` allowing empty containers and FFmpeg's default ``©too`` tag."""
    if udta_end <= udta_ds:
        return []
    leaked: list[str] = []
    saw_child = False
    for child_type, _cbs, c_ds, c_end in iter_boxes(fh, udta_ds, udta_end):
        saw_child = True
        if child_type in (b"free", b"skip"):
            continue
        if child_type == b"meta":
            leaked.extend(_inspect_meta_box(fh, c_ds, c_end, prefix="moov/udta", allow_encoder_too=True))
        else:
            tag = _format_box_tag(child_type)
            leaked.append("moov/udta" if child_type == b"\x00\x00\x00\x00" else f"moov/udta/{tag}")
    if not saw_child and udta_end > udta_ds:
        leaked.append("moov/udta")
    return leaked


def _inspect_moov_metadata_and_languages(
    fh: BinaryIO,
    moov_data_start: int,
    moov_end: int,
) -> tuple[dict[str, str], list[str]]:
    """Streamingly extract ``mdhd`` ISO 639-2/T languages per handler (``vide``/``soun``)
    and detect leaked container metadata tags inside ``moov`` in O(1) memory."""
    track_languages: dict[str, str] = {}
    metadata_atoms: list[str] = []
    for box_type, _bs, child_ds, child_end in iter_boxes(fh, moov_data_start, moov_end):
        if box_type == b"udta":
            metadata_atoms.extend(_inspect_moov_udta_box(fh, child_ds, child_end))
            continue
        if box_type == b"meta":
            metadata_atoms.extend(_inspect_meta_box(fh, child_ds, child_end, prefix="moov", allow_encoder_too=True))
            continue
        if box_type != b"trak":
            continue
        for t_type, _tbs, t_ds, t_end in iter_boxes(fh, child_ds, child_end):
            if t_type == b"udta":
                if t_end > t_ds:
                    metadata_atoms.append("moov/trak/udta")
                continue
            if t_type == b"meta":
                if t_end > t_ds:
                    trak_leaks = _inspect_meta_box(fh, t_ds, t_end, prefix="moov/trak", allow_encoder_too=False)
                    metadata_atoms.extend(trak_leaks or ["moov/trak/meta"])
                continue
            if t_type != b"mdia":
                continue
            handler_type: bytes | None = None
            mdhd_lang: str | None = None
            for m_type, _mbs, m_ds, m_end in iter_boxes(fh, t_ds, t_end):
                if m_type == b"hdlr" and m_end - m_ds >= 12:
                    fh.seek(m_ds + 8)
                    ht = fh.read(4)
                    if len(ht) == 4:
                        handler_type = ht
                elif m_type == b"mdhd" and mdhd_lang is None:
                    mdhd_lang = _decode_mdhd_language(fh, m_ds, m_end)
            if handler_type in (b"vide", b"soun") and mdhd_lang is not None:
                track_languages.setdefault(handler_type.decode("ascii"), mdhd_lang)
    return track_languages, metadata_atoms


def inspect_mp4_stream(fh: BinaryIO) -> dict:
    """Inspect an open seekable binary stream for ``moov``/``mdat`` ordering, ``elst``,
    ``colr``/``nclx``, per-track ``mdhd`` language tags, and leaked ``udta``/``meta``/``ilst`` metadata."""
    fh.seek(0, os.SEEK_END)
    file_size = fh.tell()

    moov_offset: int | None = None
    mdat_offset: int | None = None
    edit_list = False
    colr_info: dict[str, object] | None = None
    track_languages: dict[str, str] = {}
    metadata_atoms: list[str] = []
    top_level_boxes: list[str] = []

    for box_type, box_start, data_start, box_end in iter_boxes(fh, 0, file_size):
        top_level_boxes.append(box_type.decode("latin-1", errors="replace"))
        if box_type == b"moov":
            if moov_offset is None:
                moov_offset = box_start
            if not edit_list:
                edit_list = _has_box_in_containers(fh, b"elst", _ELST_CONTAINERS, data_start, box_end)
            if colr_info is None:
                colr_info = _find_video_colr_in_moov(fh, data_start, box_end)
            moov_langs, moov_meta = _inspect_moov_metadata_and_languages(fh, data_start, box_end)
            for k, v in moov_langs.items():
                track_languages.setdefault(k, v)
            metadata_atoms.extend(moov_meta)
        elif box_type == b"mdat":
            if mdat_offset is None:
                mdat_offset = box_start
        elif box_type == b"udta":
            if box_end > data_start:
                metadata_atoms.append("udta")
        elif box_type == b"meta":
            if box_end > data_start:
                top_leaks = _inspect_meta_box(fh, data_start, box_end, prefix="", allow_encoder_too=False)
                metadata_atoms.extend(top_leaks or ["meta"])

    fast_start = moov_offset is not None and mdat_offset is not None and moov_offset < mdat_offset
    colr_bt709_limited = bool(
        isinstance(colr_info, dict)
        and colr_info.get("colour_type") == "nclx"
        and colr_info.get("colour_primaries") == 1
        and colr_info.get("transfer_characteristics") == 1
        and colr_info.get("matrix_coefficients") == 1
        and colr_info.get("full_range_flag") == 0
    )
    return {
        "edit_list": edit_list,
        "fast_start": fast_start,
        "moov_offset": moov_offset,
        "mdat_offset": mdat_offset,
        "colr": colr_info,
        "colr_bt709_limited": colr_bt709_limited,
        "track_languages": track_languages,
        "video_language": track_languages.get("vide"),
        "audio_language": track_languages.get("soun"),
        "metadata_atoms": metadata_atoms,
        "has_leaked_metadata": bool(metadata_atoms),
        "top_level_boxes": top_level_boxes,
    }


def inspect_mp4(path: str | Path) -> dict:
    """Inspect an MP4/MOV file on disk using streaming seeks without reading ``mdat`` into RAM."""
    with open(path, "rb") as fh:
        return inspect_mp4_stream(fh)


# Official C2PA ISO BMFF UUID box identifier (C2PA Technical Specification v2.1)
C2PA_JUMBF_UUID = bytes.fromhex("d8fec3d61b0e483c92975828877ec481")
VALID_C2PA_POLICIES: tuple[str, ...] = ("forbid", "audit", "require")


def inspect_c2pa_jumbf(path: str | Path) -> dict[str, object]:
    """Headless-safe C2PA JUMBF manifest detector for MP4/MOV, PNG, and JPEG deliverables.

    Scans container boxes/chunks directly without external C2PA binaries so CI and
    packaging gates detect unintended Content Credentials that would trigger irremovable
    YouTube GenAI disclosure labels.
    """
    p = Path(path)
    ext = p.suffix.lower()
    if not p.is_file():
        return {"path": str(p), "format": ext.lstrip("."), "has_c2pa": False, "markers": []}

    markers: list[str] = []
    if ext in {".mp4", ".mov", ".m4v", ".m4a", ".avif"}:
        file_size = p.stat().st_size
        with open(p, "rb") as fh:
            pos = 0
            while pos + 8 <= file_size:
                fh.seek(pos)
                hdr = fh.read(8)
                if len(hdr) < 8:
                    break
                size, box_type = struct.unpack(">I4s", hdr)
                data_start = pos + 8
                if size == 1:
                    ext_sz = fh.read(8)
                    if len(ext_sz) < 8:
                        break
                    size = struct.unpack(">Q", ext_sz)[0]
                    data_start = pos + 16
                elif size == 0:
                    size = file_size - pos
                if size < (data_start - pos) or pos + size > file_size:
                    break
                if box_type == b"uuid":
                    fh.seek(data_start)
                    uuid_bytes = fh.read(16)
                    if uuid_bytes == C2PA_JUMBF_UUID:
                        markers.append("isobmff:uuid:c2pa_jumbf")
                elif box_type == b"jumb":
                    fh.seek(data_start)
                    snippet = fh.read(min(256, pos + size - data_start)).lower()
                    if b"c2pa" in snippet:
                        markers.append("isobmff:jumb:c2pa")
                pos += size
    elif ext == ".png":
        with open(p, "rb") as fh:
            sig = fh.read(8)
            if sig == b"\x89PNG\r\n\x1a\n":
                while True:
                    ch_hdr = fh.read(8)
                    if len(ch_hdr) < 8:
                        break
                    length, ch_type = struct.unpack(">I4s", ch_hdr)
                    if ch_type == b"caBX":
                        markers.append("png:caBX")
                    elif ch_type in {b"tEXt", b"iTXt", b"zTXt"} and length <= 65536:
                        body = fh.read(length)
                        fh.seek(4, 1)  # skip CRC
                        if b"c2pa" in body.lower():
                            markers.append(f"png:{ch_type.decode('ascii')}:c2pa")
                        continue
                    fh.seek(length + 4, 1)
    elif ext in {".jpg", ".jpeg"}:
        data = p.read_bytes()
        if data.startswith(b"\xff\xd8"):
            idx = 2
            n = len(data)
            while idx + 4 <= n:
                if data[idx] != 0xFF:
                    break
                marker = data[idx + 1]
                if marker in (0xD9, 0xDA):  # EOI or SOS
                    break
                seg_len = struct.unpack(">H", data[idx + 2:idx + 4])[0]
                if seg_len < 2 or idx + 2 + seg_len > n:
                    break
                if marker == 0xEB:  # APP11 (JUMBF)
                    payload = data[idx + 4:idx + 2 + seg_len]
                    if b"c2pa" in payload.lower() or b"jumb" in payload.lower():
                        markers.append("jpeg:APP11:c2pa_jumbf")
                idx += 2 + seg_len

    return {"path": str(p), "format": ext.lstrip("."), "has_c2pa": bool(markers), "markers": sorted(set(markers))}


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


def compute_gop_stats_from_packets(packets):
    """Compute total frame count, keyframe indices, and max GOP length from ffprobe packets."""
    total_frames = len(packets)
    keyframe_indices = [
        idx for idx, pkt in enumerate(packets) if "K" in str(pkt.get("flags") or "")
    ]
    if total_frames == 0 or not keyframe_indices:
        return {"total_frames": total_frames, "keyframe_indices": keyframe_indices, "max_gop_frames": total_frames}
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


_HEVC_NAL_TYPE_RE = re.compile(r"\bnal_unit_type\s+(?:[01]+\s+)?=\s*(\d+)")
_H264_RECOVERY_POINT_RE = re.compile(r"(?:^|\]\s*)Recovery Point\s*$")
REQUIRED_DUBBING_STEMS: tuple[str, ...] = ("dialogue_ar_iq.wav", "me_stem_48khz.wav", "sfx_bus_48khz.wav",)


_HEVC_SAMPLE_ENTRY_TYPES = frozenset({b"hvc1", b"hev1"})
_H264_SAMPLE_ENTRY_TYPES = frozenset({b"avc1", b"avc3"})
_MAX_MP4_HEVC_SAMPLES = 2_000_000
_STSC_ENTRY_STRUCT = struct.Struct(">III")
_STSZ_HDR_STRUCT = struct.Struct(">4sII")
_STZ2_HDR_STRUCT = struct.Struct(">4s3sBI")
_STCO_HDR_STRUCT = struct.Struct(">4sI")
_UINT32_STRUCT = struct.Struct(">I")
_UINT64_STRUCT = struct.Struct(">Q")


def _build_hevc_nal_summary(
    idr_w_radl: int,
    idr_n_lp: int,
    cra_count: int,
    bla_count: int,
    first_vcl_nal: int | None,
    *,
    vps_count: int = 0,
    sps_count: int = 0,
    pps_count: int = 0,
    sample_entry_tag: str | None = None,
) -> dict[str, object]:
    idr_count = idr_w_radl + idr_n_lp
    first_au_is_idr = first_vcl_nal in (19, 20)
    closed_gop = cra_count == 0 and bla_count == 0 and idr_count > 0 and first_au_is_idr
    inband_param_set_count = vps_count + sps_count + pps_count
    summary: dict[str, object] = {
        "codec_name": "hevc",
        "idr_count": idr_count,
        "idr_w_radl_count": idr_w_radl,
        "idr_n_lp_count": idr_n_lp,
        "cra_count": cra_count,
        "bla_count": bla_count,
        "vps_count": vps_count,
        "sps_count": sps_count,
        "pps_count": pps_count,
        "inband_param_set_count": inband_param_set_count,
        "first_au_is_idr": first_au_is_idr,
        "closed_gop": closed_gop,
    }
    if sample_entry_tag is not None:
        summary["sample_entry_tag"] = sample_entry_tag
    return summary


def _build_h264_nal_summary(
    idr_count: int,
    recovery_point_count: int,
    first_vcl_nal: int | None,
) -> dict[str, object]:
    first_au_is_idr = first_vcl_nal == 5
    closed_gop = recovery_point_count == 0 and idr_count > 0 and first_au_is_idr
    return {
        "codec_name": "h264",
        "idr_count": idr_count,
        "recovery_point_count": recovery_point_count,
        "first_au_is_idr": first_au_is_idr,
        "closed_gop": closed_gop,
    }


def _unescape_rbsp(data: bytes) -> bytes:
    """Remove H.264/HEVC emulation prevention bytes (``0x00 0x00 0x03`` -> ``0x00 0x00``)."""
    if b"\x00\x00\x03" not in data:
        return data
    out = bytearray()
    zeros = 0
    for b in data:
        if zeros >= 2 and b == 0x03:
            zeros = 0
            continue
        out.append(b)
        zeros = zeros + 1 if b == 0 else 0
    return bytes(out)


def _count_h264_sei_recovery_points(sei_payload: bytes) -> int:
    """Count H.264 SEI Recovery Point messages (``payloadType == 6``) in an SEI NAL payload."""
    rbsp = _unescape_rbsp(sei_payload)
    n = len(rbsp)
    i = 0
    count = 0
    while i < n:
        if rbsp[i] == 0x80 and all(b == 0 for b in rbsp[i + 1 :]):
            break
        payload_type = 0
        while i < n and rbsp[i] == 0xFF:
            payload_type += 255
            i += 1
        if i >= n:
            break
        payload_type += rbsp[i]
        i += 1
        payload_size = 0
        while i < n and rbsp[i] == 0xFF:
            payload_size += 255
            i += 1
        if i >= n:
            break
        payload_size += rbsp[i]
        i += 1
        if payload_type == 6:
            count += 1
        i += payload_size
    return count


def _extract_video_nal_length_size(
    fh: BinaryIO,
    stsd_ds: int,
    stsd_end: int,
    *,
    handler_is_vide: bool,
    target_codec: str | None = None,
) -> tuple[str, int, str | None]:
    """Inspect ``stsd`` to classify the video track as ``('hevc'|'h264', nal_len_size, sample_entry_tag)`` or ``('non_target', 0, None)``."""
    if stsd_end - stsd_ds < 8:
        raise RuntimeError("Malformed MP4 stsd box (truncated header)")
    fh.seek(stsd_ds)
    stsd_hdr = fh.read(8)
    if len(stsd_hdr) < 8:
        raise RuntimeError("Malformed MP4 stsd box (short read)")
    _, entry_count = _STSD_HEADER_STRUCT.unpack(stsd_hdr)
    if entry_count == 0:
        raise RuntimeError("Malformed MP4 stsd box (0 entries)")
    seen = 0
    saw_video_entry = False
    for entry_type, _ebs, entry_ds, entry_end in iter_boxes(fh, stsd_ds + 8, stsd_end):
        seen += 1
        if seen > entry_count:
            break
        if entry_type in _HEVC_SAMPLE_ENTRY_TYPES and target_codec in (None, "hevc"):
            child_start = entry_ds + _VISUAL_SAMPLE_ENTRY_FIXED_BYTES
            if child_start + 8 > entry_end:
                raise RuntimeError("Malformed MP4 HEVC sample entry (truncated visual header)")
            for child_type, _cbs, c_ds, c_end in iter_boxes(fh, child_start, entry_end):
                if child_type == b"hvcC":
                    if c_end - c_ds < 22:
                        raise RuntimeError("Malformed MP4 hvcC configuration box (< 22 bytes)")
                    fh.seek(c_ds + 21)
                    raw_len_byte = fh.read(1)
                    if len(raw_len_byte) != 1:
                        raise RuntimeError("Truncated MP4 hvcC lengthSizeMinusOne byte")
                    return "hevc", (raw_len_byte[0] & 0x03) + 1, entry_type.decode("ascii")
            raise RuntimeError("Malformed MP4 HEVC sample entry (missing hvcC configuration box)")
        if entry_type in _H264_SAMPLE_ENTRY_TYPES and target_codec in (None, "h264"):
            child_start = entry_ds + _VISUAL_SAMPLE_ENTRY_FIXED_BYTES
            if child_start + 8 > entry_end:
                raise RuntimeError("Malformed MP4 H.264 sample entry (truncated visual header)")
            for child_type, _cbs, c_ds, c_end in iter_boxes(fh, child_start, entry_end):
                if child_type == b"avcC":
                    if c_end - c_ds < 5:
                        raise RuntimeError("Malformed MP4 avcC configuration box (< 5 bytes)")
                    fh.seek(c_ds + 4)
                    raw_len_byte = fh.read(1)
                    if len(raw_len_byte) != 1:
                        raise RuntimeError("Truncated MP4 avcC lengthSizeMinusOne byte")
                    return "h264", (raw_len_byte[0] & 0x03) + 1, entry_type.decode("ascii")
            raise RuntimeError("Malformed MP4 H.264 sample entry (missing avcC configuration box)")
        if handler_is_vide or entry_type in _VIDEO_SAMPLE_ENTRY_TYPES:
            saw_video_entry = True
    if saw_video_entry:
        return "non_target", 0, None
    raise RuntimeError("Malformed MP4 stsd box (no readable video sample entry)")


def _iter_stz2_compact_sizes(fh: BinaryIO, table_start: int, sample_count: int, field_size: int) -> Iterator[int]:
    emitted, offset = 0, table_start
    while emitted < sample_count:
        if field_size == 4:
            pair_batch = min((sample_count - emitted + 1) // 2, 4096)
            fh.seek(offset)
            raw = fh.read(pair_batch)
            if len(raw) < pair_batch:
                raise RuntimeError("Short read in MP4 stz2 table")
            offset += pair_batch
            for b in raw:
                yield (b >> 4) & 0x0F
                emitted += 1
                if emitted >= sample_count:
                    break
                yield b & 0x0F
                emitted += 1
        else:
            step = field_size // 8
            batch = min(sample_count - emitted, 4096)
            fh.seek(offset)
            raw = fh.read(batch * step)
            if len(raw) < batch * step:
                raise RuntimeError("Short read in MP4 stz2 table")
            offset += batch * step
            if step == 1:
                for b in raw:
                    yield b
                    emitted += 1
            else:
                for i in range(0, len(raw), 2):
                    yield (raw[i] << 8) | raw[i + 1]
                    emitted += 1


def _iter_stsz_sample_sizes(
    fh: BinaryIO,
    box_type: bytes,
    ds: int,
    end: int,
) -> tuple[int, Iterator[int]]:
    """Validate ``stsz`` or ``stz2`` bounds and return ``(sample_count, streaming_size_iterator)``."""
    if end - ds < 12:
        raise RuntimeError(f"Malformed MP4 {box_type.decode('latin-1')} box (< 12 bytes)")
    fh.seek(ds)
    hdr = fh.read(12)
    if len(hdr) < 12:
        raise RuntimeError(f"Truncated MP4 {box_type.decode('latin-1')} header")
    table_start = ds + 12
    if box_type == b"stsz":
        _, uniform_size, sample_count = _STSZ_HDR_STRUCT.unpack(hdr)
        if sample_count > _MAX_MP4_HEVC_SAMPLES:
            raise RuntimeError(f"MP4 stsz sample_count {sample_count} exceeds safety cap {_MAX_MP4_HEVC_SAMPLES}")
        if uniform_size != 0:
            return sample_count, (uniform_size for _ in range(sample_count))
        if end - table_start < sample_count * 4:
            raise RuntimeError("Truncated MP4 stsz sample size table")

        def _stsz_iter() -> Iterator[int]:
            remaining, offset = sample_count, table_start
            while remaining > 0:
                batch = min(remaining, 4096)
                fh.seek(offset)
                raw = fh.read(batch * 4)
                if len(raw) < batch * 4:
                    raise RuntimeError("Short read in MP4 stsz sample size table")
                offset += batch * 4
                remaining -= batch
                for (sz,) in _UINT32_STRUCT.iter_unpack(raw):
                    yield sz

        return sample_count, _stsz_iter()

    _, _reserved, field_size, sample_count = _STZ2_HDR_STRUCT.unpack(hdr)
    if sample_count > _MAX_MP4_HEVC_SAMPLES:
        raise RuntimeError(f"MP4 stz2 sample_count {sample_count} exceeds safety cap {_MAX_MP4_HEVC_SAMPLES}")
    if field_size not in (4, 8, 16):
        raise RuntimeError(f"Invalid MP4 stz2 field_size={field_size}")
    needed_bytes = (sample_count + 1) // 2 if field_size == 4 else sample_count * (field_size // 8)
    if end - table_start < needed_bytes:
        raise RuntimeError("Truncated MP4 stz2 compact sample size table")
    return sample_count, _iter_stz2_compact_sizes(fh, table_start, sample_count, field_size)


def _iter_chunk_offsets(
    fh: BinaryIO,
    box_type: bytes,
    ds: int,
    end: int,
) -> tuple[int, Iterator[int]]:
    """Validate ``stco`` or ``co64`` bounds and return ``(chunk_count, streaming_offset_iterator)``."""
    if end - ds < 8:
        raise RuntimeError(f"Malformed MP4 {box_type.decode('latin-1')} box (< 8 bytes)")
    fh.seek(ds)
    hdr = fh.read(8)
    if len(hdr) < 8:
        raise RuntimeError(f"Truncated MP4 {box_type.decode('latin-1')} header")
    _, chunk_count = _STCO_HDR_STRUCT.unpack(hdr)
    if chunk_count == 0 or chunk_count > _MAX_MP4_HEVC_SAMPLES:
        raise RuntimeError(f"Invalid MP4 {box_type.decode('latin-1')} entry_count={chunk_count}")
    elem_size = 8 if box_type == b"co64" else 4
    elem_struct = _UINT64_STRUCT if box_type == b"co64" else _UINT32_STRUCT
    table_start = ds + 8
    if end - table_start < chunk_count * elem_size:
        raise RuntimeError(f"Truncated MP4 {box_type.decode('latin-1')} chunk offset table")

    def _offset_iter() -> Iterator[int]:
        remaining = chunk_count
        offset = table_start
        while remaining > 0:
            batch = min(remaining, 4096)
            fh.seek(offset)
            raw = fh.read(batch * elem_size)
            if len(raw) < batch * elem_size:
                raise RuntimeError(f"Short read in MP4 {box_type.decode('latin-1')} table")
            offset += batch * elem_size
            remaining -= batch
            for (co,) in elem_struct.iter_unpack(raw):
                yield co

    return chunk_count, _offset_iter()


def _iter_stsc_entries(fh: BinaryIO, ds: int, end: int) -> tuple[int, Iterator[tuple[int, int]]]:
    """Validate ``stsc`` bounds and yield ``(first_chunk, samples_per_chunk)`` streamingly."""
    if end - ds < 8:
        raise RuntimeError("Malformed MP4 stsc box (< 8 bytes)")
    fh.seek(ds)
    hdr = fh.read(8)
    if len(hdr) < 8:
        raise RuntimeError("Truncated MP4 stsc header")
    _, entry_count = _STCO_HDR_STRUCT.unpack(hdr)
    if entry_count == 0 or entry_count > _MAX_MP4_HEVC_SAMPLES:
        raise RuntimeError(f"Invalid MP4 stsc entry_count={entry_count}")
    table_start = ds + 8
    if end - table_start < entry_count * 12:
        raise RuntimeError("Truncated MP4 stsc table")

    def _stsc_iter() -> Iterator[tuple[int, int]]:
        remaining = entry_count
        offset = table_start
        prev_first_chunk = 0
        while remaining > 0:
            batch = min(remaining, 2048)
            fh.seek(offset)
            raw = fh.read(batch * 12)
            if len(raw) < batch * 12:
                raise RuntimeError("Short read in MP4 stsc table")
            offset += batch * 12
            remaining -= batch
            for first_chunk, samples_per_chunk, _sdi in _STSC_ENTRY_STRUCT.iter_unpack(raw):
                if first_chunk <= prev_first_chunk or samples_per_chunk == 0:
                    raise RuntimeError(
                        f"Malformed MP4 stsc entry (first_chunk={first_chunk}, prev={prev_first_chunk}, spc={samples_per_chunk})"
                    )
                prev_first_chunk = first_chunk
                yield first_chunk, samples_per_chunk

    return entry_count, _stsc_iter()


def _resolve_mp4_stbl_samples(
    fh: BinaryIO,
    stbl_ds: int,
    stbl_end: int,
    *,
    file_size: int,
    has_mvex: bool,
    codec_label: str,
) -> Iterator[tuple[int, int, int]] | None:
    """Validate ``stbl`` sample tables and return an O(1)-RAM iterator of ``(sample_idx, offset, end)``."""
    stsz_box: tuple[bytes, int, int] | None = None
    stsc_span: tuple[int, int] | None = None
    stco_box: tuple[bytes, int, int] | None = None
    for btype, _bs, bds, bend in iter_boxes(fh, stbl_ds, stbl_end):
        if btype in (b"stsz", b"stz2") and stsz_box is None:
            stsz_box = (btype, bds, bend)
        elif btype == b"stsc" and stsc_span is None:
            stsc_span = (bds, bend)
        elif btype in (b"stco", b"co64") and stco_box is None:
            stco_box = (btype, bds, bend)
    if stsz_box is None:
        if has_mvex:
            return None
        raise RuntimeError(f"Malformed MP4 {codec_label} track: missing stsz/stz2 sample size table")
    sample_count, size_iter = _iter_stsz_sample_sizes(fh, *stsz_box)
    if sample_count == 0:
        if has_mvex:
            return None
        raise RuntimeError(f"Malformed MP4 {codec_label} track: stsz declares 0 samples")
    if stsc_span is None or stco_box is None:
        raise RuntimeError(f"Malformed MP4 {codec_label} track: missing stsc or stco/co64 table")

    chunk_count, chunk_iter = _iter_chunk_offsets(fh, *stco_box)
    _, stsc_iter = _iter_stsc_entries(fh, *stsc_span)
    first_chunk, cur_spc = next(stsc_iter)
    if first_chunk != 1:
        raise RuntimeError(f"Malformed MP4 stsc: first entry starts at chunk {first_chunk} != 1")

    def _sample_iter() -> Iterator[tuple[int, int, int]]:
        spc = cur_spc
        next_stsc = next(stsc_iter, None)
        sample_idx = 0
        for chunk_idx, chunk_offset in enumerate(chunk_iter, start=1):
            while next_stsc is not None and chunk_idx >= next_stsc[0]:
                spc = next_stsc[1]
                next_stsc = next(stsc_iter, None)
            sample_offset = chunk_offset
            for _ in range(spc):
                if sample_idx >= sample_count:
                    break
                sample_size = next(size_iter)
                sample_end = sample_offset + sample_size
                if sample_offset < 0 or sample_size <= 0 or sample_end > file_size:
                    raise RuntimeError(
                        f"Malformed MP4 {codec_label} sample #{sample_idx} out of bounds "
                        f"(offset={sample_offset}, size={sample_size}, file_size={file_size})"
                    )
                yield sample_idx, sample_offset, sample_end
                sample_offset = sample_end
                sample_idx += 1
            if sample_idx >= sample_count:
                break
        if sample_idx < sample_count:
            raise RuntimeError(
                f"Malformed MP4 {codec_label} tables: chunks ({chunk_count}) cover only {sample_idx} of {sample_count} samples"
            )

    return _sample_iter()


def _audit_mp4_hevc_stbl(
    fh: BinaryIO,
    stbl_ds: int,
    stbl_end: int,
    *,
    file_size: int,
    nal_length_size: int,
    has_mvex: bool,
    sample_entry_tag: str | None = None,
) -> dict[str, object] | None:
    """Walk MP4 ``stbl`` sample tables and seek directly across HEVC NAL headers in O(1) RAM."""
    samples = _resolve_mp4_stbl_samples(fh, stbl_ds, stbl_end, file_size=file_size, has_mvex=has_mvex, codec_label="HEVC")
    if samples is None:
        return None
    idr_w_radl = idr_n_lp = cra_count = bla_count = 0
    vps_count = sps_count = pps_count = 0
    first_vcl_nal: int | None = None
    for sample_idx, sample_offset, sample_end in samples:
        pos = sample_offset
        while pos < sample_end:
            if pos + nal_length_size > sample_end:
                raise RuntimeError(f"Truncated HEVC NAL length prefix in sample #{sample_idx}")
            fh.seek(pos)
            len_bytes = fh.read(nal_length_size)
            if len(len_bytes) != nal_length_size:
                raise RuntimeError(f"Short read on HEVC NAL length prefix in sample #{sample_idx}")
            nal_len = int.from_bytes(len_bytes, "big")
            nal_end = pos + nal_length_size + nal_len
            if nal_len < 2 or nal_end > sample_end:
                raise RuntimeError(f"Malformed HEVC NAL unit in sample #{sample_idx} (nal_len={nal_len}, sample_end={sample_end})")
            hdr = fh.read(2)
            if len(hdr) != 2:
                raise RuntimeError(f"Short read on HEVC NAL header in sample #{sample_idx}")
            nal_type = (hdr[0] >> 1) & 0x3F
            if first_vcl_nal is None and 0 <= nal_type <= 31:
                first_vcl_nal = nal_type
            if nal_type == 19:
                idr_w_radl += 1
            elif nal_type == 20:
                idr_n_lp += 1
            elif nal_type == 21:
                cra_count += 1
            elif nal_type in (16, 17, 18):
                bla_count += 1
            elif nal_type == 32:
                vps_count += 1
            elif nal_type == 33:
                sps_count += 1
            elif nal_type == 34:
                pps_count += 1
            pos = nal_end
    return _build_hevc_nal_summary(
        idr_w_radl,
        idr_n_lp,
        cra_count,
        bla_count,
        first_vcl_nal,
        vps_count=vps_count,
        sps_count=sps_count,
        pps_count=pps_count,
        sample_entry_tag=sample_entry_tag,
    )


def _audit_mp4_h264_stbl(
    fh: BinaryIO,
    stbl_ds: int,
    stbl_end: int,
    *,
    file_size: int,
    nal_length_size: int,
    has_mvex: bool,
) -> dict[str, object] | None:
    """Walk MP4 ``stbl`` sample tables and seek directly across H.264 NAL headers and SEI units in O(1) RAM."""
    samples = _resolve_mp4_stbl_samples(fh, stbl_ds, stbl_end, file_size=file_size, has_mvex=has_mvex, codec_label="H.264")
    if samples is None:
        return None
    idr_count = recovery_point_count = 0
    first_vcl_nal: int | None = None
    for sample_idx, sample_offset, sample_end in samples:
        pos = sample_offset
        while pos < sample_end:
            if pos + nal_length_size > sample_end:
                raise RuntimeError(f"Truncated H.264 NAL length prefix in sample #{sample_idx}")
            fh.seek(pos)
            len_bytes = fh.read(nal_length_size)
            if len(len_bytes) != nal_length_size:
                raise RuntimeError(f"Short read on H.264 NAL length prefix in sample #{sample_idx}")
            nal_len = int.from_bytes(len_bytes, "big")
            nal_end = pos + nal_length_size + nal_len
            if nal_len < 1 or nal_end > sample_end:
                raise RuntimeError(f"Malformed H.264 NAL unit in sample #{sample_idx} (nal_len={nal_len}, sample_end={sample_end})")
            hdr = fh.read(1)
            if len(hdr) != 1:
                raise RuntimeError(f"Short read on H.264 NAL header in sample #{sample_idx}")
            nal_type = hdr[0] & 0x1F
            if first_vcl_nal is None and 1 <= nal_type <= 5:
                first_vcl_nal = nal_type
            if nal_type == 5:
                idr_count += 1
            elif nal_type == 6 and nal_len > 1:
                sei_payload = fh.read(nal_len - 1)
                if len(sei_payload) != nal_len - 1:
                    raise RuntimeError(f"Short read on H.264 SEI payload in sample #{sample_idx}")
                recovery_point_count += _count_h264_sei_recovery_points(sei_payload)
            pos = nal_end
    return _build_h264_nal_summary(idr_count, recovery_point_count, first_vcl_nal)


def _probe_mp4_video_nal_pure_python(
    path: Path,
    *,
    target_codec: str | None = None,
) -> tuple[str, dict[str, object] | None]:
    """Inspect ISO BMFF MP4/MOV HEVC or H.264 NAL headers in O(1) RAM.

    Returns ``('hevc', summary)``, ``('h264', summary)``, ``('non_target', None)``, or ``('fallback', None)``.
    Raises ``RuntimeError`` on malformed/truncated MP4 atoms (fail-closed).
    """
    try:
        file_size = path.stat().st_size
    except OSError:
        return "fallback", None
    if file_size < 8:
        return "fallback", None
    with open(path, "rb") as fh:
        has_ftyp = False
        has_moof = False
        moov_span: tuple[int, int] | None = None
        for btype, _bs, bds, bend in iter_boxes(fh, 0, file_size):
            if btype == b"ftyp":
                has_ftyp = True
            elif btype == b"moof":
                has_moof = True
            elif btype == b"moov" and moov_span is None:
                moov_span = (bds, bend)
        if not has_ftyp and moov_span is None:
            return "fallback", None
        if has_moof or moov_span is None:
            return "fallback", None

        moov_ds, moov_end = moov_span
        has_mvex = any(bt == b"mvex" for bt, _bs, _ds, _e in iter_boxes(fh, moov_ds, moov_end))
        for bt, _bs, trak_ds, trak_end in iter_boxes(fh, moov_ds, moov_end):
            if bt != b"trak":
                continue
            for m_type, _mbs, mdia_ds, mdia_end in iter_boxes(fh, trak_ds, trak_end):
                if m_type != b"mdia":
                    continue
                handler_type: bytes | None = None
                minf_span: tuple[int, int] | None = None
                for c_type, _cbs, c_ds, c_end in iter_boxes(fh, mdia_ds, mdia_end):
                    if c_type == b"hdlr" and c_end - c_ds >= 12:
                        fh.seek(c_ds + 8)
                        ht = fh.read(4)
                        if len(ht) == 4:
                            handler_type = ht
                    elif c_type == b"minf":
                        minf_span = (c_ds, c_end)
                if minf_span is None or (handler_type is not None and handler_type != b"vide"):
                    continue
                for mn_type, _mnbs, stbl_ds, stbl_end in iter_boxes(fh, minf_span[0], minf_span[1]):
                    if mn_type != b"stbl":
                        continue
                    stsd_span = next(
                        ((s_ds, s_end) for s_t, _sbs, s_ds, s_end in iter_boxes(fh, stbl_ds, stbl_end) if s_t == b"stsd"),
                        None,
                    )
                    if stsd_span is None:
                        raise RuntimeError("Malformed MP4 video stbl box (missing stsd)")
                    codec_kind, nal_length_size, sample_entry_tag = _extract_video_nal_length_size(
                        fh, stsd_span[0], stsd_span[1], handler_is_vide=(handler_type == b"vide"), target_codec=target_codec,
                    )
                    if codec_kind == "non_target":
                        return "non_target", None
                    if codec_kind == "hevc":
                        summary = _audit_mp4_hevc_stbl(
                            fh,
                            stbl_ds,
                            stbl_end,
                            file_size=file_size,
                            nal_length_size=nal_length_size,
                            has_mvex=has_mvex,
                            sample_entry_tag=sample_entry_tag,
                        )
                    else:
                        summary = _audit_mp4_h264_stbl(
                            fh, stbl_ds, stbl_end, file_size=file_size, nal_length_size=nal_length_size, has_mvex=has_mvex,
                        )
                    if summary is None:
                        return "fallback", None
                    return codec_kind, summary
    return "fallback", None


def _qcc_drain_stderr_with_deadline(stderr, cmd: list[str], timeout: float, deadline: float, consume_line) -> None:
    """Read lines from a subprocess stderr stream with strict wall-clock deadline enforcement."""
    fd: int | None = None
    try:
        fd = stderr.fileno()
    except (AttributeError, OSError, io.UnsupportedOperation, ValueError):
        fd = None
    if fd is not None and os.name != "nt":
        pending = bytearray()
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise subprocess.TimeoutExpired(cmd, timeout)
            ready, _, _ = select.select([fd], [], [], remaining)
            if not ready:
                raise subprocess.TimeoutExpired(cmd, timeout)
            chunk = os.read(fd, 65536)
            if not chunk:
                break
            pending.extend(chunk)
            while True:
                nl_idx = pending.find(b"\n")
                if nl_idx == -1:
                    if len(pending) > 1_048_576:
                        consume_line(bytes(pending))
                        pending.clear()
                    break
                consume_line(bytes(pending[:nl_idx]))
                del pending[: nl_idx + 1]
        if pending:
            consume_line(bytes(pending))
    else:
        while True:
            if time.monotonic() > deadline:
                raise subprocess.TimeoutExpired(cmd, timeout)
            line = stderr.readline()
            if not line:
                break
            consume_line(line)
            if time.monotonic() > deadline:
                raise subprocess.TimeoutExpired(cmd, timeout)


def _run_trace_headers_stream(
    path: object,
    safe_path: str,
    *,
    codec_label: str,
    timeout: float,
    on_line,
) -> None:
    """Stream FFmpeg ``trace_headers`` stderr line-by-line in O(1) RAM with strict timeout cleanup."""
    cmd = [
        "ffmpeg", "-hide_banner", "-v", "info", "-nostats",
        "-protocol_whitelist", FFMPEG_LOCAL_PROTOCOL_WHITELIST,
        "-i", safe_path, "-map", "0:v:0", "-c:v", "copy", "-an",
        "-bsf:v", "trace_headers", "-f", "null", "-",
    ]
    try:
        proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    except FileNotFoundError as exc:
        raise RuntimeError(f"ffmpeg binary not found on PATH while auditing {codec_label} NAL units for {path}") from exc

    deadline = time.monotonic() + float(timeout)
    err_tail: deque[str] = deque(maxlen=40)
    timed_out = False

    def _consume_line(raw_line: bytes | str) -> None:
        line = raw_line.decode("utf-8", errors="replace") if isinstance(raw_line, (bytes, bytearray)) else str(raw_line)
        if (stripped := line.strip()):
            err_tail.append(stripped[:240])
        on_line(line)

    stderr = getattr(proc, "stderr", None)
    try:
        if stderr is not None:
            _qcc_drain_stderr_with_deadline(stderr, cmd, timeout, deadline, _consume_line)
    except subprocess.TimeoutExpired:
        timed_out = True
        proc.kill()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass
        raise
    finally:
        if stderr is not None:
            try:
                stderr.close()
            except OSError:
                pass
        if not timed_out:
            try:
                proc.wait(timeout=max(0.05, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                proc.kill()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    pass
                raise

    if proc.returncode != 0:
        raise RuntimeError(
            f"ffmpeg trace_headers exited with code {proc.returncode} while auditing {codec_label} NAL units for {path}: {' | '.join(err_tail)}"
        )


def _stream_hevc_trace_headers(
    path: object,
    safe_path: str,
    timeout: float = DEFAULT_QC_FFMPEG_TIMEOUT,
) -> dict[str, object]:
    """Stream FFmpeg ``trace_headers`` stderr line-by-line in O(1) RAM for HEVC NAL units."""
    idr_w_radl = idr_n_lp = cra_count = bla_count = 0
    vps_count = sps_count = pps_count = 0
    first_vcl_nal: int | None = None
    in_extradata = False

    def _on_line(line: str) -> None:
        nonlocal idr_w_radl, idr_n_lp, cra_count, bla_count, vps_count, sps_count, pps_count, first_vcl_nal, in_extradata
        if "Extradata" in line:
            in_extradata = True
            return
        if "Packet:" in line:
            in_extradata = False
            return
        if in_extradata:
            return
        for match in _HEVC_NAL_TYPE_RE.finditer(line):
            nal_type = int(match.group(1))
            if first_vcl_nal is None and 0 <= nal_type <= 31:
                first_vcl_nal = nal_type
            if nal_type == 19:
                idr_w_radl += 1
            elif nal_type == 20:
                idr_n_lp += 1
            elif nal_type == 21:
                cra_count += 1
            elif nal_type in (16, 17, 18):
                bla_count += 1
            elif nal_type == 32:
                vps_count += 1
            elif nal_type == 33:
                sps_count += 1
            elif nal_type == 34:
                pps_count += 1

    _run_trace_headers_stream(path, safe_path, codec_label="HEVC", timeout=timeout, on_line=_on_line)
    return _build_hevc_nal_summary(
        idr_w_radl,
        idr_n_lp,
        cra_count,
        bla_count,
        first_vcl_nal,
        vps_count=vps_count,
        sps_count=sps_count,
        pps_count=pps_count,
    )


def _stream_h264_trace_headers(
    path: object,
    safe_path: str,
    timeout: float = DEFAULT_QC_FFMPEG_TIMEOUT,
) -> dict[str, object]:
    """Stream FFmpeg ``trace_headers`` stderr line-by-line in O(1) RAM for H.264 NAL and SEI Recovery Point units."""
    idr_count = recovery_point_count = 0
    first_vcl_nal: int | None = None

    def _on_line(line: str) -> None:
        nonlocal idr_count, recovery_point_count, first_vcl_nal
        for match in _HEVC_NAL_TYPE_RE.finditer(line):
            nal_type = int(match.group(1))
            if first_vcl_nal is None and 1 <= nal_type <= 5:
                first_vcl_nal = nal_type
            if nal_type == 5:
                idr_count += 1
        if _H264_RECOVERY_POINT_RE.search(line):
            recovery_point_count += 1

    _run_trace_headers_stream(path, safe_path, codec_label="H.264", timeout=timeout, on_line=_on_line)
    return _build_h264_nal_summary(idr_count, recovery_point_count, first_vcl_nal)


def _probe_video_codec_name(safe_path: str, timeout: float) -> str:
    """Probe the primary video stream codec name via ffprobe; return empty string on error."""
    try:
        c_proc = run_subprocess(
            [
                "ffprobe", "-v", "error",
                "-protocol_whitelist", FFMPEG_LOCAL_PROTOCOL_WHITELIST,
                "-select_streams", "v:0",
                "-show_entries", "stream=codec_name",
                "-of", "default=nw=1:nk=1",
                "-i", safe_path,
            ],
            check=False,
            timeout=timeout,
        )
    except FileNotFoundError:
        return ""
    if c_proc.returncode != 0:
        return ""
    return (c_proc.stdout or "").strip().splitlines()[0].strip().lower() if (c_proc.stdout or "").strip() else ""


def _probe_video_nal_units(path, timeout=DEFAULT_QC_FFMPEG_TIMEOUT) -> dict[str, object] | None:
    """Dispatch O(1)-RAM NAL auditing for HEVC (``hevc``/``h265``) and H.264 (``h264``/``avc``) streams."""
    safe_path = safe_ffmpeg_io_path(path)
    codec_name = _probe_video_codec_name(safe_path, timeout)
    if codec_name in ("hevc", "h265"):
        target = "hevc"
    elif codec_name in ("h264", "avc"):
        target = "h264"
    else:
        return None
    status, mp4_summary = _probe_mp4_video_nal_pure_python(Path(path), target_codec=target)
    if status == target:
        return mp4_summary
    if status == "non_target":
        return None
    if target == "hevc":
        return _stream_hevc_trace_headers(path, safe_path, timeout=timeout)
    return _stream_h264_trace_headers(path, safe_path, timeout=timeout)


def probe_keyframes(path, timeout=DEFAULT_QC_FFMPEG_TIMEOUT):
    """Run compact CSV packet-level ffprobe to compute video keyframe indices, max GOP length, and HEVC/H.264 NAL audit."""
    try:
        proc = run_subprocess(
            [
                "ffprobe",
                "-v",
                "error",
                "-protocol_whitelist",
                FFMPEG_LOCAL_PROTOCOL_WHITELIST,
                "-select_streams",
                "v:0",
                "-show_entries",
                "packet=pts_time,flags",
                "-of",
                "csv=p=0",
                "-i",
                safe_ffmpeg_io_path(path),
            ],
            check=False,
            timeout=timeout,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(f"ffprobe binary not found on PATH while probing keyframes for {path}") from exc
    if proc.returncode != 0:
        stderr_txt = (proc.stderr or "").strip()
        raise RuntimeError(f"ffprobe exited with code {proc.returncode} while probing keyframes for {path}: {stderr_txt}")
    raw_out = proc.stdout or ""
    if raw_out.lstrip().startswith("{"):
        packets = (json.loads(raw_out)).get("packets") or []
        stats = compute_gop_stats_from_packets(packets)
    else:
        csv_packets = [
            {"flags": parts[1].strip() if len(parts) >= 2 else parts[0].strip()}
            for raw_line in raw_out.splitlines()
            if raw_line.strip()
            for parts in [raw_line.strip().split(",")]
        ]
        stats = compute_gop_stats_from_packets(csv_packets)
    video_nal = _probe_video_nal_units(path, timeout=timeout)
    if video_nal is not None:
        stats.update(video_nal)
    return stats


_CANONICAL_QC_CORE_PROFILES = {
    name: project_export_profile(name, view="qc_core")
    for name in CANONICAL_EXPORT_PROFILES
}
EXPORT_PROFILES_QC = {
    **_CANONICAL_QC_CORE_PROFILES,
    **{
        alias: _CANONICAL_QC_CORE_PROFILES[target]
        for alias, target in EXPORT_PROFILE_ALIASES.items()
        if target in _CANONICAL_QC_CORE_PROFILES
    },
}


def _check_export_video_geometry_and_color(
    v,
    *,
    exp_pix: str,
    exp_space: str,
    exp_prim: str,
    valid_trcs: tuple[str, ...],
    exp_range: str,
    require_field_order: bool,
    require_pix_fmt: bool,
    record,
) -> dict[str, object]:
    """Validate SAR/DAR/chroma_location, field_order, pix_fmt, and ITU-R BT.709 color tags."""
    color_std = "ITU-R BT.709"

    def _norm_stream_meta(raw_val):
        text = str(raw_val or "").strip().lower()
        return "" if text in ("", "n/a", "unknown", "none") else text

    sar = _norm_stream_meta(v.get("sample_aspect_ratio"))
    dar = _norm_stream_meta(v.get("display_aspect_ratio"))
    chroma_loc = _norm_stream_meta(v.get("chroma_location"))
    ok_sar = sar == "1:1"
    record(
        "video_sar",
        ok_sar,
        f"video_sar: sample_aspect_ratio={v.get('sample_aspect_ratio')!r} (expected '1:1')" if not ok_sar else "sample_aspect_ratio='1:1'",
        actual=sar or None,
        expected="1:1",
    )
    ok_dar = dar == "16:9"
    record(
        "video_dar",
        ok_dar,
        f"video_dar: display_aspect_ratio={v.get('display_aspect_ratio')!r} (expected '16:9')" if not ok_dar else "display_aspect_ratio='16:9'",
        actual=dar or None,
        expected="16:9",
    )
    ok_chroma = chroma_loc == "left"
    record(
        "chroma_location",
        ok_chroma,
        f"chroma_location: chroma_location={v.get('chroma_location')!r} (expected 'left')" if not ok_chroma else "chroma_location='left'",
        actual=chroma_loc or None,
        expected="left",
    )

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
    ok_col = (c_space, c_prim, c_trc) == (exp_space, exp_prim, valid_trcs[0])
    record(
        "color_bt709",
        ok_col,
        f"color_bt709: ({v.get('color_space')}, {v.get('color_primaries')}, {v.get('color_transfer')}) != ('bt709', 'bt709', 'bt709')"
        if not ok_col
        else "color_space/color_primaries/color_transfer='bt709'",
        actual=color_actual,
        expected={"color_space": exp_space, "color_primaries": exp_prim, "color_transfer": valid_trcs[0]},
    )

    ok_range = c_range == exp_range
    record("color_range", ok_range, f"color_range: color_range={c_range!r} (expected {exp_range!r} limited {color_std})" if not ok_range else f"color_range={exp_range!r} (limited {color_std})", actual=c_range or None, expected=exp_range)
    return {
        "field_order": field_order,
        "pix_fmt": pix_fmt,
        "sample_aspect_ratio": sar,
        "display_aspect_ratio": dar,
        "chroma_location": chroma_loc,
        "color_standard": color_std,
        "color_space": c_space,
        "color_primaries": c_prim,
        "color_transfer": c_trc,
        "color_range": c_range,
    }


def _resolve_expected_video_spec(v_codec: str, spec):
    if spec is not None:
        return (
            str(spec["codec_name"]), str(spec["profile"]), str(spec["pix_fmt"]), spec.get("video_tag"),
            str(spec["color_space"]), str(spec["color_primaries"]), tuple(spec["valid_color_transfers"]), str(spec["color_range"]),
        )
    if v_codec == "hevc":
        return "hevc", "Main", "yuv420p", "hvc1", "bt709", "bt709", ("bt709",), "tv"
    return "h264", "High", "yuv420p", None, "bt709", "bt709", ("bt709",), "tv"


def _check_export_video(
    v, spec, *, require_level, require_field_order, require_pix_fmt, require_video_profile, record,
):
    """Validate video codec, tag, profile, level, geometry, fps, scan, pix_fmt, and SDR BT.709 color."""
    v_codec = str(v.get("codec_name") or "").strip().lower()
    exp_codec, exp_profile, exp_pix, exp_tag, exp_space, exp_prim, valid_trcs, exp_range = _resolve_expected_video_spec(v_codec, spec)

    if not v:
        record("video_codec", False, f"video_codec: missing video stream (expected codec_name={exp_codec!r})", actual=None, expected=exp_codec)
    else:
        ok_codec = v_codec == exp_codec
        record("video_codec", ok_codec, f"video_codec: codec_name={v.get('codec_name')!r} (expected {exp_codec!r})" if not ok_codec else f"codec_name={v_codec!r}", actual=v_codec, expected=exp_codec)
        if exp_tag is not None:
            v_tag = str(v.get("codec_tag_string") or "").strip().lower()
            ok_tag = bool(v_tag) and v_tag == exp_tag
            record("video_codec_tag", ok_tag, f"video_tag: codec_tag_string={v.get('codec_tag_string')!r} (expected {exp_tag!r})" if not ok_tag else f"codec_tag_string={v_tag!r}", actual=v_tag or None, expected=exp_tag)

    v_profile = str(v.get("profile") or "").strip()
    if require_video_profile:
        ok_prof = v_profile == exp_profile
        record("video_profile", ok_prof, f"video_profile: profile={v.get('profile')!r} (expected {exp_profile!r})" if not ok_prof else f"profile={v_profile!r}", actual=v_profile, expected=exp_profile)

    width, height = safe_int(v.get("width")), safe_int(v.get("height"))
    r_fps, avg_fps = parse_frame_rate(v.get("r_frame_rate")), parse_frame_rate(v.get("avg_frame_rate"))
    fps = r_fps if r_fps > 0 else avg_fps
    fps_drift = abs(r_fps - avg_fps) if (r_fps > 0 and avg_fps > 0) else None
    ok_cfr = r_fps > 0 and avg_fps > 0 and fps_drift is not None and fps_drift <= 0.5
    record(
        "video_cfr", ok_cfr,
        (
            f"video_cfr: variable or missing frame rate (r_frame_rate={v.get('r_frame_rate')!r} [{r_fps:.3f}], "
            f"avg_frame_rate={v.get('avg_frame_rate')!r} [{avg_fps:.3f}], drift={fps_drift!r} > 0.5 fps)"
            if not ok_cfr else f"CFR r_frame_rate={r_fps:g} avg_frame_rate={avg_fps:g} (drift={fps_drift:.3f} fps)"
        ),
        actual={"r_frame_rate": round(r_fps, 3), "avg_frame_rate": round(avg_fps, 3), "drift": round(fps_drift, 3) if fps_drift is not None else None},
        expected="r_frame_rate > 0, avg_frame_rate > 0, |r - avg| <= 0.5 fps",
    )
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

    geom_color = _check_export_video_geometry_and_color(
        v, exp_pix=exp_pix, exp_space=exp_space, exp_prim=exp_prim, valid_trcs=valid_trcs,
        exp_range=exp_range, require_field_order=require_field_order, require_pix_fmt=require_pix_fmt, record=record,
    )
    return {
        "codec_name": v_codec, "profile": v_profile, "level": v_level,
        "width": width, "height": height, "fps": round(fps, 3),
        "r_fps": round(r_fps, 3), "avg_fps": round(avg_fps, 3),
        "fps_drift": round(fps_drift, 3) if fps_drift is not None else None,
        **geom_color,
    }, fps


def _check_export_mp4_atoms(mp4_info, record):
    fast_start = edit_list = colr_bt709_limited = None
    colr_info = None
    track_languages: dict[str, str] | None = None
    has_leaked_metadata: bool | None = None
    if mp4_info is None:
        return fast_start, edit_list, colr_info, colr_bt709_limited, track_languages, has_leaked_metadata
    fast_start = bool(mp4_info.get("fast_start"))
    edit_list = bool(mp4_info.get("edit_list"))
    colr_info = mp4_info.get("colr")
    colr_bt709_limited = bool(mp4_info.get("colr_bt709_limited"))
    record("container_fast_start", fast_start, "container_fast_start: moov atom is not before mdat (fast_start=False)" if not fast_start else "moov before mdat (fast_start=True)", actual=fast_start, expected=True)
    record("container_no_edit_list", not edit_list, "container_no_edit_list: MP4 elst edit list present (edit_list=True)" if edit_list else "no MP4 elst edit list (edit_list=False)", actual=edit_list, expected=False)
    record(
        "container_colr_bt709",
        colr_bt709_limited,
        "container_colr_bt709: missing or non-BT.709-limited MP4 colr/nclx atom (expected nclx 1/1/1 full_range_flag=0)"
        if not colr_bt709_limited
        else "MP4 colr/nclx BT.709 limited-range (1/1/1, full_range_flag=0)",
        actual=colr_info,
        expected={"colour_type": "nclx", "colour_primaries": 1, "transfer_characteristics": 1, "matrix_coefficients": 1, "full_range_flag": 0},
    )
    raw_langs = mp4_info.get("track_languages")
    parsed_langs = dict(raw_langs) if isinstance(raw_langs, Mapping) else {}
    if mp4_info.get("video_language") is not None and "vide" not in parsed_langs:
        parsed_langs["vide"] = str(mp4_info["video_language"])
    if mp4_info.get("audio_language") is not None and "soun" not in parsed_langs:
        parsed_langs["soun"] = str(mp4_info["audio_language"])
    if parsed_langs:
        track_languages = parsed_langs
        bad_langs = [
            f"{trk}={lang!r}"
            for trk, lang in parsed_langs.items()
            if trk in ("vide", "soun") and str(lang).strip().lower() != "ara"
        ]
        ok_langs = not bad_langs
        record(
            "container_track_languages",
            ok_langs,
            f"container_track_languages: non-Arabic mdhd language tags ({', '.join(bad_langs)}; expected 'ara')"
            if not ok_langs
            else f"mdhd track languages={parsed_langs}",
            actual=parsed_langs,
            expected={k: "ara" for k in parsed_langs if k in ("vide", "soun")},
        )
    if "has_leaked_metadata" in mp4_info or "metadata_atoms" in mp4_info:
        meta_atoms = list(mp4_info.get("metadata_atoms") or [])
        has_leaked_metadata = bool(mp4_info.get("has_leaked_metadata")) or bool(meta_atoms)
        record(
            "container_clean_metadata",
            not has_leaked_metadata,
            f"container_clean_metadata: leaked container metadata atoms detected ({', '.join(meta_atoms) or 'udta/meta'})"
            if has_leaked_metadata
            else "no leaked container metadata atoms (udta/meta absent)",
            actual=meta_atoms,
            expected=[],
        )
    return fast_start, edit_list, colr_info, colr_bt709_limited, track_languages, has_leaked_metadata


def _check_export_signal_integrity(
    loudness_info,
    *,
    true_peak: float | None,
    audio_channels: int | None,
    record,
    warnings: list[str] | None = None,
) -> tuple[float | None, float | None, float | None, float | None]:
    """Evaluate stereo phase correlation, DC offset, and flat-top clipping from single-pass audio metrics."""
    if not isinstance(loudness_info, Mapping):
        return None, None, None, None
    phase_corr = safe_float(loudness_info.get("phase_correlation_mean"))
    dc_offset = safe_float(loudness_info.get("dc_offset"))
    flat_factor = safe_float(loudness_info.get("flat_factor"))
    peak_level_db = safe_float(loudness_info.get("peak_level_db"))
    is_silent = bool(loudness_info.get("is_silent", False))
    if not is_silent and ("integrated_lufs" in loudness_info or "lufs" in loudness_info):
        raw_lufs = loudness_info.get("integrated_lufs", loudness_info.get("lufs"))
        parsed_lufs = safe_float(raw_lufs)
        if parsed_lufs is None or not math.isfinite(parsed_lufs) or parsed_lufs <= -70.0:
            is_silent = True
    is_mono = audio_channels is not None and int(audio_channels) == 1

    if phase_corr is not None and math.isfinite(phase_corr) and not is_mono and not is_silent:
        ok_phase = phase_corr >= DEFAULT_MIN_PHASE_CORRELATION
        if not ok_phase:
            detail = (
                f"audio_phase_correlation: stereo phase correlation mean {phase_corr:.3f} "
                f"< {DEFAULT_MIN_PHASE_CORRELATION:.2f} (mono fold-down cancellation risk)"
            )
        elif phase_corr < DEFAULT_WARN_PHASE_CORRELATION:
            detail = (
                f"phase correlation mean {phase_corr:.3f} < {DEFAULT_WARN_PHASE_CORRELATION:.2f} "
                f"warning threshold (narrow mono compatibility margin)"
            )
            if warnings is not None:
                warnings.append(f"audio_phase_correlation warning: {detail}")
        else:
            detail = f"stereo phase correlation mean {phase_corr:.3f} >= {DEFAULT_MIN_PHASE_CORRELATION:.2f}"
        record(
            "audio_phase_correlation",
            ok_phase,
            detail,
            actual=round(phase_corr, 4),
            expected=f">= {DEFAULT_MIN_PHASE_CORRELATION:.2f} (warn < {DEFAULT_WARN_PHASE_CORRELATION:.2f})",
        )

    if dc_offset is not None and math.isfinite(dc_offset):
        ok_dc = abs(dc_offset) <= DEFAULT_MAX_DC_OFFSET
        record(
            "audio_dc_offset",
            ok_dc,
            (
                f"audio_dc_offset: |DC offset| {abs(dc_offset):.4f} > {DEFAULT_MAX_DC_OFFSET:.2f}"
                if not ok_dc
                else f"|DC offset| {abs(dc_offset):.4f} <= {DEFAULT_MAX_DC_OFFSET:.2f}"
            ),
            actual=round(dc_offset, 6),
            expected=f"abs <= {DEFAULT_MAX_DC_OFFSET:.2f}",
        )

    if flat_factor is not None and math.isfinite(flat_factor) and not is_silent:
        eff_peak = peak_level_db if (peak_level_db is not None and math.isfinite(peak_level_db)) else true_peak
        peak_clipping = eff_peak is None or (math.isfinite(eff_peak) and eff_peak >= DEFAULT_CLIPPING_PEAK_DB)
        ok_clip = not (flat_factor >= DEFAULT_MAX_FLAT_FACTOR and peak_clipping)
        record(
            "audio_clipping",
            ok_clip,
            (
                f"audio_clipping: flat_factor {flat_factor:.2f} >= {DEFAULT_MAX_FLAT_FACTOR:.1f} "
                f"with peak {eff_peak} dBFS (consecutive flat-top clipped samples)"
                if not ok_clip
                else f"flat_factor {flat_factor:.2f} < {DEFAULT_MAX_FLAT_FACTOR:.1f}"
            ),
            actual={"flat_factor": round(flat_factor, 4), "peak_level_db": eff_peak},
            expected=f"flat_factor < {DEFAULT_MAX_FLAT_FACTOR:.1f}",
        )

    return phase_corr, dc_offset, flat_factor, peak_level_db


def _check_export_loudness(
    loudness_info,
    *,
    standard,
    loudness_target_lufs,
    loudness_tolerance_lu,
    true_peak_max_dbtp,
    loudness_max_lra_lu,
    loudness_max_short_term_lufs,
    loudness_max_momentary_lufs=None,
    audio_channels=None,
    warnings=None,
    record,
):
    if loudness_info is None:
        return None, None, None, None, None, None
    lufs = safe_float(loudness_info.get("integrated_lufs", loudness_info.get("lufs")))
    true_peak = safe_float(loudness_info.get("true_peak_dbtp", loudness_info.get("true_peak")))
    lra = safe_float(loudness_info.get("lra_lu", loudness_info.get("lra")))
    short_term_max = safe_float(loudness_info.get("short_term_max_lufs", loudness_info.get("short_term_max")))
    momentary_max = safe_float(loudness_info.get("momentary_max_lufs", loudness_info.get("momentary_max")))
    lra_applicable = bool(loudness_info.get("lra_applicable", True))
    std_lufs, std_tp, std_tol = STANDARDS.get(standard, STANDARDS["youtube"])
    tgt_lufs = float(std_lufs if loudness_target_lufs is None else loudness_target_lufs)
    tol_lu = float(std_tol if loudness_tolerance_lu is None else loudness_tolerance_lu)
    max_tp = float(std_tp if true_peak_max_dbtp is None else true_peak_max_dbtp)
    max_lra = float(DEFAULT_MAX_SPEECH_LRA_LU if loudness_max_lra_lu is None else loudness_max_lra_lu)
    max_st = float(DEFAULT_MAX_SHORT_TERM_LUFS if loudness_max_short_term_lufs is None else loudness_max_short_term_lufs)
    max_mom = float(DEFAULT_MAX_MOMENTARY_LUFS if loudness_max_momentary_lufs is None else loudness_max_momentary_lufs)
    bad_loud = []
    if lufs is None:
        bad_loud.append(f"integrated loudness unavailable/non-finite (expected {tgt_lufs} +/- {tol_lu} LUFS)")
    elif abs(lufs - tgt_lufs) > tol_lu:
        bad_loud.append(f"integrated loudness {lufs} LUFS outside {tgt_lufs} +/- {tol_lu} LUFS")
    if true_peak is None:
        bad_loud.append(f"true peak unavailable/non-finite (silent or non-finite reading; ceiling {max_tp} dBTP)")
    elif true_peak > max_tp:
        bad_loud.append(f"true peak {true_peak} dBTP > ceiling {max_tp} dBTP")
    if lra is not None and lra_applicable and lra > max_lra:
        bad_loud.append(f"loudness range {lra} LU > EBU Tech 3342 speech ceiling {max_lra} LU")
    if short_term_max is not None and short_term_max > max_st:
        bad_loud.append(f"3s short-term loudness {short_term_max} LUFS > ceiling {max_st} LUFS")
    if momentary_max is not None and momentary_max > max_mom:
        bad_loud.append(f"400ms momentary loudness {momentary_max} LUFS > ceiling {max_mom} LUFS")
    if bad_loud:
        detail = f"audio_loudness: {'; '.join(bad_loud)}"
    else:
        detail = (
            f"{lufs:.2f} LUFS / {true_peak:.2f} dBTP"
            + (f" / LRA {lra:.2f} LU" if lra is not None else "")
            + (f" / S_max {short_term_max:.2f} LUFS" if short_term_max is not None else "")
            + (f" / M_max {momentary_max:.2f} LUFS" if momentary_max is not None else "")
        )
    record(
        "audio_loudness",
        not bad_loud,
        detail,
        actual={
            "lufs": lufs, "true_peak": true_peak, "lra": lra,
            "lra_applicable": lra_applicable, "short_term_max_lufs": short_term_max,
            "momentary_max_lufs": momentary_max,
        },
        expected={
            "lufs": f"{tgt_lufs} +/- {tol_lu}", "true_peak": f"<= {max_tp}",
            "lra": f"<= {max_lra}", "short_term_max_lufs": f"<= {max_st}",
            "momentary_max_lufs": f"<= {max_mom}",
        },
    )
    _check_export_signal_integrity(
        loudness_info,
        true_peak=true_peak,
        audio_channels=audio_channels,
        record=record,
        warnings=warnings,
    )
    return lufs, true_peak, lra, lra_applicable, short_term_max, momentary_max


def _check_export_gop_interval(v, fps, keyframe_info, record):
    """Validate closed-GOP IDR keyframe cadence (<= 2.0s) for video export."""
    max_gop_frames = None
    max_gop_limit = int(round(2.0 * fps)) if fps > 0 else None
    if keyframe_info is None:
        return max_gop_frames, max_gop_limit
    max_gop_frames = safe_int(keyframe_info.get("max_gop_frames"))
    kf_idx = list(keyframe_info.get("keyframe_indices") or [])
    total_frames = safe_int(keyframe_info.get("total_frames"))
    v_codec = str(v.get("codec_name") or "").strip().lower() if v else ""
    nal_codec = str(keyframe_info.get("codec_name") or "").strip().lower()
    is_h264_nal = (
        "recovery_point_count" in keyframe_info
        or nal_codec in ("h264", "avc")
        or (v_codec in ("h264", "avc") and any(k in keyframe_info for k in ("closed_gop", "first_au_is_idr", "idr_count")))
    )
    has_hevc_nal = (not is_h264_nal) and any(
        k in keyframe_info for k in ("closed_gop", "cra_count", "bla_count", "first_au_is_idr")
    )
    has_h264_nal = is_h264_nal and any(
        k in keyframe_info for k in ("recovery_point_count", "closed_gop", "first_au_is_idr", "idr_count")
    )
    cra_count = safe_int(keyframe_info.get("cra_count")) or 0
    bla_count = safe_int(keyframe_info.get("bla_count")) or 0
    recovery_point_count = safe_int(keyframe_info.get("recovery_point_count")) or 0
    idr_count = safe_int(keyframe_info.get("idr_count"))
    first_au_is_idr = keyframe_info.get("first_au_is_idr")
    closed_gop = keyframe_info.get("closed_gop")
    hevc_open_gop = (v_codec == "hevc" or has_hevc_nal) and has_hevc_nal and (
        cra_count > 0
        or bla_count > 0
        or closed_gop is False
        or first_au_is_idr is False
        or (idr_count is not None and idr_count <= 0)
    )
    h264_open_gop = has_h264_nal and (
        recovery_point_count > 0
        or closed_gop is False
        or first_au_is_idr is False
        or (idr_count is not None and idr_count <= 0)
    )
    if (total_frames is not None and total_frames == 0) or not kf_idx:
        record("gop_interval", False, f"gop_interval: no keyframes detected in video stream (total_frames={total_frames})", actual=max_gop_frames, expected=f"<= {max_gop_limit} frames")
    elif kf_idx[0] != 0:
        record("gop_interval", False, f"gop_interval: stream does not start with a keyframe (first keyframe at frame {kf_idx[0]})", actual=kf_idx[0], expected=0)
    elif hevc_open_gop:
        record(
            "gop_interval",
            False,
            f"gop_interval: open-GOP HEVC detected (CRA_NUT={cra_count}, BLA={bla_count}, IDR={idr_count}, first_au_is_idr={first_au_is_idr}); re-encode with open-gop=0 for closed-GOP IDR keyframes",
            actual={"cra_count": cra_count, "bla_count": bla_count, "idr_count": idr_count, "first_au_is_idr": first_au_is_idr, "closed_gop": bool(closed_gop)},
            expected={"cra_count": 0, "bla_count": 0, "first_au_is_idr": True, "closed_gop": True},
        )
    elif h264_open_gop:
        record(
            "gop_interval",
            False,
            f"gop_interval: open-GOP H.264 detected (RecoveryPoint_SEI={recovery_point_count}, IDR={idr_count}, first_au_is_idr={first_au_is_idr}); re-encode with open-gop=0 for closed-GOP IDR keyframes",
            actual={"recovery_point_count": recovery_point_count, "idr_count": idr_count, "first_au_is_idr": first_au_is_idr, "closed_gop": bool(closed_gop)},
            expected={"recovery_point_count": 0, "first_au_is_idr": True, "closed_gop": True},
        )
    elif max_gop_limit is None or max_gop_limit <= 0:
        record("gop_interval", False, f"gop_interval: invalid fps ({fps}) prevents GOP verification", actual=max_gop_frames, expected="<= 2.0 * fps")
    else:
        ok_gop = max_gop_frames is not None and max_gop_frames <= max_gop_limit
        nal_note = f", closed_gop=True (IDR={idr_count})" if (has_hevc_nal or has_h264_nal) else ""
        record("gop_interval", ok_gop, f"gop_interval: max keyframe interval {max_gop_frames} frames > {max_gop_limit} frames (2.0s @ {fps:g} fps)" if not ok_gop else f"max_gop_frames={max_gop_frames} <= {max_gop_limit} (2.0s @ {fps:g} fps{nal_note})", actual=max_gop_frames, expected=max_gop_limit)
    has_hevc_param_counts = (not is_h264_nal) and any(
        k in keyframe_info for k in ("inband_param_set_count", "vps_count", "sps_count", "pps_count")
    )
    if (v_codec == "hevc" or has_hevc_nal) and has_hevc_param_counts:
        vps_count = safe_int(keyframe_info.get("vps_count")) or 0
        sps_count = safe_int(keyframe_info.get("sps_count")) or 0
        pps_count = safe_int(keyframe_info.get("pps_count")) or 0
        inband_count = safe_int(keyframe_info.get("inband_param_set_count"))
        if inband_count is None:
            inband_count = vps_count + sps_count + pps_count
        eff_tag = str(keyframe_info.get("sample_entry_tag") or (v.get("codec_tag_string") if v else "") or "").strip().lower()
        if eff_tag == "hvc1":
            ok_inband = inband_count == 0
            record(
                "hevc_hvc1_inband_headers",
                ok_inband,
                (
                    f"hevc_hvc1_inband_headers: hvc1 track contains {inband_count} forbidden in-band parameter set NAL unit(s) "
                    f"(VPS={vps_count}, SPS={sps_count}, PPS={pps_count}); ISO/IEC 14496-15 requires out-of-band hvcC headers only (omit repeat-headers=1)"
                    if not ok_inband
                    else "hvc1 track has 0 in-band VPS/SPS/PPS NAL units (ISO/IEC 14496-15 compliant)"
                ),
                actual={"sample_entry_tag": eff_tag, "vps_count": vps_count, "sps_count": sps_count, "pps_count": pps_count, "inband_param_set_count": inband_count},
                expected={"sample_entry_tag": "hvc1", "inband_param_set_count": 0},
            )
    return max_gop_frames, max_gop_limit


def _qcc_check_export_audio_and_av(
    fmt,
    v,
    au,
    spec,
    *,
    check_bitrate: bool,
    require_av_parity: bool,
    max_av_drift_s: float,
    record,
) -> tuple[str, int | None, int | None, int | None, float | None, float | None, float | None]:
    """Validate audio codec/channels/sample-rate/bitrate and A/V duration parity."""
    a_codec = str(au.get("codec_name") or "").strip().lower() if au else ""
    a_profile = str(au.get("profile") or "").strip() if au else ""
    a_sr = safe_int(au.get("sample_rate")) if au else None
    a_ch = safe_int(au.get("channels")) if au else None
    a_br = safe_int(au.get("bit_rate")) if au else None
    exp_a_ch = int(spec["audio_channels"]) if (spec is not None and spec.get("audio_channels") is not None) else 2
    exp_a_sr = int(spec["audio_sample_rate"]) if (spec is not None and spec.get("audio_sample_rate") is not None) else 48000
    exp_au = {"codec_name": "aac", "profile": "LC", "sample_rate": exp_a_sr, "channels": exp_a_ch}
    if not au:
        record("audio_stream", False, f"audio_stream: missing audio stream (expected stereo aac LC @ {exp_a_sr} Hz)", actual=None, expected=exp_au)
    else:
        bad_aac_lc = bool(a_profile) and a_profile.upper() != "LC"
        ok_au = a_codec == "aac" and a_sr == exp_a_sr and a_ch == exp_a_ch and not bad_aac_lc
        record(
            "audio_stream", ok_au,
            f"audio_stream: codec={au.get('codec_name')!r}, profile={au.get('profile')!r}, sample_rate={au.get('sample_rate')!r}, channels={au.get('channels')!r} (expected stereo aac LC @ {exp_a_sr} Hz, channels={exp_a_ch})" if not ok_au else f"aac LC @ {exp_a_sr} Hz ({exp_a_ch}ch)",
            actual={"codec_name": a_codec, "profile": a_profile or "LC", "sample_rate": a_sr, "channels": a_ch},
            expected=exp_au,
        )

    if check_bitrate and spec is not None and spec.get("min_audio_bitrate_bps") is not None:
        min_a_bps = int(spec["min_audio_bitrate_bps"])
        target_a_br = str(spec.get("audio_bitrate") or f"{min_a_bps // 1000}k")
        exp_a_br = f">= {min_a_bps} bps floor (target {target_a_br})"
        if not au or a_br is None:
            record("audio_bitrate_bounds", False, f"audio_bitrate_bounds: missing audio bit_rate for profile {spec['name']!r} (expected {exp_a_br})", actual=None, expected=exp_a_br)
        else:
            ok_abr = a_br >= min_a_bps
            record(
                "audio_bitrate_bounds", ok_abr,
                f"audio_bitrate_bounds: {a_br} bps < {min_a_bps} bps calibrated floor for profile {spec['name']!r} (target {target_a_br})" if not ok_abr else f"{a_br} bps >= {min_a_bps} bps floor (target {target_a_br})",
                actual=a_br, expected=exp_a_br,
            )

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
    return a_codec, a_sr, a_ch, a_br, vdur, adur, av_diff


def _check_export_delivery(
    fmt, v, au, spec, *, fps, keyframe_info, mp4_info, loudness_info, standard, check_bitrate,
    require_av_parity, max_av_drift_s, loudness_target_lufs, loudness_tolerance_lu, true_peak_max_dbtp,
    loudness_max_lra_lu=None, loudness_max_short_term_lufs=None, loudness_max_momentary_lufs=None,
    warnings=None, record,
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

    max_gop_frames, max_gop_limit = _check_export_gop_interval(v, fps, keyframe_info, record)
    fast_start, edit_list, colr_info, colr_bt709_limited, track_languages, has_leaked_metadata = _check_export_mp4_atoms(mp4_info, record)
    a_codec, a_sr, a_ch, a_br, vdur, adur, av_diff = _qcc_check_export_audio_and_av(
        fmt, v, au, spec, check_bitrate=check_bitrate, require_av_parity=require_av_parity, max_av_drift_s=max_av_drift_s, record=record,
    )
    lufs, true_peak, lra, lra_applicable, short_term_max, momentary_max = _check_export_loudness(
        loudness_info, standard=standard, loudness_target_lufs=loudness_target_lufs,
        loudness_tolerance_lu=loudness_tolerance_lu, true_peak_max_dbtp=true_peak_max_dbtp,
        loudness_max_lra_lu=loudness_max_lra_lu, loudness_max_short_term_lufs=loudness_max_short_term_lufs,
        loudness_max_momentary_lufs=loudness_max_momentary_lufs, audio_channels=a_ch,
        warnings=warnings, record=record,
    )
    sig_phase = safe_float(loudness_info.get("phase_correlation_mean")) if isinstance(loudness_info, Mapping) else None
    sig_dc = safe_float(loudness_info.get("dc_offset")) if isinstance(loudness_info, Mapping) else None
    sig_flat = safe_float(loudness_info.get("flat_factor")) if isinstance(loudness_info, Mapping) else None
    sig_peak_db = safe_float(loudness_info.get("peak_level_db")) if isinstance(loudness_info, Mapping) else None
    return {
        "max_gop_frames": max_gop_frames, "max_gop_limit_frames": max_gop_limit,
        "fast_start": fast_start, "edit_list": edit_list,
        "colr": colr_info, "colr_bt709_limited": colr_bt709_limited,
        "track_languages": track_languages, "has_leaked_metadata": has_leaked_metadata,
        "audio_codec": a_codec, "audio_sample_rate": a_sr, "audio_channels": a_ch, "audio_bitrate_bps": a_br,
        "lufs": lufs, "true_peak": true_peak, "lra": lra, "lra_applicable": lra_applicable,
        "short_term_max_lufs": short_term_max, "momentary_max_lufs": momentary_max,
        "phase_correlation_mean": sig_phase, "dc_offset": sig_dc, "flat_factor": sig_flat, "peak_level_db": sig_peak_db,
        "video_duration": vdur, "audio_duration": adur, "av_duration_diff_s": av_diff, "video_bitrate_mbps": v_br_mbps,
    }


def evaluate_export_encoding(
    fmt, v=None, au=None, *,
    mp4_info=None, container_info=None, keyframe_info=None, loudness_info=None,
    profile=None, standard="youtube", check_bitrate=True, max_av_drift_s=0.05,
    loudness_target_lufs=None, loudness_tolerance_lu=None, true_peak_max_dbtp=None,
    loudness_max_lra_lu=None, loudness_max_short_term_lufs=None, loudness_max_momentary_lufs=None,
    require_level=True, require_field_order=True, require_pix_fmt=True,
    require_video_profile=True, require_av_parity=True,
):
    """Canonical export encoding evaluator shared across QC, audio mastering, and publish stages."""
    if isinstance(fmt, str) and profile is None:
        profile, fmt = fmt, {}
    elif isinstance(fmt, Mapping) and v is None and au is None and "streams" in fmt:
        streams = fmt.get("streams") or []
        v = next((s for s in streams if isinstance(s, Mapping) and s.get("codec_type") == "video"), {})
        au = next((s for s in streams if isinstance(s, Mapping) and s.get("codec_type") == "audio"), {})
        fmt = fmt.get("format") or {}

    v, au = v or {}, au or {}
    checks: dict[str, dict[str, object]] = {}
    violations: list[str] = []
    warnings: list[str] = []

    def record(name, ok, detail, *, actual=None, expected=None):
        checks[name] = {"ok": bool(ok), "detail": detail, "actual": actual, "expected": expected}
        if not ok:
            violations.append(detail)

    spec = None
    try:
        spec = resolve_export_profile(profile, width=safe_int(v.get("width")), height=safe_int(v.get("height")), view="qc_core")
    except ValueError:
        record("export_profile", False, f"export_profile: unsupported profile {profile!r}", actual=profile, expected=sorted(EXPORT_PROFILES_QC))

    video_metrics, fps = _check_export_video(
        v, spec, require_level=require_level, require_field_order=require_field_order,
        require_pix_fmt=require_pix_fmt, require_video_profile=require_video_profile, record=record,
    )
    delivery_metrics = _check_export_delivery(
        fmt, v, au, spec, fps=fps, keyframe_info=keyframe_info,
        mp4_info=mp4_info if mp4_info is not None else container_info,
        loudness_info=loudness_info, standard=standard, check_bitrate=check_bitrate,
        require_av_parity=require_av_parity, max_av_drift_s=max_av_drift_s,
        loudness_target_lufs=loudness_target_lufs, loudness_tolerance_lu=loudness_tolerance_lu,
        true_peak_max_dbtp=true_peak_max_dbtp, loudness_max_lra_lu=loudness_max_lra_lu,
        loudness_max_short_term_lufs=loudness_max_short_term_lufs,
        loudness_max_momentary_lufs=loudness_max_momentary_lufs, warnings=warnings, record=record,
    )
    report = {
        "ok": not violations, "profile": spec["name"] if spec else None,
        "checks": checks, "violations": violations, "warnings": warnings,
        "metrics": {**video_metrics, **delivery_metrics},
    }
    return [("FAIL", msg) for msg in violations], report


_EBUR128_NUM_PATTERN = r"(-?[\d.]+|-?inf|nan)"
_EBUR128_I_RE = re.compile(r"I:\s+" + _EBUR128_NUM_PATTERN + r"\s+LUFS", re.IGNORECASE)
_EBUR128_LRA_RE = re.compile(r"LRA:\s+" + _EBUR128_NUM_PATTERN + r"\s+LU", re.IGNORECASE)
_EBUR128_TP_RE = re.compile(r"Peak:\s+" + _EBUR128_NUM_PATTERN + r"\s+dBFS", re.IGNORECASE)
_EBUR128_SHORT_TERM_RE = re.compile(r"\bt:\s*([\d.]+)\b.*?\bS:\s*" + _EBUR128_NUM_PATTERN + r"\b", re.IGNORECASE)
_EBUR128_MOMENTARY_RE = re.compile(r"\bt:\s*([\d.]+)\b.*?\bM:\s*" + _EBUR128_NUM_PATTERN + r"\b", re.IGNORECASE)
_BLACKDETECT_RE = re.compile(r"black_start:([\d.]+) black_end:([\d.]+) black_duration:([\d.]+)")
_FREEZE_START_RE = re.compile(r"freeze_start: ([\d.]+)")
_FREEZE_DUR_RE = re.compile(r"freeze_duration: ([\d.]+)")
_SILENCE_START_RE = re.compile(r"silence_start: (-?[\d.]+)")
_SILENCE_DUR_RE = re.compile(r"silence_duration: ([\d.]+)")
_PHASE_META_RE = re.compile(r"lavfi\.aphasemeter\.phase\s*=\s*" + _EBUR128_NUM_PATTERN, re.IGNORECASE)
_ASTATS_DC_RE = re.compile(r"DC offset:\s*" + _EBUR128_NUM_PATTERN, re.IGNORECASE)
_ASTATS_FLAT_RE = re.compile(r"Flat factor:\s*" + _EBUR128_NUM_PATTERN, re.IGNORECASE)
_ASTATS_PEAK_RE = re.compile(r"Peak level dB:\s*" + _EBUR128_NUM_PATTERN, re.IGNORECASE)
_ASTATS_META_DC_RE = re.compile(r"lavfi\.astats\.Overall\.DC_offset\s*=\s*" + _EBUR128_NUM_PATTERN, re.IGNORECASE)
_ASTATS_META_FLAT_RE = re.compile(r"lavfi\.astats\.Overall\.Flat_factor\s*=\s*" + _EBUR128_NUM_PATTERN, re.IGNORECASE)
_ASTATS_META_PEAK_RE = re.compile(r"lavfi\.astats\.Overall\.Peak_level\s*=\s*" + _EBUR128_NUM_PATTERN, re.IGNORECASE)


def _parse_audio_signal_integrity_stderr(err: str) -> dict[str, float | None]:
    """Parse stereo phase correlation mean, overall DC offset, flat factor, and peak level from single-pass stderr."""
    phases: list[float] = []
    for raw in _PHASE_META_RE.findall(err):
        val = _parse_raw_loudness_float(raw)
        if val is not None and math.isfinite(val):
            phases.append(val)
    phase_mean = (sum(phases) / len(phases)) if phases else None

    overall_idx = err.rfind("Overall")
    overall_tail = err[overall_idx:] if overall_idx >= 0 else ""

    def _finite_match(primary_re: re.Pattern[str], fallback_re: re.Pattern[str]) -> float | None:
        m = primary_re.search(overall_tail) if overall_tail else None
        raw_val = m.group(1) if m else None
        if raw_val is None:
            hits = fallback_re.findall(err)
            raw_val = hits[-1] if hits else None
        parsed_val = _parse_raw_loudness_float(raw_val)
        return parsed_val if (parsed_val is not None and math.isfinite(parsed_val)) else None

    return {
        "phase_correlation_mean": phase_mean,
        "dc_offset": _finite_match(_ASTATS_DC_RE, _ASTATS_META_DC_RE),
        "flat_factor": _finite_match(_ASTATS_FLAT_RE, _ASTATS_META_FLAT_RE),
        "peak_level_db": _finite_match(_ASTATS_PEAK_RE, _ASTATS_META_PEAK_RE),
    }


def _parse_ebur128_stderr(err):
    """Parse integrated LUFS, LRA, True Peak, 3s short-term S_max, 400ms momentary M_max,
    and EBU Tech 3342 LRA applicability from ffmpeg ``ebur128=peak=true`` stderr."""
    idx = err.rfind("Summary:")
    tail = err[idx:] if idx >= 0 else err
    m_i = _EBUR128_I_RE.search(tail)
    m_lra = _EBUR128_LRA_RE.search(tail)
    m_tp = _EBUR128_TP_RE.search(tail)
    if not m_i or not m_tp:
        return None
    frame_matches = _EBUR128_SHORT_TERM_RE.findall(err)
    momentary_matches = _EBUR128_MOMENTARY_RE.findall(err)
    has_frames = bool(frame_matches or momentary_matches)
    t_vals: list[float] = []
    valid_s_vals: list[float] = []
    valid_m_vals: list[float] = []
    for t_raw, s_raw in frame_matches:
        t_v = _parse_raw_loudness_float(t_raw)
        if t_v is not None and math.isfinite(t_v):
            t_vals.append(t_v)
        s_v = _parse_raw_loudness_float(s_raw)
        if s_v is not None and math.isfinite(s_v) and s_v > -70.0:
            valid_s_vals.append(s_v)
    for t_raw, m_raw in momentary_matches:
        t_v = _parse_raw_loudness_float(t_raw)
        if t_v is not None and math.isfinite(t_v):
            t_vals.append(t_v)
        m_v = _parse_raw_loudness_float(m_raw)
        if m_v is not None and math.isfinite(m_v) and m_v > -70.0:
            valid_m_vals.append(m_v)
    duration_s = max(t_vals) if t_vals else None
    short_term_max = max(valid_s_vals) if valid_s_vals else None
    momentary_max = max(valid_m_vals) if valid_m_vals else None
    lra_applicable = True if not has_frames else (
        len(valid_s_vals) >= 2 or (duration_s is not None and duration_s >= 4.0)
    )
    return {
        "lufs": float(m_i.group(1)),
        "lra": float(m_lra.group(1)) if m_lra else 0.0,
        "true_peak": float(m_tp.group(1)),
        "short_term_max_lufs": short_term_max,
        "short_term_block_count": len(valid_s_vals) if has_frames else None,
        "momentary_max_lufs": momentary_max,
        "momentary_block_count": len(valid_m_vals) if has_frames else None,
        "duration_s": duration_s,
        "lra_applicable": lra_applicable,
    }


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


def _build_unparsed_loudness_result(
    *,
    standard: str,
    target_lufs: float,
    target_tp: float,
    max_lra_lu: float,
    max_short_term_lufs: float,
    max_momentary_lufs: float,
    include_silence: bool,
    err: str,
) -> dict[str, object]:
    """Return a deterministic unparsed/silent loudness payload when ebur128 & loudnorm summary is absent."""
    result: dict[str, object] = {
        "standard": standard,
        "integrated_lufs": float("-inf"),
        "true_peak_dbtp": float("-inf"),
        "lra_lu": 0.0,
        "short_term_max_lufs": None,
        "momentary_max_lufs": None,
        "lufs": float("-inf"),
        "true_peak": float("-inf"),
        "lra": 0.0,
        "threshold_lufs": float("-inf"),
        "target_offset": None,
        "target_lufs": target_lufs,
        "target_tp": target_tp,
        "max_lra_lu": float(max_lra_lu),
        "max_short_term_lufs": float(max_short_term_lufs),
        "max_momentary_lufs": float(max_momentary_lufs),
        "lra_applicable": False,
        "is_silent": True,
        "finite": False,
        "within_lufs": False,
        "within_tp": False,
        "within_lra": False,
        "within_short_term": False,
        "within_momentary": False,
        "phase_correlation_mean": None,
        "dc_offset": None,
        "flat_factor": None,
        "peak_level_db": None,
        "within_phase": True,
        "phase_warning": False,
        "within_dc_offset": True,
        "within_clipping": True,
        "within_target": False,
        "parsed": False,
    }
    if include_silence:
        _, _, silence = _parse_detector_stderr(err, 0.0)
        result["silence"] = silence
    return result


def _qcc_build_loudness_report(
    *,
    standard: str,
    integrated: float | None,
    true_peak: float | None,
    lra: float | None,
    short_term_max: float | None,
    momentary_max: float | None,
    lra_applicable: bool,
    thresh: float | None,
    offset: float | None,
    target_lufs: float,
    target_tp: float,
    tol_lu: float,
    tp_tolerance_db: float,
    max_lra_lu: float,
    max_short_term_lufs: float,
    max_momentary_lufs: float,
    phase_correlation_mean: float | None = None,
    dc_offset: float | None = None,
    flat_factor: float | None = None,
    peak_level_db: float | None = None,
) -> dict[str, object]:
    """Assemble the canonical loudness and signal-integrity dictionary from single-pass FFmpeg values."""
    finite = (
        integrated is not None and math.isfinite(integrated)
        and true_peak is not None and math.isfinite(true_peak)
        and lra is not None and math.isfinite(lra)
    )
    is_silent = integrated is None or not math.isfinite(integrated) or integrated <= -70.0
    within_lufs = finite and abs(integrated - target_lufs) <= tol_lu
    within_tp = finite and true_peak <= (target_tp + float(tp_tolerance_db))
    within_lra = True if not lra_applicable else (finite and lra <= float(max_lra_lu))
    within_short_term = True if short_term_max is None else (math.isfinite(short_term_max) and short_term_max <= float(max_short_term_lufs))
    within_momentary = True if momentary_max is None else (math.isfinite(momentary_max) and momentary_max <= float(max_momentary_lufs))

    eff_phase = None if (is_silent or phase_correlation_mean is None or not math.isfinite(phase_correlation_mean)) else phase_correlation_mean
    within_phase = True if eff_phase is None else (eff_phase >= DEFAULT_MIN_PHASE_CORRELATION)
    phase_warning = eff_phase is not None and (DEFAULT_MIN_PHASE_CORRELATION <= eff_phase < DEFAULT_WARN_PHASE_CORRELATION)
    within_dc_offset = True if (dc_offset is None or not math.isfinite(dc_offset)) else (abs(dc_offset) <= DEFAULT_MAX_DC_OFFSET)
    eff_peak = peak_level_db if (peak_level_db is not None and math.isfinite(peak_level_db)) else true_peak
    clip_peak_active = eff_peak is None or (math.isfinite(eff_peak) and eff_peak >= DEFAULT_CLIPPING_PEAK_DB)
    within_clipping = True if (is_silent or flat_factor is None or not math.isfinite(flat_factor)) else not (flat_factor >= DEFAULT_MAX_FLAT_FACTOR and clip_peak_active)

    def _fmt(val: float | None, digits: int = 3) -> float | None:
        return None if val is None else (round(val, digits) if math.isfinite(val) else val)

    return {
        "standard": standard,
        "integrated_lufs": _fmt(integrated), "true_peak_dbtp": _fmt(true_peak), "lra_lu": _fmt(lra),
        "short_term_max_lufs": _fmt(short_term_max), "momentary_max_lufs": _fmt(momentary_max),
        "lufs": _fmt(integrated), "true_peak": _fmt(true_peak), "lra": _fmt(lra),
        "threshold_lufs": _fmt(thresh), "target_offset": _fmt(offset),
        "target_lufs": target_lufs, "target_tp": target_tp,
        "max_lra_lu": float(max_lra_lu), "max_short_term_lufs": float(max_short_term_lufs),
        "max_momentary_lufs": float(max_momentary_lufs), "lra_applicable": lra_applicable,
        "phase_correlation_mean": _fmt(eff_phase, 4),
        "dc_offset": _fmt(dc_offset, 6),
        "flat_factor": _fmt(flat_factor, 4),
        "peak_level_db": _fmt(peak_level_db, 3),
        "is_silent": is_silent, "finite": finite, "within_lufs": within_lufs, "within_tp": within_tp,
        "within_lra": within_lra, "within_short_term": within_short_term, "within_momentary": within_momentary,
        "within_phase": within_phase, "phase_warning": phase_warning,
        "within_dc_offset": within_dc_offset, "within_clipping": within_clipping,
        "within_target": (
            within_lufs and within_tp and within_lra and within_short_term and within_momentary
            and within_phase and within_dc_offset and within_clipping
        ),
        "parsed": True,
    }


AUDIO_MEASUREMENT_FILTER_CHAIN = (
    "ebur128=peak=true,aphasemeter=video=0,"
    "ametadata=mode=print:key=lavfi.aphasemeter.phase,astats=metadata=1:reset=0"
)


def _qcc_format_signal_integrity(sig: Mapping[str, float | None], *, lufs: float | None) -> dict[str, object]:
    """Normalize and round parsed aphasemeter/astats signal-integrity fields with silence gating."""
    is_silent = lufs is None or not math.isfinite(lufs) or lufs <= -70.0
    raw_phase = sig.get("phase_correlation_mean")
    eff_phase = None if (is_silent or raw_phase is None or not math.isfinite(raw_phase)) else raw_phase

    def _fmt(val: float | None, digits: int) -> float | None:
        return None if val is None else (round(val, digits) if math.isfinite(val) else val)

    return {
        "phase_correlation_mean": _fmt(eff_phase, 4),
        "dc_offset": _fmt(sig.get("dc_offset"), 6),
        "flat_factor": _fmt(sig.get("flat_factor"), 4),
        "peak_level_db": _fmt(sig.get("peak_level_db"), 3),
        "is_silent": is_silent,
    }


def measure_loudness(
    media_path: str | Path,
    *,
    standard: str = "youtube",
    tolerance_lu: float | None = None,
    tp_tolerance_db: float = 0.0,
    max_lra_lu: float = DEFAULT_MAX_SPEECH_LRA_LU,
    max_short_term_lufs: float = DEFAULT_MAX_SHORT_TERM_LUFS,
    max_momentary_lufs: float = DEFAULT_MAX_MOMENTARY_LUFS,
    timeout: float = DEFAULT_QC_FFMPEG_TIMEOUT,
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
    safe_media = safe_ffmpeg_io_path(media_path, label="media_path")
    target_lufs, target_tp, default_tol = STANDARDS[standard]
    tol_lu = float(default_tol if tolerance_lu is None else tolerance_lu)

    af_chain = (
        f"{AUDIO_MEASUREMENT_FILTER_CHAIN},silencedetect=n=-50dB:d={float(silence_d):g}"
        if include_silence
        else AUDIO_MEASUREMENT_FILTER_CHAIN
    )
    proc = run_subprocess(
        [
            "ffmpeg", "-hide_banner", "-nostats", "-vn",
            "-protocol_whitelist", FFMPEG_LOCAL_PROTOCOL_WHITELIST,
            "-i", safe_media, "-map", "0:a:0", "-af", af_chain, "-f", "null", "-",
        ],
        check=True, on_error="raise", timeout=timeout,
    )
    err = proc.stderr or ""
    parsed = _parse_ebur128_stderr(err)
    sig = _parse_audio_signal_integrity_stderr(err)
    thresh = offset = short_term_max = momentary_max = None
    lra_applicable = True
    if parsed is not None:
        integrated, true_peak, lra = parsed["lufs"], parsed["true_peak"], parsed["lra"]
        short_term_max, momentary_max = parsed.get("short_term_max_lufs"), parsed.get("momentary_max_lufs")
        lra_applicable = bool(parsed.get("lra_applicable", True))
    else:
        ln_data = parse_loudnorm_json_stderr(err)
        if ln_data is None:
            return _build_unparsed_loudness_result(
                standard=standard, target_lufs=target_lufs, target_tp=target_tp, max_lra_lu=max_lra_lu,
                max_short_term_lufs=max_short_term_lufs, max_momentary_lufs=max_momentary_lufs,
                include_silence=include_silence, err=err,
            )
        integrated = _parse_raw_loudness_float(ln_data.get("input_i"))
        true_peak = _parse_raw_loudness_float(ln_data.get("input_tp"))
        lra = _parse_raw_loudness_float(ln_data.get("input_lra"))
        thresh = _parse_raw_loudness_float(ln_data.get("input_thresh"))
        offset = _parse_raw_loudness_float(ln_data.get("target_offset"))

    res = _qcc_build_loudness_report(
        standard=standard, integrated=integrated, true_peak=true_peak, lra=lra,
        short_term_max=short_term_max, momentary_max=momentary_max, lra_applicable=lra_applicable,
        thresh=thresh, offset=offset, target_lufs=target_lufs, target_tp=target_tp, tol_lu=tol_lu,
        tp_tolerance_db=tp_tolerance_db, max_lra_lu=max_lra_lu,
        max_short_term_lufs=max_short_term_lufs, max_momentary_lufs=max_momentary_lufs,
        phase_correlation_mean=sig["phase_correlation_mean"],
        dc_offset=sig["dc_offset"],
        flat_factor=sig["flat_factor"],
        peak_level_db=sig["peak_level_db"],
    )
    if include_silence:
        _, _, silence = _parse_detector_stderr(err, 0.0)
        res["silence"] = silence
    return res


def loudness(path, timeout: float = DEFAULT_QC_FFMPEG_TIMEOUT):
    """Return integrated, LRA, true-peak, short-term/momentary maxima, LRA applicability, and signal-integrity metrics."""
    res = measure_loudness(path, timeout=timeout)
    if not res.get("parsed"):
        raise RuntimeError(f"Unable to parse ebur128 Summary from ffmpeg output for {path}")
    return {
        "lufs": res["lufs"],
        "lra": res["lra"],
        "true_peak": res["true_peak"],
        "short_term_max_lufs": res.get("short_term_max_lufs"),
        "momentary_max_lufs": res.get("momentary_max_lufs"),
        "lra_applicable": bool(res.get("lra_applicable", True)),
        "phase_correlation_mean": res.get("phase_correlation_mean"),
        "dc_offset": res.get("dc_offset"),
        "flat_factor": res.get("flat_factor"),
        "peak_level_db": res.get("peak_level_db"),
        "is_silent": bool(res.get("is_silent", False)),
    }


def _parse_detector_stderr(err, total):
    """Parse blackdetect, freezedetect, and silencedetect intervals from ffmpeg stderr."""
    black = [{"start": float(a), "end": float(b), "duration": float(c)} for a, b, c in
             _BLACKDETECT_RE.findall(err)]
    f_start = [float(x) for x in _FREEZE_START_RE.findall(err)]
    f_dur = [float(x) for x in _FREEZE_DUR_RE.findall(err)]
    if len(f_start) > len(f_dur):                      # a freeze that lasts until the end prints no duration
        f_dur.append(max(0.0, float(total) - f_start[-1]))
    freeze = [{"start": s, "duration": d} for s, d in zip(f_start, f_dur)]
    s_start = [float(x) for x in _SILENCE_START_RE.findall(err)]
    s_dur = [float(x) for x in _SILENCE_DUR_RE.findall(err)]
    silence = [{"start": s, "duration": d} for s, d in zip(s_start, s_dur)]
    return black, freeze, silence


def detectors(path, black_d, freeze_d, silence_d, total):
    err = run(["ffmpeg", "-hide_banner", "-nostats", "-protocol_whitelist", FFMPEG_LOCAL_PROTOCOL_WHITELIST,
               "-i", safe_ffmpeg_io_path(path),
               "-vf", f"scale=640:-2,blackdetect=d={black_d}:pix_th=0.07:pic_th=1.0,freezedetect=n=-80dB:d={freeze_d}",
               "-af", f"silencedetect=n=-50dB:d={silence_d}", "-f", "null", "-"]).stderr
    return _parse_detector_stderr(err, total)


SRGB_LIN_LUT = tuple((c / 255.0) / 12.92 if (c / 255.0) <= 0.04045 else (((c / 255.0) + 0.055) / 1.055) ** 2.4 for c in range(256))


DEFAULT_FLASH_SAMPLE_FPS = 60
FLASH_LOCAL_BLOCK_AREA_THRESHOLD = 0.25  # WCAG 2.2 SC 2.3.1: >=25% of any 10-degree visual-field window


def resolve_flash_sample_fps(native_fps=None, sample_fps=None):
    """Resolve flash screening sample rate: never downsample below native_fps (minimum 60fps default)."""
    if sample_fps is not None:
        return int(max(1, round(float(sample_fps))))
    if native_fps is not None and float(native_fps) > 0:
        return int(max(DEFAULT_FLASH_SAMPLE_FPS, math.ceil(float(native_fps))))
    return DEFAULT_FLASH_SAMPLE_FPS


def grid_block_slices(n_pix, width=None, height=None):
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


def worst_1s_opposing_transitions(opposing_events, sample_fps):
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


def _append_flash_block_events_numpy(
    grid_spec,
    opp_gen,
    opp_red,
    gen_opp_count: int,
    red_opp_count: int,
    gen_block_events: list[list[int]],
    red_block_events: list[list[int]],
) -> None:
    """Append per-block WCAG 2.2 SC 2.3.1 local opposing-transition flags for one frame."""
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


def _qcc_step_red_flash_state(red_val, sat_red, red_min, red_max, red_min_sat, red_max_sat, prev_red_dir):
    """Update saturated-red extremum state machine in-place and return (opp_red, red_opp_count)."""
    pos_red = ((red_val - red_min) >= 20.0) & (sat_red | red_min_sat)
    neg_red = ((red_max - red_val) >= 20.0) & (sat_red | red_max_sat)
    opp_red = (pos_red & (prev_red_dir == -1)) | (neg_red & (prev_red_dir == 1))
    red_opp_count = int(opp_red.sum())
    prev_red_dir[pos_red] = 1
    prev_red_dir[neg_red] = -1

    new_red_min, eq_red_min = red_val < red_min, red_val == red_min
    if new_red_min.any():
        red_min[new_red_min] = red_val[new_red_min]
        red_min_sat[new_red_min] = sat_red[new_red_min]
    if eq_red_min.any():
        red_min_sat[eq_red_min] |= sat_red[eq_red_min]

    new_red_max, eq_red_max = red_val > red_max, red_val == red_max
    if new_red_max.any():
        red_max[new_red_max] = red_val[new_red_max]
        red_max_sat[new_red_max] = sat_red[new_red_max]
    if eq_red_max.any():
        red_max_sat[eq_red_max] |= sat_red[eq_red_max]

    triggered_red = pos_red | neg_red
    if triggered_red.any():
        red_min[triggered_red] = red_val[triggered_red]
        red_max[triggered_red] = red_val[triggered_red]
        red_min_sat[triggered_red] = sat_red[triggered_red]
        red_max_sat[triggered_red] = sat_red[triggered_red]
    return opp_red, red_opp_count


def analyze_rgb_frames_numpy(frames, np_mod, area_threshold, width=None, height=None):
    """Streaming vectorized RGB24 frame analyzer (O(1) RAM: fixed per-pixel extremum state arrays).

    Uses a per-pixel monotonic extremum state machine for both general relative luminance and
    saturated-red transitions (catching multi-frame 60 fps ramps as well as 1-frame strobes)
    across the whole frame AND localized 3x3 (10-degree field) + 2x2 quadrant blocks.
    Uses identical-frame fast-skip and zero-opposing-pixel grid skip for 60fps hold-and-cut renders.
    """
    lut = np_mod.array(SRGB_LIN_LUT, dtype=np_mod.float64)
    prev_raw = prev_arr = lum_min = lum_max = prev_gen_dir = None
    red_min = red_max = red_min_sat = red_max_sat = prev_red_dir = None
    gen_events: list[int] = []
    red_events: list[int] = []
    gen_block_events = red_block_events = grid_spec = None
    frame_count = 0

    def _push_zero() -> None:
        gen_events.append(0)
        red_events.append(0)
        for bi in range(len(gen_block_events)):
            gen_block_events[bi].append(0)
            red_block_events[bi].append(0)

    for raw in frames:
        if prev_raw is not None and isinstance(raw, bytes) and raw == prev_raw:
            _push_zero()
            frame_count += 1
            continue
        arr = np_mod.frombuffer(raw, dtype=np_mod.uint8)
        if arr.size == 0 or arr.size % 3 != 0:
            continue
        if prev_arr is not None and arr.size == prev_arr.size and np_mod.array_equal(arr, prev_arr):
            _push_zero()
            frame_count += 1
            continue

        n_pix = arr.size // 3
        if grid_spec is None:
            grid_spec = grid_block_slices(n_pix, width=width, height=height)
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

        if lum_min is not None:
            pos_gen = ((lum - lum_min) >= 0.10) & (lum_min < 0.80)
            neg_gen = ((lum_max - lum) >= 0.10) & (lum < 0.80)
            opp_gen = (pos_gen & (prev_gen_dir == -1)) | (neg_gen & (prev_gen_dir == 1))
            gen_opp_count = int(opp_gen.sum())
            gen_events.append(1 if (gen_opp_count / n_pix) >= area_threshold else 0)
            prev_gen_dir[pos_gen] = 1
            prev_gen_dir[neg_gen] = -1
            lum_min = np_mod.minimum(lum_min, lum)
            lum_max = np_mod.maximum(lum_max, lum)
            triggered_gen = pos_gen | neg_gen
            if triggered_gen.any():
                lum_min[triggered_gen] = lum[triggered_gen]
                lum_max[triggered_gen] = lum[triggered_gen]

            opp_red, red_opp_count = _qcc_step_red_flash_state(
                red_val, sat_red, red_min, red_max, red_min_sat, red_max_sat, prev_red_dir
            )
            red_events.append(1 if (red_opp_count / n_pix) >= area_threshold else 0)
            _append_flash_block_events_numpy(
                grid_spec, opp_gen, opp_red, gen_opp_count, red_opp_count, gen_block_events, red_block_events,
            )
        else:
            lum_min, lum_max = lum.copy(), lum.copy()
            prev_gen_dir = np_mod.zeros(lum.shape, dtype=np_mod.int8)
            red_min, red_max = red_val.copy(), red_val.copy()
            red_min_sat, red_max_sat = sat_red.copy(), sat_red.copy()
            prev_red_dir = np_mod.zeros(lum.shape, dtype=np_mod.int8)
            _push_zero()

        prev_raw = raw if isinstance(raw, bytes) else bytes(raw)
        prev_arr = arr.copy() if not isinstance(raw, bytes) else arr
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
    import numpy as np_mod

    gen_events, red_events, gen_blocks, red_blocks, frame_count = analyze_rgb_frames_numpy(
        frames, np_mod, area_threshold, width=width, height=height
    )

    worst_gen, worst_gen_t = worst_1s_opposing_transitions(gen_events, sample_fps)
    worst_red, worst_red_t = worst_1s_opposing_transitions(red_events, sample_fps)
    localized_triggered = False
    for b_events in gen_blocks:
        bw, bt = worst_1s_opposing_transitions(b_events, sample_fps)
        if bw > max_transitions_per_s:
            localized_triggered = True
        if bw > worst_gen:
            worst_gen, worst_gen_t = bw, bt
    for b_events in red_blocks:
        bw, bt = worst_1s_opposing_transitions(b_events, sample_fps)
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


def stream_rgb24_frames(path, sample_fps=DEFAULT_FLASH_SAMPLE_FPS, width=160, height=90, timeout=DEFAULT_QC_FFMPEG_TIMEOUT):
    """Yield raw RGB24 frames from ffmpeg in O(1) memory with an enforced wall-clock deadline."""
    frame_bytes = width * height * 3
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-protocol_whitelist",
        FFMPEG_LOCAL_PROTOCOL_WHITELIST,
        "-i",
        safe_ffmpeg_io_path(path),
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


def flash_screen(path, sample_fps=DEFAULT_FLASH_SAMPLE_FPS, max_transitions_per_s=6, width=160, height=90, timeout=DEFAULT_QC_FFMPEG_TIMEOUT):
    """Streaming WCAG 2.2 SC 2.3.1 general-luminance + saturated-red flash screener."""
    eff_fps = resolve_flash_sample_fps(sample_fps=sample_fps)
    return analyze_rgb_frames(
        stream_rgb24_frames(path, sample_fps=eff_fps, width=width, height=height, timeout=timeout),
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
        "-protocol_whitelist", FFMPEG_LOCAL_PROTOCOL_WHITELIST,
        "-i", safe_ffmpeg_io_path(path),
        "-filter_complex", fc,
        "-map", "[vdet_out]",
    ]
    if has_audio:
        af_chain = (
            f"silencedetect=n=-50dB:d={silence_d},{AUDIO_MEASUREMENT_FILTER_CHAIN}"
            if include_loudness
            else f"silencedetect=n=-50dB:d={silence_d}"
        )
        cmd.extend(["-map", "0:a:0", "-af", af_chain])
    cmd.extend(["-f", "null", "-", "-map", "[vflash_out]", "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"])
    if frames_dir:
        cmd.extend(["-map", "[vjpg_out]", "-q:v", "2", safe_ffmpeg_io_path(Path(frames_dir) / "%05d.jpg")])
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
    timeout=DEFAULT_QC_FFMPEG_TIMEOUT,
    include_loudness=False,
    frames_dir=None,
):
    """Execute black/freeze/silence detection, optional ebur128 loudness & frame extraction,
    frame-0 uniformity, and WCAG flash screening in ONE decode pass."""
    if frames_dir:
        Path(frames_dir).mkdir(parents=True, exist_ok=True)
    eff_fps = resolve_flash_sample_fps(sample_fps=sample_fps)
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
    if ld is not None:
        sig = _parse_audio_signal_integrity_stderr(err_text)
        ld.update(_qcc_format_signal_integrity(sig, lufs=safe_float(ld.get("lufs"))))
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


def opening_frame_uniform(path, timeout=DEFAULT_QC_FFMPEG_TIMEOUT):
    """True when frame 0 is one flat colour (an empty opening). Brand marks or background motion make it non-uniform."""
    raw = run_subprocess(
        ["ffmpeg", "-v", "error", "-protocol_whitelist", FFMPEG_LOCAL_PROTOCOL_WHITELIST,
         "-i", safe_ffmpeg_io_path(path), "-frames:v", "1", "-vf", "scale=160:90,format=gray",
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
    """Inspect MP4/MOV container atoms via streaming seeks (O(1) memory, safe for multi-GB 8K60 files).

    Returns the complete 12-key dictionary from ``inspect_mp4(path)`` so ``qc_core.main()``
    enforces ``container_colr_bt709``, ``container_track_languages``, and
    ``container_clean_metadata`` identically to ``verify_master_export``.
    """
    return inspect_mp4(path)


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
    run(["ffmpeg", "-v", "error", "-y", "-protocol_whitelist", FFMPEG_LOCAL_PROTOCOL_WHITELIST,
         "-i", safe_ffmpeg_io_path(path), "-vf", "fps=1", "-q:v", "2", safe_ffmpeg_io_path(Path(out_dir) / "%05d.jpg")])
    return len(list(Path(out_dir).glob("*.jpg")))


_DEFAULT_PROBE = probe
_DEFAULT_PROBE_KEYFRAMES = probe_keyframes
_DEFAULT_LOUDNESS = loudness
_DEFAULT_DETECTORS = detectors
_DEFAULT_OPENING_FRAME_UNIFORM = opening_frame_uniform
DEFAULT_FLASH_SCREEN = flash_screen
_DEFAULT_EXTRACT_FRAMES = extract_frames


def _qcc_measure_stem_loudness(stem_wav: Path, measure_fn) -> tuple[float | None, float | None, bool, dict[str, object]]:
    """Measure a single dubbing stem and return (lufs, true_peak, is_silent, raw_res)."""
    res = measure_fn(stem_wav) or {}
    raw_lufs = res.get("integrated_lufs") if res.get("integrated_lufs") is not None else res.get("lufs")
    raw_tp = res.get("true_peak_dbtp") if res.get("true_peak_dbtp") is not None else res.get("true_peak")
    lufs = safe_float(raw_lufs)
    tp = safe_float(raw_tp)
    is_silent = bool(res.get("is_silent")) or lufs is None or not math.isfinite(lufs)
    return lufs, tp, is_silent, dict(res)


def _qcc_check_stem_signal_integrity(stem_name: str, res: Mapping[str, object], *, true_peak: float | None, violations: list[str]) -> None:
    """Enforce stereo phase correlation, DC offset, and flat-top clipping on a non-silent stereo dubbing stem."""
    phase_corr = safe_float(res.get("phase_correlation_mean"))
    if phase_corr is not None and math.isfinite(phase_corr) and phase_corr < DEFAULT_MIN_PHASE_CORRELATION:
        violations.append(
            f"{stem_name}: stereo phase correlation mean {phase_corr:.3f} < {DEFAULT_MIN_PHASE_CORRELATION:.2f}"
        )
    dc_offset = safe_float(res.get("dc_offset"))
    if dc_offset is not None and math.isfinite(dc_offset) and abs(dc_offset) > DEFAULT_MAX_DC_OFFSET:
        violations.append(f"{stem_name}: |DC offset| {abs(dc_offset):.4f} > {DEFAULT_MAX_DC_OFFSET:.2f}")
    flat_factor = safe_float(res.get("flat_factor"))
    if flat_factor is not None and math.isfinite(flat_factor):
        peak_db = safe_float(res.get("peak_level_db"))
        eff_peak = peak_db if (peak_db is not None and math.isfinite(peak_db)) else true_peak
        peak_clipping = eff_peak is None or (math.isfinite(eff_peak) and eff_peak >= DEFAULT_CLIPPING_PEAK_DB)
        if flat_factor >= DEFAULT_MAX_FLAT_FACTOR and peak_clipping:
            violations.append(
                f"{stem_name}: flat_factor {flat_factor:.2f} >= {DEFAULT_MAX_FLAT_FACTOR:.1f} "
                f"(peak {eff_peak} dBFS; flat-top clipping)"
            )


def _qcc_check_stem_duration_parity(
    stem_durations: Mapping[str, float],
    *,
    expected_duration_s: float | None,
    max_duration_drift_s: float,
    violations: list[str],
) -> None:
    """Enforce zero-drift 48 kHz / 60 fps duration parity across dubbing stems and optional master duration."""
    tol = float(max_duration_drift_s)
    if len(stem_durations) >= 2:
        min_name, min_dur = min(stem_durations.items(), key=lambda kv: kv[1])
        max_name, max_dur = max(stem_durations.items(), key=lambda kv: kv[1])
        spread = max_dur - min_dur
        if spread > tol + 1e-6:
            violations.append(
                f"stem duration parity drift {spread:.4f}s > {tol:.3f}s "
                f"({min_name}={min_dur:.4f}s vs {max_name}={max_dur:.4f}s)"
            )
    exp_dur = safe_float(expected_duration_s)
    if exp_dur is not None and exp_dur > 0.0:
        for name, dur in sorted(stem_durations.items()):
            drift = abs(dur - exp_dur)
            if drift > tol + 1e-6:
                violations.append(
                    f"{name}: duration {dur:.4f}s deviates from expected master duration "
                    f"{exp_dur:.4f}s by {drift:.4f}s > {tol:.3f}s"
                )


def _qcc_probe_dubbing_stems(
    wav_files: list[Path],
    _probe,
    *,
    enforce_duration: bool,
    violations: list[str],
) -> tuple[dict[str, Path], dict[str, float]]:
    stems_by_name: dict[str, Path] = {}
    stem_durations: dict[str, float] = {}
    for wav in wav_files:
        stems_by_name[wav.name] = wav
        try:
            _fmt, _v, au = _probe(wav)
            if not au:
                violations.append(f"{wav.name}: missing audio stream")
                continue
            codec = str(au.get("codec_name") or "").lower()
            sr = str(au.get("sample_rate") or "")
            ch = safe_int(au.get("channels"))
            if codec != "pcm_s24le":
                violations.append(f"{wav.name}: codec={codec!r} != 'pcm_s24le' (expected strict 24-bit 48 kHz stereo PCM WAV)")
            if sr != "48000":
                violations.append(f"{wav.name}: sample_rate={sr!r} != '48000'")
            if ch != 2:
                violations.append(f"{wav.name}: channels={au.get('channels')!r} != 2 (expected stereo)")
            stem_dur = safe_float(au.get("duration"))
            if stem_dur is None and isinstance(_fmt, Mapping):
                stem_dur = safe_float(_fmt.get("duration"))
            if stem_dur is not None and stem_dur > 0.0:
                stem_durations[wav.name] = stem_dur
            elif enforce_duration:
                violations.append(f"{wav.name}: missing or invalid duration (expected 48 kHz master duration parity)")
        except Exception as exc:
            violations.append(f"{wav.name}: probe error: {exc}")
    return stems_by_name, stem_durations


def _qcc_audit_dubbing_loudness(
    stems_by_name: dict[str, Path],
    _measure,
    *,
    violations: list[str],
) -> None:
    dlg_lufs: float | None = None
    dlg_silent = True
    if "dialogue_ar_iq.wav" in stems_by_name:
        try:
            dlg_lufs, dlg_tp, dlg_silent, dlg_res = _qcc_measure_stem_loudness(stems_by_name["dialogue_ar_iq.wav"], _measure)
            if dlg_silent:
                violations.append("dialogue_ar_iq.wav: silent or unmeasurable dialogue audio (expected -14.0 +/- 1.0 LUFS, <= -1.0 dBTP)")
            else:
                if abs(dlg_lufs - (-14.0)) > 1.0 + 1e-6:
                    violations.append(f"dialogue_ar_iq.wav: integrated loudness {dlg_lufs:.2f} LUFS outside -14.0 +/- 1.0 LUFS")
                if dlg_tp is None or not math.isfinite(dlg_tp) or dlg_tp > -1.0 + 1e-6:
                    violations.append(f"dialogue_ar_iq.wav: true peak {dlg_tp!r} dBTP > -1.0 dBTP")
                _qcc_check_stem_signal_integrity("dialogue_ar_iq.wav", dlg_res, true_peak=dlg_tp, violations=violations)
        except Exception as exc:
            violations.append(f"dialogue_ar_iq.wav: loudness error: {exc}")

    min_sep_db = abs(float(WCAG_BG_HEADROOM_DB))
    for stem_name, stem_wav in sorted(stems_by_name.items()):
        if stem_name == "dialogue_ar_iq.wav":
            continue
        try:
            st_lufs, st_tp, st_silent, st_res = _qcc_measure_stem_loudness(stem_wav, _measure)
            if st_silent:
                continue
            if st_tp is None or not math.isfinite(st_tp) or st_tp > -1.0 + 1e-6:
                violations.append(f"{stem_name}: true peak {st_tp!r} dBTP > -1.0 dBTP")
            _qcc_check_stem_signal_integrity(stem_name, st_res, true_peak=st_tp, violations=violations)
            if stem_name in ("me_stem_48khz.wav", "sfx_bus_48khz.wav") and not dlg_silent and dlg_lufs is not None:
                if (sep_db := dlg_lufs - st_lufs) < min_sep_db - 1e-6:
                    violations.append(
                        f"{stem_name}: WCAG 2.2 AAA SC 1.4.7 separation {sep_db:.2f} dB < {min_sep_db:.1f} dB "
                        f"({st_lufs:.2f} LUFS vs dialogue {dlg_lufs:.2f} LUFS)"
                    )
        except Exception as exc:
            violations.append(f"{stem_name}: loudness error: {exc}")


def audit_dubbing_stems(
    stems_dir,
    *,
    require_stems=False,
    probe_fn=None,
    loudness_fn=None,
    expected_duration_s: float | None = None,
    max_duration_drift_s: float = 0.017,
):
    """Audit dubbing WAV stems fail-closed for completeness, strict 24-bit PCM, duration parity, loudness, and true peak."""
    stems_path = Path(stems_dir)
    wav_files = sorted(stems_path.glob("*.wav")) if stems_path.is_dir() else []
    if not wav_files:
        return {
            "ok": not require_stems,
            "status": "MISSING" if require_stems else "SKIPPED_MISSING",
            "checked_count": 0,
            "stems_dir": str(stems_path),
            "violations": [f"Missing required dubbing stem: {name}" for name in REQUIRED_DUBBING_STEMS] if require_stems else [],
        }

    _probe, _measure = probe_fn or probe, loudness_fn or measure_loudness
    enforce_duration = (probe_fn is None) or (expected_duration_s is not None)
    violations: list[str] = []
    stems_by_name, stem_durations = _qcc_probe_dubbing_stems(
        wav_files, _probe, enforce_duration=enforce_duration, violations=violations,
    )
    _qcc_check_stem_duration_parity(
        stem_durations,
        expected_duration_s=expected_duration_s,
        max_duration_drift_s=max_duration_drift_s,
        violations=violations,
    )
    violations.extend(f"Missing required dubbing stem: {r}" for r in REQUIRED_DUBBING_STEMS if r not in stems_by_name)
    _qcc_audit_dubbing_loudness(stems_by_name, _measure, violations=violations)
    return {"ok": not violations, "status": "PASS" if not violations else "FAIL", "checked_count": len(wav_files), "stems_dir": str(stems_path), "violations": violations}


def _build_qc_core_arg_parser() -> argparse.ArgumentParser:
    a = argparse.ArgumentParser()
    a.add_argument("file")
    a.add_argument("--standard", choices=STANDARDS, default="youtube")
    a.add_argument("--profile", "--export-profile", dest="export_profile", choices=("youtube-8k60", "youtube", "facebook-1080p60", "facebook"), default=None, help="Optional export profile for strict HEVC/H.264 level, SDR ITU-R BT.709 color, & VBR bitrate verification.")
    a.add_argument("--timeline", help="*.timeline.json from SyncedScene")
    a.add_argument("--frames", help="directory for 1 frame/s full-resolution JPEGs")
    a.add_argument("--stems-dir", help="optional directory containing 48 kHz dubbing WAV stems")
    a.add_argument("--require-stems", action="store_true", help="fail when --stems-dir has 0 WAV stems")
    a.add_argument("--json", default="qc.json")
    a.add_argument("--report", default="QC_REPORT.md")
    a.add_argument("--black", type=float, default=0.5, help="min black duration (s)")
    a.add_argument("--freeze", type=float, default=6.0, help="min freeze duration to report (s)")
    a.add_argument("--silence", type=float, default=2.0, help="min silence duration to report (s)")
    return a


def _record_flash_findings(fl: dict, add) -> None:
    if fl["pass"] and fl.get("frames_analyzed") != 0:
        return
    if fl.get("decode_error") or fl.get("frames_analyzed") == 0:
        add("FAIL", f"flash screening: {fl.get('decode_error') or '0 frames decoded (decode failure)'}")
        return
    gen, red = fl.get("general_flash"), fl.get("red_flash")
    if gen and not gen["pass"]:
        add("FAIL", f"general flash screening: {gen['max_transitions_in_1s']} luminance reversals ({gen['max_flashes_in_1s']} flashes) within 1 s near {gen['at']}s (limit {gen['limit_transitions']} transitions / {gen['limit_flashes']} flashes; WCAG 2.2 SC 2.3.1)")
    if red and not red["pass"]:
        add("FAIL", f"saturated red flash screening: {red['max_transitions_in_1s']} red transitions ({red['max_flashes_in_1s']} flashes) within 1 s near {red['at']}s (limit {red['limit_transitions']} transitions / {red['limit_flashes']} flashes; WCAG 2.2 SC 2.3.1)")
    if not gen and not red:
        add("FAIL", f"flash screening: {fl['max_transitions_in_1s']} reversals within 1 s near {fl['at']}s (limit {fl['limit']}; WCAG 2.2 SC 2.3.1)")


def _write_qc_core_reports(a, facts: dict, findings: list[tuple[str, str]]) -> str:
    status = "FAIL" if any(lv == "FAIL" for lv, _ in findings) else ("WARN" if findings else "PASS")
    result = {"file": str(a.file), "standard": a.standard, "status": status, "facts": facts, "findings": [{"level": lv, "text": t} for lv, t in findings]}
    atomic_write_text(Path(a.json), json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    lines = [
        f"# QC report: {Path(a.file).name}", "", f"**Status: {status}**  (standard: {a.standard})", "", "## Facts",
        *[f"- {k}: {val}" for k, val in facts.items()], "", "## Findings",
        *([f"- **{lv}** {t}" for lv, t in findings] or ["- none"]), "",
        "Visual audit still required: view 1 frame/s at full resolution (`--frames`).",
    ]
    atomic_write_text(Path(a.report), "\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"status": status, "findings": result["findings"]}, ensure_ascii=False, indent=1))
    return status


def main():
    a = _build_qc_core_arg_parser().parse_args()
    fmt, v, au = probe(a.file)
    fps = Fraction(v["r_frame_rate"]) if v else Fraction(30)
    findings: list[tuple[str, str]] = []

    def add(level, text):
        findings.append((level, text))

    facts = {
        "container": fmt["format_name"],
        "duration_s": round(float(fmt["duration"]), 3),
        "size_mb": round(int(fmt["size"]) / 1e6, 1),
        "bitrate_mbps": round(int(fmt["bit_rate"]) / 1e6, 2),
        "video": f'{v.get("codec_name")} {v.get("profile", "")} {v.get("pix_fmt")} {v.get("width")}x{v.get("height")} @ {float(fps):g} fps',
        "color": f'{v.get("color_space")}/{v.get("color_primaries")}/{v.get("color_transfer")}/{v.get("color_range")}',
        "audio": f'{au.get("codec_name")} {au.get("sample_rate")} Hz {au.get("channels")} ch' if au else "none",
    }
    mp4_info = None
    if str(a.file).lower().endswith((".mp4", ".mov")):
        mp4_info = mp4_facts(a.file)
        facts.update(mp4_info)

    keyframe_info = None
    if v and (probe is _DEFAULT_PROBE or probe_keyframes is not _DEFAULT_PROBE_KEYFRAMES):
        keyframe_info = probe_keyframes(a.file)
        facts["max_gop_frames"] = keyframe_info.get("max_gop_frames")

    flash_fps = resolve_flash_sample_fps(native_fps=float(fps))
    use_single_pass = (
        loudness is _DEFAULT_LOUDNESS
        and detectors is _DEFAULT_DETECTORS
        and opening_frame_uniform is _DEFAULT_OPENING_FRAME_UNIFORM
        and flash_screen is DEFAULT_FLASH_SCREEN
        and (not a.frames or extract_frames is _DEFAULT_EXTRACT_FRAMES)
    )
    if use_single_pass:
        insp = run_video_inspection_single_pass(
            a.file, black_d=a.black, freeze_d=a.freeze, silence_d=a.silence,
            total=float(fmt["duration"]), has_audio=bool(au), sample_fps=flash_fps,
            include_loudness=bool(au), frames_dir=a.frames,
        )
        ld, black, freeze, silence = insp.get("loudness"), insp["black"], insp["freeze"], insp["silence"]
        is_uniform, fl = insp["opening_frame_uniform"], insp["flash_screen"]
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

    export_issues, export_report = evaluate_export_encoding(
        fmt, v, au, mp4_info=mp4_info, keyframe_info=keyframe_info, loudness_info=ld,
        profile=a.export_profile, standard=a.standard, check_bitrate=bool(a.export_profile),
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
    for s in [s for s in silence if s["start"] > 0.5 and s["start"] + s["duration"] < float(fmt["duration"]) - 0.5]:
        add("WARN", f"silence {s['start']:.2f}s for {s['duration']:.1f}s inside the programme")

    facts["flash_screen"] = fl
    _record_flash_findings(fl, add)
    if a.timeline and Path(a.timeline).exists():
        for level, text in evaluate_timeline(json.loads(Path(a.timeline).read_text(encoding="utf-8"))):
            add(level, text)
    if a.stems_dir or a.require_stems:
        stems_res = audit_dubbing_stems(
            a.stems_dir or (Path(a.file).parent / "dubbing_stems"),
            require_stems=a.require_stems,
            expected_duration_s=safe_float(fmt.get("duration")),
        )
        facts["dubbing_stems"] = stems_res
        if stems_res["status"] == "SKIPPED_MISSING":
            add("WARN", f"dubbing_stems: SKIPPED_MISSING (0 WAV stems found in {stems_res['stems_dir']})")
        for msg in stems_res["violations"]:
            add("FAIL", f"dubbing_stems: {msg}")

    status = _write_qc_core_reports(a, facts, findings)
    sys.exit(1 if status == "FAIL" else 0)


if __name__ == "__main__":
    main()
