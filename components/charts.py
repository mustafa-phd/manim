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

import numpy as np
from manim import DOWN, LEFT, RIGHT, UP, Cylinder, Group, Line3D, Prism, Sphere, VGroup

from components.badges import _dark_ui_opacity, big, bignum, fit_arabic_text, pct_num
from components.layout import fit as _fit_mob, uniform_fit as _uniform_fit
from components.three_d import _apply_level_tilt, frame_3d_safe, radial_gauge_3d
from components.tokens import (
    C,
    MIN_FONT_SIZE,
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


def rtl_timeline_3d(
    milestones,
    width=10.4,
    pillar_height=0.92,
    depth=0.32,
    accent=C.GOLD,
    track_color=C.TRACK,
    label_size=38,
    tag_size=40,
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
    safe_label_pt = max(MIN_FONT_SIZE, int(label_size))
    safe_tag_pt = max(MIN_FONT_SIZE, int(tag_size))
    label_fg = _text_color(C.CREAM, C.BG)

    rail = Prism(
        dimensions=[width, 0.16, depth],
        fill_color=safe_track,
        fill_opacity=1.0,
        stroke_width=0,
    )
    rail_trim = Prism(
        dimensions=[width * 0.98, 0.04, depth * 1.06],
        fill_color=_ui_color(accent, C.BG),
        fill_opacity=1.0,
        stroke_width=0,
    ).move_to([0.0, 0.08, 0.0])
    rail_grp = VGroup(rail, rail_trim)

    pillars_grp = VGroup()
    nodes_grp = VGroup()
    connectors_grp = VGroup()
    labels_grp = VGroup()

    usable_w = max(2.0, min(width - 1.4, 2.0 * 5.69 - 3.8))
    xs = (
        [0.0]
        if n == 1
        else [usable_w / 2.0 - i * (usable_w / (n - 1)) for i in range(n)]
    )
    step_w = usable_w / max(1, n - 1) if n > 1 else usable_w

    same_side_span = (step_w * 2.0 * 0.92) if n >= 3 else (step_w * 0.90)
    max_lbl_w = max(2.6, min(same_side_span, 5.0))

    compact = float(pillar_height) <= 0.25
    parsed_items = []
    label_mobs = []
    for i, item in enumerate(milestones):
        if isinstance(item, dict):
            tag_txt = item.get("tag")
            lbl_txt = item.get("label", "")
            node_col = item.get("color", _DEFAULT_SERIES_PALETTE[i % len(_DEFAULT_SERIES_PALETTE)])
        elif isinstance(item, (tuple, list)):
            tag_txt = item[0] if len(item) > 0 else None
            lbl_txt = item[1] if len(item) > 1 else ""
            node_col = item[2] if len(item) > 2 else _DEFAULT_SERIES_PALETTE[i % len(_DEFAULT_SERIES_PALETTE)]
        else:
            tag_txt = None
            lbl_txt = str(item)
            node_col = _DEFAULT_SERIES_PALETTE[i % len(_DEFAULT_SERIES_PALETTE)]

        text_parts = []
        if tag_txt is not None and str(tag_txt).strip():
            tag_str = str(tag_txt).strip()
            tag_fg = _text_color(node_col, C.BG)
            if all(ch.isdigit() or ch in ".-/%٪+ " for ch in tag_str):
                text_parts.append(bignum(tag_str, size=safe_tag_pt, color=tag_fg))
            else:
                text_parts.append(
                    fit_arabic_text(
                        tag_str,
                        max_width=max_lbl_w,
                        size=safe_tag_pt,
                        color=tag_fg,
                        max_lines=1,
                        aligned_edge=RIGHT,
                    )
                )
        if lbl_txt:
            text_parts.append(
                fit_arabic_text(
                    str(lbl_txt),
                    max_width=max_lbl_w,
                    size=safe_label_pt,
                    color=label_fg,
                    max_lines=2,
                )
            )
        lbl_grp = VGroup(*text_parts).arrange(DOWN, buff=0.05 if compact else 0.10) if text_parts else None
        if lbl_grp is not None:
            label_mobs.append(lbl_grp)
        parsed_items.append((node_col, lbl_grp))

    if label_mobs:
        _uniform_fit(label_mobs, max_width=max_lbl_w, min_font_size=MIN_FONT_SIZE)
    max_lbl_h = max((g.height for g in label_mobs), default=0.0)
    eff_pillar_h = (
        max(0.08, float(pillar_height))
        if compact
        else max(0.32, min(float(pillar_height), 3.16 - 0.56 - max_lbl_h))
    )
    node_radius = 0.17 if compact else 0.19
    lbl_buff = 0.14 if compact else 0.22

    label_specs = []
    for i, (node_col, lbl_grp) in enumerate(parsed_items):
        safe_node_col = _ui_color(node_col, C.BG)
        x = xs[i]
        above = (i % 2 == 0)
        sign = 1.0 if above else -1.0

        if compact:
            pillar = Cylinder(
                radius=0.11,
                height=eff_pillar_h,
                direction=UP,
                resolution=(1, 14),
                fill_color=safe_node_col,
                fill_opacity=_dark_ui_opacity(safe_node_col, 0.92),
                checkerboard_colors=[safe_node_col, safe_node_col],
                stroke_width=0,
            ).move_to([x, 0.0, 0.0])
            node_pos = np.array([x, 0.0, 0.0])
        else:
            pillar = Cylinder(
                radius=0.075,
                height=eff_pillar_h,
                direction=UP,
                resolution=(1, 14),
                fill_color=safe_node_col,
                fill_opacity=_dark_ui_opacity(safe_node_col, 0.92),
                checkerboard_colors=[safe_node_col, safe_node_col],
                stroke_width=0,
            ).move_to([x, sign * (eff_pillar_h / 2.0 + 0.08), 0.0])
            node_pos = np.array([x, sign * (eff_pillar_h + 0.14), 0.0])
        pillars_grp.add(pillar)

        node = Sphere(
            radius=node_radius,
            resolution=(10, 18),
            fill_color=safe_node_col,
            fill_opacity=_dark_ui_opacity(safe_node_col, 0.98),
            checkerboard_colors=[safe_node_col, safe_node_col],
            stroke_width=0,
        ).move_to(node_pos)
        nodes_grp.add(node)

        conn_end = np.array([x, sign * node_radius, 0.0]) if compact else node_pos
        conn = Line3D(
            start=np.array([x, 0.0, 0.0]),
            end=conn_end,
            thickness=0.026,
            color=safe_border,
        )
        connectors_grp.add(conn)

        if lbl_grp is not None:
            label_specs.append((node, above, lbl_grp))

    # Apply level-preserving 3D pitch FIRST so base rail stays horizontal and labels clear post-tilt nodes
    geom_grp = VGroup(rail_grp, connectors_grp, pillars_grp, nodes_grp)
    geom_grp.move_to([0.0, 0.0, 0.0])
    _apply_level_tilt(geom_grp, tilt_deg)

    if label_specs:
        front_z = geom_grp.get_z() + geom_grp.depth / 2.0 + 0.08
        for node, above, lbl_grp in label_specs:
            if above:
                y_pos = node.get_top()[1] + lbl_buff + lbl_grp.height / 2.0
            else:
                y_pos = node.get_bottom()[1] - lbl_buff - lbl_grp.height / 2.0
            lbl_grp.move_to([node.get_center()[0], y_pos, front_z])
            if lbl_grp.get_right()[0] > 5.65:
                lbl_grp.shift(LEFT * (lbl_grp.get_right()[0] - 5.65))
            elif lbl_grp.get_left()[0] < -5.65:
                lbl_grp.shift(RIGHT * (-5.65 - lbl_grp.get_left()[0]))
            labels_grp.add(lbl_grp)

    timeline = VGroup(rail_grp, connectors_grp, pillars_grp, nodes_grp, labels_grp)
    timeline.move_to([0.0, 0.0, 0.0])
    frame_3d_safe(timeline)

    timeline.rail = rail_grp
    timeline.pillars = pillars_grp
    timeline.nodes = nodes_grp
    timeline.connectors = connectors_grp
    timeline.labels = labels_grp
    return timeline


def progress_bar_rtl(
    label,
    frac,
    *,
    value_text=None,
    is_percent=False,
    color=C.GOLD,
    track_color=C.TRACK,
    width=6.2,
    height=0.24,
    label_size=38,
    depth=0.22,
    tilt_deg=18,
    bg=C.BG,
):
    """True-3D RTL progress bar built on unstroked level-tilted Prisms growing right-to-left."""
    clamped = max(0.01, min(1.0, float(frac)))
    safe_size = max(MIN_FONT_SIZE, int(label_size))
    safe_track = _ui_color(track_color, bg)
    safe_fill = _ui_color(color, bg)
    lbl_fg = _text_color(C.CREAM, bg)
    val_fg = _text_color(color, bg)

    val_mob = None
    val_reserve = 0.0
    if value_text is not None:
        v_str = str(value_text).strip()
        use_pct = is_percent or _has_percent(v_str)
        has_arabic = any("\u0600" <= ch <= "\u06ff" for ch in v_str)
        if use_pct:
            val_mob = pct_num(v_str, size=safe_size, color=val_fg, bg=bg)
        elif has_arabic:
            val_mob = big(v_str, size=safe_size, color=val_fg, bg=bg)
        else:
            val_mob = bignum(v_str, size=safe_size, color=val_fg, bg=bg)
        _fit_mob(val_mob, max_width=float(width) * 0.34, min_font_size=MIN_FONT_SIZE)
        val_reserve = float(val_mob.width) + 0.32

    lbl_max_w = max(1.8, float(width) - val_reserve)
    lbl = fit_arabic_text(
        str(label),
        max_width=lbl_max_w,
        size=safe_size,
        color=lbl_fg,
        bg=bg,
        max_lines=2,
        aligned_edge=RIGHT,
    )
    eff_w = max(float(width), float(lbl.width) + val_reserve)
    bar_h = max(0.16, float(height))
    bar_d = max(0.12, float(depth))

    track_op = 1.0 if tilt_deg else _dark_ui_opacity(safe_track, 0.78, bg=bg)
    fill_op = 1.0 if tilt_deg else _dark_ui_opacity(safe_fill, 0.98, bg=bg)

    track = Prism(
        dimensions=[eff_w, bar_h, bar_d * 0.72],
        fill_color=safe_track,
        fill_opacity=track_op,
        stroke_width=0,
    )
    fill_w = max(0.06, eff_w * clamped)
    fill = Prism(
        dimensions=[fill_w, bar_h * 0.96, bar_d],
        fill_color=safe_fill,
        fill_opacity=fill_op,
        stroke_width=0,
    )
    fill.align_to(track, RIGHT).set_y(track.get_center()[1])
    spec_cap = Prism(
        dimensions=[fill_w * 0.96, max(0.04, bar_h * 0.16), bar_d * 0.88],
        fill_color=C.CREAM,
        fill_opacity=_dark_ui_opacity(C.CREAM, 0.50, bg=bg),
        stroke_width=0,
    )
    spec_cap.align_to(fill, RIGHT).align_to(fill, UP)

    bar_grp = VGroup(track, fill, spec_cap)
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
    label_size=38,
    tag_size=40,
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
    safe_lbl_pt = max(MIN_FONT_SIZE, int(label_size))
    safe_tag_pt = max(MIN_FONT_SIZE, int(tag_size))
    lbl_fg = _text_color(C.CREAM, bg)

    parsed = []
    for idx, it in enumerate(items):
        if isinstance(it, dict):
            tag = it.get("tag")
            label = it.get("label", "")
            col = it.get("color", accent if idx == 0 else _DEFAULT_SERIES_PALETTE[idx % len(_DEFAULT_SERIES_PALETTE)])
        elif isinstance(it, (tuple, list)):
            tag = it[0] if len(it) > 0 else None
            label = it[1] if len(it) > 1 else ""
            col = it[2] if len(it) > 2 else (accent if idx == 0 else _DEFAULT_SERIES_PALETTE[idx % len(_DEFAULT_SERIES_PALETTE)])
        else:
            tag = None
            label = str(it)
            col = accent if idx == 0 else _DEFAULT_SERIES_PALETTE[idx % len(_DEFAULT_SERIES_PALETTE)]
        parsed.append((tag, label, _ui_color(col, bg)))

    if orientation == "horizontal":
        milestones = [
            {"tag": tag, "label": label, "color": col}
            for tag, label, col in parsed
        ]
        tl3d = rtl_timeline_3d(
            milestones,
            width=float(width),
            pillar_height=0.20,
            depth=max(0.18, float(depth)),
            accent=accent,
            track_color=rail_color,
            label_size=safe_lbl_pt,
            tag_size=safe_tag_pt,
            tilt_deg=tilt_deg,
        )
        bundled_nodes = VGroup(
            *[
                VGroup(pillar, conn, sphere)
                for pillar, conn, sphere in zip(
                    tl3d.pillars.submobjects,
                    tl3d.connectors.submobjects,
                    tl3d.nodes.submobjects,
                )
            ]
        )
        tl = VGroup(tl3d.rail, bundled_nodes, tl3d.labels)
        tl._is_3d = True
        tl.rail = tl3d.rail
        tl.nodes = bundled_nodes
        tl.labels = tl3d.labels
        tl.pillars = tl3d.pillars
        tl.connectors = tl3d.connectors
        return tl

    # Vertical 3D RTL timeline: upright Prism spine centered through every Sphere node
    rows = []
    node_mobs = []
    text_max_w = max(2.4, float(max_item_width) - 0.85)
    rail_d = max(0.14, float(depth))

    for tag, label, col in parsed:
        node = Sphere(
            radius=0.18,
            resolution=(10, 18),
            fill_color=col,
            fill_opacity=_dark_ui_opacity(col, 0.98, bg=bg),
            checkerboard_colors=[col, col],
            stroke_width=0,
        )

        t_parts = []
        if tag is not None and str(tag).strip():
            tag_str = str(tag).strip()
            tag_fg = _text_color(col, bg)
            tag_mob = (
                bignum(tag_str, size=safe_tag_pt, color=tag_fg, bg=bg)
                if all(ch.isdigit() or ch in ".-/%٪+" for ch in tag_str)
                else fit_arabic_text(
                    tag_str,
                    max_width=text_max_w,
                    size=safe_tag_pt,
                    color=tag_fg,
                    bg=bg,
                    max_lines=1,
                    aligned_edge=RIGHT,
                )
            )
            t_parts.append(tag_mob)
        if label:
            t_parts.append(
                fit_arabic_text(
                    str(label),
                    max_width=text_max_w,
                    size=safe_lbl_pt,
                    color=lbl_fg,
                    bg=bg,
                    max_lines=2,
                    aligned_edge=RIGHT,
                )
            )
        txt = VGroup(*t_parts).arrange(DOWN, buff=0.10, aligned_edge=RIGHT)
        txt.next_to(node, LEFT, buff=0.32)
        node.set_y(t_parts[0].get_center()[1] if t_parts else txt.get_center()[1])
        txt.set_z(rail_d * 0.65)

        row = VGroup(txt, node)
        row.node = node
        row.text_mob = txt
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
            dimensions=[0.10, rail_h, rail_d * 0.68],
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
    bar_height=0.26,
    row_buff=0.34,
    label_size=38,
    is_percent=False,
    show_scale_axis=False,
    track_color=C.TRACK,
    depth=0.22,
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
            vtxt = (
                f"{int(round(val))}%"
                if is_percent
                else (f"{int(val)}" if float(val).is_integer() else f"{val:.1f}")
            )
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
            max(0.01, min(1.0, val / scale_max)),
            value_text=vtxt,
            is_percent=is_percent,
            color=col,
            track_color=track_color,
            width=width,
            height=bar_height,
            label_size=label_size,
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
        max_lbl = f"{int(round(scale_max))}%" if is_percent else f"{scale_max:g}"
        zero_lbl = "0%" if is_percent else "0"
        t_zero = pct_num(zero_lbl, size=MIN_FONT_SIZE, color=axis_fg, bg=bg) if is_percent else bignum(zero_lbl, size=MIN_FONT_SIZE, color=axis_fg, bg=bg)
        t_max = pct_num(max_lbl, size=MIN_FONT_SIZE, color=axis_fg, bg=bg) if is_percent else bignum(max_lbl, size=MIN_FONT_SIZE, color=axis_fg, bg=bg)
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
    stroke_width=22.0,
    color=C.GOLD,
    track_color=C.TRACK,
    value_size=68,
    label_size=38,
    depth=0.34,
    tilt_deg=18,
    bg=C.BG,
):
    """True-3D RTL radial gauge delegated to `radial_gauge_3d` with unstroked extruded arcs,
    level-preserving pitch, BiDi-immune center readout, and right-aligned Arabic label."""
    frac = max(0.02, min(1.0, float(value) / max(float(max_value), 1e-6)))
    val_fg = _text_color(color, bg, large=True)
    lbl_fg = _text_color(C.CREAM, bg)

    outer_r = float(radius)
    ring_thickness = max(0.24, min(outer_r * 0.34, float(stroke_width) / 72.0))
    inner_r = max(0.45, outer_r - ring_thickness)

    g3d = radial_gauge_3d(
        frac,
        outer_radius=outer_r,
        inner_radius=inner_r,
        depth=max(0.18, float(depth)),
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
    use_pct = is_percent or _has_percent(val_str)
    val_mob = (
        pct_num(val_str, size=max(MIN_FONT_SIZE, int(value_size)), color=val_fg, bg=bg)
        if use_pct
        else bignum(val_str, size=max(MIN_FONT_SIZE, int(value_size)), color=val_fg, bg=bg)
    )
    _fit_mob(val_mob, max_width=inner_r * 1.65, min_font_size=MIN_FONT_SIZE)
    val_mob.move_to([ring_grp.get_center()[0], ring_grp.get_center()[1], front_z])

    lbl_mob = fit_arabic_text(
        str(label),
        max_width=max(2.6, outer_r * 2.4),
        size=max(MIN_FONT_SIZE, int(label_size)),
        color=lbl_fg,
        bg=bg,
        max_lines=2,
        aligned_edge=RIGHT,
    )
    lbl_mob.next_to(ring_grp, DOWN, buff=0.26)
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


def kpi_row_rtl(
    items,
    *,
    buff=0.40,
    max_width=11.2,
    card_width=3.5,
    opacity=0.76,
):
    """Balanced horizontal RTL row of height-equalized KPI stat badges with inline metric-unit
    lockups and uniform sibling icon badge dimensions (index 0 rightmost)."""
    from components.badges import kpi_badge
    from components.cards import equalize_card_heights
    from components.layout import rtl_row

    if not items:
        raise ValueError("kpi_row_rtl requires at least one item")
    specs = []
    for idx, it in enumerate(items):
        if isinstance(it, dict):
            specs.append({
                "value": it["value"],
                "label": it["label"],
                "unit": it.get("unit"),
                "sublabel": it.get("sublabel"),
                "is_percent": bool(it.get("is_percent", False)),
                "accent": it.get("accent", _DEFAULT_SERIES_PALETTE[idx % len(_DEFAULT_SERIES_PALETTE)]),
                "icon_name": it.get("icon_name"),
                "value_size": int(it.get("value_size", 76)),
                "label_size": int(it.get("label_size", 38)),
                "width": float(it.get("width", card_width)),
                "opacity": float(it.get("opacity", opacity)),
            })
        elif isinstance(it, (tuple, list)):
            val = it[0]
            lbl = it[1] if len(it) > 1 else ""
            acc = it[2] if len(it) > 2 else _DEFAULT_SERIES_PALETTE[idx % len(_DEFAULT_SERIES_PALETTE)]
            ic = it[3] if len(it) > 3 else None
            unit = it[4] if len(it) > 4 else None
            specs.append({
                "value": val,
                "label": lbl,
                "unit": unit,
                "sublabel": None,
                "is_percent": False,
                "accent": acc,
                "icon_name": ic,
                "value_size": 76,
                "label_size": 38,
                "width": float(card_width),
                "opacity": float(opacity),
            })
        else:
            raise ValueError(f"Unsupported kpi_row_rtl item: {it!r}")

    badges = [kpi_badge(**sp) for sp in specs]
    # Unify icon badge dimensions across sibling badges that carry icons
    icon_heights = [float(b.icon_mob.height) for b in badges if getattr(b, "icon_mob", None) is not None]
    if len(icon_heights) >= 2 and (max(icon_heights) - min(icon_heights)) > 0.03:
        uniform_ic = max(icon_heights)
        badges = [
            kpi_badge(**sp, icon_size=uniform_ic) if sp.get("icon_name") else b
            for sp, b in zip(specs, badges)
        ]

    equalize_card_heights(badges)
    row = rtl_row(*badges, buff=buff, aligned_edge=UP)
    if max_width is not None and row.width > float(max_width):
        _fit_mob(row, max_width=float(max_width), min_font_size=MIN_FONT_SIZE)
    row.badges = badges
    return row


__all__ = [
    "rtl_timeline_3d",
    "radial_gauge_3d",
    "progress_bar_rtl",
    "timeline_nodes_rtl",
    "bar_chart_rtl",
    "gauge_rtl",
    "kpi_row_rtl",
]
