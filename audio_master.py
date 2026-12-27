#!/usr/bin/env python3
"""7th Loop — Audio, Iraqi Voiceover Word-Cue Sync, SFX, Loudness Normalization,
4K60 Master & Vertical Shorts Packaging hooks.

Wraps the verified studio scripts in `template/scripts/` (`align_sentences.py`,
`finalize.py`, `captions.py`, `package_delivery.py`) with clean repo-relative
interfaces for the 14-chapter institutional Arabic Manim pipeline.
"""
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
TEMPLATE_SCRIPTS = REPO_ROOT / "template" / "scripts"
AUDIO_DIR = REPO_ROOT / "audio"
SFX_DIR = AUDIO_DIR / "sfx"
BUILD_DIR = REPO_ROOT / "build"
DELIVER_DIR = REPO_ROOT / "deliver"
SCRIPT_PATH = REPO_ROOT / "video" / "script-round36.txt"

if str(TEMPLATE_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(TEMPLATE_SCRIPTS))

import align_sentences as align_mod  # noqa: E402
import captions as cap_mod  # noqa: E402

# Subtle institutional SFX gain presets (dB relative to voiceover)
SFX_PRESETS = {
    "transition": {"file": "whoosh_soft.wav", "gain_db": -18.0},
    "hero_pop": {"file": "pop_subtle.wav", "gain_db": -16.0},
    "counter_tick": {"file": "tick_clean.wav", "gain_db": -22.0},
    "alert": {"file": "chime_low.wav", "gain_db": -15.0},
}

LOUDNESS_TARGETS = {
    "youtube": {"lufs": -14.0, "tp": -1.0},
    "short": {"lufs": -16.0, "tp": -1.0},
    "ebu": {"lufs": -23.0, "tp": -1.0},
    "atsc": {"lufs": -24.0, "tp": -2.0},
}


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
                       require_files=False):
    """Build a `finalize.py`-compatible timeline JSON (`{"sounds": [...]}`) from
    semantic cue events: list of `{"t": float, "preset": str}` or explicit `{"t", "file", "gain_db"}`."""
    sfx_dir = Path(sfx_dir)
    sounds = []
    for ev in cue_events:
        preset_name = ev.get("preset", "transition")
        preset = SFX_PRESETS.get(preset_name, SFX_PRESETS["transition"])
        rel_or_abs = ev.get("file") or preset["file"]
        sfx_path = Path(rel_or_abs) if Path(rel_or_abs).is_absolute() else (sfx_dir / rel_or_abs)
        if require_files and not sfx_path.exists():
            raise FileNotFoundError(f"Missing SFX asset: {sfx_path}")
        sounds.append({
            "t": round(float(ev["t"]), 3),
            "file": str(sfx_path),
            "gain_db": float(ev.get("gain_db", preset["gain_db"])),
            "preset": preset_name,
        })
    sounds.sort(key=lambda s: s["t"])
    payload = {"sounds": sounds}
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload, out_path


def script_to_word_timings(script_path=SCRIPT_PATH, wps=2.35, max_sec=None, para_pause=0.65):
    """Convert an Arabic script into provisional word-level timings tuned so
    reading speed stays comfortably within Netflix Arabic Timed Text <=20 CPS."""
    import re

    raw = Path(script_path).read_text(encoding="utf-8")
    paragraphs = [p.strip() for p in raw.splitlines() if p.strip()]
    words = []
    t = 0.0
    for pi, para in enumerate(paragraphs):
        for tok in [x for x in re.split(r"\s+", para) if x]:
            dur = max(0.32, len(tok) / 11.5, 1.0 / wps)
            if max_sec is not None and t + dur > max_sec:
                return words
            words.append({"word": tok, "start": round(t, 3), "end": round(t + dur, 3)})
            t += dur + 0.04
        if pi < len(paragraphs) - 1:
            t += para_pause
            if max_sec is not None and t >= max_sec:
                return words
    return words


def generate_captions_for_profile(script_path=SCRIPT_PATH, out_dir=DELIVER_DIR,
                                  stem="captions", max_cpl=42, max_cps=20.0,
                                  wps=2.35, max_sec=None, para_pause=0.65):
    """Single parameterized Arabic SRT + WebVTT generator for both 16:9 long-form
    (<=42 CPL) and 9:16 vertical Shorts/Reels (<=28 CPL)."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    words = script_to_word_timings(
        script_path=script_path, wps=wps, max_sec=max_sec, para_pause=para_pause,
    )
    cues = cap_mod.build_cues(words, max_cpl=max_cpl, max_cps=max_cps)
    problems = cap_mod.validate(cues, max_cpl=max_cpl, max_cps=max_cps)
    srt_path = out_dir / f"{stem}.ar.srt"
    vtt_path = out_dir / f"{stem}.ar.vtt"
    cap_mod.write_srt(cues, srt_path)
    cap_mod.write_vtt(cues, vtt_path)
    return srt_path, vtt_path, len(cues), problems


def generate_short_captions(script_path=SCRIPT_PATH, out_dir=DELIVER_DIR,
                            max_sec=55.0, max_cpl=28, wps=2.35):
    """Generate vertical Shorts / Reels Arabic captions (<=28 CPL, <=2 lines, <=20 CPS)."""
    return generate_captions_for_profile(
        script_path=script_path, out_dir=out_dir, stem="captions_short",
        max_cpl=max_cpl, max_cps=20.0, wps=wps, max_sec=max_sec, para_pause=0.45,
    )


def build_finalize_cmd(video_path, voice_path, out_path, timeline_path=None,
                       music_path=None, music_db=-26.0, standard="youtube",
                       codec="h264", crf=16, preset="slow", tolerance_frames=14):
    """Construct the `template/scripts/finalize.py` command for loudness-normalized
    4K60 H.264 delivery or ProRes 422 HQ archive mastering."""
    if standard not in LOUDNESS_TARGETS:
        raise ValueError(f"Unsupported loudness standard: {standard}")
    if codec not in ("h264", "prores"):
        raise ValueError(f"Unsupported codec: {codec}")
    cmd = [
        sys.executable, str(TEMPLATE_SCRIPTS / "finalize.py"),
        "--video", str(video_path),
        "--voice", str(voice_path),
        "--out", str(out_path),
        "--standard", standard,
        "--codec", codec,
        "--crf", str(crf),
        "--preset", preset,
        "--tolerance-frames", str(tolerance_frames),
    ]
    if timeline_path:
        cmd.extend(["--timeline", str(timeline_path)])
    if music_path:
        cmd.extend(["--music", str(music_path), "--music-db", str(music_db)])
    return cmd


def finalize_master(video_path, voice_path, out_path, **kwargs):
    """Execute 2-pass loudness normalization + BT.709 color tagging + AAC priming trim."""
    cmd = build_finalize_cmd(video_path, voice_path, out_path, **kwargs)
    subprocess.run(cmd, cwd=str(REPO_ROOT), check=True)
    return Path(out_path)


def build_vertical_short_cmd(input_video, out_video, subtitles_srt=None,
                             start_sec=0.0, duration_sec=50.0):
    """Construct an FFmpeg command to package a 1080x1920 vertical Short/Reel
    with centered hero framing, deep-indigo #12002B framing, and captions placed
    safely above the platform UI zone (MarginV=260)."""
    vf_parts = [
        "scale=1080:-2:flags=lanczos",
        "pad=1080:1920:(ow-iw)/2:(oh-ih)/2:color=#12002B",
    ]
    if subtitles_srt:
        from arabic_text import AR_FONT

        esc = str(subtitles_srt).replace("\\", "/").replace(":", "\\:")
        style = f"FontName={AR_FONT},FontSize=18,PrimaryColour=&H00E6F7FF,OutlineColour=&H002B0012,Outline=2,MarginV=260,Alignment=2"
        vf_parts.append(f"subtitles='{esc}':force_style='{style}'")
    cmd = [
        "ffmpeg", "-y",
        "-ss", f"{float(start_sec):.3f}",
        "-t", f"{float(duration_sec):.3f}",
        "-i", str(input_video),
        "-vf", ",".join(vf_parts),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "16", "-preset", "slow",
        "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
        "-movflags", "+faststart",
        str(out_video),
    ]
    return cmd


def render_vertical_short(input_video, out_video, subtitles_srt=None,
                          start_sec=0.0, duration_sec=50.0):
    """Render a 1080x1920 vertical Short/Reel from a rendered master or chapter."""
    out_video = Path(out_video)
    out_video.parent.mkdir(parents=True, exist_ok=True)
    cmd = build_vertical_short_cmd(
        input_video, out_video, subtitles_srt=subtitles_srt,
        start_sec=start_sec, duration_sec=duration_sec,
    )
    subprocess.run(cmd, cwd=str(REPO_ROOT), check=True)
    return out_video


def package_release(out_dir, files, qc_json=None, meta=None):
    """Bundle final deliverables with SHA-256 checksums and manifest.json."""
    cmd = [
        sys.executable, str(TEMPLATE_SCRIPTS / "package_delivery.py"),
        "--out", str(out_dir),
        "--files", *[str(f) for f in files],
    ]
    if qc_json:
        cmd.extend(["--qc", str(qc_json)])
    for k, v in (meta or {}).items():
        cmd.extend(["--meta", f"{k}={v}"])
    subprocess.run(cmd, cwd=str(REPO_ROOT), check=True)
    return Path(out_dir)


__all__ = [
    "AUDIO_DIR", "SFX_DIR", "BUILD_DIR", "DELIVER_DIR",
    "SFX_PRESETS", "LOUDNESS_TARGETS",
    "align_voiceover_cues", "build_sfx_timeline", "generate_short_captions",
    "build_finalize_cmd", "finalize_master",
    "build_vertical_short_cmd", "render_vertical_short", "package_release",
]
