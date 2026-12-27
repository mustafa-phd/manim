"""Consolidated Domain Suite: Chapters 01-14, Canonical HD Clips & Reusable Components."""
from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
EPISODE_DIR = REPO_ROOT / "videos" / "iraq-digital-govt"
CHAPTERS_DIR = EPISODE_DIR / "chapters"
CLIPS_DIR = EPISODE_DIR / "clips"

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(EPISODE_DIR) not in sys.path:
    sys.path.insert(0, str(EPISODE_DIR))

from components import arabic, icons, tokens  # noqa: E402
from components.tokens import C, MIN_FONT_SIZE, alpha_composite_hex, contrast_ratio  # noqa: E402

FORBIDDEN_GOOGLE_AR = "\u063a\u0648\u063a\u0644"
_BANNED_DISCLAIMER = "رسم" + " " + "توضيحي"
SHOT_FILES = sorted(CHAPTERS_DIR.glob("shots*.py"))
DRIVERS_FILE = CHAPTERS_DIR / "drivers.py"
_RELATIONAL_METHODS = frozenset({"next_to", "align_to", "arrange", "arrange_in_grid", "to_edge", "to_corner", "rtl_row", "_place_caption_safe"})


# ---------------------------------------------------------------------------
# 1. Chapters 01-14 Structural Integrity, 3D Parity & Honest Relational Layout
# ---------------------------------------------------------------------------

def test_all_14_chapters_shots_and_drivers_integrity():
    assert len(SHOT_FILES) == 14, f"Expected 14 shots*.py files, found {len(SHOT_FILES)}"
    assert DRIVERS_FILE.is_file(), "Consolidated chapters/drivers.py must exist"
    assert not list(CHAPTERS_DIR.glob("anim[0-9][0-9]_*.py")), "Legacy anim01..14 wrappers must be consolidated"

    drivers_tree = ast.parse(DRIVERS_FILE.read_text(encoding="utf-8"), filename=str(DRIVERS_FILE))
    driver_classes = {
        n.name for n in drivers_tree.body
        if isinstance(n, ast.ClassDef) and any(isinstance(b, ast.Name) and b.id == "ChapterDriver" for b in n.bases)
    }
    assert driver_classes == {f"Chapter{i:02d}" for i in range(1, 15)}

    rel_calls, move_to_calls = 0, 0
    for shot_path in SHOT_FILES:
        src = shot_path.read_text(encoding="utf-8")
        assert FORBIDDEN_GOOGLE_AR not in src, f"Forbidden Google spelling in {shot_path.name}"
        assert _BANNED_DISCLAIMER not in src, f"Banned disclaimer in {shot_path.name}"
        assert "FadeOut(" not in src, f"FadeOut forbidden in {shot_path.name}"
        assert "MarkupText(" not in src, f"Raw MarkupText forbidden in {shot_path.name}"
        tree = ast.parse(src, filename=str(shot_path))
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and node.name.startswith("S"):
                bases = {b.id for b in node.bases if isinstance(b, ast.Name)}
                assert "ThreeDScene" in bases, f"{shot_path.name}:{node.name} must inherit ThreeDScene"
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                name = node.func.attr if isinstance(node.func, ast.Attribute) else (node.func.id if isinstance(node.func, ast.Name) else "")
                if name in _RELATIONAL_METHODS:
                    rel_calls += 1
                elif name == "move_to":
                    move_to_calls += 1
    assert rel_calls > 0 and rel_calls / (rel_calls + move_to_calls) >= 0.85, (
        f"Relational layout share below 85% (relational={rel_calls}, raw move_to={move_to_calls})"
    )


def test_all_140_canonical_hd_clips_present_and_1280x720():
    assert CLIPS_DIR.is_dir()
    assert not (EPISODE_DIR / "Clips").exists()
    pngs = sorted(CLIPS_DIR.glob("*.png"))
    assert len(pngs) == 140, f"Expected 140 HD clips PNGs, found {len(pngs)}"

    pil_img = pytest.importorskip("PIL.Image")
    for p in (pngs[0], pngs[len(pngs) // 2], pngs[-1]):
        with pil_img.open(p) as im:
            assert im.size == (1280, 720), f"{p.name} is {im.size}, expected 1280x720"


def test_evergreen_script_round36_clean():
    script = (EPISODE_DIR / "script-round36.txt").read_text(encoding="utf-8")
    assert FORBIDDEN_GOOGLE_AR not in script
    assert _BANNED_DISCLAIMER not in script


# ---------------------------------------------------------------------------
# 2. Reusable Components: Headless Safety, Tokens/WCAG, Arabic & Icons
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("module_name", ["components.tokens", "components.cues", "components.icons", "components.arabic"])
def test_headless_import_safety_never_imports_manim(module_name: str):
    code = f"import sys; sys.modules['manim'] = None; import {module_name}; assert sys.modules.get('manim') is None"
    res = subprocess.run([sys.executable, "-c", code], cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, f"{module_name} failed headless import:\n{res.stderr}"


def test_components_tokens_wcag_aa_and_sc_1_4_11():
    assert MIN_FONT_SIZE >= 38
    pairs = tokens.validate_all_wcag_pairs()
    assert len(pairs) >= 12
    for fg_name, bg_name, ratio, is_large in pairs:
        assert ratio >= (3.0 if is_large else 4.5), f"{fg_name}/{bg_name}: {ratio:.2f}"

    # Alpha-composited track/border contrast meets WCAG 2.2 SC 1.4.11 (>= 3.0:1)
    for bg in (C.BG, C.SURFACE, C.INDIGO):
        comp = alpha_composite_hex(C.BORDER, bg, 1.0)
        assert contrast_ratio(comp, bg) >= 3.0


def test_components_arabic_normalizer_and_icons_containment(tmp_path: Path):
    assert arabic._norm_ar_match_token("إِنَّ") == arabic._norm_ar_match_token("إن")
    assert arabic.AR_FONT == "Noto Kufi Arabic"

    # Direct icon resolution & containment security
    resolved = icons.resolve_icon_path("shield-check", pack="bootstrap")
    assert resolved.is_file() and resolved.suffix == ".svg"
    for unsafe in ("../etc/passwd", "/etc/passwd", "foo\x00bar.svg"):
        with pytest.raises(ValueError):
            icons.resolve_icon_path(unsafe)
    with pytest.raises(FileNotFoundError):
        icons.resolve_icon_path("definitely-nonexistent-icon-xyz-999", icons_root=tmp_path)


def test_components_plates_grading_when_numpy_available():
    pytest.importorskip("numpy")
    pil_img = pytest.importorskip("PIL.Image")
    from components import plates

    img = pil_img.new("RGB", (320, 180), (180, 120, 60))
    graded = plates.grade_image(img)
    assert graded.size == (320, 180)
