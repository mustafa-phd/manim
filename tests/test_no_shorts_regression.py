"""Permanent regression guard enforcing the owner directive:
"ازل شورتات قصيرة والتزم بهذا فيديو فقط"
(Remove short vertical Shorts and commit exclusively to the main 16:9 long-form video only.)
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from pipeline import audio_master, build_video, localization_and_publish, qc_local

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_no_shorts_directories_or_files_exist() -> None:
    forbidden_paths = (
        REPO_ROOT / "videos" / "iraq-digital-govt" / "shorts",
        REPO_ROOT / "shorts",
        REPO_ROOT / "dist" / "shorts",
        REPO_ROOT / "template" / "src" / "short.py",
        REPO_ROOT / "template" / "scripts" / "short_captions.py",
        REPO_ROOT / "template" / "theme_vertical.py",
        REPO_ROOT / "template" / "references" / "vertical.md",
    )
    for path in forbidden_paths:
        assert not path.exists(), f"Forbidden Shorts path still exists: {path}"

    stray_short_captions = sorted((REPO_ROOT / "videos" / "iraq-digital-govt").glob("captions_short*"))
    assert stray_short_captions == [], (
        f"Forbidden Shorts captions found in videos/iraq-digital-govt/: {[p.name for p in stray_short_captions]}"
    )


def test_makefiles_have_no_shorts_targets() -> None:
    forbidden_targets = (
        "short:",
        "short-4k:",
        "short-all:",
        "short-captions:",
        "short-package:",
        "short-final:",
    )
    for rel in ("Makefile", "template/Makefile"):
        text = (REPO_ROOT / rel).read_text(encoding="utf-8")
        for target in forbidden_targets:
            assert target not in text, f"Forbidden Shorts target {target!r} found in {rel}"


@pytest.mark.parametrize(
    "flag",
    ("--short", "--short-4k", "--short-all", "--short-captions", "--short-scene"),
)
def test_build_video_cli_rejects_removed_shorts_flags(flag: str) -> None:
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "pipeline" / "build_video.py"), flag],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert proc.returncode != 0, f"build_video.py unexpectedly accepted removed flag {flag}"
    assert "unrecognized arguments" in proc.stderr


def test_audio_master_has_no_vertical_short_helpers_or_target() -> None:
    assert "short" not in audio_master.LOUDNESS_TARGETS
    assert not hasattr(audio_master, "build_vertical_short_cmd")
    assert not hasattr(audio_master, "render_vertical_short")
    assert not hasattr(audio_master, "verify_vertical_short_stream")
    assert not hasattr(audio_master, "generate_short_captions")
    assert not hasattr(audio_master, "render_short_cue_timeline_audio")


def test_build_video_has_no_short_helpers() -> None:
    for removed in (
        "render_native_short",
        "render_all_shorts",
        "export_all_shorts",
        "master_single_short",
        "generate_short_captions",
        "generate_all_short_captions",
        "resolve_short_entry",
        "resolve_short_scene_name",
        "build_native_short_cmd",
    ):
        assert not hasattr(build_video, removed), f"build_video still defines {removed}"


def test_dist_metadata_engagement_and_cadence_are_main_video_only() -> None:
    cadence = json.loads((REPO_ROOT / "videos" / "iraq-digital-govt" / "analytics_cadence.json").read_text(encoding="utf-8"))
    pub = cadence.get("publishing_cadence", {})
    assert "long_form" in pub
    assert "vertical_shorts" not in pub
    assert "facebook_companion" not in pub
    assert "shorts_to_long_funnel" not in cadence

    meta = (REPO_ROOT / "videos" / "iraq-digital-govt" / "metadata_seo.md").read_text(encoding="utf-8")
    eng = (REPO_ROOT / "videos" / "iraq-digital-govt" / "engagement_kit.md").read_text(encoding="utf-8")
    for label, text in (("metadata_seo.md", meta), ("engagement_kit.md", eng)):
        assert "1080×1920" not in text and "1080x1920" not in text, f"9:16 spec found in {label}"
        assert "TikTok" not in text and "Reels" not in text, f"Reels/TikTok found in {label}"
        assert "captions_short" not in text, f"captions_short reference found in {label}"
        assert "short01_" not in text, f"short01_ slug found in {label}"


def test_critical_main_video_invariants_preserved() -> None:
    # 1. Exact 70-character Arabic title preserved
    meta = (REPO_ROOT / "videos" / "iraq-digital-govt" / "metadata_seo.md").read_text(encoding="utf-8")
    canonical_title = "وزارة الحوكمة والاقتصاد الرقمي - حيث بدأت الكتابة، تبدأ الدولة الرقمية"
    assert len(canonical_title) == 70
    assert canonical_title in meta

    # 2. All 14 chapters preserved
    assert "`00:00` المقدمة" in meta
    assert "`28:03` الخاتمة" in meta

    # 3. Approved Arabic spelling كوكل (zero غوغل)
    for rel in ("videos/iraq-digital-govt/metadata_seo.md", "videos/iraq-digital-govt/engagement_kit.md", "videos/iraq-digital-govt/captions.ar.srt"):
        text = (REPO_ROOT / rel).read_text(encoding="utf-8")
        assert "\u063a\u0648\u063a\u0644" not in text, f"Forbidden Google spelling in {rel}"

    # 4. Critical directories & files preserved
    assert (REPO_ROOT / ".github" / "workflows" / "instant-merge.yml").is_file()
    assert (REPO_ROOT / "assets" / "image-source-domains.txt").is_file()
    assert (REPO_ROOT / "assets" / "brand" / "logo_nobg.png").is_file()
    assert (REPO_ROOT / "plan" / "sources.json").is_file()
    assert (REPO_ROOT / "videos" / "iraq-digital-govt" / "cover.png").is_file()
    assert (REPO_ROOT / "videos" / "iraq-digital-govt" / "script-round36.txt").is_file()

    # 5. Root cleanliness preserved
    for forbidden_root in (
        "image-source-domains.txt",
        "build_video.py",
        "qc_local.py",
        "scripts",
        "deliver",
        "icons",
        "brand",
    ):
        assert not (REPO_ROOT / forbidden_root).exists(), f"Root cleanliness violated: {forbidden_root}"

    # 6. Live delivery QC & localization kit pass
    kit = localization_and_publish.validate_kit()
    assert kit["passed"] is True, kit["errors"]
    audit = qc_local.check_live_delivery_readiness(REPO_ROOT)
    assert audit["ok"] is True, audit["violations"]
    assert audit["checks"]["no_shorts_artifacts"]["ok"] is True
