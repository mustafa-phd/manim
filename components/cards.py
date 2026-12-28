"""Parameterized card, metric plaque, and document sheet components.

Designed to eliminate repeated card/panel boilerplate across shots01..14
while enforcing WCAG 2.2 AA contrast and RTL visual hierarchy.
"""
import math
from pathlib import Path

from manim import (DOWN, LEFT, ORIGIN, OUT, RIGHT, UP, Group, ImageMobject, Line,
                   Prism, Rectangle, RoundedRectangle, VGroup)

from components.arabic import ar_bullets, ar_paragraph
from components.badges import (CORAL, CREAM, GOLD, SKY, TEAL, big, bignum,
                               divider, emblem_medallion, ensure_contrast,
                               fit_arabic_text, institutional_seal, pct_num,
                               safe_deep_icon)
from components.layout import fit as _fit_mob
from components.plates import atomic_save_image as atomic_save_image
from components.tokens import (C, MIN_FONT_SIZE, WCAG_AA_LARGE,
                               alpha_composite_hex, contrast_ratio,
                               safe_ui_opacity as _safe_ui_opacity,
                               ui_color as _ui_color)


def _build_card_shell(
    width,
    height,
    radius,
    fill,
    opacity,
    accent,
    *,
    bevel=True,
    depth_3d=False,
    accent_bar="top",
    stroke_color=None,
    stroke_width=2.4,
    stroke_opacity=1.0,
):
    """Build clean, uncluttered card backing with WCAG-verified stroke and crisp top/right accent bar."""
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
    if not bevel and not depth_3d and accent_bar is None:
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
    if bevel and accent_bar in ("top", "both"):
        bevel_op = _safe_ui_opacity(accent_col, eff_bg, 0.95)
        top_bevel = RoundedRectangle(
            corner_radius=0.03, width=max(0.4, width - radius * 2.2), height=0.055,
            fill_color=accent_col, fill_opacity=bevel_op, stroke_width=0,
        )
        top_bevel.move_to([0, bg.get_top()[1] - 0.04, z_bar])
        layers.append(top_bevel)
    if accent_bar in ("right", "both"):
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
              title_size=46, sub_size=38, radius=0.22, bevel=True, depth_3d=False,
              aligned_edge=RIGHT, accent_bar="right"):
    """Parameterized institutional Arabic info card with RTL right-alignment, crisp accent bar, and optional 3D bevel."""
    eff_bg = alpha_composite_hex(fill, C.BG, opacity)
    fg_title = ensure_contrast(CREAM, eff_bg)
    safe_accent = _ui_color(accent, eff_bg)
    safe_title_pt = max(MIN_FONT_SIZE, int(title_size))
    safe_sub_pt = max(MIN_FONT_SIZE, int(sub_size))
    is_right = bool(aligned_edge is RIGHT or (hasattr(aligned_edge, "__len__") and aligned_edge[0] > 0.5))
    right_pad = 0.44 if accent_bar in ("right", "both") else 0.34
    max_inner = max(2.2, float(width) - right_pad - 0.36)

    parts = []
    t_mob = fit_arabic_text(
        title, max_width=max_inner - (0.82 if (icon_name and is_right) else 0.0),
        size=safe_title_pt, color=fg_title, max_lines=2, aligned_edge=aligned_edge,
    )
    if icon_name and is_right:
        ic = safe_deep_icon(icon_name, safe_accent, eff_bg, height=0.58)
        t_mob.next_to(ic, LEFT, buff=0.22)
        ic.set_y(t_mob.get_center()[1])
        parts.append(Group(t_mob, ic))
    else:
        if icon_name:
            parts.append(safe_deep_icon(icon_name, safe_accent, eff_bg, height=0.72))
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

    content = Group(*parts).arrange(DOWN, buff=0.22, aligned_edge=aligned_edge)
    w = max(float(width), content.width + right_pad + 0.38)
    h = max(float(min_height), content.height + 0.66)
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
        "top_pad": 0.30,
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
    title_size=44,
    body_size=38,
    radius=0.22,
    accent_bar="right",
    aligned_edge=RIGHT,
    content_align="center",
):
    """Bounded translucent glass card with crisp right/top accent bar, tight mobile padding,
    optional vertical height budget (`max_height` / `height_budget`), and strict border containment."""
    eff_bg = alpha_composite_hex(fill, C.BG, opacity)
    safe_accent = _ui_color(accent, eff_bg)
    fg_title = ensure_contrast(CREAM, eff_bg)
    fg_body = ensure_contrast(C.TEXT_SOFT, eff_bg)
    is_right = bool(aligned_edge is RIGHT or (hasattr(aligned_edge, "__len__") and aligned_edge[0] > 0.5))

    budget = _resolve_height_budget(max_height=max_height, height_budget=height_budget)
    right_pad = 0.38 if accent_bar in ("right", "both") else 0.28
    left_pad = 0.28
    section_buff = 0.12 if budget is not None else 0.14
    line_buff = 0.10 if budget is not None else 0.12
    item_buff = 0.12 if budget is not None else 0.14
    pad_y = 0.28 if budget is not None else 0.36
    top_pad = 0.16 if budget is not None else 0.20
    max_inner = max(2.2, float(width) - right_pad - left_pad)

    parts = []
    if icon_name:
        ic = safe_deep_icon(icon_name, safe_accent, eff_bg, height=0.50)
        t_mob = fit_arabic_text(
            str(title),
            max_width=max(1.8, max_inner - ic.width - 0.20),
            size=max(MIN_FONT_SIZE, int(title_size)),
            color=fg_title,
            bg=eff_bg,
            max_lines=2,
            aligned_edge=aligned_edge,
        )
        t_mob.next_to(ic, LEFT, buff=0.18)
        ic.set_y(t_mob.get_center()[1])
        parts.append(Group(t_mob, ic))
    else:
        parts.append(
            fit_arabic_text(
                str(title),
                max_width=max_inner,
                size=max(MIN_FONT_SIZE, int(title_size)),
                color=fg_title,
                bg=eff_bg,
                max_lines=2,
                aligned_edge=aligned_edge,
            )
        )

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
            pad_y = max(0.20, budget - content.height)
            top_pad = min(top_pad, pad_y * 0.5)
        if content.height + 0.20 > budget + 1e-4:
            budget_exceeded = True

    # Guarantee shell strictly encloses all Arabic text on all 4 sides
    w = max(float(width), float(content.width) + right_pad + left_pad)
    eff_min_h = min(float(min_height), budget) if budget is not None else float(min_height)
    raw_h = max(eff_min_h, float(content.height) + max(0.20, pad_y))
    h = min(budget, raw_h) if (budget is not None and not budget_exceeded) else raw_h

    border_op = _safe_ui_opacity(C.BORDER, eff_bg, 0.55)
    shell = _build_card_shell(
        w, h, radius, fill, opacity, safe_accent,
        bevel=(accent_bar in ("top", "both")),
        depth_3d=False,
        accent_bar=accent_bar,
        stroke_color=C.BORDER,
        stroke_width=1.6,
        stroke_opacity=border_op,
    )
    shell_rect = getattr(shell, "bg", shell)
    cx = (shell_rect.get_right()[0] - right_pad - content.width / 2.0) if is_right else 0.0
    if content_align == "top":
        eff_top_pad = min(top_pad, max(0.10, (h - float(content.height)) / 2.0))
        cy = shell_rect.get_top()[1] - eff_top_pad - content.height / 2.0
    else:
        cy = 0.0
    content.move_to([cx, cy, 0.0])

    card = Group(shell, content)
    card.shell = shell
    card.content = content
    card._height_budget_exceeded = budget_exceeded
    card._glass_spec = {
        "kind": "glass",
        "width": w,
        "height": h,
        "radius": radius,
        "fill": fill,
        "opacity": opacity,
        "accent": safe_accent,
        "bevel": accent_bar in ("top", "both"),
        "depth_3d": False,
        "accent_bar": accent_bar,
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
    h = max(min_height, content.height + 0.65)
    bg = _build_card_shell(
        w, h, radius, fill, opacity, accent, bevel=bevel, depth_3d=depth_3d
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
        "bevel": bevel,
        "depth_3d": depth_3d,
        "accent_bar": "top",
        "stroke_color": None,
        "stroke_width": 2.4,
        "stroke_opacity": 1.0,
        "right_pad": 0.30,
        "left_pad": 0.30,
        "top_pad": 0.30,
        "is_right": False,
        "content_align": "center",
    }
    return card


def compare_card(right_title, left_title, right_accent=GOLD, left_accent=CORAL,
                 right_sub=None, left_sub=None, card_width=5.4, buff=0.55,
                 bevel=True, depth_3d=False):
    """Side-by-side RTL comparison pair (first/right card lands on the right) with equalized heights."""
    r_card = info_card(
        right_title, subtitle=right_sub, accent=right_accent, width=card_width,
        bevel=bevel, depth_3d=depth_3d,
    )
    l_card = info_card(
        left_title, subtitle=left_sub, accent=left_accent, width=card_width,
        bevel=bevel, depth_3d=depth_3d,
    )
    equalize_card_heights([r_card, l_card])
    return Group(l_card, r_card).arrange(RIGHT, buff=buff, aligned_edge=UP)


def _get_card_spec(card):
    """Return the mutable shell spec dict for a `glass_card`, `info_card`, or `stat_card`, or None."""
    for attr in ("_glass_spec", "_info_spec", "_stat_spec"):
        spec = getattr(card, attr, None)
        if spec is not None:
            return spec
    return None


def _resize_card_height(card, target_h):
    """Rebuild a `glass_card`, `info_card`, or `stat_card` shell IN-PLACE to `target_h` without re-rendering text."""
    spec = _get_card_spec(card)
    if not spec:
        return card
    content = getattr(card, "content", None)
    if content is None:
        return card
    min_safe_h = float(content.height) + 0.20
    eff_h = max(float(target_h), min_safe_h)
    if abs(eff_h - float(spec["height"])) <= 1e-3:
        return card

    prev_cx = float(card.get_center()[0])
    prev_top = float(card.get_top()[1])
    prev_cy = float(card.get_center()[1])

    new_shell = _build_card_shell(
        spec["width"],
        eff_h,
        spec["radius"],
        spec["fill"],
        spec["opacity"],
        spec["accent"],
        bevel=spec.get("bevel", spec["accent_bar"] in ("top", "both")),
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
        top_pad = min(float(spec.get("top_pad", 0.20)), max(0.10, (eff_h - float(content.height)) / 2.0))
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
    """Equalize shell heights across sibling `glass_card`/`info_card` instances in-place."""
    resizable = [c for c in cards if _get_card_spec(c) is not None]
    if len(resizable) < 2 and target_height is None:
        return list(cards)
    if not resizable:
        return list(cards)
    min_required = max(float(c.content.height) + 0.20 for c in resizable)
    natural_h = max(float(_get_card_spec(c)["height"]) for c in resizable)
    if target_height is not None:
        eff_h = max(min_required, float(target_height))
    else:
        eff_h = max(min_required, natural_h)
    for c in resizable:
        _resize_card_height(c, eff_h)
    return list(cards)


def _compact_card_padding(mob, min_pad_y=0.22):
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
        accent_bar="both",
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
        accent_bar="both",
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
    pad_y=0.16,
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
    safe_pad_y = max(0.12, float(pad_y))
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
    eff_bg = alpha_composite_hex(fill, C.BG, opacity)
    fg_main = ensure_contrast(CREAM, eff_bg)
    fg_muted = ensure_contrast(C.TEXT_SOFT, eff_bg)
    safe_accent = ensure_contrast(accent, eff_bg, large=True, fallbacks=(C.GOLD, C.BORDER, C.CREAM))
    safe_accent_txt = ensure_contrast(accent, eff_bg)
    safe_seal_accent = ensure_contrast(seal_accent, eff_bg, large=True, fallbacks=(C.CORAL, C.GOLD, C.CREAM))

    # 1. Top RTL meta bar: primary issuer right (with optional duotone icon), secondary reference left
    kicker_txt = fit_arabic_text(kicker, max_width=inner_w * 0.50, size=MIN_FONT_SIZE, color=safe_accent_txt, max_lines=2)
    if kicker_icon:
        k_ic = safe_deep_icon(kicker_icon, safe_accent, eff_bg, height=0.38)
        kicker_mob = VGroup(kicker_txt, k_ic).arrange(RIGHT, buff=0.20)
    else:
        kicker_mob = kicker_txt
    _fit_mob(kicker_mob, max_width=inner_w * 0.52, min_font_size=MIN_FONT_SIZE)

    meta_items = [kicker_mob]
    if secondary_prefix or secondary_number:
        sec_parts = []
        if secondary_number:
            sec_parts.append(bignum(str(secondary_number), size=MIN_FONT_SIZE, color=ensure_contrast(SKY, eff_bg)))
        if secondary_prefix:
            sec_parts.append(fit_arabic_text(secondary_prefix, max_width=inner_w * 0.36, size=MIN_FONT_SIZE, color=fg_muted, max_lines=2))
        sec_mob = VGroup(*sec_parts).arrange(RIGHT, buff=0.18)
        _fit_mob(sec_mob, max_width=inner_w * 0.44, min_font_size=MIN_FONT_SIZE)
        meta_items.append(sec_mob)
    else:
        sec_mob = None

    top_rule_op = _safe_ui_opacity(safe_accent, eff_bg, 0.85)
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
    _fit_mob(hero_mob, max_width=inner_w * 0.88, min_font_size=MIN_FONT_SIZE)

    # 3. Bottom institutional status seal
    seal_mob = None
    bot_rule = None
    if seal_text:
        bot_rule_op = _safe_ui_opacity(safe_seal_accent, eff_bg, 0.92)
        bot_rule = divider(color=safe_seal_accent, width=min(3.6, inner_w * 0.40),
                           stroke_width=2.5, opacity=bot_rule_op, bg=eff_bg)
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
        _safe_ui_opacity(safe_accent, eff_bg, 0.95),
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
    "info_card", "glass_card", "stat_card", "compare_card", "comparison_columns",
    "equalize_card_heights", "framed_labeled_photo", "paper_sheet", "decree_card",
]
