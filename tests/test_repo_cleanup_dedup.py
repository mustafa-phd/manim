"""Regression tests for safe non-destructive repository cleanup invariants.

Verifies:
1. Duplicate `preview_shots/` is removed and `videos/iraq-digital-govt/images/`
   holds the canonical shot preview PNGs; `README.md` has no stale `preview_shots/` links.
2. `assets/icons/` remains completely intact (all 36,053+ bundled icon files preserved) and
   100% of icons referenced by `components/badges.py` (`FA_MAP`, `BRAND_MAP`),
   `pipeline/thumbnail_gen.py`, and icon loader examples resolve.
3. `assets/brand/` contains the 5 contracted channel assets intact.
4. Repository root has zero leftover `video/`, `chapters/`, `shorts/`, `icons/`, `brand/`, `scripts/`
   directories, zero stray `.png` portraits, and zero `IMAGE-SOURCES.md`.
"""
from __future__ import annotations

import re
from pathlib import Path

from components import badges, icons

REPO_ROOT = Path(__file__).resolve().parent.parent
ICONS_ROOT = REPO_ROOT / "assets" / "icons"
BRAND_ROOT = REPO_ROOT / "assets" / "brand"
IMAGES_ROOT = REPO_ROOT / "videos" / "iraq-digital-govt" / "images"

CANONICAL_SHOT_PNGS = (
    "01_S01Hook.png",
    "02_S02NoLaw.png",
    "03_S03Pocket.png",
    "04_S04Dollar.png",
    "05_S05Gtmi.png",
)

EXPECTED_BRAND_FILES = {
    "banner_facebook.svg",
    "banner_youtube.svg",
    "logo_final.svg",
    "logo_nobg.png",
    "logo_nobg.svg",
}


def test_preview_shots_removed_and_canonical_images_present():
    assert not (REPO_ROOT / "preview_shots").exists(), (
        "Duplicate preview_shots/ directory must be removed; use videos/iraq-digital-govt/images/"
    )
    for png_name in CANONICAL_SHOT_PNGS:
        canonical = IMAGES_ROOT / png_name
        assert canonical.is_file(), f"Missing canonical shot image: {canonical}"

    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "preview_shots" not in readme, "README.md still references removed preview_shots/"


def test_icons_intact_and_all_referenced_icons_resolve():
    # 0. Verify full bundled assets/icons/ library is intact (never pruned without owner approval)
    all_icon_files = [p for p in ICONS_ROOT.rglob("*") if p.is_file()]
    assert len(all_icon_files) >= 36053, (
        f"Expected full intact assets/icons/ library (>= 36,053 files), found {len(all_icon_files)}"
    )

    # 1. Every entry in components/badges.py FA_MAP and BRAND_MAP
    for bs_name, fa_name in badges.FA_MAP.items():
        p = icons.resolve_icon_path(f"fa_pro/duotone/{fa_name}")
        assert p.is_file(), f"Missing FA_MAP duotone icon for {bs_name!r} -> {fa_name!r}"

    for brand_key, brand_name in badges.BRAND_MAP.items():
        p = icons.resolve_icon_path(f"fa_pro/brands/{brand_name}")
        assert p.is_file(), f"Missing BRAND_MAP icon for {brand_key!r} -> {brand_name!r}"

    # 2. Every explicit assets/icons/...svg reference in pipeline/thumbnail_gen.py
    thumb_src = (REPO_ROOT / "pipeline" / "thumbnail_gen.py").read_text(encoding="utf-8")
    explicit_paths = sorted(set(re.findall(r"assets/icons/([a-zA-Z0-9_./-]+\.svg)", thumb_src)))
    assert explicit_paths, "Expected explicit icon references in pipeline/thumbnail_gen.py"
    for rel in explicit_paths:
        assert (ICONS_ROOT / rel).is_file(), f"Missing explicit thumbnail icon: assets/icons/{rel}"

    # 3. Material & docstring examples
    assert icons.resolve_icon_path("verified", pack="material", style="rounded").is_file()
    assert icons.resolve_icon_path("home", pack="material", style="outlined").is_file()


def test_brand_assets_and_root_directory_clean():
    brand_files = {p.name for p in BRAND_ROOT.iterdir() if p.is_file()}
    assert brand_files == EXPECTED_BRAND_FILES, (
        f"Unexpected assets/brand/ contents: {sorted(brand_files)}"
    )

    for forbidden_dir in ("video", "chapters", "shorts", "icons", "brand", "scripts"):
        assert not (REPO_ROOT / forbidden_dir).exists(), (
            f"Leftover root directory must not exist: {forbidden_dir}/"
        )

    root_images = sorted(
        p.name
        for ext in ("*.png", "*.jpg", "*.jpeg", "*.svg")
        for p in REPO_ROOT.glob(ext)
    )
    assert root_images == [], f"Stray root image/SVG files found: {root_images}"
    for emblem_name in ("modeg-bg.png", "modeg-icon.jpg"):
        assert (REPO_ROOT / "assets" / "emblems" / emblem_name).is_file(), (
            f"Missing preserved official MoDEG emblem asset: assets/emblems/{emblem_name}"
        )
    assert not (REPO_ROOT / "IMAGE-SOURCES.md").exists(), (
        "Leftover IMAGE-SOURCES.md must not exist at repo root"
    )
    assert not (REPO_ROOT / "image-source-domains.txt").exists(), (
        "image-source-domains.txt must live in assets/image-source-domains.txt"
    )
    assert (REPO_ROOT / "assets" / "image-source-domains.txt").is_file()
    assert not (REPO_ROOT / "build_video.py").exists(), (
        "build_video.py must live in pipeline/build_video.py"
    )
    assert (REPO_ROOT / "pipeline" / "build_video.py").is_file()
    assert not (REPO_ROOT / "qc_local.py").exists(), (
        "qc_local.py must live in pipeline/qc_local.py"
    )
    assert (REPO_ROOT / "pipeline" / "qc_local.py").is_file()
    assert not (REPO_ROOT / "scripts" / "localization_and_publish.py").exists(), (
        "localization_and_publish.py must live in pipeline/localization_and_publish.py"
    )
    assert (REPO_ROOT / "pipeline" / "localization_and_publish.py").is_file()
    assert not (REPO_ROOT / "deliver").exists(), "deliver/ must not exist"
    assert not (REPO_ROOT / "dist").exists(), "root dist/ must be removed; deliverables live under videos/<episode>/"
    assert (REPO_ROOT / "videos" / "iraq-digital-govt").is_dir(), "videos/iraq-digital-govt/ directory must exist"
    import subprocess
    gi_proc = subprocess.run(
        ["git", "check-ignore", "-q", "videos/iraq-digital-govt/"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        timeout=15,
    )
    assert gi_proc.returncode != 0, "videos/iraq-digital-govt/ must NOT be gitignored"
    assert not (REPO_ROOT / "assets" / "emblems" / "iraq_ministry_of_communications.svg").exists(), (
        "Legacy Communications emblem must be deleted"
    )
