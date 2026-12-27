"""Wave 14B: Empirical ffprobe + ebur128 + MP4 Atom Export Encoding & Bitrate QC Gate tests.

Covers:
1. Unit tests mocking ffprobe/ebur128/MP4-atom payloads for every pass & fail condition:
   - codec_name == "h264", profile == "High" (CABAC)
   - H.264 level (62 for youtube-8k60, 42 for facebook-1080p60, 41 for vertical-9x16-30fps)
   - field_order == "progressive", pix_fmt == "yuv420p"
   - BT.709 color_space / color_primaries / color_transfer
   - max keyframe interval / GOP length <= 2.0 * fps
   - moov before mdat (fast_start == True) and absence of MP4 elst edit lists (edit_list == False)
   - AAC 48 kHz audio, loudness -14.0 +/- 1.0 LUFS, true peak <= -1.0 dBTP
   - A/V duration parity <= 0.05s
   - VBR bitrate bounds appropriate for the selected profile
2. template/scripts/qc.py CLI integration tests (mocked and end-to-end).
3. Empirical FFmpeg smoke tests (guarded with skipif only when ffmpeg/ffprobe are absent).
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_SCRIPTS = REPO_ROOT / "template" / "scripts"
for _p in (str(REPO_ROOT), str(TEMPLATE_SCRIPTS)):
    if _p not in sys.path:
        sys.path.append(_p)

from pipeline import qc_local  # noqa: E402

HAS_FFMPEG_AND_FFPROBE = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


# ---------------------------------------------------------------------------
# Payload Builders for Unit Tests
# ---------------------------------------------------------------------------

def _compliant_probe_payload(
    *,
    width: int = 1920,
    height: int = 1080,
    fps: int = 60,
    level: int = 42,
    video_bitrate: int = 10_500_000,
    codec_name: str = "h264",
    profile: str = "High",
    field_order: str = "progressive",
    pix_fmt: str = "yuv420p",
    color_space: str = "bt709",
    color_primaries: str = "bt709",
    color_transfer: str = "bt709",
    video_duration: str = "10.000000",
    audio_codec: str = "aac",
    audio_sample_rate: str = "48000",
    audio_duration: str = "10.010000",
    include_audio: bool = True,
) -> dict:
    streams = [
        {
            "codec_type": "video",
            "codec_name": codec_name,
            "profile": profile,
            "level": level,
            "width": width,
            "height": height,
            "r_frame_rate": f"{fps}/1",
            "avg_frame_rate": f"{fps}/1",
            "field_order": field_order,
            "pix_fmt": pix_fmt,
            "color_space": color_space,
            "color_primaries": color_primaries,
            "color_transfer": color_transfer,
            "color_range": "tv",
            "duration": video_duration,
            "bit_rate": str(video_bitrate),
        }
    ]
    if include_audio:
        streams.append(
            {
                "codec_type": "audio",
                "codec_name": audio_codec,
                "profile": "LC",
                "sample_rate": audio_sample_rate,
                "channels": 2,
                "duration": audio_duration,
                "bit_rate": "256000",
            }
        )
    return {
        "streams": streams,
        "format": {
            "format_name": "mov,mp4,m4a,3gp,3g2,mj2",
            "duration": video_duration,
            "size": "13500000",
            "bit_rate": str(video_bitrate + 256_000),
        },
    }


def _compliant_keyframes(*, total_frames: int = 240, gop: int = 120) -> dict:
    kf = list(range(0, total_frames, gop))
    return {
        "total_frames": total_frames,
        "keyframe_indices": kf,
        "max_gop_frames": gop,
    }


def _compliant_container(*, fast_start: bool = True, edit_list: bool = False) -> dict:
    return {"fast_start": fast_start, "edit_list": edit_list}


def _compliant_loudness(*, lufs: float = -14.0, true_peak: float = -1.2, lra: float = 4.5) -> dict:
    return {"lufs": lufs, "true_peak": true_peak, "lra": lra}


# ---------------------------------------------------------------------------
# 1. Compliant Profiles Pass All Checks
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    ("profile_name", "width", "height", "fps", "level", "bitrate", "gop"),
    [
        ("youtube-8k60", 7680, 4320, 60, 62, 85_000_000, 120),
        ("facebook-1080p60", 1920, 1080, 60, 42, 10_500_000, 120),
        ("vertical-9x16-30fps", 1080, 1920, 30, 41, 6_000_000, 60),
    ],
)
def test_evaluate_export_media_passes_for_compliant_profiles(
    profile_name: str,
    width: int,
    height: int,
    fps: int,
    level: int,
    bitrate: int,
    gop: int,
) -> None:
    payload = _compliant_probe_payload(
        width=width,
        height=height,
        fps=fps,
        level=level,
        video_bitrate=bitrate,
    )
    res = qc_local.evaluate_export_media(
        payload,
        keyframe_info=_compliant_keyframes(total_frames=gop * 2, gop=gop),
        container_info=_compliant_container(),
        loudness_info=_compliant_loudness(),
        profile=profile_name,
    )
    assert res["ok"] is True, f"Unexpected violations: {res['violations']}"
    assert res["violations"] == []
    assert res["profile"] == profile_name
    assert res["metrics"]["level"] == level
    assert res["metrics"]["max_gop_frames"] == gop
    assert res["metrics"]["fast_start"] is True
    assert res["metrics"]["edit_list"] is False


def test_evaluate_export_media_rejects_unknown_profile() -> None:
    with pytest.raises(ValueError, match="Unsupported export QC profile"):
        qc_local.evaluate_export_media(_compliant_probe_payload(), profile="nonexistent-profile")


# ---------------------------------------------------------------------------
# 2. Individual Invariant Failure Diagnostics
# ---------------------------------------------------------------------------

def test_fails_on_wrong_codec_and_non_high_profile() -> None:
    payload = _compliant_probe_payload(codec_name="hevc", profile="Main")
    res = qc_local.evaluate_export_media(
        payload,
        keyframe_info=_compliant_keyframes(),
        container_info=_compliant_container(),
        loudness_info=_compliant_loudness(),
        profile="facebook-1080p60",
    )
    assert res["ok"] is False
    assert res["checks"]["video_codec"]["ok"] is False
    assert res["checks"]["video_profile"]["ok"] is False
    joined = " | ".join(res["violations"])
    assert "codec_name='hevc'" in joined
    assert "profile='Main'" in joined


@pytest.mark.parametrize(
    ("profile_name", "width", "height", "fps", "bad_level", "expected_level"),
    [
        ("youtube-8k60", 7680, 4320, 60, 51, 62),
        ("facebook-1080p60", 1920, 1080, 60, 40, 42),
        ("vertical-9x16-30fps", 1080, 1920, 30, 40, 41),
    ],
)
def test_fails_on_wrong_h264_level(
    profile_name: str,
    width: int,
    height: int,
    fps: int,
    bad_level: int,
    expected_level: int,
) -> None:
    payload = _compliant_probe_payload(
        width=width,
        height=height,
        fps=fps,
        level=bad_level,
        video_bitrate=85_000_000 if profile_name == "youtube-8k60" else (10_500_000 if profile_name == "facebook-1080p60" else 6_000_000),
    )
    res = qc_local.evaluate_export_media(
        payload,
        keyframe_info=_compliant_keyframes(total_frames=fps * 4, gop=fps * 2),
        container_info=_compliant_container(),
        loudness_info=_compliant_loudness(),
        profile=profile_name,
    )
    assert res["ok"] is False
    assert res["checks"]["video_level"]["ok"] is False
    assert any(f"level={bad_level}" in v and str(expected_level) in v for v in res["violations"])


@pytest.mark.parametrize("bad_field_order", ["tt", "bb", "tb", "unknown", ""])
def test_fails_on_interlaced_or_unknown_field_order(bad_field_order: str) -> None:
    payload = _compliant_probe_payload(field_order=bad_field_order)
    res = qc_local.evaluate_export_media(
        payload,
        keyframe_info=_compliant_keyframes(),
        container_info=_compliant_container(),
        loudness_info=_compliant_loudness(),
        profile="facebook-1080p60",
    )
    assert res["ok"] is False
    assert res["checks"]["field_order"]["ok"] is False
    assert any("field_order" in v and "progressive" in v for v in res["violations"])


def test_fails_on_wrong_pix_fmt_and_non_bt709_color() -> None:
    payload = _compliant_probe_payload(
        pix_fmt="yuv444p",
        color_space="smpte170m",
        color_primaries="unknown",
        color_transfer="bt470bg",
    )
    res = qc_local.evaluate_export_media(
        payload,
        keyframe_info=_compliant_keyframes(),
        container_info=_compliant_container(),
        loudness_info=_compliant_loudness(),
        profile="facebook-1080p60",
    )
    assert res["ok"] is False
    assert res["checks"]["pix_fmt"]["ok"] is False
    assert res["checks"]["color_bt709"]["ok"] is False
    joined = " | ".join(res["violations"])
    assert "yuv444p" in joined
    assert "color_space='smpte170m'" in joined
    assert "color_primaries='unknown'" in joined
    assert "color_transfer='bt470bg'" in joined


@pytest.mark.parametrize(("fps", "gop_frames"), [(60, 150), (30, 90)])
def test_fails_on_gop_exceeding_two_seconds(fps: int, gop_frames: int) -> None:
    payload = _compliant_probe_payload(
        width=1920 if fps == 60 else 1080,
        height=1080 if fps == 60 else 1920,
        fps=fps,
        level=42 if fps == 60 else 41,
        video_bitrate=10_500_000 if fps == 60 else 6_000_000,
    )
    res = qc_local.evaluate_export_media(
        payload,
        keyframe_info={"total_frames": gop_frames * 2, "keyframe_indices": [0, gop_frames], "max_gop_frames": gop_frames},
        container_info=_compliant_container(),
        loudness_info=_compliant_loudness(),
        profile="facebook-1080p60" if fps == 60 else "vertical-9x16-30fps",
    )
    assert res["ok"] is False
    assert res["checks"]["gop_interval"]["ok"] is False
    assert any("gop_interval" in v and str(gop_frames) in v for v in res["violations"])


def test_fails_on_edit_list_and_non_faststart_moov() -> None:
    res = qc_local.evaluate_export_media(
        _compliant_probe_payload(),
        keyframe_info=_compliant_keyframes(),
        container_info=_compliant_container(fast_start=False, edit_list=True),
        loudness_info=_compliant_loudness(),
        profile="facebook-1080p60",
    )
    assert res["ok"] is False
    assert res["checks"]["container_fast_start"]["ok"] is False
    assert res["checks"]["container_no_edit_list"]["ok"] is False
    joined = " | ".join(res["violations"])
    assert "moov" in joined
    assert "elst" in joined


def test_fails_on_av_duration_drift_over_50ms() -> None:
    payload = _compliant_probe_payload(video_duration="10.000000", audio_duration="10.080000")
    res = qc_local.evaluate_export_media(
        payload,
        keyframe_info=_compliant_keyframes(),
        container_info=_compliant_container(),
        loudness_info=_compliant_loudness(),
        profile="facebook-1080p60",
    )
    assert res["ok"] is False
    assert res["checks"]["av_duration_parity"]["ok"] is False
    assert res["metrics"]["av_duration_diff_s"] == pytest.approx(0.08, abs=1e-4)
    assert any("av_duration_parity" in v and "0.080s" in v for v in res["violations"])


@pytest.mark.parametrize(
    ("lufs", "true_peak"),
    [
        (-16.2, -1.2),
        (-12.5, -1.2),
        (-14.0, -0.5),
        (float("-inf"), -2.0),
    ],
)
def test_fails_on_loudness_or_true_peak_out_of_spec(lufs: float, true_peak: float) -> None:
    res = qc_local.evaluate_export_media(
        _compliant_probe_payload(),
        keyframe_info=_compliant_keyframes(),
        container_info=_compliant_container(),
        loudness_info=_compliant_loudness(lufs=lufs, true_peak=true_peak),
        profile="facebook-1080p60",
    )
    assert res["ok"] is False
    assert res["checks"]["audio_loudness"]["ok"] is False
    assert any("audio_loudness" in v for v in res["violations"])


def test_fails_on_wrong_audio_codec_and_sample_rate() -> None:
    payload = _compliant_probe_payload(audio_codec="mp3", audio_sample_rate="44100")
    res = qc_local.evaluate_export_media(
        payload,
        keyframe_info=_compliant_keyframes(),
        container_info=_compliant_container(),
        loudness_info=_compliant_loudness(),
        profile="facebook-1080p60",
    )
    assert res["ok"] is False
    assert res["checks"]["audio_stream"]["ok"] is False
    joined = " | ".join(res["violations"])
    assert "mp3" in joined
    assert "44100" in joined


@pytest.mark.parametrize(
    ("profile_name", "width", "height", "fps", "level", "bad_bitrate"),
    [
        ("youtube-8k60", 7680, 4320, 60, 62, 15_000_000),
        ("youtube-8k60", 7680, 4320, 60, 62, 180_000_000),
        ("facebook-1080p60", 1920, 1080, 60, 42, 2_000_000),
        ("facebook-1080p60", 1920, 1080, 60, 42, 25_000_000),
        ("vertical-9x16-30fps", 1080, 1920, 30, 41, 1_500_000),
        ("vertical-9x16-30fps", 1080, 1920, 30, 41, 14_000_000),
    ],
)
def test_fails_on_vbr_bitrate_out_of_profile_bounds(
    profile_name: str,
    width: int,
    height: int,
    fps: int,
    level: int,
    bad_bitrate: int,
) -> None:
    payload = _compliant_probe_payload(
        width=width,
        height=height,
        fps=fps,
        level=level,
        video_bitrate=bad_bitrate,
    )
    res = qc_local.evaluate_export_media(
        payload,
        keyframe_info=_compliant_keyframes(total_frames=fps * 4, gop=fps * 2),
        container_info=_compliant_container(),
        loudness_info=_compliant_loudness(),
        profile=profile_name,
    )
    assert res["ok"] is False
    assert res["checks"]["video_bitrate_bounds"]["ok"] is False
    assert any("video_bitrate_bounds" in v for v in res["violations"])


def test_inspect_export_media_wires_all_probes(monkeypatch, tmp_path: Path) -> None:
    dummy = tmp_path / "export.mp4"
    dummy.write_bytes(b"mock")
    monkeypatch.setattr(qc_local, "_probe_export_streams", lambda _p, timeout=30: _compliant_probe_payload())
    monkeypatch.setattr(qc_local, "_probe_export_keyframes", lambda _p, timeout=30: _compliant_keyframes())
    monkeypatch.setattr(qc_local, "_inspect_export_container", lambda _p: _compliant_container())
    monkeypatch.setattr(qc_local, "_measure_export_loudness", lambda _p, timeout=120: _compliant_loudness())

    res = qc_local.inspect_export_media(dummy, profile="facebook-1080p60")
    assert res["ok"] is True
    assert res["path"] == str(dummy)
    assert res["violations"] == []


# ---------------------------------------------------------------------------
# 3. template/scripts/qc.py CLI Integration (Mocked Probes)
# ---------------------------------------------------------------------------

def test_template_qc_main_passes_and_fails_on_export_invariants(monkeypatch, tmp_path: Path) -> None:
    import qc as template_qc

    dummy = tmp_path / "final.mp4"
    dummy.write_bytes(b"")
    out_json = tmp_path / "qc.json"
    out_md = tmp_path / "QC_REPORT.md"

    payload = _compliant_probe_payload()
    fmt = payload["format"]
    v = payload["streams"][0]
    au = payload["streams"][1]

    monkeypatch.setattr(template_qc, "probe", lambda _p: (fmt, v, au))
    monkeypatch.setattr(template_qc, "probe_keyframes", lambda _p: _compliant_keyframes())
    monkeypatch.setattr(template_qc, "mp4_facts", lambda _p: _compliant_container())
    monkeypatch.setattr(template_qc, "loudness", lambda _p: _compliant_loudness())
    monkeypatch.setattr(template_qc, "detectors", lambda *_a: ([], [], []))
    monkeypatch.setattr(template_qc, "opening_frame_uniform", lambda _p: False)
    monkeypatch.setattr(
        template_qc,
        "flash_screen",
        lambda _p: {"max_transitions_in_1s": 0, "at": 0.0, "limit": 6, "pass": True},
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "qc.py",
            str(dummy),
            "--profile",
            "facebook-1080p60",
            "--json",
            str(out_json),
            "--report",
            str(out_md),
        ],
    )

    with pytest.raises(SystemExit) as exc_ok:
        template_qc.main()
    assert exc_ok.value.code == 0
    rep_ok = json.loads(out_json.read_text(encoding="utf-8"))
    assert rep_ok["status"] == "PASS"
    assert rep_ok["facts"]["export_encoding_ok"] is True
    assert rep_ok["findings"] == []

    # Now inject multiple export violations and assert hard FAIL (exit code 1)
    bad_payload = _compliant_probe_payload(
        level=40,
        field_order="tt",
        video_duration="10.000000",
        audio_duration="10.120000",
    )
    monkeypatch.setattr(
        template_qc,
        "probe",
        lambda _p: (bad_payload["format"], bad_payload["streams"][0], bad_payload["streams"][1]),
    )
    monkeypatch.setattr(
        template_qc,
        "probe_keyframes",
        lambda _p: {"total_frames": 300, "keyframe_indices": [0, 180], "max_gop_frames": 180},
    )
    monkeypatch.setattr(template_qc, "mp4_facts", lambda _p: _compliant_container(fast_start=False, edit_list=True))
    monkeypatch.setattr(template_qc, "loudness", lambda _p: _compliant_loudness(lufs=-18.0, true_peak=-0.3))

    with pytest.raises(SystemExit) as exc_fail:
        template_qc.main()
    assert exc_fail.value.code == 1
    rep_fail = json.loads(out_json.read_text(encoding="utf-8"))
    assert rep_fail["status"] == "FAIL"
    assert rep_fail["facts"]["export_encoding_ok"] is False
    fail_texts = [f["text"] for f in rep_fail["findings"] if f["level"] == "FAIL"]
    joined = " | ".join(fail_texts)
    assert "video_level" in joined
    assert "field_order" in joined
    assert "gop_interval" in joined
    assert "container_fast_start" in joined
    assert "container_no_edit_list" in joined
    assert "av_duration_parity" in joined
    assert "audio_loudness" in joined


# ---------------------------------------------------------------------------
# 4. Empirical FFmpeg + ffprobe Smoke Tests (Real Synthetic MP4s)
# ---------------------------------------------------------------------------

@pytest.mark.skipif(not HAS_FFMPEG_AND_FFPROBE, reason="ffmpeg/ffprobe not available in PATH")
def test_empirical_ffmpeg_smoke_compliant_and_noncompliant_mp4(tmp_path: Path) -> None:
    compliant_mp4 = tmp_path / "compliant_smoke.mp4"
    noncompliant_mp4 = tmp_path / "noncompliant_smoke.mp4"

    # Build a tiny 2-second compliant synthetic MP4:
    # 320x180 @ 30fps, H.264 High, progressive, yuv420p, BT.709, GOP=60 (<= 2s),
    # +faststart, no elst edit list (-bf 0 -movflags +faststart), 48 kHz AAC stereo
    # mastered to -14.0 LUFS / <= -1.0 dBTP, A/V duration parity <= 0.05s.
    cmd_good = [
        "ffmpeg",
        "-hide_banner",
        "-v",
        "error",
        "-y",
        "-f",
        "lavfi",
        "-i",
        "testsrc2=size=320x180:rate=30:duration=2",
        "-f",
        "lavfi",
        "-i",
        "sine=frequency=440:sample_rate=48000:duration=2",
        "-vf",
        "setparams=field_mode=prog:color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv,format=yuv420p",
        "-c:v",
        "libx264",
        "-preset",
        "fast",
        "-profile:v",
        "high",
        "-level:v",
        "4.1",
        "-coder",
        "1",
        "-bf",
        "0",
        "-g",
        "60",
        "-keyint_min",
        "60",
        "-sc_threshold",
        "0",
        "-flags",
        "+cgop",
        "-colorspace",
        "bt709",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-color_range",
        "tv",
        "-af",
        "volume=+7.8dB,alimiter=limit=0.85:level=disabled,aresample=48000",
        "-c:a",
        "aac",
        "-profile:a",
        "aac_low",
        "-ar",
        "48000",
        "-ac",
        "2",
        "-b:a",
        "192k",
        "-shortest",
        "-movflags",
        "+faststart",
        "-use_editlist",
        "0",
        "-write_tmcd",
        "0",
        str(compliant_mp4),
    ]
    proc_good = subprocess.run(cmd_good, capture_output=True, text=True, timeout=30)
    assert proc_good.returncode == 0, f"ffmpeg compliant encode failed: {proc_good.stderr}"

    res_good = qc_local.inspect_export_media(compliant_mp4)
    assert res_good["ok"] is True, f"Compliant synthetic MP4 failed QC: {res_good['violations']}"
    assert res_good["violations"] == []
    assert res_good["metrics"]["codec_name"] == "h264"
    assert res_good["metrics"]["profile"] == "High"
    assert res_good["metrics"]["field_order"] == "progressive"
    assert res_good["metrics"]["pix_fmt"] == "yuv420p"
    assert res_good["metrics"]["fast_start"] is True
    assert res_good["metrics"]["edit_list"] is False
    assert res_good["metrics"]["max_gop_frames"] <= 60
    assert res_good["metrics"]["av_duration_diff_s"] <= 0.05
    assert -15.0 <= res_good["metrics"]["lufs"] <= -13.0
    assert res_good["metrics"]["true_peak"] <= -1.0

    # Build a tiny 3-second non-compliant MP4:
    # Constrained Baseline profile (no CABAC), no BT.709 tags, GOP=250 (> 60 at 30fps),
    # no faststart (moov at end), 44.1 kHz audio, quiet -35 LUFS audio.
    cmd_bad = [
        "ffmpeg",
        "-hide_banner",
        "-v",
        "error",
        "-y",
        "-f",
        "lavfi",
        "-i",
        "testsrc2=size=320x180:rate=30:duration=3",
        "-f",
        "lavfi",
        "-i",
        "sine=frequency=440:sample_rate=44100:duration=3",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-profile:v",
        "baseline",
        "-g",
        "250",
        "-sc_threshold",
        "0",
        "-af",
        "volume=-32dB",
        "-c:a",
        "aac",
        "-ar",
        "44100",
        "-ac",
        "2",
        "-b:a",
        "128k",
        str(noncompliant_mp4),
    ]
    proc_bad = subprocess.run(cmd_bad, capture_output=True, text=True, timeout=30)
    assert proc_bad.returncode == 0, f"ffmpeg non-compliant encode failed: {proc_bad.stderr}"

    res_bad = qc_local.inspect_export_media(noncompliant_mp4)
    assert res_bad["ok"] is False
    assert res_bad["checks"]["video_profile"]["ok"] is False
    assert res_bad["checks"]["color_bt709"]["ok"] is False
    assert res_bad["checks"]["gop_interval"]["ok"] is False
    assert res_bad["checks"]["container_fast_start"]["ok"] is False
    assert res_bad["checks"]["audio_stream"]["ok"] is False
    assert res_bad["checks"]["audio_loudness"]["ok"] is False

    # End-to-end CLI check on template/scripts/qc.py
    qc_script = REPO_ROOT / "template" / "scripts" / "qc.py"
    cli_good = subprocess.run(
        [
            sys.executable,
            str(qc_script),
            str(compliant_mp4),
            "--json",
            str(tmp_path / "good_qc.json"),
            "--report",
            str(tmp_path / "good_qc.md"),
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert cli_good.returncode == 0, f"qc.py failed on compliant MP4: {cli_good.stdout}\n{cli_good.stderr}"

    cli_bad = subprocess.run(
        [
            sys.executable,
            str(qc_script),
            str(noncompliant_mp4),
            "--json",
            str(tmp_path / "bad_qc.json"),
            "--report",
            str(tmp_path / "bad_qc.md"),
        ],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert cli_bad.returncode == 1, f"qc.py unexpectedly passed on non-compliant MP4: {cli_bad.stdout}"
    bad_report = json.loads((tmp_path / "bad_qc.json").read_text(encoding="utf-8"))
    assert bad_report["status"] == "FAIL"
    assert bad_report["facts"]["export_encoding_ok"] is False
