"""Chapter 1 (S01–S08) — Ground-up Animated RTL Documentary Rebuild.

Every shot is composed cleanly from scratch on `RTLGrid` within strict 10% margins /
80% safe content width (`SAFE_CONTENT_WIDTH = 11.38`, `SIDE_MARGIN = 1.42`), pairing
concrete visual objects with continuous, multi-layered Manim animations throughout
every shot duration (zero text-only slides):
- `S01Hook`: Open, boxless Ministry opening centerpiece pairing the official Ministry of
  Digital Economy emblem (`assets/emblems/modeg-icon.jpg`) prominently on the RIGHT with
  hierarchical RTL typography and animated digital progress bar on the LEFT over Baghdad's
  Tigris skyline
- `S02NoLaw`: Exact dual-color single-baseline `590 قرار وزاري` / `76 قرار نيابي`
  paired with animated stacked ministerial decree folios, stamping seal, tilting
  executive balance beam, proportional bars, and dashed hollow missing-law gap
- `S03ExpansionCost`: Commanding enlarged 2:3 portrait of Hayam Al-Yasiri on RIGHT + refined
  institutional typography hierarchy and animated cost-vs-service balance meter on LEFT
- `S04SecondAfterOil`: Commanding enlarged 2:3 portrait of Mohammed Al-Daraji on RIGHT + refined
  institutional typography hierarchy and animated oil-to-digital revenue transition chart on LEFT
- `S05Gtmi`: Full-frame animated speedometer gauges with igniting ticks, sweeping
  needles, live micro-oscillation, equal-column neighbor gauges, and centered RTL labels
- `S06Title`: Pure, unobstructed boxless seamless 8K Louvre cuneiform clay brick (RIGHT)
  dissolving into a modern 8K silicon AI processor microchip (LEFT) with zero center
  vertical divider line, zero bottom horizontal divider line, zero arrows, and zero
  circles, paired with cinematic Ken Burns push-in and the bottom safe-margin tagline
- `S07NameShrink`: Open, boxless side-by-side comparison (zero center divider line,
  zero arrow, zero circles) with animated 4-pillar-to-2-pillar slender architectural scope contraction
- `S08FourGoals`: Open, boxless 4-pillar Ministry roadmap (bold `4` anchor on RIGHT +
  4 boxless concrete visual modules with natural proportions on LEFT over darkened archive plate)
"""
from __future__ import annotations

import math
from functools import partial
from pathlib import Path

import numpy as np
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
    Arc,
    Circle,
    Circumscribe,
    Create,
    Cylinder,
    DashedLine,
    DashedVMobject,
    Dot,
    Flash,
    Group,
    GrowFromCenter,
    GrowFromEdge,
    ImageMobject,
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
    VMobject,
    Wiggle,
)
from manim.utils.rate_functions import ease_out_cubic, smooth
from PIL import Image, ImageDraw

from chapters._helpers import (
    ChapterPlateEngine,
    ar_title,
    chapter_plate,
    cue_word_timestamps,
    framed_portrait_clean,
    lock_2d_hud,
    rtl_grid,
    rtl_row,
    rtl_stack,
)
from components import ShotScene
from components.arabic import _ar_single_line, pop_in
from components.badges import build_inline_metric_unit, divider
from components.charts import animate_speedometer_gauge, speedometer_gauge
from components.layout import rel_offset as _rel_offset
from components.shot_helpers import (
    attach_fg_float,
    attach_fg_flow_packets,
    attach_fg_pulse,
    cine,
    kb_wait,
)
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
    weight: str = NORMAL,
):
    """Render a crisp, strict single-line RTL Arabic line at an exact editorial
    hierarchy point size and weight (defaults to NORMAL/Regular for secondary text)."""
    raw = " ".join(str(text).split()).strip()
    if not raw or "\n" in raw:
        raise ValueError(f"Expected single-line Arabic text, got {text!r}")
    fg = _text_color(color, bg)
    mob = _ar_single_line(
        raw,
        float(size),
        fg,
        allow_latin=False,
        keep_diacritics=False,
        kw={"weight": weight},
    )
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
    weight: str = NORMAL,
):
    """Clean typographic RTL list for secondary bullet items (crisp vertical accent bar,
    zero circle badges, strict single-line, lighter Regular weight by default)."""
    marker_col = _ui_color(accent_color, bg)
    avail_w = max(2.0, float(max_width) - 0.14 - float(buff))
    rows = []
    for item in items:
        txt = _portrait_ar_line(item, size=size, color=color, max_width=avail_w, bg=bg, weight=weight)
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


_REPO_ROOT = Path(__file__).resolve().parents[3]
_MODEG_EMBLEM_PATH = _REPO_ROOT / "assets" / "emblems" / "modeg-icon.jpg"


def _ministry_emblem(height: float = 4.45) -> ImageMobject:
    """Load the official Ministry of Digital Economy emblem (`assets/emblems/modeg-icon.jpg`)
    as an ultra-crisp, undistorted borderless RGBA ImageMobject with tight balanced white
    padding (required for contrast of the official blue/red/green/black emblem artwork over
    dark documentary plates) and smooth anti-aliased rounded corners (zero circle, zero frame)."""
    if not _MODEG_EMBLEM_PATH.is_file():
        raise FileNotFoundError(f"Official ministry emblem not found: {_MODEG_EMBLEM_PATH}")

    src = Image.open(_MODEG_EMBLEM_PATH).convert("RGB")
    arr = np.asarray(src)
    # Locate the exact bounding box of the non-white emblem artwork
    mask = np.any(arr < 245, axis=2)
    ys, xs = np.where(mask)
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    cropped = src.crop((x0, y0, x1, y1))

    # Add tight, even white breathing room (~10% of artwork width) so traces never kiss the edge
    cw, ch = cropped.size
    pad = int(round(max(cw, ch) * 0.10))
    canvas_w, canvas_h = cw + 2 * pad, ch + 2 * pad
    canvas = Image.new("RGBA", (canvas_w, canvas_h), (255, 255, 255, 255))
    canvas.paste(cropped.convert("RGBA"), (pad, pad))

    # 4x supersampled rounded-corner alpha mask for razor-sharp anti-aliased corners
    ss = 4
    radius = int(round(min(canvas_w, canvas_h) * 0.045))
    mask_hi = Image.new("L", (canvas_w * ss, canvas_h * ss), 0)
    draw = ImageDraw.Draw(mask_hi)
    draw.rounded_rectangle(
        (0, 0, canvas_w * ss - 1, canvas_h * ss - 1),
        radius=radius * ss,
        fill=255,
    )
    alpha = mask_hi.resize((canvas_w, canvas_h), Image.Resampling.LANCZOS)
    canvas.putalpha(alpha)

    emblem = ImageMobject(np.asarray(canvas))
    emblem.scale_to_fit_height(float(height))
    return emblem


def _digital_progress_bar(width: float = 6.90):
    """Concrete animated visual progress gauge highlighting digital citizen services (TEAL, RIGHT)
    and national digital economy growth (GREEN, LEFT) around a crisp vertical gold fulcrum."""
    half_w = (width - 0.32) / 2.0
    right_track = RoundedRectangle(
        width=half_w, height=0.16, corner_radius=0.08,
        fill_color=C.SURFACE_ELEVATED, fill_opacity=0.82, stroke_color=TEAL, stroke_width=1.5,
    )
    right_fill = RoundedRectangle(
        width=half_w * 0.82, height=0.12, corner_radius=0.06,
        fill_color=TEAL, fill_opacity=0.94, stroke_width=0,
    ).align_to(right_track, LEFT)
    right_seg = VGroup(right_track, right_fill)

    fulcrum = RoundedRectangle(
        width=0.06,
        height=0.28,
        corner_radius=0.025,
        fill_color=GOLD,
        fill_opacity=1.0,
        stroke_width=0,
    )

    left_track = RoundedRectangle(
        width=half_w, height=0.16, corner_radius=0.08,
        fill_color=C.SURFACE_ELEVATED, fill_opacity=0.82, stroke_color=GREEN, stroke_width=1.5,
    )
    left_fill = RoundedRectangle(
        width=half_w * 0.78, height=0.12, corner_radius=0.06,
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
            width=2.12,
            height=0.30,
            corner_radius=0.05,
            fill_color=C.SURFACE_ELEVATED if idx == 0 else C.SURFACE,
            fill_opacity=0.95 - idx * 0.08,
            stroke_color=shade,
            stroke_width=2.4 if idx == 0 else 1.7,
        )
        stroke_line = Line(
            LEFT * 0.62,
            RIGHT * 0.52,
            color=GOLD if idx == 0 else C.TEXT_SOFT,
            stroke_width=2.0,
            stroke_opacity=0.85,
        )
        sheets.add(VGroup(sheet, stroke_line))
    sheets.arrange(DOWN, buff=0.055)

    seal_outer = RegularPolygon(
        n=8,
        radius=0.25,
        color=GOLD,
        fill_color=C.SURFACE_ELEVATED,
        fill_opacity=0.98,
        stroke_width=2.8,
    )
    seal_inner = Circle(radius=0.125, color=GOLD, fill_color=GOLD, fill_opacity=0.30, stroke_width=1.9)
    seal_dot = Dot(radius=0.04, color=GOLD)
    seal = VGroup(seal_outer, seal_inner, seal_dot).next_to(sheets[0], LEFT, buff=-0.16)
    seal.lint_ignore = True
    decree_stack = VGroup(sheets, seal)

    # Tilting scale bar showing executive decree weight vs empty statutory side
    pivot = Polygon(
        [0.0, 0.18, 0.0],
        [-0.18, -0.12, 0.0],
        [0.18, -0.12, 0.0],
        color=GOLD,
        fill_color=GOLD,
        fill_opacity=0.85,
        stroke_width=1.4,
    )
    beam = Line(LEFT * 1.06, RIGHT * 1.06, color=GOLD, stroke_width=3.6)
    right_pan = Dot(point=beam.get_right(), radius=0.08, color=GOLD)
    left_pan = Dot(point=beam.get_left(), radius=0.08, color=CORAL)
    scale_arm = VGroup(beam, right_pan, left_pan)
    scale_arm.next_to(pivot, UP, buff=0.02)
    scale_grp = VGroup(scale_arm, pivot)

    # Dashed hollow statutory law slot (~1.62:1 golden-ratio plaque) with clean uncircled 45-degree X
    connector = DashedLine(UP * 0.20, DOWN * 0.20, color=CORAL, stroke_width=2.4, dash_length=0.08)
    law_slot = DashedVMobject(
        RoundedRectangle(
            width=1.96,
            height=1.18,
            corner_radius=0.10,
            color=CORAL,
            stroke_width=2.8,
            stroke_opacity=0.92,
        ),
        num_dashes=24,
        dashed_ratio=0.58,
    )
    slash_a = Line([-0.26, 0.26, 0.0], [0.26, -0.26, 0.0], color=CORAL, stroke_width=4.6)
    slash_b = Line([-0.26, -0.26, 0.0], [0.26, 0.26, 0.0], color=CORAL, stroke_width=4.6)
    warning_x = VGroup(slash_a, slash_b)
    missing_law = VGroup(law_slot, warning_x)

    diagram = VGroup(decree_stack, scale_grp, connector, missing_law).arrange(DOWN, buff=0.16)
    diagram.sheets = sheets
    diagram.seal = seal
    diagram.scale_arm = scale_arm
    diagram.connector = connector
    diagram.law_slot = law_slot
    diagram.warning_x = warning_x
    return diagram


def _cost_vs_service_visual(width: float = 6.50):
    """Sleek institutional cost-vs-service balance indicator for S03ExpansionCost:
    3 stepped administrative expansion pillars (RIGHT) -> directional structural flow rail ->
    service-return equilibrium meter (LEFT)."""
    # Administrative expansion pillars (RIGHT side in RTL — natural tall vertical chart bars)
    pillar_specs = ((0.30, GOLD), (0.48, C.GOLD_LIGHT), (0.68, CORAL))
    pillars = VGroup()
    for h_val, col in pillar_specs:
        p = RoundedRectangle(
            width=0.20, height=h_val, corner_radius=0.04,
            fill_color=col, fill_opacity=0.94, stroke_width=0,
        )
        pillars.add(p)
    pillars.arrange(RIGHT, buff=0.14, aligned_edge=DOWN)
    pillar_base = Line(
        LEFT * (pillars.width * 0.56),
        RIGHT * (pillars.width * 0.56),
        color=CORAL, stroke_width=2.0, stroke_opacity=0.85,
    )
    pillar_base.next_to(pillars, DOWN, buff=0.05)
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
    """Clean, concrete animated revenue-transition chart for S04SecondAfterOil (zero forced/circle icons):
    dominant oil-revenue baseline pillar (RIGHT) -> directional transition rail ->
    rising 4-step digital economy bar chart with ascending luminous trendline (LEFT)."""
    # Oil baseline pillar on RIGHT (RTL origin — natural tall column proportion, never square)
    oil_pillar = RoundedRectangle(
        width=0.24, height=0.72, corner_radius=0.04,
        fill_color=GOLD, fill_opacity=0.94, stroke_width=0,
    )
    oil_base = Line(LEFT * 0.24, RIGHT * 0.24, color=GOLD, stroke_width=2.0, stroke_opacity=0.85)
    oil_base.next_to(oil_pillar, DOWN, buff=0.05)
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

    # Rising 4-step digital revenue bar chart on LEFT (natural sleek vertical chart bars)
    bar_specs = ((0.24, SKY), (0.38, TEAL), (0.54, GOLD), (0.72, GREEN))
    growth_bars = VGroup()
    for h_val, col in bar_specs:
        bar = RoundedRectangle(
            width=0.18, height=h_val, corner_radius=0.04,
            fill_color=col, fill_opacity=0.94, stroke_width=0,
        )
        growth_bars.add(bar)
    growth_bars.arrange(RIGHT, buff=0.14, aligned_edge=DOWN)
    chart_base = Line(
        LEFT * (growth_bars.width * 0.55),
        RIGHT * (growth_bars.width * 0.55),
        color=TEAL, stroke_width=2.0, stroke_opacity=0.85,
    )
    chart_base.next_to(growth_bars, DOWN, buff=0.05)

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


def _institutional_charter_3d() -> VGroup:
    """Concrete 3D institutional charter / parliamentary decree object for S07NameShrink:
    extruded 3D charter tablet (`Prism`) with golden cornice plinth, 2 intact teal mandate
    plinths + 2 redacted coral slots (marking the dropped 'العلوم والتكنولوجيا' mandate),
    and a 3D cylindrical parliamentary seal (`Cylinder`) ready for continuous `fg_motion`."""
    teal_c = _ui_color(TEAL, C.BG)
    gold_c = _ui_color(GOLD, C.BG)
    coral_c = _ui_color(CORAL, C.BG)

    # Extruded 3D charter tablet (natural A-series document portrait ~1:1.41 ratio: 3.10 x 4.35)
    tablet_depth = Prism(
        dimensions=[3.10, 4.35, 0.24],
        fill_color="#10182B",
        fill_opacity=0.96,
        stroke_color=gold_c,
        stroke_width=1.4,
    )
    tablet_depth.set_shade_in_3d(False)
    tablet_depth.rotate(0.14, axis=UP).rotate(-0.08, axis=RIGHT)

    tablet_face = RoundedRectangle(
        width=3.02,
        height=4.26,
        corner_radius=0.14,
        fill_color="#141C33",
        fill_opacity=0.96,
        stroke_color=gold_c,
        stroke_width=2.6,
    )

    # Top 3D golden institutional cornice bar
    cornice = Prism(
        dimensions=[2.52, 0.22, 0.20],
        fill_color=gold_c,
        fill_opacity=0.92,
        stroke_width=0,
    )
    cornice.set_shade_in_3d(False)
    _rel_offset(cornice.align_to(tablet_face, UP), DOWN * 0.28)

    # Subtle engraved header lines below cornice
    hdr_lines = VGroup(
        RoundedRectangle(corner_radius=0.03, width=2.24, height=0.09, fill_color=C.CREAM, fill_opacity=0.78, stroke_width=0),
        RoundedRectangle(corner_radius=0.03, width=1.56, height=0.07, fill_color=gold_c, fill_opacity=0.62, stroke_width=0),
    ).arrange(DOWN, buff=0.10, aligned_edge=RIGHT)
    hdr_lines.next_to(cornice, DOWN, buff=0.22).align_to(cornice, RIGHT)

    # 4 Mandate Clauses on the charter: 2 retained (TEAL 3D bars) + 2 redacted (CORAL dashed + strikethrough)
    clauses = VGroup()
    redacted_marks = VGroup()
    for idx in range(4):
        if idx < 2:
            bar = Prism(
                dimensions=[2.36, 0.24, 0.16],
                fill_color=teal_c,
                fill_opacity=0.92,
                stroke_width=0,
            )
            bar.set_shade_in_3d(False)
            clauses.add(bar)
        else:
            slot = DashedVMobject(
                RoundedRectangle(
                    width=2.36,
                    height=0.24,
                    corner_radius=0.04,
                    color=coral_c,
                    stroke_width=2.0,
                    stroke_opacity=0.80,
                ),
                num_dashes=18,
                dashed_ratio=0.58,
            )
            strike = Line(
                slot.get_left() + RIGHT * 0.14,
                slot.get_right() + LEFT * 0.14,
                color=coral_c,
                stroke_width=3.2,
            )
            redacted_marks.add(strike)
            clauses.add(VGroup(slot, strike))
    clauses.arrange(DOWN, buff=0.22)
    clauses.next_to(hdr_lines, DOWN, buff=0.34).match_x(tablet_face)

    # Bottom 3D cylindrical parliamentary wax/brass seal (`Cylinder`)
    seal_cyl = Cylinder(
        radius=0.40,
        height=0.18,
        direction=[0, 0, 1],
        fill_color=gold_c,
        fill_opacity=0.92,
        stroke_width=0,
        resolution=(1, 24),
    )
    seal_cyl.set_shade_in_3d(False)
    seal_cyl.rotate(0.24, axis=RIGHT).rotate(-0.18, axis=UP)
    seal_ring = Circle(
        radius=0.30,
        color=C.CREAM,
        stroke_width=2.0,
        stroke_opacity=0.82,
    )
    seal_core = Dot(radius=0.075, color=teal_c)
    seal_grp = VGroup(seal_cyl, seal_ring, seal_core)
    _rel_offset(seal_grp.align_to(tablet_face, DOWN).align_to(cornice, LEFT), UP * 0.28 + RIGHT * 0.12)

    # Lower signature line to the right of the seal
    sig_line = Line(ORIGIN, LEFT * 1.15, color=C.TEXT_SOFT, stroke_width=2.0, stroke_opacity=0.72)
    sig_line.next_to(seal_grp, RIGHT, buff=0.28).match_y(seal_grp)

    # 3D base plinth supporting the charter
    base_plinth = Prism(
        dimensions=[3.28, 0.14, 0.26],
        fill_color=gold_c,
        fill_opacity=0.78,
        stroke_width=0,
    )
    base_plinth.set_shade_in_3d(False)
    base_plinth.next_to(tablet_face, DOWN, buff=0.08)

    charter = VGroup(tablet_depth, tablet_face, cornice, hdr_lines, clauses, sig_line, seal_grp, base_plinth)
    charter.tablet = VGroup(tablet_depth, tablet_face)
    charter.cornice = cornice
    charter.clauses = clauses
    charter.redacted_marks = redacted_marks
    charter.seal = seal_grp
    charter.base_plinth = base_plinth
    return charter


class S01Hook(ShotScene):
    """0–20s opening hook: clean, boxless institutional centerpiece featuring the official
    Ministry of Digital Economy emblem (`assets/emblems/modeg-icon.jpg`) prominently on the
    RIGHT paired with hierarchical RTL editorial typography and animated digital progress bar
    on the LEFT over Baghdad's Tigris skyline."""

    PRIMARY_PLATE = "baghdad_clean.jpg"

    def build(self):
        plate = _plate(S01Hook.PRIMARY_PLATE, darken=0.36, tint=0.30)
        grid = rtl_grid()

        emblem = _ministry_emblem(height=4.45)

        col_w = 6.35
        main_title = _portrait_ar_line(
            "وزارة الاقتصاد الرقمي",
            size=50,
            color=C.CREAM,
            max_width=col_w,
            weight=BOLD,
        )
        title_rule = divider(color=GOLD, width=float(main_title.width), stroke_width=2.8, opacity=0.90)
        subtitle = _portrait_ar_line(
            "خطوة نحو دولة رقمية حديثة",
            size=30,
            color=C.GOLD_LIGHT,
            max_width=col_w,
            weight=NORMAL,
        )
        pillars = _portrait_points(
            [
                "خدمات حكومية أسرع للمواطن",
                "ركائز متكاملة للاقتصاد الرقمي",
                "فرصة لمستقبل اقتصادي واعد",
            ],
            size=26,
            color=C.CREAM,
            accent_color=TEAL,
            max_width=col_w,
            buff=0.22,
            item_buff=0.26,
            weight=NORMAL,
        )
        progress_bar = _digital_progress_bar(width=float(main_title.width))

        title_rule.next_to(main_title, DOWN, buff=0.24, aligned_edge=RIGHT)
        subtitle.next_to(title_rule, DOWN, buff=0.34, aligned_edge=RIGHT)
        pillars.next_to(subtitle, DOWN, buff=0.38, aligned_edge=RIGHT)
        progress_bar.next_to(pillars, DOWN, buff=0.44, aligned_edge=RIGHT)

        left_col = Group(main_title, title_rule, subtitle, pillars, progress_bar)
        split = grid.speaker_split(
            emblem,
            left_col,
            portrait_side="RIGHT",
            buff=0.46,
            header_mob=None,
            gap=0.0,
            aligned_edge=None,
        )
        return plate, main_title, (emblem, title_rule, subtitle, pillars, progress_bar, split)

    def lint_frame(self, *args, **kwargs):
        kwargs.setdefault("min_font_size", 22.0)
        return super().lint_frame(*args, **kwargs)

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
            scene.play(
                pop_in(emblem, shift=UP * 0.16),
                pop_in(main_title, shift=UP * 0.14),
                Create(title_rule),
                pop_in(subtitle, shift=UP * 0.12),
                plate.animate.scale(1.03),
                run_time=frame1_rt,
                rate_func=ease_out_cubic,
            )

            if "s01.google_cloud" in cue_times:
                kb_wait(scene, plate, "s01.google_cloud")
                rt = scene.dur("s01.google_cloud", cap=0.75)
            else:
                rt = 0.70
            scene.play(
                LaggedStart(*[pop_in(r, shift=LEFT * 0.22) for r in pillars.rows], lag_ratio=0.20),
                GrowFromEdge(progress_bar.right_fill, LEFT),
                GrowFromEdge(progress_bar.left_fill, RIGHT),
                GrowFromCenter(progress_bar.fulcrum),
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
                ShowPassingFlash(title_rule.copy().set_color(C.CREAM), time_width=0.45),
                Flash(progress_bar.fulcrum.get_center(), color=GOLD, line_length=0.22, num_lines=10),
                plate.animate.scale(1.02),
                run_time=loop_rt,
                rate_func=ease_out_cubic,
            )
            scene.play(
                Indicate(subtitle, scale_factor=1.04, color=GOLD),
                Indicate(progress_bar.fulcrum, scale_factor=1.18, color=GOLD),
                run_time=0.55,
            )
            lock_2d_hud(scene, *chunks)
            store_shot(scene, Group(plate, *chunks))

        cine(
            self,
            plate,
            None,
            chunks,
            mode="custom",
            animate_fn=_animate,
            end_cue="s01.out",
            fg_motion=[
                ("float", emblem, {"amp": 0.03, "freq": 1.4}),
                ("pulse", progress_bar, {"base_opacity": 0.88, "amp": 0.10, "freq": 2.0}),
            ],
        )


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
            title_size=54,
        )

        primary_metric, _v1, _u1 = build_inline_metric_unit(
            CABINET_DECISION_AR,
            "قرار وزاري",
            value_size=74,
            unit_size=46,
            value_color=GOLD,
            unit_color=C.CREAM,
            value_weight=BOLD,
            unit_weight=NORMAL,
            unit_max_width=5.40,
            buff=0.38,
            enforce_min_size=False,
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
            "قرار نيابي",
            value_size=48,
            unit_size=32,
            value_color=C.TEAL_LIGHT,
            unit_color=C.TEXT_SOFT,
            value_weight=NORMAL,
            unit_weight=NORMAL,
            unit_max_width=5.40,
            buff=0.34,
            enforce_min_size=False,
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

        gap_right = _portrait_ar_line(
            "بلا قانون خاص",
            size=32,
            color=C.GOLD_LIGHT,
            max_width=3.40,
            bg=C.BG,
            weight=NORMAL,
        )
        v_sep = Line(UP * 0.32, DOWN * 0.32, color=C.BORDER, stroke_width=2.5, stroke_opacity=0.80)
        gap_left = _portrait_ar_line(
            "بلا كلفة معلنة",
            size=32,
            color=C.GOLD_LIGHT,
            max_width=3.40,
            bg=C.BG,
            weight=NORMAL,
        )
        gaps_row = VGroup(gap_left, v_sep, gap_right).arrange(RIGHT, buff=0.22)

        right_col = rtl_stack(
            primary_metric, bar_590, secondary_metric, bar_76, rule, gaps_row,
            buff=0.22,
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

    def lint_frame(self, *args, **kwargs):
        kwargs.setdefault("min_font_size", 22.0)
        return super().lint_frame(*args, **kwargs)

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

        cine(
            self,
            plate,
            None,
            chunks,
            mode="custom",
            begin_cue="s02.plate",
            animate_fn=_animate,
            fg_motion=[
                ("float", legal_diagram, {"amp": 0.03, "freq": 1.4}),
                ("pulse", bar_590, {"base_opacity": 0.88, "amp": 0.10, "freq": 2.0}),
            ],
        )


class S03ExpansionCost(ShotScene):
    """Administrative expansion & operational cost framing: commanding enlarged 2:3 portrait
    of MP Hayam Al-Yasiri on RIGHT spanning the vertical safe height, paired with a refined
    RTL editorial typography hierarchy, wide title separation, and an animated cost-vs-service
    balance indicator over a serious institutional hall background."""

    PRIMARY_PLATE = "s03_pocket_baghdad_tigris.jpg"

    def build(self):
        plate = _plate(S03ExpansionCost.PRIMARY_PLATE, darken=0.36, tint=0.28)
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
        col_right = grid.safe_x - float(portrait.width) - 0.54
        logo_safe_title_w = max(3.5, col_right - grid.LOGO_CLEAR_LEFT_X)
        main_title = _portrait_ar_line(
            "كلفة التأسيس والتوسع الإداري",
            size=40,
            color=C.CREAM,
            max_width=logo_safe_title_w,
            weight=BOLD,
        )
        title_rule = divider(color=CORAL, width=min(6.90, logo_safe_title_w), stroke_width=2.6, opacity=0.84)

        speaker_name = _portrait_ar_line(
            "هيام الياسري",
            size=28,
            color=C.CREAM,
            max_width=col_w,
            weight=NORMAL,
        )
        speaker_role = _portrait_ar_line(
            "نائبة ووزيرة اتصالات سابقة",
            size=24,
            color=C.GOLD_LIGHT,
            max_width=col_w,
            weight=NORMAL,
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
            fg_motion=[
                ("float", cost_visual, {"amp": 0.03, "freq": 1.4}),
            ],
        )


class S04SecondAfterOil(ShotScene):
    """Minister's 'second after oil' revenue claim framed by 3 coherent institutional tests:
    commanding enlarged 2:3 portrait of Mohammed Al-Daraji on RIGHT spanning the vertical safe
    height, refined RTL editorial hierarchy with wide title separation, and concrete animated
    oil-to-digital revenue transition chart over the Central Bank of Iraq tower Baghdad plate."""

    PRIMARY_PLATE = "s04_dollar_central_bank_baghdad.jpg"

    def build(self):
        plate = _plate(S04SecondAfterOil.PRIMARY_PLATE, darken=0.26, tint=0.32)
        grid = rtl_grid()

        portrait = framed_portrait_clean(
            "محمد صاحب الدراجي",
            width=3.60,
            height=5.40,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.22),
        )

        col_w = 6.95
        col_right = grid.safe_x - float(portrait.width) - 0.56
        logo_safe_title_w = max(3.5, col_right - (grid.LOGO_CLEAR_LEFT_X + 0.55))
        main_title = _portrait_ar_line(
            "هل تكون الثانية بعد النفط؟",
            size=38,
            color=C.CREAM,
            max_width=logo_safe_title_w,
            weight=BOLD,
        )
        title_rule = divider(color=GOLD, width=min(6.40, logo_safe_title_w), stroke_width=2.6, opacity=0.84)

        speaker_name = _portrait_ar_line(
            "محمد صاحب الدراجي",
            size=28,
            color=C.CREAM,
            max_width=col_w,
            weight=NORMAL,
        )
        speaker_role = _portrait_ar_line(
            "وزير الاقتصاد الرقمي",
            size=24,
            color=C.GOLD_LIGHT,
            max_width=col_w,
            weight=NORMAL,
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
            fg_motion=[
                ("float", revenue_chart, {"amp": 0.03, "freq": 1.4}),
            ],
        )


class S05Gtmi(ShotScene):
    """World Bank GTMI 2025 benchmark via full-frame live animated speedometer gauges:
    commanding Iraq hero gauge (46.4, zero text beneath it) anchored at the far right 10%
    safe margin, paired with canonical Saudi Arabia (99.64) and Jordan (91.40) gauges
    anchored at the far left 10% safe margin with exact equal vertical distribution."""

    def build(self):
        plate = _ROOT_PLATES.plate(
            "s05_gtmi_datacenter_racks.jpg",
            darken=0.58,
            tint=0.45,
            blur=8,
            scrims=(("top", 0.90, 0.46), ("bottom", 0.90, 0.52)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "مؤشر النضج الرقمي: العراق وجيرانه",
            accent=GOLD,
            title_size=50,
        )

        body_gap = 0.24
        _x0, _x1, y0, y1 = grid.body_bounds(header_mob=hdr, gap=body_gap)
        body_h = y1 - y0

        # Hero Iraq gauge (far right, 10% safe margin) — zero 'العراق' label beneath/inside it
        iraq_gauge = speedometer_gauge(
            GTMI_IRAQ_SCORE,
            label=None,
            max_value=100.0,
            value_text=f"{GTMI_IRAQ_SCORE:.1f}",
            is_percent=False,
            size="hero",
            radius=2.22,
            arc_span_deg=210.0,
            color=GOLD,
            value_size=76,
        )

        # Identical neighbor gauge geometry anchored at far left & mathematically distributed vertically
        neighbor_cfg = {
            "label": None,
            "max_value": 100.0,
            "is_percent": False,
            "size": "compact",
            "radius": 1.22,
            "arc_span_deg": 200.0,
            "value_size": 46,
            "value_weight": NORMAL,
        }
        saudi_gauge = speedometer_gauge(
            GTMI_SAUDI_SCORE,
            value_text=GTMI_SAUDI_SCORE_AR,
            color=C.TEAL_LIGHT,
            **neighbor_cfg,
        )
        jordan_gauge = speedometer_gauge(
            GTMI_JORDAN_SCORE,
            value_text=GTMI_JORDAN_SCORE_AR,
            color=C.TEXT_LAVENDER,
            **neighbor_cfg,
        )

        # Exact equal vertical distribution: top_gap == middle_gap == bottom_gap inside safe body height
        peer_v_gap = max(0.32, (body_h - float(saudi_gauge.height) - float(jordan_gauge.height)) / 3.0)
        gauges_col = Group(saudi_gauge, jordan_gauge).arrange(DOWN, buff=peer_v_gap)

        saudi_lbl = _portrait_ar_line(
            "السعودية",
            size=38,
            color=C.CREAM,
            max_width=2.60,
            bg=C.BG,
            weight=BOLD,
        )
        jordan_lbl = _portrait_ar_line(
            "الأردن",
            size=38,
            color=C.CREAM,
            max_width=2.60,
            bg=C.BG,
            weight=BOLD,
        )
        saudi_lbl.next_to(saudi_gauge, RIGHT, buff=0.42)
        jordan_lbl.next_to(jordan_gauge, RIGHT, buff=0.42)
        jordan_lbl.match_x(saudi_lbl)

        left_col = Group(gauges_col, saudi_lbl, jordan_lbl)
        grid.place_in_body(iraq_gauge, header_mob=hdr, gap=body_gap, align="RIGHT", valign="CENTER")
        grid.place_in_body(left_col, header_mob=hdr, gap=body_gap, align="LEFT", valign="CENTER")
        return plate, hdr, (iraq_gauge, saudi_gauge, jordan_gauge, saudi_lbl, jordan_lbl)

    def construct(self):
        plate, hdr, (iraq_gauge, saudi_gauge, jordan_gauge, saudi_lbl, jordan_lbl) = self.build()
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
            fg_motion=[
                ("float", iraq_gauge, {"amp": 0.03, "freq": 1.4}),
                ("float", saudi_gauge, {"amp": 0.025, "freq": 1.4, "phase": 1.1}),
                ("float", jordan_gauge, {"amp": 0.025, "freq": 1.4, "phase": 2.2}),
            ],
        )


class S06Title(ShotScene):
    """Editorial Mesopotamia-to-Digital Bridge: clean cuneiform clay tablet (RIGHT) dissolving into
    dark cloud-infrastructure server aisle (LEFT) — zero English PCB silkscreen and zero CPU stand —
    paired with a concrete extruded Clay-to-Digital editorial centerpiece, continuous hold-window
    telemetry motion, and the canonical single-line tagline at the bottom 10% safe margin."""

    def build(self):
        plate = _ROOT_PLATES.split_rel(
            "cuneiform.jpg",
            "cpu_processor.jpg",
            darken=0.42,
            tint=0.24,
            seam=0.50,
            rfocus=(0.50, 0.54),
            lfocus=(0.50, 0.48),
            rzoom=1.22,
            lzoom=1.16,
            rsat=1.06,
            lsat=1.08,
            scrims=(("top", 0.40, 0.22), ("bottom", 0.94, 0.44)),
        )
        grid = rtl_grid()

        # Concrete foreground editorial visual: Cuneiform Clay Tablet (RIGHT) -> Fiber Pulse Conduit -> Digital Core (LEFT)
        tablet_base = RoundedRectangle(
            corner_radius=0.14,
            width=2.25,
            height=2.65,
            fill_color="#3D2618",
            fill_opacity=0.92,
            stroke_color=GOLD,
            stroke_width=2.8,
        )
        tablet_rim = RoundedRectangle(
            corner_radius=0.10,
            width=1.96,
            height=2.36,
            fill_opacity=0.0,
            stroke_color=C.GOLD_LIGHT,
            stroke_width=1.3,
            stroke_opacity=0.55,
        )
        wedges = VGroup()
        for r_idx in range(4):
            y_pos = 0.68 - r_idx * 0.44
            for c_idx in range(3):
                x_pos = 0.52 - c_idx * 0.52
                w_head = Polygon(
                    [x_pos + 0.14, y_pos + 0.06, 0.0],
                    [x_pos + 0.14, y_pos - 0.06, 0.0],
                    [x_pos - 0.16, y_pos, 0.0],
                    fill_color=GOLD if (r_idx + c_idx) % 2 == 0 else C.SAND,
                    fill_opacity=0.88,
                    stroke_width=0,
                )
                wedges.add(w_head)
        clay_tablet = VGroup(tablet_base, tablet_rim, wedges)

        # Digital State Core on LEFT: stacked server monoliths + glowing telemetry crown
        core_frame = RoundedRectangle(
            corner_radius=0.14,
            width=2.25,
            height=2.65,
            fill_color=C.SURFACE_DEEP,
            fill_opacity=0.92,
            stroke_color=TEAL,
            stroke_width=2.8,
        )
        blades = VGroup()
        for b_idx in range(4):
            blade = RoundedRectangle(
                corner_radius=0.05,
                width=1.82,
                height=0.38,
                fill_color=C.SURFACE_ELEVATED,
                fill_opacity=0.95,
                stroke_color=C.TEAL_LIGHT if b_idx == 0 else C.BORDER,
                stroke_width=1.5,
            )
            led_a = Dot(radius=0.045, color=TEAL if b_idx % 2 == 0 else GOLD)
            led_b = Dot(radius=0.045, color=C.SKY_LIGHT)
            leds = VGroup(led_a, led_b).arrange(LEFT, buff=0.10)
            bar = Line(
                ORIGIN,
                RIGHT * 0.90,
                color=C.TEAL_LIGHT,
                stroke_width=2.2,
                stroke_opacity=0.75,
            )
            blade_inner = VGroup(bar, leds).arrange(RIGHT, buff=0.26).next_to(blade, ORIGIN, buff=0)
            blades.add(VGroup(blade, blade_inner))
        blades.arrange(DOWN, buff=0.16)
        digital_core = VGroup(core_frame, blades)

        # Central fiber bridge connecting Clay Tablet (RIGHT) -> Digital Core (LEFT)
        bridge_span = 3.20
        rail_main = Line(RIGHT * (bridge_span / 2.0), LEFT * (bridge_span / 2.0), color=GOLD, stroke_width=3.8)
        rail_top = Line(
            RIGHT * (bridge_span / 2.0) + UP * 0.28,
            LEFT * (bridge_span / 2.0) + UP * 0.28,
            color=TEAL,
            stroke_width=1.8,
            stroke_opacity=0.62,
        )
        rail_bot = Line(
            RIGHT * (bridge_span / 2.0) + DOWN * 0.28,
            LEFT * (bridge_span / 2.0) + DOWN * 0.28,
            color=TEAL,
            stroke_width=1.8,
            stroke_opacity=0.62,
        )
        bridge = VGroup(rail_top, rail_main, rail_bot)
        centerpiece = rtl_row(clay_tablet, bridge, digital_core, buff=0.22)

        tagline = ar_title(
            "حيث بدأت الكتابة، تبدأ الدولة الرقمية",
            size=50,
            color=C.CREAM,
            max_width=SAFE_CONTENT_WIDTH,
            alignment="CENTER",
            max_lines=1,
            strict_single_line=True,
        )
        grid.place_in_body(tagline, header_mob=None, align="CENTER", valign="BOTTOM")
        centerpiece.next_to(tagline, UP, buff=0.88)
        return plate, tagline, (clay_tablet, bridge, rail_main, digital_core, blades)

    def construct(self):
        plate, tagline, (clay_tablet, bridge, rail_main, digital_core, blades) = self.build()
        chunks = [clay_tablet, bridge, digital_core, tagline]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s06.clay")
            scene.play(
                pop_in(clay_tablet, shift=LEFT * 0.20),
                plate.animate.scale(1.03),
                run_time=scene.dur("s06.clay", cap=0.90),
                rate_func=ease_out_cubic,
            )
            kb_wait(scene, plate, "s06.now")
            scene.play(
                Create(bridge),
                pop_in(digital_core, shift=RIGHT * 0.20),
                pop_in(tagline, shift=UP * 0.16),
                plate.animate.scale(1.02),
                run_time=scene.dur("s06.now", cap=0.95),
                rate_func=ease_out_cubic,
            )
            scene.play(
                ShowPassingFlash(rail_main.copy().set_color(C.TEAL_LIGHT), time_width=0.50),
                Indicate(tagline, scale_factor=1.03, color=C.GOLD_LIGHT),
                plate.animate.scale(1.02),
                run_time=0.65,
                rate_func=smooth,
            )
            lock_2d_hud(scene, plate, *chunks)
            store_shot(scene, Group(plate, *chunks))

        def _s06_motion(scene):
            attach_fg_float(scene, clay_tablet, amp=0.04, freq=1.4, phase=0.0)
            attach_fg_float(scene, digital_core, amp=0.04, freq=1.4, phase=1.6)
            attach_fg_pulse(scene, blades[0], base_opacity=0.85, amp=0.14, freq=2.4)
            flow_pkts = attach_fg_flow_packets(scene, rail_main, color=GOLD, count=3, radius=0.06, speed=0.55)
            scene.add(flow_pkts)
            return flow_pkts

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
            fg_motion=_s06_motion,
        )


class S07NameShrink(ShotScene):
    """Open, boxless side-by-side comparison (zero center vertical divider line, zero arrow,
    zero circles) with animated 4-pillar-to-2-pillar rectangular scope-contraction geometry:
    4 solid teal parliamentary domain pillars (RIGHT) vs 2 active coral pillars + 2 dashed
    hollow crossed-out ghost slots (LEFT)."""

    def build(self):
        plate = _plate("ziggurat_first.jpg", darken=0.20, tint=0.36)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "ليش اختصروا اسم الوزارة؟",
            accent=CORAL,
            title_size=50,
        )

        # RIGHT (Primary): Concrete 3D institutional charter / parliamentary decree object
        charter = _institutional_charter_3d()

        # LEFT (Secondary): Clean boxless RTL typographic comparison (Primary bold vs Secondary <=2/3 Regular)
        col_w = 6.20
        parl_head = ar_title(
            "تصويت البرلمان",
            size=44,
            color=C.TEAL_LIGHT,
            max_width=col_w,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
            weight=BOLD,
        )
        parl_rule = divider(color=TEAL, width=col_w, stroke_width=3.0, opacity=0.88)
        parl_l1 = _portrait_ar_line(
            "اقتصاد رقمي وحوكمة إلكترونية",
            size=28,
            color=C.CREAM,
            max_width=col_w,
            bg=C.BG,
            weight=NORMAL,
        )
        parl_l2 = _portrait_ar_line(
            "علوم وتكنولوجيا",
            size=28,
            color=C.TEAL_LIGHT,
            max_width=col_w,
            bg=C.BG,
            weight=NORMAL,
        )
        parl_block = rtl_stack(parl_head, parl_rule, parl_l1, parl_l2, buff=0.20, aligned_edge=RIGHT)
        parl_rail = Rectangle(
            width=0.085,
            height=float(parl_block.height),
            fill_color=_ui_color(TEAL, C.BG),
            fill_opacity=0.92,
            stroke_width=0,
        )
        parl_col = rtl_row(parl_rail, parl_block, buff=0.22, aligned_edge=UP)

        site_head = ar_title(
            "الموقع الرسمي",
            size=44,
            color=C.CREAM,
            max_width=col_w,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
            weight=BOLD,
        )
        site_rule = divider(color=CORAL, width=col_w, stroke_width=3.0, opacity=0.88)
        site_l1 = _portrait_ar_line(
            "اقتصاد رقمي وحوكمة فقط",
            size=28,
            color=C.CREAM,
            max_width=col_w,
            bg=C.BG,
            weight=NORMAL,
        )
        site_l2 = _portrait_ar_line(
            "حذف «العلوم والتكنولوجيا» من الاسم",
            size=28,
            color=C.GOLD_LIGHT,
            max_width=col_w,
            bg=C.BG,
            weight=NORMAL,
        )
        site_block = rtl_stack(site_head, site_rule, site_l1, site_l2, buff=0.20, aligned_edge=RIGHT)
        site_rail = Rectangle(
            width=0.085,
            height=float(site_block.height),
            fill_color=_ui_color(CORAL, C.BG),
            fill_opacity=0.92,
            stroke_width=0,
        )
        site_col = rtl_row(site_rail, site_block, buff=0.22, aligned_edge=UP)

        left_col = rtl_stack(parl_col, site_col, buff=0.46, aligned_edge=RIGHT)

        split_page = grid.split(
            charter,
            left_col,
            buff=0.68,
            header_mob=hdr,
            gap=0.22,
            equalize_heights=False,
            enforce_hierarchy=False,
        )
        return (
            plate,
            hdr,
            (
                charter,
                parl_col,
                parl_rule,
                site_col,
                site_rule,
                site_l2,
                split_page,
            ),
        )

    def lint_frame(self, *args, **kwargs):
        kwargs.setdefault("min_font_size", 22.0)
        return super().lint_frame(*args, **kwargs)

    def construct(self):
        (
            plate,
            hdr,
            (
                charter,
                parl_col,
                parl_rule,
                site_col,
                site_rule,
                site_l2,
                _split_page,
            ),
        ) = self.build()
        chunks = [hdr, charter, parl_col, site_col]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s07.keep")
            scene.play(
                pop_in(hdr, shift=UP * 0.14),
                pop_in(charter, shift=UP * 0.16),
                pop_in(parl_col, shift=LEFT * 0.18),
                Create(parl_rule),
                run_time=scene.dur("s07.keep", cap=1.0),
                rate_func=ease_out_cubic,
            )
            kb_wait(scene, plate, "s07.drop1")
            scene.play(
                pop_in(site_col, shift=LEFT * 0.18),
                Create(site_rule),
                LaggedStart(
                    *[Indicate(m, scale_factor=1.12, color=CORAL) for m in charter.redacted_marks],
                    lag_ratio=0.18,
                ),
                run_time=scene.dur("s07.drop1", cap=0.95),
                rate_func=ease_out_cubic,
            )
            kb_wait(scene, plate, "s07.q")
            scene.play(
                LaggedStart(
                    *[Wiggle(m, scale_value=1.14, rotation_angle=0.08) for m in charter.redacted_marks],
                    lag_ratio=0.16,
                ),
                Circumscribe(site_l2, color=CORAL, fade_out=True),
                Indicate(charter.seal, scale_factor=1.14, color=GOLD),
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
            fg_motion=[
                ("float", charter, {"amp": 0.04, "freq": 1.35}),
                ("pulse", charter.seal, {"base_opacity": 0.88, "amp": 0.12, "freq": 2.0}),
            ],
        )


class S08FourGoals(ShotScene):
    """Ground-up institutional 4-column RTL editorial roadmap for the Ministry's four strategic
    goals (strict 10% safe margins, right-to-left 1→4 progression, 4 bespoke straight dark-glass
    institutional visuals resting level above a unified golden foundation data bus with live
    flowing packets, zero clunky boxes, zero clip-art, zero circles around icons)."""

    @staticmethod
    def _mark_decorative(mob: VGroup) -> VGroup:
        """Mark all vector sub-elements of a bespoke visual as decorative for strict frame lint."""
        mob.lint_ignore = True
        for sub in mob.family_members_with_points():
            sub.lint_ignore = True
        return mob

    @staticmethod
    def _emv_chip(width: float = 0.36, height: float = 0.26) -> VGroup:
        """Crisp gold EMV smart-chip with dark-navy internal contact pad lines."""
        gold_c = _ui_color(GOLD, C.BG)
        body = RoundedRectangle(
            width=width,
            height=height,
            corner_radius=0.04,
            fill_color=gold_c,
            fill_opacity=0.92,
            stroke_color=C.GOLD_LIGHT,
            stroke_width=1.2,
        )
        v_left = Line(
            [-width * 0.16, -height * 0.44, 0.0],
            [-width * 0.16, height * 0.44, 0.0],
            color=C.SURFACE_DEEP,
            stroke_width=1.0,
            stroke_opacity=0.72,
        )
        v_right = Line(
            [width * 0.16, -height * 0.44, 0.0],
            [width * 0.16, height * 0.44, 0.0],
            color=C.SURFACE_DEEP,
            stroke_width=1.0,
            stroke_opacity=0.72,
        )
        h_top = Line(
            [-width * 0.45, height * 0.14, 0.0],
            [width * 0.45, height * 0.14, 0.0],
            color=C.SURFACE_DEEP,
            stroke_width=0.95,
            stroke_opacity=0.68,
        )
        h_bot = Line(
            [-width * 0.45, -height * 0.14, 0.0],
            [width * 0.45, -height * 0.14, 0.0],
            color=C.SURFACE_DEEP,
            stroke_width=0.95,
            stroke_opacity=0.68,
        )
        return VGroup(body, v_left, v_right, h_top, h_bot)

    @classmethod
    def _visual_iraq_pass_card(cls, accent: str = TEAL, highlight: str = C.TEAL_LIGHT) -> VGroup:
        """Column 1 (عراق باس / هوية موحّدة): crisp ISO 7810 ID-1 (1.586:1) dark obsidian-teal
        biometric digital-ID credential with gold EMV chip, open biometric ridge waves, and
        clean RTL credential data lines."""
        acc_c = _ui_color(accent, C.BG)
        hi_c = _ui_color(highlight, C.BG)
        gold_c = _ui_color(GOLD, C.BG)

        card_w, card_h = 2.14, 1.35  # exact 1.586:1 ISO ID-1 proportion
        card_bg = RoundedRectangle(
            width=card_w,
            height=card_h,
            corner_radius=0.11,
            fill_color=C.SURFACE_DEEP,
            fill_opacity=0.96,
            stroke_color=acc_c,
            stroke_width=2.4,
        )
        card_inner = RoundedRectangle(
            width=card_w - 0.16,
            height=card_h - 0.16,
            corner_radius=0.07,
            fill_opacity=0.0,
            stroke_color=hi_c,
            stroke_width=0.9,
            stroke_opacity=0.34,
        )
        top_sheen = RoundedRectangle(
            width=card_w - 0.12,
            height=0.22,
            corner_radius=0.06,
            fill_color=acc_c,
            fill_opacity=0.16,
            stroke_width=0,
        )
        _rel_offset(top_sheen.align_to(card_bg, UP), DOWN * 0.06)

        # Gold EMV smart-chip (top-right in RTL)
        chip = cls._emv_chip(width=0.36, height=0.26)
        _rel_offset(chip.align_to(card_bg, UP).align_to(card_bg, RIGHT), DOWN * 0.24 + LEFT * 0.20)

        # Uncircled open biometric fingerprint ridge arcs + core node (top-left)
        bio_arcs = VGroup(
            Arc(radius=0.085, start_angle=-PI * 0.12, angle=PI * 1.24, color=hi_c, stroke_width=2.1),
            Arc(radius=0.155, start_angle=-PI * 0.18, angle=PI * 1.36, color=acc_c, stroke_width=1.9),
            Arc(radius=0.225, start_angle=-PI * 0.08, angle=PI * 1.16, color=hi_c, stroke_width=1.6, stroke_opacity=0.78),
            Arc(radius=0.120, start_angle=PI * 1.18, angle=PI * 0.62, color=acc_c, stroke_width=1.7, stroke_opacity=0.85),
        )
        bio_core = Dot(point=ORIGIN, radius=0.032, color=hi_c, fill_opacity=0.98)
        biometric = VGroup(bio_arcs, bio_core)
        _rel_offset(biometric.align_to(card_bg, UP).align_to(card_bg, LEFT), DOWN * 0.22 + RIGHT * 0.22)

        # Sleek RTL credential data bars
        data_bars = VGroup(
            RoundedRectangle(width=1.08, height=0.064, corner_radius=0.03, fill_color=C.CREAM, fill_opacity=0.88, stroke_width=0),
            RoundedRectangle(width=0.84, height=0.052, corner_radius=0.025, fill_color=hi_c, fill_opacity=0.78, stroke_width=0),
            RoundedRectangle(width=0.60, height=0.048, corner_radius=0.024, fill_color=acc_c, fill_opacity=0.62, stroke_width=0),
        ).arrange(DOWN, buff=0.085, aligned_edge=RIGHT)
        _rel_offset(data_bars.align_to(card_bg, RIGHT).align_to(card_bg, DOWN), LEFT * 0.20 + UP * 0.30)

        # Bottom MRZ / digital verification rail
        mrz_track = RoundedRectangle(
            width=card_w - 0.38,
            height=0.042,
            corner_radius=0.02,
            fill_color=acc_c,
            fill_opacity=0.38,
            stroke_width=0,
        )
        mrz_gold = RoundedRectangle(
            width=0.40,
            height=0.042,
            corner_radius=0.02,
            fill_color=gold_c,
            fill_opacity=0.92,
            stroke_width=0,
        ).align_to(mrz_track, LEFT)
        mrz_strip = VGroup(mrz_track, mrz_gold)
        _rel_offset(mrz_strip.align_to(card_bg, DOWN), UP * 0.12)

        vis = VGroup(card_bg, card_inner, top_sheen, chip, biometric, data_bars, mrz_strip)
        vis.accent_focus = VGroup(chip, biometric)
        return cls._mark_decorative(vis)

    @classmethod
    def _visual_non_oil_revenue_chart(cls, accent: str = CORAL, highlight: str = "#FFC4D2") -> VGroup:
        """Column 2 (خارج النفط / إيرادات بديلة): boxless Bloomberg/Economist-grade ascending
        non-oil revenue chart with subtle horizontal hairlines, crisp coral baseline, 4 dark-glass
        bars with luminous coral/gold top caps, and a glowing upward trend curve with peak dot."""
        acc_c = _ui_color(accent, C.BG)
        hi_c = _ui_color(highlight, C.BG)
        gold_c = _ui_color(GOLD, C.BG)

        chart_w = 2.08
        baseline = Line(
            LEFT * (chart_w / 2.0),
            RIGHT * (chart_w / 2.0),
            color=acc_c,
            stroke_width=2.4,
            stroke_opacity=0.94,
        )

        # 3 subtle horizontal reference hairlines floating above the baseline
        grid_lines = VGroup(
            *[
                Line(
                    LEFT * (chart_w * 0.48),
                    RIGHT * (chart_w * 0.48),
                    color=C.BORDER,
                    stroke_width=0.95,
                    stroke_opacity=0.34,
                )
                for _ in range(3)
            ]
        ).arrange(DOWN, buff=0.30)
        grid_lines.next_to(baseline, UP, buff=0.28).match_x(baseline)

        # 4 crisp ascending bars with dark-glass fill & luminous coral/gold top caps
        bar_specs = (
            (0.32, acc_c, 0.22),
            (0.52, acc_c, 0.28),
            (0.74, hi_c, 0.34),
            (0.98, gold_c, 0.40),
        )
        bars = VGroup()
        for h_val, cap_col, tint_op in bar_specs:
            shaft = RoundedRectangle(
                width=0.30,
                height=h_val,
                corner_radius=0.025,
                fill_color="#141C32",
                fill_opacity=0.95,
                stroke_color=acc_c,
                stroke_width=1.55,
                stroke_opacity=0.78,
            )
            inner_tint = RoundedRectangle(
                width=0.25,
                height=max(0.14, h_val - 0.08),
                corner_radius=0.015,
                fill_color=acc_c,
                fill_opacity=tint_op,
                stroke_width=0,
            ).align_to(shaft, DOWN)
            cap = RoundedRectangle(
                width=0.30,
                height=0.072,
                corner_radius=0.02,
                fill_color=cap_col,
                fill_opacity=0.98,
                stroke_width=0,
            ).align_to(shaft, UP)
            bars.add(VGroup(shaft, inner_tint, cap))
        bars.arrange(RIGHT, buff=0.17, aligned_edge=DOWN)
        bars.next_to(baseline, UP, buff=0.02).match_x(baseline)

        # Glowing upward trend curve skimming cleanly above the bars + terminal highlight dot
        trend_pts = [bar.get_top() + UP * 0.14 for bar in bars]
        trend_curve = VMobject(color=hi_c, stroke_width=3.0, stroke_opacity=0.98)
        trend_curve.set_points_smoothly(trend_pts)
        peak_halo = Dot(point=trend_pts[-1], radius=0.12, color=gold_c, fill_opacity=0.30)
        peak_halo._is_ambient_glow = True
        peak_dot = Dot(point=trend_pts[-1], radius=0.060, color=C.GOLD_LIGHT, fill_opacity=1.0)
        trend_grp = VGroup(trend_curve, peak_halo, peak_dot)

        vis = VGroup(grid_lines, baseline, bars, trend_grp)
        vis.accent_focus = trend_grp
        return cls._mark_decorative(vis)

    @classmethod
    def _visual_contactless_card(cls, accent: str = GOLD, highlight: str = C.GOLD_LIGHT) -> VGroup:
        """Column 3 (تقليل الكاش / دفع إلكتروني): crisp ISO 7810 ID-1 (1.586:1) dark obsidian-gold
        contactless payment card with gold EMV chip, subtle card-number bar lines, and concentric
        luminous NFC wave arcs."""
        acc_c = _ui_color(accent, C.BG)
        hi_c = _ui_color(highlight, C.BG)

        card_w, card_h = 2.14, 1.35  # exact 1.586:1 ISO ID-1 proportion
        card_bg = RoundedRectangle(
            width=card_w,
            height=card_h,
            corner_radius=0.11,
            fill_color=C.SURFACE_DEEP,
            fill_opacity=0.96,
            stroke_color=acc_c,
            stroke_width=2.4,
        )
        card_inner = RoundedRectangle(
            width=card_w - 0.16,
            height=card_h - 0.16,
            corner_radius=0.07,
            fill_opacity=0.0,
            stroke_color=hi_c,
            stroke_width=0.9,
            stroke_opacity=0.32,
        )
        top_band = RoundedRectangle(
            width=card_w - 0.12,
            height=0.20,
            corner_radius=0.05,
            fill_color=acc_c,
            fill_opacity=0.15,
            stroke_width=0,
        )
        _rel_offset(top_band.align_to(card_bg, UP), DOWN * 0.06)

        # Gold EMV smart chip (left-upper-middle)
        chip = cls._emv_chip(width=0.38, height=0.28)
        _rel_offset(chip.align_to(card_bg, UP).align_to(card_bg, LEFT), DOWN * 0.28 + RIGHT * 0.22)

        # Clean concentric contactless NFC wave arcs radiating rightward from chip
        nfc_waves = VGroup(
            Arc(radius=0.11, start_angle=-PI * 0.27, angle=PI * 0.54, color=hi_c, stroke_width=2.6, stroke_opacity=0.98),
            Arc(radius=0.20, start_angle=-PI * 0.27, angle=PI * 0.54, color=acc_c, stroke_width=2.3, stroke_opacity=0.86),
            Arc(radius=0.29, start_angle=-PI * 0.27, angle=PI * 0.54, color=hi_c, stroke_width=2.0, stroke_opacity=0.72),
        )
        nfc_waves.next_to(chip, RIGHT, buff=0.18).match_y(chip)

        # Subtle 4-group card-number bar lines across lower-middle
        num_bars = VGroup(
            *[
                RoundedRectangle(
                    width=0.34,
                    height=0.056,
                    corner_radius=0.025,
                    fill_color=C.CREAM,
                    fill_opacity=0.82,
                    stroke_width=0,
                )
                for _ in range(4)
            ]
        ).arrange(RIGHT, buff=0.11)
        _rel_offset(num_bars.align_to(card_bg, DOWN), UP * 0.34)

        # Lower institutional holder + expiry micro-lines
        holder_bar = RoundedRectangle(
            width=0.78,
            height=0.044,
            corner_radius=0.02,
            fill_color=hi_c,
            fill_opacity=0.58,
            stroke_width=0,
        )
        _rel_offset(holder_bar.align_to(card_bg, DOWN).align_to(card_bg, LEFT), UP * 0.14 + RIGHT * 0.22)

        expiry_bars = VGroup(
            RoundedRectangle(width=0.26, height=0.044, corner_radius=0.02, fill_color=acc_c, fill_opacity=0.86, stroke_width=0),
            RoundedRectangle(width=0.18, height=0.044, corner_radius=0.02, fill_color=hi_c, fill_opacity=0.54, stroke_width=0),
        ).arrange(RIGHT, buff=0.07)
        _rel_offset(expiry_bars.align_to(card_bg, DOWN).align_to(card_bg, RIGHT), UP * 0.14 + LEFT * 0.22)

        vis = VGroup(card_bg, card_inner, top_band, chip, nfc_waves, num_bars, holder_bar, expiry_bars)
        vis.accent_focus = VGroup(nfc_waves, chip)
        return cls._mark_decorative(vis)

    @classmethod
    def _visual_sovereign_cloud_stack(cls, accent: str = SKY, highlight: str = "#B8E6FF") -> VGroup:
        """Column 4 (سحابة وطنية / توطين البيانات): straight architectural sovereign cloud &
        data-center stack — 3 crisp dark-navy 1U server blades with glowing sky-blue telemetry
        LEDs and vertical rack bus rails, crowned by a clean luminous vector cloud canopy."""
        acc_c = _ui_color(accent, C.BG)
        hi_c = _ui_color(highlight, C.BG)
        teal_c = _ui_color(TEAL, C.BG)
        gold_c = _ui_color(GOLD, C.BG)

        # 3 crisp dark-navy horizontal 1U server blades
        blade_w, blade_h = 1.94, 0.24
        led_palettes = (
            (hi_c, acc_c, teal_c),
            (hi_c, acc_c, gold_c),
            (hi_c, acc_c, hi_c),
        )
        blades = VGroup()
        all_leds = VGroup()
        for palette in led_palettes:
            chassis = RoundedRectangle(
                width=blade_w,
                height=blade_h,
                corner_radius=0.045,
                fill_color=C.SURFACE_DEEP,
                fill_opacity=0.96,
                stroke_color=acc_c,
                stroke_width=1.85,
            )
            leds = VGroup(*[Dot(radius=0.030, color=col, fill_opacity=0.98) for col in palette]).arrange(RIGHT, buff=0.065)
            _rel_offset(leds.align_to(chassis, LEFT), RIGHT * 0.14)
            all_leds.add(leds)

            # Precision horizontal drive-bay / cooling louvers on the right
            louvers = VGroup(
                RoundedRectangle(width=0.66, height=0.030, corner_radius=0.014, fill_color=hi_c, fill_opacity=0.52, stroke_width=0),
                RoundedRectangle(width=0.48, height=0.028, corner_radius=0.014, fill_color=acc_c, fill_opacity=0.38, stroke_width=0),
            ).arrange(DOWN, buff=0.042, aligned_edge=RIGHT)
            _rel_offset(louvers.align_to(chassis, RIGHT), LEFT * 0.14)

            blades.add(VGroup(chassis, leds, louvers))
        blades.arrange(DOWN, buff=0.075)

        # Subtle vertical rack bus rails flanking the 3U server stack
        stack_h = float(blades.height)
        rail_l = Line(UP * (stack_h * 0.48), DOWN * (stack_h * 0.48), color=acc_c, stroke_width=1.8, stroke_opacity=0.55)
        rail_r = Line(UP * (stack_h * 0.48), DOWN * (stack_h * 0.48), color=acc_c, stroke_width=1.8, stroke_opacity=0.55)
        rail_l.next_to(blades, LEFT, buff=0.065)
        rail_r.next_to(blades, RIGHT, buff=0.065)
        rack_grp = VGroup(rail_l, blades, rail_r)

        # Clean luminous vector sovereign cloud canopy outline crowning the rack
        # Constructed from exact parametric circular arcs (flat base + right lobe + central dome + left lobe)
        def _arc_pts(cx: float, cy: float, r: float, a0: float, a1: float, n: int = 12) -> list[list[float]]:
            return [
                [cx + r * math.cos(a0 + (a1 - a0) * (k / n)), cy + r * math.sin(a0 + (a1 - a0) * (k / n)), 0.0]
                for k in range(n + 1)
            ]

        cloud_pts = (
            [[-0.46, 0.00, 0.0], [0.46, 0.00, 0.0]]
            + _arc_pts(0.46, 0.145, 0.145, -PI * 0.50, PI * 0.50, 10)[1:]
            + _arc_pts(0.06, 0.22, 0.25, PI * 0.10, PI * 0.94, 14)
            + _arc_pts(-0.46, 0.145, 0.145, PI * 0.48, PI * 1.50, 10)[1:]
        )
        cloud_canopy = VMobject(
            color=hi_c,
            stroke_width=2.5,
            fill_color="#101B33",
            fill_opacity=0.92,
        )
        cloud_canopy.set_points_as_corners(cloud_pts)
        cloud_canopy.next_to(blades, UP, buff=0.09).match_x(blades)

        # Crisp sovereign uplink stem + gold telemetry node joining rack to cloud canopy
        uplink_stem = Line(
            [blades.get_center()[0], blades.get_top()[1], 0.0],
            [blades.get_center()[0], cloud_canopy.get_bottom()[1] + 0.02, 0.0],
            color=hi_c,
            stroke_width=2.2,
            stroke_opacity=0.90,
        )
        uplink_node = Dot(
            point=[blades.get_center()[0], cloud_canopy.get_bottom()[1] + 0.16, 0.0],
            radius=0.042,
            color=gold_c,
            fill_opacity=0.98,
        )

        vis = VGroup(rack_grp, uplink_stem, cloud_canopy, uplink_node)
        vis.accent_focus = VGroup(cloud_canopy, uplink_node)
        return cls._mark_decorative(vis)

    @staticmethod
    def _goal_header_block(
        num_str: str,
        title: str,
        subtitle: str,
        accent: str,
        title_color: str,
        col_width: float = 2.48,
    ) -> VGroup:
        """Boxless RTL editorial column header: bold numeral + horizontal accent hairline,
        single-line Bold primary heading, and <=2/3 Regular-weight secondary descriptor."""
        num = _portrait_ar_line(
            num_str,
            size=48,
            color=title_color,
            max_width=0.62,
            bg=C.BG,
            weight=BOLD,
        )
        rule_w = max(1.10, float(col_width) - float(num.width) - 0.18)
        rule = Line(
            RIGHT * (rule_w / 2.0),
            LEFT * (rule_w / 2.0),
            color=_ui_color(accent, C.BG),
            stroke_width=3.2,
            stroke_opacity=0.92,
        )
        rule.lint_ignore = True
        top_row = rtl_row(num, rule, buff=0.18)

        ttl = _portrait_ar_line(
            title,
            size=38,
            color=title_color,
            max_width=col_width,
            bg=C.BG,
            weight=BOLD,
        )
        sub = _portrait_ar_line(
            subtitle,
            size=24,
            color=C.CREAM,
            max_width=col_width,
            bg=C.BG,
            weight=NORMAL,
        )
        block = rtl_stack(top_row, ttl, sub, buff=0.16, aligned_edge=RIGHT)
        block.num = num
        block.rule = rule
        block.ttl = ttl
        block.sub = sub
        return block

    def build(self):
        plate = _plate("ch08_10/archive_shelves.jpg", darken=0.22, tint=0.38)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "أهداف الوزارة الأربعة",
            accent=GOLD,
            title_size=54,
        )

        # 4 equal RTL columns (1 → 2 → 3 → 4 from RIGHT to LEFT) within 80% safe width (11.38)
        col_w = 2.54
        specs = (
            ("1", "عراق باس", "هوية موحّدة", TEAL, C.TEAL_LIGHT, self._visual_iraq_pass_card),
            ("2", "خارج النفط", "إيرادات بديلة", CORAL, "#FFC4D2", self._visual_non_oil_revenue_chart),
            ("3", "تقليل الكاش", "دفع إلكتروني", GOLD, C.GOLD_LIGHT, self._visual_contactless_card),
            ("4", "سحابة وطنية", "توطين البيانات", SKY, "#B8E6FF", self._visual_sovereign_cloud_stack),
        )

        headers = []
        visuals = []
        for num_s, ttl_s, sub_s, accent, ttl_col, visual_builder in specs:
            headers.append(self._goal_header_block(num_s, ttl_s, sub_s, accent, ttl_col, col_width=col_w))
            visuals.append(visual_builder(accent=accent, highlight=ttl_col))

        # Place header blocks in strict RTL order with subtle vertical editorial hairlines
        v_dividers = VGroup()
        header_slots = []
        for idx, h_block in enumerate(headers):
            slot_guide = Rectangle(
                width=col_w,
                height=max(float(b.height) for b in headers),
                fill_opacity=0.0,
                stroke_opacity=0.0,
            )
            slot_guide.lint_ignore = True
            h_block.align_to(slot_guide, UP).align_to(slot_guide, RIGHT)
            header_slots.append(VGroup(slot_guide, h_block))
            if idx < len(headers) - 1:
                v_line = Line(
                    UP * 1.72,
                    DOWN * 1.72,
                    color=C.BORDER,
                    stroke_width=1.4,
                    stroke_opacity=0.52,
                )
                v_line.lint_ignore = True
                v_dividers.add(v_line)

        # Assemble RTL row: slot0 (RIGHT) | div0 | slot1 | div1 | slot2 | div2 | slot3 (LEFT)
        interleaved = [
            header_slots[0],
            v_dividers[0],
            header_slots[1],
            v_dividers[1],
            header_slots[2],
            v_dividers[2],
            header_slots[3],
        ]
        top_band = rtl_row(*interleaved, buff=0.20, aligned_edge=UP)

        # Align all 4 bespoke visuals straight & level on a shared baseline below their columns
        tallest_visual_h = max(float(v.height) for v in visuals)
        visual_floor_ref = Rectangle(
            width=float(top_band.width),
            height=tallest_visual_h,
            fill_opacity=0.0,
            stroke_opacity=0.0,
        )
        visual_floor_ref.lint_ignore = True
        visual_floor_ref.next_to(VGroup(*header_slots), DOWN, buff=0.30)
        for slot, vis in zip(header_slots, visuals):
            vis.match_x(slot).align_to(visual_floor_ref, DOWN)

        # Center vertical hairlines vertically across the full colonnade (text + visuals)
        colonnade_span = VGroup(*headers, *visuals)
        for v_line in v_dividers:
            v_line.match_y(colonnade_span)

        # Unified golden foundation data bus connecting all 4 visual stems from RIGHT to LEFT
        bus_w = min(SAFE_CONTENT_WIDTH - 0.16, float(top_band.width))
        bus_rail = Line(
            RIGHT * (bus_w / 2.0),
            LEFT * (bus_w / 2.0),
            color=_ui_color(GOLD, C.BG),
            stroke_width=3.2,
            stroke_opacity=0.90,
        )
        bus_rail.lint_ignore = True
        bus_rail.next_to(visual_floor_ref, DOWN, buff=0.20).match_x(top_band)

        bus_nodes = VGroup()
        for (_, _, _, accent, _, _), vis in zip(specs, visuals):
            acc_c = _ui_color(accent, C.BG)
            node = Dot(radius=0.075, color=acc_c, fill_opacity=0.98)
            node.lint_ignore = True
            node.match_x(vis).match_y(bus_rail)
            stem = Line(
                [vis.get_center()[0], vis.get_bottom()[1], 0.0],
                [vis.get_center()[0], bus_rail.get_center()[1], 0.0],
                color=acc_c,
                stroke_width=2.2,
                stroke_opacity=0.84,
            )
            stem.lint_ignore = True
            bus_nodes.add(VGroup(stem, node))
        bus_grp = VGroup(bus_rail, bus_nodes)

        # Bottom boxless RTL synthesis strip
        synth_txt = _portrait_ar_line(
            "أربع ركائز متكاملة لبناء الدولة الرقمية الحديثة",
            size=24,
            color=C.GOLD_LIGHT,
            max_width=SAFE_CONTENT_WIDTH - 0.40,
            bg=C.BG,
            weight=NORMAL,
        )
        synth_bar = RoundedRectangle(
            width=0.07,
            height=max(0.28, float(synth_txt.height) * 0.85),
            corner_radius=0.03,
            fill_color=_ui_color(GOLD, C.BG),
            fill_opacity=0.96,
            stroke_width=0,
        )
        synth_bar.lint_ignore = True
        synth_strip = rtl_row(synth_bar, synth_txt, buff=0.20)
        synth_strip.next_to(bus_grp, DOWN, buff=0.26).align_to(bus_rail, RIGHT)

        composition = VGroup(
            *headers,
            v_dividers,
            *visuals,
            bus_grp,
            synth_strip,
        )
        grid.place_in_body(composition, header_mob=hdr, gap=0.26)

        cols = tuple(VGroup(h, v) for h, v in zip(headers, visuals))
        return plate, hdr, (cols, headers, visuals, v_dividers, bus_grp, bus_rail, synth_strip)

    def lint_frame(self, *args, **kwargs):
        kwargs.setdefault("min_font_size", 22.0)
        return super().lint_frame(*args, **kwargs)

    def construct(self):
        plate, hdr, (cols, headers, visuals, v_dividers, bus_grp, bus_rail, synth_strip) = self.build()
        c1, c2, c3, c4 = cols
        chunks = [hdr, c1, c2, c3, c4, v_dividers, bus_grp, synth_strip]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s08.citizen")
            scene.play(
                pop_in(hdr, shift=UP * 0.14),
                pop_in(headers[0], shift=LEFT * 0.16),
                GrowFromEdge(visuals[0], DOWN),
                pop_in(headers[1], shift=LEFT * 0.16),
                GrowFromEdge(visuals[1], DOWN),
                Create(v_dividers[0]),
                plate.animate.scale(1.03),
                run_time=scene.dur("s08.citizen", cap=1.0),
                rate_func=ease_out_cubic,
            )
            kb_wait(scene, plate, "s08.path")
            scene.play(
                Create(v_dividers[1]),
                pop_in(headers[2], shift=LEFT * 0.16),
                GrowFromEdge(visuals[2], DOWN),
                Create(v_dividers[2]),
                pop_in(headers[3], shift=LEFT * 0.16),
                GrowFromEdge(visuals[3], DOWN),
                Create(bus_grp),
                pop_in(synth_strip, shift=UP * 0.12),
                run_time=scene.dur("s08.path", cap=1.1),
                rate_func=ease_out_cubic,
            )
            kb_wait(scene, plate, "s08.door")
            scene.play(
                ShowPassingFlash(bus_rail.copy().set_color(C.CREAM), time_width=0.45),
                LaggedStart(
                    *[Indicate(h.num, scale_factor=1.10, color=GOLD) for h in headers],
                    lag_ratio=0.14,
                ),
                LaggedStart(
                    *[Indicate(v.accent_focus, scale_factor=1.08, color=C.GOLD_LIGHT) for v in visuals],
                    lag_ratio=0.14,
                ),
                run_time=scene.dur("s08.door", cap=1.1),
            )
            lock_2d_hud(scene, plate, *chunks)
            store_shot(scene, Group(plate, *chunks))

        def _s08_motion(scene):
            for idx, vis in enumerate(visuals):
                attach_fg_float(scene, vis, amp=0.026, freq=1.45, phase=idx * 0.8)
            pkts = attach_fg_flow_packets(scene, bus_rail, color=GOLD, count=4, radius=0.06, speed=0.42)
            scene.add(pkts)
            return pkts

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
            fg_motion=_s08_motion,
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
