"""Tests for root Arabic typography shaping and visual rebuilds (S02NoLaw, S36WhyMinistry).

Run via: pytest -v tests/test_typography_and_visual_rebuilds.py
"""
import sys
from pathlib import Path

import pytest
from manim import ImageMobject, SVGMobject

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


# ---------------------------------------------------------------------------
# 1. Zero legacy shift_glyph_subpath calls across shots*.py
# ---------------------------------------------------------------------------

def test_zero_shift_glyph_subpath_in_shots():
    shot_files = sorted(REPO_ROOT.glob("shots*.py"))
    assert shot_files, "Expected shots*.py modules in repository root"
    offenders = []
    for path in shot_files:
        text = path.read_text(encoding="utf-8")
        if "shift_glyph_subpath" in text:
            offenders.append(path.name)
    assert offenders == [], f"Legacy shift_glyph_subpath still referenced in: {offenders}"


def test_shift_glyph_subpath_kept_for_backwards_compatibility():
    import arabic_text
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
    import arabic_text

    mob = arabic_text.ar(sample, size=size)
    assert mob.width > 0
    assert mob.height > 0
    assert len(mob.submobjects) > 0
    assert hasattr(mob, "_nested")


def test_kaf_inner_hamza_nested_and_counters_untouched():
    import arabic_text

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
# 3. Visual rebuilds: S02NoLaw & S36WhyMinistry
# ---------------------------------------------------------------------------

def _walk_mobjects(root):
    out = [root]
    for sub in getattr(root, "submobjects", []):
        out.extend(_walk_mobjects(sub))
    return out


def test_s02_no_law_builds_with_plate_and_duotone_icons():
    import shots01_opening
    import theme

    scene = shots01_opening.S02NoLaw()
    plate, head, chunks = scene.build()

    assert isinstance(plate, ImageMobject), "S02NoLaw must include a graded background plate"
    assert head is not None and head.width > 0
    assert len(chunks) >= 5

    all_mobs = []
    for chunk in chunks:
        all_mobs.extend(_walk_mobjects(chunk))
    svg_icons = [m for m in all_mobs if isinstance(m, SVGMobject)]
    assert len(svg_icons) >= 3, "S02NoLaw should use bundled duotone SVG icons from icons/"

    # Verify WCAG 2.2 AA contrast for the institutional card & alert pill
    assert theme.contrast_ratio("#FFF3D6", "#140732") >= 4.5
    assert theme.contrast_ratio("#F0B429", "#140732") >= 4.5
    assert theme.contrast_ratio("#FFF3D6", "#2A081A") >= 4.5


def test_s36_second_source_builds_with_4k_plate_and_duotone_icons():
    import shots05_budget

    scene = shots05_budget.S36WhyMinistry()
    scene.construct()

    all_mobs = []
    for mob in scene.mobjects:
        all_mobs.extend(_walk_mobjects(mob))

    plates = [m for m in all_mobs if isinstance(m, ImageMobject)]
    assert len(plates) >= 1, "S36WhyMinistry must include a graded 4K background plate"

    svg_icons = [m for m in all_mobs if isinstance(m, SVGMobject)]
    assert len(svg_icons) >= 3, "S36WhyMinistry should include bundled duotone SVG icons from icons/"


# ---------------------------------------------------------------------------
# 4. Forbidden artifact check
# ---------------------------------------------------------------------------

def test_image_sources_md_does_not_exist():
    assert not (REPO_ROOT / "IMAGE-SOURCES.md").exists()
