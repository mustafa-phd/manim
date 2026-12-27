"""Wave 20: Regression tests for episode-scoped delivery layout (no root dist/).

Verifies:
1. Root ``dist/`` and ``template/dist/`` do not exist.
2. All flagship episode delivery artifacts live under ``videos/iraq-digital-govt/``.
3. ``resolve_episode_dist_dir()`` in ``pipeline/episode.py`` and
   ``pipeline/audio_master.py`` resolves directly to ``videos/<slug>/``.
4. ``qc_local.check_live_delivery_readiness()`` passes with 0 violations and
   0 warnings, and flags a regression if a root ``dist/`` directory reappears.
5. Moved manifests and delivery docs contain zero stale ``dist/`` references.
6. Shared framework directories remain outside ``videos/``.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from pipeline import audio_master, build_video, episode, localization_and_publish, qc_local, thumbnail_gen

REPO_ROOT = Path(__file__).resolve().parent.parent
EPISODE_DIR = REPO_ROOT / "videos" / "iraq-digital-govt"


def test_root_dist_and_template_dist_removed() -> None:
    assert not (REPO_ROOT / "dist").exists(), "Root dist/ directory must not exist"
    assert not (REPO_ROOT / "template" / "dist").exists(), "template/dist/ directory must not exist"


def test_flagship_delivery_artifacts_in_episode_dir() -> None:
    expected = [
        "captions.ar.srt",
        "captions.ar.vtt",
        "captions.en.srt",
        "captions.en.vtt",
        "metadata_seo.md",
        "engagement_kit.md",
        "analytics_cadence.json",
        "localization_manifest.json",
        "thumbnails/manifest.json",
        "cover.png",
        "cover_youtube_upload.jpg",
    ]
    for rel in expected:
        p = EPISODE_DIR / rel
        assert p.is_file(), f"Missing episode delivery artifact: {p}"
        assert p.stat().st_size > 0, f"Empty episode delivery artifact: {p}"


def test_resolve_episode_dist_dir_points_directly_to_videos_slug(tmp_path: Path) -> None:
    assert episode.resolve_episode_dist_dir(repo_root=REPO_ROOT) == EPISODE_DIR
    assert audio_master.resolve_episode_dist_dir(repo_root=REPO_ROOT) == EPISODE_DIR

    custom_ep = episode.resolve_episode_dist_dir("my-new-episode", repo_root=tmp_path)
    custom_am = audio_master.resolve_episode_dist_dir("my-new-episode", repo_root=tmp_path)
    expected = tmp_path / "videos" / "my-new-episode"
    assert custom_ep == expected
    assert custom_am == expected
    assert custom_ep.name != "dist"
    assert custom_ep.parent.name == "videos"

    # Module-level constants also point to videos/iraq-digital-govt/
    assert build_video.DIST_DIR == EPISODE_DIR
    assert audio_master.DIST_DIR == EPISODE_DIR
    assert localization_and_publish.DIST_DIR == EPISODE_DIR
    assert thumbnail_gen.DEFAULT_OUTPUT_DIR == EPISODE_DIR / "thumbnails"


def test_live_delivery_readiness_zero_violations_zero_warnings() -> None:
    report = qc_local.check_live_delivery_readiness(REPO_ROOT)
    assert report["ok"] is True, f"Live delivery QC failed: {report}"
    assert report["checks"]["no_root_dist_dir"]["ok"] is True
    assert report["checks"]["youtube_thumb_upload_limit"]["ok"] is True

    all_violations = {
        name: chk.get("violations", [])
        for name, chk in report["checks"].items()
        if chk.get("violations")
    }
    all_warnings = {
        name: chk.get("warnings", [])
        for name, chk in report["checks"].items()
        if chk.get("warnings")
    }
    assert all_violations == {}, f"Unexpected violations: {all_violations}"
    assert all_warnings == {}, f"Unexpected warnings: {all_warnings}"


def test_qc_local_fails_if_root_dist_reappears(tmp_path: Path) -> None:
    ep_copy = tmp_path / "videos" / "iraq-digital-govt"
    shutil.copytree(
        EPISODE_DIR,
        ep_copy,
        ignore=shutil.ignore_patterns("chapters", "images", "__pycache__"),
    )
    shutil.copytree(REPO_ROOT / "plan", tmp_path / "plan")

    # Baseline clean copy passes no_root_dist_dir
    clean_report = qc_local.check_live_delivery_readiness(tmp_path)
    assert clean_report["checks"]["no_root_dist_dir"]["ok"] is True

    # Creating root dist/ must trigger a violation
    (tmp_path / "dist").mkdir()
    dirty_report = qc_local.check_live_delivery_readiness(tmp_path)
    assert dirty_report["ok"] is False
    assert dirty_report["checks"]["no_root_dist_dir"]["ok"] is False
    assert any("dist/" in v for v in dirty_report["checks"]["no_root_dist_dir"]["violations"])


def test_moved_manifests_and_docs_have_no_stale_dist_references() -> None:
    stale_pattern = re.compile(r'(^|["\'\s`(])dist/')
    checked_files = [
        EPISODE_DIR / "thumbnails" / "manifest.json",
        EPISODE_DIR / "localization_manifest.json",
        EPISODE_DIR / "analytics_cadence.json",
        EPISODE_DIR / "metadata_seo.md",
        EPISODE_DIR / "engagement_kit.md",
    ]
    for path in checked_files:
        text = path.read_text(encoding="utf-8")
        assert not stale_pattern.search(text), f"Stale dist/ reference found in {path}"

    # Verify thumbnails/manifest.json paths resolve on disk
    thumb_manifest = json.loads((EPISODE_DIR / "thumbnails" / "manifest.json").read_text(encoding="utf-8"))
    for key in ("cover_path", "cover_youtube_upload_path"):
        if key in thumb_manifest:
            rel = thumb_manifest[key]
            assert rel.startswith("videos/iraq-digital-govt/")
            assert (REPO_ROOT / rel).is_file(), f"Missing thumbnail path: {rel}"
    for variant in thumb_manifest.get("variants", []):
        for key in ("path", "youtube_upload_path"):
            if key in variant:
                rel = variant[key]
                assert rel.startswith("videos/iraq-digital-govt/")
                assert (REPO_ROOT / rel).is_file(), f"Missing variant path: {rel}"


def test_shared_framework_stays_outside_videos() -> None:
    for shared_dir in ("pipeline", "components", "plan", "assets", "template"):
        assert (REPO_ROOT / shared_dir).is_dir(), f"Expected shared directory {shared_dir}/ at repo root"
        assert not (EPISODE_DIR / shared_dir).exists(), f"Shared dir {shared_dir}/ must not be duplicated in episode"
