"""Unit tests for Wave 19D — Chapter 9 S73PmGuarantee attribution, scrim contrast, and mobile caption-safe zone."""
from __future__ import annotations

import ast
import importlib
import sys
from pathlib import Path

import numpy as np
import pytest
from manim import ImageMobject, config
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]
EPISODE_DIR = REPO_ROOT / "videos" / "iraq-digital-govt"
SHOTS09_PATH = EPISODE_DIR / "chapters" / "shots09_science.py"
IMAGES_DIR = EPISODE_DIR / "images"

CH09_SCENES = [
    "S66NoExplanation",
    "S67Founded2003",
    "S68Merged2015",
    "S69NineYears",
    "S70Law17",
    "S71FourThousand",
    "S72Protests",
    "S73PmGuarantee",
    "S74CourtCase",
    "S76ResearchFuture",
]


def _ensure_paths() -> None:
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    if str(EPISODE_DIR) not in sys.path:
        sys.path.insert(0, str(EPISODE_DIR))


def _construct_dry_run(scene_name: str):
    _ensure_paths()
    config.dry_run = True
    config.write_to_movie = False
    config.save_last_frame = False
    config.verbosity = "ERROR"

    mod = importlib.import_module("chapters.shots09_science")
    cls = getattr(mod, scene_name)
    sc = cls()
    sc.animate_mode = False
    sc.play = lambda *a, **kw: None
    sc.wait = lambda *a, **kw: None
    sc.construct()
    return sc


def _is_full_bleed_or_ambient(mob) -> bool:
    if getattr(mob, "_is_ambient_glow", False):
        return True
    if isinstance(mob, ImageMobject):
        # Full-bleed background plate or soft ambient radial glow plate
        fname = str(getattr(mob, "file_name", "") or "").lower()
        if "glow" in fname:
            return True
        if mob.width >= 13.0 and mob.height >= 7.0:
            return True
    if mob.height >= 7.5:
        return True
    return False


def test_s73_source_separates_zaidi_from_pm_and_removes_english_contract():
    """S73PmGuarantee must not stack «رئيس الوزراء» directly above «علي الزيدي» or use un-scrimmed English contract."""
    src = SHOTS09_PATH.read_text(encoding="utf-8")
    assert "غوغل" not in src, "Forbidden spelling «غوغل» found in shots09_science.py (must use «كوكل»)"

    tree = ast.parse(src)
    s73_node = next(
        n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "S73PmGuarantee"
    )
    s73_src = ast.get_source_segment(src, s73_node) or ""

    # Must not use the bright un-scrimmed English contract photo
    assert "s73_pm_allowances_guarantee.jpg" not in s73_src
    assert "darken=0.9" not in s73_src
    assert "scrims=" in s73_src

    # Must use CAPTION_SAFE_BOTTOM_BUFF and not buff=0.80
    assert "CAPTION_SAFE_BOTTOM_BUFF" in s73_src
    assert "buff=0.80" not in s73_src

    # Must separate Ali Al-Zaidi nameplate from PM guarantee badge
    assert "علي الزيدي" in s73_src
    assert "ضمانة رئيس الوزراء" in s73_src
    assert "بقاء المخصصات" in s73_src
    assert "nameplate" in s73_src and "guarantee_badge" in s73_src

    # Verify «رئيس الوزراء» is never in the same VGroup call as «علي الزيدي»
    for node in ast.walk(s73_node):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "VGroup":
            seg = ast.get_source_segment(src, node) or ""
            if "علي الزيدي" in seg:
                assert "رئيس الوزراء" not in seg, (
                    "«رئيس الوزراء» must NOT be stacked with «علي الزيدي» in the same VGroup"
                )


def test_s73_portrait_bordered_and_horizontally_separated_from_guarantee():
    """S73PmGuarantee renders Ali Al-Zaidi's portrait with clean border, separated from guarantee/stamp."""
    sc = _construct_dry_run("S73PmGuarantee")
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

    for m in sc.mobjects:
        _walk(m)

    assert len(portraits) == 1
    portrait = portraits[0]
    assert getattr(portrait, "portrait_border_width", 0) >= 8
    assert Path(portrait.portrait_source).name == "علي الزيدي.png"
    assert Path(portrait.portrait_source).is_file()
    # Portrait lives on the right half, separated from left-column guarantee & stamp
    assert portrait.get_center()[0] > 0.5


@pytest.mark.parametrize("scene_name", CH09_SCENES)
def test_ch09_all_scenes_clear_bottom_15_percent_caption_zone(scene_name: str):
    """All foreground content in Chapter 9 stays at y >= -2.80 (bottom 15% YouTube mobile caption zone clear)."""
    sc = _construct_dry_run(scene_name)
    assert len(sc.mobjects) >= 2

    foreground = [m for m in sc.mobjects if not _is_full_bleed_or_ambient(m)]
    assert foreground, f"{scene_name}: expected foreground mobjects"
    for mob in foreground:
        bottom_y = float(mob.get_bottom()[1])
        assert bottom_y >= -2.80, (
            f"{scene_name}: foreground mobject intrudes into bottom-15% caption zone "
            f"(y={bottom_y:.3f} < -2.80)"
        )


@pytest.mark.parametrize("png_name", ["S73PmGuarantee.png", "ch09_S67Founded2003.png"])
def test_ch09_rendered_hd_previews_valid_and_caption_zone_clean(png_name: str):
    """Rendered HD 1280x720 Ch09 preview PNGs exist, are crisp 16:9 HD, and have a dark clear bottom-15% band."""
    path = IMAGES_DIR / png_name
    assert path.is_file(), f"Missing rendered HD preview: {path}"
    assert path.stat().st_size > 50_000, f"Preview PNG unexpectedly small: {path.stat().st_size} bytes"

    with Image.open(path) as im:
        assert im.size == (1280, 720), f"Expected HD 1280x720, got {im.size}"
        arr = np.asarray(im.convert("RGB"), dtype=np.float32)

    # Bottom 15% band (last 108 rows of 720p) should be dark & free of bright text/cards
    bottom_band = arr[int(720 * 0.85) :, :, :]
    mean_luma = float(
        (0.2126 * bottom_band[:, :, 0] + 0.7152 * bottom_band[:, :, 1] + 0.0722 * bottom_band[:, :, 2]).mean()
    )
    assert mean_luma < 45.0, (
        f"{png_name}: bottom-15% caption band mean luminance too high ({mean_luma:.1f}); "
        "check for caption-zone intrusion or weak dark scrim"
    )
