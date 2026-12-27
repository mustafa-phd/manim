"""Root-level Shorts Arabic captions, RTL BiDi isolation & WebVTT/SRT accessibility module.

Enforces:
- Zero RTL BiDi violations across all cues:
  * Proper RLM (\\u200F) / RTL isolate (\\u2067...\\u2069) directionality anchoring for Arabic text.
  * Explicit LTR isolates (\\u2066...\\u2069) around embedded numbers, currency, percentages,
    and Latin/acronym terms.
  * Balanced isolate nesting with zero legacy directional overrides (LRO/RLO).
- Valid WebVTT (.vtt) with required accessibility headers (`Kind: captions` and `Language: ar`)
  and safe-zone cue positioning above the >= 35% bottom exclusion zone, plus SubRip (.srt).
- Burned-in caption styling (both Manim caption pill/bar and FFmpeg ASS style parameters)
  verified mathematically to achieve >= 4.5:1 WCAG 2.2 AA contrast even when composited
  over a pure white bright frame (#FFFFFF) via >= 0.85 opacity dark-indigo backing.
"""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from pipeline.arabic_text import AR_FONT
from video.shorts.theme import (
    BOTTOM_EXCLUSION_RATIO,
    DARK_INDIGO,
    GOLD,
    MIN_ARABIC_FONT_SIZE,
    RIGHT_EXCLUSION_RATIO,
    TEXT,
    WCAG_AA_NORMAL,
    alpha_composite_hex,
    contrast_ratio,
    hex_to_rgb,
    validate_arabic_font_size,
)

# Unicode BiDi control characters
RLM = "\u200F"  # Right-to-Left Mark
LRI = "\u2066"  # Left-to-Right Isolate
RLI = "\u2067"  # Right-to-Left Isolate
FSI = "\u2068"  # First Strong Isolate
PDI = "\u2069"  # Pop Directional Isolate

_FORBIDDEN_OVERRIDES = ("\u202D", "\u202E")  # LRO / RLO
_BIDI_CONTROLS_RE = re.compile(r"[\u200E\u200F\u202A-\u202E\u2066-\u2069]")
_ARABIC_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]")
_DIACRITICS_RE = re.compile(
    r"[\u064B-\u0652\u0670\u06D6-\u06DC\u06DF-\u06E4\u06E7\u06E8\u06EA-\u06ED]"
)

# Matches embedded LTR tokens: currency+numbers, percentages, decimals, or Latin acronyms/words
_LTR_RUN_RE = re.compile(
    r"(?:"
    r"[$€£¥]\s*[+-]?\d[\d.,]*(?:\s*[KMBTkmbt])?"
    r"|[%٪]\s*[+-]?\d[\d.,]*"
    r"|[+-]?\d[\d.,]*\s*[%٪$€£¥]?"
    r"|[A-Za-z][A-Za-z0-9._/%+-]*(?:\s+[A-Za-z0-9._/%+-]+)*"
    r")"
)

MIN_CAPTION_BACKING_OPACITY = 0.85
BRIGHT_FRAME_HEX = TEXT
SHORTS_MAX_CPL = 28
SHORTS_MAX_LINES = 2
MAX_VTT_LINE_PERCENT = int(round((1.0 - BOTTOM_EXCLUSION_RATIO) * 100))       # <= 65% (above 35% bottom UI)
MAX_VTT_POSITION_PERCENT = int(round((1.0 - RIGHT_EXCLUSION_RATIO) * 100))    # <= 82% (clear of 18% right rail)


@dataclass(frozen=True)
class CaptionCue:
    """Single timed caption cue for vertical Shorts."""

    start_s: float
    end_s: float
    text: str
    beat_id: str | None = None

    @property
    def duration_s(self) -> float:
        return round(self.end_s - self.start_s, 3)


@dataclass(frozen=True)
class ShortsCaptionStyle:
    """Unified caption style for both Manim caption pills and FFmpeg ASS burn-in."""

    font_family: str = AR_FONT
    font_size: int = MIN_ARABIC_FONT_SIZE
    text_color: str = TEXT
    backing_color: str = DARK_INDIGO
    backing_opacity: float = 0.92
    border_color: str = GOLD
    min_bright_frame_contrast: float = WCAG_AA_NORMAL

    def validate(self) -> dict:
        """Validate strict Noto Kufi Arabic, >= 42pt font size, >= 0.85 opacity, and bright-frame contrast."""
        if self.font_family != AR_FONT:
            raise ValueError(
                f"Caption font_family must be strictly {AR_FONT!r}, got {self.font_family!r}."
            )
        validate_arabic_font_size(self.font_size)
        if self.backing_opacity < MIN_CAPTION_BACKING_OPACITY:
            raise ValueError(
                f"Caption backing_opacity {self.backing_opacity:.2f} is below minimum "
                f"{MIN_CAPTION_BACKING_OPACITY:.2f} required for bright-frame legibility."
            )
        report = verify_caption_bright_frame_contrast(
            text_hex=self.text_color,
            backing_hex=self.backing_color,
            backing_opacity=self.backing_opacity,
            bright_frame_hex=BRIGHT_FRAME_HEX,
            min_ratio=self.min_bright_frame_contrast,
        )
        if not report["ok"]:
            raise ValueError(
                f"Caption bright-frame contrast {report['contrast_ratio']:.2f}:1 "
                f"over {BRIGHT_FRAME_HEX} is below {self.min_bright_frame_contrast:.1f}:1."
            )
        return report

    def to_ffmpeg_ass_style(
        self,
        video_width: int = 1080,
        video_height: int = 1920,
    ) -> dict:
        """Export FFmpeg ASS/SSA subtitle style parameters honoring safe zones & bright-frame contrast."""
        self.validate()
        # ASS color format is &HAABBGGRR where AA=00 is opaque and AA=FF is transparent
        tr, tg, tb = hex_to_rgb(self.text_color)
        br, bg, bb = hex_to_rgb(self.backing_color)
        ass_alpha = max(0, min(255, int(round((1.0 - self.backing_opacity) * 255))))
        primary_ass = f"&H00{tb:02X}{tg:02X}{tr:02X}"
        back_ass = f"&H{ass_alpha:02X}{bb:02X}{bg:02X}{br:02X}"
        margin_v = int(round(video_height * BOTTOM_EXCLUSION_RATIO)) + 24
        margin_r = int(round(video_width * RIGHT_EXCLUSION_RATIO)) + 16
        margin_l = int(round(video_width * 0.05)) + 16
        return {
            "Fontname": self.font_family,
            "Fontsize": self.font_size,
            "Bold": 1,
            "PrimaryColour": primary_ass,
            "OutlineColour": back_ass,
            "BackColour": back_ass,
            "BorderStyle": 3,  # Opaque box backing
            "Outline": 10,
            "Shadow": 0,
            "Alignment": 2,    # Bottom-center above MarginV
            "MarginL": margin_l,
            "MarginR": margin_r,
            "MarginV": margin_v,
            "BackingOpacity": self.backing_opacity,
            "BackingHex": self.backing_color,
            "TextHex": self.text_color,
        }

    def to_ffmpeg_force_style(
        self,
        video_width: int = 1080,
        video_height: int = 1920,
    ) -> str:
        """Render FFmpeg `-vf subtitles=...:force_style='...'` string."""
        ass = self.to_ffmpeg_ass_style(video_width=video_width, video_height=video_height)
        keys = (
            "Fontname", "Fontsize", "Bold", "PrimaryColour", "OutlineColour",
            "BackColour", "BorderStyle", "Outline", "Shadow", "Alignment",
            "MarginL", "MarginR", "MarginV",
        )
        return ",".join(f"{k}={ass[k]}" for k in keys)


DEFAULT_CAPTION_STYLE = ShortsCaptionStyle()


# ---------------------------------------------------------------------------
# Bright-Frame Contrast Verification
# ---------------------------------------------------------------------------
def verify_caption_bright_frame_contrast(
    text_hex: str = TEXT,
    backing_hex: str = DARK_INDIGO,
    backing_opacity: float = 0.92,
    bright_frame_hex: str = BRIGHT_FRAME_HEX,
    min_ratio: float = WCAG_AA_NORMAL,
) -> dict:
    """Mathematically verify caption WCAG 2.2 AA contrast over a pure white bright frame (#FFFFFF)."""
    opacity = max(0.0, min(1.0, float(backing_opacity)))
    effective_bg = alpha_composite_hex(backing_hex, bright_frame_hex, opacity)
    ratio = contrast_ratio(text_hex, effective_bg)
    ok = opacity >= MIN_CAPTION_BACKING_OPACITY and ratio >= min_ratio
    return {
        "ok": ok,
        "contrast_ratio": round(ratio, 2),
        "min_ratio": float(min_ratio),
        "effective_bg": effective_bg,
        "backing_opacity": round(opacity, 3),
        "bright_frame": bright_frame_hex,
    }


# ---------------------------------------------------------------------------
# RTL BiDi Formatting & Validation
# ---------------------------------------------------------------------------
def strip_bidi_controls(text: str) -> str:
    """Remove invisible BiDi control characters for visible CPL measurement."""
    return _BIDI_CONTROLS_RE.sub("", text)


def format_rtl_bidi_cue(text: str, keep_diacritics: bool = False) -> str:
    """Format an Arabic Shorts caption cue with strict RTL BiDi isolation.

    - Normalizes NFC, converts `?` to `؟`, and strips optional vocalization diacritics.
    - Wraps every embedded number, currency, percentage, or Latin run in LRI..PDI (`\\u2066...\\u2069`).
    - Anchors Arabic lines with RLM (`\\u200F`) and RTL isolate (`\\u2067...\\u2069`).
    """
    clean = unicodedata.normalize("NFC", str(text).strip())
    clean = strip_bidi_controls(clean)
    clean = clean.replace("...", "…").replace("?", "؟")
    if not keep_diacritics:
        clean = _DIACRITICS_RE.sub("", clean)

    formatted_lines: list[str] = []
    for raw_line in clean.splitlines():
        line = " ".join(raw_line.split())
        if not line:
            continue
        if _ARABIC_RE.search(line):
            def _wrap_ltr(match: re.Match) -> str:
                token = match.group(0).strip()
                if not token:
                    return match.group(0)
                return f"{LRI}{token}{PDI}"

            isolated = _LTR_RUN_RE.sub(_wrap_ltr, line)
            formatted_lines.append(f"{RLM}{RLI}{isolated}{PDI}")
        else:
            formatted_lines.append(f"{LRI}{line}{PDI}")
    return "\n".join(formatted_lines)


def validate_rtl_bidi_text(text: str) -> dict:
    """Validate that a formatted caption string has zero RTL BiDi violations."""
    errors: list[str] = []
    if not text or not strip_bidi_controls(text).strip():
        return {"ok": False, "errors": ["Empty caption cue text."], "isolated_spans": 0}

    for bad in _FORBIDDEN_OVERRIDES:
        if bad in text:
            errors.append(f"Forbidden legacy BiDi override U+{ord(bad):04X} detected.")

    # Verify balanced isolate nesting depth across the string
    depth = 0
    isolated_spans = 0
    for ch in text:
        if ch in (LRI, RLI, FSI):
            depth += 1
            if ch == LRI:
                isolated_spans += 1
        elif ch == PDI:
            depth -= 1
            if depth < 0:
                errors.append("Unbalanced PDI (\\u2069) before matching isolate opener.")
                break
    if depth != 0:
        errors.append(f"Unclosed BiDi isolate(s): remaining depth {depth}.")

    for line_idx, line in enumerate(text.splitlines(), start=1):
        visible = strip_bidi_controls(line)
        if not visible.strip():
            continue
        has_arabic = bool(_ARABIC_RE.search(visible))
        if has_arabic:
            has_rtl_anchor = (RLM in line) or (RLI in line and PDI in line)
            if not has_rtl_anchor:
                errors.append(
                    f"Line {line_idx} contains Arabic without RLM (\\u200F) or RLI/PDI anchor."
                )
            # Strip properly isolated LRI..PDI segments and verify no raw unisolated
            # Latin/digit/currency/percent runs remain inside the Arabic line
            outside_lri = re.sub(rf"{LRI}[^{LRI}{PDI}]*{PDI}", "", line)
            outside_visible = strip_bidi_controls(outside_lri)
            unisolated = _LTR_RUN_RE.findall(outside_visible)
            if unisolated:
                errors.append(
                    f"Line {line_idx} has unisolated LTR/numeric token(s) in Arabic context: {unisolated}."
                )

    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "isolated_spans": isolated_spans,
    }


def validate_caption_cues(
    cues: Sequence[CaptionCue],
    max_cpl: int = SHORTS_MAX_CPL,
    max_lines: int = SHORTS_MAX_LINES,
) -> dict:
    """Validate timing monotonicity, BiDi compliance, and vertical CPL/line limits across cues."""
    errors: list[str] = []
    if not cues:
        return {"ok": False, "errors": ["No caption cues provided."], "cue_count": 0}

    prev_end = 0.0
    for idx, cue in enumerate(cues, start=1):
        if cue.end_s <= cue.start_s:
            errors.append(f"Cue {idx} has non-positive duration ({cue.start_s} -> {cue.end_s}).")
        if cue.start_s < prev_end - 1e-6:
            errors.append(f"Cue {idx} overlaps previous cue ({cue.start_s} < {prev_end}).")
        prev_end = cue.end_s

        formatted = format_rtl_bidi_cue(cue.text)
        bidi = validate_rtl_bidi_text(formatted)
        if not bidi["ok"]:
            errors.extend(f"Cue {idx}: {e}" for e in bidi["errors"])

        lines = [strip_bidi_controls(ln) for ln in formatted.splitlines() if ln.strip()]
        if len(lines) > max_lines:
            errors.append(f"Cue {idx} exceeds max {max_lines} lines (got {len(lines)}).")
        for ln_i, ln in enumerate(lines, start=1):
            if len(ln) > max_cpl:
                errors.append(
                    f"Cue {idx} line {ln_i} length {len(ln)} exceeds vertical CPL cap {max_cpl}."
                )

    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "cue_count": len(cues),
    }


# ---------------------------------------------------------------------------
# WebVTT (.vtt) & SubRip (.srt) Exporters + Validator
# ---------------------------------------------------------------------------
def _fmt_vtt_ts(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hrs, rem = divmod(ms_total, 3_600_000)
    mins, rem = divmod(rem, 60_000)
    secs, ms = divmod(rem, 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d}.{ms:03d}"


def _fmt_srt_ts(seconds: float) -> str:
    return _fmt_vtt_ts(seconds).replace(".", ",")


def export_webvtt(
    cues: Iterable[CaptionCue],
    language: str = "ar",
    line_percent: int = 62,
    position_percent: int = 44,
) -> str:
    """Export BiDi-safe WebVTT (.vtt) with required `Kind: captions` and `Language: ar` headers.

    Default `line:62%` keeps WebVTT captions strictly above the 35% bottom platform UI zone,
    and `position:44%` keeps captions clear of the >= 17.8% right-side action rail.
    """
    cue_list = list(cues)
    if not cue_list:
        raise ValueError("Cannot export WebVTT with zero caption cues.")
    if not (0 <= int(line_percent) <= MAX_VTT_LINE_PERCENT):
        raise ValueError(
            f"WebVTT line_percent={line_percent}% violates 9:16 safe zone "
            f"(must be <= {MAX_VTT_LINE_PERCENT}% to stay above {int(BOTTOM_EXCLUSION_RATIO * 100)}% bottom UI)."
        )
    if not (5 <= int(position_percent) <= MAX_VTT_POSITION_PERCENT):
        raise ValueError(
            f"WebVTT position_percent={position_percent}% violates 9:16 safe zone "
            f"(must be in [5, {MAX_VTT_POSITION_PERCENT}]% to stay clear of right action rail)."
        )
    out = [
        "WEBVTT",
        "Kind: captions",
        f"Language: {language}",
        "",
    ]
    cue_settings = f"line:{line_percent}% position:{position_percent}% align:middle"
    for cue in cue_list:
        formatted = format_rtl_bidi_cue(cue.text)
        bidi = validate_rtl_bidi_text(formatted)
        if not bidi["ok"]:
            raise ValueError("RTL BiDi validation failed during WebVTT export: " + "; ".join(bidi["errors"]))
        if cue.beat_id:
            out.append(str(cue.beat_id))
        out.append(f"{_fmt_vtt_ts(cue.start_s)} --> {_fmt_vtt_ts(cue.end_s)} {cue_settings}")
        out.append(formatted)
        out.append("")
    return "\n".join(out)


def export_srt(cues: Iterable[CaptionCue]) -> str:
    """Export BiDi-safe SubRip (.srt) captions."""
    cue_list = list(cues)
    if not cue_list:
        raise ValueError("Cannot export SRT with zero caption cues.")
    out: list[str] = []
    for idx, cue in enumerate(cue_list, start=1):
        formatted = format_rtl_bidi_cue(cue.text)
        bidi = validate_rtl_bidi_text(formatted)
        if not bidi["ok"]:
            raise ValueError("RTL BiDi validation failed during SRT export: " + "; ".join(bidi["errors"]))
        out.append(str(idx))
        out.append(f"{_fmt_srt_ts(cue.start_s)} --> {_fmt_srt_ts(cue.end_s)}")
        out.append(formatted)
        out.append("")
    return "\n".join(out)


_VTT_TIMING_RE = re.compile(
    r"^\d{2}:\d{2}:\d{2}\.\d{3}\s+-->\s+\d{2}:\d{2}:\d{2}\.\d{3}(?:\s+.*)?$"
)


def validate_webvtt(vtt_text: str) -> dict:
    """Validate a WebVTT payload for header compliance (`Kind: captions`, `Language: ar`) & RTL BiDi."""
    errors: list[str] = []
    lines = [ln.rstrip("\r") for ln in vtt_text.splitlines()]
    if not lines or lines[0].strip() != "WEBVTT":
        errors.append("WebVTT must start with 'WEBVTT' header.")

    header_block: list[str] = []
    idx = 1
    while idx < len(lines) and lines[idx].strip() != "":
        header_block.append(lines[idx].strip())
        idx += 1

    if "Kind: captions" not in header_block:
        errors.append("WebVTT missing required 'Kind: captions' metadata header.")
    if "Language: ar" not in header_block:
        errors.append("WebVTT missing required 'Language: ar' metadata header.")

    cue_count = 0
    while idx < len(lines):
        line = lines[idx].strip()
        if not line:
            idx += 1
            continue
        if _VTT_TIMING_RE.match(line):
            cue_count += 1
            line_m = re.search(r"\bline:(\d+(?:\.\d+)?)%", line)
            if line_m and float(line_m.group(1)) > MAX_VTT_LINE_PERCENT:
                errors.append(
                    f"VTT cue {cue_count}: line:{line_m.group(1)}% invades >=35% bottom platform UI zone "
                    f"(max {MAX_VTT_LINE_PERCENT}%)."
                )
            pos_m = re.search(r"\bposition:(\d+(?:\.\d+)?)%", line)
            if pos_m and float(pos_m.group(1)) > MAX_VTT_POSITION_PERCENT:
                errors.append(
                    f"VTT cue {cue_count}: position:{pos_m.group(1)}% invades >=18% right action rail "
                    f"(max {MAX_VTT_POSITION_PERCENT}%)."
                )
            idx += 1
            payload_lines: list[str] = []
            while idx < len(lines) and lines[idx].strip() != "":
                payload_lines.append(lines[idx])
                idx += 1
            payload = "\n".join(payload_lines)
            bidi = validate_rtl_bidi_text(payload)
            if not bidi["ok"]:
                errors.extend(f"VTT cue {cue_count}: {e}" for e in bidi["errors"])
        else:
            idx += 1

    if cue_count == 0:
        errors.append("WebVTT contains zero timed cues.")

    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "cue_count": cue_count,
    }


__all__ = [
    "BRIGHT_FRAME_HEX",
    "CaptionCue",
    "DEFAULT_CAPTION_STYLE",
    "FSI",
    "LRI",
    "MIN_CAPTION_BACKING_OPACITY",
    "PDI",
    "RLI",
    "RLM",
    "SHORTS_MAX_CPL",
    "SHORTS_MAX_LINES",
    "ShortsCaptionStyle",
    "export_srt",
    "export_webvtt",
    "format_rtl_bidi_cue",
    "strip_bidi_controls",
    "validate_caption_cues",
    "validate_rtl_bidi_text",
    "validate_webvtt",
    "verify_caption_bright_frame_contrast",
]
