"""Parameterized card, metric plaque, and document sheet components.

Designed to eliminate repeated card/panel boilerplate across shots01..14
while enforcing WCAG 2.2 AA contrast and RTL visual hierarchy.
"""
from pathlib import Path

from manim import (DOWN, LEFT, ORIGIN, OUT, RIGHT, UP, Group, ImageMobject,
                   Prism, Rectangle, RoundedRectangle, VGroup)

from components.arabic import ar_bullets, ar_paragraph
from components.badges import (CORAL, CREAM, GOLD, TEAL,
                               atomic_icon_text_row,
                               build_inline_metric_unit,
                               divider, ensure_contrast,
                               fit_arabic_text, icon_badge)
from components.icons import paired_icon_height
from components.layout import fit as _fit_mob
from components.tokens import (C, MIN_FONT_SIZE, OPACITY, SAFE_CONTENT_WIDTH, SIZE,
                               WCAG_AA_LARGE, alpha_composite_hex, contrast_ratio,
                               enforce_typography_hierarchy,
                               resolve_card_opacity,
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


def _build_single_line_card_header(
    title,
    *,
    max_inner: float,
    title_size: int,
    fg_title: str,
    eff_bg: str,
    safe_accent: str,
    icon_name=None,
    aligned_edge=RIGHT,
    icon_shape="rounded",
    icon_min_h: float = 0.54,
    icon_max_h: float = 1.20,
    icon_buff: float = 0.22,
    icon_inline: bool = True,
):
    """Build a strictly single-line card title header with optional 1.33x styled RTL icon badge.

    Raises `LayoutOverflowError` if the single-line title cannot fit its available column width
    at `MIN_FONT_SIZE` (38pt).
    """
    safe_pt = max(MIN_FONT_SIZE, int(title_size))
    ic = None
    if icon_name and icon_inline:
        est_badge = min(icon_max_h, max(icon_min_h, 0.72))
        avail_w = max(1.8, float(max_inner) - est_badge - float(icon_buff))
        t_mob = fit_arabic_text(
            str(title),
            max_width=avail_w,
            size=safe_pt,
            color=fg_title,
            bg=eff_bg,
            max_lines=1,
            aligned_edge=aligned_edge,
            strict_single_line=True,
        )
        max_glyph_cap = min(icon_max_h * 0.74, float(max_inner) * 0.24)
        glyph_h = paired_icon_height(t_mob, min_height=max(0.42, icon_min_h * 0.74), max_height=max_glyph_cap)
        ic = icon_badge(icon_name, safe_accent, glyph_height=glyph_h, shape=icon_shape, bg=eff_bg)
        final_avail_w = max(1.8, float(max_inner) - float(ic.width) - float(icon_buff))
        if float(t_mob.width) > final_avail_w + 1e-4:
            # If title at MIN_FONT_SIZE barely overflows due to wider 1.33x badge, tighten badge cap cleanly
            min_title_w = float(t_mob.width) * (float(MIN_FONT_SIZE) / float(getattr(t_mob, "_effective_font_size", safe_pt)))
            if min_title_w > final_avail_w and min_title_w < float(max_inner) - 0.56 - float(icon_buff):
                tight_badge = max(0.56, float(max_inner) - min_title_w - float(icon_buff) - 0.02)
                ic = icon_badge(icon_name, safe_accent, size=tight_badge, shape=icon_shape, bg=eff_bg)
                final_avail_w = max(1.8, float(max_inner) - float(ic.width) - float(icon_buff))
            t_mob = fit_arabic_text(
                str(title),
                max_width=final_avail_w,
                size=safe_pt,
                color=fg_title,
                bg=eff_bg,
                max_lines=1,
                aligned_edge=aligned_edge,
                strict_single_line=True,
            )
        header_mob = atomic_icon_text_row(ic, t_mob, buff=icon_buff)
        return header_mob, t_mob, ic

    t_mob = fit_arabic_text(
        str(title),
        max_width=float(max_inner),
        size=safe_pt,
        color=fg_title,
        bg=eff_bg,
        max_lines=1,
        aligned_edge=aligned_edge,
        strict_single_line=True,
    )
    if icon_name:
        glyph_h = paired_icon_height(t_mob, min_height=max(0.44, icon_min_h * 0.74), max_height=icon_max_h * 0.74)
        ic = icon_badge(icon_name, safe_accent, glyph_height=glyph_h, shape=icon_shape, bg=eff_bg)
        header_mob = atomic_icon_text_row(ic, t_mob, buff=icon_buff)
        return header_mob, t_mob, ic
    return t_mob, t_mob, None


def info_card(
    title,
    subtitle=None,
    accent=GOLD,
    icon_name=None,
    width=4.4,
    min_height=2.2,
    fill=C.SURFACE_CARD,
    opacity=None,
    title_size=SIZE.card_title,
    sub_size=SIZE.body,
    radius=0.22,
    bevel=True,
    depth_3d=False,
    aligned_edge=RIGHT,
    accent_bar="right",
    *,
    body=None,
    paragraph=None,
    bullets=None,
    items=None,
    bullet_icon=None,
    single_line_bullets=True,
    full_width=False,
):
    """Single-line institutional Arabic info card with atomic 1.33x icon+title row, crisp accent bar,
    and strict separation of flowing prose (`subtitle`/`body`/`paragraph`) from distinct `bullets`/`items`."""
    eff_op = resolve_card_opacity(opacity, default=OPACITY.info)
    eff_width = round(SAFE_CONTENT_WIDTH - 0.08, 2) if full_width else float(width)
    eff_bg = alpha_composite_hex(fill, C.BG, eff_op)
    fg_title = ensure_contrast(CREAM, eff_bg)
    safe_accent = _ui_color(accent, eff_bg)
    safe_title_pt, safe_sub_pt = enforce_typography_hierarchy(title_size, sub_size, min_step=6)
    is_right = bool(aligned_edge is RIGHT or (hasattr(aligned_edge, "__len__") and aligned_edge[0] > 0.5))
    right_pad = 0.50 if accent_bar in ("right", "both") else 0.38
    left_pad = 0.38
    max_inner = max(2.2, eff_width - right_pad - left_pad)

    header_mob, t_mob, ic = _build_single_line_card_header(
        title,
        max_inner=max_inner,
        title_size=safe_title_pt,
        fg_title=fg_title,
        eff_bg=eff_bg,
        safe_accent=safe_accent,
        icon_name=icon_name,
        aligned_edge=aligned_edge,
        icon_shape="rounded",
        icon_min_h=0.54,
        icon_max_h=min(1.25, max_inner * 0.36),
        icon_buff=0.24,
        icon_inline=True,
    )

    prose_text = subtitle if subtitle is not None else (body if body is not None else paragraph)
    list_items = bullets if bullets is not None else items
    s_fg = ensure_contrast(C.TEXT_LAVENDER, eff_bg)
    div_mob, body_parts = _build_glass_card_body(
        prose_text,
        list_items,
        max_inner=max_inner,
        body_size=safe_sub_pt,
        fg_body=s_fg,
        safe_accent=safe_accent,
        eff_bg=eff_bg,
        line_buff=0.12,
        item_buff=0.14,
        aligned_edge=aligned_edge,
        bullet_icon=bullet_icon,
        single_line_bullets=single_line_bullets,
        rule_stroke_width=3.2,
    )
    parts = [header_mob, *([div_mob] if div_mob is not None else ()), *body_parts]
    body_mob = body_parts[0] if len(body_parts) == 1 else (Group(*body_parts) if body_parts else None)

    section_buff = 0.24
    content = Group(*parts).arrange(DOWN, buff=section_buff, aligned_edge=aligned_edge)
    w = max(eff_width, content.width + right_pad + left_pad)
    h = max(float(min_height), content.height + max(0.68, CARD_DEFAULT_PAD_Y))
    border_op = _safe_ui_opacity(C.BORDER, eff_bg, 0.60)
    bg = _build_card_shell(
        w, h, radius, fill, eff_op, safe_accent,
        bevel=bevel, depth_3d=depth_3d, accent_bar=accent_bar,
        stroke_color=C.BORDER if eff_op < 0.88 else safe_accent,
        stroke_width=1.8 if eff_op < 0.88 else 2.6,
        stroke_opacity=border_op if eff_op < 0.88 else 1.0,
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
    card.header_mob = header_mob
    card.divider_mob = div_mob
    card.body_mob = body_mob
    card._body_parts = body_parts
    card.fill_opacity = eff_op
    card._info_spec = {
        "kind": "info",
        "width": w,
        "height": h,
        "radius": radius,
        "fill": fill,
        "opacity": eff_op,
        "accent": safe_accent,
        "bevel": bevel,
        "depth_3d": depth_3d,
        "accent_bar": accent_bar,
        "stroke_color": C.BORDER if eff_op < 0.88 else safe_accent,
        "stroke_width": 1.8 if eff_op < 0.88 else 2.6,
        "stroke_opacity": border_op if eff_op < 0.88 else 1.0,
        "right_pad": right_pad,
        "left_pad": left_pad,
        "top_pad": CARD_DEFAULT_TOP_PAD,
        "section_buff": section_buff,
        "is_right": is_right,
        "content_align": "center",
    }
    return card


def _resolve_height_budget(max_height=None, height_budget=None) -> float | None:
    """Resolve optional vertical height budget from `max_height` and/or `height_budget`."""
    candidates = [float(v) for v in (max_height, height_budget) if v is not None and float(v) > 0]
    return min(candidates) if candidates else None


def _resolve_glass_card_layout(
    width: float,
    *,
    has_icon: bool,
    accent_bar,
    budget: float | None,
    bullet_buff: float | None,
):
    """Compute crisp RTL padding, spacing, and inner width metrics for `glass_card`."""
    eff_accent_bar = None if accent_bar in (None, "none") else "right"
    if has_icon:
        right_pad = 0.34 if eff_accent_bar == "right" else 0.24
        left_pad = 0.24
    else:
        right_pad = 0.18 if eff_accent_bar == "right" else 0.14
        left_pad = 0.14
    section_buff = 0.12 if budget is not None else 0.14
    line_buff = 0.10 if budget is not None else 0.12
    default_item_buff = 0.12 if budget is not None else 0.14
    item_buff = float(bullet_buff) if bullet_buff is not None else default_item_buff
    pad_y = CARD_MIN_PAD_Y if budget is not None else CARD_DEFAULT_PAD_Y
    top_pad = CARD_MIN_TOP_PAD if budget is not None else CARD_DEFAULT_TOP_PAD
    max_inner = max(2.2, float(width) - right_pad - left_pad)
    max_ic_cap = min(1.20, max_inner * 0.34)
    if budget is not None:
        max_ic_cap = min(max_ic_cap, max(0.56, budget * 0.34))
    return {
        "eff_accent_bar": eff_accent_bar,
        "right_pad": right_pad,
        "left_pad": left_pad,
        "section_buff": section_buff,
        "line_buff": line_buff,
        "item_buff": item_buff,
        "pad_y": pad_y,
        "top_pad": top_pad,
        "max_inner": max_inner,
        "max_ic_cap": max_ic_cap,
    }


def _build_glass_card_body(
    body,
    bullets,
    *,
    max_inner: float,
    body_size: int,
    fg_body: str,
    safe_accent: str,
    eff_bg: str,
    line_buff: float,
    item_buff: float,
    aligned_edge,
    bullet_icon=None,
    single_line_bullets: bool = True,
    rule_stroke_width: float = 2.6,
):
    """Build divider, flowing RTL prose (`ar_paragraph`, ZERO bullet dots), and distinct single-line bullets.

    Never prepends bullet dots to wrapped lines of flowing prose, and if a single bare `str`
    is accidentally passed via `bullets`, routes it to flowing prose instead of creating fake bullets.
    """
    prose_chunks = []
    if body is not None and str(body).strip():
        prose_chunks.append(str(body).strip())

    distinct_bullets = None
    if bullets is not None:
        if isinstance(bullets, str):
            if bullets.strip():
                prose_chunks.append(bullets.strip())
        else:
            cleaned = [str(it).strip() for it in bullets if str(it).strip()]
            if cleaned:
                distinct_bullets = cleaned

    div_mob = None
    body_parts = []
    if prose_chunks or distinct_bullets:
        rule_op = _safe_ui_opacity(safe_accent, eff_bg, 0.82)
        div_mob = divider(
            color=safe_accent,
            width=max_inner,
            stroke_width=rule_stroke_width,
            opacity=rule_op,
            bg=eff_bg,
        )
    for prose_text in prose_chunks:
        has_latin = any(ch.isdigit() or ("A" <= ch <= "Z") or ("a" <= ch <= "z") for ch in prose_text)
        b_mob = ar_paragraph(
            prose_text,
            max_width=max_inner,
            size=max(MIN_FONT_SIZE, int(body_size)),
            color=fg_body,
            line_buff=line_buff,
            aligned_edge=aligned_edge,
            max_lines=4,
            prefer_full_width=True,
            allow_latin=has_latin,
        )
        b_mob._is_prose_body = True
        body_parts.append(b_mob)
    if distinct_bullets:
        bl_mob = ar_bullets(
            distinct_bullets,
            size=max(MIN_FONT_SIZE, int(body_size)),
            color=fg_body,
            bullet_color=safe_accent,
            max_width=max_inner,
            buff=0.18,
            item_buff=item_buff,
            icon_name=bullet_icon,
            single_line=single_line_bullets,
            bg=eff_bg,
        )
        body_parts.append(bl_mob)
    return div_mob, body_parts


def glass_card(
    title,
    body=None,
    *,
    paragraph=None,
    bullets=None,
    items=None,
    bullet_icon=None,
    single_line_bullets=True,
    accent=GOLD,
    icon_name=None,
    width=5.4,
    full_width=False,
    min_height=2.2,
    max_height=None,
    height_budget=None,
    fill=C.SURFACE_CARD,
    opacity=None,
    title_size=SIZE.card_title,
    body_size=SIZE.body,
    radius=0.22,
    accent_bar="right",
    aligned_edge=RIGHT,
    content_align="center",
    bullet_buff=None,
):
    """Single-line bounded translucent glass card with full RTL width utilization, atomic 1.33x icon header,
    flowing prose (`body`/`paragraph`, zero fake bullets) vs. single-line `bullets`/`items`, and 0.88 default opacity."""
    eff_op = resolve_card_opacity(opacity, default=OPACITY.glass)
    eff_width = round(SAFE_CONTENT_WIDTH - 0.08, 2) if full_width else float(width)
    eff_bg = alpha_composite_hex(fill, C.BG, eff_op)
    safe_accent = _ui_color(accent, eff_bg)
    fg_title = ensure_contrast(CREAM, eff_bg)
    fg_body = ensure_contrast(C.TEXT_SOFT, eff_bg)
    is_right = bool(aligned_edge is RIGHT or (hasattr(aligned_edge, "__len__") and aligned_edge[0] > 0.5))

    budget = _resolve_height_budget(max_height=max_height, height_budget=height_budget)
    m = _resolve_glass_card_layout(
        eff_width,
        has_icon=bool(icon_name),
        accent_bar=accent_bar,
        budget=budget,
        bullet_buff=bullet_buff,
    )
    pad_y, top_pad = m["pad_y"], m["top_pad"]
    safe_title_pt, safe_body_pt = enforce_typography_hierarchy(title_size, body_size, min_step=6)

    header_mob, t_mob, ic = _build_single_line_card_header(
        title,
        max_inner=m["max_inner"],
        title_size=safe_title_pt,
        fg_title=fg_title,
        eff_bg=eff_bg,
        safe_accent=safe_accent,
        icon_name=icon_name,
        aligned_edge=aligned_edge,
        icon_shape="rounded",
        icon_min_h=0.54,
        icon_max_h=m["max_ic_cap"],
        icon_buff=0.22,
        icon_inline=True,
    )
    prose_text = body if body is not None else paragraph
    list_items = bullets if bullets is not None else items
    div_mob, body_parts = _build_glass_card_body(
        prose_text,
        list_items,
        max_inner=m["max_inner"],
        body_size=safe_body_pt,
        fg_body=fg_body,
        safe_accent=safe_accent,
        eff_bg=eff_bg,
        line_buff=m["line_buff"],
        item_buff=m["item_buff"],
        aligned_edge=aligned_edge,
        bullet_icon=bullet_icon,
        single_line_bullets=single_line_bullets,
    )
    parts = [header_mob, *([div_mob] if div_mob is not None else ()), *body_parts]
    content = Group(*parts).arrange(DOWN, buff=m["section_buff"], aligned_edge=aligned_edge)
    if content.width > m["max_inner"] and content.width > 0:
        _fit_mob(content, max_width=m["max_inner"], min_font_size=MIN_FONT_SIZE)

    budget_exceeded = False
    if budget is not None:
        max_content_h = max(0.6, budget - pad_y)
        if content.height > max_content_h and content.height > 0 and content.width > 0:
            _fit_mob(content, max_width=content.width * (max_content_h / content.height), min_font_size=MIN_FONT_SIZE)
        if content.height + pad_y > budget:
            pad_y = max(CARD_MIN_PAD_Y, budget - content.height)
            top_pad = max(CARD_MIN_TOP_PAD, min(top_pad, pad_y * 0.50))
        budget_exceeded = (content.height + CARD_MIN_PAD_Y > budget + 1e-4)

    w = max(eff_width, float(content.width) + m["right_pad"] + m["left_pad"])
    eff_min_h = min(float(min_height), budget) if budget is not None else float(min_height)
    raw_h = max(eff_min_h, float(content.height) + max(0.56, pad_y))
    h = min(budget, raw_h) if (budget is not None and not budget_exceeded) else raw_h

    border_op = _safe_ui_opacity(C.BORDER, eff_bg, 0.55)
    shell = _build_card_shell(
        w, h, radius, fill, eff_op, safe_accent,
        bevel=False, depth_3d=False, accent_bar=m["eff_accent_bar"],
        stroke_color=C.BORDER, stroke_width=1.6, stroke_opacity=border_op,
    )
    shell_rect = getattr(shell, "bg", shell)
    cx = (shell_rect.get_right()[0] - m["right_pad"] - content.width / 2.0) if is_right else 0.0
    if content_align == "top":
        eff_top_pad = max(0.30, min(top_pad, (h - float(content.height)) / 2.0))
        cy = shell_rect.get_top()[1] - eff_top_pad - content.height / 2.0
    else:
        cy = 0.0
    content.move_to([cx, cy, 0.0])

    card = Group(shell, content)
    card.shell, card.content, card.icon_mob = shell, content, ic
    card.title_mob, card.header_mob, card.divider_mob = t_mob, header_mob, div_mob
    card.body_mob = body_parts[0] if len(body_parts) == 1 else (Group(*body_parts) if body_parts else None)
    card._body_parts = body_parts
    card._height_budget_exceeded = budget_exceeded
    card.fill_opacity = eff_op
    card._glass_spec = {
        "kind": "glass", "width": w, "height": h, "radius": radius,
        "fill": fill, "opacity": eff_op, "accent": safe_accent,
        "bevel": False, "depth_3d": False, "accent_bar": m["eff_accent_bar"],
        "stroke_color": C.BORDER, "stroke_width": 1.6, "stroke_opacity": border_op,
        "border_op": border_op, "right_pad": m["right_pad"], "left_pad": m["left_pad"],
        "top_pad": top_pad, "section_buff": m["section_buff"],
        "is_right": is_right, "content_align": content_align, "max_height": budget,
    }
    return card


def stat_card(value, label, unit=None, is_percent=False, accent=GOLD,
              width=4.2, min_height=2.5, fill=C.SURFACE_CARD, opacity=None,
              num_size=110, label_size=42, radius=0.24, bevel=True, depth_3d=False,
              aligned_edge=ORIGIN, *, value_color=None, unit_color=None):
    """Single-line dual-color RTL KPI / statistic card locking value + unit on one baseline with label below."""
    eff_op = resolve_card_opacity(opacity, default=OPACITY.stat)
    eff_bg = alpha_composite_hex(fill, C.BG, eff_op)
    num_color = ensure_contrast(value_color if value_color is not None else accent, eff_bg, large=True)
    fg_cream = ensure_contrast(CREAM, eff_bg)
    max_inner = max(2.2, float(width) - 0.72)

    safe_num_pt, safe_label_pt = enforce_typography_hierarchy(num_size, label_size, min_step=12)
    safe_unit_pt = max(MIN_FONT_SIZE, min(safe_num_pt - 6, int(round(safe_label_pt * 0.95))))
    metric_line, num_mob, unit_mob = build_inline_metric_unit(
        value,
        unit=unit,
        is_percent=is_percent,
        value_size=safe_num_pt,
        unit_size=safe_unit_pt,
        value_color=num_color,
        unit_color=unit_color,
        max_width=max_inner,
        buff=0.14,
        bg=eff_bg,
        strict=True,
    )
    l_mob = fit_arabic_text(
        label,
        max_width=max_inner,
        size=safe_label_pt,
        color=fg_cream,
        bg=eff_bg,
        max_lines=1,
        aligned_edge=aligned_edge,
        strict_single_line=True,
    )
    content = VGroup(metric_line, l_mob).arrange(DOWN, buff=0.20, aligned_edge=aligned_edge)
    w = max(float(width), content.width + 0.72)
    h = max(float(min_height), content.height + CARD_DEFAULT_PAD_Y)
    bg = _build_card_shell(
        w, h, radius, fill, eff_op, accent, bevel=False, depth_3d=depth_3d, accent_bar="right"
    )
    content.move_to([0, 0, 0.04 if depth_3d else 0])
    card = Group(bg, content)
    card.shell = bg
    card.content = content
    card.metric_line = metric_line
    card.value_mob = num_mob
    card.unit_mob = unit_mob
    card.label_mob = l_mob
    card.value_color = metric_line.value_color
    card.unit_color = metric_line.unit_color
    card.fill_opacity = eff_op
    card._stat_spec = {
        "kind": "stat",
        "width": w,
        "height": h,
        "radius": radius,
        "fill": fill,
        "opacity": eff_op,
        "accent": accent,
        "bevel": False,
        "depth_3d": depth_3d,
        "accent_bar": "right",
        "stroke_color": None,
        "stroke_width": 2.4,
        "stroke_opacity": 1.0,
        "right_pad": 0.36,
        "left_pad": 0.36,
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


def _resize_card_height(card, target_h, *, min_pad_y=None):
    """Rebuild a `glass_card`, `info_card`, `stat_card`, or `kpi_badge` shell IN-PLACE to `target_h`."""
    spec = _get_card_spec(card)
    if not spec:
        return card
    content = getattr(card, "content", None)
    if content is None:
        return card
    default_pad = CARD_MIN_PAD_Y if spec.get("content_align") == "top" else 0.56
    eff_min_pad = float(min_pad_y) if min_pad_y is not None else default_pad
    min_safe_h = float(content.height) + eff_min_pad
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


def _unify_framed_photo_scrims(cards):
    """Unify caption scrim heights across sibling `framed_labeled_photo` cards strictly within frame bounds."""
    framed_items = [c for c in cards if getattr(c, "_framed_photo_spec", None) is not None]
    if len(framed_items) < 2:
        return
    max_strip_h = max(float(c._framed_photo_spec["strip_h"]) for c in framed_items)
    for c in framed_items:
        spec = c._framed_photo_spec
        photo_ref = spec["photo_ref"]
        photo_h = float(photo_ref.height)
        target_h = min(max_strip_h, photo_h)
        if abs(target_h - float(spec["strip_h"])) <= 1e-3:
            continue
        card_w = float(photo_ref.width)
        new_strip = Rectangle(
            width=card_w,
            height=target_h,
            fill_color=spec["strip_fill"],
            fill_opacity=spec["strip_opacity"],
            stroke_width=0,
        )
        new_strip.align_to(photo_ref, DOWN).align_to(photo_ref, LEFT)
        lab = c.caption
        align_key = spec["align_key"]
        safe_pad_x = spec["safe_pad_x"]
        cy = float(new_strip.get_center()[1])
        if align_key == "RIGHT":
            cx = float(new_strip.get_right()[0]) - safe_pad_x - float(lab.width) / 2.0
        elif align_key == "LEFT":
            cx = float(new_strip.get_left()[0]) + safe_pad_x + float(lab.width) / 2.0
        else:
            cx = float(new_strip.get_center()[0])
        lab.move_to([cx, cy, float(lab.get_center()[2])])
        c.submobjects = [c.card, new_strip, lab]
        c.strip = new_strip
        spec["strip_h"] = target_h


def equalize_card_heights(cards, target_height=None):
    """Equalize heights across sibling `glass_card`, `info_card`, `stat_card`, `kpi_badge`,
    `framed_labeled_photo`, and framed portrait/photo cards in-place."""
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

    _unify_framed_photo_scrims(items)
    return items


def _unify_sibling_card_icons(cards):
    """Unify sibling icon badge box dimensions across multi-card rows so adjacent cards match."""
    icon_cards = [
        c for c in cards
        if getattr(c, "icon_mob", None) is not None
        and float(getattr(c.icon_mob, "height", 0.0)) > 1e-4
    ]
    if len(icon_cards) < 2:
        return
    target_h = max(float(c.icon_mob.height) for c in icon_cards)
    if (target_h - min(float(c.icon_mob.height) for c in icon_cards)) <= 0.02:
        return
    for c in icon_cards:
        ic = c.icon_mob
        cur_h = float(ic.height)
        if abs(target_h - cur_h) <= 1e-3:
            continue
        prev_right = float(ic.get_right()[0])
        prev_cy = float(ic.get_center()[1])
        ic.scale_to_fit_height(target_h)
        ic.shift([prev_right - float(ic.get_right()[0]), prev_cy - float(ic.get_center()[1]), 0.0])
        t_mob = getattr(c, "title_mob", None)
        if t_mob is not None:
            if float(t_mob.get_right()[0]) > float(ic.get_left()[0]) - 0.16:
                t_mob.next_to(ic, LEFT, buff=0.22)
            ic.set_y(float(t_mob.get_center()[1]))


def _align_sibling_card_headers(cards):
    """Unify sibling header slot heights so horizontal divider rules align across every row."""
    header_cards = [
        c for c in cards
        if (_get_card_spec(c) or {}).get("kind") in ("glass", "info")
        and getattr(c, "header_mob", None) is not None
        and getattr(c, "content", None) is not None
    ]
    if len(header_cards) < 2:
        return
    max_hdr_h = max(float(c.header_mob.height) for c in header_cards)
    for c in header_cards:
        spec = _get_card_spec(c)
        hdr = c.header_mob
        div = getattr(c, "divider_mob", None)
        if div is None:
            continue
        extra_h = max_hdr_h - float(hdr.height)
        if extra_h <= 1e-4:
            continue
        sec_buff = float(spec.get("section_buff", 0.14))
        # Keep header centered within the unified top header slot and shift divider + body below slot
        hdr_top = float(hdr.get_top()[1])
        slot_bottom = hdr_top - max_hdr_h
        hdr.set_y(hdr_top - max_hdr_h / 2.0)
        div_target_y = slot_bottom - sec_buff - float(div.height) / 2.0
        dy = div_target_y - float(div.get_center()[1])
        if abs(dy) > 1e-5:
            div.shift([0.0, dy, 0.0])
            for sub in getattr(c, "_body_parts", ()):
                sub.shift([0.0, dy, 0.0])
            if not getattr(c, "_body_parts", None) and getattr(c, "body_mob", None) is not None:
                c.body_mob.shift([0.0, dy, 0.0])


def card_row(
    cards,
    *,
    buff=0.40,
    aligned_edge=UP,
    target_height=None,
    rtl=True,
    align_content_top=True,
    max_width=SAFE_CONTENT_WIDTH,
):
    """Equalize heights and align horizontal divider baselines across sibling cards in a row.

    In RTL mode (`rtl=True`, default), `cards[0]` sits on the RIGHT and `cards[-1]` on the LEFT.
    Respects the 80% safe content width (`SAFE_CONTENT_WIDTH = 11.38`, ~10% side margins).
    """
    raw_items = list(cards)
    if len(raw_items) >= 2:
        _unify_sibling_card_icons(raw_items)
    if align_content_top and len(raw_items) >= 2:
        for c in raw_items:
            spec = _get_card_spec(c)
            if spec is not None and spec.get("kind") in ("glass", "info"):
                spec["content_align"] = "top"
        _align_sibling_card_headers(raw_items)
    items = equalize_card_heights(raw_items, target_height=target_height)
    if align_content_top and len(items) >= 2:
        row_top_cards = [
            c for c in items
            if (_get_card_spec(c) or {}).get("kind") in ("glass", "info") and hasattr(c, "content")
        ]
        if row_top_cards:
            uniform_top_pad = min(
                max(
                    CARD_DEFAULT_TOP_PAD,
                    min(
                        float(_get_card_spec(c).get("top_pad", CARD_DEFAULT_TOP_PAD)),
                        (float(_get_card_spec(c)["height"]) - float(c.content.height)) / 2.0,
                    ),
                )
                for c in row_top_cards
            )
            for c in row_top_cards:
                shell_rect = getattr(c.shell, "bg", c.shell)
                cx = float(c.content.get_center()[0])
                cy = float(shell_rect.get_top()[1]) - uniform_top_pad - float(c.content.height) / 2.0
                c.content.move_to([cx, cy, float(c.content.get_center()[2])])
    ordered = list(reversed(items)) if rtl else items
    row = Group(*ordered).arrange(RIGHT, buff=buff, aligned_edge=aligned_edge)
    if align_content_top and len(items) >= 2:
        div_cards = [
            c for c in items
            if getattr(c, "divider_mob", None) is not None and getattr(c, "content", None) is not None
        ]
        if len(div_cards) >= 2:
            target_div_y = min(float(c.divider_mob.get_center()[1]) for c in div_cards)
            for c in div_cards:
                dy = target_div_y - float(c.divider_mob.get_center()[1])
                if abs(dy) > 1e-4:
                    c.divider_mob.shift([0.0, dy, 0.0])
                    for sub in getattr(c, "_body_parts", ()):
                        sub.shift([0.0, dy, 0.0])
                    if not getattr(c, "_body_parts", None) and getattr(c, "body_mob", None) is not None:
                        c.body_mob.shift([0.0, dy, 0.0])
    if max_width is not None and float(max_width) > 0 and float(row.width) > float(max_width) + 1e-4:
        _fit_mob(row, max_width=float(max_width), min_font_size=MIN_FONT_SIZE)
    row.cards = items
    return row


def speaker_portrait_split(
    portrait_mob,
    content_mob,
    *,
    portrait_side: str = "RIGHT",
    buff: float = 0.45,
    max_width: float | None = SAFE_CONTENT_WIDTH,
    aligned_edge=None,
    enforce_hierarchy: bool = True,
):
    """Single-speaker RTL split placing the person's portrait on the RIGHT by default
    and accompanying quote/bio/cards on the LEFT within the 80% active content width.

    When `enforce_hierarchy=True` (default), guarantees the speaker portrait is never
    dwarfed vertically below its supporting text card.
    """
    side = str(portrait_side or "RIGHT").strip().upper()
    if side not in ("RIGHT", "LEFT"):
        raise ValueError(f"portrait_side must be 'RIGHT' or 'LEFT', got {portrait_side!r}")
    if enforce_hierarchy and float(portrait_mob.height) > 1e-4 and float(content_mob.height) > 1e-4:
        target_min_h = min(4.6, max(float(content_mob.height) * 1.05, 3.0))
        if float(portrait_mob.height) < target_min_h - 1e-4:
            scale_up = target_min_h / float(portrait_mob.height)
            cap_w = (float(max_width) if max_width else SAFE_CONTENT_WIDTH) * 0.45
            if float(portrait_mob.width) * scale_up > cap_w:
                scale_up = max(1.0, cap_w / max(1e-4, float(portrait_mob.width)))
            if scale_up > 1.02:
                portrait_mob.scale(scale_up)
    ordered = [content_mob, portrait_mob] if side == "RIGHT" else [portrait_mob, content_mob]
    kw = {"aligned_edge": aligned_edge} if aligned_edge is not None else {}
    row = Group(*ordered).arrange(RIGHT, buff=float(buff), **kw)
    if max_width is not None and float(max_width) > 0 and float(row.width) > float(max_width) + 1e-4:
        _fit_mob(row, max_width=float(max_width), min_font_size=MIN_FONT_SIZE)
    row.portrait_mob = portrait_mob
    row.content_mob = content_mob
    row.portrait_side = side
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
    width=5.45,
    min_height=2.2,
    buff=0.48,
    opacity=None,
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


def _tighten_card_width(card, target_w):
    """Rebuild a `glass_card` or `info_card` shell IN-PLACE to a narrower `target_w`
    when its text content already fits, without shrinking any text below `MIN_FONT_SIZE`."""
    spec = _get_card_spec(card)
    if not spec or spec.get("kind") not in ("glass", "info"):
        return False
    content = getattr(card, "content", None)
    if content is None:
        return False
    right_pad = float(spec.get("right_pad", 0.34))
    left_pad = float(spec.get("left_pad", 0.24))
    inner_avail = max(1.6, float(target_w) - right_pad - left_pad)
    div = getattr(card, "divider_mob", None)
    if div is not None and float(div.width) > inner_avail + 1e-4:
        div.stretch_to_fit_width(inner_avail)
        if spec.get("is_right", True) and getattr(card, "header_mob", None) is not None:
            div.align_to(card.header_mob, RIGHT)
    min_safe_w = float(content.width) + right_pad + left_pad
    eff_w = max(float(target_w), min_safe_w)
    if eff_w >= float(spec["width"]) - 0.04:
        return False

    prev_cx = float(card.get_center()[0])
    prev_cy = float(card.get_center()[1])
    new_shell = _build_card_shell(
        eff_w,
        spec["height"],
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
    cx = (shell_rect.get_right()[0] - right_pad - content.width / 2.0) if spec["is_right"] else 0.0
    if spec.get("content_align") == "top":
        top_pad = max(
            0.30,
            min(float(spec.get("top_pad", CARD_DEFAULT_TOP_PAD)), (float(spec["height"]) - float(content.height)) / 2.0),
        )
        cy = shell_rect.get_top()[1] - top_pad - content.height / 2.0
    else:
        cy = 0.0
    content.move_to([cx, cy, z_content])
    card.submobjects = [new_shell, content]
    card.shell = new_shell
    card.content = content
    spec["width"] = eff_w
    card.shift([prev_cx - float(card.get_center()[0]), prev_cy - float(card.get_center()[1]), 0.0])
    return True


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
            _resize_card_height(c, target_h, min_pad_y=min_pad_y)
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
    col_width=5.45,
    min_height=3.4,
    max_height=None,
    height_budget=None,
    buff=0.48,
    opacity=None,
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
    pair = card_row([r_col, l_col], buff=buff, aligned_edge=UP, rtl=True, align_content_top=True)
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
    strip_opacity=OPACITY.scrim,
    pad_x=0.26,
    pad_y=0.20,
    max_lines=2,
    alignment="CENTER",
    allow_latin=True,
    border_width=3.0,
):
    """Framed photo card with strictly bounded Arabic caption scrim and sibling scrim parity.

    Guarantees:
    - Caption text never overflows left/right frame boundaries.
    - Caption scrim never overflows top/bottom frame boundaries (`strip_h <= photo_ref.height`).
    - Sibling `framed_labeled_photo` cards passed to `card_row` / `equalize_card_heights`
      automatically unify caption scrim heights.
    """
    safe_pt = max(MIN_FONT_SIZE, int(caption_size))
    safe_pad_x = max(0.18, float(pad_x))
    safe_pad_y = max(0.16, float(pad_y))
    align_key = str(alignment or "CENTER").strip().upper()
    caption_str = str(caption).strip()
    word_count = max(1, len(caption_str.split()))

    def _build_caption(target_w: float):
        inner_w = max(1.6, float(target_w) - 2.0 * safe_pad_x)
        eff_lines = max(1, int(max_lines))
        mob = ar_paragraph(
            caption_str,
            max_width=inner_w,
            size=safe_pt,
            color=ensure_contrast(caption_color, strip_fill),
            line_buff=0.10,
            alignment=align_key,
            max_lines=eff_lines,
            allow_latin=allow_latin,
            prefer_full_width=True,
        )
        if float(mob.width) > inner_w + 1e-4 and word_count > eff_lines:
            mob = ar_paragraph(
                caption_str,
                max_width=inner_w,
                size=safe_pt,
                color=ensure_contrast(caption_color, strip_fill),
                line_buff=0.10,
                alignment=align_key,
                max_lines=max(eff_lines + 1, min(4, word_count)),
                allow_latin=allow_latin,
                prefer_full_width=True,
            )
        if float(mob.width) > inner_w + 1e-4:
            mob.scale_to_fit_width(inner_w)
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
        card = Group(img, frame)
    else:
        card = photo
        ref_w = float(card[1].width) if len(getattr(card, "submobjects", ())) >= 2 else float(card.width)
        lab = _build_caption(ref_w)

    photo_ref = card[1] if len(getattr(card, "submobjects", ())) >= 2 else card
    card_w = float(photo_ref.width)
    card_h = float(photo_ref.height)
    inner_w = max(0.8, card_w - 2.0 * safe_pad_x)
    if float(lab.width) > inner_w + 1e-4:
        lab.scale_to_fit_width(inner_w)
    max_scrim_h = max(0.55, card_h * 0.45)
    if float(lab.height) + 2.0 * safe_pad_y > max_scrim_h:
        lab.scale_to_fit_height(max(0.28, max_scrim_h - 2.0 * safe_pad_y))
    strip_h = min(card_h, max(0.78, float(lab.height) + 2.0 * safe_pad_y))
    strip = Rectangle(
        width=card_w,
        height=strip_h,
        fill_color=strip_fill,
        fill_opacity=strip_opacity,
        stroke_width=0,
    )
    strip.align_to(photo_ref, DOWN).align_to(photo_ref, LEFT)

    cy = float(strip.get_center()[1])
    if align_key == "RIGHT":
        cx = float(strip.get_right()[0]) - safe_pad_x - float(lab.width) / 2.0
    elif align_key == "LEFT":
        cx = float(strip.get_left()[0]) + safe_pad_x + float(lab.width) / 2.0
    else:
        cx = float(strip.get_center()[0])
    lab.move_to([cx, cy, float(lab.get_center()[2])])

    framed = Group(card, strip, lab)
    framed.card = card
    framed.strip = strip
    framed.caption = lab
    framed._framed_photo_spec = {
        "photo_ref": photo_ref,
        "strip_h": strip_h,
        "strip_fill": strip_fill,
        "strip_opacity": strip_opacity,
        "safe_pad_x": safe_pad_x,
        "align_key": align_key,
    }
    return framed


__all__ = [
    "CARD_DEFAULT_PAD_Y", "CARD_MIN_PAD_Y", "CARD_DEFAULT_TOP_PAD", "CARD_MIN_TOP_PAD",
    "info_card", "glass_card", "stat_card", "comparison_columns",
    "compare_card", "card_row", "speaker_portrait_split",
    "equalize_card_heights", "framed_labeled_photo",
]
