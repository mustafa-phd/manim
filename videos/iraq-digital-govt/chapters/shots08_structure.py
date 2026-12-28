"""Chapter 8 (S54-S65) — ministry structure & institutional transfer choreography.

Ground-up boxless editorial RTL rebuild: crisp hairline vertical/horizontal dividers,
architectural grids, convergence diagrams, monumental hero typography, strict 10%
margins / 80% safe canvas, and Primary > Secondary RTL hierarchy.
"""
from __future__ import annotations

from functools import partial

from episode_facts import RESEARCH_AUTHORITY_STAFF_AR
from manim import DOWN, LEFT, RIGHT, UP, Dot, Group, Line, VGroup

from chapters._helpers import (
    ar_paragraph,
    ar_title,
    ch08_plate as plate,
    cine_graph_hud as cine,
    decree_chip,
    rtl_grid,
    rtl_row,
    rtl_stack,
)
from components import ShotScene
from components.arabic import ar
from components.badges import divider
from components.charts import animate_speedometer_gauge, speedometer_gauge
from components.realmedia import bg, card
from components.shot_helpers import (
    _pulse_seq,
    play_rehook_beat as _play_rehook_beat,
    pulse,
    shot_big as big,
)
from components.tokens import C
from pipeline.common import CORAL, GOLD, SKY, TEAL, VIOLET

A = "ch08_10/"
CREAM = C.CREAM
SOFT = C.TEXT_SOFT
HAIRLINE = "#B8A6D9"

play_rehook_beat = partial(
    _play_rehook_beat,
    cue_key="rehook.ch08_turning_point",
    text="نقطة التحوّل بالقصة",
    accent=GOLD,
    icon_name="lightning-charge-fill",
    bottom_buff=1.55,
)


def _ch08_v_hairline(height: float = 3.2, color: str = HAIRLINE, stroke_width: float = 2.4, opacity: float = 0.65) -> Line:
    return Line(UP * (height / 2.0), DOWN * (height / 2.0), color=color, stroke_width=stroke_width, stroke_opacity=opacity)


def _ch08_accent_bar(height: float, color: str, stroke_width: float = 5.0) -> Line:
    return Line(UP * (height / 2.0), DOWN * (height / 2.0), color=color, stroke_width=stroke_width, stroke_opacity=0.95)


def _ch08_editorial_column(
    heading: str,
    *,
    body: str | None = None,
    items: list[str] | None = None,
    accent: str = GOLD,
    col_width: float = 5.0,
    heading_size: int = 50,
    body_size: int = 38,
    body_color: str = CREAM,
    item_buff: float = 0.24,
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
    parts: list = [h_mob]
    if items:
        for txt in items:
            dot = Dot(radius=0.075, color=accent)
            lbl = ar_title(
                txt,
                size=body_size,
                color=body_color,
                max_width=col_width - 0.65,
                alignment="RIGHT",
                strict_single_line=True,
            )
            parts.append(rtl_row(dot, lbl, buff=0.18))
    elif body:
        p_mob = ar_paragraph(
            body,
            max_width=col_width - 0.35,
            size=body_size,
            color=body_color,
            alignment="RIGHT",
            line_buff=0.22,
        )
        parts.append(p_mob)
    content = rtl_stack(*parts, buff=item_buff, aligned_edge=RIGHT)
    bar = _ch08_accent_bar(max(1.35, content.height + 0.12), accent)
    return rtl_row(bar, content, buff=0.24, aligned_edge=UP)


class S54NotFromZero(ShotScene):
    """Boxless 3-column monumental stat layout (5 | 7 | ?) with vertical hairlines and bottom decree anchor."""

    def construct(self):
        p = plate("baghdad_nasa.jpg", darken=0.40, tint=0.50)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الوزارة ما انبنت من الصفر",
            accent=GOLD,
            title_size=52,
        )

        def _stat_col(val: str, lbl: str, accent: str) -> VGroup:
            num_mob = ar(val, size=104, color=accent)
            lbl_mob = ar_title(lbl, size=40, color=CREAM, max_width=3.20, alignment="CENTER", strict_single_line=True)
            rule = divider(color=accent, width=1.60, stroke_width=4.0, opacity=0.90)
            return VGroup(num_mob, rule, lbl_mob).arrange(DOWN, buff=0.18)

        c1 = _stat_col("5", "جهات", SKY)
        c2 = _stat_col("7", "مجالات", TEAL)
        c3 = _stat_col("؟", "شركة", CORAL)
        d1 = _ch08_v_hairline(height=2.60)
        d2 = _ch08_v_hairline(height=2.60)
        stats_row = rtl_row(c1, d1, c2, d2, c3, buff=0.72)

        top_rule = divider(color=GOLD, width=11.0, stroke_width=2.0, opacity=0.45)
        decree = decree_chip(size=38, num_size=46)
        source_note = big("ضم 5 جهات وتشكيلات قائمة", size=38, color=SKY)
        footer = rtl_row(decree, source_note, buff=0.30)
        footer_block = Group(top_rule, footer).arrange(DOWN, buff=0.20, aligned_edge=RIGHT)

        body = Group(stats_row, footer_block).arrange(DOWN, buff=0.58)
        grid.place_in_body(body, header_mob=hdr, gap=0.24, valign="BOTTOM")

        def go(scene):
            scene.play(_pulse_seq((c1, c2, c3), scale=1.06))

        cine(self, p, None, [hdr, c1, d1, c2, d2, c3, footer_block], motion=go)


class S55SevenDirectorates(ShotScene):
    """Boxless 3-column architectural taxonomy (المالية | التقنية | الحماية) with vertical hairlines."""

    def construct(self):
        p = plate("s55_seven_directorates_org.jpg", darken=0.38, tint=0.54)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "سبع مجالات بثلاث مجموعات",
            accent=GOLD,
            title_size=50,
        )

        col1 = _ch08_editorial_column(
            "المالية",
            items=["الاقتصاد", "المدفوعات", "الحوكمة"],
            accent=TEAL,
            col_width=3.45,
            heading_size=50,
            body_size=38,
            item_buff=0.32,
        )
        col2 = _ch08_editorial_column(
            "التقنية",
            items=["الذكاء", "الابتكار"],
            accent=SKY,
            col_width=3.30,
            heading_size=50,
            body_size=38,
            item_buff=0.32,
        )
        col3 = _ch08_editorial_column(
            "الحماية",
            items=["السيبراني", "البيانات"],
            accent=CORAL,
            col_width=3.30,
            heading_size=50,
            body_size=38,
            item_buff=0.32,
        )
        h_div = max(col1.height, col2.height, col3.height) + 0.15
        d1 = _ch08_v_hairline(height=h_div)
        d2 = _ch08_v_hairline(height=h_div)
        row = rtl_row(col1, d1, col2, d2, col3, buff=0.46, aligned_edge=UP)
        grid.place_in_body(row, header_mob=hdr, gap=0.28)

        def go(scene):
            pulse(col1, col2, col3)(scene)
            play_rehook_beat(scene, cue_key="rehook.ch08_turning_point")

        cine(self, p, None, [hdr, col1, d1, col2, d2, col3], motion=go)


class S56TheCompany(ShotScene):
    """Commanding 2-column editorial split: large institutional photo on RIGHT, boxless question on LEFT."""

    def construct(self):
        p = bg(
            A + "baghdad_clean.jpg",
            darken=0.28,
            tint=0.58,
            scrims=(("top", 0.92, 0.42), ("bottom", 0.92, 0.52)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الشركة العامة للأنظمة",
            accent=GOLD,
            title_size=48,
        )

        photo = card(
            A + "office_night_fix.jpg",
            width=4.65,
            ratio=0.68,
            darken=0.95,
            tint=0.06,
            rim=(240, 180, 41),
        )
        status = ar_title("نظام حكومي", size=40, color=TEAL, max_width=4.60, alignment="RIGHT", strict_single_line=True)
        right_col = Group(photo, status).arrange(DOWN, buff=0.18, aligned_edge=RIGHT)

        vdiv = _ch08_v_hairline(height=3.80, color=GOLD, stroke_width=2.6, opacity=0.70)

        left_col = _ch08_editorial_column(
            "شنو ينتقل؟",
            body="ملاكات وأصول ومقرات — لو ماكو نقل مقرر؟",
            accent=CORAL,
            col_width=5.65,
            heading_size=50,
            body_size=38,
            item_buff=0.34,
        )
        layout = rtl_row(right_col, vdiv, left_col, buff=0.40)
        grid.place_in_body(layout, header_mob=hdr, gap=0.22)

        def go(scene):
            scene.play(_pulse_seq((right_col, left_col), scale=1.04))

        cine(self, p, None, [hdr, photo, status, vdiv, left_col], motion=go)


class S57StaffWithoutAssets(ShotScene):
    """Full-width boxless split (كامل؟ RIGHT vs جزئي؟ LEFT) anchored by a large central uncertainty dial."""

    def construct(self):
        p = bg(
            A + "dawn_baghdad.jpg",
            darken=0.42,
            tint=0.46,
            scrims=(("top", 0.90, 0.42), ("bottom", 0.92, 0.52)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "شگد ينتقل فعلياً؟",
            accent=GOLD,
            title_size=50,
        )

        right_col = _ch08_editorial_column(
            "كامل؟",
            body="نقل الملاكات والأصول",
            accent=GOLD,
            col_width=3.60,
            heading_size=52,
            body_size=38,
            item_buff=0.26,
        )
        center_gauge = speedometer_gauge(
            50,
            "غير معلنة",
            value_text="؟",
            is_percent=False,
            radius=1.52,
            size="hero",
            color=GOLD,
            value_size=68,
            label_size=38,
        )
        left_col = _ch08_editorial_column(
            "جزئي؟",
            body="صلاحيات ومهام مجزّأة",
            accent=CORAL,
            col_width=3.60,
            heading_size=52,
            body_size=38,
            item_buff=0.26,
        )
        row = rtl_row(right_col, center_gauge, left_col, buff=0.36)
        grid.place_in_body(row, header_mob=hdr, gap=0.20)

        def go(scene):
            scene.play(animate_speedometer_gauge(center_gauge, 50, start_value=15, run_time=0.9))

        cine(self, p, None, [hdr, right_col, center_gauge, left_col], motion=go)


class S59WhereFrom(ShotScene):
    """Clean Manim convergence architecture diagram showing the 5 transferred entities."""

    def construct(self):
        p = plate("ch11_14/baghdad_skyline.jpg", darken=0.38, tint=0.50)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "منين إجت الجهات الخمس؟",
            accent=GOLD,
            title_size=50,
        )

        # Top target hub bar spanning 80% safe width
        hub_label = ar_title(
            "الوزارة الجديدة  ·  5 جهات منقولة",
            size=40,
            color=GOLD,
            max_width=10.6,
            alignment="CENTER",
            strict_single_line=True,
        )
        hub_beam = divider(color=GOLD, width=10.8, stroke_width=3.5, opacity=0.88)
        hub = VGroup(hub_label, hub_beam).arrange(DOWN, buff=0.14)

        pmo_col = _ch08_editorial_column(
            "رئاسة الوزراء",
            items=[
                "التحول الرقمي",
                "الذكاء الاصطناعي",
                "الأمن السيبراني",
            ],
            accent=TEAL,
            col_width=5.10,
            heading_size=46,
            body_size=38,
            item_buff=0.26,
        )
        other_col = _ch08_editorial_column(
            "الأمن والتعليم",
            items=[
                "البيانات الجغرافية",
                "البحث العلمي",
            ],
            accent=GOLD,
            col_width=5.10,
            heading_size=46,
            body_size=38,
            item_buff=0.26,
        )
        vdiv = _ch08_v_hairline(height=max(pmo_col.height, other_col.height) + 0.10)
        branches = rtl_row(pmo_col, vdiv, other_col, buff=0.50, aligned_edge=UP)

        body = VGroup(hub, branches).arrange(DOWN, buff=0.38)
        grid.place_in_body(body, header_mob=hdr, gap=0.20)

        # Crisp vertical connector stems from hub beam down to each branch
        y_beam = hub_beam.get_y()
        y_top_branch = branches.get_top()[1] + 0.06
        stem_r = Line(
            [pmo_col.get_center()[0], y_beam, 0],
            [pmo_col.get_center()[0], y_top_branch, 0],
            color=TEAL,
            stroke_width=3.0,
            stroke_opacity=0.85,
        )
        stem_l = Line(
            [other_col.get_center()[0], y_beam, 0],
            [other_col.get_center()[0], y_top_branch, 0],
            color=GOLD,
            stroke_width=3.0,
            stroke_opacity=0.85,
        )

        def go(scene):
            scene.play(_pulse_seq((pmo_col, other_col), scale=1.04))

        cine(self, p, None, [hdr, hub, stem_r, stem_l, pmo_col, vdiv, other_col], motion=go)


class S60BuiltOnTransferred(ShotScene):
    """Boxless 2-column editorial split: جهات قائمة (RIGHT) | مدموجة؟ (LEFT)."""

    def construct(self):
        p = plate("servers_corridor.jpg", darken=0.44, tint=0.46)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "دائرة وحدها لو مدموجة؟",
            accent=GOLD,
            title_size=50,
        )

        right_col = _ch08_editorial_column(
            "جهات قائمة",
            body="الذكاء والأمن بملاكات قائمة ومستقلة",
            accent=VIOLET,
            col_width=5.10,
            heading_size=54,
            body_size=38,
            item_buff=0.34,
        )
        left_col = _ch08_editorial_column(
            "مدموجة؟",
            body="البيانات والابتكار بهيكل غير منشور",
            accent=GOLD,
            col_width=5.10,
            heading_size=54,
            body_size=38,
            item_buff=0.34,
        )
        vdiv = _ch08_v_hairline(height=3.40)
        comp = rtl_row(right_col, vdiv, left_col, buff=0.52, aligned_edge=UP)
        grid.place_in_body(comp, header_mob=hdr, gap=0.34)

        def go(scene):
            scene.play(_pulse_seq((right_col, left_col), scale=1.04))

        cine(self, p, None, [hdr, right_col, vdiv, left_col], motion=go)


class S61ToolsExisted(ShotScene):
    """Architectural roof beam uniting 5 existing tools on ONE horizontal band -> boxless 2-column split."""

    def construct(self):
        p = plate("bridge_night.jpg", darken=0.42, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "أدوات موجودة بسقف واحد",
            accent=GOLD,
            title_size=50,
        )

        tool_specs = (
            ("التحول", TEAL),
            ("الذكاء", VIOLET),
            ("الأمن", CORAL),
            ("البيانات", SKY),
            ("البحث", GOLD),
        )
        tool_nodes = []
        for label, col in tool_specs:
            dot = Dot(radius=0.09, color=col)
            lbl = ar_title(label, size=38, color=CREAM, max_width=2.1, alignment="CENTER", strict_single_line=True)
            tool_nodes.append(rtl_row(dot, lbl, buff=0.12))
        tools_band = rtl_row(*tool_nodes, buff=0.38)
        roof_beam = divider(color=GOLD, width=10.8, stroke_width=4.0, opacity=0.92)
        roof_section = VGroup(tools_band, roof_beam).arrange(DOWN, buff=0.22)

        right_col = _ch08_editorial_column(
            "تكامل",
            body="أدوار واضحة تحت سقف واحد",
            accent=TEAL,
            col_width=4.95,
            heading_size=50,
            body_size=38,
            item_buff=0.26,
        )
        left_col = _ch08_editorial_column(
            "ازدواجية",
            body="عمل معزول وتضارب مهام",
            accent=CORAL,
            col_width=4.95,
            heading_size=50,
            body_size=38,
            item_buff=0.26,
        )
        vdiv = _ch08_v_hairline(height=2.35)
        outcomes = rtl_row(right_col, vdiv, left_col, buff=0.40, aligned_edge=UP)

        body = VGroup(roof_section, outcomes).arrange(DOWN, buff=0.42)
        grid.place_in_body(body, header_mob=hdr, gap=0.26)

        def go(scene):
            scene.play(_pulse_seq((tools_band, right_col, left_col), scale=1.04))

        cine(self, p, None, [hdr, tools_band, roof_beam, right_col, vdiv, left_col], motion=go)


class S62NameShrunk(ShotScene):
    """Boxless split-page comparison: Parliament full name (RIGHT) vs shortened website name (LEFT)."""

    def construct(self):
        p = plate("s62_ministry_name_shrunk.jpg", darken=0.40, tint=0.50)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الاسم المختفي بالواجهة",
            accent=CORAL,
            title_size=50,
        )

        # RIGHT: Full parliament-voted name
        r_head = ar_title("البرلمان", size=50, color=GOLD, max_width=5.35, alignment="RIGHT", strict_single_line=True)
        r_line1 = ar_title("الاقتصاد والحوكمة", size=38, color=CREAM, max_width=5.35, alignment="RIGHT", strict_single_line=True)
        r_line2 = ar_title("والعلوم والتكنولوجيا", size=38, color=TEAL, max_width=5.35, alignment="RIGHT", strict_single_line=True)
        r_content = rtl_stack(r_head, r_line1, r_line2, buff=0.26, aligned_edge=RIGHT)
        r_bar = _ch08_accent_bar(max(2.3, r_content.height + 0.14), GOLD)
        right_col = rtl_row(r_bar, r_content, buff=0.20, aligned_edge=UP)

        # LEFT: Website shortened name with dropped words highlighted
        l_head = ar_title("الموقع", size=50, color=CORAL, max_width=4.80, alignment="RIGHT", strict_single_line=True)
        l_line1 = ar_title("الاقتصاد والحوكمة", size=38, color=CREAM, max_width=4.80, alignment="RIGHT", strict_single_line=True)
        l_dropped = ar_title("بدون العلوم", size=38, color=CORAL, max_width=4.80, alignment="RIGHT", strict_single_line=True)
        strike = Line(
            l_dropped.get_left() + LEFT * 0.06,
            l_dropped.get_right() + RIGHT * 0.06,
            color=CORAL,
            stroke_width=3.0,
            stroke_opacity=0.80,
        )
        l_dropped_grp = VGroup(l_dropped, strike)
        l_content = rtl_stack(l_head, l_line1, l_dropped_grp, buff=0.26, aligned_edge=RIGHT)
        l_bar = _ch08_accent_bar(max(2.3, l_content.height + 0.14), CORAL)
        left_col = rtl_row(l_bar, l_content, buff=0.20, aligned_edge=UP)

        vdiv = _ch08_v_hairline(height=3.30)
        comp = rtl_row(right_col, vdiv, left_col, buff=0.34, aligned_edge=UP)
        grid.place_in_body(comp, header_mob=hdr, gap=0.34)

        def go(scene):
            scene.play(_pulse_seq((right_col, left_col), scale=1.04))

        cine(self, p, None, [hdr, right_col, vdiv, left_col], motion=go)


class S65NotCosmetic(ShotScene):
    """Monumental RESEARCH_AUTHORITY_STAFF_AR hero stat on RIGHT + vertical divider + flowing RTL explanation on LEFT."""

    def construct(self):
        p = plate("researcher_fix2.jpg", darken=0.40, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "اختفاء الاسم مو شكلي",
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

        vdiv = _ch08_v_hairline(height=3.40)

        left_col = _ch08_editorial_column(
            "أهمية الاسم",
            body=f"يربط {RESEARCH_AUTHORITY_STAFF_AR} موظف وباحث بالوزارة واختفى بلا تفسير رسمي",
            accent=CORAL,
            col_width=5.40,
            heading_size=48,
            body_size=38,
            item_buff=0.30,
        )

        comp = rtl_row(right_col, vdiv, left_col, buff=0.48)
        grid.place_in_body(comp, header_mob=hdr, gap=0.30)

        def go(scene):
            scene.play(_pulse_seq((right_col, left_col), scale=1.04))

        cine(self, p, None, [hdr, right_col, vdiv, left_col], motion=go)
