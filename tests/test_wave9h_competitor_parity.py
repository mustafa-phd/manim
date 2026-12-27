"""Wave 9H Regression Suite — Competitor Parity (All 6 AlS7lr2xlYA Insights) + Real-Photo Priority.

Covers:
  1. Watch mode hardening (default action, error survival, error state persistence),
     alignment/cue cache hash invalidation, and vectorized visual diff + threshold gate.
  2. Shorts batch audio mastering (-14 LUFS / -1 dBTP), AR+EN captions, readable 9:16
     caption sizing, and Makefile SHORT_SCENE + --ab-variants fixes.
  3. Complete release bundle (Shorts, per-Short captions, unified dubbing_stems, 3-variant
     thumbnail manifest), Short-caption scoping & optional ffprobe for text-only bundles.
  4. Cue-keyed English captions (zero positional index-shift desync), Shorts EN export,
     approved كوكل terminology, and 4th-stem MLA dubbing mix/mux workflow.
  5. Scaffolded demo defaults & Makefile guards, Typst/espeak-ng preflight hints,
     real-photo backdrop in template/src/video.py, and build_video --dry-run / --log-level.
  6. Monotonic cross-chapter voiceover alignment cursor & crossfade duration padding.
  7. Owner real-photo 4K background priority with subtle dark scrim (WCAG 2.2 AA).
"""
from __future__ import annotations

import json
import shutil
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
TEMPLATE_SCRIPTS = REPO_ROOT / "template" / "scripts"
if str(TEMPLATE_SCRIPTS) not in sys.path:
    sys.path.append(str(TEMPLATE_SCRIPTS))

import audio_master
import build_video
import media_selector
import qc_local
from components import cues as cues_mod
from components import plates as plates_mod
from components import sync as sync_mod
from scripts import localization_and_publish as lp


# ===========================================================================
# 1. Watch Mode Hardening, Cache Hash & Visual Diff Gate
# ===========================================================================


def test_watch_mode_survives_render_error_and_persists_state(tmp_path: Path):
    target = tmp_path / "shot_demo.py"
    target.write_text("x = 1\n", encoding="utf-8")
    err_state = tmp_path / "last_error.json"

    calls: list[int] = []

    def flaky_callback(_changed: list[Path]) -> None:
        calls.append(len(calls) + 1)
        if len(calls) == 1:
            raise SyntaxError("intentional syntax error during edit")

    stop_evt = threading.Event()

    def editor() -> None:
        time.sleep(0.05)
        target.write_text("x = 2\n", encoding="utf-8")
        time.sleep(0.10)
        target.write_text("x = 3\n", encoding="utf-8")
        time.sleep(0.10)
        stop_evt.set()

    t = threading.Thread(target=editor, daemon=True)
    t.start()
    triggered = build_video.watch_and_rerender(
        [target],
        flaky_callback,
        poll_interval=0.02,
        stop_event=stop_evt,
        error_state_path=err_state,
    )
    t.join(timeout=2.0)

    assert len(triggered) >= 2, "Watch loop must continue after a callback exception"
    assert len(calls) >= 2
    saved = build_video.load_error_state(err_state)
    assert saved is not None
    assert saved["error_type"] == "SyntaxError"
    assert "intentional syntax error" in saved["message"]
    assert saved["stage"] == "watch_rerender"


def test_standalone_watch_defaults_to_preview_in_dry_run(capsys):
    build_video.main(["--watch", "--dry-run"])
    out = json.loads(capsys.readouterr().out)
    assert out["dry_run"] is True
    assert out["watch"] is True
    assert out["mode"] == "preview"


def test_chapter_content_hash_invalidates_on_alignment_and_cue_files(tmp_path: Path):
    (tmp_path / "build").mkdir(parents=True)
    (tmp_path / "assets").mkdir(parents=True)
    (tmp_path / "components").mkdir(parents=True)
    (tmp_path / "components" / "sync.py").write_text("# sync\n", encoding="utf-8")
    (tmp_path / "ch01_opening.py").write_text("# ch01\n", encoding="utf-8")

    h_initial = build_video.compute_chapter_content_hash(1, repo_root=tmp_path)

    # Updating default build/alignment-manifest.json invalidates hash
    align_p = tmp_path / "build" / "alignment-manifest.json"
    align_p.write_text('{"chapters": {"ch01": {"a": {"start": 1.0}}}}', encoding="utf-8")
    h_after_align = build_video.compute_chapter_content_hash(1, repo_root=tmp_path)
    assert h_after_align != h_initial

    # Updating per-chapter build/cues-ch01-asr.json invalidates hash
    cue_p = tmp_path / "build" / "cues-ch01-asr.json"
    cue_p.write_text('{"a": {"start": 1.2}}', encoding="utf-8")
    h_after_cue = build_video.compute_chapter_content_hash(1, repo_root=tmp_path)
    assert h_after_cue != h_after_align


def test_vectorized_visual_diff_and_threshold_gate(tmp_path: Path):
    img_a = tmp_path / "a.png"
    img_b = tmp_path / "b.png"
    diff_out = tmp_path / "diff.png"
    Image.new("RGB", (120, 80), (10, 20, 30)).save(img_a)
    Image.new("RGB", (120, 80), (10, 20, 30)).save(img_b)

    same = build_video._compute_visual_diff(img_a, img_b, diff_out)
    assert same["mae"] == 0.0
    assert same["max_diff"] == 0
    assert same["changed_pixel_ratio"] == 0.0
    assert diff_out.is_file()

    # Different image fails threshold gate with exit code 1
    Image.new("RGB", (120, 80), (60, 70, 80)).save(img_b)
    diff = build_video._compute_visual_diff(img_a, img_b, diff_out)
    assert diff["mae"] == pytest.approx(50.0, abs=0.01)
    assert diff["max_diff"] == 50
    assert diff["changed_pixel_ratio"] == 1.0

    # CLI --frame --diff --diff-threshold returns exit code 1 when MAE > threshold
    out_frame = tmp_path / "frame.png"
    with pytest.raises(SystemExit) as exc:
        build_video.main([
            "--frame", "0",
            "--video", str(img_a),
            "--out", str(out_frame),
            "--diff", str(img_b),
            "--diff-threshold", "5.0",
        ])
    assert exc.value.code == 1


# ===========================================================================
# 2. Shorts Batch Mastering, Captions & Makefile
# ===========================================================================


def test_vertical_short_cmd_uses_readable_9x16_caption_font_sizing():
    cmd_1080 = audio_master.build_vertical_short_cmd(
        "in.mp4", "out.mp4", subtitles_srt="deliver/captions_short.ar.srt", width=1080, height=1920
    )
    vf_1080 = cmd_1080[cmd_1080.index("-vf") + 1]
    assert f"FontSize={audio_master.SHORT_CAPTION_FONT_SIZE_1080}" in vf_1080
    assert audio_master.SHORT_CAPTION_FONT_SIZE_1080 >= 42

    cmd_4k = audio_master.build_vertical_short_cmd(
        "in.mp4", "out.mp4", subtitles_srt="deliver/captions_short.ar.srt", width=2160, height=3840
    )
    vf_4k = cmd_4k[cmd_4k.index("-vf") + 1]
    assert f"FontSize={audio_master.SHORT_CAPTION_FONT_SIZE_4K}" in vf_4k
    assert audio_master.SHORT_CAPTION_FONT_SIZE_4K >= 84


def test_render_all_shorts_masters_audio_and_exports_ar_en_captions(tmp_path: Path, monkeypatch):
    mastered_calls: list[dict] = []

    def fake_render_native(scene_name, out_path, **_kw):
        p = Path(out_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"fake-mp4")
        return p

    def fake_master(in_vid, out_vid, **kw):
        p = Path(out_vid)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"mastered-mp4")
        mastered_calls.append({"in": str(in_vid), "out": str(out_vid), **kw})
        return p

    monkeypatch.setattr(build_video, "render_native_short", fake_render_native)
    monkeypatch.setattr(audio_master, "render_vertical_short", fake_master)

    out_dir = tmp_path / "shorts"
    cap_dir = tmp_path / "deliver"
    outputs = build_video.render_all_shorts(
        out_dir=out_dir,
        resolution="1080,1920",
        fps=30,
        repo_root=REPO_ROOT,
        master_audio=True,
        export_captions=True,
        burn_captions=True,
        captions_out_dir=cap_dir,
    )

    assert len(outputs) == 5
    assert len(mastered_calls) == 5
    for call in mastered_calls:
        assert call["subtitles_srt"] is not None
        assert Path(call["subtitles_srt"]).is_file()
    for slug in outputs:
        assert (cap_dir / f"captions_short_{slug}.ar.srt").is_file()
        assert (cap_dir / f"captions_short_{slug}.en.srt").is_file()
        assert (cap_dir / f"captions_short_{slug}.en.vtt").is_file()


def test_root_makefile_fixes_short_scene_and_ab_variants():
    mk = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
    assert "shorts/scene.py $(SHORT_SCENE)" in mk
    assert "shorts/scene.py IraqTrillionShortScene" not in mk
    assert "thumbnail_gen.py --ab-variants" in mk
    assert "STEMS_DIR   ?= deliver/dubbing_stems" in mk


# ===========================================================================
# 3. Complete Release Bundle, Stems & 3-Variant Thumbnails
# ===========================================================================


def test_complete_release_bundle_discovery_and_text_only_packaging_without_ffprobe(tmp_path: Path, monkeypatch):
    import package_delivery

    deliver = tmp_path / "deliver"
    (deliver / "thumbnails").mkdir(parents=True)
    (deliver / "shorts").mkdir(parents=True)
    (deliver / "dubbing_stems").mkdir(parents=True)

    # Long-form captions ending at 00:30:00,000 + Short captions ending at 00:00:25,000
    (deliver / "captions.ar.srt").write_text(
        "1\n00:00:00,000 --> 00:30:00,000\nمرحبا\n", encoding="utf-8"
    )
    (deliver / "captions_short_s1.ar.srt").write_text(
        "1\n00:00:00,000 --> 00:00:25,000\nمقطع قصير\n", encoding="utf-8"
    )
    (deliver / "captions_short_s1.en.srt").write_text(
        "1\n00:00:00,000 --> 00:00:25,000\nShort clip\n", encoding="utf-8"
    )
    (deliver / "thumbnails" / "variant_a.png").write_bytes(b"pngA")
    (deliver / "thumbnails" / "manifest.json").write_text('{"variant_count": 3}', encoding="utf-8")
    (deliver / "shorts" / "short01_1080x1920.mp4").write_bytes(b"mp4")
    (deliver / "dubbing_stems" / "dialogue_ar_iq.wav").write_bytes(b"wav")
    (deliver / "dubbing_stems" / "stems_manifest.json").write_text("{}", encoding="utf-8")

    discovered = build_video.discover_default_package_files(repo_root=tmp_path)
    names = [p.name for p in discovered]
    assert "captions_short_s1.ar.srt" in names
    assert "captions_short_s1.en.srt" in names
    assert "short01_1080x1920.mp4" in names
    assert "dialogue_ar_iq.wav" in names
    assert "stems_manifest.json" in names
    assert any(p.name == "manifest.json" and p.parent.name == "thumbnails" for p in discovered)

    # Text-only bundle with long-form chapters + Short captions + thumbnails/manifest.json
    # must succeed even when ffprobe is unavailable!
    chapters_txt = tmp_path / "chapters.txt"
    chapters_txt.write_text("00:00 Intro\n15:00 Deep Dive\n", encoding="utf-8")
    monkeypatch.setattr(shutil, "which", lambda _cmd: None)

    pkg_out = tmp_path / "release_pkg"
    package_delivery.main([
        "--out", str(pkg_out),
        "--chapters", str(chapters_txt),
        "--files",
        str(deliver / "captions.ar.srt"),
        str(deliver / "captions_short_s1.ar.srt"),
        str(deliver / "captions_short_s1.en.srt"),
        str(deliver / "thumbnails" / "manifest.json"),
    ])
    assert (pkg_out / "captions.ar.srt").is_file()
    assert (pkg_out / "captions_short_s1.ar.srt").is_file()
    assert (pkg_out / "thumbnails_manifest.json").is_file()
    assert (pkg_out / "manifest.json").is_file()
    assert (pkg_out / "checksums.sha256").is_file()


def test_qc_local_audits_canonical_dubbing_stems_dir(tmp_path: Path):
    deliver = tmp_path / "deliver"
    stems_dir = deliver / "dubbing_stems"
    stems_dir.mkdir(parents=True)
    # Minimal check: verify qc_local scans deliver/dubbing_stems/ in addition to deliver/stems/
    src = (REPO_ROOT / "qc_local.py").read_text(encoding="utf-8")
    assert 'deliver_dir / "dubbing_stems"' in src
    assert 'deliver_dir / "stems"' in src


# ===========================================================================
# 4. Cue-Keyed English Captions & 4th-Stem MLA Dubbing
# ===========================================================================


def test_cue_keyed_english_translation_immune_to_index_shift_and_terminology():
    ar_cues = lp.parse_srt((REPO_ROOT / "deliver" / "captions.ar.srt").read_text(encoding="utf-8"))
    # Reverse a slice of Arabic cues: cue-keyed translation must follow each Arabic cue, not position
    subset = [ar_cues[10], ar_cues[0], ar_cues[50]]
    en_forward = lp.translate_cues_to_english([ar_cues[0], ar_cues[10], ar_cues[50]])
    en_reordered = lp.translate_cues_to_english(subset)

    assert en_reordered[0].text == en_forward[1].text
    assert en_reordered[1].text == en_forward[0].text
    assert en_reordered[2].text == en_forward[2].text

    # Terminology guard: كوكل allowed, غوغل rejected
    assert lp.enforce_approved_arabic_terminology("خدمات كوكل السحابية") == "خدمات كوكل السحابية"
    with pytest.raises(ValueError, match="كوكل"):
        lp.enforce_approved_arabic_terminology("خدمات غوغل السحابية")


def test_export_short_en_captions_and_committed_en_captions_valid(tmp_path: Path):
    ar_cues = lp.parse_srt((REPO_ROOT / "deliver" / "captions.ar.srt").read_text(encoding="utf-8"))
    en_cues = lp.parse_srt((REPO_ROOT / "deliver" / "captions.en.srt").read_text(encoding="utf-8"))
    assert lp.validate_en_captions(en_cues) == []
    sync = lp.verify_caption_sync(ar_cues, en_cues)
    assert sync["ok"] is True
    assert sync["exact_timing_match"] is True

    out_srt = tmp_path / "captions_short.en.srt"
    out_vtt = tmp_path / "captions_short.en.vtt"
    res = lp.export_short_en_captions(
        ar_srt_path=REPO_ROOT / "deliver" / "captions_short.ar.srt",
        en_srt_path=out_srt,
        en_vtt_path=out_vtt,
    )
    assert res["passed"] is True
    assert res["cue_count"] == 6
    assert out_srt.is_file() and out_vtt.is_file()
    assert "Will delivery apps get pricier?" in out_srt.read_text(encoding="utf-8")


def test_fourth_stem_and_mla_dubbing_mix_mux_commands():
    assert "dub_en_guide" in audio_master.DUBBING_STEM_FILENAMES
    assert len(audio_master.DUBBING_STEM_FILENAMES) == 4

    mix_cmd = audio_master.build_mla_dubbing_mix_cmd(
        "deliver/dubbing_stems/dub_en_guide_48khz.wav",
        "deliver/dubbing_stems/me_stem_48khz.wav",
        "build/mix_en.wav",
        standard="youtube",
    )
    assert "loudnorm=I=-14.0:TP=-1.0:LRA=11" in " ".join(mix_cmd)
    assert "pcm_s24le" in mix_cmd

    mux_cmd = audio_master.build_mla_mux_cmd(
        "deliver/master.mp4",
        [
            {"path": "deliver/mix_ar.wav", "lang": "ara", "title": "Arabic (Iraq)", "default": True},
            {"path": "build/mix_en.wav", "lang": "eng", "title": "English Dub"},
        ],
        "deliver/master_mla.mp4",
    )
    joined = " ".join(mux_cmd)
    assert "language=ara" in joined
    assert "language=eng" in joined
    assert "-disposition:a:0 default" in joined
    assert "+faststart" in joined


# ===========================================================================
# 5. Scaffolded Demo, Preflight & CLI Diagnostics
# ===========================================================================


def test_template_makefile_preflight_and_video_photo_backdrop():
    import preflight

    tpl_mk = (REPO_ROOT / "template" / "Makefile").read_text(encoding="utf-8")
    assert "PY       ?= python3" in tpl_mk
    assert "STEMS_DIR ?= deliver/dubbing_stems" in tpl_mk
    assert "command -v espeak-ng" in tpl_mk

    # Preflight checks typst and espeak-ng with actionable hints
    report = preflight.run_preflight(
        strict_optional=False,
        which_fn=lambda b: None if b in ("typst", "espeak-ng") else f"/usr/bin/{b}",
        run_fn=lambda _c: SimpleNamespace(returncode=0, stdout="Noto Kufi Arabic:style=Bold\n"),
    )
    by_name = {c["name"]: c for c in report["checks"]}
    assert "binary:typst" in by_name and "typst" in by_name["binary:typst"]["fix"].lower()
    assert "binary:espeak-ng" in by_name and "espeak-ng" in by_name["binary:espeak-ng"]["fix"].lower()

    # template/src/video.py defines lazy photo backdrop + Typst fallback
    video_src = (REPO_ROOT / "template" / "src" / "video.py").read_text(encoding="utf-8")
    assert "def build_photo_backdrop" in video_src
    assert "def build_formula_mobject" in video_src


# ===========================================================================
# 6. Monotonic Cross-Chapter Voiceover Sync
# ===========================================================================


def test_monotonic_cross_chapter_alignment_and_crossfade_schedule(tmp_path: Path):
    # Repeated Arabic word 'الوزارة' appears in ch01 and ch02; cursor must advance monotonically
    words = [
        {"word": "الوزارة", "start": 2.0, "end": 2.5},
        {"word": "النفط", "start": 8.0, "end": 8.4},
        {"word": "الوزارة", "start": 15.0, "end": 15.6},
        {"word": "القانون", "start": 22.0, "end": 22.5},
    ]
    chapters = {
        "ch01": [("c1_a", "الوزارة", 1.0), ("c1_b", "النفط", 7.0)],
        "ch02": [("c2_a", "الوزارة", 14.0), ("c2_b", "القانون", 21.0)],
    }
    aligned = cues_mod.align_chapters_word_cues(chapters, words)
    assert aligned["ch01"]["c1_a"]["start"] == 2.0
    assert aligned["ch02"]["c2_a"]["start"] == 15.0, "ch02 repeated word must not jump back to 2.0s"
    assert aligned["ch02"]["c2_a"]["start"] > aligned["ch01"]["c1_b"]["start"]

    schedule = cues_mod.compute_chapter_crossfade_schedule({"ch01": 10.0, "ch02": 12.0}, xfade_dur=0.45)
    assert schedule["ch01"]["compensated_duration"] == pytest.approx(10.45)
    assert schedule["ch01"]["is_last_chapter"] is False
    assert schedule["ch02"]["compensated_duration"] == pytest.approx(12.0)
    assert schedule["ch02"]["is_last_chapter"] is True
    assert schedule["ch02"]["t0"] == pytest.approx(10.0)

    # Verify manifest timing loader works
    manifest_p = tmp_path / "alignment-manifest.json"
    manifest_p.write_text(json.dumps({"chapter_timings": schedule}), encoding="utf-8")
    loaded = cues_mod.load_chapter_timing_metadata("ch01", alignment_path=manifest_p)
    assert loaded is not None and loaded["compensated_duration"] == pytest.approx(10.45)


# ===========================================================================
# 7. Owner Real-Photo Background Priority
# ===========================================================================


def test_real_photo_background_priority_and_subtle_dark_scrim(tmp_path: Path):
    # Create a rich multi-color photographic image (simulating real 4K photo)
    rng = np.random.default_rng(42)
    arr = rng.integers(30, 220, size=(120, 160, 3), dtype=np.uint8)
    photo_p = tmp_path / "baghdad_street.jpg"
    Image.fromarray(arr, mode="RGB").save(photo_p, quality=92)

    cat, tier, ai_fb = media_selector.classify_cached_asset_category(photo_p)
    assert cat == "real_photo"
    assert tier == 1
    assert ai_fb is False

    # Subtle dark scrim preserves photographic detail while ensuring dark luminance for white/gold text
    with Image.open(photo_p) as im:
        graded = plates_mod.photo_scrim_grade(im)
        graded_arr = np.asarray(graded, dtype=np.float64)
        mean_luma = float(graded_arr.mean())
        assert 20.0 <= mean_luma <= 115.0, f"Unexpected scrim luminance {mean_luma:.1f}"
    assert plates_mod.REAL_PHOTO_DEFAULT_TINT <= 0.15
