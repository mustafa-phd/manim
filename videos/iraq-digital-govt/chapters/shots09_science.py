"""Chapter 9 (S66-S76) — Ministry of Science & Technology history and legal gap."""

from manim import (DOWN, LEFT, RIGHT, UP, Circle, Dot, Group, LaggedStart,
                   Line, MoveAlongPath, Rectangle, Scene, Succession, VGroup)

from pipeline.arabic_text import pop_in, write_rtl
from pipeline.common import (CORAL, GOLD, SKY, TEAL, building_tower_3d, clamp_safe,
                    fit, frame_3d_safe, headline, icon,
                    institutional_plaque_3d, label_plate, rtl_row)
from components.cards import info_card, paper_sheet
from components.charts import rtl_timeline_3d
from components.shot_helpers import (ch08_plate as plate,
                                     cine_graph as _cine_graph,
                                     count_motion, head_q, link, pulse,
                                     shot_big as big, shot_bignum as bignum,
                                     shot_counter as counter)
from pipeline.realmedia import bg, glow
from pipeline.theme import C, EASE, HEADLINE_MAX_WIDTH

A = "ch08_10/"
CREAM = C.CREAM
INK = C.AMBER_DARK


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
    cue_key: str = "rehook.ch09_practical_wall",
    text: str = "المفاجأة بالتطبيق العملي",
    accent: str = CORAL,
    icon_name: str = "exclamation-circle-fill",
):
    """Clean single-icon 60-70% curiosity re-hook beat using word-aligned WriteRTL."""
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
    pill.to_edge(DOWN, buff=1.55)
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


class S66NoExplanation(Scene):
    """One blank official answer sheet with ruled lines and ؟ where the answer
    should be, paired with «بلا تفسير رسمي منشور»."""
    def construct(self):
        p = bg(A + "empty_office.jpg", darken=0.60, tint=0.30,
               scrims=(("top", 0.72, 0.38), ("bottom", 0.78, 0.46),
                       ("left", 0.80, 0.62)))
        cw, ch = 4.4, 4.6
        halo = glow((251, 113, 133), width=6.0, alpha=110)
        sheet = paper_sheet(
            width=cw, height=ch, lines=3, color=C.CREAM,
            stroke_color=CORAL, rule_color=C.SAND, rule_opacity=0.9,
        )
        page_head = big("الجواب الرسمي", size=52, color=INK)
        fit(page_head, cw - 1.0)
        page_head.align_to(sheet, UP).shift(DOWN * 0.28)
        q = big("؟", size=150, color=CORAL)
        q.align_to(sheet, DOWN).shift(UP * 0.28)
        answer_page = Group(sheet, page_head, q).rotate(-0.03)
        page_bundle = Group(halo, answer_page)

        words = VGroup(
            big("بلا تفسير", size=84, color=C.CORAL_LIGHT),
            big("رسمي منشور", size=84, color=CREAM),
        ).arrange(DOWN, buff=0.30)
        fit(words, 6.0)
        layout = Group(words, page_bundle).arrange(RIGHT, buff=0.72)
        fit(layout, HEADLINE_MAX_WIDTH + 0.8)
        layout.to_edge(DOWN, buff=0.62)
        clamp_safe(layout)

        def go(scene):
            scene.play(q.animate.scale(1.14), run_time=0.42)
            scene.play(q.animate.scale(1 / 1.14), run_time=0.42)
            scene.play(answer_page.animate.scale(1.03), run_time=0.5)
            scene.play(answer_page.animate.scale(1 / 1.03), run_time=0.5)

        cine(self, p, head_q("ليش اختفت؟", size=76),
             [halo, answer_page, words], motion=go)


class S67Founded2003(Scene):
    """3D RTL timeline: 2003 founding -> 2015 merger -> 2026 name disappeared."""
    def construct(self):
        p = plate("datacenter2.jpg", darken=0.55, tint=0.5)
        tl = rtl_timeline_3d(
            [
                ("2003", "تأسيس الوزارة", GOLD),
                ("2015", "دمج بالتعليم العالي", SKY),
                ("2026", "اختفى اسم العلوم من الموقع", CORAL),
            ],
            width=9.8,
            pillar_height=0.85,
            depth=0.30,
            accent=GOLD,
            label_size=40,
            tag_size=48,
            tilt_deg=(12, -10),
        )
        frame_3d_safe(tl)
        tl.to_edge(DOWN, buff=0.62)
        clamp_safe(tl)
        cine(self, p, headline("أقدم بهواي", size=68),
             [tl.rail, tl.connectors, tl.pillars, tl.nodes, tl.labels])


class S68Merged2015(Scene):
    """Reported ~11,000 staff (right) separated from the 2015 merger tower (left)."""
    def construct(self):
        p = plate("ch05_07/antar_square.jpg", darken=0.78, tint=0.32)
        approx = big("حوالي", size=52, color=CREAM)
        total = counter(11000, size=170, color=GOLD)
        who = big("موظف", size=58, color=CREAM)
        attrib = rtl_row(
            big("حسب منقول", size=38, color=SKY),
            bignum("2016", size=46, color=SKY),
            buff=0.26,
        )
        fit(attrib, 4.4)
        right_col = VGroup(approx, total, who, attrib).arrange(DOWN, buff=0.24)
        approx.align_to(total, RIGHT)

        sep = link([0, 1.9, 0], [0, -1.9, 0], GOLD, 0.5, 5)
        tower_3d = building_tower_3d(
            floors=4,
            width=1.35,
            depth=1.0,
            floor_height=0.30,
            accent=GOLD,
            body_color=C.SURFACE,
            icon_name="beaker-fill",
            tilt_deg=(10, -14),
        )
        frame_3d_safe(tower_3d)
        tower_3d.scale_to_fit_height(1.85)
        year = bignum("2015", size=100, color=CREAM)
        merged = big("دمج بالتعليم العالي", size=46, color=CREAM)
        left_col = Group(tower_3d, year, merged).arrange(DOWN, buff=0.28)

        layout = Group(left_col, sep, right_col).arrange(RIGHT, buff=0.72)
        fit(layout, HEADLINE_MAX_WIDTH + 0.8)
        layout.to_edge(DOWN, buff=0.62)
        clamp_safe(layout)
        cine(self, p, headline("وزارة العلوم والتكنولوجيا", size=62),
             [approx, total, who, attrib, sep, tower_3d, year, merged],
             motion=count_motion(total, 11000, 1.4))


class S69NineYears(Scene):
    """~9 years without a law between 2015 merger (right) and 2024 Law 17 (left)."""
    def construct(self):
        p = plate("s69_nine_years_limbo.jpg", darken=0.88, tint=0.28)
        y1 = VGroup(
            bignum("2015", size=104, color=CORAL),
            big("الدمج", size=50, color=CORAL),
        ).arrange(DOWN, buff=0.26)
        y2 = VGroup(
            bignum("2024", size=104, color=TEAL),
            rtl_row(big("قانون", size=50, color=TEAL),
                    bignum("17", size=74, color=TEAL), buff=0.2),
        ).arrange(DOWN, buff=0.26)
        dots_row = VGroup(*[Dot(radius=0.075, color=GOLD) for _ in range(9)]).arrange(LEFT, buff=0.65)
        span = VGroup(
            link(dots_row.get_right(), dots_row.get_left(), GOLD, 0.35, 5),
            dots_row,
        )
        nine = counter(9, size=220, color=GOLD)
        hero = rtl_row(big("نحو", size=68, color=CREAM), nine,
                       big("سنين", size=68, color=CREAM), buff=0.38)
        lab = big("بلا قانون", size=64, color=CORAL)
        mid_col = VGroup(hero, span, lab).arrange(DOWN, buff=0.45)

        layout = rtl_row(y1, mid_col, y2, buff=0.35)
        fit(layout, HEADLINE_MAX_WIDTH + 1.0)
        layout.to_edge(DOWN, buff=0.62)
        clamp_safe(layout)
        cine(self, p, headline("الفجوة القانونية", size=68),
             [y1, hero, y2, span, lab], motion=count_motion(nine, 9, 1.1))


class S70Law17(Scene):
    """Law 17 of 2024 on the right forking to two 3D institutional outcome plaques."""
    def construct(self):
        p = plate("signing_directive_fix.jpg", darken=0.52, tint=0.42)
        num17 = bignum("17", size=205, color=GOLD)
        for layer in num17.submobjects:
            layer.submobjects[1].shift(LEFT * 0.42)
        law = rtl_row(big("قانون", size=62, color=CREAM), num17, buff=0.28)
        year = bignum("2024", size=98, color=CREAM)
        right_col = VGroup(law, year).arrange(DOWN, buff=0.38)

        res_top = institutional_plaque_3d(
            title="دمج مثبّت",
            icon_name="mortarboard-fill",
            width=3.85,
            height=1.75,
            depth=0.28,
            accent=TEAL,
            body_color=C.SURFACE,
            title_size=42,
            tilt_deg=(8, 10),
        )
        frame_3d_safe(res_top)
        res_bot = institutional_plaque_3d(
            title="هيئة البحث العلمي",
            icon_name="beaker-fill",
            width=3.85,
            height=1.75,
            depth=0.28,
            accent=SKY,
            body_color=C.SURFACE,
            title_size=40,
            tilt_deg=(8, 10),
        )
        frame_3d_safe(res_bot)
        results = [res_top, res_bot]
        left_col = Group(*results).arrange(DOWN, buff=0.45)

        layout = Group(left_col, right_col).arrange(RIGHT, buff=2.2)
        fit(layout, HEADLINE_MAX_WIDTH + 0.8)
        layout.to_edge(DOWN, buff=0.62)
        clamp_safe(layout)

        foot = [right_col.get_left()[0] - 0.12, right_col.get_center()[1], 0]
        trunk = [(right_col.get_left()[0] + left_col.get_right()[0]) / 2, right_col.get_center()[1], 0]
        top_pt = [left_col.get_right()[0] + 0.10, res_top.get_center()[1], 0]
        bot_pt = [left_col.get_right()[0] + 0.10, res_bot.get_center()[1], 0]
        branches = VGroup(
            link(foot, trunk, GOLD, 0.9, 7),
            link(trunk, top_pt, TEAL, 0.85, 6),
            link(trunk, bot_pt, SKY, 0.85, 6),
            Dot(foot, radius=0.11, color=GOLD),
            Dot(trunk, radius=0.12, color=GOLD),
            Dot(top_pt, radius=0.11, color=TEAL),
            Dot(bot_pt, radius=0.11, color=SKY),
        )

        def go(scene):
            scene.play(law.animate.scale(1.07), run_time=0.45)
            scene.play(law.animate.scale(1 / 1.07), run_time=0.45)
            pulse(*results)(scene)

        cine(self, p, headline("قانون واحد… نتيجتان", size=64),
             [law, year, branches, *results], motion=go)


class S71FourThousand(Scene):
    """~4,000 staff & researchers (on a contrast plate) beside the 2024-2026 bar."""
    def construct(self):
        p = plate("s71_four_thousand_researchers.jpg", darken=0.66, tint=0.4)
        approx = big("حوالي", size=48, color=CREAM)
        total = counter(4000, size=155, color=GOLD)
        who = big("موظف وباحث", size=50, color=CREAM)
        attrib = big("حسب الكوادر", size=44, color=SKY)
        right_body = VGroup(approx, total, who, attrib).arrange(DOWN, buff=0.22)
        approx.align_to(total, RIGHT)
        backing_grp = label_plate(
            right_body, GOLD, pad_x=0.52, pad_y=0.32, fill=C.BG,
            opacity=0.86, radius=0.18, stroke_width=4,
        )

        y1 = bignum("2024", size=66, color=CREAM)
        y2 = bignum("2026", size=66, color=CREAM)
        years_row = rtl_row(y1, y2, buff=1.55)
        span_line = link(
            [years_row.get_right()[0] - 0.35, 0, 0],
            [years_row.get_left()[0] + 0.35, 0, 0],
            GOLD, 0.9, 9,
        )
        bar = VGroup(
            span_line,
            Dot(span_line.get_right(), radius=0.12, color=GOLD),
            Dot(span_line.get_left(), radius=0.12, color=GOLD),
        )
        left_col = VGroup(years_row, bar).arrange(DOWN, buff=0.42)

        layout = Group(left_col, backing_grp).arrange(RIGHT, buff=0.85)
        fit(layout, HEADLINE_MAX_WIDTH + 0.8)
        layout.to_edge(DOWN, buff=0.62)
        clamp_safe(layout)
        traveller = Dot(span_line.get_right(), radius=0.15, color=CREAM)

        def go(scene):
            count_motion(total, 4000, 1.2)(scene)
            scene.play(
                MoveAlongPath(traveller, Line(span_line.get_right(), span_line.get_left())),
                run_time=1.2,
            )

        cine(self, p, headline("ما لحگت تستقر", size=68),
             [backing_grp, y1, bar, traveller, y2], motion=go)


class S72Protests(Scene):
    """University of Baghdad gate tagged صورة تعبيرية with two bottom fears."""
    def construct(self):
        p = plate("univ_gate_baghdad.jpg", darken=0.72, tint=0.34)
        tag_t = big("بوابة جامعية · صورة تعبيرية", size=34, color=CREAM)
        tag = label_plate(
            tag_t, GOLD, pad_x=0.30, pad_y=0.18, fill=C.BG,
            opacity=0.90, radius=0.14, stroke_width=3,
        )
        tag.to_corner(UP + RIGHT, buff=0.48).shift(DOWN * 1.15)
        clamp_safe(tag)

        fear1 = big("بلا قانون منظّم", size=44, color=CREAM)
        fear2 = big("خوف على المخصصات", size=44, color=CORAL)
        mega = Group(
            glow((251, 113, 133), width=3.0, alpha=130),
            Circle(radius=0.52, fill_color=C.BG, fill_opacity=0.88,
                   stroke_color=CORAL, stroke_width=6),
            icon("megaphone-fill", CORAL, 0.66),
        )
        bottom_row = Group(fear2, mega, fear1).arrange(RIGHT, buff=0.65)
        fit(bottom_row, HEADLINE_MAX_WIDTH + 0.8)
        bottom_row.to_edge(DOWN, buff=0.45)
        clamp_safe(bottom_row)

        def go(scene):
            scene.play(
                LaggedStart(
                    *[Succession(
                        mob.animate.scale(1.14),
                        mob.animate.scale(1 / 1.14),
                    ) for mob in (fear1, mega, fear2)],
                    lag_ratio=0.35,
                ),
                run_time=1.4,
            )

        cine(self, p, headline("الكوادر بالجادرية", size=70),
             [tag, fear1, mega, fear2], motion=go)


class S73PmGuarantee(Scene):
    """PM directive guarantee with framed Ali Al-Zaidi portrait vs «مو بقانون» stamp."""
    def construct(self):
        from components.realmedia import framed_portrait
        p = plate("s73_pm_allowances_guarantee.jpg", darken=0.9, tint=0.16)
        portrait = framed_portrait("zaidi", 2.55, 2.95, border=GOLD, focus=(0.5, 0.22))
        identity = VGroup(
            big("رئيس الوزراء", size=38, color=GOLD),
            big("علي الزيدي", size=50, color=CREAM),
        ).arrange(DOWN, buff=0.10, aligned_edge=RIGHT)
        keep = big("بقاء المخصصات", size=42, color=CREAM)
        right_col = Group(portrait, identity, keep).arrange(DOWN, buff=0.16)

        stamp = VGroup(
            Circle(radius=1.30, stroke_color=CORAL, stroke_width=10,
                   fill_color=C.CRIMSON_DARK, fill_opacity=0.42),
            Circle(radius=1.10, stroke_color=CORAL, stroke_width=4, fill_opacity=0),
            big("ضمانة", size=52, color=CORAL),
        ).rotate(-0.1)
        missing = big("مو بقانون", size=52, color=CORAL)
        cross = VGroup(
            link([-0.24, 0.24, 0], [0.24, -0.24, 0], CORAL, 1, 11),
            link([0.24, 0.24, 0], [-0.24, -0.24, 0], CORAL, 1, 11),
        )
        missing_row = rtl_row(missing, cross, buff=0.34)
        left_col = Group(stamp, missing_row).arrange(DOWN, buff=0.44)

        layout = Group(left_col, right_col).arrange(RIGHT, buff=1.10)
        fit(layout, HEADLINE_MAX_WIDTH + 0.4)
        if layout.height > 5.15:
            layout.scale_to_fit_height(5.15)
        layout.to_edge(DOWN, buff=0.40)
        clamp_safe(layout)

        def go(scene):
            scene.play(stamp.animate.scale(1.22), run_time=0.32)
            scene.play(stamp.animate.scale(1 / 1.22), run_time=0.32)
            scene.play(cross.animate.scale(1.25), run_time=0.35)
            scene.play(cross.animate.scale(1 / 1.25), run_time=0.35)

        cine(self, p, headline("ضمانة بتوجيه", size=68),
             [portrait, identity, keep, stamp, missing, cross], motion=go)


class S74CourtCase(Scene):
    """Reported court challenge 3D card paired with the reported transfer plaque."""
    def construct(self):
        p = bg(A + "gavel.jpg", darken=0.58, tint=0.38,
               scrims=(("top", 0.88, 0.40), ("bottom", 0.90, 0.48),
                       ("right", 0.82, 0.58), ("left", 0.66, 0.42)))
        appeal = info_card(
            "طعن قضائي منقول",
            subtitle="رقمه ونتيجته غير مثبّتين",
            accent=CORAL,
            icon_name="shield-exclamation",
            width=4.8,
            min_height=2.3,
            title_size=44,
            sub_size=38,
            depth_3d=True,
        )
        q = big("شلون تنقل بقرار؟", size=50, color=GOLD)
        fit(q, 4.8)
        right_col = Group(appeal, q).arrange(DOWN, buff=0.45)

        hero = institutional_plaque_3d(
            title="قرار نقل منقول",
            subtitle="منقول — غير موثّق بنصه",
            icon_name="file-earmark-text-fill",
            width=4.8,
            height=2.9,
            depth=0.34,
            accent=GOLD,
            body_color=C.SURFACE,
            title_size=48,
            subtitle_size=38,
            tilt_deg=(9, 10),
        )
        frame_3d_safe(hero)
        row = Group(hero, right_col).arrange(RIGHT, buff=0.65)
        fit(row, HEADLINE_MAX_WIDTH)
        clamp_safe(row)

        def go(scene):
            scene.play(hero.animate.scale(1.06), run_time=0.45)
            scene.play(hero.animate.scale(1 / 1.06), run_time=0.45)
            scene.play(appeal.animate.scale(1.06), run_time=0.4)
            scene.play(appeal.animate.scale(1 / 1.06), run_time=0.4)

        cine(self, p, None, [appeal, q, hero], motion=go)


class S76ResearchFuture(Scene):
    """Researcher + electron microscope with bottom path from economic projects
    to fear of marginalisation."""
    def construct(self):
        p = plate("s76_scientific_research_future.jpg", darken=0.8, tint=0.28)
        edge_fade = VGroup(
            *[Rectangle(width=0.12, height=8.0, fill_color=C.SHADOW,
                        fill_opacity=min(1.0, 0.25 + 0.20 * i), stroke_width=0)
              for i in range(8)],
            Rectangle(width=0.80, height=8.0, fill_color=C.SHADOW,
                      fill_opacity=1, stroke_width=0),
        ).arrange(RIGHT, buff=0).to_edge(RIGHT, buff=0)

        projects = big("مشاريع اقتصادية", size=48, color=GOLD)
        fear = big("خوف التهميش", size=48, color=CORAL)
        labels_row = rtl_row(projects, fear, buff=3.6)
        fit(labels_row, HEADLINE_MAX_WIDTH)
        span_line = link(
            [labels_row.get_right()[0] - 1.1, 0, 0],
            [labels_row.get_left()[0] + 1.1, 0, 0],
            GOLD, 0.85, 6,
        )
        path = VGroup(
            span_line,
            Dot(span_line.get_right(), radius=0.12, color=GOLD),
            Dot(span_line.get_left(), radius=0.12, color=CORAL),
        )
        bottom_grp = VGroup(path, labels_row).arrange(DOWN, buff=0.28)
        bottom_grp.to_edge(DOWN, buff=0.42)
        clamp_safe(bottom_grp)
        traveller = Dot(span_line.get_right(), radius=0.15, color=CREAM)
        halo = glow((240, 180, 41), width=6.0, alpha=80).to_edge(RIGHT, buff=1.5)

        def go(scene):
            scene.play(
                MoveAlongPath(traveller, Line(span_line.get_right(), span_line.get_left())),
                run_time=1.3,
            )
            scene.play(fear.animate.scale(1.12), run_time=0.4)
            scene.play(fear.animate.scale(1 / 1.12), run_time=0.4)
            play_rehook_beat(scene, cue_key="rehook.ch09_practical_wall")

        cine(self, p, head_q("مصير البحث مفتوح؟", size=68),
             [edge_fade, halo, projects, path, traveller, fear], motion=go)
