"""Chapter 13 (S102-S110, GTMI 2025) — HeliumB 2026-12-26:
the repeated gauge template is retired. One grammar per shot:
S102 gauge recall (the chapter's only gauge), S103 horizontal
bar, S104 ring, S105 100-dot waffle, S106 the average equation,
S107 ranked bars, S108 proportional columns. The core-systems
axis dropped by the old template is restored in S102, S106
and S107. Geometry stays mathematically proportional to the
exact values (services 63.88, core 60.48, enablers 36.31,
engagement 25.04, overall 46.42; Saudi 99.64, Jordan 91.40),
while displayed numbers match the rounded narration
(64/60/36/25, overall 46.4, فوگ 99.5, فوگ 91); S106 carries
the note «الكلية محسوبة قبل التقريب» (helium4-E)."""
import math

from manim import (DOWN, LEFT, RIGHT, UP, Arc, Circle, DashedVMobject, Dot, Group, Line,
                   Rectangle, RoundedRectangle, Scene, VGroup)

from arabic_text import shift_glyph_subpath
from common import CORAL, GOLD, GREEN, SKY, TEAL, VIOLET, headline, icon, rtl_row
from shots11_data import (CREAM, big, bignum, cine, fit, gauge,
                          photo_card, plate, side_plate)



# ------------------------------------------------ varied grammars
def hbar(value, color, centre, width=8.6, height=0.66, scale=True):
    """RTL horizontal bar: 0 at the right edge, 100 at the left,
    fill width exactly value/100 of the track. Returns
    (group, fill, fill_final) for cine sweep steps."""
    cx, cy = centre
    track = Rectangle(width=width, height=height, fill_color="#241447",
                      fill_opacity=0.94, stroke_color="#5A4A8A",
                      stroke_width=2).move_to([cx, cy, 0])
    fill_final = Rectangle(width=width * value / 100.0, height=height,
                           fill_color=color, fill_opacity=1,
                           stroke_width=0)
    fill_final.align_to(track, RIGHT).set_y(cy)
    fill = Rectangle(width=0.03, height=height, fill_color=color,
                     fill_opacity=1, stroke_width=0)
    fill.align_to(track, RIGHT).set_y(cy)
    parts = [track]
    if scale:
        zero = bignum("0", size=34, color=CREAM)
        zero.next_to(track, DOWN, buff=0.16).align_to(track, RIGHT)
        hundred = bignum("100", size=34, color=CREAM)
        hundred.next_to(track, DOWN, buff=0.16).align_to(track, LEFT)
        parts += [zero, hundred]
    return VGroup(*parts), fill, fill_final


def ring(value, color, centre, r=1.95):
    """Percent ring: starts at 12 o'clock, sweeps clockwise
    (mirrored for RTL reading) exactly value/100 of the circle."""
    cx, cy = centre
    track = Arc(radius=r, start_angle=math.pi / 2,
                angle=-2 * math.pi, color="#3A4666", stroke_width=34,
                stroke_opacity=0.85)
    track.move_arc_center_to([cx, cy, 0])
    lit = Arc(radius=r, start_angle=math.pi / 2,
              angle=-2 * math.pi * value / 100.0, color=color,
              stroke_width=38)
    lit.move_arc_center_to([cx, cy, 0])
    lit0 = Arc(radius=r, start_angle=math.pi / 2, angle=-0.01,
               color=color, stroke_width=38)
    lit0.move_arc_center_to([cx, cy, 0])
    return VGroup(track), lit0, lit


def waffle(value, color, centre, cell=0.44):
    """100 dots in a complete framed 10x10 grid (helium7-D).
    For 25 the lit dots form the top-right 5x5 QUARTER of the
    square, so «ربع» reads at first glance; the other 75 stay
    clearly visible pale dots on a dark panel, quadrant lines
    divide the square into its four quarters."""
    cx, cy = centre
    lit_n = round(value)
    dots = []
    for r in range(10):
        for c in range(10):  # c=0 is the rightmost column (RTL)
            lit = (r < 5 and c < 5) if lit_n == 25 else \
                (r * 10 + c < lit_n)
            x = cx + (4.5 - c) * cell
            y = cy + (4.5 - r) * cell
            dots.append(Dot([x, y, 0], radius=0.15,
                            color=color if lit else "#8FA3C8",
                            fill_opacity=1 if lit else 0.85))
    span = 10 * cell
    panel = Rectangle(width=span + 0.62, height=span + 0.62,
                      fill_color="#0D0221", fill_opacity=0.88,
                      stroke_color=CREAM, stroke_width=3.5,
                      stroke_opacity=0.9).move_to([cx, cy, 0])
    vline = Line([cx, cy - span / 2 - 0.12, 0],
                 [cx, cy + span / 2 + 0.12, 0], color=CREAM,
                 stroke_width=2.5, stroke_opacity=0.55)
    hline = Line([cx - span / 2 - 0.12, cy, 0],
                 [cx + span / 2 + 0.12, cy, 0], color=CREAM,
                 stroke_width=2.5, stroke_opacity=0.55)
    return VGroup(panel, vline, hline, *dots)


def column(value, color, x, base_y=-2.55, max_h=4.35, width=1.55):
    """Proportional column on a shared baseline; height is
    exactly value/100 of max_h. Returns (track, fill, fill_final)."""
    track = Rectangle(width=width, height=max_h, fill_color="#241447",
                      fill_opacity=0.75, stroke_color="#5A4A8A",
                      stroke_width=2)
    track.move_to([x, base_y + max_h / 2, 0])
    fill_final = Rectangle(width=width, height=max_h * value / 100.0,
                           fill_color=color, fill_opacity=1,
                           stroke_width=0)
    fill_final.align_to(track, DOWN).set_x(x)
    fill = Rectangle(width=width, height=0.03, fill_color=color,
                     fill_opacity=1, stroke_width=0)
    fill.align_to(track, DOWN).set_x(x)
    return track, fill, fill_final


def chips_row(items, y, size=44):
    mobs = [big(t, size=size, color=CREAM) for t in items]
    row = rtl_row(*mobs, buff=0.85)
    fit(row, 11.4).move_to([0, y, 0])
    return mobs


def hero_plaque(mob, color, pad_x=0.42, pad_y=0.30):
    """Helium14-F4 shared component: a near-opaque plaque measured
    from the hero group it backs, so hero numbers/labels never sit
    directly on busy photo detail (boats, crowds, app icons).
    The caller keeps the whole plaque inside the safe area."""
    rect = RoundedRectangle(
        corner_radius=0.22, width=mob.width + 2 * pad_x,
        height=mob.height + 2 * pad_y, fill_color="#0B0120",
        fill_opacity=0.90, stroke_color=color, stroke_width=3,
        stroke_opacity=0.85)
    rect.move_to(mob.get_center())
    return Group(rect, mob)


def bottom_note(text, y, color=SKY):
    """Helium14-F4 shared component: a bottom note can never run
    edge to edge. It is fitted to at most 10.9 units (a clear
    margin on both sides of the 14.22-wide frame) and plaqued,
    instead of the old fit-to-12.2 bare line."""
    note = big(text, size=56, color=CREAM)
    fit(note, 10.9).move_to([0, y, 0])
    return hero_plaque(note, color, pad_x=0.45, pad_y=0.20)



class S102GtmiRecall(Scene):
    """Gauge recall over Baghdad at night from orbit: the four
    axes WITH their values (core systems restored), overall
    46.42 needle lands exactly."""
    def construct(self):
        p = plate("baghdad_night.jpg", darken=0.82, tint=0.3, sat=1.25,
                  scrims=(("top", 0.9, 0.42), ("bottom", 0.9, 0.48)))
        g, needle, needle_final = gauge(46.42, color=GOLD,
                                        center=(-3.3, -0.35), r=2.35)
        # helium9-D: script «حوالي ستة وأربعين وأربعة أعشار» --
        # حوالي sits right of the 46.4, never a bare exact value
        value = rtl_row(big("حوالي", size=46, color=GOLD),
                        bignum("46.4", size=84, color=GOLD), buff=0.3)
        # helium9-audit-D: value row sat on the gauge's 0/100 scale
        # labels («100» touching the 46.4); dropped clear below them
        fit(value, 3.4).move_to([-3.48, -2.42, 0])
        # helium6-D rhythmic compression: axis NAMES only here,
        # small, entering as ONE grouped beat -- the axis numbers
        # land once in S106's equation and once in S107's ranked
        # bars, not three times. The 46.4 gauge is the hero.
        axes = []
        for name, color, text in [
                ("hdd-stack-fill", SKY, "الأنظمة الأساسية"),
                ("list-check", TEAL, "تقديم الخدمات"),
                ("people-fill", CORAL, "مشاركة المواطنين"),
                ("gear-fill", VIOLET, "الممكنات")]:
            axes.append(rtl_row(icon(name, color, 0.66),
                                big(text, size=40, color=CREAM),
                                buff=0.3))
        col = VGroup(*axes).arrange(DOWN, buff=0.46, aligned_edge=RIGHT)
        fit(col, 5.2).move_to([3.55, -1.15, 0])
        tag = bignum("GTMI 2025 · 0-100", size=36, color=SKY)
        tag.move_to([4.0, 1.95, 0])
        steps = [(Group(tag, col), "rise"),
                 (g, "fade"), (needle, "sweep", needle_final),
                 (value, "pop")]
        cine(self, p, headline("مؤشر الحكومة الرقمية: أربعة محاور", size=64), steps)



class S102bCore60(Scene):
    """Helium10-D NEW shot at its spoken place, right after the
    S102 recall and before services S103: «بالأنظمة الأساسية
    حوالي ستين نقطة». The core-systems axis gets its own shot
    like the other three axes (services bar / engagement waffle
    / enablers ring) -- a proportional column, geometry exact
    60.48, displayed حوالي 60 as narrated. S102 itself untouched."""
    def construct(self):
        # helium13-B: repeated server corridor retired here --
        # calculator.jpg (desk, notebook, laptop; CC0, documented
        # in assets/real/SOURCES-ch11_14.md) graded deep so the
        # hero and column keep contrast, desk still readable.
        p = plate("calculator.jpg", darken=0.54, tint=0.36,
                  focal=(0.42, 0.48),
                  scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.52),
                          ("right", 0.74, 0.52), ("left", 0.62, 0.46)))
        hero = VGroup(rtl_row(big("حوالي", size=62, color=SKY),
                              bignum("60", size=185, color=SKY),
                              buff=0.34),
                      big("الأنظمة الأساسية", size=56, color=CREAM),
                      rtl_row(big("نقطة من", size=44, color=CREAM),
                              bignum("100", size=56, color=CREAM),
                              buff=0.28)
                      ).arrange(DOWN, buff=0.3)
        fit(hero, 5.6).move_to([3.35, 0.35, 0])
        track, fill, fill_final = column(60.48, SKY, -3.35,
                                         base_y=-2.55, max_h=4.35,
                                         width=1.85)
        base = Line([-2.15, -2.55, 0], [-4.55, -2.55, 0],
                    color=CREAM, stroke_width=6, stroke_opacity=0.85)
        zero = bignum("0", size=36, color=CREAM)
        zero.next_to(base, DOWN, buff=0.18).set_x(-3.35)
        hundred = bignum("100", size=36, color=CREAM)
        hundred.next_to(track, UP, buff=0.18).set_x(-3.35)
        cine(self, p, headline("الأنظمة: فوق النصف", size=64),
             [(hero, "pop"), (Group(track, base, zero, hundred), "fade"),
              (fill, "sweep", fill_final)])


class S103Services64(Scene):
    """Bar grammar: services 63.88 fills its track from the
    right; hero number above, chips below."""
    def construct(self):
        p = plate("../ch02_04/card_laptop.jpg", darken=0.44, tint=0.46,
                  blur=8, focal=(0.42, 0.55),
                  scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.52)))
        # helium9-D: script «حوالي أربعة وستين» -- حوالي right
        # of the hero 64; bar geometry stays exact 63.88
        hero = VGroup(rtl_row(big("حوالي", size=62, color=TEAL),
                              bignum("64", size=185, color=TEAL),
                              buff=0.34),
                      big("تقديم الخدمات", size=54, color=CREAM)
                      ).arrange(DOWN, buff=0.28)
        hero.move_to([0.2, 0.72, 0])
        grp, fill, fill_final = hbar(63.88, TEAL, (0.2, -1.5),
                                     width=9.6, height=0.72)
        chips = chips_row(["منصات", "واجهات", "إلكترونية"], -3.05)
        cine(self, p, headline("الخدمات: الأقوى", size=64),
             [(hero, "pop"), (grp, "fade"),
              (fill, "sweep", fill_final)]
             + [(c, "rise") for c in chips])


class S104Enablers36(Scene):
    """Ring grammar: enablers 36.31 of the circle, value in the
    centre, all FIVE ingredients beside it (helium13-B:
    استراتيجية، مؤسسات، قوانين، مهارات، ابتكار) as a balanced
    3-over-2, RTL first at the right."""
    def construct(self):
        p = plate("../ch08_10/lab.jpg", darken=0.42, tint=0.48, blur=6,
                  focal=(0.5, 0.45),
                  scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.52)))
        grp, lit0, lit = ring(36.31, VIOLET, (-3.35, -0.55), r=2.05)
        # helium9-D: script «حوالي ستة وتلاثين» -- حوالي right
        # of the 36; ring geometry stays exact 36.31
        hero = VGroup(rtl_row(big("حوالي", size=44, color=VIOLET),
                              bignum("36", size=140, color=VIOLET),
                              buff=0.26),
                      big("الممكنات", size=50, color=CREAM)
                      ).arrange(DOWN, buff=0.24)
        fit(hero, 2.70).move_to([-3.35, -0.55, 0])  # helium5-final: label clears ring
        cells = []
        # helium14-E: gold dot separators + wider spacing, so
        # «استراتيجية • مؤسسات • قوانين» never reads as one
        # phrase; the five enablers themselves are unchanged.
        spots = [("استراتيجية", 5.25, 0.62), ("مؤسسات", 2.75, 0.62),
                 ("قوانين", 0.25, 0.62), ("مهارات", 3.95, -1.55),
                 ("ابتكار", 1.55, -1.55)]
        labs = [big(text, size=54, color=CREAM) for text, _, _ in spots]
        # one scale for all five (the longest word sets it), so
        # no ingredient reads larger than the others
        scale = min(1.0, 2.05 / max(lab.width for lab in labs))
        for lab, (_, x, y) in zip(labs, spots):
            lab.scale(scale).move_to([x, y, 0])
        for i, lab in enumerate(labs):
            if i in (1, 2, 4):  # separator lands with its word,
                # centred in the measured gap between the words
                gap_x = (labs[i - 1].get_left()[0]
                         + lab.get_right()[0]) / 2
                dot = Dot([gap_x, spots[i][2], 0], radius=0.095,
                          color=GOLD)
                cells.append(Group(dot, lab))
            else:
                cells.append(lab)
        cine(self, p, headline("الممكنات: متأخرة", size=64),
             [(grp, "fade"), (lit0, "sweep", lit), (hero, "pop")]
             + [(c, "rise") for c in cells])


class S105Engagement25(Scene):
    """Waffle grammar: 25 of 100 dots lit for citizen
    engagement; hero value and its three parts on the left."""
    def construct(self):
        # helium7-D: background darkened hard so the framed
        # 10x10 grid and its lit quarter carry the shot
        p = plate("mutanabbi.jpg", darken=0.3, tint=0.55,
                  focal=(0.5, 0.42),
                  scrims=(("top", 0.94, 0.44), ("bottom", 0.95, 0.54),
                          ("left", 0.85, 0.55), ("right", 0.8, 0.5)))
        dots = waffle(25.04, CORAL, (3.55, -0.65), cell=0.46)
        # helium9-D: script «حوالي خمسة وعشرين» -- حوالي right
        # of the hero 25; the 100-dot waffle itself is untouched
        hero = VGroup(rtl_row(big("حوالي", size=62, color=CORAL),
                              bignum("25", size=185, color=CORAL),
                              buff=0.34),
                      big("مشاركة المواطنين", size=50, color=CREAM)
                      ).arrange(DOWN, buff=0.28)
        fit(hero, 5.3).move_to([-3.45, 1.05, 0])
        parts = [big(t, size=46, color=CREAM) for t in
                 ("صوت المواطن", "بيانات مفتوحة", "حكومة مفتوحة")]
        col = VGroup(*parts).arrange(DOWN, buff=0.4, aligned_edge=RIGHT)
        fit(col, 4.4).move_to([-3.45, -1.95, 0])
        quarter = rtl_row(bignum("25", size=52, color=CORAL),
                          big("من", size=44, color=CREAM),
                          bignum("100", size=52, color=CREAM),
                          big("— ربع الشبكة", size=44, color=CREAM),
                          buff=0.26)
        fit(quarter, 4.9).move_to([3.55, -3.62, 0])
        cine(self, p, headline("المشاركة: الأضعف", size=64),
             [(Group(dots, quarter), "grow"), (hero, "pop")]
             + [(t, "rise") for t in parts])


class S106CoreAndTotal(Scene):
    """Equation grammar: the overall is the mean of the four
    axes -- core systems 60.48 back in the sum, 46.42 below."""
    def construct(self):
        p = plate("datacenter.jpg", darken=0.4, tint=0.5,
                  focal=(0.5, 0.4),
                  scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.52)))
        terms = []
        for text, val, color in [("خدمات", "64", TEAL),
                                 ("أساسية", "60", SKY),
                                 ("ممكنات", "36", VIOLET),
                                 ("مشاركة", "25", CORAL)]:
            terms.append(VGroup(bignum(val, size=92, color=color),
                                big(text, size=44, color=CREAM)
                                ).arrange(DOWN, buff=0.24))
        row_items, pluses = [], []
        for i, term in enumerate(terms):
            if i:
                # drawn plus: the font's + glyph does not render
                plus = VGroup(
                    Rectangle(width=0.52, height=0.15, fill_color=CREAM,
                              fill_opacity=1, stroke_width=0),
                    Rectangle(width=0.15, height=0.52, fill_color=CREAM,
                              fill_opacity=1, stroke_width=0))
                pluses.append(plus)
                row_items.append(plus)
            row_items.append(term)
        row = rtl_row(*row_items, buff=0.42)
        fit(row, 11.6).move_to([0, 1.52, 0])
        # helium2: the mean is sum DIVIDED BY 4 -- drawn ÷4 beside
        # the arrow (font glyphs for ÷ do not render reliably)
        div = VGroup(
            Rectangle(width=0.62, height=0.14, fill_color=GOLD,
                      fill_opacity=1, stroke_width=0),
            Dot(radius=0.09, color=GOLD).move_to([0, 0.30, 0]),
            Dot(radius=0.09, color=GOLD).move_to([0, -0.30, 0]))
        # helium13-auditfix: RTL reading -- ÷ first (rightmost),
        # then 4, so the eye reads «÷ 4» = divided by 4; visual
        # order on screen is «4 ÷». Lowered clear of the ي dots
        # of «أساسية», arrow centred over the 46.4 digits.
        div4 = rtl_row(div, bignum("4", size=60, color=GOLD), buff=0.22)
        div4.move_to([0.85, 0.14, 0])
        arrow = icon("arrow-down", GOLD, 0.72).move_to([-0.57, 0.14, 0])
        # helium10-D: the total itself is approximate on screen
        # and the rounding note is set large enough to read at
        # phone size. Helium12-G: ≈ sits visually RIGHT of the
        # digits («46.4≈»), unified with S33 where ≈ is first in
        # the rtl_row (the حوالي position) and lands rightmost.
        total = VGroup(rtl_row(big("≈", size=96, color=GOLD),
                               bignum("46.4", size=140, color=GOLD),
                               buff=0.3),
                       big("الدرجة الكلية", size=54,
                           color=CREAM)).arrange(DOWN, buff=0.22)
        total.move_to([0, -1.54, 0])
        # helium14-F4: bottom_note caps the line at 10.9 units on
        # a plaque -- the old 12.2 fit ran edge to edge
        note = bottom_note(
            "أرقام المحاور مقرّبة · الكلية محسوبة قبل التقريب",
            -3.42)
        # heliumB dec26-E word sync: terms enter in narration axis
        # order (الأنظمة، الخدمات، المشاركة، الممكنات), then the
        # pluses at «متوسط», arrow at «مقرّبة», total at «الكلية».
        cine(self, p, headline("المحصلة: أقل من النصف", size=64),
             [(terms[1], "rise"), (terms[0], "rise"),
              (terms[3], "rise"), (terms[2], "rise")]
             + [(pl, "fade") for pl in pluses]
             + [(div4, "pop"), (arrow, "pop"), (total, "pop"),
                (note, "rise")])


class S107RealProblem(Scene):
    """Ranked bars: all four axes on one scale, the two weak
    ones carry the verdict. Core systems restored."""
    def construct(self):
        p = plate("baghdad_night.jpg", darken=0.66, tint=0.36, sat=1.22,
                  scrims=(("top", 0.92, 0.42), ("bottom", 0.92, 0.48)))
        steps = []
        for text, val, color, y in [("تقديم الخدمات", 63.88, TEAL, 1.65),
                                    ("الأنظمة الأساسية", 60.48, SKY, 0.62),
                                    ("الممكنات", 36.31, VIOLET, -0.41),
                                    ("مشاركة المواطنين", 25.04, CORAL, -1.44)]:
            lab = big(text, size=34, color=CREAM)
            fit(lab, 3.2).move_to([4.95, y, 0])
            grp, fill, fill_final = hbar(val, color, (-0.55, y),
                                         width=6.4, height=0.52,
                                         scale=False)
            num = bignum(f"{val:.0f}", size=60, color=color)
            num.move_to([-4.85, y, 0])
            steps += [(VGroup(lab, grp, num), "fade"),
                      (fill, "sweep", fill_final)]
        verdict = big("الواجهة تشتغل… الحوكمة متأخرة", size=54,
                      color=GOLD)
        fit(verdict, 10.5).move_to([0, -2.75, 0])
        steps.append((verdict, "rise"))
        cine(self, p, headline("وين الخلل؟", size=72), steps)


class S108SaudiJordan(Scene):
    """Column grammar: Saudi, Jordan and Iraq on one baseline,
    heights exactly proportional to 99.64 / 91.40 / 46.42."""
    def construct(self):
        p = plate("riyadh.jpg", darken=0.44, tint=0.46,
                  scrims=(("top", 0.94, 0.46), ("bottom", 0.94, 0.54)))
        steps = []
        base = Line([6.1, -2.55, 0], [-6.1, -2.55, 0], color=CREAM,
                    stroke_width=6, stroke_opacity=0.85)
        steps.append((base, "create"))
        for text, val, color, x, disp in [
                ("السعودية", 99.64, GREEN, 4.25, "99.5"),
                ("الأردن", 91.40, SKY, 0, "91"),
                ("العراق", 46.42, GOLD, -4.25, "46.4")]:
            # helium8-D: columns lowered ~14% (max_h 4.35 -> 3.75)
            # so a clean margin sits under the headline; heights
            # stay exactly proportional to the values.
            track, fill, fill_final = column(val, color, x,
                                             max_h=3.75)
            if text == "العراق":
                # helium7-D: script says «حوالي ستة وأربعين
                # وأربعة أعشار» -- never a bare exact 46.4
                num = rtl_row(big("حوالي", size=44, color=color),
                              bignum(disp, size=64, color=color),
                              buff=0.26)
            else:  # narration: فوگ 99.5 / فوگ 91, never a bare exact
                num = rtl_row(big("فوگ", size=44, color=color),
                              bignum(disp, size=64, color=color), buff=0.26)
            # helium6-audit-D: Jordan's fill top sits below the track
            # top, so its label needs extra lift for the فوگ descender
            # (and the 1) to clear the track outline, not straddle it.
            lift = 0.24 if text == "الأردن" else 0.0
            # helium12-audit-4: Iraq's label sat inside its track
            # (fill top + 0.62 is still below the track top) and
            # straddled both track edges; lift it clear above the
            # track, in line with the Saudi/Jordan labels.
            if text == "العراق":
                num.move_to([x, -2.55 + 3.75 + 0.52, 0])
            else:
                num.move_to([x, -2.55 + 3.75 * val / 100.0 + 0.62
                             + lift, 0])
            lab = big(text, size=52, color=color)
            lab.move_to([x, -3.25, 0])
            steps += [(track, "fade"), (fill, "sweep", fill_final),
                      (num, "pop"), (lab, "rise")]
        # headline nudged up so the lifted Jordan label keeps a
        # clear gap under جيرانه (helium6-audit-D)
        cine(self, p, headline("العراق وجيرانه", size=64).shift(UP * 0.10),
             steps)


class S109JordanOneEntity(Scene):
    """Dec25: Amman buildings, one big gold arrow between the
    two names, no ghost icons. Helium13-B: plate graded much
    deeper behind the text, the FULL old name «الاتصالات
    وتكنولوجيا المعلومات», and a bottom strip «مع هيئة تنظيم
    مستقلة» -- telecom policy stayed inside the renamed
    ministry beside an independent regulator, so the comparison
    is not a copy-paste. (No licensed photo of the Jordanian
    ministry sign was found; skyline crop stands in.)"""
    def construct(self):
        p = plate("amman.jpg", darken=0.36, tint=0.44, zoom=1.9,
                  focal=(0.5, 0.42), sat=1.15,
                  scrims=(("top", 0.95, 0.48), ("bottom", 0.96, 0.58),
                          ("left", 0.85, 0.55), ("right", 0.85, 0.55)))
        before = VGroup(big("وزارة", size=54, color=SKY),
                        big("الاتصالات وتكنولوجيا", size=54, color=SKY),
                        big("المعلومات", size=54, color=SKY)
                        ).arrange(DOWN, buff=0.26)
        fit(before, 4.45).move_to([4.0, -0.55, 0])
        after = VGroup(big("وزارة الاقتصاد", size=56, color=GOLD),
                       big("الرقمي والريادة", size=56, color=GOLD)
                       ).arrange(DOWN, buff=0.28)
        fit(after, 4.05).move_to([-4.0, -0.55, 0])
        arrow = VGroup(
            Line([1.15, 0, 0], [-0.75, 0, 0], color=GOLD, stroke_width=26),
            Line([-0.75, 0, 0], [-0.05, 0.72, 0], color=GOLD, stroke_width=26),
            Line([-0.75, 0, 0], [-0.05, -0.72, 0], color=GOLD, stroke_width=26))
        mid = VGroup(arrow,
                     bignum("2019", size=84, color=GOLD)
                     ).arrange(DOWN, buff=0.55)
        mid.move_to([0, -0.55, 0])
        strip_text = big("مع هيئة تنظيم مستقلة", size=52, color=CREAM)
        fit(strip_text, 7.6).move_to([0, -3.08, 0])
        strip = RoundedRectangle(
            corner_radius=0.24, width=strip_text.width + 1.1,
            height=strip_text.height + 0.44, fill_color="#0D0221",
            fill_opacity=0.92, stroke_color=SKY, stroke_width=3,
            stroke_opacity=0.9)
        strip.move_to(strip_text.get_center())
        # helium9-audit-D: hamza of إضافة (glyph 4, subpath 1)
        # lifted to nest against the alif foot, as in S95
        head = headline("الأردن: تحويل لا إضافة", size=64)
        shift_glyph_subpath(head, 4, 1, 0, 0.16)
        cine(self, p, head,
             [(before, "rise"), (mid, "pop"), (after, "rise"),
              (Group(strip, strip_text), "rise")])

class S110Benchmark(Scene):
    """Baseline over the Tigris at dawn (not the orbit shot again):
    number right, three coming tests as full rows left, «خط أساس»
    said once."""
    def construct(self):
        # helium14-F4: right scrim + hero plaque -- «حوالي 46.4»
        # and its GTMI tag no longer sit on the crowded boats
        p = plate("dawn_baghdad.jpg", darken=0.60, tint=0.34,
                  scrims=(("top", 0.9, 0.42), ("bottom", 0.9, 0.5),
                          ("left", 0.6, 0.45), ("right", 0.88, 0.58)))
        base = VGroup(bignum("GTMI 2025", size=54, color=SKY),
                      # helium7-D: «حوالي 46.4» as narrated
                      rtl_row(big("حوالي", size=62, color=GOLD),
                              bignum("46.4", size=185, color=GOLD),
                              buff=0.34),
                      big("خط أساس", size=62, color=CREAM)
                      ).arrange(DOWN, buff=0.34)
        fit(base, 5.2).move_to([3.25, -0.45, 0])
        base = hero_plaque(base, GOLD)
        rows = []
        for name, color, text in [("calculator-fill", GOLD, "حساب"),
                                  ("file-earmark-text-fill", TEAL, "قانون"),
                                  ("phone-fill", VIOLET, "معاملة")]:
            rows.append(rtl_row(icon(name, color, 1.15),
                                big(text, size=64, color=CREAM), buff=0.45))
        col = VGroup(*rows).arrange(DOWN, buff=0.85, aligned_edge=RIGHT)
        fit(col, 4.8).move_to([-3.55, -0.45, 0])
        cine(self, p, headline("قبل الحكم", size=72),
             [(base, "rise")] + [(r, "rise") for r in rows])
