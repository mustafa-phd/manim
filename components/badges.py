"""Parameterized badges, pills, plaques, duotone icons, and Arabic typography helpers.

All visual badges and plaques automatically enforce WCAG 2.2 AA contrast via
theme.ensure_contrast / theme.best_text_color and measure their backing box
from the rendered Arabic label so text never clips or touches borders.
"""
import math
import re
from pathlib import Path
from xml.sax.saxutils import escape

from manim import (BOLD, DOWN, RIGHT, UP, Circle, Group, Line,
                   MarkupText, RoundedRectangle, VGroup)

from components.arabic import AR_FONT, ar
from components.icons import ICONS_ROOT, load_sanitized_svg_mobject, resolve_icon_path
from components.tokens import (C, HEADLINE_MAX_WIDTH, WCAG_AA_LARGE,
                               alpha_composite_hex, best_text_color,
                               contrast_ratio, ensure_contrast)

REPO_ROOT = Path(__file__).resolve().parent.parent
ICONS = REPO_ROOT / "assets" / "icons" / "bootstrap"
FA = REPO_ROOT / "assets" / "icons" / "fa_pro" / "duotone"
BRANDS = REPO_ROOT / "assets" / "icons" / "fa_pro" / "brands"

CREAM = C.CREAM
GOLD, TEAL, CORAL = C.GOLD, C.TEAL, C.CORAL
VIOLET, GREEN, SKY, CLAY = C.VIOLET, C.GREEN, C.ACCENT, C.CLAY

_UI_FALLBACKS = (C.GOLD, C.BORDER, C.CREAM, C.BG)
_TEXT_FALLBACKS = (C.TEXT, C.CREAM, C.SHADOW)


def _ui_color(color, bg=C.BG):
    """Ensure a non-text UI/badge color meets WCAG 2.2 AA SC 1.4.11 (>= 3.0:1) on bg."""
    return ensure_contrast(color, bg, large=True, fallbacks=_UI_FALLBACKS)


def _text_color(color, bg=C.BG, large=False):
    """Ensure a text color meets WCAG 2.2 AA SC 1.4.3 (>= 4.5:1 normal, >= 3.0:1 large)."""
    return ensure_contrast(color, bg, large=large, fallbacks=_TEXT_FALLBACKS)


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


def _mob_hex(color_obj):
    if hasattr(color_obj, "to_hex"):
        return str(color_obj.to_hex()).upper()
    return str(color_obj).upper()


def _flatten(mob):
    if not mob.submobjects:
        return [mob]
    return [leaf for sub in mob.submobjects for leaf in _flatten(sub)]


def _svg(path, color, height, secondary=None, sec_opacity=0.55):
    mob = load_sanitized_svg_mobject(path, icons_root=ICONS_ROOT)
    layers = _flatten(mob)
    for i, layer in enumerate(layers):
        if secondary is not None and i == 0 and len(layers) >= 2:
            layer.set_fill(secondary, opacity=sec_opacity).set_stroke(width=0)
        else:
            layer.set_fill(color, opacity=1).set_stroke(width=0)
    mob.scale_to_fit_height(height)
    return mob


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
    safe_color = _ui_color(color, bg) if bg is not None else color
    secondary = SECONDARY.get(safe_color, GOLD)
    sec_op = 0.55
    if bg is not None:
        secondary = _ui_color(secondary, bg)
        sec_op = _safe_ui_opacity(secondary, bg, sec_op)
    svg_path, is_fa = _resolve_badge_icon_path(name, prefer_fa=True)
    return _svg(svg_path, safe_color, height, secondary if is_fa else None, sec_opacity=sec_op)


_ICON_SECONDARY_FALLBACKS = (C.CLAY, C.SLATE_LIGHT, C.BORDER, C.GOLD, C.CREAM)


def deep_icon(name, color, height=0.9, bg=None):
    """Multicolour support icon in saturated deep tones (STANDARDS.md §6)."""
    safe_color = _ui_color(color, bg) if bg is not None else color
    svg_path, is_fa = _resolve_badge_icon_path(name, prefer_fa=True)
    if is_fa:
        mob = load_sanitized_svg_mobject(svg_path, icons_root=ICONS_ROOT)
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
                halo.scale([p_w * 1.02 / halo.width, p_h * 1.02 / halo.height, 1])
                halo.move_to(p_c)
        sec = _DEEP_SECOND.get(safe_color, C.AMBER_DARK)
        if bg is not None:
            comp = alpha_composite_hex(sec, bg, 0.95)
            if contrast_ratio(comp, bg) < WCAG_AA_LARGE:
                sec = ensure_contrast(C.CLAY, bg, large=True, fallbacks=_ICON_SECONDARY_FALLBACKS)
        for i, layer in enumerate(layers):
            if i == 0 and len(layers) >= 2:
                layer.set_fill(sec, opacity=0.95).set_stroke(width=0)
            else:
                layer.set_fill(safe_color, opacity=1).set_stroke(width=0)
        mob.scale_to_fit_height(height)
        return mob
    return _svg(svg_path, safe_color, height)


def safe_deep_icon(name, color, bg, height=0.8):
    """Build a bundled duotone icon whose every visible layer meets WCAG SC 1.4.11 (>= 3.0:1) on bg."""
    safe_primary = ensure_contrast(color, bg, large=True, fallbacks=(C.GOLD, C.BORDER, C.CREAM, C.INK))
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


_PCT_TOKEN_RE = re.compile(r"(?:[%٪]\s*[+-]?\d[\d.,]*|[+-]?\d[\d.,]*\s*[%٪]|[%٪])")
_PURE_PCT_RE = re.compile(r"^\s*(?:[%٪]\s*[+-]?\d[\d.,]*|[+-]?\d[\d.,]*\s*[%٪]|[%٪])\s*$")


def _num_markup(text, size, color):
    """Render a numeric/symbol fragment strictly via MarkupText in bold Noto Kufi Arabic."""
    mob = MarkupText(escape(text), font=AR_FONT, weight=BOLD, font_size=size, color=color)
    mob._base_font_size = float(size)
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


def big(text, size=84, color=CREAM, shadow=False, bg=None):
    """Primary Arabic display label at full brightness (no black shadow copy)."""
    safe_color = _text_color(color, bg) if bg is not None else color
    allow = any(ch.isdigit() for ch in text)
    return ar(text, size=size, color=safe_color, allow_latin=allow)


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


def headline(text, size=52, color=C.TEXT, max_width=HEADLINE_MAX_WIDTH):
    """Arabic headline capped at HEADLINE_MAX_WIDTH (10.4) to clear top-left logo."""
    safe_color = _text_color(color, C.BG)
    mob = ar(text, size=size, color=safe_color)
    if mob.width > max_width and mob.width > 0:
        mob.scale_to_fit_width(max_width)
    return mob


def label_plate(mob, color=GOLD, pad_x=0.38, pad_y=0.22, opacity=0.90,
                radius=0.28, fill=C.BG, stroke_width=3):
    """Contrast plate sized FROM the measured label + fixed padding (STANDARDS.md §2/F3)."""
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
    txt = big(label_text, size=size, color=fg, bg=fill)
    if txt.width > max_width and txt.width > 0:
        txt.scale_to_fit_width(max_width)
    if icon_name:
        ic = deep_icon(icon_name, safe_accent, height=max(0.42, txt.height * 1.1), bg=fill)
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
    txt = big(label_text, size=size, color=fg, bg=fill)
    if txt.width > max_width and txt.width > 0:
        txt.scale_to_fit_width(max_width)
    if icon_name:
        ic = deep_icon(icon_name, safe_accent, height=max(0.46, txt.height * 1.05), bg=fill)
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
    note = big(text, size=size, color=fg, bg=C.SHADOW)
    if note.width > max_width and note.width > 0:
        note.scale_to_fit_width(max_width)
    note.move_to([0, y, 0])
    return hero_plaque(note, safe_border, pad_x=0.45, pad_y=0.20)


def secondary_lines(lines, color=GOLD, max_width=4.5, size=54, text_color=CREAM, buff=0.16):
    """Stacked cream qualifier lines keeping readable effective size."""
    safe_text = _text_color(text_color, C.BG)
    mob = VGroup(*[big(t, size=size, color=safe_text, bg=C.BG) for t in lines]).arrange(DOWN, buff=buff)
    if mob.width > max_width and mob.width > 0:
        mob.scale_to_fit_width(max_width)
    return mob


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


def divider(color=GOLD, width=1.35, stroke_width=5, opacity=0.9):
    """Horizontal rule between stacked lines (vertical dotted stub banned)."""
    safe_color = _ui_color(color, C.BG)
    return Line([-width / 2, 0, 0], [width / 2, 0, 0],
                color=safe_color, stroke_width=stroke_width, stroke_opacity=opacity)


def emblem_medallion(icon_name, color=GOLD, radius=0.68, fill=C.SURFACE,
                     icon_scale=0.96, stroke_width=2.6):
    """Clean circular institutional medallion housing a single bundled SVG icon."""
    safe_color = _ui_color(color, fill)
    outer = Circle(
        radius=radius, fill_color=fill, fill_opacity=0.94,
        stroke_color=safe_color, stroke_width=stroke_width,
    )
    inner_op = _safe_ui_opacity(safe_color, fill, 0.25)
    inner = Circle(
        radius=radius * 0.88, fill_opacity=0,
        stroke_color=safe_color, stroke_width=0.9, stroke_opacity=inner_op,
    )
    ic = deep_icon(icon_name, safe_color, height=radius * icon_scale, bg=fill)
    ic.move_to(outer.get_center())
    return VGroup(outer, inner, ic)


def icon_divider(icon_name, color=GOLD, width=4.4, icon_height=0.46,
                 stroke_width=3.5, opacity=0.92, buff=0.28):
    """Split horizontal gold hairline rule flanking a centered duotone icon."""
    safe_color = _ui_color(color, C.BG)
    ic = deep_icon(icon_name, safe_color, height=icon_height, bg=C.BG)
    arm_w = max(0.55, (width - ic.width - 2 * buff) / 2)
    left_arm = Line([-arm_w / 2, 0, 0], [arm_w / 2, 0, 0],
                    color=safe_color, stroke_width=stroke_width, stroke_opacity=opacity)
    right_arm = Line([-arm_w / 2, 0, 0], [arm_w / 2, 0, 0],
                     color=safe_color, stroke_width=stroke_width, stroke_opacity=opacity)
    return VGroup(left_arm, ic, right_arm).arrange(RIGHT, buff=buff)


__all__ = [
    "REPO_ROOT", "ICONS", "FA", "BRANDS",
    "CREAM", "GOLD", "TEAL", "CORAL", "VIOLET", "GREEN", "SKY", "CLAY",
    "SECONDARY", "BRAND_MAP", "FA_MAP",
    "ensure_contrast", "best_text_color",
    "icon", "deep_icon", "safe_deep_icon", "_flatten", "num", "big", "bignum", "pct_mark", "pct_num",
    "headline", "label_plate", "pill", "status_chip", "institutional_seal",
    "hero_plaque", "bottom_note", "secondary_lines", "arabic_question", "qmark",
    "badge_clear", "divider", "emblem_medallion", "icon_divider",
]
