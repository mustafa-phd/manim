"""Chapter 3 (S18-S20 + S19b Google/Commerce) — radical rebuild 2026-12-19. S19 rebuilt as a
server corridor that IS the timeline; S18/S20 passing, hero colour
unified. No section chip, logo top-left, cue words in cues-ch02_04.md.
"""

from manim import DOWN, Dot, Group, Line, Polygon, Scene, VGroup

from common import (CORAL, GOLD, TEAL, building_tower_3d, frame_3d_safe,
                    institutional_plaque_3d, qmark, rtl_row)
from components.shot_helpers import (CH02_PLATES, iraq_map_mob, path_mob,
                                     question_row, shot_big as big,
                                     shot_bignum as bignum, show_shot as show,
                                     support_icon)
from theme import C

CREAM = C.CREAM


class S18CloudPromise(Scene):
    """Server corridor hero: single question, glowing Iraq map, and 3D warning plaque."""
    def construct(self):
        halo = CH02_PLATES.glow_mob((45, 212, 191), width=7.6, alpha=95)
        halo.move_to([3.9, 0.1, 0])
        try:
            iraq = iraq_map_mob(height=3.75)
        except FileNotFoundError:
            iraq = building_tower_3d(
                floors=5,
                width=1.65,
                depth=1.15,
                floor_height=0.38,
                accent=TEAL,
                body_color=C.TEAL_DEEP,
                icon_name="cloud-check-fill",
                tilt_deg=(10, -14),
            )
            frame_3d_safe(iraq)
            iraq.scale_to_fit_height(3.25)
        iraq.move_to([4.2, 0.6, 0])
        inside = big("داخل العراق", size=62, color=GOLD)
        inside.move_to([4.2, -2.5, 0])
        question = question_row("البيانات وين تنحفظ", size=70, color=CREAM,
                                qcolor=GOLD)
        if question.width > 6.9:
            question.scale(6.9 / question.width)
        question.move_to([-3.0, 1.85, 0])
        cloud_lab = big("سحابة وطنية", size=76, color=TEAL)
        if cloud_lab.width > 6.4:
            cloud_lab.scale(6.4 / cloud_lab.width)
        cloud_lab.move_to([-3.0, 0.45, 0])
        cloud_pool = Group()
        for _ in range(2):
            _pool = CH02_PLATES.glow_mob((7, 2, 24), width=9.6, alpha=228)
            _pool.scale_to_fit_height(3.1)
            _pool.move_to([-3.0, 0.45, 0])
            cloud_pool.add(_pool)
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
        shield.move_to([-3.0, -1.25, 0])
        plate_mob = CH02_PLATES.ext_plate("s18_iraqi_cloud_promise.jpg", darken=0.58, tint=0.3,
                              focus=(0.55, 0.5), sat=1.16,
                              crop=(0.16, 0.0, 1.0, 1.0),
                              scrims=(("left", 0.84, 0.56), ("bottom", 0.84, 0.44),
                                      ("top", 0.66, 0.36)))
        show(self, "S18", plate_mob, None,
             [("توطين", Group(halo, cloud_pool), "fade"),
              ("البيانات", question, "rise"),
              ("داخل", iraq, "draw"), ("البلد", inside, "rise"),
              ("سحابة", cloud_lab, "rise"), ("حماية", shield, "pop")])

class S19CloudExists(Scene):
    """Split 4K server corridor: existing 2023 3D tower vs 2026 3D memo plaque."""
    def construct(self):
        plate_mob = CH02_PLATES.split_rel(
            "s19_national_cloud_2023.jpg", "s19_datacenter_transfer_2025.jpg", darken=0.74,
            tint=0.20, seam=0.5, rfocus=(0.52, 0.5), lfocus=(0.55, 0.5),
            rsat=1.14, lsat=1.18,
            scrims=(("top", 0.62, 0.36), ("bottom", 0.92, 0.50)))
        def side(year, label, sub, color, x):
            items = [bignum(year, size=104, color=color),
                     big(label, size=54, color=CREAM)]
            if sub:
                items.append(big(sub, size=42, color=color))
            mob = VGroup(*items).arrange(DOWN, buff=0.10)
            if mob.width > 5.6:
                mob.scale(5.6 / mob.width)
            # helium13-auditfix: raised so the dot of «آب» stands
            # clear above the photo's blue barrier stripe (it
            # crossed the dot); both sides keep one baseline.
            mob.move_to([x, -1.78, 0])
            return mob
        y23 = side("2023", "مركز قائم", "آب", TEAL, 3.55)
        y25 = side("2026", "استعداد ومذكرة", "كانون الأول", GOLD, -3.55)
        # True-3D status monuments: standing 3D datacenter tower (right)
        # vs 3D memo plaque (left) -- built and working vs paper and preparation.
        med23 = building_tower_3d(
            floors=4,
            width=1.45,
            depth=1.05,
            floor_height=0.34,
            accent=TEAL,
            body_color=C.TEAL_DEEP,
            icon_name="cloud-check-fill",
            tilt_deg=(10, -14),
        )
        frame_3d_safe(med23)
        med23.scale_to_fit_height(2.15).move_to([3.55, 1.05, 0])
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
        med25.move_to([-3.55, 1.05, 0])
        halo23 = CH02_PLATES.glow_mob((45, 212, 191), width=7.2, alpha=78)
        halo23.move_to([3.55, -1.9, 0])
        halo25 = CH02_PLATES.glow_mob((240, 180, 41), width=7.2, alpha=78)
        halo25.move_to([-3.55, -1.9, 0])
        shaft = Line([1.25, 0.15, 0], [-0.85, 0.15, 0], color=GOLD,
                     stroke_width=14)
        head = Polygon([-0.85, 0.48, 0], [-0.85, -0.18, 0],
                       [-1.42, 0.15, 0], fill_color=GOLD,
                       fill_opacity=1, stroke_width=0)
        dots = VGroup(*[Dot([x, 0.15, 0], radius=0.09, color=TEAL)
                        for x in (1.25, 0.3, -0.6)])
        cloud_glyph = support_icon("cloud-fill", TEAL, 1.5)
        cloud_glyph.move_to([0, 1.55, 0])
        cloud_q = qmark(size=100, color=GOLD)
        cloud_q.move_to([0, 1.52, 0])
        cloud = Group(cloud_glyph, cloud_q)
        cloud_name = big("سحابة وطنية", size=52, color=CREAM)
        if cloud_name.width > 3.6:
            cloud_name.scale(3.6 / cloud_name.width)
        cloud_name.move_to([0, 2.82, 0])
        arrow = VGroup(shaft, head, dots)
        show(self, "S19", plate_mob, None,
             [("انفتح", halo23, "fade"),
              ("وعشرين", Group(y23, med23), "pop"),
              ("مذكرة", halo25, "fade"),
              ("وطنية", Group(y25, med25), "pop"),
              ("وطنيةr", Group(arrow, cloud, cloud_name), "draw")])


class S19bGoogleCommerce(Scene):
    """RTL 3D timeline over server corridor: Dec 13 meeting vs Dec 14 Commerce signing."""
    def construct(self):
        plate_mob = CH02_PLATES.ext_plate("s19b_cloud_timeline_infrastructure.jpg", darken=0.4, tint=0.46,
                              focus=(0.5, 0.45), sat=1.14,
                              scrims=(("top", 0.92, 0.44),
                                      ("bottom", 0.92, 0.52)))
        def node(x, day, icon_name, color, title, sub):
            date = rtl_row(bignum(day, size=88, color=color),
                           big("كانون الأول", size=40, color=CREAM),
                           buff=0.24)
            date.move_to([x, 2.25, 0])
            halo = CH02_PLATES.glow_mob((45, 212, 191) if color == TEAL else (240, 180, 41),
                         width=5.8, alpha=80)
            halo.move_to([x, 0.15, 0])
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
                tilt_deg=(10, -10 if x > 0 else 10),
            )
            frame_3d_safe(card)
            card.move_to([x, 0.15, 0])
            return Group(halo, date), card
        meet_hdr, meet_card = node(
            3.75, "13", "people-fill", TEAL,
            "غوغل وكوميرس", "تهيئة مذكرة")
        sign_hdr, sign_card = node(
            -3.75, "14", "file-earmark-check-fill", GOLD,
            "كوميرس فقط", "مذكرة تعاون")
        # RTL path between the two days, arrow pointing left (later)
        shaft = Line([1.35, 0.15, 0], [-0.95, 0.15, 0], color=GOLD,
                     stroke_width=10, stroke_opacity=0.95)
        shaft_glow = Line([1.35, 0.15, 0], [-0.95, 0.15, 0], color=GOLD,
                          stroke_width=32, stroke_opacity=0.2)
        tip = Polygon([-0.95, 0.42, 0], [-0.95, -0.12, 0],
                      [-1.48, 0.15, 0], fill_color=GOLD,
                      fill_opacity=1, stroke_width=0)
        path = VGroup(shaft_glow, shaft, tip)
        verdict = rtl_row(big("مذكرة واستعداد", size=54, color=GOLD),
                          bignum("≠", size=74, color=CORAL),
                          big("مركز مشتغل", size=54, color=CREAM),
                          buff=0.32)
        if verdict.width > 8.6:
            verdict.scale(8.6 / verdict.width)
        verdict.move_to([0, -2.65, 0])
        year = bignum("2026", size=46, color=GOLD)
        year.move_to([0, 3.35, 0])
        show(self, "S19b", plate_mob, None,
             [("اجتمع", Group(meet_hdr, year), "pop"),
              ("غوغل", meet_card, "pop"),
              ("كوميرس", path, "draw"),
              ("مذكرة", None, "none"),
              ("وقّعت", Group(sign_hdr, sign_card), "pop"),
              ("استعداد", None, "none"),
              ("مشتغل", verdict, "pop"),
              ("ملزماً", None, "none")])


class S20CloudQuestion(Scene):
    """RTL decision fork from 2023 3D national center tower over Baghdad night plate."""
    def construct(self):
        plate_mob = CH02_PLATES.ext_plate("s20_cloud_parallel_or_continue.jpg",
                              darken=0.60, tint=0.34,
                              focus=(0.38, 0.58), sat=1.18, blur=2,
                              zoom=1.18,
                              scrims=(("right", 0.82, 0.55),
                                      ("left", 0.82, 0.58),
                                      ("top", 0.80, 0.44),
                                      ("bottom", 0.90, 0.50)))
        source = rtl_row(big("مركز موجود من", size=58, color=CREAM),
                         bignum("2023", size=68, color=GOLD), buff=0.3)
        source.move_to([1.15, 3.12, 0])
        halo = CH02_PLATES.glow_mob((45, 212, 191), width=6.4, alpha=92)
        halo.move_to([3.85, 0.05, 0])
        tower = building_tower_3d(
            floors=4,
            width=1.45,
            depth=1.05,
            floor_height=0.34,
            accent=TEAL,
            body_color=C.TEAL_DEEP,
            icon_name="cloud-fill",
            tilt_deg=(10, -14),
        )
        frame_3d_safe(tower)
        tower.scale_to_fit_height(2.45).move_to([3.85, 0.05, 0])
        cloud_q = qmark(size=108, color=GOLD)
        cloud_q.move_to([3.85, 0.15, 0])
        node = Group(halo, tower, cloud_q)
        # diverging paths from the node to each option (RTL: leftwards)
        path_up = path_mob([[2.75, 0.45, 0], [1.2, 1.05, 0],
                            [-0.02, 1.38, 0]], color=TEAL, width=9,
                           glow_width=30)
        tip_up = Polygon([-0.02, 1.62, 0], [-0.02, 1.14, 0],
                         [-0.58, 1.38, 0], fill_color=TEAL,
                         fill_opacity=1, stroke_width=0)
        path_dn = path_mob([[2.75, -0.35, 0], [1.2, -0.85, 0],
                            [-0.02, -1.12, 0]], color=GOLD, width=9,
                           glow_width=30)
        tip_dn = Polygon([-0.02, -0.88, 0], [-0.02, -1.36, 0],
                         [-0.58, -1.12, 0], fill_color=GOLD,
                         fill_opacity=1, stroke_width=0)
        opt_up = big("يكمّل الموجود؟", size=86, color=C.TEAL_LIGHT)
        if opt_up.width > 5.3:
            opt_up.scale(5.3 / opt_up.width)
        opt_up.move_to([-3.75, 1.42, 0])
        opt_dn = big("خط ثاني بصفّه؟", size=86, color=GOLD)
        if opt_dn.width > 5.3:
            opt_dn.scale(5.3 / opt_dn.width)
        opt_dn.move_to([-3.75, -1.08, 0])
        closing = big("بأي كلفة؟ ومنو يملكها؟", size=56, color=CREAM)
        if closing.width > 8.6:
            closing.scale(8.6 / closing.width)
        closing.move_to([0.35, -2.92, 0])
        source_pool = CH02_PLATES.glow_mob((8, 2, 26), width=8.6, alpha=168)
        source_pool.scale_to_fit_height(2.3)
        source_pool.move_to([1.15, 3.12, 0])
        opt_pool = CH02_PLATES.glow_mob((8, 2, 26), width=7.8, alpha=182)
        opt_pool.scale_to_fit_height(4.9)
        opt_pool.move_to([-3.75, 0.17, 0])
        closing_pool = CH02_PLATES.glow_mob((8, 2, 26), width=9.8, alpha=176)
        closing_pool.scale_to_fit_height(2.1)
        closing_pool.move_to([0.35, -2.92, 0])
        show(self, "S20", plate_mob, None,
             [("الموجود", node, "pop"),
              ("تكملون", None, "none"),
              ("موجودr", Group(source_pool, source), "rise"),
              ("يكمّلها", Group(path_up, tip_up), "draw"),
              ("يكمّلهاr", Group(opt_pool, opt_up), "rise"),
              ("خط ثاني بصفّه؟", Group(path_dn, tip_dn), "draw"),
              ("خط ثاني بصفّه؟r", Group(closing_pool, opt_dn), "rise"),
              ("يملك", closing, "pop")])

