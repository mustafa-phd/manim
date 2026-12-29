"""Consolidated Domain Suite: Pipeline Build, Audio/Finalize, Captions, SEO & Delivery."""
from __future__ import annotations

import ast
import json
import os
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
    assert len(scenes) == 140, f"Expected 140 shot scenes, got {len(scenes)}"

    from pipeline import build_video
    assert build_video._plate_resolution_for_mode("draft") == "480p"
    assert build_video._plate_resolution_for_mode("preview") == "720p"
    assert build_video._plate_resolution_for_mode("1080p") == "1080p"
    assert build_video._plate_resolution_for_mode("facebook-1080p60") == "1080p"
    assert build_video._plate_resolution_for_mode("master") == "4k"
    assert build_video._plate_resolution_for_mode("4k") == "4k"
    assert build_video._plate_resolution_for_mode("8k") == "8k"
    assert build_video._plate_resolution_for_mode("youtube-8k60") == "8k"
    assert build_video._plate_resolution_for_mode("master", profile="facebook-1080p60") == "1080p"
    assert build_video._plate_resolution_for_mode("master", profile="youtube-8k60") == "8k"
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


# ---------------------------------------------------------------------------
# 5. Wave 30B: FFmpeg Export, Gemini TTS Audio Mastering & Build Compute
# ---------------------------------------------------------------------------

def test_wave30b_export_profile_qc_constrained_vbr_and_delivery_concat():
    # Clean low-bitrate Manim vector 8K60 BT.2100-3 HDR encode (12 Mbps), 8K60 SDR, and 1080p60 (3 Mbps) must PASS
    def _mk_probe(
        width: int,
        height: int,
        level: int,
        bitrate_mbps: float,
        *,
        hdr: bool = False,
        color_transfer: str | None = None,
        color_range: str = "tv",
        a_dur: float = 60.01,
    ):
        trc = color_transfer or ("smpte2084" if hdr else "bt709")
        return {
            "streams": [
                {
                    "codec_type": "video",
                    "codec_name": "hevc" if hdr else "h264",
                    "codec_tag_string": "hvc1" if hdr else "avc1",
                    "profile": "Main 10" if hdr else "High",
                    "level": level,
                    "width": width, "height": height, "avg_frame_rate": "60/1", "r_frame_rate": "60/1",
                    "pix_fmt": "yuv420p10le" if hdr else "yuv420p",
                    "field_order": "progressive", "color_range": color_range,
                    "color_space": "bt2020nc" if hdr else "bt709",
                    "color_primaries": "bt2020" if hdr else "bt709",
                    "color_transfer": trc,
                    "bit_rate": str(int(bitrate_mbps * 1_000_000)), "duration": "60.0",
                },
                {
                    "codec_type": "audio", "codec_name": "aac", "profile": "LC",
                    "sample_rate": "48000", "channels": 2, "duration": f"{a_dur:.3f}",
                },
            ],
            "format": {"duration": "60.0", "bit_rate": str(int((bitrate_mbps + 0.384) * 1_000_000))},
        }

    from pipeline import qc_core

    ok_container = {"fast_start": True, "edit_list": False}
    ok_keyframes = {"max_gop_frames": 120, "keyframe_indices": [0, 120, 240]}
    _, res_8k = qc_core.evaluate_export_encoding(
        _mk_probe(7680, 4320, 186, 12.0, hdr=True), profile="youtube-8k60",
        keyframe_info=ok_keyframes, container_info=ok_container,
    )
    assert res_8k["ok"], f"Expected clean low-bitrate 8K60 BT.2100-3 HDR encode to pass: {res_8k['violations']}"

    _, res_8k_hlg = qc_core.evaluate_export_encoding(
        _mk_probe(7680, 4320, 186, 12.0, hdr=True, color_transfer="arib-std-b67"), profile="youtube-8k60",
        keyframe_info=ok_keyframes, container_info=ok_container,
    )
    assert res_8k_hlg["ok"], f"Expected 8K60 BT.2100-3 HLG encode to pass: {res_8k_hlg['violations']}"

    _, res_8k_sdr = qc_core.evaluate_export_encoding(
        _mk_probe(7680, 4320, 62, 12.0, hdr=False), profile="youtube-8k60-sdr",
        keyframe_info=ok_keyframes, container_info=ok_container,
    )
    assert res_8k_sdr["ok"], f"Expected optional 8K60 SDR fallback encode to pass: {res_8k_sdr['violations']}"

    _, res_1080 = qc_core.evaluate_export_encoding(
        _mk_probe(1920, 1080, 42, 3.0, hdr=False), profile="facebook-1080p60",
        keyframe_info=ok_keyframes, container_info=ok_container,
    )
    assert res_1080["ok"], f"Expected clean low-bitrate 1080p60 SDR encode to pass: {res_1080['violations']}"

    # Corrupted/under-floor (<2 Mbps for 8K60), over-ceiling (>330 Mbps), pc color_range, or A/V drift must FAIL
    _, res_160 = qc_core.evaluate_export_encoding(
        _mk_probe(7680, 4320, 186, 160.0, hdr=True), profile="youtube-8k60",
        keyframe_info=ok_keyframes, container_info=ok_container,
    )
    assert res_160["ok"], f"Expected 160 Mbps 8K60 HDR encode to pass 2026 330 Mbps ceiling: {res_160['violations']}"
    assert not qc_core.evaluate_export_encoding(_mk_probe(7680, 4320, 186, 0.4, hdr=True), profile="youtube-8k60")[1]["ok"]
    assert not qc_core.evaluate_export_encoding(_mk_probe(7680, 4320, 186, 350.0, hdr=True), profile="youtube-8k60")[1]["ok"]
    # Missing codec_tag_string must FAIL strict hvc1 enforcement on youtube-8k60
    no_tag_probe = _mk_probe(7680, 4320, 186, 12.0, hdr=True)
    no_tag_probe["streams"][0].pop("codec_tag_string", None)
    _, res_no_tag = qc_core.evaluate_export_encoding(
        no_tag_probe, profile="youtube-8k60", keyframe_info=ok_keyframes, container_info=ok_container,
    )
    assert not res_no_tag["ok"] and any("video_tag" in v for v in res_no_tag["violations"])

    _, res_pc = qc_core.evaluate_export_encoding(_mk_probe(7680, 4320, 186, 12.0, hdr=True, color_range="pc"), profile="youtube-8k60")
    assert not res_pc["ok"] and any("color_range" in v for v in res_pc["violations"])
    _, res_drift = qc_core.evaluate_export_encoding(_mk_probe(7680, 4320, 186, 12.0, hdr=True, a_dur=62.02), profile="youtube-8k60")
    assert not res_drift["ok"] and any("av_parity" in v or "duration" in v for v in res_drift["violations"])

    # Export command ALWAYS includes -shortest when audio is muxed, even with explicit video_duration
    cmd = audio_master.build_export_profile_cmd(
        "in.mp4", "out.mp4", "facebook-1080p60",
        audio_path="voice.wav", video_duration=10.0, audio_duration=12.02,
    )
    assert "-shortest" in cmd

    # Delivery concat command enforces closed 2s GOP, CABAC, limited-range BT.709, +faststart, no editlist
    concat_cmd = audio_master.build_concat_chapters_cmd(
        ["ch01.mp4", "ch02.mp4"], "final.mp4", durations=[10.0, 12.0], delivery=True, fps=60,
    )
    cmd_str = " ".join(concat_cmd)
    assert "-use_editlist 0" in cmd_str
    assert "+faststart+negative_cts_offsets" in cmd_str
    assert "+cgop-ildct-ilme" in cmd_str
    assert "open-gop=0" in cmd_str
    assert "-color_range tv" in cmd_str
    assert "-bsf:v" in cmd_str and "h264_metadata=" in cmd_str and "video_full_range_flag=0" in cmd_str
    with pytest.raises(ValueError, match="option injection"):
        audio_master.build_concat_chapters_cmd(["-bad.mp4"], "final.mp4", durations=[5.0])


def test_wave30b_audio_mastering_mla_pcm_silent_and_short_stem(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    fake_ln_json = json.dumps({
        "input_i": "-17.5", "input_tp": "-1.8", "input_lra": "5.5",
        "input_thresh": "-27.5", "target_offset": "0.3",
    })

    # 1. MLA export with tts_mastering=True must run strictly 2 loudnorm passes (both with and without M&E)
    voice = tmp_path / "voice.wav"
    me = tmp_path / "me.wav"
    voice.write_bytes(b"RIFF\x24\x00\x00\x00WAVE")
    me.write_bytes(b"RIFF\x24\x00\x00\x00WAVE")
    for me_arg in (None, me):
        ln_calls: list[list[str]] = []

        def _fake_mla_run(argv, **_kw):
            if any("loudnorm=" in str(a) for a in argv):
                ln_calls.append(list(argv))
            return subprocess.CompletedProcess(argv, 0, stdout="10.0\n", stderr=fake_ln_json)

        monkeypatch.setattr(audio_master.subprocess, "run", _fake_mla_run)
        monkeypatch.setattr(audio_master, "ffmpeg_supports_soxr", lambda *_a, **_kw: False)
        out_m4a = tmp_path / f"mla_{'me' if me_arg else 'solo'}.m4a"
        audio_master.export_mla_audio_track(
            voice, out_m4a, me_stem_path=me_arg, tts_mastering=True,
        )
        assert len(ln_calls) == 2, f"Expected 2 loudnorm passes for MLA (me={bool(me_arg)}), got {len(ln_calls)}"
        assert any("highpass=f=80" in str(a) for a in ln_calls[0])

    # 2. Raw .pcm + tension_ducking=True wraps .pcm to WAV cleanly before ducking (no exit 183)
    vid = tmp_path / "master_in.mp4"
    vid.write_bytes(b"mp4")
    raw_pcm = tmp_path / "gemini_voice.pcm"
    raw_pcm.write_bytes(b"\x00\x00" * 2400)
    music = tmp_path / "bed.wav"
    music.write_bytes(b"RIFF\x24\x00\x00\x00WAVE")
    seen_cmds: list[list[str]] = []

    def _fake_fin_run(argv, **_kw):
        seen_cmds.append(list(argv))
        return subprocess.CompletedProcess(argv, 0, stdout="10.0\n", stderr=fake_ln_json)

    monkeypatch.setattr(audio_master.subprocess, "run", _fake_fin_run)
    monkeypatch.setattr(
        audio_master, "probe_media",
        lambda *_a, **_kw: {
            "duration": 10.0, "pix_fmt": "yuv420p", "color_space": "bt709",
            "video": {"width": 1920, "height": 1080, "fps": 60.0, "color_space": "bt709", "pix_fmt": "yuv420p"},
            "format": {"duration": "10.0"},
        },
    )
    monkeypatch.setattr(audio_master, "probe_media_duration", lambda *_a, **_kw: 10.0)
    monkeypatch.setattr(audio_master, "ffmpeg_supports_soxr", lambda *_a, **_kw: False)
    audio_master.finalize_master(
        video_path=vid, voice_path=raw_pcm, out_path=tmp_path / "master.mp4",
        music_path=music, tension_ducking=True, voice_pcm=True,
    )
    duck_cmds = [c for c in seen_cmds if any("sidechaincompress" in str(a) for a in c)]
    assert duck_cmds and all(str(raw_pcm) not in c for c in duck_cmds)
    assert any(any(str(a).endswith(".wav") and "voice" in str(a) for a in c) for c in duck_cmds)

    direct_duck = audio_master.build_dynamic_ducked_mix_cmd(raw_pcm, tmp_path / "d.wav", music_path=music, duration=10.0)
    assert "-f" in direct_duck and "s16le" in direct_duck and "24000" in direct_duck

    # 3. Silent track loudnorm measurement returns deterministic non-crashing result
    for bad_stderr in (
        json.dumps({"input_i": "-inf", "input_tp": "-inf", "input_lra": "0.0", "input_thresh": "-inf"}),
        json.dumps({"input_i": "N/A", "input_tp": "nan"}),
        "ffmpeg stderr with no json block",
    ):
        monkeypatch.setattr(
            audio_master.subprocess, "run",
            lambda argv, _s=bad_stderr, **_kw: subprocess.CompletedProcess(argv, 0, stdout="", stderr=_s),
        )
        m = audio_master.measure_loudness(voice)
        assert m["is_silent"] is True and m["finite"] is False and m["within_target"] is False

    # 4. Short stem (< 3.0s) pads to 3.1s during Pass 1 & Pass 2 loudnorm and trims back to exact duration
    short_cmds: list[list[str]] = []
    monkeypatch.setattr(
        audio_master.subprocess, "run",
        lambda argv, **_kw: (short_cmds.append(list(argv)) or subprocess.CompletedProcess(argv, 0, stdout="", stderr=fake_ln_json)),
    )
    audio_master._render_dialogue_stem(
        voice, tmp_path / "short_stem.wav", duration=1.2, lufs=-14.0, tp=-1.0, timeout=30.0, use_soxr=False,
    )
    assert len(short_cmds) == 2
    assert any("apad=whole_dur=3.100000" in str(a) for a in short_cmds[0])
    assert any("apad=whole_dur=3.100000" in str(a) and "atrim=0:1.200000,asetpts=PTS-STARTPTS" in str(a) for a in short_cmds[1])


def test_wave30b_build_video_cli_chapters_two_cover_and_makefile(tmp_path: Path):
    # 1. Canonical 14 concise Arabic chapter titles match metadata_seo.md
    seo_text = (EPISODE_DIR / "metadata_seo.md").read_text(encoding="utf-8")
    seo_titles = re.findall(r"^-\s+`\d{2}:\d{2}`\s+(.+)$", seo_text, flags=re.MULTILINE)
    assert len(seo_titles) == 14
    ep_titles = [ch.title_ar for ch in episode.load_episode_plugin("iraq-digital-govt", repo_root=REPO_ROOT).chapters]
    assert ep_titles == seo_titles

    # 2. Strict two-cover rule in discover_default_package_files (ignores youtube_upload.jpg / extras)
    ep_dir = tmp_path / "videos" / "demo-ep"
    thumbs = ep_dir / "thumbnails"
    thumbs.mkdir(parents=True)
    for name in ("youtube_4k.png", "facebook_1080p.png", "youtube_upload.jpg", "extra_cover.png"):
        (thumbs / name).write_bytes(b"img")
    found = build_video.discover_default_package_files(repo_root=tmp_path, episode="demo-ep")
    thumb_names = [p.name for p in found if p.parent == thumbs]
    assert thumb_names == ["youtube_4k.png", "facebook_1080p.png"]

    # 3. build_video.py CLI accepts --tts-mastering and --voice-pcm in --dry-run
    dry = subprocess.run(
        [
            sys.executable, "-m", "pipeline.build_video",
            "--master", "--profile", "facebook-1080p60",
            "--tts-mastering", "--voice-pcm", "--dry-run",
        ],
        cwd=str(REPO_ROOT),
        capture_output=True, text=True, check=False, timeout=30,
    )
    assert dry.returncode == 0, dry.stderr
    dry_json = json.loads(dry.stdout)
    assert dry_json["tts_mastering"] is True and dry_json["voice_pcm"] is True

    # 4. Makefile has no stale template/ or Variant B text and forwards TTS_MASTERING & VOICE_PCM
    mk = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
    assert "template/" not in mk and "Variant B" not in mk
    assert "TTS_MASTERING" in mk and "VOICE_PCM" in mk


def test_wave30h_audio_containment_cli_parity_stereo_wav_and_mezzanine_isolation(tmp_path: Path, monkeypatch):
    """Wave 30H: fixes for insights 9fdb508d (containment, CLI parity, stereo WAV) and b1c05d39 (4K/8K mezzanine)."""
    import argparse
    import wave

    # 1. Raw PCM voice_pcm=True must NEVER disable base_dir containment on output, music, stems, or SFX
    sandbox = tmp_path / "sandbox"
    outside = tmp_path / "outside"
    sandbox.mkdir()
    outside.mkdir()
    vid = sandbox / "video.mp4"
    vid.write_bytes(b"vid")
    raw_pcm = sandbox / "voice.pcm"
    raw_pcm.write_bytes(b"\x00\x00" * 2400)
    in_music = sandbox / "music.wav"
    in_music.write_bytes(b"mus")
    out_ok = sandbox / "master.mp4"
    out_escape = outside / "escape.mp4"
    music_escape = outside / "escape_music.wav"
    music_escape.write_bytes(b"mus")
    sfx_escape = outside / "escape_sfx.wav"
    sfx_escape.write_bytes(b"sfx")
    tl_escape = sandbox / "timeline.json"
    tl_escape.write_text(json.dumps({"sounds": [{"file": str(sfx_escape), "time": 1.0}]}), encoding="utf-8")

    with pytest.raises(ValueError, match="outside allowed base directory"):
        audio_master.finalize_master(
            video_path=vid, voice_path=raw_pcm, out_path=out_escape,
            voice_pcm=True, base_dir=sandbox,
        )
    with pytest.raises(ValueError, match="outside allowed base directory"):
        audio_master.finalize_master(
            video_path=vid, voice_path=raw_pcm, out_path=out_ok,
            music_path=music_escape, voice_pcm=True, base_dir=sandbox,
        )
    with pytest.raises(ValueError, match="outside allowed base directory"):
        audio_master.finalize_master(
            video_path=vid, voice_path=raw_pcm, out_path=out_ok,
            export_stems_dir=outside / "stems", voice_pcm=True, base_dir=sandbox,
        )
    with pytest.raises(ValueError, match="outside allowed base directory"):
        audio_master.finalize_master(
            video_path=vid, voice_path=raw_pcm, out_path=out_ok,
            music_path=in_music, timeline_path=tl_escape, voice_pcm=True, base_dir=sandbox,
        )

    # 2. build_arg_parser() finalize CLI parity (build_finalize_cmd pruned in Wave 31A)
    assert not hasattr(audio_master, "build_finalize_cmd")
    parser = audio_master.build_arg_parser()
    parsed = parser.parse_args([
        "finalize",
        "--video", str(vid),
        "--voice", str(raw_pcm),
        "--out", str(out_ok),
        "--music", str(in_music),
        "--timeline", str(tl_escape),
        "--profile", "facebook-1080p60",
        "--codec", "h264",
        "--crf", "18",
        "--preset", "slow",
        "--tolerance-frames", "3",
        "--base-dir", str(sandbox.resolve()),
        "--tts-mastering",
        "--voice-pcm",
        "--export-stems-dir", str(sandbox / "stems"),
    ])
    assert parsed.command == "finalize"
    assert parsed.codec == "h264"
    assert parsed.crf == 18
    assert parsed.preset == "slow"
    assert parsed.tolerance_frames == 3
    assert parsed.base_dir == sandbox.resolve()
    assert parsed.export_stems_dir == sandbox / "stems"
    assert parsed.tts_mastering is True
    assert parsed.voice_pcm is True

    # 3. Already-mixed stereo WAV is passed as standard WAV, NOT wrapped as mono raw PCM
    mixed_wav = sandbox / "mixed_stereo.wav"
    with wave.open(str(mixed_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(48000)
        wf.writeframes(b"\x00\x00\x00\x00" * 4800)
    assert audio_master._is_riff_wav_file(mixed_wav) is True
    assert audio_master._is_riff_wav_file(raw_pcm) is False

    seen_export_cmds: list[list[str]] = []

    def _fake_export_run(argv, **_kw):
        seen_export_cmds.append(list(argv))
        return subprocess.CompletedProcess(argv, 0, stdout="1.0\n", stderr="")

    monkeypatch.setattr(audio_master.subprocess, "run", _fake_export_run)
    monkeypatch.setattr(audio_master, "probe_media_duration", lambda *_a, **_kw: 1.0)
    audio_master.export_for_profile(
        vid,
        sandbox / "fb_out.mp4",
        "facebook-1080p60",
        audio_path=mixed_wav,
        voice_pcm=True,
        apply_loudnorm=False,
    )
    assert seen_export_cmds
    assert any(str(mixed_wav) in c for c in seen_export_cmds)
    assert not any("s16le" in c for c in seen_export_cmds)

    # build_video._handle_profile_export omits voice_pcm when profile audio is mixed stereo WAV
    captured_export_kwargs: dict = {}

    def _fake_export_for_profile(*_a, **kwargs):
        captured_export_kwargs.update(kwargs)
        return {"ok": True}

    monkeypatch.setattr(build_video.audio_master, "export_for_profile", _fake_export_for_profile)
    prof_args = argparse.Namespace(
        profile="facebook-1080p60",
        video=str(vid),
        out=str(sandbox / "fb_profile.mp4"),
        voice=str(raw_pcm),
        two_pass=False,
        tts_mastering=False,
        voice_pcm=True,
    )
    ctx_profile = {
        "ep_dist_dir": sandbox,
        "ep_stem": "test_ep",
        "produced_video": vid,
        "produced_has_audio": False,
        "profile_audio_override": mixed_wav,
        "profile_audio_is_mixed_wav": True,
        "temp_intermediates": [],
    }
    build_video._handle_profile_export(prof_args, argparse.ArgumentParser(), ctx_profile)
    assert not captured_export_kwargs.get("voice_pcm", False)
    assert captured_export_kwargs["audio_path"] == mixed_wav

    # 4. Separate 4K vs 8K mezzanine filenames in build_video and Makefile
    mez_4k_ffv1 = build_video.resolve_mezzanine_path(sandbox, "iraq_digital_govt", mode="master", mezzanine_codec="ffv1")
    mez_8k_ffv1 = build_video.resolve_mezzanine_path(sandbox, "iraq_digital_govt", mode="master-8k", mezzanine_codec="ffv1")
    mez_4k_prores = build_video.resolve_mezzanine_path(sandbox, "iraq_digital_govt", mode="master", mezzanine_codec="prores")
    mez_8k_prores = build_video.resolve_mezzanine_path(sandbox, "iraq_digital_govt", mode="master-8k", mezzanine_codec="prores")
    assert mez_4k_ffv1.name == "iraq_digital_govt_master_mezzanine_4k.mkv"
    assert mez_8k_ffv1.name == "iraq_digital_govt_master_mezzanine_8k.mkv"
    assert mez_4k_prores.name == "iraq_digital_govt_master_mezzanine_4k.mov"
    assert mez_8k_prores.name == "iraq_digital_govt_master_mezzanine_8k.mov"
    assert mez_4k_ffv1 != mez_8k_ffv1

    mk = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
    assert "_master_mezzanine_8k" in mk and "_master_mezzanine_4k" in mk


def test_wave32c_deterministic_caption_compiler_and_metadata_parity(tmp_path: Path):
    """Wave 32C: deterministic segment compilation, no fuzzy fallback, evergreen & metadata parity."""
    import importlib
    import json
    import re

    from pipeline import localization_and_publish as loc
    from pipeline import qc_local

    ep_dir = REPO_ROOT / "videos" / "iraq-digital-govt"
    segments_path = ep_dir / "script_segments.json"
    script_path = ep_dir / "script-round36.txt"
    assert segments_path.is_file()
    assert not (ep_dir / "script_ar_iq_v1.md").exists(), "Duplicate script_ar_iq_v1.md must be removed"

    # 1. Deterministic dry-run into tmp_path
    manifest = loc.load_script_segments(segments_path)
    ar_cues, en_cues, cue_rows = loc.compile_bilingual_captions_from_segments(manifest)
    assert len(ar_cues) == 403 and len(en_cues) == 403 and len(cue_rows) == 403
    assert sum(1 for seg in manifest["segments"] if seg.get("kind") == "sdh") == 5
    assert sum(1 for c in ar_cues if "[" in c.text and "]" in c.text) == 5
    assert all(a.start_srt == e.start_srt and a.end_srt == e.end_srt for a, e in zip(ar_cues, en_cues))
    assert loc.EN_MAX_CPS == 17.0 and loc.AR_MAX_CPS == 17.0

    out_ar_srt = tmp_path / "captions.ar.srt"
    out_en_srt = tmp_path / "captions.en.srt"
    out_ar_vtt = tmp_path / "captions.ar.vtt"
    out_en_vtt = tmp_path / "captions.en.vtt"
    out_ar_srt.write_text(loc.format_srt(ar_cues), encoding="utf-8")
    out_en_srt.write_text(loc.format_srt(en_cues), encoding="utf-8")
    out_ar_vtt.write_text(loc.format_vtt(ar_cues), encoding="utf-8")
    out_en_vtt.write_text(loc.format_vtt(en_cues), encoding="utf-8")

    compiled_script = loc.compile_script_from_segments(manifest)
    assert compiled_script == script_path.read_text(encoding="utf-8")
    assert out_ar_srt.read_text(encoding="utf-8") == (ep_dir / "captions" / "captions.ar.srt").read_text(encoding="utf-8")
    assert out_en_srt.read_text(encoding="utf-8") == (ep_dir / "captions" / "captions.en.srt").read_text(encoding="utf-8")
    assert "\u200f" in out_ar_srt.read_text(encoding="utf-8")
    assert out_ar_vtt.read_text(encoding="utf-8").startswith("WEBVTT")
    assert out_en_vtt.read_text(encoding="utf-8").startswith("WEBVTT")

    # 2. Hard-fail on unmatched Arabic cue (zero fuzzy Jaccard fallback)
    assert not hasattr(loc, "_EVERGREEN_EN_BY_AR_KEY_PAIRS")
    assert not hasattr(loc, "_CUE_TOKEN_INDEX_CACHE")
    fake_cue = loc.SubtitleCue(
        index=1,
        start_srt="00:00:00,000",
        end_srt="00:00:02,000",
        text="\u200fنص عربي غير موجود إطلاقاً في القائمة\u200f",
    )
    with pytest.raises(ValueError):
        loc.translate_cues_to_english([fake_cue], cue_map={})

    # 3. Evergreen & dialect parity across script_segments.json and episode_config.py
    ep_cfg = importlib.import_module("videos.iraq-digital-govt.episode_config")
    assert not hasattr(ep_cfg, "CANONICAL_EN_BY_AR_KEY_PAIRS")

    raw_segments = segments_path.read_text(encoding="utf-8")
    assert "غوغل" not in raw_segments
    assert "كوكل" in raw_segments
    assert "الدفع بواسطة كي أو غيرها" in raw_segments
    assert "بوابة كي" not in raw_segments
    assert not re.search(r"(?<!ال)دفع بواسطة كي", raw_segments)
    for pat in qc_local._PREMATURE_PROMISE_PATTERNS:
        assert not re.search(pat, raw_segments), f"Future-date promise matched in script_segments.json: {pat}"

    # 4. Mobile title_en parity (<= 60 chars) across all 4 sources + YouTube tags <= 500 chars
    ep_json = json.loads((ep_dir / "episode.json").read_text(encoding="utf-8"))
    loc_manifest = json.loads((ep_dir / "localization_manifest.json").read_text(encoding="utf-8"))
    meta_md = (ep_dir / "metadata_seo.md").read_text(encoding="utf-8")
    expected_title_en = "Iraq's Digital Economy Ministry: Iraq Pass or App Fees?"
    assert len(expected_title_en) <= 60
    assert ep_json["title_en"] == expected_title_en
    assert ep_cfg.LOCALIZED_TITLE_EN == expected_title_en
    assert loc_manifest["localized_title"] == expected_title_en
    assert expected_title_en in meta_md

    # Verify YouTube tags line in metadata_seo.md (backtick-wrapped comma-separated tags)
    tags_match = re.search(r"`([^`\n]*Iraq Digital Economy Ministry[^`\n]*)`", meta_md)
    assert tags_match, "YouTube Tags line not found in metadata_seo.md"
    tags_line = tags_match.group(1).strip()
    assert len(tags_line) <= 500
    for required_tag in ("Stripe", "PayPal", "الذكاء الاصطناعي", "الأمن السيبراني", "مركز البيانات الوطني"):
        assert required_tag in tags_line, f"Missing SEO tag: {required_tag}"
    assert "غوغل" not in tags_line


def test_wave34a_media_selector_gates_audio_consolidation_and_episode_decoupling():
    """Wave 34A: 4K+1.25 media selector gates, currency denylist, canonical loudnorm/captions, and episode JSON decoupling."""
    from pipeline import audio_master, captions, media_selector, package_delivery
    from plan import sources_tool

    # 1. Media selector strict native 8K manifest floor + 1.25 aspect floor + foreign currency denylist
    assert media_selector.MIN_MANIFEST_NATIVE_WIDTH == 7680
    assert media_selector.MIN_MANIFEST_NATIVE_HEIGHT == 4320
    assert media_selector.MIN_REMOTE_ASPECT >= 1.25
    assert any("benjamin franklin" in s for s in media_selector.EDITORIAL_DENYLIST_SUBSTRINGS)
    assert any("100 dollar bill" in s for s in media_selector.EDITORIAL_DENYLIST_SUBSTRINGS)
    assert any(rx.search("stack of $100 bills") for rx in media_selector.EDITORIAL_DENYLIST_REGEXES)

    # 2. Episode-scoped JSON decoupling for media_themes.json and sources_config.json
    ep_dir = REPO_ROOT / "videos" / "iraq-digital-govt"
    assert (ep_dir / "media_themes.json").is_file()
    assert (ep_dir / "sources_config.json").is_file()
    themes = media_selector.load_episode_theme_library()
    assert len(themes) >= 150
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


def test_wave34g_tts_mastering_no_triple_loudnorm_stems_pcm_and_stereo_mla(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Wave 34G: eliminate triple loudnorm & silence clipping, fix short SFX stems, CLI raw PCM, and stereo WAV MLA."""
    import argparse
    import shutil
    import wave

    def _write_wav(path: Path, *, channels: int = 2, rate: int = 48000, seconds: float = 1.0, silent: bool = True) -> None:
        n_frames = int(rate * seconds)
        with wave.open(str(path), "wb") as wf:
            wf.setnchannels(channels)
            wf.setsampwidth(2)
            wf.setframerate(rate)
            if silent:
                wf.writeframes(b"\x00\x00" * (n_frames * channels))
            else:
                import math
                import struct
                samples = [int(12000 * math.sin(2.0 * math.pi * 440.0 * i / rate)) for i in range(n_frames)]
                if channels == 2:
                    data = struct.pack(f"<{n_frames * 2}h", *[s for s in samples for _ in (0, 1)])
                else:
                    data = struct.pack(f"<{n_frames}h", *samples)
                wf.writeframes(data)

    # (a) Both mix builders must omit loudnorm when tts_mastering=True (strictly 2-pass loudnorm total, no triple pass)
    voice_wav = tmp_path / "voice.wav"
    music_wav = tmp_path / "music.wav"
    _write_wav(voice_wav, channels=1, rate=24000, seconds=1.0, silent=True)
    _write_wav(music_wav, channels=2, rate=48000, seconds=1.0, silent=True)

    has_soxr = audio_master.ffmpeg_supports_soxr()
    expected_resampler = "resampler=soxr" if has_soxr else "aresample=48000"

    mix_cmd = audio_master.build_mix_cmd(
        voice_wav, [], music_wav, -26.0, 3.0, tmp_path / "mix.wav", tts_mastering=True, use_soxr=has_soxr,
    )
    mix_fg = mix_cmd[mix_cmd.index("-filter_complex") + 1]
    assert "highpass=f=80" in mix_fg and expected_resampler in mix_fg
    assert "loudnorm=" not in mix_fg, f"build_mix_cmd must not run a 3rd loudnorm pass: {mix_fg}"

    duck_cmd = audio_master.build_dynamic_ducked_mix_cmd(
        voice_wav, tmp_path / "duck.wav", duration=3.0, music_path=music_wav, tts_mastering=True, use_soxr=has_soxr,
    )
    duck_fg = duck_cmd[duck_cmd.index("-filter_complex") + 1]
    assert "highpass=f=80" in duck_fg and expected_resampler in duck_fg
    assert "loudnorm=" not in duck_fg, f"build_dynamic_ducked_mix_cmd must not run a 3rd loudnorm pass: {duck_fg}"

    # Stereo RIFF WAV with voice_pcm=True must NOT prepend raw s16le flags in build_dynamic_ducked_mix_cmd
    stereo_wav = tmp_path / "stereo_48k.wav"
    _write_wav(stereo_wav, channels=2, rate=48000, seconds=1.0, silent=False)
    duck_stereo = audio_master.build_dynamic_ducked_mix_cmd(
        stereo_wav, tmp_path / "duck_stereo.wav", duration=2.0, voice_pcm=True,
    )
    assert "-f" not in duck_stereo and "s16le" not in duck_stereo

    # Verify finalize_master runs strictly 2 loudnorm passes (Pass 1 + Pass 2 linear), never 3
    fake_ln_json = json.dumps({
        "input_i": "-17.2", "input_tp": "-1.5", "input_lra": "5.2",
        "input_thresh": "-27.4", "target_offset": "0.2",
    })
    vid = tmp_path / "in.mp4"
    vid.write_bytes(b"mp4")
    sfx_wav = tmp_path / "whoosh.wav"
    audio_master.synthesize_sfx_wav("transition", sfx_wav, sample_rate=48000)
    tl_json = tmp_path / "sfx.json"
    tl_json.write_text(json.dumps({"sounds": [{"t": 0.2, "file": str(sfx_wav), "gain_db": -20.0, "preset": "transition"}]}), encoding="utf-8")

    ln_cmds: list[list[str]] = []

    def _fake_run_finalize(argv, **_kw):
        if any("loudnorm=" in str(a) for a in argv):
            ln_cmds.append(list(argv))
        return subprocess.CompletedProcess(argv, 0, stdout="3.0\n", stderr=fake_ln_json)

    monkeypatch.setattr(audio_master.subprocess, "run", _fake_run_finalize)
    monkeypatch.setattr(audio_master, "_run_cmd", lambda argv, **_kw: _fake_run_finalize(argv))
    monkeypatch.setattr(
        audio_master, "probe_media",
        lambda *_a, **_kw: {
            "duration": 3.0, "pix_fmt": "yuv420p", "color_space": "bt709",
            "video": {"width": 1920, "height": 1080, "fps": 60.0, "color_space": "bt709", "color_range": "tv", "pix_fmt": "yuv420p"},
            "format": {"duration": "3.0"},
        },
    )
    monkeypatch.setattr(audio_master, "_probe_audio_duration_safe", lambda *_a, **_kw: 3.0)
    monkeypatch.setattr(audio_master, "ffmpeg_supports_soxr", lambda *_a, **_kw: False)
    audio_master.finalize_master(
        vid, voice_wav, tmp_path / "final.mp4",
        timeline_path=tl_json, music_path=music_wav, tts_mastering=True, tension_ducking=True,
    )
    assert len(ln_cmds) == 2, f"Expected strictly 2 loudnorm passes, got {len(ln_cmds)}"
    assert any("print_format=json" in str(a) for a in ln_cmds[0])
    assert any("linear=true" in str(a) for a in ln_cmds[1])

    # (c) build_video CLI preserves voice_pcm=True across all export_dubbing_stems call sites
    stems_calls: list[dict] = []

    def _fake_export_stems(*_a, **kwargs):
        stems_calls.append(dict(kwargs))
        return {"out_dir": tmp_path / "stems", "manifest_path": tmp_path / "stems" / "stems_manifest.json"}

    monkeypatch.setattr(build_video.audio_master, "export_dubbing_stems", _fake_export_stems)
    monkeypatch.setattr(build_video, "_prepare_profile_audio_mix", lambda *_a, **_kw: stereo_wav)

    ctx_base = {
        "ep_dist_dir": tmp_path,
        "ep_build_dir": tmp_path,
        "ep_stem": "test_ep",
        "ep_slug": "iraq-digital-govt",
        "episode_dir": tmp_path,
        "produced_video": None,
        "produced_has_audio": False,
        "profile_audio_override": None,
        "profile_audio_is_mixed_wav": False,
        "temp_intermediates": [],
    }
    raw_pcm = tmp_path / "voice.pcm"
    raw_pcm.write_bytes(b"\x00\x00" * 2400)

    # Path 1: standalone --export-stems --voice-pcm
    stems_args = argparse.Namespace(
        finalize=False, profile=None, export_stems=True, master=False, render_8k=False,
        voice=str(raw_pcm), video=str(vid), out=None, stems_dir=str(tmp_path / "stems1"),
        timeline=None, music=None, audio_duration=3.0, standard="youtube", codec="h264",
        voice_pcm=True, tts_mastering=False,
    )
    build_video._handle_finalize_and_stems(stems_args, argparse.ArgumentParser(), dict(ctx_base))

    # Path 2: --finalize --profile ... --export-stems --voice-pcm
    fin_prof_args = argparse.Namespace(
        finalize=True, profile="facebook-1080p60", export_stems=True, master=False, render_8k=False,
        voice=str(raw_pcm), video=str(vid), out=None, stems_dir=str(tmp_path / "stems2"),
        timeline=None, music=None, audio_duration=None, standard="youtube", codec="h264",
        voice_pcm=True, tts_mastering=True,
    )
    build_video._handle_finalize_and_stems(fin_prof_args, argparse.ArgumentParser(), dict(ctx_base))
    assert len(stems_calls) == 2 and all(c.get("voice_pcm") is True for c in stems_calls)

    # (d) export_mla_audio_track accepts stereo 48 kHz WAV cleanly even when voice_pcm=True
    mla_cmds: list[list[str]] = []

    def _fake_mla_run(argv, **_kw):
        mla_cmds.append(list(argv))
        return subprocess.CompletedProcess(argv, 0, stdout="1.0\n", stderr=fake_ln_json)

    monkeypatch.setattr(audio_master.subprocess, "run", _fake_mla_run)
    mla_res = audio_master.export_mla_audio_track(
        stereo_wav, tmp_path / "mla_en.m4a", dub_lang="en", voice_pcm=True, tts_mastering=True,
    )
    assert mla_res["two_pass_loudnorm"] is True
    assert any(str(stereo_wav) in c for c in mla_cmds)

    # Live FFmpeg verification when ffmpeg/ffprobe are available:
    # (a2) digital silence finalize does not clip > 0 dBTP; (b) short SFX cues with asplit produce exact stem duration
    if shutil.which("ffmpeg") and shutil.which("ffprobe"):
        monkeypatch.undo()
        real_vid = tmp_path / "real_vid.mp4"
        real_out = tmp_path / "real_silent_out.mp4"
        subprocess.run(
            ["ffmpeg", "-y", "-f", "lavfi", "-i", "color=c=black:s=320x180:r=30:d=2", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(real_vid)],
            check=True, capture_output=True, timeout=30,
        )
        audio_master.finalize_master(real_vid, voice_wav, real_out, tts_mastering=True)
        loud = audio_master.measure_loudness(real_out)
        assert loud["is_silent"] is True or float(loud["true_peak_dbtp"]) <= -1.0

        tone_voice = tmp_path / "tone_voice.wav"
        tone_music = tmp_path / "tone_music.wav"
        _write_wav(tone_voice, channels=2, rate=48000, seconds=4.0, silent=False)
        _write_wav(tone_music, channels=2, rate=48000, seconds=4.0, silent=False)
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


def test_wave34g_bt709_color_range_concat_qc_and_publish_enforcement(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Wave 34G: BT.709 color_range conversion in chapter concat and strict tv-only enforcement in QC & publish."""
    from pipeline import localization_and_publish as loc
    from pipeline import qc_local

    # 1. build_concat_chapters_cmd explicitly converts full-range (pc) BT.709 -> tv for both delivery and mezzanine
    cmd_deliv = audio_master.build_concat_chapters_cmd(
        ["ch1.mp4", "ch2.mp4"], "out.mp4", durations=[5.0, 5.0],
        delivery=True, input_color_space="bt709", input_color_range="pc",
    )
    fg_deliv = cmd_deliv[cmd_deliv.index("-filter_complex") + 1]
    assert "in_range=full:out_color_matrix=bt709:out_range=tv" in fg_deliv
    assert "range=tv" in fg_deliv

    cmd_mezz = audio_master.build_concat_chapters_cmd(
        ["ch1.mp4"], "mezz.mkv", mezzanine_codec="ffv1",
        delivery=False, input_color_space="bt709", input_color_range="pc",
    )
    vf_mezz = cmd_mezz[cmd_mezz.index("-vf") + 1]
    assert "in_range=full:out_color_matrix=bt709:out_range=tv" in vf_mezz

    # concat_chapters_mezzanine probes both color_space and color_range and passes them to build_concat_chapters_cmd
    captured_cmd: list[str] = []
    monkeypatch.setattr(
        audio_master, "probe_media",
        lambda *_a, **_kw: {"video": {"color_space": "bt709", "color_range": "pc"}},
    )
    monkeypatch.setattr(
        audio_master.subprocess, "run",
        lambda argv, **_kw: (captured_cmd.extend(argv) or subprocess.CompletedProcess(argv, 0, stdout="", stderr="")),
    )
    audio_master.concat_chapters_mezzanine([tmp_path / "ch1.mp4"], tmp_path / "out_cat.mp4", delivery=True)
    assert any("in_range=full:out_color_matrix=bt709:out_range=tv" in str(a) for a in captured_cmd)

    # 2. qc_local.evaluate_export_media fails on missing, unknown, and pc color_range (only 'tv' passes)
    def _mk_probe(color_range, *, hdr: bool = False):
        v_stream = {
            "codec_type": "video",
            "codec_name": "hevc" if hdr else "h264",
            "codec_tag_string": "hvc1" if hdr else "avc1",
            "profile": "Main 10" if hdr else "High",
            "level": 186 if hdr else 62,
            "width": 7680, "height": 4320, "r_frame_rate": "60/1", "avg_frame_rate": "60/1",
            "pix_fmt": "yuv420p10le" if hdr else "yuv420p",
            "field_order": "progressive",
            "color_space": "bt2020nc" if hdr else "bt709",
            "color_primaries": "bt2020" if hdr else "bt709",
            "color_transfer": "smpte2084" if hdr else "bt709",
            "bit_rate": "25000000", "duration": "60.0",
        }
        if color_range is not None:
            v_stream["color_range"] = color_range
        return {
            "streams": [
                v_stream,
                {"codec_type": "audio", "codec_name": "aac", "profile": "LC", "sample_rate": "48000", "channels": 2, "duration": "60.0"},
            ],
            "format": {"duration": "60.0", "bit_rate": "25400000"},
        }

    for bad_cr in (None, "", "unknown", "pc"):
        res_hdr = qc_local.evaluate_export_media(_mk_probe(bad_cr, hdr=True), profile="youtube-8k60")
        assert res_hdr["ok"] is False, f"evaluate_export_media must reject HDR color_range={bad_cr!r}"
        assert res_hdr["checks"]["color_range"]["ok"] is False
        res_sdr = qc_local.evaluate_export_media(_mk_probe(bad_cr, hdr=False), profile="youtube-8k60-sdr")
        assert res_sdr["ok"] is False and res_sdr["checks"]["color_range"]["ok"] is False
    ok_hdr = qc_local.evaluate_export_media(_mk_probe("tv", hdr=True), profile="youtube-8k60")
    assert ok_hdr["ok"] is True and ok_hdr["checks"]["color_range"]["ok"] is True and ok_hdr["checks"]["color_bt2100_3"]["ok"] is True
    ok_sdr = qc_local.evaluate_export_media(_mk_probe("tv", hdr=False), profile="youtube-8k60-sdr")
    assert ok_sdr["ok"] is True and ok_sdr["checks"]["color_range"]["ok"] is True

    # 3. localization_and_publish.verify_master_export fails on missing, unknown, and pc color_range
    dummy_mp4 = tmp_path / "master_8k.mp4"
    dummy_mp4.write_bytes(b"mp4")
    for bad_cr in (None, "", "unknown", "pc"):
        monkeypatch.setattr(
            loc.subprocess, "run",
            lambda argv, _cr=bad_cr, **_kw: subprocess.CompletedProcess(argv, 0, stdout=json.dumps(_mk_probe(_cr)), stderr=""),
        )
        rep = loc.verify_master_export(dummy_mp4, profile="youtube-8k60")
        assert rep["passed"] is False, f"verify_master_export must reject color_range={bad_cr!r}"
        assert rep["checks"]["color_bt709"]["ok"] is False
    monkeypatch.setattr(
        loc.subprocess, "run",
        lambda argv, **_kw: subprocess.CompletedProcess(argv, 0, stdout=json.dumps(_mk_probe("tv")), stderr=""),
    )
    rep_ok = loc.verify_master_export(dummy_mp4, profile="youtube-8k60")
    assert rep_ok["passed"] is True and rep_ok["checks"]["color_bt709"]["ok"] is True
    assert rep_ok["checks"]["color_bt709"]["color_range"] == "tv"


def test_wave34g2_bt2100_3_hdr_mastering_and_empirical_ffmpeg_encode(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Wave 34G-2: ITU-R BT.2100-3 HDR mastering (zscale + 10-bit libx265) vs Facebook BT.709 SDR."""
    # 1. Profile contract: YouTube 8K60 defaults to ITU-R BT.2100-3 HDR; Facebook 1080p60 stays SDR BT.709
    yt_pq = audio_master.get_export_profile("youtube-8k60")
    assert yt_pq["color_standard"] == "ITU-R BT.2100-3"
    assert yt_pq["hdr"] is True
    assert yt_pq["video_codec"] == "libx265"
    assert yt_pq["pix_fmt"] == "yuv420p10le"
    assert yt_pq["color_primaries"] == "bt2020"
    assert yt_pq["color_space"] == "bt2020nc"
    assert yt_pq["color_trc"] == "smpte2084"
    assert yt_pq["color_range"] == "tv"

    yt_hlg = audio_master.get_export_profile("youtube-8k60", hdr_transfer="hlg")
    assert yt_hlg["color_trc"] == "arib-std-b67"

    fb = audio_master.get_export_profile("facebook-1080p60")
    assert fb["hdr"] is False and fb["video_codec"] == "libx264" and fb["pix_fmt"] == "yuv420p"
    assert fb["color_primaries"] == "bt709" and fb["color_space"] == "bt709" and fb["color_trc"] == "bt709"

    # 2. Genuine zscale color-managed command (PQ & HLG) — never fake metadata re-tagging
    cmd_pq = audio_master.build_export_profile_cmd(
        "in.mp4", "out_hdr.mp4", "youtube-8k60",
        input_color_space="bt709", input_color_range="pc",
    )
    vf_pq = cmd_pq[cmd_pq.index("-vf") + 1]
    assert "zscale=" in vf_pq and "rin=full" in vf_pq and "p=bt2020:t=smpte2084:m=bt2020nc:r=limited:c=topleft:npl=203" in vf_pq
    assert "format=yuv420p10le" in vf_pq
    assert cmd_pq[cmd_pq.index("-c:v") + 1] == "libx265"
    assert cmd_pq[cmd_pq.index("-profile:v") + 1] == "main10"
    assert cmd_pq[cmd_pq.index("-tag:v") + 1] == "hvc1"
    x265_pq = cmd_pq[cmd_pq.index("-x265-params") + 1]
    assert "hdr10=1" in x265_pq and "master-display=" in x265_pq and "max-cll=" in x265_pq
    assert "chromaloc=2" in x265_pq and "aud=1" in x265_pq
    assert "colorprim=bt2020" in x265_pq and "transfer=smpte2084" in x265_pq and "colormatrix=bt2020nc" in x265_pq

    cmd_hlg = audio_master.build_export_profile_cmd(
        "in.mp4", "out_hlg.mp4", "youtube-8k60", hdr_transfer="hlg",
        input_color_space="bt709", input_color_range="tv",
    )
    vf_hlg = cmd_hlg[cmd_hlg.index("-vf") + 1]
    assert "zscale=" in vf_hlg and "t=arib-std-b67" in vf_hlg
    x265_hlg = cmd_hlg[cmd_hlg.index("-x265-params") + 1]
    assert "transfer=arib-std-b67" in x265_hlg and "hdr10=1" not in x265_hlg

    # 3. Refuse fake metadata re-tagging if zscale or libx265 is missing
    dummy_in = tmp_path / "in.mp4"
    dummy_in.write_bytes(b"mp4")
    with monkeypatch.context() as mp:
        mp.setattr(audio_master, "ffmpeg_supports_zscale", lambda **_kw: False)
        with pytest.raises(RuntimeError, match="zscale"):
            audio_master.export_for_profile(dummy_in, tmp_path / "no_zscale.mp4", "youtube-8k60")
    with monkeypatch.context() as mp:
        mp.setattr(audio_master, "ffmpeg_supports_zscale", lambda **_kw: True)
        mp.setattr(audio_master, "ffmpeg_supports_libx265", lambda **_kw: False)
        with pytest.raises(RuntimeError, match="libx265"):
            audio_master.export_for_profile(dummy_in, tmp_path / "no_x265.mp4", "youtube-8k60")

    # 4. Empirical 1-second FFmpeg encode + ffprobe verification (BT.2100-3 PQ, BT.2100-3 HLG, Facebook BT.709 SDR)
    import shutil
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe") and audio_master.ffmpeg_supports_zscale() and audio_master.ffmpeg_supports_libx265()):
        pytest.skip("FFmpeg with zscale + libx265 required for empirical HDR encode verification")

    def _run_ffmpeg(cmd: list[str], *, timeout: int = 60) -> None:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        assert proc.returncode == 0, f"ffmpeg failed (rc={proc.returncode}):\n{proc.stderr}"

    src_sdr = tmp_path / "src_bt709.mp4"
    _run_ffmpeg(
        [
            "ffmpeg", "-hide_banner", "-y",
            "-f", "lavfi", "-i", "testsrc2=s=320x180:r=60:d=1",
            "-f", "lavfi", "-i", "sine=f=440:r=48000:d=1",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
            "-c:a", "aac", "-ar", "48000", "-ac", "2", "-shortest", str(src_sdr),
        ],
        timeout=30,
    )

    # Encode 1s BT.2100-3 PQ (scaled to 320x180 for fast test speed while exercising exact zscale + libx265 pipeline)
    vf_hdr_pq = audio_master._build_video_filter_chain(
        width=320, height=180, fps=60, pix_fmt="yuv420p10le",
        input_color_space="bt709", input_color_range="tv", hdr=True, target_color_trc="smpte2084",
    )
    out_pq = tmp_path / "out_bt2100_pq.mp4"
    v_args_pq = audio_master._build_x265_video_args(preset="ultrafast", gop_frames=120, spec=yt_pq, crf=28)
    _run_ffmpeg(
        [
            "ffmpeg", "-hide_banner", "-y", "-i", str(src_sdr),
            "-vf", vf_hdr_pq, *v_args_pq, "-pix_fmt", "yuv420p10le", *audio_master.BT2100_3_PQ_COLOR_FLAGS,
            "-c:a", "aac", "-profile:a", "aac_low", "-ar", "48000", "-ac", "2",
            "-use_editlist", "0", "-movflags", "+faststart+negative_cts_offsets", "-shortest", str(out_pq),
        ],
        timeout=60,
    )
    probe_pq = json.loads(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(out_pq)],
            text=True, timeout=15,
        )
    )
    v_pq = next(s for s in probe_pq["streams"] if s["codec_type"] == "video")
    assert v_pq["codec_name"] == "hevc"
    assert v_pq["profile"] == "Main 10"
    assert v_pq["pix_fmt"] == "yuv420p10le"
    assert v_pq["color_primaries"] == "bt2020"
    assert v_pq["color_space"] == "bt2020nc"
    assert v_pq["color_transfer"] == "smpte2084"
    assert v_pq["color_range"] == "tv"
    assert v_pq["field_order"] == "progressive"

    # Verify SMPTE ST 2086 static mastering display & content light level SEI metadata on PQ bitstream
    from pipeline import qc_core
    hdr_side_data = qc_core.probe_frame0_hdr_side_data(out_pq)
    sd_types = [str(s.get("side_data_type") or "").lower() for s in hdr_side_data]
    assert any("mastering display" in t for t in sd_types)
    assert any("content light level" in t for t in sd_types)

    # Verify explicit optimal stack & excluded standards (IMF SMPTE ST 2067-204 & ADM ITU-R BS.2076-3 excluded)
    assert "SMPTE ST 2067-204" in audio_master.EXCLUDED_DELIVERY_STANDARDS
    assert "ITU-R BS.2076-3" in audio_master.EXCLUDED_DELIVERY_STANDARDS
    assert audio_master.OPTIMAL_MASTERING_STACK["youtube_8k60"]["static_metadata_standard"] == "SMPTE ST 2086"
    assert audio_master.OPTIMAL_MASTERING_STACK["audio"]["loudness_lufs"] == -14.0
    assert audio_master.OPTIMAL_MASTERING_STACK["audio"]["true_peak_dbtp"] == -1.0
    assert audio_master.DUBBING_STEM_SAMPLE_RATE == 48000 and audio_master.DUBBING_STEM_BIT_DEPTH == 24

    # Encode 1s BT.2100-3 HLG
    vf_hdr_hlg = audio_master._build_video_filter_chain(
        width=320, height=180, fps=60, pix_fmt="yuv420p10le",
        input_color_space="bt709", input_color_range="tv", hdr=True, target_color_trc="arib-std-b67",
    )
    out_hlg = tmp_path / "out_bt2100_hlg.mp4"
    v_args_hlg = audio_master._build_x265_video_args(preset="ultrafast", gop_frames=120, spec=yt_hlg, crf=28)
    _run_ffmpeg(
        [
            "ffmpeg", "-hide_banner", "-y", "-i", str(src_sdr),
            "-vf", vf_hdr_hlg, *v_args_hlg, "-pix_fmt", "yuv420p10le", *audio_master.BT2100_3_HLG_COLOR_FLAGS,
            "-c:a", "aac", "-profile:a", "aac_low", "-ar", "48000", "-ac", "2",
            "-use_editlist", "0", "-movflags", "+faststart+negative_cts_offsets", "-shortest", str(out_hlg),
        ],
        timeout=60,
    )
    probe_hlg = json.loads(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(out_hlg)],
            text=True, timeout=15,
        )
    )
    v_hlg = next(s for s in probe_hlg["streams"] if s["codec_type"] == "video")
    assert v_hlg["codec_name"] == "hevc" and v_hlg["profile"] == "Main 10" and v_hlg["pix_fmt"] == "yuv420p10le"
    assert v_hlg["color_primaries"] == "bt2020" and v_hlg["color_space"] == "bt2020nc"
    assert v_hlg["color_transfer"] == "arib-std-b67" and v_hlg["color_range"] == "tv"

    # Derive 1s Facebook BT.709 8-bit SDR directly from the BT.2100-3 PQ HDR master via color-managed tonemap
    vf_fb_tonemap = audio_master._build_video_filter_chain(
        width=320, height=180, fps=60, pix_fmt="yuv420p",
        input_color_space="bt2020nc", input_color_primaries="bt2020",
        input_color_transfer="smpte2084", input_color_range="tv", hdr=False,
    )
    assert "zscale=" in vf_fb_tonemap and "tonemap=tonemap=hable" in vf_fb_tonemap and "t=bt709:m=bt709:r=limited" in vf_fb_tonemap
    out_fb = tmp_path / "out_fb_sdr_tonemapped.mp4"
    v_args_fb = audio_master._build_x264_video_args(preset="veryfast", gop_frames=120, spec=fb, crf=24)
    _run_ffmpeg(
        [
            "ffmpeg", "-hide_banner", "-y", "-i", str(out_pq),
            "-vf", vf_fb_tonemap, *v_args_fb, "-pix_fmt", "yuv420p", *audio_master.BT709_COLOR_FLAGS,
            "-c:a", "aac", "-profile:a", "aac_low", "-ar", "48000", "-ac", "2",
            "-use_editlist", "0", "-movflags", "+faststart+negative_cts_offsets", "-shortest", str(out_fb),
        ],
        timeout=60,
    )
    probe_fb = json.loads(
        subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(out_fb)],
            text=True, timeout=15,
        )
    )
    v_fb = next(s for s in probe_fb["streams"] if s["codec_type"] == "video")
    assert v_fb["codec_name"] == "h264"
    assert v_fb["profile"] == "High"
    assert v_fb["level"] == 42
    assert v_fb["pix_fmt"] == "yuv420p"
    assert v_fb["color_primaries"] == "bt709"
    assert v_fb["color_space"] == "bt709"
    assert v_fb["color_transfer"] == "bt709"
    assert v_fb["color_range"] == "tv"
    assert v_fb["field_order"] == "progressive"

    # End-to-end QC verification on the empirical PQ HDR and tone-mapped Facebook SDR bitstreams
    from pipeline import qc_local
    pq_sd = qc_local._probe_export_hdr_side_data(out_pq)
    qc_pq = qc_local.evaluate_export_media(probe_pq, hdr_side_data=pq_sd, profile="youtube", check_bitrate=False)
    assert qc_pq["checks"]["pix_fmt"]["ok"] is True
    assert qc_pq["checks"]["color_bt2100_3"]["ok"] is True
    assert qc_pq["checks"]["color_range"]["ok"] is True
    assert qc_pq["checks"]["hdr_smpte_st_2086"]["ok"] is True

    qc_fb = qc_local.evaluate_export_media(probe_fb, profile="facebook", check_bitrate=False)
    assert qc_fb["checks"]["video_codec"]["ok"] is True
    assert qc_fb["checks"]["video_profile"]["ok"] is True
    assert qc_fb["checks"]["video_level"]["ok"] is True
    assert qc_fb["checks"]["pix_fmt"]["ok"] is True
    assert qc_fb["checks"]["color_bt709"]["ok"] is True
    assert qc_fb["checks"]["color_range"]["ok"] is True


def test_wave34g2_modern_production_standards_hevc_ttml_and_stack(tmp_path):
    """Verify Wave 34G-2/34I/31A modern production standards: H.265 / HEVC Main 10 (libx265)
    BT.2100-3 HDR for YouTube 8K60 upload, H.264 High@L4.2 for Facebook 1080p60 SDR,
    expanded OPTIMAL_MASTERING_STACK, and YouTube-compatible TTML 1.0 readiness."""
    from pipeline import build_video, captions, qc_local

    # 1. Expanded OPTIMAL_MASTERING_STACK covers all 4 modern standards pillars
    stack = audio_master.OPTIMAL_MASTERING_STACK
    assert stack["youtube_8k60"]["preferred_codecs"] == ("hevc",)
    assert stack["youtube_8k60"]["upload_codec"] == "hevc"
    assert stack["youtube_8k60"]["upload_encoder"] == "libx265"
    assert stack["youtube_8k60"]["codec_hevc"] == "libx265"
    assert "prores" in str(stack["youtube_8k60"]["optional_mezzanine_codec"]).lower()
    assert stack["facebook_1080p60"]["upload_codec"] == "h264"
    assert stack["facebook_1080p60"]["upload_encoder"] == "libx264"
    assert stack["facebook_1080p60"]["profile"] == "High"
    assert stack["facebook_1080p60"]["level"] == "4.2"
    assert stack["facebook_1080p60"]["bitrate_mbps_range"] == (10, 12)
    assert stack["images"]["clips_format"] == "PNG"
    assert stack["images"]["thumbnails_format"] == "PNG"
    assert stack["images"]["youtube_thumbnail_size"] == (3840, 2160)
    assert stack["images"]["facebook_thumbnail_size"] == (1920, 1080)
    assert stack["contrast_and_safe_zones"]["wcag_2_2_aa_min_ratio"] == 4.5
    assert stack["contrast_and_safe_zones"]["apca_body_min_lc"] == 60.0
    assert stack["contrast_and_safe_zones"]["apca_large_title_min_lc"] == 45.0
    assert stack["contrast_and_safe_zones"]["safe_margin_standards"] == ("EBU R95", "SMPTE ST 2046-1")
    assert stack["contrast_and_safe_zones"]["safe_width_frac"] == 0.80
    assert stack["audio"]["loudness_standards"] == ("ITU-R BS.1770-6", "EBU R128")
    assert stack["audio"]["speech_to_sfx_standard"] == "WCAG 2.2 SC 1.4.7"
    assert stack["audio"]["min_speech_to_sfx_separation_db"] == 20.0
    assert stack["captions"]["formats"] == ("SRT", "WebVTT", "TTML 1.0")
    assert stack["captions"]["ttml_ready"] is True
    assert stack["captions"]["ttml_version"] == "TTML 1.0"

    # 2. Canonical YouTube 8K60 H.265/HEVC Main 10 profile + unsupported codec rejection
    hevc_spec = audio_master.get_export_profile("youtube-8k60")
    assert hevc_spec["video_codec"] == "libx265"
    assert hevc_spec["codec_name"] == "hevc"
    assert hevc_spec["video_tag"] == "hvc1"
    assert hevc_spec["pix_fmt"] == "yuv420p10le"
    assert hevc_spec["color_standard"] == audio_master.BT2100_3_STANDARD
    assert audio_master.get_export_profile("youtube-h265")["name"] == "youtube-8k60"
    assert build_video._plate_resolution_for_mode("preview", profile="youtube-8k60") == "8k"
    with pytest.raises(ValueError, match="Unsupported video_codec"):
        audio_master.get_export_profile("youtube-8k60", video_codec="av1")
    with pytest.raises(ValueError):
        audio_master.get_export_profile("youtube-8k60-av1")

    cmd_hevc = audio_master.build_export_profile_cmd(
        tmp_path / "in.mp4", tmp_path / "out_hevc.mp4", "youtube-8k60",
        has_audio=False, input_color_space="bt709", input_color_range="tv",
    )
    cmd_hevc_str = " ".join(cmd_hevc)
    assert "-c:v libx265" in cmd_hevc_str
    assert "-tag:v hvc1" in cmd_hevc_str
    assert "master-display=" in cmd_hevc_str
    assert "max-cll=1000,400" in cmd_hevc_str
    assert "zscale=" in cmd_hevc_str

    # 3. Canonical Facebook 1080p60 SDR H.264 High@L4.2 profile
    fb_spec = audio_master.get_export_profile("facebook-1080p60")
    assert fb_spec["video_codec"] == "libx264"
    assert fb_spec["codec_name"] == "h264"
    assert fb_spec["ffprobe_profile"] == "High"
    assert fb_spec["video_level"] == "4.2"
    assert fb_spec["pix_fmt"] == "yuv420p"
    assert fb_spec["video_bitrate_mbps"] == 10 and fb_spec["maxrate_mbps"] == 12
    cmd_fb = audio_master.build_export_profile_cmd(
        tmp_path / "in.mp4", tmp_path / "out_fb.mp4", "facebook-1080p60",
        has_audio=False, input_color_space="bt709", input_color_range="tv",
    )
    cmd_fb_str = " ".join(cmd_fb)
    assert "-c:v libx264" in cmd_fb_str

    # 4. YouTube-compatible TTML 1.0 XML readiness with explicit RTL BiDi isolates & language-aware fonts
    cues = [
        {"start": 0.0, "end": 2.5, "lines": ["التحول الرقمي 2026 في العراق"]},
        {"start": 2.7, "end": 5.0, "lines": ["نظام الدفع الإلكتروني ISO 20022"]},
    ]
    ttml_path = captions.write_ttml(cues, tmp_path / "captions.ar.ttml", language="ar")
    xml_text = ttml_path.read_text(encoding="utf-8")
    assert captions.TTML_1_0_NAMESPACE in xml_text
    assert 'tts:direction="rtl"' in xml_text
    assert 'tts:fontFamily="Noto Kufi Arabic, sans-serif"' in xml_text
    assert captions.RLM in xml_text and captions.LRI in xml_text and captions.PDI in xml_text
    ttml_qc = qc_local.validate_ttml_xml(xml_text, require_rtl_marks=True)
    assert ttml_qc["ok"] is True and ttml_qc["cue_count"] == 2 and ttml_qc["ttml_version"] == "TTML 1.0"
    bad_xml = captions.render_ttml_xml(cues, language="ar", apply_rtl=False)
    assert qc_local.validate_ttml_xml(bad_xml, require_rtl_marks=True)["ok"] is False

    en_xml = captions.render_ttml_xml([{"start": 0.0, "end": 2.0, "lines": ["Digital Iraq 2026"]}], language="en")
    assert 'tts:direction="ltr"' in en_xml
    assert 'Noto Kufi Arabic' not in en_xml
    assert 'Inter' in en_xml
    assert qc_local.validate_ttml_xml(en_xml, require_rtl_marks=False)["ok"] is True


def test_draft_and_experimental_nextgen_media_standards_headless(tmp_path, monkeypatch):
    """Headless-safe regression tests for ACES 2.0 / BT.2100-3 zscale labeling, SMPTE ST 2094-40,
    VVC (H.266 / libvvenc), JXL/AVIF experimental still formats (keeping PNG for clips/thumbnails),
    YouTube Opus / Eclipsa Audio readiness (keeping AAC-LC 48 kHz baseline), and W3C TTML 1.0."""
    from pipeline import build_video, captions, qc_local

    # 1. Upgraded OPTIMAL_MASTERING_STACK covers verified 2026 standards
    stack = audio_master.OPTIMAL_MASTERING_STACK
    assert "ACES 2.0" in stack["youtube_8k60"]["color_management_target"]
    assert stack["youtube_8k60"]["dynamic_metadata_standard"] == "SMPTE ST 2094-40"
    assert stack["youtube_8k60"]["codec_vvc_experimental"] == "libvvenc"
    assert stack["images"]["clips_format"] == "PNG"
    assert stack["images"]["thumbnails_format"] == "PNG"
    assert stack["images"]["experimental_formats"] == ("JXL", "AVIF")
    assert stack["contrast_and_safe_zones"]["wcag_3_0_working_draft"] is True
    assert stack["contrast_and_safe_zones"]["apca_fluent_body_min_lc"] == 75.0
    assert stack["audio"]["delivery_codec"] == "AAC-LC 48 kHz"
    assert "Opus" in stack["audio"]["youtube_verified_codecs"]
    assert any("Eclipsa Audio" in c for c in stack["audio"]["youtube_verified_codecs"])
    assert stack["captions"]["ttml_version"] == "TTML 1.0"
    assert stack["captions"]["ttml_namespace"] == "http://www.w3.org/ns/ttml"

    # 2. ACES 2.0 Output Transform hook + honestly labeled zscale BT.2100-3 PQ / BT.709 SDR fallback
    aces_hdr_fb = build_video.resolve_aces2_color_transform(target="hdr_pq")
    assert aces_hdr_fb["standard"] == "ACES 2.0 Output Transform"
    assert aces_hdr_fb["active_transform"] == "ITU-R BT.2100-3 zscale"
    assert aces_hdr_fb["is_aces2_active"] is False
    assert aces_hdr_fb["fallback_used"] is True
    assert "zscale=" in aces_hdr_fb["ffmpeg_filter"] and "smpte2084" in aces_hdr_fb["ffmpeg_filter"]
    aces_sdr_fb = build_video.resolve_aces2_color_transform(target="sdr_bt709")
    assert aces_sdr_fb["fallback_used"] is True
    assert "tonemap=tonemap=hable" in aces_sdr_fb["ffmpeg_filter"]
    fake_lut = tmp_path / "aces2_output.cube"
    fake_lut.write_text("# ACES 2.0 LUT placeholder\n", encoding="utf-8")
    aces_lut = build_video.resolve_aces2_color_transform(target="hdr_pq", aces2_lut_path=fake_lut)
    assert aces_lut["fallback_used"] is False and aces_lut["backend"] == "lut3d_aces2"
    assert aces_lut["is_aces2_active"] is True

    # 3. SMPTE ST 2094-40 dynamic HDR metadata x265 argument wiring
    dyn_json = tmp_path / "hdr10plus_st2094_40.json"
    dyn_json.write_text("{}", encoding="utf-8")
    x265_spec = audio_master.get_export_profile("youtube-8k60")
    x265_spec["hdr_dynamic_metadata_file"] = str(dyn_json)
    x265_args = audio_master._build_x265_video_args(preset="slow", gop_frames=120, spec=x265_spec)
    assert any("dhdr10-info=" in tok for tok in x265_args)

    # 4. VVC (H.266 / libvvenc) experimental profile readiness
    vvc_spec = audio_master.get_export_profile("youtube-8k60-vvc")
    assert vvc_spec["video_codec"] == "libvvenc" and vvc_spec["codec_name"] == "vvc" and vvc_spec["experimental"] is True
    assert vvc_spec["fallback_profile"] == "youtube-8k60"
    assert vvc_spec["fallback_codecs"] == ("libx265",)
    assert audio_master.get_export_profile("youtube-8k60", video_codec="vvc")["name"] == "youtube-8k60-vvc"
    assert build_video._plate_resolution_for_mode("preview", profile="youtube-8k60-vvc") == "8k"
    cmd_vvc = audio_master.build_export_profile_cmd(
        tmp_path / "in.mp4", tmp_path / "out_vvc.mp4", "youtube-8k60-vvc",
        has_audio=False, input_color_space="bt709", input_color_range="tv",
    )
    assert "-c:v" in cmd_vvc and cmd_vvc[cmd_vvc.index("-c:v") + 1] == "libvvenc"

    # 4b. localization_and_publish.verify_master_export accepts HEVC Main 10 YouTube 8K60 HDR and rejects unsupported codecs
    dummy_media = tmp_path / "master.mp4"
    dummy_media.write_bytes(b"mp4")
    yt_hevc_probe = {
        "streams": [
            {
                "codec_type": "video", "codec_name": "hevc", "codec_tag_string": "hvc1",
                "profile": "Main 10", "width": 7680, "height": 4320,
                "r_frame_rate": "60/1", "avg_frame_rate": "60/1",
                "color_space": "bt2020nc", "color_primaries": "bt2020",
                "color_transfer": "smpte2084", "color_range": "tv",
            },
            {"codec_type": "audio", "codec_name": "aac", "sample_rate": "48000"},
        ],
        "format": {"tags": {}},
    }
    monkeypatch.setattr(
        lap.subprocess, "run",
        lambda argv, **_kw: subprocess.CompletedProcess(argv, 0, stdout=json.dumps(yt_hevc_probe), stderr=""),
    )
    rep_yt_hevc = lap.verify_master_export(dummy_media, profile="auto")
    assert rep_yt_hevc["passed"] is True and rep_yt_hevc["profile"] == "youtube-8k60"
    assert rep_yt_hevc["checks"]["color_bt2100_3"]["ok"] is True

    yt_av1_probe = {
        "streams": [
            {
                "codec_type": "video", "codec_name": "av1", "codec_tag_string": "av01",
                "profile": "Main", "width": 7680, "height": 4320,
                "r_frame_rate": "60/1", "avg_frame_rate": "60/1",
                "color_space": "bt2020nc", "color_primaries": "bt2020",
                "color_transfer": "smpte2084", "color_range": "tv",
            },
            {"codec_type": "audio", "codec_name": "aac", "sample_rate": "48000"},
        ],
        "format": {"tags": {}},
    }
    monkeypatch.setattr(
        lap.subprocess, "run",
        lambda argv, **_kw: subprocess.CompletedProcess(argv, 0, stdout=json.dumps(yt_av1_probe), stderr=""),
    )
    rep_yt_av1 = lap.verify_master_export(dummy_media, profile="youtube-8k60")
    assert rep_yt_av1["passed"] is False and rep_yt_av1["checks"]["video_codec"]["ok"] is False

    # 6. Verified YouTube audio codec readiness (AAC-LC 48 kHz stereo baseline + Opus / Eclipsa Audio IAMF)
    aud_none = audio_master.detect_youtube_audio_codec_readiness(which_fn=lambda _b: None)
    assert aud_none["canonical_delivery_codec"] == "AAC-LC 48 kHz"
    assert aud_none["canonical_delivery_bitrate"] == "384k"
    assert aud_none["multichannel_stems_required"] is False
    assert aud_none["mandatory_platform_fallback"] == "AAC-LC 48 kHz"
    assert not hasattr(audio_master, "resolve_delivery_audio_codec")
    assert not hasattr(audio_master, "detect_" + "xhe_" + "aac_support")

    # 7. W3C TTML 1.0 XML emission with explicit RTL BiDi isolates & language-aware fonts
    assert captions.TTML_1_0_NAMESPACE == "http://www.w3.org/ns/ttml"
    cues = [{"start": 0.0, "end": 2.4, "lines": ["المعيار W3C TTML 1.0 في 2026"]}]
    xml_ttml = captions.render_ttml_xml(cues, language="ar")
    assert "http://www.w3.org/ns/ttml" in xml_ttml
    assert 'tts:unicodeBidi="isolate"' in xml_ttml
    qc_ttml = qc_local.validate_ttml_xml(xml_ttml, require_rtl_marks=True)
    assert qc_ttml["ok"] is True and qc_ttml["ttml_version"] == "TTML 1.0"


def test_wave_a1_hevc_8k60_hdr_c2pa_and_tts_audio_mastering(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Consolidated Wave A1 regression suite: HEVC Main 10 BT.2100-3 finalize/encode routing,
    2026 bitrates & LUT wiring, qc_core HDR/SDR enforcement, verify-master flag, C2PA JUMBF
    inspection/stripping, raw PCM dubbing stems + tts_mastering, single-bed ducking & WCAG
    headroom in build_mix_cmd, and Gemini 3.8 Flash TTS synthesis."""
    import base64
    import struct
    import wave

    from pipeline import build_video, package_delivery, qc_core

    # 1. HEVC Main 10 BT.2100-3 routing across build_encode_cmd, _build_x265_video_args, CLI
    monkeypatch.setattr(audio_master, "probe_media", lambda *_a, **_kw: {"video": {"fps": 60.0}})
    enc_cmd = audio_master.build_encode_cmd(
        tmp_path / "in.mp4", tmp_path / "audio.wav", tmp_path / "enc_hevc.mp4",
        "hevc", 16, "slow", 10.0, profile=None,
    )
    enc_str = " ".join(enc_cmd)
    assert "-c:v libx265" in enc_str and "-profile:v main10" in enc_str and "-tag:v hvc1" in enc_str
    assert "-pix_fmt yuv420p10le" in enc_str and "-color_primaries bt2020" in enc_str
    assert "-color_trc smpte2084" in enc_str and "-tune animation" in enc_str
    assert "deblock=1,1" in enc_str and "hdr10=1" in enc_str and "master-display=" in enc_str and "max-cll=" in enc_str
    assert "chromaloc=2" in enc_str and "aud=1" in enc_str

    parser = audio_master.build_arg_parser()
    fin_args = parser.parse_args(["finalize", "--video", "in.mp4", "--voice", "a.wav", "--out", "out.mp4", "--codec", "hevc"])
    assert fin_args.codec == "hevc"

    # 2. 2026 YouTube 8K60 HDR (150/300/600M) & SDR (120/240/480M) bitrates + baked ACES 2.0 .cube LUT
    yt_hdr = audio_master.EXPORT_PROFILES["youtube-8k60"]
    assert (yt_hdr["video_bitrate"], yt_hdr["maxrate"], yt_hdr["bufsize"]) == ("150M", "300M", "600M")
    assert yt_hdr["qc_max_bitrate_mbps"] == 330.0
    yt_sdr = audio_master.EXPORT_PROFILES["youtube-8k60-sdr"]
    assert (yt_sdr["video_bitrate"], yt_sdr["maxrate"], yt_sdr["bufsize"]) == ("120M", "240M", "480M")
    assert yt_sdr["qc_max_bitrate_mbps"] == 264.0

    cube_lut = tmp_path / "aces2_hdr10.cube"
    cube_lut.write_text("LUT_3D_SIZE 2\n", encoding="utf-8")
    lut_cmd = audio_master.build_export_profile_cmd(
        tmp_path / "in.mp4", tmp_path / "out_lut.mp4", "youtube-8k60",
        has_audio=False, aces2_lut_path=cube_lut,
    )
    vf_lut = lut_cmd[lut_cmd.index("-vf") + 1]
    assert "lut3d=" in vf_lut and "interp=tetrahedral" in vf_lut
    assert "format=gbrpf32le" in vf_lut
    assert vf_lut.index("format=gbrpf32le") < vf_lut.index("lut3d=") < vf_lut.index("t=smpte2084")

    # 2b. build_video exposes --aces2-lut CLI flag and forwards it to export_for_profile
    bv_parser = build_video.build_cli() if hasattr(build_video, "build_cli") else None
    if bv_parser is not None:
        bv_args = bv_parser.parse_args(["--aces2-lut", str(cube_lut)])
        assert bv_args.aces2_lut == str(cube_lut)
    else:
        bv_src = (REPO_ROOT / "pipeline" / "build_video.py").read_text(encoding="utf-8")
        assert '"--aces2-lut"' in bv_src and '"aces2_lut_path"' in bv_src

    # 3. qc_core.evaluate_export_encoding: HEVC Main 10 L6.2 hvc1 + ST 2086 passes; hev1/H.264/BT.709/no ST 2086 fail; Facebook SDR passes
    ok_hevc_probe = {
        "streams": [
            {
                "codec_type": "video", "codec_name": "hevc", "codec_tag_string": "hvc1",
                "profile": "Main 10", "level": 186, "pix_fmt": "yuv420p10le",
                "field_order": "progressive",
                "width": 7680, "height": 4320, "r_frame_rate": "60/1", "avg_frame_rate": "60/1",
                "color_space": "bt2020nc", "color_primaries": "bt2020",
                "color_transfer": "smpte2084", "color_range": "tv",
                "bit_rate": str(150_000_000), "duration": "10.0",
            },
            {"codec_type": "audio", "codec_name": "aac", "profile": "LC", "sample_rate": "48000", "channels": 2, "bit_rate": "384000", "duration": "10.0"},
        ],
        "format": {"duration": "10.0", "bit_rate": str(150_384_000)},
    }
    st2086_sd = [
        {"side_data_type": "Mastering display metadata", "red_x": "34000/50000"},
        {"side_data_type": "Content light level metadata", "max_content": 1000, "max_average": 400},
    ]
    ok_vid = ok_hevc_probe["streams"][0]
    ok_au = ok_hevc_probe["streams"][1]
    _, rep_ok = qc_core.evaluate_export_encoding("youtube-8k60", ok_vid, ok_au, hdr_side_data=st2086_sd)
    assert rep_ok["ok"] is True, f"Unexpected errors for compliant HEVC 8K60 HDR: {rep_ok['violations']}"

    bad_tag_vid = {**ok_vid, "codec_tag_string": "hev1"}
    _, rep_tag = qc_core.evaluate_export_encoding("youtube-8k60", bad_tag_vid, ok_au, hdr_side_data=st2086_sd)
    assert rep_tag["ok"] is False

    bad_bt709_vid = {**ok_vid, "color_primaries": "bt709"}
    _, rep_bt709 = qc_core.evaluate_export_encoding("youtube-8k60", bad_bt709_vid, ok_au, hdr_side_data=st2086_sd)
    assert rep_bt709["ok"] is False

    _, rep_no_sd = qc_core.evaluate_export_encoding("youtube-8k60", ok_vid, ok_au, hdr_side_data=[])
    assert rep_no_sd["ok"] is False

    ok_fb_vid = {
        "codec_type": "video", "codec_name": "h264", "codec_tag_string": "avc1",
        "profile": "High", "level": 42, "pix_fmt": "yuv420p", "field_order": "progressive",
        "width": 1920, "height": 1080, "r_frame_rate": "60/1", "avg_frame_rate": "60/1",
        "color_space": "bt709", "color_primaries": "bt709",
        "color_transfer": "bt709", "color_range": "tv",
        "bit_rate": str(10_000_000), "duration": "10.0",
    }
    _, rep_fb = qc_core.evaluate_export_encoding("facebook-1080p60", ok_fb_vid, ok_au)
    assert rep_fb["ok"] is True, f"Unexpected errors for Facebook 1080p60 SDR: {rep_fb['violations']}"

    # 4. qc_core.evaluate_export_encoding reports hdr_smpte_st_2086, closed_gop_2s, container_faststart, container_no_editlist
    assert not hasattr(audio_master, "verify_export_profile")
    _, ver_res = qc_core.evaluate_export_encoding(
        ok_hevc_probe,
        profile="youtube-8k60",
        hdr_side_data=st2086_sd,
        keyframe_info={"keyframe_indices": [0, 120, 240], "max_gop_frames": 120, "keyframe_count": 3},
        container_info={"fast_start": True, "edit_list": False},
    )
    assert ver_res["ok"] is True, f"evaluate_export_encoding violations: {ver_res['violations']}"
    for key in ("hdr_smpte_st_2086", "gop_interval", "container_fast_start", "container_no_edit_list"):
        assert ver_res["checks"][key]["ok"] is True

    # 5. build_video uses --verify-master (legacy verify_vp9_4k60 / --verify-vp9 purged) & canonical 8K60 checklist key + 600M bufsize
    from pipeline import localization_and_publish as _loc_pub

    loc_cmd = build_video.build_localization_cmd(
        verify_master_video=tmp_path / "master.mp4",
    )
    assert "--verify-master" in loc_cmd and "--verify-vp9" not in loc_cmd
    assert not hasattr(_loc_pub, "verify_vp9_4k60")
    assert not any("--verify-vp9" in opt for act in _loc_pub.build_cli()._actions for opt in act.option_strings)
    cadence_data = json.loads((REPO_ROOT / "videos" / "iraq-digital-govt" / "analytics_cadence.json").read_text(encoding="utf-8"))
    assert "private_upload_8k60_checklist" in cadence_data
    assert "private_upload_vp9_8k60_checklist" not in cadence_data
    assert cadence_data["publishing_cadence"]["long_form"]["export_profiles"]["youtube-8k60"]["bufsize"] == "600M"

    # 6. package_delivery C2PA JUMBF inspection, stripping (default) vs preserve, and manifest c2pa_audit
    png_c2pa = tmp_path / "frame_c2pa.png"
    cabx_data = b"c2pa.claim"
    cabx_chunk = struct.pack(">I", len(cabx_data)) + b"caBX" + cabx_data + struct.pack(">I", 0)
    iend_chunk = struct.pack(">I", 0) + b"IEND" + struct.pack(">I", 0)
    png_c2pa.write_bytes(b"\x89PNG\r\n\x1a\n" + cabx_chunk + iend_chunk)
    assert package_delivery.inspect_c2pa_jumbf(png_c2pa)["has_c2pa"] is True

    out_strip = tmp_path / "pkg_strip"
    package_delivery.main(["--out", str(out_strip), "--allow-missing-masters", "--files", str(png_c2pa)])
    strip_manifest = json.loads((out_strip / "manifest.json").read_text(encoding="utf-8"))
    assert strip_manifest["c2pa_audit"]["policy"] == "strip"
    assert "frame_c2pa.png" in strip_manifest["c2pa_audit"]["stripped_files"]
    assert package_delivery.inspect_c2pa_jumbf(out_strip / "frame_c2pa.png")["has_c2pa"] is False

    out_preserve = tmp_path / "pkg_preserve"
    package_delivery.main(["--out", str(out_preserve), "--allow-missing-masters", "--c2pa-policy", "preserve", "--files", str(png_c2pa)])
    pres_manifest = json.loads((out_preserve / "manifest.json").read_text(encoding="utf-8"))
    assert pres_manifest["c2pa_audit"]["policy"] == "preserve"
    assert "frame_c2pa.png" in pres_manifest["c2pa_audit"]["preserved_files"]
    assert package_delivery.inspect_c2pa_jumbf(out_preserve / "frame_c2pa.png")["has_c2pa"] is True

    # 7. export_dubbing_stems with raw 24 kHz .pcm for BOTH voice_path and dub_voice_path + tts_mastering=True
    import shutil as _shutil

    _has_ffmpeg_tools = bool(_shutil.which("ffprobe") and _shutil.which("ffmpeg"))

    def _fake_ffmpeg_subprocess(argv, **_kw):
        cmd = [str(x) for x in argv]
        prog = Path(cmd[0]).name if cmd else ""
        if prog == "ffprobe":
            if "json" in cmd:
                payload = {
                    "streams": [{
                        "codec_name": audio_master.DUBBING_STEM_CODEC,
                        "sample_rate": str(audio_master.DUBBING_STEM_SAMPLE_RATE),
                        "channels": audio_master.DUBBING_STEM_CHANNELS,
                        "bits_per_raw_sample": str(audio_master.DUBBING_STEM_BIT_DEPTH),
                        "duration": "0.25",
                    }],
                    "format": {"duration": "0.25"},
                }
                return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(payload), stderr="")
            return subprocess.CompletedProcess(cmd, 0, stdout="0.25\n", stderr="")
        if "-f" in cmd and "null" in cmd:
            ln_json = json.dumps({
                "input_i": "-14.0",
                "input_tp": "-1.5",
                "input_lra": "4.0",
                "input_thresh": "-24.0",
                "target_offset": "0.0",
            })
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

    pcm_samples = b"\x00\x02" * 6000  # 0.25s at 24 kHz mono s16le
    raw_ar = tmp_path / "voice_ar.pcm"
    raw_en = tmp_path / "voice_en.pcm"
    raw_ar.write_bytes(pcm_samples)
    raw_en.write_bytes(pcm_samples)
    stems_dir = tmp_path / "stems"
    if _has_ffmpeg_tools:
        stems_res = audio_master.export_dubbing_stems(
            raw_ar,
            stems_dir,
            dub_voice_path=raw_en,
            voice_pcm=True,
            tts_mastering=True,
            base_dir=tmp_path,
        )
    else:
        with monkeypatch.context() as mp:
            mp.setattr(audio_master.subprocess, "run", _fake_ffmpeg_subprocess)
            stems_res = audio_master.export_dubbing_stems(
                raw_ar,
                stems_dir,
                dub_voice_path=raw_en,
                voice_pcm=True,
                tts_mastering=True,
                base_dir=tmp_path,
            )
    assert len(stems_res["stems"]) >= 3
    assert all(Path(p).is_file() for p in stems_res["stems"].values())
    assert any("dub" in k for k in stems_res["stems"])

    # 8. build_mix_cmd enforces WCAG -20 dB headroom + PEAK_LIMITER_FILTER, and finalize_master routes single beds via dynamic ducking
    mix_cmd = audio_master.build_mix_cmd(
        tmp_path / "v.wav", [], tmp_path / "m.wav", -5.0, 10.0, tmp_path / "out.wav",
    )
    mix_fc = mix_cmd[mix_cmd.index("-filter_complex") + 1]
    assert "volume=-20.0dB" in mix_fc and audio_master.PEAK_LIMITER_FILTER in mix_fc

    duck_calls: list[dict] = []
    with monkeypatch.context() as mp:
        mp.setattr(audio_master, "_probe_audio_duration_safe", lambda *_a, **_kw: 5.0)
        mp.setattr(
            audio_master, "build_dynamic_ducked_mix_cmd",
            lambda *a, **kw: (duck_calls.append({"args": a, "kw": kw}) or ["echo", "ok"]),
        )
        mp.setattr(audio_master, "_run_finalize_pipeline", lambda *_a, **_kw: None)
        mp.setattr(audio_master.subprocess, "run", lambda argv, **_kw: subprocess.CompletedProcess(argv, 0, "", ""))
        audio_master.finalize_master(
            tmp_path / "v.mp4", tmp_path / "voice.wav", tmp_path / "final.mp4",
            music_path=tmp_path / "bed.wav", codec="hevc", auto_discover_timeline=False,
        )
    assert len(duck_calls) == 1

    # 9. synthesize_gemini_tts with mocked transport (skips sdh, writes 24 kHz WAV, supports master_48k & CLI)
    seg_file = tmp_path / "script_segments.json"
    seg_file.write_text(json.dumps({
        "segments": [
            {"id": "s1", "kind": "narration", "ar": "مرحبا بالعالم", "en": "Hello world"},
            {"id": "s2", "kind": "sdh", "ar": "[موسيقى]", "en": "[Music]"},
        ]
    }), encoding="utf-8")
    captured_reqs: list[dict] = []

    def _fake_transport(url, payload, headers, timeout):
        captured_reqs.append({"url": url, "payload": payload, "headers": headers})
        return {
            "candidates": [{
                "content": {
                    "parts": [{
                        "inlineData": {
                            "mimeType": "audio/pcm;rate=24000",
                            "data": base64.b64encode(pcm_samples).decode("ascii"),
                        }
                    }]
                }
            }]
        }

    tts_wav = tmp_path / "narration.wav"
    if _has_ffmpeg_tools:
        tts_res = audio_master.synthesize_gemini_tts(
            tts_wav,
            script_segments_path=seg_file,
            language="ar",
            voice_name="Kore",
            master_48k=True,
            base_dir=tmp_path,
            transport=_fake_transport,
        )
    else:
        with monkeypatch.context() as mp:
            mp.setattr(audio_master.subprocess, "run", _fake_ffmpeg_subprocess)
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
    assert "[موسيقى]" not in captured_reqs[0]["payload"]["contents"][0]["parts"][0]["text"]
    assert Path(tts_res["out_wav"]).is_file()
    with wave.open(str(tts_wav), "rb") as wf:
        assert wf.getframerate() == 48000 and wf.getnchannels() == 2 and wf.getsampwidth() in (2, 3)

    tts_cli_args = parser.parse_args([
        "synthesize-tts", "--out", str(tts_wav), "--script-segments", str(seg_file), "--master-48k",
    ])
    assert tts_cli_args.command == "synthesize-tts" and tts_cli_args.master_48k is True


def test_synthesize_gemini_tts_http_size_cap_and_redirect_guard(tmp_path, monkeypatch):
    """Verify synthesize_gemini_tts enforces MAX_GEMINI_TTS_RESPONSE_BYTES and blocks cross-host redirects."""
    assert audio_master.MAX_GEMINI_TTS_RESPONSE_BYTES == 32 * 1024 * 1024

    class _FakeHTTPResponse:
        def __init__(self, body: bytes, final_url: str):
            self._body = body
            self._final_url = final_url
            self.read_limits: list[int | None] = []

        def __enter__(self):
            return self

        def __exit__(self, *_exc):
            return False

        def geturl(self) -> str:
            return self._final_url

        def read(self, amt: int | None = None) -> bytes:
            self.read_limits.append(amt)
            return self._body if amt is None else self._body[:amt]

    # 1. Redirect to untrusted host must be rejected before reading body
    redirect_resp = _FakeHTTPResponse(b"{}", "https://evil.example.com/v1beta/models/x:generateContent")
    monkeypatch.setattr(audio_master.urllib.request, "urlopen", lambda _req, timeout=60.0: redirect_resp)
    with pytest.raises(RuntimeError, match="redirect"):
        audio_master.synthesize_gemini_tts(
            tmp_path / "redir.wav", text="مرحبا", api_key="test-key", base_dir=tmp_path,
        )
    assert redirect_resp.read_limits == []

    # 2. Oversized response (> cap) must read at most cap + 1 bytes and raise RuntimeError
    small_cap = 256
    monkeypatch.setattr(audio_master, "MAX_GEMINI_TTS_RESPONSE_BYTES", small_cap)
    oversized_resp = _FakeHTTPResponse(
        b"x" * (small_cap + 64),
        "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash-tts:generateContent",
    )
    monkeypatch.setattr(audio_master.urllib.request, "urlopen", lambda _req, timeout=60.0: oversized_resp)
    with pytest.raises(RuntimeError, match="size"):
        audio_master.synthesize_gemini_tts(
            tmp_path / "oversize.wav", text="مرحبا", api_key="test-key", base_dir=tmp_path,
        )
    assert oversized_resp.read_limits == [small_cap + 1]


def test_iraq_digital_govt_en_srt_vtt_caption_parity():
    """Verify English SRT and VTT captions have zero 'Pay By Qi' drift and matching 403-cue parity."""
    cap_dir = REPO_ROOT / "videos" / "iraq-digital-govt" / "captions"
    srt_text = (cap_dir / "captions.en.srt").read_text(encoding="utf-8")
    vtt_text = (cap_dir / "captions.en.vtt").read_text(encoding="utf-8")

    assert "Pay By Qi" not in srt_text
    assert "Pay By Qi" not in vtt_text
    assert vtt_text.count("Qi Online") == srt_text.count("Qi Online") >= 6

    srt_cue_count = sum(1 for ln in srt_text.splitlines() if " --> " in ln)
    vtt_cue_count = sum(1 for ln in vtt_text.splitlines() if " --> " in ln)
    assert srt_cue_count == vtt_cue_count == 403


def test_wave31e_b_cadence_bufsize_editorial_drivers_and_chapter_sync(tmp_path: Path):
    """Wave 31E-B: bufsize parity, engagement grammar, unified editorial policy, drivers extraction, and chapter sync."""
    import json
    import shutil

    from pipeline import audio_master, build_video, localization_and_publish as loc
    from plan import sources_tool

    ep_dir = REPO_ROOT / "videos" / "iraq-digital-govt"

    # 1. Cadence bufsize matches audio_master.EXPORT_PROFILES and drift fails both validate_kit and verify_mla_packaging
    cadence_src = ep_dir / "analytics_cadence.json"
    cadence_data = json.loads(cadence_src.read_text(encoding="utf-8"))
    expected_bufsize = audio_master.EXPORT_PROFILES["youtube-8k60"]["bufsize"]
    assert (
        cadence_data["publishing_cadence"]["long_form"]["export_profiles"]["youtube-8k60"]["bufsize"]
        == expected_bufsize
        == "600M"
    )

    drifted_cadence = json.loads(json.dumps(cadence_data))
    drifted_cadence["publishing_cadence"]["long_form"]["export_profiles"]["youtube-8k60"]["bufsize"] = "300M"
    drifted_path = tmp_path / "analytics_cadence_drifted.json"
    drifted_path.write_text(json.dumps(drifted_cadence, ensure_ascii=False, indent=2), encoding="utf-8")

    kit_drift = loc.validate_kit(
        cadence_path=drifted_path,
        engagement_path=ep_dir / "engagement_kit.md",
    )
    assert kit_drift["passed"] is False
    assert any("bufsize" in v for v in kit_drift["errors"]), kit_drift["errors"]

    mla_drift = loc.verify_mla_packaging(
        manifest_path=ep_dir / "localization_manifest.json",
        cadence_path=drifted_path,
    )
    assert mla_drift["passed"] is False
    assert any("bufsize" in v for v in mla_drift["errors"]), mla_drift["errors"]

    # 2. Engagement kit Arabic grammar fix ('حلقة مستقلة مخصصة')
    eng_txt = (ep_dir / "engagement_kit.md").read_text(encoding="utf-8")
    assert "حلقة مستقلة مخصصة" in eng_txt
    assert "حلقة مستقلة مخصص " not in eng_txt

    # 3. Unified editorial policy via enforce_approved_arabic_terminology & _scan_forbidden_strings
    clean_sample = "شركة كوميرس البريطانية وخدمات كوكل و Stripe و PayPal"
    assert loc.enforce_approved_arabic_terminology(clean_sample) == clean_sample
    assert loc._scan_forbidden_strings(clean_sample, "test") == []
    bad_sample = "دفع عبر سترايب وباي بال مع سوبر كي ومنصة ووكوميرس وPayPal — Iraq's future is on the line"
    with pytest.raises(ValueError):
        loc.enforce_approved_arabic_terminology(bad_sample)
    bad_hits = loc._scan_forbidden_strings(bad_sample, "test")
    joined_bad = "\n".join(bad_hits)
    assert "سترايب" in joined_bad or "brand transliteration" in joined_bad.lower()
    assert "WooCommerce" in joined_bad
    assert "وPayPal" in joined_bad or "joined" in joined_bad.lower()
    assert "on the line" in joined_bad or "doom" in joined_bad.lower()

    # 4. Headless _extract_chapter_word_cues resolves all 14 chapters (405 cues total) from consolidated drivers.py
    drivers_path = ep_dir / "chapters" / "drivers.py"
    total_extracted = 0
    for ch_num in range(1, 15):
        cues = build_video._extract_chapter_word_cues(drivers_path, ch_num=ch_num)
        assert len(cues) > 0, f"CH{ch_num:02d}_WORD_CUES extracted empty"
        total_extracted += len(cues)
    assert total_extracted == 405

    # 5. sync_chapters_to_files updates sources_config.json, metadata_seo.md, and all 3 fields in localization_manifest.json
    tmp_ep = tmp_path / "iraq-digital-govt"
    tmp_ep.mkdir()
    for fname in ("sources_config.json", "metadata_seo.md", "localization_manifest.json"):
        shutil.copy2(ep_dir / fname, tmp_ep / fname)
    canonical_chapters = tuple(
        (str(item[0]), str(item[1]))
        for item in json.loads((ep_dir / "sources_config.json").read_text(encoding="utf-8"))["canonical_chapters"]
    )
    ch3_ts = canonical_chapters[2][0]
    # Introduce a deliberate timestamp drift in metadata_seo.md and localization_manifest.json
    meta_copy = (tmp_ep / "metadata_seo.md").read_text(encoding="utf-8").replace(f"`{ch3_ts}`", "`03:20`", 1)
    (tmp_ep / "metadata_seo.md").write_text(meta_copy, encoding="utf-8")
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
    assert f"`{ch3_ts}`" in synced_meta and "`03:20`" not in synced_meta
    synced_man = json.loads((tmp_ep / "localization_manifest.json").read_text(encoding="utf-8"))
    assert synced_man["chapters"][2]["timestamp"] == ch3_ts
    assert synced_man["chapters_en"][2]["timestamp"] == ch3_ts
    assert f"{ch3_ts} " in synced_man["chapters_en_text"]
    assert "03:20 " not in synced_man["chapters_en_text"]










