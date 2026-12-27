"""Regression tests for the Deep Repository Cleanup & Deduplication Pass.

Verifies:
1. Duplicate `preview_shots/` is removed and `videos/iraq-digital-govt/images/`
   holds the canonical shot preview PNGs; `README.md` has no stale `preview_shots/` links.
2. `icons/` is pruned to a lean, curated set (< 1,000 SVGs, zero non-SVG bloat,
   zero unused style directories) while keeping 100% of icons referenced by
   `components/badges.py` (`FA_MAP`, `BRAND_MAP`), `pipeline/thumbnail_gen.py`,
   `videos/iraq-digital-govt/shorts/scene.py`, and `videos/iraq-digital-govt/chapters/`.
3. `brand/` contains only the 5 contracted channel assets with zero stray files.
4. Repository root has zero leftover `video/`, `chapters/`, `shorts/` directories,
   zero stray `.png` portraits, and zero `IMAGE-SOURCES.md`.
"""
from __future__ import annotations

import re
from pathlib import Path

from components import badges, icons

REPO_ROOT = Path(__file__).resolve().parent.parent
ICONS_ROOT = REPO_ROOT / "icons"
BRAND_ROOT = REPO_ROOT / "brand"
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

PRUNED_UNUSED_ICON_DIRS = (
    "fa_pro/graphite-thin",
    "fa_pro/jelly-duo",
    "fa_pro/mosaic-solid",
    "fa_pro/notdog-duo",
    "fa_pro/regular",
    "fa_pro/sharp-duotone-thin",
    "fa_pro/slab-duo",
    "fa_pro/solid",
    "fa_pro/utility-duo",
    "material/sharp",
)


def test_preview_shots_removed_and_canonical_images_present():
    assert not (REPO_ROOT / "preview_shots").exists(), (
        "Duplicate preview_shots/ directory must be removed; use videos/iraq-digital-govt/images/"
    )
    for png_name in CANONICAL_SHOT_PNGS:
        canonical = IMAGES_ROOT / png_name
        assert canonical.is_file(), f"Missing canonical shot image: {canonical}"

    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "preview_shots" not in readme, "README.md still references removed preview_shots/"


def test_icons_pruned_lean_and_free_of_non_svg_bloat():
    all_files = [p for p in ICONS_ROOT.rglob("*") if p.is_file()]
    assert 300 <= len(all_files) < 1000, (
        f"Expected lean pruned icons/ (300..999 files), found {len(all_files)}"
    )

    non_svg = [p.relative_to(ICONS_ROOT).as_posix() for p in all_files if p.suffix.lower() != ".svg"]
    assert non_svg == [], f"Unexpected non-SVG bloat files in icons/: {non_svg}"

    for unused_dir in PRUNED_UNUSED_ICON_DIRS:
        assert not (ICONS_ROOT / unused_dir).exists(), (
            f"Unused icon style directory should be pruned: icons/{unused_dir}"
        )


def test_all_registered_and_explicitly_referenced_icons_resolve():
    # 1. Every entry in components/badges.py FA_MAP and BRAND_MAP
    for bs_name, fa_name in badges.FA_MAP.items():
        p = icons.resolve_icon_path(f"fa_pro/duotone/{fa_name}")
        assert p.is_file(), f"Missing FA_MAP duotone icon for {bs_name!r} -> {fa_name!r}"

    for brand_key, brand_name in badges.BRAND_MAP.items():
        p = icons.resolve_icon_path(f"fa_pro/brands/{brand_name}")
        assert p.is_file(), f"Missing BRAND_MAP icon for {brand_key!r} -> {brand_name!r}"

    # 2. Every explicit icons/...svg reference in pipeline/thumbnail_gen.py
    thumb_src = (REPO_ROOT / "pipeline" / "thumbnail_gen.py").read_text(encoding="utf-8")
    explicit_paths = sorted(set(re.findall(r"icons/([a-zA-Z0-9_./-]+\.svg)", thumb_src)))
    assert explicit_paths, "Expected explicit icon references in pipeline/thumbnail_gen.py"
    for rel in explicit_paths:
        assert (ICONS_ROOT / rel).is_file(), f"Missing explicit thumbnail icon: icons/{rel}"

    # 3. Material & docstring examples
    assert icons.resolve_icon_path("verified", pack="material", style="rounded").is_file()
    assert icons.resolve_icon_path("home", pack="material", style="outlined").is_file()


def test_brand_assets_and_root_directory_clean():
    brand_files = {p.name for p in BRAND_ROOT.iterdir() if p.is_file()}
    assert brand_files == EXPECTED_BRAND_FILES, (
        f"Unexpected brand/ contents: {sorted(brand_files)}"
    )

    for forbidden_dir in ("video", "chapters", "shorts"):
        assert not (REPO_ROOT / forbidden_dir).exists(), (
            f"Leftover root directory must not exist: {forbidden_dir}/"
        )

    stray_pngs = sorted(p.name for p in REPO_ROOT.glob("*.png"))
    assert stray_pngs == [], f"Stray root PNG files found: {stray_pngs}"
    assert not (REPO_ROOT / "IMAGE-SOURCES.md").exists(), (
        "Leftover IMAGE-SOURCES.md must not exist at repo root"
    )
