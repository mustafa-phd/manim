"""Wave 8C regression tests: build_video CLI (--dubbing-stems, --package, --draft,
lossless mezzanine concat, real chapter SFX merge, expanded hash & incremental
--resume, deterministic output), Makefile targets, and analytics cadence validation.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from unittest import mock

import pytest

from pipeline import build_video

REPO_ROOT = Path(__file__).resolve().parent.parent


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
    chapters_md = REPO_ROOT / "videos" / "iraq-digital-govt" / "metadata_seo.md"
    metadata_md = REPO_ROOT / "videos" / "iraq-digital-govt" / "metadata_seo.md"
    sources_json = REPO_ROOT / "plan" / "sources.json"
    sample_srt = tmp_path / "captions.ar.srt"
    sample_srt.write_text("1\n00:00:01,000 --> 00:29:00,000\nنص تجريبي\n", encoding="utf-8")

    out_pkg = tmp_path / "release_pkg"
    cmd = build_video.build_package_delivery_cmd(
        out_dir=out_pkg,
        files=[sample_srt, metadata_md, sources_json],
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
        "chapters/anim01_opening.py",
        "Chapter01",
        "480p15",
    )
    assert resolved == exact


def test_content_hash_includes_shared_deps_and_components(tmp_path):
    # Create a miniature fake repo with chapter + shared deps to verify hash invalidation
    (tmp_path / "chapters").mkdir()
    (tmp_path / "pipeline").mkdir()
    (tmp_path / "components").mkdir()
    (tmp_path / "assets").mkdir()
    (tmp_path / "chapters/anim01_opening.py").write_text("# ch1\n", encoding="utf-8")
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


def test_makefile_has_wave8c_targets_and_help_succeeds():
    content = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
    for target in ["preflight:", "draft:", "dubbing-stems:", "package:", "test:"]:
        assert target in content, f"Missing Makefile target {target}"
    assert "pipeline/build_video.py --preflight" in content
    assert "pipeline/build_video.py --draft" in content
    assert "pipeline/build_video.py --dubbing-stems" in content
    assert "pipeline/build_video.py --package" in content
    assert "tests/" in content and "template/tests/" in content

    proc = subprocess.run(
        ["make", "help"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert proc.returncode == 0, proc.stderr
    assert "dubbing-stems" in proc.stdout
    assert "package" in proc.stdout


def test_analytics_cadence_and_localization_kit_validate():
    data = json.loads(
        (REPO_ROOT / "videos" / "iraq-digital-govt" / "analytics_cadence.json").read_text(encoding="utf-8")
    )
    assert "vertical_shorts" not in data.get("publishing_cadence", {})
    assert data["publishing_cadence"]["long_form"]["timezone"] == "Asia/Baghdad"

    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "pipeline" / "localization_and_publish.py"), "--validate-kit"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
