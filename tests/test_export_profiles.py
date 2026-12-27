"""Comprehensive pytest suite for hardened main 16:9 export profiles,
future-only 9:16 reference spec, and Gemini 3.8 Flash TTS mastering:
- `youtube-8k60`: 7680x4320 @ 60 fps, High@L6.2, progressive, CABAC, Constrained/2-pass VBR (80M/120M/160M), Closed GOP 2s
- `facebook-1080p60`: 1920x1080 @ 60 fps, High@L4.2, progressive, CABAC, Constrained/2-pass VBR (10M/12M/20M), Closed GOP 2s
- `FUTURE_VERTICAL_9X16_REFERENCE_SPEC`: documentation-only, disabled for `iraq-digital-govt`
- `GEMINI_TTS_AUDIO_SPEC` + `build_tts_mastering_filter` + `master_gemini_tts_wav`
"""
from __future__ import annotations

import json
import math
import os
import shutil
import struct
import subprocess
import sys
import wave
from pathlib import Path
from unittest import mock

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline import audio_master, build_video  # noqa: E402


# ---------------------------------------------------------------------------
# 1. Canonical EXPORT_PROFILES Registry, Future 9:16 Spec & Gemini TTS Spec
# ---------------------------------------------------------------------------

def test_export_profiles_registry_contains_canonical_16x9_specs() -> None:
    assert set(audio_master.EXPORT_PROFILES.keys()) == {"youtube-8k60", "facebook-1080p60"}

    yt = audio_master.get_export_profile("youtube-8k60")
    assert yt["platform"] == "youtube"
    assert yt["aspect_ratio"] == "16:9"
    assert yt["width"] == 7680
    assert yt["height"] == 4320
    assert yt["resolution"] == "7680x4320"
    assert yt["fps"] == 60
    assert yt["scan_type"] == "progressive"
    assert yt["interlaced"] is False
    assert yt["video_codec"] == "libx264"
    assert yt["video_profile"] == "high"
    assert yt["video_level"] == "6.2"
    assert yt["entropy_coding"] == "cabac"
    assert yt["coder"] == 1
    assert yt["pix_fmt"] == "yuv420p"
    assert yt["rate_control_mode"] == "constrained_vbr"
    assert yt["supports_two_pass"] is True
    assert "minrate" not in yt
    assert yt["video_bitrate"] == "80M"
    assert yt["min_bitrate_floor"] == "80M"
    assert yt["maxrate"] == "120M"
    assert yt["bufsize"] == "160M"
    assert yt["gop_seconds"] == 2
    assert yt["gop_frames"] == 120
    assert yt["closed_gop"] is True
    assert yt["sc_threshold"] == 0
    assert yt["b_frames"] == 2
    assert yt["refs"] == 3
    assert yt["tune"] == "animation"
    assert yt["aq_mode"] == 2
    assert yt["deblock"] == "1,1"
    assert yt["color_space"] == "bt709"
    assert yt["color_primaries"] == "bt709"
    assert yt["color_trc"] == "bt709"
    assert yt["color_range"] == "tv"
    assert yt["faststart"] is True
    assert yt["audio_codec"] == "aac"
    assert yt["audio_profile"] == "aac_low"
    assert yt["audio_bitrate"] == "384k"
    assert yt["audio_sample_rate"] == 48000
    assert yt["audio_channels"] == 2
    assert yt["loudness_lufs"] == -14.0
    assert yt["true_peak_dbtp"] == -1.0

    fb = audio_master.get_export_profile("facebook-1080p60")
    assert fb["platform"] == "facebook"
    assert fb["aspect_ratio"] == "16:9"
    assert fb["width"] == 1920
    assert fb["height"] == 1080
    assert fb["resolution"] == "1920x1080"
    assert fb["fps"] == 60
    assert fb["scan_type"] == "progressive"
    assert fb["interlaced"] is False
    assert fb["video_codec"] == "libx264"
    assert fb["video_profile"] == "high"
    assert fb["video_level"] == "4.2"
    assert fb["entropy_coding"] == "cabac"
    assert fb["coder"] == 1
    assert fb["pix_fmt"] == "yuv420p"
    assert fb["rate_control_mode"] == "constrained_vbr"
    assert fb["supports_two_pass"] is True
    assert "minrate" not in fb
    assert fb["video_bitrate"] == "10M"
    assert fb["min_bitrate_floor"] == "10M"
    assert fb["maxrate"] == "12M"
    assert fb["bufsize"] == "20M"
    assert fb["gop_seconds"] == 2
    assert fb["gop_frames"] == 120
    assert fb["closed_gop"] is True
    assert fb["sc_threshold"] == 0
    assert fb["b_frames"] == 2
    assert fb["refs"] == 4
    assert fb["tune"] == "animation"
    assert fb["aq_mode"] == 2
    assert fb["deblock"] == "1,1"
    assert fb["color_space"] == "bt709"
    assert fb["color_primaries"] == "bt709"
    assert fb["color_trc"] == "bt709"
    assert fb["color_range"] == "tv"
    assert fb["faststart"] is True
    assert fb["audio_codec"] == "aac"
    assert fb["audio_profile"] == "aac_low"
    assert fb["audio_bitrate"] == "256k"
    assert fb["audio_sample_rate"] == 48000
    assert fb["audio_channels"] == 2
    assert fb["loudness_lufs"] == -14.0
    assert fb["true_peak_dbtp"] == -1.0

    # Ensure returned copy cannot mutate canonical registry
    yt["fps"] = 24
    assert audio_master.EXPORT_PROFILES["youtube-8k60"]["fps"] == 60


def test_get_export_profile_rejects_unknown_and_shorts_names() -> None:
    for bad in ("", "unknown-profile", "youtube-short", "9x16", "tiktok-1080x1920"):
        with pytest.raises(ValueError, match="Unsupported export profile"):
            audio_master.get_export_profile(bad)


def test_future_vertical_9x16_reference_spec_is_documentation_only_and_disabled() -> None:
    spec = audio_master.FUTURE_VERTICAL_9X16_REFERENCE_SPEC
    assert spec["enabled_for_current_episode"] is False
    assert spec["aspect_ratio"] == "9:16"
    assert spec["resolution"] == "1080x1920"
    assert spec["width"] == 1080
    assert spec["height"] == 1920
    # Canonical future-episode baseline: 1080x1920 @ 30 fps, 5-8 Mbps, progressive,
    # CABAC, Closed GOP 2s (60 frames), BT.709, +faststart, AAC-LC 48 kHz
    assert spec["fps"] == 30
    assert spec["recommended_default_fps"] == 30
    assert spec["scan_type"] == "progressive"
    assert spec["interlaced"] is False
    assert spec["video_codec"] == "libx264"
    assert spec["video_profile"] == "high"
    assert spec["video_level"] == "4.1"
    assert spec["entropy_coding"] == "cabac"
    assert spec["coder"] == 1
    assert spec["rate_control_mode"] == "constrained_vbr"
    assert spec["min_bitrate_floor"] == "5M"
    assert spec["video_bitrate"] == "6M"
    assert spec["maxrate"] == "8M"
    assert spec["bufsize"] == "12M"
    assert spec["bitrate_range_mbps"] == "5-8"
    assert spec["closed_gop"] is True
    assert spec["gop_seconds"] == 2
    assert spec["gop_frames"] == 60
    assert spec["sc_threshold"] == 0
    assert spec["color_space"] == "bt709"
    assert spec["color_primaries"] == "bt709"
    assert spec["color_trc"] == "bt709"
    assert spec["color_range"] == "tv"
    assert spec["faststart"] is True
    assert spec["audio_codec"] == "aac"
    assert spec["audio_profile"] == "aac_low"
    assert spec["audio_sample_rate"] == 48000
    assert spec["audio_channels"] == 2
    assert "30 fps" in str(spec["fps_decision_rationale"])
    assert "60 fps" in str(spec["fps_decision_rationale"])
    opts = spec["fps_options"]
    assert isinstance(opts, dict)
    assert opts["30fps_cross_platform_default"]["fps"] == 30
    assert opts["30fps_cross_platform_default"]["gop_frames"] == 60
    assert opts["30fps_cross_platform_default"]["min_bitrate_floor"] == "5M"
    assert opts["30fps_cross_platform_default"]["maxrate"] == "8M"
    assert opts["60fps_youtube_high_motion"]["fps"] == 60
    assert opts["60fps_youtube_high_motion"]["gop_frames"] == 120
    assert opts["60fps_youtube_high_motion"]["min_bitrate_floor"] == "8M"
    assert opts["60fps_youtube_high_motion"]["maxrate"] == "12M"
    # Never registered as an active export profile
    assert "vertical-9x16" not in audio_master.EXPORT_PROFILES
    assert "short" not in audio_master.LOUDNESS_TARGETS


def test_gemini_tts_audio_spec_contract() -> None:
    spec = audio_master.GEMINI_TTS_AUDIO_SPEC
    assert spec["model"] == "gemini-3.8-flash-tts"
    assert spec["ingest_format"] == "pcm_s16le"
    assert spec["ingest_sample_rate_hz"] == 24000
    assert spec["zero_lossy_intermediate"] is True
    assert spec["target_sample_rate_hz"] == 48000
    assert spec["highpass_hz"] == 80
    assert spec["loudness_lufs"] == -14.0
    assert spec["true_peak_dbtp"] == -1.0
    assert spec["two_pass_loudnorm"] is True
    assert spec["delivery_codec"] == "aac"
    assert spec["delivery_profile"] == "aac_low"
    assert spec["delivery_bitrates"] == {"youtube-8k60": "384k", "facebook-1080p60": "256k"}


# ---------------------------------------------------------------------------
# 2. FFmpeg Command Generation, Progressive/CABAC/VBR/Closed-GOP & 2-Pass
# ---------------------------------------------------------------------------

def _flag_value(cmd: list[str], flag: str) -> str:
    idx = cmd.index(flag)
    return cmd[idx + 1]


@pytest.mark.parametrize(
    ("profile_name", "expected_scale", "expected_level", "expected_refs", "expected_bv", "expected_max", "expected_buf", "expected_ab"),
    [
        ("youtube-8k60", "scale=7680:4320:flags=lanczos", "6.2", "3", "80M", "120M", "160M", "384k"),
        ("facebook-1080p60", "scale=1920:1080:flags=lanczos", "4.2", "4", "10M", "12M", "20M", "256k"),
    ],
)
def test_build_export_profile_cmd_flags_and_bt709_handling(
    profile_name: str,
    expected_scale: str,
    expected_level: str,
    expected_refs: str,
    expected_bv: str,
    expected_max: str,
    expected_buf: str,
    expected_ab: str,
) -> None:
    cmd_untagged = audio_master.build_export_profile_cmd(
        "dist/master.mp4",
        f"dist/{profile_name}.mp4",
        profile_name,
        input_color_space=None,
        use_soxr=True,
    )
    assert cmd_untagged[0] == "ffmpeg"
    vf = _flag_value(cmd_untagged, "-vf")
    assert expected_scale in vf
    assert "in_color_matrix=bt601:in_range=tv" in vf
    assert "out_color_matrix=bt709:out_range=tv" in vf
    assert "fps=60" in vf
    assert "setparams=field_mode=prog" in vf
    assert "format=yuv420p" in vf
    assert "yadif" not in vf

    # Progressive, CABAC, High Profile, Level, Closed GOP 2s, B-frames/refs, animation tune
    assert _flag_value(cmd_untagged, "-c:v") == "libx264"
    assert _flag_value(cmd_untagged, "-profile:v") == "high"
    assert _flag_value(cmd_untagged, "-level:v") == expected_level
    assert _flag_value(cmd_untagged, "-tune") == "animation"
    assert _flag_value(cmd_untagged, "-coder") == "1"
    assert _flag_value(cmd_untagged, "-flags") == "+cgop-ildct-ilme"
    assert _flag_value(cmd_untagged, "-pix_fmt") == "yuv420p"
    assert _flag_value(cmd_untagged, "-r") == "60"
    assert _flag_value(cmd_untagged, "-g") == "120"
    assert _flag_value(cmd_untagged, "-keyint_min") == "120"
    assert _flag_value(cmd_untagged, "-sc_threshold") == "0"
    assert _flag_value(cmd_untagged, "-bf") == "2"
    assert _flag_value(cmd_untagged, "-refs") == expected_refs

    x264_params = _flag_value(cmd_untagged, "-x264-params")
    for token in (
        "open-gop=0",
        "scenecut=0",
        "interlaced=0",
        "tff=0",
        "cabac=1",
        "aq-mode=2",
        "deblock=1,1",
        f"ref={expected_refs}",
    ):
        assert token in x264_params

    # Proper Constrained VBR: NO artificial -minrate CBR clamping
    assert "-minrate" not in cmd_untagged
    assert _flag_value(cmd_untagged, "-b:v") == expected_bv
    assert _flag_value(cmd_untagged, "-maxrate") == expected_max
    assert _flag_value(cmd_untagged, "-bufsize") == expected_buf

    # Full BT.709 color signaling
    assert _flag_value(cmd_untagged, "-colorspace") == "bt709"
    assert _flag_value(cmd_untagged, "-color_primaries") == "bt709"
    assert _flag_value(cmd_untagged, "-color_trc") == "bt709"
    assert _flag_value(cmd_untagged, "-color_range") == "tv"

    # AAC-LC 48 kHz stereo + loudnorm + +faststart
    assert _flag_value(cmd_untagged, "-c:a") == "aac"
    assert _flag_value(cmd_untagged, "-profile:a") == "aac_low"
    assert _flag_value(cmd_untagged, "-b:a") == expected_ab
    assert _flag_value(cmd_untagged, "-ar") == "48000"
    assert _flag_value(cmd_untagged, "-ac") == "2"
    af = _flag_value(cmd_untagged, "-af")
    assert "loudnorm=I=-14.0:TP=-1.0:LRA=11" in af
    assert "aresample=48000:resampler=soxr:precision=28:dither_method=triangular" in af
    assert "atrim=start_sample=1024,asetpts=PTS-STARTPTS" in af
    assert _flag_value(cmd_untagged, "-use_editlist") == "0"
    assert _flag_value(cmd_untagged, "-movflags") == "+faststart+negative_cts_offsets"
    assert "-shortest" in cmd_untagged
    assert cmd_untagged[-1].endswith(f"{profile_name}.mp4")

    # Already BT.709 source skips BT.601->BT.709 matrix conversion; interlaced input prepends yadif
    cmd_bt709_interlaced = audio_master.build_export_profile_cmd(
        "dist/master.mp4",
        f"dist/{profile_name}.mp4",
        profile_name,
        audio_path="audio/narration_iq.wav",
        input_color_space="bt709",
        input_interlaced=True,
    )
    vf_bt709 = _flag_value(cmd_bt709_interlaced, "-vf")
    assert vf_bt709.startswith("yadif=mode=0:parity=auto:deint=1,")
    assert expected_scale in vf_bt709
    assert "in_color_matrix=bt601" not in vf_bt709
    assert "setparams=field_mode=prog" in vf_bt709
    assert "-map" in cmd_bt709_interlaced
    assert "0:v:0" in cmd_bt709_interlaced
    assert "1:a:0" in cmd_bt709_interlaced


def test_build_export_profile_two_pass_cmds_and_temp_passlog_cleanup(tmp_path: Path) -> None:
    src = tmp_path / "master.mp4"
    src.write_bytes(b"fake-video")
    out = tmp_path / "exports" / "fb_2pass.mp4"

    p1, p2 = audio_master.build_export_profile_two_pass_cmds(
        src,
        out,
        "facebook-1080p60",
        passlogfile=tmp_path / "passlog",
        input_color_space="bt709",
    )
    assert _flag_value(p1, "-pass") == "1"
    assert "-an" in p1
    assert p1[-1] == os.devnull
    assert "-movflags" not in p1
    assert _flag_value(p2, "-pass") == "2"
    assert _flag_value(p2, "-passlogfile") == str(tmp_path / "passlog")
    assert _flag_value(p2, "-use_editlist") == "0"
    assert _flag_value(p2, "-movflags") == "+faststart+negative_cts_offsets"
    assert "-shortest" in p2
    assert p2[-1] == str(out)

    recorded_cmds: list[list[str]] = []
    passlog_dirs: list[Path] = []

    def fake_run(cmd, *, cwd=None, check=False, timeout=None):
        recorded_cmds.append(list(cmd))
        pl = Path(_flag_value(cmd, "-passlogfile"))
        passlog_dirs.append(pl.parent)
        # Simulate x264 writing passlog files inside temp dir
        pl.parent.mkdir(parents=True, exist_ok=True)
        (pl.parent / f"{pl.name}-0.log").write_text("stats", encoding="utf-8")
        return mock.Mock(returncode=0)

    with (
        mock.patch.object(audio_master, "probe_video_color_space", return_value="bt709"),
        mock.patch.object(audio_master, "probe_video_field_order", return_value="progressive"),
        mock.patch.object(audio_master.subprocess, "run", side_effect=fake_run),
    ):
        result = audio_master.export_for_profile(
            src, out, "facebook-1080p60", two_pass=True, timeout=90.0
        )

    assert result == out
    assert len(recorded_cmds) == 2
    assert _flag_value(recorded_cmds[0], "-pass") == "1"
    assert _flag_value(recorded_cmds[1], "-pass") == "2"
    # Temporary passlog directory must be automatically cleaned up
    assert passlog_dirs[0] == passlog_dirs[1]
    assert not passlog_dirs[0].exists()


def test_build_export_profile_cmd_rejects_parent_traversal() -> None:
    with pytest.raises(ValueError, match="parent directory traversal"):
        audio_master.build_export_profile_cmd("../secret.mp4", "dist/out.mp4", "youtube-8k60")


def test_export_for_profile_invokes_ffmpeg_with_explicit_timeout(tmp_path: Path) -> None:
    src = tmp_path / "master.mp4"
    src.write_bytes(b"fake-video")
    out = tmp_path / "exports" / "fb.mp4"

    captured: dict[str, object] = {}

    def fake_run(cmd, *, cwd=None, check=False, timeout=None):
        captured["cmd"] = cmd
        captured["timeout"] = timeout
        captured["check"] = check
        return mock.Mock(returncode=0)

    with (
        mock.patch.object(audio_master, "probe_video_color_space", return_value="bt709"),
        mock.patch.object(audio_master, "probe_video_field_order", return_value="progressive"),
        mock.patch.object(audio_master.subprocess, "run", side_effect=fake_run),
    ):
        result = audio_master.export_for_profile(src, out, "facebook-1080p60", timeout=120.0)

    assert result == out
    assert out.parent.is_dir()
    assert captured["timeout"] == 120.0
    assert captured["check"] is True
    assert "-minrate" not in captured["cmd"]  # type: ignore[operator]
    assert _flag_value(captured["cmd"], "-b:v") == "10M"  # type: ignore[arg-type]
    assert _flag_value(captured["cmd"], "-maxrate") == "12M"  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# 3. Gemini 3.8 Flash TTS Mastering Filter (soxr + fallback)
# ---------------------------------------------------------------------------

def test_build_tts_mastering_filter_soxr_and_fallback() -> None:
    f_soxr = audio_master.build_tts_mastering_filter(use_soxr=True, print_format="json")
    assert "aresample=48000:resampler=soxr:precision=28:dither_method=triangular" in f_soxr
    assert "highpass=f=80" in f_soxr
    assert "equalizer=f=3200:t=q:w=1.4:g=-1.5" in f_soxr
    assert "equalizer=f=5200:t=q:w=1.2:g=1.2" in f_soxr
    assert "acompressor=threshold=-18dB:ratio=2.5:attack=10:release=120:makeup=1.5" in f_soxr
    assert audio_master.PEAK_LIMITER_FILTER in f_soxr
    assert "loudnorm=I=-14.0:TP=-1.0:LRA=11:print_format=json" in f_soxr

    f_fallback = audio_master.build_tts_mastering_filter(
        use_soxr=False,
        measured_loudnorm={
            "input_i": "-19.5",
            "input_tp": "-3.2",
            "input_lra": "6.1",
            "input_thresh": "-30.0",
            "target_offset": "0.4",
        },
    )
    assert "aresample=48000:filter_size=256" in f_fallback
    assert "resampler=soxr" not in f_fallback
    assert "measured_I=-19.5:measured_TP=-3.2:measured_LRA=6.1:measured_thresh=-30.0:offset=0.4:linear=true" in f_fallback


# ---------------------------------------------------------------------------
# 4. CLI --profile & --two-pass Parsing, --dry-run & Dispatch in build_video.py
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    ("profile_name", "expected_res", "expected_bv", "expected_max"),
    [
        ("youtube-8k60", "7680x4320", "80M", "120M"),
        ("facebook-1080p60", "1920x1080", "10M", "12M"),
    ],
)
def test_build_video_cli_dry_run_for_profiles(
    capsys: pytest.CaptureFixture[str],
    profile_name: str,
    expected_res: str,
    expected_bv: str,
    expected_max: str,
) -> None:
    build_video.main(["--dry-run", "--profile", profile_name])
    payload = json.loads(capsys.readouterr().out)
    assert payload["dry_run"] is True
    assert payload["profile"] == profile_name
    assert payload["two_pass"] is False
    assert payload["export_profile"]["resolution"] == expected_res
    assert payload["export_profile"]["fps"] == 60
    assert payload["export_profile"]["video_bitrate"] == expected_bv
    assert payload["export_profile"]["maxrate"] == expected_max
    assert payload["export_cmd"][0] == "ffmpeg"
    assert "-minrate" not in payload["export_cmd"]
    assert expected_bv in payload["export_cmd"]
    assert expected_max in payload["export_cmd"]


def test_build_video_cli_dry_run_two_pass(capsys: pytest.CaptureFixture[str]) -> None:
    build_video.main(["--dry-run", "--profile", "facebook-1080p60", "--two-pass"])
    payload = json.loads(capsys.readouterr().out)
    assert payload["dry_run"] is True
    assert payload["profile"] == "facebook-1080p60"
    assert payload["two_pass"] is True
    assert len(payload["export_cmds"]) == 2
    assert _flag_value(payload["export_cmds"][0], "-pass") == "1"
    assert _flag_value(payload["export_cmds"][1], "-pass") == "2"


def test_build_video_cli_subprocess_dry_run_and_invalid_profile() -> None:
    for extra in ([], ["--two-pass"]):
        for profile_name in ("youtube-8k60", "facebook-1080p60"):
            proc = subprocess.run(
                [
                    sys.executable,
                    str(REPO_ROOT / "pipeline" / "build_video.py"),
                    "--dry-run",
                    "--profile",
                    profile_name,
                    *extra,
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                timeout=15,
            )
            assert proc.returncode == 0, proc.stderr
            parsed = json.loads(proc.stdout)
            assert parsed["profile"] == profile_name
            assert parsed["two_pass"] is bool(extra)

    bad = subprocess.run(
        [sys.executable, str(REPO_ROOT / "pipeline" / "build_video.py"), "--dry-run", "--profile", "shorts-9x16"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert bad.returncode != 0
    assert "invalid choice" in bad.stderr


def test_build_video_cli_profile_dispatch_calls_export_for_profile(tmp_path: Path) -> None:
    src = tmp_path / "master.mp4"
    src.write_bytes(b"fake")
    out = tmp_path / "yt_8k60.mp4"

    with mock.patch.object(audio_master, "export_for_profile", return_value=out) as m_export:
        build_video.main(["--profile", "youtube-8k60", "--video", str(src), "--out", str(out)])
    m_export.assert_called_once_with(src, out, "youtube-8k60", audio_path=None)

    with mock.patch.object(audio_master, "export_for_profile", return_value=out) as m_export2:
        build_video.main(["--profile", "facebook-1080p60", "--two-pass", "--video", str(src), "--out", str(out)])
    m_export2.assert_called_once_with(src, out, "facebook-1080p60", audio_path=None, two_pass=True)


# ---------------------------------------------------------------------------
# 5. dist/analytics_cadence.json & Makefile Targets
# ---------------------------------------------------------------------------

def test_analytics_cadence_reflects_16x9_export_profiles_without_shorts_keys() -> None:
    cadence = json.loads((REPO_ROOT / "videos" / "iraq-digital-govt" / "analytics_cadence.json").read_text(encoding="utf-8"))
    pub = cadence["publishing_cadence"]
    assert "vertical_shorts" not in pub
    assert "facebook_companion" not in pub
    assert "shorts_to_long_funnel" not in cadence

    lf = pub["long_form"]
    assert "facebook_companion" not in lf
    assert lf["days"] == ["Tuesday", "Saturday"]
    assert lf["publish_time_local"] == "16:00"
    assert lf["timezone"] == "Asia/Baghdad"

    profiles = lf["export_profiles"]
    assert set(profiles.keys()) == {"youtube-8k60", "facebook-1080p60"}

    yt = profiles["youtube-8k60"]
    assert yt["aspect_ratio"] == "16:9"
    assert yt["resolution"] == "7680x4320"
    assert yt["fps"] == 60
    assert yt["scan_type"] == "progressive"
    assert yt["entropy_coding"] == "cabac"
    assert yt["rate_control"] == "constrained_vbr"
    assert yt["supports_two_pass"] is True
    assert yt["video_level"] == "6.2"
    assert yt["closed_gop"] is True
    assert yt["gop_seconds"] == 2
    assert yt["min_bitrate"] == "80M"
    assert yt["max_bitrate"] == "120M"
    assert yt["tts_mastering"]["source_model"] == "gemini-3.8-flash-tts"

    fb = profiles["facebook-1080p60"]
    assert fb["aspect_ratio"] == "16:9"
    assert fb["resolution"] == "1920x1080"
    assert fb["fps"] == 60
    assert fb["scan_type"] == "progressive"
    assert fb["entropy_coding"] == "cabac"
    assert fb["rate_control"] == "constrained_vbr"
    assert fb["supports_two_pass"] is True
    assert fb["video_level"] == "4.2"
    assert fb["closed_gop"] is True
    assert fb["gop_seconds"] == 2
    assert fb["min_bitrate"] == "10M"
    assert fb["max_bitrate"] == "12M"
    assert fb["tts_mastering"]["source_model"] == "gemini-3.8-flash-tts"


def test_makefile_has_main_16x9_export_profile_targets() -> None:
    makefile = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
    assert "youtube-8k60:" in makefile
    assert "facebook-1080p60:" in makefile
    assert "pipeline/build_video.py --profile youtube-8k60" in makefile
    assert "pipeline/build_video.py --profile facebook-1080p60" in makefile
    assert "--two-pass" in makefile
    assert "TWO_PASS" in makefile
    assert "short:" not in makefile
    assert "short-4k:" not in makefile


# ---------------------------------------------------------------------------
# 6. Real FFmpeg + ffprobe E2E Verification (Synthetic Media)
# ---------------------------------------------------------------------------

def _write_synthetic_24k_tts_wav(path: Path, duration_s: float = 3.0) -> Path:
    """Write a synthetic 24 kHz 16-bit mono PCM WAV mimicking speech cadence."""
    sr = 24000
    n = int(sr * duration_s)
    frames = bytearray()
    for i in range(n):
        t = i / sr
        # Voice-band harmonics (180 Hz fundamental + 540 Hz + 1400 Hz) with syllable envelope
        env = 0.22 * (0.5 + 0.5 * math.sin(2.0 * math.pi * 2.5 * t))
        sig = (
            0.60 * math.sin(2.0 * math.pi * 180.0 * t)
            + 0.25 * math.sin(2.0 * math.pi * 540.0 * t)
            + 0.15 * math.sin(2.0 * math.pi * 1400.0 * t)
        )
        sample = max(-32767, min(32767, int(round(sig * env * 32767))))
        frames.extend(struct.pack("<h", sample))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(frames))
    return path


def _ffprobe_streams(media_path: Path) -> dict[str, dict]:
    proc = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(media_path)],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    streams = json.loads(proc.stdout)["streams"]
    return {s["codec_type"]: s for s in streams}


@pytest.mark.skipif(
    shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
    reason="ffmpeg/ffprobe not installed",
)
def test_e2e_gemini_tts_mastering_wav_and_aac_lc(tmp_path: Path) -> None:
    raw_wav = _write_synthetic_24k_tts_wav(tmp_path / "gemini_24k_mono.wav", duration_s=3.5)

    # 1. Master to 48 kHz 24-bit stereo WAV
    mastered_wav = tmp_path / "gemini_mastered_48k.wav"
    res_wav = audio_master.master_gemini_tts_wav(raw_wav, mastered_wav, output_format="wav")
    assert res_wav["out_path"] == mastered_wav
    assert res_wav["pass1_measured"] is not None
    info_wav = audio_master.probe_audio_stream(mastered_wav)
    assert info_wav["codec_name"] == "pcm_s24le"
    assert info_wav["sample_rate"] == 48000
    assert info_wav["channels"] == 2
    loud_wav = audio_master.measure_loudness(mastered_wav, standard="youtube", tolerance_lu=1.5)
    assert loud_wav["within_lufs"] is True, loud_wav
    assert loud_wav["within_tp"] is True, loud_wav

    # 2. Master directly to 48 kHz stereo AAC-LC (facebook-1080p60 -> 256k)
    mastered_m4a = tmp_path / "gemini_mastered_48k.m4a"
    res_aac = audio_master.master_gemini_tts_wav(
        raw_wav,
        mastered_m4a,
        profile_name="facebook-1080p60",
        output_format="aac",
    )
    assert res_aac["audio_profile"] == "aac_low"
    assert res_aac["audio_bitrate"] == "256k"
    streams = _ffprobe_streams(mastered_m4a)
    a = streams["audio"]
    assert a["codec_name"] == "aac"
    assert a["profile"] == "LC"
    assert int(a["sample_rate"]) == 48000
    assert int(a["channels"]) == 2
    loud_aac = audio_master.measure_loudness(mastered_m4a, standard="youtube", tolerance_lu=1.5)
    assert loud_aac["within_lufs"] is True, loud_aac
    assert loud_aac["within_tp"] is True, loud_aac


@pytest.mark.skipif(
    shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
    reason="ffmpeg/ffprobe not installed",
)
def test_e2e_facebook_1080p60_two_pass_and_youtube_8k60_probe(tmp_path: Path) -> None:
    # Create a short synthetic 1080p60 progressive video + 24 kHz TTS WAV
    src_vid = tmp_path / "synthetic_src.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-v", "error",
            "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=60:duration=2.2",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            str(src_vid),
        ],
        check=True,
        timeout=30,
    )
    tts_wav = _write_synthetic_24k_tts_wav(tmp_path / "voice_24k.wav", duration_s=2.2)

    # 1. Real 2-pass VBR export for facebook-1080p60
    fb_out = tmp_path / "fb_1080p60_2pass.mp4"
    audio_master.export_for_profile(
        src_vid,
        fb_out,
        "facebook-1080p60",
        audio_path=tts_wav,
        preset="fast",
        two_pass=True,
        timeout=120.0,
    )
    assert fb_out.is_file() and fb_out.stat().st_size > 0
    assert audio_master._mp4_has_faststart(fb_out) is True
    sys.path.insert(0, str(REPO_ROOT / "template" / "scripts"))
    import mp4_atoms  # noqa: E402
    fb_atoms = mp4_atoms.inspect_mp4(fb_out)
    assert fb_atoms["edit_list"] is False
    assert fb_atoms["fast_start"] is True

    fb_streams = _ffprobe_streams(fb_out)
    v = fb_streams["video"]
    a = fb_streams["audio"]
    assert v["codec_name"] == "h264"
    assert v["profile"] == "High"
    assert int(v["level"]) == 42
    assert int(v["width"]) == 1920
    assert int(v["height"]) == 1080
    assert v["r_frame_rate"] == "60/1"
    assert v["field_order"] == "progressive"
    assert int(v["has_b_frames"]) == 2
    assert v["pix_fmt"] == "yuv420p"
    assert v["color_space"] == "bt709"
    assert v["color_primaries"] == "bt709"
    assert v["color_transfer"] == "bt709"
    assert v["color_range"] == "tv"
    assert a["codec_name"] == "aac"
    assert a["profile"] == "LC"
    assert int(a["sample_rate"]) == 48000
    assert int(a["channels"]) == 2
    assert abs(float(v["duration"]) - float(a["duration"])) <= 0.05

    # Confirm Closed GOP 2s (keyframes at 0.0s and 2.0s) via ffprobe packet flags
    kf_proc = subprocess.run(
        [
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-skip_frame", "nokey", "-show_entries", "frame=pts_time",
            "-of", "default=noprint_wrappers=1:nokey=1", str(fb_out),
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    kf_times = [float(ln.strip()) for ln in kf_proc.stdout.splitlines() if ln.strip()]
    assert len(kf_times) == 2, kf_times
    assert abs(kf_times[0] - 0.0) < 0.05
    assert abs(kf_times[1] - 2.0) < 0.05

    # Confirm CABAC + open_gop=0 + interlaced=0 in embedded x264 SEI metadata
    raw_bytes = fb_out.read_bytes()
    assert b"cabac=1" in raw_bytes
    assert b"open_gop=0" in raw_bytes
    assert b"interlaced=0" in raw_bytes

    # Confirm loudness within target (-14.0 LUFS / <= -1.0 dBTP)
    fb_loud = audio_master.measure_loudness(fb_out, standard="youtube", tolerance_lu=2.0)
    assert fb_loud["within_lufs"] is True, fb_loud
    assert fb_loud["within_tp"] is True, fb_loud

    # 2. Real 8K60 export probe (short 0.1s clip to keep runtime fast)
    src_8k_short = tmp_path / "short_src.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-v", "error",
            "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=60:duration=0.1",
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=24000:duration=0.1",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-ar", "48000",
            str(src_8k_short),
        ],
        check=True,
        timeout=30,
    )
    yt_out = tmp_path / "yt_8k60.mp4"
    audio_master.export_for_profile(
        src_8k_short,
        yt_out,
        "youtube-8k60",
        preset="fast",
        apply_loudnorm=False,
        timeout=120.0,
    )
    assert yt_out.is_file() and audio_master._mp4_has_faststart(yt_out) is True
    yt_atoms = mp4_atoms.inspect_mp4(yt_out)
    assert yt_atoms["edit_list"] is False
    assert yt_atoms["fast_start"] is True
    yt_streams = _ffprobe_streams(yt_out)
    yv = yt_streams["video"]
    ya = yt_streams["audio"]
    assert yv["codec_name"] == "h264"
    assert yv["profile"] == "High"
    assert int(yv["level"]) == 62
    assert int(yv["width"]) == 7680
    assert int(yv["height"]) == 4320
    assert yv["field_order"] == "progressive"
    assert int(yv["has_b_frames"]) == 2
    assert yv["color_space"] == "bt709"
    assert ya["codec_name"] == "aac"
    assert ya["profile"] == "LC"
    assert int(ya["sample_rate"]) == 48000
    assert int(ya["channels"]) == 2


# ---------------------------------------------------------------------------
# 6. Repo-Stored Preview/Shot PNGs (`videos/<video-name>/images/` -> HD 1280x720)
# ---------------------------------------------------------------------------

def test_repo_stored_preview_png_defaults_target_hd_1280x720(tmp_path: Path) -> None:
    assert build_video.PREVIEW_PNG_WIDTH == 1280
    assert build_video.PREVIEW_PNG_HEIGHT == 720
    assert build_video.PREVIEW_PNG_RESOLUTION == "1280x720"
    assert build_video.PREVIEW_PNG_MANIM_RES == "1280,720"
    assert build_video._manim_quality_spec("preview") == ("1280,720", 30)

    img_dir = build_video.resolve_episode_images_dir("ep02-demo", repo_root=tmp_path)
    assert img_dir == tmp_path / "videos" / "ep02-demo" / "images"

    captured_cmds: list[list[str]] = []

    def fake_run(cmd: list[str], **kwargs) -> subprocess.CompletedProcess[str]:
        captured_cmds.append(list(cmd))
        m_dir = Path(cmd[cmd.index("--media_dir") + 1])
        out_img = m_dir / "images" / "shots01_opening" / "S01Hook_ManimCE.png"
        out_img.parent.mkdir(parents=True, exist_ok=True)
        out_img.write_bytes(b"\x89PNG\r\n\x1a\nfake")
        return subprocess.CompletedProcess(cmd, 0)

    with mock.patch.object(build_video.subprocess, "run", side_effect=fake_run):
        dest = build_video.export_shot_preview_png(
            "videos/ep02-demo/chapters/shots01_opening.py",
            "S01Hook",
            episode="ep02-demo",
            repo_root=tmp_path,
        )

    assert dest == tmp_path / "videos" / "ep02-demo" / "images" / "S01Hook.png"
    assert dest.is_file()
    assert len(captured_cmds) == 1
    cmd = captured_cmds[0]
    assert "-s" in cmd
    assert _flag_value(cmd, "-r") == "1280,720"
    assert _flag_value(cmd, "--format") == "png"


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")
def test_inspect_frame_caps_repo_stored_shot_images_to_hd_1280x720(tmp_path: Path) -> None:
    from PIL import Image

    # 1. Extracting a frame from a 1920x1080 video into videos/<name>/images/ scales to 1280x720
    src_1080p = tmp_path / "src_1080p.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-v", "error",
            "-f", "lavfi", "-i", "color=c=#12002B:s=1920x1080:r=30:d=0.2",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            str(src_1080p),
        ],
        check=True,
        timeout=30,
    )
    repo_img_dest = tmp_path / "videos" / "ep02-demo" / "images" / "S01Hook.png"
    report = build_video.inspect_frame(src_1080p, frame_spec=0, out_path=repo_img_dest)
    assert repo_img_dest.is_file()
    assert report["width"] == 1280
    assert report["height"] == 720

    # 2. Copying a 4K PNG into videos/<name>/images/ via inspect_frame downscales to 1280x720
    src_4k_png = tmp_path / "shot_4k.png"
    Image.new("RGB", (3840, 2160), (18, 0, 43)).save(src_4k_png, format="PNG")
    repo_png_dest = tmp_path / "videos" / "ep02-demo" / "images" / "S02NoLaw.png"
    report_png = build_video.inspect_frame(src_4k_png, frame_spec=0, out_path=repo_png_dest)
    assert repo_png_dest.is_file()
    assert report_png["width"] == 1280
    assert report_png["height"] == 720

    # 3. Outside videos/<name>/images/, inspect_frame preserves native resolution by default
    native_dest = tmp_path / "native_1080p.png"
    report_native = build_video.inspect_frame(src_1080p, frame_spec=0, out_path=native_dest)
    assert report_native["width"] == 1920
    assert report_native["height"] == 1080


# ---------------------------------------------------------------------------
# 7. Wave 14A: CRF-VBV, Lossless Intermediates & Single-Lossy Master Routing
# ---------------------------------------------------------------------------

def test_build_export_profile_cmd_supports_capped_crf_vbv() -> None:
    cmd = audio_master.build_export_profile_cmd(
        "build/mezzanine.mkv",
        "dist/fb_crf.mp4",
        "facebook-1080p60",
        crf=18,
        input_color_space="bt709",
        use_soxr=True,
    )
    assert _flag_value(cmd, "-crf") == "18"
    assert "-b:v" not in cmd
    assert "-minrate" not in cmd
    assert _flag_value(cmd, "-maxrate") == "12M"
    assert _flag_value(cmd, "-bufsize") == "20M"
    assert _flag_value(cmd, "-flags") == "+cgop-ildct-ilme"
    assert _flag_value(cmd, "-use_editlist") == "0"
    assert _flag_value(cmd, "-movflags") == "+faststart+negative_cts_offsets"
    assert "-shortest" in cmd


def test_lossless_intermediate_cmd_and_render_chapter_lossless(tmp_path: Path) -> None:
    cmd = build_video.build_lossless_intermediate_cmd("ch01.mp4", "ch01_lossless.mkv")
    assert _flag_value(cmd, "-c:v") == "libx264"
    assert _flag_value(cmd, "-crf") == "0"
    assert _flag_value(cmd, "-preset") == "ultrafast"
    assert _flag_value(cmd, "-colorspace") == "bt709"
    assert _flag_value(cmd, "-color_primaries") == "bt709"
    assert _flag_value(cmd, "-color_trc") == "bt709"
    assert _flag_value(cmd, "-color_range") == "tv"

    captured_cmds: list[list[str]] = []

    def fake_run(c, **kwargs):
        captured_cmds.append(list(c))
        # Create expected .mov file inside media/videos/...
        _, fname, cls_name, _ = build_video.CHAPTERS[0]
        mov_path = (
            tmp_path
            / "media"
            / "videos"
            / Path(fname).stem
            / build_video._manim_quality_dir("preview")
            / f"{cls_name}.mov"
        )
        mov_path.parent.mkdir(parents=True, exist_ok=True)
        mov_path.write_bytes(b"fake-lossless-mov")
        return mock.Mock(returncode=0)

    with mock.patch.object(build_video.subprocess, "run", side_effect=fake_run):
        out = build_video.render_chapter(
            1,
            mode="preview",
            output_dir=tmp_path / "out",
            repo_root=tmp_path,
            precomputed_hash="abc",
            lossless=True,
        )
    assert out.suffix == ".mov"
    assert out.is_file()
    assert "--format" in captured_cmds[0]
    assert _flag_value(captured_cmds[0], "--format") == "mov"


def test_master_voice_profile_skips_double_lossy_finalize_and_cleans_intermediates(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # 1. Dry-run confirms skip_lossy_finalize and mezzanine export_source
    build_video.main(["--dry-run", "--master", "--voice", "audio/v.wav", "--profile", "facebook-1080p60"])
    plan = json.loads(capsys.readouterr().out)
    assert plan["skip_lossy_finalize"] is True
    assert plan["cleanup_intermediates"] is True
    assert plan["export_source"].endswith("ministry_digital_economy_master_mezzanine.mkv")

    # 2. Execution routes lossless mezzanine directly into export_for_profile(), never calling finalize_master()
    fake_ch = tmp_path / "ch01.mkv"
    fake_ch.write_bytes(b"ch01")
    fake_voice = tmp_path / "voice.wav"
    fake_voice.write_bytes(b"wav")
    mezz_path = tmp_path / "ministry_digital_economy_master_mezzanine.mkv"
    out_mp4 = tmp_path / "fb_out.mp4"

    def fake_concat(vids, out_p, **kwargs):
        Path(out_p).parent.mkdir(parents=True, exist_ok=True)
        Path(out_p).write_bytes(b"lossless-mezzanine")
        return Path(out_p)

    with (
        mock.patch.object(build_video, "BUILD_DIR", tmp_path),
        mock.patch.object(build_video, "ensure_preflight"),
        mock.patch.object(build_video, "render_chapters_parallel", return_value=[fake_ch]),
        mock.patch.object(build_video, "concat_chapters_crossfade", side_effect=fake_concat) as m_concat,
        mock.patch.object(
            build_video,
            "build_master_sfx_timeline",
            return_value=({"sounds": []}, tmp_path / "sfx.timeline.json"),
        ),
        mock.patch.object(audio_master, "finalize_master") as m_finalize,
        mock.patch.object(audio_master, "export_for_profile", return_value=out_mp4) as m_export,
    ):
        build_video.main([
            "--master",
            "--voice", str(fake_voice),
            "--profile", "facebook-1080p60",
            "--out", str(out_mp4),
        ])

    m_concat.assert_called_once()
    m_finalize.assert_not_called()
    m_export.assert_called_once_with(
        mezz_path,
        out_mp4,
        "facebook-1080p60",
        audio_path=fake_voice,
    )
    # Temporary lossless mezzanine must be cleaned up automatically
    assert not mezz_path.exists()


# ---------------------------------------------------------------------------
# 8. Wave 14A: Gemini 3.8 Flash TTS Raw 24 kHz PCM Ingest & Template Parity
# ---------------------------------------------------------------------------

def _generate_synthetic_24k_pcm_bytes(duration_s: float = 3.0) -> bytes:
    sr = 24000
    n = int(sr * duration_s)
    frames = bytearray()
    for i in range(n):
        t = i / sr
        env = 0.22 * (0.5 + 0.5 * math.sin(2.0 * math.pi * 2.5 * t))
        sig = (
            0.60 * math.sin(2.0 * math.pi * 180.0 * t)
            + 0.25 * math.sin(2.0 * math.pi * 540.0 * t)
            + 0.15 * math.sin(2.0 * math.pi * 1400.0 * t)
        )
        sample = max(-32767, min(32767, int(round(sig * env * 32767))))
        frames.extend(struct.pack("<h", sample))
    return bytes(frames)


def test_wrap_gemini_tts_pcm_to_wav_and_validation(tmp_path: Path) -> None:
    raw_pcm = _generate_synthetic_24k_pcm_bytes(duration_s=0.25)
    pcm_file = tmp_path / "gemini_raw.pcm"
    pcm_file.write_bytes(raw_pcm)

    wav_from_file = audio_master.wrap_gemini_tts_pcm_to_wav(pcm_file, tmp_path / "wrapped_file.wav")
    with wave.open(str(wav_from_file), "rb") as wf:
        assert wf.getnchannels() == 1
        assert wf.getsampwidth() == 2
        assert wf.getframerate() == 24000
        assert wf.getnframes() == int(24000 * 0.25)

    wav_from_bytes = audio_master.wrap_gemini_tts_pcm_to_wav(raw_pcm, tmp_path / "wrapped_bytes.wav")
    assert wav_from_bytes.read_bytes() == wav_from_file.read_bytes()

    # Existing valid 24 kHz 16-bit mono WAV passes through cleanly
    wav_passthrough = audio_master.wrap_gemini_tts_pcm_to_wav(wav_from_file, tmp_path / "passthrough.wav")
    assert wav_passthrough.read_bytes() == wav_from_file.read_bytes()

    # Empty or misaligned PCM is rejected
    with pytest.raises(ValueError, match="empty"):
        audio_master.wrap_gemini_tts_pcm_to_wav(b"", tmp_path / "empty.wav")
    with pytest.raises(ValueError, match="not aligned"):
        audio_master.wrap_gemini_tts_pcm_to_wav(b"\x00\x01\x02", tmp_path / "odd.wav")


def test_template_finalize_gemini_pcm_soxr_and_two_pass_parity(tmp_path: Path) -> None:
    if str(REPO_ROOT / "template" / "scripts") not in sys.path:
        sys.path.insert(0, str(REPO_ROOT / "template" / "scripts"))
    import finalize as tpl_fin  # noqa: E402

    raw_pcm = _generate_synthetic_24k_pcm_bytes(duration_s=0.2)
    pcm_file = tmp_path / "tts_24k.pcm"
    pcm_file.write_bytes(raw_pcm)
    out_wav = tpl_fin.wrap_gemini_tts_pcm_to_wav(pcm_file, tmp_path / "tts_24k.wav", base_dir=tmp_path)
    with wave.open(str(out_wav), "rb") as wf:
        assert wf.getframerate() == 24000
        assert wf.getnchannels() == 1
        assert wf.getsampwidth() == 2

    mix_cmd_soxr = tpl_fin.build_mix_cmd(
        str(out_wav), [], None, -26.0, 5.0, str(tmp_path / "mix.wav"),
        base_dir=tmp_path, use_soxr=True, tts_mastering=True,
    )
    fc = _flag_value(mix_cmd_soxr, "-filter_complex")
    assert "aresample=48000:resampler=soxr:precision=28:dither_method=triangular" in fc
    assert "highpass=f=80" in fc
    assert "equalizer=f=3200:t=q:w=1.4:g=-1.5" in fc
    assert "equalizer=f=5200:t=q:w=1.2:g=1.2" in fc
    assert "acompressor=threshold=-18dB:ratio=2.5:attack=10:release=120:makeup=1.5" in fc

    p2_soxr = tpl_fin.build_normalise_pass2_cmd(
        str(tmp_path / "mix.wav"),
        str(tmp_path / "norm.wav"),
        -14.0,
        -1.0,
        {
            "input_i": "-18.5",
            "input_tp": "-3.0",
            "input_lra": "5.5",
            "input_thresh": "-29.0",
            "target_offset": "0.2",
        },
        use_soxr=True,
    )
    af_p2 = _flag_value(p2_soxr, "-af")
    assert "loudnorm=I=-14.0:TP=-1.0:LRA=11" in af_p2
    assert "linear=true" in af_p2
    assert "aresample=48000:resampler=soxr:precision=28:dither_method=triangular" in af_p2

    p2_fallback = tpl_fin.build_normalise_pass2_cmd(
        str(tmp_path / "mix.wav"),
        str(tmp_path / "norm.wav"),
        -14.0,
        -1.0,
        {
            "input_i": "-18.5",
            "input_tp": "-3.0",
            "input_lra": "5.5",
            "input_thresh": "-29.0",
            "target_offset": "0.2",
        },
        use_soxr=False,
    )
    assert "aresample=48000:filter_size=256" in _flag_value(p2_fallback, "-af")


@pytest.mark.skipif(
    shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
    reason="ffmpeg/ffprobe not installed",
)
def test_e2e_gemini_raw_pcm_ingest_and_mastering(tmp_path: Path) -> None:
    if str(REPO_ROOT / "template" / "scripts") not in sys.path:
        sys.path.insert(0, str(REPO_ROOT / "template" / "scripts"))
    import mp4_atoms  # noqa: E402

    raw_pcm_path = tmp_path / "gemini_24k_mono.pcm"
    raw_pcm_path.write_bytes(_generate_synthetic_24k_pcm_bytes(duration_s=3.5))

    mastered_m4a = tmp_path / "gemini_from_pcm.m4a"
    res = audio_master.master_gemini_tts_wav(
        raw_pcm_path,
        mastered_m4a,
        profile_name="youtube-8k60",
        output_format="aac",
    )
    assert res["codec"] == "aac"
    assert res["audio_bitrate"] == "384k"
    assert res["pass1_measured"] is not None
    atoms = mp4_atoms.inspect_mp4(mastered_m4a)
    assert atoms["edit_list"] is False
    assert atoms["fast_start"] is True
    streams = _ffprobe_streams(mastered_m4a)
    a = streams["audio"]
    assert a["codec_name"] == "aac"
    assert a["profile"] == "LC"
    assert int(a["sample_rate"]) == 48000
    assert int(a["channels"]) == 2
    loud = audio_master.measure_loudness(mastered_m4a, standard="youtube", tolerance_lu=1.5)
    assert loud["within_lufs"] is True, loud
    assert loud["within_tp"] is True, loud


# ---------------------------------------------------------------------------
# 9. Wave 14A: Strictly Opt-In Vertical 9:16 30fps Profile Namespace
# ---------------------------------------------------------------------------

def test_optional_vertical_profiles_opt_in_contract() -> None:
    # Default EXPORT_PROFILES stays strictly 16:9-only
    assert set(audio_master.EXPORT_PROFILES.keys()) == {"youtube-8k60", "facebook-1080p60"}
    assert "vertical-1080p30" not in audio_master.EXPORT_PROFILES
    assert "vertical_1080p30" not in audio_master.EXPORT_PROFILES

    assert set(audio_master.OPTIONAL_VERTICAL_PROFILES.keys()) == {"vertical-1080p30"}

    # Rejected by default unless enable_vertical_profile=True
    for alias in ("vertical-1080p30", "vertical_1080p30"):
        with pytest.raises(ValueError, match="opt-in only"):
            audio_master.get_export_profile(alias)
        with pytest.raises(ValueError, match="opt-in only"):
            audio_master.build_export_profile_cmd("in.mp4", "out.mp4", alias)

    # Resolved cleanly with explicit opt-in
    spec = audio_master.get_export_profile("vertical-1080p30", enable_vertical_profile=True)
    spec_alias = audio_master.get_export_profile("vertical_1080p30", enable_vertical_profile=True)
    assert spec == spec_alias
    assert spec["aspect_ratio"] == "9:16"
    assert spec["width"] == 1080
    assert spec["height"] == 1920
    assert spec["fps"] == 30
    assert spec["video_profile"] == "high"
    assert spec["video_level"] == "4.1"
    assert spec["coder"] == 1
    assert spec["b_frames"] == 2
    assert spec["gop_frames"] == 60
    assert spec["closed_gop"] is True
    assert spec["video_bitrate"] == "6M"
    assert spec["maxrate"] == "8M"
    assert spec["bufsize"] == "12M"
    assert "minrate" not in spec
    assert spec["pix_fmt"] == "yuv420p"
    assert spec["color_space"] == "bt709"
    assert spec["audio_codec"] == "aac"
    assert spec["audio_sample_rate"] == 48000
    assert spec["loudness_lufs"] == -14.0

    # CLI rejects vertical-1080p30 without --enable-vertical-profile and accepts with it
    rejected = subprocess.run(
        [sys.executable, str(REPO_ROOT / "pipeline" / "build_video.py"), "--dry-run", "--profile", "vertical-1080p30"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert rejected.returncode != 0
    assert "opt-in only" in rejected.stderr

    for alias in ("vertical-1080p30", "vertical_1080p30"):
        accepted = subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "pipeline" / "build_video.py"),
                "--dry-run",
                "--profile",
                alias,
                "--enable-vertical-profile",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=15,
        )
        assert accepted.returncode == 0, accepted.stderr
        payload = json.loads(accepted.stdout)
        assert payload["enable_vertical_profile"] is True
        assert payload["export_profile"]["resolution"] == "1080x1920"
        assert payload["export_profile"]["fps"] == 30
        assert _flag_value(payload["export_cmd"], "-level:v") == "4.1"
        assert _flag_value(payload["export_cmd"], "-g") == "60"
        assert _flag_value(payload["export_cmd"], "-flags") == "+cgop-ildct-ilme"
        assert _flag_value(payload["export_cmd"], "-use_editlist") == "0"
        assert _flag_value(payload["export_cmd"], "-movflags") == "+faststart+negative_cts_offsets"


@pytest.mark.skipif(
    shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
    reason="ffmpeg/ffprobe not installed",
)
def test_e2e_opt_in_vertical_1080p30_ffprobe_compliance(tmp_path: Path) -> None:
    if str(REPO_ROOT / "template" / "scripts") not in sys.path:
        sys.path.insert(0, str(REPO_ROOT / "template" / "scripts"))
    import mp4_atoms  # noqa: E402

    src_vid = tmp_path / "vert_src.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-v", "error",
            "-f", "lavfi", "-i", "testsrc2=size=360x640:rate=30:duration=2.2",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            str(src_vid),
        ],
        check=True,
        timeout=30,
    )
    tts_wav = _write_synthetic_24k_tts_wav(tmp_path / "vert_voice_24k.wav", duration_s=2.2)

    vert_out = tmp_path / "vertical_1080p30.mp4"
    audio_master.export_for_profile(
        src_vid,
        vert_out,
        "vertical_1080p30",
        audio_path=tts_wav,
        preset="fast",
        enable_vertical_profile=True,
        timeout=120.0,
    )
    assert vert_out.is_file() and vert_out.stat().st_size > 0
    atoms = mp4_atoms.inspect_mp4(vert_out)
    assert atoms["edit_list"] is False
    assert atoms["fast_start"] is True

    streams = _ffprobe_streams(vert_out)
    v = streams["video"]
    a = streams["audio"]
    assert v["codec_name"] == "h264"
    assert v["profile"] == "High"
    assert int(v["level"]) == 41
    assert int(v["width"]) == 1080
    assert int(v["height"]) == 1920
    assert v["r_frame_rate"] == "30/1"
    assert v["field_order"] == "progressive"
    assert int(v["has_b_frames"]) == 2
    assert v["pix_fmt"] == "yuv420p"
    assert v["color_space"] == "bt709"
    assert v["color_primaries"] == "bt709"
    assert v["color_transfer"] == "bt709"
    assert v["color_range"] == "tv"
    assert a["codec_name"] == "aac"
    assert a["profile"] == "LC"
    assert int(a["sample_rate"]) == 48000
    assert int(a["channels"]) == 2
    assert abs(float(v["duration"]) - float(a["duration"])) <= 0.05

    # Closed 60-frame (2.0s) GOP verification
    kf_proc = subprocess.run(
        [
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-skip_frame", "nokey", "-show_entries", "frame=pts_time",
            "-of", "default=noprint_wrappers=1:nokey=1", str(vert_out),
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    kf_times = [float(ln.strip()) for ln in kf_proc.stdout.splitlines() if ln.strip()]
    assert len(kf_times) == 2, kf_times
    assert abs(kf_times[0] - 0.0) < 0.05
    assert abs(kf_times[1] - 2.0) < 0.05

