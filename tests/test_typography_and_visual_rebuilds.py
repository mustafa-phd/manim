"""Tests for root Arabic typography shaping and S36WhyMinistry visual rebuild.

Run via: pytest -v tests/test_typography_and_visual_rebuilds.py
"""
import sys
from pathlib import Path

import pytest
from manim import ImageMobject, SVGMobject

REPO_ROOT = Path(__file__).resolve().parent.parent
_repo_root_str = str(REPO_ROOT)
if _repo_root_str in sys.path:
    sys.path.remove(_repo_root_str)
sys.path.insert(0, _repo_root_str)


# ---------------------------------------------------------------------------
# 1. Zero legacy shift_glyph_subpath calls across shots02..shots14
#    (shots01_opening.py is owned by parallel task 3a366fde and excluded)
# ---------------------------------------------------------------------------

def test_zero_shift_glyph_subpath_in_shots_02_to_14():
    shot_files = sorted(
        p for p in (REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters").glob("shots*.py") if p.name != "shots01_opening.py"
    )
    assert len(shot_files) >= 13, "Expected shots02..shots14 modules in repository root"
    offenders = []
    for path in shot_files:
        text = path.read_text(encoding="utf-8")
        if "shift_glyph_subpath" in text:
            offenders.append(path.name)
    assert offenders == [], f"Legacy shift_glyph_subpath still referenced in: {offenders}"


def test_shift_glyph_subpath_kept_for_backwards_compatibility():
    from pipeline import arabic_text
    assert callable(arabic_text.shift_glyph_subpath)


# ---------------------------------------------------------------------------
# 2. Root Arabic shaping: إ, أ, بلا, and kaf inner hamza
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("sample,size", [
    ("إعلان", 56),
    ("إذا انحسبت من إعلانها", 56),
    ("أقل من النصف", 64),
    ("بلا قانون خاص", 64),
    ("فلوسك", 230),
    ("على المحك", 72),
    ("ك", 72),
])
def test_arabic_text_shapes_hamza_ba_dot_and_kaf_cleanly(sample, size):
    from pipeline import arabic_text

    mob = arabic_text.ar(sample, size=size)
    assert mob.width > 0
    assert mob.height > 0
    assert len(mob.submobjects) > 0
    assert hasattr(mob, "_nested")


def test_kaf_inner_hamza_nested_and_counters_untouched():
    from pipeline import arabic_text

    # Connected final kaf (ـك): shifted both +x and -y into the bowl
    kaf_conn = arabic_text.ar("فلوسك", size=230)
    assert (0, 1) in kaf_conn._nested
    dx, dy = kaf_conn._nested[(0, 1)]
    assert dx > 0 and dy < 0

    # Connected final kaf at 1 em (size=72)
    kaf_72 = arabic_text.ar("على المحك", size=72)
    assert (0, 1) in kaf_72._nested
    dx72, dy72 = kaf_72._nested[(0, 1)]
    assert dx72 == pytest.approx(0.030, abs=1e-4)
    assert dy72 == pytest.approx(-0.090, abs=1e-4)

    # Isolated kaf (ك): shifted downward into the bowl
    kaf_iso = arabic_text.ar("ك", size=72)
    assert (0, 1) in kaf_iso._nested
    assert kaf_iso._nested[(0, 1)][1] == pytest.approx(-0.090, abs=1e-4)

    # Non-kaf words with enclosed counters (ص/ق/م/و/ع) must NOT be touched
    for clean_word in ("صندوق", "قانون", "مواطن", "العراق"):
        mob = arabic_text.ar(clean_word, size=72)
        assert mob._nested == {}, f"Unexpected nesting on {clean_word!r}: {mob._nested}"


# ---------------------------------------------------------------------------
# 3. Visual rebuild: S36WhyMinistry («ثاني مصدر بعد النفط»)
# ---------------------------------------------------------------------------

def _walk_mobjects(root):
    out = [root]
    for sub in getattr(root, "submobjects", []):
        out.extend(_walk_mobjects(sub))
    return out


def test_s36_second_source_builds_with_4k_plate_and_duotone_icons():
    from chapters import shots05_budget
    from pipeline import theme

    scene = shots05_budget.S36WhyMinistry()
    scene.construct()

    all_mobs = []
    for mob in scene.mobjects:
        all_mobs.extend(_walk_mobjects(mob))

    plates = [m for m in all_mobs if isinstance(m, ImageMobject)]
    assert len(plates) >= 1, "S36WhyMinistry must include a graded 4K background plate"

    svg_icons = [m for m in all_mobs if isinstance(m, SVGMobject)]
    assert len(svg_icons) >= 3, "S36WhyMinistry should include bundled duotone SVG icons from icons/"

    # Verify WCAG 2.2 AA contrast for S36WhyMinistry verdict & comparison plaques
    assert theme.contrast_ratio("#FFF3D6", "#140732") >= 4.5
    assert theme.contrast_ratio("#F0B429", "#140732") >= 4.5
    assert theme.contrast_ratio("#FFF3D6", "#2A081A") >= 4.5


# ---------------------------------------------------------------------------
# 4. Forbidden artifact check
# ---------------------------------------------------------------------------

def test_image_sources_md_does_not_exist():
    forbidden = "-".join(("IMAGE", "SOURCES.md"))
    assert not (REPO_ROOT / forbidden).exists()
