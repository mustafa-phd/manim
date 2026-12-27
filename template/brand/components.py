"""Reusable, lint-clean components. Every one positions itself inside the safe area and uses theme tokens.

    from components import title_card, lower_third, callout, big_number, chip, caption_box, logo_corner

All text is built with arabic_text.ar() (never Text()); reveal it with reveal_rtl() or pop_in().
"""
from functools import partial

from manim import (BOLD, DOWN, LEFT, ORIGIN, RIGHT, UP, DecimalNumber, Rectangle, RoundedRectangle, Text, VGroup)

from arabic_text import AR_FONT, ar
from theme import C, SP, safe_bounds, size


def _fit(mob, max_width):
    if mob.width > max_width:
        mob.scale_to_fit_width(max_width)
    return mob


def title_card(title, subtitle=None):
    """Centred title (+ optional muted subtitle), scaled to fit the title-safe width."""
    x0, x1, _, _ = safe_bounds()
    parts = [ar(title, size().h1)]
    if subtitle:
        parts.append(ar(subtitle, size().body, color=C.TEXT_MUTED))
    g = VGroup(*parts).arrange(DOWN, buff=SP.md)
    return _fit(g, (x1 - x0) * 0.92).move_to([(x0 + x1) / 2, 0, 0])


def lower_third(name, role=None):
    """Accent bar + name (+ role), anchored bottom-left inside the title-safe area."""
    x0, _, y0, _ = safe_bounds()
    texts = VGroup(*([ar(name, size().h2)] + ([ar(role, size().caption, color=C.TEXT_MUTED)] if role else []))).arrange(DOWN, aligned_edge=RIGHT, buff=SP.xs)
    bar = Rectangle(width=0.08, height=texts.height + SP.sm, fill_color=C.ACCENT, fill_opacity=1, stroke_width=0)
    g = VGroup(texts, bar).arrange(RIGHT, buff=SP.sm)
    g.move_to([0, 0, 0]).align_to([x0 + SP.md, 0, 0], LEFT).align_to([0, y0 + SP.lg, 0], DOWN)
    return g


def wrap_balanced(text):
    """Split a phrase into two balanced lines at a space (never inside a word)."""
    words = text.split()
    if len(words) < 2:
        return text
    k = min(range(1, len(words)), key=lambda i: abs(len(" ".join(words[:i])) - len(" ".join(words[i:]))))
    return " ".join(words[:k]) + "\n" + " ".join(words[k:])


def callout(text, color=None, width=None):
    """Rounded panel with a coloured border around one short Arabic phrase (wraps to two lines if wider than `width`)."""
    color = color or C.ACCENT
    t = ar(text, size().body)
    if width and t.width > width - SP.lg:
        t = ar(wrap_balanced(text), size().body)
        _fit(t, width - SP.lg)
    box = RoundedRectangle(corner_radius=0.2, width=t.width + SP.lg, height=t.height + SP.md,
                           stroke_color=color, stroke_width=3, fill_color=C.SURFACE, fill_opacity=0.95)
    return VGroup(box, t.move_to(box))


def big_number(value, label, decimals=0, suffix=""):
    """(group, counter): a large counter with a label under it. Animate with ChangeDecimalToValue(counter, v).
    Digits use Text (no LaTeX); `suffix` (e.g. '%') is a separate object, Arabic stays in the label."""
    mk = partial(Text, font=AR_FONT, weight=BOLD)
    counter = DecimalNumber(value, num_decimal_places=decimals, mob_class=mk, font_size=size().display, color=C.TEXT,
                            edge_to_fix=ORIGIN)   # grows around its centre: stays centred over the label
    row = VGroup(counter)
    if suffix:
        row.add(Text(suffix, font=AR_FONT, weight=BOLD, font_size=size().h1, color=C.ACCENT))
        row.arrange(RIGHT, buff=SP.sm, aligned_edge=DOWN)
    lab = ar(label, size().body, color=C.TEXT_MUTED)
    return VGroup(row, lab).arrange(DOWN, buff=SP.md), counter


def chip(text):
    """Small pill label (section name) anchored top-right inside the title-safe area."""
    _, x1, _, y1 = safe_bounds()
    t = ar(text, size().caption)
    pill = RoundedRectangle(corner_radius=0.18, width=t.width + SP.md, height=t.height + SP.sm,
                            stroke_color=C.ACCENT, stroke_width=2, fill_color=C.SURFACE, fill_opacity=0.9)
    g = VGroup(pill, t.move_to(pill))
    return g.move_to([0, 0, 0]).align_to([x1 - SP.sm, 0, 0], RIGHT).align_to([0, y1 - SP.sm, 0], UP)


def caption_box(lines, text_size=None):
    """Burned-in caption: 1-2 lines of white text on a dark panel at the lower edge of the safe area."""
    x0, x1, y0, _ = safe_bounds()
    t = VGroup(*[ar(l, text_size or size().body) for l in lines]).arrange(DOWN, buff=SP.xs)
    _fit(t, (x1 - x0) - SP.lg)
    panel = Rectangle(width=t.width + SP.md, height=t.height + SP.sm, stroke_width=0, fill_color=C.SURFACE, fill_opacity=0.88)
    g = VGroup(panel, t.move_to(panel))
    return g.move_to([(x0 + x1) / 2, y0 + g.height / 2 + SP.xs, 0])


def logo_corner(logo, height=0.7):
    """Persistent logo, top-left inside the title-safe area. Pass a transparent SVGMobject/ImageMobject."""
    x0, _, _, y1 = safe_bounds()
    logo.scale_to_fit_height(height)
    logo.lint_ignore = True     # brand mark: exempt from overlap/count checks
    return logo.move_to([0, 0, 0]).align_to([x0 + SP.sm, 0, 0], LEFT).align_to([0, y1 - SP.sm, 0], UP)
