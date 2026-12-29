"""Lean opt-in panel container and sibling layout/equalization helpers.

Preserves boxless-by-default editorial layouts while offering one standardized
opt-in `panel()` primitive with mobile-readable fill opacity, corner radius,
stroke, and padding, alongside `equalize_card_heights`, `card_row`, and
`speaker_portrait_split`.
"""
from __future__ import annotations

from manim import DOWN, LEFT, ORIGIN, OUT, RIGHT, Group, Prism, RoundedRectangle, VGroup

from components.layout import fit as _fit_mob
from components.tokens import (
    C,
    MIN_FONT_SIZE,
    SAFE_CONTENT_WIDTH,
    WCAG_AA_LARGE,
    alpha_composite_hex,
    contrast_ratio,
    resolve_card_opacity,
    safe_ui_opacity as _safe_ui_opacity,
    ui_color as _ui_color,
)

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
        plinth = Prism(dimensions=[width, height, 0.24])
        plinth.set_fill(color=C.SHADOW, opacity=1.0)
        plinth.set_stroke(width=0)
        plinth.shift(-OUT * 0.14)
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
            corner_radius=0.04,
            width=0.085,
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


def panel(
    *items,
    width: float | None = None,
    min_height: float | None = None,
    pad_x: float = 0.34,
    pad_y: float = 0.28,
    fill: str = C.SURFACE,
    opacity: float | None = None,
    accent: str | None = None,
    stroke_color: str | None = None,
    stroke_width: float = 2.0,
    stroke_opacity: float = 0.85,
    corner_radius: float = 0.22,
    accent_bar: str | None = "none",
    aligned_edge=RIGHT,
    buff: float = 0.18,
    content_align: str = "center",
):
    """Lean, opt-in dark-mode container panel for shots that genuinely need grouped framing.

    Standardizes mobile-readable fill opacity (`OPACITY.card` clamped to `[0.78, 0.96]`),
    corner radius, WCAG-checked border stroke, and symmetric padding without forcing boxes
    onto boxless editorial layouts.
    """
    valid = [m for m in items if m is not None]
    if not valid:
        raise ValueError("panel() requires at least one non-None mobject")
    if len(valid) == 1:
        content = valid[0]
    else:
        content = Group(*valid).arrange(DOWN, buff=float(buff), aligned_edge=aligned_edge)

    eff_op = resolve_card_opacity(0.78 if opacity is None else float(opacity))
    eff_bg = alpha_composite_hex(fill, C.BG, eff_op)
    eff_accent = _ui_color(accent if accent is not None else C.BORDER, eff_bg)
    eff_stroke = _ui_color(stroke_color if stroke_color is not None else eff_accent, eff_bg)

    use_bar = accent_bar is not None and accent_bar != "none"
    right_pad = float(pad_x) + (0.14 if use_bar else 0.0)
    left_pad = float(pad_x)
    nat_w = float(content.width) + right_pad + left_pad
    eff_w = max(nat_w, float(width)) if width is not None else nat_w
    nat_h = float(content.height) + 2.0 * float(pad_y)
    eff_h = max(nat_h, float(min_height)) if min_height is not None else nat_h

    shell = _build_card_shell(
        eff_w,
        eff_h,
        float(corner_radius),
        fill,
        eff_op,
        eff_accent,
        accent_bar=accent_bar if use_bar else "none",
        stroke_color=eff_stroke,
        stroke_width=float(stroke_width),
        stroke_opacity=float(stroke_opacity),
    )
    shell_rect = getattr(shell, "bg", shell)
    if not hasattr(shell, "bg"):
        shell.bg = shell_rect
    is_right = bool(aligned_edge is RIGHT or (hasattr(aligned_edge, "__len__") and float(aligned_edge[0]) > 0.5))
    cx = (
        float(shell_rect.get_right()[0]) - right_pad - float(content.width) / 2.0
        if is_right
        else float(shell_rect.get_center()[0])
    )
    if content_align == "top":
        top_pad = max(0.24, min(float(pad_y), (eff_h - float(content.height)) / 2.0))
        cy = float(shell_rect.get_top()[1]) - top_pad - float(content.height) / 2.0
    else:
        cy = float(shell_rect.get_center()[1])
    content.move_to([cx, cy, float(content.get_center()[2])])

    grp = Group(shell, content)
    grp.shell = shell
    grp.bg = shell_rect
    grp.content = content
    grp.fill_opacity = eff_op
    grp._panel_spec = {
        "kind": "panel",
        "width": eff_w,
        "height": eff_h,
        "radius": float(corner_radius),
        "fill": fill,
        "opacity": eff_op,
        "accent": eff_accent,
        "accent_bar": accent_bar if use_bar else "none",
        "stroke_color": eff_stroke,
        "stroke_width": float(stroke_width),
        "stroke_opacity": float(stroke_opacity),
        "right_pad": right_pad,
        "left_pad": left_pad,
        "top_pad": float(pad_y),
        "is_right": is_right,
        "content_align": content_align,
        "depth_3d": False,
    }
    return grp


def _get_card_spec(card):
    """Return the mutable shell spec dict for a `panel` or `kpi_badge`."""
    for attr in ("_panel_spec", "_kpi_spec"):
        spec = getattr(card, attr, None)
        if spec is not None:
            return spec
    return None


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
        top_pad = max(0.24, min(float(spec.get("top_pad", CARD_DEFAULT_TOP_PAD)), (eff_h - float(content.height)) / 2.0))
        cy = shell_rect.get_top()[1] - top_pad - content.height / 2.0
    else:
        cy = 0.0
    content.move_to([cx, cy, z_content])

    card.submobjects = [new_shell, content]
    card.shell = new_shell
    card.bg = shell_rect
    card.content = content
    spec["height"] = eff_h
    if spec.get("content_align") == "top":
        card.shift([prev_cx - float(card.get_center()[0]), prev_top - float(card.get_top()[1]), 0.0])
    else:
        card.shift([prev_cx - float(card.get_center()[0]), prev_cy - float(card.get_center()[1]), 0.0])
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


def speaker_portrait_split(
    portrait_mob,
    content_mob,
    *,
    portrait_side: str = "RIGHT",
    buff: float = 0.45,
    max_width: float | None = SAFE_CONTENT_WIDTH,
    aligned_edge=ORIGIN,
    enforce_hierarchy: bool = True,
):
    """Single-speaker RTL split placing the person's portrait on the RIGHT by default
    and accompanying quote/bio/panels on the LEFT within the 80% active content width.

    When `enforce_hierarchy=True` (default), guarantees the speaker portrait is never
    dwarfed vertically below its supporting text panel.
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
            0.24,
            min(float(spec.get("top_pad", CARD_DEFAULT_TOP_PAD)), (float(spec["height"]) - float(content.height)) / 2.0),
        )
        cy = shell_rect.get_top()[1] - top_pad - content.height / 2.0
    else:
        cy = 0.0
    content.move_to([cx, cy, z_content])
    card.submobjects = [new_shell, content]
    card.shell = new_shell
    card.bg = shell_rect
    card.content = content
    spec["width"] = eff_w
    card.shift([prev_cx - float(card.get_center()[0]), prev_cy - float(card.get_center()[1]), 0.0])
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


__all__ = [
    "CARD_DEFAULT_PAD_Y",
    "CARD_MIN_PAD_Y",
    "CARD_DEFAULT_TOP_PAD",
    "CARD_MIN_TOP_PAD",
    "panel",
    "card_row",
    "speaker_portrait_split",
    "equalize_card_heights",
]
