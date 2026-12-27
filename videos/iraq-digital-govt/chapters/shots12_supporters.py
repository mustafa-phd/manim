"""Chapter 12 (S93-S101) — supporters' argument, e-signature history & unsettled powers."""

from manim import DOWN, LEFT, RIGHT, UP, Circle, Group, Line, Rectangle, Scene, VGroup

from chapters._helpers import (CAPTION_SAFE_BOTTOM_BUFF,
                               cine_linear_hud as cine, framed_portrait_clean)
from components.layout import SAFE_X, SAFE_Y
from pipeline.common import (CORAL, GOLD, HEADLINE_MAX_WIDTH, SKY, TEAL, VIOLET,
                    clamp_safe, divider, fit, frame_3d_safe, headline, icon,
                    institutional_plaque_3d, label_plate, orbital_network_3d,
                    rtl_row)
from components.shot_helpers import (CH11_PLATES,
                                     shot_big as big, shot_bignum as bignum)
from pipeline.theme import C, ensure_contrast

CREAM = C.CREAM
glow = CH11_PLATES.glow_mob
photo_card = CH11_PLATES.photo_card_framed
_CAPTION_FLOOR_Y = -2.75


def _place_caption_safe(mob, *, max_width=10.8, max_height=4.65, edge=None,
                        bottom_buff=CAPTION_SAFE_BOTTOM_BUFF):
    """Fit and position foreground content inside SMPTE 10% margins and above the
    bottom-15% closed-caption zone (y >= -2.75 > -2.80)."""
    if mob.width > max_width:
        mob.scale(max_width / mob.width)
    if mob.height > max_height:
        mob.scale(max_height / mob.height)
    if edge is not None:
        mob.to_corner(DOWN + edge, buff=bottom_buff)
    else:
        mob.set_x(0.0).to_edge(DOWN, buff=bottom_buff)
    if mob.get_left()[0] < -SAFE_X:
        mob.shift(RIGHT * (-SAFE_X - mob.get_left()[0]))
    if mob.get_right()[0] > SAFE_X:
        mob.shift(LEFT * (mob.get_right()[0] - SAFE_X))
    if mob.get_bottom()[1] < _CAPTION_FLOOR_Y:
        mob.shift(UP * (_CAPTION_FLOOR_Y - mob.get_bottom()[1]))
    if mob.get_top()[1] > SAFE_Y:
        mob.shift(DOWN * (mob.get_top()[1] - SAFE_Y))
    return mob


class S93ScatteredFields(Scene):
    """Three real-photo panels (data centre / robot gripper / cabling) with
    bottom dark strips and prior-home caption."""
    def construct(self):
        p = CH11_PLATES.plate(
            "baghdad_view_crop.jpg", darken=0.52, tint=0.4,
            focus=(0.5, 0.78), zoom=1.7,
            scrims=(("top", 0.9, 0.42), ("bottom", 0.92, 0.5)),
            z_index=-10,
        )
        panels = []
        for name, focal, color, text in [
            ("s93_digital_transform_hub.jpg", (0.5, 0.45), TEAL, "التحول الرقمي"),
            ("ch08_10/robot_gripper_helium7.jpg", (0.34, 0.34), VIOLET, "الذكاء الاصطناعي"),
            ("ch08_10/ethernet_fix2.jpg", (0.5, 0.5), SKY, "الأمن السيبراني"),
        ]:
            card = photo_card(name, 3.75, 4.15, focal=focal, border=color)
            strip = Rectangle(width=3.75, height=1.08, fill_color=C.SHADOW,
                              fill_opacity=0.74, stroke_width=0)
            strip.align_to(card[1], DOWN).align_to(card[1], LEFT)
            lab = fit(big(text, size=42, color=CREAM), 3.35)
            lab.shift(strip.get_center() - lab.get_center())
            panels.append(Group(card, strip, lab))

        panels_row = Group(*reversed(panels)).arrange(RIGHT, buff=0.42)
        missing = fit(
            rtl_row(
                icon("building-fill", GOLD, 0.95),
                big("تشكيلات بمكتب رئيس الوزراء قبل النقل", size=54, color=CREAM),
                buff=0.38,
            ),
            HEADLINE_MAX_WIDTH + 0.6,
        )
        layout = Group(panels_row, missing).arrange(DOWN, buff=0.38)
        _place_caption_safe(layout, max_width=10.8, max_height=4.65)
        cine(self, p, headline("حجة المؤيدين", size=66),
             [(panels[0], "rise"), (panels[1], "rise"),
              (panels[2], "rise"), (missing, "pop")])


class S93bAhmedKazem(Scene):
    """Supporters' voice card built relationally with a 3D identity plaque."""
    def construct(self):
        p = CH11_PLATES.bleed(
            "ch05_07/newspapers.jpg", side="left",
            frac=0.52, darken=0.86, tint=0.3, blur=13,
            focus=(0.5, 0.5), z_index=-10,
        )
        identity = institutional_plaque_3d(
            title="أحمد كاظم",
            subtitle="خبير التحول الرقمي",
            icon_name="person-fill",
            width=8.0,
            height=2.15,
            depth=0.32,
            accent=TEAL,
            body_color=C.SURFACE,
            title_size=54,
            subtitle_size=40,
            tilt_deg=(8, -8),
        )
        frame_3d_safe(identity)
        rule = divider(color=GOLD, width=8.0, stroke_width=3.5, opacity=0.65)
        chance = fit(
            rtl_row(icon("patch-check-fill", TEAL, 0.95),
                    big("فرصة مهمة", size=78, color=TEAL), buff=0.40),
            7.8,
        )
        condition = fit(big("بس بشرط: صلاحيات واضحة", size=64, color=GOLD), 8.0)
        press = fit(
            rtl_row(icon("newspaper", CREAM, 0.68),
                    big("حديثه للصباح", size=46, color=CREAM), buff=0.32),
            5.0,
        )
        inner = Group(identity, rule, chance, condition, press).arrange(DOWN, buff=0.28)
        card_grp = label_plate(
            inner, GOLD, pad_x=0.52, pad_y=0.34, fill=C.SURFACE_DEEP,
            opacity=0.94, radius=0.34, stroke_width=4,
        )
        _place_caption_safe(card_grp, max_width=9.2, max_height=4.65)
        card_glow = glow((240, 180, 41), 10.0, 52)
        card_glow.shift(card_grp.get_center() - card_glow.get_center())
        cine(self, p, headline("صوت من المؤيدين", size=64),
             [(card_glow, "fade"), (card_grp[0], "grow"),
              (identity, "rise"), (rule, "fade"),
              (chance, "pop"), (condition, "rise"), (press, "rise")],
             head_x=0.1, head_max_width=9.4)


class S94NoMinisterNoBudget(Scene):
    """Empty boardroom photo left + stacked dinar bundles & cabling cards right."""
    def construct(self):
        p = CH11_PLATES.plate(
            "s94_no_minister_no_budget.jpg", darken=0.52, tint=0.34,
            focus=(0.5, 0.36), zoom=1.3, sat=1.25, blur=3,
            scrims=(("top", 0.92, 0.42), ("bottom", 0.9, 0.48)),
            z_index=-10,
        )
        panels = []
        for name, focal, color, icon_name, text, text_color, size, w, h in [
            ("s94_cabinet_table_chair.jpg", (0.55, 0.55), SKY,
             "person-fill", "لا وزير يمثّلها", CREAM, 64, 6.2, 5.15),
            ("iraqi_dinar_bundles_s101.jpg", (0.55, 0.5), GOLD,
             "wallet-fill", "لا ميزانية مستقلة", CREAM, 54, 5.15, 2.40),
            ("cables.jpg", (0.5, 0.4), CORAL,
             "link-45deg", "يصعّب الربط", CORAL, 66, 5.15, 2.40),
        ]:
            card = photo_card(name, w, h, focal=focal, border=color, darken=1.0)
            strip_h = 1.32 if h > 4 else 0.96
            strip = Rectangle(width=w, height=strip_h, fill_color=C.SHADOW,
                              fill_opacity=0.84, stroke_width=0)
            strip.align_to(card[1], DOWN).align_to(card[1], LEFT)
            lab = fit(big(text, size=size, color=text_color), w - 0.75)
            if lab.height > strip_h - 0.30:
                lab.scale_to_fit_height(strip_h - 0.30)
            lab.shift(strip.get_center() - lab.get_center())
            badge_ink = ensure_contrast(C.INK, color)
            badge = VGroup(
                Circle(radius=0.42, fill_color=color, fill_opacity=1,
                       stroke_color=badge_ink, stroke_width=4),
                icon(icon_name, badge_ink, 0.52, bg=color),
            )
            badge.align_to(card[1], UP).align_to(card[1], RIGHT).shift(DOWN * 0.14 + LEFT * 0.14)
            panels.append(Group(card, strip, lab, badge))

        right_stack = Group(panels[1], panels[2]).arrange(DOWN, buff=0.34)
        layout = Group(panels[0], right_stack).arrange(RIGHT, buff=0.40)
        _place_caption_safe(layout, max_width=10.8, max_height=4.65)
        verdict_glow = glow((251, 113, 133), 6.0, 54)
        verdict_glow.shift(panels[2].get_center() - verdict_glow.get_center())
        hero_glow = glow((56, 189, 248), 7.0, 40)
        hero_glow.shift(panels[0].get_center() - hero_glow.get_center())
        cine(self, p, headline("توزيع يشتت المسؤولية", size=64),
             [(hero_glow, "fade"), (panels[0], "rise"),
              (panels[1], "rise"), (verdict_glow, "fade"),
              (panels[2], "pop")])


class S95MinisterSolved(Scene):
    """Framed minister portrait right over office bleed; solved vs remaining stacked left."""
    def construct(self):
        p = CH11_PLATES.bleed(
            "pexels_3778622.jpg", side="right", frac=0.52,
            darken=0.60, tint=0.30, focus=(0.5, 0.45), z_index=-10,
        )
        portrait = framed_portrait_clean(
            "darraji", 3.10, 3.85, border=GOLD, border_width=10, focus=(0.5, 0.24),
        )
        check_ink = ensure_contrast(C.NAVY_DEEP, TEAL)
        check = Group(
            Circle(radius=0.44, fill_color=TEAL, fill_opacity=1,
                   stroke_color=check_ink, stroke_width=5),
            icon("check-circle-fill", check_ink, 0.50, bg=TEAL),
        )
        check.move_to(portrait.get_corner(DOWN + RIGHT)).shift(LEFT * 0.24 + UP * 0.24)
        seal_bundle = Group(portrait, check)

        solved = fit(big("صار إلها وزير", size=86, color=TEAL), 5.6)
        remain = fit(
            VGroup(
                big("بلا قانون خاص", size=78, color=GOLD),
                big("ولا ميزانية معلنة", size=58, color=CREAM),
            ).arrange(DOWN, buff=0.34, aligned_edge=RIGHT),
            5.6,
        )
        missing_marks = VGroup()
        for name, color in [("file-earmark-x-fill", GOLD), ("wallet-fill", CORAL)]:
            missing_marks.add(VGroup(
                Circle(radius=0.44, fill_color=C.SURFACE_DEEP, fill_opacity=0.95,
                       stroke_color=color, stroke_width=5),
                icon(name, color, 0.58),
            ))
        missing_marks.arrange(RIGHT, buff=0.52)
        left_col = Group(solved, remain, missing_marks).arrange(
            DOWN, buff=0.52, aligned_edge=RIGHT,
        )

        layout = Group(left_col, seal_bundle).arrange(RIGHT, buff=0.95)
        _place_caption_safe(layout, max_width=10.5, max_height=4.65)
        seal_glow = glow((240, 180, 41), 5.4, 62)
        seal_glow.shift(portrait.get_center() - seal_glow.get_center())
        cine(self, p, headline("شنو انحل؟ شنو بقى؟", size=64),
             [(seal_glow, "fade"), (portrait, "grow"), (check, "pop"),
              (solved, "rise"), (remain, "rise"), (missing_marks, "pop")])


class S96DedicatedMinistry(Scene):
    """3D dedicated-ministry plaque over two real-photo task cards."""
    def construct(self):
        p = CH11_PLATES.plate(
            "s96_dedicated_ministry_case.jpg", darken=0.82, tint=0.16,
            focus=(0.5, 0.34), zoom=1.35, sat=1.3,
            scrims=(("top", 0.9, 0.42), ("bottom", 0.88, 0.5)),
            z_index=-10,
        )
        hero_plaque = institutional_plaque_3d(
            title="وزارة متفرغة",
            subtitle="مسؤولية واضحة تحت سقف واحد",
            icon_name="building-fill",
            width=7.8,
            height=1.95,
            depth=0.32,
            accent=GOLD,
            body_color=C.SURFACE_DEEP,
            title_size=62,
            subtitle_size=38,
            tilt_deg=(8, -8),
        )
        frame_3d_safe(hero_plaque)
        panels = []
        for name, focal, color, text in [
            ("s96_data_linking_fiber.jpg", (0.5, 0.45), TEAL, "ربط البيانات"),
            ("s96_legislation_update_law.jpg", (0.5, 0.45), VIOLET, "تحديث التشريعات"),
        ]:
            card = photo_card(name, 4.95, 2.45, focal=focal, border=color)
            strip = Rectangle(width=4.95, height=0.94, fill_color=C.SHADOW,
                              fill_opacity=0.82, stroke_width=0)
            strip.align_to(card[1], DOWN).align_to(card[1], LEFT)
            lab = fit(big(text, size=48, color=CREAM), 4.3)
            lab.shift(strip.get_center() - lab.get_center())
            panels.append(Group(card, strip, lab))
        panels_row = Group(panels[1], panels[0]).arrange(RIGHT, buff=0.55)
        fit(panels_row, HEADLINE_MAX_WIDTH)
        layout = Group(hero_plaque, panels_row).arrange(DOWN, buff=0.38)
        _place_caption_safe(layout, max_width=10.5, max_height=4.65)
        cine(self, p, headline("ليش وزارة وحدها؟", size=64),
             [(hero_plaque, "grow"), (panels[0], "rise"), (panels[1], "rise")])


class S97SignatureLaw2012(Scene):
    """2012 e-signature law + 13 sleeping years progress track over a WCAG-safe dark scrim."""
    def construct(self):
        p = CH11_PLATES.bleed(
            "signing.jpg", side="right", frac=0.58,
            darken=0.42, tint=0.48, blur=8, z_index=-10,
        )
        law = fit(
            rtl_row(big("التوقيع الإلكتروني", size=58, color=CREAM),
                    bignum("2012", size=82, color=SKY), buff=0.36),
            6.0,
        )
        years = fit(
            rtl_row(big("نحو", size=58, color=CREAM),
                    bignum("13", size=168, color=GOLD),
                    big("سنة", size=64, color=GOLD), buff=0.28),
            5.8,
        )
        sub = fit(big("بلا تعليمات تنفيذية", size=52, color=CORAL), 5.8)
        attrib = fit(big("بكلام وزارة الاتصالات نفسها", size=40, color=SKY), 5.8)
        track = Rectangle(
            width=5.8, height=0.28, fill_color=C.SURFACE_DEEP, fill_opacity=0.96,
            stroke_color=ensure_contrast(C.BORDER, C.BG, large=True), stroke_width=2.5,
        )
        y2012 = bignum("2012", size=38, color=CREAM)
        y2025 = bignum("2025", size=38, color=CREAM)
        y2012.next_to(track, DOWN, buff=0.14).align_to(track, RIGHT)
        y2025.next_to(track, DOWN, buff=0.14).align_to(track, LEFT)
        timeline_grp = Group(track, y2012, y2025)

        col_inner = Group(law, years, sub, attrib, timeline_grp).arrange(
            DOWN, buff=0.24, aligned_edge=RIGHT,
        )
        col_plate = label_plate(
            col_inner, GOLD, pad_x=0.42, pad_y=0.26,
            fill=C.SURFACE_DEEP, opacity=0.92, radius=0.24, stroke_width=2.5,
        )
        _place_caption_safe(col_plate, max_width=7.4, max_height=4.75, edge=LEFT)

        fill_col = ensure_contrast(GOLD, C.SURFACE_DEEP, large=True)
        fill = Rectangle(width=0.02, height=track.height, fill_color=fill_col,
                         fill_opacity=1, stroke_width=0)
        fill.align_to(track, RIGHT).align_to(track, DOWN)
        fill_final = Rectangle(width=track.width, height=track.height, fill_color=fill_col,
                               fill_opacity=1, stroke_width=0)
        fill_final.shift(track.get_center() - fill_final.get_center())
        cine(self, p, headline("قانون نام سنين", size=64),
             [(col_plate[0], "fade"), (law, "rise"), (years, "pop"), (sub, "rise"),
              (attrib, "rise"), (track, "fade"), (fill, "sweep", fill_final),
              (VGroup(y2012, y2025), "fade")])


class S98Instructions2025(Scene):
    """Instructions No. 1 of 2025 stamp right; absent new ministry left."""
    def construct(self):
        p = CH11_PLATES.plate(
            "s98_esignature_instructions_2025.jpg", darken=0.52, tint=0.38,
            scrims=(("top", 0.88, 0.42), ("bottom", 0.9, 0.52)),
            z_index=-10,
        )
        stamp_inner = VGroup(
            fit(rtl_row(big("تعليمات رقم", size=46, color=TEAL),
                        bignum("1", size=72, color=TEAL), buff=0.26), 2.8),
            bignum("2025", size=72, color=GOLD),
        ).arrange(DOWN, buff=0.28)
        stamp = VGroup(
            Circle(radius=1.78, stroke_color=TEAL, stroke_width=9),
            stamp_inner,
        ).rotate(-0.03)
        issuer = fit(big("وزارة الاتصالات", size=62, color=CREAM), 5.2)
        right_col = Group(stamp, issuer).arrange(DOWN, buff=0.45)

        bld = icon("building-fill", GOLD, 1.35)
        badge_ink = ensure_contrast(C.INK, CORAL)
        badge = VGroup(
            Circle(radius=0.34, fill_color=CORAL, fill_opacity=1,
                   stroke_color=badge_ink, stroke_width=4),
            Line([-0.15, -0.15, 0], [0.15, 0.15, 0], color=badge_ink, stroke_width=9),
            Line([-0.15, 0.15, 0], [0.15, -0.15, 0], color=badge_ink, stroke_width=9),
        )
        badge.next_to(bld, LEFT, buff=0.18).align_to(bld, DOWN)
        before = fit(
            VGroup(
                VGroup(bld, badge),
                big("الوزارة الجديدة", size=60, color=GOLD),
                big("ما چانت موجودة", size=54, color=CORAL),
            ).arrange(DOWN, buff=0.32),
            5.2,
        )

        layout = Group(before, right_col).arrange(RIGHT, buff=1.0)
        _place_caption_safe(layout, max_width=10.5, max_height=4.65)
        cine(self, p, headline("منو أصدر التعليمات؟", size=64),
             [(stamp, "pop"), (issuer, "rise"), (before, "rise")])


class S99MarketActivation(Scene):
    """Two 3D plaques in the upper sky band over daytime Mutanabbi crowd."""
    def construct(self):
        p = CH11_PLATES.plate(
            "s99_market_esignature_activation.jpg", darken=0.5, tint=0.38,
            focus=(0.5, 0.62), sat=1.18,
            scrims=(("top", 0.97, 0.72), ("bottom", 0.5, 0.34),
                    ("right", 0.72, 0.5), ("left", 0.72, 0.5)),
            z_index=-10,
        )
        exists = institutional_plaque_3d(
            title="قانون وتعليمات",
            subtitle="2012 ← 2025",
            icon_name="file-earmark-check-fill",
            width=4.85,
            height=2.35,
            depth=0.32,
            accent=TEAL,
            body_color=C.SURFACE_DEEP,
            title_size=46,
            subtitle_size=44,
            tilt_deg=(8, -9),
        )
        frame_3d_safe(exists)
        market = institutional_plaque_3d(
            title="شگد ينشغل بيه بالسوق؟",
            subtitle="ما نعرف",
            icon_name="question-circle-fill",
            width=4.85,
            height=2.35,
            depth=0.32,
            accent=CORAL,
            body_color=C.SURFACE_DEEP,
            title_size=44,
            subtitle_size=48,
            tilt_deg=(8, 9),
        )
        frame_3d_safe(market)
        pair = rtl_row(exists, market, buff=0.55)
        fit(pair, HEADLINE_MAX_WIDTH)
        pair.to_edge(UP, buff=1.65)
        clamp_safe(pair)
        cine(self, p, headline("التشريع وحده ما يكفي", size=64),
             [(exists, "rise"), (market, "rise")])


class S100CompetitorNotUnifier(Scene):
    """3D orbital network over Baghdad at night linking the minister to three bodies."""
    def construct(self):
        p = CH11_PLATES.plate(
            "s100_competitor_not_unifier.jpg", darken=0.82, tint=0.22,
            zoom=1.7, focus=(0.5, 0.54), sat=1.15,
            scrims=(("top", 0.88, 0.4), ("bottom", 0.9, 0.46)),
            z_index=-10,
        )
        net = orbital_network_3d(
            "الوزير الدراجي",
            ["وزارة الاتصالات", "هيئة الإعلام والاتصالات", "البنك المركزي"],
            orbit_radius=2.55,
            center_radius=0.52,
            node_radius=0.28,
            center_color=GOLD,
            node_colors=[SKY, VIOLET, TEAL],
            center_icon="person-fill",
            node_icons=["building-fill", "broadcast", "bank"],
            ring_tilt_deg=22.0,
            label_size=38,
        )
        frame_3d_safe(net)
        _place_caption_safe(net, max_width=10.4, max_height=4.45)
        cine(self, p, headline("إذا وحّد… ما نافس", size=64), [(net, "grow")])


class S101PowersUnsettled(Scene):
    """Three real-photo cards in one relational RTL row with labels below."""
    def construct(self):
        p = CH11_PLATES.plate(
            "s101_powers_unsettled_triad.jpg", darken=0.4, tint=0.46, blur=2,
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.5)),
            z_index=-10,
        )
        panels = []
        for name, focal, color, text, dark in [
            ("telecom_mast_sunset.jpg", (0.36, 0.42), SKY, "الاتصالات موجودة أصلاً", 0.98),
            ("s101_central_bank_monetary.jpg", (0.55, 0.5), TEAL, "إصدار العملة بيد المركزي", 1.0),
            ("pexels_7968067.jpg", (0.58, 0.42), GOLD, "مسودة قانون الاقتصاد|الرقمي ما منشورة", 0.98),
        ]:
            card = photo_card(name, 3.75, 2.85, focal=focal, border=color, darken=dark)
            if "|" in text:
                line1, line2 = text.split("|")
                lab = VGroup(
                    big(line1, size=50, color=CREAM),
                    big(line2, size=50, color=CORAL),
                ).arrange(DOWN, buff=0.14)
            else:
                lab = big(text, size=46, color=CREAM)
            fit(lab, 3.85).next_to(card, DOWN, buff=0.34)
            panels.append(Group(card, lab))

        row = Group(*reversed(panels)).arrange(RIGHT, buff=0.36)
        for pn in panels[1:]:
            pn.align_to(panels[0], UP)
        _place_caption_safe(row, max_width=10.8, max_height=4.65)
        cine(self, p, headline("الصلاحيات مو محسومة", size=64),
             [(pn, "rise") for pn in panels])
