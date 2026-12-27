"""Chapter 9 (S66-S76) — Ministry of Science & Technology history and legal gap."""

from functools import partial

from manim import (DOWN, LEFT, RIGHT, UP, Circle, Dot, Group, LaggedStart,
                   Line, MoveAlongPath, ThreeDScene, Succession, VGroup)

from chapters._helpers import (CAPTION_SAFE_BOTTOM_BUFF,
                               ch08_plate as plate,
                               cine_graph_hud as cine, framed_portrait_clean)
from pipeline.common import (CORAL, GOLD, SKY, TEAL, building_tower_3d,
                             clamp_safe, divider, fit, frame_3d_safe, headline,
                             icon, rtl_row)
from components.cards import paper_sheet
from components.charts import rtl_timeline_3d
from components.shot_helpers import (count_motion, head_q, link,
                                     play_rehook_beat as _play_rehook_beat,
                                     pulse, shot_big as big,
                                     shot_bignum as bignum,
                                     shot_counter as counter)
from components.realmedia import bg, glow
from components.tokens import C, HEADLINE_MAX_WIDTH

A = "ch08_10/"
CREAM = C.CREAM
INK = C.AMBER_DARK
_SAFE_BOTTOM = CAPTION_SAFE_BOTTOM_BUFF + 0.25

play_rehook_beat = partial(
    _play_rehook_beat,
    cue_key="rehook.ch09_practical_wall",
    text="المفاجأة بالتطبيق العملي",
    accent=CORAL,
    icon_name="exclamation-circle-fill",
    bottom_buff=1.55,
)


class S66NoExplanation(ThreeDScene):
    """One blank official answer sheet with ؟ paired with «بلا تفسير رسمي»."""
    def construct(self):
        p = bg(A + "empty_office.jpg", darken=0.56, tint=0.32,
               scrims=(("top", 0.76, 0.40), ("bottom", 0.82, 0.48),
                       ("left", 0.80, 0.62)))
        cw, ch = 4.4, 4.6
        halo = glow((251, 113, 133), width=6.0, alpha=110)
        halo._is_ambient_glow = True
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
        page_bundle = Group(answer_page)

        words = VGroup(
            big("بلا تفسير", size=84, color=C.CORAL_LIGHT),
            big("رسمي منشور", size=84, color=CREAM),
        ).arrange(DOWN, buff=0.28)
        fit(words, 6.0)
        layout = Group(words, page_bundle).arrange(RIGHT, buff=0.72)
        fit(layout, HEADLINE_MAX_WIDTH)
        if layout.height > 4.35:
            layout.scale_to_fit_height(4.35)
        layout.to_edge(DOWN, buff=_SAFE_BOTTOM)
        clamp_safe(layout)
        halo.move_to(answer_page.get_center())

        def go(scene):
            scene.play(q.animate.scale(1.14), run_time=0.42)
            scene.play(q.animate.scale(1 / 1.14), run_time=0.42)
            scene.play(answer_page.animate.scale(1.03), run_time=0.5)
            scene.play(answer_page.animate.scale(1 / 1.03), run_time=0.5)

        cine(self, p, head_q("ليش اختفت؟", size=76),
             [halo, answer_page, words], motion=go)


class S67Founded2003(ThreeDScene):
    """3D RTL timeline: 2003 founding -> 2015 merger -> 2026 name disappeared."""
    def construct(self):
        p = plate("datacenter2.jpg", darken=0.52, tint=0.50)
        tl = rtl_timeline_3d(
            [
                ("2003", "تأسيس الوزارة", GOLD),
                ("2015", "دمج بالتعليم", SKY),
                ("2026", "اختفاء اسم العلوم", CORAL),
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
        if tl.height > 4.20:
            tl.scale_to_fit_height(4.20)
        tl.to_edge(DOWN, buff=_SAFE_BOTTOM + 0.10)
        clamp_safe(tl)
        if tl.get_bottom()[1] < -2.50:
            tl.shift(UP * (-2.50 - tl.get_bottom()[1]))
        cine(self, p, headline("أقدم بهواي", size=68),
             [tl.rail, tl.connectors, tl.pillars, tl.nodes, tl.labels])


class S68Merged2015(ThreeDScene):
    """Reported ~11,000 staff (right) separated from the 2015 merger tower & portrait (left)."""
    def construct(self):
        p = plate("ch05_07/antar_square.jpg", darken=0.46, tint=0.42)
        approx = big("حوالي", size=50, color=CREAM)
        total = counter(11000, size=168, color=GOLD)
        who = big("موظف", size=58, color=CREAM)
        right_col = VGroup(approx, total, who).arrange(DOWN, buff=0.22)
        approx.align_to(total, RIGHT)

        sep = link([0, 1.85, 0], [0, -1.85, 0], GOLD, 0.5, 5)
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
        portrait = framed_portrait_clean(
            "حيدر العبادي.png", 2.05, 2.50, border=SKY, border_width=10, focus=(0.5, 0.24),
        )
        abadi_tag = big("حكومة العبادي", size=38, color=SKY)
        portrait_col = Group(portrait, abadi_tag).arrange(DOWN, buff=0.12)
        year = bignum("2015", size=90, color=CREAM)
        merged = big("دمج بالتعليم العالي", size=44, color=CREAM)
        top_left = Group(tower_3d, portrait_col).arrange(RIGHT, buff=0.36)
        left_col = Group(top_left, year, merged).arrange(DOWN, buff=0.20)

        layout = Group(left_col, sep, right_col).arrange(RIGHT, buff=0.55)
        fit(layout, HEADLINE_MAX_WIDTH)
        if layout.height > 4.35:
            layout.scale_to_fit_height(4.35)
        layout.to_edge(DOWN, buff=_SAFE_BOTTOM)
        clamp_safe(layout)
        cine(self, p, headline("وزارة العلوم والتكنولوجيا", size=62),
             [approx, total, who, sep, tower_3d, portrait, abadi_tag, year, merged],
             motion=count_motion(total, 11000, 1.4))


class S69NineYears(ThreeDScene):
    """~9 years without a law between 2015 merger (right) and 2024 Law 17 (left)."""
    def construct(self):
        p = plate("s69_nine_years_limbo.jpg", darken=0.48, tint=0.40)
        y1 = VGroup(
            bignum("2015", size=104, color=CORAL),
            big("الدمج", size=50, color=CORAL),
        ).arrange(DOWN, buff=0.24)
        y2 = VGroup(
            bignum("2024", size=104, color=TEAL),
            rtl_row(big("قانون", size=50, color=TEAL),
                    bignum("17", size=74, color=TEAL), buff=0.2),
        ).arrange(DOWN, buff=0.24)
        dots_row = VGroup(*[Dot(radius=0.075, color=GOLD) for _ in range(9)]).arrange(LEFT, buff=0.65)
        span = VGroup(
            link(dots_row.get_right(), dots_row.get_left(), GOLD, 0.35, 5),
            dots_row,
        )
        nine = counter(9, size=220, color=GOLD)
        hero = rtl_row(big("نحو", size=68, color=CREAM), nine,
                       big("سنين", size=68, color=CREAM), buff=0.38)
        lab = big("بلا قانون", size=64, color=CORAL)
        mid_col = VGroup(hero, span, lab).arrange(DOWN, buff=0.42)

        layout = rtl_row(y1, mid_col, y2, buff=0.35)
        fit(layout, HEADLINE_MAX_WIDTH)
        if layout.height > 4.35:
            layout.scale_to_fit_height(4.35)
        layout.to_edge(DOWN, buff=_SAFE_BOTTOM)
        clamp_safe(layout)
        cine(self, p, headline("الفجوة القانونية", size=68),
             [y1, hero, y2, span, lab], motion=count_motion(nine, 9, 1.1))


class S70Law17(ThreeDScene):
    """Law 17 of 2024 on the right forking to two box-free institutional outcomes."""
    def construct(self):
        p = plate("signing_directive_fix.jpg", darken=0.44, tint=0.44)
        num17 = bignum("17", size=190, color=GOLD)
        for layer in num17.submobjects:
            layer.submobjects[1].shift(LEFT * 0.42)
        law = rtl_row(big("قانون", size=58, color=CREAM), num17, buff=0.28)
        year = bignum("2024", size=92, color=CREAM)
        right_col = VGroup(law, year).arrange(DOWN, buff=0.32)

        def _outcome(title_txt, ic_name, accent):
            row_h = rtl_row(
                icon(ic_name, accent, 0.72),
                big(title_txt, size=44, color=accent),
                buff=0.26,
            )
            rule = divider(color=accent, width=3.8, stroke_width=4, opacity=0.85)
            return Group(row_h, rule).arrange(DOWN, buff=0.14, aligned_edge=RIGHT)

        res_top = _outcome("دمج مثبّت", "mortarboard-fill", TEAL)
        res_bot = _outcome("هيئة البحث العلمي", "beaker-fill", SKY)
        results = [res_top, res_bot]
        left_col = Group(*results).arrange(DOWN, buff=0.65, aligned_edge=RIGHT)

        layout = Group(left_col, right_col).arrange(RIGHT, buff=1.9)
        fit(layout, HEADLINE_MAX_WIDTH)
        if layout.height > 4.35:
            layout.scale_to_fit_height(4.35)
        layout.to_edge(DOWN, buff=_SAFE_BOTTOM)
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


class S71FourThousand(ThreeDScene):
    """Box-free ~4,000 staff & researchers beside the 2024-2026 bar."""
    def construct(self):
        p = plate("s71_four_thousand_researchers.jpg", darken=0.58, tint=0.42)
        approx = big("حوالي", size=48, color=CREAM)
        total = counter(4000, size=158, color=GOLD)
        who = big("موظف وباحث", size=52, color=CREAM)
        right_body = VGroup(approx, total, who).arrange(DOWN, buff=0.22)
        approx.align_to(total, RIGHT)

        y1 = bignum("2024", size=68, color=CREAM)
        y2 = bignum("2026", size=68, color=CREAM)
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

        layout = Group(left_col, right_body).arrange(RIGHT, buff=0.95)
        fit(layout, HEADLINE_MAX_WIDTH)
        if layout.height > 4.35:
            layout.scale_to_fit_height(4.35)
        layout.to_edge(DOWN, buff=_SAFE_BOTTOM)
        clamp_safe(layout)
        traveller = Dot(span_line.get_right(), radius=0.15, color=CREAM)

        def go(scene):
            count_motion(total, 4000, 1.2)(scene)
            scene.play(
                MoveAlongPath(traveller, Line(span_line.get_right(), span_line.get_left())),
                run_time=1.2,
            )

        cine(self, p, headline("ما لحگت تستقر", size=68),
             [right_body, y1, bar, traveller, y2], motion=go)


class S72Protests(ThreeDScene):
    """University of Baghdad gate with box-free bottom fears."""
    def construct(self):
        p = plate("univ_gate_baghdad.jpg", darken=0.46, tint=0.40)

        fear1 = big("بلا قانون منظّم", size=42, color=CREAM)
        fear2 = big("خوف على المخصصات", size=42, color=CORAL)
        mega = Group(
            glow((251, 113, 133), width=2.8, alpha=130),
            Circle(radius=0.48, fill_color=C.BG, fill_opacity=0.88,
                   stroke_color=CORAL, stroke_width=6),
            icon("megaphone-fill", CORAL, 0.60),
        )
        bottom_row = Group(fear2, mega, fear1).arrange(RIGHT, buff=0.42)
        if bottom_row.width > HEADLINE_MAX_WIDTH:
            bottom_row.scale_to_fit_width(HEADLINE_MAX_WIDTH)
        bottom_row.to_edge(DOWN, buff=_SAFE_BOTTOM)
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
             [fear1, mega, fear2], motion=go)


class S73PmGuarantee(ThreeDScene):
    """Box-free guarantee shot: Ali Al-Zaidi bordered portrait separated from «ضمانة / بقاء المخصصات / مو بقانون» (zero «رئيس الوزراء» on-screen; voiceover only)."""
    def construct(self):
        # Clean Baghdad architecture plate with strong dark contrast scrims
        p = bg(
            A + "baghdad_arches_fix2.jpg",
            darken=0.38,
            tint=0.46,
            scrims=(
                ("top", 0.92, 0.42),
                ("bottom", 0.95, 0.56),
                ("left", 0.78, 0.50),
                ("right", 0.78, 0.50),
            ),
        )

        # Right column: Ali Al-Zaidi bordered portrait + clean direct name (no box, no redundant title)
        portrait = framed_portrait_clean(
            "zaidi", 2.55, 3.00, border=GOLD, border_width=10, focus=(0.5, 0.22),
        )
        name_txt = big("علي الزيدي", size=48, color=CREAM)
        right_col = Group(portrait, name_txt).arrange(DOWN, buff=0.22)

        # Left column: «ضمانة» stamp + direct «بقاء المخصصات» + «مو بقانون» (no boxes, no PM title on-screen)
        stamp_text = big("ضمانة", size=44, color=CREAM)
        fit(stamp_text, 1.50)
        stamp = VGroup(
            Circle(radius=1.10, stroke_color=CORAL, stroke_width=10,
                   fill_color=C.CRIMSON_DARK, fill_opacity=0.92),
            Circle(radius=0.93, stroke_color=CORAL, stroke_width=4, fill_opacity=0),
            stamp_text,
        ).rotate(-0.1)
        allowances_txt = big("بقاء المخصصات", size=50, color=GOLD)
        missing = big("مو بقانون", size=50, color=CORAL)
        cross = VGroup(
            link([-0.22, 0.22, 0], [0.22, -0.22, 0], CORAL, 1, 11),
            link([0.22, 0.22, 0], [-0.22, -0.22, 0], CORAL, 1, 11),
        )
        missing_row = rtl_row(missing, cross, buff=0.30)
        left_col = Group(stamp, allowances_txt, missing_row).arrange(DOWN, buff=0.28)

        layout = Group(left_col, right_col).arrange(RIGHT, buff=1.15)
        fit(layout, HEADLINE_MAX_WIDTH)
        if layout.height > 4.35:
            layout.scale_to_fit_height(4.35)
        layout.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF + 0.25)
        clamp_safe(layout)

        def go(scene):
            scene.play(stamp.animate.scale(1.20), run_time=0.32)
            scene.play(stamp.animate.scale(1 / 1.20), run_time=0.32)
            scene.play(cross.animate.scale(1.22), run_time=0.35)
            scene.play(cross.animate.scale(1 / 1.22), run_time=0.35)

        cine(self, p, headline("ضمانة بتوجيه", size=68),
             [portrait, name_txt, stamp, allowances_txt, missing, cross], motion=go)


class S74CourtCase(ThreeDScene):
    """Reported court challenge (box-free text) paired with box-free transfer notice."""
    def construct(self):
        p = bg(A + "gavel.jpg", darken=0.44, tint=0.42,
               scrims=(("top", 0.88, 0.42), ("bottom", 0.90, 0.50),
                       ("right", 0.82, 0.58), ("left", 0.72, 0.52)))
        appeal_ic = icon("shield-exclamation", CORAL, 0.86)
        appeal_title = big("طعن قضائي منقول", size=46, color=CORAL)
        q = fit(big("شلون تنقل بقرار؟", size=46, color=GOLD), 4.6)
        right_col = Group(appeal_ic, appeal_title, q).arrange(DOWN, buff=0.30)

        hero = Group(
            icon("file-earmark-text-fill", GOLD, 0.86),
            big("قرار نقل منقول", size=46, color=CREAM),
            divider(color=GOLD, width=4.0, stroke_width=4, opacity=0.85),
            big("غير موثّق بنصه", size=40, color=GOLD),
        ).arrange(DOWN, buff=0.22)
        vdiv = link([0, 1.5, 0], [0, -1.5, 0], GOLD, 0.45, 4)
        row = Group(hero, vdiv, right_col).arrange(RIGHT, buff=0.55)
        if row.width > HEADLINE_MAX_WIDTH:
            row.scale_to_fit_width(HEADLINE_MAX_WIDTH)
        if row.height > 4.35:
            row.scale_to_fit_height(4.35)
        row.to_edge(DOWN, buff=_SAFE_BOTTOM)
        clamp_safe(row)

        def go(scene):
            scene.play(hero.animate.scale(1.06), run_time=0.45)
            scene.play(hero.animate.scale(1 / 1.06), run_time=0.45)
            scene.play(appeal_title.animate.scale(1.06), run_time=0.4)
            scene.play(appeal_title.animate.scale(1 / 1.06), run_time=0.4)

        cine(self, p, None, [appeal_ic, appeal_title, q, hero], motion=go)


class S76ResearchFuture(ThreeDScene):
    """Researcher + electron microscope with box-free bottom path from economic projects to fear."""
    def construct(self):
        p = plate("s76_scientific_research_future.jpg", darken=0.46, tint=0.40)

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
        bottom_grp.to_edge(DOWN, buff=_SAFE_BOTTOM)
        clamp_safe(bottom_grp)
        traveller = Dot(span_line.get_right(), radius=0.15, color=CREAM)
        halo = glow((240, 180, 41), width=6.0, alpha=80).to_edge(RIGHT, buff=1.5)
        halo._is_ambient_glow = True

        def go(scene):
            scene.play(
                MoveAlongPath(traveller, Line(span_line.get_right(), span_line.get_left())),
                run_time=1.3,
            )
            scene.play(fear.animate.scale(1.12), run_time=0.4)
            scene.play(fear.animate.scale(1 / 1.12), run_time=0.4)
            play_rehook_beat(scene, cue_key="rehook.ch09_practical_wall")

        cine(self, p, head_q("مصير البحث مفتوح؟", size=68),
             [halo, projects, path, traveller, fear], motion=go)
