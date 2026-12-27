"""Wave 21B verification suite for Chapters 01, 03, 05, and 06 visual cleanup & HD clips.

Verifies:
1. Every single `Scene` subclass in `shots01_opening.py`, `shots03_cloud.py`,
   `shots05_budget.py`, and `shots06_origin.py` has a rendered exact HD `1280x720`
   PNG in `videos/iraq-digital-govt/clips/` (`ch01_*.png`, `ch03_*.png`,
   `ch05_*.png`, `ch06_*.png`), and no uppercase `Clips/` directory exists.
2. Every exported clip is non-blank, valid PNG, and exact `(1280, 720)` resolution.
3. Zero forbidden `غوغل` strings exist in any of the four chapter modules.
4. Unnecessary `pill()`, `plaque()`, `decree_card()`, and `status_chip()` box
   wrappers have been removed across all four chapter modules.
"""
from __future__ import annotations

import ast
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
EPISODE_DIR = REPO_ROOT / "videos" / "iraq-digital-govt"
CHAPTERS_DIR = EPISODE_DIR / "chapters"
CLIPS_DIR = EPISODE_DIR / "clips"

CHAPTER_SPECS = (
    ("ch01", CHAPTERS_DIR / "shots01_opening.py"),
    ("ch03", CHAPTERS_DIR / "shots03_cloud.py"),
    ("ch05", CHAPTERS_DIR / "shots05_budget.py"),
    ("ch06", CHAPTERS_DIR / "shots06_origin.py"),
)


def _discover_scene_names(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    scenes: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            bases = {
                b.id if isinstance(b, ast.Name) else (b.attr if isinstance(b, ast.Attribute) else "")
                for b in node.bases
            }
            if "Scene" in bases:
                scenes.append(node.name)
    return scenes


ALL_EXPECTED_CLIPS: list[tuple[str, str, Path]] = [
    (prefix, scene_name, CLIPS_DIR / f"{prefix}_{scene_name}.png")
    for prefix, ch_path in CHAPTER_SPECS
    for scene_name in _discover_scene_names(ch_path)
]


def test_wave21b_clips_dir_is_lowercase_and_no_uppercase_clips_dir():
    assert CLIPS_DIR.is_dir(), f"Expected lowercase clips directory: {CLIPS_DIR}"
    uppercase_dir = EPISODE_DIR / "Clips"
    assert not uppercase_dir.exists(), (
        f"Forbidden uppercase Clips/ directory must not exist: {uppercase_dir}"
    )


def test_wave21b_discovers_all_27_scenes_across_ch01_03_05_06():
    assert len(ALL_EXPECTED_CLIPS) == 27, (
        f"Expected 27 scenes across Ch01/03/05/06, discovered {len(ALL_EXPECTED_CLIPS)}"
    )


@pytest.mark.parametrize(
    ("prefix", "scene_name", "clip_path"),
    ALL_EXPECTED_CLIPS,
    ids=[f"{p}_{s}" for p, s, _ in ALL_EXPECTED_CLIPS],
)
def test_wave21b_every_scene_has_1280x720_hd_png_clip(
    prefix: str, scene_name: str, clip_path: Path
):
    assert clip_path.is_file(), f"Missing HD clip for {prefix}.{scene_name}: {clip_path}"
    assert clip_path.stat().st_size >= 40_000, (
        f"Clip {clip_path.name} suspiciously small ({clip_path.stat().st_size} bytes)"
    )
    with Image.open(clip_path) as im:
        assert im.format == "PNG", f"{clip_path.name} is not a PNG ({im.format})"
        assert im.size == (1280, 720), (
            f"{clip_path.name} expected exact HD 1280x720, got {im.size}"
        )
        arr = np.asarray(im.convert("RGB"), dtype=np.float32)
        assert float(arr.std()) > 15.0, (
            f"{clip_path.name} looks blank/flat (std={arr.std():.2f})"
        )


@pytest.mark.parametrize(
    ("prefix", "chapter_path"),
    CHAPTER_SPECS,
    ids=[p for p, _ in CHAPTER_SPECS],
)
def test_wave21b_zero_forbidden_google_spelling_and_removed_box_wrappers(
    prefix: str, chapter_path: Path
):
    src = chapter_path.read_text(encoding="utf-8")
    assert "غوغل" not in src, f"Forbidden spelling 'غوغل' found in {chapter_path.name} (must be كوكل)"

    tree = ast.parse(src, filename=str(chapter_path))
    forbidden_box_calls = {"pill", "plaque", "decree_card", "status_chip"}
    found = [
        (node.lineno, node.func.id)
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in forbidden_box_calls
    ]
    assert found == [], (
        f"Unnecessary box wrapper call(s) remain in {chapter_path.name}: {found}"
    )
