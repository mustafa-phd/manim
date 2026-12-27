"""Wave 15F dedicated test suite (narrowed to disjoint Wave 15F files):
- template/scripts/qc.py:
  - WCAG 2.2 SC 2.3.1 60fps anti-aliased & localized 10-degree/quadrant flash screener
  - Single-pass FFmpeg QC (ebur128 + silencedetect + blackdetect + freezedetect + optional --frames)
  - Export encoding probe checks (H.264 High, BT.709, 2s closed GOP, AAC-LC 48 kHz, VBR bitrate)
  - Non-false-pass missing dubbing stems (SKIPPED_MISSING vs hard-fail MISSING)
- components/shot_helpers.py: Pillow 10+ Image.Resampling.BICUBIC migration
- pyproject.toml & tests/test_wave9a_architecture_tokens.py: root pytest config & deleted-Shorts cleanup
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
TPL_SCRIPTS = REPO_ROOT / "template" / "scripts"
if str(TPL_SCRIPTS) not in sys.path:
    sys.path.append(str(TPL_SCRIPTS))

import qc as template_qc  # noqa: E402


# ---------------------------------------------------------------------------
# Helpers for synthetic RGB24 frames (stdlib-only)
# ---------------------------------------------------------------------------

def _solid_frame(w: int, h: int, rgb: tuple[int, int, int]) -> bytes:
    return bytes(rgb) * (w * h)


def _split_screen_frame(
    w: int,
    h: int,
    left_rgb: tuple[int, int, int],
    right_rgb: tuple[int, int, int],
) -> bytes:
    half = w // 2
    row = bytes(left_rgb) * half + bytes(right_rgb) * (w - half)
    return row * h


def _quadrant_frame(
    w: int,
    h: int,
    tl_rgb: tuple[int, int, int],
    bg_rgb: tuple[int, int, int],
) -> bytes:
    half_w = w // 2
    half_h = h // 2
    top_row = bytes(tl_rgb) * half_w + bytes(bg_rgb) * (w - half_w)
    bot_row = bytes(bg_rgb) * w
    return top_row * half_h + bot_row * (h - half_h)


# ---------------------------------------------------------------------------
# 1. WCAG 2.2 SC 2.3.1 Photosensitive Flash Screener (60fps + Localized Grid)
# ---------------------------------------------------------------------------

def test_flash_screener_defaults_to_60fps_and_never_downsamples():
    assert template_qc.DEFAULT_FLASH_SAMPLE_FPS == 60
    assert template_qc._resolve_flash_sample_fps(native_fps=60.0) == 60
    assert template_qc._resolve_flash_sample_fps(native_fps=120.0) == 120
    assert template_qc._resolve_flash_sample_fps(native_fps=30.0) == 60


def test_flash_screener_catches_10hz_and_30hz_strobes_at_60fps():
    w, h = 16, 9
    dark = _solid_frame(w, h, (18, 0, 43))
    bright = _solid_frame(w, h, (255, 255, 255))

    # 10 Hz strobe @ 60fps: toggles every 3 frames (20 transitions / 10 flashes in 1s)
    frames_10hz = [dark if (i // 3) % 2 == 0 else bright for i in range(60)]
    res_10hz = template_qc.analyze_rgb_frames(frames_10hz, sample_fps=60, width=w, height=h)
    assert res_10hz["pass"] is False
    assert res_10hz["general_flash"]["pass"] is False
    assert res_10hz["general_flash"]["max_transitions_in_1s"] > 6

    # 30 Hz strobe @ 60fps: toggles every single frame (59 transitions in 1s; aliases at 12/30fps)
    frames_30hz = [dark if i % 2 == 0 else bright for i in range(60)]
    res_30hz = template_qc.analyze_rgb_frames(frames_30hz, sample_fps=60, width=w, height=h)
    assert res_30hz["pass"] is False
    assert res_30hz["general_flash"]["max_transitions_in_1s"] >= 50


def test_flash_screener_catches_split_screen_opposing_4hz_strobe():
    """Left half flashes dark->bright while right half flashes bright->dark (zero net mean delta)."""
    w, h = 16, 9
    dark = (18, 0, 43)
    bright = (255, 255, 255)
    state_a = _split_screen_frame(w, h, dark, bright)
    state_b = _split_screen_frame(w, h, bright, dark)

    # 4 Hz strobe @ 60fps -> toggle every 7 frames (~8.5 transitions in 1s > 6 limit)
    frames = [state_a if (i // 7) % 2 == 0 else state_b for i in range(60)]
    res = template_qc.analyze_rgb_frames(frames, sample_fps=60, width=w, height=h)
    assert res["pass"] is False, f"Split-screen opposing 4Hz strobe must FAIL: {res}"
    assert res["general_flash"]["max_transitions_in_1s"] > 6


def test_flash_screener_catches_localized_quadrant_4hz_strobe_and_passes_static():
    w, h = 16, 9
    dark = (18, 0, 43)
    bright = (255, 255, 255)
    q_dark = _quadrant_frame(w, h, dark, dark)
    q_bright = _quadrant_frame(w, h, bright, dark)

    frames_quad = [q_dark if (i // 7) % 2 == 0 else q_bright for i in range(60)]
    res_quad = template_qc.analyze_rgb_frames(frames_quad, sample_fps=60, width=w, height=h)
    assert res_quad["pass"] is False
    assert res_quad["localized_block_triggered"] is True

    # Static dark indigo frames must pass cleanly
    frames_safe = [q_dark for _ in range(60)]
    res_safe = template_qc.analyze_rgb_frames(frames_safe, sample_fps=60, width=w, height=h)
    assert res_safe["pass"] is True
    assert res_safe["max_transitions_in_1s"] == 0


# ---------------------------------------------------------------------------
# 2. Single-Pass FFmpeg QC, Export Encoding Probes & Non-False-Pass Stems
# ---------------------------------------------------------------------------

def test_single_pass_ffmpeg_command_combines_ebur128_silence_and_frames(tmp_path: Path):
    frames_dir = tmp_path / "frames"
    cmd = template_qc.build_single_pass_inspection_cmd(
        "master.mp4",
        has_audio=True,
        sample_fps=60,
        include_loudness=True,
        frames_dir=frames_dir,
    )
    joined = " ".join(cmd)
    assert "split=3" in joined
    assert "blackdetect" in joined
    assert "freezedetect" in joined
    assert "fps=60" in joined
    assert "silencedetect" in joined
    assert "ebur128=peak=true" in joined
    assert "%05d.jpg" in joined


def test_evaluate_export_encoding_checks_aac_lc_and_gop_and_passes_compliant():
    fmt = {"duration": "10.0", "bit_rate": "10000000"}
    v = {
        "codec_type": "video",
        "codec_name": "h264",
        "profile": "High",
        "level": 42,
        "field_order": "progressive",
        "pix_fmt": "yuv420p",
        "width": 1920,
        "height": 1080,
        "r_frame_rate": "60/1",
        "color_space": "bt709",
        "color_primaries": "bt709",
        "color_transfer": "bt709",
        "bit_rate": "10000000",
        "duration": "10.0",
    }
    au_ok = {
        "codec_type": "audio",
        "codec_name": "aac",
        "profile": "LC",
        "sample_rate": "48000",
        "duration": "10.0",
    }
    mp4_ok = {"fast_start": True, "edit_list": False}
    kf_ok = {"total_frames": 600, "keyframe_indices": [0, 120, 240], "max_gop_frames": 120}
    ld_ok = {"lufs": -14.0, "lra": 4.0, "true_peak": -1.5}

    issues_ok, rep_ok = template_qc.evaluate_export_encoding(
        fmt, v, au_ok, mp4_info=mp4_ok, keyframe_info=kf_ok, loudness_info=ld_ok, profile="facebook-1080p60"
    )
    assert rep_ok["ok"] is True
    assert issues_ok == []

    # Reject non-AAC-LC profile (e.g. HE-AAC)
    au_bad = dict(au_ok, profile="HE-AAC")
    issues_bad, rep_bad = template_qc.evaluate_export_encoding(
        fmt, v, au_bad, mp4_info=mp4_ok, keyframe_info=kf_ok, loudness_info=ld_ok, profile="facebook-1080p60"
    )
    assert rep_bad["ok"] is False
    assert any("AAC-LC" in msg for _, msg in issues_bad)


def test_audit_dubbing_stems_never_produces_unqualified_pass_when_missing(tmp_path: Path):
    empty_stems = tmp_path / "dubbing_stems"
    empty_stems.mkdir()

    # Optional mode: must report SKIPPED_MISSING, never PASS
    res_opt = template_qc.audit_dubbing_stems(empty_stems, require_stems=False)
    assert res_opt["checked_count"] == 0
    assert res_opt["status"] == "SKIPPED_MISSING"
    assert res_opt["status"] != "PASS"

    # Strict mode: must hard-fail with status MISSING
    res_strict = template_qc.audit_dubbing_stems(empty_stems, require_stems=True)
    assert res_strict["ok"] is False
    assert res_strict["status"] == "MISSING"
    assert res_strict["violations"]

    # Present valid 48 kHz PCM WAV stem -> PASS
    wav_file = empty_stems / "dialogue_ar_iq.wav"
    wav_file.write_bytes(b"RIFF")
    res_ok = template_qc.audit_dubbing_stems(
        empty_stems,
        require_stems=True,
        probe_fn=lambda _p: ({}, None, {"codec_name": "pcm_s24le", "sample_rate": "48000"}),
    )
    assert res_ok["ok"] is True
    assert res_ok["status"] == "PASS"
    assert res_ok["checked_count"] == 1


# ---------------------------------------------------------------------------
# 3. Legacy Image.Resampling.BICUBIC & Root Test Config Cleanup
# ---------------------------------------------------------------------------

def test_shot_helpers_uses_pillow10_resampling_bicubic():
    src = (REPO_ROOT / "components" / "shot_helpers.py").read_text(encoding="utf-8")
    assert "Image.BICUBIC" not in src
    assert src.count("Image.Resampling.BICUBIC") == 3


def test_pyproject_pytest_only_collects_root_tests_and_no_deleted_shorts_import():
    pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert 'testpaths = ["tests"]' in pyproject
    assert "template/tests" not in pyproject

    wave9a = (REPO_ROOT / "tests" / "test_wave9a_architecture_tokens.py").read_text(encoding="utf-8")
    assert "shorts.cards" not in wave9a
    assert "shorts/scene.py" not in wave9a
