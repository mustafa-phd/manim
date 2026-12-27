"""Chapter 12 (S93-S101, the supporters' argument) — radical fix
2026-12-19 after visual evaluator 77.4: no diagonal connector lines,
no orb circles, no glow halos, no hazy-city/Tigris repetition (clear
Baghdad panorama), 90% safe area, few words, no headline/body phrase
repetition, no section chip, no sources footer, RTL. Animation
word-cued per build/cues-ch11_14.md.
Facts kept: e-signature law 2012, 13 years without executive
instructions, instructions No. 1 of 2025 by the Ministry of
Communications before the new ministry existed, market activation
unannounced, powers unsettled."""
from manim import DOWN, LEFT, RIGHT, Circle, Dot, Group, Line, Rectangle, RoundedRectangle, Scene, VGroup

from common import (CORAL, GOLD, SKY, TEAL, VIOLET, fit, frame_3d_safe,
                    headline, icon, institutional_plaque_3d, rtl_row)
from components.shot_helpers import (CH11_PLATES, cine_linear as cine,
                                     shot_big as big, shot_bignum as bignum)
from theme import C, ensure_contrast

CREAM = C.CREAM
glow = CH11_PLATES.glow_mob
photo_card = CH11_PLATES.photo_card_framed


def plate(name, darken=0.55, tint=0.35, scrims=(("bottom", 0.9, 0.55), ("top", 0.6, 0.38)),
          focal=(0.5, 0.5), sat=1.15, blur=0, zoom=1.0):
    return CH11_PLATES.plate(name, darken=darken, tint=tint, focus=focal, sat=sat,
                             scrims=scrims, zoom=zoom, blur=blur, z_index=-10)


def side_plate(name, side="right", frac=0.58, darken=0.72, tint=0.3, focal=(0.5, 0.5), blur=0):
    return CH11_PLATES.bleed(name, side=side, frac=frac, darken=darken, tint=tint,
                             focus=focal, blur=blur, z_index=-10)



class S93ScatteredFields(Scene):
    """Three real-photo panels (data centre / chip / camera) fill the
    frame; labels sit on the panels, no floating icons over sky."""
    def construct(self):
        # HeliumB: old resistor/capacitor macro and the repeated
        # CCTV camera retired -- a modern robot arm for AI, real
        # network cabling for cyber security.
        p = plate("baghdad_view_crop.jpg", darken=0.52, tint=0.4,
                  focal=(0.5, 0.78), zoom=1.7,
                  scrims=(("top", 0.9, 0.42), ("bottom", 0.92, 0.5)))
        panels = []
        for name, focal, color, text in [
                ("s93_digital_transform_hub.jpg", (0.5, 0.45), TEAL, "التحول الرقمي"),
                # F3: robot_arm_fix carries a readable ABB logo;
                # the gripper photo (same documented set) has none.
                ("ch08_10/robot_gripper_helium7.jpg", (0.34, 0.34), VIOLET, "الذكاء الاصطناعي"),
                ("ch08_10/ethernet_fix2.jpg", (0.5, 0.5), SKY, "الأمن السيبراني")]:
            card = photo_card(name, 3.85, 4.35, focal=focal, border=color)
            lab = big(text, size=42, color=CREAM)
            # helium13-auditfix: strip deepened to the card's
            # bottom edge and label raised inside it -- the ي
            # tails/dots of الرقمي/السيبراني left the strip.
            fit(lab, 3.45).move_to(card.get_center() + [0, -1.54, 0])
            # dark strip behind the label so busy photo detail (circuit
            # capacitors) can never swallow the words
            strip = Rectangle(width=3.85, height=1.12, fill_color=C.SHADOW,
                              fill_opacity=0.74, stroke_width=0)
            strip.move_to(card.get_center() + [0, -1.62, 0])
            panels.append(Group(card, strip, lab))
        for panel, x in zip(panels, (4.35, 0, -4.35)):
            panel.move_to([x, -0.15, 0])
        # helium4-D: «بلا وزير ولا ميزانية» belongs to S94 alone;
        # here the prior home of the three files (script: تشكيلات
        # بمكتب رئيس الوزراء بتعليمات 2025) sets it up instead
        # helium12-D: «قبل النقل» said on screen -- the formations
        # sat at the PM office BEFORE the transfer to the ministry
        missing = rtl_row(icon("building-fill", GOLD, 1.0),
                          big("تشكيلات بمكتب رئيس الوزراء قبل النقل",
                              size=56, color=CREAM),
                          buff=0.4)
        fit(missing, 11.6).move_to([0, -3.05, 0])
        cine(self, p, headline("حجة المؤيدين", size=66),
             [(panels[0], "rise"), (panels[1], "rise"),
              (panels[2], "rise"), (missing, "pop")])



class S93bAhmedKazem(Scene):
    """Helium9-D new shot, right after the supporters are named
    (S93 «حجة المؤيدين»): «وأحمد كاظم، خبير التحول الرقمي،
    يشوفها بحديثه للصباح فرصة مهمة. بس بشرط جبير: صلاحيات
    واضحة». A supporters' card -- duotone person mark, never a
    fabricated portrait of him -- over blurred newspaper texture
    (the الصباح interview), the condition landing last and gold."""
    def construct(self):
        p = side_plate("ch05_07/newspapers.jpg", side="left",
                       frac=0.52, darken=0.86, tint=0.3, blur=13,
                       focal=(0.5, 0.5))
        card_w, card_h = 9.4, 6.05  # helium13-E: widened + centred, left half no longer empty
        shadow = RoundedRectangle(corner_radius=0.34, width=card_w,
                                  height=card_h, fill_color=C.SHADOW,
                                  fill_opacity=0.62, stroke_width=0)
        shadow.move_to([0.25, -0.92, 0])
        card = RoundedRectangle(corner_radius=0.34, width=card_w,
                                height=card_h, fill_color=C.SURFACE_DEEP,
                                fill_opacity=0.94, stroke_color=GOLD,
                                stroke_width=4, stroke_opacity=0.9)
        card.move_to([0.1, -0.75, 0])
        identity = institutional_plaque_3d(
            title="أحمد كاظم",
            subtitle="خبير التحول الرقمي",
            icon_name="person-fill",
            width=8.2,
            height=2.35,
            depth=0.34,
            accent=TEAL,
            body_color=C.SURFACE,
            title_size=56,
            subtitle_size=40,
            tilt_deg=(8, -8),
        )
        frame_3d_safe(identity)
        identity.move_to([0.1, 0.88, 0])
        divider = Line([4.35, -0.50, 0], [-4.15, -0.50, 0], color=GOLD,
                       stroke_width=3.5, stroke_opacity=0.65)
        chance = rtl_row(icon("patch-check-fill", TEAL, 1.0),
                         big("فرصة مهمة", size=84, color=TEAL),
                         buff=0.42)
        fit(chance, 8.4).move_to([0.1, -1.12, 0])
        condition = big("بس بشرط: صلاحيات واضحة", size=68, color=GOLD)
        fit(condition, 8.4).move_to([0.1, -2.22, 0])
        press = rtl_row(icon("newspaper", CREAM, 0.72),
                        big("حديثه للصباح", size=48, color=CREAM),
                        buff=0.34)
        # helium10-audit: press line touched card bottom border
        fit(press, 5.2).move_to([0.1, -3.18, 0])
        card_glow = glow((240, 180, 41), 10.2, 52).move_to([0.1, -0.75, 0])
        cine(self, p, headline("صوت من المؤيدين", size=64),
             [(card_glow, "fade"), (Group(shadow, card), "grow"),
              (identity, "rise"), (divider, "fade"),
              (chance, "pop"), (condition, "rise"), (press, "rise")],
             head_x=0.1, head_max_width=9.4)


class S94NoMinisterNoBudget(Scene):
    """Helium14-E radical redesign: the three dark PowerPoint
    plaques are gone. One real-media hero -- the empty
    boardroom, vacant table and head chair (no minister
    represents them) -- fills the left; two stacked real-photo
    cards on the right carry the other facts: Iraqi dinar
    bundles (no independent budget) and server-rack cabling
    (linking is hard, the coral verdict). Depth from the
    blurred government-quarter plate, card shadows and glows;
    multicolour icon badges support only."""
    def construct(self):
        p = plate("s94_no_minister_no_budget.jpg", darken=0.52, tint=0.34,
                  focal=(0.5, 0.36), zoom=1.3, sat=1.25, blur=3,
                  scrims=(("top", 0.92, 0.42), ("bottom", 0.9, 0.48)))
        panels = []
        for name, focal, color, icon_name, text, text_color, size, w, h in [
                ("s94_cabinet_table_chair.jpg", (0.55, 0.55), SKY,
                 "person-fill", "لا وزير يمثّلها", CREAM, 64, 6.4, 5.3),
                ("iraqi_dinar_bundles_s101.jpg", (0.55, 0.5), GOLD,
                 "wallet-fill", "لا ميزانية مستقلة", CREAM, 54, 5.3, 2.45),
                ("cables.jpg", (0.5, 0.4), CORAL,
                 "link-45deg", "يصعّب الربط", CORAL, 66, 5.3, 2.45)]:
            card = photo_card(name, w, h, focal=focal,
                              border=color, darken=1.0)
            strip_h = 1.36 if h > 4 else 0.98
            strip = Rectangle(width=w, height=strip_h,
                              fill_color=C.SHADOW, fill_opacity=0.84,
                              stroke_width=0)
            photo_c = card[1].get_center()
            strip.move_to(photo_c + [0, -h / 2 + strip_h / 2, 0])
            lab = big(text, size=size, color=text_color)
            fit(lab, w - 0.75)
            if lab.height > strip_h - 0.30:
                lab.scale((strip_h - 0.30) / lab.height)
            lab.move_to(strip.get_center()
                        + [0, -0.12 if h > 4 else 0, 0])
            badge_ink = ensure_contrast(C.INK, color)
            badge = VGroup(
                Circle(radius=0.44, fill_color=color, fill_opacity=1,
                       stroke_color=badge_ink, stroke_width=4),
                icon(icon_name, badge_ink, 0.54, bg=color))
            badge[1].move_to(badge[0].get_center())
            badge.move_to(photo_c + [w / 2 - 0.28, h / 2 - 0.28, 0])
            panels.append(Group(card, strip, lab, badge))
        panels[0].move_to([-3.25, -0.62, 0])
        panels[1].move_to([3.5, 0.8, 0])
        panels[2].move_to([3.5, -1.95, 0])
        verdict_glow = glow((251, 113, 133), 6.2, 54).move_to(
            [3.5, -1.95, 0])
        hero_glow = glow((56, 189, 248), 7.4, 40).move_to(
            [-3.25, -0.62, 0])
        cine(self, p, headline("توزيع يشتت المسؤولية", size=64),
             [(hero_glow, "fade"), (panels[0], "rise"),
              (panels[1], "rise"), (verdict_glow, "fade"),
              (panels[2], "pop")])


class S95MinisterSolved(Scene):
    """Dec25: empty chair and bare desk (Pexels 3778622), one light,
    no icons, no bridge. Solved vs remaining stacked left."""
    def construct(self):
        # helium12-audit-3: office plate darkened/tinted -- the
        # white headline washed out over the bright ceiling.
        p = side_plate("pexels_3778622.jpg", side="right", frac=0.52,
                       darken=0.60, tint=0.30, focal=(0.5, 0.45))
        # helium12-D hero: a ministerial seal stamped over the
        # office photo's edge -- gold ring, minister mark, teal
        # check badge: the one solved thing, as an object. The
        # two things still missing get crossed file/wallet marks
        # under their lines. Facts and wording unchanged.
        seal_c = [1.4, 1.02, 0]
        seal_glow = glow((240, 180, 41), 5.6, 62).move_to(seal_c)
        seal = VGroup(
            Circle(radius=1.26, fill_color=C.SURFACE_DEEP,
                   fill_opacity=0.96, stroke_color=GOLD,
                   stroke_width=9),
            Circle(radius=1.0, fill_opacity=0, stroke_color=GOLD,
                   stroke_width=3, stroke_opacity=0.65),
            icon("person-fill", GOLD, 1.38)).move_to(seal_c)
        seal[2].move_to(seal_c)
        check_pos = [seal_c[0] + 0.94, seal_c[1] - 0.94, 0]
        check_ink = ensure_contrast(C.NAVY_DEEP, TEAL)
        check = Group(
            Circle(radius=0.5, fill_color=TEAL, fill_opacity=1,
                   stroke_color=check_ink, stroke_width=5)
            .move_to(check_pos),
            icon("check-circle-fill", check_ink, 0.56, bg=TEAL)
            .move_to(check_pos))
        solved = big("صار إلها وزير", size=88, color=TEAL)
        fit(solved, 5.8).move_to([-3.3, 0.85, 0])
        remain = VGroup(big("بلا قانون خاص", size=80, color=GOLD),
                        big("ولا ميزانية معلنة", size=60, color=CREAM)
                        ).arrange(DOWN, buff=0.36, aligned_edge=RIGHT)
        fit(remain, 5.8).next_to(solved, DOWN, buff=0.75).align_to(solved, RIGHT)
        missing_marks = VGroup()
        for name, color in [("file-earmark-x-fill", GOLD),
                            ("wallet-fill", CORAL)]:
            mark = VGroup(
                Circle(radius=0.46, fill_color=C.SURFACE_DEEP,
                       fill_opacity=0.95, stroke_color=color,
                       stroke_width=5),
                icon(name, color, 0.6))
            mark[1].move_to(mark[0].get_center())
            missing_marks.add(mark)
        missing_marks.arrange(RIGHT, buff=0.55)
        missing_marks.next_to(remain, DOWN, buff=0.42)
        missing_marks.align_to(remain, RIGHT)
        cine(self, p, headline("شنو انحل؟ شنو بقى؟", size=64),
             [(seal_glow, "fade"), (seal, "grow"), (check, "pop"),
              (solved, "rise"), (remain, "rise"),
              (missing_marks, "pop")])

class S96DedicatedMinistry(Scene):
    """Baghdad government quarter in daylight, palms and buildings
    filling the frame (no repeated hazy horizon, no empty sky)."""
    def construct(self):
        # helium7-D: the dark tree canopy alone was empty and
        # boring -- bright daylight government quarter cropped to
        # the buildings, hero type on a plaque, and the two jobs
        # as real photo panels (network cabling = ربط البيانات,
        # the script's own words; gavel = تحديث التشريعات).
        p = plate("s96_dedicated_ministry_case.jpg", darken=0.82, tint=0.16,
                  focal=(0.5, 0.34), zoom=1.35, sat=1.3,
                  scrims=(("top", 0.9, 0.42), ("bottom", 0.88, 0.5)))
        hero = big("وزارة متفرغة", size=104, color=GOLD)
        fit(hero, 8.2).move_to([0, 1.15, 0])
        from manim import RoundedRectangle as _RR
        hero_plaque = _RR(width=hero.width + 1.1,
                          height=hero.height + 0.62,
                          corner_radius=0.28, fill_color=C.BG,
                          fill_opacity=0.82, stroke_color=GOLD,
                          stroke_width=3, stroke_opacity=0.8)
        hero_plaque.move_to(hero.get_center())
        panels = []
        for name, focal, color, text in [
                ("s96_data_linking_fiber.jpg", (0.5, 0.45), TEAL, "ربط البيانات"),
                ("s96_legislation_update_law.jpg", (0.5, 0.45), VIOLET, "تحديث التشريعات")]:
            card = photo_card(name, 5.5, 2.55, focal=focal,
                              border=color)
            lab = big(text, size=50, color=CREAM)
            fit(lab, 4.6).move_to(card.get_center() + [0, -0.82, 0])
            strip = Rectangle(width=5.5, height=0.98,
                              fill_color=C.SHADOW, fill_opacity=0.8,
                              stroke_width=0)
            strip.move_to(card.get_center() + [0, -0.82, 0])
            panels.append(Group(card, strip, lab))
        panels[0].move_to([3.25, -1.95, 0])
        panels[1].move_to([-3.25, -1.95, 0])
        cine(self, p, headline("ليش وزارة وحدها؟", size=64),
             [(Group(hero_plaque, hero), "grow"),
              (panels[0], "rise"), (panels[1], "rise")])

class S97SignatureLaw2012(Scene):
    """Timeline over a real signing photo: 2012 law, 13 sleeping years
    fill the track exactly."""
    def construct(self):
        p = side_plate("signing.jpg", side="right", frac=0.62,
                       darken=0.8, tint=0.26, blur=7)
        law = rtl_row(big("التوقيع الإلكتروني", size=64, color=CREAM),
                      bignum("2012", size=92, color=SKY), buff=0.4)
        fit(law, 6.2).move_to([-2.85, 1.62, 0])
        years = rtl_row(big("نحو", size=64, color=CREAM),
                        bignum("13", size=200, color=GOLD),
                        big("سنة", size=70, color=GOLD), buff=0.32)
        fit(years, 5.8).move_to([-3.0, 0.12, 0])
        sub = big("بلا تعليمات تنفيذية", size=56, color=CORAL)
        fit(sub, 5.8).next_to(years, DOWN, buff=0.3).align_to(years, RIGHT)
        # helium10-D: explicit attribution exactly as narrated
        # («بكلام الاتصالات نفسها») -- the 13 sleeping years are
        # the Communications Ministry's own account, said on screen
        attrib = big("بكلام وزارة الاتصالات نفسها", size=42, color=SKY)
        fit(attrib, 5.8).next_to(sub, DOWN, buff=0.24).align_to(years, RIGHT)
        track = Rectangle(
            width=6.0, height=0.3, fill_color=C.SURFACE_DEEP,
            fill_opacity=0.96,
            stroke_color=ensure_contrast(C.BORDER, C.BG, large=True),
            stroke_width=2.5)
        track.move_to([-2.95, -3.02, 0])
        fill_col = ensure_contrast(GOLD, C.SURFACE_DEEP, large=True)
        fill = Rectangle(width=0.02, height=0.3, fill_color=fill_col,
                         fill_opacity=1, stroke_width=0)
        fill.align_to(track, RIGHT).set_y(track.get_y())
        fill_final = Rectangle(width=6.0, height=0.3, fill_color=fill_col,
                               fill_opacity=1, stroke_width=0)
        fill_final.move_to(track.get_center())
        y2012 = bignum("2012", size=40, color=CREAM)
        y2012.next_to(track, DOWN, buff=0.16).align_to(track, RIGHT)
        y2025 = bignum("2025", size=40, color=CREAM)
        y2025.next_to(track, DOWN, buff=0.16).align_to(track, LEFT)
        cine(self, p, headline("قانون نام سنين", size=64),
             [(law, "rise"), (years, "pop"), (sub, "rise"),
              (attrib, "rise"),
              (track, "fade"), (fill, "sweep", fill_final),
              (VGroup(y2012, y2025), "fade")])


class S98Instructions2025(Scene):
    """Document stamp lands; the new ministry did not exist yet."""
    def construct(self):
        p = plate("s98_esignature_instructions_2025.jpg", darken=0.52, tint=0.38,
                  scrims=(("top", 0.88, 0.42), ("bottom", 0.9, 0.52)))
        stamp = VGroup(
            Circle(radius=1.8, stroke_color=TEAL, stroke_width=9),
            fit(rtl_row(big("تعليمات رقم", size=46, color=TEAL),
                        bignum("1", size=72, color=TEAL), buff=0.26), 2.9),
            bignum("2025", size=72, color=GOLD))
        stamp.submobjects[1].move_to([0, 0.45, 0])
        stamp.submobjects[2].move_to([0, -0.62, 0])
        stamp.rotate(-0.03).move_to([3.35, -0.3, 0])
        issuer = big("وزارة الاتصالات", size=62, color=CREAM)
        fit(issuer, 5.4).move_to([3.35, -3.0, 0])
        # fix2: building-x glyph was clipped by its own x badge;
        # whole building + separate badge clear of the glyph
        bld = icon("building-fill", GOLD, 1.35)
        badge_ink = ensure_contrast(C.INK, CORAL)
        badge = VGroup(Circle(radius=0.34, fill_color=CORAL,
                              fill_opacity=1, stroke_color=badge_ink,
                              stroke_width=4),
                       Line([-0.15, -0.15, 0], [0.15, 0.15, 0],
                            color=badge_ink, stroke_width=9),
                       Line([-0.15, 0.15, 0], [0.15, -0.15, 0],
                            color=badge_ink, stroke_width=9))
        badge.next_to(bld, LEFT, buff=0.18).align_to(bld, DOWN)
        before = VGroup(VGroup(bld, badge),
                        big("الوزارة الجديدة", size=60, color=GOLD),
                        big("ما چانت موجودة", size=54, color=CORAL)
                        ).arrange(DOWN, buff=0.32)
        fit(before, 5.4).move_to([-3.45, -0.6, 0])
        cine(self, p, headline("منو أصدر التعليمات؟", size=64),
             [(stamp, "pop"), (issuer, "rise"), (before, "rise")])



class S99MarketActivation(Scene):
    """Dec25: vibrant daytime Mutanabbi crowd; text sits in the upper
    sky/building band, never over faces."""
    def construct(self):
        # HeliumB contrast: the crowd stays real and lively below,
        # but the type band is graded deep indigo so teal/gold/
        # coral never sit on sunlit stone at equal luminance
        # helium5-C: text never sits bare over passers-by -- deep
        # indigo panels behind both groups, bigger type, crowd
        # kept low in frame (focal down)
        p = plate("s99_market_esignature_activation.jpg", darken=0.5, tint=0.38,
                  focal=(0.5, 0.62), sat=1.18,
                  scrims=(("top", 0.97, 0.72), ("bottom", 0.5, 0.34),
                          ("right", 0.72, 0.5), ("left", 0.72, 0.5)))
        exists = VGroup(big("قانون وتعليمات", size=64, color=TEAL),
                        rtl_row(bignum("2012", size=66, color=TEAL),
                                icon("arrow-left", GOLD, 0.7),
                                bignum("2025", size=66, color=TEAL), buff=0.32)
                        ).arrange(DOWN, buff=0.3)
        fit(exists, 5.2).move_to([3.35, 1.45, 0])
        market = VGroup(big("شگد ينشغل بيه بالسوق؟", size=70, color=GOLD),
                        big("ما نعرف", size=66, color=CORAL)
                        ).arrange(DOWN, buff=0.3)
        fit(market, 5.2).move_to([-3.35, 1.45, 0])
        from manim import RoundedRectangle as _RR
        panels = []
        for grp in (exists, market):
            panel = _RR(width=grp.width + 0.85, height=grp.height + 0.75,
                        corner_radius=0.32, fill_color=C.BG,
                        fill_opacity=0.84, stroke_width=0)
            panel.move_to(grp.get_center())
            panels.append(panel)
        cine(self, p, headline("التشريع وحده ما يكفي", size=64),
             [(panels[0], "fade"), (exists, "rise"),
              (panels[1], "fade"), (market, "rise")])


class S100CompetitorNotUnifier(Scene):
    """Fix3 2026-12-25: hero scene -- Baghdad at night from orbit
    (ISS, public domain); the lit city network itself is the
    unification image. Minister centred over the Tigris bend,
    three gold lines run from him to the three bodies (last step,
    cue «يوحّدهم»), names one equal-size line each at the bottom."""
    def construct(self):
        p = plate("s100_competitor_not_unifier.jpg", darken=0.82, tint=0.22,
                  zoom=1.7, focal=(0.5, 0.54), sat=1.15,
                  scrims=(("top", 0.88, 0.4), ("bottom", 0.9, 0.46)))
        minister = big("الوزير الدراجي", size=92, color=GOLD)
        fit(minister, 7.6).move_to([0, 1.55, 0])
        names = []
        for color, lines in [(SKY, ("وزارة", "الاتصالات")),
                             (VIOLET, ("هيئة الإعلام", "والاتصالات")),
                             (TEAL, ("البنك", "المركزي"))]:
            lab = VGroup(*[big(t, size=44, color=color) for t in lines]
                         ).arrange(DOWN, buff=0.14)
            names.append(lab)  # identical type size, measured gaps
        for lab, x in zip(names, (4.35, 0, -4.35)):
            lab.move_to([x, -2.8, 0])
        hub = [0, 0.62, 0]
        wires = [VGroup(
            Line(hub, [x, -1.9, 0], color=GOLD, stroke_width=5,
                 stroke_opacity=0.75),
            Dot([x, -1.9, 0], radius=0.09, color=GOLD))
            for x in (4.35, 0, -4.35)]
        wires[0].add(Dot(hub, radius=0.12, color=GOLD))
        head = headline("إذا وحّد… ما نافس", size=64)
        cine(self, p, head,
             [(minister, "rise")] + [(n, "rise") for n in names]
             + [(w, "create") for w in wires])


class S101PowersUnsettled(Scene):
    """Dec25: diagram deleted; three small real photos in one row,
    labels below, no wires, no icons."""
    def construct(self):
        p = plate("s101_powers_unsettled_triad.jpg", darken=0.4, tint=0.46, blur=2,
                  scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.5)))
        panels = []
        # helium8-D: the Banque de France gold ingot retired for
        # actual Iraqi currency; helium9-D label corrected to the
        # script's own words «إصدار العملة بيد البنك المركزي
        # وحده» (never the loose «النقد بيد المركزي»): 25,000-dinar
        # bundles with «Central Bank of Iraq» legible on the notes
        # (DVIDS public domain, Spc. Cody Miller, documented in
        # wider crop than S111's panel). The
        # red-pen marked draft (Pexels 7968067, Ron Lach) stays
        # for «مسودة ما منشورة». Supporters' argument untouched.
        for name, focal, color, text, dark in [
                ("telecom_mast_sunset.jpg", (0.36, 0.42), SKY,
                 "الاتصالات موجودة أصلاً", 0.98),
                # bottom-half crop of the same DVIDS original
                # (bundles only, no blurred soldiers above)
                ("s101_central_bank_monetary.jpg",
                 (0.55, 0.5), TEAL, "إصدار العملة بيد المركزي", 1.0),
                ("pexels_7968067.jpg", (0.58, 0.42), GOLD,
                 "مسودة قانون الاقتصاد|الرقمي ما منشورة", 0.98)]:
            card = photo_card(name, 3.85, 2.9, focal=focal, border=color,
                              darken=dark)
            if "|" in text:
                # helium10-D: WHICH draft is unpublished, in full:
                # «مسودة مشروع قانون الاقتصاد الرقمي ما منشورة
                # لحد التسجيل» -- never a bare «مسودة ما منشورة»
                line1, line2 = text.split("|")
                # helium13-E: same words rebalanced over two
                # near-equal lines at peer size (was 40/46
                # squeezed under a long first line)
                lab = VGroup(big(line1, size=50, color=CREAM),
                             big(line2, size=50, color=CORAL)
                             ).arrange(DOWN, buff=0.14)
            else:
                lab = big(text, size=46, color=CREAM)
            fit(lab, 3.95).next_to(card, DOWN, buff=0.34)
            panels.append(Group(card, lab))
        for panel, x in zip(panels, (4.35, 0, -4.35)):
            panel.move_to([x, -0.55, 0])
        # card tops stay on one line; the two-line label hangs lower
        panels[2].shift([0, panels[0][0].get_top()[1]
                         - panels[2][0].get_top()[1], 0])
        cine(self, p, headline("الصلاحيات مو محسومة", size=64),
             [(pn, "rise") for pn in panels])
