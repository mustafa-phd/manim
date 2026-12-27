"""Wave 19C verification suite:
1. Shared hash & manifest caching + episode_config.py tracking in compute_chapter_content_hash
2. Explicit --timeline honoring and audio mix error propagation during --profile builds
3. Honest preflight reporting for missing required 4K photographic assets
4. --episode flag isolation in pipeline/build_video.py and pipeline/episode.py + scaffolder fixes
5. Global Arabic cue alignment lead-in drift fix in build_chapter_alignment_manifest
6. 100% headless-import safety (zero eager manim import)
"""
from __future__ import annotations

import json
import subprocess
import sys
import types
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline import build_video, episode


def _setup_test_repo(tmp_path: Path, slug: str = "ep-wave19c", num_chapters: int = 4) -> Path:
    """Create a self-contained mini repo with shared pipeline/components modules, manifest, and episode."""
    (tmp_path / "pipeline").mkdir(parents=True, exist_ok=True)
    for mod_name in ("theme.py", "arabic_text.py", "common.py", "episode_facts.py", "realmedia.py"):
        (tmp_path / "pipeline" / mod_name).write_text(f"# {mod_name}\nVAL = 1\n", encoding="utf-8")

    (tmp_path / "components").mkdir(parents=True, exist_ok=True)
    (tmp_path / "components" / "sync.py").write_text("# sync\n", encoding="utf-8")
    (tmp_path / "components" / "tokens.py").write_text("# tokens\n", encoding="utf-8")

    ep_dir = tmp_path / "videos" / slug
    ch_dir = ep_dir / "chapters"
    ch_dir.mkdir(parents=True, exist_ok=True)
    (ep_dir / "images").mkdir(parents=True, exist_ok=True)
    (ep_dir / "script.txt").write_text(
        "مرحبا بكم في هذه الحلقة التجريبية.\n"
        "اليوم نختبر المزامنة والأداء.\n",
        encoding="utf-8",
    )
    (ep_dir / "episode_config.py").write_text(
        f'EPISODE_SLUG = "{slug}"\nTITLE = "نسخة أولى"\n',
        encoding="utf-8",
    )
    (ep_dir / "episode_facts.py").write_text("FACTS = {'v': 1}\n", encoding="utf-8")
    (ch_dir / "anim_base.py").write_text("BASE = 1\n", encoding="utf-8")

    manifest_entries = [{"path": "shared_bg.jpg", "shots": ["realmedia"]}]
    for n in range(1, num_chapters + 1):
        (ch_dir / f"anim{n:02d}_topic.py").write_text(
            f'WORD_CUES = [("c{n}.a", "مرحبا", 0.0)]\n'
            f"class Chapter{n:02d}(Scene):\n"
            f"    pass\n",
            encoding="utf-8",
        )
        (ch_dir / f"shots{n:02d}_topic.py").write_text(
            f"class S{n:02d}Shot(Scene):\n"
            f"    pass\n",
            encoding="utf-8",
        )
        manifest_entries.append({"path": f"ch{n:02d}_bg.jpg", "shots": [f"S{n:02d}Shot"]})

    (tmp_path / "assets").mkdir(parents=True, exist_ok=True)
    (tmp_path / "assets" / "media_manifest.json").write_text(
        json.dumps(manifest_entries, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    align_dir = tmp_path / "build" / slug
    align_dir.mkdir(parents=True, exist_ok=True)
    (align_dir / "alignment-manifest.json").write_text(
        json.dumps(
            {
                "episode": slug,
                "chapters": {f"ch{n:02d}": {f"c{n}.a": {"start": float(n * 10)}} for n in range(1, num_chapters + 1)},
                "chapter_timings": {f"ch{n:02d}": {"t0": float((n - 1) * 10)} for n in range(1, num_chapters + 1)},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return ep_dir


# ===========================================================================
# 1. Shared Hash & Manifest Caching + episode_config.py Tracking
# ===========================================================================


def test_shared_hash_and_manifest_cached_once_per_build(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    slug = "ep-cache"
    ep_dir = _setup_test_repo(tmp_path, slug=slug, num_chapters=6)
    out_dir = tmp_path / "out_chapters"
    out_dir.mkdir()

    read_counts: dict[Path, int] = {}
    orig_read_bytes = Path.read_bytes

    def counting_read_bytes(self: Path) -> bytes:
        resolved = self.resolve()
        read_counts[resolved] = read_counts.get(resolved, 0) + 1
        return orig_read_bytes(self)

    json_loads_calls = 0
    orig_json_loads = json.loads

    def counting_json_loads(*args, **kwargs):
        nonlocal json_loads_calls
        json_loads_calls += 1
        return orig_json_loads(*args, **kwargs)

    monkeypatch.setattr(Path, "read_bytes", counting_read_bytes)
    monkeypatch.setattr(build_video.json, "loads", counting_json_loads)

    def fake_render(ch_num: int, mode: str = "preview") -> Path:
        mp4 = out_dir / f"Chapter{ch_num:02d}.mp4"
        mp4.write_bytes(b"mp4")
        return mp4

    build_video.render_chapters_parallel(
        [1, 2, 3, 4, 5, 6],
        mode="preview",
        workers=1,
        resume=True,
        repo_root=tmp_path,
        episode=slug,
        output_dir=out_dir,
        render_fn=fake_render,
    )

    # Shared modules and manifests must each be read ONCE across all 6 chapters
    assert read_counts[(tmp_path / "assets" / "media_manifest.json").resolve()] == 1
    assert read_counts[(tmp_path / "build" / slug / "alignment-manifest.json").resolve()] == 1
    assert read_counts[(tmp_path / "pipeline" / "theme.py").resolve()] == 1
    assert read_counts[(ep_dir / "episode_config.py").resolve()] == 1
    assert read_counts[(tmp_path / "components" / "sync.py").resolve()] == 1
    # Only 2 JSON manifests parsed (media_manifest.json + alignment-manifest.json), not 12
    assert json_loads_calls <= 3

    # Hash equivalence: cached hash matches uncached compute_chapter_content_hash bit-for-bit
    monkeypatch.undo()
    ctx = build_video.build_chapter_hash_context(repo_root=tmp_path, episode=slug)
    for ch in range(1, 7):
        h_cached = build_video.compute_chapter_content_hash(
            ch, mode="preview", repo_root=tmp_path, episode=slug, hash_context=ctx
        )
        h_direct = build_video.compute_chapter_content_hash(
            ch, mode="preview", repo_root=tmp_path, episode=slug
        )
        assert h_cached == h_direct


def test_episode_config_change_invalidates_chapter_hash_and_resume_cache(tmp_path: Path) -> None:
    slug = "ep-cfg"
    ep_dir = _setup_test_repo(tmp_path, slug=slug, num_chapters=2)
    out_dir = tmp_path / "out_chapters"
    out_dir.mkdir()
    rendered: list[int] = []

    def fake_render(ch_num: int, mode: str = "preview") -> Path:
        rendered.append(ch_num)
        mp4 = out_dir / f"Chapter{ch_num:02d}.mp4"
        mp4.write_bytes(f"v-{len(rendered)}".encode("utf-8"))
        return mp4

    h_before = build_video.compute_chapter_content_hash(1, repo_root=tmp_path, episode=slug)
    build_video.render_chapters_parallel(
        [1], mode="preview", resume=True, repo_root=tmp_path, episode=slug, output_dir=out_dir, render_fn=fake_render
    )
    assert rendered == [1]

    # Second run without changes skips via --resume
    build_video.render_chapters_parallel(
        [1], mode="preview", resume=True, repo_root=tmp_path, episode=slug, output_dir=out_dir, render_fn=fake_render
    )
    assert rendered == [1]

    # Mutate episode_config.py -> hash changes and --resume rebuilds
    (ep_dir / "episode_config.py").write_text(
        f'EPISODE_SLUG = "{slug}"\nTITLE = "نسخة محدثة"\n',
        encoding="utf-8",
    )
    h_after = build_video.compute_chapter_content_hash(1, repo_root=tmp_path, episode=slug)
    assert h_after != h_before

    build_video.render_chapters_parallel(
        [1], mode="preview", resume=True, repo_root=tmp_path, episode=slug, output_dir=out_dir, render_fn=fake_render
    )
    assert rendered == [1, 1]

    # Watch targets also track episode_config.py
    watch_targets = build_video.resolve_watch_targets(repo_root=tmp_path, episode=slug)
    assert (ep_dir / "episode_config.py") in watch_targets


# ===========================================================================
# 2. Explicit Timelines & Mix Error Propagation during Profile Builds
# ===========================================================================


def test_load_profile_mix_sounds_honors_explicit_timeline_and_validates(tmp_path: Path) -> None:
    explicit_tl = tmp_path / "custom_sfx.json"
    explicit_sounds = [{"t": 3.5, "file": "stinger_subtle.wav", "gain_db": -16.0}]
    explicit_tl.write_text(json.dumps({"sounds": explicit_sounds}), encoding="utf-8")

    merged_tl = {"sounds": [{"t": 1.0, "file": "whoosh_soft.wav", "gain_db": -18.0}]}
    assert build_video._load_profile_mix_sounds(explicit_tl, merged_tl) == explicit_sounds
    assert build_video._load_profile_mix_sounds(None, merged_tl) == merged_tl["sounds"]

    with pytest.raises(FileNotFoundError):
        build_video._load_profile_mix_sounds(tmp_path / "missing.json", merged_tl)

    bad_tl = tmp_path / "bad.json"
    bad_tl.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(ValueError):
        build_video._load_profile_mix_sounds(bad_tl, merged_tl)


def test_master_profile_honors_explicit_timeline_and_propagates_mix_errors(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ep_slug = "ep-mix"
    ep_dir = _setup_test_repo(tmp_path, slug=ep_slug, num_chapters=1)
    voice_wav = tmp_path / "voice.wav"
    voice_wav.write_bytes(b"RIFF-fake-wav")
    explicit_tl = tmp_path / "explicit.timeline.json"
    explicit_sounds = [{"t": 2.25, "file": "pop_subtle.wav", "gain_db": -15.0}]
    explicit_tl.write_text(json.dumps({"sounds": explicit_sounds}), encoding="utf-8")

    monkeypatch.setattr(build_video, "BUILD_DIR", tmp_path / "build")
    monkeypatch.setattr(build_video, "DELIVER_DIR", tmp_path / "dist")
    monkeypatch.setattr(build_video, "DIST_DIR", tmp_path / "dist")
    monkeypatch.setattr(build_video, "resolve_episode_dir", lambda ep=None, repo_root=build_video.REPO_ROOT: ep_dir)
    monkeypatch.setattr(
        build_video,
        "discover_episode_chapters",
        lambda *_a, **_kw: [(1, str(ep_dir / "chapters" / "anim01_topic.py"), "Chapter01", "Ch1")],
    )
    monkeypatch.setattr(build_video, "ensure_preflight", lambda **_kw: {"status": "PASS"})
    monkeypatch.setattr(build_video, "render_chapters_parallel", lambda *a, **kw: [tmp_path / "ch01.mp4"])

    def fake_concat(_vids, out_path, **_kw):
        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        Path(out_path).write_bytes(b"mezzanine")
        return Path(out_path)

    monkeypatch.setattr(build_video, "concat_chapters_crossfade", fake_concat)
    monkeypatch.setattr(
        build_video,
        "build_master_sfx_timeline",
        lambda **_kw: ({"sounds": [{"t": 9.9, "file": "auto_only.wav"}]}, tmp_path / "auto.json"),
    )
    monkeypatch.setattr(build_video.audio_master, "probe_media_duration", lambda *_a, **_kw: 30.0)

    captured_sounds: list[list[dict]] = []

    def fake_mix_cmd(_voice, out_wav, *, duration, music_path=None, sounds=None):
        captured_sounds.append(list(sounds or []))
        return ["ffmpeg", "-y", str(out_wav)]

    monkeypatch.setattr(build_video.audio_master, "build_dynamic_ducked_mix_cmd", fake_mix_cmd)

    # Case 1: Mix succeeds -> explicit timeline sounds used (NOT auto-merged sounds)
    exported_audio: list[Path | None] = []

    def fake_subproc_ok(cmd, **_kw):
        Path(cmd[-1]).parent.mkdir(parents=True, exist_ok=True)
        Path(cmd[-1]).write_bytes(b"mixed-wav")
        return types.SimpleNamespace(returncode=0)

    def fake_export(src, out, profile, **kw):
        exported_audio.append(kw.get("audio_path"))
        return Path(out)

    monkeypatch.setattr(build_video.subprocess, "run", fake_subproc_ok)
    monkeypatch.setattr(build_video.audio_master, "export_for_profile", fake_export)

    build_video.main([
        "--episode", ep_slug,
        "--master",
        "--voice", str(voice_wav),
        "--timeline", str(explicit_tl),
        "--profile", "youtube-8k60",
        "--skip-preflight",
    ])
    assert captured_sounds == [explicit_sounds]
    assert exported_audio and str(exported_audio[0]).endswith("_profile_mix.wav")

    # Case 2: Mix FFmpeg fails -> error MUST propagate (never silently fall back to raw voice)
    def fake_subproc_fail(cmd, **_kw):
        raise subprocess.CalledProcessError(returncode=1, cmd=cmd)

    monkeypatch.setattr(build_video.subprocess, "run", fake_subproc_fail)
    with pytest.raises(subprocess.CalledProcessError):
        build_video.main([
            "--episode", ep_slug,
            "--master",
            "--voice", str(voice_wav),
            "--timeline", str(explicit_tl),
            "--profile", "youtube-8k60",
            "--skip-preflight",
        ])


# ===========================================================================
# 3. Honest Preflight for Missing Required 4K Photographic Assets
# ===========================================================================


def test_preflight_fails_honestly_when_4k_photos_missing_and_passes_when_present(tmp_path: Path) -> None:
    ep_dir = tmp_path / "videos" / "iraq-digital-govt"
    ep_dir.mkdir(parents=True, exist_ok=True)
    (ep_dir / "script-round36.txt").write_text("فقرة اختبارية.\n", encoding="utf-8")

    (tmp_path / "assets" / "brand").mkdir(parents=True, exist_ok=True)
    (tmp_path / "assets" / "brand" / "logo_nobg.png").write_bytes(b"\x89PNG\r\n\x1a\nfake")
    (tmp_path / "assets" / "media_manifest.json").write_text(
        json.dumps([
            {"path": "baghdad_clean.jpg", "shots": ["realmedia"]},
            {"path": "ch02_04/boardroom.jpg", "shots": ["S41BothExplain"]},
        ]),
        encoding="utf-8",
    )

    fake_theme = types.SimpleNamespace(validate_all_wcag_pairs=lambda: [("fg", "bg")])
    fake_manim = types.SimpleNamespace(__version__="0.22.0")
    fake_fc = types.SimpleNamespace(stdout="Noto Kufi Arabic:style=Regular\nNoto Kufi Arabic:style=Bold\n")

    def run_pf():
        return build_video.run_preflight(
            repo_root=tmp_path,
            which_fn=lambda b: f"/usr/bin/{b}",
            import_fn=lambda name: fake_manim if name == "manim" else fake_theme,
            run_fn=lambda _cmd: fake_fc,
            version_info=(3, 12, 0),
        )

    # Missing assets/real/* -> MUST FAIL honestly (no false green pass!)
    rep_missing = run_pf()
    assert rep_missing["status"] == "FAIL"
    photo_chk = next(c for c in rep_missing["checks"] if c["name"] == "assets:4k_photos")
    assert photo_chk["required"] is True
    assert photo_chk["ok"] is False
    assert photo_chk["missing_count"] == 2
    assert "baghdad_clean.jpg" in photo_chk["detail"]
    assert "media_selector.py" in photo_chk["fix"]

    # Populate only 1 of 2 -> still FAIL with missing_count == 1
    (tmp_path / "assets" / "real").mkdir(parents=True, exist_ok=True)
    (tmp_path / "assets" / "real" / "baghdad_clean.jpg").write_bytes(b"jpg-bytes")
    rep_partial = run_pf()
    assert rep_partial["status"] == "FAIL"
    photo_chk_partial = next(c for c in rep_partial["checks"] if c["name"] == "assets:4k_photos")
    assert photo_chk_partial["missing_count"] == 1
    assert "ch02_04/boardroom.jpg" in photo_chk_partial["detail"]

    # Populate all referenced 4K photos -> PASS
    (tmp_path / "assets" / "real" / "ch02_04").mkdir(parents=True, exist_ok=True)
    (tmp_path / "assets" / "real" / "ch02_04" / "boardroom.jpg").write_bytes(b"jpg-bytes-2")
    rep_ok = run_pf()
    assert rep_ok["status"] == "PASS"
    photo_chk_ok = next(c for c in rep_ok["checks"] if c["name"] == "assets:4k_photos")
    assert photo_chk_ok["ok"] is True


# ===========================================================================
# 4. Episode Flag Isolation & Scaffolder Fixes
# ===========================================================================


def test_episode_scaffolder_materializes_script_and_isolates_dirs(tmp_path: Path) -> None:
    # Build/dist isolation helpers in pipeline/episode.py
    assert episode.resolve_episode_build_dir(None, repo_root=tmp_path) == tmp_path / "build"
    assert episode.resolve_episode_dist_dir(None, repo_root=tmp_path) == tmp_path / "videos" / "iraq-digital-govt"
    assert episode.resolve_episode_build_dir("ep02-water", repo_root=tmp_path) == tmp_path / "build" / "ep02-water"
    assert episode.resolve_episode_dist_dir("ep02-water", repo_root=tmp_path) == tmp_path / "videos" / "ep02-water"

    # NUL byte rejected in resolve_episode_dir
    with pytest.raises(ValueError, match="NUL"):
        episode.resolve_episode_dir("ep02\x00bad", repo_root=tmp_path)

    # Scaffolder materializes script.txt matching episode.toml & escapes quotes safely
    dest = episode.scaffold_project(
        "ep02-water",
        title='أزمة "المياه" في العراق',
        in_videos=True,
        repo_root=tmp_path,
        template_root=REPO_ROOT / "template",
    )
    assert dest == (tmp_path / "videos" / "ep02-water").resolve()
    assert (dest / "script.txt").is_file()
    assert 'أزمة "المياه" في العراق' in (dest / "script.txt").read_text(encoding="utf-8")
    toml_text = (dest / "episode.toml").read_text(encoding="utf-8")
    assert r'title = "أزمة \"المياه\" في العراق"' in toml_text
    assert 'script = "script.txt"' in toml_text


def test_episode_flag_isolates_profile_stems_localize_and_package_from_root_dist(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root_dist = tmp_path / "videos" / "iraq-digital-govt"
    root_build = tmp_path / "build"
    root_dist.mkdir(parents=True)
    root_build.mkdir(parents=True)
    (root_dist / "captions.ar.srt").write_text("root-caption", encoding="utf-8")

    ep_dist = tmp_path / "videos" / "ep02-grid"
    ep_dist.mkdir(parents=True)
    (ep_dist / "captions.ar.srt").write_text("ep02-caption", encoding="utf-8")

    # discover_default_package_files isolates to videos/ep02-grid/
    ep_files = build_video.discover_default_package_files(repo_root=tmp_path, episode="ep02-grid")
    assert ep_files == [ep_dist / "captions.ar.srt"]

    # build_localization_cmd passes --episode and videos/ep02-grid/ output paths
    loc_cmd = build_video.build_localization_cmd(repo_root=tmp_path, episode="ep02-grid")
    assert "--episode" in loc_cmd
    assert "ep02-grid" in loc_cmd
    assert str(ep_dist / "captions.en.srt") in loc_cmd
    assert str(ep_dist / "localization_manifest.json") in loc_cmd

    # main() isolates --profile, --dubbing-stems, and --package to videos/ep02-grid/
    monkeypatch.setattr(build_video, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(build_video, "BUILD_DIR", root_build)
    monkeypatch.setattr(build_video, "DELIVER_DIR", root_dist)
    monkeypatch.setattr(build_video, "DIST_DIR", root_dist)

    vid = tmp_path / "ep02_master.mp4"
    vid.write_bytes(b"mp4")
    voice = tmp_path / "ep02_voice.wav"
    voice.write_bytes(b"wav")

    profile_outs: list[Path] = []
    monkeypatch.setattr(
        build_video.audio_master,
        "export_for_profile",
        lambda src, out, prof, **kw: (profile_outs.append(Path(out)), Path(out))[1],
    )
    build_video.main(["--episode", "ep02-grid", "--profile", "youtube-8k60", "--video", str(vid)])
    assert len(profile_outs) == 1
    assert profile_outs[0].parent == ep_dist

    stems_dirs: list[str] = []
    monkeypatch.setattr(
        build_video.audio_master,
        "export_dubbing_stems",
        lambda v, out_dir, **kw: (
            stems_dirs.append(str(out_dir)),
            {"out_dir": Path(out_dir), "manifest_path": Path(out_dir) / "stems_manifest.json"},
        )[1],
    )
    build_video.main(["--episode", "ep02-grid", "--dubbing-stems", "--voice", str(voice)])
    assert stems_dirs == [str(ep_dist / "dubbing_stems")]

    pkg_calls: list[tuple[str, str | None]] = []
    monkeypatch.setattr(
        build_video,
        "run_delivery_packaging",
        lambda out_dir, **kw: (pkg_calls.append((str(out_dir), kw.get("episode"))), Path(out_dir))[1],
    )
    build_video.main(["--episode", "ep02-grid", "--package"])
    assert pkg_calls == [(str(ep_dist / "release_package"), "ep02-grid")]

    # Root dist file untouched
    assert (root_dist / "captions.ar.srt").read_text(encoding="utf-8") == "root-caption"


# ===========================================================================
# 5. Global Arabic Cue Alignment Lead-In Drift Fix
# ===========================================================================


def test_alignment_manifest_preserves_ch01_lead_in_with_zero_drift(tmp_path: Path) -> None:
    slug = "ep-leadin"
    ep_dir = tmp_path / "videos" / slug
    ch_dir = ep_dir / "chapters"
    ch_dir.mkdir(parents=True, exist_ok=True)
    (ep_dir / "script.txt").write_text(
        "الافتتاح يبدأ بكلمة معاملتك ثم الوزارة.\n"
        "الفصل الثاني يتحدث عن السحابة.\n"
        "الفصل الثالث يتحدث عن الموازنة.\n",
        encoding="utf-8",
    )
    (ch_dir / "anim01_open.py").write_text(
        'WORD_CUES = [("s01.a", "معاملتك", 2.5), ("s01.b", "الوزارة", 15.0)]\n'
        "class Chapter01(Scene): pass\n",
        encoding="utf-8",
    )
    (ch_dir / "anim02_cloud.py").write_text(
        'WORD_CUES = [("s02.a", "السحابة", 40.0)]\n'
        "class Chapter02(Scene): pass\n",
        encoding="utf-8",
    )
    (ch_dir / "anim03_budget.py").write_text(
        'WORD_CUES = [("s03.a", "الموازنة", 85.0)]\n'
        "class Chapter03(Scene): pass\n",
        encoding="utf-8",
    )

    # 2.5s lead-in before Chapter 1's first matched Arabic word ("معاملتك")
    words_file = tmp_path / "words.json"
    words_file.write_text(
        json.dumps(
            [
                {"word": "معاملتك", "start": 2.5, "end": 3.1},
                {"word": "الوزارة", "start": 15.0, "end": 15.8},
                {"word": "السحابة", "start": 40.0, "end": 40.7},
                {"word": "الموازنة", "start": 85.0, "end": 85.9},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    manifest, _mpath, _lpath = build_video.build_chapter_alignment_manifest(
        words_file,
        audio_duration=120.0,
        episode=slug,
        repo_root=tmp_path,
    )
    timings = manifest["chapter_timings"]

    # Chapter 1 includes the 2.5s lead-in (duration = 40.0s, NOT 37.5s)
    assert timings["ch01"]["t0"] == pytest.approx(0.0, abs=1e-3)
    assert timings["ch01"]["audio_duration"] == pytest.approx(40.0, abs=1e-3)
    # Chapter 2 and Chapter 3 t0 match their exact global Arabic cue starts (zero drift!)
    assert timings["ch02"]["t0"] == pytest.approx(40.0, abs=1e-3)
    assert timings["ch02"]["audio_duration"] == pytest.approx(45.0, abs=1e-3)
    assert timings["ch03"]["t0"] == pytest.approx(85.0, abs=1e-3)
    assert timings["ch03"]["audio_duration"] == pytest.approx(35.0, abs=1e-3)
    assert sum(t["audio_duration"] for t in timings.values()) == pytest.approx(120.0, abs=1e-3)


# ===========================================================================
# 6. Headless Import Safety (Zero Eager Manim Import)
# ===========================================================================


def test_build_video_and_episode_are_100_percent_headless_import_safe() -> None:
    code = (
        "import sys\n"
        "class _BlockManim:\n"
        "    def find_spec(self, name, path=None, target=None):\n"
        "        if name == 'manim' or name.startswith('manim.'):\n"
        "            raise ImportError('manim blocked in headless test')\n"
        "        return None\n"
        "sys.meta_path.insert(0, _BlockManim())\n"
        "import pipeline.episode\n"
        "import pipeline.build_video\n"
        "assert 'manim' not in sys.modules\n"
        "print('HEADLESS_OK')\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=20,
    )
    assert proc.returncode == 0, f"Headless import failed:\n{proc.stdout}\n{proc.stderr}"
    assert "HEADLESS_OK" in proc.stdout
