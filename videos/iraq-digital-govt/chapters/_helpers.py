"""Shared chapter helpers for Iraq Digital Government (Chapters 01–14).

Centralizes HUD locking, word-cued choreography wrappers, SMPTE/caption-safe
re-hook & CTA beats, BiDi-immune percentage helpers, mobile-safe width fitting,
IraqPass smartphone defaults, and uniform framed people portraits so
`shots01_*.py`..`shots14_*.py` carry zero duplicated boilerplate.
"""
from __future__ import annotations

from functools import partial
import re

from components.arabic import ar, ar_paragraph, ar_title
from components.cards import rtl_grid, smartphone_mockup
from components.charts import (
    bar_chart_rtl,
    gauge_rtl,
    progress_bar_rtl,
    timeline_nodes_rtl,
)
from components.icons import (
    load_sanitized_svg_mobject,
    sanitize_svg_markup,
    validate_and_sanitize_svg_strict,
)
from components.layout import (
    centered_stack,
    rtl_row,
    rtl_stack,
)
from components.plates import _is_valid_cached_file
from components.realmedia import bg as _bg
from components.shot_helpers import (
    REAL_ROOT,
    ChapterPlateEngine,
    cine as _cine,
    cine_linear_hud,
    cue_word_timestamps as _cue_word_timestamps,
    lock_2d_hud as _lock_2d_hud,
    play_rehook_beat as _play_rehook_beat,
    shot_bignum,
    show_shot as _show_shot,
)
from components.tokens import C
from pipeline.common import GOLD, TEAL, _atomic_write_text, fit, pct_num

# Episode-specific 4K chapter plate engines for iraq-digital-govt
CH02_PLATES = ChapterPlateEngine("ch02_04", cache_subdir="graded", center_mode=False)
CH05_PLATES = ChapterPlateEngine("ch05_07", cache_subdir="graded", center_mode=False)
CH11_PLATES = ChapterPlateEngine("ch11_14", cache_subdir="plates", center_mode=True)


def chapter_plate(
    name: str,
    *,
    engine: ChapterPlateEngine | None = CH02_PLATES,
    darken: float = 0.40,
    tint: float = 0.28,
    sat: float = 1.10,
    focus: tuple[float, float] = (0.5, 0.5),
    crop=None,
    blur: float = 0.0,
    scrims=(("top", 0.88, 0.46), ("bottom", 0.90, 0.52)),
    anchor_3d: bool = True,
):
    """Unified graded 4K background plate helper shared across Chapters 01–04."""
    if engine is None:
        return _bg(name, darken=darken, tint=tint, scrims=scrims)
    from manim import IN

    kwargs = {
        "darken": darken,
        "tint": tint,
        "focus": focus,
        "sat": sat,
        "crop": crop,
        "scrims": scrims,
    }
    if blur:
        kwargs["blur"] = blur
    plate = engine.ext_plate(name, **kwargs)
    if anchor_3d:
        plate.shade_in_3d = True
        plate.get_z_index_reference_point = lambda: IN * 1000
    return plate


def ch08_plate(name: str, darken: float = 0.5, tint: float = 0.45):
    """Graded 4K background plate helper scoped to iraq-digital-govt ch08_10 assets."""
    canonical = (
        name
        if any(name.startswith(p) for p in ("ch02_04/", "ch05_07/", "ch08_10/", "ch11_14/", "extra-sources/"))
        else f"ch08_10/{name}"
    )
    return _bg(
        canonical,
        darken=darken,
        tint=tint,
        scrims=(("top", 0.92, 0.42), ("bottom", 0.92, 0.52)),
    )


def iraq_map_mob(height: float = 3.4, fill: str = TEAL, stroke: str = GOLD):
    """Glowing Iraq outline isolated from the licensed NordNordWest SVG map (sanitized & atomic)."""
    src = REAL_ROOT / "extra-sources" / "s18-iraq-map-nordnordwest.svg"
    out = CH02_PLATES.cache_dir / "iraq_only.svg"
    if not _is_valid_cached_file(out):
        raw_svg = src.read_text(encoding="utf-8")
        # Strip only the exact standard W3C SVG 1.1 public DOCTYPE (no internal subset)
        # emitted by Illustrator on the licensed NordNordWest map; any custom DTD/ENTITY
        # remains rejected by validate_and_sanitize_svg_strict.
        raw_svg = re.sub(
            r'<!DOCTYPE\s+svg\s+PUBLIC\s+"-//W3C//DTD SVG 1\.1//EN"\s+"http://www\.w3\.org/Graphics/SVG/1\.1/DTD/svg11\.dtd"\s*>',
            "",
            raw_svg,
            count=1,
        )
        validated = validate_and_sanitize_svg_strict(raw_svg)
        svg = sanitize_svg_markup(validated, reject_dtd=True)
        m = re.search(r'<path[^>]*fill="#FEFEE9"[^>]*d="([^"]+)"', svg, re.S)
        if m is None:
            m = re.search(r'<path[^>]*d="([^"]+)"[^>]*fill="#FEFEE9"', svg, re.S)
        if m is None:
            raise ValueError(f"Could not isolate Iraq path from SVG: {src}")
        d = m.group(1)
        isolated = sanitize_svg_markup(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1240.172 1263.234">'
            f'<path d="{d}" fill="{TEAL}" fill-opacity="0.85" '
            f'stroke="{GOLD}" stroke-width="7" stroke-linejoin="round"/></svg>',
            reject_dtd=True,
        )
        _atomic_write_text(out, isolated, encoding="utf-8")
    mob = load_sanitized_svg_mobject(out)
    mob.scale_to_fit_height(height)
    mob.set_fill(fill, opacity=0.82)
    mob.set_stroke(stroke, width=5, opacity=0.95)
    return mob


def iraq_pass_phone(
    *,
    width: float = 2.08,
    height: float = 4.18,
    accent: str = C.TEAL,
    status_color: str = C.TEAL,
    title_text: str | None = "عراق باس",
    sub_text: str | None = "هوية رقمية",
    emblem_text: str | None = "؟",
    show_scan_arc: bool = False,
    show_qr: bool = True,
    **kwargs,
):
    """Thin episode-specific wrapper supplying عراق باس defaults to `components.layout.smartphone_mockup()`."""
    if kwargs.get("show_app_grid") and "app_icons" not in kwargs:
        kwargs["app_icons"] = (
            ("grid-fill", C.TEAL),
            ("passport-fill", C.SKY_LIGHT),
            ("wallet2", C.GOLD),
            ("heart-pulse-fill", C.CORAL),
            ("person-vcard-fill", C.TEAL_LIGHT),
            ("file-earmark-text-fill", C.GOLD_LIGHT),
            ("building-fill", C.SKY_LIGHT),
            ("qr-code-scan", C.TEAL),
            ("gear-fill", C.CREAM),
        )
    return smartphone_mockup(
        width=width,
        height=height,
        accent=accent,
        status_color=status_color,
        title_text=title_text,
        sub_text=sub_text,
        emblem_text=emblem_text,
        show_scan_arc=show_scan_arc,
        show_qr=show_qr,
        **kwargs,
    )


lock_2d_hud = partial(_lock_2d_hud, replace=True)
show_cued = partial(_show_shot, lock_hud=True)
cine_cued_hud = partial(_cine, mode="cued")
cine_graph_hud = partial(_cine, mode="graph")
cue_word_timestamps = partial(_cue_word_timestamps, relative=True)
play_pill_rehook = partial(_play_rehook_beat, style="pill")


def fit_width(mob, max_w: float):
    """Scale mob down to `max_w` while enforcing the >= 38pt mobile typography floor."""
    return fit(mob, max_w)


def pct_value(value: str | int | float, size: int = 72, color: str = GOLD, bg: str = C.BG):
    """BiDi-immune percentage mobject (`%` always visually left of digits)."""
    return pct_num(str(value), size=size, color=color, bg=bg)


def framed_portrait_clean(
    person_key: str,
    width: float = 2.6,
    height: float = 3.9,
    *,
    border: str = GOLD,
    border_width: int = 10,
    focus: tuple[float, float] = (0.5, 0.22),
):
    """Render an owner-supplied 2:3 person portrait from `assets/people/` with a mandatory clean border."""
    from components.realmedia import framed_portrait

    bw = max(8, int(border_width))
    return framed_portrait(
        person_key,
        width=width,
        height=height,
        border=border,
        border_width=bw,
        focus=focus,
    )


def portrait_pair_uniform(
    person_keys: list[str] | tuple[str, ...],
    width: float = 2.6,
    height: float = 3.9,
    *,
    border: str = GOLD,
    border_width: int = 10,
):
    """Render multiple 2:3 people portraits in the same shot with identical dimensions and clean borders."""
    from components.realmedia import enforce_uniform_portrait_dimensions, framed_portrait_pair

    bw = max(8, int(border_width))
    pair = framed_portrait_pair(
        list(person_keys),
        width=width,
        height=height,
        border=border,
        border_width=bw,
    )
    enforce_uniform_portrait_dimensions(list(pair), width=width, height=height)
    return pair


# ---------------------------------------------------------------------------
# Chapter 01 (Opening) Episode-Scoped Visual Builders
# ---------------------------------------------------------------------------

def _mark_decorative_tree(mob):
    """Recursively mark decorative vector primitives as lint_ignore."""
    mob.lint_ignore = True
    for sub in mob.submobjects:
        _mark_decorative_tree(sub)
    return mob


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

    traces_img = _build_ministry_emblem_traces_image()
    traces_mob = ImageMobject(np.asarray(traces_img))
    traces_mob.scale_to_fit_height(float(height))
    traces_mob.lint_ignore = True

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
    title_grp = centered_stack(line1, line2, buff=max(0.06, float(height) * 0.022))
    max_title_h = float(traces_mob.height) * 0.25
    if float(title_grp.height) > max_title_h and float(title_grp.height) > 1e-6:
        title_grp.scale_to_fit_height(max_title_h)
    if float(title_grp.width) > inner_w and float(title_grp.width) > 1e-6:
        title_grp.scale_to_fit_width(inner_w)
    title_grp.move_to(traces_mob.get_center())

    emblem = Group(traces_mob, title_grp)
    emblem.traces = traces_mob
    emblem.title_mob = title_grp
    emblem.is_boxless = True
    emblem.canonical_title = "وزارة الاقتصاد الرقمي"
    emblem.source_text = "وزارة الاقتصاد الرقمي"
    return emblem


def ch01_decree_vs_law_diagram():
    """Concrete animated visual diagram for S02NoLaw:
    layered ministerial decree folio with embossed wax seal, tilting balance beam,
    and dashed hollow missing statute-book silhouette with warning cross."""
    from manim import (
        DL, DOWN, LEFT, RIGHT, UP,
        Circle, DashedLine, DashedVMobject, Dot, Line, Polygon, RegularPolygon, RoundedRectangle, VGroup,
    )
    from components.layout import divider
    from pipeline.common import CORAL

    folio_shadow = RoundedRectangle(
        width=2.16, height=1.12, corner_radius=0.07,
        fill_color="#05030B", fill_opacity=0.65, stroke_width=0,
    )
    folio_shadow.shift(RIGHT * 0.08 + DOWN * 0.08)
    page_edge_2 = RoundedRectangle(
        width=2.10, height=1.06, corner_radius=0.06,
        fill_color="#231942", fill_opacity=0.92, stroke_color=C.BORDER, stroke_width=1.4,
    )
    page_edge_2.shift(RIGHT * 0.05 + DOWN * 0.05)
    page_edge_1 = RoundedRectangle(
        width=2.10, height=1.06, corner_radius=0.06,
        fill_color="#2A1F4D", fill_opacity=0.95, stroke_color=C.BORDER, stroke_width=1.5,
    )
    page_edge_1.shift(RIGHT * 0.025 + DOWN * 0.025)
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
    line_2 = divider(color=C.TEXT_SOFT, width=0.90, stroke_width=1.8, opacity=0.68).move_to(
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
    seal.lint_ignore = True
    decree_stack = VGroup(sheets, seal)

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
    right_pan = Dot(point=beam.get_right(), radius=0.085, color=GOLD)
    left_pan = Dot(point=beam.get_left(), radius=0.085, color=CORAL)
    scale_arm = VGroup(beam, right_pan, left_pan)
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
        color=CORAL, stroke_width=2.0, stroke_opacity=0.68, dash_length=0.10,
    )
    law_slot = VGroup(book_outline, book_spine)
    slash_a = Line([-0.26, 0.26, 0.0], [0.26, -0.26, 0.0], color=CORAL, stroke_width=2.8)
    slash_b = Line([-0.26, -0.26, 0.0], [0.26, 0.26, 0.0], color=CORAL, stroke_width=2.8)
    warning_x = VGroup(slash_a, slash_b).move_to(book_outline.get_center() + LEFT * 0.14)
    missing_law = VGroup(law_slot, warning_x)

    diagram = VGroup(decree_stack, scale_grp, connector, missing_law).arrange(DOWN, buff=0.16)
    diagram.sheets = sheets
    diagram.seal = seal
    diagram.scale_arm = scale_arm
    diagram.connector = connector
    diagram.law_slot = law_slot
    diagram.warning_x = warning_x
    return diagram


def ch01_cost_vs_service_visual(width: float = 7.05):
    """Institutional cost-vs-service balance indicator for S03ExpansionCost."""
    from manim import DOWN, RIGHT, Line, RoundedRectangle, VGroup
    from components.layout import divider
    from pipeline.common import CORAL

    pillars = VGroup()
    for h_val, col in ((0.30, GOLD), (0.48, C.GOLD_LIGHT), (0.68, CORAL)):
        pillars.add(
            RoundedRectangle(width=0.20, height=h_val, corner_radius=0.04, fill_color=col, fill_opacity=0.94, stroke_width=0)
        )
    pillars.arrange(RIGHT, buff=0.14, aligned_edge=DOWN)
    pillar_base = divider(color=CORAL, width=float(pillars.width) * 1.12, stroke_width=2.0, opacity=0.85)
    pillar_base.next_to(pillars, DOWN, buff=0.16)
    pillars_grp = VGroup(pillars, pillar_base)

    flow_rail = divider(color=GOLD, width=1.90, stroke_width=2.6, opacity=0.78)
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

    meter_track = RoundedRectangle(
        width=2.15, height=0.15, corner_radius=0.06,
        fill_color=C.SURFACE_ELEVATED, fill_opacity=0.86, stroke_color=TEAL, stroke_width=1.4,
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
    from pipeline.common import GREEN, SKY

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
    from pipeline.common import SKY

    gold_c = _ui_color(GOLD, C.BG)
    teal_c = _ui_color(TEAL, C.BG)
    sky_c = _ui_color(SKY, C.BG)

    # Stepped institutional pedestal + 2 flanking 3D digital-state towers + official Ministry emblem
    pedestal = pedestal_3d(
        width=4.60, height=0.22, depth=0.68, color="#141C33",
        top_color=gold_c, top_height=0.055, tilt_deg=(14, 0),
    )
    emblem = ch01_ministry_emblem(height=2.15)
    emblem.next_to(pedestal, UP, buff=0.14).match_x(pedestal)

    # RIGHT heritage stepped tablet-tower (cuneiform clay-gold palette)
    right_tower = tower_3d(
        width=0.92, height=1.95, depth=0.55, color="#241D38",
        accent=gold_c, floors=4, tilt_deg=(14, -18),
    )
    right_plinth = block_3d(
        width=1.18, height=0.22, depth=0.65, color="#161C30",
        accent=gold_c, tilt_deg=(14, -18),
    )
    right_tower.next_to(right_plinth, UP, buff=-0.04).match_x(right_plinth)
    right_wing = VGroup(right_plinth, right_tower)

    # LEFT digital state tower (sovereign teal/sky server architecture)
    left_tower = tower_3d(
        width=0.92, height=1.95, depth=0.55, color="#132238",
        accent=teal_c, floors=4, tilt_deg=(14, 18),
    )
    left_plinth = block_3d(
        width=1.18, height=0.22, depth=0.65, color="#101A2E",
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
        d.lint_ignore = True
        d.match_x(target_mob).match_y(bridge_rail)
        nodes.add(d)

    # Subtle telemetry chips flanking the pedestal
    chip_r = RoundedRectangle(width=0.44, height=0.08, corner_radius=0.03, fill_color=gold_c, fill_opacity=0.88, stroke_width=0)
    chip_l = RoundedRectangle(width=0.44, height=0.08, corner_radius=0.03, fill_color=teal_c, fill_opacity=0.88, stroke_width=0)
    chip_r.lint_ignore = True
    chip_l.lint_ignore = True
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
    built cleanly with `components/three_d.py` builders (`block_3d`, `plinth_3d`)."""
    from manim import (
        DOWN, LEFT, RIGHT, UP,
        Circle, Cylinder, DashedVMobject, Dot, Line, RoundedRectangle, VGroup,
    )
    from components.layout import divider
    from components.three_d import block_3d, plinth_3d
    from components.tokens import ui_color as _ui_color
    from pipeline.common import CORAL

    teal_c = _ui_color(TEAL, C.BG)
    gold_c = _ui_color(GOLD, C.BG)
    coral_c = _ui_color(CORAL, C.BG)

    tablet_depth = block_3d(
        width=3.10, height=4.35, depth=0.24, color="#10182B",
        fill_opacity=0.96, tilt_deg=(-4.5, 8.0),
    )
    tablet_face = RoundedRectangle(
        width=3.02, height=4.26, corner_radius=0.14,
        fill_color="#141C33", fill_opacity=0.96, stroke_color=gold_c, stroke_width=2.6,
    )
    cornice = block_3d(
        width=2.52, height=0.22, depth=0.20, color=gold_c,
        fill_opacity=0.92, tilt_deg=None,
    )
    cornice.align_to(tablet_face, UP).shift(DOWN * 0.28)

    hdr_lines = VGroup(
        RoundedRectangle(corner_radius=0.03, width=2.24, height=0.09, fill_color=C.CREAM, fill_opacity=0.78, stroke_width=0),
        RoundedRectangle(corner_radius=0.03, width=1.56, height=0.07, fill_color=gold_c, fill_opacity=0.62, stroke_width=0),
    ).arrange(DOWN, buff=0.10, aligned_edge=RIGHT)
    hdr_lines.next_to(cornice, DOWN, buff=0.22).align_to(cornice, RIGHT)

    clauses = VGroup()
    redacted_marks = VGroup()
    for idx in range(4):
        if idx < 2:
            bar = block_3d(
                width=2.36, height=0.24, depth=0.16, color=teal_c,
                fill_opacity=0.92, tilt_deg=None,
            )
            clauses.add(bar)
        else:
            slot = DashedVMobject(
                RoundedRectangle(
                    width=2.36, height=0.24, corner_radius=0.04,
                    color=coral_c, stroke_width=2.0, stroke_opacity=0.80,
                ),
                num_dashes=18, dashed_ratio=0.58,
            )
            strike = Line(
                slot.get_left() + RIGHT * 0.14, slot.get_right() + LEFT * 0.14,
                color=coral_c, stroke_width=3.2,
            )
            redacted_marks.add(strike)
            clauses.add(VGroup(slot, strike))
    clauses.arrange(DOWN, buff=0.22)
    clauses.next_to(hdr_lines, DOWN, buff=0.34).match_x(tablet_face)

    seal_cyl = Cylinder(
        radius=0.40, height=0.18, direction=[0, 0, 1],
        fill_color=gold_c, fill_opacity=0.92, stroke_width=0, resolution=(1, 24),
    )
    seal_cyl.set_shade_in_3d(False)
    seal_cyl.rotate(0.24, axis=RIGHT).rotate(-0.18, axis=UP)
    seal_ring = Circle(radius=0.30, color=C.CREAM, stroke_width=2.0, stroke_opacity=0.82)
    seal_core = Dot(radius=0.075, color=teal_c)
    seal_grp = VGroup(seal_cyl, seal_ring, seal_core)
    seal_grp.align_to(tablet_face, DOWN).align_to(cornice, LEFT).shift(UP * 0.28 + RIGHT * 0.12)

    sig_line = divider(color=C.TEXT_SOFT, width=1.15, stroke_width=2.0, opacity=0.72)
    sig_line.next_to(seal_grp, RIGHT, buff=0.28).match_y(seal_grp)

    base_plinth = plinth_3d(
        width=3.28, color=gold_c, height=0.14, depth=0.26, fill_opacity=0.78, tilt_deg=None,
    )
    base_plinth.next_to(tablet_face, DOWN, buff=0.08)

    charter = VGroup(tablet_depth, tablet_face, cornice, hdr_lines, clauses, sig_line, seal_grp, base_plinth)
    charter.tablet = VGroup(tablet_depth, tablet_face)
    charter.cornice = cornice
    charter.clauses = clauses
    charter.redacted_marks = redacted_marks
    charter.seal = seal_grp
    charter.base_plinth = base_plinth
    return charter


def _ch01_s08_visual_iraq_pass_id():
    from manim import DOWN, LEFT, PI, RIGHT, UP, Arc, Circle, Rectangle, RoundedRectangle, VGroup
    from components.layout import divider
    from components.tokens import ui_color as _ui_color

    teal_c, teal_hi, gold_c = _ui_color(TEAL, C.BG), C.TEAL_LIGHT, _ui_color(GOLD, C.BG)
    card_depth = RoundedRectangle(
        width=2.16, height=1.36, corner_radius=0.11,
        fill_color="#071324", fill_opacity=0.88, stroke_color=teal_c, stroke_width=1.0, stroke_opacity=0.40,
    ).shift(RIGHT * 0.06 + DOWN * 0.06)
    card = RoundedRectangle(
        width=2.16, height=1.36, corner_radius=0.11,
        fill_color=C.SURFACE_DEEP, fill_opacity=0.96, stroke_color=teal_c, stroke_width=2.2,
    )
    top_bar = RoundedRectangle(
        width=1.84, height=0.045, corner_radius=0.02, fill_color=teal_hi, fill_opacity=0.88, stroke_width=0,
    ).align_to(card, UP).next_to(card.get_top(), DOWN, buff=0.11).match_x(card)

    bio_box = RoundedRectangle(
        width=0.56, height=0.72, corner_radius=0.06,
        fill_color="#0D192B", fill_opacity=0.94, stroke_color=teal_c, stroke_width=1.4, stroke_opacity=0.78,
    )
    bio_sil = VGroup(
        Circle(radius=0.11, fill_color=teal_hi, fill_opacity=0.88, stroke_width=0),
        Arc(radius=0.20, start_angle=0.15 * PI, angle=0.70 * PI, color=teal_hi, stroke_width=2.6, stroke_opacity=0.86),
    ).arrange(DOWN, buff=0.05).match_x(bio_box).match_y(bio_box)
    bio_frame = VGroup(bio_box, bio_sil)

    chip_body = RoundedRectangle(
        width=0.36, height=0.26, corner_radius=0.04,
        fill_color=gold_c, fill_opacity=0.95, stroke_color=C.GOLD_LIGHT, stroke_width=1.0,
    )
    chip_h = divider(color=C.SURFACE_DEEP, width=0.32, stroke_width=1.0, opacity=0.72)
    chip_v_pair = VGroup(
        divider(color=C.SURFACE_DEEP, height=0.22, orientation="v", stroke_width=1.0, opacity=0.72),
        divider(color=C.SURFACE_DEEP, height=0.22, orientation="v", stroke_width=1.0, opacity=0.72),
    ).arrange(RIGHT, buff=0.11)
    chip_h.match_x(chip_body).match_y(chip_body)
    chip_v_pair.match_x(chip_body).match_y(chip_body)
    chip = VGroup(chip_body, chip_h, chip_v_pair)

    data_lines = VGroup(
        RoundedRectangle(width=1.04, height=0.055, corner_radius=0.025, fill_color=C.CREAM, fill_opacity=0.82, stroke_width=0),
        RoundedRectangle(width=0.78, height=0.050, corner_radius=0.025, fill_color=teal_hi, fill_opacity=0.76, stroke_width=0),
        RoundedRectangle(width=0.56, height=0.045, corner_radius=0.02, fill_color=C.CREAM, fill_opacity=0.52, stroke_width=0),
    ).arrange(DOWN, buff=0.075, aligned_edge=RIGHT)
    left_col = VGroup(chip, data_lines).arrange(DOWN, buff=0.14, aligned_edge=LEFT)
    mid_row = VGroup(left_col, bio_frame).arrange(RIGHT, buff=0.18, aligned_edge=UP).next_to(top_bar, DOWN, buff=0.12).match_x(card)

    bar_widths = (0.045, 0.025, 0.06, 0.025, 0.04, 0.055, 0.025, 0.045, 0.03, 0.06, 0.025, 0.045, 0.05, 0.03)
    mrz_bars = VGroup(
        *[
            Rectangle(width=bw, height=0.13, fill_color=teal_hi if idx % 3 == 0 else C.CREAM,
                      fill_opacity=0.68 if idx % 2 == 0 else 0.42, stroke_width=0)
            for idx, bw in enumerate(bar_widths)
        ]
    ).arrange(RIGHT, buff=0.055).next_to(card.get_bottom(), UP, buff=0.11).match_x(card)

    vis = VGroup(card_depth, card, top_bar, mid_row, mrz_bars)
    _mark_decorative_tree(vis)
    vis.glow_target = VGroup(top_bar, chip)
    return vis


def _ch01_s08_visual_non_oil_chart():
    from manim import DOWN, RIGHT, UP, Dot, Rectangle, RoundedRectangle, VGroup, VMobject
    from components.layout import divider
    from components.tokens import ui_color as _ui_color
    from pipeline.common import CORAL

    coral_c, coral_hi, gold_c = _ui_color(CORAL, C.BG), "#FFC4D2", _ui_color(GOLD, C.BG)
    chart_w, chart_h = 2.14, 1.34
    guide = Rectangle(width=chart_w, height=chart_h, fill_opacity=0.0, stroke_opacity=0.0)
    baseline = divider(color=C.BORDER, width=chart_w, stroke_width=2.2, opacity=0.88).align_to(guide, DOWN).match_x(guide)
    grid_lines = VGroup()
    for frac in (0.30, 0.58, 0.86):
        g_line = divider(color=C.BORDER, width=chart_w, stroke_width=0.9, opacity=0.30)
        g_line.next_to(baseline, UP, buff=chart_h * frac).match_x(baseline)
        grid_lines.add(g_line)

    bars = VGroup()
    for bh, fill_col, rim_op in (
        (0.28, "#1A223A", 0.55), (0.44, "#26233E", 0.66), (0.62, "#3A2340", 0.78),
        (0.84, "#572844", 0.88), (1.06, "#7A2E4B", 0.96),
    ):
        bar = RoundedRectangle(
            width=0.26, height=bh, corner_radius=0.03,
            fill_color=fill_col, fill_opacity=0.94, stroke_color=coral_c, stroke_width=1.6, stroke_opacity=rim_op,
        )
        cap = Rectangle(width=0.26, height=0.045, fill_color=coral_hi if bh >= 0.80 else coral_c, fill_opacity=rim_op, stroke_width=0)
        cap.align_to(bar, UP).match_x(bar)
        bars.add(VGroup(bar, cap))
    bars.arrange(RIGHT, buff=0.16, aligned_edge=DOWN).next_to(baseline, UP, buff=0.02).match_x(baseline)

    bar_tops = [b.get_top() + UP * 0.14 for b in bars]
    trend_halo = VMobject(color=gold_c, stroke_width=2.6, stroke_opacity=0.24).set_points_smoothly(bar_tops)
    trend_curve = VMobject(color=C.GOLD_LIGHT, stroke_width=2.6, stroke_opacity=0.98).set_points_smoothly(bar_tops)
    peak_dot = VGroup(
        Dot(point=bar_tops[-1], radius=0.11, color=gold_c, fill_opacity=0.30),
        Dot(point=bar_tops[-1], radius=0.055, color=C.GOLD_LIGHT, fill_opacity=1.0),
    )
    vis = VGroup(guide, grid_lines, baseline, bars, trend_halo, trend_curve, peak_dot)
    _mark_decorative_tree(vis)
    vis.glow_target = VGroup(trend_halo, trend_curve, peak_dot)
    return vis


def _ch01_s08_visual_contactless_card():
    from manim import DOWN, LEFT, PI, RIGHT, UP, Arc, Circle, Rectangle, RoundedRectangle, VGroup
    from components.layout import divider
    from components.tokens import ui_color as _ui_color
    from pipeline.common import CORAL

    gold_c, gold_hi, coral_c = _ui_color(GOLD, C.BG), C.GOLD_LIGHT, _ui_color(CORAL, C.BG)
    card = RoundedRectangle(
        width=1.78, height=1.12, corner_radius=0.10,
        fill_color=C.SURFACE_DEEP, fill_opacity=0.96, stroke_color=gold_c, stroke_width=2.2,
    )
    sheen = divider(color=gold_hi, width=1.52, stroke_width=1.2, opacity=0.28).next_to(card.get_top(), DOWN, buff=0.13).match_x(card)
    chip_body = RoundedRectangle(
        width=0.33, height=0.23, corner_radius=0.035,
        fill_color=gold_c, fill_opacity=0.95, stroke_color=gold_hi, stroke_width=1.0,
    )
    chip_h = divider(color=C.SURFACE_DEEP, width=0.29, stroke_width=1.0, opacity=0.72).match_x(chip_body).match_y(chip_body)
    chip_v = divider(color=C.SURFACE_DEEP, height=0.19, orientation="v", stroke_width=1.0, opacity=0.72).match_x(chip_body).match_y(chip_body)
    chip = VGroup(chip_body, chip_h, chip_v).next_to(sheen, DOWN, buff=0.13).align_to(sheen, LEFT)

    num_groups = VGroup(
        *[RoundedRectangle(width=0.30, height=0.052, corner_radius=0.025, fill_color=C.CREAM,
                           fill_opacity=0.78 if i == 3 else 0.52, stroke_width=0) for i in range(4)]
    ).arrange(RIGHT, buff=0.08).next_to(chip, DOWN, buff=0.15).match_x(card)

    holder_line = RoundedRectangle(width=0.66, height=0.042, corner_radius=0.02, fill_color=gold_hi, fill_opacity=0.58, stroke_width=0)
    ring_l = Circle(radius=0.082, fill_color=coral_c, fill_opacity=0.86, stroke_width=0)
    ring_r = Circle(radius=0.082, fill_color=gold_c, fill_opacity=0.86, stroke_width=0).next_to(ring_l, RIGHT, buff=-0.062)
    bottom_row = VGroup(holder_line, VGroup(ring_l, ring_r)).arrange(RIGHT, buff=0.48).next_to(card.get_bottom(), UP, buff=0.11).match_x(card)
    card_grp = VGroup(card, sheen, chip, num_groups, bottom_row)

    nfc_waves = VGroup(
        Arc(radius=0.14, start_angle=-PI / 3.2, angle=2 * PI / 3.2, color=gold_hi, stroke_width=2.8, stroke_opacity=0.96),
        Arc(radius=0.23, start_angle=-PI / 3.2, angle=2 * PI / 3.2, color=gold_c, stroke_width=2.2, stroke_opacity=0.74),
        Arc(radius=0.32, start_angle=-PI / 3.2, angle=2 * PI / 3.2, color=gold_c, stroke_width=1.7, stroke_opacity=0.48),
    ).next_to(card_grp, RIGHT, buff=0.05).match_y(card_grp)

    card_unit = VGroup(card_grp, nfc_waves)
    guide = Rectangle(width=float(card_unit.width), height=1.36, fill_opacity=0.0, stroke_opacity=0.0)
    card_unit.align_to(guide, DOWN).match_x(guide)
    vis = VGroup(guide, card_unit)
    _mark_decorative_tree(vis)
    vis.glow_target = nfc_waves
    return vis


def _ch01_s08_visual_sovereign_cloud():
    import numpy as np
    from manim import DOWN, LEFT, RIGHT, UP, Dot, RoundedRectangle, VGroup, VMobject
    from components.layout import divider
    from components.tokens import ui_color as _ui_color
    from pipeline.common import SKY

    sky_c, sky_hi, teal_c = _ui_color(SKY, C.BG), "#B8E6FF", _ui_color(TEAL, C.BG)
    blades = VGroup()
    led_groups = VGroup()
    for idx in range(3):
        blade = RoundedRectangle(
            width=1.94, height=0.23, corner_radius=0.04,
            fill_color=C.SURFACE_DEEP, fill_opacity=0.96, stroke_color=sky_c, stroke_width=1.6, stroke_opacity=0.88,
        )
        leds = VGroup(
            Dot(radius=0.030, color=sky_hi if idx != 2 else teal_c, fill_opacity=0.98),
            Dot(radius=0.030, color=sky_c, fill_opacity=0.82),
            Dot(radius=0.028, color=C.GOLD_LIGHT if idx == 0 else sky_c, fill_opacity=0.72),
        ).arrange(RIGHT, buff=0.075).next_to(blade.get_left(), RIGHT, buff=0.14).match_y(blade)
        led_groups.add(leds)
        slots = VGroup(
            RoundedRectangle(width=0.62, height=0.036, corner_radius=0.015, fill_color=sky_hi, fill_opacity=0.42, stroke_width=0),
            RoundedRectangle(width=0.28, height=0.036, corner_radius=0.015, fill_color=sky_c, fill_opacity=0.30, stroke_width=0),
        ).arrange(RIGHT, buff=0.08).next_to(blade.get_right(), LEFT, buff=0.14).match_y(blade)
        blades.add(VGroup(blade, leds, slots))
    blades.arrange(DOWN, buff=0.075)

    rail_h = float(blades.height) + 0.04
    rail_l = divider(color=sky_c, height=rail_h, orientation="v", stroke_width=1.6, opacity=0.50).next_to(blades, LEFT, buff=0.07).match_y(blades)
    rail_r = divider(color=sky_c, height=rail_h, orientation="v", stroke_width=1.6, opacity=0.50).next_to(blades, RIGHT, buff=0.07).match_y(blades)
    rack = VGroup(rail_l, blades, rail_r)

    canopy = VMobject(fill_color=C.SURFACE_DEEP, fill_opacity=0.94, stroke_color=sky_hi, stroke_width=2.3)
    canopy.start_new_path(np.array([-0.60, 0.0, 0.0]))
    canopy.add_cubic_bezier_curve_to(np.array([-0.74, 0.02, 0.0]), np.array([-0.68, 0.28, 0.0]), np.array([-0.34, 0.25, 0.0]))
    canopy.add_cubic_bezier_curve_to(np.array([-0.24, 0.50, 0.0]), np.array([0.24, 0.50, 0.0]), np.array([0.34, 0.25, 0.0]))
    canopy.add_cubic_bezier_curve_to(np.array([0.68, 0.28, 0.0]), np.array([0.74, 0.02, 0.0]), np.array([0.60, 0.0, 0.0]))
    canopy.add_line_to(np.array([-0.60, 0.0, 0.0]))
    canopy.next_to(blades, UP, buff=0.14).match_x(blades)

    uplinks = VGroup(
        divider(color=sky_hi, height=0.14, orientation="v", stroke_width=1.8, opacity=0.78),
        divider(color=sky_hi, height=0.14, orientation="v", stroke_width=1.8, opacity=0.78),
    ).arrange(RIGHT, buff=0.34).next_to(blades, UP, buff=0.0).match_x(blades)

    vis = VGroup(rack, uplinks, canopy)
    _mark_decorative_tree(vis)
    vis.glow_target = VGroup(canopy, led_groups)
    return vis


def ch01_build_four_goals_colonnade(grid, hdr):
    """Build the full 4-column RTL institutional colonnade for S08FourGoals."""
    from manim import BOLD, DOWN, NORMAL, RIGHT, UP, Dot, Rectangle, RoundedRectangle, VGroup
    from components.layout import divider, scaled_ar_label
    from components.tokens import SAFE_CONTENT_WIDTH, ui_color as _ui_color
    from pipeline.common import CORAL, SKY

    col_w = 2.54
    specs = (
        ("1", "عراق باس", "هوية موحّدة", TEAL, C.TEAL_LIGHT, _ch01_s08_visual_iraq_pass_id),
        ("2", "خارج النفط", "إيرادات بديلة", CORAL, "#FFC4D2", _ch01_s08_visual_non_oil_chart),
        ("3", "تقليل الكاش", "دفع إلكتروني", GOLD, C.GOLD_LIGHT, _ch01_s08_visual_contactless_card),
        ("4", "سحابة وطنية", "توطين البيانات", SKY, "#B8E6FF", _ch01_s08_visual_sovereign_cloud),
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
        slot_guide.lint_ignore = True
        h_block.align_to(slot_guide, UP).align_to(slot_guide, RIGHT)
        header_slots.append(VGroup(slot_guide, h_block))
        if idx < len(headers) - 1:
            v_dividers.add(divider(color=C.BORDER, height=3.32, orientation="v", stroke_width=1.4, opacity=0.52))

    interleaved = [
        header_slots[0], v_dividers[0], header_slots[1], v_dividers[1],
        header_slots[2], v_dividers[2], header_slots[3],
    ]
    top_band = rtl_row(*interleaved, buff=0.20, aligned_edge=UP)

    visual_floor_ref = Rectangle(
        width=float(top_band.width), height=max(float(v.height) for v in visuals), fill_opacity=0.0, stroke_opacity=0.0,
    )
    visual_floor_ref.lint_ignore = True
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
        node.lint_ignore = True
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
    synth_bar.lint_ignore = True
    synth_strip = rtl_row(synth_bar, synth_txt, buff=0.20)
    synth_strip.next_to(bus_grp, DOWN, buff=0.26).align_to(bus_rail, RIGHT)

    composition = VGroup(*headers, v_dividers, *visuals, bus_grp, synth_strip)
    grid.place_in_body(composition, header_mob=hdr, gap=0.26)
    cols = tuple(VGroup(h, v) for h, v in zip(headers, visuals))
    return cols, headers, visuals, v_dividers, bus_grp, bus_rail, synth_strip


# ---------------------------------------------------------------------------
# Chapter 02 (Promises) Episode-Scoped Visual Builders
# ---------------------------------------------------------------------------

def ch02_build_ur_portal_phone():
    """Tall realistic ~9:19.5 Ur Portal smartphone (`width=2.36`, `height=4.85`)
    displaying the crisp official Ur Portal logo (uncircled), bold «بوابة أور»,
    and a 3x3 grid of animated digital e-service app tiles."""
    from components.icons import load_product_logo
    from components.tokens import ui_color

    ur_logo = load_product_logo("ur_portal.png", height=0.62)
    ur_logo.lint_ignore = True
    phone = smartphone_mockup(
        width=2.36,
        height=4.85,
        accent=ui_color(GOLD, C.BG),
        status_color=ui_color(GOLD, C.BG),
        title_text="بوابة أور",
        sub_text=None,
        emblem_mob=ur_logo,
        show_scan_arc=False,
        show_qr=False,
        show_chip=False,
        show_bars=False,
        show_app_grid=True,
        app_icons=(
            ("passport-fill", C.TEAL_LIGHT),
            ("person-vcard-fill", C.GOLD_LIGHT),
            ("file-earmark-check-fill", C.SKY_LIGHT),
            ("heart-pulse-fill", "#FF8FA3"),
            ("mortarboard-fill", C.GOLD_LIGHT),
            ("building-fill", C.TEAL_LIGHT),
            ("lightning-charge-fill", C.GOLD_LIGHT),
            ("car-front-fill", C.SKY_LIGHT),
            ("shield-fill-check", C.TEAL_LIGHT),
        ),
        title_size=40,
    )
    phone.shell_group = phone
    phone.apps_group = phone.app_tiles
    phone.ur_logo = ur_logo
    phone.ur_name = phone.title_mob
    return phone


def ch02_build_s12_total_1048():
    """Build the 3 concrete visuals, proportional split bar, KPI equation row, and
    caveat bar for S12Total1048 (457 paper + 591 electronic = 1,048 total)."""
    from manim import DOWN, LEFT, RIGHT, UP, Dot, Group, RoundedRectangle, VGroup
    from components.arabic import ar as _ar_core
    from components.cards import boxless_callout
    from components.icons import load_product_logo
    from components.layout import divider, mark_lint_ignore
    from components.tokens import text_color, ui_color
    from pipeline.common import CORAL

    coral_c, gold_c = ui_color(CORAL, C.BG), ui_color(GOLD, C.BG)

    sheet_b = RoundedRectangle(corner_radius=0.07, width=1.68, height=1.48, fill_color="#231426", fill_opacity=0.90, stroke_color=coral_c, stroke_width=1.5, stroke_opacity=0.55).shift(LEFT * 0.12 + DOWN * 0.08)
    sheet_m = RoundedRectangle(corner_radius=0.07, width=1.68, height=1.48, fill_color="#2B1630", fill_opacity=0.94, stroke_color=coral_c, stroke_width=1.8, stroke_opacity=0.72).shift(LEFT * 0.06 + DOWN * 0.04)
    sheet_f = RoundedRectangle(corner_radius=0.07, width=1.68, height=1.48, fill_color=C.SURFACE_DEEP, fill_opacity=0.97, stroke_color="#FFD6DE", stroke_width=2.2)
    sheet_hdr = RoundedRectangle(corner_radius=0.03, width=1.22, height=0.09, fill_color="#FFD6DE", fill_opacity=0.90, stroke_width=0).move_to(sheet_f.get_top() + DOWN * 0.22)
    sheet_lines = VGroup(
        *[divider(color=C.CREAM, width=1.12 - idx * 0.06, stroke_width=2.0, opacity=0.70 - idx * 0.12) for idx in range(4)]
    ).arrange(DOWN, buff=0.14, aligned_edge=RIGHT).move_to(sheet_f.get_center() + DOWN * 0.03)
    stamp_ring = Dot(radius=0.11, color=coral_c, fill_opacity=0.85).move_to(sheet_f.get_bottom() + UP * 0.22 + LEFT * 0.44)
    paper_obj = VGroup(sheet_b, sheet_m, sheet_f, sheet_hdr, sheet_lines, stamp_ring)
    mark_lint_ignore(paper_obj)

    tab_bezel = RoundedRectangle(corner_radius=0.14, width=2.28, height=1.56, fill_color=C.SURFACE_DEEP, fill_opacity=0.97, stroke_color=C.TEAL_LIGHT, stroke_width=2.4)
    tab_ur_logo = load_product_logo("ur_portal.png", height=0.28)
    tab_ur_logo.lint_ignore = True
    tab_ur_logo.move_to(tab_bezel.get_top() + DOWN * 0.22)
    tab_tiles = VGroup(
        *[
            RoundedRectangle(
                corner_radius=0.05, width=0.52, height=0.34,
                fill_color="#12313F" if idx % 2 == 0 else "#182848", fill_opacity=0.95,
                stroke_color=C.TEAL_LIGHT if idx % 2 == 0 else gold_c, stroke_width=1.5,
            )
            for idx in range(6)
        ]
    ).arrange_in_grid(rows=2, cols=3, buff=0.10).move_to(tab_bezel.get_center() + DOWN * 0.16)
    elec_obj = Group(tab_bezel, tab_ur_logo, tab_tiles)
    mark_lint_ignore(elec_obj)

    tot_frame = RoundedRectangle(corner_radius=0.14, width=1.96, height=1.56, fill_color="#241C0A", fill_opacity=0.97, stroke_color=C.GOLD_LIGHT, stroke_width=2.4)
    tot_bar = RoundedRectangle(corner_radius=0.03, width=1.56, height=0.08, fill_color=C.GOLD_LIGHT, fill_opacity=0.90, stroke_width=0).move_to(tot_frame.get_top() + DOWN * 0.20)
    tot_icon = load_product_logo("ur_portal.png", height=0.56).move_to(tot_frame.get_center() + UP * 0.02)
    tot_icon.lint_ignore = True
    mini_pa_w = 1.30 * (457.0 / 1048.0)
    tot_mini_bar = rtl_row(
        RoundedRectangle(corner_radius=0.04, width=mini_pa_w, height=0.10, fill_color="#FFD6DE", fill_opacity=0.94, stroke_width=0),
        RoundedRectangle(corner_radius=0.04, width=1.30 - mini_pa_w, height=0.10, fill_color=C.TEAL_LIGHT, fill_opacity=0.94, stroke_width=0),
        buff=0.06,
    ).move_to(tot_frame.get_bottom() + UP * 0.22)
    total_obj = Group(tot_frame, tot_bar, tot_icon, tot_mini_bar)
    mark_lint_ignore(total_obj)

    total_w, bar_gap = 10.90, 0.14
    paper_w = (total_w - bar_gap) * (457.0 / 1048.0)
    seg_paper = RoundedRectangle(corner_radius=0.06, width=paper_w, height=0.15, fill_color="#FFD6DE", fill_opacity=0.95, stroke_width=0)
    seg_elec = RoundedRectangle(corner_radius=0.06, width=(total_w - bar_gap) - paper_w, height=0.15, fill_color=C.TEAL_LIGHT, fill_opacity=0.95, stroke_width=0)
    meter = rtl_row(seg_paper, seg_elec, buff=bar_gap)

    def _kpi_stat(val: str, lbl: str, accent: str, num_col: str, visual):
        rule = divider(color=ui_color(accent, C.BG), width=2.25, stroke_width=2.4, opacity=0.90)
        v = shot_bignum(val, size=56, color=num_col)
        t = _ar_core(lbl, size=38.0, color=text_color(C.CREAM, C.BG), weight="BOLD")
        t.scale(30.0 / 38.0)
        t._effective_font_size = 30.0
        if t.width > 2.90:
            fit_s = 2.90 / float(t.width)
            t.scale(fit_s)
            t._effective_font_size *= fit_s
        return centered_stack(visual, rule, v, t, buff=0.14)

    k_pa = _kpi_stat("457", "ورقي", CORAL, "#FFD6DE", paper_obj)
    k_el = _kpi_stat("591", "إلكتروني", TEAL, C.TEAL_LIGHT, elec_obj)
    k_tot = _kpi_stat("1,048", "الإجمالي", GOLD, C.GOLD_LIGHT, total_obj)
    plus_op = shot_bignum("+", size=44, color=C.CREAM)
    eq_op = shot_bignum("=", size=44, color=C.GOLD_LIGHT)

    kpi_row = rtl_row(k_pa, plus_op, k_el, eq_op, k_tot, buff=0.48, aligned_edge=UP)
    k_tot[-1].match_y(k_el[-1])
    k_pa[-1].match_y(k_el[-1])
    plus_op.match_y(k_el[-2])
    eq_op.match_y(k_el[-2])

    caveat_bar = boxless_callout(
        "إعلان نيسان 2025 — مو عدد اليوم", CORAL,
        icon_name="exclamation-triangle-fill", max_width=10.4, size=26,
        text_col="#FFD6DE", underline=False, secondary=True,
    )
    body = centered_stack(kpi_row, meter, caveat_bar, buff=0.32)
    return body, paper_obj, elec_obj, total_obj, meter, k_pa, plus_op, k_el, eq_op, k_tot, caveat_bar


def ch02_build_merge_vs_silo_diagram():
    """Boxless RTL architectural comparison for S14UnifyOrRepeat: Unified Gateway (RIGHT)
    vs Duplicated Silos (LEFT) with zero circled icons (replaces `check-circle-fill` with
    a boxless uncircled `shield-check` + architectural plinth bar)."""
    from manim import BOLD, DOWN, LEFT, NORMAL, RIGHT, UP, Arrow, DashedLine, Group, VGroup
    from components.arabic import ar as _ar_core
    from components.icons import load_icon, load_product_logo, paired_icon_height
    from components.layout import ar_single_label, divider as _divider, scaled_ar_label
    from components.tokens import text_color, ui_color
    from pipeline.common import CORAL

    teal_c, gold_c, coral_c = ui_color(TEAL, C.BG), ui_color(GOLD, C.BG), ui_color(CORAL, C.BG)
    col_w = 5.10

    def _entity_title(text: str, *, max_width: float = 1.90, size: int = 27):
        t_col = text_color(C.CREAM, C.BG)
        base_pt = 38.0
        target_pt = max(24.0, float(size))
        mob = _ar_core(str(text).strip(), size=base_pt, color=t_col, weight=BOLD, allow_latin=str(text).strip().isascii())
        if target_pt < base_pt:
            mob.scale(target_pt / base_pt)
            mob._effective_font_size = target_pt
        if max_width and mob.width > float(max_width):
            fit_scale = float(max_width) / float(mob.width)
            mob.scale(fit_scale)
            mob._effective_font_size = float(getattr(mob, "_effective_font_size", target_pt)) * fit_scale
        return mob

    def _ur_entity(accent_col: str):
        ur_emblem = load_product_logo("ur_portal.png", height=0.54)
        ur_emblem.lint_ignore = True
        ur_cap = _entity_title("بوابة أور")
        ur_bar = _divider(color=accent_col, width=1.32, stroke_width=2.6, opacity=0.85)
        grp = Group(ur_emblem, ur_cap, ur_bar).arrange(DOWN, buff=0.14)
        grp.emblem, grp.cap, grp.bar = ur_emblem, ur_cap, ur_bar
        return grp

    def _qmark_entity(accent_col: str):
        q_fg = load_icon("question-lg", pack="bootstrap", color=accent_col, height=0.74)
        q_fg.flip(UP)
        q_fg.set_stroke(color="#060312", width=1.6, background=True)
        q_fg.lint_ignore = True
        ip_cap = _entity_title("عراق باس")
        ip_bar = _divider(color=accent_col, width=1.32, stroke_width=2.6, opacity=0.85)
        grp = Group(q_fg, ip_cap, ip_bar).arrange(DOWN, buff=0.14)
        grp.emblem, grp.cap, grp.bar = q_fg, ip_cap, ip_bar
        return grp

    def _align_entity_pair(left_ent, right_ent, mid_glyph=None, *, buff: float = 0.92):
        items = [left_ent, right_ent] if mid_glyph is None else [left_ent, mid_glyph, right_ent]
        row = Group(*items).arrange(RIGHT, buff=buff, aligned_edge=DOWN)
        right_ent.emblem.match_y(left_ent.emblem)
        if mid_glyph is not None:
            mid_glyph.match_y(left_ent.emblem)
        return row

    r_hdr_txt = ar_single_label("خيار التوحيد", max_width=col_w, color=C.TEAL_LIGHT, size=44, alignment="RIGHT", weight="BOLD")
    r_hdr_rule = _divider(color=teal_c, width=col_w, stroke_width=2.4, opacity=0.90)
    l_hdr_txt = ar_single_label("خيار التكرار", max_width=col_w, color="#FFD6DE", size=44, alignment="RIGHT", weight="BOLD")
    l_hdr_rule = _divider(color=coral_c, width=col_w, stroke_width=2.4, opacity=0.90)

    s_ur, s_ip = _ur_entity(coral_c), _qmark_entity(coral_c)
    x_ic = load_icon("x-lg", pack="bootstrap", color=coral_c, height=0.40)
    x_ic.lint_ignore = True
    l_top_nodes = _align_entity_pair(s_ip, s_ur, mid_glyph=x_ic, buff=0.42)

    n_ur, n_ip = _ur_entity(teal_c), _qmark_entity(teal_c)
    pair_span = float(s_ur.get_left()[0] - s_ip.get_right()[0])
    r_top_nodes = _align_entity_pair(n_ip, n_ur, buff=pair_span)

    # Boxless uncircled unified-gateway outcome (replaces check-circle-fill)
    n_hub_lbl = scaled_ar_label("بوابة واحدة", max_width=col_w - 0.70, color=C.GOLD_LIGHT, size=28, alignment="RIGHT", fit_via_scale=True, weight=BOLD)
    n_hub_ic = load_icon("shield-check", pack="bootstrap", color=teal_c, height=paired_icon_height(n_hub_lbl, min_height=0.40, max_height=0.48))
    n_hub_ic.lint_ignore = True
    n_hub_row = rtl_row(n_hub_ic, n_hub_lbl, buff=0.16)
    n_hub_ic.match_y(n_hub_lbl)
    n_hub_rule = _divider(color=gold_c, width=col_w, stroke_width=3.0, opacity=0.90)
    n_hub = VGroup(n_hub_row, n_hub_rule).arrange(DOWN, buff=0.14)
    n_hub_row.match_x(n_hub_rule)

    s_out_lbl = scaled_ar_label("تشتيت المواطن", max_width=col_w, color=C.CREAM, size=28, alignment="RIGHT", fit_via_scale=True, weight=NORMAL)
    s_out_rule = _divider(color=coral_c, width=col_w, stroke_width=3.0, opacity=0.88)

    col_gap = 0.46
    icon_gap = col_gap + max(0.0, (col_w - float(r_top_nodes.width)) * 0.5)
    v_div = _divider(color=C.CREAM, height=4.4, orientation="v", stroke_width=3.0, opacity=0.72)

    r_top_nodes.next_to(v_div, RIGHT, buff=icon_gap)
    l_top_nodes.next_to(v_div, LEFT, buff=icon_gap).match_y(r_top_nodes)
    icon_row = Group(r_top_nodes, l_top_nodes).match_y(v_div)

    hdr_y = float(icon_row.get_top()[1]) + 0.82
    r_hdr_rule.next_to(v_div, RIGHT, buff=col_gap).set_y(hdr_y)
    l_hdr_rule.next_to(v_div, LEFT, buff=col_gap).set_y(hdr_y)
    taller_hdr = r_hdr_txt if float(r_hdr_txt.height) >= float(l_hdr_txt.height) else l_hdr_txt
    shorter_hdr = l_hdr_txt if taller_hdr is r_hdr_txt else r_hdr_txt
    taller_rule = r_hdr_rule if taller_hdr is r_hdr_txt else l_hdr_rule
    shorter_rule = l_hdr_rule if taller_hdr is r_hdr_txt else r_hdr_rule
    taller_hdr.next_to(taller_rule, UP, buff=0.14).align_to(taller_rule, RIGHT)
    shorter_hdr.align_to(taller_hdr, UP).align_to(shorter_rule, RIGHT)
    r_hdr, l_hdr = VGroup(r_hdr_txt, r_hdr_rule), VGroup(l_hdr_txt, l_hdr_rule)

    bot_y = float(icon_row.get_bottom()[1]) - 0.82
    n_hub.next_to(v_div, RIGHT, buff=col_gap).set_y(bot_y - float(n_hub.height) / 2.0)
    s_out_rule.next_to(v_div, LEFT, buff=col_gap).match_y(n_hub_rule)
    s_out_lbl.match_x(s_out_rule).match_y(n_hub_lbl)
    s_out = VGroup(s_out_lbl, s_out_rule)

    r_target_y, r_target_x = float(n_hub_row.get_top()[1]) + 0.14, float(n_hub_row.get_center()[0])
    a_r1 = Arrow(n_ur.get_bottom() + DOWN * 0.06, RIGHT * (r_target_x + 0.34) + UP * r_target_y, color=teal_c, buff=0.06, stroke_width=2.6, tip_length=0.22)
    a_r2 = Arrow(n_ip.get_bottom() + DOWN * 0.06, RIGHT * (r_target_x - 0.34) + UP * r_target_y, color=teal_c, buff=0.06, stroke_width=2.6, tip_length=0.22)

    l_target_y = float(s_out_lbl.get_top()[1]) + 0.14
    d_l1 = DashedLine(RIGHT * float(s_ur.get_center()[0]) + UP * (float(s_ur.get_bottom()[1]) - 0.08), RIGHT * float(s_ur.get_center()[0]) + UP * l_target_y, color=coral_c, stroke_width=2.4, dash_length=0.11)
    d_l2 = DashedLine(RIGHT * float(s_ip.get_center()[0]) + UP * (float(s_ip.get_bottom()[1]) - 0.08), RIGHT * float(s_ip.get_center()[0]) + UP * l_target_y, color=coral_c, stroke_width=2.4, dash_length=0.11)

    right_panel = Group(r_hdr, r_top_nodes, n_hub, a_r1, a_r2)
    left_panel = Group(l_hdr, l_top_nodes, s_out, d_l1, d_l2)
    div_top = max(float(right_panel.get_top()[1]), float(left_panel.get_top()[1]))
    div_bot = min(float(right_panel.get_bottom()[1]), float(left_panel.get_bottom()[1]))
    v_div.put_start_and_end_on(RIGHT * float(v_div.get_x()) + UP * div_top, RIGHT * float(v_div.get_x()) + UP * div_bot)

    pair = Group(right_panel, v_div, left_panel)
    pair.right_panel, pair.divider, pair.left_panel = right_panel, v_div, left_panel
    pair.right_icon, pair.left_icon = r_top_nodes, l_top_nodes
    pair.merge_arrows, pair.silo_lines = VGroup(a_r1, a_r2), VGroup(d_l1, d_l2)
    pair.right_qmark, pair.left_qmark, pair.x_ic, pair.n_hub = n_ip.emblem, s_ip.emblem, x_ic, n_hub
    return pair


def ch02_build_pos_terminal_visual():
    """Realistic animated handheld POS payment terminal (~1:2 vertical) + ISO/IEC 7810 ID-1
    contactless bank card (1.586:1) built with `block_3d` + cash-to-zero meter."""
    from manim import DOWN, ORIGIN, PI, RIGHT, UP, Arc, Rectangle, RoundedRectangle, VGroup
    from components.icons import load_icon
    from components.three_d import block_3d
    from components.tokens import ui_color
    from pipeline.common import CORAL

    teal_c, gold_c, coral_c = ui_color(TEAL, C.BG), ui_color(GOLD, C.BG), ui_color(CORAL, C.BG)

    body = RoundedRectangle(corner_radius=0.26, width=2.26, height=4.28, fill_color="#181C2E", fill_opacity=0.98, stroke_color="#6777A8", stroke_width=2.8)
    receipt_slot = RoundedRectangle(corner_radius=0.03, width=1.40, height=0.075, fill_color="#090B14", fill_opacity=0.98, stroke_color="#48537A", stroke_width=1.0).align_to(body, UP).next_to(body.get_top(), DOWN, buff=0.16)
    pos_screen = RoundedRectangle(corner_radius=0.12, width=1.92, height=1.20, fill_color="#0D1F33", fill_opacity=0.98, stroke_color=teal_c, stroke_width=2.0)
    scr_in = VGroup(shot_bignum("0", size=54, color=C.GOLD_LIGHT), load_icon("cash-stack", pack="bootstrap", color=teal_c, height=0.34)).arrange(DOWN, buff=0.08).align_to(pos_screen, ORIGIN)
    screen_grp = VGroup(pos_screen, scr_in).next_to(receipt_slot, DOWN, buff=0.20).match_x(body)

    num_keys = [RoundedRectangle(corner_radius=0.05, width=0.52, height=0.29, fill_color="#262C47", fill_opacity=0.95, stroke_color="#48537A", stroke_width=1.1) for _ in range(9)]
    action_keys = [RoundedRectangle(corner_radius=0.05, width=0.52, height=0.29, fill_color=c, fill_opacity=0.90, stroke_width=0) for c in (coral_c, gold_c, teal_c)]
    keys = VGroup(*num_keys, *action_keys).arrange_in_grid(rows=4, cols=3, buff=0.14).next_to(screen_grp, DOWN, buff=0.32).match_x(body)
    card_slot = RoundedRectangle(corner_radius=0.03, width=1.34, height=0.07, fill_color="#090B14", fill_opacity=0.98, stroke_color=teal_c, stroke_width=1.0, stroke_opacity=0.65).align_to(body, DOWN).next_to(body.get_bottom(), UP, buff=0.18).match_x(body)
    terminal = VGroup(body, receipt_slot, screen_grp, keys, card_slot)

    card_bg = RoundedRectangle(corner_radius=0.15, width=2.54, height=1.60, fill_color="#1D1642", fill_opacity=0.96, stroke_color=gold_c, stroke_width=2.4)
    chip = block_3d(width=0.40, height=0.30, depth=0.06, color=gold_c, fill_opacity=0.92, tilt_deg=None)
    card_ic = load_icon("wifi", pack="bootstrap", color=teal_c, height=0.34).rotate(-PI / 2)
    card_top = rtl_row(chip, card_ic, buff=1.24)
    card_bars = VGroup(
        RoundedRectangle(corner_radius=0.03, width=1.94, height=0.09, fill_color=C.CREAM, fill_opacity=0.72, stroke_width=0),
        RoundedRectangle(corner_radius=0.03, width=1.22, height=0.085, fill_color=teal_c, fill_opacity=0.75, stroke_width=0),
    ).arrange(DOWN, buff=0.09, aligned_edge=RIGHT)
    card = VGroup(card_bg, VGroup(card_top, card_bars).arrange(DOWN, buff=0.30).align_to(card_bg, ORIGIN))

    waves = VGroup(
        Arc(radius=0.26, start_angle=-PI / 3, angle=2 * PI / 3, color=teal_c, stroke_width=3.2),
        Arc(radius=0.44, start_angle=-PI / 3, angle=2 * PI / 3, color=gold_c, stroke_width=2.6),
        Arc(radius=0.62, start_angle=-PI / 3, angle=2 * PI / 3, color=teal_c, stroke_width=2.0),
    )
    m_track = RoundedRectangle(corner_radius=0.06, width=2.54, height=0.16, fill_color="#2A1426", fill_opacity=0.95, stroke_color=coral_c, stroke_width=1.4)
    m_zero_mark = Rectangle(width=0.05, height=0.26, fill_color=gold_c, fill_opacity=1.0, stroke_width=0).align_to(m_track, RIGHT).match_y(m_track)
    meter = VGroup(shot_bignum("0%", size=42, color=C.CREAM), VGroup(m_track, m_zero_mark)).arrange(DOWN, buff=0.14)

    left_side = VGroup(card, meter).arrange(DOWN, buff=0.44)
    waves.next_to(card, RIGHT, buff=0.14)
    card_unit = VGroup(left_side, waves)

    full = VGroup(terminal, card_unit)
    full.terminal, full.card_unit, full.card, full.waves, full.meter, full.m_fill = terminal, card_unit, card, waves, meter, m_zero_mark
    return full


# ---------------------------------------------------------------------------
# Chapter 03 (Cloud) Episode-Scoped Visual Builders
# ---------------------------------------------------------------------------

def ch03_server_rack_blade(width: float, accent: str):
    """Single 19-inch rack-mount server blade (natural ~9.2:1 1.5U/2U proportions)."""
    from manim import ORIGIN, RIGHT, Dot, Rectangle, RoundedRectangle, VGroup
    from components.tokens import ui_color

    col = ui_color(accent, C.BG)
    gold_c = ui_color(GOLD, C.BG)
    blade_h = 0.48
    chassis = RoundedRectangle(
        corner_radius=0.05, width=width, height=blade_h,
        fill_color="#141C38", fill_opacity=0.92, stroke_color=col, stroke_width=1.8,
    )
    ear_l = Rectangle(width=0.08, height=blade_h * 0.66, fill_color=col, fill_opacity=0.45, stroke_width=0)
    ear_r = Rectangle(width=0.08, height=blade_h * 0.66, fill_color=col, fill_opacity=0.45, stroke_width=0)
    bays = VGroup(
        *[
            RoundedRectangle(
                corner_radius=0.02, width=0.38, height=0.14,
                fill_color=C.CREAM, fill_opacity=0.38, stroke_color=col, stroke_width=0.8, stroke_opacity=0.45,
            )
            for _ in range(4)
        ]
    ).arrange(RIGHT, buff=0.10)
    leds = VGroup(
        Dot(radius=0.052, color=col, fill_opacity=0.98),
        Dot(radius=0.052, color=gold_c, fill_opacity=0.95),
        Dot(radius=0.038, color=C.CREAM, fill_opacity=0.65),
    ).arrange(RIGHT, buff=0.10)

    mid_gap = max(0.18, width - ear_l.width - ear_r.width - bays.width - leds.width - 0.56)
    center_strip = VGroup(bays, leds).arrange(RIGHT, buff=mid_gap)
    inner = VGroup(ear_l, center_strip, ear_r).arrange(RIGHT, buff=min(0.20, width * 0.06))
    max_inner_w = max(0.40, width - 0.16)
    if inner.width > max_inner_w:
        inner.scale_to_fit_width(max_inner_w)
    inner.next_to(chassis, ORIGIN, buff=0)

    blade = VGroup(chassis, inner)
    blade.leds = leds
    return blade


def ch03_build_server_rack_column(
    title: str, subtitle: str, accent: str, *, title_color: str = "#7CF5E2", width: float = 5.05
):
    """RIGHT (Primary): Commanding 2023 National Data Center multi-blade 19-inch server rack."""
    from manim import BOLD, DOWN, LEFT, NORMAL, RIGHT, VGroup
    from components.icons import load_icon
    from components.layout import ar_single_label, divider, scaled_ar_label
    from components.tokens import ui_color

    col = ui_color(accent, C.BG)
    hdr_txt = ar_single_label(title, max_width=width - 0.85, color=title_color, size=56, alignment="RIGHT", weight=BOLD)
    hdr_ic = load_icon("hdd-rack-fill", pack="bootstrap", color=col, height=0.58)
    top_row = rtl_row(hdr_ic, hdr_txt, buff=0.22)
    rule = divider(color=col, width=width, stroke_width=2.8, opacity=0.84)

    blade_w = width - 0.24
    blades = VGroup(*[ch03_server_rack_blade(blade_w, accent) for _ in range(3)]).arrange(DOWN, buff=0.16)
    rail_h = blades.height + 0.14
    rail_l = divider(color=col, height=rail_h, orientation="v", stroke_width=2.4, opacity=0.50).next_to(blades, LEFT, buff=0.06)
    rail_r = divider(color=col, height=rail_h, orientation="v", stroke_width=2.4, opacity=0.50).next_to(blades, RIGHT, buff=0.06)
    rack_unit = VGroup(rail_l, blades, rail_r)

    sub_lbl = scaled_ar_label(subtitle, max_width=width, color=C.CREAM, size=26, alignment="CENTER", weight=NORMAL)
    rack = VGroup(top_row, rule, rack_unit, sub_lbl).arrange(DOWN, buff=0.22)
    rack.blades = blades
    rack.leds = VGroup(*[b.leds for b in blades])
    return rack


def ch03_build_mou_column(
    title: str, subtitle: str, accent: str, *, title_color: str = C.GOLD_LIGHT, width: float = 4.75
):
    """LEFT (Secondary): Compact 2026 non-binding MOU portrait A4 sheet (1:1.414)."""
    from manim import BOLD, DOWN, LEFT, NORMAL, ORIGIN, RIGHT, DashedLine, Polygon, Rectangle, RoundedRectangle, VGroup
    from components.icons import load_icon
    from components.layout import ar_single_label, divider, scaled_ar_label
    from components.tokens import ui_color

    col = ui_color(accent, C.BG)
    doc_ttl = ar_single_label(title, max_width=width - 0.65, color=title_color, size=40, alignment="RIGHT", weight=BOLD)
    doc_ic = load_icon("file-earmark-text-fill", pack="bootstrap", color=col, height=0.44)
    top_row = rtl_row(doc_ic, doc_ttl, buff=0.18)
    rule = divider(color=col, width=width, stroke_width=2.0, opacity=0.62)

    doc_w, doc_h, fold = 1.34, 1.88, 0.30
    hw, hh = doc_w / 2.0, doc_h / 2.0
    sheet = Polygon(
        [-hw, hh, 0], [hw - fold, hh, 0], [hw, hh - fold, 0], [hw, -hh, 0], [-hw, -hh, 0],
        fill_color="#1A1730", fill_opacity=0.48, stroke_color=col, stroke_width=2.2, stroke_opacity=0.88,
    )
    dog_ear = Polygon(
        [hw - fold, hh, 0], [hw - fold, hh - fold, 0], [hw, hh - fold, 0],
        fill_color=col, fill_opacity=0.30, stroke_color=col, stroke_width=1.6, stroke_opacity=0.85,
    )
    lines = VGroup(
        RoundedRectangle(corner_radius=0.025, width=0.72, height=0.065, fill_color=col, fill_opacity=0.75, stroke_width=0),
        RoundedRectangle(corner_radius=0.025, width=0.92, height=0.055, fill_color=C.CREAM, fill_opacity=0.55, stroke_width=0),
        RoundedRectangle(corner_radius=0.025, width=0.82, height=0.055, fill_color=C.CREAM, fill_opacity=0.45, stroke_width=0),
        RoundedRectangle(corner_radius=0.025, width=0.68, height=0.055, fill_color=C.CREAM, fill_opacity=0.40, stroke_width=0),
    ).arrange(DOWN, buff=0.14, aligned_edge=RIGHT)

    sig_line = DashedLine(ORIGIN, LEFT * 0.64, color=col, stroke_width=2.0, dash_length=0.09)
    sig_accent = RoundedRectangle(corner_radius=0.03, width=0.22, height=0.075, fill_color=col, fill_opacity=0.88, stroke_width=0)
    sig_bar = rtl_row(sig_accent, sig_line, buff=0.08)
    top_pad = Rectangle(width=0.10, height=0.18, fill_opacity=0, stroke_opacity=0)
    doc_body = VGroup(top_pad, lines, sig_bar).arrange(DOWN, buff=0.22, aligned_edge=RIGHT)
    mou_sheet = VGroup(sheet, dog_ear, doc_body)

    sub_lbl = scaled_ar_label(subtitle, max_width=width, color=C.CREAM, size=26, alignment="CENTER", weight=NORMAL)
    doc = VGroup(top_row, rule, mou_sheet, sub_lbl).arrange(DOWN, buff=0.20)
    doc.seal = sig_bar
    return doc


def ch03_build_s18_iraq_map_stage(indigo_fill: str = "#3730A3"):
    """Uncropped accessible indigo Iraq map + 3 city hub beacons + incoming streams for S18."""
    from manim import BOLD, DOWN, LEFT, RIGHT, UP, Arrow, Circle, Dot, VGroup
    from components.layout import ar_single_label
    from components.tokens import ui_color

    gold_c = ui_color(C.GOLD_LIGHT, C.BG)
    sky_c = ui_color(C.SKY_LIGHT, C.BG)
    violet_c = ui_color(C.VIOLET, C.BG)

    iraq = iraq_map_mob(height=3.65, fill=indigo_fill, stroke=gold_c)
    iraq.set_fill(indigo_fill, opacity=0.92)
    iraq.set_stroke(gold_c, width=5.5, opacity=0.98)
    iraq_glow = iraq.copy().set_fill(opacity=0).set_stroke(violet_c, width=12, opacity=0.28)
    iraq_group = VGroup(iraq_glow, iraq)

    def _pt(u: float, v: float):
        return RIGHT * (iraq.get_left()[0] + u * iraq.width) + UP * (iraq.get_bottom()[1] + v * iraq.height)

    baghdad_pt, erbil_pt, basra_pt = _pt(0.56, 0.50), _pt(0.54, 0.865), _pt(0.83, 0.19)
    hub_core = Circle(radius=0.14, arc_center=baghdad_pt, color=C.CREAM, fill_color=gold_c, fill_opacity=1.0, stroke_width=2.4)
    hub_ring = Circle(radius=0.32, arc_center=baghdad_pt, color=gold_c, fill_color=gold_c, fill_opacity=0.22, stroke_width=2.6)
    baghdad_node = VGroup(hub_ring, hub_core)
    erbil_node = VGroup(
        Circle(radius=0.18, arc_center=erbil_pt, color=sky_c, fill_color=sky_c, fill_opacity=0.18, stroke_width=2.0),
        Dot(point=erbil_pt, radius=0.095, color=gold_c, fill_opacity=1.0),
    )
    basra_node = VGroup(
        Circle(radius=0.18, arc_center=basra_pt, color=sky_c, fill_color=sky_c, fill_opacity=0.18, stroke_width=2.0),
        Dot(point=basra_pt, radius=0.095, color=gold_c, fill_opacity=1.0),
    )
    server_nodes = VGroup(baghdad_node, erbil_node, basra_node)

    s_top_l = Arrow(iraq.get_top() + LEFT * 1.55 + UP * 0.14, erbil_node.get_center(), color=gold_c, buff=0.20, stroke_width=2.4, max_tip_length_to_length_ratio=0.22)
    s_mid_l = Arrow(iraq.get_left() + LEFT * 0.36, baghdad_node.get_center(), color=gold_c, buff=0.34, stroke_width=2.4, max_tip_length_to_length_ratio=0.18)
    s_bot_l = Arrow(iraq.get_bottom() + LEFT * 0.45 + UP * 0.12, basra_node.get_center(), color=gold_c, buff=0.22, stroke_width=2.4, max_tip_length_to_length_ratio=0.20)
    streams = VGroup(s_top_l, s_mid_l, s_bot_l)

    map_stage = VGroup(iraq_group, streams, server_nodes)
    inside = ar_single_label("داخل العراق", max_width=5.20, color=C.GOLD_LIGHT, size=56, alignment="CENTER", weight=BOLD)
    map_col = VGroup(map_stage, inside).arrange(DOWN, buff=0.18)
    map_col.iraq_group = iraq_group
    map_col.streams = streams
    map_col.server_nodes = server_nodes
    map_col.hub_ring = hub_ring
    map_col.inside = inside
    map_col.map_stage = map_stage
    return map_col


# ---------------------------------------------------------------------------
# Chapter 04 (Money) Episode-Scoped Visual Builders
# ---------------------------------------------------------------------------

def ch04_build_s21_commerce_visual(ecommerce_sales_billions: float):
    """Concrete 3D e-commerce trade growth towers (4.0 -> 5.5 -> 5.6B) on RIGHT
    + proportional RTL bars on LEFT + boxless methodology warning strip."""
    from manim import DOWN, RIGHT, UP, Arrow, VGroup
    from components.cards import boxless_callout
    from components.three_d import plinth_3d, tower_3d
    from components.tokens import ui_color
    from pipeline.common import SKY

    sky_c, teal_c, gold_c = ui_color(SKY, C.BG), ui_color(TEAL, C.BG), ui_color(GOLD, C.BG)

    t1 = tower_3d(height=1.72, width=0.68, depth=0.38, color=sky_c, fill_opacity=0.92, tilt_deg=None)
    t2 = tower_3d(height=2.36, width=0.68, depth=0.38, color=teal_c, fill_opacity=0.94, tilt_deg=None)
    t3 = tower_3d(height=2.48, width=0.68, depth=0.38, color=gold_c, fill_opacity=0.96, tilt_deg=None)
    towers = VGroup(t1, t2, t3).arrange(RIGHT, buff=0.34, aligned_edge=DOWN)
    base_plinth = plinth_3d(width=3.20, color=gold_c, height=0.14, depth=0.44, fill_opacity=0.82, tilt_deg=None)
    base_plinth.next_to(towers, DOWN, buff=0.04)

    n1 = shot_bignum("4.0", size=38, color=C.SKY_LIGHT).scale(0.80).next_to(t1, UP, buff=0.10)
    n2 = shot_bignum("5.5", size=38, color=C.TEAL_LIGHT).scale(0.80).next_to(t2, UP, buff=0.10)
    n3 = shot_bignum(f"{ecommerce_sales_billions:.1f}", size=38, color=C.GOLD_LIGHT).scale(0.85).next_to(t3, UP, buff=0.10)
    trend = Arrow(
        n1.get_top() + UP * 0.36, n3.get_top() + UP * 0.40,
        color=gold_c, buff=0.04, stroke_width=2.8, max_tip_length_to_length_ratio=0.14,
    )
    tower_stage = VGroup(base_plinth, towers, n1, n2, n3, trend)
    tower_stage.towers = towers
    tower_stage.trend = trend
    tower_stage.base_plinth = base_plinth

    chart = bar_chart_rtl(
        [
            ("تشرين الأول 2026", 4.0, "4.0 مليار", SKY),
            ("4 تشرين الثاني 2026", 5.5, "5.5 مليار", TEAL),
            ("23 تشرين الثاني 2026", ecommerce_sales_billions, f"{ecommerce_sales_billions:.1f} مليار", GOLD),
        ],
        max_value=6.0,
        width=7.10,
        bar_height=0.12,
        depth=0.08,
        row_buff=0.34,
        label_size=26,
        value_size=40,
        value_weight="BOLD",
    )
    for _row in chart.rows:
        if getattr(_row, "value_mob", None) is not None:
            _row.value_mob.set_color(C.CREAM)

    warn_strip = boxless_callout(
        "ثلاثة تقديرات متصاعدة بلا منهجية منشورة",
        GOLD,
        icon_name="exclamation-triangle-fill",
        max_width=10.4,
        size=26,
        text_col=C.CREAM,
        underline=False,
        secondary=True,
    )
    return tower_stage, chart, warn_strip


def ch04_build_s21b_currency_pipeline(
    ecommerce_sales_billions: float, cbi_rate_ar: str, dinar_conv_usd_ar: str, *, icon_height: float = 0.92
):
    """Concrete FX settlement instrument & valid LTR math equation: 5.6B IQD ÷ 1,510 = 3.7M USD."""
    from manim import DOWN, RIGHT, UP, Arrow, Circle, Dot, Polygon, Rectangle, RoundedRectangle, VGroup
    from components.cards import boxless_callout
    from components.three_d import plinth_3d
    from components.tokens import text_color, ui_color
    from pipeline.common import CORAL

    coral_c, teal_c, gold_c = ui_color(CORAL, C.BG), ui_color(TEAL, C.BG), ui_color(GOLD, C.BG)

    def _iqd_stack():
        b3 = RoundedRectangle(corner_radius=0.06, width=1.48, height=0.78, fill_color="#2A1228", fill_opacity=0.88, stroke_color=coral_c, stroke_width=1.4, stroke_opacity=0.55).shift(RIGHT * 0.10 + DOWN * 0.08)
        b2 = RoundedRectangle(corner_radius=0.06, width=1.48, height=0.78, fill_color="#351632", fill_opacity=0.92, stroke_color=coral_c, stroke_width=1.6, stroke_opacity=0.75).shift(RIGHT * 0.05 + DOWN * 0.04)
        b1 = RoundedRectangle(corner_radius=0.06, width=1.48, height=0.78, fill_color=C.SURFACE_DEEP, fill_opacity=0.97, stroke_color="#FFD6DE", stroke_width=2.2)
        band = Rectangle(width=0.22, height=0.76, fill_color=coral_c, fill_opacity=0.78, stroke_width=0)
        med = Circle(radius=0.16, stroke_color="#FFD6DE", stroke_width=2.0, fill_color="#351632", fill_opacity=0.95)
        grp = VGroup(b3, b2, b1, band, med, Dot(radius=0.055, color="#FFD6DE"))
        _mark_decorative_tree(grp)
        return grp

    def _cbi_facade():
        roof = Polygon([-0.80, 0.24, 0.0], [0.0, 0.56, 0.0], [0.80, 0.24, 0.0], fill_color="#12313F", fill_opacity=0.95, stroke_color=C.TEAL_LIGHT, stroke_width=2.0)
        ent = RoundedRectangle(corner_radius=0.02, width=1.52, height=0.10, fill_color=teal_c, fill_opacity=0.90, stroke_width=0).shift(UP * 0.18)
        cols = VGroup(*[RoundedRectangle(corner_radius=0.02, width=0.15, height=0.44, fill_color=C.SURFACE_DEEP, fill_opacity=0.96, stroke_color=C.TEAL_LIGHT, stroke_width=1.6).shift(RIGHT * x + DOWN * 0.09) for x in (-0.48, -0.16, 0.16, 0.48)])
        base = RoundedRectangle(corner_radius=0.02, width=1.60, height=0.12, fill_color=C.TEAL_LIGHT, fill_opacity=0.88, stroke_width=0).shift(DOWN * 0.36)
        grp = VGroup(roof, ent, cols, base)
        _mark_decorative_tree(grp)
        return grp

    def _usd_ingot():
        outer = RoundedRectangle(corner_radius=0.12, width=1.48, height=0.84, fill_color="#2D220A", fill_opacity=0.96, stroke_color=C.GOLD_LIGHT, stroke_width=2.4)
        inner = RoundedRectangle(corner_radius=0.08, width=1.26, height=0.64, fill_color="#3E2E0D", fill_opacity=0.90, stroke_color=gold_c, stroke_width=1.5)
        grp = VGroup(outer, inner, shot_bignum("$", size=42, color=C.GOLD_LIGHT))
        _mark_decorative_tree(grp)
        return grp

    def _col(visual_mob, hero_str: str, unit_str: str, *, accent: str, num_color: str):
        col = ui_color(accent, C.BG)
        ico = visual_mob.scale_to_fit_height(icon_height)
        hero = shot_bignum(hero_str, size=66, color=num_color)
        unit = ar_title(unit_str, size=26, color=text_color(C.TEXT_SOFT, C.BG), max_width=3.30, alignment="CENTER", max_lines=1, strict_single_line=True, weight="NORMAL")
        plinth_w = max(2.45, min(3.15, max(float(hero.width), float(unit.width)) * 0.96))
        plinth = plinth_3d(width=plinth_w, color=col, height=0.08, depth=0.14, fill_opacity=0.88, tilt_deg=None)
        grp = VGroup(ico, hero, unit, plinth).arrange(DOWN, buff=0.22)
        grp.ico, grp.hero, grp.unit, grp.plinth = ico, hero, unit, plinth
        return grp

    c_iqd = _col(_iqd_stack(), f"{ecommerce_sales_billions:.1f}", "مليار دينار", accent=CORAL, num_color="#FFD6DE")
    op_div = shot_bignum("÷", size=52, color=C.CREAM)
    c_rate = _col(_cbi_facade(), cbi_rate_ar, "سعر المركزي 2026", accent=TEAL, num_color=C.TEAL_LIGHT)
    op_eq = shot_bignum("=", size=52, color=C.CREAM)
    c_usd = _col(_usd_ingot(), dinar_conv_usd_ar, "مليون دولار", accent=GOLD, num_color=C.GOLD_LIGHT)

    pipe = VGroup(c_iqd, op_div, c_rate, op_eq, c_usd).arrange(RIGHT, buff=0.52)
    ico_y, hero_y, unit_top_y = float(c_rate.ico.get_center()[1]), float(c_rate.hero.get_center()[1]), float(c_rate.unit.get_top()[1])
    plinth_y = min(float(c.plinth.get_center()[1]) for c in (c_iqd, c_rate, c_usd))
    for c in (c_iqd, c_rate, c_usd):
        c.ico.shift(UP * (ico_y - float(c.ico.get_center()[1])))
        c.hero.shift(UP * (hero_y - float(c.hero.get_center()[1])))
        c.unit.shift(UP * (unit_top_y - float(c.unit.get_top()[1])))
        c.plinth.shift(UP * (plinth_y - float(c.plinth.get_center()[1])))
    op_div.shift(UP * (hero_y - float(op_div.get_center()[1])))
    op_eq.shift(UP * (hero_y - float(op_eq.get_center()[1])))

    flow_rail = Arrow(
        [float(c_iqd.get_left()[0]), 0.0, 0.0],
        [float(c_usd.get_right()[0]), 0.0, 0.0],
        buff=0.0, color=gold_c, stroke_width=2.0, stroke_opacity=0.68, max_tip_length_to_length_ratio=0.032,
    ).next_to(pipe, DOWN, buff=0.30)

    verdict = boxless_callout(
        "ثبّتوا العملة قبل حساب الإيرادات", GOLD,
        icon_name="exclamation-triangle-fill", max_width=10.4, size=26,
        text_col=C.CREAM, underline=False, secondary=True,
    )
    return pipe, flow_rail, verdict, c_iqd, op_div, c_rate, op_eq, c_usd


def ch04_build_s22_offshore_rack(sky_c: str, gold_c: str):
    """3D Offshore Server Rack built with `block_3d` + `plinth_3d` (zero raw Prism)."""
    from manim import DOWN, LEFT, ORIGIN, RIGHT, Dot, RoundedRectangle, VGroup
    from components.three_d import block_3d, plinth_3d
    from components.tokens import ui_color

    blades = VGroup()
    for idx in range(3):
        blade_body = block_3d(width=3.85, height=0.50, depth=0.22, color="#11223A", fill_opacity=0.96, tilt_deg=None)
        blade_rim = RoundedRectangle(
            corner_radius=0.08, width=3.85, height=0.50, fill_opacity=0.0, stroke_color=sky_c, stroke_width=1.6,
        ).align_to(blade_body, ORIGIN)
        leds = VGroup(
            Dot(radius=0.055, color=sky_c),
            Dot(radius=0.055, color=gold_c if idx == 0 else sky_c),
            Dot(radius=0.055, color=ui_color(TEAL, C.BG)),
        ).arrange(RIGHT, buff=0.14).align_to(blade_rim, RIGHT).next_to(blade_rim.get_right(), LEFT, buff=0.22)
        vent = RoundedRectangle(
            corner_radius=0.03, width=1.65, height=0.10, fill_color=sky_c, fill_opacity=0.45, stroke_width=0,
        ).align_to(blade_rim, LEFT).next_to(blade_rim.get_left(), RIGHT, buff=0.24)
        blades.add(VGroup(blade_body, blade_rim, leds, vent))
    blades.arrange(DOWN, buff=0.15)
    rack_plinth = plinth_3d(width=4.05, color=sky_c, height=0.09, depth=0.18, fill_opacity=0.78, tilt_deg=None)
    rack_plinth.next_to(blades, DOWN, buff=0.06)
    return blades, rack_plinth


def ch04_build_s25_settlement_chain():
    """3-stage financial settlement chain for S25WhoPays (uses `bank_card_3d` + `plinth_3d`, zero raw Prism)."""
    from manim import DOWN, LEFT, ORIGIN, RIGHT, UP, Arrow, VGroup
    from components.cards import boxless_callout
    from components.icons import load_icon
    from components.layout import divider
    from components.three_d import bank_card_3d, plinth_3d
    from components.tokens import text_color, ui_color
    from pipeline.common import CORAL

    gold_c, coral_c, teal_c = ui_color(GOLD, C.BG), ui_color(CORAL, C.BG), ui_color(TEAL, C.BG)

    card_3d = bank_card_3d(width=2.16, card_color="#23124A", accent=GOLD, chip_color="#FFD166", stripe_color=CORAL, tilt_deg=(14, -18))
    s1_num = shot_bignum("1", size=54, color=C.GOLD_LIGHT)
    s1_lbl = ar_title("رسم على الطلب", size=26, color=text_color(C.TEXT_SOFT, C.BG), max_width=2.95, alignment="CENTER", max_lines=1, strict_single_line=True, weight="NORMAL")
    s1_plinth = plinth_3d(width=2.45, color=gold_c, height=0.08, depth=0.14, fill_opacity=0.88, tilt_deg=None)
    s1 = VGroup(card_3d, s1_num, s1_lbl, s1_plinth).arrange(DOWN, buff=0.18)

    arr1 = Arrow(ORIGIN, LEFT * 0.96, buff=0.04, color=gold_c, stroke_width=2.6, max_tip_length_to_length_ratio=0.30)

    s2_ico = load_icon("truck", pack="bootstrap", color=coral_c, height=0.84)
    s2_num = shot_bignum("2", size=54, color="#FFD6DE")
    s2_lbl = ar_title("شحن وتوصيل أغلى", size=26, color=text_color(C.TEXT_SOFT, C.BG), max_width=2.95, alignment="CENTER", max_lines=1, strict_single_line=True, weight="NORMAL")
    s2_plinth = plinth_3d(width=2.45, color=coral_c, height=0.08, depth=0.14, fill_opacity=0.88, tilt_deg=None)
    s2 = VGroup(s2_ico, s2_num, s2_lbl, s2_plinth).arrange(DOWN, buff=0.22)

    arr2 = Arrow(ORIGIN, LEFT * 0.96, buff=0.04, color=gold_c, stroke_width=2.6, max_tip_length_to_length_ratio=0.30)

    s3_ico = load_icon("wallet2", pack="bootstrap", color=teal_c, height=0.84)
    s3_num = shot_bignum("3", size=54, color=C.TEAL_LIGHT)
    s3_lbl = ar_title("جيب المواطن", size=26, color=text_color(C.TEXT_SOFT, C.BG), max_width=2.95, alignment="CENTER", max_lines=1, strict_single_line=True, weight="NORMAL")
    s3_plinth = plinth_3d(width=2.45, color=teal_c, height=0.08, depth=0.14, fill_opacity=0.88, tilt_deg=None)
    s3 = VGroup(s3_ico, s3_num, s3_lbl, s3_plinth).arrange(DOWN, buff=0.22)

    chain = rtl_row(s1, arr1, s2, arr2, s3, buff=0.32)
    vis_y, num_y, lbl_top_y = float(card_3d.get_center()[1]), float(s1_num.get_center()[1]), float(s1_lbl.get_top()[1])
    plinth_y = min(float(s1_plinth.get_center()[1]), float(s2_plinth.get_center()[1]), float(s3_plinth.get_center()[1]))
    for vis_m, num_m, lbl_m, pl_m in ((card_3d, s1_num, s1_lbl, s1_plinth), (s2_ico, s2_num, s2_lbl, s2_plinth), (s3_ico, s3_num, s3_lbl, s3_plinth)):
        vis_m.shift(UP * (vis_y - float(vis_m.get_center()[1])))
        num_m.shift(UP * (num_y - float(num_m.get_center()[1])))
        lbl_m.shift(UP * (lbl_top_y - float(lbl_m.get_top()[1])))
        pl_m.shift(UP * (plinth_y - float(pl_m.get_center()[1])))
    arr1.shift(UP * (num_y - float(arr1.get_center()[1])))
    arr2.shift(UP * (num_y - float(arr2.get_center()[1])))

    rule = divider(color=coral_c, width=11.00, stroke_width=1.6, opacity=0.45)
    callout = boxless_callout(
        "بلا ضمان يمنع انتقال الكلفة للمواطن", CORAL,
        icon_name="exclamation-triangle-fill", max_width=10.4, size=26,
        text_col=C.CREAM, underline=False, secondary=True,
    )
    note_strip = rtl_stack(rule, callout, buff=0.22, aligned_edge=RIGHT)
    return chain, note_strip, card_3d, s1, arr1, s2, arr2, s3, s1_plinth, s2_plinth, s3_plinth, s3_ico


def ch04_build_s28_sales_vs_profit_visual(ecommerce_sales_ar: str, corp_tax_rate_pct: int):
    """Concrete 3D Gross-Sales Tower (100%) vs Net-Profit Slice Pedestal (10%-20%) for S28SalesNotProfit."""
    from manim import BOLD, DOWN, LEFT, NORMAL, ORIGIN, RIGHT, UP, Arrow, RoundedRectangle, VGroup
    from components.arabic import ar_numeric_expr
    from components.badges import pct_num
    from components.layout import ar_single_label, divider, scaled_ar_label
    from components.three_d import block_3d, plinth_3d, tower_3d
    from components.tokens import ui_color

    gold_c, teal_c = ui_color(GOLD, C.BG), ui_color(TEAL, C.BG)
    col_w = 4.65

    # Concrete 3D visual: 100% Gross Sales block tower vs 20% Net Profit slice on matching plinths
    sales_tower = tower_3d(height=1.78, width=1.45, depth=0.42, color=gold_c, fill_opacity=0.92, tilt_deg=None)
    sales_plinth = plinth_3d(width=1.95, color=gold_c, height=0.10, depth=0.46, fill_opacity=0.80, tilt_deg=None).next_to(sales_tower, DOWN, buff=0.04)
    sales_3d = VGroup(sales_plinth, sales_tower)

    sales_hero = ar_single_label(f"{ecommerce_sales_ar} دولار", max_width=col_w, color=C.GOLD_LIGHT, size=46, alignment="RIGHT", weight=BOLD)
    r_head = scaled_ar_label("حجم المبيعات 100%", max_width=col_w, color=C.CREAM, size=30, alignment="RIGHT", weight=BOLD)
    r_b1 = scaled_ar_label("تداول لا يساوي ربحاً", max_width=col_w, color=C.GOLD_LIGHT, size=26, alignment="RIGHT", weight=NORMAL)
    r_stack = rtl_stack(sales_3d, sales_hero, r_head, r_b1, buff=0.22, aligned_edge=RIGHT)
    r_col = rtl_row(divider(color=gold_c, width=0.055, height=float(r_stack.height), orientation="v", style="bar"), r_stack, buff=0.22, aligned_edge=UP)

    funnel_arr = Arrow(ORIGIN, LEFT * 0.92, buff=0.04, color=teal_c, stroke_width=2.8, max_tip_length_to_length_ratio=0.24)

    profit_ghost = RoundedRectangle(corner_radius=0.06, width=1.45, height=1.78, fill_color="#102032", fill_opacity=0.45, stroke_color=teal_c, stroke_width=1.4, stroke_opacity=0.55)
    profit_slice = block_3d(width=1.45, height=0.38, depth=0.42, color=teal_c, fill_opacity=0.96, tilt_deg=None).align_to(profit_ghost, DOWN).match_x(profit_ghost)
    profit_plinth = plinth_3d(width=1.95, color=teal_c, height=0.10, depth=0.46, fill_opacity=0.80, tilt_deg=None).next_to(profit_ghost, DOWN, buff=0.04)
    profit_3d = VGroup(profit_plinth, profit_ghost, profit_slice)

    tax_hero = rtl_row(
        pct_num(str(corp_tax_rate_pct), size=46, color=C.TEAL_LIGHT, weight=BOLD),
        scaled_ar_label("ضريبة أرباح", max_width=2.85, color=C.CREAM, size=30, alignment="RIGHT", weight=BOLD),
        buff=0.20,
    )
    l_head = scaled_ar_label("الربح الصافي", max_width=col_w, color=C.CREAM, size=30, alignment="RIGHT", weight=BOLD)
    l_b1 = scaled_ar_label(f"هامش من {ar_numeric_expr('10%')} إلى {ar_numeric_expr('20%')}", max_width=col_w, color=C.TEAL_LIGHT, size=26, alignment="RIGHT", weight=NORMAL)
    l_stack = rtl_stack(profit_3d, tax_hero, l_head, l_b1, buff=0.22, aligned_edge=RIGHT)
    l_col = rtl_row(divider(color=teal_c, width=0.055, height=float(l_stack.height), orientation="v", style="bar"), l_stack, buff=0.22, aligned_edge=UP)

    row = rtl_row(r_col, funnel_arr, l_col, buff=0.34, aligned_edge=UP)
    funnel_arr.shift(UP * (float(sales_3d.get_center()[1]) - float(funnel_arr.get_center()[1])))
    return row, r_col, funnel_arr, l_col, sales_3d, profit_slice, profit_3d


def ch04_build_s29_tax_math_visual(corp_tax_rate_pct: int, low_m: int, high_m: int, ceiling_m: int):
    """Concrete 3D Tax Ledger Towers (84M / 168M / 840M) on RIGHT + proportional RTL bars on LEFT
    + boxless formula takeaway strip (zero pill box) for S29TheMath."""
    from manim import DOWN, RIGHT, UP, VGroup
    from components.arabic import ar_numeric_expr
    from components.cards import boxless_callout
    from components.three_d import plinth_3d, tower_3d
    from components.tokens import ui_color
    from pipeline.common import CORAL

    teal_c, gold_c, coral_c = ui_color(TEAL, C.BG), ui_color(GOLD, C.BG), ui_color(CORAL, C.BG)
    tax_pct = ar_numeric_expr(f"{corp_tax_rate_pct}%")

    # Concrete 3D proportional tax blocks: 84M (0.34u), 168M (0.68u), 840M (2.48u)
    t_low = tower_3d(height=0.40, width=0.68, depth=0.38, color=teal_c, fill_opacity=0.95, tilt_deg=None)
    t_high = tower_3d(height=0.76, width=0.68, depth=0.38, color=gold_c, fill_opacity=0.95, tilt_deg=None)
    t_ceil = tower_3d(height=2.48, width=0.68, depth=0.38, color=coral_c, fill_opacity=0.96, tilt_deg=None)
    towers = VGroup(t_low, t_high, t_ceil).arrange(RIGHT, buff=0.34, aligned_edge=DOWN)
    plinth = plinth_3d(width=3.20, color=gold_c, height=0.14, depth=0.44, fill_opacity=0.82, tilt_deg=None).next_to(towers, DOWN, buff=0.04)
    l1 = shot_bignum(str(low_m), size=38, color=C.TEAL_LIGHT).scale(0.76).next_to(t_low, UP, buff=0.10)
    l2 = shot_bignum(str(high_m), size=38, color=C.GOLD_LIGHT).scale(0.76).next_to(t_high, UP, buff=0.10)
    l3 = shot_bignum(str(ceiling_m), size=38, color="#FFD6DE").scale(0.82).next_to(t_ceil, UP, buff=0.10)
    ledger_3d = VGroup(plinth, towers, l1, l2, l3)
    ledger_3d.towers = towers
    ledger_3d.plinth = plinth

    bars = bar_chart_rtl(
        [
            (f"هامش {ar_numeric_expr('10%')} (ضريبة {tax_pct})", low_m, f"{low_m} مليون دولار", TEAL),
            (f"هامش {ar_numeric_expr('20%')} (ضريبة {tax_pct})", high_m, f"{high_m} مليون دولار", GOLD),
            (f"فرض المستحيل ({ar_numeric_expr('100%')} ربح)", ceiling_m, f"{ceiling_m} مليون دولار", CORAL),
        ],
        max_value=float(ceiling_m),
        width=7.10,
        bar_height=0.12,
        depth=0.08,
        row_buff=0.32,
        label_size=26,
        value_size=38,
        value_weight="BOLD",
    )
    for _row in bars.rows:
        if getattr(_row, "value_mob", None) is not None:
            _row.value_mob.set_color(C.CREAM)

    formula_strip = boxless_callout(
        f"ضريبة الأرباح الواقعية: {low_m} إلى {high_m} مليون دولار",
        TEAL,
        icon_name="graph-up-arrow",
        max_width=10.4,
        size=26,
        text_col=C.CREAM,
        underline=False,
        secondary=True,
    )
    return ledger_3d, bars, formula_strip


# ---------------------------------------------------------------------------
# Chapter 05 (Budget) Episode-Scoped Visual Builders
# ---------------------------------------------------------------------------

def ch05_attach_sway(scene, mob, max_angle: float = 0.045, freq: float = 1.4, phase: float = 0.0) -> None:
    """Continuous gentle pendulum/balance sway in animate_mode."""
    import math
    from components.shot_helpers import attach_fg_updater

    if not getattr(scene, "animate_mode", False):
        return
    state = {"t": phase, "prev_a": 0.0}

    def _upd(m, dt):
        state["t"] += dt * freq
        a = max_angle * math.sin(state["t"])
        m.rotate(a - state["prev_a"])
        state["prev_a"] = a

    attach_fg_updater(scene, mob, _upd, kind="sway")


def ch05_build_s35_customs_gap_visual(customs_usd_floor_b: float, savings_m: int, profit_tax_low_m: int):
    """Concrete 3D Customs Port Tower ($1.8B) vs Digital Saving ($150M) & Tax ($84M) plinths
    + proportional RTL bars + boxless 21x chasm metric for S35FarFromSecond."""
    from manim import DOWN, NORMAL, RIGHT, UP, VGroup
    from components.arabic import ar_numeric_expr
    from components.layout import divider, scaled_ar_label, takeaway_strip
    from components.three_d import plinth_3d, tower_3d
    from components.tokens import ui_color
    from pipeline.common import CORAL, SKY

    gold_c, teal_c, sky_c, coral_c = ui_color(GOLD, C.BG), ui_color(TEAL, C.BG), ui_color(SKY, C.BG), ui_color(CORAL, C.BG)
    customs_m = int(customs_usd_floor_b * 1000)

    # Concrete 3D proportional fiscal towers on RIGHT
    t_customs = tower_3d(height=2.55, width=0.82, depth=0.40, color=gold_c, fill_opacity=0.95, tilt_deg=None)
    t_saving = tower_3d(height=0.38, width=0.68, depth=0.38, color=teal_c, fill_opacity=0.94, tilt_deg=None)
    t_tax = tower_3d(height=0.26, width=0.68, depth=0.38, color=sky_c, fill_opacity=0.94, tilt_deg=None)
    towers = VGroup(t_tax, t_saving, t_customs).arrange(RIGHT, buff=0.34, aligned_edge=DOWN)
    plinth = plinth_3d(width=3.15, color=gold_c, height=0.14, depth=0.44, fill_opacity=0.84, tilt_deg=None).next_to(towers, DOWN, buff=0.04)

    n_tax = shot_bignum(f"{profit_tax_low_m}M", size=38, color="#B8E6FF").scale(0.78).next_to(t_tax, UP, buff=0.08)
    n_sav = shot_bignum(f"{savings_m}M", size=38, color=C.TEAL_LIGHT).scale(0.78).next_to(t_saving, UP, buff=0.08)
    n_cus = shot_bignum(f"{customs_usd_floor_b:.1f}B", size=38, color=C.GOLD_LIGHT).scale(0.80).next_to(t_customs, UP, buff=0.08)
    gap_badge = rtl_row(
        shot_bignum("21×", size=38, color=coral_c),
        scaled_ar_label("فجوة الكمارك", max_width=2.10, color=C.CREAM, size=26, alignment="RIGHT", weight=NORMAL),
        buff=0.16,
    ).next_to(plinth, DOWN, buff=0.16)
    tower_stage = VGroup(plinth, towers, n_tax, n_sav, n_cus, gap_badge)
    tower_stage.towers = towers
    tower_stage.t_customs = t_customs
    tower_stage.plinth = plinth
    tower_stage.gap_badge = gap_badge

    chart = bar_chart_rtl(
        [
            ("كمارك 2025 (أكثر من)", customs_m, f"{customs_usd_floor_b:.1f} مليار دولار", C.GOLD_LIGHT),
            ("توفير منقول (ليس إيراداً)", savings_m, f"{savings_m} مليون دولار", C.TEAL_LIGHT),
            (f"ضريبة افتراضية (هامش {ar_numeric_expr('10%')})", profit_tax_low_m, f"{profit_tax_low_m} مليون دولار", "#B8E6FF"),
        ],
        max_value=float(customs_m),
        width=7.35,
        bar_height=0.12,
        depth=0.08,
        row_buff=0.30,
        label_size=26,
        value_size=36,
        value_weight="BOLD",
    )
    note = takeaway_strip("التوفير لا يُجمع مع الضريبة كإيراد جديد", CORAL, width=11.00)
    sep = divider(color=gold_c, height=3.10, orientation="v", stroke_width=2.0, opacity=0.45)
    return tower_stage, sep, chart, note


CH01_IRAQ_GAUGE_LABEL = "العراق"

__all__ = [
    "CH01_IRAQ_GAUGE_LABEL",
    "CH02_PLATES",
    "CH05_PLATES",
    "CH11_PLATES",
    "ChapterPlateEngine",
    "chapter_plate",
    "ch08_plate",
    "iraq_pass_phone",
    "smartphone_mockup",
    "ar",
    "ar_paragraph",
    "ar_title",
    "rtl_row",
    "rtl_stack",
    "centered_stack",
    "rtl_grid",
    "progress_bar_rtl",
    "bar_chart_rtl",
    "gauge_rtl",
    "timeline_nodes_rtl",
    "lock_2d_hud",
    "show_cued",
    "cine_cued_hud",
    "cine_graph_hud",
    "cine_linear_hud",
    "fit_width",
    "cue_word_timestamps",
    "play_pill_rehook",
    "shot_bignum",
    "pct_value",
    "framed_portrait_clean",
    "portrait_pair_uniform",
    "ch01_ministry_emblem",
    "ch01_decree_vs_law_diagram",
    "ch01_cost_vs_service_visual",
    "ch01_revenue_transition_chart",
    "ch01_s06_institutional_bridge",
    "ch01_institutional_charter_3d",
    "ch01_build_four_goals_colonnade",
    "ch02_build_ur_portal_phone",
    "ch02_build_s12_total_1048",
    "ch02_build_merge_vs_silo_diagram",
    "ch02_build_pos_terminal_visual",
    "ch03_server_rack_blade",
    "ch03_build_server_rack_column",
    "ch03_build_mou_column",
    "ch03_build_s18_iraq_map_stage",
    "ch04_build_s21_commerce_visual",
    "ch04_build_s21b_currency_pipeline",
    "ch04_build_s22_offshore_rack",
    "ch04_build_s25_settlement_chain",
    "ch04_build_s28_sales_vs_profit_visual",
    "ch04_build_s29_tax_math_visual",
    "ch05_attach_sway",
    "ch05_build_s35_customs_gap_visual",
]
