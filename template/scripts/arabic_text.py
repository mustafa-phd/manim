"""Arabic helpers for Manim Community >= 0.21.

Copy next to the scene file:  from arabic_text import ar, write_rtl
"""
import re
from xml.sax.saxutils import escape

from manim import BOLD, WHITE, MarkupText, VGroup, Write

AR_FONT = "Noto Kufi Arabic"
_LATIN = re.compile(r"[A-Za-z0-9]")


def ar(text, size=36, color=WHITE, allow_latin=False, **kw):
    """Arabic label, bold Noto Kufi Arabic.

    Built with MarkupText because Text() silently renders EMPTY (0 glyphs) when the
    string holds a lam+alef sequence (لا، الله، جلال، مثلا ...). Raises instead of
    returning an empty mobject. Latin letters/digits go in a separate mobject.

    allow_latin=True permits Latin letters/digits inside the string, but only for short
    inline terms: mixed-direction text can reorder unexpectedly (BiDi). When you must
    mix, wrap the Latin run in Unicode isolates (U+2066 LRI ... U+2069 PDI) or keep it
    a separate object. The text is XML-escaped before MarkupText (&, <, > are safe).
    """
    if not allow_latin and _LATIN.search(text):
        raise ValueError(f"Latin letters/digits in Arabic text {text!r}: use a separate mobject")
    mob = MarkupText(escape(text), font=AR_FONT, weight=BOLD, font_size=size, color=color, **kw)
    if len(mob) == 0 or mob.width == 0:
        raise ValueError(f"Arabic text rendered empty: {text!r}")
    mob.source_text = text   # readable label for layout_lint reports
    return mob


def _lines(mob):
    """Group a text mobject's glyph submobjects by line, top to bottom.

    Glyphs on one line share a centre y (within half a glyph height). Returns a list
    of lines, each a list of glyphs in visual left-to-right order.
    """
    subs = list(mob.submobjects)
    if not subs:
        return []
    h = max((s.height for s in subs if s.height > 0), default=0.1)
    tol = max(h * 0.5, 0.05)
    lines = []
    for s in subs:
        y = s.get_center()[1]
        for line in lines:
            if abs(line[0] - y) <= tol:
                line[1].append(s)
                break
        else:
            lines.append([y, [s]])
    lines.sort(key=lambda ly: -ly[0])  # top line first (largest y)
    return [line[1] for line in lines]


class WriteRTL(Write):
    """Border-then-fill reveal that runs right to left.

    Manim stores Arabic glyphs in visual left-to-right order, so the animation runs over
    the reversed glyph list. Glyphs are reversed WITHIN each line (right to left) while
    lines stay top to bottom; reversing the whole mobject at once would write a
    multi-line string from the bottom line upward. Afterwards the scene holds the
    original mobject again.
    """

    def __init__(self, mob, **kw):
        self._src = mob
        lines = _lines(mob)
        ordered = [g for line in lines for g in reversed(line)] if lines else list(reversed(mob.submobjects))
        super().__init__(VGroup(*ordered), **kw)

    def clean_up_from_scene(self, scene):
        super().clean_up_from_scene(scene)
        scene.add(self._src)


def write_rtl(mob, **kw):
    """self.play(write_rtl(label, run_time=1.2))"""
    return WriteRTL(mob, **kw)
