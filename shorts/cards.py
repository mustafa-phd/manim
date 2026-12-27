"""Parameterized Arabic RTL components, multicolor SVG icon loader, true-3D wrappers,
and vertical Shorts cards.

Root-level architecture for the `shorts/` package:
- Arabic text routes through canonical `arabic_text.ar()` (preserving baa-dot centering,
  kaf inner hamza nesting, detached hamza/dot nesting, and strict `Noto Kufi Arabic`).
- Mixed Arabic + numeric/Latin text wraps embedded LTR runs in Unicode BiDi isolates.
- Percentages route through canonical `components.badges.pct_num()` (`%` visually LEFT of digits).
- Enforces strict minimum Arabic font size >= 42pt including post-scaling effective size tracking.
- Hand-built RTL bars (`short_rtl_bar`) start at 0 on the RIGHT and grow toward 100 on the LEFT.
- Non-dimming RTL reveal animations (`ShortWriteRTL`, `ShortPopIn`) — never `Write`/`FadeIn` on Arabic.
- True-3D vertical builders wrap `components/three_d.py` (`radial_gauge_3d`, `bar_chart_3d`,
  `institutional_plaque_3d`) with multicolor `icons/` badges and vertical safe-zone sizing.
- Caption bars enforce >= 0.85 dark-indigo opacity and >= 4.5:1 WCAG 2.2 AA contrast over `#FFFFFF`.
"""
from __future__ import annotations

from collections.abc import Sequence
from functools import lru_cache
import re
import subprocess
from pathlib import Path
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
    Mobject,
    RoundedRectangle,
    SVGMobject,
    VGroup,
    VMobject,
)

from arabic_text import AR_FONT, ar as canonical_ar, load_kufi_pil_font, resolve_kufi_font_path
from components.badges import pct_num as canonical_pct_num
from components.three_d import (
    bar_chart_3d as canonical_bar_chart_3d,
    building_tower_3d as canonical_building_tower_3d,
    institutional_plaque_3d as canonical_institutional_plaque_3d,
    orbital_network_3d as canonical_orbital_network_3d,
    radial_gauge_3d as canonical_radial_gauge_3d,
)
from shorts.captions import (
    BRIGHT_FRAME_HEX,
    LRI,
    MIN_CAPTION_BACKING_OPACITY,
    PDI,
    verify_caption_bright_frame_contrast,
)
from shorts.theme import (
    BLUE,
    CAPTION_CENTER_Y,
    CAPTION_Y_MIN,
    CONTENT_WIDTH,
    CREAM,
    DARK_INDIGO,
    GOLD,
    GREEN,
    INDIGO,
    MIN_ARABIC_FONT_SIZE,
    RED,
    SAFE_CENTER_X,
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

_INLINE_LTR_RE = re.compile(
    r"(?:[$€£¥]\s*[+-]?\d[\d.,]*(?:\s*[KMBTkmbt])?|[+-]?\d[\d.,]*|[A-Za-z][A-Za-z0-9._/%+-]*)"
)


def validate_strict_noto_kufi_font(font: str | None) -> str:
    """Strictly enforce `Noto Kufi Arabic` with zero fallback to non-Kufi fonts."""
    if not isinstance(font, str) or font.strip() != AR_FONT:
        raise ValueError(
            f"Strict font requirement violated: expected {AR_FONT!r}, got {font!r}. "
            "Non-Kufi fallback fonts or empty values are forbidden."
        )
    return AR_FONT


def _resolve_installed_noto_kufi(
    search_paths: Sequence[Path] | None = None,
) -> Path:
    """Resolve an installed Noto Kufi Arabic Bold font file, rejecting any fontconfig fallback."""
    if search_paths is None:
        return Path(resolve_kufi_font_path("Bold"))

    for candidate in tuple(search_paths):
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
        "Silent fallback to any non-Kufi font is forbidden."
    )


@lru_cache(maxsize=1)
def ensure_noto_kufi_available() -> Path:
    """Verify once per process that `Noto Kufi Arabic` is installed (zero silent Pango fallback)."""
    return _resolve_installed_noto_kufi()


def load_short_kufi_pil_font(size: int, weight: str = "Bold"):
    """Load a PIL ImageFont strictly from `Noto Kufi Arabic` via `arabic_text.load_kufi_pil_font()`.

    Enforces vertical Shorts minimum size >= 42pt with zero silent fallback.
    """
    validated = int(round(validate_arabic_font_size(size)))
    ensure_noto_kufi_available()
    return load_kufi_pil_font(validated, weight=weight)


# ---------------------------------------------------------------------------
# Post-Scaling Effective Font-Size Tracking
# ---------------------------------------------------------------------------
def _attach_font_metrics(mob: Mobject, base_font_size: float) -> None:
    """Record creation font size and baseline height so post-scaling effective pt is exact."""
    mob.font_family = AR_FONT
    mob._base_font_size = float(base_font_size)
    mob._base_height = float(mob.height) if mob.height > 0 else 0.0
    mob._effective_font_size = float(base_font_size)
    mob.arabic_font_size = float(base_font_size)


def measure_effective_font_size(mob: Mobject) -> float | None:
    """Return the exact post-scaling effective font size (pt) of a text mobject."""
    base_fs = getattr(mob, "_base_font_size", None)
    base_h = getattr(mob, "_base_height", None)
    if isinstance(base_fs, (int, float)) and base_fs > 0:
        if isinstance(base_h, (int, float)) and base_h > 0 and mob.height > 0:
            eff = float(base_fs) * (float(mob.height) / float(base_h))
            return round(eff, 2)
        eff = getattr(mob, "_effective_font_size", base_fs)
        return round(float(eff), 2)
    eff = getattr(mob, "_effective_font_size", None)
    if isinstance(eff, (int, float)) and eff > 0:
        return round(float(eff), 2)
    afs = getattr(mob, "arabic_font_size", None)
    if isinstance(afs, (int, float)) and afs > 0:
        return round(float(afs), 2)
    fs = getattr(mob, "font_size", None)
    if isinstance(fs, (int, float)) and fs > 0:
        return round(float(fs), 2)
    return None


def _fit_width_updating_font(mob: Mobject, max_width: float | None) -> float:
    """Scale mob to fit max_width (if wider) and update effective font size metadata."""
    if max_width is None or mob.width <= max_width or mob.width <= 0:
        return 1.0
    factor = float(max_width) / float(mob.width)
    mob.scale(factor)
    for m in mob.get_family():
        eff = measure_effective_font_size(m)
        if eff is not None and hasattr(m, "arabic_font_size"):
            m._effective_font_size = eff
            m.arabic_font_size = eff
    return factor


def _record_contrast_pair(mob: VMobject, fg_hex: str, bg_hex: str | None) -> None:
    if bg_hex is None:
        return
    pairs = list(getattr(mob, "_contrast_pairs", []))
    pairs.append((fg_hex, bg_hex))
    mob._contrast_pairs = pairs


def _isolate_inline_ltr(text: str) -> str:
    """Wrap inline numeric/Latin tokens in LRI..PDI isolates for BiDi-safe Pango shaping."""
    if LRI in text and PDI in text:
        return text
    return _INLINE_LTR_RE.sub(lambda m: f"{LRI}{m.group(0)}{PDI}", text)


def _wrap_arabic_balanced(text: str, num_lines: int) -> str:
    """Split text into `num_lines` balanced word-wrapped lines minimizing max line length."""
    words = text.split()
    n = len(words)
    if n <= 1 or num_lines <= 1:
        return text
    if num_lines == 2:
        best_split = 1
        best_max = float("inf")
        for i in range(1, n):
            l1 = len(" ".join(words[:i]))
            l2 = len(" ".join(words[i:]))
            m = max(l1, l2)
            if m < best_max:
                best_max = m
                best_split = i
        return " ".join(words[:best_split]) + "\n" + " ".join(words[best_split:])
    if num_lines == 3 and n >= 3:
        best_pair = (1, 2)
        best_max = float("inf")
        for i in range(1, n - 1):
            l1 = len(" ".join(words[:i]))
            for j in range(i + 1, n):
                l2 = len(" ".join(words[i:j]))
                l3 = len(" ".join(words[j:]))
                m = max(l1, l2, l3)
                if m < best_max:
                    best_max = m
                    best_pair = (i, j)
        i, j = best_pair
        return "\n".join([
            " ".join(words[:i]),
            " ".join(words[i:j]),
            " ".join(words[j:]),
        ])
    return text


def _measure_single_line_or_wrap(
    prepared: str,
    validated_size: float,
    fg: str,
    allow_latin: bool,
    keep_diacritics: bool,
    max_width: float | None,
    kw: dict,
) -> MarkupText:
    """Build Arabic MarkupText via canonical `arabic_text.ar()`, wrapping into balanced lines
    automatically whenever single-line width-fit scaling would shrink effective font size < 42pt."""
    mob = canonical_ar(
        prepared,
        size=validated_size,
        color=fg,
        allow_latin=allow_latin,
        keep_diacritics=keep_diacritics,
        **kw,
    )
    if max_width is None or mob.width <= max_width or mob.width <= 0:
        return mob

    projected_pt = validated_size * (max_width / mob.width)
    if projected_pt >= MIN_ARABIC_FONT_SIZE or "\n" in prepared or len(prepared.split()) < 2:
        return mob

    # Wrap into 2, then 3 lines so glyphs stay >= 42pt without horizontal crushing
    best_mob = mob
    best_pt = projected_pt
    for n_lines in (2, 3):
        if len(prepared.split()) < n_lines:
            break
        wrapped = _wrap_arabic_balanced(prepared, n_lines)
        if "\n" not in wrapped:
            continue
        cand = canonical_ar(
            wrapped,
            size=validated_size,
            color=fg,
            allow_latin=allow_latin,
            keep_diacritics=keep_diacritics,
            **kw,
        )
        cand_pt = validated_size if cand.width <= max_width else validated_size * (max_width / cand.width)
        if cand_pt > best_pt:
            best_mob = cand
            best_pt = cand_pt
        if cand_pt >= MIN_ARABIC_FONT_SIZE:
            return cand
    return best_mob


# ---------------------------------------------------------------------------
# Arabic RTL Typography Helpers (routed through canonical arabic_text.py)
# ---------------------------------------------------------------------------
def short_ar(
    text: str,
    size: float = SHORTS_TYPE.body,
    color: str = TEXT,
    bg_color: str | None = None,
    allow_latin: bool = False,
    keep_diacritics: bool = False,
    max_width: float | None = None,
    **kw,
) -> MarkupText:
    """Create bold Noto Kufi Arabic text via canonical `arabic_text.ar()` with >= 42pt enforcement.

    Routes through `arabic_text.ar()` so detached hamza/madda nesting, anomalous dot nesting,
    initial/medial baa dot centering, and final/isolated kaf inner hamza nesting are all preserved.
    Automatically word-wraps long lines so post-scaling effective font size remains >= 42pt.
    """
    validated_size = validate_arabic_font_size(size)
    validate_strict_noto_kufi_font(kw.pop("font", AR_FONT))
    ensure_noto_kufi_available()
    fg = ensure_contrast(color, bg_color) if bg_color else color

    prepared = _isolate_inline_ltr(text) if allow_latin else text
    mob = _measure_single_line_or_wrap(
        prepared=prepared,
        validated_size=validated_size,
        fg=fg,
        allow_latin=allow_latin,
        keep_diacritics=keep_diacritics,
        max_width=max_width,
        kw=kw,
    )
    _attach_font_metrics(mob, validated_size)
    _fit_width_updating_font(mob, max_width)

    mob.fg_hex = fg
    mob.bg_hex = bg_color
    _record_contrast_pair(mob, fg, bg_color)
    return mob


def short_num(
    value_str: str,
    size: float = SHORTS_TYPE.title,
    color: str = GOLD,
    bg_color: str | None = None,
    max_width: float | None = None,
    font: str = AR_FONT,
) -> MarkupText:
    """Render bold numeric/metric string with strict Noto Kufi Arabic & WCAG AA contrast."""
    validated_size = validate_arabic_font_size(size)
    validate_strict_noto_kufi_font(font)
    ensure_noto_kufi_available()
    fg = ensure_contrast(color, bg_color) if bg_color else color
    mob = MarkupText(
        escape(str(value_str)),
        font=AR_FONT,
        weight=BOLD,
        font_size=validated_size,
        color=fg,
    )
    _attach_font_metrics(mob, validated_size)
    _fit_width_updating_font(mob, max_width)
    mob.fg_hex = fg
    mob.bg_hex = bg_color
    _record_contrast_pair(mob, fg, bg_color)
    return mob


def short_pct(
    value_str: str,
    size: float = SHORTS_TYPE.hero,
    color: str = GOLD,
    bg_color: str | None = None,
    symbol: str = "%",
    buff: float = 0.08,
    font: str = AR_FONT,
) -> VGroup:
    """Build a BiDi-immune percentage VGroup via canonical `components.badges.pct_num()`.

    `%` is explicitly placed visually LEFT of the digits (immune to BiDi reordering).
    """
    validated_size = validate_arabic_font_size(size)
    validate_strict_noto_kufi_font(font)
    ensure_noto_kufi_available()
    fg = ensure_contrast(color, bg_color) if bg_color else color
    clean_val = str(value_str).replace("%", "").replace("٪", "").strip()

    group = canonical_pct_num(clean_val, size=validated_size, color=fg)
    pct_mob, num_mob = group[0], group[1]
    _attach_font_metrics(num_mob, validated_size)
    group.pct_mobject = pct_mob
    group.num_mobject = num_mob
    _attach_font_metrics(group, validated_size)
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

    def __init__(self, mob: VMobject, shift=None, scale: float | None = None, **kw):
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


def short_pop_in(mob: VMobject, shift=None, scale: float | None = None, **kw) -> ShortPopIn:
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


def discover_icon_path(name_or_path: str, pack: str | None = "fa_pro/duotone") -> Path:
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
    pack: str | None = "fa_pro/duotone",
    primary_color: str = GOLD,
    secondary_color: str = BLUE,
    height: float = 0.78,
    badge_bg: str | None = SURFACE_ELEVATED,
    badge_border: str | None = None,
) -> VGroup:
    """Load a bundled SVG icon with genuine multicolor styling (never flat single-color)."""
    svg_path = discover_icon_path(name_or_path, pack=pack)
    svg = SVGMobject(str(svg_path))
    svg.set_stroke(width=0)

    subs = list(svg.submobjects)
    used_colors: list[str] = []
    if len(subs) >= 2:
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
        accent_dot.move_to(
            outer.get_corner(UP + RIGHT) + LEFT * (height * 0.22) + DOWN * (height * 0.22)
        )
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
# True-3D Vertical Shorts Visual Components (via components/three_d.py)
# ---------------------------------------------------------------------------
def _tag_3d_text_metrics(mob: Mobject, fallback_size: float = MIN_ARABIC_FONT_SIZE) -> None:
    """Attach font-family and baseline height metrics to text descendants of 3D builders."""
    for m in mob.get_family():
        if isinstance(m, MarkupText) or hasattr(m, "font"):
            fs = getattr(m, "font_size", fallback_size)
            if not isinstance(fs, (int, float)) or fs <= 0:
                fs = fallback_size
            _attach_font_metrics(m, max(float(fs), float(MIN_ARABIC_FONT_SIZE)))


def vertical_3d_metric_gauge(
    label: str,
    fraction: float = 0.94,
    center_label: str | None = "94",
    caption: str = "",
    accent_color: str = GOLD,
    secondary_color: str = BLUE,
    icon_name: str = "coins",
    icon_pack: str = "fa_pro/duotone",
    bg_color: str = SURFACE,
    width: float = CONTENT_WIDTH,
    tilt_deg: tuple[float, float] = (14.0, -16.0),
    outer_radius: float = 0.96,
    inner_radius: float = 0.64,
    allow_latin: bool = False,
) -> VGroup:
    """True-3D radial gauge card wrapping `components.three_d.radial_gauge_3d` + multicolor icon."""
    inner_w = width - 0.64
    icon_badge = load_multicolor_icon(
        icon_name,
        pack=icon_pack,
        primary_color=accent_color,
        secondary_color=secondary_color,
        height=0.48,
        badge_bg=SURFACE_ELEVATED,
    )
    lbl_mob = short_ar(
        label,
        size=SHORTS_TYPE.body,
        color=CREAM,
        bg_color=bg_color,
        allow_latin=allow_latin,
        max_width=inner_w - 1.05,
    )
    header_row = VGroup(icon_badge, lbl_mob).arrange(RIGHT, buff=0.22)

    gauge_3d = canonical_radial_gauge_3d(
        fraction=fraction,
        outer_radius=outer_radius,
        inner_radius=inner_radius,
        depth=0.28,
        color=accent_color,
        track_color=SURFACE_ALT,
        center_label=center_label,
        subtitle=None,
        label_size=50,
        resolution=(8, 28),
        clockwise=True,
        tilt_deg=tilt_deg,
    )
    # Prevent inverted Surface normals in ThreeDCamera from shading the gold 3D arc black
    gauge_3d.arc.set_shade_in_3d(False)
    gauge_3d.arc.set_stroke(color=CREAM, width=0.45, opacity=0.35)
    gauge_3d.track.set_shade_in_3d(False)
    gauge_3d.core.set_shade_in_3d(False)
    _tag_3d_text_metrics(gauge_3d, fallback_size=50)
    gauge_3d.is_three_d = True
    gauge_3d.three_d_source = "components.three_d.radial_gauge_3d"

    items: list[Mobject] = [header_row, gauge_3d]
    cap_mob = None
    if caption:
        cap_mob = short_ar(
            caption,
            size=SHORTS_TYPE.caption,
            color=TEXT_MUTED,
            bg_color=bg_color,
            allow_latin=allow_latin,
            max_width=inner_w,
        )
        items.append(cap_mob)

    content = VGroup(*items).arrange(DOWN, buff=0.18)
    card = _card_shell(
        content,
        width=width,
        pad_y=0.24,
        bg_color=bg_color,
        border_color=secondary_color,
        accent_bar_color=accent_color,
    )
    # Push card shell behind 3D geometry in Z so 3D Surfaces/Prisms render cleanly in front
    card.shell.shift([0.0, 0.0, -0.60])
    gauge_3d.shift([0.0, 0.0, 0.35])
    gauge_3d.set_z_index(10)
    card.is_three_d = True
    card.three_d_source = "components.three_d.radial_gauge_3d"
    card.gauge_3d = gauge_3d
    card.icon_mob = icon_badge
    card.label_mob = lbl_mob
    card.caption_mob = cap_mob
    return card


def vertical_3d_bar_chart(
    title: str,
    values: Sequence[float | str],
    labels: Sequence[str] | None = None,
    colors: Sequence[str] | None = None,
    is_percent: bool = False,
    accent_color: str = GOLD,
    secondary_color: str = BLUE,
    icon_name: str = "chart-column",
    icon_pack: str = "fa_pro/duotone",
    bg_color: str = SURFACE,
    width: float = CONTENT_WIDTH,
    tilt_deg: tuple[float, float] = (12.0, -14.0),
) -> VGroup:
    """True-3D RTL column chart card wrapping `components.three_d.bar_chart_3d`."""
    inner_w = width - 0.72
    icon_badge = load_multicolor_icon(
        icon_name,
        pack=icon_pack,
        primary_color=accent_color,
        secondary_color=secondary_color,
        height=0.52,
        badge_bg=SURFACE_ELEVATED,
    )
    title_mob = short_ar(
        title,
        size=SHORTS_TYPE.body,
        color=TEXT,
        bg_color=bg_color,
        max_width=inner_w - 1.15,
    )
    header_row = VGroup(icon_badge, title_mob).arrange(RIGHT, buff=0.24)

    chart_3d = canonical_bar_chart_3d(
        values=list(values),
        labels=list(labels) if labels else None,
        colors=list(colors) if colors else [GOLD, BLUE, GREEN],
        bar_width=0.68,
        bar_depth=0.52,
        max_height=2.05,
        spacing=0.62,
        is_percent=is_percent,
        rtl=True,
        base_color=SURFACE_ALT,
        label_size=46,
        value_size=46,
        tilt_deg=tilt_deg,
    )
    _tag_3d_text_metrics(chart_3d, fallback_size=46)
    if chart_3d.width > inner_w:
        _fit_width_updating_font(chart_3d, inner_w)
    chart_3d.is_three_d = True
    chart_3d.three_d_source = "components.three_d.bar_chart_3d"

    content = VGroup(header_row, chart_3d).arrange(DOWN, buff=0.22)
    card = _card_shell(
        content,
        width=width,
        pad_y=0.28,
        bg_color=bg_color,
        border_color=accent_color,
        accent_bar_color=accent_color,
    )
    card.shell.shift([0.0, 0.0, -0.60])
    chart_3d.shift([0.0, 0.0, 0.35])
    chart_3d.set_z_index(10)
    card.is_three_d = True
    card.three_d_source = "components.three_d.bar_chart_3d"
    card.chart_3d = chart_3d
    card.title_mob = title_mob
    card.icon_mob = icon_badge
    return card


def vertical_3d_plaque(
    title: str,
    subtitle: str | None = None,
    value_text: str | None = None,
    is_percent: bool = False,
    icon_name: str | None = "landmark",
    accent_color: str = GOLD,
    width: float = CONTENT_WIDTH,
    height: float = 2.65,
    tilt_deg: tuple[float, float] = (10.0, -12.0),
) -> VGroup:
    """True-3D institutional plaque wrapping `components.three_d.institutional_plaque_3d`."""
    plaque = canonical_institutional_plaque_3d(
        title=title,
        subtitle=subtitle,
        value_text=value_text,
        is_percent=is_percent,
        icon_name=icon_name,
        width=min(width - 0.35, 6.2),
        height=height,
        depth=0.34,
        accent=accent_color,
        body_color=SURFACE,
        title_size=48,
        subtitle_size=44,
        value_size=62,
        tilt_deg=tilt_deg,
    )
    _tag_3d_text_metrics(plaque, fallback_size=44)
    if plaque.width > width:
        _fit_width_updating_font(plaque, width)
    plaque.is_three_d = True
    plaque.three_d_source = "components.three_d.institutional_plaque_3d"
    return plaque


def vertical_3d_orbital_network(
    title: str,
    center_label: str,
    node_labels: Sequence[str],
    caption: str = "",
    center_icon: str | None = "cloud",
    node_icons: Sequence[str | None] | None = None,
    accent_color: str = GOLD,
    secondary_color: str = BLUE,
    node_colors: Sequence[str] | None = None,
    icon_name: str = "globe",
    icon_pack: str = "fa_pro/duotone",
    bg_color: str = SURFACE,
    width: float = CONTENT_WIDTH,
    orbit_radius: float = 1.52,
    ring_tilt_deg: float = 68.0,
    allow_latin: bool = False,
) -> VGroup:
    """True-3D orbital network card wrapping `components.three_d.orbital_network_3d`."""
    inner_w = width - 0.50
    icon_badge = load_multicolor_icon(
        icon_name,
        pack=icon_pack,
        primary_color=accent_color,
        secondary_color=secondary_color,
        height=0.36,
        badge_bg=SURFACE_ELEVATED,
    )
    title_mob = short_ar(
        title,
        size=SHORTS_TYPE.caption,
        color=CREAM,
        bg_color=bg_color,
        allow_latin=allow_latin,
        max_width=inner_w - 0.72,
    )
    header_row = VGroup(icon_badge, title_mob).arrange(RIGHT, buff=0.14)

    net_3d = canonical_orbital_network_3d(
        center_label=center_label,
        node_labels=list(node_labels),
        orbit_radius=orbit_radius,
        center_radius=0.30,
        node_radius=0.16,
        center_color=INDIGO,
        node_colors=list(node_colors) if node_colors else [GOLD, BLUE, GREEN],
        center_icon=center_icon,
        node_icons=list(node_icons) if node_icons else None,
        ring_tilt_deg=ring_tilt_deg,
        label_size=44,
    )
    # Keep 3D spheres/torus brightly lit inside ThreeDCamera without dark back-face normals
    net_3d.hub.set_shade_in_3d(False)
    net_3d.orbit_ring.set_shade_in_3d(False)
    for node in net_3d.nodes:
        node.set_shade_in_3d(False)
    _tag_3d_text_metrics(net_3d, fallback_size=44)
    if net_3d.width > inner_w:
        _fit_width_updating_font(net_3d, inner_w)
    net_3d.is_three_d = True
    net_3d.three_d_source = "components.three_d.orbital_network_3d"

    items: list[Mobject] = [header_row, net_3d]
    cap_mob = None
    if caption:
        cap_mob = short_ar(
            caption,
            size=SHORTS_TYPE.caption,
            color=TEXT_MUTED,
            bg_color=bg_color,
            allow_latin=allow_latin,
            max_width=inner_w,
        )
        items.append(cap_mob)

    buff = 0.28
    pad_y = 0.30
    content = VGroup(*items).arrange(DOWN, buff=buff)
    if content.height + 2.0 * pad_y > 5.55:
        buff = 0.10
        pad_y = 0.14
        content = VGroup(*items).arrange(DOWN, buff=buff)
    card = _card_shell(
        content,
        width=width,
        pad_y=pad_y,
        bg_color=bg_color,
        border_color=secondary_color,
        accent_bar_color=accent_color,
    )
    card.shell.shift([0.0, 0.0, -0.60])
    net_3d.shift([0.0, 0.0, 0.35])
    net_3d.set_z_index(10)
    card.is_three_d = True
    card.three_d_source = "components.three_d.orbital_network_3d"
    card.network_3d = net_3d
    card.title_mob = title_mob
    card.icon_mob = icon_badge
    card.caption_mob = cap_mob
    return card


def vertical_3d_tower_stack(
    title: str,
    tower_label: str,
    floors: int = 4,
    caption: str = "",
    accent_color: str = GOLD,
    secondary_color: str = BLUE,
    icon_name: str = "landmark",
    tower_icon: str | None = "building-columns",
    icon_pack: str = "fa_pro/duotone",
    bg_color: str = SURFACE,
    width: float = CONTENT_WIDTH,
    tilt_deg: tuple[float, float] = (10.0, -14.0),
    allow_latin: bool = False,
) -> VGroup:
    """True-3D architectural institutional tower card wrapping `components.three_d.building_tower_3d`."""
    inner_w = width - 0.50
    icon_badge = load_multicolor_icon(
        icon_name,
        pack=icon_pack,
        primary_color=accent_color,
        secondary_color=secondary_color,
        height=0.36,
        badge_bg=SURFACE_ELEVATED,
    )
    title_mob = short_ar(
        title,
        size=SHORTS_TYPE.caption,
        color=CREAM,
        bg_color=bg_color,
        allow_latin=allow_latin,
        max_width=inner_w - 0.72,
    )
    header_row = VGroup(icon_badge, title_mob).arrange(RIGHT, buff=0.14)

    floor_h = min(0.20, 0.80 / max(1, int(floors)))
    tower_3d = canonical_building_tower_3d(
        label=tower_label,
        floors=floors,
        width=1.28,
        depth=0.86,
        floor_height=floor_h,
        accent=accent_color,
        body_color=SURFACE_ELEVATED,
        icon_name=tower_icon,
        label_size=44,
        tilt_deg=tilt_deg,
    )
    # Keep 3D architectural tiers and gold cornice bands vivid inside ThreeDCamera
    tower_3d.podium.set_shade_in_3d(False)
    tower_3d.crown.set_shade_in_3d(False)
    for tier in tower_3d.tiers:
        for part in tier.get_family():
            if hasattr(part, "set_shade_in_3d"):
                part.set_shade_in_3d(False)
    _tag_3d_text_metrics(tower_3d, fallback_size=44)
    if tower_3d.width > inner_w:
        _fit_width_updating_font(tower_3d, inner_w)
    tower_3d.is_three_d = True
    tower_3d.three_d_source = "components.three_d.building_tower_3d"

    items: list[Mobject] = [header_row, tower_3d]
    cap_mob = None
    if caption:
        cap_mob = short_ar(
            caption,
            size=SHORTS_TYPE.caption,
            color=TEXT_MUTED,
            bg_color=bg_color,
            allow_latin=allow_latin,
            max_width=inner_w,
        )
        items.append(cap_mob)

    buff = 0.24
    pad_y = 0.30
    content = VGroup(*items).arrange(DOWN, buff=buff)
    if content.height + 2.0 * pad_y > 5.55:
        buff = 0.10
        pad_y = 0.14
        content = VGroup(*items).arrange(DOWN, buff=buff)
    card = _card_shell(
        content,
        width=width,
        pad_y=pad_y,
        bg_color=bg_color,
        border_color=accent_color,
        accent_bar_color=accent_color,
    )
    card.shell.shift([0.0, 0.0, -0.60])
    tower_3d.shift([0.0, 0.0, 0.35])
    tower_3d.set_z_index(10)
    card.is_three_d = True
    card.three_d_source = "components.three_d.building_tower_3d"
    card.tower_3d = tower_3d
    card.title_mob = title_mob
    card.icon_mob = icon_badge
    card.caption_mob = cap_mob
    return card


# ---------------------------------------------------------------------------
# Parameterized Vertical Shorts Cards (Relational Layout Only)
# ---------------------------------------------------------------------------
def _card_shell(
    content: VGroup,
    width: float = CONTENT_WIDTH,
    pad_y: float = 0.36,
    bg_color: str = SURFACE,
    border_color: str = INDIGO,
    accent_bar_color: str | None = GOLD,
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
    card.move_to([SAFE_CENTER_X, 0.0, 0.0])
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
    allow_latin: bool = False,
) -> VGroup:
    """First-second attention hook touching the viewer's pocket/transaction with gold hero focal point."""
    inner_w = width - 0.64
    icon_badge = load_multicolor_icon(
        icon_name,
        pack=icon_pack,
        primary_color=accent_color,
        secondary_color=secondary_color,
        height=0.56,
        badge_bg=SURFACE_ELEVATED,
    )
    q_mob = short_ar(
        question,
        size=SHORTS_TYPE.subtitle,
        color=accent_color,
        bg_color=bg_color,
        allow_latin=allow_latin,
        max_width=inner_w,
    )
    sub_mob = short_ar(
        subline,
        size=SHORTS_TYPE.body,
        color=CREAM,
        bg_color=bg_color,
        allow_latin=allow_latin,
        max_width=inner_w,
    )
    rule = Line(
        LEFT * (inner_w * 0.32),
        RIGHT * (inner_w * 0.32),
        color=accent_color,
        stroke_width=3.0,
    )

    content = VGroup(icon_badge, q_mob, rule, sub_mob).arrange(DOWN, buff=0.18)
    card = _card_shell(
        content,
        width=width,
        pad_y=0.26,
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
    inner_w = width - 0.78
    icon_badge = load_multicolor_icon(
        icon_name,
        pack=icon_pack,
        primary_color=accent_color,
        secondary_color=secondary_color,
        height=0.58,
        badge_bg=SURFACE_ELEVATED,
    )
    lbl_mob = short_ar(
        label,
        size=SHORTS_TYPE.body,
        color=CREAM,
        bg_color=bg_color,
        max_width=inner_w - 1.15,
    )
    header_row = VGroup(icon_badge, lbl_mob).arrange(RIGHT, buff=0.26)

    if is_percent:
        stat_mob = short_pct(value_str, size=SHORTS_TYPE.hero, color=accent_color, bg_color=bg_color)
    else:
        stat_mob = short_num(value_str, size=SHORTS_TYPE.hero, color=accent_color, bg_color=bg_color)
    _fit_width_updating_font(stat_mob, inner_w)

    bar_mob = short_rtl_bar(
        percent=percent_fill,
        width=inner_w,
        height=0.32,
        fill_color=accent_color,
        track_color=SURFACE_ALT,
    )

    items: list[Mobject] = [header_row, stat_mob, bar_mob]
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

    content = VGroup(*items).arrange(DOWN, buff=0.20)
    card = _card_shell(
        content,
        width=width,
        pad_y=0.28,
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
    inner_w = width - 0.60
    col_w = (inner_w - 0.22) / 2.0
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
            height=0.46,
            badge_bg=SURFACE,
        )
        lbl_m = short_ar(
            lbl,
            size=SHORTS_TYPE.body,
            color=CREAM,
            bg_color=SURFACE_ALT,
            max_width=col_w - 0.26,
        )
        val_m = short_ar(
            val,
            size=SHORTS_TYPE.subtitle,
            color=accent,
            bg_color=SURFACE_ALT,
            allow_latin=True,
            max_width=col_w - 0.24,
        )
        inner = VGroup(ic, lbl_m, val_m).arrange(DOWN, buff=0.14)
        box = RoundedRectangle(
            width=col_w,
            height=max(2.15, inner.height + 0.36),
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

    target_h = max(right_tile[0].height, left_tile[0].height)
    right_tile[0].stretch_to_fit_height(target_h)
    left_tile[0].stretch_to_fit_height(target_h)
    right_tile[1].move_to(right_tile[0].get_center())
    left_tile[1].move_to(left_tile[0].get_center())

    cols = VGroup(left_tile, right_tile).arrange(RIGHT, buff=0.22)
    content = VGroup(title_mob, cols).arrange(DOWN, buff=0.22)

    card = _card_shell(
        content,
        width=width,
        pad_y=0.28,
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
    subline: str = "",
    badge_text: str = "الفيديو الكامل",
    accent_color: str = GOLD,
    secondary_color: str = BLUE,
    icon_name: str = "circle-play",
    icon_pack: str = "fa_pro/duotone",
    bg_color: str = SURFACE,
    width: float = CONTENT_WIDTH,
) -> VGroup:
    """Long-video bridge CTA card pointing viewers directly to the full video (no generic 'end')."""
    inner_w = width - 0.64
    badge_txt = short_ar(
        badge_text,
        size=SHORTS_TYPE.caption,
        color=SURFACE,
        bg_color=accent_color,
        max_width=inner_w * 0.62,
    )
    badge_pill = RoundedRectangle(
        width=badge_txt.width + 0.44,
        height=badge_txt.height + 0.20,
        corner_radius=0.24,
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
        height=0.48,
        badge_bg=SURFACE_ELEVATED,
    )
    top_row = VGroup(icon_badge, badge).arrange(RIGHT, buff=0.22)

    head_mob = short_ar(
        headline,
        size=SHORTS_TYPE.body,
        color=TEXT,
        bg_color=bg_color,
        max_width=inner_w,
    )
    items: list[Mobject] = [top_row, head_mob]
    sub_mob = None
    if subline:
        sub_mob = short_ar(
            subline,
            size=SHORTS_TYPE.caption,
            color=CREAM,
            bg_color=bg_color,
            max_width=inner_w,
        )
        items.append(sub_mob)
    content = VGroup(*items).arrange(DOWN, buff=0.14)
    card = _card_shell(
        content,
        width=width,
        pad_y=0.20,
        bg_color=bg_color,
        border_color=accent_color,
        accent_bar_color=accent_color,
    )
    card.badge_mob = badge
    card.headline_mob = head_mob
    card.subline_mob = sub_mob
    card.icon_mob = icon_badge
    return card


def vertical_loop_bridge_card(
    bridge_phrase: str,
    hook_echo: str,
    long_form_cta: str = "التفاصيل الكاملة بالرابط",
    accent_color: str = GOLD,
    secondary_color: str = BLUE,
    icon_name: str = "arrows-rotate",
    icon_pack: str = "fa_pro/duotone",
    bg_color: str = SURFACE,
    width: float = CONTENT_WIDTH,
) -> VGroup:
    """Seamless end-to-start loop-bridge card morphing the closing beat back into Frame 1.

    Designed for >= 85-100%+ loopable APV: uses an open-loop Arabic bridge phrase leading
    syntactically into the Frame-1 hook question with zero premature end-signals.
    """
    inner_w = width - 0.38
    icon_badge = load_multicolor_icon(
        icon_name,
        pack=icon_pack,
        primary_color=accent_color,
        secondary_color=secondary_color,
        height=0.34,
        badge_bg=SURFACE_ELEVATED,
    )
    cta_txt = short_ar(
        long_form_cta,
        size=SHORTS_TYPE.caption,
        color=SURFACE,
        bg_color=accent_color,
        max_width=inner_w - 0.68,
    )
    cta_pill = RoundedRectangle(
        width=min(inner_w - 0.56, cta_txt.width + 0.24),
        height=cta_txt.height + 0.12,
        corner_radius=0.18,
        fill_color=accent_color,
        fill_opacity=1.0,
        stroke_width=0,
    )
    cta_txt.move_to(cta_pill.get_center())
    cta_badge = VGroup(cta_pill, cta_txt)

    top_row = VGroup(icon_badge, cta_badge).arrange(RIGHT, buff=0.12)
    bridge_mob = short_ar(
        bridge_phrase,
        size=SHORTS_TYPE.body,
        color=CREAM,
        bg_color=bg_color,
        allow_latin=True,
        max_width=inner_w,
    )
    rule = Line(
        LEFT * (inner_w * 0.26),
        RIGHT * (inner_w * 0.26),
        color=accent_color,
        stroke_width=2.4,
    )
    echo_mob = short_ar(
        hook_echo,
        size=SHORTS_TYPE.body,
        color=accent_color,
        bg_color=bg_color,
        allow_latin=True,
        max_width=inner_w,
    )

    content = VGroup(top_row, bridge_mob, rule, echo_mob).arrange(DOWN, buff=0.06)
    card = _card_shell(
        content,
        width=width,
        pad_y=0.12,
        bg_color=bg_color,
        border_color=accent_color,
        accent_bar_color=accent_color,
    )
    card.bridge_mob = bridge_mob
    card.echo_mob = echo_mob
    card.cta_badge = cta_badge
    card.icon_mob = icon_badge
    card.is_loop_bridge = True
    return card


def vertical_caption_bar(
    text: str,
    font_size: float = SHORTS_TYPE.caption,
    bg_color: str = DARK_INDIGO,
    text_color: str = TEXT,
    border_color: str = GOLD,
    width: float = CONTENT_WIDTH,
    backing_opacity: float = 0.94,
    allow_latin: bool = False,
) -> VGroup:
    """High-contrast Arabic caption bar strictly above the >= 35% platform UI exclusion zone.

    Enforces >= 0.85 backing opacity and >= 4.5:1 WCAG 2.2 AA contrast even when alpha-composited
    over a pure white bright frame (#FFFFFF).
    """
    validated_size = validate_arabic_font_size(font_size)
    if backing_opacity < MIN_CAPTION_BACKING_OPACITY:
        raise ValueError(
            f"Caption backing_opacity {backing_opacity:.2f} < minimum {MIN_CAPTION_BACKING_OPACITY:.2f}."
        )
    bf_report = verify_caption_bright_frame_contrast(
        text_hex=text_color,
        backing_hex=bg_color,
        backing_opacity=backing_opacity,
        bright_frame_hex=BRIGHT_FRAME_HEX,
    )
    if not bf_report["ok"]:
        text_color = ensure_contrast(text_color, bf_report["effective_bg"])
        bf_report = verify_caption_bright_frame_contrast(
            text_hex=text_color,
            backing_hex=bg_color,
            backing_opacity=backing_opacity,
            bright_frame_hex=BRIGHT_FRAME_HEX,
        )
        if not bf_report["ok"]:
            raise ValueError(
                f"Caption bright-frame contrast {bf_report['contrast_ratio']:.2f}:1 < 4.5:1 over #FFFFFF."
            )

    inner_w = width - 0.44
    txt_mob = short_ar(
        text,
        size=validated_size,
        color=text_color,
        bg_color=bf_report["effective_bg"],
        allow_latin=allow_latin,
        max_width=inner_w,
    )
    bar_h = min(1.88, max(0.90, txt_mob.height + 0.40))
    box = RoundedRectangle(
        width=width,
        height=bar_h,
        corner_radius=0.24,
        fill_color=bg_color,
        fill_opacity=backing_opacity,
        stroke_color=border_color,
        stroke_width=2.2,
    )
    txt_mob.move_to(box.get_center() + UP * 0.03)
    cap = VGroup(box, txt_mob)
    cap.move_to([SAFE_CENTER_X, CAPTION_CENTER_Y, 0.0])
    if cap.get_bottom()[1] < CAPTION_Y_MIN:
        cap.shift(UP * (CAPTION_Y_MIN - cap.get_bottom()[1]))
    cap.box = box
    cap.text_mob = txt_mob
    cap.backing_opacity = backing_opacity
    cap.bright_frame_contrast = bf_report
    return cap
