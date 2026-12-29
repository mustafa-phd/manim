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
from components.layout import LayoutOverflowError, centered_stack, fit as _fit_mob
from components.tokens import (C, MIN_FONT_SIZE, OPACITY,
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


_PCT_TOKEN_RE = re.compile(
    r"(?:[%٪]\s*(?:(?<![\d%٪])[+-])?\d[\d.,]*|(?:(?<![\d%٪])[+-])?\d[\d.,]*\s*[%٪]|[%٪])"
)
_PURE_PCT_RE = re.compile(r"^\s*(?:[%٪]\s*[+-]?\d[\d.,]*|[+-]?\d[\d.,]*\s*[%٪]|[%٪])\s*$")
_RANGE_NUM_RE = re.compile(
    r"^\s*([%٪]?\s*\d[\d.,]*\s*[%٪]?)\s*([-–—])\s*([%٪]?\s*\d[\d.,]*\s*[%٪]?)\s*$"
)
_SIGNED_NUM_RE = re.compile(r"^\s*(<=|>=|[+\-−<>≤≥])\s*([%٪]?\s*\d[\d.,]*\s*[%٪]?)\s*$")
_TRAILING_SIGN_RE = re.compile(r"^\s*([%٪]?\s*\d[\d.,]*\s*[%٪]?)\s*([+\-−])\s*$")


def _num_markup(text, size, color, *, weight=None):
    """Render a numeric/symbol fragment via canonical components.arabic.ar_numeric_markup()."""
    eff_size = max(float(size), float(MIN_FONT_SIZE))
    kw = {"weight": weight} if weight is not None else {}
    return ar_numeric_markup(text, size=eff_size, color=color, enforce_min_size=True, **kw)


def _lift_thousands_comma(mob, raw: str):
    """Lift thousands-separator comma slightly toward the baseline when glyph indices match."""
    if "," in raw and len(mob.submobjects) == len(raw):
        mob.submobjects[raw.index(",")].shift(UP * mob.height * 0.10)
    return mob


def _bidi_range_group(start: str, sep: str, end: str, *, size: float, color: str, bg=None, weight=None) -> VGroup:
    """BiDi-immune numeric/percent range in natural non-reversed visual order: start LEFT, separator center, end RIGHT."""
    start_s = start.strip()
    end_s = end.strip()
    if "%" in start_s or "٪" in start_s:
        start_mob = pct_num(start_s, size=size, color=color, bg=bg, weight=weight)
    else:
        start_mob = _lift_thousands_comma(_num_markup(start_s, size=size, color=color, weight=weight), start_s)
    sep_mob = _num_markup("–", size=size, color=color, weight=weight)
    if "%" in end_s or "٪" in end_s:
        end_mob = pct_num(end_s, size=size, color=color, bg=bg, weight=weight)
    else:
        end_mob = _lift_thousands_comma(_num_markup(end_s, size=size, color=color, weight=weight), end_s)
    buff = max(0.05, min(0.14, float(start_mob.height) * 0.14))
    grp = VGroup(start_mob, sep_mob, end_mob).arrange(RIGHT, buff=buff)
    sep_mob.match_y(start_mob)
    end_mob.align_to(start_mob, DOWN)
    grp.start_mob = start_mob
    grp.sep_mob = sep_mob
    grp.end_mob = end_mob
    grp.source_text = f"{start_s}{sep}{end_s}"
    grp._base_font_size = float(size)
    grp._effective_font_size = float(size)
    return grp


def _bidi_signed_group(sign: str, value: str, *, size: float, color: str, bg=None, weight=None) -> VGroup:
    """BiDi-immune signed or inequality numeral: prefix placed visually LEFT of value (`+1.8`, `<5%`, `>10`)."""
    val_s = value.strip()
    if "%" in val_s or "٪" in val_s:
        val_mob = pct_num(val_s, size=size, color=color, bg=bg, weight=weight)
    else:
        val_mob = _lift_thousands_comma(_num_markup(val_s, size=size, color=color, weight=weight), val_s)
    sign_mob = _num_markup(sign, size=size, color=color, weight=weight)
    buff = max(0.04, min(0.12, float(val_mob.height) * 0.10))
    grp = VGroup(sign_mob, val_mob).arrange(RIGHT, buff=buff)
    sign_mob.match_y(val_mob)
    grp.sign_mob = sign_mob
    grp.value_mob = val_mob
    grp.source_text = f"{sign}{val_s}"
    grp._base_font_size = float(size)
    grp._effective_font_size = float(size)
    return grp


def _compose_bidi_numeric(s, size, safe_color, *, bg=None, weight=None):
    """Render signed/inequality numbers (`+25`, `-10`, `<5%`, `>10`) and numeric/percent ranges
    (`2.4–2.6`, `4–5`, `10-20%`, `10%–20%`) with explicit BiDi-immune `VGroup` positioning
    in natural non-reversed visual order."""
    eff_size = max(float(size), float(MIN_FONT_SIZE))
    m_range = _RANGE_NUM_RE.match(s)
    if m_range:
        return _bidi_range_group(
            m_range.group(1), m_range.group(2), m_range.group(3),
            size=eff_size, color=safe_color, bg=bg, weight=weight,
        )
    m_signed = _SIGNED_NUM_RE.match(s)
    if m_signed:
        return _bidi_signed_group(
            m_signed.group(1), m_signed.group(2),
            size=eff_size, color=safe_color, bg=bg, weight=weight,
        )
    m_trail = _TRAILING_SIGN_RE.match(s)
    if m_trail:
        return _bidi_signed_group(
            m_trail.group(2), m_trail.group(1),
            size=eff_size, color=safe_color, bg=bg, weight=weight,
        )
    return _num_markup(s, size=eff_size, color=safe_color, weight=weight)


def num(text, size=44, color=C.TEXT, bg=C.BG, *, weight="NORMAL"):
    """Latin digits/symbols in Noto Kufi Arabic via components.arabic; '%', ranges, inequalities, and signs use BiDi-immune VGroups."""
    safe_color = _text_color(color, bg) if bg is not None else color
    eff_size = max(float(size), float(MIN_FONT_SIZE))
    s = normalize_numerals(str(text)).strip()
    if _RANGE_NUM_RE.match(s) or _SIGNED_NUM_RE.match(s) or _TRAILING_SIGN_RE.match(s):
        return _compose_bidi_numeric(s, size=eff_size, safe_color=safe_color, bg=bg, weight=weight)
    if "%" in s or "٪" in s:
        if _PURE_PCT_RE.match(s):
            return pct_num(s, size=eff_size, color=safe_color, bg=bg, weight=weight)
        parts = []
        pos = 0
        for match in _PCT_TOKEN_RE.finditer(s):
            before = s[pos:match.start()].strip()
            if before:
                parts.append(_compose_bidi_numeric(before, size=eff_size, safe_color=safe_color, bg=bg, weight=weight))
            parts.append(pct_num(match.group(0), size=eff_size, color=safe_color, bg=bg, weight=weight))
            pos = match.end()
        tail = s[pos:].strip()
        if tail:
            parts.append(_compose_bidi_numeric(tail, size=eff_size, safe_color=safe_color, bg=bg, weight=weight))
        if len(parts) == 1:
            return parts[0]
        return VGroup(*parts).arrange(RIGHT, buff=max(0.08, eff_size / 700.0))
    return _compose_bidi_numeric(s, size=eff_size, safe_color=safe_color, bg=bg, weight=weight)


def big(text, size=84, color=CREAM, shadow=False, bg=None, alignment="RIGHT", weight=None):
    """Primary Arabic display label at full brightness (right-aligned by default for multi-line)."""
    safe_color = _text_color(color, bg) if bg is not None else color
    allow = any(ch.isdigit() for ch in text)
    kw = {"weight": weight} if weight is not None else {}
    return ar(text, size=size, color=safe_color, allow_latin=allow, alignment=alignment, **kw)


def bignum(text, size=200, color=GOLD, shadow=False, bg=C.BG, *, weight="NORMAL"):
    """Hero numeral with thousands-comma lift, >=24pt floor, and BiDi-immune %, ranges, inequalities, and signs."""
    safe_color = _text_color(color, bg) if bg is not None else color
    eff_size = max(float(size), float(MIN_FONT_SIZE))
    s = normalize_numerals(str(text)).strip()
    if "%" in s or "٪" in s:
        return num(s, size=eff_size, color=safe_color, bg=bg, weight=weight)
    mob = num(s, size=eff_size, color=safe_color, bg=bg, weight=weight)
    if not (_RANGE_NUM_RE.match(s) or _SIGNED_NUM_RE.match(s) or _TRAILING_SIGN_RE.match(s)):
        _lift_thousands_comma(mob, s)
    return mob


def _pct_stroke_scale(weight) -> float:
    """Scale drawn `%` stroke width proportionally when lighter numeric font weights are used."""
    if weight is None:
        return 1.0
    w = str(weight).strip().upper()
    if w in ("THIN", "ULTRALIGHT", "EXTRALIGHT", "LIGHT"):
        return 0.58
    if w in ("NORMAL", "REGULAR", "BOOK"):
        return 0.68
    if w in ("MEDIUM", "SEMIBOLD"):
        return 0.80
    return 1.0


def pct_mark(height, color=GOLD, bg=C.BG, *, weight="NORMAL"):
    """Drawn geometric % sign immune to BiDi glyph reordering."""
    safe_color = _text_color(color, bg) if bg is not None else color
    scale = _pct_stroke_scale(weight)
    w, r, sw = height * 0.62, height * 0.16, max(3.6, height * 8.2 * scale)
    slash = Line([-w / 2, -height / 2, 0], [w / 2, height / 2, 0], color=safe_color, stroke_width=sw)
    top = Circle(radius=r, color=safe_color, stroke_width=sw).move_to([-w * 0.30, height * 0.30, 0])
    bot = Circle(radius=r, color=safe_color, stroke_width=sw).move_to([w * 0.30, -height * 0.30, 0])
    return VGroup(slash, top, bot)


def pct_num(text, size=138, color=GOLD, bg=C.BG, *, weight="NORMAL"):
    """BiDi-immune percentage in natural reading order: digits LEFT, `%` RIGHT (`0%`, never `%0`)."""
    safe_color = _text_color(color, bg) if bg is not None else color
    s = normalize_numerals(str(text)).strip()
    m_range = _RANGE_NUM_RE.match(s)
    if m_range:
        start_tok, sep_tok, end_tok = m_range.group(1).strip(), m_range.group(2), m_range.group(3).strip()
        if "%" not in end_tok and "٪" not in end_tok:
            end_tok = f"{end_tok}%"
        return _bidi_range_group(start_tok, sep_tok, end_tok, size=size, color=safe_color, bg=bg, weight=weight)
    m_signed = _SIGNED_NUM_RE.match(s)
    if m_signed:
        val_tok = m_signed.group(2).strip()
        if "%" not in val_tok and "٪" not in val_tok:
            val_tok = f"{val_tok}%"
        return _bidi_signed_group(m_signed.group(1), val_tok, size=size, color=safe_color, bg=bg, weight=weight)
    clean = s.replace("%", "").replace("٪", "").strip()
    if not clean:
        return VGroup(pct_mark(max(0.18, size / 95.0), safe_color, bg=bg, weight=weight))
    digits = bignum(clean, size=size, color=safe_color, bg=bg, weight=weight)
    mark = pct_mark(digits.height * 0.92, safe_color, bg=bg, weight=weight)
    buff = max(0.06, min(0.18, digits.height * 0.14))
    grp = VGroup(digits, mark).arrange(RIGHT, buff=buff)
    mark.match_y(digits)
    grp.digits_mob = digits
    grp.mark_mob = mark
    grp.source_text = f"{clean}%"
    grp._base_font_size = float(getattr(digits, "_base_font_size", size))
    grp._effective_font_size = float(getattr(digits, "_effective_font_size", size))
    return grp


def _render_metric_value(value, size, color, *, is_percent=False, bg=C.BG, weight="NORMAL"):
    """Render a KPI/stat numeric or Arabic value with BiDi-immune percentage & Arabic shaping support."""
    val_str = str(value).strip()
    use_pct = is_percent or ("%" in val_str) or ("٪" in val_str)
    has_arabic = any("\u0600" <= ch <= "\u06ff" for ch in val_str)
    safe_pt = max(MIN_FONT_SIZE, int(size))
    if use_pct:
        return pct_num(val_str, size=safe_pt, color=color, bg=bg, weight=weight)
    if has_arabic:
        return big(val_str, size=safe_pt, color=color, bg=bg, weight=weight)
    return bignum(val_str, size=safe_pt, color=color, bg=bg, weight=weight)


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


def labeled_icon(
    icon_name: str,
    label_mob,
    color: str = GOLD,
    *,
    icon_height: float = 0.92,
    buff: float = 0.20,
    bg: str = C.BG,
    circle: bool = False,
    with_badge: bool = False,
    position: str = "below",
):
    """Stack an uncircled/badged icon with a caption automatically centered on the X-axis."""
    eff_bg = C.BG if bg is None else bg
    if circle or with_badge:
        ic = icon_badge(
            icon_name,
            color,
            glyph_height=icon_height,
            shape="circle" if circle else "rounded",
            circle=circle,
            bg=eff_bg,
        )
    else:
        ic = safe_deep_icon(icon_name, color, eff_bg, height=icon_height, max_width=icon_height)
    pos = str(position or "below").strip().lower()
    grp = centered_stack(label_mob, ic, buff=buff) if pos == "above" else centered_stack(ic, label_mob, buff=buff)
    grp.icon_mob = ic
    grp.label_mob = label_mob
    return grp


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
    value_weight="NORMAL",
    unit_weight=None,
    aligned_edge=None,
    max_width=None,
    unit_max_width=None,
    buff=0.22,
    bg=C.BG,
    strict=True,
    enforce_min_size=True,
):
    """Build a strictly single-line dual-color RTL metric + unit lockup (`value` on RIGHT, `unit` on LEFT).

    Guarantees:
    - Numeric `value` and Arabic `unit` stay on ONE single horizontal RTL baseline (collapsing
      any embedded newlines).
    - Distinct high-contrast colors for value vs. unit (never monochrome; both overridable).
    - Supports explicit `value_weight`, `unit_weight`, and `aligned_edge` (e.g. `DOWN` for
      baseline alignment, or `None` for horizontal centerline alignment).
    - Raises `LayoutOverflowError` when `strict=True` and the inline pair cannot fit `max_width`
      without dropping below `MIN_FONT_SIZE` (38pt).
    """
    from components.arabic import _ar_single_line, ar_numeric_markup

    eff_bg = C.BG if bg is None else bg
    clean_val = " ".join(str(value).split())
    clean_unit = " ".join(str(unit).split()) if unit is not None else ""
    val_pt = max(MIN_FONT_SIZE, int(value_size)) if enforce_min_size else float(value_size)
    safe_val_color = ensure_contrast(value_color or GOLD, eff_bg, large=True)
    safe_unit_color = _resolve_distinct_unit_color(safe_val_color, unit_color, eff_bg)

    u_pt = None
    if clean_unit:
        if enforce_min_size:
            raw_u_pt = int(unit_size) if unit_size is not None else int(round(max(MIN_FONT_SIZE, val_pt * 0.68)))
            val_pt, u_pt = enforce_typography_hierarchy(val_pt, raw_u_pt, min_step=6)
        else:
            u_pt = float(unit_size) if unit_size is not None else float(val_pt) * 0.62

    use_pct = is_percent or ("%" in clean_val) or ("٪" in clean_val)
    has_arabic_val = any("\u0600" <= ch <= "\u06ff" for ch in clean_val)
    if value_weight is not None and not use_pct and not has_arabic_val:
        val_mob = ar_numeric_markup(
            clean_val,
            size=float(val_pt),
            color=safe_val_color,
            enforce_min_size=enforce_min_size,
            weight=value_weight,
        )
    else:
        val_mob = _render_metric_value(
            clean_val, val_pt, safe_val_color, is_percent=is_percent, bg=eff_bg, weight=value_weight
        )

    unit_mob = None
    if clean_unit:
        if unit_weight is not None or not enforce_min_size:
            kw = {"weight": unit_weight} if unit_weight is not None else {}
            unit_mob = _ar_single_line(
                clean_unit,
                float(u_pt),
                safe_unit_color,
                allow_latin=False,
                keep_diacritics=False,
                kw=kw,
            )
        else:
            unit_mob = big(clean_unit, size=u_pt, color=safe_unit_color, bg=eff_bg)
        if unit_max_width is not None and float(unit_max_width) > 0 and float(unit_mob.width) > float(unit_max_width):
            sc = float(unit_max_width) / float(unit_mob.width)
            unit_mob.scale(sc)
            unit_mob._effective_font_size = float(u_pt) * sc
        if aligned_edge is not None:
            metric_line = VGroup(unit_mob, val_mob).arrange(RIGHT, buff=buff, aligned_edge=aligned_edge)
        else:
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
                _fit_mob(val_mob, max_width=avail_val_w, min_font_size=max(MIN_FONT_SIZE, int(u_pt) + 4))
                if aligned_edge is not None:
                    metric_line = VGroup(unit_mob, val_mob).arrange(RIGHT, buff=buff, aligned_edge=aligned_edge)
                else:
                    metric_line = VGroup(unit_mob, val_mob).arrange(RIGHT, buff=buff)
                    unit_mob.set_y(float(val_mob.get_center()[1]))
        if float(metric_line.width) > cap_w + 1e-4:
            _fit_mob(metric_line, max_width=cap_w, min_font_size=MIN_FONT_SIZE)
            if unit_mob is not None and aligned_edge is None:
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
    weight=None,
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
    mob = big(raw, size=safe_size, color=color, bg=bg, weight=weight)
    if max_width is None or max_width <= 0 or mob.width <= max_width:
        return mob
    min_scale = float(min_font_size) / float(safe_size)
    words = [w for w in raw.split() if w]
    single_line_floor_scale = max(min_scale, 0.85) if (len(words) >= 2 and max_lines >= 2) else min_scale
    if mob.width * single_line_floor_scale <= max_width:
        return _fit_mob(mob, max_width=max_width, min_font_size=min_font_size)
    if len(words) >= 2 and max_lines >= 2:
        # Preserve typography hierarchy when wrapping (never slam 56pt headlines down to 40pt)
        line_pt = max(int(min_font_size), safe_size)
        best_grp = None
        for n_lines in range(2, min(max_lines, len(words)) + 1):
            lines = _split_arabic_lines(raw, n_lines)
            grp = VGroup(*[big(ln, size=line_pt, color=color, bg=bg, weight=weight) for ln in lines]).arrange(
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
    "deep_icon", "safe_deep_icon", "icon_badge", "_flatten", "num", "big", "bignum", "pct_mark", "pct_num",
    "atomic_icon_text_row", "icon_text_row", "labeled_icon", "build_inline_metric_unit",
    "fit_arabic_text",
    "label_plate", "pill",
    "qmark", "divider",
]
