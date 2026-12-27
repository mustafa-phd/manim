"""Wave 8E comprehensive regression suite for CLI, audio mastering, and Shorts."""

from __future__ import annotations

import ast
import json
import math
import subprocess
import threading
import time
import wave
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from pipeline import audio_master
import build_video
from pipeline.arabic_text import PopIn, WriteRTL, pop_in, write_rtl
from shorts import captions as short_captions
from shorts import cards as short_cards
from shorts import scene as short_scene
from shorts import theme as short_theme

REPO_ROOT = Path(__file__).resolve().parent.parent


def _make_sine_wav(path: Path, *, duration_s: float = 1.5, freq_hz: float = 440.0, sr: int = 48000) -> Path:
    n = int(sr * duration_s)
    t = np.linspace(0.0, duration_s, n, endpoint=False)
    mono = (0.25 * np.sin(2.0 * np.pi * freq_hz * t) * 32767.0).astype(np.int16)
    stereo = np.column_stack([mono, mono]).reshape(-1)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(stereo.tobytes())
    return path


def _make_color_mp4(path: Path, *, duration_s: float = 1.0, size: str = "320x180", color: str = "#160630") -> Path:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"color=c={color}:s={size}:r=30:d={duration_s}",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(path),
        ],
        check=True,
        capture_output=True,
        timeout=60,
    )
    return path


def _read_wav_rms_halves(wav_path: Path) -> tuple[float, float, np.ndarray]:
    with wave.open(str(wav_path), "rb") as wf:
        raw = wf.readframes(wf.getnframes())
        samples = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    mid = len(samples) // 2
    first_rms = float(np.sqrt(np.mean(samples[:mid] ** 2)))
    second_rms = float(np.sqrt(np.mean(samples[mid:] ** 2)))
    return first_rms, second_rms, samples


class TestWave8EBuildVideoCLIAndPublishing:
    """Tests for build_video.py Wave 8E features."""

    def test_discover_default_package_files_includes_stems(self, tmp_path: Path) -> None:
        deliver = tmp_path / "deliver"
        stems = deliver / "stems"
        thumbs = deliver / "thumbnails"
        stems.mkdir(parents=True)
        thumbs.mkdir(parents=True)

        (deliver / "video_master.mp4").write_bytes(b"mp4")
        (deliver / "captions.ar.srt").write_text("1\n00:00:00,000 --> 00:00:02,000\nمرحباً\n", encoding="utf-8")
        (thumbs / "thumb_a.png").write_bytes(b"png")
        (stems / "dialogue_ar_iq.wav").write_bytes(b"wav")
        (stems / "sfx_bus_48khz.wav").write_bytes(b"wav")
        (stems / "me_stem_48khz.wav").write_bytes(b"wav")
        (stems / "stems_manifest.json").write_text("{}", encoding="utf-8")

        files = build_video.discover_default_package_files(repo_root=tmp_path)
        names = {p.name for p in files}
        assert "dialogue_ar_iq.wav" in names
        assert "sfx_bus_48khz.wav" in names
        assert "me_stem_48khz.wav" in names
        assert "stems_manifest.json" in names
        assert "thumb_a.png" in names

    def test_export_stems_cli_standalone(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        voice = _make_sine_wav(tmp_path / "voice.wav", duration_s=1.0)
        stems_dir = tmp_path / "deliver" / "stems"
        called: dict[str, object] = {}

        def fake_export_dubbing_stems(voice_path, out_dir, **kwargs):
            out = Path(out_dir)
            out.mkdir(parents=True, exist_ok=True)
            manifest = out / "stems_manifest.json"
            manifest.write_text("{}", encoding="utf-8")
            called["voice_path"] = Path(voice_path)
            called["out_dir"] = out
            called["kwargs"] = kwargs
            return {"out_dir": out, "manifest_path": manifest, "stems": {}}

        monkeypatch.setattr(audio_master, "export_dubbing_stems", fake_export_dubbing_stems)
        monkeypatch.setattr(
            "sys.argv",
            [
                "build_video.py",
                "--export-stems",
                "--voice",
                str(voice),
                "--stems-dir",
                str(stems_dir),
            ],
        )
        build_video.main()
        assert called["voice_path"] == voice
        assert called["out_dir"] == stems_dir

    def test_run_delivery_packaging_end_to_end_with_chapters_metadata_sources(self, tmp_path: Path) -> None:
        deliver = tmp_path / "deliver"
        plan = tmp_path / "plan"
        thumbs = deliver / "thumbnails"
        deliver.mkdir(parents=True)
        plan.mkdir(parents=True)
        thumbs.mkdir(parents=True)

        video = _make_color_mp4(deliver / "video_master.mp4", duration_s=2.0)
        long_srt = deliver / "captions.ar.srt"
        long_srt.write_text(
            "1\n00:00:00,000 --> 00:00:02,000\nالمشهد الأول\n\n"
            "2\n00:00:02,000 --> 00:01:05,000\nالمشهد الثاني\n",
            encoding="utf-8",
        )
        # Short caption ending at 00:00:25 should be auto-excluded when validating long-form chapters
        (deliver / "captions_short.ar.srt").write_text(
            "1\n00:00:00,000 --> 00:00:25,000\nمقطع قصير\n",
            encoding="utf-8",
        )
        chapters = deliver / "chapters.txt"
        chapters.write_text("00:00 المقدمة\n01:00 الخلاصة\n", encoding="utf-8")
        metadata = deliver / "metadata_seo.md"
        metadata.write_text("# SEO Metadata\nTitle: Test\n", encoding="utf-8")
        sources = plan / "sources.json"
        sources.write_text(json.dumps({"sources": [{"id": "s1", "title": "World Bank"}]}), encoding="utf-8")
        thumb = thumbs / "thumb_a.png"
        Image.new("RGB", (128, 72), color=(22, 6, 48)).save(thumb)

        out_dir = tmp_path / "release_bundle"
        result_dir = build_video.run_delivery_packaging(
            out_dir,
            chapters=chapters,
            metadata=metadata,
            sources=sources,
            run_localization=False,
            repo_root=tmp_path,
        )
        assert result_dir == out_dir
        manifest_path = out_dir / "manifest.json"
        assert manifest_path.exists()
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        assert len(manifest.get("chapters", [])) == 2
        bundled_names = {p.name for p in out_dir.iterdir()}
        assert long_srt.name in bundled_names
        assert thumb.name in bundled_names
        assert chapters.name in bundled_names
        assert metadata.name in bundled_names
        assert sources.name in bundled_names
        assert "checksums.sha256" in bundled_names
        assert "captions_short.ar.srt" not in bundled_names

    def test_resolve_short_entry_all_catalog_slugs_and_classes(self) -> None:
        assert len(short_scene.SHORTS_CATALOG) >= 5
        for slug, entry in short_scene.SHORTS_CATALOG.items():
            scene_cls = entry.scene_cls
            resolved_slug, resolved_name, resolved_cls = build_video.resolve_short_entry(slug)
            assert resolved_slug == slug
            assert resolved_name == scene_cls.__name__
            assert resolved_cls is scene_cls

            resolved_slug2, resolved_name2, resolved_cls2 = build_video.resolve_short_entry(scene_cls.__name__)
            assert resolved_slug2 == slug
            assert resolved_name2 == scene_cls.__name__
            assert resolved_cls2 is scene_cls

    def test_render_all_shorts_batches_entire_catalog(self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        rendered: list[tuple[str, Path]] = []

        def fake_render_native_short(scene_name, *, out_path=None, resolution="1080,1920", fps=30, timeout=900, repo_root=REPO_ROOT):
            out = Path(out_path)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(b"short-mp4")
            rendered.append((scene_name, out))
            return out

        monkeypatch.setattr(build_video, "render_native_short", fake_render_native_short)
        results = build_video.render_all_shorts(out_dir=tmp_path / "videos" / "iraq-digital-govt" / "shorts")
        assert set(results.keys()) == set(short_scene.SHORTS_CATALOG.keys())
        assert len(rendered) == len(short_scene.SHORTS_CATALOG)
        for slug, out in results.items():
            assert out.exists()
            assert slug in out.name

    def test_cli_short_all_short_all_arg_and_short_slug_dispatch(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        all_calls: list[dict[str, object]] = []
        single_calls: list[dict[str, object]] = []

        def fake_render_all_shorts(*, out_dir=None, resolution="1080,1920", fps=30, timeout=900, repo_root=REPO_ROOT):
            all_calls.append({"out_dir": str(out_dir), "resolution": resolution, "fps": fps})
            return {"short01_cash_vs_tech": tmp_path / "short01.mp4"}

        def fake_render_native_short(
            scene_name=build_video.DEFAULT_SHORT_SCENE,
            *,
            out_path=None,
            resolution="1080,1920",
            fps=30,
            timeout=900,
            repo_root=REPO_ROOT,
        ):
            single_calls.append(
                {"scene_name": scene_name, "out_path": out_path, "resolution": resolution, "fps": fps}
            )
            return tmp_path / f"{scene_name}.mp4"

        monkeypatch.setattr(build_video, "render_all_shorts", fake_render_all_shorts)
        monkeypatch.setattr(build_video, "render_native_short", fake_render_native_short)

        # 1. --short-all
        build_video.main(["--short-all", "--out", str(tmp_path / "batch1")])
        assert len(all_calls) == 1
        assert all_calls[-1]["resolution"] == "1080,1920"

        # 2. --short all (and --short all --short-4k)
        build_video.main(["--short", "all", "--out", str(tmp_path / "batch2")])
        assert len(all_calls) == 2
        assert all_calls[-1]["resolution"] == "1080,1920"

        build_video.main(["--short", "all", "--short-4k", "--out", str(tmp_path / "batch3")])
        assert len(all_calls) == 3
        assert all_calls[-1]["resolution"] == "2160,3840"
        assert all_calls[-1]["fps"] == 60

        # 3. --short <slug> (catalog slug and short_id)
        build_video.main(["--short", "short02_cloud_iraq", "--out", str(tmp_path / "s2.mp4")])
        assert single_calls[-1]["scene_name"] == "short02_cloud_iraq"
        assert single_calls[-1]["out_path"] == str(tmp_path / "s2.mp4")

        build_video.main(["--short", "short03"])
        assert single_calls[-1]["scene_name"] == "short03"

        # 4. Bare --short remains backward-compatible with default scene
        build_video.main(["--short", "--out", str(tmp_path / "default.mp4")])
        assert single_calls[-1]["scene_name"] == build_video.DEFAULT_SHORT_SCENE
        assert single_calls[-1]["out_path"] == str(tmp_path / "default.mp4")

    def test_generate_all_short_captions_isolates_filenames_and_preserves_short1(self, tmp_path: Path) -> None:
        outputs = build_video.generate_all_short_captions(out_dir=tmp_path)
        assert set(outputs.keys()) == set(short_scene.SHORTS_CATALOG.keys())
        for slug, (srt_path, vtt_path, cue_count, violations) in outputs.items():
            assert srt_path.exists()
            assert vtt_path.exists()
            assert cue_count > 0
            assert not violations
            # Every Short has its own isolated per-slug caption file
            assert (tmp_path / f"captions_short_{slug}.ar.srt").exists()
            assert (tmp_path / f"captions_short_{slug}.ar.vtt").exists()
        # Backward compatibility for Short 1 default filename
        assert (tmp_path / "captions_short.ar.srt").exists()
        assert (tmp_path / "captions_short.ar.vtt").exists()

    def test_draft_mode_and_section_resolution(self) -> None:
        assert build_video._manim_quality_dir("draft") == "480p15"
        targets_num = build_video.resolve_section_targets("1")
        assert len(targets_num) >= 1 and "S01Hook" in targets_num
        targets_ch = build_video.resolve_section_targets("ch02")
        assert len(targets_ch) >= 1
        targets_shot = build_video.resolve_section_targets("S01Hook")
        assert targets_shot == ["S01Hook"]

    def test_watch_and_rerender_triggers_on_file_change(self, tmp_path: Path) -> None:
        watched = tmp_path / "scene.py"
        watched.write_text("# v1\n", encoding="utf-8")
        events: list[list[Path]] = []
        stop_event = threading.Event()

        def on_change(changed: list[Path]) -> None:
            events.append(list(changed))
            stop_event.set()

        def touch_later() -> None:
            time.sleep(0.1)
            watched.write_text("# v2\n", encoding="utf-8")

        t = threading.Thread(target=touch_later, daemon=True)
        t.start()
        result = build_video.watch_and_rerender(
            [watched],
            on_change,
            poll_interval=0.03,
            max_cycles=30,
            stop_event=stop_event,
        )
        t.join(timeout=2.0)
        assert len(result) == 1
        assert len(events) == 1
        assert watched.resolve() in {p.resolve() for p in events[0]}

    def test_inspect_frame_overlay_and_visual_diff(self, tmp_path: Path) -> None:
        vid_a = _make_color_mp4(tmp_path / "a.mp4", duration_s=0.6, size="360x640", color="#160630")
        vid_b = _make_color_mp4(tmp_path / "b.mp4", duration_s=0.6, size="360x640", color="#F5B82E")

        out_a = tmp_path / "frame_a.png"
        info_a = build_video.inspect_frame(vid_a, frame_spec=2, out_path=out_a, layout_overlay=True)
        assert out_a.exists()
        assert info_a["overlay_path"] is not None
        assert Path(info_a["overlay_path"]).exists()

        # Identical baseline -> zero diff
        info_same = build_video.inspect_frame(
            vid_a,
            frame_spec="0.1",
            out_path=tmp_path / "frame_a2.png",
            visual_diff_baseline=out_a,
        )
        assert info_same["visual_diff"] is not None
        assert info_same["visual_diff"]["mae"] < 1.0

        # Different color video -> large diff + diff image written
        info_diff = build_video.inspect_frame(
            vid_b,
            frame_spec=2,
            out_path=tmp_path / "frame_b.png",
            visual_diff_baseline=out_a,
        )
        assert info_diff["visual_diff"] is not None
        assert info_diff["visual_diff"]["mae"] > 20.0
        assert Path(info_diff["visual_diff"]["diff_image"]).exists()

    def test_parallel_resume_persists_incrementally_before_later_failure(self, tmp_path: Path) -> None:
        state_path = tmp_path / "render_state.json"

        def flaky_render(ch_num: int, mode: str, *, alignment_path=None, timeout=900, repo_root=REPO_ROOT):
            if ch_num == 2:
                time.sleep(0.15)
                raise RuntimeError("simulated ch02 failure")
            out = tmp_path / f"ch{ch_num:02d}.mp4"
            out.write_bytes(f"video-{ch_num}".encode("utf-8"))
            return out

        with pytest.raises(RuntimeError, match="simulated ch02 failure"):
            build_video.render_chapters_parallel(
                [1, 2],
                mode="preview",
                workers=2,
                resume=True,
                state_path=state_path,
                render_fn=flaky_render,
            )

        assert state_path.exists()
        saved = json.loads(state_path.read_text(encoding="utf-8"))
        assert "ch01:preview" in saved["chapters"]
        assert saved["chapters"]["ch01:preview"]["status"] == "ok"
        assert saved["chapters"]["ch02:preview"]["status"] == "failed"

    def test_compute_chapter_content_hash_includes_shared_helpers_and_manifest(self, tmp_path: Path) -> None:
        (tmp_path / "videos" / "iraq-digital-govt" / "chapters").mkdir(parents=True)
        (tmp_path / "pipeline").mkdir()
        (tmp_path / "components").mkdir()
        (tmp_path / "assets").mkdir()
        (tmp_path / "videos" / "iraq-digital-govt" / "chapters" / "anim01_opening.py").write_text("# ch01\n", encoding="utf-8")
        (tmp_path / "pipeline/arabic_text.py").write_text("# ar v1\n", encoding="utf-8")
        (tmp_path / "pipeline/theme.py").write_text("# theme v1\n", encoding="utf-8")
        (tmp_path / "components" / "charts.py").write_text("# charts v1\n", encoding="utf-8")
        (tmp_path / "assets" / "media_manifest.json").write_text('{"v": 1}', encoding="utf-8")

        h0 = build_video.compute_chapter_content_hash(1, repo_root=tmp_path)

        (tmp_path / "pipeline/arabic_text.py").write_text("# ar v2\n", encoding="utf-8")
        h1 = build_video.compute_chapter_content_hash(1, repo_root=tmp_path)
        assert h1 != h0

        (tmp_path / "pipeline/theme.py").write_text("# theme v2\n", encoding="utf-8")
        h2 = build_video.compute_chapter_content_hash(1, repo_root=tmp_path)
        assert h2 != h1

        (tmp_path / "components" / "charts.py").write_text("# charts v2\n", encoding="utf-8")
        h3 = build_video.compute_chapter_content_hash(1, repo_root=tmp_path)
        assert h3 != h2

        (tmp_path / "assets" / "media_manifest.json").write_text('{"v": 2}', encoding="utf-8")
        h4 = build_video.compute_chapter_content_hash(1, repo_root=tmp_path)
        assert h4 != h3

    def test_expected_manim_video_path_deterministic(self, tmp_path: Path) -> None:
        expected = tmp_path / "media" / "videos" / "ch01_hook" / "1080p60" / "Ch01Hook.mp4"
        with pytest.raises(FileNotFoundError):
            build_video._expected_manim_video_path(tmp_path / "media", "ch01_hook.py", "Ch01Hook", "1080p60")
        expected.parent.mkdir(parents=True, exist_ok=True)
        expected.write_bytes(b"mp4")
        p = build_video._expected_manim_video_path(tmp_path / "media", "ch01_hook.py", "Ch01Hook", "1080p60")
        assert p == expected

    def test_build_master_sfx_timeline_merges_real_chapter_timelines(self, tmp_path: Path) -> None:
        build_dir = tmp_path / "build"
        build_dir.mkdir()
        (build_dir / "sfx-ch01.timeline.json").write_text(
            json.dumps({"sounds": [{"t": 1.25, "preset": "hero_pop"}]}),
            encoding="utf-8",
        )
        (build_dir / "sfx-ch02.timeline.json").write_text(
            json.dumps({"sounds": [{"t": 2.0, "preset": "riser"}]}),
            encoding="utf-8",
        )
        v1 = _make_color_mp4(tmp_path / "ch01.mp4", duration_s=5.0)
        v2 = _make_color_mp4(tmp_path / "ch02.mp4", duration_s=5.0)

        out_json = build_dir / "master_sfx.timeline.json"
        merged, written = build_video.build_master_sfx_timeline(
            chapter_videos=[v1, v2],
            build_dir=build_dir,
            out_path=out_json,
            xfade_dur=0.5,
        )
        assert written == out_json
        assert out_json.exists()
        times = [float(s["t"]) for s in merged["sounds"]]
        assert any(math.isclose(t, 1.25, abs_tol=0.1) for t in times)
        # Second chapter offset = ~5.0 - 0.5 = 4.5 -> 4.5 + 2.0 = 6.5
        assert any(math.isclose(t, 6.5, abs_tol=0.2) for t in times)

    def test_concat_chapters_crossfade_mezzanine_routes_to_lossless_concat(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        called: dict[str, object] = {}

        def fake_mezzanine(video_paths, out_path, xfade_dur=0.45, mezzanine_codec="ffv1", delivery=False, timeout=600, probe_timeout=30):
            called["video_paths"] = list(video_paths)
            called["out_path"] = Path(out_path)
            called["mezzanine_codec"] = mezzanine_codec
            return Path(out_path)

        monkeypatch.setattr(audio_master, "concat_chapters_mezzanine", fake_mezzanine)
        out = build_video.concat_chapters_crossfade(
            [tmp_path / "a.mp4", tmp_path / "b.mp4"],
            tmp_path / "master.mkv",
            mezzanine=True,
            mezzanine_codec="ffv1",
        )
        assert out == tmp_path / "master.mkv"
        assert called["mezzanine_codec"] == "ffv1"


class TestWave8EAudioMastering:
    """Tests for audio_master.py Wave 8E features."""

    @pytest.mark.parametrize("preset", ["riser", "loop_bridge_riser", "tension_swell", "tension_riser"])
    def test_procedural_riser_presets_are_genuine_crescendos(self, tmp_path: Path, preset: str) -> None:
        assert preset in audio_master.SFX_PRESETS
        assert preset in audio_master.TENSION_SFX_PRESETS
        riser_wav = audio_master.synthesize_sfx_wav(preset, tmp_path / f"{preset}.wav")
        whoosh_wav = audio_master.synthesize_sfx_wav("transition", tmp_path / "transition.wav")
        assert riser_wav.exists()

        first_rms, second_rms, riser_samples = _read_wav_rms_halves(riser_wav)
        _, _, whoosh_samples = _read_wav_rms_halves(whoosh_wav)

        assert second_rms > first_rms * 1.15, f"{preset} must crescendo (first={first_rms:.4f}, second={second_rms:.4f})"
        assert riser_samples.shape != whoosh_samples.shape or not np.allclose(riser_samples, whoosh_samples)

    def test_loop_seamless_return_and_payoff_stinger_presets_are_distinct_and_non_silent(self, tmp_path: Path) -> None:
        whoosh_wav = audio_master.synthesize_sfx_wav("transition", tmp_path / "transition.wav")
        stinger_wav = audio_master.synthesize_sfx_wav("stinger", tmp_path / "stinger.wav")
        _, _, whoosh_samples = _read_wav_rms_halves(whoosh_wav)
        _, _, stinger_samples = _read_wav_rms_halves(stinger_wav)

        for preset in ("loop_seamless_return", "payoff_stinger"):
            assert preset in audio_master.SFX_PRESETS
            wav = audio_master.synthesize_sfx_wav(preset, tmp_path / f"{preset}.wav")
            first_rms, _, samples = _read_wav_rms_halves(wav)
            assert first_rms > 0.05
            assert samples.shape != whoosh_samples.shape or not np.allclose(samples, whoosh_samples)
            if preset == "payoff_stinger":
                assert preset in audio_master.TENSION_SFX_PRESETS
                assert samples.shape != stinger_samples.shape or not np.allclose(samples, stinger_samples)

        filt = audio_master.build_tension_ducking_filter(
            [
                {"t": 1.0, "preset": "tension_riser"},
                {"t": 2.5, "preset": "payoff_stinger"},
            ],
            base_db=-18.0,
        )
        assert "between(t,1.000," in filt
        assert "between(t,2.500," in filt

    def test_dynamic_tension_ducking_filter_and_ffmpeg_execution(self, tmp_path: Path) -> None:
        voice = _make_sine_wav(tmp_path / "voice.wav", duration_s=3.0, freq_hz=300.0)
        music = _make_sine_wav(tmp_path / "music.wav", duration_s=3.0, freq_hz=110.0)
        riser = audio_master.synthesize_sfx_wav("riser", tmp_path / "riser.wav")

        sounds = [{"t": 1.5, "preset": "riser", "file": str(riser), "gain_db": -16.0}]
        filt = audio_master.build_tension_ducking_filter(sounds, base_db=-18.0)
        assert "volume=" in filt
        assert "between(t," in filt

        out_wav = tmp_path / "mixed.wav"
        cmd = audio_master.build_dynamic_ducked_mix_cmd(
            voice,
            out_wav,
            duration=3.0,
            music_path=music,
            sounds=sounds,
            music_db=-20.0,
            base_dir=tmp_path,
        )
        subprocess.run(cmd, check=True, capture_output=True, timeout=60)
        assert out_wav.exists() and out_wav.stat().st_size > 44

    def test_shorts_master_unified_14_lufs_bt709_faststart_and_silent_handling(self, tmp_path: Path) -> None:
        # finalize standard="short" must map to -14.0 LUFS (youtube)
        fin_cmd = audio_master.build_finalize_cmd(
            tmp_path / "v.mp4",
            tmp_path / "a.wav",
            tmp_path / "out.mp4",
            standard="short",
        )
        std_idx = fin_cmd.index("--standard")
        assert fin_cmd[std_idx + 1] == "youtube"

        # Silent video + external audio -> mixes audio, BT.709, +faststart, -14.0 LUFS / -1.0 dBTP
        silent_vid = _make_color_mp4(tmp_path / "silent.mp4", duration_s=1.0, size="360x640")
        ext_audio = _make_sine_wav(tmp_path / "short_voice.wav", duration_s=1.0)
        out_short = tmp_path / "short_master.mp4"

        cmd = audio_master.build_vertical_short_cmd(
            silent_vid,
            out_short,
            duration_sec=0.8,
            width=1080,
            height=1920,
            audio_path=ext_audio,
            has_audio=False,
        )
        joined = " ".join(cmd)
        assert "loudnorm=I=-14.0:TP=-1.0:LRA=11" in joined
        assert "+faststart" in joined
        assert "bt709" in joined

        audio_master.render_vertical_short(
            silent_vid,
            out_short,
            duration_sec=0.8,
            width=1080,
            height=1920,
            audio_path=ext_audio,
        )
        assert out_short.exists()
        assert audio_master._media_has_audio_stream(out_short)

        # Silent video with NO external audio also produces valid playable audio stream
        out_silent_fallback = tmp_path / "short_silent_fallback.mp4"
        audio_master.render_vertical_short(
            silent_vid,
            out_silent_fallback,
            duration_sec=0.8,
            width=1080,
            height=1920,
        )
        assert out_silent_fallback.exists()
        assert audio_master._media_has_audio_stream(out_silent_fallback)

    def test_package_release_forwards_chapters_metadata_sources(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        captured: dict[str, list[str]] = {}

        def fake_run(cmd, **kwargs):
            captured["cmd"] = list(cmd)
            assert "timeout" in kwargs and kwargs["timeout"] is not None
            return subprocess.CompletedProcess(cmd, 0)

        monkeypatch.setattr(subprocess, "run", fake_run)
        audio_master.package_release(
            tmp_path / "out",
            [tmp_path / "video.mp4"],
            chapters=tmp_path / "chapters.txt",
            metadata=tmp_path / "metadata_seo.md",
            sources=tmp_path / "sources.json",
        )
        cmd = captured["cmd"]
        assert "--chapters" in cmd
        assert "--metadata" in cmd
        assert "--sources" in cmd


class TestWave8EShortsQualityAndStandards:
    """Tests for videos/iraq-digital-govt/shorts/theme.py, videos/iraq-digital-govt/shorts/cards.py, videos/iraq-digital-govt/shorts/scene.py, videos/iraq-digital-govt/shorts/captions.py."""

    def test_shorts_theme_red_accent_wcag_aa_and_palette_validation(self) -> None:
        ratio_alt = short_theme.contrast_ratio(short_theme.RED_ACCENT, short_theme.SURFACE_ALT)
        ratio_elev = short_theme.contrast_ratio(short_theme.RED_ACCENT, short_theme.SURFACE_ELEVATED)
        assert ratio_alt >= 4.5, f"RED_ACCENT on SURFACE_ALT too low: {ratio_alt:.2f}"
        assert ratio_elev >= 4.5, f"RED_ACCENT on SURFACE_ELEVATED too low: {ratio_elev:.2f}"

        ratios = short_theme.validate_shorts_palette()
        assert "RED_ACCENT_on_SURFACE_ALT" in ratios
        assert "RED_ACCENT_on_SURFACE_ELEVATED" in ratios
        assert ratios["RED_ACCENT_on_SURFACE_ALT"] >= 4.5
        assert ratios["RED_ACCENT_on_SURFACE_ELEVATED"] >= 4.5
        assert all(val >= 4.5 for val in ratios.values())

    def test_shorts_cards_deduplicated_rtl_and_2d_metric_card_with_3d_heroes(self) -> None:
        from manim import RoundedRectangle

        assert short_cards.ShortWriteRTL is WriteRTL
        assert short_cards.short_write_rtl is write_rtl
        assert short_cards.ShortPopIn is PopIn
        assert short_cards.short_pop_in is pop_in

        # Simple single-bar metric indicators MUST stay clean 2D with WCAG 2.2 AA contrast
        bar = short_cards.short_rtl_bar(percent=72.0, width=5.4)
        assert getattr(bar, "is_three_d", False) is False
        assert isinstance(bar.track, RoundedRectangle)
        assert isinstance(bar.fill_bar, RoundedRectangle)
        assert short_theme.contrast_ratio(bar.fill_hex, bar.track_hex) >= 3.0
        assert short_theme.contrast_ratio(bar.border_hex, short_theme.SURFACE) >= 3.0

        card = short_cards.vertical_metric_card(
            label="الإنفاق النفطي",
            value_str="94%",
            percent_fill=94.0,
            caption="إيرادات الموازنة",
        )
        assert getattr(card, "is_three_d", False) is False
        assert getattr(card.bar_mob, "is_three_d", False) is False
        assert isinstance(card.bar_mob.track, RoundedRectangle)
        assert isinstance(card.bar_mob.fill_bar, RoundedRectangle)
        assert short_theme.contrast_ratio(card.label_mob.fg_hex, short_theme.SURFACE) >= 4.5
        assert short_theme.contrast_ratio(card.stat_mob.fg_hex, short_theme.SURFACE) >= 4.5
        assert short_theme.contrast_ratio(card.caption_mob.fg_hex, short_theme.SURFACE) >= 4.5
        assert short_theme.contrast_ratio(card.bar_mob.fill_hex, card.bar_mob.track_hex) >= 3.0
        assert short_theme.contrast_ratio(card.bar_mob.border_hex, short_theme.SURFACE) >= 3.0
        assert hasattr(card, "bar_mob")
        assert hasattr(card, "stat_mob")

        # Genuinely complex 3D heroes MUST remain 3D
        orbital = short_cards.vertical_3d_orbital_network(
            title="الشبكة الرقمية",
            center_label="العراق",
            node_labels=["بغداد", "البصرة", "أربيل"],
        )
        assert getattr(orbital, "is_three_d", False) is True
        assert getattr(orbital, "three_d_source", "") == "components.three_d.orbital_network_3d"

        tower = short_cards.vertical_3d_tower_stack(
            title="البنية التحتية",
            tower_label="المصارف",
            floors=4,
        )
        assert getattr(tower, "is_three_d", False) is True
        assert getattr(tower, "three_d_source", "") == "components.three_d.building_tower_3d"

    def test_shorts_scene_no_static_holds_over_4s_and_sfx_teardown_export(self, tmp_path: Path) -> None:
        source = (REPO_ROOT / "videos" / "iraq-digital-govt" / "shorts" / "scene.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "wait":
                if node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, (int, float)):
                    assert node.args[0].value <= 4.0, f"Static hold > 4.0s at line {node.lineno}"

        s = short_scene.VerticalShortScene()
        s.sfx_timeline_path = tmp_path / "short_sfx.timeline.json"
        s.sfx_events = [
            {"t": 0.5, "preset": "hero_pop"},
            {"t": 22.8, "preset": "loop_bridge_riser"},
        ]
        s.tear_down()

        assert s.sfx_timeline_path.exists()
        payload = json.loads(s.sfx_timeline_path.read_text(encoding="utf-8"))
        assert "sounds" in payload
        assert len(payload["sounds"]) == 2
        presets = [entry["preset"] for entry in payload["sounds"]]
        assert "hero_pop" in presets
        assert "loop_bridge_riser" in presets

    def test_shorts_captions_9_16_safe_zone_and_contrast(self) -> None:
        cues = [
            short_captions.CaptionCue(0.0, 2.0, "العراق أنفق تريليون دولار"),
            short_captions.CaptionCue(2.0, 4.0, "أين ذهبت هذه الأموال؟"),
        ]
        # Safe cue succeeds
        vtt = short_captions.export_webvtt(cues, line_percent=62, position_percent=44)
        report = short_captions.validate_webvtt(vtt)
        assert report["ok"] is True
        assert report["errors"] == []

        # Unsafe bottom zone (> 65%) is rejected
        with pytest.raises(ValueError, match="safe"):
            short_captions.export_webvtt(cues, line_percent=80)

        # Unsafe right-rail zone (> 82%) is rejected
        with pytest.raises(ValueError, match="safe"):
            short_captions.export_webvtt(cues, position_percent=90)

        # Opacity and contrast checks
        assert short_captions.MIN_CAPTION_BACKING_OPACITY >= 0.85
        contrast = short_captions.verify_caption_bright_frame_contrast()
        assert contrast["ok"] is True
        assert contrast["contrast_ratio"] >= 4.5


class TestWave8ECodeHygiene:
    """AST-level checks for PEP 585 typing and explicit subprocess timeouts."""

    @pytest.mark.parametrize("rel_path", ["build_video.py", "pipeline/audio_master.py"])
    def test_pep585_collections_abc_imports(self, rel_path: str) -> None:
        deprecated_typing_abcs = {
            "Callable",
            "Iterable",
            "Iterator",
            "Mapping",
            "MutableMapping",
            "MutableSequence",
            "Sequence",
        }
        tree = ast.parse((REPO_ROOT / rel_path).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module == "typing":
                imported = {alias.name for alias in node.names}
                overlap = imported & deprecated_typing_abcs
                assert not overlap, f"{rel_path} still imports deprecated typing ABCs: {overlap}"

    @pytest.mark.parametrize("rel_path", ["build_video.py", "pipeline/audio_master.py", "videos/iraq-digital-govt/shorts/cards.py"])
    def test_all_subprocess_calls_have_explicit_timeout(self, rel_path: str) -> None:
        tree = ast.parse((REPO_ROOT / rel_path).read_text(encoding="utf-8"))
        checked = 0
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "subprocess"
                and node.func.attr in {"run", "check_output", "check_call"}
            ):
                checked += 1
                kw_names = {kw.arg for kw in node.keywords}
                assert "timeout" in kw_names, f"{rel_path}:{node.lineno} subprocess.{node.func.attr} missing timeout="
        assert checked > 0
