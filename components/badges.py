"""Parameterized badges, pills, plaques, duotone icons, and Arabic typography helpers.

All visual badges and plaques automatically enforce WCAG 2.2 AA contrast via
theme.ensure_contrast / theme.best_text_color and measure their backing box
from the rendered Arabic label so text never clips or touches borders.
"""
import re
from pathlib import Path
from xml.sax.saxutils import escape

from manim import (BOLD, DOWN, LEFT, RIGHT, UP, Circle, Group, Line,
                   MarkupText, RoundedRectangle, VGroup)

from components.arabic import AR_FONT, ar, split_arabic_lines as _split_arabic_lines
from components.icons import (ICONS_ROOT, flatten_icon_layers as _flatten,
                              load_icon, resolve_icon_path)
from components.layout import fit as _fit_mob
from components.tokens import (C, HEADLINE_MAX_WIDTH, MIN_FONT_SIZE,
                               alpha_composite_hex, best_text_color,
                               ensure_contrast,
                               safe_ui_opacity as _safe_ui_opacity,
                               text_color as _text_color,
                               ui_color as _ui_color)

_DARK_SURFACES = (C.BG, C.SURFACE, C.INDIGO)


def _dark_ui_opacity(fg_hex, opacity, bg=None):
    """Return an opacity in [opacity, 1.0] guaranteeing >= 3.0:1 SC 1.4.11 contrast on bg
    (or across all dark surfaces BG, SURFACE, INDIGO when bg is None)."""
    if bg is not None:
        return _safe_ui_opacity(fg_hex, bg, opacity)
    return max(_safe_ui_opacity(fg_hex, surf, opacity) for surf in _DARK_SURFACES)

REPO_ROOT = Path(__file__).resolve().parent.parent
ICONS = REPO_ROOT / "assets" / "icons" / "bootstrap"
FA = REPO_ROOT / "assets" / "icons" / "fa_pro" / "duotone"
BRANDS = REPO_ROOT / "assets" / "icons" / "fa_pro" / "brands"

CREAM = C.CREAM
GOLD, TEAL, CORAL = C.GOLD, C.TEAL, C.CORAL
VIOLET, GREEN, SKY, CLAY = C.VIOLET, C.GREEN, C.ACCENT, C.CLAY


SECONDARY = {
    GOLD: CORAL, CORAL: GOLD, TEAL: SKY, SKY: VIOLET,
    VIOLET: TEAL, GREEN: GOLD, CLAY: GOLD,
}
_DEEP_SECOND = {
    GOLD: C.GOLD_DEEP, TEAL: C.TEAL_DEEP, CORAL: C.DANGER_DEEP,
    SKY: C.NAVY_DEEP, VIOLET: C.SURFACE, GREEN: C.TEAL_DEEP,
    CLAY: C.AMBER_DARK, CREAM: GOLD,
}
BRAND_MAP = {
    "facebook": "facebook", "youtube": "youtube",
    "instagram": "instagram", "tiktok": "tiktok",
}

FA_MAP = {
    "arrow-left": "arrow-left", "arrow-right": "arrow-right", "arrow-down": "arrow-down",
    "arrow-left-right": "arrow-left-arrow-right", "arrow-up-circle-fill": "circle-arrow-up", "graph-down-arrow": "arrow-trend-down",
    "file-earmark-text-fill": "file-lines", "file-earmark-text": "file-lines", "file-earmark-x-fill": "file-circle-xmark",
    "file-earmark-check-fill": "file-circle-check", "journal-text": "book-open", "clipboard-data-fill": "clipboard-list",
    "clipboard-check-fill": "clipboard-check", "list-check": "list-check", "copy": "copy",
    "folder-fill": "folder-open", "building-fill": "building", "building-x": "building-circle-xmark",
    "building-add": "building-circle-check", "building-fill-add": "building-circle-check", "building-fill-gear": "building-shield",
    "bank": "landmark", "bank2": "building-columns", "house-lock-fill": "house-lock",
    "door-open-fill": "door-open", "shop": "shop", "shop-window": "store",
    "cart-fill": "cart-shopping", "truck": "truck", "people-fill": "users",
    "person-fill": "user", "person-check-fill": "user-check", "person-x-fill": "user-xmark",
    "person-fill-gear": "user-gear", "person-badge-fill": "id-card", "person-workspace": "user",
    "person-fill-exclamation": "circle-exclamation", "phone": "mobile-screen", "phone-fill": "mobile-screen-button",
    "phone-vibrate-fill": "mobile-screen", "tablet-fill": "tablet-screen-button", "display-fill": "display",
    "cpu-fill": "microchip", "router-fill": "router", "wifi": "wifi",
    "broadcast": "tower-broadcast", "cloud-fill": "cloud", "cloud-check-fill": "cloud-check",
    "database-fill": "database", "hdd-stack-fill": "server", "hdd-rack-fill": "server",
    "grid-3x3-gap-fill": "grid-2", "diagram-3-fill": "diagram-project", "diagram-2-fill": "sitemap",
    "link-45deg": "link", "intersect": "object-intersect", "funnel-fill": "filter",
    "gear-fill": "gear", "shield-fill": "shield-halved", "shield-lock-fill": "shield-halved",
    "shield-slash-fill": "shield-slash", "shield-fill-exclamation": "shield-exclamation", "eye-fill": "eye",
    "eye-slash-fill": "eye-slash", "search": "magnifying-glass", "bell-fill": "bell",
    "calendar-fill": "calendar-day", "calendar-check-fill": "calendar-check", "calendar-x-fill": "calendar-xmark",
    "calendar-event-fill": "calendar-days", "clock-history": "clock-rotate-left", "hourglass-split": "hourglass-half",
    "calculator-fill": "calculator", "receipt": "receipt", "cash-stack": "money-bill-wave",
    "cash-coin": "coins", "wallet-fill": "wallet", "piggy-bank-fill": "piggy-bank",
    "credit-card-fill": "credit-card", "credit-card-2-front-fill": "credit-card", "globe2": "globe",
    "globe-americas-fill": "earth-americas", "geo-alt-fill": "location-dot", "megaphone-fill": "megaphone",
    "newspaper": "newspaper", "lightbulb-fill": "lightbulb", "mortarboard-fill": "graduation-cap",
    "beaker-fill": "flask-vial", "palette-fill": "palette", "pencil-fill": "pencil",
    "scissors": "scissors", "briefcase-fill": "briefcase", "box-seam-fill": "box",
    "chat-dots-fill": "message", "chat-quote-fill": "quote-left", "sunrise-fill": "sun",
    "snow": "snowflake", "droplet-fill": "droplet", "lightning-charge-fill": "bolt",
    "fuel-pump-fill": "gas-pump", "x-circle-fill": "circle-xmark", "check-circle-fill": "circle-check",
    "question-circle-fill": "circle-question", "patch-question-fill": "circle-question", "patch-check-fill": "badge-check",
    "exclamation-triangle-fill": "triangle-exclamation", "exclamation-circle-fill": "circle-exclamation", "ban-fill": "ban",
    "play-circle-fill": "circle-play", "circle-fill": "circle",
}


def _resolve_badge_icon_path(name, *, prefer_fa=True):
    """Resolve a badge/card icon via canonical components.icons with strict containment."""
    if prefer_fa:
        mapped = FA_MAP.get(name)
        if mapped:
            try:
                return resolve_icon_path(mapped, pack="fa_pro", style="duotone", icons_root=ICONS_ROOT), True
            except (FileNotFoundError, ValueError):
                pass
        try:
            return resolve_icon_path(name, pack="fa_pro", style="duotone", icons_root=ICONS_ROOT), True
        except FileNotFoundError:
            pass
    if name in BRAND_MAP:
        try:
            return resolve_icon_path(BRAND_MAP[name], pack="fa_pro", style="brands", icons_root=ICONS_ROOT), False
        except FileNotFoundError:
            pass
    return resolve_icon_path(name, pack="bootstrap", icons_root=ICONS_ROOT), False


def icon(name, color, height=0.8, bg=None):
    """Clean single icon from bundled `assets/icons/` (duotone FA Pro, Brands, or single Bootstrap SVG)."""
    eff_bg = C.BG if bg is None else bg
    safe_color = _ui_color(color, eff_bg)
    secondary = _ui_color(SECONDARY.get(safe_color, GOLD), eff_bg)
    sec_op = _dark_ui_opacity(secondary, 0.55, bg=bg)
    svg_path, is_fa = _resolve_badge_icon_path(name, prefer_fa=True)
    return load_icon(
        svg_path,
        color=safe_color,
        secondary_color=secondary if is_fa else None,
        height=height,
        icons_root=ICONS_ROOT,
        secondary_opacity=sec_op,
        bg=eff_bg,
        enforce_wcag=True,
    )


_ICON_SECONDARY_FALLBACKS = (C.CLAY, C.SLATE_LIGHT, C.BORDER, C.GOLD, C.CREAM)


def deep_icon(name, color, height=0.9, bg=None):
    """Multicolour support icon in saturated deep tones."""
    eff_bg = C.BG if bg is None else bg
    safe_color = _ui_color(color, eff_bg)
    svg_path, is_fa = _resolve_badge_icon_path(name, prefer_fa=True)
    if is_fa:
        sec = _DEEP_SECOND.get(safe_color, C.AMBER_DARK)
        mob = load_icon(
            svg_path,
            color=safe_color,
            secondary_color=sec,
            height=height,
            icons_root=ICONS_ROOT,
            secondary_opacity=0.95,
            bg=eff_bg,
            enforce_wcag=True,
            secondary_fallbacks=_ICON_SECONDARY_FALLBACKS,
        )
        layers = _flatten(mob)
        if len(layers) >= 2:
            halo = layers[0]
            p_w = max(l.get_right()[0] for l in layers[1:]) - min(l.get_left()[0] for l in layers[1:])
            p_h = max(l.get_top()[1] for l in layers[1:]) - min(l.get_bottom()[1] for l in layers[1:])
            p_c = [
                (max(l.get_right()[0] for l in layers[1:]) + min(l.get_left()[0] for l in layers[1:])) / 2,
                (max(l.get_top()[1] for l in layers[1:]) + min(l.get_bottom()[1] for l in layers[1:])) / 2,
                0,
            ]
            if p_w > 0 and p_h > 0 and (p_w < halo.width < p_w * 1.35 and p_h < halo.height < p_h * 1.35):
                halo.stretch_to_fit_width(p_w * 1.02)
                halo.stretch_to_fit_height(p_h * 1.02)
                halo.move_to(p_c)
                mob.scale_to_fit_height(height)
        return mob
    return load_icon(
        svg_path,
        color=safe_color,
        height=height,
        icons_root=ICONS_ROOT,
        bg=eff_bg,
        enforce_wcag=True,
    )


def safe_deep_icon(name, color, bg, height=0.8):
    """Build a bundled duotone icon whose every visible layer meets WCAG SC 1.4.11 (>= 3.0:1) on bg."""
    safe_primary = _ui_color(color, bg)
    return deep_icon(name, safe_primary, height=height, bg=bg)


_PCT_TOKEN_RE = re.compile(r"(?:[%٪]\s*[+-]?\d[\d.,]*|[+-]?\d[\d.,]*\s*[%٪]|[%٪])")
_PURE_PCT_RE = re.compile(r"^\s*(?:[%٪]\s*[+-]?\d[\d.,]*|[+-]?\d[\d.,]*\s*[%٪]|[%٪])\s*$")


def _num_markup(text, size, color):
    """Render a numeric/symbol fragment strictly via MarkupText in bold Noto Kufi Arabic."""
    mob = MarkupText(escape(text), font=AR_FONT, weight=BOLD, font_size=size, color=color)
    mob._base_font_size = float(size)
    mob._effective_font_size = float(size)
    mob._orig_height = float(mob.height)
    mob._orig_width = float(mob.width)
    return mob


def num(text, size=44, color=C.TEXT, bg=C.BG):
    """Latin digits/symbols in bold Noto Kufi Arabic via MarkupText; any '%' or '٪' routes through BiDi-immune pct_num()."""
    safe_color = _text_color(color, bg) if bg is not None else color
    s = str(text)
    if "%" in s or "٪" in s:
        if _PURE_PCT_RE.match(s):
            return pct_num(s, size=size, color=safe_color, bg=bg)
        parts = []
        pos = 0
        for match in _PCT_TOKEN_RE.finditer(s):
            before = s[pos:match.start()].strip()
            if before:
                parts.append(_num_markup(before, size=size, color=safe_color))
            parts.append(pct_num(match.group(0), size=size, color=safe_color, bg=bg))
            pos = match.end()
        tail = s[pos:].strip()
        if tail:
            parts.append(_num_markup(tail, size=size, color=safe_color))
        if len(parts) == 1:
            return parts[0]
        return VGroup(*parts).arrange(RIGHT, buff=max(0.08, size / 700.0))
    return _num_markup(s, size=size, color=safe_color)


def big(text, size=84, color=CREAM, shadow=False, bg=None, alignment="RIGHT"):
    """Primary Arabic display label at full brightness (right-aligned by default for multi-line)."""
    safe_color = _text_color(color, bg) if bg is not None else color
    allow = any(ch.isdigit() for ch in text)
    return ar(text, size=size, color=safe_color, allow_latin=allow, alignment=alignment)


def bignum(text, size=200, color=GOLD, shadow=False, bg=C.BG):
    """Hero numeral with thousands-comma lifted 0.10*height toward baseline (BiDi-safe for %)."""
    safe_color = _text_color(color, bg) if bg is not None else color
    s = str(text)
    if "%" in s or "٪" in s:
        return num(s, size=size, color=safe_color, bg=bg)
    mob = num(s, size=size, color=safe_color, bg=bg)
    if "," in s and len(mob.submobjects) == len(s):
        mob.submobjects[s.index(",")].shift(UP * mob.height * 0.10)
    return mob


def pct_mark(height, color=GOLD, bg=C.BG):
    """Drawn geometric % sign immune to BiDi glyph reordering."""
    safe_color = _text_color(color, bg) if bg is not None else color
    w, r, sw = height * 0.62, height * 0.16, max(5.5, height * 8.5)
    slash = Line([-w / 2, -height / 2, 0], [w / 2, height / 2, 0], color=safe_color, stroke_width=sw)
    top = Circle(radius=r, color=safe_color, stroke_width=sw).move_to([-w * 0.30, height * 0.30, 0])
    bot = Circle(radius=r, color=safe_color, stroke_width=sw).move_to([w * 0.30, -height * 0.30, 0])
    return VGroup(slash, top, bot)


def pct_num(text, size=138, color=GOLD, bg=C.BG):
    """BiDi-immune percentage: % explicitly placed visually LEFT of its digits."""
    safe_color = _text_color(color, bg) if bg is not None else color
    clean = str(text).replace("%", "").replace("٪", "").strip()
    if not clean:
        return VGroup(pct_mark(max(0.18, size / 95.0), safe_color, bg=bg))
    digits = bignum(clean, size=size, color=safe_color, bg=bg)
    mark = pct_mark(digits.height * 0.92, safe_color, bg=bg)
    buff = max(0.06, min(0.18, digits.height * 0.14))
    return VGroup(mark, digits).arrange(RIGHT, buff=buff)


def fit_arabic_text(text, max_width, size=MIN_FONT_SIZE, color=CREAM, bg=None,
                    buff=0.14, max_lines=3, min_font_size=MIN_FONT_SIZE,
                    aligned_edge=RIGHT):
    """Render Arabic text fitting `max_width` without ever crushing below `min_font_size` (38pt).

    Scales down proportionally only within `[min_font_size, size]`; if the single line would
    drop below `min_font_size`, wraps multi-word Arabic text into balanced right-aligned lines.
    """
    safe_size = max(int(min_font_size), int(size))
    mob = big(str(text), size=safe_size, color=color, bg=bg)
    if max_width is None or max_width <= 0 or mob.width <= max_width:
        return mob
    min_scale = float(min_font_size) / float(safe_size)
    if mob.width * min_scale <= max_width:
        return _fit_mob(mob, max_width=max_width, min_font_size=min_font_size)
    words = [w for w in str(text).split() if w]
    if len(words) >= 2 and max_lines >= 2:
        line_pt = max(int(min_font_size), min(safe_size, int(min_font_size) + 2))
        best_grp = None
        for n_lines in range(2, min(max_lines, len(words)) + 1):
            lines = _split_arabic_lines(text, n_lines)
            grp = VGroup(*[big(ln, size=line_pt, color=color, bg=bg) for ln in lines]).arrange(
                DOWN, buff=buff, aligned_edge=aligned_edge
            )
            _fit_mob(grp, max_width=max_width, min_font_size=min_font_size)
            best_grp = grp
            if grp.width <= max_width + 1e-6:
                return grp
        if best_grp is not None:
            return best_grp
    return _fit_mob(mob, max_width=max_width, min_font_size=min_font_size)


def headline(text, size=52, color=C.TEXT, max_width=HEADLINE_MAX_WIDTH, aligned_edge=RIGHT):
    """Arabic headline capped at HEADLINE_MAX_WIDTH (10.4) to clear top-left logo (right-aligned by default)."""
    safe_color = _text_color(color, C.BG)
    return fit_arabic_text(
        text, max_width=max_width, size=size, color=safe_color, bg=C.BG,
        max_lines=2, aligned_edge=aligned_edge,
    )


def label_plate(mob, color=GOLD, pad_x=0.38, pad_y=0.22, opacity=0.90,
                radius=0.28, fill=C.BG, stroke_width=3):
    """Contrast plate sized FROM the measured label + fixed padding."""
    eff_bg = alpha_composite_hex(fill, C.BG, opacity)
    safe_border = _ui_color(color, eff_bg)
    bg = RoundedRectangle(
        corner_radius=radius, width=mob.width + 2 * pad_x,
        height=mob.height + 2 * pad_y, fill_color=fill,
        fill_opacity=opacity, stroke_color=safe_border, stroke_width=stroke_width,
    )
    bg.move_to(mob.get_center())
    return Group(bg, mob)


def pill(text, color, pad_x=0.62, pad_y=0.38, fill=C.BG,
         opacity=0.92, stroke_width=3.5, radius=0.24):
    """Dark plaque measured FROM its text with explicit padding on every side."""
    eff_bg = alpha_composite_hex(fill, C.BG, opacity)
    safe_border = _ui_color(color, eff_bg)
    bg = RoundedRectangle(
        corner_radius=radius, width=text.width + pad_x,
        height=text.height + pad_y, fill_color=fill,
        fill_opacity=opacity, stroke_color=safe_border,
        stroke_width=stroke_width,
    )
    bg.move_to(text.get_center())
    return Group(bg, text)


def status_chip(label_text, accent=GOLD, icon_name=None, fill=C.BG,
                size=40, pad_x=0.45, pad_y=0.22, max_width=5.2):
    """Parameterized RTL status chip with optional duotone icon and auto-contrast."""
    fg = _text_color(CREAM, fill)
    safe_accent = _ui_color(accent, fill)
    txt = fit_arabic_text(label_text, max_width=max_width, size=size, color=fg, bg=fill, max_lines=2)
    if icon_name:
        ic = deep_icon(icon_name, safe_accent, height=max(0.42, min(0.75, txt.height * 1.1)), bg=fill)
        content = VGroup(txt, ic).arrange(RIGHT, buff=0.22)
    else:
        content = txt
    return label_plate(content, color=safe_accent, pad_x=pad_x, pad_y=pad_y, fill=fill)


def institutional_seal(label_text, accent=CORAL, fill=C.CRIMSON_DARK, icon_name="shield-slash-fill",
                       size=46, pad_x=0.52, pad_y=0.26, max_width=5.6):
    """High-contrast double-bordered institutional status seal with RTL duotone icon.

    Measures its double frame directly from the rendered Arabic text (so initial-baa
    dot centering and WCAG 2.2 AA contrast are enforced at the root component level).
    """
    fg = _text_color(CREAM, fill)
    safe_accent = _ui_color(accent, fill)
    txt = fit_arabic_text(label_text, max_width=max_width, size=size, color=fg, bg=fill, max_lines=2)
    if icon_name:
        ic = deep_icon(icon_name, safe_accent, height=max(0.46, min(0.80, txt.height * 1.05)), bg=fill)
        content = VGroup(txt, ic).arrange(RIGHT, buff=0.24)
    else:
        content = txt
    w = content.width + 2 * pad_x
    h = content.height + 2 * pad_y
    outer = RoundedRectangle(
        corner_radius=0.18, width=w, height=h,
        fill_color=fill, fill_opacity=0.96,
        stroke_color=safe_accent, stroke_width=4.0,
    )
    inner_op = _safe_ui_opacity(safe_accent, fill, 0.55)
    inner = RoundedRectangle(
        corner_radius=0.13, width=w - 0.14, height=h - 0.14,
        fill_opacity=0, stroke_color=safe_accent, stroke_width=1.4, stroke_opacity=inner_op,
    )
    content.move_to(outer.get_center())
    inner.move_to(outer.get_center())
    return Group(outer, inner, content)


def hero_plaque(mob, color, pad_x=0.42, pad_y=0.30, fill=C.SHADOW, opacity=0.90):
    """Near-opaque plaque measured from hero group so text never sits raw on busy photos."""
    eff_bg = alpha_composite_hex(fill, C.BG, opacity)
    safe_border = _ui_color(color, eff_bg)
    stroke_op = max(
        _safe_ui_opacity(safe_border, eff_bg, 0.85),
        _safe_ui_opacity(safe_border, C.BG, 0.85),
    )
    rect = RoundedRectangle(
        corner_radius=0.22, width=mob.width + 2 * pad_x,
        height=mob.height + 2 * pad_y, fill_color=fill,
        fill_opacity=opacity, stroke_color=safe_border, stroke_width=3,
        stroke_opacity=stroke_op,
    )
    rect.move_to(mob.get_center())
    return Group(rect, mob)


def bottom_note(text, y, color=SKY, max_width=10.9, size=56):
    """Bottom note capped at max_width on a plaque, never edge-to-edge."""
    fg = _text_color(CREAM, C.SHADOW)
    safe_border = _ui_color(color, C.SHADOW)
    note = fit_arabic_text(text, max_width=max_width, size=size, color=fg, bg=C.SHADOW, max_lines=2)
    note.move_to([0, y, 0])
    return hero_plaque(note, safe_border, pad_x=0.45, pad_y=0.20)


def secondary_lines(lines, color=GOLD, max_width=4.5, size=54, text_color=CREAM, buff=0.16,
                    aligned_edge=RIGHT):
    """Stacked cream qualifier lines keeping readable effective size (>= 38pt), right-aligned by default."""
    safe_text = _text_color(text_color, C.BG)
    mob = VGroup(*[big(t, size=size, color=safe_text, bg=C.BG) for t in lines]).arrange(
        DOWN, buff=buff, aligned_edge=aligned_edge
    )
    _fit_mob(mob, max_width=max_width, min_font_size=MIN_FONT_SIZE)
    return mob


def icon_label_block(
    title,
    subtitle=None,
    *,
    icon_name="check-circle-fill",
    accent=GOLD,
    title_size=44,
    sub_size=38,
    max_width=6.4,
    icon_height=0.58,
    buff=0.28,
    bg=C.BG,
    with_badge=True,
):
    """RTL icon + label block: icon on the RIGHT, right-aligned Arabic title & optional subtitle flowing LEFT."""
    eff_bg = C.BG if bg is None else bg
    safe_accent = _ui_color(accent, eff_bg)
    fg_title = _text_color(CREAM, eff_bg)
    fg_sub = _text_color(C.TEXT_SOFT, eff_bg)

    if with_badge:
        badge_r = max(0.36, icon_height * 0.68)
        badge_fill = C.SURFACE_CARD
        eff_badge_bg = alpha_composite_hex(badge_fill, eff_bg, 0.88)
        ring = Circle(
            radius=badge_r,
            fill_color=badge_fill,
            fill_opacity=0.88,
            stroke_color=safe_accent,
            stroke_width=2.4,
        )
        ic = safe_deep_icon(icon_name, safe_accent, eff_badge_bg, height=icon_height)
        ic.move_to(ring.get_center())
        icon_mob = Group(ring, ic)
    else:
        icon_mob = safe_deep_icon(icon_name, safe_accent, eff_bg, height=icon_height)

    text_max_w = max(2.0, float(max_width) - icon_mob.width - float(buff))
    t_mob = fit_arabic_text(
        str(title),
        max_width=text_max_w,
        size=max(MIN_FONT_SIZE, int(title_size)),
        color=fg_title,
        bg=eff_bg,
        max_lines=2,
        aligned_edge=RIGHT,
    )
    if subtitle:
        s_mob = fit_arabic_text(
            str(subtitle),
            max_width=text_max_w,
            size=max(MIN_FONT_SIZE, int(sub_size)),
            color=fg_sub,
            bg=eff_bg,
            max_lines=3,
            aligned_edge=RIGHT,
        )
        text_grp = VGroup(t_mob, s_mob).arrange(DOWN, buff=0.14, aligned_edge=RIGHT)
    else:
        text_grp = t_mob

    text_grp.next_to(icon_mob, LEFT, buff=buff)
    if subtitle:
        icon_mob.set_y(t_mob.get_center()[1])
    else:
        icon_mob.set_y(text_grp.get_center()[1])
    block = Group(text_grp, icon_mob)
    block.icon_mob = icon_mob
    block.text_mob = text_grp
    return block


def icon_label_list(
    items,
    *,
    accent=GOLD,
    title_size=42,
    sub_size=38,
    max_width=8.6,
    icon_height=0.52,
    buff=0.26,
    item_buff=0.30,
    bg=C.BG,
    with_badge=True,
):
    """Vertical RTL stack of icon+label rows with all right-side icons aligned on one crisp column.

    Each item may be a `(icon_name, title)` tuple, `(icon_name, title, subtitle)` tuple,
    or dict with keys `icon_name`/`icon`, `title`, optional `subtitle`, optional `accent`.
    """
    if not items:
        raise ValueError("icon_label_list requires at least one item")
    rows = []
    for entry in items:
        if isinstance(entry, dict):
            ic_name = entry.get("icon_name") or entry.get("icon") or "check-circle-fill"
            title = entry.get("title", "")
            subtitle = entry.get("subtitle")
            col = entry.get("accent", accent)
        elif isinstance(entry, (tuple, list)):
            ic_name = entry[0] if len(entry) > 0 else "check-circle-fill"
            title = entry[1] if len(entry) > 1 else ""
            subtitle = entry[2] if len(entry) > 2 else None
            col = entry[3] if len(entry) > 3 else accent
        else:
            ic_name, title, subtitle, col = "check-circle-fill", str(entry), None, accent
        rows.append(
            icon_label_block(
                title,
                subtitle=subtitle,
                icon_name=ic_name,
                accent=col,
                title_size=title_size,
                sub_size=sub_size,
                max_width=max_width,
                icon_height=icon_height,
                buff=buff,
                bg=bg,
                with_badge=with_badge,
            )
        )
    stack = Group(*rows).arrange(DOWN, buff=item_buff, aligned_edge=RIGHT)
    right_x = max(r.icon_mob.get_right()[0] for r in rows)
    for r in rows:
        dx = right_x - r.icon_mob.get_right()[0]
        if abs(dx) > 1e-6:
            r.shift(RIGHT * dx)
    stack.rows = rows
    return stack


def kpi_badge(
    value,
    label,
    *,
    unit=None,
    is_percent=False,
    accent=GOLD,
    icon_name=None,
    value_size=76,
    label_size=38,
    width=4.4,
    fill=C.SURFACE_CARD,
    opacity=0.76,
    radius=0.20,
):
    """Translucent KPI stat badge with right accent bar, BiDi-immune value, and RTL label-above-unit stack."""
    eff_bg = alpha_composite_hex(fill, C.BG, opacity)
    safe_accent = _ui_color(accent, eff_bg)
    max_inner = max(2.2, float(width) - 0.85)

    val_str = str(value)
    use_pct = is_percent or ("%" in val_str) or ("٪" in val_str)
    val_fg = ensure_contrast(accent, eff_bg, large=True)
    val_pt = max(MIN_FONT_SIZE, int(value_size))
    val_mob = (
        pct_num(val_str, size=val_pt, color=val_fg, bg=eff_bg)
        if use_pct
        else bignum(val_str, size=val_pt, color=val_fg, bg=eff_bg)
    )
    _fit_mob(val_mob, max_width=max_inner, min_font_size=MIN_FONT_SIZE)

    lbl_mob = fit_arabic_text(
        str(label),
        max_width=max_inner,
        size=max(MIN_FONT_SIZE, int(label_size)),
        color=ensure_contrast(CREAM, eff_bg),
        bg=eff_bg,
        max_lines=2,
        aligned_edge=RIGHT,
    )

    # Natural Arabic RTL top-to-bottom reading order: value -> primary label -> optional unit/qualifier
    text_rows = [val_mob, lbl_mob]
    if unit:
        unit_mob = fit_arabic_text(
            str(unit),
            max_width=max_inner,
            size=MIN_FONT_SIZE,
            color=ensure_contrast(C.TEXT_SOFT, eff_bg),
            bg=eff_bg,
            max_lines=1,
            aligned_edge=RIGHT,
        )
        text_rows.append(unit_mob)

    stack = VGroup(*text_rows).arrange(DOWN, buff=0.14, aligned_edge=RIGHT)

    if icon_name:
        ic = safe_deep_icon(icon_name, safe_accent, eff_bg, height=0.58)
        stack.next_to(ic, LEFT, buff=0.28)
        ic.set_y(val_mob.get_center()[1])
        inner = Group(stack, ic)
    else:
        inner = stack

    w = max(float(width), inner.width + 0.86)
    h = max(1.75, inner.height + 0.56)
    border_op = _safe_ui_opacity(C.BORDER, eff_bg, 0.55)
    shell = RoundedRectangle(
        corner_radius=radius,
        width=w,
        height=h,
        fill_color=fill,
        fill_opacity=opacity,
        stroke_color=C.BORDER,
        stroke_width=1.6,
        stroke_opacity=border_op,
    )
    accent_strip = RoundedRectangle(
        corner_radius=0.04,
        width=0.085,
        height=max(0.5, h - radius * 1.4),
        fill_color=safe_accent,
        fill_opacity=1.0,
        stroke_width=0,
    )
    accent_strip.move_to([shell.get_right()[0] - 0.10, shell.get_center()[1], 0])
    inner.move_to([
        accent_strip.get_left()[0] - 0.28 - inner.width / 2.0,
        shell.get_center()[1],
        0,
    ])
    badge = Group(shell, accent_strip, inner)
    badge.shell = shell
    badge.accent_bar = accent_strip
    badge.content = inner
    return badge


def arabic_question(size=235, color=GOLD, bg=C.BG):
    """Standalone Arabic hero ؟ extracted from Arabic context to match headline glyphs."""
    safe_color = _text_color(color, bg) if bg is not None else color
    glyph = ar("ه؟", size=size, color=safe_color).submobjects[0]
    return VGroup(glyph).move_to([0, 0, 0])


def qmark(size=120, color=GOLD, bg=C.BG):
    """Mirrored Arabic ؟ rendered strictly in Noto Kufi Arabic via Arabic shaping context."""
    return arabic_question(size=size, color=color, bg=bg)


def badge_clear(badge, host, clearance=0.18, y=None):
    """Place a badge wholly OUTSIDE its host's right edge by >= clearance."""
    x = host.get_right()[0] + clearance + badge.width / 2
    badge.move_to([x, host.get_top()[1] if y is None else y, 0])
    return badge


def divider(color=GOLD, width=1.35, stroke_width=5, opacity=0.9, bg=None):
    """Horizontal rule between stacked lines (vertical dotted stub banned)."""
    eff_bg = C.BG if bg is None else bg
    safe_color = _ui_color(color, eff_bg)
    safe_op = _dark_ui_opacity(safe_color, opacity, bg=bg)
    return Line([-width / 2, 0, 0], [width / 2, 0, 0],
                color=safe_color, stroke_width=stroke_width, stroke_opacity=safe_op)


def emblem_medallion(icon_name, color=GOLD, radius=0.68, fill=C.SURFACE,
                     icon_scale=0.96, stroke_width=2.6):
    """Clean circular institutional medallion housing a single bundled SVG icon."""
    eff_bg = alpha_composite_hex(fill, C.BG, 0.94)
    safe_color = _ui_color(color, eff_bg)
    outer = Circle(
        radius=radius, fill_color=fill, fill_opacity=0.94,
        stroke_color=safe_color, stroke_width=stroke_width,
    )
    inner_op = _safe_ui_opacity(safe_color, eff_bg, 0.25)
    inner = Circle(
        radius=radius * 0.88, fill_opacity=0,
        stroke_color=safe_color, stroke_width=0.9, stroke_opacity=inner_op,
    )
    ic = deep_icon(icon_name, safe_color, height=radius * icon_scale, bg=eff_bg)
    ic.move_to(outer.get_center())
    return VGroup(outer, inner, ic)


def icon_divider(icon_name, color=GOLD, width=4.4, icon_height=0.46,
                 stroke_width=3.5, opacity=0.92, buff=0.28, bg=None):
    """Split horizontal gold hairline rule flanking a centered duotone icon."""
    eff_bg = C.BG if bg is None else bg
    safe_color = _ui_color(color, eff_bg)
    safe_op = _dark_ui_opacity(safe_color, opacity, bg=bg)
    ic = deep_icon(icon_name, safe_color, height=icon_height, bg=eff_bg)
    arm_w = max(0.55, (width - ic.width - 2 * buff) / 2)
    left_arm = Line([-arm_w / 2, 0, 0], [arm_w / 2, 0, 0],
                    color=safe_color, stroke_width=stroke_width, stroke_opacity=safe_op)
    right_arm = Line([-arm_w / 2, 0, 0], [arm_w / 2, 0, 0],
                     color=safe_color, stroke_width=stroke_width, stroke_opacity=safe_op)
    return VGroup(left_arm, ic, right_arm).arrange(RIGHT, buff=buff)


__all__ = [
    "REPO_ROOT", "ICONS", "FA", "BRANDS",
    "CREAM", "GOLD", "TEAL", "CORAL", "VIOLET", "GREEN", "SKY", "CLAY",
    "SECONDARY", "BRAND_MAP", "FA_MAP",
    "ensure_contrast", "best_text_color",
    "icon", "deep_icon", "safe_deep_icon", "_flatten", "num", "big", "bignum", "pct_mark", "pct_num",
    "fit_arabic_text",
    "headline", "label_plate", "pill", "status_chip", "institutional_seal",
    "hero_plaque", "bottom_note", "secondary_lines", "icon_label_block", "icon_label_list", "kpi_badge",
    "arabic_question", "qmark",
    "badge_clear", "divider", "emblem_medallion", "icon_divider",
]
