"""Unit tests for the Iraq Digital Government episode reorg, high-res framed people portraits,
official Iraqi Ministry of Digital Economy & Governance (MoDEG) emblem in cover/thumbnails, and headless shorts import."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]
EPISODE_DIR = REPO_ROOT / "videos" / "iraq-digital-govt"
PEOPLE_DIR = REPO_ROOT / "assets" / "people"
EMBLEMS_DIR = REPO_ROOT / "assets" / "emblems"
MODEG_ICON = EMBLEMS_DIR / "modeg-icon.jpg"
MODEG_BG = EMBLEMS_DIR / "modeg-bg.png"
LEGACY_COMM_EMBLEM = EMBLEMS_DIR / "iraq_ministry_of_communications.svg"


def test_episode_directory_layout_and_clean_root():
    """All episode-specific files live under videos/iraq-digital-govt/ and people portraits under assets/people/ with zero stray root portrait PNGs/SVGs."""
    assert EPISODE_DIR.is_dir()
    for sub in ("chapters", "images"):
        assert (EPISODE_DIR / sub).is_dir(), f"Missing episode subdirectory: {sub}"
    assert not (EPISODE_DIR / "shorts").exists(), "Shorts directory must be removed"
    assert PEOPLE_DIR.is_dir(), "Missing shared people portraits directory: assets/people/"
    for fname in (
        "episode_facts.py",
        "script-round36.txt",
        "STANDARDS.md",
        "verification-round36.md",
        "cover.png",
    ):
        assert (EPISODE_DIR / fname).is_file(), f"Missing episode file: {fname}"

    # Old root episode directories and episode-scoped images/people must not exist
    for old_dir in ("chapters", "shorts", "video"):
        assert not (REPO_ROOT / old_dir).exists(), f"Legacy root dir still exists: {old_dir}"
    assert not (EPISODE_DIR / "images" / "people").exists(), (
        "People portraits must live in root assets/people/, not videos/iraq-digital-govt/images/people/"
    )

    # Zero stray image/SVG files at repo root (portraits live in assets/people/, MoDEG emblems in assets/emblems/)
    root_images = sorted(
        p.name
        for ext in ("*.png", "*.jpg", "*.jpeg", "*.svg")
        for p in REPO_ROOT.glob(ext)
    )
    assert root_images == [], f"Stray image/SVG files at repo root: {root_images}"

    # Zero IMAGE-SOURCES.md anywhere
    assert not (REPO_ROOT / "IMAGE-SOURCES.md").exists()

    # Moved root files live in assets/ and pipeline/ (zero copies at repo root)
    assert not (REPO_ROOT / "image-source-domains.txt").exists()
    assert (REPO_ROOT / "assets" / "image-source-domains.txt").is_file()
    assert not (REPO_ROOT / "build_video.py").exists()
    assert (REPO_ROOT / "pipeline" / "build_video.py").is_file()
    assert not (REPO_ROOT / "qc_local.py").exists()
    assert (REPO_ROOT / "pipeline" / "qc_local.py").is_file()
    assert not (REPO_ROOT / "scripts").exists()
    assert not (REPO_ROOT / "scripts" / "localization_and_publish.py").exists()
    assert (REPO_ROOT / "pipeline" / "localization_and_publish.py").is_file()
    assert not (REPO_ROOT / "deliver").exists()
    assert not (REPO_ROOT / "dist").exists()
    assert (REPO_ROOT / "videos" / "iraq-digital-govt" / "metadata_seo.md").is_file()
    gi_proc = subprocess.run(
        ["git", "check-ignore", "-q", "videos/iraq-digital-govt/metadata_seo.md"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        timeout=15,
    )
    assert gi_proc.returncode != 0, "videos/iraq-digital-govt/ must NOT be ignored by .gitignore"

    # All 23 PR #79 rendered shot PNGs + portrait shot PNGs live under videos/iraq-digital-govt/images/
    rendered_pngs = sorted(p.name for p in (EPISODE_DIR / "images").glob("*.png"))
    assert len(rendered_pngs) >= 25, f"Expected >=25 rendered PNGs, got {len(rendered_pngs)}"
    for expected_png in (
        "01_S01Hook.png",
        "02_S02NoLaw.png",
        "03_S03Pocket.png",
        "04_S04Dollar.png",
        "05_S05Gtmi.png",
        "06_S06Title.png",
        "S43CvMinistries.png",
        "S73PmGuarantee.png",
        "ch02_S14UnifyOrRepeat.png",
        "ch02_S17Cash94.png",
        "ch03_S19bGoogleCommerce.png",
        "ch04_S29TheMath.png",
        "ch05_S32OilShare.png",
        "ch06_S37Timeline.png",
        "ch07_S47Attendance261.png",
        "ch07_S53CArticle19Retain80.png",
        "ch08_S55SevenDirectorates.png",
        "ch09_S67Founded2003.png",
        "ch10_S78ThreeObstacles.png",
        "ch11_S90OneRoofOneApp.png",
        "ch12_S97SignatureLaw2012.png",
        "ch13_S106CoreAndTotal.png",
        "ch13_S108SaudiJordan.png",
        "ch14_S111ThreeTests.png",
        "ch14_S124EndBridge.png",
    ):
        assert expected_png in rendered_pngs, f"Missing rendered PNG: {expected_png}"


def test_people_portraits_present_and_high_resolution():
    """Verified high-resolution official people portraits live in assets/people/ and resolve cleanly."""
    from components.realmedia import PORTRAIT_REGISTRY, resolve_portrait_path

    expected_files = [
        PEOPLE_DIR / "علي الزيدي.png",
        PEOPLE_DIR / "محمد صاحب الدراجي.png",
        PEOPLE_DIR / "محمد شياع السوداني.png",
        PEOPLE_DIR / "هيام الياسري.png",
        PEOPLE_DIR / "حيدر العبادي.png",
        PEOPLE_DIR / "مصطفى سند.png",
    ]
    for path in expected_files:
        assert path.is_file(), f"Missing portrait file: {path}"
        with Image.open(path) as im:
            assert im.width >= 500 and im.height >= 500, f"Portrait too small: {path} {im.size}"
        assert resolve_portrait_path(path.name) == path

    assert resolve_portrait_path("zaidi") == PEOPLE_DIR / "علي الزيدي.png"
    assert resolve_portrait_path("darraji") == PEOPLE_DIR / "محمد صاحب الدراجي.png"
    assert set(PORTRAIT_REGISTRY.keys()) >= {"zaidi", "darraji"}


def test_portrait_mandatory_clean_border_enforcement(tmp_path):
    """Every person portrait must have a clean visible border/frame (border_width <= 0 rejected)."""
    from components.realmedia import render_framed_portrait_plate
    from components.tokens import C

    with pytest.raises(ValueError, match="border_width"):
        render_framed_portrait_plate("darraji", border=C.GOLD, border_width=0)

    with pytest.raises(ValueError, match="border_width"):
        render_framed_portrait_plate("zaidi", border=C.GOLD, border_width=-4)

    for key in (
        "darraji",
        "محمد شياع السوداني.png",
        "هيام الياسري.png",
        "حيدر العبادي.png",
        "مصطفى سند.png",
    ):
        plate_path = render_framed_portrait_plate(
            key, width=4.0, height=5.0, border=C.GOLD, border_width=10
        )
        assert plate_path.is_file()
        with Image.open(plate_path) as im:
            assert im.mode == "RGBA"
            assert im.width >= 400 and im.height >= 500


def test_multi_person_portraits_enforce_identical_dimensions():
    """Whenever >1 person portrait appears in the same shot, all portraits share identical width & height."""
    from components.realmedia import (
        enforce_uniform_portrait_dimensions,
        framed_portrait_pair,
    )
    from components.tokens import C

    pair = framed_portrait_pair(
        ["darraji", "zaidi"],
        width=3.2,
        height=3.8,
        border=C.GOLD,
    )
    assert len(pair) == 2
    p0, p1 = pair[0], pair[1]
    assert abs(p0.width - p1.width) < 1e-3, f"Width mismatch: {p0.width} vs {p1.width}"
    assert abs(p0.height - p1.height) < 1e-3, f"Height mismatch: {p0.height} vs {p1.height}"

    # Verify portrait_pair_uniform across newly added officials (2-person and 4-person groups)
    if str(EPISODE_DIR) not in sys.path:
        sys.path.insert(0, str(EPISODE_DIR))
    from chapters._helpers import portrait_pair_uniform

    ministers = portrait_pair_uniform(
        ["مصطفى سند.png", "محمد صاحب الدراجي.png"],
        width=2.0,
        height=2.4,
        border=C.GOLD,
        border_width=10,
    )
    assert len(ministers) == 2
    assert abs(ministers[0].width - ministers[1].width) < 1e-3
    assert abs(ministers[0].height - ministers[1].height) < 1e-3

    quad = portrait_pair_uniform(
        ["محمد شياع السوداني.png", "هيام الياسري.png", "حيدر العبادي.png", "مصطفى سند.png"],
        width=2.4,
        height=2.9,
        border=C.GOLD,
        border_width=10,
    )
    assert len(quad) == 4
    for m in quad[1:]:
        assert abs(m.width - quad[0].width) < 1e-3
        assert abs(m.height - quad[0].height) < 1e-3
        assert getattr(m, "portrait_border_width", 0) >= 8

    # Verify enforce_uniform_portrait_dimensions normalizes mismatched sizes
    p1.scale(1.35)
    assert abs(p0.width - p1.width) > 0.1
    enforce_uniform_portrait_dimensions([p0, p1], width=3.0, height=3.6)
    assert abs(p0.width - p1.width) < 1e-3
    assert abs(p0.height - p1.height) < 1e-3


@pytest.mark.parametrize(
    ("module_name", "scene_name", "expected_portraits"),
    [
        ("shots06_origin", "S44CvVerdict", 1),
        ("shots07_boycott", "S50YasiriWarning", 1),
        ("shots09_science", "S68Merged2015", 1),
        ("shots10_obstacles", "S86SameSlogan", 2),
        ("shots11_data", "S92bDataGovernance", 1),
    ],
)
def test_wired_official_portrait_shots_construct_with_clean_borders(
    module_name: str, scene_name: str, expected_portraits: int
):
    """Every newly wired official portrait shot constructs cleanly with bordered portraits and uniform pair sizing."""
    import importlib
    from manim import config

    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    if str(EPISODE_DIR) not in sys.path:
        sys.path.insert(0, str(EPISODE_DIR))

    config.dry_run = True
    config.write_to_movie = False
    config.save_last_frame = False
    config.verbosity = "ERROR"

    mod = importlib.import_module(f"chapters.{module_name}")
    sc = getattr(mod, scene_name)()
    sc.animate_mode = False
    sc.play = lambda *a, **kw: None
    sc.wait = lambda *a, **kw: None
    sc.construct()

    portraits = []
    seen = set()

    def _walk(mob):
        if id(mob) in seen:
            return
        seen.add(id(mob))
        if hasattr(mob, "portrait_source"):
            portraits.append(mob)
        for sub in getattr(mob, "submobjects", []):
            _walk(sub)

    for top in sc.mobjects:
        _walk(top)

    assert len(portraits) == expected_portraits, (
        f"{scene_name}: expected {expected_portraits} portrait(s), found {len(portraits)}"
    )
    for p in portraits:
        assert getattr(p, "portrait_border_width", 0) >= 8, f"{scene_name}: missing clean border"
        assert Path(p.portrait_source).is_file(), f"{scene_name}: missing source {p.portrait_source}"
    if len(portraits) >= 2:
        for p in portraits[1:]:
            assert abs(p.width - portraits[0].width) < 1e-3, f"{scene_name}: portrait width mismatch"
            assert abs(p.height - portraits[0].height) < 1e-3, f"{scene_name}: portrait height mismatch"


def test_official_ministry_emblem_and_cover_thumbnail():
    """Official Iraqi Ministry of Digital Economy & Governance (MoDEG) emblems are bundled and composited into 4K cover."""
    from pipeline import thumbnail_gen

    assert not LEGACY_COMM_EMBLEM.exists(), (
        "Legacy/wrong Iraqi Ministry of Communications emblem must be deleted"
    )
    assert MODEG_ICON.is_file(), "Official MoDEG icon emblem missing: assets/emblems/modeg-icon.jpg"
    assert MODEG_BG.is_file(), "Official MoDEG banner artwork missing: assets/emblems/modeg-bg.png"
    with Image.open(MODEG_ICON) as im:
        assert im.width >= 1000 and im.height >= 1000, f"MoDEG icon too small: {im.size}"
    with Image.open(MODEG_BG) as im:
        assert im.width >= 1000 and im.height >= 400, f"MoDEG banner too small: {im.size}"

    assert thumbnail_gen.OFFICIAL_MINISTRY_EMBLEM == MODEG_ICON
    assert thumbnail_gen.OFFICIAL_MODEG_EMBLEM == MODEG_ICON
    assert thumbnail_gen.OFFICIAL_MODEG_BANNER == MODEG_BG

    cover = EPISODE_DIR / "cover.png"
    assert cover.is_file(), "videos/iraq-digital-govt/cover.png missing"
    with Image.open(cover) as im:
        assert im.size == (3840, 2160), f"Cover must be 4K (3840x2160), got {im.size}"

    # Deleted legacy emblems must never be referenced
    src = (REPO_ROOT / "pipeline" / "thumbnail_gen.py").read_text(encoding="utf-8")
    assert "خلفية فيديو يوتيوب" not in src
    assert "iraq_ministry_of_communications" not in src


def test_qc_audit_works_without_manim():
    """qc_local.py --audit-deliver must succeed in a headless environment without manim."""
    code = r"""
import sys, importlib.abc

class BlockManim(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path, target=None):
        if fullname == "manim" or fullname.startswith("manim."):
            raise ModuleNotFoundError("manim blocked for headless test")
        return None

sys.meta_path.insert(0, BlockManim())
sys.path.insert(0, ".")
sys.path.insert(0, "videos/iraq-digital-govt")

from pipeline import qc_local
rc = qc_local.main(["--audit-deliver"])
assert rc in (0, None), f"qc_local --audit-deliver returned {rc}"
"""
    proc = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 0, f"Headless audit failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"


def test_visual_defect_fixes_and_episode_images():
    """Verified shot PNGs live in videos/iraq-digital-govt/images/ and U-Haul URL is removed."""
    images_dir = EPISODE_DIR / "images"
    for png in (
        "03_S03Pocket.png",
        "05_S05Gtmi.png",
        "S43CvMinistries.png",
        "S73PmGuarantee.png",
    ):
        p = images_dir / png
        assert p.is_file(), f"Missing verified shot PNG: {p}"
        with Image.open(p) as im:
            assert im.width >= 1280 and im.height >= 720

    ms_src = (REPO_ROOT / "pipeline" / "media_selector.py").read_text(encoding="utf-8")
    assert "U-Haul" not in ms_src and "u-haul" not in ms_src.lower()
