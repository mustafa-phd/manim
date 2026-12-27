"""Chapter 3 (S18-S20 + S19b Google/Commerce) — word-cued cloud & sovereignty shots."""
from manim import (DOWN, LEFT, RIGHT, UP, Arrow, Dot, Group, Line,
                   Scene, VGroup)

from pipeline.common import (CORAL, GOLD, TEAL, building_tower_3d, frame_3d_safe,
                    institutional_plaque_3d, qmark, rtl_row)
from components.shot_helpers import (CH02_PLATES, iraq_map_mob, question_row,
                                     shot_big as big, shot_bignum as bignum,
                                     show_shot as _show_shot, support_icon)
from pipeline.theme import C

CREAM = C.CREAM


def show(scene, shot_id, plate_mob, head, steps):
    _show_shot(scene, shot_id, plate_mob, head, steps)
    if getattr(scene, "animate_mode", False) and hasattr(scene, "register_fixed_hud"):
        scene.register_fixed_hud(*[m for m in (plate_mob, head) if m is not None])


def _fit_w(mob, max_w):
    if mob.width > max_w:
        mob.scale_to_fit_width(max_w)
    return mob


class S18CloudPromise(Scene):
    """Server corridor hero: single question, glowing Iraq map, and 3D warning plaque."""
    def construct(self):
        try:
            iraq = iraq_map_mob(height=3.75)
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
            iraq.scale_to_fit_height(3.25)
        iraq.to_edge(RIGHT, buff=0.95).shift(UP * 0.55)
        halo = CH02_PLATES.glow_mob((45, 212, 191), width=7.6, alpha=95)
        halo.move_to(iraq.get_center()).shift(DOWN * 0.45)
        inside = big("داخل العراق", size=62, color=GOLD)
        inside.next_to(iraq, DOWN, buff=0.45)

        question = _fit_w(
            question_row("البيانات وين تنحفظ", size=70, color=CREAM, qcolor=GOLD),
            6.9,
        )
        cloud_lab = _fit_w(big("سحابة وطنية", size=76, color=TEAL), 6.4)
        shield = institutional_plaque_3d(
            title="بلا قانون حماية عام",
            icon_name="shield-exclamation",
            width=5.4,
            height=1.25,
            depth=0.24,
            accent=CORAL,
            body_color=C.SURFACE_DEEP,
            title_size=40,
            tilt_deg=(8, 10),
        )
        frame_3d_safe(shield)
        left_col = Group(question, cloud_lab, shield).arrange(DOWN, buff=0.55)
        left_col.to_edge(LEFT, buff=0.75).shift(UP * 0.25)

        cloud_pool = Group()
        for _ in range(2):
            _pool = CH02_PLATES.glow_mob((7, 2, 24), width=9.6, alpha=228)
            _pool.scale_to_fit_height(3.1).move_to(cloud_lab.get_center())
            cloud_pool.add(_pool)

        plate_mob = CH02_PLATES.ext_plate(
            "s18_iraqi_cloud_promise.jpg", darken=0.58, tint=0.3,
            focus=(0.55, 0.5), sat=1.16, crop=(0.16, 0.0, 1.0, 1.0),
            scrims=(("left", 0.84, 0.56), ("bottom", 0.84, 0.44),
                    ("top", 0.66, 0.36)),
        )
        show(self, "S18", plate_mob, None,
             [("توطين", Group(halo, cloud_pool), "fade"),
              ("البيانات", question, "rise"),
              ("داخل", iraq, "draw"), ("البلد", inside, "rise"),
              ("سحابة", cloud_lab, "rise"), ("حماية", shield, "pop")])


class S19CloudExists(Scene):
    """Split 4K server corridor: existing 2023 3D tower vs 2026 3D memo plaque."""
    def construct(self):
        plate_mob = CH02_PLATES.split_rel(
            "s19_national_cloud_2023.jpg", "s19_datacenter_transfer_2025.jpg",
            darken=0.74, tint=0.20, seam=0.5,
            rfocus=(0.52, 0.5), lfocus=(0.55, 0.5), rsat=1.14, lsat=1.18,
            scrims=(("top", 0.62, 0.36), ("bottom", 0.92, 0.50)),
        )

        def side(year, label, sub, color):
            items = [bignum(year, size=104, color=color),
                     big(label, size=54, color=CREAM)]
            if sub:
                items.append(big(sub, size=42, color=color))
            return _fit_w(VGroup(*items).arrange(DOWN, buff=0.10), 5.6)

        y23 = side("2023", "مركز قائم", "آب", TEAL)
        y25 = side("2026", "استعداد ومذكرة", "كانون الأول", GOLD)

        med23 = building_tower_3d(
            floors=2,
            width=1.45,
            depth=1.05,
            floor_height=0.52,
            accent=TEAL,
            body_color=C.TEAL_DEEP,
            icon_name="cloud-check-fill",
            tilt_deg=(10, -14),
        )
        frame_3d_safe(med23)
        med23.scale_to_fit_height(2.15).to_edge(RIGHT, buff=1.95).shift(UP * 1.05)

        med25 = institutional_plaque_3d(
            title="مذكرة تعاون",
            subtitle="تحضير واستعداد",
            icon_name="file-earmark-text-fill",
            width=3.65,
            height=1.95,
            depth=0.30,
            accent=GOLD,
            body_color=C.AMBER_DARK,
            title_size=40,
            subtitle_size=38,
            tilt_deg=(10, 12),
        )
        frame_3d_safe(med25)
        med25.to_edge(LEFT, buff=1.15).align_to(med23, DOWN)

        y23.next_to(med23, DOWN, buff=0.72)
        y25.next_to(med25, DOWN, buff=0.72)
        y25.align_to(y23, UP)

        halo23 = CH02_PLATES.glow_mob((45, 212, 191), width=7.2, alpha=78).move_to(y23.get_center())
        halo25 = CH02_PLATES.glow_mob((240, 180, 41), width=7.2, alpha=78).move_to(y25.get_center())

        arrow_shaft = Arrow(
            RIGHT * 1.25 + UP * 0.15, LEFT * 1.42 + UP * 0.15,
            color=GOLD, stroke_width=13, buff=0,
            max_tip_length_to_length_ratio=0.22,
        )
        dots = VGroup(*[
            Dot(arrow_shaft.point_from_proportion(p), radius=0.09, color=TEAL)
            for p in (0.05, 0.38, 0.70)
        ])
        arrow = VGroup(arrow_shaft, dots)

        cloud_glyph = support_icon("cloud-fill", TEAL, 1.5)
        cloud_glyph.next_to(arrow_shaft, UP, buff=0.55)
        cloud_q = qmark(size=100, color=GOLD).move_to(cloud_glyph.get_center())
        cloud = Group(cloud_glyph, cloud_q)
        cloud_name = _fit_w(big("سحابة وطنية", size=52, color=CREAM), 3.6)
        cloud_name.next_to(cloud_glyph, UP, buff=0.28)

        show(self, "S19", plate_mob, None,
             [("انفتح", halo23, "fade"),
              ("وعشرين", Group(y23, med23), "pop"),
              ("مذكرة", halo25, "fade"),
              ("وطنية", Group(y25, med25), "pop"),
              ("وطنيةr", Group(arrow, cloud, cloud_name), "draw")])


class S19bGoogleCommerce(Scene):
    """RTL 3D timeline over server corridor: Dec 13 meeting vs Dec 14 Commerce signing."""
    def construct(self):
        plate_mob = CH02_PLATES.ext_plate(
            "s19b_cloud_timeline_infrastructure.jpg", darken=0.4, tint=0.46,
            focus=(0.5, 0.45), sat=1.14,
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.52)),
        )

        def node(edge, day, icon_name, color, title, sub, tilt_y):
            card = institutional_plaque_3d(
                title=title,
                subtitle=sub,
                icon_name=icon_name,
                width=4.45,
                height=2.15,
                depth=0.28,
                accent=color,
                body_color=C.SURFACE_DEEP,
                title_size=42,
                subtitle_size=38,
                tilt_deg=(10, tilt_y),
            )
            frame_3d_safe(card)
            card.to_edge(edge, buff=0.95).shift(UP * 0.15)
            date = rtl_row(bignum(day, size=88, color=color),
                           big("كانون الأول", size=40, color=CREAM), buff=0.24)
            date.next_to(card, UP, buff=0.55)
            halo = CH02_PLATES.glow_mob(
                (45, 212, 191) if color == TEAL else (240, 180, 41),
                width=5.8, alpha=80,
            ).move_to(card.get_center())
            return Group(halo, date), card

        meet_hdr, meet_card = node(
            RIGHT, "13", "people-fill", TEAL,
            "كوكل وكوميرس", "تهيئة مذكرة", -10,
        )
        sign_hdr, sign_card = node(
            LEFT, "14", "file-earmark-check-fill", GOLD,
            "كوميرس فقط", "مذكرة تعاون", 10,
        )

        arrow_start = meet_card.get_left() + LEFT * 0.18
        arrow_end = sign_card.get_right() + RIGHT * 0.18
        shaft_glow = Line(arrow_start, arrow_end, color=GOLD, stroke_width=32, stroke_opacity=0.2)
        shaft = Arrow(
            arrow_start, arrow_end, color=GOLD, stroke_width=10, buff=0,
            max_tip_length_to_length_ratio=0.22,
        )
        path = VGroup(shaft_glow, shaft)

        verdict = _fit_w(
            rtl_row(big("مذكرة واستعداد", size=54, color=GOLD),
                    bignum("≠", size=74, color=CORAL),
                    big("مركز مشتغل", size=54, color=CREAM), buff=0.32),
            8.6,
        )
        verdict.to_edge(DOWN, buff=0.55)
        year = bignum("2026", size=46, color=GOLD).to_edge(UP, buff=0.32)

        show(self, "S19b", plate_mob, None,
             [("اجتمع", Group(meet_hdr, year), "pop"),
              ("كوكل", meet_card, "pop"),
              ("كوميرس", path, "draw"),
              ("مذكرة", None, "none"),
              ("وقّعت", Group(sign_hdr, sign_card), "pop"),
              ("استعداد", None, "none"),
              ("مشتغل", verdict, "pop"),
              ("ملزماً", None, "none")])


class S20CloudQuestion(Scene):
    """RTL decision fork from 2023 3D national center tower over Baghdad night plate."""
    def construct(self):
        plate_mob = CH02_PLATES.ext_plate(
            "s20_cloud_parallel_or_continue.jpg", darken=0.60, tint=0.34,
            focus=(0.38, 0.58), sat=1.18, blur=2, zoom=1.18,
            scrims=(("right", 0.82, 0.55), ("left", 0.82, 0.58),
                    ("top", 0.80, 0.44), ("bottom", 0.90, 0.50)),
        )
        source = rtl_row(big("مركز موجود من", size=58, color=CREAM),
                         bignum("2023", size=68, color=GOLD), buff=0.3)
        source.to_edge(UP, buff=0.45).shift(RIGHT * 1.15)

        tower = building_tower_3d(
            floors=2,
            width=1.45,
            depth=1.05,
            floor_height=0.56,
            accent=TEAL,
            body_color=C.TEAL_DEEP,
            icon_name="cloud-fill",
            tilt_deg=(10, -14),
        )
        frame_3d_safe(tower)
        tower.scale_to_fit_height(2.45).to_edge(RIGHT, buff=1.65)
        halo = CH02_PLATES.glow_mob((45, 212, 191), width=6.4, alpha=92)
        halo.move_to(tower.get_center())
        cloud_q = qmark(size=108, color=GOLD).move_to(tower.get_center()).shift(UP * 0.1)
        node = Group(halo, tower, cloud_q)

        opt_up = _fit_w(big("يكمّل الموجود؟", size=86, color=C.TEAL_LIGHT), 5.3)
        opt_dn = _fit_w(big("خط ثاني بصفّه؟", size=86, color=GOLD), 5.3)
        opts = Group(opt_up, opt_dn).arrange(DOWN, buff=1.15)
        opts.to_edge(LEFT, buff=0.85).shift(UP * 0.15)

        arr_up = Arrow(
            tower.get_left() + UP * 0.4 + LEFT * 0.12,
            opt_up.get_right() + RIGHT * 0.22,
            color=TEAL, stroke_width=9, buff=0,
            max_tip_length_to_length_ratio=0.16,
        )
        arr_dn = Arrow(
            tower.get_left() + DOWN * 0.4 + LEFT * 0.12,
            opt_dn.get_right() + RIGHT * 0.22,
            color=GOLD, stroke_width=9, buff=0,
            max_tip_length_to_length_ratio=0.16,
        )

        closing = _fit_w(big("بأي كلفة؟ ومنو يملكها؟", size=56, color=CREAM), 8.6)
        closing.to_edge(DOWN, buff=0.52).shift(RIGHT * 0.35)

        source_pool = CH02_PLATES.glow_mob((8, 2, 26), width=8.6, alpha=168)
        source_pool.scale_to_fit_height(2.3).move_to(source.get_center())
        opt_pool = CH02_PLATES.glow_mob((8, 2, 26), width=7.8, alpha=182)
        opt_pool.scale_to_fit_height(4.9).move_to(opts.get_center())
        closing_pool = CH02_PLATES.glow_mob((8, 2, 26), width=9.8, alpha=176)
        closing_pool.scale_to_fit_height(2.1).move_to(closing.get_center())

        show(self, "S20", plate_mob, None,
             [("الموجود", node, "pop"),
              ("تكملون", None, "none"),
              ("موجودr", Group(source_pool, source), "rise"),
              ("يكمّلها", arr_up, "draw"),
              ("يكمّلهاr", Group(opt_pool, opt_up), "rise"),
              ("خط ثاني بصفّه؟", arr_dn, "draw"),
              ("خط ثاني بصفّه؟r", Group(closing_pool, opt_dn), "rise"),
              ("يملك", closing, "pop")])
