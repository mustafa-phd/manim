"""Wave 15F dedicated test suite:
- WCAG 2.2 SC 2.3.1 60fps anti-aliased & localized split-screen/quadrant flash screener
- Single-pass FFmpeg QC (ebur128 + silencedetect + optional frame extraction) & export probe gates
- Empirical HD 1280x720 preview glob audit, YouTube upload limits, split-date promises,
  production pacing helper inspection, native media_manifest resolution floor, and headless resilience
- Thumbnail generator binary-search _fit_arabic_font, font/asset caching, and missing-Pillow guard
- Legacy Image.Resampling.BICUBIC migration & pyproject.toml / deleted-Shorts test cleanup
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
TPL_SCRIPTS = REPO_ROOT / "template" / "scripts"
if str(TPL_SCRIPTS) not in sys.path:
    sys.path.append(str(TPL_SCRIPTS))

import qc as template_qc  # noqa: E402
from pipeline import qc_local, thumbnail_gen  # noqa: E402


# ---------------------------------------------------------------------------
# Helpers for synthetic RGB24 frames & minimal PNG headers (stdlib-only)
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


def _write_minimal_png_header(path: Path, width: int, height: int) -> None:
    """Write a valid PNG signature + IHDR chunk (sufficient for fast IHDR dimension auditing)."""
    sig = b"\x89PNG\r\n\x1a\n"
    ihdr_data = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    ihdr_chunk = struct.pack(">I", 13) + b"IHDR" + ihdr_data + b"\x00\x00\x00\x00"
    path.write_bytes(sig + ihdr_chunk)


# ---------------------------------------------------------------------------
# 1. WCAG 2.2 SC 2.3.1 Photosensitive Flash Screener (60fps + Localized Grid)
# ---------------------------------------------------------------------------

def test_flash_screener_defaults_to_60fps_and_never_downsamples():
    assert qc_local.DEFAULT_FLASH_SAMPLE_FPS == 60
    assert template_qc.DEFAULT_FLASH_SAMPLE_FPS == 60
    assert qc_local._resolve_flash_sample_fps(native_fps=60.0) == 60
    assert qc_local._resolve_flash_sample_fps(native_fps=120.0) == 120
    assert template_qc._resolve_flash_sample_fps(native_fps=60.0) == 60
    assert template_qc._resolve_flash_sample_fps(native_fps=120.0) == 120


@pytest.mark.parametrize("mod", [qc_local, template_qc])
def test_flash_screener_catches_10hz_and_30hz_strobes_at_60fps(mod):
    w, h = 16, 9
    dark = _solid_frame(w, h, (18, 0, 43))
    bright = _solid_frame(w, h, (255, 255, 255))

    # 10 Hz strobe @ 60fps: toggles every 3 frames (20 transitions / 10 flashes in 1s)
    frames_10hz = [dark if (i // 3) % 2 == 0 else bright for i in range(60)]
    res_10hz = mod.analyze_rgb_frames(frames_10hz, sample_fps=60, width=w, height=h)
    assert res_10hz["pass"] is False
    assert res_10hz["general_flash"]["pass"] is False
    assert res_10hz["general_flash"]["max_transitions_in_1s"] > 6

    # 30 Hz strobe @ 60fps: toggles every single frame (59 transitions in 1s; aliases at 12/30fps)
    frames_30hz = [dark if i % 2 == 0 else bright for i in range(60)]
    res_30hz = mod.analyze_rgb_frames(frames_30hz, sample_fps=60, width=w, height=h)
    assert res_30hz["pass"] is False
    assert res_30hz["general_flash"]["max_transitions_in_1s"] >= 50


@pytest.mark.parametrize("mod", [qc_local, template_qc])
def test_flash_screener_catches_split_screen_opposing_4hz_strobe(mod):
    """Left half flashes dark->bright while right half flashes bright->dark (zero net mean delta)."""
    w, h = 16, 9
    dark = (18, 0, 43)
    bright = (255, 255, 255)
    state_a = _split_screen_frame(w, h, dark, bright)
    state_b = _split_screen_frame(w, h, bright, dark)

    # 4 Hz strobe @ 60fps -> toggle every 7 frames (~8.5 transitions in 1s > 6 limit)
    frames = [state_a if (i // 7) % 2 == 0 else state_b for i in range(60)]
    res = mod.analyze_rgb_frames(frames, sample_fps=60, width=w, height=h)
    assert res["pass"] is False, f"Split-screen opposing 4Hz strobe must FAIL: {res}"
    assert res["general_flash"]["max_transitions_in_1s"] > 6


@pytest.mark.parametrize("mod", [qc_local, template_qc])
def test_flash_screener_catches_localized_quadrant_4hz_strobe_and_passes_static(mod):
    w, h = 16, 9
    dark = (18, 0, 43)
    bright = (255, 255, 255)
    q_dark = _quadrant_frame(w, h, dark, dark)
    q_bright = _quadrant_frame(w, h, bright, dark)

    frames_quad = [q_dark if (i // 7) % 2 == 0 else q_bright for i in range(60)]
    res_quad = mod.analyze_rgb_frames(frames_quad, sample_fps=60, width=w, height=h)
    assert res_quad["pass"] is False
    assert res_quad["localized_block_triggered"] is True

    # Static dark indigo frames must pass cleanly
    frames_safe = [q_dark for _ in range(60)]
    res_safe = mod.analyze_rgb_frames(frames_safe, sample_fps=60, width=w, height=h)
    assert res_safe["pass"] is True
    assert res_safe["max_transitions_in_1s"] == 0


def test_inspect_export_media_automatically_wires_flash_screening(monkeypatch, tmp_path: Path):
    dummy = tmp_path / "master.mp4"
    dummy.write_bytes(b"mock")
    payload = {
        "format": {"duration": "10.0", "bit_rate": "10000000"},
        "streams": [
            {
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
            },
            {
                "codec_type": "audio",
                "codec_name": "aac",
                "profile": "LC",
                "sample_rate": "48000",
                "duration": "10.0",
            },
        ],
    }
    captured_fps: list[int] = []

    def fake_flash(_p, sample_fps=60, **_kw):
        captured_fps.append(sample_fps)
        return {"pass": False, "max_transitions_in_1s": 10, "limit": 6, "at": 1.2, "sample_fps": sample_fps}

    monkeypatch.setattr(qc_local, "_probe_export_streams", lambda _p, timeout=30: payload)
    monkeypatch.setattr(
        qc_local,
        "_probe_export_keyframes",
        lambda _p, timeout=30: {"total_frames": 600, "keyframe_indices": [0, 120, 240], "max_gop_frames": 120},
    )
    monkeypatch.setattr(qc_local, "_inspect_export_container", lambda _p: {"fast_start": True, "edit_list": False})
    monkeypatch.setattr(
        qc_local,
        "_measure_export_loudness",
        lambda _p, timeout=120: {"lufs": -14.0, "lra": 4.0, "true_peak": -1.5},
    )
    monkeypatch.setattr(qc_local, "flash_screen", fake_flash)

    res = qc_local.inspect_export_media(dummy, profile="facebook-1080p60")
    assert captured_fps == [60]
    assert res["ok"] is False
    assert res["checks"]["flash_screen"]["ok"] is False
    assert any("flash_screen" in v for v in res["violations"])


# ---------------------------------------------------------------------------
# 2. Single-Pass FFmpeg QC, Export Encoding Probes & Missing Stems Status
# ---------------------------------------------------------------------------

def test_single_pass_ffmpeg_commands_combine_ebur128_silence_and_frames(tmp_path: Path):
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

    audio_cmd = qc_local.build_single_pass_audio_qc_cmd("master.mp4")
    assert "-vn" in audio_cmd
    af_idx = audio_cmd.index("-af")
    assert "silencedetect" in audio_cmd[af_idx + 1]
    assert "ebur128=peak=true" in audio_cmd[af_idx + 1]


def test_evaluate_export_media_rejects_non_aac_lc_profile():
    payload = {
        "format": {"duration": "10.0", "bit_rate": "10000000"},
        "streams": [
            {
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
            },
            {
                "codec_type": "audio",
                "codec_name": "aac",
                "profile": "HE-AAC",
                "sample_rate": "48000",
                "duration": "10.0",
            },
        ],
    }
    res = qc_local.evaluate_export_media(payload, profile="facebook-1080p60")
    assert res["ok"] is False
    assert res["checks"]["audio_stream"]["ok"] is False
    assert any("AAC-LC" in v for v in res["violations"])


def test_missing_dubbing_stems_never_produce_unqualified_pass():
    audit_default = qc_local.check_live_delivery_readiness(root_dir=REPO_ROOT, require_stems=False)
    stems_rec = audit_default["checks"]["stems_wav"]
    if stems_rec["checked_count"] == 0:
        assert stems_rec["status"] == "SKIPPED_MISSING"
        report_txt = qc_local.format_live_delivery_report(audit_default)
        assert "[SKIP] stems_wav" in report_txt
        assert "[PASS] stems_wav" not in report_txt

        audit_strict = qc_local.check_live_delivery_readiness(root_dir=REPO_ROOT, require_stems=True)
        assert audit_strict["ok"] is False
        assert audit_strict["checks"]["stems_wav"]["ok"] is False
        assert audit_strict["checks"]["stems_wav"]["status"] == "MISSING"


# ---------------------------------------------------------------------------
# 3. Shot-Preview HD 1280x720, YouTube Limits, Split-Date, Pacing, Manifest
# ---------------------------------------------------------------------------

def test_audit_shot_preview_dimensions_catches_non_1280x720(tmp_path: Path):
    ep_dir = tmp_path / "ep_demo"
    img_dir = ep_dir / "images"
    img_dir.mkdir(parents=True)
    _write_minimal_png_header(img_dir / "01_ok.png", 1280, 720)
    _write_minimal_png_header(img_dir / "02_ok.png", 1280, 720)

    res_ok = qc_local.audit_shot_preview_dimensions(episode_dir=ep_dir)
    assert res_ok["ok"] is True
    assert res_ok["checked_count"] == 2
    assert res_ok["non_hd_files"] == []

    _write_minimal_png_header(img_dir / "03_bad_1080p.png", 1920, 1080)
    res_bad = qc_local.audit_shot_preview_dimensions(episode_dir=ep_dir)
    assert res_bad["ok"] is False
    assert len(res_bad["non_hd_files"]) == 1
    assert res_bad["non_hd_files"][0]["file"] == "03_bad_1080p.png"


def test_validate_youtube_upload_limits_description_and_2mb_thumbnail():
    ok_errs = qc_local.validate_youtube_upload_limits(
        title="عنوان قصير",
        description="أ" * 4999,
        tags="العراق,اقتصاد",
        thumbnail_size_bytes=1_500_000,
    )
    assert ok_errs == []

    bad_errs = qc_local.validate_youtube_upload_limits(
        title="عنوان قصير",
        description="أ" * 5001,
        thumbnail_size_bytes=2 * 1024 * 1024 + 1,
    )
    assert any("5000" in e for e in bad_errs)
    assert any("2.00 MB" in e for e in bad_errs)


def test_find_premature_closing_promises_catches_split_arabic_calls_and_iraqi_phrases(tmp_path: Path):
    ep_dir = tmp_path / "videos" / "ep_test"
    ch_dir = ep_dir / "chapters"
    ch_dir.mkdir(parents=True)
    (ep_dir / "script-round36.txt").write_text(
        "المتابعة الأولى نص كانون الثاني الجاي، وتوصل لأواخر شباط ألفين وسبعة وعشرين.\n",
        encoding="utf-8",
    )
    (ch_dir / "shots14_tests.py").write_text(
        'def build():\n'
        '    a = rtl_row(big("كانون الثاني"),\n'
        '                bignum("2027"))\n'
        '    b = rtl_row(big("شباط"), bignum("2027"))\n',
        encoding="utf-8",
    )
    hits = qc_local._find_premature_closing_promises(tmp_path, episode_dir=ep_dir)
    assert any("نص كانون الثاني الجاي" in h for h in hits)
    assert any("شباط ألفين وسبعة وعشرين" in h for h in hits)
    assert any("كانون الثاني 2027" in h for h in hits)
    assert any("شباط 2027" in h for h in hits)


def test_retention_pacing_inspects_production_helpers_and_rejects_zero_waits(tmp_path: Path):
    # Zero waits -> must NOT award ok=True (20/20)
    empty_ep = tmp_path / "empty_ep"
    (empty_ep / "chapters").mkdir(parents=True)
    (empty_ep / "chapters" / "shots01_empty.py").write_text("x = 1\n", encoding="utf-8")
    res_zero = qc_local.check_retention_pacing(repo_root=tmp_path, episode_dir=empty_ep)
    assert res_zero["ok"] is False
    assert res_zero["waits_checked"] == 0

    # Production helpers (cine, show, kb_wait) -> counted and hold limits enforced
    good_ep = tmp_path / "good_ep"
    (good_ep / "chapters").mkdir(parents=True)
    (good_ep / "chapters" / "shots01_ok.py").write_text(
        "def run(scene, plate, head):\n"
        "    kb_wait(scene, plate, 's01.out')\n"
        "    show(scene, 'S09', plate, head, [])\n"
        "    cine(scene, plate, head, [], hold=1.5)\n",
        encoding="utf-8",
    )
    res_good = qc_local.check_retention_pacing(repo_root=tmp_path, episode_dir=good_ep)
    assert res_good["ok"] is True
    assert res_good["waits_checked"] == 3

    # Excessive hold in production helper -> fails
    bad_ep = tmp_path / "bad_ep"
    (bad_ep / "chapters").mkdir(parents=True)
    (bad_ep / "chapters" / "shots14_tests.py").write_text(
        "def run(scene, plate, head):\n"
        "    cine(scene, plate, head, [], hold=2.5)\n",
        encoding="utf-8",
    )
    res_bad = qc_local.check_retention_pacing(repo_root=tmp_path, episode_dir=bad_ep)
    assert res_bad["ok"] is False
    assert any("hold=2.50s" in v for v in res_bad["violations"])


def test_media_manifest_native_resolution_floor_catches_upscaled_low_res(tmp_path: Path):
    mpath = tmp_path / "media_manifest.json"
    mpath.write_text(
        '[{"path": "ch02_04/lowres.jpg", "width": 3840, "height": 2160, "source_width": 800, "source_height": 600}]',
        encoding="utf-8",
    )
    res = qc_local.check_media_manifest_native_resolution(manifest_path=mpath)
    assert res["ok"] is False
    assert any("800x600" in v for v in res["violations"])


def test_discover_pytest_command_falls_back_to_path(monkeypatch):
    monkeypatch.setattr(qc_local.importlib.util, "find_spec", lambda _name: None)
    monkeypatch.setattr(qc_local.shutil, "which", lambda _name: "/opt/pipx/bin/pytest")
    assert qc_local.discover_pytest_command() == ["/opt/pipx/bin/pytest"]


# ---------------------------------------------------------------------------
# 4. Thumbnail Generator Perf & Missing-Pillow Guard
# ---------------------------------------------------------------------------

def test_thumbnail_gen_missing_pillow_guard_raises_import_error(monkeypatch):
    monkeypatch.setattr(thumbnail_gen, "features", None)
    spec = thumbnail_gen.ThumbnailSpec()
    with pytest.raises(ImportError, match="Pillow"):
        spec.validate()


def test_thumbnail_gen_binary_search_fit_arabic_font_parity_and_log_probes(monkeypatch):
    calls: list[int] = []

    class FakeFont:
        def __init__(self, size: int):
            self.size = size

    class FakeDraw:
        def textbbox(self, _xy, text, font=None, **_kw):
            # Monotonic pixel width proportional to font.size
            width = int(font.size * len(text) * 0.72)
            return (0, 0, width, font.size)

    def fake_load(_path, size: int):
        calls.append(size)
        return FakeFont(size)

    monkeypatch.setattr(thumbnail_gen, "load_noto_kufi_font", fake_load)
    draw = FakeDraw()
    text = "تخلصك من الورق؟"
    start_size, min_size = 232, 96

    for max_width in (1800, 1450, 1100, 400):
        calls.clear()
        font, bbox = thumbnail_gen._fit_arabic_font(
            draw, text, Path("NotoKufiArabic-Bold.ttf"), start_size, min_size, max_width
        )
        # Compare against reference linear scan
        expected_size = min_size
        s = start_size
        while s >= min_size:
            w = int(s * len(text) * 0.72)
            if w <= max_width:
                expected_size = s
                break
            s -= 6
        assert font.size == expected_size
        assert (bbox[2] - bbox[0]) == int(expected_size * len(text) * 0.72)
        # Binary search over 23 candidates takes at most 6 probes (vs up to 23 linear probes)
        assert len(calls) <= 6, f"Expected O(log N) <= 6 probes, got {len(calls)}: {calls}"


def test_thumbnail_gen_preserves_pr121_owner_cover_contract():
    assert thumbnail_gen.HERO_RENDER_MODE == "modeg_indigo_identity"
    assert thumbnail_gen.EMBLEM_STYLE == "clean_white_square"
    assert thumbnail_gen.DARK_INDIGO == "#12002B"


# ---------------------------------------------------------------------------
# 5. Legacy Image.Resampling.BICUBIC & Root Test Config Cleanup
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
