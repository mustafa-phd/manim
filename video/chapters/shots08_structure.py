"""Chapter 8 (S54-S65) — ministry structure & institutional transfer choreography."""
import math

from manim import DOWN, LEFT, RIGHT, UP, Arc, Arrow, Circle, DashedVMobject, Dot, Group, Line, MoveAlongPath, Scene, VGroup

from pipeline.arabic_text import pop_in, write_rtl
from pipeline.common import (CORAL, GOLD, SKY, TEAL, VIOLET, building_tower_3d,
                    clamp_safe, divider, fit, frame_3d_safe, headline, icon,
                    institutional_plaque_3d, label_plate, load_icon,
                    orbital_network_3d, rtl_row)
from components.shot_helpers import (ch08_plate as plate,
                                     cine_graph as _cine_graph,
                                     count_motion, decree_chip, disc_node,
                                     head_q, plaque, pulse, shot_big as big,
                                     shot_bignum as bignum,
                                     shot_counter as counter)
from pipeline.realmedia import bg, card, glow
from pipeline.theme import C, EASE, HEADLINE_MAX_WIDTH, ensure_contrast

CREAM = C.CREAM
A = "ch08_10/"


def _lock_2d_hud(scene, *mobs):
    """Keep 2D background plates and Arabic HUD text flat/fixed-in-frame during 3D camera moves."""
    if not getattr(scene, "animate_mode", False):
        return
    prev = getattr(scene, "_shot_fixed_hud", ())
    if prev and hasattr(scene, "remove_fixed_in_frame_mobjects"):
        scene.remove_fixed_in_frame_mobjects(*prev)
    valid = [m for m in mobs if m is not None]
    scene._shot_fixed_hud = tuple(valid)
    if valid and hasattr(scene, "register_fixed_hud"):
        scene.register_fixed_hud(*valid)


def cine(scene, plate_mob, head, chunks, motion=None, cues=None, shot_prefix=None):
    """Wrap `cine_graph` and lock 2D plate + Arabic headline HUD flat in frame."""
    _cine_graph(scene, plate_mob, head, chunks, motion=motion, cues=cues, shot_prefix=shot_prefix)
    _lock_2d_hud(scene, plate_mob, head)


def _cue_word_timestamps(scene, text: str, cue_key: str, run_time: float):
    """Build per-word (start, end) windows from scene cue alignment when available."""
    cue_times = getattr(scene, "cue_times", None) or {}
    words = [w for w in str(text).split() if w]
    if not words or cue_key not in cue_times:
        return None
    span = max(0.35, float(run_time))
    weights = [max(1, len(w)) for w in words]
    total_w = float(sum(weights))
    windows, acc = [], 0.0
    for wt in weights:
        s0 = span * (acc / total_w)
        acc += wt
        s1 = span * (acc / total_w)
        windows.append((round(s0, 4), round(s1, 4)))
    return windows


def play_rehook_beat(
    scene,
    cue_key: str = "rehook.ch08_turning_point",
    text: str = "نقطة التحوّل بالقصة",
    accent: str = GOLD,
    icon_name: str = "lightning-charge-fill",
):
    """Clean single-icon mid-video re-hook visual beat using word-aligned WriteRTL."""
    if not getattr(scene, "animate_mode", False):
        return None
    cue_times = getattr(scene, "cue_times", None) or {}
    if cue_key not in cue_times:
        return None
    rt = min(scene.dur(cue_key, cap=1.1), 1.1) if hasattr(scene, "dur") else 0.85
    rt = max(0.35, min(float(rt), 1.2))
    ic = icon(icon_name, accent, 0.50)
    lbl = fit(big(text, size=42, color=CREAM), 6.2)
    row = rtl_row(ic, lbl, buff=0.22)
    pill = label_plate(
        row, accent, pad_x=0.34, pad_y=0.16, fill=C.BG,
        opacity=0.94, radius=0.22, stroke_width=3,
    )
    pill.to_edge(DOWN, buff=0.42)
    clamp_safe(pill)
    pill.set_z_index(40)
    word_ts = _cue_word_timestamps(scene, text, cue_key, rt)
    scene.play(
        pop_in(pill[0], shift=UP * 0.14),
        pop_in(ic, shift=UP * 0.14),
        write_rtl(lbl, word_timestamps=word_ts, total_duration=rt),
        run_time=rt,
        rate_func=EASE.enter,
    )
    if hasattr(scene, "register_fixed_hud"):
        scene.register_fixed_hud(pill)
    return pill


class S54NotFromZero(Scene):
    """Three separate groups (5 bodies, 7 work fields, 1 existing company) with
    no asserted total; decree 590 named as the minister's statement basis."""
    def construct(self):
        p = plate("baghdad_nasa.jpg", darken=0.58, tint=0.38)
        halo = glow((240, 180, 41), width=9.5, alpha=110)

        five = institutional_plaque_3d(
            title="جهات منقولة",
            value_text="5",
            icon_name="building",
            width=3.25,
            height=2.85,
            depth=0.32,
            accent=SKY,
            body_color=C.SURFACE,
            title_size=40,
            value_size=82,
            tilt_deg=(9, -10),
        )
        seven = institutional_plaque_3d(
            title="مجالات منقولة",
            subtitle="مو أسماء رسمية",
            value_text="7",
            icon_name="diagram-3-fill",
            width=3.25,
            height=2.85,
            depth=0.32,
            accent=TEAL,
            body_color=C.SURFACE,
            title_size=40,
            subtitle_size=38,
            value_size=82,
            tilt_deg=(9, 0),
        )
        company = institutional_plaque_3d(
            title="شركة قائمة",
            subtitle="مصيرها؟",
            value_text="؟",
            icon_name="question-circle-fill",
            width=3.25,
            height=2.85,
            depth=0.32,
            accent=CORAL,
            body_color=C.SURFACE,
            title_size=40,
            subtitle_size=38,
            value_size=82,
            tilt_deg=(9, 10),
        )
        triad = rtl_row(five, seven, company, buff=0.32)
        fit(triad, HEADLINE_MAX_WIDTH)
        frame_3d_safe(triad)
        triad.to_edge(DOWN, buff=0.62)
        clamp_safe(triad)
        halo.shift(triad.get_center() - halo.get_center())

        decree_t = VGroup(
            decree_chip(size=38, num_size=56),
            big("حسب بيان الوزير", size=38, color=CREAM),
        ).arrange(DOWN, buff=0.08)
        fit(decree_t, 4.4)
        decree = label_plate(
            decree_t, GOLD, pad_x=0.24, pad_y=0.15, fill=C.AMBER_DARK,
            opacity=0.94, radius=0.18, stroke_width=4,
        )
        decree.next_to(triad, DOWN, buff=0.34).align_to(company, LEFT)
        clamp_safe(decree)

        letter_t = big("بكتاب منقول عن الأمانة العامة", size=44, color=SKY)
        fit(letter_t, 4.8)
        letter = label_plate(
            letter_t, SKY, pad_x=0.31, pad_y=0.17, fill=C.BG,
            opacity=0.88, radius=0.34, stroke_width=3.5,
        )
        letter.next_to(triad, DOWN, buff=0.34).align_to(five, RIGHT)
        clamp_safe(letter)

        cine(self, p, headline("مو من الصفر", size=68),
             [halo, five, seven, company, decree, letter])


class S55SevenDirectorates(Scene):
    """Seven work fields in three spoken groups (3 / 2 / 2), each field its own
    canonical label plate beside a 3D orbital hub."""
    def construct(self):
        p = plate("s55_seven_directorates_org.jpg", darken=0.40, tint=0.58)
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
            ("فلوس وخدمات", ["اقتصاد رقمي", "مدفوعات إلكترونية", "حوكمة وتبسيط إجراءات"]),
            ("تقنية", ["ذكاء اصطناعي", "ابتكار"]),
            ("حماية", ["أمن سيبراني", "معلومات وبيانات"]),
        ]
        rows = []
        for i, (gname, fields) in enumerate(groups):
            glab = big(gname, size=42, color=GOLD)
            chips = []
            for f in fields:
                t = big(f, size=44, color=CREAM)
                t.scale_to_fit_height(0.48)
                pad_x = 0.32 if f.startswith("حوكمة") else 0.23
                chips.append(label_plate(
                    t, GOLD, pad_x=pad_x, pad_y=0.16, fill=C.BG,
                    opacity=0.88, radius=0.14, stroke_width=3,
                ))
            row = Group(*chips).arrange(LEFT, buff=0.20)
            cap = 8.15 if i == 0 else 7.95
            if row.width > cap:
                row.scale_to_fit_width(cap)
            rows.append(Group(glab, row).arrange(DOWN, buff=0.18, aligned_edge=RIGHT))

        rows_col = Group(*rows).arrange(DOWN, buff=0.30, aligned_edge=RIGHT)
        main_row = Group(rows_col, hero).arrange(RIGHT, buff=0.45)
        fit(main_row, HEADLINE_MAX_WIDTH + 1.0)
        note = big("مو أسماء رسمية للدوائر", size=50, color=GOLD)
        fit(note, 8.5)
        layout = Group(main_row, note).arrange(DOWN, buff=0.34)
        if layout.height > 5.15:
            layout.scale_to_fit_height(5.15)
        layout.to_edge(DOWN, buff=0.48)
        clamp_safe(layout)
        def go(scene):
            pulse(*rows)(scene)
            play_rehook_beat(scene, cue_key="rehook.ch08_turning_point")

        cine(self, p, headline("مجالات العمل", size=68),
             [hero, *rows, note], motion=go)


class S56TheCompany(Scene):
    """Company building card on the right with its name plate; three open
    transfer question chips and verdict question on the left."""
    def construct(self):
        p = plate("binders.jpg", darken=0.16, tint=0.66)
        hero = card(A + "office_night_fix.jpg", width=5.4, ratio=0.62,
                    darken=0.98, tint=0.05)
        name = VGroup(
            big("الشركة العامة", size=58, color=CREAM),
            big("للأنظمة الإلكترونية", size=58, color=GOLD),
        ).arrange(DOWN, buff=0.12)
        fit(name, 5.1)
        name_plate = label_plate(
            name, GOLD, pad_x=0.31, pad_y=0.22, fill=C.BG,
            opacity=0.90, radius=0.16, stroke_width=3,
        )
        status = VGroup(
            rtl_row(big("منشور", size=54, color=TEAL),
                    bignum("15", size=62, color=TEAL),
                    big("كانون الأول:", size=54, color=TEAL),
                    buff=0.24),
            big("تابعة للصناعة والمعادن", size=54, color=TEAL),
        ).arrange(DOWN, buff=0.14)
        fit(status, 5.4)
        right_col = Group(hero, name_plate, status).arrange(DOWN, buff=0.26)

        tower_3d = building_tower_3d(
            floors=4, width=0.95, depth=0.75, floor_height=0.24,
            accent=GOLD, icon_name="building", tilt_deg=(12, -16),
        )
        frame_3d_safe(tower_3d)
        tower_3d.scale_to_fit_height(1.55)
        arrow = Arrow(RIGHT * 0.75, LEFT * 0.75, color=GOLD,
                      stroke_width=8, buff=0,
                      max_tip_length_to_length_ratio=0.30)
        mid_col = Group(arrow, tower_3d).arrange(DOWN, buff=0.55)

        qhead = rtl_row(
            load_icon("diagram-3-fill", pack="bootstrap", color=CORAL, height=0.54),
            big("شنو ينتقل؟", size=60, color=CREAM),
            buff=0.24,
        )
        chips = []
        for text in ("بملاكاتها؟", "بأصولها؟", "بمقراتها؟"):
            t = big(text, size=52, color=CREAM)
            chip_bg = plaque(4.35, 1.02, color=CORAL, fill=C.BG, opacity=0.88)
            chips.append(Group(chip_bg, t))
        chips_col = Group(*chips).arrange(DOWN, buff=0.26)
        verdict = big("أكو نقل مقرر أصلاً؟", size=56, color=CORAL)
        fit(verdict, 5.4)
        left_col = Group(qhead, chips_col, verdict).arrange(DOWN, buff=0.28)

        layout = Group(left_col, mid_col, right_col).arrange(RIGHT, buff=0.36)
        fit(layout, HEADLINE_MAX_WIDTH + 1.4)
        clamp_safe(layout)
        cine(self, p, None,
             [hero, name_plate, status, tower_3d, arrow, qhead, *chips, verdict],
             motion=pulse(*chips))


class S57StaffWithoutAssets(Scene):
    """Unknown-share dashed ring with ؟ hub flanked by relational side panels."""
    def construct(self):
        p = bg(A + "dawn_baghdad.jpg", darken=0.60, tint=0.30,
               scrims=(("top", 0.85, 0.42), ("bottom", 0.88, 0.50),
                       ("left", 0.55, 0.42), ("right", 0.55, 0.42)))
        halo = glow((237, 230, 214), width=6.6, alpha=85)
        ring_bg = Circle(radius=1.78, stroke_color=C.BG,
                         stroke_width=44, stroke_opacity=0.55,
                         fill_opacity=0)

        def half_arc(angle, color):
            arc = Arc(radius=1.78, start_angle=math.pi / 2,
                      angle=angle, color=color, stroke_width=38)
            return DashedVMobject(arc, num_dashes=12, dashed_ratio=0.62)

        right_arc = half_arc(-math.pi, C.PAPER)
        left_arc = half_arc(math.pi, C.SLATE_LIGHT)
        hub = Group(
            Circle(radius=1.10, fill_color=C.BG, fill_opacity=0.88,
                   stroke_color=C.PAPER, stroke_width=5),
            big("؟", size=144, color=CREAM),
        )
        ring_grp = Group(halo, ring_bg, left_arc, right_arc, hub)

        def side_panel(width, top_text, top_color, bot_text, bot_color):
            top = big(top_text, size=72, color=top_color)
            fit(top, width - 0.75)
            rule = divider(color=C.PAPER, width=width - 0.76, stroke_width=3, opacity=0.50)
            bot = big(bot_text, size=68, color=bot_color)
            fit(bot, width - 0.75)
            body = VGroup(top, rule, bot).arrange(DOWN, buff=0.34)
            return label_plate(
                body, C.SLATE_LIGHT, pad_x=0.38, pad_y=0.34, fill=C.BG,
                opacity=0.74, radius=0.22, stroke_width=2.5,
            )

        moved_panel = side_panel(3.45, "ينتقل", GOLD, "الكل", GOLD)
        rest_panel = side_panel(4.85, "يبقى؟", CORAL, "لو جزء منها؟", CORAL)
        main_row = Group(rest_panel, ring_grp, moved_panel).arrange(RIGHT, buff=0.40)
        fit(main_row, HEADLINE_MAX_WIDTH + 1.2)
        main_row.to_edge(DOWN, buff=0.62)
        clamp_safe(main_row)

        def go(scene):
            centre = hub.get_center()
            scene.play(right_arc.animate.rotate(-0.22, about_point=centre), run_time=0.6)
            scene.play(right_arc.animate.rotate(0.22, about_point=centre), run_time=0.6)
            scene.play(hub.animate.scale(1.12), run_time=0.4)
            scene.play(hub.animate.scale(1 / 1.12), run_time=0.4)

        cine(self, p, head_q("شگد ينتقل؟", size=68),
             [halo, ring_bg, left_arc, right_arc, hub, moved_panel, rest_panel],
             motion=go)


class S59WhereFrom(Scene):
    """Three horizontal source lanes converging through one vertical bus and
    arrow into the ministry hub."""
    def construct(self):
        p = plate("ch11_14/baghdad_skyline.jpg", darken=0.55, tint=0.34)
        lanes = [
            ("مكتب رئيس الوزراء", [("التحول", TEAL), ("الذكاء", VIOLET), ("الأمن", CORAL)]),
            ("مستشارية الأمن القومي", [("بيانات جغرافية", SKY)]),
            ("التعليم العالي", [("هيئة البحث", GOLD)]),
        ]
        lane_rows = []
        lane_pill_groups = []
        for src, items in lanes:
            src_lab = big(src, size=34, color=GOLD)
            fit(src_lab, 3.2)
            src_lab.scale_to_fit_height(0.44)
            pills = []
            for lab, col in items:
                ink = ensure_contrast(C.SURFACE_DEEP, col)
                name = big(lab, size=36, color=ink)[0]
                pills.append(label_plate(
                    name, col, pad_x=0.18, pad_y=0.14, fill=col,
                    opacity=0.94, radius=0.34, stroke_width=0,
                ))
            pill_row = Group(*pills).arrange(LEFT, buff=0.22)
            lane_pill_groups.append(pill_row)
            lane_rows.append(Group(pill_row, src_lab).arrange(RIGHT, buff=0.35))

        lanes_col = Group(*lane_rows).arrange(DOWN, buff=0.65, aligned_edge=RIGHT)
        hub = Group(
            glow((240, 180, 41), width=4.0, alpha=140),
            Circle(radius=0.86, fill_color=C.BG, fill_opacity=0.90,
                   stroke_color=GOLD, stroke_width=6),
            icon("building-fill", GOLD, 0.96),
        )
        hub_lab = big("الوزارة", size=52, color=GOLD)
        hub_col = Group(hub, hub_lab).arrange(DOWN, buff=0.22)
        feed = Arrow(RIGHT * 0.65, LEFT * 0.65, color=GOLD,
                     stroke_width=9, buff=0,
                     max_tip_length_to_length_ratio=0.42)

        diagram = Group(hub_col, feed, lanes_col).arrange(RIGHT, buff=0.32)
        fit(diagram, HEADLINE_MAX_WIDTH + 1.2)
        diagram.to_edge(DOWN, buff=0.62)
        clamp_safe(diagram)

        bus_x = feed.get_right()[0] + 0.08
        top_y = lane_rows[0].get_center()[1]
        bot_y = lane_rows[-1].get_center()[1]
        bus = Line([bus_x, top_y, 0], [bus_x, bot_y, 0], color=GOLD,
                   stroke_width=5, stroke_opacity=0.55)
        connectors = VGroup(bus)
        for row, pgrp in zip(lane_rows, lane_pill_groups):
            y = row.get_center()[1]
            left_x = pgrp.get_left()[0] - 0.14
            if left_x - bus_x > 0.08:
                connectors.add(Line([left_x, y, 0], [bus_x, y, 0],
                                    color=GOLD, stroke_width=5, stroke_opacity=0.55))

        def go(scene):
            scene.play(hub.animate.scale(1.14), run_time=0.4)
            scene.play(hub.animate.scale(1 / 1.14), run_time=0.4)

        cine(self, p, head_q("منين إجت؟", size=68),
             [*lane_rows, connectors, feed, hub, hub_lab], motion=go)


class S60BuiltOnTransferred(Scene):
    """Existing transferred AI directorate vs reported innovation field
    converging on ؟ to illustrate possible merging."""
    def construct(self):
        p = plate("servers_corridor.jpg", darken=0.46, tint=0.38)

        def hero(color, icon_name, name, sub, sub_color):
            disc = Group(
                glow((240, 180, 41), width=4.8, alpha=110),
                Circle(radius=1.42, fill_color=C.BG, fill_opacity=0.84,
                       stroke_color=color, stroke_width=7),
                icon(icon_name, color, 1.72),
            )
            lab = big(name, size=48, color=CREAM)
            fit(lab, 4.4)
            sub_lab = big(sub, size=42, color=sub_color)
            fit(sub_lab, 4.2)
            return Group(disc, lab, sub_lab).arrange(DOWN, buff=0.22)

        right = hero(VIOLET, "cpu-fill", "مديرية الذكاء الاصطناعي",
                     "جهة موجودة منقولة", TEAL)
        left = hero(GOLD, "lightbulb-fill", "مجال الابتكار",
                    "مجال عمل منقول", GOLD)
        q = Group(
            glow((240, 180, 41), width=3.0, alpha=150),
            Circle(radius=0.72, fill_color=C.BG, fill_opacity=0.90,
                   stroke_color=CORAL, stroke_width=6),
            big("؟", size=88, color=CORAL),
        )
        example_t = big("مثال افتراضي", size=42, color=CORAL)
        example = label_plate(
            example_t, CORAL, pad_x=0.31, pad_y=0.17, fill=C.BG,
            opacity=0.90, radius=0.30, stroke_width=3,
        )
        merged_t = VGroup(
            big("الكتاب المنقول", size=48, color=CREAM),
            big("دمج بعضها", size=48, color=GOLD),
        ).arrange(DOWN, buff=0.14)
        fit(merged_t, 2.70)
        merged = label_plate(
            merged_t, GOLD, pad_x=0.26, pad_y=0.22, fill=C.BG,
            opacity=0.94, radius=0.20, stroke_width=3.5,
        )
        center_col = Group(example, q, merged).arrange(DOWN, buff=0.36)

        arr_r = Arrow(RIGHT * 0.55, LEFT * 0.55, color=VIOLET,
                      stroke_width=10, buff=0, max_tip_length_to_length_ratio=0.34)
        arr_l = Arrow(LEFT * 0.55, RIGHT * 0.55, color=GOLD,
                      stroke_width=10, buff=0, max_tip_length_to_length_ratio=0.34)
        layout = Group(left, arr_l, center_col, arr_r, right).arrange(RIGHT, buff=0.22)
        fit(layout, HEADLINE_MAX_WIDTH + 1.2)
        layout.to_edge(DOWN, buff=0.62)
        clamp_safe(layout)
        arr_r.align_to(q, DOWN).shift(UP * (q.height / 2 - arr_r.height / 2))
        arr_l.align_to(q, DOWN).shift(UP * (q.height / 2 - arr_l.height / 2))
        arrows = Group(arr_r, arr_l)

        def go(scene):
            scene.play(q.animate.scale(1.16), run_time=0.45)
            scene.play(q.animate.scale(1 / 1.16), run_time=0.45)

        cine(self, p, head_q("كل مجال دائرة وحدها لو مدموج؟", size=66),
             [right, left, arrows, q, example, merged], motion=go)


class S61ToolsExisted(Scene):
    """One gold dome arc over five discs gathered under one roof."""
    def construct(self):
        p = plate("bridge_night.jpg", darken=0.86, tint=0.27)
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
        nodes = [disc_node(lab, col, [0, 0, 0], ic, size=37, r=0.8, icon_h=0.95)
                 for lab, col, ic in items]
        nodes_row = Group(*reversed(nodes)).arrange(RIGHT, buff=0.48)
        layout = Group(roof_word, dome, nodes_row).arrange(DOWN, buff=0.26)
        fit(layout, HEADLINE_MAX_WIDTH + 1.2)
        layout.to_edge(DOWN, buff=0.62)
        clamp_safe(layout)
        cine(self, p, headline("موجودة قبل الوزارة", size=66),
             [roof_word, dome, *nodes], motion=pulse(*nodes))


class S62NameShrunk(Scene):
    """Voted full ministry name vs shortened official website name as 3D plaques."""
    def construct(self):
        p = plate("s62_ministry_name_shrunk.jpg", darken=0.42, tint=0.46)
        voted_lab = big("كما صوّت البرلمان", size=44, color=GOLD)
        voted = institutional_plaque_3d(
            title="الاقتصاد الرقمي والحوكمة",
            subtitle="والعلوم والتكنولوجيا",
            icon_name="landmark",
            width=9.6,
            height=1.85,
            depth=0.30,
            accent=GOLD,
            body_color=C.SURFACE,
            title_size=46,
            subtitle_size=42,
            tilt_deg=(7, -6),
        )
        frame_3d_safe(voted)
        arrow = load_icon("arrow-down", pack="bootstrap", color=CORAL, height=0.62)
        site_lab = big("كما يسميها الموقع الرسمي", size=44, color=CORAL)
        site = institutional_plaque_3d(
            title="وزارة الاقتصاد الرقمي والحوكمة بس",
            subtitle="اختفاء اسم العلوم والتكنولوجيا",
            icon_name="globe",
            width=9.6,
            height=1.85,
            depth=0.30,
            accent=CORAL,
            body_color=C.SURFACE,
            title_size=44,
            subtitle_size=38,
            tilt_deg=(7, 6),
        )
        frame_3d_safe(site)
        stack = VGroup(voted_lab, voted, arrow, site_lab, site).arrange(DOWN, buff=0.22)
        voted_lab.align_to(voted, RIGHT)
        site_lab.align_to(site, RIGHT)
        fit(stack, HEADLINE_MAX_WIDTH)
        clamp_safe(stack)
        cine(self, p, None, [voted_lab, voted, arrow, site_lab, site])


class S65NotCosmetic(Scene):
    """Science name as the dashed link between ~4,000 staff and the new ministry."""
    def construct(self):
        p = plate("researcher_fix2.jpg", darken=0.46, tint=0.42)
        staff = VGroup(
            rtl_row(big("حوالي", size=50, color=CREAM),
                    counter(4000, size=150, color=GOLD), buff=0.30),
            big("موظف وباحث", size=56, color=CREAM),
            big("حسب الكوادر", size=44, color=SKY),
        ).arrange(DOWN, buff=0.20)
        fit(staff, 4.7)
        staff_plate = label_plate(
            staff, GOLD, pad_x=0.42, pad_y=0.36, fill=C.BG,
            opacity=0.88, radius=0.18, stroke_width=4,
        )
        ministry = VGroup(
            big("الوزارة", size=62, color=CREAM),
            big("الجديدة", size=62, color=CREAM),
        ).arrange(DOWN, buff=0.12)

        dashes = DashedVMobject(
            Line(RIGHT * 1.65, LEFT * 1.25, color=GOLD, stroke_width=8, stroke_opacity=0.95),
            num_dashes=6, dashed_ratio=0.58,
        )
        tip = Arrow(RIGHT * 0.35, LEFT * 0.35, color=GOLD,
                    stroke_width=8, buff=0, max_tip_length_to_length_ratio=0.55)
        bridge_line = VGroup(tip, dashes).arrange(RIGHT, buff=0.06)
        qdisc = Group(
            Circle(radius=0.58, fill_color=C.BG, fill_opacity=0.92,
                   stroke_color=CORAL, stroke_width=5),
            big("؟", size=72, color=CORAL),
        )
        connector = Group(qdisc, bridge_line).arrange(DOWN, buff=0.26)

        main_row = Group(ministry, connector, staff_plate).arrange(RIGHT, buff=0.38)
        fit(main_row, HEADLINE_MAX_WIDTH + 1.0)
        link_lab = big("اسم العلوم يربطهم", size=56, color=GOLD)
        fit(link_lab, 7.5)
        layout = Group(main_row, link_lab).arrange(DOWN, buff=0.52)
        layout.to_edge(DOWN, buff=0.62)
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
             [staff_plate, dashes, tip, qdisc, traveller, ministry, link_lab],
             motion=go)
