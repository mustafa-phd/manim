"""Chapter 9 (S66-S76) — radical rebuild after visual evaluator 75.6.

Same rules as chapter 8: no section chip, no sources footer, few
words, one hero colour, relevant real photo per shot (mouse, neon
restaurant and garish lab bottles retired), big icons, equal labels,
lines centre-to-centre, documents with measured padding (text never
touches ruled lines, seal or edge), sound arcs on the side the
megaphone actually points. Named people are text only.
Word sync: build/cues-ch08_10.md. Licences: SOURCES-ch08_10.md.
"""
import math

from manim import (DOWN, LEFT, RIGHT, UP, Arc, Circle, Dot, Group, Line,
                   MoveAlongPath, Rectangle, RoundedRectangle, Scene, VGroup)

from common import CORAL, GOLD, SKY, TEAL, VIOLET, headline, icon, rtl_row
from realmedia import bg, card, glow, split
from shots08_structure import (A, CREAM, INK, big, bignum, cine,
                               count_motion, counter, decree_chip,
                               disc_node, doc_obj, fit, head_q, link,
                               node, plate, pulse, qmark, trim_link)



# ------------------------------------------------------------------
# helium14-F3 shared components (registered in ../STANDARDS.md §2).
# Every later chapter imports these instead of re-deriving a pill,
# a badge offset or a divider per shot -- the recurring F3 defects
# (badge on hero, text on busy photo, vertical stub read as "!").

def label_plate(mob, color=GOLD, pad_x=0.38, pad_y=0.22,
                opacity=0.90, radius=0.28):
    """Contrast plate sized FROM the measured label + fixed padding.

    The label keeps its font size; the plate grows around it, so a
    long label can never be shrunk below the floor to fit a box."""
    bg = RoundedRectangle(
        corner_radius=radius, width=mob.width + 2 * pad_x,
        height=mob.height + 2 * pad_y, fill_color="#12002B",
        fill_opacity=opacity, stroke_color=color, stroke_width=3)
    bg.move_to(mob.get_center())
    return Group(bg, mob)


def badge_clear(badge, host, clearance=0.18, y=None):
    """Place a badge wholly OUTSIDE its host's right edge.

    Centre = host right + clearance + badge half-width, so the badge
    can touch neither the host's icon nor its label at any size."""
    x = host.get_right()[0] + clearance + badge.width / 2
    badge.move_to([x, host.get_top()[1] if y is None else y, 0])
    return badge


def divider(color=GOLD, width=1.35):
    """Horizontal rule between stacked lines. A vertical stub with
    end dots reads as a lone "!" (S74) and is banned between lines."""
    return Line([-width / 2, 0, 0], [width / 2, 0, 0],
                color=color, stroke_width=5, stroke_opacity=0.9)


def safe_clamp(mob, margin=0.42):
    """Shift a settled group inside the title-safe frame."""
    dx = dy = 0.0
    if mob.get_right()[0] > 7.11 - margin:
        dx = 7.11 - margin - mob.get_right()[0]
    if mob.get_left()[0] < -7.11 + margin:
        dx = -7.11 + margin - mob.get_left()[0]
    if mob.get_top()[1] > 4.0 - margin:
        dy = 4.0 - margin - mob.get_top()[1]
    if mob.get_bottom()[1] < -4.0 + margin:
        dy = -4.0 + margin - mob.get_bottom()[1]
    if dx or dy:
        mob.shift([dx, dy, 0])
    return mob


class S66NoExplanation(Scene):
    """helium10-C semantics fix: the paper-stack/folder photo is
    retired -- a thick stack of files contradicted «صفحة الجواب
    فارغة». The hero is now ONE blank official answer page:
    headed «الجواب الرسمي», ruled lines with nothing written on
    them, and a single ؟ where the answer should be. Script
    line 51: «بلا تفسير رسمي منشور»."""
    def construct(self):
        # helium11-C: plate was near-full brightness, so the coral
        # line sat pink-on-pale-grey. Darken/tint the room and lift
        # the pink itself; cream line and page unchanged.
        p = bg(A + "empty_office.jpg", darken=0.60, tint=0.30,
               scrims=(("top", 0.72, 0.38), ("bottom", 0.78, 0.46),
                       ("left", 0.80, 0.62)))
        cx, cy, cw, ch = 3.7, -0.65, 4.4, 4.6
        halo = glow((251, 113, 133), width=6.0, alpha=110)
        halo.move_to([cx, cy, 0])
        shadow = RoundedRectangle(corner_radius=0.14, width=cw,
                                  height=ch, fill_color="#050010",
                                  fill_opacity=0.55, stroke_width=0)
        shadow.move_to([cx + 0.16, cy - 0.16, 0])
        page = RoundedRectangle(corner_radius=0.14, width=cw,
                                height=ch, fill_color="#FFF6E0",
                                fill_opacity=1, stroke_color=CORAL,
                                stroke_width=5)
        page.move_to([cx, cy, 0])
        page_head = big("الجواب الرسمي", size=52, color=INK)
        fit(page_head, cw - 1.0).move_to([cx, cy + 1.72, 0])
        head_rule = Line([cx - cw / 2 + 0.45, cy + 1.28, 0],
                         [cx + cw / 2 - 0.45, cy + 1.28, 0],
                         color=CORAL, stroke_width=5,
                         stroke_opacity=0.85)
        # empty ruled lines: the answer that was never written
        ruled = VGroup(*[Line([cx - cw / 2 + 0.45, cy + dy, 0],
                              [cx + cw / 2 - 0.45, cy + dy, 0],
                              color="#C9B98F", stroke_width=4,
                              stroke_opacity=0.9)
                         for dy in (0.72, 0.14, -0.44)])
        q = big("؟", size=165, color=CORAL).move_to([cx, cy - 1.45, 0])
        answer_page = Group(shadow, page, page_head, head_rule,
                            ruled, q)
        answer_page.rotate(-0.03)
        words = VGroup(big("بلا تفسير", size=84, color="#FFA4B8"),
                       big("رسمي منشور", size=84, color=CREAM))
        words.arrange(DOWN, buff=0.30)
        fit(words, 6.4).move_to([-3.45, 0.35, 0])
        def go(scene):
            scene.play(q.animate.scale(1.14), run_time=0.42)
            scene.play(q.animate.scale(1 / 1.14), run_time=0.42)
            scene.play(answer_page.animate.scale(1.03), run_time=0.5)
            scene.play(answer_page.animate.scale(1 / 1.03),
                       run_time=0.5)
        cine(self, p, head_q("ليش اختفت؟", size=76),
             [halo, answer_page, words], motion=go)

class S67Founded2003(Scene):
    """Timeline over a B&W old computer room: equal years above the
    line, equal labels below, traveller runs the line."""
    def construct(self):
        p = plate("datacenter2.jpg", darken=0.55, tint=0.5)
        pts = [[4.9, -1.35, 0], [0.2, -1.35, 0], [-4.5, -1.35, 0]]
        path = link(pts[0], pts[2], GOLD, 0.9, 7)
        stops = [("2003", GOLD, "تأسيس", pts[0]),
                 ("2015", SKY, "دمج بالتعليم العالي", pts[1]),
                 # helium8-B: name WHAT disappeared, in the
                 # evaluator's exact words -- «اختفى اسم العلوم
                 # من الموقع» (script: واختفاء «العلوم
                 # والتكنولوجيا» من واجهة الموقع).
                 ("2026", CORAL, "اختفى اسم|العلوم من الموقع", pts[2])]
        chunks = [path]
        for year, col, lab, pos in stops:
            if "|" in lab:
                # helium13-E: «اختفى اسم العلوم من الموقع» on
                # two balanced bigger lines, clear of the line
                l1, l2 = lab.split("|")
                label = VGroup(big(l1, size=54, color=CREAM),
                               big(l2, size=54, color=CORAL)
                               ).arrange(DOWN, buff=0.14)
                fit(label, 3.95).move_to([pos[0], -2.62, 0])
            else:
                label = fit(big(lab, size=44, color=CREAM),
                            3.95).move_to([pos[0], -2.4, 0])
            chunks.append(VGroup(
                Circle(radius=0.3, stroke_color=col, stroke_width=6,
                       fill_color="#12002B", fill_opacity=0.9).move_to(pos),
                Dot(pos, radius=0.1, color=col),
                bignum(year, size=104, color=col).move_to([pos[0], 0.45, 0]),
                label))
        traveller = Dot(pts[0], radius=0.14, color=CREAM)
        chunks.append(traveller)

        def go(scene):
            scene.play(MoveAlongPath(traveller, Line(pts[0], pts[2])),
                       run_time=1.7)
        cine(self, p, headline("أقدم بهواي", size=68), chunks, motion=go)




class S68Merged2015(Scene):
    """Iraqi background (Antar Square, Baghdad: palms, statue, sky)
    instead of the European street; no faces under any text. One
    hero number, 2015 a quiet cream tag. One accent (gold)."""
    def construct(self):
        p = plate("../ch05_07/antar_square.jpg", darken=0.78, tint=0.32)
        approx = big("حوالي", size=52, color=CREAM).move_to([5.05, 1.72, 0])
        total = counter(11000, size=170, color=GOLD).move_to([3.35, 0.1, 0])
        who = big("موظف", size=58, color=CREAM).move_to([3.35, -1.35, 0])
        # helium9-C: the 11,000 is reported, not asserted --
        # «حسب منقول 2016» (script: حسب المدى عن مسؤولين
        # بألفين وستطعش) directly under حوالي 11,000 موظف.
        attrib = rtl_row(big("حسب منقول", size=38, color=SKY),
                         bignum("2016", size=46, color=SKY), buff=0.26)
        fit(attrib, 4.4).move_to([3.35, -2.32, 0])
        divider = link([-0.55, 1.6, 0], [-0.55, -2.4, 0], GOLD, 0.5, 5)
        year = bignum("2015", size=100, color=CREAM).move_to([-3.9, 0.55, 0])
        merged = big("دمج بالتعليم العالي", size=46, color=CREAM)
        merged.move_to([-3.75, -0.85, 0])
        cine(self, p, headline("وزارة العلوم والتكنولوجيا", size=62),
             [approx, total, who, attrib, divider, year, merged],
             motion=count_motion(total, 11000, 1.4))


class S69NineYears(Scene):
    """helium5-B: reading order is the sentence -- نحو (right)
    9 سنين, then بلا قانون beneath -- between 2015 الدمج
    (right) and 2024 قانون 17 (left). Script line 53:
    «بقى الدمج بلا تثبيت بقانون نحو تسع سنين»."""
    def construct(self):
        p = plate("baghdad_nasa.jpg", darken=0.88, tint=0.28)
        y1 = VGroup(bignum("2015", size=104, color=CORAL),
                    big("الدمج", size=50, color=CORAL))
        y1.arrange(DOWN, buff=0.26).move_to([5.0, -0.75, 0])
        y2 = VGroup(bignum("2024", size=104, color=TEAL),
                    rtl_row(big("قانون", size=50, color=TEAL),
                            bignum("17", size=74, color=TEAL), buff=0.2))
        y2.arrange(DOWN, buff=0.26).move_to([-4.7, -0.75, 0])
        span = VGroup(link([3.55, -0.75, 0], [-3.25, -0.75, 0], GOLD, 0.35, 5),
                      *[Dot([3.55 - i * 0.85, -0.75, 0], radius=0.075,
                            color=GOLD) for i in range(9)])
        nine = counter(9, size=235, color=GOLD)
        hero = rtl_row(big("نحو", size=72, color=CREAM), nine,
                       big("سنين", size=72, color=CREAM), buff=0.42)
        hero.move_to([0.15, 1.05, 0])
        lab = big("بلا قانون", size=64, color=CORAL)
        lab.move_to([0.15, -2.05, 0])
        cine(self, p, headline("الفجوة القانونية", size=68),
             [y1, hero, y2, span, lab], motion=count_motion(nine, 9, 1.1))

class S70Law17(Scene):
    """Fix3 2026-12-25: real signing hand/pen hero (bright, indigo
    grade -- no muddy brown blur); «قانون 17 / 2024» is ONE unit on
    the right and a single trunk forks from it to the two results,
    so the lines read law -> two outcomes, never 17->one, 2024->other.
    Result labels measured inside the safe area."""
    def construct(self):
        p = plate("signing_directive_fix.jpg", darken=0.52, tint=0.42)
        # evaluator 2026-12-26: at size 215 the tabular advance of
        # «1» left a 0.56-unit gap, so 17 read as two separate
        # numbers. Kern the 7 left by 0.42 so it reads as one number.
        num17 = bignum("17", size=215, color=GOLD)
        for layer in num17.submobjects:
            layer.submobjects[1].shift(LEFT * 0.42)
        law = rtl_row(big("قانون", size=62, color=CREAM),
                      num17,
                      buff=0.28).move_to([3.75, 1.0, 0])
        year = bignum("2024", size=98, color=CREAM).move_to([3.75, -0.95, 0])
        results = [disc_node("دمج مثبّت", TEAL, [-3.55, 1.15, 0],
                             "mortarboard-fill", size=46, r=0.74,
                             icon_h=0.92),
                   disc_node("هيئة البحث العلمي", SKY, [-3.55, -1.55, 0],
                             "beaker-fill", size=42, r=0.74, icon_h=0.92)]
        trunk_x, trunk_y = 0.75, 0.02
        # trunk starts at the measured foot of the «1» (kerned 17
        # recentred, so a hard-coded x would detach from the digit)
        foot_x = law[0][0].submobjects[0].get_left()[0] + 0.30
        branches = VGroup(
            link([foot_x, trunk_y, 0], [trunk_x, trunk_y, 0], GOLD, 0.9, 7),
            link([trunk_x, trunk_y, 0], [-2.81, 1.15, 0], TEAL, 0.85, 6),
            link([trunk_x, trunk_y, 0], [-2.81, -1.55, 0], SKY, 0.85, 6),
            Dot([foot_x, trunk_y, 0], radius=0.11, color=GOLD),
            Dot([trunk_x, trunk_y, 0], radius=0.12, color=GOLD),
            Dot([-2.81, 1.15, 0], radius=0.11, color=TEAL),
            Dot([-2.81, -1.55, 0], radius=0.11, color=SKY))

        def go(scene):
            scene.play(law.animate.scale(1.07), run_time=0.45)
            scene.play(law.animate.scale(1 / 1.07), run_time=0.45)
            pulse(*results)(scene)
        cine(self, p, headline("قانون واحد… نتيجتان", size=64),
             [law, year, branches, *results], motion=go)

class S71FourThousand(Scene):
    """One living element (the Mutanabbi crowd from behind, Baghdad)
    and half the text: the 4000 hero, who they are, and the
    2024-2026 bar. Nothing else. One accent (gold).
    helium4-C contrast: the gold zeros sat on the orange crowd at
    the same luminance; a deep-indigo backing panel (the disc
    language of ch08-10) now sits behind حوالي/4000/موظف وباحث
    so every digit reads at full contrast."""
    def construct(self):
        p = plate("mutanabbi_backs.jpg", darken=0.66, tint=0.4)
        # helium7-C: «حسب الكوادر» attribution under the figure
        # (their own count, no published staffing table), and the
        # backing frame drops/shrinks so its top edge clears the
        # headline with real air (was 0.18 below the title dots).
        # helium11-audit-3: حوالي straddled the backing's top
        # border; drop it and the counter clear inside the frame.
        total = counter(4000, size=160, color=GOLD).move_to([2.75, 0.02, 0])
        who = big("موظف وباحث", size=50, color=CREAM).move_to([2.75, -1.02, 0])
        attrib = big("حسب الكوادر", size=44, color=SKY)
        attrib.move_to([2.75, -1.72, 0])
        # F3: ي dots sat on the first 0 -- حوالي on its own line,
        # measured clear of the counter top (gap > 0.30)
        approx = big("حوالي", size=48, color=CREAM).move_to([5.05, 1.62, 0])
        backing = RoundedRectangle(
            corner_radius=0.18, width=total.width + 1.9, height=4.45,
            fill_color="#12002B", fill_opacity=0.86, stroke_color=GOLD,
            stroke_width=4, stroke_opacity=0.65).move_to([3.35, -0.02, 0])
        y1 = bignum("2024", size=66, color=CREAM).move_to([-1.9, -0.35, 0])
        y2 = bignum("2026", size=66, color=CREAM).move_to([-5.15, -0.35, 0])
        bar = VGroup(link([-5.15, -1.35, 0], [-1.9, -1.35, 0], GOLD, 0.9, 9),
                     Dot([-1.9, -1.35, 0], radius=0.12, color=GOLD),
                     Dot([-5.15, -1.35, 0], radius=0.12, color=GOLD))

        traveller = Dot([-1.9, -1.35, 0], radius=0.15, color=CREAM)

        def go(scene):
            count_motion(total, 4000, 1.2)(scene)
            scene.play(MoveAlongPath(traveller,
                                     Line([-1.9, -1.35, 0], [-5.15, -1.35, 0])),
                       run_time=1.2)
        cine(self, p, headline("ما لحگت تستقر", size=68),
             [backing, total, approx, who, attrib, y1, bar, traveller, y2],
             motion=go)



class S72Protests(Scene):
    """helium7-C: the Tahrir/Freedom-Monument protest photo is
    retired -- it visually claimed a protest event that was not
    the staff's. Neutral university gate instead: College of
    Agriculture, University of Baghdad (Jadriya), CC0, documented
    in SOURCES-ch08_10; tagged صورة تعبيرية on screen, never
    presented as the staff's own demonstration. The two spoken
    fears sit at the bottom corners, megaphone disc between them."""
    def construct(self):
        p = plate("univ_gate_baghdad.jpg", darken=0.72, tint=0.34)
        fear1 = big("بلا قانون منظّم", size=44, color=CREAM)
        fear1.move_to([4.15, -3.0, 0])
        fear2 = big("خوف على المخصصات", size=44, color=CORAL)
        fear2.move_to([-3.6, -3.0, 0])
        tag_t = big("بوابة جامعية · صورة تعبيرية", size=34, color=CREAM)
        tag_bg = RoundedRectangle(
            corner_radius=0.14, width=tag_t.width + 0.6,
            height=tag_t.height + 0.36, fill_color="#12002B",
            fill_opacity=0.90, stroke_color=GOLD, stroke_width=3)
        tag = Group(tag_bg, tag_t)
        tag_t.move_to(tag_bg.get_center())
        tag.shift([6.55 - tag.get_right()[0], 1.86 - tag.get_center()[1], 0])
        mega = Group(glow((251, 113, 133), width=3.2, alpha=130)
                     .move_to([0.2, -2.95, 0]),
                     Circle(radius=0.52, fill_color="#12002B",
                            fill_opacity=0.88, stroke_color=CORAL,
                            stroke_width=6).move_to([0.2, -2.95, 0]),
                     icon("megaphone-fill", CORAL, 0.66)
                     .move_to([0.2, -2.95, 0]))

        def go(scene):
            for mob in (fear1, mega, fear2):
                scene.play(mob.animate.scale(1.14), run_time=0.38)
                scene.play(mob.animate.scale(1 / 1.14), run_time=0.38)
        cine(self, p, headline("الكوادر بالجادرية", size=70),
             [tag, fear1, mega, fear2], motion=go)

class S73PmGuarantee(Scene):
    """Real directive paper, pen and signature; a red ضمانة stamp
    strikes the page and a small X sits beside مو بقانون."""
    def construct(self):
        p = plate("signing_directive_fix.jpg", darken=0.9, tint=0.16)
        # helium12-F: the office travels with the name -- رئيس
        # الوزراء as a gold title line right-aligned over علي
        # الزيدي, so the guarantee reads as the PM's, not a bare
        # personal name.
        identity = VGroup(big("رئيس الوزراء", size=44, color=GOLD),
                          big("علي الزيدي", size=72, color=CREAM))
        identity.arrange(DOWN, buff=0.18, aligned_edge=RIGHT)
        identity.move_to([3.85, 1.55, 0])
        keep = big("بقاء المخصصات", size=58, color=CREAM)
        keep.move_to([3.85, -0.12, 0])
        stamp = VGroup(
            Circle(radius=1.48, stroke_color=CORAL, stroke_width=10,
                   fill_color="#2A0208", fill_opacity=0.42),
            Circle(radius=1.26, stroke_color=CORAL, stroke_width=4,
                   fill_opacity=0),
            big("ضمانة", size=56, color=CORAL))
        stamp.move_to([-3.85, 0.65, 0]).rotate(-0.1)
        missing = big("مو بقانون", size=58, color=CORAL)
        missing.move_to([-2.95, -2.15, 0])
        cross = VGroup(link([-5.85, -1.88, 0], [-5.35, -2.38, 0], CORAL, 1, 11),
                       link([-5.35, -1.88, 0], [-5.85, -2.38, 0], CORAL, 1, 11))

        def go(scene):
            scene.play(stamp.animate.scale(1.22), run_time=0.32)
            scene.play(stamp.animate.scale(1 / 1.22), run_time=0.32)
            scene.play(cross.animate.scale(1.25), run_time=0.35)
            scene.play(cross.animate.scale(1 / 1.25), run_time=0.35)
        cine(self, p, headline("ضمانة بتوجيه", size=68),
             [identity, keep, stamp, missing, cross], motion=go)

class S74CourtCase(Scene):
    """helium9-C: text around the gavel thinned to ONE hero --
    the reported challenge in its own card on the right
    (helium12-F: the unproven number/outcome inside that
    card, linked to the appeal), and its question calm
    beneath the card.
    helium14-A: the giant «قرار 590 / نقل الهيئة» asserted
    what the script never says -- line 53 is «اننقل قرار
    بنقل الهيئة» and 590 is only the ministry's founding
    basis in the minister's statement (line 27). The hero
    is now «قرار نقل منقول» with the tag «منقول — غير
    موثّق بنصه»; no number is attached to the transfer.
    Script line 55: «وانحچى عن طعن قضائي على نقل الهيئة، بلا
    رقم أو نتيجة مثبتة هنا... شلون تنقل هيئة أسسها قانون
    بقرار؟» -- no court named, no outcome invented."""
    def construct(self):
        p = bg(A + "gavel.jpg", darken=0.58, tint=0.38,
               scrims=(("top", 0.88, 0.40), ("bottom", 0.90, 0.48),
                       ("right", 0.82, 0.58), ("left", 0.66, 0.42)))
        # helium12-F: «رقمه ونتيجته غير مثبّتين» lives INSIDE
        # the appeal card, under «طعن قضائي منقول» and tied to
        # it by a coral link stub, so the pronoun can only read
        # as the appeal's. helium14-A keeps that card untouched
        # opposite the new reported-transfer hero.
        court = fit(big("طعن قضائي منقول", size=46, color="#FFFFFF"), 5.0)
        stub = divider(CORAL, width=1.35)  # F3: was a lone "!"
        unproven = VGroup(big("رقمه ونتيجته", size=40, color=CORAL),
                          big("غير مثبّتين", size=40, color=CORAL))
        unproven.arrange(DOWN, buff=0.10)
        card_body = VGroup(court, stub, unproven)
        card_body.arrange(DOWN, buff=0.20)
        card_bg = RoundedRectangle(
            corner_radius=0.18, width=card_body.width + 0.65,
            height=card_body.height + 0.42, fill_color="#12002B",
            fill_opacity=0.90, stroke_color=CORAL, stroke_width=4
        ).move_to([3.68, 2.18, 0])
        card_body.move_to(card_bg.get_center())
        appeal = Group(card_bg, card_body)
        q = big("شلون تنقل بقرار؟", size=54, color=GOLD)
        fit(q, 5.6).move_to([3.75, -0.15, 0])
        # helium14-A hero: «قرار نقل / منقول» giant on the
        # left, منقول in gold, and its honesty tag in a coral
        # pill beneath -- reported, its text undocumented.
        hero = VGroup(big("قرار نقل", size=130, color=CREAM),
                      big("منقول", size=130, color=GOLD))
        hero.arrange(DOWN, buff=0.18)
        fit(hero, 5.7).move_to([-3.60, 0.92, 0])
        tag_t = big("منقول — غير موثّق بنصه", size=46, color=CORAL)
        fit(tag_t, 5.35)
        tag_bg = RoundedRectangle(
            corner_radius=0.28, width=tag_t.width + 0.68,
            height=tag_t.height + 0.40, fill_color="#12002B",
            fill_opacity=0.92, stroke_color=CORAL, stroke_width=3.5)
        tag_bg.move_to([-3.60, -1.72, 0])
        tag_t.move_to(tag_bg.get_center())
        tag = Group(tag_bg, tag_t)

        def go(scene):
            scene.play(hero.animate.scale(1.08), run_time=0.5)
            scene.play(hero.animate.scale(1 / 1.08), run_time=0.5)
            for mob in (q, appeal):
                scene.play(mob.animate.scale(1.07), run_time=0.4)
                scene.play(mob.animate.scale(1 / 1.07), run_time=0.4)
        cine(self, p, None,
             [appeal, q, hero, tag], motion=go)


class S76ResearchFuture(Scene):
    """Complete researcher + electron microscope composition (fix2):
    the researcher from behind, microscope and live screen as hero;
    the visual transformation runs along the bottom, research
    projects -> fear of marginalisation, question as headline."""
    def construct(self):
        p = plate("researcher_fix2.jpg", darken=0.8, tint=0.28)
        # F3: a second monitor is clipped by the right frame edge
        # in the source itself. A graded edge scrim (shared rule
        # STANDARDS §2: clipped photo objects fade out, never end
        # mid-object at the frame) dissolves that strip; the main
        # screen, wholly in frame, stays untouched.
        edge_fade = VGroup(*[
            Rectangle(width=0.12, height=8.0, fill_color="#0B0020",
                  fill_opacity=min(1.0, 0.25 + 0.20 * i),
                  stroke_width=0)
            .move_to([5.75 + 0.12 * i, 0, 0])
            for i in range(8)],
            Rectangle(width=0.80, height=8.0, fill_color="#0B0020",
                      fill_opacity=1, stroke_width=0)
            .move_to([6.72, 0, 0]))
        projects = big("مشاريع اقتصادية", size=48, color=GOLD)
        projects.move_to([3.55, -3.05, 0])
        fear = big("خوف التهميش", size=48, color=CORAL)
        fear.move_to([-4.05, -3.05, 0])
        path = VGroup(link([3.75, -2.3, 0], [-4.05, -2.3, 0], GOLD, 0.85, 6),
                      Dot([3.75, -2.3, 0], radius=0.12, color=GOLD),
                      Dot([-4.05, -2.3, 0], radius=0.12, color=CORAL))
        traveller = Dot([3.75, -2.3, 0], radius=0.15, color=CREAM)
        halo = glow((240, 180, 41), width=6.0, alpha=80).move_to([2.6, 0.2, 0])

        def go(scene):
            scene.play(MoveAlongPath(traveller,
                                     Line([3.75, -2.3, 0], [-4.05, -2.3, 0])),
                       run_time=1.3)
            scene.play(fear.animate.scale(1.12), run_time=0.4)
            scene.play(fear.animate.scale(1 / 1.12), run_time=0.4)
        cine(self, p, head_q("مصير البحث مفتوح؟", size=68),
             [edge_fade, halo, projects, path, traveller, fear], motion=go)
