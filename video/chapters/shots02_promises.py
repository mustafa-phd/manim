"""Chapter 2 (S09-S17) — word-cued institutional visual choreography."""
from manim import (DOWN, LEFT, ORIGIN, RIGHT, UP, Arrow, Circle,
                   DashedVMobject, Dot, Group, Line, Scene, VGroup)

from pipeline.arabic_text import pop_in, write_rtl
from pipeline.common import (CORAL, GOLD, TEAL, bar_chart_3d, deep_icon, frame_3d_safe,
                    headline, institutional_plaque_3d, pill, qmark as qmark,
                    rtl_row)
from components.shot_helpers import (CH02_PLATES, H as H, W as W,
                                     bar_rect as bar, path_mob, plaque,
                                     shot_big as big, shot_bignum as bignum,
                                     shot_counter as counter, show_shot as _show_shot,
                                     support_icon)
from pipeline.theme import C

CREAM = C.CREAM
MUTED = C.TEXT_MUTED


def show(scene, shot_id, plate_mob, head, steps):
    _show_shot(scene, shot_id, plate_mob, head, steps)
    if getattr(scene, "animate_mode", False) and hasattr(scene, "register_fixed_hud"):
        scene.register_fixed_hud(*[m for m in (plate_mob, head) if m is not None])


def _play_rehook_beat(scene, cue_key, text, accent=GOLD, icon_name="arrow-left-circle-fill"):
    """Clean, budgeted visual handler for Wave 6F mid-video re-hook cues."""
    cue_times = getattr(scene, "cue_times", None) or {}
    if not getattr(scene, "animate_mode", False) or cue_key not in cue_times:
        return
    scene.at(cue_key)
    rt = min(0.75, scene.dur(cue_key, cap=0.75)) if hasattr(scene, "dur") else 0.65
    label = _fit_w(big(text, size=38, color=CREAM), 8.2)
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


def _fit_w(mob, max_w):
    if mob.width > max_w:
        mob.scale_to_fit_width(max_w)
    return mob


# ------------------------------------------------------------------ S09


class S09IraqPass(Scene):
    """Macro fingerprint digital-identity plate with clean teal ring and RTL title."""
    def construct(self):
        ring = Circle(radius=1.22, stroke_color=TEAL, stroke_width=6,
                      stroke_opacity=0.85, fill_opacity=0)
        ring.move_to(ORIGIN).shift(LEFT * 0.7 + DOWN * 0.15)
        halo = CH02_PLATES.glow_mob((45, 212, 191), width=4.4, alpha=95)
        halo.move_to(ring.get_center())
        app = _fit_w(big("عراق باس", size=104, color=CREAM), 5.6)
        app.to_edge(RIGHT, buff=0.95).shift(UP * 1.05)
        rule = bar(app.width * 0.92, 0.1, TEAL)
        rule.next_to(app, DOWN, buff=0.35)
        plate_mob = CH02_PLATES.ext_plate(
            "fingerprint_macro_crop.jpg", darken=0.78, tint=0.16,
            focus=(0.42, 0.5), zoom=1.0, sat=1.12,
            scrims=(("right", 0.8, 0.56), ("bottom", 0.8, 0.42),
                    ("top", 0.55, 0.3)),
        )
        show(self, "S09", plate_mob, None,
             [("نبدي", halo, "fade"), ("بعراق", ring, "draw"),
              ("باس", app, "rise"), ("الاستعداد", rule, "rise"),
              ("لإطلاقه", None, "none"), ("ما", None, "none"),
              ("خدمات", None, "none")])


# ------------------------------------------------------------------ S10


class S10UrExisting(Scene):
    """Ur Ziggurat at sunset with 2021 counter hero and بوابة أور title."""
    def construct(self):
        name = big("بوابة أور", size=68, color=CREAM)
        year = _fit_w(counter(2021, size=205, color=GOLD), 5.7)
        rule = bar(3.4, 0.09, TEAL)
        col = Group(name, year, rule).arrange(DOWN, buff=0.45)
        col.to_edge(RIGHT, buff=0.85).shift(UP * 0.45)
        halo = CH02_PLATES.glow_mob((255, 190, 110), width=7.4, alpha=80)
        halo.move_to(year.get_center())
        plate_mob = CH02_PLATES.ext_plate(
            "ziggurat.jpg", darken=0.66, tint=0.2,
            focus=(0.36, 0.45), zoom=1.05, sat=1.16,
            scrims=(("right", 0.84, 0.58), ("bottom", 0.8, 0.42),
                    ("top", 0.58, 0.32)),
        )
        show(self, "S10", plate_mob, None,
             [("وقبله", halo, "fade"),
              ("بوابة", Group(name, year, rule), "count")])


# ------------------------------------------------------------------ S11


class S11Counting(Scene):
    """Split 4K server cables (591 إلكترونية) vs paper inbox (457 ورقية) with 3D bars."""
    def construct(self):
        plate_mob = CH02_PLATES.split_rel(
            "servers_cables.jpg", "inbox.jpg", darken=0.80, tint=0.16,
            seam=0.5, rfocus=(0.5, 0.45), lfocus=(0.42, 0.5),
            rzoom=1.08, rsat=1.18, lsat=1.02, rblur=5,
            scrims=(("top", 0.78, 0.40), ("bottom", 0.90, 0.46)),
        )
        lab_e = _fit_w(big("إلكترونية", size=76, color=TEAL), 4.6)
        lab_e.to_edge(UP, buff=0.68).shift(RIGHT * 3.55)
        lab_p = big("ورقية", size=80, color=C.BAD)
        lab_p.to_edge(UP, buff=0.68).shift(LEFT * 3.55)
        dark_lab_p = Group()
        for _ in range(2):
            _pool = CH02_PLATES.glow_mob((9, 3, 26), width=6.0, alpha=228)
            _pool.scale_to_fit_height(2.2).move_to(lab_p.get_center())
            dark_lab_p.add(_pool)

        n_e = counter(591, size=138, color=TEAL)
        n_e.to_edge(DOWN, buff=0.62).align_to(lab_e, RIGHT)
        n_e.shift(LEFT * (n_e.get_center()[0] - lab_e.get_center()[0]))
        n_p = counter(457, size=138, color=C.BAD)
        n_p.to_edge(DOWN, buff=0.62)
        n_p.shift(RIGHT * (lab_p.get_center()[0] - n_p.get_center()[0]))

        dark_e = CH02_PLATES.glow_mob((8, 0, 26), width=8.2, alpha=200)
        dark_e.move_to(lab_e.get_center()).shift(DOWN * 3.45)
        glow_e = CH02_PLATES.glow_mob((45, 212, 191), width=7.4, alpha=80)
        glow_e.move_to(dark_e.get_center())
        glow_p = CH02_PLATES.glow_mob((232, 185, 138), width=7.4, alpha=72)
        glow_p.move_to(lab_p.get_center()).shift(DOWN * 3.32)
        dark_p = CH02_PLATES.glow_mob((9, 3, 26), width=7.8, alpha=208)
        dark_p.scale_to_fit_height(3.3).move_to(n_p.get_center())

        med = Circle(radius=0.52, fill_color=C.SURFACE_DEEP, fill_opacity=0.94,
                     stroke_color=GOLD, stroke_width=6)
        med.move_to(ORIGIN).shift(DOWN * 0.35)
        plus = bignum("+", size=96, color=GOLD).move_to(med.get_center())
        halo = CH02_PLATES.glow_mob((240, 180, 41), width=3.2, alpha=110)
        halo.move_to(med.get_center())

        ann_text = rtl_row(big("إعلان نيسان", size=42, color=CREAM),
                           bignum("2025", size=46, color=GOLD), buff=0.22)
        ann_box = plaque(ann_text.width + 0.72, 0.82, color=GOLD)
        ann = VGroup(ann_box, ann_text)
        ann.next_to(med, UP, buff=1.0)

        chart_3d = bar_chart_3d(
            [591, 457],
            colors=[TEAL, C.BAD],
            max_value=650.0,
            bar_width=0.92,
            bar_depth=0.68,
            max_height=1.75,
            spacing=1.55,
            rtl=True,
            base_color=C.SURFACE,
            tilt_deg=(12, -10),
        )
        frame_3d_safe(chart_3d)
        chart_3d.scale(0.86).move_to(med.get_center()).shift(DOWN * 0.10)
        show(self, "S11", plate_mob, None,
             [("591", Group(dark_e, glow_e, n_e, ann, chart_3d.base, chart_3d.bars[0]), "count"),
              ("457", Group(dark_p, glow_p, n_p, chart_3d.bars[1]), "count"),
              ("ورقية", Group(halo, med, plus), "pop"),
              ("إلكترونية", lab_e, "rise"),
              ("ورقية2", Group(dark_lab_p, lab_p), "rise")])


# ------------------------------------------------------------------ S13


class S13SameName(Scene):
    """Split fingerprint identity vs COVID antigen test macro with 3D plaques."""
    def construct(self):
        def sign(color, tilt_ry, tag, icon_name):
            g = institutional_plaque_3d(
                title="عراق باس",
                subtitle=tag,
                icon_name=icon_name,
                width=4.35,
                height=1.95,
                depth=0.30,
                accent=color,
                body_color=C.SURFACE,
                title_size=46,
                subtitle_size=38,
                tilt_deg=(8, tilt_ry),
            )
            frame_3d_safe(g)
            return g

        right = sign(TEAL, -10, "التطبيق الجديد", "phone-fill")
        left = sign(GOLD, 10, "فحوص كورونا", "shield-fill-exclamation")
        signs = Group(left, right).arrange(RIGHT, buff=2.05)
        signs.to_edge(DOWN, buff=0.38)

        nodetail_text = big("بلا تفاصيل منشورة", size=40, color=C.GOLD_LIGHT)
        nodetail_box = plaque(nodetail_text.width + 0.8, 0.86, color=CORAL)
        nodetail = VGroup(nodetail_box, nodetail_text)
        nodetail.next_to(right, UP, buff=0.22)

        pts = [[0.14, 1.95, 0], [-0.16, 1.1, 0], [0.18, 0.25, 0],
               [-0.15, -0.6, 0], [0.12, -1.45, 0], [-0.08, -2.25, 0]]
        crack = path_mob(pts, color=GOLD, width=6, glow_width=30)
        mark = qmark(size=155, color=GOLD).to_edge(UP, buff=0.45)
        halo = CH02_PLATES.glow_mob((240, 180, 41), width=5.6, alpha=105)
        halo.move_to(ORIGIN).shift(DOWN * 0.4)
        plate_mob = CH02_PLATES.split_rel(
            "s13_iraqpass_identity.jpg", "covid_antigen_test.jpg",
            darken=0.66, tint=0.16, seam=0.5,
            rfocus=(0.45, 0.5), rzoom=1.05,
            lfocus=(0.82, 0.48), lzoom=1.42, lsat=1.06,
        )
        show(self, "S13", plate_mob, None,
             [("الاسم", Group(right, nodetail), "rise"),
              ("نفسه", halo, "fade"),
              ("انستعمل", crack, "draw"), ("كورونا", left, "rise"),
              ("شهاداتها", mark, "pop")])


# ------------------------------------------------------------------ S14


class S14UnifyOrRepeat(Scene):
    """Split server corridors: unify Ur (right) vs repeat (left) with branching streams."""
    def construct(self):
        plank = plaque(3.95, 1.04, color=GOLD)
        plank.to_edge(DOWN, buff=0.36)
        sign_text = big("عراق باس", size=54, color=GOLD).move_to(plank.get_center())
        sign = VGroup(plank, sign_text)

        unify = _fit_w(big("توحيد أور", size=72, color=GOLD), 5.0)
        unify.to_edge(UP, buff=0.68).shift(RIGHT * 3.05)
        unify_pool = Group()
        for _ in range(2):
            _pool = CH02_PLATES.glow_mob((8, 2, 26), width=6.4, alpha=225)
            _pool.scale_to_fit_height(2.5).move_to(unify.get_center())
            unify_pool.add(_pool)
        repeat = big("تكرار", size=72, color=CREAM)
        repeat.to_edge(UP, buff=0.68).shift(LEFT * 3.35)

        med = Circle(radius=0.88, fill_color=C.SURFACE_DEEP, fill_opacity=0.95,
                     stroke_color=CREAM, stroke_width=5)
        med.move_to(ORIGIN).shift(UP * 0.35)
        or_lab = big("لو", size=72, color=CREAM).move_to(med.get_center())
        halo = CH02_PLATES.glow_mob((255, 186, 84), width=7.2, alpha=85)
        halo.move_to(ORIGIN).shift(RIGHT * 3.7 + DOWN * 0.2)

        stream_r = path_mob(
            [[0.55, -2.55, 0], [1.75, -1.45, 0], [2.55, -0.15, 0],
             [3.0, 1.55, 0], [3.05, 2.28, 0]],
            color=TEAL, width=7, glow_width=26,
        )
        stream_l = path_mob(
            [[-0.55, -2.55, 0], [-1.75, -1.45, 0], [-2.65, -0.15, 0],
             [-3.25, 1.55, 0], [-3.35, 2.28, 0]],
            color=CORAL, width=6, glow_width=22,
        )
        nodes = VGroup(
            *[Dot(p, radius=r, color=TEAL) for p, r in
              (([1.75, -1.45, 0], 0.13), ([2.55, -0.15, 0], 0.16),
               ([3.0, 1.55, 0], 0.12))],
            *[Dot(p, radius=r, color=CORAL) for p, r in
              (([-1.75, -1.45, 0], 0.12), ([-2.65, -0.15, 0], 0.15),
               ([-3.25, 1.55, 0], 0.11))],
        )
        lo_ring = Circle(radius=1.12, stroke_color=GOLD, stroke_width=5,
                         stroke_opacity=0.75).move_to(med.get_center())
        streams = Group(stream_r, stream_l, nodes)
        plate_mob = CH02_PLATES.split_rel(
            "servers_cern.jpg", "servers_noir.jpg",
            darken=0.7, tint=0.22, seam=0.5,
            rfocus=(0.52, 0.5), lfocus=(0.5, 0.5),
            lzoom=1.05, lsat=0.55, lblur=1,
            scrims=(("top", 0.78, 0.42), ("bottom", 0.86, 0.46)),
        )
        show(self, "S14", plate_mob, None,
             [("فالاختبار", Group(halo, unify_pool), "fade"),
              ("عراق", sign, "rise"),
              ("يوحّد", unify, "rise"),
              ("لو", Group(streams, lo_ring, med, or_lab), "pop"),
              ("يكررها", repeat, "rise")])
        _play_rehook_beat(self, "rehook.ch02_zero_cash", "بس السؤال الأهم بعده جاي")


# ------------------------------------------------------------------ S16


class S16DigitalDinar(Scene):
    """Central Bank issuance hero (solid gold arrow) vs Ministry technical role (dashed teal)."""
    def construct(self):
        def end_node(edge, icon_name, color, label, size, role, radius, role_size):
            med = Circle(radius=radius, fill_color=C.SURFACE_DEEP,
                         fill_opacity=0.94, stroke_color=color,
                         stroke_width=7 if radius > 1 else 5)
            med.to_edge(edge, buff=0.65).shift(UP * 0.55)
            glyph = support_icon(icon_name, color, radius * 1.18).move_to(med.get_center())
            lab = _fit_w(big(label, size=size, color=CREAM), 2.95)
            lab.next_to(med, UP, buff=0.35)
            sub = _fit_w(big(role, size=role_size, color=color), 2.95)
            sub.next_to(med, DOWN, buff=0.35)
            return Group(med, glyph, lab, sub)

        ministry = end_node(RIGHT, "building-fill", TEAL, "الوزارة", 54,
                            "بيئة تقنية", 0.86, 38)
        bank = end_node(LEFT, "bank2", GOLD, "البنك المركزي", 52,
                        "إصدار العملة", 1.10, 46)

        coin_img = CH02_PLATES.disc_obj(
            "s16_digital_dinar_coin.jpg", diam=4.05,
            rim=(240, 180, 41), focus=(0.45, 0.5),
        )
        coin_img.move_to(ORIGIN).shift(UP * 0.68)

        ring = DashedVMobject(
            Circle(radius=2.42, stroke_color=TEAL, stroke_width=7, stroke_opacity=0.9),
            num_dashes=12, dashed_ratio=0.63,
        ).move_to(coin_img.get_center())
        chip = deep_icon("microchip", TEAL, height=0.95)
        chip.next_to(ring, UP + RIGHT, buff=-0.55).rotate(-0.18)
        coin = Group(coin_img, ring, chip)

        support_shaft = DashedVMobject(
            Line(ministry[0].get_left() + LEFT * 0.12,
                 ring.get_right() + RIGHT * 0.42,
                 color=TEAL, stroke_width=6, stroke_opacity=0.9),
            num_dashes=4,
        )
        support_tip = Arrow(
            ring.get_right() + RIGHT * 0.52,
            ring.get_right() + RIGHT * 0.08,
            color=TEAL, stroke_width=6, buff=0,
            max_tip_length_to_length_ratio=0.75,
        )
        support_arrow = VGroup(support_shaft, support_tip)

        hero_start = bank[0].get_right() + RIGHT * 0.14
        hero_end = ring.get_left() + LEFT * 0.10
        hero_glow = Line(hero_start, hero_end, color=GOLD, stroke_width=36, stroke_opacity=0.26)
        hero_main = Arrow(
            hero_start, hero_end, color=GOLD, stroke_width=15, buff=0,
            max_tip_length_to_length_ratio=0.32,
        )
        hero_arrow = VGroup(hero_glow, hero_main)

        lab = _fit_w(big("دينار إلكتروني", size=74, color=GOLD), 4.6)
        lab.next_to(ring, DOWN, buff=0.35)
        plate_mob = CH02_PLATES.ext_plate(
            "ch11_14/baghdad_night.jpg", darken=0.8, tint=0.3,
            focus=(0.5, 0.5), sat=1.12,
            scrims=(("bottom", 0.88, 0.48), ("top", 0.66, 0.38)),
        )
        show(self, "S16", plate_mob, None,
             [("تقني", ministry, "rise"),
              ("الدينار", support_arrow, "draw"),
              ("الإلكتروني", coin, "tug"),
              ("البنك", Group(bank, hero_arrow), "rise"),
              ("المركزي", lab, "rise")])


# ------------------------------------------------------------------ S12


class S12Total1048(Scene):
    """1,048 Ur portal services counter hero over datacenter plate."""
    def construct(self):
        cnt = counter(1048, size=265, color=GOLD, group_with_commas=True)
        cnt.move_to(ORIGIN).shift(UP * 1.15)
        halo = CH02_PLATES.glow_mob((240, 180, 41), width=8.8, alpha=105)
        halo.move_to(cnt.get_center())
        line = _fit_w(
            rtl_row(big("خدمات بوابة أور", size=58, color=CREAM),
                    big("نيسان", size=52, color=CREAM),
                    bignum("2025", size=56, color=CREAM),
                    big("مو عدد اليوم", size=50, color=CORAL), buff=0.34),
            11.4,
        )
        line.next_to(cnt, DOWN, buff=0.85)
        plate_mob = CH02_PLATES.ext_plate(
            "s12_ur_portal_1048.jpg", darken=0.52, tint=0.3,
            focus=(0.5, 0.5), sat=1.1, blur=3,
            scrims=(("bottom", 0.9, 0.52), ("top", 0.72, 0.42)),
        )
        show(self, "S12", plate_mob, None,
             [("نيسان", halo, "fade"), ("ألف", cnt, "count"),
              ("خدماتها", line, "rise"), ("اليوم", None, "none")])


# ------------------------------------------------------------------ S15


class S15ZeroCash(Scene):
    """Zero cash hero standing alone with RTL cash-to-digital glowing path."""
    def construct(self):
        zero = bignum("0", size=355, color=C.GOLD_LIGHT)
        zero.move_to(ORIGIN).shift(UP * 0.25 + RIGHT * 0.2)
        halo = CH02_PLATES.glow_mob((240, 180, 41), width=8.8, alpha=78)
        halo.move_to(zero.get_center())

        shaft = Arrow(
            RIGHT * 3.35, LEFT * 3.55, color=TEAL, stroke_width=9, buff=0,
            max_tip_length_to_length_ratio=0.08,
        ).next_to(zero, DOWN, buff=0.55)
        shaft_glow = Line(
            shaft.get_start(), shaft.get_end(),
            color=TEAL, stroke_width=30, stroke_opacity=0.22,
        )
        dots = VGroup(*[
            Dot(shaft.point_from_proportion(p), radius=r, color=GOLD)
            for p, r in ((0.09, 0.17), (0.22, 0.135), (0.35, 0.10),
                         (0.48, 0.07), (0.61, 0.05))
        ])
        rule = VGroup(shaft_glow, shaft, dots)

        cash = big("الكاش اليوم", size=58, color=CREAM)
        cash.next_to(shaft, DOWN, buff=0.45).align_to(shaft, RIGHT).shift(RIGHT * 0.85)
        pay = big("دفع رقمي", size=62, color=TEAL)
        pay.next_to(shaft, DOWN, buff=0.45).align_to(shaft, LEFT).shift(LEFT * 0.55)

        head = headline("صفر نقد بالمعاملات؟", size=72)
        plate_mob = CH02_PLATES.ext_plate(
            "wallet_coins.jpg", darken=0.5, tint=0.38,
            focus=(0.6, 0.45), blur=5, sat=1.05,
            scrims=(("top", 0.85, 0.42), ("bottom", 0.9, 0.5),
                    ("left", 0.7, 0.5), ("right", 0.7, 0.5)),
        )
        show(self, "S15", plate_mob, head,
             [("الهدف", cash, "rise"), ("صفر", halo, "fade"),
              ("نقد", zero, "pop"), ("بالحرف", rule, "draw"),
              ("تقليل", pay, "rise")])


# ------------------------------------------------------------------ S17


class S17Cash94(Scene):
    """94% cash outside banks hero with RTL proportion bar and caveat block."""
    def construct(self):
        plate_mob = CH02_PLATES.bleed(
            "piggy.jpg", side="left", frac=0.26, darken=0.34,
            tint=0.42, focus=(0.45, 0.72), zoom=1.12,
        )
        pct = bignum("%94", size=168, color=CORAL)
        pct.to_edge(RIGHT, buff=2.35).shift(UP * 1.18)
        approx = big("حوالي", size=42, color=CORAL)
        approx.next_to(pct, RIGHT, buff=0.22).align_to(pct, UP)

        pct_lab = _fit_w(big("من العملة المصدرة", size=52, color=CREAM), 4.9)
        pct_lab.next_to(pct, DOWN, buff=0.28)
        date_line = _fit_w(
            rtl_row(big("أيلول", size=38, color=MUTED),
                    bignum("2026", size=42, color=MUTED),
                    big("منقولة عن المركزي", size=38, color=MUTED), buff=0.26),
            5.2,
        )
        date_line.next_to(pct_lab, DOWN, buff=0.26)

        track = bar(5.1, 0.34, C.SLATE_LIGHT, opacity=0.95)
        track.next_to(date_line, DOWN, buff=0.42)
        fill = bar(5.1 * 0.94, 0.34, CORAL, opacity=1.0)
        fill.move_to(track.get_center()).align_to(track, RIGHT)
        tick = Line(UP * 0.34, DOWN * 0.34, color=CREAM, stroke_width=6)
        tick.move_to(fill.get_left())

        rest_lab = _fit_w(
            rtl_row(big("الباقي بالمصارف حوالي", size=38, color=CREAM),
                    bignum("%6", size=50, color=CREAM), buff=0.22),
            4.6,
        )
        rest_lab.next_to(track, DOWN, buff=0.38).align_to(track, RIGHT)

        halo = CH02_PLATES.glow_mob((251, 113, 133), width=8.6, alpha=72)
        halo.move_to(pct_lab.get_center()).shift(UP * 0.5)

        reasons = _fit_w(
            VGroup(
                big("لا يفرّق:", size=52, color=GOLD),
                rtl_row(big("تداول", size=52, color=CREAM),
                        bignum("/", size=48, color=MUTED),
                        big("اكتناز", size=52, color=CREAM), buff=0.24),
                big("ولا يقيس الدفع الإلكتروني", size=44, color=CORAL),
            ).arrange(DOWN, buff=0.34, aligned_edge=RIGHT),
            4.9,
        )
        reasons.to_edge(LEFT, buff=0.95).shift(DOWN * 0.62)
        reasons_pool = CH02_PLATES.glow_mob((10, 0, 28), width=6.6, alpha=150)
        reasons_pool.move_to(reasons.get_center())
        reasons = Group(reasons_pool, reasons)

        show(self, "S17", plate_mob, headline("الكاش خارج المصارف", size=58),
             [("أيلول", date_line, "rise"),
              ("حوالي", Group(halo, track, approx), "fade"),
              ("أربعة", pct, "pop"),
              ("وتسعين", fill, "growx"),
              ("العملة", Group(pct_lab, tick, rest_lab), "rise"),
              ("المصدرة", None, "none"), ("التداول", reasons, "rise")])
