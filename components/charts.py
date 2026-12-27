"""Parameterized RTL data-visualization components (counters, bars, rings, waffles).

Every chart grows/reads right-to-left (0 on the right, 100 on the left) or
clockwise from 12 o'clock, built on native Manim primitives without Tex/LTR
BarChart defects.
"""
import math
from functools import partial

from manim import (BOLD, DOWN, LEFT, RIGHT, UP, AnnularSector, DecimalNumber,
                   Group, RoundedRectangle, Text, VGroup)

from components.badges import CREAM, GOLD, big, pct_num


class RTLDecimalCounter(DecimalNumber):
    """Right-edge anchored DecimalNumber with thousands commas (RTL growth)."""
    pass


def rtl_counter(value, size=150, color=GOLD, decimal_places=0,
                group_with_commas=True, height_div=95.0):
    """Parameterized RTL counter anchored at RIGHT edge with visible commas."""
    mob = RTLDecimalCounter(
        value,
        num_decimal_places=decimal_places,
        group_with_commas=group_with_commas,
        mob_class=partial(Text, font="Noto Kufi Arabic", weight=BOLD),
        color=color,
    )
    mob.set_height(size / height_div)
    mob.edge_to_fix = RIGHT
    mob._final_value = value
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


def rtl_bar_row(label, frac, value_text=None, is_percent=False, color=GOLD,
                bar_width=5.8, bar_height=0.44, label_size=40):
    """Labeled RTL horizontal bar row: label on right, bar in middle, value on left."""
    lbl = big(label, size=label_size, color=CREAM)
    bar_mob = rtl_bar(frac, width=bar_width, height=bar_height, color=color)
    parts = []
    if value_text is not None:
        val = pct_num(str(value_text), size=label_size, color=color) if is_percent else big(str(value_text), size=label_size, color=color)
        parts.append(val)
    parts.extend([bar_mob, lbl])
    return Group(*parts).arrange(RIGHT, buff=0.35)


def rtl_column(frac, width=1.15, max_height=3.6, color=GOLD, track_color="#241046",
               label=None, value_text=None, label_size=36):
    """Vertical column bar with optional bottom label and top value."""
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
        v_mob = big(str(value_text), size=label_size, color=color)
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


__all__ = [
    "RTLDecimalCounter", "rtl_counter", "prime_counters",
    "rtl_bar", "rtl_bar_row", "rtl_column", "rtl_ring", "rtl_waffle",
]
