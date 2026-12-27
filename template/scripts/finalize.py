#!/usr/bin/env python3
"""Mix narration + timeline sounds (+ music bed), normalise loudness, encode, verify. ffmpeg + ffprobe only.

  python finalize.py --video Scene_silent.mp4 --voice narration.wav --out Name_v3.mp4 \
      [--timeline Scene.timeline.json] [--standard youtube|ebu|atsc|short] \
      [--music bed.wav --music-db -26] [--codec h264|prores] [--crf 14] [--preset slow]

Pipeline: mix (voice + timeline sounds at their times, music ducked under the voice) -> loudnorm pass 1
(measure) -> pass 2 (linear gain to the standard's LUFS / true peak) -> encode -> verify codec, pixel
format, colour tags, duration, loudness. Exit code 1 if any verification fails. Always writes a NEW file:
refuses to overwrite --out.

--codec h264    (default) MP4, High profile, 4:2:0 8-bit, 2 B-frames, closed GOP of fps/2, CABAC, AAC-LC 48 kHz
                384 kbps stereo, fast start, no edit list. Starts at --crf 14; for 4K60 flat graphics CRF 16-18
                is usually enough (the frame audit decides). Delivered in chat as a compressed preview;
                the master goes by the project's upload path, not as a chat attachment.
--codec prores  QuickTime .mov, ProRes 422 HQ 10-bit 4:2:2, PCM 24-bit 48 kHz: archive / institutional master.

Loudness standards (--standard): youtube -14 LUFS / -1 dBTP (web playback) | ebu -23 / -1 (EBU R 128)
| atsc -24 / -2 (ATSC A/85) | short -16 / -1 (ITU-R BS.2434 short-form). loudnorm resamples to 192 kHz
internally (forced back to 48 kHz here) and misbehaves on clips shorter than ~3 s.

AAC priming: the native AAC encoder prepends 1024 samples (21.3 ms) and an MP4 without edit list does not skip them, so audio
would play 21 ms late (measured: +21.2 ms at 60 fps = 1.3 frames). The first 1024 samples of the final mix are trimmed before
the AAC encode to cancel it (measured result: <= 1 ms). This assumes the native aac encoder (not libfdk_aac) and the mix needs
>= 21 ms of leading silence (ideally >= 25 ms); a warning says otherwise. Speech starting before 21.3 ms is clipped.

Colour: Manim's ffmpeg pipe codes RGB->YUV with the BT.601 matrix and writes no colour tags, while
players read untagged HD as BT.709 (measured shift up to 17 levels per channel). Untagged or BT.601 input
is converted to BT.709 here and tagged BT.709; BT.709-tagged input is only re-tagged. Tagging uses the
h264_metadata bitstream filter (FFmpeg 6+ compatible); scale's out_primaries/out_transfer need FFmpeg 8+.
"""
import argparse
import array
import json
import math
import re
import subprocess
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

from mp4_atoms import inspect_mp4

STANDARDS = {"youtube": (-14.0, -1.0, 1.0), "ebu": (-23.0, -1.0, 0.5), "atsc": (-24.0, -2.0, 2.0), "short": (-16.0, -1.0, 1.0)}
MIN_GAIN_DB = -60.0
MAX_GAIN_DB = 24.0
DEFAULT_FFMPEG_TIMEOUT = 600
DEFAULT_FFPROBE_TIMEOUT = 30


def _safe_ffmpeg_io_path(path, label="path"):
    """Reject ASCII control characters and guard leading-hyphen relative paths against CLI flag parsing."""
    raw = str(path)
    if not raw:
        raise ValueError(f"{label} must not be empty")
    if any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in raw):
        raise ValueError(f"Unsafe {label} {raw!r}: ASCII control characters are forbidden")
    if raw.startswith("-") and raw != "-":
        return f"./{raw}"
    return raw


def _reject_traversal(path, label="path"):
    """Reject explicit parent-directory traversal segments even when no base_dir is supplied."""
    p = Path(path)
    if ".." in p.parts:
        raise ValueError(f"Unsafe {label} {path!r}: parent directory traversal ('..') is forbidden")
    return p


def validate_contained_path(path, base_dir, label="path"):
    """Resolve `path` against `base_dir` and reject any traversal or symlink escaping `base_dir`."""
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


def validate_gain_db(value, label="gain_db", min_db=MIN_GAIN_DB, max_db=MAX_GAIN_DB):
    """Validate an audio gain value in dB: finite float within [min_db, max_db]."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"Invalid {label}: expected finite number, got {value!r}")
    val = float(value)
    if not math.isfinite(val):
        raise ValueError(f"Invalid {label}: must be finite, got {value!r}")
    if val < min_db or val > max_db:
        raise ValueError(f"Out-of-range {label}: {val} dB (allowed [{min_db}, {max_db}] dB)")
    return val


def run(cmd, timeout=DEFAULT_FFMPEG_TIMEOUT):
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, timeout=timeout)
    if p.returncode:
        sys.exit(f"FAILED: {' '.join(map(str, cmd))}\n{p.stderr[-1800:]}")
    return p


def probe(path, stream, fields, timeout=DEFAULT_FFPROBE_TIMEOUT):
    out = run(
        ["ffprobe", "-v", "error", "-select_streams", stream, "-show_entries",
         f"stream={fields}", "-of", "json", "-i", _safe_ffmpeg_io_path(path, label="probe path")],
        timeout=timeout,
    ).stdout
    return json.loads(out)["streams"][0]


def duration(path, timeout=DEFAULT_FFPROBE_TIMEOUT):
    return float(
        run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
             "-i", _safe_ffmpeg_io_path(path, label="duration path")],
            timeout=timeout,
        ).stdout
    )


def measure(path, timeout=DEFAULT_FFMPEG_TIMEOUT):
    """Integrated loudness (LUFS) and true peak (dBTP) of an audio or video file."""
    err = run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", _safe_ffmpeg_io_path(path, label="measure path"),
         "-map", "0:a:0", "-af", "ebur128=peak=true", "-f", "null", "-"],
        timeout=timeout,
    ).stderr
    tail = err[err.rfind("Summary:"):]
    return (float(re.search(r"I:\s+(-?[\d.]+) LUFS", tail).group(1)),
            float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", tail).group(1)))


def lead_peak(wav, samples=1024, timeout=DEFAULT_FFPROBE_TIMEOUT):
    """Peak (linear, 0-1) of the first `samples` samples of the mix: must be near silent before trimming."""
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", _safe_ffmpeg_io_path(wav, label="wav"), "-ac", "1", "-ar", "48000", "-f", "f32le", "-"],
        capture_output=True,
        timeout=timeout,
    ).stdout[: samples * 4]
    a = array.array("f")
    a.frombytes(raw[: len(raw) // 4 * 4])
    return max((abs(x) for x in a), default=0.0)


def build_mix_cmd(voice, sounds, music, music_db, dur, wav, base_dir=None):
    """Build the FFmpeg amix command writing 32-bit float WAV (pcm_f32le) to prevent integer clipping before loudnorm."""
    if base_dir is not None:
        voice = str(validate_contained_path(voice, base_dir, label="voice"))
    else:
        _reject_traversal(voice, label="voice")

    cmd, graph, labels = ["ffmpeg", "-y", "-i", _safe_ffmpeg_io_path(voice, label="voice")], [], []
    if music:
        music_gain = validate_gain_db(music_db, label="music_db")
        if base_dir is not None:
            music = str(validate_contained_path(music, base_dir, label="music"))
        else:
            _reject_traversal(music, label="music")
        graph.append("[0:a]aresample=48000,aformat=channel_layouts=stereo,asplit=2[v][vkey]")
    else:
        graph.append("[0:a]aresample=48000,aformat=channel_layouts=stereo[v]")
    labels.append("[v]")
    k = 1
    for idx, s in enumerate(sounds):
        sound_file = s["file"]
        if base_dir is not None:
            sound_file = str(validate_contained_path(sound_file, base_dir, label=f"sounds[{idx}].file"))
        else:
            _reject_traversal(sound_file, label=f"sounds[{idx}].file")
        gain = validate_gain_db(s.get("gain_db", 0), label=f"sounds[{idx}].gain_db")
        cmd += ["-i", _safe_ffmpeg_io_path(sound_file, label=f"sounds[{idx}].file")]
        graph.append(f"[{k}:a]aresample=48000,aformat=channel_layouts=stereo,"
                     f"adelay={int(round(s['t'] * 1000))}:all=1,volume={gain}dB[s{k}]")
        labels.append(f"[s{k}]")
        k += 1
    if music:
        cmd += ["-stream_loop", "-1", "-i", _safe_ffmpeg_io_path(music, label="music")]
        graph.append(f"[{k}:a]aresample=48000,aformat=channel_layouts=stereo,volume={music_gain}dB,atrim=0:{dur}[bed]")
        # sidechain: the voice pushes the bed down while speech is present
        graph.append("[bed][vkey]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=400[duck]")
        labels.append("[duck]")
    graph.append(f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0:duration=longest,"
                 f"apad=whole_dur={dur},atrim=0:{dur}[m]")
    return cmd + ["-filter_complex", ";".join(graph), "-map", "[m]", "-c:a", "pcm_f32le", "-ar", 48000, _safe_ffmpeg_io_path(wav, label="wav")]


def mix(voice, sounds, music, music_db, dur, wav, base_dir=None):
    """voice at t=0 plus each timeline sound at its time; music bed ducked under the voice; padded/trimmed to dur."""
    run(build_mix_cmd(voice, sounds, music, music_db, dur, wav, base_dir=base_dir))


def build_normalise_pass2_cmd(src, dst, lufs, tp, measured, lra=11):
    """Build pass-2 linear loudnorm command outputting 32-bit float WAV (pcm_f32le) at 48 kHz."""
    base = f"loudnorm=I={lufs}:TP={tp}:LRA={lra}"
    second = (f"{base}:measured_I={measured['input_i']}:measured_TP={measured['input_tp']}:measured_LRA={measured['input_lra']}"
              f":measured_thresh={measured['input_thresh']}:offset={measured['target_offset']}:linear=true")
    return ["ffmpeg", "-y", "-i", _safe_ffmpeg_io_path(src, label="src"), "-af", second, "-c:a", "pcm_f32le", "-ar", 48000, _safe_ffmpeg_io_path(dst, label="dst")]


def normalise(src, dst, lufs, tp, lra=11):
    base = f"loudnorm=I={lufs}:TP={tp}:LRA={lra}"
    err = run(["ffmpeg", "-hide_banner", "-i", _safe_ffmpeg_io_path(src, label="src"), "-af", base + ":print_format=json", "-f", "null", "-"]).stderr
    m = json.loads(err[err.rfind("{"):err.rfind("}") + 1])
    run(build_normalise_pass2_cmd(src, dst, lufs, tp, m, lra=lra))  # loudnorm resamples to 192 kHz: force 48 kHz float32


def check_true_peak(peak, ceiling):
    """Strict true-peak verification: any exceedance above the configured dBTP ceiling fails."""
    return peak <= ceiling


def color_filter(video, pix_fmt):
    # FFmpeg 6+ compatible: scale converts the matrix only. The VUI colour tags
    # (primaries/transfer) are set by the h264_metadata bitstream filter in encode(),
    # because scale's out_primaries/out_transfer options need FFmpeg 8+ and the
    # -color_primaries/-color_trc output flags alone do not survive the filtergraph.
    matrix = probe(video, "v:0", "color_space").get("color_space", "unknown")
    if matrix == "bt709":
        return f"format={pix_fmt}"
    return ("scale=in_color_matrix=bt601:in_range=tv,format=gbrp,"
            f"scale=out_color_matrix=bt709:out_range=tv,format={pix_fmt}")


def encode(video, audio, out, codec, crf, preset, vdur):
    fps = Fraction(probe(video, "v:0", "r_frame_rate")["r_frame_rate"])
    tags = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
    vf = color_filter(video, "yuv420p" if codec == "h264" else "yuv422p10le")
    if codec == "h264":
        pix = "yuv420p"
        v = ["-c:v", "libx264", "-preset", preset, "-crf", crf, "-profile:v", "high", "-bf", 2,
             "-g", round(fps / 2), "-flags", "+cgop", "-coder", "cabac",
             "-bsf:v", "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0"]
        a = ["-af", f"atrim=start_sample=1024,asetpts=PTS-STARTPTS,apad=whole_dur={vdur}", "-c:a", "aac", "-b:a", "384k"]
        mov = ["-movflags", "+faststart+negative_cts_offsets", "-use_editlist", 0]
    else:  # prores 422 HQ master: h264_metadata does not apply; tag via setparams in the filtergraph
        pix = "yuv422p10le"
        vf += ",setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv"
        v = ["-c:v", "prores_ks", "-profile:v", 3, "-vendor", "apl0"]
        a = ["-c:a", "pcm_s24le"]
        mov = ["-use_editlist", 0]
    run(["ffmpeg", "-y", "-i", _safe_ffmpeg_io_path(video, label="video"), "-i", _safe_ffmpeg_io_path(audio, label="audio"), "-map", "0:v:0", "-map", "1:a:0",
         "-vf", vf, *v, "-pix_fmt", pix, *tags, *a, "-ar", 48000, *mov, _safe_ffmpeg_io_path(out, label="out")])


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument("--video", required=True, help="silent Manim render")
    a.add_argument("--voice", required=True, help="narration audio")
    a.add_argument("--timeline", help="*.timeline.json written by SyncedScene (sounds[])")
    a.add_argument("--out", required=True)
    a.add_argument("--base-dir", default=None, help="allowed root directory for path containment (default: cwd)")
    a.add_argument("--codec", choices=["h264", "prores"], default="h264")
    a.add_argument("--crf", default="14", help="h264 quality, lower = better. Start at 14; for 4K60 flat graphics 16-18 is usually enough; the frame audit decides")
    a.add_argument("--preset", default="slow", help="x264 preset: ultrafast ... veryslow")
    a.add_argument("--standard", choices=STANDARDS, default="youtube", help="loudness standard")
    a.add_argument("--music", help="music bed, ducked under the voice")
    a.add_argument("--music-db", type=float, default=-26.0, help="bed level before ducking (dB)")
    a.add_argument("--tolerance-frames", type=int, default=2, help="allowed video/audio length mismatch; use the chapter count for chaptered videos")
    a = a.parse_args(argv)
    base_dir = Path(a.base_dir).resolve() if a.base_dir else Path.cwd().resolve()
    try:
        out = validate_contained_path(a.out, base_dir, label="out")
        video_path = validate_contained_path(a.video, base_dir, label="video")
        voice_path = validate_contained_path(a.voice, base_dir, label="voice")
        music_path = validate_contained_path(a.music, base_dir, label="music") if a.music else None
        timeline_path = validate_contained_path(a.timeline, base_dir, label="timeline") if a.timeline else None
        validate_gain_db(a.music_db, label="music_db")
    except ValueError as exc:
        sys.exit(str(exc))
    want = ".mp4" if a.codec == "h264" else ".mov"
    if out.suffix.lower() != want:
        sys.exit(f"--out must end in {want} for --codec {a.codec}")
    if out.exists():
        sys.exit(f"{out} exists: use a new file name for every version")
    lufs, tp, tol = STANDARDS[a.standard]

    sounds = json.loads(timeline_path.read_text(encoding="utf-8"))["sounds"] if timeline_path else []
    try:
        for idx, s in enumerate(sounds):
            validate_contained_path(s["file"], base_dir, label=f"sounds[{idx}].file")
            validate_gain_db(s.get("gain_db", 0), label=f"sounds[{idx}].gain_db")
    except ValueError as exc:
        sys.exit(str(exc))
    vdur = duration(video_path)
    with tempfile.TemporaryDirectory() as tmp:
        mixed, final = Path(tmp, "mix.wav"), Path(tmp, "final.wav")
        mix(voice_path, sounds, music_path, a.music_db, vdur, mixed, base_dir=base_dir)
        normalise(mixed, final, lufs, tp)
        warnings = []
        if a.codec == "h264" and lead_peak(final) > 0.003:
            warnings.append("the first 21 ms of the mix are not silent: AAC delay compensation trims audible audio; start the narration >= 0.1 s in")
        encode(video_path, final, out, a.codec, a.crf, a.preset, vdur)

    v = probe(out, "v:0", "codec_name,pix_fmt,width,height,r_frame_rate,color_space,color_primaries,color_transfer")
    got_lufs, peak = measure(out)
    frame = float(1 / Fraction(v["r_frame_rate"]))
    odur, adur = duration(out), float(probe(out, "a:0", "duration")["duration"])
    atoms = inspect_mp4(out)
    checks = {
        "codec": v["codec_name"] == ("h264" if a.codec == "h264" else "prores"),
        "pix_fmt": v["pix_fmt"] == ("yuv420p" if a.codec == "h264" else "yuv422p10le"),
        "color_tags_bt709": (v.get("color_space"), v.get("color_primaries"), v.get("color_transfer")) == ("bt709",) * 3,
        "no_edit_list": not atoms["edit_list"],
        "fast_start": atoms["fast_start"] if a.codec == "h264" else True,
        "loudness": abs(got_lufs - lufs) <= tol,
        "true_peak": check_true_peak(peak, tp),
        "duration": abs(odur - vdur) <= a.tolerance_frames * frame and abs(adur - vdur) <= a.tolerance_frames * frame,
    }
    print(json.dumps({"file": str(out), **v, "duration_s": round(odur, 3), "silent_video_s": round(vdur, 3),
                      "audio_s": round(adur, 3), "warnings": warnings, "standard": a.standard, "lufs": got_lufs, "true_peak_dbtp": peak,
                      "checks": checks}, indent=1))
    sys.exit(0 if all(checks.values()) else 1)


if __name__ == "__main__":
    main()
