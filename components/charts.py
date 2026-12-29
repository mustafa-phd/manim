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

import math

import numpy as np
from manim import (
    DOWN,
    LEFT,
    RIGHT,
    UP,
    AnnularSector,
    Circle,
    Cylinder,
    Group,
    Line,
    Line3D,
    Polygon,
    Prism,
    Sphere,
    UpdateFromAlphaFunc,
    ValueTracker,
    VGroup,
    VMobject,
)

from components.arabic import ar as _ar_core
from components.badges import _dark_ui_opacity, big, bignum, fit_arabic_text, pct_num
from components.layout import LayoutOverflowError, fit as _fit_mob, uniform_fit as _uniform_fit
from components.three_d import _DARK_GAUGE_TRACK, _apply_level_tilt, frame_3d_safe, radial_gauge_3d
from components.tokens import (
    C,
    EASE,
    MIN_FONT_SIZE,
    SIZE,
    enforce_typography_hierarchy,
    ensure_contrast,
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
                color=label_fg, bg=bg, max_lines=2, aligned_edge=RIGHT,
                weight=label_weight,
            )
        )
    if not text_parts:
        return None
    if aligned_edge is not None:
        return VGroup(*text_parts).arrange(DOWN, buff=buff, aligned_edge=aligned_edge)
    return VGroup(*text_parts).arrange(DOWN, buff=buff)


def rtl_timeline_3d(
    milestones,
    width=10.4,
    pillar_height=0.92,
    depth=0.32,
    accent=C.GOLD,
    track_color=C.TRACK,
    label_size=SIZE.body,
    tag_size=40,
    label_weight="Regular",
    tilt_deg=None,
):
    """True-3D RTL horizontal timeline with extruded Prism track rail, Cylinder
    pillars, Sphere milestone nodes, Line3D connectors, and WCAG-verified Arabic labels.

    `milestones` may contain `(tag, label)` tuples, dicts with `tag`/`label`/`color`,
    or plain strings. Index 0 is placed rightmost (RTL chronological reading).
    """
    if not milestones:
        raise ValueError("rtl_timeline_3d requires at least one milestone")

    n = len(milestones)
    safe_track = _ui_color(track_color, C.BG)
    safe_border = _ui_color(C.BORDER, C.BG)
    safe_tag_pt, safe_label_pt = enforce_typography_hierarchy(tag_size, label_size, min_step=6)
    label_fg = _text_color(C.CREAM, C.BG)

    rail = Prism(dimensions=[width, 0.10, depth], fill_color=safe_track, fill_opacity=1.0, stroke_width=0)
    rail_trim = Prism(
        dimensions=[width * 0.98, 0.03, depth * 1.06],
        fill_color=_ui_color(accent, C.BG), fill_opacity=1.0, stroke_width=0,
    ).move_to([0.0, 0.05, 0.0])
    rail_grp = VGroup(rail, rail_trim)

    pillars_grp, nodes_grp, connectors_grp, labels_grp = VGroup(), VGroup(), VGroup(), VGroup()
    usable_w = max(2.0, min(width - 1.4, 2.0 * 5.69 - 3.8))
    xs = [0.0] if n == 1 else [usable_w / 2.0 - i * (usable_w / (n - 1)) for i in range(n)]
    step_w = usable_w / max(1, n - 1) if n > 1 else usable_w
    max_lbl_w = max(2.6, min((step_w * 2.0 * 0.92) if n >= 3 else (step_w * 0.90), 5.0))
    compact = float(pillar_height) <= 0.25

    parsed_items, label_mobs = [], []
    for tag_txt, lbl_txt, node_col in _parse_timeline_items(milestones):
        lbl_grp = _build_timeline_label(
            tag_txt, lbl_txt, node_col,
            max_width=max_lbl_w, tag_size=safe_tag_pt, label_size=safe_label_pt,
            label_fg=label_fg, label_weight=label_weight,
            buff=0.06 if compact else 0.10, bg=C.BG,
        )
        if lbl_grp is not None:
            label_mobs.append(lbl_grp)
        parsed_items.append((node_col, lbl_grp))

    if label_mobs:
        _uniform_fit(label_mobs, max_width=max_lbl_w, min_font_size=MIN_FONT_SIZE)
    max_lbl_h = max((g.height for g in label_mobs), default=0.0)
    # In compact mode, offset milestone Spheres onto sleek stems clear of the rail centerline
    # so animated rail_packets and node_halos never collide with or crowd Cylinder/Sphere/Line3D nodes.
    eff_pillar_h = max(0.28, float(pillar_height)) if compact else max(0.32, min(float(pillar_height), 3.16 - 0.56 - max_lbl_h))
    node_radius, lbl_buff = (0.12, 0.22) if compact else (0.14, 0.22)

    label_specs = []
    for i, (node_col, lbl_grp) in enumerate(parsed_items):
        safe_node_col = _ui_color(node_col, C.BG)
        x = xs[i]
        above = (i % 2 == 0)
        sign = 1.0 if above else -1.0
        p_rad = 0.045 if compact else 0.052
        p_y = sign * (eff_pillar_h / 2.0 + 0.08)
        node_pos = np.array([x, sign * (eff_pillar_h + (0.08 if compact else 0.14)), 0.0])

        pillars_grp.add(
            Cylinder(
                radius=p_rad, height=eff_pillar_h, direction=UP, resolution=(1, 14),
                fill_color=safe_node_col, fill_opacity=_dark_ui_opacity(safe_node_col, 0.92),
                checkerboard_colors=[safe_node_col, safe_node_col], stroke_width=0,
            ).move_to([x, p_y, 0.0])
        )
        node = Sphere(
            radius=node_radius, resolution=(10, 18),
            fill_color=safe_node_col, fill_opacity=_dark_ui_opacity(safe_node_col, 0.98),
            checkerboard_colors=[safe_node_col, safe_node_col], stroke_width=0,
        ).move_to(node_pos)
        nodes_grp.add(node)
        conn_start = np.array([x, sign * 0.08, 0.0]) if compact else np.array([x, 0.0, 0.0])
        connectors_grp.add(Line3D(start=conn_start, end=node_pos, thickness=0.018, color=safe_border))
        if lbl_grp is not None:
            label_specs.append((node, above, lbl_grp))

    geom_grp = VGroup(rail_grp, connectors_grp, pillars_grp, nodes_grp)
    geom_grp.move_to([0.0, 0.0, 0.0])
    _apply_level_tilt(geom_grp, tilt_deg)

    if label_specs:
        front_z = geom_grp.get_z() + geom_grp.depth / 2.0 + 0.08
        for node, above, lbl_grp in label_specs:
            y_pos = (node.get_top()[1] + lbl_buff + lbl_grp.height / 2.0) if above else (node.get_bottom()[1] - lbl_buff - lbl_grp.height / 2.0)
            lbl_grp.move_to([node.get_center()[0], y_pos, front_z])
            if lbl_grp.get_right()[0] > 5.65:
                lbl_grp.shift(LEFT * (lbl_grp.get_right()[0] - 5.65))
            elif lbl_grp.get_left()[0] < -5.65:
                lbl_grp.shift(RIGHT * (-5.65 - lbl_grp.get_left()[0]))
            labels_grp.add(lbl_grp)

    timeline = VGroup(rail_grp, connectors_grp, pillars_grp, nodes_grp, labels_grp)
    timeline.move_to([0.0, 0.0, 0.0])
    frame_3d_safe(timeline)
    timeline.rail, timeline.pillars, timeline.nodes = rail_grp, pillars_grp, nodes_grp
    timeline.connectors, timeline.labels = connectors_grp, labels_grp
    return timeline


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
        )
    base_pt = float(MIN_FONT_SIZE)
    target_pt = max(20.0, float(size))
    mob = _ar_core(str(text).strip(), size=max(base_pt, target_pt), color=lbl_fg, weight=eff_weight)
    if target_pt < base_pt:
        mob.scale(target_pt / base_pt)
        mob._effective_font_size = target_pt
    if max_width and float(max_width) > 0 and float(mob.width) > float(max_width):
        fit_scale = float(max_width) / float(mob.width)
        mob.scale(fit_scale)
        mob._effective_font_size = float(getattr(mob, "_effective_font_size", target_pt)) * fit_scale
    return mob


def progress_bar_rtl(
    label,
    frac,
    *,
    value_text=None,
    is_percent=False,
    color=C.GOLD,
    track_color=C.TRACK_DARK,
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
    """True-3D RTL progress bar built on crisp sleek dark-mode matte Prisms growing right-to-left.

    Enforces `value_size > label_size` so the key metric readout is always visibly larger than
    the secondary bar label, while defaulting `value_weight="NORMAL"` and `label_weight="Regular"`
    so indicator numbers and labels stay refined and crisp relative to BOLD shot/section titles.
    """
    clamped = max(0.0, min(1.0, float(frac)))
    eff_label_weight = "Regular" if label_weight is None else label_weight
    eff_val_weight = "NORMAL" if value_weight is None else value_weight
    use_secondary_lbl = float(label_size) < float(MIN_FONT_SIZE)
    if use_secondary_lbl:
        lbl_pt = max(20, int(label_size))
        val_pt = max(MIN_FONT_SIZE, int(value_size)) if value_size is not None else max(MIN_FONT_SIZE + 8, lbl_pt + 10)
    else:
        raw_val_pt = max(42, int(round(int(label_size) * 1.18))) if value_size is None else value_size
        val_pt, lbl_pt = enforce_typography_hierarchy(raw_val_pt, label_size, min_step=6)
    safe_track = C.TRACK_DARK if str(track_color).upper() == C.TRACK.upper() else str(track_color)
    safe_fill = _ui_color(color, bg)
    eff_lbl_color = C.CREAM if label_color is None else label_color
    val_fg = _text_color(color, bg)

    val_mob = None
    val_reserve = 0.0
    if value_text is not None:
        v_str = str(value_text).strip()
        use_pct = is_percent or _has_percent(v_str)
        has_arabic = any("\u0600" <= ch <= "\u06ff" for ch in v_str)
        if use_pct:
            val_mob = pct_num(v_str, size=val_pt, color=val_fg, bg=bg, weight=eff_val_weight)
        elif has_arabic:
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
        str(label),
        max_width=lbl_max_w,
        size=lbl_pt,
        color=eff_lbl_color,
        weight=eff_label_weight,
        bg=bg,
        max_lines=1,
        strict_single_line=True,
    )
    eff_w = max(float(width), float(lbl.width) + val_reserve)
    bar_h = max(0.07, float(height))
    bar_d = max(0.06, float(depth))

    track_op = 0.96
    fill_op = 1.0 if tilt_deg else _dark_ui_opacity(safe_fill, 0.98, bg=bg)

    track = Prism(
        dimensions=[eff_w, bar_h, bar_d * 0.72],
        fill_color=safe_track,
        fill_opacity=track_op,
        stroke_width=0,
    )
    track.set_shade_in_3d(False)
    if clamped <= 1e-4:
        fill = VGroup()
        bar_grp = VGroup(track)
    else:
        fill_w = max(0.06, eff_w * clamped)
        fill = Prism(
            dimensions=[fill_w, bar_h * 0.96, bar_d],
            fill_color=safe_fill,
            fill_opacity=fill_op,
            stroke_width=0,
        )
        fill.set_shade_in_3d(False)
        fill.align_to(track, RIGHT).set_y(track.get_center()[1])
        bar_grp = VGroup(track, fill)
    _apply_level_tilt(bar_grp, tilt_deg)

    front_z = bar_grp.get_z() + bar_grp.depth / 2.0 + 0.06
    header_y = bar_grp.get_top()[1] + 0.14 + lbl.height / 2.0
    lbl.move_to([track.get_right()[0] - lbl.width / 2.0, header_y, front_z])

    parts = [bar_grp, lbl]
    if val_mob is not None:
        val_mob.move_to([
            track.get_left()[0] + val_mob.width / 2.0,
            bar_grp.get_top()[1] + 0.14 + val_mob.height / 2.0,
            front_z,
        ])
        parts.append(val_mob)

    grp = Group(*parts)
    grp._is_3d = True
    grp.track = track
    grp.fill = fill
    grp.label_mob = lbl
    grp.value_mob = val_mob
    return grp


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
    """True-3D RTL timeline nodes (vertical or horizontal) on unstroked 3D primitives.

    - `orientation="horizontal"`: delegates to `rtl_timeline_3d` (Prism rail, Cylinder pillars,
      Sphere nodes, Line3D connectors, right-to-left milestones).
    - `orientation="vertical"`: upright extruded 3D Prism vertical spine passing cleanly through
      every Sphere node center on the RIGHT (zero independent rail tilt skew), with right-aligned
      tag & label flowing LEFT.
    """
    if not items:
        raise ValueError("timeline_nodes_rtl requires at least one item")

    safe_rail = _ui_color(rail_color, bg)
    safe_tag_pt, safe_lbl_pt = enforce_typography_hierarchy(tag_size, label_size, min_step=6)
    lbl_fg = _text_color(C.CREAM, bg)

    parsed = [(tag, lbl, _ui_color(col, bg)) for tag, lbl, col in _parse_timeline_items(items, default_accent=accent)]

    if orientation == "horizontal":
        milestones = [{"tag": tag, "label": label, "color": col} for tag, label, col in parsed]
        tl3d = rtl_timeline_3d(
            milestones, width=float(width), pillar_height=0.20, depth=max(0.18, float(depth)),
            accent=accent, track_color=rail_color, label_size=safe_lbl_pt, tag_size=safe_tag_pt,
            label_weight=label_weight, tilt_deg=tilt_deg,
        )
        bundled_nodes = VGroup(
            *[VGroup(p, c, s) for p, c, s in zip(tl3d.pillars.submobjects, tl3d.connectors.submobjects, tl3d.nodes.submobjects)]
        )
        tl = VGroup(tl3d.rail, bundled_nodes, tl3d.labels)
        tl._is_3d = True
        tl.rail, tl.nodes, tl.labels = tl3d.rail, bundled_nodes, tl3d.labels
        tl.pillars, tl.connectors = tl3d.pillars, tl3d.connectors
        return tl

    rows, node_mobs = [], []
    text_max_w = max(2.4, float(max_item_width) - 0.85)
    rail_d = max(0.14, float(depth))

    for tag, label, col in parsed:
        node = Sphere(
            radius=0.14, resolution=(10, 18),
            fill_color=col, fill_opacity=_dark_ui_opacity(col, 0.98, bg=bg),
            checkerboard_colors=[col, col], stroke_width=0,
        )
        txt = _build_timeline_label(
            tag, label, col,
            max_width=text_max_w, tag_size=safe_tag_pt, label_size=safe_lbl_pt,
            label_fg=lbl_fg, label_weight=label_weight, buff=0.10, bg=bg, aligned_edge=RIGHT,
        ) or VGroup()
        txt.next_to(node, LEFT, buff=0.32)
        node.set_y(txt.submobjects[0].get_center()[1] if txt.submobjects else txt.get_center()[1])
        txt.set_z(rail_d * 0.65)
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

    if len(node_mobs) >= 2:
        top_y = float(node_mobs[0].get_center()[1])
        bot_y = float(node_mobs[-1].get_center()[1])
        rail_h = max(0.20, abs(top_y - bot_y))
        # Keep vertical Prism spine strictly upright along x=rail_x through all Sphere centers
        # (never call _apply_level_tilt on a vertical rail independently of its nodes).
        rail = Prism(
            dimensions=[0.07, rail_h, rail_d * 0.60],
            fill_color=safe_rail,
            fill_opacity=_dark_ui_opacity(safe_rail, 0.88, bg=bg),
            stroke_width=0,
        ).move_to([rail_x, (top_y + bot_y) / 2.0, -rail_d * 0.25])
    else:
        rail = VGroup()

    tl = VGroup(rail, stack)
    tl._is_3d = True
    tl.rail = rail
    tl.nodes = VGroup(*node_mobs)
    tl.rows = rows
    tl.labels = VGroup(*[r.text_mob for r in rows])
    return tl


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
    value_weight="NORMAL",
    is_percent=False,
    show_scale_axis=False,
    track_color=C.TRACK_DARK,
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
    parsed = []
    for idx, it in enumerate(items):
        if isinstance(it, dict):
            lbl = str(it.get("label", ""))
            val = float(it.get("value", 0.0))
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

    scale_max = _resolve_bar_scale_max(
        [v for _, v, _, _ in parsed],
        max_value=max_value,
        is_percent=is_percent,
        show_scale_axis=show_scale_axis,
    )
    rows = [
        progress_bar_rtl(
            lbl,
            max(0.0, min(1.0, val / scale_max)),
            value_text=vtxt,
            is_percent=is_percent,
            color=col,
            track_color=track_color,
            width=width,
            height=bar_height,
            label_size=label_size,
            label_weight=label_weight,
            label_color=label_color,
            label_max_width=label_max_width,
            value_size=value_size,
            value_weight=value_weight,
            depth=depth,
            tilt_deg=tilt_deg,
            bg=bg,
        )
        for lbl, val, vtxt, col in parsed
    ]
    parts = list(rows)
    axis_mob = None
    if show_scale_axis:
        axis_fg = _text_color(C.TEXT_SOFT, bg)
        max_lbl = _format_axis_value(scale_max, is_percent)
        zero_lbl = "0%" if is_percent else "0"
        t_zero = (
            pct_num(zero_lbl, size=MIN_FONT_SIZE, color=axis_fg, bg=bg, weight="NORMAL")
            if is_percent
            else bignum(zero_lbl, size=MIN_FONT_SIZE, color=axis_fg, bg=bg, weight="NORMAL")
        )
        t_max = (
            pct_num(max_lbl, size=MIN_FONT_SIZE, color=axis_fg, bg=bg, weight="NORMAL")
            if is_percent
            else bignum(max_lbl, size=MIN_FONT_SIZE, color=axis_fg, bg=bg, weight="NORMAL")
        )
        ref_track = rows[0].track
        t_zero.move_to([ref_track.get_right()[0] - t_zero.width / 2.0, 0.0, 0.0])
        t_max.move_to([ref_track.get_left()[0] + t_max.width / 2.0, 0.0, 0.0])
        axis_mob = Group(t_max, t_zero)
        parts.append(axis_mob)

    chart = Group(*parts).arrange(DOWN, buff=row_buff, aligned_edge=RIGHT)
    chart._is_3d = True
    chart.rows = rows
    chart.scale_max = scale_max
    chart.scale_axis = axis_mob
    return chart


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
    ring_thickness = max(0.11, min(outer_r * 0.14, float(stroke_width) / 84.0))
    inner_r = max(0.45, outer_r - ring_thickness)

    g3d = radial_gauge_3d(
        frac,
        outer_radius=outer_r,
        inner_radius=inner_r,
        depth=max(0.10, float(depth)),
        color=color,
        track_color=track_color,
        center_label=None,
        subtitle=None,
        clockwise=True,
        tilt_deg=None,
    )
    ring_grp = VGroup(g3d.track, g3d.arc, g3d.core)
    _apply_level_tilt(ring_grp, tilt_deg)
    front_z = ring_grp.get_z() + ring_grp.depth / 2.0 + 0.08

    if value_text is None:
        raw_num = int(round(float(value))) if float(value).is_integer() else round(float(value), 1)
        val_str = f"{raw_num}%" if is_percent else str(raw_num)
    else:
        val_str = str(value_text)
    eff_label_weight = "Regular" if label_weight is None else label_weight
    use_secondary_lbl = float(label_size) < float(MIN_FONT_SIZE)
    if use_secondary_lbl:
        val_pt = max(MIN_FONT_SIZE, int(value_size))
        lbl_pt = max(20, int(label_size))
    else:
        val_pt, lbl_pt = enforce_typography_hierarchy(value_size, label_size, min_step=10)
    use_pct = is_percent or _has_percent(val_str)
    eff_val_weight = "NORMAL" if value_weight is None else value_weight
    val_mob = (
        pct_num(val_str, size=val_pt, color=val_fg, bg=bg, weight=eff_val_weight)
        if use_pct
        else bignum(val_str, size=val_pt, color=val_fg, bg=bg, weight=eff_val_weight)
    )
    # Tighten inner aperture clearance (<= 1.20 * inner_r width, <= 0.82 * inner_r height)
    # without an overly high 38pt clamp so 5-char strings like '43.6%' sit cleanly inside the ring.
    max_inner_w = inner_r * 1.20
    max_inner_h = inner_r * 0.82
    _fit_mob(val_mob, max_width=max_inner_w, min_font_size=MIN_FONT_SIZE)
    if float(val_mob.width) > max_inner_w and float(val_mob.width) > 1e-6:
        sc_w = max_inner_w / float(val_mob.width)
        val_mob.scale(sc_w)
        val_mob._effective_font_size = float(getattr(val_mob, "_effective_font_size", val_pt)) * sc_w
    if float(val_mob.height) > max_inner_h and float(val_mob.height) > 1e-6:
        sc_h = max_inner_h / float(val_mob.height)
        val_mob.scale(sc_h)
        val_mob._effective_font_size = float(getattr(val_mob, "_effective_font_size", val_pt)) * sc_h
    val_mob.move_to([ring_grp.get_center()[0], ring_grp.get_center()[1], front_z])

    eff_lbl_max_w = float(label_max_width) if label_max_width is not None else max(2.6, outer_r * 2.4)
    lbl_mob = _render_chart_label(
        str(label),
        max_width=eff_lbl_max_w,
        size=lbl_pt,
        color=eff_lbl_color,
        weight=eff_label_weight,
        bg=bg,
        max_lines=2,
        strict_single_line=False,
    )
    lbl_mob.next_to(ring_grp, DOWN, buff=0.26)
    lbl_mob.set_x(float(ring_grp.get_center()[0]))
    lbl_mob.set_z(front_z)

    gauge = Group(ring_grp, val_mob, lbl_mob)
    gauge._is_3d = True
    gauge.ring = ring_grp
    gauge.arc = g3d.arc
    gauge.track = g3d.track
    gauge.core = g3d.core
    gauge.value_mob = val_mob
    gauge.label_mob = lbl_mob
    return gauge


def speedometer_gauge(
    value,
    label=None,
    *,
    max_value=100.0,
    value_text=None,
    is_percent=True,
    radius=None,
    size="hero",
    arc_span_deg=210.0,
    color=C.GOLD,
    track_color=_DARK_GAUGE_TRACK,
    needle_color=C.CREAM,
    value_size=None,
    value_weight=None,
    label_size=None,
    label_weight="Regular",
    label_position="below",
    label_buff=0.28,
    show_ticks=True,
    major_ticks=5,
    minor_per_segment=1,
    bg=C.BG,
    start_at_zero=False,
):
    """Open speedometer/acceleration arc gauge (`180°–220°`, NOT a closed 360° circle)
    with dark-mode arc track, color-coded active sweep arc, perimeter tick marks,
    tapered moving needle + pivot hub, `ValueTracker` sweep support, and collision-free
    numeric readout & Arabic label.

    Supports both large `size="hero"` (e.g., right-side hero gauge) and `size="compact"`
    (e.g., stacked left-side comparison gauges).
    """
    preset = str(size or "hero").strip().lower()
    if preset == "compact":
        default_r, default_val_pt, default_lbl_pt = 1.12, 46, SIZE.body
    else:
        default_r, default_val_pt, default_lbl_pt = 1.85, 66, SIZE.body

    outer_r = float(radius) if radius is not None else float(default_r)
    arc_thickness = max(0.10, min(0.16, outer_r * 0.09))
    inner_r = max(0.45, outer_r - arc_thickness)
    hub_r = max(0.075, min(0.13, outer_r * 0.075))
    needle_len = inner_r * 0.92
    tail_len = hub_r * 0.85
    needle_half_w = max(0.024, outer_r * 0.024)

    span_deg = max(180.0, min(220.0, float(arc_span_deg)))
    start_deg = 90.0 + span_deg / 2.0
    start_rad = math.radians(start_deg)
    span_rad = math.radians(span_deg)

    max_v = max(float(max_value), 1e-6)
    target_frac = max(0.0, min(1.0, float(value) / max_v))
    init_frac = 0.0 if start_at_zero else target_frac

    safe_arc_color = _ui_color(color or C.GOLD, bg)
    safe_track = _DARK_GAUGE_TRACK if (track_color is None or str(track_color).upper() == C.TRACK.upper()) else str(track_color)
    safe_needle = ensure_contrast(needle_color or C.CREAM, bg, large=True)
    val_fg = _text_color(safe_arc_color, bg, large=True)
    lbl_fg = _text_color(C.CREAM, bg)

    # Dark-mode open arc track (180°–220°, never a closed 360° circle)
    track_arc = AnnularSector(
        inner_radius=inner_r,
        outer_radius=outer_r,
        angle=-span_rad,
        start_angle=start_rad,
        fill_color=safe_track,
        fill_opacity=0.94,
        stroke_color=C.BORDER,
        stroke_width=1.1,
        stroke_opacity=0.55,
    )

    def _build_active_arc(frac: float, center: np.ndarray, scale_f: float) -> VMobject:
        clamped = max(0.0, min(1.0, float(frac)))
        if clamped <= 1e-4:
            return VMobject()
        arc = AnnularSector(
            inner_radius=inner_r * scale_f,
            outer_radius=outer_r * scale_f,
            angle=-clamped * span_rad,
            start_angle=start_rad,
            fill_color=safe_arc_color,
            fill_opacity=0.98,
            stroke_width=0,
        )
        arc.shift(center)
        return arc

    def _build_needle(frac: float, center: np.ndarray, scale_f: float) -> Polygon:
        clamped = max(0.0, min(1.0, float(frac)))
        theta = start_rad - clamped * span_rad
        u_dir = np.array([math.cos(theta), math.sin(theta), 0.0])
        u_perp = np.array([-math.sin(theta), math.cos(theta), 0.0])
        tip = center + u_dir * (needle_len * scale_f)
        tail = center - u_dir * (tail_len * scale_f)
        left_sh = center + u_perp * (needle_half_w * scale_f)
        right_sh = center - u_perp * (needle_half_w * scale_f)
        return Polygon(
            tip,
            left_sh,
            tail,
            right_sh,
            fill_color=safe_needle,
            fill_opacity=1.0,
            stroke_color=C.SHADOW,
            stroke_width=1.5,
        )

    # Perimeter tick marks around the open arc
    ticks_grp = VGroup()
    if show_ticks and int(major_ticks) >= 2:
        n_maj = int(major_ticks)
        n_sub = max(0, int(minor_per_segment))
        total_steps = (n_maj - 1) * (n_sub + 1)
        maj_len = max(0.11, outer_r * 0.085)
        min_len = maj_len * 0.55
        tick_gap = max(0.03, outer_r * 0.025)
        for step in range(total_steps + 1):
            frac_t = step / float(total_steps)
            theta_t = start_rad - frac_t * span_rad
            is_major = (step % (n_sub + 1) == 0)
            r0 = outer_r + tick_gap
            r1 = r0 + (maj_len if is_major else min_len)
            p0 = np.array([r0 * math.cos(theta_t), r0 * math.sin(theta_t), 0.0])
            p1 = np.array([r1 * math.cos(theta_t), r1 * math.sin(theta_t), 0.0])
            ticks_grp.add(
                Line(
                    p0,
                    p1,
                    color=C.CREAM if is_major else C.BORDER,
                    stroke_width=1.5 if is_major else 0.95,
                    stroke_opacity=0.92 if is_major else 0.65,
                )
            )

    hub_outer = Circle(
        radius=hub_r,
        fill_color=C.SURFACE_ELEVATED,
        fill_opacity=1.0,
        stroke_color=safe_arc_color,
        stroke_width=1.6,
    )
    hub_inner = Circle(
        radius=hub_r * 0.46,
        fill_color=safe_arc_color,
        fill_opacity=1.0,
        stroke_width=0,
    )
    hub_grp = VGroup(hub_outer, hub_inner)
    base_hub_w = max(float(hub_outer.width), 1e-6)

    origin_pt = np.array([0.0, 0.0, 0.0])
    active_arc = _build_active_arc(init_frac, origin_pt, 1.0)
    needle = _build_needle(init_frac, origin_pt, 1.0)

    # Readout & Arabic label placed cleanly in the open bottom zone (guaranteed zero collision)
    if value_text is None:
        raw_num = int(round(float(value))) if float(value).is_integer() else round(float(value), 1)
        val_str = f"{raw_num}%" if is_percent else str(raw_num)
    else:
        val_str = str(value_text)
    use_pct = is_percent or _has_percent(val_str)
    val_pt, lbl_pt = enforce_typography_hierarchy(
        value_size if value_size is not None else default_val_pt,
        label_size if label_size is not None else default_lbl_pt,
        min_step=8,
    )

    eff_val_weight = "NORMAL" if value_weight is None else value_weight
    if use_pct:
        readout = pct_num(val_str, size=val_pt, color=val_fg, bg=bg, weight=eff_val_weight)
    else:
        from components.arabic import ar_numeric_markup

        readout = ar_numeric_markup(val_str, size=val_pt, color=val_fg, enforce_min_size=False, weight=eff_val_weight)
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
        lbl_max_w = max(2.4, outer_r * 2.20) if lbl_pos != "right" else max(2.2, outer_r * 2.10)
        eff_label_weight = "Regular" if label_weight is None else label_weight
        lbl_mob = fit_arabic_text(
            lbl_text,
            max_width=lbl_max_w,
            size=lbl_pt,
            color=lbl_fg,
            bg=bg,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=False,
            weight=eff_label_weight,
        )
        if lbl_pos == "right":
            dial_ref = Group(track_arc, ticks_grp, hub_grp, readout)
            lbl_mob.next_to(dial_ref, RIGHT, buff=float(label_buff))
            lbl_mob.set_y(float(dial_ref.get_center()[1]))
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
            lbl_pad.lint_ignore = True

    parts = [track_arc, active_arc, ticks_grp, needle, hub_grp, readout]
    if lbl_mob is not None:
        parts.append(lbl_mob)
    if lbl_pad is not None:
        parts.append(lbl_pad)
    gauge = Group(*parts)
    tracker = ValueTracker(init_frac)

    def _set_fraction(frac: float):
        clamped = max(0.0, min(1.0, float(frac)))
        center_now = hub_outer.get_center().copy()
        scale_now = float(hub_outer.width) / base_hub_w
        tracker.set_value(clamped)
        active_arc.become(_build_active_arc(clamped, center_now, scale_now))
        needle.become(_build_needle(clamped, center_now, scale_now))
        gauge.current_fraction = clamped
        gauge.needle_angle_rad = start_rad - clamped * span_rad
        return gauge

    def _set_value(val: float):
        return _set_fraction(float(val) / max_v)

    def _enable_tracker_updater():
        def _upd(_mob):
            _set_fraction(tracker.get_value())

        gauge.add_updater(_upd)
        gauge._tracker_updater = _upd
        return gauge

    gauge.track = track_arc
    gauge.arc = active_arc
    gauge.ticks = ticks_grp
    gauge.needle = needle
    gauge.hub = hub_grp
    gauge.hub_outer = hub_outer
    gauge.readout = readout
    gauge.value_mob = readout
    gauge.label_mob = lbl_mob
    gauge.tracker = tracker
    gauge.arc_span_deg = span_deg
    gauge.start_angle_rad = start_rad
    gauge.zero_angle_rad = start_rad
    gauge.span_rad = span_rad
    gauge.max_value = max_v
    gauge.target_value = float(value)
    gauge.target_fraction = target_frac
    gauge.current_fraction = init_frac
    gauge.needle_angle_rad = start_rad - init_frac * span_rad
    gauge.size_preset = preset
    gauge.set_fraction = _set_fraction
    gauge.set_value = _set_value
    gauge.enable_tracker_updater = _enable_tracker_updater
    return gauge


def animate_speedometer_gauge(
    gauge,
    target_value: float | None = None,
    *,
    start_value: float = 0.0,
    run_time: float = 1.4,
    rate_func=EASE.expressive,
):
    """Return a smooth Manim animation sweeping `speedometer_gauge` needle & active arc from
    `start_value` (default 0) to `target_value` (default `gauge.target_value`)."""
    max_v = max(float(getattr(gauge, "max_value", 100.0)), 1e-6)
    s_frac = max(0.0, min(1.0, float(start_value) / max_v))
    t_val = float(getattr(gauge, "target_value", max_v)) if target_value is None else float(target_value)
    t_frac = max(0.0, min(1.0, t_val / max_v))
    gauge.set_fraction(s_frac)

    def _sweep(mob, alpha: float):
        mob.set_fraction(s_frac + (t_frac - s_frac) * float(alpha))

    return UpdateFromAlphaFunc(gauge, _sweep, run_time=float(run_time), rate_func=rate_func)


__all__ = [
    "rtl_timeline_3d",
    "radial_gauge_3d",
    "progress_bar_rtl",
    "timeline_nodes_rtl",
    "bar_chart_rtl",
    "gauge_rtl",
    "speedometer_gauge",
    "animate_speedometer_gauge",
]
