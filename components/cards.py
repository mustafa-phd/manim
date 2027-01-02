"""Lean opt-in panel container, RTL grid, smartphone mockup, and editorial layout helpers.

Preserves boxless-by-default editorial layouts while offering one standardized
opt-in `panel()` primitive alongside `RTLGrid`/`rtl_grid`, `equalize_card_heights`,
`card_row`, `layout_portrait_shot`, `smartphone_mockup`, and editorial callout/column helpers.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from manim import (
    DOWN,
    LEFT,
    ORIGIN,
    OUT,
    RIGHT,
    UP,
    Arc,
    Circle,
    Dot,
    Group,
    Line,
    Rectangle,
    RoundedRectangle,
    VGroup,
)

from components.arabic import default_kufi_weight, ar_paragraph, ar_title
from components.badges import bignum, fit_arabic_text, icon_text_row, pct_num, qmark, safe_deep_icon
from components.layout import (
    LayoutOverflowError,
    SAFE_X,
    SAFE_Y,
    SAFE_Y_BOTTOM,
    align_opposite_y,
    resolve_primary_visual_target,
    ar_single_label,
    centered_stack,
    divider,
    fit as _fit_mob,
    mark_lint_ignore,
    mini_meter,
    place_rtl,
    register_card_compactor,
    rtl_row,
    rtl_stack,
    scaled_ar_label,
)
from components.realmedia import PORTRAIT_ASPECT_RATIO, enforce_uniform_portrait_dimensions
from components.three_d import faceted_prism
from components.tokens import (
    C,
    MAIN_TITLE_DEFAULT_PT,
    MIN_FONT_SIZE,
    SAFE_CONTENT_WIDTH,
    SCALE_HIERARCHY,
    SIZE,
    WCAG_AA_LARGE,
    alpha_composite_hex,
    contrast_ratio,
    enforce_typography_hierarchy,
    fit_box_with_font_tracking,
    safe_ui_opacity as _safe_ui_opacity,
    scale_with_font_tracking,
    text_color as _text_color,
    ui_color as _ui_color,
)

CARD_MIN_PAD_Y = 0.48
CARD_DEFAULT_TOP_PAD = 0.30


def build_card_shell(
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
    stroke_width=1.8,
    stroke_opacity=1.0,
):
    """Build clean RTL card/panel backing with WCAG-verified stroke and optional right-edge accent bar."""
    eff_bg = alpha_composite_hex(fill, C.BG, opacity)
    accent_col = _ui_color(accent, eff_bg)
    if contrast_ratio(accent_col, C.BG) < WCAG_AA_LARGE:
        accent_col = _ui_color(accent_col, C.BG)
    border_col = _ui_color(stroke_color, eff_bg) if stroke_color is not None else accent_col
    bg = RoundedRectangle(
        corner_radius=radius,
        width=width,
        height=height,
        fill_color=fill,
        fill_opacity=opacity,
        stroke_color=border_col,
        stroke_width=stroke_width,
        stroke_opacity=stroke_opacity,
    )
    use_right_bar = accent_bar is not None and accent_bar != "none"
    if not depth_3d and not use_right_bar:
        bg.bg = bg
        return bg

    layers = []
    if depth_3d:
        plinth = faceted_prism(
            [width, height, 0.24],
            C.SHADOW,
            fill_opacity=1.0,
            edge_stroke_width=0.6,
            edge_stroke_opacity=0.60,
        )
        plinth.shift(-OUT * 0.14)
        plinth._is_3d = True
        layers.append(plinth)
    else:
        shadow = RoundedRectangle(
            corner_radius=radius,
            width=width + 0.04,
            height=height + 0.04,
            fill_color=C.SHADOW,
            fill_opacity=0.34,
            stroke_width=0,
        ).shift([0.05, -0.06, 0])
        layers.append(shadow)

    layers.append(bg)
    z_bar = 0.02 if depth_3d else 0.0
    if use_right_bar:
        bar_op = _safe_ui_opacity(accent_col, eff_bg, 0.98)
        right_bar = RoundedRectangle(
            corner_radius=0.025,
            width=0.05,
            height=max(0.5, height - radius * 1.5),
            fill_color=accent_col,
            fill_opacity=bar_op,
            stroke_width=0,
        )
        right_bar.move_to([bg.get_right()[0] - 0.095, bg.get_center()[1], z_bar])
        layers.append(right_bar)
    shell = VGroup(*layers)
    shell.bg = bg
    return shell


def _get_card_spec(card):
    """Return the mutable shell spec dict for a `panel` or `kpi_badge`."""
    for attr in ("_panel_spec", "_kpi_spec"):
        spec = getattr(card, attr, None)
        if spec is not None:
            return spec
    return None


def _rebuild_card_shell_in_place(
    card,
    spec: dict,
    content,
    *,
    width: float,
    height: float,
    anchor_top: bool = False,
) -> None:
    """Rebuild a card's shell geometry in-place at `(width, height)` while preserving its screen anchor."""
    prev_cx = float(card.get_center()[0])
    prev_cy = float(card.get_center()[1])
    prev_top = float(card.get_top()[1])
    right_pad = float(spec.get("right_pad", 0.34))
    new_shell = build_card_shell(
        width,
        height,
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
            0.24,
            min(float(spec.get("top_pad", CARD_DEFAULT_TOP_PAD)), (float(height) - float(content.height)) / 2.0),
        )
        cy = shell_rect.get_top()[1] - top_pad - content.height / 2.0
    else:
        cy = 0.0
    content.move_to([cx, cy, z_content])

    card.set_submobjects([new_shell, content])
    card.shell = new_shell
    card.bg = shell_rect
    card.content = content
    spec["width"] = float(width)
    spec["height"] = float(height)
    if anchor_top and spec.get("content_align") == "top":
        card.shift([prev_cx - float(card.get_center()[0]), prev_top - float(card.get_top()[1]), 0.0])
    else:
        card.shift([prev_cx - float(card.get_center()[0]), prev_cy - float(card.get_center()[1]), 0.0])


def _resize_card_height(card, target_h, *, min_pad_y=None):
    """Rebuild a `panel` or `kpi_badge` shell IN-PLACE to `target_h`."""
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
            corner_radius=0.025,
            width=0.05,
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
        card.set_submobjects([new_shell, accent_strip, content])
        card.shell = new_shell
        card.accent_bar = accent_strip
        card.content = content
        spec["height"] = eff_h
        card.shift([prev_cx - float(card.get_center()[0]), prev_cy - float(card.get_center()[1]), 0.0])
        return card

    _rebuild_card_shell_in_place(card, spec, content, width=spec["width"], height=eff_h, anchor_top=True)
    return card


def equalize_card_heights(cards, target_height=None):
    """Equalize heights across sibling `panel`, `kpi_badge`, and framed portrait cards in-place."""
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
        portrait_mobs = [getattr(c, "portrait", c) for c in portraits]
        p_h = float(target_height) if target_height is not None else max(float(p.height) for p in portrait_mobs)
        ref = portrait_mobs[0]
        ref_ratio = (float(ref.width) / float(ref.height)) if float(ref.height) > 1e-6 else PORTRAIT_ASPECT_RATIO
        p_w = p_h * ref_ratio
        enforce_uniform_portrait_dimensions(portrait_mobs, width=p_w, height=p_h)
        for c in portraits:
            if hasattr(c, "portrait") and hasattr(c, "caption"):
                c.caption.next_to(c.portrait, DOWN, buff=0.14)
                c.caption.set_x(float(c.portrait.get_center()[0]))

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


def card_row(
    cards,
    *,
    buff=0.40,
    aligned_edge=ORIGIN,
    target_height=None,
    rtl=True,
    align_content_top=True,
    max_width=SAFE_CONTENT_WIDTH,
):
    """Equalize heights across sibling cards/panels in a row.

    In RTL mode (`rtl=True`, default), `cards[0]` sits on the RIGHT and `cards[-1]` on the LEFT.
    Respects the 80% safe content width (`SAFE_CONTENT_WIDTH = 11.38`, ~10% side margins).
    """
    raw_items = list(cards)
    if len(raw_items) >= 2:
        _unify_sibling_card_icons(raw_items)
    if align_content_top and len(raw_items) >= 2:
        for c in raw_items:
            spec = _get_card_spec(c)
            if spec is not None and spec.get("kind") == "panel":
                spec["content_align"] = "top"
    items = equalize_card_heights(raw_items, target_height=target_height)
    if align_content_top and len(items) >= 2:
        row_top_cards = [
            c for c in items
            if (_get_card_spec(c) or {}).get("kind") == "panel" and hasattr(c, "content")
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
    if max_width is not None and float(max_width) > 0 and float(row.width) > float(max_width) + 1e-4:
        _fit_mob(row, max_width=float(max_width), min_font_size=MIN_FONT_SIZE)
    row.cards = items
    return row


def _center_shorter_column_vertically(a_mobs, b_mobs, y_bot: float, y_top: float, *, pin_first_top: bool = False) -> None:
    """Auto-center the opposite column against the primary visual within [y_bot, y_top].

    When `pin_first_top=True` (flush-top right portraits), `a_mobs` stays anchored at the top
    and `b_mobs` centers vertically on `a_mobs`'s primary visual (ignoring caption stacks)
    whenever `b_mobs` is shorter than `a_mobs`.
    """
    def _span(mobs):
        top = max(float(m.get_top()[1]) for m in mobs)
        bot = min(float(m.get_bottom()[1]) for m in mobs)
        return bot, top, top - bot, (top + bot) / 2.0

    def _primary_cy(mobs, fallback_cy: float) -> float:
        if len(mobs) == 1:
            vis = resolve_primary_visual_target(mobs[0])
            if vis is not None:
                return float(vis.get_y())
        return fallback_cy

    ab, at, ah, acy = _span(a_mobs)
    bb, bt, bh, bcy = _span(b_mobs)
    if ah > bh + 1e-4:
        target_cy = _primary_cy(a_mobs, acy)
        shorter, sb, st, cur_cy = b_mobs, bb, bt, bcy
    elif bh > ah + 1e-4:
        if pin_first_top:
            return
        target_cy = _primary_cy(b_mobs, bcy)
        shorter, sb, st, cur_cy = a_mobs, ab, at, acy
    else:
        return
    dy = max(y_bot - sb, min(y_top - st, target_cy - cur_cy))
    if abs(dy) > 1e-4:
        for m in shorter:
            m.shift(UP * dy)


def _portrait_grid_full_header(grid, portrait, title_mob, secondary_block, accent, portrait_gap, header_gap):
    safe_x, safe_top, safe_bot = grid.safe_x, grid.safe_y_top, grid.bottom_floor
    col_left = -safe_x
    logo_safe_title_w = max(4.0, safe_x - grid.LOGO_CLEAR_LEFT_X)
    if float(title_mob.width) > logo_safe_title_w + 1e-4:
        fit_box_with_font_tracking(title_mob, max_width=logo_safe_title_w)
    title_mob._is_header_text = title_mob._is_main_title = True
    title_accent = divider(color=accent, width=min(2.15, max(1.2, float(title_mob.width) * 0.42)), height=0.055, style="bar", opacity=0.92)
    title_group = rtl_stack(title_mob, title_accent, buff=0.11, aligned_edge=RIGHT)
    title_group.next_to([safe_x - float(title_group.width) / 2.0, safe_top - float(title_group.height) / 2.0, 0.0], ORIGIN, buff=0)
    if float(title_group.get_left()[0]) < grid.LOGO_CLEAR_LEFT_X:
        title_group.shift(RIGHT * (grid.LOGO_CLEAR_LEFT_X - float(title_group.get_left()[0])))

    body_top = float(title_group.get_bottom()[1]) - float(header_gap)
    body_avail_h = max(1.0, body_top - safe_bot)
    if float(portrait.height) > body_avail_h and float(portrait.height) > 1e-6:
        fit_box_with_font_tracking(portrait, max_height=body_avail_h)
    portrait.next_to([safe_x - float(portrait.width) / 2.0, body_top - float(portrait.height) / 2.0, 0.0], ORIGIN, buff=0)
    if float(portrait.get_bottom()[1]) < safe_bot:
        portrait.shift(UP * (safe_bot - float(portrait.get_bottom()[1])))

    col_right = float(portrait.get_left()[0]) - float(portrait_gap)
    sec_budget_w = max(2.0, col_right - col_left)
    fit_box_with_font_tracking(secondary_block, max_width=sec_budget_w, max_height=body_avail_h)
    secondary_block.next_to([col_right - float(secondary_block.width) / 2.0, body_top - float(secondary_block.height) / 2.0, 0.0], ORIGIN, buff=0)
    if float(secondary_block.get_bottom()[1]) < safe_bot:
        secondary_block.shift(UP * (safe_bot - float(secondary_block.get_bottom()[1])))
    if float(secondary_block.get_left()[0]) < col_left:
        secondary_block.shift(RIGHT * (col_left - float(secondary_block.get_left()[0])))
    _center_shorter_column_vertically((portrait,), (secondary_block,), safe_bot, body_top, pin_first_top=True)
    title_group.full_width_header = True
    secondary_block.column_budget = sec_budget_w
    return title_group, secondary_block


def _portrait_grid_column_header(grid, portrait, title_mob, secondary_block, accent, portrait_gap, title_gap):
    safe_x, safe_top, safe_bot = grid.safe_x, grid.safe_y_top, grid.bottom_floor
    col_left = -safe_x
    body_avail_h = max(1.0, safe_top - safe_bot)
    if float(portrait.height) > body_avail_h and float(portrait.height) > 1e-6:
        fit_box_with_font_tracking(portrait, max_height=body_avail_h)
    # Portrait sits flush-top on the right edge inside 10% safe margins.
    portrait.next_to([safe_x - float(portrait.width) / 2.0, safe_top - float(portrait.height) / 2.0, 0.0], ORIGIN, buff=0)
    if float(portrait.get_bottom()[1]) < safe_bot:
        portrait.shift(UP * (safe_bot - float(portrait.get_bottom()[1])))

    col_right = float(portrait.get_left()[0]) - float(portrait_gap)
    sec_budget_w = max(2.0, col_right - col_left)
    logo_safe_title_w = max(3.5, col_right - grid.LOGO_CLEAR_LEFT_X)
    if float(title_mob.width) > logo_safe_title_w + 1e-4:
        fit_box_with_font_tracking(title_mob, max_width=logo_safe_title_w)
    title_accent = divider(color=accent, width=min(2.15, max(1.2, float(title_mob.width) * 0.42)), height=0.055, style="bar", opacity=0.92)
    title_group = rtl_stack(title_mob, title_accent, buff=0.11, aligned_edge=RIGHT)
    title_top = min(safe_top - 0.04, float(portrait.get_top()[1]) - 0.04)
    title_group.next_to([col_right - float(title_group.width) / 2.0, title_top - float(title_group.height) / 2.0, 0.0], ORIGIN, buff=0)

    sec_top = float(title_group.get_bottom()[1]) - float(title_gap)
    fit_box_with_font_tracking(secondary_block, max_width=sec_budget_w, max_height=max(1.0, sec_top - safe_bot))
    secondary_block.next_to([col_right - float(secondary_block.width) / 2.0, sec_top - float(secondary_block.height) / 2.0, 0.0], ORIGIN, buff=0)
    if float(secondary_block.get_bottom()[1]) < safe_bot:
        secondary_block.shift(UP * (safe_bot - float(secondary_block.get_bottom()[1])))
    if float(secondary_block.get_left()[0]) < col_left:
        secondary_block.shift(RIGHT * (col_left - float(secondary_block.get_left()[0])))
    _center_shorter_column_vertically((portrait,), (title_group, secondary_block), safe_bot, safe_top, pin_first_top=True)
    title_group.full_width_header = False
    secondary_block.column_budget = sec_budget_w
    return title_group, secondary_block


def layout_portrait_shot(
    first,
    second,
    title_mob=None,
    secondary_block=None,
    *,
    accent: str = C.GOLD,
    portrait_gap: float = 0.50,
    title_gap: float = 0.64,
    header_gap: float = 0.24,
    full_width_header: bool = True,
    portrait_side: str = "RIGHT",
    buff: float = 0.45,
    max_width: float | None = SAFE_CONTENT_WIDTH,
    aligned_edge=ORIGIN,
    enforce_hierarchy: bool = True,
):
    """Unified RTL portrait layout primitive supporting 4-arg grid mode and 2-arg split mode."""
    if title_mob is not None and secondary_block is not None:
        if full_width_header:
            return _portrait_grid_full_header(first, second, title_mob, secondary_block, accent, portrait_gap, header_gap)
        return _portrait_grid_column_header(first, second, title_mob, secondary_block, accent, portrait_gap, title_gap)

    portrait_mob, content_mob = first, second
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
                scale_with_font_tracking(portrait_mob, scale_up)
    ordered = [content_mob, portrait_mob] if side == "RIGHT" else [portrait_mob, content_mob]
    kw = {"aligned_edge": aligned_edge} if aligned_edge is not None else {}
    row = Group(*ordered).arrange(RIGHT, buff=float(buff), **kw)
    if max_width is not None and float(max_width) > 0 and float(row.width) > float(max_width) + 1e-4:
        _fit_mob(row, max_width=float(max_width), min_font_size=MIN_FONT_SIZE)
    row.portrait_mob, row.content_mob, row.portrait_side = portrait_mob, content_mob, side
    return row


def _tighten_card_width(card, target_w):
    """Rebuild a `panel` shell IN-PLACE to a narrower `target_w` when its content already fits."""
    spec = _get_card_spec(card)
    if not spec or spec.get("kind") != "panel":
        return False
    content = getattr(card, "content", None)
    if content is None:
        return False
    right_pad = float(spec.get("right_pad", 0.34))
    left_pad = float(spec.get("left_pad", 0.34))
    min_safe_w = float(content.width) + right_pad + left_pad
    eff_w = max(float(target_w), min_safe_w)
    if eff_w >= float(spec["width"]) - 0.04:
        return False

    _rebuild_card_shell_in_place(card, spec, content, width=eff_w, height=spec["height"], anchor_top=False)
    return True


def _compact_card_padding(mob, min_pad_y=0.56):
    """Compact excess vertical shell padding on any `panel`/`kpi_badge` in `mob`."""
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


register_card_compactor(_compact_card_padding)


class RTLGrid:
    """Clean, mobile-first 16:9 RTL composition grid bounded by exact 10% SMPTE safe margins
    (`x in [-5.69, +5.69]`, `y in [-3.20, +3.20]`).
    """

    LOGO_CLEAR_LEFT_X = -3.85
    DEFAULT_PRIMARY_RATIO = SCALE_HIERARCHY.primary_ratio

    def __init__(
        self,
        *,
        safe_x: float = SAFE_X,
        safe_y_top: float = SAFE_Y,
        bottom_floor: float = SAFE_Y_BOTTOM,
    ):
        self.safe_x = float(safe_x)
        self.safe_y_top = float(safe_y_top)
        self.bottom_floor = float(bottom_floor)

    @property
    def width(self) -> float:
        return 2.0 * self.safe_x

    @property
    def height(self) -> float:
        return self.safe_y_top - self.bottom_floor

    def header_zone(
        self,
        title: str,
        *,
        subtitle: str | None = None,
        kicker: str | None = None,
        accent: str = C.GOLD,
        title_size: int = MAIN_TITLE_DEFAULT_PT,
        sub_size: int = 32,
        kicker_size: int = 32,
        max_title_lines: int = 1,
        bg: str = C.BG,
    ):
        """Build a right-aligned single-line RTL shot header flush to `safe_x`, clearing the top-left logo."""
        max_header_w = max(4.0, self.safe_x - self.LOGO_CLEAR_LEFT_X)
        # Lock all main shot headers to MAIN_TITLE_DEFAULT_PT (52pt bold) — no 48-54pt range drift.
        locked_title_pt = int(MAIN_TITLE_DEFAULT_PT)
        title_pt, sub_pt = enforce_typography_hierarchy(locked_title_pt, sub_size, min_step=8)
        title_pt, kicker_pt = enforce_typography_hierarchy(locked_title_pt, kicker_size, min_step=8)
        title_pt = locked_title_pt
        parts = []
        source_chunks = []
        kicker_mob = None
        if kicker:
            kicker_str = str(kicker).strip()
            kicker_mob = ar_paragraph(
                kicker_str,
                max_width=max_header_w,
                size=kicker_pt,
                color=_ui_color(accent, bg),
                alignment="RIGHT",
                max_lines=1,
                strict_single_line=True,
            )
            kicker_mob._is_header_text = True
            if not getattr(kicker_mob, "source_text", None):
                kicker_mob.source_text = kicker_str
            parts.append(kicker_mob)
            source_chunks.append(kicker_str)
        title_str = str(title).strip()
        title_mob = ar_title(
            title_str,
            size=title_pt,
            color=_text_color(C.TEXT, bg),
            max_width=max_header_w,
            alignment="RIGHT",
            max_lines=int(max_title_lines),
            strict_single_line=bool(int(max_title_lines) == 1),
        )
        title_mob._is_header_text = True
        title_mob._is_main_title = True
        if not getattr(title_mob, "source_text", None):
            title_mob.source_text = title_str
        parts.append(title_mob)
        source_chunks.append(title_str)
        sub_mob = None
        if subtitle:
            sub_str = str(subtitle).strip()
            sub_mob = ar_paragraph(
                sub_str,
                max_width=max_header_w,
                size=sub_pt,
                color=_text_color(C.TEXT_SOFT, bg),
                alignment="RIGHT",
                max_lines=1,
                strict_single_line=True,
            )
            sub_mob._is_header_text = True
            if not getattr(sub_mob, "source_text", None):
                sub_mob.source_text = sub_str
            parts.append(sub_mob)
            source_chunks.append(sub_str)
        hdr = rtl_stack(*parts, buff=0.10, aligned_edge=RIGHT)
        place_rtl(
            hdr,
            x_right=self.safe_x,
            top_y=self.safe_y_top,
            bottom_floor=self.bottom_floor,
            max_width=max_header_w,
        )
        hdr.title_mob = title_mob
        hdr.subtitle_mob = sub_mob
        hdr.kicker_mob = kicker_mob
        hdr.source_text = " ".join(c for c in source_chunks if c)
        return hdr

    def body_bounds(self, header_mob=None, gap: float = 0.28) -> tuple[float, float, float, float]:
        """Return `(x_left, x_right, y_bottom, y_top)` for the safe body canvas."""
        y_top = (
            min(self.safe_y_top, float(header_mob.get_bottom()[1]) - float(gap))
            if header_mob is not None
            else self.safe_y_top
        )
        return (-self.safe_x, self.safe_x, self.bottom_floor, y_top)

    def column_budgets(
        self,
        columns: int = 2,
        *,
        buff: float = 0.50,
        ratios: tuple[float, ...] | None = None,
    ) -> tuple[float, ...]:
        """Return balanced column width budgets spanning the full 80% safe width (`2 * safe_x = 11.38`)."""
        n = max(1, int(columns))
        usable_w = max(1.0, self.width - float(buff) * (n - 1))
        if ratios is not None and len(ratios) == n:
            total = sum(max(1e-6, float(r)) for r in ratios)
            return tuple(round(usable_w * (max(1e-6, float(r)) / total), 4) for r in ratios)
        each = round(usable_w / float(n), 4)
        return tuple(each for _ in range(n))

    def _fit_body_mob_to_bounds(
        self, mob, avail_w: float, avail_h: float, *, header_mob, gap: float, y0: float, y1: float,
        fill_safe_width: bool, target_width_ratio: float | None,
    ) -> tuple[float, float]:
        """Scale/compact `mob` to fit safe body bounds, returning `(y1_eff, avail_h_eff)`."""
        if fill_safe_width or target_width_ratio is not None:
            ratio = 0.96 if target_width_ratio is None else max(0.50, min(1.0, float(target_width_ratio)))
            cur_w, cur_h = float(mob.width), float(mob.height)
            if 1e-4 < cur_w < avail_w * ratio - 1e-4 and cur_h > 1e-4:
                scale_up = min((avail_w * ratio) / cur_w, (avail_h * 0.98) / cur_h)
                if scale_up > 1.02:
                    scale_with_font_tracking(mob, scale_up)

        if mob.width > avail_w and mob.width > 0:
            _fit_mob(mob, max_width=avail_w, min_font_size=MIN_FONT_SIZE)
        if mob.height > avail_h and mob.height > 0 and mob.width > 0:
            _fit_mob(mob, max_width=mob.width * (avail_h / mob.height), min_font_size=MIN_FONT_SIZE)

        y1_eff, avail_h_eff = y1, avail_h
        if mob.height > avail_h_eff + 1e-4:
            if header_mob is not None and float(gap) > 0.12:
                _, _, _, y1_eff = self.body_bounds(header_mob=header_mob, gap=0.12)
                avail_h_eff = max(0.8, y1_eff - y0)
                if mob.height > avail_h_eff and mob.height > 0 and mob.width > 0:
                    _fit_mob(mob, max_width=mob.width * (avail_h_eff / mob.height), min_font_size=MIN_FONT_SIZE)
            if mob.height > avail_h_eff + 1e-4 and _compact_card_padding(mob, min_pad_y=0.22):
                if mob.height > avail_h_eff and mob.height > 0 and mob.width > 0:
                    _fit_mob(mob, max_width=mob.width * (avail_h_eff / mob.height), min_font_size=MIN_FONT_SIZE)
        return y1_eff, avail_h_eff

    @staticmethod
    def _clamp_and_verify_body_bounds(mob, x0: float, x1: float, y0: float, y1_eff: float, strict: bool) -> None:
        """Clamp `mob` inside `[x0, x1] x [y0, y1_eff]` and raise `LayoutOverflowError` if strict check fails."""
        if mob.get_right()[0] > x1:
            mob.shift(LEFT * (mob.get_right()[0] - x1))
        if mob.get_left()[0] < x0:
            mob.shift(RIGHT * (x0 - mob.get_left()[0]))
        if mob.get_top()[1] > y1_eff:
            mob.shift(DOWN * (mob.get_top()[1] - y1_eff))
        if mob.get_bottom()[1] < y0:
            mob.shift(UP * (y0 - mob.get_bottom()[1]))
        if strict and (
            float(mob.get_left()[0]) < x0 - 1e-3
            or float(mob.get_right()[0]) > x1 + 1e-3
            or float(mob.get_bottom()[1]) < y0 - 1e-3
            or float(mob.get_top()[1]) > y1_eff + 1e-3
        ):
            raise LayoutOverflowError(
                f"Body content bbox ([{mob.get_left()[0]:.2f}, {mob.get_right()[0]:.2f}] x "
                f"[{mob.get_bottom()[1]:.2f}, {mob.get_top()[1]:.2f}]) breaches safe body bounds "
                f"([{x0:.2f}, {x1:.2f}] x [{y0:.2f}, {y1_eff:.2f}])."
            )

    def place_in_body(
        self,
        mob,
        *,
        header_mob=None,
        gap: float = 0.28,
        align: str = "CENTER",
        valign: str = "CENTER",
        strict: bool = True,
        fill_safe_width: bool = False,
        target_width_ratio: float | None = None,
    ):
        """Fit and position ``mob`` strictly inside the safe body zone (`SAFE_X = 5.69`, 80% width)."""
        x0, x1, y0, y1 = self.body_bounds(header_mob=header_mob, gap=gap)
        avail_w, avail_h = max(1.0, x1 - x0), max(0.8, y1 - y0)
        y1_eff, avail_h_eff = self._fit_body_mob_to_bounds(
            mob, avail_w, avail_h, header_mob=header_mob, gap=gap, y0=y0, y1=y1,
            fill_safe_width=fill_safe_width, target_width_ratio=target_width_ratio,
        )
        if mob.width > avail_w + 1e-4 and strict:
            raise LayoutOverflowError(
                f"Body content width ({mob.width:.2f}) exceeds safe body span "
                f"({avail_w:.2f}, x=[{x0:.2f}, {x1:.2f}]) at MIN_FONT_SIZE={MIN_FONT_SIZE}pt; "
                "pass a narrower card width or reduce copy."
            )
        if mob.height > avail_h_eff + 1e-4 and strict:
            raise LayoutOverflowError(
                f"Body content height ({mob.height:.2f}) exceeds safe body span "
                f"({avail_h_eff:.2f}, y=[{y0:.2f}, {y1_eff:.2f}]) at MIN_FONT_SIZE={MIN_FONT_SIZE}pt; "
                "pass a tighter height_budget/max_height or reduce copy."
            )
        al, va = align.upper(), valign.upper()
        cx = (x1 - mob.width / 2.0) if al == "RIGHT" else ((x0 + mob.width / 2.0) if al == "LEFT" else (x0 + x1) / 2.0)
        cy = (y1_eff - mob.height / 2.0) if va == "TOP" else ((y0 + mob.height / 2.0) if va == "BOTTOM" else (y0 + y1_eff) / 2.0)
        mob.move_to([cx, cy, 0.0])
        self._clamp_and_verify_body_bounds(mob, x0, x1, y0, y1_eff, strict)
        return mob

    @staticmethod
    def _enforce_split_column_budgets(
        right_mob, left_mob, pri_budget: float, sec_budget: float, usable_w: float, avail_h: float,
        *, balanced: bool, enforce_hierarchy: bool, both_cards: bool,
    ) -> None:
        """Fit right/left split columns to their RTL hierarchy or balanced width budgets."""
        def _cap(mob, budget: float) -> None:
            if float(mob.width) > budget + 1e-4:
                _tighten_card_width(mob, budget)
                if float(mob.width) > budget + 1e-4:
                    _fit_mob(mob, max_width=budget, min_font_size=MIN_FONT_SIZE)

        if balanced:
            _cap(right_mob, pri_budget)
            _cap(left_mob, sec_budget)
        elif enforce_hierarchy:
            r_w, l_w = float(right_mob.width), float(left_mob.width)
            if l_w > sec_budget + 1e-4 and (l_w > r_w + 1e-4 or (r_w + l_w) > usable_w + 1e-4):
                _cap(left_mob, sec_budget)
                l_w = float(left_mob.width)
            if not both_cards and r_w > 1e-4 and r_w < l_w - 1e-4:
                r_h = max(1e-4, float(right_mob.height))
                target_w = min(pri_budget, max(l_w * 1.10, usable_w - l_w))
                target_up = min(target_w / r_w, (avail_h * 0.96) / r_h, 2.20)
                if target_up > 1.02:
                    scale_with_font_tracking(right_mob, target_up)
                    r_w = float(right_mob.width)
            if r_w > 1e-4 and l_w > r_w + 1e-4:
                _cap(left_mob, max(2.0, min(sec_budget, r_w * 0.88)))

    @staticmethod
    def _annotate_split_result(placed, right_mob, left_mob, pri_ratio: float, pri_budget: float, sec_budget: float, avail_w: float):
        placed.primary_mob, placed.secondary_mob = right_mob, left_mob
        placed.primary_ratio = pri_ratio
        placed.column_budgets = (pri_budget, sec_budget)
        placed.safe_width_utilization = round(float(placed.width) / avail_w, 4)
        return placed

    def split(
        self,
        right_mob,
        left_mob,
        *,
        buff: float = 0.50,
        header_mob=None,
        gap: float = 0.34,
        aligned_edge=ORIGIN,
        equalize_heights: bool = True,
        primary_ratio: float | None = None,
        enforce_hierarchy: bool = True,
        balanced: bool = False,
        strict: bool = True,
        align_y_target=None,
    ):
        """RTL 2-zone split across the 80% safe width (`SAFE_X = 5.69`, `11.38` span)."""
        x0, x1, y0, y1 = self.body_bounds(header_mob=header_mob, gap=gap)
        avail_w, avail_h = max(2.0, x1 - x0), max(1.0, y1 - y0)
        pri_ratio = 0.50 if (balanced and primary_ratio is None) else (self.DEFAULT_PRIMARY_RATIO if primary_ratio is None else float(primary_ratio))
        pri_ratio = max(0.40, min(0.75, pri_ratio))
        usable_w = max(2.0, avail_w - float(buff))
        pri_budget, sec_budget = usable_w * pri_ratio, usable_w * (1.0 - pri_ratio)
        both_cards = _get_card_spec(right_mob) is not None and _get_card_spec(left_mob) is not None

        self._enforce_split_column_budgets(
            right_mob, left_mob, pri_budget, sec_budget, usable_w, avail_h,
            balanced=balanced, enforce_hierarchy=enforce_hierarchy, both_cards=both_cards,
        )

        eff_buff = float(buff)
        if balanced:
            rem_w = avail_w - (float(right_mob.width) + float(left_mob.width))
            if rem_w > eff_buff + 0.10:
                eff_buff = min(rem_w, max(eff_buff, rem_w * 0.72))

        if equalize_heights:
            if both_cards:
                row = card_row([right_mob, left_mob], buff=eff_buff, aligned_edge=UP if aligned_edge is None else aligned_edge, rtl=True)
                placed = self.place_in_body(row, header_mob=header_mob, gap=gap, strict=strict)
                return self._annotate_split_result(placed, right_mob, left_mob, pri_ratio, pri_budget, sec_budget, avail_w)
            equalize_card_heights([right_mob, left_mob])
        row = rtl_row(right_mob, left_mob, buff=eff_buff, aligned_edge=aligned_edge)
        resolved_y_target = align_y_target
        if resolved_y_target is None and (aligned_edge is None or aligned_edge is ORIGIN):
            resolved_y_target = resolve_primary_visual_target(right_mob) or resolve_primary_visual_target(left_mob)
        if resolved_y_target is not None:
            align_opposite_y(right_mob, left_mob, resolved_y_target)
        placed = self.place_in_body(row, header_mob=header_mob, gap=gap, strict=strict)
        return self._annotate_split_result(placed, right_mob, left_mob, pri_ratio, pri_budget, sec_budget, avail_w)

    def speaker_split(
        self,
        portrait_mob,
        content_mob,
        *,
        portrait_side: str = "RIGHT",
        buff: float = 0.45,
        header_mob=None,
        gap: float = 0.30,
        aligned_edge=ORIGIN,
        align_y_target=None,
        strict: bool = True,
    ):
        """Single-speaker RTL split placing the person's portrait on the RIGHT by default."""
        row = layout_portrait_shot(
            portrait_mob,
            content_mob,
            portrait_side=portrait_side,
            buff=buff,
            max_width=self.width,
            aligned_edge=aligned_edge,
        )
        if align_y_target is not None:
            align_opposite_y(portrait_mob, content_mob, align_y_target)
        return self.place_in_body(row, header_mob=header_mob, gap=gap, strict=strict)


def rtl_grid(
    *,
    safe_x: float = SAFE_X,
    safe_y_top: float = SAFE_Y,
    bottom_floor: float = SAFE_Y_BOTTOM,
) -> RTLGrid:
    """Factory returning a configured SMPTE/caption-safe `RTLGrid`."""
    return RTLGrid(safe_x=safe_x, safe_y_top=safe_y_top, bottom_floor=bottom_floor)


_OFFLINE_PHONE_ICONS = frozenset({
    "wifi-off",
    "cloud-slash",
    "cloud-slash-fill",
    "signal-slash",
    "slash-circle",
    "slash-circle-fill",
    "exclamation-octagon",
    "exclamation-octagon-fill",
})


def _is_offline_phone_icon(icon_name: str | None) -> bool:
    """Return True when a smartphone mockup icon denotes a disconnected/offline state."""
    name = str(icon_name or "").strip().lower()
    return name in _OFFLINE_PHONE_ICONS or name.endswith("-off") or "offline" in name


def _phone_status_chrome(
    eff_w: float,
    screen,
    island,
    show_status_chrome: bool,
    *,
    offline: bool = False,
):
    """Build optional smartphone top status-bar chrome (signal, wifi, battery icons).

    When `offline=True` (e.g. `icon_name='wifi-off'`), renders disconnected signal/Wi-Fi
    indicators (`reception-0` + `wifi-off`) instead of full connected reception bars.
    """
    status_chrome = Group()
    status_chrome.offline = bool(offline)
    if not show_status_chrome:
        return status_chrome
    st_h = max(0.068, min(0.092, eff_w * 0.038))
    side_gap = max(0.18, float(screen.get_right()[0] - island.get_right()[0]) - 0.14)
    if offline:
        sig_ic = safe_deep_icon("reception-0", C.CORAL_LIGHT, C.BG_DEEP, height=st_h, max_width=st_h)
        wifi_ic = safe_deep_icon("wifi-off", C.CORAL_LIGHT, C.BG_DEEP, height=st_h * 0.96, max_width=st_h * 0.96)
        batt_ic = safe_deep_icon("battery-half", C.GOLD_LIGHT, C.BG_DEEP, height=st_h * 1.08, max_width=st_h * 1.08)
        status_chrome.signal_icon_name = "reception-0"
        status_chrome.wifi_icon_name = "wifi-off"
    else:
        sig_ic = safe_deep_icon("reception-4", C.TEXT_SOFT, C.BG_DEEP, height=st_h, max_width=st_h)
        wifi_ic = safe_deep_icon("wifi", C.TEXT_SOFT, C.BG_DEEP, height=st_h * 0.96, max_width=st_h * 0.96)
        batt_ic = safe_deep_icon("battery-full", C.TEAL_LIGHT, C.BG_DEEP, height=st_h * 1.08, max_width=st_h * 1.08)
        status_chrome.signal_icon_name = "reception-4"
        status_chrome.wifi_icon_name = "wifi"
    right_chrome = Group(wifi_ic, sig_ic).arrange(RIGHT, buff=0.04)
    if float(right_chrome.width) > side_gap:
        right_chrome.scale_to_fit_width(side_gap)
    if float(batt_ic.width) > side_gap * 0.72:
        batt_ic.scale_to_fit_width(side_gap * 0.72)
    right_chrome.move_to([
        (float(island.get_right()[0]) + float(screen.get_right()[0])) / 2.0 - 0.01,
        float(island.get_center()[1]),
        0.0,
    ])
    batt_ic.move_to([
        (float(screen.get_left()[0]) + float(island.get_left()[0])) / 2.0 + 0.01,
        float(island.get_center()[1]),
        0.0,
    ])
    status_chrome.add(batt_ic, right_chrome)
    return status_chrome


def _phone_emblem_header(
    inner_max_w: float,
    accent: str,
    eff_status: str,
    icon_name: str,
    emblem_text: str | None,
    emblem_mob,
    *,
    show_chip: bool,
    show_app_grid: bool,
    show_scan_arc: bool,
    show_bio_header: bool,
):
    """Build smartphone optional SIM chip/verified bar and central biometric/emblem header."""
    sections: list = []
    verified = None
    chip_grp = None
    if show_chip:
        chip = RoundedRectangle(
            corner_radius=0.05, width=0.38, height=0.26,
            fill_color=C.GOLD, fill_opacity=0.92, stroke_color=C.CREAM, stroke_width=1.3,
        )
        chip_h = Line(LEFT * 0.14, RIGHT * 0.14, color=C.BG_DEEP, stroke_width=1.4)
        chip_v = Line(UP * 0.09, DOWN * 0.09, color=C.BG_DEEP, stroke_width=1.4)
        chip_grp = VGroup(chip, chip_h, chip_v)
        verified = safe_deep_icon("patch-check-fill", eff_status, C.BG_DEEP, height=0.28, max_width=0.28)
        top_bar = rtl_row(chip_grp, verified, buff=max(0.24, inner_max_w - chip_grp.width - verified.width - 0.12))
        sections.append(top_bar)

    ring_r = min(0.32 if show_app_grid else 0.42, inner_max_w * (0.18 if show_app_grid else 0.24))
    scan_arc = Arc(radius=ring_r, start_angle=0.3, angle=2.2, color=C.GOLD, stroke_width=3.6 if show_app_grid else 3.8)
    if emblem_mob is not None:
        icon_mob = emblem_mob
        if float(icon_mob.width) > inner_max_w * 0.88 and float(icon_mob.width) > 1e-6:
            icon_mob.scale_to_fit_width(inner_max_w * 0.88)
        mark_lint_ignore(icon_mob)
    elif emblem_text is not None:
        if emblem_text in ("؟", "arabic-question"):
            icon_mob = qmark(size=120, color=accent, bg=C.BG_DEEP)
            icon_mob.scale_to_fit_height(ring_r * 1.62)
        else:
            icon_mob = scaled_ar_label(
                str(emblem_text), size=44, color=accent,
                max_width=inner_max_w * 0.65, alignment="CENTER", bg=C.BG_DEEP, fit_via_scale=True,
            )
        mark_lint_ignore(icon_mob)
    elif icon_name is not None:
        ic_h = ring_r * 1.18
        icon_mob = safe_deep_icon(icon_name, accent, C.BG_DEEP, height=ic_h, max_width=ic_h)
    else:
        icon_mob = None
    if icon_mob is None:
        scan_arc.set_stroke(opacity=0.0)
        bio_ring = Group(scan_arc)
    elif show_scan_arc:
        bio_ring = Group(scan_arc, icon_mob)
    else:
        scan_arc.set_stroke(opacity=0.0)
        bio_ring = Group(icon_mob)
    if show_bio_header and icon_mob is not None:
        sections.append(bio_ring)
    return sections, chip_grp, verified, scan_arc, icon_mob, bio_ring


def _phone_app_grid(inner_max_w: float, accent: str, app_icons):
    """Build smartphone 3xN app tile grid with page indicator dots."""
    default_apps: tuple[tuple[str, str], ...] = (
        ("grid-fill", C.TEAL),
        ("passport-fill", C.SKY_LIGHT),
        ("wallet2", C.GOLD),
        ("heart-pulse-fill", C.CORAL),
        ("person-vcard-fill", C.TEAL_LIGHT),
        ("file-earmark-text-fill", C.GOLD_LIGHT),
        ("building-fill", C.SKY_LIGHT),
        ("qr-code-scan", C.TEAL),
        ("gear-fill", C.CREAM),
    )
    tile_specs = app_icons if app_icons is not None else default_apps
    cols = 3
    rows = max(1, (len(tile_specs) + cols - 1) // cols)
    tile_buff = min(0.13, inner_max_w * 0.068)
    tile_sz = min(0.54, (inner_max_w - tile_buff * (cols - 1)) / float(cols))
    tiles = []
    for ic_name, ic_col in tile_specs:
        t_col = _ui_color(ic_col, C.SURFACE_ELEVATED)
        tile_bg = RoundedRectangle(
            corner_radius=tile_sz * 0.24, width=tile_sz, height=tile_sz,
            fill_color=C.SURFACE_ELEVATED, fill_opacity=0.94,
            stroke_color=t_col, stroke_width=1.6, stroke_opacity=0.88,
        )
        t_h = tile_sz * 0.54
        tile_ic = safe_deep_icon(ic_name, t_col, C.SURFACE_ELEVATED, height=t_h, max_width=t_h)
        tiles.append(Group(tile_bg, tile_ic))
    app_tiles_grp = Group(*tiles).arrange_in_grid(rows=rows, cols=cols, buff=tile_buff)
    page_dots = VGroup(
        Dot(radius=0.026, color=C.BORDER, fill_opacity=0.96),
        Dot(radius=0.032, color=_ui_color(accent, C.BG_DEEP), fill_opacity=0.98),
        Dot(radius=0.026, color=C.BORDER, fill_opacity=0.96),
    ).arrange(RIGHT, buff=0.08)
    return app_tiles_grp, Group(app_tiles_grp, page_dots).arrange(DOWN, buff=0.11)


def _phone_qr_and_bars(inner_max_w: float, accent: str, show_qr: bool, show_bars: bool, bar_values, custom_bars):
    """Build smartphone QR matrix and telemetry mini-meters."""
    qr_grp = VGroup()
    if show_qr:
        qr_cells = VGroup()
        pattern = ((1, 1, 0, 1), (1, 0, 1, 0), (0, 1, 1, 1), (1, 0, 1, 1))
        cell_sz = min(0.10, inner_max_w * 0.055)
        for row_vals in pattern:
            for val in row_vals:
                qr_cells.add(Rectangle(
                    width=cell_sz, height=cell_sz,
                    fill_color=C.CREAM if val else C.SURFACE_ELEVATED,
                    fill_opacity=0.95 if val else 0.40, stroke_width=0,
                ))
        qr_cells.arrange_in_grid(rows=4, cols=4, buff=0.024)
        qr_frame = RoundedRectangle(
            corner_radius=0.05, width=qr_cells.width + 0.10, height=qr_cells.height + 0.10,
            fill_color=C.SURFACE, fill_opacity=0.90, stroke_color=accent, stroke_width=1.4,
        )
        qr_grp = VGroup(qr_frame, qr_cells)

    bars = VGroup()
    if custom_bars is not None:
        bars = custom_bars
    elif show_bars:
        specs = bar_values if bar_values is not None else ((0.86, accent), (0.62, C.GOLD), (0.45, C.SKY_LIGHT))
        bar_w = max(0.68, inner_max_w - (float(qr_grp.width) + 0.16 if show_qr else 0.12))
        bars = VGroup(*[mini_meter(frac, col, width=bar_w, height=0.085) for frac, col in specs]).arrange(
            DOWN, buff=0.08, aligned_edge=RIGHT
        )

    has_bars = custom_bars is not None or show_bars
    section = None
    if show_qr and has_bars:
        section = rtl_row(qr_grp, bars, buff=0.12)
    elif show_qr:
        section = qr_grp
    elif has_bars:
        section = bars
    return qr_grp, bars, section


def _phone_dock(inner_max_w: float, accent: str, home_bar, dock_icons):
    """Build smartphone bottom navigation dock anchored above the home bar."""
    default_dock: tuple[tuple[str, str], ...] = (
        ("house-door-fill", accent),
        ("search", C.TEXT_SOFT),
        ("bell-fill", C.GOLD),
        ("shield-check", C.TEAL_LIGHT),
    )
    d_specs = dock_icons if dock_icons is not None else default_dock
    dock_h = min(0.48, inner_max_w * 0.25)
    dock_bg = RoundedRectangle(
        corner_radius=dock_h * 0.34, width=inner_max_w, height=dock_h,
        fill_color=C.SURFACE, fill_opacity=0.92, stroke_color=C.BORDER, stroke_width=1.2,
    )
    d_ic_h = dock_h * 0.50
    d_items = [
        safe_deep_icon(ic_name, _ui_color(ic_col, C.SURFACE), C.SURFACE, height=d_ic_h, max_width=d_ic_h)
        for ic_name, ic_col in d_specs
    ]
    d_row = Group(*d_items).arrange(
        RIGHT, buff=max(0.14, (inner_max_w - len(d_items) * d_ic_h - 0.36) / max(1, len(d_items) - 1))
    )
    if float(d_row.width) > inner_max_w - 0.24:
        d_row.scale_to_fit_width(inner_max_w - 0.24)
    dock_grp = Group(dock_bg, d_row)
    dock_grp.move_to([0.0, float(home_bar.get_top()[1]) + 0.08 + float(dock_grp.height) / 2.0, 0.0])
    return dock_grp


def _phone_text_sections(
    inner_max_w: float,
    accent: str,
    badge_text: str | None,
    title_text: str | None,
    sub_text: str | None,
    *,
    badge_size: int,
    title_size: int,
    sub_size: int,
):
    """Build optional smartphone badge, title, and subtitle mobjects enforcing the 38pt floor."""
    sections: list = []
    badge_mob = title_mob = sub_mob = None
    eff_badge_size = max(MIN_FONT_SIZE, int(badge_size))
    eff_title_size = max(MIN_FONT_SIZE, int(title_size))
    eff_sub_size = max(MIN_FONT_SIZE, int(sub_size))
    render_max_w = max(inner_max_w, 4.2)
    if badge_text:
        badge_str = str(badge_text)
        if " " in badge_str.strip():
            badge_mob = fit_arabic_text(
                badge_str,
                max_width=render_max_w,
                size=eff_badge_size,
                color=accent,
                bg=C.BG_DEEP,
                max_lines=1,
                min_font_size=MIN_FONT_SIZE,
                aligned_edge=ORIGIN,
                strict_single_line=True,
                weight="Bold",
            )
        elif "%" in badge_str or "٪" in badge_str:
            badge_mob = pct_num(badge_str, size=eff_badge_size, color=accent, bg=C.BG_DEEP, weight="BOLD")
        else:
            badge_mob = bignum(badge_str, size=eff_badge_size, color=accent, bg=C.BG_DEEP)
        if float(badge_mob.width) > inner_max_w:
            fit_box_with_font_tracking(badge_mob, max_width=inner_max_w)
        sections.append(badge_mob)
    if title_text:
        title_str = str(title_text)
        title_mob = fit_arabic_text(
            title_str,
            max_width=render_max_w,
            size=eff_title_size,
            color=C.CREAM if badge_text else accent,
            bg=C.BG_DEEP,
            max_lines=1,
            min_font_size=MIN_FONT_SIZE,
            aligned_edge=ORIGIN,
            strict_single_line=True,
            weight="Bold",
        )
        if float(title_mob.width) > inner_max_w:
            fit_box_with_font_tracking(title_mob, max_width=inner_max_w)
        sections.append(title_mob)
    if sub_text:
        sub_str = str(sub_text)
        sub_mob = fit_arabic_text(
            sub_str,
            max_width=render_max_w,
            size=eff_sub_size,
            color=C.TEXT_SOFT,
            bg=C.BG_DEEP,
            max_lines=1,
            min_font_size=MIN_FONT_SIZE,
            aligned_edge=ORIGIN,
            strict_single_line=True,
            weight="NORMAL",
        )
        if float(sub_mob.width) > inner_max_w:
            fit_box_with_font_tracking(sub_mob, max_width=inner_max_w)
        sections.append(sub_mob)
    return sections, badge_mob, title_mob, sub_mob


def _phone_shell_and_chrome(
    eff_w: float,
    eff_h: float,
    accent: str,
    icon_name: str,
    show_status_chrome: bool,
):
    """Build smartphone drop shadow, chassis depth, outer bezel, specular top rim, screen, and chrome."""
    bezel_r = min(0.30, eff_w * 0.145)
    drop_shadow = RoundedRectangle(
        corner_radius=bezel_r + 0.03, width=eff_w + 0.08, height=eff_h + 0.08,
        fill_color=C.SHADOW, fill_opacity=0.48, stroke_width=0,
    ).shift(RIGHT * 0.10 + DOWN * 0.12)
    chassis_edge = RoundedRectangle(
        corner_radius=bezel_r, width=eff_w, height=eff_h,
        fill_color=C.SURFACE_ELEVATED, fill_opacity=0.94,
        stroke_color=C.BORDER, stroke_width=1.4, stroke_opacity=0.72,
    ).shift(RIGHT * 0.055 + DOWN * 0.05)
    bezel = RoundedRectangle(
        corner_radius=bezel_r, width=eff_w, height=eff_h,
        fill_color=C.SURFACE_DEEP, fill_opacity=0.98, stroke_color=accent, stroke_width=3.4,
    )
    top_rim = Line(
        LEFT * (eff_w * 0.34),
        RIGHT * (eff_w * 0.34),
        color=C.CREAM,
        stroke_width=2.0,
        stroke_opacity=0.84,
    ).move_to([0.0, float(bezel.get_top()[1]) - 0.02, 0.0])
    shell = VGroup(drop_shadow, chassis_edge, bezel, top_rim)
    shell.drop_shadow = drop_shadow
    shell.chassis_edge = chassis_edge
    shell.outer_bezel = bezel
    shell.top_rim = top_rim

    scr_w, scr_h = eff_w - 0.18, eff_h - 0.22
    screen = RoundedRectangle(
        corner_radius=max(0.14, bezel_r - 0.08), width=scr_w, height=scr_h,
        fill_color=C.BG_DEEP, fill_opacity=0.98, stroke_color=C.BORDER, stroke_width=1.4,
    )
    island = RoundedRectangle(
        corner_radius=0.055, width=eff_w * 0.34, height=0.10,
        fill_color=C.SURFACE_DEEP, fill_opacity=1.0, stroke_color=C.BORDER, stroke_width=1.0,
    ).move_to([0.0, screen.get_top()[1] - 0.13, 0.0])
    cam_dot = Circle(radius=0.024, fill_color=C.SKY_LIGHT, fill_opacity=0.75, stroke_width=0).move_to(
        [island.get_right()[0] - 0.08, island.get_center()[1], 0.0]
    )
    status_chrome = _phone_status_chrome(
        eff_w,
        screen,
        island,
        show_status_chrome,
        offline=_is_offline_phone_icon(icon_name),
    )
    status_pill = Group(island, cam_dot, status_chrome) if show_status_chrome else VGroup(island, cam_dot)
    home_bar = RoundedRectangle(
        corner_radius=0.025, width=eff_w * 0.38, height=0.05,
        fill_color=C.BORDER, fill_opacity=0.85, stroke_width=0,
    ).move_to([0.0, screen.get_bottom()[1] + 0.11, 0.0])
    return shell, screen, scr_w, island, status_chrome, status_pill, home_bar


def _phone_assemble_body(
    bezel,
    screen,
    status_pill,
    inner_stack,
    dock_grp,
    home_bar,
    *,
    show_dock: bool,
    target_height: float | None,
    caption_text: str | None,
    caption_color: str | None,
    caption_size: int,
    caption_max_width: float,
    caption_buff: float,
    accent: str,
):
    """Assemble the final smartphone body, apply optional target height, and attach caption."""
    phone_body = (
        Group(bezel, screen, status_pill, inner_stack, dock_grp, home_bar)
        if show_dock
        else Group(bezel, screen, status_pill, inner_stack, home_bar)
    )
    if target_height is not None:
        fit_box_with_font_tracking(phone_body, max_height=float(target_height))

    caption_mob = None
    if caption_text:
        caption_mob = fit_arabic_text(
            str(caption_text), max_width=float(caption_max_width), size=int(caption_size),
            color=accent if caption_color is None else caption_color, bg=C.BG,
            max_lines=1, aligned_edge=ORIGIN, strict_single_line=True,
        )
        return centered_stack(phone_body, caption_mob, buff=float(caption_buff)), caption_mob
    return phone_body, caption_mob


def _phone_arrange_inner_stack(ui_sections: list, inner_max_w: float, inner_top_y: float, content_bot_y: float, show_app_grid: bool) -> Group:
    """Arrange and fit inner smartphone UI sections within the screen viewport."""
    inner_stack = Group(*ui_sections).arrange(DOWN, buff=0.14 if show_app_grid else 0.15) if ui_sections else Group()
    if len(inner_stack) > 0:
        if float(inner_stack.width) > inner_max_w:
            fit_box_with_font_tracking(inner_stack, max_width=inner_max_w)
        if float(inner_stack.height) > max(0.8, inner_top_y - content_bot_y):
            fit_box_with_font_tracking(inner_stack, max_height=max(0.8, inner_top_y - content_bot_y))
        inner_stack.move_to([0.0, (inner_top_y + content_bot_y) / 2.0, 0.0])
    return inner_stack


@dataclass(frozen=True)
class PhoneSpec:
    """Typed configuration spec for ``smartphone_mockup``."""

    width: float = 2.08
    height: float = 4.20
    target_height: float | None = None
    accent: str = C.TEAL
    status_color: str | None = None
    title_text: str | None = None
    sub_text: str | None = None
    badge_text: str | None = None
    icon_name: str = "grid-fill"
    emblem_text: str | None = None
    emblem_mob: Any = None
    extra_content: Any = None
    show_qr: bool = True
    show_chip: bool = True
    show_bars: bool = True
    show_app_grid: bool = False
    app_icons: tuple[tuple[str, str], ...] | None = None
    show_dock: bool = False
    dock_icons: tuple[tuple[str, str], ...] | None = None
    show_status_chrome: bool = False
    show_bio_header: bool = True
    show_scan_arc: bool = True
    bar_values: tuple[tuple[float, str], ...] | None = None
    custom_bars: Any = None
    title_size: int = 36
    sub_size: int = 28
    badge_size: int = 38
    caption_text: str | None = None
    caption_color: str | None = None
    caption_size: int = 42
    caption_max_width: float = 3.80
    caption_buff: float = 0.22


def smartphone_mockup(
    spec: PhoneSpec | None = None,
    *,
    accent: str | None = None,
    title_text: str | None = None,
    sub_text: str | None = None,
    badge_text: str | None = None,
    icon_name: str | None = None,
):
    """Episode-agnostic tall modern smartphone vector mockup at canonical `9:19.5` scale."""
    cfg = spec or PhoneSpec()
    eff_accent = cfg.accent if accent is None else accent
    eff_title = cfg.title_text if title_text is None else title_text
    eff_sub = cfg.sub_text if sub_text is None else sub_text
    eff_badge = cfg.badge_text if badge_text is None else badge_text
    eff_icon = cfg.icon_name if icon_name is None else icon_name

    ref_w, ref_h = 2.08, 4.50
    bezel, screen, scr_w, island, status_chrome, status_pill, home_bar = _phone_shell_and_chrome(
        ref_w, ref_h, eff_accent, eff_icon, cfg.show_status_chrome,
    )
    inner_max_w = scr_w - 0.24
    inner_top_y, inner_bot_y = float(island.get_bottom()[1]) - 0.12, float(home_bar.get_top()[1]) + 0.12

    ui_sections, chip_grp, verified, scan_arc, icon_mob, bio_ring = _phone_emblem_header(
        inner_max_w, eff_accent, eff_accent if cfg.status_color is None else cfg.status_color,
        eff_icon, cfg.emblem_text, cfg.emblem_mob,
        show_chip=cfg.show_chip, show_app_grid=cfg.show_app_grid,
        show_scan_arc=cfg.show_scan_arc, show_bio_header=cfg.show_bio_header,
    )
    text_secs, badge_mob, title_mob, sub_mob = _phone_text_sections(
        inner_max_w, eff_accent, eff_badge, eff_title, eff_sub,
        badge_size=cfg.badge_size, title_size=cfg.title_size, sub_size=cfg.sub_size,
    )
    ui_sections.extend(text_secs)

    app_tiles_grp = Group()
    if cfg.show_app_grid:
        app_tiles_grp, app_section = _phone_app_grid(inner_max_w, eff_accent, cfg.app_icons)
        ui_sections.append(app_section)
    if cfg.extra_content is not None:
        if float(cfg.extra_content.width) > inner_max_w and float(cfg.extra_content.width) > 1e-6:
            fit_box_with_font_tracking(cfg.extra_content, max_width=inner_max_w)
        ui_sections.append(cfg.extra_content)

    qr_grp, bars, qr_bar_section = _phone_qr_and_bars(
        inner_max_w, eff_accent, cfg.show_qr, cfg.show_bars, cfg.bar_values, cfg.custom_bars,
    )
    if qr_bar_section is not None:
        ui_sections.append(qr_bar_section)

    dock_grp = _phone_dock(inner_max_w, eff_accent, home_bar, cfg.dock_icons) if cfg.show_dock else Group()
    content_bot_y = (float(dock_grp.get_top()[1]) + 0.14) if cfg.show_dock else inner_bot_y
    inner_stack = _phone_arrange_inner_stack(ui_sections, inner_max_w, inner_top_y, content_bot_y, cfg.show_app_grid)

    for m in (bezel, screen, status_pill, scan_arc, qr_grp, home_bar, app_tiles_grp, dock_grp, status_chrome, chip_grp):
        if m is not None:
            mark_lint_ignore(m)

    desired_h = float(cfg.target_height) if cfg.target_height is not None else min(float(cfg.height), float(cfg.width) * (ref_h / ref_w))
    phone, caption_mob = _phone_assemble_body(
        bezel, screen, status_pill, inner_stack, dock_grp, home_bar,
        show_dock=cfg.show_dock, target_height=desired_h, caption_text=cfg.caption_text,
        caption_color=cfg.caption_color, caption_size=cfg.caption_size,
        caption_max_width=cfg.caption_max_width, caption_buff=cfg.caption_buff, accent=eff_accent,
    )
    phone.bezel, phone.screen, phone.scan_arc, phone.bio_ring = bezel, screen, scan_arc, bio_ring
    phone.drop_shadow, phone.chassis_edge, phone.top_rim = bezel.drop_shadow, bezel.chassis_edge, bezel.top_rim
    phone.icon_mob, phone.qr, phone.bars, phone.verified = icon_mob, qr_grp, bars, verified
    phone.title_mob, phone.sub_mob, phone.badge_mob, phone.caption_mob = title_mob, sub_mob, badge_mob, caption_mob
    phone.extra_content, phone.app_tiles, phone.dock, phone.status_chrome = cfg.extra_content, app_tiles_grp, dock_grp, status_chrome
    return phone


def editorial_line(
    text: str,
    accent: str = C.GOLD,
    *,
    max_width: float = 6.2,
    size: int = MIN_FONT_SIZE,
    color: str = C.CREAM,
    bar_height: float = 0.48,
    icon_name: str | None = None,
    bg: str = C.BG,
    weight: str | None = None,
    role: str | None = None,
) -> Group:
    """Single-line RTL boxless editorial row with a slim right accent bar or uncircled 1.33x icon."""
    eff_size = max(MIN_FONT_SIZE, int(size))
    eff_weight = (
        default_kufi_weight(eff_size, role=role)
        if (weight is None and role is not None)
        else (weight if weight is not None else "Regular")
    )
    if icon_name:
        txt_w = max(2.0, float(max_width) - 0.85)
        txt = fit_arabic_text(
            str(text), max_width=txt_w, size=eff_size, color=color, bg=bg,
            max_lines=1, min_font_size=MIN_FONT_SIZE, aligned_edge=RIGHT, strict_single_line=True, weight=eff_weight,
        )
        row = icon_text_row(icon_name, txt, accent, buff=0.20, bg=bg, circle=False, with_badge=False, aligned_edge=ORIGIN)
        row.bar = row.icon_mob
        return row

    marker = divider(color=accent, width=0.045, height=float(bar_height), orientation="v", style="bar", opacity=0.96)
    txt_w = max(2.0, float(max_width) - 0.30)
    txt = fit_arabic_text(
        str(text), max_width=txt_w, size=eff_size, color=color, bg=bg,
        max_lines=1, min_font_size=MIN_FONT_SIZE, aligned_edge=RIGHT, strict_single_line=True, weight=eff_weight,
    )
    row = rtl_row(marker, txt, buff=0.20, aligned_edge=ORIGIN)
    row.bar = marker
    row.text_mob = txt
    return row


def bottom_strip(
    text: str,
    accent: str = C.GOLD,
    *,
    width: float = 10.8,
    size: int = MIN_FONT_SIZE,
    bg: str = C.BG,
    weight: str | None = "Regular",
) -> Group:
    """Boxless editorial bottom takeaway strip: horizontal hairline + right accent bar + single-line copy."""
    rule = divider(color=accent, width=width, opacity=0.85)
    bar = divider(color=accent, width=0.045, height=0.46, orientation="v", style="bar", opacity=0.95)
    txt = fit_arabic_text(
        str(text), max_width=max(2.0, float(width) - 0.35), size=size, color=accent, bg=bg,
        max_lines=1, aligned_edge=RIGHT, strict_single_line=True, weight=weight,
    )
    row = rtl_row(bar, txt, buff=0.20, aligned_edge=ORIGIN)
    strip = rtl_stack(rule, row, buff=0.18, aligned_edge=RIGHT)
    strip.rule = rule
    strip.bar = bar
    strip.text_mob = txt
    return strip


def editorial_list(
    items: list[tuple[str, str] | tuple[str, str, str]],
    *,
    max_width: float = 6.4,
    size: int = MIN_FONT_SIZE,
    item_buff: float = 0.36,
    weight: str | None = None,
    role: str | None = None,
) -> Group:
    """Right-aligned vertical stack of boxless `editorial_line` rows with exposed `.rows`."""
    rows = []
    for spec in items:
        if len(spec) == 3:
            txt, col, ic = spec
            rows.append(editorial_line(txt, col, max_width=max_width, size=size, icon_name=ic, weight=weight, role=role))
        else:
            txt, col = spec
            rows.append(editorial_line(txt, col, max_width=max_width, size=size, weight=weight, role=role))
    col = rtl_stack(*rows, buff=item_buff, aligned_edge=RIGHT)
    col.rows = rows
    return col


def boxless_callout(
    text: str,
    accent: str,
    *,
    icon_name: str | None = None,
    max_width: float = 5.60,
    size: int = 28,
    text_col: str | None = None,
    underline: bool = False,
    secondary: bool = True,
) -> VGroup:
    """Boxless-by-default high-contrast Arabic callout with optional direct icon and accent underline."""
    col = _ui_color(accent, C.BG)
    t_col = text_col if text_col is not None else _text_color(col, C.BG)
    lbl_max_w = max_width - (0.62 if icon_name else 0.0)
    if secondary:
        lbl = scaled_ar_label(
            text, max_width=lbl_max_w, color=t_col, size=size,
            alignment="RIGHT", fit_via_scale=True, weight="NORMAL",
        )
    else:
        lbl = ar_single_label(text, max_width=lbl_max_w, color=t_col, size=size, alignment="RIGHT")
    if icon_name:
        ic_h = max(0.32, min(0.42, float(lbl.height) * 1.12))
        ic = safe_deep_icon(icon_name, col, C.BG, height=ic_h, max_width=ic_h)
        row = rtl_row(ic, lbl, buff=0.18)
    else:
        row = VGroup(lbl)
    if underline:
        rule = divider(color=col, width=max(1.80, float(row.width)), stroke_width=2.8, opacity=0.88)
        return rtl_stack(row, rule, buff=0.12, aligned_edge=RIGHT)
    return row


BANK_CARD_ASPECT_RATIO = 85.60 / 53.98   # ISO/IEC 7810 ID-1 (~1.586:1)
BROWSER_SCREEN_ASPECT_RATIO = 16.0 / 10.0  # 16:10 desktop browser viewport (1.6:1)


def _bank_card_chip_and_contactless(body, eff_w: float, eff_h: float, show_chip: bool, show_contactless: bool):
    """Build optional metallic EMV chip and contactless wave arcs for `bank_card_mockup`."""
    chip_grp = None
    if show_chip:
        cw, ch = eff_w * 0.145, eff_h * 0.185
        chip_rect = RoundedRectangle(
            corner_radius=ch * 0.18, width=cw, height=ch,
            fill_color=C.GOLD, fill_opacity=0.95, stroke_color=C.GOLD_LIGHT, stroke_width=1.3,
        )
        chip_h = Line(LEFT * (cw * 0.42), RIGHT * (cw * 0.42), color=C.BG_DEEP, stroke_width=1.2)
        chip_v1 = Line(UP * (ch * 0.42), DOWN * (ch * 0.42), color=C.BG_DEEP, stroke_width=1.2).shift(LEFT * (cw * 0.16))
        chip_v2 = Line(UP * (ch * 0.42), DOWN * (ch * 0.42), color=C.BG_DEEP, stroke_width=1.2).shift(RIGHT * (cw * 0.16))
        chip_grp = VGroup(chip_rect, chip_h, chip_v1, chip_v2).move_to(
            [float(body.get_right()[0]) - eff_w * 0.18, float(body.get_center()[1]) + eff_h * 0.04, 0.0]
        )

    contactless = None
    if show_contactless:
        contactless = VGroup(
            *[
                Arc(
                    radius=eff_h * (0.060 + idx * 0.045), start_angle=-0.65, angle=1.30,
                    color=C.CREAM, stroke_width=1.7, stroke_opacity=0.92 - idx * 0.06,
                )
                for idx in range(3)
            ]
        ).move_to([float(body.get_left()[0]) + eff_w * 0.16, float(body.get_center()[1]) + eff_h * 0.04, 0.0])
    return chip_grp, contactless


def bank_card_mockup(
    *,
    width: float | None = 3.80,
    height: float | None = None,
    accent: str = C.GOLD,
    card_color: str = C.SURFACE_ELEVATED,
    brand_text: str | None = None,
    holder_text: str | None = None,
    number_text: str | None = None,
    show_chip: bool = True,
    show_contactless: bool = True,
    show_stripe: bool = False,
    bg: str = C.BG,
):
    """Realistic-proportion ISO/IEC 7810 ID-1 bank card vector mockup (`~1.586:1` aspect ratio)."""
    if height is not None and width is None:
        eff_h = max(0.90, float(height))
        eff_w = eff_h * BANK_CARD_ASPECT_RATIO
    else:
        eff_w = max(1.40, float(width if width is not None else 3.80))
        eff_h = eff_w / BANK_CARD_ASPECT_RATIO

    safe_accent = _ui_color(accent, bg)
    corner_r = eff_h * 0.085
    drop_shadow = RoundedRectangle(
        corner_radius=corner_r + 0.02, width=eff_w + 0.06, height=eff_h + 0.06,
        fill_color=C.SHADOW, fill_opacity=0.45, stroke_color=C.BORDER, stroke_width=1.2, stroke_opacity=0.88,
    ).shift(RIGHT * 0.08 + DOWN * 0.09)
    body = RoundedRectangle(
        corner_radius=corner_r, width=eff_w, height=eff_h,
        fill_color=card_color, fill_opacity=0.96, stroke_color=safe_accent, stroke_width=2.6,
    )
    accent_band = RoundedRectangle(
        corner_radius=0.02, width=eff_w * 0.90, height=eff_h * 0.045,
        fill_color=safe_accent, fill_opacity=0.88, stroke_width=0,
    ).move_to([0.0, float(body.get_top()[1]) - eff_h * 0.12, 0.0])

    parts: list = [drop_shadow, body, accent_band]
    if show_stripe:
        parts.append(
            Rectangle(width=eff_w * 0.99, height=eff_h * 0.18, fill_color=C.BG_DEEP, fill_opacity=0.96, stroke_width=0)
            .move_to([0.0, float(body.get_top()[1]) - eff_h * 0.28, 0.0])
        )

    chip_grp, contactless = _bank_card_chip_and_contactless(body, eff_w, eff_h, show_chip, show_contactless)
    parts.extend(item for item in (chip_grp, contactless) if item is not None)

    brand_mob = number_mob = holder_mob = None
    if brand_text:
        brand_mob = fit_arabic_text(
            str(brand_text), max_width=eff_w * 0.56, size=SIZE.body, color=C.CREAM, bg=card_color,
            max_lines=1, aligned_edge=RIGHT, strict_single_line=True, weight="Regular",
        ).move_to([float(body.get_right()[0]) - eff_w * 0.34, float(body.get_top()[1]) - eff_h * 0.28, 0.0])
        parts.append(brand_mob)
    if number_text:
        number_mob = bignum(str(number_text), size=MIN_FONT_SIZE, color=C.TEXT, bg=card_color, weight="NORMAL")
        max_num_w = eff_w * 0.80
        cur_num_w = float(number_mob.width)
        if cur_num_w > max_num_w and cur_num_w > 1e-6:
            scale_with_font_tracking(number_mob, max_num_w / cur_num_w, base_font_size=MIN_FONT_SIZE)
        number_mob.move_to([0.0, float(body.get_center()[1]) - eff_h * 0.16, 0.0])
        parts.append(number_mob)
    if holder_text:
        holder_mob = fit_arabic_text(
            str(holder_text), max_width=eff_w * 0.78, size=MIN_FONT_SIZE, color=C.TEXT_SOFT, bg=card_color,
            max_lines=1, aligned_edge=RIGHT, strict_single_line=True, weight="Regular",
        ).move_to([float(body.get_right()[0]) - eff_w * 0.45, float(body.get_bottom()[1]) + eff_h * 0.16, 0.0])
        parts.append(holder_mob)

    card = Group(*parts)
    card.card_body, card.drop_shadow = body, drop_shadow
    card.chip, card.contactless = chip_grp, contactless
    card.brand_mob, card.number_mob, card.holder_mob = brand_mob, number_mob, holder_mob
    card.card_width, card.card_height, card.aspect_ratio = eff_w, eff_h, eff_w / eff_h
    return card


def _browser_chrome_bar(frame, eff_w: float, eff_h: float, show_controls: bool, show_url_bar: bool, url_text: str | None):
    """Build the top browser toolbar, traffic-light controls, and optional URL bar."""
    chrome_h = max(0.32, eff_h * 0.12)
    chrome_bar = Rectangle(
        width=eff_w - 0.06, height=chrome_h,
        fill_color=C.SURFACE_DEEP, fill_opacity=0.0, stroke_width=0,
    ).move_to([0.0, float(frame.get_top()[1]) - chrome_h / 2.0 - 0.02, 0.0])
    chrome_div = divider(color=C.CREAM, width=eff_w - 0.06, stroke_width=1.4, opacity=0.85).move_to(
        [0.0, float(chrome_bar.get_bottom()[1]), 0.0]
    )
    parts: list = [chrome_bar, chrome_div]
    chrome_mobs: list = [chrome_bar, chrome_div]

    if show_controls:
        dot_r = min(0.055, chrome_h * 0.16)
        ctrl_dots = VGroup(
            Dot(radius=dot_r, color=C.CORAL, fill_opacity=0.92),
            Dot(radius=dot_r, color=C.GOLD, fill_opacity=0.92),
            Dot(radius=dot_r, color=C.TEAL, fill_opacity=0.92),
        ).arrange(RIGHT, buff=dot_r * 1.4).move_to(
            [float(chrome_bar.get_left()[0]) + 0.34, float(chrome_bar.get_center()[1]), 0.0]
        )
        parts.append(ctrl_dots)
        chrome_mobs.append(ctrl_dots)

    url_bar = url_mob = None
    if show_url_bar:
        url_w, url_h = eff_w * 0.62, chrome_h * 0.56
        url_bar = RoundedRectangle(
            corner_radius=url_h / 2.0, width=url_w, height=url_h,
            fill_color=C.BG_DEEP, fill_opacity=0.0, stroke_color=C.CREAM, stroke_width=1.4, stroke_opacity=0.78,
        ).move_to([eff_w * 0.06, float(chrome_bar.get_center()[1]), 0.0])
        parts.append(url_bar)
        chrome_mobs.append(url_bar)
        if url_text:
            url_mob = bignum(str(url_text), size=MIN_FONT_SIZE, color=C.TEXT_SOFT, bg=C.BG_DEEP, weight="NORMAL")
            fit_box_with_font_tracking(
                url_mob, max_width=url_w * 0.86, max_height=url_h * 0.72, base_font_size=MIN_FONT_SIZE,
            )
            url_mob.move_to(url_bar.get_center())
            parts.append(url_mob)
    return chrome_h, chrome_bar, url_bar, url_mob, parts, chrome_mobs


def _browser_viewport(chrome_bar, eff_w: float, eff_h: float, chrome_h: float, title_text: str | None, content_mob):
    """Build the browser viewport rectangle and fit optional title + content inside it."""
    vp_w = eff_w - 0.16
    vp_h = max(0.80, eff_h - chrome_h - 0.18)
    viewport = Rectangle(
        width=vp_w, height=vp_h,
        fill_color=C.BG_DEEP, fill_opacity=0.0, stroke_color=C.CREAM, stroke_width=1.2, stroke_opacity=0.75,
    ).move_to([0.0, float(chrome_bar.get_bottom()[1]) - vp_h / 2.0 - 0.06, 0.0])

    title_mob = None
    inner_items: list = []
    if title_text:
        title_mob = fit_arabic_text(
            str(title_text), max_width=vp_w * 0.86, size=SIZE.subhead, color=C.CREAM, bg=C.BG_DEEP,
            max_lines=1, aligned_edge=ORIGIN, strict_single_line=True, weight="Bold",
        )
        inner_items.append(title_mob)
    if content_mob is not None:
        inner_items.append(content_mob)

    inner = None
    if inner_items:
        inner = Group(*inner_items).arrange(DOWN, buff=0.18)
        fit_box_with_font_tracking(inner, max_width=vp_w * 0.88, max_height=vp_h * 0.86)
        inner.move_to(viewport.get_center())
    return viewport, title_mob, inner


def browser_screen_mockup(
    *,
    width: float | None = 5.60,
    height: float | None = None,
    accent: str = C.TEAL,
    url_text: str | None = None,
    title_text: str | None = None,
    content_mob=None,
    show_controls: bool = True,
    show_url_bar: bool = True,
    bg: str = C.BG,
):
    """Realistic-proportion 16:10 desktop browser window vector mockup (`~1.60:1` aspect ratio)."""
    if height is not None and width is None:
        eff_h = max(1.60, float(height))
        eff_w = eff_h * BROWSER_SCREEN_ASPECT_RATIO
    else:
        eff_w = max(2.40, float(width if width is not None else 5.60))
        eff_h = eff_w / BROWSER_SCREEN_ASPECT_RATIO

    safe_accent = _ui_color(accent, bg)
    corner_r = min(0.18, eff_h * 0.045)
    drop_shadow = RoundedRectangle(
        corner_radius=corner_r + 0.02, width=eff_w + 0.08, height=eff_h + 0.08,
        fill_color=C.SHADOW, fill_opacity=0.46, stroke_color=C.BORDER, stroke_width=1.2, stroke_opacity=0.88,
    ).shift(RIGHT * 0.09 + DOWN * 0.10)
    frame = RoundedRectangle(
        corner_radius=corner_r, width=eff_w, height=eff_h,
        fill_color=C.SURFACE_DEEP, fill_opacity=0.98, stroke_color=safe_accent, stroke_width=2.6,
    )

    chrome_h, chrome_bar, url_bar, url_mob, bar_parts, _bar_chrome = _browser_chrome_bar(
        frame, eff_w, eff_h, show_controls, show_url_bar, url_text,
    )
    viewport, title_mob, inner = _browser_viewport(chrome_bar, eff_w, eff_h, chrome_h, title_text, content_mob)

    parts: list = [drop_shadow, frame, *bar_parts, viewport]
    if inner is not None:
        parts.append(inner)

    browser = Group(*parts)
    browser.frame, browser.drop_shadow = frame, drop_shadow
    browser.chrome_bar, browser.url_bar = chrome_bar, url_bar
    browser.viewport, browser.screen = viewport, viewport
    browser.url_mob, browser.title_mob, browser.content_mob = url_mob, title_mob, content_mob
    browser.screen_width, browser.screen_height, browser.aspect_ratio = eff_w, eff_h, eff_w / eff_h
    return browser


__all__ = [
    "BANK_CARD_ASPECT_RATIO",
    "BROWSER_SCREEN_ASPECT_RATIO",
    "CARD_MIN_PAD_Y",
    "CARD_DEFAULT_TOP_PAD",
    "RTLGrid",
    "rtl_grid",
    "card_row",
    "layout_portrait_shot",
    "equalize_card_heights",
    "PhoneSpec",
    "smartphone_mockup",
    "bank_card_mockup",
    "browser_screen_mockup",
    "editorial_line",
    "editorial_list",
    "bottom_strip",
    "boxless_callout",
]
