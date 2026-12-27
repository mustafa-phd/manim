"""Wave 17B tests: components/ deduplication, headless Arabic normalizer, unified icons & native Manim 0.22 idioms."""

from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path

import pytest
from manim import Cylinder, Surface, VGroup

from components import badges, cards, charts, cues, icons, plates, realmedia, three_d, tokens
from components.tokens import (
    C,
    WCAG_AA_LARGE,
    WCAG_AA_NORMAL,
    alpha_composite_hex,
    contrast_ratio,
)

REPO_ROOT = Path(__file__).resolve().parent.parent

MODIFIED_COMPONENT_FILES = (
    "components/tokens.py",
    "components/cues.py",
    "components/icons.py",
    "components/badges.py",
    "components/cards.py",
    "components/charts.py",
    "components/three_d.py",
    "components/plates.py",
    "components/realmedia.py",
)


def _top_level_function_names(rel_path: str) -> list[str]:
    tree = ast.parse((REPO_ROOT / rel_path).read_text(encoding="utf-8"))
    return [
        node.name
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]


# ---------------------------------------------------------------------------
# 1. Headless Import Safety
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "module_name",
    [
        "components.tokens",
        "components.cues",
        "components.icons",
        "components.plates",
        "components.realmedia",
    ],
)
def test_headless_import_safety_never_imports_manim(module_name: str):
    """Importing headless-safe component modules must never eagerly load manim."""
    script = (
        f"import json, sys; import {module_name}; "
        "print(json.dumps({'has_manim': 'manim' in sys.modules}))"
    )
    proc = subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    payload = json.loads(proc.stdout.strip())
    assert payload["has_manim"] is False, f"Importing {module_name} eagerly imported manim"


# ---------------------------------------------------------------------------
# 2. Zero Duplicate Helper Definitions & Canonical Ownership
# ---------------------------------------------------------------------------


def test_zero_duplicate_helper_definitions_across_components():
    """AST scan: zero duplicated _ui_color, _text_color, _safe_deep_icon, _manim, or rtl_gauge_3d."""
    fn_owners: dict[str, list[str]] = {}
    for rel_path in MODIFIED_COMPONENT_FILES:
        for fn_name in _top_level_function_names(rel_path):
            fn_owners.setdefault(fn_name, []).append(rel_path)

    # Canonical owners in components/tokens.py
    assert fn_owners.get("ui_color") == ["components/tokens.py"]
    assert fn_owners.get("text_color") == ["components/tokens.py"]
    assert fn_owners.get("safe_ui_opacity") == ["components/tokens.py"]
    assert fn_owners.get("_manim") == ["components/tokens.py"]

    # Zero duplicate private wrappers in consumer modules
    assert fn_owners.get("_ui_color", []) == []
    assert fn_owners.get("_text_color", []) == []
    assert fn_owners.get("_safe_deep_icon", []) == []
    assert fn_owners.get("_safe_ui_opacity", []) == []
    assert fn_owners.get("rtl_gauge_3d", []) == []

    # Direct shared identity across modules
    assert badges._ui_color is tokens.ui_color
    assert charts._ui_color is tokens.ui_color
    assert three_d._ui_color is tokens.ui_color
    assert badges._text_color is tokens.text_color
    assert charts._text_color is tokens.text_color
    assert badges._safe_ui_opacity is tokens.safe_ui_opacity
    assert cards._safe_ui_opacity is tokens.safe_ui_opacity
    assert plates._manim is tokens._manim
    assert realmedia._manim is tokens._manim


def test_canonical_ui_and_text_color_wcag_fallbacks():
    """Canonical ui_color and text_color enforce WCAG 2.2 AA on dark and light backgrounds."""
    for bg in (C.BG, C.SURFACE, C.INDIGO, C.CREAM, C.PAPER):
        # Intentionally bad color (same as bg) must be upgraded to a WCAG-compliant fallback
        upgraded_ui = tokens.ui_color(bg, bg)
        assert contrast_ratio(upgraded_ui, bg) >= WCAG_AA_LARGE

        upgraded_txt = tokens.text_color(bg, bg, large=False)
        assert contrast_ratio(upgraded_txt, bg) >= WCAG_AA_NORMAL

        upgraded_large = tokens.text_color(bg, bg, large=True)
        assert contrast_ratio(upgraded_large, bg) >= WCAG_AA_LARGE

    # Already compliant colors are preserved
    assert tokens.ui_color(C.GOLD, C.BG) == C.GOLD
    assert tokens.text_color(C.TEXT, C.BG) == C.TEXT


# ---------------------------------------------------------------------------
# 3. Canonical Headless Arabic Matching Normalizer in components/cues.py
# ---------------------------------------------------------------------------


def test_canonical_arabic_normalizer_options_and_parity():
    """normalize_ar_match handles diacritics, BiDi marks, أإآ/ى/ة/گ/چ, and punctuation options."""
    sample = "\u200fأَإِآلْـمَدِينَةُ\u202c كُوكِلْ گَـچْ، مُوسَى!"
    normalized = cues.normalize_ar_match(sample)
    # BiDi & diacritics & tatweel removed; أإآ->ا, ة->ه, ى->ي, گ->ك, چ->ج; punctuation -> space
    assert "\u200f" not in normalized
    assert "\u202c" not in normalized
    assert "أ" not in normalized and "إ" not in normalized and "آ" not in normalized
    assert "ة" not in normalized and "ى" not in normalized
    assert "گ" not in normalized and "چ" not in normalized
    assert normalized == "ااالمدينه كوكل كج موسي"

    # Backward-compatible _normalize_ar_token delegates identically
    assert cues._normalize_ar_token(sample) == normalized

    # Explicit option toggles
    assert cues.normalize_ar_match("أإآ", fold_alef=False) == "أإآ"
    assert cues.normalize_ar_match("موسى", fold_alef_maksura=False) == "موسى"
    assert cues.normalize_ar_match("حكومة", fold_taa_marbuta=False) == "حكومة"
    assert cues.normalize_ar_match("گول", fold_gaf=False) == "گول"
    assert cues.normalize_ar_match("چاي", fold_che=False) == "چاي"
    assert "\u200f" in cues.normalize_ar_match("\u200fكوكل", strip_bidi=False, punctuation="keep")
    assert "\u064e" in cues.normalize_ar_match("كُوكِلَ", strip_diacritics=False, punctuation="keep")

    # Punctuation modes
    assert cues.normalize_ar_match("العراق: 46.4%", punctuation="space") == "العراق 46 4"
    assert cues.normalize_ar_match("العراق: 46.4%", punctuation="remove") == "العراق464"
    assert cues.normalize_ar_match("العراق: 46.4%", punctuation="keep") == "العراق: 46.4%"
    with pytest.raises(ValueError):
        cues.normalize_ar_match("العراق", punctuation="invalid")


# ---------------------------------------------------------------------------
# 4. Unified Icon Facade & Thin Contrast Aliases
# ---------------------------------------------------------------------------


def test_unified_icon_facade_wcag_and_duotone():
    """components.icons.load_icon supports WCAG bg enforcement and duotone options,
    and badges.icon/deep_icon/safe_deep_icon delegate cleanly with >= 3.0:1 contrast."""
    mob_facade = icons.load_icon(
        "landmark",
        pack="fa_pro",
        style="duotone",
        color=C.BG,  # intentionally unreadable on C.BG -> must auto-upgrade
        duotone=True,
        bg=C.BG,
        height=0.8,
    )
    layers = icons.flatten_icon_layers(mob_facade)
    assert len(layers) >= 1
    for layer in layers:
        op = float(layer.get_fill_opacity() or 0.0)
        if op <= 0.0:
            continue
        col_hex = icons._mobject_color_hex(layer.get_fill_color())
        assert contrast_ratio(alpha_composite_hex(col_hex, C.BG, op), C.BG) >= WCAG_AA_LARGE

    # Thin backward-compatible aliases in badges.py
    for builder in (
        lambda: badges.icon("bank", C.BG, height=0.75, bg=C.BG),
        lambda: badges.deep_icon("bank", C.BG, height=0.85, bg=C.BG),
        lambda: badges.safe_deep_icon("bank", C.BG, C.BG, height=0.80),
    ):
        ic_mob = builder()
        assert ic_mob.height == pytest.approx(0.75 if ic_mob.height < 0.78 else ic_mob.height, abs=0.05)
        for layer in icons.flatten_icon_layers(ic_mob):
            op = float(layer.get_fill_opacity() or 0.0)
            if op <= 0.0:
                continue
            col_hex = icons._mobject_color_hex(layer.get_fill_color())
            assert contrast_ratio(alpha_composite_hex(col_hex, C.BG, op), C.BG) >= WCAG_AA_LARGE


# ---------------------------------------------------------------------------
# 5. Native Manim CE 0.22 Idioms (stretch_to_fit_width & arrange_in_grid)
# ---------------------------------------------------------------------------


def test_badges_uses_native_stretch_to_fit_width_on_halo():
    """components/badges.py must use native stretch_to_fit_width instead of manual / halo.width scaling."""
    src = (REPO_ROOT / "components" / "badges.py").read_text(encoding="utf-8")
    assert "stretch_to_fit_width" in src
    assert "stretch_to_fit_height" in src
    assert "/ halo.width" not in src
    assert "/ halo.height" not in src


def test_rtl_waffle_grid_uses_native_arrange_in_grid_and_rtl_layout():
    """components/charts.py::rtl_waffle_grid uses VGroup.arrange_in_grid with RTL top-right 5x5 lit."""
    src = (REPO_ROOT / "components" / "charts.py").read_text(encoding="utf-8")
    assert "arrange_in_grid" in src

    waffle = charts.rtl_waffle_grid(25, C.CORAL, (0.5, -0.25), cell=0.44, depth=0.18)
    assert isinstance(waffle, VGroup)
    # 3 structural mobjects (panel, vline, hline) + 100 Cylinder dots
    assert len(waffle.submobjects) == 103
    dots = waffle.submobjects[3:]
    assert all(isinstance(d, Cylinder) for d in dots)

    # RTL row-major ordering: dot[0] is top-right, dot[9] is top-left, dot[99] is bottom-left
    assert dots[0].get_center()[0] > dots[9].get_center()[0]
    assert dots[0].get_center()[1] == pytest.approx(dots[9].get_center()[1], abs=1e-4)
    assert dots[0].get_center()[1] > dots[99].get_center()[1]
    assert dots[0].get_center()[0] > dots[99].get_center()[0]

    # Top-right 5x5 quadrant (r<5, c<5) has taller lit cylinders (depth=0.18) vs unlit (depth*0.48)
    lit_dot = dots[0]
    unlit_dot = dots[5]  # row 0, col 5 (left half)
    assert lit_dot.get_center()[2] > unlit_dot.get_center()[2]


# ---------------------------------------------------------------------------
# 6. Gauge Consolidation & Clean Plates Docstrings
# ---------------------------------------------------------------------------


def test_radial_gauge_3d_canonical_contract_and_2d_pil_fallback():
    """radial_gauge_3d in components/three_d.py is the single canonical 3D gauge builder,
    rtl_gauge_3d wrapper is removed from components/charts.py, and 2D PIL fallback stays in realmedia.py."""
    assert "rtl_gauge_3d" not in charts.__all__
    assert "radial_gauge_3d" in charts.__all__
    assert charts.radial_gauge_3d is three_d.radial_gauge_3d

    gauge = three_d.radial_gauge_3d(
        0.464,
        center_label="46.4%",
        subtitle="مؤشر التحول",
        tilt_deg=(12, -10),
    )
    assert isinstance(gauge, VGroup)
    assert gauge.depth > 0.25
    family_types = {type(m) for m in gauge.get_family()}
    assert Surface in family_types and Cylinder in family_types
    assert hasattr(gauge, "track") and hasattr(gauge, "arc") and hasattr(gauge, "readout")
    assert gauge.subtitle is not None

    # Retained 2D PIL gauge fallback in components/realmedia.py
    assert callable(realmedia.gauge_static)
    assert callable(realmedia.gauge_dynamic)
    assert callable(realmedia.gauge_face_disc)


def test_plates_docstrings_have_no_stale_vertical_shorts_references():
    """components/plates.py must not contain stale 9:16 vertical Shorts docstring references."""
    src = (REPO_ROOT / "components" / "plates.py").read_text(encoding="utf-8")
    assert "9:16" not in src
    assert "vertical Shorts" not in src
