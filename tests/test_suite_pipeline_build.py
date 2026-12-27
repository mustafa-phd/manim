"""Consolidated Domain Suite 2: Pipeline, Build Cache, Audio/Export/MLA, Alignment & Template Perf.

Consolidates unique, valid behavioral assertions from:
- Wave 8C, 8E, 9C, 9H (pipeline CLI, audio stems, template parity)
- Wave 10B (chapter manifest projection, incremental hash invalidation, parallel build)
- Wave 11B & 15B (two-pass linear loudnorm, silent mezzanine, BT.709, closed 2s GOP, AAC priming trim, finalize_master containment)
- Wave 15E & 16D (episode scaffolder isolation, standalone YouTube Studio MLA CLI & real ffmpeg export)
- Wave 17A (zero pipeline->template imports, zero sys.path mutations, lazy import without manim, unified episode/shot/timeout helpers, canonical chapter parser, thin template wrappers)
- Wave 19C (template Newton-Raphson cubic_bezier parity & speedup, layout_lint _box() cache & effective_font_size, template finalize/qc delegation, Makefile lossless mezzanine routing, build preflight & error propagation)
- Wave 19E (Arabic token normalization, anchor_chapter_windows parity/edge-cases/speedup, headless safety)
"""
from __future__ import annotations

import ast
import importlib.util
import json
import os
import subprocess
import sys
import time
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
PIPELINE_DIR = REPO_ROOT / "pipeline"
TEMPLATE_DIR = REPO_ROOT / "template"
TEMPLATE_BRAND_THEME = TEMPLATE_DIR / "brand" / "theme.py"
TEMPLATE_SCRIPTS_DIR = TEMPLATE_DIR / "scripts"

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

FORBIDDEN_GOOGLE_AR = "\u063a\u0648\u063a\u0644"


def _load_module_from_path(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _flag_value(cmd: list[str], flag: str) -> str:
    idx = cmd.index(flag)
    return str(cmd[idx + 1])


def _write_sine_wav(
    path: Path,
    *,
    freq_hz: float = 330.0,
    duration_s: float = 2.0,
    sample_rate: int = 48000,
    channels: int = 2,
    amplitude: float = 0.25,
) -> Path:
    np = pytest.importorskip("numpy")
    path.parent.mkdir(parents=True, exist_ok=True)
    n = int(round(sample_rate * duration_s))
    t = np.arange(n, dtype=np.float64) / sample_rate
    mono = np.clip(np.rint(amplitude * np.sin(2.0 * np.pi * freq_hz * t) * 32767.0), -32767, 32767).astype("<i2")
    pcm = np.repeat(mono, channels) if channels > 1 else mono
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm.tobytes())
    return path


def _make_minimal_repo(tmp_path: Path) -> Path:
    from pipeline import build_video

    ep_chapters = tmp_path / "videos" / "iraq-digital-govt" / "chapters"
    ep_chapters.mkdir(parents=True, exist_ok=True)
    (tmp_path / "pipeline").mkdir(exist_ok=True)
    (tmp_path / "components").mkdir(exist_ok=True)
    (tmp_path / "assets").mkdir(exist_ok=True)
    (tmp_path / "build").mkdir(exist_ok=True)

    real_chapters = REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters"
    for shot_file in sorted(real_chapters.glob("shots*.py")):
        (ep_chapters / shot_file.name).write_text(shot_file.read_text(encoding="utf-8"), encoding="utf-8")
    for ch_num, anim_rel, _cls, _title in build_video.CHAPTERS:
        anim_p = tmp_path / anim_rel
        anim_p.parent.mkdir(parents=True, exist_ok=True)
        anim_p.write_text(f"# chapter {ch_num}\n", encoding="utf-8")

    (tmp_path / "assets" / "media_manifest.json").write_text(
        (REPO_ROOT / "assets" / "media_manifest.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    ep_cfg_src = REPO_ROOT / "videos" / "iraq-digital-govt" / "episode_config.py"
    if ep_cfg_src.is_file():
        (tmp_path / "videos" / "iraq-digital-govt" / "episode_config.py").write_text(
            ep_cfg_src.read_text(encoding="utf-8"), encoding="utf-8"
        )
    return tmp_path


# ---------------------------------------------------------------------------
# 1. Pipeline <-> Template Decoupling, Lazy Imports & Canonical Helpers
# ---------------------------------------------------------------------------

def test_zero_pipeline_to_template_imports_and_zero_sys_path_mutations():
    pipeline_files = sorted(p for p in PIPELINE_DIR.glob("*.py") if p.is_file())
    for path in pipeline_files:
        src = path.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith("template"), f"{path.name}:{node.lineno} imports {alias.name!r}"
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                assert not mod.startswith("template"), f"{path.name}:{node.lineno} imports from {mod!r}"
            elif isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        assert target.id != "TEMPLATE_SCRIPTS", f"{path.name}:{node.lineno} defines TEMPLATE_SCRIPTS"

    targets = [
        *(p for p in pipeline_files if p.name != "thumbnail_gen.py"),
        TEMPLATE_DIR / "arabic_text.py",
        TEMPLATE_DIR / "brand" / "theme.py",
        TEMPLATE_DIR / "brand" / "three_d.py",
        TEMPLATE_DIR / "src" / "video.py",
        TEMPLATE_SCRIPTS_DIR / "new_project.py",
        TEMPLATE_SCRIPTS_DIR / "finalize.py",
        TEMPLATE_SCRIPTS_DIR / "package_delivery.py",
        TEMPLATE_SCRIPTS_DIR / "captions.py",
        TEMPLATE_SCRIPTS_DIR / "align_sentences.py",
        TEMPLATE_SCRIPTS_DIR / "qc.py",
    ]
    mutating = {"insert", "append", "remove", "extend", "pop", "clear"}

    def _is_main_guard(node: ast.AST) -> bool:
        if not isinstance(node, ast.If):
            return False
        test_src = ast.unparse(node.test)
        return "__name__ == '__main__'" in test_src or '__name__ == "__main__"' in test_src

    def _walk_non_main(nodes: list[ast.AST]):
        for n in nodes:
            if _is_main_guard(n):
                continue
            yield n
            for child in ast.iter_child_nodes(n):
                if _is_main_guard(child):
                    continue
                yield from _walk_non_main([child])

    for path in targets:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in _walk_non_main(tree.body):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                val = node.func.value
                if (
                    node.func.attr in mutating
                    and isinstance(val, ast.Attribute)
                    and isinstance(val.value, ast.Name)
                    and val.value.id == "sys"
                    and val.attr == "path"
                ):
                    pytest.fail(f"{path.relative_to(REPO_ROOT)}:{node.lineno} mutates sys.path.{node.func.attr}() outside __main__")


def test_pipeline_lazy_import_never_eagerly_imports_manim():
    res = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import sys, pipeline, pipeline.episode, pipeline.shot_discovery, "
                "pipeline.captions, pipeline.finalize, pipeline.package_delivery, "
                "pipeline.qc_core, pipeline.qc_local, pipeline.align; "
                "assert 'manim' not in sys.modules, 'manim was eagerly imported'"
            ),
        ],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert res.returncode == 0, f"Lazy import check failed: {res.stderr}"


def test_unified_episode_resolver_shot_discovery_timeouts_and_chapter_parser():
    from pipeline import (
        audio_master,
        build_video,
        episode,
        finalize,
        media_selector,
        qc_local,
        shot_discovery,
    )
    from plan import sources_tool

    assert build_video.resolve_episode_dir is episode.resolve_episode_dir
    assert qc_local.resolve_episode_dir is episode.resolve_episode_dir
    assert media_selector.resolve_episode_dir is episode.resolve_episode_dir
    assert build_video.discover_shot_classes is shot_discovery.discover_shot_classes
    assert build_video.clear_shot_ast_cache is shot_discovery.clear_shot_ast_cache

    assert build_video.DEFAULT_FFPROBE_TIMEOUT == episode.DEFAULT_FFPROBE_TIMEOUT == 30
    assert build_video.DEFAULT_FFMPEG_TIMEOUT == episode.DEFAULT_FFMPEG_TIMEOUT == 600
    assert finalize.DEFAULT_FFPROBE_TIMEOUT == episode.DEFAULT_FFPROBE_TIMEOUT
    assert finalize.DEFAULT_FFMPEG_TIMEOUT == episode.DEFAULT_FFMPEG_TIMEOUT
    assert audio_master.DEFAULT_FFPROBE_TIMEOUT == episode.DEFAULT_FFPROBE_TIMEOUT
    assert qc_local.DEFAULT_FFPROBE_TIMEOUT == episode.DEFAULT_FFPROBE_TIMEOUT

    by_name, by_file = shot_discovery.discover_shot_classes(repo_root=REPO_ROOT)
    assert len(by_name) > 0 and len(by_file) > 0

    md = (
        "## فصول الفيديو (YouTube Chapters)\n"
        "- `00:00` البداية\n"
        "- `12:34` الفصل الأوسط\n"
        "- `1:05:10` الفصل الطويل\n"
        "### ملاحظات إضافية\n"
        "- `1:20:00` لا يجب قراءته\n"
        "---\n"
        "- `1:30:00` لا يجب قراءته أيضاً\n"
    )
    chapters = episode.parse_chapters_from_markdown(md)
    assert [c["timestamp"] for c in chapters] == ["00:00", "12:34", "1:05:10"]
    assert [c["start_seconds"] for c in chapters] == [0, 754, 3910]
    assert episode.parse_timestamp_seconds("1:05:10") == 3910
    assert [c["timestamp"] for c in sources_tool.extract_chapters_from_metadata(md)] == ["00:00", "12:34", "1:05:10"]


def test_thin_template_wrappers_and_scaffolder_protections(tmp_path: Path):
    from pipeline import episode, finalize

    assert "youtube-8k60" in finalize.EXPORT_PROFILES
    assert "facebook-1080p60" in finalize.EXPORT_PROFILES
    assert finalize.EXPORT_PROFILES["youtube-8k60"]["width"] == 7680
    assert finalize.EXPORT_PROFILES["youtube-8k60"]["height"] == 4320
    assert finalize.EXPORT_PROFILES["facebook-1080p60"]["width"] == 1920
    assert finalize.EXPORT_PROFILES["facebook-1080p60"]["height"] == 1080

    with pytest.raises(ValueError, match="escapes|traversal"):
        episode.scaffold_project("../escape_dir", base_dir=tmp_path)
    with pytest.raises(ValueError, match="template source directory"):
        episode.scaffold_project(TEMPLATE_DIR / "nested_illegal")

    dest = tmp_path / "ep_suite2"
    created = episode.scaffold_project(dest, name="ep_suite2", title="حلقة كوكل الرقمية")
    assert Path(created) == dest.resolve()
    assert (dest / "episode.toml").is_file()
    assert (dest / "Makefile").is_file()

    with pytest.raises(ValueError, match="كوكل"):
        episode.scaffold_project(tmp_path / "ep_bad_ar", title=f"خدمات {FORBIDDEN_GOOGLE_AR} السحابية")

    skill_text = (TEMPLATE_DIR / "SKILL.md").read_text(encoding="utf-8")
    assert "references/vertical.md" not in skill_text
    assert "vertical Shorts" not in skill_text


# ---------------------------------------------------------------------------
# 2. Build Cache, Chapter Manifest Projection & Incremental Hash Invalidation
# ---------------------------------------------------------------------------

def test_chapter_manifest_projection_and_incremental_invalidation(tmp_path: Path):
    from pipeline import build_video

    root = _make_minimal_repo(tmp_path)
    manifest_path = root / "assets" / "media_manifest.json"
    before = {n: build_video.compute_chapter_content_hash(n, repo_root=root) for n in range(1, 15)}

    # 1) Formatting-only change does not invalidate any chapter
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    reformatted = [dict(reversed(list(rec.items()))) for rec in data]
    manifest_path.write_text(json.dumps(reformatted, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    assert {n: build_video.compute_chapter_content_hash(n, repo_root=root) for n in range(1, 15)} == before

    # 2) Single-chapter shot edit invalidates only chapter 14
    edited = False
    for rec in data:
        if "S111ThreeTests" in (rec.get("shots") or []):
            rec["query"] = f"{rec.get('query', '')} [edited]"
            edited = True
            break
    assert edited
    manifest_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    after_ch14 = {n: build_video.compute_chapter_content_hash(n, repo_root=root) for n in range(1, 15)}
    assert [n for n in range(1, 15) if before[n] != after_ch14[n]] == [14]

    # 3) Shared shots04_money edit invalidates [4, 5]
    hit_money = False
    for rec in data:
        if "shots04_money" in (rec.get("shots") or []):
            rec["query"] = f"{rec.get('query', '')} [money-edit]"
            hit_money = True
            break
    assert hit_money
    manifest_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    after_money = {n: build_video.compute_chapter_content_hash(n, repo_root=root) for n in range(1, 15)}
    assert [n for n in range(1, 15) if after_ch14[n] != after_money[n]] == [4, 5]

    # 4) Shared realmedia record invalidates all 14 chapters
    hit_rm = False
    for rec in data:
        if rec.get("path") == "baghdad_clean.jpg" or "realmedia" in (rec.get("shots") or []):
            rec["scrim_opacity"] = 0.55
            hit_rm = True
            break
    assert hit_rm
    manifest_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    after_rm = {n: build_video.compute_chapter_content_hash(n, repo_root=root) for n in range(1, 15)}
    assert [n for n in range(1, 15) if after_money[n] != after_rm[n]] == list(range(1, 15))

    # 5) Alignment manifest single-chapter edit invalidates only that chapter
    align_path = root / "build" / "alignment-manifest.json"
    align_data = {
        "chapters": {f"ch{n:02d}": {f"cue_{n}": float(n)} for n in range(1, 15)},
        "chapter_timings": {f"ch{n:02d}": {"duration": 30.0 + n, "xfade_dur": 0.45} for n in range(1, 15)},
    }
    align_path.write_text(json.dumps(align_data, indent=2), encoding="utf-8")
    a0 = {n: build_video.compute_chapter_content_hash(n, repo_root=root) for n in range(1, 15)}
    align_data["chapters"]["ch14"]["cue_14"] = 99.5
    align_path.write_text(json.dumps(align_data, indent=2), encoding="utf-8")
    a1 = {n: build_video.compute_chapter_content_hash(n, repo_root=root) for n in range(1, 15)}
    assert [n for n in range(1, 15) if a0[n] != a1[n]] == [14]

    # 6) Editing episode_config.py invalidates chapter hashes
    ep_cfg = root / "videos" / "iraq-digital-govt" / "episode_config.py"
    if ep_cfg.is_file():
        before_cfg = build_video.compute_chapter_content_hash(1, repo_root=root)
        ep_cfg.write_text(ep_cfg.read_text(encoding="utf-8") + "\n# cache-bump\n", encoding="utf-8")
        after_cfg = build_video.compute_chapter_content_hash(1, repo_root=root)
        assert after_cfg != before_cfg


# ---------------------------------------------------------------------------
# 3. Audio Mastering, Two-Pass Loudnorm, BT.709, SFX & Standalone MLA CLI
# ---------------------------------------------------------------------------

def test_export_for_profile_two_pass_linear_loudnorm_and_silent_mezzanine(tmp_path: Path):
    from pipeline import audio_master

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

    assert res == out and len(recorded) == 2
    p1, p2 = recorded
    assert "-vn" in p1 and _flag_value(p1, "-f") == "null"
    assert "loudnorm=I=-14.0:TP=-1.0:LRA=11:print_format=json" in _flag_value(p1, "-af")
    assert "resampler=soxr" not in _flag_value(p1, "-af")

    p2_af = _flag_value(p2, "-af")
    assert "measured_I=-18.40" in p2_af and "offset=0.35:linear=true" in p2_af
    assert "atrim=start_sample=1024,asetpts=PTS-STARTPTS" in p2_af
    assert _flag_value(p2, "-colorspace") == "bt709"
    assert _flag_value(p2, "-color_primaries") == "bt709"
    assert _flag_value(p2, "-color_trc") == "bt709"
    assert _flag_value(p2, "-color_range") == "tv"
    assert _flag_value(p2, "-use_editlist") == "0"
    assert _flag_value(p2, "-movflags") == "+faststart+negative_cts_offsets"
    assert _flag_value(p2, "-g") == "120" and _flag_value(p2, "-keyint_min") == "120"
    assert _flag_value(p2, "-flags") == "+cgop-ildct-ilme"
    assert _flag_value(p2, "-profile:a") == "aac_low" and _flag_value(p2, "-ar") == "48000"

    # Silent mezzanine: 1 pass, -an, no loudnorm
    silent_cmds: list[list[str]] = []
    with (
        mock.patch.object(audio_master, "probe_video_color_space", return_value="bt709"),
        mock.patch.object(audio_master, "probe_video_field_order", return_value="progressive"),
        mock.patch.object(audio_master, "probe_has_audio_stream", return_value=False),
        mock.patch.object(audio_master.subprocess, "run", side_effect=lambda cmd, **kw: (silent_cmds.append([str(c) for c in cmd]), SimpleNamespace(returncode=0, stdout="", stderr=""))[1]),
    ):
        audio_master.export_for_profile(src, tmp_path / "silent.mp4", "facebook-1080p60", audio_path=None, timeout=60.0)
    assert len(silent_cmds) == 1
    assert "-an" in silent_cmds[0] and "-af" not in silent_cmds[0] and "-shortest" not in silent_cmds[0]

    assert set(audio_master.EXPORT_PROFILES.keys()) == {"youtube-8k60", "facebook-1080p60"}
    assert audio_master.FUTURE_VERTICAL_9X16_REFERENCE_SPEC["enabled_for_current_episode"] is False


def test_mla_standalone_cmd_and_real_ffmpeg_two_pass_export_cli(tmp_path: Path):
    from pipeline import audio_master

    dub = _write_sine_wav(tmp_path / "dub_en.wav", freq_hz=440.0, duration_s=2.0, amplitude=0.22)
    me = _write_sine_wav(tmp_path / "me_stem.wav", freq_hz=220.0, duration_s=2.0, amplitude=0.05)
    out_m4a = tmp_path / "mla_audio_en.m4a"

    p1_str = " ".join(audio_master.build_mla_standalone_export_cmd(dub, out_m4a, dub_lang="en", me_stem_path=me, pass1_only=True))
    assert "loudnorm=I=-14.0:TP=-1.0:LRA=11:print_format=json" in p1_str and "-f null -" in p1_str

    measured = {"input_i": "-18.2", "input_tp": "-3.5", "input_lra": "4.0", "input_thresh": "-28.4", "target_offset": "0.15"}
    p2_str = " ".join(audio_master.build_mla_standalone_export_cmd(dub, out_m4a, dub_lang="en", me_stem_path=me, measured_loudnorm=measured, pass1_only=False))
    assert "measured_I=-18.2" in p2_str and "linear=true" in p2_str
    assert "-c:a aac" in p2_str and "-profile:a aac_low" in p2_str and "-ar 48000" in p2_str and "language=eng" in p2_str

    with pytest.raises(ValueError, match="Invalid --dub-lang"):
        audio_master.build_mla_standalone_export_cmd(dub, out_m4a, dub_lang="bad lang!")

    # End-to-end real ffmpeg CLI execution + ffprobe verification
    proc = subprocess.run(
        [
            sys.executable, str(PIPELINE_DIR / "audio_master.py"),
            "--export-mla", "--dub-lang", "en",
            "--voice", str(dub), "--me-stem", str(me), "--out", str(out_m4a),
        ],
        capture_output=True, text=True, check=False, timeout=60,
    )
    assert proc.returncode == 0, f"MLA CLI failed: {proc.stderr}"
    payload = json.loads(proc.stdout)
    assert payload["iso_639_2"] == "eng" and payload["audio_profile"] == "aac_low"
    assert payload["sample_rate"] == 48000 and payload["two_pass_loudnorm"] is True
    assert out_m4a.is_file() and out_m4a.stat().st_size > 1024

    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", str(out_m4a)],
        capture_output=True, text=True, check=True, timeout=30,
    )
    st = json.loads(probe.stdout)["streams"][0]
    assert st["codec_name"] == "aac" and st["profile"].lower() == "lc"
    assert int(st["sample_rate"]) == 48000 and int(st["channels"]) == 2
    assert (st.get("tags") or {}).get("language") == "eng"

    # SFX synthesis smoke check
    sfx = audio_master.synthesize_sfx_wav("payoff_stinger", tmp_path / "payoff_stinger.wav")
    assert sfx.is_file() and sfx.stat().st_size > 1000


# ---------------------------------------------------------------------------
# 4. Arabic Alignment & Chapter Window Anchoring
# ---------------------------------------------------------------------------

def test_align_arabic_normalization_and_chapter_window_anchoring():
    from pipeline import align

    assert align.normalize_arabic_token("أهلاً،") == "اهلا"
    assert align.normalize_arabic_token("إدارة؛") == "اداره"
    assert align.normalize_arabic_token("آلية؟") == "اليه"
    assert align.normalize_arabic_token("إلى") == "الي"
    assert align.normalize_arabic_token("كوكل") == "كوكل"

    rows = [
        {"text": "العراق يطلق منصة عراق باس الرقمية اليوم", "start": 0.0, "end": 4.0},
        {"text": "الحوسبة السحابية مع كوكل كلاود توفر السرعة", "start": 4.2, "end": 8.5},
        {"text": "الاختبار الحقيقي هو تجربة المواطن اليومية", "start": 8.8, "end": 13.0},
    ]
    chapters = [
        {"key": "ch01", "anchor_phrase": "عراق باس الرقمية"},
        {"key": "ch02", "anchor_phrase": "كوكل كلاود"},
        {"key": "ch03", "anchor_phrase": "تجربة المواطن"},
    ]
    windows = align.anchor_chapter_windows(rows, chapters)
    assert len(windows) == 3
    assert windows[0]["start"] < windows[1]["start"] < windows[2]["start"]
    assert all(w["end"] > w["start"] for w in windows)


# ---------------------------------------------------------------------------
# 5. Template Performance Parity: Newton-Raphson cubic_bezier, layout_lint,
#    Canonical finalize/qc Delegation & Makefile Lossless Mezzanine Routing
# ---------------------------------------------------------------------------

def _reference_bisection_bezier(x1: float, y1: float, x2: float, y2: float):
    def bez(a, b, s):
        return 3 * a * s * (1 - s) ** 2 + 3 * b * s ** 2 * (1 - s) + s ** 3

    def rate(t):
        if t <= 0:
            return 0.0
        if t >= 1:
            return 1.0
        lo, hi = 0.0, 1.0
        for _ in range(40):
            mid = (lo + hi) / 2
            if bez(x1, x2, mid) < t:
                lo = mid
            else:
                hi = mid
        return bez(y1, y2, (lo + hi) / 2)

    return rate


@pytest.mark.parametrize(
    "curve",
    [
        (0.2, 0.0, 0.38, 0.9),
        (0.0, 0.0, 0.38, 0.9),
        (0.4, 0.14, 0.3, 1.0),
        (0.0, 0.0, 0.0, 1.0),
        (1.0, 0.0, 1.0, 1.0),
        (0.34, 1.56, 0.64, 1.0),
        (0.0, 0.0, 1.0, 1.0),
    ],
)
def test_cubic_bezier_newton_raphson_matches_bisection_within_1e6(curve: tuple[float, float, float, float]):
    theme_mod = _load_module_from_path("_suite2_theme", TEMPLATE_BRAND_THEME)
    fast = theme_mod.cubic_bezier(*curve)
    ref = _reference_bisection_bezier(*curve)

    assert fast(-0.5) == 0.0 and fast(0.0) == 0.0 and fast(1.0) == 1.0 and fast(1.5) == 1.0
    samples = [i / 200.0 for i in range(1, 200)] + [1e-5, 1e-4, 1.0 - 1e-4, 1.0 - 1e-5]
    max_err = max(abs(fast(t) - ref(t)) for t in samples)
    assert max_err <= 1e-6, f"Curve {curve} max error {max_err:.3e} > 1e-6"


def test_cubic_bezier_presets_and_speedup():
    theme_mod = _load_module_from_path("_suite2_theme_perf", TEMPLATE_BRAND_THEME)
    for preset in ("standard", "enter", "exit", "expressive", "expressive_enter", "emphasized"):
        fn = getattr(theme_mod.EASE, preset)
        assert fn(0.0) == 0.0 and fn(1.0) == 1.0 and 0.0 < fn(0.5) < 1.0

    curve = (0.2, 0.0, 0.38, 0.9)
    fast = theme_mod.cubic_bezier(*curve)
    ref = _reference_bisection_bezier(*curve)
    ts = [i / 500.0 for i in range(1, 500)]

    t0 = time.perf_counter()
    for _ in range(5):
        for t in ts:
            ref(t)
    ref_s = time.perf_counter() - t0

    t1 = time.perf_counter()
    for _ in range(5):
        for t in ts:
            fast(t)
    fast_s = time.perf_counter() - t1
    assert ref_s / max(fast_s, 1e-9) >= 5.0


class _StubMob:
    def __init__(self, *, width=1.0, height=0.5, cx=0.0, cy=0.0, fill_color="#FFFFFF", fill_opacity=1.0, font_size=None, _is_text=False, **extra):
        self.width, self.height, self.cx, self.cy = float(width), float(height), float(cx), float(cy)
        self._fill_color, self._fill_opacity = fill_color, float(fill_opacity)
        self.submobjects = []
        if font_size is not None:
            self.font_size = font_size
        self._is_text = _is_text
        for k, v in extra.items():
            setattr(self, k, v)

    def has_points(self):
        return self.width > 0 and self.height > 0

    def family_members_with_points(self):
        return [self] if self.has_points() else []

    def get_left(self):
        return (self.cx - self.width / 2.0, self.cy, 0.0)

    def get_right(self):
        return (self.cx + self.width / 2.0, self.cy, 0.0)

    def get_bottom(self):
        return (self.cx, self.cy - self.height / 2.0, 0.0)

    def get_top(self):
        return (self.cx, self.cy + self.height / 2.0, 0.0)

    def get_fill_color(self):
        return self._fill_color

    def get_fill_opacity(self):
        return self._fill_opacity


def test_layout_lint_box_caching_and_post_scale_effective_font_size(monkeypatch: pytest.MonkeyPatch):
    if str(TEMPLATE_SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(TEMPLATE_SCRIPTS_DIR))
    import layout_lint

    texts = [
        _StubMob(width=1.4, height=0.5, cx=-4.0 + (i % 5) * 2.0, cy=1.5 if i < 5 else -1.5, font_size=42, source_text=f"نص {i}", _is_text=True)
        for i in range(9)
    ]
    texts.append(_StubMob(width=1.4, height=0.5, cx=texts[0].cx + 0.1, cy=texts[0].cy, font_size=42, source_text="متداخل", _is_text=True))
    shapes = [_StubMob(width=2.2, height=1.0, cx=-4.0 + (i % 6) * 1.6, cy=1.5 if i < 6 else -1.5, fill_color="#241047", fill_opacity=0.95) for i in range(12)]
    scene = SimpleNamespace(time=2.5, mobjects=shapes + texts, camera=SimpleNamespace(background_color="#12002B"))

    orig_box = layout_lint._box
    calls = 0

    def _counting_box(m):
        nonlocal calls
        calls += 1
        return orig_box(m)

    monkeypatch.setattr(layout_lint, "_box", _counting_box)
    issues = layout_lint.lint_scene(scene, max_active=30)
    assert calls <= len(texts) + len(shapes)
    assert any(i["kind"] == "overlap" for i in issues)

    m_fit = _StubMob(font_size=52, _effective_font_size=30.0, _is_text=True, source_text="مضغوط")
    m_init_h = _StubMob(font_size=48, height=0.4, initial_height=0.8, _is_text=True, source_text="ارتفاع")
    m_orig_w = _StubMob(font_size=44, width=1.0, _orig_width=2.0, _is_text=True, source_text="عرض")
    assert layout_lint.effective_font_size(m_fit) == pytest.approx(30.0)
    assert layout_lint.effective_font_size(m_init_h) == pytest.approx(24.0)
    assert layout_lint.effective_font_size(m_orig_w) == pytest.approx(22.0)


@pytest.mark.parametrize("profile,expected_scale,expected_vbr,expected_maxrate", [
    ("youtube-8k60", "scale=7680:4320:flags=lanczos", "80M", "120M"),
    ("facebook-1080p60", "scale=1920:1080:flags=lanczos", "10M", "12M"),
])
def test_template_finalize_and_qc_delegate_and_never_scale_after_420(profile, expected_scale, expected_vbr, expected_maxrate):
    if str(TEMPLATE_SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(TEMPLATE_SCRIPTS_DIR))
    sys.modules.pop("finalize", None)
    sys.modules.pop("qc", None)
    import finalize as tpl_finalize
    import qc as tpl_qc
    from pipeline import finalize as canonical_finalize
    from pipeline import qc_core

    assert tpl_finalize is canonical_finalize
    assert tpl_qc is qc_core

    cmd = [
        str(c)
        for c in tpl_finalize.build_encode_cmd(
            "silent.mkv", "final.wav", f"out_{profile}.mp4",
            codec="h264", crf=14, preset="slow", vdur=10.0,
            video_info={"r_frame_rate": "60/1", "color_space": "bt709"},
            profile=profile,
        )
    ]
    parts = [p.strip() for p in _flag_value(cmd, "-vf").split(",") if p.strip()]
    assert max(i for i, p in enumerate(parts) if p.startswith("scale=")) < min(i for i, p in enumerate(parts) if p == "format=yuv420p")
    assert expected_scale in parts and parts[-1] == "format=yuv420p"
    assert _flag_value(cmd, "-g") == "120" and _flag_value(cmd, "-b:v") == expected_vbr and _flag_value(cmd, "-maxrate") == expected_maxrate


@pytest.mark.parametrize("target,expected_profile,expected_out", [
    ("youtube-8k60", "youtube-8k60", "videos/iraq-digital-govt/ministry_digital_economy_youtube_8k60.mp4"),
    ("facebook-1080p60", "facebook-1080p60", "videos/iraq-digital-govt/ministry_digital_economy_facebook_1080p60.mp4"),
])
def test_makefile_profile_targets_route_lossless_mezzanine(target, expected_profile, expected_out):
    env = {**os.environ, "PYTHONPATH": str(REPO_ROOT)}
    proc = subprocess.run(["make", "-s", target, "DRY_RUN=1"], cwd=str(REPO_ROOT), env=env, capture_output=True, text=True, timeout=30, check=False)
    assert proc.returncode == 0, proc.stderr
    plan = json.loads(proc.stdout)
    assert plan["profile"] == expected_profile
    assert plan["export_out"].endswith(expected_out)
    assert not plan["export_source"].endswith("_master.mp4")
    assert "_master_mezzanine." in plan["export_source"]
    assert plan.get("skip_lossy_finalize") is True

    proc_prores = subprocess.run(["make", "-s", "youtube-8k60", "DRY_RUN=1", "MEZZANINE_CODEC=prores"], cwd=str(REPO_ROOT), env=env, capture_output=True, text=True, timeout=30, check=False)
    assert proc_prores.returncode == 0
    assert json.loads(proc_prores.stdout)["export_source"].endswith("_master_mezzanine.mov")


# ---------------------------------------------------------------------------
# 6. Canonical HD clips/ Discovery, Export, Resume & Facade Shim Removal
# ---------------------------------------------------------------------------

def test_clip_discovery_export_resume_and_dry_run_makefile(tmp_path: Path, monkeypatch, capsys):
    Image = pytest.importorskip("PIL.Image")
    from pipeline import build_video

    assert build_video.clip_filename_for_shot("videos/iraq-digital-govt/chapters/shots01_opening.py", "S01Hook") == "ch01_S01Hook.png"
    assert build_video.clip_filename_for_shot("shots14_tests.py", "S117FinalQ") == "ch14_S117FinalQ.png"
    clips_dir = build_video.resolve_episode_clips_dir(repo_root=REPO_ROOT)
    assert clips_dir == REPO_ROOT / "videos" / "iraq-digital-govt" / "clips"
    assert build_video._is_repo_shot_images_path(clips_dir / "ch01_S01Hook.png") is True
    assert build_video._is_repo_shot_images_path(REPO_ROOT / "videos" / "iraq-digital-govt" / "Clips" / "ch01_S01Hook.png") is False

    all_targets = build_video.discover_episode_clip_targets(repo_root=REPO_ROOT)
    assert len(all_targets) == 140
    with pytest.raises(ValueError, match="Unknown shot class"):
        build_video.discover_episode_clip_targets(repo_root=REPO_ROOT, shots=["DoesNotExistScene999"])

    ep_root = tmp_path / "videos" / "demo-ep"
    (ep_root / "chapters").mkdir(parents=True)
    (ep_root / "chapters" / "shots01_intro.py").write_text(
        "class Scene: pass\nclass S01Alpha(Scene):\n    pass\nclass S02Beta(Scene):\n    pass\n",
        encoding="utf-8",
    )

    seen_cmds: list[list[str]] = []

    def _fake_run(cmd, cwd=None, env=None, check=True, timeout=None):
        seen_cmds.append(list(cmd))
        media_dir = Path(cmd[cmd.index("--media_dir") + 1])
        src_idx = cmd.index("--media_dir") + 2
        scene_names = cmd[src_idx + 1 :]
        for scene_name in scene_names:
            size = (1280, 720) if scene_name == "S01Alpha" else (1920, 1080)
            out = media_dir / "images" / "shots01_intro" / f"{scene_name}_ManimCE_v0.22.1.png"
            out.parent.mkdir(parents=True, exist_ok=True)
            Image.new("RGB", size, (18, 0, 43)).save(out, format="PNG")
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.delenv("MANIM_PLATE_RESOLUTION", raising=False)
    monkeypatch.setattr(build_video.subprocess, "run", _fake_run)
    res1 = build_video.export_episode_clips(episode="demo-ep", repo_root=tmp_path, workers=2, resume=False)
    assert res1["exported"] == ["S01Alpha", "S02Beta"]
    # Batched by chapter file: 2 scenes in 1 chapter file -> 1 Manim subprocess invocation.
    assert len(seen_cmds) == 1
    assert seen_cmds[0][-2:] == ["S01Alpha", "S02Beta"]
    for fname in ("ch01_S01Alpha.png", "ch01_S02Beta.png"):
        with Image.open(ep_root / "clips" / fname) as im:
            assert im.size == (1280, 720)

    seen_cmds.clear()
    res2 = build_video.export_episode_clips(episode="demo-ep", repo_root=tmp_path, workers=1, resume=True)
    assert res2["exported"] == [] and res2["skipped"] == ["S01Alpha", "S02Beta"] and seen_cmds == []

    build_video.main(["--export-clips", "--chapter", "1", "--dry-run"])
    plan = json.loads(capsys.readouterr().out)
    assert plan["export_clips"] is True and plan["clips_resolution"] == "1280x720"
    assert plan["clips_dir"].endswith("videos/iraq-digital-govt/clips")

    mk = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
    assert "CLIPS_DIR            ?= $(EPISODE_DIR)/clips" in mk and "/Clips" not in mk
    assert "export-clips:" in mk and "audit-clips:" in mk
    assert "setup:" in mk and 'pip install -e ".[dev,arabic]"' in mk and "$(MAKE) preflight" in mk


def test_removed_pipeline_passthrough_shims_and_load_episode_facts():
    from pipeline import episode

    for removed in ("episode_facts.py", "arabic_text.py", "theme.py", "align_sentences.py"):
        assert not (PIPELINE_DIR / removed).exists(), f"Redundant shim still exists: pipeline/{removed}"

    facts = episode.load_episode_facts()
    assert facts is not None
    assert hasattr(facts, "ECOMMERCE_SALES_AR") and hasattr(facts, "find_stale_figures")


def test_wave22d_decoupled_episode_data_and_dynamic_fallbacks():
    from components import realmedia, shot_helpers
    from pipeline import episode

    # Episode-agnostic fallback for new/nonexistent episodes
    assert episode.load_episode_translations("nonexistent-demo-ep") == ()
    assert episode.load_episode_portrait_registry("nonexistent-demo-ep") == {}
    assert realmedia.load_portrait_registry("nonexistent-demo-ep") == {}

    # Default episode loads translations and portrait registry dynamically
    assert len(episode.load_episode_translations()) >= 390
    reg = realmedia.load_portrait_registry()
    assert "darraji" in reg and reg["darraji"] == "محمد صاحب الدراجي.png"

    # components/realmedia.py has no hardcoded Iraqi official portrait entries
    realmedia_src = (REPO_ROOT / "components" / "realmedia.py").read_text(encoding="utf-8")
    assert "محمد صاحب الدراجي.png" not in realmedia_src
    assert "علي الزيدي.png" not in realmedia_src

    # components/shot_helpers.py has no iraq-digital-govt plate singletons or episode helpers
    for sym in ("CH02_PLATES", "CH05_PLATES", "CH11_PLATES", "ch08_plate", "iraq_map_mob", "decree_chip"):
        assert not hasattr(shot_helpers, sym), f"Episode-specific symbol {sym!r} leaked in components/shot_helpers.py"

    # template/scripts/align_sentences.py delegates directly to pipeline.align
    tpl_align = (TEMPLATE_SCRIPTS_DIR / "align_sentences.py").read_text(encoding="utf-8")
    assert "from pipeline import align as _impl" in tpl_align
    assert "align_sentences" not in tpl_align.split('"""')[2]


# ---------------------------------------------------------------------------
# 7. Wave 24A: Gemini TTS, Mezzanine BT.709, Finalize Profiles, Short Clips,
#    Audio Stem Summation (<= -20 dB) & Explicit soxr Handling
# ---------------------------------------------------------------------------

def test_wave24a_mezzanine_single_chapter_honors_codec_and_bt709(tmp_path: Path):
    from pipeline import audio_master

    src = tmp_path / "ch01.mp4"
    out_mkv = tmp_path / "mezzanine.mkv"
    out_mov = tmp_path / "mezzanine.mov"

    cmd_ffv1 = [
        str(c)
        for c in audio_master.build_concat_chapters_cmd(
            [src], out_mkv, mezzanine_codec="ffv1", input_color_space="bt601"
        )
    ]
    assert "-c" not in cmd_ffv1 or "copy" not in cmd_ffv1
    assert _flag_value(cmd_ffv1, "-c:v") == "ffv1"
    assert _flag_value(cmd_ffv1, "-pix_fmt") == "yuv422p10le"
    assert _flag_value(cmd_ffv1, "-colorspace") == "bt709"
    assert _flag_value(cmd_ffv1, "-color_primaries") == "bt709"
    assert _flag_value(cmd_ffv1, "-color_trc") == "bt709"
    assert _flag_value(cmd_ffv1, "-color_range") == "tv"
    assert "out_color_matrix=bt709" in _flag_value(cmd_ffv1, "-vf")

    cmd_prores = [
        str(c)
        for c in audio_master.build_concat_chapters_cmd(
            [src], out_mov, mezzanine_codec="prores", input_color_space="bt709"
        )
    ]
    assert _flag_value(cmd_prores, "-c:v") == "prores_ks"
    assert _flag_value(cmd_prores, "-colorspace") == "bt709"


def test_wave24a_finalize_shared_profiles_chroma_order_progressive_and_2pass(tmp_path: Path):
    from pipeline import audio_master, finalize, qc_core

    # Shared canonical export profile table (no duplication)
    assert finalize.EXPORT_PROFILES is audio_master.EXPORT_PROFILES

    # Unified vertical profile naming across audio_master, finalize, and qc_core
    for alias in ("vertical-1080p30", "vertical-9x16-30fps", "vertical-9x16"):
        assert audio_master.get_export_profile(alias, enable_vertical_profile=True)["name"] == "vertical-1080p30"
        assert qc_core.EXPORT_PROFILES_QC[alias]["name"] == "vertical-1080p30"

    for cspace in ("bt709", "bt601"):
        for profile in ("youtube-8k60", "facebook-1080p60"):
            cmd = [
                str(c)
                for c in finalize.build_encode_cmd(
                    "silent.mkv", "final.wav", f"out_{profile}.mp4",
                    codec="h264", crf=14, preset="slow", vdur=10.0,
                    video_info={"r_frame_rate": "60/1", "color_space": cspace},
                    profile=profile,
                )
            ]
            parts = [p.strip() for p in _flag_value(cmd, "-vf").split(",") if p.strip()]
            scale_indices = [i for i, p in enumerate(parts) if p.startswith("scale=")]
            yuv420_indices = [i for i, p in enumerate(parts) if p == "format=yuv420p"]
            assert scale_indices and yuv420_indices
            assert max(scale_indices) < min(yuv420_indices), f"4:2:0 before scale for {profile}/{cspace}: {parts}"
            assert "field_mode=prog" in _flag_value(cmd, "-vf")
            assert _flag_value(cmd, "-tune") == "animation"
            x264p = _flag_value(cmd, "-x264-params")
            assert "aq-mode=2" in x264p and "deblock=1,1" in x264p
            assert _flag_value(cmd, "-colorspace") == "bt709"

    # 2-pass VBR command generation
    passlog = tmp_path / "x264_pass"
    p1 = [
        str(c)
        for c in finalize.build_encode_cmd(
            "silent.mkv", "final.wav", "out_8k.mp4",
            codec="h264", crf=14, preset="slow", vdur=10.0,
            video_info={"r_frame_rate": "60/1", "color_space": "bt709"},
            profile="youtube-8k60", pass_num=1, passlogfile=passlog,
        )
    ]
    p2 = [
        str(c)
        for c in finalize.build_encode_cmd(
            "silent.mkv", "final.wav", "out_8k.mp4",
            codec="h264", crf=14, preset="slow", vdur=10.0,
            video_info={"r_frame_rate": "60/1", "color_space": "bt709"},
            profile="youtube-8k60", pass_num=2, passlogfile=passlog,
        )
    ]
    assert _flag_value(p1, "-pass") == "1" and "-an" in p1
    assert _flag_value(p2, "-pass") == "2" and _flag_value(p2, "-passlogfile") == str(passlog)

    # build_finalize_cmd wires voice_pcm, tts_mastering, and profile
    fcmd = audio_master.build_finalize_cmd(
        "v.mkv", "voice.pcm", "out.mp4",
        voice_pcm=True, tts_mastering=True, profile="youtube-8k60",
        auto_discover_timeline=False,
    )
    assert "--voice-pcm" in fcmd and "--tts-mastering" in fcmd and _flag_value(fcmd, "--profile") == "youtube-8k60"


def test_wave24a_soxr_explicit_handling_and_combined_stem_summation(tmp_path: Path):
    from pipeline import audio_master, finalize

    # Explicit soxr failure when libsoxr is unavailable (no silent degraded fallback)
    for mod in (audio_master, finalize):
        with mock.patch.object(mod, "ffmpeg_supports_soxr", return_value=False):
            with pytest.raises(RuntimeError, match="libsoxr"):
                mod._resample_48k_filter(use_soxr=True)
            with pytest.raises(RuntimeError, match="libsoxr"):
                mod._resample_48k_filter(require_soxr=True)
            with pytest.warns(RuntimeWarning, match="libsoxr"):
                fb = mod._resample_48k_filter(use_soxr=None)
            assert "filter_size=256" in fb
            assert "filter_size=256" in mod._resample_48k_filter(use_soxr=False)

    # Combined music + SFX background bus enforces <= -20 dB headroom (not summing to -17 dB)
    voice = _write_sine_wav(tmp_path / "voice.wav", freq_hz=440.0, duration_s=1.0, amplitude=0.5)
    music = _write_sine_wav(tmp_path / "music.wav", freq_hz=220.0, duration_s=1.0, amplitude=0.9)
    sfx = _write_sine_wav(tmp_path / "sfx.wav", freq_hz=880.0, duration_s=1.0, amplitude=0.9)

    dyn_cmd = audio_master.build_dynamic_ducked_mix_cmd(
        voice, tmp_path / "mix.wav",
        duration=1.0, music_path=music,
        sounds=[{"t": 0.0, "file": sfx, "gain_db": -20.0}],
        music_db=-20.0,
    )
    fc = _flag_value(dyn_cmd, "-filter_complex")
    assert "volume=-23.50dB" in fc
    assert "alimiter=limit=0.1000" in fc and "[bg]" in fc

    # Real FFmpeg dubbing stems test: combined music (-20 dB) + SFX (-20 dB) M&E stem <= -20 dBFS
    stems_dir = tmp_path / "stems"
    res = audio_master.export_dubbing_stems(
        voice, stems_dir,
        sounds=[{"t": 0.0, "file": sfx, "gain_db": -20.0}],
        music_path=music, music_db=-20.0, duration=1.0,
    )
    me_wav = Path(res["stems"]["me_stem_48khz"])
    assert me_wav.is_file()
    vol_proc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(me_wav), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True, check=True, timeout=30,
    )
    import re
    m_max = re.search(r"max_volume:\s*(-?[\d.]+)\s*dB", vol_proc.stderr)
    m_mean = re.search(r"mean_volume:\s*(-?[\d.]+)\s*dB", vol_proc.stderr)
    assert m_max and m_mean
    assert float(m_max.group(1)) <= -19.8, f"Combined M&E peak exceeded -20 dB: {m_max.group(1)} dB"
    assert float(m_mean.group(1)) <= -20.0, f"Combined M&E RMS exceeded -20 dB: {m_mean.group(1)} dB"


def test_wave24a_real_ffmpeg_gemini_tts_and_short_clip_guards(tmp_path: Path):
    import math
    from pipeline import audio_master, finalize

    # 1) Gemini 3.8 Flash TTS raw 24 kHz 16-bit mono PCM -> master_gemini_tts_wav AAC-LC 48 kHz
    sr_in = 24000
    n_samples = int(sr_in * 1.5)
    pcm_bytes = b"".join(
        int(round(0.25 * 32767 * math.sin(2.0 * math.pi * 440.0 * i / sr_in))).to_bytes(2, "little", signed=True)
        for i in range(n_samples)
    )
    raw_pcm = tmp_path / "gemini_raw.pcm"
    raw_pcm.write_bytes(pcm_bytes)
    out_m4a = tmp_path / "gemini_mastered.m4a"
    tts_res = audio_master.master_gemini_tts_wav(
        raw_pcm, out_m4a, profile_name="facebook-1080p60", output_format="aac", timeout=60.0,
    )
    assert tts_res["codec"] == "aac" and tts_res["audio_profile"] == "aac_low"
    assert tts_res["sample_rate"] == 48000 and tts_res["used_soxr"] is True
    loud = audio_master.measure_loudness(out_m4a, standard="youtube", tolerance_lu=1.5)
    assert -15.5 <= float(loud["integrated_lufs"]) <= -12.5
    assert float(loud["true_peak_dbtp"]) <= -0.9

    # 2) Short clip (< 21.3 ms) export_for_profile with video_duration omitted must NOT hang
    short_vid = tmp_path / "tiny_15ms.mp4"
    short_aud = _write_sine_wav(tmp_path / "tiny_15ms.wav", freq_hz=440.0, duration_s=0.015, amplitude=0.2)
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-v", "error", "-y",
            "-f", "lavfi", "-i", "color=c=0x12002B:s=320x180:d=0.02:r=60",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast",
            str(short_vid),
        ],
        check=True, timeout=30,
    )
    short_out = tmp_path / "tiny_out.mp4"
    audio_master.export_for_profile(
        short_vid, short_out, "facebook-1080p60",
        audio_path=short_aud, preset="ultrafast", timeout=60.0,
    )
    assert short_out.is_file() and short_out.stat().st_size > 500

    # 3) Short audio (< 0.4 s) targets -14.0 LUFS instead of drifting to -19.6 LUFS
    short_025 = _write_sine_wav(tmp_path / "short_250ms.wav", freq_hz=440.0, duration_s=0.25, amplitude=0.08)
    norm_025 = tmp_path / "norm_250ms.wav"
    finalize.normalise(short_025, norm_025, -14.0, -1.0)
    chk_p = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-y", "-i", str(norm_025),
            "-af", "apad=whole_dur=0.45,loudnorm=I=-14.0:TP=-1.0:LRA=11:print_format=json",
            "-f", "null", "-",
        ],
        capture_output=True, text=True, check=True, timeout=30,
    )
    stats = audio_master._parse_loudnorm_json(chk_p.stderr)
    assert stats is not None
    assert -15.0 <= float(stats["input_i"]) <= -13.0, f"Short audio drifted: {stats['input_i']} LUFS"
    assert float(stats["input_tp"]) <= -1.0


# ---------------------------------------------------------------------------
# 8. Wave 24B: PYTHONPATH-Free CLIs, Packaging Safeguards & Scaffolder
# ---------------------------------------------------------------------------

def test_wave24b_cli_bootstrap_packaging_and_scaffolder(tmp_path: Path):
    from pipeline import build_video, package_delivery
    from template.scripts import new_project

    # 1. Direct CLI execution works with NO PYTHONPATH set
    clean_env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    for script_rel in (
        "pipeline/build_video.py",
        "pipeline/captions.py",
        "pipeline/localization_and_publish.py",
        "pipeline/package_delivery.py",
    ):
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / script_rel), "--help"],
            cwd=str(REPO_ROOT),
            env=clean_env,
            capture_output=True,
            text=True,
            timeout=20,
        )
        assert proc.returncode == 0, f"{script_rel} --help failed without PYTHONPATH: {proc.stderr}"

    # 2. discover_default_package_files prefers < 2 MB youtube_upload.jpg over > 2 MB PNGs
    pkg_files = build_video.discover_default_package_files(repo_root=REPO_ROOT)
    pkg_names = {p.name for p in pkg_files}
    assert "youtube_upload.jpg" in pkg_names
    assert "youtube_4k.png" not in pkg_names
    assert "facebook_1080p.png" in pkg_names

    # 3. package_delivery.py fails non-zero without video masters unless --allow-missing-masters
    caption_stub = tmp_path / "captions.ar.srt"
    caption_stub.write_text("1\n00:00:00,000 --> 00:00:02,000\n\u200fمرحباً\n", encoding="utf-8")
    out_strict = tmp_path / "pkg_strict"
    with pytest.raises(SystemExit) as exc_missing:
        package_delivery.main(["--out", str(out_strict), "--files", str(caption_stub)])
    assert "video master" in str(exc_missing.value).lower()
    assert not out_strict.exists()

    out_allowed = tmp_path / "pkg_allowed"
    package_delivery.main(["--out", str(out_allowed), "--files", str(caption_stub), "--allow-missing-masters"])
    assert (out_allowed / "manifest.json").is_file()

    # 4. new_project.py scaffolder generates anim01_intro.py discovered by discover_episode_chapters()
    dest = new_project.scaffold_project(
        "ep99-wave24b",
        title="اختبار القالب الجديد",
        in_videos=True,
        repo_root=tmp_path,
        template_root=TEMPLATE_DIR,
    )
    assert (dest / "chapters" / "anim01_intro.py").is_file()
    chapters = build_video.discover_episode_chapters(dest, repo_root=tmp_path)
    assert len(chapters) == 1
    assert chapters[0][0] == 1 and chapters[0][2] == "Chapter01"


