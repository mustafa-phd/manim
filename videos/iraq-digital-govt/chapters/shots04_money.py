"""Chapter 4 (S21-S30) — word-cued money, tax, and market reality shots."""
import math

from manim import (DOWN, LEFT, ORIGIN, RIGHT, UP, Arrow, Circle,
                   DashedVMobject, Dot, Group, Line, Polygon, Rectangle, Scene,
                   VGroup)

from pipeline.arabic_text import pop_in, write_rtl
from pipeline.common import (CORAL, GOLD, SKY, TEAL, bar_chart_3d, deep_icon,
                    frame_3d_safe, headline, institutional_plaque_3d, pill,
                    radial_gauge_3d, rtl_row)
from components.shot_helpers import (CH02_PLATES, bar_rect as bar, path_mob,
                                     plaque, question_row, shot_big as big,
                                     shot_bignum as bignum,
                                     shot_counter as counter,
                                     show_shot as _show_shot, support_icon)
from pipeline.theme import C, ensure_contrast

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


def money(value, unit, color, size=76):
    return rtl_row(bignum(value, size=size, color=color),
                   big(unit, size=size - 18, color=color), buff=0.3)


def big_hamza(text, size, color):
    """Hamza nesting for إ/أ/ؤ/ئ/آ is handled at the root inside arabic_text.ar()."""
    return big(text, size=size, color=color)


# ------------------------------------------------------------------ S21


class S21TradeJump(Scene):
    """3D extruded comparison bars: $4B -> $5.5B -> $5.6B estimates with unit-error verdict."""
    def construct(self):
        columns = [
            ("4", 4.0, MUTED, False,
             rtl_row(big("تشرين الأول", size=46, color=CREAM),
                     bignum("2026", size=48, color=CREAM), buff=0.18),
             big("بلا سنة محددة", size=42, color=MUTED)),
            ("5.5", 5.5, CREAM, False,
             rtl_row(bignum("4", size=48, color=CREAM),
                     big("تشرين الثاني", size=46, color=CREAM), buff=0.18),
             rtl_row(big("عن", size=44, color=CREAM),
                     bignum("2025", size=48, color=CREAM), buff=0.16)),
            ("5.6", 5.6, GOLD, True,
             rtl_row(bignum("23", size=48, color=GOLD),
                     big("تشرين الثاني", size=46, color=GOLD), buff=0.18),
             big("بلا سنة مكررة", size=42, color=GOLD)),
        ]
        chart_3d = bar_chart_3d(
            [4.0, 5.5, 5.6],
            colors=[C.INDIGO_SOFT, C.MUTED, GOLD],
            max_value=5.6,
            bar_width=1.42,
            bar_depth=0.72,
            max_height=2.28,
            spacing=2.93,
            rtl=True,
            base_color=C.SURFACE,
            tilt_deg=(10, -8),
        )
        frame_3d_safe(chart_3d)
        chart_3d.move_to(ORIGIN).shift(UP * 0.45)

        baseline = bar(12.4, 0.07, CREAM, opacity=0.8)
        baseline.next_to(chart_3d.base, DOWN, buff=-0.04)

        steps = []
        for idx, (label, value, color, hero, date, qual) in enumerate(columns):
            col = chart_3d.bars[idx]
            val = counter(value, size=92, color=color,
                          decimals=0 if value == int(value) else 1)
            val.next_to(col, UP, buff=0.35)
            _fit_w(date, 3.9).next_to(baseline, DOWN, buff=0.45)
            date.shift(RIGHT * (col.get_center()[0] - date.get_center()[0]))
            _fit_w(qual, 3.9).next_to(date, DOWN, buff=0.28)
            qual.shift(RIGHT * (col.get_center()[0] - qual.get_center()[0]))

            extra = []
            if label == "4":
                val.shift(LEFT * 0.38)
                approx = big("حوالي", size=44, color=color)
                approx.next_to(val, RIGHT, buff=0.20).align_to(val, UP)
                extra.append(approx)
            if hero:
                halo = CH02_PLATES.glow_mob((240, 180, 41), width=5.4, alpha=115)
                halo.scale_to_fit_height(col.height + 1.7).move_to(col.get_center())
                extra.append(halo)
            steps += [(label, col, "growy"),
                      (label + "v", Group(val, date, qual, *extra), "count")]

        unit = _fit_w(
            rtl_row(big("التجارة الإلكترونية", size=54, color=CREAM),
                    big("مليار دولار", size=48, color=GOLD), buff=0.30),
            10.4,
        )
        unit.to_edge(UP, buff=0.32).shift(RIGHT * 0.65)
        verdict = _fit_w(
            rtl_row(big("خبر", size=46, color=CORAL),
                    bignum("21", size=50, color=CORAL),
                    big("بالدينار — خطأ وحدة", size=46, color=CORAL), buff=0.20),
            10.4,
        )
        verdict.to_edge(DOWN, buff=0.42)

        plate_mob = CH02_PLATES.ext_plate(
            "ch05_07/terminal_cranes.jpg", darken=0.34, tint=0.46,
            blur=7, focus=(0.5, 0.42), sat=0.9,
            scrims=(("top", 0.7, 0.4), ("bottom", 0.9, 0.5)),
        )
        steps += [("مليارات", Group(chart_3d.base, baseline, unit), "rise"),
                  ("اختلفت", verdict, "rise")]
        show(self, "S21", plate_mob, None, steps)


# ------------------------------------------------------------------ S21b


class S21bDinarConversion(Scene):
    """RTL unit conversion: 5.6B IQD / 1,310 = ~$4.3M with 3D central-bank rate plaque."""
    def construct(self):
        title = _fit_w(big("خطأ وحدة مرجّح", size=72, color=CORAL), 7.5)
        title.to_edge(UP, buff=0.48).shift(RIGHT * 0.4)

        dinar = _fit_w(
            rtl_row(bignum("5.6", size=150, color=CORAL),
                    big("مليار دينار", size=62, color=CORAL), buff=0.30),
            4.35,
        )
        rate = rtl_row(bignum("÷", size=84, color=CREAM),
                       bignum("1,310", size=96, color=GOLD), buff=0.18)
        arrow = Arrow(
            RIGHT * 0.55, LEFT * 0.65, color=GOLD, stroke_width=10, buff=0,
            max_tip_length_to_length_ratio=0.38,
        )
        result = _fit_w(
            VGroup(
                rtl_row(big("حوالي", size=48, color=GOLD),
                        bignum("4.3", size=170, color=GOLD), buff=0.26),
                big("مليون دولار", size=62, color=GOLD),
            ).arrange(DOWN, buff=0.24),
            3.9,
        )
        equation = _fit_w(rtl_row(dinar, rate, arrow, result, buff=0.42), 12.4)
        equation.move_to(ORIGIN).shift(UP * 0.72 + RIGHT * 0.15)
        halo = CH02_PLATES.glow_mob((240, 180, 41), width=5.2, alpha=85)
        halo.move_to(result.get_center())

        foot = institutional_plaque_3d(
            title="سعر المركزي 2025",
            subtitle="1,310 دينار للدولار",
            icon_name="currency-exchange",
            width=5.8,
            height=1.65,
            depth=0.24,
            accent=TEAL,
            body_color=C.SURFACE_DEEP,
            title_size=40,
            subtitle_size=38,
            tilt_deg=(8, -8),
        )
        frame_3d_safe(foot)
        foot.to_edge(DOWN, buff=0.48).shift(RIGHT * 0.3)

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


def _notification_card(width=3.08, height=3.72, band_h=0.62):
    """High-contrast notification card with top alert header and bell icon."""
    card = Rectangle(
        width=width, height=height,
        fill_color=C.CREAM, fill_opacity=0.98,
        stroke_color=C.DANGER, stroke_width=6,
    )
    band = Rectangle(
        width=width - 0.03, height=band_h,
        fill_color=C.DANGER, fill_opacity=0.97, stroke_width=0,
    )
    band.align_to(card, UP).shift(DOWN * 0.015)
    bell = support_icon("bell-fill", C.CREAM, band_h - 0.18)
    bell.move_to(band.get_center()).align_to(band, RIGHT).shift(LEFT * 0.28)
    label = big("تنبيه", size=40, color=C.CREAM)
    label.next_to(bell, LEFT, buff=0.20)
    return Group(card, band, bell, label)


class S23AppTaxLaw(Scene):
    """Real phone notification card paired with 3D constitutional no-tax-without-law plaque."""
    def construct(self):
        tilt = -0.16
        danger_on_cream = ensure_contrast(C.DANGER, C.CREAM)
        danger_on_dark = ensure_contrast(C.DANGER_LIGHT, C.SURFACE_DEEP)
        ink_on_cream = ensure_contrast(C.AMBER_DARK, C.CREAM)

        card = _notification_card()
        card.move_to(ORIGIN).shift(LEFT * 1.65 + UP * 0.18)
        center = card.get_center()
        halo = CH02_PLATES.glow_mob((251, 113, 133), width=6.6, alpha=70)
        halo.move_to(center)

        tax_lab = _fit_w(big("ضرائب التطبيقات", size=62, color=ink_on_cream), 2.88)
        tax_sub = _fit_w(big("دعم مباشر", size=58, color=danger_on_cream), 2.5)
        divider = Line(LEFT * 1.22, RIGHT * 1.22,
                       color=danger_on_cream, stroke_width=5, stroke_opacity=0.88)
        fee_lab = _fit_w(big("رسوم عالمية", size=60, color=ink_on_cream), 2.7)
        fee_note = _fit_w(big("منقول عنه", size=50, color=danger_on_cream), 2.5)

        content = Group(tax_lab, tax_sub, divider, fee_lab, fee_note).arrange(DOWN, buff=0.22)
        content.move_to(center).shift(DOWN * 0.22)
        note = Group(halo, card)
        note.rotate(tilt, about_point=center)
        content.rotate(tilt, about_point=center)
        note._from_shift = RIGHT * 1.6

        lab_r = Group(tax_lab, tax_sub)
        lab_l = Group(divider, fee_lab, fee_note)

        stamp = institutional_plaque_3d(
            title="لا فرض بلا قانون",
            subtitle="قاعدة دستورية",
            icon_name="bank2",
            width=4.35,
            height=1.95,
            depth=0.26,
            accent=danger_on_dark,
            body_color=C.SURFACE_DEEP,
            title_size=40,
            subtitle_size=38,
            tilt_deg=(10, -10),
        )
        frame_3d_safe(stamp)
        stamp.to_edge(RIGHT, buff=0.95).shift(DOWN * 0.35)

        plate_mob = CH02_PLATES.ext_plate(
            "ch08_10/phone_blank.jpg", darken=0.64, tint=0.3, sat=1.12,
            crop=(0.02, 0.16, 0.894, 0.814),
            scrims=(("bottom", 0.86, 0.44), ("top", 0.6, 0.34),
                    ("right", 0.5, 0.42), ("left", 0.45, 0.4)),
        )
        show(self, "S23", plate_mob, None,
             [("فرض", note, "from"),
              ("ضرائب", lab_r, "rise"), ("رسوم", lab_l, "rise"),
              ("بقانون", stamp, "stamp")])


# ------------------------------------------------------------------ S24


class S24SocialAds(Scene):
    """Empty desk & laptop hero: ad-spend outflow medallions streaming off-frame left."""
    def construct(self):
        ads = _fit_w(big_hamza("إعلانات", size=130, color=C.GOLD_LIGHT), 3.35)
        social = _fit_w(big("سوشال ميديا", size=62, color=CREAM), 3.1)
        rule = bar(2.9, 0.1, CORAL)
        right_col = Group(ads, social, rule).arrange(DOWN, buff=0.32)
        right_col.to_edge(RIGHT, buff=0.65).shift(UP * 0.85)
        halo = CH02_PLATES.glow_mob((255, 190, 110), width=7.6, alpha=72)
        halo.move_to(right_col.get_center())

        empty = _fit_w(
            VGroup(big("بلا مكاتب محلية", size=72, color=CORAL),
                   big("معلنة بالعراق", size=72, color=CORAL)).arrange(DOWN, buff=0.2),
            6.2,
        )
        empty.to_edge(LEFT, buff=0.65).to_edge(DOWN, buff=0.55)

        stream = Arrow(
            RIGHT * 3.15 + UP * 0.10, LEFT * 3.22 + DOWN * 1.16,
            color=CORAL, stroke_width=8, buff=0,
            max_tip_length_to_length_ratio=0.10,
        )
        stream_glow = Line(
            stream.get_start(), stream.get_end(),
            color=CORAL, stroke_width=26, stroke_opacity=0.22,
        )

        medallions = Group()
        for prop, r, icon_name, color in (
                (0.12, 0.62, "megaphone", GOLD),
                (0.42, 0.54, "play-circle-fill", CORAL),
                (0.72, 0.47, "chat-dots-fill", SKY)):
            med = Circle(radius=r, fill_color=C.SURFACE_DEEP,
                         fill_opacity=0.92, stroke_color=color, stroke_width=5)
            med.move_to(stream.point_from_proportion(prop)).shift(UP * 1.15)
            glyph = support_icon(icon_name, color, r * 1.15).move_to(med.get_center())
            medallions.add(Group(med, glyph))

        out_lab = _fit_w(big("أموالها لبرّا", size=46, color=C.GOLD_LIGHT), 3.4)
        out_lab.next_to(stream, DOWN, buff=0.35).shift(RIGHT * 1.55)
        outflow = Group(stream_glow, stream, medallions, out_lab)

        plate_mob = CH02_PLATES.ext_plate(
            "extra-sources/s24-empty-desk-commons-luca-bravo.jpg",
            darken=0.58, tint=0.14, focus=(0.42, 0.52), sat=1.14,
            scrims=(("right", 0.88, 0.52), ("bottom", 0.92, 0.62),
                    ("top", 0.55, 0.32), ("left", 0.85, 0.60)),
        )
        show(self, "S24", plate_mob, None,
             [("إعلانات", Group(halo, ads), "rise"),
              ("ميديا", Group(social, rule), "rise"),
              ("بلا", empty, "rise"), ("مكاتب", None, "none"),
              ("لبرّا", outflow, "pop")])
        _play_rehook_beat(self, "rehook.ch04_math_twist", "المفاجأة اللي تغيّر الحساب")


# ------------------------------------------------------------------ S25


class S25WhoPays(Scene):
    """Photographic dominoes falling right-to-left over Baghdad street."""
    def construct(self):
        def domino(rel, label, color, tilt, foc=(0.5, 0.45)):
            photo = CH02_PLATES.photo_obj(rel, width=3.5, ratio=1.2, rim=color,
                                          focus=foc, tilt=tilt, darken=1.0)
            lab = (big_hamza(label, 64, CREAM) if label.startswith("إ")
                   else big(label, size=64, color=CREAM))
            lab.next_to(photo, DOWN, buff=0.28).rotate(tilt * math.pi / 180)
            g = Group(photo, lab)
            g._from_rot = -tilt * math.pi / 180
            return g

        d1 = domino("delivery_boxes.jpg", "توصيل", CORAL, -7, (0.62, 0.55))
        d2 = domino("ch11_14/mutanabbi_market.jpg", "محل", GOLD, -5, (0.5, 0.42))
        d3 = domino("ch11_14/mutanabbi.jpg", "مواطن", TEAL, -3, (0.5, 0.45))
        row = Group(d3, d2, d1).arrange(RIGHT, buff=0.72)
        row.move_to(ORIGIN).shift(DOWN * 0.45)
        d2.shift(DOWN * 0.15)
        d3.shift(DOWN * 0.32)

        q = _fit_w(big("منو يدفع؟", size=104, color=CREAM), 6.4)
        q.to_edge(UP, buff=0.52).to_edge(RIGHT, buff=1.25)
        arrow = VGroup(*[
            Dot(ORIGIN, radius=0.09, color=GOLD) for _ in range(5)
        ]).arrange(LEFT, buff=1.05).next_to(row, UP, buff=0.22)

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


class S26MarketReality(Scene):
    """Dinar bundles at a real Kirkuk market (left) paired with 3D smartphone (right)."""
    def construct(self):
        phone_hw = CH02_PLATES.phone_obj(
            width=3.30,
            top=(20, 32, 68),
            bottom=(14, 6, 40),
            rim=(45, 212, 191),
            dots=False,
            tilt=3,
            screen_title=None,
            screen_subtitle=None,
        )
        phone_hw.to_edge(RIGHT, buff=1.55).shift(UP * 0.10)
        phone_halo = CH02_PLATES.glow_mob((45, 212, 191), width=5.6, alpha=95)
        phone_halo.move_to(phone_hw.get_center())
        phone = Group(phone_halo, phone_hw)

        paid_fg = ensure_contrast(C.DANGER_LIGHT, C.BG)
        paid = _fit_w(
            VGroup(big("الجباية", size=64, color=paid_fg),
                   big("شلون؟", size=64, color=paid_fg)).arrange(DOWN, buff=0.20),
            1.85,
        )
        paid.move_to(phone_hw.get_center()).rotate(0.052)

        cash_img = _cash_bundle_obj(width_units=4.85)
        cash_img.to_edge(LEFT, buff=1.15).shift(DOWN * 0.32)
        cash_halo = CH02_PLATES.glow_mob((240, 180, 41), width=6.2, alpha=90)
        cash_halo.move_to(cash_img.get_center())
        cash = Group(cash_halo, cash_img)
        cash._from_shift = RIGHT * 1.6

        seller = _fit_w(big("بائع سوشال ميديا", size=58, color=ensure_contrast(CREAM, C.BG)), 4.9)
        seller.next_to(cash_img, UP, buff=0.45)

        lab = _fit_w(big("كاش عند الباب", size=66, color=ensure_contrast(GOLD, C.BG)), 4.3)
        lab.next_to(cash_img, DOWN, buff=0.32)
        lab_glow = CH02_PLATES.glow_mob((240, 180, 41), width=5.6, alpha=84)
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


def _funnel_segment(x_right, x_left, h_right, h_left, opacity=0.92):
    """Native Manim gold dollar-funnel trapezoid segment (zero raw PIL)."""
    cy = -0.6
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
    mark = bignum("$", size=int(max(36, min(h_right, h_left) * 34)), color=C.AMBER_DARK)
    mark.set_opacity(0.35).move_to(body.get_center())
    return VGroup(body, sheen, mark)


class S29TheMath(Scene):
    """RTL gold dollar funnel: $5.6B through 10% margin and 15% tax gates to $84M / $168M."""
    def construct(self):
        seg1 = _funnel_segment(6.0, 1.9, 2.6, 1.55, opacity=0.92)
        seg2 = _funnel_segment(1.9, -2.0, 1.55, 0.8, opacity=0.84)
        seg3 = _funnel_segment(-2.0, -5.4, 0.8, 0.34, opacity=0.76)

        top = _fit_w(money("5.6", "مليار دولار", GOLD, size=84), 3.55)
        pl = plaque(top.width + 0.65, top.height + 0.5, color=GOLD)
        start_node = VGroup(pl, top).move_to(seg1.get_center()).shift(RIGHT * 0.6)

        def gate(seg_left_edge, height, color, label, pct, sub=None,
                 label_size=40, pct_size=54, sub_size=30, tag_shift=0.0, tag_buff=1.15):
            bar_m = bar(0.24, height, color, opacity=0.96)
            bar_m.move_to(seg_left_edge)
            lab = rtl_row(big(label, size=label_size, color=color),
                          bignum(pct, size=pct_size, color=color), buff=0.2)
            if sub is not None:
                lab = VGroup(lab, big(sub, size=sub_size, color=CREAM)).arrange(DOWN, buff=0.10)
            tag_pl = plaque(lab.width + 0.42, lab.height + 0.38, color=color)
            tag = VGroup(tag_pl, lab)
            tag.next_to(bar_m, UP, buff=tag_buff).shift(RIGHT * tag_shift)
            return Group(bar_m, tag)

        gate1 = gate(seg1.get_left(), 1.95, TEAL, "هامش", "%10",
                     label_size=38, pct_size=50, tag_shift=0.85, tag_buff=1.30)
        gate2 = gate(seg2.get_left(), 1.2, CORAL, "ضريبة شركات", "%15",
                     sub="افتراض عام", label_size=34, pct_size=46, sub_size=28,
                     tag_shift=0.12, tag_buff=1.68)

        result = _fit_w(
            rtl_row(counter(84, size=148, color=GOLD, decimals=0),
                    big("مليون دولار", size=54, color=GOLD), buff=0.26),
            3.42,
        )
        result.to_edge(LEFT, buff=0.52).shift(UP * 0.72)
        eq = bignum("=", size=82, color=CREAM).next_to(result, RIGHT, buff=0.26)
        halo = CH02_PLATES.glow_mob((240, 180, 41), width=4.6, alpha=110)
        halo.move_to(result.get_center())

        scen = _fit_w(big("سيناريو افتراضي", size=44, color=CREAM), 2.45)
        scen_pl = plaque(scen.width + 0.56, scen.height + 0.36, color=GOLD)
        scenario = Group(scen_pl, scen).next_to(seg3, DOWN, buff=0.45).align_to(seg3, LEFT)

        alt_arrow = Arrow(
            RIGHT * 0.35, LEFT * 0.45, color=TEAL, stroke_width=8, buff=0,
            max_tip_length_to_length_ratio=0.38,
        )
        alt_text = _fit_w(
            rtl_row(big("هامش", size=46, color=TEAL),
                    bignum("%20", size=54, color=TEAL),
                    alt_arrow,
                    bignum("168", size=66, color=GOLD),
                    big("مليون دولار", size=46, color=CREAM), buff=0.24),
            5.9,
        )
        alt_pl = plaque(alt_text.width + 0.70, alt_text.height + 0.52, color=TEAL)
        alt_card = Group(alt_pl, alt_text).to_edge(DOWN, buff=0.42).shift(LEFT * 0.45)

        plate_mob = CH02_PLATES.ext_plate(
            "kirkuk_bazaar.jpg", darken=0.38, tint=0.40,
            focus=(0.42, 0.55), blur=6, sat=1.02,
            crop=(0.0, 0.3, 1.0, 1.0),
            scrims=(("bottom", 0.9, 0.5), ("top", 0.8, 0.42)),
        )
        show(self, "S29", plate_mob, None,
             [("خمسة", Group(seg1, start_node), "pop"),
              ("هامش", Group(gate1, seg2), "rise"),
              ("ضريبة", Group(gate2, seg3), "rise"),
              ("الناتج", Group(halo, eq), "pop"),
              ("مليون", result, "count"),
              ("مليون", scenario, "pop"),
              ("عشرين", alt_card, "pop")])


# ------------------------------------------------------------------ S29b


class S29bImpossible840(Scene):
    """Impossible-ceiling scenario: $840M vs $1B track paired with 3D radial gauge."""
    def construct(self):
        title = _fit_w(big("فرض المستحيل", size=84, color=CORAL), 6.5)
        sub = _fit_w(big("كل المبيعات ربح صافي", size=46, color=CREAM), 8.5)
        hdr = Group(title, sub).arrange(DOWN, buff=0.22).to_edge(UP, buff=0.42)

        hero = _fit_w(
            rtl_row(counter(840, size=220, color=GOLD, decimals=0),
                    big("مليون دولار", size=66, color=GOLD), buff=0.34),
            7.2,
        )
        hero.move_to(ORIGIN).shift(LEFT * 1.2 + UP * 0.45)
        halo = CH02_PLATES.glow_mob((251, 113, 133), width=8.4, alpha=95)
        halo.move_to(hero.get_center())

        gauge = radial_gauge_3d(
            0.84,
            outer_radius=1.12,
            inner_radius=0.78,
            depth=0.28,
            color=GOLD,
            track_color=C.SURFACE_DEEP,
            center_label="84%",
            subtitle="من مليار",
            label_size=40,
            subtitle_size=38,
            tilt_deg=(14, -10),
        )
        frame_3d_safe(gauge)
        gauge.to_edge(RIGHT, buff=0.75).shift(UP * 0.38)

        track_w = 9.6
        track = bar(track_w, 0.72, C.SURFACE_DEEP, opacity=0.94)
        track.set_stroke(CREAM, width=3, opacity=0.7)
        track.next_to(hero, DOWN, buff=0.95).shift(RIGHT * 1.45)

        fill_w = track_w * 0.84
        fill = bar(fill_w, 0.72, GOLD, opacity=0.98)
        fill.move_to(track.get_center()).align_to(track, RIGHT)

        gap_w = track_w - fill_w
        gap_fill = bar(gap_w, 0.72, CORAL, opacity=0.08)
        gap_fill.move_to(track.get_center()).align_to(track, LEFT)
        gap_box = DashedVMobject(
            Rectangle(width=gap_w, height=0.72, fill_opacity=0,
                      stroke_color=CORAL, stroke_width=5),
            num_dashes=26,
        ).move_to(gap_fill.get_center())
        gap = Group(gap_fill, gap_box)

        gap_lab = rtl_row(big("أقل بـ", size=54, color=CORAL),
                          bignum("160", size=66, color=CORAL),
                          big("مليون", size=54, color=CORAL), buff=0.22)
        gap_lab.next_to(gap_fill, DOWN, buff=0.52)
        leader = Line(gap_fill.get_bottom() + DOWN * 0.08,
                      gap_lab.get_top() + UP * 0.08,
                      color=CORAL, stroke_width=4, stroke_opacity=0.6)

        boundary = Line(UP * 0.66, DOWN * 0.66, color=CREAM, stroke_width=8)
        boundary.move_to(track.get_left())
        billion_lab = rtl_row(bignum("1", size=52, color=CREAM),
                              big("مليار", size=46, color=CREAM), buff=0.18)
        billion_lab.next_to(boundary, LEFT, buff=0.28)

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


class S22OutsideTax(Scene):
    """Global night earth: outbound arcs from Iraq showing operations outside tax net."""
    def construct(self):
        plate_mob = CH02_PLATES.plate(
            "earth_night.jpg", darken=0.78, tint=0.2,
            focus=(0.52, 0.42), sat=1.2,
            scrims=(("bottom", 0.92, 0.55), ("top", 0.85, 0.42),
                    ("left", 0.65, 0.45)),
        )
        home = Dot(ORIGIN, radius=0.22, color=GOLD).shift(RIGHT * 0.5 + UP * 1.05)
        halo = CH02_PLATES.glow_mob((240, 180, 41), width=5.6, alpha=125)
        halo.move_to(home.get_center())

        arcs = VGroup()
        hx, hy = home.get_center()[0], home.get_center()[1]
        for end in ([-4.9, 1.9, 0], [-5.4, 0.2, 0], [-4.4, -1.5, 0]):
            pts = []
            for i in range(17):
                t = i / 16
                x = (1 - t) ** 2 * hx + 2 * (1 - t) * t * ((hx + end[0]) / 2) + t * t * end[0]
                y = (1 - t) ** 2 * hy + 2 * (1 - t) * t * ((hy + end[1]) / 2 + 1.15) + t * t * end[1]
                pts.append([x, y, 0])
            arcs.add(path_mob(pts, color=MUTED, width=4, glow_width=14),
                     Dot(end, radius=0.15, color=MUTED))

        abroad = VGroup(big("مراكز وتطبيقات", size=56, color=CREAM),
                        big("خارج العراق", size=52, color=CREAM)).arrange(DOWN, buff=0.22)
        abroad.to_edge(LEFT, buff=0.85).to_edge(DOWN, buff=0.65)

        tax = _fit_w(
            VGroup(big("أغلبها عملياً", size=58, color=CORAL),
                   big("خارج التحصيل", size=58, color=CORAL)).arrange(DOWN, buff=0.18),
            4.9,
        )
        tax.to_edge(RIGHT, buff=0.85).to_edge(DOWN, buff=0.72)

        show(self, "S22", plate_mob, headline("تشتغل من برّه", size=66),
             [("عملياتها", halo, "fade"), ("مراكز", home, "pulse"),
              ("خارج", arcs, "draw"), ("البلاد", abroad, "rise"),
              ("التحصيل", tax, "rise")])


# ------------------------------------------------------------------ S27


class S27SavingClaim(Scene):
    """Armoured vault door with $150M counter hero and single critical question."""
    def construct(self):
        cnt = _fit_w(counter(150, size=275, color=GOLD), 6.1)
        unit = big("مليون دولار", size=64, color=CREAM)
        col = Group(cnt, unit).arrange(DOWN, buff=0.45)
        col.to_edge(RIGHT, buff=0.85).shift(DOWN * 0.15)
        halo = CH02_PLATES.glow_mob((240, 180, 41), width=7.8, alpha=110)
        halo.move_to(col.get_center())

        question = _fit_w(
            question_row("توفير لو تخمين", size=72, color=CREAM, qcolor=CORAL),
            7.8,
        )
        question.to_edge(UP, buff=0.42).shift(RIGHT * 0.55)

        plate_mob = CH02_PLATES.ext_plate(
            "extra-sources/s27-vault-door-commons-joe-mabel.jpg",
            darken=0.66, tint=0.2, focus=(0.4, 0.5),
            zoom=1.12, sat=0.92, con=1.18, crop=(0.0, 0.0, 0.88, 1.0),
            scrims=(("right", 0.86, 0.6), ("bottom", 0.84, 0.44),
                    ("top", 0.66, 0.38), ("left", 0.45, 0.4)),
        )
        show(self, "S27", plate_mob, None,
             [("مية", halo, "fade"), ("وخمسين", cnt, "count"),
              ("مليون", unit, "rise"), ("توفير", question, "rise")])


# ------------------------------------------------------------------ S28


class S28SalesNotProfit(Scene):
    """Bank card on laptop full bleed, ≠ hero, and two glass plaques (sales vs net profit)."""
    def construct(self):
        sales_lab = _fit_w(
            VGroup(money("5.6", "مليار دولار", GOLD, size=62),
                   big("مبيعات — حجم سنة واحدة", size=44, color=CREAM)).arrange(DOWN, buff=0.22),
            5.0,
        )
        pl_r = plaque(5.6, 2.5, color=GOLD)
        sales_card = VGroup(pl_r, sales_lab)
        sales_card.to_edge(RIGHT, buff=0.65).to_edge(DOWN, buff=0.55)

        badge_tx = _fit_w(big("افتراض للمقارنة", size=36, color=C.CREAM), 2.6)
        badge = pill(badge_tx, CORAL, pad_x=0.42, pad_y=0.18,
                     fill=CORAL, opacity=0.97, stroke_width=0)
        badge.next_to(sales_card, UP, buff=-0.28)
        sales = Group(sales_card, badge)

        profit_lab = _fit_w(
            VGroup(big("الربح الصافي بعد الكلف", size=42, color=CREAM),
                   big("عليه الضريبة فقط", size=44, color=TEAL)).arrange(DOWN, buff=0.2),
            5.0,
        )
        pl_l = plaque(5.6, 2.5, color=TEAL)
        profit = VGroup(pl_l, profit_lab)
        profit.to_edge(LEFT, buff=0.65).align_to(sales_card, DOWN)

        neq = bignum("≠", size=210, color=CORAL).move_to(ORIGIN).shift(UP * 0.45)
        halo = CH02_PLATES.glow_mob((251, 113, 133), width=6.2, alpha=110)
        halo.move_to(neq.get_center())

        plate_mob = CH02_PLATES.ext_plate(
            "card_laptop.jpg", darken=0.62, tint=0.28,
            focus=(0.45, 0.5), sat=1.14,
            scrims=(("bottom", 0.88, 0.48), ("top", 0.76, 0.42)),
        )
        show(self, "S28", plate_mob, headline("مبيعات مو أرباح", size=72),
             [("خمسة", sales, "rise"), ("مو", halo, "fade"),
              ("أرباح", neq, "pop"), ("صافي", profit, "rise")])
