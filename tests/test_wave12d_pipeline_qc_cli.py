"""Wave 12D regression tests: Multi-Episode CLI Decoupling, Single-Pass QC/Loudness (-vn),
BT.709/Audio Master, EN Captions Sync, and Template Deduplication."""
from __future__ import annotations

import ast
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from unittest import mock

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline import audio_master, build_video, localization_and_publish, qc_local  # noqa: E402


def _load_template_script(name: str):
    tpl_scripts = str(REPO_ROOT / "template" / "scripts")
    if tpl_scripts not in sys.path:
        sys.path.append(tpl_scripts)
    path = REPO_ROOT / "template" / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"_wave12d_tpl_{name}", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# 1. Multi-Episode CLI Decoupling & Watch Targets
# ---------------------------------------------------------------------------

def test_resolve_episode_dir_default_slug_and_custom_path(tmp_path: Path):
    default_dir = build_video.resolve_episode_dir(None, repo_root=tmp_path)
    assert default_dir == tmp_path / "videos" / "iraq-digital-govt"

    slug_dir = build_video.resolve_episode_dir("iraq-electricity", repo_root=tmp_path)
    assert slug_dir == tmp_path / "videos" / "iraq-electricity"

    custom = tmp_path / "custom_ep"
    custom.mkdir()
    assert build_video.resolve_episode_dir(str(custom), repo_root=tmp_path) == custom
    assert qc_local.resolve_episode_dir("iraq-electricity", repo_root=tmp_path) == slug_dir


def test_build_video_dry_run_supports_episode_flag(capsys):
    build_video.main(["--dry-run", "--episode", "iraq-electricity", "--preview"])
    out = json.loads(capsys.readouterr().out)
    assert out["dry_run"] is True
    assert out["episode"] == "iraq-electricity"
    assert out["episode_dir"].endswith("videos/iraq-electricity")
    assert out["mode"] == "preview"


def test_resolve_watch_targets_uses_modern_pipeline_and_episode_paths():
    targets = build_video.resolve_watch_targets(repo_root=REPO_ROOT)
    rel_strs = [t.relative_to(REPO_ROOT).as_posix() for t in targets]
    assert "pipeline/theme.py" in rel_strs
    assert "pipeline/arabic_text.py" in rel_strs
    assert "components" in rel_strs
    assert "theme.py" not in rel_strs
    assert "arabic_text.py" not in rel_strs
    assert any(s.startswith("videos/iraq-digital-govt/chapters/shots") for s in rel_strs)


def test_load_build_state_recovers_from_corrupt_json(tmp_path: Path):
    bad_state = tmp_path / "chapter_build_state.json"
    bad_state.write_text("{corrupt json", encoding="utf-8")
    assert build_video.load_build_state(bad_state) == {"chapters": {}}

    mixed_state = tmp_path / "mixed_state.json"
    mixed_state.write_text(
        json.dumps({"chapters": {"ch01:preview": {"status": "ok"}, "bad": "not-a-dict"}}),
        encoding="utf-8",
    )
    loaded = build_video.load_build_state(mixed_state)
    assert list(loaded["chapters"].keys()) == ["ch01:preview"]


# ---------------------------------------------------------------------------
# 2. Stat-Keyed AST Shot Discovery Cache (Avoids 14x Re-Parsing)
# ---------------------------------------------------------------------------

def test_discover_shot_classes_caches_ast_parses_across_chapters():
    build_video.clear_shot_ast_cache()
    parse_calls = 0
    orig_parse = ast.parse

    def _counting_parse(*args, **kwargs):
        nonlocal parse_calls
        parse_calls += 1
        return orig_parse(*args, **kwargs)

    with mock.patch("pipeline.build_video.ast.parse", side_effect=_counting_parse):
        by_name_1, by_file_1 = build_video.discover_shot_classes(repo_root=REPO_ROOT)
        first_pass_calls = parse_calls
        assert first_pass_calls >= 14
        for _ in range(13):
            by_name_n, by_file_n = build_video.discover_shot_classes(repo_root=REPO_ROOT)
            assert len(by_name_n) == len(by_name_1)
            assert len(by_file_n) == len(by_file_1)
        assert parse_calls == first_pass_calls


# ---------------------------------------------------------------------------
# 3. Single-Pass Video QC & Loudness -vn Flag Verification
# ---------------------------------------------------------------------------

def test_all_loudness_commands_include_vn_flag():
    tpl_qc = _load_template_script("qc")
    tpl_fin = _load_template_script("finalize")

    # template/scripts/qc.py::loudness
    captured = []
    fake_proc = mock.Mock(stderr="Summary:\n I: -14.0 LUFS\n LRA: 5.0 LU\n Peak: -1.5 dBFS\n")
    with mock.patch.object(tpl_qc, "run", side_effect=lambda cmd, **kw: (captured.append(cmd), fake_proc)[1]):
        res = tpl_qc.loudness("dummy.mp4")
    assert res["lufs"] == -14.0
    assert "-vn" in captured[-1]

    # template/scripts/finalize.py::measure
    captured.clear()
    with mock.patch.object(tpl_fin, "run", side_effect=lambda cmd, **kw: (captured.append(cmd), fake_proc)[1]):
        lufs_f, tp_f = tpl_fin.measure("dummy.wav")
    assert lufs_f == -14.0 and tp_f == -1.5
    assert "-vn" in captured[-1]

    fake_ln = mock.Mock(stderr='{\n"input_i": "-14.0", "input_tp": "-1.5", "input_lra": "5.0", "input_thresh": "-24.0", "target_offset": "0.0"\n}')

    # pipeline/audio_master.py::measure_loudness
    captured.clear()
    with mock.patch("pipeline.audio_master.subprocess.run", side_effect=lambda cmd, **kw: (captured.append(cmd), fake_ln)[1]):
        m = audio_master.measure_loudness("dummy.mp4")
    assert m["integrated_lufs"] == -14.0
    assert "-vn" in captured[-1]

    # pipeline/localization_and_publish.py::_measure_audio_loudness_ffmpeg
    captured.clear()
    fake_ok = mock.Mock(returncode=0, stderr=fake_ln.stderr)
    with mock.patch("pipeline.localization_and_publish.subprocess.run", side_effect=lambda cmd, **kw: (captured.append(cmd), fake_ok)[1]):
        lufs, tp, err = localization_and_publish._measure_audio_loudness_ffmpeg(Path("dummy.mp4"))
    assert err is None and lufs == -14.0 and tp == -1.5
    assert "-vn" in captured[-1]


def test_single_pass_video_inspection_runs_real_ffmpeg(tmp_path: Path):
    sample_mp4 = tmp_path / "sample_nonuniform.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=30:duration=1.0",
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=1.0",
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-ar", "48000", "-ac", "2",
            str(sample_mp4),
        ],
        check=True,
        timeout=30,
    )
    insp = qc_local.inspect_video_single_pass(
        sample_mp4,
        black_d=0.5,
        freeze_d=6.0,
        silence_d=2.0,
        total=1.0,
        has_audio=True,
        sample_fps=15,
        timeout=30,
    )
    assert insp["opening_frame_uniform"] is False
    assert insp["black"] == []
    assert insp["flash_screen"]["pass"] is True
    assert insp["flash_screen"]["frames_analyzed"] >= 10


# ---------------------------------------------------------------------------
# 4. BT.709 Matrix Conversion & Finalize Sidechain Padding
# ---------------------------------------------------------------------------

def test_build_concat_chapters_cmd_converts_untagged_bt601_to_bt709():
    cmd_untagged = audio_master.build_concat_chapters_cmd(
        ["ch01.mp4", "ch02.mp4"],
        "out.mkv",
        durations=[5.0, 5.0],
        mezzanine_codec="ffv1",
        input_color_space=None,
    )
    fc_idx = cmd_untagged.index("-filter_complex")
    fc_str = cmd_untagged[fc_idx + 1]
    assert "scale=in_color_matrix=bt601:in_range=tv,format=gbrp,scale=out_color_matrix=bt709:out_range=tv,format=yuv422p10le" in fc_str
    assert "[vout_bt709]" in cmd_untagged

    cmd_bt709 = audio_master.build_concat_chapters_cmd(
        ["ch01.mp4", "ch02.mp4"],
        "out.mkv",
        durations=[5.0, 5.0],
        mezzanine_codec="ffv1",
        input_color_space="bt709",
    )
    fc_bt709 = cmd_bt709[cmd_bt709.index("-filter_complex") + 1]
    assert "in_color_matrix=bt601" not in fc_bt709
    assert "[vout]" in cmd_bt709


def test_template_finalize_pads_voice_before_asplit_sidechain():
    tpl_fin = _load_template_script("finalize")
    cmd = tpl_fin.build_mix_cmd(
        voice="voice.wav",
        sounds=[],
        music="music.wav",
        music_db=-26.0,
        dur=20.0,
        wav="mix.wav",
    )
    fc = cmd[cmd.index("-filter_complex") + 1]
    assert "apad=whole_dur=20.0,atrim=0:20.0,asplit=2[v][vkey]" in fc


# ---------------------------------------------------------------------------
# 5. YouTube Upload Limits & Manim-Free PNG Indigo Dominance
# ---------------------------------------------------------------------------

def test_validate_youtube_upload_limits_enforces_studio_ceilings():
    ok_errs = qc_local.validate_youtube_upload_limits(
        title="عنوان تجريبي ضمن الحد",
        description="وصف تجريبي ضمن الحد الأقصى المسموح به.",
        tags="العراق,الحوكمة الرقمية,الذكاء الاصطناعي",
        chapters=[("00:00", 0, "المقدمة"), ("02:15", 135, "الخاتمة")],
    )
    assert ok_errs == []

    bad_errs = qc_local.validate_youtube_upload_limits(
        title="أ" * 71,
        description="ب" * 5001,
        tags="ج" * 501,
        chapters=[("00:10", 10, "هذا عنوان طويل جداً يتجاوز أربع كلمات")],
    )
    assert len(bad_errs) >= 4


def test_manim_free_rendered_png_indigo_dominance(tmp_path: Path):
    indigo_png = tmp_path / "indigo.png"
    Image.new("RGB", (320, 180), (18, 0, 43)).save(indigo_png)
    res_ok = qc_local.check_rendered_png_indigo_dominance(indigo_png)
    assert res_ok["ok"] is True
    assert res_ok["indigo_ratio"] == 1.0

    white_png = tmp_path / "white.png"
    Image.new("RGB", (320, 180), (255, 255, 255)).save(white_png)
    res_bad = qc_local.check_rendered_png_indigo_dominance(white_png)
    assert res_bad["ok"] is False
    assert res_bad["indigo_ratio"] == 0.0


# ---------------------------------------------------------------------------
# 6. Template Deduplication & Episode Scaffold Alignment
# ---------------------------------------------------------------------------

def test_template_helpers_deduplication_and_new_project_in_videos(tmp_path: Path):
    tpl_qc = _load_template_script("qc")
    tpl_fin = _load_template_script("finalize")
    tpl_new = _load_template_script("new_project")
    import _helpers as tpl_helpers  # noqa: E402

    assert tpl_qc._safe_ffmpeg_io_path is tpl_helpers.safe_ffmpeg_io_path
    assert tpl_fin._safe_ffmpeg_io_path is tpl_helpers.safe_ffmpeg_io_path
    assert "chapters" in tpl_new._EMPTY_WORK_DIRS

    dest = tpl_new.resolve_episode_dest("iraq-water", in_videos=True, repo_root=tmp_path)
    assert dest == (tmp_path / "videos" / "iraq-water").resolve()


# ---------------------------------------------------------------------------
# 7. English Captions Sync & Polished Wording
# ---------------------------------------------------------------------------

def test_en_captions_synced_with_ar_and_no_abbreviated_truncations():
    ar_srt = (REPO_ROOT / "videos" / "iraq-digital-govt" / "captions.ar.srt").read_text(encoding="utf-8")
    en_srt = (REPO_ROOT / "videos" / "iraq-digital-govt" / "captions.en.srt").read_text(encoding="utf-8")
    en_vtt = (REPO_ROOT / "videos" / "iraq-digital-govt" / "captions.en.vtt").read_text(encoding="utf-8")

    ar_cues = qc_local._parse_caption_cues(REPO_ROOT / "videos" / "iraq-digital-govt" / "captions.ar.srt")
    en_cues = qc_local._parse_caption_cues(REPO_ROOT / "videos" / "iraq-digital-govt" / "captions.en.srt")
    assert len(en_cues) == len(ar_cues) == 398
    assert "Gov." not in en_srt
    assert "Univ." not in en_srt
    assert "Iraq-\nbased" not in en_srt
    assert "revenue-\nfocused" not in en_srt
    assert en_vtt.startswith("WEBVTT")
    assert "Gov." not in en_vtt and "Univ." not in en_vtt
    assert len(ar_srt) > 0
