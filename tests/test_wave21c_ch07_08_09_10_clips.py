"""Wave 21C tests — Chapters 07, 08, 09, and 10 visual cleanup & HD (1280x720) clips export."""
from __future__ import annotations

import ast
import importlib
import sys
from pathlib import Path

import pytest
from manim import ImageMobject, config
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]
EPISODE_DIR = REPO_ROOT / "videos" / "iraq-digital-govt"
CHAPTERS_DIR = EPISODE_DIR / "chapters"
CLIPS_DIR = EPISODE_DIR / "clips"

CHAPTER_SPECS = [
    ("ch07", "shots07_boycott.py"),
    ("ch08", "shots08_structure.py"),
    ("ch09", "shots09_science.py"),
    ("ch10", "shots10_obstacles.py"),
]


def _discover_scenes() -> list[tuple[str, str, str]]:
    """Return list of (prefix, filename, scene_name) for every Scene subclass in Ch07-Ch10."""
    out: list[tuple[str, str, str]] = []
    for prefix, fname in CHAPTER_SPECS:
        path = CHAPTERS_DIR / fname
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                bases = [
                    b.id if isinstance(b, ast.Name) else b.attr
                    for b in node.bases
                    if isinstance(b, (ast.Name, ast.Attribute))
                ]
                if any("Scene" in b for b in bases):
                    out.append((prefix, fname, node.name))
    return out


ALL_CH07_10_SCENES = _discover_scenes()


def _ensure_paths() -> None:
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    if str(EPISODE_DIR) not in sys.path:
        sys.path.insert(0, str(EPISODE_DIR))


def _is_full_bleed_or_ambient(mob) -> bool:
    if getattr(mob, "_is_ambient_glow", False):
        return True
    if isinstance(mob, ImageMobject):
        fname = str(getattr(mob, "file_name", "") or "").lower()
        if "glow" in fname:
            return True
        if mob.width >= 13.0 and mob.height >= 7.0:
            return True
    if mob.height >= 7.5:
        return True
    return False


def test_ch07_10_scene_inventory_non_empty():
    """All four target chapter files expose their expected Scene subclasses."""
    counts = {prefix: 0 for prefix, _ in CHAPTER_SPECS}
    for prefix, _, _ in ALL_CH07_10_SCENES:
        counts[prefix] += 1
    assert counts["ch07"] == 15
    assert counts["ch08"] == 9
    assert counts["ch09"] == 10
    assert counts["ch10"] == 15
    assert len(ALL_CH07_10_SCENES) == 49


def test_no_uppercase_clips_directory():
    """Ensure the output directory is lowercase clips/ and no uppercase Clips/ folder exists."""
    assert CLIPS_DIR.is_dir(), f"Expected lowercase clips directory at {CLIPS_DIR}"
    assert not (EPISODE_DIR / "Clips").exists(), "Uppercase Clips/ directory must not exist"


@pytest.mark.parametrize("prefix,fname,scene_name", ALL_CH07_10_SCENES)
def test_every_scene_has_hd_1280x720_clip_png(prefix: str, fname: str, scene_name: str):
    """Every Scene subclass in shots07/08/09/10 has a rendered 1280x720 PNG in clips/."""
    png_path = CLIPS_DIR / f"{prefix}_{scene_name}.png"
    assert png_path.is_file(), f"Missing HD Clip PNG for {fname}:{scene_name}: {png_path}"
    assert png_path.stat().st_size > 20_000, f"Clip PNG unexpectedly small: {png_path}"
    with Image.open(png_path) as im:
        assert im.size == (1280, 720), f"{png_path.name}: expected 1280x720, got {im.size}"


def test_s73_pm_guarantee_does_not_render_pm_title_on_screen():
    """S73PmGuarantee must NOT render «رئيس الوزراء» on-screen (kept in voiceover only)."""
    src = (CHAPTERS_DIR / "shots09_science.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    s73_node = next(
        n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "S73PmGuarantee"
    )
    rendered_strings = [
        node.value
        for node in ast.walk(s73_node)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    ]
    # Ignore the class docstring when checking rendered on-screen string literals
    doc = ast.get_docstring(s73_node)
    on_screen_strings = [s for s in rendered_strings if s != doc]
    for s in on_screen_strings:
        assert "رئيس الوزراء" not in s, (
            f"S73PmGuarantee must not render «رئيس الوزراء» on-screen; found literal: {s!r}"
        )
    assert "علي الزيدي" in on_screen_strings
    assert "بقاء المخصصات" in on_screen_strings


@pytest.mark.parametrize("prefix,fname", CHAPTER_SPECS)
def test_zero_forbidden_google_spelling_and_no_text_box_clutter(prefix: str, fname: str):
    """Ch07-Ch10 files must never contain «غوغل» and must not wrap text in label_plate/pill/plaque/dark_band boxes."""
    src = (CHAPTERS_DIR / fname).read_text(encoding="utf-8")
    assert "غوغل" not in src, f"Forbidden spelling «غوغل» found in {fname} (must use «كوكل»)"

    tree = ast.parse(src, filename=fname)
    forbidden_box_calls = {"label_plate", "pill", "plaque", "dark_band", "info_card"}
    found_boxes: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            fn = None
            if isinstance(node.func, ast.Name):
                fn = node.func.id
            elif isinstance(node.func, ast.Attribute):
                fn = node.func.attr
            if fn in forbidden_box_calls:
                found_boxes.append((getattr(node, "lineno", 0), fn))
    assert found_boxes == [], f"{fname} still uses text-box helpers: {found_boxes}"


@pytest.mark.parametrize(
    "module_name,scene_name",
    [
        ("shots07_boycott", "S45BoycottBlocs"),
        ("shots07_boycott", "S50YasiriWarning"),
        ("shots07_boycott", "S53ETwoBudgetDates"),
        ("shots08_structure", "S54NotFromZero"),
        ("shots08_structure", "S55SevenDirectorates"),
        ("shots09_science", "S73PmGuarantee"),
        ("shots10_obstacles", "S81CommissionCap"),
        ("shots10_obstacles", "S82EcommerceSystem"),
        ("shots10_obstacles", "S86SameSlogan"),
    ],
)
def test_key_ch07_10_scenes_clear_bottom_15_percent_caption_zone(module_name: str, scene_name: str):
    """Foreground mobjects in representative Ch07-Ch10 scenes stay above y >= -2.80."""
    _ensure_paths()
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

    foreground = [m for m in sc.mobjects if not _is_full_bleed_or_ambient(m)]
    assert foreground, f"{scene_name}: expected foreground mobjects"
    for mob in foreground:
        bottom_y = float(mob.get_bottom()[1])
        assert bottom_y >= -2.80, (
            f"{module_name}.{scene_name}: foreground mobject intrudes into bottom-15% caption zone "
            f"(y={bottom_y:.3f} < -2.80)"
        )
