"""Comprehensive pytest suite for standardized main 16:9 export profiles:
- `youtube-8k60`: 7680x4320 @ 60 fps, 80M minrate/target, 120M maxrate, 160M bufsize
- `facebook-1080p60`: 1920x1080 @ 60 fps, 10M minrate/target, 12M maxrate, 20M bufsize
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from unittest import mock

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline import audio_master, build_video  # noqa: E402


# ---------------------------------------------------------------------------
# 1. Canonical EXPORT_PROFILES Registry & Lookup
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
    assert yt["video_codec"] == "libx264"
    assert yt["pix_fmt"] == "yuv420p"
    assert yt["video_bitrate"] == "80M"
    assert yt["minrate"] == "80M"
    assert yt["maxrate"] == "120M"
    assert yt["bufsize"] == "160M"
    assert yt["color_space"] == "bt709"
    assert yt["color_primaries"] == "bt709"
    assert yt["color_trc"] == "bt709"
    assert yt["color_range"] == "tv"
    assert yt["faststart"] is True
    assert yt["audio_codec"] == "aac"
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
    assert fb["video_codec"] == "libx264"
    assert fb["pix_fmt"] == "yuv420p"
    assert fb["video_bitrate"] == "10M"
    assert fb["minrate"] == "10M"
    assert fb["maxrate"] == "12M"
    assert fb["bufsize"] == "20M"
    assert fb["color_space"] == "bt709"
    assert fb["color_primaries"] == "bt709"
    assert fb["color_trc"] == "bt709"
    assert fb["color_range"] == "tv"
    assert fb["faststart"] is True
    assert fb["audio_codec"] == "aac"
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


# ---------------------------------------------------------------------------
# 2. FFmpeg Command Generation & Export Execution
# ---------------------------------------------------------------------------

def _flag_value(cmd: list[str], flag: str) -> str:
    idx = cmd.index(flag)
    return cmd[idx + 1]


@pytest.mark.parametrize(
    ("profile_name", "expected_scale", "expected_bv", "expected_max", "expected_buf"),
    [
        ("youtube-8k60", "scale=7680:4320:flags=lanczos", "80M", "120M", "160M"),
        ("facebook-1080p60", "scale=1920:1080:flags=lanczos", "10M", "12M", "20M"),
    ],
)
def test_build_export_profile_cmd_flags_and_bt709_handling(
    profile_name: str,
    expected_scale: str,
    expected_bv: str,
    expected_max: str,
    expected_buf: str,
) -> None:
    cmd_untagged = audio_master.build_export_profile_cmd(
        "dist/master.mp4",
        f"dist/{profile_name}.mp4",
        profile_name,
        input_color_space=None,
    )
    assert cmd_untagged[0] == "ffmpeg"
    vf = _flag_value(cmd_untagged, "-vf")
    assert expected_scale in vf
    assert "in_color_matrix=bt601:in_range=tv" in vf
    assert "out_color_matrix=bt709:out_range=tv" in vf
    assert "fps=60" in vf
    assert "format=yuv420p" in vf

    assert _flag_value(cmd_untagged, "-c:v") == "libx264"
    assert _flag_value(cmd_untagged, "-profile:v") == "high"
    assert _flag_value(cmd_untagged, "-pix_fmt") == "yuv420p"
    assert _flag_value(cmd_untagged, "-r") == "60"
    assert _flag_value(cmd_untagged, "-b:v") == expected_bv
    assert _flag_value(cmd_untagged, "-minrate") == expected_bv
    assert _flag_value(cmd_untagged, "-maxrate") == expected_max
    assert _flag_value(cmd_untagged, "-bufsize") == expected_buf
    assert _flag_value(cmd_untagged, "-colorspace") == "bt709"
    assert _flag_value(cmd_untagged, "-color_primaries") == "bt709"
    assert _flag_value(cmd_untagged, "-color_trc") == "bt709"
    assert _flag_value(cmd_untagged, "-color_range") == "tv"
    assert _flag_value(cmd_untagged, "-c:a") == "aac"
    assert _flag_value(cmd_untagged, "-ar") == "48000"
    assert _flag_value(cmd_untagged, "-ac") == "2"
    assert "loudnorm=I=-14.0:TP=-1.0:LRA=11" in _flag_value(cmd_untagged, "-af")
    assert _flag_value(cmd_untagged, "-movflags") == "+faststart"
    assert cmd_untagged[-1].endswith(f"{profile_name}.mp4")

    # Already BT.709 source skips BT.601->BT.709 matrix conversion
    cmd_bt709 = audio_master.build_export_profile_cmd(
        "dist/master.mp4",
        f"dist/{profile_name}.mp4",
        profile_name,
        audio_path="audio/narration_iq.wav",
        input_color_space="bt709",
    )
    vf_bt709 = _flag_value(cmd_bt709, "-vf")
    assert expected_scale in vf_bt709
    assert "in_color_matrix=bt601" not in vf_bt709
    assert "-map" in cmd_bt709
    assert "0:v:0" in cmd_bt709
    assert "1:a:0" in cmd_bt709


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
        mock.patch.object(audio_master.subprocess, "run", side_effect=fake_run),
    ):
        result = audio_master.export_for_profile(src, out, "facebook-1080p60", timeout=120.0)

    assert result == out
    assert out.parent.is_dir()
    assert captured["timeout"] == 120.0
    assert captured["check"] is True
    assert _flag_value(captured["cmd"], "-b:v") == "10M"  # type: ignore[arg-type]
    assert _flag_value(captured["cmd"], "-maxrate") == "12M"  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# 3. CLI --profile Parsing, --dry-run & Dispatch in pipeline/build_video.py
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    ("profile_name", "expected_res", "expected_min", "expected_max"),
    [
        ("youtube-8k60", "7680x4320", "80M", "120M"),
        ("facebook-1080p60", "1920x1080", "10M", "12M"),
    ],
)
def test_build_video_cli_dry_run_for_profiles(
    capsys: pytest.CaptureFixture[str],
    profile_name: str,
    expected_res: str,
    expected_min: str,
    expected_max: str,
) -> None:
    build_video.main(["--dry-run", "--profile", profile_name])
    payload = json.loads(capsys.readouterr().out)
    assert payload["dry_run"] is True
    assert payload["profile"] == profile_name
    assert payload["export_profile"]["resolution"] == expected_res
    assert payload["export_profile"]["fps"] == 60
    assert payload["export_profile"]["minrate"] == expected_min
    assert payload["export_profile"]["maxrate"] == expected_max
    assert payload["export_cmd"][0] == "ffmpeg"
    assert expected_min in payload["export_cmd"]
    assert expected_max in payload["export_cmd"]


def test_build_video_cli_subprocess_dry_run_and_invalid_profile() -> None:
    for profile_name in ("youtube-8k60", "facebook-1080p60"):
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "pipeline" / "build_video.py"), "--dry-run", "--profile", profile_name],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=15,
        )
        assert proc.returncode == 0, proc.stderr
        parsed = json.loads(proc.stdout)
        assert parsed["profile"] == profile_name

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


# ---------------------------------------------------------------------------
# 4. dist/analytics_cadence.json & Makefile Targets
# ---------------------------------------------------------------------------

def test_analytics_cadence_reflects_16x9_export_profiles_without_shorts_keys() -> None:
    cadence = json.loads((REPO_ROOT / "dist" / "analytics_cadence.json").read_text(encoding="utf-8"))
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
    assert yt["min_bitrate"] == "80M"
    assert yt["max_bitrate"] == "120M"

    fb = profiles["facebook-1080p60"]
    assert fb["aspect_ratio"] == "16:9"
    assert fb["resolution"] == "1920x1080"
    assert fb["fps"] == 60
    assert fb["min_bitrate"] == "10M"
    assert fb["max_bitrate"] == "12M"


def test_makefile_has_main_16x9_export_profile_targets() -> None:
    makefile = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
    assert "youtube-8k60:" in makefile
    assert "facebook-1080p60:" in makefile
    assert "pipeline/build_video.py --profile youtube-8k60" in makefile
    assert "pipeline/build_video.py --profile facebook-1080p60" in makefile
    assert "short:" not in makefile
    assert "short-4k:" not in makefile
