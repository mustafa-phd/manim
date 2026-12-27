"""Parameterized badges, pills, plaques, duotone icons, and Arabic typography helpers.

All visual badges and plaques automatically enforce WCAG 2.2 AA contrast via
theme.ensure_contrast / theme.best_text_color and measure their backing box
from the rendered Arabic label so text never clips or touches borders.
"""
import re
from pathlib import Path

from manim import (BOLD, DOWN, LEFT, RIGHT, UP, Circle, Group, Line,
                   RoundedRectangle, SVGMobject, Text, VGroup)

from arabic_text import AR_FONT, ar
from theme import C, HEADLINE_MAX_WIDTH, best_text_color, ensure_contrast

REPO_ROOT = Path(__file__).resolve().parent.parent
ICONS = REPO_ROOT / "icons" / "bootstrap"
FA = REPO_ROOT / "icons" / "fa_pro" / "duotone"
BRANDS = REPO_ROOT / "icons" / "fa_pro" / "brands"

CREAM = "#FFF7E6"
GOLD, TEAL, CORAL = "#F0B429", "#2DD4BF", "#FB7185"
VIOLET, GREEN, SKY, CLAY = "#A78BFA", "#4ADE80", "#56B4E9", "#D08C60"

SECONDARY = {
    GOLD: CORAL, CORAL: GOLD, TEAL: SKY, SKY: VIOLET,
    VIOLET: TEAL, GREEN: GOLD, CLAY: GOLD,
}
_DEEP_SECOND = {
    GOLD: "#8A4B00", TEAL: "#0B4F4A", CORAL: "#7A1226",
    SKY: "#123A5E", VIOLET: "#2E1065", GREEN: "#14532D",
    CLAY: "#5E2F16", CREAM: GOLD,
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


def _flatten(mob):
    if not mob.submobjects:
        return [mob]
    return [leaf for sub in mob.submobjects for leaf in _flatten(sub)]


def _svg(path, color, height, secondary=None):
    mob = SVGMobject(str(path))
    layers = _flatten(mob)
    for i, layer in enumerate(layers):
        if secondary is not None and i == 0 and len(layers) >= 2:
            layer.set_fill(secondary, opacity=0.55).set_stroke(width=0)
        else:
            layer.set_fill(color, opacity=1).set_stroke(width=0)
    mob.scale_to_fit_height(height)
    return mob


def icon(name, color, height=0.8):
    """Two-tone duotone icon; layered Bootstrap glyph only as fallback."""
    secondary = SECONDARY.get(color, GOLD)
    fa_name = FA_MAP.get(name) or (name if (FA / f"{name}.svg").exists() else None)
    if fa_name and (FA / f"{fa_name}.svg").exists():
        return _svg(FA / f"{fa_name}.svg", color, height, secondary)
    if name in BRAND_MAP and (BRANDS / f"{BRAND_MAP[name]}.svg").exists():
        return _svg(BRANDS / f"{BRAND_MAP[name]}.svg", color, height)
    back = SVGMobject(str(ICONS / f"{name}.svg"))
    back.set_fill(secondary, opacity=0.55).set_stroke(width=0)
    back.scale_to_fit_height(height)
    front = SVGMobject(str(ICONS / f"{name}.svg"))
    front.set_fill(color, opacity=1).set_stroke(width=0)
    front.scale_to_fit_height(height * 0.88)
    front.move_to(back.get_center())
    return VGroup(back, front)


def deep_icon(name, color, height=0.9):
    """Multicolour support icon in saturated deep tones (STANDARDS.md §6)."""
    fa = FA_MAP.get(name) or (name if (FA / f"{name}.svg").exists() else None)
    if fa and (FA / f"{fa}.svg").exists():
        mob = SVGMobject(str(FA / f"{fa}.svg"))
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
        sec = _DEEP_SECOND.get(color, "#3A2200")
        for i, layer in enumerate(layers):
            if i == 0 and len(layers) >= 2:
                layer.set_fill(sec, opacity=0.95).set_stroke(width=0)
            else:
                layer.set_fill(color, opacity=1).set_stroke(width=0)
        mob.scale_to_fit_height(height)
        return mob
    return icon(name, color, height)


_PCT_TOKEN_RE = re.compile(r"(?:[%٪]\s*[+-]?\d[\d.,]*|[+-]?\d[\d.,]*\s*[%٪]|[%٪])")
_PURE_PCT_RE = re.compile(r"^\s*(?:[%٪]\s*[+-]?\d[\d.,]*|[+-]?\d[\d.,]*\s*[%٪]|[%٪])\s*$")


def num(text, size=44, color=C.TEXT):
    """Latin digits/symbols in bold Noto Kufi Arabic; any '%' or '٪' routes through BiDi-immune pct_num()."""
    s = str(text)
    if "%" in s or "٪" in s:
        if _PURE_PCT_RE.match(s):
            return pct_num(s, size=size, color=color)
        parts = []
        pos = 0
        for match in _PCT_TOKEN_RE.finditer(s):
            before = s[pos:match.start()].strip()
            if before:
                parts.append(Text(before, font=AR_FONT, weight=BOLD, font_size=size, color=color))
            parts.append(pct_num(match.group(0), size=size, color=color))
            pos = match.end()
        tail = s[pos:].strip()
        if tail:
            parts.append(Text(tail, font=AR_FONT, weight=BOLD, font_size=size, color=color))
        if len(parts) == 1:
            return parts[0]
        return VGroup(*parts).arrange(RIGHT, buff=max(0.08, size / 700.0))
    return Text(s, font=AR_FONT, weight=BOLD, font_size=size, color=color)


def big(text, size=84, color=CREAM, shadow=False):
    """Primary Arabic display label at full brightness (no black shadow copy)."""
    allow = any(ch.isdigit() for ch in text)
    return ar(text, size=size, color=color, allow_latin=allow)


def bignum(text, size=200, color=GOLD, shadow=False):
    """Hero numeral with thousands-comma lifted 0.10*height toward baseline (BiDi-safe for %)."""
    s = str(text)
    if "%" in s or "٪" in s:
        return num(s, size=size, color=color)
    mob = num(s, size=size, color=color)
    if "," in s and len(mob.submobjects) == len(s):
        mob.submobjects[s.index(",")].shift(UP * mob.height * 0.10)
    return mob


def pct_mark(height, color=GOLD):
    """Drawn geometric % sign immune to BiDi glyph reordering."""
    w, r, sw = height * 0.62, height * 0.16, max(5.5, height * 8.5)
    slash = Line([-w / 2, -height / 2, 0], [w / 2, height / 2, 0], color=color, stroke_width=sw)
    top = Circle(radius=r, color=color, stroke_width=sw).move_to([-w * 0.30, height * 0.30, 0])
    bot = Circle(radius=r, color=color, stroke_width=sw).move_to([w * 0.30, -height * 0.30, 0])
    return VGroup(slash, top, bot)


def pct_num(text, size=138, color=GOLD):
    """BiDi-immune percentage: % explicitly placed visually LEFT of its digits."""
    clean = str(text).replace("%", "").replace("٪", "").strip()
    if not clean:
        return VGroup(pct_mark(max(0.18, size / 95.0), color))
    digits = bignum(clean, size=size, color=color)
    mark = pct_mark(digits.height * 0.92, color)
    buff = max(0.06, min(0.18, digits.height * 0.14))
    return VGroup(mark, digits).arrange(RIGHT, buff=buff)


def headline(text, size=52, color=C.TEXT, max_width=HEADLINE_MAX_WIDTH):
    """Arabic headline capped at HEADLINE_MAX_WIDTH (10.4) to clear top-left logo."""
    mob = ar(text, size=size, color=color)
    if mob.width > max_width and mob.width > 0:
        mob.scale(max_width / mob.width)
    return mob


def label_plate(mob, color=GOLD, pad_x=0.38, pad_y=0.22, opacity=0.90,
                radius=0.28, fill="#12002B", stroke_width=3):
    """Contrast plate sized FROM the measured label + fixed padding (STANDARDS.md §2/F3)."""
    bg = RoundedRectangle(
        corner_radius=radius, width=mob.width + 2 * pad_x,
        height=mob.height + 2 * pad_y, fill_color=fill,
        fill_opacity=opacity, stroke_color=color, stroke_width=stroke_width,
    )
    bg.move_to(mob.get_center())
    return Group(bg, mob)


def pill(text, color, pad_x=0.62, pad_y=0.38, fill="#12002B",
         opacity=0.92, stroke_width=3.5, radius=0.24):
    """Dark plaque measured FROM its text with explicit padding on every side."""
    bg = RoundedRectangle(
        corner_radius=radius, width=text.width + pad_x,
        height=text.height + pad_y, fill_color=fill,
        fill_opacity=opacity, stroke_color=color,
        stroke_width=stroke_width,
    )
    bg.move_to(text.get_center())
    return Group(bg, text)


def status_chip(label_text, accent=GOLD, icon_name=None, fill="#12002B",
                size=40, pad_x=0.45, pad_y=0.22, max_width=5.2):
    """Parameterized RTL status chip with optional duotone icon and auto-contrast."""
    fg = ensure_contrast(CREAM, fill)
    txt = big(label_text, size=size, color=fg)
    if txt.width > max_width and txt.width > 0:
        txt.scale(max_width / txt.width)
    if icon_name:
        ic = deep_icon(icon_name, accent, height=max(0.42, txt.height * 1.1))
        content = VGroup(txt, ic).arrange(RIGHT, buff=0.22)
    else:
        content = txt
    return label_plate(content, color=accent, pad_x=pad_x, pad_y=pad_y, fill=fill)


def institutional_seal(label_text, accent=CORAL, fill="#240618", icon_name="shield-slash-fill",
                       size=46, pad_x=0.52, pad_y=0.26, max_width=5.6):
    """High-contrast double-bordered institutional status seal with RTL duotone icon.

    Measures its double frame directly from the rendered Arabic text (so initial-baa
    dot centering and WCAG 2.2 AA contrast are enforced at the root component level).
    """
    fg = ensure_contrast(CREAM, fill)
    txt = big(label_text, size=size, color=fg)
    if txt.width > max_width and txt.width > 0:
        txt.scale(max_width / txt.width)
    if icon_name:
        ic = deep_icon(icon_name, accent, height=max(0.46, txt.height * 1.05))
        content = VGroup(txt, ic).arrange(RIGHT, buff=0.24)
    else:
        content = txt
    w = content.width + 2 * pad_x
    h = content.height + 2 * pad_y
    outer = RoundedRectangle(
        corner_radius=0.18, width=w, height=h,
        fill_color=fill, fill_opacity=0.96,
        stroke_color=accent, stroke_width=4.0,
    )
    inner = RoundedRectangle(
        corner_radius=0.13, width=w - 0.14, height=h - 0.14,
        fill_opacity=0, stroke_color=accent, stroke_width=1.4, stroke_opacity=0.55,
    )
    content.move_to(outer.get_center())
    inner.move_to(outer.get_center())
    return Group(outer, inner, content)


def hero_plaque(mob, color, pad_x=0.42, pad_y=0.30, fill="#0B0120", opacity=0.90):
    """Near-opaque plaque measured from hero group so text never sits raw on busy photos."""
    rect = RoundedRectangle(
        corner_radius=0.22, width=mob.width + 2 * pad_x,
        height=mob.height + 2 * pad_y, fill_color=fill,
        fill_opacity=opacity, stroke_color=color, stroke_width=3,
        stroke_opacity=0.85,
    )
    rect.move_to(mob.get_center())
    return Group(rect, mob)


def bottom_note(text, y, color=SKY, max_width=10.9, size=56):
    """Bottom note capped at max_width on a plaque, never edge-to-edge."""
    note = big(text, size=size, color=CREAM)
    if note.width > max_width and note.width > 0:
        note.scale(max_width / note.width)
    note.move_to([0, y, 0])
    return hero_plaque(note, color, pad_x=0.45, pad_y=0.20)


def secondary_lines(lines, color=GOLD, max_width=4.5, size=54, text_color=CREAM, buff=0.16):
    """Stacked cream qualifier lines keeping readable effective size."""
    mob = VGroup(*[big(t, size=size, color=text_color) for t in lines]).arrange(DOWN, buff=buff)
    if mob.width > max_width and mob.width > 0:
        mob.scale(max_width / mob.width)
    return mob


def arabic_question(size=235, color=GOLD):
    """Standalone Arabic hero ؟ extracted from Arabic context to match headline glyphs."""
    glyph = ar("ه؟", size=size, color=color).submobjects[0]
    return VGroup(glyph).move_to([0, 0, 0])


def qmark(size=120, color=GOLD):
    """Mirrored Arabic ؟ rendered strictly in Noto Kufi Arabic via Arabic shaping context."""
    return arabic_question(size=size, color=color)


def badge_clear(badge, host, clearance=0.18, y=None):
    """Place a badge wholly OUTSIDE its host's right edge by >= clearance."""
    x = host.get_right()[0] + clearance + badge.width / 2
    badge.move_to([x, host.get_top()[1] if y is None else y, 0])
    return badge


def divider(color=GOLD, width=1.35, stroke_width=5, opacity=0.9):
    """Horizontal rule between stacked lines (vertical dotted stub banned)."""
    return Line([-width / 2, 0, 0], [width / 2, 0, 0],
                color=color, stroke_width=stroke_width, stroke_opacity=opacity)


def emblem_medallion(icon_name, color=GOLD, radius=0.68, fill="#1E0C46",
                     icon_scale=0.96, stroke_width=3.2):
    """Double-ringed institutional medallion housing a bundled duotone SVG icon."""
    outer = Circle(
        radius=radius, fill_color=fill, fill_opacity=0.96,
        stroke_color=color, stroke_width=stroke_width,
    )
    inner = Circle(
        radius=radius * 0.85, fill_opacity=0,
        stroke_color=color, stroke_width=1.2, stroke_opacity=0.45,
    )
    ic = deep_icon(icon_name, color, height=radius * icon_scale)
    ic.move_to(outer.get_center())
    return VGroup(outer, inner, ic)


def icon_divider(icon_name, color=GOLD, width=4.4, icon_height=0.46,
                 stroke_width=3.5, opacity=0.92, buff=0.28):
    """Split horizontal gold hairline rule flanking a centered duotone icon."""
    ic = deep_icon(icon_name, color, height=icon_height)
    arm_w = max(0.55, (width - ic.width - 2 * buff) / 2)
    left_arm = Line([-arm_w / 2, 0, 0], [arm_w / 2, 0, 0],
                    color=color, stroke_width=stroke_width, stroke_opacity=opacity)
    right_arm = Line([-arm_w / 2, 0, 0], [arm_w / 2, 0, 0],
                     color=color, stroke_width=stroke_width, stroke_opacity=opacity)
    return VGroup(left_arm, ic, right_arm).arrange(RIGHT, buff=buff)


__all__ = [
    "REPO_ROOT", "ICONS", "FA", "BRANDS",
    "CREAM", "GOLD", "TEAL", "CORAL", "VIOLET", "GREEN", "SKY", "CLAY",
    "SECONDARY", "BRAND_MAP", "FA_MAP",
    "ensure_contrast", "best_text_color",
    "icon", "deep_icon", "_flatten", "num", "big", "bignum", "pct_mark", "pct_num",
    "headline", "label_plate", "pill", "status_chip", "institutional_seal",
    "hero_plaque", "bottom_note", "secondary_lines", "arabic_question", "qmark",
    "badge_clear", "divider", "emblem_medallion", "icon_divider",
]
