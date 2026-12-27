"""Chapter 4 (S21-S30) — word-cued money, tax, and market reality shots (2D HUD via register_fixed_hud)."""
import math

from manim import (DOWN, LEFT, ORIGIN, RIGHT, UP, Arrow, Circle,
                   DashedVMobject, Dot, Group, Line, Polygon, Rectangle, ThreeDScene,
                   VGroup)

from chapters._helpers import (CAPTION_SAFE_BOTTOM_BUFF, CH02_PLATES,
                               fit_width as _fit_w, pct_value as pct_num,
                               play_pill_rehook as _play_rehook_beat,
                               show_cued as show)
from pipeline.common import (CORAL, GOLD, SKY, TEAL, bar_chart_3d, clamp_safe,
                    frame_3d_safe, headline,
                    radial_gauge_3d, rtl_row)
from components.shot_helpers import (SMPTE_SIDE_BUFF,
                                     SMPTE_TOP_BUFF, bar_rect as bar,
                                     clamp_container, path_mob,
                                     question_row, shot_big as big,
                                     shot_bignum as bignum,
                                     shot_counter as counter, support_icon)
from components.tokens import C, ensure_contrast

CREAM = C.CREAM
MUTED = C.TEXT_MUTED


def money(value, unit, color, size=76):
    return rtl_row(bignum(value, size=size, color=color),
                   big(unit, size=size - 18, color=color), buff=0.3)


def big_hamza(text, size, color):
    """Hamza nesting for إ/أ/ؤ/ئ/آ is handled at the root inside arabic_text.ar()."""
    return big(text, size=size, color=color)


# ------------------------------------------------------------------ S21


class S21TradeJump(ThreeDScene):
    """3D extruded comparison bars: $4B -> $5.5B -> $5.6B estimates with unit-error verdict."""
    def construct(self):
        columns = [
            ("4", 4.0, MUTED, False,
             big("تشرين الأول", size=38, color=CREAM),
             rtl_row(bignum("2026", size=38, color=CREAM),
                     big("بلا سنة", size=38, color=MUTED), buff=0.14)),
            ("5.5", 5.5, CREAM, False,
             rtl_row(bignum("4", size=38, color=CREAM),
                     big("تشرين الثاني", size=38, color=CREAM), buff=0.12),
             bignum("2025", size=38, color=CREAM)),
            ("5.6", 5.6, GOLD, True,
             rtl_row(bignum("23", size=38, color=GOLD),
                     big("تشرين الثاني", size=38, color=GOLD), buff=0.12),
             big("بلا سنة", size=38, color=GOLD)),
        ]
        unit = _fit_w(
            rtl_row(big("التجارة الإلكترونية", size=48, color=CREAM),
                    big("مليار دولار", size=42, color=GOLD), buff=0.24),
            10.0,
        )
        unit.to_edge(UP, buff=SMPTE_TOP_BUFF + 0.04).shift(RIGHT * 0.30)
        clamp_container(unit, max_width=10.2)

        chart_3d = bar_chart_3d(
            [4.0, 5.5, 5.6],
            colors=[C.INDIGO_SOFT, C.MUTED, GOLD],
            max_value=5.6,
            bar_width=1.08,
            bar_depth=0.56,
            max_height=1.06,
            spacing=3.30,
            rtl=True,
            base_color=C.SURFACE,
            tilt_deg=(10, -8),
        )
        frame_3d_safe(chart_3d)
        chart_3d.next_to(unit, DOWN, buff=0.44)
        clamp_container(chart_3d, max_width=11.4)

        baseline = bar(11.2, 0.07, CREAM, opacity=0.8)
        baseline.next_to(chart_3d.base, DOWN, buff=-0.04)
        clamp_safe(baseline)

        steps = []
        for idx, (label, value, color, hero, date, qual) in enumerate(columns):
            col = chart_3d.bars[idx]
            val = counter(value, size=68, color=color,
                          decimals=0 if value == int(value) else 1)
            val.next_to(col, UP, buff=0.12)
            _fit_w(date, 3.10).next_to(baseline, DOWN, buff=0.12)
            date.set_x(col.get_center()[0])
            if label == "5.6":
                date.shift(LEFT * 0.28)
            elif label == "4":
                date.shift(RIGHT * 0.16)
            _fit_w(qual, 3.10).next_to(date, DOWN, buff=0.06)
            qual.set_x(date.get_center()[0])
            clamp_safe(val)
            clamp_safe(date)
            clamp_safe(qual)

            extra = []
            if label == "4":
                val.shift(LEFT * 0.72)
                approx = big("حوالي", size=38, color=color)
                approx.next_to(val, RIGHT, buff=0.14).align_to(val, DOWN)
                pair = Group(val, approx)
                clamp_container(pair, max_width=3.2)
                extra.append(approx)
            if hero:
                halo = CH02_PLATES.glow_mob((240, 180, 41), width=4.8, alpha=115)
                halo.scale_to_fit_height(col.height + 1.5).move_to(col.get_center())
                extra.append(halo)
            steps += [(label, col, "growy"),
                      (label + "v", Group(val, date, qual, *extra), "count")]

        verdict = _fit_w(
            rtl_row(big("بالدينار", size=42, color=CORAL),
                    big("— خطأ وحدة", size=42, color=CORAL), buff=0.18),
            10.0,
        )
        verdict.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF + 0.14)
        clamp_container(verdict, max_width=10.2)

        plate_mob = CH02_PLATES.ext_plate(
            "ch05_07/terminal_cranes.jpg", darken=0.34, tint=0.46,
            blur=7, focus=(0.5, 0.42), sat=0.9,
            scrims=(("top", 0.7, 0.4), ("bottom", 0.9, 0.5)),
        )
        steps += [("مليارات", Group(chart_3d.base, baseline, unit), "rise"),
                  ("اختلفت", verdict, "rise")]
        show(self, "S21", plate_mob, None, steps)


# ------------------------------------------------------------------ S21b


class S21bDinarConversion(ThreeDScene):
    """RTL unit conversion: 5.6B IQD / 1,310 = ~$4.3M with 3D central-bank rate plaque."""
    def construct(self):
        title = _fit_w(big("خطأ وحدة مرجّح", size=66, color=CORAL), 7.0)
        title.to_edge(UP, buff=SMPTE_TOP_BUFF + 0.06).shift(RIGHT * 0.30)
        clamp_safe(title)

        dinar = VGroup(
            bignum("5.6", size=96, color=CORAL),
            big("مليار دينار", size=44, color=CORAL),
        ).arrange(DOWN, buff=0.14)
        rate = rtl_row(bignum("÷", size=60, color=CREAM),
                       bignum("1,310", size=68, color=GOLD), buff=0.14)
        arrow = Arrow(
            RIGHT * 0.42, LEFT * 0.46, color=GOLD, stroke_width=8, buff=0,
            max_tip_length_to_length_ratio=0.38,
        )
        result = VGroup(
            rtl_row(big("حوالي", size=40, color=GOLD),
                    bignum("4.3", size=104, color=GOLD), buff=0.18),
            big("مليون دولار", size=44, color=GOLD),
        ).arrange(DOWN, buff=0.14)
        equation = rtl_row(dinar, rate, arrow, result, buff=0.28)
        equation.next_to(title, DOWN, buff=0.40)
        clamp_container(equation, max_width=10.4)
        halo = CH02_PLATES.glow_mob((240, 180, 41), width=4.8, alpha=85)
        halo.move_to(result.get_center())

        foot = rtl_row(
            support_icon("currency-exchange", TEAL, 0.56),
            big("سعر المركزي", size=44, color=TEAL),
            bignum("1,310", size=48, color=GOLD),
            buff=0.22,
        )
        foot.next_to(equation, DOWN, buff=0.52)
        clamp_safe(foot)

        plate_mob = CH02_PLATES.ext_plate(
            "s21b_dinar_exchange_rate.jpg", darken=0.42, tint=0.38,
            blur=4, sat=1.02, focus=(0.45, 0.45),
            scrims=(("bottom", 0.9, 0.5), ("top", 0.82, 0.44)),
        )
        show(self, "S21b", plate_mob, None,
             [("الأرجح", title, "rise"),
              ("بالدينار", dinar, "pop"),
              ("ألف", rate, "rise"),
              ("يساوي", arrow, "draw"),
              ("أربعة", Group(halo, result, foot), "pop")])


# ------------------------------------------------------------------ S23


class S23AppTaxLaw(ThreeDScene):
    """Box-free typographic contrast: app taxes & fees vs constitutional no-tax-without-law."""
    def construct(self):
        bell = support_icon("bell-fill", CORAL, 0.85)
        tax_lab = _fit_w(big("ضرائب التطبيقات", size=62, color=CREAM), 4.6)
        fee_lab = _fit_w(big("رسوم عالمية", size=54, color=GOLD), 4.2)
        right_col = Group(bell, tax_lab, fee_lab).arrange(DOWN, buff=0.34, aligned_edge=RIGHT)

        bank_ic = support_icon("bank2", CORAL, 0.95)
        law_lab = _fit_w(big("لا فرض بلا قانون", size=68, color=CORAL), 5.0)
        law_rule = bar(4.2, 0.09, CORAL)
        stamp = Group(bank_ic, law_lab, law_rule).arrange(DOWN, buff=0.30)

        pair = Group(stamp, right_col).arrange(RIGHT, buff=1.15).move_to(ORIGIN)
        clamp_container(pair, max_width=10.4)
        halo = CH02_PLATES.glow_mob((251, 113, 133), width=6.2, alpha=75)
        halo.move_to(stamp.get_center())

        plate_mob = CH02_PLATES.ext_plate(
            "ch08_10/phone_blank.jpg", darken=0.48, tint=0.34, sat=1.12,
            crop=(0.02, 0.16, 0.894, 0.814),
            scrims=(("bottom", 0.90, 0.52), ("top", 0.78, 0.44),
                    ("right", 0.80, 0.52), ("left", 0.80, 0.52)),
        )
        show(self, "S23", plate_mob, None,
             [("فرض", Group(halo, bell), "fade"),
              ("ضرائب", tax_lab, "rise"), ("رسوم", fee_lab, "rise"),
              ("بقانون", stamp, "stamp")])


# ------------------------------------------------------------------ S24


class S24SocialAds(ThreeDScene):
    """Empty desk & laptop hero: ad-spend outflow medallions streaming off-frame left."""
    def construct(self):
        ads = _fit_w(big_hamza("إعلانات", size=120, color=C.GOLD_LIGHT), 3.25)
        social = _fit_w(big("سوشال ميديا", size=58, color=CREAM), 3.0)
        rule = bar(2.8, 0.1, CORAL)
        right_col = Group(ads, social, rule).arrange(DOWN, buff=0.28)
        right_col.to_edge(RIGHT, buff=SMPTE_SIDE_BUFF).shift(UP * 0.65)
        clamp_safe(right_col)
        halo = CH02_PLATES.glow_mob((255, 190, 110), width=6.6, alpha=72)
        halo.move_to(right_col.get_center())

        empty = _fit_w(big("بلا مكاتب محلية", size=62, color=CORAL), 5.0)
        empty.to_edge(LEFT, buff=SMPTE_SIDE_BUFF).to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF + 0.22)
        clamp_safe(empty)

        stream = Arrow(
            right_col.get_left() + LEFT * 0.25 + DOWN * 0.35,
            empty.get_top() + RIGHT * 0.55 + UP * 0.35,
            color=CORAL, stroke_width=8, buff=0,
            max_tip_length_to_length_ratio=0.10,
        )
        stream_glow = Line(
            stream.get_start(), stream.get_end(),
            color=CORAL, stroke_width=24, stroke_opacity=0.22,
        )

        medallions = Group()
        for prop, r, icon_name, color in (
                (0.14, 0.52, "megaphone", GOLD),
                (0.46, 0.46, "play-circle-fill", CORAL),
                (0.76, 0.42, "chat-dots-fill", SKY)):
            med = Circle(radius=r, fill_color=C.SURFACE_DEEP,
                         fill_opacity=0.92, stroke_color=color, stroke_width=5)
            med.move_to(stream.point_from_proportion(prop)).shift(UP * 0.85)
            clamp_safe(med)
            glyph = support_icon(icon_name, color, r * 1.15).move_to(med.get_center())
            medallions.add(Group(med, glyph))

        out_lab = _fit_w(big("أموالها لبرّا", size=46, color=C.GOLD_LIGHT), 3.6)
        out_lab.next_to(right_col, DOWN, buff=0.55).align_to(right_col, RIGHT)
        clamp_safe(out_lab)
        outflow = Group(stream_glow, stream, medallions, out_lab)

        plate_mob = CH02_PLATES.ext_plate(
            "extra-sources/s24-empty-desk-commons-luca-bravo.jpg",
            darken=0.42, tint=0.20, focus=(0.42, 0.52), sat=1.10,
            scrims=(("right", 0.88, 0.52), ("bottom", 0.92, 0.62),
                    ("top", 0.65, 0.36), ("left", 0.88, 0.60)),
        )
        show(self, "S24", plate_mob, None,
             [("إعلانات", Group(halo, ads), "rise"),
              ("ميديا", Group(social, rule), "rise"),
              ("بلا", empty, "rise"), ("مكاتب", empty, "pulse"),
              ("لبرّا", outflow, "pop")])
        _play_rehook_beat(
            self, "rehook.ch04_math_twist", "المفاجأة اللي تغيّر الحساب",
            word_timestamps=None,
        )


# ------------------------------------------------------------------ S25


class S25WhoPays(ThreeDScene):
    """Photographic dominoes falling right-to-left over Baghdad street."""
    def construct(self):
        def domino(rel, label, color, tilt, foc=(0.5, 0.45)):
            photo = CH02_PLATES.photo_obj(rel, width=2.45, ratio=1.15, rim=color,
                                          focus=foc, tilt=tilt, darken=1.0)
            lab = (big_hamza(label, 48, CREAM) if label.startswith("إ")
                   else big(label, size=48, color=CREAM))
            lab.next_to(photo, DOWN, buff=0.18).rotate(tilt * math.pi / 180)
            g = Group(photo, lab)
            g._from_rot = -tilt * math.pi / 180
            return g

        q = _fit_w(big("منو يدفع؟", size=84, color=CREAM), 5.6)
        q.to_edge(UP, buff=SMPTE_TOP_BUFF + 0.04).to_edge(RIGHT, buff=SMPTE_SIDE_BUFF)
        clamp_safe(q)

        arrow = VGroup(*[
            Dot(ORIGIN, radius=0.085, color=GOLD) for _ in range(5)
        ]).arrange(LEFT, buff=0.95).next_to(q, DOWN, buff=0.22).set_x(0.0)
        clamp_safe(arrow)

        d1 = domino("delivery_boxes.jpg", "توصيل", CORAL, -7, (0.62, 0.55))
        d2 = domino("ch11_14/mutanabbi_market.jpg", "محل", GOLD, -5, (0.5, 0.42))
        d3 = domino("ch11_14/mutanabbi.jpg", "مواطن", TEAL, -3, (0.5, 0.45))
        row = Group(d3, d2, d1).arrange(RIGHT, buff=0.65)
        d2.shift(DOWN * 0.10)
        d3.shift(DOWN * 0.20)
        row.next_to(arrow, DOWN, buff=0.22).set_x(0.0)
        clamp_container(row, max_width=10.4)

        plate_mob = CH02_PLATES.ext_plate(
            "ch05_07/baghdad_path.jpg", darken=0.42, tint=0.4,
            blur=4, sat=0.95, focus=(0.55, 0.5),
            scrims=(("top", 0.78, 0.42), ("bottom", 0.9, 0.5)),
        )
        show(self, "S25", plate_mob, None,
             [("انفرض", Group(q, arrow), "rise"), ("طلب", d1, "from"),
              ("تنتقل", d2, "from"), ("المواطن", d3, "from")])


# ------------------------------------------------------------------ S26


def _cash_bundle_obj(width_units=4.85):
    """Framed Iraqi dinar bundle foreground photo via unified plate engine."""
    return CH02_PLATES.photo_obj(
        "iraqi_dinar_bundles_crop.jpg", width=width_units, ratio=0.48,
        rim=GOLD, focus=(0.45, 0.34), darken=0.92,
    )


class S26MarketReality(ThreeDScene):
    """Dinar bundles at a real Kirkuk market (left) paired with 3D smartphone (right)."""
    def construct(self):
        phone_hw = CH02_PLATES.phone_obj(
            width=3.05,
            top=(20, 32, 68),
            bottom=(14, 6, 40),
            rim=(45, 212, 191),
            dots=False,
            tilt=3,
            screen_title=None,
            screen_subtitle=None,
        )
        cash_img = _cash_bundle_obj(width_units=4.45)
        seller = _fit_w(big("بائع سوشال ميديا", size=54, color=ensure_contrast(CREAM, C.BG)), 4.6)
        lab = _fit_w(big("كاش عند الباب", size=60, color=ensure_contrast(GOLD, C.BG)), 4.2)
        cash_col = Group(seller, cash_img, lab).arrange(DOWN, buff=0.30)

        layout = Group(cash_col, phone_hw).arrange(RIGHT, buff=1.15).move_to(ORIGIN).shift(UP * 0.22)
        clamp_container(layout)
        # Re-anchor relational next_to after group placement
        seller.next_to(cash_img, UP, buff=0.32)
        lab.next_to(cash_img, DOWN, buff=0.28)
        clamp_safe(seller)
        clamp_safe(lab)

        phone_halo = CH02_PLATES.glow_mob((45, 212, 191), width=5.2, alpha=95)
        phone_halo.move_to(phone_hw.get_center())
        phone = Group(phone_halo, phone_hw)

        paid_fg = ensure_contrast(C.DANGER_LIGHT, C.BG)
        paid = _fit_w(
            VGroup(big("الجباية", size=60, color=paid_fg),
                   big("شلون؟", size=60, color=paid_fg)).arrange(DOWN, buff=0.18),
            1.75,
        )
        paid.move_to(phone_hw.get_center()).rotate(0.052)

        cash_halo = CH02_PLATES.glow_mob((240, 180, 41), width=5.8, alpha=90)
        cash_halo.move_to(cash_img.get_center())
        cash = Group(cash_halo, cash_img)
        cash._from_shift = RIGHT * 1.6

        lab_glow = CH02_PLATES.glow_mob((240, 180, 41), width=5.2, alpha=84)
        lab_glow.move_to(lab.get_center())
        lab_grp = Group(lab_glow, lab)

        plate_mob = CH02_PLATES.ext_plate(
            "kirkuk_bazaar2.jpg", darken=0.40, tint=0.36,
            focus=(0.42, 0.6), sat=0.58, blur=6,
            crop=(0.0, 0.34, 1.0, 1.0),
            scrims=(("bottom", 0.78, 0.48), ("top", 0.78, 0.44),
                    ("right", 0.55, 0.42), ("left", 0.45, 0.40)),
        )
        show(self, "S26", plate_mob, None,
             [("بائع", Group(seller, phone), "pop"),
              ("ياخذ", paid, "rise"),
              ("دفع", cash, "from"), ("الاستلام", lab_grp, "rise")])


# ------------------------------------------------------------------ S29


def _funnel_segment(x_right, x_left, h_right, h_left, opacity=0.92, cy=-0.35, show_mark=True):
    """Native Manim gold dollar-funnel trapezoid segment (zero raw PIL)."""
    pts = [
        [x_left, cy - h_left / 2, 0],
        [x_right, cy - h_right / 2, 0],
        [x_right, cy + h_right / 2, 0],
        [x_left, cy + h_left / 2, 0],
    ]
    body = Polygon(
        *pts, fill_color=GOLD, fill_opacity=opacity,
        stroke_color=C.GOLD_LIGHT, stroke_width=3.5,
    )
    sheen = Line(pts[3], pts[2], color=CREAM, stroke_width=3, stroke_opacity=0.65)
    if not show_mark:
        return VGroup(body, sheen)
    mark = bignum(
        "$",
        size=int(max(38, min(h_right, h_left) * 34)),
        color=ensure_contrast(C.INK, GOLD),
    )
    mark.set_opacity(0.65).move_to(body.get_center())
    return VGroup(body, sheen, mark)


class S29TheMath(ThreeDScene):
    """RTL gold dollar funnel: $5.6B through 10% margin and 15% tax gates to $84M / $168M."""
    def construct(self):
        seg1 = _funnel_segment(5.3, 1.6, 2.25, 1.40, opacity=0.92, cy=-0.32, show_mark=False)
        seg2 = _funnel_segment(1.6, -1.9, 1.40, 0.74, opacity=0.86, cy=-0.32)
        seg3 = _funnel_segment(-1.9, -5.1, 0.74, 0.34, opacity=0.80, cy=-0.32)

        on_gold = ensure_contrast(C.INK, GOLD)
        start_node = VGroup(
            bignum("5.6", size=66, color=on_gold),
            big("مليار دولار", size=40, color=on_gold),
        ).arrange(DOWN, buff=0.06)

        def gate(seg_left_edge, height, color, label, pct, sub=None,
                 label_size=40, pct_size=48, sub_size=38, tag_shift=0.0, tag_buff=0.48):
            bar_m = bar(0.22, height, color, opacity=0.96)
            bar_m.move_to(seg_left_edge)
            lab = rtl_row(big(label, size=label_size, color=color),
                          pct_num(pct, size=pct_size, color=color), buff=0.16)
            if sub is not None:
                lab = VGroup(lab, big(sub, size=sub_size, color=CREAM)).arrange(DOWN, buff=0.06)
            lab.next_to(bar_m, UP, buff=tag_buff).shift(RIGHT * tag_shift)
            clamp_safe(lab)
            return Group(bar_m, lab)

        gate1 = gate(seg1.get_left(), 1.72, TEAL, "هامش", "10",
                     label_size=40, pct_size=44, tag_shift=1.95, tag_buff=0.82)
        start_node.next_to(gate1[0], RIGHT, buff=0.22).set_y(seg1.get_center()[1])
        clamp_safe(start_node)
        gate2 = gate(seg2.get_left(), 1.08, CORAL, "ضريبة", "15",
                     label_size=40, pct_size=44,
                     tag_shift=0.95, tag_buff=1.18)

        result = VGroup(
            rtl_row(
                bignum("=", size=52, color=CREAM),
                counter(84, size=76, color=GOLD, decimals=0),
                buff=0.12,
            ),
            big("مليون دولار", size=40, color=GOLD),
        ).arrange(DOWN, buff=0.04)
        # Keep top labels strictly non-overlapping left-to-right above the funnel
        result.next_to(seg3, UP, buff=0.45).align_to(seg3, LEFT)
        gate2[1].next_to(result, RIGHT, buff=0.45).align_to(result, DOWN)
        gate1[1].next_to(gate2[1], RIGHT, buff=0.45).align_to(gate2[1], DOWN)
        top_plaques = Group(result, gate2[1], gate1[1])
        top_plaques.set_x(0.0).next_to(Group(seg1, seg2, seg3), UP, buff=0.38)
        clamp_container(top_plaques, max_width=10.4)
        clamp_safe(top_plaques)
        halo = CH02_PLATES.glow_mob((240, 180, 41), width=4.4, alpha=110)
        halo.move_to(result.get_center())

        scenario = big("سيناريو افتراضي", size=42, color=CREAM)

        alt_arrow = Arrow(
            RIGHT * 0.22, LEFT * 0.26, color=TEAL, stroke_width=6, buff=0,
            max_tip_length_to_length_ratio=0.38,
        )
        alt_card = rtl_row(
            big("هامش", size=42, color=TEAL),
            pct_num("20", size=44, color=TEAL),
            alt_arrow,
            bignum("168", size=46, color=GOLD),
            big("مليون", size=42, color=CREAM),
            buff=0.14,
        )
        bottom_row = Group(alt_card, scenario).arrange(RIGHT, buff=0.65)
        clamp_container(bottom_row, max_width=10.4)
        bottom_row.set_x(0).to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF + 0.22)
        clamp_safe(bottom_row)

        plate_mob = CH02_PLATES.ext_plate(
            "kirkuk_bazaar.jpg", darken=0.32, tint=0.48,
            focus=(0.5, 0.5), blur=4, sat=0.88,
            crop=(0.0, 0.0, 1.0, 1.0),
            scrims=(("bottom", 0.94, 0.58), ("top", 0.92, 0.54)),
        )
        show(self, "S29", plate_mob, None,
             [("خمسة", Group(seg1, start_node), "pop"),
              ("هامش", Group(gate1, seg2), "rise"),
              ("ضريبة", Group(gate2, seg3), "rise"),
              ("الناتج", halo, "pop"),
              ("مليون", result, "pop"),
              ("مليون", scenario, "pop"),
              ("عشرين", alt_card, "pop")])


# ------------------------------------------------------------------ S29b


class S29bImpossible840(ThreeDScene):
    """Impossible-ceiling scenario: $840M vs $1B track paired with 3D radial gauge."""
    def construct(self):
        title = _fit_w(big("فرض المستحيل", size=68, color=CORAL), 6.0)
        sub = _fit_w(big("كل المبيعات ربح صافي", size=40, color=CREAM), 7.8)
        hdr = Group(title, sub).arrange(DOWN, buff=0.12).to_edge(UP, buff=SMPTE_TOP_BUFF + 0.04)
        clamp_safe(hdr)

        hero = _fit_w(
            rtl_row(counter(840, size=176, color=GOLD, decimals=0),
                    big("مليون دولار", size=54, color=GOLD), buff=0.26),
            6.0,
        )
        gauge = radial_gauge_3d(
            0.84,
            outer_radius=0.82,
            inner_radius=0.56,
            depth=0.22,
            color=GOLD,
            track_color=C.SURFACE_DEEP,
            center_label="84%",
            subtitle="من مليار",
            label_size=38,
            subtitle_size=38,
            tilt_deg=(14, -10),
        )
        frame_3d_safe(gauge)
        mid_row = Group(hero, gauge).arrange(RIGHT, buff=0.85).next_to(hdr, DOWN, buff=0.18)
        clamp_container(mid_row, max_width=10.2)
        halo = CH02_PLATES.glow_mob((251, 113, 133), width=6.8, alpha=95)
        halo.move_to(hero.get_center())

        track_w = 7.2
        track = bar(track_w, 0.58, C.SURFACE_DEEP, opacity=0.94)
        track.set_stroke(CREAM, width=3, opacity=0.7)
        track.next_to(mid_row, DOWN, buff=0.24).shift(RIGHT * 0.95)
        clamp_safe(track)

        fill_w = track_w * 0.84
        fill = bar(fill_w, 0.58, GOLD, opacity=0.98)
        fill.move_to(track.get_center()).align_to(track, RIGHT)

        gap_w = track_w - fill_w
        gap_fill = bar(gap_w, 0.58, CORAL, opacity=0.08)
        gap_fill.move_to(track.get_center()).align_to(track, LEFT)
        gap_box = DashedVMobject(
            Rectangle(width=gap_w, height=0.58, fill_opacity=0,
                      stroke_color=CORAL, stroke_width=5),
            num_dashes=24,
        ).move_to(gap_fill.get_center())
        gap = Group(gap_fill, gap_box)

        boundary = Line(UP * 0.48, DOWN * 0.48, color=CREAM, stroke_width=8)
        boundary.move_to(track.get_left())
        billion_lab = _fit_w(
            rtl_row(bignum("1", size=44, color=CREAM),
                    big("مليار", size=40, color=CREAM), buff=0.14),
            1.85,
        )
        billion_lab.next_to(boundary, LEFT, buff=0.18)
        clamp_safe(billion_lab)

        gap_lab = rtl_row(big("أقل بـ", size=42, color=CORAL),
                          bignum("160", size=50, color=CORAL),
                          big("مليون", size=42, color=CORAL), buff=0.18)
        gap_lab.next_to(track, DOWN, buff=0.26).align_to(gap_fill, LEFT).shift(RIGHT * 0.25)
        clamp_safe(gap_lab)
        leader = Line(gap_fill.get_bottom() + DOWN * 0.04,
                      [gap_fill.get_center()[0], gap_lab.get_top()[1] + 0.04, 0],
                      color=CORAL, stroke_width=4, stroke_opacity=0.6)

        plate_mob = CH02_PLATES.ext_plate(
            "s29b_ecommerce_tax_ceiling.jpg", darken=0.42, tint=0.36,
            focus=(0.42, 0.55), blur=7, sat=1.0,
            scrims=(("bottom", 0.88, 0.48), ("top", 0.8, 0.42)),
        )
        show(self, "S29b", plate_mob, None,
             [("المستحيل", Group(hdr, halo), "rise"),
              ("ثمانمية", Group(hero, gauge, track, fill), "count"),
              ("أقل", Group(gap, leader, gap_lab, boundary, billion_lab), "pop")])


# ------------------------------------------------------------------ S22


class S22OutsideTax(ThreeDScene):
    """Global night earth: outbound arcs from Iraq showing operations outside tax net."""
    def construct(self):
        plate_mob = CH02_PLATES.plate(
            "earth_night.jpg", darken=0.44, tint=0.24,
            focus=(0.52, 0.42), sat=1.16,
            scrims=(("bottom", 0.92, 0.55), ("top", 0.88, 0.44),
                    ("left", 0.65, 0.45)),
        )
        home = Dot(ORIGIN, radius=0.22, color=GOLD).shift(RIGHT * 0.5 + UP * 0.85)
        halo = CH02_PLATES.glow_mob((240, 180, 41), width=5.0, alpha=125)
        halo.move_to(home.get_center())

        arcs = VGroup()
        hx, hy = home.get_center()[0], home.get_center()[1]
        for end in ([-4.6, 1.5, 0], [-5.0, 0.1, 0], [-4.2, -1.1, 0]):
            pts = []
            for i in range(17):
                t = i / 16
                x = (1 - t) ** 2 * hx + 2 * (1 - t) * t * ((hx + end[0]) / 2) + t * t * end[0]
                y = (1 - t) ** 2 * hy + 2 * (1 - t) * t * ((hy + end[1]) / 2 + 0.95) + t * t * end[1]
                pts.append([x, y, 0])
            arcs.add(path_mob(pts, color=MUTED, width=4, glow_width=14),
                     Dot(end, radius=0.14, color=MUTED))
        clamp_safe(arcs)

        abroad = _fit_w(big("خارج العراق", size=56, color=CREAM), 4.8)
        tax = _fit_w(big("خارج التحصيل", size=56, color=CORAL), 4.6)
        bottom_row = Group(abroad, tax).arrange(RIGHT, buff=1.35).to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF + 0.22)
        clamp_container(bottom_row)

        head = headline("تشتغل من برّه", size=62)
        head.head_buff = SMPTE_TOP_BUFF
        show(self, "S22", plate_mob, head,
             [("عملياتها", halo, "fade"), ("مراكز", home, "pulse"),
              ("خارج", arcs, "draw"), ("البلاد", abroad, "rise"),
              ("التحصيل", tax, "rise")])


# ------------------------------------------------------------------ S27


class S27SavingClaim(ThreeDScene):
    """Armoured vault door with $150M counter hero and single critical question."""
    def construct(self):
        question = _fit_w(
            question_row("توفير لو تخمين", size=64, color=CREAM, qcolor=CORAL),
            7.2,
        )
        question.to_edge(UP, buff=SMPTE_TOP_BUFF + 0.06).shift(RIGHT * 0.35)
        clamp_safe(question)

        cnt = _fit_w(counter(150, size=245, color=GOLD), 5.4)
        unit = big("مليون دولار", size=58, color=CREAM)
        col = Group(cnt, unit).arrange(DOWN, buff=0.38)
        col.to_edge(RIGHT, buff=SMPTE_SIDE_BUFF).shift(DOWN * 0.35)
        clamp_container(col)
        halo = CH02_PLATES.glow_mob((240, 180, 41), width=7.0, alpha=110)
        halo.move_to(col.get_center())

        plate_mob = CH02_PLATES.ext_plate(
            "extra-sources/s27-vault-door-commons-joe-mabel.jpg",
            darken=0.42, tint=0.24, focus=(0.4, 0.5),
            zoom=1.12, sat=0.92, con=1.18, crop=(0.0, 0.0, 0.88, 1.0),
            scrims=(("right", 0.88, 0.60), ("bottom", 0.86, 0.46),
                    ("top", 0.72, 0.40), ("left", 0.50, 0.40)),
        )
        show(self, "S27", plate_mob, None,
             [("مية", halo, "fade"), ("وخمسين", cnt, "count"),
              ("مليون", unit, "rise"), ("توفير", question, "rise")])


# ------------------------------------------------------------------ S28


class S28SalesNotProfit(ThreeDScene):
    """Bank card on laptop full bleed, ≠ hero, and box-free sales vs net profit typography."""
    def construct(self):
        sales = VGroup(
            money("5.6", "مليار دولار", GOLD, size=58),
            big("مبيعات", size=48, color=CREAM),
            bar(3.4, 0.08, GOLD),
        ).arrange(DOWN, buff=0.22)

        profit = VGroup(
            big("الربح الصافي", size=54, color=CREAM),
            big("وعاء الضريبة", size=48, color=TEAL),
            bar(3.4, 0.08, TEAL),
        ).arrange(DOWN, buff=0.22)

        neq = bignum("≠", size=190, color=CORAL)
        row = Group(profit, neq, sales).arrange(RIGHT, buff=0.85)
        row.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF + 0.35)
        clamp_container(row, max_width=10.4)
        halo = CH02_PLATES.glow_mob((251, 113, 133), width=5.4, alpha=110)
        halo.move_to(neq.get_center())

        plate_mob = CH02_PLATES.ext_plate(
            "card_laptop.jpg", darken=0.42, tint=0.34,
            focus=(0.45, 0.5), sat=1.14,
            scrims=(("bottom", 0.92, 0.56), ("top", 0.84, 0.44)),
        )
        head = headline("مبيعات مو أرباح", size=66)
        head.head_buff = SMPTE_TOP_BUFF
        show(self, "S28", plate_mob, head,
             [("خمسة", sales, "rise"), ("مو", halo, "fade"),
              ("أرباح", neq, "pop"), ("صافي", profit, "rise")])
