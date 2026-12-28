"""Parameterized card, metric plaque, and document sheet components.

Designed to eliminate repeated card/panel boilerplate across shots01..14
while enforcing WCAG 2.2 AA contrast and RTL visual hierarchy.
"""
import math
from pathlib import Path

from manim import (DOWN, LEFT, ORIGIN, OUT, RIGHT, UP, Group, ImageMobject, Line,
                   Prism, Rectangle, RoundedRectangle, VGroup)

from components.arabic import ar_bullets, ar_paragraph
from components.badges import (CORAL, CREAM, GOLD, TEAL, bignum,
                               divider, ensure_contrast,
                               fit_arabic_text, icon_badge, pct_num)
from components.icons import paired_icon_height
from components.layout import fit as _fit_mob
from components.plates import atomic_save_image as atomic_save_image
from components.tokens import (C, MIN_FONT_SIZE, SIZE, WCAG_AA_LARGE,
                               alpha_composite_hex, contrast_ratio,
                               safe_ui_opacity as _safe_ui_opacity,
                               ui_color as _ui_color)


CARD_DEFAULT_PAD_Y = 0.60
CARD_MIN_PAD_Y = 0.48
CARD_DEFAULT_TOP_PAD = 0.30
CARD_MIN_TOP_PAD = 0.24


def _build_card_shell(
    width,
    height,
    radius,
    fill,
    opacity,
    accent,
    *,
    bevel=False,
    depth_3d=False,
    accent_bar="right",
    stroke_color=None,
    stroke_width=2.4,
    stroke_opacity=1.0,
):
    """Build clean RTL card backing with WCAG-verified stroke and a single right-edge accent bar.

    Never renders a top accent bevel (`top_bevel` is eliminated so Arabic title ascenders and
    icons always have clean unobstructed top clearance on mobile screens).
    """
    eff_bg = alpha_composite_hex(fill, C.BG, opacity)
    accent_col = _ui_color(accent, eff_bg)
    if contrast_ratio(accent_col, C.BG) < WCAG_AA_LARGE:
        accent_col = _ui_color(accent_col, C.BG)
    border_col = _ui_color(stroke_color, eff_bg) if stroke_color is not None else accent_col
    bg = RoundedRectangle(
        corner_radius=radius, width=width, height=height,
        fill_color=fill, fill_opacity=opacity,
        stroke_color=border_col, stroke_width=stroke_width, stroke_opacity=stroke_opacity,
    )
    use_right_bar = accent_bar is not None and accent_bar != "none"
    if not depth_3d and not use_right_bar:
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
            fill_color=C.SHADOW, fill_opacity=0.34, stroke_width=0,
        ).shift([0.05, -0.06, 0])
        layers.append(shadow)

    layers.append(bg)
    z_bar = 0.02 if depth_3d else 0.0
    if use_right_bar:
        bar_op = _safe_ui_opacity(accent_col, eff_bg, 0.98)
        right_bar = RoundedRectangle(
            corner_radius=0.04, width=0.085, height=max(0.5, height - radius * 1.5),
            fill_color=accent_col, fill_opacity=bar_op, stroke_width=0,
        )
        right_bar.move_to([bg.get_right()[0] - 0.095, bg.get_center()[1], z_bar])
        layers.append(right_bar)
    shell = VGroup(*layers)
    shell.bg = bg
    return shell


def info_card(title, subtitle=None, accent=GOLD, icon_name=None,
              width=4.4, min_height=2.2, fill=C.SURFACE_CARD, opacity=0.80,
              title_size=SIZE.card_title, sub_size=SIZE.body, radius=0.22, bevel=True, depth_3d=False,
              aligned_edge=RIGHT, accent_bar="right"):
    """Parameterized institutional Arabic info card with RTL right-alignment, styled icon badge, and crisp accent bar."""
    eff_bg = alpha_composite_hex(fill, C.BG, opacity)
    fg_title = ensure_contrast(CREAM, eff_bg)
    safe_accent = _ui_color(accent, eff_bg)
    safe_title_pt = max(MIN_FONT_SIZE, int(title_size))
    safe_sub_pt = max(MIN_FONT_SIZE, int(sub_size))
    is_right = bool(aligned_edge is RIGHT or (hasattr(aligned_edge, "__len__") and aligned_edge[0] > 0.5))
    right_pad = 0.50 if accent_bar in ("right", "both") else 0.38
    left_pad = 0.38
    max_inner = max(2.2, float(width) - right_pad - left_pad)

    parts = []
    ic = None
    if icon_name and is_right:
        t_mob = fit_arabic_text(
            title, max_width=max(1.8, max_inner - 1.00),
            size=safe_title_pt, color=fg_title, max_lines=2, aligned_edge=aligned_edge,
        )
        ic_dim = paired_icon_height(t_mob, min_height=0.54, max_height=min(1.25, max_inner * 0.36))
        avail_title_w = max(1.8, max_inner - ic_dim - 0.24)
        if float(t_mob.width) > avail_title_w + 1e-4:
            t_mob = fit_arabic_text(
                title, max_width=avail_title_w,
                size=safe_title_pt, color=fg_title, max_lines=2, aligned_edge=aligned_edge,
            )
            ic_dim = paired_icon_height(t_mob, min_height=0.54, max_height=min(1.25, max_inner * 0.36))
        ic = icon_badge(icon_name, safe_accent, size=ic_dim, shape="rounded", bg=eff_bg)
        t_mob.next_to(ic, LEFT, buff=0.24)
        ic.set_y(t_mob.get_center()[1])
        parts.append(Group(t_mob, ic))
    else:
        t_mob = fit_arabic_text(
            title, max_width=max_inner,
            size=safe_title_pt, color=fg_title, max_lines=2, aligned_edge=aligned_edge,
        )
        if icon_name:
            ic_dim = paired_icon_height(t_mob, min_height=0.56, max_height=min(1.25, max_inner * 0.36))
            ic = icon_badge(icon_name, safe_accent, size=ic_dim, shape="circle", bg=eff_bg)
            parts.append(ic)
        parts.append(t_mob)

    if subtitle:
        div_op = _safe_ui_opacity(safe_accent, eff_bg, 0.90)
        parts.append(divider(color=safe_accent, width=min(1.8, max_inner * 0.48), stroke_width=3.2, opacity=div_op, bg=eff_bg))
        s_fg = ensure_contrast(C.TEXT_LAVENDER, eff_bg)
        s_mob = fit_arabic_text(
            subtitle, max_width=max_inner, size=safe_sub_pt, color=s_fg,
            max_lines=3, aligned_edge=aligned_edge,
        )
        parts.append(s_mob)

    content = Group(*parts).arrange(DOWN, buff=0.24, aligned_edge=aligned_edge)
    w = max(float(width), content.width + right_pad + left_pad)
    h = max(float(min_height), content.height + max(0.68, CARD_DEFAULT_PAD_Y))
    border_op = _safe_ui_opacity(C.BORDER, eff_bg, 0.60)
    bg = _build_card_shell(
        w, h, radius, fill, opacity, safe_accent,
        bevel=bevel, depth_3d=depth_3d, accent_bar=accent_bar,
        stroke_color=C.BORDER if opacity < 0.88 else safe_accent,
        stroke_width=1.8 if opacity < 0.88 else 2.6,
        stroke_opacity=border_op if opacity < 0.88 else 1.0,
    )
    z_content = 0.04 if depth_3d else 0.0
    if is_right:
        shell_rect = getattr(bg, "bg", bg)
        content.move_to([shell_rect.get_right()[0] - right_pad - content.width / 2.0, 0.0, z_content])
    else:
        content.move_to([0.0, 0.0, z_content])
    card = Group(bg, content)
    card.shell = bg
    card.content = content
    card.icon_mob = ic
    card.title_mob = t_mob
    card._info_spec = {
        "kind": "info",
        "width": w,
        "height": h,
        "radius": radius,
        "fill": fill,
        "opacity": opacity,
        "accent": safe_accent,
        "bevel": bevel,
        "depth_3d": depth_3d,
        "accent_bar": accent_bar,
        "stroke_color": C.BORDER if opacity < 0.88 else safe_accent,
        "stroke_width": 1.8 if opacity < 0.88 else 2.6,
        "stroke_opacity": border_op if opacity < 0.88 else 1.0,
        "right_pad": right_pad,
        "left_pad": 0.36,
        "top_pad": CARD_DEFAULT_TOP_PAD,
        "is_right": is_right,
        "content_align": "center",
    }
    return card


def _resolve_height_budget(max_height=None, height_budget=None) -> float | None:
    """Resolve optional vertical height budget from `max_height` and/or `height_budget`."""
    candidates = [float(v) for v in (max_height, height_budget) if v is not None and float(v) > 0]
    return min(candidates) if candidates else None


def glass_card(
    title,
    body=None,
    *,
    bullets=None,
    accent=GOLD,
    icon_name=None,
    width=5.4,
    min_height=2.2,
    max_height=None,
    height_budget=None,
    fill=C.SURFACE_CARD,
    opacity=0.72,
    title_size=SIZE.card_title,
    body_size=SIZE.body,
    radius=0.22,
    accent_bar="right",
    aligned_edge=RIGHT,
    content_align="center",
):
    """Bounded translucent glass card with crisp right accent bar, styled icon badge,
    mobile-first typography hierarchy, optional vertical height budget, and strict border containment."""
    eff_bg = alpha_composite_hex(fill, C.BG, opacity)
    safe_accent = _ui_color(accent, eff_bg)
    fg_title = ensure_contrast(CREAM, eff_bg)
    fg_body = ensure_contrast(C.TEXT_SOFT, eff_bg)
    is_right = bool(aligned_edge is RIGHT or (hasattr(aligned_edge, "__len__") and aligned_edge[0] > 0.5))

    budget = _resolve_height_budget(max_height=max_height, height_budget=height_budget)
    eff_accent_bar = None if accent_bar in (None, "none") else "right"
    right_pad = 0.48 if eff_accent_bar == "right" else 0.34
    left_pad = 0.34
    section_buff = 0.12 if budget is not None else 0.14
    line_buff = 0.10 if budget is not None else 0.12
    item_buff = 0.12 if budget is not None else 0.14
    pad_y = CARD_MIN_PAD_Y if budget is not None else CARD_DEFAULT_PAD_Y
    top_pad = CARD_MIN_TOP_PAD if budget is not None else CARD_DEFAULT_TOP_PAD
    max_inner = max(2.2, float(width) - right_pad - left_pad)

    parts = []
    ic = None
    max_ic_cap = min(1.20, max_inner * 0.34)
    if budget is not None:
        max_ic_cap = min(max_ic_cap, max(0.56, budget * 0.34))
    if icon_name:
        t_mob = fit_arabic_text(
            str(title),
            max_width=max(1.8, max_inner - 0.96),
            size=max(MIN_FONT_SIZE, int(title_size)),
            color=fg_title,
            bg=eff_bg,
            max_lines=2,
            aligned_edge=aligned_edge,
        )
        ic_dim = paired_icon_height(t_mob, min_height=0.54, max_height=max_ic_cap)
        avail_title_w = max(1.8, max_inner - ic_dim - 0.22)
        if float(t_mob.width) > avail_title_w + 1e-4:
            t_mob = fit_arabic_text(
                str(title),
                max_width=avail_title_w,
                size=max(MIN_FONT_SIZE, int(title_size)),
                color=fg_title,
                bg=eff_bg,
                max_lines=2,
                aligned_edge=aligned_edge,
            )
            ic_dim = paired_icon_height(t_mob, min_height=0.54, max_height=max_ic_cap)
        ic = icon_badge(icon_name, safe_accent, size=ic_dim, shape="rounded", bg=eff_bg)
        t_mob.next_to(ic, LEFT, buff=0.22)
        ic.set_y(t_mob.get_center()[1])
        parts.append(Group(t_mob, ic))
    else:
        t_mob = fit_arabic_text(
            str(title),
            max_width=max_inner,
            size=max(MIN_FONT_SIZE, int(title_size)),
            color=fg_title,
            bg=eff_bg,
            max_lines=2,
            aligned_edge=aligned_edge,
        )
        parts.append(t_mob)

    if body or bullets:
        rule_op = _safe_ui_opacity(safe_accent, eff_bg, 0.80)
        parts.append(
            divider(color=safe_accent, width=min(2.1, max_inner * 0.50), stroke_width=2.6, opacity=rule_op, bg=eff_bg)
        )
    if body:
        parts.append(
            ar_paragraph(
                str(body),
                max_width=max_inner,
                size=max(MIN_FONT_SIZE, int(body_size)),
                color=fg_body,
                line_buff=line_buff,
                aligned_edge=aligned_edge,
                max_lines=4,
            )
        )
    if bullets:
        parts.append(
            ar_bullets(
                bullets,
                size=max(MIN_FONT_SIZE, int(body_size)),
                color=fg_body,
                bullet_color=safe_accent,
                max_width=max_inner,
                buff=0.18,
                item_buff=item_buff,
                bg=eff_bg,
            )
        )

    content = Group(*parts).arrange(DOWN, buff=section_buff, aligned_edge=aligned_edge)
    if content.width > max_inner and content.width > 0:
        _fit_mob(content, max_width=max_inner, min_font_size=MIN_FONT_SIZE)

    budget_exceeded = False
    if budget is not None:
        max_content_h = max(0.6, budget - pad_y)
        if content.height > max_content_h and content.height > 0 and content.width > 0:
            _fit_mob(
                content,
                max_width=content.width * (max_content_h / content.height),
                min_font_size=MIN_FONT_SIZE,
            )
        if content.height + pad_y > budget:
            pad_y = max(CARD_MIN_PAD_Y, budget - content.height)
            top_pad = max(CARD_MIN_TOP_PAD, min(top_pad, pad_y * 0.50))
        if content.height + CARD_MIN_PAD_Y > budget + 1e-4:
            budget_exceeded = True

    # Guarantee shell strictly encloses all Arabic text with generous mobile-safe top/bottom padding
    w = max(float(width), float(content.width) + right_pad + left_pad)
    eff_min_h = min(float(min_height), budget) if budget is not None else float(min_height)
    raw_h = max(eff_min_h, float(content.height) + max(0.56, pad_y))
    h = min(budget, raw_h) if (budget is not None and not budget_exceeded) else raw_h

    border_op = _safe_ui_opacity(C.BORDER, eff_bg, 0.55)
    shell = _build_card_shell(
        w, h, radius, fill, opacity, safe_accent,
        bevel=False,
        depth_3d=False,
        accent_bar=eff_accent_bar,
        stroke_color=C.BORDER,
        stroke_width=1.6,
        stroke_opacity=border_op,
    )
    shell_rect = getattr(shell, "bg", shell)
    cx = (shell_rect.get_right()[0] - right_pad - content.width / 2.0) if is_right else 0.0
    if content_align == "top":
        eff_top_pad = max(0.30, min(top_pad, (h - float(content.height)) / 2.0))
        cy = shell_rect.get_top()[1] - eff_top_pad - content.height / 2.0
    else:
        cy = 0.0
    content.move_to([cx, cy, 0.0])

    card = Group(shell, content)
    card.shell = shell
    card.content = content
    card.icon_mob = ic
    card.title_mob = t_mob
    card._height_budget_exceeded = budget_exceeded
    card._glass_spec = {
        "kind": "glass",
        "width": w,
        "height": h,
        "radius": radius,
        "fill": fill,
        "opacity": opacity,
        "accent": safe_accent,
        "bevel": False,
        "depth_3d": False,
        "accent_bar": eff_accent_bar,
        "stroke_color": C.BORDER,
        "stroke_width": 1.6,
        "stroke_opacity": border_op,
        "border_op": border_op,
        "right_pad": right_pad,
        "left_pad": left_pad,
        "top_pad": top_pad,
        "is_right": is_right,
        "content_align": content_align,
        "max_height": budget,
    }
    return card


def stat_card(value, label, unit=None, is_percent=False, accent=GOLD,
              width=4.2, min_height=2.5, fill=C.SURFACE_CARD, opacity=0.80,
              num_size=110, label_size=42, radius=0.24, bevel=True, depth_3d=False,
              aligned_edge=ORIGIN):
    """Parameterized KPI / statistic card with BiDi-immune percentage option, WCAG contrast, and 3D bevel."""
    eff_bg = alpha_composite_hex(fill, C.BG, opacity)
    val_str = str(value)
    use_pct = is_percent or ("%" in val_str) or ("٪" in val_str)
    num_color = ensure_contrast(accent, eff_bg, large=True)
    num_mob = pct_num(val_str, size=num_size, color=num_color) if use_pct else bignum(val_str, size=num_size, color=num_color)
    max_inner = width - 0.6
    _fit_mob(num_mob, max_width=max_inner, min_font_size=MIN_FONT_SIZE)
    parts = [num_mob]
    if unit:
        u_mob = fit_arabic_text(
            unit, max_width=max_inner, size=max(MIN_FONT_SIZE, int(label_size * 0.9)),
            color=ensure_contrast(CREAM, eff_bg), max_lines=2, aligned_edge=aligned_edge,
        )
        parts.append(u_mob)
    l_mob = fit_arabic_text(
        label, max_width=max_inner, size=max(MIN_FONT_SIZE, label_size),
        color=ensure_contrast(CREAM, eff_bg), max_lines=2, aligned_edge=aligned_edge,
    )
    parts.append(l_mob)
    content = VGroup(*parts).arrange(DOWN, buff=0.2, aligned_edge=aligned_edge)
    w = max(width, content.width + 0.60)
    h = max(min_height, content.height + CARD_DEFAULT_PAD_Y)
    bg = _build_card_shell(
        w, h, radius, fill, opacity, accent, bevel=False, depth_3d=depth_3d, accent_bar="right"
    )
    content.move_to([0, 0, 0.04 if depth_3d else 0])
    card = Group(bg, content)
    card.shell = bg
    card.content = content
    card._stat_spec = {
        "kind": "stat",
        "width": w,
        "height": h,
        "radius": radius,
        "fill": fill,
        "opacity": opacity,
        "accent": accent,
        "bevel": False,
        "depth_3d": depth_3d,
        "accent_bar": "right",
        "stroke_color": None,
        "stroke_width": 2.4,
        "stroke_opacity": 1.0,
        "right_pad": 0.30,
        "left_pad": 0.30,
        "top_pad": CARD_DEFAULT_TOP_PAD,
        "is_right": False,
        "content_align": "center",
    }
    return card


def _get_card_spec(card):
    """Return the mutable shell spec dict for a `glass_card`, `info_card`, `stat_card`, or `kpi_badge`."""
    for attr in ("_glass_spec", "_info_spec", "_stat_spec", "_kpi_spec"):
        spec = getattr(card, attr, None)
        if spec is not None:
            return spec
    return None


def _resize_card_height(card, target_h):
    """Rebuild a `glass_card`, `info_card`, `stat_card`, or `kpi_badge` shell IN-PLACE to `target_h`."""
    spec = _get_card_spec(card)
    if not spec:
        return card
    content = getattr(card, "content", None)
    if content is None:
        return card
    min_safe_h = float(content.height) + (CARD_MIN_PAD_Y if spec.get("content_align") == "top" else 0.56)
    eff_h = max(float(target_h), min_safe_h)
    if abs(eff_h - float(spec["height"])) <= 1e-3:
        return card

    prev_cx = float(card.get_center()[0])
    prev_top = float(card.get_top()[1])
    prev_cy = float(card.get_center()[1])

    if spec.get("kind") == "kpi":
        new_shell = RoundedRectangle(
            corner_radius=spec["radius"],
            width=spec["width"],
            height=eff_h,
            fill_color=spec["fill"],
            fill_opacity=spec["opacity"],
            stroke_color=spec.get("stroke_color", C.BORDER),
            stroke_width=spec.get("stroke_width", 1.6),
            stroke_opacity=spec.get("stroke_opacity", 0.55),
        )
        accent_strip = RoundedRectangle(
            corner_radius=0.04,
            width=0.085,
            height=max(0.5, eff_h - spec["radius"] * 1.4),
            fill_color=spec["accent"],
            fill_opacity=1.0,
            stroke_width=0,
        )
        accent_strip.move_to([new_shell.get_right()[0] - 0.10, new_shell.get_center()[1], 0])
        content.move_to([
            accent_strip.get_left()[0] - 0.28 - content.width / 2.0,
            new_shell.get_center()[1],
            0,
        ])
        card.submobjects = [new_shell, accent_strip, content]
        card.shell = new_shell
        card.accent_bar = accent_strip
        card.content = content
        spec["height"] = eff_h
        card.shift([prev_cx - float(card.get_center()[0]), prev_cy - float(card.get_center()[1]), 0.0])
        return card

    new_shell = _build_card_shell(
        spec["width"],
        eff_h,
        spec["radius"],
        spec["fill"],
        spec["opacity"],
        spec["accent"],
        bevel=False,
        depth_3d=spec.get("depth_3d", False),
        accent_bar=spec["accent_bar"],
        stroke_color=spec.get("stroke_color", C.BORDER),
        stroke_width=spec.get("stroke_width", 1.6),
        stroke_opacity=spec.get("stroke_opacity", spec.get("border_op", 0.55)),
    )
    shell_rect = getattr(new_shell, "bg", new_shell)
    z_content = 0.04 if spec.get("depth_3d", False) else 0.0
    cx = (shell_rect.get_right()[0] - spec["right_pad"] - content.width / 2.0) if spec["is_right"] else 0.0
    if spec.get("content_align") == "top":
        top_pad = max(0.30, min(float(spec.get("top_pad", CARD_DEFAULT_TOP_PAD)), (eff_h - float(content.height)) / 2.0))
        cy = shell_rect.get_top()[1] - top_pad - content.height / 2.0
    else:
        cy = 0.0
    content.move_to([cx, cy, z_content])

    # Mutate `card` in-place so caller references stay synchronized with equalized shells
    card.submobjects = [new_shell, content]
    card.shell = new_shell
    card.content = content
    spec["height"] = eff_h
    if spec.get("content_align") == "top":
        card.shift([prev_cx - float(card.get_center()[0]), prev_top - float(card.get_top()[1]), 0.0])
    else:
        card.shift([prev_cx - float(card.get_center()[0]), prev_cy - float(card.get_center()[1]), 0.0])
    return card


_resize_glass_card_height = _resize_card_height


def equalize_card_heights(cards, target_height=None):
    """Equalize heights across sibling `glass_card`, `info_card`, `stat_card`, `kpi_badge`,
    and framed portrait/photo cards in-place."""
    items = list(cards)
    resizable = [c for c in items if _get_card_spec(c) is not None]
    portraits = [
        c for c in items
        if _get_card_spec(c) is None and (hasattr(c, "portrait") or hasattr(c, "portrait_height"))
    ]

    if resizable:
        if len(resizable) >= 2 or target_height is not None:
            min_required = max(
                float(c.content.height) + (CARD_MIN_PAD_Y if _get_card_spec(c).get("content_align") == "top" else 0.56)
                for c in resizable
            )
            natural_h = max(float(_get_card_spec(c)["height"]) for c in resizable)
            eff_h = max(min_required, float(target_height)) if target_height is not None else max(min_required, natural_h)
            for c in resizable:
                _resize_card_height(c, eff_h)

    if len(portraits) >= 2 or (portraits and target_height is not None):
        from components.realmedia import PORTRAIT_ASPECT_RATIO, enforce_uniform_portrait_dimensions

        portrait_mobs = [getattr(c, "portrait", c) for c in portraits]
        p_h = float(target_height) if target_height is not None else max(float(p.height) for p in portrait_mobs)
        ref = portrait_mobs[0]
        ref_ratio = (float(ref.width) / float(ref.height)) if float(ref.height) > 1e-6 else PORTRAIT_ASPECT_RATIO
        p_w = p_h * ref_ratio
        enforce_uniform_portrait_dimensions(portrait_mobs, width=p_w, height=p_h)
        for c in portraits:
            if hasattr(c, "portrait") and hasattr(c, "caption"):
                c.caption.next_to(c.portrait, DOWN, buff=0.14)
                c.caption.align_to(c.portrait, RIGHT)

    return items


def card_row(cards, *, buff=0.40, aligned_edge=UP, target_height=None, rtl=True, align_content_top=True):
    """Equalize heights across sibling cards and arrange them cleanly in a horizontal row.

    In RTL mode (`rtl=True`, default), `cards[0]` sits on the RIGHT and `cards[-1]` on the LEFT.
    When `align_content_top=True` (default), card contents share a uniform top baseline across
    the row so titles never float awkwardly at different heights in asymmetric sibling cards.
    """
    raw_items = list(cards)
    if align_content_top and len(raw_items) >= 2:
        for c in raw_items:
            spec = _get_card_spec(c)
            if spec is not None and spec.get("kind") in ("glass", "info"):
                spec["content_align"] = "top"
    items = equalize_card_heights(raw_items, target_height=target_height)
    if align_content_top and len(items) >= 2:
        for c in items:
            spec = _get_card_spec(c)
            if spec is not None and spec.get("kind") in ("glass", "info") and hasattr(c, "content"):
                shell_rect = getattr(c.shell, "bg", c.shell)
                top_pad = max(
                    CARD_DEFAULT_TOP_PAD,
                    min(float(spec.get("top_pad", CARD_DEFAULT_TOP_PAD)), (float(spec["height"]) - float(c.content.height)) / 2.0),
                )
                cx = float(c.content.get_center()[0])
                cy = float(shell_rect.get_top()[1]) - top_pad - float(c.content.height) / 2.0
                c.content.move_to([cx, cy, float(c.content.get_center()[2])])
    ordered = list(reversed(items)) if rtl else items
    row = Group(*ordered).arrange(RIGHT, buff=buff, aligned_edge=aligned_edge)
    row.cards = items
    return row


def compare_card(
    right_title,
    left_title,
    *,
    right_sub=None,
    left_sub=None,
    right_accent=TEAL,
    left_accent=CORAL,
    right_icon=None,
    left_icon=None,
    width=5.1,
    min_height=2.2,
    buff=0.50,
    opacity=0.80,
):
    """Two-card RTL side-by-side comparison with guaranteed equalized card heights."""
    r_card = info_card(
        right_title,
        subtitle=right_sub,
        accent=right_accent,
        icon_name=right_icon,
        width=width,
        min_height=min_height,
        opacity=opacity,
    )
    l_card = info_card(
        left_title,
        subtitle=left_sub,
        accent=left_accent,
        icon_name=left_icon,
        width=width,
        min_height=min_height,
        opacity=opacity,
    )
    pair = card_row([r_card, l_card], buff=buff, aligned_edge=UP, rtl=True)
    pair.right_card = r_card
    pair.left_card = l_card
    return pair


def _compact_card_padding(mob, min_pad_y=0.56):
    """Compact excess vertical shell padding on any `glass_card`/`info_card` in `mob`."""
    candidates = []
    if _get_card_spec(mob) is not None:
        candidates.append(mob)
    for sub in getattr(mob, "submobjects", ()):
        if _get_card_spec(sub) is not None:
            candidates.append(sub)
        else:
            for nested in getattr(sub, "submobjects", ()):
                if _get_card_spec(nested) is not None:
                    candidates.append(nested)
    if not candidates:
        return False
    changed = False
    target_h = max(float(c.content.height) + float(min_pad_y) for c in candidates)
    for c in candidates:
        spec = _get_card_spec(c)
        if spec and float(spec["height"]) > target_h + 0.04:
            _resize_card_height(c, target_h)
            changed = True
    return changed


def comparison_columns(
    right_title,
    left_title,
    *,
    right_items=None,
    left_items=None,
    right_body=None,
    left_body=None,
    right_accent=TEAL,
    left_accent=CORAL,
    right_icon=None,
    left_icon=None,
    col_width=5.2,
    min_height=3.4,
    max_height=None,
    height_budget=None,
    buff=0.55,
    opacity=0.72,
):
    """Bounded RTL two-column comparison with matched translucent glass panels and top-aligned content."""
    budget = _resolve_height_budget(max_height=max_height, height_budget=height_budget)
    eff_min_h = min(float(min_height), budget) if budget is not None else float(min_height)
    r_col = glass_card(
        right_title,
        body=right_body,
        bullets=right_items,
        accent=right_accent,
        icon_name=right_icon,
        width=col_width,
        min_height=eff_min_h,
        max_height=budget,
        opacity=opacity,
        accent_bar="right",
        aligned_edge=RIGHT,
        content_align="top",
    )
    l_col = glass_card(
        left_title,
        body=left_body,
        bullets=left_items,
        accent=left_accent,
        icon_name=left_icon,
        width=col_width,
        min_height=eff_min_h,
        max_height=budget,
        opacity=opacity,
        accent_bar="right",
        aligned_edge=RIGHT,
        content_align="top",
    )
    equalize_card_heights([r_col, l_col])
    pair = Group(l_col, r_col).arrange(RIGHT, buff=buff, aligned_edge=UP)
    pair.right_col = r_col
    pair.left_col = l_col
    return pair


def framed_labeled_photo(
    photo,
    caption,
    *,
    width=3.35,
    height=3.25,
    accent=GOLD,
    focal=(0.5, 0.5),
    darken=0.95,
    photo_factory=None,
    caption_size=MIN_FONT_SIZE,
    caption_color=CREAM,
    strip_fill=C.SHADOW,
    strip_opacity=0.88,
    pad_x=0.26,
    pad_y=0.22,
    max_lines=3,
    alignment="CENTER",
    allow_latin=True,
    border_width=3.0,
):
    """Canonical pure-relational framed photo card with strictly bounded Arabic caption strip.

    Accepts either:
    - a pre-built photo card / ImageMobject as ``photo``,
    - an asset key/name + callable ``photo_factory(name, w, h, focal=..., border=..., darken=...)``, or
    - a filesystem path to an image file.

    Wraps Arabic captions strictly inside the card border with clean margins and uses
    ONLY Manim relational positioning (``align_to``, ``next_to``, ``arrange``) with zero
    raw ``move_to`` or ``shift`` calls.
    """
    safe_pt = max(MIN_FONT_SIZE, int(caption_size))
    safe_pad_x = max(0.18, float(pad_x))
    safe_pad_y = max(0.18, float(pad_y))
    align_key = str(alignment or "CENTER").strip().upper()
    caption_str = str(caption).strip()
    word_count = max(1, len(caption_str.split()))

    def _build_caption(target_w: float):
        inner_w = max(1.6, float(target_w) - 2.0 * safe_pad_x)
        eff_lines = max(int(max_lines), 3)
        mob = ar_paragraph(
            caption_str,
            max_width=inner_w,
            size=safe_pt,
            color=ensure_contrast(caption_color, strip_fill),
            line_buff=0.12,
            alignment=align_key,
            max_lines=eff_lines,
            allow_latin=allow_latin,
        )
        if mob.width > inner_w + 1e-4 and word_count > eff_lines:
            mob = ar_paragraph(
                caption_str,
                max_width=inner_w,
                size=safe_pt,
                color=ensure_contrast(caption_color, strip_fill),
                line_buff=0.12,
                alignment=align_key,
                max_lines=max(eff_lines + 1, word_count),
                allow_latin=allow_latin,
            )
        return mob

    if callable(photo_factory):
        lab = _build_caption(float(width))
        eff_w = max(float(width), float(lab.width) + 2.0 * safe_pad_x)
        card = photo_factory(photo, eff_w, float(height), focal=focal, border=accent, darken=darken)
    elif isinstance(photo, (str, Path)):
        lab = _build_caption(float(width))
        eff_w = max(float(width), float(lab.width) + 2.0 * safe_pad_x)
        img = ImageMobject(str(photo))
        img.scale_to_fit_width(eff_w)
        if img.height > float(height):
            img.scale_to_fit_height(float(height))
        frame = Rectangle(
            width=float(img.width),
            height=float(img.height),
            fill_opacity=0.0,
            stroke_color=_ui_color(accent, C.BG),
            stroke_width=border_width,
        )
        frame.align_to(img, DOWN).align_to(img, LEFT)
        card = Group(img, img, frame)
    else:
        card = photo
        ref_w = float(card[1].width) if len(getattr(card, "submobjects", ())) >= 2 else float(card.width)
        lab = _build_caption(ref_w)

    photo_ref = card[1] if len(getattr(card, "submobjects", ())) >= 2 else card
    card_w = float(photo_ref.width)
    strip_h = max(0.88, float(lab.height) + 2.0 * safe_pad_y)
    strip = Rectangle(
        width=card_w,
        height=strip_h,
        fill_color=strip_fill,
        fill_opacity=strip_opacity,
        stroke_width=0,
    )
    strip.align_to(photo_ref, DOWN).align_to(photo_ref, LEFT)

    if align_key == "RIGHT":
        lab.next_to(strip, LEFT, buff=-(card_w - safe_pad_x))
    elif align_key == "LEFT":
        lab.next_to(strip, RIGHT, buff=-(card_w - safe_pad_x))
    else:
        lab.next_to(strip, UP, buff=-(strip_h + float(lab.height)) / 2.0)

    framed = Group(card, strip, lab)
    framed.card = card
    framed.strip = strip
    framed.caption = lab
    return framed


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
    safe_rule_op = _safe_ui_opacity(resolved_rule, color, rule_opacity)
    ruled = VGroup()
    for i in range(lines):
        y = height / 2 - 0.75 - i * (height - 1.5) / max(lines - 1, 1)
        ln = Line([-width / 2 + 0.55, y, 0], [width / 2 - 0.55, y, 0],
                  color=resolved_rule, stroke_width=2, stroke_opacity=safe_rule_op)
        ruled.add(ln)
    mob = VGroup(sheet, ruled)
    if tilt:
        mob.rotate(math.radians(tilt))
    return mob


__all__ = [
    "CARD_DEFAULT_PAD_Y", "CARD_MIN_PAD_Y", "CARD_DEFAULT_TOP_PAD", "CARD_MIN_TOP_PAD",
    "info_card", "glass_card", "stat_card", "comparison_columns",
    "compare_card", "card_row", "equalize_card_heights", "framed_labeled_photo", "paper_sheet",
]
