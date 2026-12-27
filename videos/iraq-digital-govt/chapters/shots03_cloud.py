"""Chapter 3 (S18-S20 + S19b Google/Commerce) — word-cued cloud & sovereignty shots (2D HUD via register_fixed_hud)."""
from manim import (DOWN, LEFT, ORIGIN, RIGHT, UP, Arrow, Dot, Group, Line,
                   ThreeDScene, VGroup)

from chapters._helpers import (CH02_PLATES, fit_width as _fit_w,
                               iraq_map_mob, show_cued as show)
from pipeline.common import (CORAL, GOLD, TEAL, building_tower_3d, clamp_safe,
                    frame_3d_safe, qmark, rtl_row)
from components.shot_helpers import (SMPTE_TOP_BUFF,
                                     clamp_container,
                                     question_row, shot_big as big,
                                     shot_bignum as bignum, support_icon)
from components.tokens import C

CREAM = C.CREAM


class S18CloudPromise(ThreeDScene):
    """Server corridor hero: single question, glowing Iraq map, and 3D warning plaque."""
    def construct(self):
        try:
            iraq = iraq_map_mob(height=3.35)
        except FileNotFoundError:
            iraq = building_tower_3d(
                floors=1,
                width=1.65,
                depth=1.15,
                floor_height=0.72,
                accent=TEAL,
                body_color=C.TEAL_DEEP,
                icon_name="cloud-check-fill",
                tilt_deg=(10, -14),
            )
            frame_3d_safe(iraq)
            iraq.scale_to_fit_height(3.05)
        inside = _fit_w(big("داخل العراق", size=56, color=GOLD), 3.8)
        right_col = Group(iraq, inside).arrange(DOWN, buff=0.35)

        question = _fit_w(
            question_row("وين تنحفظ البيانات", size=64, color=CREAM, qcolor=GOLD),
            5.6,
        )
        cloud_lab = _fit_w(big("سحابة وطنية", size=70, color=TEAL), 5.4)
        shield = _fit_w(
            rtl_row(
                support_icon("shield-exclamation", CORAL, 0.56),
                big("بلا قانون حماية", size=48, color=CORAL),
                buff=0.22,
            ),
            5.4,
        )
        left_col = Group(question, cloud_lab, shield).arrange(DOWN, buff=0.52)

        layout = Group(left_col, right_col).arrange(RIGHT, buff=0.85).move_to(ORIGIN)
        clamp_container(layout)
        halo = CH02_PLATES.glow_mob((45, 212, 191), width=6.4, alpha=95)
        halo.move_to(iraq.get_center())

        cloud_pool = Group()
        for _ in range(2):
            _pool = CH02_PLATES.glow_mob((7, 2, 24), width=8.2, alpha=228)
            _pool.scale_to_fit_height(2.8).move_to(cloud_lab.get_center())
            cloud_pool.add(_pool)

        plate_mob = CH02_PLATES.ext_plate(
            "s18_iraqi_cloud_promise.jpg", darken=0.40, tint=0.30,
            focus=(0.55, 0.5), sat=1.12, crop=(0.16, 0.0, 1.0, 1.0),
            scrims=(("left", 0.88, 0.56), ("bottom", 0.88, 0.46),
                    ("top", 0.72, 0.38)),
        )
        show(self, "S18", plate_mob, None,
             [("توطين", Group(halo, cloud_pool), "fade"),
              ("البيانات", question, "rise"),
              ("داخل", iraq, "draw"), ("البلد", inside, "rise"),
              ("سحابة", cloud_lab, "rise"), ("حماية", shield, "pop")])


class S19CloudExists(ThreeDScene):
    """Split 4K server corridor: existing 2023 3D tower vs 2026 3D memo plaque."""
    def construct(self):
        plate_mob = CH02_PLATES.split_rel(
            "s19_national_cloud_2023.jpg", "s19_datacenter_transfer_2025.jpg",
            darken=0.42, tint=0.26, seam=0.5,
            rfocus=(0.52, 0.5), lfocus=(0.55, 0.5), rsat=1.12, lsat=1.14,
            scrims=(("top", 0.78, 0.42), ("bottom", 0.92, 0.50)),
        )

        def side(year, label, sub, color):
            items = [bignum(year, size=86, color=color),
                     big(label, size=46, color=CREAM)]
            if sub:
                items.append(big(sub, size=40, color=color))
            return _fit_w(VGroup(*items).arrange(DOWN, buff=0.08), 4.4)

        y23 = side("2023", "مركز قائم", None, TEAL)
        y25 = side("2026", "مذكرة تعاون", None, GOLD)

        med23 = building_tower_3d(
            floors=2,
            width=1.35,
            depth=0.95,
            floor_height=0.46,
            accent=TEAL,
            body_color=C.TEAL_DEEP,
            icon_name="cloud-check-fill",
            tilt_deg=(10, -14),
        )
        frame_3d_safe(med23)
        med23.scale_to_fit_height(1.70)

        med25 = support_icon("file-earmark-text-fill", GOLD, 1.48)

        col23 = Group(med23, y23).arrange(DOWN, buff=0.32)
        col25 = Group(med25, y25).arrange(DOWN, buff=0.32)
        cols = Group(col25, col23).arrange(RIGHT, buff=2.1, aligned_edge=DOWN).move_to(ORIGIN).shift(DOWN * 0.35)
        clamp_container(cols, max_width=10.4, max_height=4.3)

        halo23 = CH02_PLATES.glow_mob((45, 212, 191), width=6.0, alpha=78).move_to(y23.get_center())
        halo25 = CH02_PLATES.glow_mob((240, 180, 41), width=6.0, alpha=78).move_to(y25.get_center())

        arrow_shaft = Arrow(
            med23.get_left() + LEFT * 0.18, med25.get_right() + RIGHT * 0.18,
            color=GOLD, stroke_width=12, buff=0,
            max_tip_length_to_length_ratio=0.22,
        )
        dots = VGroup(*[
            Dot(arrow_shaft.point_from_proportion(p), radius=0.085, color=TEAL)
            for p in (0.05, 0.38, 0.70)
        ])
        arrow = VGroup(arrow_shaft, dots)

        cloud_glyph = support_icon("cloud-fill", TEAL, 0.96)
        cloud_glyph.next_to(arrow_shaft, UP, buff=0.22)
        cloud_q = qmark(size=72, color=GOLD).move_to(cloud_glyph.get_center())
        cloud = Group(cloud_glyph, cloud_q)
        cloud_name = _fit_w(big("سحابة وطنية", size=44, color=CREAM), 3.4)
        cloud_name.next_to(cloud_glyph, UP, buff=0.14)
        clamp_safe(cloud_name)

        show(self, "S19", plate_mob, None,
             [("انفتح", halo23, "fade"),
              ("وعشرين", Group(y23, med23), "pop"),
              ("مذكرة", halo25, "fade"),
              ("وطنية", Group(y25, med25), "pop"),
              ("وطنيةr", Group(arrow, cloud, cloud_name), "draw")])


class S19bGoogleCommerce(ThreeDScene):
    """RTL 3D timeline over server corridor: Dec 13 meeting vs Dec 14 Commerce signing."""
    def construct(self):
        plate_mob = CH02_PLATES.ext_plate(
            "s19b_cloud_timeline_infrastructure.jpg", darken=0.4, tint=0.46,
            focus=(0.5, 0.45), sat=1.14,
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.52)),
        )

        def node(day, icon_name, color, title, sub):
            ic = support_icon(icon_name, color, 1.05)
            body = _fit_w(
                VGroup(
                    big(title, size=50, color=color),
                    big(sub, size=40, color=CREAM),
                ).arrange(DOWN, buff=0.10),
                4.3,
            )
            card = Group(ic, body).arrange(DOWN, buff=0.22)
            date = rtl_row(bignum(day, size=82, color=color),
                           big("كانون الأول", size=38, color=CREAM), buff=0.22)
            col = Group(date, card).arrange(DOWN, buff=0.30)
            return col, date, card

        meet_col, meet_date, meet_card = node(
            "13", "people-fill", TEAL,
            "كوكل وكوميرس", "تهيئة مذكرة",
        )
        sign_col, sign_date, sign_card = node(
            "14", "file-earmark-check-fill", GOLD,
            "كوميرس فقط", "مذكرة تعاون",
        )

        year = bignum("2026", size=44, color=GOLD).to_edge(UP, buff=SMPTE_TOP_BUFF + 0.06)
        clamp_safe(year)

        cards_row = Group(sign_col, meet_col).arrange(RIGHT, buff=1.15).next_to(year, DOWN, buff=0.22)
        clamp_container(cards_row, max_width=10.2)

        meet_halo = CH02_PLATES.glow_mob((45, 212, 191), width=5.2, alpha=80).move_to(meet_card.get_center())
        sign_halo = CH02_PLATES.glow_mob((240, 180, 41), width=5.2, alpha=80).move_to(sign_card.get_center())
        meet_hdr = Group(meet_halo, meet_date)
        sign_hdr = Group(sign_halo, sign_date)

        arrow_start = meet_card.get_left() + LEFT * 0.16
        arrow_end = sign_card.get_right() + RIGHT * 0.16
        shaft_glow = Line(arrow_start, arrow_end, color=GOLD, stroke_width=28, stroke_opacity=0.2)
        shaft = Arrow(
            arrow_start, arrow_end, color=GOLD, stroke_width=10, buff=0,
            max_tip_length_to_length_ratio=0.22,
        )
        path = VGroup(shaft_glow, shaft)

        verdict = _fit_w(
            rtl_row(big("مذكرة", size=52, color=GOLD),
                    bignum("≠", size=64, color=CORAL),
                    big("مركز مشتغل", size=52, color=CREAM), buff=0.26),
            8.2,
        )
        verdict.next_to(cards_row, DOWN, buff=0.30)
        if verdict.get_bottom()[1] < -2.45:
            verdict.to_edge(DOWN, buff=1.48)
        clamp_container(verdict, max_width=10.2)

        show(self, "S19b", plate_mob, None,
             [("اجتمع", Group(meet_hdr, year), "pop"),
              ("كوكل", meet_card, "pop"),
              ("كوميرس", path, "draw"),
              ("مذكرة", meet_card, "pulse"),
              ("وقّعت", Group(sign_hdr, sign_card), "pop"),
              ("استعداد", sign_card, "pulse"),
              ("مشتغل", verdict, "pop"),
              ("ملزماً", verdict, "pulse")])


class S20CloudQuestion(ThreeDScene):
    """RTL decision fork from 2023 3D national center tower over Baghdad night plate."""
    def construct(self):
        plate_mob = CH02_PLATES.ext_plate(
            "s20_cloud_parallel_or_continue.jpg", darken=0.42, tint=0.34,
            focus=(0.38, 0.58), sat=1.14, blur=2, zoom=1.18,
            scrims=(("right", 0.86, 0.55), ("left", 0.86, 0.58),
                    ("top", 0.84, 0.44), ("bottom", 0.92, 0.50)),
        )
        source = _fit_w(
            rtl_row(big("مركز", size=52, color=CREAM),
                    bignum("2023", size=62, color=GOLD), buff=0.24),
            6.2,
        )
        source.to_edge(UP, buff=SMPTE_TOP_BUFF + 0.06).shift(RIGHT * 0.35)
        clamp_safe(source)

        tower = building_tower_3d(
            floors=2,
            width=1.40,
            depth=1.00,
            floor_height=0.52,
            accent=TEAL,
            body_color=C.TEAL_DEEP,
            icon_name="cloud-fill",
            tilt_deg=(10, -14),
        )
        frame_3d_safe(tower)
        tower.scale_to_fit_height(2.25)

        opt_up = _fit_w(big("يكمّل الموجود؟", size=76, color=C.TEAL_LIGHT), 4.9)
        opt_dn = _fit_w(big("خط ثاني بصفّه؟", size=76, color=GOLD), 4.9)
        opts = Group(opt_up, opt_dn).arrange(DOWN, buff=0.85)

        mid_row = Group(opts, tower).arrange(RIGHT, buff=1.85).next_to(source, DOWN, buff=0.38)
        clamp_container(mid_row)

        halo = CH02_PLATES.glow_mob((45, 212, 191), width=5.6, alpha=92)
        halo.move_to(tower.get_center())
        cloud_q = qmark(size=96, color=GOLD).move_to(tower.get_center()).shift(UP * 0.08)
        node = Group(halo, tower, cloud_q)

        arr_up = Arrow(
            tower.get_left() + UP * 0.35 + LEFT * 0.12,
            opt_up.get_right() + RIGHT * 0.20,
            color=TEAL, stroke_width=9, buff=0,
            max_tip_length_to_length_ratio=0.16,
        )
        arr_dn = Arrow(
            tower.get_left() + DOWN * 0.35 + LEFT * 0.12,
            opt_dn.get_right() + RIGHT * 0.20,
            color=GOLD, stroke_width=9, buff=0,
            max_tip_length_to_length_ratio=0.16,
        )

        closing = _fit_w(big("بأي كلفة؟", size=56, color=CREAM), 6.2)
        closing.next_to(mid_row, DOWN, buff=0.38)
        clamp_container(closing, max_width=10.4)

        source_pool = CH02_PLATES.glow_mob((8, 2, 26), width=8.2, alpha=168)
        source_pool.scale_to_fit_height(2.1).move_to(source.get_center())
        opt_pool = CH02_PLATES.glow_mob((8, 2, 26), width=7.2, alpha=182)
        opt_pool.scale_to_fit_height(4.2).move_to(opts.get_center())
        closing_pool = CH02_PLATES.glow_mob((8, 2, 26), width=9.0, alpha=176)
        closing_pool.scale_to_fit_height(1.9).move_to(closing.get_center())

        show(self, "S20", plate_mob, None,
             [("الموجود", node, "pop"),
              ("تكملون", node, "pulse"),
              ("موجودr", Group(source_pool, source), "rise"),
              ("يكمّلها", arr_up, "draw"),
              ("يكمّلهاr", Group(opt_pool, opt_up), "rise"),
              ("خط ثاني بصفّه؟", arr_dn, "draw"),
              ("خط ثاني بصفّه؟r", Group(closing_pool, opt_dn), "rise"),
              ("يملك", closing, "pop")])
