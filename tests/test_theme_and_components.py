"""Comprehensive unit tests for headless theme.py, WCAG 2.2 AA validation,
80% SMPTE safe bounds & 38pt fit() floor, BiDi-immune pct_num() routing,
and the true-3D Manim CE 0.22 component library (components/three_d.py).

Run via: pytest -v tests/test_theme_and_components.py
"""
import subprocess
import sys
from pathlib import Path

import pytest
from manim import Rectangle, SVGMobject, VGroup

REPO_ROOT = Path(__file__).resolve().parent.parent
_repo_root_str = str(REPO_ROOT)
if _repo_root_str in sys.path:
    sys.path.remove(_repo_root_str)
sys.path.insert(0, _repo_root_str)


# ---------------------------------------------------------------------------
# 1. Headless theme.py Import & All 12 WCAG 2.2 AA Palette Pairs
# ---------------------------------------------------------------------------

def test_theme_imports_headlessly_without_manim():
    """theme.py must import and execute cleanly when Manim is blocked/uninstalled."""
    probe = (
        "import sys; "
        "sys.modules['manim'] = None; "
        f"sys.path.insert(0, {str(REPO_ROOT)!r}); "
        "from pipeline import theme; "
        "assert 'manim' not in sys.modules or sys.modules['manim'] is None; "
        "res = theme.validate_palette(); "
        "assert len(res) == 12, f'Expected 12 pairs, got {len(res)}'; "
        "assert theme.FONT == 'Noto Kufi Arabic'; "
        "assert theme.AR_FONT == 'Noto Kufi Arabic'; "
        "assert theme.HEADLINE_MAX_WIDTH == 10.4; "
        "assert theme.MIN_FONT_SIZE == 38; "
        "assert theme.size().minimum >= 38; "
        "x0, x1, y0, y1 = theme.safe_bounds('smpte'); "
        "assert abs(x1 - 5.6889) < 0.02 and abs(y1 - 3.20) < 0.01; "
        "vx0, vx1, vy0, vy1 = theme.safe_bounds('title', frame_width=9.0, frame_height=16.0); "
        "assert vx0 < vx1 and vy0 < vy1; "
        "assert theme.size(frame_width=9.0, frame_height=16.0) is theme.SIZE_VERTICAL; "
        "print('HEADLESS_OK')"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"Headless theme import failed:\n{proc.stderr}\n{proc.stdout}"
    assert "HEADLESS_OK" in proc.stdout


def test_theme_wcag_12_pairs_and_ensure_contrast():
    from pipeline import theme

    assert len(theme.WCAG_PALETTE_PAIRS) == 12
    results = theme.validate_palette()
    assert len(results) == 12

    for fg_name, bg_name, ratio, is_large in results:
        fg_hex = getattr(theme.C, fg_name)
        bg_hex = getattr(theme.C, bg_name)
        thresh = theme.WCAG_AA_LARGE if is_large else theme.WCAG_AA_NORMAL
        assert ratio >= thresh, f"{fg_name} on {bg_name} failed WCAG AA: {ratio:.2f}:1 < {thresh}:1"
        assert theme.wcag_ok(fg_hex, bg_hex, large=is_large)
        # Valid pair must pass through ensure_contrast unchanged
        assert theme.ensure_contrast(fg_hex, bg_hex, large=is_large) == fg_hex

    # Low-contrast foreground on dark BG / SURFACE / INDIGO must be corrected to WCAG AA
    for bg in (theme.C.BG, theme.C.SURFACE, theme.C.INDIGO):
        corrected = theme.ensure_contrast("#1C0A38", bg)
        assert corrected != "#1C0A38"
        assert theme.wcag_ok(corrected, bg)

    # Light background must pick dark text
    assert theme.best_text_color("#FFF7E6") == "#0B0120"
    assert theme.ensure_contrast("#F5EEDB", "#FFF7E6") == "#0B0120"

    # Relative luminance boundary checks (WCAG 2.2)
    assert theme.luminance("#000000") == pytest.approx(0.0, abs=1e-6)
    assert theme.luminance("#FFFFFF") == pytest.approx(1.0, abs=1e-6)
    assert theme.contrast_ratio("#FFFFFF", "#000000") == pytest.approx(21.0, abs=1e-3)
    assert theme.luminance("#FFF") == pytest.approx(1.0, abs=1e-6)


# ---------------------------------------------------------------------------
# 2. 80% SMPTE Safe Bounds, HEADLINE_MAX_WIDTH=10.4 & 38pt fit() Floor
# ---------------------------------------------------------------------------

def test_layout_smpte_80_bounds_and_fit_38pt_floor():
    import components
    from components import layout
    from components.badges import big

    assert layout.SMPTE_SAFE_RATIO == pytest.approx(0.80)
    assert layout.SAFE_X == pytest.approx(5.69, abs=0.01)
    assert layout.SAFE_Y == pytest.approx(3.20, abs=0.01)
    assert layout.HEADLINE_MAX_WIDTH == pytest.approx(10.4)
    assert layout.MIN_FONT_SIZE == 38
    assert components.SAFE_X == layout.SAFE_X
    assert components.SAFE_Y == layout.SAFE_Y
    assert components.HEADLINE_MAX_WIDTH == pytest.approx(10.4)

    # Text at 40pt fit into an aggressively narrow box must NOT silently shrink below 38pt
    lbl = big("وزارة الاقتصاد الرقمي والتحول المؤسسي في العراق", size=40)
    layout.fit(lbl, max_width=2.0)
    eff = layout.effective_font_size(lbl)
    assert eff is not None and eff >= 38.0 - 1e-6

    # Calling fit() again must still never drop below 38pt
    layout.fit(lbl, max_width=1.0)
    assert layout.effective_font_size(lbl) >= 38.0 - 1e-6

    # Larger text (72pt) CAN shrink proportionally down toward 38pt when needed
    hero_lbl = big("عنوان اختباري طويل للتأكد من سقف الحجم الفعال", size=72)
    orig_w = hero_lbl.width
    layout.fit(hero_lbl, max_width=orig_w * 0.65)
    assert hero_lbl.width < orig_w
    assert layout.effective_font_size(hero_lbl) >= 38.0 - 1e-6

    # Non-text geometric mobjects scale freely without typography floor interference
    rect = Rectangle(width=10.0, height=2.0)
    layout.fit(rect, max_width=4.0)
    assert rect.width == pytest.approx(4.0, rel=1e-3)

    # clamp_safe and safe_clamp both enforce 80% SMPTE bounds (±SAFE_X, ±SAFE_Y)
    box = Rectangle(width=1.5, height=1.0).move_to([6.8, 3.8, 0])
    layout.clamp_safe(box)
    assert box.get_right()[0] <= layout.SAFE_X + 1e-5
    assert box.get_top()[1] <= layout.SAFE_Y + 1e-5

    box2 = Rectangle(width=1.5, height=1.0).move_to([-6.8, -3.8, 0])
    layout.safe_clamp(box2)
    assert box2.get_left()[0] >= -layout.SAFE_X - 1e-5
    assert box2.get_bottom()[1] >= -layout.SAFE_Y - 1e-5

    # Existing logo pipeline must remain intact
    assert layout.LOGO_BUNDLED_PNG.exists()
    logo = layout.header()
    assert logo.z_index == 1000


# ---------------------------------------------------------------------------
# 3. BiDi-Immune pct_num() Routing in badges.py, charts.py, and cards.py
# ---------------------------------------------------------------------------

def test_bidi_immune_pct_num_routing_badges_charts_cards():
    from components.badges import bignum, num, pct_num
    from components.cards import stat_card
    from components.charts import rtl_bar_row, rtl_column, rtl_ring

    # Standalone num("%") routes through BiDi-immune pct_num -> geometric pct_mark
    pct_only = num("%", size=72)
    assert isinstance(pct_only, VGroup)
    assert pct_only.width > 0 and pct_only.height > 0

    # num("94%"), num("%4"), bignum("46.42%") all route through pct_num with % visually LEFT of digits
    for mob in (
        num("94%", size=80),
        num("%4", size=80),
        num("46.42٪", size=80),
        bignum("94%", size=96),
        pct_num("94", size=96),
    ):
        assert isinstance(mob, VGroup)
        assert len(mob.submobjects) == 2
        mark, digits = mob.submobjects[0], mob.submobjects[1]
        assert mark.get_right()[0] < digits.get_left()[0], (
            "Geometric % mark must always sit visually LEFT of digits"
        )

    # Compound expression with % (e.g. "225 + %2.5") renders cleanly without crashing
    compound = num("225 + %2.5", size=64)
    assert compound.width > 0 and compound.height > 0

    # Charts auto-route percentage strings through pct_num()
    row = rtl_bar_row("العراق", 0.4642, value_text="46.42%")
    assert row.width > 0
    val_in_row = row.submobjects[0]
    assert len(val_in_row.submobjects) == 2
    assert val_in_row.submobjects[0].get_right()[0] < val_in_row.submobjects[1].get_left()[0]

    col = rtl_column(0.64, label="الخدمات", value_text="64%")
    assert col.width > 0
    val_in_col = col.submobjects[0]
    assert len(val_in_col.submobjects) == 2
    assert val_in_col.submobjects[0].get_right()[0] < val_in_col.submobjects[1].get_left()[0]

    ring = rtl_ring(0.4642, center_label="46.42")
    assert ring.width > 0

    # Cards auto-route percentage values through pct_num()
    sc = stat_card("94%", "عملة خارج المصارف")
    assert sc.width > 0 and sc.height > 0


# ---------------------------------------------------------------------------
# 4. True 3D Manim CE 0.22 Component Library (components/three_d.py)
# ---------------------------------------------------------------------------

def test_three_d_components_exports_and_geometry():
    import components
    from components import three_d

    # All public 3D builders must be exported cleanly from components/__init__.py
    for sym in (
        "frame_3d_safe",
        "bar_chart_3d",
        "column_chart_3d",
        "radial_gauge_3d",
        "arc_gauge_3d",
        "orbital_network_3d",
        "institutional_plaque_3d",
        "building_tower_3d",
    ):
        assert hasattr(components, sym), f"Missing export components.{sym}"
        assert getattr(components, sym) is getattr(three_d, sym)

    # 1. 3D extruded bar / column chart
    chart = components.bar_chart_3d(
        values=["64%", "46.4%", "25%"],
        labels=["الخدمات", "المؤشر", "المشاركة"],
        is_percent=True,
    )
    assert isinstance(chart, VGroup)
    assert chart.width > 0 and chart.height > 0
    assert chart.depth > 0.3, f"Expected true 3D depth on bar_chart_3d, got {chart.depth}"
    assert len(chart.bars.submobjects) == 3
    assert len(chart.labels.submobjects) == 3
    assert len(chart.callouts.submobjects) == 3
    # Callout % marks must be BiDi-safe (left of digits)
    first_callout = chart.callouts.submobjects[0]
    assert first_callout.submobjects[0].get_right()[0] < first_callout.submobjects[1].get_left()[0]
    assert chart.width <= 2 * components.SAFE_X + 0.05

    # 2. 3D radial / arc gauge
    gauge = components.radial_gauge_3d(
        0.4642,
        center_label="46.4",
        subtitle="مؤشر النضج الرقمي",
    )
    assert isinstance(gauge, VGroup)
    assert gauge.width > 0 and gauge.height > 0
    assert gauge.depth > 0.2, f"Expected true 3D depth on radial_gauge_3d, got {gauge.depth}"
    assert gauge.readout.submobjects[0].get_right()[0] < gauge.readout.submobjects[1].get_left()[0]

    # 3. 3D orbital / network nodes with bundled icons
    net = components.orbital_network_3d(
        center_label="الوزارة",
        node_labels=["البنية", "البيانات", "الأمن", "الخدمات"],
        center_icon="landmark",
        node_icons=["server", "database", "shield-halved", "globe"],
    )
    assert isinstance(net, VGroup)
    assert net.width > 0 and net.height > 0
    assert net.depth > 0.3, f"Expected true 3D depth on orbital_network_3d, got {net.depth}"
    assert len(net.nodes.submobjects) == 4
    assert len(net.connectors.submobjects) == 4
    svg_icons = [m for m in net.get_family() if isinstance(m, SVGMobject)]
    assert len(svg_icons) >= 4

    # 4. 3D institutional plaque
    plaque = components.institutional_plaque_3d(
        title="وزارة الاقتصاد الرقمي",
        subtitle="قرار مجلس الوزراء",
        value_text="94%",
        icon_name="landmark",
    )
    assert isinstance(plaque, VGroup)
    assert plaque.width > 0 and plaque.height > 0
    assert plaque.depth > 0.25, f"Expected true 3D depth on institutional_plaque_3d, got {plaque.depth}"

    # 5. 3D building / tower
    tower = components.building_tower_3d(
        label="المركز الوطني",
        floors=4,
        icon_name="building",
    )
    assert isinstance(tower, VGroup)
    assert tower.width > 0 and tower.height > 0
    assert tower.depth > 0.5, f"Expected true 3D depth on building_tower_3d, got {tower.depth}"
    assert len(tower.tiers.submobjects) == 4


# ---------------------------------------------------------------------------
# 5. Strict Noto Kufi Arabic & Zero Banned Disclaimer Compliance
# ---------------------------------------------------------------------------

def test_strict_noto_kufi_and_zero_banned_disclaimer_in_scope():
    from pipeline import theme

    assert theme.FONT == "Noto Kufi Arabic"
    assert theme.AR_FONT == "Noto Kufi Arabic"

    # Build banned marker dynamically so this test file itself stays clean
    banned_phrase = " ".join(("رسم", "توضيحي"))
    scoped_files = [
        REPO_ROOT / "pipeline" / "theme.py",
        REPO_ROOT / "components" / "__init__.py",
        REPO_ROOT / "components" / "badges.py",
        REPO_ROOT / "components" / "cards.py",
        REPO_ROOT / "components" / "charts.py",
        REPO_ROOT / "components" / "layout.py",
        REPO_ROOT / "components" / "three_d.py",
    ]
    for path in scoped_files:
        content = path.read_text(encoding="utf-8")
        assert banned_phrase not in content, f"Banned disclaimer found in {path.name}"
