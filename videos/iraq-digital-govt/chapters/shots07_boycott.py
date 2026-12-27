"""Chapter 7 (S45-S53D) — boycott blocs, attendance, 950 vs 590 3D bars, and budget draft shots (2D HUD via register_fixed_hud)."""
import math

from manim import (DOWN, LEFT, ORIGIN, RIGHT, UP, Arrow, Circle,
                   DashedVMobject, Dot, Group, LaggedStart, Line, Rectangle,
                   Scene, ShrinkToCenter, Succession, VGroup)

from chapters._helpers import (cine_cued_hud as cine, framed_portrait_clean,
                               play_pill_rehook as _play_rehook_beat)
from pipeline.arabic_text import pop_in
from pipeline.common import (CORAL, GOLD, GREEN, HEADLINE_MAX_WIDTH, SKY, TEAL,
                    VIOLET, bar_chart_3d, big, bignum, clamp_safe, deep_icon,
                    fit, frame_3d_safe, icon, institutional_plaque_3d,
                    load_icon, pct_num, pill, qmark, radial_gauge_3d, rtl_row)
from components.shot_helpers import (CH05_PLATES, SMPTE_SIDE_BUFF,
                                     SMPTE_TOP_BUFF, bar_rect,
                                     clamp_container, dark_band, plaque)
from pipeline.theme import C

CREAM = C.CREAM
INK = C.SURFACE


# ------------------------------------------------------------------ S45


class S45BoycottBlocs(Scene):
    """Right-aligned colour-coded boycott blocs over chamber plate."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s45_boycott_blocs_chamber.jpg", crop=(0.02, 0.30, 0.98, 1.0),
            focus=(0.5, 0.5), flip=True, darken=0.58, tint=0.28, sat=0.78,
            scrims=(("top", 0.68, 0.42), ("bottom", 0.68, 0.42)),
            glow=(0.55, 0.45, (240, 180, 41), 32),
        )
        question = fit(
            rtl_row(big("من قاطع الجلسة", size=50, color=CREAM),
                    qmark(size=58, color=GOLD), buff=0.16),
            5.2,
        )
        context = fit(big("جلسة استكمال الكابينة كاملة", size=40, color=CREAM), 5.2)
        context.set_opacity(0.80)
        context_pill = pill(context, GOLD, pad_x=0.44, pad_y=0.22,
                            opacity=0.55, stroke_width=0)

        blocs = [
            ("حقوق", GOLD, (240, 180, 41)),
            ("إشراقة كانون", TEAL, (45, 212, 191)),
            ("أبشر يا عراق", CORAL, (251, 113, 133)),
            ("نواب من بدر", SKY, (86, 180, 233)),
            ("مستقلون", VIOLET, (167, 139, 250)),
        ]
        cues = ("s45.huquq", "s45.ishraqa", "s45.abshir", "s45.badr", "s45.independents")

        rows = []
        for name, color, _rgb in blocs:
            bar_m = bar_rect(0.16, 0.64, color, opacity=1.0)
            label = fit(big(name, size=48, color=color), 3.8)
            rows.append(rtl_row(bar_m, label, buff=0.24))

        list_grp = Group(*rows).arrange(DOWN, buff=0.20, aligned_edge=RIGHT)
        full_col = Group(question, context_pill, list_grp).arrange(DOWN, buff=0.24, aligned_edge=RIGHT)
        full_col.to_edge(RIGHT, buff=SMPTE_SIDE_BUFF)
        clamp_container(full_col)

        items = [(question, "fade", "s45.question"),
                 (context_pill, "fade", "s45.question")]
        for row, (_name, _color, rgb), cue in zip(rows, blocs, cues):
            lit = CH05_PLATES.glow_ellipse(4.9, 1.45, rgb, 165).move_to(row.get_center())
            items += [(lit, "fade", cue), (row, "slide_l", cue)]
        cine(self, plate_mob, items)


# ------------------------------------------------------------------ S46


class S46WhyBoycott(Scene):
    """25 ministers + 1 vacant tile grid and 3 deputy PMs over cabinet table plate."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s46_cabinet_expansion_25.jpg", focus=(0.5, 0.45),
            darken=0.62, tint=0.24, sat=0.85,
            scrims=(("top", 0.70, 0.44), ("bottom", 0.70, 0.42),
                    ("left", 0.62, 0.48)),
            glow=(0.55, 0.42, (251, 113, 133), 34),
        )
        hero = VGroup(
            bignum("25", size=148, color=CORAL),
            big("وزيراً", size=54, color=CREAM),
            big("من 26 حقيبة", size=38, color=CREAM),
            big("وحدة شاغرة", size=38, color=CREAM),
        ).arrange(DOWN, buff=0.08)

        panel = plaque(6.75, 3.25, color=CORAL)
        deputies = rtl_row(
            big("وفوقهم", size=38, color=CREAM),
            bignum("3", size=58, color=GOLD),
            big("نواب رئيس وزراء", size=38, color=CREAM),
            buff=0.16,
        )
        deputies.move_to(panel.get_top()).shift(DOWN * 0.62)

        tile_colors = (TEAL, GOLD, SKY, VIOLET, CORAL)
        tile_mobs = []
        for i in range(26):
            if i == 25:
                tile = Rectangle(width=0.40, height=0.38, fill_opacity=0,
                                 stroke_color=CREAM, stroke_width=3, stroke_opacity=0.85)
            else:
                tile = Rectangle(width=0.40, height=0.38,
                                 fill_color=tile_colors[i % len(tile_colors)],
                                 fill_opacity=0.92, stroke_width=0)
            tile_mobs.append(tile)
        tiles = VGroup(*tile_mobs).arrange_in_grid(rows=2, cols=13, buff=(0.07, 0.24))
        tiles.next_to(deputies, DOWN, buff=0.32)
        expansion = Group(panel, deputies, tiles)

        main_row = Group(hero, expansion).arrange(RIGHT, buff=0.38, aligned_edge=DOWN)
        main_row.to_edge(DOWN, buff=SMPTE_TOP_BUFF)
        clamp_container(main_row, max_width=10.8)

        reasons = []
        for name, color in [
            ("اعتراض على توسيع الحكومة", GOLD),
            ("مقاطعة جلسة الكابينة كلها", TEAL),
            ("مو بس هاي الوزارة", CORAL),
        ]:
            text = fit(big(name, size=46, color=color), 6.8)
            band = dark_band(text.width + 0.72, 0.94, 0.82)
            sign = VGroup(band, text.move_to(band.get_center()))
            sign.next_to(panel, UP, buff=0.55)
            clamp_safe(sign)
            reasons.append(sign)
        for extra in reasons[1:]:
            extra.set_opacity(0)
        sign_group = VGroup(*reasons)

        def cycle_reasons(scene):
            steps = [pop_in(reasons[0], shift=DOWN * 0.16, run_time=0.45)]
            for prev, nxt in zip(reasons, reasons[1:]):
                steps += [ShrinkToCenter(prev, run_time=0.30),
                          pop_in(nxt, shift=DOWN * 0.16, run_time=0.45)]
            return Succession(*steps)

        cine(self, plate_mob,
             [(hero, "zoom", "s46.hero"),
              (expansion, "up", "s46.hero"),
              (sign_group, cycle_reasons, "s46.reasons")])


# ------------------------------------------------------------------ S47


class S47Attendance261(Scene):
    """261 present (RTL arcs) vs 68 absent out of 329 parliament seats."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s47_parliament_attendance_261.jpg", focus=(0.5, 0.45),
            darken=0.40, tint=0.44, sat=0.82, blur=3.0,
            scrims=(("top", 0.74, 0.36), ("bottom", 0.74, 0.36)),
        )
        radii = [1.85, 2.12, 2.39, 2.66, 2.93, 3.20, 3.47]
        counts = [round(329 * r / sum(radii)) for r in radii]
        counts[-1] += 329 - sum(counts)
        spots = []
        for radius, count in zip(radii, counts):
            for i in range(count):
                deg = 12 + i * (156 / max(count - 1, 1))
                ang = math.radians(deg)
                spots.append((deg, radius,
                              radius * math.cos(ang) * 1.44,
                              -2.20 + radius * math.sin(ang) * 0.90))
        spots.sort(key=lambda t: (t[0], t[1]))
        seats = VGroup()
        for idx, (_deg, _r, x, y) in enumerate(spots):
            if idx < 261:
                s = Dot(ORIGIN, radius=0.075, color=TEAL)
            else:
                s = Circle(radius=0.075, stroke_color=CORAL, stroke_width=3.2)
            s.shift(RIGHT * x + UP * y)
            seats.add(s)
        clamp_container(seats, max_width=10.8)

        hero = fit(
            rtl_row(bignum("261", size=175, color=TEAL),
                    big("حضر", size=64, color=CREAM), buff=0.28),
            5.6,
        )
        absent = fit(
            rtl_row(bignum("68", size=84, color=CORAL),
                    big("غاب", size=48, color=CREAM), buff=0.24),
            3.3,
        )
        top_row = Group(absent, hero).arrange(RIGHT, buff=1.55).to_edge(UP, buff=SMPTE_TOP_BUFF)
        clamp_container(top_row, max_width=10.8)

        total = rtl_row(big("من", size=44, color=CREAM),
                        bignum("329", size=72, color=GOLD),
                        big("نائباً", size=44, color=CREAM), buff=0.22)
        total.to_edge(DOWN, buff=SMPTE_TOP_BUFF)
        clamp_safe(total)

        def light_rtl(scene):
            return LaggedStart(*[pop_in(s, scale=0.4) for s in seats], lag_ratio=0.004)

        cine(self, plate_mob,
             [(seats, light_rtl, "s47.seats"),
              (hero, "zoom", "s47.present"),
              (total, "up", "s47.total"), (absent, "grow", "s47.absent")])


# ------------------------------------------------------------------ S48


class S48BoycottersVsAbsent(Scene):
    """True area-proportional squares (68 vs 18) on a shared baseline with scale pill."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s48_boycotters_vs_absent.jpg", focus=(0.62, 0.32), darken=0.42,
            tint=0.26, flip=True,
            scrims=(("bottom", 0.62, 0.38), ("top", 0.45, 0.32)),
        )
        side68 = 3.65
        side18 = side68 * math.sqrt(18 / 68)
        sq68 = plaque(side68, side68, color=SKY)
        sq18 = plaque(side18, side18, color=CORAL)

        q_text = fit(
            VGroup(big("شگد منهم", size=42, color=GOLD),
                   big("مقاطع صدگ؟", size=42, color=CREAM)).arrange(DOWN, buff=0.12),
            3.25,
        )
        q = pill(q_text, GOLD, pad_x=0.46, pad_y=0.32, fill=C.BG, opacity=0.94, stroke_width=4)

        tag_t = fit(
            VGroup(big("المساحة متناسبة", size=50, color=GOLD),
                   big("مع العدد", size=50, color=GOLD)).arrange(DOWN, buff=0.14),
            3.65,
        )
        tag = pill(tag_t, GOLD, pad_x=0.48, pad_y=0.32, fill=C.BG, opacity=0.92, stroke_width=3.5)

        mid_col = Group(q, tag).arrange(DOWN, buff=0.55)
        trio = Group(sq68, mid_col, sq18).arrange(RIGHT, buff=0.45, aligned_edge=DOWN)
        trio.to_edge(DOWN, buff=SMPTE_TOP_BUFF)
        clamp_container(trio, max_width=10.8)

        absent = fit(
            VGroup(bignum("68", size=190, color=SKY),
                   big("كل الغائبين", size=54, color=CREAM)).arrange(DOWN, buff=0.22),
            side68 - 0.55,
        ).move_to(sq68.get_center())

        declared = fit(
            VGroup(bignum("18", size=96, color=CORAL),
                   big("نواب الكتل", size=38, color=CREAM),
                   big("الثلاث", size=38, color=CREAM)).arrange(DOWN, buff=0.10),
            side18 - 0.30,
        ).move_to(sq18.get_center())
        clamp_safe(declared)

        cine(self, plate_mob,
             [(sq18, "fade", "s48.declared"),
              (declared, "grow", "s48.declared"), (q, "grow", "s48.q"),
              (tag, "fade", "s48.q"),
              (sq68, "fade", "s48.absent"),
              (absent, "grow", "s48.absent")])


# ------------------------------------------------------------------ S49


class S49QuotaFear(Scene):
    """Ajar door hero with «باب محاصصة؟» and two open choice chips."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "door_open.jpg", crop=(0.35, 0.06, 1.0, 0.78), focus=(0.55, 0.50),
            darken=0.56, tint=0.30, sat=1.02,
            scrims=(("top", 0.58, 0.36), ("bottom", 0.52, 0.34),
                    ("right", 0.48, 0.44)),
            glow=(0.58, 0.52, (255, 176, 82), 42),
        )
        spill = CH05_PLATES.glow_ellipse(9.5, 6.2, (255, 175, 80), 46)
        spill.move_to(ORIGIN).shift(RIGHT * 0.9 + DOWN * 0.5)

        phrase = fit(
            VGroup(
                big("باب", size=170, color=GOLD),
                rtl_row(big("محاصصة", size=150, color=GOLD),
                        qmark(size=150, color=CORAL), buff=0.16),
            ).arrange(DOWN, buff=0.36, aligned_edge=RIGHT),
            4.85,
        )
        phrase.to_edge(RIGHT, buff=SMPTE_SIDE_BUFF).to_edge(UP, buff=SMPTE_TOP_BUFF)
        clamp_safe(phrase)

        phrase_glow = CH05_PLATES.glow_mob((18, 0, 43), 6.6, 215)
        phrase_glow.scale_to_fit_height(3.8).move_to(phrase.get_center())

        def choice(color, icon_name, text):
            body = fit(
                rtl_row(big(text, size=48, color=CREAM),
                        deep_icon(icon_name, color, height=0.64), buff=0.26),
                4.05,
            )
            return pill(body, color, pad_x=0.48, pad_y=0.24,
                        fill=C.BG, opacity=0.90, stroke_width=4)

        chip_r = choice(CORAL, "people-fill", "درجات حزبية؟")
        or_word = big("لو", size=52, color=GOLD)
        chip_l = choice(TEAL, "wallet-fill", "ضبط الصرف؟")
        bottom_row = Group(chip_l, or_word, chip_r).arrange(RIGHT, buff=0.44)
        bottom_row.to_edge(DOWN, buff=SMPTE_TOP_BUFF)
        clamp_container(bottom_row, max_width=10.8)

        cine(self, plate_mob,
             [(spill, "fade", "s49.door"),
              (phrase_glow, "fade", "s49.door_lab"),
              (phrase, "zoom", "s49.door_lab"),
              (chip_r, "up", "s49.posts"),
              (or_word, "grow", "s49.wanted"),
              (chip_l, "up", "s49.wanted")])


# ------------------------------------------------------------------ S50


class S50YasiriWarning(Scene):
    """Two staggered unit cards (25 departments vs 75 sections) + archive hero icon."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s50_yasiri_25_departments.jpg", focus=(0.58, 0.45),
            darken=0.54, tint=0.32, sat=0.52, blur=3.2,
            scrims=(("left", 0.78, 0.54), ("right", 0.72, 0.52),
                    ("top", 0.68, 0.42), ("bottom", 0.68, 0.42)),
            glow=(0.74, 0.30, (251, 113, 133), 42),
        )
        who = fit(
            VGroup(big("تحذير", size=120, color=CORAL),
                   big("هيام الياسري", size=50, color=CREAM)).arrange(DOWN, buff=0.14),
            4.2,
        )
        portrait = framed_portrait_clean(
            "هيام الياسري.png", 2.55, 3.05, border=CORAL, border_width=10, focus=(0.5, 0.26),
        )
        right_col = Group(who, portrait).arrange(DOWN, buff=0.22, aligned_edge=RIGHT)

        def figure_card(width, color, icon_name, body):
            card = plaque(width, 2.05, color=color)
            fit(body, width - 1.45).move_to(card.get_center()).shift(RIGHT * 0.36)
            icon_mob = deep_icon(icon_name, color, height=0.68)
            icon_mob.move_to(card.get_left()).shift(RIGHT * 0.52)
            return Group(card, body, icon_mob)

        dept = figure_card(
            5.75, GOLD, "building-fill",
            VGroup(
                big("ما لا يقل عن", size=38, color=CREAM),
                rtl_row(bignum("25", size=88, color=GOLD),
                        big("قسماً", size=44, color=CREAM), buff=0.18),
            ).arrange(DOWN, buff=0.06),
        )
        section = figure_card(
            5.75, CORAL, "diagram-3-fill",
            VGroup(
                big("بعض النقلات: أكثر من", size=38, color=CORAL),
                rtl_row(bignum("75", size=84, color=CORAL),
                        big("شعبة", size=44, color=CREAM), buff=0.18),
            ).arrange(DOWN, buff=0.06),
        )
        left_col = Group(dept, section).arrange(DOWN, buff=0.34, aligned_edge=LEFT)
        layout = Group(left_col, right_col).arrange(RIGHT, buff=0.55).move_to(ORIGIN)
        clamp_container(layout, max_width=10.8)
        who_glow = CH05_PLATES.glow_ellipse(5.4, 3.8, (251, 113, 133), 54).move_to(who.get_center())

        cine(self, plate_mob,
             [(who_glow, "fade", "s50.who"),
              (who, "right", "s50.who"),
              (portrait, "up", "s50.who"),
              (dept, "zoom", "s50.dept"),
              (section, "zoom", "s50.section")])


# ------------------------------------------------------------------ S51


class S51SecondFormula(Scene):
    """Two separate unit panels: 5x5 department dot grid vs sections reports."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s51_second_formula_sections.jpg", focus=(0.5, 0.45), darken=0.34,
            tint=0.50, sat=0.45, blur=8.0,
            scrims=(("top", 0.74, 0.42), ("bottom", 0.80, 0.42)),
        )
        divider = Line(UP * 2.25, DOWN * 2.05, color=CREAM, stroke_width=4, stroke_opacity=0.45)
        dept_panel = plaque(4.95, 4.35, color=GOLD)
        sec_panel = plaque(4.95, 4.35, color=CORAL)
        panels = Group(sec_panel, divider, dept_panel).arrange(RIGHT, buff=0.38)

        unit = fit(big("وحدة العدّ تحتاج نص المؤتمر الكامل", size=46, color=GOLD), 10.2)
        full = Group(panels, unit).arrange(DOWN, buff=0.34).move_to(ORIGIN)
        clamp_container(full, max_width=10.8)

        dept_head = VGroup(
            big("ما لا يقل عن", size=38, color=CREAM),
            rtl_row(bignum("25", size=78, color=GOLD),
                    big("قسماً", size=44, color=GOLD), buff=0.16),
        ).arrange(DOWN, buff=0.04)
        dept_head.move_to(dept_panel.get_top()).shift(DOWN * 0.78)
        grid = VGroup(*[Dot(radius=0.13, color=GOLD) for _ in range(25)]).arrange_in_grid(
            rows=5, cols=5, buff=(0.40, 0.10),
        ).next_to(dept_head, DOWN, buff=0.22)
        dept_unit = big("وحدة: أقسام", size=38, color=CREAM)
        dept_unit.move_to(dept_panel.get_bottom()).shift(UP * 0.42)
        dept = Group(dept_panel, dept_head, grid, dept_unit)

        dozens = fit(big("عشرات الشعب", size=44, color=TEAL), 3.95)
        dozens.move_to(sec_panel.get_top()).shift(DOWN * 0.62)
        dozens_box = DashedVMobject(
            Rectangle(width=4.35, height=1.02, fill_opacity=0,
                      stroke_color=TEAL, stroke_width=4),
            num_dashes=32, dashed_ratio=0.55,
        ).move_to(dozens.get_center())
        over75 = VGroup(
            big("أكثر من", size=38, color=CREAM),
            rtl_row(bignum("75", size=78, color=CORAL),
                    big("شعبة", size=44, color=CREAM), buff=0.16),
        ).arrange(DOWN, buff=0.04).next_to(dozens_box, DOWN, buff=0.18)
        sec_icon = deep_icon("diagram-3-fill", CORAL, height=0.68)
        sec_icon.next_to(over75, DOWN, buff=0.16)
        sec_unit = big("وحدة: شعب", size=38, color=CREAM)
        sec_unit.move_to(sec_panel.get_bottom()).shift(UP * 0.42)

        cine(self, plate_mob,
             [(divider, "create", "s51.departments"),
              (dept, "zoom", "s51.departments"),
              (sec_panel, "fade", "s51.dozens"),
              (Group(dozens_box, dozens), "up", "s51.dozens"),
              (over75, "zoom", "s51.over75"),
              (sec_icon, "grow", "s51.over75"),
              (sec_unit, "up", "s51.over75"),
              (unit, "up", "s51.unit")])


# ------------------------------------------------------------------ S52


class S52Number950vs590(Scene):
    """True 3D comparison towers (950 vs 590) with bundled SVG icons and 3D badges."""
    def construct(self):
        plate_mob = CH05_PLATES.plate(
            "stamp_office.jpg", focus=(0.5, 0.5), darken=0.52,
            tint=0.30, scrims=(("bottom", 0.72, 0.44), ("top", 0.68, 0.40)),
        )
        chart_3d = bar_chart_3d(
            values=["950", "590"],
            labels=["استشهاد الياسري", "الرقم المتداول"],
            colors=[C.DANGER_LIGHT, GREEN],
            max_value=1000.0,
            bar_width=1.32,
            bar_depth=0.90,
            max_height=2.55,
            spacing=3.40,
            rtl=True,
            label_size=40,
            value_size=54,
            tilt_deg=(12, -10),
        )
        frame_3d_safe(chart_3d)
        chart_3d.move_to(ORIGIN).shift(DOWN * 0.78)

        chart_3d.callouts[0].shift(UP * 0.16)
        chart_3d.callouts[1].shift(UP * 0.16)

        icon_950 = load_icon("exclamation-triangle-fill", color=C.DANGER_LIGHT, height=0.56)
        icon_950.next_to(chart_3d.callouts[0], UP, buff=0.14)

        icon_590 = load_icon("file-earmark-text-fill", color=GREEN, height=0.56)
        icon_590.next_to(chart_3d.callouts[1], UP, buff=0.14)

        cited = Group(chart_3d.base, chart_3d.bars[0], chart_3d.callouts[0], chart_3d.labels[0], icon_950)
        published = Group(chart_3d.bars[1], chart_3d.callouts[1], chart_3d.labels[1], icon_590)

        clash_badge = institutional_plaque_3d(
            title="؟",
            subtitle="فرق الرقمين",
            icon_name="question-circle-fill",
            width=2.15,
            height=1.48,
            depth=0.22,
            accent=GOLD,
            body_color=C.SURFACE_DEEP,
            title_size=50,
            subtitle_size=38,
            tilt_deg=(8, -6),
        )
        frame_3d_safe(clash_badge)
        clash_badge.move_to(ORIGIN).shift(DOWN * 0.20)
        clash_pool = CH05_PLATES.glow_ellipse(3.0, 2.6, (18, 0, 43), 230).move_to(clash_badge.get_center())

        question = fit(big("خطأ استشهاد؟ لو وثيقة ما انشرت؟", size=56, color=CREAM),
                       min(9.2, HEADLINE_MAX_WIDTH))
        question.to_edge(UP, buff=SMPTE_TOP_BUFF).shift(RIGHT * 0.20)
        clamp_safe(question)

        cine(self, plate_mob,
             [(question, "fade", "s52.question"),
              (cited, "drop", "s52.cited"),
              (published, "drop", "s52.published"),
              (clash_pool, "fade", "s52.clash"),
              (clash_badge, "grow", "s52.clash")])


# ------------------------------------------------------------------ S52b


class S52bStaff300to600(Scene):
    """Staff scale comparison: ~300 -> ~600 vs ~4,000 Authority staff."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "ch08_10/mutanabbi_backs.jpg", focus=(0.5, 0.42), darken=0.46,
            tint=0.38, sat=0.82, blur=1.6, flip=True,
            scrims=(("top", 0.80, 0.44), ("bottom", 0.84, 0.46),
                    ("left", 0.55, 0.45), ("right", 0.55, 0.45)),
            glow=(0.5, 0.42, (240, 180, 41), 34),
        )

        def people(n, color):
            return VGroup(*[icon("person-fill", color, 0.56) for _ in range(n)]).arrange(RIGHT, buff=0.16)

        start = rtl_row(big("نحو", size=42, color=CREAM),
                        bignum("300", size=118, color=SKY), buff=0.20)
        start_people = people(3, SKY).next_to(start, DOWN, buff=0.18)
        start_block = Group(start, start_people)

        reach = rtl_row(big("نحو", size=42, color=CREAM),
                        bignum("600", size=118, color=GOLD),
                        big("موظف", size=44, color=CREAM), buff=0.20)
        reach_people = people(6, GOLD).next_to(reach, DOWN, buff=0.18)
        reach_pair = Group(reach, reach_people)

        top_row = Group(reach_pair, start_block).arrange(RIGHT, buff=1.15, aligned_edge=UP)

        divider = DashedVMobject(
            Line(RIGHT * 5.20, LEFT * 5.20, color=CREAM, stroke_width=4, stroke_opacity=0.55),
            num_dashes=24,
        )
        versus_pill = pill(big("مقابل", size=40, color=GOLD),
                           GOLD, pad_x=0.36, pad_y=0.14, fill=C.BG, opacity=0.95, stroke_width=3)
        versus_pill.move_to(divider.get_center())
        versus = Group(divider, versus_pill)

        staff = VGroup(
            rtl_row(big("كوادر الهيئة", size=38, color=CREAM),
                    big("حوالي", size=38, color=TEAL), buff=0.22),
            bignum("4,000", size=112, color=TEAL),
        ).arrange(DOWN, buff=0.08)

        q_t = VGroup(
            big("يشمل المنقولين", size=38, color=GOLD),
            big("لو مركز الوزارة بس؟", size=38, color=CREAM),
        ).arrange(DOWN, buff=0.08)
        question = pill(q_t, CORAL, pad_x=0.28, pad_y=0.18, fill=C.BG, opacity=0.92, stroke_width=4)

        bot_row = Group(question, staff).arrange(RIGHT, buff=0.35, aligned_edge=DOWN)
        full = Group(top_row, versus, bot_row).arrange(DOWN, buff=0.24).move_to(ORIGIN)
        clamp_container(full, max_width=10.8)

        arrow = Arrow(
            start.get_left() + LEFT * 0.14, reach.get_right() + RIGHT * 0.14,
            color=GOLD, stroke_width=10, buff=0,
            max_tip_length_to_length_ratio=0.30,
        )
        nodate = pill(fit(big("بلا موعد وصول", size=40, color=CORAL), 2.55),
                      CORAL, pad_x=0.34, pad_y=0.16, fill=C.BG, opacity=0.92, stroke_width=3.5)
        nodate.next_to(arrow, DOWN, buff=0.24)
        clamp_safe(nodate)
        reach_block = Group(arrow, reach, reach_people, nodate)
        staff_block = Group(versus, staff)

        cine(self, plate_mob,
             [(start_block, "zoom", "s52b.start300"),
              (reach_block, "zoom", "s52b.to600"),
              (question, "up", "s52b.question"),
              (staff_block, "zoom", "s52b.staff4000")])


# ------------------------------------------------------------------ S53


class S53PostsBeforeBudget(Scene):
    """Posts created before announced budget: giant ؟ hanging from crane cable."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "crane_night.jpg", focus=(0.46, 0.62), darken=0.46,
            tint=0.14, sat=0.95, blur=5.0,
            scrims=(("bottom", 0.66, 0.38), ("left", 0.55, 0.46),
                    ("top", 0.50, 0.34)),
        )
        building = CH05_PLATES.fg(
            "ch08_10/bank.jpg", 4.6, 5.2, focus=(0.45, 0.74),
            feather=0.20, darken=0.90, tint=0.24, sat=0.85,
        )
        building.to_edge(RIGHT, buff=SMPTE_SIDE_BUFF).to_edge(DOWN, buff=SMPTE_TOP_BUFF)
        clamp_safe(building)

        late = fit(
            VGroup(big("بلا ميزانية", size=140, color=TEAL),
                   big("معلنة", size=84, color=GOLD)).arrange(DOWN, buff=0.20),
            5.8,
        )
        posts = fit(big("مناصب ورواتب تنخلق", size=56, color=C.CORAL_LIGHT), 5.8)
        question = fit(big("منين تندفع؟", size=62, color=CREAM), 5.0)
        left_col = Group(late, posts, question).arrange(DOWN, buff=0.38)
        left_col.to_edge(LEFT, buff=SMPTE_SIDE_BUFF)
        clamp_container(left_col, max_width=6.0)

        late_glow = Group(
            CH05_PLATES.glow_ellipse(8.2, 5.6, (18, 0, 43), 252).move_to(late.get_center()),
            CH05_PLATES.glow_ellipse(7.6, 4.0, (18, 0, 43), 248).move_to(late.get_center()).shift(UP * 0.4),
            CH05_PLATES.glow_ellipse(6.8, 3.0, (18, 0, 43), 250).move_to(late.get_center()).shift(UP * 0.3),
        )

        hero_ring = Circle(radius=1.02, stroke_color=GOLD, stroke_width=10,
                           fill_color=C.BG, fill_opacity=0.82)
        hero_ring.to_edge(RIGHT, buff=SMPTE_SIDE_BUFF + 0.45).to_edge(UP, buff=SMPTE_TOP_BUFF + 0.45)
        clamp_safe(hero_ring)
        hero_q = qmark(size=148, color=GOLD).move_to(hero_ring.get_center())
        hook_pt = hero_ring.get_top() + UP * 0.40
        cable = Group(
            DashedVMobject(Line(hook_pt, hero_ring.get_top(), color=GOLD,
                                stroke_width=5, stroke_opacity=0.80), num_dashes=4),
            Dot(hook_pt, radius=0.09, color=GOLD),
        )
        hero_glow = CH05_PLATES.glow_ellipse(4.2, 4.2, (240, 180, 41), 120).move_to(hero_ring.get_center())
        hero = Group(hero_glow, cable, hero_ring, hero_q)

        cine(self, plate_mob,
             [(building, "rise", "s53.building"),
              (late_glow, "fade", "s53.roof"),
              (posts, "up", "s53.crane"),
              (late, "zoom", "s53.late"),
              (hero, "drop", "s53.late"),
              (question, "up", "s53.late")])
        _play_rehook_beat(
            self, "rehook.ch07_pocket_tax", "والسؤال اللي يهم جيبك أكثر",
            word_timestamps=None,
        )


# ------------------------------------------------------------------ S53B


class S53BBudgetTax10(Scene):
    """2027 circulated budget draft: 10% sales tax on mobile & internet."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "filecabinets.jpg", focus=(0.5, 0.45), darken=0.55,
            tint=0.34, sat=0.80, blur=2.0,
            scrims=(("top", 0.76, 0.44), ("bottom", 0.80, 0.46),
                    ("left", 0.55, 0.45), ("right", 0.55, 0.45)),
            glow=(0.5, 0.42, (240, 180, 41), 40),
        )
        title = fit(
            rtl_row(big("مسودة موازنة", size=58, color=CREAM),
                    bignum("2027", size=66, color=GOLD),
                    big("المتداولة", size=58, color=CREAM), buff=0.24),
            10.2,
        )
        attrib = fit(big("حسب استعراض منقول · مو قانون نافذ", size=40, color=GOLD), 9.2)
        hero = fit(
            rtl_row(big("ضريبة مبيعات", size=58, color=CREAM),
                    pct_num("10", size=168, color=TEAL),
                    big("على النقال والإنترنت", size=58, color=CREAM), buff=0.34),
            10.6,
        )
        question = fit(big("استمرار لو فرض جديد؟", size=62, color=CORAL), 10.0)

        col = Group(title, attrib, hero, question).arrange(DOWN, buff=0.38)
        col.move_to(ORIGIN)
        clamp_container(col, max_width=10.8)

        cine(self, plate_mob,
             [(title, "up", "s53b.draft"),
              (attrib, "up", "s53b.draft"),
              (hero, "zoom", "s53b.ten"),
              (question, "up", "s53b.description")])


# ------------------------------------------------------------------ S53E


class S53ETwoBudgetDates(Scene):
    """Two accounts of 2027 budget cabinet dates (15 Dec vs 19 Dec) + 26->29 Dec update strip."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s53e_budget_2027_dates.jpg", focus=(0.5, 0.45), darken=0.40,
            tint=0.34, sat=0.72, blur=2.4,
            scrims=(("top", 0.82, 0.46), ("bottom", 0.86, 0.48),
                    ("left", 0.55, 0.45), ("right", 0.55, 0.45)),
            glow=(0.5, 0.42, (240, 180, 41), 34),
        )
        title = fit(
            rtl_row(big("موازنة", size=56, color=CREAM),
                    bignum("2027", size=64, color=GOLD), buff=0.24),
            9.6,
        )

        def date_card(color, day, lines):
            body = VGroup(
                bignum(day, size=76, color=color),
                rtl_row(big("كانون الأول", size=38, color=CREAM),
                        bignum("2026", size=38, color=CREAM), buff=0.14),
                *[big(s, size=38, color=CREAM) for s in lines],
            ).arrange(DOWN, buff=0.04)
            card = plaque(max(4.55, body.width + 0.36), max(2.15, body.height + 0.24), color=color)
            body.move_to(card.get_center())
            return Group(card, body)

        discussed = date_card(GOLD, "15", ("ناقشها مجلس الوزراء",))
        statement = date_card(TEAL, "19", ("بيان المجلس:", "تصويت وإحالة"))
        cards = Group(statement, discussed).arrange(RIGHT, buff=0.48)

        two = big("روايتان", size=38, color=GOLD)
        reports = pill(
            big("تقارير: صوّت وأحاله بيوم المناقشة", size=38, color=CREAM),
            CORAL, pad_x=0.30, pad_y=0.10, fill=C.BG, opacity=0.92, stroke_width=3.0,
        )

        update_t = rtl_row(
            big("تحديث: تأجّل من", size=38, color=GOLD),
            bignum("26", size=38, color=CREAM),
            big("إلى", size=38, color=GOLD),
            bignum("29", size=38, color=TEAL),
            big("كانون الأول", size=38, color=GOLD),
            buff=0.12,
        )
        update = pill(update_t, GOLD, pad_x=0.30, pad_y=0.10, fill=C.BG, opacity=0.94, stroke_width=3)

        full = Group(title, cards, two, reports, update).arrange(DOWN, buff=0.10).move_to(ORIGIN)
        clamp_container(full, max_width=10.8)

        clash = qmark(size=82, color=GOLD).move_to(cards.get_center())
        clash_pool = CH05_PLATES.glow_ellipse(2.4, 2.4, (18, 0, 43), 235).move_to(clash.get_center())

        cine(self, plate_mob,
             [(title, "up", "s53e.discussed"),
              (discussed, "zoom", "s53e.discussed"),
              (statement, "zoom", "s53e.statement"),
              (reports, "up", "s53e.reports"),
              (clash_pool, "fade", "s53e.two"),
              (clash, "grow", "s53e.two"),
              (two, "zoom", "s53e.two"),
              (update, "up", "s53e.update")])


# ------------------------------------------------------------------ S53F


class S53FCelebrityAdFees(Scene):
    """Circulated draft celebrity & creator ad fees with no published rate."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s53f_celebrity_ad_fees.jpg", focus=(0.5, 0.45), darken=0.42,
            tint=0.32, sat=0.70, blur=2.6,
            scrims=(("top", 0.84, 0.48), ("bottom", 0.86, 0.48),
                    ("left", 0.60, 0.48), ("right", 0.60, 0.48)),
            glow=(0.5, 0.40, (240, 180, 41), 36),
        )
        attrib_t = VGroup(
            big("بالمسودة المتداولة", size=38, color=GOLD),
            big("حسب استعراض نبيل المرسومي", size=38, color=GOLD),
        ).arrange(DOWN, buff=0.02)
        attrib = pill(
            attrib_t,
            GOLD, pad_x=0.30, pad_y=0.10, fill=C.BG, opacity=0.92, stroke_width=3,
        )
        line1 = big("رسوم إعلانات المشاهير", size=48, color=CREAM)
        line2 = big("وصناع المحتوى", size=50, color=GOLD)

        hero_ring = Circle(radius=0.46, stroke_color=CORAL, stroke_width=5, stroke_opacity=0.60)
        hero_icon = deep_icon("megaphone-fill", CORAL, height=0.58).move_to(hero_ring.get_center())
        hero_glow = CH05_PLATES.glow_ellipse(2.6, 2.0, (251, 113, 133), 44).move_to(hero_ring.get_center())
        hero = Group(hero_glow, hero_ring, hero_icon)
        norate = pill(
            big("بلا نسبة منشورة تُحسب", size=42, color=CORAL),
            CORAL, pad_x=0.34, pad_y=0.12, fill=C.BG, opacity=0.94, stroke_width=4,
        )

        col = Group(attrib, line1, line2, hero, norate).arrange(DOWN, buff=0.12)
        col.move_to(ORIGIN)
        clamp_container(col, max_width=10.8)

        cine(self, plate_mob,
             [(attrib, "up", "s53f.attrib"),
              (line1, "zoom", "s53f.fees"),
              (hero, "grow", "s53f.fees"),
              (line2, "zoom", "s53f.creators"),
              (norate, "zoom", "s53f.norate")])


# ------------------------------------------------------------------ S53C


class S53CArticle19Retain80(Scene):
    """Article 19 draft authority to impose/amend fees and retain 80% with 3D radial gauge."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s53c_article19_retain80.jpg", focus=(0.5, 0.5), darken=0.38,
            tint=0.34, sat=0.72, blur=2.6,
            scrims=(("top", 0.82, 0.46), ("bottom", 0.86, 0.48),
                    ("left", 0.62, 0.48), ("right", 0.62, 0.48)),
            glow=(0.5, 0.42, (240, 180, 41), 30),
        )
        title = fit(
            rtl_row(big("المادة", size=62, color=CREAM),
                    bignum("19", size=92, color=GOLD),
                    big("بمسودة موازنة", size=62, color=CREAM),
                    bignum("2027", size=72, color=GOLD), buff=0.26),
            HEADLINE_MAX_WIDTH,
        )
        attrib = fit(big("حسب استعراض نبيل المرسومي", size=40, color=GOLD), 10.2)
        who = VGroup(
            big("صلاحية للوزراء والمحافظين:", size=40, color=CREAM),
            big("فرض الرسوم وتعديلها", size=40, color=CREAM),
        ).arrange(DOWN, buff=0.10)
        controls = pill(big("بضوابط إدارية", size=40, color=TEAL),
                        TEAL, pad_x=0.52, pad_y=0.18, fill=C.BG, opacity=0.92, stroke_width=3.5)

        gauge_3d = radial_gauge_3d(
            0.80,
            outer_radius=0.84,
            inner_radius=0.56,
            depth=0.26,
            color=GOLD,
            track_color=C.SLATE,
            center_label="80%",
            subtitle="يحتفظون بيها",
            label_size=40,
            subtitle_size=38,
            tilt_deg=(12, -12),
        )
        frame_3d_safe(gauge_3d)

        col = Group(title, attrib, who, controls, gauge_3d).arrange(DOWN, buff=0.14)
        col.move_to(ORIGIN)
        title.shift(RIGHT * 0.35)
        clamp_container(col, max_width=10.6)

        _vig = CH05_PLATES.glow_mob((18, 0, 43), 8.6, 235)
        _vig.scale_to_fit_height(3.2).move_to(gauge_3d.get_center())
        hero_vignette = Group(_vig, _vig.copy())

        cine(self, plate_mob,
             [(title, "up", "s53c.article"),
              (attrib, "up", "s53c.attrib"),
              (who, "up", "s53c.who"),
              (controls, "up", "s53c.who"),
              (hero_vignette, "fade", "s53c.retain"),
              (gauge_3d, "grow", "s53c.eighty")])


# ------------------------------------------------------------------ S53D


class S53DTax20CancelledVs10(Scene):
    """True 20:10 bar comparison: judicially cancelled 20% vs draft 10%."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "documents.jpg", focus=(0.5, 0.45), darken=0.48,
            tint=0.38, sat=0.70, blur=4.5,
            scrims=(("top", 0.76, 0.44), ("bottom", 0.80, 0.46),
                    ("left", 0.55, 0.45), ("right", 0.55, 0.45)),
            glow=(0.5, 0.42, (251, 113, 133), 40),
        )
        baseline = Line(RIGHT * 5.4, LEFT * 5.4, color=CREAM, stroke_width=6, stroke_opacity=0.9)
        baseline.to_edge(DOWN, buff=1.55)
        clamp_safe(baseline)

        bar20 = bar_rect(2.25, 20 * 0.135, CORAL, opacity=0.92)
        bar20.next_to(baseline, UP, buff=0).shift(RIGHT * 3.15)
        cross = VGroup(
            Line(bar20.get_corner(DOWN + LEFT) + RIGHT * 0.15 + UP * 0.15,
                 bar20.get_corner(UP + RIGHT) + LEFT * 0.15 + DOWN * 0.15,
                 color=CREAM, stroke_width=9),
            Line(bar20.get_corner(UP + LEFT) + RIGHT * 0.15 + DOWN * 0.15,
                 bar20.get_corner(DOWN + RIGHT) + LEFT * 0.15 + UP * 0.15,
                 color=CREAM, stroke_width=9),
        )
        bar20_icon = icon("credit-card-fill", CREAM, 0.90).move_to(bar20.get_center())

        bar10 = bar_rect(2.25, 10 * 0.135, TEAL, opacity=0.92)
        bar10.next_to(baseline, UP, buff=0).shift(LEFT * 3.15)
        bar10_icon = icon("wifi", INK, 0.76).move_to(bar10.get_center())

        lab20 = fit(
            VGroup(
                rtl_row(pct_num("20", size=106, color=CORAL),
                        big("أُلغيت قضائياً", size=48, color=CREAM), buff=0.22),
                big("بطاقات شحن وتطبيقات · أيار 2026", size=42, color=CREAM),
            ).arrange(DOWN, buff=0.14),
            5.0,
        )
        lab20.next_to(bar20, UP, buff=0.30)
        clamp_safe(lab20)

        lab10 = fit(
            VGroup(
                rtl_row(pct_num("10", size=106, color=TEAL),
                        big("بالمسودة", size=48, color=CREAM), buff=0.22),
                big("هاتف نقال وإنترنت", size=46, color=CREAM),
            ).arrange(DOWN, buff=0.14),
            4.9,
        )
        lab10.next_to(bar10, UP, buff=0.30)
        clamp_safe(lab10)

        note = fit(big("أساس الحساب قد يختلف", size=52, color=GOLD), 10.2)
        note.next_to(baseline, DOWN, buff=0.28)
        clamp_safe(note)

        cine(self, plate_mob,
             [(baseline, "create", "s53d.twenty"),
              (bar20, "rise", "s53d.twenty"),
              (bar20_icon, "grow", "s53d.twenty"),
              (lab20, "up", "s53d.twenty"),
              (cross, "create", "s53d.cancelled"),
              (bar10, "rise", "s53d.ten"),
              (bar10_icon, "grow", "s53d.ten"),
              (lab10, "up", "s53d.ten"),
              (note, "up", "s53d.basis")])
