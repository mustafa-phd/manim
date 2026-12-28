"""Consolidated Domain Suite: Pipeline Build, Audio/Finalize, Captions, SEO & Delivery."""
from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from components import cues  # noqa: E402
from pipeline import audio_master, build_video, episode, qc_local, shot_discovery  # noqa: E402
from pipeline import localization_and_publish as lap  # noqa: E402

EPISODE_DIR = REPO_ROOT / "videos" / "iraq-digital-govt"
CAPTIONS_DIR = EPISODE_DIR / "captions"
PLAN_DIR = REPO_ROOT / "plan"
FORBIDDEN_GOOGLE_AR = "\u063a\u0648\u063a\u0644"
TRACKING_PARAMS = frozenset({"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "fbclid", "gclid", "si"})


# ---------------------------------------------------------------------------
# 1. Pipeline Architecture, Lazy Imports & Episode Discovery
# ---------------------------------------------------------------------------

def test_zero_pipeline_to_template_imports_and_lazy_manim():
    for py_file in (REPO_ROOT / "pipeline").glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("template"):
                pytest.fail(f"Upward/template import in {py_file}: {node.module}")
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith("template"), f"Template import in {py_file}"

    code = (
        "import sys; import pipeline.build_video, pipeline.audio_master, pipeline.qc_local; "
        "assert 'manim' not in sys.modules"
    )
    res = subprocess.run([sys.executable, "-c", code], cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, res.stderr

    # Every declared pipeline._SUBMODULES entry imports cleanly and dead realmedia is removed
    import pipeline as pipeline_pkg

    assert "realmedia" not in pipeline_pkg._SUBMODULES
    assert "realmedia" not in pipeline_pkg.__all__
    assert "realmedia" not in dir(pipeline_pkg)
    for mod_name in sorted(pipeline_pkg._SUBMODULES):
        mod = getattr(pipeline_pkg, mod_name)
        assert mod is not None, f"pipeline.{mod_name} failed to import"

    # resolve_watch_targets watches live components/tokens.py & components/arabic.py (not deleted pipeline/* files)
    watch_targets = build_video.resolve_watch_targets(repo_root=REPO_ROOT)
    assert (REPO_ROOT / "components" / "tokens.py") in watch_targets
    assert (REPO_ROOT / "components" / "arabic.py") in watch_targets
    assert (REPO_ROOT / "pipeline" / "theme.py") not in watch_targets
    assert (REPO_ROOT / "pipeline" / "arabic_text.py") not in watch_targets


def test_episode_resolver_facts_and_shot_discovery(tmp_path: Path):
    ep_dir = episode.resolve_episode_dir(repo_root=REPO_ROOT)
    assert ep_dir == EPISODE_DIR
    facts = episode.load_episode_facts()
    assert facts.ECOMMERCE_SALES_AR and facts.PROFIT_TAX_RANGE_AR
    assert facts.find_stale_figures("5.6 مليار") == []

    # Strict videos/ containment: reject .. traversal, external absolute paths, and symlink escapes
    fake_repo = tmp_path / "repo"
    (fake_repo / "videos" / "valid-ep").mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "episode_config.py").write_text("X = 1\n", encoding="utf-8")
    (fake_repo / "videos" / "escape-ep").symlink_to(outside)
    (fake_repo / "videos" / "valid-ep" / "episode_config.py").symlink_to(outside / "episode_config.py")

    assert episode.resolve_episode_dir("valid-ep", repo_root=fake_repo) == (fake_repo / "videos" / "valid-ep").resolve()
    for bad in ("../outside", "videos/../../outside", str(outside), "escape-ep", "videos/", str(fake_repo / "videos")):
        with pytest.raises(ValueError):
            episode.resolve_episode_dir(bad, repo_root=fake_repo)
    with pytest.raises(ValueError):
        episode.load_episode_config("escape-ep", repo_root=fake_repo)
    with pytest.raises(ValueError):
        episode.load_episode_config("valid-ep", repo_root=fake_repo)

    scenes, _dupes = shot_discovery.discover_shot_classes(repo_root=REPO_ROOT)
    assert len(scenes) == 140, f"Expected 140 shot scenes, got {len(scenes)}"

    from pipeline import build_video
    assert build_video._plate_resolution_for_mode("draft") == "480p"
    assert build_video._plate_resolution_for_mode("preview") == "720p"
    assert build_video._plate_resolution_for_mode("master") == "8k"
    assert build_video._plate_resolution_for_mode("8k") == "8k"
    assert len(build_video.discover_episode_chapters(repo_root=REPO_ROOT)) == 14


# ---------------------------------------------------------------------------
# 2. Audio Mastering, Finalize Profiles & Word-Cue Alignment
# ---------------------------------------------------------------------------

def test_audio_master_and_finalize_profiles_bt709_and_float32(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    bt709 = audio_master._bt709_conversion_filter("rgb24", "unknown")
    assert "bt709" in bt709

    for profile in ("youtube-8k60", "facebook-1080p60"):
        assert profile in audio_master.EXPORT_PROFILES

    cmd = audio_master.build_mix_cmd("audio/voice.wav", [], None, -26.0, 5.0, "mix.wav")
    assert "pcm_f32le" in cmd

    # Guard ffprobe/ffmpeg media paths against leading '-' option injection
    for fn in (
        audio_master.probe_media_duration,
        audio_master.probe_video_color_space,
        audio_master.probe_audio_stream,
        audio_master.probe_video_field_order,
        audio_master.probe_has_audio_stream,
        audio_master.measure_loudness,
    ):
        with pytest.raises(ValueError, match="option injection"):
            fn("-evil.mp4")

    # export_for_profile with tts_mastering=True must run 2 loudnorm passes total (not 4)
    vid = tmp_path / "in.mp4"
    aud = tmp_path / "tts.wav"
    out = tmp_path / "out.mp4"
    vid.write_bytes(b"mp4")
    aud.write_bytes(b"RIFF\x24\x00\x00\x00WAVE")
    loudnorm_cmds: list[list[str]] = []
    fake_json = json.dumps({
        "input_i": "-18.0", "input_tp": "-2.0", "input_lra": "6.0",
        "input_thresh": "-28.0", "target_offset": "0.5",
    })

    def _fake_run(argv, **_kw):
        if any("loudnorm=" in str(a) for a in argv):
            loudnorm_cmds.append(list(argv))
        return subprocess.CompletedProcess(argv, 0, stdout="5.0\n", stderr=fake_json)

    monkeypatch.setattr(audio_master.subprocess, "run", _fake_run)
    monkeypatch.setattr(audio_master, "probe_video_color_space", lambda *_a, **_kw: "bt709")
    monkeypatch.setattr(audio_master, "probe_video_field_order", lambda *_a, **_kw: "progressive")
    monkeypatch.setattr(audio_master, "_probe_audio_duration_safe", lambda *_a, **_kw: 5.0)
    monkeypatch.setattr(audio_master, "ffmpeg_supports_soxr", lambda *_a, **_kw: False)

    audio_master.export_for_profile(vid, out, "facebook-1080p60", audio_path=aud, tts_mastering=True)
    assert len(loudnorm_cmds) == 2, f"Expected 2 loudnorm passes (TTS mastering only), got {len(loudnorm_cmds)}"


def test_arabic_cue_normalization_and_alignment():
    assert cues._normalize_ar_token("إِنَّ") == cues._normalize_ar_token("إن")
    assert cues._tok_match("العراق", "العراق.")
    words = [
        {"word": "مرحبا", "start": 0.0, "end": 0.4},
        {"word": "العراق", "start": 0.5, "end": 1.0},
        {"word": "رقمي", "start": 1.1, "end": 1.6},
    ]
    aligned = cues.align_word_cues_to_words([("c1", "العراق", 0.0), ("c2", "رقمي", 1.0)], words)
    assert aligned["c1"]["matched"] and aligned["c2"]["matched"]
    assert aligned["c1"]["start"] <= aligned["c2"]["start"]


# ---------------------------------------------------------------------------
# 3. Captions, SEO, Sources & Episode Delivery Layout
# ---------------------------------------------------------------------------

def test_delivered_captions_pass_readability_and_parity(tmp_path: Path):
    import inspect
    from pipeline import captions as cap_mod

    for fname in ("captions.ar.srt", "captions.ar.vtt", "captions.en.srt", "captions.en.vtt"):
        p = CAPTIONS_DIR / fname
        assert p.is_file(), f"Missing delivered caption: {p}"
        text = p.read_text(encoding="utf-8")
        assert len(text.strip()) > 200
        assert FORBIDDEN_GOOGLE_AR not in text

    assert {"قبل", "بعد", "لو", "كل", "إلا", "نحو"}.issubset(cap_mod.NO_LINE_END)
    assert inspect.signature(cap_mod.validate_file).parameters["check_line_end"].default is True

    # Negative check: validate_file catches Arabic orphan line-ending by default
    bad_srt = tmp_path / "orphan.ar.srt"
    cap_mod.write_srt(
        [{"start": 0.0, "end": 3.0, "lines": [cap_mod.apply_rtl_marks("هذا اختبار قبل"), cap_mod.apply_rtl_marks("التنفيذ الفعلي")]}],
        bad_srt,
    )
    _, bad_probs = cap_mod.validate_file(bad_srt)
    assert any("banned function word" in msg for _, msg in bad_probs)

    for fname in ("captions.ar.srt", "captions.ar.vtt"):
        cues_list, probs = cap_mod.validate_file(CAPTIONS_DIR / fname)
        assert len(cues_list) == 403
        assert probs == [], f"{fname} failed validate_file: {probs[:5]}"

    res = qc_local.check_captions_readability(CAPTIONS_DIR)
    assert res["ok"] is True, f"Caption readability failed: {res}"


def test_metadata_seo_sources_localization_and_no_shorts():
    seo = (EPISODE_DIR / "metadata_seo.md").read_text(encoding="utf-8")
    assert FORBIDDEN_GOOGLE_AR not in seo
    assert "00:00" in seo

    loc = json.loads((EPISODE_DIR / "localization_manifest.json").read_text(encoding="utf-8"))
    assert isinstance(loc, dict) and loc

    eng = (EPISODE_DIR / "engagement_kit.md").read_text(encoding="utf-8")
    assert FORBIDDEN_GOOGLE_AR not in eng

    sources = json.loads((PLAN_DIR / "sources.json").read_text(encoding="utf-8"))
    entries = sources.get("sources") if isinstance(sources, dict) else sources
    assert entries
    for item in entries:
        url = item.get("url", "") if isinstance(item, dict) else ""
        if url:
            qs = parse_qs(urlparse(url).query)
            assert not (TRACKING_PARAMS & set(qs)), f"Tracking param in {url}"

    assert (PLAN_DIR / "فيديوهات-لاحقا.md").is_file()
    assert not (REPO_ROOT / "dist").exists(), "Legacy root dist/ directory must not exist"
    assert not (REPO_ROOT / "shorts").exists(), "Shorts directory must not exist"

    # Keyed EN translation & banned claim scanner work cleanly
    assert callable(lap.build_canonical_en_cue_map)
    assert lap._scan_forbidden_strings("خدمات كوكل", "test") == []
    assert lap._scan_forbidden_strings("IMAGE-SOURCES.md", "test")


def test_makefile_and_pyproject_standards():
    mk = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
    for target in ("test:", "lint:", "compile:", "qc:", "package:"):
        assert target in mk
    assert "ruff check pipeline/ components/ tests/ videos/ plan/" in mk
    assert "compileall -q pipeline/ components/ tests/ videos/ plan/" in mk
    assert not re.search(r"(?m)^shorts\b", mk)
    assert "EPISODE" in mk and "EPISODE_DIR          ?= videos/$(EPISODE)" in mk
    pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "ruff" in pyproject


# ---------------------------------------------------------------------------
# 4. Wave 25H: 8K Wiring, Single-Pass Finalize+Profile & Unified Scaffolder
# ---------------------------------------------------------------------------

def test_render_shot_propagates_plate_resolution_and_8k_cli_dry_run(tmp_path: Path, monkeypatch, capsys):
    # render_shot propagates MANIM_PLATE_RESOLUTION into subprocess env
    captured_env: dict[str, str] = {}
    ep_dir = tmp_path / "videos" / "ep_demo"
    ch_dir = ep_dir / "chapters"
    ch_dir.mkdir(parents=True)
    shot_file = ch_dir / "shots01_intro.py"
    shot_file.write_text("from manim import Scene\nclass S01Demo(Scene):\n    pass\n", encoding="utf-8")
    expected_mp4 = tmp_path / "media" / "videos" / "shots01_intro" / "4320p60" / "S01Demo.mp4"

    def _fake_run(cmd, cwd=None, env=None, check=True, timeout=None):
        captured_env.update(env or {})
        expected_mp4.parent.mkdir(parents=True, exist_ok=True)
        expected_mp4.write_bytes(b"mp4")

    monkeypatch.delenv("MANIM_PLATE_RESOLUTION", raising=False)
    monkeypatch.setattr(build_video.subprocess, "run", _fake_run)
    out = build_video.render_shot("S01Demo", mode="8k", repo_root=tmp_path, episode="ep_demo")
    assert out == expected_mp4
    assert captured_env["MANIM_PLATE_RESOLUTION"] == "8k"
    capsys.readouterr()

    # --8k and --master --master-resolution 8k both plan 7680,4320 @ 60fps
    for cli_args in (["--8k", "--chapter", "1", "--dry-run"], ["--master", "--master-resolution", "8k", "--chapter", "1", "--dry-run"]):
        build_video.main(cli_args)
        plan = json.loads(capsys.readouterr().out)
        assert plan["mode"] == "8k"
        assert plan["plate_resolution"] == "8k"
        assert "7680,4320" in plan["render_commands"][0]
        assert "60" in plan["render_commands"][0]


def test_profile_aliases_and_single_pass_finalize_profile(tmp_path: Path, monkeypatch):
    # Profile aliases resolve cleanly and vertical 9:16 profiles are rejected
    assert audio_master.get_export_profile("youtube")["name"] == "youtube-8k60"
    assert audio_master.get_export_profile("facebook")["name"] == "facebook-1080p60"
    with pytest.raises(ValueError):
        audio_master.get_export_profile("vertical-1080p30")

    # --finalize + --profile runs single video encode via export_for_profile (never finalize_master)
    vid = tmp_path / "mezz.mkv"
    voice = tmp_path / "voice.wav"
    out_mp4 = tmp_path / "final_yt.mp4"
    vid.write_bytes(b"vid")
    voice.write_bytes(b"wav")

    calls: list[str] = []

    def _forbid_finalize(*_a, **_kw):
        calls.append("finalize_master")
        raise AssertionError("finalize_master must not be called when --finalize is combined with --profile")

    def _fake_export(src, out, profile, **kwargs):
        calls.append(f"export:{profile}:{Path(out).name}")
        return Path(out)

    monkeypatch.setattr(audio_master, "finalize_master", _forbid_finalize)
    monkeypatch.setattr(audio_master, "export_for_profile", _fake_export)
    monkeypatch.setattr(audio_master, "discover_sfx_timeline", lambda *_a, **_kw: None)

    build_video.main([
        "--finalize",
        "--profile", "youtube",
        "--video", str(vid),
        "--voice", str(voice),
        "--out", str(out_mp4),
    ])
    assert calls == ["export:youtube:final_yt.mp4"]


def test_unified_episode_scaffolder_generates_drivers_py_and_no_legacy_anim(tmp_path: Path):
    dest = episode.scaffold_project(
        "ep99-test",
        title="حلقة اختبارية",
        in_videos=True,
        repo_root=tmp_path,
    )
    assert (dest / "episode.json").is_file()
    assert (dest / "chapters" / "shots01_intro.py").is_file()
    assert (dest / "chapters" / "drivers.py").is_file()
    assert not (dest / "chapters" / "anim01_intro.py").exists()
    assert (dest / "episode_config.py").is_file()
    assert (dest / "episode_facts.py").is_file()
    assert (dest / "clips" / ".gitkeep").is_file()

    plugin = episode.load_episode_plugin("ep99-test", repo_root=tmp_path, required=True)
    assert plugin.slug == "ep99-test"
    assert len(plugin.chapters) == 1

    chapters = build_video.discover_episode_chapters(dest, repo_root=tmp_path)
    assert len(chapters) == 1 and chapters[0][2] == "Chapter01"


def test_episode_plugin_contract_cli_new_and_import_boundaries(tmp_path: Path):
    # 1. template/ and pipeline/finalize.py must be completely deleted
    assert not (REPO_ROOT / "template").exists()
    assert not (REPO_ROOT / "pipeline" / "finalize.py").exists()

    # 2. `pipeline.episode new <slug>` generates a complete, valid EpisodePlugin workspace
    rc = episode.new_episode_main(
        ["new", "demo-ep", "--title", "حلقة تجريبية", "--repo-root", str(tmp_path)]
    )
    assert rc == 0
    demo_dir = tmp_path / "videos" / "demo-ep"
    for req_file in (
        demo_dir / "episode.json",
        demo_dir / "chapters" / "shots01_intro.py",
        demo_dir / "chapters" / "drivers.py",
        demo_dir / "script.txt",
    ):
        assert req_file.is_file(), f"Missing scaffolded file: {req_file}"
    for req_dir in ("clips", "captions", "thumbnails", "audio", "qc"):
        assert (demo_dir / req_dir).is_dir(), f"Missing scaffolded dir: {req_dir}"
    demo_plugin = episode.load_episode_plugin("demo-ep", repo_root=tmp_path, required=True)
    assert demo_plugin.slug == "demo-ep"
    assert demo_plugin.title_ar == "حلقة تجريبية"

    # 3. videos/iraq-digital-govt/episode.json satisfies full EpisodePlugin contract
    live_plugin = episode.load_episode_plugin("iraq-digital-govt", repo_root=REPO_ROOT, required=True)
    assert live_plugin.slug == "iraq-digital-govt"
    assert len(live_plugin.chapters) == 14
    assert len(live_plugin.smoke_targets) >= 3
    assert live_plugin.strict_hold_shot_files == ("shots11_data.py", "shots14_tests.py")
    assert live_plugin.closing_promise_shot_file == "shots14_tests.py"
    assert live_plugin.thumbnail.headline_line1 and live_plugin.thumbnail.emblem_path
    assert live_plugin.media_asset_bases and live_plugin.phone_tiles

    # 4. Zero components/ imports of pipeline and zero sys.path mutations in pipeline/ and components/
    for py_file in sorted((REPO_ROOT / "components").rglob("*.py")):
        src = py_file.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] == "pipeline":
                pytest.fail(f"Upward import of pipeline in {py_file}: {node.module}")
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] != "pipeline", f"Upward import in {py_file}: {alias.name}"
        assert 'import_module("pipeline' not in src and "import_module('pipeline" not in src

    for pkg in ("pipeline", "components"):
        for py_file in sorted((REPO_ROOT / pkg).rglob("*.py")):
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
            for node in ast.walk(tree):
                if (
                    isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr in ("insert", "append")
                    and isinstance(node.func.value, ast.Attribute)
                    and node.func.value.attr == "path"
                    and isinstance(node.func.value.value, ast.Name)
                    and node.func.value.value.id == "sys"
                ):
                    pytest.fail(f"Forbidden sys.path.{node.func.attr}() mutation in {py_file}:{node.lineno}")

