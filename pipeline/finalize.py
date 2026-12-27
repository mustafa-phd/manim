#!/usr/bin/env python3
"""Broadcast-compliant audio/video mastering, 2-pass linear loudnorm, encoding, and verification.

Upgrades over template/scripts/finalize.py:
  - Closed 2-second GOP (`round(fps * 2)`, `-keyint_min`, `-sc_threshold 0`, `+cgop-ildct-ilme`)
  - Explicit AAC-LC (`-profile:a aac_low`) @ 48 kHz stereo
  - `-shortest` + `atrim=0:{vdur}` so audio never exceeds video duration
  - Bounded `lead_peak` WAV read (reads only the leading window, never decodes full 172 MB WAV)
  - Consolidated single `ffprobe` call per file (`probe_media`)
  - Deduplicated SFX inputs via `asplit` in `build_mix_cmd`
"""
from __future__ import annotations

import argparse
import array
import functools
import io
import json
import math
import re
import struct
import subprocess
import sys
import tempfile
import warnings
import wave
from collections import OrderedDict
from collections.abc import Mapping, Sequence
from fractions import Fraction
from pathlib import Path

try:
    from pipeline.audio_master import (
        BT709_COLOR_FLAGS,
        EXPORT_PROFILES,
        LOUDNORM_SHORT_CLIP_PAD_S,
        get_export_profile,
    )
    from pipeline.episode import DEFAULT_FFMPEG_TIMEOUT, DEFAULT_FFPROBE_TIMEOUT
    from pipeline.qc_core import inspect_mp4
except ImportError:
    from audio_master import (
        BT709_COLOR_FLAGS,
        EXPORT_PROFILES,
        LOUDNORM_SHORT_CLIP_PAD_S,
        get_export_profile,
    )
    from episode import DEFAULT_FFMPEG_TIMEOUT, DEFAULT_FFPROBE_TIMEOUT
    from qc_core import inspect_mp4

STANDARDS: dict[str, tuple[float, float, float]] = {
    "youtube": (-14.0, -1.0, 1.0),
    "ebu": (-23.0, -1.0, 0.5),
    "atsc": (-24.0, -2.0, 2.0),
}
MIN_GAIN_DB = -60.0
MAX_GAIN_DB = 24.0

GEMINI_TTS_INGEST_SAMPLE_RATE = 24000
GEMINI_TTS_INGEST_CHANNELS = 1
GEMINI_TTS_INGEST_SAMPLE_WIDTH = 2
MIN_LOUDNORM_DURATION_S = 0.4
AAC_PRIMING_TRIM_SAMPLES = 1024
MIN_AAC_TRIM_DURATION_S = AAC_PRIMING_TRIM_SAMPLES / 48000.0
RESAMPLER_SOXR = "aresample=48000:resampler=soxr:precision=28:dither_method=triangular"
RESAMPLER_FALLBACK = "aresample=48000:filter_size=256"
TTS_VOICE_PREP_STAGES = (
    "highpass=f=80",
    "equalizer=f=3200:t=q:w=1.4:g=-1.5",
    "equalizer=f=5200:t=q:w=1.2:g=1.2",
    "deesser=i=0.4:m=0.5:f=0.5:s=o",
    "acompressor=threshold=-18dB:ratio=2.5:attack=10:release=120:makeup=1.5",
    "alimiter=limit=0.8913:attack=5:release=50:level=disabled",
)


def _safe_ffmpeg_io_path(path: str | Path, label: str = "path") -> str:
    """Guard FFmpeg/ffprobe paths against control characters or option injection."""
    raw = str(path)
    if not raw or not raw.strip():
        raise ValueError(f"Empty {label}: {path!r}")
    for ch in raw:
        code = ord(ch)
        if code < 32 or code == 127:
            raise ValueError(f"Control character {ch!r} forbidden in {label}: {raw!r}")
    if raw.startswith("-"):
        return f"./{raw}"
    return raw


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


def _resample_48k_filter(use_soxr: bool | None = None, *, require_soxr: bool = False) -> str:
    """Return the high-precision 48 kHz resampler filter (`libsoxr` precision=28 with explicit guard)."""
    if use_soxr is False:
        if require_soxr:
            raise RuntimeError("libsoxr resampling is required (require_soxr=True), cannot disable soxr.")
        return RESAMPLER_FALLBACK
    supported = ffmpeg_supports_soxr()
    if supported:
        return RESAMPLER_SOXR
    if use_soxr is True or require_soxr:
        raise RuntimeError(
            "FFmpeg build lacks --enable-libsoxr; refusing silent degraded resampling fallback."
        )
    warnings.warn(
        "FFmpeg build lacks --enable-libsoxr; falling back to swr filter_size=256 resampling.",
        RuntimeWarning,
        stacklevel=2,
    )
    return RESAMPLER_FALLBACK


def _reject_traversal(path: str | Path, label: str = "path") -> Path:
    p = Path(path)
    if ".." in p.parts:
        raise ValueError(f"Unsafe {label} {path!r}: parent directory traversal ('..') is forbidden")
    return p


def validate_contained_path(path: str | Path, base_dir: str | Path, label: str = "path") -> Path:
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


def validate_gain_db(
    value: float,
    label: str = "gain_db",
    min_db: float = MIN_GAIN_DB,
    max_db: float = MAX_GAIN_DB,
) -> float:
    """Validate an audio gain value in dB: finite float within [min_db, max_db]."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"Invalid {label}: expected finite number, got {value!r}")
    val = float(value)
    if not math.isfinite(val):
        raise ValueError(f"Invalid {label}: must be finite, got {value!r}")
    if val < min_db or val > max_db:
        raise ValueError(f"Out-of-range {label}: {val} dB (allowed [{min_db}, {max_db}] dB)")
    return val


def wrap_gemini_tts_pcm_to_wav(
    pcm_input: bytes | bytearray | memoryview | str | Path,
    out_wav: str | Path,
    *,
    sample_rate: int = GEMINI_TTS_INGEST_SAMPLE_RATE,
    channels: int = GEMINI_TTS_INGEST_CHANNELS,
    sample_width: int = GEMINI_TTS_INGEST_SAMPLE_WIDTH,
    base_dir: str | Path | None = None,
) -> Path:
    """Wrap raw Gemini 3.8 Flash TTS 24 kHz 16-bit signed LE PCM into uncompressed WAV."""
    if sample_rate <= 0:
        raise ValueError(f"sample_rate must be positive, got {sample_rate!r}")
    if channels not in (1, 2):
        raise ValueError(f"channels must be 1 or 2, got {channels!r}")
    if sample_width != 2:
        raise ValueError(f"Gemini TTS PCM requires 16-bit (sample_width=2), got {sample_width!r}")

    dest = (
        validate_contained_path(out_wav, base_dir, label="out_wav")
        if base_dir is not None
        else _reject_traversal(out_wav, label="out_wav")
    )
    dest.parent.mkdir(parents=True, exist_ok=True)

    if isinstance(pcm_input, (bytes, bytearray, memoryview)):
        raw = bytes(pcm_input)
    else:
        src = (
            validate_contained_path(pcm_input, base_dir, label="pcm_input")
            if base_dir is not None
            else _reject_traversal(pcm_input, label="pcm_input")
        )
        if not src.is_file():
            raise FileNotFoundError(f"Gemini TTS PCM input not found: {src}")
        raw = src.read_bytes()

    if not raw:
        raise ValueError("Gemini TTS PCM input is empty")

    if len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WAVE":
        with wave.open(io.BytesIO(raw), "rb") as wf_in:
            if wf_in.getcomptype() != "NONE":
                raise ValueError(f"Expected uncompressed PCM WAV, got comptype={wf_in.getcomptype()!r}")
            if wf_in.getsampwidth() != sample_width:
                raise ValueError(f"Expected {sample_width * 8}-bit WAV, got {wf_in.getsampwidth() * 8}-bit")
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


def build_tts_voice_prep_filter(use_soxr: bool | None = None) -> str:
    """Build the Gemini 3.8 Flash TTS voice clarity chain aligned with `pipeline/audio_master.py`."""
    resample = _resample_48k_filter(use_soxr=use_soxr)
    return ",".join([
        resample,
        "aformat=sample_fmts=fltp:channel_layouts=stereo",
        *TTS_VOICE_PREP_STAGES,
    ])


def run(cmd: Sequence[object], timeout: float = DEFAULT_FFMPEG_TIMEOUT) -> subprocess.CompletedProcess[str]:
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, timeout=timeout)
    if p.returncode:
        sys.exit(f"FAILED: {' '.join(map(str, cmd))}\n{p.stderr[-1800:]}")
    return p


def probe_media(path: str | Path, timeout: float = DEFAULT_FFPROBE_TIMEOUT) -> dict[str, object]:
    """Run a SINGLE consolidated `ffprobe` call returning format and video/audio stream metadata."""
    out = run(
        [
            "ffprobe", "-v", "error",
            "-show_format", "-show_streams",
            "-of", "json",
            "-i", _safe_ffmpeg_io_path(path, label="probe path"),
        ],
        timeout=timeout,
    ).stdout
    payload = json.loads(out or "{}")
    streams = payload.get("streams") or []
    fmt = payload.get("format") or {}
    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    dur_raw = fmt.get("duration") or (video_stream or {}).get("duration") or (audio_stream or {}).get("duration")
    return {
        "format": fmt,
        "streams": streams,
        "video": video_stream,
        "audio": audio_stream,
        "duration": float(dur_raw) if dur_raw is not None else 0.0,
    }


def probe(path: str | Path, stream: str, fields: str, timeout: float = DEFAULT_FFPROBE_TIMEOUT) -> dict[str, object]:
    """Compatibility wrapper querying stream metadata via `probe_media`."""
    info = probe_media(path, timeout=timeout)
    if stream.startswith("v"):
        st = info["video"]
    elif stream.startswith("a"):
        st = info["audio"]
    else:
        st = (info["streams"] or [None])[0]  # type: ignore[index]
    if not isinstance(st, dict):
        raise RuntimeError(f"Stream {stream!r} not found in {path}")
    return st


def duration(path: str | Path, timeout: float = DEFAULT_FFPROBE_TIMEOUT) -> float:
    """Return media duration in seconds using consolidated `probe_media`."""
    return float(probe_media(path, timeout=timeout)["duration"])


def measure(path: str | Path, timeout: float = DEFAULT_FFMPEG_TIMEOUT) -> tuple[float, float]:
    """Integrated loudness (LUFS) and true peak (dBTP) of an audio or video file (audio-only with -vn)."""
    err = run(
        [
            "ffmpeg", "-hide_banner", "-nostats",
            "-i", _safe_ffmpeg_io_path(path, label="measure path"),
            "-vn", "-map", "0:a:0",
            "-af", "ebur128=peak=true",
            "-f", "null", "-",
        ],
        timeout=timeout,
    ).stderr
    tail = err[err.rfind("Summary:"):]
    return (
        float(re.search(r"I:\s+(-?[\d.]+) LUFS", tail).group(1)),  # type: ignore[union-attr]
        float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", tail).group(1)),  # type: ignore[union-attr]
    )


def _read_wav_lead_peak_bounded(wav_path: Path, samples: int = 1024) -> float | None:
    """Read ONLY the RIFF header and leading `samples` frames (at 48 kHz equivalent) of an
    uncompressed WAV file (`pcm_s16le`, `pcm_s24le`, `pcm_s32le`, `pcm_f32le`, `pcm_f64le`).
    Never reads or decodes the full file. Returns `None` if not a supported uncompressed WAV."""
    if not wav_path.is_file():
        return None
    try:
        with open(wav_path, "rb") as fh:
            header = fh.read(12)
            if len(header) < 12 or header[:4] != b"RIFF" or header[8:12] != b"WAVE":
                return None
            audio_format: int | None = None
            num_channels: int = 0
            sample_rate: int = 0
            bits_per_sample: int = 0
            data_size: int | None = None

            # Scan bounded RIFF chunks until both `fmt ` and `data` are located
            for _ in range(64):
                chdr = fh.read(8)
                if len(chdr) < 8:
                    return None
                chunk_id, chunk_size = struct.unpack("<4sI", chdr)
                if chunk_id == b"fmt ":
                    fmt_bytes = fh.read(min(chunk_size, 40))
                    if len(fmt_bytes) < 16:
                        return None
                    audio_format, num_channels, sample_rate, _, _, bits_per_sample = struct.unpack(
                        "<HHIIHH", fmt_bytes[:16]
                    )
                    if audio_format == 0xFFFE and len(fmt_bytes) >= 26:
                        # WAVE_FORMAT_EXTENSIBLE: decode SubFormat tag (1=PCM, 3=IEEE float)
                        audio_format = struct.unpack("<H", fmt_bytes[24:26])[0]
                    remaining = chunk_size - len(fmt_bytes)
                    if remaining > 0:
                        fh.seek(remaining, io.SEEK_CUR)
                    if chunk_size % 2 == 1:
                        fh.seek(1, io.SEEK_CUR)
                elif chunk_id == b"data":
                    data_size = chunk_size
                    break
                else:
                    fh.seek(chunk_size + (chunk_size % 2), io.SEEK_CUR)

            if (
                audio_format not in (1, 3)
                or num_channels <= 0
                or sample_rate <= 0
                or bits_per_sample not in (16, 24, 32, 64)
                or data_size is None
            ):
                return None

            bytes_per_sample = bits_per_sample // 8
            block_align = num_channels * bytes_per_sample
            # Compute bounded frame count equivalent to `samples` at 48 kHz
            frames_needed = max(1, int(math.ceil(samples * (sample_rate / 48000.0))))
            bytes_to_read = min(data_size, frames_needed * block_align)
            bytes_to_read = (bytes_to_read // block_align) * block_align
            if bytes_to_read <= 0:
                return 0.0
            raw = fh.read(bytes_to_read)
    except OSError:
        return None

    if not raw:
        return 0.0

    peak = 0.0
    if audio_format == 3 and bits_per_sample == 32:
        arr_f = array.array("f")
        arr_f.frombytes(raw[: (len(raw) // 4) * 4])
        if sys.byteorder != "little":
            arr_f.byteswap()
        for idx in range(0, len(arr_f), num_channels):
            mono = sum(arr_f[idx: idx + num_channels]) / num_channels
            val = abs(mono)
            if val > peak:
                peak = val
        return peak

    if audio_format == 3 and bits_per_sample == 64:
        arr_d = array.array("d")
        arr_d.frombytes(raw[: (len(raw) // 8) * 8])
        if sys.byteorder != "little":
            arr_d.byteswap()
        for idx in range(0, len(arr_d), num_channels):
            mono = sum(arr_d[idx: idx + num_channels]) / num_channels
            val = abs(mono)
            if val > peak:
                peak = val
        return peak

    if audio_format == 1 and bits_per_sample == 16:
        arr_h = array.array("h")
        arr_h.frombytes(raw[: (len(raw) // 2) * 2])
        if sys.byteorder != "little":
            arr_h.byteswap()
        for idx in range(0, len(arr_h), num_channels):
            mono = sum(arr_h[idx: idx + num_channels]) / (num_channels * 32768.0)
            val = abs(mono)
            if val > peak:
                peak = val
        return peak

    if audio_format == 1 and bits_per_sample == 24:
        n_frames = len(raw) // block_align
        for f_idx in range(n_frames):
            base = f_idx * block_align
            acc = 0.0
            for ch in range(num_channels):
                off = base + ch * 3
                b0, b1, b2 = raw[off], raw[off + 1], raw[off + 2]
                signed = b0 | (b1 << 8) | (b2 << 16)
                if signed & 0x800000:
                    signed -= 0x1000000
                acc += signed / 8388608.0
            val = abs(acc / num_channels)
            if val > peak:
                peak = val
        return peak

    if audio_format == 1 and bits_per_sample == 32:
        arr_i = array.array("i")
        arr_i.frombytes(raw[: (len(raw) // 4) * 4])
        if sys.byteorder != "little":
            arr_i.byteswap()
        for idx in range(0, len(arr_i), num_channels):
            mono = sum(arr_i[idx: idx + num_channels]) / (num_channels * 2147483648.0)
            val = abs(mono)
            if val > peak:
                peak = val
        return peak

    return None


def lead_peak(wav: str | Path, samples: int = 1024, timeout: float = DEFAULT_FFPROBE_TIMEOUT) -> float:
    """Peak (linear, 0-1) of the first `samples` samples (at 48 kHz) of the mix.

    Reads only the leading window directly from WAV files (never decodes full 172 MB WAVs),
    falling back to bounded FFmpeg (`-t` + `atrim=end_sample=...`) for non-WAV inputs.
    """
    n_samples = max(1, int(samples))
    wav_path = Path(wav)
    bounded = _read_wav_lead_peak_bounded(wav_path, samples=n_samples)
    if bounded is not None:
        return bounded

    window_s = max(0.05, (n_samples / 48000.0) + 0.02)
    raw = subprocess.run(
        [
            "ffmpeg", "-v", "error",
            "-i", _safe_ffmpeg_io_path(wav, label="wav"),
            "-t", f"{window_s:.4f}",
            "-ac", "1", "-ar", "48000",
            "-af", f"atrim=end_sample={n_samples}",
            "-f", "f32le", "-",
        ],
        capture_output=True,
        timeout=timeout,
    ).stdout[: n_samples * 4]
    a = array.array("f")
    a.frombytes(raw[: len(raw) // 4 * 4])
    return max((abs(x) for x in a), default=0.0)


def build_mix_cmd(
    voice: str | Path,
    sounds: Sequence[Mapping[str, object]],
    music: str | Path | None,
    music_db: float,
    dur: float,
    wav: str | Path,
    base_dir: str | Path | None = None,
    *,
    use_soxr: bool | None = None,
    tts_mastering: bool = False,
) -> list[str]:
    """Build the FFmpeg amix command writing 32-bit float WAV (pcm_f32le) with deduplicated SFX inputs."""
    if base_dir is not None:
        voice_s = str(validate_contained_path(voice, base_dir, label="voice"))
    else:
        _reject_traversal(voice, label="voice")
        voice_s = str(voice)

    resample = _resample_48k_filter(use_soxr=use_soxr)
    cmd: list[str] = ["ffmpeg", "-y", "-i", _safe_ffmpeg_io_path(voice_s, label="voice")]
    graph: list[str] = []
    labels: list[str] = []
    if tts_mastering:
        voice_prep = build_tts_voice_prep_filter(use_soxr=use_soxr)
        voice_pad = f"{voice_prep},apad=whole_dur={dur},atrim=0:{dur}"
    else:
        voice_pad = f"{resample},aformat=channel_layouts=stereo,apad=whole_dur={dur},atrim=0:{dur}"
    if music:
        music_gain = validate_gain_db(music_db, label="music_db")
        if base_dir is not None:
            music_s = str(validate_contained_path(music, base_dir, label="music"))
        else:
            _reject_traversal(music, label="music")
            music_s = str(music)
        graph.append(f"[0:a]{voice_pad},asplit=2[v][vkey]")
    else:
        music_s = None
        music_gain = 0.0
        graph.append(f"[0:a]{voice_pad}[v]")
    labels.append("[v]")

    # Deduplicate repeated SFX files into a single -i input per unique file using asplit
    grouped: OrderedDict[str, list[tuple[int, float]]] = OrderedDict()
    for idx, s in enumerate(sounds):
        sound_file = str(s["file"])
        if base_dir is not None:
            sound_file = str(validate_contained_path(sound_file, base_dir, label=f"sounds[{idx}].file"))
        else:
            _reject_traversal(sound_file, label=f"sounds[{idx}].file")
        gain = validate_gain_db(float(s.get("gain_db", 0)), label=f"sounds[{idx}].gain_db")
        delay_ms = int(round(float(s["t"]) * 1000.0))
        grouped.setdefault(sound_file, []).append((delay_ms, gain))

    k = 1
    cue_counter = 0
    for u_idx, (sound_file, instances) in enumerate(grouped.items()):
        cmd.extend(["-i", _safe_ffmpeg_io_path(sound_file, label=f"sfx[{u_idx}].file")])
        if len(instances) == 1:
            delay_ms, gain = instances[0]
            cue_counter += 1
            graph.append(
                f"[{k}:a]{resample},aformat=channel_layouts=stereo,"
                f"adelay={delay_ms}:all=1,volume={gain}dB[s{cue_counter}]"
            )
            labels.append(f"[s{cue_counter}]")
        else:
            split_labels = [f"[u{u_idx}_{j}]" for j in range(len(instances))]
            graph.append(
                f"[{k}:a]{resample},aformat=channel_layouts=stereo,"
                f"asplit={len(instances)}{''.join(split_labels)}"
            )
            for j, (delay_ms, gain) in enumerate(instances):
                cue_counter += 1
                graph.append(
                    f"[u{u_idx}_{j}]adelay={delay_ms}:all=1,volume={gain}dB[s{cue_counter}]"
                )
                labels.append(f"[s{cue_counter}]")
        k += 1

    if music_s is not None:
        cmd.extend(["-stream_loop", "-1", "-i", _safe_ffmpeg_io_path(music_s, label="music")])
        graph.append(
            f"[{k}:a]{resample},aformat=channel_layouts=stereo,volume={music_gain}dB,atrim=0:{dur}[bed]"
        )
        graph.append("[bed][vkey]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=400[duck]")
        labels.append("[duck]")

    graph.append(
        f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0:duration=longest,"
        f"apad=whole_dur={dur},atrim=0:{dur}[m]"
    )
    return cmd + [
        "-filter_complex", ";".join(graph),
        "-map", "[m]",
        "-c:a", "pcm_f32le",
        "-ar", "48000",
        _safe_ffmpeg_io_path(wav, label="wav"),
    ]


def mix(
    voice: str | Path,
    sounds: Sequence[Mapping[str, object]],
    music: str | Path | None,
    music_db: float,
    dur: float,
    wav: str | Path,
    base_dir: str | Path | None = None,
    *,
    use_soxr: bool | None = None,
    tts_mastering: bool = False,
) -> None:
    run(
        build_mix_cmd(
            voice, sounds, music, music_db, dur, wav,
            base_dir=base_dir, use_soxr=use_soxr, tts_mastering=tts_mastering,
        )
    )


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
    """Build pass-2 linear loudnorm command outputting 32-bit float WAV (pcm_f32le) at 48 kHz."""
    base = f"loudnorm=I={lufs}:TP={tp}:LRA={lra}"
    resample = _resample_48k_filter(use_soxr=use_soxr)
    stages: list[str] = []
    if pad_duration_s is not None and pad_duration_s > 0.0:
        stages.append(f"apad=whole_dur={float(pad_duration_s):.6f}")
    stages.append(
        f"{base}:measured_I={measured['input_i']}:measured_TP={measured['input_tp']}"
        f":measured_LRA={measured['input_lra']}:measured_thresh={measured['input_thresh']}"
        f":offset={measured['target_offset']}:linear=true"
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


def _parse_measured_loudnorm(stderr_text: str) -> dict[str, object] | None:
    err = stderr_text or ""
    j_start = err.rfind("{")
    j_end = err.rfind("}")
    if j_start == -1 or j_end <= j_start:
        return None
    try:
        cand = json.loads(err[j_start: j_end + 1])
        vals = [
            float(cand[k])
            for k in ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset")
        ]
        if all(math.isfinite(v) for v in vals):
            return cand
    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        return None
    return None


def normalise(
    src: str | Path,
    dst: str | Path,
    lufs: float,
    tp: float,
    lra: float = 11,
    *,
    use_soxr: bool | None = None,
) -> None:
    base = f"loudnorm=I={lufs}:TP={tp}:LRA={lra}"
    err = run(
        [
            "ffmpeg", "-hide_banner",
            "-i", _safe_ffmpeg_io_path(src, label="src"),
            "-af", base + ":print_format=json",
            "-f", "null", "-",
        ]
    ).stderr
    measured = _parse_measured_loudnorm(err)
    if measured is not None:
        run(build_normalise_pass2_cmd(src, dst, lufs, tp, measured, lra=lra, use_soxr=use_soxr))
        return

    # Short audio (< 0.4 s) returns non-finite EBU R128 momentary loudness; pad to 450 ms,
    # run two-pass linear loudnorm targeting exact LUFS/dBTP, then trim back cleanly.
    src_dur: float | None = None
    try:
        d = duration(src)
        if math.isfinite(d) and d > 0.0:
            src_dur = d
    except Exception:
        src_dur = None

    if src_dur is not None and src_dur < MIN_LOUDNORM_DURATION_S:
        err_pad = run(
            [
                "ffmpeg", "-hide_banner",
                "-i", _safe_ffmpeg_io_path(src, label="src"),
                "-af", f"apad=whole_dur={LOUDNORM_SHORT_CLIP_PAD_S:.6f},{base}:print_format=json",
                "-f", "null", "-",
            ]
        ).stderr
        measured_pad = _parse_measured_loudnorm(err_pad)
        if measured_pad is not None:
            run(
                build_normalise_pass2_cmd(
                    src,
                    dst,
                    lufs,
                    tp,
                    measured_pad,
                    lra=lra,
                    use_soxr=use_soxr,
                    pad_duration_s=LOUDNORM_SHORT_CLIP_PAD_S,
                    trim_duration_s=src_dur,
                )
            )
            return

    # Guard against FFmpeg 6.1.1 single-pass loudnorm hangs on silent/unmeasurable clips
    resample = _resample_48k_filter(use_soxr=use_soxr)
    run([
        "ffmpeg", "-y",
        "-i", _safe_ffmpeg_io_path(src, label="src"),
        "-af", f"alimiter=limit=0.8913:attack=5:release=50:level=disabled,{resample}",
        "-c:a", "pcm_f32le",
        "-ar", "48000",
        _safe_ffmpeg_io_path(dst, label="dst"),
    ])


def check_true_peak(peak: float, ceiling: float) -> bool:
    """Strict true-peak verification: any exceedance above the configured dBTP ceiling fails."""
    return peak <= ceiling


def color_filter(video: str | Path, pix_fmt: str, *, color_space: str | None = None) -> str:
    matrix = color_space if color_space is not None else str(
        (probe_media(video).get("video") or {}).get("color_space", "unknown")  # type: ignore[union-attr]
    )
    if str(matrix).strip().lower() == "bt709":
        return f"format={pix_fmt}"
    return (
        "scale=in_color_matrix=bt601:in_range=tv,format=gbrp,"
        f"scale=out_color_matrix=bt709:out_range=tv,format={pix_fmt}"
    )


def _sanitize_video_filter(vf: str, pix_fmt: str = "yuv420p") -> str:
    """Ensure Lanczos scaling never executes after 4:2:0 subsampling and enforce progressive scan."""
    parts = [p.strip() for p in vf.split(",") if p.strip()]
    if not parts:
        return vf
    last_scale_idx = max((i for i, p in enumerate(parts) if p.startswith("scale=")), default=-1)
    subsampled = {"format=yuv420p", "format=yuv422p10le"}
    cleaned: list[str] = []
    for idx, part in enumerate(parts):
        if idx < last_scale_idx and part in subsampled:
            continue
        if cleaned and cleaned[-1] == part and part in subsampled:
            continue
        cleaned.append(part)
    if pix_fmt == "yuv420p":
        has_setparams = any(p.startswith("setparams=") for p in cleaned)
        final_fmt = f"format={pix_fmt}"
        if not has_setparams:
            if cleaned and cleaned[-1] == final_fmt:
                cleaned.insert(len(cleaned) - 1, "setparams=field_mode=prog")
            else:
                cleaned.extend(["setparams=field_mode=prog", final_fmt])
        elif not cleaned or cleaned[-1] != final_fmt:
            cleaned.append(final_fmt)
    return ",".join(cleaned)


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
    enable_vertical_profile: bool = False,
    pass_num: int | None = None,
    passlogfile: str | Path | None = None,
) -> list[str]:
    """Build broadcast-compliant encode command with 2-second closed GOP, `aac_low`, `-shortest`,
    progressive + BT.709 metadata, Lanczos scaling BEFORE 4:2:0 chroma subsampling, animation
    tuning/AQ/deblocking/refs, optional 2-pass VBR, and shared canonical delivery profiles."""
    if pass_num is not None and pass_num not in (1, 2):
        raise ValueError(f"pass_num must be 1, 2, or None, got {pass_num!r}")
    if pass_num is not None and passlogfile is None:
        raise ValueError("passlogfile is required when pass_num is 1 or 2")
    spec: dict[str, object] | None = None
    if profile is not None:
        spec = get_export_profile(profile, enable_vertical_profile=enable_vertical_profile)
        if codec != "h264":
            raise ValueError(f"--profile {profile!r} requires --codec h264, got {codec!r}")
    v_meta = video_info if video_info is not None else (
        {} if (fps is not None or spec is not None) and vf is not None else (probe_media(video).get("video") or {})
    )
    eff_fps = (
        Fraction(int(spec["fps"]))  # type: ignore[arg-type]
        if spec is not None
        else (Fraction(fps) if fps is not None else Fraction(str(v_meta.get("r_frame_rate", "60/1"))))  # type: ignore[union-attr]
    )
    gop_frames = max(1, round(eff_fps * 2))
    cspace = str(v_meta.get("color_space", "unknown")).strip().lower()  # type: ignore[union-attr]

    if codec == "h264":
        pix = "yuv420p"
        if spec is not None:
            if vf is not None:
                eff_vf = (
                    f"{vf},scale={spec['width']}:{spec['height']}:flags=lanczos,setsar=1,"
                    f"fps={spec['fps']},"
                    "setparams=field_mode=prog:color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv,"
                    f"format={pix}"
                )
            else:
                # Scale and convert color matrix BEFORE downsampling chroma to 4:2:0
                vf_parts: list[str] = []
                if cspace == "bt709":
                    vf_parts.append(f"scale={spec['width']}:{spec['height']}:flags=lanczos")
                else:
                    vf_parts.extend([
                        f"scale={spec['width']}:{spec['height']}:flags=lanczos:in_color_matrix=bt601:in_range=tv",
                        "format=gbrp",
                        "scale=out_color_matrix=bt709:out_range=tv",
                    ])
                vf_parts.extend([
                    "setsar=1",
                    f"fps={spec['fps']}",
                    "setparams=field_mode=prog:color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv",
                    f"format={pix}",
                ])
                eff_vf = ",".join(vf_parts)

            refs = int(spec["refs"])
            aq_mode = int(spec.get("aq_mode", 2))
            deblock = str(spec.get("deblock", "1,1"))
            tune = str(spec.get("tune", "animation"))
            x264_params = (
                f"open-gop=0:scenecut=0:interlaced=0:tff=0:cabac=1:"
                f"aq-mode={aq_mode}:deblock={deblock}:ref={refs}:"
                "colorprim=bt709:transfer=bt709:colormatrix=bt709"
            )
            v = [
                "-c:v", "libx264",
                "-preset", str(preset),
                "-tune", tune,
                "-profile:v", str(spec["video_profile"]),
                "-level:v", str(spec["video_level"]),
                "-bf", str(spec["b_frames"]),
                "-refs", str(refs),
                "-r", str(spec["fps"]),
                "-g", str(gop_frames),
                "-keyint_min", str(gop_frames),
                "-sc_threshold", str(spec["sc_threshold"]),
                "-flags", "+cgop-ildct-ilme",
                "-coder", "cabac",
                "-b:v", str(spec["video_bitrate"]),
                "-maxrate", str(spec["maxrate"]),
                "-bufsize", str(spec["bufsize"]),
                "-x264-params", x264_params,
            ]
            if pass_num != 1:
                v.extend([
                    "-bsf:v",
                    "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0",
                ])
            audio_br = str(spec["audio_bitrate"])
            audio_prof = str(spec["audio_profile"])
            audio_sr = str(spec["audio_sample_rate"])
            audio_ch = str(spec["audio_channels"])
        else:
            eff_vf = vf if vf is not None else color_filter(video, pix, color_space=cspace)
            eff_vf += ",setparams=field_mode=prog:color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv"
            v = [
                "-c:v", "libx264",
                "-preset", str(preset),
                "-crf", str(crf),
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
                v.extend([
                    "-bsf:v",
                    "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0",
                ])
            audio_br = "384k"
            audio_prof = "aac_low"
            audio_sr = "48000"
            audio_ch = "2"

        eff_vf = _sanitize_video_filter(eff_vf, pix_fmt=pix)
        if pass_num is not None:
            v.extend(["-pass", str(pass_num), "-passlogfile", str(passlogfile)])

        if pass_num == 1:
            return [
                "ffmpeg", "-y",
                "-i", _safe_ffmpeg_io_path(video, label="video"),
                "-map", "0:v:0",
                "-vf", eff_vf,
                *v,
                "-pix_fmt", pix,
                *BT709_COLOR_FLAGS,
                "-an",
                "-f", "mp4",
                str(Path("/dev/null")),
            ]

        # Guard AAC priming trim so ultra-short clips (<= 21.33 ms @ 48 kHz) are never emptied
        if int(round(float(vdur) * 48000)) > AAC_PRIMING_TRIM_SAMPLES:
            af_chain = f"atrim=start_sample={AAC_PRIMING_TRIM_SAMPLES},asetpts=PTS-STARTPTS,apad=whole_dur={vdur:.6f},atrim=0:{vdur:.6f}"
        else:
            af_chain = f"apad=whole_dur={vdur:.6f},atrim=0:{vdur:.6f}"
        a = [
            "-af", af_chain,
            "-c:a", "aac",
            "-profile:a", audio_prof,
            "-b:a", audio_br,
            "-ac", audio_ch,
        ]
        mov = ["-movflags", "+faststart+negative_cts_offsets", "-use_editlist", "0", "-shortest"]
    else:
        pix = "yuv422p10le"
        eff_vf = vf if vf is not None else color_filter(video, pix, color_space=cspace)
        eff_vf += ",setparams=field_mode=prog:color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv"
        v = ["-c:v", "prores_ks", "-profile:v", "3", "-vendor", "apl0"]
        a = ["-af", f"apad=whole_dur={vdur:.6f},atrim=0:{vdur:.6f}", "-c:a", "pcm_s24le", "-ac", "2"]
        audio_sr = "48000"
        mov = ["-use_editlist", "0", "-shortest"]

    return [
        "ffmpeg", "-y",
        "-i", _safe_ffmpeg_io_path(video, label="video"),
        "-i", _safe_ffmpeg_io_path(audio, label="audio"),
        "-map", "0:v:0", "-map", "1:a:0",
        "-vf", eff_vf,
        *v,
        "-pix_fmt", pix,
        *BT709_COLOR_FLAGS,
        *a,
        "-ar", audio_sr,
        *mov,
        _safe_ffmpeg_io_path(out, label="out"),
    ]


def encode(
    video: str | Path,
    audio: str | Path,
    out: str | Path,
    codec: str,
    crf: int | str,
    preset: str,
    vdur: float,
    *,
    video_info: Mapping[str, object] | None = None,
    profile: str | None = None,
    enable_vertical_profile: bool = False,
    two_pass: bool = False,
) -> None:
    if two_pass and codec == "h264" and profile is not None:
        with tempfile.TemporaryDirectory(prefix="finalize_2pass_") as tmp_dir:
            passlog = Path(tmp_dir) / "x264_2pass"
            run(
                build_encode_cmd(
                    video, audio, out, codec, crf, preset, vdur,
                    video_info=video_info, profile=profile,
                    enable_vertical_profile=enable_vertical_profile,
                    pass_num=1, passlogfile=passlog,
                )
            )
            run(
                build_encode_cmd(
                    video, audio, out, codec, crf, preset, vdur,
                    video_info=video_info, profile=profile,
                    enable_vertical_profile=enable_vertical_profile,
                    pass_num=2, passlogfile=passlog,
                )
            )
        return
    run(
        build_encode_cmd(
            video, audio, out, codec, crf, preset, vdur,
            video_info=video_info, profile=profile,
            enable_vertical_profile=enable_vertical_profile,
        )
    )


def main(argv: Sequence[str] | None = None) -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--video", required=True, help="silent Manim render")
    a.add_argument("--voice", required=True, help="narration audio")
    a.add_argument("--timeline", help="*.timeline.json written by SyncedScene (sounds[])")
    a.add_argument("--out", required=True)
    a.add_argument("--base-dir", default=None, help="allowed root directory for path containment (default: cwd)")
    a.add_argument("--codec", choices=["h264", "prores"], default="h264")
    a.add_argument("--profile", choices=tuple(EXPORT_PROFILES.keys()), default=None, help="canonical 16:9 export profile (youtube-8k60 or facebook-1080p60)")
    a.add_argument("--crf", default="14", help="h264 quality, lower = better")
    a.add_argument("--preset", default="slow", help="x264 preset: ultrafast ... veryslow")
    a.add_argument("--standard", choices=STANDARDS, default="youtube", help="loudness standard")
    a.add_argument("--music", help="music bed, ducked under the voice")
    a.add_argument("--music-db", type=float, default=-26.0, help="bed level before ducking (dB)")
    a.add_argument("--voice-pcm", action="store_true", help="treat --voice as raw Gemini 3.8 Flash TTS 24 kHz PCM")
    a.add_argument("--tts-mastering", action="store_true", help="apply Gemini 3.8 Flash TTS speech EQ/dynamics chain")
    a.add_argument("--two-pass", action="store_true", help="run true 2-pass Constrained VBR when --profile is set")
    a.add_argument("--tolerance-frames", type=int, default=2, help="allowed video/audio length mismatch")
    args = a.parse_args(argv)
    base_dir = Path(args.base_dir).resolve() if args.base_dir else Path.cwd().resolve()
    try:
        out = validate_contained_path(args.out, base_dir, label="out")
        video_path = validate_contained_path(args.video, base_dir, label="video")
        voice_path = validate_contained_path(args.voice, base_dir, label="voice")
        music_path = validate_contained_path(args.music, base_dir, label="music") if args.music else None
        timeline_path = validate_contained_path(args.timeline, base_dir, label="timeline") if args.timeline else None
        validate_gain_db(args.music_db, label="music_db")
    except ValueError as exc:
        sys.exit(str(exc))

    want = ".mp4" if args.codec == "h264" else ".mov"
    if out.suffix.lower() != want:
        sys.exit(f"--out must end in {want} for --codec {args.codec}")
    if out.exists():
        sys.exit(f"{out} exists: use a new file name for every version")
    lufs, tp, tol = STANDARDS[args.standard]

    sounds = json.loads(timeline_path.read_text(encoding="utf-8"))["sounds"] if timeline_path else []
    try:
        for idx, s in enumerate(sounds):
            validate_contained_path(s["file"], base_dir, label=f"sounds[{idx}].file")
            validate_gain_db(s.get("gain_db", 0), label=f"sounds[{idx}].gain_db")
    except ValueError as exc:
        sys.exit(str(exc))

    # Single consolidated ffprobe call for input video
    src_probe = probe_media(video_path)
    vdur = float(src_probe["duration"])
    src_video_info = src_probe.get("video") if isinstance(src_probe.get("video"), Mapping) else None

    with tempfile.TemporaryDirectory() as tmp:
        mixed, final = Path(tmp, "mix.wav"), Path(tmp, "final.wav")
        effective_voice = voice_path
        if args.voice_pcm or voice_path.suffix.lower() in {".pcm", ".raw"}:
            effective_voice = wrap_gemini_tts_pcm_to_wav(
                voice_path,
                Path(tmp, "voice_gemini_24k.wav"),
            )
            mix_base_dir = None
        else:
            mix_base_dir = base_dir
        mix(
            effective_voice, sounds, music_path, args.music_db, vdur, mixed,
            base_dir=mix_base_dir, tts_mastering=args.tts_mastering,
        )
        normalise(mixed, final, lufs, tp)
        warn_list: list[str] = []
        if args.codec == "h264" and lead_peak(final) > 0.003:
            warn_list.append(
                "the first 21 ms of the mix are not silent: AAC delay compensation trims audible audio; "
                "start the narration >= 0.1 s in"
            )
        encode(video_path, final, out, args.codec, args.crf, args.preset, vdur, video_info=src_video_info, profile=args.profile, two_pass=args.two_pass)

    # Single consolidated ffprobe call for output media
    out_probe = probe_media(out)
    v = out_probe["video"]
    a_stream = out_probe["audio"]
    if not isinstance(v, Mapping) or not isinstance(a_stream, Mapping):
        sys.exit(f"Output {out} is missing video or audio stream")
    got_lufs, peak = measure(out)
    frame = float(1 / Fraction(str(v["r_frame_rate"])))
    odur = float(out_probe["duration"])
    adur = float(a_stream.get("duration") or odur)
    atoms = inspect_mp4(out)
    checks = {
        "codec": v["codec_name"] == ("h264" if args.codec == "h264" else "prores"),
        "pix_fmt": v["pix_fmt"] == ("yuv420p" if args.codec == "h264" else "yuv422p10le"),
        "color_tags_bt709": (
            v.get("color_space"), v.get("color_primaries"), v.get("color_transfer")
        ) == ("bt709",) * 3,
        "no_edit_list": not atoms["edit_list"],
        "fast_start": atoms["fast_start"] if args.codec == "h264" else True,
        "loudness": abs(got_lufs - lufs) <= tol,
        "true_peak": check_true_peak(peak, tp),
        "duration": abs(odur - vdur) <= args.tolerance_frames * frame and abs(adur - vdur) <= args.tolerance_frames * frame,
    }
    print(json.dumps({
        "file": str(out),
        **v,
        "duration_s": round(odur, 3),
        "silent_video_s": round(vdur, 3),
        "audio_s": round(adur, 3),
        "warnings": warn_list,
        "standard": args.standard,
        "lufs": got_lufs,
        "true_peak_dbtp": peak,
        "checks": checks,
    }, indent=1))
    sys.exit(0 if all(checks.values()) else 1)


if __name__ == "__main__":
    main()
