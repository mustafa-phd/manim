"""Wave 16B unit tests: complete official portrait inventory in assets/people/,
PORTRAIT_REGISTRY coverage, upgraded high-res portraits, wired Ch06/Ch12 shots,
and HD (1280x720) preview PNGs."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]
EPISODE_DIR = REPO_ROOT / "videos" / "iraq-digital-govt"
PEOPLE_DIR = REPO_ROOT / "assets" / "people"

EXPECTED_PORTRAITS = {
    "darraji": "محمد صاحب الدراجي.png",
    "zaidi": "علي الزيدي.png",
    "sudani": "محمد شياع السوداني.png",
    "yasiri": "هيام الياسري.png",
    "abadi": "حيدر العبادي.png",
    "sanad": "مصطفى سند.png",
    "salih": "مظهر محمد صالح.png",
    "kilabi": "يوسف الكلابي.png",
    "moussawi": "مصطفى الموسوي.png",
    "tamimi": "رياض التميمي.png",
    "marsoumi": "نبيل المرسومي.png",
}


def test_all_eleven_official_portraits_present_and_high_res():
    """All 11 official portraits exist in assets/people/ at >=500x500, with مصطفى سند upgraded."""
    for key, filename in EXPECTED_PORTRAITS.items():
        path = PEOPLE_DIR / filename
        assert path.is_file(), f"Missing portrait for '{key}': {path}"
        with Image.open(path) as im:
            assert im.mode in ("RGB", "RGBA"), f"Unexpected mode {im.mode} for {path.name}"
            assert im.width >= 500 and im.height >= 500, (
                f"Portrait too small for '{key}': {path.name} is {im.size}"
            )

    sanad_path = PEOPLE_DIR / "مصطفى سند.png"
    with Image.open(sanad_path) as im:
        assert im.width >= 600 and im.height >= 750, (
            f"Expected upgraded مصطفى سند.png (>=600x750), got {im.size}"
        )


def test_every_assets_people_file_is_registered_and_resolves():
    """Every PNG in assets/people/ is registered in PORTRAIT_REGISTRY and resolves by English and Arabic keys."""
    from components.realmedia import PORTRAIT_REGISTRY, resolve_portrait_path

    registered_files = set(PORTRAIT_REGISTRY.values())
    disk_files = {p.name for p in PEOPLE_DIR.glob("*.png")}
    assert disk_files, "assets/people/ contains no PNG files"
    assert disk_files <= registered_files, (
        f"Unregistered portrait files in assets/people/: {sorted(disk_files - registered_files)}"
    )

    for key, filename in EXPECTED_PORTRAITS.items():
        expected_path = PEOPLE_DIR / filename
        assert resolve_portrait_path(key) == expected_path
        assert resolve_portrait_path(filename) == expected_path
        assert resolve_portrait_path(Path(filename).stem) == expected_path

    assert resolve_portrait_path("mudher_salih") == PEOPLE_DIR / "مظهر محمد صالح.png"


def test_new_official_portraits_render_with_mandatory_clean_border():
    """All 5 newly added official portraits render bordered RGBA plates and reject border_width <= 0."""
    from components.realmedia import render_framed_portrait_plate
    from components.tokens import C

    new_keys = ("salih", "kilabi", "moussawi", "tamimi", "marsoumi")
    for key in new_keys:
        with pytest.raises(ValueError, match="border_width"):
            render_framed_portrait_plate(key, border=C.GOLD, border_width=0)

        plate = render_framed_portrait_plate(
            key, width=3.2, height=3.8, border=C.GOLD, border_width=10
        )
        assert plate.is_file(), f"Failed to render plate for {key}"
        with Image.open(plate) as im:
            assert im.mode == "RGBA"
            assert im.width >= 320 and im.height >= 380


@pytest.mark.parametrize(
    ("module_name", "scene_name", "expected_filenames"),
    [
        (
            "shots06_origin",
            "S40TwoStories",
            {"محمد صاحب الدراجي.png", "رياض التميمي.png"},
        ),
        (
            "shots12_supporters",
            "S95MinisterSolved",
            {"محمد صاحب الدراجي.png"},
        ),
    ],
)
def test_wave16b_wired_shots_construct_with_bordered_uniform_portraits(
    module_name: str,
    scene_name: str,
    expected_filenames: set[str],
):
    """Newly wired Ch06/Ch12 official portrait shots construct with bordered portraits and uniform multi-person sizing."""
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

    found_names = {Path(p.portrait_source).name for p in portraits}
    assert len(portraits) == len(expected_filenames), (
        f"{scene_name}: expected {len(expected_filenames)} portrait(s), found {len(portraits)}"
    )
    assert found_names == expected_filenames, (
        f"{scene_name}: expected portraits {expected_filenames}, got {found_names}"
    )

    for p in portraits:
        assert getattr(p, "portrait_border_width", 0) >= 8, f"{scene_name}: missing clean border"
        assert Path(p.portrait_source).is_file(), f"{scene_name}: missing source {p.portrait_source}"

    if len(portraits) >= 2:
        for p in portraits[1:]:
            assert abs(p.width - portraits[0].width) < 1e-3, (
                f"{scene_name}: portrait width mismatch ({p.width} vs {portraits[0].width})"
            )
            assert abs(p.height - portraits[0].height) < 1e-3, (
                f"{scene_name}: portrait height mismatch ({p.height} vs {portraits[0].height})"
            )


def test_wave16b_hd_preview_pngs_exist_at_1280x720():
    """Rendered HD preview PNGs for modified Ch06/Ch12 shots exist at exact 1280x720."""
    images_dir = EPISODE_DIR / "images"
    for png in ("ch06_S40TwoStories.png", "ch12_S95MinisterSolved.png"):
        path = images_dir / png
        assert path.is_file(), f"Missing rendered HD preview: {path}"
        with Image.open(path) as im:
            assert im.size == (1280, 720), f"{png}: expected 1280x720, got {im.size}"
