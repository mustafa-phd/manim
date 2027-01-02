"""Parameterized true-3D RTL data-visualization components (progress bars,
multi-row bar charts, timelines, radial gauges, and KPI rows) with WCAG 2.2 AA
contrast compliance.

Every chart grows/reads right-to-left (0 on the right, 100 on the left) or
clockwise from 12 o'clock, built on native Manim 3D primitives and
`components/three_d.py` helpers without Tex/LTR BarChart defects.
All colors are sourced from `components.tokens.C` and validated via
`ensure_contrast` (>= 4.5:1 for text, >= 3.0:1 for non-text UI graphics).
"""
from __future__ import annotations

from dataclasses import dataclass
import math

import numpy as np
from manim import (
    DOWN,
    LEFT,
    ORIGIN,
    OUT,
    RIGHT,
    UP,
    AnnularSector,
    Arrow,
    Circle,
    Group,
    Line,
    Line3D,
    Polygon,
    Rectangle,
    RoundedRectangle,
    Sphere,
    UpdateFromAlphaFunc,
    ValueTracker,
    VGroup,
    VMobject,
)

from components.arabic import ar as _ar_core, ar_numeric_markup
from components.badges import dark_ui_opacity, big, bignum, fit_arabic_text, pct_num
from components.layout import (
    SAFE_CONTENT_WIDTH,
    LayoutOverflowError,
    align_rtl_columns,
    divider,
    fit as _fit_mob,
)
from components.three_d import (
    apply_level_tilt,
    faceted_prism,
    shade_hex_tone,
    block_3d,
    cylinder_3d,
    plinth_3d,
    radial_gauge_3d,
    tower_3d,
)
from components.tokens import (
    C,
    EASE,
    MIN_FONT_SIZE,
    SIZE,
    enforce_typography_hierarchy,
    ensure_contrast,
    fit_box_with_font_tracking,
    scale_with_font_tracking,
    tag_ui_contrast,
    text_color as _text_color,
    ui_color as _ui_color,
)

_DEFAULT_SERIES_PALETTE = (C.GOLD, C.ACCENT, C.TEAL, C.CORAL, C.VIOLET)


def _has_percent(value_text) -> bool:
    s = str(value_text)
    return "%" in s or "٪" in s


def _resolve_bar_scale_max(
    values,
    *,
    max_value: float | None = None,
    is_percent: bool = False,
    show_scale_axis: bool = False,
) -> float:
    """Resolve truthful bar-chart ceiling.

    When `is_percent=True` and no explicit scale axis is drawn (`show_scale_axis=False`),
    enforces `scale_max >= 100.0` so small percentages (e.g. 7%) are never visually
    exaggerated against an unlabeled truncated ceiling (e.g. 25%).
    """
    max_data = max((float(v) for v in values), default=0.0)
    if is_percent and not show_scale_axis:
        ceiling = 100.0
        if max_value is not None:
            ceiling = max(ceiling, float(max_value))
        return max(ceiling, max_data, 100.0)
    if max_value is not None:
        return max(float(max_value), 1e-6)
    if is_percent:
        return max(100.0, max_data)
    return max(max_data, 1.0)


def _format_axis_value(val: float, is_percent: bool) -> str:
    """Format a bar/axis numeric value without rounding non-integer decimals like 3.5% to 4%."""
    rounded = round(float(val), 4)
    num_str = str(int(rounded)) if float(rounded).is_integer() else f"{rounded:g}"
    return f"{num_str}%" if is_percent else num_str


def _parse_timeline_items(items, *, default_accent=None):
    """Normalize timeline item specs (dict, tuple/list, or str) into `(tag, label, color)` tuples."""
    parsed = []
    for i, item in enumerate(items):
        fallback_col = (
            default_accent if (default_accent is not None and i == 0)
            else _DEFAULT_SERIES_PALETTE[i % len(_DEFAULT_SERIES_PALETTE)]
        )
        if isinstance(item, dict):
            parsed.append((item.get("tag"), item.get("label", ""), item.get("color", fallback_col)))
        elif isinstance(item, (tuple, list)):
            tag = item[0] if len(item) > 0 else None
            lbl = item[1] if len(item) > 1 else ""
            col = item[2] if len(item) > 2 else fallback_col
            parsed.append((tag, lbl, col))
        else:
            parsed.append((None, str(item), fallback_col))
    return parsed


def _build_timeline_label(
    tag_txt,
    lbl_txt,
    node_col,
    *,
    max_width,
    tag_size,
    label_size,
    label_fg,
    label_weight="Regular",
    buff=0.10,
    bg=C.BG,
    aligned_edge=None,
):
    """Build a paired tag + Arabic label VGroup for a timeline milestone."""
    text_parts = []
    if tag_txt is not None and str(tag_txt).strip():
        tag_str = str(tag_txt).strip()
        tag_fg = _text_color(node_col, bg)
        if all(ch.isdigit() or ch in ".-/%٪+ " for ch in tag_str):
            text_parts.append(bignum(tag_str, size=tag_size, color=tag_fg, bg=bg))
        else:
            text_parts.append(
                fit_arabic_text(
                    tag_str, max_width=max_width, size=tag_size,
                    color=tag_fg, bg=bg, max_lines=1, aligned_edge=RIGHT,
                    weight="Bold",
                )
            )
    if lbl_txt:
        text_parts.append(
            fit_arabic_text(
                str(lbl_txt), max_width=max_width, size=label_size,
                color=label_fg, bg=bg, max_lines=1, aligned_edge=RIGHT,
                strict_single_line=True, weight=label_weight,
            )
        )
    if not text_parts:
        return None
    if aligned_edge is not None:
        return VGroup(*text_parts).arrange(DOWN, buff=buff, aligned_edge=aligned_edge)
    return VGroup(*text_parts).arrange(DOWN, buff=buff)


def _render_chart_label(
    text: str,
    *,
    max_width: float,
    size: float,
    color: str,
    weight="Regular",
    bg=C.BG,
    max_lines: int = 1,
    strict_single_line: bool = True,
):
    """Render a chart/gauge Arabic label with explicit secondary weight (default Regular) and size."""
    lbl_fg = _text_color(color, bg)
    eff_weight = "Regular" if weight is None else weight
    if float(size) >= float(MIN_FONT_SIZE):
        return fit_arabic_text(
            str(text),
            max_width=max_width,
            size=int(size),
            color=lbl_fg,
            bg=bg,
            max_lines=max_lines,
            aligned_edge=RIGHT,
            strict_single_line=strict_single_line,
            weight=eff_weight,
            allow_latin=True,
        )
    base_pt = float(MIN_FONT_SIZE)
    target_pt = max(20.0, float(size))
    mob = _ar_core(str(text).strip(), size=max(base_pt, target_pt), color=lbl_fg, weight=eff_weight)
    if target_pt < base_pt:
        scale_with_font_tracking(mob, target_pt / base_pt, base_font_size=base_pt)
    if max_width and float(max_width) > 0:
        fit_box_with_font_tracking(mob, max_width=float(max_width), base_font_size=target_pt)
    return mob


def rtl_bar_track(
    width: float,
    height: float = 0.10,
    *,
    corner_radius: float | None = None,
    fill_color: str = C.SURFACE_DEEP,
    fill_opacity: float = 0.94,
    stroke_color: str = C.BORDER,
    stroke_width: float = 1.6,
    stroke_opacity: float = 0.95,
    bg: str = C.BG,
) -> RoundedRectangle | Rectangle:
    """Reusable 2D RTL bar track primitive with WCAG 2.2 SC 1.4.11 (>= 3.0:1)
    and WCAG 3.0 APCA (|Lc| >= 45) compliant high-contrast rim over a deep matte channel."""
    rim_color = _ui_color(C.BORDER if stroke_color is None else str(stroke_color), bg)
    eff_stroke_op = max(0.90, min(1.0, float(stroke_opacity)))
    eff_stroke_w = max(1.4, float(stroke_width))
    w = max(0.10, float(width))
    h = max(0.05, float(height))
    if corner_radius is not None and float(corner_radius) > 0:
        track: RoundedRectangle | Rectangle = RoundedRectangle(
            corner_radius=float(corner_radius),
            width=w,
            height=h,
            fill_color=fill_color,
            fill_opacity=float(fill_opacity),
            stroke_color=rim_color,
            stroke_width=eff_stroke_w,
            stroke_opacity=eff_stroke_op,
        )
    else:
        track = Rectangle(
            width=w,
            height=h,
            fill_color=fill_color,
            fill_opacity=float(fill_opacity),
            stroke_color=rim_color,
            stroke_width=eff_stroke_w,
            stroke_opacity=eff_stroke_op,
        )
    track.set_shade_in_3d(False)
    return tag_ui_contrast(track, role="bar_track", check_stroke=True)


def _unshaded_sphere(radius: float, col: str, opacity: float):
    sph = Sphere(radius=radius, resolution=(10, 18), fill_color=col, fill_opacity=opacity, checkerboard_colors=[col, col], stroke_width=0)
    sph.set_shade_in_3d(False)
    ctr, inv_r = sph.get_center(), 1.0 / max(1e-6, float(radius))
    for quad in sph.submobjects:
        d = quad.get_center() - ctr
        light = 0.50 * float(d[1]) * inv_r - 0.30 * float(d[0]) * inv_r + 0.30 * float(d[2]) * inv_r
        quad.set_fill(shade_hex_tone(col, max(-0.38, min(0.28, light * 0.34))), opacity=opacity)
        quad.set_shade_in_3d(False)
    return sph


def _build_progress_bar_geometry(eff_w, bar_h, bar_d, clamped, channel_color, rim_color, safe_fill, fill_op, tilt_deg):
    track = faceted_prism(
        [eff_w, bar_h, bar_d * 0.72], channel_color, fill_opacity=0.96,
        edge_color=rim_color, edge_stroke_width=1.4, edge_stroke_opacity=0.96,
    )
    tag_ui_contrast(track, role="progress_track", check_stroke=True)
    track_rim = Rectangle(
        width=eff_w, height=bar_h, fill_opacity=0.0, stroke_color=rim_color, stroke_width=2.0, stroke_opacity=1.0
    ).shift(OUT * (bar_d * 0.36 + 0.004))
    track_rim.set_shade_in_3d(False)
    tag_ui_contrast(track_rim, role="progress_track_rim", check_stroke=True)
    if clamped <= 1e-4:
        fill, bar_grp = VGroup(), VGroup(track, track_rim)
    else:
        fill = faceted_prism(
            [max(0.06, eff_w * clamped), bar_h * 0.96, bar_d], safe_fill,
            fill_opacity=fill_op, edge_stroke_width=0.9, edge_stroke_opacity=0.84,
        ).align_to(track, RIGHT).set_y(track.get_center()[1])
        tag_ui_contrast(fill, role="progress_fill", check_fill=True)
        bar_grp = VGroup(track, track_rim, fill)
    apply_level_tilt(bar_grp, tilt_deg)
    return track, track_rim, fill, bar_grp


def progress_bar_rtl(
    label,
    frac,
    *,
    value_text=None,
    is_percent=False,
    color=C.GOLD,
    track_color=C.BORDER,
    width=6.8,
    height=0.10,
    label_size=SIZE.body,
    label_weight="Regular",
    label_color=None,
    label_max_width=None,
    value_size=None,
    value_weight="NORMAL",
    depth=0.08,
    tilt_deg=18,
    bg=C.BG,
):
    """True-3D RTL progress bar built on crisp sleek dark-mode matte Prisms growing right-to-left."""
    clamped = max(0.0, min(1.0, float(frac)))
    eff_label_weight = "Regular" if label_weight is None else label_weight
    eff_val_weight = "NORMAL" if value_weight is None else value_weight
    if float(label_size) < float(MIN_FONT_SIZE):
        lbl_pt = max(20, int(label_size))
        val_pt = max(MIN_FONT_SIZE, int(value_size)) if value_size is not None else max(MIN_FONT_SIZE + 8, lbl_pt + 10)
    else:
        raw_val_pt = max(42, int(round(int(label_size) * 1.18))) if value_size is None else value_size
        val_pt, lbl_pt = enforce_typography_hierarchy(raw_val_pt, label_size, min_step=6)
    rim_color = _ui_color(C.BORDER if track_color is None else str(track_color), bg)
    channel_color, safe_fill = C.SURFACE_DEEP, _ui_color(color, bg)
    val_fg = _text_color(color, bg)

    val_mob, val_reserve = None, 0.0
    if value_text is not None:
        v_str = str(value_text).strip()
        if is_percent or _has_percent(v_str):
            val_mob = pct_num(v_str, size=val_pt, color=val_fg, bg=bg, weight=eff_val_weight)
        elif any("\u0600" <= ch <= "\u06ff" for ch in v_str):
            val_mob = big(v_str, size=val_pt, color=val_fg, bg=bg, weight=eff_val_weight)
        else:
            val_mob = bignum(v_str, size=val_pt, color=val_fg, bg=bg, weight=eff_val_weight)
        _fit_mob(val_mob, max_width=float(width) * 0.36, min_font_size=max(MIN_FONT_SIZE, lbl_pt + 2))
        val_reserve = float(val_mob.width) + 0.32

    auto_lbl_max_w = float(width) - val_reserve
    lbl_max_w = min(auto_lbl_max_w, float(label_max_width)) if label_max_width is not None else auto_lbl_max_w
    if lbl_max_w <= 0:
        raise LayoutOverflowError(
            f"progress_bar_rtl label {str(label)!r} has no horizontal room "
            f"(width={float(width):.2f}, val_reserve={val_reserve:.2f})."
        )
    lbl = _render_chart_label(
        str(label), max_width=lbl_max_w, size=lbl_pt,
        color=C.CREAM if label_color is None else label_color,
        weight=eff_label_weight, bg=bg, max_lines=1, strict_single_line=True,
    )
    eff_w = max(float(width), float(lbl.width) + val_reserve)
    fill_op = 1.0 if tilt_deg else dark_ui_opacity(safe_fill, 0.98, bg=bg)
    track, track_rim, fill, bar_grp = _build_progress_bar_geometry(
        eff_w, max(0.07, float(height)), max(0.06, float(depth)), clamped, channel_color, rim_color, safe_fill, fill_op, tilt_deg
    )
    front_z = bar_grp.get_z() + bar_grp.depth / 2.0 + 0.06
    lbl.move_to([track.get_right()[0] - lbl.width / 2.0, bar_grp.get_top()[1] + 0.14 + lbl.height / 2.0, front_z])
    parts = [bar_grp, lbl]
    if val_mob is not None:
        val_mob.move_to([track.get_left()[0] + val_mob.width / 2.0, bar_grp.get_top()[1] + 0.14 + val_mob.height / 2.0, front_z])
        parts.append(val_mob)

    grp = Group(*parts)
    grp._is_3d = True
    grp.track, grp.track_rim, grp.fill, grp.label_mob, grp.value_mob = track, track_rim, fill, lbl, val_mob
    grp.track_color = grp.track_rim_color = rim_color
    grp.track_channel_color, grp.fill_color_hex = channel_color, safe_fill
    return grp


def _horizontal_timeline_3d(
    parsed, *, width: float, depth: float, accent: str, rail_color: str,
    tag_size: int, label_size: int, label_weight: str, tilt_deg, bg: str,
):
    """Build horizontal true-3D RTL timeline for `timeline_nodes_rtl(orientation='horizontal')`."""
    n = len(parsed)
    safe_track, safe_border = _ui_color(rail_color, bg), _ui_color(C.BORDER, bg)
    label_fg, safe_accent = _text_color(C.CREAM, bg), _ui_color(accent, bg)
    rail = faceted_prism([width, 0.10, depth], safe_track, fill_opacity=1.0, edge_color=safe_border, edge_stroke_width=0.9, edge_stroke_opacity=0.82)
    rail_trim = faceted_prism(
        [width * 0.98, 0.035, depth * 1.06], safe_accent, fill_opacity=1.0,
        edge_color=shade_hex_tone(safe_accent, 0.30), edge_stroke_width=0.8, edge_stroke_opacity=0.85,
    ).move_to([0.0, 0.055, 0.0])
    rail_grp = VGroup(rail, rail_trim)
    rail_grp._is_3d = True

    pillars_grp, nodes_grp, connectors_grp, labels_grp = VGroup(), VGroup(), VGroup(), VGroup()
    usable_w = max(2.0, min(width - 1.4, 2.0 * 5.69 - 3.8))
    xs = [0.0] if n == 1 else [usable_w / 2.0 - i * (usable_w / (n - 1)) for i in range(n)]
    step_w = usable_w / max(1, n - 1) if n > 1 else usable_w
    max_lbl_w = max(2.6, min((step_w * 2.0 * 0.92) if n >= 3 else (step_w * 0.90), 5.0))
    eff_pillar_h, label_specs = 0.36, []

    for i, (tag_txt, lbl_txt, node_col) in enumerate(parsed):
        lbl_grp = _build_timeline_label(
            tag_txt, lbl_txt, node_col, max_width=max_lbl_w, tag_size=tag_size,
            label_size=label_size, label_fg=label_fg, label_weight=label_weight, buff=0.06, bg=bg,
        )
        if lbl_grp is not None:
            _fit_mob(lbl_grp, max_width=max_lbl_w, min_font_size=MIN_FONT_SIZE)
        x, above = xs[i], (i % 2 == 0)
        sign = 1.0 if above else -1.0
        node_pos = np.array([x, sign * (eff_pillar_h + 0.08), 0.0])
        pillars_grp.add(cylinder_3d(
            radius=0.045, height=eff_pillar_h, color=node_col, direction=UP,
            fill_opacity=dark_ui_opacity(node_col, 0.94, bg=bg), resolution=(1, 14), bg=bg,
        ).move_to([x, sign * (eff_pillar_h / 2.0 + 0.08), 0.0]))
        node = _unshaded_sphere(0.12, node_col, dark_ui_opacity(node_col, 0.98, bg=bg)).move_to(node_pos)
        nodes_grp.add(node)
        conn = Line3D(start=np.array([x, sign * 0.08, 0.0]), end=node_pos, thickness=0.018, color=safe_border)
        conn.set_shade_in_3d(False)
        connectors_grp.add(conn)
        if lbl_grp is not None:
            label_specs.append((node, above, lbl_grp))

    geom_grp = VGroup(rail_grp, connectors_grp, pillars_grp, nodes_grp).move_to([0.0, 0.0, 0.0])
    if tilt_deg is not None and abs(float(tilt_deg)) > 1e-6:
        apply_level_tilt(geom_grp, float(tilt_deg))
    for node, above, lbl_grp in label_specs:
        lbl_grp.next_to(node, UP if above else DOWN, buff=0.22).set_z(depth * 0.70)
        lbl_grp.set_shade_in_3d(False)
        labels_grp.add(lbl_grp)

    bundled_nodes = VGroup(*[VGroup(p, c, s) for p, c, s in zip(pillars_grp.submobjects, connectors_grp.submobjects, nodes_grp.submobjects)])
    bundled_nodes._is_3d = True
    geom_3d = VGroup(rail_grp, bundled_nodes)
    geom_3d._is_3d = True
    tl = VGroup(geom_3d, labels_grp)
    tl.geom_3d, tl.rail, tl.nodes, tl.labels, tl.pillars, tl.connectors = geom_3d, rail_grp, bundled_nodes, labels_grp, pillars_grp, connectors_grp
    return tl


def _shaded_timeline_sphere(col: str, node_op: float):
    """Build a shaded 3D sphere node for a vertical RTL timeline."""
    node = Sphere(
        radius=0.14, resolution=(10, 18),
        fill_color=col, fill_opacity=node_op,
        checkerboard_colors=[col, col], stroke_width=0,
    )
    node.set_shade_in_3d(False)
    ctr, inv_r = node.get_center(), 1.0 / 0.14
    for quad in node.submobjects:
        d = quad.get_center() - ctr
        light = 0.50 * float(d[1]) * inv_r - 0.30 * float(d[0]) * inv_r + 0.30 * float(d[2]) * inv_r
        quad.set_fill(shade_hex_tone(col, max(-0.38, min(0.28, light * 0.34))), opacity=node_op)
        quad.set_shade_in_3d(False)
    node._is_3d = True
    return node


def _vertical_timeline_rail(node_mobs: list, rail_x: float, safe_rail: str, rail_d: float, bg: str):
    """Build the upright 3D spine connecting vertical timeline sphere nodes."""
    if len(node_mobs) < 2:
        return VGroup()
    top_y, bot_y = float(node_mobs[0].get_center()[1]), float(node_mobs[-1].get_center()[1])
    rail = faceted_prism(
        [0.07, max(0.20, abs(top_y - bot_y)), rail_d * 0.60],
        safe_rail,
        fill_opacity=dark_ui_opacity(safe_rail, 0.92, bg=bg),
        edge_color=shade_hex_tone(safe_rail, 0.28),
        edge_stroke_width=0.8,
        edge_stroke_opacity=0.82,
    ).move_to([rail_x, (top_y + bot_y) / 2.0, -rail_d * 0.25])
    rail._is_3d = True
    return rail


def timeline_nodes_rtl(
    items,
    *,
    orientation="vertical",
    accent=C.GOLD,
    rail_color=C.BORDER,
    width=10.2,
    max_item_width=7.8,
    label_size=SIZE.body,
    tag_size=40,
    label_weight="Regular",
    buff=0.38,
    depth=0.24,
    tilt_deg=18,
    bg=C.BG,
):
    """True-3D RTL timeline nodes (vertical or horizontal) on unstroked 3D primitives."""
    if not items:
        raise ValueError("timeline_nodes_rtl requires at least one item")

    safe_rail = _ui_color(rail_color, bg)
    safe_tag_pt, safe_lbl_pt = enforce_typography_hierarchy(tag_size, label_size, min_step=6)
    lbl_fg = _text_color(C.CREAM, bg)
    parsed = [(tag, lbl, _ui_color(col, bg)) for tag, lbl, col in _parse_timeline_items(items, default_accent=accent)]

    if orientation == "horizontal":
        return _horizontal_timeline_3d(
            parsed, width=float(width), depth=max(0.18, float(depth)),
            accent=accent, rail_color=rail_color,
            tag_size=safe_tag_pt, label_size=safe_lbl_pt,
            label_weight=label_weight, tilt_deg=tilt_deg, bg=bg,
        )

    rows, node_mobs = [], []
    text_max_w = max(2.4, float(max_item_width) - 0.85)
    rail_d = max(0.14, float(depth))

    for tag, label, col in parsed:
        node = _shaded_timeline_sphere(col, dark_ui_opacity(col, 0.98, bg=bg))
        txt = _build_timeline_label(
            tag, label, col,
            max_width=text_max_w, tag_size=safe_tag_pt, label_size=safe_lbl_pt,
            label_fg=lbl_fg, label_weight=label_weight, buff=0.10, bg=bg, aligned_edge=RIGHT,
        ) or VGroup()
        txt.next_to(node, LEFT, buff=0.32)
        node.set_y(txt.submobjects[0].get_center()[1] if txt.submobjects else txt.get_center()[1])
        txt.set_z(rail_d * 0.65)
        txt.set_shade_in_3d(False)
        row = VGroup(txt, node)
        row.node, row.text_mob = node, txt
        rows.append(row)
        node_mobs.append(node)

    stack = VGroup(*rows).arrange(DOWN, buff=buff, aligned_edge=RIGHT)
    rail_x = float(node_mobs[0].get_center()[0])
    for r in rows:
        dx = rail_x - float(r.node.get_center()[0])
        if abs(dx) > 1e-6:
            r.shift(RIGHT * dx)

    rail = _vertical_timeline_rail(node_mobs, rail_x, safe_rail, rail_d, bg)
    tl = VGroup(rail, stack)
    tl.rail, tl.nodes, tl.rows = rail, VGroup(*node_mobs), rows
    tl.labels = VGroup(*[r.text_mob for r in rows])
    return tl


def _parse_bar_chart_items(items, is_percent: bool) -> list[tuple[str, float, str, str]]:
    """Normalize dict/tuple bar chart specs into `(label, value, value_text, color)` tuples."""
    parsed = []
    for idx, it in enumerate(items):
        if isinstance(it, dict):
            lbl, val = str(it.get("label", "")), float(it.get("value", 0.0))
            vtxt = it.get("value_text")
            col = it.get("color", _DEFAULT_SERIES_PALETTE[idx % len(_DEFAULT_SERIES_PALETTE)])
        elif isinstance(it, (tuple, list)):
            lbl = str(it[0]) if len(it) > 0 else ""
            val = float(it[1]) if len(it) > 1 else 0.0
            vtxt = it[2] if len(it) > 2 else None
            col = it[3] if len(it) > 3 else _DEFAULT_SERIES_PALETTE[idx % len(_DEFAULT_SERIES_PALETTE)]
        else:
            raise ValueError(f"Unsupported bar_chart_rtl item: {it!r}")
        if vtxt is None:
            vtxt = _format_axis_value(val, is_percent)
        parsed.append((lbl, val, str(vtxt), col))
    return parsed


def _build_bar_scale_axis(rows: list, scale_max: float, is_percent: bool, bg: str) -> Group:
    """Build the RTL `0 .. scale_max` axis ticks aligned to the first bar track."""
    axis_fg = _text_color(C.TEXT_SOFT, bg)
    num_fn = pct_num if is_percent else bignum
    t_zero = num_fn("0%" if is_percent else "0", size=MIN_FONT_SIZE, color=axis_fg, bg=bg, weight="NORMAL")
    t_max = num_fn(_format_axis_value(scale_max, is_percent), size=MIN_FONT_SIZE, color=axis_fg, bg=bg, weight="NORMAL")
    ref_track = rows[0].track
    t_zero.move_to([ref_track.get_right()[0] - t_zero.width / 2.0, 0.0, 0.0])
    t_max.move_to([ref_track.get_left()[0] + t_max.width / 2.0, 0.0, 0.0])
    return Group(t_max, t_zero)


def bar_chart_rtl(
    items,
    *,
    max_value=None,
    width=8.6,
    bar_height=0.10,
    row_buff=0.34,
    label_size=SIZE.body,
    label_weight="Regular",
    label_color=None,
    label_max_width=None,
    value_size=None,
    value_weight="BOLD",
    is_percent=False,
    show_scale_axis=False,
    track_color=C.BORDER,
    depth=0.08,
    tilt_deg=18,
    bg=C.BG,
):
    """True-3D multi-row horizontal RTL bar chart on a shared truthful scale.

    When `is_percent=True` and `show_scale_axis=False` (default), enforces
    `scale_max >= 100.0` so percentage bars reflect their true share of 100%.
    Pass `show_scale_axis=True` alongside an explicit `max_value` to render a
    labeled zoomed axis (`0%` .. `{max_value}%`).
    """
    if not items:
        raise ValueError("bar_chart_rtl requires at least one item")
    parsed = _parse_bar_chart_items(items, is_percent)
    scale_max = _resolve_bar_scale_max(
        [v for _, v, _, _ in parsed], max_value=max_value, is_percent=is_percent, show_scale_axis=show_scale_axis,
    )
    rows = [
        progress_bar_rtl(
            lbl, max(0.0, min(1.0, val / scale_max)),
            value_text=vtxt, is_percent=is_percent, color=col, track_color=track_color,
            width=width, height=bar_height, label_size=label_size, label_weight=label_weight,
            label_color=label_color, label_max_width=label_max_width, value_size=value_size,
            value_weight=value_weight, depth=depth, tilt_deg=tilt_deg, bg=bg,
        )
        for lbl, val, vtxt, col in parsed
    ]
    axis_mob = _build_bar_scale_axis(rows, scale_max, is_percent, bg) if show_scale_axis else None
    parts = [*rows, axis_mob] if axis_mob is not None else list(rows)
    chart = Group(*parts).arrange(DOWN, buff=row_buff, aligned_edge=RIGHT)
    chart._is_3d = True
    chart.rows, chart.scale_max, chart.scale_axis = rows, scale_max, axis_mob
    return chart


def _build_gauge_readout(
    value, value_text, *, is_percent: bool, value_size, value_weight, label_size, val_fg: str, inner_r: float, ring_grp, front_z: float, bg: str,
):
    """Build and fit the center numeric readout for `gauge_rtl()`, returning `(val_mob, lbl_pt)`."""
    if value_text is None:
        raw_num = int(round(float(value))) if float(value).is_integer() else round(float(value), 1)
        val_str = f"{raw_num}%" if is_percent else str(raw_num)
    else:
        val_str = str(value_text)
    if float(label_size) < float(MIN_FONT_SIZE):
        val_pt, lbl_pt = max(MIN_FONT_SIZE, int(value_size)), max(20, int(label_size))
    else:
        val_pt, lbl_pt = enforce_typography_hierarchy(value_size, label_size, min_step=10)
    num_fn = pct_num if (is_percent or _has_percent(val_str)) else bignum
    val_mob = num_fn(val_str, size=val_pt, color=val_fg, bg=bg, weight="NORMAL" if value_weight is None else value_weight)
    max_inner_w, max_inner_h = inner_r * 1.20, inner_r * 0.82
    _fit_mob(val_mob, max_width=max_inner_w, min_font_size=MIN_FONT_SIZE)
    fit_box_with_font_tracking(val_mob, max_width=max_inner_w, max_height=max_inner_h, base_font_size=val_pt)
    val_mob.move_to([ring_grp.get_center()[0], ring_grp.get_center()[1], front_z])
    for _m in (val_mob, *val_mob.submobjects, *val_mob.family_members_with_points()):
        _m._gauge_readout_of = id(ring_grp)
    return val_mob, lbl_pt


def gauge_rtl(
    value,
    label,
    *,
    max_value=100.0,
    value_text=None,
    is_percent=True,
    radius=1.45,
    stroke_width=10.0,
    color=C.GOLD,
    track_color=None,
    value_size=68,
    value_weight="NORMAL",
    label_size=SIZE.body,
    label_weight="Regular",
    label_color=None,
    label_max_width=None,
    depth=0.14,
    tilt_deg=18,
    bg=C.BG,
):
    """True-3D RTL radial gauge delegated to `radial_gauge_3d` with sleek unstroked extruded arcs,
    level-preserving pitch, BiDi-immune lighter-weight center readout, and right-aligned Arabic label."""
    frac = max(0.0, min(1.0, float(value) / max(float(max_value), 1e-6)))
    val_fg = _text_color(color, bg, large=True)
    eff_lbl_color = C.CREAM if label_color is None else label_color

    outer_r = float(radius)
    inner_r = max(0.45, outer_r - max(0.11, min(outer_r * 0.14, float(stroke_width) / 84.0)))
    g3d = radial_gauge_3d(
        frac, outer_radius=outer_r, inner_radius=inner_r, depth=max(0.10, float(depth)),
        color=color, track_color=track_color, center_label=None, subtitle=None, clockwise=True, tilt_deg=None,
    )
    ring_grp = VGroup(g3d.track, g3d.arc, g3d.core)
    apply_level_tilt(ring_grp, tilt_deg)
    front_z = ring_grp.get_z() + ring_grp.depth / 2.0 + 0.08

    val_mob, lbl_pt = _build_gauge_readout(
        value, value_text, is_percent=is_percent, value_size=value_size, value_weight=value_weight,
        label_size=label_size, val_fg=val_fg, inner_r=inner_r, ring_grp=ring_grp, front_z=front_z, bg=bg,
    )

    lbl_mob = None
    if label is not None and str(label).strip():
        eff_lbl_max_w = float(label_max_width) if label_max_width is not None else max(2.6, outer_r * 2.4)
        lbl_mob = _render_chart_label(
            str(label), max_width=eff_lbl_max_w, size=lbl_pt, color=eff_lbl_color,
            weight="Regular" if label_weight is None else label_weight,
            bg=bg, max_lines=1, strict_single_line=True,
        )
        lbl_mob.next_to(ring_grp, DOWN, buff=0.26)
        lbl_mob.set_x(float(ring_grp.get_center()[0]))
        lbl_mob.set_z(front_z)

    gauge = Group(ring_grp, val_mob, lbl_mob) if lbl_mob is not None else Group(ring_grp, val_mob)
    gauge._is_3d = True
    gauge.ring, gauge.arc, gauge.track, gauge.core = ring_grp, g3d.arc, g3d.track, g3d.core
    gauge.value_mob, gauge.label_mob = val_mob, lbl_mob
    return gauge


def _speedometer_build_ticks(
    outer_r: float,
    start_rad: float,
    span_rad: float,
    *,
    show_ticks: bool,
    major_ticks: int,
    minor_per_segment: int,
) -> VGroup:
    """Build perimeter major and minor tick marks around the open speedometer arc."""
    ticks_grp = VGroup()
    if not show_ticks or int(major_ticks) < 2:
        return ticks_grp
    n_maj = int(major_ticks)
    n_sub = max(0, int(minor_per_segment))
    total_steps = (n_maj - 1) * (n_sub + 1)
    maj_len = max(0.11, outer_r * 0.085)
    min_len = maj_len * 0.55
    tick_gap = max(0.03, outer_r * 0.025)
    for step in range(total_steps + 1):
        frac_t = step / float(total_steps)
        theta_t = start_rad + frac_t * span_rad
        is_major = step % (n_sub + 1) == 0
        r0 = outer_r + tick_gap
        r1 = r0 + (maj_len if is_major else min_len)
        p0 = np.array([r0 * math.cos(theta_t), r0 * math.sin(theta_t), 0.0])
        p1 = np.array([r1 * math.cos(theta_t), r1 * math.sin(theta_t), 0.0])
        ticks_grp.add(
            Line(
                p0,
                p1,
                color=C.CREAM,
                stroke_width=1.5 if is_major else 0.95,
                stroke_opacity=0.90,
            )
        )
    return ticks_grp


def _speedometer_build_readout_and_label(
    value: float,
    label,
    *,
    value_text,
    is_percent: bool,
    outer_r: float,
    hub_r: float,
    span_deg: float,
    val_pt: int,
    lbl_pt: int,
    val_fg: str,
    lbl_fg: str,
    value_weight,
    label_weight,
    label_position: str,
    label_buff: float,
    label_max_width: float | None = None,
    bg: str,
    dial_ref: Group,
):
    """Build collision-free numeric readout and optional Arabic label for `speedometer_gauge`."""
    if value_text is None:
        raw_num = int(round(float(value))) if float(value).is_integer() else round(float(value), 1)
        val_str = f"{raw_num}%" if is_percent else str(raw_num)
    else:
        val_str = str(value_text)
    use_pct = is_percent or _has_percent(val_str)
    eff_val_weight = "BOLD" if value_weight is None else value_weight
    if use_pct:
        readout = pct_num(val_str, size=val_pt, color=val_fg, bg=bg, weight=eff_val_weight)
    else:
        readout = ar_numeric_markup(val_str, size=val_pt, color=val_fg, weight=eff_val_weight)
    readout._resolved_weight = eff_val_weight
    _fit_mob(readout, max_width=outer_r * 1.65, min_font_size=max(MIN_FONT_SIZE, lbl_pt + 4))

    overhang_rad = math.radians(max(0.0, (span_deg - 180.0) / 2.0))
    lowest_arc_y = -outer_r * math.sin(overhang_rad)
    safe_readout_top_y = min(-hub_r - 0.20, lowest_arc_y - 0.16)
    readout.move_to([0.0, safe_readout_top_y - float(readout.height) / 2.0, 0.0])

    lbl_mob = None
    lbl_pad = None
    lbl_text = "" if label is None else str(label).strip()
    if lbl_text:
        lbl_pos = str(label_position or "below").strip().lower()
        lbl_max_w = (
            float(label_max_width)
            if label_max_width is not None
            else (max(2.4, outer_r * 2.20) if lbl_pos != "right" else max(2.2, outer_r * 2.10))
        )
        eff_label_weight = "Regular" if label_weight is None else label_weight
        lbl_mob = fit_arabic_text(
            lbl_text,
            max_width=lbl_max_w,
            size=lbl_pt,
            color=lbl_fg,
            bg=bg,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
            weight=eff_label_weight,
        )
        if lbl_pos == "right":
            ref_with_readout = Group(dial_ref, readout)
            lbl_mob.next_to(ref_with_readout, RIGHT, buff=float(label_buff))
            lbl_mob.set_y(float(ref_with_readout.get_center()[1]))
        else:
            below_buff = max(0.18, float(label_buff) * 0.70)
            lbl_mob.next_to(readout, DOWN, buff=below_buff)
            lbl_mob.set_x(0.0)
            pad_half_w = max(outer_r + 0.16, float(lbl_mob.width) / 2.0 + 0.18)
            lbl_y = float(lbl_mob.get_center()[1])
            lbl_pad = Line(
                np.array([-pad_half_w, lbl_y, 0.0]),
                np.array([pad_half_w, lbl_y, 0.0]),
                stroke_opacity=0.0,
                stroke_width=0.0,
            )
    return readout, lbl_mob, lbl_pad


def _speedometer_active_arc(frac: float, center: np.ndarray, scale_f: float, inner_r: float, outer_r: float, start_rad: float, span_rad: float, color: str) -> VMobject:
    clamped = max(0.0, min(1.0, float(frac)))
    if clamped <= 1e-4:
        return VMobject()
    return AnnularSector(
        inner_radius=inner_r * scale_f, outer_radius=outer_r * scale_f,
        angle=clamped * span_rad, start_angle=start_rad,
        fill_color=color, fill_opacity=0.98, stroke_width=0,
    ).shift(center)


def _speedometer_needle(frac: float, center: np.ndarray, scale_f: float, start_rad: float, span_rad: float, needle_len: float, tail_len: float, half_w: float, color: str) -> Polygon:
    theta = start_rad + max(0.0, min(1.0, float(frac))) * span_rad
    u_dir = np.array([math.cos(theta), math.sin(theta), 0.0])
    u_perp = np.array([-math.sin(theta), math.cos(theta), 0.0])
    return Polygon(
        center + u_dir * (needle_len * scale_f), center + u_perp * (half_w * scale_f),
        center - u_dir * (tail_len * scale_f), center - u_perp * (half_w * scale_f),
        fill_color=color, fill_opacity=1.0, stroke_width=0,
    )


@dataclass(frozen=True)
class GaugeSpec:
    """Typed configuration spec for ``speedometer_gauge``."""

    max_value: float = 100.0
    value_text: str | None = None
    is_percent: bool = True
    radius: float | None = None
    size: str = "hero"
    arc_span_deg: float = 210.0
    color: str = C.GOLD
    track_color: str = C.BORDER
    needle_color: str = C.CREAM
    value_size: int | None = None
    value_weight: str | None = None
    label_size: int | None = None
    label_weight: str = "Regular"
    label_position: str = "below"
    label_buff: float = 0.28
    label_max_width: float | None = None
    show_ticks: bool = True
    major_ticks: int = 5
    minor_per_segment: int = 1
    bg: str = C.BG
    start_at_zero: bool = False


def speedometer_gauge(
    value,
    label=None,
    *,
    spec: GaugeSpec | None = None,
    max_value: float | None = None,
    size: str | None = None,
    color: str | None = None,
    value_text: str | None = None,
    is_percent: bool | None = None,
):
    """Open speedometer/acceleration arc gauge (`180°–220°`) with moving needle, ticks, and readout."""
    cfg = spec or GaugeSpec()
    eff_max_value = cfg.max_value if max_value is None else max_value
    eff_size = cfg.size if size is None else size
    eff_color = cfg.color if color is None else color
    eff_value_text = cfg.value_text if value_text is None else value_text
    eff_is_percent = cfg.is_percent if is_percent is None else is_percent

    preset = str(eff_size or "hero").strip().lower()
    default_r, default_val_pt, default_lbl_pt = (1.12, 46, SIZE.body) if preset == "compact" else (1.85, 66, SIZE.body)
    outer_r = float(cfg.radius) if cfg.radius is not None else float(default_r)
    inner_r = max(0.45, outer_r - max(0.10, min(0.16, outer_r * 0.09)))
    hub_r = max(0.075, min(0.13, outer_r * 0.075))
    needle_len, tail_len, needle_half_w = inner_r * 0.92, hub_r * 0.85, max(0.024, outer_r * 0.024)

    span_deg = max(180.0, min(220.0, float(cfg.arc_span_deg)))
    start_rad, span_rad = math.radians(90.0 - span_deg / 2.0), math.radians(span_deg)
    max_v = max(float(eff_max_value), 1e-6)
    target_frac = max(0.0, min(1.0, float(value) / max_v))
    init_frac = 0.0 if cfg.start_at_zero else target_frac

    safe_arc_color = _ui_color(eff_color or C.GOLD, cfg.bg)
    rim_color, channel_color = _ui_color(C.BORDER if cfg.track_color is None else str(cfg.track_color), cfg.bg), C.SURFACE_DEEP
    safe_needle = ensure_contrast(cfg.needle_color or C.CREAM, cfg.bg, large=True)
    val_fg, lbl_fg = _text_color(safe_arc_color, cfg.bg, large=True), _text_color(C.CREAM, cfg.bg)

    track_arc = AnnularSector(
        inner_radius=inner_r, outer_radius=outer_r, angle=span_rad, start_angle=start_rad,
        fill_color=channel_color, fill_opacity=0.96, stroke_color=rim_color, stroke_width=1.6, stroke_opacity=0.95,
    )
    ticks_grp = _speedometer_build_ticks(
        outer_r, start_rad, span_rad,
        show_ticks=cfg.show_ticks, major_ticks=cfg.major_ticks, minor_per_segment=cfg.minor_per_segment,
    )
    hub_outer = Circle(radius=hub_r, fill_color=C.SURFACE_ELEVATED, fill_opacity=1.0, stroke_width=0)
    hub_grp = VGroup(hub_outer, Circle(radius=hub_r * 0.46, fill_color=safe_arc_color, fill_opacity=1.0, stroke_width=0))
    base_hub_w = max(float(hub_outer.width), 1e-6)

    origin_pt = np.array([0.0, 0.0, 0.0])
    active_arc = _speedometer_active_arc(init_frac, origin_pt, 1.0, inner_r, outer_r, start_rad, span_rad, safe_arc_color)
    needle = _speedometer_needle(init_frac, origin_pt, 1.0, start_rad, span_rad, needle_len, tail_len, needle_half_w, safe_needle)
    val_pt, lbl_pt = enforce_typography_hierarchy(
        cfg.value_size if cfg.value_size is not None else default_val_pt,
        cfg.label_size if cfg.label_size is not None else default_lbl_pt,
        min_step=8,
    )
    readout, lbl_mob, lbl_pad = _speedometer_build_readout_and_label(
        float(value), label, value_text=eff_value_text, is_percent=eff_is_percent,
        outer_r=outer_r, hub_r=hub_r, span_deg=span_deg, val_pt=val_pt, lbl_pt=lbl_pt,
        val_fg=val_fg, lbl_fg=lbl_fg, value_weight=cfg.value_weight, label_weight=cfg.label_weight,
        label_position=cfg.label_position, label_buff=cfg.label_buff, label_max_width=cfg.label_max_width,
        bg=cfg.bg, dial_ref=Group(track_arc, ticks_grp, hub_grp),
    )

    gauge = Group(*[p for p in (track_arc, active_arc, ticks_grp, needle, hub_grp, readout, lbl_mob, lbl_pad) if p is not None])
    tracker = ValueTracker(init_frac)

    def _set_fraction(frac: float):
        clamped = max(0.0, min(1.0, float(frac)))
        ctr, sc = hub_outer.get_center().copy(), float(hub_outer.width) / base_hub_w
        tracker.set_value(clamped)
        arc_geom = _speedometer_active_arc(clamped, ctr, sc, inner_r, outer_r, start_rad, span_rad, safe_arc_color)
        active_arc.set_points(arc_geom.points)
        active_arc.set_fill(safe_arc_color, opacity=1.0 if clamped > 1e-4 else 0.0)
        theta = start_rad + clamped * span_rad
        u_dir = np.array([math.cos(theta), math.sin(theta), 0.0])
        u_perp = np.array([-math.sin(theta), math.cos(theta), 0.0])
        pts = [
            ctr + u_dir * (needle_len * sc),
            ctr + u_perp * (needle_half_w * sc),
            ctr - u_dir * (tail_len * sc),
            ctr - u_perp * (needle_half_w * sc),
        ]
        needle.set_points_as_corners([*pts, pts[0]])
        gauge.current_fraction, gauge.needle_angle_rad = clamped, theta
        return gauge

    gauge.track, gauge.arc, gauge.ticks = track_arc, active_arc, ticks_grp
    gauge.track_color = gauge.track_rim_color = rim_color
    gauge.track_channel_color, gauge.arc_color = channel_color, safe_arc_color
    gauge.needle, gauge.hub, gauge.hub_outer = needle, hub_grp, hub_outer
    gauge.readout = gauge.value_mob = readout
    gauge.label_mob, gauge.tracker = lbl_mob, tracker
    gauge.arc_span_deg, gauge.start_angle_rad = span_deg, start_rad
    gauge.zero_angle_rad, gauge.span_rad, gauge.max_value = start_rad, span_rad, max_v
    gauge.target_value, gauge.target_fraction, gauge.current_fraction = float(value), target_frac, init_frac
    gauge.needle_angle_rad, gauge.size_preset = start_rad + init_frac * span_rad, preset
    gauge.set_fraction, gauge.set_value = _set_fraction, (lambda val: _set_fraction(float(val) / max_v))
    return gauge


def animate_speedometer_gauge(
    gauge,
    target_value: float | None = None,
    *,
    start_value: float = 0.0,
    run_time: float = 1.4,
    rate_func=EASE.expressive,
):
    """Return a smooth Manim animation sweeping `speedometer_gauge` needle & active arc via `gauge.tracker`."""
    max_v = max(float(getattr(gauge, "max_value", 100.0)), 1e-6)
    s_frac = max(0.0, min(1.0, float(start_value) / max_v))
    t_val = float(getattr(gauge, "target_value", max_v)) if target_value is None else float(target_value)
    t_frac = max(0.0, min(1.0, t_val / max_v))
    gauge.set_fraction(s_frac)
    tracker = gauge.tracker

    def _sweep_tracker(trk, alpha: float):
        frac = s_frac + (t_frac - s_frac) * float(alpha)
        trk.set_value(frac)
        gauge.set_fraction(frac)

    return UpdateFromAlphaFunc(tracker, _sweep_tracker, run_time=float(run_time), rate_func=rate_func)


def fixed_slot_timeline_rtl(
    columns,
    *,
    width: float = SAFE_CONTENT_WIDTH,
    rail_color: str = C.TEAL,
    beacon_colors=None,
    beacon_radius: float = 0.24,
    beacon_height: float = 0.30,
    rail_height: float = 0.14,
    rail_depth: float = 0.34,
    rail_position: str = "above",
    col_buff: float = 0.36,
    show_dividers: bool = True,
    divider_color: str = C.BORDER,
    divider_height: float | None = None,
    tilt_deg=(16, 0),
    bg: str = C.BG,
) -> Group:
    """Fixed-slot RTL horizontal timeline decoupling beacon & column X coordinates from label widths."""
    cols = list(columns)
    n = len(cols)
    if n == 0:
        raise ValueError("fixed_slot_timeline_rtl requires at least one column")
    eff_w = min(float(width), float(SAFE_CONTENT_WIDTH))
    slot_w = eff_w / float(n)
    xs = [eff_w / 2.0 - (i + 0.5) * slot_w for i in range(n)]
    col_max_w = max(1.2, slot_w - (0.52 if show_dividers else 0.16))

    for col, x in zip(cols, xs):
        if float(col.width) > col_max_w + 1e-4:
            _fit_mob(col, max_width=col_max_w, min_font_size=MIN_FONT_SIZE)
        col.move_to([x, 0.0, float(col.get_z()) if hasattr(col, "get_z") else 0.0])
    top_y = max(float(c.get_top()[1]) for c in cols)
    for col in cols:
        col.shift(UP * (top_y - float(col.get_top()[1])))
    align_rtl_columns(cols)

    divs = VGroup()
    if show_dividers and n >= 2:
        max_col_h = max(float(c.height) for c in cols)
        dh = float(divider_height) if divider_height is not None else max(1.2, max_col_h * 0.92)
        mid_y = top_y - max_col_h / 2.0
        for i in range(n - 1):
            mx = 0.5 * (xs[i] + xs[i + 1])
            d_col = divider_color[i] if isinstance(divider_color, (list, tuple)) else divider_color
            divs.add(divider(color=d_col, height=dh, orientation="v", stroke_width=1.4, opacity=0.85).move_to([mx, mid_y, 0.0]))
    cols_grp = Group(*cols, *divs.submobjects) if len(divs) else Group(*cols)

    safe_rail = _ui_color(rail_color, bg)
    rail_3d = block_3d(width=eff_w, height=rail_height, depth=rail_depth, color=safe_rail, fill_opacity=0.88, tilt_deg=tilt_deg, bg=bg)
    cap_r = block_3d(width=0.14, height=rail_height * 1.45, depth=rail_depth * 1.08, color=C.GOLD, fill_opacity=0.94, tilt_deg=tilt_deg, bg=bg)
    cap_l = block_3d(width=0.14, height=rail_height * 1.45, depth=rail_depth * 1.08, color=C.GOLD, fill_opacity=0.94, tilt_deg=tilt_deg, bg=bg)
    cap_r.move_to([eff_w / 2.0, 0.0, 0.0])
    cap_l.move_to([-eff_w / 2.0, 0.0, 0.0])
    rail_grp = VGroup(rail_3d, cap_r, cap_l)

    b_cols = list(beacon_colors) if beacon_colors is not None else [_DEFAULT_SERIES_PALETTE[i % len(_DEFAULT_SERIES_PALETTE)] for i in range(n)]
    beacons = VGroup(*[
        cylinder_3d(
            radius=beacon_radius, height=beacon_height, color=_ui_color(b_cols[i % len(b_cols)], bg),
            direction=UP, fill_opacity=0.96, tilt_deg=(24, -18), bg=bg,
        ).move_to([xs[i], 0.0, 0.0])
        for i in range(n)
    ])
    flow_line = Line([xs[0], 0.0, 0.0], [xs[-1], 0.0, 0.0], color=C.GOLD, stroke_width=2.0, stroke_opacity=0.0)
    track_grp = VGroup(rail_grp, flow_line, beacons)
    if rail_position == "below":
        track_grp.next_to(cols_grp, DOWN, buff=col_buff, coor_mask=[0, 1, 0])
    else:
        track_grp.next_to(cols_grp, UP, buff=col_buff, coor_mask=[0, 1, 0])

    tl = Group(track_grp, cols_grp)
    tl.track, tl.rail, tl.beacons, tl.columns, tl.dividers = track_grp, rail_grp, beacons, cols, divs
    tl.slot_xs, tl.flow_line, tl.labels_group = xs, flow_line, cols_grp
    return tl


def aligned_meter_table_rtl(
    rows,
    *,
    label_slot_width: float = 3.10,
    bar_width: float = 2.75,
    bar_height: float = 0.18,
    tag_slot_width: float = 1.05,
    col_buff: float = 0.18,
    row_buff: float = 0.22,
    label_size: int = SIZE.body,
    tag_size: int = SIZE.body,
    corner_radius: float = 0.05,
    track_factory=None,
    bg: str = C.BG,
) -> VGroup:
    """Multi-row RTL comparison meter table with fixed label slots so all tracks align on identical X edges."""
    if not rows:
        raise ValueError("aligned_meter_table_rtl requires at least one row")
    lbl_w, bar_w, tag_w, gap = float(label_slot_width), float(bar_width), float(tag_slot_width), float(col_buff)
    total_w = lbl_w + gap + bar_w + (gap + tag_w if tag_w > 0 else 0.0)
    x_right = total_w / 2.0
    track_right_x = x_right - lbl_w - gap
    track_center_x = track_right_x - bar_w / 2.0
    tag_center_x = track_right_x - bar_w - gap - tag_w / 2.0

    row_mobs, tracks, fills, labels, tags, bars = [], [], [], [], [], []
    for spec in rows:
        if isinstance(spec, dict):
            lbl_txt, frac, col, tag_txt = str(spec["label"]), float(spec["fraction"]), str(spec.get("color", C.GOLD)), str(spec.get("tag", ""))
            tag_col = str(spec.get("tag_color", C.GOLD_LIGHT if col == C.GOLD else C.CREAM))
        else:
            lbl_txt, frac, col = str(spec[0]), float(spec[1]), str(spec[2])
            tag_txt = str(spec[3]) if len(spec) > 3 and spec[3] is not None else ""
            tag_col = str(spec[4]) if len(spec) > 4 and spec[4] is not None else (C.GOLD_LIGHT if col == C.GOLD else C.CREAM)
        safe_col = _ui_color(col, bg)
        lbl = fit_arabic_text(
            lbl_txt, max_width=lbl_w, size=int(label_size), color=C.CREAM, bg=bg,
            max_lines=1, aligned_edge=RIGHT, strict_single_line=True, weight="NORMAL",
        )
        lbl.move_to([x_right - float(lbl.width) / 2.0, 0.0, 0.0])
        tr = (
            track_factory(bar_w, bar_height)
            if callable(track_factory)
            else rtl_bar_track(bar_w, bar_height, corner_radius=corner_radius, bg=bg)
        ).move_to([track_center_x, 0.0, 0.0])
        clamped = max(0.0, min(1.0, frac))
        fl = RoundedRectangle(
            corner_radius=corner_radius, width=max(0.24, bar_w * clamped), height=bar_height,
            fill_color=safe_col, fill_opacity=0.95, stroke_width=0,
        ).align_to(tr, RIGHT).match_y(tr)
        bar_grp = VGroup(tr, fl)
        parts = [lbl, bar_grp]
        tg = None
        if tag_txt and tag_w > 0:
            tg = fit_arabic_text(
                tag_txt, max_width=tag_w, size=int(tag_size), color=tag_col, bg=bg,
                max_lines=1, strict_single_line=True, weight="NORMAL",
            )
            tg.move_to([tag_center_x, 0.0, 0.0])
            parts.append(tg)
        row_v = VGroup(*parts)
        row_v.label_mob, row_v.track, row_v.fill, row_v.bar_grp, row_v.tag_mob = lbl, tr, fl, bar_grp, tg
        row_mobs.append(row_v)
        tracks.append(tr)
        fills.append(fl)
        labels.append(lbl)
        tags.append(tg)
        bars.append(bar_grp)

    table = VGroup(*row_mobs).arrange(DOWN, buff=float(row_buff), aligned_edge=RIGHT)
    # Re-pin every track & fill X identically after vertical arrange
    ref_rx = float(tracks[0].get_right()[0])
    for r, tr in zip(row_mobs, tracks):
        dx = ref_rx - float(tr.get_right()[0])
        if abs(dx) > 1e-6:
            r.bar_grp.shift(RIGHT * dx)
    table.rows, table.tracks, table.fills, table.labels, table.tags, table.bars = row_mobs, tracks, fills, labels, tags, bars
    return table


@dataclass(frozen=True)
class TowerSpec:
    """Typed configuration spec for ``towers_3d_rtl``."""

    max_value: float | None = None
    max_height: float = 2.48
    min_height: float = 0.24
    tower_width: float = 0.68
    tower_depth: float = 0.38
    buff: float = 0.38
    plinth_color: str = C.GOLD
    plinth_width: float | None = None
    plinth_height: float = 0.14
    plinth_depth: float = 0.44
    tilt_deg: tuple[float, float] = (16, 0)
    label_size: int = 38
    label_scale: float = 0.80
    label_weight: str = "Regular"
    label_max_width: float | None = None
    label_is_arabic: bool = False
    show_trend_arrow: bool = False
    trend_color: str | None = None
    bg: str = C.BG


def towers_3d_rtl(
    items,
    *,
    spec: TowerSpec | None = None,
    max_value: float | None = None,
    max_height: float | None = None,
    plinth_color: str | None = None,
) -> VGroup:
    """Shared RTL 3D tower progression builder arranging towers right-to-left (`arrange(LEFT, ...)`)."""
    cfg = spec or TowerSpec()
    eff_max_val = cfg.max_value if max_value is None else max_value
    eff_max_h = cfg.max_height if max_height is None else max_height
    eff_plinth_color = cfg.plinth_color if plinth_color is None else plinth_color

    specs = list(items)
    if not specs:
        raise ValueError("towers_3d_rtl requires at least one tower item")
    parsed = []
    for idx, sp in enumerate(specs):
        if isinstance(sp, dict):
            val = float(sp["value"])
            lbl = str(sp.get("label", ""))
            col = str(sp.get("color", _DEFAULT_SERIES_PALETTE[idx % len(_DEFAULT_SERIES_PALETTE)]))
            lcol = str(sp.get("label_color", col))
            tw = float(sp.get("width", cfg.tower_width))
            fop = float(sp.get("fill_opacity", 0.94))
            lsc = float(sp.get("label_scale", cfg.label_scale))
            lsize = int(sp.get("label_size", cfg.label_size))
        else:
            val = float(sp[0])
            lbl = str(sp[1])
            col = str(sp[2])
            lcol = str(sp[3]) if len(sp) > 3 and sp[3] is not None else col
            tw = float(sp[4]) if len(sp) > 4 and sp[4] is not None else float(cfg.tower_width)
            fop = float(sp[5]) if len(sp) > 5 and sp[5] is not None else 0.94
            lsc = float(cfg.label_scale)
            lsize = int(cfg.label_size)
        parsed.append((val, lbl, col, lcol, tw, fop, lsc, lsize))

    scale_max = float(eff_max_val) if eff_max_val is not None else max((p[0] for p in parsed), default=1.0)
    scale_max = max(scale_max, 1e-6)
    tower_mobs = []
    for val, _lbl, col, _lcol, tw, fop, _lsc, _lsize in parsed:
        ratio = max(0.0, val / scale_max)
        h = max(float(cfg.min_height), float(eff_max_h) * ratio)
        tower_mobs.append(
            tower_3d(
                height=h,
                width=tw,
                depth=float(cfg.tower_depth),
                color=_ui_color(col, cfg.bg),
                fill_opacity=fop,
                tilt_deg=cfg.tilt_deg,
                bg=cfg.bg,
            )
        )
    towers = VGroup(*tower_mobs).arrange(LEFT, buff=float(cfg.buff), aligned_edge=DOWN)
    eff_plinth_w = float(cfg.plinth_width) if cfg.plinth_width is not None else max(2.80, float(towers.width) + 0.56)
    safe_plinth_col = _ui_color(eff_plinth_color, cfg.bg)
    plinth = plinth_3d(
        width=eff_plinth_w,
        color=safe_plinth_col,
        height=float(cfg.plinth_height),
        depth=float(cfg.plinth_depth),
        fill_opacity=0.86,
        tilt_deg=cfg.tilt_deg,
        bg=cfg.bg,
    ).next_to(towers, DOWN, buff=0.04)

    label_mobs = []
    for t_mob, (_val, lbl, _col, lcol, tw, _fop, lsc, lsize) in zip(tower_mobs, parsed):
        if not lbl:
            continue
        if cfg.label_is_arabic:
            mw = float(cfg.label_max_width) if cfg.label_max_width is not None else max(1.30, tw + float(cfg.buff) * 0.72)
            lm = fit_arabic_text(
                lbl,
                max_width=mw,
                size=lsize,
                color=_text_color(lcol, cfg.bg),
                bg=cfg.bg,
                max_lines=1,
                aligned_edge=ORIGIN,
                strict_single_line=True,
                weight=cfg.label_weight,
            )
        else:
            lm = bignum(lbl, size=lsize, color=_text_color(lcol, cfg.bg), bg=cfg.bg)
            if abs(lsc - 1.0) > 1e-4:
                scale_with_font_tracking(lm, lsc, base_font_size=lsize)
        lm.next_to(t_mob, UP, buff=0.12)
        label_mobs.append(lm)

    parts = [plinth, towers, *label_mobs]
    trend = None
    if cfg.show_trend_arrow and len(tower_mobs) >= 2:
        t_col = _ui_color(cfg.trend_color or eff_plinth_color, cfg.bg)
        start_anchor = label_mobs[0] if len(label_mobs) == len(tower_mobs) else tower_mobs[0]
        end_anchor = label_mobs[-1] if len(label_mobs) == len(tower_mobs) else tower_mobs[-1]
        trend = Arrow(
            start_anchor.get_top() + UP * 0.34,
            end_anchor.get_top() + UP * 0.38,
            color=t_col,
            buff=0.04,
            stroke_width=2.8,
            max_tip_length_to_length_ratio=0.14,
        )
        parts.append(trend)

    stage = VGroup(*parts)
    stage.towers = towers
    stage.plinth = plinth
    stage.base_plinth = plinth
    stage.labels = VGroup(*label_mobs)
    stage.trend = trend
    return stage


__all__ = [
    "radial_gauge_3d",
    "rtl_bar_track",
    "progress_bar_rtl",
    "timeline_nodes_rtl",
    "fixed_slot_timeline_rtl",
    "aligned_meter_table_rtl",
    "TowerSpec",
    "towers_3d_rtl",
    "bar_chart_rtl",
    "gauge_rtl",
    "GaugeSpec",
    "speedometer_gauge",
    "animate_speedometer_gauge",
]
