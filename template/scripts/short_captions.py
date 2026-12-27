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
import subprocess
import sys
from pathlib import Path

_TEMPLATE_ROOT = Path(__file__).resolve().parent.parent
if str(_TEMPLATE_ROOT) not in sys.path:
    sys.path.insert(0, str(_TEMPLATE_ROOT))
if str(_TEMPLATE_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(_TEMPLATE_ROOT / "scripts"))

from arabic_text import AR_FONT
from captions import build_cues, load_words, validate, write_srt, write_vtt
from theme_vertical import MIN_FONT_SIZE, enforce_vertical_font_size


def generate_short_captions(
    words_path: str | Path,
    srt_out: str | Path | None = None,
    vtt_out: str | Path | None = None,
    max_cpl: int = 16,
    max_cps: float = 20.0,
    apply_rtl: bool = True,
):
    """Generate and validate Shorts Arabic captions independently of SyncedScene."""
    words = load_words(words_path)
    cues = build_cues(words, max_cpl=max_cpl, max_cps=max_cps, apply_rtl=apply_rtl)
    problems = validate(cues, max_cpl=max_cpl, max_cps=max_cps, require_rtl_marks=apply_rtl)
    if srt_out:
        write_srt(cues, srt_out)
    if vtt_out:
        write_vtt(cues, vtt_out)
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


def build_burn_captions_cmd(
    video_in: str | Path,
    subtitle_path: str | Path,
    video_out: str | Path,
    font_name: str = AR_FONT,
    font_size: int = MIN_FONT_SIZE,
    margin_v: int = 672,
    crf: str = "16",
    preset: str = "medium",
) -> list[str]:
    """Build an FFmpeg command to burn RTL Arabic captions onto a vertical Short post-render."""
    if font_name != AR_FONT:
        raise ValueError(f"Only {AR_FONT!r} is permitted for burned captions; got {font_name!r}")
    safe_size = int(enforce_vertical_font_size(font_size))
    safe_video_in = _safe_ffmpeg_io_path(video_in, label="video_in")
    safe_video_out = _safe_ffmpeg_io_path(video_out, label="video_out")
    sub_escaped = _escape_ffmpeg_path(subtitle_path)
    style = (
        f"FontName={font_name},FontSize={safe_size},Bold=1,"
        f"PrimaryColour=&H00FFFFFF,BackColour=&H1E471024,BorderStyle=3,"
        f"Outline=1,Shadow=0,Alignment=2,MarginV={margin_v}"
    )
    vf = f"subtitles='{sub_escaped}':force_style='{style}'"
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
