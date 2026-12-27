"""Wave 21A: Canonical HD clips/ export, 8K photographic plates & box-free typography tests."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from components import plates
from components.tokens import C, HEADLINE_MAX_WIDTH, MIN_FONT_SIZE, contrast_ratio
from pipeline import build_video, qc_local, realmedia

REPO_ROOT = Path(__file__).resolve().parent.parent


def _make_sample_photo(w: int = 640, h: int = 360, color: tuple[int, int, int] = (140, 155, 185)) -> Image.Image:
    """Create a bright synthetic photographic test image."""
    arr = np.zeros((h, w, 3), dtype=np.uint8)
    arr[:, :, 0] = color[0]
    arr[:, :, 1] = color[1]
    arr[:, :, 2] = color[2]
    return Image.fromarray(arr, mode="RGB")


def _write_png(path: Path, size: tuple[int, int] = (1280, 720), color: tuple[int, int, int] = (18, 0, 43)) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, color).save(path, format="PNG")
    return path


# ---------------------------------------------------------------------------
# 1. Canonical HD (1280x720) clips/ Discovery, Export & Makefile Targets
# ---------------------------------------------------------------------------


def test_clip_filename_and_full_episode_discovery():
    assert build_video.clip_filename_for_shot("videos/iraq-digital-govt/chapters/shots01_opening.py", "S01Hook") == "ch01_S01Hook.png"
    assert build_video.clip_filename_for_shot("shots14_tests.py", "S117FinalQ") == "ch14_S117FinalQ.png"
    assert build_video.clip_filename_for_shot("shots01_opening.py", "ch01_S01Hook") == "ch01_S01Hook.png"

    clips_dir = build_video.resolve_episode_clips_dir(repo_root=REPO_ROOT)
    assert clips_dir == REPO_ROOT / "videos" / "iraq-digital-govt" / "clips"
    assert clips_dir.name == "clips"
    assert build_video._is_repo_shot_images_path(clips_dir / "ch01_S01Hook.png") is True
    assert build_video._is_repo_shot_images_path(REPO_ROOT / "videos" / "iraq-digital-govt" / "Clips" / "ch01_S01Hook.png") is False

    all_targets = build_video.discover_episode_clip_targets(repo_root=REPO_ROOT)
    assert len(all_targets) >= 100
    chapters_seen = {Path(rel).stem[:7] for rel, _, _ in all_targets}
    for ch in range(1, 15):
        assert f"shots{ch:02d}" in chapters_seen, f"Missing chapter shots{ch:02d} in clip targets"

    ch01_targets = build_video.discover_episode_clip_targets(repo_root=REPO_ROOT, chapter=1)
    assert ch01_targets
    assert all(out_name.startswith("ch01_") and out_name.endswith(".png") for _, _, out_name in ch01_targets)

    explicit_targets = build_video.discover_episode_clip_targets(repo_root=REPO_ROOT, shots=["S01Hook", "S02NoLaw"])
    assert [scene for _, scene, _ in explicit_targets] == ["S01Hook", "S02NoLaw"]
    assert [fname for _, _, fname in explicit_targets] == ["ch01_S01Hook.png", "ch01_S02NoLaw.png"]

    with pytest.raises(ValueError, match="Unknown shot class"):
        build_video.discover_episode_clip_targets(repo_root=REPO_ROOT, shots=["DoesNotExistScene999"])


def test_export_episode_clips_enforces_exact_hd_and_resume(tmp_path, monkeypatch):
    ep_root = tmp_path / "videos" / "demo-ep"
    chapters_dir = ep_root / "chapters"
    chapters_dir.mkdir(parents=True)
    (chapters_dir / "shots01_intro.py").write_text(
        "class Scene: pass\n"
        "class S01Alpha(Scene):\n    pass\n"
        "class S02Beta(Scene):\n    pass\n",
        encoding="utf-8",
    )

    seen_cmds: list[list[str]] = []
    seen_plate_envs: list[str | None] = []

    def _fake_run(cmd, cwd=None, env=None, check=True, timeout=None):
        seen_cmds.append(list(cmd))
        seen_plate_envs.append((env or {}).get("MANIM_PLATE_RESOLUTION"))
        m_idx = cmd.index("--media_dir") + 1
        media_dir = Path(cmd[m_idx])
        scene_name = cmd[-1]
        # Produce an oversized 1920x1080 PNG for S02Beta to prove exact 1280x720 normalization
        size = (1280, 720) if scene_name == "S01Alpha" else (1920, 1080)
        _write_png(media_dir / "images" / "shots01_intro" / f"{scene_name}_ManimCE_v0.22.1.png", size=size)
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.delenv("MANIM_PLATE_RESOLUTION", raising=False)
    monkeypatch.setattr(build_video.subprocess, "run", _fake_run)

    res1 = build_video.export_episode_clips(
        episode="demo-ep",
        repo_root=tmp_path,
        workers=2,
        resume=False,
    )
    assert res1["total"] == 2
    assert res1["exported"] == ["S01Alpha", "S02Beta"]
    assert res1["skipped"] == []
    assert seen_plate_envs == ["720p", "720p"]
    for cmd in seen_cmds:
        assert "-r" in cmd and "1280,720" in cmd

    clips_dir = ep_root / "clips"
    assert clips_dir.is_dir()
    assert not (ep_root / "Clips").exists()
    for fname in ("ch01_S01Alpha.png", "ch01_S02Beta.png"):
        p = clips_dir / fname
        assert p.is_file()
        with Image.open(p) as im:
            assert im.size == (1280, 720)

    # Second run with resume=True must skip both valid HD PNGs without invoking Manim
    seen_cmds.clear()
    res2 = build_video.export_episode_clips(
        episode="demo-ep",
        repo_root=tmp_path,
        workers=1,
        resume=True,
    )
    assert res2["exported"] == []
    assert res2["skipped"] == ["S01Alpha", "S02Beta"]
    assert seen_cmds == []


def test_build_video_cli_export_clips_dry_run_and_makefile_targets(capsys):
    build_video.main(["--export-clips", "--chapter", "1", "--dry-run"])
    out = capsys.readouterr().out
    plan = json.loads(out)
    assert plan["dry_run"] is True
    assert plan["export_clips"] is True
    assert plan["clips_resolution"] == "1280x720"
    assert plan["clips_dir"].endswith("videos/iraq-digital-govt/clips")
    assert plan["clip_count"] >= 5
    assert all(t["filename"].startswith("ch01_") for t in plan["clips_targets"])
    assert len(plan["render_commands"]) == plan["clip_count"]

    mk = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
    assert "CLIPS_DIR            ?= $(EPISODE_DIR)/clips" in mk
    assert "/Clips" not in mk
    assert "export-clips:" in mk
    assert "audit-clips:" in mk
    assert "--export-clips" in mk
    assert "--audit-clips" in mk


# ---------------------------------------------------------------------------
# 2. qc_local.py clips/ HD Verification & Declared Scene Coverage Reporting
# ---------------------------------------------------------------------------


def test_qc_local_audit_clips_directory_dimensions_and_coverage(tmp_path):
    ep_dir = tmp_path / "videos" / "ep-clips"
    ch_dir = ep_dir / "chapters"
    ch_dir.mkdir(parents=True)
    (ch_dir / "shots01_a.py").write_text(
        "class Scene: pass\n"
        "class S01One(Scene):\n    pass\n"
        "class S02Two(Scene):\n    pass\n"
        "class S03Three(Scene):\n    pass\n",
        encoding="utf-8",
    )

    # 1. Missing clips/ fails when require_exists=True, skips cleanly when require_exists=False
    missing_strict = qc_local.audit_clips_directory(ep_dir, repo_root=tmp_path, require_exists=True)
    assert missing_strict["ok"] is False
    assert missing_strict["exists"] is False
    assert Path(missing_strict["clips_dir"]).name == "clips"
    assert missing_strict["declared_scenes_count"] == 3
    assert missing_strict["covered_scenes_count"] == 0

    missing_opt = qc_local.audit_clips_directory(ep_dir, repo_root=tmp_path, require_exists=False)
    assert missing_opt["ok"] is True
    assert missing_opt["status"] == "SKIPPED_MISSING"
    assert missing_opt["violations"] == []

    # 2. Partial HD coverage (2/3) passes dimension check, reports 66.67%, fails require_full_coverage
    clips_dir = ep_dir / "clips"
    _write_png(clips_dir / "ch01_S01One.png", size=(1280, 720))
    _write_png(clips_dir / "S02Two.png", size=(1280, 720))

    partial = qc_local.audit_clips_directory(ep_dir, repo_root=tmp_path, require_exists=True, require_full_coverage=False)
    assert partial["ok"] is True
    assert partial["checked_count"] == 2
    assert partial["covered_scenes_count"] == 2
    assert partial["declared_scenes_count"] == 3
    assert partial["missing_scenes"] == ["S03Three"]
    assert partial["coverage_pct"] == pytest.approx(66.67, abs=0.05)

    partial_full_req = qc_local.audit_clips_directory(ep_dir, repo_root=tmp_path, require_exists=True, require_full_coverage=True)
    assert partial_full_req["ok"] is False
    assert any("Incomplete clips/ coverage" in v for v in partial_full_req["violations"])

    # 3. Non-HD PNG fails hard
    _write_png(clips_dir / "ch01_S03Three.png", size=(1920, 1080))
    bad_dim = qc_local.audit_clips_directory(ep_dir, repo_root=tmp_path, require_exists=True, require_full_coverage=True)
    assert bad_dim["ok"] is False
    assert len(bad_dim["non_hd_files"]) == 1
    assert bad_dim["non_hd_files"][0]["file"] == "ch01_S03Three.png"

    # 4. Fixing S03Three to exact 1280x720 yields 100% PASS
    _write_png(clips_dir / "ch01_S03Three.png", size=(1280, 720))
    full_ok = qc_local.audit_clips_directory(ep_dir, repo_root=tmp_path, require_exists=True, require_full_coverage=True)
    assert full_ok["ok"] is True
    assert full_ok["coverage_pct"] == 100.0
    assert full_ok["missing_scenes"] == []
    report_txt = qc_local.format_clips_audit_report(full_ok)
    assert "CLIPS HD AUDIT: PASS" in report_txt
    assert "3/3" in report_txt


def test_qc_local_audit_dist_includes_clips_hd_and_passes_cleanly():
    audit = qc_local.check_live_delivery_readiness(root_dir=REPO_ROOT)
    assert audit["ok"] is True
    assert "clips_hd" in audit["checks"]
    assert audit["checks"]["clips_hd"]["ok"] is True
    assert audit["checks"]["clips_hd"]["declared_scenes_count"] >= 100


# ---------------------------------------------------------------------------
# 3. 8K (7680x4320) Photographic Background Preparation & Fast HD Preview
# ---------------------------------------------------------------------------


def test_8k_resolution_presets_and_profile_mapping(monkeypatch):
    monkeypatch.delenv("MANIM_PLATE_RESOLUTION", raising=False)
    assert (plates.MASTER_8K_W, plates.MASTER_8K_H) == (7680, 4320)
    assert (plates.PREVIEW_HD_W, plates.PREVIEW_HD_H) == (1280, 720)
    assert plates.resolve_plate_resolution("8k") == (7680, 4320)
    assert plates.resolve_plate_resolution("4320p") == (7680, 4320)
    assert plates.resolve_plate_resolution("8k60") == (7680, 4320)
    assert plates.resolve_plate_resolution("7680x4320") == (7680, 4320)
    assert plates.resolve_plate_resolution("hd") == (1280, 720)

    assert plates.plate_resolution_for_profile("youtube-8k60") == (7680, 4320)
    assert plates.plate_resolution_for_profile("youtube-8k60", preview=True) == (1280, 720)
    assert plates.plate_resolution_for_profile("facebook-1080p60") == (1920, 1080)
    assert plates.plate_resolution_for_profile("preview") == (1280, 720)
    assert plates.plate_resolution_for_profile("4k") == (3840, 2160)


def test_prepare_8k_and_hd_photo_backgrounds_and_realmedia_8k(tmp_path, monkeypatch):
    monkeypatch.delenv("MANIM_PLATE_RESOLUTION", raising=False)
    src = _make_sample_photo(640, 360)

    hd_img = plates.prepare_hd_photo_background(src)
    assert hd_img.size == (1280, 720)
    assert hd_img.mode == "RGB"

    img_8k = plates.prepare_8k_photo_background(src, sharpen=False)
    assert img_8k.size == (7680, 4320)
    assert img_8k.mode == "RGB"

    # Realmedia facade 8K vs fast HD preview
    real_dir = tmp_path / "real"
    graded_dir = real_dir / "graded"
    real_dir.mkdir(parents=True)
    src_path = real_dir / "baghdad_test.jpg"
    src.save(src_path, format="JPEG", quality=92)

    monkeypatch.setattr(realmedia, "REAL", real_dir)
    monkeypatch.setattr(realmedia, "GRADED", graded_dir)

    p_preview = realmedia.render_bg_plate_8k("baghdad_test.jpg", preview=True)
    assert p_preview.is_file()
    with Image.open(p_preview) as im:
        assert im.size == (1280, 720)

    # Respects MANIM_PLATE_RESOLUTION=720p even when preview=False
    monkeypatch.setenv("MANIM_PLATE_RESOLUTION", "720p")
    p_env_hd = realmedia.render_bg_plate_8k("baghdad_test.jpg", preview=False)
    with Image.open(p_env_hd) as im:
        assert im.size == (1280, 720)

    # Full 8K master plate when MANIM_PLATE_RESOLUTION is unset
    monkeypatch.delenv("MANIM_PLATE_RESOLUTION", raising=False)
    p_8k = realmedia.render_bg_plate_8k("baghdad_test.jpg", preview=False)
    assert p_8k.is_file()
    with Image.open(p_8k) as im:
        assert im.size == (7680, 4320)


# ---------------------------------------------------------------------------
# 4. Box-Free Arabic Typography Helpers (Zero Boxes/Cards/Rectangles)
# ---------------------------------------------------------------------------


def test_scrim_for_box_free_text_darkens_photo_for_legibility():
    bright = _make_sample_photo(640, 360, color=(210, 210, 220))
    base_mean = float(np.asarray(bright, dtype=np.float32).mean())
    for region in ("center", "top", "bottom", "left", "right", "top_bottom"):
        scrimmed = plates.scrim_for_box_free_text(bright, region=region, strength=0.72, frac=0.55)
        assert scrimmed.size == bright.size
        arr = np.asarray(scrimmed, dtype=np.float32)
        assert float(arr.mean()) < base_mean * 0.92
        # Target region itself must be strongly darkened for WCAG AA text legibility
        h, w, _ = arr.shape
        if region == "top":
            region_mean = float(arr[: h // 5, :, :].mean())
        elif region == "bottom":
            region_mean = float(arr[-h // 5 :, :, :].mean())
        elif region == "left":
            region_mean = float(arr[:, : w // 5, :].mean())
        elif region == "right":
            region_mean = float(arr[:, -w // 5 :, :].mean())
        elif region == "top_bottom":
            region_mean = float(arr[-h // 5 :, :, :].mean())
        else:
            region_mean = float(arr[h // 3 : 2 * h // 3, w // 3 : 2 * w // 3, :].mean())
        assert region_mean < base_mean * 0.65, f"Region {region!r} not darkened enough: {region_mean:.1f} vs {base_mean:.1f}"


def test_box_free_typography_helpers_zero_rectangles_and_wcag_contrast():
    from manim import BackgroundRectangle, Rectangle, RoundedRectangle

    # Low-contrast input color must be auto-upgraded to WCAG 2.2 AA (>= 4.5:1 on BG_DEEP)
    mob = plates.box_free_text("خدمات كوكل السحابية في العراق", size=24, color="#180530")
    assert mob.is_box_free is True
    assert mob.effective_font_size >= MIN_FONT_SIZE
    assert contrast_ratio(mob.effective_color, C.BG_DEEP) >= 4.5
    assert float(mob.width) <= HEADLINE_MAX_WIDTH + 0.15

    # Zero boxes, cards, or rectangles anywhere in the submobject hierarchy
    for sub in mob.get_family():
        assert not isinstance(sub, (Rectangle, RoundedRectangle, BackgroundRectangle)), (
            f"Box-free helper must not contain {type(sub).__name__}"
        )

    hl = plates.box_free_headline(
        "الوزارة الجديدة بدون قانون",
        subtitle="شراكة كوكل والحوسبة السحابية",
    )
    assert hl.is_box_free is True
    assert hl.subtitle_mob is not None
    for sub in hl.get_family():
        assert not isinstance(sub, (Rectangle, RoundedRectangle, BackgroundRectangle))

    stack = plates.box_free_stack(["بلا صناديق زائدة", "وضوح عالي على الموبايل", "تباين مطابق للمعايير"])
    assert stack.is_box_free is True
    assert len(stack.line_mobs) == 3
    for sub in stack.get_family():
        assert not isinstance(sub, (Rectangle, RoundedRectangle, BackgroundRectangle))

    # Re-exported cleanly from pipeline.realmedia
    assert realmedia.box_free_text is plates.box_free_text
    assert realmedia.box_free_headline is plates.box_free_headline
    assert realmedia.box_free_stack is plates.box_free_stack
    assert realmedia.scrim_for_box_free_text is plates.scrim_for_box_free_text
