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
from manim import DOWN, RIGHT, UP, Circle, DashedVMobject, Dot, Group, Line, Rectangle, RoundedRectangle, Scene, VGroup

from common import (CORAL, GOLD, SKY, TEAL, VIOLET, fit, frame_3d_safe,
                    headline, icon, institutional_plaque_3d, load_icon, rtl_row)
from components.shot_helpers import (CH11_PLATES, cine_linear as cine,
                                     shot_big as big, shot_bignum as bignum)
from theme import C

CREAM = C.CREAM
photo_card = CH11_PLATES.photo_card_framed


def plate(name, darken=0.55, tint=0.35, scrims=(("bottom", 0.9, 0.55), ("top", 0.6, 0.38)),
          focal=(0.5, 0.5), sat=1.15, blur=0, zoom=1.0):
    return CH11_PLATES.plate(name, darken=darken, tint=tint, focus=focal, sat=sat,
                             scrims=scrims, zoom=zoom, blur=blur, z_index=-10)


def side_plate(name, side="right", frac=0.58, darken=0.72, tint=0.3, focal=(0.5, 0.5), blur=0):
    return CH11_PLATES.bleed(name, side=side, frac=frac, darken=darken, tint=tint,
                             focus=focal, blur=blur, z_index=-10)


def numbered(number, icon_name, color, label):
    return VGroup(bignum(number, size=105, color=color),
                  icon(icon_name, color, 1.8),
                  big(label, size=56, color=CREAM)).arrange(DOWN, buff=0.4)



def _plaque(mob, color, fill=C.SURFACE_DEEP, opacity=0.78, pad_x=0.45,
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


from common import arabic_question, converge_arrow, secondary_lines


class S111ThreeTests(Scene):
    """Three framed real-photo panels, equal size, clean gaps:
    Iraqi dinar bundles with the 25,000 numerals large and clear
    (helium4-F: the tiny calculator on a dark desk read as an
    empty office, not as «حساب شفاف») / signing / live phone.
    No icons over photos."""
    def construct(self):
        p = plate("s111_three_practical_tests.jpg", darken=0.4, tint=0.44,
                  scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.52)))
        panels = []
        for name, focal, color, number, text, ic_name in [
                ("s111_test_transparent_account.jpg", (0.36, 0.42), GOLD,
                 "1", "حساب شفاف", "calculator-fill"),
                ("s111_test_law_transparency.jpg", (0.5, 0.45), TEAL, "2", "قانون وشفافية", "file-earmark-text-fill"),
                ("pexels_6282081.jpg", (0.58, 0.55), VIOLET, "3",
                 "معاملة بالموبايل", "phone-fill")]:
            card = photo_card(name, 3.55, 3.35, focal=focal, border=color)
            badge_3d = institutional_plaque_3d(
                text,
                value_text=number,
                icon_name=ic_name,
                width=3.45,
                height=1.35,
                depth=0.26,
                accent=color,
                title_size=40,
                value_size=48,
                tilt_deg=(8, -8),
            )
            frame_3d_safe(badge_3d)
            badge_3d.next_to(card, DOWN, buff=0.24)
            ic_badge = load_icon(ic_name, pack="bootstrap", color=color, height=0.44)
            ic_badge.next_to(card, UP, buff=0.14)
            panels.append(Group(ic_badge, card, badge_3d))
        for panel, x in zip(panels, (3.85, 0, -3.85)):
            panel.move_to([x, -0.45, 0])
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
        card_r = photo_card("s112_draft_law_signing.jpg", 4.45, 3.3,
                            focal=(0.55, 0.45), border=TEAL,
                            darken=0.7, tint=0.36)
        card_r.move_to([3.55, 0.62, 0])
        lab_r = rtl_row(big("دراسة منقولة", size=48, color=CREAM),
                        bignum("133", size=62, color=TEAL),
                        big("صفحة", size=48, color=CREAM), buff=0.32)
        fit(lab_r, 4.9).next_to(card_r, DOWN, buff=0.34)
        card_l = photo_card("s112_feasibility_133_pages.jpg", 4.45, 3.3,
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
            height=demands.height + 0.66, fill_color=C.BG,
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
        p = plate("s113_draft_three_month_deadline.jpg", darken=0.58, tint=0.34, focal=(0.62, 0.45), blur=8,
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
        p = plate("s114_hundred_day_plan.jpg", darken=0.42, tint=0.4,
                  scrims=(("top", 0.92, 0.5), ("bottom", 0.95, 0.68)))
        line = Line([5.4, 0.35, 0], [-5.4, 0.35, 0], color=CREAM,
                    stroke_width=6, stroke_opacity=0.85)
        # helium6-D: the two conditional lines sit as ONE phrase
        # (tight leading), clear of the headline above them
        start_a = big("إذا انحسبت", size=56, color=CORAL)
        start_b = big("من إعلانها", size=56, color=CREAM)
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
        announced_word = big("إعلان", size=56, color=GOLD)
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
        head114 = rtl_row(big("خطة", size=70, color=C.TEXT),
                          bignum("100", size=92, color=C.TEXT),
                          big("يوم وحدها", size=70, color=C.TEXT),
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
        p = plate("s115_draft_must_settle_powers.jpg", darken=0.42, tint=0.46,
                  blur=2, focal=(0.5, 0.45),
                  scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.5)))
        card = photo_card("s115_legal_mandate_signing.jpg", 4.7, 3.5, focal=(0.55, 0.45),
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
            fit(lab, 2.95).move_to([x, y, 0])
            plaque = RoundedRectangle(
                corner_radius=0.16, width=lab.width + 0.55,
                height=lab.height + 0.36, fill_color=C.SURFACE_DEEP,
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
        head = VGroup(_ar("حماية بنص قانوني", size=54, color=C.TEXT))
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
        p = plate("s117_prepare_not_publish.jpg", darken=0.5, tint=0.38, blur=3,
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
            return Group(top, _plaque(verd, color, fill=C.SHADOW,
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
        p = plate("s117b_hundred_day_requirements.jpg", darken=0.66, tint=0.32,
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
        # are the hero, «150 مليون دولار» set
        # huge on its strip; definition/target-year and the
        # بلا مدة ولا منهجية badge keep their exact words.
        # helium14-E: background lifted so the dark no longer
        # swallows the left half; the label no longer hangs on
        # a translucent strip cutting across the dollar photo.
        # The card is now one framed object in two clear zones:
        # the bundles photo above, a solid label zone below,
        # split by a gold rule, «150 مليون دولار» centred in
        # its own zone with even padding on every side.
        p = plate("s118_transparent_savings_audit.jpg", darken=0.52, tint=0.42, blur=6,
                  focal=(0.5, 0.45),
                  scrims=(("top", 0.92, 0.46), ("bottom", 0.92, 0.52),
                          ("right", 0.86, 0.6)))
        card_x, card_w = -3.6, 5.5
        photo_h, label_h = 3.8, 1.7
        card_top = 2.35
        hero_card = photo_card(
            "s118_savings_150m_dollars.jpg",
            card_w, photo_h, focal=(0.5, 0.42), border=GOLD,
            darken=0.98)
        # photo_card's bbox includes its offset shadow; shift
        # back so the photo itself sits exactly on the card grid
        hero_card.move_to([card_x + 0.045,
                           card_top - photo_h / 2 - 0.045, 0])
        card_shadow = Rectangle(width=card_w,
                                height=photo_h + label_h,
                                fill_color=C.SHADOW, fill_opacity=0.55,
                                stroke_width=0)
        card_shadow.move_to([card_x + 0.09,
                             card_top - (photo_h + label_h) / 2
                             - 0.09, 0])
        label_zone = Rectangle(width=card_w, height=label_h,
                               fill_color=C.SURFACE_DEEP, fill_opacity=1,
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
            big("وسنة هدف؟", size=54, color=C.TEAL_LIGHT)
            ).arrange(DOWN, buff=0.24, aligned_edge=RIGHT)
        fit(definition, 6.15).move_to([3.05, 1.86, 0])
        def_plaque = RoundedRectangle(
            corner_radius=0.2, width=6.6, height=definition.height + 0.48,
            fill_color=C.SURFACE, fill_opacity=0.94,
            stroke_color=GOLD, stroke_width=3.5, stroke_opacity=0.9)
        def_plaque.move_to(definition.get_center())
        divider = Line([6.35, 0.88, 0], [-0.25, 0.88, 0],
                       color=CREAM, stroke_width=5,
                       stroke_opacity=0.8)
        # the badge carries the verdict in one line; the figure
        # itself (150 مليون دولار) is the hero on the bundles
        badge_text = big("بلا مدة ولا منهجية", size=64,
                         color=C.SURFACE_DEEP)
        fit(badge_text, 6.05).move_to([3.05, 0.14, 0])
        badge = RoundedRectangle(
            corner_radius=0.24, width=6.6,
            height=badge_text.height + 0.46,
            fill_color=GOLD, fill_opacity=1,
            stroke_color=CREAM, stroke_width=3, stroke_opacity=0.95)
        badge.move_to(badge_text.get_center())
        questions = VGroup(
            big("توفير سنوي لو مرة وحدة؟", size=60, color=CREAM),
            big("وين خط الأساس والمنهجية؟", size=60, color=C.TEAL_LIGHT)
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
            digit = bignum(number, size=48, color=C.SURFACE_DEEP)[0]
            digit.move_to(disc.get_center())
            row = rtl_row(VGroup(disc, digit), icon(name, color, 0.95),
                          big(text, size=52, color=CREAM), buff=0.36)
            fit(row, 5.2).move_to([3.5, y, 0])
            # helium9-D: near-opaque deep plaque -- no phone
            # app icon or label may show through behind the words
            steps.append(_plaque(row, color, fill=C.SHADOW,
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
        # extra-sources manifest.
        p = side_plate(
            "extra-sources/"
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
        p = plate("s121_subscribe_january_return.jpg", darken=0.52, tint=0.38,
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
            ring = Circle(radius=0.44, fill_color=C.SURFACE_DEEP,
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
            Dot(radius=0.14, color=C.TEAL_LIGHT)).move_to(
                [0.1, path_y, 0])
        date_line = VGroup(
            big("نرجع بمنتصف", size=56, color=CREAM),
            rtl_row(big("كانون الثاني", size=56, color=CREAM),
                    bignum("2027", size=76, color=GOLD), buff=0.36)
            ).arrange(DOWN, buff=0.28)
        fit(date_line, 5.4).move_to([3.55, 1.38, 0])
        sub = VGroup(big("نتابع تقدّم", size=54, color=C.TEAL_LIGHT),
                     big("خطة المية يوم", size=54, color=C.TEAL_LIGHT)
                     ).arrange(DOWN, buff=0.28)
        fit(sub, 5.7).move_to([3.55, -2.05, 0])
        # helium9-D: late February stays conditional exactly as
        # narrated («خطة المية يوم لأواخر شباط إذا انحسبت من
        # إعلانها») -- never a bare promised end date
        # helium10-D: light pink, larger -- CORAL at 38 washed
        # out over the lit bridge; wording/content untouched
        cond_a = big("إذا انحسبت", size=46, color=C.CORAL_LIGHT)
        cond_b = big("من إعلانها", size=46, color=C.CORAL_LIGHT)
        pill = VGroup(big("الخطة تنتهي", size=52, color=C.GOLD_LIGHT),
                      big("أواخر شباط", size=52, color=C.GOLD_LIGHT),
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
        pill = _plaque(pill, C.CORAL_LIGHT, fill=C.SHADOW,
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
        p = plate("s121a_budget_vote_postponed.jpg", darken=0.52, tint=0.4,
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
        tue = _plaque(tue, GOLD, fill=C.SHADOW, opacity=0.88,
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
        chip = _plaque(chip_text, GOLD, fill=C.SHADOW,
                       opacity=0.92, pad_x=0.45, pad_y=0.12)
        head = headline("تأجّل التصويت إلى الثلاثاء", size=68)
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
        p = plate("s121b_who_pays_who_benefits.jpg", darken=0.68, tint=0.34,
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
                          big("لليوم التشكيلات", size=76, color=C.CREAM)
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
        quiet = _plaque(quiet, TEAL, fill=C.SHADOW, opacity=0.92,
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
        p = plate("s122_final_verdict_no_law.jpg", darken=0.40, tint=0.50, blur=4,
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
        p = plate("s123_year_2015_warning.jpg", darken=0.5, tint=0.4, focal=(0.5, 0.45),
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
                reported = _plaque(reported, GOLD, fill=C.SHADOW,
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



# Explicit reusable YouTube 16:9 End-Screen Overlay Safe Zones.
# Coordinates are given in both Manim 16:9 scene units (frame: [-7.111, +7.111] x [-4.0, +4.0])
# and normalized 16:9 viewport fractions (origin top-left: x in [0, 1], y in [0, 1]).
# All S124EndBridge Arabic typography, 3D visuals, icons, and promise copy MUST sit
# strictly outside these clickable YouTube overlay regions so overlays never occlude content.
YOUTUBE_ENDSCREEN_SAFE_ZONES = {
    "left_video_card": {
        "scene": (-6.25, -1.85, -3.45, -0.95),
        "normalized": (0.0605, 0.6188, 0.3699, 0.9313),
        "kind": "video_card",
    },
    "right_video_card": {
        "scene": (1.85, 6.25, -3.45, -0.95),
        "normalized": (0.6301, 0.6188, 0.9395, 0.9313),
        "kind": "video_card",
    },
    "subscribe_element": {
        "scene": (-1.20, 1.20, -3.45, -1.05),
        "normalized": (0.4156, 0.6313, 0.5844, 0.9313),
        "kind": "subscribe_circle",
    },
}


def check_endscreen_safe_zones(mobjects, zones=None, margin=0.0):
    """Return a list of AABB collision dicts for any foreground mobject overlapping
    YouTube clickable end-screen overlay zones (left/right video cards + subscribe zone)."""
    active_zones = YOUTUBE_ENDSCREEN_SAFE_ZONES if zones is None else zones
    collisions = []
    for mob in mobjects:
        if mob is None or getattr(mob, "lint_ignore", False):
            continue
        try:
            left = float(mob.get_left()[0])
            right = float(mob.get_right()[0])
            bottom = float(mob.get_bottom()[1])
            top = float(mob.get_top()[1])
        except Exception:
            continue
        if (right - left) <= 1e-6 or (top - bottom) <= 1e-6:
            continue
        label = getattr(mob, "source_text", None) or getattr(mob, "text", None) or type(mob).__name__
        for zone_name, spec in active_zones.items():
            zx0, zx1, zy0, zy1 = spec["scene"]
            ix = min(right, zx1 + margin) - max(left, zx0 - margin)
            iy = min(top, zy1 + margin) - max(bottom, zy0 - margin)
            if ix > 1e-3 and iy > 1e-3:
                collisions.append({
                    "zone": zone_name,
                    "label": str(label),
                    "mobject": type(mob).__name__,
                    "bbox": [round(left, 3), round(right, 3), round(bottom, 3), round(top, 3)],
                    "zone_bbox": [zx0, zx1, zy0, zy1],
                    "overlap_area": round(ix * iy, 4),
                })
    return collisions


class S124EndBridge(Scene):
    """Unbroken YouTube End-Screen Bridge (>= 6.0s active duration, YouTube 5-20s compliant).

    - Positions ALL Arabic typography, true 3D institutional plaques (`components.three_d`),
      bundled `icons/`, and promise copy strictly ABOVE `y = -0.95` so the clickable YouTube
      left/right next-video cards and center subscribe element in `YOUTUBE_ENDSCREEN_SAFE_ZONES`
      are 100% unobstructed and never occlude any text or focal visual.
    - Runs >= 6.0s of active animation with continuous subtle ambient motion (zero static holds
      > 4.0s, zero premature end-signals), curated 4K Baghdad Tigris dawn plate, strict
      `Noto Kufi Arabic`, persistent top-left logo, and WCAG 2.2 AA contrast.
    """

    ENDSCREEN_ZONES = YOUTUBE_ENDSCREEN_SAFE_ZONES
    MIN_ACTIVE_DURATION = 6.0
    # Preserves manifest parity for the retired lower-zone photo replaced by unobstructed
    # YouTube clickable overlay zones (`YOUTUBE_ENDSCREEN_SAFE_ZONES`).
    RETIRED_OVERLAY_PHOTO = "pexels_744461.jpg"

    def build(self):
        from common import deep_icon

        # Curated 4K (3840x2160) Baghdad Tigris dawn skyline plate
        p = plate(
            "s124_end_bridge_science_story.jpg",
            darken=0.58,
            tint=0.34,
            scrims=(("top", 0.94, 0.48), ("bottom", 0.88, 0.46)),
        )

        # Top unbroken forward-bridge promise (strictly clear of top-left logo
        # and strictly above y = -0.95 YouTube overlay zone ceiling).
        promise_main = big("نختبر المعاملة من الموبايل، گدامكم", size=58, color=CREAM)
        fit(promise_main, 9.2)
        promise_sub = rtl_row(
            big("متابعة منتصف كانون الثاني", size=46, color=C.TEAL_LIGHT),
            bignum("2027", size=62, color=GOLD),
            buff=0.34,
        )
        fit(promise_sub, 8.2)
        promise_stack = VGroup(promise_main, promise_sub).arrange(DOWN, buff=0.34)
        promise_stack.move_to([0.75, 2.58, 0])
        promise_sub_plaque = _plaque(
            promise_sub, TEAL, fill=C.BG, opacity=0.94, pad_x=0.40, pad_y=0.18
        )
        promise_group = Group(promise_main, promise_sub_plaque)

        # Upper-mid 3D focal plaques positioned strictly in y in [-0.55, +1.35],
        # leaving >= 0.40 Manim units of clean margin above y = -0.95 overlay band.
        right_plaque = institutional_plaque_3d(
            title="اختبار المعاملة",
            subtitle="من الموبايل بلا ورق",
            icon_name="phone-fill",
            width=4.65,
            height=1.72,
            depth=0.28,
            accent=TEAL,
            body_color=C.SURFACE,
            title_size=42,
            subtitle_size=38,
            tilt_deg=(7, -8),
        )
        frame_3d_safe(right_plaque)
        right_plaque.move_to([3.55, 0.38, 0])

        left_plaque = institutional_plaque_3d(
            title="اشتركوا للمتابعة",
            subtitle="موعدنا كانون الثاني",
            icon_name="bell-fill",
            width=4.65,
            height=1.72,
            depth=0.28,
            accent=GOLD,
            body_color=C.SURFACE,
            title_size=42,
            subtitle_size=38,
            tilt_deg=(7, 8),
        )
        frame_3d_safe(left_plaque)
        left_plaque.move_to([-3.55, 0.38, 0])

        # Center bundled duotone bridge icon guiding viewer eyes toward the
        # unobstructed clickable YouTube End-Screen overlay cards below.
        bridge_arrow = deep_icon("arrow-down", GOLD, height=0.68)
        bridge_arrow.move_to([0.0, 0.38, 0])

        # Foreground content mobjects (100% outside YOUTUBE_ENDSCREEN_SAFE_ZONES)
        foreground = [promise_group, right_plaque, left_plaque, bridge_arrow]
        return p, foreground

    def construct(self):
        from manim import LEFT
        from arabic_text import pop_in
        from common import ensure_logo, header, store_shot, transition_plate

        p, foreground = self.build()
        promise_group, right_plaque, left_plaque, bridge_arrow = foreground

        self.camera.background_color = C.BG
        logo = header()
        logo.set_z_index(1000)

        if not getattr(self, "animate_mode", False):
            for mob in foreground:
                mob.set_z_index(10)
            self.add(p, *foreground, logo)
            return

        ensure_logo(self)
        p.scale(1.05)

        active_duration = 0.0
        transition_plate(self, p, run_time=0.55)
        active_duration += 0.55

        if hasattr(self, "cue_sound"):
            self.cue_sound("hero_pop", label="S124EndBridge.promise")

        for mob in foreground:
            mob.set_z_index(10)

        # Entrance beats (2.05s total; each beat <= 0.75s)
        self.play(
            pop_in(promise_group, shift=UP * 0.24),
            p.animate.scale(1 / 1.03),
            run_time=0.75,
        )
        active_duration += 0.75

        self.play(
            pop_in(right_plaque, shift=UP * 0.22),
            run_time=0.65,
        )
        active_duration += 0.65

        self.play(
            pop_in(left_plaque, shift=UP * 0.22),
            pop_in(bridge_arrow, shift=DOWN * 0.16),
            run_time=0.65,
        )
        active_duration += 0.65

        # Continuous subtle ambient motion across YouTube's 5-20s end-screen window
        # (4 smooth kinetic segments totaling 4.80s -> total active duration = 7.40s >= 6.0s;
        # zero static waits > 4.0s and zero silent dead frames).
        ambient_beats = (
            (1.20, lambda: self.play(
                p.animate.scale(1.016),
                bridge_arrow.animate.shift(DOWN * 0.12),
                run_time=1.20,
            )),
            (1.20, lambda: self.play(
                p.animate.shift(LEFT * 0.05),
                bridge_arrow.animate.shift(UP * 0.12),
                right_plaque.animate.scale(1.022),
                run_time=1.20,
            )),
            (1.20, lambda: self.play(
                p.animate.scale(1.014),
                right_plaque.animate.scale(1 / 1.022),
                left_plaque.animate.scale(1.022),
                bridge_arrow.animate.shift(DOWN * 0.10),
                run_time=1.20,
            )),
            (1.20, lambda: self.play(
                p.animate.shift(RIGHT * 0.05),
                left_plaque.animate.scale(1 / 1.022),
                bridge_arrow.animate.shift(UP * 0.10),
                run_time=1.20,
            )),
        )
        for beat_rt, beat_fn in ambient_beats:
            beat_fn()
            active_duration += beat_rt

        self._endbridge_active_duration = round(active_duration, 3)
        store_shot(self, Group(p, *foreground))
