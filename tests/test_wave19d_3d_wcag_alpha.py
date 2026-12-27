"""Wave 19D tests: alpha-composited WCAG 2.2 SC 1.4.11 contrast (>= 3.0:1),
post-scale mobile typography floor (>= 38pt), and 3D plaque/bar-chart geometry.

Run via: pytest -v tests/test_wave19d_3d_wcag_alpha.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from manim import Line, Prism, RoundedRectangle, SVGMobject

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from components import badges, cards, charts, icons, layout, three_d
from components.tokens import (
    C,
    MIN_FONT_SIZE,
    WCAG_AA_LARGE,
    alpha_composite_hex,
    contrast_ratio,
)

DARK_SURFACES = (C.BG, C.SURFACE, C.INDIGO)


def _mob_hex(color_obj) -> str:
    if hasattr(color_obj, "to_hex"):
        return str(color_obj.to_hex()).upper()
    return str(color_obj).upper()


def _assert_composited_ui(fg_hex: str, opacity: float, bg_hex: str, label: str) -> None:
    comp = alpha_composite_hex(fg_hex, bg_hex, float(opacity))
    ratio = contrast_ratio(comp, bg_hex)
    assert ratio >= WCAG_AA_LARGE, (
        f"{label}: {fg_hex} @ opacity={opacity:.2f} over {bg_hex} -> "
        f"{comp} ({ratio:.2f}:1 < {WCAG_AA_LARGE:.1f}:1)"
    )


# ---------------------------------------------------------------------------
# 1. Alpha-Composited WCAG 2.2 SC 1.4.11 (>= 3.0:1) Across Dark Surfaces
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("bg_hex", DARK_SURFACES)
def test_charts_alpha_composited_tracks_and_dots_meet_sc_1_4_11(bg_hex: str):
    """Every translucent track, empty waffle cell, unlit dot, and pillar in charts.py
    must maintain >= 3.0:1 alpha-composited contrast across BG, SURFACE, and INDIGO."""
    # rtl_bar track & fill
    bar = charts.rtl_bar(0.64, color=C.GOLD, track_color=C.TRACK)
    track = bar.submobjects[0]
    fill_body = bar.submobjects[1].submobjects[0]
    _assert_composited_ui(_mob_hex(track.get_fill_color()), track.get_fill_opacity(), bg_hex, "rtl_bar.track")
    _assert_composited_ui(_mob_hex(fill_body.get_fill_color()), fill_body.get_fill_opacity(), bg_hex, "rtl_bar.fill")

    # rtl_column track & fill
    col = charts.rtl_column(0.60, color=C.ACCENT, track_color=C.TRACK)
    col_grp = col.submobjects[0]
    col_track = col_grp.submobjects[0]
    col_fill = col_grp.submobjects[1].submobjects[0]
    _assert_composited_ui(_mob_hex(col_track.get_fill_color()), col_track.get_fill_opacity(), bg_hex, "rtl_column.track")
    _assert_composited_ui(_mob_hex(col_fill.get_fill_color()), col_fill.get_fill_opacity(), bg_hex, "rtl_column.fill")

    # rtl_ring track & arc
    ring = charts.rtl_ring(0.46, color=C.GOLD, track_color=C.TRACK)
    ring_track, ring_arc = ring.submobjects[0], ring.submobjects[1]
    _assert_composited_ui(_mob_hex(ring_track.get_fill_color()), ring_track.get_fill_opacity(), bg_hex, "rtl_ring.track")
    _assert_composited_ui(_mob_hex(ring_arc.get_fill_color()), ring_arc.get_fill_opacity(), bg_hex, "rtl_ring.arc")

    # rtl_waffle filled & empty cells
    waffle = charts.rtl_waffle(5, total=10, cols=5, color=C.GOLD, empty_color=C.TRACK)
    cells = [m for m in waffle.get_family() if isinstance(m, Prism)]
    assert len(cells) == 10
    for idx, cell in enumerate(cells):
        _assert_composited_ui(_mob_hex(cell.get_fill_color()), cell.get_fill_opacity(), bg_hex, f"rtl_waffle.cell[{idx}]")

    # rtl_hbar_sweep, rtl_ring_sweep, rtl_column_sweep tracks
    hb_grp, _, _ = charts.rtl_hbar_sweep(64, C.TEAL, (0, 0), scale=False)
    hb_track = hb_grp.submobjects[0]
    _assert_composited_ui(_mob_hex(hb_track.get_fill_color()), hb_track.get_fill_opacity(), bg_hex, "rtl_hbar_sweep.track")

    rs_grp, _, _ = charts.rtl_ring_sweep(46, C.VIOLET, (0, 0))
    rs_track = rs_grp.submobjects[0]
    _assert_composited_ui(_mob_hex(rs_track.get_fill_color()), rs_track.get_fill_opacity(), bg_hex, "rtl_ring_sweep.track")

    cs_track, _, _ = charts.rtl_column_sweep(60, C.ACCENT, 0.0)
    _assert_composited_ui(_mob_hex(cs_track.get_fill_color()), cs_track.get_fill_opacity(), bg_hex, "rtl_column_sweep.track")

    # rtl_waffle_grid unlit dots
    wf = charts.rtl_waffle_grid(25, C.CORAL, (0, 0))
    unlit_dot = wf.submobjects[-1]
    _assert_composited_ui(_mob_hex(unlit_dot.get_fill_color()), unlit_dot.get_fill_opacity(), C.SHADOW, "rtl_waffle_grid.unlit_on_panel")
    _assert_composited_ui(_mob_hex(unlit_dot.get_fill_color()), unlit_dot.get_fill_opacity(), bg_hex, "rtl_waffle_grid.unlit_on_dark")

    # radial_gauge_3d track & orbital_network_3d orbit ring
    gauge = three_d.radial_gauge_3d(0.46, color=C.GOLD, track_color=C.TRACK)
    _assert_composited_ui(_mob_hex(gauge.track.get_fill_color()), gauge.track.get_fill_opacity(), bg_hex, "radial_gauge_3d.track")

    net = three_d.orbital_network_3d("المركز", ["أ", "ب", "ج"])
    _assert_composited_ui(_mob_hex(net.orbit_ring.get_fill_color()), net.orbit_ring.get_fill_opacity(), bg_hex, "orbital_network_3d.orbit_ring")


@pytest.mark.parametrize("accent", [badges.GOLD, badges.CORAL, badges.VIOLET, badges.TEAL, badges.SKY, badges.CLAY])
def test_badges_icons_and_dividers_alpha_composited_contrast(accent: str):
    """icon(), deep_icon(), divider(), and icon_divider() enforce >= 3.0:1 alpha-composited
    contrast even when bg=None (default) or on explicit dark surfaces."""
    for builder_name, ic in (
        ("icon(bg=None)", badges.icon("bank", accent, height=0.8)),
        ("deep_icon(bg=None)", badges.deep_icon("bank", accent, height=0.8)),
        ("icon(bg=INDIGO)", badges.icon("bank", accent, height=0.8, bg=C.INDIGO)),
        ("deep_icon(bg=SURFACE)", badges.deep_icon("bank", accent, height=0.8, bg=C.SURFACE)),
    ):
        target_bg = C.INDIGO if "INDIGO" in builder_name else (C.SURFACE if "SURFACE" in builder_name else C.BG)
        for leaf in icons.flatten_icon_layers(ic):
            op = float(leaf.get_fill_opacity() or 0.0)
            if op <= 0.0:
                continue
            _assert_composited_ui(_mob_hex(leaf.get_fill_color()), op, target_bg, f"{builder_name}({accent})")

    # Dividers with intentionally low requested opacity must be lifted to >= 3.0:1 on all dark surfaces
    div = badges.divider(color=C.TRACK, opacity=0.35)
    idiv = badges.icon_divider("bank", color=C.TRACK, opacity=0.35)
    for bg_hex in DARK_SURFACES:
        _assert_composited_ui(_mob_hex(div.get_stroke_color()), div.get_stroke_opacity(), bg_hex, "divider")
        for arm in (idiv.submobjects[0], idiv.submobjects[2]):
            _assert_composited_ui(_mob_hex(arm.get_stroke_color()), arm.get_stroke_opacity(), bg_hex, "icon_divider")


@pytest.mark.parametrize("fill_bg", [C.BG, C.SURFACE, C.INDIGO, C.SURFACE_CARD])
def test_cards_alpha_composited_borders_dividers_and_icons_meet_sc_1_4_11(fill_bg: str):
    """info_card, stat_card, and decree_card borders, dividers, and icons meet >= 3.0:1
    composited contrast on BG, SURFACE, INDIGO, and SURFACE_CARD."""
    eff_bg = alpha_composite_hex(fill_bg, C.BG, 0.92)
    icard = cards.info_card(
        "التحول الرقمي",
        subtitle="تحديث الخدمات الحكومية",
        accent=C.GOLD,
        icon_name="landmark",
        fill=fill_bg,
        opacity=0.92,
    )
    for m in icard.get_family():
        if isinstance(m, (RoundedRectangle, Line)) and float(m.get_stroke_width() or 0.0) > 0:
            op = float(m.get_stroke_opacity() or 0.0)
            if op > 0:
                _assert_composited_ui(_mob_hex(m.get_stroke_color()), op, eff_bg, f"info_card({fill_bg}).stroke")
        elif isinstance(m, SVGMobject):
            for leaf in icons.flatten_icon_layers(m):
                op = float(leaf.get_fill_opacity() or 0.0)
                if op > 0:
                    _assert_composited_ui(_mob_hex(leaf.get_fill_color()), op, eff_bg, f"info_card({fill_bg}).icon")

    dec = cards.decree_card(
        kicker="مجلس الوزراء العراقي",
        hero_prefix="قرار رقم",
        hero_number="590",
        secondary_prefix="لسنة",
        secondary_number="2025",
        seal_text="قيد التنفيذ",
        kicker_icon="landmark",
        fill=fill_bg,
        opacity=0.90,
    )
    dec_eff = alpha_composite_hex(fill_bg, C.BG, 0.90)
    for key in ("shell", "meta", "seal"):
        for m in dec[key].get_family():
            if isinstance(m, Line) and float(m.get_stroke_width() or 0.0) > 0:
                op = float(m.get_stroke_opacity() or 0.0)
                if op > 0:
                    _assert_composited_ui(_mob_hex(m.get_stroke_color()), op, dec_eff, f"decree_card({fill_bg}).{key}")


# ---------------------------------------------------------------------------
# 2. Mobile Typography Floor (>= 38pt Post-Scale Protection)
# ---------------------------------------------------------------------------


def test_mobile_text_floor_never_crushed_below_min_font_size():
    """Long Arabic strings in badges, cards, charts, and 3D builders must never be
    silently crushed below MIN_FONT_SIZE (38pt) by raw scale_to_fit_width/scale calls."""
    long_ar = "وزارة الاقتصاد الرقمي والتحول المؤسسي وتحديث البنية التحتية في العراق"
    med_ar = "تحديث البنية التحتية والخدمات الحكومية الإلكترونية"

    samples = [
        ("badges.headline", badges.headline(long_ar, size=48, max_width=6.0)),
        ("badges.status_chip", badges.status_chip(med_ar, icon_name="shield-fill", max_width=3.6)),
        ("badges.institutional_seal", badges.institutional_seal(med_ar, max_width=3.8)),
        ("badges.bottom_note", badges.bottom_note(long_ar, y=-2.5, max_width=6.0)),
        ("badges.secondary_lines", badges.secondary_lines([med_ar, "تفصيل إضافي"], max_width=3.0)),
        ("cards.info_card", cards.info_card("التحول الرقمي المؤسسي", subtitle=med_ar, width=4.4)),
        ("cards.stat_card", cards.stat_card("46.4%", label=med_ar, unit="مؤشر سنوي", width=4.0)),
        (
            "cards.decree_card",
            cards.decree_card(
                kicker="مجلس الوزراء العراقي الموقر للأمانة العامة",
                hero_prefix="قرار رقم",
                hero_number="590",
                secondary_prefix="لسنة التنفيذ",
                secondary_number="2025",
                seal_text=med_ar,
            )["card"],
        ),
        ("charts.rtl_ring", charts.rtl_ring(0.464, inner_radius=0.85, center_label="46.4%")),
        (
            "charts.rtl_timeline_3d",
            charts.rtl_timeline_3d([("2025", med_ar), ("2026", "إطلاق البوابة الموحدة")]),
        ),
        (
            "three_d.bar_chart_3d",
            three_d.bar_chart_3d(
                ["99.6%", "91.4%", "46.4%"],
                labels=["السعودية", "الأردن", "العراق"],
                is_percent=True,
                tilt_deg=(12, -14),
            ),
        ),
        (
            "three_d.radial_gauge_3d",
            three_d.radial_gauge_3d(0.464, inner_radius=0.95, center_label="46.4%"),
        ),
        (
            "three_d.institutional_plaque_3d",
            three_d.institutional_plaque_3d(
                title="وزارة الاقتصاد الرقمي",
                subtitle=med_ar,
                value_text="46.4%",
                icon_name="landmark",
                tilt_deg=(10, -14),
            ),
        ),
    ]

    for name, mob in samples:
        eff = layout.effective_font_size(mob)
        assert eff is not None, f"{name} produced no text mobjects"
        assert eff >= MIN_FONT_SIZE - 1e-6, (
            f"{name} crushed text below mobile floor: {eff:.2f}pt < {MIN_FONT_SIZE}pt"
        )


def test_info_card_and_plaque_borders_enclose_wrapped_arabic_text():
    """Wrapped >= 38pt Arabic text must sit cleanly inside info_card and plaque borders."""
    icard = cards.info_card(
        "التحول الرقمي المؤسسي",
        subtitle="تحديث البنية التحتية والخدمات الحكومية الإلكترونية",
        width=4.4,
        fill=C.SURFACE,
    )
    shell, content = icard.submobjects[0], icard.submobjects[1]
    bg_rects = [m for m in shell.get_family() if isinstance(m, RoundedRectangle) and float(m.get_stroke_width() or 0) > 0]
    assert bg_rects
    border_rect = bg_rects[0]
    assert content.get_left()[0] >= border_rect.get_left()[0] + 0.10
    assert content.get_right()[0] <= border_rect.get_right()[0] - 0.10
    assert content.get_top()[1] <= border_rect.get_top()[1] - 0.10
    assert content.get_bottom()[1] >= border_rect.get_bottom()[1] + 0.10


# ---------------------------------------------------------------------------
# 3. 3D Geometry Defects: institutional_plaque_3d & bar_chart_3d
# ---------------------------------------------------------------------------


def test_institutional_plaque_3d_clean_solid_faces_no_notches_or_z_fighting():
    """institutional_plaque_3d must have flush top/bottom trims, non-overlapping Z planes,
    inset front border, and zero sideways lean under tilt."""
    flat = three_d.institutional_plaque_3d(
        title="وزارة الاقتصاد الرقمي",
        subtitle="مؤشر النضج الحكومي",
        value_text="46.4%",
        icon_name="landmark",
        tilt_deg=None,
    )
    back_plinth, main_slab = flat.slab.submobjects[0], flat.slab.submobjects[1]
    top_trim, bot_trim, front_border = flat.trim.submobjects[0], flat.trim.submobjects[1], flat.trim.submobjects[2]

    # Flush trims: exact same width & depth as main_slab (no notched corners)
    assert top_trim.width == pytest.approx(main_slab.width, abs=1e-4)
    assert bot_trim.width == pytest.approx(main_slab.width, abs=1e-4)
    assert top_trim.depth == pytest.approx(main_slab.depth, abs=1e-4)
    assert bot_trim.depth == pytest.approx(main_slab.depth, abs=1e-4)

    # Non-overlapping Z planes (no z-fighting between back_plinth, main_slab, front_border, content)
    back_front_z = float(back_plinth.get_z() + back_plinth.depth / 2.0)
    slab_back_z = float(main_slab.get_z() - main_slab.depth / 2.0)
    slab_front_z = float(main_slab.get_z() + main_slab.depth / 2.0)
    assert back_front_z < slab_back_z, "back_plinth overlaps main_slab in Z (z-fighting risk)"
    assert float(front_border.get_z()) > slab_front_z, "front_border coplanar with main_slab front face"
    assert float(flat.content.get_z()) > float(front_border.get_z()), "content behind front_border"

    # Non-overlapping Y planes between trims and main_slab
    assert float(top_trim.get_bottom()[1]) > float(main_slab.get_top()[1])
    assert float(bot_trim.get_top()[1]) < float(main_slab.get_bottom()[1])

    # Inset front_border sits cleanly inside main_slab bounds (no detached wireframe seam)
    assert front_border.width < main_slab.width
    assert front_border.height < main_slab.height

    # Under tilt_deg=(10, -14), plaque vertical edges remain strictly upright (zero lean)
    tilted = three_d.institutional_plaque_3d(
        title="وزارة الاقتصاد الرقمي",
        value_text="46.4%",
        tilt_deg=(10, -14),
    )
    fb_tilted = tilted.trim.submobjects[2]
    pts = fb_tilted.get_vertices()
    # Left and right vertical edges of the front border should have dx ≈ 0
    xs = sorted(pts[:, 0])
    assert abs(xs[0] - xs[1]) < 1e-3, f"Left edge of tilted plaque leans sideways: dx={abs(xs[0] - xs[1]):.4f}"
    assert abs(xs[-1] - xs[-2]) < 1e-3, f"Right edge of tilted plaque leans sideways: dx={abs(xs[-1] - xs[-2]):.4f}"


def test_bar_chart_3d_upright_columns_and_clean_baseline_alignment():
    """bar_chart_3d columns must stand cleanly upright (zero sideways lean under tilt),
    sit flush above plinth_trim, and have flush top caps without clipping."""
    # Untiled geometry checks: flush plinth_trim, flush caps, non-overlapping Y planes
    flat_chart = three_d.bar_chart_3d(
        values=[99.6, 91.4, 46.4],
        labels=["السعودية", "الأردن", "العراق"],
        is_percent=True,
        tilt_deg=None,
    )
    plinth, plinth_trim = flat_chart.base.submobjects[0], flat_chart.base.submobjects[1]
    assert plinth_trim.width == pytest.approx(plinth.width, abs=1e-4)
    assert plinth_trim.depth == pytest.approx(plinth.depth, abs=1e-4)
    assert float(plinth_trim.get_bottom()[1]) > float(plinth.get_top()[1])

    for bar_item in flat_chart.bars.submobjects:
        col, cap = bar_item.submobjects[0], bar_item.submobjects[1]
        assert float(col.get_bottom()[1]) > float(plinth_trim.get_top()[1])
        assert cap.width == pytest.approx(col.width, abs=1e-4)
        assert cap.depth == pytest.approx(col.depth, abs=1e-4)
        assert float(cap.get_bottom()[1]) > float(col.get_top()[1])

    # Tilted geometry check: columns stand strictly upright (cap center X == column center X)
    tilted_chart = three_d.bar_chart_3d(
        values=["99.6%", "91.4%", "46.4%"],
        labels=["السعودية", "الأردن", "العراق"],
        is_percent=True,
        tilt_deg=(12, -14),
    )
    for idx, bar_item in enumerate(tilted_chart.bars.submobjects):
        col, cap = bar_item.submobjects[0], bar_item.submobjects[1]
        lean_dx = abs(float(cap.get_center()[0]) - float(col.get_center()[0]))
        assert lean_dx < 1e-3, f"Bar {idx} leans sideways under tilt_deg=(12, -14): dx={lean_dx:.4f}"
        # Verify top face and bottom face centers share the exact same X coordinate (plumb vertical)
        faces_by_y = sorted(col.submobjects, key=lambda f: float(f.get_center()[1]))
        bot_face_cx = float(faces_by_y[0].get_center()[0])
        top_face_cx = float(faces_by_y[-1].get_center()[0])
        assert abs(top_face_cx - bot_face_cx) < 1e-3, (
            f"Bar {idx} top/bottom face X skew: {abs(top_face_cx - bot_face_cx):.4f}"
        )
