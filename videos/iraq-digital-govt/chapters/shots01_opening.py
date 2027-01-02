"""Chapter 1 (S01–S08) — Ground-up Animated RTL Documentary Rebuild.

Every shot is composed cleanly on `RTLGrid` within strict 10% margins /
80% safe content width (`SAFE_CONTENT_WIDTH = 11.38`), pairing concrete
2D/3D visual objects anchored to «وزارة الاقتصاد الرقمي» with continuous,
multi-layered Manim animations via `ShotMotionController`.
"""
from __future__ import annotations

import math
from functools import partial

from episode_facts import (
    CABINET_DECISION_AR,
    GTMI_IRAQ_SCORE,
    GTMI_JORDAN_SCORE,
    GTMI_JORDAN_SCORE_AR,
    GTMI_SAUDI_SCORE,
    GTMI_SAUDI_SCORE_AR,
)
from manim import (
    BOLD,
    DOWN,
    LEFT,
    NORMAL,
    ORIGIN,
    PI,
    RIGHT,
    UP,
    Circumscribe,
    Create,
    Flash,
    Group,
    GrowFromCenter,
    GrowFromEdge,
    Indicate,
    LaggedStart,
    Rectangle,
    Rotate,
    RoundedRectangle,
    ShowPassingFlash,
    UpdateFromAlphaFunc,
    VGroup,
    Wiggle,
)
from manim.utils.rate_functions import ease_out_cubic, smooth

from chapters._helpers import (
    fg_float,
    fg_float_pulse,
    fg_pulse,
    speedometer_gauge,
    ar_title,
    centered_stack,
    chapter_plate,
    cue_word_timestamps,
    framed_portrait_clean,
    lock_2d_hud,
    rtl_grid,
    rtl_row,
    rtl_stack,
)

CH01_IRAQ_GAUGE_LABEL = "العراق"
from components import ShotScene
from components.arabic import pop_in
from components.badges import build_inline_metric_unit
from components.cards import editorial_list, layout_portrait_shot
from components.charts import animate_speedometer_gauge, rtl_bar_track
from components.layout import divider, reveal_text, scaled_ar_label
from components.shot_helpers import (
    ChapterPlateEngine,
    attach_fg_float,
    attach_fg_flow_packets,
    attach_fg_pulse,
    cine,
    kb_wait,
)
from components.tokens import C, SAFE_CONTENT_WIDTH, SIZE, ui_color as _ui_color
from components.badges import CORAL, GOLD, GREEN, SKY, TEAL
from components.layout import ensure_logo

_plate = partial(chapter_plate, engine=None)
_ROOT_PLATES = ChapterPlateEngine("", cache_subdir="graded", center_mode=False)



# ---------------------------------------------------------------------------
# Chapter 01 (Opening) Episode-Scoped Visual Builders
# ---------------------------------------------------------------------------


def _build_ministry_emblem_traces_image(emblem_path=None):
    """Extract only the authentic circuit-board traces from `modeg-icon.jpg` onto a fully
    transparent RGBA canvas, removing the white box and non-canonical «والحوكمة / MODEG» text."""
    from pathlib import Path
    from PIL import Image, ImageChops, ImageDraw
    from components.tokens import safe_open_image

    src_path = (
        Path(emblem_path)
        if emblem_path is not None
        else Path(__file__).resolve().parents[3] / "assets" / "emblems" / "modeg-icon.jpg"
    )
    if not src_path.is_file():
        raise FileNotFoundError(f"Official ministry emblem not found: {src_path}")

    src = safe_open_image(src_path).convert("RGB")
    inv = ImageChops.invert(src).convert("L")
    bbox = inv.point(lambda p: 255 if p > 15 else 0).getbbox()
    cropped = src.crop(bbox) if bbox is not None else src
    r, g, b = cropped.split()
    blue_dom = ImageChops.darker(ImageChops.subtract(b, r), ImageChops.subtract(b, g))
    alpha = blue_dom.point(lambda d: 0 if d <= 24 else min(255, int(round((d - 24) * 255.0 / 85.0))))

    w, h = cropped.size
    ImageDraw.Draw(alpha).rectangle(
        [int(w * 0.14), int(h * 0.34), int(w * 0.86), int(h * 0.65)],
        fill=0,
    )
    rgba = Image.new("RGBA", (w, h), (125, 211, 252, 255))
    rgba.putalpha(alpha)
    return rgba


def ch01_ministry_emblem(height: float = 4.45):
    """Transparent, boxless Ministry of Digital Economy emblem (zero white box, zero
    «والحوكمة / MODEG» text) rendering authentic circuit traces + canonical «وزارة الاقتصاد الرقمي»."""
    import numpy as np
    from manim import Group, ImageMobject
    from components.tokens import SIZE

    base_h = max(float(height), 4.45)
    traces_img = _build_ministry_emblem_traces_image()
    traces_mob = ImageMobject(np.asarray(traces_img))
    traces_mob.scale_to_fit_height(base_h)

    if float(height) >= 3.6:
        inner_w = float(traces_mob.width) * 0.66
        line1 = ar_title(
            "وزارة الاقتصاد",
            size=SIZE.h2,
            color=C.GOLD_LIGHT,
            max_width=inner_w,
            alignment="CENTER",
            max_lines=1,
            strict_single_line=True,
            weight="Bold",
        )
        line2 = ar_title(
            "الرقمي",
            size=SIZE.h2,
            color=C.CREAM,
            max_width=inner_w,
            alignment="CENTER",
            max_lines=1,
            strict_single_line=True,
            weight="Bold",
        )
        title_grp = centered_stack(line1, line2, buff=max(0.06, base_h * 0.022))
        max_title_h = float(traces_mob.height) * 0.25
        if float(title_grp.height) > max_title_h and float(title_grp.height) > 1e-6:
            title_grp.scale_to_fit_height(max_title_h)
        if float(title_grp.width) > inner_w and float(title_grp.width) > 1e-6:
            title_grp.scale_to_fit_width(inner_w)
        title_grp.move_to(traces_mob.get_center())
    else:
        from manim import Circle, Dot, RegularPolygon, VGroup

        r_outer = float(traces_mob.height) * 0.17
        title_grp = VGroup(
            Circle(radius=r_outer, color=C.GOLD_LIGHT, stroke_width=3.2, fill_color=C.NAVY_DEEP, fill_opacity=0.88),
            RegularPolygon(n=8, radius=r_outer * 0.72, color=C.TEAL_LIGHT, stroke_width=2.2, fill_opacity=0.14),
            Dot(radius=r_outer * 0.18, color=C.GOLD_LIGHT),
        ).move_to(traces_mob.get_center())

    emblem = Group(traces_mob, title_grp)
    if float(height) < base_h:
        emblem.scale_to_fit_height(float(height))
    emblem.traces = traces_mob
    emblem.title_mob = title_grp
    emblem.is_boxless = True
    emblem.canonical_title = "وزارة الاقتصاد الرقمي"
    emblem.source_text = "وزارة الاقتصاد الرقمي"
    return emblem


def _ch01_decree_folio_and_seal():
    """Build the layered ministerial decree folio sheets and embossed wax seal."""
    from manim import DL, Circle, Dot, Polygon, RegularPolygon

    folio_shadow = RoundedRectangle(
        width=2.16, height=1.12, corner_radius=0.07,
        fill_color=C.BG_VOID, fill_opacity=0.65, stroke_color=C.BORDER, stroke_width=1.2, stroke_opacity=0.88,
    ).shift(RIGHT * 0.08 + DOWN * 0.08)
    page_edge_2 = RoundedRectangle(
        width=2.10, height=1.06, corner_radius=0.06,
        fill_color=C.SURFACE, fill_opacity=0.92, stroke_color=C.BORDER, stroke_width=1.4,
    ).shift(RIGHT * 0.05 + DOWN * 0.05)
    page_edge_1 = RoundedRectangle(
        width=2.10, height=1.06, corner_radius=0.06,
        fill_color=C.SURFACE_ALT, fill_opacity=0.95, stroke_color=C.BORDER, stroke_width=1.5,
    ).shift(RIGHT * 0.025 + DOWN * 0.025)
    cover = RoundedRectangle(
        width=2.12, height=1.08, corner_radius=0.07,
        fill_color=C.SURFACE_ELEVATED, fill_opacity=0.98, stroke_color=GOLD, stroke_width=2.4,
    )
    spine = RoundedRectangle(
        width=0.18, height=1.06, corner_radius=0.03,
        fill_color=GOLD, fill_opacity=0.88, stroke_width=0,
    ).align_to(cover, RIGHT).shift(LEFT * 0.02)
    header_bar = RoundedRectangle(
        width=1.24, height=0.08, corner_radius=0.03,
        fill_color=GOLD, fill_opacity=0.92, stroke_width=0,
    ).move_to(cover.get_center() + UP * 0.24 + LEFT * 0.14)
    line_1 = divider(color=C.CREAM, width=1.02, stroke_width=2.0, opacity=0.82).move_to(
        cover.get_center() + UP * 0.02 + LEFT * 0.14
    )
    line_2 = divider(color=C.TEXT_SOFT, width=0.90, stroke_width=1.8, opacity=0.85).move_to(
        cover.get_center() + DOWN * 0.18 + LEFT * 0.14
    )
    sheets = VGroup(
        VGroup(folio_shadow, page_edge_2),
        VGroup(page_edge_1),
        VGroup(cover, spine, header_bar, line_1, line_2),
    )

    ribbon_l = Polygon(
        [-0.12, -0.14, 0.0], [-0.20, -0.46, 0.0], [-0.08, -0.38, 0.0], [-0.02, -0.46, 0.0], [-0.02, -0.14, 0.0],
        fill_color=CORAL, fill_opacity=0.86, stroke_width=0,
    )
    ribbon_r = Polygon(
        [0.02, -0.14, 0.0], [0.02, -0.46, 0.0], [0.08, -0.38, 0.0], [0.20, -0.46, 0.0], [0.12, -0.14, 0.0],
        fill_color=GOLD, fill_opacity=0.86, stroke_width=0,
    )
    seal_outer = RegularPolygon(
        n=12, radius=0.26, color=GOLD, fill_color=C.SURFACE_ELEVATED, fill_opacity=0.98, stroke_width=2.6,
    )
    seal_inner = Circle(radius=0.14, color=GOLD, fill_color=GOLD, fill_opacity=0.32, stroke_width=1.8)
    seal_dot = Dot(radius=0.045, color=C.GOLD_LIGHT)
    seal = VGroup(ribbon_l, ribbon_r, seal_outer, seal_inner, seal_dot).move_to(
        cover.get_corner(DL) + RIGHT * 0.24 + UP * 0.16
    )
    return VGroup(sheets, seal), sheets, seal


def ch01_decree_vs_law_diagram():
    """Concrete animated visual diagram for S02NoLaw:
    layered ministerial decree folio with embossed wax seal, tilting balance beam,
    and dashed hollow missing statute-book silhouette with warning cross."""
    from manim import DashedLine, DashedVMobject, Dot, Line, Polygon

    decree_stack, sheets, seal = _ch01_decree_folio_and_seal()

    pivot_base = RoundedRectangle(
        width=0.58, height=0.08, corner_radius=0.03, fill_color=GOLD, fill_opacity=0.85, stroke_width=0,
    )
    pivot_tri = Polygon(
        [0.0, 0.22, 0.0], [-0.18, -0.08, 0.0], [0.18, -0.08, 0.0],
        color=GOLD, fill_color=GOLD, fill_opacity=0.90, stroke_width=1.4,
    )
    pivot_base.next_to(pivot_tri, DOWN, buff=0.0)
    pivot = VGroup(pivot_tri, pivot_base)
    beam = divider(color=GOLD, width=2.16, stroke_width=2.4, opacity=1.0)
    scale_arm = VGroup(beam, Dot(point=beam.get_right(), radius=0.085, color=GOLD), Dot(point=beam.get_left(), radius=0.085, color=CORAL))
    scale_arm.next_to(pivot_tri, UP, buff=0.02)
    scale_grp = VGroup(scale_arm, pivot)

    connector = DashedLine(UP * 0.18, DOWN * 0.18, color=CORAL, stroke_width=2.4, dash_length=0.08)
    book_outline = DashedVMobject(
        RoundedRectangle(
            width=1.96, height=1.18, corner_radius=0.10, color=CORAL, stroke_width=2.8, stroke_opacity=0.92,
        ),
        num_dashes=24, dashed_ratio=0.58,
    )
    book_spine = DashedLine(
        book_outline.get_top() + RIGHT * 0.66 + DOWN * 0.08,
        book_outline.get_bottom() + RIGHT * 0.66 + UP * 0.08,
        color=CORAL, stroke_width=2.0, stroke_opacity=0.95, dash_length=0.10,
    )
    law_slot = VGroup(book_outline, book_spine)
    warning_x = VGroup(
        Line([-0.26, 0.26, 0.0], [0.26, -0.26, 0.0], color=CORAL, stroke_width=2.8),
        Line([-0.26, -0.26, 0.0], [0.26, 0.26, 0.0], color=CORAL, stroke_width=2.8),
    ).move_to(book_outline.get_center() + LEFT * 0.14)
    missing_law = VGroup(law_slot, warning_x)

    diagram = VGroup(decree_stack, scale_grp, connector, missing_law).arrange(DOWN, buff=0.16)
    diagram.sheets, diagram.seal, diagram.scale_arm = sheets, seal, scale_arm
    diagram.connector, diagram.law_slot, diagram.warning_x = connector, law_slot, warning_x
    return diagram


def ch01_cost_vs_service_visual(width: float = 7.05):
    """Institutional cost-vs-service balance indicator for S03ExpansionCost."""
    from manim import DOWN, RIGHT, Line, RoundedRectangle, VGroup
    from components.layout import divider
    from components.badges import CORAL

    pillars = VGroup()
    for h_val, col in ((0.30, GOLD), (0.48, C.GOLD_LIGHT), (0.68, CORAL)):
        pillars.add(
            RoundedRectangle(width=0.20, height=h_val, corner_radius=0.04, fill_color=col, fill_opacity=0.94, stroke_width=0)
        )
    pillars.arrange(RIGHT, buff=0.14, aligned_edge=DOWN)
    pillar_base = divider(color=CORAL, width=float(pillars.width) * 1.12, stroke_width=2.0, opacity=0.85)
    pillar_base.next_to(pillars, DOWN, buff=0.16)
    pillars_grp = VGroup(pillars, pillar_base)

    flow_rail = divider(color=GOLD, width=1.90, stroke_width=2.6, opacity=0.85)
    chevrons = VGroup()
    for col in (CORAL, GOLD, TEAL):
        chevrons.add(
            VGroup(
                Line([0.10, 0.12, 0.0], [-0.08, 0.0, 0.0], color=col, stroke_width=2.8),
                Line([-0.08, 0.0, 0.0], [0.10, -0.12, 0.0], color=col, stroke_width=2.8),
            )
        )
    chevrons.arrange(RIGHT, buff=0.28)
    flow_grp = VGroup(flow_rail, chevrons)

    from components.tokens import tag_ui_contrast
    meter_track = tag_ui_contrast(
        RoundedRectangle(
            width=2.15, height=0.15, corner_radius=0.06,
            fill_color=C.SURFACE_ELEVATED, fill_opacity=0.86, stroke_color=TEAL, stroke_width=1.4,
        ),
        check_stroke=True,
    )
    meter_return_fill = RoundedRectangle(
        width=0.72, height=0.11, corner_radius=0.04, fill_color=TEAL, fill_opacity=0.92, stroke_width=0,
    )
    meter_pivot = RoundedRectangle(
        width=0.05, height=0.22, corner_radius=0.02, fill_color=GOLD, fill_opacity=1.0, stroke_width=0,
    )
    meter_cost_fill = RoundedRectangle(
        width=1.06, height=0.11, corner_radius=0.04, fill_color=CORAL, fill_opacity=0.92, stroke_width=0,
    )
    meter_inner = VGroup(meter_return_fill, meter_pivot, meter_cost_fill).arrange(RIGHT, buff=0.05)
    meter_grp = VGroup(meter_track, meter_inner)

    strip = VGroup(meter_grp, flow_grp, pillars_grp).arrange(RIGHT, buff=0.38)
    if strip.width > width:
        strip.scale_to_fit_width(width)
    strip.pillars = pillars
    strip.flow_rail = flow_rail
    strip.chevrons = chevrons
    strip.meter_cost_fill = meter_cost_fill
    strip.meter_return_fill = meter_return_fill
    strip.meter_pivot = meter_pivot
    return strip


def ch01_revenue_transition_chart(width: float = 7.05):
    """Concrete animated revenue-transition chart for S04SecondAfterOil."""
    from manim import DOWN, LEFT, RIGHT, UP, Dot, Line, RoundedRectangle, VGroup
    from components.layout import divider
    from components.badges import GREEN, SKY

    oil_pillar = RoundedRectangle(
        width=0.24, height=0.72, corner_radius=0.04, fill_color=GOLD, fill_opacity=0.94, stroke_width=0,
    )
    oil_base = divider(color=GOLD, width=0.48, stroke_width=2.0, opacity=0.85)
    oil_base.next_to(oil_pillar, DOWN, buff=0.16)
    oil_grp = VGroup(oil_pillar, oil_base)

    flow_rail = divider(color=GOLD, width=1.90, stroke_width=2.6, opacity=0.82)
    chevrons = VGroup()
    for col in (GOLD, TEAL, GREEN):
        chevrons.add(
            VGroup(
                Line([0.09, 0.11, 0.0], [-0.07, 0.0, 0.0], color=col, stroke_width=2.6),
                Line([-0.07, 0.0, 0.0], [0.09, -0.11, 0.0], color=col, stroke_width=2.6),
            )
        )
    chevrons.arrange(RIGHT, buff=0.28)
    flow_grp = VGroup(flow_rail, chevrons)

    growth_bars = VGroup()
    for h_val, col in ((0.24, SKY), (0.38, TEAL), (0.54, GOLD), (0.72, GREEN)):
        growth_bars.add(
            RoundedRectangle(width=0.18, height=h_val, corner_radius=0.04, fill_color=col, fill_opacity=0.94, stroke_width=0)
        )
    growth_bars.arrange(RIGHT, buff=0.14, aligned_edge=DOWN)
    chart_base = divider(color=TEAL, width=float(growth_bars.width) * 1.10, stroke_width=2.0, opacity=0.85)
    chart_base.next_to(growth_bars, DOWN, buff=0.16)

    pts = [b.get_top() + UP * 0.09 for b in growth_bars]
    trend_segs = VGroup(
        Line(pts[0], pts[1], color=TEAL, stroke_width=2.8),
        Line(pts[1], pts[2], color=GOLD, stroke_width=2.8),
        Line(pts[2], pts[3], color=GREEN, stroke_width=3.2),
    )
    trend_tip = Dot(point=pts[-1], radius=0.055, color=GREEN)
    trendline = VGroup(trend_segs, trend_tip)
    chart_grp = VGroup(growth_bars, chart_base, trendline)

    flow_grp.next_to(oil_pillar, LEFT, buff=0.40)
    chart_grp.next_to(flow_grp, LEFT, buff=0.40)
    chart_grp.align_to(oil_grp, DOWN)
    strip = VGroup(chart_grp, flow_grp, oil_grp)
    if strip.width > width:
        strip.scale_to_fit_width(width)
    strip.oil_pillar = oil_pillar
    strip.flow_rail = flow_rail
    strip.chevrons = chevrons
    strip.growth_bars = growth_bars
    strip.trendline = trendline
    strip.trend_tip = trend_tip
    return strip


def ch01_s06_institutional_bridge(safe_width: float = 11.38):
    """Concrete 3D institutional architecture centerpiece for S06Title anchored to
    `وزارة الاقتصاد الرقمي`, bridging Mesopotamia heritage (RIGHT) and digital state
    infrastructure (LEFT) above the `cuneiform.jpg` / `cpu_processor.jpg` split plate."""
    from manim import DOWN, LEFT, RIGHT, UP, Dot, Group, RoundedRectangle, VGroup
    from components.layout import divider
    from components.three_d import block_3d, pedestal_3d, tower_3d
    from components.tokens import ui_color as _ui_color
    from components.badges import SKY

    gold_c = _ui_color(GOLD, C.BG)
    teal_c = _ui_color(TEAL, C.BG)
    sky_c = _ui_color(SKY, C.BG)

    # Stepped institutional pedestal + 2 flanking 3D digital-state towers + official Ministry emblem
    pedestal = pedestal_3d(
        width=4.60, height=0.22, depth=0.68, color=C.NAVY_SURFACE,
        top_color=gold_c, top_height=0.055, tilt_deg=(14, 0),
    )
    emblem = ch01_ministry_emblem(height=2.15)
    emblem.next_to(pedestal, UP, buff=0.14).match_x(pedestal)

    # RIGHT heritage stepped tablet-tower (cuneiform clay-gold palette)
    right_tower = tower_3d(
        width=0.92, height=1.95, depth=0.55, color=C.SURFACE,
        accent=gold_c, floors=4, tilt_deg=(14, -18),
    )
    right_plinth = block_3d(
        width=1.18, height=0.22, depth=0.65, color=C.NAVY_SURFACE,
        accent=gold_c, tilt_deg=(14, -18),
    )
    right_tower.next_to(right_plinth, UP, buff=-0.04).match_x(right_plinth)
    right_wing = VGroup(right_plinth, right_tower)

    # LEFT digital state tower (sovereign teal/sky server architecture)
    left_tower = tower_3d(
        width=0.92, height=1.95, depth=0.55, color=C.NAVY_SURFACE,
        accent=teal_c, floors=4, tilt_deg=(14, 18),
    )
    left_plinth = block_3d(
        width=1.18, height=0.22, depth=0.65, color=C.NAVY_DEEP,
        accent=sky_c, tilt_deg=(14, 18),
    )
    left_tower.next_to(left_plinth, UP, buff=-0.04).match_x(left_plinth)
    left_wing = VGroup(left_plinth, left_tower)

    right_wing.next_to(pedestal, RIGHT, buff=0.65).align_to(pedestal, DOWN)
    left_wing.next_to(pedestal, LEFT, buff=0.65).align_to(pedestal, DOWN)

    # Luminous architectural bridge bus connecting right wing -> emblem pedestal -> left wing
    bridge_w = min(safe_width * 0.88, float(Group(left_wing, pedestal, right_wing).width))
    bridge_rail = divider(color=gold_c, width=bridge_w, stroke_width=2.8, opacity=0.90)
    bridge_rail.next_to(pedestal, DOWN, buff=0.16).match_x(pedestal)

    nodes = VGroup()
    for target_mob, col in ((right_wing, gold_c), (pedestal, C.GOLD_LIGHT), (left_wing, teal_c)):
        d = Dot(radius=0.075, color=col, fill_opacity=0.98)
        d.match_x(target_mob).match_y(bridge_rail)
        nodes.add(d)

    # Subtle telemetry chips flanking the pedestal
    chip_r = RoundedRectangle(width=0.44, height=0.08, corner_radius=0.03, fill_color=gold_c, fill_opacity=0.88, stroke_width=0)
    chip_l = RoundedRectangle(width=0.44, height=0.08, corner_radius=0.03, fill_color=teal_c, fill_opacity=0.88, stroke_width=0)
    chip_r.next_to(emblem, RIGHT, buff=0.22).match_y(emblem)
    chip_l.next_to(emblem, LEFT, buff=0.22).match_y(emblem)

    arch = Group(right_wing, left_wing, pedestal, emblem, chip_r, chip_l, bridge_rail, nodes)
    arch.emblem = emblem
    arch.pedestal = pedestal
    arch.right_wing = right_wing
    arch.left_wing = left_wing
    arch.bridge_rail = bridge_rail
    arch.nodes = nodes
    arch.chips = VGroup(chip_r, chip_l)
    return arch


def ch01_institutional_charter_3d():
    """Concrete 3D institutional charter / parliamentary decree object for S07NameShrink
    with unified upright 3D orientation plane across tablet, cornice, clauses, seal, and plinth."""
    from manim import (
        DOWN, LEFT, OUT, RIGHT, UP,
        Circle, DashedVMobject, Dot, Line, RoundedRectangle, VGroup,
    )
    from components.layout import divider
    from components.three_d import block_3d, cylinder_3d, plinth_3d
    from components.tokens import ui_color as _ui_color
    from components.badges import CORAL

    teal_c = _ui_color(TEAL, C.BG)
    gold_c = _ui_color(GOLD, C.BG)
    coral_c = _ui_color(CORAL, C.BG)
    plane_tilt = (12, 0)

    tablet_depth = block_3d(
        width=3.12, height=4.68, depth=0.26, color=C.NAVY_DEEP,
        accent=gold_c, fill_opacity=0.96, tilt_deg=plane_tilt,
    )
    tablet_face = RoundedRectangle(
        width=2.92, height=4.34, corner_radius=0.12,
        fill_color=C.NAVY_SURFACE, fill_opacity=0.95, stroke_color=gold_c, stroke_width=2.2,
    ).match_x(tablet_depth).match_y(tablet_depth)
    cornice = block_3d(
        width=2.50, height=0.18, depth=0.16, color=gold_c,
        fill_opacity=0.94, tilt_deg=plane_tilt,
    )
    cornice.align_to(tablet_face, UP).shift(DOWN * 0.20).match_x(tablet_face)

    hdr_lines = VGroup(
        RoundedRectangle(corner_radius=0.03, width=2.24, height=0.085, fill_color=C.CREAM, fill_opacity=0.82, stroke_width=0),
        RoundedRectangle(corner_radius=0.03, width=1.56, height=0.065, fill_color=gold_c, fill_opacity=0.92, stroke_width=0),
    ).arrange(DOWN, buff=0.09, aligned_edge=RIGHT)
    hdr_lines.next_to(cornice, DOWN, buff=0.16).align_to(cornice, RIGHT)

    clauses = VGroup()
    redacted_marks = VGroup()
    for idx in range(4):
        if idx < 2:
            bar = block_3d(
                width=2.36, height=0.22, depth=0.14, color=teal_c,
                fill_opacity=0.94, tilt_deg=plane_tilt,
            )
            clauses.add(bar)
        else:
            slot = DashedVMobject(
                RoundedRectangle(
                    width=2.36, height=0.22, corner_radius=0.04,
                    color=coral_c, stroke_width=2.0, stroke_opacity=0.84,
                ),
                num_dashes=18, dashed_ratio=0.58,
            )
            strike = Line(
                slot.get_left() + RIGHT * 0.14, slot.get_right() + LEFT * 0.14,
                color=coral_c, stroke_width=3.2,
            )
            redacted_marks.add(strike)
            clauses.add(VGroup(slot, strike))
    clauses.arrange(DOWN, buff=0.16)
    clauses.next_to(hdr_lines, DOWN, buff=0.20).match_x(tablet_face)

    seal_cyl = cylinder_3d(
        radius=0.34,
        height=0.18,
        color=gold_c,
        direction=[0, 0, 1],
        fill_opacity=0.94,
        resolution=(1, 24),
        tilt_deg=plane_tilt,
    )
    seal_ring = Circle(radius=0.23, color=C.CREAM, stroke_width=2.0, stroke_opacity=0.84).shift(OUT * 0.09)
    seal_core = Dot(radius=0.065, color=teal_c).shift(OUT * 0.10)
    seal_grp = VGroup(seal_cyl, seal_ring, seal_core)
    seal_grp.next_to(clauses, DOWN, buff=0.24).align_to(cornice, LEFT).shift(RIGHT * 0.08)

    sig_line = divider(color=C.TEXT_SOFT, width=1.15, stroke_width=2.0, opacity=0.85)
    sig_line.next_to(seal_grp, RIGHT, buff=0.26).match_y(seal_grp)

    base_plinth = plinth_3d(
        width=3.32, color=gold_c, height=0.14, depth=0.32, fill_opacity=0.84, tilt_deg=plane_tilt,
    )
    base_plinth.next_to(tablet_depth, DOWN, buff=0.04).match_x(tablet_depth)

    charter = VGroup(tablet_depth, tablet_face, cornice, hdr_lines, clauses, sig_line, seal_grp, base_plinth)
    charter.tablet = VGroup(tablet_depth, tablet_face)
    charter.cornice = cornice
    charter.clauses = clauses
    charter.redacted_marks = redacted_marks
    charter.seal = seal_grp
    charter.base_plinth = base_plinth
    return charter


def _ch01_s08_visual_iraq_pass_id():
    from manim import DOWN, LEFT, RIGHT, UP, Rectangle, RoundedRectangle, VGroup
    from components.layout import divider
    from components.tokens import ui_color as _ui_color

    teal_c, teal_hi, gold_c = _ui_color(TEAL, C.BG), C.TEAL_LIGHT, _ui_color(GOLD, C.BG)
    card_depth = RoundedRectangle(
        width=2.16, height=1.36, corner_radius=0.11,
        fill_color=C.NAVY_DEEP, fill_opacity=0.88, stroke_color=C.BORDER, stroke_width=1.2, stroke_opacity=0.88,
    ).shift(RIGHT * 0.06 + DOWN * 0.06)
    card = RoundedRectangle(
        width=2.16, height=1.36, corner_radius=0.11,
        fill_color=C.SURFACE_DEEP, fill_opacity=0.96, stroke_color=teal_c, stroke_width=2.2,
    )
    top_bar = RoundedRectangle(
        width=1.84, height=0.045, corner_radius=0.02, fill_color=teal_hi, fill_opacity=0.88, stroke_width=0,
    ).align_to(card, UP).next_to(card.get_top(), DOWN, buff=0.11).match_x(card)

    from components.badges import qmark

    bio_box = RoundedRectangle(
        width=0.56, height=0.72, corner_radius=0.06,
        fill_color=C.NAVY_DEEP, fill_opacity=0.94, stroke_color=teal_c, stroke_width=1.4, stroke_opacity=0.78,
    )
    bio_sil = qmark(size=36, color=teal_hi, bg=C.NAVY_DEEP).match_x(bio_box).match_y(bio_box)
    bio_frame = VGroup(bio_box, bio_sil)

    chip_body = RoundedRectangle(
        width=0.36, height=0.26, corner_radius=0.04,
        fill_color=gold_c, fill_opacity=0.95, stroke_color=C.GOLD_LIGHT, stroke_width=1.0,
    )
    chip_h = divider(color=C.SURFACE_DEEP, width=0.32, stroke_width=1.0, opacity=0.92, bg=gold_c)
    chip_v_pair = VGroup(
        divider(color=C.SURFACE_DEEP, height=0.22, orientation="v", stroke_width=1.0, opacity=0.92, bg=gold_c),
        divider(color=C.SURFACE_DEEP, height=0.22, orientation="v", stroke_width=1.0, opacity=0.92, bg=gold_c),
    ).arrange(RIGHT, buff=0.11)
    chip_h.match_x(chip_body).match_y(chip_body)
    chip_v_pair.match_x(chip_body).match_y(chip_body)
    chip = VGroup(chip_body, chip_h, chip_v_pair)

    data_lines = VGroup(
        RoundedRectangle(width=1.04, height=0.055, corner_radius=0.025, fill_color=C.CREAM, fill_opacity=0.82, stroke_width=0),
        RoundedRectangle(width=0.78, height=0.050, corner_radius=0.025, fill_color=teal_hi, fill_opacity=0.88, stroke_width=0),
        RoundedRectangle(width=0.56, height=0.045, corner_radius=0.02, fill_color=C.CREAM, fill_opacity=0.84, stroke_width=0),
    ).arrange(DOWN, buff=0.075, aligned_edge=RIGHT)
    left_col = VGroup(chip, data_lines).arrange(DOWN, buff=0.14, aligned_edge=LEFT)
    mid_row = VGroup(left_col, bio_frame).arrange(RIGHT, buff=0.18, aligned_edge=UP).next_to(top_bar, DOWN, buff=0.12).match_x(card)

    bar_widths = (0.045, 0.025, 0.06, 0.025, 0.04, 0.055, 0.025, 0.045, 0.03, 0.06, 0.025, 0.045, 0.05, 0.03)
    mrz_bars = VGroup(
        *[
            Rectangle(width=bw, height=0.13, fill_color=teal_hi if idx % 3 == 0 else C.CREAM,
                      fill_opacity=0.88 if idx % 2 == 0 else 0.80, stroke_width=0)
            for idx, bw in enumerate(bar_widths)
        ]
    ).arrange(RIGHT, buff=0.055).next_to(card.get_bottom(), UP, buff=0.11).match_x(card)

    vis = VGroup(card_depth, card, top_bar, mid_row, mrz_bars)
    vis.glow_target = VGroup(top_bar, chip)
    return vis


def _ch01_s08_visual_non_oil_chart():
    from manim import Circle, DOWN, RIGHT, UP, Dot, Rectangle, RoundedRectangle, VGroup, VMobject
    from components.layout import divider
    from components.tokens import ui_color as _ui_color
    from components.badges import CORAL

    coral_c, coral_hi = _ui_color(CORAL, C.BG), C.CORAL_SOFT
    chart_w, chart_h = 2.14, 1.34
    guide = Rectangle(width=chart_w, height=chart_h, fill_opacity=0.0, stroke_opacity=0.0)
    baseline = divider(color=C.BORDER, width=chart_w, stroke_width=2.2, opacity=0.88).align_to(guide, DOWN).match_x(guide)
    grid_lines = VGroup()
    for frac in (0.30, 0.58, 0.86):
        g_line = divider(color=C.BORDER, width=chart_w, stroke_width=0.9, opacity=0.85)
        g_line.next_to(baseline, UP, buff=chart_h * frac).match_x(baseline)
        grid_lines.add(g_line)

    bars = VGroup()
    for bh, fill_col, rim_op in (
        (0.28, C.SURFACE_DEEP, 0.90), (0.44, C.SURFACE_DEEP, 0.92), (0.62, coral_c, 0.94),
        (0.84, coral_c, 0.96), (1.06, coral_hi, 1.0),
    ):
        bar = RoundedRectangle(
            width=0.26, height=bh, corner_radius=0.03,
            fill_color=fill_col, fill_opacity=0.92, stroke_color=coral_hi, stroke_width=1.6, stroke_opacity=rim_op,
        )
        cap = Rectangle(width=0.26, height=0.045, fill_color=C.BG_DEEP if fill_col != C.SURFACE_DEEP else C.GOLD_LIGHT, fill_opacity=0.96, stroke_width=0)
        cap.align_to(bar, UP).match_x(bar)
        bars.add(VGroup(bar, cap))
    bars.arrange(RIGHT, buff=0.16, aligned_edge=DOWN).next_to(baseline, UP, buff=0.02).match_x(baseline)

    bar_tops = [b.get_top() + UP * 0.14 for b in bars]
    trend_curve = VMobject(color=C.GOLD_LIGHT, stroke_width=3.0, stroke_opacity=0.98).set_points_smoothly(bar_tops)
    peak_dot = VGroup(
        Circle(radius=0.11, stroke_color=C.GOLD_LIGHT, stroke_width=1.6, stroke_opacity=0.92, fill_opacity=0.0).move_to(bar_tops[-1]),
        Dot(point=bar_tops[-1], radius=0.055, color=C.GOLD_LIGHT, fill_opacity=1.0),
    )
    vis = VGroup(guide, grid_lines, baseline, bars, trend_curve, peak_dot)
    vis.glow_target = VGroup(trend_curve, peak_dot)
    return vis


def _ch01_s08_visual_contactless_card():
    from manim import DOWN, LEFT, PI, RIGHT, UP, Arc, Circle, Rectangle, RoundedRectangle, VGroup
    from components.layout import divider
    from components.tokens import ui_color as _ui_color
    from components.badges import CORAL

    gold_c, gold_hi, coral_c = _ui_color(GOLD, C.BG), C.GOLD_LIGHT, _ui_color(CORAL, C.BG)
    card = RoundedRectangle(
        width=1.78, height=1.12, corner_radius=0.10,
        fill_color=C.SURFACE_DEEP, fill_opacity=0.96, stroke_color=gold_c, stroke_width=2.2,
    )
    sheen = divider(color=gold_hi, width=1.52, stroke_width=1.2, opacity=0.85).next_to(card.get_top(), DOWN, buff=0.13).match_x(card)
    chip_body = RoundedRectangle(
        width=0.33, height=0.23, corner_radius=0.035,
        fill_color=gold_c, fill_opacity=0.95, stroke_color=gold_hi, stroke_width=1.0,
    )
    chip_h = divider(color=C.SURFACE_DEEP, width=0.29, stroke_width=1.0, opacity=0.92, bg=gold_c).match_x(chip_body).match_y(chip_body)
    chip_v = divider(color=C.SURFACE_DEEP, height=0.19, orientation="v", stroke_width=1.0, opacity=0.92, bg=gold_c).match_x(chip_body).match_y(chip_body)
    chip = VGroup(chip_body, chip_h, chip_v).next_to(sheen, DOWN, buff=0.13).align_to(sheen, LEFT)

    num_groups = VGroup(
        *[RoundedRectangle(width=0.30, height=0.052, corner_radius=0.025, fill_color=C.CREAM,
                           fill_opacity=0.90 if i == 3 else 0.82, stroke_width=0) for i in range(4)]
    ).arrange(RIGHT, buff=0.08).next_to(chip, DOWN, buff=0.15).match_x(card)

    holder_line = RoundedRectangle(width=0.66, height=0.042, corner_radius=0.02, fill_color=gold_hi, fill_opacity=0.88, stroke_width=0)
    ring_l = Circle(radius=0.082, fill_color=coral_c, fill_opacity=0.86, stroke_width=0)
    ring_r = Circle(radius=0.082, fill_color=gold_c, fill_opacity=0.86, stroke_width=0).next_to(ring_l, RIGHT, buff=-0.062)
    bottom_row = VGroup(holder_line, VGroup(ring_l, ring_r)).arrange(RIGHT, buff=0.48).next_to(card.get_bottom(), UP, buff=0.11).match_x(card)
    card_grp = VGroup(card, sheen, chip, num_groups, bottom_row)

    nfc_waves = VGroup(
        Arc(radius=0.15, start_angle=-PI / 3.2, angle=2 * PI / 3.2, color=gold_hi, stroke_width=2.8, stroke_opacity=0.96),
        Arc(radius=0.27, start_angle=-PI / 3.2, angle=2 * PI / 3.2, color=gold_hi, stroke_width=2.2, stroke_opacity=0.90),
        Arc(radius=0.39, start_angle=-PI / 3.2, angle=2 * PI / 3.2, color=gold_hi, stroke_width=1.8, stroke_opacity=0.84),
    ).next_to(card_grp, RIGHT, buff=0.09).match_y(card_grp)

    card_unit = VGroup(card_grp, nfc_waves)
    guide = Rectangle(width=float(card_unit.width), height=1.36, fill_opacity=0.0, stroke_opacity=0.0)
    card_unit.align_to(guide, DOWN).match_x(guide)
    vis = VGroup(guide, card_unit)
    vis.glow_target = nfc_waves
    return vis


def _ch01_s08_visual_sovereign_cloud():
    import numpy as np
    from manim import DOWN, LEFT, RIGHT, UP, Dot, RoundedRectangle, VGroup, VMobject
    from components.layout import divider
    from components.tokens import ui_color as _ui_color
    from components.badges import SKY

    sky_c, sky_hi, teal_c = _ui_color(SKY, C.BG), C.SKY_TINT, _ui_color(TEAL, C.BG)
    blades = VGroup()
    led_groups = VGroup()
    for idx in range(3):
        blade = RoundedRectangle(
            width=1.94, height=0.23, corner_radius=0.04,
            fill_opacity=0.0, stroke_color=sky_c, stroke_width=2.0, stroke_opacity=0.94,
        )
        leds = VGroup(
            Dot(radius=0.030, color=sky_hi if idx != 2 else teal_c, fill_opacity=0.98),
            Dot(radius=0.030, color=sky_c, fill_opacity=0.94),
            Dot(radius=0.028, color=C.GOLD_LIGHT if idx == 0 else sky_c, fill_opacity=0.92),
        ).arrange(RIGHT, buff=0.075).next_to(blade.get_left(), RIGHT, buff=0.14).match_y(blade)
        led_groups.add(leds)
        slots = VGroup(
            RoundedRectangle(width=0.62, height=0.036, corner_radius=0.015, fill_color=sky_hi, fill_opacity=0.86, stroke_width=0),
            RoundedRectangle(width=0.28, height=0.036, corner_radius=0.015, fill_color=sky_c, fill_opacity=0.84, stroke_width=0),
        ).arrange(RIGHT, buff=0.08).next_to(blade.get_right(), LEFT, buff=0.14).match_y(blade)
        blades.add(VGroup(blade, leds, slots))
    blades.arrange(DOWN, buff=0.075)

    rail_h = float(blades.height) + 0.04
    rail_l = divider(color=sky_c, height=rail_h, orientation="v", stroke_width=1.6, opacity=0.85).next_to(blades, LEFT, buff=0.07).match_y(blades)
    rail_r = divider(color=sky_c, height=rail_h, orientation="v", stroke_width=1.6, opacity=0.85).next_to(blades, RIGHT, buff=0.07).match_y(blades)
    rack = VGroup(rail_l, blades, rail_r)

    canopy = VMobject(fill_opacity=0.0, stroke_color=sky_hi, stroke_width=2.4)
    canopy.start_new_path(np.array([-0.60, 0.0, 0.0]))
    canopy.add_cubic_bezier_curve_to(np.array([-0.74, 0.02, 0.0]), np.array([-0.68, 0.28, 0.0]), np.array([-0.34, 0.25, 0.0]))
    canopy.add_cubic_bezier_curve_to(np.array([-0.24, 0.50, 0.0]), np.array([0.24, 0.50, 0.0]), np.array([0.34, 0.25, 0.0]))
    canopy.add_cubic_bezier_curve_to(np.array([0.68, 0.28, 0.0]), np.array([0.74, 0.02, 0.0]), np.array([0.60, 0.0, 0.0]))
    canopy.add_line_to(np.array([-0.60, 0.0, 0.0]))
    canopy.next_to(blades, UP, buff=0.14).match_x(blades)

    uplinks = VGroup(
        divider(color=sky_hi, height=0.14, orientation="v", stroke_width=1.8, opacity=0.85),
        divider(color=sky_hi, height=0.14, orientation="v", stroke_width=1.8, opacity=0.85),
    ).arrange(RIGHT, buff=0.34).next_to(blades, UP, buff=0.0).match_x(blades)

    vis = VGroup(rack, uplinks, canopy)
    vis.glow_target = VGroup(canopy, led_groups)
    return vis


def ch01_build_four_goals_colonnade(grid, hdr):
    """Build the full 4-column RTL institutional colonnade for S08FourGoals."""
    from manim import BOLD, DOWN, NORMAL, RIGHT, UP, Dot, Rectangle, RoundedRectangle, VGroup
    from components.layout import divider, scaled_ar_label
    from components.tokens import SAFE_CONTENT_WIDTH, ui_color as _ui_color
    from components.badges import CORAL, SKY

    col_w = 2.54
    specs = (
        ("1", "عراق باس", "هوية موحّدة", TEAL, C.TEAL_LIGHT, _ch01_s08_visual_iraq_pass_id),
        ("2", "خارج النفط", "إيرادات بديلة", CORAL, C.CORAL_SOFT, _ch01_s08_visual_non_oil_chart),
        ("3", "تقليل الكاش", "دفع إلكتروني", GOLD, C.GOLD_LIGHT, _ch01_s08_visual_contactless_card),
        ("4", "سحابة وطنية", "توطين البيانات", SKY, C.SKY_TINT, _ch01_s08_visual_sovereign_cloud),
    )
    headers, visuals = [], []
    for num_s, ttl_s, sub_s, accent, ttl_col, vis_fn in specs:
        num = scaled_ar_label(num_s, size=48, color=ttl_col, max_width=0.62, bg=C.BG, weight=BOLD)
        rule_w = max(1.10, float(col_w) - float(num.width) - 0.18)
        rule = divider(color=_ui_color(accent, C.BG), width=rule_w, stroke_width=3.2, opacity=0.92)
        top_row = rtl_row(num, rule, buff=0.18)
        ttl = scaled_ar_label(ttl_s, size=38, color=ttl_col, max_width=col_w, bg=C.BG, weight=BOLD)
        sub = scaled_ar_label(sub_s, size=26, color=C.CREAM, max_width=col_w, bg=C.BG, weight=NORMAL)
        block = rtl_stack(top_row, ttl, sub, buff=0.16, aligned_edge=RIGHT)
        block.num, block.rule, block.ttl, block.sub = num, rule, ttl, sub
        headers.append(block)
        visuals.append(vis_fn())

    v_dividers = VGroup()
    header_slots = []
    max_hdr_h = max(float(b.height) for b in headers)
    for idx, h_block in enumerate(headers):
        slot_guide = Rectangle(width=col_w, height=max_hdr_h, fill_opacity=0.0, stroke_opacity=0.0)
        h_block.align_to(slot_guide, UP).align_to(slot_guide, RIGHT)
        header_slots.append(VGroup(slot_guide, h_block))
        if idx < len(headers) - 1:
            v_dividers.add(divider(color=C.BORDER, height=3.32, orientation="v", stroke_width=1.4, opacity=0.85))

    interleaved = [
        header_slots[0], v_dividers[0], header_slots[1], v_dividers[1],
        header_slots[2], v_dividers[2], header_slots[3],
    ]
    top_band = rtl_row(*interleaved, buff=0.20, aligned_edge=UP)

    visual_floor_ref = Rectangle(
        width=float(top_band.width), height=max(float(v.height) for v in visuals), fill_opacity=0.0, stroke_opacity=0.0,
    )
    visual_floor_ref.next_to(VGroup(*header_slots), DOWN, buff=0.34)
    for slot, vis in zip(header_slots, visuals):
        vis.match_x(slot).align_to(visual_floor_ref, DOWN)

    colonnade_span = VGroup(*headers, *visuals)
    for v_line in v_dividers:
        v_line.match_y(colonnade_span)

    bus_w = min(SAFE_CONTENT_WIDTH - 0.16, float(top_band.width))
    bus_rail = divider(color=_ui_color(GOLD, C.BG), width=bus_w, stroke_width=3.2, opacity=0.90)
    bus_rail.next_to(visual_floor_ref, DOWN, buff=0.20).match_x(top_band)

    bus_nodes = VGroup()
    for (_, _, _, accent, _, _), vis in zip(specs, visuals):
        acc_c = _ui_color(accent, C.BG)
        node = Dot(radius=0.075, color=acc_c, fill_opacity=0.98)
        node.match_x(vis).match_y(bus_rail)
        stem_h = max(0.08, abs(float(visual_floor_ref.get_bottom()[1]) - float(bus_rail.get_center()[1])))
        stem = divider(color=acc_c, height=stem_h, orientation="v", stroke_width=2.2, opacity=0.82)
        stem.match_x(vis).set_y((float(visual_floor_ref.get_bottom()[1]) + float(bus_rail.get_center()[1])) / 2.0)
        bus_nodes.add(VGroup(stem, node))
    bus_grp = VGroup(bus_rail, bus_nodes)

    synth_txt = scaled_ar_label(
        "أربع ركائز متكاملة لبناء الدولة الرقمية الحديثة",
        size=24, color=C.GOLD_LIGHT, max_width=SAFE_CONTENT_WIDTH - 0.40, bg=C.BG, weight=NORMAL,
    )
    synth_bar = RoundedRectangle(
        width=0.07, height=max(0.28, float(synth_txt.height) * 0.85), corner_radius=0.03,
        fill_color=_ui_color(GOLD, C.BG), fill_opacity=0.96, stroke_width=0,
    )
    synth_strip = rtl_row(synth_bar, synth_txt, buff=0.20)
    synth_strip.next_to(bus_grp, DOWN, buff=0.26).align_to(bus_rail, RIGHT)

    composition = VGroup(*headers, v_dividers, *visuals, bus_grp, synth_strip)
    grid.place_in_body(composition, header_mob=hdr, gap=0.26)
    cols = tuple(VGroup(h, v) for h, v in zip(headers, visuals))
    return cols, headers, visuals, v_dividers, bus_grp, bus_rail, synth_strip


class S01Hook(ShotScene):
    """0–20s opening hook: boxless institutional centerpiece featuring the official
    Ministry of Digital Economy emblem on RIGHT paired with RTL editorial typography
    and animated digital progress bar on LEFT over Baghdad's Tigris skyline."""

    PRIMARY_PLATE = "baghdad_clean.jpg"

    def build(self):
        plate = _plate(S01Hook.PRIMARY_PLATE, darken=0.36, tint=0.30)
        grid = rtl_grid()
        emblem = ch01_ministry_emblem(height=4.45)

        col_w = 6.55
        main_title = scaled_ar_label("وزارة الاقتصاد الرقمي", size=SIZE.main_title, color=C.CREAM, max_width=col_w, weight=BOLD)
        title_rule = divider(color=GOLD, width=float(main_title.width), stroke_width=2.8, opacity=0.90)
        subtitle = scaled_ar_label("خطوة نحو دولة رقمية حديثة", size=30, color=C.GOLD_LIGHT, max_width=col_w, weight=NORMAL)
        pillars = editorial_list(
            [(s, TEAL) for s in (
                "خدمات حكومية أسرع للمواطن",
                "ركائز متكاملة للاقتصاد الرقمي",
                "فرصة لمستقبل اقتصادي واعد",
            )],
            max_width=col_w, size=SIZE.body, item_buff=0.24, weight=NORMAL,
        )
        pb_half_w = (float(main_title.width) - 0.32) / 2.0
        pb_r_lbl = scaled_ar_label("الخدمات الرقمية", size=24, color=C.TEAL_LIGHT, max_width=pb_half_w, weight=NORMAL)
        from components.tokens import tag_ui_contrast
        pb_r_track = tag_ui_contrast(
            RoundedRectangle(width=pb_half_w, height=0.14, corner_radius=0.07, fill_color=C.SURFACE_ELEVATED, fill_opacity=0.82, stroke_color=TEAL, stroke_width=1.5),
            check_stroke=True,
        )
        pb_r_fill = RoundedRectangle(width=pb_half_w * 0.82, height=0.10, corner_radius=0.05, fill_color=TEAL, fill_opacity=0.94, stroke_width=0).align_to(pb_r_track, LEFT)
        pb_r_grp = rtl_stack(pb_r_lbl, VGroup(pb_r_track, pb_r_fill), buff=0.10, aligned_edge=RIGHT)
        pb_fulcrum = divider(color=GOLD, width=0.06, height=0.34, orientation="v", style="bar", opacity=1.0)
        pb_l_lbl = scaled_ar_label("العائد الاقتصادي", size=24, color=C.GOLD_LIGHT, max_width=pb_half_w, weight=NORMAL)
        pb_l_track = tag_ui_contrast(
            RoundedRectangle(width=pb_half_w, height=0.14, corner_radius=0.07, fill_color=C.SURFACE_ELEVATED, fill_opacity=0.82, stroke_color=GREEN, stroke_width=1.5),
            check_stroke=True,
        )
        pb_l_fill = RoundedRectangle(width=pb_half_w * 0.78, height=0.10, corner_radius=0.05, fill_color=GREEN, fill_opacity=0.94, stroke_width=0).align_to(pb_l_track, RIGHT)
        pb_l_grp = rtl_stack(pb_l_lbl, VGroup(pb_l_track, pb_l_fill), buff=0.10, aligned_edge=RIGHT)
        progress_bar = VGroup(pb_l_grp, pb_fulcrum, pb_r_grp).arrange(RIGHT, buff=0.10, aligned_edge=DOWN)
        progress_bar.right_label, progress_bar.right_track, progress_bar.right_fill = pb_r_lbl, pb_r_track, pb_r_fill
        progress_bar.left_label, progress_bar.left_track, progress_bar.left_fill = pb_l_lbl, pb_l_track, pb_l_fill
        progress_bar.fulcrum = pb_fulcrum

        title_rule.next_to(main_title, DOWN, buff=0.22, aligned_edge=RIGHT)
        subtitle.next_to(title_rule, DOWN, buff=0.30, aligned_edge=RIGHT)
        pillars.next_to(subtitle, DOWN, buff=0.32, aligned_edge=RIGHT)
        progress_bar.next_to(pillars, DOWN, buff=0.36, aligned_edge=RIGHT)

        left_col = Group(main_title, title_rule, subtitle, pillars, progress_bar)
        split = grid.speaker_split(emblem, left_col, portrait_side="RIGHT", buff=0.46, header_mob=None, gap=0.0, aligned_edge=None)
        return plate, main_title, (emblem, title_rule, subtitle, pillars, progress_bar, split)

    def construct(self):
        plate, main_title, (emblem, title_rule, subtitle, pillars, progress_bar, _split) = self.build()
        chunks = [emblem, main_title, title_rule, subtitle, pillars, progress_bar]

        def _animate(scene, _placed_head):
            if hasattr(scene, "cue_sound"):
                scene.cue_sound("hero_pop", label="S01Hook.frame1_impact", at=0.0)
            scene.add(plate)
            ensure_logo(scene)
            lock_2d_hud(scene, plate)
            cue_times = getattr(scene, "cue_times", {})
            frame1_rt = scene.dur("s01.plate", cap=0.50) if "s01.plate" in cue_times else 0.50
            hdr_rt = max(0.35, min(0.75, frame1_rt))
            reveal_text(scene, main_title, run_time=hdr_rt, plate_mob=plate, word_timestamps=cue_word_timestamps(scene, main_title, "s01.plate", hdr_rt))
            scene.play(pop_in(emblem, shift=UP * 0.16), Create(title_rule), pop_in(subtitle, shift=UP * 0.12), plate.animate.scale(1.03), run_time=frame1_rt, rate_func=ease_out_cubic)
            attach_fg_float(scene, emblem, amp=0.03, freq=1.4)

            rows = list(pillars.rows)
            for idx, (row_mob, cue_key) in enumerate(zip(rows, ("s01.iraq_pass", "s01.cloud", "s01.google_cloud"))):
                if cue_key in cue_times:
                    kb_wait(scene, plate, cue_key)
                    row_rt = scene.dur(cue_key, cap=0.65)
                else:
                    row_rt = 0.55
                anims = [pop_in(row_mob, shift=LEFT * 0.22)]
                if idx == len(rows) - 1:
                    anims.extend([
                        pop_in(progress_bar.right_label, shift=UP * 0.08),
                        pop_in(progress_bar.left_label, shift=UP * 0.08),
                        Create(progress_bar.right_track),
                        Create(progress_bar.left_track),
                        GrowFromEdge(progress_bar.right_fill, LEFT),
                        GrowFromEdge(progress_bar.left_fill, RIGHT),
                        GrowFromCenter(progress_bar.fulcrum),
                    ])
                scene.play(*anims, plate.animate.scale(1.008), run_time=max(0.35, row_rt), rate_func=ease_out_cubic)

            if "s01.loop" in cue_times:
                kb_wait(scene, plate, "s01.loop")
                loop_rt = scene.dur("s01.loop", cap=0.90)
            else:
                loop_rt = 0.85
            flash_rt = round(max(0.0, loop_rt) * 0.55, 3)
            indicate_rt = max(0.0, loop_rt - flash_rt)
            if hasattr(scene, "cue_sound"):
                scene.cue_sound("hero_pop", label="S01Hook.digital_opportunity")
            scene.play(ShowPassingFlash(title_rule.copy().set_color(C.CREAM), time_width=0.45), Flash(progress_bar.fulcrum.get_center(), color=GOLD, line_length=0.22, num_lines=10), plate.animate.scale(1.02), run_time=flash_rt, rate_func=ease_out_cubic)
            scene.play(Indicate(subtitle, scale_factor=1.04, color=GOLD), Indicate(progress_bar.fulcrum, scale_factor=1.18, color=GOLD), run_time=indicate_rt)
            lock_2d_hud(scene, *chunks)

        cine(
            self, plate, None, chunks, mode="custom", animate_fn=_animate, end_cue="s01.out",
            fg_motion=fg_pulse(progress_bar, base_opacity=0.88, amp=0.10),
        )


class S02NoLaw(ShotScene):
    """Legal foundation contrast: `590 قرار وزاري` and `76 قرار نيابي` with proportional
    animated bars, paired with concrete animated ministerial decree folio & missing statute."""

    PRIMARY_PLATE = "s02_nolaw_supreme_court.jpg"

    def build(self):
        plate = _plate(S02NoLaw.PRIMARY_PLATE, darken=0.20, tint=0.35)
        grid = rtl_grid()
        hdr = grid.header_zone("شنو سند الوزارة القانوني؟", accent=GOLD, title_size=SIZE.main_title)

        bar_w = 7.75
        primary_metric, _v1, _u1 = build_inline_metric_unit(
            CABINET_DECISION_AR, "قرار وزاري",
            value_size=74, unit_size=44, value_color=GOLD, unit_color=C.CREAM,
            value_weight=BOLD, unit_weight=NORMAL, unit_max_width=5.80, buff=0.38, enforce_min_size=False,
        )
        bar_590_track = rtl_bar_track(bar_w, 0.14, corner_radius=0.06)
        bar_590_fill = RoundedRectangle(width=bar_w * 0.93, height=0.14, corner_radius=0.06, fill_color=GOLD, fill_opacity=0.95, stroke_width=0).align_to(bar_590_track, RIGHT)
        bar_590 = VGroup(bar_590_track, bar_590_fill)

        secondary_metric, _v2, _u2 = build_inline_metric_unit(
            "76", "قرار نيابي",
            value_size=48, unit_size=32, value_color=C.TEAL_LIGHT, unit_color=C.TEXT_SOFT,
            value_weight=BOLD, unit_weight=NORMAL, unit_max_width=5.80, buff=0.34, enforce_min_size=False,
        )
        bar_76_track = rtl_bar_track(bar_w, 0.12, corner_radius=0.05)
        bar_76_fill = RoundedRectangle(width=bar_w * 0.17, height=0.12, corner_radius=0.05, fill_color=SKY, fill_opacity=0.95, stroke_width=0).align_to(bar_76_track, RIGHT)
        bar_76 = VGroup(bar_76_track, bar_76_fill)

        rule = divider(color=GOLD, width=bar_w, stroke_width=2.0, opacity=0.85)
        gap_right = scaled_ar_label("بلا قانون خاص", size=30, color=C.GOLD_LIGHT, max_width=3.60, bg=C.BG, weight=NORMAL)
        v_sep = divider(color=C.BORDER, height=0.64, orientation="v", stroke_width=2.5, opacity=0.80)
        gap_left = scaled_ar_label("بلا كلفة معلنة", size=30, color=C.GOLD_LIGHT, max_width=3.60, bg=C.BG, weight=NORMAL)
        gaps_row = VGroup(gap_left, v_sep, gap_right).arrange(RIGHT, buff=0.28)

        metrics_col = rtl_stack(primary_metric, bar_590, secondary_metric, bar_76, rule, gaps_row, buff=0.22, aligned_edge=RIGHT)
        legal_diagram = ch01_decree_vs_law_diagram()
        split = grid.split(
            legal_diagram,
            metrics_col,
            buff=0.36,
            header_mob=hdr,
            gap=0.16,
            equalize_heights=False,
            enforce_hierarchy=False,
            align_y_target=legal_diagram,
        )
        return plate, hdr, (primary_metric, bar_590, bar_590_fill, secondary_metric, bar_76, bar_76_fill, rule, gaps_row, legal_diagram, split)

    def construct(self):
        plate, hdr, (primary_metric, bar_590, bar_590_fill, secondary_metric, bar_76, bar_76_fill, rule, gaps_row, legal_diagram, _split) = self.build()
        chunks = [hdr, primary_metric, bar_590, secondary_metric, bar_76, rule, gaps_row, legal_diagram]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s02.doc")
            hdr_rt = max(0.35, scene.dur("s02.doc", cap=0.75))
            reveal_text(scene, hdr, run_time=hdr_rt, plate_mob=plate, word_timestamps=cue_word_timestamps(scene, hdr, "s02.doc", hdr_rt))
            scene.play(LaggedStart(*[GrowFromEdge(s, UP) for s in legal_diagram.sheets], lag_ratio=0.14), plate.animate.scale(1.03), run_time=hdr_rt, rate_func=ease_out_cubic)
            scene.play(GrowFromCenter(legal_diagram.seal), Flash(legal_diagram.seal.get_center(), color=GOLD, line_length=0.20, num_lines=8), run_time=0.40)

            kb_wait(scene, plate, "s02.hero")
            scene.play(pop_in(primary_metric, shift=UP * 0.16), GrowFromEdge(bar_590_fill, RIGHT), Create(legal_diagram.scale_arm), run_time=scene.dur("s02.hero", cap=0.80), rate_func=ease_out_cubic)
            scene.play(pop_in(secondary_metric, shift=UP * 0.14), GrowFromEdge(bar_76_fill, RIGHT), Rotate(legal_diagram.scale_arm, angle=-0.22, rate_func=ease_out_cubic), ShowPassingFlash(bar_590_fill.copy().set_color(C.CREAM), time_width=0.40), run_time=0.60)

            kb_wait(scene, plate, "s02.beat1")
            scene.play(Create(rule), Create(legal_diagram.connector), Create(legal_diagram.law_slot), Create(legal_diagram.warning_x), pop_in(gaps_row, shift=UP * 0.14), run_time=min(0.75, max(0.55, scene.dur("s02.beat1"))), rate_func=ease_out_cubic)

            kb_wait(scene, plate, "s02.beat2")
            scene.play(Indicate(primary_metric, scale_factor=1.05, color=GOLD), ShowPassingFlash(bar_76_fill.copy().set_color(C.CREAM), time_width=0.40), plate.animate.scale(1.015), run_time=min(0.70, max(0.45, scene.dur("s02.beat2"))), rate_func=ease_out_cubic)

            kb_wait(scene, plate, "s02.beat3")
            scene.play(Wiggle(legal_diagram.warning_x, scale_value=1.12, rotation_angle=0.08), Indicate(gaps_row, scale_factor=1.04, color=CORAL), plate.animate.scale(1.015), run_time=min(0.70, max(0.45, scene.dur("s02.beat3"))), rate_func=ease_out_cubic)
            lock_2d_hud(scene, plate, *chunks)

        cine(
            self, plate, None, chunks, mode="custom", begin_cue="s02.plate", end_cue="s02.out", animate_fn=_animate,
            fg_motion=fg_float_pulse(legal_diagram, bar_590, base_opacity=0.88, pulse_amp=0.10),
        )


class S03ExpansionCost(ShotScene):
    """Administrative expansion & operational cost framing: full-width 52pt header
    via `layout_portrait_shot`, enlarged 2:3 portrait of MP Hayam Al-Yasiri on RIGHT,
    and compact RTL editorial copy + explicitly labeled cost-vs-return indicator on LEFT."""

    PRIMARY_PLATE = "s03_pocket_baghdad_tigris.jpg"

    def build(self):
        plate = _plate(S03ExpansionCost.PRIMARY_PLATE, darken=0.36, tint=0.28)
        grid = rtl_grid()
        portrait = framed_portrait_clean("هيام الياسري", width=3.45, height=5.18, border=CORAL, border_width=10, focus=(0.5, 0.20))

        full_hdr_w = grid.safe_x - grid.LOGO_CLEAR_LEFT_X
        main_title = scaled_ar_label("كلفة التأسيس والتوسع", size=SIZE.main_title, color=C.CREAM, max_width=full_hdr_w, weight=BOLD)
        col_w = 7.15
        speaker_name = scaled_ar_label("هيام الياسري", size=30, color=C.CREAM, max_width=col_w, weight=BOLD)
        speaker_role = scaled_ar_label("نائبة ووزيرة اتصالات سابقة", size=24, color=C.GOLD_LIGHT, max_width=col_w, weight=NORMAL)
        speaker_block = rtl_stack(speaker_name, speaker_role, buff=0.10, aligned_edge=RIGHT)
        points = editorial_list(
            [(s, CORAL) for s in (
                "تأسيس أقسام ومناصب إدارية جديدة",
                "أثر الرسوم المقترحة على كلفة التوصيل",
                "موازنة الكلفة التشغيلية مع العائد",
            )],
            max_width=col_w, size=SIZE.body, item_buff=0.20, weight=NORMAL,
        )
        raw_cost = ch01_cost_vs_service_visual(width=col_w)
        lbl_expand = scaled_ar_label("توسع إداري", size=24, color=C.GOLD_LIGHT, max_width=2.10, weight=NORMAL)
        lbl_balance = scaled_ar_label("كلفة مقابل عائد", size=24, color=C.TEAL_LIGHT, max_width=2.60, weight=NORMAL)
        lbl_expand.next_to(raw_cost.pillars, DOWN, buff=0.22)
        lbl_balance.next_to(raw_cost.meter_pivot, DOWN, buff=0.22)
        cost_visual = VGroup(raw_cost, lbl_expand, lbl_balance)
        cost_visual.pillars = raw_cost.pillars
        cost_visual.flow_rail = raw_cost.flow_rail
        cost_visual.chevrons = raw_cost.chevrons
        cost_visual.meter_cost_fill = raw_cost.meter_cost_fill
        cost_visual.meter_return_fill = raw_cost.meter_return_fill
        cost_visual.meter_pivot = raw_cost.meter_pivot

        secondary_block = rtl_stack(speaker_block, points, cost_visual, buff=0.30, aligned_edge=RIGHT)
        title_group, secondary_block = layout_portrait_shot(
            grid, portrait, main_title, secondary_block,
            accent=CORAL, portrait_gap=0.45, header_gap=0.22,
        )
        title_rule = title_group[1]
        return plate, main_title, (title_rule, speaker_name, speaker_role, points, cost_visual, portrait, title_group)

    def construct(self):
        plate, main_title, (title_rule, speaker_name, speaker_role, points, cost_visual, portrait, _title_group) = self.build()
        chunks = [portrait, main_title, title_rule, speaker_name, speaker_role, points, cost_visual]

        def _animate(scene, _placed_head):
            ensure_logo(scene)
            kb_wait(scene, plate, "s03.q")
            hdr_rt = max(0.35, scene.dur("s03.q", cap=0.90))
            reveal_text(scene, main_title, run_time=hdr_rt, plate_mob=plate, word_timestamps=cue_word_timestamps(scene, main_title, "s03.q", hdr_rt))
            scene.play(Create(title_rule), pop_in(portrait, shift=UP * 0.16), pop_in(speaker_name, shift=UP * 0.12), pop_in(speaker_role, shift=UP * 0.10), plate.animate.scale(1.04), run_time=scene.dur("s03.q", cap=1.0), rate_func=ease_out_cubic)
            kb_wait(scene, plate, "s03.lab")
            scene.play(LaggedStart(*[pop_in(r, shift=LEFT * 0.22) for r in points.rows], lag_ratio=0.18), LaggedStart(*[GrowFromEdge(p, DOWN) for p in cost_visual.pillars], lag_ratio=0.16), Create(cost_visual.flow_rail), GrowFromEdge(cost_visual.meter_cost_fill, RIGHT), GrowFromEdge(cost_visual.meter_return_fill, LEFT), GrowFromCenter(cost_visual.meter_pivot), pop_in(cost_visual[1], shift=UP * 0.08), pop_in(cost_visual[2], shift=UP * 0.08), run_time=scene.dur("s03.lab", cap=0.95), rate_func=ease_out_cubic)
            scene.play(LaggedStart(*[GrowFromCenter(c) for c in reversed(cost_visual.chevrons)], lag_ratio=0.12), ShowPassingFlash(cost_visual.flow_rail.copy().set_color(C.CREAM), time_width=0.45), Indicate(cost_visual.pillars[-1], scale_factor=1.12, color=CORAL), plate.animate.scale(1.02), run_time=0.65)
            scene.play(LaggedStart(*[Indicate(c, scale_factor=1.22, color=C.CREAM) for c in reversed(cost_visual.chevrons)], lag_ratio=0.12), Indicate(cost_visual.meter_pivot, scale_factor=1.18, color=GOLD), run_time=0.55)
            lock_2d_hud(scene, plate, *chunks)

        def _s03_motion(scene):
            attach_fg_float(scene, cost_visual[0], amp=0.028, freq=1.4)
            attach_fg_pulse(scene, cost_visual.meter_pivot, base_opacity=0.88, amp=0.10, freq=2.2, scale_amp=0.05)
            attach_fg_pulse(scene, cost_visual.pillars[-1], base_opacity=0.88, amp=0.12, freq=1.9, phase=1.0)
            pkts = attach_fg_flow_packets(scene, cost_visual.flow_rail, color=GOLD, count=3, radius=0.048, speed=0.55)
            scene.add(pkts)
            return pkts

        cine(
            self, plate, None, chunks, mode="custom", begin_cue="s03.plate", end_cue="s03.out",
            animate_fn=_animate, hud_mobs=chunks, fg_motion=_s03_motion,
        )


class S04SecondAfterOil(ShotScene):
    """Minister's 'second after oil' revenue claim: full-width 52pt header via
    `layout_portrait_shot`, enlarged 2:3 portrait of Mohammed Al-Daraji on RIGHT,
    and compact RTL copy + labeled oil-to-digital transition chart on LEFT."""

    PRIMARY_PLATE = "s04_dollar_central_bank_baghdad.jpg"

    def build(self):
        plate = _plate(S04SecondAfterOil.PRIMARY_PLATE, darken=0.26, tint=0.32)
        grid = rtl_grid()
        portrait = framed_portrait_clean("محمد صاحب الدراجي", width=3.45, height=5.18, border=GOLD, border_width=10, focus=(0.5, 0.22))

        full_hdr_w = grid.safe_x - grid.LOGO_CLEAR_LEFT_X
        main_title = scaled_ar_label("هل تكون الثانية بعد النفط؟", size=SIZE.main_title, color=C.CREAM, max_width=full_hdr_w, weight=BOLD)
        col_w = 7.15
        speaker_name = scaled_ar_label("محمد صاحب الدراجي", size=30, color=C.CREAM, max_width=col_w, weight=BOLD)
        speaker_role = scaled_ar_label("وزير الاقتصاد الرقمي", size=24, color=C.GOLD_LIGHT, max_width=col_w, weight=NORMAL)
        speaker_block = rtl_stack(speaker_name, speaker_role, buff=0.10, aligned_edge=RIGHT)
        tests_list = editorial_list(
            [(s, GOLD) for s in (
                "مقارنة العائد المعلن بحجم الموازنة",
                "التحقق من السند القانوني للوزارة",
                "قياس الأثر الفعلي في خدمات المواطن",
            )],
            max_width=col_w, size=SIZE.body, item_buff=0.20, weight=NORMAL,
        )
        raw_chart = ch01_revenue_transition_chart(width=col_w)
        lbl_oil = scaled_ar_label("النفط", size=28, color=C.GOLD_LIGHT, max_width=1.40, weight=NORMAL)
        lbl_dig = scaled_ar_label("الاقتصاد الرقمي", size=24, color=C.TEAL_LIGHT, max_width=2.60, weight=NORMAL)
        lbl_oil.next_to(raw_chart.oil_pillar, DOWN, buff=0.22)
        lbl_dig.next_to(raw_chart.growth_bars, DOWN, buff=0.22)
        revenue_chart = VGroup(raw_chart, lbl_oil, lbl_dig)
        revenue_chart.oil_pillar = raw_chart.oil_pillar
        revenue_chart.flow_rail = raw_chart.flow_rail
        revenue_chart.chevrons = raw_chart.chevrons
        revenue_chart.growth_bars = raw_chart.growth_bars
        revenue_chart.trendline = raw_chart.trendline
        revenue_chart.trend_tip = raw_chart.trend_tip

        secondary_block = rtl_stack(speaker_block, tests_list, revenue_chart, buff=0.30, aligned_edge=RIGHT)
        title_group, secondary_block = layout_portrait_shot(
            grid, portrait, main_title, secondary_block,
            accent=GOLD, portrait_gap=0.45, header_gap=0.22,
        )
        title_rule = title_group[1]
        return plate, main_title, (title_rule, speaker_name, speaker_role, tests_list, revenue_chart, portrait, title_group)

    def construct(self):
        plate, main_title, (title_rule, speaker_name, speaker_role, tests_list, revenue_chart, portrait, _title_group) = self.build()
        chunks = [portrait, main_title, title_rule, speaker_name, speaker_role, tests_list, revenue_chart]

        def _animate(scene, _placed_head):
            ensure_logo(scene)
            kb_wait(scene, plate, "s04.hero")
            hdr_rt = max(0.35, scene.dur("s04.hero", cap=0.90))
            reveal_text(scene, main_title, run_time=hdr_rt, plate_mob=plate, word_timestamps=cue_word_timestamps(scene, main_title, "s04.hero", hdr_rt))
            scene.play(Create(title_rule), pop_in(portrait, shift=UP * 0.16), pop_in(speaker_name, shift=UP * 0.12), pop_in(speaker_role, shift=UP * 0.10), plate.animate.scale(1.04), run_time=scene.dur("s04.hero", cap=1.0), rate_func=ease_out_cubic)
            kb_wait(scene, plate, "s04.unit")
            scene.play(LaggedStart(*[pop_in(r, shift=LEFT * 0.22) for r in tests_list.rows], lag_ratio=0.18), GrowFromEdge(revenue_chart.oil_pillar, DOWN), Create(revenue_chart.flow_rail), LaggedStart(*[GrowFromEdge(b, DOWN) for b in revenue_chart.growth_bars], lag_ratio=0.14), pop_in(revenue_chart[1], shift=UP * 0.08), pop_in(revenue_chart[2], shift=UP * 0.08), run_time=scene.dur("s04.unit", cap=0.95), rate_func=ease_out_cubic)
            scene.play(Create(revenue_chart.trendline), LaggedStart(*[GrowFromCenter(c) for c in reversed(revenue_chart.chevrons)], lag_ratio=0.14), ShowPassingFlash(revenue_chart.flow_rail.copy().set_color(C.CREAM), time_width=0.45), plate.animate.scale(1.02), run_time=0.65, rate_func=ease_out_cubic)
            scene.play(LaggedStart(*[Indicate(r.marker, scale_factor=1.22, color=GOLD) for r in tests_list.rows], lag_ratio=0.14), Flash(revenue_chart.trend_tip.get_center(), color=GREEN, line_length=0.20, num_lines=8), ShowPassingFlash(revenue_chart.flow_rail.copy().set_color(TEAL), time_width=0.45), run_time=0.60)
            lock_2d_hud(scene, plate, *chunks)

        def _s04_motion(scene):
            attach_fg_float(scene, revenue_chart[0], amp=0.028, freq=1.4)
            attach_fg_pulse(scene, revenue_chart.trend_tip, base_opacity=0.88, amp=0.12, freq=2.2, scale_amp=0.08)
            attach_fg_pulse(scene, revenue_chart.oil_pillar, base_opacity=0.88, amp=0.10, freq=1.8, phase=1.1)
            pkts = attach_fg_flow_packets(scene, revenue_chart.flow_rail, color=TEAL, count=3, radius=0.048, speed=0.55)
            scene.add(pkts)
            return pkts

        cine(
            self, plate, None, chunks, mode="custom", begin_cue="s04.plate", end_cue="s04.out",
            animate_fn=_animate, hud_mobs=chunks, fg_motion=_s04_motion,
        )


class S05Gtmi(ShotScene):
    """World Bank GTMI 2025 benchmark via full-frame animated speedometer gauges:
    Iraq hero gauge (46.42) explicitly labeled «العراق» on RIGHT, paired with
    Saudi Arabia (99.64) and Jordan (91.40) gauges on LEFT."""

    def build(self):
        plate = _ROOT_PLATES.plate(
            "s05_gtmi_datacenter_racks.jpg", darken=0.58, tint=0.45, blur=8,
            scrims=(("top", 0.90, 0.46), ("bottom", 0.90, 0.52)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone("مؤشر النضج: العراق وجيرانه", accent=GOLD, title_size=SIZE.main_title)
        body_gap = 0.22
        _x0, _x1, y0, y1 = grid.body_bounds(header_mob=hdr, gap=body_gap)
        body_h = y1 - y0

        iraq_gauge = speedometer_gauge(
            GTMI_IRAQ_SCORE, label=CH01_IRAQ_GAUGE_LABEL, max_value=100.0,
            value_text=f"{GTMI_IRAQ_SCORE:.2f}", is_percent=False, size="hero",
            radius=2.05, arc_span_deg=210.0, color=GOLD,
            value_size=74, value_weight=BOLD, label_size=SIZE.subhead, label_weight=NORMAL, label_buff=0.22,
        )
        neighbor_cfg = {
            "label": None, "max_value": 100.0, "is_percent": False, "size": "compact",
            "radius": 1.22, "arc_span_deg": 200.0, "value_size": 46, "value_weight": BOLD,
        }
        saudi_gauge = speedometer_gauge(GTMI_SAUDI_SCORE, value_text=GTMI_SAUDI_SCORE_AR, color=C.TEAL_LIGHT, **neighbor_cfg)
        jordan_gauge = speedometer_gauge(GTMI_JORDAN_SCORE, value_text=GTMI_JORDAN_SCORE_AR, color=C.TEXT_LAVENDER, **neighbor_cfg)

        peer_v_gap = max(0.32, (body_h - float(saudi_gauge.height) - float(jordan_gauge.height)) / 3.0)
        gauges_col = Group(saudi_gauge, jordan_gauge).arrange(DOWN, buff=peer_v_gap)
        saudi_lbl = scaled_ar_label("السعودية", size=38, color=C.CREAM, max_width=2.60, bg=C.BG, weight=BOLD)
        jordan_lbl = scaled_ar_label("الأردن", size=38, color=C.CREAM, max_width=2.60, bg=C.BG, weight=BOLD)
        saudi_lbl.next_to(saudi_gauge, RIGHT, buff=0.42)
        jordan_lbl.next_to(jordan_gauge, RIGHT, buff=0.42).match_x(saudi_lbl)

        left_col = Group(gauges_col, saudi_lbl, jordan_lbl)
        grid.place_in_body(iraq_gauge, header_mob=hdr, gap=body_gap, align="RIGHT", valign="CENTER")
        grid.place_in_body(left_col, header_mob=hdr, gap=body_gap, align="LEFT", valign="CENTER")
        return plate, hdr, (iraq_gauge, saudi_gauge, jordan_gauge, saudi_lbl, jordan_lbl)

    def construct(self):
        plate, hdr, (iraq_gauge, saudi_gauge, jordan_gauge, saudi_lbl, jordan_lbl) = self.build()
        chunks = [hdr, iraq_gauge, saudi_gauge, jordan_gauge, saudi_lbl, jordan_lbl]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s05.iraq.name")
            hdr_rt = min(0.85, max(0.65, scene.dur("s05.iraq.name")))
            reveal_text(scene, hdr, run_time=hdr_rt, plate_mob=plate, word_timestamps=cue_word_timestamps(scene, hdr, "s05.iraq.name", hdr_rt))
            scene.play(pop_in(iraq_gauge, shift=UP * 0.14), LaggedStart(*[Indicate(t, scale_factor=1.30, color=GOLD) for t in iraq_gauge.ticks], lag_ratio=0.06), plate.animate.scale(1.03), run_time=hdr_rt)
            kb_wait(scene, plate, "s05.iraq.value")
            scene.play(animate_speedometer_gauge(iraq_gauge, run_time=1.15), pop_in(saudi_gauge, shift=UP * 0.14), pop_in(saudi_lbl, shift=LEFT * 0.14), pop_in(jordan_gauge, shift=UP * 0.14), pop_in(jordan_lbl, shift=LEFT * 0.14), run_time=scene.dur("s05.iraq.value", cap=1.25))
            scene.play(animate_speedometer_gauge(saudi_gauge, run_time=0.90), animate_speedometer_gauge(jordan_gauge, run_time=0.90), Indicate(iraq_gauge.readout, scale_factor=1.10, color=C.GOLD_LIGHT), run_time=0.90)

            base_frac = iraq_gauge.target_fraction
            def _live_tremor(mob, alpha: float):
                mob.set_fraction(base_frac + 0.012 * math.sin(alpha * 2.0 * PI) * (1.0 - alpha))

            scene.play(UpdateFromAlphaFunc(iraq_gauge, _live_tremor), Indicate(saudi_gauge.readout, scale_factor=1.10, color=GREEN), Indicate(jordan_gauge.readout, scale_factor=1.10, color=SKY), Indicate(iraq_gauge.hub, scale_factor=1.12, color=GOLD), plate.animate.scale(1.02), run_time=0.70, rate_func=smooth)
            iraq_gauge.set_fraction(base_frac)
            lock_2d_hud(scene, plate, *chunks)

        cine(
            self, plate, None, chunks, mode="custom", begin_cue="s05.plate", end_cue="s05.out",
            animate_fn=_animate, hud_mobs=chunks,
            fg_motion=[*fg_float(iraq_gauge), *fg_float(saudi_gauge, amp=0.025, phase=1.1), *fg_float(jordan_gauge, amp=0.025, phase=2.2)],
        )


class S06Title(ShotScene):
    """Mesopotamia-to-Digital Bridge anchored to «وزارة الاقتصاد الرقمي»: preserves the
    authentic `cuneiform.jpg` / `cpu_processor.jpg` split background plate while adding
    a concrete 3D institutional bridge architecture and >= 3 sustained foreground motion
    layers filling the 80% safe area."""

    def build(self):
        # CRITICAL: preserve cuneiform.jpg + cpu_processor.jpg background plate untouched
        plate = _ROOT_PLATES.split_rel(
            "cuneiform.jpg", "cpu_processor.jpg",
            darken=0.42, tint=0.18, seam=0.50,
            rfocus=(0.50, 0.54), lfocus=(0.48, 0.52),
            rzoom=1.24, lzoom=1.04, rsat=1.08, lsat=1.25,
            scrims=(("top", 0.34, 0.18), ("bottom", 0.96, 0.48)),
        )
        grid = rtl_grid()

        arch = ch01_s06_institutional_bridge(safe_width=SAFE_CONTENT_WIDTH)
        eyebrow = scaled_ar_label("وزارة الاقتصاد الرقمي", size=32, color=C.GOLD_LIGHT, max_width=SAFE_CONTENT_WIDTH, weight=BOLD)
        horizon_rail = divider(color=GOLD, width=SAFE_CONTENT_WIDTH * 0.84, stroke_width=2.8, opacity=0.90)
        tagline = ar_title(
            "حيث بدأت الكتابة، تبدأ الدولة الرقمية",
            size=52, color=C.CREAM, max_width=SAFE_CONTENT_WIDTH,
            alignment="CENTER", max_lines=1, strict_single_line=True,
        )
        title_block = rtl_stack(eyebrow, horizon_rail, tagline, buff=0.20, aligned_edge=ORIGIN)
        title_block.next_to(arch, DOWN, buff=0.38).match_x(arch)

        composition = Group(arch, title_block)
        grid.place_in_body(composition, header_mob=None, align="CENTER", valign="CENTER")
        return plate, tagline, (arch, eyebrow, horizon_rail)

    def construct(self):
        plate, tagline, (arch, eyebrow, horizon_rail) = self.build()
        chunks = [arch, eyebrow, horizon_rail, tagline]
        hud_2d = [eyebrow, horizon_rail, tagline]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s06.clay")
            eb_rt = max(0.35, scene.dur("s06.clay", cap=0.90))
            reveal_text(scene, eyebrow, run_time=eb_rt, plate_mob=plate, word_timestamps=cue_word_timestamps(scene, eyebrow, "s06.clay", eb_rt))
            scene.play(
                pop_in(arch.right_wing, shift=UP * 0.22),
                pop_in(arch.pedestal, shift=UP * 0.16),
                pop_in(arch.emblem, shift=UP * 0.18),
                plate.animate.scale(1.02),
                run_time=min(0.65, eb_rt),
                rate_func=ease_out_cubic,
            )
            kb_wait(scene, plate, "s06.now")
            tag_rt = max(0.35, scene.dur("s06.now", cap=0.95))
            reveal_text(scene, tagline, run_time=tag_rt, plate_mob=plate, word_timestamps=cue_word_timestamps(scene, tagline, "s06.now", tag_rt))
            scene.play(
                pop_in(arch.left_wing, shift=UP * 0.22),
                Create(arch.bridge_rail),
                LaggedStart(*[GrowFromCenter(n) for n in arch.nodes], lag_ratio=0.14),
                pop_in(arch.chips, shift=UP * 0.10),
                Create(horizon_rail),
                plate.animate.scale(1.02),
                run_time=min(0.65, tag_rt),
                rate_func=ease_out_cubic,
            )
            scene.play(
                ShowPassingFlash(arch.bridge_rail.copy().set_color(C.CREAM), time_width=0.45),
                ShowPassingFlash(horizon_rail.copy().set_color(C.TEAL_LIGHT), time_width=0.50),
                Indicate(arch.emblem, scale_factor=1.05, color=GOLD),
                Indicate(tagline, scale_factor=1.03, color=C.GOLD_LIGHT),
                plate.animate.scale(1.02),
                run_time=0.65,
                rate_func=smooth,
            )
            lock_2d_hud(scene, plate, *hud_2d)

        def _s06_motion(scene):
            attach_fg_float(scene, arch.emblem, amp=0.032, freq=1.35)
            attach_fg_float(scene, arch.right_wing, amp=0.024, freq=1.25, phase=0.8)
            attach_fg_float(scene, arch.left_wing, amp=0.024, freq=1.25, phase=1.8)
            attach_fg_pulse(scene, horizon_rail, base_opacity=0.88, amp=0.10, freq=1.8)
            attach_fg_pulse(scene, arch.chips, base_opacity=0.88, amp=0.10, freq=2.2)
            bridge_pkts = attach_fg_flow_packets(scene, arch.bridge_rail, color=GOLD, count=4, radius=0.055, speed=0.42)
            flow_pkts = attach_fg_flow_packets(scene, horizon_rail, color=C.TEAL_LIGHT, count=3, radius=0.045, speed=0.48)
            scene.add(bridge_pkts, flow_pkts)
            return VGroup(bridge_pkts, flow_pkts)

        cine(
            self, plate, None, chunks, mode="custom", begin_cue="s06.plate", end_cue="s06.out",
            animate_fn=_animate, hud_mobs=hud_2d, fg_motion=_s06_motion,
        )


class S07NameShrink(ShotScene):
    """Boxless side-by-side comparison pairing the 3D institutional charter on RIGHT
    with parliament-vote vs official-website mandate scope on LEFT."""

    def build(self):
        plate = _plate("ziggurat_first.jpg", darken=0.20, tint=0.36)
        grid = rtl_grid()
        hdr = grid.header_zone("ليش اختصروا اسم الوزارة؟", accent=CORAL, title_size=SIZE.main_title)
        charter = ch01_institutional_charter_3d()

        col_w = 6.95
        parl_head = ar_title("تصويت البرلمان", size=SIZE.card_title, color=C.TEAL_LIGHT, max_width=col_w, alignment="RIGHT", max_lines=1, strict_single_line=True, weight=BOLD)
        parl_rule = divider(color=TEAL, width=col_w, stroke_width=3.0, opacity=0.88)
        parl_l1 = scaled_ar_label("الاقتصاد الرقمي والحوكمة", size=28, color=C.CREAM, max_width=col_w, bg=C.BG, weight=NORMAL)
        parl_l2 = scaled_ar_label("والعلوم والتكنولوجيا", size=28, color=C.TEAL_LIGHT, max_width=col_w, bg=C.BG, weight=NORMAL)
        parl_block = rtl_stack(parl_head, parl_rule, parl_l1, parl_l2, buff=0.20, aligned_edge=RIGHT)
        parl_rail = Rectangle(width=0.085, height=float(parl_block.height), fill_color=_ui_color(TEAL, C.BG), fill_opacity=0.92, stroke_width=0)
        parl_col = rtl_row(parl_rail, parl_block, buff=0.22, aligned_edge=UP)

        site_head = ar_title("الموقع الرسمي", size=SIZE.card_title, color=C.CREAM, max_width=col_w, alignment="RIGHT", max_lines=1, strict_single_line=True, weight=BOLD)
        site_rule = divider(color=CORAL, width=col_w, stroke_width=3.0, opacity=0.88)
        site_l1 = scaled_ar_label("وزارة الاقتصاد الرقمي", size=28, color=C.CREAM, max_width=col_w, bg=C.BG, weight=NORMAL)
        site_l2 = scaled_ar_label("حذف «العلوم والتكنولوجيا» من الاسم", size=28, color=C.GOLD_LIGHT, max_width=col_w, bg=C.BG, weight=NORMAL)
        site_block = rtl_stack(site_head, site_rule, site_l1, site_l2, buff=0.20, aligned_edge=RIGHT)
        site_rail = Rectangle(width=0.085, height=float(site_block.height), fill_color=_ui_color(CORAL, C.BG), fill_opacity=0.92, stroke_width=0)
        site_col = rtl_row(site_rail, site_block, buff=0.22, aligned_edge=UP)

        left_col = rtl_stack(parl_col, site_col, buff=0.46, aligned_edge=RIGHT)
        split_page = grid.split(charter, left_col, buff=0.52, header_mob=hdr, gap=0.22, equalize_heights=False, enforce_hierarchy=False, align_y_target=charter)
        return plate, hdr, (charter, parl_col, parl_rule, site_col, site_rule, site_l2, split_page)

    def construct(self):
        plate, hdr, (charter, parl_col, parl_rule, site_col, site_rule, site_l2, _split_page) = self.build()
        chunks = [hdr, charter, parl_col, site_col]
        hud_2d = [hdr, parl_col, site_col]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s07.keep")
            hdr_rt = max(0.35, scene.dur("s07.keep", cap=0.95))
            reveal_text(scene, hdr, run_time=hdr_rt, plate_mob=plate, word_timestamps=cue_word_timestamps(scene, hdr, "s07.keep", hdr_rt))
            scene.play(pop_in(charter, shift=UP * 0.16), pop_in(parl_col, shift=LEFT * 0.18), Create(parl_rule), run_time=scene.dur("s07.keep", cap=1.0), rate_func=ease_out_cubic)
            kb_wait(scene, plate, "s07.drop1")
            scene.play(pop_in(site_col, shift=LEFT * 0.18), Create(site_rule), LaggedStart(*[Indicate(m, scale_factor=1.12, color=CORAL) for m in charter.redacted_marks], lag_ratio=0.18), run_time=scene.dur("s07.drop1", cap=0.95), rate_func=ease_out_cubic)
            kb_wait(scene, plate, "s07.q")
            scene.play(LaggedStart(*[Wiggle(m, scale_value=1.14, rotation_angle=0.08) for m in charter.redacted_marks], lag_ratio=0.16), Circumscribe(site_l2, color=CORAL, fade_out=True), Indicate(charter.seal, scale_factor=1.14, color=GOLD), plate.animate.scale(1.04), run_time=scene.dur("s07.q", cap=0.85))
            lock_2d_hud(scene, plate, *hud_2d)

        cine(
            self, plate, None, chunks, mode="custom", begin_cue="s07.plate", end_cue="s07.out",
            animate_fn=_animate, hud_mobs=hud_2d,
            fg_motion=fg_float_pulse(charter, charter.seal, amp=0.04, freq=1.35, base_opacity=0.88, pulse_amp=0.12),
        )


class S08FourGoals(ShotScene):
    """Institutional 4-column RTL editorial layout for the Ministry's four strategic
    goals with 4 bespoke dark-glass visuals above a unified golden data bus."""

    def build(self):
        plate = _plate("ch08_10/archive_shelves.jpg", darken=0.22, tint=0.38)
        grid = rtl_grid()
        hdr = grid.header_zone("أهداف الوزارة الأربعة", accent=GOLD, title_size=SIZE.main_title)
        colonnade = ch01_build_four_goals_colonnade(grid, hdr)
        return plate, hdr, colonnade

    def construct(self):
        plate, hdr, (cols, headers, visuals, v_dividers, bus_grp, bus_rail, synth_strip) = self.build()
        c1, c2, c3, c4 = cols
        chunks = [hdr, c1, c2, c3, c4, v_dividers, bus_grp, synth_strip]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s08.citizen")
            hdr_rt = max(0.35, scene.dur("s08.citizen", cap=0.95))
            reveal_text(scene, hdr, run_time=hdr_rt, plate_mob=plate, word_timestamps=cue_word_timestamps(scene, hdr, "s08.citizen", hdr_rt))
            scene.play(pop_in(headers[0], shift=LEFT * 0.16), pop_in(visuals[0], shift=UP * 0.18), pop_in(headers[1], shift=LEFT * 0.16), pop_in(visuals[1], shift=UP * 0.18), Create(v_dividers[0]), plate.animate.scale(1.03), run_time=scene.dur("s08.citizen", cap=1.0), rate_func=ease_out_cubic)
            kb_wait(scene, plate, "s08.path")
            scene.play(Create(v_dividers[1]), pop_in(headers[2], shift=LEFT * 0.16), pop_in(visuals[2], shift=UP * 0.18), Create(v_dividers[2]), pop_in(headers[3], shift=LEFT * 0.16), pop_in(visuals[3], shift=UP * 0.18), Create(bus_grp), pop_in(synth_strip, shift=UP * 0.12), run_time=scene.dur("s08.path", cap=1.1), rate_func=ease_out_cubic)
            kb_wait(scene, plate, "s08.door")
            scene.play(ShowPassingFlash(bus_rail.copy().set_color(C.CREAM), time_width=0.45), LaggedStart(*[Indicate(h.num, scale_factor=1.10, color=GOLD) for h in headers], lag_ratio=0.14), LaggedStart(*[Indicate(v.glow_target, scale_factor=1.08, color=C.GOLD_LIGHT) for v in visuals], lag_ratio=0.14), run_time=scene.dur("s08.door", cap=1.1))
            lock_2d_hud(scene, plate, *chunks)

        def _s08_motion(scene):
            for idx, vis in enumerate(visuals):
                attach_fg_float(scene, vis, amp=0.022, freq=1.35, phase=idx * 0.8)
                attach_fg_pulse(scene, vis.glow_target, base_opacity=0.88, amp=0.12, freq=1.9, phase=idx * 0.7)
            pkts = attach_fg_flow_packets(scene, bus_rail, color=GOLD, count=4, radius=0.06, speed=0.42)
            scene.add(pkts)
            return pkts

        cine(
            self, plate, None, chunks, mode="custom", begin_cue="s08.plate", end_cue="s08.out",
            animate_fn=_animate, hud_mobs=chunks, fg_motion=_s08_motion,
        )


__all__ = [
    "S01Hook",
    "S02NoLaw",
    "S03ExpansionCost",
    "S04SecondAfterOil",
    "S05Gtmi",
    "S06Title",
    "S07NameShrink",
    "S08FourGoals",
    "cue_word_timestamps",
]
