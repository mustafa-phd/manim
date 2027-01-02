"""Consolidated Domain Suite: Pipeline Build, Audio/Finalize, Captions, SEO & Delivery."""

from __future__ import annotations

import ast
import base64
import importlib.util
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import urllib.error
import wave
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from components import cues  # noqa: E402
from pipeline import (  # noqa: E402
    audio_master,
    build_video,
    captions,
    episode,
    package_delivery,
    qc_core,
    qc_local,
    shot_discovery,
)
from pipeline import localization_and_publish as lap  # noqa: E402

EPISODE_DIR = REPO_ROOT / "videos" / "iraq-digital-govt"
CAPTIONS_DIR = EPISODE_DIR / "captions"
PLAN_DIR = REPO_ROOT / "plan"
FORBIDDEN_GOOGLE_AR = "\u063a\u0648\u063a\u0644"
TRACKING_PARAMS = frozenset(
    {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "fbclid", "gclid", "si"}
)


# ---------------------------------------------------------------------------
# 1. Pipeline Architecture, Lazy Imports & Episode Discovery
# ---------------------------------------------------------------------------


def test_zero_pipeline_to_template_imports_and_lazy_manim(repo_ast_cache):
    for py_file in (REPO_ROOT / "pipeline").glob("*.py"):
        tree = repo_ast_cache.get_tree(py_file)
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


def test_build_video_cli_help_without_pythonpath():
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    res = subprocess.run(
        [sys.executable, str(REPO_ROOT / "pipeline" / "build_video.py"), "--help"],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert res.returncode == 0, res.stderr
    assert "usage:" in res.stdout.lower()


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
    assert len(scenes) == 138, f"Expected 138 shot scenes, got {len(scenes)}"
    for mode, profile, exp in (
        ("draft", None, "480p"),
        ("preview", None, "720p"),
        ("1080p", None, "1080p"),
        ("facebook-1080p60", None, "1080p"),
        ("master", None, "4k"),
        ("4k", None, "4k"),
        ("8k", None, "8k"),
        ("youtube-8k60", None, "8k"),
        ("master", "facebook-1080p60", "1080p"),
        ("master", "youtube-8k60", "8k"),
    ):
        assert (
            build_video._plate_resolution_for_mode(mode)
            if profile is None
            else build_video._plate_resolution_for_mode(mode, profile=profile)
        ) == exp
    assert len(build_video.discover_episode_chapters(repo_root=REPO_ROOT)) == 14


# ---------------------------------------------------------------------------
# 2. Audio Mastering, Finalize Profiles & Word-Cue Alignment
# ---------------------------------------------------------------------------


def test_audio_master_and_finalize_profiles_bt709_and_float32(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, make_fake_subprocess_run
):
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
    fake_json = json.dumps(
        {"input_i": "-18.0", "input_tp": "-2.0", "input_lra": "6.0", "input_thresh": "-28.0", "target_offset": "0.5"}
    )
    all_cmds: list[list[str]] = []
    monkeypatch.setattr(
        audio_master.subprocess, "run", make_fake_subprocess_run(stdout="5.0\n", stderr=fake_json, record_cmds=all_cmds)
    )
    monkeypatch.setattr(audio_master, "probe_video_color_space", lambda *_a, **_kw: "bt709")
    monkeypatch.setattr(audio_master, "probe_video_field_order", lambda *_a, **_kw: "progressive")
    monkeypatch.setattr(audio_master, "_probe_audio_duration_safe", lambda *_a, **_kw: 5.0)
    monkeypatch.setattr(audio_master, "ffmpeg_supports_soxr", lambda *_a, **_kw: False)
    audio_master.export_for_profile(vid, out, "facebook-1080p60", audio_path=aud, tts_mastering=True)
    loudnorm_cmds = [cmd for cmd in all_cmds if any("loudnorm=" in str(a) for a in cmd)]
    assert len(loudnorm_cmds) == 2, f"Expected 2 loudnorm passes (TTS mastering only), got {len(loudnorm_cmds)}"


def test_arabic_cue_normalization_and_alignment():
    assert cues.normalize_ar_token("إِنَّ") == cues.normalize_ar_token("إن")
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


def test_delivered_captions_pass_readability_and_parity(tmp_path: Path, repo_ast_cache):
    import inspect
    from pipeline import captions as cap_mod

    for fname in ("captions.ar.srt", "captions.ar.vtt", "captions.en.srt", "captions.en.vtt"):
        p = CAPTIONS_DIR / fname
        assert p.is_file(), f"Missing delivered caption: {p}"
        text = repo_ast_cache.get_text(p)
        assert len(text.strip()) > 200
        assert FORBIDDEN_GOOGLE_AR not in text
    assert {"قبل", "بعد", "لو", "كل", "إلا", "نحو"}.issubset(cap_mod.NO_LINE_END)
    assert inspect.signature(cap_mod.validate_file).parameters["check_line_end"].default is True
    # Negative check: validate_file catches Arabic orphan line-ending by default
    bad_srt = tmp_path / "orphan.ar.srt"
    cap_mod.write_srt(
        [
            {
                "start": 0.0,
                "end": 3.0,
                "lines": [cap_mod.apply_rtl_marks("هذا اختبار قبل"), cap_mod.apply_rtl_marks("التنفيذ الفعلي")],
            }
        ],
        bad_srt,
    )
    _, bad_probs = cap_mod.validate_file(bad_srt)
    assert any("banned function word" in msg for _, msg in bad_probs)
    ep_cuts = build_video.extract_episode_shot_cuts("iraq-digital-govt")
    for fname in ("captions.ar.srt", "captions.ar.vtt", "captions.ar.ttml"):
        cues_list, probs = cap_mod.validate_file(CAPTIONS_DIR / fname, shot_cuts=ep_cuts)
        assert len(cues_list) >= 403
        assert probs == [], f"{fname} failed validate_file: {probs[:5]}"
    res = qc_local.check_captions_readability(CAPTIONS_DIR, shot_cuts=ep_cuts)
    assert res["ok"] is True, f"Caption readability failed: {res}"


def test_metadata_seo_sources_localization_and_no_shorts(repo_ast_cache, live_sources_payloads):
    seo = repo_ast_cache.get_text(EPISODE_DIR / "metadata_seo.md")
    assert FORBIDDEN_GOOGLE_AR not in seo
    assert "00:00" in seo
    assert "وزارة الاقتصاد الرقمي - حيث بدأت الكتابة، تبدأ الدولة الرقمية" in seo
    assert "> #العراق #الاقتصاد_الرقمي #عراق_باس #التحول_الرقمي #الفرقدي_العراقي" in seo
    assert "> `#العراق #الاقتصاد_الرقمي #عراق_باس #التحول_الرقمي #الفرقدي_العراقي`" not in seo
    loc = repo_ast_cache.get_json(EPISODE_DIR / "localization_manifest.json")
    assert isinstance(loc, dict) and loc
    eng = repo_ast_cache.get_text(EPISODE_DIR / "engagement_kit.md")
    assert FORBIDDEN_GOOGLE_AR not in eng
    sources = live_sources_payloads.catalog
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


def test_makefile_and_pyproject_standards(repo_ast_cache):
    mk = repo_ast_cache.get_text(REPO_ROOT / "Makefile")
    for target in ("test:", "lint:", "compile:", "qc:", "package:"):
        assert target in mk
    assert "ruff check pipeline/ components/ tests/ videos/" in mk
    assert "compileall -q pipeline/ components/ tests/ videos/" in mk
    assert "plan/" not in mk
    assert not re.search(r"(?m)^shorts\b", mk)
    assert "EPISODE" in mk and "EPISODE_DIR          ?= videos/$(EPISODE)" in mk
    pyproject = repo_ast_cache.get_text(REPO_ROOT / "pyproject.toml")
    assert "ruff" in pyproject and "8K60" in pyproject and "requires_jsonschema" in pyproject


# ---------------------------------------------------------------------------
# 4. 8K Wiring, Single-Pass Finalize+Profile & Unified Scaffolder
# ---------------------------------------------------------------------------


def test_render_shot_propagates_plate_resolution_and_8k_cli_dry_run(
    tmp_path: Path, monkeypatch, capsys, make_fake_subprocess_run
):
    # render_shot propagates MANIM_PLATE_RESOLUTION into subprocess env
    captured_env: dict[str, str] = {}
    ep_dir = tmp_path / "videos" / "ep_demo"
    ch_dir = ep_dir / "chapters"
    ch_dir.mkdir(parents=True)
    shot_file = ch_dir / "shots01_intro.py"
    shot_file.write_text("from manim import Scene\nclass S01Demo(Scene):\n    pass\n", encoding="utf-8")
    expected_mp4 = tmp_path / "media" / "videos" / "shots01_intro" / "4320p60" / "S01Demo.mp4"

    def _emit_mp4(_cmd, **_kw):
        expected_mp4.parent.mkdir(parents=True, exist_ok=True)
        expected_mp4.write_bytes(b"mp4")

    monkeypatch.delenv("MANIM_PLATE_RESOLUTION", raising=False)
    monkeypatch.setattr(
        build_video.subprocess, "run", make_fake_subprocess_run(record_env=captured_env, on_call=_emit_mp4)
    )
    out = build_video.render_shot("S01Demo", mode="8k", repo_root=tmp_path, episode="ep_demo")
    assert out == expected_mp4
    assert captured_env["MANIM_PLATE_RESOLUTION"] == "8k"
    capsys.readouterr()
    # --8k and --master --master-resolution 8k both plan 7680,4320 @ 60fps
    for cli_args in (
        ["--8k", "--chapter", "1", "--dry-run"],
        ["--master", "--master-resolution", "8k", "--chapter", "1", "--dry-run"],
    ):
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
    build_video.main(
        ["--finalize", "--profile", "youtube", "--video", str(vid), "--voice", str(voice), "--out", str(out_mp4)]
    )
    assert calls == ["export:youtube:final_yt.mp4"]


def test_unified_episode_scaffolder_drivers_captions_hygiene_and_title_guards(tmp_path: Path, repo_ast_cache):
    from pipeline import localization_and_publish as lp

    dest = episode.scaffold_project("ep99-test", title="حلقة اختبارية", in_videos=True, repo_root=tmp_path)
    for req_rel in (
        "episode.json",
        "chapters/shots01_intro.py",
        "chapters/drivers.py",
        "episode_config.py",
        "episode_facts.py",
        "script.txt",
        "clips/.gitkeep",
        "metadata_seo.md",
        "engagement_kit.md",
        "analytics_cadence.json",
        "script_segments.json",
        "localization_manifest.json",
        "captions/captions.ar.srt",
        "captions/captions.ar.vtt",
        "captions/captions.ar.ttml",
        "captions/captions.en.srt",
        "captions/captions.en.vtt",
        "captions/captions.en.ttml",
    ):
        assert (dest / req_rel).is_file(), f"Missing scaffolded artifact: {req_rel}"
    assert not (dest / "chapters" / "anim01_intro.py").exists()
    plugin = episode.load_episode_plugin("ep99-test", repo_root=tmp_path, required=True)
    assert plugin.slug == "ep99-test" and len(plugin.chapters) == 1
    assert (
        len(
            getattr(
                episode.load_episode_config("ep99-test", repo_root=tmp_path, required=True),
                "CANONICAL_EN_BY_AR_KEY_PAIRS",
                (),
            )
        )
        >= 2
    )
    chapters = build_video.discover_episode_chapters(dest, repo_root=tmp_path)
    assert len(chapters) == 1 and chapters[0][2] == "Chapter01"
    kit_rep = lp.validate_kit(dest / "analytics_cadence.json", dest / "engagement_kit.md", episode_slug="ep99-test")
    assert kit_rep["passed"] is True and kit_rep["facebook_to_youtube_funnel"]["ok"] is True
    mla_rep = lp.verify_mla_packaging(dest / "localization_manifest.json", dest / "analytics_cadence.json")
    assert mla_rep["passed"] is True and mla_rep["checks"].get("ttml_1_0_parity") is True
    ar_cues = lp.parse_srt((dest / "captions" / "captions.ar.srt").read_text(encoding="utf-8"))
    assert len(ar_cues) == 2 and ar_cues[-1].end_srt == "00:00:04,000"
    for rel_cap, extra_flags in (
        ("captions/captions.ar.srt", []),
        ("captions/captions.ar.vtt", []),
        ("captions/captions.ar.ttml", []),
        ("captions/captions.en.srt", ["--no-rtl-marks"]),
        ("captions/captions.en.vtt", ["--no-rtl-marks"]),
        ("captions/captions.en.ttml", ["--no-rtl-marks"]),
    ):
        proc = subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "pipeline" / "captions.py"),
                "--validate",
                str(dest / rel_cap),
                "--max-cpl",
                "42",
                "--max-cps",
                "17",
                *extra_flags,
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, f"{rel_cap} failed captions.py --validate: {proc.stdout}\n{proc.stderr}"
    cadence_data = json.loads((dest / "analytics_cadence.json").read_text(encoding="utf-8"))
    assert "shorts_to_long_funnel" not in cadence_data and "vertical_shorts" not in cadence_data["publishing_cadence"]
    ep_json_data = json.loads((dest / "episode.json").read_text(encoding="utf-8"))
    assert "legacy_end_of_shot_deserts" not in ep_json_data
    manifest_data = json.loads((dest / "localization_manifest.json").read_text(encoding="utf-8"))
    yt_end_cadence = cadence_data["private_upload_8k60_checklist"]["youtube_end_screen"]
    yt_end_manifest = manifest_data["youtube_end_screen"]
    expected_win = episode.derive_end_screen_window_seconds(4.0)
    assert yt_end_cadence["window_seconds_before_end"] == expected_win == 5
    assert yt_end_manifest["window_seconds_before_end"] == expected_win == 5
    end_step_desc = next(
        s["description"]
        for s in cadence_data["private_upload_8k60_checklist"]["required_steps"]
        if s.get("step_id") == "configure_youtube_end_screen"
    )
    assert "final 15-20s" not in end_step_desc and f"final {expected_win}s" in end_step_desc
    media_paths = {item["path"] for item in repo_ast_cache.get_json(REPO_ROOT / "assets" / "media_manifest.json")}
    assert episode.DEFAULT_STARTER_BG_PHOTO in media_paths
    drivers_src = (dest / "chapters" / "drivers.py").read_text(encoding="utf-8")
    assert "self.lint_frame()" in drivers_src and "Rotate(" in drivers_src
    assert "attach_fg_float(" in drivers_src and "attach_fg_pulse(" in drivers_src
    for fpath in sorted(dest.rglob("*")):
        if not fpath.is_file() or "__pycache__" in fpath.parts or fpath.suffix == ".pyc":
            continue
        text = fpath.read_text(encoding="utf-8")
        assert (
            "iraq-digital-govt" not in text
            and "utm_" not in text.lower()
            and "fbclid=" not in text.lower()
            and "gclid=" not in text.lower()
        )
        assert not any(bad in text for bad in ("پ", "چ", "گ", "ژ", "ڤ", "غوغل")), f"Forbidden token in {fpath}"
    assert captions is not None
    for slug, bad_title in (("ep99-bad-char", "حلقة پ تجربة"), ("ep99-bad-google", "حلقة غوغل")):
        with pytest.raises(ValueError):
            episode.scaffold_project(slug, title=bad_title, in_videos=True, repo_root=tmp_path)


def test_scaffold_project_round_trip_qc_live_delivery_readiness(tmp_path: Path):
    """Round-trip QC test: freshly scaffolded episode passes episode-level live delivery readiness."""
    dest = episode.scaffold_project(
        "ep-qc-roundtrip", title="الحوسبة السحابية في العراق", in_videos=True, repo_root=tmp_path
    )
    checks = qc_local.check_live_delivery_readiness(root_dir=tmp_path, episode_dir=dest)["checks"]
    non_scaffold = frozenset({"thumbnails_manifest", "sources_export", "camera_and_hud_contracts"})
    for name, rec in checks.items():
        if name not in non_scaffold:
            assert rec["ok"] is True and rec.get("violations") == [], f"{name}: {rec.get('violations')}"
    for gate in (
        "main_title_scale_band",
        "episode_facts_caveats",
        "script_manifest_parity",
        "title_en_parity",
        "static_ast_scene_rtl",
        "editorial_bidi_hygiene",
    ):
        assert checks[gate]["ok"] is True and checks[gate]["violations"] == []
    intro_src = (dest / "chapters" / "shots01_intro.py").read_text(encoding="utf-8")
    compile(intro_src, str(dest / "chapters" / "shots01_intro.py"), "exec")
    assert all(
        tok in intro_src
        for tok in (
            "from episode_facts import EPISODE_FACTS",
            "rtl_grid()",
            "header_zone(",
            "title_size=SIZE.main_title",
            "sub_size=SIZE.body",
            "place_in_body(",
            "Rotate(",
            "attach_fg_float(",
        )
    )
    assert "size=64" not in intro_src
    disk_script = (dest / "script.txt").read_text(encoding="utf-8")
    assert disk_script == lap.compile_script_from_segments(lap.load_script_segments(dest / "script_segments.json"))
    assert disk_script.strip() == episode._STARTER_NARRATION_AR
    ep_cfg = episode.load_episode_config("ep-qc-roundtrip", repo_root=tmp_path, required=True)
    m_en = re.search(r"العنوان\s+الإنجليزي[^\n]*?:\s*`([^`]+)`", (dest / "metadata_seo.md").read_text(encoding="utf-8"))
    assert m_en is not None
    title_en_values = {
        str(getattr(ep_cfg, "LOCALIZED_TITLE_EN", "")).strip(),
        str(json.loads((dest / "episode.json").read_text(encoding="utf-8")).get("title_en") or "").strip(),
        m_en.group(1).strip(),
        str(
            json.loads((dest / "localization_manifest.json").read_text(encoding="utf-8")).get("localized_title") or ""
        ).strip(),
    }
    assert len(title_en_values) == 1 and next(iter(title_en_values))
    assert len(next(iter(title_en_values))) <= qc_local.MAX_MOBILE_TITLE_EN_CHARS
    assert (
        0
        < len(episode._derive_localized_title_en("ep-very-long-slug-for-iraq-digital-economy-and-cloud-governance"))
        <= qc_local.MAX_MOBILE_TITLE_EN_CHARS
    )


def test_episode_plugin_contract_cli_new_and_import_boundaries(tmp_path: Path, repo_ast_cache):
    assert not (REPO_ROOT / "template").exists() and not (REPO_ROOT / "pipeline" / "finalize.py").exists()
    assert episode.new_episode_main(["new", "demo-ep", "--title", "حلقة تجريبية", "--repo-root", str(tmp_path)]) == 0
    demo_dir = tmp_path / "videos" / "demo-ep"
    assert all(
        (demo_dir / f).is_file()
        for f in ("episode.json", "chapters/shots01_intro.py", "chapters/drivers.py", "script.txt")
    )
    assert all((demo_dir / d).is_dir() for d in ("clips", "captions", "thumbnails", "audio", "qc"))
    demo_plugin = episode.load_episode_plugin("demo-ep", repo_root=tmp_path, required=True)
    assert demo_plugin.slug == "demo-ep" and demo_plugin.title_ar == "حلقة تجريبية"
    live = episode.load_episode_plugin("iraq-digital-govt", repo_root=REPO_ROOT, required=True)
    assert live.slug == "iraq-digital-govt" and len(live.chapters) == 14 and len(live.smoke_targets) >= 3
    assert (
        live.strict_hold_shot_files == ("shots11_data.py", "shots14_tests.py")
        and live.closing_promise_shot_file == "shots14_tests.py"
    )
    assert live.thumbnail.headline_line1 and live.thumbnail.emblem_path and live.media_asset_bases and live.phone_tiles
    for py_file in sorted((REPO_ROOT / "components").rglob("*.py")):
        for node in ast.walk(repo_ast_cache.get_tree(py_file)):
            if (
                isinstance(node, ast.ImportFrom)
                and node.module
                and node.module.split(".")[0] == "pipeline"
                and node.module != "pipeline.common"
            ):
                pytest.fail(f"Upward import of pipeline in {py_file}: {node.module}")
            if isinstance(node, ast.Import) and any(
                a.name.split(".")[0] == "pipeline" and a.name != "pipeline.common" for a in node.names
            ):
                pytest.fail(f"Upward import in {py_file}")
            if (
                isinstance(node, ast.Call)
                and (
                    (isinstance(node.func, ast.Name) and node.func.id == "import_module")
                    or (isinstance(node.func, ast.Attribute) and node.func.attr == "import_module")
                )
                and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)
                and node.args[0].value.startswith("pipeline")
            ):
                pytest.fail(f"Dynamic pipeline import in {py_file}:{node.lineno}")
    for node in ast.walk(repo_ast_cache.get_tree(REPO_ROOT / "pipeline" / "common.py")):
        if (
            isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] in ("components", "pipeline")
        ) or (
            isinstance(node, ast.Import) and any(a.name.split(".")[0] in ("components", "pipeline") for a in node.names)
        ):
            pytest.fail("Layer-0 pipeline/common.py must not import components/pipeline")
    for pkg in ("pipeline", "components"):
        for py_file in sorted((REPO_ROOT / pkg).rglob("*.py")):
            for node in ast.walk(repo_ast_cache.get_tree(py_file)):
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


# ---------------------------------------------------------------------------
# 5. FFmpeg Export, Gemini TTS Audio Mastering & Build Compute
# ---------------------------------------------------------------------------


def test_export_profile_qc_constrained_vbr_and_delivery_concat(make_ffprobe_payload):
    def _mk(
        w: int, h: int, level: int, mbps: float, *, hevc: bool = False, color_range: str = "tv", a_dur: float = 60.01
    ):
        p = make_ffprobe_payload(
            w, h, level, int(mbps * 1_000_000), hevc=hevc, color_range=color_range, duration="60.0"
        )
        p["streams"][0]["avg_frame_rate"] = "60/1"
        p["streams"][1].update({"channels": 2, "duration": f"{a_dur:.3f}"})
        p["format"]["bit_rate"] = str(int((mbps + 0.384) * 1_000_000))
        return p

    ok_container, ok_kf = (
        {"fast_start": True, "edit_list": False, "colr_bt709_limited": True},
        {"max_gop_frames": 120, "keyframe_indices": [0, 120, 240]},
    )
    assert qc_core.evaluate_export_encoding(
        _mk(7680, 4320, 186, 12.0, hevc=True), profile="youtube-8k60", keyframe_info=ok_kf, container_info=ok_container
    )[1]["ok"]
    assert qc_core.evaluate_export_encoding(
        _mk(1920, 1080, 42, 3.0, hevc=False),
        profile="facebook-1080p60",
        keyframe_info=ok_kf,
        container_info=ok_container,
    )[1]["ok"]
    assert qc_core.evaluate_export_encoding(
        _mk(7680, 4320, 186, 120.0, hevc=True), profile="youtube-8k60", keyframe_info=ok_kf, container_info=ok_container
    )[1]["ok"]
    assert not qc_core.evaluate_export_encoding(_mk(7680, 4320, 186, 0.4, hevc=True), profile="youtube-8k60")[1]["ok"]
    assert not qc_core.evaluate_export_encoding(_mk(7680, 4320, 186, 150.0, hevc=True), profile="youtube-8k60")[1]["ok"]
    no_tag_probe = _mk(7680, 4320, 186, 12.0, hevc=True)
    no_tag_probe["streams"][0].pop("codec_tag_string", None)
    _, res_no_tag = qc_core.evaluate_export_encoding(
        no_tag_probe, profile="youtube-8k60", keyframe_info=ok_kf, container_info=ok_container
    )
    assert not res_no_tag["ok"] and any("video_tag" in v for v in res_no_tag["violations"])
    _, res_pc = qc_core.evaluate_export_encoding(
        _mk(7680, 4320, 186, 12.0, hevc=True, color_range="pc"), profile="youtube-8k60"
    )
    assert not res_pc["ok"] and any("color_range" in v for v in res_pc["violations"])
    _, res_drift = qc_core.evaluate_export_encoding(
        _mk(7680, 4320, 186, 12.0, hevc=True, a_dur=62.02), profile="youtube-8k60"
    )
    assert not res_drift["ok"] and any("av_parity" in v or "duration" in v for v in res_drift["violations"])
    cmd = audio_master.build_export_profile_cmd(
        "in.mp4", "out.mp4", "facebook-1080p60", audio_path="voice.wav", video_duration=10.0, audio_duration=12.02
    )
    assert "-shortest" in cmd
    concat_str = " ".join(
        audio_master.build_concat_chapters_cmd(
            ["ch01.mp4", "ch02.mp4"], "final.mp4", durations=[10.0, 12.0], delivery=True, fps=60
        )
    )
    for tok in (
        "-use_editlist 0",
        "+faststart+negative_cts_offsets",
        "+cgop-ildct-ilme",
        "open-gop=0",
        "-color_range tv",
        "-bsf:v",
        "h264_metadata=",
        "video_full_range_flag=0",
    ):
        assert tok in concat_str
    with pytest.raises(ValueError, match="option injection"):
        audio_master.build_concat_chapters_cmd(["-bad.mp4"], "final.mp4", durations=[5.0])


def test_audio_mastering_mla_two_pass_raw_pcm_ducking_and_short_stem_padding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, write_files
):
    fake_ln_json = json.dumps(
        {"input_i": "-17.5", "input_tp": "-1.8", "input_lra": "5.5", "input_thresh": "-27.5", "target_offset": "0.3"}
    )
    write_files(
        {
            "voice.wav": b"RIFF\x24\x00\x00\x00WAVE",
            "me.wav": b"RIFF\x24\x00\x00\x00WAVE",
            "master_in.mp4": b"mp4",
            "gemini_voice.pcm": b"\x00\x00" * 2400,
            "bed.wav": b"RIFF\x24\x00\x00\x00WAVE",
        }
    )
    voice, me, vid, raw_pcm, music = (
        tmp_path / n for n in ("voice.wav", "me.wav", "master_in.mp4", "gemini_voice.pcm", "bed.wav")
    )
    monkeypatch.setattr(audio_master, "ffmpeg_supports_soxr", lambda *_a, **_kw: False)
    for me_arg in (None, me):
        ln_calls: list[list[str]] = []
        monkeypatch.setattr(
            audio_master.subprocess,
            "run",
            lambda argv, **_kw: (
                (ln_calls.append(list(argv)) if any("loudnorm=" in str(a) for a in argv) else None)
                or subprocess.CompletedProcess(argv, 0, stdout="10.0\n", stderr=fake_ln_json)
            ),
        )
        audio_master.export_mla_audio_track(
            voice, tmp_path / f"mla_{'me' if me_arg else 'solo'}.m4a", me_stem_path=me_arg, tts_mastering=True
        )
        assert len(ln_calls) == 2 and any("highpass=f=80" in str(a) for a in ln_calls[0])
    seen_cmds: list[list[str]] = []
    monkeypatch.setattr(
        audio_master.subprocess,
        "run",
        lambda argv, **_kw: (
            seen_cmds.append(list(argv)) or subprocess.CompletedProcess(argv, 0, stdout="10.0\n", stderr=fake_ln_json)
        ),
    )
    monkeypatch.setattr(
        audio_master,
        "probe_media",
        lambda *_a, **_kw: {
            "duration": 10.0,
            "pix_fmt": "yuv420p",
            "color_space": "bt709",
            "video": {"width": 1920, "height": 1080, "fps": 60.0, "color_space": "bt709", "pix_fmt": "yuv420p"},
            "format": {"duration": "10.0"},
        },
    )
    monkeypatch.setattr(audio_master, "probe_media_duration", lambda *_a, **_kw: 10.0)
    audio_master.finalize_master(
        video_path=vid,
        voice_path=raw_pcm,
        out_path=tmp_path / "master.mp4",
        music_path=music,
        tension_ducking=True,
        voice_pcm=True,
    )
    duck_cmds = [c for c in seen_cmds if any("sidechaincompress" in str(a) for a in c)]
    assert (
        duck_cmds
        and all(str(raw_pcm) not in c for c in duck_cmds)
        and any(any(str(a).endswith(".wav") and "voice" in str(a) for a in c) for c in duck_cmds)
    )
    direct_duck = audio_master.build_dynamic_ducked_mix_cmd(
        raw_pcm, tmp_path / "d.wav", music_path=music, duration=10.0
    )
    assert {"-f", "s16le", "24000"}.issubset(direct_duck)
    for bad_stderr in (
        json.dumps({"input_i": "-inf", "input_tp": "-inf", "input_lra": "0.0", "input_thresh": "-inf"}),
        json.dumps({"input_i": "N/A", "input_tp": "nan"}),
        "ffmpeg stderr with no json block",
    ):
        monkeypatch.setattr(
            audio_master.subprocess,
            "run",
            lambda argv, _s=bad_stderr, **_kw: subprocess.CompletedProcess(argv, 0, stdout="", stderr=_s),
        )
        m = audio_master.measure_loudness(voice)
        assert m["is_silent"] is True and m["finite"] is False and m["within_target"] is False
    short_cmds: list[list[str]] = []
    monkeypatch.setattr(
        audio_master.subprocess,
        "run",
        lambda argv, **_kw: (
            short_cmds.append(list(argv)) or subprocess.CompletedProcess(argv, 0, stdout="", stderr=fake_ln_json)
        ),
    )
    audio_master._render_dialogue_stem(
        voice, tmp_path / "short_stem.wav", duration=1.2, lufs=-14.0, tp=-1.0, timeout=30.0, use_soxr=False
    )
    assert len(short_cmds) == 3
    assert any("ebur128" in str(a) and "apad=whole_dur=3.100000" not in str(a) for a in short_cmds[0])
    p1_af = next(str(a) for a in short_cmds[1] if "aloop=" in str(a))
    p2_af = next(str(a) for a in short_cmds[2] if "aloop=" in str(a))
    assert "apad=whole_dur=1.200000" in p1_af and p1_af.index("apad=whole_dur=1.200000") < p1_af.index("aloop=")
    assert "atrim=0:3.100000" in p1_af
    assert "apad=whole_dur=1.200000" in p2_af and p2_af.index("apad=whole_dur=1.200000") < p2_af.index("aloop=")
    assert "atrim=0:1.200000,asetpts=PTS-STARTPTS" in p2_af


@pytest.mark.requires_ffmpeg
def test_export_dubbing_stems_short_dialogue_preserves_trailing_silence(tmp_path: Path):
    """Short dialogue stems (< 3.0s) pad voice with digital silence before aloop so [1.2s, 2.3s] stays silent."""
    voice_wav = tmp_path / "voice_1s.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:sample_rate=24000:duration=1.0",
            "-c:a",
            "pcm_s16le",
            "-ar",
            "24000",
            "-ac",
            "1",
            str(voice_wav),
        ],
        check=True,
        timeout=60,
    )
    stems_dir = tmp_path / "stems_short"
    audio_master.export_dubbing_stems(voice_wav, stems_dir, duration=2.5, tts_mastering=False, standard="youtube")
    dlg_wav = stems_dir / "dialogue_ar_iq.wav"
    with wave.open(str(dlg_wav), "rb") as wf:
        sr, sw, ch, nframes = wf.getframerate(), wf.getsampwidth(), wf.getnchannels(), wf.getnframes()
        raw = wf.readframes(nframes)
    assert sr == 48000 and sw == 3 and ch == 2

    def _window_peak(start_s: float, end_s: float) -> float:
        i0, i1 = int(start_s * sr) * ch, int(end_s * sr) * ch
        peak = 0
        for idx in range(i0, min(i1, len(raw) // 3)):
            b = raw[idx * 3 : idx * 3 + 3]
            val = int.from_bytes(b, "little", signed=True)
            if abs(val) > peak:
                peak = abs(val)
        return peak / float(1 << 23)

    assert _window_peak(0.1, 0.9) > 0.05
    assert _window_peak(1.2, 2.3) == 0.0


def test_build_video_cli_chapters_two_cover_and_makefile(tmp_path: Path, write_files, repo_ast_cache):
    seo_text = repo_ast_cache.get_text(EPISODE_DIR / "metadata_seo.md")
    seo_titles = re.findall(r"^\d{2}:\d{2}\s+(.+)$", seo_text, flags=re.MULTILINE)
    assert (
        len(seo_titles) == 14
        and [ch.title_ar for ch in episode.load_episode_plugin("iraq-digital-govt", repo_root=REPO_ROOT).chapters]
        == seo_titles
    )
    assert not re.search(r"^\s*-\s+`\d{1,2}:\d{2}", seo_text, flags=re.MULTILINE)
    assert episode.parse_chapters_from_markdown("الفصول الزمنية (Chapters)\n- `00:00` المقدمة\n") == []
    write_files(
        {
            f"videos/demo-ep/thumbnails/{n}": b"img"
            for n in ("youtube_4k.png", "facebook_1080p.png", "youtube_upload.jpg", "extra_cover.png")
        }
    )
    thumbs = tmp_path / "videos" / "demo-ep" / "thumbnails"
    assert [
        p.name
        for p in build_video.discover_default_package_files(repo_root=tmp_path, episode="demo-ep")
        if p.parent == thumbs
    ] == ["youtube_4k.png", "facebook_1080p.png"]
    dry = subprocess.run(
        [
            sys.executable,
            "-m",
            "pipeline.build_video",
            "--master",
            "--profile",
            "facebook-1080p60",
            "--tts-mastering",
            "--voice-pcm",
            "--dry-run",
        ],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert dry.returncode == 0, dry.stderr
    dry_json = json.loads(dry.stdout)
    assert dry_json["tts_mastering"] is True and dry_json["voice_pcm"] is True
    mk = repo_ast_cache.get_text(REPO_ROOT / "Makefile")
    assert "template/" not in mk and "Variant B" not in mk and "TTS_MASTERING" in mk and "VOICE_PCM" in mk


def test_audio_pcm_containment_and_finalize_cli_parity(tmp_path: Path, write_files, write_json):
    """Raw PCM voice_pcm=True must preserve base_dir containment and finalize CLI parity."""
    sandbox, outside = tmp_path / "sandbox", tmp_path / "outside"
    write_files({"video.mp4": b"vid", "voice.pcm": b"\x00\x00" * 2400, "music.wav": b"mus"}, root=sandbox)
    write_files({"escape_music.wav": b"mus", "escape_sfx.wav": b"sfx"}, root=outside)
    vid, raw_pcm, in_music, out_ok = (
        sandbox / "video.mp4",
        sandbox / "voice.pcm",
        sandbox / "music.wav",
        sandbox / "master.mp4",
    )
    tl_escape = write_json(
        sandbox / "timeline.json", {"sounds": [{"file": str(outside / "escape_sfx.wav"), "time": 1.0}]}
    )
    for extra_kw in (
        {"out_path": outside / "escape.mp4"},
        {"out_path": out_ok, "music_path": outside / "escape_music.wav"},
        {"out_path": out_ok, "export_stems_dir": outside / "stems"},
        {"out_path": out_ok, "music_path": in_music, "timeline_path": tl_escape},
    ):
        with pytest.raises(ValueError, match="outside allowed base directory"):
            audio_master.finalize_master(
                video_path=vid, voice_path=raw_pcm, voice_pcm=True, base_dir=sandbox, **extra_kw
            )
    assert not hasattr(audio_master, "build_finalize_cmd")
    parsed = audio_master.build_arg_parser().parse_args(
        [
            "finalize",
            "--video",
            str(vid),
            "--voice",
            str(raw_pcm),
            "--out",
            str(out_ok),
            "--music",
            str(in_music),
            "--timeline",
            str(tl_escape),
            "--profile",
            "facebook-1080p60",
            "--codec",
            "h264",
            "--crf",
            "18",
            "--preset",
            "slow",
            "--tolerance-frames",
            "3",
            "--base-dir",
            str(sandbox.resolve()),
            "--tts-mastering",
            "--voice-pcm",
            "--export-stems-dir",
            str(sandbox / "stems"),
        ]
    )
    assert (parsed.command, parsed.codec, parsed.crf, parsed.preset, parsed.tolerance_frames) == (
        "finalize",
        "h264",
        18,
        "slow",
        3,
    )
    assert (
        parsed.base_dir == sandbox.resolve()
        and parsed.export_stems_dir == sandbox / "stems"
        and parsed.tts_mastering is True
        and parsed.voice_pcm is True
    )


def test_stereo_wav_passthrough_and_mezzanine_4k_8k_isolation(tmp_path: Path, monkeypatch, repo_ast_cache, write_files):
    """Already-mixed stereo WAV bypasses raw PCM flags, and 4K/8K mezzanine paths stay isolated."""
    import argparse

    sandbox = write_files({"video.mp4": b"vid", "voice.pcm": b"\x00\x00" * 2400}, root=tmp_path / "sandbox")
    vid, raw_pcm, mixed_wav = sandbox / "video.mp4", sandbox / "voice.pcm", sandbox / "mixed_stereo.wav"
    with wave.open(str(mixed_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(48000)
        wf.writeframes(b"\x00\x00\x00\x00" * 4800)
    assert audio_master.is_riff_wav_file(mixed_wav) is True and audio_master.is_riff_wav_file(raw_pcm) is False
    seen_export_cmds: list[list[str]] = []
    monkeypatch.setattr(
        audio_master.subprocess,
        "run",
        lambda argv, **_kw: (
            seen_export_cmds.append(list(argv)) or subprocess.CompletedProcess(argv, 0, stdout="1.0\n", stderr="")
        ),
    )
    monkeypatch.setattr(audio_master, "probe_media_duration", lambda *_a, **_kw: 1.0)
    audio_master.export_for_profile(
        vid, sandbox / "fb_out.mp4", "facebook-1080p60", audio_path=mixed_wav, voice_pcm=True, apply_loudnorm=False
    )
    assert (
        seen_export_cmds
        and any(str(mixed_wav) in c for c in seen_export_cmds)
        and not any("s16le" in c for c in seen_export_cmds)
    )
    captured_export_kwargs: dict = {}
    monkeypatch.setattr(
        build_video.audio_master,
        "export_for_profile",
        lambda *_a, **kw: captured_export_kwargs.update(kw) or {"ok": True},
    )
    prof_args = argparse.Namespace(
        profile="facebook-1080p60",
        video=str(vid),
        out=str(sandbox / "fb_profile.mp4"),
        voice=str(mixed_wav),
        two_pass=False,
        tts_mastering=False,
        voice_pcm=True,
    )
    ctx_profile = {
        "ep_dist_dir": sandbox,
        "ep_stem": "test_ep",
        "produced_video": vid,
        "produced_has_audio": False,
        "temp_intermediates": [],
    }
    build_video._handle_profile_export(prof_args, argparse.ArgumentParser(), ctx_profile)
    assert not captured_export_kwargs.get("voice_pcm", False) and captured_export_kwargs["audio_path"] == str(mixed_wav)
    expected_mez = {
        ("master", "ffv1"): "iraq_digital_govt_master_mezzanine_4k.mkv",
        ("master-8k", "ffv1"): "iraq_digital_govt_master_mezzanine_8k.mkv",
        ("master", "prores"): "iraq_digital_govt_master_mezzanine_4k.mov",
        ("master-8k", "prores"): "iraq_digital_govt_master_mezzanine_8k.mov",
    }
    for (mode, codec), exp_name in expected_mez.items():
        assert (
            build_video.resolve_mezzanine_path(sandbox, "iraq_digital_govt", mode=mode, mezzanine_codec=codec).name
            == exp_name
        )
    mk = repo_ast_cache.get_text(REPO_ROOT / "Makefile")
    assert "_master_mezzanine_8k" in mk and "_master_mezzanine_4k" in mk


def test_deterministic_caption_compiler_and_no_fuzzy_fallback(tmp_path: Path, repo_ast_cache):
    """Deterministic segment compilation into SRT/VTT with hard-fail on unmatched Arabic cues."""
    from pipeline import build_video as bv, localization_and_publish as loc

    ep_dir = REPO_ROOT / "videos" / "iraq-digital-govt"
    segments_path, script_path = ep_dir / "script_segments.json", ep_dir / "script-round36.txt"
    assert segments_path.is_file() and not (ep_dir / "script_ar_iq_v1.md").exists()
    manifest = loc.load_script_segments(segments_path)
    ep_cuts = bv.extract_episode_shot_cuts("iraq-digital-govt")
    ar_cues, en_cues, cue_rows = loc.compile_bilingual_captions_from_segments(manifest, shot_cuts=ep_cuts)
    assert len(ar_cues) >= 403 and len(ar_cues) == len(en_cues) == len(cue_rows)
    assert sum(1 for seg in manifest["segments"] if seg.get("kind") == "sdh") == 5
    assert sum(1 for c in ar_cues if "[" in c.text and "]" in c.text) == 5
    assert all(a.start_srt == e.start_srt and a.end_srt == e.end_srt for a, e in zip(ar_cues, en_cues))
    assert loc.EN_MAX_CPS == 17.0 and loc.AR_MAX_CPS == 17.0
    out_ar_srt, out_en_srt = tmp_path / "captions.ar.srt", tmp_path / "captions.en.srt"
    out_ar_vtt, out_en_vtt = tmp_path / "captions.ar.vtt", tmp_path / "captions.en.vtt"
    out_ar_srt.write_text(loc.format_srt(ar_cues), encoding="utf-8")
    out_en_srt.write_text(loc.format_srt(en_cues), encoding="utf-8")
    out_ar_vtt.write_text(loc.format_vtt(ar_cues), encoding="utf-8")
    out_en_vtt.write_text(loc.format_vtt(en_cues), encoding="utf-8")
    assert loc.compile_script_from_segments(manifest) == repo_ast_cache.get_text(script_path)
    assert out_ar_srt.read_text(encoding="utf-8") == repo_ast_cache.get_text(ep_dir / "captions" / "captions.ar.srt")
    assert out_en_srt.read_text(encoding="utf-8") == repo_ast_cache.get_text(ep_dir / "captions" / "captions.en.srt")
    assert "\u200f" in out_ar_srt.read_text(encoding="utf-8")
    assert out_ar_vtt.read_text(encoding="utf-8").startswith("WEBVTT") and out_en_vtt.read_text(
        encoding="utf-8"
    ).startswith("WEBVTT")
    assert not hasattr(loc, "_EVERGREEN_EN_BY_AR_KEY_PAIRS") and not hasattr(loc, "_CUE_TOKEN_INDEX_CACHE")
    fake_cue = loc.SubtitleCue(
        index=1,
        start_srt="00:00:00,000",
        end_srt="00:00:02,000",
        text="\u200fنص عربي غير موجود إطلاقاً في القائمة\u200f",
    )
    with pytest.raises(ValueError):
        loc.translate_cues_to_english([fake_cue], cue_map={})


def test_evergreen_dialect_and_mobile_title_seo_parity(repo_ast_cache):
    """Evergreen dialect rules, mobile title_en parity across 4 sources, and YouTube SEO tags <= 500 chars."""
    import importlib

    ep_dir = REPO_ROOT / "videos" / "iraq-digital-govt"
    ep_cfg = importlib.import_module("videos.iraq-digital-govt.episode_config")
    assert not hasattr(ep_cfg, "CANONICAL_EN_BY_AR_KEY_PAIRS")
    raw_segments = repo_ast_cache.get_text(ep_dir / "script_segments.json")
    assert "غوغل" not in raw_segments and "كوكل" in raw_segments
    assert "الدفع بواسطة كي أو غيرها" in raw_segments and "بوابة كي" not in raw_segments
    assert not re.search(r"(?<!ال)دفع بواسطة كي", raw_segments)
    from pipeline import qc_delivery

    for pat in qc_delivery._PREMATURE_PROMISE_PATTERNS:
        assert not re.search(pat, raw_segments)
    ep_json = repo_ast_cache.get_json(ep_dir / "episode.json")
    loc_manifest = repo_ast_cache.get_json(ep_dir / "localization_manifest.json")
    meta_md = repo_ast_cache.get_text(ep_dir / "metadata_seo.md")
    expected_title_en = "Iraq's Digital Economy Ministry: Iraq Pass or App Fees?"
    assert len(expected_title_en) <= 60
    assert ep_json["title_en"] == ep_cfg.LOCALIZED_TITLE_EN == loc_manifest["localized_title"] == expected_title_en
    assert expected_title_en in meta_md
    tags_match = re.search(r"`([^`\n]*Iraq Digital Economy Ministry[^`\n]*)`", meta_md)
    assert tags_match
    tags_line = tags_match.group(1).strip()
    assert len(tags_line) <= 500 and "غوغل" not in tags_line
    for required_tag in ("Stripe", "PayPal", "الذكاء الاصطناعي", "الأمن السيبراني", "مركز البيانات الوطني"):
        assert required_tag in tags_line


def test_media_selector_gates_audio_consolidation_and_episode_decoupling():
    """4K+1.25 media selector gates, currency denylist, canonical loudnorm/captions, and episode JSON decoupling."""
    from pipeline import audio_master, captions, media_selector, package_delivery
    from pipeline import sources_tool

    # 1. Media selector native 4K manifest floor + strict 8K constants + 1.25 aspect floor + foreign currency denylist
    assert media_selector.MIN_MANIFEST_NATIVE_WIDTH == 3840
    assert media_selector.MIN_MANIFEST_NATIVE_HEIGHT == 2160
    assert media_selector.STRICT_8K_NATIVE_WIDTH == 7680
    assert media_selector.STRICT_8K_NATIVE_HEIGHT == 4320
    assert media_selector.MIN_REMOTE_ASPECT >= 1.25
    assert any("benjamin franklin" in s for s in media_selector.EDITORIAL_DENYLIST_SUBSTRINGS)
    assert any("100 dollar bill" in s for s in media_selector.EDITORIAL_DENYLIST_SUBSTRINGS)
    assert any(rx.search("stack of $100 bills") for rx in media_selector.EDITORIAL_DENYLIST_REGEXES)
    # 2. Episode-scoped JSON decoupling for media_themes.json and sources_config.json
    ep_dir = REPO_ROOT / "videos" / "iraq-digital-govt"
    assert (ep_dir / "media_themes.json").is_file()
    assert (ep_dir / "sources_config.json").is_file()
    themes = media_selector.load_episode_theme_library()
    assert len(themes) == 146
    src_cfg = sources_tool.load_episode_sources_config()
    assert len(src_cfg["canonical_chapters"]) == len(sources_tool.CANONICAL_CHAPTERS)
    assert len(sources_tool.METADATA_CURATED_SPECS) >= 15
    # 3. Canonical loudness engine (-14.0 LUFS / -1.0 dBTP) & single caption end-seconds parser
    ln_p1 = audio_master._build_loudnorm_filter(print_format="json")
    assert ln_p1 == "loudnorm=I=-14.0:TP=-1.0:LRA=11:print_format=json"
    ln_p2 = audio_master._build_loudnorm_filter(
        measured_loudnorm={
            "input_i": "-18.2",
            "input_tp": "-2.1",
            "input_lra": "6.4",
            "input_thresh": "-28.5",
            "target_offset": "0.3",
        }
    )
    assert "measured_I=-18.2" in ln_p2 and ":linear=true" in ln_p2
    assert package_delivery.parse_subtitle_end_seconds is captions.parse_subtitle_end_seconds


def _write_test_wav(
    path: Path, *, channels: int = 2, rate: int = 48000, seconds: float = 1.0, silent: bool = True
) -> None:
    import math

    n_frames = int(rate * seconds)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        if silent:
            wf.writeframes(b"\x00\x00" * (n_frames * channels))
        else:
            samples = [int(12000 * math.sin(2.0 * math.pi * 440.0 * i / rate)) for i in range(n_frames)]
            if channels == 2:
                data = struct.pack(f"<{n_frames * 2}h", *[s for s in samples for _ in (0, 1)])
            else:
                data = struct.pack(f"<{n_frames}h", *samples)
            wf.writeframes(data)


def test_tts_mastering_runs_strictly_two_loudnorm_passes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, make_fake_subprocess_run
):
    """Mix builders omit loudnorm when tts_mastering=True so finalize_master runs strictly 2 passes."""
    voice_wav, music_wav, stereo_wav = tmp_path / "voice.wav", tmp_path / "music.wav", tmp_path / "stereo_48k.wav"
    _write_test_wav(voice_wav, channels=1, rate=24000, seconds=1.0, silent=True)
    _write_test_wav(music_wav, channels=2, rate=48000, seconds=1.0, silent=True)
    _write_test_wav(stereo_wav, channels=2, rate=48000, seconds=1.0, silent=False)
    has_soxr = audio_master.ffmpeg_supports_soxr()
    expected_resampler = "resampler=soxr" if has_soxr else "aresample=48000"
    mix_cmd = audio_master.build_mix_cmd(
        voice_wav, [], music_wav, -26.0, 3.0, tmp_path / "mix.wav", tts_mastering=True, use_soxr=has_soxr
    )
    mix_fg = mix_cmd[mix_cmd.index("-filter_complex") + 1]
    assert "highpass=f=80" in mix_fg and expected_resampler in mix_fg and "loudnorm=" not in mix_fg
    duck_cmd = audio_master.build_dynamic_ducked_mix_cmd(
        voice_wav, tmp_path / "duck.wav", duration=3.0, music_path=music_wav, tts_mastering=True, use_soxr=has_soxr
    )
    duck_fg = duck_cmd[duck_cmd.index("-filter_complex") + 1]
    assert "highpass=f=80" in duck_fg and expected_resampler in duck_fg and "loudnorm=" not in duck_fg
    duck_stereo = audio_master.build_dynamic_ducked_mix_cmd(
        stereo_wav, tmp_path / "duck_stereo.wav", duration=2.0, voice_pcm=True
    )
    assert "-f" not in duck_stereo and "s16le" not in duck_stereo
    fake_ln_json = json.dumps(
        {"input_i": "-17.2", "input_tp": "-1.5", "input_lra": "5.2", "input_thresh": "-27.4", "target_offset": "0.2"}
    )
    vid, sfx_wav, tl_json = tmp_path / "in.mp4", tmp_path / "whoosh.wav", tmp_path / "sfx.json"
    vid.write_bytes(b"mp4")
    audio_master.synthesize_sfx_wav("transition", sfx_wav, sample_rate=48000)
    tl_json.write_text(
        json.dumps({"sounds": [{"t": 0.2, "file": str(sfx_wav), "gain_db": -20.0, "preset": "transition"}]}),
        encoding="utf-8",
    )
    all_cmds: list[list[str]] = []
    fake_runner = make_fake_subprocess_run(stdout="3.0\n", stderr=fake_ln_json, record_cmds=all_cmds)
    monkeypatch.setattr(audio_master.subprocess, "run", fake_runner)
    monkeypatch.setattr(audio_master, "_run_cmd", lambda argv, **_kw: fake_runner(argv))
    monkeypatch.setattr(
        audio_master,
        "probe_media",
        lambda *_a, **_kw: {
            "duration": 3.0,
            "pix_fmt": "yuv420p",
            "color_space": "bt709",
            "video": {
                "width": 1920,
                "height": 1080,
                "fps": 60.0,
                "color_space": "bt709",
                "color_range": "tv",
                "pix_fmt": "yuv420p",
            },
            "format": {"duration": "3.0"},
        },
    )
    monkeypatch.setattr(audio_master, "_probe_audio_duration_safe", lambda *_a, **_kw: 3.0)
    monkeypatch.setattr(audio_master, "ffmpeg_supports_soxr", lambda *_a, **_kw: False)
    audio_master.finalize_master(
        vid,
        voice_wav,
        tmp_path / "final.mp4",
        timeline_path=tl_json,
        music_path=music_wav,
        tts_mastering=True,
        tension_ducking=True,
    )
    ln_cmds = [c for c in all_cmds if any("loudnorm=" in a for a in c)]
    assert (
        len(ln_cmds) == 2
        and any("print_format=json" in a for a in ln_cmds[0])
        and any("linear=true" in a for a in ln_cmds[1])
    )


def test_tts_stems_voice_pcm_cli_and_mla_stereo_wav(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """CLI forwards voice_pcm across stem call sites and MLA accepts stereo WAV with two-pass loudnorm."""
    import argparse

    vid, stereo_wav, raw_pcm = tmp_path / "in.mp4", tmp_path / "stereo_48k.wav", tmp_path / "voice.pcm"
    vid.write_bytes(b"mp4")
    _write_test_wav(stereo_wav, channels=2, rate=48000, seconds=1.0, silent=False)
    raw_pcm.write_bytes(b"\x00\x00" * 2400)
    stems_calls: list[dict] = []
    monkeypatch.setattr(
        build_video.audio_master,
        "export_dubbing_stems",
        lambda *_a, **kw: (
            stems_calls.append(dict(kw))
            or {"out_dir": tmp_path / "stems", "manifest_path": tmp_path / "stems" / "stems_manifest.json"}
        ),
    )
    ctx_base = {
        "ep_dist_dir": tmp_path,
        "ep_build_dir": tmp_path,
        "ep_stem": "test_ep",
        "ep_slug": "iraq-digital-govt",
        "episode_dir": tmp_path,
        "produced_video": None,
        "produced_has_audio": False,
        "temp_intermediates": [],
    }
    for fin_flag, prof_val, dur_val, out_name in (
        (False, None, 3.0, "stems1"),
        (True, "facebook-1080p60", None, "stems2"),
    ):
        args = argparse.Namespace(
            finalize=fin_flag,
            profile=prof_val,
            export_stems=True,
            master=False,
            render_8k=False,
            voice=str(raw_pcm),
            video=str(vid),
            out=None,
            stems_dir=str(tmp_path / out_name),
            timeline=None,
            music=None,
            audio_duration=dur_val,
            standard="youtube",
            codec="h264",
            voice_pcm=True,
            tts_mastering=fin_flag,
        )
        build_video._handle_finalize_and_stems(args, argparse.ArgumentParser(), dict(ctx_base))
    assert len(stems_calls) == 2 and all(c.get("voice_pcm") is True for c in stems_calls)
    fake_ln_json = json.dumps(
        {"input_i": "-17.2", "input_tp": "-1.5", "input_lra": "5.2", "input_thresh": "-27.4", "target_offset": "0.2"}
    )
    mla_cmds: list[list[str]] = []
    monkeypatch.setattr(
        audio_master.subprocess,
        "run",
        lambda argv, **_kw: (
            mla_cmds.append(list(argv)) or subprocess.CompletedProcess(argv, 0, stdout="1.0\n", stderr=fake_ln_json)
        ),
    )
    mla_res = audio_master.export_mla_audio_track(
        stereo_wav, tmp_path / "mla_en.m4a", dub_lang="en", voice_pcm=True, tts_mastering=True
    )
    assert mla_res["two_pass_loudnorm"] is True and any(str(stereo_wav) in c for c in mla_cmds)


@pytest.mark.requires_ffmpeg
def test_live_ffmpeg_silence_and_dubbing_stems_duration(tmp_path: Path):
    """When ffmpeg/ffprobe are installed, live finalize handles silence and stems preserve exact 4.0s duration."""
    voice_wav, sfx_wav = tmp_path / "voice.wav", tmp_path / "whoosh.wav"
    _write_test_wav(voice_wav, channels=1, rate=24000, seconds=1.0, silent=True)
    audio_master.synthesize_sfx_wav("transition", sfx_wav, sample_rate=48000)
    real_vid, real_out = tmp_path / "real_vid.mp4", tmp_path / "real_silent_out.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=black:s=320x180:r=30:d=2",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(real_vid),
        ],
        check=True,
        capture_output=True,
        timeout=30,
    )
    audio_master.finalize_master(real_vid, voice_wav, real_out, tts_mastering=True)
    loud = audio_master.measure_loudness(real_out)
    assert loud["is_silent"] is True or float(loud["true_peak_dbtp"]) <= -1.0
    tone_voice, tone_music = tmp_path / "tone_voice.wav", tmp_path / "tone_music.wav"
    _write_test_wav(tone_voice, channels=2, rate=48000, seconds=4.0, silent=False)
    _write_test_wav(tone_music, channels=2, rate=48000, seconds=4.0, silent=False)
    stem_res = audio_master.export_dubbing_stems(
        tone_voice,
        tmp_path / "live_stems",
        sounds=[
            {"t": 0.2, "file": str(sfx_wav), "gain_db": -20.0, "preset": "transition"},
            {"t": 0.9, "file": str(sfx_wav), "gain_db": -20.0, "preset": "transition"},
        ],
        music_path=tone_music,
        duration=4.0,
    )
    for stem_id in ("dialogue_ar_iq", "sfx_bus_48khz", "me_stem_48khz"):
        assert abs(float(stem_res["manifest"]["stems"][stem_id]["duration_s"]) - 4.0) <= 0.05


def test_bt709_color_range_conversion_and_strict_tv_enforcement(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, make_bt709_mp4, make_ffprobe_payload
):
    """Chapter concat converts full-range BT.709 -> tv, and qc_local/verify_master_export enforce tv-only color_range.
    """
    from pipeline import localization_and_publish as loc

    cmd_deliv = audio_master.build_concat_chapters_cmd(
        ["ch1.mp4", "ch2.mp4"],
        "out.mp4",
        durations=[5.0, 5.0],
        delivery=True,
        input_color_space="bt709",
        input_color_range="pc",
    )
    fg_deliv = cmd_deliv[cmd_deliv.index("-filter_complex") + 1]
    assert "in_range=full:out_color_matrix=bt709:out_range=tv" in fg_deliv and "range=tv" in fg_deliv
    cmd_mezz = audio_master.build_concat_chapters_cmd(
        ["ch1.mp4"],
        "mezz.mkv",
        mezzanine_codec="ffv1",
        delivery=False,
        input_color_space="bt709",
        input_color_range="pc",
    )
    assert "in_range=full:out_color_matrix=bt709:out_range=tv" in cmd_mezz[cmd_mezz.index("-vf") + 1]
    captured_cmd: list[str] = []
    monkeypatch.setattr(
        audio_master, "probe_media", lambda *_a, **_kw: {"video": {"color_space": "bt709", "color_range": "pc"}}
    )
    monkeypatch.setattr(
        audio_master.subprocess,
        "run",
        lambda argv, **_kw: captured_cmd.extend(argv) or subprocess.CompletedProcess(argv, 0, stdout="", stderr=""),
    )
    audio_master.concat_chapters_mezzanine([tmp_path / "ch1.mp4"], tmp_path / "out_cat.mp4", delivery=True)
    assert any("in_range=full:out_color_matrix=bt709:out_range=tv" in str(a) for a in captured_cmd)

    def _probe(color_range, *, hevc: bool = True):
        return make_ffprobe_payload(
            7680 if hevc else 1920,
            4320 if hevc else 1080,
            186 if hevc else 42,
            25000000 if hevc else 10000000,
            hevc=hevc,
            color_range=color_range,
            duration="60.0",
            avg_frame_rate="60/1",
            audio_channels=2,
            format_bitrate_bps=25400000 if hevc else 10256000,
        )

    for bad_cr in (None, "", "unknown", "pc"):
        for hevc, prof in ((True, "youtube-8k60"), (False, "facebook-1080p60")):
            res = qc_local.evaluate_export_media(_probe(bad_cr, hevc=hevc), profile=prof)
            assert res["ok"] is False and res["checks"]["color_range"]["ok"] is False
    for hevc, prof in ((True, "youtube-8k60"), (False, "facebook-1080p60")):
        ok_res = qc_local.evaluate_export_media(_probe("tv", hevc=hevc), profile=prof)
        assert (
            ok_res["ok"] is True
            and ok_res["checks"]["color_range"]["ok"] is True
            and ok_res["checks"]["color_bt709"]["ok"] is True
        )
    dummy_mp4 = tmp_path / "master_8k.mp4"
    dummy_mp4.write_bytes(make_bt709_mp4())
    _valid_kf_json = json.dumps({"packets": [{"flags": "K_"}, {"flags": "__"}]})
    monkeypatch.setattr(
        loc._qc_core,
        "measure_loudness",
        lambda *_a, **_kw: {
            "integrated_lufs": -14.0,
            "true_peak_dbtp": -1.5,
            "lra_lu": 6.5,
            "short_term_max_lufs": -11.0,
            "lra_applicable": True,
            "parsed": True,
        },
    )
    for cr, exp_ok in ((None, False), ("", False), ("unknown", False), ("pc", False), ("tv", True)):
        probe_payload = _probe(cr)
        monkeypatch.setattr(
            loc.subprocess,
            "run",
            lambda argv, _p=probe_payload, **_kw: subprocess.CompletedProcess(
                argv, 0, stdout=_valid_kf_json if any("packet=" in str(a) for a in argv) else json.dumps(_p), stderr=""
            ),
        )
        rep = loc.verify_master_export(dummy_mp4, profile="youtube-8k60")
        assert rep["passed"] is exp_ok and rep["checks"]["color_bt709"]["ok"] is exp_ok
        if exp_ok:
            assert rep["checks"]["color_bt709"]["color_range"] == "tv"


def test_sdr_bt709_export_profile_contract_and_libx265_guard(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """8-bit SDR ITU-R BT.709 mastering contract with zero HDR10/BT.2100-3 leakage and libx265 guard."""
    yt_sdr = audio_master.get_export_profile("youtube-8k60")
    assert yt_sdr["color_standard"] == "ITU-R BT.709" and yt_sdr["video_codec"] == "libx265"
    assert yt_sdr["video_profile"] == "main" and yt_sdr["ffprobe_profile"] == "Main"
    assert yt_sdr["pix_fmt"] == "yuv420p" and yt_sdr["video_tag"] == "hvc1"
    assert (yt_sdr["color_primaries"], yt_sdr["color_space"], yt_sdr["color_trc"], yt_sdr["color_range"]) == (
        "bt709",
        "bt709",
        "bt709",
        "tv",
    )
    assert "hdr" not in yt_sdr
    fb = audio_master.get_export_profile("facebook-1080p60")
    assert fb["video_codec"] == "libx264" and fb["pix_fmt"] == "yuv420p" and fb["video_tag"] == "avc1"
    assert (fb["color_primaries"], fb["color_space"], fb["color_trc"]) == ("bt709", "bt709", "bt709")
    cmd_yt = audio_master.build_export_profile_cmd(
        "in.mp4", "out_yt.mp4", "youtube-8k60", input_color_space="bt709", input_color_range="pc"
    )
    vf_yt = cmd_yt[cmd_yt.index("-vf") + 1]
    assert "zscale=" not in vf_yt and "tonemap=" not in vf_yt and "format=yuv420p" in vf_yt
    assert "out_color_matrix=bt709:out_range=tv" in vf_yt and "in_range=full" in vf_yt
    assert cmd_yt[cmd_yt.index("-c:v") + 1] == "libx265"
    assert cmd_yt[cmd_yt.index("-profile:v") + 1] == "main" and cmd_yt[cmd_yt.index("-tag:v") + 1] == "hvc1"
    x265_yt = cmd_yt[cmd_yt.index("-x265-params") + 1]
    assert all(
        t in x265_yt for t in ("colorprim=bt709", "transfer=bt709", "colormatrix=bt709", "range=limited", "aud=1")
    )
    for forbidden in ("hdr10=1", "master-display=", "max-cll=", "dhdr10-info=", "bt2020", "smpte2084"):
        assert forbidden not in x265_yt
    for removed_fn in ("ffmpeg_supports_zscale", "ffmpeg_supports_tonemap", "BT2100_3_STANDARD", "ACES_2_0_STANDARD"):
        assert not hasattr(audio_master, removed_fn)
    dummy_in = tmp_path / "in.mp4"
    dummy_in.write_bytes(b"mp4")
    with monkeypatch.context() as mp:
        mp.setattr(audio_master, "ffmpeg_supports_libx265", lambda **_kw: False)
        with pytest.raises(RuntimeError, match="libx265"):
            audio_master.export_for_profile(dummy_in, tmp_path / "no_x265.mp4", "youtube-8k60")
    assert "SMPTE ST 2067-204" in audio_master.EXCLUDED_DELIVERY_STANDARDS
    assert "ITU-R BS.2076-3" in audio_master.EXCLUDED_DELIVERY_STANDARDS
    assert audio_master.OPTIMAL_MASTERING_STACK["youtube_8k60"]["color_standard"] == "ITU-R BT.709"
    assert audio_master.OPTIMAL_MASTERING_STACK["youtube_8k60"]["profile"] == "Main"
    assert audio_master.OPTIMAL_MASTERING_STACK["youtube_8k60"]["pix_fmt"] == "yuv420p"
    assert audio_master.OPTIMAL_MASTERING_STACK["audio"]["loudness_lufs"] == -14.0
    assert audio_master.OPTIMAL_MASTERING_STACK["audio"]["true_peak_dbtp"] == -1.0
    assert audio_master.DUBBING_STEM_SAMPLE_RATE == 48000 and audio_master.DUBBING_STEM_BIT_DEPTH == 24


@pytest.mark.requires_ffmpeg_libx265
def test_empirical_sdr_bt709_hevc_and_h264_ffmpeg_encode(tmp_path: Path):
    """Empirical 1-second FFmpeg encode + ffprobe + QC verification for YouTube HEVC & Facebook H.264 SDR."""
    yt_sdr, fb = audio_master.get_export_profile("youtube-8k60"), audio_master.get_export_profile("facebook-1080p60")

    def _run_ff(cmd: list[str], *, timeout: int = 60) -> None:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        assert proc.returncode == 0, f"ffmpeg failed (rc={proc.returncode}):\n{proc.stderr}"

    src_sdr = tmp_path / "src_bt709.mp4"
    _run_ff(
        [
            "ffmpeg",
            "-hide_banner",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=s=320x180:r=60:d=1",
            "-f",
            "lavfi",
            "-i",
            "sine=f=440:r=48000:d=1",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            "-colorspace",
            "bt709",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-color_range",
            "tv",
            "-c:a",
            "aac",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-shortest",
            str(src_sdr),
        ],
        timeout=30,
    )
    vf = audio_master._build_video_filter_chain(
        width=320, height=180, fps=60, pix_fmt="yuv420p", input_color_range="tv"
    )
    assert "zscale=" not in vf and "tonemap=" not in vf
    common_tail = [
        "-pix_fmt",
        "yuv420p",
        *audio_master.BT709_COLOR_FLAGS,
        "-c:a",
        "aac",
        "-profile:a",
        "aac_low",
        "-ar",
        "48000",
        "-ac",
        "2",
        "-use_editlist",
        "0",
        "-movflags",
        "+faststart+negative_cts_offsets",
        "-shortest",
    ]
    for out_name, v_args, profile, exp_tuple, qc_keys in (
        (
            "out_yt_bt709_hevc.mp4",
            audio_master._build_x265_video_args(preset="ultrafast", gop_frames=120, spec=yt_sdr, crf=28),
            "youtube",
            ("hevc", "hvc1", "Main", None, "yuv420p"),
            ("video_codec", "video_codec_tag", "video_profile", "pix_fmt", "color_bt709", "color_range"),
        ),
        (
            "out_fb_sdr.mp4",
            audio_master._build_x264_video_args(preset="veryfast", gop_frames=120, spec=fb, crf=24),
            "facebook",
            ("h264", "avc1", "High", 42, "yuv420p"),
            ("video_codec", "video_codec_tag", "video_profile", "video_level", "pix_fmt", "color_bt709", "color_range"),
        ),
    ):
        out_p = tmp_path / out_name
        _run_ff(["ffmpeg", "-hide_banner", "-y", "-i", str(src_sdr), "-vf", vf, *v_args, *common_tail, str(out_p)])
        probe = json.loads(
            subprocess.check_output(
                ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(out_p)], text=True, timeout=15
            )
        )
        v_st = next(s for s in probe["streams"] if s["codec_type"] == "video")
        assert (v_st["codec_name"], v_st["codec_tag_string"], v_st["profile"], v_st["pix_fmt"]) == (
            exp_tuple[0],
            exp_tuple[1],
            exp_tuple[2],
            exp_tuple[4],
        )
        if exp_tuple[3] is not None:
            assert v_st["level"] == exp_tuple[3]
        assert (
            v_st["color_primaries"],
            v_st["color_space"],
            v_st["color_transfer"],
            v_st["color_range"],
            v_st["field_order"],
        ) == ("bt709", "bt709", "bt709", "tv", "progressive")
        qc = qc_local.evaluate_export_media(probe, profile=profile, check_bitrate=False)
        assert all(qc["checks"][k]["ok"] for k in qc_keys)


def test_optimal_mastering_stack_and_export_profile_cmds(tmp_path):
    """OPTIMAL_MASTERING_STACK and canonical YouTube 8K60 HEVC / Facebook 1080p60 H.264 export commands."""
    stack = audio_master.OPTIMAL_MASTERING_STACK
    yt, fb = stack["youtube_8k60"], stack["facebook_1080p60"]
    assert (yt["preferred_codecs"], yt["upload_codec"], yt["upload_encoder"], yt["codec_hevc"]) == (
        ("hevc",),
        "hevc",
        "libx265",
        "libx265",
    )
    assert "prores" in str(yt["optional_mezzanine_codec"]).lower()
    assert (fb["upload_codec"], fb["upload_encoder"], fb["profile"], fb["level"], fb["bitrate_mbps_range"]) == (
        "h264",
        "libx264",
        "High",
        "4.2",
        (10, 12),
    )
    assert (
        stack["images"]["clips_format"],
        stack["images"]["thumbnails_format"],
        stack["images"]["youtube_thumbnail_size"],
        stack["images"]["facebook_thumbnail_size"],
    ) == ("PNG", "PNG", (3840, 2160), (1920, 1080))
    cs = stack["contrast_and_safe_zones"]
    assert (
        cs["wcag_2_2_aa_min_ratio"],
        cs["apca_body_min_lc"],
        cs["apca_large_title_min_lc"],
        cs["safe_margin_standards"],
        cs["safe_width_frac"],
    ) == (4.5, 60.0, 45.0, ("EBU R95", "SMPTE ST 2046-1"), 0.80)
    assert (
        stack["audio"]["loudness_standards"],
        stack["audio"]["speech_to_sfx_standard"],
        stack["audio"]["min_speech_to_sfx_separation_db"],
    ) == (("ITU-R BS.1770-6", "EBU R128"), "WCAG 2.2 SC 1.4.7", 20.0)
    assert (stack["captions"]["formats"], stack["captions"]["ttml_ready"], stack["captions"]["ttml_version"]) == (
        ("SRT", "WebVTT", "TTML 1.0"),
        True,
        "TTML 1.0",
    )
    hevc_spec = audio_master.get_export_profile("youtube-8k60")
    assert (
        hevc_spec["video_codec"],
        hevc_spec["codec_name"],
        hevc_spec["video_tag"],
        hevc_spec["pix_fmt"],
        hevc_spec["color_standard"],
    ) == ("libx265", "hevc", "hvc1", "yuv420p", "ITU-R BT.709")
    assert audio_master.get_export_profile("youtube-h265")["name"] == "youtube-8k60"
    assert build_video._plate_resolution_for_mode("preview", profile="youtube-8k60") == "8k"
    with pytest.raises(ValueError, match="Unsupported video_codec"):
        audio_master.get_export_profile("youtube-8k60", video_codec="av1")
    with pytest.raises(ValueError):
        audio_master.get_export_profile("youtube-8k60-av1")
    cmd_hevc_str = " ".join(
        audio_master.build_export_profile_cmd(
            tmp_path / "in.mp4",
            tmp_path / "out_hevc.mp4",
            "youtube-8k60",
            has_audio=False,
            input_color_space="bt709",
            input_color_range="tv",
        )
    )
    for tok in ("-c:v libx265", "-profile:v main", "-tag:v hvc1", "-colorspace bt709"):
        assert tok in cmd_hevc_str
    for absent in ("master-display=", "max-cll=", "zscale="):
        assert absent not in cmd_hevc_str
    fb_spec = audio_master.get_export_profile("facebook-1080p60")
    assert (
        fb_spec["video_codec"],
        fb_spec["codec_name"],
        fb_spec["ffprobe_profile"],
        fb_spec["video_level"],
        fb_spec["pix_fmt"],
    ) == ("libx264", "h264", "High", "4.2", "yuv420p")
    assert (fb_spec["video_bitrate_mbps"], fb_spec["maxrate_mbps"]) == (10, 12)
    cmd_fb_str = " ".join(
        audio_master.build_export_profile_cmd(
            tmp_path / "in.mp4",
            tmp_path / "out_fb.mp4",
            "facebook-1080p60",
            has_audio=False,
            input_color_space="bt709",
            input_color_range="tv",
        )
    )
    assert "-c:v libx264" in cmd_fb_str and "-tag:v avc1" in cmd_fb_str


def test_ttml10_rtl_en_rendering_and_qc_validation(tmp_path):
    """YouTube-compatible TTML 1.0 XML rendering with RTL BiDi isolates and language-aware fonts."""
    cues = [
        {"start": 0.0, "end": 2.5, "lines": ["التحول الرقمي 2026 في العراق"]},
        {"start": 2.7, "end": 5.0, "lines": ["نظام الدفع الإلكتروني ISO 20022"]},
    ]
    xml_text = captions.write_ttml(cues, tmp_path / "captions.ar.ttml", language="ar").read_text(encoding="utf-8")
    assert captions.TTML_1_0_NAMESPACE in xml_text and 'tts:direction="rtl"' in xml_text
    assert 'tts:fontFamily="Noto Kufi Arabic, sans-serif"' in xml_text
    assert captions.RLM in xml_text and captions.LRI in xml_text and captions.PDI in xml_text
    ttml_qc = qc_local.validate_ttml_xml(xml_text, require_rtl_marks=True)
    assert ttml_qc["ok"] is True and ttml_qc["cue_count"] == 2 and ttml_qc["ttml_version"] == "TTML 1.0"
    assert (
        qc_local.validate_ttml_xml(
            captions.render_ttml_xml(cues, language="ar", apply_rtl=False), require_rtl_marks=True
        )["ok"]
        is False
    )
    en_xml = captions.render_ttml_xml([{"start": 0.0, "end": 2.0, "lines": ["Digital Iraq 2026"]}], language="en")
    assert 'tts:direction="ltr"' in en_xml and "Noto Kufi Arabic" not in en_xml and "Inter" in en_xml
    assert qc_local.validate_ttml_xml(en_xml, require_rtl_marks=False)["ok"] is True


def test_nextgen_mastering_stack_and_hevc_defaults_headless(tmp_path, monkeypatch, write_files):
    """OPTIMAL_MASTERING_STACK covers SDR BT.709 HEVC/JXL/AVIF + TTML 1.0, and CLI/API defaults use HEVC."""
    stack = audio_master.OPTIMAL_MASTERING_STACK
    yt = stack["youtube_8k60"]
    assert (yt["color_standard"], yt["pix_fmt"], yt["upload_codec"], yt["upload_encoder"]) == (
        "ITU-R BT.709",
        "yuv420p",
        "hevc",
        "libx265",
    )
    assert "experimental_codecs" not in yt
    assert (
        stack["images"]["clips_format"],
        stack["images"]["thumbnails_format"],
        stack["images"]["experimental_formats"],
    ) == ("PNG", "PNG", ("JXL", "AVIF"))
    assert (
        stack["contrast_and_safe_zones"]["wcag_3_0_working_draft"] is True
        and stack["contrast_and_safe_zones"]["apca_fluent_body_min_lc"] == 75.0
    )
    assert stack["audio"]["delivery_codec"] == "AAC-LC 48 kHz" and "Opus" in stack["audio"]["youtube_verified_codecs"]
    assert any("Eclipsa Audio" in c for c in stack["audio"]["youtube_verified_codecs"])
    assert (stack["captions"]["ttml_version"], stack["captions"]["ttml_namespace"]) == (
        "TTML 1.0",
        "http://www.w3.org/ns/ttml",
    )
    assert not hasattr(build_video, "resolve_aces2_color_transform")
    cmd_hevc = audio_master.build_export_profile_cmd(
        tmp_path / "in.mp4",
        tmp_path / "out_hevc.mp4",
        "youtube-8k60",
        has_audio=False,
        input_color_space="bt709",
        input_color_range="tv",
    )
    assert "-c:v" in cmd_hevc and cmd_hevc[cmd_hevc.index("-c:v") + 1] == "libx265"
    x265_params = cmd_hevc[cmd_hevc.index("-x265-params") + 1]
    assert all(
        tok in x265_params
        for tok in ("colorprim=bt709", "transfer=bt709", "colormatrix=bt709", "range=limited", "chromaloc=0")
    )
    bv_parser, am_parser = build_video._build_cli_parser(), audio_master.build_arg_parser()
    assert bv_parser.parse_args([]).codec == "hevc" and "VP9 check" not in bv_parser.format_help()
    assert am_parser.parse_args(["finalize", "--video", "v.mp4", "--voice", "a.wav", "--out", "o.mp4"]).codec is None
    fin_fb = am_parser.parse_args(
        ["finalize", "--video", "v.mp4", "--voice", "a.wav", "--out", "o.mp4", "--profile", "facebook-1080p60"]
    )
    assert fin_fb.codec is None and fin_fb.profile == "facebook-1080p60"
    captured_codecs: list[tuple[str | None, str]] = []
    monkeypatch.setattr(
        audio_master,
        "_run_finalize_pipeline",
        lambda _v, _a, _o, **kw: captured_codecs.append((kw.get("profile"), str(kw.get("codec")))),
    )
    write_files({"v.mp4": b"v", "a.wav": b"a"})
    vid_f, wav_f = tmp_path / "v.mp4", tmp_path / "a.wav"
    audio_master.finalize_master(
        vid_f, wav_f, tmp_path / "out_default.mp4", auto_discover_timeline=False, tension_ducking=False
    )
    audio_master.finalize_master(
        vid_f,
        wav_f,
        tmp_path / "out_fb.mp4",
        profile="facebook-1080p60",
        codec=None,
        auto_discover_timeline=False,
        tension_ducking=False,
    )
    assert captured_codecs == [(None, "hevc"), ("facebook-1080p60", "h264")]


@pytest.mark.parametrize(("codec", "tag", "exp_pass"), [("hevc", "hvc1", True), ("av1", "av01", False)])
def test_verify_master_export_codecs_audio_readiness_and_ttml10(
    tmp_path, monkeypatch, make_bt709_mp4, make_ffprobe_payload, codec, tag, exp_pass
):
    """verify_master_export accepts HEVC Main 8K60 SDR, rejects AV1, and audio/TTML readiness hold."""
    dummy_media = tmp_path / "master.mp4"
    dummy_media.write_bytes(make_bt709_mp4(b"hvc1"))
    kf_json = json.dumps({"packets": [{"flags": "K_"}, {"flags": "__"}]})
    ok_loud = {
        "integrated_lufs": -14.0,
        "true_peak_dbtp": -1.5,
        "lra_lu": 6.5,
        "short_term_max_lufs": -11.0,
        "lra_applicable": True,
        "parsed": True,
    }
    monkeypatch.setattr(lap._qc_core, "measure_loudness", lambda *_a, **_kw: dict(ok_loud))
    probe = make_ffprobe_payload(
        7680,
        4320,
        186,
        80000000,
        hevc=True,
        codec_name=codec,
        codec_tag_string=tag,
        profile="Main",
        duration="60.0",
        avg_frame_rate="60/1",
        audio_channels=2,
        format_tags={},
        format_bitrate_bps=80384000,
    )
    monkeypatch.setattr(
        lap.subprocess,
        "run",
        lambda argv, **_kw: subprocess.CompletedProcess(
            argv, 0, stdout=kf_json if any("packet=" in str(a) for a in argv) else json.dumps(probe), stderr=""
        ),
    )
    rep = lap.verify_master_export(dummy_media, profile="auto" if exp_pass else "youtube-8k60")
    assert rep["passed"] is exp_pass
    assert (
        (rep["profile"] == "youtube-8k60" and rep["checks"]["color_bt709"]["ok"] is True)
        if exp_pass
        else (rep["checks"]["video_codec"]["ok"] is False)
    )
    if exp_pass:
        aud = audio_master.detect_youtube_audio_codec_readiness(which_fn=lambda _b: None)
        assert (
            aud["canonical_delivery_codec"],
            aud["canonical_delivery_bitrate"],
            aud["multichannel_stems_required"],
            aud["mandatory_platform_fallback"],
        ) == ("AAC-LC 48 kHz", "384k", False, "AAC-LC 48 kHz")
        assert not hasattr(audio_master, "resolve_delivery_audio_codec") and not hasattr(
            audio_master, "detect_" + "xhe_" + "aac_support"
        )
        assert captions.TTML_1_0_NAMESPACE == "http://www.w3.org/ns/ttml"
        xml_ttml = captions.render_ttml_xml(
            [{"start": 0.0, "end": 2.4, "lines": ["المعيار W3C TTML 1.0 في 2026"]}], language="ar"
        )
        assert all(
            tok in xml_ttml
            for tok in (
                "http://www.w3.org/ns/ttml",
                'tts:unicodeBidi="embed"',
                'tts:origin="10% 75%"',
                'tts:extent="80% 15%"',
            )
        )
        qc_ttml = qc_local.validate_ttml_xml(xml_ttml, require_rtl_marks=True)
        assert qc_ttml["ok"] is True and qc_ttml["ttml_version"] == "TTML 1.0"


def _fake_ffmpeg_stems_subprocess(argv, **_kw):
    cmd = [str(x) for x in argv]
    prog = Path(cmd[0]).name if cmd else ""
    if prog == "ffprobe":
        assert "--" not in cmd, f"ffprobe rejects '--' option separator: {cmd}"
        if "json" in cmd:
            payload = {
                "streams": [
                    {
                        "codec_name": audio_master.DUBBING_STEM_CODEC,
                        "sample_rate": str(audio_master.DUBBING_STEM_SAMPLE_RATE),
                        "channels": audio_master.DUBBING_STEM_CHANNELS,
                        "bits_per_raw_sample": str(audio_master.DUBBING_STEM_BIT_DEPTH),
                        "duration": "0.25",
                    }
                ],
                "format": {"duration": "0.25"},
            }
            return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(payload), stderr="")
        return subprocess.CompletedProcess(cmd, 0, stdout="0.25\n", stderr="")
    if "-f" in cmd and "null" in cmd:
        ln_json = json.dumps(
            {
                "input_i": "-14.0",
                "input_tp": "-1.5",
                "input_lra": "4.0",
                "input_thresh": "-24.0",
                "target_offset": "0.0",
            }
        )
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr=ln_json)
    if cmd and cmd[-1].endswith(".wav"):
        out_wav = Path(cmd[-1])
        out_wav.parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(out_wav), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(3)
            wf.setframerate(48000)
            wf.writeframes(b"\x00" * (480 * 2 * 3))
    return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")


def test_hevc_8k60_sdr_routing_and_qc_core_encoding_enforcement(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """HEVC Main BT.709 SDR routing, bitrates, and qc_core.evaluate_export_encoding enforcement."""
    monkeypatch.setattr(audio_master, "probe_media", lambda *_a, **_kw: {"video": {"fps": 60.0}})
    enc_cmd = audio_master.build_encode_cmd(
        tmp_path / "in.mp4",
        tmp_path / "audio.wav",
        tmp_path / "enc_hevc.mp4",
        "hevc",
        16,
        "slow",
        10.0,
        profile=None,
    )
    enc_str = " ".join(enc_cmd)
    for req in (
        "-c:v libx265",
        "-profile:v main",
        "-tag:v hvc1",
        "-pix_fmt yuv420p",
        "-color_primaries bt709",
        "-color_trc bt709",
        "-tune animation",
        "deblock=1,1",
        "aud=1",
    ):
        assert req in enc_str
    for forbidden in ("hdr10=1", "master-display=", "max-cll=", "main10", "yuv420p10le", "bt2020", "smpte2084"):
        assert forbidden not in enc_str
    fin_args = audio_master.build_arg_parser().parse_args(
        ["finalize", "--video", "in.mp4", "--voice", "a.wav", "--out", "out.mp4", "--codec", "hevc"]
    )
    assert fin_args.codec == "hevc"
    yt_sdr = audio_master.EXPORT_PROFILES["youtube-8k60"]
    assert (yt_sdr["video_bitrate"], yt_sdr["maxrate"], yt_sdr["bufsize"]) == ("80M", "120M", "240M")
    assert yt_sdr["qc_max_bitrate_mbps"] == 132.0 and "youtube-8k60-sdr" not in audio_master.EXPORT_PROFILES
    bv_opts = {opt for act in build_video._build_cli_parser()._actions for opt in act.option_strings}
    assert "--aces2-lut" not in bv_opts and "--hdr-transfer" not in bv_opts
    ok_vid = {
        "codec_type": "video",
        "codec_name": "hevc",
        "codec_tag_string": "hvc1",
        "profile": "Main",
        "level": 186,
        "pix_fmt": "yuv420p",
        "field_order": "progressive",
        "width": 7680,
        "height": 4320,
        "r_frame_rate": "60/1",
        "avg_frame_rate": "60/1",
        "sample_aspect_ratio": "1:1",
        "display_aspect_ratio": "16:9",
        "chroma_location": "left",
        "color_space": "bt709",
        "color_primaries": "bt709",
        "color_transfer": "bt709",
        "color_range": "tv",
        "bit_rate": str(80_000_000),
        "duration": "10.0",
    }
    ok_au = {
        "codec_type": "audio",
        "codec_name": "aac",
        "profile": "LC",
        "sample_rate": "48000",
        "channels": 2,
        "bit_rate": "384000",
        "duration": "10.0",
    }
    ok_hevc_probe = {"streams": [ok_vid, ok_au], "format": {"duration": "10.0", "bit_rate": str(80_384_000)}}
    assert qc_core.evaluate_export_encoding("youtube-8k60", ok_vid, ok_au)[1]["ok"] is True
    assert (
        qc_core.evaluate_export_encoding("youtube-8k60", {**ok_vid, "codec_tag_string": "hev1"}, ok_au)[1]["ok"]
        is False
    )
    assert (
        qc_core.evaluate_export_encoding(
            "youtube-8k60",
            {**ok_vid, "color_primaries": "bt2020", "color_space": "bt2020nc", "color_transfer": "smpte2084"},
            ok_au,
        )[1]["ok"]
        is False
    )
    assert (
        qc_core.evaluate_export_encoding(
            "youtube-8k60", {**ok_vid, "profile": "Main 10", "pix_fmt": "yuv420p10le"}, ok_au
        )[1]["ok"]
        is False
    )
    ok_fb_vid = {
        **ok_vid,
        "codec_name": "h264",
        "codec_tag_string": "avc1",
        "profile": "High",
        "level": 42,
        "width": 1920,
        "height": 1080,
        "bit_rate": str(10_000_000),
    }
    assert qc_core.evaluate_export_encoding("facebook-1080p60", ok_fb_vid, ok_au)[1]["ok"] is True
    assert not hasattr(audio_master, "verify_export_profile") and not hasattr(qc_core, "probe_frame0_hdr_side_data")
    _, ver_res = qc_core.evaluate_export_encoding(
        ok_hevc_probe,
        profile="youtube-8k60",
        keyframe_info={"keyframe_indices": [0, 120, 240], "max_gop_frames": 120, "keyframe_count": 3},
        container_info={"fast_start": True, "edit_list": False, "colr_bt709_limited": True},
    )
    assert ver_res["ok"] is True
    assert all(
        ver_res["checks"][k]["ok"]
        for k in (
            "color_bt709",
            "gop_interval",
            "container_fast_start",
            "container_no_edit_list",
            "container_colr_bt709",
        )
    )


def test_verify_master_cli_cadence_and_c2pa_jumbf_stripping(tmp_path: Path, repo_ast_cache):
    """--verify-master flag, 8K60 cadence checklist, and C2PA JUMBF strip vs preserve policies."""
    loc_cmd = build_video.build_localization_cmd(verify_master_video=tmp_path / "master.mp4")
    assert "--verify-master" in loc_cmd and "--verify-vp9" not in loc_cmd and not hasattr(lap, "verify_vp9_4k60")
    assert not any("--verify-vp9" in opt for act in lap.build_cli()._actions for opt in act.option_strings)
    cadence_data = repo_ast_cache.get_json(REPO_ROOT / "videos" / "iraq-digital-govt" / "analytics_cadence.json")
    assert "private_upload_8k60_checklist" in cadence_data and "private_upload_vp9_8k60_checklist" not in cadence_data
    assert cadence_data["publishing_cadence"]["long_form"]["export_profiles"]["youtube-8k60"]["bufsize"] == "240M"
    png_c2pa = tmp_path / "frame_c2pa.png"
    cabx_data = b"c2pa.claim"
    png_c2pa.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + struct.pack(">I", len(cabx_data))
        + b"caBX"
        + cabx_data
        + struct.pack(">I", 0)
        + struct.pack(">I", 0)
        + b"IEND"
        + struct.pack(">I", 0)
    )
    assert package_delivery.inspect_c2pa_jumbf(png_c2pa)["has_c2pa"] is True
    for policy, extra_args, list_key, exp_has in (
        ("strip", [], "stripped_files", False),
        ("preserve", ["--c2pa-policy", "preserve"], "preserved_files", True),
    ):
        out_dir = tmp_path / f"pkg_{policy}"
        package_delivery.main(["--out", str(out_dir), "--allow-missing-masters", *extra_args, "--files", str(png_c2pa)])
        m = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
        assert m["c2pa_audit"]["policy"] == policy and "frame_c2pa.png" in m["c2pa_audit"][list_key]
        assert package_delivery.inspect_c2pa_jumbf(out_dir / "frame_c2pa.png")["has_c2pa"] is exp_has


def test_dubbing_stems_raw_pcm_and_single_bed_wcag_ducking(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """export_dubbing_stems supports raw 24 kHz PCM for both voices; build_mix_cmd enforces WCAG -20 dB."""
    import shutil as _shutil

    pcm_samples = b"\x00\x02" * 6000
    raw_ar, raw_en = tmp_path / "voice_ar.pcm", tmp_path / "voice_en.pcm"
    raw_ar.write_bytes(pcm_samples)
    raw_en.write_bytes(pcm_samples)
    stems_dir = tmp_path / "stems"
    if _shutil.which("ffprobe") and _shutil.which("ffmpeg"):
        stems_res = audio_master.export_dubbing_stems(
            raw_ar, stems_dir, dub_voice_path=raw_en, voice_pcm=True, tts_mastering=True, base_dir=tmp_path
        )
    else:
        with monkeypatch.context() as mp:
            mp.setattr(audio_master.subprocess, "run", _fake_ffmpeg_stems_subprocess)
            stems_res = audio_master.export_dubbing_stems(
                raw_ar, stems_dir, dub_voice_path=raw_en, voice_pcm=True, tts_mastering=True, base_dir=tmp_path
            )
    assert len(stems_res["stems"]) >= 3 and all(Path(p).is_file() for p in stems_res["stems"].values())
    assert any("dub" in k for k in stems_res["stems"])
    mix_cmd = audio_master.build_mix_cmd(tmp_path / "v.wav", [], tmp_path / "m.wav", -5.0, 10.0, tmp_path / "out.wav")
    mix_fc = mix_cmd[mix_cmd.index("-filter_complex") + 1]
    assert "volume=-20.0dB" in mix_fc and audio_master.PEAK_LIMITER_FILTER in mix_fc
    duck_calls: list[dict] = []
    with monkeypatch.context() as mp:
        mp.setattr(audio_master, "_probe_audio_duration_safe", lambda *_a, **_kw: 5.0)
        mp.setattr(
            audio_master,
            "build_dynamic_ducked_mix_cmd",
            lambda *a, **kw: duck_calls.append({"args": a, "kw": kw}) or ["echo", "ok"],
        )
        mp.setattr(audio_master, "_run_finalize_pipeline", lambda *_a, **_kw: None)
        mp.setattr(audio_master.subprocess, "run", lambda argv, **_kw: subprocess.CompletedProcess(argv, 0, "", ""))
        audio_master.finalize_master(
            tmp_path / "v.mp4",
            tmp_path / "voice.wav",
            tmp_path / "final.mp4",
            music_path=tmp_path / "bed.wav",
            codec="hevc",
            auto_discover_timeline=False,
        )
    assert len(duck_calls) == 1


def test_gemini_tts_synthesis_skips_sdh_and_masters_48k(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, write_json):
    """synthesize_gemini_tts skips SDH cues, masters 48 kHz stereo WAV, and parses synthesize-tts CLI."""
    pcm_samples = b"\x00\x02" * 6000
    seg_file = write_json(
        "script_segments.json",
        {
            "segments": [
                {"id": "s1", "kind": "narration", "ar": "مرحبا بالعالم", "en": "Hello world"},
                {"id": "s2", "kind": "sdh", "ar": "[موسيقى]", "en": "[Music]"},
            ]
        },
    )
    captured_reqs: list[dict] = []

    def _fake_transport(url, payload, headers, timeout):
        captured_reqs.append({"url": url, "payload": payload, "headers": headers})
        return _tts_inline_response("audio/pcm;rate=24000", pcm_samples)

    tts_wav = tmp_path / "narration.wav"
    with monkeypatch.context() as mp:
        if not (shutil.which("ffprobe") and shutil.which("ffmpeg")):
            mp.setattr(audio_master.subprocess, "run", _fake_ffmpeg_stems_subprocess)
        tts_res = audio_master.synthesize_gemini_tts(
            tts_wav,
            script_segments_path=seg_file,
            language="ar",
            voice_name="Kore",
            master_48k=True,
            base_dir=tmp_path,
            transport=_fake_transport,
        )
    assert tts_res["skipped_sdh_segments"] == 1 and tts_res["narration_segments"] == 1
    assert (
        "[موسيقى]" not in captured_reqs[0]["payload"]["contents"][0]["parts"][0]["text"]
        and Path(tts_res["out_wav"]).is_file()
    )
    with wave.open(str(tts_wav), "rb") as wf:
        assert wf.getframerate() == 48000 and wf.getnchannels() == 2 and wf.getsampwidth() in (2, 3)
    tts_cli_args = audio_master.build_arg_parser().parse_args(
        ["synthesize-tts", "--out", str(tts_wav), "--script-segments", str(seg_file), "--master-48k"]
    )
    assert tts_cli_args.command == "synthesize-tts" and tts_cli_args.master_48k is True


def test_synthesize_gemini_tts_http_size_cap_redirect_noproxy_and_offline_guard(tmp_path, monkeypatch):
    """Verify synthesize_gemini_tts enforces MANIM_OFFLINE, no-proxy/no-redirect opener, and response byte cap."""
    import urllib.request
    from conftest import FakeHttpResponse

    assert audio_master.MAX_GEMINI_TTS_RESPONSE_BYTES == 32 * 1024 * 1024
    with monkeypatch.context() as mp:
        mp.setenv("MANIM_OFFLINE", "1")
        with pytest.raises(RuntimeError, match="MANIM_OFFLINE"):
            audio_master.synthesize_gemini_tts(
                tmp_path / "offline.wav", text="مرحبا", api_key="test-key", base_dir=tmp_path
            )
    seen_handlers: list[tuple] = []

    def _make_fake_builder(resp_obj):
        def _fake_build_opener(*handlers):
            seen_handlers.append(handlers)
            proxy_handlers = [h for h in handlers if isinstance(h, urllib.request.ProxyHandler)]
            redir_handlers = [h for h in handlers if isinstance(h, urllib.request.HTTPRedirectHandler)]
            assert proxy_handlers and proxy_handlers[0].proxies == {} and redir_handlers
            with pytest.raises(RuntimeError, match="redirect"):
                redir_handlers[0].redirect_request(None, None, 302, "Found", {}, "https://evil.example.com/")
            return type("_Op", (), {"open": lambda self, _req, timeout=60.0: resp_obj})()

        return _fake_build_opener

    redirect_resp = FakeHttpResponse(content=b"{}", url="https://evil.example.com/v1beta/models/x:generateContent")
    monkeypatch.setattr(audio_master.urllib.request, "build_opener", _make_fake_builder(redirect_resp))
    with pytest.raises(RuntimeError, match="redirect"):
        audio_master.synthesize_gemini_tts(tmp_path / "redir.wav", text="مرحبا", api_key="test-key", base_dir=tmp_path)
    assert redirect_resp.read_limits == [] and len(seen_handlers) == 1
    small_cap = 256
    monkeypatch.setattr(audio_master, "MAX_GEMINI_TTS_RESPONSE_BYTES", small_cap)
    oversized_resp = FakeHttpResponse(
        content=b"x" * (small_cap + 64),
        url="https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash-tts:generateContent",
    )
    monkeypatch.setattr(audio_master.urllib.request, "build_opener", _make_fake_builder(oversized_resp))
    with pytest.raises(RuntimeError, match="size"):
        audio_master.synthesize_gemini_tts(
            tmp_path / "oversize.wav", text="مرحبا", api_key="test-key", base_dir=tmp_path
        )
    assert oversized_resp.read_limits == [small_cap + 1]


def test_iraq_digital_govt_en_srt_vtt_caption_parity(repo_ast_cache):
    """Verify English SRT and VTT captions have zero 'Pay By Qi' drift and matching cue parity."""
    cap_dir = REPO_ROOT / "videos" / "iraq-digital-govt" / "captions"
    srt_text = repo_ast_cache.get_text(cap_dir / "captions.en.srt")
    vtt_text = repo_ast_cache.get_text(cap_dir / "captions.en.vtt")
    assert "Pay By Qi" not in srt_text
    assert "Pay By Qi" not in vtt_text
    assert "Qi Online" not in srt_text
    assert "Qi Online" not in vtt_text
    assert vtt_text.count("Pay with Qi") == srt_text.count("Pay with Qi") >= 6
    srt_cue_count = sum(1 for ln in srt_text.splitlines() if " --> " in ln)
    vtt_cue_count = sum(1 for ln in vtt_text.splitlines() if " --> " in ln)
    assert srt_cue_count == vtt_cue_count >= 403


def test_cadence_bufsize_parity_and_unified_editorial_policy(tmp_path: Path, repo_ast_cache):
    """Cadence bufsize parity, engagement grammar, and unified Arabic editorial policy."""
    from pipeline import localization_and_publish as loc

    ep_dir = REPO_ROOT / "videos" / "iraq-digital-govt"
    cadence_data = repo_ast_cache.get_json(ep_dir / "analytics_cadence.json")
    expected_bufsize = audio_master.EXPORT_PROFILES["youtube-8k60"]["bufsize"]
    assert (
        cadence_data["publishing_cadence"]["long_form"]["export_profiles"]["youtube-8k60"]["bufsize"]
        == expected_bufsize
        == "240M"
    )
    drifted_cadence = json.loads(json.dumps(cadence_data))
    drifted_cadence["publishing_cadence"]["long_form"]["export_profiles"]["youtube-8k60"]["bufsize"] = "300M"
    drifted_path = tmp_path / "analytics_cadence_drifted.json"
    drifted_path.write_text(json.dumps(drifted_cadence, ensure_ascii=False, indent=2), encoding="utf-8")
    kit_drift = loc.validate_kit(cadence_path=drifted_path, engagement_path=ep_dir / "engagement_kit.md")
    assert kit_drift["passed"] is False and any("bufsize" in v for v in kit_drift["errors"])
    mla_drift = loc.verify_mla_packaging(manifest_path=ep_dir / "localization_manifest.json", cadence_path=drifted_path)
    assert mla_drift["passed"] is False and any("bufsize" in v for v in mla_drift["errors"])
    eng_txt = repo_ast_cache.get_text(ep_dir / "engagement_kit.md")
    assert "حلقة مستقلة مخصصة" in eng_txt and "حلقة مستقلة مخصص " not in eng_txt
    clean_sample = "شركة كوميرس البريطانية وخدمات كوكل و Stripe و PayPal"
    assert loc.enforce_approved_arabic_terminology(clean_sample) == clean_sample
    assert loc._scan_forbidden_strings(clean_sample, "test") == []
    bad_sample = "دفع عبر سترايب وباي بال مع سوبر كي ومنصة ووكوميرس وPayPal — Iraq's future is on the line"
    with pytest.raises(ValueError):
        loc.enforce_approved_arabic_terminology(bad_sample)
    joined_bad = "\n".join(loc._scan_forbidden_strings(bad_sample, "test"))
    assert "سترايب" in joined_bad or "brand transliteration" in joined_bad.lower()
    assert "WooCommerce" in joined_bad
    assert "وPayPal" in joined_bad or "joined" in joined_bad.lower()
    assert "on the line" in joined_bad or "doom" in joined_bad.lower()


def test_drivers_word_cues_extraction_and_chapter_timestamp_sync(tmp_path: Path, live_sources_payloads):
    """Headless _extract_chapter_word_cues resolves 405 cues across 14 chapters; sync_chapters_to_files repairs drift.
    """
    from pipeline import sources_tool

    ep_dir = REPO_ROOT / "videos" / "iraq-digital-govt"
    drivers_path = ep_dir / "chapters" / "drivers.py"
    total_extracted = 0
    for ch_num in range(1, 15):
        cues = build_video._extract_chapter_word_cues(drivers_path, ch_num=ch_num)
        assert len(cues) > 0, f"CH{ch_num:02d}_WORD_CUES extracted empty"
        total_extracted += len(cues)
    assert total_extracted >= 405
    tmp_ep = tmp_path / "iraq-digital-govt"
    tmp_ep.mkdir()
    for fname in ("sources_config.json", "metadata_seo.md", "localization_manifest.json"):
        shutil.copy2(ep_dir / fname, tmp_ep / fname)
    canonical_chapters = sources_tool.CANONICAL_CHAPTERS
    ch3_ts = canonical_chapters[2][0]
    (tmp_ep / "metadata_seo.md").write_text(
        (tmp_ep / "metadata_seo.md").read_text(encoding="utf-8").replace(f"\n{ch3_ts} ", "\n03:20 ", 1),
        encoding="utf-8",
    )
    man_copy = json.loads((tmp_ep / "localization_manifest.json").read_text(encoding="utf-8"))
    man_copy["chapters_en"][2]["timestamp"] = "03:20"
    man_copy["chapters_en_text"] = man_copy["chapters_en_text"].replace(f"{ch3_ts} ", "03:20 ", 1)
    (tmp_ep / "localization_manifest.json").write_text(
        json.dumps(man_copy, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    sources_tool.sync_chapters_to_files(
        tmp_ep / "metadata_seo.md",
        manifest_path=tmp_ep / "localization_manifest.json",
        chapters=canonical_chapters,
        sources_config_path=tmp_ep / "sources_config.json",
    )
    synced_meta = (tmp_ep / "metadata_seo.md").read_text(encoding="utf-8")
    assert f"\n{ch3_ts} " in synced_meta and "\n03:20 " not in synced_meta
    assert f"- `{ch3_ts}`" not in synced_meta
    # Verify render_metadata_sources_block emits clean unbackticked URLs with no Markdown bold or repo paths
    live_cat = live_sources_payloads.catalog
    src_block = sources_tool.render_metadata_sources_block(live_cat)
    assert (
        "###" not in src_block
        and "**" not in src_block
        and "`https://" not in src_block
        and "plan/مصادر.md" not in src_block
    )
    synced_man = json.loads((tmp_ep / "localization_manifest.json").read_text(encoding="utf-8"))
    assert synced_man["chapters"][2]["timestamp"] == ch3_ts and synced_man["chapters_en"][2]["timestamp"] == ch3_ts
    assert f"{ch3_ts} " in synced_man["chapters_en_text"] and "03:20 " not in synced_man["chapters_en_text"]


def test_gemini_tts_chapter_aware_chunking_and_pcm_alignment(tmp_path: Path):
    """Chapter-aware Gemini TTS chunking across all 398 segments and odd-byte PCM alignment guard."""
    ep_segments = EPISODE_DIR / "script_segments.json"
    chunk_pcm_unit = struct.pack("<240h", *([1200, -1200] * 120))
    seen_chunks: list[str] = []

    def _chunk_transport(url, payload, _headers, _timeout):
        assert url.startswith("https://generativelanguage.googleapis.com/")
        chunk_text = payload["contents"][0]["parts"][0]["text"]
        assert len(chunk_text) <= audio_master.DEFAULT_GEMINI_TTS_MAX_CHUNK_CHARS
        seen_chunks.append(chunk_text)
        return _tts_inline_response("audio/pcm;rate=24000", chunk_pcm_unit)

    full_tts_wav = tmp_path / "full_episode_24k.wav"
    rep = audio_master.synthesize_gemini_tts(
        full_tts_wav,
        script_segments_path=ep_segments,
        language="ar",
        voice_name="Kore",
        master_48k=False,
        transport=_chunk_transport,
    )
    assert (
        rep["skipped_sdh_segments"] == 5
        and rep["narration_segments"] == 398
        and rep["chunk_count"] == len(seen_chunks) >= 14
    )
    assert (
        sum(rep["chunk_segment_counts"]) == 398
        and rep["pcm_bytes"] == len(seen_chunks) * len(chunk_pcm_unit)
        and not any("[موسيقى" in c for c in seen_chunks)
    )
    with wave.open(str(full_tts_wav), "rb") as wf:
        assert (wf.getframerate(), wf.getnchannels(), wf.getsampwidth(), wf.getnframes()) == (
            24000,
            1,
            2,
            len(seen_chunks) * 240,
        )
    with pytest.raises(ValueError, match="aligned"):
        audio_master.synthesize_gemini_tts(
            tmp_path / "bad_align.wav",
            text="اختبار محاذاة الصوت",
            transport=lambda *_a: {
                "candidates": [
                    {"content": {"parts": [{"inlineData": {"data": base64.b64encode(b"\x00\x01\x02").decode()}}]}}
                ]
            },
        )


def test_raw_pcm_ingest_codec_profile_validation_and_alias_resolution(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Unified raw-PCM ingest flags, strict codec-to-profile validation, and profile alias resolution."""
    chunk_pcm_unit = struct.pack("<240h", *([1200, -1200] * 120))
    pcm_path, wav_named_pcm = tmp_path / "voice_24k.pcm", tmp_path / "raw_voice_as_wav.wav"
    pcm_path.write_bytes(chunk_pcm_unit * 40)
    wav_named_pcm.write_bytes(chunk_pcm_unit * 60)
    for v_path, v_flag in ((pcm_path, False), (wav_named_pcm, True)):
        mix_cmd = audio_master.build_mix_cmd(v_path, [], None, -26.0, 2.0, tmp_path / "mix.wav", voice_pcm=v_flag)
        idx_i = mix_cmd.index("-i")
        assert mix_cmd[idx_i - 6 : idx_i] == ["-f", "s16le", "-ar", "24000", "-ac", "1"]
        assert mix_cmd[idx_i + 1] == str(v_path)
    with pytest.raises(ValueError, match="h264"):
        audio_master.build_encode_cmd(
            tmp_path / "v.mp4",
            tmp_path / "a.wav",
            tmp_path / "o.mp4",
            codec="hevc",
            crf=16,
            preset="ultrafast",
            vdur=1.0,
            video_info={"r_frame_rate": "60/1"},
            profile="facebook-1080p60",
        )
    with pytest.raises(ValueError, match="hevc"):
        audio_master.build_encode_cmd(
            tmp_path / "v.mp4",
            tmp_path / "a.wav",
            tmp_path / "o.mp4",
            codec="h264",
            crf=16,
            preset="ultrafast",
            vdur=1.0,
            video_info={"r_frame_rate": "60/1"},
            profile="youtube-8k60",
        )
    with pytest.raises(ValueError, match="h264"):
        audio_master._build_video_encoder_args(
            preset="ultrafast", gop_frames=120, spec=audio_master.get_export_profile("facebook-1080p60"), codec="hevc"
        )
    captured_profiles: list[tuple[str | None, str]] = []
    monkeypatch.setattr(
        audio_master,
        "_run_finalize_pipeline",
        lambda _v, _a, out_p, **kw: (captured_profiles.append((kw.get("profile"), str(kw.get("codec")))), Path(out_p))[
            1
        ],
    )
    dummy_v = tmp_path / "in.mp4"
    dummy_v.write_bytes(b"mp4")
    dummy_wav = tmp_path / "voice.wav"
    _write_test_wav(dummy_wav, channels=1, rate=24000, seconds=0.25, silent=True)
    for alias, expected_prof, expected_codec in (
        ("fb", "facebook-1080p60", "h264"),
        ("facebook", "facebook-1080p60", "h264"),
        ("youtube", "youtube-8k60", "hevc"),
    ):
        captured_profiles.clear()
        audio_master.finalize_master(
            dummy_v,
            dummy_wav,
            tmp_path / f"out_{alias}.mp4",
            profile=alias,
            auto_discover_timeline=False,
            tension_ducking=False,
        )
        assert captured_profiles == [(expected_prof, expected_codec)]


def test_strict_verify_master_export_atoms_gop_and_cadence_parity(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, make_mp4_box, make_ffprobe_payload, repo_ast_cache
):
    """Strict verify_master_export gating (MP4 atoms, GOP, SDR BT.709) and CANONICAL_EXPORT_PROFILES parity."""
    from pipeline import common, localization_and_publish as loc

    def _mk_colr_moov(colr_payload: bytes, *, extra_trak_child: bytes = b"") -> bytes:
        stsd = make_mp4_box(
            b"stsd",
            struct.pack(">4sI", b"\x00\x00\x00\x00", 1)
            + make_mp4_box(b"hvc1", b"\x00" * 78 + make_mp4_box(b"colr", colr_payload)),
        )
        mdia = make_mp4_box(
            b"mdia",
            make_mp4_box(b"hdlr", b"\x00" * 8 + b"vide" + b"\x00" * 12)
            + make_mp4_box(b"minf", make_mp4_box(b"stbl", stsd)),
        )
        return make_mp4_box(b"moov", make_mp4_box(b"trak", extra_trak_child + mdia))

    ok_nclx = b"nclx" + struct.pack(">HHHB", 1, 1, 1, 0)
    faststart_mp4, no_faststart_mp4, elst_mp4 = (
        tmp_path / "strict_ok.mp4",
        tmp_path / "no_faststart.mp4",
        tmp_path / "has_elst.mp4",
    )
    faststart_mp4.write_bytes(make_mp4_box(b"ftyp") + _mk_colr_moov(ok_nclx) + make_mp4_box(b"mdat"))
    no_faststart_mp4.write_bytes(make_mp4_box(b"ftyp") + make_mp4_box(b"mdat") + _mk_colr_moov(ok_nclx))
    elst_mp4.write_bytes(
        make_mp4_box(b"ftyp")
        + _mk_colr_moov(ok_nclx, extra_trak_child=make_mp4_box(b"edts", make_mp4_box(b"elst", b"\x00" * 16)))
        + make_mp4_box(b"mdat")
    )

    def _base_sdr_probe(*, is_yt: bool = True, **overrides):
        p = make_ffprobe_payload(
            7680 if is_yt else 1920,
            4320 if is_yt else 1080,
            186 if is_yt else 42,
            80000000 if is_yt else 10000000,
            hevc=is_yt,
            duration="60.0",
            audio_bitrate_bps=384000 if is_yt else 256000,
        )
        p["streams"][0].update(overrides)
        return p

    ok_kf = json.dumps({"packets": [{"flags": "K_"}, *([{"flags": "__"}] * 119), {"flags": "K_"}]})
    bad_gop_kf = json.dumps({"packets": [{"flags": "K_"}, *([{"flags": "__"}] * 150), {"flags": "K_"}]})
    _patch_probe = lambda mp_ctx, d, kf=ok_kf: mp_ctx.setattr(
        loc.subprocess,
        "run",
        lambda argv, **_kw: subprocess.CompletedProcess(
            argv, 0, stdout=kf if any("packet=" in str(a) for a in argv) else json.dumps(d), stderr=""
        ),
    )
    _ok_loud = {
        "integrated_lufs": -14.0,
        "true_peak_dbtp": -1.5,
        "lra_lu": 6.5,
        "short_term_max_lufs": -11.0,
        "lra_applicable": True,
        "parsed": True,
    }
    with monkeypatch.context() as mp:
        mp.setattr(loc._qc_core, "measure_loudness", lambda *_a, **_kw: dict(_ok_loud))
        _patch_probe(mp, _base_sdr_probe(is_yt=True))
        assert loc.verify_master_export(faststart_mp4, profile="youtube")["passed"] is True
        assert (
            loc.verify_master_export(no_faststart_mp4, profile="youtube-8k60")["checks"]["container_fast_start"]["ok"]
            is False
        )
        assert (
            loc.verify_master_export(elst_mp4, profile="youtube-8k60")["checks"]["container_no_edit_list"]["ok"]
            is False
        )
        _patch_probe(mp, _base_sdr_probe(is_yt=False))
        assert loc.verify_master_export(faststart_mp4, profile="fb")["passed"] is True
        _patch_probe(mp, _base_sdr_probe(is_yt=True), bad_gop_kf)
        assert loc.verify_master_export(faststart_mp4, profile="youtube-8k60")["checks"]["gop_interval"]["ok"] is False
        for bad_kw, chk in (
            ({"pix_fmt": "yuv420p10le"}, "pix_fmt"),
            ({"profile": "Main 10"}, "video_profile"),
            ({"bit_rate": "500000"}, "video_bitrate_bounds"),
            ({"color_primaries": "bt2020"}, "color_bt709"),
        ):
            _patch_probe(mp, _base_sdr_probe(is_yt=True, **bad_kw))
            rep_bad = loc.verify_master_export(faststart_mp4, profile="youtube-8k60")
            assert rep_bad["passed"] is False and rep_bad["checks"][chk]["ok"] is False
    cadence_yt = repo_ast_cache.get_json(REPO_ROOT / "videos" / "iraq-digital-govt" / "analytics_cadence.json")[
        "publishing_cadence"
    ]["long_form"]["export_profiles"]["youtube-8k60"]
    canon_yt = common.CANONICAL_EXPORT_PROFILES["youtube-8k60"]
    for ck, canon_k, val in (
        ("min_bitrate", "min_bitrate_floor", "2M"),
        ("target_bitrate", "video_bitrate", "80M"),
        ("max_bitrate", "maxrate", "120M"),
        ("bufsize", "bufsize", "240M"),
        ("pix_fmt", "pix_fmt", "yuv420p"),
        ("video_profile", "video_profile", "main"),
        ("color_space", "color_space", "bt709"),
        ("color_primaries", "color_primaries", "bt709"),
        ("color_transfer", "color_trc", "bt709"),
        ("color_range", "color_range", "tv"),
    ):
        assert cadence_yt[ck] == canon_yt[canon_k] == val
    assert cadence_yt["color"] == "BT.709"


def test_mla_audio_track_preserves_me_duration_and_wav_named_pcm_export(tmp_path: Path):
    """Real FFmpeg MLA 0.25s dub + 4.0s M&E stem preservation and .wav-named raw PCM export."""
    import math

    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        return
    dub_025, me_40 = tmp_path / "dub_025s.wav", tmp_path / "me_40s.wav"
    for dur_s, freq_hz, dest in ((0.25, 440.0, dub_025), (4.0, 220.0, me_40)):
        n_frames = int(48000 * dur_s)
        samples = [int(8000 * math.sin(2.0 * math.pi * freq_hz * i / 48000.0)) for i in range(n_frames)]
        with wave.open(str(dest), "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(48000)
            wf.writeframes(b"".join(struct.pack("<hh", s, s) for s in samples))
    mla_out = tmp_path / "mla_40s.m4a"
    audio_master.export_mla_audio_track(dub_025, mla_out, dub_lang="en", me_stem_path=me_40, tts_mastering=True)
    probed_mla_dur = audio_master._probe_audio_duration_safe(mla_out)
    assert probed_mla_dur is not None and 3.85 <= probed_mla_dur <= 4.15
    wav_named_pcm = tmp_path / "raw_voice_as_wav.wav"
    wav_named_pcm.write_bytes(
        b"".join(
            struct.pack("<h", int(8000 * math.sin(2.0 * math.pi * 330.0 * i / 24000.0)))
            for i in range(int(24000 * 0.6))
        )
    )
    m_rep = audio_master.master_gemini_tts_wav(
        wav_named_pcm, tmp_path / "mastered_from_wav_named_pcm.wav", voice_pcm=True
    )
    assert Path(m_rep["out_path"]).is_file()
    tiny_vid = tmp_path / "tiny_1080p.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=0x102030:s=320x180:r=60:d=0.6",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(tiny_vid),
        ],
        check=True,
        timeout=60,
    )
    exported_fb = tmp_path / "fb_from_wav_named_pcm.mp4"
    audio_master.export_for_profile(
        tiny_vid,
        exported_fb,
        "facebook-1080p60",
        audio_path=wav_named_pcm,
        preset="ultrafast",
        tts_mastering=True,
        voice_pcm=True,
    )
    assert exported_fb.is_file() and exported_fb.stat().st_size > 0


def test_render_smoke_stills_batches_shots_per_chapter_driver(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, make_fake_subprocess_run
):
    """render_smoke_stills invokes Manim at most once per unique chapter driver instead of once per shot."""
    subproc_cmds: list[list[str]] = []

    def _emit_stills(cmd, **_kw):
        media_dir = Path(cmd[cmd.index("--media_dir") + 1])
        drv_idx = next(i for i, a in enumerate(cmd) if str(a).endswith(".py"))
        img_dir = media_dir / "images" / "drivers"
        img_dir.mkdir(parents=True, exist_ok=True)
        for sc in cmd[drv_idx + 1 :]:
            (img_dir / f"{sc}_ManimCE_v0.19.0.png").write_bytes(b"\x89PNG\r\n\x1a\n")

    monkeypatch.setattr(
        build_video.subprocess, "run", make_fake_subprocess_run(record_cmds=subproc_cmds, on_call=_emit_stills)
    )
    stills = build_video.render_smoke_stills(
        out_dir=tmp_path / "smoke",
        shots=["S01Hook", "S02NoLaw", "S03ExpansionCost"],
        modified_only=False,
        media_dir=tmp_path / "media",
        episode="iraq-digital-govt",
    )
    assert len(stills) == 3
    # All 3 shots share shots01_intro.py -> strictly 1 batched Manim subprocess invocation
    assert len(subproc_cmds) == 1
    assert all(p.is_file() for p in stills)


def test_publishing_kit_ttml10_facebook_parity_copy_hygiene_and_ch07_boundaries(
    tmp_path: Path, write_json, repo_ast_cache
):
    """TTML 1.0 parity, Facebook 1080p60 EXPORT_PROFILES parity, public copy hygiene, and Ch07/09 segment boundaries."""
    from pipeline import localization_and_publish as loc

    ep_dir = REPO_ROOT / "videos" / "iraq-digital-govt"
    manifest_data = repo_ast_cache.get_json(ep_dir / "localization_manifest.json")
    assert manifest_data["caption_tracks"]["ar_ttml"] == "videos/iraq-digital-govt/captions/captions.ar.ttml"
    assert manifest_data["caption_tracks"]["en_ttml"] == "videos/iraq-digital-govt/captions/captions.en.ttml"
    mla_ok = loc.verify_mla_packaging(
        manifest_path=ep_dir / "localization_manifest.json", cadence_path=ep_dir / "analytics_cadence.json"
    )
    assert mla_ok["passed"] is True and mla_ok["checks"]["ttml_1_0_parity"] is True
    bad_ttml = tmp_path / "captions.en.ttml"
    bad_ttml.write_text(
        repo_ast_cache.get_text(ep_dir / "captions" / "captions.en.ttml")
        .replace('xml:lang="en"', 'xml:lang="fr"', 1)
        .replace('begin="00:00:00.000"', 'begin="00:00:00.500"', 1),
        encoding="utf-8",
    )
    bad_manifest = json.loads(json.dumps(manifest_data))
    bad_manifest["caption_tracks"]["en_ttml"] = bad_ttml.name
    mla_bad = loc.verify_mla_packaging(
        manifest_path=write_json("manifest_bad_ttml.json", bad_manifest), cadence_path=ep_dir / "analytics_cadence.json"
    )
    assert mla_bad["passed"] is False and mla_bad["checks"]["ttml_1_0_parity"] is False
    assert any("xml:lang" in e for e in mla_bad["errors"]) and any("timing mismatch" in e for e in mla_bad["errors"])
    synth_ar_srt = tmp_path / "synth.ar.srt"
    synth_ar_srt.write_text(
        "1\n00:00:00,000 --> 00:00:02,317\nمعاملتك وفلوسك، الاثنين محور الاختبار.\n", encoding="utf-8"
    )
    synth_segs = write_json(
        "synth_segments.json",
        {
            "segments": [
                {
                    "segment_id": "seg_0001",
                    "kind": "narration",
                    "chapter": 1,
                    "ar": "معاملتك وفلوسك، الاثنين محور الاختبار.",
                    "en": "Your paperwork & wallet: today's test.",
                }
            ]
        },
    )
    common_kw = dict(
        ar_srt_path=synth_ar_srt,
        en_srt_path=tmp_path / "synth.en.srt",
        en_vtt_path=tmp_path / "synth.en.vtt",
        metadata_seo_path=tmp_path / "missing_meta.md",
        ar_vtt_path=tmp_path / "synth.ar.vtt",
        segments_path=synth_segs,
    )
    synth_no_ttml = loc.export_en_captions(manifest_path=tmp_path / "synth_manifest.json", **common_kw)
    assert "ar_ttml" not in synth_no_ttml["caption_tracks"] and "en_ttml" not in synth_no_ttml["caption_tracks"]
    shutil.copy2(ep_dir / "captions" / "captions.ar.ttml", tmp_path / "synth.ar.ttml")
    synth_with_ttml = loc.export_en_captions(manifest_path=tmp_path / "synth_manifest_ttml.json", **common_kw)
    assert (
        synth_with_ttml["caption_tracks"]["ar_ttml"] == str(tmp_path / "synth.ar.ttml")
        and synth_with_ttml["caption_tracks"]["en_ttml"] == str(tmp_path / "synth.en.ttml")
        and (tmp_path / "synth.en.ttml").is_file()
    )
    cadence_data = repo_ast_cache.get_json(ep_dir / "analytics_cadence.json")
    fb_prof, fb_can = (
        cadence_data["publishing_cadence"]["long_form"]["export_profiles"]["facebook-1080p60"],
        audio_master.EXPORT_PROFILES["facebook-1080p60"],
    )
    for pk, ck, exp in (
        ("min_bitrate", "min_bitrate_floor", "0.5M"),
        ("video_tag", "video_tag", "avc1"),
        ("color_space", "color_space", "bt709"),
        ("color_primaries", "color_primaries", "bt709"),
        ("color_transfer", "color_trc", "bt709"),
        ("color_range", "color_range", "tv"),
    ):
        assert fb_prof[pk] == fb_can[ck] == exp
    drifted_fb = json.loads(json.dumps(cadence_data))
    drifted_fb["publishing_cadence"]["long_form"]["export_profiles"]["facebook-1080p60"]["min_bitrate"] = "10M"
    drifted_fb["publishing_cadence"]["long_form"]["export_profiles"]["facebook-1080p60"].pop("video_tag", None)
    fb_kit_res = loc.validate_kit(
        cadence_path=write_json("cadence_fb_drift.json", drifted_fb), engagement_path=ep_dir / "engagement_kit.md"
    )
    assert (
        fb_kit_res["passed"] is False
        and any("min_bitrate" in e for e in fb_kit_res["errors"])
        and any("video_tag" in e for e in fb_kit_res["errors"])
    )
    internal_token = "plan/" + "مصادر.md"
    assert internal_token not in repo_ast_cache.get_text(
        ep_dir / "metadata_seo.md"
    ) and internal_token not in repo_ast_cache.get_text(ep_dir / "engagement_kit.md")
    assert any(internal_token in e for e in loc._scan_forbidden_strings(f"راجع {internal_token}", "engagement_kit.md"))
    assert (
        loc.validate_kit(cadence_path=ep_dir / "analytics_cadence.json", engagement_path=ep_dir / "engagement_kit.md")[
            "passed"
        ]
        is True
    )
    segs_data = repo_ast_cache.get_json(ep_dir / "script_segments.json")["segments"]
    by_id = {s["segment_id"]: s for s in segs_data}
    assert (
        all(by_id[f"seg_{i:04d}"]["chapter"] == 6 for i in range(162, 176))
        and by_id["seg_0176"]["chapter"] == 7
        and next(s["segment_id"] for s in segs_data if s["chapter"] == 7) == "seg_0176"
        and by_id["seg_0250"]["chapter"] == 9
    )


def _tts_inline_response(mime_type: str, raw_bytes: bytes) -> dict:
    return {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {"inlineData": {"mimeType": mime_type, "data": base64.b64encode(raw_bytes).decode("ascii")}}
                    ]
                }
            }
        ]
    }


def test_gemini_tts_wav_stitching_resampling_and_malformed_rejection(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Multi-chunk WAV stitching, 16 kHz resampling to 24 kHz, and compressed MIME / malformed RIFF rejection."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(24000)
        wf.writeframes(b"\x10\x00" * (24000 * 5))
    out_10s = tmp_path / "stitched_10s.wav"
    res_10s = audio_master.synthesize_gemini_tts(
        out_10s,
        text="جملة أولى للاختبار.\nجملة ثانية للاختبار.",
        max_chunk_chars=24,
        base_dir=tmp_path,
        transport=lambda *_a: _tts_inline_response("audio/wav", buf.getvalue()),
    )
    assert res_10s["chunk_count"] == 2 and res_10s["normalized_chunk_rates"] == [24000, 24000]
    with wave.open(str(out_10s), "rb") as wf:
        assert (wf.getframerate(), wf.getnchannels(), wf.getsampwidth(), wf.getnframes()) == (24000, 1, 2, 24000 * 10)
    pcm_16k = struct.pack("<4000h", *([1000, -1000] * 2000))
    out_resampled, ffmpeg_cmds = tmp_path / "resampled_16k_to_24k.wav", []

    def _fake_resample_run(cmd, *, input=None, **_kw):
        ffmpeg_cmds.append(list(cmd))
        ar_in, ac_in = int(cmd[cmd.index("-ar") + 1]), int(cmd[cmd.index("-ac") + 1])
        return subprocess.CompletedProcess(
            cmd,
            0,
            stdout=b"\x08\x00" * int(round((len(input or b"") // (2 * ac_in)) * (24000.0 / float(ar_in)))),
            stderr=b"",
        )

    with monkeypatch.context() as mp:
        if not shutil.which("ffmpeg"):
            mp.setattr(audio_master.subprocess, "run", _fake_resample_run)
        res_16k = audio_master.synthesize_gemini_tts(
            out_resampled,
            text="اختبار إعادة التشكيل",
            base_dir=tmp_path,
            transport=lambda *_a: _tts_inline_response("audio/L16;codec=pcm;rate=16000", pcm_16k),
        )
    assert res_16k["normalized_chunk_rates"] == [16000]
    with wave.open(str(out_resampled), "rb") as wf:
        assert (wf.getframerate(), wf.getnchannels(), wf.getsampwidth()) == (24000, 1, 2) and abs(
            (wf.getnframes() / wf.getframerate()) - 0.25
        ) < 0.01
    if ffmpeg_cmds:
        assert ffmpeg_cmds[0][ffmpeg_cmds[0].index("-ar") + 1] == "16000" and any(
            "aresample=24000" in t for t in ffmpeg_cmds[0]
        )
    for fname, mime, payload, pat in (
        ("bad_mime.wav", "audio/mpeg", b"ID3\x04\x00", r"chunk 1/1.*unsupported|compressed"),
        ("bad_riff.wav", "audio/wav", b"RIFF\x00\x00\x00\x00WAVEbad", r"chunk 1/1.*malformed RIFF"),
    ):
        with pytest.raises(ValueError, match=pat):
            audio_master.synthesize_gemini_tts(
                tmp_path / fname,
                text="اختبار",
                base_dir=tmp_path,
                transport=lambda *_a, _m=mime, _p=payload: _tts_inline_response(_m, _p),
            )


def test_gemini_tts_retry_checkpoint_resume_and_cli_forwarding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, patch_attrs
):
    """HTTP 429/503 retry backoff cap, SHA-256 checkpoint resume/invalidation/path guard, and CLI parser/main parity."""
    ep_segments, unit_pcm = EPISODE_DIR / "script_segments.json", struct.pack("<240h", *([800, -800] * 120))
    sleep_calls, seen_chunks = [], []
    chunk2_failures = [
        urllib.error.HTTPError(
            "https://generativelanguage.googleapis.com/", 429, "Too Many Requests", {"Retry-After": "999"}, None
        ),
        urllib.error.HTTPError("https://generativelanguage.googleapis.com/", 503, "Service Unavailable", {}, None),
    ]

    def _retry_transport(_url, payload, _headers, _timeout):
        txt = payload["contents"][0]["parts"][0]["text"]
        if txt not in seen_chunks:
            seen_chunks.append(txt)
        if seen_chunks.index(txt) + 1 == 2 and chunk2_failures:
            raise chunk2_failures.pop(0)
        return _tts_inline_response("audio/pcm;rate=24000", unit_pcm)

    monkeypatch.setattr(audio_master.time, "sleep", lambda s: sleep_calls.append(float(s)))
    res = audio_master.synthesize_gemini_tts(
        tmp_path / "episode_retried.wav",
        script_segments_path=ep_segments,
        language="ar",
        voice_name="Kore",
        max_retries=3,
        transport=_retry_transport,
    )
    assert res["chunk_count"] >= 14 and res["retry_count"] == 2 and len(sleep_calls) == 2
    assert (
        sleep_calls[0] == audio_master._GEMINI_TTS_MAX_RETRY_AFTER_S
        and 0.0 < sleep_calls[1] <= audio_master._GEMINI_TTS_MAX_BACKOFF_S
    )
    ckpt_dir, calls = tmp_path / "tts_ckpt", {"r1": 0, "r2": 0, "r3": 0}

    def _abort_on_chunk4(*_a):
        calls["r1"] += 1
        if calls["r1"] == 4:
            raise urllib.error.HTTPError("https://generativelanguage.googleapis.com/", 400, "Bad Request", {}, None)
        return _tts_inline_response("audio/pcm;rate=24000", unit_pcm)

    with pytest.raises(urllib.error.HTTPError):
        audio_master.synthesize_gemini_tts(
            tmp_path / "resume.wav",
            script_segments_path=ep_segments,
            language="ar",
            voice_name="Kore",
            checkpoint_dir=ckpt_dir,
            transport=_abort_on_chunk4,
        )
    assert len(list(ckpt_dir.glob("chunk_*.pcm"))) == 3
    _ok_counter = lambda k: (
        lambda *_a: calls.__setitem__(k, calls[k] + 1) or _tts_inline_response("audio/pcm;rate=24000", unit_pcm)
    )
    resumed = audio_master.synthesize_gemini_tts(
        tmp_path / "resume.wav",
        script_segments_path=ep_segments,
        language="ar",
        voice_name="Kore",
        checkpoint_dir=ckpt_dir,
        transport=_ok_counter("r2"),
    )
    changed = audio_master.synthesize_gemini_tts(
        tmp_path / "resume_other.wav",
        script_segments_path=ep_segments,
        language="ar",
        voice_name="Puck",
        checkpoint_dir=ckpt_dir,
        transport=_ok_counter("r3"),
    )
    assert (
        resumed["checkpoint_hits"] == 3
        and calls["r2"] == resumed["chunk_count"] - 3
        and changed["checkpoint_hits"] == 0
        and calls["r3"] == changed["chunk_count"]
    )
    with pytest.raises(ValueError, match="checkpoint_dir"):
        audio_master.synthesize_gemini_tts(
            tmp_path / "escaped.wav",
            text="اختبار المسار",
            checkpoint_dir=tmp_path.parent / "outside_ckpt",
            base_dir=tmp_path,
            transport=_ok_counter("r2"),
        )
    parser = audio_master.build_arg_parser()
    m_argv = ["master-tts", "--input", str(tmp_path / "in.wav"), "--out", str(tmp_path / "out.wav"), "--voice-pcm"]
    s_argv = [
        "synthesize-tts",
        "--out",
        str(tmp_path / "s.wav"),
        "--text",
        "hello",
        "--max-chunk-chars",
        "1200",
        "--timeout",
        "45.5",
        "--max-retries",
        "5",
        "--checkpoint-dir",
        str(ckpt_dir),
    ]
    m_args, s_args = parser.parse_args(m_argv), parser.parse_args(s_argv)
    assert (
        m_args.command == "master-tts"
        and m_args.voice_pcm is True
        and (s_args.max_chunk_chars, s_args.timeout, s_args.max_retries, s_args.checkpoint_dir)
        == (1200, 45.5, 5, ckpt_dir)
    )
    cap_m, cap_s = {}, {}
    patch_attrs(
        audio_master,
        master_gemini_tts_wav=lambda *a, **kw: cap_m.update(kw) or {"out_path": str(tmp_path / "out.wav")},
        synthesize_gemini_tts=lambda *a, **kw: cap_s.update(kw) or {"out_wav": str(tmp_path / "s.wav")},
    )
    assert audio_master.main(m_argv) == 0 and cap_m["voice_pcm"] is True
    assert audio_master.main(s_argv) == 0 and (
        cap_s["max_chunk_chars"],
        cap_s["timeout"],
        cap_s["max_retries"],
        cap_s["checkpoint_dir"],
    ) == (1200, 45.5, 5, ckpt_dir)


@pytest.mark.requires_numpy
def test_alignment_manifest_words_chapter_build_dir_and_sfx_roundtrip(tmp_path: Path, repo_ast_cache, write_json):
    """Manifest embeds per-chapter words; ChapterDriver.build_dir points to build/; SFX timeline round-trips."""
    ep_dir = REPO_ROOT / "videos" / "iraq-digital-govt"
    if str(ep_dir) not in sys.path:
        sys.path.insert(0, str(ep_dir))
    import chapters.drivers as drv

    assert (
        drv.ChapterDriver.build_dir == drv.Chapter01.build_dir == REPO_ROOT / "build"
        and drv.ChapterDriver.build_dir != REPO_ROOT
    )
    data = repo_ast_cache.get_json(ep_dir / "script_segments.json")
    words, t = [], 0.0
    for seg in data["segments"]:
        if seg.get("kind") != "narration":
            continue
        for tok in str(seg.get("ar", "")).split():
            words.append({"word": tok, "start": round(t, 3), "end": round(t + 0.35, 3)})
            t += 0.38
    words_path, out_dir = write_json(tmp_path / "words.json", words), tmp_path / "build"
    manifest, manifest_path, _ledger = build_video.build_chapter_alignment_manifest(
        words_path, out_dir=out_dir, audio_duration=round(t, 2), episode="iraq-digital-govt", repo_root=REPO_ROOT
    )
    assert manifest_path.is_file() and manifest["source_words"] == str(words_path.resolve())
    for ch_n in range(1, 15):
        ch_id = f"ch{ch_n:02d}"
        assert (
            isinstance(manifest["chapters"][ch_id].get("words"), list)
            and len(manifest["chapters"][ch_id]["words"]) > 0
            and (out_dir / f"cues-{ch_id}-asr.json").is_file()
        )
    from components.sync import SyncedChapterScene

    sc = SyncedChapterScene.__new__(SyncedChapterScene)
    sc.chapter_id, sc.build_dir, sc.sfx_timeline_path = "ch01", out_dir, None
    sc._ensure_sync_state()
    sc.cue_sound("hero_pop", at=2.5, label="ch01_pop")
    _payload, sfx_path = sc.export_sfx_timeline()
    assert sfx_path == out_dir / "sfx-ch01.timeline.json"
    master_tl, master_path = build_video.build_master_sfx_timeline(
        build_dir=out_dir, episode="iraq-digital-govt", repo_root=REPO_ROOT
    )
    assert master_path == out_dir / "sfx.timeline.json" and any(
        ev.get("label") == "ch01_pop" for ev in master_tl.get("sounds", [])
    )


def test_gemini_tts_pcm_sync_export_loudness_and_finalize_tolerance(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, make_ffprobe_payload
):
    """Verify 0xFFFB/0xFFF3/0xFFF2 raw PCM acceptance, compressed container rejection, LUFS tolerance 1.0, and
    --tolerance-frames.
    """
    for sync_prefix in (b"\xff\xfb\x10\x20", b"\xff\xf3\x90\x00", b"\xff\xf2\x44\x55"):
        raw_pcm = sync_prefix + (b"\x01\x02" * 50)
        assert audio_master._decode_and_normalize_gemini_tts_part(
            raw_pcm,
            "audio/pcm;rate=24000",
            chunk_label="test",
            target_rate=24000,
            target_channels=1,
            target_sample_width=2,
        ) == (raw_pcm, 24000)
    two_frame_mp3 = (b"\xff\xfb\x90\x00" + b"\x00" * 413) * 2
    for bad_payload in (
        b"ID3\x03\x00" + b"\x00" * 32,
        b"OggS" + b"\x00" * 32,
        b"fLaC" + b"\x00" * 32,
        b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 24,
        two_frame_mp3,
    ):
        with pytest.raises(ValueError, match="compressed audio container"):
            audio_master._decode_and_normalize_gemini_tts_part(
                bad_payload,
                "audio/pcm;rate=24000",
                chunk_label="test",
                target_rate=24000,
                target_channels=1,
                target_sample_width=2,
            )
    assert (lap.TARGET_LUFS, lap.LUFS_TOLERANCE, lap.MAX_TRUE_PEAK_DBTP) == (-14.0, 1.0, -1.0)
    me_spec = lap.build_dubbing_me_stem_spec()
    assert me_spec["loudness_target_lufs"] == -14.0 and me_spec["loudness_tolerance_lu"] == 1.0
    fake_mp4 = tmp_path / "master.mp4"
    fake_mp4.write_bytes(b"mp4")
    probe = json.dumps(
        make_ffprobe_payload(
            7680,
            4320,
            186,
            25000000,
            hevc=True,
            duration="60.0",
            format_tags={"integrated_lufs": "-14.0", "true_peak_dbtp": "-1.5"},
        )
    )
    monkeypatch.setattr(
        lap, "run_subprocess", lambda *_a, **_kw: SimpleNamespace(returncode=0, stdout=probe, stderr="")
    )
    for lufs_val, exp_err in ((-15.2, True), (-12.8, True), (-14.0, False)):
        monkeypatch.setattr(
            lap._qc_core,
            "measure_loudness",
            lambda *_a, _v=lufs_val, **_kw: {
                "integrated_lufs": _v,
                "true_peak_dbtp": -1.5,
                "lra_lu": 6.5,
                "short_term_max_lufs": -11.0,
                "lra_applicable": True,
                "parsed": True,
            },
        )
        res = lap.verify_master_export(fake_mp4, profile="youtube-8k60")
        has_lufs_err = any("LUFS" in e or "loudness" in e.lower() for e in res["errors"])
        assert has_lufs_err is exp_err and (not exp_err or res["passed"] is False)
    captured_fin: dict[str, object] = {}
    monkeypatch.setattr(
        audio_master, "finalize_master", lambda *a, **kw: captured_fin.update(kw) or {"out": str(tmp_path / "m.mp4")}
    )
    assert (
        audio_master.main(
            [
                "finalize",
                "--video",
                str(fake_mp4),
                "--voice",
                str(fake_mp4),
                "--out",
                str(tmp_path / "o.mp4"),
                "--tolerance-frames",
                "3",
            ]
        )
        == 0
        and captured_fin["tolerance_frames"] == 3
    )
    with pytest.raises(ValueError, match="tolerance_frames"):
        audio_master._validate_tolerance_frames(-1)
    monkeypatch.setattr(
        audio_master, "probe_media", lambda _p: {"video": {"duration": 10.0, "fps": 60.0}, "audio": {"duration": 10.5}}
    )
    with pytest.raises(RuntimeError, match="drift"):
        audio_master._verify_post_encode_av_parity(fake_mp4, tolerance_frames=3)


def test_publishing_editorial_rules_ttml_sync_and_caption_validator(tmp_path: Path, repo_ast_cache):
    """Verify validate_kit episode editorial_rules, AR/EN TTML rebuild sync, and captions.py .ttml validation."""
    from pipeline import captions, localization_and_publish as lp

    ep_dir = tmp_path / "kit_ep"
    cap_dir = ep_dir / "captions"
    cap_dir.mkdir(parents=True)
    cadence_src = REPO_ROOT / "videos" / "iraq-digital-govt" / "analytics_cadence.json"
    cadence_path = ep_dir / "analytics_cadence.json"
    cadence_path.write_text(repo_ast_cache.get_text(cadence_src), encoding="utf-8")
    engagement_path = ep_dir / "engagement_kit.md"
    engagement_path.write_text(
        "# Engagement\nهذا نص يذكر وزارة الحوكمة والاقتصاد الرقمي بشكل مخالف.\n", encoding="utf-8"
    )
    kit_res = lp.validate_kit(cadence_path, engagement_path, episode_slug="iraq-digital-govt")
    assert kit_res["passed"] is False and any("وزارة الحوكمة" in e for e in kit_res["errors"])
    script_json = REPO_ROOT / "videos" / "iraq-digital-govt" / "script_segments.json"
    out_ar_srt = cap_dir / "rebuilt.ar.srt"
    out_ar_vtt = cap_dir / "rebuilt.ar.vtt"
    out_ar_ttml = cap_dir / "rebuilt.ar.ttml"
    out_ar_ttml.write_text("STALE_AR_TTML", encoding="utf-8")
    lp.compile_ar_captions_from_script(script_json, out_ar_srt, out_ar_vtt)
    assert out_ar_ttml.is_file() and "STALE_AR_TTML" not in out_ar_ttml.read_text(encoding="utf-8")
    assert "<tt " in out_ar_ttml.read_text(encoding="utf-8")
    en_srt = cap_dir / "captions.en.srt"
    en_vtt = cap_dir / "captions.en.vtt"
    en_ttml = cap_dir / "captions.en.ttml"
    en_ttml.write_text("STALE_EN_TTML", encoding="utf-8")
    lp.export_en_captions(
        out_ar_srt,
        en_srt,
        en_vtt,
        ep_dir / "loc_manifest.json",
        ar_vtt_path=out_ar_vtt,
        ar_ttml_path=out_ar_ttml,
        en_ttml_path=None,
    )
    assert "STALE_EN_TTML" not in en_ttml.read_text(encoding="utf-8") and "<tt " in en_ttml.read_text(encoding="utf-8")
    assert captions.validate_file(out_ar_ttml, max_cpl=42, max_cps=17.0)[1] == []
    assert captions.validate_file(en_ttml, max_cpl=42, max_cps=17.0, require_rtl_marks=False)[1] == []
    bad_ttml = cap_dir / "bad.ttml"
    bad_ttml.write_text('<!DOCTYPE tt [<!ENTITY x "y">]><tt xmlns="http://www.w3.org/ns/ttml"/>', encoding="utf-8")
    assert captions.validate_file(bad_ttml)[1] != []


def test_caption_hygiene_and_ttml10_safe_margin_guards():
    """Verify caption hygiene catches duplicates, Qi Online, broken cross-cue punctuation, ووشنو; TTML 1.0 rejects
    isolate & >90% bottom.
    """
    bad_en = [
        {"start": 0.0, "end": 2.5, "lines": ["Either way,"]},
        {"start": 2.6, "end": 5.0, "lines": ["It needs Qi Online."]},
        {"start": 5.1, "end": 7.5, "lines": ["and Systems Company:"]},
        {"start": 7.6, "end": 10.0, "lines": ["Systems Co.: next"]},
    ]
    issues_en = captions.validate(bad_en, require_rtl_marks=False, check_line_end=False)
    msgs_en = " | ".join(m for _, m in issues_en)
    assert "Qi Online" in msgs_en
    assert "followed by capitalized 'It'" in msgs_en
    assert "followed by lowercase 'and'" in msgs_en
    assert "cross-cue duplicate" in msgs_en
    bad_ar = [{"start": 0.0, "end": 2.5, "lines": [captions.apply_rtl_marks("ووشنو الكهرباء")]}]
    issues_ar = captions.validate(bad_ar, require_rtl_marks=True, check_line_end=True)
    assert any("ووشنو" in m for _, m in issues_ar)
    clean_en = [
        {"start": 0.0, "end": 2.5, "lines": ["Either way,"]},
        {"start": 2.6, "end": 5.0, "lines": ["it uses Pay with Qi."]},
    ]
    assert captions.validate(clean_en, require_rtl_marks=False, check_line_end=False) == []
    good_ttml = captions.render_ttml_xml([{"start": 0.0, "end": 2.0, "lines": ["تجربة نص"]}], language="ar")
    assert qc_local.validate_ttml_xml(good_ttml, require_rtl_marks=True)["ok"] is True
    bad_isolate = good_ttml.replace('tts:unicodeBidi="embed"', 'tts:unicodeBidi="isolate"')
    assert qc_local.validate_ttml_xml(bad_isolate, require_rtl_marks=True)["ok"] is False
    bad_margin = good_ttml.replace('tts:origin="10% 75%"', 'tts:origin="10% 80%"')
    assert qc_local.validate_ttml_xml(bad_margin, require_rtl_marks=True)["ok"] is False


def test_png_cicp_helpers_and_headless_clip_audit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, make_png_bytes):
    """Pure-Python: W3C PNG cICP stdlib helpers, brand_assets delegation, and headless untagged clip rejection."""
    import importlib.util
    import zlib
    from pipeline import brand_assets, common

    raw_bytes = make_png_bytes(64, 36)
    raw_png = tmp_path / "raw.png"
    raw_png.write_bytes(raw_bytes)
    assert common.read_png_cicp_bytes(raw_bytes) is None and common.read_png_cicp(raw_png) is None
    tagged_bytes = common.inject_png_cicp_bytes(raw_bytes)
    assert common.read_png_cicp_bytes(tagged_bytes) == common.PNG_CICP_SRGB_PAYLOAD
    ihdr_len = struct.unpack(">I", tagged_bytes[8:12])[0]
    after_ihdr = 8 + 12 + ihdr_len
    chunk_len = struct.unpack(">I", tagged_bytes[after_ihdr : after_ihdr + 4])[0]
    chunk_type = tagged_bytes[after_ihdr + 4 : after_ihdr + 8]
    chunk_data = tagged_bytes[after_ihdr + 8 : after_ihdr + 8 + chunk_len]
    chunk_crc = struct.unpack(">I", tagged_bytes[after_ihdr + 8 + chunk_len : after_ihdr + 12 + chunk_len])[0]
    assert chunk_type == b"cICP" and chunk_len == 4 and chunk_data == common.PNG_CICP_SRGB_PAYLOAD
    assert chunk_crc == (zlib.crc32(chunk_type + chunk_data) & 0xFFFFFFFF)
    hdr_payload = b"\x09\x10\x00\x01"
    hdr_bytes = common.inject_png_cicp_bytes(tagged_bytes, cicp_payload=hdr_payload)
    assert common.read_png_cicp_bytes(hdr_bytes) == hdr_payload
    replaced = common.inject_png_cicp_bytes(hdr_bytes)
    assert common.read_png_cicp_bytes(replaced) == common.PNG_CICP_SRGB_PAYLOAD and replaced.count(b"cICP") == 1
    for bad in (b"not a png", b"\x89PNG\r\n\x1a\n\x00\x00\x00", tagged_bytes[:20]):
        with pytest.raises(ValueError):
            common.inject_png_cicp_bytes(bad)
    assert brand_assets.BRAND_PNG_CICP_SRGB == common.PNG_CICP_SRGB_PAYLOAD
    brand_test_png = tmp_path / "brand_test.png"
    brand_test_png.write_bytes(raw_bytes)
    brand_assets._brand_inject_png_cicp(brand_test_png)
    assert brand_assets._brand_read_png_cicp(brand_test_png) == common.PNG_CICP_SRGB_PAYLOAD
    ep_dir = tmp_path / "videos" / "ep"
    clips_dir = ep_dir / "clips"
    clips_dir.mkdir(parents=True)
    untagged_clip = clips_dir / "ch01_S01Untagged.png"
    untagged_clip.write_bytes(make_png_bytes(1280, 720))
    res_clips = qc_local.audit_clips_directory(episode_dir=ep_dir, repo_root=tmp_path)
    assert res_clips["ok"] is False and [f["file"] for f in res_clips["missing_cicp_files"]] == ["ch01_S01Untagged.png"]
    real_find_spec = importlib.util.find_spec
    monkeypatch.setattr(
        importlib.util,
        "find_spec",
        lambda name, *a, **kw: None if (name == "PIL" or name.startswith("PIL.")) else real_find_spec(name, *a, **kw),
    )
    res_headless = qc_local.audit_clips_directory(episode_dir=ep_dir, repo_root=tmp_path)
    assert res_headless["ok"] is False and [f["file"] for f in res_headless["missing_cicp_files"]] == [
        "ch01_S01Untagged.png"
    ]


@pytest.mark.requires_pil
def test_build_video_atomic_hd_png_save_emits_srgb_cicp(tmp_path: Path):
    """_atomic_save_exact_hd_png, _atomic_save_png_resized, and audit_rendered_pngs cICP enforcement."""
    from PIL import Image as pil_image
    from pipeline import build_video, common

    src_hd = tmp_path / "src_hd.png"
    pil_image.new("RGB", (1280, 720), (22, 8, 44)).save(src_hd)
    res_tagged_req = qc_local.audit_rendered_pngs([src_hd], require_cicp=True)
    assert res_tagged_req["ok"] is False and any("cICP" in v for v in res_tagged_req["violations"])
    dst_fast = tmp_path / "dst_fast.png"
    build_video._atomic_save_exact_hd_png(src_hd, dst_fast, (1280, 720))
    assert common.read_png_cicp(dst_fast) == common.PNG_CICP_SRGB_PAYLOAD
    src_small = tmp_path / "src_small.png"
    pil_image.new("RGB", (640, 360), (22, 8, 44)).save(src_small)
    dst_resized = tmp_path / "dst_resized.png"
    build_video._atomic_save_exact_hd_png(src_small, dst_resized, (1280, 720))
    assert common.read_png_cicp(dst_resized) == common.PNG_CICP_SRGB_PAYLOAD
    with pil_image.open(dst_resized) as im_r:
        assert im_r.size == (1280, 720)
    dst_direct = tmp_path / "dst_direct.png"
    build_video._atomic_save_png_resized(src_small, dst_direct, (1280, 720))
    assert common.read_png_cicp(dst_direct) == common.PNG_CICP_SRGB_PAYLOAD


def test_hevc_pass1_null_vui_hrd_sar_and_x264_8x8dct_flags(tmp_path: Path):
    """Verify HEVC pass-1 null muxer, H.265 VUI/HRD/SAR, H.264 8x8dct=1, and Arabic stream metadata flags."""
    p1_cmd, p2_cmd = audio_master.build_export_profile_two_pass_cmds(
        tmp_path / "in.mp4",
        tmp_path / "out.mp4",
        "youtube-8k60",
        passlogfile=tmp_path / "x265_pass",
        input_color_space="bt709",
        input_color_range="tv",
    )
    assert p1_cmd[-4:] == ["-an", "-f", "null", "-"] and os.devnull not in p1_cmd
    enc_p1 = audio_master.build_encode_cmd(
        tmp_path / "in.mp4",
        tmp_path / "a.wav",
        tmp_path / "out.mp4",
        "hevc",
        16,
        "slow",
        10.0,
        video_info={"r_frame_rate": "60/1", "color_space": "bt709", "color_range": "tv"},
        pass_num=1,
        passlogfile=tmp_path / "enc_pass",
    )
    assert enc_p1[-4:] == ["-an", "-f", "null", "-"] and os.devnull not in enc_p1
    x265_params = p2_cmd[p2_cmd.index("-x265-params") + 1]
    for tok in ("hrd=1", "overscan=show", "sar=1"):
        assert tok in x265_params
    assert "repeat-headers=1" not in x265_params
    hev1_spec = {**audio_master.get_export_profile("youtube-8k60"), "video_tag": "hev1"}
    hev1_args = audio_master._build_x265_video_args(preset="ultrafast", gop_frames=120, spec=hev1_spec)
    assert "repeat-headers=1" in hev1_args[hev1_args.index("-x265-params") + 1]
    assert "-sc_threshold" not in p2_cmd
    fb_args = audio_master._build_x264_video_args(
        preset="ultrafast", gop_frames=120, spec=audio_master.get_export_profile("facebook-1080p60")
    )
    def_x264_args = audio_master._build_x264_video_args(preset="ultrafast", gop_frames=120, spec=None)
    assert "8x8dct=1" in fb_args[fb_args.index("-x264-params") + 1]
    assert "8x8dct=1" in def_x264_args[def_x264_args.index("-x264-params") + 1]
    vf_unscaled = audio_master._build_video_filter_chain(width=None, height=None, fps=None, pix_fmt="yuv420p")
    assert "setsar=1" in vf_unscaled and vf_unscaled.index("setsar=1") < vf_unscaled.index("setparams=")
    enc_final = audio_master.build_encode_cmd(
        tmp_path / "in.mp4",
        tmp_path / "a.wav",
        tmp_path / "out.mp4",
        "hevc",
        16,
        "slow",
        10.0,
        video_info={"r_frame_rate": "60/1", "color_space": "bt709", "color_range": "tv"},
    )
    for cmd in (p2_cmd, enc_final):
        s = " ".join(cmd)
        assert "-map_metadata -1" in s and "-metadata:s:v:0 language=ara" in s and "-metadata:s:a:0 language=ara" in s


def test_mp4_mdhd_track_languages_and_udta_metadata_qc(make_mp4_box):
    """Verify MP4 mdhd track language decoding and udta leaked-metadata QC checks."""

    def _pack_lang(code: str) -> bytes:
        v = ((ord(code[0]) - 0x60) << 10) | ((ord(code[1]) - 0x60) << 5) | (ord(code[2]) - 0x60)
        return struct.pack(">H", v)

    def _mk_mp4(v_lang: str, a_lang: str, *, extra_moov: bytes = b"") -> bytes:
        colr = make_mp4_box(b"colr", b"nclx" + struct.pack(">HHHB", 1, 1, 1, 0))
        stsd = make_mp4_box(
            b"stsd", struct.pack(">4sI", b"\x00\x00\x00\x00", 1) + make_mp4_box(b"hvc1", b"\x00" * 78 + colr)
        )
        v_mdhd = make_mp4_box(b"mdhd", b"\x00" * 20 + _pack_lang(v_lang) + b"\x00\x00")
        a_mdhd = make_mp4_box(b"mdhd", b"\x01" + b"\x00" * 31 + _pack_lang(a_lang) + b"\x00\x00")
        v_trak = make_mp4_box(
            b"trak",
            make_mp4_box(
                b"mdia",
                v_mdhd
                + make_mp4_box(b"hdlr", b"\x00" * 8 + b"vide" + b"\x00" * 12)
                + make_mp4_box(b"minf", make_mp4_box(b"stbl", stsd)),
            ),
        )
        a_trak = make_mp4_box(
            b"trak", make_mp4_box(b"mdia", a_mdhd + make_mp4_box(b"hdlr", b"\x00" * 8 + b"soun" + b"\x00" * 12))
        )
        return (
            make_mp4_box(b"ftyp")
            + make_mp4_box(b"moov", v_trak + a_trak + extra_moov)
            + make_mp4_box(b"mdat", b"\x00" * 16)
        )

    clean = qc_core.inspect_mp4_stream(io.BytesIO(_mk_mp4("ara", "ara")))
    assert clean["track_languages"] == {"vide": "ara", "soun": "ara"} and clean["has_leaked_metadata"] is False
    dirty = qc_core.inspect_mp4_stream(io.BytesIO(_mk_mp4("und", "eng", extra_moov=make_mp4_box(b"udta", b"\x00" * 8))))
    assert dirty["track_languages"] == {"vide": "und", "soun": "eng"} and dirty["has_leaked_metadata"] is True
    probe = {
        "streams": [
            {
                "codec_type": "video",
                "codec_name": "hevc",
                "codec_tag_string": "hvc1",
                "profile": "Main",
                "level": 186,
                "field_order": "progressive",
                "pix_fmt": "yuv420p",
                "width": 7680,
                "height": 4320,
                "r_frame_rate": "60/1",
                "color_space": "bt709",
                "color_primaries": "bt709",
                "color_transfer": "bt709",
                "color_range": "tv",
                "bit_rate": "80000000",
                "duration": "10.0",
            },
            {"codec_type": "audio", "codec_name": "aac", "profile": "LC", "sample_rate": "48000", "duration": "10.0"},
        ],
        "format": {"duration": "10.0", "bit_rate": "80384000"},
    }
    ok_rep = qc_core.evaluate_export_encoding(probe, profile="youtube-8k60", mp4_info=clean)[1]
    assert (
        ok_rep["checks"]["container_track_languages"]["ok"] is True
        and ok_rep["checks"]["container_clean_metadata"]["ok"] is True
    )
    bad_rep = qc_core.evaluate_export_encoding(probe, profile="youtube-8k60", mp4_info=dirty)[1]
    assert (
        bad_rep["checks"]["container_track_languages"]["ok"] is False
        and bad_rep["checks"]["container_clean_metadata"]["ok"] is False
    )


def test_aac_priming_rebuild_mla_path_security_and_cli_parity(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, patch_attrs
):
    """Verify AAC pre-encode trimming removal, MP4 elst priming compensation, MLA path guard, and CLI parity."""
    for removed in ("AAC_PRIMING_TRIM_SAMPLES", "MIN_AAC_TRIM_DURATION_S", "_should_trim_aac_priming"):
        assert not hasattr(audio_master, removed)
    assert (
        audio_master.ECLIPSA_AUDIO_STANDARD == "AOMedia IAMF v1.0.0 / v1.1.0"
        and "RLI" in audio_master.OPTIMAL_MASTERING_STACK["captions"]["bidi_isolates"]
    )
    v_info = {"r_frame_rate": "60/1", "color_space": "bt709", "color_range": "tv"}
    mla_cmd = audio_master.build_mla_standalone_export_cmd(tmp_path / "dub.wav", tmp_path / "dub.m4a", dub_lang="en")
    mla_raw_aac_cmd = audio_master.build_mla_standalone_export_cmd(
        tmp_path / "dub.wav", tmp_path / "dub.aac", dub_lang="en"
    )
    prof_cmd = audio_master.build_export_profile_cmd(
        tmp_path / "v.mp4", tmp_path / "o.mp4", "youtube-8k60", audio_path=tmp_path / "a.wav"
    )
    enc_cmd = audio_master.build_encode_cmd(
        tmp_path / "v.mp4", tmp_path / "a.wav", tmp_path / "o.mp4", "hevc", 16, "slow", 10.0, video_info=v_info
    )
    for cmd in (mla_cmd, prof_cmd, enc_cmd):
        joined = " ".join(cmd)
        assert (
            "atrim=start_sample=1024" not in joined
            and "+faststart+negative_cts_offsets" in joined
            and "-use_editlist" in cmd
        )
    assert "-use_editlist" not in mla_raw_aac_cmd and "-movflags" not in mla_raw_aac_cmd
    vo_cmd = audio_master.build_export_profile_cmd(
        tmp_path / "v.mp4", tmp_path / "vo.mp4", "youtube-8k60", has_audio=False
    )
    prores_cmd = audio_master.build_encode_cmd(
        tmp_path / "v.mp4", tmp_path / "a.wav", tmp_path / "o.mov", "prores", 16, "slow", 10.0, video_info=v_info
    )
    assert "-use_editlist" in vo_cmd and "-use_editlist" in prores_cmd
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ValueError):
        audio_master.export_mla_audio_track(tmp_path / "dub.wav", out_path="-bad-dash-dir/out.m4a")
    assert not (tmp_path / "-bad-dash-dir").exists()
    parser = audio_master.build_arg_parser()
    assert parser.parse_args(["export-mla", "--voice", "v.wav", "--episode", "custom-ep"]).episode == "custom-ep"
    assert parser.parse_args(["master-tts", "--input", "v.wav", "--out", "o.m4a", "--format", "aac"]).language == "ara"
    assert (
        parser.parse_args(
            ["master-tts", "--input", "v.wav", "--out", "o.m4a", "--format", "aac", "--language", "fr"]
        ).language
        == "fr"
    )
    assert parser.parse_args(["measure-loudness", "--media", "clip.wav", "--max-lra", "14.0"]).max_lra == 14.0
    captured, captured_tts = {}, {}
    patch_attrs(
        audio_master,
        measure_loudness=lambda m, **kw: captured.update(kw) or {"within_target": True},
        master_gemini_tts_wav=lambda *a, **kw: (
            captured_tts.update(kw) or {"out_path": Path("o.m4a"), "iso_639_2": "fra"}
        ),
    )
    assert (
        audio_master.main(["measure-loudness", "--media", "clip.wav", "--max-lra", "14.5"]) == 0
        and captured["max_lra_lu"] == 14.5
    )
    assert (
        audio_master.main(["master-tts", "--input", "v.wav", "--out", "o.m4a", "--format", "aac", "--language", "fr"])
        == 0
        and captured_tts["language"] == "fr"
    )


def test_probe_keyframes_runtime_error_short_term_smax_duration_lra_and_publish_lra(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, make_ffprobe_payload
):
    """Verify probe_keyframes RuntimeError boundary, S_max + duration-aware LRA gating, and publish LRA/colr parity."""
    from pipeline import localization_and_publish as lp, qc_core

    assert qc_core.DEFAULT_MAX_SHORT_TERM_LUFS == -8.5
    bad_mp4, wav = tmp_path / "corrupt.mp4", tmp_path / "clip.wav"
    bad_mp4.write_bytes(b"bad")
    wav.write_bytes(b"RIFF")
    monkeypatch.setattr(
        qc_core, "run_subprocess", lambda *_a, **_kw: SimpleNamespace(returncode=1, stdout="", stderr="Invalid data")
    )
    with pytest.raises(RuntimeError, match="ffprobe exited with code 1"):
        qc_core.probe_keyframes(bad_mp4)
    cases = [
        (
            "Summary:\n  I: -14.0 LUFS\n  LRA: 8.5 LU\n  Peak: -1.5 dBFS\n",
            lambda r: r["short_term_max_lufs"] is None and r["lra_applicable"] is True and r["within_target"] is True,
        ),
        (
            "[Parsed_ebur128_0] t: 2.9 M: -14.0 S: -120.7 I: -14.0 LUFS LRA: 0.0 LU\n"
            "[Parsed_ebur128_0] t: 3.0 M: -14.0 S: -13.9 I: -14.0 LUFS LRA: 20.0 LU\nSummary:\n  I: -14.0 LUFS\n"
            "  LRA: 20.0 LU\n  Peak: -4.1 dBFS\n",
            lambda r: (
                r["lra_applicable"] is False
                and r["within_lra"] is True
                and r["within_target"] is True
                and r["short_term_max_lufs"] == -13.9
            ),
        ),
        (
            "[Parsed_ebur128_0] t: 3.1 M: -14.0 S: -12.0 I: -14.0 LUFS LRA: 14.5 LU\n"
            "[Parsed_ebur128_0] t: 5.0 M: -14.0 S: -11.2 I: -14.0 LUFS LRA: 14.5 LU\nSummary:\n  I: -14.0 LUFS\n"
            "  LRA: 14.5 LU\n  Peak: -1.5 dBFS\n",
            lambda r: r["lra_applicable"] is True and r["within_lra"] is False and r["within_target"] is False,
        ),
        (
            "[Parsed_ebur128_0] t: 3.1 M: -10.0 S: -7.2 I: -14.0 LUFS LRA: 5.0 LU\n"
            "[Parsed_ebur128_0] t: 5.0 M: -14.0 S: -12.0 I: -14.0 LUFS LRA: 5.0 LU\nSummary:\n  I: -14.0 LUFS\n"
            "  LRA: 5.0 LU\n  Peak: -1.5 dBFS\n",
            lambda r: (
                r["short_term_max_lufs"] == -7.2 and r["within_short_term"] is False and r["within_target"] is False
            ),
        ),
    ]
    for stderr_txt, check_fn in cases:
        monkeypatch.setattr(
            qc_core,
            "run_subprocess",
            lambda *_a, _s=stderr_txt, **_kw: SimpleNamespace(returncode=0, stdout="", stderr=_s),
        )
        assert check_fn(qc_core.measure_loudness(wav))
    probe_json = json.dumps(
        make_ffprobe_payload(1920, 1080, 42, 10000000, hevc=False, duration="10.0", format_bitrate_bps=10256000)
    )
    monkeypatch.setattr(
        lp, "run_subprocess", lambda *_a, **_kw: SimpleNamespace(returncode=0, stdout=probe_json, stderr="")
    )
    monkeypatch.setattr(
        lp._qc_core, "probe_keyframes", lambda *_a, **_kw: (_ for _ in ()).throw(RuntimeError("bad mp4"))
    )
    monkeypatch.setattr(
        lp._qc_core,
        "measure_loudness",
        lambda *_a, **_kw: {"integrated_lufs": -14.0, "true_peak_dbtp": -1.5, "lra_lu": 18.0, "parsed": True},
    )
    rep = lp.verify_master_export(bad_mp4, profile="facebook-1080p60")
    assert rep["passed"] is False and rep["checks"]["audio_loudness_peak"]["lra_lu"] == 18.0
    assert any("18.0 LU" in e for e in rep["errors"]) and any("colr/nclx" in f for f in rep["actionable_fixes"])


def test_ttml10_integer_alpha_canonical_validator_and_release_packaging_parity(tmp_path: Path, repo_ast_cache):
    """Verify TTML 1.0 integer alpha, canonical color/bidi validation, shipped tracks, and release packaging parity."""
    from pipeline import captions, localization_and_publish as lp

    xml_ar = captions.render_ttml_xml([{"start": 0.0, "end": 2.0, "lines": ["اختبار 2026"]}], language="ar")
    assert (
        'tts:backgroundColor="rgba(10, 14, 24, 217)"' in xml_ar
        and "0.85" not in xml_ar
        and "rgba(10, 14, 24, 0.85)" in captions.webvtt_style_block("ar")
    )
    assert all(
        captions.is_valid_ttml_color(c)
        for c in ("#F4F6FA", "#0A0E18D9", "white", "rgb(10, 14, 24)", "rgba(10, 14, 24, 217)")
    )
    assert not any(
        captions.is_valid_ttml_color(c)
        for c in ("rgba(10, 14, 24, 0.85)", "rgba(10, 14, 24, 256)", "rgb(-1, 0, 0)", "notacolor")
    )
    for bad_xml, tag in (
        (xml_ar.replace("rgba(10, 14, 24, 217)", "rgba(10, 14, 24, 0.85)"), "float_alpha"),
        (xml_ar.replace("rgba(10, 14, 24, 217)", "rgba(10, 14, 24, 256)"), "oob_alpha"),
        (xml_ar.replace('tts:unicodeBidi="embed"', 'tts:unicodeBidi="isolate"'), "isolate_bidi"),
    ):
        p = tmp_path / f"{tag}.ttml"
        p.write_text(bad_xml, encoding="utf-8")
        assert captions.validate_file(p, require_rtl_marks=False)[1] and lp.validate_ttml_track(
            p, expected_language="ar", expected_direction="rtl"
        )
    ep_cuts = build_video.extract_episode_shot_cuts("iraq-digital-govt")
    for lang, direction in (("ar", "rtl"), ("en", "ltr")):
        shipped = REPO_ROOT / "videos" / "iraq-digital-govt" / "captions" / f"captions.{lang}.ttml"
        assert "rgba(10, 14, 24, 217)" in repo_ast_cache.get_text(shipped)
        cues_p, probs = captions.validate_file(shipped, require_rtl_marks=(lang == "ar"), shot_cuts=ep_cuts)
        assert (
            len(cues_p) >= 403
            and not probs
            and not lp.validate_ttml_track(shipped, expected_language=lang, expected_direction=direction)
        )
    assert {"captions.ar.ttml", "captions.en.ttml"}.issubset(
        {p.name for p in build_video.discover_default_package_files()}
    )
    assert (
        "--validate-mla" in build_video.build_localization_cmd()
        and "--validate-mla" not in build_video.build_localization_cmd(validate_mla=False)
    )
    cmd_ep = build_video.build_localization_cmd(episode="other-episode")
    assert "--ar-ttml" in cmd_ep and "--en-ttml" in cmd_ep
    script_p = tmp_path / "script.txt"
    script_p.write_text(
        "وزارة الاقتصاد الرقمي تطلق منصة عراق باس للمعاملات الرقمية في العراق عام 2026.", encoding="utf-8"
    )
    srt_p, _vtt_p, n_cues, _ = audio_master.generate_captions_for_profile(
        script_path=script_p, out_dir=tmp_path / "cap_out"
    )
    assert n_cues >= 1 and srt_p.with_suffix(".ttml").is_file()
    custom_ttml = tmp_path / "custom_dir" / "custom.ar.ttml"
    ar_res = lp.compile_ar_captions_from_script(
        script_path=EPISODE_DIR / "script.txt",
        ar_srt_path=tmp_path / "out.ar.srt",
        ar_vtt_path=tmp_path / "out.ar.vtt",
        ar_ttml_path=custom_ttml,
        segments_path=EPISODE_DIR / "script_segments.json",
    )
    assert custom_ttml.is_file() and ar_res["ar_ttml"] == str(custom_ttml) and not (tmp_path / "out.ar.ttml").exists()
    cli_ns = lp.build_cli().parse_args([])
    assert cli_ns.ar_ttml is None and cli_ns.en_ttml is None


def test_merge_chapter_sfx_timelines_all_14_chapters_clamps_safely(tmp_path: Path):
    """merge_chapter_sfx_timelines handles mixed local/global and boundary-overrunning SFX across all 14 chapters."""
    sfx_dir = tmp_path / "sfx"
    sfx_dir.mkdir(parents=True, exist_ok=True)
    chapter_specs = []
    xfade_dur = 0.45
    for idx in range(14):
        ch = f"CH{idx + 1:02d}"
        t0 = max(0.0, idx * (30.0 - xfade_dur))
        # Include normal global event, local event, pre-chapter negative overrun, and post-chapter overrun
        pre_t = max(0.0, round(t0 - 1.25, 4))
        events = [
            {
                "t": round(t0 + 2.5, 4),
                "local_t": 2.5,
                "global_t": round(t0 + 2.5, 4),
                "is_global": True,
                "preset": "whoosh",
            },
            {"t": 12.0, "local_t": 12.0, "global_t": round(t0 + 12.0, 4), "is_global": False, "preset": "tick"},
            {"t": pre_t, "local_t": round(pre_t - t0, 4), "global_t": pre_t, "is_global": True, "preset": "whoosh"},
            {
                "t": round(t0 + 34.5, 4),
                "local_t": 34.5,
                "global_t": round(t0 + 34.5, 4),
                "is_global": True,
                "preset": "whoosh",
            },
        ]
        tl_path = sfx_dir / f"sfx-{ch.lower()}.timeline.json"
        payload = {"chapter": ch, "t0": t0, "global_timestamps": t0 > 0, "sounds": events}
        tl_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        chapter_specs.append({"chapter_id": ch, "duration": 30.0, "timeline_path": tl_path})
    merged_out = tmp_path / "merged.sfx.json"
    res, out_file = audio_master.merge_chapter_sfx_timelines(
        chapters=chapter_specs,
        xfade_dur=xfade_dur,
        sfx_dir=sfx_dir,
        out_path=merged_out,
        ensure_assets=False,
    )
    assert out_file == merged_out and merged_out.is_file()
    sounds = res.get("sounds", res.get("events", []))
    assert len(sounds) == 14 * 4
    assert len(res["clamped_warnings"]) == 27, "Expected 13 pre-chapter + 14 post-chapter clamped_warnings"
    total_dur = 14 * 30.0 - 13 * xfade_dur
    for ev in sounds:
        assert 0.0 <= float(ev["t"]) <= total_dur + 1e-6
    for w in res["clamped_warnings"]:
        assert {"chapter", "raw_t", "clamped_master_t", "clamped_local_t", "reason"}.issubset(w.keys())


def test_mp4_stream_udta_and_top_level_meta_edge_cases(make_mp4_box):
    """Pure-Python O(1) MP4 stream edge cases: empty moov/udta allowed; trak/udta and top-level meta flagged."""
    empty_udta_mp4 = (
        make_mp4_box(b"ftyp") + make_mp4_box(b"moov", make_mp4_box(b"udta", b"")) + make_mp4_box(b"mdat", b"\x00" * 8)
    )
    assert qc_core.inspect_mp4_stream(io.BytesIO(empty_udta_mp4))["has_leaked_metadata"] is False
    trak_udta_mp4 = (
        make_mp4_box(b"ftyp")
        + make_mp4_box(b"moov", make_mp4_box(b"trak", make_mp4_box(b"udta", b"leak")))
        + make_mp4_box(b"mdat", b"\x00" * 8)
    )
    assert qc_core.inspect_mp4_stream(io.BytesIO(trak_udta_mp4))["has_leaked_metadata"] is True
    top_meta_mp4 = (
        make_mp4_box(b"ftyp")
        + make_mp4_box(b"moov", b"")
        + make_mp4_box(b"meta", b"\x00\x00\x00\x00" + make_mp4_box(b"ilst", make_mp4_box(b"\xa9nam", b"x")))
        + make_mp4_box(b"mdat", b"\x00" * 8)
    )
    top_res = qc_core.inspect_mp4_stream(io.BytesIO(top_meta_mp4))
    assert top_res["has_leaked_metadata"] is True and any("©nam" in a for a in top_res["metadata_atoms"])


def _make_ffmpeg_bt709_video_and_wav(tmp_path: Path) -> tuple[Path, Path]:
    """Generate a 1s 1080p60 BT.709 MP4 and 48 kHz stereo WAV for FFmpeg integration tests."""
    src_vid, src_wav = tmp_path / "src_bt709.mp4", tmp_path / "src_voice.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=s=1920x1080:r=60:d=1.0",
            "-vf",
            "format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            "-colorspace",
            "bt709",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-color_range",
            "tv",
            str(src_vid),
        ],
        check=True,
        timeout=60,
    )
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "sine=f=440:r=48000:d=1.0",
            "-af",
            "volume=-16dB,aformat=channel_layouts=stereo",
            "-c:a",
            "pcm_s16le",
            "-ar",
            "48000",
            "-ac",
            "2",
            str(src_wav),
        ],
        check=True,
        timeout=60,
    )
    return src_vid, src_wav


@pytest.mark.requires_ffmpeg
@pytest.mark.requires_numpy
def test_ffmpeg_mp4_hygiene_ilst_inspection_and_mp4_facts(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Real FFmpeg MP4 hygiene, leaked ilst metadata detection, 12-key mp4_facts parity, and qc_core CLI gate."""
    from pipeline import localization_and_publish as loc, qc_core

    src_vid, src_wav = _make_ffmpeg_bt709_video_and_wav(tmp_path)
    out_prof, out_enc, tagged_mp4 = (
        tmp_path / "out_prof_fb.mp4",
        tmp_path / "out_enc_fb.mp4",
        tmp_path / "tagged_leak.mp4",
    )
    prof_cmd = audio_master.build_export_profile_cmd(
        src_vid,
        out_prof,
        "facebook-1080p60",
        audio_path=src_wav,
        preset="ultrafast",
        input_color_space="bt709",
        input_color_range="tv",
        video_duration=1.0,
        audio_duration=1.0,
    )
    enc_cmd = audio_master.build_encode_cmd(
        src_vid,
        src_wav,
        out_enc,
        "h264",
        None,
        "ultrafast",
        1.0,
        video_info={"r_frame_rate": "60/1", "color_space": "bt709", "color_range": "tv"},
        profile="facebook-1080p60",
    )
    for cmd, out_p in ((prof_cmd, out_prof), (enc_cmd, out_enc)):
        subprocess.run(cmd, check=True, timeout=120)
        atoms = qc_core.inspect_mp4(out_p)
        assert (
            atoms["edit_list"] is False
            and atoms["fast_start"] is True
            and atoms["colr_bt709_limited"] is True
            and atoms["track_languages"] == {"vide": "ara", "soun": "ara"}
            and atoms["has_leaked_metadata"] is False
        )
    prof_atoms = qc_core.inspect_mp4(out_prof)
    assert prof_atoms["metadata_atoms"] == []
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-v",
            "error",
            "-y",
            "-i",
            str(out_prof),
            "-c",
            "copy",
            "-metadata",
            "title=Leak",
            "-metadata",
            "comment=Secret",
            "-metadata:s:v:0",
            "language=eng",
            "-metadata:s:a:0",
            "language=eng",
            "-use_editlist",
            "0",
            "-movflags",
            "+faststart+negative_cts_offsets",
            str(tagged_mp4),
        ],
        check=True,
        timeout=60,
    )
    tagged_atoms = qc_core.inspect_mp4(tagged_mp4)
    assert (
        tagged_atoms["has_leaked_metadata"] is True
        and any("©nam" in a for a in tagged_atoms["metadata_atoms"])
        and any("©cmt" in a for a in tagged_atoms["metadata_atoms"])
    )
    ver_bad = loc.verify_master_export(tagged_mp4, profile="facebook-1080p60")
    assert (
        ver_bad["passed"] is False
        and ver_bad["checks"]["container_clean_metadata"]["ok"] is False
        and ver_bad["checks"]["container_track_languages"]["ok"] is False
    )
    assert any("-map_metadata -1" in fix for fix in ver_bad["actionable_fixes"]) and any(
        "language=ara" in fix for fix in ver_bad["actionable_fixes"]
    )
    facts_full = qc_core.mp4_facts(out_prof)
    assert len(facts_full) == 12 and set(facts_full.keys()) == set(prof_atoms.keys())
    qc_json, qc_md = tmp_path / "qc_tagged.json", tmp_path / "qc_tagged.md"
    monkeypatch.setattr(sys, "argv", ["qc_core.py", str(tagged_mp4), "--json", str(qc_json), "--report", str(qc_md)])
    with pytest.raises(SystemExit) as exc_info:
        qc_core.main()
    assert exc_info.value.code == 1
    fail_texts = [
        f["text"] for f in json.loads(qc_json.read_text(encoding="utf-8"))["findings"] if f.get("level") == "FAIL"
    ]
    assert any("container_clean_metadata" in t for t in fail_texts) and any(
        "container_track_languages" in t for t in fail_texts
    )


@pytest.mark.requires_ffmpeg
def test_ffmpeg_finalize_master_two_pass_and_guardrails(tmp_path: Path):
    """finalize_master two_pass=True executes both passes, cleans passlogs, and rejects prores/crf."""
    from pipeline import localization_and_publish as loc, qc_core

    src_vid, src_wav = _make_ffmpeg_bt709_video_and_wav(tmp_path)
    with pytest.raises(ValueError, match="two_pass"):
        audio_master.finalize_master(
            src_vid,
            src_wav,
            tmp_path / "bad_prores.mov",
            codec="prores",
            two_pass=True,
            auto_discover_timeline=False,
            tension_ducking=False,
        )
    with pytest.raises(ValueError, match="crf"):
        audio_master.finalize_master(
            src_vid,
            src_wav,
            tmp_path / "bad_crf.mp4",
            codec="h264",
            crf=18,
            two_pass=True,
            auto_discover_timeline=False,
            tension_ducking=False,
        )
    out_2pass = tmp_path / "final_2pass_fb.mp4"
    audio_master.finalize_master(
        src_vid,
        src_wav,
        out_2pass,
        profile="facebook-1080p60",
        preset="ultrafast",
        two_pass=True,
        auto_discover_timeline=False,
        tension_ducking=False,
    )
    assert out_2pass.is_file() and out_2pass.stat().st_size > 0 and not list(tmp_path.glob("*ffmpeg2pass*"))
    atoms_2p = qc_core.inspect_mp4(out_2pass)
    assert atoms_2p["edit_list"] is False and atoms_2p["fast_start"] is True and atoms_2p["colr_bt709_limited"] is True
    assert atoms_2p["track_languages"] == {"vide": "ara", "soun": "ara"} and atoms_2p["has_leaked_metadata"] is False
    ver_ok = loc.verify_master_export(out_2pass, profile="facebook-1080p60")
    for key in (
        "container_no_edit_list",
        "container_fast_start",
        "container_colr_bt709",
        "container_track_languages",
        "container_clean_metadata",
    ):
        assert ver_ok["checks"][key]["ok"] is True


def test_concat_chapters_delivery_cmd_profiles():
    """Pure-Python delivery-mode command generation for YouTube 8K60 and Facebook 1080p60."""
    yt_cmd = " ".join(
        audio_master.build_concat_chapters_cmd(
            ["ch1.mp4", "ch2.mp4"], "yt_out.mp4", durations=[5.0, 5.0], delivery=True, profile="youtube-8k60"
        )
    )
    for tok in (
        "[0:v]fps=60,settb=1/60000,setpts=PTS-STARTPTS[vin0]",
        "[1:v]fps=60,settb=1/60000,setpts=PTS-STARTPTS[vin1]",
        "libx265",
        "hvc1",
        "-map_metadata -1",
        "-metadata:s:v:0 language=ara",
        "-use_editlist 0",
        "+faststart+negative_cts_offsets",
    ):
        assert tok in yt_cmd
    fb_cmd = " ".join(
        audio_master.build_concat_chapters_cmd(
            ["ch1.mp4", "ch2.mp4"],
            "fb_out.mp4",
            durations=[5.0, 5.0],
            delivery=True,
            profile="facebook-1080p60",
        )
    )
    for tok in ("libx264", "-level:v 4.2", "-map_metadata -1", "-metadata:s:v:0 language=ara", "-use_editlist 0"):
        assert tok in fb_cmd


def _shift_stco_in_bytes(buf: bytearray, delta: int) -> None:
    """Shift 32-bit stco chunk offsets inside moov when injecting a box before mdat."""
    containers = {b"moov", b"trak", b"mdia", b"minf", b"stbl"}

    def _walk(s: int, e: int) -> None:
        p = s
        while p + 8 <= e:
            sz, btype = struct.unpack(">I4s", buf[p : p + 8])
            if sz < 8 or p + sz > e:
                break
            if btype in containers:
                _walk(p + 8, p + sz)
            elif btype == b"stco" and sz >= 16:
                count = struct.unpack(">I", buf[p + 12 : p + 16])[0]
                for i in range(count):
                    off_pos = p + 16 + i * 4
                    if off_pos + 4 <= p + sz:
                        struct.pack_into(">I", buf, off_pos, struct.unpack(">I", buf[off_pos : off_pos + 4])[0] + delta)
            p += sz

    _walk(0, len(buf))


@pytest.mark.requires_ffmpeg
def test_ffmpeg_concat_mixed_timescales_normalizes_60fps(tmp_path: Path):
    """Mixed-timescale (1/15360 vs 1/60000) chapter crossfade succeeds with exit 0 at 60 fps."""
    ch1, ch2 = tmp_path / "ch_15360.mp4", tmp_path / "ch_60000.mp4"
    for dest, timescale, color in ((ch1, 15360, "0x102030"), (ch2, 60000, "0x302010")):
        subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-v",
                "error",
                "-y",
                "-f",
                "lavfi",
                "-i",
                f"color=c={color}:s=320x180:r=60:d=1.2",
                "-c:v",
                "libx264",
                "-preset",
                "ultrafast",
                "-pix_fmt",
                "yuv420p",
                "-colorspace",
                "bt709",
                "-color_primaries",
                "bt709",
                "-color_trc",
                "bt709",
                "-color_range",
                "tv",
                "-video_track_timescale",
                str(timescale),
                str(dest),
            ],
            check=True,
            timeout=60,
        )
    concat_out = tmp_path / "concat_mixed.mp4"
    audio_master.concat_chapters_mezzanine(
        [ch1, ch2], concat_out, xfade_dur=0.25, mezzanine_codec="h264_lossless", delivery=False
    )
    assert concat_out.is_file() and concat_out.stat().st_size > 0
    assert audio_master.probe_media(concat_out)["video"]["r_frame_rate"] == "60/1"


@pytest.mark.requires_ffmpeg
def test_ffmpeg_c2pa_stripping_front_eof_and_atomicity(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, make_mp4_box):
    """FFmpeg-first C2PA stripping handles front-placed and EOF-placed JUMBF boxes and fails atomically."""
    clean_mp4 = tmp_path / "clean_ara.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=s=320x180:r=30:d=1.0",
            "-f",
            "lavfi",
            "-i",
            "sine=f=440:r=48000:d=1.0",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            "-colorspace",
            "bt709",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-color_range",
            "tv",
            "-c:a",
            "aac",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-map_metadata",
            "-1",
            "-metadata:s:v:0",
            "language=ara",
            "-metadata:s:a:0",
            "language=ara",
            "-use_editlist",
            "0",
            "-movflags",
            "+faststart+negative_cts_offsets",
            "-shortest",
            str(clean_mp4),
        ],
        check=True,
        timeout=60,
    )
    raw_clean = bytearray(clean_mp4.read_bytes())
    c2pa_box = make_mp4_box(b"uuid", package_delivery.C2PA_JUMBF_UUID + b"jumb\x00\x00\x00\x10c2pa.manifest")
    ftyp_sz = struct.unpack(">I", raw_clean[:4])[0]
    front_bytes = bytearray(raw_clean[:ftyp_sz] + c2pa_box + raw_clean[ftyp_sz:])
    _shift_stco_in_bytes(front_bytes, len(c2pa_box))
    front_c2pa, front_stripped = tmp_path / "front_c2pa.mp4", tmp_path / "front_stripped.mp4"
    front_c2pa.write_bytes(bytes(front_bytes))
    assert package_delivery.inspect_c2pa_jumbf(front_c2pa)["has_c2pa"] is True
    assert package_delivery.strip_c2pa_metadata(front_c2pa, front_stripped) is True
    assert package_delivery.inspect_c2pa_jumbf(front_stripped)["has_c2pa"] is False
    dec = subprocess.run(
        ["ffmpeg", "-hide_banner", "-v", "error", "-xerror", "-i", str(front_stripped), "-f", "null", "-"],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert dec.returncode == 0, dec.stderr
    eof_c2pa, eof_stripped = tmp_path / "eof_c2pa.mp4", tmp_path / "eof_stripped.mp4"
    eof_c2pa.write_bytes(bytes(raw_clean) + c2pa_box)
    assert package_delivery.inspect_c2pa_jumbf(eof_c2pa)["has_c2pa"] is True
    assert package_delivery.strip_c2pa_metadata(eof_c2pa, eof_stripped) is True
    assert package_delivery.inspect_c2pa_jumbf(eof_stripped)["has_c2pa"] is False
    eof_atoms = qc_core.inspect_mp4(eof_stripped)
    assert (
        eof_atoms["edit_list"] is False
        and eof_atoms["fast_start"] is True
        and eof_atoms["track_languages"] == {"vide": "ara", "soun": "ara"}
    )
    fail_dst = tmp_path / "should_not_exist.mp4"
    with monkeypatch.context() as mp:
        mp.setattr(package_delivery.shutil, "which", lambda _name: None)
        with pytest.raises(RuntimeError, match="ffmpeg not found"):
            package_delivery.strip_c2pa_metadata(eof_c2pa, fail_dst)
    assert not fail_dst.exists()


def test_empty_sfx_timeline_canonical_schema(tmp_path: Path):
    """Pure-Python check: merge_chapter_sfx_timelines([]) returns all 8 canonical schema keys."""
    empty_payload, empty_out = audio_master.merge_chapter_sfx_timelines(
        [],
        xfade_dur=0.45,
        sfx_dir=tmp_path / "sfx",
        out_path=tmp_path / "empty_sfx.json",
        ensure_assets=False,
    )
    assert empty_out.is_file()
    expected_keys = {
        "sounds",
        "timestamp_mode",
        "xfade_dur",
        "total_duration",
        "chapters",
        "layout_issues",
        "late_cues",
        "clamped_warnings",
    }
    assert expected_keys.issubset(empty_payload.keys())
    assert empty_payload["sounds"] == [] and empty_payload["timestamp_mode"] == "global"
    assert empty_payload["xfade_dur"] == 0.45 and empty_payload["total_duration"] == 0.0
    assert empty_payload["chapters"] == [] and empty_payload["clamped_warnings"] == []


@pytest.mark.requires_ffmpeg
def test_ffmpeg_sfx_bus_limiter_caps_overlapping_cues(tmp_path: Path):
    """_render_sfx_bus_stem caps 5 overlapping -20.0 dB cues at <= -20.0 dBFS."""
    cue_wav = tmp_path / "cue_0dbfs.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "sine=f=1000:r=48000:d=0.6",
            "-af",
            "aformat=channel_layouts=stereo",
            "-c:a",
            "pcm_s24le",
            "-ar",
            "48000",
            "-ac",
            "2",
            str(cue_wav),
        ],
        check=True,
        timeout=60,
    )
    sfx_bus_wav = tmp_path / "sfx_bus_overlap.wav"
    audio_master._render_sfx_bus_stem(
        [{"t": 0.2, "file": str(cue_wav), "gain_db": -20.0} for _ in range(5)], sfx_bus_wav, duration=1.5, timeout=60.0
    )
    vol_proc = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(sfx_bus_wav), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    m_max = re.search(r"max_volume:\s*(-?\d+(?:\.\d+)?)\s*dB", vol_proc.stderr)
    assert m_max is not None and float(m_max.group(1)) <= -19.8, vol_proc.stderr


def _measure_segment_lufs_and_tp(
    path: Path, start_s: float | None = None, end_s: float | None = None
) -> tuple[float, float]:
    af_parts = [f"atrim={start_s}:{end_s},asetpts=PTS-STARTPTS"] if (start_s is not None and end_s is not None) else []
    af_parts.append("loudnorm=I=-14:TP=-1:LRA=11:print_format=json")
    p = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(path), "-vn", "-af", ",".join(af_parts), "-f", "null", "-"],
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    from pipeline.common import parse_loudnorm_json_stderr

    parsed = parse_loudnorm_json_stderr(p.stderr)
    assert isinstance(parsed, dict), p.stderr
    return float(parsed["input_i"]), float(parsed["input_tp"])


def _measure_band_lufs(path: Path, freq_hz: float, start_s: float, end_s: float) -> float:
    af = f"atrim={start_s}:{end_s},asetpts=PTS-STARTPTS,bandpass=f={freq_hz}:w=40,ebur128=framelog=quiet"
    p = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(path), "-vn", "-af", af, "-f", "null", "-"],
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    val = audio_master._parse_ebur128_integrated_lufs(p.stderr)
    assert val is not None, p.stderr
    return val


@pytest.mark.requires_ffmpeg
@pytest.mark.parametrize(("label", "dub_vol_db"), [("normal_23", -20.0), ("quiet_41", -38.0)])
def test_ffmpeg_mla_speech_first_loudnorm_and_wcag_separation(tmp_path: Path, label: str, dub_vol_db: float):
    """Real FFmpeg MLA export enforces -14 LUFS, <=-1 dBTP, >=20 dB WCAG separation, and clean M4A tags."""
    me_wav = tmp_path / "me_stem_48khz.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "sine=f=220:r=48000:d=6.0",
            "-af",
            "volume=-24dB,aformat=channel_layouts=stereo",
            "-metadata",
            "title=LeakedME",
            "-c:a",
            "pcm_s24le",
            "-ar",
            "48000",
            "-ac",
            "2",
            str(me_wav),
        ],
        check=True,
        timeout=60,
    )
    dub_wav = tmp_path / f"dub_{label}.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "sine=f=500:r=24000:d=3.0",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=24000:cl=mono:d=3.0",
            "-filter_complex",
            f"[0:a]volume={dub_vol_db:.1f}dB[sp];[sp][1:a]concat=n=2:v=0:a=1[out]",
            "-map",
            "[out]",
            "-metadata",
            "title=LeakedDub",
            "-metadata",
            "artist=SecretActor",
            "-c:a",
            "pcm_s16le",
            "-ar",
            "24000",
            "-ac",
            "1",
            str(dub_wav),
        ],
        check=True,
        timeout=60,
    )
    mla_out = tmp_path / f"mla_{label}.m4a"
    rep = audio_master.export_mla_audio_track(dub_wav, mla_out, dub_lang="en", me_stem_path=me_wav, tts_mastering=True)
    assert rep["two_pass_loudnorm"] is True and mla_out.is_file() and rep["iso_639_2"] == "eng"
    full_lufs, full_tp = _measure_segment_lufs_and_tp(mla_out)
    wcag_sep_db = _measure_band_lufs(mla_out, 500.0, 0.3, 2.7) - _measure_band_lufs(mla_out, 220.0, 0.3, 2.7)
    assert -15.0 <= full_lufs <= -13.0 and full_tp <= -1.0 and wcag_sep_db >= 20.0
    mla_facts = qc_core.mp4_facts(mla_out)
    assert mla_facts["edit_list"] is False and mla_facts["fast_start"] is True and mla_facts["audio_language"] == "eng"
    mla_p1 = " ".join(
        audio_master.build_mla_standalone_export_cmd(
            dub_wav,
            mla_out,
            dub_lang="en",
            me_stem_path=me_wav,
            tts_mastering=True,
            voice_align_db=float(rep["voice_align_db"]),
            pass1_only=True,
        )
    )
    mla_cmd = " ".join(
        audio_master.build_mla_standalone_export_cmd(
            dub_wav,
            mla_out,
            dub_lang="en",
            me_stem_path=me_wav,
            tts_mastering=True,
            voice_align_db=float(rep["voice_align_db"]),
        )
    )
    assert "[mixed]" in mla_p1 and "sidechaincompress" in mla_p1 and audio_master.WCAG_BG_LIMITER_FILTER in mla_p1
    assert "[mixed]" in mla_cmd and mla_cmd.count("loudnorm=") == 1
    for flag in (
        "-use_editlist 0",
        "-map_metadata -1",
        "-metadata:s:a:0 language=eng",
        "-metadata:s:a:0 title=Dub (en)",
    ):
        assert flag in mla_cmd
    pr = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format_tags:stream_tags", "-of", "json", str(mla_out)],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    meta_j = json.loads(pr.stdout)
    fmt_tags = meta_j.get("format", {}).get("tags") or {}
    assert "title" not in fmt_tags and "artist" not in fmt_tags and "comment" not in fmt_tags
    assert ((meta_j.get("streams") or [{}])[0].get("tags") or {}).get("language") == "eng"


@pytest.mark.requires_ffmpeg
def test_ffmpeg_gemini_tts_m4a_hygiene_and_silent_dub_alignment(tmp_path: Path):
    """master_gemini_tts_wav M4A/ADTS outputs enforce clean tags/language, and silent dub aligns at 0.0 dB."""
    tagged_tts = tmp_path / "tagged_tts.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "sine=f=440:r=24000:d=1.0",
            "-metadata",
            "title=LeakedTTS",
            "-metadata",
            "comment=InternalPrompt",
            "-c:a",
            "pcm_s16le",
            "-ar",
            "24000",
            "-ac",
            "1",
            str(tagged_tts),
        ],
        check=True,
        timeout=60,
    )
    tts_m4a = tmp_path / "mastered_tts.m4a"
    assert audio_master.master_gemini_tts_wav(tagged_tts, tts_m4a, output_format="aac")["iso_639_2"] == "ara"
    tts_facts = qc_core.mp4_facts(tts_m4a)
    assert tts_facts["edit_list"] is False and tts_facts["fast_start"] is True and tts_facts["audio_language"] == "ara"
    pr_tts = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format_tags:stream_tags", "-of", "json", str(tts_m4a)],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    tts_meta_j = json.loads(pr_tts.stdout)
    tts_fmt_tags = tts_meta_j.get("format", {}).get("tags") or {}
    assert "title" not in tts_fmt_tags and "comment" not in tts_fmt_tags
    assert ((tts_meta_j.get("streams") or [{}])[0].get("tags") or {}).get("language") == "ara"
    tts_fr_m4a = tmp_path / "mastered_tts_fr.m4a"
    assert (
        audio_master.master_gemini_tts_wav(tagged_tts, tts_fr_m4a, output_format="aac", language="fr")["iso_639_2"]
        == "fra"
    )
    tts_fr_facts = qc_core.mp4_facts(tts_fr_m4a)
    assert (
        tts_fr_facts["edit_list"] is False
        and tts_fr_facts["fast_start"] is True
        and tts_fr_facts["audio_language"] == "fra"
    )
    tts_raw_aac = tmp_path / "mastered_tts_raw.aac"
    assert (
        audio_master.master_gemini_tts_wav(tagged_tts, tts_raw_aac, output_format="aac", language="en")["iso_639_2"]
        == "eng"
    )
    assert tts_raw_aac.is_file() and tts_raw_aac.stat().st_size > 0
    silent_dub = tmp_path / "silent_dub.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=24000:cl=mono:d=1.0",
            "-c:a",
            "pcm_s16le",
            "-ar",
            "24000",
            "-ac",
            "1",
            str(silent_dub),
        ],
        check=True,
        timeout=60,
    )
    assert audio_master.probe_voice_alignment_gain_db(silent_dub, target_lufs=-14.0) == 0.0


def _parse_tension_windows(filt: str) -> tuple[list[tuple[float, float]], list[tuple[float, float]]]:
    terms = [
        (float(a), float(b), float(d))
        for a, b, d in re.findall(r"if\(between\(t,([\d.]+),([\d.]+)\),(-?[\d.]+)\*", filt)
    ]
    return [(a, b) for a, b, d in terms if d > 0.0], [(a, b) for a, b, d in terms if d < 0.0]


@pytest.mark.requires_manim
def test_tension_ducking_drivers_sub_drop_and_staged_filters(tmp_path: Path, write_files):
    """Real Chapter01..Chapter14 cue_chapter_sfx exports align all 30 risers and emit 14 sub_drops."""
    import importlib

    if str(EPISODE_DIR) not in sys.path:
        sys.path.insert(0, str(EPISODE_DIR))
    drv = importlib.import_module("chapters.drivers")
    assert "sub_drop" in audio_master.TENSION_SFX_PRESETS and not hasattr(drv.ChapterDriver, "riser_at")
    chapters_payload, sub_drop_chapters, ch14_local_cues = [], 0, []
    for cls in drv.CHAPTER_DRIVERS:
        inst = object.__new__(cls)
        inst._ensure_sync_state()
        inst.cue_times = {k: float(t) for k, _, t in cls.word_cues}
        inst.cue_chapter_sfx()
        cues = list(inst._sfx_events)
        assert cues, f"{cls.__name__} emitted no SFX cues"
        sub_drop_chapters += int(any(e.get("preset") == "sub_drop" for e in cues))
        if cls.__name__ == "Chapter14":
            ch14_local_cues = cues
        chapters_payload.append(
            {"chapter_id": cls.chapter_id, "duration": max(float(e["t"]) for e in cues) + 10.0, "events": cues}
        )
    assert len(chapters_payload) == 14 and sub_drop_chapters == 14
    write_files({"voice.wav": b"", "music.wav": b""})
    voice_wav, music_wav = tmp_path / "voice.wav", tmp_path / "music.wav"
    ch14_riser = next(e for e in ch14_local_cues if e.get("label") == "ch14.rehook_three_tests")
    ch14_cmd = audio_master.build_dynamic_ducked_mix_cmd(
        voice_wav, tmp_path / "ch14_local.wav", duration=120.0, music_path=music_wav, sounds=[ch14_riser]
    )
    assert ch14_riser["t"] == pytest.approx(0.75, abs=1e-3) and all(
        tok in ch14_cmd[ch14_cmd.index("-filter_complex") + 1]
        for tok in ("adelay=0:all=1", "between(t,0.000,0.750)", "between(t,0.750,1.200)")
    )
    merged_payload, _ = audio_master.merge_chapter_sfx_timelines(
        chapters_payload, out_path=tmp_path / "merged_sfx.json", ensure_assets=False
    )
    merged = merged_payload["sounds"]
    risers = [
        e for e in merged if audio_master._normalize_preset_key(str(e["preset"])) in audio_master._TENSION_RISER_PRESETS
    ]
    assert (
        sum(audio_master._normalize_preset_key(str(e["preset"])) == "sub_drop" for e in merged) == 14
        and len(risers) == 30
    )
    ch14_m = next(e for e in risers if e.get("label") == "ch14.rehook_three_tests")
    assert ch14_m["t"] - audio_master.resolve_sfx_playback_start_s(ch14_m) == pytest.approx(1.0, abs=1e-3)
    filt = audio_master.build_tension_ducking_filter(merged, base_db=-26.0, wcag_ceiling_db=-23.5)
    swells, _ = _parse_tension_windows(filt)
    mix_fc = audio_master.build_dynamic_ducked_mix_cmd(
        voice_wav,
        tmp_path / "merged_mix.wav",
        duration=merged_payload["total_duration"],
        music_path=music_wav,
        sounds=merged,
    )
    mix_fc = mix_fc[mix_fc.index("-filter_complex") + 1]
    for r in risers:
        t_imp, t_st = round(float(r["t"]), 3), round(audio_master.resolve_sfx_playback_start_s(r), 3)
        assert f"adelay={int(round(t_st * 1000.0))}:all=1" in mix_fc and any(
            a <= t_st + 0.002 and b >= t_imp - 0.002 for a, b in swells
        )
        r_swells, r_dips = _parse_tension_windows(
            audio_master.build_tension_ducking_filter([r], base_db=-26.0, wcag_ceiling_db=-23.5)
        )
        assert r_swells == [(t_st, t_imp)] and all(max(0.0, min(t_imp, b) - max(t_st, a)) == 0.0 for a, b in r_dips)
    spans, max_mods = (
        [float(b) - float(a) for a, b in re.findall(r"between\(t,([\d.]+),([\d.]+)\)", filt)],
        [float(m) for m in re.findall(r"min\(([\d.]+),1\.0", filt)],
    )
    assert filt.count("volume='") >= 5 and spans and max(spans) <= 5.0 and max_mods and all(m > 1.33 for m in max_mods)


def test_ffmpeg_filter_script_cmd_temp_file_and_error_cleanup(tmp_path: Path):
    """ffmpeg_filter_script_cmd offloads long filtergraphs to temp scripts and cleans up on exit or exception."""
    filt = "volume='1.0':eval=frame," * 20 + "anull"
    big_cmd = ["ffmpeg", "-i", "in.wav", "-filter_complex", filt, str(tmp_path / "out.wav")]
    script_path: Path | None = None
    with audio_master.ffmpeg_filter_script_cmd(big_cmd, max_inline_chars=128) as exec_cmd:
        assert "-filter_complex_script" in exec_cmd and "-filter_complex" not in exec_cmd
        script_path = Path(exec_cmd[exec_cmd.index("-filter_complex_script") + 1])
        assert script_path.is_file() and script_path.read_text(encoding="utf-8") == filt
    assert script_path is not None and not script_path.exists()
    err_script: Path | None = None
    with pytest.raises(RuntimeError, match="boom"):
        with audio_master.ffmpeg_filter_script_cmd(big_cmd, max_inline_chars=128) as exec_cmd:
            err_script = Path(exec_cmd[exec_cmd.index("-filter_complex_script") + 1])
            assert err_script.is_file()
            raise RuntimeError("boom")
    assert err_script is not None and not err_script.exists()


@pytest.mark.requires_ffmpeg
def test_unified_swell_headroom_parity_across_mix_profile_and_me_exports(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Unified swell headroom preserves max_mod > 1.0 (~1.3335) across dynamic mix, profile mix, finalize, and M&E
    stems.
    """
    voice_wav, music_wav, sfx_riser, sfx_sub = (tmp_path / f"{n}.wav" for n in ("voice", "music", "riser", "sub_drop"))
    for path, freq in ((voice_wav, 440), (music_wav, 220), (sfx_riser, 660), (sfx_sub, 80)):
        subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-v",
                "error",
                "-y",
                "-f",
                "lavfi",
                "-i",
                f"sine=f={freq}:r=48000:d=2.5",
                "-af",
                "aformat=channel_layouts=stereo",
                "-c:a",
                "pcm_s24le",
                str(path),
            ],
            check=True,
            timeout=60,
        )
    cues = [
        {"t": 0.4, "file": str(sfx_riser), "preset": "tension_riser", "gain_db": -20.0},
        {"t": 1.6, "file": str(sfx_sub), "preset": "sub_drop", "gain_db": -20.5},
    ]
    assert audio_master.resolve_music_headroom_db(has_sfx=True, tension_events=cues) == (-26.0, -23.5, -20.0)
    dyn_cmd = audio_master.build_dynamic_ducked_mix_cmd(
        voice_wav, tmp_path / "dyn.wav", duration=2.5, music_path=music_wav, sounds=cues
    )
    dyn_fc = dyn_cmd[dyn_cmd.index("-filter_complex") + 1]
    dyn_mods = [float(m) for m in re.findall(r"min\(([\d.]+),1\.0", dyn_fc)]
    assert dyn_mods and dyn_mods[0] > 1.33 and "alimiter=limit=0.1000" in dyn_fc
    captured_profile_kw, orig_builder = [], audio_master.build_dynamic_ducked_mix_cmd
    cues_tl = tmp_path / "profile_cues.timeline.json"
    cues_tl.write_text(json.dumps({"sounds": cues}), encoding="utf-8")
    ref_mp4 = tmp_path / "ref.mp4"
    ref_mp4.write_bytes(b"mp4")
    orig_run_sub = audio_master.run_subprocess

    def _run_mix_only(cmd, **kw):
        if any(str(tmp_path / "prof_out.mp4") == str(a) for a in cmd):
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
        return orig_run_sub(cmd, **kw)

    with monkeypatch.context() as mp:
        mp.setattr(audio_master, "_probe_audio_duration_safe", lambda *_a, **_kw: 2.5)
        mp.setattr(
            audio_master,
            "_probe_export_input_media",
            lambda *_a, **_kw: ({"input_color_space": "bt709", "input_color_range": "tv"}, False, True),
        )
        mp.setattr(audio_master, "run_subprocess", _run_mix_only)
        mp.setattr(
            audio_master,
            "build_dynamic_ducked_mix_cmd",
            lambda *a, **kw: captured_profile_kw.append(dict(kw)) or orig_builder(*a, **kw),
        )
        audio_master.export_for_profile(
            ref_mp4,
            tmp_path / "prof_out.mp4",
            "facebook-1080p60",
            audio_path=voice_wav,
            music_path=music_wav,
            timeline_path=cues_tl,
            apply_loudnorm=False,
            video_duration=2.5,
        )
    assert captured_profile_kw and captured_profile_kw[0]["music_db"] == -26.0
    stems_dir = tmp_path / "stems"
    stem_res = audio_master.export_dubbing_stems(
        voice_wav, stems_dir, sounds=cues, music_path=music_wav, duration=2.5, base_dir=tmp_path
    )
    assert stem_res["manifest"]["spec"]["ducking_headroom_db"] == -26.0
    me_vol = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-i",
            str(stems_dir / "me_stem_48khz.wav"),
            "-af",
            "volumedetect",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    m_max = re.search(r"max_volume:\s*(-?\d+(?:\.\d+)?)\s*dB", me_vol.stderr)
    assert m_max is not None and float(m_max.group(1)) <= -19.8


@pytest.mark.requires_ffmpeg
def test_voice_gain_staging_aac_true_peak_and_quiet_wcag_separation(tmp_path: Path):
    """Pre-dynamics voice alignment + -1.5 dBTP AAC headroom keep transient AAC <= -1.0 dBTP and quiet voice >= 20 dB
    WCAG.
    """
    tts_chain = audio_master.build_tts_mastering_filter(voice_align_db=6.0, include_loudnorm=False)
    assert (
        tts_chain.index("deesser=")
        < tts_chain.index("volume=6.00dB")
        < tts_chain.index("acompressor=")
        < tts_chain.index("alimiter=limit=0.7079")
    )
    ln_stats = {"input_i": -14.0, "input_tp": -3.0, "input_lra": 5.0, "input_thresh": -24.0, "target_offset": 0.0}
    p2_aac = " ".join(
        audio_master.build_normalise_pass2_cmd(
            tmp_path / "in.wav", tmp_path / "out.wav", -14.0, -1.0, ln_stats, aac_headroom=True
        )
    )
    p2_wav = " ".join(
        audio_master.build_normalise_pass2_cmd(
            tmp_path / "in.wav", tmp_path / "out.wav", -14.0, -1.0, ln_stats, aac_headroom=False
        )
    )
    assert "TP=-1.5" in p2_aac and audio_master.AAC_PEAK_LIMITER_FILTER in p2_aac
    assert (
        "TP=-1.2" in p2_wav
        and audio_master.PCM_PEAK_LIMITER_FILTER in p2_wav
        and audio_master.AAC_PEAK_LIMITER_FILTER not in p2_wav
    )
    speech_wav, me_wav = tmp_path / "transient_speech_24k.wav", tmp_path / "me_stem.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            (
                "aevalsrc=exprs='0.85*sin(2*PI*240*t)*exp(-mod(t,0.5)*14)"
                "+0.45*sin(2*PI*1800*t)*lt(mod(t,0.5),0.025)"
                "+0.15*sin(2*PI*520*t)*lt(mod(t,0.5),0.32)':s=24000:d=15"
            ),
            "-c:a",
            "pcm_s16le",
            "-ar",
            "24000",
            "-ac",
            "1",
            str(speech_wav),
        ],
        check=True,
        timeout=60,
    )
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "sine=f=220:r=48000:d=15",
            "-af",
            "volume=-24dB,aformat=channel_layouts=stereo",
            "-c:a",
            "pcm_s24le",
            str(me_wav),
        ],
        check=True,
        timeout=60,
    )
    for mode_name, me_arg in (("solo", None), ("me", me_wav)):
        out_m4a = tmp_path / f"mla_{mode_name}.m4a"
        rep = audio_master.export_mla_audio_track(
            speech_wav, out_m4a, dub_lang="en", me_stem_path=me_arg, tts_mastering=True
        )
        qc = qc_core.measure_loudness(out_m4a)
        assert (
            float(rep["pass1_measured"]["input_tp"]) <= -2.8
            and qc["within_tp"] is True
            and qc["within_target"] is True
            and float(qc["true_peak_dbtp"]) <= -1.0
        )
    for out_p, fmt in ((tmp_path / "tts.m4a", "aac"), (tmp_path / "tts.wav", "wav")):
        audio_master.master_gemini_tts_wav(speech_wav, out_p, output_format=fmt)
        qc = qc_core.measure_loudness(out_p)
        assert qc["within_tp"] is True and float(qc["true_peak_dbtp"]) <= -1.0
    quiet_v, loud_m, vid, fin_mp4 = tmp_path / "qv.wav", tmp_path / "lm.wav", tmp_path / "v.mp4", tmp_path / "fin.mp4"
    for p, f, vol in ((quiet_v, 500, -32), (loud_m, 220, -1)):
        subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-v",
                "error",
                "-y",
                "-f",
                "lavfi",
                "-i",
                f"sine=f={f}:r=48000:d=4",
                "-af",
                f"volume={vol}dB,aformat=channel_layouts=stereo",
                "-c:a",
                "pcm_s24le",
                str(p),
            ],
            check=True,
            timeout=60,
        )
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=black:s=320x180:r=30:d=4",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(vid),
        ],
        check=True,
        timeout=60,
    )
    audio_master.finalize_master(
        vid,
        quiet_v,
        fin_mp4,
        music_path=loud_m,
        music_db=-22.0,
        codec="h264",
        preset="ultrafast",
        auto_discover_timeline=False,
        tension_ducking=True,
    )

    def _band(freq: float) -> float:
        val = audio_master._parse_ebur128_integrated_lufs(
            subprocess.run(
                [
                    "ffmpeg",
                    "-hide_banner",
                    "-i",
                    str(fin_mp4),
                    "-vn",
                    "-af",
                    f"atrim=0.5:3.5,asetpts=PTS-STARTPTS,bandpass=f={freq}:w=40,ebur128=framelog=quiet",
                    "-f",
                    "null",
                    "-",
                ],
                capture_output=True,
                text=True,
                check=True,
                timeout=60,
            ).stderr
        )
        assert val is not None
        return val

    assert (_band(500.0) - _band(220.0)) >= 20.0 and qc_core.measure_loudness(fin_mp4)["within_tp"] is True


@pytest.mark.parametrize(
    ("format_tags", "loudness", "expected_passed", "extra_check"),
    [
        (
            {},
            {
                "integrated_lufs": -39.8,
                "true_peak_dbtp": -20.0,
                "lra_lu": 2.0,
                "short_term_max_lufs": -35.0,
                "lra_applicable": True,
                "parsed": True,
            },
            False,
            lambda r: r["checks"]["audio_loudness_peak"]["integrated_lufs"] == -39.8,
        ),
        (
            {"integrated_lufs": "-14.0", "true_peak_dbtp": "-1.5"},
            {
                "integrated_lufs": -39.8,
                "true_peak_dbtp": -20.0,
                "lra_lu": 2.0,
                "short_term_max_lufs": -35.0,
                "lra_applicable": True,
                "parsed": True,
            },
            False,
            lambda r: r["checks"]["audio_loudness_peak"]["integrated_lufs"] == -39.8,
        ),
        (
            {},
            {
                "integrated_lufs": -14.0,
                "true_peak_dbtp": -1.5,
                "lra_lu": 6.0,
                "short_term_max_lufs": -7.4,
                "lra_applicable": True,
                "parsed": True,
            },
            False,
            lambda r: (
                r["checks"]["audio_loudness_peak"]["short_term_max_lufs"] == -7.4
                and r["checks"]["audio_loudness_peak"]["max_short_term_lufs"] == -8.5
                and any("short-term" in e.lower() for e in r["errors"])
            ),
        ),
        (
            {},
            {
                "integrated_lufs": -14.0,
                "true_peak_dbtp": -1.5,
                "lra_lu": 18.0,
                "short_term_max_lufs": None,
                "lra_applicable": False,
                "parsed": True,
            },
            True,
            lambda r: r["checks"]["audio_loudness_peak"]["lra_applicable"] is False,
        ),
    ],
)
def test_verify_master_export_default_loudness_fail_closed_and_short_term_propagation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    make_bt709_mp4,
    make_ffprobe_payload,
    format_tags,
    loudness,
    expected_passed,
    extra_check,
):
    """verify_master_export enforces default-on loudness, rejects forged/quiet/burst audio, and propagates
    lra_applicable.
    """
    mp4 = tmp_path / "fb_master.mp4"
    mp4.write_bytes(make_bt709_mp4(b"avc1"))
    kf_json = json.dumps({"packets": [{"flags": "K_"}, {"flags": "__"}]})
    pj = json.dumps(
        make_ffprobe_payload(
            1920, 1080, 42, 10000000, duration="12.0", format_tags=format_tags, format_bitrate_bps=10256000
        )
    )
    monkeypatch.setattr(
        lap,
        "run_subprocess",
        lambda argv, **_kw: SimpleNamespace(
            returncode=0, stdout=kf_json if any("packet=" in str(a) for a in argv) else pj, stderr=""
        ),
    )
    monkeypatch.setattr(
        lap._qc_core,
        "probe_keyframes",
        lambda *_a, **_kw: {"total_frames": 120, "keyframe_indices": [0, 60], "max_gop_frames": 60},
    )
    monkeypatch.setattr(lap._qc_core, "measure_loudness", lambda *_a, **_kw: dict(loudness))
    rep = lap.verify_master_export(mp4, profile="facebook-1080p60")
    assert (
        rep["passed"] is expected_passed
        and rep["checks"]["audio_loudness_peak"]["ok"] is expected_passed
        and extra_check(rep)
    )
    if expected_passed:
        called_kw: list[dict] = []
        monkeypatch.setattr(lap, "verify_master_export", lambda **kw: called_kw.append(kw) or {"passed": True})
        assert lap.main(["--verify-master", str(mp4), "--profile", "facebook-1080p60"]) == 0
        assert len(called_kw) == 1 and "measure_loudness" not in called_kw[0]
        for removed_flag in ("--skip-loudness", "--measure-loudness"):
            with pytest.raises(SystemExit) as exc:
                lap.main(["--verify-master", str(mp4), "--profile", "facebook-1080p60", removed_flag])
            assert exc.value.code == 2


def test_voice_alignment_parity_in_voice_only_finalize_and_dialogue_stem(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, patch_attrs
):
    """Voice-only _run_finalize_pipeline and _render_dialogue_stem apply pre-dynamics alignment gain when
    tts_mastering=True.
    """
    vid, voice = tmp_path / "in.mp4", tmp_path / "quiet_tts.wav"
    vid.write_bytes(b"mp4")
    _write_test_wav(voice, channels=1, rate=24000, seconds=1.0, silent=False)
    fake_ebur128 = "  Summary:\n    Integrated loudness:\n      I:         -25.0 LUFS\n"
    fake_ln_json = json.dumps(
        {"input_i": "-14.2", "input_tp": "-3.1", "input_lra": "4.8", "input_thresh": "-24.5", "target_offset": "0.2"}
    )

    def _mk_runner(bucket: list[list[str]], stdout: str):
        def _run(argv, **_kw):
            cmd = [str(a) for a in argv]
            bucket.append(cmd)
            return subprocess.CompletedProcess(
                cmd, 0, stdout=stdout, stderr=fake_ebur128 if any("ebur128" in a for a in cmd) else fake_ln_json
            )

        return _run

    fin_cmds: list[list[str]] = []
    fin_run = _mk_runner(fin_cmds, "2.0\n")
    monkeypatch.setattr(audio_master.subprocess, "run", fin_run)
    patch_attrs(
        audio_master,
        _run_cmd=lambda argv, **_kw: fin_run(argv),
        probe_media=lambda *_a, **_kw: {
            "duration": 2.0,
            "pix_fmt": "yuv420p",
            "color_space": "bt709",
            "video": {"r_frame_rate": "60/1", "color_space": "bt709", "color_range": "tv", "pix_fmt": "yuv420p"},
        },
        ffmpeg_supports_soxr=lambda *_a, **_kw: False,
    )
    audio_master._run_finalize_pipeline(
        vid,
        voice,
        tmp_path / "voice_only.mp4",
        sounds=[],
        music_path=None,
        music_db=-26.0,
        standard="youtube",
        codec="h264",
        crf=16,
        preset="ultrafast",
        profile=None,
        voice_pcm=False,
        tts_mastering=True,
        base_dir=tmp_path,
        timeout=30.0,
    )
    assert any(any("ebur128" in a for a in c) for c in fin_cmds)
    mix_fg = next(c[c.index("-filter_complex") + 1] for c in fin_cmds if "-filter_complex" in c)
    assert (
        mix_fg.index("deesser=")
        < mix_fg.index("volume=11.00dB")
        < mix_fg.index("acompressor=")
        < mix_fg.index("alimiter=limit=0.7079")
    )
    stem_cmds: list[list[str]] = []
    monkeypatch.setattr(audio_master.subprocess, "run", _mk_runner(stem_cmds, ""))
    audio_master._render_dialogue_stem(
        voice,
        tmp_path / "dialogue_tts.wav",
        duration=2.0,
        lufs=-14.0,
        tp=-1.0,
        timeout=30.0,
        use_soxr=False,
        tts_mastering=True,
    )
    assert len(stem_cmds) == 3 and any("ebur128" in a for a in stem_cmds[0])
    for pass_cmd in stem_cmds[1:]:
        af = pass_cmd[pass_cmd.index("-af") + 1]
        assert (
            af.index("deesser=")
            < af.index("volume=11.00dB")
            < af.index("acompressor=")
            < af.index("alimiter=limit=0.7079")
        )


def test_profile_export_aac_true_peak_headroom_and_post_loudnorm_limiter(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Profile exports enforce -1.5 dBTP headroom and AAC_PEAK_LIMITER_FILTER across loudnorm, fallback, and TTS paths.
    """
    measured = {
        "input_i": "-16.0",
        "input_tp": "-2.0",
        "input_lra": "5.5",
        "input_thresh": "-26.2",
        "target_offset": "0.1",
    }
    for prof in ("youtube-8k60", "facebook-1080p60"):
        af_ln = audio_master.build_export_profile_cmd(
            "in.mp4",
            f"out_{prof}.mp4",
            prof,
            audio_path="voice.wav",
            use_soxr=False,
            measured_loudnorm=measured,
            video_duration=4.0,
        )
        af_ln = af_ln[af_ln.index("-af") + 1]
        assert (
            "TP=-1.5" in af_ln
            and "TP=-1.0" not in af_ln
            and af_ln.index("loudnorm=") < af_ln.index(audio_master.AAC_PEAK_LIMITER_FILTER)
        )
        af_fb = audio_master.build_export_profile_cmd(
            "in.mp4",
            f"out_fb_{prof}.mp4",
            prof,
            audio_path="voice.wav",
            use_soxr=False,
            measured_loudnorm=None,
            video_duration=4.0,
        )
        assert (
            audio_master.AAC_PEAK_LIMITER_FILTER in af_fb[af_fb.index("-af") + 1]
            and audio_master.PEAK_LIMITER_FILTER not in af_fb[af_fb.index("-af") + 1]
        )
        af_no = audio_master.build_export_profile_cmd(
            "in.mp4",
            f"out_noln_{prof}.mp4",
            prof,
            audio_path="voice.wav",
            use_soxr=False,
            apply_loudnorm=False,
            video_duration=4.0,
        )
        assert audio_master.AAC_PEAK_LIMITER_FILTER in af_no[af_no.index("-af") + 1]
    af_pcm, _ = audio_master._build_export_audio_filter(
        apply_loudnorm=True,
        lufs=-14.0,
        tp=-1.0,
        use_soxr=False,
        measured_loudnorm=measured,
        loudnorm_pad_duration_s=None,
        audio_duration=4.0,
        video_duration=4.0,
        aac_headroom=False,
    )
    assert (
        "TP=-1.2" in af_pcm
        and audio_master.PCM_PEAK_LIMITER_FILTER in af_pcm
        and audio_master.AAC_PEAK_LIMITER_FILTER not in af_pcm
    )
    vid, aud = tmp_path / "in.mp4", tmp_path / "tts.wav"
    vid.write_bytes(b"mp4")
    _write_test_wav(aud, channels=1, rate=24000, seconds=2.0, silent=False)
    fake_json, seen_cmds = json.dumps(measured), []
    monkeypatch.setattr(audio_master, "ffmpeg_supports_libx265", lambda **_kw: True)
    monkeypatch.setattr(audio_master, "ffmpeg_supports_soxr", lambda **_kw: False)
    monkeypatch.setattr(audio_master, "probe_video_color_space", lambda *_a, **_kw: "bt709")
    monkeypatch.setattr(audio_master, "probe_video_field_order", lambda *_a, **_kw: "progressive")
    monkeypatch.setattr(audio_master, "_probe_audio_duration_safe", lambda *_a, **_kw: 2.0)
    monkeypatch.setattr(
        audio_master,
        "probe_media",
        lambda *_a, **_kw: {
            "duration": 2.0,
            "video": {"color_space": "bt709", "color_range": "tv", "field_order": "progressive"},
            "audio": {"codec_name": "aac"},
        },
    )
    monkeypatch.setattr(
        audio_master.subprocess,
        "run",
        lambda argv, **_kw: (
            seen_cmds.append([str(x) for x in argv])
            or subprocess.CompletedProcess(argv, 0, stdout="2.0\n", stderr=fake_json)
        ),
    )
    for prof in ("youtube-8k60", "facebook-1080p60"):
        for tts in (False, True):
            seen_cmds.clear()
            audio_master.export_for_profile(
                vid, tmp_path / f"{'tts' if tts else 'std'}_{prof}.mp4", prof, audio_path=aud, tts_mastering=tts
            )
            ln_afs = [c[c.index("-af") + 1] for c in seen_cmds if "-af" in c and "loudnorm=" in c[c.index("-af") + 1]]
            assert (
                len(ln_afs) == 2
                and all("TP=-1.5" in af for af in ln_afs)
                and audio_master.AAC_PEAK_LIMITER_FILTER in ln_afs[1]
            )
            if tts:
                assert audio_master.AAC_PEAK_LIMITER_FILTER in seen_cmds[-1][seen_cmds[-1].index("-af") + 1]


def test_drivers_riser_lead_in_and_sfx_preset_unification(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, repo_ast_cache
):
    """Unified event-time contract: no riser_at shim, shared playback-start helper across all mix/stem builders."""
    from components import tokens

    assert audio_master.SFX_PRESETS is tokens.SFX_PRESETS
    assert all(float(p["gain_db"]) <= tokens.SFX_MAX_GAIN_DB + 1e-9 for p in tokens.SFX_PRESETS.values())
    drivers_path = REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters" / "drivers.py"
    assert repo_ast_cache.find_func(drivers_path, "riser_at") is None
    assert "riser_at" not in repo_ast_cache.call_names(repo_ast_cache.get_tree(drivers_path))
    for p in audio_master._TENSION_RISER_PRESETS:
        assert audio_master.resolve_sfx_playback_start_s({"t": 8.90, "preset": p}) == pytest.approx(7.90)
        assert audio_master.resolve_sfx_playback_start_s({"t": 0.77, "preset": p}) == pytest.approx(0.0)
    for p in ("stinger", "sub_drop", "alert", "hero_pop", "transition", "counter_tick"):
        assert audio_master.resolve_sfx_playback_start_s({"t": 8.90, "preset": p}) == pytest.approx(8.90)
    voice_wav, music_wav, riser_wav, stinger_wav = (
        tmp_path / f"{n}.wav" for n in ("voice", "music", "riser", "stinger")
    )
    for p in (voice_wav, music_wav, riser_wav, stinger_wav):
        p.write_bytes(b"")
    cues = [
        {"t": 0.77, "preset": "riser", "file": str(riser_wav), "gain_db": -21.5, "label": "ch14.rehook_three_tests"},
        {"t": 8.90, "preset": "tension_riser", "file": str(riser_wav), "gain_db": -21.0},
        {"t": 8.90, "preset": "stinger", "file": str(stinger_wav), "gain_db": -20.5},
    ]
    dyn_cmd = audio_master.build_dynamic_ducked_mix_cmd(
        voice_wav, tmp_path / "dyn.wav", duration=15.0, music_path=music_wav, sounds=cues, base_dir=tmp_path
    )
    mix_cmd = audio_master.build_mix_cmd(
        voice_wav, cues, music_wav, None, 15.0, tmp_path / "mix.wav", base_dir=tmp_path
    )
    captured_cmds: list[list[str]] = []
    monkeypatch.setattr(audio_master, "run_subprocess", lambda cmd, **_kw: captured_cmds.append(list(cmd)))
    audio_master._render_sfx_bus_stem(cues, tmp_path / "sfx.wav", duration=15.0, timeout=30.0)
    audio_master._render_me_stem(
        tmp_path / "sfx.wav",
        tmp_path / "me.wav",
        music_path=music_wav,
        music_db=None,
        duration=15.0,
        timeout=30.0,
        tension_events=cues,
    )
    for cmd in (dyn_cmd, mix_cmd, captured_cmds[0]):
        fc = cmd[cmd.index("-filter_complex") + 1]
        assert all(tok in fc for tok in ("adelay=0:all=1", "adelay=7900:all=1", "adelay=8900:all=1"))
    for cmd in (dyn_cmd, captured_cmds[1]):
        fc = cmd[cmd.index("-filter_complex") + 1]
        assert all(
            tok in fc
            for tok in (
                "between(t,0.000,0.770)",
                "between(t,0.770,1.220)",
                "between(t,7.900,8.900)",
                "between(t,8.900,9.350)",
            )
        )
    merged_riser = audio_master.merge_chapter_sfx_timelines(
        [
            {"chapter_id": "ch13", "duration": 100.0, "events": []},
            {"chapter_id": "ch14", "duration": 120.0, "events": [cues[0]]},
        ],
        out_path=tmp_path / "merged_ch14.json",
        ensure_assets=False,
    )[0]["sounds"][0]
    assert merged_riser["t"] - audio_master.resolve_sfx_playback_start_s(merged_riser) == pytest.approx(1.0, abs=1e-3)


def test_tension_ducking_pre_impact_swell_and_single_pass_loudnorm_fallback():
    flt = audio_master.build_tension_ducking_filter(
        [{"t": 8.90, "preset": "tension_riser"}, {"t": 8.90, "preset": "stinger"}],
        base_db=-26.0,
        swell_db=2.5,
        dip_db=-5.5,
        swell_window_s=1.0,
        dip_window_s=0.45,
    )
    swells, dips = _parse_tension_windows(flt)
    assert (
        swells == [(7.9, 8.9)]
        and dips == [(8.9, 9.35)]
        and all(max(0.0, min(8.9, b) - max(7.9, a)) == 0.0 for a, b in dips)
    )
    assert _parse_tension_windows(
        audio_master.build_tension_ducking_filter(
            [{"t": 0.77, "preset": "riser"}], base_db=-26.0, swell_db=2.5, dip_db=-5.5
        )
    ) == ([(0.0, 0.77)], [(0.77, 1.22)])
    af, extra = audio_master._build_export_audio_filter(
        apply_loudnorm=True,
        lufs=-14.0,
        tp=-1.0,
        use_soxr=False,
        measured_loudnorm=None,
        loudnorm_pad_duration_s=None,
        audio_duration=5.0,
        video_duration=5.0,
    )
    assert (
        "loudnorm=I=-14.0:TP=-1.5" in af
        and af.index("loudnorm=") < af.index(audio_master.AAC_PEAK_LIMITER_FILTER)
        and "-shortest" in extra
    )
    with pytest.raises(ValueError, match="measured_loudnorm"):
        audio_master._build_export_audio_filter(
            apply_loudnorm=True,
            lufs=-14.0,
            tp=-1.0,
            use_soxr=False,
            measured_loudnorm=None,
            loudnorm_pad_duration_s=None,
            audio_duration=5.0,
            video_duration=5.0,
            require_measured_loudnorm=True,
        )


def test_publish_manifest_dubbing_tolerance_and_cadence_voice_chain(tmp_path: Path, repo_ast_cache, write_json):
    """Verify dubbing tolerance/peak rejection (incl. bools) and voice_chain parity on export profiles."""
    import copy

    base_manifest = repo_ast_cache.get_json(REPO_ROOT / "videos" / "iraq-digital-govt" / "localization_manifest.json")
    errs: list[str] = []
    assert lap._verify_dubbing_wcag_spec(base_manifest, errs) is True and errs == []
    for field, bad_vals in (
        ("loudness_tolerance_lu", (None, True, False, 1.5, 0.0, -0.5, float("nan"), float("inf"))),
        ("true_peak_max_dbtp", (None, True, False, -0.5, 0.0, 1.0, float("nan"))),
    ):
        for bad_v in bad_vals:
            mut = copy.deepcopy(base_manifest)
            mut["dubbing_me_stem_spec"].pop(field, None) if bad_v is None else mut["dubbing_me_stem_spec"].__setitem__(
                field, bad_v
            )
            e: list[str] = []
            assert lap._verify_dubbing_wcag_spec(mut, e) is False and any(field in msg for msg in e)
    cadence_src = REPO_ROOT / "videos" / "iraq-digital-govt" / "analytics_cadence.json"
    cadence_errs: list[str] = []
    assert lap._verify_cadence_tts_profiles(cadence_src, cadence_errs) is True and cadence_errs == []
    base_cadence = repo_ast_cache.get_json(cadence_src)
    for prof_key in ("youtube-8k60", "facebook-1080p60"):
        for bad_chain in (
            "highpass=80Hz -> -1.0 dBFS alimiter -> 2-pass EBU R128 loudnorm (-14.0 LUFS / -1.0 dBTP)",
            "highpass=80Hz -> -3.0 dBFS premix safety alimiter -> 2-pass EBU R128 loudnorm (-14.0 LUFS / -1.0 dBTP)",
            "highpass=80Hz -> -1.0 dBFS alimiter -> 2-pass EBU R128 loudnorm (-14.0 LUFS / -1.5 dBTP)",
            "",
        ):
            mut_cad = copy.deepcopy(base_cadence)
            mut_cad["publishing_cadence"]["long_form"]["export_profiles"][prof_key]["tts_mastering"]["voice_chain"] = (
                bad_chain
            )
            e = []
            assert (
                lap._verify_cadence_tts_profiles(write_json(tmp_path / f"cadence_{prof_key}.json", mut_cad), e) is False
            )
            assert any(prof_key in msg and "voice_chain" in msg for msg in e)


def test_ttml_subtitle_parsing_xxe_and_package_delivery_chapter_drift(tmp_path: Path, write_files):
    """Verify parse_subtitle_end_seconds .ttml/XXE handling and package_delivery.main chapter timeline drift."""
    write_files(
        {
            "captions.en.ttml": (
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<tt xmlns="http://www.w3.org/ns/ttml" xml:lang="en"><body><div><p begin="00:00:00.000" '
                'end="00:00:04.500">First cue</p><p begin="00:00:05.000" end="00:00:12.250">Second '
                'cue</p></div></body></tt>\n'
            ),
            "empty.en.ttml": (
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<tt xmlns="http://www.w3.org/ns/ttml" xml:lang="en"><body><div/></body></tt>\n'
            ),
            "malformed.ttml": '<tt xmlns="http://www.w3.org/ns/ttml"><body><p>unclosed',
            "xxe.ttml": (
                '<!DOCTYPE tt [<!ENTITY x "y">]><tt xmlns="http://www.w3.org/ns/ttml" '
                'xml:lang="en"><body><div/></body></tt>'
            ),
            "chapters_drift.txt": "0:00 Intro\n0:15 Finale\n",
            "chapters_ok.txt": "0:00 Intro\n0:10 Finale\n",
        }
    )
    assert captions.parse_subtitle_end_seconds(tmp_path / "captions.en.ttml") == pytest.approx(12.25)
    assert captions.parse_subtitle_end_seconds(tmp_path / "empty.en.ttml") is None
    for fname, pat in (("malformed.ttml", "Invalid TTML"), ("xxe.ttml", "DOCTYPE/ENTITY")):
        with pytest.raises(ValueError, match=pat):
            captions.parse_subtitle_end_seconds(tmp_path / fname)
    with pytest.raises(SystemExit, match="Chapter timeline drift"):
        package_delivery.main(
            [
                "--out",
                str(tmp_path / "pkg_drift"),
                "--files",
                str(tmp_path / "captions.en.ttml"),
                "--chapters",
                str(tmp_path / "chapters_drift.txt"),
                "--allow-missing-masters",
            ]
        )
    for bad_name in ("malformed.ttml", "xxe.ttml"):
        with pytest.raises(SystemExit, match="Invalid TTML"):
            package_delivery.main(
                [
                    "--out",
                    str(tmp_path / f"pkg_{bad_name}"),
                    "--files",
                    str(tmp_path / bad_name),
                    "--chapters",
                    str(tmp_path / "chapters_drift.txt"),
                    "--allow-missing-masters",
                ]
            )
    package_delivery.main(
        [
            "--out",
            str(tmp_path / "pkg_ok"),
            "--files",
            str(tmp_path / "captions.en.ttml"),
            "--chapters",
            str(tmp_path / "chapters_ok.txt"),
            "--allow-missing-masters",
        ]
    )
    assert (tmp_path / "pkg_ok" / "manifest.json").is_file()


def test_arabic_captions_bidi_phrase_isolation_and_ttml_parity(tmp_path: Path, repo_ast_cache):
    """apply_rtl_marks, has_valid_rtl_marks, validate_ttml_xml, and delivered Arabic captions enforce unified BiDi
    isolation.
    """
    LRI, RLI, RLM, PDI = captions.LRI, captions.RLI, captions.RLM, captions.PDI
    # 1. Single LRI..PDI around multi-word Latin phrases with trailing punctuation outside
    marked_3d = captions.apply_rtl_marks("3D Secure. فاختيار التاجر بين قنوات")
    assert f"{LRI}3D Secure{PDI}." in marked_3d
    assert f"{PDI} {LRI}" not in marked_3d
    assert captions.apply_rtl_marks(marked_3d) == marked_3d
    assert captions.has_valid_rtl_marks(marked_3d)
    # 2. Leading unary signs stay inside LRI..PDI
    marked_plus = captions.apply_rtl_marks("+75 شعبة")
    assert f"{LRI}+75{PDI}" in marked_plus
    assert captions.apply_rtl_marks(marked_plus) == marked_plus
    assert captions.has_valid_rtl_marks(marked_plus)
    # 3. Stray space before Arabic comma after isolate is removed
    marked_comma = captions.apply_rtl_marks("داخل SuperQi ، تضاف عمولة")
    assert f"{LRI}SuperQi{PDI}،" in marked_comma
    assert captions.has_valid_rtl_marks(marked_comma)
    # 4. Validators reject split isolates, unisolated unary signs, and stray spaces before ،
    bad_split = f"{RLI}{RLM}{LRI}3D{PDI} {LRI}Secure{PDI}. فاختيار{PDI}"
    bad_unary = f"{RLI}{RLM}+{LRI}75{PDI} شعبة{PDI}"
    bad_comma = f"{RLI}{RLM}داخل {LRI}SuperQi{PDI} ، تضاف{PDI}"
    for bad in (bad_split, bad_unary, bad_comma):
        assert captions.has_valid_rtl_marks(bad) is False
        hyg = captions.check_caption_hygiene([{"start": 0.0, "end": 2.0, "lines": [bad]}])
        assert hyg
    bad_ttml = tmp_path / "bad_split.ttml"
    captions.write_ttml([{"start": 0.0, "end": 2.0, "lines": [marked_3d]}], bad_ttml, language="ar")
    bad_ttml.write_text(
        bad_ttml.read_text(encoding="utf-8").replace(f"{LRI}3D Secure{PDI}", f"{LRI}3D{PDI} {LRI}Secure{PDI}"),
        encoding="utf-8",
    )
    assert captions.validate_ttml_xml(bad_ttml, require_rtl_marks=True, expected_language="ar")["ok"] is False
    # 5. Live delivered Arabic SRT/VTT/TTML pass with full parity on cue 304 and cues 294/298
    ep_dir = REPO_ROOT / "videos" / "iraq-digital-govt"
    cap_dir = ep_dir / "captions"
    for fname in ("captions.ar.srt", "captions.ar.vtt", "captions.ar.ttml"):
        raw = repo_ast_cache.get_text(cap_dir / fname)
        assert f"{LRI}3D Secure{PDI}." in raw
        assert f"{LRI}3D{PDI} {LRI}Secure{PDI}" not in raw
        assert f"{LRI}SuperQi{PDI} ،" not in raw
    read_rep = qc_local.check_captions_readability(ep_dir)
    assert read_rep["ok"] is True, f"Readability violations: {read_rep['violations']}"


def test_verify_master_export_c2pa_provenance_policies_and_cli_forwarding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, make_mp4_box, make_bt709_mp4, make_ffprobe_payload
):
    """verify_master_export enforces C2PA JUMBF policies via qc_core and forwards --c2pa-policy."""
    assert (
        qc_core.C2PA_JUMBF_UUID == package_delivery.C2PA_JUMBF_UUID
        and qc_core.inspect_c2pa_jumbf is package_delivery.inspect_c2pa_jumbf
    )
    assert (
        qc_core.VALID_C2PA_POLICIES == ("forbid", "audit", "require")
        and lap.VALID_C2PA_POLICIES is qc_core.VALID_C2PA_POLICIES
    )
    mp4s = {
        "clean": tmp_path / "clean_master.mp4",
        "uuid": tmp_path / "c2pa_uuid_master.mp4",
        "jumb": tmp_path / "c2pa_jumb_master.mp4",
    }
    mp4s["clean"].write_bytes(make_bt709_mp4(b"avc1"))
    mp4s["uuid"].write_bytes(
        make_bt709_mp4(b"avc1", make_mp4_box(b"uuid", qc_core.C2PA_JUMBF_UUID + b"jumb\x00\x00\x00\x10c2pa.manifest"))
    )
    mp4s["jumb"].write_bytes(make_bt709_mp4(b"avc1", make_mp4_box(b"jumb", b"\x00\x00\x00\x10c2pa.assertions")))
    probe_json = json.dumps(
        make_ffprobe_payload(1920, 1080, 42, 10000000, duration="12.0", format_tags={}, format_bitrate_bps=10256000)
    )
    monkeypatch.setattr(
        lap, "run_subprocess", lambda *_a, **_kw: SimpleNamespace(returncode=0, stdout=probe_json, stderr="")
    )
    monkeypatch.setattr(
        lap._qc_core,
        "probe_keyframes",
        lambda *_a, **_kw: {"total_frames": 120, "keyframe_indices": [0, 60], "max_gop_frames": 60},
    )
    monkeypatch.setattr(
        lap._qc_core,
        "measure_loudness",
        lambda *_a, **_kw: {
            "integrated_lufs": -14.0,
            "true_peak_dbtp": -1.5,
            "lra_lu": 6.0,
            "short_term_max_lufs": -10.0,
            "lra_applicable": True,
            "parsed": True,
        },
    )
    cases = [
        ("clean", "forbid", True, False, []),
        ("clean", "require", False, False, []),
        ("uuid", "forbid", False, True, ["isobmff:uuid:c2pa_jumbf"]),
        ("uuid", "audit", True, True, ["isobmff:uuid:c2pa_jumbf"]),
        ("uuid", "require", True, True, ["isobmff:uuid:c2pa_jumbf"]),
        ("jumb", "forbid", False, True, ["isobmff:jumb:c2pa"]),
        ("jumb", "audit", True, True, ["isobmff:jumb:c2pa"]),
        ("clean", "allow", False, None, None),
        ("clean", "invalid", False, None, None),
    ]
    for kind, pol, exp_pass, exp_has, exp_markers in cases:
        rep = lap.verify_master_export(mp4s[kind], profile="facebook-1080p60", c2pa_policy=pol)
        assert rep["passed"] is exp_pass and rep["checks"]["c2pa_provenance"]["ok"] is exp_pass
        if exp_has is not None:
            assert (
                rep["checks"]["c2pa_provenance"]["has_c2pa"] is exp_has
                and rep["checks"]["c2pa_provenance"]["markers"] == exp_markers
            )
        if kind == "uuid" and pol == "forbid":
            assert rep["checks"]["c2pa_provenance"]["triggers_youtube_ai_label"] is True
            assert any(
                "package_delivery.py --c2pa-policy strip" in f and "--c2pa-policy audit" in f
                for f in rep["actionable_fixes"]
            )
    seen_policies: list[str] = []
    monkeypatch.setattr(
        lap, "verify_master_export", lambda **kw: seen_policies.append(str(kw["c2pa_policy"])) or {"passed": True}
    )
    for argv in ([], ["--c2pa-policy", "audit"], ["--c2pa-policy", "require"]):
        assert lap.main(["--verify-master", str(mp4s["clean"]), "--profile", "facebook-1080p60", *argv]) == 0
    assert seen_policies == ["forbid", "audit", "require"]
    assert "--c2pa-policy" not in build_video.build_localization_cmd(verify_master_video=mp4s["clean"])
    cmd_audit = build_video.build_localization_cmd(verify_master_video=mp4s["clean"], c2pa_policy=" AUDIT ")
    assert cmd_audit[cmd_audit.index("--c2pa-policy") + 1] == "audit"
    with pytest.raises(ValueError, match="Unsupported C2PA policy"):
        build_video.build_localization_cmd(verify_master_video=mp4s["clean"], c2pa_policy="allow")
    captured_cmds: list[list[str]] = []
    monkeypatch.setattr(build_video, "run_subprocess", lambda cmd, **_kw: captured_cmds.append(list(cmd)))
    assert build_video.run_localization_and_publish(verify_master_video=mp4s["clean"], c2pa_policy="require") is True
    assert captured_cmds and captured_cmds[0][captured_cmds[0].index("--c2pa-policy") + 1] == "require"


@pytest.mark.requires_ffmpeg
def test_ffmpeg_custom_vf_bt601_to_bt709_and_preview_fps_preservation(tmp_path: Path):
    """Custom vf preserves BT.601->BT.709 pixel conversion via auto-probe, and concat preserves 30/15 fps."""
    src_bt601, wav_in = tmp_path / "green_bt601.mp4", tmp_path / "silence.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=0x00FF00:s=320x180:r=30:d=0.4",
            "-vf",
            "scale=out_color_matrix=bt601:out_range=tv,format=yuv420p",
            "-c:v",
            "libx264",
            "-crf",
            "0",
            "-preset",
            "ultrafast",
            "-colorspace",
            "smpte170m",
            "-color_primaries",
            "smpte170m",
            "-color_trc",
            "smpte170m",
            "-color_range",
            "tv",
            str(src_bt601),
        ],
        check=True,
        timeout=60,
    )
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=48000:cl=stereo",
            "-t",
            "0.4",
            str(wav_in),
        ],
        check=True,
        timeout=30,
    )
    out_ctrl, out_custom = tmp_path / "ctrl_bt709.mp4", tmp_path / "custom_vf_bt709.mp4"
    cmd_ctrl = audio_master.build_encode_cmd(src_bt601, wav_in, out_ctrl, "h264", 14, "veryfast", 0.4, fps=30)
    cmd_custom = audio_master.build_encode_cmd(
        src_bt601, wav_in, out_custom, "h264", 14, "veryfast", 0.4, fps=30, vf="scale=640:360"
    )
    assert "out_color_matrix=bt709:out_range=tv" in cmd_custom[cmd_custom.index("-vf") + 1]
    subprocess.run(cmd_ctrl, check=True, timeout=60)
    subprocess.run(cmd_custom, check=True, timeout=60)

    def _center_yuv(mp4: Path, w: int, h: int) -> tuple[int, int, int]:
        raw = subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-v",
                "error",
                "-i",
                str(mp4),
                "-vframes",
                "1",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "yuv420p",
                "-",
            ],
            check=True,
            capture_output=True,
            timeout=30,
        ).stdout
        y_sz, uv_sz = w * h, (w // 2) * (h // 2)
        return raw[y_sz // 2], raw[y_sz + uv_sz // 2], raw[y_sz + uv_sz + uv_sz // 2]

    ctrl_yuv, custom_yuv = _center_yuv(out_ctrl, 320, 180), _center_yuv(out_custom, 640, 360)
    assert all(abs(g - e) <= 2 for g, e in zip(custom_yuv, (173, 42, 26), strict=True)), (
        f"custom_vf YUV {custom_yuv} != BT.709 green (ctrl={ctrl_yuv})"
    )
    v_meta = audio_master.probe_media(out_custom)["video"]
    assert v_meta["color_space"] == "bt709" and v_meta["color_range"] == "tv"
    for fps_val in (30, 15):
        clips = [tmp_path / f"c{i}_{fps_val}.mp4" for i in (1, 2)]
        for c in clips:
            subprocess.run(
                [
                    "ffmpeg",
                    "-hide_banner",
                    "-v",
                    "error",
                    "-y",
                    "-f",
                    "lavfi",
                    "-i",
                    f"color=c=0x112233:s=320x180:r={fps_val}:d=0.6",
                    "-c:v",
                    "libx264",
                    "-preset",
                    "ultrafast",
                    "-pix_fmt",
                    "yuv420p",
                    str(c),
                ],
                check=True,
                timeout=60,
            )
        joined = tmp_path / f"joined_{fps_val}.mp4"
        build_video.concat_chapters_crossfade(clips, joined, xfade_dur=0.2, mezzanine=False, fps=fps_val)
        assert audio_master.probe_media(joined)["video"]["r_frame_rate"] == f"{fps_val}/1"
        nb_frames = int(
            subprocess.run(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-count_frames",
                    "-select_streams",
                    "v:0",
                    "-show_entries",
                    "stream=nb_read_frames",
                    "-of",
                    "csv=p=0",
                    str(joined),
                ],
                check=True,
                capture_output=True,
                text=True,
                timeout=30,
            ).stdout.strip()
        )
        assert abs(nb_frames - fps_val) <= 3


def test_two_pass_crf_exclusion_and_build_video_cli_handoff(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, patch_attrs
):
    """Centralized two_pass/crf mutual exclusion, finalize --two-pass CLI, and build_video stage handoff."""
    with pytest.raises(ValueError, match="crf"):
        audio_master.export_for_profile(
            tmp_path / "in.mp4", tmp_path / "out.mp4", "youtube-8k60", two_pass=True, crf=18
        )
    with pytest.raises(ValueError, match="crf"):
        audio_master.finalize_master(
            tmp_path / "in.mp4", tmp_path / "v.wav", tmp_path / "out.mp4", codec="h264", two_pass=True, crf=18
        )
    fin_calls: list[dict] = []
    monkeypatch.setattr(audio_master, "finalize_master", lambda *a, **kw: fin_calls.append(dict(kw)) or Path(a[2]))
    assert (
        audio_master.main(
            [
                "finalize",
                "--video",
                str(tmp_path / "in.mp4"),
                "--voice",
                str(tmp_path / "v.wav"),
                "--out",
                str(tmp_path / "o.mp4"),
                "--two-pass",
            ]
        )
        == 0
    )
    assert fin_calls[-1]["two_pass"] is True and fin_calls[-1]["crf"] is None
    with pytest.raises(SystemExit) as exc_info:
        audio_master.main(
            [
                "finalize",
                "--video",
                str(tmp_path / "in.mp4"),
                "--voice",
                str(tmp_path / "v.wav"),
                "--out",
                str(tmp_path / "o.mp4"),
                "--two-pass",
                "--crf",
                "18",
            ]
        )
    assert exc_info.value.code == 2
    parser = build_video._build_cli_parser()
    base_ctx = {
        "ep_build_dir": tmp_path / "build",
        "ep_dist_dir": tmp_path / "dist",
        "ep_stem": "ep",
        "produced_video": None,
        "produced_has_audio": False,
        "temp_intermediates": [],
    }
    ctx_fin = dict(base_ctx)
    build_video._handle_finalize_and_stems(
        parser.parse_args(
            [
                "--finalize",
                "--video",
                str(tmp_path / "in.mp4"),
                "--voice",
                str(tmp_path / "v.wav"),
                "--out",
                str(tmp_path / "fin.mp4"),
                "--two-pass",
            ]
        ),
        parser,
        ctx_fin,
    )
    assert fin_calls[-1]["two_pass"] is True and ctx_fin["produced_video"] == tmp_path / "fin.mp4"
    concat_fps, loc_calls, pkg_calls = [], [], []
    patch_attrs(
        build_video,
        ensure_preflight=lambda **_kw: {"status": "PASS"},
        render_chapters_parallel=lambda *a, **kw: [tmp_path / "ch1.mp4"],
        concat_chapters_crossfade=lambda *a, **kw: concat_fps.append(int(kw["fps"])) or Path(a[1]),
        run_localization_and_publish=lambda **kw: loc_calls.append(dict(kw)) or True,
        run_delivery_packaging=lambda out_dir, **kw: pkg_calls.append((str(out_dir), dict(kw))) or Path(out_dir),
    )
    for flag, expected_fps in (("--preview", 30), ("--draft", 15)):
        build_video._handle_render_stages(
            parser.parse_args([flag]), parser, {**base_ctx, "ep_chapters": [(1, "ch1", "S")]}
        )
        assert concat_fps[-1] == expected_fps
    export_out = tmp_path / "exported_yt.mp4"
    monkeypatch.setattr(build_video.audio_master, "export_for_profile", lambda _s, out, _p, **_kw: Path(out))
    chain_args = parser.parse_args(
        [
            "--profile",
            "youtube-8k60",
            "--video",
            str(tmp_path / "in.mp4"),
            "--out",
            str(export_out),
            "--localize",
            "--package",
        ]
    )
    chain_ctx = {**base_ctx}
    build_video._handle_profile_export(chain_args, parser, chain_ctx)
    assert chain_ctx["produced_video"] == export_out and chain_ctx["produced_has_audio"] is True
    build_video._handle_publish_stages(chain_args, parser, chain_ctx)
    assert (
        loc_calls[-1]["verify_master_video"] == str(export_out)
        and pkg_calls[-1][0] == str(tmp_path / "dist" / "delivery")
        and pkg_calls[-1][1]["verify_master_video"] == str(export_out)
    )
    pkg_explicit, standalone_pkg = tmp_path / "explicit_pkg", tmp_path / "standalone_pkg"
    build_video._handle_publish_stages(
        parser.parse_args(
            [
                "--profile",
                "youtube-8k60",
                "--video",
                str(tmp_path / "in.mp4"),
                "--out",
                str(export_out),
                "--package",
                "--package-out",
                str(pkg_explicit),
            ]
        ),
        parser,
        chain_ctx,
    )
    assert pkg_calls[-1][0] == str(pkg_explicit)
    build_video._handle_publish_stages(
        parser.parse_args(["--package", "--out", str(standalone_pkg)]),
        parser,
        {"ep_dist_dir": tmp_path / "dist", "produced_video": None},
    )
    assert pkg_calls[-1][0] == str(standalone_pkg)


@pytest.mark.requires_ffmpeg
def test_ffmpeg_safe_bg_limiter_bounds_and_strict_headroom_mixes(tmp_path: Path):
    """Shared background limiter keeps alimiter in [0.0625, 1.0] and renders cleanly down to -32 dB."""
    for db in (-20.0, -24.0, -24.08, -25.0, -26.0, -32.0, -40.0):
        flt = audio_master._build_safe_bg_limiter_filter(db)
        m = re.search(r"alimiter=limit=([0-9.]+)", flt)
        assert m is not None and 0.0625 <= float(m.group(1)) <= 1.0
        if db < -24.0825:
            assert ",volume=-" in flt and flt.endswith("dB")
    voice_wav = tmp_path / "voice.wav"
    music_wav = tmp_path / "music.wav"
    sfx_wav = tmp_path / "sfx.wav"
    for path, freq in ((voice_wav, 220), (music_wav, 440), (sfx_wav, 880)):
        subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-v",
                "error",
                "-y",
                "-f",
                "lavfi",
                "-i",
                f"sine=frequency={freq}:sample_rate=48000:duration=1.0",
                "-ac",
                "2",
                str(path),
            ],
            check=True,
            timeout=30,
        )
    cues = [{"t": 0.2, "file": str(sfx_wav), "gain_db": -20.0}]
    for headroom_db in (-20.0, -24.0, -25.0, -26.0, -32.0):
        dyn_out = tmp_path / f"dyn_{int(abs(headroom_db))}.wav"
        mix_out = tmp_path / f"mix_{int(abs(headroom_db))}.wav"
        dyn_cmd = audio_master.build_dynamic_ducked_mix_cmd(
            voice_wav,
            dyn_out,
            duration=1.0,
            music_path=music_wav,
            sounds=cues,
            wcag_headroom_db=headroom_db,
            base_dir=tmp_path,
        )
        mix_cmd = audio_master.build_mix_cmd(
            voice_wav, cues, music_wav, None, 1.0, mix_out, base_dir=tmp_path, wcag_headroom_db=headroom_db
        )
        for cmd, out_f in ((dyn_cmd, dyn_out), (mix_cmd, mix_out)):
            fc = cmd[cmd.index("-filter_complex") + 1]
            limits = [float(x) for x in re.findall(r"alimiter=limit=([0-9.]+)", fc)]
            assert limits and all(0.0625 <= val <= 1.0 for val in limits)
            subprocess.run(cmd, check=True, timeout=60)
            assert out_f.is_file() and out_f.stat().st_size > 1000


@pytest.mark.requires_ffmpeg
def test_ffmpeg_dubbing_stems_wcag_lufs_normalization_and_gate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """export_dubbing_stems enforces <= -34 LUFS / >= 20 dB WCAG separation, handles silence, and gates failures."""
    voice_wav, hot_music_wav, sfx_cue = tmp_path / "voice.wav", tmp_path / "hot_music.wav", tmp_path / "hit.wav"
    for spec, extra, out_p in (
        ("sine=frequency=300:sample_rate=48000:duration=3.2", ["-af", "volume=-12dB", "-ac", "2"], voice_wav),
        ("aevalsrc=0.6*sin(2*PI*440*t)|0.6*sin(2*PI*440*t):s=48000:d=3.2", [], hot_music_wav),
        ("aevalsrc=0.8*sin(2*PI*660*t)|0.8*sin(2*PI*660*t):s=48000:d=3.0", [], sfx_cue),
    ):
        subprocess.run(
            ["ffmpeg", "-hide_banner", "-v", "error", "-y", "-f", "lavfi", "-i", spec, *extra, str(out_p)],
            check=True,
            timeout=30,
        )
    cues = [{"t": 0.1, "file": str(sfx_cue), "gain_db": -20.0}]
    res_full = audio_master.export_dubbing_stems(
        voice_wav, tmp_path / "stems_full", sounds=cues, music_path=hot_music_wav, duration=3.2, base_dir=tmp_path
    )
    stems_full = res_full["manifest"]["stems"]
    assert stems_full["dialogue_ar_iq"]["integrated_lufs"] is not None
    for sid in ("sfx_bus_48khz", "me_stem_48khz"):
        rec = stems_full[sid]
        assert rec["codec"] == "pcm_s24le" and rec["sample_rate_hz"] == 48000 and rec["channels"] == 2
        assert (
            rec["integrated_lufs"] is not None
            and rec["integrated_lufs"] <= -34.0
            and rec["wcag_separation_db"] is not None
            and rec["wcag_separation_db"] >= 20.0
        )
    res_sfx = audio_master.export_dubbing_stems(
        voice_wav, tmp_path / "stems_sfx", sounds=cues, music_path=None, duration=3.2, base_dir=tmp_path
    )
    assert all(
        res_sfx["manifest"]["stems"][sid]["wcag_separation_db"] >= 20.0 for sid in ("sfx_bus_48khz", "me_stem_48khz")
    )
    res_silent = audio_master.export_dubbing_stems(
        voice_wav, tmp_path / "stems_silent", sounds=[], music_path=None, duration=3.2, base_dir=tmp_path
    )
    for sid in ("sfx_bus_48khz", "me_stem_48khz"):
        assert (
            res_silent["manifest"]["stems"][sid]["integrated_lufs"] is None
            and res_silent["manifest"]["stems"][sid]["wcag_separation_db"] is None
        )
    monkeypatch.setattr(audio_master, "_enforce_bg_stem_lufs_ceiling", lambda *_a, **_kw: None)
    with pytest.raises(RuntimeError, match="WCAG 2.2 AAA SC 1.4.7"):
        audio_master.export_dubbing_stems(
            voice_wav, tmp_path / "stems_fail", sounds=cues, music_path=hot_music_wav, duration=3.2, base_dir=tmp_path
        )


@pytest.mark.requires_jsonschema
@pytest.mark.skipif(importlib.util.find_spec("jsonschema") is None, reason="jsonschema required")
def test_sources_tool_catalog_status_url_and_ab_title_parity(
    live_sources_payloads, live_sources_lint_result, run_sources_lint, repo_ast_cache
):
    """Verify sources_tool status/URL/A-B title parity, dynamic date helper, and synthetic lint failures."""
    import pipeline.sources_tool as st

    assert live_sources_lint_result[0] == 0, live_sources_lint_result[1]
    assert getattr(st, "CATALOG_UPDATED_AT", None) != "2026-12-26"
    tool_tree = repo_ast_cache.get_tree(REPO_ROOT / "pipeline" / "sources_tool.py")
    assert not any(
        isinstance(node, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "CATALOG_UPDATED_AT" for t in node.targets)
        and isinstance(node.value, ast.Constant)
        and node.value.value == "2026-12-26"
        for node in tool_tree.body
    )
    assert re.match(r"^\d{4}-\d{2}-\d{2}$", st._today_iso_date())
    assert st.is_generic_index_url("https://example.com/page/2") is True
    assert st.is_generic_index_url("https://example.com/news/page/3") is True
    assert (
        st.is_generic_index_url("https://prezi.com/page/7igm3PrSxvy8trnYLaBYsh/%D9%85%D9%82%D8%A7%D8%B1%D9%86%D8%A9")
        is False
    )
    by_dom = {s["domain"]: s for s in live_sources_payloads.catalog["sources"]}
    assert by_dom["altaakhi.net"]["status"] == "verified"
    assert by_dom["altaakhi.net"]["primary_url"] == "https://altaakhi.net/2026/12/312154/"
    nabd_51 = [c for c in by_dom["nabdapp.com"]["citations"] if str(c.get("verification_ref", "")).endswith("#item-51")]
    assert nabd_51 and "السبعة" in nabd_51[0]["claim_ar"] and "أربع" in nabd_51[0]["claim_ar"]
    # 1. Orthogonal catalog/config failures in a single cmd_lint pass:
    #    non-verified domain with verified citation + /page/2 pagination URL + A/B title mismatch
    bad_combo = live_sources_payloads.catalog_copy()
    next(s for s in bad_combo["sources"] if s["domain"] == "altaakhi.net")["status"] = "unresolved_category_b"
    prezi_src = next(s for s in bad_combo["sources"] if s["domain"] == "prezi.com")
    prezi_src["primary_url"] = "https://prezi.com/page/2"
    prezi_src["citations"][0]["url"] = "https://prezi.com/page/2"
    bad_cfg = live_sources_payloads.config_copy()
    bad_cfg["canonical_episode_metadata"]["title_ar_ab"] = "عنوان بديل مختلف لا يطابق الملف"
    rc_combo, out_combo = run_sources_lint("bad_combo", bad_combo, cfg_obj=bad_cfg)
    assert rc_combo == 1
    assert "altaakhi.net" in out_combo and "prezi.com" in out_combo and "title_ar_ab" in out_combo
    # 2. primary_url pointing to unresolved citation when verified exists fails
    bad_purl = live_sources_payloads.catalog_copy()
    next(s for s in bad_purl["sources"] if s["domain"] == "altaakhi.net")["primary_url"] = (
        "https://altaakhi.net/2026/11/304364/"
    )
    rc_purl, out_purl = run_sources_lint("bad_purl", bad_purl, write_default_cfg=True)
    assert rc_purl == 1 and "altaakhi.net" in out_purl


def test_validate_kit_metadata_parity_and_en_description_chapters(tmp_path: Path, repo_ast_cache):
    """Verify validate_kit enforces Facebook canonical title, YouTube limits, and English chapter inclusion."""
    cadence_p = EPISODE_DIR / "analytics_cadence.json"
    eng_p = EPISODE_DIR / "engagement_kit.md"
    meta_p = EPISODE_DIR / "metadata_seo.md"
    man_p = EPISODE_DIR / "localization_manifest.json"
    live = lap.validate_kit(
        cadence_p, eng_p, metadata_seo_path=meta_p, manifest_path=man_p, episode_slug="iraq-digital-govt"
    )
    assert live["passed"] is True, live["errors"]
    manifest_data = repo_ast_cache.get_json(man_p)
    loc_desc = manifest_data["localized_description"]
    assert len(loc_desc) <= 5000
    assert "https://www.worldbank.org/en/programs/govtech/gtmi" in loc_desc and "#Iraq" in loc_desc
    for ch_line in manifest_data["chapters_en_text"].splitlines():
        assert ch_line.strip() in loc_desc
    meta_raw = repo_ast_cache.get_text(meta_p)
    assert "بثلاثة اختبارات" in meta_raw and "بثلاث اختبارات" not in meta_raw
    assert "PayPal ،" not in meta_raw and "PayPal ،" not in repo_ast_cache.get_text(eng_p)
    # 1. Facebook title drift fails
    fb_drift = tmp_path / "meta_fb_drift.md"
    fb_drift.write_text(
        meta_raw.replace(
            "- **عنوان منشور فيسبوك:**\n  `وزارة الاقتصاد الرقمي - حيث بدأت الكتابة، تبدأ الدولة الرقمية`",
            "- **عنوان منشور فيسبوك:**\n  `عنوان فيسبوك مختلف بلا العنوان المعتمد`",
        ),
        encoding="utf-8",
    )
    r_fb = lap.validate_kit(
        cadence_p, eng_p, metadata_seo_path=fb_drift, manifest_path=man_p, episode_slug="iraq-digital-govt"
    )
    assert r_fb["passed"] is False and any("Facebook post title" in e for e in r_fb["errors"])
    # 2. Oversized YouTube title (>100), description (>5000), and quoted tags (>500) fail
    yt_over = tmp_path / "meta_yt_over.md"
    over_tags = ", ".join(f"tagword{i:02d} secondxx" for i in range(25))
    yt_over_text = re.sub(r"(## 1\.[^\n]*\n\n)`[^`]+`", r"\1`" + ("أ" * 105) + "`", meta_raw, count=1)
    yt_over_text = yt_over_text.replace("\n---\n\n## 4.", "\n" + ("وصف طويل " * 600) + "\n\n---\n\n## 4.", 1)
    yt_over_text = re.sub(r"(YouTube Tags[^`\n]*\n\s*)`[^`]+`", rf"\1`{over_tags}`", yt_over_text, count=1)
    yt_over.write_text(yt_over_text, encoding="utf-8")
    r_yt = lap.validate_kit(
        cadence_p, eng_p, metadata_seo_path=yt_over, manifest_path=man_p, episode_slug="iraq-digital-govt"
    )
    assert r_yt["passed"] is False
    assert any("YouTube title length" in e for e in r_yt["errors"])
    assert any("YouTube description length" in e for e in r_yt["errors"])
    assert any("YouTube tags quoted length" in e for e in r_yt["errors"])
    # 3. Missing English chapters or >5000 chars in localized_description fails
    bad_man = tmp_path / "manifest_missing_ch.json"
    bad_man_obj = json.loads(json.dumps(manifest_data))
    bad_man_obj["localized_description"] = "Prose only without chapters."
    bad_man.write_text(json.dumps(bad_man_obj, ensure_ascii=False), encoding="utf-8")
    r_man = lap.validate_kit(
        cadence_p, eng_p, metadata_seo_path=meta_p, manifest_path=bad_man, episode_slug="iraq-digital-govt"
    )
    assert r_man["passed"] is False and any("missing English chapter" in e for e in r_man["errors"])


def test_load_script_segments_memoization_and_editorial_rules_reuse(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Verify load_script_segments memoizes by (path, mtime_ns, size) and resolves editorial_rules once per load."""
    seg_file = tmp_path / "script_segments.json"
    payload = {
        "schema_version": "1.0.0",
        "segments": [
            {
                "segment_id": "s01",
                "kind": "narration",
                "ar": "مرحبا بكم في وزارة الاقتصاد الرقمي",
                "en": "Welcome to the Digital Economy Ministry.",
            },
            {
                "segment_id": "s02",
                "kind": "narration",
                "ar": "نختبر تطبيق عراق باس بالأرقام",
                "en": "We test Iraq Pass with official figures.",
            },
            {"segment_id": "s03", "kind": "sdh", "ar": "[موسيقى هادئة]", "en": "[Soft music]"},
        ],
    }
    seg_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    plugin_calls = 0
    real_loader = lap.load_episode_plugin

    def _counting_loader(*args, **kwargs):
        nonlocal plugin_calls
        plugin_calls += 1
        return real_loader(*args, **kwargs)

    monkeypatch.setattr(lap, "load_episode_plugin", _counting_loader)
    lap._SCRIPT_SEGMENTS_CACHE.clear()
    first = lap.load_script_segments(seg_file)
    assert plugin_calls == 1
    second = lap.load_script_segments(seg_file)
    assert second is first and plugin_calls == 1
    # Modifying file content (size/mtime) invalidates cache and reloads once
    payload["segments"].append({"segment_id": "s04", "kind": "narration", "ar": "نهاية الاختبار", "en": "End of test."})
    seg_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    third = lap.load_script_segments(seg_file)
    assert third is not first and len(third["segments"]) == 4 and plugin_calls == 2


def test_sfx_assets_live_under_assets_sfx_without_legacy_audio_dir(repo_ast_cache):
    """Canonical SFX directory is assets/sfx in both pipeline and components, with no legacy audio/ dir."""
    expected_sfx_dir = REPO_ROOT / "assets" / "sfx"
    assert audio_master.SFX_DIR == expected_sfx_dir
    assert not hasattr(audio_master, "AUDIO_DIR")
    assert "AUDIO_DIR" not in audio_master.__all__
    assert (expected_sfx_dir / "pop_subtle.wav").is_file()
    assert not (REPO_ROOT / "audio").exists()
    sync_tree = repo_ast_cache.get_tree(REPO_ROOT / "components" / "sync.py")
    sfx_assign = next(
        (
            node.value
            for node in sync_tree.body
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "SFX_DIR" for t in node.targets)
        ),
        None,
    )
    assert isinstance(sfx_assign, ast.BinOp) and isinstance(sfx_assign.op, ast.Div)
    assert isinstance(sfx_assign.right, ast.Constant) and sfx_assign.right.value == "sfx"
    assert isinstance(sfx_assign.left, ast.BinOp) and isinstance(sfx_assign.left.op, ast.Div)
    assert isinstance(sfx_assign.left.left, ast.Name) and sfx_assign.left.left.id == "REPO_ROOT"
    assert isinstance(sfx_assign.left.right, ast.Constant) and sfx_assign.left.right.value == "assets"
    assert not any(
        isinstance(node, ast.BinOp)
        and isinstance(node.op, ast.Div)
        and isinstance(node.left, ast.Name)
        and node.left.id == "REPO_ROOT"
        and isinstance(node.right, ast.Constant)
        and node.right.value == "audio"
        for node in ast.walk(sync_tree)
    )


def _stub_localization_handlers(monkeypatch: pytest.MonkeyPatch) -> dict[str, dict[str, object]]:
    captured: dict[str, dict[str, object]] = {}
    monkeypatch.setattr(
        lap, "compile_ar_captions_from_script", lambda **kw: captured.setdefault("compile", kw) and {"passed": True}
    )
    monkeypatch.setattr(
        lap,
        "export_en_captions",
        lambda **kw: (
            captured.setdefault("export", kw) and {"caption_tracks": {"cue_count": 3}, "chapters": [{"index": 1}]}
        ),
    )
    monkeypatch.setattr(
        lap, "validate_kit", lambda **kw: captured.setdefault("kit", kw) and {"passed": True, "errors": []}
    )
    monkeypatch.setattr(
        lap, "verify_mla_packaging", lambda **kw: captured.setdefault("mla", kw) and {"passed": True, "errors": []}
    )
    return captured


def test_localization_cli_episode_flag_overrides_and_traversal(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
):
    """--episode resolves all 8 CLI paths, explicit flags override them, missing fails closed, and traversal raises."""
    cli_ns = lap.build_cli().parse_args([])
    assert all(
        getattr(cli_ns, a) is None
        for a in ("ar_srt", "ar_vtt", "en_srt", "en_vtt", "manifest", "metadata_seo", "cadence_json", "engagement_md")
    )
    rc = lap.main(["--episode", "nonexistent-ep", "--validate-kit", "--validate-mla"])
    out = json.loads(capsys.readouterr().out)
    exp_miss = (REPO_ROOT / "videos" / "nonexistent-ep").resolve()
    assert rc == 1 and out["validate_kit"]["passed"] is False and out["validate_mla"]["passed"] is False
    for sec, k, fn in (
        ("validate_kit", "cadence_path", "analytics_cadence.json"),
        ("validate_kit", "engagement_path", "engagement_kit.md"),
        ("validate_kit", "metadata_seo_path", "metadata_seo.md"),
        ("validate_kit", "manifest_path", "localization_manifest.json"),
        ("validate_mla", "manifest_path", "localization_manifest.json"),
        ("validate_mla", "cadence_path", "analytics_cadence.json"),
    ):
        assert out[sec][k] == str(exp_miss / fn)
    captured = _stub_localization_handlers(monkeypatch)
    base_flags = [
        "--episode",
        "custom-ep",
        "--compile-ar-captions",
        "--export-en-captions",
        "--validate-kit",
        "--validate-mla",
    ]
    assert lap.main(base_flags) == 0
    custom_out = json.loads(capsys.readouterr().out)
    ep_dir = (REPO_ROOT / "videos" / "custom-ep").resolve()
    cap_dir = ep_dir / "captions"
    assert (
        captured["compile"]["ar_srt_path"] == cap_dir / "captions.ar.srt"
        and captured["compile"]["ar_vtt_path"] == cap_dir / "captions.ar.vtt"
        and captured["compile"]["episode_slug"] == "custom-ep"
    )
    assert (
        captured["export"]["ar_srt_path"] == cap_dir / "captions.ar.srt"
        and captured["export"]["ar_vtt_path"] == cap_dir / "captions.ar.vtt"
        and captured["export"]["en_srt_path"] == cap_dir / "captions.en.srt"
        and captured["export"]["en_vtt_path"] == cap_dir / "captions.en.vtt"
        and captured["export"]["manifest_path"] == ep_dir / "localization_manifest.json"
        and captured["export"]["metadata_seo_path"] == ep_dir / "metadata_seo.md"
        and captured["export"]["episode_slug"] == "custom-ep"
    )
    assert (
        captured["kit"]["cadence_path"] == ep_dir / "analytics_cadence.json"
        and captured["kit"]["engagement_path"] == ep_dir / "engagement_kit.md"
        and captured["kit"]["metadata_seo_path"] == ep_dir / "metadata_seo.md"
        and captured["kit"]["manifest_path"] == ep_dir / "localization_manifest.json"
        and captured["kit"]["episode_slug"] == "custom-ep"
    )
    assert (
        captured["mla"]["manifest_path"] == ep_dir / "localization_manifest.json"
        and captured["mla"]["cadence_path"] == ep_dir / "analytics_cadence.json"
    )
    assert (
        custom_out["export_en_captions"]["en_srt"],
        custom_out["export_en_captions"]["en_vtt"],
        custom_out["export_en_captions"]["manifest"],
    ) == (
        str(cap_dir / "captions.en.srt"),
        str(cap_dir / "captions.en.vtt"),
        str(ep_dir / "localization_manifest.json"),
    )
    captured.clear()
    for bad_ep in ("../escape", "bad slug!"):
        with pytest.raises(ValueError):
            lap.main(["--episode", bad_ep, "--validate-kit"])
    assert not captured
    ov = {
        k: tmp_path / fn
        for k, fn in (
            ("ar_srt", "ov.ar.srt"),
            ("ar_vtt", "ov.ar.vtt"),
            ("en_srt", "ov.en.srt"),
            ("en_vtt", "ov.en.vtt"),
            ("manifest", "ov_manifest.json"),
            ("metadata_seo", "ov_meta.md"),
            ("cadence_json", "ov_cadence.json"),
            ("engagement_md", "ov_engagement.md"),
        )
    }
    ov_flags = [
        tok
        for k, flag in (
            ("ar_srt", "--ar-srt"),
            ("ar_vtt", "--ar-vtt"),
            ("en_srt", "--en-srt"),
            ("en_vtt", "--en-vtt"),
            ("manifest", "--manifest"),
            ("metadata_seo", "--metadata-seo"),
            ("cadence_json", "--cadence-json"),
            ("engagement_md", "--engagement-md"),
        )
        for tok in (flag, str(ov[k]))
    ]
    assert lap.main([*base_flags, *ov_flags]) == 0
    ov_out = json.loads(capsys.readouterr().out)
    assert captured["compile"]["ar_srt_path"] == ov["ar_srt"] and captured["compile"]["ar_vtt_path"] == ov["ar_vtt"]
    assert (
        captured["export"]["en_srt_path"] == ov["en_srt"]
        and captured["export"]["en_vtt_path"] == ov["en_vtt"]
        and captured["export"]["manifest_path"] == ov["manifest"]
        and captured["export"]["metadata_seo_path"] == ov["metadata_seo"]
    )
    assert (
        captured["kit"]["cadence_path"] == ov["cadence_json"]
        and captured["kit"]["engagement_path"] == ov["engagement_md"]
        and captured["mla"]["manifest_path"] == ov["manifest"]
        and captured["mla"]["cadence_path"] == ov["cadence_json"]
    )
    assert (
        ov_out["export_en_captions"]["en_srt"],
        ov_out["export_en_captions"]["en_vtt"],
        ov_out["export_en_captions"]["manifest"],
    ) == (str(ov["en_srt"]), str(ov["en_vtt"]), str(ov["manifest"]))


def test_localization_manifest_specs_and_load_script_segments_episode_scoping(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, write_json
):
    """Manifest spec builders emit videos/<slug>/ paths and load_script_segments scopes rules & cache by slug."""
    for slug, exp in ((None, lap.DEFAULT_EPISODE_SLUG), ("custom-ep", "custom-ep")):
        kw = {} if slug is None else {"episode_slug": slug}
        me = lap.build_dubbing_me_stem_spec(**kw)
        mla = lap.build_mla_audio_spec(**kw)
        assert f"videos/{exp}/captions/captions.en.srt" in next(
            s["role"] for s in me["stems"] if s["stem_id"] == "dub_en_guide"
        )
        assert f"videos/{exp}/mla_audio_en.m4a" in mla["cli_command"]
    for bad_slug in ("../escape", "bad slug!"):
        for fn in (lap.build_dubbing_me_stem_spec, lap.build_mla_audio_spec):
            with pytest.raises(ValueError, match="Invalid episode slug"):
                fn(episode_slug=bad_slug)
    payload = {
        "schema_version": "1.0.0",
        "segments": [
            {
                "segment_id": "s01",
                "kind": "narration",
                "ar": "مرحبا بكم في اختبار مخصص",
                "en": "Welcome to custom alpha-token test.",
            }
        ],
    }
    standalone_seg = write_json(tmp_path / "script_segments.json", payload)
    inferred_seg = write_json(tmp_path / "videos" / "inferred-ep" / "script_segments.json", payload)
    seen_slugs: list[str] = []
    monkeypatch.setattr(
        lap,
        "load_episode_plugin",
        lambda slug, **_kw: (
            seen_slugs.append(slug),
            SimpleNamespace(
                editorial_rules={"forbidden_terms": [{"pattern": "alpha-token", "label": "alpha-token"}]}
                if slug == "ep-strict"
                else None
            ),
        )[1],
    )
    lap._SCRIPT_SEGMENTS_CACHE.clear()
    ok_res = lap.load_script_segments(standalone_seg, episode_slug="ep-lenient")
    assert len(ok_res["segments"]) == 1 and seen_slugs == ["ep-lenient"]
    with pytest.raises(ValueError, match="alpha-token"):
        lap.load_script_segments(standalone_seg, episode_slug="ep-strict")
    assert seen_slugs == ["ep-lenient", "ep-strict"]
    assert lap.load_script_segments(standalone_seg) is not ok_res and seen_slugs[-1] == lap.DEFAULT_EPISODE_SLUG
    assert len(lap.load_script_segments(inferred_seg)["segments"]) == 1 and seen_slugs[-1] == "inferred-ep"


def test_h264_vbv_defaults_single_chapter_concat_and_lossless_resume(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Profile-free H.264 VBV/level defaults, single-chapter 60fps concat, and lossless vs lossy resume isolation."""
    h264_def = audio_master._default_h264_bt709_spec()
    assert (
        h264_def["video_level"],
        h264_def["video_bitrate"],
        h264_def["maxrate"],
        h264_def["bufsize"],
        h264_def["fps"],
    ) == ("4.2", "10M", "12M", "20M", None)
    assert audio_master._default_h264_bt709_spec(fps=60)["fps"] == 60
    for dims, exp in (
        ((1920, 1080, 60), ("4.2", "10M", "12M", "20M")),
        ((2048, 1152, 60), ("5.0", "20M", "25M", "40M")),
        ((3840, 2160, 30), ("5.1", "35M", "45M", "70M")),
        ((2560, 1440, 60), ("5.1", "35M", "45M", "70M")),
        ((3840, 2160, 60), ("5.2", "50M", "68M", "100M")),
        ((7680, 4320, 60), ("6.1", "80M", "120M", "240M")),
        ((7680, 4320, 120), ("6.2", "80M", "120M", "240M")),
    ):
        sp = audio_master._default_h264_bt709_spec(width=dims[0], height=dims[1], fps=dims[2])
        assert (sp["video_level"], sp["video_bitrate"], sp["maxrate"], sp["bufsize"]) == exp
    with pytest.raises(ValueError, match="youtube-8k60"):
        audio_master._default_h264_bt709_spec(width=15360, height=8640, fps=60)
    p2_args = audio_master._build_video_encoder_args(
        preset="slow", gop_frames=120, spec=None, codec="h264", pass_num=2, passlogfile=tmp_path / "x264_2pass"
    )
    assert (
        all(
            p2_args[p2_args.index(k) + 1] == v
            for k, v in (("-level:v", "4.2"), ("-b:v", "10M"), ("-maxrate", "12M"), ("-bufsize", "20M"))
        )
        and "-r" not in p2_args
    )
    with pytest.raises(ValueError, match="2-pass"):
        audio_master._build_x264_video_args(
            preset="slow", gop_frames=120, spec=None, crf=18, pass_num=1, passlogfile=tmp_path / "x"
        )
    for deliv in (False, True):
        cmd = audio_master.build_concat_chapters_cmd(
            [tmp_path / "ch01.mov"], tmp_path / ("d.mp4" if deliv else "m.mov"), fps=60, delivery=deliv
        )
        assert cmd[cmd.index("-vf") + 1].startswith("fps=60,settb=1/60000,setpts=PTS-STARTPTS,")
    h_mov = build_video.compute_chapter_content_hash(1, mode="preview", repo_root=REPO_ROOT, lossless=True)
    h_mp4 = build_video.compute_chapter_content_hash(1, mode="preview", repo_root=REPO_ROOT, lossless=False)
    assert h_mov != h_mp4 and build_video._state_key(1, "preview", lossless=True) != build_video._state_key(
        1, "preview", lossless=False
    )
    mp4_file, mov_file = tmp_path / "Chapter01.mp4", tmp_path / "Chapter01.mov"
    mp4_file.write_bytes(b"mp4data")
    mov_file.write_bytes(b"movdata")
    assert (
        build_video._bv_is_resume_hit({"status": "ok", "hash": h_mov, "output": str(mp4_file)}, h_mov, lossless=True)
        is False
    )
    assert (
        build_video._bv_is_resume_hit({"status": "ok", "hash": h_mov, "output": str(mov_file)}, h_mov, lossless=True)
        is True
    )
    assert (
        build_video._bv_is_resume_hit({"status": "ok", "hash": h_mp4, "output": str(mov_file)}, h_mp4, lossless=False)
        is False
    )
    assert (
        build_video._bv_is_resume_hit({"status": "ok", "hash": h_mp4, "output": str(mp4_file)}, h_mp4, lossless=False)
        is True
    )
    st_path, out_dir, render_calls = tmp_path / "state.json", tmp_path / "out", []
    out_dir.mkdir()
    monkeypatch.setattr(
        build_video,
        "run_subprocess",
        lambda cmd, **_kw: (
            (
                render_calls.append("--format" in cmd and "mov" in cmd),
                (tmp_path / f"rendered.{'mov' if ('--format' in cmd and 'mov' in cmd) else 'mp4'}").write_bytes(
                    b"video-bytes"
                ),
            )
            and None
        ),
    )
    monkeypatch.setattr(
        build_video, "_expected_manim_video_path", lambda _m, _f, _c, _q, ext="mp4": tmp_path / f"rendered.{ext}"
    )
    p_lossy = build_video.render_chapter(
        1, mode="preview", resume=True, state_path=st_path, output_dir=out_dir, lossless=False
    )
    p_lossless = build_video.render_chapter(
        1, mode="preview", resume=True, state_path=st_path, output_dir=out_dir, lossless=True
    )
    assert p_lossy.suffix == ".mp4" and p_lossless.suffix == ".mov" and render_calls == [False, True]
    assert build_video.render_chapters_parallel(
        [1], mode="preview", workers=1, resume=True, state_path=st_path, output_dir=out_dir, lossless=True
    ) == [p_lossless]
    assert build_video.render_chapters_parallel(
        [1], mode="preview", workers=1, resume=True, state_path=st_path, output_dir=out_dir, lossless=False
    ) == [p_lossy] and render_calls == [False, True]


def test_export_for_profile_embedded_tts_mastering_and_silent_loudnorm_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Silent export_for_profile disables single-pass loudnorm; embedded audio_path=None runs master_gemini_tts_wav."""
    vid = tmp_path / "muxed.mp4"
    vid.write_bytes(b"dummy-mp4")
    cmds_run, tts_calls, pass1_calls = [], [], []
    monkeypatch.setattr(
        audio_master,
        "_probe_export_input_media",
        lambda *_a, **_kw: ({"input_color_space": "bt709", "input_color_range": "tv"}, False, True),
    )
    monkeypatch.setattr(audio_master, "probe_video_stream_duration", lambda *_a, **_kw: 3.0)
    monkeypatch.setattr(audio_master, "_probe_audio_duration_safe", lambda *_a, **_kw: 3.0)
    monkeypatch.setattr(
        audio_master, "_measure_loudnorm_pass1", lambda src, **_kw: pass1_calls.append(Path(src)) or None
    )
    monkeypatch.setattr(audio_master, "run_subprocess", lambda cmd, **_kw: cmds_run.append(list(cmd)))
    for two_pass in (False, True):
        cmds_run.clear()
        audio_master.export_for_profile(
            vid,
            tmp_path / f"silent_{two_pass}.mp4",
            "facebook-1080p60",
            two_pass=two_pass,
            apply_loudnorm=True,
            use_soxr=False,
        )
        af = cmds_run[-1][cmds_run[-1].index("-af") + 1]
        assert (
            "loudnorm=" not in af
            and audio_master.AAC_PEAK_LIMITER_FILTER in af
            and "aresample=48000" in af
            and "atrim=" in af
        )
    monkeypatch.setattr(
        audio_master,
        "master_gemini_tts_wav",
        lambda src, dst, *, voice_pcm=False, **_kw: (
            tts_calls.append((Path(src), bool(voice_pcm))),
            Path(dst).write_bytes(b"RIFF"),
            {"ok": True},
        )[2],
    )
    for req_pcm in (False, True):
        cmds_run.clear()
        pass1_calls.clear()
        audio_master.export_for_profile(
            vid,
            tmp_path / f"tts_{req_pcm}.mp4",
            "facebook-1080p60",
            audio_path=None,
            tts_mastering=True,
            voice_pcm=req_pcm,
            two_pass=False,
            use_soxr=False,
        )
        assert (
            tts_calls[-1] == (vid.resolve(), False)
            and pass1_calls == []
            and "loudnorm=" not in cmds_run[-1][cmds_run[-1].index("-af") + 1]
        )
    monkeypatch.setattr(
        audio_master,
        "_probe_export_input_media",
        lambda *_a, **_kw: ({"input_color_space": "bt709", "input_color_range": "tv"}, False, False),
    )
    tts_calls.clear()
    cmds_run.clear()
    pass1_calls.clear()
    audio_master.export_for_profile(
        vid,
        tmp_path / "no_audio.mp4",
        "facebook-1080p60",
        audio_path=None,
        tts_mastering=True,
        two_pass=False,
        use_soxr=False,
    )
    assert tts_calls == [] and pass1_calls == [] and "-an" in cmds_run[-1]


def test_qc_core_stereo_audio_bitrate_wcag_stems_and_momentary_loudness(
    tmp_path: Path, write_files, make_ffprobe_payload
):
    """QC core enforces stereo AAC-LC, bitrate floors, WCAG 20 dB dubbing stems, and 400ms momentary loudness."""
    from pipeline import common

    yt_qc, fb_qc = (
        common.project_export_profile("youtube-8k60", view="qc_core"),
        common.project_export_profile("facebook-1080p60", view="qc_core"),
    )
    assert (yt_qc["audio_channels"], yt_qc["audio_bitrate"], yt_qc["min_audio_bitrate_bps"]) == (2, "384k", 160000)
    assert (fb_qc["audio_channels"], fb_qc["audio_bitrate"], fb_qc["min_audio_bitrate_bps"]) == (2, "256k", 128000)
    mono_rep = qc_core.evaluate_export_encoding(
        make_ffprobe_payload(1920, 1080, 42, 10_000_000, hevc=False, audio_channels=1, audio_bitrate_bps=256000),
        profile="facebook-1080p60",
    )[1]
    low_br_rep = qc_core.evaluate_export_encoding(
        make_ffprobe_payload(1920, 1080, 42, 10_000_000, hevc=False, audio_channels=2, audio_bitrate_bps=64061),
        profile="facebook-1080p60",
    )[1]
    assert (
        mono_rep["ok"] is False
        and mono_rep["checks"]["audio_stream"]["ok"] is False
        and mono_rep["metrics"]["audio_channels"] == 1
    )
    assert low_br_rep["ok"] is False and low_br_rep["checks"]["audio_bitrate_bounds"]["ok"] is False
    no_br = make_ffprobe_payload(7680, 4320, 186, 80_000_000, hevc=True)
    no_br["streams"][1].pop("bit_rate", None)
    assert (
        qc_core.evaluate_export_encoding(no_br, profile="youtube-8k60")[1]["checks"]["audio_bitrate_bounds"]["ok"]
        is False
    )
    assert (
        "audio_bitrate_bounds"
        not in qc_core.evaluate_export_encoding(no_br, profile="youtube-8k60", check_bitrate=False)[1]["checks"]
    )
    preview_no_br = make_ffprobe_payload(1280, 720, 31, 4_000_000, hevc=False)
    preview_no_br["streams"][1].pop("bit_rate", None)
    assert "audio_bitrate_bounds" not in qc_core.evaluate_export_encoding(preview_no_br, profile=None)[1]["checks"]
    hint = lap._fix_hint_for_export_violation("audio_stream: bad", "facebook-1080p60")
    assert "-ac 2" in hint and "-ar 48000" in hint and "256k" in hint
    stems_dir = write_files(
        {n: b"RIFF" for n in ("dialogue_ar_iq.wav", "me_stem_48khz.wav", "sfx_bus_48khz.wav")}, root=tmp_path / "stems"
    )
    stereo_probe, mono_probe = (
        lambda _p, ch=c: ({}, None, {"codec_name": "pcm_s24le", "sample_rate": "48000", "channels": ch}) for c in (2, 1)
    )
    ok_loud = {
        "dialogue_ar_iq.wav": {"integrated_lufs": -14.0, "true_peak_dbtp": -1.5, "is_silent": False},
        "me_stem_48khz.wav": {"integrated_lufs": -34.5, "true_peak_dbtp": -18.0, "is_silent": False},
        "sfx_bus_48khz.wav": {"integrated_lufs": float("-inf"), "true_peak_dbtp": float("-inf"), "is_silent": True},
    }
    assert (
        qc_core.audit_dubbing_stems(stems_dir, probe_fn=stereo_probe, loudness_fn=lambda p: ok_loud[p.name])["ok"]
        is True
    )
    assert (
        qc_core.audit_dubbing_stems(stems_dir, probe_fn=mono_probe, loudness_fn=lambda p: ok_loud[p.name])["ok"]
        is False
    )
    wcag_res = qc_core.audit_dubbing_stems(
        stems_dir,
        probe_fn=stereo_probe,
        loudness_fn=lambda p: {
            **ok_loud,
            "me_stem_48khz.wav": {"integrated_lufs": -30.0, "true_peak_dbtp": -12.0, "is_silent": False},
        }[p.name],
    )
    assert wcag_res["ok"] is False and any("16.00 dB < 20.0 dB" in v for v in wcag_res["violations"])
    for bad_dlg in (
        {"integrated_lufs": float("-inf"), "true_peak_dbtp": float("-inf"), "is_silent": True},
        {"integrated_lufs": -10.5, "true_peak_dbtp": -0.2, "is_silent": False},
    ):
        assert (
            qc_core.audit_dubbing_stems(
                stems_dir,
                probe_fn=stereo_probe,
                loudness_fn=lambda p, _d=bad_dlg: {**ok_loud, "dialogue_ar_iq.wav": _d}[p.name],
            )["ok"]
            is False
        )
    stderr = (
        "[Parsed_ebur128_0 @ 0x1] t: 0.4  TARGET:-23 LUFS  M: -14.2 S: -15.1  I: -14.0 LUFS  LRA: 4.5 LU\n"
        "[Parsed_ebur128_0 @ 0x1] t: 0.8  TARGET:-23 LUFS  M:  -4.2 S: -11.3  I: -14.0 LUFS  LRA: 4.8 LU\n"
        "[Parsed_ebur128_0 @ 0x1] t: 1.2  TARGET:-23 LUFS  M:  -8.1 S: -12.0  I: -14.0 LUFS  LRA: 5.0 LU\n"
        "Summary:\n  Integrated loudness:\n    I: -14.0 LUFS\n    Threshold: -24.1 LUFS\n  Loudness range:\n"
        "    LRA: 5.0 LU\n  True peak:\n    Peak: -1.2 dBFS\n"
    )
    parsed = qc_core._parse_ebur128_stderr(stderr)
    assert (
        parsed["momentary_max_lufs"] == pytest.approx(-4.2, abs=1e-6)
        and parsed["momentary_block_count"] == 3
        and qc_core.DEFAULT_MAX_MOMENTARY_LUFS == pytest.approx(-6.0, abs=1e-6)
    )
    for info, exp_ok in ((parsed, False), ({**parsed, "momentary_max_lufs": -8.5}, True)):
        checks: dict[str, dict[str, object]] = {}
        qc_core._check_export_loudness(
            info,
            standard="youtube",
            loudness_target_lufs=-14.0,
            loudness_tolerance_lu=1.5,
            true_peak_max_dbtp=-1.0,
            loudness_max_lra_lu=12.0,
            loudness_max_short_term_lufs=-9.0,
            loudness_max_momentary_lufs=-6.0,
            record=lambda n, ok, d, **_kw: checks.__setitem__(n, {"ok": ok, "detail": d}),
        )
        assert checks["audio_loudness"]["ok"] is exp_ok and (
            exp_ok or "momentary" in str(checks["audio_loudness"]["detail"]).lower()
        )


@pytest.mark.requires_ffmpeg
def test_ffmpeg_integration_h264_vbv_concat_tts_and_qc_audio_gates(tmp_path: Path):
    """Real FFmpeg integration for single-chapter 60fps concat, silent export_for_profile, and mono/64k QC rejection."""
    src_30 = tmp_path / "src_30fps.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=320x180:rate=30:duration=1",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=48000:cl=stereo:d=1",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            "-shortest",
            str(src_30),
        ],
        check=True,
        capture_output=True,
        timeout=30,
    )
    concat_out = tmp_path / "single_60fps.mp4"
    subprocess.run(
        audio_master.build_concat_chapters_cmd([src_30], concat_out, fps=60, delivery=True, preset="ultrafast"),
        check=True,
        capture_output=True,
        timeout=30,
    )
    _fmt, v_st, _au = qc_core.probe(concat_out)
    assert v_st and v_st.get("r_frame_rate") == "60/1"
    silent_out = audio_master.export_for_profile(
        src_30,
        tmp_path / "silent_fb.mp4",
        "facebook-1080p60",
        preset="ultrafast",
        two_pass=False,
        apply_loudnorm=True,
        use_soxr=False,
        timeout=30,
    )
    assert silent_out.is_file() and silent_out.stat().st_size > 0
    bad_audio = tmp_path / "mono_64k.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=1920x1080:rate=60:duration=1",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:sample_rate=48000:duration=1",
            "-c:v",
            "libx264",
            "-profile:v",
            "high",
            "-level:v",
            "4.2",
            "-pix_fmt",
            "yuv420p",
            "-b:v",
            "4M",
            "-c:a",
            "aac",
            "-ac",
            "1",
            "-ar",
            "48000",
            "-b:a",
            "64k",
            "-shortest",
            str(bad_audio),
        ],
        check=True,
        capture_output=True,
        timeout=30,
    )
    fmt, v_bad, au_bad = qc_core.probe(bad_audio)
    _, rep = qc_core.evaluate_export_encoding(fmt, v_bad, au_bad, profile="facebook-1080p60")
    assert (
        rep["ok"] is False
        and rep["checks"]["audio_stream"]["ok"] is False
        and rep["checks"]["audio_bitrate_bounds"]["ok"] is False
    )


def test_bv_manim_still_cmd_disables_caching(tmp_path: Path):
    """Verify _bv_manim_still_cmd passes --disable_caching in both high-res and low-quality modes."""
    script = tmp_path / "shot.py"
    media_dir = tmp_path / "media"
    cmd_hi = build_video._bv_manim_still_cmd(script, "S01Test", media_dir=media_dir, low_quality=False)
    cmd_lo = build_video._bv_manim_still_cmd(script, "S01Test", media_dir=media_dir, low_quality=True)
    assert "--disable_caching" in cmd_hi and "-s" in cmd_hi
    assert "--disable_caching" in cmd_lo and "-s" in cmd_lo and "-ql" in cmd_lo and "-ql" not in cmd_hi


def test_ttml10_paragraph_level_default_style_ar_and_en():
    """Verify AR and EN TTML 1.0 tracks attach style='defaultStyle' directly on every <p> cue element."""
    import xml.etree.ElementTree as ET

    cap_dir = REPO_ROOT / "videos" / "iraq-digital-govt" / "captions"
    for fname, direction in (("captions.ar.ttml", "rtl"), ("captions.en.ttml", "ltr")):
        root = ET.parse(cap_dir / fname).getroot()
        errs = captions.validate_ttml_styles(root, expected_direction=direction)
        assert errs == [], f"{fname} failed TTML paragraph style validation: {errs}"
        p_elems = [el for el in root.iter() if el.tag.endswith("}p") or el.tag == "p"]
        assert len(p_elems) >= 403
        assert all(el.attrib.get("style") == "defaultStyle" for el in p_elems)
    ar_root = ET.parse(cap_dir / "captions.ar.ttml").getroot()
    first_p = next(el for el in ar_root.iter() if el.tag.endswith("}p") or el.tag == "p")
    first_p.attrib.pop("style", None)
    mutated_errs = captions.validate_ttml_styles(ar_root, expected_direction="rtl")
    assert len(mutated_errs) >= 1


def test_make_captions_compiles_bilingual_sdh_parity(tmp_path: Path):
    """Verify build_video.generate_captions compiles shot-cut-aligned bilingual SRT/VTT/TTML preserving 5 SDH cues."""
    import xml.etree.ElementTree as ET
    from pipeline import captions as cap_mod

    ep_dir = REPO_ROOT / "videos" / "iraq-digital-govt"
    ep_cuts = build_video.extract_episode_shot_cuts("iraq-digital-govt")
    ar_srt, ar_vtt, n_cues, problems = build_video.generate_captions(
        script_path=ep_dir / "script-round36.txt",
        out_dir=tmp_path,
        episode="iraq-digital-govt",
    )
    assert n_cues >= 403 and problems == []
    for fname in (
        "captions.ar.srt",
        "captions.ar.vtt",
        "captions.ar.ttml",
        "captions.en.srt",
        "captions.en.vtt",
        "captions.en.ttml",
    ):
        assert (tmp_path / fname).is_file(), f"missing compiled caption track: {fname}"
    ar_cues = cap_mod.parse_srt(ar_srt.read_text(encoding="utf-8"))
    en_cues = cap_mod.parse_srt((tmp_path / "captions.en.srt").read_text(encoding="utf-8"))
    assert len(ar_cues) == len(en_cues) == n_cues
    assert [(c.start_srt, c.end_srt) for c in ar_cues] == [(c.start_srt, c.end_srt) for c in en_cues]
    sdh_count = sum(1 for c in ar_cues if "[" in c.text and "]" in c.text)
    assert sdh_count >= 5
    assert (
        cap_mod.validate(
            cap_mod.parse_subtitles(ar_srt.read_text(encoding="utf-8")),
            max_cpl=42,
            max_cps=17.0,
            require_rtl_marks=True,
            shot_cuts=ep_cuts,
        )
        == []
    )
    assert (
        cap_mod.validate_ttml_styles(ET.parse(tmp_path / "captions.ar.ttml").getroot(), expected_direction="rtl") == []
    )
    assert (
        cap_mod.validate_ttml_styles(ET.parse(tmp_path / "captions.en.ttml").getroot(), expected_direction="ltr") == []
    )


def test_sources_tool_episode_chapter_sync_updates_localized_description(
    tmp_path: Path, repo_ast_cache, live_sources_payloads
):
    """Verify episode-scoped chapter sync updates embedded localized_description chapters and preserves SEO/sources
    parity.
    """
    from pipeline import sources_tool

    parser = sources_tool.build_parser()
    assert parser.parse_args(["sync-chapters", "--episode", "iraq-digital-govt"]).episode == "iraq-digital-govt"
    assert parser.parse_args(["sync-metadata", "--episode", "iraq-digital-govt"]).episode == "iraq-digital-govt"
    ep_dir = REPO_ROOT / "videos" / "iraq-digital-govt"
    tmp_ep = tmp_path / "iraq-digital-govt"
    tmp_ep.mkdir()
    for fname in ("episode.json", "sources_config.json", "metadata_seo.md", "localization_manifest.json"):
        shutil.copy2(ep_dir / fname, tmp_ep / fname)
    ch3_ts = sources_tool.CANONICAL_CHAPTERS[2][0]
    man = json.loads((tmp_ep / "localization_manifest.json").read_text(encoding="utf-8"))
    man["chapters_en"][2]["timestamp"] = "03:20"
    man["chapters_en_text"] = man["chapters_en_text"].replace(f"{ch3_ts} ", "03:20 ", 1)
    man["localized_description"] = man["localized_description"].replace(f"\n{ch3_ts} ", "\n03:20 ", 1)
    (tmp_ep / "localization_manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding="utf-8")
    sources_tool.sync_chapters_to_files(
        tmp_ep / "metadata_seo.md",
        manifest_path=tmp_ep / "localization_manifest.json",
        chapters=sources_tool.CANONICAL_CHAPTERS,
        sources_config_path=tmp_ep / "sources_config.json",
    )
    synced = json.loads((tmp_ep / "localization_manifest.json").read_text(encoding="utf-8"))
    desc = synced["localized_description"]
    assert f"\n{ch3_ts} " in desc and "\n03:20 " not in desc
    assert desc.count("\nChapters\n") == 1
    assert len(desc) <= 5000 and "25" in desc
    meta_text = repo_ast_cache.get_text(ep_dir / "metadata_seo.md")
    tags_match = re.search(r"## 5\.[^\n]*\n+-\s+\*\*وسوم يوتيوب[^\n]*\n\s+`([^`]+)`", meta_text)
    assert tags_match is not None
    tags = [t.strip() for t in tags_match.group(1).split(",") if t.strip()]
    yt_chars = sum(len(f'"{t}"') if " " in t else len(t) for t in tags) + max(0, len(tags) - 1)
    assert yt_chars <= 500
    assert "الحكومة الإلكترونية" in tags and "SuperQi" in tags
    catalog = live_sources_payloads.catalog
    const_src = next(s for s in catalog["sources"] if s["domain"] == "constituteproject.org")
    assert any("/constitution/Iraq_2005" in c.get("url", "") for c in const_src.get("citations", []))


def test_x265_passlogfile_backslash_colon_escaping_and_protocol_whitelist(tmp_path: Path):
    """Verify x265 passlogfile escapes backslashes before colons and FFmpeg cmds enforce -protocol_whitelist file,pipe.
    """
    spec = audio_master.EXPORT_PROFILES["youtube-8k60"]
    args = audio_master._build_x265_video_args(
        preset="medium", gop_frames=120, spec=spec, pass_num=1, passlogfile=r"C:\tmp\run:1\x265_2pass"
    )
    x265_params = args[args.index("-x265-params") + 1]
    assert r"stats=C\:\\tmp\\run\:1\\x265_2pass.log" in x265_params
    assert r"\\:" not in x265_params
    sample_in = tmp_path / "in.mp4"
    sample_out = tmp_path / "out.mp4"
    concat_cmd = audio_master.build_concat_chapters_cmd([sample_in], sample_out, fps=60, delivery=True)
    inspect_cmd = qc_core.build_single_pass_inspection_cmd(sample_in)
    for cmd in (concat_cmd, inspect_cmd):
        idx = cmd.index("-protocol_whitelist")
        assert cmd[idx + 1] == "file,pipe"
    assert qc_core.FFMPEG_LOCAL_PROTOCOL_WHITELIST == "file,pipe"
    assert audio_master.FFMPEG_LOCAL_PROTOCOL_WHITELIST == "file,pipe"


@pytest.mark.requires_ffmpeg
def test_pcm_headroom_post_resample_limiter_and_dry_high_crest_dialogue_stem(tmp_path: Path):
    """Unified PCM -1.2 dBTP headroom + -1.1 dBFS limiter and dry voice pre-limiting pass QC on plosive/high-crest
    fixtures.
    """
    dry_prep = audio_master._build_voice_prep_chain(use_soxr=False, tts_mastering=False, voice_align_db=0.0)
    assert audio_master.PREMIX_SAFETY_LIMITER_FILTER in dry_prep
    assert "acompressor=" not in dry_prep and "deesser=" not in dry_prep and "equalizer=" not in dry_prep
    tts_pcm = audio_master.build_tts_mastering_filter(use_soxr=False, aac_headroom=False)
    assert "TP=-1.2" in tts_pcm and audio_master.PCM_PEAK_LIMITER_FILTER in tts_pcm
    plosive_wav = tmp_path / "plosive_24k.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "aevalsrc=exprs='0.65*sin(2*PI*7800*t)*lt(mod(t,0.4),0.012)+0.18*sin(2*PI*220*t)':s=24000:d=5",
            "-c:a",
            "pcm_s16le",
            "-ar",
            "24000",
            "-ac",
            "1",
            str(plosive_wav),
        ],
        check=True,
        timeout=60,
    )
    out_wav = tmp_path / "mastered_plosive.wav"
    audio_master.master_gemini_tts_wav(plosive_wav, out_wav, output_format="wav", standard="youtube")
    qc_plosive = qc_core.measure_loudness(out_wav)
    assert qc_plosive["within_tp"] is True and qc_plosive["true_peak_dbtp"] <= -1.0
    assert abs(qc_plosive["integrated_lufs"] - (-14.0)) <= 1.0
    crest_wav = tmp_path / "high_crest_24k.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "aevalsrc=exprs='0.95*sin(2*PI*1200*t)*lt(mod(t,0.6),0.008)+0.06*sin(2*PI*200*t)':s=24000:d=5",
            "-c:a",
            "pcm_s16le",
            "-ar",
            "24000",
            "-ac",
            "1",
            str(crest_wav),
        ],
        check=True,
        timeout=60,
    )
    stems_dir = tmp_path / "stems_dry"
    audio_master.export_dubbing_stems(crest_wav, stems_dir, tts_mastering=False, standard="youtube")
    audit = qc_core.audit_dubbing_stems(stems_dir, require_stems=True)
    assert audit["ok"] is True, audit["violations"]


@pytest.mark.requires_ffmpeg_libx265
def test_calibrated_aac_speech_floor_and_hevc_trace_headers_closed_gop_audit(tmp_path: Path, make_ffprobe_payload):
    """Dual-mono 384k speech passes calibrated 160k floor; HEVC trace_headers rejects CRA_NUT open-GOP and passes IDR
    closed-GOP.
    """
    speech_ok = qc_core.evaluate_export_encoding(
        make_ffprobe_payload(7680, 4320, 186, 80_000_000, hevc=True, audio_channels=2, audio_bitrate_bps=225525),
        profile="youtube-8k60",
    )[1]
    assert speech_ok["checks"]["audio_bitrate_bounds"]["ok"] is True
    speech_starved = qc_core.evaluate_export_encoding(
        make_ffprobe_payload(7680, 4320, 186, 80_000_000, hevc=True, audio_channels=2, audio_bitrate_bps=96000),
        profile="youtube-8k60",
    )[1]
    assert speech_starved["checks"]["audio_bitrate_bounds"]["ok"] is False
    for tag, open_gop in (("open", 1), ("closed", 0)):
        out_mp4 = tmp_path / f"hevc_{tag}.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-v",
                "error",
                "-y",
                "-f",
                "lavfi",
                "-i",
                "testsrc2=size=160x90:rate=30:duration=2",
                "-c:v",
                "libx265",
                "-tag:v",
                "hvc1",
                "-pix_fmt",
                "yuv420p",
                "-x265-params",
                f"keyint=30:min-keyint=30:scenecut=0:open-gop={open_gop}",
                str(out_mp4),
            ],
            check=True,
            timeout=60,
        )
        kf = qc_core.probe_keyframes(out_mp4)
        rep = qc_core.evaluate_export_encoding(
            make_ffprobe_payload(7680, 4320, 186, 80_000_000, hevc=True, fps="30/1"),
            profile=None,
            keyframe_info=kf,
        )[1]
        if open_gop:
            assert kf["cra_count"] >= 1 and kf["closed_gop"] is False
            assert rep["checks"]["gop_interval"]["ok"] is False
            assert any("open-gop=0" in v for v in rep["violations"])
        else:
            assert kf["cra_count"] == 0 and kf["idr_count"] >= 2 and kf["closed_gop"] is True
            assert rep["checks"]["gop_interval"]["ok"] is True


@pytest.mark.requires_ffmpeg
def test_h264_dynamic_level_4k60_ffmpeg_integration(tmp_path: Path):
    """Profile-free 4K60 H.264 finalize_master selects Level 5.2 with zero libx264 level-limit warnings."""
    src_4k = tmp_path / "src_4k60.mp4"
    src_wav = tmp_path / "voice.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "color=c=0x102030:s=3840x2160:r=60:d=0.5",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            "-colorspace",
            "bt709",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-color_range",
            "tv",
            str(src_4k),
        ],
        check=True,
        timeout=60,
    )
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-v",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "sine=f=440:r=48000:d=0.5",
            "-c:a",
            "pcm_s16le",
            "-ac",
            "2",
            str(src_wav),
        ],
        check=True,
        timeout=60,
    )
    out_4k = tmp_path / "out_4k60_h264.mp4"
    audio_master.finalize_master(
        src_4k,
        src_wav,
        out_4k,
        codec="h264",
        profile=None,
        preset="ultrafast",
        auto_discover_timeline=False,
        tension_ducking=False,
    )
    info = audio_master.probe_media(out_4k)
    assert info["video"]["width"] == 3840 and info["video"]["height"] == 2160
    assert int(info["video"]["level"]) == 52


@pytest.mark.requires_ffmpeg
def test_fail_closed_dubbing_stems_mla_delegation_and_corrupt_mp4_packaging(tmp_path: Path):
    """Fail-closed gates reject incomplete/16-bit/clipping stems, 0-byte MLA WAVs, and corrupt MP4s in package_delivery.
    """
    from pipeline import localization_and_publish as lp, package_delivery, qc_core

    partial_dir = tmp_path / "partial_stems"
    partial_dir.mkdir()
    (partial_dir / "me_stem_48khz.wav").write_bytes(b"RIFF")
    p16 = lambda _p: ({}, None, {"codec_name": "pcm_s16le", "sample_rate": "48000", "channels": 2})
    res_partial = qc_core.audit_dubbing_stems(
        partial_dir,
        require_stems=True,
        probe_fn=p16,
        loudness_fn=lambda _p: {"integrated_lufs": -36.0, "true_peak_dbtp": -0.4, "is_silent": False},
    )
    assert res_partial["ok"] is False
    assert any("pcm_s24le" in v for v in res_partial["violations"])
    assert any("dialogue_ar_iq.wav" in v for v in res_partial["violations"])
    assert any("sfx_bus_48khz.wav" in v for v in res_partial["violations"])
    assert any("true peak" in v.lower() for v in res_partial["violations"])
    zero_dir = tmp_path / "zero_stems"
    zero_dir.mkdir()
    for name in ("dialogue_ar_iq.wav", "me_stem_48khz.wav", "sfx_bus_48khz.wav"):
        (zero_dir / name).write_bytes(b"")
    ep_dir = REPO_ROOT / "videos" / "iraq-digital-govt"
    mla_res = lp.verify_mla_packaging(
        manifest_path=ep_dir / "localization_manifest.json",
        cadence_path=ep_dir / "analytics_cadence.json",
        stems_dir=zero_dir,
    )
    assert mla_res["passed"] is False and mla_res["checks"]["stems_dir_files"] is False
    corrupt_mp4 = tmp_path / "corrupt.mp4"
    corrupt_mp4.write_bytes(b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isomBAD")
    pkg_out = tmp_path / "pkg_corrupt"
    with pytest.raises(SystemExit, match="Media probe failed"):
        package_delivery.main(["--out", str(pkg_out), "--files", str(corrupt_mp4)])
    assert not (pkg_out / "manifest.json").exists()


def _probe_hevc_nal_units(video_path, *, timeout=qc_core.DEFAULT_QC_FFMPEG_TIMEOUT):
    """Test-only HEVC-filtered wrapper around `qc_core._probe_video_nal_units`."""
    res = qc_core._probe_video_nal_units(video_path, timeout=timeout)
    return res if (res and res.get("codec_name") == "hevc") else None


def test_mp4_hevc_nal_pure_python_stco_co64_stz2_multinal_and_malformed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, make_mp4_box
):
    """Pure-Python MP4 HEVC NAL audit handles stco/co64/stz2/multi-NAL without FFmpeg and fails closed on malformed
    boxes.
    """

    def _nal(nal_type: int, payload: bytes = b"\x00\x01", len_size: int = 4) -> bytes:
        body = bytes([(nal_type & 0x3F) << 1, 0x01]) + payload
        return len(body).to_bytes(len_size, "big") + body

    def _build_mp4(
        samples: list[bytes],
        *,
        codec_tag: bytes = b"hvc1",
        use_co64: bool = False,
        use_stz2: bool = False,
        hvcc_payload: bytes | None = None,
        len_size: int = 4,
        bad_stco: int | None = None,
    ) -> bytes:
        hvcc = make_mp4_box(
            b"hvcC", (b"\x00" * 21 + bytes([0xFC | (len_size - 1)]) + b"\x00") if hvcc_payload is None else hvcc_payload
        )
        entry = make_mp4_box(codec_tag, b"\x00" * 78 + (hvcc if codec_tag in (b"hvc1", b"hev1") else b""))
        stsd = make_mp4_box(b"stsd", struct.pack(">4sI", b"\x00" * 4, 1) + entry)
        stsc = make_mp4_box(b"stsc", struct.pack(">4sIIII", b"\x00" * 4, 1, 1, len(samples), 1))
        stsz = (
            make_mp4_box(
                b"stz2",
                struct.pack(">4s3sBI", b"\x00" * 4, b"\x00" * 3, 8, len(samples)) + bytes(len(s) for s in samples),
            )
            if use_stz2
            else make_mp4_box(
                b"stsz",
                struct.pack(">4sII", b"\x00" * 4, 0, len(samples))
                + b"".join(struct.pack(">I", len(s)) for s in samples),
            )
        )
        ftyp = make_mp4_box(b"ftyp", b"isom\x00\x00\x02\x00isom")
        mdat_payload = b"".join(samples)
        mdat = make_mp4_box(b"mdat", mdat_payload)
        offset = (len(ftyp) + 8) if bad_stco is None else bad_stco
        stco = (
            make_mp4_box(b"co64", struct.pack(">4sIQ", b"\x00" * 4, 1, offset))
            if use_co64
            else make_mp4_box(b"stco", struct.pack(">4sII", b"\x00" * 4, 1, offset))
        )
        stbl = make_mp4_box(b"stbl", stsd + stsc + stsz + stco)
        mdia = make_mp4_box(
            b"mdia", make_mp4_box(b"hdlr", b"\x00" * 8 + b"vide" + b"\x00" * 12) + make_mp4_box(b"minf", stbl)
        )
        return ftyp + mdat + make_mp4_box(b"moov", make_mp4_box(b"trak", mdia))

    monkeypatch.setattr(
        qc_core, "run_subprocess", lambda *_a, **_kw: SimpleNamespace(returncode=0, stdout="hevc\n", stderr="")
    )
    monkeypatch.setattr(
        qc_core.subprocess, "Popen", lambda *_a, **_kw: (_ for _ in ()).throw(AssertionError("unexpected ffmpeg"))
    )
    closed_mp4 = tmp_path / "closed_stco.mp4"
    closed_mp4.write_bytes(_build_mp4([_nal(19), _nal(1), _nal(20)]))
    res_closed = _probe_hevc_nal_units(closed_mp4)
    assert res_closed == {
        "codec_name": "hevc",
        "idr_count": 2,
        "idr_w_radl_count": 1,
        "idr_n_lp_count": 1,
        "cra_count": 0,
        "bla_count": 0,
        "vps_count": 0,
        "sps_count": 0,
        "pps_count": 0,
        "inband_param_set_count": 0,
        "first_au_is_idr": True,
        "closed_gop": True,
        "sample_entry_tag": "hvc1",
    }
    inband_hvc1_mp4 = tmp_path / "inband_hvc1.mp4"
    inband_hvc1_mp4.write_bytes(_build_mp4([_nal(32) + _nal(33) + _nal(34) + _nal(19), _nal(1), _nal(20)]))
    res_inband_hvc1 = _probe_hevc_nal_units(inband_hvc1_mp4)
    assert (
        res_inband_hvc1 is not None
        and res_inband_hvc1["vps_count"] == 1
        and res_inband_hvc1["sps_count"] == 1
        and res_inband_hvc1["pps_count"] == 1
        and res_inband_hvc1["inband_param_set_count"] == 3
        and res_inband_hvc1["sample_entry_tag"] == "hvc1"
    )
    inband_hev1_mp4 = tmp_path / "inband_hev1.mp4"
    inband_hev1_mp4.write_bytes(
        _build_mp4([_nal(32) + _nal(33) + _nal(34) + _nal(19), _nal(1), _nal(20)], codec_tag=b"hev1")
    )
    res_inband_hev1 = _probe_hevc_nal_units(inband_hev1_mp4)
    assert (
        res_inband_hev1 is not None
        and res_inband_hev1["inband_param_set_count"] == 3
        and res_inband_hev1["sample_entry_tag"] == "hev1"
    )
    base_v = {
        "codec_type": "video",
        "codec_name": "hevc",
        "codec_tag_string": "hvc1",
        "profile": "Main",
        "level": 186,
        "width": 7680,
        "height": 4320,
        "pix_fmt": "yuv420p",
        "field_order": "progressive",
        "r_frame_rate": "60/1",
        "avg_frame_rate": "60/1",
        "color_space": "bt709",
        "color_primaries": "bt709",
        "color_transfer": "bt709",
        "color_range": "tv",
        "sample_aspect_ratio": "1:1",
        "display_aspect_ratio": "16:9",
        "chroma_location": "left",
        "duration": "2.0",
    }
    base_a = {
        "codec_type": "audio",
        "codec_name": "aac",
        "profile": "LC",
        "sample_rate": "48000",
        "channels": 2,
        "bit_rate": "384000",
        "duration": "2.0",
    }
    base_kf = {"total_frames": 120, "keyframe_indices": [0, 60], "max_gop_frames": 60}
    _, rep_clean = qc_core.evaluate_export_encoding(
        {"duration": "2.0"}, base_v, base_a, keyframe_info={**base_kf, **res_closed}, check_bitrate=False
    )
    assert rep_clean["ok"] is True and rep_clean["checks"]["hevc_hvc1_inband_headers"]["ok"] is True
    _, rep_bad_hvc1 = qc_core.evaluate_export_encoding(
        {"duration": "2.0"}, base_v, base_a, keyframe_info={**base_kf, **res_inband_hvc1}, check_bitrate=False
    )
    assert (
        rep_bad_hvc1["ok"] is False
        and rep_bad_hvc1["checks"]["hevc_hvc1_inband_headers"]["ok"] is False
        and any("hevc_hvc1_inband_headers" in v for v in rep_bad_hvc1["violations"])
    )
    _, rep_ok_hev1 = qc_core.evaluate_export_encoding(
        {"duration": "2.0"},
        {**base_v, "codec_tag_string": "hev1"},
        base_a,
        keyframe_info={**base_kf, **res_inband_hev1},
        check_bitrate=False,
    )
    assert "hevc_hvc1_inband_headers" not in rep_ok_hev1["checks"]
    assert not any("hevc_hvc1_inband_headers" in v for v in rep_ok_hev1["violations"])
    open_mp4 = tmp_path / "open_co64_stz2.mp4"
    open_mp4.write_bytes(
        _build_mp4(
            [_nal(20, len_size=2), _nal(21, len_size=2), _nal(16, len_size=2)],
            codec_tag=b"hev1",
            use_co64=True,
            use_stz2=True,
            len_size=2,
        )
    )
    res_open = _probe_hevc_nal_units(open_mp4)
    assert (
        res_open is not None
        and res_open["cra_count"] == 1
        and res_open["bla_count"] == 1
        and res_open["closed_gop"] is False
        and res_open["sample_entry_tag"] == "hev1"
    )
    avc_mp4 = tmp_path / "h264.mp4"
    avc_mp4.write_bytes(_build_mp4([_nal(1)], codec_tag=b"avc1"))
    assert _probe_hevc_nal_units(avc_mp4) is None
    for name, raw in (
        ("bad_hvcc.mp4", _build_mp4([_nal(19)], hvcc_payload=b"\x01\x02")),
        ("bad_stco.mp4", _build_mp4([_nal(19)], bad_stco=999_999)),
        ("bad_nal.mp4", _build_mp4([b"\x00\x00\x00\xff\x26\x01"])),
    ):
        p = tmp_path / name
        p.write_bytes(raw)
        with pytest.raises(RuntimeError):
            _probe_hevc_nal_units(p)


def test_mp4_h264_nal_pure_python_sei_co64_stz2_and_malformed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, make_mp4_box
):
    """Pure-Python MP4 H.264 NAL audit handles SEI Recovery Point RBSP, co64/stz2 without FFmpeg, and fails closed."""

    def _nal(nal_type: int, payload: bytes = b"\x88", len_size: int = 4) -> bytes:
        body = bytes([0x60 | (nal_type & 0x1F)]) + payload
        return len(body).to_bytes(len_size, "big") + body

    def _build_avc_mp4(
        samples: list[bytes],
        *,
        codec_tag: bytes = b"avc1",
        use_co64: bool = False,
        use_stz2: bool = False,
        avcc_payload: bytes | None = None,
        len_size: int = 4,
        bad_stco: int | None = None,
    ) -> bytes:
        avcc = make_mp4_box(
            b"avcC",
            (b"\x01\x64\x00\x28" + bytes([0xFC | (len_size - 1)]) + b"\xe0\x00")
            if avcc_payload is None
            else avcc_payload,
        )
        entry = make_mp4_box(codec_tag, b"\x00" * 78 + avcc)
        stsd = make_mp4_box(b"stsd", struct.pack(">4sI", b"\x00" * 4, 1) + entry)
        stsc = make_mp4_box(b"stsc", struct.pack(">4sIIII", b"\x00" * 4, 1, 1, len(samples), 1))
        stsz = (
            make_mp4_box(
                b"stz2",
                struct.pack(">4s3sBI", b"\x00" * 4, b"\x00" * 3, 8, len(samples)) + bytes(len(s) for s in samples),
            )
            if use_stz2
            else make_mp4_box(
                b"stsz",
                struct.pack(">4sII", b"\x00" * 4, 0, len(samples))
                + b"".join(struct.pack(">I", len(s)) for s in samples),
            )
        )
        ftyp = make_mp4_box(b"ftyp", b"isom\x00\x00\x02\x00isom")
        mdat = make_mp4_box(b"mdat", b"".join(samples))
        offset = (len(ftyp) + 8) if bad_stco is None else bad_stco
        stco = (
            make_mp4_box(b"co64", struct.pack(">4sIQ", b"\x00" * 4, 1, offset))
            if use_co64
            else make_mp4_box(b"stco", struct.pack(">4sII", b"\x00" * 4, 1, offset))
        )
        stbl = make_mp4_box(b"stbl", stsd + stsc + stsz + stco)
        mdia = make_mp4_box(
            b"mdia", make_mp4_box(b"hdlr", b"\x00" * 8 + b"vide" + b"\x00" * 12) + make_mp4_box(b"minf", stbl)
        )
        return ftyp + mdat + make_mp4_box(b"moov", make_mp4_box(b"trak", mdia))

    monkeypatch.setattr(
        qc_core, "run_subprocess", lambda *_a, **_kw: SimpleNamespace(returncode=0, stdout="h264\n", stderr="")
    )
    monkeypatch.setattr(
        qc_core.subprocess, "Popen", lambda *_a, **_kw: (_ for _ in ()).throw(AssertionError("unexpected ffmpeg"))
    )
    closed_mp4 = tmp_path / "h264_closed.mp4"
    closed_mp4.write_bytes(_build_avc_mp4([_nal(7) + _nal(8) + _nal(5), _nal(1), _nal(5)]))
    assert qc_core._probe_video_nal_units(closed_mp4) == {
        "codec_name": "h264",
        "idr_count": 2,
        "recovery_point_count": 0,
        "first_au_is_idr": True,
        "closed_gop": True,
    }
    assert _probe_hevc_nal_units(closed_mp4) is None
    # Multi-message SEI: payloadType=5 (4 bytes containing 0x00 0x00 0x03 emulation prevention) + payloadType=6
    # (Recovery Point)
    sei_rbsp_escaped = b"\x05\x04\x00\x00\x03\x01\x02\x06\x01\x80\x80"
    open_mp4 = tmp_path / "h264_open_co64_stz2.mp4"
    open_mp4.write_bytes(
        _build_avc_mp4(
            [_nal(5, len_size=2), _nal(6, sei_rbsp_escaped, len_size=2) + _nal(1, len_size=2)],
            codec_tag=b"avc3",
            use_co64=True,
            use_stz2=True,
            len_size=2,
        )
    )
    res_open = qc_core._probe_video_nal_units(open_mp4)
    assert res_open == {
        "codec_name": "h264",
        "idr_count": 1,
        "recovery_point_count": 1,
        "first_au_is_idr": True,
        "closed_gop": False,
    }
    for name, raw in (
        ("bad_avcc.mp4", _build_avc_mp4([_nal(5)], avcc_payload=b"\x01\x64")),
        ("bad_h264_stco.mp4", _build_avc_mp4([_nal(5)], bad_stco=999_999)),
        ("bad_h264_nal.mp4", _build_avc_mp4([b"\x00\x00\x00\xff\x65"])),
    ):
        p = tmp_path / name
        p.write_bytes(raw)
        with pytest.raises(RuntimeError):
            qc_core._probe_video_nal_units(p)


@pytest.mark.requires_ffmpeg
def test_h264_nal_open_gop_qc_and_trace_headers_parity(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, make_ffprobe_payload
):
    """libx264 open-GOP fails gop_interval, closed-GOP passes, MP4 skips ffmpeg, and MKV/fMP4 match via trace_headers.
    """
    real_popen = qc_core.subprocess.Popen
    for tag, open_gop in (("closed", 0), ("open", 1)):
        mp4 = tmp_path / f"h264_{tag}.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-v",
                "error",
                "-y",
                "-f",
                "lavfi",
                "-i",
                "testsrc2=size=160x90:rate=30:duration=2",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-x264-params",
                f"keyint=30:min-keyint=30:scenecut=0:open-gop={open_gop}",
                str(mp4),
            ],
            check=True,
            timeout=60,
        )
        ref = qc_core._stream_h264_trace_headers(mp4, str(mp4), timeout=60)

        def _no_ffmpeg_popen(cmd, *a, **kw):
            if cmd and str(cmd[0]) == "ffmpeg":
                raise AssertionError("MP4 should not spawn ffmpeg")
            return real_popen(cmd, *a, **kw)

        monkeypatch.setattr(qc_core.subprocess, "Popen", _no_ffmpeg_popen)
        kf = qc_core.probe_keyframes(mp4, timeout=60)
        monkeypatch.setattr(qc_core.subprocess, "Popen", real_popen)
        for k, v in ref.items():
            assert kf[k] == v
        rep = qc_core.evaluate_export_encoding(
            make_ffprobe_payload(1920, 1080, 186, 12_000_000, hevc=False, fps="30/1"),
            profile=None,
            keyframe_info=kf,
        )[1]
        if open_gop:
            assert kf["recovery_point_count"] >= 1 and kf["closed_gop"] is False
            assert rep["checks"]["gop_interval"]["ok"] is False
            assert any("open-gop=0" in v for v in rep["violations"])
            for ext, extra in (("mkv", []), ("fmp4.mp4", ["-movflags", "frag_keyframe+empty_moov"])):
                alt = tmp_path / f"h264_open.{ext}"
                subprocess.run(
                    ["ffmpeg", "-hide_banner", "-v", "error", "-y", "-i", str(mp4), "-c:v", "copy", *extra, str(alt)],
                    check=True,
                    timeout=60,
                )
                fb = qc_core._probe_video_nal_units(alt, timeout=60)
                assert fb == ref and fb["recovery_point_count"] >= 1 and fb["closed_gop"] is False
        else:
            assert kf["recovery_point_count"] == 0 and kf["idr_count"] >= 2 and kf["closed_gop"] is True
            assert rep["checks"]["gop_interval"]["ok"] is True


@pytest.mark.requires_ffmpeg_libx265
def test_hevc_nal_parity_no_ffmpeg_mp4_and_streaming_popen_fallback(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Pure-Python MP4 audit matches FFmpeg trace_headers without spawning ffmpeg; MKV/fMP4 use streaming Popen fallback
    with timeout cleanup.
    """
    real_popen = qc_core.subprocess.Popen
    for tag, open_gop in (("closed", 0), ("open", 1)):
        mp4 = tmp_path / f"parity_{tag}.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-v",
                "error",
                "-y",
                "-f",
                "lavfi",
                "-i",
                "testsrc2=size=160x90:rate=30:duration=2",
                "-c:v",
                "libx265",
                "-tag:v",
                "hvc1",
                "-pix_fmt",
                "yuv420p",
                "-x265-params",
                f"keyint=30:min-keyint=30:scenecut=0:open-gop={open_gop}",
                str(mp4),
            ],
            check=True,
            timeout=60,
        )
        ref = qc_core._stream_hevc_trace_headers(mp4, str(mp4), timeout=60)
        monkeypatch.setattr(
            qc_core.subprocess,
            "Popen",
            lambda cmd, *a, **kw: (
                (_ for _ in ()).throw(AssertionError("MP4 should not spawn ffmpeg"))
                if cmd and str(cmd[0]) == "ffmpeg"
                else real_popen(cmd, *a, **kw)
            ),
        )
        pure = _probe_hevc_nal_units(mp4, timeout=60)
        monkeypatch.setattr(qc_core.subprocess, "Popen", real_popen)
        assert pure is not None and pure.get("sample_entry_tag") == "hvc1"
        assert {k: v for k, v in pure.items() if k != "sample_entry_tag"} == ref
        if tag == "open":
            for ext, extra in (("mkv", []), ("fmp4.mp4", ["-movflags", "frag_keyframe+empty_moov"])):
                alt = tmp_path / f"open_alt.{ext}"
                subprocess.run(
                    ["ffmpeg", "-hide_banner", "-v", "error", "-y", "-i", str(mp4), "-c:v", "copy", *extra, str(alt)],
                    check=True,
                    timeout=60,
                )
                fb = _probe_hevc_nal_units(alt, timeout=60)
                assert fb == ref and fb["cra_count"] >= 1 and fb["closed_gop"] is False
    killed, closed = [], []
    slow_stderr = type(
        "_SlowStderr",
        (io.BytesIO,),
        {
            "readline": lambda self, *_a: b"nal_unit_type = 19\n",
            "close": lambda self: (closed.append(True), io.BytesIO.close(self))[1],
        },
    )()
    hanging = SimpleNamespace(
        returncode=None, stderr=slow_stderr, kill=lambda: killed.append(True), wait=lambda timeout=None: 0
    )
    monkeypatch.setattr(qc_core.subprocess, "Popen", lambda *_a, **_kw: hanging)
    with pytest.raises(subprocess.TimeoutExpired):
        qc_core._stream_hevc_trace_headers(tmp_path / "hang.mkv", str(tmp_path / "hang.mkv"), timeout=-1.0)
    assert killed == [True] and closed == [True]


def test_ttml10_element_scoped_styles_and_english_readability_qc(tmp_path: Path):
    """TTML 1.0 separates bodyStyle/defaultStyle, rejects body/div non-inheritable attrs, and validates English TTML."""
    import xml.etree.ElementTree as ET
    from pipeline import captions as cap_mod, qc_local

    cues_ar = [{"start": 0.0, "end": 2.0, "lines": [cap_mod.apply_rtl_marks("مرحبا بالعالم")]}]
    xml_ar = cap_mod.render_ttml_xml(cues_ar, language="ar", direction="rtl", apply_rtl=False)
    root_ar = ET.fromstring(xml_ar)
    body_ar = root_ar.find("{http://www.w3.org/ns/ttml}body")
    assert body_ar is not None and body_ar.attrib.get("style") == "bodyStyle"
    assert cap_mod.validate_ttml_xml(xml_ar, expected_language="ar", expected_direction="rtl")["ok"] is True
    assert cap_mod.validate_ttml_styles(root_ar, expected_direction="rtl") == []
    # Reject non-inheritable backgroundColor/unicodeBidi attached to <body>
    bad_body = xml_ar.replace('style="bodyStyle"', 'style="bodyStyle defaultStyle"')
    rep_body = cap_mod.validate_ttml_xml(bad_body, expected_language="ar", expected_direction="rtl")
    assert rep_body["ok"] is False and any("TTML_BODY_STYLE" in v for v in rep_body["violations"])
    assert any(
        "TTML_BODY_STYLE" in v for v in cap_mod.validate_ttml_styles(ET.fromstring(bad_body), expected_direction="rtl")
    )
    # Reject unstyled <p> cues and non-embed RTL <p> cues, and survive cyclic <style> refs
    bare_p = xml_ar.replace('style="defaultStyle">', ">")
    assert cap_mod.validate_ttml_xml(bare_p, expected_language="ar", expected_direction="rtl")["ok"] is False
    bad_rtl = xml_ar.replace('tts:unicodeBidi="embed"', 'tts:unicodeBidi="normal"')
    assert cap_mod.validate_ttml_xml(bad_rtl, expected_language="ar", expected_direction="rtl")["ok"] is False
    cyclic = (
        '<tt xmlns="http://www.w3.org/ns/ttml" xmlns:tts="http://www.w3.org/ns/ttml#styling" xml:lang="en">'
        '<head><styling><style xml:id="a" style="b" tts:backgroundColor="#000000"/>'
        '<style xml:id="b" style="a" tts:unicodeBidi="normal"/></styling></head>'
        '<body><div><p begin="00:00:00.000" end="00:00:02.000" style="a">Cycle safe.</p></div></body></tt>'
    )
    assert cap_mod.validate_ttml_xml(cyclic, require_rtl_marks=False, expected_language="en")["ok"] is True
    # check_captions_readability validates BOTH captions.ar.ttml and captions.en.ttml
    ep_dir = REPO_ROOT / "videos" / "iraq-digital-govt"
    rep_live = qc_local.check_captions_readability(ep_dir)
    assert rep_live["ok"] is True
    assert "captions.ar.ttml" in rep_live["files_checked"] and "captions.en.ttml" in rep_live["files_checked"]
    # Broken English TTML alone fails check_captions_readability
    mini = tmp_path / "ep"
    (mini / "captions").mkdir(parents=True)
    bad_en = cap_mod.render_ttml_xml([{"start": 0.0, "end": 2.0, "lines": ["Hello."]}], language="en").replace(
        'style="bodyStyle"', 'style="defaultStyle"'
    )
    (mini / "captions" / "captions.en.ttml").write_text(bad_en, encoding="utf-8")
    rep_bad_en = qc_local.check_captions_readability(mini)
    assert rep_bad_en["ok"] is False and "captions.en.ttml" in rep_bad_en["files_checked"]
    assert any("captions.en.ttml" in v and "TTML_BODY_STYLE" in v for v in rep_bad_en["violations"])


def test_x264_bitstream_parity_flags_match_hevc_sdr_profile(tmp_path: Path):
    """_build_x264_video_args emits chromaloc=0, aud=1, nal-hrd=vbr, fullrange=off, and facebook-1080p60 is H.264-only.
    """
    from pipeline import common as pcommon

    fb_spec = audio_master.get_export_profile("facebook-1080p60")
    fb_canon = pcommon.CANONICAL_EXPORT_PROFILES["facebook-1080p60"]
    assert fb_canon["accepted_secondary_codecs"] == ()
    assert "hevc" not in fb_canon["accepted_pre_upload_codecs"]
    assert "h264" in fb_canon["accepted_pre_upload_codecs"]
    assert audio_master.OPTIMAL_MASTERING_STACK["facebook_1080p60"]["accepted_secondary_codecs"] == ()
    for args in (
        audio_master._build_x264_video_args(preset="veryfast", gop_frames=120, spec=fb_spec),
        audio_master._build_x264_video_args(preset="veryfast", gop_frames=120, spec=None),
    ):
        x264_params = args[args.index("-x264-params") + 1]
        for flag in ("chromaloc=0", "aud=1", "nal-hrd=vbr", "fullrange=off"):
            assert flag in x264_params, f"Missing {flag!r} in {x264_params!r}"
        assert "range=tv" not in x264_params
        bsf = args[args.index("-bsf:v") + 1]
        assert "chroma_sample_loc_type=0" in bsf
    pass1 = audio_master._build_x264_video_args(
        preset="veryfast", gop_frames=120, spec=fb_spec, pass_num=1, passlogfile=tmp_path / "p1"
    )
    assert "-bsf:v" not in pass1 and "nal-hrd=vbr" in pass1[pass1.index("-x264-params") + 1]


def test_release_packaging_discovery_and_repeated_video_cli_validation(tmp_path: Path, write_files):
    """Canonical 16:9 master auto-discovery order, Shorts exclusion, and repeated --video CLI validation."""
    ep_slug = "ep_pkg_disc"
    write_files(
        {
            f"videos/{ep_slug}/{ep_slug}_{sfx}.mp4": b"stub"
            for sfx in ("youtube_8k60", "facebook_1080p60", "master", "shorts_9x16")
        }
    )
    ep_dir = tmp_path / "videos" / ep_slug
    yt_master, fb_master = ep_dir / f"{ep_slug}_youtube_8k60.mp4", ep_dir / f"{ep_slug}_facebook_1080p60.mp4"
    discovered_names = [
        p.name
        for p in build_video.discover_default_package_files(
            repo_root=tmp_path, episode=ep_slug, extra_files=[yt_master, fb_master]
        )
    ]
    assert discovered_names[:3] == [
        f"{ep_slug}_youtube_8k60.mp4",
        f"{ep_slug}_facebook_1080p60.mp4",
        f"{ep_slug}_master.mp4",
    ]
    assert (
        discovered_names.count(yt_master.name) == 1
        and discovered_names.count(fb_master.name) == 1
        and f"{ep_slug}_shorts_9x16.mp4" not in discovered_names
    )
    parser = build_video._build_cli_parser()
    base_ctx = {
        "ep_build_dir": tmp_path / "build",
        "ep_dist_dir": ep_dir,
        "ep_stem": ep_slug,
        "produced_video": None,
        "produced_has_audio": False,
        "temp_intermediates": [],
    }
    for stage_argv, handler in (
        (["--frame", "0", "--video", str(yt_master), "--video", str(fb_master)], build_video._handle_frame_stage),
        (
            [
                "--finalize",
                "--video",
                str(yt_master),
                "--video",
                str(fb_master),
                "--voice",
                str(tmp_path / "v.wav"),
                "--out",
                str(tmp_path / "o.mp4"),
            ],
            build_video._handle_finalize_and_stems,
        ),
        (
            ["--profile", "youtube-8k60", "--video", str(yt_master), "--video", str(fb_master)],
            build_video._handle_profile_export,
        ),
    ):
        with pytest.raises(SystemExit) as exc_info:
            handler(parser.parse_args(stage_argv), parser, dict(base_ctx))
        assert exc_info.value.code == 2
    pkg_parsed = parser.parse_args(
        ["--package", "--video", str(yt_master), "--video", str(fb_master), "--allow-missing-masters"]
    )
    assert pkg_parsed.video == [str(yt_master), str(fb_master)] and pkg_parsed.allow_missing_masters is True


@pytest.mark.parametrize(("allow_missing", "expect_ok"), [(True, True), (False, False)])
def test_release_packaging_e2e_allow_and_fail_closed(
    tmp_path: Path, capfd, monkeypatch, allow_missing, expect_ok
):
    """Real build_video.main(--package) allow-missing & fail-closed checks without mutating tracked files."""
    tracked_outputs = (
        EPISODE_DIR / "localization_manifest.json",
        CAPTIONS_DIR / "captions.en.srt",
        CAPTIONS_DIR / "captions.en.vtt",
        CAPTIONS_DIR / "captions.en.ttml",
    )
    before_stats = {p: (p.stat().st_mtime_ns, p.stat().st_mode & 0o777) for p in tracked_outputs if p.is_file()}
    orig_loc = build_video.run_localization_and_publish
    monkeypatch.setattr(
        build_video,
        "run_localization_and_publish",
        lambda **kw: orig_loc(**{**kw, "export_en_captions": False}),
    )
    out_dir = tmp_path / ("pkg_allow_e2e" if allow_missing else "pkg_fail_e2e")
    argv = ["--package", "--episode", "iraq-digital-govt", "--out", str(out_dir)]
    if allow_missing:
        argv.append("--allow-missing-masters")
    rc = 0
    try:
        ret = build_video.main(argv)
        if isinstance(ret, int):
            rc = ret
    except SystemExit as exc:
        rc = int(exc.code) if isinstance(exc.code, int) else (1 if exc.code else 0)
    except subprocess.CalledProcessError as exc:
        rc = exc.returncode or 1
    captured = capfd.readouterr()
    if expect_ok:
        assert rc == 0, f"STDOUT:\n{captured.out}\nSTDERR:\n{captured.err}"
        assert (out_dir / "manifest.json").is_file() and (out_dir / "checksums.sha256").is_file()
        m = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
        assert m["files"] and m["chapters"]
    else:
        assert (
            rc != 0
            and "--allow-missing-masters" in (captured.out + captured.err)
            and not (out_dir / "manifest.json").exists()
        )
    for p, prev in before_stats.items():
        assert (p.stat().st_mtime_ns, p.stat().st_mode & 0o777) == prev, f"Tracked file mutated: {p}"


def test_atomic_write_text_preserves_0644_permissions(tmp_path: Path):
    """atomic_write_text writes mode 0o644 matching atomic_write_bytes (not NamedTemporaryFile 0o600)."""
    txt_p = build_video.atomic_write_text(tmp_path / "manifest.json", '{"ok": true}\n')
    bin_p = tmp_path / "blob.bin"
    build_video.atomic_write_bytes(bin_p, b"ok")
    assert (txt_p.stat().st_mode & 0o777) == 0o644
    assert (bin_p.stat().st_mode & 0o777) == 0o644


def test_release_packaging_multi_video_bundling_and_makefile_parity(tmp_path: Path):
    """Real repeated --video bundling into package_delivery.py and Makefile package target parity."""
    if shutil.which("ffmpeg") and shutil.which("ffprobe"):
        v1, v2 = tmp_path / "custom_yt.mp4", tmp_path / "custom_fb.mp4"
        for vp in (v1, v2):
            subprocess.run(
                [
                    "ffmpeg",
                    "-hide_banner",
                    "-v",
                    "error",
                    "-y",
                    "-f",
                    "lavfi",
                    "-i",
                    "color=c=black:s=320x180:r=30:d=5",
                    "-f",
                    "lavfi",
                    "-i",
                    "anullsrc=r=48000:cl=stereo",
                    "-t",
                    "5",
                    "-c:v",
                    "libx264",
                    "-pix_fmt",
                    "yuv420p",
                    "-c:a",
                    "aac",
                    "-b:a",
                    "128k",
                    str(vp),
                ],
                check=True,
                timeout=30,
            )
        ep_real = episode.scaffold_project("ep_real_pkg", title="حلقة اختبار حزمة", in_videos=True, repo_root=tmp_path)
        pkg_multi_out = tmp_path / "pkg_multi_e2e"
        build_video.run_delivery_packaging(
            pkg_multi_out,
            run_localization=False,
            verify_master_video=[v1, v2],
            repo_root=tmp_path,
            episode=ep_real.name,
        )
        bundled_names = {
            entry["name"]
            for entry in json.loads((pkg_multi_out / "manifest.json").read_text(encoding="utf-8"))["files"]
        }
        assert {"custom_yt.mp4", "custom_fb.mp4"} <= bundled_names
    if shutil.which("make"):
        mk_dry = subprocess.run(
            ["make", "-n", "package", "ALLOW_MISSING_MASTERS=1", "VIDEO=a.mp4", "VIDEOS=b.mp4 c.mp4"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=True,
        )
        assert all(
            tok in mk_dry.stdout
            for tok in ("--video a.mp4", "--video b.mp4", "--video c.mp4", "--allow-missing-masters")
        )
        mk_help = subprocess.run(["make", "help"], cwd=str(REPO_ROOT), capture_output=True, text=True, check=True)
        assert "ALLOW_MISSING_MASTERS=1" in mk_help.stdout and "VIDEOS=" in mk_help.stdout


def _setup_large_icons_tree(tmp_path: Path) -> tuple[Path, Path, Path, Path, Path]:
    root = tmp_path / "repo"
    icons_dir = root / "assets" / "icons"
    sub_dir = icons_dir / "brands"
    ep_dir = root / "videos" / "ep_test"
    chapters_dir = ep_dir / "chapters"
    chapters_dir.mkdir(parents=True)
    sub_dir.mkdir(parents=True)
    for idx in range(build_video._LARGE_ICONS_THRESHOLD + 8):
        (icons_dir / f"ic_{idx}.svg").write_text(f"<svg id='v0_{idx}'/>", encoding="utf-8")
    (sub_dir / "brand_ref.svg").write_text("<svg id='brand_v0'/>", encoding="utf-8")
    (chapters_dir / "ch01.py").write_text('ICON_A = "ic_0"\nICON_B = "brands/brand_ref.svg"\n', encoding="utf-8")
    return root, icons_dir, sub_dir, ep_dir, chapters_dir


def test_icons_assets_digest_sentinel_mtime_invariance_and_invalidation(tmp_path: Path):
    """_icons_assets_digest preserves missing sentinel, ignores dir mtimes, and detects edit/add/delete."""
    import hashlib

    missing_root = tmp_path / "missing_repo"
    missing_ep = missing_root / "videos" / "ep_test"
    missing_ep.mkdir(parents=True)
    expected_missing = hashlib.sha256(b"icons:missing").digest()
    assert (
        build_video._icons_assets_digest(missing_root)
        == build_video._icons_assets_digest(missing_root, episode_dir=missing_ep)
        == expected_missing
    )
    root, icons_dir, sub_dir, ep_dir, chapters_dir = _setup_large_icons_tree(tmp_path)
    scoped_0, unscoped_0 = (
        build_video._icons_assets_digest(root, episode_dir=ep_dir),
        build_video._icons_assets_digest(root, episode_dir=None),
    )
    shared_s0, shared_u0 = (
        build_video._shared_visual_assets_digest(root, episode_dir=ep_dir),
        build_video._shared_visual_assets_digest(root, episode_dir=None),
    )
    os.utime(icons_dir, (1_700_000_123, 1_700_000_123))
    os.utime(sub_dir, (1_700_000_130, 1_700_000_130))
    assert (
        build_video._icons_assets_digest(root, episode_dir=ep_dir),
        build_video._icons_assets_digest(root, episode_dir=None),
    ) == (scoped_0, unscoped_0)
    assert (
        build_video._shared_visual_assets_digest(root, episode_dir=ep_dir),
        build_video._shared_visual_assets_digest(root, episode_dir=None),
    ) == (shared_s0, shared_u0)
    dir_st = icons_dir.stat()
    for name, body in (("ic_0.svg", "<svg id='v1_0_edited_in_place'/>"), ("ic_5.svg", "<svg id='v1_5_edited'/>")):
        p = icons_dir / name
        st = p.stat()
        p.write_text(body, encoding="utf-8")
        os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000))
        os.utime(icons_dir, ns=(dir_st.st_atime_ns, dir_st.st_mtime_ns))
        if name == "ic_0.svg":
            scoped_1, unscoped_1 = (
                build_video._icons_assets_digest(root, episode_dir=ep_dir),
                build_video._icons_assets_digest(root, episode_dir=None),
            )
            assert scoped_1 != scoped_0 and unscoped_1 != unscoped_0
        else:
            unscoped_2 = build_video._icons_assets_digest(root, episode_dir=None)
            assert unscoped_2 != unscoped_1 and build_video._icons_assets_digest(root, episode_dir=ep_dir) == scoped_1
    added_icon = icons_dir / "ic_added.svg"
    added_icon.write_text("<svg id='added'/>", encoding="utf-8")
    unscoped_3 = build_video._icons_assets_digest(root, episode_dir=None)
    assert unscoped_3 != unscoped_2
    (chapters_dir / "ch01.py").write_text(
        'ICON_A = "ic_0"\nICON_B = "brands/brand_ref.svg"\nICON_C = "ic_added"\n', encoding="utf-8"
    )
    scoped_2 = build_video._icons_assets_digest(root, episode_dir=ep_dir)
    assert scoped_2 != scoped_1
    added_icon.unlink()
    scoped_3, unscoped_4 = (
        build_video._icons_assets_digest(root, episode_dir=ep_dir),
        build_video._icons_assets_digest(root, episode_dir=None),
    )
    assert scoped_3 != scoped_2 and unscoped_4 != unscoped_3 and scoped_3 == scoped_1


def _assert_per_input_whitelist(cmd: list[object], *, label: str, allow_lavfi: bool = False) -> None:
    tokens = [str(tok) for tok in cmd]
    input_indices = [idx for idx, tok in enumerate(tokens) if tok == "-i"]
    assert input_indices, f"{label}: expected at least one -i input in {tokens}"
    prev = 0
    for i_pos in input_indices:
        segment = tokens[prev:i_pos]
        is_lavfi = any(segment[j] == "-f" and segment[j + 1] == "lavfi" for j in range(len(segment) - 1))
        has_wl = any(
            segment[j] == "-protocol_whitelist" and segment[j + 1] == "file,pipe" for j in range(len(segment) - 1)
        )
        if is_lavfi:
            assert allow_lavfi, f"{label}: unexpected lavfi input in {tokens}"
            assert not has_wl, f"{label}: lavfi input must not have file,pipe whitelist: {segment}"
        else:
            assert has_wl, (
                f"{label}: missing -protocol_whitelist file,pipe before -i {tokens[i_pos + 1]} (segment={segment})"
            )
        prev = i_pos + 2


def test_ffmpeg_per_input_protocol_whitelist_common_lap_and_delivery(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Verify local -i inputs across common, localization_and_publish, and package_delivery have -protocol_whitelist
    file,pipe.
    """
    from pipeline import common, package_delivery

    assert common.FFMPEG_LOCAL_PROTOCOL_WHITELIST == audio_master.FFMPEG_LOCAL_PROTOCOL_WHITELIST == "file,pipe"
    assert "FFMPEG_LOCAL_PROTOCOL_WHITELIST" in common.__all__
    media_mp4 = tmp_path / "sample.mp4"
    media_mp4.write_bytes(b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom")
    common_cmds: list[list[object]] = []

    def _fake_common(cmd, **_kw):
        common_cmds.append(list(cmd))
        return subprocess.CompletedProcess(
            cmd, 0, stdout='{"streams": [], "format": {}}' if "json" in cmd else "48000", stderr=""
        )

    assert common.ffprobe_field(media_mp4, "stream=sample_rate", runner=_fake_common) == "48000"
    assert common.ffprobe_json(media_mp4, show_format=True, runner=_fake_common) == {"streams": [], "format": {}}
    assert len(common_cmds) == 2
    for idx, cmd in enumerate(common_cmds):
        _assert_per_input_whitelist(cmd, label=f"common[{idx}]")
    lap_cmds: list[list[object]] = []
    monkeypatch.setattr(
        lap,
        "run_subprocess",
        lambda cmd, **kw: (
            lap_cmds.append(list(cmd)) or subprocess.CompletedProcess(cmd, 1, stdout="", stderr="mocked stop")
        ),
    )
    lap.verify_master_export(media_mp4)
    assert len(lap_cmds) == 1
    _assert_per_input_whitelist(lap_cmds[0], label="localization_and_publish.verify_master_export")
    pkg_cmds, scan_calls = [], {"n": 0}

    def _fake_pkg_run(cmd, **_kw):
        pkg_cmds.append(list(cmd))
        cmd_s = [str(c) for c in cmd]
        if "ffprobe" in Path(cmd_s[0]).name:
            return subprocess.CompletedProcess(
                cmd,
                0,
                stdout=(
                    '{"streams":[{"index":0,"codec_name":"h264","codec_type":"video",'
                    '"tags":{"language":"ara"}}],"format":{"duration":"5.0"}}'
                ),
                stderr="",
            )
        if "-movflags" in cmd_s:
            Path(cmd_s[-1]).write_bytes(b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom")
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    monkeypatch.setattr(package_delivery.shutil, "which", lambda name: f"/usr/bin/{name}")
    monkeypatch.setattr(
        package_delivery,
        "inspect_c2pa_jumbf",
        lambda _p: (
            scan_calls.__setitem__("n", scan_calls["n"] + 1),
            {"has_c2pa": scan_calls["n"] == 1, "markers": ["c2pa"] if scan_calls["n"] == 1 else []},
        )[1],
    )
    monkeypatch.setattr(package_delivery, "run_subprocess", _fake_pkg_run)
    assert (
        package_delivery._strip_c2pa_mp4(media_mp4, tmp_path / "stripped.mp4", timeout=30) is True
        and len(pkg_cmds) == 3
    )
    assert (package_delivery.media_facts(media_mp4) or {}).get("duration") == "5.0" and len(pkg_cmds) == 4
    for idx, sub_cmd in enumerate(pkg_cmds):
        _assert_per_input_whitelist(sub_cmd, label=f"package_delivery[{idx}]")


def test_ffmpeg_per_input_protocol_whitelist_audio_master_call_sites(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Verify local -i inputs across audio_master SFX/mix builders have -protocol_whitelist file,pipe."""
    from collections import OrderedDict

    voice_wav, sfx1_wav, sfx2_wav, music_wav, out_wav = (
        tmp_path / f"{n}.wav" for n in ("voice", "sfx1", "sfx2", "music", "out")
    )
    for p in (voice_wav, sfx1_wav, sfx2_wav, music_wav):
        p.write_bytes(b"RIFF\x24\x00\x00\x00WAVE")
    dedup_cmd: list[str] = ["ffmpeg", "-y"]
    audio_master._am_append_deduped_sfx(
        dedup_cmd,
        [],
        [],
        OrderedDict([(str(sfx1_wav), [(500, -24.0)]), (str(sfx2_wav), [(1200, -22.0)])]),
        "aresample=48000",
    )
    _assert_per_input_whitelist(dedup_cmd, label="audio_master._am_append_deduped_sfx")
    stem_cmds: list[list[object]] = []
    monkeypatch.setattr(
        audio_master,
        "run_subprocess",
        lambda cmd, **kw: stem_cmds.append(list(cmd)) or subprocess.CompletedProcess(cmd, 0, stdout="", stderr=""),
    )
    audio_master._render_sfx_bus_stem(
        [{"file": str(sfx1_wav), "t": 0.5, "gain_db": -24.0}], out_wav, duration=4.0, timeout=30, use_soxr=False
    )
    assert len(stem_cmds) == 1
    _assert_per_input_whitelist(stem_cmds[0], label="audio_master._render_sfx_bus_stem", allow_lavfi=True)
    sfx_list = [
        {"file": str(sfx1_wav), "t": 1.0, "gain_db": -24.0},
        {"file": str(sfx2_wav), "t": 3.0, "gain_db": -22.0},
    ]
    for label, cmd in (
        (
            "build_dynamic_ducked_mix_cmd",
            audio_master.build_dynamic_ducked_mix_cmd(
                voice_wav,
                out_wav,
                duration=10.0,
                music_path=music_wav,
                sounds=sfx_list,
                base_dir=tmp_path,
                use_soxr=False,
            ),
        ),
        (
            "build_mix_cmd",
            audio_master.build_mix_cmd(
                voice_wav, sfx_list, music_wav, -24.0, 10.0, out_wav, base_dir=tmp_path, use_soxr=False
            ),
        ),
    ):
        assert cmd.count("-i") == 4
        _assert_per_input_whitelist(cmd, label=f"audio_master.{label}")


def test_png_cicp_srgb_fallback_and_no_dual_iccp_srgb(make_png_bytes):
    """inject_png_cicp_bytes injects cICP + 13-byte sRGB fallback and strips iCCP to forbid dual iCCP/sRGB."""
    import zlib
    from pipeline import common as pcommon

    base_png = make_png_bytes()
    iccp_data = b"fake\x00\x00" + zlib.compress(b"profile")
    iccp_chunk = (
        struct.pack(">I", len(iccp_data))
        + b"iCCP"
        + iccp_data
        + struct.pack(">I", zlib.crc32(b"iCCP" + iccp_data) & 0xFFFFFFFF)
    )
    ihdr_end = 8 + 12 + struct.unpack(">I", base_png[8:12])[0]
    with_iccp = base_png[:ihdr_end] + iccp_chunk + base_png[ihdr_end:]
    out = pcommon.inject_png_cicp_bytes(with_iccp)
    pos, chunks = 8, []
    while pos + 12 <= len(out):
        ln = struct.unpack(">I", out[pos : pos + 4])[0]
        ct = out[pos + 4 : pos + 8]
        chunks.append((ct, ln))
        pos += 12 + ln
    types = [c[0] for c in chunks]
    assert b"cICP" in types and b"sRGB" in types and b"iCCP" not in types
    assert (b"sRGB", 1) in chunks


def test_captions_17_cps_default_and_shot_cut_alignment():
    """captions.py defaults to 17.0 CPS and splits/clamps cues at interior shot_cuts."""
    import inspect
    from pipeline import captions as cap_mod

    assert inspect.signature(cap_mod.build_cues).parameters["max_cps"].default == 17.0
    assert inspect.signature(cap_mod.validate).parameters["max_cps"].default == 17.0
    assert inspect.signature(cap_mod.validate_file).parameters["max_cps"].default == 17.0
    words = [
        {"word": "الكلمة", "start": 0.0, "end": 0.8},
        {"word": "الأولى", "start": 0.9, "end": 1.8},
        {"word": "الثانية", "start": 2.2, "end": 3.0},
        {"word": "الثالثة", "start": 3.1, "end": 4.0},
    ]
    cues = cap_mod.build_cues(words, shot_cuts=[2.0])
    assert len(cues) >= 2
    for c in cues:
        assert not (c["start"] + 1e-3 < 2.0 < c["end"] - 1e-3), f"Cue crossed shot cut 2.0: {c}"


def test_verify_master_flash_parity_and_package_delivery_qc_status(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, make_bt709_mp4, make_ffprobe_payload, write_json
):
    """verify_master_export evaluates canonical flash_screen schema across pass, strobe, decode_error, and exception."""
    from pipeline import localization_and_publish as lap, package_delivery as pd_mod

    mp4 = tmp_path / "strobe.mp4"
    mp4.write_bytes(make_bt709_mp4(b"avc1"))
    probe_json = json.dumps(
        make_ffprobe_payload(1920, 1080, 42, 9700000, hevc=False, duration="2.0", format_bitrate_bps=10000000)
    )
    monkeypatch.setattr(
        lap, "run_subprocess", lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, stdout=probe_json, stderr="")
    )
    monkeypatch.setattr(
        lap,
        "_collect_master_loudness_info",
        lambda *_a, **_kw: (
            {
                "lufs": -14.0,
                "true_peak": -1.5,
                "lra": 4.0,
                "short_term_max_lufs": -11.0,
                "momentary_max_lufs": -9.0,
                "lra_applicable": True,
            },
            -14.0,
            -1.5,
            4.0,
            -11.0,
            -9.0,
            True,
        ),
    )
    monkeypatch.setattr(
        lap._qc_core,
        "probe_keyframes",
        lambda *_a, **_kw: {"total_frames": 120, "keyframe_indices": [0, 60], "max_gop_frames": 60},
    )
    monkeypatch.setattr(
        lap._qc_core,
        "inspect_mp4",
        lambda *_a, **_kw: {
            "fast_start": True,
            "edit_list": False,
            "colr_bt709_limited": True,
            "track_languages": ["ara", "ara"],
            "has_leaked_metadata": False,
            "meta_atoms": [],
        },
    )
    for flash_fn, exp_ok, check_fn in (
        (
            lambda *_a, **_kw: {
                "pass": True,
                "frames_analyzed": 60,
                "max_transitions_in_1s": 0,
                "limit": 6,
                "at": 0.0,
                "general_flash": {"max_transitions_in_1s": 0},
                "red_flash": {"max_transitions_in_1s": 0},
            },
            True,
            lambda r: r["checks"]["flash_safety"]["ok"] is True,
        ),
        (
            lambda *_a, **_kw: {
                "pass": False,
                "frames_analyzed": 60,
                "max_transitions_in_1s": 10,
                "limit": 6,
                "at": 1.25,
                "general_flash": {"max_transitions_in_1s": 10},
                "red_flash": {"max_transitions_in_1s": 2},
            },
            False,
            lambda r: any("10/6 opposing transitions" in e and "general_flash=10" in e for e in r["errors"]),
        ),
        (
            lambda *_a, **_kw: {"pass": True, "frames_analyzed": 0, "decode_error": "truncated stream"},
            False,
            lambda r: any("decode failure" in e and "truncated stream" in e for e in r["errors"]),
        ),
        (
            lambda *_a, **_kw: (_ for _ in ()).throw(RuntimeError("ffmpeg crashed")),
            False,
            lambda r: (
                r["checks"]["flash_safety"]["frames_analyzed"] == 0
                and "ffmpeg crashed" in str(r["checks"]["flash_safety"].get("decode_error"))
            ),
        ),
    ):
        monkeypatch.setattr(lap._qc_core, "flash_screen", flash_fn)
        rep = lap.verify_master_export(mp4, profile="facebook-1080p60", check_flash=True)
        assert rep["passed"] is exp_ok and rep["checks"]["flash_safety"]["ok"] is exp_ok and check_fn(rep)
    qc_file, asset, out_dir = (
        write_json(tmp_path / "export_qc.json", {"ok": True, "violations": []}),
        tmp_path / "clip.png",
        tmp_path / "pkg_out",
    )
    asset.write_bytes(b"\x89PNG\r\n\x1a\n")
    pd_mod.main(["--out", str(out_dir), "--files", str(asset), "--qc", str(qc_file), "--allow-missing-masters"])
    manifest = json.loads((out_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["qc_status"] == "PASS" and manifest["qc_findings"] == []


def test_captions_shot_cuts_post_snap_guards_and_cli_cases_a_to_d(tmp_path: Path, monkeypatch, repo_ast_cache):
    """Cases A-D: post-snap guard preserves min_dur/max_cps/gap, validate flags crossings, CLI & extractor work."""
    from pipeline import build_video as bv, captions as cap_mod, qc_local

    doc = cap_mod.__doc__ or ""
    assert "17.0" in doc and "--max-cps 20" not in doc and "<= 20 characters" not in doc
    # Case A: Single cue straddling a tight cut (clamping would shrink to 0.30s -> must refuse unsafe clamp)
    words_a = [
        {"word": "الكلمة", "start": 0.0, "end": 0.2},
        {"word": "الاولى", "start": 0.25, "end": 0.5},
        {"word": "الثانية", "start": 0.55, "end": 0.9},
    ]
    cues_a = cap_mod.build_cues(words_a, shot_cuts=[0.30])
    assert not cap_mod.validate(cues_a, shot_cuts=None), f"Case A broke readability: {cues_a}"
    # Case B: Dense phrase near a cut (must never exceed 17.0 CPS or drop below 0.833s)
    words_b = [
        {"word": "منصة", "start": 0.0, "end": 0.2},
        {"word": "الخدمات", "start": 0.22, "end": 0.42},
        {"word": "الرقمية", "start": 0.44, "end": 0.64},
        {"word": "الموحدة", "start": 0.66, "end": 0.95},
    ]
    cues_b = cap_mod.build_cues(words_b, shot_cuts=[0.45])
    assert not cap_mod.validate(cues_b, shot_cuts=None), f"Case B broke readability: {cues_b}"
    # Case C: Consecutive cues packed around a cut (post-snap + gap push must stay valid)
    words_c = [
        {"word": "أولا", "start": 0.0, "end": 0.3},
        {"word": "ثانيا", "start": 0.35, "end": 0.7},
        {"word": "ثالثا", "start": 0.85, "end": 1.2},
        {"word": "رابعا", "start": 1.25, "end": 1.8},
    ]
    cues_c = cap_mod.build_cues(words_c, shot_cuts=[0.75])
    assert not cap_mod.validate(cues_c, shot_cuts=None), f"Case C broke readability: {cues_c}"
    # Case D: validate, validate_file, and check_captions_readability flag a cue crossing a shot cut
    crossing = [{"start": 0.0, "end": 2.5, "lines": [cap_mod.apply_rtl_marks("نص يعبر القطع البصري")]}]
    probs_d = cap_mod.validate(crossing, shot_cuts=[1.0])
    assert any("crosses shot cut at 1.000s" in m for _, m in probs_d), probs_d
    cap_dir = tmp_path / "captions"
    cap_dir.mkdir()
    srt_p = cap_dir / "captions.ar.srt"
    cap_mod.write_srt(crossing, srt_p)
    _, f_probs = cap_mod.validate_file(srt_p, shot_cuts=[1.0])
    assert any("crosses shot cut at 1.000s" in m for _, m in f_probs)
    read_rep = qc_local.check_captions_readability(tmp_path, shot_cuts=[1.0])
    assert read_rep["ok"] is False and any("crosses shot cut at 1.000s" in v for v in read_rep["violations"])
    # CLI --shot-cuts and deterministic episode shot-cut extraction
    cuts_json = tmp_path / "cuts.json"
    cuts_json.write_text(json.dumps([1.0]), encoding="utf-8")
    assert cap_mod.parse_shot_cuts_arg(cuts_json) == [1.0]
    assert cap_mod.parse_shot_cuts_arg("1.5, 4.2") == [1.5, 4.2]
    ep_cuts = bv.extract_episode_shot_cuts("iraq-digital-govt")
    assert len(ep_cuts) >= 50 and ep_cuts == sorted(set(ep_cuts)) and ep_cuts[0] > 0.0
    assert 1750.0 <= ep_cuts[-1] <= 1763.5
    # CLI --episode auto-loads episode shot cuts when --shot-cuts is omitted, honors explicit --shot-cuts first,
    # and treats empty shot-cut lists as None
    ok_srt = tmp_path / "ok.ar.srt"
    cap_mod.write_srt(
        [{"start": 0.0, "end": 2.5, "lines": [cap_mod.apply_rtl_marks("نص قصير صالح")]}],
        ok_srt,
    )
    ar_live_srt = str(EPISODE_DIR / "captions" / "captions.ar.srt")
    with pytest.raises(SystemExit) as exc_live:
        cap_mod.main(["--validate", ar_live_srt, "--max-cps", "17", "--episode", "iraq-digital-govt"])
    assert exc_live.value.code == 0
    monkeypatch.setattr("pipeline.shot_discovery.extract_episode_shot_cuts", lambda *_a, **_k: [])
    for cli_args, exp_code in (
        (["--validate", str(ok_srt), "--max-cps", "17", "--episode", "empty-ep"], 0),
        (["--validate", str(srt_p), "--max-cps", "17", "--shot-cuts", "1.0", "--episode", "empty-ep"], 1),
    ):
        with pytest.raises(SystemExit) as exc_info:
            cap_mod.main(cli_args)
        assert exc_info.value.code == exp_code
    # Makefile validate-captions enforces <=17 CPS + --episode on all 6 tracks and includes refresh-stale-clips
    mk_text = repo_ast_cache.get_text(REPO_ROOT / "Makefile")
    assert "--max-cps 20" not in mk_text and "<=17 CPS" in mk_text and "ttml" in mk_text
    vc_block = mk_text.split("validate-captions:", 1)[1].split("\nsfx:", 1)[0]
    vc_lines = [ln.strip() for ln in vc_block.splitlines() if "pipeline/captions.py --validate" in ln]
    assert len(vc_lines) == 6
    assert all("--max-cps 17" in ln and "--episode $(EPISODE)" in ln for ln in vc_lines)
    assert "refresh-stale-clips:" in mk_text
    rsc_block = mk_text.split("refresh-stale-clips:", 1)[1].split("\ndraft:", 1)[0]
    assert (
        "pipeline.qc_local --audit-clips" in rsc_block
        and "pipeline/build_video.py --export-clips" in rsc_block
        and "--shots" in rsc_block
    )


def test_publish_kit_synthetic_disclosure_end_screen_sources_and_starter_shot(tmp_path: Path, repo_ast_cache):
    """Verify synthetic disclosure, end-screen config, sources_tool checks/timestamp sync, boxless starter shot, and PR
    branch cleanup.
    """
    from pipeline import localization_and_publish as lap, sources_tool as st

    manifest = json.loads(repo_ast_cache.get_text(EPISODE_DIR / "localization_manifest.json"))
    assert manifest["containsSyntheticMedia"] is True
    assert "Gemini 3.8 Flash TTS" in manifest["synthetic_media_disclosure"]["rationale"]
    assert manifest["synthetic_media_disclosure"]["c2pa_policy"] == "forbid"
    assert manifest["youtube_end_screen"]["enabled"] is True
    assert st.is_generic_index_url("https://almaghza.com/law/iraq/") is True
    assert st.is_generic_index_url("https://example.com/blog/tag/iraq") is True
    assert st.is_generic_index_url("https://nooraisolutions.com/blog/iraq-ai-data-rules-2026/") is False
    eng = tmp_path / "engagement_kit.md"
    eng.write_text(
        (
            "- `00:00` **المقدمة:** نص (`https://youtu.be/<YOUTUBE_VIDEO_ID>?t=0`)\n"
            "- `02:00` **الأهداف:** نص (`https://youtu.be/<YOUTUBE_VIDEO_ID>?t=120`)\n"
        ),
        encoding="utf-8",
    )
    assert st.sync_engagement_shareable_timestamps(eng, (("00:00", "المقدمة"), ("02:15", "الأهداف"))) is True
    synced = eng.read_text(encoding="utf-8")
    assert "`02:15`" in synced and "?t=135`" in synced
    starter_code = episode._render_starter_shot_intro("demo-ep", "عنوان")
    assert "RoundedRectangle" not in starter_code and ".add_updater(" not in starter_code and "Rotate(" in starter_code
    wf_text = repo_ast_cache.get_text(REPO_ROOT / ".github" / "workflows" / "cache-cleanup.yml")
    assert "contents: write" in wf_text and "git/refs/heads/" in wf_text and "head.ref != 'main'" in wf_text
    assert "pytest" not in wf_text
    # Pre-loudnorm alignment/limiting is wired into _build_export_audio_filter when gain != 0
    af_chain, _ = audio_master._build_export_audio_filter(
        apply_loudnorm=True,
        lufs=-14.0,
        tp=-1.0,
        use_soxr=False,
        measured_loudnorm={
            "input_i": -14.0,
            "input_tp": -3.0,
            "input_lra": 5.0,
            "input_thresh": -24.0,
            "target_offset": 0.0,
        },
        loudnorm_pad_duration_s=None,
        audio_duration=5.0,
        video_duration=5.0,
        pre_loudnorm_gain_db=10.5,
    )
    assert "volume=10.50dB" in af_chain and audio_master.PREMIX_SAFETY_LIMITER_FILTER in af_chain
    assert lap.validate_kit()["passed"] is True


def test_shot_cut_qc_fails_srt_vtt_ttml_and_bilingual_split_preserves_parity(tmp_path: Path):
    """Synthetic shot-cut crossings fail SRT/WebVTT/TTML 1.0 QC and joint bilingual splitting resolves crossings
    cleanly.
    """
    from pipeline import captions as cap_mod, localization_and_publish as lap, qc_local

    ar_lines = [
        cap_mod.apply_rtl_marks("وزارة الاقتصاد الرقمي تعلن إطلاق منصة"),
        cap_mod.apply_rtl_marks("عراق باس لتوحيد المعاملات الحكومية."),
    ]
    en_lines = ["The Digital Economy Ministry announces", "Iraq Pass to unify state transactions."]
    ar_cue = [cap_mod.SubtitleCue(1, "00:00:00,000", "00:00:05,000", "\n".join(ar_lines))]
    en_cue = [cap_mod.SubtitleCue(1, "00:00:00,000", "00:00:05,000", "\n".join(en_lines))]
    # 1) Verify synthetic crossing at 2.500s fails check_captions_readability for SRT, WebVTT, and TTML 1.0
    # independently
    for fmt, writer in (
        ("captions.ar.srt", lambda p: p.write_text(cap_mod.format_srt(ar_cue), encoding="utf-8")),
        ("captions.en.srt", lambda p: p.write_text(cap_mod.format_srt(en_cue), encoding="utf-8")),
        ("captions.ar.vtt", lambda p: p.write_text(cap_mod.format_vtt(ar_cue, language="ar"), encoding="utf-8")),
        ("captions.en.vtt", lambda p: p.write_text(cap_mod.format_vtt(en_cue, language="en"), encoding="utf-8")),
        (
            "captions.ar.ttml",
            lambda p: cap_mod.write_ttml(
                [{"start": 0.0, "end": 5.0, "lines": ar_lines}], p, language="ar", direction="rtl", apply_rtl=False
            ),
        ),
        (
            "captions.en.ttml",
            lambda p: cap_mod.write_ttml(
                [{"start": 0.0, "end": 5.0, "lines": en_lines}], p, language="en", direction="ltr", apply_rtl=False
            ),
        ),
    ):
        case_dir = tmp_path / fmt.replace(".", "_")
        cap_dir = case_dir / "captions"
        cap_dir.mkdir(parents=True)
        writer(cap_dir / fmt)
        rep = qc_local.check_captions_readability(case_dir, shot_cuts=[2.5])
        assert rep["ok"] is False and any("crosses shot cut" in v for v in rep["violations"]), f"{fmt}: {rep}"
        assert qc_local.check_captions_readability(case_dir, shot_cuts=[6.0])["ok"] is True
    # 2) Verify joint bilingual splitting resolves mid-cue shot cut with 1:1 parity, 0ms drift, and 0 crossings
    manifest = {
        "timeline_duration_s": 5.2,
        "gap_s": 0.1,
        "segments": [
            {
                "segment_id": "s01",
                "chapter": 1,
                "kind": "narration",
                "ar": "وزارة الاقتصاد الرقمي تعلن إطلاق منصة عراق باس لتوحيد المعاملات الحكومية.",
                "en": "The Digital Economy Ministry announces Iraq Pass to unify state transactions.",
            }
        ],
    }
    split_ar, split_en, _rows = lap.compile_bilingual_captions_from_segments(manifest, shot_cuts=[2.5])
    assert len(split_ar) == len(split_en) == 2
    assert lap.verify_caption_sync(split_ar, split_en)["ok"] is True
    assert lap.validate_en_captions(split_en, shot_cuts=[2.5]) == []


def test_scaffold_bg_photo_plate_and_accent_ring_trough_contrast(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Verify --bg-photo wires components.realmedia.bg offline and accent_ring trough passes WCAG 2.2 + APCA."""
    from components import realmedia
    from components.tokens import (
        APCA_LC_LARGE,
        C,
        WCAG_AA_LARGE,
        alpha_composite_hex,
        apca_contrast,
        contrast_ratio,
        ui_color,
    )

    real_dir = tmp_path / "assets" / "real" / "ch01"
    real_dir.mkdir(parents=True)
    plate_file = real_dir / "baghdad_plate.jpg"
    plate_file.write_bytes(b"\xff\xd8\xff\xd9")

    rc = episode.new_episode_main(
        [
            "new",
            "ep-plate-qc",
            "--title",
            "حلقة خلفية فوتوغرافية",
            "--bg-photo",
            "assets/real/ch01/baghdad_plate.jpg",
            "--repo-root",
            str(tmp_path),
        ]
    )
    assert rc == 0
    dest = tmp_path / "videos" / "ep-plate-qc"
    intro_path = dest / "chapters" / "shots01_intro.py"
    intro_src = intro_path.read_text(encoding="utf-8")
    assert "from components.realmedia import bg" in intro_src
    assert 'BG_PHOTO_ASSET = "ch01/baghdad_plate.jpg"' in intro_src
    assert "config.background_color = C.BG" not in intro_src
    assert "ui_color(C.ACCENT, C.BG)" in intro_src
    assert (
        json.loads((dest / "episode.json").read_text(encoding="utf-8"))["media_asset_bases"]["shots01_intro.py"]
        == "ch01"
    )

    tree = ast.parse(intro_src, filename=str(intro_path))
    consts = {
        node.targets[0].id: ast.literal_eval(node.value)
        for node in tree.body
        if isinstance(node, ast.Assign)
        and len(node.targets) == 1
        and isinstance(node.targets[0], ast.Name)
        and node.targets[0].id in {"BG_PHOTO_ASSET", "ACCENT_RING_BASE_OPACITY", "ACCENT_RING_PULSE_AMP"}
    }
    trough_alpha = float(consts["ACCENT_RING_BASE_OPACITY"]) - float(consts["ACCENT_RING_PULSE_AMP"])
    trough_hex = alpha_composite_hex(ui_color(C.ACCENT, C.BG), C.BG, trough_alpha)
    assert contrast_ratio(trough_hex, C.BG) >= WCAG_AA_LARGE
    assert abs(apca_contrast(trough_hex, C.BG)) >= APCA_LC_LARGE

    monkeypatch.setenv("MANIM_OFFLINE", "1")
    monkeypatch.setattr(realmedia, "REAL", tmp_path / "assets" / "real")
    assert realmedia._ensure_src_path(str(consts["BG_PHOTO_ASSET"])) == plate_file.resolve()

    with pytest.raises(ValueError, match="assets/real"):
        episode.scaffold_project("ep-bad-plate", bg_photo="../../etc/passwd", in_videos=True, repo_root=tmp_path)


# ---------------------------------------------------------------------------
# Local Pipeline-Build-Only Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def make_bt709_mp4(make_mp4_box):
    """Return a factory building minimal BT.709 nclx ISO-BMFF MP4 bytes with optional trailing boxes."""

    def _build(codec_tag: bytes = b"avc1", extra_boxes: bytes = b"") -> bytes:
        colr = make_mp4_box(b"colr", b"nclx" + struct.pack(">HHHB", 1, 1, 1, 0))
        stsd = make_mp4_box(
            b"stsd", struct.pack(">4sI", b"\x00\x00\x00\x00", 1) + make_mp4_box(codec_tag, b"\x00" * 78 + colr)
        )
        mdia = make_mp4_box(b"hdlr", b"\x00" * 8 + b"vide" + b"\x00" * 12) + make_mp4_box(
            b"minf", make_mp4_box(b"stbl", stsd)
        )
        moov = make_mp4_box(b"moov", make_mp4_box(b"trak", make_mp4_box(b"mdia", mdia)))
        return make_mp4_box(b"ftyp") + moov + make_mp4_box(b"mdat") + extra_boxes

    return _build


@pytest.fixture(scope="session")
def live_sources_lint_result() -> tuple[int, str]:
    """Session-scoped baseline `pipeline.sources_tool.cmd_lint` result on the live repository."""
    import argparse
    import pipeline.sources_tool as st

    args = argparse.Namespace(
        schema=str(st.DEFAULT_SCHEMA),
        catalog=str(st.DEFAULT_CATALOG),
        markdown=str(st.DEFAULT_MARKDOWN),
        metadata=str(EPISODE_DIR / "metadata_seo.md"),
        episode="iraq-digital-govt",
        srt=str(EPISODE_DIR / "captions" / "captions.ar.srt"),
        manifest=str(EPISODE_DIR / "localization_manifest.json"),
        log=None,
    )
    buf = io.StringIO()
    with redirect_stdout(buf), redirect_stderr(buf):
        rc = st.cmd_lint(args)
    return rc, buf.getvalue()


def test_auto_sync_chapters_live_srt_drift_deeplinks_and_min_chapters(tmp_path: Path, repo_ast_cache):
    """Auto-sync chapters in generate_captions, live SRT & deep-link drift gates, multi-episode lint, and <3 chapter
    rejection.
    """
    import argparse
    from pipeline import localization_and_publish as lap, sources_tool as st

    ep_srt = EPISODE_DIR / "captions" / "captions.ar.srt"
    live_ch = st.resolve_chapters_from_srt(ep_srt)
    meta_ch = [
        (c["timestamp"], c["title_ar"])
        for c in st.extract_chapters_from_metadata(repo_ast_cache.get_text(EPISODE_DIR / "metadata_seo.md"))
    ]
    assert tuple(meta_ch) == live_ch
    tmp_chapters_txt = tmp_path / "delivery" / "chapters.txt"
    tmp_chapters_txt.parent.mkdir(parents=True, exist_ok=True)
    tmp_meta = tmp_path / "meta_sync.md"
    tmp_meta.write_text(repo_ast_cache.get_text(EPISODE_DIR / "metadata_seo.md"), encoding="utf-8")
    st.sync_chapters_to_files(meta_path=tmp_meta, srt_path=ep_srt, chapters_txt_path=tmp_chapters_txt, chapters=live_ch)
    assert tmp_chapters_txt.read_text(encoding="utf-8") == st.render_chapters_txt(live_ch)
    # 1) Live SRT 1s drift & engagement_kit deep-link drift both fail closed
    d_dir = tmp_path / "drift_ep"
    d_dir.mkdir()
    d_meta = d_dir / "metadata_seo.md"
    d_meta.write_text("الفصول الزمنية (Chapters)\n00:00 المقدمة\n00:10 الأهداف\n00:20 الخلاصة\n", encoding="utf-8")
    d_srt = d_dir / "captions.ar.srt"
    d_srt.write_text(
        "1\n00:00:00,000 --> 00:00:05,000\nبداية المقدمة\n\n2\n00:00:11,000 --> 00:00:15,000\nهدف المشروع\n\n3\n"
        "00:00:20,000 --> 00:00:25,000\nالخلاصة النهائية\n",
        encoding="utf-8",
    )
    d_eng = d_dir / "engagement_kit.md"
    d_eng.write_text("- `00:10` **الأهداف:** نص (`https://youtu.be/<YOUTUBE_VIDEO_ID>?t=9`)\n", encoding="utf-8")
    anchors = ((1, "المقدمة", "Intro", "بداية"), (2, "الأهداف", "Goals", "هدف"), (3, "الخلاصة", "Summary", "الخلاصة"))
    errs = st.validate_chapter_sync(
        d_meta,
        srt_path=d_srt,
        expected_chapters=(("00:00", "المقدمة"), ("00:10", "الأهداف"), ("00:20", "الخلاصة")),
        chapter_anchors=anchors,
    )
    assert any("drifted vs live SRT" in e for e in errs) and any("shareable deep-link" in e for e in errs)
    # 2) Multi-episode _lint_metadata_and_chapters uses episode bundle rather than static CANONICAL_CHAPTERS
    m_dir = tmp_path / "videos" / "ep-multi"
    m_dir.mkdir(parents=True)
    (m_dir / "episode.json").write_text(
        json.dumps(
            {
                "slug": "ep-multi",
                "chapters": [
                    {"index": 1, "title_ar": "المقدمة", "title_en": "Intro"},
                    {"index": 2, "title_ar": "الأهداف", "title_en": "Goals"},
                    {"index": 3, "title_ar": "الخلاصة", "title_en": "Summary"},
                ],
            }
        ),
        encoding="utf-8",
    )
    (m_dir / "sources_config.json").write_text(
        json.dumps(
            {
                "canonical_chapters": ["00:00", "00:11", "00:20"],
                "chapter_cue_anchors": [[1, "بداية"], [2, "هدف"], [3, "الخلاصة"]],
            }
        ),
        encoding="utf-8",
    )
    m_meta = m_dir / "metadata_seo.md"
    m_meta.write_text(
        "## 1. عنوان\n`عنوان`\n## 3. وصف\nالفصول الزمنية (Chapters)\n00:00 المقدمة\n00:11 الأهداف\n00:20 الخلاصة\n"
        "المصادر الموثّقة\n- https://www.worldbank.org/en/programs/govtech/gtmi\n",
        encoding="utf-8",
    )
    lint_errs: list[str] = []
    st._lint_metadata_and_chapters(
        m_meta,
        {"sources": []},
        (),
        argparse.Namespace(episode="ep-multi", srt=str(d_srt), manifest=None),
        d_srt,
        m_dir / "missing.json",
        lint_errs,
    )
    assert not any("CANONICAL_CHAPTERS" in e or "drifted vs live SRT" in e for e in lint_errs)
    # 3) 1-chapter metadata fails _validate_kit_metadata_seo (< 3 entries)
    one_ch = tmp_path / "one_ch.md"
    one_ch.write_text("## 1. عنوان\n`عنوان`\n## 3. وصف\nالفصول الزمنية (Chapters)\n00:00 المقدمة\n", encoding="utf-8")
    assert any(
        "at least 3 entries (found 1)" in e for e in lap._validate_kit_metadata_seo(one_ch, canonical_title_ar="عنوان")
    )
    # 4) generate_captions cleanly skips anchor resync on standalone scratch dir
    scratch = tmp_path / "scratch_caps"
    ar_s, ar_v, count, _ = build_video.generate_captions(
        script_path=EPISODE_DIR / "script-round36.txt", out_dir=scratch, episode="iraq-digital-govt"
    )
    assert ar_s.is_file() and ar_v.is_file() and count >= 517


def test_end_screen_window_top_region_captions_and_cadence_gates(tmp_path: Path, repo_ast_cache):
    """End-screen window alignment (9s <= S124EndBridge cue-anchored at 1763.086s), top-region WebVTT/TTML cues
    with RTL isolates (closing prior cue ending 1763.002s in bottomRegion, closing bridge cues in topRegion),
    and manifest/cadence gates.
    """
    from pipeline import captions as cap_mod, localization_and_publish as lap

    cuts = build_video.extract_episode_shot_cuts("iraq-digital-govt")
    assert 1750.0 <= cuts[-1] <= 1763.5
    end_s = cap_mod.parse_subtitle_end_seconds(EPISODE_DIR / "captions" / "captions.ar.srt")
    assert end_s <= 1771.6 + 1e-3
    win_s = lap.compute_end_screen_window_seconds(cuts, end_s)
    assert 5 <= win_s <= 20
    manifest = repo_ast_cache.get_json(EPISODE_DIR / "localization_manifest.json")
    cadence = repo_ast_cache.get_json(EPISODE_DIR / "analytics_cadence.json")
    assert manifest["youtube_end_screen"]["window_seconds_before_end"] == win_s
    yt_chk = cadence["private_upload_8k60_checklist"]
    assert (
        yt_chk["youtube_end_screen"]["window_seconds_before_end"] == 9
        and yt_chk["synthetic_media_disclosure"]["containsSyntheticMedia"] is True
    )
    assert any(s.get("step_id") == "configure_youtube_end_screen" for s in yt_chk["required_steps"])
    # Committed VTT & TTML tracks keep prior cue (end=1756.319s) in bottomRegion and route closing cues to topRegion
    for vtt_name in ("captions.ar.vtt", "captions.en.vtt"):
        vtt_committed = repo_ast_cache.get_text(EPISODE_DIR / "captions" / vtt_name)
        assert "--> 00:29:16.319 line:90%,end" in vtt_committed
        assert "00:29:16.402 --> 00:29:23.352 line:10%,start" in vtt_committed
        assert "00:29:23.452 --> 00:29:30.000 line:10%,start" in vtt_committed
        assert "00:29:30.100 --> 00:29:31.600 line:10%,start" in vtt_committed
    for ttml_name in ("captions.ar.ttml", "captions.en.ttml"):
        ttml_committed = repo_ast_cache.get_text(EPISODE_DIR / "captions" / ttml_name)
        assert 'end="00:29:16.319" style="defaultStyle">' in ttml_committed
        assert '<p begin="00:29:16.402" end="00:29:23.352" region="topRegion"' in ttml_committed
        assert '<p begin="00:29:23.452" end="00:29:30.000" region="topRegion"' in ttml_committed
        assert '<p begin="00:29:30.100" end="00:29:31.600" region="topRegion"' in ttml_committed
    # Top-region WebVTT & TTML placement preserves RTL BiDi isolates and leaves earlier cues in bottomRegion
    sub_cues = [
        cap_mod.SubtitleCue(1, "00:00:01,000", "00:00:05,000", "مقدمة"),
        cap_mod.SubtitleCue(2, "00:00:20,000", "00:00:25,000", "خاتمة"),
    ]
    vtt_txt = cap_mod.format_vtt(sub_cues, language="ar", end_screen_start_s=15.0)
    assert cap_mod.WEBVTT_CUE_SETTINGS in vtt_txt and cap_mod.WEBVTT_TOP_CUE_SETTINGS in vtt_txt
    vtt_out = tmp_path / "sample.ar.vtt"
    ttml_out = tmp_path / "sample.ar.ttml"
    raw_cues = [{"start": 1.0, "end": 5.0, "lines": ["مقدمة"]}, {"start": 20.0, "end": 25.0, "lines": ["خاتمة"]}]
    cap_mod.write_vtt(raw_cues, vtt_out, language="ar", end_screen_start_s=15.0)
    cap_mod.write_ttml(raw_cues, ttml_out, language="ar", direction="rtl", apply_rtl=True, end_screen_start_s=15.0)
    ttml_txt = ttml_out.read_text(encoding="utf-8")
    assert (
        'xml:id="topRegion"' in ttml_txt
        and 'tts:origin="10% 10%"' in ttml_txt
        and 'tts:displayAlign="before"' in ttml_txt
    )
    assert 'region="topRegion"' in ttml_txt and "\u2067" in ttml_txt
    # Validator fails when window > closing shot or when active-window cue stays in bottom region
    bad_man = json.loads(json.dumps(manifest))
    bad_man["youtube_end_screen"]["window_seconds_before_end"] = 20
    bad_man_p = tmp_path / "bad_manifest.json"
    bad_man_p.write_text(json.dumps(bad_man, ensure_ascii=False), encoding="utf-8")
    assert any("exceeds closing" in e for e in lap._validate_kit_localization_manifest(bad_man_p))
    bad_vtt = tmp_path / "bottom_only.vtt"
    bad_vtt.write_text(cap_mod.format_vtt(sub_cues, language="ar"), encoding="utf-8")
    vtt_errs: list[str] = []
    lap._validate_end_screen_vtt_cues(bad_vtt, 15.0, "test", vtt_errs)
    assert any("line:10%,start" in e for e in vtt_errs)
    bad_cad = json.loads(json.dumps(cadence))
    bad_cad["private_upload_8k60_checklist"].pop("youtube_end_screen", None)
    cad_errs: list[str] = []
    lap._lp_validate_cadence_payload(bad_cad, cad_errs)
    assert any("youtube_end_screen" in e for e in cad_errs)


def test_idempotent_en_description_composer_and_duplicate_hashtag_parity(repo_ast_cache):
    """Idempotent _compose_localized_description_en on repeated edits and duplicate-hashtag/section parity audit."""
    from pipeline import localization_and_publish as lap

    base = (
        "Lead summary.\n\nKey Figures, Institutions & Topics: CBI, MoDEG.\n\nChapters\n00:00 Intro\n\n"
        "Primary Institutional Sources:\n- Old Source: https://example.com\n\n#Iraq #IraqPass #DigitalEconomy\n\n"
        "#Iraq #DigitalEconomy"
    )
    ch_txt = "00:00 Intro\n01:00 Analysis\n02:00 Verdict"
    src_v1 = "Primary Institutional Sources\n- Source A: https://example.com/a\n- Visual Licensing: Open."
    src_v2 = "Primary Institutional Sources\n- Source A (updated): https://example.com/a\n- Visual Licensing: Open."
    tags_v1 = "#Iraq #DigitalEconomy #DigitalTransformation #AlfarqadiAliraqi"
    composed_1 = lap._compose_localized_description_en(base, ch_txt, src_v1, tags_v1)
    composed_2 = lap._compose_localized_description_en(composed_1, ch_txt, src_v1, tags_v1)
    assert composed_1 == composed_2
    assert "Key Figures, Institutions & Topics: CBI, MoDEG." in composed_1
    assert "#IraqPass" not in composed_1 and composed_1.count("Primary Institutional Sources") == 1
    composed_3 = lap._compose_localized_description_en(composed_2, ch_txt, src_v2, tags_v1)
    assert composed_3.count("Primary Institutional Sources") == 1 and "Source A (updated)" in composed_3
    # audit_localized_description_parity catches case-insensitive duplicates, repeated headings, and stacked hashtag
    # lines
    dup_hits = lap.audit_localized_description_parity(
        {"localized_description": f"{composed_3}\n\n#iraq #ExtraTag"}, "ep"
    )
    assert any("duplicate hashtags" in h for h in dup_hits) and any("stacked hashtag" in h for h in dup_hits)
    hdr_hits = lap.audit_localized_description_parity(
        {"localized_description": f"{composed_3}\n\nChapters\n00:00 Extra\n\nPrimary Institutional Sources\n- Dup"},
        "ep",
    )
    assert any("repeated 'Chapters'" in h for h in hdr_hits) and any(
        "repeated 'Primary Institutional Sources'" in h for h in hdr_hits
    )
    # Live iraq-digital-govt manifest has 5 unique hashtags (including #IraqPass), zero duplicates, and passes parity
    live_man = repo_ast_cache.get_json(EPISODE_DIR / "localization_manifest.json")
    live_tags = lap.YT_HASHTAG_RE.findall(live_man["localized_description"])
    assert live_tags == ["#Iraq", "#DigitalEconomy", "#IraqPass", "#DigitalTransformation", "#AlfarqadiAliraqi"]
    assert lap.audit_localized_description_parity(live_man, "iraq-digital-govt") == []


def test_package_delivery_clip_ocr_status_manifest_and_fail_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """package_delivery records clip_ocr_status in manifest.json and fails closed on OCR errors/strict missing OCR."""
    from pipeline import package_delivery, qc_local

    clips_dir = tmp_path / "clips"
    clips_dir.mkdir()
    (clips_dir / "ch01_S01Demo.png").write_bytes(b"PNG")
    dummy_txt = tmp_path / "notes.txt"
    dummy_txt.write_text("delivery note", encoding="utf-8")

    # 1) PASS recorded in manifest.json
    monkeypatch.setattr(package_delivery.shutil, "which", lambda n: "/usr/bin/tesseract" if n == "tesseract" else None)
    monkeypatch.setattr(
        qc_local,
        "audit_clips_directory",
        lambda *_a, **_kw: {"ok": True, "clip_ocr_status": "PASS", "clip_ocr_findings": []},
    )
    base_args = ["--allow-missing-masters", "--files", str(dummy_txt), "--clips-dir", str(clips_dir)]
    out_pass = tmp_path / "pkg_pass"
    package_delivery.main(["--out", str(out_pass), *base_args])
    man_pass = json.loads((out_pass / "manifest.json").read_text(encoding="utf-8"))
    assert man_pass["clip_ocr_status"] == "PASS" and man_pass["clip_ocr_findings"] == []

    # 2) Explicit opt-out records SKIPPED_OPT_OUT
    out_optout = tmp_path / "pkg_optout"
    package_delivery.main(["--out", str(out_optout), *base_args, "--no-check-clip-ocr"])
    man_optout = json.loads((out_optout / "manifest.json").read_text(encoding="utf-8"))
    assert man_optout["clip_ocr_status"] == "SKIPPED_OPT_OUT"

    # 3) OCR failure fails closed without writing manifest
    monkeypatch.setattr(
        qc_local,
        "audit_clips_directory",
        lambda *_a, **_kw: {
            "ok": False,
            "clip_ocr_status": "FAIL",
            "clip_ocr_findings": ["clips/ch01_S01Demo.png: Getty"],
        },
    )
    out_fail = tmp_path / "pkg_fail"
    with pytest.raises(SystemExit, match="Clip OCR screening failed"):
        package_delivery.main(["--out", str(out_fail), *base_args])
    assert not (out_fail / "manifest.json").exists()

    # 4) Missing tesseract fails closed by default with OCR_UNAVAILABLE
    monkeypatch.setattr(package_delivery.shutil, "which", lambda _n: None)
    out_unavail = tmp_path / "pkg_unavail"
    with pytest.raises(SystemExit, match="OCR_UNAVAILABLE"):
        package_delivery.main(["--out", str(out_unavail), *base_args])
    assert not (out_unavail / "manifest.json").exists()
    out_strict = tmp_path / "pkg_strict"
    with pytest.raises(SystemExit, match="tesseract.*unavailable"):
        package_delivery.main(["--out", str(out_strict), *base_args, "--strict-clip-ocr"])
    assert not (out_strict / "manifest.json").exists()


def test_bilingual_caption_splitter_guards_and_defer_fallback():
    """Verify bilingual splitter guards (<2-word ban, NO_LINE_END_EN, Arabic numerals, clause pairing) and fallback."""
    from pipeline import captions as cap_mod, localization_and_publish as lap

    # 1) Rejects <2-word inputs and impossible tight left_cap_ms -> returns None
    assert (
        lap._lp_split_to_fit_left(
            ["كلمة", "ثانية"], ["one", "two"], left_cap_ms=2000, right_cap_ms=2000, max_cpl=42, max_cps=17.0
        )
        is None
    )
    assert (
        lap._lp_split_to_fit_left(
            ["ميزانية", "تسعمية", "وخمسين", "مليار", "دينار"],
            ["budget", "of", "nine", "hundred", "fifty", "billion"],
            left_cap_ms=850, right_cap_ms=3000, max_cpl=42, max_cps=17.0,
        )
        is None
    )
    # 2) Never splits Arabic compound numerals or ends EN left half on NO_LINE_END_EN
    for ar_num, en_num in (
        ("المبلغ تسعمية وخمسين مليار دينار عراقي تقريباً.", "The sum is nine hundred fifty billion Iraqi dinars."),
        ("القرار صدر بسنة ألفين وستة وعشرين رسمياً.", "The decision was issued in twenty twenty six officially."),
        ("بدأ المشروع بألفين وتسعطعش قبل التوسعة الكبيرة.", "The project began in twenty nineteen before expansion."),
    ):
        sp = lap._lp_split_to_fit_left(
            ar_num.split(), en_num.split(), left_cap_ms=2200, right_cap_ms=2500, max_cpl=42, max_cps=17.0
        )
        assert sp is not None
        la, ra, le, re_ = sp
        la_w = " ".join(cap_mod.strip_bidi_controls(x) for x in la).split()
        ra_w = " ".join(cap_mod.strip_bidi_controls(x) for x in ra).split()
        le_w, re_w = " ".join(le).split(), " ".join(re_).split()
        assert len(la_w) >= 2 and len(ra_w) >= 2 and len(le_w) >= 2 and len(re_w) >= 2
        assert not cap_mod.is_arabic_mid_number_break(la_w[-1], ra_w[0])
        assert not cap_mod.is_banned_line_end_en_word(le_w[-1])
    # 3) Prefers paired clause punctuation and wraps EN without banned line endings
    sp_clause = lap._lp_split_to_fit_left(
        "الهدف الأول واضح جداً، والهدف الثاني يحتاج تمويل مستقر.".split(),
        "The first goal is clear, and the second needs steady funding.".split(),
        left_cap_ms=1600, right_cap_ms=2400, max_cpl=42, max_cps=17.0,
    )
    assert sp_clause is not None
    assert cap_mod.strip_bidi_controls(" ".join(sp_clause[0])).strip().endswith("،")
    assert " ".join(sp_clause[2]).strip().endswith(",")
    en_sample = "Minister confirmed the budget for the digital transformation plan".split()
    wrapped_en = lap._lp_wrap_en_words(en_sample, max_cpl=36)
    assert wrapped_en is not None and not cap_mod.is_banned_line_end_en_word(wrapped_en[0].split()[-1])
    # 4) _lp_pack_window_to_shot_cuts defers cleanly to the next interval when left_cap cannot hold a valid split
    cues_in = [{"start": 0.0, "end": 4.0, "lines": [cap_mod.apply_rtl_marks("ميزانية تسعمية وخمسين مليار دينار")]}]
    en_in = [["budget of nine hundred fifty billion"]]
    out_ar, out_en = lap._lp_pack_window_to_shot_cuts(
        cues_in, en_in, [1000], win_start_ms=0, win_end_ms=5000, max_cps=17.0, max_cpl=42,
        min_gap_ms=84, pref_gap_ms=100, anchor_local_indices=set(),
    )
    assert len(out_ar) == 1 and len(out_en) == 1 and float(out_ar[0]["start"]) >= 1.0


def test_caption_hygiene_orphans_en_ends_mid_numbers_and_manifest_parity(repo_ast_cache):
    """Verify validator flags orphans, NO_LINE_END_EN, and AR mid-number breaks, and verify seg_0178 & name parity."""
    from pipeline import captions as cap_mod

    # 1) Non-SFX single-word orphan is flagged; bracketed SFX cue is allowed
    orphan_probs = cap_mod.check_caption_hygiene([{"start": 0.0, "end": 1.2, "lines": ["العراق."]}])
    assert any("single-word non-SFX orphan" in m for _, m in orphan_probs)
    sfx_probs = cap_mod.check_caption_hygiene([{"start": 0.0, "end": 1.2, "lines": ["[موسيقى]"]}])
    assert not any("single-word non-SFX orphan" in m for _, m in sfx_probs)
    # 2) Arabic mid-number break across consecutive cues is flagged
    num_probs = cap_mod.check_caption_hygiene([
        {"start": 0.0, "end": 1.5, "lines": ["المبلغ تسعمية"]},
        {"start": 1.6, "end": 3.0, "lines": ["وخمسين مليار"]},
    ])
    assert any("Arabic mid-number cue break" in m for _, m in num_probs)
    # 3) English banned line-end word is flagged, while terminal-punctuated phrasal verbs pass
    en_probs = cap_mod.validate(
        [{"start": 0.0, "end": 3.0, "lines": ["The ministry asked for", "a new law."]}],
        require_rtl_marks=False,
    )
    assert any("English line ends on banned function word 'for'" in m for _, m in en_probs)
    ok_probs = cap_mod.validate(
        [{"start": 0.0, "end": 3.0, "lines": ["The costs pass on.", "Citizens pay after."]}],
        require_rtl_marks=False,
    )
    assert ok_probs == []
    # 4) seg_0178 has 'confidence' and names are harmonized across script_segments.json & localization_manifest.json
    seg_doc = repo_ast_cache.get_json(EPISODE_DIR / "script_segments.json")
    loc_doc = repo_ast_cache.get_json(EPISODE_DIR / "localization_manifest.json")
    seg_0178 = next(s for s in seg_doc["segments"] if s["segment_id"] == "seg_0178")
    assert "confidence" in seg_0178["en"]
    combined = json.dumps(seg_doc, ensure_ascii=False) + "\n" + json.dumps(loc_doc, ensure_ascii=False)
    assert "Hayam Al-Yasiri" in combined and "Ahmad Kadhim" in combined
    assert "Hiyam Al-Yasiri" not in combined and "Ahmed Kadhim" not in combined


def test_concat_chapters_hard_cut_and_mixed_transitions_cmd():
    """Zero or sub-frame xfade_dur switches to FFmpeg concat filter while preserving BT.709 post_vf."""
    for xd in (0.0, 0.0001):
        cmd = audio_master.build_concat_chapters_cmd(
            ["c1.mkv", "c2.mkv", "c3.mkv"], "out.mkv", durations=[1.0, 1.0, 1.0], xfade_dur=xd, fps=60
        )
        fg = cmd[cmd.index("-filter_complex") + 1]
        assert "[vin0][vin1][vin2]concat=n=3:v=1:a=0[vout]" in fg and "xfade=" not in fg
        assert "settb=1/60000,setpts=PTS-STARTPTS" in fg and "out_color_matrix=bt709" in fg
    mixed = audio_master.build_concat_chapters_cmd(
        ["c1.mkv", "c2.mkv", "c3.mkv"], "out_m.mkv", durations=[0.01, 2.0, 2.0], xfade_dur=0.45, fps=60
    )
    fg_m = mixed[mixed.index("-filter_complex") + 1]
    assert "[vin0][vin1]concat=n=2:v=1:a=0[v1]" in fg_m and "[v1][vin2]xfade=transition=fade:duration=0.450" in fg_m


@pytest.mark.requires_ffmpeg
def test_ffmpeg_concat_chapters_hard_cut_exact_duration_60fps(tmp_path: Path):
    """Real FFmpeg hard-cut concat_chapters_mezzanine (xfade_dur=0.0) preserves full 2.0s and 3.0s at 60 fps."""
    clips = []
    for idx, col in enumerate(("0x102030", "0x302010", "0x203010")):
        clip = tmp_path / f"hc_{idx}.mkv"
        subprocess.run(
            ["ffmpeg", "-hide_banner", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={col}:s=320x180:r=60:d=1.0",
             "-c:v", "ffv1", "-pix_fmt", "yuv422p10le", str(clip)],
            check=True, timeout=60,
        )
        clips.append(clip)
    for count, expected_s in ((2, 2.0), (3, 3.0)):
        out = tmp_path / f"cat_{count}.mkv"
        audio_master.concat_chapters_mezzanine(clips[:count], out, xfade_dur=0.0, mezzanine_codec="ffv1")
        meta = audio_master.probe_media(out)
        assert abs(float(meta["duration"]) - expected_s) <= 0.05 and meta["video"]["r_frame_rate"] == "60/1"


def test_pre_loudnorm_shared_conditioning_and_stem_true_peak_gate(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Shared 48 kHz stereo conditioning runs before gain/limiter; stem verifier enforces true peak."""
    af_exp, _ = audio_master._build_export_audio_filter(
        apply_loudnorm=True, lufs=-14.0, tp=-1.0, use_soxr=False, measured_loudnorm=None,
        loudnorm_pad_duration_s=None, audio_duration=5.0, video_duration=5.0, pre_loudnorm_gain_db=6.0,
    )
    assert af_exp.index("aformat=sample_fmts=fltp:channel_layouts=stereo") < af_exp.index("volume=6.00dB")
    assert af_exp.index("volume=6.00dB") < af_exp.index(audio_master.PREMIX_SAFETY_LIMITER_FILTER)
    wav = tmp_path / "dialogue_ar_iq.wav"
    wav.write_bytes(b"RIFF" + b"\x00" * 64)
    monkeypatch.setattr(audio_master, "probe_audio_stream", lambda *_a, **_kw: {
        "codec_name": "pcm_s24le", "sample_rate": 48000, "channels": 2, "bit_depth": 24, "duration": 5.0
    })
    monkeypatch.setattr(audio_master, "_measure_wav_loudness_and_true_peak", lambda *_a, **_kw: (-14.0, -0.4))
    with pytest.raises(RuntimeError, match="exceeds ceiling"):
        audio_master._verify_and_hash_dubbing_stem(
            ("dialogue_ar_iq", wav),
            target_dur=5.0,
            duration_tolerance_s=0.05,
            probe_timeout=10.0,
            max_true_peak_dbtp=-1.0,
        )
    monkeypatch.setattr(audio_master, "_measure_wav_loudness_and_true_peak", lambda *_a, **_kw: (None, None))
    _, sil_rec = audio_master._verify_and_hash_dubbing_stem(
        ("sfx_bus_48khz", wav),
        target_dur=5.0,
        duration_tolerance_s=0.05,
        probe_timeout=10.0,
        max_true_peak_dbtp=-1.0,
    )
    assert sil_rec["integrated_lufs"] is None and sil_rec["true_peak_dbtp"] is None


@pytest.mark.requires_ffmpeg
def test_ffmpeg_high_crest_mono_and_short_clip_loudnorm_parity(tmp_path: Path):
    """High-crest 24 kHz mono stays linear-eligible across stems/MLA/export, and 0.25s quiet mono aligns cleanly."""
    crest = tmp_path / "crest_24k.wav"
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-v", "error", "-y", "-f", "lavfi",
         "-i", "aevalsrc=exprs='0.95*sin(2*PI*1200*t)*lt(mod(t,0.6),0.008)+0.06*sin(2*PI*200*t)':s=24000:d=5",
         "-c:a", "pcm_s16le", "-ar", "24000", "-ac", "1", str(crest)],
        check=True, timeout=60,
    )
    stems_res = audio_master.export_dubbing_stems(crest, tmp_path / "stems", tts_mastering=False, standard="youtube")
    dlg_rec = stems_res["manifest"]["stems"]["dialogue_ar_iq"]
    assert isinstance(dlg_rec["true_peak_dbtp"], float) and dlg_rec["true_peak_dbtp"] <= -1.0
    assert stems_res["manifest"]["stems"]["sfx_bus_48khz"]["true_peak_dbtp"] is None
    mla_out = tmp_path / "mla_crest.m4a"
    mla_res = audio_master.export_mla_audio_track(crest, mla_out, tts_mastering=False, standard="youtube")
    p1 = mla_res["pass1_measured"]
    assert float(p1["input_tp"]) + (-14.0 - float(p1["input_i"])) <= -1.5
    q_mla = qc_core.measure_loudness(mla_out)
    assert q_mla["within_lufs"] is True and q_mla["within_tp"] is True
    vid = tmp_path / "vid5.mp4"
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x102030:s=320x180:r=60:d=5",
         "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(vid)],
        check=True, timeout=60,
    )
    fb_out = tmp_path / "fb_crest.mp4"
    audio_master.export_for_profile(vid, fb_out, "facebook-1080p60", audio_path=crest, preset="ultrafast")
    q_fb = qc_core.measure_loudness(fb_out)
    assert q_fb["within_lufs"] is True and q_fb["within_tp"] is True
    short_wav = tmp_path / "short_025.wav"
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-v", "error", "-y", "-f", "lavfi",
         "-i", "aevalsrc=exprs='0.02*sin(2*PI*440*t)':s=24000:d=0.25",
         "-c:a", "pcm_s16le", "-ar", "24000", "-ac", "1", str(short_wav)],
        check=True, timeout=60,
    )
    assert audio_master.probe_voice_alignment_gain_db(short_wav, target_lufs=-14.0, pad_duration_s=0.45) > 20.0


def test_hevc_trace_headers_counts_inband_param_sets_and_skips_extradata(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """_stream_hevc_trace_headers ignores Extradata VPS/SPS/PPS and counts in-band Packet VPS/SPS/PPS."""
    sample_stderr = (
        b"[trace_headers @ 0x1] Extradata\n"
        b"[trace_headers @ 0x1] nal_unit_type = 32\n"
        b"[trace_headers @ 0x1] nal_unit_type = 33\n"
        b"[trace_headers @ 0x1] nal_unit_type = 34\n"
        b"[trace_headers @ 0x1] Packet: 120 bytes, key frame\n"
        b"[trace_headers @ 0x1] nal_unit_type = 32\n"
        b"[trace_headers @ 0x1] nal_unit_type = 33\n"
        b"[trace_headers @ 0x1] nal_unit_type = 34\n"
        b"[trace_headers @ 0x1] nal_unit_type = 19\n"
    )
    fake_proc = SimpleNamespace(returncode=0, stderr=io.BytesIO(sample_stderr), wait=lambda timeout=None: 0)
    monkeypatch.setattr(qc_core.subprocess, "Popen", lambda *_a, **_kw: fake_proc)
    summary = qc_core._stream_hevc_trace_headers(tmp_path / "inband.mkv", str(tmp_path / "inband.mkv"), timeout=10)
    assert summary["vps_count"] == 1
    assert summary["sps_count"] == 1
    assert summary["pps_count"] == 1
    assert summary["inband_param_set_count"] == 3
    assert summary["idr_w_radl_count"] == 1
    assert summary["closed_gop"] is True


def test_normalise_mix_wav_pass1_pass2_conditioning_parity_and_stereo_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Pass 1, pass 2, and unmeasurable fallback share _build_pre_loudnorm_conditioning_chain, use_soxr, and -ac 2."""
    monkeypatch.setattr(audio_master, "ffmpeg_supports_soxr", lambda: True)
    ln_stats = {"input_i": -18.0, "input_tp": -4.0, "input_lra": 5.0, "input_thresh": -28.0, "target_offset": 0.0}
    src, dst = tmp_path / "mix_in.wav", tmp_path / "mix_out.wav"
    for use_soxr in (True, False):
        expected_prefix = audio_master._build_pre_loudnorm_conditioning_chain(use_soxr=use_soxr, include_limiter=True)
        cmd = audio_master.build_normalise_pass2_cmd(
            src,
            dst,
            -14.0,
            -1.0,
            ln_stats,
            use_soxr=use_soxr,
            pad_duration_s=3.5,
            trim_duration_s=1.2,
            aac_headroom=True,
        )
        af = cmd[cmd.index("-af") + 1]
        assert af.startswith(f"{expected_prefix},apad=whole_dur=3.500000,loudnorm=")
        assert cmd[cmd.index("-ac") + 1] == "2"
        assert cmd[cmd.index("-ar") + 1] == "48000"
        assert cmd[cmd.index("-c:a") + 1] == "pcm_f32le"
        if use_soxr:
            assert "resampler=soxr" in af
        else:
            assert "aresample=48000:filter_size=256" in af and "resampler=soxr" not in af

    # Verify _normalise_mix_wav_in_process forwards use_soxr=False to pass 1 even when ffmpeg_supports_soxr() is True
    pass1_calls: list[dict[str, object]] = []
    run_cmds: list[list[str]] = []

    def _spy_pass1(_src, **kw):
        pass1_calls.append(dict(kw))
        return None

    monkeypatch.setattr(audio_master, "_measure_loudnorm_pass1", _spy_pass1)
    monkeypatch.setattr(audio_master, "_probe_audio_duration_safe", lambda _p: 0.25)
    monkeypatch.setattr(audio_master, "_run_cmd", lambda cmd, **_kw: run_cmds.append(list(cmd)))
    audio_master._normalise_mix_wav_in_process(src, dst, -14.0, -1.0, use_soxr=False, aac_headroom=True)
    assert len(pass1_calls) == 2
    assert all(call.get("use_soxr") is False for call in pass1_calls)
    assert len(run_cmds) == 1
    fb_cmd = run_cmds[0]
    fb_af = fb_cmd[fb_cmd.index("-af") + 1]
    assert fb_af == (
        f"{audio_master._build_pre_loudnorm_conditioning_chain(use_soxr=False, include_limiter=True)},"
        f"{audio_master._post_resample_peak_limiter(aac_headroom=True)}"
    )
    assert fb_cmd[fb_cmd.index("-ac") + 1] == "2" and fb_cmd[fb_cmd.index("-ar") + 1] == "48000"


@pytest.mark.requires_ffmpeg
def test_normalise_mix_wav_mono_high_crest_ffmpeg_integration(tmp_path: Path):
    """_normalise_mix_wav_in_process outputs 48 kHz stereo WAV within target loudness and true-peak bounds."""
    src = tmp_path / "mono_high_crest_24k.wav"
    dst = tmp_path / "norm_48k_stereo.wav"
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-v", "error", "-y", "-f", "lavfi",
            "-i", "aevalsrc=exprs='0.85*sin(2*PI*240*t)*exp(-mod(t,0.5)*14)+0.08*sin(2*PI*440*t)':s=24000:d=5",
            "-c:a", "pcm_s16le", "-ar", "24000", "-ac", "1", str(src),
        ],
        check=True,
        timeout=60,
    )
    audio_master._normalise_mix_wav_in_process(src, dst, -14.0, -1.0, use_soxr=False, aac_headroom=False)
    info = qc_local.probe_wav_info(dst)
    assert info["sample_rate"] == 48000 and info["channels"] == 2
    loud = qc_core.measure_loudness(dst, standard="youtube")
    assert loud["within_lufs"] is True and loud["within_tp"] is True


def test_webvtt_escaping_unescaping_payload_validation_and_strict_ttml_clocks(tmp_path: Path, repo_ast_cache):
    """Verify WebVTT escaping/unescaping/payload validation, strict TTML 1.0 clocks, and shipped captions.en.vtt."""
    from pipeline import captions as cap_mod

    assert cap_mod.escape_vtt_cue_text("A & B <tag> > 0") == "A &amp; B &lt;tag&gt; &gt; 0"
    assert cap_mod.unescape_vtt_cue_text("A &amp; B &lt;x&gt;&nbsp;&lrm;&rlm;") == "A & B <x>\u00a0\u200e\u200f"
    assert cap_mod.unescape_vtt_cue_text("&amp;lt;") == "&lt;"

    # format_vtt and write_vtt escape &, <, >
    cues_obj = [cap_mod.SubtitleCue(1, "00:00:00,000", "00:00:02,000", "Paperwork & wallet <test>.")]
    vtt_text = cap_mod.format_vtt(cues_obj, language="en")
    assert "Paperwork &amp; wallet &lt;test&gt;." in vtt_text
    assert cap_mod.validate_vtt_headers(vtt_text, expected_language="en") == []
    parsed_vtt = cap_mod.parse_subtitles(vtt_text)
    assert parsed_vtt[0]["lines"] == ["Paperwork & wallet <test>."]

    written_vtt = tmp_path / "written.en.vtt"
    cap_mod.write_vtt([{"start": 0.0, "end": 2.0, "lines": ["A & B > C"]}], written_vtt, language="en")
    assert "A &amp; B &gt; C" in written_vtt.read_text(encoding="utf-8")
    _, written_probs = cap_mod.validate_file(written_vtt, require_rtl_marks=False, check_line_end=False)
    assert written_probs == []

    # parse_subtitles leaves SRT literal text untouched
    srt_raw = "1\n00:00:00,000 --> 00:00:02,000\nA &amp; B & C\n"
    assert cap_mod.parse_subtitles(srt_raw)[0]["lines"] == ["A &amp; B & C"]

    # validate_vtt_headers and validate_file reject raw &, <, >, and --> in cue text
    for bad_payload, expected_err in (
        ("Paperwork & wallet", "unescaped '&'"),
        ("Value < 10", "unescaped '<' or '>'"),
        ("Value > 10", "unescaped '<' or '>'"),
        ("Arrow --> token", "forbidden '-->'"),
    ):
        bad_vtt = (
            "WEBVTT\nKind: captions\nLanguage: en\n\n"
            f"00:00:00.000 --> 00:00:02.000 {cap_mod.WEBVTT_CUE_SETTINGS}\n{bad_payload}\n"
        )
        hdr_errs = cap_mod.validate_vtt_headers(bad_vtt, expected_language="en")
        assert any(expected_err in e for e in hdr_errs), f"Expected {expected_err!r} in {hdr_errs}"
        bad_path = tmp_path / "bad_payload.vtt"
        bad_path.write_text(bad_vtt, encoding="utf-8")
        _, file_probs = cap_mod.validate_file(bad_path, require_rtl_marks=False, check_line_end=False)
        assert any(expected_err in msg for _, msg in file_probs), f"Expected {expected_err!r} in {file_probs}"

    # Strict TTML 1.0 clock validation vs SRT timestamp helper
    assert cap_mod.parse_ttml_clock_seconds("00:01:02.500") == pytest.approx(62.5)
    assert cap_mod.parse_ttml_clock_seconds("01:00:00") == pytest.approx(3600.0)
    assert cap_mod.parse_srt_timestamp_seconds("00:29:33,023") == pytest.approx(1773.023)
    for bad_ttml_ts in ("00:00:01,500", "00:60:00.000", "00:00:60.000", "-00:00:01.000", "0:00:01.000", "00:00:01."):
        with pytest.raises(ValueError):
            cap_mod.parse_ttml_clock_seconds(bad_ttml_ts)

    # validate_ttml_xml rejects SRT commas and reversed begin/end for BOTH parse_cues=False and parse_cues=True
    base_ttml = cap_mod.render_ttml_xml([{"start": 1.0, "end": 3.0, "lines": ["Hello."]}], language="en")
    comma_ttml = base_ttml.replace('begin="00:00:01.000"', 'begin="00:00:01,000"')
    reversed_ttml = base_ttml.replace(
        'begin="00:00:01.000" end="00:00:03.000"', 'begin="00:00:03.000" end="00:00:01.000"'
    )
    for parse_cues in (False, True):
        rep_comma = cap_mod.validate_ttml_xml(
            comma_ttml, require_rtl_marks=False, expected_language="en", parse_cues=parse_cues
        )
        assert rep_comma["ok"] is False and any("TTML_CUE_TIMING" in v for v in rep_comma["violations"])
        rep_rev = cap_mod.validate_ttml_xml(
            reversed_ttml, require_rtl_marks=False, expected_language="en", parse_cues=parse_cues
        )
        assert rep_rev["ok"] is False and any("TTML_CUE_TIMING" in v for v in rep_rev["violations"])

    # Shipped captions.en.vtt passes header, payload, and readability QC with zero violations
    ep_dir = REPO_ROOT / "videos" / "iraq-digital-govt"
    en_vtt = repo_ast_cache.get_text(ep_dir / "captions" / "captions.en.vtt")
    assert cap_mod.validate_vtt_headers(en_vtt, expected_language="en") == []
    readability = qc_local.check_captions_readability(ep_dir)
    assert readability["ok"] is True and readability["violations"] == []


def test_ffmpeg_filter_script_cmd_tempdir_cleanup():
    """ffmpeg_filter_script_cmd isolates filter scripts in a TemporaryDirectory and cleans up on exit or error."""
    filt = ";".join(f"[{i}:a]volume=0.8[a{i}]" for i in range(12))
    big_cmd = ["ffmpeg", "-y", "-filter_complex", filt, "out.wav"]
    script_path: Path | None = None
    with audio_master.ffmpeg_filter_script_cmd(big_cmd, max_inline_chars=64) as exec_cmd:
        assert "-filter_complex_script" in exec_cmd and "-filter_complex" not in exec_cmd
        script_path = Path(exec_cmd[exec_cmd.index("-filter_complex_script") + 1])
        assert script_path.is_file() and script_path.parent.name.startswith("ffmpeg_fc_")
        assert script_path.read_text(encoding="utf-8") == filt
    assert script_path is not None and not script_path.exists() and not script_path.parent.exists()

    err_script: Path | None = None
    with pytest.raises(RuntimeError, match="boom"):
        with audio_master.ffmpeg_filter_script_cmd(big_cmd, max_inline_chars=64) as exec_cmd:
            err_script = Path(exec_cmd[exec_cmd.index("-filter_complex_script") + 1])
            assert err_script.is_file() and err_script.parent.name.startswith("ffmpeg_fc_")
            raise RuntimeError("boom")
    assert err_script is not None and not err_script.exists() and not err_script.parent.exists()


def test_end_screen_ttml_cues_uses_canonical_security_and_region_checks(tmp_path: Path):
    """_validate_end_screen_ttml_cues delegates DTD/ENTITY blocking to captions.py and rejects bottom overlap."""
    from pipeline import captions as cap_mod, localization_and_publish as lap

    for idx, payload in enumerate((
        '<!DOCTYPE tt SYSTEM "http://evil.example/dtd"><tt xmlns="http://www.w3.org/ns/ttml"/>',
        '<!ENTITY xxe SYSTEM "file:///etc/passwd"><tt xmlns="http://www.w3.org/ns/ttml"/>',
    )):
        bad_file = tmp_path / f"xxe_{idx}.ttml"
        bad_file.write_text(payload, encoding="utf-8")
        errs: list[str] = []
        lap._validate_end_screen_ttml_cues(bad_file, 10.0, f"xxe_{idx}", errs)
        assert any("DOCTYPE/ENTITY" in e for e in errs), errs

    cues = [{"start": 1.0, "end": 4.0, "lines": ["Intro"]}, {"start": 9.0, "end": 12.0, "lines": ["Outro"]}]
    overlap_file = tmp_path / "overlap.ttml"
    overlap_file.write_text(cap_mod.render_ttml_xml(cues, language="en", end_screen_start_s=None), encoding="utf-8")
    overlap_errs: list[str] = []
    lap._validate_end_screen_ttml_cues(overlap_file, 8.0, "overlap", overlap_errs)
    assert any("region='topRegion'" in e for e in overlap_errs), overlap_errs

    safe_file = tmp_path / "safe.ttml"
    safe_file.write_text(cap_mod.render_ttml_xml(cues, language="en", end_screen_start_s=8.0), encoding="utf-8")
    safe_errs: list[str] = []
    lap._validate_end_screen_ttml_cues(safe_file, 8.0, "safe", safe_errs)
    assert safe_errs == []


def test_atomic_temp_output_and_unique_temp_path_modes_and_cleanup(tmp_path: Path):
    """unique_temp_path and atomic_temp_output enforce uniqueness, 0o644, symlink safety, and error cleanup."""
    import stat
    from pipeline.common import atomic_temp_output, unique_temp_path

    p1 = unique_temp_path(tmp_path / "sub", prefix=".probe_", suffix=".wav")
    p2 = unique_temp_path(tmp_path / "sub", prefix=".probe_", suffix=".wav")
    assert p1 != p2 and p1.parent == p2.parent and p1.is_file() and p2.is_file()
    p1.unlink()
    p2.unlink()

    outside = tmp_path / "outside_target.txt"
    dst = tmp_path / "staged.txt"
    dst.symlink_to(outside)
    with atomic_temp_output(dst) as tmp_out:
        assert tmp_out.parent == dst.parent and tmp_out != dst
        tmp_out.write_text("atomic-ok", encoding="utf-8")
    assert not dst.is_symlink() and dst.read_text(encoding="utf-8") == "atomic-ok"
    assert not outside.exists()
    if os.name != "nt":
        assert stat.S_IMODE(dst.stat().st_mode) == 0o644

    leaked: list[Path] = []
    with pytest.raises(RuntimeError, match="abort"):
        with atomic_temp_output(dst) as tmp_err:
            leaked.append(tmp_err)
            tmp_err.write_text("partial", encoding="utf-8")
            raise RuntimeError("abort")
    assert leaked and not leaked[0].exists() and dst.read_text(encoding="utf-8") == "atomic-ok"


def test_package_delivery_atomic_staging_modes_and_broken_symlink_rejection(tmp_path: Path):
    """package_delivery stages files with 0o644 via atomic_copy_file and rejects broken symlinks."""
    import stat
    from pipeline import package_delivery as pd

    src_dir, out_dir = tmp_path / "src", tmp_path / "out"
    src_dir.mkdir()
    out_dir.mkdir()
    secret_src = src_dir / "notes.txt"
    secret_src.write_text("deliverable-body", encoding="utf-8")
    os.chmod(secret_src, 0o600)
    meta_src = src_dir / "metadata.md"
    meta_src.write_text("# Meta\n", encoding="utf-8")
    os.chmod(meta_src, 0o600)

    outside = tmp_path / "outside_sink.txt"
    (out_dir / "notes.txt").symlink_to(outside)
    c2pa_state = {"detected": [], "stripped": [], "preserved": [], "entries": []}
    with pytest.raises(SystemExit, match="Output collision"):
        pd._stage_deliverable_file(
            secret_src, out_dir, c2pa_policy="strip", timeout=5.0, chapters=[], c2pa_state=c2pa_state
        )
    assert not outside.exists()
    (out_dir / "notes.txt").unlink()

    pd._stage_deliverable_file(
        secret_src, out_dir, c2pa_policy="strip", timeout=5.0, chapters=[], c2pa_state=c2pa_state
    )
    assert (out_dir / "notes.txt").read_text(encoding="utf-8") == "deliverable-body"
    if os.name != "nt":
        assert stat.S_IMODE((out_dir / "notes.txt").stat().st_mode) == 0o644

    (out_dir / "metadata.md").symlink_to(outside)
    with pytest.raises(SystemExit, match="Output collision"):
        pd._stage_auxiliary_files(out_dir, metadata_src=meta_src, sources_src=None, chapters=[], entries=[])
    assert not outside.exists()
    (out_dir / "metadata.md").unlink()
    pd._stage_auxiliary_files(out_dir, metadata_src=meta_src, sources_src=None, chapters=[], entries=[])
    if os.name != "nt":
        assert stat.S_IMODE((out_dir / "metadata.md").stat().st_mode) == 0o644


def test_audio_master_and_build_video_unique_temp_wav_staging_and_cleanup(tmp_path: Path, monkeypatch):
    """LUFS ceiling, tension ducking, and profile audio mix use unique mkstemp WAVs with 0o644."""
    import stat

    wav_path = tmp_path / "bg_stem.wav"
    wav_path.write_bytes(b"RIFForig")
    seen_lufs_outs: list[Path] = []

    def _fake_lufs_run(cmd, **_kw):
        out_f = Path(cmd[-1])
        seen_lufs_outs.append(out_f)
        out_f.write_bytes(b"RIFFatt")
        os.chmod(out_f, 0o600)

    lufs_vals = iter([-12.0, -20.0])
    monkeypatch.setattr(audio_master, "_measure_wav_integrated_lufs", lambda *_a, **_kw: next(lufs_vals))
    monkeypatch.setattr(audio_master, "run_subprocess", _fake_lufs_run)
    assert audio_master._enforce_bg_stem_lufs_ceiling(wav_path, max_lufs=-18.0) == -20.0
    assert seen_lufs_outs and seen_lufs_outs[0].name != f".{wav_path.stem}_lufs_att.wav"
    assert wav_path.read_bytes() == b"RIFFatt"
    if os.name != "nt":
        assert stat.S_IMODE(wav_path.stat().st_mode) == 0o644

    monkeypatch.setattr(audio_master, "_probe_audio_duration_safe", lambda _p: 4.0)
    monkeypatch.setattr(audio_master, "probe_voice_alignment_gain_db", lambda *_a, **_kw: 0.0)
    monkeypatch.setattr(audio_master, "build_dynamic_ducked_mix_cmd", lambda _v, out_w, **_kw: ["ffmpeg", str(out_w)])
    monkeypatch.setattr(audio_master, "run_subprocess", lambda *_a, **_kw: None)
    w1 = audio_master._am_run_tension_ducking_premix(
        tmp_path / "v.mp4", tmp_path / "v.wav", tmp_path / "final.mp4",
        music_path=tmp_path / "m.wav", sounds=[], music_db=-22.0, standard="youtube",
        base_dir=None, eff_voice_base_dir=None, voice_pcm_flag=False, tts_mastering_flag=False, timeout=5.0,
    )
    w2 = audio_master._am_run_tension_ducking_premix(
        tmp_path / "v.mp4", tmp_path / "v.wav", tmp_path / "final.mp4",
        music_path=tmp_path / "m.wav", sounds=[], music_db=-22.0, standard="youtube",
        base_dir=None, eff_voice_base_dir=None, voice_pcm_flag=False, tts_mastering_flag=False, timeout=5.0,
    )
    assert w1 != w2 and w1.name != ".final_tension_ducked_mix.wav"
    w1.unlink(missing_ok=True)
    w2.unlink(missing_ok=True)

    assert not hasattr(build_video, "_prepare_profile_audio_mix")


def test_unified_profile_mixing_standard_stems_and_av_parity(tmp_path: Path, monkeypatch):
    """Unified export_for_profile mixing, --standard loudness propagation, default dubbing_stems, and A/V parity."""
    import argparse

    vid = tmp_path / "in.mp4"
    voice = tmp_path / "voice.wav"
    music = tmp_path / "music.wav"
    sfx = tmp_path / "hit.wav"
    out_mp4 = tmp_path / "out_profile.mp4"
    for p in (vid, sfx):
        p.write_bytes(b"data")
    _write_test_wav(voice, channels=1, rate=48000, seconds=1.0, silent=False)
    _write_test_wav(music, channels=2, rate=48000, seconds=1.0, silent=False)

    build_dir = tmp_path / "build"
    dist_dir = tmp_path / "dist"
    build_dir.mkdir(parents=True, exist_ok=True)
    dist_dir.mkdir(parents=True, exist_ok=True)
    tl_path = build_dir / "sfx.timeline.json"
    tl_path.write_text(
        json.dumps({"sounds": [{"t": 0.4, "file": str(sfx), "preset": "tension_riser", "gain_db": -20.0}]}),
        encoding="utf-8",
    )

    # 1. Standalone _handle_profile_export discovers sfx.timeline.json & passes mix/standard kwargs
    captured_profile_call: dict = {}

    def _capture_export(src, out, prof, **kw):
        captured_profile_call.update({"src": src, "out": out, "prof": prof, **kw})
        return Path(out)

    with monkeypatch.context() as mp:
        mp.setattr(build_video.audio_master, "export_for_profile", _capture_export)
        parser = build_video._build_cli_parser()
        args = parser.parse_args(
            [
                "--profile", "youtube-8k60",
                "--video", str(vid),
                "--voice", str(voice),
                "--music", str(music),
                "--standard", "ebu",
                "--out", str(out_mp4),
            ]
        )
        ctx = {
            "ep_build_dir": build_dir,
            "ep_dist_dir": dist_dir,
            "ep_stem": "ep_test",
            "produced_video": None,
            "produced_has_audio": False,
            "temp_intermediates": [],
        }
        build_video._handle_profile_export(args, parser, ctx)
    assert captured_profile_call["audio_path"] == str(voice)
    assert captured_profile_call["music_path"] == str(music)
    assert Path(captured_profile_call["timeline_path"]) == tl_path
    assert captured_profile_call["standard"] == "ebu"

    # 2. export_for_profile mixes voice + music + SFX with tension ducking and propagates --standard ebu/atsc LUFS
    fake_media = ({"input_color_space": "bt709", "input_color_range": "tv"}, False, True)
    for std_name, expected_lufs in (("ebu", -23.0), ("atsc", -24.0)):
        align_targets: list[float] = []
        dyn_calls: list[dict] = []
        encode_cmds: list[list[str]] = []
        fake_ln = {
            "input_i": str(expected_lufs), "input_tp": "-2.0",
            "input_lra": "6.0", "input_thresh": "-33.0", "target_offset": "0.1",
        }

        def _fake_pass1(*_a, _targets=align_targets, _ln=fake_ln, **kw):
            _targets.append(float(kw["target_lufs"]))
            return _ln

        def _fake_run(cmd, _cmds=encode_cmds, **_kw):
            _cmds.append(list(cmd))
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        with monkeypatch.context() as mp:
            mp.setattr(audio_master, "ffmpeg_supports_libx265", lambda **_kw: True)
            mp.setattr(audio_master, "_probe_export_input_media", lambda *_a, **_kw: fake_media)
            mp.setattr(audio_master, "_probe_audio_duration_safe", lambda *_a, **_kw: 5.0)
            mp.setattr(audio_master, "probe_video_stream_duration", lambda *_a, **_kw: 5.0)
            mp.setattr(audio_master, "_measure_loudnorm_pass1", _fake_pass1)
            mp.setattr(
                audio_master,
                "probe_voice_alignment_gain_db",
                lambda *_a, _targets=align_targets, **kw: _targets.append(float(kw["target_lufs"])) or 0.0,
            )
            orig_dyn = audio_master.build_dynamic_ducked_mix_cmd
            mp.setattr(
                audio_master,
                "build_dynamic_ducked_mix_cmd",
                lambda *a, _calls=dyn_calls, **kw: _calls.append(dict(kw)) or orig_dyn(*a, **kw),
            )
            mp.setattr(audio_master, "run_subprocess", _fake_run)
            audio_master.export_for_profile(
                vid,
                out_mp4,
                "facebook-1080p60",
                audio_path=voice,
                music_path=music,
                timeline_path=tl_path,
                standard=std_name,
                tts_mastering=True,
                video_duration=5.0,
            )
        assert dyn_calls and dyn_calls[0]["tts_mastering"] is True and len(dyn_calls[0]["sounds"]) == 1
        assert align_targets and all(abs(v - expected_lufs) < 1e-6 for v in align_targets)
        assert any(f"loudnorm=I={expected_lufs:.1f}:" in " ".join(c) for c in encode_cmds)

    # 3. Default dubbing_stems fallback when --stems-dir is omitted in _bv_assemble_full_episode_render
    finalize_stems_dirs: list[str | None] = []
    with monkeypatch.context() as mp:
        mp.setattr(build_video, "concat_chapters_crossfade", lambda *_a, **_kw: None)
        mp.setattr(build_video, "build_master_sfx_timeline", lambda **_kw: ({"sounds": []}, tl_path))
        mp.setattr(
            build_video.audio_master,
            "finalize_master",
            lambda *_a, **kw: finalize_stems_dirs.append(kw.get("export_stems_dir")) or (dist_dir / "ep_master.mp4"),
        )
        asm_args = argparse.Namespace(
            mezzanine_codec="ffv1", episode="iraq-digital-govt", voice=str(voice), profile=None,
            keep_intermediates=False, export_stems=True, stems_dir=None, timeline=None, music=None,
            standard="youtube", codec="hevc", voice_pcm=False, tts_mastering=False, two_pass=False, out=None,
        )
        asm_ctx = {
            "ep_build_dir": build_dir,
            "ep_dist_dir": dist_dir,
            "ep_stem": "ep_test",
            "ep_chapters": [(1, "ch1.py", "Ch1", "T1")],
            "produced_video": None,
            "produced_has_audio": False,
            "temp_intermediates": [],
        }
        build_video._bv_assemble_full_episode_render(asm_args, asm_ctx, "master", [vid])
    assert finalize_stems_dirs == [str(dist_dir / "dubbing_stems")]

    # 4. Post-encode A/V parity enforcement on both single-pass and two-pass export_for_profile
    for use_two_pass in (False, True):
        parity_out = tmp_path / f"parity_{int(use_two_pass)}.mp4"

        def _fake_parity_run(cmd, _out=parity_out, **_kw):
            if str(_out) in [str(x) for x in cmd]:
                _out.write_bytes(b"mp4")
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        with monkeypatch.context() as mp:
            mp.setattr(audio_master, "_probe_export_input_media", lambda *_a, **_kw: fake_media)
            mp.setattr(audio_master, "_probe_audio_duration_safe", lambda *_a, **_kw: 5.0)
            mp.setattr(audio_master, "probe_video_stream_duration", lambda *_a, **_kw: 5.0)
            mp.setattr(audio_master, "run_subprocess", _fake_parity_run)
            mp.setattr(
                audio_master,
                "probe_media",
                lambda p, _out=parity_out, **_kw: (
                    {"video": {"duration": "5.0", "r_frame_rate": "60/1"}, "audio": {"duration": "6.0"}}
                    if Path(p) == _out
                    else {"video": {"duration": "5.0", "r_frame_rate": "60/1"}}
                ),
            )
            with pytest.raises(RuntimeError, match="Post-encode audio-video duration drift"):
                audio_master.export_for_profile(
                    vid,
                    parity_out,
                    "facebook-1080p60",
                    audio_path=voice,
                    apply_loudnorm=False,
                    two_pass=use_two_pass,
                    tolerance_frames=6,
                    auto_discover_timeline=False,
                )


def test_sfx_timeline_explicit_duration_and_no_inflation(tmp_path: Path, monkeypatch):
    """export_sfx_timeline emits positive duration and build_master_sfx_timeline avoids duration inflation."""
    # 1. SyncedChapterScene.export_sfx_timeline emits positive local duration and omits it for bare __new__ scenes
    if importlib.util.find_spec("numpy") is not None and importlib.util.find_spec("manim") is not None:
        from components import sync as sync_mod

        bare = sync_mod.SyncedChapterScene.__new__(sync_mod.SyncedChapterScene)
        bare_payload, _ = bare.export_sfx_timeline(tmp_path / "bare.timeline.json")
        assert "duration" not in bare_payload

        ch_scene = sync_mod.SyncedChapterScene.__new__(sync_mod.SyncedChapterScene)
        ch_scene.t0 = 300.0
        ch_scene.audio_duration = 120.0
        ch_scene.is_last_chapter = False
        ch_scene.xfade_dur = 0.45
        ch_scene._sfx_events = [
            {"t": 310.0, "local_t": 10.0, "global_t": 310.0, "is_global": True, "file": "a.wav", "preset": "sub_drop"}
        ]
        ch_payload, _ = ch_scene.export_sfx_timeline(tmp_path / "ch.timeline.json")
        assert ch_payload["duration"] == pytest.approx(120.45, abs=1e-4)

    # 2. Multi-chapter global-timestamp timelines without chapter_videos stay within real episode runtime
    sfx_wav = tmp_path / "sub_drop.wav"
    sfx_wav.write_bytes(b"RIFF\x24\x00\x00\x00WAVE")
    fake_chapters = [
        (1, "ch01.py", "Ch1", "T1"),
        (2, "ch02.py", "Ch2", "T2"),
        (3, "ch03.py", "Ch3", "T3"),
    ]
    monkeypatch.setattr(
        build_video,
        "_bv_resolve_episode_chapters",
        lambda *_a, **_kw: (tmp_path, tmp_path, "ep_test", fake_chapters),
    )

    # Case A: explicit duration field
    bdir_a = tmp_path / "case_a"
    bdir_a.mkdir()
    for ch_n, t0, dur, lt in ((1, 0.0, 100.45, 50.0), (2, 100.0, 120.45, 60.0), (3, 220.0, 80.0, 40.0)):
        ev_a = {
            "t": t0 + lt, "local_t": lt, "global_t": t0 + lt,
            "is_global": True, "file": str(sfx_wav), "preset": "tension_riser",
        }
        (bdir_a / f"sfx-ch{ch_n:02d}.timeline.json").write_text(
            json.dumps({
                "t0": t0,
                "duration": dur,
                "timestamp_mode": "global",
                "global_timestamps": True,
                "sounds": [ev_a],
            }),
            encoding="utf-8",
        )
    merged_a, _ = build_video.build_master_sfx_timeline(
        chapter_videos=None, build_dir=bdir_a, out_path=bdir_a / "sfx.timeline.json"
    )
    assert merged_a["total_duration"] == pytest.approx(300.0, abs=0.05)
    assert all(float(ev["t"]) <= 300.0 for ev in merged_a["sounds"])
    duck_expr = audio_master.build_tension_ducking_filter(merged_a["sounds"], base_db=-24.0)
    assert "between(t," in duck_expr
    for win_t in re.findall(r"between\(t,([\d.]+),([\d.]+)\)", duck_expr):
        assert float(win_t[0]) <= 300.0 and float(win_t[1]) <= 305.0

    # Case B: no duration in timeline JSON, resolved from alignment-manifest.json
    bdir_b = tmp_path / "case_b"
    bdir_b.mkdir()
    ch03_words = [{"word": "a", "start": 220.0, "end": 221.0}, {"word": "b", "start": 299.0, "end": 300.0}]
    (bdir_b / "alignment-manifest.json").write_text(
        json.dumps({
            "chapter_timings": {
                "ch01": {"t0": 0.0, "audio_duration": 100.0, "compensated_duration": 100.45},
                "ch02": {"t0": 100.0, "audio_duration": 120.0, "compensated_duration": 120.45},
            },
            "chapters": {"ch03": {"words": ch03_words}},
        }),
        encoding="utf-8",
    )
    for ch_n, t0, lt in ((1, 0.0, 50.0), (2, 100.0, 60.0), (3, 220.0, 40.0)):
        (bdir_b / f"sfx-ch{ch_n:02d}.timeline.json").write_text(
            json.dumps({
                "t0": t0,
                "timestamp_mode": "global",
                "global_timestamps": True,
                "sounds": [{"t": t0 + lt, "is_global": True, "file": str(sfx_wav), "preset": "sub_drop"}],
            }),
            encoding="utf-8",
        )
    merged_b, _ = build_video.build_master_sfx_timeline(
        chapter_videos=None, build_dir=bdir_b, out_path=bdir_b / "sfx.timeline.json"
    )
    assert merged_b["total_duration"] == pytest.approx(300.0, abs=0.05)

    # Case C: no duration or manifest -> local_t / (t - t0) fallback + 10s floor & 45s JSON error fallback
    bdir_c = tmp_path / "case_c"
    bdir_c.mkdir()
    (bdir_c / "sfx-ch01.timeline.json").write_text(
        json.dumps({"t0": 0.0, "sounds": [{"t": 2.0, "file": str(sfx_wav), "preset": "sub_drop"}]}),
        encoding="utf-8",
    )
    (bdir_c / "sfx-ch02.timeline.json").write_text(
        json.dumps({
            "t0": 500.0,
            "timestamp_mode": "global",
            "global_timestamps": True,
            "sounds": [{"t": 525.0, "is_global": True, "file": str(sfx_wav), "preset": "sub_drop"}],
        }),
        encoding="utf-8",
    )
    (bdir_c / "sfx-ch03.timeline.json").write_text("{malformed json", encoding="utf-8")
    merged_c, _ = build_video.build_master_sfx_timeline(
        chapter_videos=None, build_dir=bdir_c, out_path=bdir_c / "sfx.timeline.json"
    )
    # ch01 -> max(10.0, 2+2)=10.0; ch02 -> max(10.0, 25+2)=27.0; ch03 -> 45.0; xfade=0.45*2=0.9 -> 81.1
    assert merged_c["total_duration"] == pytest.approx(81.1, abs=0.05)







