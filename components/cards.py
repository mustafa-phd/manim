"""Parameterized card, metric plaque, and document sheet components.

Designed to eliminate repeated card/panel boilerplate across shots01..14
while enforcing WCAG 2.2 AA contrast and RTL visual hierarchy.
"""
import math

from manim import DOWN, OUT, RIGHT, UP, Group, Line, Prism, RoundedRectangle, VGroup

from components.badges import (CORAL, CREAM, GOLD, SKY, _flatten, big, bignum,
                               deep_icon, divider, emblem_medallion,
                               ensure_contrast, institutional_seal, pct_num)
from components.plates import atomic_save_image as atomic_save_image
from components.tokens import C, WCAG_AA_LARGE, alpha_composite_hex, contrast_ratio

_ICON_SECONDARY_FALLBACKS = (C.CLAY, C.SLATE_LIGHT, C.BORDER, C.GOLD, C.CREAM)


def _mob_hex(color_obj):
    if hasattr(color_obj, "to_hex"):
        return str(color_obj.to_hex()).upper()
    return str(color_obj).upper()


def _safe_ui_opacity(fg_hex, bg_hex, opacity):
    """Return an opacity in [opacity, 1.0] guaranteeing >= 3.0:1 composited SC 1.4.11 contrast."""
    op = max(0.0, min(1.0, float(opacity)))
    if contrast_ratio(alpha_composite_hex(fg_hex, bg_hex, op), bg_hex) >= WCAG_AA_LARGE:
        return op
    for step in range(int(math.ceil(op * 20)), 21):
        cand = step / 20.0
        if contrast_ratio(alpha_composite_hex(fg_hex, bg_hex, cand), bg_hex) >= WCAG_AA_LARGE:
            return cand
    return 1.0


def _safe_deep_icon(name, color, bg, height):
    """Build a bundled duotone icon whose every visible layer meets WCAG SC 1.4.11 (>= 3.0:1) on bg."""
    safe_primary = ensure_contrast(color, bg, large=True, fallbacks=(C.GOLD, C.BORDER, C.CREAM))
    mob = deep_icon(name, safe_primary, height=height, bg=bg)
    safe_sec = ensure_contrast(C.CLAY, bg, large=True, fallbacks=_ICON_SECONDARY_FALLBACKS)
    for layer in _flatten(mob):
        op = float(layer.get_fill_opacity() or 0.0)
        if op <= 0.0:
            continue
        col_hex = _mob_hex(layer.get_fill_color())
        if contrast_ratio(alpha_composite_hex(col_hex, bg, op), bg) < WCAG_AA_LARGE:
            layer.set_fill(safe_sec, opacity=1.0).set_stroke(width=0)
    return mob


def _build_card_shell(width, height, radius, fill, opacity, accent, *, bevel=True, depth_3d=False):
    """Build clean, uncluttered card backing with WCAG-verified stroke and optional 3D plinth."""
    border_col = ensure_contrast(accent, fill, large=True, fallbacks=(C.BORDER, C.GOLD, C.CREAM))
    bg = RoundedRectangle(
        corner_radius=radius, width=width, height=height,
        fill_color=fill, fill_opacity=opacity,
        stroke_color=border_col, stroke_width=2.8, stroke_opacity=1.0,
    )
    if not bevel and not depth_3d:
        return bg

    layers = []
    if depth_3d:
        plinth = Prism(dimensions=[width, height, 0.24])
        plinth.set_fill(color=C.SHADOW, opacity=1.0)
        plinth.set_stroke(width=0)
        plinth.shift(-OUT * 0.14)
        layers.append(plinth)
    else:
        shadow = RoundedRectangle(
            corner_radius=radius, width=width + 0.04, height=height + 0.04,
            fill_color=C.SHADOW, fill_opacity=0.40, stroke_width=0,
        ).shift([0.06, -0.07, 0])
        layers.append(shadow)

    layers.append(bg)
    if bevel:
        bevel_op = _safe_ui_opacity(border_col, fill, 0.95)
        top_bevel = RoundedRectangle(
            corner_radius=0.03, width=max(0.4, width - radius * 2.2), height=0.04,
            fill_color=border_col, fill_opacity=bevel_op, stroke_width=0,
        )
        top_bevel.move_to([0, bg.get_top()[1] - 0.035, 0.02 if depth_3d else 0])
        layers.append(top_bevel)
    return VGroup(*layers)


def info_card(title, subtitle=None, accent=GOLD, icon_name=None,
              width=4.4, min_height=2.2, fill=C.BG, opacity=0.92,
              title_size=46, sub_size=34, radius=0.22, bevel=True, depth_3d=False):
    """Parameterized institutional Arabic info card with optional icon, subtitle, and 3D bevel."""
    fg_title = ensure_contrast(CREAM, fill)
    safe_accent = ensure_contrast(accent, fill, large=True, fallbacks=(C.GOLD, C.BORDER, C.CREAM))
    parts = []
    if icon_name:
        parts.append(_safe_deep_icon(icon_name, safe_accent, fill, height=0.72))
    t_mob = big(title, size=title_size, color=fg_title)
    max_inner = width - 0.65
    if t_mob.width > max_inner and t_mob.width > 0:
        t_mob.scale_to_fit_width(max_inner)
    parts.append(t_mob)
    if subtitle:
        div_op = _safe_ui_opacity(safe_accent, fill, 0.95)
        parts.append(divider(color=safe_accent, width=min(1.6, max_inner * 0.45), opacity=div_op))
        s_mob = big(subtitle, size=sub_size, color=ensure_contrast(C.TEXT_LAVENDER, fill))
        if s_mob.width > max_inner and s_mob.width > 0:
            s_mob.scale_to_fit_width(max_inner)
        parts.append(s_mob)
    content = VGroup(*parts).arrange(DOWN, buff=0.22)
    h = max(min_height, content.height + 0.65)
    bg = _build_card_shell(
        width, h, radius, fill, opacity, safe_accent, bevel=bevel, depth_3d=depth_3d
    )
    content.move_to([0, 0, 0.04 if depth_3d else 0])
    return Group(bg, content)


def stat_card(value, label, unit=None, is_percent=False, accent=GOLD,
              width=4.2, min_height=2.5, fill=C.BG, opacity=0.92,
              num_size=110, label_size=42, radius=0.24, bevel=True, depth_3d=False):
    """Parameterized KPI / statistic card with BiDi-immune percentage option, WCAG contrast, and 3D bevel."""
    val_str = str(value)
    use_pct = is_percent or ("%" in val_str) or ("٪" in val_str)
    num_color = ensure_contrast(accent, fill, large=True)
    num_mob = pct_num(val_str, size=num_size, color=num_color) if use_pct else bignum(val_str, size=num_size, color=num_color)
    max_inner = width - 0.6
    if num_mob.width > max_inner and num_mob.width > 0:
        num_mob.scale_to_fit_width(max_inner)
    parts = [num_mob]
    if unit:
        u_mob = big(unit, size=max(38, int(label_size * 0.9)), color=ensure_contrast(CREAM, fill))
        if u_mob.width > max_inner and u_mob.width > 0:
            u_mob.scale_to_fit_width(max_inner)
        parts.append(u_mob)
    l_mob = big(label, size=max(38, label_size), color=ensure_contrast(CREAM, fill))
    if l_mob.width > max_inner and l_mob.width > 0:
        l_mob.scale_to_fit_width(max_inner)
    parts.append(l_mob)
    content = VGroup(*parts).arrange(DOWN, buff=0.2)
    h = max(min_height, content.height + 0.65)
    bg = _build_card_shell(
        width, h, radius, fill, opacity, accent, bevel=bevel, depth_3d=depth_3d
    )
    content.move_to([0, 0, 0.04 if depth_3d else 0])
    return Group(bg, content)


def compare_card(right_title, left_title, right_accent=GOLD, left_accent=CORAL,
                 right_sub=None, left_sub=None, card_width=5.4, buff=0.55,
                 bevel=True, depth_3d=False):
    """Side-by-side RTL comparison pair (first/right card lands on the right)."""
    r_card = info_card(
        right_title, subtitle=right_sub, accent=right_accent, width=card_width,
        bevel=bevel, depth_3d=depth_3d,
    )
    l_card = info_card(
        left_title, subtitle=left_sub, accent=left_accent, width=card_width,
        bevel=bevel, depth_3d=depth_3d,
    )
    return Group(l_card, r_card).arrange(RIGHT, buff=buff)


def paper_sheet(width=8.6, height=5.4, tilt=0.0, lines=7, color=C.PAPER,
                stroke_color=None, rule_color=None, rule_opacity=0.95):
    """Blank ruled paper sheet enforcing WCAG 2.2 SC 1.4.11 (>= 3.0:1) border & rule contrast."""
    resolved_stroke = ensure_contrast(
        C.GOLD_DEEP if stroke_color is None else stroke_color,
        color,
        large=True,
        fallbacks=(C.GOLD_DEEP, C.AMBER_DARK, C.INK, C.CREAM),
    )
    resolved_rule = ensure_contrast(
        C.BRONZE if rule_color is None else rule_color,
        color,
        large=True,
        fallbacks=(C.BRONZE, C.GOLD_DEEP, C.AMBER_DARK, C.INK, C.CREAM),
    )
    sheet = RoundedRectangle(
        corner_radius=0.08, width=width, height=height,
        fill_color=color, fill_opacity=1,
        stroke_color=resolved_stroke, stroke_width=3,
    )
    ruled = VGroup()
    for i in range(lines):
        y = height / 2 - 0.75 - i * (height - 1.5) / max(lines - 1, 1)
        ln = Line([-width / 2 + 0.55, y, 0], [width / 2 - 0.55, y, 0],
                  color=resolved_rule, stroke_width=2, stroke_opacity=rule_opacity)
        ruled.add(ln)
    mob = VGroup(sheet, ruled)
    if tilt:
        mob.rotate(math.radians(tilt))
    return mob


def decree_card(kicker, hero_prefix, hero_number,
                secondary_prefix=None, secondary_number=None,
                seal_text=None, seal_icon="shield-slash-fill",
                kicker_icon=None, hero_emblem=None,
                accent=GOLD, seal_accent=CORAL, width=10.6,
                fill=C.SURFACE_CARD, opacity=0.90, radius=0.26):
    """Architectural dark-indigo institutional decree card (100% relational RTL layout).

    Returns a dict with named layers (`shell`, `meta`, `hero`, `seal`, `card`) so
    still renders and word-cued animations can reveal each beat independently while
    keeping zero guessed coordinates, generous padding, and WCAG 2.2 AA contrast.
    """
    inner_w = width - 1.10
    fg_main = ensure_contrast(CREAM, fill)
    fg_muted = ensure_contrast(C.TEXT_SOFT, fill)
    safe_accent = ensure_contrast(accent, fill, large=True, fallbacks=(C.GOLD, C.BORDER, C.CREAM))
    safe_accent_txt = ensure_contrast(accent, fill)
    safe_seal_accent = ensure_contrast(seal_accent, fill, large=True, fallbacks=(C.CORAL, C.GOLD, C.CREAM))

    # 1. Top RTL meta bar: primary issuer right (with optional duotone icon), secondary reference left
    kicker_txt = big(kicker, size=36, color=safe_accent_txt)
    if kicker_icon:
        k_ic = _safe_deep_icon(kicker_icon, safe_accent, fill, height=0.38)
        kicker_mob = VGroup(kicker_txt, k_ic).arrange(RIGHT, buff=0.20)
    else:
        kicker_mob = kicker_txt
    if kicker_mob.width > inner_w * 0.52:
        kicker_mob.scale_to_fit_width(inner_w * 0.52)

    meta_items = [kicker_mob]
    if secondary_prefix or secondary_number:
        sec_parts = []
        if secondary_number:
            sec_parts.append(bignum(str(secondary_number), size=36, color=ensure_contrast(SKY, fill)))
        if secondary_prefix:
            sec_parts.append(big(secondary_prefix, size=32, color=fg_muted))
        sec_mob = VGroup(*sec_parts).arrange(RIGHT, buff=0.18)
        if sec_mob.width > inner_w * 0.44:
            sec_mob.scale_to_fit_width(inner_w * 0.44)
        meta_items.append(sec_mob)
    else:
        sec_mob = None

    top_rule_op = _safe_ui_opacity(safe_accent, fill, 0.85)
    top_rule = Line(
        [-inner_w / 2, 0, 0], [inner_w / 2, 0, 0],
        color=safe_accent, stroke_width=2.2, stroke_opacity=top_rule_op,
    )

    # 2. Indisputable center visual hero (RTL: optional medallion right, Arabic prefix middle, big numeral left)
    hero_num = bignum(str(hero_number), size=168, color=safe_accent)
    hero_word = big(hero_prefix, size=78, color=fg_main)
    if hero_emblem:
        med = emblem_medallion(hero_emblem, color=safe_accent, radius=0.68)
        hero_mob = VGroup(hero_num, hero_word, med).arrange(RIGHT, buff=0.42)
    else:
        hero_mob = VGroup(hero_num, hero_word).arrange(RIGHT, buff=0.38)
    if hero_mob.width > inner_w * 0.88:
        hero_mob.scale_to_fit_width(inner_w * 0.88)

    # 3. Bottom institutional status seal
    seal_mob = None
    bot_rule = None
    if seal_text:
        bot_rule_op = _safe_ui_opacity(safe_seal_accent, fill, 0.92)
        bot_rule = divider(color=safe_seal_accent, width=min(3.6, inner_w * 0.40),
                           stroke_width=2.5, opacity=bot_rule_op)
        seal_mob = institutional_seal(
            seal_text, accent=safe_seal_accent, icon_name=seal_icon,
            size=40, pad_x=0.46, pad_y=0.18, max_width=inner_w * 0.70,
        )

    # Compute total card height relationally from measured sub-elements
    meta_h = max(kicker_mob.height, sec_mob.height if sec_mob else 0)
    seal_h = (bot_rule.height + 0.18 + seal_mob.height) if seal_mob else 0.0
    total_h = max(4.10, 0.36 + meta_h + 0.20 + 0.26 + hero_mob.height + 0.24 + seal_h + 0.34)

    # Architectural glass backing + drop shadow + crisp top accent bar
    shadow = RoundedRectangle(
        corner_radius=radius, width=width + 0.08, height=total_h + 0.08,
        fill_color=C.BG_VOID, fill_opacity=0.62, stroke_width=0,
    ).shift([0.12, -0.14, 0])
    border_op = max(
        _safe_ui_opacity(safe_accent, fill, 0.95),
        _safe_ui_opacity(safe_accent, C.BG, 0.95),
    )
    bg = RoundedRectangle(
        corner_radius=radius, width=width, height=total_h,
        fill_color=fill, fill_opacity=opacity,
        stroke_color=safe_accent, stroke_width=2.8, stroke_opacity=border_op,
    )
    top_accent = RoundedRectangle(
        corner_radius=0.04, width=width * 0.94, height=0.075,
        fill_color=safe_accent, fill_opacity=1.0, stroke_width=0,
    )
    top_accent.move_to([0, bg.get_top()[1] - 0.055, 0])
    shell = Group(shadow, bg, top_accent)

    # Position inner layers strictly relative to bg edges
    meta_y = bg.get_top()[1] - 0.44 - meta_h / 2
    kicker_mob.move_to([bg.get_right()[0] - 0.56 - kicker_mob.width / 2, meta_y, 0])
    if sec_mob is not None:
        sec_mob.move_to([bg.get_left()[0] + 0.56 + sec_mob.width / 2, meta_y, 0])
    top_rule.move_to([0, meta_y - meta_h / 2 - 0.22, 0])

    # Place hero and bottom seal relationally inside the remaining body band
    if seal_mob is not None:
        body = Group(hero_mob, bot_rule, seal_mob)
        hero_mob.move_to([0, top_rule.get_center()[1] - 0.30 - hero_mob.height / 2, 0])
        bot_rule.next_to(hero_mob, DOWN, buff=0.28)
        bot_rule.set_x(0)
        seal_mob.next_to(bot_rule, DOWN, buff=0.26)
        seal_mob.set_x(0)
        # Center body vertically between top_rule and bottom edge
        avail_top = top_rule.get_center()[1] - 0.16
        avail_bot = bg.get_bottom()[1] + 0.24
        target_cy = (avail_top + avail_bot) / 2
        body.shift(UP * (target_cy - body.get_center()[1]))
    else:
        avail_top = top_rule.get_center()[1] - 0.16
        avail_bot = bg.get_bottom()[1] + 0.24
        hero_mob.move_to([0, (avail_top + avail_bot) / 2, 0])

    meta_group = Group(*meta_items, top_rule)
    seal_group = Group(bot_rule, seal_mob) if seal_mob is not None else Group()
    card = Group(shell, meta_group, hero_mob, seal_group)
    return {
        "card": card,
        "shell": shell,
        "meta": meta_group,
        "hero": hero_mob,
        "seal": seal_group,
    }


__all__ = [
    "info_card", "stat_card", "compare_card", "paper_sheet", "decree_card",
]
