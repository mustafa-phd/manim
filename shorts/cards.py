"""Parameterized Arabic RTL components, multicolor SVG icon loader, and vertical Shorts cards.

Self-contained for the `shorts/` package:
- Arabic text uses `MarkupText` (never `Text`, which drops lam-alef ligatures) with Noto Kufi Arabic.
- Enforces strict minimum Arabic font size >= 42pt via `validate_arabic_font_size`.
- Explicit VGroup percentage helper (`short_pct`) puts `%` visually LEFT of the number (BiDi-immune).
- Hand-built RTL bars (`short_rtl_bar`) start at 0 on the RIGHT and grow toward 100 on the LEFT.
- Non-dimming RTL reveal animations (`ShortWriteRTL`, `ShortPopIn`) — never `Write`/`FadeIn` on Arabic.
- Multicolor SVG icon loader discovers real icons in `icons/` (`fa_pro`, `bootstrap`, `material`).
- Relational layout only (`next_to`, `arrange`, `align_to`) — no guessed magic coordinates.
"""
from __future__ import annotations

from functools import lru_cache
import re
import subprocess
import unicodedata
from pathlib import Path
from typing import Optional, Sequence
from xml.sax.saxutils import escape

from manim import (
    BOLD,
    DOWN,
    LEFT,
    RIGHT,
    UP,
    Animation,
    Circle,
    ImageMobject,
    Line,
    MarkupText,
    RoundedRectangle,
    SVGMobject,
    VGroup,
    VMobject,
)

from shorts.theme import (
    BLUE,
    CAPTION_CENTER_Y,
    CONTENT_WIDTH,
    CREAM,
    GOLD,
    GREEN,
    INDIGO,
    RED,
    RED_ACCENT,
    SHORTS_TYPE,
    SURFACE,
    SURFACE_ALT,
    SURFACE_ELEVATED,
    TEXT,
    TEXT_MUTED,
    ensure_contrast,
    validate_arabic_font_size,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
ICONS_ROOT = REPO_ROOT / "icons"
AR_FONT = "Noto Kufi Arabic"
_NOTO_KUFI_SYSTEM_CANDIDATES = (
    Path("/usr/share/fonts/truetype/noto/NotoKufiArabic-Bold.ttf"),
    Path("/usr/share/fonts/opentype/noto/NotoKufiArabic-Bold.ttf"),
    Path("/usr/local/share/fonts/NotoKufiArabic-Bold.ttf"),
)


def validate_strict_noto_kufi_font(font: Optional[str]) -> str:
    """Strictly enforce `Noto Kufi Arabic` with zero fallback to DejaVu, Arial, or sans-serif."""
    if not isinstance(font, str) or font.strip() != AR_FONT:
        raise ValueError(
            f"Strict font requirement violated: expected {AR_FONT!r}, got {font!r}. "
            "Fallback fonts (DejaVu, Arial, sans-serif, or empty) are forbidden."
        )
    return AR_FONT


def _resolve_installed_noto_kufi(
    search_paths: Optional[Sequence[Path]] = None,
) -> Path:
    """Resolve an installed Noto Kufi Arabic Bold font file, rejecting any fontconfig fallback."""
    candidates = _NOTO_KUFI_SYSTEM_CANDIDATES if search_paths is None else tuple(search_paths)
    for candidate in candidates:
        p = Path(candidate)
        if p.is_file() and "notokufiarabic" in p.name.lower():
            return p

    try:
        out = subprocess.check_output(
            ["fc-match", "-f", "%{family}\t%{file}\n", f"{AR_FONT}:style=Bold"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except Exception as exc:
        raise FileNotFoundError(
            f"Required font {AR_FONT!r} could not be verified via fontconfig: {exc}"
        ) from exc

    if "\t" in out:
        raw_family, raw_file = out.split("\t", 1)
        families = [f.strip().lower() for f in raw_family.split(",") if f.strip()]
        matched_path = Path(raw_file.strip())
        if (
            AR_FONT.lower() in families
            and matched_path.is_file()
            and "notokufiarabic" in matched_path.name.lower()
        ):
            return matched_path

    raise FileNotFoundError(
        f"Strict font requirement failed: {AR_FONT!r} is missing (fontconfig returned {out!r}). "
        "Silent fallback to DejaVu, Arial, or sans-serif is forbidden."
    )


@lru_cache(maxsize=1)
def ensure_noto_kufi_available() -> Path:
    """Verify once per process that `Noto Kufi Arabic` is installed (zero silent Pango fallback)."""
    return _resolve_installed_noto_kufi()

_LATIN_RE = re.compile(r"[A-Za-z0-9]")
_DIACRITICS_RE = re.compile(r"[\u064B-\u0652\u0670\u06D6-\u06DC\u06DF-\u06E4\u06E7\u06E8\u06EA-\u06ED]")
_HAMZA_GAP_EM = 0.025
_DOT_GAP_EM = 0.045
_DOT_ANOMALY_EM = 0.09


# ---------------------------------------------------------------------------
# Arabic RTL Typography Helpers (>= 42pt enforced, MarkupText only)
# ---------------------------------------------------------------------------
def _subpath_boxes(glyph: VMobject):
    return [
        (s[:, 0].min(), s[:, 0].max(), s[:, 1].min(), s[:, 1].max())
        for s in glyph.get_subpaths()
    ]


def _nest_noto_kufi_marks(mob: VMobject, size: float) -> VMobject:
    """Nest detached hamza/madda and anomalous dots in Noto Kufi Arabic closer to body."""
    em = size / 72.0
    for glyph in mob.submobjects:
        boxes = _subpath_boxes(glyph)
        if len(boxes) < 2:
            continue
        areas = [(b[1] - b[0]) * (b[3] - b[2]) for b in boxes]
        body = boxes[max(range(len(boxes)), key=lambda i: areas[i])]
        moves: dict[int, float] = {}
        dots: dict[str, list[tuple[int, float]]] = {"above": [], "below": []}
        for si, b in enumerate(boxes):
            if b is body:
                continue
            w, h = (b[1] - b[0]) / em, (b[3] - b[2]) / em
            if b[2] >= body[3]:
                side, gap = "above", (b[2] - body[3]) / em
            elif b[3] <= body[2]:
                side, gap = "below", (body[2] - b[3]) / em
            else:
                continue
            if 0.19 <= w <= 0.36 and 0.12 <= h <= 0.26:
                if gap > _HAMZA_GAP_EM:
                    dy = (gap - _HAMZA_GAP_EM) * em
                    moves[si] = -dy if side == "above" else dy
            elif w <= 0.15 and h <= 0.16:
                dots[side].append((si, gap))
        for side, cluster in dots.items():
            if cluster and min(g for _, g in cluster) > _DOT_ANOMALY_EM:
                dy = (min(g for _, g in cluster) - _DOT_GAP_EM) * em
                for si, _ in cluster:
                    moves[si] = -dy if side == "above" else dy
        if not moves:
            continue
        pts = glyph.points.copy()
        start = 0
        for si, sub in enumerate(glyph.get_subpaths()):
            if si in moves:
                pts[start : start + len(sub), 1] += moves[si]
            start += len(sub)
        glyph.set_points(pts)
    return mob


def _record_contrast_pair(mob: VMobject, fg_hex: str, bg_hex: Optional[str]) -> None:
    if bg_hex is None:
        return
    pairs = list(getattr(mob, "_contrast_pairs", []))
    pairs.append((fg_hex, bg_hex))
    mob._contrast_pairs = pairs


def short_ar(
    text: str,
    size: float = SHORTS_TYPE.body,
    color: str = TEXT,
    bg_color: Optional[str] = None,
    allow_latin: bool = False,
    keep_diacritics: bool = False,
    max_width: Optional[float] = None,
    **kw,
) -> MarkupText:
    """Create bold Noto Kufi Arabic text via MarkupText with >= 42pt enforcement.

    MarkupText is used instead of Text because Manim's Text() silently renders zero
    glyphs on lam-alef ligatures (لا، الله).
    """
    validated_size = validate_arabic_font_size(size)
    req_font = validate_strict_noto_kufi_font(kw.pop("font", AR_FONT))
    ensure_noto_kufi_available()
    fg = ensure_contrast(color, bg_color) if bg_color else color

    normalized = unicodedata.normalize("NFC", text)
    normalized = normalized.replace("...", "…").replace("?", "؟").replace("%", "٪")
    if not allow_latin and _LATIN_RE.search(normalized):
        raise ValueError(
            f"Latin letters/digits in Arabic text {text!r}: use a separate mobject or allow_latin=True."
        )
    shown = normalized if keep_diacritics else _DIACRITICS_RE.sub("", normalized)
    mob = MarkupText(
        escape(shown),
        font=req_font,
        weight=BOLD,
        font_size=validated_size,
        color=fg,
        **kw,
    )
    if len(mob) == 0 or mob.width == 0:
        raise ValueError(f"Arabic text rendered empty: {text!r}")

    _nest_noto_kufi_marks(mob, validated_size)
    if max_width is not None and mob.width > max_width:
        mob.scale_to_fit_width(max_width)

    mob.source_text = normalized
    mob.font_family = req_font
    mob.arabic_font_size = validated_size
    mob.fg_hex = fg
    mob.bg_hex = bg_color
    _record_contrast_pair(mob, fg, bg_color)
    return mob


def short_num(
    value_str: str,
    size: float = SHORTS_TYPE.title,
    color: str = GOLD,
    bg_color: Optional[str] = None,
    max_width: Optional[float] = None,
    font: str = AR_FONT,
) -> MarkupText:
    """Render bold numeric/metric string with strict Noto Kufi Arabic & WCAG AA contrast."""
    validated_size = validate_arabic_font_size(size)
    req_font = validate_strict_noto_kufi_font(font)
    ensure_noto_kufi_available()
    fg = ensure_contrast(color, bg_color) if bg_color else color
    mob = MarkupText(
        escape(str(value_str)),
        font=req_font,
        weight=BOLD,
        font_size=validated_size,
        color=fg,
    )
    if max_width is not None and mob.width > max_width:
        mob.scale_to_fit_width(max_width)
    mob.font_family = req_font
    mob.arabic_font_size = validated_size
    mob.fg_hex = fg
    mob.bg_hex = bg_color
    _record_contrast_pair(mob, fg, bg_color)
    return mob


def short_pct(
    value_str: str,
    size: float = SHORTS_TYPE.hero,
    color: str = GOLD,
    bg_color: Optional[str] = None,
    symbol: str = "%",
    buff: float = 0.08,
    font: str = AR_FONT,
) -> VGroup:
    """Build a BiDi-immune percentage VGroup with `%` explicitly placed LEFT of the number."""
    validated_size = validate_arabic_font_size(size)
    req_font = validate_strict_noto_kufi_font(font)
    ensure_noto_kufi_available()
    fg = ensure_contrast(color, bg_color) if bg_color else color
    clean_val = str(value_str).replace("%", "").replace("٪", "").strip()
    num_mob = MarkupText(
        escape(clean_val),
        font=req_font,
        weight=BOLD,
        font_size=validated_size,
        color=fg,
    )
    num_mob.font_family = req_font
    pct_mob = MarkupText(
        escape(symbol),
        font=req_font,
        weight=BOLD,
        font_size=max(SHORTS_TYPE.minimum, validated_size * 0.78),
        color=fg,
    )
    pct_mob.font_family = req_font
    pct_mob.next_to(num_mob, LEFT, buff=buff)
    pct_mob.align_to(num_mob, DOWN)
    group = VGroup(pct_mob, num_mob)
    group.pct_mobject = pct_mob
    group.num_mobject = num_mob
    group.font_family = req_font
    group.arabic_font_size = validated_size
    group.fg_hex = fg
    group.bg_hex = bg_color
    _record_contrast_pair(group, fg, bg_color)
    return group


# ---------------------------------------------------------------------------
# Hand-built RTL Progress Bar (0 on RIGHT -> 100 on LEFT)
# ---------------------------------------------------------------------------
def short_rtl_bar(
    percent: float,
    width: float = 5.6,
    height: float = 0.38,
    fill_color: str = GOLD,
    track_color: str = SURFACE_ALT,
) -> VGroup:
    """Hand-built RTL bar (native BarChart is LTR/Tex-based): 0 starts RIGHT, 100 ends LEFT."""
    clamped = max(0.0, min(100.0, float(percent)))
    radius = height / 2.0
    track = RoundedRectangle(
        width=width,
        height=height,
        corner_radius=radius,
        fill_color=track_color,
        fill_opacity=1.0,
        stroke_color=INDIGO,
        stroke_width=1.5,
    )
    fill_w = max(height, width * (clamped / 100.0)) if clamped > 0 else 0.01
    fill_bar = RoundedRectangle(
        width=fill_w,
        height=height,
        corner_radius=radius,
        fill_color=fill_color,
        fill_opacity=1.0 if clamped > 0 else 0.0,
        stroke_width=0,
    )
    fill_bar.align_to(track, RIGHT)
    bar = VGroup(track, fill_bar)
    bar.track = track
    bar.fill_bar = fill_bar
    bar.percent = clamped
    return bar


# ---------------------------------------------------------------------------
# Non-Dimming RTL Reveal Animations (never Write / FadeIn on Arabic)
# ---------------------------------------------------------------------------
def _group_lines(mob: VMobject) -> list[list[VMobject]]:
    subs = list(mob.submobjects)
    if not subs:
        return []
    tol = max(max((s.height for s in subs if s.height > 0), default=0.1) * 0.5, 0.05)
    lines: list[list] = []
    for s in subs:
        y = s.get_center()[1]
        for line in lines:
            if abs(line[0] - y) <= tol:
                line[1].append(s)
                break
        else:
            lines.append([y, [s]])
    lines.sort(key=lambda ly: -ly[0])
    return [line[1] for line in lines]


class ShortWriteRTL(Animation):
    """Full-brightness RTL glyph reveal (no dim/black Write phase)."""

    def __init__(self, mob: VMobject, **kw):
        self._src = mob
        lines = _group_lines(mob)
        self._ordered = (
            [g for line in lines for g in reversed(line)]
            if lines
            else list(reversed(mob.submobjects))
        )
        self._orig = [(g.get_fill_opacity(), g.get_stroke_opacity()) for g in self._ordered]
        super().__init__(mob, **kw)

    def _set_visible(self, count: int) -> None:
        for i, glyph in enumerate(self._ordered):
            fill, stroke = self._orig[i] if i < count else (0.0, 0.0)
            glyph.set_fill(opacity=fill).set_stroke(opacity=stroke)

    def begin(self) -> None:
        super().begin()
        self._set_visible(0)

    def interpolate_mobject(self, alpha: float) -> None:
        n = len(self._ordered)
        self._set_visible(n if alpha >= 1 else min(n, int(alpha * n) + 1))

    def finish(self) -> None:
        self._set_visible(len(self._ordered))
        super().finish()

    def clean_up_from_scene(self, scene) -> None:
        self._set_visible(len(self._ordered))
        super().clean_up_from_scene(scene)
        if self._src not in scene.mobjects:
            scene.add(self._src)


def short_write_rtl(mob: VMobject, **kw) -> ShortWriteRTL:
    return ShortWriteRTL(mob, **kw)


class ShortPopIn(Animation):
    """Full-opacity pop-in (absent before cue, then full brightness — never FadeIn on Arabic)."""

    def __init__(self, mob: VMobject, shift=None, scale: Optional[float] = None, **kw):
        self._shift = shift
        self._scale = scale
        self._prev = 0.0
        self._shown = False
        self._leaves = [m for m in mob.get_family() if not m.submobjects]
        self._orig = [
            ("img", leaf.stroke_opacity)
            if isinstance(leaf, ImageMobject)
            else ("vm", leaf.get_fill_opacity(), leaf.get_stroke_opacity())
            if isinstance(leaf, VMobject)
            else ("other",)
            for leaf in self._leaves
        ]
        super().__init__(mob, **kw)

    def _set_shown(self, shown: bool) -> None:
        self._shown = shown
        for leaf, orig in zip(self._leaves, self._orig):
            if orig[0] == "img":
                leaf.set_opacity(orig[1] if shown else 0.0)
            elif orig[0] == "vm":
                leaf.set_fill(opacity=orig[1] if shown else 0.0)
                leaf.set_stroke(opacity=orig[2] if shown else 0.0)

    def begin(self) -> None:
        super().begin()
        self._set_shown(False)
        if self._shift is not None:
            self.mobject.shift(-self._shift)
        if self._scale is not None:
            self.mobject.scale(self._scale)

    def interpolate_mobject(self, alpha: float) -> None:
        if alpha > 0 and not self._shown:
            self._set_shown(True)
        delta = alpha - self._prev
        if self._shift is not None and delta:
            self.mobject.shift(self._shift * delta)
        if self._scale is not None and delta:
            before = self._scale + (1.0 - self._scale) * self._prev
            after = self._scale + (1.0 - self._scale) * alpha
            self.mobject.scale(after / before)
        self._prev = alpha

    def finish(self) -> None:
        self.interpolate_mobject(1.0)
        if not self._shown:
            self._set_shown(True)
        super().finish()

    def clean_up_from_scene(self, scene) -> None:
        if not self._shown:
            self._set_shown(True)
        super().clean_up_from_scene(scene)
        if self.mobject not in scene.mobjects:
            scene.add(self.mobject)


def short_pop_in(mob: VMobject, shift=None, scale: Optional[float] = None, **kw) -> ShortPopIn:
    return ShortPopIn(mob, shift=shift, scale=scale, **kw)


# ---------------------------------------------------------------------------
# Multicolor SVG Icon Loader (icons/bootstrap, icons/fa_pro, icons/material)
# ---------------------------------------------------------------------------
_DEFAULT_PACK_SEARCH = (
    "fa_pro/duotone",
    "bootstrap",
    "material/rounded",
    "fa_pro/solid",
    "material/outlined",
)


def discover_icon_path(name_or_path: str, pack: Optional[str] = "fa_pro/duotone") -> Path:
    """Resolve a real SVG icon from the bundled `icons/` library."""
    raw = Path(name_or_path)
    if raw.is_file():
        return raw
    rel = ICONS_ROOT / name_or_path
    if rel.is_file():
        return rel
    stem = name_or_path if name_or_path.endswith(".svg") else f"{name_or_path}.svg"
    packs: Sequence[str] = (pack, *_DEFAULT_PACK_SEARCH) if pack else _DEFAULT_PACK_SEARCH
    seen = set()
    for p in packs:
        if not p or p in seen:
            continue
        seen.add(p)
        candidate = ICONS_ROOT / p / stem
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(
        f"SVG icon {name_or_path!r} not found under {ICONS_ROOT} (searched packs: {list(seen)})."
    )


def load_multicolor_icon(
    name_or_path: str,
    pack: Optional[str] = "fa_pro/duotone",
    primary_color: str = GOLD,
    secondary_color: str = BLUE,
    height: float = 0.78,
    badge_bg: Optional[str] = SURFACE_ELEVATED,
    badge_border: Optional[str] = None,
) -> VGroup:
    """Load a bundled SVG icon with genuine multicolor styling (never flat single-color).

    For multi-subpath SVGs (such as `fa_pro/duotone`), layers receive distinct primary and
    secondary colors. Wrapped in an optional accented circular badge for depth and contrast.
    """
    svg_path = discover_icon_path(name_or_path, pack=pack)
    svg = SVGMobject(str(svg_path))
    svg.set_stroke(width=0)

    subs = list(svg.submobjects)
    used_colors: list[str] = []
    if len(subs) >= 2:
        # Duotone / multi-layer icon: secondary backing layer + crisp primary foreground layer(s)
        subs[0].set_fill(color=secondary_color, opacity=0.82)
        used_colors.append(secondary_color)
        for sub in subs[1:]:
            sub.set_fill(color=primary_color, opacity=1.0)
        used_colors.append(primary_color)
    else:
        svg.set_fill(color=primary_color, opacity=1.0)
        used_colors.append(primary_color)

    if svg.height > 0:
        svg.scale_to_fit_height(height)
    if svg.width > height * 1.25:
        svg.scale_to_fit_width(height * 1.25)

    if badge_bg is not None:
        ring_color = badge_border or secondary_color
        outer = Circle(
            radius=height * 0.78,
            fill_color=badge_bg,
            fill_opacity=0.95,
            stroke_color=ring_color,
            stroke_width=2.8,
        )
        accent_dot = Circle(
            radius=height * 0.14,
            fill_color=secondary_color,
            fill_opacity=0.95,
            stroke_width=0,
        )
        accent_dot.move_to(outer.get_corner(UP + RIGHT) + LEFT * (height * 0.22) + DOWN * (height * 0.22))
        svg.move_to(outer.get_center())
        result = VGroup(outer, accent_dot, svg)
        if ring_color not in used_colors:
            used_colors.append(ring_color)
    else:
        result = VGroup(svg)

    result.icon_path = svg_path
    result.icon_colors = tuple(dict.fromkeys(used_colors))
    return result


# ---------------------------------------------------------------------------
# Parameterized Vertical Shorts Cards (Relational Layout Only)
# ---------------------------------------------------------------------------
def _card_shell(
    content: VGroup,
    width: float = CONTENT_WIDTH,
    pad_y: float = 0.42,
    bg_color: str = SURFACE,
    border_color: str = INDIGO,
    accent_bar_color: Optional[str] = GOLD,
) -> VGroup:
    """Wrap arranged content in a crisp rounded card shell with optional RTL right accent bar."""
    card_h = content.height + 2.0 * pad_y
    shell = RoundedRectangle(
        width=width,
        height=card_h,
        corner_radius=0.28,
        fill_color=bg_color,
        fill_opacity=0.96,
        stroke_color=border_color,
        stroke_width=2.4,
    )
    content.move_to(shell.get_center())
    parts = [shell]
    if accent_bar_color:
        bar = RoundedRectangle(
            width=0.12,
            height=card_h * 0.66,
            corner_radius=0.06,
            fill_color=accent_bar_color,
            fill_opacity=1.0,
            stroke_width=0,
        )
        bar.align_to(shell, RIGHT).shift(LEFT * 0.16)
        parts.append(bar)
    parts.append(content)
    card = VGroup(*parts)
    card.shell = shell
    card.content = content
    return card


def vertical_hook_card(
    question: str,
    subline: str,
    accent_color: str = GOLD,
    secondary_color: str = BLUE,
    icon_name: str = "wallet",
    icon_pack: str = "fa_pro/duotone",
    bg_color: str = SURFACE,
    width: float = CONTENT_WIDTH,
) -> VGroup:
    """First-second attention hook touching the viewer's pocket/transaction with gold hero focal point."""
    inner_w = width - 0.90
    icon_badge = load_multicolor_icon(
        icon_name,
        pack=icon_pack,
        primary_color=accent_color,
        secondary_color=secondary_color,
        height=0.72,
        badge_bg=SURFACE_ELEVATED,
    )
    q_mob = short_ar(
        question,
        size=SHORTS_TYPE.title,
        color=accent_color,
        bg_color=bg_color,
        max_width=inner_w,
    )
    sub_mob = short_ar(
        subline,
        size=SHORTS_TYPE.body,
        color=CREAM,
        bg_color=bg_color,
        max_width=inner_w,
    )
    rule = Line(LEFT * (inner_w * 0.32), RIGHT * (inner_w * 0.32), color=accent_color, stroke_width=3.0)

    content = VGroup(icon_badge, q_mob, rule, sub_mob).arrange(DOWN, buff=0.26)
    card = _card_shell(
        content,
        width=width,
        pad_y=0.38,
        bg_color=bg_color,
        border_color=accent_color,
        accent_bar_color=accent_color,
    )
    card.question_mob = q_mob
    card.subline_mob = sub_mob
    card.icon_mob = icon_badge
    return card


def vertical_metric_card(
    label: str,
    value_str: str,
    is_percent: bool = True,
    percent_fill: float = 94.0,
    caption: str = "",
    accent_color: str = GOLD,
    secondary_color: str = BLUE,
    icon_name: str = "coins",
    icon_pack: str = "fa_pro/duotone",
    bg_color: str = SURFACE,
    width: float = CONTENT_WIDTH,
) -> VGroup:
    """Hero metric card with RTL bar (0 right -> 100 left), `%` left of number, and multicolor icon."""
    inner_w = width - 0.95
    icon_badge = load_multicolor_icon(
        icon_name,
        pack=icon_pack,
        primary_color=accent_color,
        secondary_color=secondary_color,
        height=0.62,
        badge_bg=SURFACE_ELEVATED,
    )
    lbl_mob = short_ar(
        label,
        size=SHORTS_TYPE.body,
        color=CREAM,
        bg_color=bg_color,
        max_width=inner_w - 1.25,
    )
    # RTL header row: icon on left, Arabic label on right
    header_row = VGroup(icon_badge, lbl_mob).arrange(RIGHT, buff=0.30)

    if is_percent:
        stat_mob = short_pct(value_str, size=SHORTS_TYPE.hero, color=accent_color, bg_color=bg_color)
    else:
        stat_mob = short_num(value_str, size=SHORTS_TYPE.hero, color=accent_color, bg_color=bg_color)
    if stat_mob.width > inner_w:
        stat_mob.scale_to_fit_width(inner_w)

    bar_mob = short_rtl_bar(
        percent=percent_fill,
        width=inner_w,
        height=0.34,
        fill_color=accent_color,
        track_color=SURFACE_ALT,
    )

    items = [header_row, stat_mob, bar_mob]
    cap_mob = None
    if caption:
        cap_mob = short_ar(
            caption,
            size=SHORTS_TYPE.caption,
            color=TEXT_MUTED,
            bg_color=bg_color,
            max_width=inner_w,
        )
        items.append(cap_mob)

    content = VGroup(*items).arrange(DOWN, buff=0.24)
    card = _card_shell(
        content,
        width=width,
        pad_y=0.34,
        bg_color=bg_color,
        border_color=secondary_color,
        accent_bar_color=accent_color,
    )
    card.stat_mob = stat_mob
    card.bar_mob = bar_mob
    card.icon_mob = icon_badge
    card.label_mob = lbl_mob
    card.caption_mob = cap_mob
    return card


def vertical_comparison_card(
    title: str,
    right_label: str,
    right_value: str,
    left_label: str,
    left_value: str,
    right_is_good: bool = True,
    right_icon: str = "circle-check",
    left_icon: str = "circle-xmark",
    icon_pack: str = "fa_pro/duotone",
    bg_color: str = SURFACE,
    width: float = CONTENT_WIDTH,
) -> VGroup:
    """RTL right-to-left comparison card (right = first/correct green, left = contrast/error red)."""
    inner_w = width - 0.85
    col_w = (inner_w - 0.28) / 2.0
    right_accent = GREEN if right_is_good else RED
    left_accent = RED if right_is_good else GREEN
    right_secondary = BLUE if right_is_good else GOLD
    left_secondary = GOLD if right_is_good else BLUE

    title_mob = short_ar(
        title,
        size=SHORTS_TYPE.subtitle,
        color=TEXT,
        bg_color=bg_color,
        max_width=inner_w,
    )

    def _side_tile(lbl: str, val: str, accent: str, sec: str, icon_nm: str) -> VGroup:
        ic = load_multicolor_icon(
            icon_nm,
            pack=icon_pack,
            primary_color=accent,
            secondary_color=sec,
            height=0.50,
            badge_bg=SURFACE,
        )
        lbl_m = short_ar(
            lbl,
            size=SHORTS_TYPE.caption,
            color=CREAM,
            bg_color=SURFACE_ALT,
            max_width=col_w - 0.36,
        )
        val_m = short_ar(
            val,
            size=SHORTS_TYPE.body,
            color=accent,
            bg_color=SURFACE_ALT,
            allow_latin=True,
            max_width=col_w - 0.36,
        )
        inner = VGroup(ic, lbl_m, val_m).arrange(DOWN, buff=0.16)
        box = RoundedRectangle(
            width=col_w,
            height=max(2.35, inner.height + 0.44),
            corner_radius=0.22,
            fill_color=SURFACE_ALT,
            fill_opacity=0.96,
            stroke_color=accent,
            stroke_width=2.2,
        )
        inner.move_to(box.get_center())
        tile = VGroup(box, inner)
        tile.label_mob = lbl_m
        tile.value_mob = val_m
        tile.icon_mob = ic
        return tile

    right_tile = _side_tile(right_label, right_value, right_accent, right_secondary, right_icon)
    left_tile = _side_tile(left_label, left_value, left_accent, left_secondary, left_icon)

    # Equalize tile heights via relational alignment
    target_h = max(right_tile[0].height, left_tile[0].height)
    right_tile[0].stretch_to_fit_height(target_h)
    left_tile[0].stretch_to_fit_height(target_h)
    right_tile[1].move_to(right_tile[0].get_center())
    left_tile[1].move_to(left_tile[0].get_center())

    # RTL layout: left_tile on LEFT, right_tile on RIGHT (viewer reads right -> left)
    cols = VGroup(left_tile, right_tile).arrange(RIGHT, buff=0.28)
    content = VGroup(title_mob, cols).arrange(DOWN, buff=0.26)

    card = _card_shell(
        content,
        width=width,
        pad_y=0.34,
        bg_color=bg_color,
        border_color=INDIGO,
        accent_bar_color=None,
    )
    card.title_mob = title_mob
    card.right_tile = right_tile
    card.left_tile = left_tile
    return card


def vertical_bridge_cta_card(
    headline: str,
    subline: str,
    badge_text: str = "الفيديو الكامل",
    accent_color: str = GOLD,
    secondary_color: str = BLUE,
    icon_name: str = "circle-play",
    icon_pack: str = "fa_pro/duotone",
    bg_color: str = SURFACE,
    width: float = CONTENT_WIDTH,
) -> VGroup:
    """Long-video bridge CTA card pointing viewers directly to the full video (no generic 'end')."""
    inner_w = width - 0.90
    badge_txt = short_ar(
        badge_text,
        size=SHORTS_TYPE.caption,
        color=SURFACE,
        bg_color=accent_color,
        max_width=inner_w * 0.62,
    )
    badge_pill = RoundedRectangle(
        width=badge_txt.width + 0.56,
        height=badge_txt.height + 0.28,
        corner_radius=0.28,
        fill_color=accent_color,
        fill_opacity=1.0,
        stroke_width=0,
    )
    badge_txt.move_to(badge_pill.get_center())
    badge = VGroup(badge_pill, badge_txt)

    icon_badge = load_multicolor_icon(
        icon_name,
        pack=icon_pack,
        primary_color=accent_color,
        secondary_color=secondary_color,
        height=0.66,
        badge_bg=SURFACE_ELEVATED,
    )
    top_row = VGroup(icon_badge, badge).arrange(RIGHT, buff=0.28)

    head_mob = short_ar(
        headline,
        size=SHORTS_TYPE.subtitle,
        color=TEXT,
        bg_color=bg_color,
        max_width=inner_w,
    )
    sub_mob = short_ar(
        subline,
        size=SHORTS_TYPE.caption,
        color=CREAM,
        bg_color=bg_color,
        max_width=inner_w,
    )
    content = VGroup(top_row, head_mob, sub_mob).arrange(DOWN, buff=0.24)
    card = _card_shell(
        content,
        width=width,
        pad_y=0.34,
        bg_color=bg_color,
        border_color=accent_color,
        accent_bar_color=accent_color,
    )
    card.badge_mob = badge
    card.headline_mob = head_mob
    card.subline_mob = sub_mob
    card.icon_mob = icon_badge
    return card


def vertical_caption_bar(
    text: str,
    font_size: float = SHORTS_TYPE.caption,
    bg_color: str = SURFACE,
    text_color: str = TEXT,
    border_color: str = GOLD,
    width: float = CONTENT_WIDTH,
) -> VGroup:
    """High-contrast Arabic caption bar positioned strictly above the platform UI exclusion zone."""
    validated_size = validate_arabic_font_size(font_size)
    inner_w = width - 0.56
    txt_mob = short_ar(
        text,
        size=validated_size,
        color=text_color,
        bg_color=bg_color,
        max_width=inner_w,
    )
    bar_h = min(1.22, max(0.84, txt_mob.height + 0.34))
    box = RoundedRectangle(
        width=width,
        height=bar_h,
        corner_radius=0.24,
        fill_color=bg_color,
        fill_opacity=0.95,
        stroke_color=border_color,
        stroke_width=2.0,
    )
    txt_mob.move_to(box.get_center())
    cap = VGroup(box, txt_mob)
    cap.move_to([0.0, CAPTION_CENTER_Y, 0.0])
    cap.box = box
    cap.text_mob = txt_mob
    return cap
