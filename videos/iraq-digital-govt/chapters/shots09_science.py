"""Chapter 9 (S66-S76) — Ministry of Science & Technology history and legal gap.

Ground-up boxless editorial RTL rebuild: monumental hero typography, full-width 80%
architectural timelines, commanding 2:3 portraits on RIGHT, crisp hairline dividers,
strict 10% margins, and zero dark-purple card clutter.
"""
from __future__ import annotations

from functools import partial

from episode_facts import (
    RESEARCH_AUTHORITY_STAFF_2015_AR,
    RESEARCH_AUTHORITY_STAFF_AR,
)
from manim import DOWN, LEFT, RIGHT, UP, Circle, Dot, Group, Line, VGroup

from chapters._helpers import (
    ar_paragraph,
    ar_title,
    ch08_plate as plate,
    cine_graph_hud as cine,
    framed_portrait_clean,
    rtl_grid,
    rtl_row,
    rtl_stack,
)
from components import ShotScene
from components.arabic import ar
from components.badges import divider
from components.realmedia import bg
from components.shot_helpers import (
    _pulse_seq,
    play_rehook_beat as _play_rehook_beat,
)
from components.tokens import C
from pipeline.common import CORAL, GOLD, SKY, TEAL

A = "ch08_10/"
CREAM = C.CREAM
HAIRLINE = "#B8A6D9"

play_rehook_beat = partial(
    _play_rehook_beat,
    cue_key="rehook.ch09_practical_wall",
    text="المفاجأة بالتطبيق العملي",
    accent=CORAL,
    icon_name="exclamation-circle-fill",
    bottom_buff=1.55,
)


def _ch09_v_hairline(height: float = 3.3, color: str = HAIRLINE, stroke_width: float = 2.4, opacity: float = 0.65) -> Line:
    return Line(UP * (height / 2.0), DOWN * (height / 2.0), color=color, stroke_width=stroke_width, stroke_opacity=opacity)


def _ch09_accent_bar(height: float, color: str, stroke_width: float = 5.0) -> Line:
    return Line(UP * (height / 2.0), DOWN * (height / 2.0), color=color, stroke_width=stroke_width, stroke_opacity=0.95)


def _ch09_editorial_column(
    heading: str,
    body: str,
    *,
    accent: str = GOLD,
    col_width: float = 5.10,
    heading_size: int = 52,
    body_size: int = 38,
    body_color: str = CREAM,
    buff: float = 0.30,
) -> VGroup:
    """Boxless RTL editorial column anchored by a crisp right-edge accent rule."""
    h_mob = ar_title(
        heading,
        size=heading_size,
        color=accent,
        max_width=col_width - 0.35,
        alignment="RIGHT",
        strict_single_line=True,
    )
    p_mob = ar_paragraph(
        body,
        max_width=col_width - 0.35,
        size=body_size,
        color=body_color,
        alignment="RIGHT",
        line_buff=0.22,
    )
    content = rtl_stack(h_mob, p_mob, buff=buff, aligned_edge=RIGHT)
    bar = _ch09_accent_bar(max(1.80, content.height + 0.14), accent)
    return rtl_row(bar, content, buff=0.24, aligned_edge=UP)


class S66NoExplanation(ShotScene):
    """Bold editorial split: monumental ؟ + بلا تفسير on RIGHT, crisp vertical divider, concise statement on LEFT."""

    def construct(self):
        p = plate("empty_office.jpg", darken=0.38, tint=0.52)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "ليش اختفى اسم العلوم؟",
            accent=CORAL,
            title_size=50,
        )

        q_hero = ar("؟", size=116, color=CORAL)
        q_rule = divider(color=CORAL, width=2.80, stroke_width=4.0, opacity=0.90)
        q_lbl = ar_title("بلا تفسير", size=44, color=CREAM, max_width=4.20, alignment="RIGHT", strict_single_line=True)
        right_col = rtl_stack(q_hero, q_rule, q_lbl, buff=0.20, aligned_edge=RIGHT)

        vdiv = _ch09_v_hairline(height=3.40)

        left_col = _ch09_editorial_column(
            "صمت رسمي",
            "اختفاء الاسم من الواجهة الرسمية بلا بيان يوضّح السبب",
            accent=GOLD,
            col_width=5.80,
            heading_size=48,
            body_size=38,
            buff=0.30,
        )
        comp = rtl_row(right_col, vdiv, left_col, buff=0.56)
        grid.place_in_body(comp, header_mob=hdr, gap=0.30)

        def go(scene):
            scene.play(_pulse_seq((right_col, left_col), scale=1.04))

        cine(self, p, None, [hdr, right_col, vdiv, left_col], motion=go)


class S67Founded2003(ShotScene):
    """Full-width 80% balanced architectural timeline (2003 -> 2015 -> 2026) over institutional Baghdad plate."""

    def construct(self):
        p = plate("datacenter2.jpg", darken=0.42, tint=0.52)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "قصة أقدم بهواي من 2026",
            accent=GOLD,
            title_size=50,
        )

        milestones = [
            ("2003", "تأسيس الوزارة", GOLD),
            ("2015", "دمج بالتعليم العالي", SKY),
            ("2026", "نقل واختفاء الاسم", CORAL),
        ]
        nodes: list[VGroup] = []
        for _yr, _desc, col in milestones:
            halo = Circle(radius=0.24, color=col, fill_color=col, fill_opacity=0.24, stroke_width=3.0)
            core = Circle(radius=0.11, color=col, fill_color=col, fill_opacity=1.0, stroke_width=0.0)
            nodes.append(VGroup(halo, core))
        # RTL chronological order: 2003 rightmost -> 2015 center -> 2026 leftmost
        VGroup(*nodes).arrange(LEFT, buff=3.10)
        rail = Line(
            nodes[0].get_center(),
            nodes[-1].get_center(),
            color=GOLD,
            stroke_width=4.0,
            stroke_opacity=0.80,
        )

        labels: list[VGroup] = []
        for idx, (yr, desc, col) in enumerate(milestones):
            yr_mob = ar(yr, size=66, color=col)
            desc_mob = ar_title(
                desc,
                size=38,
                color=CREAM,
                max_width=5.40,
                alignment="CENTER",
                strict_single_line=True,
            )
            if idx == 1:
                yr_mob.next_to(nodes[idx], DOWN, buff=0.28)
                desc_mob.next_to(yr_mob, DOWN, buff=0.14)
            else:
                desc_mob.next_to(nodes[idx], UP, buff=0.26)
                yr_mob.next_to(desc_mob, UP, buff=0.14)
            labels.append(VGroup(yr_mob, desc_mob))

        tl = VGroup(rail, *nodes, *labels)
        grid.place_in_body(tl, header_mob=hdr, gap=0.28)

        def go(scene):
            scene.play(_pulse_seq(labels, scale=1.04))

        cine(self, p, None, [hdr, rail, *nodes, *labels], motion=go)


class S68Merged2015(ShotScene):
    """Commanding 2:3 Haider al-Abadi portrait on RIGHT + boxless editorial typography on LEFT."""

    def construct(self):
        p = plate("ch05_07/antar_square.jpg", darken=0.40, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "دمج 2015 بالتعليم العالي",
            accent=SKY,
            title_size=50,
        )

        portrait = framed_portrait_clean(
            "حيدر العبادي.png",
            width=2.92,
            height=4.38,
            border=SKY,
            border_width=10,
            focus=(0.5, 0.22),
        )

        hero_num = ar("11,000", size=88, color=GOLD)
        hero_lbl = ar_title("موظف للتعليم العالي", size=40, color=CREAM, max_width=6.80, alignment="RIGHT", strict_single_line=True)
        h_div = divider(color=SKY, width=6.60, stroke_width=2.6, opacity=0.75)
        name_line = ar_title("حيدر العبادي", size=44, color=SKY, max_width=6.80, alignment="RIGHT", strict_single_line=True)
        sub_line = ar_title("إلغاء الوزارة 2016", size=38, color=CREAM, max_width=6.80, alignment="RIGHT", strict_single_line=True)

        _ = RESEARCH_AUTHORITY_STAFF_2015_AR
        left_col = rtl_stack(hero_num, hero_lbl, h_div, name_line, sub_line, buff=0.22, aligned_edge=RIGHT)
        grid.speaker_split(portrait, left_col, buff=0.58, header_mob=hdr, gap=0.18)

        def go(scene):
            scene.play(_pulse_seq((hero_num, name_line), scale=1.04))

        cine(self, p, None, [hdr, portrait, left_col], motion=go)


class S69NineYears(ShotScene):
    """Full-width 9-year span/bridge timeline: 2015 الدمج (RIGHT) -> 9 سنين (CENTER) -> 2024 القانون (LEFT)."""

    def construct(self):
        p = plate("s69_nine_years_limbo.jpg", darken=0.42, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "نحو تسع سنين بلا قانون",
            accent=CORAL,
            title_size=52,
        )

        # Right anchor: 2015 الدمج
        r_yr = ar("2015", size=64, color=CORAL)
        r_lbl = ar_title("الدمج", size=38, color=CREAM, max_width=2.8, alignment="CENTER", strict_single_line=True)
        right_anchor = VGroup(r_yr, r_lbl).arrange(DOWN, buff=0.16)

        # Center monumental gap indicator: 9 سنين
        c_num = ar("9", size=108, color=GOLD)
        c_unit = ar_title("سنين بلا قانون", size=38, color=GOLD, max_width=4.6, alignment="CENTER", strict_single_line=True)
        center_gap = VGroup(c_num, c_unit).arrange(DOWN, buff=0.12)

        # Left anchor: 2024 القانون
        l_yr = ar("2024", size=64, color=TEAL)
        l_lbl = ar_title("القانون", size=38, color=CREAM, max_width=2.8, alignment="CENTER", strict_single_line=True)
        left_anchor = VGroup(l_yr, l_lbl).arrange(DOWN, buff=0.16)

        # Arrange RTL: 2015 rightmost, 9 center, 2024 leftmost
        top_row = rtl_row(right_anchor, center_gap, left_anchor, buff=0.62, aligned_edge=DOWN)
        # Span bridge bar cleanly beneath all three blocks (zero text strike-through, zero static move_to)
        bridge_y = top_row.get_bottom()[1] - 0.34
        r_dot = Dot(point=[right_anchor.get_center()[0], bridge_y, 0], radius=0.15, color=CORAL)
        l_dot = Dot(point=[left_anchor.get_center()[0], bridge_y, 0], radius=0.15, color=TEAL)
        bridge_line = Line(
            l_dot.get_center(),
            r_dot.get_center(),
            color=CORAL,
            stroke_width=4.5,
            stroke_opacity=0.85,
        )
        bridge_grp = VGroup(bridge_line, r_dot, l_dot)
        timeline = VGroup(top_row, bridge_grp)
        grid.place_in_body(timeline, header_mob=hdr, gap=0.28)

        def go(scene):
            scene.play(_pulse_seq((right_anchor, center_gap, left_anchor), scale=1.05))

        cine(self, p, None, [hdr, bridge_grp, right_anchor, center_gap, left_anchor], motion=go)


class S70Law17(ShotScene):
    """Boxless legislative split: 1 · تثبيت الدمج (RIGHT) | 2 · هيئة البحث (LEFT)."""

    def construct(self):
        p = plate("signing_directive_fix.jpg", darken=0.40, tint=0.50)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "قانون 17… نتيجتان",
            accent=GOLD,
            title_size=50,
        )

        right_col = _ch09_editorial_column(
            "1 · تثبيت الدمج",
            "حسم الدمج بالتعليم العالي بنص تشريعي رسمي",
            accent=TEAL,
            col_width=5.10,
            heading_size=50,
            body_size=38,
            buff=0.34,
        )
        left_col = _ch09_editorial_column(
            "2 · هيئة البحث",
            "تأسيس هيئة البحث العلمي مرتبطة بالتعليم العالي",
            accent=SKY,
            col_width=5.10,
            heading_size=50,
            body_size=38,
            buff=0.34,
        )
        vdiv = _ch09_v_hairline(height=3.40)
        comp = rtl_row(right_col, vdiv, left_col, buff=0.52, aligned_edge=UP)
        grid.place_in_body(comp, header_mob=hdr, gap=0.32)

        def go(scene):
            scene.play(_pulse_seq((right_col, left_col), scale=1.04))

        cine(self, p, None, [hdr, right_col, vdiv, left_col], motion=go)


class S71FourThousand(ShotScene):
    """Monumental RESEARCH_AUTHORITY_STAFF_AR + موظف وباحث on RIGHT, vertical divider, comparison note on LEFT."""

    def construct(self):
        p = plate("s71_four_thousand_researchers.jpg", darken=0.44, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "هيئة البحث ما لحگت تستقر",
            accent=GOLD,
            title_size=50,
        )

        hero_num = ar_title(
            RESEARCH_AUTHORITY_STAFF_AR,
            size=62,
            color=GOLD,
            max_width=4.60,
            alignment="RIGHT",
            strict_single_line=True,
        )
        hero_rule = divider(color=GOLD, width=3.20, stroke_width=4.0, opacity=0.90)
        hero_lbl = ar_title("موظف وباحث", size=42, color=CREAM, max_width=4.60, alignment="RIGHT", strict_single_line=True)
        right_col = rtl_stack(hero_num, hero_rule, hero_lbl, buff=0.24, aligned_edge=RIGHT)

        vdiv = _ch09_v_hairline(height=3.40)

        _ = RESEARCH_AUTHORITY_STAFF_AR
        left_col = _ch09_editorial_column(
            "ملاحظة منهجية",
            "رقما 11 ألف و4 آلاف لسنتين — بلا جدول ملاك منشور",
            accent=SKY,
            col_width=5.40,
            heading_size=48,
            body_size=38,
            buff=0.30,
        )
        comp = rtl_row(right_col, vdiv, left_col, buff=0.48)
        grid.place_in_body(comp, header_mob=hdr, gap=0.30)

        def go(scene):
            scene.play(_pulse_seq((right_col, left_col), scale=1.04))

        cine(self, p, None, [hdr, right_col, vdiv, left_col], motion=go)


class S72Protests(ShotScene):
    """Boxless 2-column split: أسباب الرفض (RIGHT) | المخاوف (LEFT) with crisp vertical divider."""

    def construct(self):
        p = plate("univ_gate_baghdad.jpg", darken=0.40, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "احتجاجات الكوادر بالجادرية",
            accent=CORAL,
            title_size=50,
        )

        right_col = _ch09_editorial_column(
            "أسباب الرفض",
            "نقل بلا قانون خاص أو تعديل تشريعي من البرلمان",
            accent=CORAL,
            col_width=5.10,
            heading_size=52,
            body_size=38,
            buff=0.34,
        )
        left_col = _ch09_editorial_column(
            "المخاوف",
            "خشية فقد المخصصات والدرجات بلا جدول ملاك",
            accent=GOLD,
            col_width=5.10,
            heading_size=52,
            body_size=38,
            buff=0.34,
        )
        vdiv = _ch09_v_hairline(height=3.40)
        comp = rtl_row(right_col, vdiv, left_col, buff=0.52, aligned_edge=UP)
        grid.place_in_body(comp, header_mob=hdr, gap=0.32)

        def go(scene):
            scene.play(_pulse_seq((right_col, left_col), scale=1.04))

        cine(self, p, None, [hdr, right_col, vdiv, left_col], motion=go)


class S73PmGuarantee(ShotScene):
    """Enlarged 2:3 Ali al-Zaidi portrait on RIGHT with caption + boxless editorial statement on LEFT."""

    def construct(self):
        p = bg(
            A + "baghdad_arches_fix2.jpg",
            darken=0.36,
            tint=0.48,
            scrims=(("top", 0.92, 0.42), ("bottom", 0.95, 0.56)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "ضمانة بتوجيه… مو بقانون",
            accent=CORAL,
            title_size=50,
        )

        portrait = framed_portrait_clean(
            "علي الزيدي.png",
            width=2.66,
            height=3.99,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.22),
        )
        caption = ar_title("علي الزيدي", size=38, color=GOLD, max_width=3.20, alignment="CENTER", strict_single_line=True)
        right_unit = Group(portrait, caption).arrange(DOWN, buff=0.14)

        left_col = _ch09_editorial_column(
            "توجيه 28 تشرين الأول",
            "توجيه إداري ببقاء المخصصات والحقوق — لكنه ليس قانوناً ملزماً",
            accent=CORAL,
            col_width=6.95,
            heading_size=50,
            body_size=38,
            buff=0.34,
        )
        grid.speaker_split(right_unit, left_col, buff=0.58, header_mob=hdr, gap=0.16)

        def go(scene):
            scene.play(_pulse_seq((right_unit, left_col), scale=1.04))

        cine(self, p, None, [hdr, right_unit, left_col], motion=go)


class S74CourtCase(ShotScene):
    """Boxless 2-column editorial split: طعن منقول (RIGHT) | دستورياً؟ (LEFT)."""

    def construct(self):
        p = bg(
            A + "gavel.jpg",
            darken=0.40,
            tint=0.48,
            scrims=(("top", 0.88, 0.42), ("bottom", 0.90, 0.52)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الاختبار القانوني لنقل الهيئة",
            accent=CORAL,
            title_size=48,
        )

        right_col = _ch09_editorial_column(
            "طعن منقول",
            "أنباء عن طعن قضائي بلا رقم دعوى منشور",
            accent=CORAL,
            col_width=5.10,
            heading_size=52,
            body_size=38,
            buff=0.34,
        )
        left_col = _ch09_editorial_column(
            "دستورياً؟",
            "هل يُنقل كيان تأسس بقانون عبر قرار إداري؟",
            accent=GOLD,
            col_width=5.10,
            heading_size=52,
            body_size=38,
            buff=0.34,
        )
        vdiv = _ch09_v_hairline(height=3.40)
        comp = rtl_row(right_col, vdiv, left_col, buff=0.52, aligned_edge=UP)
        grid.place_in_body(comp, header_mob=hdr, gap=0.32)

        def go(scene):
            scene.play(_pulse_seq((right_col, left_col), scale=1.04))

        cine(self, p, None, [hdr, right_col, vdiv, left_col], motion=go)


class S76ResearchFuture(ShotScene):
    """Boxless 2-column editorial split: توجه الوزارة (RIGHT) | التهميش (LEFT) + Ch09 re-hook."""

    def construct(self):
        p = plate("s76_scientific_research_future.jpg", darken=0.44, tint=0.46)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "مصير البحث العلمي مفتوح؟",
            accent=GOLD,
            title_size=48,
        )

        right_col = _ch09_editorial_column(
            "توجه الوزارة",
            "توجيه البحث العلمي نحو المشاريع والربح والإيرادات",
            accent=GOLD,
            col_width=5.10,
            heading_size=50,
            body_size=38,
            buff=0.34,
        )
        left_col = _ch09_editorial_column(
            "التهميش",
            "حصة العلوم والبحث الأساسي غير معلنة للآن",
            accent=CORAL,
            col_width=5.10,
            heading_size=50,
            body_size=38,
            buff=0.34,
        )
        vdiv = _ch09_v_hairline(height=3.40)
        comp = rtl_row(right_col, vdiv, left_col, buff=0.52, aligned_edge=UP)
        grid.place_in_body(comp, header_mob=hdr, gap=0.32)

        def go(scene):
            scene.play(_pulse_seq((right_col, left_col), scale=1.04))
            play_rehook_beat(scene, cue_key="rehook.ch09_practical_wall")

        cine(self, p, None, [hdr, right_col, vdiv, left_col], motion=go)
