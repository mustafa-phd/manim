"""Isolated tests for Wave 4A: components/charts.py WCAG 2.2 AA compliance
and true-3D Manim geometry upgrade.

Run via: pytest -v tests/test_charts_3d_wcag.py
"""
import ast
import inspect
import re
import sys
from pathlib import Path

import pytest
from manim import (Cylinder, Group, Line3D, Prism, Scene, Sphere, Surface,
                   ThreeDScene, VGroup)

REPO_ROOT = Path(__file__).resolve().parent.parent
_repo_root_str = str(REPO_ROOT)
if _repo_root_str in sys.path:
    sys.path.remove(_repo_root_str)
sys.path.insert(0, _repo_root_str)

import theme
from components import charts, layout
from theme import C, WCAG_AA_LARGE, WCAG_AA_NORMAL, contrast_ratio, wcag_ok

CHARTS_PATH = REPO_ROOT / "components" / "charts.py"
HEX_LITERAL_RE = re.compile(r"#[0-9a-fA-F]{3,8}\b")


def _mob_hex(color_obj):
    """Normalize a Manim color object or string to #RRGGBB hex."""
    if hasattr(color_obj, "to_hex"):
        return str(color_obj.to_hex()).upper()
    return str(color_obj).upper()


def _family_types(mob):
    return {type(m) for m in mob.get_family()}


# ---------------------------------------------------------------------------
# 1. Zero Raw Hex Literals in components/charts.py (AST + Source Regex)
# ---------------------------------------------------------------------------

def test_zero_raw_hex_literals_in_charts_py():
    """components/charts.py must contain zero raw #RGB/#RRGGBB/#RRGGBBAA literals."""
    source = CHARTS_PATH.read_text(encoding="utf-8")

    # AST check over every string literal in code
    tree = ast.parse(source, filename=str(CHARTS_PATH))
    ast_hex_hits = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            matches = HEX_LITERAL_RE.findall(node.value)
            if matches:
                ast_hex_hits.append((node.lineno, matches))
    assert not ast_hex_hits, f"Raw hex string literals found via AST in charts.py: {ast_hex_hits}"

    # Raw source scan (catches comments, defaults, docstrings)
    raw_hits = HEX_LITERAL_RE.findall(source)
    assert not raw_hits, f"Raw hex color literals found in charts.py source: {raw_hits}"

    # Explicitly confirm none of the 7 legacy hardcoded hexes remain
    legacy_hexes = (
        "#0D0221", "#241046", "#241447", "#3A4666",
        "#4B287E", "#5A4A8A", "#8FA3C8",
    )
    upper_src = source.upper()
    for hx in legacy_hexes:
        assert hx not in upper_src, f"Legacy hardcoded hex {hx} still present in charts.py"


# ---------------------------------------------------------------------------
# 2. WCAG 2.2 AA Contrast Compliance (>= 4.5:1 text, >= 3.0:1 UI graphics)
# ---------------------------------------------------------------------------

def test_charts_semantic_tokens_meet_wcag_aa():
    """All semantic theme tokens used by charts.py must meet WCAG 2.2 AA."""
    # Non-text UI tokens (>= 3.0:1 SC 1.4.11) on BG, SURFACE, SHADOW
    ui_tokens = ("TRACK", "BORDER", "SLATE_LIGHT", "GOLD", "TEAL", "CORAL", "VIOLET", "GREEN", "ACCENT")
    for bg_name in ("BG", "SURFACE", "SHADOW"):
        bg_hex = getattr(C, bg_name)
        for tok in ui_tokens:
            fg_hex = getattr(C, tok)
            ratio = contrast_ratio(fg_hex, bg_hex)
            assert ratio >= WCAG_AA_LARGE, (
                f"UI token C.{tok} ({fg_hex}) on C.{bg_name} ({bg_hex}) "
                f"failed SC 1.4.11: {ratio:.2f}:1 < {WCAG_AA_LARGE}:1"
            )

    # Normal text tokens (>= 4.5:1 SC 1.4.3) on BG and SURFACE
    text_tokens = ("CREAM", "TEXT", "GOLD", "TEAL", "CORAL", "VIOLET", "GREEN", "ACCENT")
    for bg_name in ("BG", "SURFACE"):
        bg_hex = getattr(C, bg_name)
        for tok in text_tokens:
            fg_hex = getattr(C, tok)
            ratio = contrast_ratio(fg_hex, bg_hex)
            assert ratio >= WCAG_AA_NORMAL, (
                f"Text token C.{tok} ({fg_hex}) on C.{bg_name} ({bg_hex}) "
                f"failed SC 1.4.3: {ratio:.2f}:1 < {WCAG_AA_NORMAL}:1"
            )


def test_charts_auto_correct_low_contrast_inputs():
    """Passing low-contrast colors to chart builders must auto-upgrade via ensure_contrast."""
    low_contrast = C.SURFACE_DEEP  # very dark purple (~1.06:1 on C.BG)
    assert not wcag_ok(low_contrast, C.BG, large=True)

    # Helper checks
    upgraded_ui = charts._ui_color(low_contrast, C.BG)
    assert wcag_ok(upgraded_ui, C.BG, large=True)
    upgraded_txt = charts._text_color(low_contrast, C.BG)
    assert wcag_ok(upgraded_txt, C.BG, large=False)

    # Bar track & fill auto-contrast
    bar = charts.rtl_bar(0.5, color=low_contrast, track_color=low_contrast)
    track_mob = bar.submobjects[0]
    fill_body = bar.submobjects[1].submobjects[0]
    assert contrast_ratio(_mob_hex(track_mob.get_fill_color()), C.BG) >= WCAG_AA_LARGE
    assert contrast_ratio(_mob_hex(track_mob.get_stroke_color()), C.BG) >= WCAG_AA_LARGE
    assert contrast_ratio(_mob_hex(fill_body.get_fill_color()), C.BG) >= WCAG_AA_LARGE

    # Bar row text auto-contrast (>= 4.5:1)
    row = charts.rtl_bar_row("العراق", 0.64, value_text="64%", color=low_contrast)
    val_mob = row.submobjects[0]
    lbl_mob = row.submobjects[2]
    assert contrast_ratio(_mob_hex(val_mob.get_color()), C.BG) >= WCAG_AA_NORMAL
    assert contrast_ratio(_mob_hex(lbl_mob.get_color()), C.BG) >= WCAG_AA_NORMAL

    # Sweep tracks & fills auto-contrast
    hbar_grp, _, hbar_final = charts.rtl_hbar_sweep(60, low_contrast, (0, 0))
    assert contrast_ratio(_mob_hex(hbar_grp.submobjects[0].get_fill_color()), C.BG) >= WCAG_AA_LARGE
    assert contrast_ratio(_mob_hex(hbar_grp.submobjects[0].get_stroke_color()), C.BG) >= WCAG_AA_LARGE
    assert contrast_ratio(_mob_hex(hbar_final.get_fill_color()), C.BG) >= WCAG_AA_LARGE

    col_trk, _, col_final = charts.rtl_column_sweep(75, low_contrast, 0.0)
    assert contrast_ratio(_mob_hex(col_trk.get_fill_color()), C.BG) >= WCAG_AA_LARGE
    assert contrast_ratio(_mob_hex(col_trk.get_stroke_color()), C.BG) >= WCAG_AA_LARGE
    assert contrast_ratio(_mob_hex(col_final.get_fill_color()), C.BG) >= WCAG_AA_LARGE

    # Waffle grid panel, dividers, and dots contrast
    wf = charts.rtl_waffle_grid(25, low_contrast, (0, 0))
    panel, vline, hline = wf.submobjects[0], wf.submobjects[1], wf.submobjects[2]
    lit_dot = wf.submobjects[3]
    unlit_dot = wf.submobjects[-1]
    assert contrast_ratio(_mob_hex(panel.get_stroke_color()), C.BG) >= WCAG_AA_LARGE
    assert contrast_ratio(_mob_hex(vline.get_color()), C.SHADOW) >= WCAG_AA_LARGE
    assert contrast_ratio(_mob_hex(hline.get_color()), C.SHADOW) >= WCAG_AA_LARGE
    assert contrast_ratio(_mob_hex(lit_dot.get_fill_color()), C.SHADOW) >= WCAG_AA_LARGE
    assert contrast_ratio(_mob_hex(unlit_dot.get_fill_color()), C.SHADOW) >= WCAG_AA_LARGE


# ---------------------------------------------------------------------------
# 3. Genuine 3D Geometry Across All Chart / Gauge / Timeline / Card Builders
# ---------------------------------------------------------------------------

def test_charts_imports_and_uses_three_d_helpers():
    """components/charts.py must reuse components/three_d.py primitives and helpers."""
    from components import three_d

    assert charts._extruded_arc_3d is three_d._extruded_arc_3d
    assert charts._apply_tilt is three_d._apply_tilt
    assert charts.frame_3d_safe is three_d.frame_3d_safe
    assert charts.bar_chart_3d is three_d.bar_chart_3d
    assert charts.radial_gauge_3d is three_d.radial_gauge_3d
    assert charts.institutional_plaque_3d is three_d.institutional_plaque_3d


def test_upgraded_existing_builders_have_true_3d_geometry():
    """All upgraded RTL chart builders must produce genuine 3D Manim geometry (depth > 0)."""
    # 1. rtl_bar
    bar = charts.rtl_bar(0.64, color=C.TEAL)
    assert isinstance(bar, VGroup)
    assert bar.depth > 0.15
    assert Prism in _family_types(bar)
    bar_tilted = charts.rtl_bar(0.64, tilt_deg=(14, -12))
    assert bar_tilted.depth > 0.2

    # 2. rtl_bar_row
    row = charts.rtl_bar_row("تقديم الخدمات", 0.6388, value_text="64%", color=C.TEAL)
    assert isinstance(row, Group)
    assert row.depth > 0.15
    assert Prism in _family_types(row)
    # BiDi % still visually LEFT of digits
    val_mob = row.submobjects[0]
    assert val_mob.submobjects[0].get_right()[0] < val_mob.submobjects[1].get_left()[0]

    # 3. rtl_column
    col = charts.rtl_column(0.6048, color=C.ACCENT, label="الأنظمة الأساسية", value_text="60%")
    assert isinstance(col, Group)
    assert col.depth > 0.25
    assert Prism in _family_types(col)
    val_col = col.submobjects[0]
    assert val_col.submobjects[0].get_right()[0] < val_col.submobjects[1].get_left()[0]

    # 4. rtl_ring (with and without center_label)
    ring_plain = charts.rtl_ring(0.4642, color=C.GOLD)
    assert isinstance(ring_plain, VGroup)
    assert ring_plain.depth > 0.2
    types_ring = _family_types(ring_plain)
    assert Surface in types_ring and Cylinder in types_ring

    ring_labeled = charts.rtl_ring(0.4642, color=C.GOLD, center_label="46.4%")
    assert isinstance(ring_labeled, Group)
    assert ring_labeled.depth > 0.2

    # 5. rtl_waffle
    waffle = charts.rtl_waffle(25, total=100, color=C.CORAL)
    assert isinstance(waffle, VGroup)
    assert waffle.depth > 0.1
    assert Prism in _family_types(waffle)

    # 6. rtl_hbar_sweep
    grp, fill0, fill1 = charts.rtl_hbar_sweep(63.88, C.TEAL, (0.2, -1.5))
    assert isinstance(grp, VGroup)
    assert isinstance(fill0, Prism) and isinstance(fill1, Prism)
    assert grp.depth > 0.15 and fill1.depth > 0.2
    assert fill1.width > fill0.width

    # 7. rtl_ring_sweep (center preservation + 3D extruded arcs)
    trk, l0, l1 = charts.rtl_ring_sweep(36.31, C.VIOLET, (-3.35, -0.55), r=2.05)
    assert isinstance(trk, VGroup)
    assert trk.depth > 0.15 and l1.depth > 0.2
    assert Surface in _family_types(trk)
    assert isinstance(l0, Surface) and isinstance(l1, Surface)
    assert trk.get_center()[0] == pytest.approx(-3.35, abs=0.05)
    assert trk.get_center()[1] == pytest.approx(-0.55, abs=0.05)

    # 8. rtl_waffle_grid
    wf = charts.rtl_waffle_grid(25.04, C.CORAL, (3.55, -0.65), cell=0.46)
    assert isinstance(wf, VGroup)
    assert wf.depth > 0.15
    wf_types = _family_types(wf)
    assert Prism in wf_types and Line3D in wf_types and Cylinder in wf_types
    assert len(wf.submobjects) == 103  # panel + vline + hline + 100 dots

    # 9. rtl_column_sweep
    ctrk, c0, c1 = charts.rtl_column_sweep(60.48, C.ACCENT, -3.35)
    assert isinstance(ctrk, Prism) and isinstance(c0, Prism) and isinstance(c1, Prism)
    assert ctrk.depth > 0.2 and c1.depth > 0.3
    assert c1.height > c0.height


def test_new_3d_timeline_gauge_comparison_and_card_builders():
    """New 3D composite builders (timeline, gauge, comparison chart, stat card)
    must render genuine 3D geometry, RTL layout, and stay within 80% SMPTE safe bounds."""
    max_w = 2 * layout.SAFE_X + 0.05
    max_h = 2 * layout.SAFE_Y + 0.05

    # 1. rtl_timeline_3d
    tl = charts.rtl_timeline_3d(
        [
            ("2019", "تأسيس الإطار"),
            ("2022", "منصات الخدمات"),
            ("2025", "مؤشر النضج"),
            ("2026", "الوزارة الجديدة"),
        ],
        tilt_deg=(10, -12),
    )
    assert isinstance(tl, VGroup)
    assert tl.depth > 0.25
    tl_types = _family_types(tl)
    assert Prism in tl_types and Cylinder in tl_types and Sphere in tl_types and Line3D in tl_types
    assert len(tl.nodes.submobjects) == 4
    assert len(tl.pillars.submobjects) == 4
    assert len(tl.labels.submobjects) == 4
    # RTL ordering: first milestone sits to the RIGHT of the last milestone
    assert tl.nodes.submobjects[0].get_center()[0] > tl.nodes.submobjects[-1].get_center()[0]
    assert tl.width <= max_w and tl.height <= max_h

    with pytest.raises(ValueError):
        charts.rtl_timeline_3d([])

    # 2. rtl_gauge_3d
    gauge = charts.rtl_gauge_3d(
        0.4642,
        center_label="46.4%",
        subtitle="الدرجة الكلية",
        tilt_deg=(12, -10),
    )
    assert isinstance(gauge, VGroup)
    assert gauge.depth > 0.25
    assert Surface in _family_types(gauge) and Cylinder in _family_types(gauge)
    assert gauge.width <= max_w and gauge.height <= max_h

    # 3. rtl_comparison_chart_3d
    comp = charts.rtl_comparison_chart_3d(
        values=["99.6%", "91.4%", "46.4%"],
        labels=["السعودية", "الأردن", "العراق"],
        is_percent=True,
        tilt_deg=(12, -14),
    )
    assert isinstance(comp, VGroup)
    assert comp.depth > 0.3
    assert Prism in _family_types(comp)
    assert len(comp.bars.submobjects) == 3
    assert comp.width <= max_w and comp.height <= max_h

    # 4. rtl_stat_card_3d
    card = charts.rtl_stat_card_3d(
        title="وزارة الاقتصاد الرقمي",
        value_text="46.4%",
        subtitle="مؤشر GTMI 2025",
        icon_name="landmark",
        tilt_deg=(10, -14),
    )
    assert isinstance(card, VGroup)
    assert card.depth > 0.25
    assert Prism in _family_types(card)
    assert card.width <= max_w and card.height <= max_h


# ---------------------------------------------------------------------------
# 4. Backward-Compatible Signatures, Counter Priming & 2D/3D Scene Compatibility
# ---------------------------------------------------------------------------

def test_backward_compatible_signatures_and_counters():
    """All 12 original exports and parameter names must remain backward compatible."""
    expected_params = {
        "rtl_counter": ("value", "size", "color", "decimal_places", "group_with_commas", "height_div", "use_font_size", "initial_value"),
        "prime_counters": ("chunks",),
        "rtl_bar": ("frac", "width", "height", "color", "track_color", "radius"),
        "rtl_bar_row": ("label", "frac", "value_text", "is_percent", "color", "bar_width", "bar_height", "label_size"),
        "rtl_column": ("frac", "width", "max_height", "color", "track_color", "label", "value_text", "is_percent", "label_size"),
        "rtl_ring": ("frac", "outer_radius", "inner_radius", "color", "track_color", "center_label"),
        "rtl_waffle": ("filled_count", "total", "cols", "cell_size", "buff", "color", "empty_color"),
        "rtl_hbar_sweep": ("value", "color", "centre", "width", "height", "scale"),
        "rtl_ring_sweep": ("value", "color", "centre", "r"),
        "rtl_waffle_grid": ("value", "color", "centre", "cell"),
        "rtl_column_sweep": ("value", "color", "x", "base_y", "max_h", "width"),
    }
    for fn_name, req_params in expected_params.items():
        fn = getattr(charts, fn_name)
        sig_params = tuple(inspect.signature(fn).parameters.keys())
        assert sig_params[:len(req_params)] == req_params, (
            f"Signature mismatch on {fn_name}: expected prefix {req_params}, got {sig_params}"
        )

    # Counter priming behavior preserved
    cnt = charts.rtl_counter(4000, size=120)
    assert isinstance(cnt, charts.RTLDecimalCounter)
    assert cnt._final_value == 4000
    assert cnt._final == 4000
    charts.prime_counters([VGroup(cnt)])
    assert cnt.get_value() == pytest.approx(0.0)


def test_scene_and_threed_scene_compatibility():
    """All chart builders must add cleanly to both 2D Scene and ThreeDScene."""
    mobs = [
        charts.rtl_bar(0.64),
        charts.rtl_bar_row("الخدمات", 0.64, value_text="64%"),
        charts.rtl_column(0.60, label="الأنظمة", value_text="60%"),
        charts.rtl_ring(0.46, center_label="46%"),
        charts.rtl_waffle(25, total=100),
        charts.rtl_waffle_grid(25, C.CORAL, (0, 0)),
        charts.rtl_timeline_3d([("2025", "البداية"), ("2026", "التحول")]),
        charts.rtl_gauge_3d(0.46, center_label="46%"),
        charts.rtl_comparison_chart_3d([64, 46], labels=["الخدمات", "العراق"]),
        charts.rtl_stat_card_3d("العراق", value_text="46.4%"),
    ]
    for scene_cls in (Scene, ThreeDScene):
        sc = scene_cls()
        sc.add(*mobs)
        assert len(sc.mobjects) == len(mobs)
