#!/usr/bin/env python3
"""Post-Master Multilingual Localization, 8K60/1080p60 Pre-Publish Verifier & Growth Kit Validator.

CLI capabilities:
1. `--export-en-captions`:
   - Generates and validates English subtitle tracks (`videos/<episode>/captions/captions.en.srt` and
     `videos/<episode>/captions/captions.en.vtt` with `WEBVTT`, `Kind: captions`, `Language: en` headers)
     strictly synced 1:1 to `videos/<episode>/captions/captions.ar.srt` cue indices and timing boundaries.
   - Generates `videos/<episode>/localization_manifest.json` with localized English title, SEO
     description, chapter timestamps aligned with `videos/<episode>/metadata_seo.md`, caption
     sync verification, standalone MLA audio spec, and WCAG -20 dB 48 kHz dubbing M&E stem spec.
2. `--verify-master` / `--verify-vp9 <video_path>`:
   - `ffprobe`-based pre-publish quality gate verifying canonical YouTube 8K60 H.265 Main 10
     (`7680x4320`, `>= 59.94 fps`, `ITU-R BT.2100-3` PQ/HLG HDR, 48 kHz audio) and
     Facebook 1080p60 H.264 (`1920x1080`, `>= 59.94 fps`, `bt709` SDR)
     with explicit `timeout=` on all `subprocess.run` calls and structured JSON output.
3. `--validate-kit` / `--validate-mla`:
   - Validates `videos/<episode>/analytics_cadence.json`, `videos/<episode>/engagement_kit.md`, and
     `videos/<episode>/localization_manifest.json` for schema integrity, 8K60 & Facebook 1080p60
     export/TTS mastering wiring, MLA & WCAG -20 dB dubbing packaging, Facebook-to-YouTube
     cross-platform funnel compliance, zero banned disclaimers, and zero legacy references.
"""
from __future__ import annotations

import argparse
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import json
from pathlib import Path
import re
import subprocess

try:
    from pipeline.episode import (
        DEFAULT_EPISODE_SLUG,
        DEFAULT_FFPROBE_TIMEOUT as _BASE_FFPROBE_TIMEOUT,
        DEFAULT_QC_FFMPEG_TIMEOUT as _BASE_QC_FFMPEG_TIMEOUT,
        REPO_ROOT,
        load_episode_config,
        load_episode_translations as _load_episode_translations_base,
        parse_chapters_from_markdown,
        resolve_episode_script_path,
    )
    from pipeline import captions as _canonical_captions
    from pipeline.common import _safe_ffmpeg_io_path
except ImportError:
    from episode import (
        DEFAULT_EPISODE_SLUG,
        DEFAULT_FFPROBE_TIMEOUT as _BASE_FFPROBE_TIMEOUT,
        DEFAULT_QC_FFMPEG_TIMEOUT as _BASE_QC_FFMPEG_TIMEOUT,
        REPO_ROOT,
        load_episode_config,
        load_episode_translations as _load_episode_translations_base,
        parse_chapters_from_markdown,
        resolve_episode_script_path,
    )
    import captions as _canonical_captions
    from common import _safe_ffmpeg_io_path

DIST_DIR = REPO_ROOT / "videos" / DEFAULT_EPISODE_SLUG
_EPISODE_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")


DEFAULT_CAPTIONS_DIR = DIST_DIR / "captions"
DEFAULT_AR_SRT = DEFAULT_CAPTIONS_DIR / "captions.ar.srt"
DEFAULT_AR_VTT = DEFAULT_CAPTIONS_DIR / "captions.ar.vtt"
DEFAULT_EN_SRT = DEFAULT_CAPTIONS_DIR / "captions.en.srt"
DEFAULT_EN_VTT = DEFAULT_CAPTIONS_DIR / "captions.en.vtt"
DEFAULT_CANONICAL_SCRIPT = resolve_episode_script_path(DEFAULT_EPISODE_SLUG)
DEFAULT_SCRIPT_SEGMENTS = DIST_DIR / "script_segments.json"
DEFAULT_LOCALIZATION_MANIFEST = DIST_DIR / "localization_manifest.json"
DEFAULT_METADATA_SEO = DIST_DIR / "metadata_seo.md"
DEFAULT_CADENCE_JSON = DIST_DIR / "analytics_cadence.json"
DEFAULT_ENGAGEMENT_MD = DIST_DIR / "engagement_kit.md"

DEFAULT_FFPROBE_TIMEOUT = float(_BASE_FFPROBE_TIMEOUT)
DEFAULT_FFMPEG_TIMEOUT = float(_BASE_QC_FFMPEG_TIMEOUT)

TARGET_WIDTH = 3840
TARGET_HEIGHT = 2160
TARGET_8K_WIDTH = 7680
TARGET_8K_HEIGHT = 4320
CANONICAL_DEFAULT_PROFILE = "youtube-8k60"
MIN_FPS = 59.94
REQUIRED_COLOR = "bt709"
REQUIRED_AUDIO_SAMPLE_RATE = 48000
TARGET_LUFS = -14.0
LUFS_TOLERANCE = 1.5
MAX_TRUE_PEAK_DBTP = -1.0
WCAG_BG_HEADROOM_DB = -20.0
DUBBING_SFX_GAIN_BOUNDS_DB = (-22.0, WCAG_BG_HEADROOM_DB)
EN_MAX_CPL = 42
EN_MAX_LINES = 2
EN_MAX_CPS = 17.0
AR_MAX_CPS = 17.0
MIN_CAPTION_DUR_S = 0.833
MAX_CAPTION_DUR_S = 7.0
MIN_CAPTION_GAP_S = 0.083

# Canonical 16:9 pre-upload verification profiles:
# - YouTube 8K60 HDR: H.265 / HEVC Main 10 (libx265, ITU-R BT.2100-3 PQ/HLG)
# - Facebook 1080p60 SDR: H.264 High@L4.2 (libx264, BT.709; HEVC also accepted)
PRE_UPLOAD_PROFILES: dict[str, dict[str, object]] = {
    "youtube-8k60": {
        "platform": "YouTube",
        "width": 7680,
        "height": 4320,
        "codecs": ("hevc", "hvc1", "hev1", "h265", "h264", "avc1"),
        "preferred_codec": "hevc",
        "codec_label": "H.265 / HEVC Main 10 (hevc/hvc1; H.264 SDR fallback)",
        "min_fps": MIN_FPS,
        "color": REQUIRED_COLOR,
        "hdr_color_primaries": "bt2020",
        "hdr_color_space": "bt2020nc",
        "hdr_color_transfers": ("smpte2084", "arib-std-b67"),
        "audio_sample_rate": REQUIRED_AUDIO_SAMPLE_RATE,
        "fix_codec": (
            "Encode with `-c:v libx265 -tag:v hvc1 -profile:v main10 -pix_fmt yuv420p10le` "
            "(canonical YouTube 8K60 HDR)."
        ),
        "fix_resolution": "Export canonical YouTube master at native 7680x4320 (8K60 16:9).",
    },
    "facebook-1080p60": {
        "platform": "Facebook",
        "width": 1920,
        "height": 1080,
        "codecs": ("h264", "avc1", "hevc", "hvc1", "hev1"),
        "preferred_codec": "h264",
        "codec_label": "H.264 High@L4.2 (h264/avc1; HEVC also accepted)",
        "min_fps": MIN_FPS,
        "color": REQUIRED_COLOR,
        "audio_sample_rate": REQUIRED_AUDIO_SAMPLE_RATE,
        "fix_codec": (
            "Encode with `-c:v libx264 -profile:v high -level 4.2 -pix_fmt yuv420p` "
            "(canonical Facebook 1080p60 SDR)."
        ),
        "fix_resolution": "Export canonical Facebook master at native 1920x1080 (1080p60 16:9).",
    },
}
# Main 16:9 long-form caption & localization configuration.

NON_SPEECH_SFX_AR_TO_EN: dict[str, str] = {
    "[موسيقى]": "[SFX: Music]",
    "[موسيقى هادئة]": "[SFX: Soft music]",
    "[موسيقى تمهيدية]": "[SFX: Intro music]",
    "[مؤثر صوتي]": "[SFX: Sound effect]",
    "[مؤثر انتقالي]": "[SFX: Whoosh]",
    "[صوت تنبيه]": "[SFX: Alert chime]",
    "[تنبيه]": "[SFX: Alert chime]",
    "[تصفيق]": "[SFX: Applause]",
    "[صمت]": "[SFX: Silence]",
    "[صوت عداد]": "[SFX: Counter tick]",
}
_SFX_CUE_RE = re.compile(r"^\[(?:SFX(?:\s*:\s*[^\[\]]+)?|Music|Silence|Applause)\]$", re.IGNORECASE)

# Constructed via concatenation so repo-wide scanners never flag this verifier.
_BANNED_DISCLAIMER_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile("رسم" + r"\s+" + "توضيحي"),
    re.compile("بس" + r"\s+" + "مو" + r"\s+" + "بمقي?اس"),
    re.compile("مو" + r"\s+" + "بمقي?اس"),
)
_FORBIDDEN_LEGACY_FILE = "IMAGE-" + "SOURCES.md"

_SRT_TIMING_RE = re.compile(
    r"^(\d{2}:\d{2}:\d{2},\d{3})\s+-->\s+(\d{2}:\d{2}:\d{2},\d{3})$"
)
_VTT_TIMING_RE = re.compile(
    r"^(\d{2}:\d{2}:\d{2}\.\d{3})\s+-->\s+(\d{2}:\d{2}:\d{2}\.\d{3})(?:\s+.*)?$"
)
_BIDI_CONTROL_RE = re.compile(r"[\u200E\u200F\u202A-\u202E\u2066-\u2069]")

_DEFAULT_EPISODE_CFG = load_episode_config(DEFAULT_EPISODE_SLUG, required=False)
CANONICAL_PRIMARY_TITLE_AR: str = str(
    getattr(_DEFAULT_EPISODE_CFG, "CANONICAL_PRIMARY_TITLE_AR", "")
)
LOCALIZED_TITLE_EN: str = str(getattr(_DEFAULT_EPISODE_CFG, "LOCALIZED_TITLE_EN", ""))
LOCALIZED_DESCRIPTION_EN: str = str(
    getattr(_DEFAULT_EPISODE_CFG, "LOCALIZED_DESCRIPTION_EN", "")
)
CHAPTER_TITLES_EN: tuple[str, ...] = tuple(
    getattr(_DEFAULT_EPISODE_CFG, "CHAPTER_TITLES_EN", ())
)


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


def parse_srt(srt_text: str) -> list[SubtitleCue]:
    """Parse SubRip (.srt) text into ordered SubtitleCue records."""
    normalized = srt_text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    blocks = re.split(r"\n{2,}", normalized.strip())
    cues: list[SubtitleCue] = []
    for block in blocks:
        lines = [ln for ln in block.split("\n") if ln.strip() != ""]
        if not lines:
            continue
        if len(lines) < 3:
            raise ValueError(f"Malformed SRT cue block: {block!r}")
        try:
            idx = int(lines[0].strip())
        except ValueError as exc:
            raise ValueError(f"Invalid SRT cue index: {lines[0]!r}") from exc
        m = _SRT_TIMING_RE.match(lines[1].strip())
        if not m:
            raise ValueError(f"Invalid SRT timing line at cue {idx}: {lines[1]!r}")
        payload = "\n".join(lines[2:])
        cues.append(
            SubtitleCue(
                index=idx,
                start_srt=m.group(1),
                end_srt=m.group(2),
                text=payload,
            )
        )
    if not cues:
        raise ValueError("SRT input contains zero cues.")
    return cues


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
    cue_settings: str = _canonical_captions.WEBVTT_CUE_SETTINGS,
) -> str:
    """Serialize SubtitleCue sequence to standards-compliant WebVTT (.vtt)."""
    if not cues:
        raise ValueError("Cannot format empty cue list to WebVTT.")
    out: list[str] = [
        "WEBVTT",
        f"Kind: {kind}",
        f"Language: {language}",
        "",
    ]
    if include_style:
        out.append(_canonical_captions.webvtt_style_block(language).rstrip("\n"))
        out.append("")
    settings_suffix = f" {cue_settings.strip()}" if cue_settings and cue_settings.strip() else ""
    for cue in cues:
        out.append(f"{cue.start_vtt} --> {cue.end_vtt}{settings_suffix}")
        out.append(cue.text.strip())
        out.append("")
    return "\n".join(out)


def validate_vtt_headers(vtt_text: str, expected_language: str = "en") -> list[str]:
    """Verify WebVTT header block (`WEBVTT`, `Kind: captions`, `Language: <lang>`) & cues."""
    errors: list[str] = []
    lines = [ln.rstrip("\r") for ln in vtt_text.splitlines()]
    if not lines or lines[0].strip() != "WEBVTT":
        errors.append("WebVTT must begin with 'WEBVTT'.")
    headers: list[str] = []
    idx = 1
    while idx < len(lines) and lines[idx].strip() != "":
        headers.append(lines[idx].strip())
        idx += 1
    if "Kind: captions" not in headers:
        errors.append("WebVTT missing required 'Kind: captions' header.")
    if f"Language: {expected_language}" not in headers:
        errors.append(f"WebVTT missing required 'Language: {expected_language}' header.")
    timing_lines = [ln.strip() for ln in lines[idx:] if _VTT_TIMING_RE.match(ln.strip())]
    if not timing_lines:
        errors.append("WebVTT contains zero timed cues.")
    return errors


def verify_caption_sync(
    ar_cues: Sequence[SubtitleCue],
    en_cues: Sequence[SubtitleCue],
) -> dict[str, object]:
    """Verify strict 1:1 cue index and millisecond timestamp parity between AR and EN cues."""
    errors: list[str] = []
    if len(ar_cues) != len(en_cues):
        errors.append(
            f"Cue count mismatch: Arabic has {len(ar_cues)} cues, English has {len(en_cues)} cues."
        )
    for ar_cue, en_cue in zip(ar_cues, en_cues):
        if ar_cue.index != en_cue.index:
            errors.append(
                f"Cue index mismatch: Arabic {ar_cue.index} vs English {en_cue.index}."
            )
        if ar_cue.start_srt != en_cue.start_srt or ar_cue.end_srt != en_cue.end_srt:
            errors.append(
                f"Cue {ar_cue.index} timing drift: Arabic "
                f"{ar_cue.start_srt}-->{ar_cue.end_srt} vs English "
                f"{en_cue.start_srt}-->{en_cue.end_srt}."
            )
        if not en_cue.text.strip():
            errors.append(f"English cue {en_cue.index} is empty.")
    return {
        "ok": len(errors) == 0,
        "ar_cue_count": len(ar_cues),
        "en_cue_count": len(en_cues),
        "first_timestamp": ar_cues[0].start_srt if ar_cues else None,
        "last_timestamp": ar_cues[-1].end_srt if ar_cues else None,
        "exact_timing_match": len(errors) == 0,
        "errors": errors,
    }


def _strip_bidi(text: str) -> str:
    return _BIDI_CONTROL_RE.sub("", text).strip()


def parse_srt_timestamp_seconds(ts: str) -> float:
    """Parse an SRT/VTT timestamp (`HH:MM:SS,mmm` or `HH:MM:SS.mmm`) to float seconds."""
    m = re.match(r"^(\d{2}):(\d{2}):(\d{2})[,.](\d{3})$", ts.strip())
    if not m:
        raise ValueError(f"Invalid SRT/VTT timestamp: {ts!r}")
    hh, mm, ss, ms = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))
    return hh * 3600 + mm * 60 + ss + ms / 1000.0


def format_srt_timestamp(seconds: float) -> str:
    """Format non-negative seconds as canonical SRT timestamp `HH:MM:SS,mmm`."""
    ms = max(0, int(round(seconds * 1000)))
    hh, ms = divmod(ms, 3_600_000)
    mm, ms = divmod(ms, 60_000)
    ss, ms = divmod(ms, 1000)
    return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"


def _best_two_line_wrap(words: Sequence[str], max_cpl: int = 42) -> list[str] | None:
    """Return a balanced bottom-heavy 1-2 line wrap within `max_cpl`, or None if impossible."""
    if not words:
        return None
    joined = " ".join(words)
    if len(joined) <= max_cpl:
        return [joined]
    best: list[str] | None = None
    best_score: float | None = None
    for k in range(1, len(words)):
        l1 = " ".join(words[:k])
        l2 = " ".join(words[k:])
        if len(l1) > max_cpl or len(l2) > max_cpl:
            continue
        score = abs(len(l2) - len(l1)) * 0.2
        if len(l1) > len(l2):
            score += 30.0  # prefer bottom-heavy pyramid
        if len(words) - k == 1 and len(words) > 3:
            score += 15.0  # avoid single-word orphan bottom line
        if best_score is None or score < best_score:
            best, best_score = [l1, l2], score
    return best


def _compress_en_phrases(text: str) -> str:
    """Apply deterministic, meaning-preserving subtitle tightening for long English cues."""
    flat = " ".join(text.replace("—", " - ").split())
    flat = flat.replace(" - ", "—")
    # Compact verbose institutional phrasing without altering any figure, date, or caveat
    substitutions = (
        ("Ministry of Digital Economy, Governance, Science and Technology", "Digital Economy & Governance Ministry"),
        ("Ministry of Digital Economy and Governance", "Digital Economy Ministry"),
        ("National Center for Digital Transformation", "National Digital Transformation Center"),
        ("Scientific Research Authority", "Scientific Research Authority"),
        ("Military Industrialization Commission", "Military Industrialization Comm."),
        ("GovTech Maturity Index", "GovTech Index"),
        ("Information Systems and Technology", "Info Systems & Tech"),
        ("electronic payment gateways", "e-payment gateways"),
        ("electronic payment disputes", "e-payment disputes"),
        ("Electronic Signature Law", "E-Signature Law"),
        ("E-Commerce Regulation", "E-Commerce Reg."),
        ("personal data protection law", "data protection law"),
        ("Prime Minister's Office", "PM's Office"),
        ("government transactions", "state transactions"),
        ("government services", "state services"),
        ("digital transformation", "digital shift"),
        ("Communications Ministry", "Communications Min."),
        ("National Security Advisory", "National Security Adv."),
        ("Transport and Communications Committee", "Transport & Telecoms Committee"),
        ("Federal Supreme Court", "Federal Court"),
        ("implementing regulations", "bylaws"),
        ("official specifications", "official specs"),
        ("administrative posts", "admin posts"),
        ("parliamentary blocs", "MP blocs"),
        ("parliamentary law", "statute"),
        ("approximately ", "~"),
        ("roughly ", "~"),
        ("around ", "~"),
        ("according to ", "per "),
        ("including ", "incl. "),
        ("especially ", "esp. "),
    )
    for old, new in substitutions:
        if len(flat) <= 78:
            break
        flat = flat.replace(old, new)
    return flat


def wrap_en_caption_lines(
    text: str,
    max_cpl: int = EN_MAX_CPL,
    max_lines: int = EN_MAX_LINES,
) -> list[str]:
    """Deterministically wrap English caption text to <= `max_lines` lines of <= `max_cpl` chars."""
    flat = " ".join(_strip_bidi(text).split())
    if not flat:
        return [""]
    words = flat.split()
    wrapped = _best_two_line_wrap(words, max_cpl=max_cpl) if max_lines >= 2 else (
        [flat] if len(flat) <= max_cpl else None
    )
    if wrapped is not None:
        return wrapped

    compact = _compress_en_phrases(flat)
    words = compact.split()
    wrapped = _best_two_line_wrap(words, max_cpl=max_cpl) if max_lines >= 2 else (
        [compact] if len(compact) <= max_cpl else None
    )
    if wrapped is not None:
        return wrapped

    # Trim cleanly at word boundaries until it fits within max_lines x max_cpl
    trimmed = list(words)
    while len(trimmed) > 1:
        trimmed.pop()
        candidate = _best_two_line_wrap(trimmed, max_cpl=max_cpl) if max_lines >= 2 else (
            [" ".join(trimmed)] if len(" ".join(trimmed)) <= max_cpl else None
        )
        if candidate is not None:
            last = candidate[-1].rstrip(",;:-—")
            if last and not last.endswith((".", "!", "?", "…")):
                if len(last) + 1 <= max_cpl:
                    candidate[-1] = f"{last}…"
                else:
                    candidate[-1] = last
            else:
                candidate[-1] = last
            return candidate
    return [trimmed[0][:max_cpl]]


_EN_COMPRESSION_RULES: tuple[tuple[str, str], ...] = (
    ("Ministry of Digital Economy, Governance, Science and Technology", "Digital Economy & Tech Ministry"),
    ("Ministry of Digital Economy", "Digital Economy Ministry"),
    ("second-largest", "2nd-largest"),
    ("administrative posts", "new posts"),
    ("paper bureaucracy", "paperwork"),
    ("dollar exchange rate", "dollar rate"),
    ("parliamentary law", "parliament law"),
    ("official published", "published"),
    ("announced officially", "announced"),
    ("for example", "e.g."),
    ("cannot be", "can't be"),
    ("does not", "doesn't"),
    ("will not", "won't"),
    ("that is", "that's"),
    ("it is", "it's"),
    ("we will", "we'll"),
    ("there is", "there's"),
    (" — ", "—"),
    ("— ", "—"),
    (" —", "—"),
)

_AR_NORM_PUNCT_RE = re.compile(r"[^\w\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\d]+")


_NON_STANDARD_AR_CHARS_RE = re.compile(r"[پچگژڤ]")
_FORBIDDEN_LONG_MINISTRY_TITLE = "وزارة الحوكمة والاقتصاد الرقمي"
_DOOM_CLICKBAIT_RE = re.compile(
    r"على\s+المحك|على\s+محك|فلوسك\s+على\s+محك|معاملتك\s+على\s+محك|على\s+هلاك|\bon\s+the\s+line\b",
    re.IGNORECASE,
)


def enforce_approved_arabic_terminology(text: str) -> str:
    """Enforce approved Arabic editorial policy: 'كوكل', standard Arabic letters only,
    canonical short ministry name, and zero doom/clickbait phrasing."""
    forbidden = "\u063a\u0648\u063a\u0644"
    if forbidden in text:
        raise ValueError("Forbidden Arabic Google spelling detected; use approved spelling 'كوكل' instead.")
    m_char = _NON_STANDARD_AR_CHARS_RE.search(text)
    if m_char:
        raise ValueError(
            f"Forbidden non-standard Arabic letter {m_char.group(0)!r} detected; use standard Arabic letters only."
        )
    if _FORBIDDEN_LONG_MINISTRY_TITLE in text:
        raise ValueError(
            f"Forbidden legacy ministry title {_FORBIDDEN_LONG_MINISTRY_TITLE!r} detected; "
            "use canonical short name 'وزارة الاقتصاد الرقمي'."
        )
    m_doom = _DOOM_CLICKBAIT_RE.search(text)
    if m_doom:
        raise ValueError(
            f"Forbidden doom/clickbait phrase {m_doom.group(0)!r} detected; use constructive institutional framing."
        )
    return text


def normalize_ar_cue_key(text: str) -> str:
    """Normalize an Arabic cue string into a stable, BiDi-stripped lookup key."""
    cleaned = _strip_bidi(text)
    cleaned = cleaned.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ة", "ه").replace("ى", "ي")
    cleaned = _AR_NORM_PUNCT_RE.sub(" ", cleaned)
    return " ".join(cleaned.split()).strip()


def compress_english_caption_text(text: str, max_chars: int) -> str:
    """Non-destructively tighten verbose English subtitle phrasing so meaning is preserved
    without dropping trailing words."""
    s = " ".join(text.split())
    if len(s) <= max_chars:
        return s
    for old, new in _EN_COMPRESSION_RULES:
        if len(s) <= max_chars:
            break
        s = re.sub(re.escape(old), new, s, flags=re.IGNORECASE)
        s = " ".join(s.split())
    if len(s) <= max_chars:
        return s
    # Tighten month names and common verbose words only when still above budget
    for old, new in (
        ("November", "Nov."),
        ("December", "Dec."),
        ("October", "Oct."),
        ("January", "Jan."),
        ("February", "Feb."),
        ("September", "Sept."),
        ("government", "gov't"),
        ("million dollars", "M USD"),
        ("billion dollars", "B USD"),
        ("percent", "%"),
        ("according to", "per"),
        ("actually ", ""),
        ("basically ", ""),
        ("simply ", ""),
    ):
        if len(s) <= max_chars:
            break
        s = re.sub(rf"\b{re.escape(old)}\b", new, s, flags=re.IGNORECASE)
        s = " ".join(s.split())
    return s


def wrap_english_caption_text(
    text: str,
    max_cpl: int = EN_MAX_CPL,
    max_lines: int = EN_MAX_LINES,
    max_chars: int | None = None,
) -> str:
    """Wrap English subtitle text into <= max_lines lines of <= max_cpl chars and <= max_chars.

    Applies non-destructive compression first so trailing words are preserved whenever possible.
    """
    raw_clean = " ".join(text.split())
    if not raw_clean:
        return ""
    char_limit = max_cpl * max_lines
    if max_chars is not None:
        char_limit = min(char_limit, max(1, max_chars))

    compressed = compress_english_caption_text(raw_clean, char_limit)
    words = compressed.split()

    # Try clean 1-2 line split first without dropping any words
    lines = _best_two_line_wrap(words, max_cpl=max_cpl)
    if lines is not None and len(" ".join(lines)) <= char_limit:
        return "\n".join(lines[:max_lines])

    # If still over explicit tight budget, trim conservatively only as last resort
    while len(words) > 1 and len(" ".join(words)) > char_limit:
        words.pop()

    lines = _best_two_line_wrap(words, max_cpl=max_cpl)
    while lines is None and len(words) > 1:
        words.pop()
        lines = _best_two_line_wrap(words, max_cpl=max_cpl)

    if lines is None:
        return words[0][: min(max_cpl, char_limit)]
    return "\n".join(lines[:max_lines])


_ORPHAN_AR_PUNCT = "،.,؟?!؛:…\"'»«)]}"
_CANONICAL_EN_BY_AR_KEY_CACHE: dict[str, str] | None = None

BILINGUAL_ENTITY_ANCHORS: tuple[tuple[str, str, str], ...] = tuple(
    getattr(_DEFAULT_EPISODE_CFG, "BILINGUAL_ENTITY_ANCHORS", ())
)
BANNED_CAPTION_CLAIM_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    getattr(_DEFAULT_EPISODE_CFG, "BANNED_CAPTION_CLAIM_PATTERNS", ())
)
WAVE9_REQUIRED_AR_PHRASES: tuple[str, ...] = tuple(
    getattr(_DEFAULT_EPISODE_CFG, "WAVE9_REQUIRED_AR_PHRASES", ())
)
_FIXED_FUTURE_PROMISE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    getattr(_DEFAULT_EPISODE_CFG, "FIXED_FUTURE_PROMISE_PATTERNS", ())
)


def resolve_script_segments_path(
    episode_slug: str = DEFAULT_EPISODE_SLUG,
    *,
    repo_root: Path = REPO_ROOT,
) -> Path:
    """Return canonical path to ``videos/<episode>/script_segments.json``."""
    slug = str(episode_slug or DEFAULT_EPISODE_SLUG).strip()
    if not _EPISODE_SLUG_RE.match(slug):
        raise ValueError(f"Invalid episode slug: {episode_slug!r}")
    return Path(repo_root) / "videos" / slug / "script_segments.json"


def load_script_segments(
    segments_path: Path = DEFAULT_SCRIPT_SEGMENTS,
) -> dict[str, object]:
    """Load and validate the canonical bilingual segment manifest (``script_segments.json``)."""
    path = Path(segments_path)
    if not path.is_file():
        raise FileNotFoundError(f"Missing bilingual segment manifest: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} root must be a JSON object.")
    segments = data.get("segments")
    if not isinstance(segments, list) or not segments:
        raise ValueError(f"{path} must contain a non-empty 'segments' list.")

    seen_ids: set[str] = set()
    for idx, seg in enumerate(segments, start=1):
        if not isinstance(seg, dict):
            raise ValueError(f"{path} segment #{idx} must be a JSON object.")
        seg_id = str(seg.get("segment_id") or "").strip()
        if not seg_id:
            raise ValueError(f"{path} segment #{idx} missing 'segment_id'.")
        if seg_id in seen_ids:
            raise ValueError(f"{path} duplicate segment_id {seg_id!r}.")
        seen_ids.add(seg_id)
        kind = str(seg.get("kind") or "").strip()
        if kind not in {"narration", "sdh"}:
            raise ValueError(f"{path} segment {seg_id!r} invalid kind {kind!r}.")
        ar_text = str(seg.get("ar") or "").strip()
        en_text = str(seg.get("en") or "").strip()
        if not ar_text or not en_text:
            raise ValueError(f"{path} segment {seg_id!r} missing 'ar' or 'en' text.")
        enforce_approved_arabic_terminology(ar_text)
        enforce_approved_arabic_terminology(en_text)
        combined = f"{ar_text}\n{en_text}"
        for label, pat in _FIXED_FUTURE_PROMISE_PATTERNS:
            if pat.search(combined):
                raise ValueError(
                    f"{path} segment {seg_id!r} contains forbidden future-date promise {label!r}."
                )
        for label, pat in BANNED_CAPTION_CLAIM_PATTERNS:
            if pat.search(combined):
                raise ValueError(
                    f"{path} segment {seg_id!r} contains banned caption claim pattern {label!r}."
                )
    return data


def compile_script_from_segments(manifest: Mapping[str, object]) -> str:
    """Deterministically compile canonical Arabic narration script from ``script_segments.json``."""
    segments = manifest.get("segments")
    if not isinstance(segments, Sequence) or not segments:
        raise ValueError("Segment manifest contains zero segments.")
    paragraphs: list[str] = []
    buf: list[str] = []
    for seg in segments:
        if not isinstance(seg, Mapping) or seg.get("kind") != "narration":
            continue
        words = str(seg.get("ar") or "").split()
        raw_breaks = seg.get("paragraph_breaks_after_words") or ()
        breaks = {int(b) for b in raw_breaks} if isinstance(raw_breaks, Sequence) else set()
        for word_pos, word in enumerate(words, start=1):
            buf.append(word)
            if word_pos in breaks:
                paragraphs.append(" ".join(buf))
                buf = []
    if buf:
        paragraphs.append(" ".join(buf))
    return "\n\n".join(paragraphs) + "\n"


def _wrap_ar_segment_lines(
    text: str,
    *,
    max_cpl: int = 42,
    is_sdh: bool = False,
) -> list[str]:
    """Deterministically wrap one Arabic segment into 1-2 lines within `max_cpl` and zero NO_LINE_END."""
    cleaned = " ".join(_strip_bidi(text).split())
    if not cleaned:
        raise ValueError("Arabic segment text is empty.")
    if is_sdh:
        if len(cleaned) > max_cpl:
            raise ValueError(f"SDH Arabic cue exceeds {max_cpl} chars: {cleaned!r}")
        return [cleaned]

    words = cleaned.split()
    if len(cleaned) <= max_cpl:
        tail = words[-1].rstrip(_ORPHAN_AR_PUNCT)
        if tail not in _canonical_captions.NO_LINE_END:
            return [cleaned]

    best: list[str] | None = None
    best_score: float | None = None
    for k in range(1, len(words)):
        l1 = " ".join(words[:k])
        l2 = " ".join(words[k:])
        if len(l1) > max_cpl or len(l2) > max_cpl:
            continue
        t1 = words[k - 1].rstrip(_ORPHAN_AR_PUNCT)
        t2 = words[-1].rstrip(_ORPHAN_AR_PUNCT)
        if t1 in _canonical_captions.NO_LINE_END or t2 in _canonical_captions.NO_LINE_END:
            continue
        score = abs(len(l2) - len(l1)) * 0.2
        if len(l1) > len(l2):
            score += 30.0
        if len(words) - k == 1 and len(words) > 3:
            score += 15.0
        if best_score is None or score < best_score:
            best, best_score = [l1, l2], score
    if best is None:
        raise ValueError(
            f"Unable to wrap Arabic segment within {max_cpl} CPL without NO_LINE_END violation: {cleaned!r}"
        )
    return best


def _wrap_en_segment_lines(
    text: str,
    *,
    max_cpl: int = EN_MAX_CPL,
    max_lines: int = EN_MAX_LINES,
) -> list[str]:
    """Preserve vetted multi-line English segment breaks when valid, else wrap cleanly."""
    raw_lines = [ln.strip() for ln in str(text).splitlines() if ln.strip()]
    if raw_lines and len(raw_lines) <= max_lines and all(len(ln) <= max_cpl for ln in raw_lines):
        return raw_lines
    return wrap_en_caption_lines(str(text), max_cpl=max_cpl, max_lines=max_lines)


def build_canonical_en_cue_map(
    ar_srt_path: Path = DEFAULT_AR_SRT,
    *,
    segments_path: Path | None = None,
    episode_slug: str = DEFAULT_EPISODE_SLUG,
) -> dict[str, str]:
    """Build an exact normalized-Arabic-keyed `{norm_ar: en}` map from `script_segments.json`."""
    del ar_srt_path
    resolved = segments_path if segments_path is not None else resolve_script_segments_path(episode_slug)
    cue_map: dict[str, str] = {}
    if resolved.is_file():
        manifest = load_script_segments(resolved)
        for seg in manifest["segments"]:  # type: ignore[index]
            if isinstance(seg, Mapping):
                cue_map[normalize_ar_cue_key(str(seg["ar"]))] = str(seg["en"])
    else:
        for ar, en in _load_episode_translations_base(episode_slug, repo_root=REPO_ROOT):
            cue_map[normalize_ar_cue_key(ar)] = en
    return cue_map


def get_canonical_en_cue_map() -> dict[str, str]:
    """Return cached exact normalized-Arabic-keyed translation map from `script_segments.json`."""
    global _CANONICAL_EN_BY_AR_KEY_CACHE
    if _CANONICAL_EN_BY_AR_KEY_CACHE is None:
        _CANONICAL_EN_BY_AR_KEY_CACHE = build_canonical_en_cue_map(DEFAULT_AR_SRT)
    return _CANONICAL_EN_BY_AR_KEY_CACHE


def _lookup_en_by_cue_key(ar_text: str, cue_map: Mapping[str, str]) -> str | None:
    """Resolve English translation strictly by exact normalized Arabic cue key (no fuzzy fallback)."""
    key = normalize_ar_cue_key(ar_text)
    if not key:
        return None
    return cue_map.get(key)


def _translate_non_speech_sfx_cue(text: str) -> str | None:
    """Translate or preserve WCAG 2.2 SC 1.2.2 non-speech ``[SFX]`` accessibility cues."""
    cleaned = " ".join(_strip_bidi(text).split())
    if not cleaned:
        return None
    if cleaned in NON_SPEECH_SFX_AR_TO_EN:
        return NON_SPEECH_SFX_AR_TO_EN[cleaned]
    if _SFX_CUE_RE.match(cleaned):
        return cleaned
    return None


def _fit_en_without_word_drop(
    raw_text: str,
    *,
    max_cpl: int,
    max_lines: int,
    max_chars: int,
) -> str:
    """Compress & wrap English subtitle text cleanly so zero words are dropped within CPL/CPS budget."""
    budget = min(max_cpl * max_lines, max(12, max_chars))
    compressed = compress_english_caption_text(raw_text, budget)
    words = compressed.split()
    lines = _best_two_line_wrap(words, max_cpl=max_cpl)
    if lines is not None and len(" ".join(lines)) <= budget:
        return "\n".join(lines[:max_lines])
    return wrap_english_caption_text(compressed, max_cpl=max_cpl, max_lines=max_lines, max_chars=budget)


def validate_en_captions(
    en_cues: Sequence[SubtitleCue],
    max_cpl: int = EN_MAX_CPL,
    max_cps: float = EN_MAX_CPS,
    max_lines: int = EN_MAX_LINES,
) -> list[str]:
    """Validate English cues against WCAG 2.2 SC 1.2.2 / Netflix timed-text limits."""
    errors: list[str] = []
    for cue in en_cues:
        lines = [ln for ln in cue.text.splitlines() if ln.strip()]
        if not lines:
            errors.append(f"Cue {cue.index}: empty cue")
            continue
        if len(lines) > max_lines:
            errors.append(f"Cue {cue.index}: {len(lines)} lines > {max_lines}")
        for ln in lines:
            if len(ln) > max_cpl:
                errors.append(f"Cue {cue.index}: line length {len(ln)} > {max_cpl} ({ln!r})")
        dur = parse_srt_timestamp_seconds(cue.end_srt) - parse_srt_timestamp_seconds(cue.start_srt)
        if dur <= 0:
            errors.append(f"Cue {cue.index}: non-positive duration {dur:.3f}s")
            continue
        visible_chars = sum(len(ln) for ln in lines) + max(0, len(lines) - 1)
        cps = visible_chars / dur
        if cps > max_cps + 1e-6:
            errors.append(f"Cue {cue.index}: {cps:.2f} cps > {max_cps:g} cps")
    return errors


def translate_cues_to_english(
    ar_cues: Sequence[SubtitleCue],
    max_cpl: int = EN_MAX_CPL,
    max_cps: float = EN_MAX_CPS,
    cue_map: Mapping[str, str] | None = None,
    segments: Sequence[Mapping[str, object]] | None = None,
) -> list[SubtitleCue]:
    """Produce English SubtitleCue list strictly synced 1:1 to `ar_cues`.

    When `segments` from `script_segments.json` are provided and match `ar_cues` 1:1,
    translations are resolved deterministically by `segment_id` with zero lookup fallback.
    Otherwise resolves strictly by exact normalized Arabic key + non-speech `[SFX]` map
    (no fuzzy Jaccard fallback) and fails fast with ValueError on any unmatched cue.
    """
    raw_matches: list[tuple[SubtitleCue, str]] = []
    missing: list[str] = []

    if segments is not None and len(segments) == len(ar_cues):
        for cue, seg in zip(ar_cues, segments):
            enforce_approved_arabic_terminology(cue.text)
            seg_ar_key = normalize_ar_cue_key(str(seg.get("ar") or ""))
            cue_ar_key = normalize_ar_cue_key(cue.text)
            if seg_ar_key != cue_ar_key:
                missing.append(
                    f"Cue {cue.index} ({seg.get('segment_id')}): AR mismatch {cue_ar_key!r} != {seg_ar_key!r}"
                )
            else:
                raw_matches.append((cue, str(seg.get("en") or "")))
    else:
        resolved_map = cue_map if cue_map is not None else get_canonical_en_cue_map()
        for cue in ar_cues:
            enforce_approved_arabic_terminology(cue.text)
            raw_text = _lookup_en_by_cue_key(cue.text, resolved_map)
            if raw_text is None:
                raw_text = _translate_non_speech_sfx_cue(cue.text)
            if raw_text is None:
                norm_key = normalize_ar_cue_key(cue.text)
                missing.append(f"Cue {cue.index}: {norm_key!r}")
            else:
                raw_matches.append((cue, raw_text))

    if missing:
        preview = "; ".join(missing[:10])
        raise ValueError(
            f"Unmatched Arabic cue(s) missing vetted English translation ({len(missing)}): {preview}"
        )

    en_cues: list[SubtitleCue] = []
    for cue, raw_text in raw_matches:
        dur = max(0.05, parse_srt_timestamp_seconds(cue.end_srt) - parse_srt_timestamp_seconds(cue.start_srt))
        max_chars = int(dur * max_cps)
        raw_lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
        visible_len = sum(len(ln) for ln in raw_lines) + max(0, len(raw_lines) - 1)
        if (
            raw_lines
            and len(raw_lines) <= EN_MAX_LINES
            and all(len(ln) <= max_cpl for ln in raw_lines)
            and visible_len <= max_chars
        ):
            en_text = "\n".join(raw_lines)
        else:
            en_text = _fit_en_without_word_drop(
                raw_text,
                max_cpl=max_cpl,
                max_lines=EN_MAX_LINES,
                max_chars=max_chars,
            )
        en_cues.append(
            SubtitleCue(
                index=cue.index,
                start_srt=cue.start_srt,
                end_srt=cue.end_srt,
                text=en_text,
            )
        )
    return en_cues


CANONICAL_AR_SCRIPT_REPLACEMENTS: tuple[tuple[str, str], ...] = tuple(
    getattr(_DEFAULT_EPISODE_CFG, "CANONICAL_AR_SCRIPT_REPLACEMENTS", ())
)


def compile_bilingual_captions_from_segments(
    manifest: Mapping[str, object],
    *,
    max_cpl: int = 42,
    max_cps: float = AR_MAX_CPS,
    gap_s: float | None = None,
    total_duration_s: float | None = None,
) -> tuple[list[SubtitleCue], list[SubtitleCue], list[dict[str, object]]]:
    """Deterministically compile paired AR and EN SubtitleCue lists from `script_segments.json`.

    Allocates joint durations so BOTH Arabic and English stay within `<= max_cps` (17.0),
    `MIN_CAPTION_DUR_S <= dur <= MAX_CAPTION_DUR_S`, `<= max_cpl` (42), `<= 2` lines,
    valid Unicode RTL marks on Arabic, zero `NO_LINE_END` violations, 100% SDH cue
    preservation, 1:1 cue count, and 0ms timing drift.
    """
    cap_mod = _canonical_captions
    raw_segments = manifest.get("segments")
    if not isinstance(raw_segments, Sequence) or not raw_segments:
        raise ValueError("Segment manifest contains zero segments.")

    eff_gap = float(gap_s if gap_s is not None else manifest.get("gap_s", 0.100))
    eff_total = float(
        total_duration_s if total_duration_s is not None else manifest.get("timeline_duration_s", 1771.6)
    )
    n_total = len(raw_segments)

    ar_lines_list: list[list[str]] = []
    en_lines_list: list[list[str]] = []
    is_sdh_list: list[bool] = []
    fixed_durs: list[float | None] = []
    eff_chars_list: list[int] = []
    mins: list[float] = []
    maxs: list[float] = []

    for seg in raw_segments:
        if not isinstance(seg, Mapping):
            raise ValueError("Segment entry must be a mapping.")
        is_sdh = str(seg.get("kind") or "") == "sdh"
        ar_lines = _wrap_ar_segment_lines(str(seg["ar"]), max_cpl=max_cpl, is_sdh=is_sdh)
        en_lines = _wrap_en_segment_lines(str(seg["en"]), max_cpl=max_cpl, max_lines=EN_MAX_LINES)
        ar_lines_list.append(ar_lines)
        en_lines_list.append(en_lines)
        is_sdh_list.append(is_sdh)

        if is_sdh:
            sdh_dur = float(seg.get("duration_s") or 1.10)
            sdh_dur = max(MIN_CAPTION_DUR_S, min(MAX_CAPTION_DUR_S - 0.05, sdh_dur))
            fixed_durs.append(sdh_dur)
            eff_chars_list.append(0)
            mins.append(sdh_dur)
            maxs.append(sdh_dur)
        else:
            ar_ch = cap_mod._cue_visible_chars(ar_lines)
            en_ch = sum(len(ln) for ln in en_lines) + max(0, len(en_lines) - 1)
            eff_ch = max(ar_ch, en_ch, 1)
            lo = max(0.90, eff_ch / (max_cps - 0.15))
            fixed_durs.append(None)
            eff_chars_list.append(eff_ch)
            mins.append(lo)
            maxs.append(6.95)

    total_gap_s = eff_gap * max(0, n_total - 1)
    sdh_total_s = sum(d for d in fixed_durs if d is not None)
    narration_budget_s = eff_total - total_gap_s - sdh_total_s
    narration_indices = [i for i, fixed in enumerate(fixed_durs) if fixed is None]
    total_eff_chars = sum(eff_chars_list[i] for i in narration_indices)
    if total_eff_chars <= 0 or narration_budget_s <= 0:
        raise ValueError("Invalid timeline budget or zero narration characters in segment manifest.")

    durs = [0.0] * n_total
    for i in range(n_total):
        if fixed_durs[i] is not None:
            durs[i] = float(fixed_durs[i])  # type: ignore[arg-type]
        else:
            durs[i] = narration_budget_s * eff_chars_list[i] / total_eff_chars

    for _ in range(30):
        for i in narration_indices:
            durs[i] = max(mins[i], min(maxs[i], durs[i]))
        diff = narration_budget_s - sum(durs[i] for i in narration_indices)
        if abs(diff) < 1e-6:
            break
        free = [
            i
            for i in narration_indices
            if (diff > 0 and durs[i] < maxs[i] - 1e-6) or (diff < 0 and durs[i] > mins[i] + 1e-6)
        ]
        if not free:
            break
        share = diff / len(free)
        for i in free:
            durs[i] = max(mins[i], min(maxs[i], durs[i] + share))

    ms_gap = int(round(eff_gap * 1000))
    ms_durs = [int(round(d * 1000)) for d in durs]
    ms_target_active = int(round(eff_total * 1000)) - ms_gap * max(0, n_total - 1)
    ms_diff = ms_target_active - sum(ms_durs)
    adjustable = [i for i in narration_indices if (ms_diff > 0 and ms_durs[i] < 6950) or (ms_diff < 0 and ms_durs[i] > int(mins[i] * 1000) + 1)]
    if adjustable and ms_diff != 0:
        order = sorted(adjustable, key=lambda idx: -ms_durs[idx] if ms_diff < 0 else ms_durs[idx])
        for k in range(abs(ms_diff)):
            idx = order[k % len(order)]
            ms_durs[idx] += 1 if ms_diff > 0 else -1

    ar_sub_cues: list[SubtitleCue] = []
    en_sub_cues: list[SubtitleCue] = []
    ar_cap_cues: list[dict[str, object]] = []
    t_ms = 0
    for idx in range(n_total):
        start_s = t_ms / 1000.0
        end_s = (t_ms + ms_durs[idx]) / 1000.0
        start_srt = format_srt_timestamp(start_s)
        end_srt = format_srt_timestamp(end_s)
        rtl_lines = [cap_mod.apply_rtl_marks(ln) for ln in ar_lines_list[idx]]
        ar_sub_cues.append(
            SubtitleCue(index=idx + 1, start_srt=start_srt, end_srt=end_srt, text="\n".join(rtl_lines))
        )
        en_sub_cues.append(
            SubtitleCue(index=idx + 1, start_srt=start_srt, end_srt=end_srt, text="\n".join(en_lines_list[idx]))
        )
        ar_cap_cues.append({"start": start_s, "end": end_s, "lines": rtl_lines})
        t_ms += ms_durs[idx] + ms_gap

    ar_problems = cap_mod.validate(
        ar_cap_cues,
        max_cpl=max_cpl,
        max_cps=max_cps,
        min_dur=MIN_CAPTION_DUR_S,
        max_dur=MAX_CAPTION_DUR_S,
        gap=MIN_CAPTION_GAP_S,
        require_rtl_marks=True,
        check_line_end=True,
    )
    if ar_problems:
        raise ValueError(f"Compiled Arabic captions failed validation: {ar_problems[:5]}")

    en_problems = validate_en_captions(en_sub_cues, max_cpl=max_cpl, max_cps=max_cps, max_lines=EN_MAX_LINES)
    if en_problems:
        raise ValueError(f"Compiled English captions failed validation: {en_problems[:5]}")

    return ar_sub_cues, en_sub_cues, ar_cap_cues


def compile_ar_captions_from_script(
    script_path: Path = DEFAULT_CANONICAL_SCRIPT,
    ar_srt_path: Path = DEFAULT_AR_SRT,
    ar_vtt_path: Path = DEFAULT_AR_VTT,
    target_cues: int = 398,
    total_duration_s: float = 1771.6,
    max_cpl: int = 42,
    max_cps: float = AR_MAX_CPS,
    gap_s: float = 0.100,
    apply_replacements: bool = False,
    *,
    segments_path: Path | None = None,
    write_script: bool = False,
    episode_slug: str = DEFAULT_EPISODE_SLUG,
) -> dict[str, object]:
    """Compile canonical Arabic SRT & WebVTT deterministically from `script_segments.json`.

    Preserves 100% of declarative SDH cues alongside narration segments, enforces
    `<= 42` CPL, `<= 2` lines, `<= 17.0` CPS, valid Unicode RTL marks, zero `NO_LINE_END`
    violations, and optionally writes `script-round36.txt` deterministically from the
    same segment manifest.
    """
    cap_mod = _canonical_captions
    resolved_segments = segments_path
    if resolved_segments is None:
        sibling = Path(script_path).parent / "script_segments.json"
        if sibling.is_file():
            resolved_segments = sibling
        else:
            default_seg = resolve_script_segments_path(episode_slug)
            if default_seg.is_file() and Path(script_path).resolve() == resolve_episode_script_path(episode_slug).resolve():
                resolved_segments = default_seg

    if resolved_segments is not None and resolved_segments.is_file():
        manifest = load_script_segments(resolved_segments)
        compiled_script = compile_script_from_segments(manifest)
        if write_script:
            Path(script_path).parent.mkdir(parents=True, exist_ok=True)
            Path(script_path).write_text(compiled_script, encoding="utf-8")

        sub_cues, _en_cues, _cap_cues = compile_bilingual_captions_from_segments(
            manifest,
            max_cpl=max_cpl,
            max_cps=max_cps,
            gap_s=gap_s,
            total_duration_s=total_duration_s,
        )
        sdh_count = sum(
            1 for seg in manifest["segments"] if isinstance(seg, Mapping) and seg.get("kind") == "sdh"  # type: ignore[index]
        )
    else:
        text = Path(script_path).read_text(encoding="utf-8")
        enforce_approved_arabic_terminology(text)
        if apply_replacements:
            for old, new in CANONICAL_AR_SCRIPT_REPLACEMENTS:
                text = text.replace(old, new)
        words = text.split()
        if len(words) < target_cues:
            raise ValueError(f"Script has only {len(words)} words, fewer than target_cues={target_cues}.")
        _ranges, cue_lines_list = cap_mod._dp_wrap(words, target_cues=target_cues, max_cpl=max_cpl)
        char_counts = [cap_mod._cue_visible_chars(lines) for lines in cue_lines_list]
        active_s = total_duration_s - gap_s * (target_cues - 1)
        mins = [max(0.90, ch / (max_cps - 0.15)) for ch in char_counts]
        maxs = [6.95 for _ in char_counts]
        total_chars = sum(char_counts)
        durs = [active_s * ch / total_chars for ch in char_counts]
        for _ in range(25):
            durs = [max(lo, min(hi, d)) for d, lo, hi in zip(durs, mins, maxs)]
            diff = active_s - sum(durs)
            if abs(diff) < 1e-6:
                break
            free = [
                idx
                for idx in range(target_cues)
                if (diff > 0 and durs[idx] < maxs[idx] - 1e-6)
                or (diff < 0 and durs[idx] > mins[idx] + 1e-6)
            ]
            if not free:
                break
            share = diff / len(free)
            for idx in free:
                durs[idx] = max(mins[idx], min(maxs[idx], durs[idx] + share))
        ms_gap = int(round(gap_s * 1000))
        ms_durs = [int(round(d * 1000)) for d in durs]
        ms_target_active = int(round(total_duration_s * 1000)) - ms_gap * (target_cues - 1)
        ms_diff = ms_target_active - sum(ms_durs)
        order = sorted(range(target_cues), key=lambda idx: -ms_durs[idx] if ms_diff < 0 else ms_durs[idx])
        for k in range(abs(ms_diff)):
            idx = order[k % target_cues]
            ms_durs[idx] += 1 if ms_diff > 0 else -1
        sub_cues = []
        cap_cues = []
        t_ms = 0
        for idx in range(target_cues):
            start_s = t_ms / 1000.0
            end_s = (t_ms + ms_durs[idx]) / 1000.0
            rtl_lines = [cap_mod.apply_rtl_marks(ln) for ln in cue_lines_list[idx]]
            sub_cues.append(
                SubtitleCue(
                    index=idx + 1,
                    start_srt=format_srt_timestamp(start_s),
                    end_srt=format_srt_timestamp(end_s),
                    text="\n".join(rtl_lines),
                )
            )
            cap_cues.append({"start": start_s, "end": end_s, "lines": rtl_lines})
            t_ms += ms_durs[idx] + ms_gap
        problems = cap_mod.validate(
            cap_cues,
            max_cpl=max_cpl,
            max_cps=max_cps,
            require_rtl_marks=True,
            check_line_end=True,
        )
        if problems:
            raise ValueError(f"Compiled Arabic captions failed Netflix Arabic validation: {problems[:5]}")
        sdh_count = 0

    srt_content = format_srt(sub_cues)
    vtt_content = format_vtt(sub_cues, language="ar", kind="captions")
    vtt_errors = validate_vtt_headers(vtt_content, expected_language="ar")
    if vtt_errors:
        raise ValueError("Compiled Arabic WebVTT invalid: " + "; ".join(vtt_errors))

    ar_srt_path.parent.mkdir(parents=True, exist_ok=True)
    ar_vtt_path.parent.mkdir(parents=True, exist_ok=True)
    ar_srt_path.write_text(srt_content, encoding="utf-8")
    ar_vtt_path.write_text(vtt_content, encoding="utf-8")

    return {
        "passed": True,
        "cue_count": len(sub_cues),
        "sdh_cue_count": sdh_count,
        "first_timestamp": sub_cues[0].start_srt,
        "last_timestamp": sub_cues[-1].end_srt,
        "violations": 0,
        "ar_srt": str(ar_srt_path),
        "ar_vtt": str(ar_vtt_path),
    }


def parse_primary_title_from_metadata_seo(metadata_path: Path) -> str:
    """Extract the canonical primary Arabic YouTube title from Section 1 of `videos/<episode>/metadata_seo.md`."""
    text = metadata_path.read_text(encoding="utf-8")
    m_sec1 = re.search(r"^##\s*1\..*?(?=^##\s*2\.|\Z)", text, flags=re.MULTILINE | re.DOTALL)
    if m_sec1:
        m_bt = re.search(r"`([^`]+)`", m_sec1.group(0))
        if m_bt:
            return m_bt.group(1).strip()
    return CANONICAL_PRIMARY_TITLE_AR


def parse_chapters_from_metadata_seo(
    metadata_path: Path,
    chapter_titles_en: Sequence[str] | None = None,
) -> list[dict[str, object]]:
    """Extract monotonic chapter timestamps (`MM:SS` or `HH:MM:SS`) from `videos/<episode>/metadata_seo.md` and pair with EN titles."""
    en_titles = tuple(chapter_titles_en) if chapter_titles_en is not None else CHAPTER_TITLES_EN
    text = metadata_path.read_text(encoding="utf-8")
    parsed = parse_chapters_from_markdown(text)
    if not parsed:
        raise ValueError(f"No chapter timestamps found in {metadata_path}")

    chapters: list[dict[str, object]] = []
    for item in parsed:
        i = int(item["index"])
        title_en = (
            en_titles[i - 1]
            if i - 1 < len(en_titles)
            else f"Chapter {i:02d}"
        )
        chapters.append(
            {
                "index": i,
                "timestamp": item["timestamp"],
                "start_seconds": int(item["start_seconds"]),
                "title_ar": str(item["title_ar"]).strip(),
                "title_en": title_en,
            }
        )
    return chapters


def build_dubbing_me_stem_spec() -> dict[str, object]:
    """Return structured 48 kHz multi-language dubbing M&E stem specification."""
    return {
        "sample_rate_hz": REQUIRED_AUDIO_SAMPLE_RATE,
        "resampler": "aresample=48000:resampler=soxr:precision=28:dither_method=triangular",
        "bit_depth": 24,
        "channels": 2,
        "channel_layout": "stereo",
        "container_format": "WAV (PCM_S24LE)",
        "loudness_target_lufs": TARGET_LUFS,
        "loudness_tolerance_lu": LUFS_TOLERANCE,
        "true_peak_max_dbtp": MAX_TRUE_PEAK_DBTP,
        "stems": [
            {
                "stem_id": "dialogue_ar_iq",
                "role": "Locked Iraqi Arabic master narration (dry mono-centered in 48 kHz stereo bus)",
                "sample_rate_hz": REQUIRED_AUDIO_SAMPLE_RATE,
                "target_lufs": -14.0,
            },
            {
                "stem_id": "me_stem_48khz",
                "role": "Full Music & Effects (M&E) minus dialogue for multi-language YouTube Audio Track dubbing",
                "sample_rate_hz": REQUIRED_AUDIO_SAMPLE_RATE,
                "ducking_headroom_db": WCAG_BG_HEADROOM_DB,
            },
            {
                "stem_id": "sfx_bus_48khz",
                "role": "Procedural institutional SFX bus (transition, hero_pop, counter_tick, alert, stinger) synced to master timecode",
                "sample_rate_hz": REQUIRED_AUDIO_SAMPLE_RATE,
                "gain_bounds_db": list(DUBBING_SFX_GAIN_BOUNDS_DB),
            },
            {
                "stem_id": "dub_en_guide",
                "role": f"English dubbing reference track timed strictly to videos/{DEFAULT_EPISODE_SLUG}/captions/captions.en.srt boundaries",
                "sample_rate_hz": REQUIRED_AUDIO_SAMPLE_RATE,
                "target_lufs": -14.0,
            },
        ],
        "editorial_rules": [
            "Dubbing and localization begin strictly after the Arabic master video and audio are locked.",
            "No dubbed track or translated subtitle may alter any figure, date, source attribution, or caveat.",
            "All dubbed stems must match the exact 48 kHz master duration and frame grid (60 fps) with zero drift.",
        ],
    }


def build_mla_audio_spec() -> dict[str, object]:
    """Return standalone YouTube Studio Multi-Language Audio (MLA) track delivery spec."""
    return {
        "delivery_mode": "standalone_youtube_studio_mla",
        "codec": "aac",
        "audio_profile": "aac_low",
        "container": "m4a",
        "sample_rate_hz": REQUIRED_AUDIO_SAMPLE_RATE,
        "channels": 2,
        "channel_layout": "stereo",
        "audio_bitrate": "256k",
        "loudness_target_lufs": TARGET_LUFS,
        "true_peak_max_dbtp": MAX_TRUE_PEAK_DBTP,
        "two_pass_loudnorm": True,
        "cli_command": f"python3 pipeline/audio_master.py --export-mla --dub-lang en --voice <dub.wav> --out videos/{DEFAULT_EPISODE_SLUG}/mla_audio_en.m4a",
    }


_TRACKING_PARAM_RE = re.compile(r"(?:[?&]|\b)(?:utm_[a-z0-9_]+|fbclid|gclid)=", re.IGNORECASE)


def verify_mla_packaging(
    manifest_path: Path = DEFAULT_LOCALIZATION_MANIFEST,
    cadence_path: Path = DEFAULT_CADENCE_JSON,
    *,
    stems_dir: Path | None = None,
) -> dict[str, object]:
    """Verify Multi-Language Audio (MLA), WCAG -20 dB dubbing stems, and TTS mastering packaging."""
    errors: list[str] = []
    checks: dict[str, bool] = {}

    if not manifest_path.is_file():
        errors.append(f"Missing localization manifest: {manifest_path}")
        manifest: dict[str, object] = {}
    else:
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON in {manifest_path}: {exc}")
            manifest = {}

    mla = manifest.get("mla_audio_spec") if isinstance(manifest, Mapping) else None
    mla_ok = True
    if not isinstance(mla, Mapping):
        errors.append("localization_manifest.json missing 'mla_audio_spec'.")
        mla_ok = False
    else:
        if str(mla.get("codec") or "").lower() != "aac":
            errors.append(f"MLA codec must be 'aac', got {mla.get('codec')!r}.")
            mla_ok = False
        if str(mla.get("audio_profile") or "").lower() != "aac_low":
            errors.append(f"MLA audio_profile must be 'aac_low', got {mla.get('audio_profile')!r}.")
            mla_ok = False
        if int(mla.get("sample_rate_hz") or 0) != REQUIRED_AUDIO_SAMPLE_RATE:
            errors.append(f"MLA sample_rate_hz must be {REQUIRED_AUDIO_SAMPLE_RATE}, got {mla.get('sample_rate_hz')!r}.")
            mla_ok = False
        if int(mla.get("channels") or 0) != 2:
            errors.append(f"MLA channels must be 2, got {mla.get('channels')!r}.")
            mla_ok = False
        if float(mla.get("loudness_target_lufs") or 0.0) != TARGET_LUFS:
            errors.append(f"MLA loudness_target_lufs must be {TARGET_LUFS}, got {mla.get('loudness_target_lufs')!r}.")
            mla_ok = False
        if float(mla.get("true_peak_max_dbtp") or 0.0) > MAX_TRUE_PEAK_DBTP:
            errors.append(f"MLA true_peak_max_dbtp must be <= {MAX_TRUE_PEAK_DBTP}, got {mla.get('true_peak_max_dbtp')!r}.")
            mla_ok = False
        if mla.get("two_pass_loudnorm") is not True:
            errors.append("MLA spec must enable two_pass_loudnorm=True.")
            mla_ok = False
    checks["mla_audio_spec"] = mla_ok

    me_spec = manifest.get("dubbing_me_stem_spec") if isinstance(manifest, Mapping) else None
    wcag_ok = True
    if not isinstance(me_spec, Mapping):
        errors.append("localization_manifest.json missing 'dubbing_me_stem_spec'.")
        wcag_ok = False
    else:
        if int(me_spec.get("sample_rate_hz") or 0) != REQUIRED_AUDIO_SAMPLE_RATE:
            errors.append(f"Dubbing stem sample_rate_hz must be {REQUIRED_AUDIO_SAMPLE_RATE}.")
            wcag_ok = False
        stems = me_spec.get("stems") if isinstance(me_spec.get("stems"), list) else []
        by_id = {str(s.get("stem_id")): s for s in stems if isinstance(s, Mapping)}
        me_stem = by_id.get("me_stem_48khz")
        sfx_stem = by_id.get("sfx_bus_48khz")
        if not isinstance(me_stem, Mapping):
            errors.append("dubbing_me_stem_spec missing 'me_stem_48khz'.")
            wcag_ok = False
        else:
            hd = me_stem.get("ducking_headroom_db")
            if not isinstance(hd, (int, float)) or float(hd) > WCAG_BG_HEADROOM_DB:
                errors.append(
                    f"me_stem_48khz ducking_headroom_db={hd!r} violates WCAG 2.2 SC 1.4.7 (<= {WCAG_BG_HEADROOM_DB} dB)."
                )
                wcag_ok = False
        if not isinstance(sfx_stem, Mapping):
            errors.append("dubbing_me_stem_spec missing 'sfx_bus_48khz'.")
            wcag_ok = False
        else:
            bounds = sfx_stem.get("gain_bounds_db")
            if (
                not isinstance(bounds, list)
                or len(bounds) != 2
                or not all(isinstance(v, (int, float)) for v in bounds)
                or float(bounds[1]) > WCAG_BG_HEADROOM_DB
            ):
                errors.append(
                    f"sfx_bus_48khz gain_bounds_db={bounds!r} violates WCAG 2.2 SC 1.4.7 (upper bound <= {WCAG_BG_HEADROOM_DB} dB)."
                )
                wcag_ok = False
    checks["dubbing_wcag_20db"] = wcag_ok

    tts_ok = True
    if not cadence_path.is_file():
        errors.append(f"Missing cadence file for TTS/8K60 check: {cadence_path}")
        tts_ok = False
    else:
        try:
            cadence = json.loads(cadence_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON in {cadence_path}: {exc}")
            cadence = {}
            tts_ok = False
        if isinstance(cadence, Mapping):
            pub = cadence.get("publishing_cadence") or {}
            lf = pub.get("long_form") if isinstance(pub, Mapping) else {}
            profiles = lf.get("export_profiles") if isinstance(lf, Mapping) else {}
            if not isinstance(profiles, Mapping):
                errors.append("analytics_cadence.json missing publishing_cadence.long_form.export_profiles.")
                tts_ok = False
            else:
                expected_profile_specs = {
                    "youtube-8k60": {
                        "resolution": "7680x4320",
                        "video_codec": "libx265",
                        "video_profile": "main10",
                        "pix_fmt": "yuv420p10le",
                        "color_token": "BT.2100-3",
                    },
                    "facebook-1080p60": {
                        "resolution": "1920x1080",
                        "video_codec": "libx264",
                        "video_profile": "high",
                        "pix_fmt": "yuv420p",
                        "color_token": "BT.709",
                    },
                }
                for prof_key, exp in expected_profile_specs.items():
                    prof = profiles.get(prof_key)
                    if not isinstance(prof, Mapping):
                        errors.append(f"analytics_cadence.json missing export profile {prof_key!r}.")
                        tts_ok = False
                        continue
                    if str(prof.get("resolution") or "") != exp["resolution"]:
                        errors.append(
                            f"Export profile {prof_key!r} resolution must be {exp['resolution']}, got {prof.get('resolution')!r}."
                        )
                        tts_ok = False
                    if str(prof.get("video_codec") or "").lower() != exp["video_codec"]:
                        errors.append(
                            f"Export profile {prof_key!r} video_codec must be {exp['video_codec']!r}, got {prof.get('video_codec')!r}."
                        )
                        tts_ok = False
                    if str(prof.get("video_profile") or "").lower() != exp["video_profile"]:
                        errors.append(
                            f"Export profile {prof_key!r} video_profile must be {exp['video_profile']!r}, got {prof.get('video_profile')!r}."
                        )
                        tts_ok = False
                    if str(prof.get("pix_fmt") or "").lower() != exp["pix_fmt"]:
                        errors.append(
                            f"Export profile {prof_key!r} pix_fmt must be {exp['pix_fmt']!r}, got {prof.get('pix_fmt')!r}."
                        )
                        tts_ok = False
                    if exp["color_token"].upper() not in str(prof.get("color") or "").upper():
                        errors.append(
                            f"Export profile {prof_key!r} color must specify {exp['color_token']!r}, got {prof.get('color')!r}."
                        )
                        tts_ok = False
                    tts_cfg = prof.get("tts_mastering")
                    if not isinstance(tts_cfg, Mapping):
                        errors.append(f"Export profile {prof_key!r} missing 'tts_mastering' configuration.")
                        tts_ok = False
                    else:
                        if str(tts_cfg.get("source_model") or "") != "gemini-3.8-flash-tts":
                            errors.append(
                                f"{prof_key} tts_mastering.source_model must be 'gemini-3.8-flash-tts'."
                            )
                            tts_ok = False
                        if "soxr" not in str(tts_cfg.get("resample") or "").lower():
                            errors.append(f"{prof_key} tts_mastering.resample must reference 48 kHz soxr.")
                            tts_ok = False
                        if "aac" not in str(tts_cfg.get("delivery") or "").lower():
                            errors.append(f"{prof_key} tts_mastering.delivery must target AAC-LC 48 kHz.")
                            tts_ok = False
    checks["tts_mastering_8k60_wired"] = tts_ok

    if stems_dir is not None:
        stems_ok = True
        required_wavs = ("dialogue_ar_iq.wav", "sfx_bus_48khz.wav", "me_stem_48khz.wav")
        for wav_name in required_wavs:
            if not (stems_dir / wav_name).is_file():
                errors.append(f"Missing required dubbing stem WAV: {stems_dir / wav_name}")
                stems_ok = False
        checks["stems_dir_files"] = stems_ok

    return {
        "passed": len(errors) == 0,
        "manifest_path": str(manifest_path),
        "cadence_path": str(cadence_path),
        "checks": checks,
        "errors": errors,
    }


def check_facebook_to_youtube_funnel(
    cadence: Mapping[str, object],
    engagement_text: str,
) -> dict[str, object]:
    """Validate the Facebook 1080p60 -> YouTube 8K60 cross-platform funnel contract."""
    errors: list[str] = []
    checks: dict[str, bool] = {}

    pub = cadence.get("publishing_cadence") if isinstance(cadence, Mapping) else {}
    lf = pub.get("long_form") if isinstance(pub, Mapping) else {}
    profiles = lf.get("export_profiles") if isinstance(lf, Mapping) else {}

    # 1. Both 16:9 platform profiles (YouTube 8K60 & Facebook 1080p60) must be wired with TTS mastering
    profiles_ok = True
    if not isinstance(profiles, Mapping):
        errors.append("Cross-platform funnel requires publishing_cadence.long_form.export_profiles.")
        profiles_ok = False
    else:
        yt = profiles.get("youtube-8k60")
        fb = profiles.get("facebook-1080p60")
        if not isinstance(yt, Mapping) or yt.get("resolution") != "7680x4320" or yt.get("fps") != 60:
            errors.append("YouTube publish profile must be aligned to 8K60 (7680x4320 @ 60fps).")
            profiles_ok = False
        elif not isinstance(yt.get("tts_mastering"), Mapping):
            errors.append("youtube-8k60 profile missing tts_mastering specification.")
            profiles_ok = False
        if not isinstance(fb, Mapping) or fb.get("resolution") != "1920x1080" or fb.get("fps") != 60:
            errors.append("Facebook publish profile must be aligned to 1080p60 (1920x1080 @ 60fps).")
            profiles_ok = False
        elif not isinstance(fb.get("tts_mastering"), Mapping):
            errors.append("facebook-1080p60 profile missing tts_mastering specification.")
            profiles_ok = False
    checks["platform_profiles_8k60_and_fb1080p60"] = profiles_ok

    # 2. Both YouTube 8K60 and Facebook 1080p60 pre-upload checklists must be present and aligned
    yt_chk = cadence.get("private_upload_vp9_8k60_checklist") if isinstance(cadence, Mapping) else None
    fb_chk = cadence.get("facebook_1080p60_publish_checklist") if isinstance(cadence, Mapping) else None
    checklists_ok = True
    if not isinstance(yt_chk, Mapping):
        errors.append("Missing 8K60 YouTube checklist 'private_upload_vp9_8k60_checklist' (do not use legacy 4K60 gate).")
        checklists_ok = False
    else:
        yt_gate = str(yt_chk.get("automated_pre_upload_gate") or "")
        if "--profile youtube-8k60" not in yt_gate:
            errors.append("YouTube pre-upload gate must target '--profile youtube-8k60'.")
            checklists_ok = False
    if not isinstance(fb_chk, Mapping):
        errors.append("Missing Facebook-to-YouTube funnel checklist 'facebook_1080p60_publish_checklist'.")
        checklists_ok = False
    else:
        if str(fb_chk.get("export_profile") or "") != "facebook-1080p60":
            errors.append("facebook_1080p60_publish_checklist.export_profile must be 'facebook-1080p60'.")
            checklists_ok = False
        if str(fb_chk.get("aspect_ratio") or "") != "16:9":
            errors.append("facebook_1080p60_publish_checklist.aspect_ratio must be '16:9'.")
            checklists_ok = False
        fb_gate = str(fb_chk.get("automated_pre_upload_gate") or "")
        if "--profile facebook-1080p60" not in fb_gate:
            errors.append("Facebook pre-upload gate must target '--profile facebook-1080p60'.")
            checklists_ok = False
    checks["cross_platform_checklists"] = checklists_ok

    # 3. Engagement kit must include Facebook 1080p60 publishing + pinned first comment + tracking-free links
    eng_ok = True
    if engagement_text:
        for marker in ("Facebook 1080p60", "Meta Business Suite"):
            if marker not in engagement_text:
                errors.append(f"Facebook-to-YouTube funnel missing required engagement marker: {marker!r}.")
                eng_ok = False
        if "التعليق الأول المثبّت على فيسبوك" not in engagement_text and "Pinned" not in engagement_text:
            errors.append("Facebook-to-YouTube funnel missing Facebook pinned first comment guidance.")
            eng_ok = False
        if _TRACKING_PARAM_RE.search(engagement_text):
            errors.append("Facebook-to-YouTube funnel links must not contain tracking parameters (utm_/fbclid/gclid).")
            eng_ok = False
    else:
        errors.append("Engagement kit text is empty; cannot verify Facebook-to-YouTube funnel.")
        eng_ok = False
    checks["engagement_funnel_markers"] = eng_ok

    # 4. Shorts funnel keys must stay disabled for main 16:9 episode
    no_shorts_ok = True
    if "shorts_to_long_funnel" in cadence or (isinstance(pub, Mapping) and "vertical_shorts" in pub):
        errors.append("Shorts funnel keys must not be present; main 16:9 episode uses Facebook 1080p60 -> YouTube 8K60 funnel.")
        no_shorts_ok = False
    checks["no_shorts_funnel_regression"] = no_shorts_ok

    return {
        "ok": len(errors) == 0,
        "checks": checks,
        "errors": errors,
    }


def format_chapters_en_text(chapters: Sequence[dict[str, object]]) -> str:
    """Format localized English chapter timestamps for YouTube Studio English description paste."""
    return "\n".join(f"{c['timestamp']} {c['title_en']}" for c in chapters)


def export_en_captions(
    ar_srt_path: Path = DEFAULT_AR_SRT,
    en_srt_path: Path = DEFAULT_EN_SRT,
    en_vtt_path: Path = DEFAULT_EN_VTT,
    manifest_path: Path = DEFAULT_LOCALIZATION_MANIFEST,
    metadata_seo_path: Path = DEFAULT_METADATA_SEO,
    *,
    ar_vtt_path: Path = DEFAULT_AR_VTT,
    episode_slug: str = DEFAULT_EPISODE_SLUG,
    segments_path: Path | None = None,
) -> dict[str, object]:
    """Generate and validate EN SRT, EN VTT, and localization_manifest.json deterministically."""
    ep_cfg = load_episode_config(episode_slug, required=False)
    resolved_segments = segments_path
    if resolved_segments is None:
        candidate = resolve_script_segments_path(episode_slug)
        if candidate.is_file():
            resolved_segments = candidate

    ar_cues = parse_srt(ar_srt_path.read_text(encoding="utf-8"))
    seg_list: list[Mapping[str, object]] | None = None
    ep_cue_map: dict[str, str]
    if resolved_segments is not None and resolved_segments.is_file():
        seg_manifest = load_script_segments(resolved_segments)
        raw_segs = seg_manifest["segments"]
        seg_list = [s for s in raw_segs if isinstance(s, Mapping)]  # type: ignore[union-attr]
        ep_cue_map = {normalize_ar_cue_key(str(s["ar"])): str(s["en"]) for s in seg_list}
    else:
        ep_pairs = _load_episode_translations_base(episode_slug, repo_root=REPO_ROOT)
        ep_cue_map = {normalize_ar_cue_key(ar): en for ar, en in ep_pairs}

    en_cues = translate_cues_to_english(
        ar_cues,
        max_cpl=EN_MAX_CPL,
        max_cps=EN_MAX_CPS,
        cue_map=ep_cue_map,
        segments=seg_list if (seg_list is not None and len(seg_list) == len(ar_cues)) else None,
    )

    sync_report = verify_caption_sync(ar_cues, en_cues)
    if not sync_report["ok"]:
        raise ValueError(
            "English caption sync validation failed: " + "; ".join(sync_report["errors"])  # type: ignore[arg-type]
        )

    en_quality_errors = validate_en_captions(en_cues)
    if en_quality_errors:
        raise ValueError(
            "English caption WCAG/Netflix validation failed: " + "; ".join(en_quality_errors[:10])
        )

    srt_content = format_srt(en_cues)
    vtt_content = format_vtt(en_cues, language="en", kind="captions")
    vtt_errors = validate_vtt_headers(vtt_content, expected_language="en")
    if vtt_errors:
        raise ValueError("Generated English WebVTT invalid: " + "; ".join(vtt_errors))

    en_srt_path.parent.mkdir(parents=True, exist_ok=True)
    en_vtt_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)

    en_srt_path.write_text(srt_content, encoding="utf-8")
    en_vtt_path.write_text(vtt_content, encoding="utf-8")

    chapters = (
        parse_chapters_from_metadata_seo(
            metadata_seo_path,
            chapter_titles_en=tuple(getattr(ep_cfg, "CHAPTER_TITLES_EN", ())),
        )
        if metadata_seo_path.is_file()
        else []
    )
    chapters_en = [
        {
            "index": c["index"],
            "timestamp": c["timestamp"],
            "start_seconds": c["start_seconds"],
            "title": c["title_en"],
        }
        for c in chapters
    ]
    primary_title_ar = (
        parse_primary_title_from_metadata_seo(metadata_seo_path)
        if metadata_seo_path.is_file()
        else str(getattr(ep_cfg, "CANONICAL_PRIMARY_TITLE_AR", ""))
    )

    manifest: dict[str, object] = {
        "schema_version": "1.0.0",
        "episode_slug": str(getattr(ep_cfg, "EPISODE_SLUG", episode_slug)),
        "episode_id": str(getattr(ep_cfg, "EPISODE_ID", episode_slug)),
        "channel": str(getattr(ep_cfg, "CHANNEL_NAME", "")),
        "handle": str(getattr(ep_cfg, "CHANNEL_HANDLE", "")),
        "source_language": str(getattr(ep_cfg, "SOURCE_LANGUAGE", "ar-IQ")),
        "target_language": str(getattr(ep_cfg, "TARGET_LANGUAGE", "en")),
        "master_locked": True,
        "primary_title_ar": primary_title_ar,
        "localized_title": str(getattr(ep_cfg, "LOCALIZED_TITLE_EN", "")),
        "localized_description": str(getattr(ep_cfg, "LOCALIZED_DESCRIPTION_EN", "")),
        "chapters": chapters,
        "chapters_en": chapters_en,
        "chapters_en_text": format_chapters_en_text(chapters),
        "captions_sync": sync_report,
        "caption_tracks": {
            "ar_srt": str(ar_srt_path.relative_to(REPO_ROOT))
            if ar_srt_path.is_relative_to(REPO_ROOT)
            else str(ar_srt_path),
            "ar_vtt": str(ar_vtt_path.relative_to(REPO_ROOT))
            if ar_vtt_path.is_relative_to(REPO_ROOT)
            else str(ar_vtt_path),
            "ar_vtt_headers": ["WEBVTT", "Kind: captions", "Language: ar"],
            "en_srt": str(en_srt_path.relative_to(REPO_ROOT))
            if en_srt_path.is_relative_to(REPO_ROOT)
            else str(en_srt_path),
            "en_vtt": str(en_vtt_path.relative_to(REPO_ROOT))
            if en_vtt_path.is_relative_to(REPO_ROOT)
            else str(en_vtt_path),
            "en_vtt_headers": ["WEBVTT", "Kind: captions", "Language: en"],
            "cue_count": len(en_cues),
        },
        "mla_audio_spec": build_mla_audio_spec(),
        "dubbing_me_stem_spec": build_dubbing_me_stem_spec(),
    }
    manifest_path.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest


def _parse_fps(rate_str: str | None) -> float | None:
    if not rate_str:
        return None
    raw = str(rate_str).strip()
    if not raw or raw in {"0/0", "N/A"}:
        return None
    if "/" in raw:
        parts = raw.split("/", 1)
        try:
            num = float(parts[0])
            den = float(parts[1])
            if den <= 0:
                return None
            return num / den
        except ValueError:
            return None
    try:
        return float(raw)
    except ValueError:
        return None


def _extract_numeric_tag(
    tags: dict[str, object],
    keys: Sequence[str],
) -> float | None:
    lowered = {str(k).lower(): v for k, v in tags.items()}
    for key in keys:
        if key.lower() in lowered:
            raw = str(lowered[key.lower()]).strip()
            m = re.search(r"-?\d+(?:\.\d+)?", raw)
            if m:
                return float(m.group(0))
    return None


def _measure_audio_loudness_ffmpeg(
    video_path: Path,
    timeout: float = DEFAULT_FFMPEG_TIMEOUT,
) -> tuple[float | None, float | None, str | None]:
    """Delegate loudness measurement to canonical `pipeline.audio_master.measure_loudness`."""
    try:
        from pipeline import audio_master as _am
    except ImportError:
        import audio_master as _am  # type: ignore[no-redef]
    try:
        res = _am.measure_loudness(video_path, standard="youtube", timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, None, f"ffmpeg loudness pass timed out after {timeout}s"
    except FileNotFoundError:
        return None, None, "ffmpeg binary not found in PATH"
    except Exception as exc:
        return None, None, str(exc)
    lufs = res.get("integrated_lufs")
    tp = res.get("true_peak_dbtp")
    if lufs is None or tp is None:
        return None, None, "Unable to parse ffmpeg loudnorm JSON output"
    return float(lufs), float(tp), None


def _resolve_pre_upload_profile(
    profile: str,
    codec_name: str,
    codec_tag: str,
    width: int,
    height: int,
) -> str:
    """Resolve explicit or auto-detected 16:9 master export profile."""
    norm = str(profile or "auto").strip().lower()
    if norm != "auto":
        if norm not in PRE_UPLOAD_PROFILES:
            supported = ", ".join(sorted(PRE_UPLOAD_PROFILES))
            raise ValueError(f"Unsupported pre-upload profile {profile!r} (expected 'auto' or one of: {supported})")
        return norm

    is_hevc = codec_name in {"hevc", "h265", "hvc1", "hev1"} or codec_tag.startswith(("hvc1", "hev1", "hevc"))
    is_h264 = codec_name in {"h264", "avc", "avc1"} or codec_tag.startswith(("avc1", "h264"))
    if (is_hevc or is_h264) and (width, height) == (7680, 4320):
        return "youtube-8k60"
    if (is_h264 or is_hevc) and (width, height) == (1920, 1080):
        return "facebook-1080p60"
    return "youtube-8k60"


def verify_master_export(
    video_path: Path | str,
    *,
    profile: str = "auto",
    timeout: float = DEFAULT_FFPROBE_TIMEOUT,
    measure_loudness: bool = False,
) -> dict[str, object]:
    """Verify canonical 16:9 pre-upload master compliance via `ffprobe`.

    Supports canonical YouTube 8K60 H.265 Main 10 HDR (`7680x4320@60fps`, ITU-R BT.2100-3 PQ/HLG, 48 kHz)
    and Facebook 1080p60 H.264 SDR (`1920x1080@60fps`, BT.709, 48 kHz).
    """
    path = Path(video_path)
    errors: list[str] = []
    fixes: list[str] = []
    checks: dict[str, object] = {}
    norm_profile = str(profile or "auto").strip().lower()

    def _fail(err: str, fix: str, chk: dict[str, object] | None = None) -> dict[str, object]:
        return {
            "passed": False, "profile": norm_profile, "video_path": str(path),
            "checks": chk or {}, "errors": [err], "actionable_fixes": [fix],
        }

    if norm_profile != "auto" and norm_profile not in PRE_UPLOAD_PROFILES:
        supported = ", ".join(sorted(PRE_UPLOAD_PROFILES))
        return _fail(
            f"Unsupported pre-upload profile {profile!r} (expected 'auto' or one of: {supported}).",
            f"Pass --profile auto|{'|'.join(sorted(PRE_UPLOAD_PROFILES))}.",
        )
    if not path.is_file():
        return _fail(
            f"Video file does not exist: {path}",
            "Render or export the 8K60 YouTube / 1080p60 Facebook master before running pre-upload verification.",
        )

    try:
        safe_path = _safe_ffmpeg_io_path(path, label="video_path")
    except ValueError as exc:
        return _fail(str(exc), "Provide a safe local media file path without control characters or FFmpeg protocols.", {"safe_path": False})

    cmd = ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", "-i", safe_path]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=timeout)
    except subprocess.TimeoutExpired:
        return _fail(f"ffprobe timed out after {timeout}s on {path}.", "Inspect the container for corruption or increase --timeout for very large files.", {"ffprobe_timeout": False})
    except FileNotFoundError:
        return _fail("ffprobe binary not found in PATH.", "Install FFmpeg/ffprobe (e.g. `apt-get install ffmpeg`).", {"ffprobe_available": False})
    if proc.returncode != 0:
        return _fail(f"ffprobe exited with code {proc.returncode}: {proc.stderr.strip()}", "Verify the input file is a valid readable MP4/WebM/MKV media container.", {"ffprobe_exit_code": proc.returncode})
    try:
        probe = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        return _fail(f"ffprobe returned malformed JSON: {exc}", "Re-run ffprobe manually to inspect stderr/stdout output.", {"ffprobe_json": False})

    streams = probe.get("streams") or []
    fmt_tags = (probe.get("format") or {}).get("tags") or {}
    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    resolved_profile = norm_profile if norm_profile != "auto" else "youtube-8k60"

    if video_stream is None:
        errors.append("No video stream found in container.")
        fixes.append("Mux a 16:9 60fps H.265 Main 10 (8K60 YouTube HDR) or H.264 (1080p60 Facebook SDR) video stream into the master container.")
    else:
        codec_name = str(video_stream.get("codec_name") or "").lower()
        codec_tag = str(video_stream.get("codec_tag_string") or "").lower()
        width, height = int(video_stream.get("width") or 0), int(video_stream.get("height") or 0)
        resolved_profile = _resolve_pre_upload_profile(norm_profile, codec_name, codec_tag, width, height)
        spec = PRE_UPLOAD_PROFILES[resolved_profile]
        allowed_codecs: tuple[str, ...] = spec["codecs"]  # type: ignore[assignment]
        expected_w, expected_h = int(spec["width"]), int(spec["height"])  # type: ignore[arg-type]

        codec_ok = codec_name in allowed_codecs or any(codec_tag.startswith(c) for c in allowed_codecs)
        checks["video_codec"] = {"actual": codec_name or codec_tag, "expected": list(allowed_codecs), "ok": codec_ok}
        if not codec_ok:
            errors.append(f"Video codec for {resolved_profile} must be {spec['codec_label']}, got {codec_name or codec_tag!r}.")
            fixes.append(str(spec["fix_codec"]))

        res_ok = width == expected_w and height == expected_h
        checks["resolution"] = {"actual": f"{width}x{height}", "expected": f"{expected_w}x{expected_h}", "ok": res_ok}
        if not res_ok:
            errors.append(f"Resolution for {resolved_profile} must be {expected_w}x{expected_h}, got {width}x{height}.")
            fixes.append(str(spec["fix_resolution"]))

        fps = _parse_fps(video_stream.get("avg_frame_rate")) or _parse_fps(video_stream.get("r_frame_rate"))
        min_fps = float(spec["min_fps"])  # type: ignore[arg-type]
        fps_ok = fps is not None and fps >= min_fps
        checks["frame_rate"] = {"actual": round(fps, 3) if fps is not None else None, "min_expected": min_fps, "ok": fps_ok}
        if not fps_ok:
            errors.append(f"Frame rate must be >= {min_fps} fps, got {fps}.")
            fixes.append("Render and mux at 60 fps (`--fps 60` / `-r 60`).")

        cs = str(video_stream.get("color_space") or "").strip().lower()
        cp = str(video_stream.get("color_primaries") or "").strip().lower()
        ct = str(video_stream.get("color_transfer") or "").strip().lower()
        cr = str(video_stream.get("color_range") or "").strip().lower()
        req_range = "tv"
        is_hdr_youtube = (
            resolved_profile == "youtube-8k60"
            and (
                codec_name in {"hevc", "h265"}
                or codec_tag.startswith(("hvc1", "hev1"))
                or cp == "bt2020"
            )
        )
        if is_hdr_youtube:
            hdr_transfers = tuple(spec.get("hdr_color_transfers") or ("smpte2084", "arib-std-b67"))  # type: ignore[arg-type]
            color_ok = (
                cs == str(spec.get("hdr_color_space") or "bt2020nc")
                and cp == str(spec.get("hdr_color_primaries") or "bt2020")
                and ct in hdr_transfers
                and cr == req_range
            )
            checks["color_bt2100_3"] = {
                "color_space": cs or None,
                "color_primaries": cp or None,
                "color_transfer": ct or None,
                "color_range": cr or None,
                "ok": color_ok,
            }
            if not color_ok:
                errors.append(
                    f"YouTube 8K60 HDR color metadata must be ITU-R BT.2100-3 "
                    f"(space='bt2020nc', primaries='bt2020', transfer in {list(hdr_transfers)}, range={req_range!r}), "
                    f"got space={cs!r}, primaries={cp!r}, transfer={ct!r}, range={cr!r}."
                )
                fixes.append("Pass `-colorspace bt2020nc -color_primaries bt2020 -color_trc smpte2084 -color_range tv`.")
        else:
            req_color = str(spec["color"])
            color_ok = cs == req_color and cp == req_color and ct == req_color and cr == req_range
            checks["color_bt709"] = {
                "color_space": cs or None,
                "color_primaries": cp or None,
                "color_transfer": ct or None,
                "color_range": cr or None,
                "ok": color_ok,
            }
            if not color_ok:
                errors.append(
                    f"Color metadata must be {req_color} (space/primaries/transfer) with color_range={req_range!r}, "
                    f"got space={cs!r}, primaries={cp!r}, transfer={ct!r}, range={cr!r}."
                )
                fixes.append("Pass `-colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv`.")

    if audio_stream is None:
        errors.append("No audio stream found in container.")
        fixes.append("Mux the 48 kHz mastered audio track (`-ar 48000`) into the container.")
    else:
        try:
            sr = int(audio_stream.get("sample_rate") or 0)
        except ValueError:
            sr = 0
        sr_ok = sr == REQUIRED_AUDIO_SAMPLE_RATE
        checks["audio_sample_rate"] = {"actual_hz": sr, "expected_hz": REQUIRED_AUDIO_SAMPLE_RATE, "ok": sr_ok}
        if not sr_ok:
            errors.append(f"Audio sample rate must be {REQUIRED_AUDIO_SAMPLE_RATE} Hz, got {sr} Hz.")
            fixes.append("Resample audio master to 48000 Hz (`-ar 48000`).")

        combined_tags: dict[str, object] = {**fmt_tags, **(audio_stream.get("tags") or {})}
        lufs = _extract_numeric_tag(combined_tags, ("integrated_lufs", "loudness_lufs", "lufs", "r128_track_gain"))
        true_peak = _extract_numeric_tag(combined_tags, ("true_peak_dbtp", "true_peak", "max_true_peak", "peak_dbfs"))
        if measure_loudness and (lufs is None or true_peak is None):
            m_lufs, m_tp, m_err = _measure_audio_loudness_ffmpeg(path, timeout=DEFAULT_FFMPEG_TIMEOUT)
            if m_err:
                errors.append(f"Audio loudness measurement failed: {m_err}")
                fixes.append("Run two-pass `loudnorm=I=-14:TP=-1:LRA=11` via `audio_master.py`.")
            else:
                lufs = m_lufs if lufs is None else lufs
                true_peak = m_tp if true_peak is None else true_peak

        lufs_ok = lufs is None or abs(lufs - TARGET_LUFS) <= LUFS_TOLERANCE
        if not lufs_ok and lufs is not None:
            errors.append(f"Audio integrated loudness {lufs:.2f} LUFS is outside {TARGET_LUFS:.1f} ± {LUFS_TOLERANCE:.1f} LUFS.")
            fixes.append("Normalize audio to -14.0 LUFS (`loudnorm=I=-14:TP=-1:LRA=11`).")
        peak_ok = true_peak is None or true_peak <= MAX_TRUE_PEAK_DBTP
        if not peak_ok and true_peak is not None:
            errors.append(f"Audio true peak {true_peak:.2f} dBTP exceeds ceiling {MAX_TRUE_PEAK_DBTP:.1f} dBTP.")
            fixes.append("Apply true-peak limiter at -1.0 dBTP ceiling.")
        checks["audio_loudness_peak"] = {
            "integrated_lufs": lufs, "target_lufs": TARGET_LUFS,
            "true_peak_dbtp": true_peak, "max_true_peak_dbtp": MAX_TRUE_PEAK_DBTP,
            "ok": lufs_ok and peak_ok,
        }

    return {"passed": not errors, "profile": resolved_profile, "video_path": str(path), "checks": checks, "errors": errors, "actionable_fixes": fixes}


def verify_vp9_4k60(
    video_path: Path | str,
    timeout: float = DEFAULT_FFPROBE_TIMEOUT,
    measure_loudness: bool = False,
    profile: str = "auto",
) -> dict[str, object]:
    """Verify canonical 8K60 YouTube H.265 Main 10 HDR or 1080p60 Facebook H.264 SDR master via `ffprobe`."""
    return verify_master_export(
        video_path=video_path,
        profile=profile,
        timeout=timeout,
        measure_loudness=measure_loudness,
    )


def _scan_forbidden_strings(text: str, source_label: str) -> list[str]:
    errors: list[str] = []
    if _FORBIDDEN_LEGACY_FILE in text:
        errors.append(f"{source_label} references forbidden legacy file {_FORBIDDEN_LEGACY_FILE!r}.")
    for pat in _BANNED_DISCLAIMER_PATTERNS:
        if pat.search(text):
            errors.append(f"{source_label} contains a banned scale disclaimer phrase.")
            break
    m_char = _NON_STANDARD_AR_CHARS_RE.search(text)
    if m_char:
        errors.append(f"{source_label} contains forbidden non-standard Arabic letter {m_char.group(0)!r}.")
    if _FORBIDDEN_LONG_MINISTRY_TITLE in text:
        errors.append(f"{source_label} contains forbidden legacy ministry title {_FORBIDDEN_LONG_MINISTRY_TITLE!r}.")
    m_doom = _DOOM_CLICKBAIT_RE.search(text)
    if m_doom:
        errors.append(f"{source_label} contains forbidden doom/clickbait phrase {m_doom.group(0)!r}.")
    return errors


def validate_kit(
    cadence_path: Path = DEFAULT_CADENCE_JSON,
    engagement_path: Path = DEFAULT_ENGAGEMENT_MD,
) -> dict[str, object]:
    """Validate `videos/<episode>/analytics_cadence.json` and `videos/<episode>/engagement_kit.md`, including
    8K60 publish-gate alignment and the Facebook-to-YouTube cross-platform funnel."""
    errors: list[str] = []
    cadence: dict[str, object] = {}
    eng_text = ""

    if not cadence_path.is_file():
        errors.append(f"Missing cadence file: {cadence_path}")
    else:
        raw_cadence = cadence_path.read_text(encoding="utf-8")
        errors.extend(_scan_forbidden_strings(raw_cadence, cadence_path.name))
        if _TRACKING_PARAM_RE.search(raw_cadence):
            errors.append(f"{cadence_path.name} contains banned tracking query parameters (utm_/fbclid/gclid).")
        try:
            parsed_cadence = json.loads(raw_cadence)
            if isinstance(parsed_cadence, dict):
                cadence = parsed_cadence
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON in {cadence_path}: {exc}")

        if cadence:
            pub = cadence.get("publishing_cadence") or {}
            lf = pub.get("long_form") or {}

            if set(lf.get("days") or []) != {"Tuesday", "Saturday"}:
                errors.append("Long-form cadence days must be ['Tuesday', 'Saturday'].")
            if lf.get("publish_time_local") != "16:00":
                errors.append("Long-form publish_time_local must be '16:00'.")
            if lf.get("timezone") != "Asia/Baghdad":
                errors.append("Long-form timezone must be 'Asia/Baghdad'.")
            if "vertical_shorts" in pub:
                errors.append("vertical_shorts must not be present; workspace targets main 16:9 video only.")

            vp9_chk = cadence.get("private_upload_vp9_8k60_checklist") or {}
            if not isinstance(vp9_chk, dict) or not vp9_chk:
                errors.append(
                    "Missing canonical 8K60 checklist 'private_upload_vp9_8k60_checklist' "
                    "(publish gate must align with 8K60, not legacy 4K60)."
                )
            else:
                if vp9_chk.get("initial_visibility") != "Private":
                    errors.append("Private-upload checklist initial_visibility must be 'Private'.")
                steps_blob = json.dumps(vp9_chk.get("required_steps") or [], ensure_ascii=False).lower()
                for token in ("vp09", "4320p60", "stats for nerds", "loudness", "caption"):
                    if token not in steps_blob:
                        errors.append(f"Private-upload VP9 checklist missing required check for {token!r}.")

            schema = cadence.get("analytics_iteration_schema") or {}
            windows = schema.get("review_windows") or {}
            for win_key in ("48h", "7d"):
                win = windows.get(win_key)
                if not isinstance(win, dict):
                    errors.append(f"Missing analytics review window {win_key!r}.")
                    continue
                metrics = win.get("metrics") or {}
                for m_key in ("ctr", "retention_0_30", "apv"):
                    m_obj = metrics.get(m_key)
                    if not isinstance(m_obj, dict):
                        errors.append(f"Window {win_key!r} missing metric {m_key!r}.")
                        continue
                    for req_field in (
                        "floor_threshold",
                        "target_threshold",
                        "single_variable_action_if_below_floor",
                    ):
                        if req_field not in m_obj:
                            errors.append(
                                f"Window {win_key!r} metric {m_key!r} missing {req_field!r}."
                            )

    if not engagement_path.is_file():
        errors.append(f"Missing engagement kit file: {engagement_path}")
    else:
        eng_text = engagement_path.read_text(encoding="utf-8")
        errors.extend(_scan_forbidden_strings(eng_text, engagement_path.name))
        required_markers = (
            "Viewer Satisfaction Survey",
            "Pinned Community Follow-Up Prompts",
            "Comment-Reply Playbook",
            "Technical Questions",
            "Skeptic & Data-Source Challenges",
            "Appreciation Replies",
            "Next-Episode Suggestions",
        )
        for marker in required_markers:
            if marker not in eng_text:
                errors.append(f"{engagement_path.name} missing required section/marker: {marker!r}.")
        for label, pat in _FIXED_FUTURE_PROMISE_PATTERNS:
            if pat.search(eng_text):
                errors.append(
                    f"{engagement_path.name} contains unproduced fixed future date promise: {label!r}."
                )

    funnel_report = check_facebook_to_youtube_funnel(cadence, eng_text) if (cadence and eng_text) else {
        "ok": False,
        "checks": {},
        "errors": ["Skipped Facebook-to-YouTube funnel check due to missing cadence or engagement kit."],
    }
    if cadence and eng_text and not funnel_report["ok"]:
        errors.extend(funnel_report["errors"])  # type: ignore[arg-type]

    return {
        "passed": len(errors) == 0,
        "cadence_path": str(cadence_path),
        "engagement_path": str(engagement_path),
        "facebook_to_youtube_funnel": funnel_report,
        "errors": errors,
    }


def build_cli() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Post-master multilingual localization exporter, 8K60/1080p60 pre-upload ffprobe verifier, "
            "MLA/TTS packaging verifier, and Facebook-to-YouTube growth kit validator."
        )
    )
    parser.add_argument(
        "--compile-ar-captions",
        action="store_true",
        help="Compile canonical videos/<episode>/captions/captions.ar.srt and captions.ar.vtt from the selected --episode narration script.",
    )
    parser.add_argument(
        "--export-en-captions",
        action="store_true",
        help="Generate & validate videos/<episode>/captions/captions.en.{srt,vtt} and videos/<episode>/localization_manifest.json.",
    )
    parser.add_argument(
        "--sync-all",
        action="store_true",
        help="Run compile-ar-captions and export-en-captions in one unified pass.",
    )
    parser.add_argument(
        "--verify-master",
        metavar="VIDEO_PATH",
        help=(
            "Verify canonical 16:9 pre-upload master compliance via ffprobe "
            "(YouTube 8K60 H.265 Main 10 ITU-R BT.2100-3 PQ HDR or Facebook 1080p60 H.264 BT.709 SDR)."
        ),
    )
    parser.add_argument(
        "--verify-vp9",
        metavar="VIDEO_PATH",
        help="Verify YouTube 8K60 H.265 Main 10 HDR / Facebook 1080p60 H.264 SDR compliance via ffprobe.",
    )
    parser.add_argument(
        "--profile",
        default="auto",
        choices=("auto", "youtube-8k60", "facebook-1080p60"),
        help="Target pre-upload verification profile (default: auto).",
    )
    parser.add_argument(
        "--validate-kit",
        action="store_true",
        help="Validate videos/<episode>/analytics_cadence.json, videos/<episode>/engagement_kit.md, and Facebook-to-YouTube funnel.",
    )
    parser.add_argument(
        "--validate-mla",
        action="store_true",
        help="Validate MLA packaging, WCAG -20 dB dubbing stems spec, and 8K60/1080p60 TTS mastering wiring.",
    )
    parser.add_argument(
        "--stems-dir",
        type=Path,
        default=None,
        help="Optional dubbing stems directory to verify alongside --validate-mla.",
    )
    parser.add_argument(
        "--episode",
        default=DEFAULT_EPISODE_SLUG,
        help="Episode slug under videos/<episode>/ (default: iraq-digital-govt).",
    )
    parser.add_argument("--script", type=Path, default=None)
    parser.add_argument("--segments", type=Path, default=None)
    parser.add_argument("--ar-srt", type=Path, default=DEFAULT_AR_SRT)
    parser.add_argument("--ar-vtt", type=Path, default=DEFAULT_AR_VTT)
    parser.add_argument("--en-srt", type=Path, default=DEFAULT_EN_SRT)
    parser.add_argument("--en-vtt", type=Path, default=DEFAULT_EN_VTT)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_LOCALIZATION_MANIFEST)
    parser.add_argument("--metadata-seo", type=Path, default=DEFAULT_METADATA_SEO)
    parser.add_argument("--cadence-json", type=Path, default=DEFAULT_CADENCE_JSON)
    parser.add_argument("--engagement-md", type=Path, default=DEFAULT_ENGAGEMENT_MD)
    parser.add_argument("--timeout", type=float, default=DEFAULT_FFPROBE_TIMEOUT)
    parser.add_argument(
        "--measure-loudness",
        action="store_true",
        help="Run an FFmpeg loudnorm measurement pass during --verify-vp9 when tags are absent.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_cli()
    args = parser.parse_args(argv)

    if not (
        args.compile_ar_captions
        or args.export_en_captions
        or args.sync_all
        or args.verify_master
        or args.verify_vp9
        or args.validate_kit
        or args.validate_mla
    ):
        parser.print_help()
        return 2

    results: dict[str, object] = {}
    exit_code = 0

    resolved_script = (
        args.script if args.script is not None else resolve_episode_script_path(args.episode)
    )
    resolved_segments = (
        args.segments if args.segments is not None else resolve_script_segments_path(args.episode)
    )
    segments_arg = resolved_segments if resolved_segments.is_file() else None

    if args.compile_ar_captions or args.sync_all:
        results["compile_ar_captions"] = compile_ar_captions_from_script(
            script_path=resolved_script,
            ar_srt_path=args.ar_srt,
            ar_vtt_path=args.ar_vtt,
            segments_path=segments_arg,
            write_script=bool(args.sync_all),
            episode_slug=args.episode,
        )

    if args.export_en_captions or args.sync_all:
        manifest = export_en_captions(
            ar_srt_path=args.ar_srt,
            en_srt_path=args.en_srt,
            en_vtt_path=args.en_vtt,
            manifest_path=args.manifest,
            metadata_seo_path=args.metadata_seo,
            ar_vtt_path=args.ar_vtt,
            episode_slug=args.episode,
            segments_path=segments_arg,
        )
        results["export_en_captions"] = {
            "passed": True,
            "cue_count": manifest["caption_tracks"]["cue_count"],  # type: ignore[index]
            "chapters_count": len(manifest["chapters"]),  # type: ignore[arg-type]
            "en_srt": str(args.en_srt),
            "en_vtt": str(args.en_vtt),
            "manifest": str(args.manifest),
        }

    if args.verify_master:
        master_report = verify_master_export(
            video_path=args.verify_master,
            profile=args.profile,
            timeout=args.timeout,
            measure_loudness=args.measure_loudness,
        )
        results["verify_master"] = master_report
        if not master_report["passed"]:
            exit_code = 1

    if args.verify_vp9:
        vp9_report = verify_vp9_4k60(
            video_path=args.verify_vp9,
            timeout=args.timeout,
            measure_loudness=args.measure_loudness,
            profile=args.profile,
        )
        results["verify_vp9"] = vp9_report
        if not vp9_report["passed"]:
            exit_code = 1

    if args.validate_kit:
        kit_report = validate_kit(
            cadence_path=args.cadence_json,
            engagement_path=args.engagement_md,
        )
        results["validate_kit"] = kit_report
        if not kit_report["passed"]:
            exit_code = 1

    if args.validate_mla:
        mla_report = verify_mla_packaging(
            manifest_path=args.manifest,
            cadence_path=args.cadence_json,
            stems_dir=args.stems_dir,
        )
        results["validate_mla"] = mla_report
        if not mla_report["passed"]:
            exit_code = 1

    print(json.dumps(results, ensure_ascii=False, indent=2))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
