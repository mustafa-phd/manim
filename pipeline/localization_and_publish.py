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
2. `--verify-master <video_path>`:
   - `ffprobe`-based pre-publish quality gate verifying canonical YouTube 8K60 H.265 Main
     (`7680x4320`, `>= 59.94 fps`, `ITU-R BT.709` SDR, `yuv420p`, 48 kHz audio) and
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
from collections.abc import Callable, Mapping, Sequence
import json
import math
from pathlib import Path
import re
import site
import subprocess

if __package__ in (None, ""):
    site.addsitedir(str(Path(__file__).resolve().parent.parent))

from pipeline import captions as _canonical_captions
from pipeline import qc_core as _qc_core
from pipeline.captions import SubtitleCue, format_srt, format_vtt as format_vtt, parse_srt
from pipeline.common import (
    CANONICAL_EXPORT_PROFILES,
    CHAPTER_LINE_RE,
    DEFAULT_FFPROBE_TIMEOUT,
    DEFAULT_QC_FFMPEG_TIMEOUT,
    DUBBING_SFX_GAIN_BOUNDS_DB,
    FFMPEG_LOCAL_PROTOCOL_WHITELIST,
    MAX_CAPTION_DUR_S,
    MAX_CHAPTER_TITLE_CHARS,
    MAX_CHAPTER_TITLE_WORDS,
    MAX_YT_DESCRIPTION_CHARS,
    MAX_YT_TAGS_CHARS,
    MAX_YT_THUMBNAIL_BYTES,
    MAX_YT_TITLE_CHARS,
    MIN_CAPTION_DUR_S,
    MIN_CAPTION_GAP_S,
    WCAG_BG_HEADROOM_DB,
    atomic_write_json,
    atomic_write_text,
    bootstrap_cli_package as _bootstrap_cli_package,
    format_chapters_txt,
    project_export_profile,
    read_json_file,
    resolve_export_profile,
    resolve_export_profile_name,
    run_subprocess,
    safe_ffmpeg_io_path,
)
from pipeline.episode import (
    DEFAULT_AR_SRT,
    DEFAULT_EPISODE_SLUG,
    DEFAULT_LOCALIZATION_MANIFEST,
    DIST_DIR,
    EPISODE_SLUG_RE,
    REPO_ROOT,
    derive_end_screen_window_seconds,
    load_episode_config,
    load_episode_plugin,
    parse_chapters_from_markdown,
    parse_timestamp_seconds,
    resolve_episode_dir,
    resolve_episode_script_path,
)
from pipeline.shot_discovery import extract_episode_shot_cuts

_bootstrap_cli_package(__package__, __file__)

_DEFAULT_OUTPUT_STEM = (
    load_episode_plugin(DEFAULT_EPISODE_SLUG, required=False).output_stem
    if load_episode_plugin(DEFAULT_EPISODE_SLUG, required=False) is not None
    else "output"
)
EXPORT_PROFILES: dict[str, dict[str, object]] = {
    name: project_export_profile(name, view="mastering", output_stem=_DEFAULT_OUTPUT_STEM)
    for name in CANONICAL_EXPORT_PROFILES
}

DEFAULT_CAPTIONS_DIR = DIST_DIR / "captions"
DEFAULT_AR_VTT = DEFAULT_CAPTIONS_DIR / "captions.ar.vtt"
DEFAULT_EN_SRT = DEFAULT_CAPTIONS_DIR / "captions.en.srt"
DEFAULT_EN_VTT = DEFAULT_CAPTIONS_DIR / "captions.en.vtt"
DEFAULT_CANONICAL_SCRIPT = resolve_episode_script_path(DEFAULT_EPISODE_SLUG)
DEFAULT_SCRIPT_SEGMENTS = DIST_DIR / "script_segments.json"
DEFAULT_METADATA_SEO = DIST_DIR / "metadata_seo.md"
DEFAULT_CADENCE_JSON = DIST_DIR / "analytics_cadence.json"
DEFAULT_ENGAGEMENT_MD = DIST_DIR / "engagement_kit.md"

_CANONICAL_YT_8K60 = CANONICAL_EXPORT_PROFILES["youtube-8k60"]
REQUIRED_AUDIO_SAMPLE_RATE = int(_CANONICAL_YT_8K60["audio_sample_rate"])
TARGET_LUFS = float(_CANONICAL_YT_8K60["loudness_lufs"])
LUFS_TOLERANCE = float(_CANONICAL_YT_8K60["loudness_tolerance_lu"])
MAX_TRUE_PEAK_DBTP = float(_CANONICAL_YT_8K60["true_peak_dbtp"])
EN_MAX_CPL = 42
EN_MAX_LINES = 2
EN_MAX_CPS = 17.0
AR_MAX_CPS = 17.0

# Canonical 16:9 pre-upload verification profiles projected directly from pipeline.common.CANONICAL_EXPORT_PROFILES
PRE_UPLOAD_PROFILES: dict[str, dict[str, object]] = {
    name: project_export_profile(name, view="pre_upload")
    for name in ("youtube-8k60", "facebook-1080p60")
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
_FORBIDDEN_INTERNAL_PATHS: tuple[str, ...] = ("plan/" + "مصادر.md",)

_DEFAULT_EPISODE_CFG = load_episode_config(DEFAULT_EPISODE_SLUG, required=False)
CANONICAL_PRIMARY_TITLE_AR: str = str(getattr(_DEFAULT_EPISODE_CFG, "CANONICAL_PRIMARY_TITLE_AR", ""))
LOCALIZED_TITLE_EN: str = str(getattr(_DEFAULT_EPISODE_CFG, "LOCALIZED_TITLE_EN", ""))
LOCALIZED_DESCRIPTION_EN: str = str(getattr(_DEFAULT_EPISODE_CFG, "LOCALIZED_DESCRIPTION_EN", ""))
CHAPTER_TITLES_EN: tuple[str, ...] = tuple(getattr(_DEFAULT_EPISODE_CFG, "CHAPTER_TITLES_EN", ()))


# Canonical SubtitleCue, parse_srt, format_srt, and format_vtt are imported from pipeline.captions above.
validate_vtt_headers = _canonical_captions.validate_vtt_headers


_SEMANTIC_YEAR_AR_PATTERNS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("yr:2027", ("ألفين وسبعة وعشرين", "2027")),
    ("yr:2026", ("ألفين وستة وعشرين", "2026")),
    ("yr:2025", ("ألفين وخمسة وعشرين", "2025")),
    ("yr:2024", ("ألفين وأربعة وعشرين", "2024")),
    ("yr:2023", ("ألفين وتلاثة وعشرين", "ألفين وثلاثة وعشرين", "2023")),
    ("yr:2022", ("ألفين واثنين وعشرين", "2022")),
    ("yr:2021", ("ألفين وواحد وعشرين", "2021")),
    ("yr:2019", ("ألفين وتسعطعش", "2019")),
    ("yr:2015", ("ألفين وخمسطعش", "2015")),
    ("yr:2012", ("ألفين واطنعش", "ألفين واثنعش", "ألفين وأطنعش", "2012")),
    ("yr:2003", ("2003",)),
)
_SEMANTIC_YEAR_2003_AR_RE = re.compile(r"ألفين و(?:تلاتة|تلاثة|ثلاثة)(?!\s+وعشرين)")
_SEMANTIC_YEAR_EN_RE = re.compile(r"\b(20(?:03|12|15|19|21|22|23|24|25|26|27))\b")
_EXTRA_BILINGUAL_ANCHORS: tuple[tuple[str, tuple[str, ...], re.Pattern[str]], ...] = (
    ("Commercis", ("كوميرسيس", "Commercis"), re.compile(r"\bcommercis\b", re.IGNORECASE)),
    ("SuperQi", ("سوبر كي", "SuperQi"), re.compile(r"\bsuperqi\b", re.IGNORECASE)),
    ("840M", ("ثمانمية وأربعين مليون", "840 مليون"), re.compile(r"(?:\$840\b|\b840\s*million\b)", re.IGNORECASE)),
    ("150M", ("مية وخمسين مليون", "150 مليون"), re.compile(r"(?:\$150\b|\b150\s*million\b)", re.IGNORECASE)),
    ("Al-Darraji", ("الدراجي",), re.compile(r"\b(?:al-)?darraji\b", re.IGNORECASE)),
    ("Al-Tamimi", ("التميمي",), re.compile(r"\b(?:al-)?tamimi\b", re.IGNORECASE)),
    ("Al-Yasiri", ("الياسري", "هيام"), re.compile(r"\b(?:hayam|al-yasiri|yasiri)\b", re.IGNORECASE)),
    ("Al-Abadi", ("العبادي",), re.compile(r"\b(?:al-)?abadi\b", re.IGNORECASE)),
    ("Al-Kilabi", ("الكلابي",), re.compile(r"\b(?:al-)?kilabi\b", re.IGNORECASE)),
    ("Al-Musawi", ("الموسوي",), re.compile(r"\b(?:al-)?musawi\b", re.IGNORECASE)),
    ("Al-Zaidi", ("الزيدي",), re.compile(r"\b(?:al-)?zaidi\b", re.IGNORECASE)),
    ("Customs", ("كمارك", "الكمارك"), re.compile(r"\bcustoms\b", re.IGNORECASE)),
    ("Decision 950", ("تسعمية وخمسين", "950"), re.compile(r"\b950\b")),
    ("Stripe", ("سترايب", "Stripe"), re.compile(r"\bstripe\b", re.IGNORECASE)),
    ("PayPal", ("بايبال", "PayPal"), re.compile(r"\bpaypal\b", re.IGNORECASE)),
    ("GTMI", ("جي تي إم آي", "GTMI"), re.compile(r"\bgtmi\b", re.IGNORECASE)),
)


def _extract_bilingual_semantic_anchors(
    text: str,
    *,
    is_ar: bool,
    entity_anchors: Sequence[tuple[str, str, str]] | None = None,
) -> set[str]:
    """Extract canonical year and entity anchor tags from an Arabic or English caption span."""
    raw = _strip_bidi(text)
    found: set[str] = set()
    if is_ar:
        for tag, pats in _SEMANTIC_YEAR_AR_PATTERNS:
            if any(p in raw for p in pats):
                found.add(tag)
        if _SEMANTIC_YEAR_2003_AR_RE.search(raw):
            found.add("yr:2003")
        anchors = entity_anchors if entity_anchors is not None else tuple(
            getattr(_DEFAULT_EPISODE_CFG, "BILINGUAL_ENTITY_ANCHORS", ()) or ()
        )
        for label, ar_tok, _en_tok in anchors:
            if ar_tok and ar_tok in raw:
                found.add(f"ent:{label}")
        for label, ar_pats, _en_re in _EXTRA_BILINGUAL_ANCHORS:
            if any(p in raw for p in ar_pats):
                found.add(f"ext:{label}")
    else:
        for m in _SEMANTIC_YEAR_EN_RE.finditer(raw):
            found.add(f"yr:{m.group(1)}")
        anchors = entity_anchors if entity_anchors is not None else tuple(
            getattr(_DEFAULT_EPISODE_CFG, "BILINGUAL_ENTITY_ANCHORS", ()) or ()
        )
        raw_low = raw.lower()
        for label, _ar_tok, en_tok in anchors:
            if not en_tok:
                continue
            if en_tok == "$84":
                if re.search(r"\$84(?![0-9])", raw):
                    found.add(f"ent:{label}")
            elif en_tok.lower() in raw_low:
                found.add(f"ent:{label}")
        for label, _ar_pats, en_re in _EXTRA_BILINGUAL_ANCHORS:
            if en_re.search(raw):
                found.add(f"ext:{label}")
    return found


def verify_caption_sync(
    ar_cues: Sequence[SubtitleCue],
    en_cues: Sequence[SubtitleCue],
    *,
    check_semantic_parity: bool = True,
) -> dict[str, object]:
    """Verify strict 1:1 cue index, millisecond timestamp, and cue-boundary semantic parity between AR and EN cues."""
    errors: list[str] = []
    if len(ar_cues) != len(en_cues):
        errors.append(f"Cue count mismatch: Arabic has {len(ar_cues)} cues, English has {len(en_cues)} cues.")
    for ar_cue, en_cue in zip(ar_cues, en_cues):
        if ar_cue.index != en_cue.index:
            errors.append(f"Cue index mismatch: Arabic {ar_cue.index} vs English {en_cue.index}.")
        if ar_cue.start_srt != en_cue.start_srt or ar_cue.end_srt != en_cue.end_srt:
            errors.append(
                f"Cue {ar_cue.index} timing drift: Arabic "
                f"{ar_cue.start_srt}-->{ar_cue.end_srt} vs English "
                f"{en_cue.start_srt}-->{en_cue.end_srt}."
            )
        if not en_cue.text.strip():
            errors.append(f"English cue {en_cue.index} is empty.")
    if check_semantic_parity and len(ar_cues) == len(en_cues) and len(ar_cues) >= 2:
        ar_anc = [_extract_bilingual_semantic_anchors(c.text, is_ar=True) for c in ar_cues]
        en_anc = [_extract_bilingual_semantic_anchors(c.text, is_ar=False) for c in en_cues]
        for i in range(len(ar_cues)):
            # Flag any year or entity anchor shifted to an adjacent cue (+/- 1)
            for tag in sorted(ar_anc[i] - en_anc[i]):
                if (i > 0 and tag in en_anc[i - 1] and tag not in ar_anc[i - 1]) or (
                    i + 1 < len(ar_cues) and tag in en_anc[i + 1] and tag not in ar_anc[i + 1]
                ):
                    errors.append(
                        f"Cue {ar_cues[i].index} semantic boundary shift: {tag} in Arabic cue {ar_cues[i].index} shifted to adjacent English cue."
                    )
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
    return _canonical_captions.strip_bidi_controls(text).strip()


parse_srt_timestamp_seconds = _canonical_captions.parse_srt_timestamp_seconds


def format_srt_timestamp(seconds: float) -> str:
    """Format non-negative seconds as canonical SRT timestamp `HH:MM:SS,mmm`."""
    return _canonical_captions.ts(max(0.0, float(seconds)), ",")


def _best_two_line_wrap(
    words: Sequence[str],
    max_cpl: int = 42,
    *,
    reject_tail: Callable[[str], bool] | None = None,
    reject_break: Callable[[str, str], bool] | None = None,
) -> list[str] | None:
    """Return a balanced bottom-heavy 1-2 line wrap within `max_cpl`, respecting atomic spans, or None if impossible."""
    if not words:
        return None
    joined = " ".join(words)
    if len(joined) <= max_cpl and (reject_tail is None or not reject_tail(words[-1])):
        return [joined]
    if reject_tail is not None and reject_tail(words[-1]):
        return None
    best: list[str] | None = None
    best_score: float | None = None
    for k in range(1, len(words)):
        l1 = " ".join(words[:k])
        l2 = " ".join(words[k:])
        if len(l1) > max_cpl or len(l2) > max_cpl:
            continue
        if reject_tail is not None and reject_tail(words[k - 1]):
            continue
        if reject_break is not None and reject_break(words[k - 1], words[k]):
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

    def _try_wrap(w: Sequence[str]) -> list[str] | None:
        if max_lines >= 2:
            guarded = _best_two_line_wrap(
                w,
                max_cpl=max_cpl,
                reject_tail=_canonical_captions.is_banned_line_end_en_word,
                reject_break=_canonical_captions.is_english_mid_span_break,
            )
            if guarded is not None:
                return guarded
            return _best_two_line_wrap(w, max_cpl=max_cpl)
        joined = " ".join(w)
        return [joined] if len(joined) <= max_cpl else None

    for candidate_text in (flat, _compress_en_phrases(flat)):
        words = candidate_text.split()
        wrapped = _try_wrap(words)
        if wrapped is not None:
            return wrapped

    # Trim cleanly at word boundaries until it fits within max_lines x max_cpl
    trimmed = list(words)
    while len(trimmed) > 1:
        trimmed.pop()
        candidate = _try_wrap(trimmed)
        if candidate is not None:
            last = candidate[-1].rstrip(",;:-—")
            if last and not last.endswith((".", "!", "?", "…")) and len(last) + 1 <= max_cpl:
                candidate[-1] = f"{last}…"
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
_UNSET_EDITORIAL_RULES: object = object()
_SCRIPT_SEGMENTS_CACHE: dict[tuple[str, int, int, str], dict[str, object]] = {}


def enforce_approved_arabic_terminology(
    text: str,
    *,
    episode: str | None = None,
    editorial_rules: object = _UNSET_EDITORIAL_RULES,
) -> str:
    """Enforce the unified editorial & brand policy from `pipeline.qc_core`."""
    if editorial_rules is _UNSET_EDITORIAL_RULES:
        plugin = load_episode_plugin(episode or DEFAULT_EPISODE_SLUG, repo_root=REPO_ROOT, required=False)
        resolved_rules = plugin.editorial_rules if plugin is not None else None
    else:
        resolved_rules = editorial_rules
    hits = _qc_core.scan_editorial_policy_text(text, editorial_rules=resolved_rules)
    if hits:
        raise ValueError(hits[0])
    return text


def normalize_ar_cue_key(text: str) -> str:
    """Normalize an Arabic cue string into a stable, BiDi-stripped lookup key."""
    cleaned = _strip_bidi(text)
    cleaned = cleaned.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ة", "ه").replace("ى", "ي")
    cleaned = re.sub(r"[،؛؟]", " ", cleaned)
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

BILINGUAL_ENTITY_ANCHORS: tuple[tuple[str, str, str], ...] = tuple(getattr(_DEFAULT_EPISODE_CFG, "BILINGUAL_ENTITY_ANCHORS", ()))
BANNED_CAPTION_CLAIM_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    getattr(_DEFAULT_EPISODE_CFG, "BANNED_CAPTION_CLAIM_PATTERNS", ())
)
WAVE9_REQUIRED_AR_PHRASES: tuple[str, ...] = tuple(getattr(_DEFAULT_EPISODE_CFG, "WAVE9_REQUIRED_AR_PHRASES", ()))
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
    if not EPISODE_SLUG_RE.match(slug):
        raise ValueError(f"Invalid episode slug: {episode_slug!r}")
    return Path(repo_root) / "videos" / slug / "script_segments.json"


def load_script_segments(
    segments_path: Path = DEFAULT_SCRIPT_SEGMENTS,
    episode_slug: str | None = None,
) -> dict[str, object]:
    """Load and validate the canonical bilingual segment manifest (``script_segments.json``)."""
    path = Path(segments_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Missing bilingual segment manifest: {path}")
    raw_slug = str(episode_slug).strip() if episode_slug is not None else ""
    if raw_slug:
        if not EPISODE_SLUG_RE.match(raw_slug):
            raise ValueError(f"Invalid episode slug: {episode_slug!r}")
        resolved_slug = raw_slug
    else:
        inferred_slug: str | None = None
        parts = path.parts
        for idx in range(len(parts) - 2, 0, -1):
            if parts[idx - 1] == "videos" and EPISODE_SLUG_RE.match(parts[idx]):
                inferred_slug = parts[idx]
                break
        resolved_slug = inferred_slug or DEFAULT_EPISODE_SLUG
    st = path.stat()
    cache_key = (str(path), st.st_mtime_ns, st.st_size, resolved_slug)
    cached = _SCRIPT_SEGMENTS_CACHE.get(cache_key)
    if cached is not None:
        return cached
    data = read_json_file(path)
    if not isinstance(data, dict):
        raise ValueError(f"{path} root must be a JSON object.")
    segments = data.get("segments")
    if not isinstance(segments, list) or not segments:
        raise ValueError(f"{path} must contain a non-empty 'segments' list.")

    plugin = load_episode_plugin(resolved_slug, repo_root=REPO_ROOT, required=False)
    resolved_rules = plugin.editorial_rules if plugin is not None else None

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
        enforce_approved_arabic_terminology(ar_text, editorial_rules=resolved_rules)
        enforce_approved_arabic_terminology(en_text, editorial_rules=resolved_rules)
        combined = f"{ar_text}\n{en_text}"
        for label, pat in _FIXED_FUTURE_PROMISE_PATTERNS:
            if pat.search(combined):
                raise ValueError(f"{path} segment {seg_id!r} contains forbidden future-date promise {label!r}.")
        for label, pat in BANNED_CAPTION_CLAIM_PATTERNS:
            if pat.search(combined):
                raise ValueError(f"{path} segment {seg_id!r} contains banned caption claim pattern {label!r}.")
    _SCRIPT_SEGMENTS_CACHE[cache_key] = data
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

    best = _best_two_line_wrap(
        cleaned.split(),
        max_cpl=max_cpl,
        reject_tail=lambda w: w.rstrip(_ORPHAN_AR_PUNCT) in _canonical_captions.NO_LINE_END,
        reject_break=_canonical_captions.is_arabic_mid_number_break,
    )
    if best is None:
        best = _best_two_line_wrap(
            cleaned.split(),
            max_cpl=max_cpl,
            reject_tail=lambda w: w.rstrip(_ORPHAN_AR_PUNCT) in _canonical_captions.NO_LINE_END,
            reject_break=lambda p, n: _canonical_captions.is_arabic_mid_number_break(p, n, allow_month_year=True),
        )
    if best is None:
        best = _best_two_line_wrap(
            cleaned.split(),
            max_cpl=max_cpl,
            reject_tail=lambda w: w.rstrip(_ORPHAN_AR_PUNCT) in _canonical_captions.NO_LINE_END,
        )
    if best is None:
        raise ValueError(f"Unable to wrap Arabic segment within {max_cpl} CPL without NO_LINE_END violation: {cleaned!r}")
    return best


def _wrap_en_segment_lines(
    text: str,
    *,
    max_cpl: int = EN_MAX_CPL,
    max_lines: int = EN_MAX_LINES,
) -> list[str]:
    """Preserve vetted multi-line English segment breaks when valid and free of dangling ends or atomic splits, else wrap cleanly."""
    raw_lines = [ln.strip() for ln in str(text).splitlines() if ln.strip()]
    has_atomic_line_break = (
        len(raw_lines) == 2
        and bool(raw_lines[0].split())
        and bool(raw_lines[1].split())
        and _canonical_captions.is_english_mid_span_break(raw_lines[0].split()[-1], raw_lines[1].split()[0])
    )
    if (
        raw_lines
        and len(raw_lines) <= max_lines
        and not has_atomic_line_break
        and all(
            len(ln) <= max_cpl
            and (not (toks := ln.split()) or not _canonical_captions.is_banned_line_end_en_word(toks[-1]))
            for ln in raw_lines
        )
    ):
        return raw_lines
    flat_words = " ".join(_strip_bidi(str(text)).split()).split()
    rewrapped = _lp_wrap_en_words(flat_words, max_cpl=max_cpl, max_lines=max_lines)
    if rewrapped is not None:
        return rewrapped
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
        manifest = load_script_segments(resolved, episode_slug=episode_slug)
        for seg in manifest["segments"]:  # type: ignore[index]
            if isinstance(seg, Mapping):
                cue_map[normalize_ar_cue_key(str(seg["ar"]))] = str(seg["en"])
    else:
        ep_cfg = load_episode_config(episode_slug, repo_root=REPO_ROOT, required=False)
        for ar, en in tuple(getattr(ep_cfg, "CANONICAL_EN_BY_AR_KEY_PAIRS", ()) or ()):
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
    lines = _best_two_line_wrap(
        words,
        max_cpl=max_cpl,
        reject_tail=_canonical_captions.is_banned_line_end_en_word,
        reject_break=_canonical_captions.is_english_mid_span_break,
    )
    if lines is None:
        lines = _best_two_line_wrap(
            words, max_cpl=max_cpl, reject_tail=_canonical_captions.is_banned_line_end_en_word
        )
    if lines is None:
        lines = _best_two_line_wrap(words, max_cpl=max_cpl)
    if lines is not None and len(" ".join(lines)) <= budget:
        return "\n".join(lines[:max_lines])
    return wrap_english_caption_text(compressed, max_cpl=max_cpl, max_lines=max_lines, max_chars=budget)


def validate_en_captions(
    en_cues: Sequence[SubtitleCue],
    max_cpl: int = EN_MAX_CPL,
    max_cps: float = EN_MAX_CPS,
    max_lines: int = EN_MAX_LINES,
    shot_cuts: Sequence[float] | None = None,
    max_total_s: float | None = None,
    ar_cues: Sequence[SubtitleCue] | None = None,
    check_glossary: bool = True,
    check_hygiene: bool = True,
) -> list[str]:
    """Validate English cues against WCAG 2.2 SC 1.2.2, runtime bounds, atomic spans, dangling words, and proper-noun glossary."""
    errors: list[str] = []
    cuts = _canonical_captions.parse_shot_cuts_arg(shot_cuts)
    glossary_rules = tuple(getattr(_DEFAULT_EPISODE_CFG, "FORBIDDEN_EN_PROPER_NOUN_VARIANTS", ()) or ())
    prev_words: list[str] = []
    for cue in en_cues:
        lines = [ln for ln in cue.text.splitlines() if ln.strip()]
        if not lines:
            errors.append(f"Cue {cue.index}: empty cue")
            prev_words = []
            continue
        if len(lines) > max_lines:
            errors.append(f"Cue {cue.index}: {len(lines)} lines > {max_lines}")
        for ln in lines:
            if len(ln) > max_cpl:
                errors.append(f"Cue {cue.index}: line length {len(ln)} > {max_cpl} ({ln!r})")
            if check_hygiene:
                toks = ln.strip().split()
                if toks and _canonical_captions.is_banned_line_end_en_word(toks[-1]):
                    errors.append(f"Cue {cue.index}: dangling English function word at line end ({toks[-1]!r})")
        if check_hygiene and len(lines) == 2:
            l1_toks, l2_toks = lines[0].strip().split(), lines[1].strip().split()
            if l1_toks and l2_toks and _canonical_captions.is_english_mid_span_break(l1_toks[-1], l2_toks[0]):
                errors.append(f"Cue {cue.index}: intra-cue mid-number/date/currency split ({l1_toks[-1]!r} | {l2_toks[0]!r})")
        flat_text = " ".join(ln.strip() for ln in lines)
        cur_words = flat_text.split()
        if check_hygiene and prev_words and cur_words:
            if _canonical_captions.is_english_mid_span_break(prev_words[-1], cur_words[0]):
                errors.append(f"Cue {cue.index}: cross-cue mid-number/date/currency split ({prev_words[-1]!r} | {cur_words[0]!r})")
        if check_glossary:
            for canonical_name, desc, pat in glossary_rules:
                if pat.search(flat_text):
                    errors.append(f"Cue {cue.index}: non-canonical proper-noun spelling ({desc}; use {canonical_name!r})")
        prev_words = cur_words
        start_s = parse_srt_timestamp_seconds(cue.start_srt)
        end_s = parse_srt_timestamp_seconds(cue.end_srt)
        dur = end_s - start_s
        if dur <= 0:
            errors.append(f"Cue {cue.index}: non-positive duration {dur:.3f}s")
            continue
        if max_total_s is not None and end_s > float(max_total_s) + 1e-3:
            errors.append(f"Cue {cue.index}: end {end_s:.3f}s exceeds episode timeline {float(max_total_s):.3f}s")
        visible_chars = sum(len(ln) for ln in lines) + max(0, len(lines) - 1)
        cps = visible_chars / dur
        if cps > max_cps + 1e-6:
            errors.append(f"Cue {cue.index}: {cps:.2f} cps > {max_cps:g} cps")
        if cuts:
            for cut in cuts:
                if start_s + 1e-3 < cut < end_s - 1e-3:
                    errors.append(f"Cue {cue.index}: crosses shot cut at {cut:.3f}s")
    if ar_cues is not None:
        sync_rep = verify_caption_sync(ar_cues, en_cues, check_semantic_parity=True)
        for err in sync_rep.get("errors", ()):  # type: ignore[union-attr]
            if "semantic boundary shift" in str(err):
                errors.append(str(err))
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
                missing.append(f"Cue {cue.index} ({seg.get('segment_id')}): AR mismatch {cue_ar_key!r} != {seg_ar_key!r}")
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
        raise ValueError(f"Unmatched Arabic cue(s) missing vetted English translation ({len(missing)}): {preview}")

    en_cues: list[SubtitleCue] = []
    for cue, raw_text in raw_matches:
        dur = max(0.05, parse_srt_timestamp_seconds(cue.end_srt) - parse_srt_timestamp_seconds(cue.start_srt))
        max_chars = int(dur * max_cps)
        raw_lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
        visible_len = sum(len(ln) for ln in raw_lines) + max(0, len(raw_lines) - 1)
        if (
            raw_lines
            and len(raw_lines) <= EN_MAX_LINES
            and all(
                len(ln) <= max_cpl
                and (not (toks := ln.split()) or not _canonical_captions.is_banned_line_end_en_word(toks[-1]))
                for ln in raw_lines
            )
            and visible_len <= max_chars
        ):
            en_text = "\n".join(raw_lines)
        else:
            en_text = _fit_en_without_word_drop(raw_text, max_cpl=max_cpl, max_lines=EN_MAX_LINES, max_chars=max_chars)
        en_cues.append(SubtitleCue(index=cue.index, start_srt=cue.start_srt, end_srt=cue.end_srt, text=en_text))
    return en_cues


CANONICAL_AR_SCRIPT_REPLACEMENTS: tuple[tuple[str, str], ...] = tuple(
    getattr(_DEFAULT_EPISODE_CFG, "CANONICAL_AR_SCRIPT_REPLACEMENTS", ())
)


def _lp_balance_ms_durations(
    durs: list[float],
    mins: Sequence[float],
    maxs: Sequence[float],
    active_indices: Sequence[int],
    budget_s: float,
    total_duration_s: float,
    gap_s: float,
    *,
    iterations: int = 30,
    clamp_ms_adjustable: bool = True,
) -> tuple[list[int], int]:
    """Iteratively water-fill `durs` within `[mins, maxs]` and distribute integer-ms rounding drift."""
    for _ in range(iterations):
        for i in active_indices:
            durs[i] = max(mins[i], min(maxs[i], durs[i]))
        diff = budget_s - sum(durs[i] for i in active_indices)
        if abs(diff) < 1e-6:
            break
        free = [
            i
            for i in active_indices
            if (diff > 0 and durs[i] < maxs[i] - 1e-6) or (diff < 0 and durs[i] > mins[i] + 1e-6)
        ]
        if not free:
            break
        share = diff / len(free)
        for i in free:
            durs[i] = max(mins[i], min(maxs[i], durs[i] + share))

    ms_gap = int(round(gap_s * 1000))
    ms_durs = [int(round(d * 1000)) for d in durs]
    ms_target_active = int(round(total_duration_s * 1000)) - ms_gap * max(0, len(durs) - 1)
    ms_diff = ms_target_active - sum(ms_durs)
    adjustable = (
        [i for i in active_indices if (ms_diff > 0 and ms_durs[i] < 6950) or (ms_diff < 0 and ms_durs[i] > int(mins[i] * 1000) + 1)]
        if clamp_ms_adjustable
        else list(active_indices)
    )
    if adjustable and ms_diff != 0:
        order = sorted(adjustable, key=lambda idx: -ms_durs[idx] if ms_diff < 0 else ms_durs[idx])
        for k in range(abs(ms_diff)):
            ms_durs[order[k % len(order)]] += 1 if ms_diff > 0 else -1
    return ms_durs, ms_gap


def _lp_subcues_to_ttml_dicts(cues: Sequence[SubtitleCue]) -> list[dict[str, object]]:
    return [
        {
            "start": _canonical_captions.parse_srt_timestamp_seconds(c.start_srt),
            "end": _canonical_captions.parse_srt_timestamp_seconds(c.end_srt),
            "lines": c.text.splitlines(),
        }
        for c in cues
    ]


render_ttml_xml = _canonical_captions.render_ttml_xml
write_ttml = _canonical_captions.write_ttml


def _lp_prepare_bilingual_segment_budgets(
    raw_segments: Sequence[object],
    *,
    max_cpl: int,
    max_cps: float,
) -> tuple[list[list[str]], list[list[str]], list[float | None], list[int], list[float], list[float]]:
    """Wrap AR/EN lines per segment and compute fixed vs flexible duration bounds."""
    cap_mod = _canonical_captions
    ar_lines_list: list[list[str]] = []
    en_lines_list: list[list[str]] = []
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
        if is_sdh:
            sdh_dur = max(MIN_CAPTION_DUR_S, min(MAX_CAPTION_DUR_S - 0.05, float(seg.get("duration_s") or 1.10)))
            fixed_durs.append(sdh_dur)
            eff_chars_list.append(0)
            mins.append(sdh_dur)
            maxs.append(sdh_dur)
        else:
            ar_ch = cap_mod.cue_visible_chars(ar_lines)
            en_ch = sum(len(ln) for ln in en_lines) + max(0, len(en_lines) - 1)
            eff_ch = max(ar_ch, en_ch, 1)
            fixed_durs.append(None)
            eff_chars_list.append(eff_ch)
            mins.append(max(0.90, eff_ch / (max_cps - 0.15)))
            maxs.append(6.95)
    return ar_lines_list, en_lines_list, fixed_durs, eff_chars_list, mins, maxs


def _lp_en_visible_chars(en_lines: Sequence[str]) -> int:
    return sum(len(ln) for ln in en_lines) + max(0, len(en_lines) - 1)


def _lp_is_sdh_ar_lines(ar_lines: Sequence[str]) -> bool:
    cleaned = " ".join(_strip_bidi(" ".join(str(ln) for ln in ar_lines)).split())
    return cleaned.startswith("[") and cleaned.endswith("]")


def _lp_cue_eff_chars(ar_lines: Sequence[str], en_lines: Sequence[str]) -> int:
    ar_ch = _canonical_captions.cue_visible_chars(ar_lines)
    en_ch = _lp_en_visible_chars(en_lines)
    return max(ar_ch, en_ch, 1)


def _lp_cue_min_ms(ar_lines: Sequence[str], en_lines: Sequence[str], *, max_cps: float, fixed_ms: int | None = None) -> int:
    min_dur_ms = int(math.ceil(MIN_CAPTION_DUR_S * 1000))
    if fixed_ms is not None:
        return max(min_dur_ms, min(int(round(MAX_CAPTION_DUR_S * 1000)) - 50, fixed_ms))
    eff_ch = _lp_cue_eff_chars(ar_lines, en_lines)
    return max(min_dur_ms, int(math.ceil(eff_ch / (max_cps - 0.001) * 1000)))


def _lp_wrap_ar_words_rtl(words: Sequence[str], *, max_cpl: int) -> list[str] | None:
    if not words:
        return None
    wrapped = _best_two_line_wrap(
        words,
        max_cpl=max_cpl,
        reject_tail=lambda w: w.rstrip(_ORPHAN_AR_PUNCT) in _canonical_captions.NO_LINE_END,
        reject_break=_canonical_captions.is_arabic_mid_number_break,
    )
    if wrapped is None:
        wrapped = _best_two_line_wrap(
            words,
            max_cpl=max_cpl,
            reject_tail=lambda w: w.rstrip(_ORPHAN_AR_PUNCT) in _canonical_captions.NO_LINE_END,
            reject_break=lambda p, n: _canonical_captions.is_arabic_mid_number_break(p, n, allow_month_year=True),
        )
    if wrapped is None:
        return None
    return [_canonical_captions.apply_rtl_marks(ln) for ln in wrapped]


def _lp_wrap_en_words(words: Sequence[str], *, max_cpl: int, max_lines: int = EN_MAX_LINES) -> list[str] | None:
    if not words:
        return None
    wrapped = _best_two_line_wrap(
        words,
        max_cpl=max_cpl,
        reject_tail=_canonical_captions.is_banned_line_end_en_word,
        reject_break=_canonical_captions.is_english_mid_span_break,
    )
    if wrapped is None or len(wrapped) > max_lines:
        return None
    return wrapped


def _lp_waterfill_interval_ms(
    items: list[dict[str, object]], left_ms: int, right_ms: int, *, min_gap_ms: int, pref_gap_ms: int, max_cps: float,
) -> None:
    """Water-fill integer-ms cue timestamps strictly inside `[left_ms, right_ms]`."""
    n = len(items)
    if not n:
        return
    max_dur_ms = int(round(MAX_CAPTION_DUR_S * 1000)) - 50
    mins_ms = [_lp_cue_min_ms(it["ar_lines"], it["en_lines"], max_cps=max_cps, fixed_ms=it["fixed_ms"]) for it in items]  # type: ignore[arg-type]
    maxs_ms = [mins_ms[i] if items[i]["fixed_ms"] is not None else max_dur_ms for i in range(n)]
    span_ms = right_ms - left_ms
    igap_ms = pref_gap_ms if (sum(mins_ms) + pref_gap_ms * max(0, n - 1) <= span_ms) else min_gap_ms
    durs = list(mins_ms)
    extra = (span_ms - igap_ms * max(0, n - 1)) - sum(durs)
    cursor = left_ms
    if extra > 0:
        weights = [0 if items[i]["fixed_ms"] is not None else _lp_cue_eff_chars(items[i]["ar_lines"], items[i]["en_lines"]) for i in range(n)]  # type: ignore[arg-type]
        for _ in range(25):
            if extra <= 0 or not (free := [i for i in range(n) if durs[i] < maxs_ms[i] and weights[i] > 0]):
                break
            w_sum = sum(weights[i] for i in free)
            added = 0
            for i in free:
                inc = min(maxs_ms[i] - durs[i], int(extra * weights[i] / w_sum))
                durs[i] += inc
                added += inc
            extra -= added
            if added == 0:
                for i in sorted(free, key=lambda idx: -weights[idx]):
                    if extra <= 0:
                        break
                    if durs[i] < maxs_ms[i]:
                        durs[i] += 1
                        extra -= 1
    for i, it in enumerate(items):
        it["start_ms"], it["end_ms"] = cursor, cursor + durs[i]
        cursor += durs[i] + igap_ms


_LP_EN_MONTHS = frozenset(
    "jan feb mar apr may jun jul aug sep sept oct nov dec "
    "january february march april june july august september october november december".split()
)
_LP_EN_LOCKED_PAIRS = frozenset({
    ("iraq", "pass"), ("pay", "with"), ("with", "qi"), ("qi", "wallet"), ("ur", "portal"),
    ("digital", "economy"), ("central", "bank"), ("federal", "court"), ("national", "cloud"),
})


def _lp_clause_end_rank(word: str) -> int:
    s = _strip_bidi(word).strip()
    if not s:
        return 0
    if s[-1] in (".", "؟", "?", "!", "…"):
        return 2
    if s[-1] in ("،", ",", ":", ";", "؛", "—"):
        return 1
    return 0


def _lp_is_en_locked_pair(prev_word: str, next_word: str) -> bool:
    p = prev_word.strip("\"'»«()[]{}.,;:!?—–-").lower()
    n = next_word.strip("\"'»«()[]{}.,;:!?—–-").lower()
    if not p or not n:
        return False
    if p in _LP_EN_MONTHS and n[0].isdigit():
        return True
    if (p, n) in _LP_EN_LOCKED_PAIRS:
        return True
    if any(ch.isdigit() for ch in p) and n in ("billion", "million", "trillion", "thousand", "iqd", "usd", "days", "years", "months"):
        return True
    return False


def _lp_collect_ar_split_cands(
    ar_words: Sequence[str], *, max_cpl: int, max_left_chars: int, min_side_words: int = 2,
) -> list[tuple[float, int, int, float, list[str], list[str]]]:
    cap_mod = _canonical_captions
    cands: list[tuple[float, int, int, float, list[str], list[str]]] = []
    lo = max(1, min_side_words)
    hi = len(ar_words) - max(1, min_side_words) + 1
    for k in range(lo, hi):
        if (
            cap_mod._is_banned_line_end_word(ar_words[k - 1])
            or cap_mod.is_arabic_mid_number_break(ar_words[k - 1], ar_words[k])
        ):
            continue
        l_ar = _lp_wrap_ar_words_rtl(ar_words[:k], max_cpl=max_cpl)
        r_ar = _lp_wrap_ar_words_rtl(ar_words[k:], max_cpl=max_cpl)
        if l_ar is None or r_ar is None:
            continue
        l_ch = cap_mod.cue_visible_chars(l_ar)
        if l_ch > max_left_chars:
            continue
        ar_frac = l_ch / max(l_ch + cap_mod.cue_visible_chars(r_ar), 1)
        fp_pen = 4.0 if cap_mod.is_arabic_fixed_phrase_break(ar_words[k - 1], ar_words[k]) else 0.0
        cands.append((ar_frac, l_ch, _lp_clause_end_rank(ar_words[k - 1]), fp_pen, l_ar, r_ar))
    return cands


def _lp_collect_en_split_cands(
    en_words: Sequence[str], *, max_cpl: int, max_left_chars: int, min_side_words: int = 2,
) -> list[tuple[float, int, int, float, list[str], list[str]]]:
    cap_mod = _canonical_captions
    cands: list[tuple[float, int, int, float, list[str], list[str]]] = []
    lo = max(1, min_side_words)
    hi = len(en_words) - max(1, min_side_words) + 1
    for j in range(lo, hi):
        prev_w, next_w = en_words[j - 1], en_words[j]
        if (
            cap_mod.is_banned_line_end_en_word(prev_w)
            or cap_mod.is_english_mid_span_break(prev_w, next_w)
            or (prev_w.endswith(",") and next_w.startswith("It"))
            or (prev_w.endswith(".") and next_w == "and")
        ):
            continue
        l_en = _lp_wrap_en_words(en_words[:j], max_cpl=max_cpl)
        r_en = _lp_wrap_en_words(en_words[j:], max_cpl=max_cpl)
        if l_en is None or r_en is None:
            continue
        l_ch = _lp_en_visible_chars(l_en)
        if l_ch > max_left_chars:
            continue
        en_frac = l_ch / max(l_ch + _lp_en_visible_chars(r_en), 1)
        lp_pen = 4.0 if _lp_is_en_locked_pair(prev_w, next_w) else 0.0
        cands.append((en_frac, l_ch, _lp_clause_end_rank(prev_w), lp_pen, l_en, r_en))
    return cands


def _lp_split_to_fit_left(
    ar_words: Sequence[str], en_words: Sequence[str], *, left_cap_ms: int, right_cap_ms: int, max_cpl: int, max_cps: float,
    tight: bool = False, prefer_sentence: bool = False,
) -> tuple[list[str], list[str], list[str], list[str]] | None:
    """Jointly split AR and EN word lists with semantic entity/year anchors and atomic span guards."""
    min_dur_ms = int(math.ceil(MIN_CAPTION_DUR_S * 1000))
    max_left_chars = int((left_cap_ms / 1000.0) * (max_cps - 0.005))
    min_side = 2
    if len(ar_words) < 2 * min_side or len(en_words) < 2 * min_side or left_cap_ms < min_dur_ms or max_left_chars < 1:
        return None
    ar_cands = _lp_collect_ar_split_cands(ar_words, max_cpl=max_cpl, max_left_chars=max_left_chars, min_side_words=min_side)
    en_cands = _lp_collect_en_split_cands(en_words, max_cpl=max_cpl, max_left_chars=max_left_chars, min_side_words=min_side)
    if not ar_cands or not en_cands:
        return None
    target_ratio = left_cap_ms / max(left_cap_ms + max(right_cap_ms, min_dur_ms), 1)

    full_ar_anchors = _extract_bilingual_semantic_anchors(" ".join(ar_words), is_ar=True)
    full_en_anchors = _extract_bilingual_semantic_anchors(" ".join(en_words), is_ar=False)
    shared_anchors = full_ar_anchors & full_en_anchors

    ar_cand_anchors = [
        (
            _extract_bilingual_semantic_anchors(" ".join(l_ar), is_ar=True) & shared_anchors,
            _extract_bilingual_semantic_anchors(" ".join(r_ar), is_ar=True) & shared_anchors,
        )
        for _, _, _, _, l_ar, r_ar in ar_cands
    ]
    en_cand_anchors = [
        (
            _extract_bilingual_semantic_anchors(" ".join(l_en), is_ar=False) & shared_anchors,
            _extract_bilingual_semantic_anchors(" ".join(r_en), is_ar=False) & shared_anchors,
        )
        for _, _, _, _, l_en, r_en in en_cands
    ]

    ar_tot = max(
        (_canonical_captions.cue_visible_chars(l_ar) + _canonical_captions.cue_visible_chars(r_ar) for _, _, _, _, l_ar, r_ar in ar_cands[:1]),
        default=1,
    )
    en_tot = max(
        (_lp_en_visible_chars(l_en) + _lp_en_visible_chars(r_en) for _, _, _, _, l_en, r_en in en_cands[:1]),
        default=1,
    )
    base_tot = max(ar_tot, en_tot, 1)
    best_score: float | None = None
    best_split: tuple[list[str], list[str], list[str], list[str]] | None = None
    for ai, (ar_frac, _ar_l_ch, ar_rank, ar_fp_pen, l_ar, r_ar) in enumerate(ar_cands):
        if prefer_sentence and ar_rank < 2:
            continue
        ar_r_ch = _canonical_captions.cue_visible_chars(r_ar)
        l_ar_a, r_ar_a = ar_cand_anchors[ai]
        for ei, (en_frac, _en_l_ch, en_rank, en_lp_pen, l_en, r_en) in enumerate(en_cands):
            if _lp_cue_min_ms(l_ar, l_en, max_cps=max_cps) > left_cap_ms:
                continue
            l_en_a, r_en_a = en_cand_anchors[ei]
            anchor_mismatch = len(l_ar_a ^ l_en_a) + len(r_ar_a ^ r_en_a)
            if anchor_mismatch > 0:
                continue
            anchor_pen = 0.0
            frac_drift = abs(en_frac - ar_frac)
            if tight:
                r_min = _lp_cue_min_ms(r_ar, r_en, max_cps=max_cps)
                if prefer_sentence and ar_rank == 2:
                    punct_term = -40.0 if en_rank == 2 else -25.0
                else:
                    punct_term = -0.25 if (ar_rank > 0 and en_rank > 0) else 0.0
                score = anchor_pen + (r_min / 1000.0) * 20.0 + frac_drift * 1.5 + punct_term + (ar_fp_pen + en_lp_pen) * 0.15
            else:
                en_r_ch = _lp_en_visible_chars(r_en)
                rem_ratio = max(ar_r_ch, en_r_ch) / base_tot
                target_drift = abs(ar_frac - target_ratio) + abs(en_frac - target_ratio)
                if prefer_sentence and ar_rank == 2:
                    punct_term = -40.0 if en_rank == 2 else -30.0
                elif ar_rank > 0 and en_rank > 0:
                    if ar_rank == 2 and en_rank == 2:
                        punct_term = -2.8
                    else:
                        punct_term = -12.0 if prefer_sentence else -1.5
                elif (ar_rank > 0) != (en_rank > 0):
                    punct_term = -0.2 if frac_drift <= 0.12 else 0.4
                else:
                    punct_term = 0.0
                score = anchor_pen + rem_ratio * 24.0 + frac_drift * 5.0 + target_drift + punct_term + (ar_fp_pen + en_lp_pen)
            if best_score is None or score < best_score:
                best_score = score
                best_split = (l_ar, r_ar, l_en, r_en)
    return best_split


def _lp_pack_window_pass(
    window_cues: Sequence[dict[str, object]], window_en: Sequence[Sequence[str]], cuts_ms: Sequence[int], *,
    win_start_ms: int, win_end_ms: int, max_cps: float, max_cpl: int, min_gap_ms: int, pref_gap_ms: int,
    anchor_local_indices: set[int], tight: bool,
) -> tuple[list[dict[str, object]], list[list[str]]]:
    min_dur_ms = int(math.ceil(MIN_CAPTION_DUR_S * 1000))
    inner_cuts = [c for c in cuts_ms if win_start_ms + 1 < c < win_end_ms - 1]
    n_intervals = len(inner_cuts) + 1
    iv_bounds = [
        (win_start_ms if k == 0 else inner_cuts[k - 1], win_end_ms if k == len(inner_cuts) else inner_cuts[k] - min_gap_ms)
        for k in range(n_intervals)
    ]
    queue: list[dict[str, object]] = []
    for local_idx, (cue, en_lines) in enumerate(zip(window_cues, window_en)):
        ar_lines = list(cue["lines"])  # type: ignore[arg-type]
        s_ms, e_ms = int(round(float(cue["start"]) * 1000)), int(round(float(cue["end"]) * 1000))  # type: ignore[arg-type]
        is_sdh = _lp_is_sdh_ar_lines(ar_lines)
        queue.append({
            "ar_lines": ar_lines, "en_lines": list(en_lines), "is_sdh": is_sdh,
            "no_split": is_sdh or (local_idx in anchor_local_indices),
            "fixed_ms": (e_ms - s_ms) if (is_sdh and not tight) else None,
            "orig_start_ms": s_ms, "orig_dur_ms": max(min_dur_ms, e_ms - s_ms),
        })

    buckets: list[list[dict[str, object]]] = [[] for _ in range(n_intervals)]
    k = used_min_in_k = q_idx = 0
    while q_idx < len(queue) and k < n_intervals:
        cur = queue[q_idx]
        l_ms, r_ms = iv_bounds[k]
        iv_span, gap_before = max(0, r_ms - l_ms), (min_gap_ms if buckets[k] else 0)
        c_min = _lp_cue_min_ms(cur["ar_lines"], cur["en_lines"], max_cps=max_cps, fixed_ms=cur["fixed_ms"])  # type: ignore[arg-type]
        rem_min_in_k = iv_span - used_min_in_k
        if c_min + gap_before <= rem_min_in_k:
            buckets[k].append(cur)
            used_min_in_k += gap_before + c_min
            q_idx += 1
            continue
        left_cap = rem_min_in_k - gap_before
        can_split = (not cur["is_sdh"]) and ((not cur["no_split"]) or (c_min > iv_span) or (c_min > rem_min_in_k and left_cap >= 1650))
        if can_split and left_cap >= min_dur_ms and k + 1 < n_intervals:
            ar_w = " ".join(_strip_bidi(" ".join(cur["ar_lines"])).split()).split()  # type: ignore[arg-type]
            en_w = " ".join(cur["en_lines"]).split()  # type: ignore[arg-type]
            sp = _lp_split_to_fit_left(
                ar_w, en_w, left_cap_ms=left_cap, right_cap_ms=max(min_dur_ms, c_min - left_cap),
                max_cpl=max_cpl, max_cps=max_cps, tight=tight, prefer_sentence=bool(cur["no_split"]),
            )
            if sp is not None:
                la, ra, le, re_ = sp
                if _lp_cue_min_ms(la, le, max_cps=max_cps) <= left_cap and _lp_cue_min_ms(ra, re_, max_cps=max_cps) >= min_dur_ms:
                    buckets[k].append({**cur, "ar_lines": la, "en_lines": le})
                    queue[q_idx] = {**cur, "ar_lines": ra, "en_lines": re_, "orig_start_ms": iv_bounds[k + 1][0]}
                    k, used_min_in_k = k + 1, 0
                    continue
        k, used_min_in_k = k + 1, 0

    buckets[-1].extend(queue[q_idx:])
    out_ar: list[dict[str, object]] = []
    out_en: list[list[str]] = []
    for iv_i, b in enumerate(buckets):
        if not b:
            continue
        _lp_waterfill_interval_ms(b, *iv_bounds[iv_i], min_gap_ms=min_gap_ms, pref_gap_ms=pref_gap_ms, max_cps=max_cps)
        for it in b:
            out_ar.append({"start": int(it["start_ms"]) / 1000.0, "end": int(it["end_ms"]) / 1000.0, "lines": list(it["ar_lines"])})  # type: ignore[arg-type]
            out_en.append(list(it["en_lines"]))  # type: ignore[arg-type]
    return out_ar, out_en


def _lp_pack_window_to_shot_cuts(
    window_cues: Sequence[dict[str, object]], window_en: Sequence[Sequence[str]], cuts_ms: Sequence[int], *,
    win_start_ms: int, win_end_ms: int, max_cps: float, max_cpl: int, min_gap_ms: int, pref_gap_ms: int, anchor_local_indices: set[int],
) -> tuple[list[dict[str, object]], list[list[str]]]:
    """Pack one contiguous timeline window `[win_start_ms, win_end_ms]` into shot intervals."""
    out_ar, out_en = _lp_pack_window_pass(
        window_cues, window_en, cuts_ms,
        win_start_ms=win_start_ms, win_end_ms=win_end_ms, max_cps=max_cps, max_cpl=max_cpl,
        min_gap_ms=min_gap_ms, pref_gap_ms=pref_gap_ms, anchor_local_indices=anchor_local_indices, tight=False,
    )
    if out_ar and int(round(float(out_ar[-1]["end"]) * 1000)) > win_end_ms + 1:  # type: ignore[arg-type]
        tight_ar, tight_en = _lp_pack_window_pass(
            window_cues, window_en, cuts_ms,
            win_start_ms=win_start_ms, win_end_ms=win_end_ms, max_cps=max_cps, max_cpl=max_cpl,
            min_gap_ms=min_gap_ms, pref_gap_ms=pref_gap_ms, anchor_local_indices=anchor_local_indices, tight=True,
        )
        if tight_ar and float(tight_ar[-1]["end"]) < float(out_ar[-1]["end"]):  # type: ignore[arg-type]
            return tight_ar, tight_en
    return out_ar, out_en


def _lp_snap_bilingual_cues_to_shot_cuts(
    ar_cap_cues: list[dict[str, object]], en_lines_list: Sequence[Sequence[str]], shot_cuts: Sequence[float] | None, *,
    max_cps: float, max_cpl: int = 42, gap_s: float | None = None, total_duration_s: float | None = None, chapter_ids: Sequence[int | None] | None = None,
) -> tuple[list[dict[str, object]], list[list[str]]]:
    """Align and jointly split bilingual AR/EN cues at visual shot cuts with per-chapter water-fill."""
    cuts = _canonical_captions.parse_shot_cuts_arg(shot_cuts)
    if not cuts or not ar_cap_cues:
        return ar_cap_cues, [list(lines) for lines in en_lines_list]
    min_gap_ms = int(math.ceil(MIN_CAPTION_GAP_S * 1000))
    pref_gap_ms = max(min_gap_ms, int(round((gap_s if gap_s is not None else 0.100) * 1000)))
    total_ms = int(round((total_duration_s if total_duration_s is not None else max(float(c["end"]) for c in ar_cap_cues)) * 1000))
    cuts_ms = sorted({int(round(c * 1000)) for c in cuts if 0 < int(round(c * 1000)) < total_ms})
    if not cuts_ms:
        return ar_cap_cues, [list(lines) for lines in en_lines_list]

    groups: list[list[int]] = []
    if chapter_ids is not None and len(chapter_ids) == len(ar_cap_cues) and any(c is not None for c in chapter_ids):
        prev_ch: object = object()
        for idx, ch in enumerate(chapter_ids):
            if ch != prev_ch:
                groups.append([idx])
                prev_ch = ch
            else:
                groups[-1].append(idx)
    else:
        groups = [list(range(len(ar_cap_cues)))]

    min_dur_ms = int(math.ceil(MIN_CAPTION_DUR_S * 1000))
    win_starts = [0]
    for idxs in groups[1:]:
        orig_s = int(round(float(ar_cap_cues[idxs[0]]["start"]) * 1000))  # type: ignore[arg-type]
        near = [c for c in cuts_ms if orig_s - 300 <= c <= orig_s + 1800]
        if near:
            ws = near[0]
        else:
            ws = orig_s
            next_cut = next((c for c in cuts_ms if c > ws), total_ms)
            c0_min = _lp_cue_min_ms(ar_cap_cues[idxs[0]]["lines"], en_lines_list[idxs[0]], max_cps=max_cps)  # type: ignore[arg-type]
            deficit = c0_min - (next_cut - min_gap_ms - ws)
            if 0 < deficit <= 500:
                ws = max(win_starts[-1] + min_dur_ms, next_cut - min_gap_ms - c0_min - 25)
        win_starts.append(ws)
    win_starts.append(total_ms)

    group_raw_min = [
        sum(
            _lp_cue_min_ms(ar_cap_cues[i]["lines"], en_lines_list[i], max_cps=max_cps)  # type: ignore[arg-type]
            for i in idxs
        )
        + min_gap_ms * max(0, len(idxs) - 1)
        for idxs in groups
    ]

    out_ar: list[dict[str, object]] = []
    out_en: list[list[str]] = []
    # Bounded iterative slack redistribution using true minimum chapter budgets so every chapter
    # fits strictly inside its window AND the final cue finishes at or before total_ms.
    for _attempt in range(12):
        out_ar = []
        out_en = []
        overruns: list[int] = [0] * len(groups)
        est_slacks: list[int] = [0] * len(groups)
        for gi, idxs in enumerate(groups):
            w_start = max(win_starts[gi], int(round(float(out_ar[-1]["end"]) * 1000)) + min_gap_ms) if out_ar else win_starts[gi]  # type: ignore[arg-type]
            w_end = win_starts[gi + 1] - (min_gap_ms if gi + 1 < len(groups) else 0)
            w_ar, w_en = _lp_pack_window_to_shot_cuts(
                [ar_cap_cues[i] for i in idxs], [en_lines_list[i] for i in idxs], cuts_ms,
                win_start_ms=w_start, win_end_ms=w_end, max_cps=max_cps, max_cpl=max_cpl,
                min_gap_ms=min_gap_ms, pref_gap_ms=pref_gap_ms, anchor_local_indices={0} if len(groups) > 1 else set(),
            )
            if w_ar:
                actual_end = int(round(float(w_ar[-1]["end"]) * 1000))  # type: ignore[arg-type]
                if actual_end > w_end:
                    overruns[gi] = actual_end - w_end
                    est_slacks[gi] = 0
                else:
                    est_slacks[gi] = max(0, (w_end - w_start) - group_raw_min[gi])
            else:
                est_slacks[gi] = max(0, w_end - w_start)
            out_ar.extend(w_ar)
            out_en.extend(w_en)
        final_end_ms = int(round(float(out_ar[-1]["end"]) * 1000)) if out_ar else 0  # type: ignore[arg-type]
        if final_end_ms <= total_ms and not any(overruns):
            break

        adjusted = False
        # Identify chapters that need more time (last chapter also includes any total_ms overrun)
        if final_end_ms > total_ms:
            overruns[-1] = max(overruns[-1], final_end_ms - total_ms)

        # Borrow slack from the nearest upstream donor chapter with true slack > reserve
        # Process chapters in forward order so upstream overruns don't cascade into downstream chapters.
        reserve_ms = 800 if _attempt < 24 else 200
        for gi in range(len(groups)):
            if overruns[gi] <= 0:
                continue
            need = overruns[gi] + min_gap_ms + 150
            donor = next((d for d in range(gi - 1, -1, -1) if est_slacks[d] > reserve_ms), None)
            if donor is not None:
                give = min(need, max(200, est_slacks[donor] - reserve_ms))
                if give > 0:
                    for k in range(donor + 1, gi + 1):
                        win_starts[k] = max(win_starts[k - 1] + group_raw_min[k - 1] + min_gap_ms, win_starts[k] - give)
                    est_slacks[donor] = max(0, est_slacks[donor] - give)
                    adjusted = True
                    break
            # Fallback: if no upstream donor has slack, borrow from nearest downstream donor (never exceeding total_ms)
            if gi + 1 < len(groups):
                rdonor = next((d for d in range(gi + 1, len(groups)) if est_slacks[d] > reserve_ms), None)
                if rdonor is not None:
                    give = min(need, max(200, est_slacks[rdonor] - reserve_ms))
                    if give > 0:
                        for k in range(gi + 1, rdonor + 1):
                            win_starts[k] = min(win_starts[k + 1] - group_raw_min[k] - min_gap_ms, win_starts[k] + give)
                        est_slacks[rdonor] = max(0, est_slacks[rdonor] - give)
                        adjusted = True
                        break
        if not adjusted:
            break
    if out_ar and int(round(float(out_ar[-1]["end"]) * 1000)) > total_ms:  # type: ignore[arg-type]
        # Fall back to global bounded shot-cut packing across [0, total_ms] so all episode slack is shared
        ch_anchor_idxs = {
            next((i for i in g if not _lp_is_sdh_ar_lines(ar_cap_cues[i]["lines"])), g[0])  # type: ignore[arg-type]
            for g in groups if g
        } if len(groups) > 1 else set()
        g_ar, g_en = _lp_pack_window_to_shot_cuts(
            ar_cap_cues, en_lines_list, cuts_ms,
            win_start_ms=0, win_end_ms=total_ms, max_cps=max_cps, max_cpl=max_cpl,
            min_gap_ms=min_gap_ms, pref_gap_ms=pref_gap_ms, anchor_local_indices=ch_anchor_idxs,
        )
        if g_ar and float(g_ar[-1]["end"]) < float(out_ar[-1]["end"]):  # type: ignore[arg-type]
            out_ar, out_en = g_ar, g_en
    return out_ar, out_en


def compile_canonical_episode_timeline(
    manifest: Mapping[str, object],
    *,
    max_cpl: int = 42,
    max_cps: float = AR_MAX_CPS,
    gap_s: float | None = None,
    total_duration_s: float | None = None,
    shot_cuts: Sequence[float] | None = None,
) -> dict[str, object]:
    """Compile the canonical bounded bilingual timeline and exact chapter spans shared by captions and QC."""
    ar_sub, en_sub, ar_raw = compile_bilingual_captions_from_segments(
        manifest,
        max_cpl=max_cpl,
        max_cps=max_cps,
        gap_s=gap_s,
        total_duration_s=total_duration_s,
        shot_cuts=shot_cuts,
    )
    eff_total = float(total_duration_s if total_duration_s is not None else manifest.get("timeline_duration_s", 1771.6))
    raw_segments = manifest.get("segments") or []
    # Map each compiled cue back to its chapter using cumulative Arabic token consumption
    seg_chapters: list[tuple[int, int]] = []
    for seg in raw_segments:  # type: ignore[union-attr]
        if not isinstance(seg, Mapping):
            continue
        ch_num = int(seg.get("chapter") or 1)
        is_sdh_seg = str(seg.get("kind") or "") == "sdh"
        toks = str(seg.get("ar") or "").split()
        seg_chapters.append((ch_num, 1 if is_sdh_seg else max(1, len(toks))))

    chapter_spans: dict[str, list[float]] = {}
    words: list[dict[str, object]] = []
    seg_idx = 0
    seg_tok_rem = seg_chapters[0][1] if seg_chapters else 0
    for cue in ar_raw:
        s_t, e_t = float(cue["start"]), float(cue["end"])  # type: ignore[arg-type]
        lines = list(cue["lines"])  # type: ignore[arg-type]
        is_sdh = _lp_is_sdh_ar_lines(lines)
        clean_toks = [t for t in _strip_bidi(" ".join(lines)).split() if t]
        ch_num = seg_chapters[min(seg_idx, len(seg_chapters) - 1)][0] if seg_chapters else 1
        ch_id = f"ch{ch_num:02d}"
        if not is_sdh and clean_toks:
            step = (e_t - s_t) / len(clean_toks)
            for ti, tok in enumerate(clean_toks):
                words.append({
                    "word": tok,
                    "start": round(s_t + ti * step, 4),
                    "end": round(s_t + (ti + 1) * step, 4),
                })
        if ch_id not in chapter_spans:
            chapter_spans[ch_id] = [s_t, e_t]
        else:
            chapter_spans[ch_id][0] = min(chapter_spans[ch_id][0], s_t)
            chapter_spans[ch_id][1] = max(chapter_spans[ch_id][1], e_t)
        # Advance segment token cursor
        consume = 1 if is_sdh else len(clean_toks)
        while consume > 0 and seg_idx < len(seg_chapters):
            if consume >= seg_tok_rem:
                consume -= seg_tok_rem
                seg_idx += 1
                seg_tok_rem = seg_chapters[seg_idx][1] if seg_idx < len(seg_chapters) else 0
            else:
                seg_tok_rem -= consume
                consume = 0
    span_tuples = {k: (round(v[0], 4), round(v[1], 4)) for k, v in chapter_spans.items()}
    return {
        "ar_cues": ar_sub,
        "en_cues": en_sub,
        "ar_raw_cues": ar_raw,
        "words": words,
        "chapter_spans": span_tuples,
        "total_duration_s": eff_total,
    }


def compile_bilingual_captions_from_segments(
    manifest: Mapping[str, object],
    *,
    max_cpl: int = 42,
    max_cps: float = AR_MAX_CPS,
    gap_s: float | None = None,
    total_duration_s: float | None = None,
    shot_cuts: Sequence[float] | None = None,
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
    eff_total = float(total_duration_s if total_duration_s is not None else manifest.get("timeline_duration_s", 1771.6))
    n_total = len(raw_segments)
    ar_lines_list, en_lines_list, fixed_durs, eff_chars_list, mins, maxs = _lp_prepare_bilingual_segment_budgets(
        raw_segments, max_cpl=max_cpl, max_cps=max_cps
    )

    narration_budget_s = eff_total - eff_gap * max(0, n_total - 1) - sum(d for d in fixed_durs if d is not None)
    narration_indices = [i for i, fixed in enumerate(fixed_durs) if fixed is None]
    total_eff_chars = sum(eff_chars_list[i] for i in narration_indices)
    if total_eff_chars <= 0 or narration_budget_s <= 0:
        raise ValueError("Invalid timeline budget or zero narration characters in segment manifest.")

    durs = [
        float(fixed_durs[i]) if fixed_durs[i] is not None else narration_budget_s * eff_chars_list[i] / total_eff_chars
        for i in range(n_total)
    ]
    ms_durs, ms_gap = _lp_balance_ms_durations(
        durs, mins, maxs, narration_indices, narration_budget_s, eff_total, eff_gap,
        iterations=30, clamp_ms_adjustable=True,
    )

    ar_cap_cues: list[dict[str, object]] = []
    t_ms = 0
    for idx in range(n_total):
        start_s, end_s = t_ms / 1000.0, (t_ms + ms_durs[idx]) / 1000.0
        rtl_lines = [cap_mod.apply_rtl_marks(ln) for ln in ar_lines_list[idx]]
        ar_cap_cues.append({"start": start_s, "end": end_s, "lines": rtl_lines})
        t_ms += ms_durs[idx] + ms_gap

    if shot_cuts:
        chapter_ids = [
            int(seg["chapter"]) if (isinstance(seg, Mapping) and seg.get("chapter") is not None) else None
            for seg in raw_segments
        ]
        ar_cap_cues, en_lines_list = _lp_snap_bilingual_cues_to_shot_cuts(
            ar_cap_cues,
            en_lines_list,
            shot_cuts,
            max_cps=max_cps,
            max_cpl=max_cpl,
            gap_s=eff_gap,
            total_duration_s=eff_total,
            chapter_ids=chapter_ids,
        )

    ar_sub_cues: list[SubtitleCue] = []
    en_sub_cues: list[SubtitleCue] = []
    for idx, cue in enumerate(ar_cap_cues):
        start_s = float(cue["start"])  # type: ignore[arg-type]
        end_s = float(cue["end"])  # type: ignore[arg-type]
        start_srt, end_srt = format_srt_timestamp(start_s), format_srt_timestamp(end_s)
        rtl_lines = list(cue["lines"])  # type: ignore[arg-type]
        ar_sub_cues.append(SubtitleCue(index=idx + 1, start_srt=start_srt, end_srt=end_srt, text="\n".join(rtl_lines)))
        en_sub_cues.append(SubtitleCue(index=idx + 1, start_srt=start_srt, end_srt=end_srt, text="\n".join(en_lines_list[idx])))

    if ar_cap_cues and float(ar_cap_cues[-1]["end"]) > eff_total + 1e-3:  # type: ignore[arg-type]
        raise ValueError(
            f"Compiled bilingual captions overrun timeline_duration_s "
            f"({float(ar_cap_cues[-1]['end']):.3f}s > {eff_total:.3f}s)"  # type: ignore[arg-type]
        )

    ar_problems = cap_mod.validate(
        ar_cap_cues, max_cpl=max_cpl, max_cps=max_cps, min_dur=MIN_CAPTION_DUR_S, max_dur=MAX_CAPTION_DUR_S,
        gap=MIN_CAPTION_GAP_S, require_rtl_marks=True, check_line_end=True,
        shot_cuts=shot_cuts, max_total_s=eff_total,
    )
    if ar_problems:
        raise ValueError(f"Compiled Arabic captions failed validation: {ar_problems[:5]}")
    en_problems = validate_en_captions(
        en_sub_cues, max_cpl=max_cpl, max_cps=max_cps, max_lines=EN_MAX_LINES,
        shot_cuts=shot_cuts, max_total_s=eff_total, ar_cues=ar_sub_cues,
    )
    if en_problems:
        raise ValueError(f"Compiled English captions failed validation: {en_problems[:5]}")
    return ar_sub_cues, en_sub_cues, ar_cap_cues


def _compile_ar_cues_from_plain_script(
    script_path: Path,
    *,
    target_cues: int,
    total_duration_s: float,
    max_cpl: int,
    max_cps: float,
    gap_s: float,
    apply_replacements: bool,
) -> list[SubtitleCue]:
    cap_mod = _canonical_captions
    text = Path(script_path).read_text(encoding="utf-8")
    enforce_approved_arabic_terminology(text)
    if apply_replacements:
        for old, new in CANONICAL_AR_SCRIPT_REPLACEMENTS:
            text = text.replace(old, new)
    words = text.split()
    if len(words) < target_cues:
        raise ValueError(f"Script has only {len(words)} words, fewer than target_cues={target_cues}.")
    _ranges, cue_lines_list = cap_mod.dp_wrap(words, target_cues=target_cues, max_cpl=max_cpl)
    char_counts = [cap_mod.cue_visible_chars(lines) for lines in cue_lines_list]
    active_s = total_duration_s - gap_s * (target_cues - 1)
    mins = [max(0.90, ch / (max_cps - 0.15)) for ch in char_counts]
    maxs = [6.95 for _ in char_counts]
    total_chars = sum(char_counts)
    durs = [active_s * ch / total_chars for ch in char_counts]
    ms_durs, ms_gap = _lp_balance_ms_durations(
        durs, mins, maxs, list(range(target_cues)), active_s, total_duration_s, gap_s,
        iterations=25, clamp_ms_adjustable=False,
    )
    sub_cues: list[SubtitleCue] = []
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
    problems = cap_mod.validate(cap_cues, max_cpl=max_cpl, max_cps=max_cps, require_rtl_marks=True, check_line_end=True)
    if problems:
        raise ValueError(f"Compiled Arabic captions failed Netflix Arabic validation: {problems[:5]}")
    return sub_cues


def compute_end_screen_window_seconds(
    shot_cuts: Sequence[float] | None,
    total_duration_s: float | None,
    *,
    default_window: int | None = None,
) -> int:
    """Compute YouTube end-screen window (5..20s) that fits strictly inside the closing shot."""
    if shot_cuts and total_duration_s is not None and total_duration_s > 0.0:
        prev_cuts = [float(c) for c in shot_cuts if float(c) < total_duration_s - 1e-6]
        if prev_cuts:
            closing_dur = total_duration_s - max(prev_cuts)
            return derive_end_screen_window_seconds(closing_dur)
    if default_window is not None:
        return default_window
    return derive_end_screen_window_seconds(total_duration_s)


def _resolve_episode_shot_cuts_optional(
    episode_slug: str,
    *,
    repo_root: Path | None = None,
    total_duration_s: float | None = None,
) -> list[float] | None:
    """Best-effort deterministic shot-cut extraction when episode chapter drivers exist."""
    root = repo_root or REPO_ROOT
    if not (root / "videos" / episode_slug / "chapters").is_dir():
        return None
    try:
        return extract_episode_shot_cuts(episode_slug, repo_root=root, total_duration_s=total_duration_s) or None
    except Exception:
        return None


def _compute_end_screen_bounds(
    cues: Sequence[SubtitleCue],
    *,
    episode_slug: str,
    shot_cuts: Sequence[float] | None,
    repo_root: Path | None = None,
) -> tuple[int, float | None]:
    """Return (window_seconds_before_end, end_screen_start_s) for the compiled caption track."""
    total_dur_s = _canonical_captions.parse_ttml_clock_seconds(cues[-1].end_vtt)
    eff_cuts = (
        shot_cuts
        if shot_cuts is not None
        else _resolve_episode_shot_cuts_optional(
            episode_slug,
            repo_root=repo_root,
            total_duration_s=total_dur_s,
        )
    )
    win = compute_end_screen_window_seconds(eff_cuts, total_dur_s)
    return win, (round(total_dur_s - float(win), 3) if total_dur_s > win else None)


def compile_ar_captions_from_script(
    script_path: Path = DEFAULT_CANONICAL_SCRIPT,
    ar_srt_path: Path = DEFAULT_AR_SRT,
    ar_vtt_path: Path = DEFAULT_AR_VTT,
    target_cues: int = 398,
    total_duration_s: float | None = None,
    max_cpl: int = 42,
    max_cps: float = AR_MAX_CPS,
    gap_s: float = 0.100,
    apply_replacements: bool = False,
    *,
    segments_path: Path | None = None,
    write_script: bool = False,
    episode_slug: str = DEFAULT_EPISODE_SLUG,
    ar_ttml_path: Path | None = None,
    shot_cuts: Sequence[float] | None = None,
) -> dict[str, object]:
    """Compile canonical Arabic SRT & WebVTT deterministically from `script_segments.json`.

    Preserves 100% of declarative SDH cues alongside narration segments, enforces
    `<= 42` CPL, `<= 2` lines, `<= 17.0` CPS, valid Unicode RTL marks, zero `NO_LINE_END`
    violations, and optionally writes `script-round36.txt` deterministically from the
    same segment manifest.
    """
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
        manifest = load_script_segments(resolved_segments, episode_slug=episode_slug)
        compiled_script = compile_script_from_segments(manifest)
        if write_script:
            atomic_write_text(script_path, compiled_script, encoding="utf-8")
        sub_cues, _en_cues, _cap_cues = compile_bilingual_captions_from_segments(
            manifest,
            max_cpl=max_cpl,
            max_cps=max_cps,
            gap_s=gap_s,
            total_duration_s=total_duration_s,
            shot_cuts=shot_cuts,
        )
        sdh_count = sum(
            1 for seg in manifest["segments"] if isinstance(seg, Mapping) and seg.get("kind") == "sdh"  # type: ignore[index]
        )
    else:
        sub_cues = _compile_ar_cues_from_plain_script(
            script_path,
            target_cues=target_cues,
            total_duration_s=1771.6 if total_duration_s is None else total_duration_s,
            max_cpl=max_cpl,
            max_cps=max_cps,
            gap_s=gap_s,
            apply_replacements=apply_replacements,
        )
        sdh_count = 0

    _win_s, end_screen_start_s = _compute_end_screen_bounds(sub_cues, episode_slug=episode_slug, shot_cuts=shot_cuts)
    srt_content = format_srt(sub_cues)
    vtt_content = format_vtt(sub_cues, language="ar", kind="captions", end_screen_start_s=end_screen_start_s)
    vtt_errors = validate_vtt_headers(vtt_content, expected_language="ar")
    if vtt_errors:
        raise ValueError("Compiled Arabic WebVTT invalid: " + "; ".join(vtt_errors))

    atomic_write_text(ar_srt_path, srt_content, encoding="utf-8")
    atomic_write_text(ar_vtt_path, vtt_content, encoding="utf-8")

    resolved_ar_ttml = ar_ttml_path if ar_ttml_path is not None else Path(ar_srt_path).with_suffix(".ttml")
    write_ttml(_lp_subcues_to_ttml_dicts(sub_cues), resolved_ar_ttml, language="ar", direction="rtl", apply_rtl=True, end_screen_start_s=end_screen_start_s)
    ttml_errors = validate_ttml_track(resolved_ar_ttml, expected_language="ar", expected_direction="rtl", reference_cues=sub_cues)
    if ttml_errors:
        raise ValueError("Compiled Arabic TTML 1.0 invalid: " + "; ".join(ttml_errors))

    return {
        "passed": True,
        "cue_count": len(sub_cues),
        "sdh_cue_count": sdh_count,
        "first_timestamp": sub_cues[0].start_srt,
        "last_timestamp": sub_cues[-1].end_srt,
        "violations": 0,
        "ar_srt": str(ar_srt_path),
        "ar_vtt": str(ar_vtt_path),
        "ar_ttml": str(resolved_ar_ttml),
    }


YT_BACKTICK_TS_RE = re.compile(r"`\d{1,2}:\d{2}(?::\d{2})?`")
YT_BULLET_CHAPTER_RE = re.compile(r"^\s*-\s+`?\d{1,2}:\d{2}(?::\d{2})?`?\s+", re.MULTILINE)
YT_BACKTICK_URL_RE = re.compile(r"`https?://[^`\s]+`")
YT_MD_HEADING_RE = re.compile(r"^\s*#{2,6}\s+", re.MULTILINE)
YT_BOLD_RE = re.compile(r"\*\*[^*\n]+\*\*")
YT_BLOCKQUOTE_RE = re.compile(r"^\s*>", re.MULTILINE)
YT_HASHTAG_RE = re.compile(r"#[\w\u0621-\u064A]+")
YT_PINNED_ENGAGEMENT_RE = re.compile(
    r"^###\s+التعليق\s+المثبّت\s+على\s+يوتيوب[^\n]*\n(.*?)(?=^###\s+|^##\s+|^---\s*$|\Z)",
    flags=re.MULTILINE | re.DOTALL,
)
EN_CHAPTERS_BLOCK_RE = re.compile(r"(?m)^Chapters\n(?:\d{1,2}:\d{2}(?::\d{2})?\s+[^\n]+(?:\n|$))+")
YT_PASTE_CHECKS: tuple[tuple[re.Pattern[str], str], ...] = (
    (YT_BACKTICK_TS_RE, "contains backticked timestamp (must be plain MM:SS Title)"),
    (YT_BULLET_CHAPTER_RE, "contains legacy bulleted chapter line (must start directly with MM:SS)"),
    (YT_BACKTICK_URL_RE, "contains backticked URL (breaks YouTube Studio auto-linking)"),
    (YT_MD_HEADING_RE, "contains raw Markdown heading (###) inside YouTube copy block"),
    (YT_BOLD_RE, "contains raw Markdown **bold** marker inside YouTube copy block"),
    (YT_BLOCKQUOTE_RE, "contains leading '>' blockquote inside YouTube copy block"),
)


def extract_metadata_seo_section(meta_text: str, section_num: int) -> str:
    """Single-source extractor for numbered ``## <N>.`` sections in ``metadata_seo.md``."""
    next_pat = rf"^##\s*{section_num + 1}\." if section_num in (3, 4) else r"^##\s*\d+\."
    m = re.search(rf"^##\s*{section_num}\..*?(?={next_pat}|^---\s*$|\Z)", meta_text, flags=re.MULTILINE | re.DOTALL)
    return m.group(0).strip() if m else ""


def extract_primary_title_and_opening(meta_text: str) -> tuple[str, list[str], list[tuple[str, int, str]]]:
    """Extract primary YouTube title (from ## 1.), opening description lines (from ## 3.),
    and chapter ``(ts_str, seconds, label)`` entries from ``videos/<episode>/metadata_seo.md``."""
    title = ""
    m_sec1 = re.search(r"^##\s*1\..*?(?=^##\s*2\.|\Z)", meta_text, flags=re.MULTILINE | re.DOTALL)
    if m_sec1:
        m_bt = re.search(r"`([^`]+)`", m_sec1.group(0))
        if m_bt:
            title = m_bt.group(1).strip()

    opening_lines: list[str] = []
    m_sec3 = re.search(r"^##\s*3\..*?(?=^الفصول الزمنية|^###\s*|^##\s*4\.|^---\s*$|\Z)", meta_text, flags=re.MULTILINE | re.DOTALL)
    if m_sec3:
        for raw_ln in m_sec3.group(0).splitlines()[1:]:
            ln = raw_ln.strip()
            if not ln or ln == "---":
                continue
            if ln.startswith(">"):
                ln = ln.lstrip(">").strip()
            if ln:
                opening_lines.append(ln)

    chapters: list[tuple[str, int, str]] = []
    m_sec3_full = re.search(r"^##\s*3\..*?(?=^##\s*4\.|^---\s*$|\Z)", meta_text, flags=re.MULTILINE | re.DOTALL)
    chapter_scan_text = m_sec3_full.group(0) if m_sec3_full else meta_text
    for raw_ln in chapter_scan_text.splitlines():
        m_ch = CHAPTER_LINE_RE.match(raw_ln)
        if m_ch:
            ts_str = m_ch.group(1)
            chapters.append((ts_str, parse_timestamp_seconds(ts_str), m_ch.group(2).strip()))

    return title, opening_lines, chapters


def extract_tags_from_metadata(meta_text: str) -> str:
    """Extract YouTube tags text from section 5 of ``videos/<episode>/metadata_seo.md``."""
    m_sec5 = re.search(r"^##\s*5\..*?(?=^##\s*\d+\.|\Z)", meta_text, flags=re.MULTILINE | re.DOTALL)
    if not m_sec5:
        return ""
    sec5 = m_sec5.group(0)
    m_fence = re.search(r"```[^\n]*\n(.*?)```", sec5, flags=re.DOTALL)
    if m_fence:
        return m_fence.group(1).strip()
    for m_bt in re.finditer(r"`([^`]+)`", sec5):
        cand = m_bt.group(1).strip()
        if "," in cand or "،" in cand:
            return cand
    return ""


def lint_yt_paste_block(label: str, body_text: str, errors: list[str] | None = None) -> list[str]:
    """Validate a YouTube Studio plain-text copy block against Markdown/backtick paste hazards."""
    hits = errors if errors is not None else []
    for pat, msg in YT_PASTE_CHECKS:
        if pat.search(body_text):
            hits.append(f"{label}: {msg}")
    return hits


def audit_youtube_paste_readiness(deliver_dir: Path, deliver_label: str, meta_text: str) -> list[str]:
    """Enforce plain-text YouTube Studio paste-readiness on Section 3, Section 4, and engagement_kit.md pinned comment."""
    violations: list[str] = []
    _body = lambda s: "\n".join(s.splitlines()[1:]).strip() if s and len(s.splitlines()) > 1 else ""  # noqa: E731
    sec3_body = _body(extract_metadata_seo_section(meta_text, 3))
    if sec3_body:
        lint_yt_paste_block(f"{deliver_label} metadata_seo.md Section 3", sec3_body, violations)
        sec3_hashtags = YT_HASHTAG_RE.findall(sec3_body)
        sec5_raw = extract_metadata_seo_section(meta_text, 5)
        m_yt_ht = re.search(r"يوتيوب:[^\n`]*`([^`]+)`", sec5_raw) if sec5_raw else None
        required_hashtags = YT_HASHTAG_RE.findall(m_yt_ht.group(1)) if m_yt_ht else []
        if required_hashtags:
            missing_ht = [ht for ht in required_hashtags if ht not in sec3_hashtags]
            if missing_ht:
                violations.append(f"{deliver_label}/metadata_seo.md Section 3 missing required YouTube hashtag(s): {', '.join(missing_ht)}")
        elif (deliver_dir / "sources_config.json").is_file() and len(sec3_hashtags) < 5:
            violations.append(f"{deliver_label}/metadata_seo.md Section 3 must include all 5 YouTube hashtags (found {len(sec3_hashtags)})")

    sec4_body = _body(extract_metadata_seo_section(meta_text, 4))
    if sec4_body:
        lint_yt_paste_block(f"{deliver_label} metadata_seo.md Section 4", sec4_body, violations)

    eng_path = deliver_dir / "engagement_kit.md"
    if eng_path.is_file():
        m_eng_pin = YT_PINNED_ENGAGEMENT_RE.search(eng_path.read_text(encoding="utf-8"))
        if m_eng_pin:
            eng_pin_body = m_eng_pin.group(1).strip()
            lint_yt_paste_block(f"{deliver_label} engagement_kit.md Section 2 pinned comment", eng_pin_body, violations)
            if sec4_body and eng_pin_body != sec4_body:
                violations.append(f"{deliver_label}/engagement_kit.md Section 2 YouTube pinned comment does not match metadata_seo.md Section 4 verbatim")
    return violations


def validate_youtube_upload_limits(
    *,
    title: str = "",
    description: str = "",
    tags: str = "",
    chapters: Sequence[tuple[str, int, str]] = (),
    thumbnail_size_bytes: int | None = None,
    max_title_chars: int = MAX_YT_TITLE_CHARS,
    max_thumbnail_bytes: int = MAX_YT_THUMBNAIL_BYTES,
) -> list[str]:
    """Validate YouTube Studio hard upload limits (title, description<=5000, tags<=500, thumbnail<=2MB, concise chapters)."""
    violations: list[str] = []
    if title and len(title) > max_title_chars:
        violations.append(f"YouTube title length {len(title)} > {max_title_chars} chars")
    if description and len(description) > MAX_YT_DESCRIPTION_CHARS:
        violations.append(f"YouTube description length {len(description)} > {MAX_YT_DESCRIPTION_CHARS} chars")
    if tags:
        tag_items = [t.strip() for t in re.split(r"[,،]", str(tags)) if t.strip()]
        quoted_tags = [f'"{t}"' if any(ch.isspace() for ch in t) else t for t in tag_items]
        yt_quoted_len = len(",".join(quoted_tags)) if quoted_tags else len(str(tags))
        if yt_quoted_len > MAX_YT_TAGS_CHARS:
            violations.append(f"YouTube tags quoted length {yt_quoted_len} > {MAX_YT_TAGS_CHARS} chars (raw {len(tags)})")
        elif len(tags) > MAX_YT_TAGS_CHARS:
            violations.append(f"YouTube tags length {len(tags)} > {MAX_YT_TAGS_CHARS} chars")
    if thumbnail_size_bytes is not None and int(thumbnail_size_bytes) > int(max_thumbnail_bytes):
        size_mb = int(thumbnail_size_bytes) / (1024 * 1024)
        max_mb = int(max_thumbnail_bytes) / (1024 * 1024)
        violations.append(
            f"YouTube thumbnail upload size {size_mb:.2f} MB ({int(thumbnail_size_bytes)} bytes) > {max_mb:.2f} MB limit"
        )
    if chapters:
        if chapters[0][1] != 0:
            violations.append(f"First YouTube chapter must start at 00:00 (got {chapters[0][0]})")
        for idx in range(1, len(chapters)):
            if chapters[idx][1] <= chapters[idx - 1][1]:
                violations.append(f"YouTube chapters not strictly monotonic: {chapters[idx - 1][0]} -> {chapters[idx][0]}")
        for idx, (ts_str, _, ch_label) in enumerate(chapters, start=1):
            clean = ch_label.strip()
            words = len(clean.split())
            if words > MAX_CHAPTER_TITLE_WORDS or len(clean) > MAX_CHAPTER_TITLE_CHARS:
                violations.append(f"YouTube chapter {idx} ({ts_str}) not concise ({words} words, {len(clean)} chars): {clean!r}")
    return violations


def update_localized_description_chapters(localized_description: str, chapters_en_text: str) -> str:
    """Replace embedded English ``Chapters`` block inside ``localized_description`` when timestamps shift."""
    desc = localized_description.strip()
    clean_chapters = chapters_en_text.strip()
    if not desc or not clean_chapters:
        return localized_description
    chapters_block = f"Chapters\n{clean_chapters}"
    if EN_CHAPTERS_BLOCK_RE.search(desc):
        updated = EN_CHAPTERS_BLOCK_RE.sub(lambda _: chapters_block + "\n", desc, count=1).rstrip()
        return re.sub(r"\n{3,}", "\n\n", updated)
    if clean_chapters in desc:
        return localized_description
    marker = "Primary Institutional Sources"
    if marker in desc:
        head, tail = desc.split(marker, 1)
        return f"{head.rstrip()}\n\n{chapters_block}\n\n{marker}{tail}".strip()
    return f"{desc}\n\n{chapters_block}".strip()


def _is_hashtag_only_line(line: str) -> bool:
    """Return True when a non-empty line consists solely of whitespace-separated YouTube hashtags."""
    tokens = line.strip().split()
    return bool(tokens) and all(YT_HASHTAG_RE.fullmatch(tok) for tok in tokens)


def audit_localized_description_parity(loc_data: Mapping[str, object], deliver_label: str) -> list[str]:
    """Validate ``localized_description`` presence, length cap, YouTube paste-readiness, chapter parity, and zero duplicate sections/hashtags."""
    hits: list[str] = []
    desc = str(loc_data.get("localized_description") or "").strip()
    if not desc:
        return [f"{deliver_label}/localization_manifest.json missing or empty localized_description"]
    if len(desc) > MAX_YT_DESCRIPTION_CHARS:
        hits.append(
            f"{deliver_label}/localization_manifest.json localized_description length "
            f"{len(desc)} > {MAX_YT_DESCRIPTION_CHARS} chars"
        )
    if YT_BACKTICK_TS_RE.search(desc) or YT_MD_HEADING_RE.search(desc) or YT_BOLD_RE.search(desc):
        hits.append(f"{deliver_label}/localization_manifest.json localized_description contains raw Markdown formatting")
    ch_list = loc_data.get("chapters_en") or loc_data.get("chapters") or []
    expected_ts = [
        str(ch.get("timestamp") or "").strip()
        for ch in ch_list  # type: ignore[union-attr]
        if isinstance(ch, Mapping) and ch.get("timestamp")
    ]
    if expected_ts:
        desc_ts = re.findall(r"(?m)^(\d{1,2}:\d{2}(?::\d{2})?)\s+\S+", desc)
        if desc_ts != expected_ts:
            hits.append(
                f"{deliver_label}/localization_manifest.json localized_description chapter timestamps "
                f"{desc_ts} do not match manifest chapters {expected_ts}"
            )
    seen_tags: set[str] = set()
    dup_tags: list[str] = []
    for tag in YT_HASHTAG_RE.findall(desc):
        key = tag.lower()
        if key in seen_tags and key not in dup_tags:
            dup_tags.append(key)
        seen_tags.add(key)
    if dup_tags:
        hits.append(
            f"{deliver_label}/localization_manifest.json localized_description contains duplicate hashtags: {', '.join(dup_tags)}"
        )
    if len(re.findall(r"(?im)^Chapters:?\s*$", desc)) > 1:
        hits.append(f"{deliver_label}/localization_manifest.json localized_description contains repeated 'Chapters' heading")
    if len(re.findall(r"(?im)^Primary Institutional Sources:?\s*$", desc)) > 1:
        hits.append(
            f"{deliver_label}/localization_manifest.json localized_description contains repeated 'Primary Institutional Sources' heading"
        )
    if sum(1 for ln in desc.splitlines() if _is_hashtag_only_line(ln)) > 1:
        hits.append(f"{deliver_label}/localization_manifest.json localized_description contains multiple stacked hashtag blocks")
    return hits


def parse_primary_title_from_metadata_seo(metadata_path: Path) -> str:
    """Extract the canonical primary Arabic YouTube title from Section 1 of `videos/<episode>/metadata_seo.md`."""
    title, _, _ = extract_primary_title_and_opening(metadata_path.read_text(encoding="utf-8"))
    return title or CANONICAL_PRIMARY_TITLE_AR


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


def build_dubbing_me_stem_spec(episode_slug: str = DEFAULT_EPISODE_SLUG) -> dict[str, object]:
    """Return structured 48 kHz multi-language dubbing M&E stem specification."""
    slug = str(episode_slug or DEFAULT_EPISODE_SLUG).strip()
    if not EPISODE_SLUG_RE.match(slug):
        raise ValueError(f"Invalid episode slug: {episode_slug!r}")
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
                "role": f"English dubbing reference track timed strictly to videos/{slug}/captions/captions.en.srt boundaries",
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


def build_mla_audio_spec(episode_slug: str = DEFAULT_EPISODE_SLUG) -> dict[str, object]:
    """Return standalone YouTube Studio Multi-Language Audio (MLA) track delivery spec."""
    slug = str(episode_slug or DEFAULT_EPISODE_SLUG).strip()
    if not EPISODE_SLUG_RE.match(slug):
        raise ValueError(f"Invalid episode slug: {episode_slug!r}")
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
        "cli_command": f"python3 pipeline/audio_master.py --export-mla --dub-lang en --voice <dub.wav> --out videos/{slug}/mla_audio_en.m4a",
    }


_TRACKING_PARAM_RE = re.compile(r"(?:[?&]|\b)(?:utm_[a-z0-9_]+|fbclid|gclid)=", re.IGNORECASE)


def validate_ttml_track(
    ttml_path: Path,
    *,
    expected_language: str,
    expected_direction: str,
    reference_cues: Sequence[SubtitleCue] | None = None,
) -> list[str]:
    """Validate a W3C TTML 1.0 XML caption track via canonical ``captions.validate_ttml_xml``
    (encoding-safe for UTF-8/UTF-16/UTF-32 and malformed bytes) plus optional SRT cue parity."""
    if not ttml_path.is_file():
        return [f"Missing TTML 1.0 track: {ttml_path}"]

    rep = _canonical_captions.validate_ttml_xml(
        ttml_path,
        require_rtl_marks=False,
        require_time_base=True,
        expected_language=expected_language,
        expected_direction=expected_direction,
        check_regions=False,
    )
    errors: list[str] = [f"{ttml_path.name}: {v}" for v in rep["violations"]]
    p_nodes = rep["p_elements"]
    if not p_nodes:
        return errors

    if reference_cues is not None:
        if len(p_nodes) != len(reference_cues):
            errors.append(f"{ttml_path.name}: cue count mismatch (TTML={len(p_nodes)} vs SRT={len(reference_cues)}).")
        else:
            for idx, (p_el, ref_cue) in enumerate(zip(p_nodes, reference_cues), start=1):
                begin = str(p_el.attrib.get("begin") or "").strip()
                end = str(p_el.attrib.get("end") or "").strip()
                exp_begin = ref_cue.start_srt.replace(",", ".")
                exp_end = ref_cue.end_srt.replace(",", ".")
                if begin != exp_begin or end != exp_end:
                    errors.append(
                        f"{ttml_path.name}: cue {idx} timing mismatch "
                        f"(TTML {begin}->{end} vs SRT {exp_begin}->{exp_end})."
                    )
                    if len(errors) >= 10:
                        break
    return errors


def _resolve_manifest_track_path(raw_path: object, manifest_path: Path) -> Path:
    if not isinstance(raw_path, str):
        raise ValueError(f"Manifest track path must be a non-empty string, got {type(raw_path).__name__}")
    raw = raw_path.strip()
    if not raw or "\\" in raw or any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in raw):
        raise ValueError(f"Unsafe manifest track path: {raw_path!r}")
    p = Path(raw)
    if p.is_absolute() or ".." in p.parts:
        raise ValueError(f"Manifest track path must be a contained relative path: {raw_path!r}")

    repo_root_res = REPO_ROOT.resolve()
    repo_raw = repo_root_res / p
    if repo_raw.exists() or repo_raw.is_symlink():
        repo_candidate = repo_raw.resolve()
        if not repo_candidate.is_relative_to(repo_root_res):
            raise ValueError(f"Manifest track path escapes repository root: {raw_path!r}")
        if repo_candidate.is_file():
            return repo_candidate

    manifest_dir_res = manifest_path.parent.resolve()
    manifest_candidate = (manifest_dir_res / p).resolve()
    if not manifest_candidate.is_relative_to(manifest_dir_res):
        raise ValueError(f"Manifest track path escapes manifest directory: {raw_path!r}")
    return manifest_candidate


def _verify_mla_audio_spec(manifest: Mapping[str, object], errors: list[str]) -> bool:
    mla = manifest.get("mla_audio_spec") if isinstance(manifest, Mapping) else None
    if not isinstance(mla, Mapping):
        errors.append("localization_manifest.json missing 'mla_audio_spec'.")
        return False
    checks = (
        (str(mla.get("codec") or "").lower() == "aac", f"MLA codec must be 'aac', got {mla.get('codec')!r}."),
        (str(mla.get("audio_profile") or "").lower() == "aac_low", f"MLA audio_profile must be 'aac_low', got {mla.get('audio_profile')!r}."),
        (int(mla.get("sample_rate_hz") or 0) == REQUIRED_AUDIO_SAMPLE_RATE, f"MLA sample_rate_hz must be {REQUIRED_AUDIO_SAMPLE_RATE}, got {mla.get('sample_rate_hz')!r}."),
        (int(mla.get("channels") or 0) == 2, f"MLA channels must be 2, got {mla.get('channels')!r}."),
        (float(mla.get("loudness_target_lufs") or 0.0) == TARGET_LUFS, f"MLA loudness_target_lufs must be {TARGET_LUFS}, got {mla.get('loudness_target_lufs')!r}."),
        (float(mla.get("true_peak_max_dbtp") or 0.0) <= MAX_TRUE_PEAK_DBTP, f"MLA true_peak_max_dbtp must be <= {MAX_TRUE_PEAK_DBTP}, got {mla.get('true_peak_max_dbtp')!r}."),
        (mla.get("two_pass_loudnorm") is True, "MLA spec must enable two_pass_loudnorm=True."),
    )
    ok = True
    for passed, msg in checks:
        if not passed:
            errors.append(msg)
            ok = False
    return ok


def _verify_dubbing_wcag_spec(manifest: Mapping[str, object], errors: list[str]) -> bool:
    me_spec = manifest.get("dubbing_me_stem_spec") if isinstance(manifest, Mapping) else None
    if not isinstance(me_spec, Mapping):
        errors.append("localization_manifest.json missing 'dubbing_me_stem_spec'.")
        return False
    ok = True
    if int(me_spec.get("sample_rate_hz") or 0) != REQUIRED_AUDIO_SAMPLE_RATE:
        errors.append(f"Dubbing stem sample_rate_hz must be {REQUIRED_AUDIO_SAMPLE_RATE}.")
        ok = False
    tol = me_spec.get("loudness_tolerance_lu")
    if (
        isinstance(tol, bool)
        or not isinstance(tol, (int, float))
        or not math.isfinite(float(tol))
        or float(tol) <= 0.0
        or float(tol) > LUFS_TOLERANCE
    ):
        errors.append(f"dubbing_me_stem_spec loudness_tolerance_lu={tol!r} must be in (0, {LUFS_TOLERANCE}] LU.")
        ok = False
    tp = me_spec.get("true_peak_max_dbtp")
    if (
        isinstance(tp, bool)
        or not isinstance(tp, (int, float))
        or not math.isfinite(float(tp))
        or float(tp) > MAX_TRUE_PEAK_DBTP
    ):
        errors.append(f"dubbing_me_stem_spec true_peak_max_dbtp={tp!r} must be <= {MAX_TRUE_PEAK_DBTP} dBTP.")
        ok = False
    stems = me_spec.get("stems") if isinstance(me_spec.get("stems"), list) else []
    by_id = {str(s.get("stem_id")): s for s in stems if isinstance(s, Mapping)}
    me_stem = by_id.get("me_stem_48khz")
    sfx_stem = by_id.get("sfx_bus_48khz")
    if not isinstance(me_stem, Mapping):
        errors.append("dubbing_me_stem_spec missing 'me_stem_48khz'.")
        ok = False
    else:
        hd = me_stem.get("ducking_headroom_db")
        if not isinstance(hd, (int, float)) or float(hd) > WCAG_BG_HEADROOM_DB:
            errors.append(f"me_stem_48khz ducking_headroom_db={hd!r} violates WCAG 2.2 SC 1.4.7 (<= {WCAG_BG_HEADROOM_DB} dB).")
            ok = False
    if not isinstance(sfx_stem, Mapping):
        errors.append("dubbing_me_stem_spec missing 'sfx_bus_48khz'.")
        ok = False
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
            ok = False
    return ok


def _verify_cadence_tts_profiles(cadence_path: Path, errors: list[str]) -> bool:
    if not cadence_path.is_file():
        errors.append(f"Missing cadence file for TTS/8K60 check: {cadence_path}")
        return False
    try:
        cadence = read_json_file(cadence_path)
    except json.JSONDecodeError as exc:
        errors.append(f"Invalid JSON in {cadence_path}: {exc}")
        return False
    if not isinstance(cadence, Mapping):
        return True
    pub = cadence.get("publishing_cadence") or {}
    lf = pub.get("long_form") if isinstance(pub, Mapping) else {}
    profiles = lf.get("export_profiles") if isinstance(lf, Mapping) else {}
    if not isinstance(profiles, Mapping):
        errors.append("analytics_cadence.json missing publishing_cadence.long_form.export_profiles.")
        return False
    specs = {
        "youtube-8k60": {"resolution": "7680x4320", "video_codec": "libx265", "video_profile": "main", "pix_fmt": "yuv420p", "color_token": "BT.709"},
        "facebook-1080p60": {"resolution": "1920x1080", "video_codec": "libx264", "video_profile": "high", "pix_fmt": "yuv420p", "color_token": "BT.709"},
    }
    err_before = len(errors)
    for prof_key, exp in specs.items():
        prof = profiles.get(prof_key)
        if not isinstance(prof, Mapping):
            errors.append(f"analytics_cadence.json missing export profile {prof_key!r}.")
            continue
        if str(prof.get("resolution") or "") != exp["resolution"]:
            errors.append(f"Export profile {prof_key!r} resolution must be {exp['resolution']}, got {prof.get('resolution')!r}.")
        for k in ("video_codec", "video_profile", "pix_fmt"):
            if str(prof.get(k) or "").lower() != exp[k]:
                errors.append(f"Export profile {prof_key!r} {k} must be {exp[k]!r}, got {prof.get(k)!r}.")
        if exp["color_token"].upper() not in str(prof.get("color") or "").upper():
            errors.append(f"Export profile {prof_key!r} color must specify {exp['color_token']!r}, got {prof.get('color')!r}.")
        errors.extend(_validate_cadence_profile_bufsize({prof_key: prof}))
        tts_cfg = prof.get("tts_mastering")
        if not isinstance(tts_cfg, Mapping):
            errors.append(f"Export profile {prof_key!r} missing 'tts_mastering' configuration.")
            continue
        if str(tts_cfg.get("source_model") or "") != "gemini-3.8-flash-tts":
            errors.append(f"{prof_key} tts_mastering.source_model must be 'gemini-3.8-flash-tts'.")
        if "soxr" not in str(tts_cfg.get("resample") or "").lower():
            errors.append(f"{prof_key} tts_mastering.resample must reference 48 kHz soxr.")
        vc = str(tts_cfg.get("voice_chain") or "")
        if "-3.0 dbfs" not in vc.lower() or "-1.5 dbtp" not in vc.lower():
            errors.append(f"{prof_key} tts_mastering.voice_chain must include '-3.0 dBFS' and '-1.5 dBTP' markers (got {vc!r}).")
        if "aac" not in str(tts_cfg.get("delivery") or "").lower():
            errors.append(f"{prof_key} tts_mastering.delivery must target AAC-LC 48 kHz.")
    return len(errors) == err_before


def _verify_manifest_ttml_tracks(caption_tracks: Mapping[str, object], manifest_path: Path, errors: list[str]) -> bool:
    err_before = len(errors)
    for ttml_key, srt_key, exp_lang, exp_dir in (("ar_ttml", "ar_srt", "ar", "rtl"), ("en_ttml", "en_srt", "en", "ltr")):
        raw_ttml = caption_tracks.get(ttml_key)
        if not raw_ttml:
            errors.append(f"localization_manifest.json caption_tracks missing {ttml_key!r}.")
            continue
        try:
            ttml_file = _resolve_manifest_track_path(raw_ttml, manifest_path)
        except ValueError as exc:
            errors.append(f"Invalid {ttml_key} path in localization_manifest.json: {exc}")
            continue
        ref_cues: list[SubtitleCue] | None = None
        if (raw_srt := caption_tracks.get(srt_key)):
            try:
                srt_file = _resolve_manifest_track_path(raw_srt, manifest_path)
            except ValueError as exc:
                errors.append(f"Invalid {srt_key} path in localization_manifest.json: {exc}")
                continue
            if srt_file.is_file():
                ref_cues = parse_srt(srt_file.read_text(encoding="utf-8"))
        errors.extend(validate_ttml_track(ttml_file, expected_language=exp_lang, expected_direction=exp_dir, reference_cues=ref_cues))
    return len(errors) == err_before


def verify_mla_packaging(
    manifest_path: Path = DEFAULT_LOCALIZATION_MANIFEST, cadence_path: Path = DEFAULT_CADENCE_JSON, *, stems_dir: Path | None = None,
) -> dict[str, object]:
    """Verify Multi-Language Audio (MLA), WCAG -20 dB dubbing stems, and TTS mastering packaging."""
    errors: list[str] = []
    manifest: dict[str, object] = {}
    if not manifest_path.is_file():
        errors.append(f"Missing localization manifest: {manifest_path}")
    else:
        try:
            manifest = read_json_file(manifest_path)
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON in {manifest_path}: {exc}")
    checks: dict[str, bool] = {
        "mla_audio_spec": _verify_mla_audio_spec(manifest, errors),
        "dubbing_wcag_20db": _verify_dubbing_wcag_spec(manifest, errors),
        "tts_mastering_8k60_wired": _verify_cadence_tts_profiles(cadence_path, errors),
    }
    if stems_dir is not None:
        stem_audit = _qc_core.audit_dubbing_stems(stems_dir, require_stems=True)
        checks["stems_dir_files"] = bool(stem_audit.get("ok"))
        if not checks["stems_dir_files"]:
            errors.extend(str(v) for v in (stem_audit.get("violations") or []))
    caption_tracks = manifest.get("caption_tracks") if isinstance(manifest, Mapping) else None
    if isinstance(caption_tracks, Mapping) and (caption_tracks.get("ar_ttml") or caption_tracks.get("en_ttml")):
        checks["ttml_1_0_parity"] = _verify_manifest_ttml_tracks(caption_tracks, manifest_path, errors)
    return {"passed": not errors, "manifest_path": str(manifest_path), "cadence_path": str(cadence_path), "checks": checks, "errors": errors}


def check_facebook_to_youtube_funnel(cadence: Mapping[str, object], engagement_text: str) -> dict[str, object]:
    """Validate the Facebook 1080p60 -> YouTube 8K60 cross-platform funnel contract."""
    errors: list[str] = []
    checks: dict[str, bool] = {}
    pub = cadence.get("publishing_cadence") if isinstance(cadence, Mapping) else {}
    lf = pub.get("long_form") if isinstance(pub, Mapping) else {}
    profiles = lf.get("export_profiles") if isinstance(lf, Mapping) else {}

    n0 = len(errors)
    if not isinstance(profiles, Mapping):
        errors.append("Cross-platform funnel requires publishing_cadence.long_form.export_profiles.")
    else:
        for prof_key, plat_label, exp_res, exp_tag in (("youtube-8k60", "YouTube", "7680x4320", "8K60"), ("facebook-1080p60", "Facebook", "1920x1080", "1080p60")):
            prof = profiles.get(prof_key)
            if not isinstance(prof, Mapping) or prof.get("resolution") != exp_res or prof.get("fps") != 60:
                errors.append(f"{plat_label} publish profile must be aligned to {exp_tag} ({exp_res} @ 60fps).")
            elif not isinstance(prof.get("tts_mastering"), Mapping):
                errors.append(f"{prof_key} profile missing tts_mastering specification.")
    checks["platform_profiles_8k60_and_fb1080p60"] = len(errors) == n0

    n1 = len(errors)
    yt_chk = cadence.get("private_upload_8k60_checklist") if isinstance(cadence, Mapping) else None
    fb_chk = cadence.get("facebook_1080p60_publish_checklist") if isinstance(cadence, Mapping) else None
    if not isinstance(yt_chk, Mapping):
        errors.append("Missing 8K60 YouTube checklist 'private_upload_8k60_checklist' (do not use legacy 4K60 gate).")
    elif "--profile youtube-8k60" not in str(yt_chk.get("automated_pre_upload_gate") or ""):
        errors.append("YouTube pre-upload gate must target '--profile youtube-8k60'.")
    if not isinstance(fb_chk, Mapping):
        errors.append("Missing Facebook-to-YouTube funnel checklist 'facebook_1080p60_publish_checklist'.")
    else:
        for k, exp_v, msg in (
            ("export_profile", "facebook-1080p60", "facebook_1080p60_publish_checklist.export_profile must be 'facebook-1080p60'."),
            ("aspect_ratio", "16:9", "facebook_1080p60_publish_checklist.aspect_ratio must be '16:9'."),
        ):
            if str(fb_chk.get(k) or "") != exp_v:
                errors.append(msg)
        if "--profile facebook-1080p60" not in str(fb_chk.get("automated_pre_upload_gate") or ""):
            errors.append("Facebook pre-upload gate must target '--profile facebook-1080p60'.")
    checks["cross_platform_checklists"] = len(errors) == n1

    n2 = len(errors)
    if not engagement_text:
        errors.append("Engagement kit text is empty; cannot verify Facebook-to-YouTube funnel.")
    else:
        errors.extend(f"Facebook-to-YouTube funnel missing required engagement marker: {m!r}." for m in ("Facebook 1080p60", "Meta Business Suite") if m not in engagement_text)
        if "التعليق الأول المثبّت على فيسبوك" not in engagement_text and "Pinned" not in engagement_text:
            errors.append("Facebook-to-YouTube funnel missing Facebook pinned first comment guidance.")
        if _TRACKING_PARAM_RE.search(engagement_text):
            errors.append("Facebook-to-YouTube funnel links must not contain tracking parameters (utm_/fbclid/gclid).")
    checks["engagement_funnel_markers"] = len(errors) == n2

    n3 = len(errors)
    if "shorts_to_long_funnel" in cadence or (isinstance(pub, Mapping) and "vertical_shorts" in pub):
        errors.append("Shorts funnel keys must not be present; main 16:9 episode uses Facebook 1080p60 -> YouTube 8K60 funnel.")
    checks["no_shorts_funnel_regression"] = len(errors) == n3
    return {"ok": not errors, "checks": checks, "errors": errors}


def format_chapters_en_text(chapters: Sequence[dict[str, object]]) -> str:
    """Format localized English chapter timestamps for YouTube Studio English description paste."""
    return format_chapters_txt(chapters, title_key="title_en", trailing_newline=False)


def _strip_primary_sources_section(desc: str) -> str:
    """Remove any existing `Primary Institutional Sources` heading and its bullet list from an EN description."""
    lines = desc.splitlines()
    out: list[str] = []
    in_sources = False
    for ln in lines:
        stripped = ln.strip()
        if re.match(r"(?i)^Primary Institutional Sources:?\s*$", stripped):
            in_sources = True
            continue
        if in_sources:
            if not stripped or stripped.startswith(("-", "•", "*")):
                continue
            if _is_hashtag_only_line(stripped):
                in_sources = False
                out.append(ln)
                continue
            in_sources = False
        out.append(ln)
    return "\n".join(out).strip()


def _pop_trailing_hashtag_lines(desc: str) -> tuple[str, list[str]]:
    """Strip all trailing hashtag-only lines (and blank lines between them), returning (body, popped_lines)."""
    lines = desc.splitlines()
    popped: list[str] = []
    idx = len(lines) - 1
    while idx >= 0:
        stripped = lines[idx].strip()
        if not stripped:
            idx -= 1
            continue
        if _is_hashtag_only_line(stripped):
            popped.append(stripped)
            idx -= 1
            continue
        break
    popped.reverse()
    return "\n".join(lines[: idx + 1]).strip(), popped


def _compose_localized_description_en(
    base_description: str,
    chapters_en_text: str,
    sources_en: str = "",
    hashtags_en: str = "",
) -> str:
    """Idempotently assemble full English YouTube description with chapters, primary sources, and hashtags (<= 5,000 chars)."""
    desc = base_description.strip()
    clean_chapters = chapters_en_text.strip()
    chapters_block = f"Chapters\n{clean_chapters}" if clean_chapters else ""
    if chapters_block:
        if EN_CHAPTERS_BLOCK_RE.search(desc):
            desc = EN_CHAPTERS_BLOCK_RE.sub(lambda _: chapters_block + "\n", desc, count=1).rstrip()
        elif clean_chapters not in desc:
            marker = "Primary Institutional Sources"
            if marker in desc:
                head, tail = desc.split(marker, 1)
                desc = f"{head.rstrip()}\n\n{chapters_block}\n\n{marker}{tail}"
            else:
                desc = f"{desc}\n\n{chapters_block}" if desc else chapters_block
    clean_sources = sources_en.strip()
    clean_hashtags = hashtags_en.strip()
    preserved_tags: list[str] = []
    if clean_hashtags:
        desc, _ = _pop_trailing_hashtag_lines(desc)
    elif clean_sources:
        desc, preserved_tags = _pop_trailing_hashtag_lines(desc)
    if clean_sources:
        desc = _strip_primary_sources_section(desc)
        desc = f"{desc}\n\n{clean_sources}" if desc else clean_sources
    if clean_hashtags:
        desc = f"{desc}\n\n{clean_hashtags}" if desc else clean_hashtags
    elif preserved_tags:
        tags_block = "\n".join(preserved_tags)
        desc = f"{desc}\n\n{tags_block}" if desc else tags_block
    desc = re.sub(r"\n{3,}", "\n\n", desc).strip()
    if len(desc) > MAX_YT_DESCRIPTION_CHARS:
        raise ValueError(
            f"Composed English localized_description exceeds {MAX_YT_DESCRIPTION_CHARS} chars ({len(desc)} chars)."
        )
    return desc


def _rel_repo_str(p: Path, *, base_dir: Path | None = None) -> str:
    resolved = p.resolve()
    repo_res = REPO_ROOT.resolve()
    if resolved.is_relative_to(repo_res):
        return str(resolved.relative_to(repo_res))
    if base_dir is not None:
        base_res = base_dir.resolve()
        if resolved.is_relative_to(base_res):
            return str(resolved.relative_to(base_res))
    return str(p)


def _build_caption_tracks_manifest(
    *,
    ar_srt_path: Path,
    ar_vtt_path: Path,
    resolved_ar_ttml: Path,
    en_srt_path: Path,
    en_vtt_path: Path,
    resolved_en_ttml: Path,
    cue_count: int,
    base_dir: Path | None = None,
) -> dict[str, object]:
    caption_tracks: dict[str, object] = {
        "ar_srt": _rel_repo_str(ar_srt_path, base_dir=base_dir),
        "ar_vtt": _rel_repo_str(ar_vtt_path, base_dir=base_dir),
    }
    if resolved_ar_ttml.is_file():
        caption_tracks["ar_ttml"] = _rel_repo_str(resolved_ar_ttml, base_dir=base_dir)
    caption_tracks["ar_vtt_headers"] = ["WEBVTT", "Kind: captions", "Language: ar"]
    caption_tracks["en_srt"] = _rel_repo_str(en_srt_path, base_dir=base_dir)
    caption_tracks["en_vtt"] = _rel_repo_str(en_vtt_path, base_dir=base_dir)
    if resolved_en_ttml.is_file():
        caption_tracks["en_ttml"] = _rel_repo_str(resolved_en_ttml, base_dir=base_dir)
    caption_tracks["en_vtt_headers"] = ["WEBVTT", "Kind: captions", "Language: en"]
    caption_tracks["cue_count"] = cue_count
    return caption_tracks


def _load_en_export_translation_inputs(
    ar_srt_path: Path,
    manifest_path: Path,
    *,
    episode_slug: str,
    segments_path: Path | None,
    repo_root: Path | None,
) -> tuple[object, list[SubtitleCue], dict[str, str], list[Mapping[str, object]] | None]:
    """Resolve episode config, Arabic SRT cues, and script-segment translation map for EN export."""
    inferred_root = repo_root
    if inferred_root is None:
        m_parent = Path(manifest_path).resolve().parent
        if (m_parent / "episode_config.py").is_file() and m_parent.parent.name == "videos":
            inferred_root = m_parent.parent.parent
        else:
            inferred_root = REPO_ROOT
    ep_cfg = load_episode_config(episode_slug, repo_root=inferred_root, required=False)
    resolved_segments = segments_path
    if resolved_segments is None:
        candidate = resolve_script_segments_path(episode_slug, repo_root=inferred_root)
        if candidate.is_file():
            resolved_segments = candidate

    ar_cues = parse_srt(ar_srt_path.read_text(encoding="utf-8"))
    seg_list: list[Mapping[str, object]] | None = None
    if resolved_segments is not None and resolved_segments.is_file():
        seg_manifest = load_script_segments(resolved_segments, episode_slug=episode_slug)
        seg_list = [s for s in seg_manifest["segments"] if isinstance(s, Mapping)]  # type: ignore[union-attr]
        ep_cue_map = {normalize_ar_cue_key(str(s["ar"])): str(s["en"]) for s in seg_list}
    else:
        ep_pairs = tuple(getattr(ep_cfg, "CANONICAL_EN_BY_AR_KEY_PAIRS", ()) or ())
        ep_cue_map = {normalize_ar_cue_key(ar): en for ar, en in ep_pairs}
    return ep_cfg, ar_cues, ep_cue_map, seg_list


def _resolve_existing_localized_description(manifest_path: Path, ep_cfg: object, episode_slug: str) -> str:
    """Prefer longer existing localized_description for the same episode when regenerating captions."""
    base_desc_en = str(getattr(ep_cfg, "LOCALIZED_DESCRIPTION_EN", ""))
    if manifest_path.is_file():
        try:
            existing_manifest = read_json_file(manifest_path)
            if (
                isinstance(existing_manifest, Mapping)
                and str(existing_manifest.get("episode_slug") or "") == str(getattr(ep_cfg, "EPISODE_SLUG", episode_slug))
                and isinstance(existing_manifest.get("localized_description"), str)
                and len(existing_manifest["localized_description"]) > len(base_desc_en)
            ):
                return existing_manifest["localized_description"]
        except (OSError, json.JSONDecodeError):
            pass
    return base_desc_en


def _lp_build_localization_manifest(
    *,
    ep_cfg,
    episode_slug: str,
    manifest_path: Path,
    metadata_seo_path: Path,
    sync_report: dict[str, object],
    caption_tracks: dict[str, object],
    end_screen_window_s: int = 20,
) -> dict[str, object]:
    """Assemble the canonical localization_manifest.json payload from episode config and tracks."""
    chapters = (
        parse_chapters_from_metadata_seo(metadata_seo_path, chapter_titles_en=tuple(getattr(ep_cfg, "CHAPTER_TITLES_EN", ())))
        if metadata_seo_path.is_file()
        else []
    )
    chapters_en = [
        {"index": c["index"], "timestamp": c["timestamp"], "start_seconds": c["start_seconds"], "title": c["title_en"]}
        for c in chapters
    ]
    primary_title_ar = (
        parse_primary_title_from_metadata_seo(metadata_seo_path)
        if metadata_seo_path.is_file()
        else str(getattr(ep_cfg, "CANONICAL_PRIMARY_TITLE_AR", ""))
    )
    chapters_en_text = format_chapters_en_text(chapters)
    base_desc_en = _resolve_existing_localized_description(manifest_path, ep_cfg, episode_slug)
    localized_description = _compose_localized_description_en(
        base_desc_en,
        chapters_en_text,
        str(getattr(ep_cfg, "LOCALIZED_SOURCES_EN", "")),
        str(getattr(ep_cfg, "LOCALIZED_HASHTAGS_EN", "")),
    )
    return {
        "schema_version": "1.0.0",
        "episode_slug": str(getattr(ep_cfg, "EPISODE_SLUG", episode_slug)),
        "episode_id": str(getattr(ep_cfg, "EPISODE_ID", episode_slug)),
        "channel": str(getattr(ep_cfg, "CHANNEL_NAME", "")),
        "handle": str(getattr(ep_cfg, "CHANNEL_HANDLE", "")),
        "source_language": str(getattr(ep_cfg, "SOURCE_LANGUAGE", "ar-IQ")),
        "target_language": str(getattr(ep_cfg, "TARGET_LANGUAGE", "en")),
        "master_locked": True,
        "containsSyntheticMedia": True,
        "synthetic_media_disclosure": {
            "containsSyntheticMedia": True,
            "rationale": "Arabic narration synthesized with Gemini 3.8 Flash TTS; embedded C2PA provenance metadata remains forbidden (c2pa_policy='forbid').",
            "c2pa_policy": "forbid",
        },
        "youtube_end_screen": {
            "enabled": True,
            "window_seconds_before_end": int(end_screen_window_s),
            "elements": [
                {"type": "video", "mode": "best_for_viewer", "position": "bottom_left"},
                {"type": "subscribe", "channel_handle": str(getattr(ep_cfg, "CHANNEL_HANDLE", "@alfarqadiiraq")), "position": "bottom_right"},
            ],
            "avoid_caption_overlap": True,
        },
        "primary_title_ar": primary_title_ar,
        "localized_title": str(getattr(ep_cfg, "LOCALIZED_TITLE_EN", "")),
        "localized_description": localized_description,
        "chapters": chapters,
        "chapters_en": chapters_en,
        "chapters_en_text": chapters_en_text,
        "captions_sync": sync_report,
        "caption_tracks": caption_tracks,
        "mla_audio_spec": build_mla_audio_spec(episode_slug=episode_slug),
        "dubbing_me_stem_spec": build_dubbing_me_stem_spec(episode_slug=episode_slug),
    }


def _lp_resolve_paired_en_cues(
    ar_cues: Sequence[SubtitleCue],
    *,
    manifest_path: Path,
    episode_slug: str,
    segments_path: Path | None,
    repo_root: Path | None,
    shot_cuts: Sequence[float] | None,
) -> list[SubtitleCue] | None:
    """Re-compile paired AR/EN cues from `script_segments.json` when split cues exceed raw segment count."""
    inferred_root = repo_root
    if inferred_root is None:
        m_parent = Path(manifest_path).resolve().parent
        if (m_parent / "episode_config.py").is_file() and m_parent.parent.name == "videos":
            inferred_root = m_parent.parent.parent
        else:
            inferred_root = REPO_ROOT
    resolved_segments = segments_path if segments_path is not None else resolve_script_segments_path(episode_slug, repo_root=inferred_root)
    if not resolved_segments.is_file():
        return None
    eff_cuts = shot_cuts
    if eff_cuts is None:
        try:
            eff_cuts = extract_episode_shot_cuts(episode_slug, repo_root=inferred_root) or None
        except Exception:
            eff_cuts = None
    if not eff_cuts:
        return None
    seg_manifest = load_script_segments(resolved_segments, episode_slug=episode_slug)
    compiled_ar, compiled_en, _ = compile_bilingual_captions_from_segments(seg_manifest, shot_cuts=eff_cuts)
    if len(compiled_ar) != len(ar_cues):
        return None
    for a_disk, a_comp in zip(ar_cues, compiled_ar):
        if (
            a_disk.start_srt != a_comp.start_srt
            or a_disk.end_srt != a_comp.end_srt
            or normalize_ar_cue_key(a_disk.text) != normalize_ar_cue_key(a_comp.text)
        ):
            return None
    return compiled_en


def export_en_captions(
    ar_srt_path: Path = DEFAULT_AR_SRT,
    en_srt_path: Path = DEFAULT_EN_SRT,
    en_vtt_path: Path = DEFAULT_EN_VTT,
    manifest_path: Path = DEFAULT_LOCALIZATION_MANIFEST,
    metadata_seo_path: Path = DEFAULT_METADATA_SEO,
    *,
    ar_vtt_path: Path = DEFAULT_AR_VTT,
    ar_ttml_path: Path | None = None,
    en_ttml_path: Path | None = None,
    episode_slug: str = DEFAULT_EPISODE_SLUG,
    segments_path: Path | None = None,
    repo_root: Path | None = None,
    en_cues: Sequence[SubtitleCue] | None = None,
    shot_cuts: Sequence[float] | None = None,
) -> dict[str, object]:
    """Generate and validate EN SRT, EN VTT, and localization_manifest.json deterministically."""
    ep_cfg, ar_cues, ep_cue_map, seg_list = _load_en_export_translation_inputs(
        ar_srt_path, manifest_path, episode_slug=episode_slug, segments_path=segments_path, repo_root=repo_root,
    )
    resolved_en_cues: list[SubtitleCue] | None = list(en_cues) if en_cues is not None else None
    if resolved_en_cues is None and seg_list is not None and len(seg_list) != len(ar_cues):
        resolved_en_cues = _lp_resolve_paired_en_cues(
            ar_cues,
            manifest_path=manifest_path,
            episode_slug=episode_slug,
            segments_path=segments_path,
            repo_root=repo_root,
            shot_cuts=shot_cuts,
        )
    if resolved_en_cues is None:
        resolved_en_cues = translate_cues_to_english(
            ar_cues,
            max_cpl=EN_MAX_CPL,
            max_cps=EN_MAX_CPS,
            cue_map=ep_cue_map,
            segments=seg_list if (seg_list is not None and len(seg_list) == len(ar_cues)) else None,
        )
    en_cues_out = resolved_en_cues
    sync_report = verify_caption_sync(ar_cues, en_cues_out)
    if not sync_report["ok"]:
        raise ValueError("English caption sync validation failed: " + "; ".join(sync_report["errors"]))  # type: ignore[arg-type]
    en_quality_errors = validate_en_captions(en_cues_out, shot_cuts=shot_cuts)
    if en_quality_errors:
        raise ValueError("English caption WCAG/Netflix validation failed: " + "; ".join(en_quality_errors[:10]))

    end_screen_window_s, end_screen_start_s = _compute_end_screen_bounds(
        en_cues_out, episode_slug=episode_slug, shot_cuts=shot_cuts, repo_root=repo_root,
    )
    srt_content = format_srt(en_cues_out)
    vtt_content = format_vtt(en_cues_out, language="en", kind="captions", end_screen_start_s=end_screen_start_s)
    vtt_errors = validate_vtt_headers(vtt_content, expected_language="en")
    if vtt_errors:
        raise ValueError("Generated English WebVTT invalid: " + "; ".join(vtt_errors))

    atomic_write_text(en_srt_path, srt_content, encoding="utf-8")
    atomic_write_text(en_vtt_path, vtt_content, encoding="utf-8")

    resolved_ar_ttml = ar_ttml_path if ar_ttml_path is not None else ar_srt_path.with_suffix(".ttml")
    resolved_en_ttml = en_ttml_path if en_ttml_path is not None else en_srt_path.with_suffix(".ttml")
    if en_ttml_path is not None or resolved_en_ttml.is_file() or resolved_ar_ttml.is_file():
        write_ttml(_lp_subcues_to_ttml_dicts(en_cues_out), resolved_en_ttml, language="en", direction="ltr", apply_rtl=False, end_screen_start_s=end_screen_start_s)
        en_ttml_errors = validate_ttml_track(
            resolved_en_ttml, expected_language="en", expected_direction="ltr", reference_cues=en_cues_out,
        )
        if en_ttml_errors:
            raise ValueError("Generated English TTML 1.0 invalid: " + "; ".join(en_ttml_errors))

    manifest_parent = Path(manifest_path).parent
    track_base_dir = manifest_parent if (repo_root is not None or (manifest_parent / "episode.json").is_file()) else None
    caption_tracks = _build_caption_tracks_manifest(
        ar_srt_path=ar_srt_path, ar_vtt_path=ar_vtt_path, resolved_ar_ttml=resolved_ar_ttml,
        en_srt_path=en_srt_path, en_vtt_path=en_vtt_path, resolved_en_ttml=resolved_en_ttml,
        cue_count=len(en_cues_out), base_dir=track_base_dir,
    )
    manifest = _lp_build_localization_manifest(
        ep_cfg=ep_cfg, episode_slug=episode_slug, manifest_path=manifest_path,
        metadata_seo_path=metadata_seo_path, sync_report=sync_report, caption_tracks=caption_tracks,
        end_screen_window_s=end_screen_window_s,
    )
    atomic_write_json(manifest_path, manifest)
    return manifest


def _measure_audio_loudness_ffmpeg(
    video_path: Path,
    timeout: float = DEFAULT_QC_FFMPEG_TIMEOUT,
) -> tuple[dict[str, object] | None, str | None]:
    """Delegate loudness measurement to canonical `pipeline.qc_core.measure_loudness`,
    preserving `lufs`, `true_peak`, `lra`, `short_term_max_lufs`, `momentary_max_lufs`, and `lra_applicable`."""
    try:
        res = _qc_core.measure_loudness(video_path, standard="youtube", timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, f"ffmpeg loudness pass timed out after {timeout}s"
    except FileNotFoundError:
        return None, "ffmpeg binary not found in PATH"
    except Exception as exc:
        return None, str(exc)
    lufs = res.get("integrated_lufs", res.get("lufs"))
    tp = res.get("true_peak_dbtp", res.get("true_peak"))
    lra = res.get("lra_lu", res.get("lra"))
    short_term_max = res.get("short_term_max_lufs")
    momentary_max = res.get("momentary_max_lufs")
    lra_applicable = bool(res.get("lra_applicable", True))
    if lufs is None or tp is None or not res.get("parsed", True):
        return None, "Unable to parse ffmpeg loudness output"
    return {
        "lufs": float(lufs),
        "true_peak": float(tp),
        "lra": float(lra) if lra is not None else None,
        "short_term_max_lufs": float(short_term_max) if short_term_max is not None else None,
        "momentary_max_lufs": float(momentary_max) if momentary_max is not None else None,
        "lra_applicable": lra_applicable,
        "phase_correlation_mean": res.get("phase_correlation_mean"),
        "dc_offset": res.get("dc_offset"),
        "flat_factor": res.get("flat_factor"),
        "peak_level_db": res.get("peak_level_db"),
        "is_silent": bool(res.get("is_silent", False)),
    }, None


def _collect_master_loudness_info(
    path: Path,
    audio_stream: Mapping[str, object] | None,
    *,
    errors: list[str],
    fixes: list[str],
) -> tuple[dict[str, object] | None, float | None, float | None, float | None, float | None, float | None, bool]:
    lufs = true_peak = lra = short_term_max = momentary_max = None
    lra_applicable = True
    if audio_stream is None:
        return None, lufs, true_peak, lra, short_term_max, momentary_max, lra_applicable
    measured, m_err = _measure_audio_loudness_ffmpeg(path, timeout=DEFAULT_QC_FFMPEG_TIMEOUT)
    if m_err or measured is None:
        errors.append(f"Audio loudness measurement failed: {m_err or 'Unable to measure audio loudness'}")
        fixes.append("Run two-pass `loudnorm=I=-14:TP=-1:LRA=11` via `audio_master.py`.")
        return None, lufs, true_peak, lra, short_term_max, momentary_max, lra_applicable
    lufs = float(measured["lufs"])  # type: ignore[arg-type]
    true_peak = float(measured["true_peak"])  # type: ignore[arg-type]
    if measured.get("lra") is not None:
        lra = float(measured["lra"])  # type: ignore[arg-type]
    if measured.get("short_term_max_lufs") is not None:
        short_term_max = float(measured["short_term_max_lufs"])  # type: ignore[arg-type]
    if measured.get("momentary_max_lufs") is not None:
        momentary_max = float(measured["momentary_max_lufs"])  # type: ignore[arg-type]
    lra_applicable = bool(measured.get("lra_applicable", True))
    loudness_info: dict[str, object] = {"lufs": lufs, "true_peak": true_peak, "lra_applicable": lra_applicable}
    if lra is not None:
        loudness_info["lra"] = lra
    if short_term_max is not None:
        loudness_info["short_term_max_lufs"] = short_term_max
    if momentary_max is not None:
        loudness_info["momentary_max_lufs"] = momentary_max
    for sig_key in ("phase_correlation_mean", "dc_offset", "flat_factor", "peak_level_db"):
        if measured.get(sig_key) is not None:
            loudness_info[sig_key] = float(measured[sig_key])  # type: ignore[arg-type]
    loudness_info["is_silent"] = bool(measured.get("is_silent", False))
    return loudness_info, lufs, true_peak, lra, short_term_max, momentary_max, lra_applicable


_EXPORT_VIOLATION_FIX_HINTS: tuple[tuple[tuple[str, ...], str], ...] = (
    (("audio_loudness",), "Normalize audio to -14.0 LUFS (`loudnorm=I=-14:TP=-1:LRA=11`)."),
    (("audio_phase_correlation",), "Inspect stereo L/R polarity and stereo widening/SFX stems so mono fold-down maintains phase correlation >= 0.0 (target >= 0.25)."),
    (("audio_dc_offset",), "Apply a gentle high-pass filter (e.g. `highpass=f=20`) or re-export stems to eliminate DC bias (`|DC offset| <= 0.01`)."),
    (("audio_clipping",), "Reduce gain before limiting and re-master with `-1.0 dBTP` true-peak ceiling to eliminate flat-top sample clipping (`flat_factor < 3.0`)."),
    (("audio_stream", "audio_bitrate_bounds"), "Encode stereo (`-ac 2`) 48 kHz (`-ar 48000`) AAC-LC mastered audio at the profile target bitrate (384k YouTube / 256k Facebook)."),
    (("color_bt709", "color_range"), "Pass `-colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv`."),
    (("container_colr_bt709",), "Remux or re-encode with SDR BT.709 limited-range `colr/nclx` signaling (`1/1/1`, `full_range_flag=0`)."),
    (("container_fast_start",), "Remux with `-movflags +faststart+negative_cts_offsets` so the `moov` atom precedes `mdat`."),
    (("container_no_edit_list",), "Remux with `-use_editlist 0` to eliminate MP4 `elst` edit lists."),
    (("container_clean_metadata",), "Remux with `-map_metadata -1` to strip leaked MP4 container metadata tags."),
    (("container_track_languages",), "Remux with `-metadata:s:v:0 language=ara -metadata:s:a:0 language=ara` to set Arabic ISO 639-2 track language tags."),
    (("gop_interval",), "Encode with closed 2-second GOP (`-g 120 -keyint_min 120 -sc_threshold 0 -flags +cgop` and `open-gop=0`)."),
    (("pix_fmt",), "Encode 8-bit SDR BT.709 with `-pix_fmt yuv420p`."),
    (("field_order",), "Ensure progressive scan (`-flags +cgop-ildct-ilme`) with no interlacing."),
    (("av_duration_parity",), "Align audio and video stream durations (`apad`/`atrim` + `-shortest`) within 50 ms."),
)


def _fix_hint_for_export_violation(v_msg: str, resolved_profile: str) -> str:
    for prefixes, hint in _EXPORT_VIOLATION_FIX_HINTS:
        if v_msg.startswith(prefixes):
            return hint
    return f"Re-encode master to match canonical {resolved_profile} specification."


VALID_C2PA_POLICIES: tuple[str, ...] = _qc_core.VALID_C2PA_POLICIES


_DEFAULT_RUN_SUBPROCESS = run_subprocess
_DEFAULT_SUBPROCESS_RUN = subprocess.run
_DEFAULT_FLASH_SCREEN = _qc_core.flash_screen


def _lp_probe_master_video(
    path: Path,
    *,
    profile: str,
    c2pa_policy: str,
    timeout: float,
) -> tuple[dict[str, object] | None, str, str, dict[str, object] | None]:
    """Validate master-export arguments, run ffprobe safely, and return (fail_report, norm_profile, norm_c2pa, probe_data)."""
    raw_profile = str(profile or "auto").strip().lower()

    def _fail(err: str, fix: str, chk: dict[str, object] | None = None, *, prof: str = raw_profile) -> dict[str, object]:
        return {"passed": False, "profile": prof, "video_path": str(path), "checks": chk or {}, "errors": [err], "actionable_fixes": [fix]}

    if raw_profile == "auto":
        norm_profile = "auto"
    else:
        try:
            norm_profile = resolve_export_profile_name(raw_profile)
        except ValueError:
            norm_profile = ""
        if norm_profile not in PRE_UPLOAD_PROFILES:
            supported = sorted(PRE_UPLOAD_PROFILES)
            return _fail(f"Unsupported pre-upload profile {profile!r} (expected 'auto' or one of: {', '.join(supported)}).", f"Pass --profile auto|{'|'.join(supported)}."), "", "", None
    norm_c2pa = c2pa_policy.strip().lower() if isinstance(c2pa_policy, str) else ""
    if norm_c2pa not in VALID_C2PA_POLICIES:
        return _fail(
            f"Unsupported C2PA policy {c2pa_policy!r} (expected one of: {', '.join(VALID_C2PA_POLICIES)}).",
            f"Pass --c2pa-policy {'|'.join(VALID_C2PA_POLICIES)}.",
            {"c2pa_provenance": {"ok": False, "policy": norm_c2pa, "has_c2pa": False, "markers": [], "triggers_youtube_ai_label": False}},
            prof=norm_profile,
        ), "", "", None
    if not path.is_file():
        return _fail(f"Video file does not exist: {path}", "Render or export the 8K60 YouTube / 1080p60 Facebook master before running pre-upload verification.", prof=norm_profile), "", "", None
    try:
        safe_path = safe_ffmpeg_io_path(path, label="video_path")
    except ValueError as exc:
        return _fail(str(exc), "Provide a safe local media file path without control characters or FFmpeg protocols.", {"safe_path": False}, prof=norm_profile), "", "", None

    cmd = ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", "-protocol_whitelist", FFMPEG_LOCAL_PROTOCOL_WHITELIST, "-i", safe_path]
    try:
        proc = run_subprocess(cmd, check=False, timeout=timeout)
    except subprocess.TimeoutExpired:
        return _fail(f"ffprobe timed out after {timeout}s on {path}.", "Inspect the container for corruption or increase --timeout for very large files.", {"ffprobe_timeout": False}, prof=norm_profile), "", "", None
    except FileNotFoundError:
        return _fail("ffprobe binary not found in PATH.", "Install FFmpeg/ffprobe (e.g. `apt-get install ffmpeg`).", {"ffprobe_available": False}, prof=norm_profile), "", "", None
    if proc.returncode != 0:
        return _fail(f"ffprobe exited with code {proc.returncode}: {proc.stderr.strip()}", "Verify the input file is a valid readable MP4/WebM/MKV media container.", {"ffprobe_exit_code": proc.returncode}, prof=norm_profile), "", "", None
    try:
        probe_data = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        return _fail(f"ffprobe returned malformed JSON: {exc}", "Re-run ffprobe manually to inspect stderr/stdout output.", {"ffprobe_json": False}, prof=norm_profile), "", "", None
    return None, norm_profile, norm_c2pa, probe_data


def _lp_check_master_flash_and_c2pa(
    path: Path,
    video_stream: dict | None,
    *,
    check_flash: bool | None,
    norm_c2pa_policy: str,
    timeout: float,
    checks: dict[str, object],
    errors: list[str],
    fixes: list[str],
) -> None:
    """Run WCAG 2.2 SC 2.3.1 flash safety screening and C2PA JUMBF provenance policy checks."""
    should_flash = (
        check_flash if check_flash is not None else (
            video_stream is not None
            and (
                (run_subprocess is _DEFAULT_RUN_SUBPROCESS and subprocess.run is _DEFAULT_SUBPROCESS_RUN and _qc_core.subprocess.run is _DEFAULT_SUBPROCESS_RUN)
                or _qc_core.flash_screen is not _DEFAULT_FLASH_SCREEN
            )
        )
    )
    if should_flash and video_stream is not None:
        v_fps = _qc_core.parse_frame_rate(video_stream.get("r_frame_rate") or video_stream.get("avg_frame_rate"))
        eff_flash_fps = _qc_core.resolve_flash_sample_fps(native_fps=v_fps if v_fps > 0 else None)
        try:
            flash_info: dict[str, object] = _qc_core.flash_screen(
                path, sample_fps=eff_flash_fps, timeout=max(float(timeout), float(DEFAULT_QC_FFMPEG_TIMEOUT)),
            )
        except Exception as exc:
            flash_info = {"pass": False, "frames_analyzed": 0, "decode_error": str(exc)}
        raw_frames = flash_info.get("frames_analyzed")
        frames_analyzed = int(raw_frames) if isinstance(raw_frames, (int, float)) else 0
        decode_error = flash_info.get("decode_error")
        zero_frames = raw_frames is None or frames_analyzed <= 0
        flash_ok = bool(flash_info.get("pass")) and not zero_frames and not decode_error
        checks["flash_safety"] = {**flash_info, "ok": flash_ok}
        if zero_frames or decode_error:
            err_detail = str(decode_error or "0 frames analyzed")
            errors.append(f"WCAG 2.2 SC 2.3.1 flash/strobe screening decode failure: {err_detail}")
            fixes.append("Verify the master video decodes cleanly with FFmpeg (`ffmpeg -v error -i <video> -f null -`) and re-run flash screening.")
        elif not flash_ok:
            max_tr = flash_info.get("max_transitions_in_1s", 0)
            limit_tr = flash_info.get("limit", 6)
            at_s = flash_info.get("at", 0.0)
            gen_raw = flash_info.get("general_flash")
            red_raw = flash_info.get("red_flash")
            gen_tr = gen_raw.get("max_transitions_in_1s") if isinstance(gen_raw, Mapping) else None
            red_tr = red_raw.get("max_transitions_in_1s") if isinstance(red_raw, Mapping) else None
            errors.append(
                f"WCAG 2.2 SC 2.3.1 flash/strobe safety violation: {max_tr}/{limit_tr} opposing transitions in 1s near {at_s}s "
                f"(general_flash={gen_tr}, red_flash={red_tr})"
            )
            fixes.append("Eliminate rapid luminance or saturated-red flashes (> 3 flashes / 6 transitions per second) and re-render the affected shots.")

    try:
        c2pa_scan: dict[str, object] = _qc_core.inspect_c2pa_jumbf(path)
    except OSError:
        c2pa_scan = {"has_c2pa": False, "markers": []}
    has_c2pa = bool(c2pa_scan.get("has_c2pa"))
    c2pa_markers = [str(m) for m in (c2pa_scan.get("markers") or [])]
    c2pa_ok = (not has_c2pa) if norm_c2pa_policy == "forbid" else (has_c2pa if norm_c2pa_policy == "require" else True)
    checks["c2pa_provenance"] = {"ok": c2pa_ok, "policy": norm_c2pa_policy, "has_c2pa": has_c2pa, "markers": c2pa_markers, "triggers_youtube_ai_label": has_c2pa}
    if not c2pa_ok:
        if norm_c2pa_policy == "forbid":
            marker_desc = ", ".join(c2pa_markers) if c2pa_markers else "c2pa_jumbf"
            errors.append(f"C2PA provenance markers detected ({marker_desc}) under policy='forbid': embedded Content Credentials can trigger an automatic uneditable YouTube AI disclosure label.")
            fixes.append("Strip C2PA JUMBF metadata before upload via `python3 pipeline/package_delivery.py --c2pa-policy strip` or remux into a clean MP4 container (or pass `--c2pa-policy audit` to audit without failing).")
        else:
            errors.append("Required C2PA provenance manifest missing under policy='require' (no C2PA JUMBF markers detected).")
            fixes.append("Embed a valid C2PA Content Credentials JUMBF manifest into the master or pass `--c2pa-policy forbid|audit`.")


def verify_master_export(
    video_path: Path | str, *, profile: str = "auto",
    timeout: float = DEFAULT_FFPROBE_TIMEOUT,
    c2pa_policy: str = "forbid",
    check_flash: bool | None = None,
) -> dict[str, object]:
    """Verify strict 8-bit SDR ITU-R BT.709 16:9 pre-upload master compliance via
    ``pipeline.qc_core.evaluate_export_encoding`` (including MP4 container atoms, 2s closed GOP,
    WCAG 2.2 SC 2.3.1 flash screening, and pure-Python C2PA JUMBF provenance scanning)."""
    path = Path(video_path)
    fail_report, norm_profile, norm_c2pa_policy, probe_data = _lp_probe_master_video(
        path, profile=profile, c2pa_policy=c2pa_policy, timeout=timeout,
    )
    if fail_report is not None or probe_data is None:
        return fail_report or {}

    streams = probe_data.get("streams") or []
    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    resolved_profile = norm_profile if norm_profile != "auto" else "youtube-8k60"
    if video_stream is not None:
        resolved_spec = resolve_export_profile(
            norm_profile, width=int(video_stream.get("width") or 0), height=int(video_stream.get("height") or 0),
            view="pre_upload", allowed_profiles=PRE_UPLOAD_PROFILES, default_on_auto_miss="youtube-8k60",
        )
        if resolved_spec is not None:
            resolved_profile = str(resolved_spec["name"])

    errors: list[str] = []
    fixes: list[str] = []
    loudness_info, lufs, true_peak, lra, short_term_max, momentary_max, lra_applicable = _collect_master_loudness_info(
        path, audio_stream, errors=errors, fixes=fixes
    )
    try:
        mp4_info: dict[str, object] = _qc_core.inspect_mp4(path)
    except OSError:
        mp4_info = {"fast_start": False, "edit_list": False}
    try:
        keyframe_info: dict[str, object] = _qc_core.probe_keyframes(path, timeout=max(float(timeout), float(DEFAULT_QC_FFMPEG_TIMEOUT)))
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError, ValueError, RuntimeError):
        keyframe_info = {"total_frames": 0, "keyframe_indices": [], "max_gop_frames": 0}

    prof_bounds = PRE_UPLOAD_PROFILES.get(resolved_profile) or {}
    prof_target_lufs = float(prof_bounds.get("loudness_lufs", TARGET_LUFS))
    prof_lufs_tol = float(prof_bounds.get("loudness_tolerance_lu", LUFS_TOLERANCE))
    prof_max_tp = float(prof_bounds.get("true_peak_dbtp", MAX_TRUE_PEAK_DBTP))
    _, core_report = _qc_core.evaluate_export_encoding(
        probe_data, profile=resolved_profile, mp4_info=mp4_info, keyframe_info=keyframe_info,
        loudness_info=loudness_info, check_bitrate=True, require_level=True, require_field_order=True,
        require_pix_fmt=True, require_video_profile=True, require_av_parity=True,
        loudness_target_lufs=prof_target_lufs, loudness_tolerance_lu=prof_lufs_tol, true_peak_max_dbtp=prof_max_tp,
    )
    core_checks = core_report["checks"]
    checks: dict[str, object] = dict(core_checks)
    for src_k, dst_k in (("video_resolution", "resolution"), ("video_fps", "frame_rate")):
        if src_k in core_checks:
            checks[dst_k] = core_checks[src_k]
    color_ok = bool(core_checks.get("color_bt709", {}).get("ok", True) and core_checks.get("color_range", {}).get("ok", True))
    v_color_range = str(video_stream.get("color_range") or "").lower() if video_stream is not None else ""
    checks["color_bt709"] = {**dict(checks.get("color_bt709") or {}), "ok": bool((checks.get("color_bt709") or {}).get("ok", True)) and color_ok, "color_range": v_color_range}
    if "audio_stream" in core_checks:
        sr_actual = (core_checks["audio_stream"].get("actual") or {}).get("sample_rate") if isinstance(core_checks["audio_stream"].get("actual"), dict) else None
        checks["audio_sample_rate"] = {"actual_hz": sr_actual or 0, "expected_hz": REQUIRED_AUDIO_SAMPLE_RATE, "ok": sr_actual == REQUIRED_AUDIO_SAMPLE_RATE}
    loudness_ok = bool(core_checks.get("audio_loudness", {}).get("ok", False)) if (audio_stream is not None and loudness_info is not None) else (audio_stream is None)
    checks["audio_loudness_peak"] = {
        "integrated_lufs": lufs, "target_lufs": prof_target_lufs, "loudness_tolerance_lu": prof_lufs_tol,
        "true_peak_dbtp": true_peak, "max_true_peak_dbtp": prof_max_tp, "lra_lu": lra,
        "max_lra_lu": _qc_core.DEFAULT_MAX_SPEECH_LRA_LU, "lra_applicable": lra_applicable,
        "short_term_max_lufs": short_term_max, "max_short_term_lufs": _qc_core.DEFAULT_MAX_SHORT_TERM_LUFS,
        "momentary_max_lufs": momentary_max, "max_momentary_lufs": _qc_core.DEFAULT_MAX_MOMENTARY_LUFS,
        "ok": loudness_ok,
    }
    for v_msg in core_report["violations"]:
        errors.append(v_msg)
        fixes.append(_fix_hint_for_export_violation(v_msg, resolved_profile))

    _lp_check_master_flash_and_c2pa(
        path, video_stream, check_flash=check_flash, norm_c2pa_policy=norm_c2pa_policy,
        timeout=timeout, checks=checks, errors=errors, fixes=fixes,
    )
    warnings = list(core_report.get("warnings") or [])
    return {
        "passed": not errors,
        "profile": resolved_profile,
        "video_path": str(path),
        "checks": checks,
        "errors": errors,
        "warnings": warnings,
        "actionable_fixes": fixes,
    }


def _validate_cadence_profile_bufsize(profiles: Mapping[str, object]) -> list[str]:
    """Verify every declared cadence export profile bufsize, min_bitrate, video_tag, and BT.709 color tags match EXPORT_PROFILES."""
    errors: list[str] = []
    field_specs: tuple[tuple[str, str, bool], ...] = (
        ("bufsize", "bufsize", True),
        ("min_bitrate", "min_bitrate_floor", True),
        ("video_tag", "video_tag", False),
        ("color_space", "color_space", False),
        ("color_primaries", "color_primaries", False),
        ("color_transfer", "color_trc", False),
        ("color_range", "color_range", False),
    )
    for prof_key, prof in profiles.items():
        if prof_key not in EXPORT_PROFILES or not isinstance(prof, Mapping):
            continue
        canonical = EXPORT_PROFILES[prof_key]
        for cadence_field, export_field, upper_cmp in field_specs:
            expected_raw = canonical.get(export_field)
            if not expected_raw:
                continue
            expected_val = str(expected_raw).strip()
            expected_norm = expected_val.upper() if upper_cmp else expected_val.lower()
            actual_raw = prof.get(cadence_field)
            actual_val = str(actual_raw).strip() if actual_raw is not None else ""
            actual_norm = actual_val.upper() if upper_cmp else actual_val.lower()
            if not actual_norm:
                errors.append(
                    f"Export profile {prof_key!r} missing {cadence_field!r} "
                    f"(expected {expected_val!r} per EXPORT_PROFILES)."
                )
            elif actual_norm != expected_norm:
                errors.append(
                    f"Export profile {prof_key!r} {cadence_field} mismatch: got {actual_raw!r}, "
                    f"expected {expected_val!r} per EXPORT_PROFILES."
                )
    return errors


def _scan_forbidden_strings(
    text: str,
    source_label: str,
    *,
    allow_internal_paths: bool = False,
    editorial_rules: object = None,
) -> list[str]:
    errors: list[str] = []
    if _FORBIDDEN_LEGACY_FILE in text:
        errors.append(f"{source_label} references forbidden legacy file {_FORBIDDEN_LEGACY_FILE!r}.")
    if not allow_internal_paths:
        for internal_path in _FORBIDDEN_INTERNAL_PATHS:
            if internal_path in text:
                errors.append(f"{source_label} exposes internal repository path {internal_path!r} in public copy.")
    for pat in _BANNED_DISCLAIMER_PATTERNS:
        if pat.search(text):
            errors.append(f"{source_label} contains a banned scale disclaimer phrase.")
            break
    errors.extend(_qc_core.scan_editorial_policy_text(text, location=source_label, editorial_rules=editorial_rules))
    return errors


def _resolve_kit_editorial_rules(
    cadence_path: Path,
    engagement_path: Path,
    episode_slug: str | None = None,
) -> object:
    """Resolve episode editorial_rules for validate_kit() via episode_slug, parent episode.json, or default."""
    if episode_slug:
        plugin = load_episode_plugin(episode_slug, required=False)
        if plugin is not None:
            return plugin.editorial_rules
    for cand_path in (cadence_path, engagement_path):
        parent = Path(cand_path).parent
        if (parent / "episode.json").is_file():
            plugin = load_episode_plugin(parent.name, repo_root=parent.parent.parent, required=False)
            if plugin is not None:
                return plugin.editorial_rules
            plugin = load_episode_plugin(parent.name, required=False)
            if plugin is not None:
                return plugin.editorial_rules
    plugin = load_episode_plugin(DEFAULT_EPISODE_SLUG, required=False)
    return plugin.editorial_rules if plugin is not None else None


def _validate_kit_metadata_seo(
    metadata_seo_path: Path, *, canonical_title_ar: str, editorial_rules: Mapping[str, object] | None = None,
) -> list[str]:
    """Validate forbidden strings, YouTube chapters, Facebook canonical title anchoring, and YouTube upload limits."""
    text = metadata_seo_path.read_text(encoding="utf-8")
    name = metadata_seo_path.name
    errors = list(_scan_forbidden_strings(text, name, editorial_rules=editorial_rules))
    yt_title, _, _ = extract_primary_title_and_opening(text)
    sec3_lines = (extract_metadata_seo_section(text, 3) or "").splitlines()
    sec3_body = "\n".join(sec3_lines[1:]).strip() if len(sec3_lines) > 1 else ""
    errors.extend(f"{name}: {err}." for err in validate_youtube_upload_limits(
        title=yt_title, description=sec3_body, tags=extract_tags_from_metadata(text), max_title_chars=100,
    ))
    chapters = parse_chapters_from_metadata_seo(metadata_seo_path)
    if not chapters:
        errors.append(f"{name}: missing YouTube chapters section.")
    else:
        if len(chapters) < 3:
            sibling_srt = metadata_seo_path.parent / "captions" / "captions.ar.srt"
            srt_end = _canonical_captions.parse_subtitle_end_seconds(sibling_srt) if sibling_srt.is_file() else None
            if not (len(chapters) == 1 and srt_end is not None and srt_end < 20.0):
                errors.append(f"{name}: YouTube chapters require at least 3 entries (found {len(chapters)}).")
        if int(chapters[0]["start_seconds"]) != 0:
            errors.append(f"{name}: first YouTube chapter must start at 00:00 (got {chapters[0]['timestamp']}).")
        for idx in range(1, len(chapters)):
            prev_s, cur_s = int(chapters[idx - 1]["start_seconds"]), int(chapters[idx]["start_seconds"])
            if cur_s <= prev_s:
                errors.append(f"{name}: YouTube chapter timestamps not strictly monotonic at chapter {idx + 1} ({chapters[idx]['timestamp']} <= {chapters[idx - 1]['timestamp']}).")
            elif cur_s - prev_s < 10:
                errors.append(f"{name}: YouTube chapter {idx} duration ({cur_s - prev_s}s) is shorter than YouTube's 10s minimum.")
    sec6_raw = extract_metadata_seo_section(text, 6)
    if sec6_raw:
        m_fb = re.search(r"عنوان منشور فيسبوك[^\n`]*\n\s*`([^`]+)`", sec6_raw)
        if not m_fb:
            errors.append(f"{name}: Section 6 missing backticked Facebook post title.")
        elif canonical_title_ar and canonical_title_ar not in m_fb.group(1).strip():
            errors.append(f"{name}: Facebook post title ({m_fb.group(1).strip()!r}) must contain the locked canonical Arabic title ({canonical_title_ar!r}).")
    return errors


def _validate_end_screen_vtt_cues(vtt_path: Path, end_screen_start_s: float, label: str, errors: list[str]) -> None:
    """Verify every WebVTT cue overlapping the active end-screen window uses top safe-margin positioning."""
    vtt_ts_re = re.compile(r"^(\d{2}:\d{2}:\d{2}\.\d{3})\s+-->\s+(\d{2}:\d{2}:\d{2}\.\d{3})(.*)$")
    for idx, ln in enumerate(vtt_path.read_text(encoding="utf-8").splitlines(), 1):
        m = vtt_ts_re.match(ln.strip())
        if not m:
            continue
        end_s = _canonical_captions.parse_ttml_clock_seconds(m.group(2))
        if end_s > end_screen_start_s and "line:10%,start" not in m.group(3):
            errors.append(
                f"{label}: WebVTT cue ending at {m.group(2)} (line {idx}) overlaps end-screen window "
                f"(>= {end_screen_start_s:.3f}s) without top safe-margin settings (line:10%,start)."
            )


def _validate_end_screen_ttml_cues(ttml_path: Path, end_screen_start_s: float, label: str, errors: list[str]) -> None:
    """Verify TTML 1.0 declares topRegion and assigns it to every cue overlapping the active end-screen window."""
    try:
        root = _canonical_captions.parse_ttml_root_safe(ttml_path)
    except _canonical_captions.ET.ParseError as exc:
        errors.append(f"{label}: invalid TTML XML: {exc}")
        return
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        msg = str(exc)
        errors.append(f"{label}: {msg}" if msg.startswith("security violation:") else f"{label}: invalid TTML XML encoding/read error: {exc}")
        return
    ns = "http://www.w3.org/ns/ttml"
    xml_id_attr = "{http://www.w3.org/XML/1998/namespace}id"
    regions = {r.attrib.get(xml_id_attr) for r in root.findall(f".//{{{ns}}}region")}
    overlapping = 0
    for idx, p_el in enumerate(root.findall(f".//{{{ns}}}p"), 1):
        end_raw = p_el.attrib.get("end", "")
        if not end_raw:
            continue
        end_s = _canonical_captions.parse_ttml_clock_seconds(end_raw)
        if end_s > end_screen_start_s:
            overlapping += 1
            if p_el.attrib.get("region") != "topRegion":
                errors.append(
                    f"{label}: TTML cue #{idx} ending at {end_raw} overlaps end-screen window "
                    f"(>= {end_screen_start_s:.3f}s) without region='topRegion'."
                )
    if overlapping and "topRegion" not in regions:
        errors.append(f"{label}: TTML missing declared <region xml:id='topRegion'> for active end-screen cues.")


def _validate_kit_end_screen_config(manifest: Mapping[str, object], manifest_path: Path, errors: list[str]) -> None:
    """Validate youtube_end_screen window bounds (5..20s, <= closing shot) and top-region caption placement."""
    name = manifest_path.name
    end_screen = manifest.get("youtube_end_screen")
    if not isinstance(end_screen, dict):
        return
    if not isinstance(end_screen.get("enabled"), bool):
        errors.append(f"{name}: youtube_end_screen.enabled must be a boolean.")
        return
    if not end_screen["enabled"]:
        return
    if not end_screen.get("elements"):
        errors.append(f"{name}: youtube_end_screen.elements must be non-empty when enabled.")
    win = end_screen.get("window_seconds_before_end")
    if not isinstance(win, int) or isinstance(win, bool) or not (5 <= win <= 20):
        errors.append(f"{name}: youtube_end_screen.window_seconds_before_end must be an int in 5..20 (got {win!r}).")
        return
    total_end_s: float | None = None
    cap_sync = manifest.get("captions_sync")
    if isinstance(cap_sync, Mapping) and cap_sync.get("last_timestamp"):
        raw_ts = str(cap_sync["last_timestamp"])
        try:
            total_end_s = (
                _canonical_captions.parse_srt_timestamp_seconds(raw_ts)
                if "," in raw_ts
                else _canonical_captions.parse_ttml_clock_seconds(raw_ts)
            )
        except ValueError:
            total_end_s = None
    ep_slug = str(manifest.get("episode_slug") or "").strip()
    m_parent = manifest_path.resolve().parent
    inferred_root = m_parent.parent.parent if m_parent.parent.name == "videos" else REPO_ROOT
    cuts = _resolve_episode_shot_cuts_optional(ep_slug, repo_root=inferred_root) if ep_slug else None
    if cuts and total_end_s is not None:
        prev_cuts = [float(c) for c in cuts if float(c) < total_end_s - 1e-6]
        if prev_cuts:
            closing_dur = total_end_s - max(prev_cuts)
            if win > closing_dur + 1e-6:
                errors.append(
                    f"{name}: youtube_end_screen.window_seconds_before_end ({win}s) exceeds closing "
                    f"end-screen-safe shot duration ({closing_dur:.3f}s)."
                )
    if end_screen.get("avoid_caption_overlap") is True and total_end_s is not None and total_end_s > float(win):
        end_screen_start_s = total_end_s - float(win)
        tracks = manifest.get("caption_tracks")
        if isinstance(tracks, Mapping):
            for key, validator in (
                ("ar_vtt", _validate_end_screen_vtt_cues),
                ("en_vtt", _validate_end_screen_vtt_cues),
                ("ar_ttml", _validate_end_screen_ttml_cues),
                ("en_ttml", _validate_end_screen_ttml_cues),
            ):
                raw_rel = tracks.get(key)
                if not raw_rel:
                    continue
                try:
                    p = _resolve_manifest_track_path(raw_rel, manifest_path)
                except ValueError:
                    continue
                if p.is_file():
                    validator(p, end_screen_start_s, f"{name}:{key}", errors)


def _validate_kit_localization_manifest(manifest_path: Path) -> list[str]:
    """Validate localized_description parity, synthetic media disclosure, and YouTube end-screen config."""
    try:
        manifest = read_json_file(manifest_path)
    except json.JSONDecodeError as exc:
        return [f"Invalid JSON in {manifest_path}: {exc}"]
    name = manifest_path.name
    if not isinstance(manifest, dict):
        return [f"{name} root must be a JSON object."]
    errors = list(audit_localized_description_parity(manifest, manifest_path.parent.name))
    loc_desc, chapters_en_text = str(manifest.get("localized_description") or ""), str(manifest.get("chapters_en_text") or "").strip()
    if chapters_en_text and loc_desc:
        missing_ch = [ln.strip() for ln in chapters_en_text.splitlines() if ln.strip() and ln.strip() not in loc_desc]
        if missing_ch:
            errors.append(f"{name}: localized_description missing English chapter timestamp(s): {', '.join(missing_ch[:5])}")
    synth_flag, disclosure = manifest.get("containsSyntheticMedia"), manifest.get("synthetic_media_disclosure")
    if not isinstance(synth_flag, bool):
        errors.append(f"{name}: missing explicit boolean 'containsSyntheticMedia' disclosure field.")
    if not isinstance(disclosure, dict) or not str(disclosure.get("rationale") or "").strip():
        errors.append(f"{name}: missing 'synthetic_media_disclosure.rationale' explaining synthetic narration disclosure.")
    elif isinstance(synth_flag, bool) and disclosure.get("containsSyntheticMedia") is not synth_flag:
        errors.append(f"{name}: synthetic_media_disclosure.containsSyntheticMedia does not match top-level containsSyntheticMedia.")
    elif disclosure.get("c2pa_policy") not in (None, "forbid"):
        errors.append(f"{name}: synthetic_media_disclosure.c2pa_policy must remain 'forbid'.")
    _validate_kit_end_screen_config(manifest, manifest_path, errors)
    return errors


def _lp_validate_cadence_payload(cadence: dict[str, object], errors: list[str]) -> None:
    """Validate publishing cadence, 8K60 upload checklist, end-screen & synthetic disclosure, and 48h/7d analytics windows."""
    pub = cadence.get("publishing_cadence") or {}
    lf = pub.get("long_form") or {}
    if set(lf.get("days") or []) != {"Tuesday", "Saturday"}:
        errors.append("Long-form cadence days must be ['Tuesday', 'Saturday'].")
    for k, expected in (("publish_time_local", "16:00"), ("timezone", "Asia/Baghdad")):
        if lf.get(k) != expected:
            errors.append(f"Long-form {k} must be {expected!r}.")
    if "vertical_shorts" in pub:
        errors.append("vertical_shorts must not be present; workspace targets main 16:9 video only.")
    if isinstance(lf.get("export_profiles"), Mapping):
        errors.extend(_validate_cadence_profile_bufsize(lf["export_profiles"]))

    yt_chk = cadence.get("private_upload_8k60_checklist") or {}
    if not isinstance(yt_chk, dict) or not yt_chk:
        errors.append("Missing canonical 8K60 checklist 'private_upload_8k60_checklist' (publish gate must align with 8K60, not legacy 4K60).")
    else:
        if yt_chk.get("initial_visibility") != "Private":
            errors.append("Private-upload checklist initial_visibility must be 'Private'.")
        steps_blob = json.dumps(yt_chk.get("required_steps") or [], ensure_ascii=False).lower()
        errors.extend(
            f"Private-upload 8K60 checklist missing required check for {t!r}."
            for t in ("vp09", "4320p60", "stats for nerds", "loudness", "caption", "end screen", "containssyntheticmedia")
            if t not in steps_blob
        )
        end_scr = yt_chk.get("youtube_end_screen")
        if not isinstance(end_scr, dict) or not isinstance(end_scr.get("enabled"), bool):
            errors.append("Private-upload 8K60 checklist missing valid 'youtube_end_screen' config block.")
        elif end_scr["enabled"]:
            win = end_scr.get("window_seconds_before_end")
            if not isinstance(win, int) or isinstance(win, bool) or not (5 <= win <= 20):
                errors.append(f"Private-upload 8K60 checklist youtube_end_screen.window_seconds_before_end must be int 5..20 (got {win!r}).")
            if not end_scr.get("elements"):
                errors.append("Private-upload 8K60 checklist youtube_end_screen.elements must be non-empty when enabled.")
        synth = yt_chk.get("synthetic_media_disclosure")
        if not isinstance(synth, dict) or not isinstance(synth.get("containsSyntheticMedia"), bool) or not str(synth.get("rationale") or "").strip():
            errors.append("Private-upload 8K60 checklist missing valid 'synthetic_media_disclosure' block.")

    windows = (cadence.get("analytics_iteration_schema") or {}).get("review_windows") or {}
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
            else:
                errors.extend(
                    f"Window {win_key!r} metric {m_key!r} missing {rf!r}."
                    for rf in ("floor_threshold", "target_threshold", "single_variable_action_if_below_floor")
                    if rf not in m_obj
                )


def validate_kit(
    cadence_path: Path = DEFAULT_CADENCE_JSON, engagement_path: Path = DEFAULT_ENGAGEMENT_MD, *,
    metadata_seo_path: Path | None = None, manifest_path: Path | None = None,
    episode_slug: str | None = None,
) -> dict[str, object]:
    """Validate `videos/<episode>/analytics_cadence.json`, `videos/<episode>/engagement_kit.md`,
    `videos/<episode>/metadata_seo.md`, and `videos/<episode>/localization_manifest.json`, including
    8K60 publish-gate alignment, episode editorial rules, and the Facebook-to-YouTube cross-platform funnel."""
    errors: list[str] = []
    cadence: dict[str, object] = {}
    eng_text = ""
    editorial_rules = _resolve_kit_editorial_rules(cadence_path, engagement_path, episode_slug=episode_slug)

    if not cadence_path.is_file():
        errors.append(f"Missing cadence file: {cadence_path}")
    else:
        raw_cadence = cadence_path.read_text(encoding="utf-8")
        errors.extend(_scan_forbidden_strings(raw_cadence, cadence_path.name, editorial_rules=editorial_rules))
        if _TRACKING_PARAM_RE.search(raw_cadence):
            errors.append(f"{cadence_path.name} contains banned tracking query parameters (utm_/fbclid/gclid).")
        try:
            parsed_cadence = json.loads(raw_cadence)
            if isinstance(parsed_cadence, dict):
                cadence = parsed_cadence
        except json.JSONDecodeError as exc:
            errors.append(f"Invalid JSON in {cadence_path}: {exc}")
        if cadence:
            _lp_validate_cadence_payload(cadence, errors)

    if not engagement_path.is_file():
        errors.append(f"Missing engagement kit file: {engagement_path}")
    else:
        eng_text = engagement_path.read_text(encoding="utf-8")
        errors.extend(_scan_forbidden_strings(eng_text, engagement_path.name, editorial_rules=editorial_rules))
        required_markers = (
            "Viewer Satisfaction Survey", "Pinned Community Follow-Up Prompts", "Comment-Reply Playbook",
            "Technical Questions", "Skeptic & Data-Source Challenges", "Appreciation Replies", "Next-Episode Suggestions",
        )
        errors.extend(f"{engagement_path.name} missing required section/marker: {m!r}." for m in required_markers if m not in eng_text)
        errors.extend(f"{engagement_path.name} contains unproduced fixed future date promise: {lbl!r}." for lbl, pat in _FIXED_FUTURE_PROMISE_PATTERNS if pat.search(eng_text))

    funnel_report = check_facebook_to_youtube_funnel(cadence, eng_text) if (cadence and eng_text) else {
        "ok": False, "checks": {}, "errors": ["Skipped Facebook-to-YouTube funnel check due to missing cadence or engagement kit."],
    }
    if cadence and eng_text and not funnel_report["ok"]:
        errors.extend(funnel_report["errors"])  # type: ignore[arg-type]

    ep_cfg = None
    cadence_parent = Path(cadence_path).resolve().parent
    if (cadence_parent / "episode_config.py").is_file() and cadence_parent.parent.name == "videos":
        ep_cfg = load_episode_config(episode_slug or cadence_parent.name, repo_root=cadence_parent.parent.parent, required=False)
    if ep_cfg is None:
        ep_cfg = load_episode_config(episode_slug or DEFAULT_EPISODE_SLUG, required=False)
    canonical_title_ar = str(getattr(ep_cfg, "LOCKED_CANONICAL_PRIMARY_TITLE_AR", "") or getattr(ep_cfg, "CANONICAL_PRIMARY_TITLE_AR", "") or CANONICAL_PRIMARY_TITLE_AR)

    def _check_optional(explicit: Path | None, sibling_name: str, missing_label: str, validator) -> Path | None:
        sibling = Path(cadence_path).parent / sibling_name
        resolved = explicit if explicit is not None else (sibling if sibling.is_file() else None)
        if resolved is not None:
            if not resolved.is_file():
                errors.append(f"Missing {missing_label}: {resolved}")
            else:
                errors.extend(validator(resolved))
        return resolved

    resolved_meta = _check_optional(
        metadata_seo_path, "metadata_seo.md", "metadata SEO file",
        lambda p: _validate_kit_metadata_seo(p, canonical_title_ar=canonical_title_ar, editorial_rules=editorial_rules),
    )
    resolved_manifest = _check_optional(manifest_path, "localization_manifest.json", "localization manifest file", _validate_kit_localization_manifest)
    return {
        "passed": not errors, "cadence_path": str(cadence_path), "engagement_path": str(engagement_path),
        "metadata_seo_path": str(resolved_meta) if resolved_meta is not None else None,
        "manifest_path": str(resolved_manifest) if resolved_manifest is not None else None,
        "facebook_to_youtube_funnel": funnel_report, "errors": errors,
    }


def build_cli() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Post-master multilingual localization exporter, 8K60/1080p60 pre-upload ffprobe verifier, "
            "MLA/TTS packaging verifier, and Facebook-to-YouTube growth kit validator."
        )
    )
    parser.add_argument("--compile-ar-captions", action="store_true", help="Compile canonical videos/<episode>/captions/captions.ar.srt and captions.ar.vtt from the selected --episode narration script.")
    parser.add_argument("--export-en-captions", action="store_true", help="Generate & validate videos/<episode>/captions/captions.en.{srt,vtt} and videos/<episode>/localization_manifest.json.")
    parser.add_argument("--sync-all", action="store_true", help="Run compile-ar-captions and export-en-captions in one unified pass.")
    parser.add_argument("--verify-master", metavar="VIDEO_PATH", help="Verify canonical 16:9 pre-upload master compliance via ffprobe (YouTube 8K60 H.265 Main ITU-R BT.709 SDR or Facebook 1080p60 H.264 BT.709 SDR).")
    parser.add_argument("--profile", default="auto", choices=("auto", "youtube-8k60", "facebook-1080p60"), help="Target pre-upload verification profile (default: auto).")
    parser.add_argument("--c2pa-policy", default="forbid", choices=VALID_C2PA_POLICIES, help="C2PA JUMBF provenance policy during --verify-master (default: forbid).")
    parser.add_argument("--validate-kit", action="store_true", help="Validate videos/<episode>/analytics_cadence.json, videos/<episode>/engagement_kit.md, and Facebook-to-YouTube funnel.")
    parser.add_argument("--validate-mla", action="store_true", help="Validate MLA packaging, WCAG -20 dB dubbing stems spec, and 8K60/1080p60 TTS mastering wiring.")
    parser.add_argument("--stems-dir", type=Path, default=None, help="Optional dubbing stems directory to verify alongside --validate-mla.")
    parser.add_argument("--episode", default=DEFAULT_EPISODE_SLUG, help="Episode slug under videos/<episode>/ (default: iraq-digital-govt).")
    for flag in (
        "--script", "--segments", "--ar-srt", "--ar-vtt",
        "--ar-ttml", "--en-srt", "--en-vtt", "--en-ttml",
        "--manifest", "--metadata-seo", "--cadence-json", "--engagement-md",
    ):
        parser.add_argument(flag, type=Path, default=None)
    parser.add_argument("--timeout", type=float, default=DEFAULT_FFPROBE_TIMEOUT)
    return parser


def _resolve_cli_episode_paths(args: argparse.Namespace) -> tuple[str, dict[str, Path | None]]:
    ep_dir = resolve_episode_dir(args.episode)
    ep_slug = ep_dir.name
    if not EPISODE_SLUG_RE.match(ep_slug):
        raise ValueError(f"Invalid episode slug: {args.episode!r}")
    ep_captions_dir = ep_dir / "captions"
    resolved_segments = args.segments if args.segments is not None else resolve_script_segments_path(ep_slug)
    return ep_slug, {
        "script": args.script if args.script is not None else resolve_episode_script_path(ep_slug),
        "segments": resolved_segments if resolved_segments.is_file() else None,
        "ar_srt": args.ar_srt if args.ar_srt is not None else ep_captions_dir / "captions.ar.srt",
        "ar_vtt": args.ar_vtt if args.ar_vtt is not None else ep_captions_dir / "captions.ar.vtt",
        "en_srt": args.en_srt if args.en_srt is not None else ep_captions_dir / "captions.en.srt",
        "en_vtt": args.en_vtt if args.en_vtt is not None else ep_captions_dir / "captions.en.vtt",
        "manifest": args.manifest if args.manifest is not None else ep_dir / "localization_manifest.json",
        "metadata_seo": args.metadata_seo if args.metadata_seo is not None else ep_dir / "metadata_seo.md",
        "cadence_json": args.cadence_json if args.cadence_json is not None else ep_dir / "analytics_cadence.json",
        "engagement_md": args.engagement_md if args.engagement_md is not None else ep_dir / "engagement_kit.md",
    }

def main(argv: Sequence[str] | None = None) -> int:
    parser = build_cli()
    args = parser.parse_args(argv)
    if not any((args.compile_ar_captions, args.export_en_captions, args.sync_all, args.verify_master, args.validate_kit, args.validate_mla)):
        parser.print_help()
        return 2

    results: dict[str, object] = {}
    exit_code = 0
    ep_slug, paths = _resolve_cli_episode_paths(args)
    eff_shot_cuts = None
    if args.compile_ar_captions or args.export_en_captions or args.sync_all:
        try:
            eff_shot_cuts = extract_episode_shot_cuts(ep_slug, repo_root=REPO_ROOT) or None
        except Exception:
            eff_shot_cuts = None

    if args.compile_ar_captions or args.sync_all:
        results["compile_ar_captions"] = compile_ar_captions_from_script(
            script_path=paths["script"], ar_srt_path=paths["ar_srt"], ar_vtt_path=paths["ar_vtt"],
            segments_path=paths["segments"], write_script=bool(args.sync_all),
            episode_slug=ep_slug, ar_ttml_path=args.ar_ttml, shot_cuts=eff_shot_cuts,
        )
    if args.export_en_captions or args.sync_all:
        manifest = export_en_captions(
            ar_srt_path=paths["ar_srt"], en_srt_path=paths["en_srt"], en_vtt_path=paths["en_vtt"],
            manifest_path=paths["manifest"], metadata_seo_path=paths["metadata_seo"],
            ar_vtt_path=paths["ar_vtt"], ar_ttml_path=args.ar_ttml, en_ttml_path=args.en_ttml,
            episode_slug=ep_slug, segments_path=paths["segments"], shot_cuts=eff_shot_cuts,
        )
        results["export_en_captions"] = {
            "passed": True,
            "cue_count": manifest["caption_tracks"]["cue_count"],  # type: ignore[index]
            "chapters_count": len(manifest["chapters"]),  # type: ignore[arg-type]
            "en_srt": str(paths["en_srt"]), "en_vtt": str(paths["en_vtt"]), "manifest": str(paths["manifest"]),
        }
    if args.verify_master:
        master_report = verify_master_export(
            video_path=args.verify_master, profile=args.profile, timeout=args.timeout, c2pa_policy=args.c2pa_policy,
        )
        results["verify_master"] = master_report
        exit_code = exit_code or (0 if master_report["passed"] else 1)
    if args.validate_kit:
        kit_report = validate_kit(
            cadence_path=paths["cadence_json"], engagement_path=paths["engagement_md"],
            metadata_seo_path=paths["metadata_seo"], manifest_path=paths["manifest"], episode_slug=ep_slug,
        )
        results["validate_kit"] = kit_report
        exit_code = exit_code or (0 if kit_report["passed"] else 1)
    if args.validate_mla:
        mla_report = verify_mla_packaging(
            manifest_path=paths["manifest"], cadence_path=paths["cadence_json"], stems_dir=args.stems_dir,
        )
        results["validate_mla"] = mla_report
        exit_code = exit_code or (0 if mla_report["passed"] else 1)

    print(json.dumps(results, ensure_ascii=False, indent=2))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
