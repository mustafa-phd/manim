"""Wave 8G comprehensive regression suite for Chapters 01-07.

Verifies:
1. 3D complex hero adoption:
   - S52Number950vs590 (shots07_boycott.py): true 3D comparison bars/towers + bundled SVG icons
   - S26MarketReality (shots04_money.py): realistic 3D hardware smartphone (CH02_PLATES.phone_obj)
   - S37Timeline (shots06_origin.py): 3D plaques inside true 80% SMPTE safe bounds (-5.69, 5.69, -3.2, 3.2)
2. Clean 2D simple indicators & zero always_redraw PIL rebuilds in shots01_opening.py.
3. WCAG 2.2 AA alert/danger contrast in S23AppTaxLaw (C.DANGER / C.DANGER_LIGHT + ensure_contrast).
4. Zero banned FadeOut on Arabic text across shots01..07.
5. Active camera_focus_push, CAMERA_FOCUS_PUSHES, and cue_sound SFX cues in all 7 anim01..07 drivers.
6. Zero unused imports, zero duplicated plate wrapper aliases, zero dead top-level helpers, and
   true 80% SMPTE bounds.

Run via: pytest -v tests/test_wave8g_chapters_01_07.py
"""
from __future__ import annotations

import ast
import importlib
import sys
from pathlib import Path

import pytest
from manim import Cylinder, Prism, Sphere, Surface, Torus

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline import theme
from components.sync import SMPTE_SAFE_BOUNDS, SyncedChapterScene

CH01_07_SHOT_FILES = (
    "videos/iraq-digital-govt/chapters/shots01_opening.py",
    "videos/iraq-digital-govt/chapters/shots02_promises.py",
    "videos/iraq-digital-govt/chapters/shots03_cloud.py",
    "videos/iraq-digital-govt/chapters/shots04_money.py",
    "videos/iraq-digital-govt/chapters/shots05_budget.py",
    "videos/iraq-digital-govt/chapters/shots06_origin.py",
    "videos/iraq-digital-govt/chapters/shots07_boycott.py",
)

CH01_07_ANIM_SPECS = (
    ("anim01_opening", "Chapter01", "ch01"),
    ("anim02_promises", "Chapter02", "ch02"),
    ("anim03_cloud", "Chapter03", "ch03"),
    ("anim04_money", "Chapter04", "ch04"),
    ("anim05_budget", "Chapter05", "ch05"),
    ("anim06_origin", "Chapter06", "ch06"),
    ("anim07_boycott", "Chapter07", "ch07"),
)

# Intentional module-level re-exports verified by tests/test_video_pipeline.py
INTENTIONAL_EXPORTS = {
    "videos/iraq-digital-govt/chapters/shots02_promises.py": {"W", "H", "qmark"},
    "videos/iraq-digital-govt/chapters/shots05_budget.py": {"W", "H", "pct_mark", "qmark"},
}

THREE_D_PRIMITIVES = (Prism, Surface, Sphere, Cylinder, Torus)


def _parse(filename: str) -> ast.Module:
    path = REPO_ROOT / filename
    return ast.parse(path.read_text(encoding="utf-8"), filename=filename)


def _walk_mobjects(root):
    out = [root]
    for sub in getattr(root, "submobjects", []):
        out.extend(_walk_mobjects(sub))
    return out


# ---------------------------------------------------------------------------
# 1. 3D Complex Hero Adoption (S52Number950vs590, S26MarketReality, S37Timeline)
# ---------------------------------------------------------------------------

def test_s52_number_950_vs_590_upgraded_to_3d_bars_and_bundled_svg_icons():
    tree = _parse("videos/iraq-digital-govt/chapters/shots07_boycott.py")
    s52_cls = next(
        n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "S52Number950vs590"
    )
    called = set()
    for node in ast.walk(s52_cls):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                called.add(node.func.id)
            elif isinstance(node.func, ast.Attribute):
                called.add(node.func.attr)

    assert "bar_chart_3d" in called, "S52Number950vs590 must use bar_chart_3d for 3D comparison towers"
    assert "load_icon" in called, "S52Number950vs590 must use bundled SVG icons via load_icon"
    assert "institutional_plaque_3d" in called, "S52Number950vs590 must use institutional_plaque_3d"

    from chapters import shots07_boycott
    sc = shots07_boycott.S52Number950vs590()
    sc.construct()
    all_mobs = []
    for top in sc.mobjects:
        all_mobs.extend(_walk_mobjects(top))
    prisms = [m for m in all_mobs if isinstance(m, THREE_D_PRIMITIVES)]
    assert len(prisms) >= 5, f"Expected genuine 3D Prism primitives in S52Number950vs590, got {len(prisms)}"


def test_s26_market_reality_uses_realistic_3d_hardware_smartphone_and_relational_layout():
    tree = _parse("videos/iraq-digital-govt/chapters/shots04_money.py")
    s26_cls = next(
        n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "S26MarketReality"
    )
    called = set()
    for node in ast.walk(s26_cls):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                called.add(node.func.id)
            elif isinstance(node.func, ast.Attribute):
                called.add(node.func.attr)

    assert "phone_obj" in called, "S26MarketReality must use ChapterPlateEngine.phone_obj realistic 3D smartphone"
    assert "phone_black" not in called, "S26MarketReality must not use legacy phone_black"
    assert "next_to" in called, "S26MarketReality must use relational next_to layout"
    assert "ensure_contrast" in called, "S26MarketReality must route foreground colors through ensure_contrast"

    from chapters import shots04_money
    sc = shots04_money.S26MarketReality()
    sc.construct()
    assert len(sc.mobjects) >= 5


def test_s37_timeline_fits_true_80_percent_smpte_safe_bounds():
    assert SMPTE_SAFE_BOUNDS == (-5.69, 5.69, -3.2, 3.2)

    from chapters import shots06_origin

    class _Harness(SyncedChapterScene):
        animate_mode = False

        def construct(self):
            shots06_origin.S37Timeline.construct(self)

    sc = _Harness()
    sc.construct()
    assert sc.lint_frame(strict=True) == []


# ---------------------------------------------------------------------------
# 2. Ch01 Opening Gauge Performance: Zero always_redraw PIL Rebuilds (Clean 2D)
# ---------------------------------------------------------------------------

def test_shots01_opening_eliminates_always_redraw_and_uses_lightweight_2d_gauge_updater():
    tree = _parse("videos/iraq-digital-govt/chapters/shots01_opening.py")
    redraw_calls = [
        n.lineno
        for n in ast.walk(tree)
        if isinstance(n, ast.Call)
        and isinstance(n.func, ast.Name)
        and n.func.id == "always_redraw"
    ]
    assert redraw_calls == [], f"shots01_opening.py still calls always_redraw at lines {redraw_calls}"

    s05_cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "S05Gtmi")
    s05_calls = {
        (n.func.id if isinstance(n.func, ast.Name) else n.func.attr)
        for n in ast.walk(s05_cls)
        if isinstance(n, ast.Call) and isinstance(n.func, (ast.Name, ast.Attribute))
    }
    assert "make_gauge_dynamic" in s05_calls, "S05Gtmi must use lightweight 2D make_gauge_dynamic updater"
    assert "ValueTracker" in s05_calls, "S05Gtmi must drive the 2D gauge via ValueTracker"


# ---------------------------------------------------------------------------
# 3. S23AppTaxLaw WCAG 2.2 AA Alert/Danger Contrast
# ---------------------------------------------------------------------------

def test_s23_app_tax_law_wcag_danger_contrast():
    tree = _parse("videos/iraq-digital-govt/chapters/shots04_money.py")
    s23_cls = next(
        n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "S23AppTaxLaw"
    )
    attrs = {
        n.attr for n in ast.walk(s23_cls) if isinstance(n, ast.Attribute)
    }
    calls = {
        (n.func.id if isinstance(n.func, ast.Name) else n.func.attr)
        for n in ast.walk(s23_cls)
        if isinstance(n, ast.Call) and isinstance(n.func, (ast.Name, ast.Attribute))
    }
    assert "DANGER" in attrs and "DANGER_LIGHT" in attrs, (
        "S23AppTaxLaw must use WCAG-compliant C.DANGER and C.DANGER_LIGHT tokens"
    )
    assert "ensure_contrast" in calls, "S23AppTaxLaw must verify contrast via ensure_contrast"
    assert theme.contrast_ratio(theme.C.DANGER, theme.C.CREAM) >= 4.5
    assert theme.contrast_ratio(theme.C.DANGER_LIGHT, theme.C.SURFACE_DEEP) >= 4.5

    from chapters import shots04_money
    sc = shots04_money.S23AppTaxLaw()
    sc.construct()
    assert len(sc.mobjects) >= 5


# ---------------------------------------------------------------------------
# 4. Zero Banned FadeOut on Arabic Text Across Chapters 01-07
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("filename", CH01_07_SHOT_FILES)
def test_zero_banned_fadeout_across_chapters_01_07(filename):
    tree = _parse(filename)
    fadeouts = [
        n.lineno
        for n in ast.walk(tree)
        if isinstance(n, ast.Call)
        and (
            (isinstance(n.func, ast.Name) and n.func.id == "FadeOut")
            or (isinstance(n.func, ast.Attribute) and n.func.attr == "FadeOut")
        )
    ]
    assert fadeouts == [], f"Banned FadeOut call(s) found in {filename} at lines {fadeouts}"


# ---------------------------------------------------------------------------
# 5. Active Camera Focus Pushes & SFX Cues Across All 7 anim01..07 Drivers
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("mod_name,cls_name,ch_id", CH01_07_ANIM_SPECS)
def test_anim01_07_wire_camera_focus_push_and_sfx_cues(mod_name, cls_name, ch_id):
    tree = _parse(f"videos/iraq-digital-govt/chapters/{mod_name}.py")
    cam_calls = [
        n.lineno
        for n in ast.walk(tree)
        if isinstance(n, ast.Call)
        and isinstance(n.func, ast.Attribute)
        and n.func.attr == "camera_focus_push"
    ]
    sfx_calls = [
        n.lineno
        for n in ast.walk(tree)
        if isinstance(n, ast.Call)
        and isinstance(n.func, ast.Attribute)
        and n.func.attr == "cue_sound"
    ]
    assert cam_calls, f"{mod_name}.py missing camera_focus_push() call"
    assert len(sfx_calls) >= 4, f"{mod_name}.py should schedule >= 4 cue_sound() SFX beats"

    mod = importlib.import_module(mod_name if "." in mod_name else f"chapters.{mod_name}")
    cls = getattr(mod, cls_name)
    assert cls.chapter_id == ch_id
    assert isinstance(cls.CAMERA_FOCUS_PUSHES, dict) and len(cls.CAMERA_FOCUS_PUSHES) >= 3


def test_upgraded_3d_heroes_registered_in_camera_focus_pushes():
    from chapters import anim05_budget
    from chapters import anim06_origin
    from chapters import anim07_boycott

    assert "S26MarketReality" in anim05_budget.Chapter05.CAMERA_FOCUS_PUSHES
    assert "S37Timeline" in anim06_origin.Chapter06.CAMERA_FOCUS_PUSHES
    assert "S52Number950vs590" in anim07_boycott.Chapter07.CAMERA_FOCUS_PUSHES


# ---------------------------------------------------------------------------
# 6. Code Health: Zero Unused Imports, Zero Plate Wrapper Aliases, Zero Dead Helpers
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("filename", CH01_07_SHOT_FILES)
def test_zero_unused_imports_dead_helpers_and_plate_wrapper_aliases(filename):
    tree = _parse(filename)
    keep = INTENTIONAL_EXPORTS.get(filename, set())

    imported = {}
    for node in tree.body:
        if isinstance(node, ast.Import):
            for a in node.names:
                imported[a.asname or a.name.split(".")[0]] = node.lineno
        elif isinstance(node, ast.ImportFrom):
            for a in node.names:
                imported[a.asname or a.name] = node.lineno

    used = {
        n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)
    }
    unused_imports = {k: v for k, v in imported.items() if k not in used and k not in keep}
    assert unused_imports == {}, f"Unused imports in {filename}: {unused_imports}"

    # Zero duplicated per-chapter CHxx_PLATES.* alias bindings or plate_crop wrappers
    plate_aliases = []
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Attribute):
            if isinstance(node.value.value, ast.Name) and node.value.value.id.endswith("_PLATES"):
                plate_aliases.append((node.lineno, ast.unparse(node)))
        elif isinstance(node, ast.FunctionDef) and node.name == "plate_crop":
            plate_aliases.append((node.lineno, "def plate_crop(...)"))
    assert plate_aliases == [], f"Duplicated plate wrapper aliases in {filename}: {plate_aliases}"

    # Zero dead/unreferenced top-level helper functions
    dead_funcs = [
        (node.lineno, node.name)
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name not in used
    ]
    assert dead_funcs == [], f"Dead/unreferenced top-level functions in {filename}: {dead_funcs}"
