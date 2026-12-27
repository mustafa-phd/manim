"""Chapter 6 (S37-S44) — origin timeline, study comparison, two accounts, and CV shots."""
from manim import (DOWN, LEFT, ORIGIN, RIGHT, UP, Arrow, Circle, Dot, Group,
                   Line, Rectangle, Scene, VGroup, VMobject)

from pipeline.arabic_text import pop_in, write_rtl
from pipeline.common import (CORAL, GOLD, TEAL, VIOLET, big, bignum, deep_icon, fit,
                    frame_3d_safe, institutional_plaque_3d, pill, rtl_row)
from components.shot_helpers import CH05_PLATES, cine_cued as _cine_cued, plaque
from pipeline.theme import C

CREAM = C.CREAM


def cine(scene, plate_mob, items):
    _cine_cued(scene, plate_mob, items)
    if getattr(scene, "animate_mode", False) and hasattr(scene, "register_fixed_hud"):
        scene.register_fixed_hud(plate_mob)


def _play_rehook_beat(scene, cue_key, text, accent=GOLD, icon_name="arrow-left-circle-fill"):
    """Clean, budgeted visual handler for Wave 6F mid-video re-hook cues."""
    cue_times = getattr(scene, "cue_times", None) or {}
    if not getattr(scene, "animate_mode", False) or cue_key not in cue_times:
        return
    scene.at(cue_key)
    rt = min(0.75, scene.dur(cue_key, cap=0.75)) if hasattr(scene, "dur") else 0.65
    label = fit(big(text, size=38, color=CREAM), 8.2)
    ic = deep_icon(icon_name, accent, height=0.44)
    badge = pill(
        rtl_row(ic, label, buff=0.22), accent,
        pad_x=0.52, pad_y=0.22, fill=C.BG, opacity=0.94, stroke_width=3.0,
    )
    badge.to_edge(DOWN, buff=0.38)
    words = [w for w in text.split() if w]
    t0 = float(cue_times[cue_key])
    step = rt / max(len(words), 1)
    ts = [(t0 + i * step, t0 + (i + 1) * step) for i in range(len(words))] if len(words) >= 2 else None
    scene.play(
        pop_in(badge, shift=UP * 0.14),
        write_rtl(label[0], word_timestamps=ts, total_duration=rt),
        run_time=rt,
    )
    if hasattr(scene, "register_fixed_hud"):
        scene.register_fixed_hud(badge)
    prev = getattr(scene, "_prev_shot_group", None)
    if prev is not None:
        prev.add(badge)


# ------------------------------------------------------------------ S37


class S37Timeline(Scene):
    """Balanced staggered 2-above / 2-below RTL origin timeline over Baghdad arcades
    inside 80% SMPTE safe bounds (-5.69, 5.69, -3.2, 3.2)."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s37_ministry_origin_timeline.jpg", focus=(0.5, 0.45), darken=0.40,
            tint=0.30, warm=0.04, sat=0.82, blur=2.6,
            scrims=(("top", 0.88, 0.52), ("bottom", 0.55, 0.34)),
            glow=(0.5, 0.72, (255, 170, 70), 36),
        )

        rail_y = -0.34
        rail_right, rail_left = 4.65, -4.65
        timeline_rail = Arrow(
            [rail_right, rail_y, 0], [rail_left - 0.34, rail_y, 0],
            color=GOLD, stroke_width=6, buff=0,
            max_tip_length_to_length_ratio=0.04,
        )
        items = [(timeline_rail, "create", "s37.road")]

        stations_spec = [
            (4.10, 2.86, 1.24, 5.38, True, "نحو أيار 2025", "نقاش الوزارة", "s37.apr", "calendar-event-fill"),
            (1.35, 2.77, -2.02, 5.64, False, "أيلول 2025", "انتهت المستشارية", "s37.sep", "clock-history"),
            (-1.35, -2.86, 1.24, 5.38, True, "حزيران 2026", "دراسة الجدوى", "s37.jun", "file-earmark-text-fill"),
            (-4.10, -2.79, -2.02, 5.58, False, "تشرين الأول 2026", "تصويت البرلمان", "s37.oct", "bank"),
        ]

        plaque_h = 2.02
        for sx, px, py, plaque_w, is_top, when, what, cue, ic_name in stations_spec:
            plaque_mob = institutional_plaque_3d(
                title=when,
                subtitle=what,
                icon_name=None,
                width=plaque_w,
                height=plaque_h,
                depth=0.16,
                accent=GOLD,
                body_color=C.BG,
                title_size=40,
                subtitle_size=39,
                tilt_deg=(4, -2),
            )
            frame_3d_safe(plaque_mob)
            plaque_mob.move_to(ORIGIN).shift(RIGHT * px + UP * py)

            station_icon = deep_icon(ic_name, GOLD, height=0.32)
            station_ring = Circle(
                radius=0.32, fill_color=C.BG, fill_opacity=0.96,
                stroke_color=GOLD, stroke_width=4,
            )
            station = Group(
                CH05_PLATES.glow_mob((240, 180, 41), 1.15, 130),
                station_ring,
                station_icon,
            )
            station.move_to(ORIGIN).shift(RIGHT * sx + UP * rail_y)

            if is_top:
                leader = Line(
                    [sx, plaque_mob.get_bottom()[1] - 0.04, 0],
                    [sx, rail_y + 0.34, 0],
                    color=GOLD, stroke_width=4, stroke_opacity=0.82,
                )
            else:
                leader = Line(
                    [sx, rail_y - 0.34, 0],
                    [sx, plaque_mob.get_top()[1] + 0.04, 0],
                    color=GOLD, stroke_width=4, stroke_opacity=0.82,
                )

            if cue == "s37.apr":
                attrib_txt = big("برواية السنة ونص · تقديراً", size=39, color=GOLD)
                attrib_pill = pill(
                    attrib_txt, GOLD, pad_x=0.38, pad_y=0.14,
                    fill=C.BG, opacity=0.94, stroke_width=2.5,
                )
                attrib_pill.next_to(plaque_mob, UP, buff=0.12)
                attrib_pill.align_to(plaque_mob, RIGHT)
                items += [
                    (leader, "create", cue),
                    (station, "grow", cue),
                    (plaque_mob, "up", cue),
                    (attrib_pill, "up", cue),
                ]
            else:
                items += [
                    (leader, "create", cue),
                    (station, "grow", cue),
                    (plaque_mob, "up", cue),
                ]

        cine(self, plate_mob, items)


# ------------------------------------------------------------------ S38


class S38Overlap(Scene):
    """Single RTL month axis (Apr-Sep 2025) showing 4-5 months overlap between tracks."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "planning_desk.jpg", focus=(0.5, 0.45), darken=0.34,
            tint=0.34, sat=0.72, blur=3.2,
            scrims=(("top", 0.82, 0.46), ("bottom", 0.86, 0.50)),
        )
        mw, xr, xl = 1.9, 5.7, -5.7
        may1, mid_may = xr - mw, xr - 1.5 * mw
        sep_end = xl

        def tag_pill(mob, color):
            fit(mob, 8.6)
            return pill(mob, color, pad_x=0.52, pad_y=0.26,
                        fill=C.BG, opacity=0.92, stroke_width=3)

        def bar(x_from, x_to, y, color, opacity=0.95):
            return Rectangle(
                width=x_from - x_to, height=0.62,
                fill_color=color, fill_opacity=opacity, stroke_width=0,
            ).move_to(ORIGIN).shift(RIGHT * ((x_from + x_to) / 2) + UP * y)

        adv_y, dis_y = 2.25, -0.55
        zone = Rectangle(
            width=mid_may - sep_end, height=adv_y - dis_y + 0.62,
            fill_color=GOLD, fill_opacity=0.13,
            stroke_color=GOLD, stroke_width=2, stroke_opacity=0.45,
        ).move_to(ORIGIN).shift(RIGHT * ((mid_may + sep_end) / 2) + UP * ((adv_y + dis_y) / 2))

        adv_bar = bar(6.30, sep_end, adv_y, TEAL)
        adv_lab = tag_pill(
            big("مستشارية الدراجي · من تشرين الثاني 2022 حتى أيلول 2025", size=46, color=TEAL),
            TEAL,
        ).next_to(adv_bar, UP, buff=0.28).shift(RIGHT * 0.55)
        adv_break = VGroup(*[
            Line([xr + dx - 0.09, adv_y - 0.34, 0],
                 [xr + dx + 0.09, adv_y + 0.34, 0], color=C.BG, stroke_width=7)
            for dx in (-0.10, 0.14)
        ])
        adv_cut = Line(UP * 0.44, DOWN * 0.44, color=CREAM, stroke_width=8).move_to(adv_bar.get_left())

        dis_uncertain = bar(may1, mid_may, dis_y, GOLD, opacity=0.38)
        dis_bar = bar(mid_may, -6.30, dis_y, GOLD)
        dis_text = VGroup(
            big("نقاش الوزارة · يبدأ نحو أيار 2025 ويستمر إلى 2026", size=46, color=GOLD),
            big("برواية السنة ونص · تقديراً", size=48, color=CREAM),
        ).arrange(DOWN, buff=0.10)
        dis_lab = tag_pill(dis_text, GOLD)
        dis_lab.next_to(dis_bar, UP, buff=0.35)
        dis_lab.shift(LEFT * (dis_lab.get_right()[0] - mid_may))

        dis_break = VGroup(*[
            Line([xl + dx - 0.09, dis_y - 0.34, 0],
                 [xl + dx + 0.09, dis_y + 0.34, 0], color=C.BG, stroke_width=7)
            for dx in (-0.14, 0.10)
        ])
        dis_start = Dot(ORIGIN, radius=0.11, color=CREAM).shift(RIGHT * mid_may + UP * dis_y)

        bracket = VGroup(
            Line([mid_may, -1.25, 0], [sep_end, -1.25, 0], color=CREAM, stroke_width=7),
            Line([mid_may, -1.07, 0], [mid_may, -1.43, 0], color=CREAM, stroke_width=6),
            Line([sep_end, -1.07, 0], [sep_end, -1.43, 0], color=CREAM, stroke_width=6),
        )
        badge = tag_pill(
            rtl_row(bignum("5–4", size=64, color=GOLD),
                    big("أشهر تداخل", size=46, color=CREAM), buff=0.26),
            GOLD,
        ).next_to(bracket, DOWN, buff=0.18)

        axis = Arrow(
            [xr, -2.62, 0], [xl - 0.30, -2.62, 0],
            color=GOLD, stroke_width=5, buff=0,
            max_tip_length_to_length_ratio=0.03,
        )
        ticks = Group()
        for i in range(7):
            bx = xr - mw * i
            ticks.add(Line([bx, -2.46, 0], [bx, -2.78, 0],
                           color=CREAM, stroke_width=4, stroke_opacity=0.85))
        for i, name in enumerate(["نيسان", "أيار", "حزيران", "تموز", "آب", "أيلول"]):
            cx = xr - mw * (i + 0.5)
            dot = Dot(ORIGIN, radius=0.085, color=GOLD).shift(RIGHT * cx + DOWN * 2.62)
            ring = Circle(radius=0.17, stroke_color=CREAM, stroke_width=4).move_to(dot.get_center())
            lab = fit(big(name, size=42, color=CREAM), 1.48)
            lab.next_to(ring, DOWN, buff=0.22)
            ticks.add(Group(dot, ring), lab)

        year = bignum("2025", size=38, color=GOLD)
        year.next_to(axis, UP, buff=0.24).align_to(axis, RIGHT).shift(LEFT * 0.25)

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


class S39Study133(Scene):
    """Two separate documents: June 2026 feasibility study vs reported 133-page study."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "ch08_10/paper_stack.jpg", focus=(0.42, 0.5),
            darken=0.86, tint=0.12, flip=True, sat=1.08,
            scrims=(("left", 0.86, 0.58), ("top", 0.45, 0.3),
                    ("bottom", 0.55, 0.34)),
            glow=(0.72, 0.45, (255, 190, 90), 34),
        )
        divider = Line(UP * 2.9, DOWN * 1.95, color=GOLD, stroke_width=4, stroke_opacity=0.65)
        divider.shift(RIGHT * 0.2)

        feas_inner = fit(
            VGroup(
                big("دراسة الجدوى", size=76, color=TEAL),
                big("حزيران 2026", size=58, color=CREAM),
                big("أوصت بجهة متخصصة", size=50, color=CREAM),
            ).arrange(DOWN, buff=0.30),
            5.6,
        )
        feas = pill(feas_inner, TEAL, pad_x=0.58, pad_y=0.45,
                    fill=C.BG, opacity=0.84, stroke_width=2.5)
        feas.next_to(divider, RIGHT, buff=0.55).shift(UP * 0.35)

        hero = fit(
            rtl_row(bignum("133", size=170, color=GOLD),
                    big("صفحة", size=62, color=CREAM), buff=0.30),
            5.6,
        )
        reported = fit(
            VGroup(
                big("دراسة منقولة عن الوزير", size=50, color=CREAM),
                big("بلا وثيقة منشورة", size=50, color=CORAL),
            ).arrange(DOWN, buff=0.22),
            5.6,
        )
        left_col = Group(hero, reported).arrange(DOWN, buff=0.55)
        left_col.next_to(divider, LEFT, buff=0.65).shift(UP * 0.15)

        question = fit(big("وثيقتين لو وحدة؟", size=66, color=GOLD), 7.5)
        question.to_edge(DOWN, buff=0.55).shift(RIGHT * 0.2)

        cine(self, plate_mob,
             [(divider, "create", "s39.feasibility"),
              (feas, "up", "s39.feasibility"),
              (hero, "zoom", "s39.hero"),
              (reported, "up", "s39.reported"),
              (question, "zoom", "s39.two")])


# ------------------------------------------------------------------ S40


class S40TwoStories(Scene):
    """Visual parity: two identical twin cards for al-Darraji vs INA/al-Tamimi accounts."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "greenzone.jpg", focus=(0.5, 0.5), darken=0.55, tint=0.28, sat=1.1,
            scrims=(("bottom", 0.72, 0.42), ("top", 0.55, 0.36)),
        )

        def story_card(color, icon_name, top_lines, bottom_lines):
            card = plaque(4.35, 3.75, color=color)
            top = VGroup(*[big(line, size=28, color=CREAM) for line in top_lines]).arrange(DOWN, buff=0.10)
            disc = Circle(radius=0.60, fill_color=C.SURFACE_DEEP, fill_opacity=0.95,
                          stroke_color=color, stroke_width=3, stroke_opacity=0.75)
            icon_mob = deep_icon(icon_name, color, height=0.82).move_to(disc.get_center())
            bottom = VGroup(*[big(line, size=32, color=CREAM) for line in bottom_lines]).arrange(DOWN, buff=0.08)
            disc_grp = Group(disc, icon_mob).move_to(card.get_center())
            top.next_to(disc_grp, UP, buff=0.28)
            bottom.next_to(disc_grp, DOWN, buff=0.28)
            return Group(card, top, disc_grp, bottom)

        right_card = story_card(TEAL, "megaphone-fill",
                                ("تصريحات الدراجي", "تشرين الثاني"),
                                ("حسب", "الدراجي"))
        left_card = story_card(VIOLET, "newspaper",
                               ("وكالة الأنباء العراقية", "15 تشرين الأول"),
                               ("نقلاً عن", "رياض التميمي"))
        cards = Group(left_card, right_card).arrange(RIGHT, buff=2.65)
        cards.move_to(ORIGIN).shift(UP * 0.95)

        def words(color, line1, line2, anchor):
            mob = VGroup(big(line1, size=54, color=color),
                         big(line2, size=48, color=CREAM)).arrange(DOWN, buff=0.12)
            bg = plaque(4.70, 1.85, color=color)
            grp = Group(bg, mob.move_to(bg.get_center()))
            grp.next_to(anchor, DOWN, buff=0.35)
            return grp

        right_words = words(TEAL, "قرار اقتصادي", "بدأ قبل سنة ونص", right_card)
        left_words = words(VIOLET, "الحقيبة راحت", "لكتلة خدمات", left_card)
        _scale = min(1.0, 4.35 / max(right_words[1].width, left_words[1].width))
        for _w in (right_words, left_words):
            _w[1].scale(_scale)

        vs = pill(big("روايتان", size=44, color=GOLD), GOLD,
                  pad_x=0.45, pad_y=0.20, fill=C.BG, opacity=0.90, stroke_width=3)
        vs.to_edge(UP, buff=0.22)

        cine(self, plate_mob,
             [(right_card, "right", "s40.darraji"),
              (right_words, "up", "s40.right_words"),
              (left_card, "grow", "s40.left_words"),
              (left_words, "up", "s40.left_words"),
              (vs, "grow", "s40.vs")])


# ------------------------------------------------------------------ S41


class S41BothExplain(Scene):
    """Boardroom plate with two converging threads leaving the quota question open."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "ch02_04/boardroom.jpg", crop=(0.18, 0.26, 0.82, 0.96), focus=(0.5, 0.62),
            darken=0.60, tint=0.26, sat=0.62,
            scrims=(("top", 0.66, 0.40), ("bottom", 0.52, 0.34),
                    ("left", 0.52, 0.40), ("right", 0.52, 0.40)),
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

        def _lab(lines, color, size=56):
            mob = fit(VGroup(*[big(t, size=size, color=color) for t in lines]).arrange(DOWN, buff=0.10), 5.35)
            return pill(mob, color, pad_x=0.52, pad_y=0.32, fill=C.BG, opacity=0.84, stroke_width=2.5)

        line1 = _lab(("أحد مؤسسي »خدمات«", "وعضو قيادتها"), TEAL)
        line2 = _lab(("تخصيص الحقيبة", "لكتلة"), GOLD, size=49)
        pair = Group(line2, line1).arrange(RIGHT, buff=1.15)
        pair.move_to(ORIGIN).shift(UP * 1.48)

        verdict = fit(big("تُبقي السؤال مشروعاً", size=76, color=CREAM), 6.4)
        verdict.to_edge(UP, buff=0.45)

        cine(self, plate_mob,
             [(trails, "fade", "s41.thread_r"),
              (line1, "up", "s41.right"), (line2, "up", "s41.left"),
              (verdict, "zoom", "s41.verdict")])
        _play_rehook_beat(self, "rehook.ch06_budget_stakes", "بس قبل لا نحكم على ولادة الوزارة")


# ------------------------------------------------------------------ S42


class S42VoteFirstMinister(Scene):
    """Parliament vote naming Mohammed al-Darraji as first minister."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "seats.jpg", focus=(0.5, 0.38), darken=0.52, tint=0.34, sat=0.48,
            scrims=(("top", 0.68, 0.44), ("bottom", 0.74, 0.46)),
            glow=(0.5, 0.45, (240, 180, 41), 44),
        )
        vote = fit(
            VGroup(big("تصويت البرلمان", size=56, color=CREAM),
                   big("15 تشرين الأول 2026", size=46, color=GOLD)).arrange(DOWN, buff=0.14),
            5.5,
        )
        vote.to_edge(UP, buff=0.48).to_edge(RIGHT, buff=0.85)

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


class S43CvMinistries(Scene):
    """Minister portrait paired with vertical three-station CV timeline."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "baghdad_medical.jpg", focus=(0.5, 0.45), darken=0.46,
            tint=0.36, sat=0.85, blur=2,
            scrims=(("left", 0.80, 0.56), ("bottom", 0.62, 0.38),
                    ("top", 0.55, 0.34)),
            glow=(0.78, 0.42, (240, 180, 41), 40),
        )
        from components.realmedia import framed_portrait
        portrait = framed_portrait("darraji", 3.75, 4.75, border=GOLD, focus=(0.5, 0.25))
        portrait.to_edge(RIGHT, buff=0.40).shift(DOWN * 0.25)

        rail = Line(UP * 2.25, DOWN * 2.25, color=GOLD, stroke_width=5, stroke_opacity=0.8)
        rail.next_to(portrait, LEFT, buff=0.42)
        rail_x = rail.get_center()[0]

        name = fit(big("سيرة محمد الدراجي", size=54, color=GOLD), 5.4)
        name.to_edge(UP, buff=0.38).shift(LEFT * 1.45)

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
                    big("ماجستير إدارة مشاريع هندسية", size=38, color=CREAM),
                    rtl_row(big("بتقنية المعلومات", size=40, color=CREAM),
                            bignum(when, size=44, color=color), buff=0.26),
                    big("حسب ملف الترشيح", size=38, color=color),
                ).arrange(DOWN, buff=0.09, aligned_edge=RIGHT)
            else:
                row = VGroup(
                    big(what, size=50, color=CREAM),
                    bignum(when, size=48, color=color),
                ).arrange(DOWN, buff=0.12, aligned_edge=RIGHT)
            fit(row, 7.6)
            row.next_to(dot, LEFT, buff=0.35)
            row.shift(RIGHT * (rail_x - 0.40 - row.get_right()[0]))
            items += [(dot, "grow", cue), (row, "right", cue)]
        items.append((name, "up", "s43.name"))
        cine(self, plate_mob, items)


# ------------------------------------------------------------------ S44


class S44CvVerdict(Scene):
    """Two institutional post cards over steel-works plate with open leadership question."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "steel.jpg", focus=(0.5, 0.42), darken=0.46, tint=0.30, sat=0.70, blur=1.6,
            scrims=(("left", 0.62, 0.48), ("right", 0.62, 0.48),
                    ("bottom", 0.70, 0.42), ("top", 0.80, 0.46)),
            glow=(0.5, 0.30, (240, 180, 41), 26),
        )

        def post_card(color, icon_name, title, years, sub_lines):
            card = plaque(6.05, 3.05, color=color)
            body = fit(
                VGroup(
                    rtl_row(big(title, size=66, color=color),
                            deep_icon(icon_name, color, height=0.92), buff=0.34),
                    bignum(years, size=66, color=CREAM),
                    *[big(t, size=46, color=CREAM) for t in sub_lines],
                ).arrange(DOWN, buff=0.20),
                5.00,
            ).move_to(card.get_center())
            return Group(card, body)

        post1 = post_card(CORAL, "gear-fill", "التصنيع الحربي", "2021–2022",
                          ("أُلغي التعيين بطعنٍ", "لمخالفة شروط قانون الهيئة"))
        post2 = post_card(TEAL, "person-fill-gear", "مستشار السوداني", "2022–2025",
                          ("مستشار فني", "لرئيس الوزراء"))
        posts = Group(post2, post1).arrange(RIGHT, buff=0.52)
        posts.to_edge(DOWN, buff=0.52)

        label = fit(
            VGroup(
                big("عنده خلفية تقنية", size=60, color=TEAL),
                big("تكفي لقيادة التحول؟", size=64, color=CREAM),
                big("وشنو الفريق الفني وياه؟", size=48, color=GOLD),
            ).arrange(DOWN, buff=0.14),
            9.8,
        )
        label.to_edge(UP, buff=0.52)

        label_pool = Group(
            CH05_PLATES.glow_ellipse(13.2, 5.8, (18, 0, 43), 252).move_to(label.get_center()),
            CH05_PLATES.glow_ellipse(11.4, 4.4, (18, 0, 43), 250).move_to(label.get_center()),
        )
        cine(self, plate_mob,
             [(post1, "up", "s44.military"),
              (post2, "up", "s44.adviser"),
              (label_pool, "fade", "s44.digital"),
              (label, "zoom", "s44.digital")])
