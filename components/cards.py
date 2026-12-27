"""Parameterized card, metric plaque, and document sheet components.

Designed to eliminate repeated card/panel boilerplate across shots01..14
while enforcing WCAG 2.2 AA contrast and RTL visual hierarchy.
"""
import math

from manim import DOWN, RIGHT, Group, Line, RoundedRectangle, VGroup

from components.badges import (CREAM, GOLD, big, bignum, deep_icon, divider,
                               ensure_contrast, pct_num)


def info_card(title, subtitle=None, accent=GOLD, icon_name=None,
              width=4.4, min_height=2.2, fill="#12002B", opacity=0.92,
              title_size=46, sub_size=34, radius=0.22):
    """Parameterized institutional Arabic info card with optional icon and subtitle."""
    fg_title = ensure_contrast(CREAM, fill)
    parts = []
    if icon_name:
        parts.append(deep_icon(icon_name, accent, height=0.72))
    t_mob = big(title, size=title_size, color=fg_title)
    max_inner = width - 0.65
    if t_mob.width > max_inner and t_mob.width > 0:
        t_mob.scale(max_inner / t_mob.width)
    parts.append(t_mob)
    if subtitle:
        parts.append(divider(color=accent, width=min(1.6, max_inner * 0.45)))
        s_mob = big(subtitle, size=sub_size, color=ensure_contrast("#E6DEFF", fill))
        if s_mob.width > max_inner and s_mob.width > 0:
            s_mob.scale(max_inner / s_mob.width)
        parts.append(s_mob)
    content = VGroup(*parts).arrange(DOWN, buff=0.22)
    h = max(min_height, content.height + 0.65)
    bg = RoundedRectangle(
        corner_radius=radius, width=width, height=h,
        fill_color=fill, fill_opacity=opacity,
        stroke_color=accent, stroke_width=3.5,
    )
    content.move_to(bg.get_center())
    return Group(bg, content)


def stat_card(value, label, unit=None, is_percent=False, accent=GOLD,
              width=4.2, min_height=2.5, fill="#12002B", opacity=0.92,
              num_size=110, label_size=42, radius=0.24):
    """Parameterized KPI / statistic card with BiDi-immune percentage option."""
    num_mob = pct_num(str(value), size=num_size, color=accent) if is_percent else bignum(str(value), size=num_size, color=accent)
    max_inner = width - 0.6
    if num_mob.width > max_inner and num_mob.width > 0:
        num_mob.scale(max_inner / num_mob.width)
    parts = [num_mob]
    if unit:
        u_mob = big(unit, size=int(label_size * 0.9), color=ensure_contrast(CREAM, fill))
        if u_mob.width > max_inner and u_mob.width > 0:
            u_mob.scale(max_inner / u_mob.width)
        parts.append(u_mob)
    l_mob = big(label, size=label_size, color=ensure_contrast(CREAM, fill))
    if l_mob.width > max_inner and l_mob.width > 0:
        l_mob.scale(max_inner / l_mob.width)
    parts.append(l_mob)
    content = VGroup(*parts).arrange(DOWN, buff=0.2)
    h = max(min_height, content.height + 0.65)
    bg = RoundedRectangle(
        corner_radius=radius, width=width, height=h,
        fill_color=fill, fill_opacity=opacity,
        stroke_color=accent, stroke_width=3.5,
    )
    content.move_to(bg.get_center())
    return Group(bg, content)


def compare_card(right_title, left_title, right_accent=GOLD, left_accent="#FB7185",
                 right_sub=None, left_sub=None, card_width=5.4, buff=0.55):
    """Side-by-side RTL comparison pair (first/right card lands on the right)."""
    r_card = info_card(right_title, subtitle=right_sub, accent=right_accent, width=card_width)
    l_card = info_card(left_title, subtitle=left_sub, accent=left_accent, width=card_width)
    return Group(l_card, r_card).arrange(RIGHT, buff=buff)


def paper_sheet(width=8.6, height=5.4, tilt=0.0, lines=7, color="#F6E8C8",
                stroke_color="#C9A86A", rule_color="#B9A888"):
    """Blank ruled paper sheet (unreadable ruled lines only, never foreign text)."""
    sheet = RoundedRectangle(
        corner_radius=0.08, width=width, height=height,
        fill_color=color, fill_opacity=1,
        stroke_color=stroke_color, stroke_width=3,
    )
    ruled = VGroup()
    for i in range(lines):
        y = height / 2 - 0.75 - i * (height - 1.5) / max(lines - 1, 1)
        ln = Line([-width / 2 + 0.55, y, 0], [width / 2 - 0.55, y, 0],
                  color=rule_color, stroke_width=2, stroke_opacity=0.55)
        ruled.add(ln)
    mob = VGroup(sheet, ruled)
    if tilt:
        mob.rotate(math.radians(tilt))
    return mob


__all__ = [
    "info_card", "stat_card", "compare_card", "paper_sheet",
]
