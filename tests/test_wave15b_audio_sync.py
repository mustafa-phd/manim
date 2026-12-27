"""Comprehensive Wave 15B unit test suite covering:
1. Export profiles two-pass linear loudnorm, silent mezzanine handling, BT.709, closed 2s GOP, aac_low, AAC trim.
2. `finalize_master` path containment & `--base-dir` propagation for tension-ducked temp audio.
3. `pipeline/finalize.py`: 2s closed GOP, `aac_low`, `-shortest` + `atrim`, bounded `lead_peak` WAV read,
   and single consolidated `ffprobe` call per file.
4. `master_gemini_tts_wav`: raw `.aac` omits `+faststart`/`-use_editlist`, pass-1 skips redundant 48 kHz `soxr`.
5. SFX input deduplication (142 cues -> <=12 unique `-i` inputs) and bounded coalesced tension ducking filter.
6. SFX chapter-merge double-offset prevention on global timestamps (including `ch_dur > ch_off` & re-merge).
7. Dubbing stems WCAG 2.2 SC 1.4.7 (-20 dB ceiling), `soxr` 48 kHz dialogue resampling, trim-before-loudnorm,
   and strict `-1.0 dBTP` true-peak limit in `measure_loudness`.
8. Arabic token normalization (`،؛؟`, `أإآ->ا`, `ة->ه`, `ى->ي`, **كوكل**) and accurate chapter window anchoring.
9. WebVTT `Kind: captions` header and canonical 17.0 CPS limit matching `qc_local.py`.
"""
from __future__ import annotations

import inspect
import json
import struct
import sys
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline import align, audio_master, finalize  # noqa: E402


def _flag_value(cmd: list[str], flag: str) -> str:
    idx = cmd.index(flag)
    return str(cmd[idx + 1])


def _count_flag(cmd: list[str], flag: str) -> int:
    return sum(1 for tok in cmd if str(tok) == flag)


def _write_pcm16_wav(path: Path, samples: list[float], sample_rate: int = 48000, channels: int = 2) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    frames = bytearray()
    for s in samples:
        v = max(-32767, min(32767, int(round(s * 32767.0))))
        for _ in range(channels):
            frames.extend(struct.pack("<h", v))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(frames))
    return path


def _write_float32_wav(path: Path, samples: list[float], sample_rate: int = 48000, channels: int = 2) -> Path:
    """Write an IEEE float32 (format tag 3) RIFF/WAVE file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = bytearray()
    for s in samples:
        for _ in range(channels):
            data.extend(struct.pack("<f", float(s)))
    bits_per_sample = 32
    block_align = channels * (bits_per_sample // 8)
    byte_rate = sample_rate * block_align
    fmt_chunk = struct.pack(
        "<4sIHHIIHH",
        b"fmt ", 16, 3, channels, sample_rate, byte_rate, block_align, bits_per_sample,
    )
    data_chunk = struct.pack("<4sI", b"data", len(data)) + bytes(data)
    riff_size = 4 + len(fmt_chunk) + len(data_chunk)
    with open(path, "wb") as fh:
        fh.write(struct.pack("<4sI4s", b"RIFF", riff_size, b"WAVE"))
        fh.write(fmt_chunk)
        fh.write(data_chunk)
    return path


# ---------------------------------------------------------------------------
# 1. Export Profiles: Two-Pass Linear Loudnorm & Silent Mezzanine Handling
# ---------------------------------------------------------------------------

def test_export_for_profile_runs_true_two_pass_linear_loudnorm(tmp_path: Path) -> None:
    src = tmp_path / "mezzanine.mkv"
    src.write_bytes(b"fake-video")
    voice = tmp_path / "voice.wav"
    voice.write_bytes(b"fake-audio")
    out = tmp_path / "out_fb.mp4"

    recorded: list[list[str]] = []
    pass1_json = json.dumps({
        "input_i": "-18.40",
        "input_tp": "-2.50",
        "input_lra": "6.20",
        "input_thresh": "-28.90",
        "target_offset": "0.35",
    })

    def fake_run(cmd, **kwargs):
        recorded.append([str(c) for c in cmd])
        if "-f" in cmd and "null" in cmd:
            return SimpleNamespace(returncode=0, stdout="", stderr=f"[Parsed_loudnorm_0]\n{pass1_json}\n")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    with (
        mock.patch.object(audio_master, "probe_video_color_space", return_value="bt709"),
        mock.patch.object(audio_master, "probe_video_field_order", return_value="progressive"),
        mock.patch.object(audio_master, "ffmpeg_supports_soxr", return_value=True),
        mock.patch.object(audio_master.subprocess, "run", side_effect=fake_run),
    ):
        res = audio_master.export_for_profile(src, out, "facebook-1080p60", audio_path=voice, timeout=90.0)

    assert res == out
    assert len(recorded) == 2

    # Pass 1: loudnorm measurement only (-vn, -f null -, no redundant 48 kHz soxr)
    p1 = recorded[0]
    assert "-vn" in p1
    assert "-f" in p1 and _flag_value(p1, "-f") == "null"
    p1_af = _flag_value(p1, "-af")
    assert "loudnorm=I=-14.0:TP=-1.0:LRA=11:print_format=json" in p1_af
    assert "resampler=soxr" not in p1_af

    # Pass 2: true linear loudnorm + full BT.709 + closed 2s GOP + aac_low @ 48kHz + priming trim
    p2 = recorded[1]
    p2_af = _flag_value(p2, "-af")
    assert "measured_I=-18.40" in p2_af
    assert "measured_TP=-2.50" in p2_af
    assert "offset=0.35:linear=true" in p2_af
    assert "atrim=start_sample=1024,asetpts=PTS-STARTPTS" in p2_af
    assert _flag_value(p2, "-colorspace") == "bt709"
    assert _flag_value(p2, "-color_primaries") == "bt709"
    assert _flag_value(p2, "-color_trc") == "bt709"
    assert _flag_value(p2, "-color_range") == "tv"
    assert _flag_value(p2, "-use_editlist") == "0"
    assert _flag_value(p2, "-movflags") == "+faststart+negative_cts_offsets"
    assert _flag_value(p2, "-g") == "120"
    assert _flag_value(p2, "-keyint_min") == "120"
    assert _flag_value(p2, "-flags") == "+cgop-ildct-ilme"
    assert _flag_value(p2, "-profile:a") == "aac_low"
    assert _flag_value(p2, "-ar") == "48000"


def test_export_for_profile_handles_silent_mezzanine_cleanly(tmp_path: Path) -> None:
    src = tmp_path / "silent_mezz.mkv"
    src.write_bytes(b"fake-silent-video")
    out = tmp_path / "silent_out.mp4"

    recorded: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        recorded.append([str(c) for c in cmd])
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    with (
        mock.patch.object(audio_master, "probe_video_color_space", return_value="bt709"),
        mock.patch.object(audio_master, "probe_video_field_order", return_value="progressive"),
        mock.patch.object(audio_master, "probe_has_audio_stream", return_value=False),
        mock.patch.object(audio_master.subprocess, "run", side_effect=fake_run),
    ):
        res = audio_master.export_for_profile(src, out, "facebook-1080p60", audio_path=None, timeout=60.0)

    assert res == out
    # No loudnorm pass-1 should be invoked for silent mezzanine
    assert len(recorded) == 1
    cmd = recorded[0]
    assert "-an" in cmd
    assert "-af" not in cmd
    assert "-c:a" not in cmd
    assert "-shortest" not in cmd
    assert _flag_value(cmd, "-use_editlist") == "0"
    assert _flag_value(cmd, "-movflags") == "+faststart+negative_cts_offsets"
    assert _flag_value(cmd, "-colorspace") == "bt709"


def test_shorts_remain_disabled_for_iraq_digital_govt() -> None:
    assert set(audio_master.EXPORT_PROFILES.keys()) == {"youtube-8k60", "facebook-1080p60"}
    assert audio_master.FUTURE_VERTICAL_9X16_REFERENCE_SPEC["enabled_for_current_episode"] is False


# ---------------------------------------------------------------------------
# 2. finalize_master Path Containment & --base-dir Propagation
# ---------------------------------------------------------------------------

def test_finalize_master_writes_temp_audio_inside_base_dir_and_passes_base_dir(tmp_path: Path) -> None:
    video = tmp_path / "silent.mp4"
    voice = tmp_path / "voice.wav"
    music = tmp_path / "bed.wav"
    sfx = audio_master.synthesize_sfx_wav("payoff_stinger", tmp_path / "payoff_stinger.wav")
    video.write_bytes(b"v")
    voice.write_bytes(b"a")
    music.write_bytes(b"m")
    tl_path = tmp_path / "sfx.timeline.json"
    tl_path.write_text(json.dumps({"sounds": [{"t": 1.0, "file": str(sfx), "gain_db": -20.0, "preset": "payoff_stinger"}]}), encoding="utf-8")
    out_mp4 = tmp_path / "deliver" / "master.mp4"

    captured_cmds: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        captured_cmds.append([str(c) for c in cmd])
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    with (
        mock.patch.object(audio_master, "probe_media_duration", return_value=5.0),
        mock.patch.object(audio_master.subprocess, "run", side_effect=fake_run),
    ):
        audio_master.finalize_master(
            video,
            voice,
            out_mp4,
            timeline_path=tl_path,
            music_path=music,
            base_dir=tmp_path,
            timeout=60,
        )

    assert len(captured_cmds) == 2
    mix_cmd, fin_cmd = captured_cmds
    temp_wav = Path(mix_cmd[-1]).resolve()
    assert temp_wav.is_relative_to(tmp_path.resolve())
    assert str(audio_master.PIPELINE_FINALIZE_SCRIPT) in fin_cmd[1]
    assert "--base-dir" in fin_cmd
    passed_base = Path(_flag_value(fin_cmd, "--base-dir")).resolve()
    assert passed_base == tmp_path.resolve()
    # Temp WAV passed to finalize.py passes validate_contained_path cleanly!
    fin_voice = Path(_flag_value(fin_cmd, "--voice")).resolve()
    assert finalize.validate_contained_path(fin_voice, passed_base, label="voice") == fin_voice


def test_finalize_master_auto_computes_base_dir_for_external_tmp_paths(tmp_path: Path) -> None:
    video = tmp_path / "silent.mp4"
    voice = tmp_path / "voice.wav"
    out_mp4 = tmp_path / "out.mp4"
    video.write_bytes(b"v")
    voice.write_bytes(b"a")

    captured_cmds: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        captured_cmds.append([str(c) for c in cmd])
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    with mock.patch.object(audio_master.subprocess, "run", side_effect=fake_run):
        audio_master.finalize_master(video, voice, out_mp4, auto_discover_timeline=False, timeout=60)

    assert len(captured_cmds) == 1
    fin_cmd = captured_cmds[0]
    assert "--base-dir" in fin_cmd
    passed_base = Path(_flag_value(fin_cmd, "--base-dir")).resolve()
    assert video.resolve().is_relative_to(passed_base)
    assert out_mp4.resolve().is_relative_to(passed_base)


# ---------------------------------------------------------------------------
# 3. pipeline/finalize.py Broadcast Mastering, Bounded lead_peak & Single ffprobe
# ---------------------------------------------------------------------------

def test_finalize_build_encode_cmd_2s_closed_gop_aac_low_and_shortest() -> None:
    v_meta = {"r_frame_rate": "60/1", "color_space": "bt709"}
    cmd = finalize.build_encode_cmd(
        "in.mp4", "final.wav", "out.mp4",
        codec="h264", crf=16, preset="slow", vdur=12.5,
        video_info=v_meta,
    )
    # Closed 2-second GOP = 120 frames at 60 fps (NOT 30 / 0.5s!)
    assert _flag_value(cmd, "-g") == "120"
    assert _flag_value(cmd, "-keyint_min") == "120"
    assert _flag_value(cmd, "-sc_threshold") == "0"
    assert _flag_value(cmd, "-flags") == "+cgop-ildct-ilme"
    assert "open-gop=0" in _flag_value(cmd, "-x264-params")
    # AAC-LC @ 48 kHz stereo
    assert _flag_value(cmd, "-c:a") == "aac"
    assert _flag_value(cmd, "-profile:a") == "aac_low"
    assert _flag_value(cmd, "-ar") == "48000"
    assert _flag_value(cmd, "-ac") == "2"
    # Audio trim + -shortest when audio exceeds video
    af = _flag_value(cmd, "-af")
    assert "atrim=start_sample=1024,asetpts=PTS-STARTPTS" in af
    assert "apad=whole_dur=12.500000,atrim=0:12.500000" in af
    assert "-shortest" in cmd
    assert _flag_value(cmd, "-use_editlist") == "0"
    assert _flag_value(cmd, "-movflags") == "+faststart+negative_cts_offsets"


def test_finalize_lead_peak_bounded_read_never_decodes_full_wav(tmp_path: Path) -> None:
    # Build a WAV where first 1024 samples are silent (0.0), followed by a loud 0.95 spike at sample 2000
    samples = [0.0] * 1200 + [0.95] * 2000
    wav16 = _write_pcm16_wav(tmp_path / "lead_silent_16.wav", samples, sample_rate=48000, channels=2)
    wav32 = _write_float32_wav(tmp_path / "lead_silent_f32.wav", samples, sample_rate=48000, channels=2)

    # Also build a WAV with a 0.25 spike inside the first 1024 samples
    hot_samples = [0.0] * 100 + [0.25] * 50 + [0.0] * 3000
    wav_hot = _write_float32_wav(tmp_path / "lead_hot_f32.wav", hot_samples, sample_rate=48000, channels=2)

    # Must NOT call subprocess.run (FFmpeg) at all for local WAVs
    with mock.patch.object(finalize.subprocess, "run", side_effect=AssertionError("Should not invoke ffmpeg for WAV")):
        assert finalize.lead_peak(wav16, samples=1024) == pytest.approx(0.0, abs=1e-5)
        assert finalize.lead_peak(wav32, samples=1024) == pytest.approx(0.0, abs=1e-5)
        assert finalize.lead_peak(wav_hot, samples=1024) == pytest.approx(0.25, abs=1e-4)

    # Non-WAV fallback must use bounded -t and atrim=end_sample
    captured: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        captured.append([str(c) for c in cmd])
        return SimpleNamespace(returncode=0, stdout=b"\x00" * 16)

    non_wav = tmp_path / "mix.flac"
    non_wav.write_bytes(b"fLaC-not-a-wav")
    with mock.patch.object(finalize.subprocess, "run", side_effect=fake_run):
        val = finalize.lead_peak(non_wav, samples=1024)
    assert val == 0.0
    assert len(captured) == 1
    assert "-t" in captured[0]
    assert "atrim=end_sample=1024" in _flag_value(captured[0], "-af")


def test_finalize_consolidates_ffprobe_to_single_call_per_file(tmp_path: Path) -> None:
    video = tmp_path / "in.mp4"
    voice = tmp_path / "voice.wav"
    out = tmp_path / "out.mp4"
    video.write_bytes(b"v")
    voice.write_bytes(b"a")

    ffprobe_calls: list[str] = []

    def fake_run(cmd, timeout=None):
        c_list = [str(c) for c in cmd]
        if c_list[0] == "ffprobe":
            target = c_list[c_list.index("-i") + 1]
            ffprobe_calls.append(target)
            payload = {
                "format": {"duration": "4.000"},
                "streams": [
                    {
                        "codec_type": "video",
                        "codec_name": "h264",
                        "pix_fmt": "yuv420p",
                        "width": 1920,
                        "height": 1080,
                        "r_frame_rate": "60/1",
                        "color_space": "bt709",
                        "color_primaries": "bt709",
                        "color_transfer": "bt709",
                    },
                    {
                        "codec_type": "audio",
                        "codec_name": "aac",
                        "duration": "4.000",
                    },
                ],
            }
            return SimpleNamespace(returncode=0, stdout=json.dumps(payload), stderr="")
        if "loudnorm=" in " ".join(c_list) and "null" in c_list:
            ln = json.dumps({
                "input_i": "-18.0", "input_tp": "-3.0", "input_lra": "5.0",
                "input_thresh": "-28.0", "target_offset": "0.1",
            })
            return SimpleNamespace(returncode=0, stdout="", stderr=ln)
        if "ebur128" in " ".join(c_list):
            return SimpleNamespace(returncode=0, stdout="", stderr="Summary:\n I: -14.0 LUFS\n Peak: -1.2 dBFS\n")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    with (
        mock.patch.object(finalize, "run", side_effect=fake_run),
        mock.patch.object(finalize, "lead_peak", return_value=0.0),
        mock.patch.object(finalize, "inspect_mp4", return_value={"edit_list": False, "fast_start": True}),
    ):
        with pytest.raises(SystemExit) as exc_info:
            finalize.main([
                "--video", str(video),
                "--voice", str(voice),
                "--out", str(out),
                "--base-dir", str(tmp_path),
            ])
        assert exc_info.value.code == 0

    # Exactly ONE ffprobe call for input video and ONE ffprobe call for output video!
    assert len(ffprobe_calls) == 2
    assert Path(ffprobe_calls[0]).resolve() == video.resolve()
    assert Path(ffprobe_calls[1]).resolve() == out.resolve()


# ---------------------------------------------------------------------------
# 4. master_gemini_tts_wav: Raw .aac + Skip Pass-1 Post-Loudnorm soxr
# ---------------------------------------------------------------------------

def test_master_gemini_tts_wav_raw_aac_no_faststart_and_pass1_skips_post_soxr(tmp_path: Path) -> None:
    src_wav = _write_pcm16_wav(tmp_path / "tts_24k.wav", [0.1] * 2400, sample_rate=24000, channels=1)
    out_aac = tmp_path / "mastered.aac"
    out_m4a = tmp_path / "mastered.m4a"

    pass1_json = json.dumps({
        "input_i": "-19.0", "input_tp": "-3.0", "input_lra": "5.0",
        "input_thresh": "-29.0", "target_offset": "0.2",
    })

    def _run_capture(dest: Path) -> list[list[str]]:
        cmds: list[list[str]] = []

        def fake_run(cmd, **kwargs):
            cmds.append([str(c) for c in cmd])
            if "-f" in cmd and "null" in cmd:
                return SimpleNamespace(returncode=0, stdout="", stderr=pass1_json)
            return SimpleNamespace(returncode=0, stdout="", stderr="")

        with mock.patch.object(audio_master.subprocess, "run", side_effect=fake_run):
            audio_master.master_gemini_tts_wav(
                src_wav, dest, profile_name="facebook-1080p60", output_format="aac", use_soxr=True
            )
        return cmds

    cmds_aac = _run_capture(out_aac)
    assert len(cmds_aac) == 2
    p1_af = _flag_value(cmds_aac[0], "-af")
    p2_af = _flag_value(cmds_aac[1], "-af")
    # Pass 1 skips redundant post-loudnorm 48 kHz soxr resample (only 1 pre-EQ resample)
    assert p1_af.count("resampler=soxr") == 1
    assert p1_af.endswith("print_format=json")
    # Pass 2 keeps post-loudnorm 48 kHz soxr resample (2 total)
    assert p2_af.count("resampler=soxr") == 2
    # Raw .aac MUST NOT include MP4-only -movflags +faststart or -use_editlist
    assert "-movflags" not in cmds_aac[1]
    assert "-use_editlist" not in cmds_aac[1]

    # Container .m4a preserves -movflags +faststart+negative_cts_offsets and -use_editlist 0
    cmds_m4a = _run_capture(out_m4a)
    assert _flag_value(cmds_m4a[1], "-movflags") == "+faststart+negative_cts_offsets"
    assert _flag_value(cmds_m4a[1], "-use_editlist") == "0"


# ---------------------------------------------------------------------------
# 5. SFX Input Deduplication (142 cues) & Bounded Tension Ducking Filter
# ---------------------------------------------------------------------------

def test_sfx_142_cues_deduplicate_inputs_and_bound_tension_ducking(tmp_path: Path) -> None:
    sfx_assets = audio_master.ensure_all_sfx_assets(sfx_dir=tmp_path / "sfx")
    preset_keys = list(sfx_assets.keys())
    assert len(preset_keys) == 12

    cues_142 = [
        {
            "t": round(i * 4.2, 3),
            "file": str(sfx_assets[preset_keys[i % len(preset_keys)]]),
            "gain_db": -20.0,
            "preset": preset_keys[i % len(preset_keys)],
        }
        for i in range(142)
    ]

    # 1. build_dynamic_ducked_mix_cmd: 1 voice + 12 unique SFX + 1 music = 14 inputs (NOT 144!)
    voice = tmp_path / "voice.wav"
    music = tmp_path / "music.wav"
    voice.write_bytes(b"v")
    music.write_bytes(b"m")
    mix_cmd = audio_master.build_dynamic_ducked_mix_cmd(
        voice,
        tmp_path / "mix.wav",
        duration=600.0,
        music_path=music,
        sounds=cues_142,
        music_db=-20.0,
        base_dir=tmp_path,
    )
    assert _count_flag(mix_cmd, "-i") == 14
    fc = _flag_value(mix_cmd, "-filter_complex")
    assert "asplit=" in fc
    # Bounded tension ducking filter (never 142+ per-frame if(between(...)) clauses!)
    assert fc.count("if(between(t,") <= 32

    # 2. _render_sfx_bus_stem: 142 cues -> only 12 unique -i inputs
    captured_sfx: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        captured_sfx.append([str(c) for c in cmd])
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    with mock.patch.object(audio_master.subprocess, "run", side_effect=fake_run):
        audio_master._render_sfx_bus_stem(cues_142, tmp_path / "sfx_bus.wav", duration=600.0, timeout=60)
    assert len(captured_sfx) == 1
    assert _count_flag(captured_sfx[0], "-i") == 12
    assert "asplit=" in _flag_value(captured_sfx[0], "-filter_complex")

    # 3. pipeline/finalize.py::build_mix_cmd also deduplicates 142 cues -> 13 inputs (voice + 12 SFX)
    fin_mix = finalize.build_mix_cmd(
        voice, cues_142, None, -20.0, 600.0, tmp_path / "fin_mix.wav", base_dir=tmp_path, use_soxr=True
    )
    assert _count_flag(fin_mix, "-i") == 13


# ---------------------------------------------------------------------------
# 6. SFX Chapter-Merge Double-Offset Prevention
# ---------------------------------------------------------------------------

def test_merge_chapter_sfx_timelines_no_double_offset_when_ch_dur_exceeds_offset(tmp_path: Path) -> None:
    sfx_dir = tmp_path / "sfx"
    # ch01=30s, ch02=60s (ch_off=29.55s < ch_dur=60s!)
    # ch02 cues already carry GLOBAL timestamps [31.0, 45.0, 58.0] — all < ch_dur!
    ch1_tl = tmp_path / "ch01.json"
    ch2_tl = tmp_path / "ch02.json"
    ch1_tl.write_text(json.dumps({"sounds": [{"t": 2.0, "preset": "hero_pop"}]}), encoding="utf-8")
    ch2_tl.write_text(
        json.dumps({
            "sounds": [
                {"t": 31.0, "preset": "alert"},
                {"t": 45.0, "preset": "stinger"},
                {"t": 58.0, "preset": "payoff_stinger"},
            ]
        }),
        encoding="utf-8",
    )

    merged, out_path = audio_master.merge_chapter_sfx_timelines(
        [
            {"chapter_id": "ch01", "duration": 30.0, "timeline_path": ch1_tl},
            {"chapter_id": "ch02", "duration": 60.0, "timeline_path": ch2_tl},
        ],
        xfade_dur=0.45,
        sfx_dir=sfx_dir,
        out_path=tmp_path / "merged.json",
    )
    assert merged["timestamp_mode"] == "global"
    ch2_times = [s["t"] for s in merged["sounds"] if s["chapter"] == "ch02"]
    # Must remain [31.0, 45.0, 58.0], NEVER double-offset to [60.55, 74.55, 87.55]!
    assert ch2_times == pytest.approx([31.0, 45.0, 58.0], abs=1e-3)

    # Re-merging an already-merged global timeline must be idempotent (zero double-offset)
    remerged, _ = audio_master.merge_chapter_sfx_timelines(
        [
            {"chapter_id": "ch01", "duration": 30.0, "sounds": [s for s in merged["sounds"] if s["chapter"] == "ch01"]},
            {"chapter_id": "ch02", "duration": 60.0, "sounds": [s for s in merged["sounds"] if s["chapter"] == "ch02"]},
        ],
        xfade_dur=0.45,
        sfx_dir=sfx_dir,
        out_path=tmp_path / "remerged.json",
    )
    assert [s["t"] for s in remerged["sounds"]] == pytest.approx([s["t"] for s in merged["sounds"]], abs=1e-3)


# ---------------------------------------------------------------------------
# 7. WCAG 2.2 SC 1.4.7 Dubbing Stems, soxr Dialogue, Trim-Before-Loudnorm & Strict -1.0 dBTP
# ---------------------------------------------------------------------------

def test_dubbing_wcag_20db_ceiling_soxr_dialogue_and_trim_before_loudnorm(tmp_path: Path) -> None:
    assert audio_master.WCAG_BG_HEADROOM_DB == -20.0
    assert audio_master.DUBBING_ME_DUCKING_HEADROOM_DB == -20.0
    assert audio_master.DUBBING_SFX_GAIN_BOUNDS_DB == (-22.0, -20.0)

    voice = tmp_path / "voice.wav"
    voice.write_bytes(b"v")
    out_dlg = tmp_path / "dialogue.wav"
    dlg_cmds: list[list[str]] = []

    pass1_json = json.dumps({
        "input_i": "-18.2", "input_tp": "-2.1", "input_lra": "5.4",
        "input_thresh": "-28.5", "target_offset": "0.15",
    })

    def fake_run(cmd, **kwargs):
        dlg_cmds.append([str(c) for c in cmd])
        if "-f" in cmd and "null" in cmd:
            return SimpleNamespace(returncode=0, stdout="", stderr=pass1_json)
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    with mock.patch.object(audio_master.subprocess, "run", side_effect=fake_run):
        audio_master._render_dialogue_stem(
            voice, out_dlg, duration=10.0, lufs=-14.0, tp=-1.0, timeout=60, use_soxr=True
        )

    assert len(dlg_cmds) == 2
    p1_af = _flag_value(dlg_cmds[0], "-af")
    p2_af = _flag_value(dlg_cmds[1], "-af")
    # soxr 48 kHz resampling applied on dialogue stem
    assert "resampler=soxr" in p1_af
    assert "resampler=soxr" in p2_af
    # Loudness measurement runs AFTER trimming (atrim appears BEFORE loudnorm!)
    assert p1_af.index("atrim=0:10.000000") < p1_af.index("loudnorm=")
    assert p2_af.index("atrim=0:10.000000") < p2_af.index("loudnorm=")
    assert "linear=true" in p2_af

    # export_dubbing_stems clamps hotter music_db (-16) and sfx_gain_bounds (-15) to <= -20.0 dB
    music = tmp_path / "music.wav"
    music.write_bytes(b"m")
    sfx = audio_master.synthesize_sfx_wav("alert", tmp_path / "alert.wav")
    captured_sfx_cues: list[dict] = []
    captured_me_db: list[float] = []

    def fake_render_dlg(*args, **kwargs):
        Path(args[1]).write_bytes(b"dlg")

    def fake_render_sfx(cues, out_w, **kwargs):
        captured_sfx_cues.extend(cues)
        Path(out_w).write_bytes(b"sfx")

    def fake_render_me(sfx_w, out_w, **kwargs):
        captured_me_db.append(float(kwargs["music_db"]))
        Path(out_w).write_bytes(b"me")

    fake_probe = {
        "codec_name": "pcm_s24le", "sample_rate": 48000, "channels": 2, "bit_depth": 24, "duration": 5.0
    }
    with (
        mock.patch.object(audio_master, "_render_dialogue_stem", side_effect=fake_render_dlg),
        mock.patch.object(audio_master, "_render_sfx_bus_stem", side_effect=fake_render_sfx),
        mock.patch.object(audio_master, "_render_me_stem", side_effect=fake_render_me),
        mock.patch.object(audio_master, "probe_audio_stream", return_value=fake_probe),
    ):
        res = audio_master.export_dubbing_stems(
            voice,
            tmp_path / "stems",
            sounds=[{"t": 1.0, "file": str(sfx), "gain_db": -15.0}],
            music_path=music,
            music_db=-16.0,
            sfx_gain_bounds_db=(-22.0, -15.0),
            duration=5.0,
            base_dir=tmp_path,
        )

    assert res["manifest"]["spec"]["ducking_headroom_db"] == -20.0
    assert res["manifest"]["spec"]["sfx_gain_bounds_db"] == [-22.0, -20.0]
    assert captured_me_db == [-20.0]
    assert all(c["gain_db"] <= -20.0 for c in captured_sfx_cues)


def test_measure_loudness_enforces_strict_minus_1_0_dbtp() -> None:
    # -0.95 dBTP MUST FAIL (previously passed due to 0.1 dB tolerance mismatch!)
    hot_tp = json.dumps({
        "input_i": "-14.0", "input_tp": "-0.95", "input_lra": "5.0",
        "input_thresh": "-24.0", "target_offset": "0.0",
    })
    with mock.patch.object(
        audio_master.subprocess, "run", return_value=SimpleNamespace(returncode=0, stdout="", stderr=hot_tp)
    ):
        rep_hot = audio_master.measure_loudness("dummy.mp4", standard="youtube")
    assert rep_hot["within_lufs"] is True
    assert rep_hot["within_tp"] is False
    assert rep_hot["within_target"] is False

    # -1.00 dBTP MUST PASS
    ok_tp = json.dumps({
        "input_i": "-14.0", "input_tp": "-1.00", "input_lra": "5.0",
        "input_thresh": "-24.0", "target_offset": "0.0",
    })
    with mock.patch.object(
        audio_master.subprocess, "run", return_value=SimpleNamespace(returncode=0, stdout="", stderr=ok_tp)
    ):
        rep_ok = audio_master.measure_loudness("dummy.mp4", standard="youtube")
    assert rep_ok["within_tp"] is True
    assert rep_ok["within_target"] is True


# ---------------------------------------------------------------------------
# 8. Arabic Token Normalization & Chapter Window Anchoring (pipeline/align.py)
# ---------------------------------------------------------------------------

def test_arabic_token_normalization_and_alignment() -> None:
    # Strip Arabic punctuation (، ؛ ؟), diacritics, tatweel; fold أإآ->ا, ة->ه, ى->ي, digits
    assert align.normalize_arabic_token("أَهلًا،") == "اهلا"
    assert align.normalize_arabic_token("إِنَّ؛") == "ان"
    assert align.normalize_arabic_token("آلِيَّة؟") == "اليه"
    assert align.normalize_arabic_token("عَلَى") == "علي"
    assert align.normalize_arabic_token("حكومة") == "حكومه"
    assert align.normalize_arabic_token("كوكل") == "كوكل"
    assert align.normalize_arabic_token("٢٠٢٦") == "2026"

    sentences = [
        "أهلاً بكم، في وزارة الاقتصاد الرقمي؟",
        "شركة كوكل أطلقت آلية جديدة على المنصة؛",
    ]
    words = [
        {"word": "اهلا", "start": 0.20, "end": 0.60},
        {"word": "بكم", "start": 0.65, "end": 1.00},
        {"word": "في", "start": 1.05, "end": 1.20},
        {"word": "وزاره", "start": 1.25, "end": 1.80},
        {"word": "الاقتصاد", "start": 1.85, "end": 2.40},
        {"word": "الرقمي", "start": 2.45, "end": 3.00},
        {"word": "شركه", "start": 3.50, "end": 3.90},
        {"word": "كوكل", "start": 3.95, "end": 4.40},
        {"word": "اطلقت", "start": 4.45, "end": 4.90},
        {"word": "اليه", "start": 4.95, "end": 5.30},
        {"word": "جديده", "start": 5.35, "end": 5.80},
        {"word": "علي", "start": 5.85, "end": 6.10},
        {"word": "المنصه", "start": 6.15, "end": 6.80},
    ]
    rows = align.align(sentences, words, audio_duration=7.0)
    assert len(rows) == 2
    assert rows[0]["start"] == pytest.approx(0.20, abs=1e-3)
    assert rows[0]["matched_words"] == 6
    assert rows[1]["start"] == pytest.approx(3.50, abs=1e-3)
    assert rows[1]["matched_words"] == 7


def test_anchor_chapter_windows_uses_aligned_timestamps_not_cue_count() -> None:
    # Chapter 1 has 1 long sentence (0.0 -> 42.0s); Chapter 2 has 3 short sentences (42.0 -> 60.0s).
    # Crude cue-count scaling would wrongly place Chapter 2 at 15.0s instead of 42.0s!
    ledger = {
        "audio_duration": 60.0,
        "sentences": [
            {"text": "مقدمة طويلة جداً عن التحول الرقمي", "start": 0.0, "end": 42.0, "matched_words": 5, "interpolated": False},
            {"text": "الفصل الثاني كوكل", "start": 42.0, "end": 48.0, "matched_words": 3, "interpolated": False},
            {"text": "تفاصيل سريعة", "start": 48.0, "end": 54.0, "matched_words": 2, "interpolated": False},
            {"text": "خاتمة", "start": 54.0, "end": 60.0, "matched_words": 1, "interpolated": False},
        ],
    }
    windows = align.anchor_chapter_windows(
        ledger,
        [
            {"chapter_id": "ch01", "sentence_indices": [0]},
            {"chapter_id": "ch02", "sentence_indices": [1, 2, 3]},
        ],
    )
    assert len(windows) == 2
    assert windows[0]["start"] == pytest.approx(0.0)
    assert windows[0]["end"] == pytest.approx(42.0)
    assert windows[0]["anchored"] is True
    assert windows[1]["start"] == pytest.approx(42.0)
    assert windows[1]["end"] == pytest.approx(60.0)
    assert windows[1]["anchored"] is True


# ---------------------------------------------------------------------------
# 9. WebVTT Caption Contract (Kind: captions + Canonical 17.0 CPS + كوكل)
# ---------------------------------------------------------------------------

def test_captions_emit_kind_captions_header_and_canonical_cps(tmp_path: Path) -> None:
    assert audio_master.CANONICAL_AR_MAX_CPS == 17.0
    sig_gen = inspect.signature(audio_master.generate_captions_for_profile)
    sig_ret = inspect.signature(audio_master.retime_cues_to_timeline)
    assert sig_gen.parameters["max_cps"].default == 17.0
    assert sig_ret.parameters["max_cps"].default == 17.0

    script = tmp_path / "script.txt"
    script.write_text("وزارة الاقتصاد الرقمي وشركة كوكل تطوران الخدمات السحابية في العراق\n", encoding="utf-8")
    srt_path, vtt_path, n_cues, problems = audio_master.generate_captions_for_profile(
        script_path=script, out_dir=tmp_path / "dist", stem="captions",
    )
    assert srt_path.is_file()
    assert vtt_path.is_file()
    assert n_cues >= 1
    assert problems == []

    vtt_lines = vtt_path.read_text(encoding="utf-8").splitlines()
    assert vtt_lines[0] == "WEBVTT"
    assert vtt_lines[1] == "Kind: captions"
    assert vtt_lines[2] == "Language: ar"

    # Never write غوغل in our Wave 15B files
    forbidden = "\u063a\u0648\u063a\u0644"
    for rel in ("pipeline/audio_master.py", "pipeline/finalize.py", "pipeline/align.py"):
        assert forbidden not in (REPO_ROOT / rel).read_text(encoding="utf-8")
