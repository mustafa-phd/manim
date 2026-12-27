"""Chapter 7 (S45-S53D) — boycott blocs, attendance, 950 vs 590 3D bars, and budget draft shots."""
import math

from manim import (DOWN, LEFT, ORIGIN, RIGHT, UP, Arrow, Circle,
                   DashedVMobject, Dot, Group, LaggedStart, Line, Rectangle,
                   Scene, ShrinkToCenter, Succession, VGroup)

from pipeline.arabic_text import pop_in, write_rtl
from pipeline.common import (CORAL, GOLD, GREEN, HEADLINE_MAX_WIDTH, SKY, TEAL,
                    VIOLET, bar_chart_3d, big, bignum, clamp_safe, deep_icon,
                    fit, frame_3d_safe, icon, institutional_plaque_3d,
                    load_icon, pct_num, pill, qmark, radial_gauge_3d, rtl_row)
from components.shot_helpers import (CH05_PLATES, bar_rect, chair,
                                     cine_cued as _cine_cued, dark_band, plaque)
from pipeline.theme import C

CREAM = C.CREAM
INK = C.SURFACE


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
            rtl_row(big("من قاطع الجلسة", size=54, color=CREAM),
                    qmark(size=62, color=GOLD), buff=0.16),
            5.6,
        )
        question.to_edge(UP, buff=0.38).to_edge(RIGHT, buff=0.85)

        context = fit(big("جلسة استكمال الكابينة كاملة", size=42, color=CREAM), 5.6)
        context.set_opacity(0.80)
        context_pill = pill(context, GOLD, pad_x=0.56, pad_y=0.30,
                            opacity=0.55, stroke_width=0)
        context_pill.next_to(question, DOWN, buff=0.22).align_to(question, RIGHT)
        clamp_safe(context_pill)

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
            bar_m = bar_rect(0.16, 0.72, color, opacity=1.0)
            label = fit(big(name, size=52, color=color), 4.0)
            rows.append(rtl_row(bar_m, label, buff=0.28))

        list_grp = Group(*rows).arrange(DOWN, buff=0.24, aligned_edge=RIGHT)
        list_grp.next_to(context_pill, DOWN, buff=0.35).align_to(question, RIGHT)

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
        hero = fit(
            VGroup(bignum("25", size=215, color=CORAL),
                   big("وزيراً", size=70, color=CREAM),
                   fit(big("من 26 حقيبة · وحدة شاغرة", size=34, color=CREAM), 3.65)
                   ).arrange(DOWN, buff=0.14),
            3.65,
        )
        hero.to_edge(LEFT, buff=0.75).shift(UP * 0.15)

        panel = plaque(8.15, 3.55, color=CORAL)
        panel.to_edge(RIGHT, buff=0.65).to_edge(DOWN, buff=0.52)

        deputies = fit(
            rtl_row(
                big("وفوقهم", size=44, color=CREAM),
                bignum("3", size=76, color=GOLD),
                big("نواب رئيس وزراء", size=50, color=CREAM),
                *[chair(width=0.42, color=c) for c in (GOLD, TEAL, VIOLET)],
                buff=0.26,
            ),
            7.55,
        )
        deputies.move_to(panel.get_top()).shift(DOWN * 0.75)

        tile_colors = (TEAL, GOLD, SKY, VIOLET, CORAL)
        tile_mobs = []
        for i in range(26):
            if i == 25:
                tile = Rectangle(width=0.50, height=0.46, fill_opacity=0,
                                 stroke_color=CREAM, stroke_width=3, stroke_opacity=0.85)
            else:
                tile = Rectangle(width=0.50, height=0.46,
                                 fill_color=tile_colors[i % len(tile_colors)],
                                 fill_opacity=0.92, stroke_width=0)
            tile_mobs.append(tile)
        tiles = VGroup(*tile_mobs).arrange_in_grid(rows=2, cols=13, buff=(0.085, 0.35))
        tiles.next_to(deputies, DOWN, buff=0.42)
        expansion = Group(panel, deputies, tiles)

        reasons = []
        for name, color in [
            ("اعتراض على توسيع الحكومة", GOLD),
            ("مقاطعة جلسة الكابينة كلها", TEAL),
            ("مو بس هاي الوزارة", CORAL),
        ]:
            text = fit(big(name, size=50, color=color), 7.6)
            band = dark_band(text.width + 0.85, 1.05, 0.82)
            sign = VGroup(band, text.move_to(band.get_center()))
            sign.next_to(panel, UP, buff=0.85)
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
        radii = [2.15, 2.45, 2.75, 3.05, 3.35, 3.65, 3.95]
        counts = [round(329 * r / sum(radii)) for r in radii]
        counts[-1] += 329 - sum(counts)
        spots = []
        for radius, count in zip(radii, counts):
            for i in range(count):
                deg = 12 + i * (156 / max(count - 1, 1))
                ang = math.radians(deg)
                spots.append((deg, radius,
                              radius * math.cos(ang) * 1.52,
                              -2.45 + radius * math.sin(ang) * 0.98))
        spots.sort(key=lambda t: (t[0], t[1]))
        seats = VGroup()
        for idx, (_deg, _r, x, y) in enumerate(spots):
            if idx < 261:
                s = Dot(ORIGIN, radius=0.082, color=TEAL)
            else:
                s = Circle(radius=0.082, stroke_color=CORAL, stroke_width=3.5)
            s.shift(RIGHT * x + UP * y)
            seats.add(s)

        hero = fit(
            rtl_row(bignum("261", size=200, color=TEAL),
                    big("حضر", size=72, color=CREAM), buff=0.34),
            6.4,
        )
        hero.to_edge(UP, buff=0.45).shift(RIGHT * 1.55)

        absent = fit(
            rtl_row(bignum("68", size=92, color=CORAL),
                    big("غاب", size=54, color=CREAM), buff=0.28),
            3.6,
        )
        absent.to_edge(LEFT, buff=0.75).shift(UP * 1.72)

        total = rtl_row(big("من", size=46, color=CREAM),
                        bignum("329", size=80, color=GOLD),
                        big("نائباً", size=46, color=CREAM), buff=0.26)
        total.to_edge(DOWN, buff=0.58)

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
        side68 = 4.2
        side18 = side68 * math.sqrt(18 / 68)
        sq68 = plaque(side68, side68, color=SKY)
        sq68.to_edge(LEFT, buff=0.75).to_edge(DOWN, buff=0.75)

        sq18 = plaque(side18, side18, color=CORAL)
        sq18.to_edge(RIGHT, buff=0.95).align_to(sq68, DOWN)

        absent = fit(
            VGroup(bignum("68", size=230, color=SKY),
                   big("كل الغائبين", size=62, color=CREAM)).arrange(DOWN, buff=0.26),
            side68 - 0.62,
        ).move_to(sq68.get_center())

        declared = fit(
            VGroup(bignum("18", size=118, color=CORAL),
                   big("نواب الكتل", size=40, color=CREAM),
                   big("الثلاث", size=40, color=CREAM)).arrange(DOWN, buff=0.14),
            side18 - 0.40,
        ).move_to(sq18.get_center())

        q_text = fit(
            VGroup(big("شگد منهم", size=44, color=GOLD),
                   big("مقاطع صدگ؟", size=44, color=CREAM)).arrange(DOWN, buff=0.14),
            3.55,
        )
        q = pill(q_text, GOLD, pad_x=0.58, pad_y=0.42, fill=C.BG, opacity=0.94, stroke_width=4)

        tag_t = fit(
            VGroup(big("المساحة متناسبة", size=58, color=GOLD),
                   big("مع العدد", size=58, color=GOLD)).arrange(DOWN, buff=0.18),
            4.30,
        )
        tag = pill(tag_t, GOLD, pad_x=0.62, pad_y=0.44, fill=C.BG, opacity=0.92, stroke_width=3.5)

        mid_col = Group(q, tag).arrange(DOWN, buff=0.78)
        gap_cx = (sq68.get_right()[0] + sq18.get_left()[0]) / 2
        mid_col.move_to(ORIGIN).shift(RIGHT * gap_cx + UP * 0.12)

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
        phrase.to_edge(RIGHT, buff=0.85).to_edge(UP, buff=0.65)
        clamp_safe(phrase)

        phrase_glow = CH05_PLATES.glow_mob((18, 0, 43), 7.2, 215)
        phrase_glow.scale_to_fit_height(4.2).move_to(phrase.get_center())

        def choice(color, icon_name, text):
            body = fit(
                rtl_row(big(text, size=54, color=CREAM),
                        deep_icon(icon_name, color, height=0.72), buff=0.30),
                4.55,
            )
            return pill(body, color, pad_x=0.65, pad_y=0.30,
                        fill=C.BG, opacity=0.90, stroke_width=4)

        chip_r = choice(CORAL, "people-fill", "درجات حزبية؟")
        or_word = big("لو", size=58, color=GOLD)
        chip_l = choice(TEAL, "wallet-fill", "ضبط الصرف؟")
        bottom_row = Group(chip_l, or_word, chip_r).arrange(RIGHT, buff=0.58)
        bottom_row.to_edge(DOWN, buff=0.52)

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
            VGroup(big("تحذير", size=142, color=CORAL),
                   big("هيام الياسري", size=56, color=CREAM)).arrange(DOWN, buff=0.16),
            5.2,
        )
        who.to_edge(RIGHT, buff=0.85).to_edge(UP, buff=0.55)

        def figure_card(width, color, icon_name, row):
            card = plaque(width, 1.92, color=color)
            fit(row, width - 1.95).move_to(card.get_center()).shift(RIGHT * 0.45)
            icon_mob = deep_icon(icon_name, color, height=0.78)
            icon_mob.move_to(card.get_left()).shift(RIGHT * 0.62)
            return Group(card, row, icon_mob)

        dept = figure_card(
            6.05, GOLD, "building-fill",
            rtl_row(big("ما لا يقل عن", size=42, color=CREAM),
                    bignum("25", size=118, color=GOLD),
                    big("قسماً", size=56, color=CREAM), buff=0.26),
        )
        dept.to_edge(LEFT, buff=0.55).shift(UP * 0.95)

        section = figure_card(
            6.85, CORAL, "diagram-3-fill",
            rtl_row(big("بعض النقلات:", size=42, color=CORAL),
                    big("أكثر من", size=42, color=CREAM),
                    bignum("75", size=118, color=CORAL),
                    big("شعبة", size=56, color=CREAM), buff=0.24),
        )
        section.next_to(dept, DOWN, buff=0.58).align_to(dept, LEFT).shift(RIGHT * 0.45)

        hero_ring = Circle(radius=1.58, stroke_color=CORAL, stroke_width=5, stroke_opacity=0.55)
        hero_ring.next_to(who, DOWN, buff=0.65)
        hero_icon = deep_icon("archive-fill", CORAL, height=2.05).move_to(hero_ring.get_center())
        drawers = Group(
            CH05_PLATES.glow_ellipse(5.6, 4.6, (251, 113, 133), 46).move_to(hero_ring.get_center()),
            hero_ring, hero_icon,
        )
        who_glow = CH05_PLATES.glow_ellipse(6.2, 4.4, (251, 113, 133), 54).move_to(who.get_center())

        cine(self, plate_mob,
             [(who_glow, "fade", "s50.who"),
              (who, "right", "s50.who"),
              (drawers, "up", "s50.who"),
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
        divider = Line(UP * 2.55, DOWN * 2.05, color=CREAM, stroke_width=4, stroke_opacity=0.45)
        divider.shift(RIGHT * 0.15)

        dept_panel = plaque(5.55, 4.75, color=GOLD)
        dept_panel.next_to(divider, RIGHT, buff=0.62)
        dept_head = fit(
            rtl_row(big("ما لا يقل عن", size=44, color=CREAM),
                    bignum("25", size=118, color=GOLD),
                    big("قسماً", size=58, color=GOLD), buff=0.26),
            5.0,
        )
        dept_head.move_to(dept_panel.get_top()).shift(DOWN * 0.72)
        grid = VGroup(*[Dot(radius=0.15, color=GOLD) for _ in range(25)]).arrange_in_grid(
            rows=5, cols=5, buff=(0.50, 0.14),
        ).move_to(dept_panel.get_center()).shift(DOWN * 0.15)
        dept_unit = big("وحدة: أقسام", size=38, color=CREAM)
        dept_unit.move_to(dept_panel.get_bottom()).shift(UP * 0.58)
        dept = Group(dept_panel, dept_head, grid, dept_unit)

        sec_panel = plaque(5.55, 4.75, color=CORAL)
        sec_panel.next_to(divider, LEFT, buff=0.62)
        dozens = fit(big("عشرات الشعب", size=50, color=TEAL), 4.25)
        dozens.move_to(sec_panel.get_top()).shift(DOWN * 0.75)
        dozens_box = DashedVMobject(
            Rectangle(width=5.05, height=1.28, fill_opacity=0,
                      stroke_color=TEAL, stroke_width=4),
            num_dashes=36, dashed_ratio=0.55,
        ).move_to(dozens.get_center())
        over75 = fit(
            rtl_row(big("أكثر من", size=46, color=CREAM),
                    bignum("75", size=118, color=CORAL),
                    big("شعبة", size=58, color=CREAM), buff=0.26),
            5.0,
        ).next_to(dozens_box, DOWN, buff=0.28)
        sec_icon = deep_icon("diagram-3-fill", CORAL, height=0.95)
        sec_icon.next_to(over75, DOWN, buff=0.25)
        sec_unit = big("وحدة: شعب", size=44, color=CREAM)
        sec_unit.move_to(sec_panel.get_bottom()).shift(UP * 0.55)

        unit = fit(big("وحدة العدّ تحتاج نص المؤتمر الكامل", size=50, color=GOLD), 10.5)
        unit.to_edge(DOWN, buff=0.45)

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
        question.to_edge(UP, buff=0.48).shift(RIGHT * 0.20)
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

        start = fit(
            rtl_row(big("نحو", size=54, color=CREAM),
                    bignum("300", size=175, color=SKY), buff=0.30),
            3.55,
        )
        start.to_edge(RIGHT, buff=0.85).to_edge(UP, buff=0.95)
        start_people = people(3, SKY).next_to(start, DOWN, buff=0.32)
        start_block = Group(start, start_people)

        reach = fit(
            rtl_row(big("نحو", size=54, color=CREAM),
                    bignum("600", size=175, color=GOLD),
                    big("موظف", size=58, color=CREAM), buff=0.30),
            4.45,
        )
        reach.next_to(start, LEFT, buff=2.15)
        reach_people = people(6, GOLD).next_to(reach, DOWN, buff=0.32)

        arrow = Arrow(
            start.get_left() + LEFT * 0.15, reach.get_right() + RIGHT * 0.15,
            color=GOLD, stroke_width=11, buff=0,
            max_tip_length_to_length_ratio=0.30,
        )
        nodate = pill(fit(big("بلا موعد وصول", size=46, color=CORAL), 2.85),
                      CORAL, pad_x=0.42, pad_y=0.22, fill=C.BG, opacity=0.92, stroke_width=3.5)
        nodate.next_to(arrow, DOWN, buff=0.42)
        reach_block = Group(arrow, reach, reach_people, nodate)

        divider = DashedVMobject(
            Line(RIGHT * 6.35, LEFT * 6.35, color=CREAM, stroke_width=4, stroke_opacity=0.55),
            num_dashes=26,
        ).move_to(ORIGIN).shift(DOWN * 0.28)
        versus_pill = pill(fit(big("مقابل", size=44, color=GOLD), 1.9),
                           GOLD, pad_x=0.45, pad_y=0.20, fill=C.BG, opacity=0.95, stroke_width=3)
        versus_pill.move_to(divider.get_center())
        versus = Group(divider, versus_pill)

        staff = VGroup(
            fit(rtl_row(big("كوادر الهيئة", size=56, color=CREAM),
                        big("حوالي", size=50, color=TEAL), buff=0.78), 5.40),
            fit(bignum("4,000", size=195, color=TEAL), 4.9),
        ).arrange(DOWN, buff=0.14)
        staff.to_edge(RIGHT, buff=0.85).to_edge(DOWN, buff=0.55)
        staff_block = Group(versus, staff)

        q_t = fit(
            VGroup(big("يشمل المنقولين", size=56, color=GOLD),
                   big("لو مركز الوزارة بس؟", size=56, color=CREAM)).arrange(DOWN, buff=0.16),
            5.55,
        )
        question = pill(q_t, CORAL, pad_x=0.58, pad_y=0.38, fill=C.BG, opacity=0.92, stroke_width=4)
        question.to_edge(LEFT, buff=0.75).to_edge(DOWN, buff=0.65)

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
            "ch08_10/bank.jpg", 6.3, 6.4, focus=(0.45, 0.74),
            feather=0.20, darken=0.90, tint=0.24, sat=0.85,
        )
        building.to_edge(RIGHT, buff=0.0).to_edge(DOWN, buff=0.0)

        late = fit(
            VGroup(big("بلا ميزانية", size=165, color=TEAL),
                   big("معلنة", size=96, color=GOLD)).arrange(DOWN, buff=0.24),
            6.95,
        )
        posts = fit(big("مناصب ورواتب تنخلق", size=64, color=C.CORAL_LIGHT), 6.7)
        question = fit(big("منين تندفع؟", size=70, color=CREAM), 5.6)
        left_col = Group(late, posts, question).arrange(DOWN, buff=0.45)
        left_col.to_edge(LEFT, buff=0.65).shift(DOWN * 0.35)

        late_glow = Group(
            CH05_PLATES.glow_ellipse(HEADLINE_MAX_WIDTH, 6.6, (18, 0, 43), 252).move_to(late.get_center()),
            CH05_PLATES.glow_ellipse(9.6, 4.4, (18, 0, 43), 248).move_to(late.get_center()).shift(UP * 0.5),
            CH05_PLATES.glow_ellipse(8.6, 3.2, (18, 0, 43), 250).move_to(late.get_center()).shift(UP * 0.4),
        )

        hero_ring = Circle(radius=1.12, stroke_color=GOLD, stroke_width=10,
                           fill_color=C.BG, fill_opacity=0.82)
        hero_ring.to_edge(RIGHT, buff=1.35).to_edge(UP, buff=0.85)
        hero_q = qmark(size=165, color=GOLD).move_to(hero_ring.get_center())
        hook_pt = hero_ring.get_top() + UP * 0.52
        cable = Group(
            DashedVMobject(Line(hook_pt, hero_ring.get_top(), color=GOLD,
                                stroke_width=5, stroke_opacity=0.80), num_dashes=5),
            Dot(hook_pt, radius=0.10, color=GOLD),
        )
        hero = Group(
            CH05_PLATES.glow_ellipse(4.6, 4.6, (240, 180, 41), 120).move_to(hero_ring.get_center()),
            cable, hero_ring, hero_q,
        )

        cine(self, plate_mob,
             [(building, "rise", "s53.building"),
              (late_glow, "fade", "s53.roof"),
              (posts, "up", "s53.crane"),
              (late, "zoom", "s53.late"),
              (hero, "drop", "s53.late"),
              (question, "up", "s53.late")])
        _play_rehook_beat(self, "rehook.ch07_pocket_tax", "والسؤال اللي يهم جيبك أكثر")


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
            rtl_row(big("مسودة موازنة", size=64, color=CREAM),
                    bignum("2027", size=72, color=GOLD),
                    big("المتداولة", size=64, color=CREAM), buff=0.28),
            10.5,
        )
        attrib = fit(big("حسب استعراض منقول · مو قانون نافذ", size=42, color=GOLD), 9.5)
        hero = fit(
            rtl_row(big("ضريبة مبيعات", size=66, color=CREAM),
                    pct_num("10", size=190, color=TEAL),
                    big("على النقال والإنترنت", size=66, color=CREAM), buff=0.46),
            11.8,
        )
        question = fit(big("استمرار لو فرض جديد؟", size=68, color=CORAL), 10.5)

        col = Group(title, attrib, hero, question).arrange(DOWN, buff=0.45)
        col.move_to(ORIGIN).shift(UP * 0.25)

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
            rtl_row(big("موازنة", size=64, color=CREAM),
                    bignum("2027", size=72, color=GOLD), buff=0.28),
            10.5,
        ).to_edge(UP, buff=0.32).shift(RIGHT * 0.35)

        def date_card(color, day, lines):
            card = plaque(5.50, 3.12, color=color)
            body = fit(
                VGroup(
                    bignum(day, size=150, color=color),
                    rtl_row(big("كانون الأول", size=52, color=CREAM),
                            bignum("2026", size=56, color=CREAM), buff=0.24),
                    *[big(s, size=46, color=CREAM) for s in lines],
                ).arrange(DOWN, buff=0.16),
                4.95,
            ).move_to(card.get_center())
            return Group(card, body)

        discussed = date_card(GOLD, "15", ("ناقشها مجلس الوزراء",))
        statement = date_card(TEAL, "19", ("بيان المجلس: جلسة إضافية", "للتصويت والإحالة"))
        cards = Group(statement, discussed).arrange(RIGHT, buff=1.34)
        cards.next_to(title, DOWN, buff=0.28)

        clash = qmark(size=96, color=GOLD).move_to(cards.get_center())
        clash_pool = CH05_PLATES.glow_ellipse(2.6, 2.6, (18, 0, 43), 235).move_to(clash.get_center())

        two = fit(big("روايتان", size=50, color=GOLD), 4.5).next_to(cards, DOWN, buff=0.20)
        reports = pill(
            fit(big("تقارير إعلامية: صوّت وأحاله بيوم المناقشة نفسه", size=44, color=CREAM), HEADLINE_MAX_WIDTH),
            CORAL, pad_x=0.58, pad_y=0.22, fill=C.BG, opacity=0.92, stroke_width=3.5,
        ).next_to(two, DOWN, buff=0.22)

        update_t = fit(
            rtl_row(
                big("تحديث: تأجّل التصويت من", size=40, color=GOLD),
                bignum("26", size=48, color=CREAM),
                big("إلى", size=40, color=GOLD),
                bignum("29", size=48, color=TEAL),
                big("كانون الأول", size=40, color=GOLD),
                bignum("2026", size=48, color=CREAM), buff=0.22,
            ),
            10.4,
        )
        update = pill(update_t, GOLD, pad_x=0.58, pad_y=0.20, fill=C.BG, opacity=0.94, stroke_width=3)
        update.next_to(reports, DOWN, buff=0.22)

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
        attrib = pill(
            fit(big("بالمسودة المتداولة · حسب استعراض نبيل المرسومي", size=44, color=GOLD), 10.8),
            GOLD, pad_x=0.58, pad_y=0.24, fill=C.BG, opacity=0.92, stroke_width=3,
        )
        line1 = fit(big("رسوم إعلانات المشاهير", size=76, color=CREAM), HEADLINE_MAX_WIDTH)
        line2 = fit(big("وصناع المحتوى", size=84, color=GOLD), 11.2)

        hero_ring = Circle(radius=0.92, stroke_color=CORAL, stroke_width=5, stroke_opacity=0.60)
        hero_icon = deep_icon("megaphone-fill", CORAL, height=1.15).move_to(hero_ring.get_center())
        hero = Group(
            CH05_PLATES.glow_ellipse(4.2, 3.4, (251, 113, 133), 44).move_to(hero_ring.get_center()),
            hero_ring, hero_icon,
        )
        norate = pill(
            fit(big("بلا نسبة منشورة تُحسب", size=68, color=CORAL), HEADLINE_MAX_WIDTH),
            CORAL, pad_x=0.66, pad_y=0.30, fill=C.BG, opacity=0.94, stroke_width=4,
        )

        col = Group(attrib, line1, line2, hero, norate).arrange(DOWN, buff=0.32)
        col.move_to(ORIGIN)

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
        attrib = fit(big("حسب استعراض نبيل المرسومي", size=42, color=GOLD), 10.5)
        who = fit(big("صلاحية للوزراء والمحافظين: فرض الرسوم وتعديلها", size=54, color=CREAM), 11.6)
        controls = pill(big("بضوابط إدارية", size=42, color=TEAL),
                        TEAL, pad_x=0.58, pad_y=0.22, fill=C.BG, opacity=0.92, stroke_width=3.5)

        gauge_3d = radial_gauge_3d(
            0.80,
            outer_radius=1.12,
            inner_radius=0.78,
            depth=0.32,
            color=GOLD,
            track_color=C.SLATE,
            center_label="80%",
            subtitle="يحتفظون بيها",
            label_size=46,
            subtitle_size=40,
            tilt_deg=(12, -12),
        )
        frame_3d_safe(gauge_3d)

        col = Group(title, attrib, who, controls, gauge_3d).arrange(DOWN, buff=0.28)
        col.move_to(ORIGIN)
        title.shift(RIGHT * 0.45)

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
        baseline = Line(RIGHT * 5.9, LEFT * 5.9, color=CREAM, stroke_width=6, stroke_opacity=0.9)
        baseline.to_edge(DOWN, buff=1.55)

        bar20 = bar_rect(2.35, 20 * 0.155, CORAL, opacity=0.92)
        bar20.next_to(baseline, UP, buff=0).shift(RIGHT * 3.55)
        cross = VGroup(
            Line(bar20.get_corner(DOWN + LEFT) + RIGHT * 0.15 + UP * 0.15,
                 bar20.get_corner(UP + RIGHT) + LEFT * 0.15 + DOWN * 0.15,
                 color=CREAM, stroke_width=9),
            Line(bar20.get_corner(UP + LEFT) + RIGHT * 0.15 + DOWN * 0.15,
                 bar20.get_corner(DOWN + RIGHT) + LEFT * 0.15 + UP * 0.15,
                 color=CREAM, stroke_width=9),
        )
        bar20_icon = icon("credit-card-fill", CREAM, 0.95).move_to(bar20.get_center())

        bar10 = bar_rect(2.35, 10 * 0.155, TEAL, opacity=0.92)
        bar10.next_to(baseline, UP, buff=0).shift(LEFT * 3.55)
        bar10_icon = icon("wifi", INK, 0.80).move_to(bar10.get_center())

        lab20 = fit(
            VGroup(
                rtl_row(bignum("%20", size=118, color=CORAL),
                        big("أُلغيت قضائياً", size=52, color=CREAM), buff=0.26),
                big("بطاقات شحن وتطبيقات · أيار 2026", size=46, color=CREAM),
            ).arrange(DOWN, buff=0.16),
            5.3,
        )
        lab20.next_to(bar20, UP, buff=0.35)
        clamp_safe(lab20)

        lab10 = fit(
            VGroup(
                rtl_row(bignum("%10", size=118, color=TEAL),
                        big("بالمسودة", size=52, color=CREAM), buff=0.26),
                big("هاتف نقال وإنترنت", size=50, color=CREAM),
            ).arrange(DOWN, buff=0.16),
            5.2,
        )
        lab10.next_to(bar10, UP, buff=0.35)
        clamp_safe(lab10)

        note = fit(big("أساس الحساب قد يختلف", size=58, color=GOLD), 11.0)
        note.next_to(baseline, DOWN, buff=0.48)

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
