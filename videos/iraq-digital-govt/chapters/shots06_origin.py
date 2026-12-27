"""Chapter 6 (S37-S44) — origin timeline, study comparison, two accounts, and CV shots (2D HUD via register_fixed_hud)."""
from manim import (DOWN, LEFT, ORIGIN, RIGHT, UP, Arrow, Circle, Cylinder, Dot,
                   Group, Line, Rectangle, ThreeDScene, VGroup, VMobject)

from chapters._helpers import (CAPTION_SAFE_BOTTOM_BUFF, CH05_PLATES,
                               cine_cued_hud as cine,
                               framed_portrait_clean,
                               play_pill_rehook as _play_rehook_beat)
from pipeline.common import (CORAL, GOLD, TEAL, VIOLET, big, bignum,
                    building_tower_3d, clamp_safe, deep_icon, fit,
                    frame_3d_safe, rtl_row)
from components.tokens import C

CREAM = C.CREAM


# ------------------------------------------------------------------ S37


class S37Timeline(ThreeDScene):
    """Balanced staggered 2-above / 2-below RTL origin timeline over Baghdad arcades
    inside 80% SMPTE safe bounds (-5.69, 5.69, -3.2, 3.2)."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s37_ministry_origin_timeline.jpg", focus=(0.5, 0.45), darken=0.40,
            tint=0.30, warm=0.04, sat=0.82, blur=2.6,
            scrims=(("top", 0.88, 0.52), ("bottom", 0.55, 0.34)),
            glow=(0.5, 0.72, (255, 170, 70), 36),
        )

        rail_y = -0.08
        rail_right, rail_left = 4.65, -4.65
        timeline_rail = Arrow(
            [rail_right, rail_y, 0], [rail_left - 0.34, rail_y, 0],
            color=GOLD, stroke_width=6, buff=0,
            max_tip_length_to_length_ratio=0.04,
        )
        items = [(timeline_rail, "create", "s37.road")]

        stations_spec = [
            (4.10, 3.10, 1.25, True, "أيار 2025", "نقاش الوزارة", "s37.apr", "calendar-event-fill"),
            (1.35, 2.65, -1.48, False, "أيلول 2025", "نهاية المستشارية", "s37.sep", "clock-history"),
            (-1.35, -2.65, 1.25, True, "حزيران 2026", "دراسة الجدوى", "s37.jun", "file-earmark-text-fill"),
            (-4.10, -3.05, -1.48, False, "تشرين الأول 2026", "تصويت البرلمان", "s37.oct", "bank"),
        ]

        for sx, px, py, is_top, when, what, cue, ic_name in stations_spec:
            plaque_mob = fit(
                VGroup(
                    big(when, size=44, color=GOLD),
                    big(what, size=42, color=CREAM),
                ).arrange(DOWN, buff=0.10),
                4.5,
            )
            plaque_mob.move_to(ORIGIN).shift(RIGHT * px + UP * py)
            clamp_safe(plaque_mob)

            if cue == "s37.oct":
                milestone_3d = building_tower_3d(
                    floors=1, width=0.52, depth=0.36, floor_height=0.36,
                    accent=GOLD, body_color=C.BG, icon_name=ic_name,
                    tilt_deg=(8, -10),
                )
                frame_3d_safe(milestone_3d)
                milestone_3d.scale_to_fit_height(0.56)
                station = Group(
                    CH05_PLATES.glow_mob((240, 180, 41), 1.15, 130),
                    milestone_3d,
                )
            else:
                milestone_3d = Cylinder(
                    radius=0.30, height=0.16, direction=[0, 0, 1],
                    fill_color=C.BG, fill_opacity=0.96,
                    stroke_color=GOLD, stroke_width=3,
                )
                frame_3d_safe(milestone_3d)
                station_icon = deep_icon(ic_name, GOLD, height=0.30)
                station = Group(
                    CH05_PLATES.glow_mob((240, 180, 41), 1.15, 130),
                    milestone_3d,
                    station_icon,
                )
            station.move_to(ORIGIN).shift(RIGHT * sx + UP * rail_y)

            if is_top:
                leader = Line(
                    [sx, plaque_mob.get_bottom()[1] - 0.06, 0],
                    [sx, rail_y + 0.34, 0],
                    color=GOLD, stroke_width=4, stroke_opacity=0.82,
                )
            else:
                leader = Line(
                    [sx, rail_y - 0.34, 0],
                    [sx, plaque_mob.get_top()[1] + 0.06, 0],
                    color=GOLD, stroke_width=4, stroke_opacity=0.82,
                )

            if cue == "s37.apr":
                attrib_txt = big("تقديراً", size=38, color=C.GOLD_LIGHT)
                attrib_txt.next_to(plaque_mob, UP, buff=0.14)
                clamp_safe(attrib_txt)
                items += [
                    (leader, "create", cue),
                    (station, "grow", cue),
                    (plaque_mob, "up", cue),
                    (attrib_txt, "up", cue),
                ]
            else:
                items += [
                    (leader, "create", cue),
                    (station, "grow", cue),
                    (plaque_mob, "up", cue),
                ]

        cine(self, plate_mob, items)


# ------------------------------------------------------------------ S38


class S38Overlap(ThreeDScene):
    """Single RTL month axis (Apr-Sep 2025) showing 4-5 months overlap between tracks."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "planning_desk.jpg", focus=(0.5, 0.45), darken=0.34,
            tint=0.34, sat=0.72, blur=3.2,
            scrims=(("top", 0.82, 0.46), ("bottom", 0.86, 0.50)),
        )
        mw, xr, xl = 1.66, 5.0, -5.0
        may1, mid_may = xr - mw, xr - 1.5 * mw
        sep_end = xl

        def bar(x_from, x_to, y, color, opacity=0.95):
            return Rectangle(
                width=x_from - x_to, height=0.52,
                fill_color=color, fill_opacity=opacity, stroke_width=0,
            ).move_to(ORIGIN).shift(RIGHT * ((x_from + x_to) / 2) + UP * y)

        adv_y, dis_y = 1.68, 0.08
        zone = Rectangle(
            width=mid_may - sep_end, height=adv_y - dis_y + 0.52,
            fill_color=GOLD, fill_opacity=0.13,
            stroke_color=GOLD, stroke_width=2, stroke_opacity=0.45,
        ).move_to(ORIGIN).shift(RIGHT * ((mid_may + sep_end) / 2) + UP * ((adv_y + dis_y) / 2))

        adv_bar = bar(5.45, sep_end, adv_y, TEAL)
        adv_lab = fit(big("مستشارية الدراجي", size=48, color=TEAL), 5.8)
        adv_lab.next_to(adv_bar, UP, buff=0.14).shift(RIGHT * 0.40)
        clamp_safe(adv_lab)
        adv_break = VGroup(*[
            Line([xr + dx - 0.09, adv_y - 0.30, 0],
                 [xr + dx + 0.09, adv_y + 0.30, 0], color=C.BG, stroke_width=7)
            for dx in (-0.10, 0.14)
        ])
        adv_cut = Line(UP * 0.40, DOWN * 0.40, color=CREAM, stroke_width=8).move_to(adv_bar.get_left())

        dis_uncertain = bar(may1, mid_may, dis_y, GOLD, opacity=0.38)
        dis_bar = bar(mid_may, -5.45, dis_y, GOLD)
        dis_lab = fit(big("نقاش الوزارة (تقديراً)", size=48, color=GOLD), 6.2)
        dis_lab.next_to(dis_bar, UP, buff=0.18)
        dis_lab.shift(LEFT * (dis_lab.get_right()[0] - mid_may))
        clamp_safe(dis_lab)

        dis_break = VGroup(*[
            Line([xl + dx - 0.09, dis_y - 0.30, 0],
                 [xl + dx + 0.09, dis_y + 0.30, 0], color=C.BG, stroke_width=7)
            for dx in (-0.14, 0.10)
        ])
        dis_start = Dot(ORIGIN, radius=0.11, color=CREAM).shift(RIGHT * mid_may + UP * dis_y)

        bracket = VGroup(
            Line([mid_may, -0.52, 0], [sep_end, -0.52, 0], color=CREAM, stroke_width=7),
            Line([mid_may, -0.36, 0], [mid_may, -0.68, 0], color=CREAM, stroke_width=6),
            Line([sep_end, -0.36, 0], [sep_end, -0.68, 0], color=CREAM, stroke_width=6),
        )
        badge = fit(
            rtl_row(bignum("5–4", size=56, color=GOLD),
                    big("أشهر تداخل", size=44, color=CREAM), buff=0.20),
            5.6,
        ).next_to(bracket, DOWN, buff=0.12)

        axis = Arrow(
            [xr, -1.72, 0], [xl - 0.28, -1.72, 0],
            color=GOLD, stroke_width=5, buff=0,
            max_tip_length_to_length_ratio=0.03,
        )
        ticks = Group()
        for i in range(7):
            bx = xr - mw * i
            ticks.add(Line([bx, -1.58, 0], [bx, -1.86, 0],
                           color=CREAM, stroke_width=4, stroke_opacity=0.85))
        for i, name in enumerate(["نيسان", "أيار", "حزيران", "تموز", "آب", "أيلول"]):
            cx = xr - mw * (i + 0.5)
            dot = Dot(ORIGIN, radius=0.08, color=GOLD).shift(RIGHT * cx + DOWN * 1.72)
            ring = Circle(radius=0.15, stroke_color=CREAM, stroke_width=4).move_to(dot.get_center())
            lab = fit(big(name, size=40, color=CREAM), 1.38)
            lab.next_to(ring, DOWN, buff=0.14)
            ticks.add(Group(dot, ring), lab)

        year = bignum("2025", size=40, color=GOLD)
        year.next_to(axis, UP, buff=0.18).align_to(axis, RIGHT).shift(LEFT * 0.25)

        cine(self, plate_mob,
             [(adv_bar, "bar", "s38.adviser"),
              (adv_break, "fade", "s38.adviser"),
              (adv_cut, "create", "s38.adviser"),
              (adv_lab, "up", "s38.adviser"),
              (dis_uncertain, "fade", "s38.idea"),
              (dis_bar, "bar", "s38.idea"),
              (dis_break, "fade", "s38.idea"),
              (dis_start, "grow", "s38.idea"),
              (dis_lab, "up", "s38.idea"),
              (zone, "fade", "s38.overlap"),
              (bracket, "create", "s38.overlap"),
              (Group(axis, ticks, year), "create", "s38.overlap"),
              (badge, "zoom", "s38.badge")])


# ------------------------------------------------------------------ S39


class S39Study133(ThreeDScene):
    """Two separate documents: June 2026 feasibility study vs reported 133-page study."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "ch08_10/paper_stack.jpg", focus=(0.42, 0.5),
            darken=0.30, tint=0.24, flip=True, sat=0.92, blur=2.2,
            scrims=(("left", 0.90, 0.60), ("right", 0.86, 0.56),
                    ("top", 0.86, 0.46), ("bottom", 0.90, 0.50)),
            glow=(0.72, 0.45, (255, 190, 90), 28),
        )
        divider = Line(UP * 2.4, DOWN * 1.25, color=GOLD, stroke_width=4, stroke_opacity=0.70)
        divider.shift(RIGHT * 0.2)

        feas = fit(
            VGroup(
                big("دراسة الجدوى", size=72, color=TEAL),
                big("حزيران 2026", size=54, color=CREAM),
            ).arrange(DOWN, buff=0.24),
            5.0,
        )
        feas.next_to(divider, RIGHT, buff=0.60).shift(UP * 0.24)
        clamp_safe(feas)

        hero = fit(
            rtl_row(bignum("133", size=162, color=GOLD),
                    big("صفحة", size=60, color=CREAM), buff=0.28),
            5.0,
        )
        reported = fit(big("بلا وثيقة منشورة", size=50, color=CORAL), 5.0)
        left_col = Group(hero, reported).arrange(DOWN, buff=0.36)
        left_col.next_to(divider, LEFT, buff=0.60).shift(UP * 0.24)
        clamp_safe(left_col)

        question = fit(big("وثيقتين لو وحدة؟", size=64, color=GOLD), 7.4)
        question.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF + 0.22).shift(RIGHT * 0.2)
        clamp_safe(question)

        backdrop = CH05_PLATES.glow_ellipse(12.2, 5.8, (12, 2, 34), 210).move_to(ORIGIN)

        cine(self, plate_mob,
             [(backdrop, "fade", "s39.feasibility"),
              (divider, "create", "s39.feasibility"),
              (feas, "up", "s39.feasibility"),
              (hero, "zoom", "s39.hero"),
              (reported, "up", "s39.reported"),
              (question, "zoom", "s39.two")])


# ------------------------------------------------------------------ S40


class S40TwoStories(ThreeDScene):
    """Visual parity: two identical twin cards with uniform framed portraits for al-Darraji vs INA/al-Tamimi accounts."""
    def construct(self):
        from components.realmedia import framed_portrait_pair

        plate_mob = CH05_PLATES.plate2(
            "greenzone.jpg", focus=(0.5, 0.5), darken=0.45, tint=0.30, sat=1.05,
            scrims=(("bottom", 0.86, 0.50), ("top", 0.72, 0.40)),
        )

        darraji_p, tamimi_p = framed_portrait_pair(
            ["darraji", "tamimi"],
            width=2.05,
            height=2.25,
            borders=[TEAL, VIOLET],
            border_width=10,
            focus=(0.5, 0.24),
        )

        def story_col(color, portrait_mob, name_line):
            name_mob = fit(big(name_line, size=44, color=color), 4.4)
            return Group(portrait_mob, name_mob).arrange(DOWN, buff=0.18)

        right_card = story_col(TEAL, darraji_p, "محمد الدراجي")
        left_card = story_col(VIOLET, tamimi_p, "رياض التميمي")
        cards = Group(left_card, right_card).arrange(RIGHT, buff=2.10)

        right_words = fit(big("قرار اقتصادي", size=48, color=CREAM), 4.4)
        right_words.next_to(right_card, DOWN, buff=0.18)
        left_words = fit(big("حصة كتلة خدمات", size=48, color=CREAM), 4.4)
        left_words.next_to(left_card, DOWN, buff=0.18)

        vs = big("روايتان", size=52, color=GOLD)
        vs.to_edge(UP, buff=0.82)
        clamp_safe(vs)

        body_group = Group(cards, right_words, left_words)
        body_group.next_to(vs, DOWN, buff=0.26)
        body_group.set_x(0)
        clamp_safe(body_group)

        cine(self, plate_mob,
             [(right_card, "right", "s40.darraji"),
              (right_words, "up", "s40.right_words"),
              (left_card, "grow", "s40.left_words"),
              (left_words, "up", "s40.left_words"),
              (vs, "grow", "s40.vs")])


# ------------------------------------------------------------------ S41


class S41BothExplain(ThreeDScene):
    """Boardroom plate with two converging threads leaving the quota question open."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "ch02_04/boardroom.jpg", crop=(0.18, 0.26, 0.82, 0.96), focus=(0.5, 0.62),
            darken=0.40, tint=0.28, sat=0.62,
            scrims=(("top", 0.78, 0.44), ("bottom", 0.64, 0.38),
                    ("left", 0.60, 0.44), ("right", 0.60, 0.44)),
            glow=(0.5, 0.58, (255, 190, 90), 44),
        )

        def trail(x_from, color):
            path = VMobject(color=color, stroke_width=4.5, stroke_opacity=0.88)
            end_x = 0.42 if x_from > 0 else -0.42
            path.set_points_smoothly([
                [x_from, 0.48, 0], [x_from * 0.72, 0.18, 0],
                [x_from * 0.34, -0.05, 0], [end_x, 0.12, 0],
            ])
            dot = Group(CH05_PLATES.glow_mob((240, 180, 41), 0.8, 110),
                        Dot(radius=0.09, color=color))
            dot.move_to(ORIGIN).shift(RIGHT * end_x + UP * 0.12)
            return Group(path, dot)

        trails = Group(
            CH05_PLATES.glow_ellipse(9.5, 5.2, (240, 180, 41), 34).move_to(ORIGIN).shift(UP * 0.75),
            trail(3.35, TEAL),
            trail(-3.35, GOLD),
        )

        line1 = fit(big("قيادي بكتلة خدمات", size=54, color=TEAL), 4.8)
        line2 = fit(big("حصة سياسية", size=54, color=GOLD), 4.4)
        pair = Group(line2, line1).arrange(RIGHT, buff=1.15)
        pair.move_to(ORIGIN).shift(UP * 1.15)
        clamp_safe(pair)

        verdict = fit(big("السؤال يبقى مفتوحاً", size=70, color=CREAM), 7.0)
        verdict.to_edge(UP, buff=0.84)
        clamp_safe(verdict)

        cine(self, plate_mob,
             [(trails, "fade", "s41.thread_r"),
              (line1, "up", "s41.right"), (line2, "up", "s41.left"),
              (verdict, "zoom", "s41.verdict")])
        _play_rehook_beat(
            self, "rehook.ch06_budget_stakes", "بس قبل لا نحكم على ولادة الوزارة",
            word_timestamps=None,
        )


# ------------------------------------------------------------------ S42


class S42VoteFirstMinister(ThreeDScene):
    """Parliament vote naming Mohammed al-Darraji as first minister."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "seats.jpg", focus=(0.5, 0.38), darken=0.40, tint=0.34, sat=0.48,
            scrims=(("top", 0.78, 0.46), ("bottom", 0.80, 0.48)),
            glow=(0.5, 0.45, (240, 180, 41), 44),
        )
        vote = fit(
            VGroup(big("تصويت البرلمان", size=52, color=CREAM),
                   big("15 تشرين الأول 2026", size=44, color=GOLD)).arrange(DOWN, buff=0.12),
            5.2,
        )
        vote.to_edge(UP, buff=0.82).to_edge(RIGHT, buff=1.42)
        clamp_safe(vote)

        minister = fit(big("محمد الدراجي", size=158, color=GOLD), 9.3)
        minister.move_to(ORIGIN).shift(UP * 0.45 + RIGHT * 0.45)
        first = big("أول وزير", size=68, color=CREAM).next_to(minister, DOWN, buff=0.45)
        glow = CH05_PLATES.glow_ellipse(10.5, 4.6, (240, 180, 41), 58).move_to(minister.get_center())

        cine(self, plate_mob,
             [(glow, "fade", "s42.box"),
              (vote, "right", "s42.vote"),
              (minister, "zoom", "s42.minister"),
              (first, "up", "s42.minister")])


# ------------------------------------------------------------------ S43


class S43CvMinistries(ThreeDScene):
    """Minister portrait paired with vertical three-station CV timeline."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "baghdad_medical.jpg", focus=(0.5, 0.45), darken=0.46,
            tint=0.36, sat=0.85, blur=2,
            scrims=(("left", 0.80, 0.56), ("bottom", 0.62, 0.38),
                    ("top", 0.55, 0.34)),
            glow=(0.78, 0.42, (240, 180, 41), 40),
        )
        portrait = framed_portrait_clean(
            "darraji", 2.85, 3.60, border=GOLD, border_width=10, focus=(0.5, 0.25),
        )
        portrait.to_edge(RIGHT, buff=1.42).shift(DOWN * 0.15)
        clamp_safe(portrait)

        rail = Line(UP * 1.55, DOWN * 1.55, color=GOLD, stroke_width=5, stroke_opacity=0.8)
        rail.next_to(portrait, LEFT, buff=0.40)
        rail_x = rail.get_center()[0]

        name = fit(big("سيرة محمد الدراجي", size=52, color=GOLD), 5.2)
        name.to_edge(UP, buff=0.82).shift(LEFT * 1.35)
        clamp_safe(name)

        stations = [
            ("ماجستير إدارة مشاريع هندسية", "2001", TEAL, 0.08, "s43.masters"),
            ("وزير الإعمار", "2010–2014", GOLD, 0.50, "s43.reconstruction"),
            ("وزير الصناعة", "2015–2016", CORAL, 0.92, "s43.industry"),
        ]
        items = [(portrait, "slide_l", "s43.masters"),
                 (rail, "create", "s43.masters")]
        for what, when, color, prop, cue in stations:
            pt = rail.point_from_proportion(prop)
            dot = Group(CH05_PLATES.glow_mob((240, 180, 41), 0.95, 120),
                        Dot(radius=0.12, color=color)).move_to(pt)
            if cue == "s43.masters":
                row = VGroup(
                    big("ماجستير تقنية المعلومات", size=44, color=CREAM),
                    bignum(when, size=44, color=color),
                ).arrange(DOWN, buff=0.10, aligned_edge=RIGHT)
            else:
                row = VGroup(
                    big(what, size=46, color=CREAM),
                    bignum(when, size=44, color=color),
                ).arrange(DOWN, buff=0.10, aligned_edge=RIGHT)
            fit(row, 5.8)
            row.next_to(dot, LEFT, buff=0.30)
            row.shift(RIGHT * (rail_x - 0.36 - row.get_right()[0]))
            clamp_safe(row)
            items += [(dot, "grow", cue), (row, "right", cue)]
        items.append((name, "up", "s43.name"))
        cine(self, plate_mob, items)


# ------------------------------------------------------------------ S44


class S44CvVerdict(ThreeDScene):
    """Two institutional post cards over steel-works plate with open leadership question."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "steel.jpg", focus=(0.5, 0.42), darken=0.46, tint=0.30, sat=0.70, blur=1.6,
            scrims=(("left", 0.62, 0.48), ("right", 0.62, 0.48),
                    ("bottom", 0.70, 0.42), ("top", 0.80, 0.46)),
            glow=(0.5, 0.30, (240, 180, 41), 26),
        )

        post1 = fit(
            VGroup(
                rtl_row(big("التصنيع الحربي", size=60, color=CORAL),
                        deep_icon("gear-fill", CORAL, height=0.78), buff=0.28),
                bignum("2021–2022", size=58, color=CREAM),
                big("أُلغي بطعن", size=46, color=CORAL),
            ).arrange(DOWN, buff=0.18),
            5.0,
        )
        sudani_portrait = framed_portrait_clean(
            "محمد شياع السوداني.png", 1.95, 2.40, border=TEAL, border_width=10, focus=(0.5, 0.22),
        )
        sudani_body = fit(
            VGroup(
                big("مستشار السوداني", size=48, color=TEAL),
                bignum("2022–2025", size=52, color=CREAM),
            ).arrange(DOWN, buff=0.16, aligned_edge=RIGHT),
            3.6,
        )
        post2 = Group(sudani_body, sudani_portrait).arrange(RIGHT, buff=0.30)
        posts = Group(post2, post1).arrange(RIGHT, buff=1.15)
        posts.scale_to_fit_width(min(posts.width, 10.6))
        posts.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF + 0.22)
        clamp_safe(posts)

        label = fit(big("تكفي لقيادة التحول؟", size=68, color=GOLD), 9.0)
        label.to_edge(UP, buff=0.84)
        clamp_safe(label)

        label_pool = CH05_PLATES.glow_ellipse(11.4, 3.8, (18, 0, 43), 235).move_to(label.get_center())
        cine(self, plate_mob,
             [(post1, "up", "s44.military"),
              (post2, "up", "s44.adviser"),
              (label_pool, "fade", "s44.digital"),
              (label, "zoom", "s44.digital")])
