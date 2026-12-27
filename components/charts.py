"""Parameterized RTL data-visualization components (counters, bars, rings, waffles).

Every chart grows/reads right-to-left (0 on the right, 100 on the left) or
clockwise from 12 o'clock, built on native Manim primitives without Tex/LTR
BarChart defects.
"""
import math
from functools import partial

from manim import (BOLD, DOWN, LEFT, RIGHT, UP, AnnularSector, Arc,
                   DecimalNumber, Dot, Group, Line, Rectangle,
                   RoundedRectangle, Text, VGroup)

from arabic_text import AR_FONT
from components.badges import CREAM, GOLD, big, bignum, pct_num


class RTLDecimalCounter(DecimalNumber):
    """Right-edge anchored DecimalNumber with thousands commas (RTL growth)."""
    pass


def rtl_counter(value, size=150, color=GOLD, decimal_places=0,
                group_with_commas=True, height_div=95.0,
                use_font_size=False, initial_value=None):
    """Parameterized RTL counter supporting both height-scaled and font_size modes."""
    start_val = value if initial_value is None else initial_value
    kw = {
        "num_decimal_places": decimal_places,
        "group_with_commas": group_with_commas,
        "mob_class": partial(Text, font=AR_FONT, weight=BOLD),
        "color": color,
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


def rtl_bar(frac, width=6.4, height=0.46, color=GOLD, track_color="#241046",
            radius=0.14):
    """Single horizontal RTL progress/metric bar growing right-to-left."""
    frac = max(0.02, min(1.0, float(frac)))
    track = RoundedRectangle(
        corner_radius=radius, width=width, height=height,
        fill_color=track_color, fill_opacity=0.88,
        stroke_color="#4B287E", stroke_width=2,
    )
    fill_w = max(height * 0.8, width * frac)
    fill = RoundedRectangle(
        corner_radius=radius, width=fill_w, height=height,
        fill_color=color, fill_opacity=0.98, stroke_width=0,
    )
    fill.align_to(track, RIGHT)
    return VGroup(track, fill)


def _has_percent(value_text):
    s = str(value_text)
    return "%" in s or "٪" in s


def rtl_bar_row(label, frac, value_text=None, is_percent=False, color=GOLD,
                bar_width=5.8, bar_height=0.44, label_size=40):
    """Labeled RTL horizontal bar row: label on right, bar in middle, value on left."""
    lbl = big(label, size=label_size, color=CREAM)
    bar_mob = rtl_bar(frac, width=bar_width, height=bar_height, color=color)
    parts = []
    if value_text is not None:
        use_pct = is_percent or _has_percent(value_text)
        val = pct_num(str(value_text), size=label_size, color=color) if use_pct else big(str(value_text), size=label_size, color=color)
        parts.append(val)
    parts.extend([bar_mob, lbl])
    return Group(*parts).arrange(RIGHT, buff=0.35)


def rtl_column(frac, width=1.15, max_height=3.6, color=GOLD, track_color="#241046",
               label=None, value_text=None, is_percent=False, label_size=38):
    """Vertical column bar with optional bottom label and BiDi-safe top value."""
    frac = max(0.03, min(1.0, float(frac)))
    track = RoundedRectangle(
        corner_radius=0.12, width=width, height=max_height,
        fill_color=track_color, fill_opacity=0.65,
        stroke_color="#4B287E", stroke_width=2,
    )
    fill_h = max(0.28, max_height * frac)
    fill = RoundedRectangle(
        corner_radius=0.12, width=width, height=fill_h,
        fill_color=color, fill_opacity=0.98, stroke_width=0,
    )
    fill.align_to(track, DOWN)
    bar_grp = VGroup(track, fill)
    parts = []
    if value_text is not None:
        use_pct = is_percent or _has_percent(value_text)
        v_mob = pct_num(str(value_text), size=label_size, color=color) if use_pct else big(str(value_text), size=label_size, color=color)
        v_mob.next_to(bar_grp, UP, buff=0.18)
        parts.append(v_mob)
    parts.append(bar_grp)
    if label is not None:
        l_mob = big(label, size=label_size, color=CREAM)
        l_mob.next_to(bar_grp, DOWN, buff=0.22)
        parts.append(l_mob)
    return Group(*parts)


def rtl_ring(frac, outer_radius=1.35, inner_radius=0.96, color=GOLD,
             track_color="#241046", center_label=None):
    """Clockwise donut ring starting at 12 o'clock (STANDARDS.md RTL donut rule)."""
    frac = max(0.01, min(1.0, float(frac)))
    track = AnnularSector(
        inner_radius=inner_radius, outer_radius=outer_radius,
        angle=-2 * math.pi, start_angle=math.pi / 2,
        fill_color=track_color, fill_opacity=0.85, stroke_width=0,
    )
    arc = AnnularSector(
        inner_radius=inner_radius, outer_radius=outer_radius,
        angle=-2 * math.pi * frac, start_angle=math.pi / 2,
        fill_color=color, fill_opacity=1.0, stroke_width=0,
    )
    grp = VGroup(track, arc)
    if center_label is not None:
        lbl = pct_num(str(center_label), size=56, color=color)
        lbl.move_to(track.get_center())
        return Group(grp, lbl)
    return grp


def rtl_waffle(filled_count, total=100, cols=10, cell_size=0.28, buff=0.06,
               color=GOLD, empty_color="#241046"):
    """RTL waffle grid filling right-to-left, top-to-bottom."""
    rows = math.ceil(total / cols)
    grid = VGroup()
    idx = 0
    for r in range(rows):
        row_cells = []
        for c in range(cols):
            if idx >= total:
                break
            is_filled = idx < filled_count
            cell = RoundedRectangle(
                corner_radius=0.05, width=cell_size, height=cell_size,
                fill_color=color if is_filled else empty_color,
                fill_opacity=0.96 if is_filled else 0.72,
                stroke_width=0,
            )
            row_cells.append(cell)
            idx += 1
        # Place first cell rightmost (RTL)
        row_grp = VGroup(*reversed(row_cells)).arrange(RIGHT, buff=buff)
        grid.add(row_grp)
    grid.arrange(DOWN, buff=buff, aligned_edge=RIGHT)
    return grid


def rtl_hbar_sweep(value, color, centre, width=8.6, height=0.66, scale=True):
    """RTL horizontal bar (0 at right, 100 at left) returning (group, fill, fill_final)
    for animated Transform sweeps."""
    cx, cy = centre
    track = Rectangle(
        width=width, height=height, fill_color="#241447",
        fill_opacity=0.94, stroke_color="#5A4A8A", stroke_width=2,
    ).move_to([cx, cy, 0])
    fill_final = Rectangle(
        width=width * value / 100.0, height=height,
        fill_color=color, fill_opacity=1, stroke_width=0,
    )
    fill_final.align_to(track, RIGHT).set_y(cy)
    fill = Rectangle(
        width=0.03, height=height,
        fill_color=color, fill_opacity=1, stroke_width=0,
    )
    fill.align_to(track, RIGHT).set_y(cy)
    parts = [track]
    if scale:
        zero = bignum("0", size=34, color=CREAM)
        zero.next_to(track, DOWN, buff=0.16).align_to(track, RIGHT)
        hundred = bignum("100", size=34, color=CREAM)
        hundred.next_to(track, DOWN, buff=0.16).align_to(track, LEFT)
        parts += [zero, hundred]
    return VGroup(*parts), fill, fill_final


def rtl_ring_sweep(value, color, centre, r=1.95):
    """Clockwise RTL percent ring starting at 12 o'clock returning (track_group, lit0, lit)."""
    cx, cy = centre
    track = Arc(
        radius=r, start_angle=math.pi / 2, angle=-2 * math.pi,
        color="#3A4666", stroke_width=34, stroke_opacity=0.85,
    )
    track.move_arc_center_to([cx, cy, 0])
    lit = Arc(
        radius=r, start_angle=math.pi / 2, angle=-2 * math.pi * value / 100.0,
        color=color, stroke_width=38,
    )
    lit.move_arc_center_to([cx, cy, 0])
    lit0 = Arc(
        radius=r, start_angle=math.pi / 2, angle=-0.01,
        color=color, stroke_width=38,
    )
    lit0.move_arc_center_to([cx, cy, 0])
    return VGroup(track), lit0, lit


def rtl_waffle_grid(value, color, centre, cell=0.44):
    """Framed 10x10 RTL dot waffle with quadrant dividers (for 25%, lights top-right 5x5 quarter)."""
    cx, cy = centre
    lit_n = round(value)
    dots = []
    for r in range(10):
        for c in range(10):  # c=0 is the rightmost column (RTL)
            lit = (r < 5 and c < 5) if lit_n == 25 else (r * 10 + c < lit_n)
            x = cx + (4.5 - c) * cell
            y = cy + (4.5 - r) * cell
            dots.append(Dot(
                [x, y, 0], radius=0.15,
                color=color if lit else "#8FA3C8",
                fill_opacity=1 if lit else 0.85,
            ))
    span = 10 * cell
    panel = Rectangle(
        width=span + 0.62, height=span + 0.62,
        fill_color="#0D0221", fill_opacity=0.88,
        stroke_color=CREAM, stroke_width=3.5, stroke_opacity=0.9,
    ).move_to([cx, cy, 0])
    vline = Line(
        [cx, cy - span / 2 - 0.12, 0], [cx, cy + span / 2 + 0.12, 0],
        color=CREAM, stroke_width=2.5, stroke_opacity=0.55,
    )
    hline = Line(
        [cx - span / 2 - 0.12, cy, 0], [cx + span / 2 + 0.12, cy, 0],
        color=CREAM, stroke_width=2.5, stroke_opacity=0.55,
    )
    return VGroup(panel, vline, hline, *dots)


def rtl_column_sweep(value, color, x, base_y=-2.55, max_h=4.35, width=1.55):
    """Proportional vertical column on a shared baseline returning (track, fill, fill_final)."""
    track = Rectangle(
        width=width, height=max_h, fill_color="#241447",
        fill_opacity=0.75, stroke_color="#5A4A8A", stroke_width=2,
    )
    track.move_to([x, base_y + max_h / 2, 0])
    fill_final = Rectangle(
        width=width, height=max_h * value / 100.0,
        fill_color=color, fill_opacity=1, stroke_width=0,
    )
    fill_final.align_to(track, DOWN).set_x(x)
    fill = Rectangle(
        width=width, height=0.03,
        fill_color=color, fill_opacity=1, stroke_width=0,
    )
    fill.align_to(track, DOWN).set_x(x)
    return track, fill, fill_final


__all__ = [
    "RTLDecimalCounter", "rtl_counter", "prime_counters",
    "rtl_bar", "rtl_bar_row", "rtl_column", "rtl_ring", "rtl_waffle",
    "rtl_hbar_sweep", "rtl_ring_sweep", "rtl_waffle_grid", "rtl_column_sweep",
]
