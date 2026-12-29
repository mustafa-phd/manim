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
- `S06Title`: Pure, unobstructed boxless seamless Louvre cuneiform clay brick (RIGHT)
  dissolving into a dark-blue modern supercomputer corridor (LEFT) with strictly zero
  icons, zero cartoon boxes, zero center vertical divider, and zero arrows, anchored to
  «وزارة الاقتصاد الرقمي» and «حيث بدأت الكتابة، تبدأ الدولة الرقمية» with a continuous
  animated light-pulse horizon rule in the lower 10% safe zone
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
    DL,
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
from components.layout import rel_offset, rel_offset as _rel_offset, reveal_text
from components.shot_helpers import (
    attach_fg_float,
    attach_fg_flow_packets,
    attach_fg_pulse,
    cine,
    kb_wait,
)
from components.tokens import C, safe_open_image, SAFE_CONTENT_WIDTH, text_color as _text_color, ui_color as _ui_color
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
        allow_latin=raw.isascii(),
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

    src = safe_open_image(_MODEG_EMBLEM_PATH).convert("RGB")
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
    layered ministerial decree folio with embossed wax seal & ribbon tails (top),
    tilting executive-heavy balance beam on brass fulcrum (middle), and dashed hollow
    missing statute-book silhouette with warning cross (bottom)."""
    # Top: Realistic ministerial decree dossier with stacked paper edges + embossed seal
    folio_shadow = rel_offset(
        RoundedRectangle(
            width=2.16,
            height=1.12,
            corner_radius=0.07,
            fill_color="#05030B",
            fill_opacity=0.65,
            stroke_width=0,
        ),
        RIGHT * 0.08 + DOWN * 0.08,
    )
    page_edge_2 = rel_offset(
        RoundedRectangle(
            width=2.10,
            height=1.06,
            corner_radius=0.06,
            fill_color="#231942",
            fill_opacity=0.92,
            stroke_color=C.BORDER,
            stroke_width=1.4,
        ),
        RIGHT * 0.05 + DOWN * 0.05,
    )
    page_edge_1 = rel_offset(
        RoundedRectangle(
            width=2.10,
            height=1.06,
            corner_radius=0.06,
            fill_color="#2A1F4D",
            fill_opacity=0.95,
            stroke_color=C.BORDER,
            stroke_width=1.5,
        ),
        RIGHT * 0.025 + DOWN * 0.025,
    )
    cover = RoundedRectangle(
        width=2.12,
        height=1.08,
        corner_radius=0.07,
        fill_color=C.SURFACE_ELEVATED,
        fill_opacity=0.98,
        stroke_color=GOLD,
        stroke_width=2.4,
    )
    spine = rel_offset(
        RoundedRectangle(
            width=0.18,
            height=1.06,
            corner_radius=0.03,
            fill_color=GOLD,
            fill_opacity=0.88,
            stroke_width=0,
        ).align_to(cover, RIGHT),
        LEFT * 0.02,
    )
    header_bar = RoundedRectangle(
        width=1.24,
        height=0.08,
        corner_radius=0.03,
        fill_color=GOLD,
        fill_opacity=0.92,
        stroke_width=0,
    ).next_to(cover.get_center() + UP * 0.24 + LEFT * 0.14, ORIGIN, buff=0)
    line_1 = Line(LEFT * 0.68, RIGHT * 0.34, color=C.CREAM, stroke_width=2.0, stroke_opacity=0.82).next_to(
        cover.get_center() + UP * 0.02 + LEFT * 0.14,
        ORIGIN,
        buff=0,
    )
    line_2 = Line(LEFT * 0.56, RIGHT * 0.34, color=C.TEXT_SOFT, stroke_width=1.8, stroke_opacity=0.68).next_to(
        cover.get_center() + DOWN * 0.18 + LEFT * 0.14,
        ORIGIN,
        buff=0,
    )
    sheets = VGroup(
        VGroup(folio_shadow, page_edge_2),
        VGroup(page_edge_1),
        VGroup(cover, spine, header_bar, line_1, line_2),
    )

    # Embossed official wax seal with twin ribbon tails
    ribbon_l = Polygon(
        [-0.12, -0.14, 0.0],
        [-0.20, -0.46, 0.0],
        [-0.08, -0.38, 0.0],
        [-0.02, -0.46, 0.0],
        [-0.02, -0.14, 0.0],
        fill_color=CORAL,
        fill_opacity=0.86,
        stroke_width=0,
    )
    ribbon_r = Polygon(
        [0.02, -0.14, 0.0],
        [0.02, -0.46, 0.0],
        [0.08, -0.38, 0.0],
        [0.20, -0.46, 0.0],
        [0.12, -0.14, 0.0],
        fill_color=GOLD,
        fill_opacity=0.86,
        stroke_width=0,
    )
    seal_outer = RegularPolygon(
        n=12,
        radius=0.26,
        color=GOLD,
        fill_color=C.SURFACE_ELEVATED,
        fill_opacity=0.98,
        stroke_width=2.6,
    )
    seal_inner = Circle(radius=0.14, color=GOLD, fill_color=GOLD, fill_opacity=0.32, stroke_width=1.8)
    seal_dot = Dot(radius=0.045, color=C.GOLD_LIGHT)
    seal = VGroup(ribbon_l, ribbon_r, seal_outer, seal_inner, seal_dot).next_to(
        cover.get_corner(DL) + RIGHT * 0.24 + UP * 0.16,
        ORIGIN,
        buff=0,
    )
    seal.lint_ignore = True
    decree_stack = VGroup(sheets, seal)

    # Tilting scale bar showing executive decree weight vs empty statutory side
    pivot_base = RoundedRectangle(
        width=0.58,
        height=0.08,
        corner_radius=0.03,
        fill_color=GOLD,
        fill_opacity=0.85,
        stroke_width=0,
    )
    pivot_tri = Polygon(
        [0.0, 0.22, 0.0],
        [-0.18, -0.08, 0.0],
        [0.18, -0.08, 0.0],
        color=GOLD,
        fill_color=GOLD,
        fill_opacity=0.90,
        stroke_width=1.4,
    )
    pivot_base.next_to(pivot_tri, DOWN, buff=0.0)
    pivot = VGroup(pivot_tri, pivot_base)
    beam = Line(LEFT * 1.08, RIGHT * 1.08, color=GOLD, stroke_width=3.8)
    right_pan = Dot(point=beam.get_right(), radius=0.085, color=GOLD)
    left_pan = Dot(point=beam.get_left(), radius=0.085, color=CORAL)
    scale_arm = VGroup(beam, right_pan, left_pan)
    scale_arm.next_to(pivot_tri, UP, buff=0.02)
    scale_grp = VGroup(scale_arm, pivot)

    # Dashed hollow statutory law-book outline with spine rib & clean uncircled 45-degree X
    connector = DashedLine(UP * 0.18, DOWN * 0.18, color=CORAL, stroke_width=2.4, dash_length=0.08)
    book_outline = DashedVMobject(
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
    book_spine = DashedLine(
        book_outline.get_top() + RIGHT * 0.66 + DOWN * 0.08,
        book_outline.get_bottom() + RIGHT * 0.66 + UP * 0.08,
        color=CORAL,
        stroke_width=2.0,
        stroke_opacity=0.68,
        dash_length=0.10,
    )
    law_slot = VGroup(book_outline, book_spine)
    slash_a = Line([-0.26, 0.26, 0.0], [0.26, -0.26, 0.0], color=CORAL, stroke_width=4.6)
    slash_b = Line([-0.26, -0.26, 0.0], [0.26, 0.26, 0.0], color=CORAL, stroke_width=4.6)
    warning_x = VGroup(slash_a, slash_b).next_to(book_outline.get_center() + LEFT * 0.14, ORIGIN, buff=0)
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
            hdr_rt = max(0.35, min(0.75, frame1_rt))
            reveal_text(
                scene,
                main_title,
                run_time=hdr_rt,
                plate_mob=plate,
                word_timestamps=cue_word_timestamps(scene, main_title, "s01.plate", hdr_rt),
            )
            scene.play(
                pop_in(emblem, shift=UP * 0.16),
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
            hdr_rt = max(0.35, scene.dur("s02.doc", cap=0.75))
            reveal_text(
                scene,
                hdr,
                run_time=hdr_rt,
                plate_mob=plate,
                word_timestamps=cue_word_timestamps(scene, hdr, "s02.doc", hdr_rt),
            )
            scene.play(
                LaggedStart(*[GrowFromEdge(s, UP) for s in legal_diagram.sheets], lag_ratio=0.14),
                plate.animate.scale(1.03),
                run_time=hdr_rt,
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
            hdr_rt = max(0.35, scene.dur("s03.q", cap=0.90))
            reveal_text(
                scene,
                main_title,
                run_time=hdr_rt,
                plate_mob=plate,
                word_timestamps=cue_word_timestamps(scene, main_title, "s03.q", hdr_rt),
            )
            scene.play(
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
            hdr_rt = max(0.35, scene.dur("s04.hero", cap=0.90))
            reveal_text(
                scene,
                main_title,
                run_time=hdr_rt,
                plate_mob=plate,
                word_timestamps=cue_word_timestamps(scene, main_title, "s04.hero", hdr_rt),
            )
            scene.play(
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
    commanding Iraq hero gauge (46.42, zero text beneath it) anchored at the far right 10%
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
            value_text=f"{GTMI_IRAQ_SCORE:.2f}",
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
            hdr_rt = min(0.85, max(0.65, scene.dur("s05.iraq.name")))
            reveal_text(
                scene,
                hdr,
                run_time=hdr_rt,
                plate_mob=plate,
                word_timestamps=cue_word_timestamps(scene, hdr, "s05.iraq.name", hdr_rt),
            )
            scene.play(
                pop_in(iraq_gauge, shift=UP * 0.14),
                LaggedStart(*[Indicate(t, scale_factor=1.30, color=GOLD) for t in iraq_gauge.ticks], lag_ratio=0.06),
                plate.animate.scale(1.03),
                run_time=hdr_rt,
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
    """Pure, unobstructed Mesopotamia-to-Digital Bridge: authentic Louvre cuneiform clay brick
    (RIGHT) seamlessly dissolving into a dark-blue modern sovereign supercomputer hall (LEFT) —
    strictly zero icons, zero cartoon boxes, zero center vertical divider, zero arrows, and zero
    circles — anchored cleanly to «وزارة الاقتصاد الرقمي» and the single-line tagline
    «حيث بدأت الكتابة، تبدأ الدولة الرقمية» with a subtle continuous light-pulse horizon rule."""

    def build(self):
        plate = _ROOT_PLATES.split_rel(
            "cuneiform.jpg",
            "cpu_processor.jpg",
            darken=0.48,
            tint=0.18,
            seam=0.50,
            rfocus=(0.50, 0.54),
            lfocus=(0.50, 0.46),
            rzoom=1.24,
            lzoom=1.26,
            rsat=1.08,
            lsat=1.18,
            scrims=(("top", 0.34, 0.18), ("bottom", 0.96, 0.48)),
        )
        grid = rtl_grid()

        # Boxless editorial lower-third anchor — strictly zero icons or decorative boxes
        eyebrow = _portrait_ar_line(
            "وزارة الاقتصاد الرقمي",
            size=30,
            color=C.GOLD_LIGHT,
            max_width=SAFE_CONTENT_WIDTH,
            weight=BOLD,
        )
        horizon_rail = Line(
            RIGHT * (SAFE_CONTENT_WIDTH * 0.40),
            LEFT * (SAFE_CONTENT_WIDTH * 0.40),
            color=GOLD,
            stroke_width=2.6,
            stroke_opacity=0.88,
        )
        tagline = ar_title(
            "حيث بدأت الكتابة، تبدأ الدولة الرقمية",
            size=52,
            color=C.CREAM,
            max_width=SAFE_CONTENT_WIDTH,
            alignment="CENTER",
            max_lines=1,
            strict_single_line=True,
        )
        title_block = rtl_stack(eyebrow, horizon_rail, tagline, buff=0.22, aligned_edge=ORIGIN)
        grid.place_in_body(title_block, header_mob=None, align="CENTER", valign="BOTTOM")
        return plate, tagline, (eyebrow, horizon_rail)

    def lint_frame(self, *args, **kwargs):
        kwargs.setdefault("min_font_size", 22.0)
        return super().lint_frame(*args, **kwargs)

    def construct(self):
        plate, tagline, (eyebrow, horizon_rail) = self.build()
        chunks = [eyebrow, horizon_rail, tagline]

        def _animate(scene, _placed_head):
            kb_wait(scene, plate, "s06.clay")
            eb_rt = max(0.35, scene.dur("s06.clay", cap=0.90))
            reveal_text(
                scene,
                eyebrow,
                run_time=eb_rt,
                plate_mob=plate,
                word_timestamps=cue_word_timestamps(scene, eyebrow, "s06.clay", eb_rt),
            )
            kb_wait(scene, plate, "s06.now")
            tag_rt = max(0.35, scene.dur("s06.now", cap=0.95))
            reveal_text(
                scene,
                tagline,
                run_time=tag_rt,
                plate_mob=plate,
                word_timestamps=cue_word_timestamps(scene, tagline, "s06.now", tag_rt),
            )
            scene.play(
                Create(horizon_rail),
                plate.animate.scale(1.02),
                run_time=min(0.55, tag_rt),
                rate_func=ease_out_cubic,
            )
            scene.play(
                ShowPassingFlash(horizon_rail.copy().set_color(C.TEAL_LIGHT), time_width=0.50),
                Indicate(tagline, scale_factor=1.03, color=C.GOLD_LIGHT),
                plate.animate.scale(1.02),
                run_time=0.65,
                rate_func=smooth,
            )
            lock_2d_hud(scene, plate, *chunks)
            store_shot(scene, Group(plate, *chunks))

        def _s06_motion(scene):
            attach_fg_pulse(scene, horizon_rail, base_opacity=0.78, amp=0.18, freq=1.8)
            flow_pkts = attach_fg_flow_packets(
                scene,
                horizon_rail,
                color=C.TEAL_LIGHT,
                count=3,
                radius=0.045,
                speed=0.45,
            )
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
            hdr_rt = max(0.35, scene.dur("s07.keep", cap=0.95))
            reveal_text(
                scene,
                hdr,
                run_time=hdr_rt,
                plate_mob=plate,
                word_timestamps=cue_word_timestamps(scene, hdr, "s07.keep", hdr_rt),
            )
            scene.play(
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
    """Ground-up institutional 4-column RTL editorial layout for the Ministry's four strategic
    goals (strict 10% safe margins, right-to-left 1→4 progression, 4 bespoke dark-glass
    institutional visuals aligned on a shared horizontal baseline above a unified golden
    foundation data bus with live flowing packets, zero tilted blocks, zero circles)."""

    @staticmethod
    def _mark_decorative(mob):
        """Recursively mark decorative vector primitives as lint_ignore."""
        mob.lint_ignore = True
        for sub in mob.submobjects:
            S08FourGoals._mark_decorative(sub)
        return mob

    @staticmethod
    def _visual_iraq_pass_id() -> VGroup:
        """Column 1 (IraqPass): ISO 1.586:1 dark obsidian-teal biometric digital-ID credential
        with 3D drop-shadow rim, gold EMV chip, architectural biometric portrait frame, luminous
        data lines, and optical MRZ barcode strip."""
        teal_c = _ui_color(TEAL, C.BG)
        teal_hi = C.TEAL_LIGHT
        gold_c = _ui_color(GOLD, C.BG)

        # Exact ISO/IEC 7810 ID-1 proportion (2.16 x 1.36 -> 1.588:1) with subtle 3D depth rim
        card_depth = rel_offset(
            RoundedRectangle(
                width=2.16,
                height=1.36,
                corner_radius=0.11,
                fill_color="#071324",
                fill_opacity=0.88,
                stroke_color=teal_c,
                stroke_width=1.0,
                stroke_opacity=0.40,
            ),
            RIGHT * 0.06 + DOWN * 0.06,
        )
        card = RoundedRectangle(
            width=2.16,
            height=1.36,
            corner_radius=0.11,
            fill_color=C.SURFACE_DEEP,
            fill_opacity=0.96,
            stroke_color=teal_c,
            stroke_width=2.2,
        )
        top_bar = RoundedRectangle(
            width=1.84,
            height=0.045,
            corner_radius=0.02,
            fill_color=teal_hi,
            fill_opacity=0.88,
            stroke_width=0,
        )
        top_bar.align_to(card, UP).next_to(card.get_top(), DOWN, buff=0.11).match_x(card)

        # Right side: crisp architectural biometric silhouette frame (rounded rect, never a circle)
        bio_box = RoundedRectangle(
            width=0.56,
            height=0.72,
            corner_radius=0.06,
            fill_color="#0D192B",
            fill_opacity=0.94,
            stroke_color=teal_c,
            stroke_width=1.4,
            stroke_opacity=0.78,
        )
        bio_head = Circle(radius=0.11, fill_color=teal_hi, fill_opacity=0.88, stroke_width=0)
        bio_shoulders = Arc(
            radius=0.20,
            start_angle=0.15 * PI,
            angle=0.70 * PI,
            color=teal_hi,
            stroke_width=4.0,
            stroke_opacity=0.86,
        )
        bio_sil = VGroup(bio_head, bio_shoulders).arrange(DOWN, buff=0.05)
        bio_sil.match_x(bio_box).match_y(bio_box)
        bio_frame = VGroup(bio_box, bio_sil)

        # Left side: Gold EMV smart chip with internal contact hairlines + luminous data lines
        chip_body = RoundedRectangle(
            width=0.36,
            height=0.26,
            corner_radius=0.04,
            fill_color=gold_c,
            fill_opacity=0.95,
            stroke_color=C.GOLD_LIGHT,
            stroke_width=1.0,
        )
        chip_h = Line(LEFT * 0.16, RIGHT * 0.16, color=C.SURFACE_DEEP, stroke_width=1.0, stroke_opacity=0.72)
        chip_v1 = Line(UP * 0.11, DOWN * 0.11, color=C.SURFACE_DEEP, stroke_width=1.0, stroke_opacity=0.72)
        chip_v2 = Line(UP * 0.11, DOWN * 0.11, color=C.SURFACE_DEEP, stroke_width=1.0, stroke_opacity=0.72)
        chip_v_pair = VGroup(chip_v1, chip_v2).arrange(RIGHT, buff=0.11)
        chip_h.match_x(chip_body).match_y(chip_body)
        chip_v_pair.match_x(chip_body).match_y(chip_body)
        chip = VGroup(chip_body, chip_h, chip_v_pair)

        data_lines = VGroup(
            RoundedRectangle(width=1.04, height=0.055, corner_radius=0.025, fill_color=C.CREAM, fill_opacity=0.82, stroke_width=0),
            RoundedRectangle(width=0.78, height=0.050, corner_radius=0.025, fill_color=teal_hi, fill_opacity=0.76, stroke_width=0),
            RoundedRectangle(width=0.56, height=0.045, corner_radius=0.02, fill_color=C.CREAM, fill_opacity=0.52, stroke_width=0),
        ).arrange(DOWN, buff=0.075, aligned_edge=RIGHT)
        left_col = VGroup(chip, data_lines).arrange(DOWN, buff=0.14, aligned_edge=LEFT)

        mid_row = VGroup(left_col, bio_frame).arrange(RIGHT, buff=0.18, aligned_edge=UP)
        mid_row.next_to(top_bar, DOWN, buff=0.12).match_x(card)

        # Bottom optical MRZ / biometric barcode strip
        bar_widths = (0.045, 0.025, 0.06, 0.025, 0.04, 0.055, 0.025, 0.045, 0.03, 0.06, 0.025, 0.045, 0.05, 0.03)
        mrz_bars = VGroup(
            *[
                Rectangle(
                    width=bw,
                    height=0.13,
                    fill_color=teal_hi if idx % 3 == 0 else C.CREAM,
                    fill_opacity=0.68 if idx % 2 == 0 else 0.42,
                    stroke_width=0,
                )
                for idx, bw in enumerate(bar_widths)
            ]
        ).arrange(RIGHT, buff=0.055)
        mrz_bars.next_to(card.get_bottom(), UP, buff=0.11).match_x(card)

        glow_target = VGroup(top_bar, chip)
        vis = VGroup(card_depth, card, top_bar, mid_row, mrz_bars)
        S08FourGoals._mark_decorative(vis)
        vis.glow_target = glow_target
        return vis

    @staticmethod
    def _visual_non_oil_chart() -> VGroup:
        """Column 2 (خارج النفط): Bloomberg/Economist-grade open ascending non-oil revenue chart
        with thin baseline, subtle horizontal hairlines, crisp ascending dark-glass/coral bars,
        and glowing coral/gold upward trend curve with terminal highlight dot."""
        coral_c = _ui_color(CORAL, C.BG)
        coral_hi = "#FFC4D2"
        gold_c = _ui_color(GOLD, C.BG)

        chart_w = 2.14
        chart_h = 1.34

        # Invisible frame guide keeps exact 2.14 x 1.34 bounding footprint aligned with peer visuals
        guide = Rectangle(width=chart_w, height=chart_h, fill_opacity=0.0, stroke_opacity=0.0)
        baseline = Line(
            LEFT * (chart_w / 2.0),
            RIGHT * (chart_w / 2.0),
            color=C.BORDER,
            stroke_width=2.2,
            stroke_opacity=0.88,
        )
        baseline.align_to(guide, DOWN).match_x(guide)

        # 3 subtle horizontal Economist-style grid hairlines
        grid_lines = VGroup()
        for frac in (0.30, 0.58, 0.86):
            g_line = Line(
                LEFT * (chart_w / 2.0),
                RIGHT * (chart_w / 2.0),
                color=C.BORDER,
                stroke_width=0.9,
                stroke_opacity=0.30,
            )
            g_line.next_to(baseline, UP, buff=chart_h * frac).match_x(baseline)
            grid_lines.add(g_line)

        # 5 crisp ascending revenue bars (dark institutional fill + luminous coral rim/cap)
        bar_specs = (
            (0.28, "#1A223A", 0.55),
            (0.44, "#26233E", 0.66),
            (0.62, "#3A2340", 0.78),
            (0.84, "#572844", 0.88),
            (1.06, "#7A2E4B", 0.96),
        )
        bars = VGroup()
        bar_tops = []
        for bh, fill_col, rim_op in bar_specs:
            bar = RoundedRectangle(
                width=0.26,
                height=bh,
                corner_radius=0.03,
                fill_color=fill_col,
                fill_opacity=0.94,
                stroke_color=coral_c,
                stroke_width=1.6,
                stroke_opacity=rim_op,
            )
            cap = Rectangle(
                width=0.26,
                height=0.045,
                fill_color=coral_hi if bh >= 0.80 else coral_c,
                fill_opacity=rim_op,
                stroke_width=0,
            )
            cap.align_to(bar, UP).match_x(bar)
            bars.add(VGroup(bar, cap))
        bars.arrange(RIGHT, buff=0.16, aligned_edge=DOWN)
        bars.next_to(baseline, UP, buff=0.02).match_x(baseline)

        for b_grp in bars:
            top_pt = b_grp.get_top() + UP * 0.14
            bar_tops.append(top_pt)

        # Smooth glowing coral/gold upward trend curve
        trend_halo = VMobject(color=gold_c, stroke_width=6.5, stroke_opacity=0.24)
        trend_halo.set_points_smoothly(bar_tops)
        trend_curve = VMobject(color=C.GOLD_LIGHT, stroke_width=2.6, stroke_opacity=0.98)
        trend_curve.set_points_smoothly(bar_tops)

        # Terminal highlight dot at curve peak
        peak_pt = bar_tops[-1]
        dot_halo = Dot(point=peak_pt, radius=0.11, color=gold_c, fill_opacity=0.30)
        dot_core = Dot(point=peak_pt, radius=0.055, color=C.GOLD_LIGHT, fill_opacity=1.0)
        peak_dot = VGroup(dot_halo, dot_core)

        glow_target = VGroup(trend_halo, trend_curve, peak_dot)
        vis = VGroup(guide, grid_lines, baseline, bars, trend_halo, trend_curve, peak_dot)
        S08FourGoals._mark_decorative(vis)
        vis.glow_target = glow_target
        return vis

    @staticmethod
    def _visual_contactless_card() -> VGroup:
        """Column 3 (تقليل الكاش): Natural-proportion ISO 1.586:1 dark obsidian-gold contactless
        digital payment card with gold EMV chip, masked card digits, and concentric NFC wave arcs
        radiating cleanly to the right."""
        gold_c = _ui_color(GOLD, C.BG)
        gold_hi = C.GOLD_LIGHT
        coral_c = _ui_color(CORAL, C.BG)

        # Exact ISO/IEC 7810 ID-1 proportion (1.78 x 1.12 -> 1.589:1)
        card = RoundedRectangle(
            width=1.78,
            height=1.12,
            corner_radius=0.10,
            fill_color=C.SURFACE_DEEP,
            fill_opacity=0.96,
            stroke_color=gold_c,
            stroke_width=2.2,
        )
        sheen = Line(
            LEFT * 0.76,
            RIGHT * 0.76,
            color=gold_hi,
            stroke_width=1.2,
            stroke_opacity=0.28,
        )
        sheen.next_to(card.get_top(), DOWN, buff=0.13).match_x(card)

        # Gold EMV smart chip (left-aligned like a real payment card)
        chip_body = RoundedRectangle(
            width=0.33,
            height=0.23,
            corner_radius=0.035,
            fill_color=gold_c,
            fill_opacity=0.95,
            stroke_color=gold_hi,
            stroke_width=1.0,
        )
        chip_h = Line(LEFT * 0.145, RIGHT * 0.145, color=C.SURFACE_DEEP, stroke_width=1.0, stroke_opacity=0.72)
        chip_v = Line(UP * 0.095, DOWN * 0.095, color=C.SURFACE_DEEP, stroke_width=1.0, stroke_opacity=0.72)
        chip_h.match_x(chip_body).match_y(chip_body)
        chip_v.match_x(chip_body).match_y(chip_body)
        chip = VGroup(chip_body, chip_h, chip_v)
        chip.next_to(sheen, DOWN, buff=0.13).align_to(sheen, LEFT)

        # 4 masked card-number groups
        num_groups = VGroup(
            *[
                RoundedRectangle(
                    width=0.30,
                    height=0.052,
                    corner_radius=0.025,
                    fill_color=C.CREAM,
                    fill_opacity=0.78 if idx == 3 else 0.52,
                    stroke_width=0,
                )
                for idx in range(4)
            ]
        ).arrange(RIGHT, buff=0.08)
        num_groups.next_to(chip, DOWN, buff=0.15).match_x(card)

        # Bottom row: subtle holder line on left + interlocking dual-ring payment mark on right
        holder_line = RoundedRectangle(
            width=0.66,
            height=0.042,
            corner_radius=0.02,
            fill_color=gold_hi,
            fill_opacity=0.58,
            stroke_width=0,
        )
        ring_l = Circle(radius=0.082, fill_color=coral_c, fill_opacity=0.86, stroke_width=0)
        ring_r = Circle(radius=0.082, fill_color=gold_c, fill_opacity=0.86, stroke_width=0)
        ring_r.next_to(ring_l, RIGHT, buff=-0.062)
        pay_mark = VGroup(ring_l, ring_r)
        bottom_row = VGroup(holder_line, pay_mark).arrange(RIGHT, buff=0.48)
        bottom_row.next_to(card.get_bottom(), UP, buff=0.11).match_x(card)

        card_grp = VGroup(card, sheen, chip, num_groups, bottom_row)

        # Concentric contactless NFC wave arcs radiating cleanly to the right of the card
        nfc_waves = VGroup(
            Arc(radius=0.14, start_angle=-PI / 3.2, angle=2 * PI / 3.2, color=gold_hi, stroke_width=2.8, stroke_opacity=0.96),
            Arc(radius=0.23, start_angle=-PI / 3.2, angle=2 * PI / 3.2, color=gold_c, stroke_width=2.2, stroke_opacity=0.74),
            Arc(radius=0.32, start_angle=-PI / 3.2, angle=2 * PI / 3.2, color=gold_c, stroke_width=1.7, stroke_opacity=0.48),
        )
        nfc_waves.next_to(card_grp, RIGHT, buff=0.05).match_y(card_grp)

        # Match vertical height (1.36) cleanly with invisible top margin so baseline sits flush
        guide = Rectangle(width=float(VGroup(card_grp, nfc_waves).width), height=1.36, fill_opacity=0.0, stroke_opacity=0.0)
        card_unit = VGroup(card_grp, nfc_waves)
        card_unit.align_to(guide, DOWN).match_x(guide)

        vis = VGroup(guide, card_unit)
        S08FourGoals._mark_decorative(vis)
        vis.glow_target = nfc_waves
        return vis

    @staticmethod
    def _visual_sovereign_cloud() -> VGroup:
        """Column 4 (سحابة وطنية): Straight architectural sovereign cloud & data-center stack
        with 3 dark-navy server blades, glowing sky-blue telemetry LEDs, rack bus rails, and
        a crisp single-contour geometric cloud canopy above."""
        sky_c = _ui_color(SKY, C.BG)
        sky_hi = "#B8E6FF"
        teal_c = _ui_color(TEAL, C.BG)

        # 3 crisp horizontal dark-navy server blades
        blades = VGroup()
        led_groups = VGroup()
        for idx in range(3):
            blade = RoundedRectangle(
                width=1.94,
                height=0.23,
                corner_radius=0.04,
                fill_color=C.SURFACE_DEEP,
                fill_opacity=0.96,
                stroke_color=sky_c,
                stroke_width=1.6,
                stroke_opacity=0.88,
            )
            leds = VGroup(
                Dot(radius=0.030, color=sky_hi if idx != 2 else teal_c, fill_opacity=0.98),
                Dot(radius=0.030, color=sky_c, fill_opacity=0.82),
                Dot(radius=0.028, color=C.GOLD_LIGHT if idx == 0 else sky_c, fill_opacity=0.72),
            ).arrange(RIGHT, buff=0.075)
            leds.next_to(blade.get_left(), RIGHT, buff=0.14).match_y(blade)
            led_groups.add(leds)

            slots = VGroup(
                RoundedRectangle(width=0.62, height=0.036, corner_radius=0.015, fill_color=sky_hi, fill_opacity=0.42, stroke_width=0),
                RoundedRectangle(width=0.28, height=0.036, corner_radius=0.015, fill_color=sky_c, fill_opacity=0.30, stroke_width=0),
            ).arrange(RIGHT, buff=0.08)
            slots.next_to(blade.get_right(), LEFT, buff=0.14).match_y(blade)

            blades.add(VGroup(blade, leds, slots))
        blades.arrange(DOWN, buff=0.075)

        # Subtle vertical rack bus rails flanking the 3 server blades
        rail_h = float(blades.height) + 0.04
        rail_l = Line(UP * (rail_h / 2.0), DOWN * (rail_h / 2.0), color=sky_c, stroke_width=1.6, stroke_opacity=0.50)
        rail_r = Line(UP * (rail_h / 2.0), DOWN * (rail_h / 2.0), color=sky_c, stroke_width=1.6, stroke_opacity=0.50)
        rail_l.next_to(blades, LEFT, buff=0.07).match_y(blades)
        rail_r.next_to(blades, RIGHT, buff=0.07).match_y(blades)
        rack = VGroup(rail_l, blades, rail_r)

        # Clean single-contour geometric sovereign cloud canopy (zero internal seam lines)
        canopy = VMobject(
            fill_color=C.SURFACE_DEEP,
            fill_opacity=0.94,
            stroke_color=sky_hi,
            stroke_width=2.3,
        )
        canopy.start_new_path(np.array([-0.60, 0.0, 0.0]))
        canopy.add_cubic_bezier_curve_to(
            np.array([-0.74, 0.02, 0.0]),
            np.array([-0.68, 0.28, 0.0]),
            np.array([-0.34, 0.25, 0.0]),
        )
        canopy.add_cubic_bezier_curve_to(
            np.array([-0.24, 0.50, 0.0]),
            np.array([0.24, 0.50, 0.0]),
            np.array([0.34, 0.25, 0.0]),
        )
        canopy.add_cubic_bezier_curve_to(
            np.array([0.68, 0.28, 0.0]),
            np.array([0.74, 0.02, 0.0]),
            np.array([0.60, 0.0, 0.0]),
        )
        canopy.add_line_to(np.array([-0.60, 0.0, 0.0]))
        canopy.next_to(blades, UP, buff=0.14).match_x(blades)

        # Twin vertical telemetry uplink conduits connecting cloud canopy to server rack
        up_l = Line(UP * 0.07, DOWN * 0.07, color=sky_hi, stroke_width=1.8, stroke_opacity=0.78)
        up_r = Line(UP * 0.07, DOWN * 0.07, color=sky_hi, stroke_width=1.8, stroke_opacity=0.78)
        uplinks = VGroup(up_l, up_r).arrange(RIGHT, buff=0.34)
        uplinks.next_to(blades, UP, buff=0.0).match_x(blades)

        glow_target = VGroup(canopy, led_groups)
        vis = VGroup(rack, uplinks, canopy)
        S08FourGoals._mark_decorative(vis)
        vis.glow_target = glow_target
        return vis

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
            size=26,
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
            ("1", "IraqPass", "هوية موحّدة", TEAL, C.TEAL_LIGHT, self._visual_iraq_pass_id),
            ("2", "خارج النفط", "إيرادات بديلة", CORAL, "#FFC4D2", self._visual_non_oil_chart),
            ("3", "تقليل الكاش", "دفع إلكتروني", GOLD, C.GOLD_LIGHT, self._visual_contactless_card),
            ("4", "سحابة وطنية", "توطين البيانات", SKY, "#B8E6FF", self._visual_sovereign_cloud),
        )

        headers = []
        visuals = []
        for num_s, ttl_s, sub_s, accent, ttl_col, vis_fn in specs:
            headers.append(self._goal_header_block(num_s, ttl_s, sub_s, accent, ttl_col, col_width=col_w))
            visuals.append(vis_fn())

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
                    UP * 1.66,
                    DOWN * 1.66,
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

        # Align all 4 bespoke visuals on a shared horizontal baseline directly below their columns
        tallest_vis_h = max(float(v.height) for v in visuals)
        visual_floor_ref = Rectangle(
            width=float(top_band.width),
            height=tallest_vis_h,
            fill_opacity=0.0,
            stroke_opacity=0.0,
        )
        visual_floor_ref.lint_ignore = True
        visual_floor_ref.next_to(VGroup(*header_slots), DOWN, buff=0.34)
        for slot, vis in zip(header_slots, visuals):
            vis.match_x(slot).align_to(visual_floor_ref, DOWN)

        # Center vertical hairlines vertically across the full colonnade (text + visuals)
        colonnade_span = VGroup(*headers, *visuals)
        for v_line in v_dividers:
            v_line.match_y(colonnade_span)

        # Unified golden foundation data bus connecting all 4 visuals from RIGHT to LEFT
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
                [vis.get_center()[0], visual_floor_ref.get_bottom()[1], 0.0],
                [vis.get_center()[0], bus_rail.get_center()[1], 0.0],
                color=acc_c,
                stroke_width=2.2,
                stroke_opacity=0.82,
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
            hdr_rt = max(0.35, scene.dur("s08.citizen", cap=0.95))
            reveal_text(
                scene,
                hdr,
                run_time=hdr_rt,
                plate_mob=plate,
                word_timestamps=cue_word_timestamps(scene, hdr, "s08.citizen", hdr_rt),
            )
            scene.play(
                pop_in(headers[0], shift=LEFT * 0.16),
                pop_in(visuals[0], shift=UP * 0.18),
                pop_in(headers[1], shift=LEFT * 0.16),
                pop_in(visuals[1], shift=UP * 0.18),
                Create(v_dividers[0]),
                plate.animate.scale(1.03),
                run_time=scene.dur("s08.citizen", cap=1.0),
                rate_func=ease_out_cubic,
            )
            kb_wait(scene, plate, "s08.path")
            scene.play(
                Create(v_dividers[1]),
                pop_in(headers[2], shift=LEFT * 0.16),
                pop_in(visuals[2], shift=UP * 0.18),
                Create(v_dividers[2]),
                pop_in(headers[3], shift=LEFT * 0.16),
                pop_in(visuals[3], shift=UP * 0.18),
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
                    *[Indicate(v.glow_target, scale_factor=1.08, color=C.GOLD_LIGHT) for v in visuals],
                    lag_ratio=0.14,
                ),
                run_time=scene.dur("s08.door", cap=1.1),
            )
            lock_2d_hud(scene, plate, *chunks)
            store_shot(scene, Group(plate, *chunks))

        def _s08_motion(scene):
            for idx, vis in enumerate(visuals):
                attach_fg_float(scene, vis, amp=0.022, freq=1.35, phase=idx * 0.8)
                attach_fg_pulse(scene, vis.glow_target, base_opacity=0.88, amp=0.12, freq=1.9, phase=idx * 0.7)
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
