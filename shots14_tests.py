"""Chapter 14 (S111-S124, the three tests and the close) — radical
fix 2026-12-19: no split archive/bokeh, no European crowd (Iraqi
Mutanabbi market), no graffiti (old archive), upright fingerprint,
no connector lines/glow, 90% safe area, few words, no phrase
repetition. S121 carries the return date only (no subscribe);
S124 has no drawn play button, two empty end-screen spaces, one
specific promise and the single subscribe ask tied to that date.
Facts kept: cited 133-page study separate from the June 2026
feasibility study, reported three-month promise with no fixed
start (never merged with the mid-January channel follow-up),
separate conditional 100-day plan to late February 2027,
$150M saving reported (annual or once unsettled), 2015 merger,
11,000 staff transferred, nine
years without a law."""
from manim import (DOWN, LEFT, RIGHT, UP, Circle, DashedVMobject, Dot,
                   Group, Line, Rectangle, RoundedRectangle, Scene,
                   Triangle, VGroup)

from arabic_text import ar, shift_glyph_subpath
from common import (CORAL, GOLD, GREEN, SKY, TEAL, VIOLET, header,
                    headline, icon, rtl_row)
from shots11_data import (CREAM, calendar_card, big, bignum, cine,
                          fit, photo_card, plate, side_plate,
                          strip_plate, subscribe_pill)


def numbered(number, icon_name, color, label):
    return VGroup(bignum(number, size=105, color=color),
                  icon(icon_name, color, 1.8),
                  big(label, size=56, color=CREAM)).arrange(DOWN, buff=0.4)



def _plaque(mob, color, fill="#160636", opacity=0.78, pad_x=0.45,
            pad_y=0.26):
    """Lighter indigo plaque behind a line already positioned, so
    sublines keep contrast over bright photo detail (helium5-D)."""
    rect = RoundedRectangle(corner_radius=0.16,
                            width=mob.width + 2 * pad_x,
                            height=mob.height + 2 * pad_y,
                            fill_color=fill, fill_opacity=opacity,
                            stroke_color=color, stroke_width=2.5,
                            stroke_opacity=0.65)
    rect.move_to(mob.get_center())
    return Group(rect, mob)


def arabic_question(size=235, color=GOLD):
    """Helium14-F4 shared component: the standalone hero ؟ is
    always the Arabic glyph, extracted from an Arabic context
    («ه؟», first visual glyph) and centred -- never a lone
    punctuation object whose orientation depends on the font's
    fallback. Measured: identical points to the ؟ inside a
    headline, so hero and title can never disagree."""
    glyph = ar("ه؟", size=size, color=color).submobjects[0]
    return VGroup(glyph).move_to([0, 0, 0])


def converge_arrow(plaque, frame, color, target_y):
    """Helium14-F4 shared component: an arrow from a side plaque
    to a photo frame whose head stops OUTSIDE the frame. The tip
    is measured from the frame's own edge plus a 0.18 gap, and
    the shaft ends at the head's base -- the old hand-typed tip
    (±2.42 against a ±2.35 frame) pushed every head into the
    photograph."""
    right_side = plaque.get_center()[0] > frame.get_center()[0]
    head = Triangle(fill_color=color, fill_opacity=1, stroke_width=0)
    head.scale(0.17)
    head.rotate(1.5708 if right_side else -1.5708)
    if right_side:  # tip points left, at the frame's right edge
        tip_x = frame.get_right()[0] + 0.18
        head.shift([tip_x - head.get_left()[0],
                    target_y - head.get_center()[1], 0])
        start_x = plaque.get_left()[0]
        base_x = head.get_right()[0]
    else:  # tip points right, at the frame's left edge
        tip_x = frame.get_left()[0] - 0.18
        head.shift([tip_x - head.get_right()[0],
                    target_y - head.get_center()[1], 0])
        start_x = plaque.get_right()[0]
        base_x = head.get_left()[0]
    shaft = Line([start_x, plaque.get_center()[1], 0],
                 [base_x, target_y, 0], color=color,
                 stroke_width=6, stroke_opacity=0.95)
    return Group(shaft, head)


def secondary_lines(lines, color, max_width=4.5):
    """Helium14-F4 shared component: a secondary/qualifier line
    is never small blue type. It is set in cream at a size whose
    EFFECTIVE size after fitting stays readable -- the caller
    stacks lines instead of letting fit() shrink one long line
    (the old S121b line fitted 9.25 units into 5.6, an effective
    size of ~27) -- and it sits on a deep plaque."""
    mob = VGroup(*[big(t, size=54, color=CREAM) for t in lines]
                 ).arrange(DOWN, buff=0.16)
    fit(mob, max_width)
    return mob


class S111ThreeTests(Scene):
    """Three framed real-photo panels, equal size, clean gaps:
    Iraqi dinar bundles with the 25,000 numerals large and clear
    (helium4-F: the tiny calculator on a dark desk read as an
    empty office, not as «حساب شفاف») / signing / live phone.
    No icons over photos."""
    def construct(self):
        p = plate("bridge_night.jpg", darken=0.4, tint=0.44,
                  scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.52)))
        panels = []
        for name, focal, color, number, text in [
                ("../iraqi_dinar_bundles_crop.jpg", (0.36, 0.42), GOLD,
                 "1", "حساب شفاف"),
                ("signing.jpg", (0.5, 0.45), TEAL, "2", "قانون وشفافية"),
                # helium8-D: the POS/contactless-payment photo
                # retired -- a government transaction is not a
                # payment terminal. Now a phone scanning a paper
                # document/form (Pexels 6282081, Yaroslav Shuraev,
                # Pexels License; IMAGE-SOURCES.md).
                ("pexels_6282081.jpg", (0.58, 0.55), VIOLET, "3",
                 "معاملة بالموبايل")]:
            card = photo_card(name, 3.85, 3.9, focal=focal, border=color)
            lab = rtl_row(bignum(number, size=76, color=color),
                          big(text, size=44, color=CREAM), buff=0.35)
            fit(lab, 3.75).next_to(card, DOWN, buff=0.32)
            panels.append(Group(card, lab))
        for panel, x in zip(panels, (4.35, 0, -4.35)):
            panel.move_to([x, -0.55, 0])
        cine(self, p, headline("ثلاثة اختبارات", size=74),
             [(pn, "rise") for pn in panels])

class S112FeasibilityStudy(Scene):
    """Helium9-D: the dry checklist is gone -- the two documents
    ARE the hero. Two real document photographs face each other
    (signing desk = the cited 133-page study; binders = the
    June 2026 feasibility study) with the giant Arabic ؟ between
    them: «فينشرون الدراسة ودراسة الجدوى، إذا چانتا وثيقتين؟
    نشرهما هو طريق التحقق». The law-test progress demands
    (script: «مصدر وعد الثلاثة أشهر وبدايته، ومسودة القانون أو
    موعد نشرها، وكلفة الوزارة وميزانيتها، ودراسة الجدوى»)
    survive as one compact strip under the hero."""
    def construct(self):
        p = plate("archive.jpg", darken=0.42, tint=0.46, blur=5,
                  focal=(0.5, 0.45),
                  scrims=(("top", 0.92, 0.44), ("bottom", 0.94, 0.52)))
        # helium10-D: the giant yellow ؟ no longer overlaps either
        # photograph -- cards narrower and further out, ؟ smaller,
        # a clean gap on both sides of it
        card_r = photo_card("signing.jpg", 4.45, 3.3,
                            focal=(0.55, 0.45), border=TEAL,
                            darken=0.7, tint=0.36)
        card_r.move_to([3.55, 0.62, 0])
        lab_r = rtl_row(big("دراسة منقولة", size=48, color=CREAM),
                        bignum("133", size=62, color=TEAL),
                        big("صفحة", size=48, color=CREAM), buff=0.32)
        fit(lab_r, 4.9).next_to(card_r, DOWN, buff=0.34)
        card_l = photo_card("../ch08_10/binders.jpg", 4.45, 3.3,
                            focal=(0.22, 0.5), border=CORAL,
                            darken=0.68, tint=0.34)
        card_l.move_to([-3.55, 0.62, 0])
        lab_l = rtl_row(big("دراسة جدوى حزيران", size=48, color=CREAM),
                        bignum("2026", size=62, color=CORAL), buff=0.32)
        fit(lab_l, 4.9).next_to(card_l, DOWN, buff=0.34)
        # helium14-F4: Arabic ؟ from the shared component,
        # identical glyph to the headline's ؟
        q = arabic_question(size=235, color=GOLD)
        q.move_to([0, 0.62, 0])
        # helium13-B: strip shortened to keywords AND set larger
        # (52 -> 60) so it reads at phone size: source/start of
        # the promise, the draft, cost and budget.
        demands = rtl_row(
            big("دليل التقدم:", size=60, color=GOLD),
            big("مصدر الوعد وبدايته", size=60, color=CREAM),
            big("·", size=60, color=GOLD),
            big("مسودة القانون", size=60, color=CREAM),
            big("·", size=60, color=GOLD),
            big("الكلفة والميزانية", size=60, color=CREAM),
            buff=0.34)
        fit(demands, 12.35).move_to([0, -3.0, 0])
        demands_card = RoundedRectangle(
            corner_radius=0.26, width=12.9,
            height=demands.height + 0.66, fill_color="#12002B",
            fill_opacity=0.94, stroke_color=GOLD, stroke_width=3.5,
            stroke_opacity=0.9)
        demands_card.move_to(demands.get_center())
        # helium12-D headline names the pair once: «الدراسة
        # والجدوى: وثيقتان؟» instead of repeating وثيقتين/وحدة
        cine(self, p, headline("الدراسة والجدوى: وثيقتان؟", size=68),
             [(Group(card_r, lab_r), "rise"),
              (Group(card_l, lab_l), "rise"), (q, "pop"),
              (Group(demands_card, demands), "rise")])

class S113DraftDeadline(Scene):
    """Helium2: the reported three-month promise ALONE. The
    channel follow-up date (mid-January) is a different thing and
    is NOT shown here: no start is published, so no end date can
    be computed -- a political promise, not a binding deadline."""
    def construct(self):
        p = plate("signing.jpg", darken=0.58, tint=0.34, focal=(0.62, 0.45), blur=8,
                  scrims=(("top", 0.9, 0.42), ("bottom", 0.9, 0.48),
                          ("right", 0.75, 0.55)))
        hero = VGroup(rtl_row(bignum("3", size=230, color=GOLD),
                              big("أشهر", size=84, color=GOLD), buff=0.4),
                      big("وعد منقول… بلا بداية ثابتة", size=58,
                          color=CREAM),
                      big("مو موعد قانوني ملزم", size=54, color=CORAL)
                      ).arrange(DOWN, buff=0.45)
        fit(hero, 8.6).move_to([0, -0.55, 0])
        cine(self, p, headline("مهلة الثلاثة أشهر", size=64),
             [(hero, "rise")])


class S114HundredDayPlan(Scene):
    """Helium2: the 100-day plan ALONE, conditional exactly as
    narrated. The mid-January channel follow-up and the reported
    three-month promise are different dates and are NOT milestones
    on this timeline. Helium4-F: the invented «البداية تُعلن؟» is
    gone -- the start label is the spoken conditional itself
    («إذا انحسبت من إعلانها», sentence 388/398) and the end reads
    «توصل أواخر شباط 2027» (sentence 398). The dawn plate is
    darkened hard so the start label and the 100 no longer sit
    washed-out over the sun reflection on the Tigris."""
    def construct(self):
        p = plate("dawn_baghdad.jpg", darken=0.42, tint=0.4,
                  scrims=(("top", 0.92, 0.5), ("bottom", 0.95, 0.68)))
        line = Line([5.4, 0.35, 0], [-5.4, 0.35, 0], color=CREAM,
                    stroke_width=6, stroke_opacity=0.85)
        # helium6-D: the two conditional lines sit as ONE phrase
        # (tight leading), clear of the headline above them
        # helium9-audit-D: hamzas of إذا/إعلانها lifted to nest
        # against their alif feet, as in S95
        start_a = big("إذا انحسبت", size=56, color=CORAL)
        shift_glyph_subpath(start_a, 8, 1, 0, 0.14)
        start_b = big("من إعلانها", size=56, color=CREAM)
        shift_glyph_subpath(start_b, 5, 1, -0.02, 0.20)
        start = VGroup(start_a, start_b).arrange(DOWN, buff=0.02)
        fit(start, 4.6).move_to([3.9, 1.45, 0])
        # helium8-D: «توصل أواخر شباط 2027» is tied directly
        # below the LEFT (end) point with its own tick, mirroring
        # the announcement date below the right point; the
        # «خطة 100 يوم» hero stands alone centre-bottom.
        plan = rtl_row(big("خطة", size=72, color=SKY),
                       bignum("100", size=175, color=SKY),
                       big("يوم", size=72, color=SKY), buff=0.35)
        fit(plan, 6.4).move_to([0.2, -2.35, 0])
        end_tick = Line([-3.9, 0.08, 0], [-3.9, -0.3, 0], color=SKY,
                        stroke_width=5, stroke_opacity=0.9)
        end_label = rtl_row(big("توصل أواخر شباط", size=54,
                                color=CREAM),
                            bignum("2027", size=72, color=SKY),
                            buff=0.34)
        fit(end_label, 4.9).move_to([-3.9, -0.85, 0])
        dot1 = Circle(radius=0.24, fill_color=GOLD, fill_opacity=1,
                      stroke_color=CREAM, stroke_width=4)
        dot1.move_to([3.9, 0.35, 0])
        # helium5-D: the announcement date itself, directly below
        # the start point (script: «حچى الوزير بثمانية عشر تشرين
        # الثاني… عن خطة مية يوم»); the condition «إذا انحسبت من
        # إعلانها» stays above the point, so the late-February end
        # still reads as conditional on counting from that date.
        tick = Line([3.9, 0.08, 0], [3.9, -0.3, 0], color=GOLD,
                    stroke_width=5, stroke_opacity=0.9)
        # helium10-D: hamza of إعلان was a stray mark at the
        # baseline -- lifted to nest under the alif, word enlarged
        announced_word = big("إعلان", size=56, color=GOLD)
        shift_glyph_subpath(announced_word, 3, 1, 0, 0.24)
        # helium10-D: scale the hamza itself up (Kufi sets it
        # tiny at this size, it read as a stray baseline mark)
        for _layer in announced_word.submobjects:
            _glyph = _layer.submobjects[3]
            _subs = _glyph.get_subpaths()
            _pts = _glyph.points.copy()
            _a = sum(len(x) for x in _subs[:1])
            _b = _a + len(_subs[1])
            _c = _pts[_a:_b].mean(axis=0)
            _pts[_a:_b] = _c + (_pts[_a:_b] - _c) * 1.35  # helium10-audit: 1.9 clipped إ
            _glyph.set_points(_pts)
        announced = rtl_row(announced_word,
                            bignum("18", size=72, color=GOLD),
                            big("تشرين الثاني", size=48, color=CREAM),
                            bignum("2026", size=72, color=GOLD),
                            buff=0.32)
        fit(announced, 5.15).move_to([3.48, -0.78, 0])
        dot2 = Circle(radius=0.24, fill_color=SKY, fill_opacity=1,
                      stroke_color=CREAM, stroke_width=4)
        dot2.move_to([-3.9, 0.35, 0])
        arrow = icon("arrow-left", GOLD, 0.85).move_to([0, 0.35, 0])
        # helium12-D: one form inside the shot -- «خطة 100 يوم»
        # in the headline too, digits as their own object
        head114 = rtl_row(big("خطة", size=70, color="#FFFFFF"),
                          bignum("100", size=92, color="#FFFFFF"),
                          big("يوم وحدها", size=70, color="#FFFFFF"),
                          buff=0.36)
        cine(self, p, head114,
             [(line, "create"),
              (Group(start, tick, announced), "rise"), (dot1, "pop"),
              (arrow, "fade"), (plan, "rise"),
              (Group(dot2, end_tick, end_label), "pop")],
             head_x=1.0, head_max_width=9.2)


class S115DraftMustSettle(Scene):
    """Dec25: org-chart deleted. Real draft document hero centre,
    four names around it, no lines, no icons."""
    def construct(self):
        p = plate("../ch08_10/binders.jpg", darken=0.42, tint=0.46,
                  blur=2, focal=(0.5, 0.45),
                  scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.5)))
        card = photo_card("signing.jpg", 4.7, 3.5, focal=(0.55, 0.45),
                          border=GOLD)
        card.move_to([0, -0.95, 0])
        centre = big("القانون لازم يحسم", size=72, color=GOLD)
        centre.move_to([0, 1.65, 0])
        # helium6-D: each power in its own bordered plaque, with a
        # coloured arrow converging on the SAME draft document --
        # four claims overlapping on one text, not four labels
        # scattered around a photo.
        names = []
        for color, text, x, y, ty in [
                (SKY, "الاتصالات", 4.85, 0.55, 0.15),
                (VIOLET, "الإعلام والاتصالات", -4.85, 0.55, 0.15),
                (TEAL, "البنك المركزي", 4.85, -2.45, -2.05),
                (GOLD, "الإقليم", -4.85, -2.45, -2.05)]:
            lab = big(text, size=40, color=color)
            # helium9-audit-D: hamzas of الإعلام/الإقليم lifted to
            # nest against their alif feet, as in S95
            if text == "الإعلام والاتصالات":
                shift_glyph_subpath(lab, 13, 1, 0, 0.10)
            elif text == "الإقليم":
                shift_glyph_subpath(lab, 4, 1, 0, 0.10)
            fit(lab, 2.95).move_to([x, y, 0])
            plaque = RoundedRectangle(
                corner_radius=0.16, width=lab.width + 0.55,
                height=lab.height + 0.36, fill_color="#160636",
                fill_opacity=0.85, stroke_color=color,
                stroke_width=3, stroke_opacity=0.95)
            plaque.move_to(lab.get_center())
            # helium14-F4: converge_arrow measures the tip from
            # the photo frame itself (card's frame submobject),
            # so no head crosses into the photograph
            arrow = converge_arrow(plaque, card.submobjects[-1],
                                   color, ty)
            names.append(Group(arrow, plaque, lab))
        cine(self, p, headline("الصلاحيات مو محسومة", size=66),
             [(centre, "grow"), (card, "rise")]
             + [(n, "rise") for n in names])


class S116DataAndResearchers(Scene):
    """Fix2 2026-12-25: headline moved onto the indigo (ends before
    the pale wall); reader hero right, three lines left.
    Steps/cues unchanged. helium12-final: triple dark shadow copy
    removed (zero blackness behind words)."""
    def construct(self):
        p = side_plate("pexels_17155842.jpg", side="right", frac=0.56,
                       darken=0.94, tint=0.08, focal=(0.64, 0.5))
        rows = [big(t, size=58, color=c) for t, c in
                [("بيانات المواطنين", TEAL), ("بيانات حساسة", CORAL),
                 ("حقوق الباحثين", GOLD)]]
        group = VGroup(*rows).arrange(DOWN, buff=0.95, aligned_edge=RIGHT)
        fit(group, 5.5).move_to([-3.4, -0.65, 0])
        from arabic_text import ar as _ar
        head = VGroup(_ar("حماية بنص قانوني", size=54, color="#FFFFFF"))
        cine(self, p, head, [(r, "rise") for r in rows],
             head_x=-2.6, head_max_width=5.0)


class S117PrepareNotPublish(Scene):
    """Helium13-B: shortened to two parallel paths, RTL in
    narration order. Right: «لا إعلان عن إعدادها» -> «جواب
    بحد ذاته». Left: «انكتبت بلا نشر» -> «نقص شفافية».
    («إذا ما انعلن إعداد المسودة ولا مصدر الوعد، فهذا وحده
    جواب. وإذا انكتبت وما انشرت، خطوة صارت، بس الشفافية ما
    تحققت».) The 100-day requirements stay in S117b."""
    def construct(self):
        p = plate("documents.jpg", darken=0.5, tint=0.38, blur=3,
                  focal=(0.5, 0.45),
                  scrims=(("top", 0.94, 0.46), ("bottom", 0.94, 0.54),
                          ("left", 0.8, 0.52), ("right", 0.8, 0.52)))

        def path(icon_name, color, condition, verdict, x):
            cond = VGroup(*[big(t, size=62, color=CREAM)
                            for t in condition]
                          ).arrange(DOWN, buff=0.18)
            verd = big(verdict, size=66, color=color)
            top = VGroup(icon(icon_name, color, 1.25), cond,
                         icon("arrow-down", color, 0.8)
                         ).arrange(DOWN, buff=0.42)
            group = VGroup(top, verd).arrange(DOWN, buff=0.42)
            fit(group, 5.5).move_to([x, -0.55, 0])
            return Group(top, _plaque(verd, color, fill="#0D0221",
                                      opacity=0.92, pad_x=0.45,
                                      pad_y=0.21))

        right_path = path("megaphone-fill", TEAL,
                          ["لا إعلان", "عن إعدادها"],
                          "جواب بحد ذاته", 3.4)
        left_path = path("eye-slash-fill", CORAL,
                         ["انكتبت", "بلا نشر"],
                         "نقص شفافية", -3.4)
        divider = Line([0, 1.85, 0], [0, -2.95, 0], color=CREAM,
                       stroke_width=3, stroke_opacity=0.45)
        cine(self, p, headline("المسودة: وين الدليل؟", size=64),
             [(right_path, "rise"), (divider, "fade"),
              (left_path, "rise")])


class S117bHundredDayRequirements(Scene):
    """Helium10-D split, second of two: the 100-day plan
    requirements alone, at their spoken place after the draft
    beat: «فالمطلوب إعلان بدايتها ونهايتها، وشنو يخلص بيها
    بالضبط» -- calendar / flag / box nodes in RTL sequence."""
    def construct(self):
        p = plate("bridge_night.jpg", darken=0.66, tint=0.32,
                  focal=(0.5, 0.55), sat=1.2,
                  scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.52)))
        lower_lab = rtl_row(big("متطلبات خطة", size=56, color=SKY),
                            bignum("100", size=76, color=SKY),
                            big("يوم", size=56, color=SKY), buff=0.3)
        fit(lower_lab, 7.2).move_to([0.2, 1.95, 0])
        nodes, arrows = [], []
        for name, color, text, x in [
                ("calendar-check-fill", TEAL, "إعلان|البداية", 4.35),
                ("flag-fill", GOLD, "إعلان|النهاية", 0.2),
                ("box-seam-fill", VIOLET, "شنو يخلص|بيها", -3.95)]:
            lab = VGroup(*[big(t, size=50, color=CREAM)
                           for t in text.split("|")]
                         ).arrange(DOWN, buff=0.14)
            node = VGroup(icon(name, color, 1.45), lab
                          ).arrange(DOWN, buff=0.32)
            fit(node, 3.9).move_to([x, -0.35, 0])
            nodes.append(node)
        for x in (2.28, -1.88):
            arrows.append(icon("arrow-left", SKY, 0.85)
                          .move_to([x, 0.22, 0]))
        # helium13-B: «بالضبط؟» directly under the left node
        # («شنو يخلص بيها») it belongs to, not centred alone
        ask = big("بالضبط؟", size=62, color=GOLD)
        fit(ask, 3.9).next_to(nodes[2], DOWN, buff=0.34)
        cine(self, p, headline("شنو المطلوب؟", size=64),
             [(lower_lab, "rise"), (nodes[0], "pop"),
              (arrows[0], "fade"), (nodes[1], "pop"),
              (arrows[1], "fade"), (nodes[2], "pop"),
              (ask, "rise")])


class S118TransparentAccount(Scene):
    """Helium11-D: the two claim cards are gone. The account
    test reads as its essential questions only, exactly as
    narrated: a written definition of «الثانية بعد النفط» and
    a target year, then the reported 150 million saving --
    annual or once, and where are its baseline and methodology
    -- summed up in one badge: no duration, no methodology."""
    def construct(self):
        # helium12-D: the flat archive slide is gone -- real
        # dollar bundles (the S31 Pexels plate, documented in
        # IMAGE-SOURCES.md) are the hero, «150 مليون دولار» set
        # huge on its strip; definition/target-year and the
        # بلا مدة ولا منهجية badge keep their exact words.
        # helium14-E: background lifted so the dark no longer
        # swallows the left half; the label no longer hangs on
        # a translucent strip cutting across the dollar photo.
        # The card is now one framed object in two clear zones:
        # the bundles photo above, a solid label zone below,
        # split by a gold rule, «150 مليون دولار» centred in
        # its own zone with even padding on every side.
        p = plate("archive.jpg", darken=0.52, tint=0.42, blur=6,
                  focal=(0.5, 0.45),
                  scrims=(("top", 0.92, 0.46), ("bottom", 0.92, 0.52),
                          ("right", 0.86, 0.6)))
        card_x, card_w = -3.6, 5.5
        photo_h, label_h = 3.8, 1.7
        card_top = 2.35
        hero_card = photo_card(
            "../extra-sources/s31-dollar-bundles-pexels-john-guccione.jpg",
            card_w, photo_h, focal=(0.5, 0.42), border=GOLD,
            darken=0.98)
        # photo_card's bbox includes its offset shadow; shift
        # back so the photo itself sits exactly on the card grid
        hero_card.move_to([card_x + 0.045,
                           card_top - photo_h / 2 - 0.045, 0])
        card_shadow = Rectangle(width=card_w,
                                height=photo_h + label_h,
                                fill_color="#050010", fill_opacity=0.55,
                                stroke_width=0)
        card_shadow.move_to([card_x + 0.09,
                             card_top - (photo_h + label_h) / 2
                             - 0.09, 0])
        label_zone = Rectangle(width=card_w, height=label_h,
                               fill_color="#1B0845", fill_opacity=1,
                               stroke_color=GOLD, stroke_width=3.5,
                               stroke_opacity=0.95)
        label_zone.move_to([card_x,
                            card_top - photo_h - label_h / 2, 0])
        gold_rule = Line([card_x - card_w / 2, card_top - photo_h, 0],
                         [card_x + card_w / 2, card_top - photo_h, 0],
                         color=GOLD, stroke_width=6)
        hero_text = rtl_row(bignum("150", size=128, color=GOLD),
                            big("مليون دولار", size=64, color=CREAM),
                            buff=0.36)
        fit(hero_text, 4.9).move_to(label_zone.get_center())
        hero = Group(card_shadow, hero_card, label_zone, gold_rule,
                     hero_text)
        # helium13-B: two clearly separated zones on the right.
        # Upper = the definition/target-year ask in its own
        # plaque; a ruled divider and a clear gap; lower = the
        # reported 150M saving, its badge and questions. The
        # two claims never read as one statement.
        definition = VGroup(
            big("تعريف مكتوب للثانية بعد النفط", size=54, color=GOLD),
            big("وسنة هدف؟", size=54, color="#7CF7E3")
            ).arrange(DOWN, buff=0.24, aligned_edge=RIGHT)
        fit(definition, 6.15).move_to([3.05, 1.86, 0])
        def_plaque = RoundedRectangle(
            corner_radius=0.2, width=6.6, height=definition.height + 0.48,
            fill_color="#2A1450", fill_opacity=0.94,
            stroke_color=GOLD, stroke_width=3.5, stroke_opacity=0.9)
        def_plaque.move_to(definition.get_center())
        divider = Line([6.35, 0.88, 0], [-0.25, 0.88, 0],
                       color=CREAM, stroke_width=5,
                       stroke_opacity=0.8)
        # the badge carries the verdict in one line; the figure
        # itself (150 مليون دولار) is the hero on the bundles
        badge_text = big("بلا مدة ولا منهجية", size=64,
                         color="#1A0B3D")
        fit(badge_text, 6.05).move_to([3.05, 0.14, 0])
        badge = RoundedRectangle(
            corner_radius=0.24, width=6.6,
            height=badge_text.height + 0.46,
            fill_color=GOLD, fill_opacity=1,
            stroke_color=CREAM, stroke_width=3, stroke_opacity=0.95)
        badge.move_to(badge_text.get_center())
        questions = VGroup(
            big("توفير سنوي لو مرة وحدة؟", size=60, color=CREAM),
            big("وين خط الأساس والمنهجية؟", size=60, color="#7CF7E3")
            ).arrange(DOWN, buff=0.62, aligned_edge=RIGHT)
        fit(questions, 6.3).move_to([3.05, -1.95, 0])
        cine(self, p, headline("اختبار الحساب", size=66),
             [(hero, "grow"),
              (Group(def_plaque, definition), "rise"),
              (Group(divider, badge, badge_text), "pop"),
              (questions, "rise")],
             head_x=2.9, head_max_width=6.8)


class S119RealTransaction(Scene):
    """Helium8-D: five plaques and the repeated «معاملة
    بالموبايل» are gone. Exactly THREE numbered steps, in
    narration order (script: «وحدة من تعليقاتكم نعلنها قبل
    الاختبار، وتخلص من الموبايل بلا ورق»), over a lighter
    phone plate so the hand and live phone read as the scene,
    not as a dark backdrop behind cards."""
    def construct(self):
        # helium9-D: plate graded deeper and the phone pushed
        # left, so its app icons stop fighting the step cards.
        # helium14-F4: blurred and darkened much harder -- the
        # headline sat on a crowded phone whose app icons and
        # labels (AppGallery, PayPal, Telegram...) were legible
        # distractions; now the hand/phone read as one scene and
        # no app text survives.
        p = plate("pexels_5807811.jpg", darken=0.64, tint=0.32,
                  focal=(0.58, 0.5), sat=1.1, blur=7,
                  scrims=(("top", 0.95, 0.5), ("bottom", 0.9, 0.5),
                          ("right", 0.94, 0.62), ("left", 0.45, 0.45)))
        steps = []
        for number, name, color, text, y in [
                ("1", "chat-dots-fill", GOLD,
                 "نختارها من تعليقاتكم", 1.2),
                ("2", "megaphone-fill", SKY,
                 "نعلنها قبل الاختبار", -0.4),
                ("3", "phone-fill", TEAL,
                 "تخلص من الموبايل بلا ورق", -2.0)]:
            disc = Circle(radius=0.34, fill_color=color,
                          fill_opacity=1, stroke_color=CREAM,
                          stroke_width=3)
            digit = bignum(number, size=48, color="#1A0B3D")[0]
            digit.move_to(disc.get_center())
            row = rtl_row(VGroup(disc, digit), icon(name, color, 0.95),
                          big(text, size=52, color=CREAM), buff=0.36)
            fit(row, 5.2).move_to([3.5, y, 0])
            # helium9-D: near-opaque deep plaque -- no phone
            # app icon or label may show through behind the words
            steps.append(_plaque(row, color, fill="#0B0120",
                                 opacity=0.97, pad_x=0.55, pad_y=0.34))
        cine(self, p, headline("اختبار واحد يكفي", size=70),
             [(r, "rise") for r in steps],
             head_x=1.6, head_max_width=8.6)


class S120CommentsQuestion(Scene):
    """HeliumB 2026-12-26: the invented options (عراق باس؟ /
    ضرائب توصيل؟) are gone and the headline no longer sits on
    the man's cap. The real closing question, where to answer
    it, and the promise to test it in front of them."""
    def construct(self):
        # helium6-D: bound stacks of transaction files (the paper
        # review itself) instead of the juice vendor, who read as
        # a market stall, not a government transaction. Pexels
        # License, Božo Gunjajević -- documented in
        # build/IMAGE-SOURCES.md (extra-sources table).
        p = side_plate(
            "../extra-sources/"
            "s02-s08-paper-bundles-bound-string-pexels-bozo-gunjajevic.jpg",
            side="right", frac=0.47, darken=0.95, tint=0.1,
            focal=(0.55, 0.5))
        question = VGroup(big("شنو أكثر معاملة", size=84, color=GOLD),
                          big("حكومية تعبّتكم؟", size=84, color=GOLD)
                          ).arrange(DOWN, buff=0.3, aligned_edge=RIGHT)
        fit(question, 6.3).move_to([-3.15, 0.95, 0])
        answer = rtl_row(icon("chat-dots-fill", SKY, 1.05),
                         big("گولولنا بالتعليقات", size=60, color=CREAM),
                         buff=0.4)
        fit(answer, 6.1).next_to(question, DOWN, buff=0.7).align_to(question, RIGHT)
        promise = big("هي اللي نختبرها گدامكم", size=62, color=TEAL)
        fit(promise, 6.3).next_to(answer, DOWN, buff=0.65).align_to(question, RIGHT)
        cine(self, p, headline("سؤال التعليقات", size=70),
             [(question, "write"), (answer, "rise"), (promise, "rise")],
             head_x=-2.15, head_max_width=5.6)



class S121SubscribeReturn(Scene):
    """Helium8-D: the stacked-plaque slide is gone -- a live
    Manim timeline over the bridge lights. A glowing path runs
    RTL from the mid-January return node (gold) through a
    travelling progress dot to the late-February plan-end node
    (sky, dashed remainder); the four narration beats land in
    order: «نرجع بمنتصف كانون الثاني 2027» -> «نتابع تقدّم
    خطة المية يوم» -> «الخطة تنتهي أواخر شباط» -> «والمسودة
    والموازنة بالأرقام المنشورة وقتها». No subscribe here
    (the single ask stays in S124); mid-January is the
    progress check, never the plan's end."""
    def construct(self):
        # helium10-D: bridge plate graded deeper so the pink
        # conditional line keeps AA contrast over the railings
        p = plate("bridge_night.jpg", darken=0.52, tint=0.38,
                  focal=(0.5, 0.55), sat=1.15,
                  scrims=(("top", 0.94, 0.5), ("bottom", 0.92, 0.52),
                          ("left", 0.78, 0.55)))
        path_y = -0.45
        # remainder of the road: dashed, from the traveller to
        # the late-February node (left)
        remainder = DashedVMobject(
            Line([0.1, path_y, 0], [-3.55, path_y, 0], color=SKY,
                 stroke_width=7, stroke_opacity=0.85),
            num_dashes=16)
        # travelled progress: solid gold, right node -> traveller
        progress = Line([3.55, path_y, 0], [0.1, path_y, 0],
                        color=GOLD, stroke_width=9)
        arrow = icon("arrow-left", GOLD, 0.8).move_to(
            [-4.55, path_y, 0])

        def node(x, color):
            ring = Circle(radius=0.44, fill_color="#160636",
                          fill_opacity=0.95, stroke_color=color,
                          stroke_width=8)
            ring.move_to([x, path_y, 0])
            core = Dot([x, path_y, 0], radius=0.16, color=color)
            return VGroup(ring, core)
        node_jan = node(3.55, GOLD)
        node_feb = node(-3.55, SKY)
        traveller = VGroup(
            Circle(radius=0.3, fill_color=TEAL, fill_opacity=0.35,
                   stroke_width=0),
            Dot(radius=0.14, color="#7CF7E3")).move_to(
                [0.1, path_y, 0])
        date_line = VGroup(
            big("نرجع بمنتصف", size=56, color=CREAM),
            rtl_row(big("كانون الثاني", size=56, color=CREAM),
                    bignum("2027", size=76, color=GOLD), buff=0.36)
            ).arrange(DOWN, buff=0.28)
        fit(date_line, 5.4).move_to([3.55, 1.38, 0])
        sub = VGroup(big("نتابع تقدّم", size=54, color="#7CF7E3"),
                     big("خطة المية يوم", size=54, color="#7CF7E3")
                     ).arrange(DOWN, buff=0.28)
        fit(sub, 5.7).move_to([3.55, -2.05, 0])
        # helium9-D: late February stays conditional exactly as
        # narrated («خطة المية يوم لأواخر شباط إذا انحسبت من
        # إعلانها») -- never a bare promised end date
        # helium10-D: light pink, larger -- CORAL at 38 washed
        # out over the lit bridge; wording/content untouched
        cond_a = big("إذا انحسبت", size=46, color="#FFB3C6")
        shift_glyph_subpath(cond_a, 8, 1, -0.02, 0.13)
        cond_b = big("من إعلانها", size=46, color="#FFB3C6")
        shift_glyph_subpath(cond_b, 5, 1, -0.02, 0.13)
        pill = VGroup(big("الخطة تنتهي", size=52, color="#FFD34D"),
                      big("أواخر شباط", size=52, color="#FFD34D"),
                      rtl_row(cond_a, cond_b, buff=0.22)
                      ).arrange(DOWN, buff=0.2)
        # helium9-audit-E: conditional line clear of the Feb node
        # helium10-D: deep plaque behind the whole pill so no
        # bridge light sits directly behind the pink line
        # helium12-audit-4: pill plaque bottom nearly touched the
        # February node ring; raised for a clear gap under it.
        # helium14-F4: lowered again -- the ب dot of the headline
        # «موعد المتابعة» touched the plaque's top edge; a clear
        # gap now sits both above the plaque and below it
        fit(pill, 4.35).move_to([-3.55, 1.22, 0])
        pill = _plaque(pill, "#FFB3C6", fill="#0B0120",
                       opacity=0.88, pad_x=0.42, pad_y=0.22)
        small = VGroup(
            big("والمسودة والموازنة", size=50, color=CREAM),
            big("بالأرقام المنشورة وقتها", size=50, color=CREAM)
            ).arrange(DOWN, buff=0.28)
        fit(small, 5.7).move_to([-3.55, -2.05, 0])
        cine(self, p, headline("موعد المتابعة", size=70),
             [(Group(node_jan, date_line), "rise"),
              (Group(progress, traveller, sub), "rise"),
              (Group(remainder, arrow, node_feb, pill), "rise"),
              (small, "pop")])


class S121aBudgetVotePostponed(Scene):
    """Helium12-E: explicit update card kept in the close
    (moving it to the budget chapter would touch another
    worker's shots05/anim05 and cues). The narration now
    reads it at its closing position: «تحديث: تصويت موازنة
    ألفين وسبعة وعشرين تأجل للثلاثاء، تسعة وعشرين كانون
    الأول، ولم يُصوَّت عليها بعد», just before S121
    («وبالمتابعة…»). Saturday 26 stays as the timeline's
    origin node; no reason the script never gave."""
    def construct(self):
        p = plate("baghdad_skyline.jpg", darken=0.52, tint=0.4,
                  focal=(0.5, 0.45),
                  scrims=(("top", 0.94, 0.46), ("bottom", 0.94, 0.54)))
        line = Line([5.2, -0.08, 0], [-5.2, -0.08, 0], color=CREAM,
                    stroke_width=6, stroke_opacity=0.85)
        # right node: the Saturday session that postponed it
        sat = VGroup(
            rtl_row(big("السبت", size=56, color=CORAL),
                    bignum("26", size=92, color=CORAL), buff=0.32),
            big("كانون الأول", size=48, color=CREAM)
            ).arrange(DOWN, buff=0.24)
        fit(sat, 4.6).move_to([3.9, 1.26, 0])
        # left node: the Tuesday it moved to, plaqued so the
        # 29 December 2026 date is the clear landing point
        tue = VGroup(
            rtl_row(big("الثلاثاء", size=62, color=GOLD),
                    bignum("29", size=104, color=GOLD), buff=0.32),
            rtl_row(big("كانون الأول", size=54, color=CREAM),
                    bignum("2026", size=70, color=GOLD), buff=0.3)
            ).arrange(DOWN, buff=0.24)
        fit(tue, 4.7).move_to([-3.9, 1.26, 0])
        tue = _plaque(tue, GOLD, fill="#0B0120", opacity=0.88,
                      pad_x=0.42, pad_y=0.26)
        dot_r = Circle(radius=0.24, fill_color=CORAL, fill_opacity=1,
                       stroke_color=CREAM, stroke_width=4)
        dot_r.move_to([3.9, -0.08, 0])
        dot_l = Circle(radius=0.24, fill_color=GOLD, fill_opacity=1,
                       stroke_color=CREAM, stroke_width=4)
        dot_l.move_to([-3.9, -0.08, 0])
        arrow = icon("arrow-left", GOLD, 0.95).move_to([0, -0.08, 0])
        # helium12-E: grammar -- صوّت takes على, so the passive
        # is «لم يُصوَّت عليها بعد», exactly as now narrated
        verdict = rtl_row(
            big("موازنة", size=62, color=CREAM),
            bignum("2027", size=82, color=GOLD),
            big("لم يُصوَّت عليها بعد لحد التسجيل", size=62,
                color=CORAL),
            buff=0.36)
        fit(verdict, 11.4).move_to([0.2, -2.0, 0])
        # helium12-E: clear «تحديث» chip in the empty band
        # between the timeline and the verdict, so the card
        # reads as a dated update, not a closing claim
        chip_text = big("تحديث", size=40, color=GOLD)
        chip_text.move_to([0.2, -1.0, 0])
        chip = _plaque(chip_text, GOLD, fill="#0B0120",
                       opacity=0.92, pad_x=0.45, pad_y=0.12)
        head = headline("تأجّل التصويت إلى الثلاثاء", size=68)
        # hamza of إلى nested against its alif foot, not stray
        shift_glyph_subpath(head, 9, 1, 0, 0.2)
        cine(self, p, head,
             [(chip, "pop"), (line, "create"),
              (Group(sat, dot_r), "rise"),
              (arrow, "fade"), (Group(tue, dot_l), "pop"),
              (verdict, "rise")])


class S121bWhoPaysWhoBenefits(Scene):
    """Helium10-D NEW shot at the closing verdict, after S121
    («وبالمتابعة…») and before the comments question S120,
    exactly where the script lands it: «الحسم… ثبتت تشكيلات
    ومناصب؛ وما ثبتت معاملة بلا ورق… منو يدفع؟ أنت. منو
    يستفيد؟ لليوم التشكيلات، وتصير أنت بس بتحقق الاختبارات»).
    Helium12-E: that last clause lands as one quiet line
    under «لليوم التشكيلات», balancing «أنت» opposite it.
    Existing closing shots untouched."""
    def construct(self):
        p = plate("baghdad_night.jpg", darken=0.68, tint=0.34,
                  focal=(0.5, 0.5), sat=1.15,
                  scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.52)))
        pays = VGroup(icon("wallet-fill", CORAL, 1.1),
                      big("منو يدفع؟", size=72, color=CREAM),
                      big("أنت", size=92, color=CORAL)
                      ).arrange(DOWN, buff=0.36)
        fit(pays, 4.8).move_to([3.55, 0.75, 0])
        # helium11-D: «لليوم التشكيلات» lifted from violet to a
        # warm white-yellow, high contrast over the night plate
        # and bright enough to balance «أنت» opposite it
        benefits = VGroup(icon("building-fill", VIOLET, 1.55),
                          big("منو يستفيد؟", size=72, color=CREAM),
                          big("لليوم التشكيلات", size=76, color="#FFF3B0")
                          ).arrange(DOWN, buff=0.36)
        fit(benefits, 4.8).move_to([-3.55, 0.75, 0])
        for _g in (pays, benefits):  # one top line for both icons
            _g.shift([0, 2.55 - _g.get_top()[1], 0])
        divider = Line([0, 2.05, 0], [0, -0.25, 0], color=CREAM,
                       stroke_width=3, stroke_opacity=0.45)
        # helium12-E: quiet conditional line under «لليوم
        # التشكيلات». Helium14-F4: it was small blue type (one
        # 9.25-unit line fitted into 5.6 = effective size ~27);
        # now two stacked cream lines on a plaque via
        # secondary_lines, at a readable effective size, with
        # the two hero columns fitted slightly smaller to pay
        # for the height. Wording unchanged.
        quiet = secondary_lines(["وتصير أنت بس",
                                 "بتحقق الاختبارات"], TEAL,
                                max_width=4.5)
        quiet.next_to(benefits, DOWN, buff=0.32)
        quiet = _plaque(quiet, TEAL, fill="#0B0120", opacity=0.92,
                        pad_x=0.42, pad_y=0.22)
        bottom = VGroup(
            big("ثبتت تشكيلات ومناصب", size=54, color=GOLD),
            big("وما ثبتت معاملة بلا ورق", size=54, color=TEAL)
            ).arrange(DOWN, buff=0.28)
        # helium13-B: bottom lines centred on the frame axis
        # only; wording/content untouched
        fit(bottom, 7.8).move_to([0, -2.88, 0])
        cine(self, p, headline("الحسم", size=76),
             [(pays, "rise"), (divider, "fade"),
              (benefits, "rise"), (quiet, "rise"),
              (bottom, "rise")])



class S122Verdict(Scene):
    """Verdict over a real gavel: three unmet conditions."""
    def construct(self):
        # helium14-F4: darkened/blurred with a hard top scrim --
        # the م of «الحكم» descended onto the gavel's pale band
        # and lost contrast; the gavel stays the hero below
        p = plate("gavel.jpg", darken=0.40, tint=0.50, blur=4,
                  scrims=(("top", 0.96, 0.56), ("bottom", 0.92, 0.52)))
        items = []
        for name, color, text in [
                ("file-earmark-x-fill", CORAL, "بلا قانون خاص"),
                ("wallet-fill", GOLD, "كلفة غير معلنة"),
                ("diagram-3-fill", VIOLET, "صلاحيات مو محسومة")]:
            items.append(VGroup(icon(name, color, 1.25),
                                big(text, size=50, color=CREAM)
                                ).arrange(DOWN, buff=0.38))
        # helium12-audit-4: the three condition labels read as one
        # run-on line; wider row + larger group buff separates them
        row = rtl_row(*items, buff=1.0)
        fit(row, 12.75).move_to([0, -1.35, 0])
        cine(self, p, headline("الحكم بالنتائج", size=72),
             [(i, "rise") for i in items])


class S123Year2015(Scene):
    """Numbers in reading order, RTL: 2015 merged, then 11
    thousand staff, then نحو 9 سنين بلا تثبيت بقانون (نحو right
    of the 9, never split as «9 نحو سنين») — one row, equal
    number size, fitted labels that never touch (helium4-E)."""
    def construct(self):
        p = plate("archive.jpg", darken=0.5, tint=0.4, focal=(0.5, 0.45),
                  scrims=(("top", 0.9, 0.46), ("bottom", 0.92, 0.56)))
        blocks = []
        for number, color, lines in [
                ("2015", CORAL, ["وزارة العلوم", "دُمجت"]),
                # helium10-D: middle column decompressed -- one
                # label line instead of two stacked narrow ones
                ("11", GOLD, ["ألف موظف تحوّلوا"]),
                ("9", CORAL, ["سنين", "بلا تثبيت بقانون"])]:
            if number == "11":
                # helium9-D: «حسب المدى عن مسؤولين بألفين
                # وستطعش» -- the 11 thousand is a reported
                # figure, labelled as such on screen.
                # Helium14-F4: the label was small blue type
                # (effective size ~25 after fitting); now cream/
                # gold, stacked on a plaque at a readable
                # effective size, each part fitted on its own so
                # no fit() silently shrinks the qualifier.
                main_lab = fit(big(lines[0], size=52, color=color),
                               4.15)
                reported = VGroup(
                    big("حسب منقول", size=54, color=CREAM),
                    bignum("2016", size=66, color=GOLD)
                    ).arrange(DOWN, buff=0.10)
                fit(reported, 3.55)
                reported = _plaque(reported, GOLD, fill="#0B0120",
                                   opacity=0.92, pad_x=0.38,
                                   pad_y=0.20)
                reported.next_to(main_lab, DOWN, buff=0.30)
                lab = VGroup(main_lab, *reported.submobjects)
            else:
                lab = VGroup(*[big(t, size=46, color=color)
                               for t in lines]
                             ).arrange(DOWN, buff=0.16)
                fit(lab, 3.55)
            if number == "9":  # «نحو 9 سنين»: نحو sits right of the 9
                head = rtl_row(big("نحو", size=62, color=color),
                               bignum(number, size=132, color=color),
                               buff=0.32)
            elif number == "11":
                # helium7-D: «حوالي 11,000» -- حوالي sits right
                # of the 11, «ألف موظف» stays in the label below
                head = rtl_row(big("حوالي", size=62, color=color),
                               bignum(number, size=132, color=color),
                               buff=0.32)
                fit(head, 3.55)
            else:
                head = bignum(number, size=132, color=color)
            blocks.append(VGroup(head, lab).arrange(DOWN, buff=0.42))
        for block, x in zip(blocks, (4.6, 0, -4.6)):
            # no fit: digits stay equal height; tops aligned so the
            # three numbers sit on one line whatever the label lines
            block.move_to([x, 0.95 - block.height / 2, 0])
        cine(self, p, headline("سابقة خطرة", size=72),
             [(b, "pop") for b in blocks])



class S124EndBridge(Scene):
    """HeliumB 2026-12-26: no empty box and no «قصة 2015» next-
    video promise the narration never made. The close promises
    what the narration promises: the transaction test from the
    phone, followed up mid-January 2027. The right zone carries
    a real phone photo; the left keeps the subscribe pill."""
    def construct(self):
        # helium5-D contrast only (content untouched): brighter
        # dawn plate + plaques behind the promise and both zone
        # labels, brighter teal sublines.
        p = plate("dawn_baghdad.jpg", darken=0.7, tint=0.26,
                  scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.52)))
        promise_main = big("نختبر المعاملة من الموبايل، گدامكم",
                           size=62, color=CREAM)
        promise_sub = rtl_row(
            big("متابعة منتصف كانون الثاني", size=56,
                color="#7CF7E3"),
            bignum("2027", size=74, color=GOLD), buff=0.4)
        # helium6-audit-D: wider buff + raised group so the title's
        # descenders (ب dot, ي dots, م of گدامكم) clear the plaque
        # top edge instead of straddling it; plaque stays in place.
        promise = VGroup(promise_main, promise_sub).arrange(
            DOWN, buff=0.52)
        fit(promise, 9.4).move_to([0.85, 2.6, 0])  # helium6-D: clear of logo

        def zone(x, border):
            panel = RoundedRectangle(corner_radius=0.18, width=5.4,
                                     height=3.04, fill_color="#0D0221",
                                     fill_opacity=0.55,
                                     stroke_color=border, stroke_width=3,
                                     stroke_opacity=0.85)
            panel.move_to([x, -0.85, 0])
            return panel
        nxt_zone = zone(3.35, TEAL)
        # helium8-D: image ONLY (conclusion content untouched) --
        # the POS/payment-terminal photo retired; the zone now
        # carries a phone form being filled beside a paper
        # notebook (Pexels 744461, freestocks.org, Pexels
        # License; IMAGE-SOURCES.md), a government-transaction
        # image, not a checkout. Geometry/promise/subscribe
        # unchanged.
        nxt_photo = photo_card("pexels_744461.jpg", 5.05, 2.72,
                               focal=(0.45, 0.52), border=TEAL)
        nxt_photo.move_to(nxt_zone.get_center())
        nxt_lab = big("اختبار المعاملة", size=56, color="#7CF7E3")
        fit(nxt_lab, 5.3).next_to(nxt_zone, DOWN, buff=0.32)
        sub_zone = zone(-3.35, SKY)
        pill = subscribe_pill("اشتركوا", width=4.3)
        pill.move_to(sub_zone.get_center())
        sub_lab = big("حتى توصلكم المتابعة", size=50, color=CREAM)
        fit(sub_lab, 5.3).next_to(sub_zone, DOWN, buff=0.32)
        cine(self, p, None,
             [(Group(promise_main, _plaque(promise_sub, TEAL)),
               "rise"),
              (Group(nxt_zone, nxt_photo, _plaque(nxt_lab, TEAL)),
               "rise"),
              (Group(sub_zone, pill, _plaque(sub_lab, SKY)), "rise")],
             hold=3.2)
