"""Parameterized true-3D RTL data-visualization components (counters, bars, rings,
waffles, timelines, gauges, and stat cards) with WCAG 2.2 AA contrast compliance.

Every chart grows/reads right-to-left (0 on the right, 100 on the left) or
clockwise from 12 o'clock, built on native Manim 3D primitives and
`components/three_d.py` helpers without Tex/LTR BarChart defects.
All colors are sourced from `theme.C` semantic tokens and validated via
`theme.ensure_contrast` (>= 4.5:1 for text, >= 3.0:1 for non-text UI graphics).
"""
import math
from functools import partial

import numpy as np
from manim import (BOLD, DOWN, LEFT, OUT, RIGHT, UP, Cylinder, DecimalNumber,
                   Group, Line3D, Prism, Rectangle, Sphere, Text, VGroup)

from components.arabic import AR_FONT
from components.badges import (_dark_ui_opacity, big, bignum, fit_arabic_text,
                               pct_num)
from components.layout import fit as _fit_mob, uniform_fit as _uniform_fit
from components.three_d import (_apply_level_tilt, _apply_tilt, _extruded_arc_3d,
                                bar_chart_3d, frame_3d_safe,
                                institutional_plaque_3d, radial_gauge_3d)
from components.tokens import (C, MIN_FONT_SIZE,
                               safe_ui_opacity as _safe_ui_opacity,
                               text_color as _text_color,
                               ui_color as _ui_color)

_DEFAULT_SERIES_PALETTE = (C.GOLD, C.ACCENT, C.TEAL, C.CORAL, C.VIOLET)


class RTLDecimalCounter(DecimalNumber):
    """Right-edge anchored DecimalNumber with thousands commas (RTL growth)."""
    pass


def rtl_counter(value, size=150, color=C.GOLD, decimal_places=0,
                group_with_commas=True, height_div=95.0,
                use_font_size=False, initial_value=None):
    """Parameterized RTL counter supporting both height-scaled and font_size modes."""
    start_val = value if initial_value is None else initial_value
    safe_color = _text_color(color, C.BG, large=True)
    kw = {
        "num_decimal_places": decimal_places,
        "group_with_commas": group_with_commas,
        "mob_class": partial(Text, font=AR_FONT, weight=BOLD),
        "color": safe_color,
        "edge_to_fix": RIGHT,
    }
    if use_font_size:
        kw["font_size"] = size
    mob = RTLDecimalCounter(start_val, **kw)
    if not use_font_size:
        mob.scale_to_fit_height(size / height_div)
    mob.edge_to_fix = RIGHT
    mob._final_value = value
    mob._final = value
    if initial_value is None and not use_font_size:
        mob.set_value(value)
    return mob


def prime_counters(chunks):
    """Zero every RTL counter before it enters so 0 -> final never jumps."""
    for chunk in chunks:
        for m in chunk.get_family():
            if isinstance(m, DecimalNumber) and hasattr(m, "_final_value"):
                m.set_value(0)


def rtl_bar(frac, width=6.4, height=0.46, color=C.GOLD, track_color=C.TRACK,
            radius=0.14, depth=0.24, tilt_deg=None):
    """Single horizontal true-3D RTL progress/metric bar growing right-to-left (zero-stroke Prisms)."""
    frac = max(0.02, min(1.0, float(frac)))
    safe_track = _ui_color(track_color, C.BG)
    safe_fill = _ui_color(color, C.BG)

    track_op = 1.0 if tilt_deg else _dark_ui_opacity(safe_track, 0.84)
    fill_op = 1.0 if tilt_deg else _dark_ui_opacity(safe_fill, 0.98)
    cap_op = _dark_ui_opacity(C.CREAM, 0.55)
    track = Prism(
        dimensions=[width, height, depth * 0.72],
        fill_color=safe_track,
        fill_opacity=track_op,
        stroke_width=0,
    )
    fill_w = max(height * 0.8, width * frac)
    fill_body = Prism(
        dimensions=[fill_w, height * 0.96, depth],
        fill_color=safe_fill,
        fill_opacity=fill_op,
        stroke_width=0,
    )
    fill_body.align_to(track, RIGHT)
    spec_cap = Prism(
        dimensions=[fill_w * 0.96, max(0.05, height * 0.14), depth * 0.90],
        fill_color=C.CREAM,
        fill_opacity=cap_op,
        stroke_width=0,
    )
    spec_cap.align_to(fill_body, RIGHT).align_to(fill_body, UP)
    fill_grp = VGroup(fill_body, spec_cap)

    bar = VGroup(track, fill_grp)
    _apply_level_tilt(bar, tilt_deg)
    return bar


def _has_percent(value_text):
    s = str(value_text)
    return "%" in s or "٪" in s


def rtl_bar_row(label, frac, value_text=None, is_percent=False, color=C.GOLD,
                bar_width=5.8, bar_height=0.44, label_size=40):
    """Labeled 3D RTL horizontal bar row: label on right, 3D bar in middle, value on left."""
    safe_size = max(MIN_FONT_SIZE, int(label_size))
    label_fg = _text_color(C.CREAM, C.BG)
    val_fg = _text_color(color, C.BG)
    lbl = big(label, size=safe_size, color=label_fg)
    bar_mob = rtl_bar(frac, width=bar_width, height=bar_height, color=color)
    parts = []
    if value_text is not None:
        use_pct = is_percent or _has_percent(value_text)
        val = (
            pct_num(str(value_text), size=safe_size, color=val_fg)
            if use_pct
            else big(str(value_text), size=safe_size, color=val_fg)
        )
        parts.append(val)
    parts.extend([bar_mob, lbl])
    return Group(*parts).arrange(RIGHT, buff=0.35)


def rtl_column(frac, width=1.15, max_height=3.6, color=C.GOLD, track_color=C.TRACK,
               label=None, value_text=None, is_percent=False, label_size=38,
               depth=0.42, tilt_deg=None):
    """Vertical true-3D extruded column bar with zero-stroke Prisms and optional bottom/top labels."""
    frac = max(0.03, min(1.0, float(frac)))
    safe_size = max(MIN_FONT_SIZE, int(label_size))
    safe_track = _ui_color(track_color, C.BG)
    safe_fill = _ui_color(color, C.BG)

    track_op = 1.0 if tilt_deg else _dark_ui_opacity(safe_track, 0.68)
    fill_op = 1.0 if tilt_deg else _dark_ui_opacity(safe_fill, 0.98)
    cap_op = 1.0 if tilt_deg else _dark_ui_opacity(C.CREAM, 0.80)
    track = Prism(
        dimensions=[width, max_height, depth * 0.72],
        fill_color=safe_track,
        fill_opacity=track_op,
        stroke_width=0,
    )
    fill_h = max(0.28, max_height * frac)
    fill_body = Prism(
        dimensions=[width * 0.96, fill_h, depth],
        fill_color=safe_fill,
        fill_opacity=fill_op,
        stroke_width=0,
    )
    fill_body.align_to(track, DOWN)
    cap = Prism(
        dimensions=[width * 0.90, 0.06, depth * 0.90],
        fill_color=C.CREAM,
        fill_opacity=cap_op,
        stroke_width=0,
    )
    cap.move_to([
        fill_body.get_center()[0],
        fill_body.get_top()[1] + 0.03,
        0.0,
    ])
    bar_grp = VGroup(track, VGroup(fill_body, cap))
    # Apply level-preserving 3D pitch FIRST so value & label sit cleanly outside post-tilt caps
    _apply_level_tilt(bar_grp, tilt_deg)
    front_z = bar_grp.get_z() + bar_grp.depth / 2.0 + 0.08

    parts = []
    if value_text is not None:
        use_pct = is_percent or _has_percent(value_text)
        val_fg = _text_color(color, C.BG)
        v_mob = (
            pct_num(str(value_text), size=safe_size, color=val_fg)
            if use_pct
            else big(str(value_text), size=safe_size, color=val_fg)
        )
        v_mob.move_to([bar_grp.get_center()[0], bar_grp.get_top()[1] + 0.30 + v_mob.height / 2.0, front_z])
        parts.append(v_mob)
    parts.append(bar_grp)
    if label is not None:
        lbl_fg = _text_color(C.CREAM, C.BG)
        l_mob = big(label, size=safe_size, color=lbl_fg)
        l_mob.move_to([bar_grp.get_center()[0], bar_grp.get_bottom()[1] - 0.28 - l_mob.height / 2.0, front_z])
        parts.append(l_mob)

    return Group(*parts)


def rtl_ring(frac, outer_radius=1.35, inner_radius=0.96, color=C.GOLD,
             track_color=C.TRACK, center_label=None, depth=0.34, tilt_deg=None):
    """Clockwise true-3D extruded donut ring starting at 12 o'clock (RTL donut rule)."""
    frac = max(0.01, min(1.0, float(frac)))
    safe_track = _ui_color(track_color, C.BG)
    safe_fill = _ui_color(color, C.BG)
    sweep = -2.0 * math.pi * frac
    rem_sweep = -2.0 * math.pi * (1.0 - frac)

    track_op = _dark_ui_opacity(safe_track, 0.88)
    arc_op = _dark_ui_opacity(safe_fill, 0.98)
    if frac < 0.995:
        track = _extruded_arc_3d(
            inner_r=inner_radius,
            outer_r=outer_radius,
            depth=depth * 0.80,
            start_angle=math.pi / 2.0 + sweep,
            angle=rem_sweep,
            color=safe_track,
            resolution=(8, 24),
            opacity=track_op,
        )
    else:
        track = VGroup()

    arc = _extruded_arc_3d(
        inner_r=inner_radius - 0.015,
        outer_r=outer_radius + 0.015,
        depth=depth * 1.12,
        start_angle=math.pi / 2.0,
        angle=sweep,
        color=safe_fill,
        resolution=(8, 24),
        opacity=arc_op,
    )
    core = Cylinder(
        radius=inner_radius * 0.90,
        height=depth * 0.36,
        direction=OUT,
        resolution=(1, 20),
        fill_color=C.BG,
        fill_opacity=1.0,
        checkerboard_colors=[C.BG, C.BG],
        stroke_width=0,
    )
    grp = VGroup(track, arc, core)

    if center_label is not None:
        lbl_fg = _text_color(color, C.BG)
        lbl = pct_num(str(center_label), size=56, color=lbl_fg)
        max_inner = inner_radius * 1.55
        _fit_mob(lbl, max_width=max_inner, min_font_size=MIN_FONT_SIZE)
        lbl.move_to([0.0, 0.0, depth * 0.45])
        res = Group(grp, lbl)
        _apply_tilt(res, tilt_deg)
        return res

    _apply_tilt(grp, tilt_deg)
    return grp


def rtl_waffle(filled_count, total=100, cols=10, cell_size=0.28, buff=0.06,
               color=C.GOLD, empty_color=C.TRACK, depth=0.16, tilt_deg=None):
    """True-3D RTL waffle grid filling right-to-left, top-to-bottom with zero-stroke Prisms."""
    rows = math.ceil(total / cols)
    safe_fill = _ui_color(color, C.BG)
    safe_empty = _ui_color(empty_color, C.BG)

    filled_op = 1.0 if tilt_deg else _dark_ui_opacity(safe_fill, 0.96)
    empty_op = 1.0 if tilt_deg else _dark_ui_opacity(safe_empty, 0.72)

    grid = VGroup()
    idx = 0
    for _r in range(rows):
        row_cells = []
        for _c in range(cols):
            if idx >= total:
                break
            is_filled = idx < filled_count
            cell_d = depth if is_filled else depth * 0.55
            cell = Prism(
                dimensions=[cell_size, cell_size, cell_d],
                fill_color=safe_fill if is_filled else safe_empty,
                fill_opacity=filled_op if is_filled else empty_op,
                stroke_width=0,
            )
            row_cells.append(cell)
            idx += 1
        # Place first cell rightmost (RTL)
        row_grp = VGroup(*reversed(row_cells)).arrange(RIGHT, buff=buff)
        grid.add(row_grp)
    grid.arrange(DOWN, buff=buff, aligned_edge=RIGHT)
    _apply_level_tilt(grid, tilt_deg)
    return grid


def rtl_hbar_sweep(value, color, centre, width=8.6, height=0.66, scale=True,
                   depth=0.28):
    """True-3D RTL horizontal bar (0 at right, 100 at left, zero-stroke Prisms) returning (group, fill, fill_final)."""
    cx, cy = centre
    safe_track = _ui_color(C.TRACK, C.BG)
    safe_fill = _ui_color(color, C.BG)

    track = Prism(
        dimensions=[width, height, depth * 0.72],
        fill_color=safe_track,
        fill_opacity=_dark_ui_opacity(safe_track, 0.84),
        stroke_width=0,
    ).move_to([cx, cy, 0.0])

    fill_final = Prism(
        dimensions=[max(0.03, width * value / 100.0), height * 0.96, depth],
        fill_color=safe_fill,
        fill_opacity=1.0,
        stroke_width=0,
    )
    fill_final.align_to(track, RIGHT).set_y(cy)

    fill = Prism(
        dimensions=[0.03, height * 0.96, depth],
        fill_color=safe_fill,
        fill_opacity=1.0,
        stroke_width=0,
    )
    fill.align_to(track, RIGHT).set_y(cy)

    parts = [track]
    if scale:
        scale_fg = _text_color(C.CREAM, C.BG)
        zero = bignum("0", size=MIN_FONT_SIZE, color=scale_fg)
        zero.next_to(track, DOWN, buff=0.16).align_to(track, RIGHT)
        zero.set_z(depth * 0.55)
        hundred = bignum("100", size=MIN_FONT_SIZE, color=scale_fg)
        hundred.next_to(track, DOWN, buff=0.16).align_to(track, LEFT)
        hundred.set_z(depth * 0.55)
        parts += [zero, hundred]
    return VGroup(*parts), fill, fill_final


def rtl_ring_sweep(value, color, centre, r=1.95, depth=0.32):
    """Clockwise true-3D RTL percent ring starting at 12 o'clock returning (track_group, lit0, lit)."""
    cx, cy = centre
    safe_track = _ui_color(C.TRACK, C.BG)
    safe_fill = _ui_color(color, C.BG)
    inner_r = max(0.20, r - 0.19)
    outer_r = r + 0.19
    shift_vec = np.array([cx, cy, 0.0])

    track_op = _dark_ui_opacity(safe_track, 0.85)
    lit_op = _dark_ui_opacity(safe_fill, 0.98)
    track = _extruded_arc_3d(
        inner_r=inner_r,
        outer_r=outer_r,
        depth=depth * 0.76,
        start_angle=math.pi / 2.0,
        angle=-2.0 * math.pi,
        color=safe_track,
        resolution=(6, 28),
        opacity=track_op,
    ).shift(shift_vec)

    lit = _extruded_arc_3d(
        inner_r=inner_r - 0.02,
        outer_r=outer_r + 0.02,
        depth=depth * 1.10,
        start_angle=math.pi / 2.0,
        angle=-2.0 * math.pi * max(0.01, float(value)) / 100.0,
        color=safe_fill,
        resolution=(6, 24),
        opacity=lit_op,
    ).shift(shift_vec)

    lit0 = _extruded_arc_3d(
        inner_r=inner_r - 0.02,
        outer_r=outer_r + 0.02,
        depth=depth * 1.10,
        start_angle=math.pi / 2.0,
        angle=-0.02,
        color=safe_fill,
        resolution=(6, 24),
        opacity=lit_op,
    ).shift(shift_vec)

    return VGroup(track), lit0, lit


def rtl_waffle_grid(value, color, centre, cell=0.44, depth=0.18):
    """Framed 10x10 true-3D RTL dot waffle with 3D quadrant dividers (for 25%, lights top-right 5x5)."""
    cx, cy = centre
    lit_n = round(value)
    panel_bg = C.SHADOW
    safe_lit = _ui_color(color, panel_bg)
    safe_unlit = _ui_color(C.SLATE_LIGHT, panel_bg)
    safe_border = _ui_color(C.BORDER, panel_bg)
    frame_stroke = _ui_color(C.CREAM, C.BG)

    dots = []
    dot_heights = []
    dot_radius = 0.14
    unlit_op = max(_safe_ui_opacity(safe_unlit, panel_bg, 0.85), _dark_ui_opacity(safe_unlit, 0.85))
    for r in range(10):
        for c in range(10):  # c=0 is the rightmost column (RTL)
            lit = (r < 5 and c < 5) if lit_n == 25 else (r * 10 + c < lit_n)
            dot_col = safe_lit if lit else safe_unlit
            dot_h = depth if lit else depth * 0.48
            dot_heights.append(dot_h)
            dots.append(Cylinder(
                radius=dot_radius,
                height=dot_h,
                direction=OUT,
                resolution=(1, 10),
                fill_color=dot_col,
                fill_opacity=1.0 if lit else unlit_op,
                checkerboard_colors=[dot_col, dot_col],
                stroke_width=0,
            ))

    grid_buff = max(0.02, float(cell) - 2.0 * dot_radius)
    dots_grid = VGroup(*dots).arrange_in_grid(
        rows=10, cols=10, buff=grid_buff, flow_order="ld"
    )
    dots_grid.move_to([cx, cy, 0.0])
    for dot, dot_h in zip(dots, dot_heights):
        dot.shift(OUT * (dot_h * 0.5))

    span = 10 * cell
    panel = Prism(
        dimensions=[span + 0.62, span + 0.62, depth * 0.70],
        fill_color=panel_bg,
        fill_opacity=0.96,
        stroke_width=0,
    ).move_to([cx, cy, -depth * 0.35])
    panel_border = Rectangle(
        width=span + 0.58,
        height=span + 0.58,
        fill_opacity=0.0,
        stroke_color=frame_stroke,
        stroke_width=2.4,
        stroke_opacity=1.0,
    ).move_to([cx, cy, 0.01])

    vline = Line3D(
        start=np.array([cx, cy - span / 2 - 0.12, 0.02]),
        end=np.array([cx, cy + span / 2 + 0.12, 0.02]),
        thickness=0.022,
        color=safe_border,
    )
    hline = Line3D(
        start=np.array([cx - span / 2 - 0.12, cy, 0.02]),
        end=np.array([cx + span / 2 + 0.12, cy, 0.02]),
        thickness=0.022,
        color=safe_border,
    )
    return VGroup(panel, panel_border, vline, hline, *dots)


def rtl_column_sweep(value, color, x, base_y=-2.55, max_h=4.35, width=1.55,
                     depth=0.44):
    """Proportional true-3D vertical column on a shared baseline (zero-stroke Prisms) returning (track, fill, fill_final)."""
    safe_track = _ui_color(C.TRACK, C.BG)
    safe_fill = _ui_color(color, C.BG)

    track = Prism(
        dimensions=[width, max_h, depth * 0.72],
        fill_color=safe_track,
        fill_opacity=_dark_ui_opacity(safe_track, 0.75),
        stroke_width=0,
    )
    track.move_to([x, base_y + max_h / 2.0, 0.0])

    fill_final = Prism(
        dimensions=[width * 0.96, max(0.03, max_h * value / 100.0), depth],
        fill_color=safe_fill,
        fill_opacity=1.0,
        stroke_width=0,
    )
    fill_final.align_to(track, DOWN).set_x(x)

    fill = Prism(
        dimensions=[width * 0.96, 0.03, depth],
        fill_color=safe_fill,
        fill_opacity=1.0,
        stroke_width=0,
    )
    fill.align_to(track, DOWN).set_x(x)
    return track, fill, fill_final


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
    eff_pillar_h = max(0.08, float(pillar_height)) if compact else max(0.32, min(float(pillar_height), 3.16 - 0.56 - max_lbl_h))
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


def rtl_comparison_chart_3d(
    values,
    labels=None,
    colors=None,
    max_value=None,
    bar_width=0.72,
    bar_depth=0.65,
    max_height=3.1,
    spacing=0.56,
    is_percent=False,
    rtl=True,
    label_size=38,
    value_size=38,
    tilt_deg=None,
):
    """WCAG-verified true-3D RTL comparison bar chart built on `components.three_d.bar_chart_3d`."""
    safe_colors = (
        [_ui_color(c, C.BG) for c in colors]
        if colors
        else list(_DEFAULT_SERIES_PALETTE)
    )
    return bar_chart_3d(
        values=values,
        labels=labels,
        colors=safe_colors,
        max_value=max_value,
        bar_width=bar_width,
        bar_depth=bar_depth,
        max_height=max_height,
        spacing=spacing,
        is_percent=is_percent,
        rtl=rtl,
        base_color=C.SURFACE,
        label_size=max(MIN_FONT_SIZE, int(label_size)),
        value_size=max(MIN_FONT_SIZE, int(value_size)),
        tilt_deg=tilt_deg,
    )


def rtl_stat_card_3d(
    title,
    value_text=None,
    subtitle=None,
    is_percent=False,
    icon_name=None,
    width=5.8,
    height=2.8,
    depth=0.38,
    accent=C.GOLD,
    body_color=C.SURFACE,
    title_size=46,
    subtitle_size=38,
    value_size=64,
    tilt_deg=None,
):
    """WCAG-verified true-3D depth-layered stat card built on `institutional_plaque_3d`."""
    return institutional_plaque_3d(
        title=title,
        subtitle=subtitle,
        value_text=value_text,
        is_percent=is_percent,
        icon_name=icon_name,
        width=width,
        height=height,
        depth=depth,
        accent=_ui_color(accent, body_color),
        body_color=body_color,
        title_size=max(MIN_FONT_SIZE, int(title_size)),
        subtitle_size=max(MIN_FONT_SIZE, int(subtitle_size)),
        value_size=max(MIN_FONT_SIZE, int(value_size)),
        tilt_deg=tilt_deg,
    )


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
    clamped = max(0.02, min(1.0, float(frac)))
    safe_size = max(MIN_FONT_SIZE, int(label_size))
    safe_track = _ui_color(track_color, bg)
    safe_fill = _ui_color(color, bg)
    lbl_fg = _text_color(C.CREAM, bg)
    val_fg = _text_color(color, bg)

    val_mob = None
    val_reserve = 0.0
    if value_text is not None:
        use_pct = is_percent or _has_percent(value_text)
        val_mob = (
            pct_num(str(value_text), size=safe_size, color=val_fg, bg=bg)
            if use_pct
            else bignum(str(value_text), size=safe_size, color=val_fg, bg=bg)
        )
        _fit_mob(val_mob, max_width=float(width) * 0.30, min_font_size=MIN_FONT_SIZE)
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
    fill_w = max(bar_h, eff_w * clamped)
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
    """True-3D RTL timeline nodes (vertical or horizontal) on unstroked level-tilted primitives.

    - `orientation="horizontal"`: delegates to `rtl_timeline_3d` (Prism rail, Cylinder pillars,
      Sphere nodes, Line3D connectors, right-to-left milestones).
    - `orientation="vertical"`: extruded 3D Prism vertical rail + 3D Sphere nodes on the RIGHT,
      with right-aligned tag & label flowing LEFT.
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
        # Bundle each milestone's pillar + connector + sphere into nodes[i] so cue-driven
        # chapter animations `(tl.nodes[i], "grow")` reveal complete 3D milestones cleanly.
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

    # Vertical 3D RTL timeline: unstroked Prism rail + Sphere nodes on the RIGHT, text flowing LEFT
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
        _apply_level_tilt(node, tilt_deg)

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
    rail_x = node_mobs[0].get_center()[0]
    for r in rows:
        dx = rail_x - r.node.get_center()[0]
        if abs(dx) > 1e-6:
            r.shift(RIGHT * dx)

    if len(node_mobs) >= 2:
        top_y = node_mobs[0].get_center()[1]
        bot_y = node_mobs[-1].get_center()[1]
        rail_h = max(0.20, abs(top_y - bot_y))
        rail = Prism(
            dimensions=[0.10, rail_h, rail_d * 0.68],
            fill_color=safe_rail,
            fill_opacity=_dark_ui_opacity(safe_rail, 0.88, bg=bg),
            stroke_width=0,
        ).move_to([rail_x, (top_y + bot_y) / 2.0, -rail_d * 0.25])
        _apply_level_tilt(rail, tilt_deg)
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
    track_color=C.TRACK,
    depth=0.22,
    tilt_deg=18,
    bg=C.BG,
):
    """True-3D multi-row horizontal RTL bar chart on a shared scale using unstroked level-tilted Prisms.

    Each item may be `(label, value)`, `(label, value, value_text)`,
    `(label, value, value_text, color)`, or a dict with `label`, `value`,
    optional `value_text`, optional `color`. Bars grow right-to-left with
    right-aligned Arabic labels and BiDi-immune values on the left.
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
            vtxt = f"{int(round(val))}%" if is_percent else (f"{int(val)}" if float(val).is_integer() else f"{val:.1f}")
        parsed.append((lbl, val, str(vtxt), col))

    if max_value is not None:
        scale_max = float(max_value)
    elif is_percent:
        scale_max = max(100.0, max((v for _, v, _, _ in parsed), default=100.0))
    else:
        scale_max = max([v for _, v, _, _ in parsed] + [1.0])
    scale_max = max(scale_max, 1e-6)
    rows = [
        progress_bar_rtl(
            lbl,
            max(0.02, min(1.0, val / scale_max)),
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
    chart = Group(*rows).arrange(DOWN, buff=row_buff, aligned_edge=RIGHT)
    chart._is_3d = True
    chart.rows = rows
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
    """Balanced horizontal RTL row of KPI stat badges (index 0 rightmost, guaranteed inside SMPTE bounds).

    Each item may be `(value, label)`, `(value, label, accent)`, `(value, label, accent, icon_name)`,
    or a dict with keys `value`, `label`, optional `unit`, `is_percent`, `accent`, `icon_name`.
    """
    from components.badges import kpi_badge
    from components.layout import rtl_row

    if not items:
        raise ValueError("kpi_row_rtl requires at least one item")
    badges = []
    for idx, it in enumerate(items):
        if isinstance(it, dict):
            b = kpi_badge(
                it["value"],
                it["label"],
                unit=it.get("unit"),
                is_percent=bool(it.get("is_percent", False)),
                accent=it.get("accent", _DEFAULT_SERIES_PALETTE[idx % len(_DEFAULT_SERIES_PALETTE)]),
                icon_name=it.get("icon_name"),
                width=float(it.get("width", card_width)),
                opacity=opacity,
            )
        elif isinstance(it, (tuple, list)):
            val = it[0]
            lbl = it[1] if len(it) > 1 else ""
            acc = it[2] if len(it) > 2 else _DEFAULT_SERIES_PALETTE[idx % len(_DEFAULT_SERIES_PALETTE)]
            ic = it[3] if len(it) > 3 else None
            b = kpi_badge(val, lbl, accent=acc, icon_name=ic, width=card_width, opacity=opacity)
        else:
            raise ValueError(f"Unsupported kpi_row_rtl item: {it!r}")
        badges.append(b)

    row = rtl_row(*badges, buff=buff, aligned_edge=UP)
    if max_width is not None and row.width > float(max_width):
        _fit_mob(row, max_width=float(max_width), min_font_size=MIN_FONT_SIZE)
    row.badges = badges
    return row


def __getattr__(name: str):
    if name == "rtl_gauge_3d":
        return radial_gauge_3d
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "RTLDecimalCounter", "rtl_counter", "prime_counters",
    "rtl_bar", "rtl_bar_row", "rtl_column", "rtl_ring", "rtl_waffle",
    "rtl_hbar_sweep", "rtl_ring_sweep", "rtl_waffle_grid", "rtl_column_sweep",
    "rtl_timeline_3d", "radial_gauge_3d", "rtl_comparison_chart_3d", "rtl_stat_card_3d",
    "progress_bar_rtl", "timeline_nodes_rtl", "bar_chart_rtl", "gauge_rtl", "kpi_row_rtl",
]
