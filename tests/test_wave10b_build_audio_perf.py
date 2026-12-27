"""Wave 10B regression & benchmark tests for Build Cache, Parallel Workers, and Audio/SFX Performance."""
from __future__ import annotations

import ast
import json
import sys
import threading
import time
import wave
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline import build_video  # noqa: E402
from pipeline import audio_master  # noqa: E402


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_fake_wav_file(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(48000)
        wf.writeframes(b"\x00\x00" * 480)
    return path


def _make_minimal_repo(tmp_path: Path) -> Path:
    """Create a lightweight repo copy with real shot class declarations for chapter hashing tests."""
    ep_chapters = tmp_path / "videos" / "iraq-digital-govt" / "chapters"
    ep_chapters.mkdir(parents=True, exist_ok=True)
    (tmp_path / "pipeline").mkdir(exist_ok=True)
    (tmp_path / "components").mkdir(exist_ok=True)
    (tmp_path / "assets").mkdir(exist_ok=True)
    (tmp_path / "build").mkdir(exist_ok=True)

    # Copy real shots*.py files so discover_shot_classes maps all real shot classes accurately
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
    return tmp_path


# ---------------------------------------------------------------------------
# 1. Build Cache & Incremental Invalidation Optimization
# ---------------------------------------------------------------------------

class TestChapterManifestProjectionAndHashReuse:
    def test_media_manifest_single_chapter_edit_invalidates_only_owning_chapter(self, tmp_path: Path) -> None:
        root = _make_minimal_repo(tmp_path)
        manifest_path = root / "assets" / "media_manifest.json"

        before = {
            n: build_video.compute_chapter_content_hash(n, repo_root=root)
            for n in range(1, 15)
        }

        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        edited = False
        for rec in data:
            if "S111ThreeTests" in (rec.get("shots") or []):
                rec["query"] = f"{rec.get('query', '')} [edited]"
                edited = True
                break
        assert edited, "Expected S111ThreeTests record in assets/media_manifest.json"
        manifest_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

        after = {
            n: build_video.compute_chapter_content_hash(n, repo_root=root)
            for n in range(1, 15)
        }
        changed = [n for n in range(1, 15) if before[n] != after[n]]
        assert changed == [14], f"Expected only chapter 14 to invalidate, got {changed}"

    def test_media_manifest_formatting_only_change_does_not_invalidate(self, tmp_path: Path) -> None:
        root = _make_minimal_repo(tmp_path)
        manifest_path = root / "assets" / "media_manifest.json"

        before = {
            n: build_video.compute_chapter_content_hash(n, repo_root=root)
            for n in range(1, 15)
        }
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        # Compact formatting + reversed key order should produce identical canonical projection
        reformatted = [dict(reversed(list(rec.items()))) for rec in data]
        manifest_path.write_text(json.dumps(reformatted, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

        after = {
            n: build_video.compute_chapter_content_hash(n, repo_root=root)
            for n in range(1, 15)
        }
        assert before == after

    def test_media_manifest_shared_realmedia_and_cross_chapter_shot_soundness(self, tmp_path: Path) -> None:
        root = _make_minimal_repo(tmp_path)
        manifest_path = root / "assets" / "media_manifest.json"

        # 1) Shared realmedia record invalidates all 14 chapters
        base = {n: build_video.compute_chapter_content_hash(n, repo_root=root) for n in range(1, 15)}
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        hit_realmedia = False
        for rec in data:
            if rec.get("path") == "baghdad_clean.jpg" or "realmedia" in (rec.get("shots") or []):
                rec["scrim_opacity"] = 0.55
                hit_realmedia = True
                break
        assert hit_realmedia
        manifest_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        after_rm = {n: build_video.compute_chapter_content_hash(n, repo_root=root) for n in range(1, 15)}
        assert [n for n in range(1, 15) if base[n] != after_rm[n]] == list(range(1, 15))

        # 2) Shared shots04_money record invalidates both chapter 4 and chapter 5 (CHAPTER_SHOT_DEPS)
        hit_money = False
        for rec in data:
            if "shots04_money" in (rec.get("shots") or []):
                rec["query"] = f"{rec.get('query', '')} [money-edit]"
                hit_money = True
                break
        assert hit_money
        manifest_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        after_money = {n: build_video.compute_chapter_content_hash(n, repo_root=root) for n in range(1, 15)}
        changed_money = [n for n in range(1, 15) if after_rm[n] != after_money[n]]
        assert changed_money == [4, 5], f"Expected chapters [4, 5] to invalidate, got {changed_money}"

        # 3) Empty or unmapped shots record conservatively invalidates all 14 chapters
        data.append({"path": "unmapped_global.jpg", "shots": []})
        manifest_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        after_empty = {n: build_video.compute_chapter_content_hash(n, repo_root=root) for n in range(1, 15)}
        assert [n for n in range(1, 15) if after_money[n] != after_empty[n]] == list(range(1, 15))

    def test_alignment_manifest_single_chapter_edit_invalidates_only_owning_chapter(self, tmp_path: Path) -> None:
        root = _make_minimal_repo(tmp_path)
        align_path = root / "build" / "alignment-manifest.json"
        align_data = {
            "chapters": {f"ch{n:02d}": {f"cue_{n}": float(n)} for n in range(1, 15)},
            "chapter_timings": {
                f"ch{n:02d}": {"duration": 30.0 + n, "xfade_dur": 0.45} for n in range(1, 15)
            },
        }
        align_path.write_text(json.dumps(align_data, indent=2), encoding="utf-8")

        before = {n: build_video.compute_chapter_content_hash(n, repo_root=root) for n in range(1, 15)}

        align_data["chapters"]["ch14"]["cue_14"] = 99.5
        align_path.write_text(json.dumps(align_data, indent=2), encoding="utf-8")

        after_cue = {n: build_video.compute_chapter_content_hash(n, repo_root=root) for n in range(1, 15)}
        assert [n for n in range(1, 15) if before[n] != after_cue[n]] == [14]

        # Editing ch03 chapter_timings invalidates only chapter 3
        align_data["chapter_timings"]["ch03"]["duration"] = 42.25
        align_path.write_text(json.dumps(align_data, indent=2), encoding="utf-8")
        after_timing = {n: build_video.compute_chapter_content_hash(n, repo_root=root) for n in range(1, 15)}
        assert [n for n in range(1, 15) if after_cue[n] != after_timing[n]] == [3]

    def test_manifest_fallback_soundness_for_non_list_and_flat_legacy_formats(self, tmp_path: Path) -> None:
        root = _make_minimal_repo(tmp_path)
        media_p = root / "assets" / "media_manifest.json"
        flat_align = root / "custom_flat_align.json"

        media_p.write_text('{"v": 1}', encoding="utf-8")
        flat_align.write_text('{"hook": 0.5}', encoding="utf-8")
        h0 = build_video.compute_chapter_content_hash(1, alignment_path=flat_align, repo_root=root)

        media_p.write_text('{"v": 2}', encoding="utf-8")
        h1 = build_video.compute_chapter_content_hash(1, alignment_path=flat_align, repo_root=root)
        assert h1 != h0

        flat_align.write_text('{"hook": 1.25}', encoding="utf-8")
        h2 = build_video.compute_chapter_content_hash(1, alignment_path=flat_align, repo_root=root)
        assert h2 != h1

        # Malformed JSON falls back to raw bytes safely
        media_p.write_text("{not valid json v1", encoding="utf-8")
        h3 = build_video.compute_chapter_content_hash(1, alignment_path=flat_align, repo_root=root)
        media_p.write_text("{not valid json v2", encoding="utf-8")
        h4 = build_video.compute_chapter_content_hash(1, alignment_path=flat_align, repo_root=root)
        assert h4 != h3

    def test_render_chapters_parallel_computes_hash_once_per_chapter(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        root = _make_minimal_repo(tmp_path)
        calls: list[int] = []
        orig_hash = build_video.compute_chapter_content_hash

        def spy_hash(chapter_num, *args, **kwargs):
            calls.append(chapter_num)
            return orig_hash(chapter_num, *args, **kwargs)

        def fake_run(cmd, **kwargs):
            cls_name = cmd[-1]
            src_file = Path(cmd[-2])
            out_mp4 = root / "media" / "videos" / src_file.stem / "720p30" / f"{cls_name}.mp4"
            out_mp4.parent.mkdir(parents=True, exist_ok=True)
            out_mp4.write_bytes(b"mp4")
            return SimpleNamespace(returncode=0)

        monkeypatch.setattr(build_video, "compute_chapter_content_hash", spy_hash)
        monkeypatch.setattr(build_video.subprocess, "run", fake_run)

        # Sequential path (workers=1) calls render_chapter with precomputed_hash
        out_seq = build_video.render_chapters_parallel(
            [1, 2, 3],
            mode="preview",
            workers=1,
            resume=False,
            state_path=tmp_path / "state_seq.json",
            output_dir=tmp_path / "out_seq",
            repo_root=root,
        )
        assert len(out_seq) == 3
        assert calls == [1, 2, 3], f"Expected 1 hash call per chapter, got {calls}"

        # Direct _render_chapter_worker call with precomputed_hash also invokes 0 extra hash calls
        calls.clear()
        ch_num, out_str, returned_hash = build_video._render_chapter_worker(
            (4, "preview", None, tmp_path / "out_par", 60, root, "precomputed-sha256")
        )
        assert ch_num == 4
        assert Path(out_str).is_file()
        assert returned_hash == "precomputed-sha256"
        assert calls == [], f"Expected 0 recomputed hash calls in worker, got {calls}"


# ---------------------------------------------------------------------------
# 2. Parallel Chapter/Shot Worker Pool Scheduling
# ---------------------------------------------------------------------------

class TestBatchParallelWorkerPool:
    def test_run_batch_parallel_validation_ordering_and_error_aggregation(self) -> None:
        with pytest.raises(ValueError, match="workers must be >= 1"):
            build_video._run_batch_parallel(["a"], lambda x: x, workers=0)

        # Out-of-order completion still preserves exact input order
        delays = {"a": 0.08, "b": 0.01, "c": 0.05, "d": 0.02}
        lock = threading.Lock()
        active = 0
        max_active = 0

        def worker(item: str) -> str:
            nonlocal active, max_active
            with lock:
                active += 1
                max_active = max(max_active, active)
            try:
                time.sleep(delays[item])
                return f"done:{item}"
            finally:
                with lock:
                    active -= 1

        res = build_video._run_batch_parallel(["a", "b", "c", "d"], worker, workers=4, key_fn=str)
        assert res == ["done:a", "done:b", "done:c", "done:d"]
        assert max_active > 1

        # Deterministic sorted failure aggregation in BatchBuildError
        def flaky(item: str) -> str:
            if item in ("z_item", "a_item"):
                raise RuntimeError(f"boom-{item}")
            return item

        with pytest.raises(build_video.BatchBuildError) as exc_info:
            build_video._run_batch_parallel(["z_item", "ok_item", "a_item"], flaky, workers=3, key_fn=str)
        err = exc_info.value
        assert list(err.failures.keys()) == ["z_item", "a_item"] or set(err.failures.keys()) == {"a_item", "z_item"}
        assert "a_item: boom-a_item; z_item: boom-z_item" in str(err)

    def test_render_smoke_stills_parallel_overlap_isolated_media_dir_and_cleanup(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        lock = threading.Lock()
        active = 0
        max_active = 0
        seen_media_dirs: list[Path] = []

        def fake_run(cmd, **kwargs):
            nonlocal active, max_active
            assert "--media_dir" in cmd
            m_dir = Path(cmd[cmd.index("--media_dir") + 1])
            cls_name = cmd[-1]
            with lock:
                active += 1
                max_active = max(max_active, active)
                seen_media_dirs.append(m_dir)
            try:
                time.sleep(0.06)
                png = m_dir / "images" / f"{cls_name}_ManimCE_v0.22.0.png"
                png.parent.mkdir(parents=True, exist_ok=True)
                png.write_bytes(f"png:{cls_name}".encode("utf-8"))
                return SimpleNamespace(returncode=0)
            finally:
                with lock:
                    active -= 1

        monkeypatch.setattr(build_video.subprocess, "run", fake_run)
        produced = build_video.render_smoke_stills(
            out_dir=tmp_path / "smoke_out",
            modified_only=False,
            workers=3,
        )
        expected_names = [t[2] for t in build_video.DEFAULT_SMOKE_TARGETS]
        assert [p.name for p in produced] == expected_names
        assert max_active > 1
        assert len(set(seen_media_dirs)) == len(expected_names)
        for d in seen_media_dirs:
            assert not d.exists(), f"Expected temp media dir cleaned up: {d}"

    def test_render_shots_parallel_overlap_atomic_promotion_and_ordering(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        root = _make_minimal_repo(tmp_path)
        lock = threading.Lock()
        active = 0
        max_active = 0
        seen_media_dirs: list[Path] = []

        def fake_run(cmd, **kwargs):
            nonlocal active, max_active
            assert "--media_dir" in cmd
            m_dir = Path(cmd[cmd.index("--media_dir") + 1])
            shot_name = cmd[-1]
            src_stem = Path(cmd[-2]).stem
            with lock:
                active += 1
                max_active = max(max_active, active)
                seen_media_dirs.append(m_dir)
            try:
                time.sleep(0.06)
                mp4 = m_dir / "videos" / src_stem / "720p30" / f"{shot_name}.mp4"
                mp4.parent.mkdir(parents=True, exist_ok=True)
                mp4.write_bytes(f"video:{shot_name}".encode("utf-8"))
                return SimpleNamespace(returncode=0)
            finally:
                with lock:
                    active -= 1

        monkeypatch.setattr(build_video.subprocess, "run", fake_run)
        shots = ["S01Hook", "S02NoLaw", "S03Pocket"]
        outputs = build_video.render_shots_parallel(
            shots, mode="preview", workers=3, repo_root=root,
        )
        assert [p.name for p in outputs] == [f"{s}.mp4" for s in shots]
        for p in outputs:
            assert p.is_file()
            assert str(root / "media" / "videos") in str(p)
        assert max_active > 1
        assert len(set(seen_media_dirs)) == 3
        for d in seen_media_dirs:
            assert not d.exists(), f"Expected temp shot media dir cleaned up: {d}"

    def test_render_all_shorts_and_export_all_shorts_parallel_speedup_and_order(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        build_video._ensure_repo_root_import_order()
        from shorts.scene import SHORTS_CATALOG

        expected_slugs = list(SHORTS_CATALOG.keys())
        lock = threading.Lock()
        active = 0
        max_active = 0
        media_dirs: list[Path | None] = []

        def fake_render_native_short(
            scene_name,
            *,
            out_path=None,
            resolution="1080,1920",
            fps=30,
            timeout=900,
            repo_root=REPO_ROOT,
            media_dir=None,
        ):
            nonlocal active, max_active
            with lock:
                active += 1
                max_active = max(max_active, active)
                media_dirs.append(Path(media_dir) if media_dir is not None else None)
            try:
                time.sleep(0.05)
                out = Path(out_path)
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(f"short:{scene_name}".encode("utf-8"))
                return out
            finally:
                with lock:
                    active -= 1

        monkeypatch.setattr(build_video, "render_native_short", fake_render_native_short)

        t0 = time.perf_counter()
        seq_res = build_video.render_all_shorts(out_dir=tmp_path / "seq", workers=1)
        seq_elapsed = time.perf_counter() - t0
        assert list(seq_res.keys()) == expected_slugs
        assert max_active == 1

        media_dirs.clear()
        max_active = 0
        t1 = time.perf_counter()
        par_res = build_video.render_all_shorts(out_dir=tmp_path / "par", workers=4)
        par_elapsed = time.perf_counter() - t1
        assert list(par_res.keys()) == expected_slugs
        assert max_active > 1
        assert all(d is not None for d in media_dirs)
        assert len(set(media_dirs)) == len(expected_slugs)
        assert all(not d.exists() for d in media_dirs if d is not None)
        assert par_elapsed < seq_elapsed * 0.85, (
            f"Expected parallel render_all_shorts ({par_elapsed:.3f}s) faster than sequential ({seq_elapsed:.3f}s)"
        )

        # Also verify export_all_shorts parallel execution & catalog order
        media_dirs.clear()
        max_active = 0
        exp_res = build_video.export_all_shorts(
            out_dir=tmp_path / "exp_out",
            captions_dir=tmp_path / "exp_caps",
            workers=4,
        )
        assert [r["slug"] for r in exp_res] == expected_slugs
        assert max_active > 1
        assert len(set(media_dirs)) == len(expected_slugs)

    def test_cli_dry_run_includes_workers_and_smoke_forwards_workers(
        self, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
    ) -> None:
        build_video.main(["--dry-run", "--workers", "4"])
        payload = json.loads(capsys.readouterr().out)
        assert payload["workers"] == 4

        recorded: list[dict[str, object]] = []

        def fake_smoke(*, shots=None, modified_only=True, base_ref=None, workers=1):
            recorded.append({"workers": workers, "modified_only": modified_only})
            return []

        monkeypatch.setattr(build_video, "render_smoke_stills", fake_smoke)
        build_video.main(["--smoke", "--all-smoke", "--workers", "3"])
        assert recorded == [{"workers": 3, "modified_only": False}]


# ---------------------------------------------------------------------------
# 3. Vectorized NumPy SFX Synthesis & Bulk PCM Packing
# ---------------------------------------------------------------------------

class TestVectorizedSfxSynthesisAndBulkPacking:
    @pytest.mark.parametrize("preset_key", sorted(audio_master.SFX_PRESETS.keys()))
    def test_numpy_vs_stdlib_waveform_parity_mono_and_stereo(
        self, preset_key: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        assert audio_master._np is not None, "NumPy must be available in test environment"

        # Float64 sample-level parity
        arr_np = audio_master._synthesize_mono_array(preset_key, sample_rate=16000)
        list_std = audio_master._synthesize_mono_samples_stdlib(preset_key, sample_rate=16000)
        assert len(arr_np) == len(list_std)
        max_float_diff = float(np.max(np.abs(arr_np - np.asarray(list_std, dtype=np.float64))))
        assert max_float_diff < 1e-10, f"{preset_key}: max float diff {max_float_diff}"

        # WAV PCM parity for both mono and stereo
        for ch in (1, 2):
            np_wav = tmp_path / f"{preset_key}_np_ch{ch}.wav"
            std_wav = tmp_path / f"{preset_key}_std_ch{ch}.wav"
            audio_master.synthesize_sfx_wav(preset_key, np_wav, sample_rate=16000, channels=ch)
            monkeypatch.setattr(audio_master, "_np", None)
            try:
                audio_master.synthesize_sfx_wav(preset_key, std_wav, sample_rate=16000, channels=ch)
            finally:
                monkeypatch.setattr(audio_master, "_np", np)

            with wave.open(str(np_wav), "rb") as w_np, wave.open(str(std_wav), "rb") as w_std:
                assert w_np.getparams()[:4] == w_std.getparams()[:4]
                pcm_np = np.frombuffer(w_np.readframes(w_np.getnframes()), dtype="<i2")
                pcm_std = np.frombuffer(w_std.readframes(w_std.getnframes()), dtype="<i2")
                assert pcm_np.shape == pcm_std.shape
                max_lsb = int(np.max(np.abs(pcm_np.astype(np.int32) - pcm_std.astype(np.int32))))
                assert max_lsb <= 1, f"{preset_key} ch={ch}: max PCM diff {max_lsb} LSB"

    def test_synthesize_sfx_wav_never_calls_struct_pack_per_sample(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        orig_pack = audio_master.struct.pack
        pack_fmts: list[str] = []

        def spy_struct_pack(fmt, *args, **kwargs):
            pack_fmts.append(str(fmt))
            assert fmt not in ("<h", "<hh"), f"synthesize_sfx_wav called per-sample struct.pack({fmt!r})"
            return orig_pack(fmt, *args, **kwargs)

        monkeypatch.setattr(audio_master.struct, "pack", spy_struct_pack)

        # NumPy path (mono & stereo)
        audio_master.synthesize_sfx_wav("tension_swell", tmp_path / "np_st.wav", sample_rate=16000, channels=2)
        audio_master.synthesize_sfx_wav("hero_pop", tmp_path / "np_mo.wav", sample_rate=16000, channels=1)

        # Stdlib fallback path (array("h") bulk packing, mono & stereo)
        monkeypatch.setattr(audio_master, "_np", None)
        audio_master.synthesize_sfx_wav("tension_swell", tmp_path / "std_st.wav", sample_rate=16000, channels=2)
        audio_master.synthesize_sfx_wav("hero_pop", tmp_path / "std_mo.wav", sample_rate=16000, channels=1)

        # Only wave.py's header writes should invoke struct.pack (a handful of calls total, never per-sample)
        assert len(pack_fmts) <= 16, f"Unexpectedly high struct.pack call count: {len(pack_fmts)}"

    def test_ensure_all_sfx_assets_cold_benchmark_beats_baseline(self, tmp_path: Path) -> None:
        t0 = time.perf_counter()
        resolved = audio_master.ensure_all_sfx_assets(sfx_dir=tmp_path / "sfx", sample_rate=48000)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        assert len(resolved) == len(audio_master.SFX_PRESETS)
        for p in resolved.values():
            assert p.is_file() and p.stat().st_size > 44
        # Baseline pure-Python loops took 1,249.7 ms; vectorized NumPy should be well under 500 ms
        assert elapsed_ms < 500.0, f"Cold ensure_all_sfx_assets took {elapsed_ms:.1f} ms (expected < 500 ms)"


# ---------------------------------------------------------------------------
# 4. Parallel FFmpeg/FFprobe & Duplicate Removal
# ---------------------------------------------------------------------------

class TestParallelFfmpegAndFfprobe:
    def test_single_build_master_sfx_timeline_definition_in_ast(self) -> None:
        tree = ast.parse((REPO_ROOT / "pipeline" / "build_video.py").read_text(encoding="utf-8"))
        defs = [
            node.lineno
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == "build_master_sfx_timeline"
        ]
        assert len(defs) == 1, f"Expected single build_master_sfx_timeline definition, found at lines {defs}"

    def test_build_master_sfx_timeline_probes_chapters_concurrently(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        vids: list[Path] = []
        for i in range(1, 9):
            vp = tmp_path / f"Chapter{i:02d}.mp4"
            vp.write_bytes(b"mp4")
            vids.append(vp)

        lock = threading.Lock()
        active = 0
        max_active = 0

        def fake_probe(path, timeout=30):
            nonlocal active, max_active
            with lock:
                active += 1
                max_active = max(max_active, active)
            try:
                time.sleep(0.05)
                idx = int(Path(path).stem.replace("Chapter", ""))
                return 10.0 + idx
            finally:
                with lock:
                    active -= 1

        monkeypatch.setattr(audio_master, "probe_media_duration", fake_probe)
        merged, out_tl = build_video.build_master_sfx_timeline(
            chapter_videos=vids,
            build_dir=tmp_path / "build",
            out_path=tmp_path / "build" / "sfx.timeline.json",
        )
        assert max_active > 1
        assert out_tl.is_file()
        assert [c["chapter_id"] for c in merged["chapters"]] == [f"ch{i:02d}" for i in range(1, 9)]

    def test_concat_chapters_mezzanine_probes_chapters_concurrently_in_order(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        vids = [tmp_path / f"ch{i:02d}.mp4" for i in range(1, 7)]
        for vp in vids:
            vp.write_bytes(b"mp4")

        lock = threading.Lock()
        active = 0
        max_active = 0
        captured_durations: list[float] = []

        def fake_probe(path, timeout=30):
            nonlocal active, max_active
            with lock:
                active += 1
                max_active = max(max_active, active)
            try:
                time.sleep(0.05)
                idx = int(Path(path).stem.replace("ch", ""))
                return 20.0 + idx
            finally:
                with lock:
                    active -= 1

        orig_build_cmd = audio_master.build_concat_chapters_cmd

        def spy_build_cmd(video_paths, out_path, durations=None, **kwargs):
            captured_durations.extend(durations or [])
            return orig_build_cmd(video_paths, out_path, durations=durations, **kwargs)

        monkeypatch.setattr(audio_master, "probe_media_duration", fake_probe)
        monkeypatch.setattr(audio_master, "build_concat_chapters_cmd", spy_build_cmd)
        monkeypatch.setattr(audio_master.subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=0))

        audio_master.concat_chapters_mezzanine(vids, tmp_path / "mezz.mkv")
        assert max_active > 1
        assert captured_durations == [21.0, 22.0, 23.0, 24.0, 25.0, 26.0]

    def test_export_dubbing_stems_concurrent_render_verify_and_deterministic_manifest(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        voice = _make_fake_wav_file(tmp_path / "voice.wav")
        dub = _make_fake_wav_file(tmp_path / "dub_en.wav")
        out_dir = tmp_path / "stems"

        lock = threading.Lock()
        render_active = 0
        max_render_active = 0
        probe_active = 0
        max_probe_active = 0
        sfx_done = threading.Event()
        me_saw_sfx_done = False

        def fake_dialogue(src, dest, **kwargs):
            nonlocal render_active, max_render_active
            with lock:
                render_active += 1
                max_render_active = max(max_render_active, render_active)
            try:
                time.sleep(0.06)
                _make_fake_wav_file(Path(dest))
            finally:
                with lock:
                    render_active -= 1

        def fake_sfx(cues, dest, **kwargs):
            nonlocal render_active, max_render_active
            with lock:
                render_active += 1
                max_render_active = max(max_render_active, render_active)
            try:
                time.sleep(0.04)
                _make_fake_wav_file(Path(dest))
                sfx_done.set()
            finally:
                with lock:
                    render_active -= 1

        def fake_me(sfx_wav, dest, **kwargs):
            nonlocal me_saw_sfx_done
            me_saw_sfx_done = sfx_done.is_set() and Path(sfx_wav).is_file()
            time.sleep(0.03)
            _make_fake_wav_file(Path(dest))

        def fake_probe_audio(wav_path, timeout=30):
            nonlocal probe_active, max_probe_active
            with lock:
                probe_active += 1
                max_probe_active = max(max_probe_active, probe_active)
            try:
                time.sleep(0.05)
                return {
                    "codec_name": audio_master.DUBBING_STEM_CODEC,
                    "sample_rate": audio_master.DUBBING_STEM_SAMPLE_RATE,
                    "channels": audio_master.DUBBING_STEM_CHANNELS,
                    "bit_depth": audio_master.DUBBING_STEM_BIT_DEPTH,
                    "duration": 5.0,
                }
            finally:
                with lock:
                    probe_active -= 1

        monkeypatch.setattr(audio_master, "_render_dialogue_stem", fake_dialogue)
        monkeypatch.setattr(audio_master, "_render_sfx_bus_stem", fake_sfx)
        monkeypatch.setattr(audio_master, "_render_me_stem", fake_me)
        monkeypatch.setattr(audio_master, "probe_audio_stream", fake_probe_audio)

        # Invalid dub_voice_path fails fast before any render starts
        with pytest.raises(ValueError, match="traversal"):
            audio_master.export_dubbing_stems(
                voice, out_dir, duration=5.0, dub_voice_path="../escape.wav",
            )
        assert max_render_active == 0

        res = audio_master.export_dubbing_stems(
            voice, out_dir, duration=5.0, dub_voice_path=dub,
        )
        assert max_render_active > 1, "Expected concurrent stem rendering"
        assert me_saw_sfx_done, "Expected _render_me_stem to run strictly after _render_sfx_bus_stem"
        assert max_probe_active > 1, "Expected concurrent stem ffprobe verification"

        manifest_raw = json.loads(res["manifest_path"].read_text(encoding="utf-8"))
        assert list(manifest_raw["stems"].keys()) == [
            "dialogue_ar_iq",
            "sfx_bus_48khz",
            "me_stem_48khz",
            "dub_en_guide",
        ]

    def test_finalize_master_overlaps_finalize_and_export_dubbing_stems(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        lock = threading.Lock()
        active = 0
        max_active = 0

        def fake_run(cmd, **kwargs):
            nonlocal active, max_active
            assert "timeout" in kwargs and kwargs["timeout"] > 0
            with lock:
                active += 1
                max_active = max(max_active, active)
            try:
                time.sleep(0.08)
                return SimpleNamespace(returncode=0, stdout="", stderr="")
            finally:
                with lock:
                    active -= 1

        def fake_export(voice_path, out_dir, **kwargs):
            nonlocal active, max_active
            with lock:
                active += 1
                max_active = max(max_active, active)
            try:
                time.sleep(0.08)
                return {"out_dir": Path(out_dir)}
            finally:
                with lock:
                    active -= 1

        monkeypatch.setattr(audio_master.subprocess, "run", fake_run)
        monkeypatch.setattr(audio_master, "export_dubbing_stems", fake_export)

        out = audio_master.finalize_master(
            "in.mp4",
            "voice.wav",
            tmp_path / "master.mp4",
            timeline_path="sfx.json",
            music_path="bed.wav",
            export_stems_dir=tmp_path / "stems",
            timeout=120,
        )
        assert out == tmp_path / "master.mp4"
        assert max_active == 2, f"Expected finalize.py and export_dubbing_stems to overlap, max_active={max_active}"
