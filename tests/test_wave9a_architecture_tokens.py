"""Wave 9A regression suite: Core Architecture, Circular Imports, Design Tokens & Native Manim Idioms.

Verifies:
1. pyproject.toml has zero template/ shadowing on pythonpath and clean root test discovery.
2. Strict acyclic dependency graph (DAG): zero circular imports across components/, shorts/, and root modules.
3. Zero upward `components/ -> root` static imports (`theme`, `arabic_text`, `realmedia`, `common`, `audio_master`, `media_selector`).
4. PEP 562 lazy `components/__init__.py`: importing `components`, `components.tokens`, `components.icons`, or `components.cues`
   does NOT eagerly import `manim` or `numpy`.
5. Unified design tokens across `theme.py`, `videos/iraq-digital-govt/shorts/theme.py`, and `thumbnail_gen.py` with WCAG 2.2 AA compliance
   and ZERO raw hex color literals across `components/*.py` (except leaf `tokens.py`), `shorts/*.py`, and `thumbnail_gen.py`.
6. Canonical deduplicated helpers (`hex_to_rgb`, `rgb_luminance`, `alpha_composite_hex`, `contrast_ratio_rgb`,
   `resolve_kufi_font_path`, `load_kufi_pil_font`, `ChapterPlateEngine`, `make_radial_glow_image`).
7. Native Manim CE 0.22 idioms (`converge_arrow` returns native `Arrow`, zero division-scaling anti-patterns).
8. Zero deprecated `typing` ABCs (`UP035`) and owner standards (`Noto Kufi Arabic`, zero `غوغل`, zero banned disclaimers).
"""
from __future__ import annotations

import ast
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent

FORBIDDEN_UPWARD_MODULES = frozenset({
    "theme",
    "arabic_text",
    "realmedia",
    "common",
    "audio_master",
    "media_selector",
    "pipeline",
    "chapters",
})

HEX_LITERAL_RE = re.compile(r"^#(?:[0-9A-Fa-f]{3}|[0-9A-Fa-f]{6}|[0-9A-Fa-f]{8})$")


# ---------------------------------------------------------------------------
# 1. pyproject.toml: Zero Template Shadowing
# ---------------------------------------------------------------------------

def test_pyproject_no_template_shadowing():
    data = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    pytest_opts = data["tool"]["pytest"]["ini_options"]
    pythonpath = pytest_opts.get("pythonpath", [])
    testpaths = pytest_opts.get("testpaths", [])

    assert pythonpath == [".", "videos/iraq-digital-govt"], f"Unexpected pythonpath: {pythonpath}"
    assert not any(str(p).startswith("template") for p in pythonpath)
    assert testpaths[0] == "tests", f"Root tests must come first in testpaths: {testpaths}"


# ---------------------------------------------------------------------------
# 2. Strict DAG: Zero Upward Imports & Zero Circular Imports
# ---------------------------------------------------------------------------

def _iter_imported_modules(py_path: Path) -> set[str]:
    tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
    imports: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.add(alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.add(node.module)
    return imports


def test_components_zero_upward_root_imports():
    """No module inside components/ may statically import root-level modules."""
    violations: list[str] = []
    for path in sorted((REPO_ROOT / "components").glob("*.py")):
        for mod in _iter_imported_modules(path):
            top = mod.split(".")[0]
            if top in FORBIDDEN_UPWARD_MODULES:
                violations.append(f"{path.relative_to(REPO_ROOT)} imports {mod!r}")
    assert violations == [], "Upward components/ -> root imports found:\n" + "\n".join(violations)


def test_strict_acyclic_import_graph():
    """Static import graph across components/, pipeline/, and episode shorts/chapters must be a strict DAG."""
    module_files: dict[str, Path] = {}
    pkg_dirs = {
        "components": REPO_ROOT / "components",
        "pipeline": REPO_ROOT / "pipeline",
        "shorts": REPO_ROOT / "videos" / "iraq-digital-govt" / "shorts",
        "chapters": REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters",
    }
    for pkg, pkg_dir in pkg_dirs.items():
        for p in sorted(pkg_dir.glob("*.py")):
            if p.name == "__init__.py":
                continue
            module_files[f"{pkg}.{p.stem}"] = p

    graph: dict[str, set[str]] = {m: set() for m in module_files}
    for mod_name, path in module_files.items():
        for imp in _iter_imported_modules(path):
            if imp in graph and imp != mod_name:
                graph[mod_name].add(imp)

    # Tarjan / DFS cycle detection
    WHITE, GRAY, BLACK = 0, 1, 2
    color = {m: WHITE for m in graph}
    cycles: list[list[str]] = []

    def dfs(u: str, stack: list[str]) -> None:
        color[u] = GRAY
        stack.append(u)
        for v in sorted(graph[u]):
            if color[v] == GRAY:
                idx = stack.index(v)
                cycles.append(stack[idx:] + [v])
            elif color[v] == WHITE:
                dfs(v, stack)
        stack.pop()
        color[u] = BLACK

    for m in sorted(graph):
        if color[m] == WHITE:
            dfs(m, [])

    assert cycles == [], "Circular import cycles detected:\n" + "\n".join(
        " -> ".join(c) for c in cycles
    )


# ---------------------------------------------------------------------------
# 3. PEP 562 Lazy components/__init__.py (Zero Eager numpy/manim Import)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "import_stmt",
    [
        "import components",
        "import components.tokens",
        "import components.icons",
        "import components.cues",
        "import components.arabic",
        "from pipeline import theme",
    ],
)
def test_lazy_imports_do_not_load_manim_or_numpy(import_stmt: str):
    code = (
        f"import sys; sys.path.insert(0, {str(REPO_ROOT)!r}); "
        f"{import_stmt}; "
        "loaded = [m for m in ('manim', 'numpy') if m in sys.modules]; "
        "assert not loaded, f'Eagerly imported: {loaded}'"
    )
    res = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        check=False,
        timeout=20,
    )
    assert res.returncode == 0, f"{import_stmt} eagerly loaded heavy deps:\n{res.stderr}"


# ---------------------------------------------------------------------------
# 4. Unified Design Tokens & Zero Raw Hex Literals
# ---------------------------------------------------------------------------

def test_unified_design_tokens_and_wcag_aa():
    import shorts.theme as st
    from pipeline import theme
    from pipeline import thumbnail_gen as tg

    # Single source of truth across Video, Shorts & Thumbnails
    assert st.DARK_INDIGO == theme.C.BG == tg.DARK_INDIGO
    assert st.INDIGO == theme.C.INDIGO == tg.INDIGO
    assert st.GOLD == theme.C.GOLD == tg.GOLD
    assert st.GREEN == theme.C.GOOD == tg.GREEN
    assert st.BLUE == theme.C.ACCENT == tg.BLUE
    assert st.CREAM == theme.C.CREAM == tg.CREAM
    assert st.TEXT == theme.C.TEXT == tg.WHITE
    assert st.TEXT_MUTED == theme.C.TEXT_MUTED
    assert tg.CORAL == theme.C.CORAL

    # WCAG 2.2 AA validation passes across root and Shorts
    theme.validate_palette()
    theme.validate_all_wcag_pairs()
    shorts_report = st.validate_shorts_palette()
    assert isinstance(shorts_report, dict) and len(shorts_report) > 0
    assert all(ratio >= 3.0 for ratio in shorts_report.values())
    assert theme.contrast_ratio(st.RED_ACCENT, st.SURFACE_ELEVATED) >= 4.5


def test_zero_raw_hex_literals_in_components_shorts_and_thumbnail():
    """All UI colors in components/ (outside canonical leaf tokens.py), shorts/, and thumbnail_gen.py
    must flow through theme.C tokens with zero hardcoded #RGB/#RRGGBB hex string literals."""
    targets = [
        *[p for p in sorted((REPO_ROOT / "components").glob("*.py")) if p.name != "tokens.py"],
        *sorted((REPO_ROOT / "videos" / "iraq-digital-govt" / "shorts").glob("*.py")),
        REPO_ROOT / "pipeline" / "thumbnail_gen.py",
    ]
    found: list[str] = []
    for path in targets:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                if HEX_LITERAL_RE.match(node.value.strip()):
                    found.append(f"{path.relative_to(REPO_ROOT)}:{node.lineno}: {node.value!r}")
    assert found == [], "Raw hex color literals found outside components/tokens.py:\n" + "\n".join(found)


# ---------------------------------------------------------------------------
# 5. Deduplicated Canonical Helpers
# ---------------------------------------------------------------------------

def test_canonical_helpers_shared_not_duplicated():
    from pipeline import arabic_text
    import components.arabic as comp_arabic
    import components.plates as comp_plates
    import components.shot_helpers as shot_helpers
    from pipeline import realmedia
    import shorts.theme as st
    from pipeline import theme
    from pipeline import thumbnail_gen as tg

    # Color math identity
    assert st.hex_to_rgb is theme.hex_to_rgb
    assert st.rgb_to_hex is theme.rgb_to_hex
    assert st.rgb_luminance is theme.rgb_luminance
    assert st.alpha_composite_hex is theme.alpha_composite_hex
    assert tg.hex_to_rgb is theme.hex_to_rgb
    assert tg.rgb_luminance is theme.rgb_luminance
    assert tg.contrast_ratio_rgb is theme.contrast_ratio_rgb

    # Font resolver identity
    assert arabic_text.resolve_kufi_font_path is comp_arabic.resolve_kufi_font_path
    assert arabic_text.load_kufi_pil_font is comp_arabic.load_kufi_pil_font
    assert realmedia._resolve_kufi_font_path is comp_arabic.resolve_kufi_font_path
    assert realmedia._load_kufi_pil_font is comp_arabic.load_kufi_pil_font

    # ChapterPlateEngine unified via inheritance (zero duplication)
    assert issubclass(shot_helpers.ChapterPlateEngine, comp_plates.ChapterPlateEngine)
    assert hasattr(comp_plates, "make_radial_glow_image")


# ---------------------------------------------------------------------------
# 6. Native Manim CE 0.22 Idioms
# ---------------------------------------------------------------------------

def test_converge_arrow_uses_native_manim_arrow():
    from manim import Arrow, Rectangle
    from components.layout import converge_arrow
    from pipeline.theme import C

    plaque = Rectangle(width=2.0, height=1.0).move_to([4.0, 1.0, 0.0])
    frame = Rectangle(width=3.0, height=2.0).move_to([0.0, 0.0, 0.0])
    arr = converge_arrow(plaque, frame, C.GOLD, target_y=0.5)
    assert isinstance(arr, Arrow)


def test_zero_division_scaling_antipatterns_in_core_components():
    """Core components must use native .scale_to_fit_width() / .scale_to_fit_height()
    rather than manual `mob.scale(target / mob.width)` arithmetic."""
    div_scale_re = re.compile(r"\.scale\([^)]*/\s*[A-Za-z_][A-Za-z0-9_]*\.(?:width|height)\)")
    targets = [
        REPO_ROOT / "components" / "badges.py",
        REPO_ROOT / "components" / "cards.py",
        REPO_ROOT / "components" / "charts.py",
        REPO_ROOT / "components" / "three_d.py",
        REPO_ROOT / "components" / "shot_helpers.py",
    ]
    bad: list[str] = []
    for path in targets:
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if div_scale_re.search(line):
                bad.append(f"{path.relative_to(REPO_ROOT)}:{lineno}: {line.strip()}")
    assert bad == [], "Division-scaling anti-patterns found:\n" + "\n".join(bad)


# ---------------------------------------------------------------------------
# 7. Zero Deprecated typing ABCs & Owner Standards Compliance
# ---------------------------------------------------------------------------

def test_zero_deprecated_typing_abcs_in_wave9a_scope():
    deprecated = {
        "Callable", "Iterable", "Iterator", "Mapping", "MutableMapping",
        "MutableSequence", "MutableSet", "Sequence", "Set", "List", "Dict", "Tuple",
    }
    scoped = [
        REPO_ROOT / "pipeline" / "theme.py",
        REPO_ROOT / "pipeline" / "common.py",
        REPO_ROOT / "pipeline" / "realmedia.py",
        REPO_ROOT / "pipeline" / "arabic_text.py",
        REPO_ROOT / "build_video.py",
        REPO_ROOT / "pipeline" / "thumbnail_gen.py",
        *sorted((REPO_ROOT / "components").glob("*.py")),
        *sorted((REPO_ROOT / "videos" / "iraq-digital-govt" / "shorts").glob("*.py")),
    ]
    violations: list[str] = []
    for path in scoped:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module == "typing":
                for alias in node.names:
                    if alias.name in deprecated:
                        violations.append(f"{path.relative_to(REPO_ROOT)}:{node.lineno}: typing.{alias.name}")
    assert violations == [], "Deprecated typing ABCs found:\n" + "\n".join(violations)


def test_owner_standards_strict_kufi_and_terminology():
    from pipeline import theme

    assert theme.FONT == "Noto Kufi Arabic"
    assert theme.AR_FONT == "Noto Kufi Arabic"

    banned_google = "\u063a\u0648\u063a\u0644"  # غوغل
    banned_disclaimer = " ".join(("\u0631\u0633\u0645", "\u062a\u0648\u0636\u064a\u062d\u064a"))
    scoped = [
        REPO_ROOT / "pipeline" / "theme.py",
        REPO_ROOT / "pipeline" / "common.py",
        REPO_ROOT / "pipeline" / "realmedia.py",
        REPO_ROOT / "pipeline" / "arabic_text.py",
        REPO_ROOT / "pipeline" / "thumbnail_gen.py",
        *sorted((REPO_ROOT / "components").glob("*.py")),
        *sorted((REPO_ROOT / "videos" / "iraq-digital-govt" / "shorts").glob("*.py")),
    ]
    for path in scoped:
        text = path.read_text(encoding="utf-8")
        assert banned_google not in text, f"Forbidden spelling found in {path.name}"
        assert banned_disclaimer not in text, f"Banned disclaimer found in {path.name}"


# ---------------------------------------------------------------------------
# 8. Owner Visual Feedback: Real Photographic Plates & Maximum Icon Simplicity
# ---------------------------------------------------------------------------

def test_plates_always_load_real_photos_and_fallback_to_clean_dark_indigo(tmp_path):
    """Real local photos in assets/real/ must ALWAYS be loaded directly (never replaced
    by procedural yellow/indigo art); missing photos attempt media_selector real-photo
    resolution and fall back to a clean minimal dark indigo backdrop if unavailable."""
    import numpy as np
    from PIL import Image
    from components import plates

    real_root = tmp_path / "real"
    ch_dir = real_root / "ch02_04"
    ch_dir.mkdir(parents=True)

    # 1. Existing real photo is loaded directly without invoking resolver
    photo_path = ch_dir / "real_city.jpg"
    Image.new("RGB", (640, 360), (20, 140, 190)).save(photo_path, quality=95)

    resolver_calls: list[tuple[str, bool]] = []

    def _spy_resolver(rel: str, fetch_remote: bool = True):
        resolver_calls.append((rel, fetch_remote))
        # Simulate media_selector falling back to noisy yellow/indigo procedural plate
        dest = real_root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", (640, 360), (240, 210, 40)).save(dest)
        return {"source_type": "procedural_4k_plate", "ai_fallback": True}

    prev = plates._ASSET_RESOLVER
    plates.register_asset_resolver(_spy_resolver)
    try:
        eng = plates.ChapterPlateEngine("ch02_04", real_root=real_root)
        loaded = eng.open("real_city.jpg")
        assert resolver_calls == [], "Existing local real photo must never invoke resolver"
        arr = np.asarray(loaded)
        assert arr[:, :, 2].mean() > 150, "Real photo pixels must be preserved"

        # 2. Missing photo tries resolver with fetch_remote=True, rejects procedural yellow/indigo
        #    art, and falls back to clean minimal dark indigo backdrop (zero yellow noise).
        fallback_img = eng.open("missing_photo.jpg")
        assert resolver_calls == [("ch02_04/missing_photo.jpg", True)]
        fb_arr = np.asarray(fallback_img)
        assert fb_arr[:, :, 0].mean() < 30, "Clean dark indigo fallback must have zero yellow/red noise"
        assert fb_arr[:, :, 1].mean() < 15, "Clean dark indigo fallback must have zero green/yellow noise"
        assert fb_arr[:, :, 2].mean() < 55, "Clean dark indigo fallback must stay deep dark indigo"
        assert not (ch_dir / "missing_photo.jpg").exists(), "Procedural fallback file must not pollute assets/real"
    finally:
        plates.register_asset_resolver(prev)


def test_visual_simplicity_no_pyramid_tower_or_cluttered_icon_stacks():
    """Verify maximum visual simplicity:
    - building_tower_3d uses uniform non-tapering geometry (no stepped pyramid)
    - videos/iraq-digital-govt/shorts/cards.py load_multicolor_icon has clean circular frame + single icon (no floating dot)
    - components/icons.py exposes simple_icon()
    - videos/iraq-digital-govt/shorts/scene.py _build_studio_backdrop has zero yellow/gold procedural circles
    """
    from components import icons, three_d
    from shorts.cards import load_multicolor_icon

    # 1. building_tower_3d has uniform widths across all tiers (no pyramid taper)
    tower = three_d.building_tower_3d(
        label="أوراق ومراجعات",
        floors=4,
        width=1.65,
        depth=1.25,
        floor_height=0.36,
        icon_name="file-earmark-text-fill",
    )
    tier_widths = [tier.submobjects[0].width for tier in tower.tiers.submobjects]
    assert max(tier_widths) - min(tier_widths) < 1e-3, f"Pyramid taper detected: {tier_widths}"
    assert tower.podium.width <= tower.tiers.submobjects[0].submobjects[0].width * 1.08

    # 2. load_multicolor_icon has only outer frame + single icon (2 submobjects, no floating accent_dot)
    ic_badge = load_multicolor_icon("file-lines", pack="fa_pro/duotone")
    assert len(ic_badge.submobjects) == 2

    # 3. simple_icon returns a clean single icon from icons/
    simple = icons.simple_icon("file-lines")
    assert simple.width > 0 and simple.height > 0

    # 4. videos/iraq-digital-govt/shorts/scene.py _build_studio_backdrop has no procedural glow_gold/glow_top/glow_mid circles
    scene_src = (REPO_ROOT / "videos" / "iraq-digital-govt" / "shorts" / "scene.py").read_text(encoding="utf-8")
    assert "glow_gold" not in scene_src
    assert "glow_top" not in scene_src

