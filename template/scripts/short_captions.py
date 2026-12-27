#!/usr/bin/env python3
"""Decoupled, non-blocking Arabic Shorts caption generation, export, and burn-in pipeline.

Completely independent of ``SyncedScene`` and Manim rendering:
  1. Generate & validate Netflix-Arabic-compliant SRT/WebVTT captions from ``words.json``.
  2. Build FFmpeg ``subtitles`` (libass) burn-in commands enforcing >= 42 pt font size and
     vertical safe-area bottom margin.
  3. Optionally attach a non-blocking ``ShortCaptionTrack`` overlay updater to a Manim scene
     without ever calling ``sync_to()`` or blocking scene timeline animations.

CLI:
  python scripts/short_captions.py --words data/words.json --srt out.ar.srt --vtt out.ar.vtt [--max-cpl 16]
"""
from __future__ import annotations

import argparse
import math
import re
import subprocess
import sys
from pathlib import Path

_TEMPLATE_ROOT = Path(__file__).resolve().parent.parent
if str(_TEMPLATE_ROOT) not in sys.path:
    sys.path.insert(0, str(_TEMPLATE_ROOT))
if str(_TEMPLATE_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(_TEMPLATE_ROOT / "scripts"))

from arabic_text import AR_FONT
from captions import build_cues, load_words, parse_subtitles, ts, validate, visible_len, write_srt
from theme_vertical import (
    MIN_FONT_SIZE,
    PIXEL_HEIGHT_4K,
    PIXEL_WIDTH_4K,
    SAFE_MARGIN_BOTTOM,
    SAFE_MARGIN_LEFT,
    SAFE_MARGIN_RIGHT,
    enforce_vertical_font_size,
)

SHORTS_MAX_CPL = 28
SAFE_MARGIN_RIGHT_RATIO = max(0.18, SAFE_MARGIN_RIGHT)
SAFE_MARGIN_BOTTOM_RATIO = max(0.35, SAFE_MARGIN_BOTTOM)
SAFE_MARGIN_LEFT_RATIO = max(0.05, SAFE_MARGIN_LEFT)
VTT_SAFE_ZONE_SETTINGS = "line:62% position:44% align:middle"
_VTT_TIMING_LINE_RE = re.compile(
    r"^\d{2}:\d{2}:\d{2}\.\d{3}\s+-->\s+\d{2}:\d{2}:\d{2}\.\d{3}(.*)$"
)


def write_short_vtt(
    cues: list[dict],
    path: str | Path,
    language: str = "ar",
    cue_settings: str = VTT_SAFE_ZONE_SETTINGS,
) -> None:
    """Write Shorts WebVTT (Arabic or English) with platform safe-zone cue settings."""
    header = f"WEBVTT\nKind: captions\nLanguage: {language}\n"
    suffix = f" {cue_settings.strip()}" if cue_settings.strip() else ""
    out = [header] + [
        f"{ts(c['start'], '.')} --> {ts(c['end'], '.')}{suffix}\n" + "\n".join(c["lines"]) + "\n"
        for c in cues
    ]
    Path(path).write_text("\n".join(out), encoding="utf-8")


def validate_short_vtt(
    vtt_text: str,
    *,
    expected_language: str = "ar",
    max_cpl: int = SHORTS_MAX_CPL,
) -> list[str]:
    """Validate Shorts WebVTT headers, safe-zone cue settings (`line:62% position:44%`), and <= 28 CPL."""
    if max_cpl > SHORTS_MAX_CPL:
        raise ValueError(f"Shorts max_cpl must be <= {SHORTS_MAX_CPL}; got {max_cpl}")
    errors: list[str] = []
    lines = [ln.rstrip("\r") for ln in vtt_text.splitlines()]
    if not lines or lines[0].strip() != "WEBVTT":
        errors.append("Shorts WebVTT must start with 'WEBVTT'")
    headers: list[str] = []
    idx = 1
    while idx < len(lines) and lines[idx].strip() != "":
        headers.append(lines[idx].strip())
        idx += 1
    if "Kind: captions" not in headers:
        errors.append("Shorts WebVTT missing 'Kind: captions' header")
    if f"Language: {expected_language}" not in headers:
        errors.append(f"Shorts WebVTT missing 'Language: {expected_language}' header")

    timing_count = 0
    for ln in lines[idx:]:
        m = _VTT_TIMING_LINE_RE.match(ln.strip())
        if m:
            timing_count += 1
            settings = m.group(1)
            if "line:62%" not in settings or "position:44%" not in settings:
                errors.append(
                    f"Shorts VTT cue {timing_count} missing safe-zone settings 'line:62% position:44%': {ln.strip()!r}"
                )
    if timing_count == 0:
        errors.append("Shorts WebVTT contains zero timed cues")

    cues = parse_subtitles(vtt_text)
    for cue_idx, cue in enumerate(cues, 1):
        for cue_line in cue["lines"]:
            vlen = visible_len(cue_line)
            if vlen > max_cpl:
                errors.append(f"Shorts VTT cue {cue_idx} exceeds {max_cpl} CPL ({vlen}): {cue_line!r}")
    return errors


def generate_short_captions(
    words_path: str | Path,
    srt_out: str | Path | None = None,
    vtt_out: str | Path | None = None,
    max_cpl: int = 16,
    max_cps: float = 20.0,
    apply_rtl: bool = True,
    language: str = "ar",
):
    """Generate and validate Shorts captions (<= 28 CPL, safe-zone WebVTT) independently of SyncedScene."""
    if max_cpl > SHORTS_MAX_CPL:
        raise ValueError(f"Shorts max_cpl must be <= {SHORTS_MAX_CPL}; got {max_cpl}")
    words = load_words(words_path)
    cues = build_cues(words, max_cpl=max_cpl, max_cps=max_cps, apply_rtl=apply_rtl)
    problems = validate(cues, max_cpl=max_cpl, max_cps=max_cps, require_rtl_marks=apply_rtl)
    if srt_out:
        write_srt(cues, srt_out)
    if vtt_out:
        write_short_vtt(cues, vtt_out, language=language)
    return cues, problems


DEFAULT_FFMPEG_TIMEOUT = 600
_FFMPEG_FILTER_ESCAPE_CHARS = ("\\", ":", "'", "[", "]", ",", ";")


def _reject_control_chars(raw: str, label: str = "path") -> str:
    if not raw:
        raise ValueError(f"{label} must not be empty")
    if any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in raw):
        raise ValueError(f"Unsafe {label} {raw!r}: ASCII control characters are forbidden")
    return raw


def _escape_ffmpeg_path(path: str | Path) -> str:
    """Strictly escape a file path for FFmpeg filtergraph arguments.

    Rejects empty paths and ASCII control characters (< 0x20 or 0x7F), and escapes
    ``\\``, ``:``, ``'``, ``[``, ``]``, ``,``, and ``;`` in safe order.
    """
    raw = _reject_control_chars(str(path), label="FFmpeg filter path")
    escaped = raw
    for ch in _FFMPEG_FILTER_ESCAPE_CHARS:
        escaped = escaped.replace(ch, f"\\{ch}")
    return escaped


escape_ffmpeg_filter_path = _escape_ffmpeg_path


def _safe_ffmpeg_io_path(path: str | Path, label: str = "path") -> str:
    """Reject control characters and guard leading-hyphen relative paths against CLI flag parsing."""
    raw = _reject_control_chars(str(path), label=label)
    if raw.startswith("-") and raw != "-":
        return f"./{raw}"
    return raw


def to_ffmpeg_ass_style(
    video_width: int = PIXEL_WIDTH_4K,
    video_height: int = PIXEL_HEIGHT_4K,
    *,
    font_name: str = AR_FONT,
    font_size: int = MIN_FONT_SIZE,
    margin_v: int | None = None,
    margin_r: int | None = None,
    margin_l: int | None = None,
) -> dict[str, int | str]:
    """Return FFmpeg/libass ASS style parameters scaled to ``video_width x video_height``.

    Includes explicit ``PlayResX`` / ``PlayResY`` plus enforced ``MarginR >= 18%`` and
    ``MarginV >= 35%`` safe zones so ``libass`` never renders captions off-screen or at
    the top of 4K vertical frames.
    """
    if font_name != AR_FONT:
        raise ValueError(f"Only {AR_FONT!r} is permitted for burned captions; got {font_name!r}")
    if video_width <= 0 or video_height <= 0:
        raise ValueError(f"Vertical video dimensions must be positive; got {video_width}x{video_height}")

    safe_size = int(enforce_vertical_font_size(font_size))
    min_margin_v = math.ceil(video_height * SAFE_MARGIN_BOTTOM_RATIO)
    min_margin_r = math.ceil(video_width * SAFE_MARGIN_RIGHT_RATIO)
    min_margin_l = math.ceil(video_width * SAFE_MARGIN_LEFT_RATIO)

    resolved_v = max(int(margin_v), min_margin_v) if margin_v is not None else min_margin_v
    resolved_r = max(int(margin_r), min_margin_r) if margin_r is not None else min_margin_r
    resolved_l = max(int(margin_l), min_margin_l) if margin_l is not None else min_margin_l

    return {
        "PlayResX": int(video_width),
        "PlayResY": int(video_height),
        "FontName": font_name,
        "FontSize": safe_size,
        "Bold": 1,
        "PrimaryColour": "&H00FFFFFF",
        "BackColour": "&H1E471024",
        "BorderStyle": 3,
        "Outline": 1,
        "Shadow": 0,
        "Alignment": 2,
        "MarginL": resolved_l,
        "MarginR": resolved_r,
        "MarginV": resolved_v,
    }


def build_subtitle_filter(
    subtitle_path: str | Path,
    *,
    video_width: int = PIXEL_WIDTH_4K,
    video_height: int = PIXEL_HEIGHT_4K,
    font_name: str = AR_FONT,
    font_size: int = MIN_FONT_SIZE,
    margin_v: int | None = None,
    margin_r: int | None = None,
    margin_l: int | None = None,
) -> str:
    """Build an FFmpeg ``subtitles`` filter string with explicit PlayResX/PlayResY and safe margins."""
    sub_escaped = _escape_ffmpeg_path(subtitle_path)
    ass_style = to_ffmpeg_ass_style(
        video_width=video_width,
        video_height=video_height,
        font_name=font_name,
        font_size=font_size,
        margin_v=margin_v,
        margin_r=margin_r,
        margin_l=margin_l,
    )
    style = ",".join(f"{k}={v}" for k, v in ass_style.items())
    return f"subtitles='{sub_escaped}':force_style='{style}'"


def build_burn_captions_cmd(
    video_in: str | Path,
    subtitle_path: str | Path,
    video_out: str | Path,
    font_name: str = AR_FONT,
    font_size: int = MIN_FONT_SIZE,
    margin_v: int | None = None,
    crf: str = "16",
    preset: str = "medium",
    *,
    video_width: int = PIXEL_WIDTH_4K,
    video_height: int = PIXEL_HEIGHT_4K,
    margin_r: int | None = None,
    margin_l: int | None = None,
) -> list[str]:
    """Build an FFmpeg command to burn RTL Arabic captions onto a vertical Short post-render."""
    safe_video_in = _safe_ffmpeg_io_path(video_in, label="video_in")
    safe_video_out = _safe_ffmpeg_io_path(video_out, label="video_out")
    vf = build_subtitle_filter(
        subtitle_path,
        video_width=video_width,
        video_height=video_height,
        font_name=font_name,
        font_size=font_size,
        margin_v=margin_v,
        margin_r=margin_r,
        margin_l=margin_l,
    )
    return [
        "ffmpeg",
        "-y",
        "-i",
        safe_video_in,
        "-vf",
        vf,
        "-c:v",
        "libx264",
        "-preset",
        preset,
        "-crf",
        str(crf),
        "-pix_fmt",
        "yuv420p",
        "-c:a",
        "copy",
        "-movflags",
        "+faststart",
        safe_video_out,
    ]


class ShortCaptionTrack:
    """Non-blocking caption track that resolves the active cue for any timestamp ``t``."""

    def __init__(self, cues: list[dict]):
        self.cues = sorted(cues, key=lambda c: c["start"])

    def active_cue(self, t: float) -> dict | None:
        for cue in self.cues:
            if cue["start"] <= t <= cue["end"]:
                return cue
            if cue["start"] > t:
                break
        return None

    def attach_non_blocking_overlay(self, scene, caption_factory, text_size: float = MIN_FONT_SIZE):
        """Attach a time-driven updater to ``scene`` without calling ``sync_to()`` or ``play()``.

        Prebuilds caption mobjects once (avoiding Pango calls inside updaters) and swaps visibility
        purely based on ``scene.now``.
        """
        from manim import VGroup

        safe_size = enforce_vertical_font_size(text_size)
        prebuilt = [(cue["start"], cue["end"], caption_factory(cue["lines"], text_size=safe_size)) for cue in self.cues]
        container = VGroup()
        container.lint_ignore = True
        state = {"active_idx": None}

        def _update(mob, _dt):
            t = getattr(scene, "now", getattr(scene, "time", 0.0))
            found = None
            for idx, (s, e, _) in enumerate(prebuilt):
                if s <= t <= e:
                    found = idx
                    break
            if found != state["active_idx"]:
                mob.submobjects.clear()
                if found is not None:
                    mob.add(prebuilt[found][2])
                state["active_idx"] = found

        container.add_updater(_update)
        scene.add(container)
        return container


def main(argv=None):
    p = argparse.ArgumentParser(description="Decoupled Shorts Arabic caption generator & optional FFmpeg burner.")
    p.add_argument("--words", required=True, help="Word timestamps JSON")
    p.add_argument("--srt", help="Output SRT path")
    p.add_argument("--vtt", help="Output WebVTT path")
    p.add_argument("--max-cpl", type=int, default=16)
    p.add_argument("--max-cps", type=float, default=20.0)
    p.add_argument("--burn-video", help="Optional rendered Short MP4 to burn SRT captions into")
    p.add_argument("--burn-out", help="Output path for burned-in Short MP4")
    p.add_argument("--font-size", type=int, default=MIN_FONT_SIZE)
    args = p.parse_args(argv)

    cues, problems = generate_short_captions(
        args.words,
        srt_out=args.srt,
        vtt_out=args.vtt,
        max_cpl=args.max_cpl,
        max_cps=args.max_cps,
    )
    print(f"{len(cues)} short cues, {len(problems)} rule violations")
    for idx, reason in problems[:20]:
        print(f"  cue {idx}: {reason}")
    if problems:
        sys.exit(1)

    if args.burn_video:
        if not args.srt or not args.burn_out:
            sys.exit("--burn-video requires both --srt and --burn-out")
        cmd = build_burn_captions_cmd(args.burn_video, args.srt, args.burn_out, font_size=args.font_size)
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=DEFAULT_FFMPEG_TIMEOUT)
        if proc.returncode:
            sys.exit(f"FAILED burn-in: {proc.stderr[-1500:]}")
    sys.exit(0)


if __name__ == "__main__":
    main()
