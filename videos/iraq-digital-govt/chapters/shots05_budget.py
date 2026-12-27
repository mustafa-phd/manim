"""Chapters 5-7 kit + S31-S36 — institutional budget and decree choreography (2D HUD via register_fixed_hud)."""
from manim import (DOWN, LEFT, ORIGIN, RIGHT, UP, Arrow, Circle, DashedLine,
                   Dot, Group, Line, Scene, VGroup)

from chapters._helpers import (CAPTION_SAFE_BOTTOM_BUFF, CH05_PLATES,
                               cine_cued_hud as cine, pct_value as pct_num,
                               play_pill_rehook as _play_cta_beat)
from pipeline.common import (CORAL, GOLD, SKY, TEAL, big, bignum, clamp_safe, clear_of,
                    deep_icon, fit, frame_3d_safe, load_icon,
                    pct_mark as pct_mark, qmark as qmark,
                    radial_gauge_3d, rtl_row)
from components.shot_helpers import (H as H, SMPTE_SIDE_BUFF,
                                     SMPTE_TOP_BUFF, W as W, bar_rect,
                                     clamp_container, container)
from components.tokens import C

CREAM = C.CREAM


def container_plate(darken=0.30, tint=0.38, sat=0.55, blur=4.0):
    """Graded 4K container-lift plate via unified CH05_PLATES builder (zero raw PIL)."""
    return CH05_PLATES.plate2(
        "container_lift.jpg",
        crop=(0.025, 0.125, 0.975, 0.925),
        focus=(0.5, 0.5),
        darken=darken,
        tint=tint,
        sat=sat,
        blur=blur,
        scrims=(("top", 0.82, 0.46), ("bottom", 0.88, 0.52),
                ("left", 0.62, 0.48), ("right", 0.62, 0.48)),
    )


# ------------------------------------------------------------------ S31


class S31Accounts2025(Scene):
    """Central Bank 2025 rate (1,310 IQD/USD) centred over dollar bundles plate."""
    def construct(self):
        plate_mob = CH05_PLATES.plate(
            "extra-sources/s31-dollar-bundles-pexels-john-guccione.jpg",
            focus=(0.5, 0.45), darken=0.38, tint=0.26,
            scrims=(("bottom", 0.84, 0.46), ("top", 0.78, 0.42),
                    ("left", 0.65, 0.5), ("right", 0.65, 0.5)),
        )
        label = fit(big("سعر المركزي", size=58, color=CREAM), 7.4)
        year = bignum("2025", size=52, color=TEAL)
        hero = bignum("1,310", size=220, color=GOLD)
        stamp = big("دينار للدولار", size=58, color=CREAM)
        col = Group(label, year, hero, stamp).arrange(DOWN, buff=0.26)
        col.move_to(ORIGIN).shift(RIGHT * 0.20 + UP * 0.12)
        clamp_container(col, max_height=5.0)

        cine(self, plate_mob,
             [(label, "grow", "s31.label"),
              (year, "up", "s31.hero"), (hero, "grow", "s31.hero"),
              (stamp, "grow", "s31.unit")])


# ------------------------------------------------------------------ S32


class S32OilShare(Scene):
    """True-3D extruded oil-share radial gauge (88% oil vs 12% non-oil) over 4K oilfield plate."""
    def construct(self):
        plate_mob = CH05_PLATES.plate(
            "oilfield.jpg", focus=(0.5, 0.45), darken=0.40,
            tint=0.28, scrims=(("top", 0.84, 0.48), ("left", 0.84, 0.56), ("bottom", 0.86, 0.52)),
        )
        gauge_3d = radial_gauge_3d(
            0.88,
            outer_radius=1.88,
            inner_radius=1.32,
            depth=0.38,
            color=GOLD,
            track_color=TEAL,
            center_label="88%",
            subtitle="النفط 2025",
            label_size=60,
            subtitle_size=40,
            tilt_deg=(14, -14),
        )
        frame_3d_safe(gauge_3d)
        gauge_3d.to_edge(RIGHT, buff=1.85).shift(UP * 0.25)

        oil_ic = load_icon("fuel-pump-fill", pack="bootstrap", color=GOLD, height=0.52)
        oil_ic.next_to(gauge_3d, UP, buff=0.14)

        other = fit(
            rtl_row(
                load_icon("pie-chart-fill", pack="bootstrap", color=TEAL, height=0.48),
                big("غير النفط", size=48, color=TEAL),
                pct_num("12", size=68, color=TEAL),
                buff=0.20,
            ),
            4.20,
        )
        other.to_edge(LEFT, buff=SMPTE_SIDE_BUFF).shift(UP * 1.50)
        clamp_safe(other)

        leader = Line(
            other.get_right() + RIGHT * 0.18,
            gauge_3d.get_top() + LEFT * 0.85 + DOWN * 0.45,
            color=TEAL, stroke_width=5,
        )
        cine(self, plate_mob,
             [(gauge_3d, "grow", "s32.ring"),
              (oil_ic, "fade", "s32.centre"),
              (leader, "create", "s32.leader"),
              (other, "right", "s32.other")])


# ------------------------------------------------------------------ S33


class S33NonOilTotal(Scene):
    """~15T IQD (~$11.5B) non-oil revenue total over dimmed port crane plate."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "portcrane.jpg", focus=(0.5, 0.42), darken=0.36,
            tint=0.30, sat=0.85, blur=2.2,
            scrims=(("top", 0.80, 0.46), ("right", 0.72, 0.52),
                    ("left", 0.72, 0.52), ("bottom", 0.86, 0.52)),
            glow=(0.5, 0.38, (45, 212, 191), 36),
        )
        main = rtl_row(big("حوالي", size=52, color=CREAM),
                       bignum("15", size=164, color=TEAL), buff=0.28)
        unit = fit(big("تريليون دينار", size=84, color=CREAM), 5.4)
        top_row = Group(unit, main).arrange(RIGHT, buff=0.62)
        year = bignum("2025", size=44, color=GOLD)
        customs = fit(big("إيرادات غير نفطية", size=62, color=GOLD), 7.6)
        approx = fit(
            rtl_row(big("≈", size=52, color=GOLD),
                    bignum("11.5", size=86, color=GOLD),
                    big("مليار دولار", size=54, color=CREAM), buff=0.24),
            7.4,
        )
        stack = Group(year, top_row, customs, approx).arrange(DOWN, buff=0.36).move_to(ORIGIN)
        year.set_x(main.get_center()[0])
        clamp_container(stack, max_width=10.8)
        customs_glow = CH05_PLATES.glow_mob((240, 180, 41), width=8.8, alpha=92)
        customs_glow.move_to(customs.get_center())

        cine(self, plate_mob,
             [(year, "fade", "s33.year"), (main, "zoom", "s33.hero"),
              (unit, "zoom", "s33.hero"),
              (customs_glow, "fade", "s33.customs"),
              (customs, "up", "s33.customs"),
              (approx, "up", "s33.approx")])


# ------------------------------------------------------------------ S33b


class S33bHalfOilDay(Scene):
    """Two honest RTL bars: $228M oil day vs $84M tax (< half an oil day)."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s33b_half_oil_day_export.jpg", focus=(0.5, 0.45),
            darken=0.38, tint=0.30, sat=0.90, blur=2.5,
            scrims=(("top", 0.82, 0.46), ("bottom", 0.84, 0.48)),
            glow=(0.62, 0.4, (240, 180, 41), 40),
        )
        title = fit(big("يوم نفطي واحد", size=52, color=GOLD), 6.0)
        title.to_edge(UP, buff=SMPTE_TOP_BUFF + 0.04).shift(RIGHT * 0.30)
        clamp_safe(title)

        track_w = 8.4
        day_lab = fit(
            rtl_row(bignum("228", size=76, color=GOLD),
                    big("مليون/يوم", size=42, color=CREAM), buff=0.22),
            7.2,
        )
        day_lab.next_to(title, DOWN, buff=0.16)

        day_track = bar_rect(track_w, 0.62, C.SURFACE_DEEP, opacity=0.9)
        day_track.set_stroke(CREAM, width=3, opacity=0.65)
        day_track.next_to(day_lab, DOWN, buff=0.12)
        day_fill = bar_rect(track_w, 0.62, GOLD, opacity=0.97)
        day_fill.move_to(day_track.get_center())

        tax_lab = fit(
            rtl_row(bignum("84", size=76, color=SKY),
                    big("مليون ضريبة", size=42, color=CREAM), buff=0.22),
            7.2,
        )
        tax_lab.next_to(day_track, DOWN, buff=0.20)

        tax_track = bar_rect(track_w, 0.62, C.SURFACE_DEEP, opacity=0.9)
        tax_track.set_stroke(CREAM, width=3, opacity=0.65)
        tax_track.next_to(tax_lab, DOWN, buff=0.12)
        tax_fill = bar_rect(track_w * 84 / 228, 0.62, SKY, opacity=0.98)
        tax_fill.set_stroke(CREAM, width=3, opacity=0.9)
        tax_fill.move_to(tax_track.get_center()).align_to(tax_track, RIGHT)

        mid_x = day_track.get_center()[0]
        half_line = VGroup(
            DashedLine([mid_x, day_track.get_top()[1] + 0.12, 0],
                       [mid_x, day_track.get_bottom()[1] - 0.14, 0],
                       color=CREAM, stroke_width=6, dash_length=0.16),
            DashedLine([mid_x, tax_track.get_top()[1] + 0.12, 0],
                       [mid_x, tax_track.get_bottom()[1] - 0.18, 0],
                       color=CREAM, stroke_width=6, dash_length=0.16),
        )
        half_lab = big("نصف يوم", size=42, color=CREAM)
        half_lab.next_to(half_line, DOWN, buff=0.14)
        clamp_safe(half_lab)

        cine(self, plate_mob,
             [(title, "grow", "s33b.day"),
              (day_lab, "grow", "s33b.day"),
              (Group(day_track, day_fill), "bar", "s33b.day"),
              (tax_lab, "grow", "s33b.tax"),
              (Group(tax_track, tax_fill), "bar", "s33b.tax"),
              (half_line, "create", "s33b.half"),
              (half_lab, "grow", "s33b.half")])


# ------------------------------------------------------------------ S34


class S34CustomsAlone(Scene):
    """Customs alone 2025: 2.4-2.6T IQD (> $1.8B) over dimmed container plate."""
    def construct(self):
        plate_mob = container_plate()
        label = big("الكمارك وحدها", size=60, color=GOLD)
        year = bignum("2025", size=52, color=CREAM)
        head = fit(rtl_row(label, year, buff=0.30), 7.4)

        hero = bignum("2.4–2.6", size=185, color=GOLD)
        unit = big("تريليون دينار", size=82, color=CREAM)
        line = fit(rtl_row(hero, unit, buff=0.36, aligned_edge=DOWN), 10.4)

        rail = Line(LEFT * 4.4, RIGHT * 4.4, color=GOLD, stroke_width=6, stroke_opacity=0.9)

        tag = big("تقديرات متباينة", size=42, color=C.GOLD_LIGHT)

        approx = fit(
            rtl_row(big("أكثر من", size=50, color=CREAM),
                    bignum("1.8", size=80, color=GOLD),
                    big("مليار دولار", size=50, color=CREAM), buff=0.24),
            8.2,
        )
        stack = Group(head, line, rail, tag, approx).arrange(DOWN, buff=0.32).move_to(ORIGIN)
        clamp_container(stack, max_width=10.8)
        hero_glow = CH05_PLATES.glow_mob((240, 180, 41), width=9.6, alpha=88)
        hero_glow.move_to(line.get_center())

        cine(self, plate_mob,
             [(label, "right", "s34.cables"),
              (hero_glow, "fade", "s34.box"),
              (hero, "zoom", "s34.box"),
              (tag, "fade", "s34.box"),
              (unit, "up", "s34.hero"),
              (approx, "up", "s34.approx"),
              (rail, "create", "s34.quay_gold"),
              (year, "fade", "s34.quay_rest")])


# ------------------------------------------------------------------ S35


class S35FarFromSecond(Scene):
    """Three honest-scale columns on one baseline: customs $1,800M vs saving $150M vs tax $84M."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s35_digital_vs_oil_gap.jpg", focus=(0.5, 0.45),
            darken=0.38, tint=0.34, sat=0.62, blur=3.5,
            scrims=(("top", 0.80, 0.44), ("bottom", 0.82, 0.46)),
            glow=(0.72, 0.35, (240, 180, 41), 38),
        )
        tower_h = 3.05
        baseline = Line(LEFT * 5.20, RIGHT * 5.20, color=CREAM, stroke_width=7)
        baseline.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF + 0.22)
        clamp_safe(baseline)
        base_y = baseline.get_center()[1]

        title = fit(big("كل واحد وحده", size=54, color=CREAM), 4.0)
        title.to_edge(UP, buff=SMPTE_TOP_BUFF + 0.04).to_edge(LEFT, buff=1.65)
        clamp_safe(title)

        layer_colors = [C.GOLD_DEEP, C.GOLD_DEEP, C.GOLD, C.GOLD,
                        C.GOLD, C.GOLD, C.GOLD, C.GOLD_LIGHT]
        tower = VGroup(*[
            container(width=1.75, height=tower_h / 8, color=c)
            for c in layer_colors
        ]).arrange(UP, buff=0)
        tower.next_to(baseline, UP, buff=0).align_to(baseline, RIGHT).shift(LEFT * 0.35)
        clamp_safe(tower)

        tall_lab = fit(
            VGroup(
                big("كمارك 2025", size=40, color=GOLD),
                rtl_row(big("أكثر من", size=38, color=CREAM),
                        bignum("1,800", size=80, color=GOLD),
                        big("مليون دولار", size=38, color=CREAM), buff=0.18),
            ).arrange(DOWN, buff=0.06),
            4.35,
        )
        tall_lab.next_to(tower, UP, buff=0.22)
        clamp_safe(tall_lab)

        def small(value, label, color, x_shift, lab_lift):
            h = tower_h * value / 1800
            col = container(width=2.05, height=h, color=color)
            col.next_to(baseline, UP, buff=0).shift(RIGHT * x_shift)
            clamp_safe(col)

            lab = fit(
                VGroup(
                    big(label, size=48, color=color),
                    rtl_row(bignum(str(value), size=108, color=color),
                            big("مليون$", size=46, color=CREAM), buff=0.20),
                ).arrange(DOWN, buff=0.10),
                3.75,
            )
            lab.next_to(col, UP, buff=lab_lift)
            clear_of(lab, tower, gap=0.45, side=LEFT)
            clamp_safe(lab)

            cx = col.get_center()[0]
            lx = min(max(cx, lab.get_left()[0] + 0.35), lab.get_right()[0] - 0.35)
            leader = Line(
                [lx, lab.get_bottom()[1] - 0.10, 0],
                [cx, base_y + h + 0.10, 0],
                color=color, stroke_width=6, stroke_opacity=0.95,
            )
            tip = Dot([cx, base_y + h + 0.10, 0], radius=0.09, color=color)
            return col, Group(lab, leader, tip)

        saving, saving_lab = small(
            150, "توفير منقول", TEAL, 0.75, lab_lift=1.15,
        )
        tax, tax_lab = small(
            84, "ضريبة افتراضية", SKY, -3.75, lab_lift=0.75,
        )

        tx = tower.get_center()[0]
        tower_leader = Line(
            [tx, tall_lab.get_bottom()[1] - 0.10, 0],
            [tx, tower.get_top()[1] + 0.08, 0],
            color=GOLD, stroke_width=6, stroke_opacity=0.95,
        )
        tall_lab = Group(tall_lab, tower_leader, Dot(tower.get_top() + UP * 0.08, radius=0.09, color=GOLD))

        cine(self, plate_mob,
             [(title, "grow", "s35.title"),
              (saving, "rise", "s35.saving"),
              (saving_lab, "grow", "s35.saving"),
              (tax, "rise", "s35.tax"),
              (tax_lab, "grow", "s35.tax"),
              (baseline, "create", "s35.baseline"),
              (tower, "rise", "s35.tower"),
              (tall_lab, "grow", "s35.tower_lab")])
        _play_cta_beat(
            self, "cta.midroll_subscribe", "اشتركوا من هسه للمقارنة",
            word_timestamps=None,
        )


# ------------------------------------------------------------------ S36


class S36WhyMinistry(Scene):
    """«ثاني مصدر بعد النفط» — 4K oilfield plate + duotone icons + ranking verdict."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s36_why_ministry_born.jpg", focus=(0.5, 0.42),
            darken=0.36, tint=0.30, sat=0.88, blur=2.2,
            scrims=(("top", 0.84, 0.44), ("bottom", 0.86, 0.46),
                    ("left", 0.72, 0.48)),
            glow=(0.76, 0.42, (240, 180, 41), 54),
            w=3840, h=2160,
        )
        title = fit(big("خلصنا الحساب", size=62, color=GOLD), 5.4)
        title.to_edge(UP, buff=SMPTE_TOP_BUFF + 0.04).shift(RIGHT * 0.30)
        clamp_safe(title)

        baseline = Line(LEFT * 5.20, RIGHT * 5.20, color=CREAM, stroke_width=7)
        baseline.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF + 0.22)
        clamp_safe(baseline)

        oil = VGroup(*[
            container(width=2.05, height=0.68, color=c)
            for c in (C.GOLD_DEEP, C.GOLD, C.GOLD, C.GOLD_LIGHT)
        ]).arrange(UP, buff=0)
        oil.next_to(baseline, UP, buff=0).align_to(baseline, RIGHT).shift(LEFT * 0.25)
        clamp_safe(oil)

        oil_ic = deep_icon("oil-well", GOLD, height=0.52)
        oil_lab = fit(rtl_row(oil_ic, big("النفط (الأول)", size=50, color=GOLD), buff=0.20), 3.4)
        oil_lab.next_to(oil, UP, buff=0.24)
        clamp_safe(oil_lab)

        digital = VGroup(*[
            container(width=1.95, height=0.38, color=c)
            for c in (C.TEAL_DEEP, C.TEAL)
        ]).arrange(UP, buff=0)
        digital.next_to(baseline, UP, buff=0).shift(RIGHT * 0.55)

        chip_ring = Circle(radius=0.52, fill_color=C.NAVY_DEEP, fill_opacity=0.95,
                           stroke_color=TEAL, stroke_width=3.2)
        chip_ic = deep_icon("microchip", TEAL, height=0.58).move_to(chip_ring.get_center())
        phone = VGroup(chip_ring, chip_ic).next_to(digital, UP, buff=0.24)

        useful = fit(big("عائد مفيد", size=48, color=TEAL), 2.85)
        useful.next_to(phone, UP, buff=0.22)
        clear_of(useful, oil_lab, gap=0.42, side=LEFT)
        clamp_safe(useful)

        warn_ic = deep_icon("triangle-exclamation", CORAL, height=0.56)
        verdict = fit(
            VGroup(
                rtl_row(warn_ic, big("مو الثانية", size=60, color=CORAL), buff=0.22),
                big("بعد النفط", size=62, color=CREAM),
            ).arrange(DOWN, buff=0.10),
            4.2,
        )
        verdict.to_edge(LEFT, buff=SMPTE_SIDE_BUFF).shift(UP * 0.55)
        clamp_safe(verdict)

        narrow = fit(big("بالتعريف الضيق", size=44, color=C.GOLD_LIGHT), 3.8)
        narrow.next_to(verdict, DOWN, buff=0.36)
        clamp_safe(narrow)

        line_x0 = verdict.get_right()[0] + 0.18
        line_x1 = oil.get_left()[0] - 0.18
        second_line = DashedLine([line_x0, 0.52, 0], [line_x1, 0.52, 0],
                                 color=CORAL, stroke_width=7, dash_length=0.22)
        gap = Arrow(
            [digital.get_right()[0] + 0.32, digital.get_top()[1] + 0.10, 0],
            [digital.get_right()[0] + 0.32, 0.42, 0],
            color=CORAL, stroke_width=9, buff=0,
            max_tip_length_to_length_ratio=0.30,
        )

        cine(self, plate_mob,
             [(title, "zoom", "s36.promise"),
              (baseline, "create", "s36.promise"),
              (digital, "rise", "s36.useful"),
              (phone, "grow", "s36.useful"),
              (useful, "up", "s36.useful"),
              (second_line, "create", "s36.second"),
              (gap, "create", "s36.second"),
              (verdict, "up", "s36.second"),
              (oil, "rise", "s36.second"),
              (oil_lab, "grow", "s36.second"),
              (narrow, "up", "s36.narrow")])
