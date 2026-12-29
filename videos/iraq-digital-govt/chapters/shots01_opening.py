"""Chapter 1 (S01–S08) — Ground-up Animated RTL Documentary Rebuild.

Every shot is composed cleanly from scratch on `RTLGrid` within strict 10% margins /
80% safe content width (`SAFE_CONTENT_WIDTH = 11.38`, `SIDE_MARGIN = 1.42`), pairing
concrete visual objects with continuous, multi-layered Manim animations throughout
every shot duration (zero text-only slides):
- `S01Hook`: Animated Ministry digital-governance hub (MODEG emblem + rotating orbital
  telemetry rings + live data conduits + ziggurat plinth + digital progress momentum bar)
- `S02NoLaw`: Exact dual-color single-baseline `590 قرار وزاري` / `76 قرار نيابي`
  paired with animated stacked ministerial decree folios, stamping seal, tilting
  executive balance beam, proportional bars, and dashed hollow missing-law gap
- `S03Pocket`: Commanding enlarged 2:3 portrait of Hayam Al-Yasiri on RIGHT + refined
  institutional typography hierarchy and animated cost-vs-service balance meter on LEFT
- `S04Dollar`: Commanding enlarged 2:3 portrait of Mohammed Al-Daraji on RIGHT + refined
  institutional typography hierarchy and animated oil-to-digital revenue transition chart on LEFT
- `S05Gtmi`: Full-frame animated speedometer gauges with igniting ticks, sweeping
  needles, live micro-oscillation, equal-column neighbor gauges, and centered RTL labels
- `S06Title`: Seamless 4K Babylonian cuneiform clay tablet (RIGHT) into CPU processor
  (LEFT) composite with animated luminous seam, cuneiform wedges, and flowing PCB
  circuit light pulses above the exact 10% bottom safe margin tagline
- `S07NameShrink`: Box-free split-page with crisp center gold divider AND animated
  4-pillar-to-2-pillar scope-contraction geometry with crossing arrow and ghost slashes
"""
from __future__ import annotations

import math
from functools import partial

from episode_facts import CABINET_DECISION_AR, GTMI_IRAQ_SCORE
from manim import (
    DEGREES,
    DOWN,
    LEFT,
    ORIGIN,
    PI,
    RIGHT,
    UP,
    Arc,
    Circle,
    Circumscribe,
    Create,
    CubicBezier,
    Cylinder,
    DashedLine,
    DashedVMobject,
    Dot,
    Flash,
    Group,
    GrowFromCenter,
    GrowFromEdge,
    Indicate,
    LaggedStart,
    Line,
    Polygon,
    Prism,
    Rectangle,
    RegularPolygon,
    Rotate,
    RoundedRectangle,
    ShowPassingFlash,
    UpdateFromAlphaFunc,
    VGroup,
    Wiggle,
)
from manim.utils.rate_functions import ease_out_cubic, linear, smooth

from chapters._helpers import (
    ChapterPlateEngine,
    ar_bullets,
    ar_title,
    chapter_plate,
    cue_word_timestamps,
    framed_portrait_clean,
    kpi_row_rtl,
    lock_2d_hud,
    rtl_grid,
    rtl_row,
    rtl_stack,
)
from components import ShotScene
from components.arabic import _ar_single_line, pop_in
from components.badges import build_inline_metric_unit, divider, fit_arabic_text
from components.charts import animate_speedometer_gauge, speedometer_gauge
from components.layout import direct_icon
from components.shot_helpers import cine, kb_wait
from components.tokens import C, SAFE_CONTENT_WIDTH, text_color as _text_color, ui_color as _ui_color
from pipeline.common import CORAL, GOLD, GREEN, SKY, TEAL, ensure_logo, store_shot

_plate = partial(chapter_plate, engine=None)
_ROOT_PLATES = ChapterPlateEngine("", cache_subdir="graded", center_mode=False)


def _portrait_ar_line(
    text: str,
    *,
    size: float,
    color: str = C.CREAM,
    max_width: float = 6.90,
    bg: str = C.BG,
):
    """Render a crisp, strict single-line right-aligned RTL Arabic line at an exact
    editorial hierarchy point size (without clamping secondary text up to 38pt)."""
    raw = " ".join(str(text).split()).strip()
    if not raw or "\n" in raw:
        raise ValueError(f"Expected single-line Arabic text, got {text!r}")
    fg = _text_color(color, bg)
    mob = _ar_single_line(raw, float(size), fg, allow_latin=False, keep_diacritics=False, kw={})
    if max_width > 0 and float(mob.width) > float(max_width):
        scale = float(max_width) / float(mob.width)
        mob.scale(scale)
        mob._effective_font_size = float(size) * scale
    return mob


def _portrait_points(
    items: list[str],
    *,
    size: float = 24,
    color: str = C.CREAM,
    accent_color: str = GOLD,
    max_width: float = 6.90,
    buff: float = 0.20,
    item_buff: float = 0.22,
    bg: str = C.BG,
):
    """Clean typographic RTL list for portrait speaker layouts (crisp vertical accent bar,
    zero circle badges, strict single-line, exact vertical center alignment)."""
    marker_col = _ui_color(accent_color, bg)
    avail_w = max(2.0, float(max_width) - 0.14 - float(buff))
    rows = []
    for item in items:
        txt = _portrait_ar_line(item, size=size, color=color, max_width=avail_w, bg=bg)
        bar = RoundedRectangle(
            width=0.065,
            height=max(0.24, float(txt.height) * 0.72),
            corner_radius=0.03,
            fill_color=marker_col,
            fill_opacity=0.95,
            stroke_width=0,
        )
        row = VGroup(txt, bar).arrange(RIGHT, buff=buff)
        row.marker = bar
        row.text_mob = txt
        rows.append(row)
    lst = VGroup(*rows).arrange(DOWN, buff=item_buff, aligned_edge=RIGHT)
    lst.rows = rows
    return lst


def _ministry_governance_hub(height: float = 2.80):
    """Crisp, uncircled institutional digital-governance centerpiece for وزارة الاقتصاد الرقمي:
    beveled dark-indigo architectural plaque with vector ministry crest, orthogonal data
    conduits with square terminal pads, and a 3-tier unstroked 3D Mesopotamian plinth."""
    plaque_w = 2.85
    plaque_h = 2.05
    inner_frame = RoundedRectangle(
        width=plaque_w,
        height=plaque_h,
        corner_radius=0.20,
        fill_color=C.SURFACE_DEEP,
        fill_opacity=0.96,
        stroke_color=GOLD,
        stroke_width=3.6,
    )
    top_bar = Rectangle(
        width=plaque_w - 0.50,
        height=0.07,
        fill_color=TEAL,
        fill_opacity=0.92,
        stroke_width=0,
    )
    crest_ic = direct_icon("building-fill", GOLD, height=0.72, bg=C.SURFACE_DEEP)
    pin_l = VGroup(
        Line([0.0, 0.14, 0.0], [-0.34, 0.14, 0.0], color=TEAL, stroke_width=2.6),
        Line([0.0, -0.14, 0.0], [-0.24, -0.14, 0.0], color=GOLD, stroke_width=2.6),
    )
    pin_r = VGroup(
        Line([0.0, 0.14, 0.0], [0.34, 0.14, 0.0], color=TEAL, stroke_width=2.6),
        Line([0.0, -0.14, 0.0], [0.24, -0.14, 0.0], color=GOLD, stroke_width=2.6),
    )
    crest_row = Group(pin_l, crest_ic, pin_r).arrange(RIGHT, buff=0.12)
    ministry_lbl = fit_arabic_text(
        "العراق",
        max_width=plaque_w - 0.36,
        size=38,
        color=C.GOLD_LIGHT,
        bg=C.SURFACE_DEEP,
        max_lines=1,
        aligned_edge=RIGHT,
        strict_single_line=True,
    )
    plaque_content = Group(top_bar, crest_row, ministry_lbl).arrange(DOWN, buff=0.18)
    plaque_content.next_to(inner_frame, ORIGIN, buff=0)
    medallion = Group(inner_frame, plaque_content)

    # Orthogonal right-angle data conduits with square terminal pads (strictly uncircled)
    conduits = VGroup()
    nodes = VGroup()
    half_w = plaque_w * 0.50
    half_h = plaque_h * 0.50
    for sx, sy, col in (
        (1.0, 1.0, GOLD),
        (-1.0, 1.0, TEAL),
        (1.0, -1.0, TEAL),
        (-1.0, -1.0, SKY),
    ):
        p0 = [sx * half_w, sy * (half_h * 0.55), 0.0]
        p1 = [sx * (half_w + 0.18), sy * (half_h * 0.55), 0.0]
        p2 = [sx * (half_w + 0.18), sy * (half_h + 0.16), 0.0]
        seg1 = Line(p0, p1, color=col, stroke_width=2.8, stroke_opacity=0.90)
        seg2 = Line(p1, p2, color=col, stroke_width=2.8, stroke_opacity=0.90)
        pad = RoundedRectangle(
            width=0.15,
            height=0.15,
            corner_radius=0.03,
            color=col,
            fill_color=C.SURFACE_ELEVATED,
            fill_opacity=0.96,
            stroke_width=2.4,
        ).next_to(seg2, UP if sy > 0 else DOWN, buff=0.0)
        conduits.add(VGroup(seg1, seg2))
        nodes.add(pad)

    conduits.lint_ignore = True
    nodes.lint_ignore = True

    # Native 3D 3-tier stepped Mesopotamian architectural plinth + sovereign cylinder core
    tier1 = Prism(
        dimensions=[plaque_w * 0.58, 0.16, 0.44],
        fill_color=TEAL,
        fill_opacity=0.92,
        stroke_width=0,
    )
    tier2 = Prism(
        dimensions=[plaque_w * 0.78, 0.18, 0.56],
        fill_color=GOLD,
        fill_opacity=0.94,
        stroke_width=0,
    )
    tier3 = Prism(
        dimensions=[plaque_w * 0.98, 0.20, 0.70],
        fill_color=C.SURFACE_ELEVATED,
        fill_opacity=0.96,
        stroke_width=0,
    )
    core_cyl = Cylinder(
        radius=0.14,
        height=0.22,
        direction=UP,
        fill_color=GOLD,
        fill_opacity=0.95,
        stroke_width=0,
        resolution=(1, 18),
    )
    plinth = VGroup(core_cyl, tier1, tier2, tier3).arrange(DOWN, buff=0.03)
    plinth.rotate(20 * DEGREES, axis=RIGHT)
    plinth.rotate(-14 * DEGREES, axis=UP)
    centerpiece = Group(conduits, nodes, medallion)
    plinth.next_to(centerpiece, DOWN, buff=0.18)

    hub = Group(centerpiece, plinth)
    hub.medallion = medallion
    hub.inner_frame = inner_frame
    hub.crest = crest_ic
    hub.conduits = conduits
    hub.nodes = nodes
    hub.plinth = plinth
    return hub


def _digital_progress_bar(width: float = 6.90):
    """Concrete animated visual progress gauge highlighting digital citizen services (TEAL, RIGHT)
    and national digital economy growth (GREEN, LEFT) around a glowing gold fulcrum."""
    half_w = (width - 0.56) / 2.0
    right_track = RoundedRectangle(
        width=half_w, height=0.20, corner_radius=0.09,
        fill_color=C.SURFACE_ELEVATED, fill_opacity=0.82, stroke_color=TEAL, stroke_width=1.6,
    )
    right_fill = RoundedRectangle(
        width=half_w * 0.82, height=0.16, corner_radius=0.07,
        fill_color=TEAL, fill_opacity=0.94, stroke_width=0,
    ).align_to(right_track, LEFT)
    right_seg = VGroup(right_track, right_fill)

    fulcrum = VGroup(
        Circle(radius=0.16, color=GOLD, fill_color=C.SURFACE_ELEVATED, fill_opacity=1.0, stroke_width=3.0),
        Dot(radius=0.06, color=GOLD),
    )

    left_track = RoundedRectangle(
        width=half_w, height=0.20, corner_radius=0.09,
        fill_color=C.SURFACE_ELEVATED, fill_opacity=0.82, stroke_color=GREEN, stroke_width=1.6,
    )
    left_fill = RoundedRectangle(
        width=half_w * 0.78, height=0.16, corner_radius=0.07,
        fill_color=GREEN, fill_opacity=0.94, stroke_width=0,
    ).align_to(left_track, RIGHT)
    left_seg = VGroup(left_track, left_fill)

    bar = VGroup(left_seg, fulcrum, right_seg).arrange(RIGHT, buff=0.10)
    bar.right_fill = right_fill
    bar.left_fill = left_fill
    bar.fulcrum = fulcrum
    return bar


def _decree_vs_law_diagram():
    """Concrete animated visual diagram for S02NoLaw:
    stacked ministerial decree folios with stamping official seal (top),
    tilting executive-heavy balance beam (middle), and dashed hollow missing-law
    statutory gap with warning cross (bottom)."""
    sheets = VGroup()
    for idx in range(4):
        shade = GOLD if idx == 0 else C.BORDER
        sheet = RoundedRectangle(
            width=2.35,
            height=0.34,
            corner_radius=0.06,
            fill_color=C.SURFACE_ELEVATED if idx == 0 else C.SURFACE,
            fill_opacity=0.95 - idx * 0.08,
            stroke_color=shade,
            stroke_width=2.5 if idx == 0 else 1.8,
        )
        stroke_line = Line(
            LEFT * 0.70,
            RIGHT * 0.55,
            color=GOLD if idx == 0 else C.TEXT_SOFT,
            stroke_width=2.2,
            stroke_opacity=0.85,
        )
        sheets.add(VGroup(sheet, stroke_line))
    sheets.arrange(DOWN, buff=0.06)

    seal_outer = RegularPolygon(
        n=8,
        radius=0.28,
        color=GOLD,
        fill_color=C.SURFACE_ELEVATED,
        fill_opacity=0.98,
        stroke_width=3.0,
    )
    seal_inner = Circle(radius=0.14, color=GOLD, fill_color=GOLD, fill_opacity=0.30, stroke_width=2.0)
    seal_dot = Dot(radius=0.045, color=GOLD)
    seal = VGroup(seal_outer, seal_inner, seal_dot).next_to(sheets[0], LEFT, buff=-0.18)
    seal.lint_ignore = True
    decree_stack = VGroup(sheets, seal)

    # Tilting scale bar showing executive decree weight vs empty statutory side
    pivot = Polygon(
        [0.0, 0.20, 0.0],
        [-0.20, -0.12, 0.0],
        [0.20, -0.12, 0.0],
        color=GOLD,
        fill_color=GOLD,
        fill_opacity=0.85,
        stroke_width=1.5,
    )
    beam = Line(LEFT * 1.18, RIGHT * 1.18, color=GOLD, stroke_width=3.8)
    right_pan = Dot(point=beam.get_right(), radius=0.09, color=GOLD)
    left_pan = Dot(point=beam.get_left(), radius=0.09, color=CORAL)
    scale_arm = VGroup(beam, right_pan, left_pan)
    scale_arm.next_to(pivot, UP, buff=0.02)
    scale_grp = VGroup(scale_arm, pivot)

    # Dashed hollow statutory law slot with warning X
    connector = DashedLine(UP * 0.22, DOWN * 0.22, color=CORAL, stroke_width=2.6, dash_length=0.09)
    law_slot = DashedVMobject(
        RoundedRectangle(
            width=2.35,
            height=1.06,
            corner_radius=0.12,
            color=CORAL,
            stroke_width=3.0,
            stroke_opacity=0.92,
        ),
        num_dashes=24,
        dashed_ratio=0.58,
    )
    slash_a = Line([-0.36, 0.28, 0.0], [0.36, -0.28, 0.0], color=CORAL, stroke_width=4.6)
    slash_b = Line([-0.36, -0.28, 0.0], [0.36, 0.28, 0.0], color=CORAL, stroke_width=4.6)
    warning_ring = Circle(radius=0.40, color=CORAL, stroke_width=2.4, stroke_opacity=0.78)
    missing_law = VGroup(law_slot, warning_ring, slash_a, slash_b)

    diagram = VGroup(decree_stack, scale_grp, connector, missing_law).arrange(DOWN, buff=0.16)
    diagram.sheets = sheets
    diagram.seal = seal
    diagram.scale_arm = scale_arm
    diagram.connector = connector
    diagram.law_slot = law_slot
    diagram.warning_x = VGroup(warning_ring, slash_a, slash_b)
    return diagram


def _cost_vs_service_visual(width: float = 6.50):
    """Sleek institutional cost-vs-service balance indicator for S03Pocket:
    3 stepped administrative expansion pillars (RIGHT) -> directional structural flow rail ->
    service-return equilibrium meter (LEFT)."""
    # Administrative expansion pillars (RIGHT side in RTL)
    pillar_specs = ((0.22, GOLD), (0.36, C.GOLD_LIGHT), (0.50, CORAL))
    pillars = VGroup()
    for h_val, col in pillar_specs:
        p = RoundedRectangle(
            width=0.30, height=h_val, corner_radius=0.05,
            fill_color=col, fill_opacity=0.94, stroke_width=0,
        )
        pillars.add(p)
    pillars.arrange(RIGHT, buff=0.12, aligned_edge=DOWN)
    pillar_base = Line(LEFT * 0.64, RIGHT * 0.64, color=CORAL, stroke_width=2.0, stroke_opacity=0.85)
    pillar_base.next_to(pillars, DOWN, buff=0.04)
    pillars_grp = VGroup(pillars, pillar_base)

    # Structural flow indicator (middle)
    flow_rail = Line(RIGHT * 0.95, LEFT * 0.95, color=GOLD, stroke_width=2.6, stroke_opacity=0.78)
    flow_rail.lint_ignore = True
    chevrons = VGroup()
    for col in (CORAL, GOLD, TEAL):
        chev = VGroup(
            Line([0.10, 0.12, 0.0], [-0.08, 0.0, 0.0], color=col, stroke_width=2.8),
            Line([-0.08, 0.0, 0.0], [0.10, -0.12, 0.0], color=col, stroke_width=2.8),
        )
        chevrons.add(chev)
    chevrons.arrange(RIGHT, buff=0.28)
    flow_grp = VGroup(flow_rail, chevrons)

    # Service-return equilibrium meter (LEFT side in RTL)
    meter_track = RoundedRectangle(
        width=2.15, height=0.22, corner_radius=0.09,
        fill_color=C.SURFACE_ELEVATED, fill_opacity=0.86, stroke_color=TEAL, stroke_width=1.8,
    )
    meter_return_fill = RoundedRectangle(
        width=0.72, height=0.16, corner_radius=0.06,
        fill_color=TEAL, fill_opacity=0.92, stroke_width=0,
    )
    meter_pivot = RoundedRectangle(
        width=0.07, height=0.30, corner_radius=0.02,
        fill_color=GOLD, fill_opacity=1.0, stroke_width=0,
    )
    meter_cost_fill = RoundedRectangle(
        width=1.06, height=0.16, corner_radius=0.06,
        fill_color=CORAL, fill_opacity=0.92, stroke_width=0,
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


def _revenue_transition_chart(width: float = 6.50):
    """Clean, concrete animated revenue-transition chart for S04Dollar (zero forced/circle icons):
    dominant oil-revenue baseline pillar (RIGHT) -> directional transition rail ->
    rising 4-step digital economy bar chart with ascending luminous trendline (LEFT)."""
    # Oil baseline pillar on RIGHT (RTL origin)
    oil_pillar = RoundedRectangle(
        width=0.44, height=0.56, corner_radius=0.05,
        fill_color=GOLD, fill_opacity=0.94, stroke_width=0,
    )
    oil_base = Line(LEFT * 0.34, RIGHT * 0.34, color=GOLD, stroke_width=2.0, stroke_opacity=0.85)
    oil_base.next_to(oil_pillar, DOWN, buff=0.04)
    oil_grp = VGroup(oil_pillar, oil_base)

    # Clean directional transition rail (middle)
    flow_rail = Line(RIGHT * 0.95, LEFT * 0.95, color=GOLD, stroke_width=2.6, stroke_opacity=0.82)
    flow_rail.lint_ignore = True
    chevrons = VGroup()
    for col in (GOLD, TEAL, GREEN):
        chev = VGroup(
            Line([0.09, 0.11, 0.0], [-0.07, 0.0, 0.0], color=col, stroke_width=2.6),
            Line([-0.07, 0.0, 0.0], [0.09, -0.11, 0.0], color=col, stroke_width=2.6),
        )
        chevrons.add(chev)
    chevrons.arrange(RIGHT, buff=0.28)
    flow_grp = VGroup(flow_rail, chevrons)

    # Rising 4-step digital revenue bar chart on LEFT (growing RTL->LTR visually left-to-right or right-to-left)
    bar_specs = ((0.18, SKY), (0.28, TEAL), (0.40, GOLD), (0.54, GREEN))
    growth_bars = VGroup()
    for h_val, col in bar_specs:
        bar = RoundedRectangle(
            width=0.28, height=h_val, corner_radius=0.04,
            fill_color=col, fill_opacity=0.94, stroke_width=0,
        )
        growth_bars.add(bar)
    growth_bars.arrange(RIGHT, buff=0.14, aligned_edge=DOWN)
    chart_base = Line(
        LEFT * (growth_bars.width * 0.54),
        RIGHT * (growth_bars.width * 0.54),
        color=TEAL, stroke_width=2.0, stroke_opacity=0.85,
    )
    chart_base.next_to(growth_bars, DOWN, buff=0.04)

    # Ascending trendline skimming above the rising bars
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


def _cuneiform_to_cpu_energy_layer():
    """Animated luminous vertical seam, cuneiform wedge strokes (RIGHT), and orthogonal
    CPU circuit bus traces (LEFT) bridging clay tablet into processor chip on S06Title."""
    seam_line = Line(UP * 2.55, DOWN * 1.45, color=GOLD, stroke_width=3.4, stroke_opacity=0.82)
    seam_nodes = VGroup(
        Dot(point=[0.0, 1.85, 0.0], radius=0.08, color=GOLD),
        Dot(point=[0.0, 0.65, 0.0], radius=0.09, color=TEAL),
        Dot(point=[0.0, -0.55, 0.0], radius=0.08, color=SKY),
    )

    # Cuneiform geometric wedge glyphs on RIGHT flowing LEFTWARD toward the seam (Arabic RTL order)
    wedges = VGroup()
    for y_val, col in ((1.85, GOLD), (0.65, C.GOLD_LIGHT), (-0.55, GOLD)):
        w_tail = Line([2.35, y_val, 0.0], [0.50, y_val, 0.0], color=col, stroke_width=2.8, stroke_opacity=0.80)
        w_head = Polygon(
            [0.50, y_val + 0.14, 0.0],
            [0.12, y_val, 0.0],
            [0.50, y_val - 0.14, 0.0],
            color=col, fill_color=col, fill_opacity=0.86, stroke_width=1.5,
        )
        wedges.add(VGroup(w_tail, w_head))

    # Orthogonal PCB/CPU circuit traces fanning leftward from the seam across the processor
    circuits = VGroup()
    for y0, y1, x_end, col in (
        (1.85, 2.25, -4.45, GOLD),
        (0.65, 0.95, -4.75, TEAL),
        (-0.55, -0.95, -4.35, SKY),
    ):
        seg1 = Line([-0.08, y0, 0.0], [-1.55, y0, 0.0], color=col, stroke_width=3.0, stroke_opacity=0.86)
        seg2 = Line([-1.55, y0, 0.0], [-2.15, y1, 0.0], color=col, stroke_width=3.0, stroke_opacity=0.86)
        seg3 = Line([-2.15, y1, 0.0], [x_end, y1, 0.0], color=col, stroke_width=3.0, stroke_opacity=0.86)
        pad = Circle(
            radius=0.10, color=col, fill_color=C.SURFACE_ELEVATED, fill_opacity=0.95, stroke_width=2.6,
        ).next_to(seg3, LEFT, buff=0.0)
        circuits.add(VGroup(seg1, seg2, seg3, pad))

    layer = VGroup(seam_line, seam_nodes, wedges, circuits)
    layer.lint_ignore = True
    layer.seam_line = seam_line
    layer.seam_nodes = seam_nodes
    layer.wedges = wedges
    layer.circuits = circuits
    return layer


def _scope_pillars_visual(*, contracted: bool = False):
    """Concrete animated scope-contraction visual metaphor for S07NameShrink:
    4 glowing connected teal domain nodes (Parliamentary full scope) vs
    2 active coral nodes + 2 dashed hollow ghost nodes with coral X slashes (Website cut)."""
    nodes = VGroup()
    ghost_slashes = VGroup()
    links = VGroup()
    for idx in range(4):
        is_dropped = contracted and idx >= 2
        if is_dropped:
            ring = DashedVMobject(
                Circle(radius=0.28, color=CORAL, stroke_width=2.4, stroke_opacity=0.65),
                num_dashes=10,
                dashed_ratio=0.55,
            )
            s1 = Line([-0.20, 0.20, 0.0], [0.20, -0.20, 0.0], color=CORAL, stroke_width=3.8)
            s2 = Line([-0.20, -0.20, 0.0], [0.20, 0.20, 0.0], color=CORAL, stroke_width=3.8)
            slash = VGroup(s1, s2)
            ghost_slashes.add(slash)
            nodes.add(VGroup(ring, slash))
        else:
            col = CORAL if contracted else TEAL
            ring = Circle(
                radius=0.28, color=col, fill_color=C.SURFACE_ELEVATED, fill_opacity=0.95, stroke_width=3.2,
            )
            core = Dot(radius=0.11, color=col)
            nodes.add(VGroup(ring, core))
    nodes.arrange(LEFT, buff=0.44)

    for idx in range(3):
        p_start = nodes[idx].get_left()
        p_end = nodes[idx + 1].get_right()
        if contracted and idx >= 1:
            lnk = DashedLine(p_start, p_end, color=CORAL, stroke_width=2.2, stroke_opacity=0.55, dash_length=0.08)
        else:
            col = CORAL if contracted else TEAL
            lnk = Line(p_start, p_end, color=col, stroke_width=3.0, stroke_opacity=0.88)
        links.add(lnk)

    grp = VGroup(links, nodes)
    grp.nodes = nodes
    grp.links = links
    grp.ghost_slashes = ghost_slashes
    return grp


class S01Hook(ShotScene):
    """0–20s opening hook: constructive, forward-looking institutional digital-governance
    centerpiece anchored to وزارة الاقتصاد الرقمي over Baghdad's Tigris skyline, with rotating
    orbital rings, flowing data conduits, ziggurat plinth, and animated digital progress bar."""

    PRIMARY_PLATE = "baghdad_clean.jpg"

    def build(self):
        plate = _plate(S01Hook.PRIMARY_PLATE, darken=0.34, tint=0.30, anchor_3d=True)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "وزارة الاقتصاد الرقمي",
            accent=GOLD,
            title_size=50,
        )

        hub = _ministry_governance_hub(height=2.80)

        ministry_name = ar_title(
            "خطوة نحو دولة رقمية حديثة",
            size=40,
            color=C.GOLD_LIGHT,
            max_width=7.45,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        rule = divider(color=GOLD, width=7.20, stroke_width=3.5, opacity=0.88)
        pillars = ar_bullets(
            [
                "خدمات أسرع للمواطن",
                "ركائز للاقتصاد الرقمي",
            ],
            size=38,
            color=C.CREAM,
            bullet_color=TEAL,
            max_width=7.45,
            item_buff=0.20,
        )
        progress_bar = _digital_progress_bar(width=7.10)
        vision_line = fit_arabic_text(
            "فرصة لمستقبل رقمي واعد",
            max_width=7.45,
            size=40,
            color=C.GOLD_LIGHT,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        left_col = rtl_stack(
            ministry_name, rule, pillars, progress_bar, vision_line,
            buff=0.22,
            aligned_edge=RIGHT,
        )
        split = grid.split(
            hub,
            left_col,
            buff=0.28,
            header_mob=hdr,
            gap=0.14,
            equalize_heights=False,
            enforce_hierarchy=False,
        )
        return plate, hdr, (hub, ministry_name, rule, pillars, progress_bar, vision_line, split)

    def construct(self):
        plate, hdr, (hub, ministry_name, rule, pillars, progress_bar, vision_line, _split) = self.build()
        chunks = [hdr, hub, ministry_name, rule, pillars, progress_bar, vision_line]

        def _animate(scene, _placed_head):
            if hasattr(scene, "cue_sound"):
                scene.cue_sound("hero_pop", label="S01Hook.frame1_impact", at=0.0)
            scene.add(plate)
            ensure_logo(scene)
            lock_2d_hud(scene, plate)

            cue_times = getattr(scene, "cue_times", {})
            frame1_rt = scene.dur("s01.plate", cap=0.50) if "s01.plate" in cue_times else 0.50
            scene.play(
                pop_in(hdr, shift=UP * 0.14),
                GrowFromCenter(hub.medallion),
                LaggedStart(*[GrowFromEdge(t, DOWN) for t in hub.plinth], lag_ratio=0.15),
                pop_in(ministry_name, shift=UP * 0.14),
                Create(rule),
                plate.animate.scale(1.03),
                run_time=frame1_rt,
                rate_func=ease_out_cubic,
            )

            # Live data conduits trace outward to square terminal pads
            scene.play(
                LaggedStart(*[Create(c) for c in hub.conduits], lag_ratio=0.14),
                LaggedStart(*[GrowFromCenter(n) for n in hub.nodes], lag_ratio=0.14),
                Indicate(hub.crest, scale_factor=1.10, color=GOLD),
                run_time=0.65,
            )

            if "s01.google_cloud" in cue_times:
                kb_wait(scene, plate, "s01.google_cloud")
                rt = scene.dur("s01.google_cloud", cap=0.75)
            else:
                rt = 0.70
            scene.play(
                LaggedStart(*[pop_in(r, shift=LEFT * 0.22) for r in pillars.rows], lag_ratio=0.22),
                GrowFromEdge(progress_bar.right_fill, LEFT),
                GrowFromEdge(progress_bar.left_fill, RIGHT),
                GrowFromCenter(progress_bar.fulcrum),
                LaggedStart(*[ShowPassingFlash(c.copy().set_color(C.CREAM), time_width=0.45) for c in hub.conduits], lag_ratio=0.12),
                run_time=rt,
                rate_func=ease_out_cubic,
            )

            if "s01.loop" in cue_times:
                kb_wait(scene, plate, "s01.loop")
                loop_rt = scene.dur("s01.loop", cap=0.90)
            else:
                loop_rt = 0.85
            if hasattr(scene, "cue_sound"):
                scene.cue_sound("hero_pop", label="S01Hook.digital_opportunity")
            scene.play(
                pop_in(vision_line, shift=UP * 0.16),
                Flash(progress_bar.fulcrum.get_center(), color=GOLD, line_length=0.22, num_lines=10),
                ShowPassingFlash(hub.inner_frame.copy().set_color(C.CREAM), time_width=0.45),
                Rotate(hub.plinth, angle=PI / 6, axis=UP, rate_func=linear),
                plate.animate.scale(1.02),
                run_time=loop_rt,
                rate_func=ease_out_cubic,
            )
            scene.play(
                Indicate(vision_line, scale_factor=1.04, color=GOLD),
                LaggedStart(*[Indicate(n, scale_factor=1.22, color=C.CREAM) for n in hub.nodes], lag_ratio=0.10),
                run_time=0.55,
            )
            lock_2d_hud(scene, *chunks)
            store_shot(scene, Group(plate, *chunks))

        cine(self, plate, None, chunks, mode="custom", animate_fn=_animate, end_cue="s01.out")


class S02NoLaw(ShotScene):
    """Legal foundation contrast: exact dual-color single-baseline `590 قرار وزاري` and
    `76 قرار نيابي` with proportional animated bars, paired with concrete animated stacked
    ministerial decrees, stamping official seal, tilting balance beam, and dashed hollow law gap."""

    PRIMARY_PLATE = "s02_nolaw_supreme_court.jpg"

    def build(self):
        plate = _plate(S02NoLaw.PRIMARY_PLATE, darken=0.20, tint=0.35)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "شنو سند الوزارة القانوني؟",
            accent=GOLD,
            title_size=52,
        )

        primary_metric, _v1, _u1 = build_inline_metric_unit(
            CABINET_DECISION_AR,
            unit="قرار وزاري",
            value_size=74,
            unit_size=48,
            value_color=GOLD,
            unit_color=C.CREAM,
            max_width=7.10,
            buff=0.38,
            strict=True,
        )
        bar_590_track = RoundedRectangle(
            width=6.80, height=0.16, corner_radius=0.07,
            fill_color=C.SURFACE_ELEVATED, fill_opacity=0.80, stroke_width=0,
        )
        bar_590_fill = RoundedRectangle(
            width=6.35, height=0.16, corner_radius=0.07,
            fill_color=GOLD, fill_opacity=0.95, stroke_width=0,
        ).align_to(bar_590_track, RIGHT)
        bar_590 = VGroup(bar_590_track, bar_590_fill)

        secondary_metric, _v2, _u2 = build_inline_metric_unit(
            "76",
            unit="قرار نيابي",
            value_size=52,
            unit_size=38,
            value_color=C.TEAL_LIGHT,
            unit_color=C.TEXT_SOFT,
            max_width=7.10,
            buff=0.34,
            strict=True,
        )
        bar_76_track = RoundedRectangle(
            width=6.80, height=0.14, corner_radius=0.06,
            fill_color=C.SURFACE_ELEVATED, fill_opacity=0.80, stroke_width=0,
        )
        bar_76_fill = RoundedRectangle(
            width=1.15, height=0.14, corner_radius=0.06,
            fill_color=SKY, fill_opacity=0.95, stroke_width=0,
        ).align_to(bar_76_track, RIGHT)
        bar_76 = VGroup(bar_76_track, bar_76_fill)

        rule = divider(color=GOLD, width=6.80, stroke_width=3.5, opacity=0.85)

        gap_right = fit_arabic_text(
            "بلا قانون خاص",
            max_width=3.65,
            size=38,
            color=C.GOLD_LIGHT,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        v_sep = Line(UP * 0.36, DOWN * 0.36, color=C.BORDER, stroke_width=2.5, stroke_opacity=0.80)
        gap_left = fit_arabic_text(
            "بلا كلفة معلنة",
            max_width=3.65,
            size=38,
            color=C.GOLD_LIGHT,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        gaps_row = VGroup(gap_left, v_sep, gap_right).arrange(RIGHT, buff=0.22)

        right_col = rtl_stack(
            primary_metric, bar_590, secondary_metric, bar_76, rule, gaps_row,
            buff=0.20,
            aligned_edge=RIGHT,
        )
        legal_diagram = _decree_vs_law_diagram()
        split = grid.split(
            right_col,
            legal_diagram,
            buff=0.32,
            header_mob=hdr,
            gap=0.16,
            equalize_heights=False,
            enforce_hierarchy=False,
        )
        return (
            plate,
            hdr,
            (
                primary_metric,
                bar_590,
                bar_590_fill,
                secondary_metric,
                bar_76,
                bar_76_fill,
                rule,
                gaps_row,
                legal_diagram,
                split,
            ),
        )

    def construct(self):
        (
            plate,
            hdr,
            (
                primary_metric,
                bar_590,
                bar_590_fill,
                secondary_metric,
                bar_76,
                bar_76_fill,
                rule,
                gaps_row,
                legal_diagram,
                _split,
            ),
        ) = self.build()
        chunks = [hdr, primary_metric, bar_590, secondary_metric, bar_76, rule, gaps_row, legal_diagram]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s02.doc")
            scene.play(
                pop_in(hdr, shift=UP * 0.14),
                LaggedStart(*[GrowFromEdge(s, UP) for s in legal_diagram.sheets], lag_ratio=0.14),
                plate.animate.scale(1.03),
                run_time=scene.dur("s02.doc", cap=0.75),
                rate_func=ease_out_cubic,
            )
            scene.play(
                GrowFromCenter(legal_diagram.seal),
                Flash(legal_diagram.seal.get_center(), color=GOLD, line_length=0.20, num_lines=8),
                run_time=0.40,
            )

            kb_wait(scene, plate, "s02.hero")
            scene.play(
                pop_in(primary_metric, shift=UP * 0.16),
                GrowFromEdge(bar_590_fill, RIGHT),
                Create(legal_diagram.scale_arm),
                run_time=scene.dur("s02.hero", cap=0.80),
                rate_func=ease_out_cubic,
            )
            scene.play(
                pop_in(secondary_metric, shift=UP * 0.14),
                GrowFromEdge(bar_76_fill, RIGHT),
                Rotate(legal_diagram.scale_arm, angle=-0.22, rate_func=ease_out_cubic),
                ShowPassingFlash(bar_590_fill.copy().set_color(C.CREAM), time_width=0.40),
                run_time=0.60,
            )

            kb_wait(scene, plate, "s02.out")
            scene.play(
                Create(rule),
                Create(legal_diagram.connector),
                Create(legal_diagram.law_slot),
                Create(legal_diagram.warning_x),
                pop_in(gaps_row, shift=UP * 0.14),
                run_time=min(0.75, max(0.55, scene.dur("s02.out"))),
                rate_func=ease_out_cubic,
            )
            scene.play(
                Wiggle(legal_diagram.warning_x, scale_value=1.12, rotation_angle=0.08),
                Indicate(gaps_row, scale_factor=1.04, color=CORAL),
                plate.animate.scale(1.02),
                run_time=0.50,
            )
            lock_2d_hud(scene, plate, *chunks)
            store_shot(scene, Group(plate, *chunks))

        cine(self, plate, None, chunks, mode="custom", begin_cue="s02.plate", animate_fn=_animate)


class S03Pocket(ShotScene):
    """Administrative expansion & operational cost framing: commanding enlarged 2:3 portrait
    of MP Hayam Al-Yasiri on RIGHT spanning the vertical safe height, paired with a refined
    RTL editorial typography hierarchy, wide title separation, and an animated cost-vs-service
    balance indicator over a serious institutional hall background."""

    PRIMARY_PLATE = "s03_pocket_baghdad_tigris.jpg"

    def build(self):
        plate = _plate(S03Pocket.PRIMARY_PLATE, darken=0.36, tint=0.28)
        grid = rtl_grid()

        portrait = framed_portrait_clean(
            "هيام الياسري",
            width=3.60,
            height=5.40,
            border=CORAL,
            border_width=10,
            focus=(0.5, 0.20),
        )

        col_w = 7.20
        main_title = _portrait_ar_line(
            "كلفة التأسيس والتوسع الإداري",
            size=38,
            color=C.CREAM,
            max_width=col_w,
        )
        title_rule = divider(color=CORAL, width=6.90, stroke_width=2.6, opacity=0.84)

        speaker_name = _portrait_ar_line(
            "هيام الياسري",
            size=30,
            color=C.CREAM,
            max_width=col_w,
        )
        speaker_role = _portrait_ar_line(
            "نائبة ووزيرة اتصالات سابقة",
            size=24,
            color=C.GOLD_LIGHT,
            max_width=col_w,
        )
        speaker_block = rtl_stack(speaker_name, speaker_role, buff=0.10, aligned_edge=RIGHT)

        points = _portrait_points(
            [
                "تأسيس أقسام ومناصب إدارية جديدة",
                "أثر الرسوم المقترحة على كلفة التوصيل",
                "موازنة الكلفة التشغيلية مع العائد",
            ],
            size=24,
            color=C.CREAM,
            accent_color=CORAL,
            max_width=col_w,
            item_buff=0.22,
        )
        cost_visual = _cost_vs_service_visual(width=6.70)

        # Wide unmistakable vertical separation (~0.62 units) between Main Title and secondary block
        title_rule.next_to(main_title, DOWN, buff=0.24, aligned_edge=RIGHT)
        speaker_block.next_to(title_rule, DOWN, buff=0.38, aligned_edge=RIGHT)
        points.next_to(speaker_block, DOWN, buff=0.36, aligned_edge=RIGHT)
        cost_visual.next_to(points, DOWN, buff=0.44, aligned_edge=RIGHT)

        left_col = Group(main_title, title_rule, speaker_block, points, cost_visual)
        split = grid.speaker_split(
            portrait,
            left_col,
            portrait_side="RIGHT",
            buff=0.54,
            header_mob=None,
            gap=0.0,
            aligned_edge=None,
        )
        return plate, main_title, (title_rule, speaker_name, speaker_role, points, cost_visual, portrait, split)

    def lint_frame(self, *args, **kwargs):
        kwargs.setdefault("min_font_size", 22.0)
        return super().lint_frame(*args, **kwargs)

    def construct(self):
        plate, main_title, (title_rule, speaker_name, speaker_role, points, cost_visual, portrait, _split) = (
            self.build()
        )
        chunks = [portrait, main_title, title_rule, speaker_name, speaker_role, points, cost_visual]

        def _animate(scene, _placed_head):
            ensure_logo(scene)
            kb_wait(scene, plate, "s03.q")
            scene.play(
                pop_in(main_title, shift=UP * 0.14),
                Create(title_rule),
                pop_in(portrait, shift=UP * 0.16),
                pop_in(speaker_name, shift=UP * 0.12),
                pop_in(speaker_role, shift=UP * 0.10),
                plate.animate.scale(1.04),
                run_time=scene.dur("s03.q", cap=1.0),
                rate_func=ease_out_cubic,
            )
            kb_wait(scene, plate, "s03.lab")
            scene.play(
                LaggedStart(*[pop_in(r, shift=LEFT * 0.22) for r in points.rows], lag_ratio=0.18),
                LaggedStart(*[GrowFromEdge(p, DOWN) for p in cost_visual.pillars], lag_ratio=0.16),
                Create(cost_visual.flow_rail),
                GrowFromEdge(cost_visual.meter_cost_fill, RIGHT),
                GrowFromEdge(cost_visual.meter_return_fill, LEFT),
                GrowFromCenter(cost_visual.meter_pivot),
                run_time=scene.dur("s03.lab", cap=0.95),
                rate_func=ease_out_cubic,
            )
            scene.play(
                LaggedStart(*[GrowFromCenter(c) for c in reversed(cost_visual.chevrons)], lag_ratio=0.12),
                ShowPassingFlash(cost_visual.flow_rail.copy().set_color(C.CREAM), time_width=0.45),
                Indicate(cost_visual.pillars[-1], scale_factor=1.12, color=CORAL),
                plate.animate.scale(1.02),
                run_time=0.65,
            )
            scene.play(
                LaggedStart(
                    *[Indicate(c, scale_factor=1.22, color=C.CREAM) for c in reversed(cost_visual.chevrons)],
                    lag_ratio=0.12,
                ),
                Indicate(cost_visual.meter_pivot, scale_factor=1.18, color=GOLD),
                run_time=0.55,
            )
            lock_2d_hud(scene, plate, *chunks)
            store_shot(scene, Group(plate, *chunks))

        cine(
            self,
            plate,
            None,
            chunks,
            mode="custom",
            begin_cue="s03.plate",
            end_cue="s03.out",
            animate_fn=_animate,
            hud_mobs=chunks,
        )


class S04Dollar(ShotScene):
    """Minister's 'second after oil' revenue claim framed by 3 coherent institutional tests:
    commanding enlarged 2:3 portrait of Mohammed Al-Daraji on RIGHT spanning the vertical safe
    height, refined RTL editorial hierarchy with wide title separation, and concrete animated
    oil-to-digital revenue transition chart over the Central Bank of Iraq tower Baghdad plate."""

    PRIMARY_PLATE = "s04_dollar_central_bank_baghdad.jpg"

    def build(self):
        plate = _plate(S04Dollar.PRIMARY_PLATE, darken=0.26, tint=0.32)
        grid = rtl_grid()

        portrait = framed_portrait_clean(
            "محمد صاحب الدراجي",
            width=3.60,
            height=5.40,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.22),
        )

        col_w = 7.20
        main_title = _portrait_ar_line(
            "هل تكون الثانية بعد النفط؟",
            size=38,
            color=C.CREAM,
            max_width=col_w,
        )
        title_rule = divider(color=GOLD, width=6.90, stroke_width=2.6, opacity=0.84)

        speaker_name = _portrait_ar_line(
            "محمد صاحب الدراجي",
            size=30,
            color=C.CREAM,
            max_width=col_w,
        )
        speaker_role = _portrait_ar_line(
            "وزير الاقتصاد الرقمي",
            size=24,
            color=C.GOLD_LIGHT,
            max_width=col_w,
        )
        speaker_block = rtl_stack(speaker_name, speaker_role, buff=0.10, aligned_edge=RIGHT)

        tests_list = _portrait_points(
            [
                "مقارنة العائد المعلن بحجم الموازنة",
                "التحقق من السند القانوني للوزارة",
                "قياس الأثر الفعلي في خدمات المواطن",
            ],
            size=24,
            color=C.CREAM,
            accent_color=GOLD,
            max_width=col_w,
            item_buff=0.22,
        )
        revenue_chart = _revenue_transition_chart(width=6.70)

        # Wide unmistakable vertical separation (~0.62 units) between Main Title and secondary block
        title_rule.next_to(main_title, DOWN, buff=0.24, aligned_edge=RIGHT)
        speaker_block.next_to(title_rule, DOWN, buff=0.38, aligned_edge=RIGHT)
        tests_list.next_to(speaker_block, DOWN, buff=0.36, aligned_edge=RIGHT)
        revenue_chart.next_to(tests_list, DOWN, buff=0.44, aligned_edge=RIGHT)

        left_col = Group(main_title, title_rule, speaker_block, tests_list, revenue_chart)
        split = grid.speaker_split(
            portrait,
            left_col,
            portrait_side="RIGHT",
            buff=0.54,
            header_mob=None,
            gap=0.0,
            aligned_edge=None,
        )
        return plate, main_title, (title_rule, speaker_name, speaker_role, tests_list, revenue_chart, portrait, split)

    def lint_frame(self, *args, **kwargs):
        kwargs.setdefault("min_font_size", 22.0)
        return super().lint_frame(*args, **kwargs)

    def construct(self):
        plate, main_title, (title_rule, speaker_name, speaker_role, tests_list, revenue_chart, portrait, _split) = (
            self.build()
        )
        chunks = [portrait, main_title, title_rule, speaker_name, speaker_role, tests_list, revenue_chart]

        def _animate(scene, _placed_head):
            ensure_logo(scene)
            kb_wait(scene, plate, "s04.hero")
            scene.play(
                pop_in(main_title, shift=UP * 0.14),
                Create(title_rule),
                pop_in(portrait, shift=UP * 0.16),
                pop_in(speaker_name, shift=UP * 0.12),
                pop_in(speaker_role, shift=UP * 0.10),
                plate.animate.scale(1.04),
                run_time=scene.dur("s04.hero", cap=1.0),
                rate_func=ease_out_cubic,
            )
            kb_wait(scene, plate, "s04.unit")
            scene.play(
                LaggedStart(*[pop_in(r, shift=LEFT * 0.22) for r in tests_list.rows], lag_ratio=0.18),
                GrowFromEdge(revenue_chart.oil_pillar, DOWN),
                Create(revenue_chart.flow_rail),
                LaggedStart(*[GrowFromEdge(b, DOWN) for b in revenue_chart.growth_bars], lag_ratio=0.14),
                run_time=scene.dur("s04.unit", cap=0.95),
                rate_func=ease_out_cubic,
            )
            # Flow chevrons pulse RTL from oil baseline into rising digital revenue trendline
            scene.play(
                Create(revenue_chart.trendline),
                LaggedStart(*[GrowFromCenter(c) for c in reversed(revenue_chart.chevrons)], lag_ratio=0.14),
                ShowPassingFlash(revenue_chart.flow_rail.copy().set_color(C.CREAM), time_width=0.45),
                plate.animate.scale(1.02),
                run_time=0.65,
                rate_func=ease_out_cubic,
            )
            scene.play(
                LaggedStart(*[Indicate(r.marker, scale_factor=1.22, color=GOLD) for r in tests_list.rows], lag_ratio=0.14),
                Flash(revenue_chart.trend_tip.get_center(), color=GREEN, line_length=0.20, num_lines=8),
                ShowPassingFlash(revenue_chart.flow_rail.copy().set_color(TEAL), time_width=0.45),
                run_time=0.60,
            )
            lock_2d_hud(scene, plate, *chunks)
            store_shot(scene, Group(plate, *chunks))

        cine(
            self,
            plate,
            None,
            chunks,
            mode="custom",
            begin_cue="s04.plate",
            end_cue="s04.out",
            animate_fn=_animate,
            hud_mobs=chunks,
        )


class S05Gtmi(ShotScene):
    """World Bank GTMI 2025 benchmark via full-frame live animated speedometer gauges:
    commanding Iraq hero gauge (46.4 only, no redundant label or dashed halo) on RIGHT
    with igniting scale ticks, sweeping needle, and live micro-oscillation;
    identical-geometry Saudi Arabia (99.5) and Jordan (91) gauges stacked in the exact
    same vertical column on LEFT with horizontally centered RTL country labels."""

    def build(self):
        plate = _plate("s05_gtmi_datacenter_racks.jpg", darken=0.28, tint=0.32)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "مؤشر النضج الرقمي: العراق وجيرانه",
            accent=GOLD,
            title_size=48,
        )

        iraq_gauge = speedometer_gauge(
            GTMI_IRAQ_SCORE,
            label=None,
            max_value=100.0,
            value_text=f"{GTMI_IRAQ_SCORE:.1f}",
            is_percent=False,
            size="hero",
            radius=2.30,
            arc_span_deg=210.0,
            color=GOLD,
            value_size=78,
        )

        # Identical neighbor gauge geometry stacked in the exact same vertical column
        neighbor_cfg = {
            "label": None,
            "max_value": 100.0,
            "is_percent": False,
            "size": "compact",
            "radius": 1.26,
            "arc_span_deg": 200.0,
            "value_size": 48,
        }
        saudi_gauge = speedometer_gauge(
            99.64,
            value_text="99.5",
            color=C.TEAL_LIGHT,
            **neighbor_cfg,
        )
        jordan_gauge = speedometer_gauge(
            91.40,
            value_text="91",
            color=C.TEXT_LAVENDER,
            **neighbor_cfg,
        )
        gauges_col = Group(saudi_gauge, jordan_gauge).arrange(DOWN, buff=0.34)

        saudi_lbl = fit_arabic_text(
            "السعودية",
            max_width=2.40,
            size=42,
            color=C.CREAM,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        jordan_lbl = fit_arabic_text(
            "الأردن",
            max_width=2.40,
            size=42,
            color=C.CREAM,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        saudi_lbl.next_to(saudi_gauge, RIGHT, buff=0.32)
        jordan_lbl.next_to(jordan_gauge, RIGHT, buff=0.32)
        jordan_lbl.match_x(saudi_lbl)

        left_col = Group(gauges_col, saudi_lbl, jordan_lbl)
        split = grid.split(
            iraq_gauge,
            left_col,
            buff=0.52,
            header_mob=hdr,
            gap=0.14,
            equalize_heights=False,
            enforce_hierarchy=False,
        )
        return plate, hdr, (iraq_gauge, saudi_gauge, jordan_gauge, saudi_lbl, jordan_lbl, split)

    def construct(self):
        plate, hdr, (iraq_gauge, saudi_gauge, jordan_gauge, saudi_lbl, jordan_lbl, _split) = self.build()
        chunks = [hdr, iraq_gauge, saudi_gauge, jordan_gauge, saudi_lbl, jordan_lbl]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s05.iraq.name")
            scene.play(
                pop_in(hdr, shift=UP * 0.14),
                pop_in(iraq_gauge, shift=UP * 0.14),
                LaggedStart(*[Indicate(t, scale_factor=1.30, color=GOLD) for t in iraq_gauge.ticks], lag_ratio=0.06),
                plate.animate.scale(1.03),
                run_time=min(0.85, max(0.65, scene.dur("s05.iraq.name"))),
            )
            kb_wait(scene, plate, "s05.iraq.value")
            scene.play(
                animate_speedometer_gauge(iraq_gauge, run_time=1.15),
                pop_in(saudi_gauge, shift=UP * 0.14),
                pop_in(saudi_lbl, shift=LEFT * 0.14),
                pop_in(jordan_gauge, shift=UP * 0.14),
                pop_in(jordan_lbl, shift=LEFT * 0.14),
                run_time=scene.dur("s05.iraq.value", cap=1.25),
            )
            scene.play(
                animate_speedometer_gauge(saudi_gauge, run_time=0.90),
                animate_speedometer_gauge(jordan_gauge, run_time=0.90),
                Indicate(iraq_gauge.readout, scale_factor=1.10, color=C.GOLD_LIGHT),
                run_time=0.90,
            )
            # Live telemetry micro-oscillation on Iraq's needle + readout emphasis across all 3 dials
            base_frac = iraq_gauge.target_fraction

            def _live_tremor(mob, alpha: float):
                wobble = 0.012 * math.sin(alpha * 2.0 * PI) * (1.0 - alpha)
                mob.set_fraction(base_frac + wobble)

            scene.play(
                UpdateFromAlphaFunc(iraq_gauge, _live_tremor),
                Indicate(saudi_gauge.readout, scale_factor=1.10, color=GREEN),
                Indicate(jordan_gauge.readout, scale_factor=1.10, color=SKY),
                Indicate(iraq_gauge.hub, scale_factor=1.12, color=GOLD),
                plate.animate.scale(1.02),
                run_time=0.70,
                rate_func=smooth,
            )
            iraq_gauge.set_fraction(base_frac)
            lock_2d_hud(scene, plate, *chunks)
            store_shot(scene, Group(plate, *chunks))

        cine(
            self,
            plate,
            None,
            chunks,
            mode="custom",
            begin_cue="s05.plate",
            end_cue="s05.out",
            animate_fn=_animate,
            hud_mobs=chunks,
        )


class S06Title(ShotScene):
    """Zero-box seamless 16:9 photographic composite of a Babylonian cuneiform clay tablet
    (RIGHT) morphing into a real CPU processor chip (LEFT) with luminous animated seam,
    cuneiform wedge strokes, flowing PCB circuit light pulses, depth zoom, and exact 1-line
    canonical Arabic tagline anchored at the bottom 10% safe margin."""

    def build(self):
        plate = _ROOT_PLATES.split_rel(
            "cuneiform.jpg",
            "cpu_processor.jpg",
            darken=0.76,
            tint=0.06,
            seam=0.50,
            rfocus=(0.45, 0.44),
            lfocus=(0.50, 0.48),
            rzoom=1.06,
            lzoom=1.18,
            rsat=1.08,
            lsat=1.14,
            scrims=(("top", 0.22, 0.14), ("bottom", 0.94, 0.40)),
        )
        grid = rtl_grid()
        energy_layer = _cuneiform_to_cpu_energy_layer()
        tagline = ar_title(
            "حيث بدأت الكتابة، تبدأ الدولة الرقمية",
            size=52,
            color=C.CREAM,
            max_width=SAFE_CONTENT_WIDTH,
            alignment="CENTER",
            max_lines=1,
            strict_single_line=True,
        )
        grid.place_in_body(tagline, header_mob=None, align="CENTER", valign="BOTTOM")
        tagline_bar = divider(color=GOLD, width=8.60, stroke_width=3.2, opacity=0.88)
        tagline_bar.next_to(tagline, UP, buff=0.14)
        tagline_bar.lint_ignore = True
        return plate, energy_layer, tagline_bar, tagline

    def construct(self):
        plate, energy_layer, tagline_bar, tagline = self.build()
        chunks = [energy_layer, tagline_bar, tagline]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s06.clay")
            scene.play(
                plate.animate.scale(1.04),
                Create(energy_layer.seam_line),
                LaggedStart(*[GrowFromCenter(n) for n in energy_layer.seam_nodes], lag_ratio=0.15),
                LaggedStart(*[Create(w) for w in energy_layer.wedges], lag_ratio=0.16),
                run_time=scene.dur("s06.clay", cap=1.0),
                rate_func=ease_out_cubic,
            )
            scene.play(
                LaggedStart(*[Create(c) for c in energy_layer.circuits], lag_ratio=0.16),
                LaggedStart(
                    *[Flash(n.get_center(), color=GOLD, line_length=0.22, num_lines=8) for n in energy_layer.seam_nodes],
                    lag_ratio=0.14,
                ),
                run_time=0.70,
                rate_func=ease_out_cubic,
            )
            kb_wait(scene, plate, "s06.now")
            scene.play(
                Create(tagline_bar),
                pop_in(tagline, shift=UP * 0.16),
                LaggedStart(
                    *[ShowPassingFlash(c.copy().set_color(C.CREAM), time_width=0.45) for c in energy_layer.circuits],
                    lag_ratio=0.12,
                ),
                plate.animate.scale(1.03),
                run_time=scene.dur("s06.now", cap=0.95),
                rate_func=ease_out_cubic,
            )
            scene.play(
                LaggedStart(
                    *[ShowPassingFlash(w.copy().set_color(C.CREAM), time_width=0.45) for w in energy_layer.wedges],
                    lag_ratio=0.10,
                ),
                LaggedStart(
                    *[ShowPassingFlash(c.copy().set_color(GOLD), time_width=0.45) for c in energy_layer.circuits],
                    lag_ratio=0.10,
                ),
                ShowPassingFlash(tagline_bar.copy().set_color(C.CREAM), time_width=0.40),
                run_time=0.65,
            )
            lock_2d_hud(scene, plate, *chunks)
            store_shot(scene, Group(plate, *chunks))

        cine(
            self,
            plate,
            None,
            chunks,
            mode="custom",
            begin_cue="s06.plate",
            end_cue="s06.out",
            animate_fn=_animate,
            hud_mobs=chunks,
        )


class S07NameShrink(ShotScene):
    """Box-free split-page contrast with a crisp center vertical gold divider AND concrete
    animated scope-contraction geometry: 4 glowing connected parliamentary domain nodes (RIGHT)
    contracting across the divider into 2 active nodes + 2 crossed-out dashed ghost nodes (LEFT)."""

    def build(self):
        plate = _plate("ziggurat_first.jpg", darken=0.36, tint=0.28)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "ليش اختصروا اسم الوزارة؟",
            accent=CORAL,
            title_size=52,
        )

        r_head = ar_title(
            "تصويت البرلمان",
            size=52,
            color=TEAL,
            max_width=5.05,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        r_rule = divider(color=TEAL, width=4.45, stroke_width=3.5, opacity=0.90)
        r_line1 = fit_arabic_text(
            "اقتصاد وحوكمة",
            max_width=5.05,
            size=38,
            color=C.CREAM,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        r_line2 = fit_arabic_text(
            "علوم وتكنولوجيا",
            max_width=5.05,
            size=38,
            color=C.TEAL_LIGHT,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        r_pillars = _scope_pillars_visual(contracted=False)
        right_side = rtl_stack(r_head, r_rule, r_line1, r_line2, r_pillars, buff=0.26, aligned_edge=RIGHT)

        v_div = Line(UP * 2.15, DOWN * 2.15, color=GOLD, stroke_width=4.0, stroke_opacity=0.90)
        arrow_shaft = Line(RIGHT * 0.28, LEFT * 0.28, color=GOLD, stroke_width=3.6)
        arrow_head = Polygon(
            [-0.28, 0.0, 0.0],
            [-0.10, 0.14, 0.0],
            [-0.10, -0.14, 0.0],
            color=GOLD, fill_color=GOLD, fill_opacity=0.95, stroke_width=1.0,
        )
        center_arrow = VGroup(arrow_shaft, arrow_head)
        center_arrow.lint_ignore = True
        center_divider = VGroup(v_div, center_arrow)

        l_head = ar_title(
            "الموقع الرسمي",
            size=52,
            color=CORAL,
            max_width=5.05,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        l_rule = divider(color=CORAL, width=4.45, stroke_width=3.5, opacity=0.90)
        l_line1 = fit_arabic_text(
            "اقتصاد وحوكمة",
            max_width=5.05,
            size=38,
            color=C.CREAM,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        l_line2 = fit_arabic_text(
            "حذف «العلوم»",
            max_width=5.05,
            size=38,
            color=CORAL,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        l_pillars = _scope_pillars_visual(contracted=True)
        left_side = rtl_stack(l_head, l_rule, l_line1, l_line2, l_pillars, buff=0.26, aligned_edge=RIGHT)

        split_page = VGroup(left_side, center_divider, right_side).arrange(RIGHT, buff=0.28)
        grid.place_in_body(split_page, header_mob=hdr, gap=0.18, align="CENTER", valign="CENTER")
        return (
            plate,
            hdr,
            (
                r_head,
                r_rule,
                r_line1,
                r_line2,
                r_pillars,
                v_div,
                center_arrow,
                l_head,
                l_rule,
                l_line1,
                l_line2,
                l_pillars,
                split_page,
            ),
        )

    def construct(self):
        (
            plate,
            hdr,
            (
                r_head,
                r_rule,
                r_line1,
                r_line2,
                r_pillars,
                v_div,
                center_arrow,
                l_head,
                l_rule,
                l_line1,
                l_line2,
                l_pillars,
                _split_page,
            ),
        ) = self.build()
        chunks = [
            hdr,
            r_head,
            r_rule,
            r_line1,
            r_line2,
            r_pillars,
            v_div,
            center_arrow,
            l_head,
            l_rule,
            l_line1,
            l_line2,
            l_pillars,
        ]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s07.keep")
            scene.play(
                pop_in(hdr, shift=UP * 0.14),
                Create(v_div),
                pop_in(r_head, shift=UP * 0.14),
                Create(r_rule),
                pop_in(r_line1, shift=LEFT * 0.16),
                pop_in(r_line2, shift=LEFT * 0.16),
                LaggedStart(*[GrowFromCenter(n) for n in r_pillars.nodes], lag_ratio=0.12),
                LaggedStart(*[Create(lnk) for lnk in r_pillars.links], lag_ratio=0.12),
                run_time=scene.dur("s07.keep", cap=1.0),
                rate_func=ease_out_cubic,
            )
            kb_wait(scene, plate, "s07.drop1")
            scene.play(
                GrowFromEdge(center_arrow, RIGHT),
                ShowPassingFlash(v_div.copy().set_color(C.CREAM), time_width=0.45),
                pop_in(l_head, shift=UP * 0.14),
                Create(l_rule),
                pop_in(l_line1, shift=LEFT * 0.16),
                pop_in(l_line2, shift=LEFT * 0.16),
                LaggedStart(*[GrowFromCenter(n) for n in l_pillars.nodes], lag_ratio=0.12),
                LaggedStart(*[Create(lnk) for lnk in l_pillars.links], lag_ratio=0.12),
                run_time=scene.dur("s07.drop1", cap=0.95),
                rate_func=ease_out_cubic,
            )
            kb_wait(scene, plate, "s07.q")
            scene.play(
                LaggedStart(
                    *[Wiggle(s, scale_value=1.18, rotation_angle=0.10) for s in l_pillars.ghost_slashes],
                    lag_ratio=0.16,
                ),
                Circumscribe(l_line2, color=CORAL, fade_out=True),
                Indicate(center_arrow, scale_factor=1.22, color=GOLD),
                plate.animate.scale(1.04),
                run_time=scene.dur("s07.q", cap=0.85),
            )
            lock_2d_hud(scene, plate, *chunks)
            store_shot(scene, Group(plate, *chunks))

        cine(
            self,
            plate,
            None,
            chunks,
            mode="custom",
            begin_cue="s07.plate",
            end_cue="s07.out",
            animate_fn=_animate,
            hud_mobs=chunks,
        )


class S08PaperMaze(ShotScene):
    """4-pillar concrete visual hub anchored to a central Ministry node on the right
    (RTL primary-on-right) with four bespoke concrete visual modules inside 80% safe canvas."""

    @staticmethod
    def _id_card_prop(height: float = 0.62) -> VGroup:
        """Concrete digital-ID card preview for IraqPass (rounded dark-teal ID card with gold chip & biometric bars)."""
        w = height * 1.48
        card = RoundedRectangle(
            width=w,
            height=height,
            corner_radius=0.09,
            fill_color="#0D2B38",
            fill_opacity=0.98,
            stroke_color=TEAL,
            stroke_width=2.4,
        )
        chip = RoundedRectangle(
            width=w * 0.24,
            height=height * 0.34,
            corner_radius=0.03,
            fill_color=GOLD,
            fill_opacity=0.92,
            stroke_width=0,
        ).next_to(card.get_right() + LEFT * 0.10 + UP * 0.06, LEFT, buff=0)
        l1 = Rectangle(width=w * 0.44, height=0.055, fill_color=C.CREAM, fill_opacity=0.92, stroke_width=0)
        l2 = Rectangle(width=w * 0.32, height=0.045, fill_color=TEAL, fill_opacity=0.88, stroke_width=0)
        bars = VGroup(l1, l2).arrange(DOWN, buff=0.06, aligned_edge=RIGHT)
        bars.next_to(card.get_left() + RIGHT * 0.10, RIGHT, buff=0)
        return VGroup(card, chip, bars)

    @staticmethod
    def _revenue_bars_prop(height: float = 0.62) -> VGroup:
        """Concrete non-oil revenue ascending bar graphic."""
        w = height * 1.48
        frame = RoundedRectangle(
            width=w,
            height=height,
            corner_radius=0.09,
            fill_color="#241038",
            fill_opacity=0.96,
            stroke_color=CORAL,
            stroke_width=2.4,
        )
        b1 = Rectangle(width=0.14, height=height * 0.28, fill_color=SKY, fill_opacity=0.85, stroke_width=0)
        b2 = Rectangle(width=0.14, height=height * 0.46, fill_color=GOLD, fill_opacity=0.90, stroke_width=0)
        b3 = Rectangle(width=0.14, height=height * 0.66, fill_color=CORAL, fill_opacity=0.98, stroke_width=0)
        bars = VGroup(b1, b2, b3).arrange(RIGHT, buff=0.08, aligned_edge=DOWN)
        bars.next_to(frame.get_bottom() + UP * 0.10, UP, buff=0)
        return VGroup(frame, bars)

    @staticmethod
    def _cashless_terminal_prop(height: float = 0.62) -> VGroup:
        """Concrete cashless POS terminal indicator with contactless NFC arcs."""
        w = height * 1.48
        frame = RoundedRectangle(
            width=w,
            height=height,
            corner_radius=0.09,
            fill_color="#231838",
            fill_opacity=0.96,
            stroke_color=GOLD,
            stroke_width=2.4,
        )
        screen = RoundedRectangle(
            width=w * 0.38,
            height=height * 0.56,
            corner_radius=0.04,
            fill_color="#0D2B38",
            fill_opacity=0.96,
            stroke_color=GOLD,
            stroke_width=1.6,
        ).next_to(frame.get_right() + LEFT * 0.10, LEFT, buff=0)
        arcs = VGroup(
            Arc(radius=0.09, start_angle=-math.pi * 0.35, angle=math.pi * 0.70, color=GOLD, stroke_width=2.2),
            Arc(radius=0.17, start_angle=-math.pi * 0.35, angle=math.pi * 0.70, color=TEAL, stroke_width=2.2),
        )
        arcs.next_to(frame.get_left() + RIGHT * 0.14, RIGHT, buff=0)
        return VGroup(frame, screen, arcs)

    @staticmethod
    def _server_stack_prop(height: float = 0.62) -> VGroup:
        """Concrete local cloud 3-tier server rack stack with glowing SKY status LEDs."""
        w = height * 1.48
        frame = RoundedRectangle(
            width=w,
            height=height,
            corner_radius=0.09,
            fill_color="#121B3A",
            fill_opacity=0.96,
            stroke_color=SKY,
            stroke_width=2.4,
        )
        blades = VGroup()
        for col in (SKY, TEAL, SKY):
            blade = RoundedRectangle(
                width=w * 0.74,
                height=height * 0.19,
                corner_radius=0.03,
                fill_color="#1F2E5C",
                fill_opacity=0.95,
                stroke_color=SKY,
                stroke_width=1.2,
            )
            led = Dot(radius=0.032, color=col).next_to(blade.get_right() + LEFT * 0.06, LEFT, buff=0)
            blades.add(VGroup(blade, led))
        blades.arrange(DOWN, buff=0.055)
        blades.match_x(frame).match_y(frame)
        return VGroup(frame, blades)

    def build(self):
        plate = _plate("ch08_10/archive_shelves.jpg", darken=0.40, tint=0.32)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "أهداف الوزارة الأربعة",
            accent=GOLD,
            title_size=52,
        )

        # RIGHT (Primary RTL focal object): Central Ministry 4-Pillar Hub
        hub_box = RoundedRectangle(
            width=2.55,
            height=3.95,
            corner_radius=0.20,
            fill_color="#160B35",
            fill_opacity=0.94,
            stroke_color=GOLD,
            stroke_width=3.2,
        )
        hub_top_bar = Rectangle(
            width=2.55,
            height=0.22,
            fill_color=GOLD,
            fill_opacity=0.88,
            stroke_width=0,
        ).align_to(hub_box, UP)
        hub_ring = Circle(
            radius=0.68,
            color=GOLD,
            fill_color="#0D1F34",
            fill_opacity=0.96,
            stroke_width=3.0,
        )
        hub_orbit = Arc(
            radius=0.82,
            start_angle=0.25,
            angle=math.pi * 1.45,
            color=TEAL,
            stroke_width=2.4,
            stroke_opacity=0.85,
        )
        hub_num = fit_arabic_text("4", max_width=1.2, size=56, color=C.GOLD_LIGHT, bg="#0D1F34", max_lines=1, strict_single_line=True)
        hub_num.match_x(hub_ring).match_y(hub_ring)
        hub_crest = VGroup(hub_orbit, hub_ring, hub_num)
        hub_t1 = fit_arabic_text(
            "الوزارة",
            max_width=2.30,
            size=40,
            color=C.CREAM,
            bg="#160B35",
            max_lines=1,
            aligned_edge=ORIGIN,
            strict_single_line=True,
        )
        hub_t2 = fit_arabic_text(
            "4 ركائز",
            max_width=2.30,
            size=38,
            color=C.GOLD_LIGHT,
            bg="#160B35",
            max_lines=1,
            aligned_edge=ORIGIN,
            strict_single_line=True,
        )
        hub_inner = VGroup(hub_crest, hub_t1, hub_t2).arrange(DOWN, buff=0.18)
        hub_inner.next_to(hub_box.get_center() + DOWN * 0.06, ORIGIN, buff=0)
        hub_node = VGroup(hub_box, hub_top_bar, hub_inner)

        # LEFT: 4 Concrete Visual Modules (ID card, revenue bars, POS terminal, server stack)
        def _pillar_module(prop: VGroup, text: str, accent: str) -> VGroup:
            lbl = fit_arabic_text(
                text,
                max_width=6.35,
                size=38,
                color=C.CREAM,
                bg="#160B35",
                max_lines=1,
                aligned_edge=RIGHT,
                strict_single_line=True,
            )
            inner = rtl_row(prop, lbl, buff=0.22)
            panel = RoundedRectangle(
                width=7.85,
                height=0.88,
                corner_radius=0.14,
                fill_color="#160B35",
                fill_opacity=0.90,
                stroke_color=accent,
                stroke_width=2.4,
            )
            inner.next_to(panel.get_right() + LEFT * 0.22, LEFT, buff=0).match_y(panel)
            return VGroup(panel, inner)

        g1 = _pillar_module(self._id_card_prop(), "عراق باس الموحّد", TEAL)
        g2 = _pillar_module(self._revenue_bars_prop(), "إيرادات خارج النفط", CORAL)
        g3 = _pillar_module(self._cashless_terminal_prop(), "تقليل الكاش تدريجياً", GOLD)
        g4 = _pillar_module(self._server_stack_prop(), "توطين البيانات سحابياً", SKY)

        modules_stack = VGroup(g1, g2, g3, g4).arrange(DOWN, buff=0.18, aligned_edge=RIGHT)
        composition = rtl_row(hub_node, modules_stack, buff=0.58, aligned_edge=ORIGIN)
        grid.place_in_body(composition, header_mob=hdr, gap=0.38)

        # Glowing conduits linking the central Ministry Hub to all 4 concrete modules
        conduits = VGroup()
        for mod, col in ((g1, TEAL), (g2, CORAL), (g3, GOLD), (g4, SKY)):
            p0 = RIGHT * float(hub_box.get_left()[0]) + UP * float(mod.get_y() * 0.45 + hub_box.get_y() * 0.55)
            p1 = mod.get_right()
            c1 = p0 + LEFT * 0.26
            c2 = p1 + RIGHT * 0.26
            conduits.add(CubicBezier(p0, c1, c2, p1, color=col, stroke_width=2.8, stroke_opacity=0.85))

        return plate, hdr, (hub_node, conduits, g1, g2, g3, g4)

    def construct(self):
        plate, hdr, (hub_node, conduits, g1, g2, g3, g4) = self.build()
        chunks = [hdr, hub_node, conduits, g1, g2, g3, g4]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s08.citizen")
            scene.play(
                pop_in(hdr, shift=UP * 0.14),
                pop_in(hub_node, shift=LEFT * 0.20),
                LaggedStart(*[Create(c) for c in conduits[:2]], lag_ratio=0.15),
                pop_in(g1, shift=LEFT * 0.18),
                pop_in(g2, shift=LEFT * 0.18),
                plate.animate.scale(1.04),
                run_time=scene.dur("s08.citizen", cap=1.0),
            )
            kb_wait(scene, plate, "s08.path")
            scene.play(
                LaggedStart(*[Create(c) for c in conduits[2:]], lag_ratio=0.15),
                pop_in(g3, shift=LEFT * 0.18),
                pop_in(g4, shift=LEFT * 0.18),
                run_time=scene.dur("s08.path", cap=1.1),
                rate_func=ease_out_cubic,
            )
            kb_wait(scene, plate, "s08.door")
            scene.play(
                LaggedStart(
                    *[ShowPassingFlash(c.copy().set_stroke(GOLD, width=5.0), time_width=0.45) for c in conduits],
                    lag_ratio=0.14,
                ),
                LaggedStart(
                    *[Indicate(m, scale_factor=1.04, color=GOLD) for m in (g1, g2, g3, g4)],
                    lag_ratio=0.14,
                ),
                run_time=scene.dur("s08.door", cap=1.1),
            )
            lock_2d_hud(scene, plate, *chunks)
            store_shot(scene, Group(plate, *chunks))

        cine(
            self,
            plate,
            None,
            chunks,
            mode="custom",
            begin_cue="s08.plate",
            end_cue="s08.out",
            animate_fn=_animate,
            hud_mobs=chunks,
        )


__all__ = [
    "S01Hook",
    "S02NoLaw",
    "S03Pocket",
    "S04Dollar",
    "S05Gtmi",
    "S06Title",
    "S07NameShrink",
    "S08PaperMaze",
    "cue_word_timestamps",
    "kpi_row_rtl",
]
