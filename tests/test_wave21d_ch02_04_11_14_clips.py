"""Wave 21D regression tests for chapters 02, 04, 11, 12, 13, and 14 clips & copy.

Verifies:
1. All 64 Scene subclasses across shots02/04/11/12/13/14 have rendered 1280x720
   non-blank PNGs in lowercase ``videos/iraq-digital-govt/clips/``.
2. Uppercase ``videos/iraq-digital-govt/Clips/`` does not exist.
3. ``videos/iraq-digital-govt/script-round36.txt`` has zero future-dated 2027
   phrases and ``pipeline.qc_local.check_retention_pacing()`` passes with 0
   violations.
4. Zero forbidden ``غوغل`` strings in the 6 owned chapter files or
   ``script-round36.txt``.
5. Minimized box/plaque/card clutter across the 6 owned chapter files.
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

from PIL import Image, ImageStat
import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
VIDEO_DIR = REPO_ROOT / "videos" / "iraq-digital-govt"
CHAPTERS_DIR = VIDEO_DIR / "chapters"
CLIPS_DIR = VIDEO_DIR / "clips"
SCRIPT_ROUND36 = VIDEO_DIR / "script-round36.txt"

OWNED_CHAPTERS: list[tuple[str, str]] = [
    ("ch02", "shots02_promises.py"),
    ("ch04", "shots04_money.py"),
    ("ch11", "shots11_data.py"),
    ("ch12", "shots12_supporters.py"),
    ("ch13", "shots13_gtmi.py"),
    ("ch14", "shots14_tests.py"),
]

_SCENE_BASES = {"Scene", "ThreeDScene", "MovingCameraScene"}


def _scene_names_in(py_file: Path) -> list[str]:
    tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
    names: list[str] = []
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            for base in node.bases:
                if (isinstance(base, ast.Name) and base.id in _SCENE_BASES) or (
                    isinstance(base, ast.Attribute) and base.attr in _SCENE_BASES
                ):
                    names.append(node.name)
                    break
    return names


def _all_expected_clips() -> list[tuple[str, str, Path]]:
    items: list[tuple[str, str, Path]] = []
    for prefix, filename in OWNED_CHAPTERS:
        py_file = CHAPTERS_DIR / filename
        for scene_name in _scene_names_in(py_file):
            items.append((prefix, scene_name, CLIPS_DIR / f"{prefix}_{scene_name}.png"))
    return items


EXPECTED_CLIPS = _all_expected_clips()


def test_lowercase_clips_directory_only():
    assert CLIPS_DIR.is_dir(), f"Expected lowercase clips dir at {CLIPS_DIR}"
    uppercase_dir = VIDEO_DIR / "Clips"
    assert not uppercase_dir.exists(), "Uppercase Clips/ directory must not exist"
    assert len(EXPECTED_CLIPS) == 64, (
        f"Expected 64 Scene subclasses across ch02/04/11/12/13/14, found {len(EXPECTED_CLIPS)}"
    )


@pytest.mark.parametrize(
    ("prefix", "scene_name", "png_path"),
    EXPECTED_CLIPS,
    ids=[f"{p}_{s}" for p, s, _ in EXPECTED_CLIPS],
)
def test_clip_png_exists_hd_and_non_blank(prefix: str, scene_name: str, png_path: Path):
    assert png_path.is_file(), f"Missing rendered clip: {png_path}"
    assert png_path.stat().st_size > 20_000, f"Clip too small / likely blank: {png_path}"
    with Image.open(png_path) as img:
        assert img.size == (1280, 720), f"{png_path.name} expected 1280x720, got {img.size}"
        rgb = img.convert("RGB")
        stat = ImageStat.Stat(rgb)
        mean_luma = sum(stat.mean) / 3.0
        mean_std = sum(stat.stddev) / 3.0
        assert mean_luma > 5.0, f"{png_path.name} appears all-black (luma={mean_luma:.2f})"
        assert mean_std > 5.0, f"{png_path.name} appears flat/blank (stddev={mean_std:.2f})"


def test_script_round36_evergreen_and_retention_pacing_clean():
    text = SCRIPT_ROUND36.read_text(encoding="utf-8")
    forbidden_2027 = re.compile(
        r"(?:في|بسنة|سنة|شباط|آذار|بآذار|حتى|لحد)\s*2027"
    )
    matches = forbidden_2027.findall(text)
    assert not matches, f"Found future-dated 2027 phrases in script-round36.txt: {matches}"

    video_dir_str = str(VIDEO_DIR)
    if video_dir_str not in sys.path:
        sys.path.insert(0, video_dir_str)
    from pipeline import qc_local

    report = qc_local.check_retention_pacing()
    assert report["ok"] is True, f"Retention pacing QC failed: {report['violations']}"
    assert len(report["violations"]) == 0


def test_no_forbidden_google_spelling_in_owned_files():
    targets = [CHAPTERS_DIR / fname for _, fname in OWNED_CHAPTERS] + [SCRIPT_ROUND36]
    for path in targets:
        text = path.read_text(encoding="utf-8")
        assert "غوغل" not in text, f"Forbidden 'غوغل' found in {path.name}; use 'كوكل'"


@pytest.mark.parametrize(
    ("prefix", "filename"),
    OWNED_CHAPTERS,
    ids=[f"{p}_{f}" for p, f in OWNED_CHAPTERS],
)
def test_minimized_box_helpers_in_owned_chapters(prefix: str, filename: str):
    path = CHAPTERS_DIR / filename
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    forbidden_calls = {"label_plate", "plaque", "info_card", "_notification_card"}
    found: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            fn = node.func
            name = fn.id if isinstance(fn, ast.Name) else (
                fn.attr if isinstance(fn, ast.Attribute) else ""
            )
            if name in forbidden_calls:
                found.append((node.lineno, name))
    assert not found, f"Found unnecessary box helper calls in {filename}: {found}"
