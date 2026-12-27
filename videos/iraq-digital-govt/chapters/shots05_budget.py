"""Chapters 5-7 kit + S31-S36 — institutional budget and decree choreography."""
from manim import (DOWN, LEFT, ORIGIN, RIGHT, UP, Arrow, Circle, DashedLine,
                   Dot, Group, Line, Rectangle, Scene, VGroup)

from pipeline.arabic_text import pop_in, write_rtl
from pipeline.common import (CORAL, GOLD, SKY, TEAL, big, bignum, clamp_safe, clear_of,
                    deep_icon, fit, frame_3d_safe, load_icon,
                    pct_mark as pct_mark, pill, qmark as qmark,
                    radial_gauge_3d, rtl_row)
from components.shot_helpers import (CH05_PLATES, H as H, W as W, bar_rect,
                                     cine_cued as _cine_cued, container)
from pipeline.theme import C

CREAM = C.CREAM


def cine(scene, plate_mob, items):
    _cine_cued(scene, plate_mob, items)
    if getattr(scene, "animate_mode", False) and hasattr(scene, "register_fixed_hud"):
        scene.register_fixed_hud(plate_mob)


def _play_cta_beat(scene, cue_key, text, accent=GOLD, icon_name="bell-fill"):
    """Clean, budgeted visual handler for the 32.4% mid-roll subscribe prompt."""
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
            focus=(0.5, 0.45), darken=0.52, tint=0.22,
            scrims=(("bottom", 0.78, 0.42), ("top", 0.68, 0.36),
                    ("left", 0.6, 0.5), ("right", 0.6, 0.5)),
        )
        label = fit(big("سعر بيع المركزي للمصارف", size=58, color=CREAM), 9.0)
        year = rtl_row(big("لعام", size=44, color=TEAL),
                       bignum("2025", size=52, color=TEAL), buff=0.24)
        hero = bignum("1,310", size=235, color=GOLD)
        stamp = big("دنانير للدولار", size=60, color=CREAM)
        col = Group(label, year, hero, stamp).arrange(DOWN, buff=0.42)
        col.move_to(ORIGIN).shift(RIGHT * 0.3)

        cine(self, plate_mob,
             [(label, "grow", "s31.label"),
              (year, "up", "s31.hero"), (hero, "grow", "s31.hero"),
              (stamp, "grow", "s31.unit")])


# ------------------------------------------------------------------ S32


class S32OilShare(Scene):
    """True-3D extruded oil-share radial gauge (88% oil vs 12% non-oil) over 4K oilfield plate."""
    def construct(self):
        plate_mob = CH05_PLATES.plate(
            "oilfield.jpg", focus=(0.5, 0.42), darken=0.58,
            tint=0.14, scrims=(("bottom", 0.45, 0.30),),
        )
        gauge_3d = radial_gauge_3d(
            0.88,
            outer_radius=2.15,
            inner_radius=1.52,
            depth=0.42,
            color=GOLD,
            track_color=TEAL,
            center_label="88%",
            subtitle="النفط من الإيرادات 2025",
            label_size=64,
            subtitle_size=40,
            tilt_deg=(14, -14),
        )
        frame_3d_safe(gauge_3d)
        gauge_3d.to_edge(RIGHT, buff=1.85).shift(UP * 0.05)

        oil_ic = load_icon("fuel-pump-fill", pack="bootstrap", color=GOLD, height=0.58)
        oil_ic.next_to(gauge_3d, UP, buff=0.18)

        other = fit(
            rtl_row(
                load_icon("pie-chart-fill", pack="bootstrap", color=TEAL, height=0.50),
                big("غير النفط حوالي", size=48, color=TEAL),
                bignum("12", size=72, color=TEAL),
                bignum("%", size=64, color=TEAL),
                buff=0.20,
            ),
            4.35,
        )
        other.to_edge(LEFT, buff=0.55).shift(UP * 1.65)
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
        main = rtl_row(big("حوالي", size=58, color=CREAM),
                       bignum("15", size=186, color=TEAL), buff=0.34)
        unit = fit(big("تريليون دينار", size=98, color=CREAM), 6.2)
        top_row = Group(unit, main).arrange(RIGHT, buff=0.85)
        top_row.move_to(ORIGIN).shift(UP * 1.55)

        year = bignum("2025", size=44, color=GOLD)
        year.next_to(main, UP, buff=0.36)

        customs = fit(big("غير نفطية — منها الكمارك", size=66, color=GOLD), 8.2)
        customs.next_to(top_row, DOWN, buff=0.95)
        customs_glow = CH05_PLATES.glow_mob((240, 180, 41), width=9.5, alpha=92)
        customs_glow.move_to(customs.get_center())

        approx = fit(
            rtl_row(big("≈", size=56, color=GOLD),
                    bignum("11.5", size=94, color=GOLD),
                    big("مليار دولار", size=60, color=CREAM), buff=0.26),
            7.4,
        )
        approx.next_to(customs, DOWN, buff=0.72)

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
            darken=0.5, tint=0.26, sat=0.95, blur=2.5,
            scrims=(("top", 0.72, 0.44), ("bottom", 0.74, 0.44)),
            glow=(0.62, 0.4, (240, 180, 41), 40),
        )
        title = fit(big("يوم نفطي واحد", size=60, color=GOLD), 6.5)
        title.to_edge(UP, buff=0.36).shift(RIGHT * 0.4)

        track_w = 8.8
        day_lab = fit(
            rtl_row(big("حوالي", size=52, color=CREAM),
                    bignum("228", size=96, color=GOLD),
                    big("مليون دولار باليوم", size=48, color=CREAM), buff=0.3),
            8.4,
        )
        day_lab.next_to(title, DOWN, buff=0.35)

        day_track = bar_rect(track_w, 0.95, C.SURFACE_DEEP, opacity=0.9)
        day_track.set_stroke(CREAM, width=3, opacity=0.65)
        day_track.next_to(day_lab, DOWN, buff=0.24)
        day_fill = bar_rect(track_w, 0.95, GOLD, opacity=0.97)
        day_fill.move_to(day_track.get_center())

        tax_lab = fit(
            rtl_row(bignum("84", size=96, color=SKY),
                    big("مليون — أقل من نصف يوم نفطي", size=48, color=CREAM), buff=0.3),
            8.5,
        )
        tax_lab.next_to(day_track, DOWN, buff=0.45)

        tax_track = bar_rect(track_w, 0.95, C.SURFACE_DEEP, opacity=0.9)
        tax_track.set_stroke(CREAM, width=3, opacity=0.65)
        tax_track.next_to(tax_lab, DOWN, buff=0.24)
        tax_fill = bar_rect(track_w * 84 / 228, 0.95, SKY, opacity=0.98)
        tax_fill.set_stroke(CREAM, width=3, opacity=0.9)
        tax_fill.move_to(tax_track.get_center()).align_to(tax_track, RIGHT)

        mid_x = day_track.get_center()[0]
        half_line = VGroup(
            DashedLine([mid_x, day_track.get_top()[1] + 0.14, 0],
                       [mid_x, day_track.get_bottom()[1] - 0.18, 0],
                       color=CREAM, stroke_width=6, dash_length=0.16),
            DashedLine([mid_x, tax_track.get_top()[1] + 0.14, 0],
                       [mid_x, tax_track.get_bottom()[1] - 0.25, 0],
                       color=CREAM, stroke_width=6, dash_length=0.16),
        )
        half_lab = big("نصف يوم", size=46, color=CREAM)
        half_lab.next_to(half_line, DOWN, buff=0.22)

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
        label = big("الكمارك وحدها", size=64, color=GOLD)
        year = bignum("2025", size=56, color=CREAM)
        head = fit(rtl_row(label, year, buff=0.34), 7.5)
        head.to_edge(UP, buff=0.52).shift(RIGHT * 0.35)

        hero = bignum("2.4–2.6", size=210, color=GOLD)
        unit = big("تريليون دينار", size=92, color=CREAM)
        line = fit(rtl_row(hero, unit, buff=0.44, aligned_edge=DOWN), 11.6)
        line.move_to(ORIGIN).shift(UP * 0.55 + RIGHT * 0.25)
        hero_glow = CH05_PLATES.glow_mob((240, 180, 41), width=10.5, alpha=88)
        hero_glow.move_to(line.get_center())

        rail = Line(LEFT * 4.5, RIGHT * 4.5, color=GOLD, stroke_width=6, stroke_opacity=0.9)
        rail.next_to(line, DOWN, buff=0.45)

        tag_t = big("أرقام منقولة متباينة", size=42, color=GOLD)
        tag = pill(tag_t, GOLD, pad_x=0.52, pad_y=0.22,
                   fill=C.BG, opacity=0.90, stroke_width=2.5)
        tag.next_to(rail, DOWN, buff=0.42)

        approx = fit(
            rtl_row(big("أكثر من", size=54, color=CREAM),
                    bignum("1.8", size=88, color=GOLD),
                    big("مليار دولار", size=54, color=CREAM), buff=0.28),
            8.5,
        )
        approx.next_to(tag, DOWN, buff=0.52)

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
            darken=0.52, tint=0.32, sat=0.62, blur=3.5,
            scrims=(("top", 0.68, 0.42), ("bottom", 0.66, 0.40)),
            glow=(0.72, 0.35, (240, 180, 41), 38),
        )
        tower_h = 4.60
        baseline = Line(LEFT * 6.55, RIGHT * 6.55, color=CREAM, stroke_width=7)
        baseline.to_edge(DOWN, buff=0.95)
        base_y = baseline.get_center()[1]

        title = fit(big("كل واحد وحده", size=72, color=CREAM), 5.0)
        title.to_edge(UP, buff=0.48).shift(LEFT * 2.55)

        layer_colors = [C.GOLD_DEEP, C.GOLD_DEEP, C.GOLD, C.GOLD,
                        C.GOLD, C.GOLD, C.GOLD, C.GOLD_LIGHT]
        tower = VGroup(*[
            container(width=1.85, height=tower_h / 8, color=c)
            for c in layer_colors
        ]).arrange(UP, buff=0)
        tower.next_to(baseline, UP, buff=0).to_edge(RIGHT, buff=1.45)

        tall_lab = fit(
            VGroup(
                big("كمارك 2025", size=44, color=GOLD),
                rtl_row(big("أكثر من", size=42, color=CREAM),
                        bignum("1,800", size=96, color=GOLD),
                        big("مليون دولار", size=42, color=CREAM), buff=0.24),
            ).arrange(DOWN, buff=0.08),
            4.85,
        )
        tall_lab.next_to(tower, UP, buff=0.42)
        clamp_safe(tall_lab)

        def small(value, label, sub, color, x_shift, lab_lift):
            h = tower_h * value / 1800
            col = container(width=2.15, height=h, color=color)
            col.next_to(baseline, UP, buff=0).shift(RIGHT * x_shift)
            frame = Rectangle(
                width=2.27, height=h + 0.14, fill_opacity=0,
                stroke_color=CREAM, stroke_width=5, stroke_opacity=0.95,
            ).move_to(col.get_center())
            col_grp = Group(col, frame)

            lab = fit(
                VGroup(
                    big(label, size=54, color=color),
                    rtl_row(bignum(str(value), size=122, color=color),
                            big("مليون دولار", size=48, color=CREAM), buff=0.24),
                    big(sub, size=42, color=CREAM),
                ).arrange(DOWN, buff=0.10),
                3.95,
            )
            lab.next_to(col, UP, buff=lab_lift)
            clear_of(lab, tower, gap=0.55, side=LEFT)
            clamp_safe(lab)

            cx = col.get_center()[0]
            lx = min(max(cx, lab.get_left()[0] + 0.35), lab.get_right()[0] - 0.35)
            leader = Line(
                [lx, lab.get_bottom()[1] - 0.12, 0],
                [cx, base_y + h + 0.10, 0],
                color=color, stroke_width=6, stroke_opacity=0.95,
            )
            tip = Dot([cx, base_y + h + 0.10, 0], radius=0.09, color=color)
            return col_grp, Group(lab, leader, tip)

        saving, saving_lab = small(
            150, "توفير منقول", "بلا مدة ولا منهجية منشورة", TEAL, 1.08, lab_lift=1.25,
        )
        tax, tax_lab = small(
            84, "ضريبة سيناريو افتراضي", "مو توقع تحصيل", SKY, -4.35, lab_lift=0.85,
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
        _play_cta_beat(self, "cta.midroll_subscribe", "اشتركوا من هسه للمقارنة")


# ------------------------------------------------------------------ S36


class S36WhyMinistry(Scene):
    """«ثاني مصدر بعد النفط» — 4K oilfield plate + duotone icons + ranking verdict."""
    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s36_why_ministry_born.jpg", focus=(0.5, 0.42),
            darken=0.58, tint=0.26, sat=0.92, blur=1.8,
            scrims=(("top", 0.72, 0.38), ("bottom", 0.76, 0.40),
                    ("left", 0.62, 0.44)),
            glow=(0.76, 0.42, (240, 180, 41), 54),
            w=3840, h=2160,
        )
        title = fit(big("خلصنا الحساب", size=72, color=GOLD), 5.8)
        title.to_edge(UP, buff=0.42).shift(RIGHT * 0.35)

        baseline = Line(LEFT * 6.35, RIGHT * 6.35, color=CREAM, stroke_width=7)
        baseline.to_edge(DOWN, buff=1.15)

        oil = VGroup(*[
            container(width=2.35, height=1.00, color=c)
            for c in (C.GOLD_DEEP, C.GOLD, C.GOLD, C.GOLD_LIGHT)
        ]).arrange(UP, buff=0)
        oil.next_to(baseline, UP, buff=0).to_edge(RIGHT, buff=1.25)

        oil_ic = deep_icon("oil-well", GOLD, height=0.52)
        oil_txt = rtl_row(big("النفط", size=54, color=GOLD),
                          big("(الأول)", size=44, color=CREAM), buff=0.20)
        oil_inner = fit(rtl_row(oil_ic, oil_txt, buff=0.22), 3.15)
        oil_lab = pill(oil_inner, GOLD, pad_x=0.44, pad_y=0.24,
                       fill=C.SURFACE_DEEP, opacity=0.93, stroke_width=3.0)
        oil_lab.next_to(oil, UP, buff=0.22)
        clamp_safe(oil_lab)

        digital = VGroup(*[
            container(width=2.05, height=0.40, color=c)
            for c in (C.TEAL_DEEP, C.TEAL)
        ]).arrange(UP, buff=0)
        digital.next_to(baseline, UP, buff=0).shift(RIGHT * 0.75)

        chip_ring = Circle(radius=0.56, fill_color=C.NAVY_DEEP, fill_opacity=0.95,
                           stroke_color=TEAL, stroke_width=3.2)
        chip_ic = deep_icon("microchip", TEAL, height=0.62).move_to(chip_ring.get_center())
        phone = VGroup(chip_ring, chip_ic).next_to(digital, UP, buff=0.28)

        useful_txt = fit(
            VGroup(big("العائد", size=50, color=TEAL),
                   big("ممكن ومفيد", size=50, color=CREAM)).arrange(DOWN, buff=0.08),
            2.70,
        )
        useful = pill(useful_txt, TEAL, pad_x=0.46, pad_y=0.24,
                      fill=C.SURFACE_DEEP, opacity=0.92, stroke_width=2.5)
        useful.next_to(phone, UP, buff=1.05)
        clear_of(useful, oil_lab, gap=0.45, side=LEFT)

        warn_ic = deep_icon("triangle-exclamation", CORAL, height=0.56)
        verdict_inner = fit(
            VGroup(
                rtl_row(warn_ic, big("بس مو الثانية", size=62, color=CORAL), buff=0.24),
                big("بعد النفط", size=66, color=CREAM),
            ).arrange(DOWN, buff=0.14),
            4.05,
        )
        verdict = pill(verdict_inner, CORAL, pad_x=0.56, pad_y=0.34,
                       fill=C.CRIMSON_DARK, opacity=0.94, stroke_width=3.5)
        verdict.to_edge(LEFT, buff=0.65).shift(UP * 0.65)
        clamp_safe(verdict)

        narrow_txt = fit(big("بالتعريف الضيق", size=48, color=CREAM), 3.80)
        narrow = pill(narrow_txt, GOLD, pad_x=0.54, pad_y=0.26,
                      fill=C.SURFACE_DEEP, opacity=0.92, stroke_width=2.6)
        narrow.next_to(verdict, DOWN, buff=0.55)
        clamp_safe(narrow)

        line_x0 = verdict.get_right()[0] + 0.18
        line_x1 = oil.get_left()[0] - 0.18
        second_line = DashedLine([line_x0, 0.42, 0], [line_x1, 0.42, 0],
                                 color=CORAL, stroke_width=7, dash_length=0.22)
        gap = Arrow(
            [digital.get_right()[0] + 0.32, digital.get_top()[1] + 0.10, 0],
            [digital.get_right()[0] + 0.32, 0.32, 0],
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
