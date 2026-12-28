"""Parameterized badges, pills, plaques, duotone icons, and Arabic typography helpers.

All visual badges and plaques automatically enforce WCAG 2.2 AA contrast via
theme.ensure_contrast / theme.best_text_color and measure their backing box
from the rendered Arabic label so text never clips or touches borders.
"""
import re
from pathlib import Path

from manim import (DOWN, LEFT, ORIGIN, RIGHT, UP, Circle, Group, Line,
                   RoundedRectangle, VGroup)

from components.arabic import (ar, ar_numeric_markup,
                               normalize_numerals,
                               split_arabic_lines as _split_arabic_lines)
from components.icons import (ICONS_ROOT, _harmonious_secondary_color,
                              flatten_icon_layers as _flatten,
                              load_icon, paired_icon_height, resolve_icon_path)
from components.layout import LayoutOverflowError, fit as _fit_mob
from components.tokens import (C, HEADLINE_MAX_WIDTH, MIN_FONT_SIZE, OPACITY,
                               alpha_composite_hex,
                               enforce_typography_hierarchy,
                               ensure_contrast,
                               resolve_card_opacity,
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


def icon(name, color, height=0.8, bg=None, *, max_width=None, paired_text=None, circle=False):
    """Clean, adapted theme-matched icon from bundled `assets/icons/` (uncircled by default)."""
    eff_bg = C.BG if bg is None else bg
    eff_h = paired_icon_height(paired_text) if paired_text is not None else float(height)
    if circle:
        return icon_badge(name, color, glyph_height=eff_h, shape="circle", circle=True, bg=eff_bg)
    safe_color = _ui_color(color, eff_bg)
    svg_path, is_fa = _resolve_badge_icon_path(name, prefer_fa=True)
    secondary = _harmonious_secondary_color(safe_color, eff_bg) if is_fa else None
    sec_op = _dark_ui_opacity(secondary, 0.72, bg=bg) if secondary is not None else 1.0
    return load_icon(
        svg_path,
        color=safe_color,
        secondary_color=secondary,
        height=eff_h,
        max_width=max_width,
        icons_root=ICONS_ROOT,
        secondary_opacity=sec_op,
        bg=eff_bg,
        enforce_wcag=True,
    )


_ICON_SECONDARY_FALLBACKS = (C.CLAY, C.SLATE_LIGHT, C.BORDER, C.GOLD, C.CREAM)


def deep_icon(name, color, height=0.9, bg=None, *, max_width=None, paired_text=None, circle=False):
    """Adapted institutional icon with cohesive same-hue tonal depth (uncircled by default)."""
    eff_bg = C.BG if bg is None else bg
    eff_h = paired_icon_height(paired_text) if paired_text is not None else float(height)
    if circle:
        return icon_badge(name, color, glyph_height=eff_h, shape="circle", circle=True, bg=eff_bg)
    safe_color = _ui_color(color, eff_bg)
    svg_path, is_fa = _resolve_badge_icon_path(name, prefer_fa=True)
    if is_fa:
        sec = _harmonious_secondary_color(safe_color, eff_bg)
        sec_op = _dark_ui_opacity(sec, 0.78, bg=bg)
        return load_icon(
            svg_path,
            color=safe_color,
            secondary_color=sec,
            height=eff_h,
            max_width=max_width,
            icons_root=ICONS_ROOT,
            secondary_opacity=sec_op,
            bg=eff_bg,
            enforce_wcag=True,
            secondary_fallbacks=_ICON_SECONDARY_FALLBACKS,
        )
    return load_icon(
        svg_path,
        color=safe_color,
        height=eff_h,
        max_width=max_width,
        icons_root=ICONS_ROOT,
        bg=eff_bg,
        enforce_wcag=True,
    )


def safe_deep_icon(name, color, bg, height=0.8, *, max_width=None, paired_text=None, circle=False):
    """Build an adapted icon whose every visible layer meets WCAG SC 1.4.11 (>= 3.0:1) on bg (uncircled by default)."""
    safe_primary = _ui_color(color, bg)
    return deep_icon(name, safe_primary, height=height, bg=bg, max_width=max_width, paired_text=paired_text, circle=circle)


_CIRCLE_INNER_RATIO_CAP = 0.64  # Inscribed square diagonal 0.64 * sqrt(2) = 0.905 < 1.0 (zero circle clipping)


def icon_badge(
    name,
    accent=GOLD,
    *,
    size=0.76,
    paired_text=None,
    glyph_height=None,
    min_size=0.42,
    max_size=None,
    icon_ratio=0.74,
    shape="rounded",
    circle=False,
    fill=C.SURFACE_BADGE,
    opacity=0.94,
    bg=C.BG,
    stroke_width=2.0,
):
    """Styled dark-glass icon container housing a prominent, theme-matched adapted SVG glyph.

    Never wraps icons in a circle/ring unless explicitly requested via `circle=True` or `shape="circle"`.
    When `paired_text` is provided, the **inner SVG glyph itself** scales to
    `paired_icon_height(paired_text)` (`4/3 ~= 1.33x` paired text line height) and the outer
    container wraps it with safe padding. Pass `shape="none"` for a direct unboxed glyph.
    """
    eff_bg = C.BG if bg is None else bg
    shape_norm = str(shape).strip().lower() if shape is not None else "none"
    is_circle = bool(circle) or shape_norm == "circle"

    if not is_circle and shape_norm == "none":
        if glyph_height is not None:
            inner_dim = max(0.32, float(glyph_height))
        elif paired_text is not None:
            inner_dim = paired_icon_height(paired_text, min_height=min_size, max_height=max_size)
        else:
            inner_dim = max(0.32, float(size))
        ic = safe_deep_icon(name, accent, eff_bg, height=inner_dim, max_width=inner_dim)
        ic.container = None
        ic.icon_mob = ic
        ic._is_styled_icon = True
        return ic

    eff_surface = alpha_composite_hex(fill, eff_bg, opacity)
    safe_accent = _ui_color(accent, eff_surface)
    border_op = _safe_ui_opacity(safe_accent, eff_surface, 0.85)
    base_ratio = max(0.55, min(0.75, float(icon_ratio)))
    eff_ratio = min(base_ratio, _CIRCLE_INNER_RATIO_CAP) if is_circle else base_ratio

    if glyph_height is not None:
        inner_dim = max(0.32, float(glyph_height))
        dim = max(0.42, inner_dim / eff_ratio)
    elif paired_text is not None:
        inner_dim = paired_icon_height(paired_text, min_height=min_size, max_height=max_size)
        dim = max(0.42, inner_dim / eff_ratio)
    else:
        dim = max(0.42, float(size))
        inner_dim = dim * eff_ratio

    if is_circle:
        box = Circle(
            radius=dim / 2.0,
            fill_color=fill,
            fill_opacity=opacity,
            stroke_color=safe_accent,
            stroke_width=stroke_width,
            stroke_opacity=border_op,
        )
    else:
        box = RoundedRectangle(
            corner_radius=dim * 0.22,
            width=dim,
            height=dim,
            fill_color=fill,
            fill_opacity=opacity,
            stroke_color=safe_accent,
            stroke_width=stroke_width,
            stroke_opacity=border_op,
        )
    ic = safe_deep_icon(name, safe_accent, eff_surface, height=inner_dim, max_width=inner_dim)
    ic.move_to(box.get_center())
    badge = Group(box, ic)
    badge.container = box
    badge.icon_mob = ic
    badge._is_styled_icon = True
    return badge


_PCT_TOKEN_RE = re.compile(r"(?:[%٪]\s*[+-]?\d[\d.,]*|[+-]?\d[\d.,]*\s*[%٪]|[%٪])")
_PURE_PCT_RE = re.compile(r"^\s*(?:[%٪]\s*[+-]?\d[\d.,]*|[+-]?\d[\d.,]*\s*[%٪]|[%٪])\s*$")


def _num_markup(text, size, color):
    """Render a numeric/symbol fragment via canonical components.arabic.ar_numeric_markup()."""
    return ar_numeric_markup(text, size=size, color=color)


def num(text, size=44, color=C.TEXT, bg=C.BG):
    """Latin digits/symbols in bold Noto Kufi Arabic via components.arabic; any '%' or '٪' routes through BiDi-immune pct_num()."""
    safe_color = _text_color(color, bg) if bg is not None else color
    s = normalize_numerals(str(text))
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
    s = normalize_numerals(str(text))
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


def _render_metric_value(value, size, color, *, is_percent=False, bg=C.BG):
    """Render a KPI/stat numeric or Arabic value with BiDi-immune percentage & Arabic shaping support."""
    val_str = str(value).strip()
    use_pct = is_percent or ("%" in val_str) or ("٪" in val_str)
    has_arabic = any("\u0600" <= ch <= "\u06ff" for ch in val_str)
    safe_pt = max(MIN_FONT_SIZE, int(size))
    if use_pct:
        return pct_num(val_str, size=safe_pt, color=color, bg=bg)
    if has_arabic:
        return big(val_str, size=safe_pt, color=color, bg=bg)
    return bignum(val_str, size=safe_pt, color=color, bg=bg)


def atomic_icon_text_row(
    icon_mob,
    text_mob,
    *,
    buff: float = 0.22,
    align_target=None,
    aligned_edge=ORIGIN,
):
    """Place paired RTL text strictly to the LEFT of its icon on ONE atomic horizontal row.

    Aligns `icon_mob` on the exact horizontal centerline (`aligned_edge=ORIGIN`) of
    `align_target` (or `text_mob` / its first line) so the icon and paired text never
    wrap under each other or drift off-center.
    """
    text_mob.next_to(icon_mob, LEFT, buff=float(buff))
    target = align_target
    if target is None:
        if getattr(text_mob, "_is_ar_multiline", False) and getattr(text_mob, "submobjects", None):
            target = text_mob.submobjects[0]
        else:
            target = text_mob
    if aligned_edge is UP or (hasattr(aligned_edge, "__len__") and float(aligned_edge[1]) > 0.5):
        icon_mob.align_to(target, UP)
    elif aligned_edge is DOWN or (hasattr(aligned_edge, "__len__") and float(aligned_edge[1]) < -0.5):
        icon_mob.align_to(target, DOWN)
    else:
        icon_mob.set_y(float(target.get_center()[1]))
    row = Group(text_mob, icon_mob)
    row.icon_mob = icon_mob
    row.text_mob = text_mob
    return row


def icon_text_row(
    icon_name: str,
    text_mob,
    color: str = GOLD,
    *,
    buff: float = 0.22,
    bg: str = C.BG,
    circle: bool = False,
    with_badge: bool = False,
    min_height: float = 0.42,
    max_height: float | None = None,
    aligned_edge=ORIGIN,
):
    """Pair an uncircled 1.33x `paired_icon_height` icon with `text_mob` on the exact horizontal centerline."""
    eff_bg = C.BG if bg is None else bg
    glyph_h = paired_icon_height(text_mob, min_height=min_height, max_height=max_height)
    if circle or with_badge:
        ic = icon_badge(
            icon_name,
            color,
            glyph_height=glyph_h,
            shape="circle" if circle else "rounded",
            circle=circle,
            bg=eff_bg,
        )
    else:
        ic = safe_deep_icon(icon_name, color, eff_bg, height=glyph_h, max_width=glyph_h)
    return atomic_icon_text_row(ic, text_mob, buff=buff, aligned_edge=aligned_edge)


def _resolve_distinct_unit_color(val_hex: str, unit_color, bg: str) -> str:
    """Resolve a crisp high-contrast unit colour guaranteed distinct from `val_hex` (never monochrome)."""
    if unit_color is not None:
        cand = ensure_contrast(unit_color, bg)
        if cand.upper() != val_hex.upper():
            return cand
    for fallback in (C.CREAM, C.TEXT_SOFT, C.SKY_LIGHT, C.GOLD_LIGHT, C.TEAL_LIGHT, C.TEXT):
        cand = ensure_contrast(fallback, bg)
        if cand.upper() != val_hex.upper():
            return cand
    return ensure_contrast(C.CREAM, bg)


def build_inline_metric_unit(
    value,
    unit=None,
    *,
    is_percent=False,
    value_size=76,
    unit_size=None,
    value_color=GOLD,
    unit_color=None,
    max_width=None,
    buff=0.22,
    bg=C.BG,
    strict=True,
):
    """Build a strictly single-line dual-color RTL metric + unit lockup (`value` on RIGHT, `unit` on LEFT).

    Guarantees:
    - Numeric `value` and Arabic `unit` stay on ONE single horizontal RTL baseline (collapsing
      any embedded newlines).
    - Distinct high-contrast colors for value vs. unit (never monochrome; both overridable).
    - Raises `LayoutOverflowError` when `strict=True` and the inline pair cannot fit `max_width`
      without dropping below `MIN_FONT_SIZE` (38pt).
    """
    eff_bg = C.BG if bg is None else bg
    clean_val = " ".join(str(value).split())
    clean_unit = " ".join(str(unit).split()) if unit is not None else ""
    val_pt = max(MIN_FONT_SIZE, int(value_size))
    safe_val_color = ensure_contrast(value_color or GOLD, eff_bg, large=True)
    safe_unit_color = _resolve_distinct_unit_color(safe_val_color, unit_color, eff_bg)

    u_pt = None
    if clean_unit:
        raw_u_pt = int(unit_size) if unit_size is not None else int(round(max(MIN_FONT_SIZE, val_pt * 0.68)))
        val_pt, u_pt = enforce_typography_hierarchy(val_pt, raw_u_pt, min_step=6)

    val_mob = _render_metric_value(clean_val, val_pt, safe_val_color, is_percent=is_percent, bg=eff_bg)
    unit_mob = None
    if clean_unit:
        unit_mob = big(clean_unit, size=u_pt, color=safe_unit_color, bg=eff_bg)
        metric_line = VGroup(unit_mob, val_mob).arrange(RIGHT, buff=buff)
        unit_mob.set_y(float(val_mob.get_center()[1]))
    else:
        metric_line = val_mob

    if max_width is not None and float(max_width) > 0:
        cap_w = float(max_width)
        if unit_mob is not None and float(metric_line.width) > cap_w + 1e-4:
            # Scale the larger numeric value down while preserving value > unit typography
            avail_val_w = cap_w - float(unit_mob.width) - float(buff)
            if avail_val_w > 0.4 and float(val_mob.width) > avail_val_w:
                _fit_mob(val_mob, max_width=avail_val_w, min_font_size=max(MIN_FONT_SIZE, u_pt + 4))
                metric_line = VGroup(unit_mob, val_mob).arrange(RIGHT, buff=buff)
                unit_mob.set_y(float(val_mob.get_center()[1]))
        if float(metric_line.width) > cap_w + 1e-4:
            _fit_mob(metric_line, max_width=cap_w, min_font_size=MIN_FONT_SIZE)
            if unit_mob is not None:
                unit_mob.set_y(float(val_mob.get_center()[1]))
        if strict and (
            getattr(metric_line, "_fit_clamped", False)
            or float(metric_line.width) > cap_w + 1e-3
        ):
            raise LayoutOverflowError(
                f"Single-line metric ({clean_val!r}, unit={unit!r}) width={metric_line.width:.2f} "
                f"exceeds max_width={cap_w:.2f} at MIN_FONT_SIZE={MIN_FONT_SIZE}pt."
            )
    metric_line.value_color = safe_val_color
    metric_line.unit_color = safe_unit_color if unit_mob is not None else None
    return metric_line, val_mob, unit_mob


def fit_arabic_text(
    text,
    max_width,
    size=MIN_FONT_SIZE,
    color=CREAM,
    bg=None,
    buff=0.14,
    max_lines=3,
    min_font_size=MIN_FONT_SIZE,
    aligned_edge=RIGHT,
    strict_single_line=False,
):
    """Render Arabic text fitting `max_width` without ever crushing below `min_font_size` (38pt).

    Scales down proportionally only within `[min_font_size, size]`. When `max_lines == 1` and
    `strict_single_line=True`, raises `LayoutOverflowError` instead of silently clipping or
    wrapping if the single line cannot fit at `min_font_size`.
    """
    raw = str(text).strip()
    if strict_single_line and int(max_lines) == 1 and "\n" in raw:
        raise LayoutOverflowError(f"Single-line text cannot contain newlines: {raw!r}")
    safe_size = max(int(min_font_size), int(size))
    mob = big(raw, size=safe_size, color=color, bg=bg)
    if max_width is None or max_width <= 0 or mob.width <= max_width:
        return mob
    min_scale = float(min_font_size) / float(safe_size)
    if mob.width * min_scale <= max_width:
        return _fit_mob(mob, max_width=max_width, min_font_size=min_font_size)
    words = [w for w in raw.split() if w]
    if len(words) >= 2 and max_lines >= 2:
        # Preserve typography hierarchy when wrapping (never slam 56pt headlines down to 40pt)
        line_pt = max(int(min_font_size), safe_size)
        best_grp = None
        for n_lines in range(2, min(max_lines, len(words)) + 1):
            lines = _split_arabic_lines(raw, n_lines)
            grp = VGroup(*[big(ln, size=line_pt, color=color, bg=bg) for ln in lines]).arrange(
                DOWN, buff=buff, aligned_edge=aligned_edge
            )
            grp._base_font_size = line_pt
            grp._effective_font_size = line_pt
            grp._orig_height = float(grp.height)
            grp._orig_width = float(grp.width)
            grp._is_multiline_text = True
            _fit_mob(grp, max_width=max_width, min_font_size=min_font_size)
            grp._line_height = max(float(sub.height) for sub in grp.submobjects) if grp.submobjects else float(grp.height)
            best_grp = grp
            if grp.width <= max_width + 1e-6:
                return grp
        if best_grp is not None:
            return best_grp
    fitted = _fit_mob(mob, max_width=max_width, min_font_size=min_font_size)
    if strict_single_line and int(max_lines) == 1 and (
        getattr(fitted, "_fit_clamped", False)
        or float(fitted.width) > float(max_width) + 1e-3
    ):
        raise LayoutOverflowError(
            f"Single-line text {raw!r} (width={fitted.width:.2f}) exceeds max_width={float(max_width):.2f} "
            f"at MIN_FONT_SIZE={int(min_font_size)}pt."
        )
    return fitted


def headline(text, size=52, color=C.TEXT, max_width=HEADLINE_MAX_WIDTH, aligned_edge=RIGHT):
    """Single-line Arabic headline capped at HEADLINE_MAX_WIDTH (10.4) to clear top-left logo."""
    safe_color = _text_color(color, C.BG)
    return fit_arabic_text(
        text,
        max_width=max_width,
        size=size,
        color=safe_color,
        bg=C.BG,
        max_lines=1,
        aligned_edge=aligned_edge,
        strict_single_line=True,
    )


def label_plate(mob, color=GOLD, pad_x=0.38, pad_y=0.22, opacity=None,
                radius=0.28, fill=C.BG, stroke_width=3):
    """Contrast plate sized FROM the measured label + fixed padding."""
    eff_op = resolve_card_opacity(opacity, default=OPACITY.plate)
    eff_bg = alpha_composite_hex(fill, C.BG, eff_op)
    safe_border = _ui_color(color, eff_bg)
    bg = RoundedRectangle(
        corner_radius=radius, width=mob.width + 2 * pad_x,
        height=mob.height + 2 * pad_y, fill_color=fill,
        fill_opacity=eff_op, stroke_color=safe_border, stroke_width=stroke_width,
    )
    bg.move_to(mob.get_center())
    return Group(bg, mob)


def pill(text, color, pad_x=0.62, pad_y=0.38, fill=C.BG,
         opacity=None, stroke_width=3.5, radius=0.24):
    """Dark plaque measured FROM its text with explicit padding on every side."""
    eff_op = resolve_card_opacity(opacity, default=OPACITY.pill)
    eff_bg = alpha_composite_hex(fill, C.BG, eff_op)
    safe_border = _ui_color(color, eff_bg)
    bg = RoundedRectangle(
        corner_radius=radius, width=text.width + pad_x,
        height=text.height + pad_y, fill_color=fill,
        fill_opacity=eff_op, stroke_color=safe_border,
        stroke_width=stroke_width,
    )
    bg.move_to(text.get_center())
    return Group(bg, text)


def status_chip(label_text, accent=GOLD, icon_name=None, fill=C.BG,
                size=40, pad_x=0.45, pad_y=0.24, max_width=5.2):
    """Single-line RTL status chip with atomic 1.33x icon badge and WCAG 2.2 AA contrast."""
    fg = _text_color(CREAM, fill)
    safe_accent = _ui_color(accent, fill)
    txt = fit_arabic_text(
        label_text,
        max_width=max_width,
        size=size,
        color=fg,
        bg=fill,
        max_lines=1,
        strict_single_line=True,
    )
    ic = None
    if icon_name:
        glyph_h = paired_icon_height(txt, min_height=0.44, max_height=0.84)
        ic = icon_badge(
            icon_name,
            safe_accent,
            glyph_height=glyph_h,
            shape="rounded",
            fill=C.SURFACE_DEEP,
            bg=fill,
            stroke_width=1.8,
        )
        content = atomic_icon_text_row(ic, txt, buff=0.22)
    else:
        content = txt
    chip = label_plate(content, color=safe_accent, pad_x=pad_x, pad_y=pad_y, fill=fill)
    chip.text_mob = txt
    chip.icon_mob = ic
    return chip


def institutional_seal(label_text, accent=CORAL, fill=C.CRIMSON_DARK, icon_name="shield-slash-fill",
                       size=46, pad_x=0.52, pad_y=0.28, max_width=5.6, *, circle=False):
    """Single-line high-contrast double-bordered institutional status seal with atomic 1.33x RTL icon badge."""
    fg = _text_color(CREAM, fill)
    safe_accent = _ui_color(accent, fill)
    txt = fit_arabic_text(
        label_text,
        max_width=max_width,
        size=size,
        color=fg,
        bg=fill,
        max_lines=1,
        strict_single_line=True,
    )
    ic = None
    if icon_name:
        glyph_h = paired_icon_height(txt, min_height=0.48, max_height=0.90)
        ic = icon_badge(
            icon_name,
            safe_accent,
            glyph_height=glyph_h,
            shape="circle" if circle else "rounded",
            circle=circle,
            fill=C.SURFACE_DEEP,
            bg=fill,
            stroke_width=1.8,
        )
        content = atomic_icon_text_row(ic, txt, buff=0.24, aligned_edge=ORIGIN)
    else:
        content = txt
    w = content.width + 2 * pad_x
    h = content.height + 2 * pad_y
    outer = RoundedRectangle(
        corner_radius=0.18, width=w, height=h,
        fill_color=fill, fill_opacity=OPACITY.max_card,
        stroke_color=safe_accent, stroke_width=4.0,
    )
    inner_op = _safe_ui_opacity(safe_accent, fill, 0.55)
    inner = RoundedRectangle(
        corner_radius=0.13, width=w - 0.14, height=h - 0.14,
        fill_opacity=0, stroke_color=safe_accent, stroke_width=1.4, stroke_opacity=inner_op,
    )
    content.move_to(outer.get_center())
    inner.move_to(outer.get_center())
    seal = Group(outer, inner, content)
    seal.text_mob = txt
    seal.icon_mob = ic
    return seal


def _hero_plaque(mob, color, pad_x=0.42, pad_y=0.30, fill=C.SHADOW, opacity=None):
    """Near-opaque plaque measured from hero group so text never sits raw on busy photos."""
    eff_op = resolve_card_opacity(opacity, default=OPACITY.plate)
    eff_bg = alpha_composite_hex(fill, C.BG, eff_op)
    safe_border = _ui_color(color, eff_bg)
    stroke_op = max(
        _safe_ui_opacity(safe_border, eff_bg, 0.85),
        _safe_ui_opacity(safe_border, C.BG, 0.85),
    )
    rect = RoundedRectangle(
        corner_radius=0.22, width=mob.width + 2 * pad_x,
        height=mob.height + 2 * pad_y, fill_color=fill,
        fill_opacity=eff_op, stroke_color=safe_border, stroke_width=3,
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
    return _hero_plaque(note, safe_border, pad_x=0.45, pad_y=0.20)


def icon_label_block(
    title,
    subtitle=None,
    *,
    icon_name="check-circle-fill",
    accent=GOLD,
    title_size=44,
    sub_size=38,
    max_width=6.4,
    icon_height=None,
    buff=0.28,
    bg=C.BG,
    with_badge=True,
    circle=False,
):
    """Single-line RTL icon + label block: 1.33x uncircled icon on RIGHT, single-line title & optional subtitle LEFT."""
    eff_bg = C.BG if bg is None else bg
    safe_accent = _ui_color(accent, eff_bg)
    fg_title = _text_color(CREAM, eff_bg)
    fg_sub = _text_color(C.TEXT_SOFT, eff_bg)
    eff_title_pt, eff_sub_pt = enforce_typography_hierarchy(title_size, sub_size, min_step=6)

    est_reserve = float(icon_height) * 1.35 if icon_height is not None else 0.84
    text_max_w = max(2.0, float(max_width) - est_reserve - float(buff))
    t_mob = fit_arabic_text(
        str(title),
        max_width=text_max_w,
        size=eff_title_pt,
        color=fg_title,
        bg=eff_bg,
        max_lines=1,
        aligned_edge=RIGHT,
        strict_single_line=True,
    )
    glyph_h = paired_icon_height(
        t_mob,
        min_height=0.46,
        max_height=min(0.92, float(max_width) * 0.22),
    )
    badge_shape = "circle" if circle else "rounded"
    if with_badge:
        icon_mob = icon_badge(
            icon_name,
            safe_accent,
            glyph_height=glyph_h,
            shape=badge_shape,
            circle=circle,
            fill=C.SURFACE_CARD,
            opacity=0.92,
            bg=eff_bg,
            stroke_width=2.2,
        )
    else:
        icon_mob = safe_deep_icon(icon_name, safe_accent, eff_bg, height=glyph_h, max_width=glyph_h * 1.15)
    final_text_max_w = max(2.0, float(max_width) - float(icon_mob.width) - float(buff))
    if float(t_mob.width) > final_text_max_w + 1e-4:
        t_mob = fit_arabic_text(
            str(title),
            max_width=final_text_max_w,
            size=eff_title_pt,
            color=fg_title,
            bg=eff_bg,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        glyph_h = paired_icon_height(
            t_mob,
            min_height=0.46,
            max_height=min(0.92, float(max_width) * 0.22),
        )
        if with_badge:
            icon_mob = icon_badge(
                icon_name,
                safe_accent,
                glyph_height=glyph_h,
                shape=badge_shape,
                circle=circle,
                fill=C.SURFACE_CARD,
                opacity=0.92,
                bg=eff_bg,
                stroke_width=2.2,
            )
        else:
            icon_mob = safe_deep_icon(icon_name, safe_accent, eff_bg, height=glyph_h, max_width=glyph_h * 1.15)

    s_mob = None
    if subtitle:
        s_mob = fit_arabic_text(
            str(subtitle),
            max_width=final_text_max_w,
            size=eff_sub_pt,
            color=fg_sub,
            bg=eff_bg,
            max_lines=3,
            aligned_edge=RIGHT,
        )
        text_grp = VGroup(t_mob, s_mob).arrange(DOWN, buff=0.14, aligned_edge=RIGHT)
    else:
        text_grp = t_mob

    block = atomic_icon_text_row(icon_mob, text_grp, buff=buff, align_target=t_mob, aligned_edge=ORIGIN)
    block.title_mob = t_mob
    block.subtitle_mob = s_mob
    return block


def icon_label_list(
    items,
    *,
    accent=GOLD,
    title_size=44,
    sub_size=38,
    max_width=8.6,
    icon_height=None,
    buff=0.26,
    item_buff=0.30,
    bg=C.BG,
    with_badge=True,
    circle=False,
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
                circle=circle,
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
    sublabel=None,
    is_percent=False,
    accent=GOLD,
    value_color=None,
    unit_color=None,
    icon_name=None,
    value_size=76,
    label_size=38,
    width=4.4,
    fill=C.SURFACE_CARD,
    opacity=None,
    radius=0.20,
    icon_size=None,
):
    """High-contrast translucent KPI stat badge with right accent bar, dual-color single-line
    RTL value+unit baseline, atomic icon+metric row, concise label below, and optional sublabel."""
    eff_op = resolve_card_opacity(opacity, default=OPACITY.kpi)
    eff_bg = alpha_composite_hex(fill, C.BG, eff_op)
    safe_accent = _ui_color(accent, eff_bg)
    icon_reserve = (float(icon_size) + 0.24) if (icon_name and icon_size) else (0.86 if icon_name else 0.0)
    max_inner = max(2.2, float(width) - 0.72 - icon_reserve)

    val_fg = ensure_contrast(value_color if value_color is not None else accent, eff_bg, large=True)
    unit_fg = _resolve_distinct_unit_color(val_fg, unit_color, eff_bg)
    has_sublabel = sublabel is not None and bool(str(sublabel).strip())
    sub_pt = MIN_FONT_SIZE
    lbl_pt = max(MIN_FONT_SIZE, int(label_size))
    if has_sublabel:
        lbl_pt, sub_pt = enforce_typography_hierarchy(lbl_pt, sub_pt, min_step=4)
    val_pt, lbl_pt = enforce_typography_hierarchy(value_size, lbl_pt, min_step=12)

    metric_line, val_mob, unit_mob = build_inline_metric_unit(
        value,
        unit=unit,
        is_percent=is_percent,
        value_size=val_pt,
        unit_size=max(MIN_FONT_SIZE, int(round(min(val_pt - 8, lbl_pt * 1.05)))),
        value_color=val_fg,
        unit_color=unit_fg,
        max_width=max_inner,
        buff=0.14,
        bg=eff_bg,
        strict=True,
    )

    lbl_mob = fit_arabic_text(
        str(label),
        max_width=max_inner,
        size=lbl_pt,
        color=ensure_contrast(CREAM, eff_bg),
        bg=eff_bg,
        max_lines=1,
        aligned_edge=RIGHT,
        strict_single_line=True,
    )

    text_rows = [metric_line, lbl_mob]
    sub_mob = None
    if has_sublabel:
        sub_mob = fit_arabic_text(
            str(sublabel).strip(),
            max_width=max_inner,
            size=sub_pt,
            color=ensure_contrast(C.TEXT_SOFT, eff_bg),
            bg=eff_bg,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        text_rows.append(sub_mob)

    stack = VGroup(*text_rows).arrange(DOWN, buff=0.14, aligned_edge=RIGHT)

    ic = None
    if icon_name:
        if icon_size is not None:
            ic = icon_badge(icon_name, safe_accent, size=float(icon_size), shape="rounded", bg=eff_bg)
        else:
            glyph_h = paired_icon_height(
                metric_line,
                min_height=0.50,
                max_height=min(1.08, max(0.72, float(width) * 0.22)),
            )
            ic = icon_badge(icon_name, safe_accent, glyph_height=glyph_h, shape="rounded", bg=eff_bg)
        inner = atomic_icon_text_row(ic, stack, buff=0.26, align_target=metric_line)
    else:
        inner = stack

    w = max(float(width), inner.width + 0.92)
    h = max(1.85, inner.height + 0.60)
    border_op = _safe_ui_opacity(C.BORDER, eff_bg, 0.55)
    shell = RoundedRectangle(
        corner_radius=radius,
        width=w,
        height=h,
        fill_color=fill,
        fill_opacity=eff_op,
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
    badge.icon_mob = ic
    badge.metric_line = metric_line
    badge.value_mob = val_mob
    badge.unit_mob = unit_mob
    badge.label_mob = lbl_mob
    badge.sublabel_mob = sub_mob
    badge.value_color = metric_line.value_color
    badge.unit_color = metric_line.unit_color
    badge.fill_opacity = eff_op
    badge._kpi_spec = {
        "kind": "kpi",
        "width": w,
        "height": h,
        "radius": radius,
        "fill": fill,
        "opacity": eff_op,
        "accent": safe_accent,
        "stroke_color": C.BORDER,
        "stroke_width": 1.6,
        "stroke_opacity": border_op,
    }
    return badge


def qmark(size=120, color=GOLD, bg=C.BG):
    """Mirrored Arabic ؟ rendered strictly in Noto Kufi Arabic via Arabic shaping context."""
    safe_color = _text_color(color, bg) if bg is not None else color
    glyph = ar("ه؟", size=size, color=safe_color).submobjects[0]
    return VGroup(glyph).move_to([0, 0, 0])


def divider(color=GOLD, width=1.35, stroke_width=5, opacity=0.9, bg=None):
    """Horizontal rule between stacked lines (vertical dotted stub banned)."""
    eff_bg = C.BG if bg is None else bg
    safe_color = _ui_color(color, eff_bg)
    safe_op = _dark_ui_opacity(safe_color, opacity, bg=bg)
    return Line([-width / 2, 0, 0], [width / 2, 0, 0],
                color=safe_color, stroke_width=stroke_width, stroke_opacity=safe_op)


__all__ = [
    "REPO_ROOT", "ICONS", "FA", "BRANDS",
    "CREAM", "GOLD", "TEAL", "CORAL", "VIOLET", "GREEN", "SKY", "CLAY",
    "SECONDARY", "BRAND_MAP", "FA_MAP",
    "ensure_contrast",
    "icon", "deep_icon", "safe_deep_icon", "icon_badge", "_flatten", "num", "big", "bignum", "pct_mark", "pct_num",
    "atomic_icon_text_row", "icon_text_row", "build_inline_metric_unit",
    "fit_arabic_text",
    "headline", "label_plate", "pill", "status_chip", "institutional_seal",
    "bottom_note", "icon_label_block", "icon_label_list", "kpi_badge",
    "qmark", "divider",
]
