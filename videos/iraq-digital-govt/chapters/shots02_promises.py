"""Chapter 2 (S09-S17) — word-cued institutional visual choreography (2D HUD via register_fixed_hud)."""
from manim import (DOWN, LEFT, ORIGIN, RIGHT, UP, Arrow, Circle,
                   DashedVMobject, Dot, Group, Line, ThreeDScene, VGroup)

from chapters._helpers import (CAPTION_SAFE_BOTTOM_BUFF, CH02_PLATES,
                               fit_width as _fit_w, pct_value as pct_num,
                               play_pill_rehook as _play_rehook_beat,
                               show_cued as show)
from pipeline.common import (CORAL, GOLD, TEAL, bar_chart_3d, clamp_safe,
                    deep_icon, frame_3d_safe, headline,
                    qmark, rtl_row)
from components.shot_helpers import (SMPTE_SIDE_BUFF,
                                     SMPTE_TOP_BUFF, bar_rect as bar,
                                     clamp_container, path_mob,
                                     shot_big as big, shot_bignum as bignum,
                                     shot_counter as counter, support_icon)
from components.tokens import C

CREAM = C.CREAM
MUTED = C.TEXT_MUTED


# ------------------------------------------------------------------ S09


class S09IraqPass(ThreeDScene):
    """Macro fingerprint digital-identity plate with clean teal ring and RTL title."""
    def construct(self):
        app = _fit_w(big("عراق باس", size=100, color=CREAM), 5.2)
        rule = bar(app.width * 0.92, 0.1, TEAL)
        title_col = Group(app, rule).arrange(DOWN, buff=0.32)
        ring = Circle(radius=1.20, stroke_color=TEAL, stroke_width=6,
                      stroke_opacity=0.85, fill_opacity=0)
        hero_row = Group(ring, title_col).arrange(RIGHT, buff=1.45).move_to(ORIGIN)
        clamp_container(hero_row)
        halo = CH02_PLATES.glow_mob((45, 212, 191), width=4.4, alpha=95)
        halo.move_to(ring.get_center())
        plate_mob = CH02_PLATES.ext_plate(
            "fingerprint_macro_crop.jpg", darken=0.44, tint=0.22,
            focus=(0.42, 0.5), zoom=1.0, sat=1.12,
            scrims=(("right", 0.84, 0.56), ("bottom", 0.84, 0.44),
                    ("top", 0.65, 0.34)),
        )
        show(self, "S09", plate_mob, None,
             [("نبدي", halo, "fade"), ("بعراق", ring, "draw"),
              ("باس", app, "rise"), ("الاستعداد", rule, "rise"),
              ("لإطلاقه", None, "none"), ("ما", None, "none"),
              ("خدمات", None, "none")])


# ------------------------------------------------------------------ S10


class S10UrExisting(ThreeDScene):
    """Ur Ziggurat at sunset with 2021 counter hero and بوابة أور title."""
    def construct(self):
        name = big("بوابة أور", size=68, color=CREAM)
        year = _fit_w(counter(2021, size=195, color=GOLD), 5.2)
        rule = bar(3.4, 0.09, TEAL)
        col = Group(name, year, rule).arrange(DOWN, buff=0.40)
        col.to_edge(RIGHT, buff=SMPTE_SIDE_BUFF).shift(UP * 0.25)
        clamp_container(col)
        halo = CH02_PLATES.glow_mob((255, 190, 110), width=7.4, alpha=80)
        halo.move_to(year.get_center())
        plate_mob = CH02_PLATES.ext_plate(
            "ziggurat.jpg", darken=0.42, tint=0.24,
            focus=(0.36, 0.45), zoom=1.05, sat=1.14,
            scrims=(("right", 0.86, 0.58), ("bottom", 0.84, 0.44),
                    ("top", 0.66, 0.36)),
        )
        show(self, "S10", plate_mob, None,
             [("وقبله", halo, "fade"),
              ("بوابة", Group(name, year, rule), "count")])


# ------------------------------------------------------------------ S11


class S11Counting(ThreeDScene):
    """Split 4K server cables (591 إلكترونية) vs paper inbox (457 ورقية) with 3D bars."""
    def construct(self):
        plate_mob = CH02_PLATES.split_rel(
            "servers_cables.jpg", "inbox.jpg", darken=0.34, tint=0.24,
            seam=0.5, rfocus=(0.5, 0.45), lfocus=(0.42, 0.5),
            rzoom=1.08, rsat=1.10, lsat=0.95, rblur=5,
            scrims=(("top", 0.88, 0.46), ("bottom", 0.92, 0.50)),
        )
        lab_e = _fit_w(big("إلكترونية", size=68, color=TEAL), 4.0)
        lab_p = big("ورقية", size=72, color=C.BAD)
        top_labs = Group(lab_p, lab_e).arrange(RIGHT, buff=3.0)
        top_labs.to_edge(UP, buff=SMPTE_TOP_BUFF + 0.06)
        clamp_container(top_labs)
        dark_lab_p = Group()
        for _ in range(2):
            _pool = CH02_PLATES.glow_mob((9, 3, 26), width=5.4, alpha=228)
            _pool.scale_to_fit_height(2.0).move_to(lab_p.get_center())
            dark_lab_p.add(_pool)
        dark_lab_p._is_ambient_glow = True

        ann = rtl_row(big("نيسان", size=42, color=CREAM),
                      bignum("2025", size=46, color=GOLD), buff=0.20)
        ann.next_to(top_labs, DOWN, buff=0.14).set_x(0.0)
        clamp_safe(ann)

        chart_3d = bar_chart_3d(
            [591, 457],
            colors=[TEAL, C.BAD],
            max_value=650.0,
            bar_width=0.88,
            bar_depth=0.62,
            max_height=1.45,
            spacing=1.65,
            rtl=True,
            base_color=C.SURFACE,
            tilt_deg=(12, -10),
        )
        frame_3d_safe(chart_3d)
        chart_3d.scale(0.80).next_to(ann, DOWN, buff=0.18).set_x(0.0)
        clamp_safe(chart_3d)

        n_e = counter(591, size=116, color=TEAL)
        n_e.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF + 0.22).set_x(lab_e.get_center()[0])
        clamp_safe(n_e)
        n_p = counter(457, size=116, color=C.BAD)
        n_p.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF + 0.22).set_x(lab_p.get_center()[0])
        clamp_safe(n_p)

        med = Circle(radius=0.44, fill_color=C.SURFACE_DEEP, fill_opacity=0.94,
                     stroke_color=GOLD, stroke_width=6)
        med.move_to([0.0, n_e.get_center()[1], 0.0])
        plus = bignum("+", size=80, color=GOLD).move_to(med.get_center())
        halo = CH02_PLATES.glow_mob((240, 180, 41), width=2.8, alpha=110)
        halo.move_to(med.get_center())

        dark_e = CH02_PLATES.glow_mob((8, 0, 26), width=6.4, alpha=200)
        dark_e.move_to(n_e.get_center())
        glow_e = CH02_PLATES.glow_mob((45, 212, 191), width=6.0, alpha=80)
        glow_e.move_to(n_e.get_center())
        glow_p = CH02_PLATES.glow_mob((232, 185, 138), width=6.0, alpha=72)
        glow_p.move_to(n_p.get_center())
        dark_p = CH02_PLATES.glow_mob((9, 3, 26), width=6.2, alpha=208)
        dark_p.scale_to_fit_height(3.0).move_to(n_p.get_center())

        show(self, "S11", plate_mob, None,
             [("591", Group(dark_e, glow_e, n_e, ann, chart_3d.base, chart_3d.bars[0]), "count"),
              ("457", Group(dark_p, glow_p, n_p, chart_3d.bars[1]), "count"),
              ("ورقية", Group(halo, med, plus), "pop"),
              ("إلكترونية", lab_e, "rise"),
              ("ورقية2", Group(dark_lab_p, lab_p), "rise")])


# ------------------------------------------------------------------ S13


class S13SameName(ThreeDScene):
    """Split fingerprint identity vs COVID antigen test macro with clean box-free typography."""
    def construct(self):
        def sign(color, tag, icon_name):
            ic = deep_icon(icon_name, color, height=0.66)
            t1 = big("عراق باس", size=54, color=CREAM)
            t2 = big(tag, size=42, color=color)
            rule = bar(3.4, 0.07, color)
            return _fit_w(Group(ic, t1, t2, rule).arrange(DOWN, buff=0.14), 4.2)

        right = sign(TEAL, "التطبيق الجديد", "phone-fill")
        left = sign(GOLD, "فحوص كورونا", "shield-fill-exclamation")
        signs = Group(left, right).arrange(RIGHT, buff=1.55)
        signs.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF + 0.25)
        clamp_container(signs)

        nodetail = _fit_w(big("بلا تفاصيل", size=44, color=C.GOLD_LIGHT), 4.0)
        nodetail.next_to(right, UP, buff=0.28)
        clamp_safe(nodetail)

        pts = [[0.14, 1.55, 0], [-0.16, 0.85, 0], [0.18, 0.15, 0],
               [-0.15, -0.55, 0], [0.12, -1.25, 0], [-0.08, -1.95, 0]]
        crack = path_mob(pts, color=GOLD, width=6, glow_width=30)
        mark = qmark(size=118, color=GOLD).to_edge(UP, buff=SMPTE_TOP_BUFF + 0.06)
        clamp_safe(mark)
        halo = CH02_PLATES.glow_mob((240, 180, 41), width=5.6, alpha=105)
        halo.move_to(ORIGIN).shift(DOWN * 0.25)
        plate_mob = CH02_PLATES.split_rel(
            "s13_iraqpass_identity.jpg", "covid_antigen_test.jpg",
            darken=0.36, tint=0.24, seam=0.5,
            rfocus=(0.45, 0.5), rzoom=1.05,
            lfocus=(0.82, 0.48), lzoom=1.42, lsat=1.04,
            scrims=(("top", 0.84, 0.44), ("bottom", 0.90, 0.50)),
        )
        show(self, "S13", plate_mob, None,
             [("الاسم", Group(right, nodetail), "rise"),
              ("نفسه", halo, "fade"),
              ("انستعمل", crack, "draw"), ("كورونا", left, "rise"),
              ("شهاداتها", mark, "pop")])


# ------------------------------------------------------------------ S14


class S14UnifyOrRepeat(ThreeDScene):
    """Split server corridors: unify Ur (right) vs repeat (left) with branching streams."""
    def construct(self):
        sign_text = big("عراق باس", size=58, color=GOLD)
        sign_rule = bar(sign_text.width * 0.9, 0.08, GOLD)
        sign = VGroup(sign_text, sign_rule).arrange(DOWN, buff=0.12)
        sign.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF + 0.22)
        clamp_safe(sign)

        unify = _fit_w(big("توحيد أور", size=66, color=GOLD), 4.5)
        repeat = big("تكرار", size=66, color=CREAM)
        top_labs = Group(repeat, unify).arrange(RIGHT, buff=2.8)
        top_labs.to_edge(UP, buff=SMPTE_TOP_BUFF + 0.06)
        clamp_container(top_labs)
        unify_pool = Group()
        for _ in range(2):
            _pool = CH02_PLATES.glow_mob((8, 2, 26), width=5.8, alpha=225)
            _pool.scale_to_fit_height(2.3).move_to(unify.get_center())
            unify_pool.add(_pool)

        med = Circle(radius=0.84, fill_color=C.SURFACE_DEEP, fill_opacity=0.95,
                     stroke_color=CREAM, stroke_width=5)
        med.move_to(ORIGIN).shift(UP * 0.22)
        or_lab = big("لو", size=68, color=CREAM).move_to(med.get_center())
        halo = CH02_PLATES.glow_mob((255, 186, 84), width=6.4, alpha=85)
        halo.move_to(unify.get_center()).shift(DOWN * 1.4)

        sr_start = sign.get_top() + RIGHT * 0.55
        sr_end = unify.get_bottom() + DOWN * 0.16
        sl_start = sign.get_top() + LEFT * 0.55
        sl_end = repeat.get_bottom() + DOWN * 0.16
        sr_mid = [
            sr_start,
            sr_start + RIGHT * 1.15 + UP * 0.85,
            [sr_end[0] - 0.35, med.get_center()[1], 0],
            sr_end,
        ]
        sl_mid = [
            sl_start,
            sl_start + LEFT * 1.15 + UP * 0.85,
            [sl_end[0] + 0.35, med.get_center()[1], 0],
            sl_end,
        ]
        stream_r = path_mob(sr_mid, color=TEAL, width=7, glow_width=26)
        stream_l = path_mob(sl_mid, color=CORAL, width=6, glow_width=22)
        nodes = VGroup(
            *[Dot(p, radius=r, color=TEAL) for p, r in zip(sr_mid[1:-1], (0.13, 0.15))],
            *[Dot(p, radius=r, color=CORAL) for p, r in zip(sl_mid[1:-1], (0.12, 0.14))],
        )
        lo_ring = Circle(radius=1.12, stroke_color=GOLD, stroke_width=5,
                         stroke_opacity=0.75).move_to(med.get_center())
        streams = Group(stream_r, stream_l, nodes)
        plate_mob = CH02_PLATES.split_rel(
            "servers_cern.jpg", "servers_noir.jpg",
            darken=0.42, tint=0.26, seam=0.5,
            rfocus=(0.52, 0.5), lfocus=(0.5, 0.5),
            lzoom=1.05, lsat=0.55, lblur=1,
            scrims=(("top", 0.84, 0.44), ("bottom", 0.90, 0.48)),
        )
        show(self, "S14", plate_mob, None,
             [("فالاختبار", Group(halo, unify_pool), "fade"),
              ("عراق", sign, "rise"),
              ("يوحّد", unify, "rise"),
              ("لو", Group(streams, lo_ring, med, or_lab), "pop"),
              ("يكررها", repeat, "rise")])
        _play_rehook_beat(
            self, "rehook.ch02_zero_cash", "بس السؤال الأهم بعده جاي",
            word_timestamps=None,
        )


# ------------------------------------------------------------------ S16


class S16DigitalDinar(ThreeDScene):
    """Central Bank issuance hero (solid gold arrow) vs Ministry technical role (dashed teal)."""
    def construct(self):
        def end_node(icon_name, color, label, size, role, radius, role_size):
            med = Circle(radius=radius, fill_color=C.SURFACE_DEEP,
                         fill_opacity=0.94, stroke_color=color,
                         stroke_width=7 if radius > 0.9 else 5)
            glyph = support_icon(icon_name, color, radius * 1.15).move_to(med.get_center())
            lab = _fit_w(big(label, size=size, color=CREAM), 2.55)
            lab.next_to(med, UP, buff=0.28)
            sub = _fit_w(big(role, size=role_size, color=color), 2.55)
            sub.next_to(med, DOWN, buff=0.28)
            return Group(med, glyph, lab, sub)

        ministry = end_node("building-fill", TEAL, "الوزارة", 44,
                            "بيئة تقنية", 0.68, 38)
        bank = end_node("bank2", GOLD, "البنك المركزي", 42,
                        "إصدار العملة", 0.82, 38)

        coin_img = CH02_PLATES.disc_obj(
            "s16_digital_dinar_coin.jpg", diam=2.75,
            rim=(240, 180, 41), focus=(0.45, 0.5),
        )
        ring = DashedVMobject(
            Circle(radius=1.65, stroke_color=TEAL, stroke_width=7, stroke_opacity=0.9),
            num_dashes=12, dashed_ratio=0.63,
        ).move_to(coin_img.get_center())
        chip = deep_icon("microchip", TEAL, height=0.72)
        chip.next_to(ring, UP + RIGHT, buff=-0.38).rotate(-0.18)
        coin = Group(coin_img, ring, chip)

        trio = Group(bank, coin, ministry).arrange(RIGHT, buff=0.52).move_to(ORIGIN).shift(UP * 0.55)
        clamp_container(trio)

        support_shaft = DashedVMobject(
            Line(ministry[0].get_left() + LEFT * 0.10,
                 ring.get_right() + RIGHT * 0.34,
                 color=TEAL, stroke_width=6, stroke_opacity=0.9),
            num_dashes=4,
        )
        support_tip = Arrow(
            ring.get_right() + RIGHT * 0.42,
            ring.get_right() + RIGHT * 0.08,
            color=TEAL, stroke_width=6, buff=0,
            max_tip_length_to_length_ratio=0.75,
        )
        support_arrow = VGroup(support_shaft, support_tip)

        hero_start = bank[0].get_right() + RIGHT * 0.12
        hero_end = ring.get_left() + LEFT * 0.10
        hero_glow = Line(hero_start, hero_end, color=GOLD, stroke_width=32, stroke_opacity=0.26)
        hero_main = Arrow(
            hero_start, hero_end, color=GOLD, stroke_width=14, buff=0,
            max_tip_length_to_length_ratio=0.32,
        )
        hero_arrow = VGroup(hero_glow, hero_main)

        lab = _fit_w(big("دينار إلكتروني", size=66, color=GOLD), 4.4)
        lab.next_to(ring, DOWN, buff=0.26)
        clamp_safe(lab)
        plate_mob = CH02_PLATES.ext_plate(
            "ch11_14/baghdad_night.jpg", darken=0.44, tint=0.30,
            focus=(0.5, 0.5), sat=1.10,
            scrims=(("bottom", 0.90, 0.50), ("top", 0.72, 0.40)),
        )
        show(self, "S16", plate_mob, None,
             [("تقني", ministry, "rise"),
              ("الدينار", support_arrow, "draw"),
              ("الإلكتروني", coin, "tug"),
              ("البنك", Group(bank, hero_arrow), "rise"),
              ("المركزي", lab, "rise")])


# ------------------------------------------------------------------ S12


class S12Total1048(ThreeDScene):
    """1,048 Ur portal services counter hero over datacenter plate."""
    def construct(self):
        cnt = counter(1048, size=245, color=GOLD, group_with_commas=True)
        line = _fit_w(
            rtl_row(big("خدمات أور", size=54, color=CREAM),
                    bignum("2025", size=54, color=GOLD),
                    big("مو اليوم", size=46, color=CORAL), buff=0.34),
            10.4,
        )
        stack = Group(cnt, line).arrange(DOWN, buff=0.65).move_to(ORIGIN)
        clamp_container(stack)
        halo = CH02_PLATES.glow_mob((240, 180, 41), width=8.2, alpha=105)
        halo.move_to(cnt.get_center())
        plate_mob = CH02_PLATES.ext_plate(
            "s12_ur_portal_1048.jpg", darken=0.40, tint=0.30,
            focus=(0.5, 0.5), sat=1.1, blur=3,
            scrims=(("bottom", 0.9, 0.52), ("top", 0.76, 0.42)),
        )
        show(self, "S12", plate_mob, None,
             [("نيسان", halo, "fade"), ("ألف", cnt, "count"),
              ("خدماتها", line, "rise"), ("اليوم", None, "none")])


# ------------------------------------------------------------------ S15


class S15ZeroCash(ThreeDScene):
    """Zero cash hero standing alone with RTL cash-to-digital glowing path."""
    def construct(self):
        zero = bignum("0", size=240, color=C.GOLD_LIGHT)
        shaft = Arrow(
            RIGHT * 3.1, LEFT * 3.1, color=TEAL, stroke_width=9, buff=0,
            max_tip_length_to_length_ratio=0.08,
        ).next_to(zero, DOWN, buff=0.30)
        shaft_glow = Line(
            shaft.get_start(), shaft.get_end(),
            color=TEAL, stroke_width=28, stroke_opacity=0.22,
        )
        dots = VGroup(*[
            Dot(shaft.point_from_proportion(p), radius=r, color=GOLD)
            for p, r in ((0.09, 0.16), (0.22, 0.13), (0.35, 0.095),
                         (0.48, 0.07), (0.61, 0.05))
        ])
        rule = VGroup(shaft_glow, shaft, dots)

        cash = big("الكاش", size=54, color=CREAM)
        pay = big("دفع رقمي", size=54, color=TEAL)
        labels = Group(pay, cash).arrange(RIGHT, buff=2.6).next_to(shaft, DOWN, buff=0.28)
        body = Group(zero, rule, labels).to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF + 0.22)
        clamp_container(body)
        halo = CH02_PLATES.glow_mob((240, 180, 41), width=7.4, alpha=78)
        halo.move_to(zero.get_center())

        head = headline("صفر نقد؟", size=66)
        head.head_buff = SMPTE_TOP_BUFF
        plate_mob = CH02_PLATES.ext_plate(
            "wallet_coins.jpg", darken=0.40, tint=0.38,
            focus=(0.6, 0.45), blur=5, sat=1.05,
            scrims=(("top", 0.88, 0.44), ("bottom", 0.92, 0.52),
                    ("left", 0.72, 0.5), ("right", 0.72, 0.5)),
        )
        show(self, "S15", plate_mob, head,
             [("الهدف", cash, "rise"), ("صفر", halo, "fade"),
              ("نقد", zero, "pop"), ("بالحرف", rule, "draw"),
              ("تقليل", pay, "rise")])


# ------------------------------------------------------------------ S17


class S17Cash94(ThreeDScene):
    """94% cash outside banks hero with RTL proportion bar and caveat block."""
    def construct(self):
        plate_mob = CH02_PLATES.bleed(
            "piggy.jpg", side="left", frac=0.26, darken=0.34,
            tint=0.42, focus=(0.45, 0.72), zoom=1.12,
        )
        pct = pct_num("94", size=108, color=CORAL)
        approx = big("حوالي", size=38, color=CORAL)
        pct_row = rtl_row(approx, pct, buff=0.18)

        pct_lab = _fit_w(big("خارج المصارف", size=44, color=CREAM), 4.5)
        date_line = rtl_row(big("أيلول", size=40, color=MUTED),
                            bignum("2026", size=40, color=MUTED), buff=0.14)

        track = bar(3.8, 0.28, C.SLATE_LIGHT, opacity=0.95)
        fill = bar(3.8 * 0.94, 0.28, CORAL, opacity=1.0)
        fill.move_to(track.get_center()).align_to(track, RIGHT)
        tick = Line(UP * 0.26, DOWN * 0.26, color=CREAM, stroke_width=6)
        tick.move_to(fill.get_left())
        bar_grp = Group(track, fill, tick)

        rest_lab = rtl_row(big("بالمصارف", size=40, color=CREAM),
                           pct_num("6", size=40, color=CREAM), buff=0.14)

        right_col = Group(pct_row, pct_lab, date_line, bar_grp, rest_lab).arrange(
            DOWN, buff=0.16, aligned_edge=RIGHT,
        )

        reasons = VGroup(
            rtl_row(big("تداول", size=44, color=CREAM),
                    bignum("/", size=44, color=GOLD),
                    big("اكتناز", size=44, color=CREAM), buff=0.16),
            big("لا يقيس الإلكتروني", size=42, color=CORAL),
        ).arrange(DOWN, buff=0.18, aligned_edge=RIGHT)

        main_row = Group(reasons, right_col).arrange(RIGHT, buff=0.75, aligned_edge=DOWN)
        clamp_container(main_row, max_width=10.4, max_height=4.45)
        main_row.set_x(0.0).to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF + 0.22)
        clamp_safe(main_row)

        halo = CH02_PLATES.glow_mob((251, 113, 133), width=7.2, alpha=68)
        halo.move_to(pct.get_center())

        head = headline("الكاش خارج المصارف", size=56)
        head.head_buff = SMPTE_TOP_BUFF
        show(self, "S17", plate_mob, head,
             [("أيلول", date_line, "rise"),
              ("حوالي", Group(halo, track, approx), "fade"),
              ("أربعة", pct, "pop"),
              ("وتسعين", fill, "growx"),
              ("العملة", Group(pct_lab, tick, rest_lab), "rise"),
              ("المصدرة", pct, "pulse"), ("التداول", reasons, "rise")])
