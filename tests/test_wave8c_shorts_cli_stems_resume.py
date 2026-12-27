"""Wave 8C regression tests: Shorts 3D/WCAG/BiDi/SFX/hold-guard, build_video CLI
(--short-all, --dubbing-stems, --package, --draft, lossless mezzanine concat,
real chapter SFX merge, expanded hash & incremental --resume, deterministic output),
Makefile targets, and 5-Short analytics cadence schedule.
"""
from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path
from unittest import mock

import pytest

from pipeline import arabic_text
import build_video
from shorts.cards import (
    LRI,
    PDI,
    ShortPopIn,
    ShortWriteRTL,
    _isolate_inline_ltr,
    short_ar,
    short_pop_in,
    short_rtl_bar,
    short_write_rtl,
    vertical_metric_card,
)
from shorts.scene import (
    MAX_STATIC_HOLD_SECONDS,
    SHORTS_CATALOG,
    RetentionBeat,
    VerticalShortScene,
)
from shorts.theme import (
    DARK_INDIGO,
    RED_ACCENT,
    SURFACE,
    SURFACE_ALT,
    SURFACE_ELEVATED,
    contrast_ratio,
    validate_shorts_palette,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# 1. videos/iraq-digital-govt/shorts/theme.py — WCAG 2.2 AA contrast for RED_ACCENT & SURFACE_ELEVATED
# ---------------------------------------------------------------------------


def test_red_accent_meets_wcag_aa_on_all_shorts_surfaces():
    for name, bg in [
        ("DARK_INDIGO", DARK_INDIGO),
        ("SURFACE", SURFACE),
        ("SURFACE_ALT", SURFACE_ALT),
        ("SURFACE_ELEVATED", SURFACE_ELEVATED),
    ]:
        ratio = contrast_ratio(RED_ACCENT, bg)
        assert ratio >= 4.5, f"RED_ACCENT ({RED_ACCENT}) on {name} ({bg}) ratio={ratio:.2f} < 4.5"


def test_validate_shorts_palette_covers_red_accent_and_surface_elevated():
    report = validate_shorts_palette()
    assert isinstance(report, dict) and report
    assert "RED_ACCENT_on_SURFACE_ALT" in report
    assert "RED_ACCENT_on_SURFACE_ELEVATED" in report
    assert "TEXT_on_SURFACE_ELEVATED" in report
    for pair_name, ratio in report.items():
        assert ratio >= 4.5, f"{pair_name} failed WCAG AA: {ratio:.2f}"


# ---------------------------------------------------------------------------
# 2. videos/iraq-digital-govt/shorts/cards.py — deduplication, % BiDi isolation, true-3D Prism bars
# ---------------------------------------------------------------------------


def test_shorts_cards_reuses_root_arabic_text_without_duplication():
    assert ShortWriteRTL is arabic_text.WriteRTL
    assert short_write_rtl is arabic_text.write_rtl
    assert ShortPopIn is arabic_text.PopIn
    assert short_pop_in is arabic_text.pop_in

    tree = ast.parse((REPO_ROOT / "videos" / "iraq-digital-govt" / "shorts" / "cards.py").read_text(encoding="utf-8"))
    defined_classes = {n.name for n in ast.walk(tree) if isinstance(n, ast.ClassDef)}
    defined_funcs = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    assert "ShortWriteRTL" not in defined_classes
    assert "ShortPopIn" not in defined_classes
    assert "_group_lines" not in defined_funcs


def test_isolate_inline_ltr_wraps_percentage_tokens_in_lri_pdi():
    for sample in ["نسبة 70% كاش", "نسبة %70 كاش", "نسبة ٥٠٪ كاش", "النمو +12.5% سنوياً"]:
        isolated = _isolate_inline_ltr(sample)
        assert LRI in isolated and PDI in isolated, f"Missing LRI/PDI in {isolated!r}"

    # Pure Arabic with no numbers or % stays clean
    pure = "العراق يبني مستقبله الرقمي"
    assert _isolate_inline_ltr(pure) == pure

    # short_ar renders Arabic + percentage cleanly with allow_latin=True and Arabic-Indic %
    mob_latin = short_ar("70% معاملات نقدية", allow_latin=True)
    assert mob_latin.width > 0
    mob_arabic_pct = short_ar("٧٠٪ معاملات نقدية", allow_latin=False)
    assert mob_arabic_pct.width > 0


def test_short_rtl_bar_and_vertical_metric_card_use_true_3d_prism():
    from manim import RoundedRectangle

    bar = short_rtl_bar(percent=65.0, width=5.6, height=0.42)
    assert getattr(bar, "is_three_d", False) is False
    assert isinstance(bar.track, RoundedRectangle)
    assert isinstance(bar.fill_bar, RoundedRectangle)
    assert abs(bar.fill_bar.get_right()[0] - bar.track.get_right()[0]) < 1e-2
    assert bar.fill_bar.get_left()[0] > bar.track.get_left()[0]

    zero_bar = short_rtl_bar(percent=0.0, width=5.6)
    assert isinstance(zero_bar.fill_bar, RoundedRectangle)
    assert zero_bar.fill_bar.get_fill_opacity() == 0.0

    card = vertical_metric_card("نسبة الكاش", "70%", percent_fill=70.0)
    assert getattr(card, "is_three_d", False) is False
    assert isinstance(card.bar_mob.track, RoundedRectangle)
    assert isinstance(card.bar_mob.fill_bar, RoundedRectangle)
    assert card.bar_mob.fill_hex and card.bar_mob.border_hex


# ---------------------------------------------------------------------------
# 3. videos/iraq-digital-govt/shorts/scene.py — cumulative hold guard, sync fallback, SFX export
# ---------------------------------------------------------------------------


class _DummyShortScene(VerticalShortScene):
    short_slug = "short01_cash_vs_tech"
    export_sfx_on_teardown = False

    def construct(self):
        pass


def _make_initialized_dummy_scene() -> _DummyShortScene:
    scene = _DummyShortScene()
    with mock.patch("manim.ThreeDScene.setup", return_value=None), mock.patch.object(
        scene, "set_camera_orientation", return_value=None
    ):
        scene.setup()
    return scene


def test_vertical_short_scene_cumulative_static_hold_guard():
    scene = _make_initialized_dummy_scene()
    with mock.patch("manim.ThreeDScene.wait", return_value=None), mock.patch(
        "manim.ThreeDScene.play", return_value=None
    ):
        scene.wait(2.5)
        assert scene._consecutive_wait_s == pytest.approx(2.5)
        with pytest.raises(ValueError, match="Cumulative static hold"):
            scene.wait(2.0)  # 2.5 + 2.0 = 4.5 > 4.0

        # play() resets consecutive hold accumulator
        scene.play(run_time=0.5)
        assert scene._consecutive_wait_s == 0.0
        scene.wait(3.5)
        assert scene._consecutive_wait_s == pytest.approx(3.5)
        assert scene._max_consecutive_hold_s <= MAX_STATIC_HOLD_SECONDS


def test_vertical_short_scene_sync_to_beat_end_without_explicit_target():
    scene = _make_initialized_dummy_scene()
    scene.backdrop_group = short_ar("خلفية")
    scene.beat_timeline = [
        RetentionBeat(
            beat_id="hook",
            start_s=0.0,
            end_s=5.5,
            purpose="hook",
            cue_text="افتتاحية",
        )
    ]
    scene.elapsed_s = 0.0
    with mock.patch("manim.ThreeDScene.wait", return_value=None), mock.patch(
        "manim.ThreeDScene.play", return_value=None
    ):
        # 5.5s gap > MAX_STATIC_HOLD_SECONDS must split cleanly with a pulse
        waited = scene.sync_to_beat_end("hook", pulse_mobject=None)
        assert waited == pytest.approx(5.5)
        assert scene._max_consecutive_hold_s <= MAX_STATIC_HOLD_SECONDS


def test_vertical_short_scene_exports_sfx_timeline_on_teardown(tmp_path):
    scene = _make_initialized_dummy_scene()
    scene.export_sfx_on_teardown = True
    out_file = tmp_path / "sfx-short01.timeline.json"
    scene.sfx_timeline_path = out_file
    scene.cue_sound("loop_bridge_riser", time_s=22.0)
    scene.cue_sound("loop_seamless_return", time_s=24.5)
    scene.cue_sound("card_in", time_s=4.0)

    with mock.patch("manim.ThreeDScene.tear_down", return_value=None):
        scene.tear_down()

    assert out_file.exists()
    payload = json.loads(out_file.read_text(encoding="utf-8"))
    sounds = payload["sounds"]
    assert len(sounds) == 3
    assert [e["preset"] for e in sounds] == ["transition", "loop_bridge_riser", "loop_seamless_return"]
    assert [e["label"] for e in sounds] == ["card_in", "loop_bridge_riser", "loop_seamless_return"]
    assert sounds[0]["t"] == pytest.approx(4.0)
    assert sounds[1]["t"] == pytest.approx(22.0)
    assert sounds[2]["t"] == pytest.approx(24.5)


# ---------------------------------------------------------------------------
# 4. build_video.py — 5 Shorts resolver, --short-all, --dubbing-stems,
#    --package, lossless mezzanine concat, real SFX merge, --draft, --resume
# ---------------------------------------------------------------------------


def test_resolve_short_scene_name_covers_all_5_catalog_shorts():
    assert len(SHORTS_CATALOG) == 5
    for slug, entry in SHORTS_CATALOG.items():
        cls_name = entry.scene_cls.__name__
        assert build_video.resolve_short_scene_name(slug) == (slug, cls_name)
        assert build_video.resolve_short_scene_name(entry.short_id) == (slug, cls_name)
        assert build_video.resolve_short_scene_name(cls_name) == (slug, cls_name)
        cmd = build_video.build_native_short_cmd(slug, resolution="1080,1920", fps=30)
        assert cls_name in cmd
        assert "-r" in cmd and "1080,1920" in cmd


def test_generate_short_captions_isolated_mode_and_short_all(tmp_path):
    srt_default, vtt_default, _, _ = build_video.generate_short_captions(
        "short01_cash_vs_tech", out_dir=tmp_path, isolated=False
    )
    assert Path(srt_default).name == "captions_short.ar.srt"
    assert Path(vtt_default).name == "captions_short.ar.vtt"

    srt_iso, vtt_iso, _, _ = build_video.generate_short_captions(
        "short02_cloud_iraq", out_dir=tmp_path, isolated=True
    )
    assert Path(srt_iso).name == "captions_short_short02_cloud_iraq.ar.srt"
    assert Path(vtt_iso).name == "captions_short_short02_cloud_iraq.ar.vtt"

    with mock.patch.object(
        build_video,
        "render_native_short",
        side_effect=lambda scene_name, **kw: tmp_path / f"{scene_name}.mp4",
    ) as mock_render:
        results = build_video.export_all_shorts(
            out_dir=tmp_path, captions_dir=tmp_path, captions_only=False
        )
        assert len(results) == 5
        assert mock_render.call_count == 5
        for slug in SHORTS_CATALOG:
            assert (tmp_path / f"captions_short_{slug}.ar.srt").exists()
            assert (tmp_path / f"captions_short_{slug}.ar.vtt").exists()


def test_dubbing_stems_cli_wiring(tmp_path):
    voice = tmp_path / "voice.wav"
    voice.write_bytes(b"RIFF")
    stems_out = tmp_path / "dubbing_stems"

    with mock.patch(
        "pipeline.audio_master.export_dubbing_stems",
        return_value={
            "ok": True,
            "out_dir": stems_out,
            "manifest_path": stems_out / "stems_manifest.json",
            "dialogue": str(stems_out / "dialogue.wav"),
        },
    ) as m_stems:
        build_video.main(
            ["--dubbing-stems", "--voice", str(voice), "--stems-dir", str(stems_out)]
        )
        assert m_stems.call_count == 1
        call_args = m_stems.call_args
        bound_voice = call_args.kwargs.get("voice_path", call_args.args[0] if len(call_args.args) > 0 else None)
        bound_out = call_args.kwargs.get("out_dir", call_args.args[1] if len(call_args.args) > 1 else None)
        assert Path(bound_voice) == voice
        assert Path(bound_out) == stems_out


def test_build_package_delivery_cmd_and_real_packaging(tmp_path):
    chapters_md = REPO_ROOT / "deliver" / "metadata_seo.md"
    metadata_md = REPO_ROOT / "deliver" / "metadata_seo.md"
    sources_json = REPO_ROOT / "plan" / "sources.json"
    sample_srt = tmp_path / "captions.ar.srt"
    sample_srt.write_text("1\n00:00:01,000 --> 00:29:00,000\nنص تجريبي\n", encoding="utf-8")
    short_srt = tmp_path / "captions_short.ar.srt"
    short_srt.write_text("1\n00:00:00,000 --> 00:00:25,000\nقصير\n", encoding="utf-8")

    out_pkg = tmp_path / "release_pkg"
    cmd = build_video.build_package_delivery_cmd(
        out_dir=out_pkg,
        files=[sample_srt, short_srt, metadata_md, sources_json],
        chapters=chapters_md,
        metadata=metadata_md,
        sources=sources_json,
    )
    assert "--chapters" in cmd and str(chapters_md) in cmd
    assert "--metadata" in cmd and str(metadata_md) in cmd
    assert "--sources" in cmd and str(sources_json) in cmd

    # Deduplicated: metadata_md & sources_json must NOT be duplicated under --files
    files_idx = cmd.index("--files")
    next_flags = [i for i in range(files_idx + 1, len(cmd)) if cmd[i].startswith("--")]
    files_slice = cmd[files_idx + 1 : (next_flags[0] if next_flags else len(cmd))]
    assert str(metadata_md) not in files_slice
    assert str(sources_json) not in files_slice
    assert str(short_srt) in files_slice
    assert str(sample_srt) in files_slice

    # Run real package_delivery.py end-to-end
    pkg_dir = build_video.run_delivery_packaging(
        out_dir=out_pkg,
        files=[sample_srt],
        chapters=chapters_md,
        metadata=metadata_md,
        sources=sources_json,
        run_localization=False,
    )
    assert pkg_dir == out_pkg
    manifest_file = out_pkg / "manifest.json"
    assert manifest_file.exists()
    manifest_data = json.loads(manifest_file.read_text(encoding="utf-8"))
    assert len(manifest_data.get("files", [])) >= 3
    assert (out_pkg / "checksums.sha256").exists()
    assert (out_pkg / "chapters.txt").exists()
    assert (out_pkg / "metadata_seo.md").exists()
    assert (out_pkg / "sources.json").exists()


def test_mezzanine_concat_and_real_sfx_merge(tmp_path):
    ch1 = tmp_path / "ch01.mp4"
    ch2 = tmp_path / "ch02.mp4"
    ch1.write_bytes(b"mp4")
    ch2.write_bytes(b"mp4")
    out_mp4 = tmp_path / "master.mp4"

    # Verify build_master_sfx_timeline delegates to audio_master.merge_chapter_sfx_timelines
    sfx_out = tmp_path / "sfx_merged.json"
    with mock.patch(
        "pipeline.audio_master.merge_chapter_sfx_timelines",
        return_value=(
            {"total_duration_s": 120.0, "events": [{"name": "transition", "time_s": 60.0}]},
            sfx_out,
        ),
    ) as m_merge, mock.patch(
        "subprocess.run",
        return_value=subprocess.CompletedProcess(args=[], returncode=0, stdout="60.0\n", stderr=""),
    ):
        merged, written_path = build_video.build_master_sfx_timeline(
            [ch1, ch2], out_path=sfx_out, build_dir=tmp_path
        )
        assert m_merge.call_count == 1
        assert m_merge.call_args.kwargs["add_chapter_transitions"] is True
        assert merged["events"][0]["name"] == "transition"
        assert written_path == sfx_out

    # Verify concat_chapters_crossfade uses audio_master.concat_chapters_mezzanine with ffv1
    with mock.patch(
        "pipeline.audio_master.concat_chapters_mezzanine", return_value=out_mp4
    ) as m_concat:
        res = build_video.concat_chapters_crossfade(
            [ch1, ch2], out_mp4, mezzanine_codec="ffv1", delivery=False
        )
        assert res == out_mp4
        assert m_concat.call_count == 1
        assert m_concat.call_args.kwargs["mezzanine_codec"] == "ffv1"
        assert m_concat.call_args.kwargs["delivery"] is False

    with mock.patch(
        "pipeline.audio_master.concat_chapters_mezzanine", return_value=out_mp4
    ) as m_concat_prev:
        build_video.concat_chapters_crossfade(
            [ch1, ch2], out_mp4, delivery=True
        )
        assert m_concat_prev.call_args.kwargs["delivery"] is True


def test_draft_profile_and_deterministic_output_resolution(tmp_path):
    args = build_video._manim_quality_args("draft")
    assert args == ["-r", "854,480", "--fps", "15"]

    # Deterministic resolution prefers exact media/videos/<stem>/<height>p<fps>/<scene>.mp4
    fake_media = tmp_path / "media"
    exact = fake_media / "videos" / "anim01_opening" / "480p15" / "Chapter01.mp4"
    exact.parent.mkdir(parents=True, exist_ok=True)
    exact.write_bytes(b"exact")
    # Also create a newer stray file in another quality folder to prove we don't mtime-scan
    stray = fake_media / "videos" / "anim01_opening" / "720p30" / "Chapter01.mp4"
    stray.parent.mkdir(parents=True, exist_ok=True)
    stray.write_bytes(b"stray")

    resolved = build_video._resolve_rendered_output(
        fake_media,
        "videos/iraq-digital-govt/chapters/anim01_opening.py",
        "Chapter01",
        "480p15",
    )
    assert resolved == exact


def test_content_hash_includes_shared_deps_and_components(tmp_path):
    # Create a miniature fake repo with chapter + shared deps to verify hash invalidation
    (tmp_path / "videos" / "iraq-digital-govt" / "chapters").mkdir(parents=True)
    (tmp_path / "pipeline").mkdir()
    (tmp_path / "components").mkdir()
    (tmp_path / "assets").mkdir()
    (tmp_path / "videos/iraq-digital-govt/chapters/anim01_opening.py").write_text("# ch1\n", encoding="utf-8")
    (tmp_path / "pipeline/theme.py").write_text("COLOR = '#111111'\n", encoding="utf-8")
    (tmp_path / "pipeline/arabic_text.py").write_text("FONT = 'Noto'\n", encoding="utf-8")
    (tmp_path / "components" / "charts.py").write_text("BAR = 1\n", encoding="utf-8")
    (tmp_path / "assets" / "media_manifest.json").write_text('{"v": 1}\n', encoding="utf-8")

    h_base = build_video.compute_chapter_content_hash(1, mode="preview", repo_root=tmp_path)

    # Editing theme.py invalidates hash
    (tmp_path / "pipeline/theme.py").write_text("COLOR = '#222222'\n", encoding="utf-8")
    h_theme = build_video.compute_chapter_content_hash(1, mode="preview", repo_root=tmp_path)
    assert h_theme != h_base

    # Editing components/charts.py invalidates hash
    (tmp_path / "components" / "charts.py").write_text("BAR = 2\n", encoding="utf-8")
    h_comp = build_video.compute_chapter_content_hash(1, mode="preview", repo_root=tmp_path)
    assert h_comp != h_theme

    # Editing assets/media_manifest.json invalidates hash
    (tmp_path / "assets" / "media_manifest.json").write_text('{"v": 2}\n', encoding="utf-8")
    h_manifest = build_video.compute_chapter_content_hash(1, mode="preview", repo_root=tmp_path)
    assert h_manifest != h_comp


def test_parallel_render_persists_resume_state_incrementally_per_worker(tmp_path):
    state_path = tmp_path / "chapter_build_state.json"
    fake_mp4 = tmp_path / "ch01.mp4"
    fake_mp4.write_bytes(b"mp4-content")

    def _fake_render_chapter(chapter_num, mode="preview", **kwargs):
        if chapter_num == 1:
            return fake_mp4
        raise RuntimeError("simulated chapter 2 failure")

    with mock.patch.object(build_video, "render_chapter", side_effect=_fake_render_chapter):
        with pytest.raises(RuntimeError, match="simulated chapter 2 failure"):
            build_video.render_chapters_parallel(
                chapter_nums=[1, 2],
                mode="preview",
                workers=1,
                resume=True,
                state_path=state_path,
            )

    # Even though chapter 2 failed, chapter 1 MUST already be persisted in state_path!
    assert state_path.exists()
    persisted = json.loads(state_path.read_text(encoding="utf-8"))
    key1 = build_video._state_key(1, "preview")
    key2 = build_video._state_key(2, "preview")
    assert key1 in persisted["chapters"]
    assert persisted["chapters"][key1]["status"] == "ok"
    assert persisted["chapters"][key1]["output"] == str(fake_mp4)
    assert persisted["chapters"][key2]["status"] == "failed"


# ---------------------------------------------------------------------------
# 5. Makefile — new Wave 8C targets and help
# ---------------------------------------------------------------------------


def test_makefile_has_wave8c_targets_and_help_succeeds():
    content = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
    for target in ["preflight:", "draft:", "short-all:", "dubbing-stems:", "package:", "test:"]:
        assert target in content, f"Missing Makefile target {target}"
    assert "build_video.py --preflight" in content
    assert "build_video.py --draft" in content
    assert "build_video.py --short-all" in content
    assert "build_video.py --dubbing-stems" in content
    assert "build_video.py --package" in content
    assert "tests/" in content and "template/tests/" in content

    proc = subprocess.run(
        ["make", "help"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert proc.returncode == 0, proc.stderr
    assert "short-all" in proc.stdout
    assert "dubbing-stems" in proc.stdout
    assert "package" in proc.stdout


# ---------------------------------------------------------------------------
# 6. deliver/analytics_cadence.json — 5-Short Baghdad 19:30-21:00 schedule
# ---------------------------------------------------------------------------


def test_analytics_cadence_schedules_all_5_shorts_in_baghdad_prime_window():
    data = json.loads(
        (REPO_ROOT / "deliver" / "analytics_cadence.json").read_text(encoding="utf-8")
    )
    vs = data["publishing_cadence"]["vertical_shorts"]
    scheduled = vs.get("scheduled_shorts", [])
    assert len(scheduled) == 5

    expected_slugs = list(SHORTS_CATALOG.keys())
    actual_slugs = [item["slug"] for item in scheduled]
    assert actual_slugs == expected_slugs

    for item in scheduled:
        assert item["timezone"] == "Asia/Baghdad"
        hh, mm = map(int, item["publish_time_local"].split(":"))
        minutes = hh * 60 + mm
        assert 19 * 60 + 30 <= minutes <= 21 * 60, (
            f"Short {item['slug']} scheduled outside 19:30-21:00 Baghdad: {item['publish_time_local']}"
        )

    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "localization_and_publish.py"), "--validate-kit"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
