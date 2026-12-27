"""Chapter 8 (S54-S65) — ministry structure & institutional transfer choreography."""
from functools import partial
import math

from manim import (DOWN, LEFT, RIGHT, UP, Arc, Arrow, Circle, DashedVMobject,
                   Dot, Group, Line, MoveAlongPath, Scene, VGroup)

from chapters._helpers import (CAPTION_SAFE_BOTTOM_BUFF,
                               cine_graph_hud as cine)
from pipeline.common import (CORAL, GOLD, SKY, TEAL, VIOLET, building_tower_3d,
                             clamp_safe, divider, fit, frame_3d_safe, headline,
                             icon, institutional_plaque_3d, load_icon,
                             orbital_network_3d, rtl_row)
from components.shot_helpers import (ch08_plate as plate,
                                     count_motion, decree_chip, disc_node,
                                     head_q,
                                     play_rehook_beat as _play_rehook_beat,
                                     pulse, shot_big as big,
                                     shot_counter as counter)
from pipeline.realmedia import bg, card, glow
from components.tokens import C, HEADLINE_MAX_WIDTH

CREAM = C.CREAM
A = "ch08_10/"

play_rehook_beat = partial(
    _play_rehook_beat,
    cue_key="rehook.ch08_turning_point",
    text="نقطة التحوّل بالقصة",
    accent=GOLD,
    icon_name="lightning-charge-fill",
    bottom_buff=1.55,
)


class S54NotFromZero(Scene):
    """Three separate 3D institutional plaques (5 bodies, 7 fields, 1 company) + clean direct decree note."""
    def construct(self):
        p = plate("baghdad_nasa.jpg", darken=0.52, tint=0.40)
        halo = glow((240, 180, 41), width=9.5, alpha=110)

        five = institutional_plaque_3d(
            title="جهات منقولة",
            value_text="5",
            icon_name="building",
            width=3.20,
            height=2.65,
            depth=0.32,
            accent=SKY,
            body_color=C.SURFACE,
            title_size=40,
            value_size=82,
            tilt_deg=(9, -10),
        )
        seven = institutional_plaque_3d(
            title="مجالات عمل",
            value_text="7",
            icon_name="diagram-3-fill",
            width=3.20,
            height=2.65,
            depth=0.32,
            accent=TEAL,
            body_color=C.SURFACE,
            title_size=40,
            value_size=82,
            tilt_deg=(9, 0),
        )
        company = institutional_plaque_3d(
            title="شركة قائمة",
            value_text="؟",
            icon_name="question-circle-fill",
            width=3.20,
            height=2.65,
            depth=0.32,
            accent=CORAL,
            body_color=C.SURFACE,
            title_size=40,
            value_size=82,
            tilt_deg=(9, 10),
        )
        triad = rtl_row(five, seven, company, buff=0.32)
        fit(triad, HEADLINE_MAX_WIDTH)
        frame_3d_safe(triad)

        decree = decree_chip(size=40, num_size=56)
        letter = big("كتاب الأمانة العامة", size=42, color=SKY)
        bottom_row = Group(decree, letter).arrange(RIGHT, buff=1.10)
        fit(bottom_row, HEADLINE_MAX_WIDTH)

        layout = Group(triad, bottom_row).arrange(DOWN, buff=0.34)
        if layout.height > 4.60:
            layout.scale_to_fit_height(4.60)
        layout.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF)
        clamp_safe(layout)
        halo.move_to(triad.get_center())

        cine(self, p, headline("مو من الصفر", size=68),
             [halo, five, seven, company, decree, letter])


class S55SevenDirectorates(Scene):
    """Seven work fields in three spoken groups (box-free direct text) beside a 3D orbital hub."""
    def construct(self):
        p = plate("s55_seven_directorates_org.jpg", darken=0.36, tint=0.58)
        hero = orbital_network_3d(
            "7 مجالات",
            ["فلوس", "تقنية", "حماية"],
            orbit_radius=1.45,
            center_radius=0.50,
            node_radius=0.24,
            center_icon="landmark",
            node_icons=["coins", "microchip", "shield-halved"],
            ring_tilt_deg=24.0,
            label_size=38,
        )
        frame_3d_safe(hero)
        hero.scale_to_fit_width(3.15)

        groups = [
            ("فلوس وخدمات", "اقتصاد رقمي · مدفوعات · حوكمة", TEAL),
            ("تقنية", "ذكاء اصطناعي · ابتكار", SKY),
            ("حماية", "أمن سيبراني · بيانات", CORAL),
        ]
        rows = []
        for gname, fields_line, col in groups:
            glab = big(gname, size=44, color=GOLD)
            flab = fit(big(fields_line, size=40, color=col), 6.8)
            rows.append(Group(glab, flab).arrange(DOWN, buff=0.10, aligned_edge=RIGHT))

        rows_col = Group(*rows).arrange(DOWN, buff=0.28, aligned_edge=RIGHT)
        main_row = Group(rows_col, hero).arrange(RIGHT, buff=0.55)
        fit(main_row, HEADLINE_MAX_WIDTH)
        note = fit(big("مو أسماء رسمية", size=44, color=GOLD), 6.4)
        layout = Group(main_row, note).arrange(DOWN, buff=0.28)
        if layout.height > 4.60:
            layout.scale_to_fit_height(4.60)
        layout.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF)
        clamp_safe(layout)

        def go(scene):
            pulse(*rows)(scene)
            play_rehook_beat(scene, cue_key="rehook.ch08_turning_point")

        cine(self, p, headline("مجالات العمل", size=68),
             [hero, *rows, note], motion=go)


class S56TheCompany(Scene):
    """Company building card on the right; box-free transfer questions on the left."""
    def construct(self):
        p = bg("baghdad_clean.jpg", darken=0.16, tint=0.66,
               scrims=(("top", 0.92, 0.42), ("bottom", 0.92, 0.52)))
        hero = card(A + "office_night_fix.jpg", width=4.8, ratio=0.60,
                    darken=0.98, tint=0.05)
        name = fit(
            VGroup(
                big("الشركة العامة", size=54, color=CREAM),
                big("للأنظمة الإلكترونية", size=54, color=GOLD),
            ).arrange(DOWN, buff=0.10),
            4.9,
        )
        status = fit(big("تابعة للصناعة والمعادن", size=44, color=TEAL), 4.9)
        right_col = Group(hero, name, status).arrange(DOWN, buff=0.22)

        tower_3d = building_tower_3d(
            floors=4, width=0.95, depth=0.75, floor_height=0.24,
            accent=GOLD, icon_name="building", tilt_deg=(12, -16),
        )
        frame_3d_safe(tower_3d)
        tower_3d.scale_to_fit_height(1.50)
        arrow = Arrow(RIGHT * 0.72, LEFT * 0.72, color=GOLD,
                      stroke_width=8, buff=0,
                      max_tip_length_to_length_ratio=0.30)
        mid_col = Group(arrow, tower_3d).arrange(DOWN, buff=0.45)

        qhead = rtl_row(
            load_icon("diagram-3-fill", pack="bootstrap", color=CORAL, height=0.52),
            big("شنو ينتقل؟", size=58, color=CREAM),
            buff=0.22,
        )
        chips = [big(text, size=50, color=GOLD) for text in ("بملاكاتها؟", "بأصولها؟", "بمقراتها؟")]
        chips_col = Group(*chips).arrange(DOWN, buff=0.24, aligned_edge=RIGHT)
        verdict = fit(big("أكو نقل مقرر أصلاً؟", size=52, color=CORAL), 5.0)
        left_col = Group(qhead, chips_col, verdict).arrange(DOWN, buff=0.26, aligned_edge=RIGHT)

        layout = Group(left_col, mid_col, right_col).arrange(RIGHT, buff=0.42)
        fit(layout, HEADLINE_MAX_WIDTH)
        if layout.height > 4.70:
            layout.scale_to_fit_height(4.70)
        layout.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF + 0.25)
        clamp_safe(layout)
        cine(self, p, None,
             [hero, name, status, tower_3d, arrow, qhead, *chips, verdict],
             motion=pulse(*chips))


class S57StaffWithoutAssets(Scene):
    """Unknown-share dashed ring with ؟ hub flanked by box-free side labels."""
    def construct(self):
        p = bg(A + "dawn_baghdad.jpg", darken=0.52, tint=0.32,
               scrims=(("top", 0.85, 0.42), ("bottom", 0.88, 0.50),
                       ("left", 0.62, 0.44), ("right", 0.62, 0.44)))
        halo = glow((237, 230, 214), width=6.2, alpha=85)
        ring_bg = Circle(radius=1.65, stroke_color=C.BG,
                         stroke_width=40, stroke_opacity=0.55,
                         fill_opacity=0)

        def half_arc(angle, color):
            arc = Arc(radius=1.65, start_angle=math.pi / 2,
                      angle=angle, color=color, stroke_width=34)
            return DashedVMobject(arc, num_dashes=12, dashed_ratio=0.62)

        right_arc = half_arc(-math.pi, C.PAPER)
        left_arc = half_arc(math.pi, C.SLATE_LIGHT)
        hub = Group(
            Circle(radius=1.02, fill_color=C.BG, fill_opacity=0.88,
                   stroke_color=C.PAPER, stroke_width=5),
            big("؟", size=136, color=CREAM),
        )
        ring_grp = Group(halo, ring_bg, left_arc, right_arc, hub)

        def side_col(top_text, top_color, bot_text, bot_color):
            top = big(top_text, size=68, color=top_color)
            rule = divider(color=C.PAPER, width=2.8, stroke_width=3, opacity=0.50)
            bot = big(bot_text, size=62, color=bot_color)
            return VGroup(top, rule, bot).arrange(DOWN, buff=0.28)

        moved_col = side_col("ينتقل", GOLD, "الكل", GOLD)
        rest_col = side_col("يبقى؟", CORAL, "جزء منها؟", CORAL)
        main_row = Group(rest_col, ring_grp, moved_col).arrange(RIGHT, buff=0.55)
        fit(main_row, HEADLINE_MAX_WIDTH)
        if main_row.height > 4.55:
            main_row.scale_to_fit_height(4.55)
        main_row.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF)
        clamp_safe(main_row)

        def go(scene):
            centre = hub.get_center()
            scene.play(right_arc.animate.rotate(-0.22, about_point=centre), run_time=0.6)
            scene.play(right_arc.animate.rotate(0.22, about_point=centre), run_time=0.6)
            scene.play(hub.animate.scale(1.12), run_time=0.4)
            scene.play(hub.animate.scale(1 / 1.12), run_time=0.4)

        cine(self, p, head_q("شگد ينتقل؟", size=68),
             [halo, ring_bg, left_arc, right_arc, hub, moved_col, rest_col],
             motion=go)


class S59WhereFrom(Scene):
    """Three box-free source lanes converging through one vertical bus into the ministry hub."""
    def construct(self):
        p = plate("ch11_14/baghdad_skyline.jpg", darken=0.48, tint=0.38)
        lanes = [
            ("المكتب الحكومي", [("التحول", TEAL), ("الذكاء", VIOLET), ("الأمن", CORAL)]),
            ("الأمن القومي", [("بيانات جغرافية", SKY)]),
            ("التعليم العالي", [("هيئة البحث", GOLD)]),
        ]
        lane_rows = []
        lane_item_groups = []
        for src, items in lanes:
            src_lab = fit(big(src, size=42, color=GOLD), 3.1)
            item_mobs = [big(lab, size=42, color=col) for lab, col in items]
            item_row = Group(*item_mobs).arrange(LEFT, buff=0.40)
            lane_item_groups.append(item_row)
            lane_rows.append(Group(item_row, src_lab).arrange(RIGHT, buff=0.42))

        lanes_col = Group(*lane_rows).arrange(DOWN, buff=0.62, aligned_edge=RIGHT)
        hub = Group(
            glow((240, 180, 41), width=3.8, alpha=140),
            Circle(radius=0.82, fill_color=C.BG, fill_opacity=0.90,
                   stroke_color=GOLD, stroke_width=6),
            icon("building-fill", GOLD, 0.90),
        )
        hub_lab = big("الوزارة", size=50, color=GOLD)
        hub_col = Group(hub, hub_lab).arrange(DOWN, buff=0.20)
        feed = Arrow(RIGHT * 0.65, LEFT * 0.65, color=GOLD,
                     stroke_width=9, buff=0,
                     max_tip_length_to_length_ratio=0.42)

        diagram = Group(hub_col, feed, lanes_col).arrange(RIGHT, buff=0.36)
        fit(diagram, HEADLINE_MAX_WIDTH)
        if diagram.height > 4.55:
            diagram.scale_to_fit_height(4.55)
        diagram.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF)
        clamp_safe(diagram)

        bus_x = feed.get_right()[0] + 0.08
        top_y = lane_rows[0].get_center()[1]
        bot_y = lane_rows[-1].get_center()[1]
        bus = Line([bus_x, top_y, 0], [bus_x, bot_y, 0], color=GOLD,
                   stroke_width=5, stroke_opacity=0.55)
        connectors = VGroup(bus)
        for row, igrp in zip(lane_rows, lane_item_groups):
            y = row.get_center()[1]
            left_x = igrp.get_left()[0] - 0.14
            if left_x - bus_x > 0.08:
                connectors.add(Line([left_x, y, 0], [bus_x, y, 0],
                                    color=GOLD, stroke_width=5, stroke_opacity=0.55))

        def go(scene):
            scene.play(hub.animate.scale(1.14), run_time=0.4)
            scene.play(hub.animate.scale(1 / 1.14), run_time=0.4)

        cine(self, p, head_q("منين إجت؟", size=68),
             [*lane_rows, connectors, feed, hub, hub_lab], motion=go)


class S60BuiltOnTransferred(Scene):
    """Box-free transferred AI directorate vs innovation field converging on ؟."""
    def construct(self):
        p = plate("servers_corridor.jpg", darken=0.42, tint=0.40)

        def hero(color, icon_name, name, sub, sub_color):
            disc = Group(
                glow((240, 180, 41), width=4.4, alpha=110),
                Circle(radius=1.32, fill_color=C.BG, fill_opacity=0.84,
                       stroke_color=color, stroke_width=7),
                icon(icon_name, color, 1.56),
            )
            lab = fit(big(name, size=48, color=CREAM), 4.2)
            sub_lab = fit(big(sub, size=40, color=sub_color), 4.0)
            return Group(disc, lab, sub_lab).arrange(DOWN, buff=0.20)

        right = hero(VIOLET, "cpu-fill", "مديرية الذكاء", "جهة منقولة", TEAL)
        left = hero(GOLD, "lightbulb-fill", "مجال الابتكار", "مجال عمل", GOLD)
        q = Group(
            glow((240, 180, 41), width=2.8, alpha=150),
            Circle(radius=0.68, fill_color=C.BG, fill_opacity=0.90,
                   stroke_color=CORAL, stroke_width=6),
            big("؟", size=84, color=CORAL),
        )
        example = big("مثال افتراضي", size=40, color=CORAL)
        merged = big("دمج بعضها", size=46, color=GOLD)
        center_col = Group(example, q, merged).arrange(DOWN, buff=0.32)

        arr_r = Arrow(RIGHT * 0.50, LEFT * 0.50, color=VIOLET,
                      stroke_width=10, buff=0, max_tip_length_to_length_ratio=0.34)
        arr_l = Arrow(LEFT * 0.50, RIGHT * 0.50, color=GOLD,
                      stroke_width=10, buff=0, max_tip_length_to_length_ratio=0.34)
        layout = Group(left, arr_l, center_col, arr_r, right).arrange(RIGHT, buff=0.24)
        fit(layout, HEADLINE_MAX_WIDTH)
        if layout.height > 4.55:
            layout.scale_to_fit_height(4.55)
        layout.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF)
        clamp_safe(layout)
        arr_r.align_to(q, DOWN).shift(UP * (q.height / 2 - arr_r.height / 2))
        arr_l.align_to(q, DOWN).shift(UP * (q.height / 2 - arr_l.height / 2))
        arrows = Group(arr_r, arr_l)

        def go(scene):
            scene.play(q.animate.scale(1.16), run_time=0.45)
            scene.play(q.animate.scale(1 / 1.16), run_time=0.45)

        cine(self, p, head_q("دائرة وحدها لو مدموج؟", size=66),
             [right, left, arrows, q, example, merged], motion=go)


class S61ToolsExisted(Scene):
    """One gold dome arc over five discs gathered under one roof."""
    def construct(self):
        p = plate("bridge_night.jpg", darken=0.80, tint=0.28)
        roof_word = big("سقف واحد", size=58, color=GOLD)
        dome = Arc(radius=3.9, start_angle=0.60, angle=1.94, color=GOLD,
                   stroke_width=8, stroke_opacity=0.95).scale([1.59, 1, 1])
        items = [
            ("التحول", TEAL, "globe2"),
            ("الذكاء", VIOLET, "cpu-fill"),
            ("الأمن", CORAL, "shield-lock-fill"),
            ("البيانات", SKY, "database-fill"),
            ("البحث", GOLD, "mortarboard-fill"),
        ]
        nodes = [disc_node(lab, col, [0, 0, 0], ic, size=38, r=0.8, icon_h=0.95)
                 for lab, col, ic in items]
        nodes_row = Group(*reversed(nodes)).arrange(RIGHT, buff=0.48)
        layout = Group(roof_word, dome, nodes_row).arrange(DOWN, buff=0.24)
        fit(layout, HEADLINE_MAX_WIDTH)
        if layout.height > 4.55:
            layout.scale_to_fit_height(4.55)
        layout.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF)
        clamp_safe(layout)
        cine(self, p, headline("موجودة قبل الوزارة", size=66),
             [roof_word, dome, *nodes], motion=pulse(*nodes))


class S62NameShrunk(Scene):
    """Voted full ministry name vs shortened official website name as 3D plaques."""
    def construct(self):
        p = plate("s62_ministry_name_shrunk.jpg", darken=0.42, tint=0.46)
        voted_lab = big("تصويت البرلمان", size=44, color=GOLD)
        voted = institutional_plaque_3d(
            title="الاقتصاد الرقمي والحوكمة",
            subtitle="والعلوم والتكنولوجيا",
            icon_name="landmark",
            width=9.2,
            height=1.70,
            depth=0.30,
            accent=GOLD,
            body_color=C.SURFACE,
            title_size=44,
            subtitle_size=40,
            tilt_deg=(7, -6),
        )
        frame_3d_safe(voted)
        arrow = load_icon("arrow-down", pack="bootstrap", color=CORAL, height=0.56)
        site_lab = big("الموقع الرسمي", size=44, color=CORAL)
        site = institutional_plaque_3d(
            title="الاقتصاد الرقمي والحوكمة",
            subtitle="بدون العلوم والتكنولوجيا",
            icon_name="globe",
            width=9.2,
            height=1.70,
            depth=0.30,
            accent=CORAL,
            body_color=C.SURFACE,
            title_size=44,
            subtitle_size=38,
            tilt_deg=(7, 6),
        )
        frame_3d_safe(site)
        stack = VGroup(voted_lab, voted, arrow, site_lab, site).arrange(DOWN, buff=0.18)
        voted_lab.align_to(voted, RIGHT)
        site_lab.align_to(site, RIGHT)
        fit(stack, HEADLINE_MAX_WIDTH)
        if stack.height > 4.85:
            stack.scale_to_fit_height(4.85)
        stack.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF)
        clamp_safe(stack)
        cine(self, p, None, [voted_lab, voted, arrow, site_lab, site])


class S65NotCosmetic(Scene):
    """Box-free science name link between ~4,000 staff and the new ministry."""
    def construct(self):
        p = plate("researcher_fix2.jpg", darken=0.42, tint=0.42)
        staff = VGroup(
            rtl_row(big("حوالي", size=48, color=CREAM),
                    counter(4000, size=144, color=GOLD), buff=0.28),
            big("موظف وباحث", size=54, color=CREAM),
        ).arrange(DOWN, buff=0.16)
        fit(staff, 4.7)
        ministry = VGroup(
            big("الوزارة", size=60, color=CREAM),
            big("الجديدة", size=60, color=CREAM),
        ).arrange(DOWN, buff=0.10)

        dashes = DashedVMobject(
            Line(RIGHT * 1.55, LEFT * 1.15, color=GOLD, stroke_width=8, stroke_opacity=0.95),
            num_dashes=6, dashed_ratio=0.58,
        )
        tip = Arrow(RIGHT * 0.35, LEFT * 0.35, color=GOLD,
                    stroke_width=8, buff=0, max_tip_length_to_length_ratio=0.55)
        bridge_line = VGroup(tip, dashes).arrange(RIGHT, buff=0.06)
        qdisc = Group(
            Circle(radius=0.54, fill_color=C.BG, fill_opacity=0.92,
                   stroke_color=CORAL, stroke_width=5),
            big("؟", size=68, color=CORAL),
        )
        connector = Group(qdisc, bridge_line).arrange(DOWN, buff=0.24)

        main_row = Group(ministry, connector, staff).arrange(RIGHT, buff=0.42)
        fit(main_row, HEADLINE_MAX_WIDTH)
        link_lab = fit(big("اسم العلوم يربطهم", size=54, color=GOLD), 7.2)
        layout = Group(main_row, link_lab).arrange(DOWN, buff=0.42)
        if layout.height > 4.55:
            layout.scale_to_fit_height(4.55)
        layout.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF)
        clamp_safe(layout)

        traveller = Dot(dashes.get_right(), radius=0.14, color=CREAM)

        def go(scene):
            scene.play(
                MoveAlongPath(traveller, Line(dashes.get_right(), tip.get_left())),
                run_time=1.3,
            )
            scene.play(qdisc.animate.scale(1.16), run_time=0.4)
            scene.play(qdisc.animate.scale(1 / 1.16), run_time=0.4)
            count_motion(staff[0][1], 4000, 1.2)(scene)

        cine(self, p, headline("مو تفصيل شكلي", size=70),
             [staff, dashes, tip, qdisc, traveller, ministry, link_lab],
             motion=go)
