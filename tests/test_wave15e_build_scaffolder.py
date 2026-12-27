"""Wave 15E verification suite:
- Multi-episode scaffolder & Makefile / template/Makefile alignment
- Multi-episode --episode scoping & --resume isolation in pipeline/build_video.py
- Headless --align without Manim installed
- Incremental --watch target discovery & stale error cleanup
- --dry-run expansion for --section and --modified-only
- Bare CLI help output
- FFmpeg -fps_mode vfr (replacing deprecated -vsync vfr)
- template/scripts/ helper deduplication & finalize.py broadcast mastering parity
"""
from __future__ import annotations

import ast
import importlib
import json
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_SCRIPTS = REPO_ROOT / "template" / "scripts"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(TEMPLATE_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(TEMPLATE_SCRIPTS))

from pipeline import build_video


def _create_mini_episode(
    root: Path,
    slug: str,
    *,
    chapter_nums: tuple[int, ...] = (1, 2),
) -> Path:
    ep_dir = root / "videos" / slug
    ch_dir = ep_dir / "chapters"
    ch_dir.mkdir(parents=True, exist_ok=True)
    (ep_dir / "images").mkdir(parents=True, exist_ok=True)
    (ep_dir / "script.txt").write_text(
        "مرحبا بكم في حلقة اختبارية جديدة.\n"
        "اليوم نستعرض بنية الحلقات المتعددة بدقة عالية.\n",
        encoding="utf-8",
    )
    for num in chapter_nums:
        (ch_dir / f"anim{num:02d}_topic.py").write_text(
            f'"""Chapter {num}."""\n'
            f"from manim import Scene\n"
            f'WORD_CUES = [("c{num}.intro", "مرحبا", 0.0), ("c{num}.end", "اليوم", 1.2)]\n'
            f"class Chapter{num:02d}(Scene):\n"
            f"    pass\n",
            encoding="utf-8",
        )
        (ch_dir / f"shots{num:02d}_topic.py").write_text(
            f"class S{num:02d}Alpha(Scene):\n"
            f"    pass\n\n"
            f"class S{num:02d}Beta(Scene):\n"
            f"    pass\n",
            encoding="utf-8",
        )
    return ep_dir


# ===========================================================================
# 1. Multi-Episode Scaffolder & Makefile / template/Makefile Alignment
# ===========================================================================


def test_root_makefile_scaffolds_into_videos_dir(tmp_path: Path) -> None:
    mk = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
    assert "VIDEOS_DIR   ?= videos" in mk
    assert "EPISODES_DIR ?= $(VIDEOS_DIR)" in mk
    assert "episodes/" not in mk
    assert "videos/$(SLUG)" in mk or "videos/\\$$(SLUG)" in mk

    dest = tmp_path / "videos" / "ep_wave15e_test"
    proc = subprocess.run(
        [
            "make",
            "-f",
            str(REPO_ROOT / "Makefile"),
            "new-episode",
            "SLUG=ep_wave15e_test",
            f"DEST={dest}",
        ],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, f"make new-episode failed:\n{proc.stdout}\n{proc.stderr}"
    assert (dest / "chapters").is_dir()
    assert (dest / "images").is_dir()
    assert (dest / "script.txt").is_file()
    assert (dest / "data" / "script_ar.txt").is_file()
    assert (dest / "Makefile").is_file()


def test_template_makefile_clean_and_has_8k60_and_1080p60_targets() -> None:
    tpl_mk = (REPO_ROOT / "template" / "Makefile").read_text(encoding="utf-8")
    # Unused stems variable removed
    assert "STEMS_DIR" not in tpl_mk
    # Zero stale 9:16 Shorts targets
    for forbidden in ("short:", "short-4k:", "short-all:", "short-captions:", "short-final:", "9:16"):
        assert forbidden not in tpl_mk
    # Canonical 16:9 export targets present
    assert "youtube-8k60:" in tpl_mk
    assert "facebook-1080p60:" in tpl_mk
    assert "7680x4320" in tpl_mk
    assert "1920x1080" in tpl_mk
    assert "--profile youtube-8k60" in tpl_mk
    assert "--profile facebook-1080p60" in tpl_mk


# ===========================================================================
# 2. Multi-Episode Scoping & --resume Isolation in pipeline/build_video.py
# ===========================================================================


def test_multi_episode_discovery_never_falls_back_to_default(tmp_path: Path) -> None:
    # Non-existent non-default episode -> empty chapter list (no fallback to iraq-digital-govt)
    missing_dir = build_video.resolve_episode_dir("nonexistent-ep", repo_root=tmp_path)
    assert build_video.discover_episode_chapters(missing_dir, repo_root=tmp_path) == []

    by_name, by_file = build_video.discover_shot_classes(repo_root=tmp_path, episode="nonexistent-ep")
    assert by_name == {}
    assert by_file == {}

    # Real custom episode discovers only its own chapters, shots, and script
    ep_dir = _create_mini_episode(tmp_path, "ep-energy", chapter_nums=(1, 2))
    chapters = build_video.discover_episode_chapters(ep_dir, repo_root=tmp_path)
    assert [c[0] for c in chapters] == [1, 2]
    assert all("ep-energy" in c[1] for c in chapters)

    script = build_video.discover_episode_script(ep_dir, repo_root=tmp_path)
    assert script == ep_dir / "script.txt"

    ep_shots, _ = build_video.discover_shot_classes(repo_root=tmp_path, episode="ep-energy")
    assert set(ep_shots.keys()) == {"S01Alpha", "S01Beta", "S02Alpha", "S02Beta"}
    assert build_video.resolve_section_targets("ch01", repo_root=tmp_path, episode="ep-energy") == [
        "S01Alpha",
        "S01Beta",
    ]


def test_resume_cache_isolated_across_episodes(tmp_path: Path) -> None:
    _create_mini_episode(tmp_path, "ep-alpha", chapter_nums=(1,))
    _create_mini_episode(tmp_path, "ep-beta", chapter_nums=(1,))

    # Episode-scoped state keys and default state paths never collide
    k_alpha = build_video._state_key(1, "preview", episode="ep-alpha")
    k_beta = build_video._state_key(1, "preview", episode="ep-beta")
    assert k_alpha != k_beta
    assert "ep-alpha" in k_alpha
    assert "ep-beta" in k_beta

    p_alpha = build_video._episode_state_path("ep-alpha", repo_root=tmp_path)
    p_beta = build_video._episode_state_path("ep-beta", repo_root=tmp_path)
    assert p_alpha != p_beta

    # Even if two episodes share a state file, --resume must NOT skip ep-beta using ep-alpha's entry
    shared_state = tmp_path / "shared_state.json"
    rendered: list[tuple[str, int]] = []

    def _make_renderer(slug: str):
        def _render(ch_num: int, mode: str = "preview") -> Path:
            rendered.append((slug, ch_num))
            out = tmp_path / f"{slug}_ch{ch_num:02d}_{mode}.mp4"
            out.write_bytes(b"fake-mp4-data")
            return out

        return _render

    build_video.render_chapters_parallel(
        [1],
        mode="preview",
        resume=True,
        state_path=shared_state,
        repo_root=tmp_path,
        episode="ep-alpha",
        render_fn=_make_renderer("ep-alpha"),
    )
    build_video.render_chapters_parallel(
        [1],
        mode="preview",
        resume=True,
        state_path=shared_state,
        repo_root=tmp_path,
        episode="ep-beta",
        render_fn=_make_renderer("ep-beta"),
    )
    # Re-running ep-alpha with resume=True should skip
    build_video.render_chapters_parallel(
        [1],
        mode="preview",
        resume=True,
        state_path=shared_state,
        repo_root=tmp_path,
        episode="ep-alpha",
        render_fn=_make_renderer("ep-alpha"),
    )
    assert rendered == [("ep-alpha", 1), ("ep-beta", 1)]


def test_headless_align_works_without_manim(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _create_mini_episode(tmp_path, "ep-headless", chapter_nums=(1, 2))
    words_file = tmp_path / "words.json"
    words_file.write_text(
        json.dumps(
            [
                {"word": "مرحبا", "start": 0.1, "end": 0.5},
                {"word": "بكم", "start": 0.6, "end": 0.9},
                {"word": "اليوم", "start": 1.2, "end": 1.7},
                {"word": "نستعرض", "start": 1.8, "end": 2.3},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    real_import = importlib.import_module

    def _no_manim_import(name: str, package: str | None = None):
        if name == "manim" or name.startswith("chapters."):
            raise ModuleNotFoundError("No module named 'manim'")
        return real_import(name, package)

    monkeypatch.setattr(importlib, "import_module", _no_manim_import)

    manifest, manifest_path, ledger_path = build_video.build_chapter_alignment_manifest(
        words_file,
        audio_duration=5.0,
        episode="ep-headless",
        repo_root=tmp_path,
    )
    assert manifest["episode"] == "ep-headless"
    assert set(manifest["chapters"].keys()) == {"ch01", "ch02"}
    assert manifest_path == tmp_path / "build" / "ep-headless" / "alignment-manifest.json"
    assert manifest_path.is_file()
    assert ledger_path.is_file()
    assert (tmp_path / "build" / "ep-headless" / "cues-ch01-asr.json").is_file()
    assert (tmp_path / "build" / "ep-headless" / "cues-ch02-asr.json").is_file()


# ===========================================================================
# 3. --dry-run Expansion, Bare CLI Help, --watch Incremental + Error Cleanup
# ===========================================================================


def test_dry_run_expands_section_and_modified_only(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    build_video.main(["--dry-run", "--preview", "--section", "ch01"])
    out_sec = json.loads(capsys.readouterr().out)
    assert out_sec["dry_run"] is True
    assert out_sec["section"] == "ch01"
    assert len(out_sec["shots"]) > 0
    assert len(out_sec["render_commands"]) == len(out_sec["shots"])
    assert all("--save_sections" in cmd for cmd in out_sec["render_commands"])

    monkeypatch.setattr(
        build_video,
        "detect_modified_shots",
        lambda base_ref=None, repo_root=build_video.REPO_ROOT, episode=None: [
            ("videos/iraq-digital-govt/chapters/shots01_opening.py", "S01Hook"),
            ("videos/iraq-digital-govt/chapters/shots01_opening.py", "S02NoLaw"),
        ],
    )
    build_video.main(["--dry-run", "--draft", "--modified-only"])
    out_mod = json.loads(capsys.readouterr().out)
    assert out_mod["modified_only"] is True
    assert out_mod["shots"] == ["S01Hook", "S02NoLaw"]
    assert len(out_mod["render_commands"]) == 2
    assert out_mod["render_commands"][0][-1] == "S01Hook"
    assert out_mod["render_commands"][1][-1] == "S02NoLaw"


def test_bare_cli_prints_usage_help(capsys: pytest.CaptureFixture[str]) -> None:
    build_video.main([])
    captured = capsys.readouterr()
    assert "usage:" in captured.out.lower()
    assert "--episode" in captured.out
    assert "--preview" in captured.out


def test_watch_discovers_chapter_drivers_rebuilds_incrementally_and_clears_stale_error(
    tmp_path: Path,
) -> None:
    ep_dir = _create_mini_episode(tmp_path, "ep-watch", chapter_nums=(1, 2))
    targets = build_video.resolve_watch_targets(repo_root=tmp_path, episode="ep-watch")
    target_names = {p.name for p in targets}
    assert "anim01_topic.py" in target_names
    assert "anim02_topic.py" in target_names
    assert "shots01_topic.py" in target_names
    assert "shots02_topic.py" in target_names

    # Incremental resolution: chapter driver change -> only that chapter
    inc_ch = build_video.resolve_incremental_watch_targets(
        [ep_dir / "chapters" / "anim02_topic.py"],
        repo_root=tmp_path,
        episode="ep-watch",
    )
    assert inc_ch == {"scope": "chapters", "shots": [], "chapters": [2]}

    # Incremental resolution: shot module change -> only that file's shots
    inc_shot = build_video.resolve_incremental_watch_targets(
        [ep_dir / "chapters" / "shots01_topic.py"],
        repo_root=tmp_path,
        episode="ep-watch",
    )
    assert inc_shot == {"scope": "shots", "shots": ["S01Alpha", "S01Beta"], "chapters": []}

    # Watch loop: failure persists error file, subsequent recovery removes stale error file
    watched_file = ep_dir / "chapters" / "anim01_topic.py"
    err_file = tmp_path / "build" / "ep-watch" / "last_error.json"
    calls = 0
    stop_ev = threading.Event()

    def _callback(_changed: list[Path]) -> None:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("syntax error in chapter 1")
        stop_ev.set()

    def _mutator() -> None:
        time.sleep(0.05)
        watched_file.write_text(watched_file.read_text(encoding="utf-8") + "\n# edit 1\n", encoding="utf-8")
        time.sleep(0.08)
        assert err_file.is_file(), "Expected error file to be created after first watch failure"
        watched_file.write_text(watched_file.read_text(encoding="utf-8") + "\n# edit 2\n", encoding="utf-8")

    t = threading.Thread(target=_mutator, daemon=True)
    t.start()
    build_video.watch_and_rerender(
        [watched_file],
        _callback,
        poll_interval=0.02,
        max_cycles=40,
        stop_event=stop_ev,
        error_state_path=err_file,
    )
    t.join(timeout=2)
    assert calls == 2
    assert not err_file.exists(), "Stale error file must be cleared after watch recovery"


# ===========================================================================
# 4. FFmpeg -fps_mode vfr (No -vsync vfr)
# ===========================================================================


def test_build_video_uses_fps_mode_vfr_not_vsync() -> None:
    src = (REPO_ROOT / "pipeline" / "build_video.py").read_text(encoding="utf-8")
    assert '"-vsync"' not in src
    assert "'-vsync'" not in src
    assert '"-fps_mode", "vfr"' in src


# ===========================================================================
# 5. template/scripts/ Deduplication & finalize.py Broadcast Parity
# ===========================================================================


def test_template_scripts_deduplicated_via_helpers(tmp_path: Path) -> None:
    import _helpers
    import align_sentences
    import finalize
    import layout_lint
    import qc

    # Shared helpers exist in _helpers
    for fn_name in (
        "safe_ffmpeg_io_path",
        "reject_traversal",
        "validate_contained_path",
        "run_subprocess",
        "load_words",
        "load_brand_theme",
    ):
        assert hasattr(_helpers, fn_name), f"_helpers missing {fn_name}"

    # Imported identity checks (no copy-pasted duplicates)
    assert finalize.validate_contained_path is _helpers.validate_contained_path
    assert finalize._reject_traversal is _helpers.reject_traversal
    assert finalize._safe_ffmpeg_io_path is _helpers.safe_ffmpeg_io_path
    assert align_sentences.load_words is _helpers.load_words
    assert qc._safe_ffmpeg_io_path is _helpers.safe_ffmpeg_io_path

    # Static AST check: align_sentences.py no longer defines its own load_words;
    # finalize.py no longer defines validate_contained_path/_reject_traversal;
    # layout_lint.py uses load_brand_theme instead of manual spec_from_file_location
    for mod_name, forbidden_defs in (
        ("align_sentences.py", {"load_words"}),
        ("finalize.py", {"validate_contained_path", "_reject_traversal"}),
    ):
        tree = ast.parse((TEMPLATE_SCRIPTS / mod_name).read_text(encoding="utf-8"))
        defined = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
        assert not (defined & forbidden_defs), f"{mod_name} still duplicates {defined & forbidden_defs}"

    ll_src = (TEMPLATE_SCRIPTS / "layout_lint.py").read_text(encoding="utf-8")
    assert "load_brand_theme" in ll_src
    assert "spec_from_file_location" not in ll_src
    assert layout_lint._default_bg_color().startswith("#")

    # Verify load_words works for both flat list and WhisperX segments format
    wf = tmp_path / "w.json"
    wf.write_text(json.dumps({"segments": [{"words": [{"word": " اختبار ", "start": 0.5, "end": 1.0}]}]}), encoding="utf-8")
    assert _helpers.load_words(wf) == [{"word": "اختبار", "start": 0.5, "end": 1.0}]


@pytest.mark.parametrize(
    ("profile", "expected_scale", "expected_level", "expected_vbr", "expected_abr"),
    [
        ("youtube-8k60", "scale=7680:4320:flags=lanczos", "6.2", "80M", "384k"),
        ("facebook-1080p60", "scale=1920:1080:flags=lanczos", "4.2", "10M", "256k"),
    ],
)
def test_template_finalize_broadcast_parity_profiles(
    profile: str,
    expected_scale: str,
    expected_level: str,
    expected_vbr: str,
    expected_abr: str,
) -> None:
    import finalize

    assert finalize.STANDARDS["youtube"] == (-14.0, -1.0, 1.0)
    assert "resampler=soxr" in finalize.RESAMPLER_SOXR
    assert "48000" in finalize.RESAMPLER_SOXR

    cmd = [
        str(c)
        for c in finalize.build_encode_cmd(
            "silent.mp4",
            "final.wav",
            f"out_{profile}.mp4",
            codec="h264",
            crf="14",
            preset="slow",
            vdur=10.0,
            fps=60,
            vf="format=yuv420p",
            profile=profile,
        )
    ]
    joined = " ".join(cmd)
    # Closed 2-second GOP @ 60fps -> 120 frames
    assert "-g 120" in joined
    assert "-keyint_min 120" in joined
    assert "-sc_threshold 0" in joined
    assert "-flags +cgop" in joined
    # Profile resolution, level, bitrate
    assert expected_scale in joined
    assert f"-level:v {expected_level}" in joined
    assert f"-b:v {expected_vbr}" in joined
    # AAC-LC @ 48 kHz
    assert "-c:a aac" in joined
    assert "-profile:a aac_low" in joined
    assert f"-b:a {expected_abr}" in joined
    assert "-ar 48000" in joined
    # BT.709 yuv420p +faststart
    assert "-pix_fmt yuv420p" in joined
    assert "-colorspace bt709" in joined
    assert "-color_primaries bt709" in joined
    assert "-color_trc bt709" in joined
    assert "+faststart" in joined
    assert "-use_editlist 0" in joined


def test_template_finalize_default_h264_uses_closed_2s_gop_and_aac_low() -> None:
    import finalize

    cmd = [
        str(c)
        for c in finalize.build_encode_cmd(
            "silent.mp4",
            "final.wav",
            "out.mp4",
            codec="h264",
            crf="16",
            preset="slow",
            vdur=12.0,
            fps=30,
            vf="format=yuv420p",
        )
    ]
    joined = " ".join(cmd)
    assert "-g 60" in joined
    assert "-keyint_min 60" in joined
    assert "-sc_threshold 0" in joined
    assert "-flags +cgop" in joined
    assert "-profile:a aac_low" in joined
    assert "-ar 48000" in joined
    assert "+faststart" in joined
