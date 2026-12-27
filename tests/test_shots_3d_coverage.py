"""Automated Wave 4C verification suite:
- Full 14/14 chapter coverage of true-3D components from `components/three_d.py`
  (AST-verified imports + genuine calls inside Scene classes, not dead imports)
- Zero legacy `10.6` headline/layout width caps across all 14 `shots*.py` modules
- Zero hardcoded hex literals and zero `shift_glyph_subpath` across `shots01`..`shots13`
- Zero cross-imports between `shots*.py` modules
- Runtime `construct()` verification that upgraded 3D scenes emit genuine 3D primitives

Run via: pytest -v tests/test_shots_3d_coverage.py
"""
import ast
import importlib
import re
import sys
from pathlib import Path

import pytest
from manim import Cylinder, Prism, Sphere, Surface, Torus

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

EXPECTED_SHOT_MODULES = [
    "videos/iraq-digital-govt/chapters/shots01_opening.py",
    "videos/iraq-digital-govt/chapters/shots02_promises.py",
    "videos/iraq-digital-govt/chapters/shots03_cloud.py",
    "videos/iraq-digital-govt/chapters/shots04_money.py",
    "videos/iraq-digital-govt/chapters/shots05_budget.py",
    "videos/iraq-digital-govt/chapters/shots06_origin.py",
    "videos/iraq-digital-govt/chapters/shots07_boycott.py",
    "videos/iraq-digital-govt/chapters/shots08_structure.py",
    "videos/iraq-digital-govt/chapters/shots09_science.py",
    "videos/iraq-digital-govt/chapters/shots10_obstacles.py",
    "videos/iraq-digital-govt/chapters/shots11_data.py",
    "videos/iraq-digital-govt/chapters/shots12_supporters.py",
    "videos/iraq-digital-govt/chapters/shots13_gtmi.py",
    "videos/iraq-digital-govt/chapters/shots14_tests.py",
]

THREE_D_BUILDERS = frozenset({
    "bar_chart_3d",
    "column_chart_3d",
    "radial_gauge_3d",
    "arc_gauge_3d",
    "orbital_network_3d",
    "institutional_plaque_3d",
    "building_tower_3d",
})

ALLOWED_3D_IMPORT_SOURCES = frozenset({
    "common",
    "pipeline.common",
    "components",
    "components.three_d",
})

HEX_COLOR_RE = re.compile(r"^#(?:[0-9A-Fa-f]{3}|[0-9A-Fa-f]{6})$")
THREE_D_MOBJECT_TYPES = (Prism, Surface, Sphere, Cylinder, Torus)


def _parse_module(filename: str) -> ast.Module:
    path = REPO_ROOT / filename
    assert path.exists(), f"Missing shot module: {filename}"
    return ast.parse(path.read_text(encoding="utf-8"), filename=filename)


def _walk_mobjects(root):
    out = [root]
    for sub in getattr(root, "submobjects", []):
        out.extend(_walk_mobjects(sub))
    return out


# ---------------------------------------------------------------------------
# 1. All 14/14 shots*.py import AND genuinely call 3D builders (AST-verified)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("filename", EXPECTED_SHOT_MODULES)
def test_shot_module_imports_and_invokes_three_d_components(filename):
    tree = _parse_module(filename)

    imported_3d: set[str] = set()
    imported_aliases: dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module in ALLOWED_3D_IMPORT_SOURCES:
            for alias in node.names:
                if alias.name in THREE_D_BUILDERS:
                    local_name = alias.asname or alias.name
                    imported_3d.add(alias.name)
                    imported_aliases[local_name] = alias.name

    assert imported_3d, (
        f"{filename} does not import any 3D builder from components/three_d.py "
        f"(via {sorted(ALLOWED_3D_IMPORT_SOURCES)})"
    )

    called_in_scenes: set[str] = set()
    for node in tree.body:
        if not isinstance(node, ast.ClassDef):
            continue
        for sub in ast.walk(node):
            if not isinstance(sub, ast.Call):
                continue
            if isinstance(sub.func, ast.Name) and sub.func.id in imported_aliases:
                called_in_scenes.add(imported_aliases[sub.func.id])
            elif isinstance(sub.func, ast.Attribute) and sub.func.attr in THREE_D_BUILDERS:
                called_in_scenes.add(sub.func.attr)

    assert called_in_scenes, (
        f"{filename} imports {sorted(imported_3d)} but never invokes any 3D builder "
        "inside a Scene class (dead import)"
    )


# ---------------------------------------------------------------------------
# 2. Zero legacy 10.6 headline/layout width caps across all 14 shots*.py
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("filename", EXPECTED_SHOT_MODULES)
def test_zero_legacy_10_6_caps_across_all_shots(filename):
    tree = _parse_module(filename)
    offenders = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            if abs(float(node.value) - 10.6) < 1e-9:
                offenders.append(getattr(node, "lineno", "?"))
    assert offenders == [], (
        f"{filename} still contains legacy 10.6 numeric cap(s) at line(s): {offenders} "
        "(must use canonical SMPTE 10.4 / HEADLINE_MAX_WIDTH)"
    )


# ---------------------------------------------------------------------------
# 3. Zero hardcoded hex color literals & zero shift_glyph_subpath (shots01..13)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("filename", EXPECTED_SHOT_MODULES[:13])
def test_zero_hardcoded_hex_and_zero_shift_glyph_subpath(filename):
    src = (REPO_ROOT / filename).read_text(encoding="utf-8")
    assert "shift_glyph_subpath" not in src, (
        f"Forbidden legacy shift_glyph_subpath found in {filename}"
    )

    tree = ast.parse(src, filename=filename)
    hex_offenders = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if HEX_COLOR_RE.match(node.value.strip()):
                hex_offenders.append((getattr(node, "lineno", "?"), node.value))
    assert hex_offenders == [], (
        f"{filename} contains hardcoded hex color literal(s): {hex_offenders} "
        "(use theme.C semantic tokens only)"
    )


# ---------------------------------------------------------------------------
# 4. Zero cross-imports between shots*.py modules
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("filename", EXPECTED_SHOT_MODULES)
def test_zero_cross_imports_between_shot_modules(filename):
    tree = _parse_module(filename)
    cross = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith("shots"):
                    cross.append(alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module:
            if node.module.startswith("shots"):
                cross.append(node.module)
    assert cross == [], f"{filename} cross-imports shot module(s): {cross}"


# ---------------------------------------------------------------------------
# 5. Runtime verification: upgraded 3D scenes emit genuine 3D Manim primitives
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "module_name,scene_name",
    [
        ("shots02_promises", "S11Counting"),
        ("shots02_promises", "S13SameName"),
        ("shots03_cloud", "S19CloudExists"),
        ("shots04_money", "S21TradeJump"),
        ("shots06_origin", "S37Timeline"),
        ("shots07_boycott", "S53CArticle19Retain80"),
        ("shots09_science", "S68Merged2015"),
        ("shots09_science", "S70Law17"),
        ("shots10_obstacles", "S78ThreeObstacles"),
        ("shots12_supporters", "S93bAhmedKazem"),
    ],
)
def test_upgraded_scenes_construct_with_genuine_3d_primitives(module_name, scene_name):
    mod = importlib.import_module(module_name if "." in module_name else f"chapters.{module_name}")
    scene_cls = getattr(mod, scene_name)
    scene = scene_cls()
    scene.construct()

    all_mobs = []
    for mob in scene.mobjects:
        all_mobs.extend(_walk_mobjects(mob))

    three_d_mobs = [m for m in all_mobs if isinstance(m, THREE_D_MOBJECT_TYPES)]
    assert len(three_d_mobs) >= 2, (
        f"{module_name}.{scene_name} must construct genuine 3D Manim primitives "
        f"(found {len(three_d_mobs)})"
    )
