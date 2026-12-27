"""Wave 19C unit tests: Export BT.709/padding/profile parity, TTS mastering &
short-clip/AAC guards, multi-chapter SFX offset lock + WCAG -20 dB + soxr,
bounded WAV lead_peak & consolidated ffprobe, and MLA/8K60/FB->YT funnel checks.
"""

from __future__ import annotations

import ast
import copy
import json
import math
import struct
import subprocess
import uuid
import wave
from pathlib import Path
from unittest import mock

import pytest

from pipeline import audio_master, finalize, localization_and_publish

REPO_ROOT = Path(__file__).resolve().parent.parent


def _write_pcm16_wav(path: Path, sample_rate: int, samples: list[int], channels: int = 1) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(struct.pack(f"<{len(samples)}h", *samples))
    return path


def _write_extensible_wav(
    path: Path,
    sample_rate: int,
    channels: int,
    bits_per_sample: int,
    subformat_guid: bytes,
    raw_data: bytes,
) -> Path:
    """Write a minimal WAVE_FORMAT_EXTENSIBLE (0xFFFE) WAV file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    block_align = channels * (bits_per_sample // 8)
    byte_rate = sample_rate * block_align
    fmt_body = struct.pack(
        "<HHIIHHHHI16s",
        0xFFFE,  # WAVE_FORMAT_EXTENSIBLE
        channels,
        sample_rate,
        byte_rate,
        block_align,
        bits_per_sample,
        22,  # cbSize
        bits_per_sample,  # wValidBitsPerSample
        0x3 if channels == 2 else 0x4,  # dwChannelMask
        subformat_guid,
    )
    fmt_chunk = b"fmt " + struct.pack("<I", len(fmt_body)) + fmt_body
    data_chunk = b"data" + struct.pack("<I", len(raw_data)) + raw_data
    riff_payload = b"WAVE" + fmt_chunk + data_chunk
    path.write_bytes(b"RIFF" + struct.pack("<I", len(riff_payload)) + riff_payload)
    return path


# ---------------------------------------------------------------------------
# 1. Export BT.709 VUI, Audio Padding & Profile Parity
# ---------------------------------------------------------------------------


def test_export_youtube_8k60_and_facebook_1080p60_bt709_vui_setsar_and_padding(tmp_path: Path):
    video = tmp_path / "video.mp4"
    audio = tmp_path / "audio.wav"
    out_yt = tmp_path / "out_yt.mp4"
    out_fb = tmp_path / "out_fb.mp4"

    yt_cmd = audio_master.build_export_profile_cmd(
        video, out_yt, "youtube-8k60", audio_path=audio, video_duration=120.5
    )
    yt_str = " ".join(yt_cmd)
    assert "scale=7680:4320" in yt_str
    assert "setsar=1" in yt_str
    assert "color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv" in yt_str
    assert "colorprim=bt709:transfer=bt709:colormatrix=bt709" in yt_str
    assert (
        "h264_metadata=colour_primaries=1:transfer_characteristics=1:"
        "matrix_coefficients=1:video_full_range_flag=0"
    ) in yt_str
    assert "apad=whole_dur=120.500000" in yt_str
    assert "-shortest" not in yt_cmd

    fb_cmd = audio_master.build_export_profile_cmd(
        video, out_fb, "facebook-1080p60", audio_path=audio, video_duration=95.0
    )
    fb_str = " ".join(fb_cmd)
    assert "scale=1920:1080" in fb_str
    assert "setsar=1" in fb_str
    assert "color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv" in fb_str
    assert "apad=whole_dur=95.000000" in fb_str
    assert "-shortest" not in fb_cmd

    # Without explicit video_duration, audio is still padded with apad and bounded by -shortest
    fb_no_dur = audio_master.build_export_profile_cmd(
        video, out_fb, "facebook-1080p60", audio_path=audio
    )
    assert "apad" in " ".join(fb_no_dur)
    assert "-shortest" in fb_no_dur


def test_two_pass_export_preserves_bt709_setsar_and_audio_padding(tmp_path: Path):
    pass1, pass2 = audio_master.build_export_profile_two_pass_cmds(
        tmp_path / "v.mp4",
        tmp_path / "out.mp4",
        "youtube-8k60",
        passlogfile=tmp_path / "passlog",
        audio_path=tmp_path / "a.wav",
        video_duration=60.0,
    )
    for cmd in (pass1, pass2):
        joined = " ".join(cmd)
        assert "setsar=1" in joined
        assert "color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv" in joined
        assert "colorprim=bt709:transfer=bt709:colormatrix=bt709" in joined
    assert "apad=whole_dur=60.000000" in " ".join(pass2)
    assert "-shortest" not in pass2


def test_vertical_9x16_profile_alias_opt_in_and_iraq_digital_govt_shorts_disabled():
    with pytest.raises(ValueError, match="opt-in"):
        audio_master.get_export_profile("vertical-9x16-30fps", enable_vertical_profile=False)

    p_canonical = audio_master.get_export_profile("vertical-1080p30", enable_vertical_profile=True)
    p_alias = audio_master.get_export_profile("vertical-9x16-30fps", enable_vertical_profile=True)
    assert p_canonical["width"] == 1080
    assert p_canonical["height"] == 1920
    assert p_canonical["fps"] == 30
    assert p_alias == p_canonical

    cmd = audio_master.build_export_profile_cmd(
        Path("v.mp4"),
        Path("out.mp4"),
        "vertical-9x16-30fps",
        audio_path=Path("a.wav"),
        enable_vertical_profile=True,
        video_duration=30.0,
    )
    assert "setsar=1" in " ".join(cmd)

    # Shorts must stay disabled for iraq-digital-govt
    assert localization_and_publish.DEFAULT_EPISODE_SLUG == "iraq-digital-govt"
    cadence = json.loads(localization_and_publish.DEFAULT_CADENCE_JSON.read_text(encoding="utf-8"))
    cadence_text = json.dumps(cadence).lower()
    assert "vertical-1080p30" not in cadence_text
    assert "vertical-9x16-30fps" not in cadence_text


def test_episode_scoped_output_paths(tmp_path: Path):
    # Default iraq-digital-govt resolves directly to videos/iraq-digital-govt/
    default_dir = audio_master.resolve_episode_dist_dir("iraq-digital-govt", repo_root=tmp_path)
    assert default_dir == tmp_path / "videos" / "iraq-digital-govt"
    # Non-default episodes resolve directly to videos/<slug>/ (never videos/<slug>/dist/)
    ep_dir = audio_master.resolve_episode_dist_dir("iraq-banking-2026", repo_root=tmp_path)
    assert ep_dir == tmp_path / "videos" / "iraq-banking-2026"
    out_path = audio_master.resolve_episode_export_path(
        "youtube-8k60", episode_slug="iraq-banking-2026", repo_root=tmp_path
    )
    assert out_path.parent == tmp_path / "videos" / "iraq-banking-2026"
    assert out_path.name == "iraq_banking_2026_youtube_8k60.mp4"


def test_finalize_build_encode_cmd_includes_bt709_vui_and_setsar(tmp_path: Path):
    cmd = finalize.build_encode_cmd(
        tmp_path / "v.mp4",
        tmp_path / "a.wav",
        tmp_path / "out.mp4",
        "h264",
        18,
        "medium",
        42.0,
        video_info={"r_frame_rate": "60/1"},
        profile="facebook-1080p60",
    )
    joined = " ".join(cmd)
    assert "scale=1920:1080" in joined
    assert "setsar=1" in joined
    assert "color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv" in joined
    assert "colorprim=bt709:transfer=bt709:colormatrix=bt709" in joined
    assert "apad=whole_dur=42.000000" in joined
    assert "atrim=0:42.000000" in joined


# ---------------------------------------------------------------------------
# 2. TTS Mastering Deesser, Short-Clip Hang Fix & AAC Trim Guard
# ---------------------------------------------------------------------------


def test_tts_mastering_chain_includes_deesser_and_soxr():
    assert "deesser=" in audio_master.GEMINI_TTS_AUDIO_SPEC["deesser_filter"]
    filt = audio_master.build_tts_mastering_filter(use_soxr=True)
    assert "deesser=i=0.4:m=0.5:f=0.5:s=o" in filt
    assert "aresample=48000:resampler=soxr" in filt
    assert any(stage.startswith("deesser=") for stage in finalize.TTS_VOICE_PREP_STAGES)

    padded_filt = audio_master.build_tts_mastering_filter(use_soxr=True, pad_duration_s=0.45)
    assert "apad=whole_dur=0.450000" in padded_filt


def test_master_gemini_tts_wav_short_clip_and_nonfinite_pass1_never_runs_single_pass_loudnorm(
    tmp_path: Path,
):
    # 0.15s short WAV (< 0.4s threshold)
    short_wav = _write_pcm16_wav(tmp_path / "short.wav", 24000, [0] * int(24000 * 0.15))
    out_wav = tmp_path / "mastered.wav"

    captured_cmds: list[list[str]] = []

    def fake_run(cmd, *args, **kwargs):
        captured_cmds.append(list(cmd))
        # Pass 1 returns -inf (silent/short clip) so Pass 2 must fall back without loudnorm
        stderr = json.dumps(
            {
                "input_i": "-inf",
                "input_tp": "-inf",
                "input_lra": "0.0",
                "input_thresh": "-inf",
                "target_offset": "inf",
            }
        )
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr=stderr)

    with mock.patch("pipeline.audio_master.subprocess.run", side_effect=fake_run):
        res = audio_master.master_gemini_tts_wav(short_wav, out_wav)

    assert Path(res["out_path"]) == out_wav
    assert len(captured_cmds) == 2
    pass1_str = " ".join(captured_cmds[0])
    pass2_str = " ".join(captured_cmds[1])
    assert "apad=whole_dur=0.450000" in pass1_str
    assert "deesser=" in pass1_str
    # Pass 2 must NOT run single-pass loudnorm when Pass 1 metrics are non-finite
    assert "loudnorm=" not in pass2_str
    assert "alimiter=" in pass2_str


def test_finalize_normalise_nonfinite_pass1_skips_single_pass_loudnorm(tmp_path: Path):
    src = tmp_path / "in.wav"
    dst = tmp_path / "out.wav"
    src.write_bytes(b"RIFF")

    captured: list[list[str]] = []

    def fake_run(cmd, *args, **kwargs):
        captured.append(list(cmd))
        if "-f" in cmd and "null" in cmd:
            return subprocess.CompletedProcess(
                cmd,
                0,
                stdout="",
                stderr=(
                    '{"input_i": "-inf", "input_tp": "-inf", '
                    '"input_lra": "0.0", "input_thresh": "-inf", "target_offset": "0.0"}'
                ),
            )
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    with mock.patch("pipeline.finalize.subprocess.run", side_effect=fake_run):
        finalize.normalise(src, dst, -14.0, -1.0, use_soxr=True)

    assert len(captured) == 2
    assert "loudnorm=" not in " ".join(captured[1])
    assert "alimiter=" in " ".join(captured[1])


def test_aac_1024_sample_priming_trim_guard(tmp_path: Path):
    # <= 1024 / 48000 (~21.33 ms) must NOT apply atrim=start_sample=1024
    assert audio_master._should_trim_aac_priming(0.015) is False
    assert audio_master._should_trim_aac_priming(1024 / 48000) is False
    assert audio_master._should_trim_aac_priming(0.05) is True
    assert audio_master._should_trim_aac_priming(None) is True

    short_export = audio_master.build_export_profile_cmd(
        tmp_path / "v.mp4",
        tmp_path / "out.mp4",
        "facebook-1080p60",
        audio_path=tmp_path / "a.wav",
        video_duration=0.015,
    )
    assert "atrim=start_sample=1024" not in " ".join(short_export)

    short_mla = audio_master.build_mla_standalone_export_cmd(
        tmp_path / "a.wav",
        tmp_path / "out.m4a",
        dub_lang="en",
        trim_aac_priming=False,
    )
    assert "atrim=start_sample=1024" not in " ".join(short_mla)

    short_finalize = finalize.build_encode_cmd(
        tmp_path / "v.mp4",
        tmp_path / "a.wav",
        tmp_path / "out.mp4",
        "h264",
        18,
        "medium",
        0.015,
        video_info={"r_frame_rate": "60/1"},
    )
    assert "atrim=start_sample=1024" not in " ".join(short_finalize)

    normal_finalize = finalize.build_encode_cmd(
        tmp_path / "v.mp4",
        tmp_path / "a.wav",
        tmp_path / "out.mp4",
        "h264",
        18,
        "medium",
        5.0,
        video_info={"r_frame_rate": "60/1"},
    )
    assert "atrim=start_sample=1024" in " ".join(normal_finalize)


# ---------------------------------------------------------------------------
# 3. SFX Multi-Chapter Timeline Offset & WCAG -20 dB + soxr 48 kHz
# ---------------------------------------------------------------------------


def test_multichapter_sfx_timeline_offset_prevents_drift(tmp_path: Path):
    # Chapters with durations 15.0s, 35.45s, 30.0s (with xfade=0.45 -> offsets 0.0, 14.55, 49.55).
    # Previously, a single local cue > chapter_offset (e.g. 15.2s in ch2 at offset 14.55s)
    # could be misclassified as global, causing 14.55s-49.55s timeline drift.
    chapters = [
        {
            "chapter_id": "ch01",
            "duration": 15.0,
            "events": [
                {"t": 0.5, "sfx": "chime"},
                {"t": 12.0, "sfx": "whoosh"},
            ],
        },
        {
            "chapter_id": "ch02",
            "duration": 35.45,
            "events": [
                {"t": 15.2, "sfx": "impact"},
            ],
        },
        {
            "chapter_id": "ch03",
            "duration": 30.0,
            "events": [
                {"t": 1.0, "sfx": "pop"},
                {"t": 20.0, "sfx": "chime"},
            ],
        },
    ]

    payload, _ = audio_master.merge_chapter_sfx_timelines(
        chapters,
        xfade_dur=0.45,
        sfx_dir=tmp_path / "sfx",
        out_path=tmp_path / "sfx.timeline.json",
        ensure_assets=False,
    )
    times = [round(float(ev["t"]), 2) for ev in payload["sounds"]]
    assert times == [0.5, 12.0, 29.75, 50.55, 69.55]


def test_wcag_20db_ducking_and_soxr_48khz_alignment():
    assert "aresample=48000:resampler=soxr" in audio_master.MIX_FORMAT_FILTER
    assert audio_master.WCAG_BG_HEADROOM_DB <= -20.0
    assert audio_master.DUBBING_ME_DUCKING_HEADROOM_DB == -20.0
    assert audio_master.DUBBING_SFX_GAIN_BOUNDS_DB == (-22.0, -20.0)

    dub_spec = localization_and_publish.build_dubbing_me_stem_spec()
    stems_by_id = {s["stem_id"]: s for s in dub_spec["stems"]}
    assert stems_by_id["me_stem_48khz"]["ducking_headroom_db"] == -20.0
    assert stems_by_id["sfx_bus_48khz"]["gain_bounds_db"] == [-22.0, -20.0]
    assert "aresample=48000:resampler=soxr" in str(dub_spec["resampler"])


# ---------------------------------------------------------------------------
# 4. Bounded lead_peak WAV Read & Consolidated ffprobe
# ---------------------------------------------------------------------------


def test_bounded_lead_peak_reads_pcm16_and_extensible_without_ffmpeg(tmp_path: Path):
    # PCM16: peak at sample 10 = 16384 (~0.5), huge spike at sample 2000 must be ignored (bounded to 1024)
    samples = [0] * 2500
    samples[10] = 16384
    samples[2000] = 32767
    pcm16_wav = _write_pcm16_wav(tmp_path / "pcm16.wav", 48000, samples)

    peak_bounded = finalize._read_wav_lead_peak_bounded(pcm16_wav, samples=1024)
    assert peak_bounded is not None
    assert math.isclose(peak_bounded, 16384 / 32768.0, rel_tol=1e-4)

    # WAVE_FORMAT_EXTENSIBLE (0xFFFE) IEEE float32
    ieee_guid = uuid.UUID("00000003-0000-0010-8000-00aa00389b71").bytes_le
    float_samples = [0.0] * 1200
    float_samples[5] = -0.25
    float_samples[1100] = 0.99
    ext_wav = _write_extensible_wav(
        tmp_path / "ext_f32.wav",
        48000,
        1,
        32,
        ieee_guid,
        struct.pack(f"<{len(float_samples)}f", *float_samples),
    )
    ext_peak = finalize._read_wav_lead_peak_bounded(ext_wav, samples=1024)
    assert ext_peak is not None
    assert math.isclose(ext_peak, 0.25, rel_tol=1e-4)

    # lead_peak() must not invoke ffmpeg when bounded WAV reader succeeds
    with mock.patch("pipeline.finalize.subprocess.run") as mock_run:
        val = finalize.lead_peak(ext_wav)
        mock_run.assert_not_called()
    assert math.isclose(val, 0.25, rel_tol=1e-4)


def test_finalize_main_uses_at_most_two_ffprobe_calls(tmp_path: Path, monkeypatch):
    video = tmp_path / "video.mp4"
    audio = tmp_path / "audio.wav"
    out = tmp_path / "final.mp4"
    video.write_bytes(b"mp4")
    _write_pcm16_wav(audio, 48000, [100] * 4800)

    ffprobe_calls: list[list[str]] = []

    def fake_run(cmd, *args, **kwargs):
        exe = str(cmd[0])
        if exe == "ffprobe":
            ffprobe_calls.append(list(cmd))
            payload = {
                "format": {"duration": "10.0"},
                "streams": [
                    {
                        "codec_type": "video",
                        "codec_name": "h264",
                        "pix_fmt": "yuv420p",
                        "color_space": "bt709",
                        "color_primaries": "bt709",
                        "color_transfer": "bt709",
                        "width": 7680,
                        "height": 4320,
                        "r_frame_rate": "60/1",
                    },
                    {
                        "codec_type": "audio",
                        "codec_name": "aac",
                        "sample_rate": "48000",
                    },
                ],
            }
            return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(payload), stderr="")
        if exe == "ffmpeg":
            out_arg = Path(cmd[-1])
            if out_arg.suffix == ".wav":
                _write_pcm16_wav(out_arg, 48000, [10] * 2048)
            elif out_arg.suffix == ".mp4":
                out_arg.write_bytes(b"ok")
            if "ebur128=peak=true" in " ".join(str(c) for c in cmd):
                return subprocess.CompletedProcess(
                    cmd,
                    0,
                    stdout="",
                    stderr="Summary:\n  I:         -14.0 LUFS\n  Peak:       -1.5 dBFS\n",
                )
            stderr = json.dumps(
                {
                    "input_i": "-16.0",
                    "input_tp": "-2.0",
                    "input_lra": "4.0",
                    "input_thresh": "-26.0",
                    "target_offset": "0.5",
                }
            )
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr=stderr)
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    monkeypatch.setattr("pipeline.finalize.subprocess.run", fake_run)
    monkeypatch.setattr(
        "pipeline.finalize.inspect_mp4",
        lambda _p: {"edit_list": False, "fast_start": True},
    )
    with pytest.raises(SystemExit) as exc:
        finalize.main(
            [
                "--video",
                str(video),
                "--voice",
                str(audio),
                "--out",
                str(out),
                "--base-dir",
                str(tmp_path),
                "--codec",
                "h264",
            ]
        )
    assert exc.value.code == 0
    assert len(ffprobe_calls) <= 2


# ---------------------------------------------------------------------------
# 5. MLA Packaging, 8K60 Publish Gate & Facebook-to-YouTube Funnel
# ---------------------------------------------------------------------------


def test_tts_spec_mla_packaging_and_fb_to_yt_funnel_pass_on_committed_dist():
    tts_spec = localization_and_publish.build_tts_mastering_spec()
    assert tts_spec["target_sample_rate_hz"] == 48000
    assert "aresample=48000:resampler=soxr" in str(tts_spec["resampler"])
    assert any("deesser=" in s for s in tts_spec["voice_chain"])

    mla_report = localization_and_publish.verify_mla_packaging()
    assert mla_report["passed"] is True, f"MLA packaging errors: {mla_report['errors']}"

    cadence = json.loads(localization_and_publish.DEFAULT_CADENCE_JSON.read_text(encoding="utf-8"))
    engagement_text = localization_and_publish.DEFAULT_ENGAGEMENT_MD.read_text(encoding="utf-8")
    funnel_report = localization_and_publish.check_facebook_to_youtube_funnel(
        cadence, engagement_text
    )
    assert funnel_report["ok"] is True, f"FB->YT funnel errors: {funnel_report['errors']}"


def test_fb_to_yt_funnel_rejects_legacy_4k60_and_tracking_params():
    cadence = json.loads(
        localization_and_publish.DEFAULT_CADENCE_JSON.read_text(encoding="utf-8")
    )
    bad_cadence = copy.deepcopy(cadence)
    # Remove 8K60 and Facebook checklists to verify gate catches both regressions
    bad_cadence.pop("private_upload_vp9_8k60_checklist", None)
    bad_cadence["facebook_1080p60_publish_checklist"] = []

    bad_engagement = (
        "# Engagement\n"
        "- Export 4K60 master\n"
        "- Watch full episode on YouTube: https://youtube.com/watch?v=abc&utm_source=fb\n"
    )
    report = localization_and_publish.check_facebook_to_youtube_funnel(
        bad_cadence, bad_engagement
    )
    assert report["ok"] is False
    assert any("8k60" in err.lower() for err in report["errors"])
    assert any("tracking" in err.lower() for err in report["errors"])
    assert any("facebook" in err.lower() for err in report["errors"])


def test_validate_mla_cli_exits_zero():
    rc = localization_and_publish.main(["--validate-mla"])
    assert rc == 0


def test_static_safety_typing_and_subprocess_timeout_guards():
    # Zero legacy typing aliases in localization_and_publish.py
    loc_src = (REPO_ROOT / "pipeline" / "localization_and_publish.py").read_text(encoding="utf-8")
    loc_tree = ast.parse(loc_src)
    legacy = {"List", "Dict", "Tuple", "Optional", "Union", "Set"}
    for node in ast.walk(loc_tree):
        if isinstance(node, ast.ImportFrom) and node.module == "typing":
            imported = {alias.name for alias in node.names}
            assert not (imported & legacy), f"Legacy typing aliases found: {imported & legacy}"

    # 100% of subprocess.run calls in audio_master.py and localization_and_publish.py pass timeout=
    for rel in ("pipeline/audio_master.py", "pipeline/localization_and_publish.py"):
        src = (REPO_ROOT / rel).read_text(encoding="utf-8")
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "run"
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "subprocess"
            ):
                kw_names = {kw.arg for kw in node.keywords}
                assert "timeout" in kw_names, f"{rel}:{node.lineno} subprocess.run missing timeout="
