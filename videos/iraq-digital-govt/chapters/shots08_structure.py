"""Chapter 8 (S54-S65) — ministry structure & institutional transfer choreography.

Wave 30F ground-up studio RTL rebuild using `RTLGrid`, `glass_card`, `card_row`,
`comparison_columns`, `kpi_row_rtl`, `kpi_badge`, `gauge_rtl`, and 1.33x `icon_badge`.
"""
from __future__ import annotations

from functools import partial

from episode_facts import RESEARCH_AUTHORITY_STAFF_AR
from manim import DOWN, RIGHT, UP, Group

from chapters._helpers import (
    ch08_plate as plate,
    cine_graph_hud as cine,
    comparison_columns,
    decree_chip,
    equalize_card_heights,
    gauge_rtl,
    glass_card,
    kpi_badge,
    rtl_grid,
    rtl_row,
)
from components import ShotScene
from components.arabic import ar
from components.badges import divider, icon_badge
from components.cards import card_row
from components.icons import paired_icon_height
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

play_rehook_beat = partial(
    _play_rehook_beat,
    cue_key="rehook.ch08_turning_point",
    text="نقطة التحوّل بالقصة",
    accent=GOLD,
    icon_name="lightning-charge-fill",
    bottom_buff=1.55,
)


class S54NotFromZero(ShotScene):
    """Three translucent RTL KPI badges (5 bodies, 7 fields, ? company) + decree 590 source strip."""

    def construct(self):
        p = plate("baghdad_nasa.jpg", darken=0.44, tint=0.44)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الوزارة ما انبنت من الصفر",
            accent=GOLD,
            title_size=50,
        )
        badges = [
            kpi_badge("5", "جهات", accent=SKY, icon_name="building-fill", value_size=56, width=3.55, opacity=0.82),
            kpi_badge("7", "مجالات", accent=TEAL, icon_name="diagram-3-fill", value_size=56, width=3.55, opacity=0.82),
            kpi_badge("؟", "شركة", accent=CORAL, icon_name="question-circle-fill", value_size=56, width=3.55, opacity=0.82),
        ]
        kpis = card_row(badges, buff=0.16, aligned_edge=UP, rtl=True)
        decree = decree_chip(size=38, num_size=44)
        source_note = big("ضم 5 جهات وتشكيلات قائمة", size=38, color=SKY)
        footer = rtl_row(decree, source_note, buff=0.32)
        body = Group(kpis, footer).arrange(DOWN, buff=0.36, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.28)

        def go(scene):
            scene.play(_pulse_seq(badges, scale=1.05))

        cine(self, p, None, [hdr, *badges, footer], motion=go)


class S55SevenDirectorates(ShotScene):
    """Seven work fields organized into three height-equalized bulleted RTL glass cards + mid-video re-hook."""

    def construct(self):
        p = plate("s55_seven_directorates_org.jpg", darken=0.40, tint=0.52)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "سبع مجالات بثلاث مجموعات",
            accent=GOLD,
            title_size=48,
        )
        cards = [
            glass_card(
                "المالية",
                bullets=["الاقتصاد", "المدفوعات", "الحوكمة"],
                accent=TEAL,
                icon_name="cash-coin",
                width=3.55,
                min_height=2.85,
                title_size=38,
                body_size=38,
                opacity=0.82,
                content_align="top",
            ),
            glass_card(
                "التقنية",
                bullets=["الذكاء", "الابتكار"],
                accent=SKY,
                icon_name="cpu-fill",
                width=3.55,
                min_height=2.85,
                title_size=38,
                body_size=38,
                opacity=0.82,
                content_align="top",
            ),
            glass_card(
                "الحماية",
                bullets=["السيبراني", "البيانات"],
                accent=CORAL,
                icon_name="shield-lock-fill",
                width=3.55,
                min_height=2.85,
                title_size=38,
                body_size=38,
                opacity=0.82,
                content_align="top",
            ),
        ]
        row = card_row(cards, buff=0.14, aligned_edge=UP, rtl=True)
        grid.place_in_body(row, header_mob=hdr, gap=0.22)

        def go(scene):
            pulse(*cards)(scene)
            play_rehook_beat(scene, cue_key="rehook.ch08_turning_point")

        cine(self, p, None, [hdr, row], motion=go)


class S56TheCompany(ShotScene):
    """General Company for Electronic Systems: framed building card on right, transfer questions on left."""

    def construct(self):
        p = bg(
            A + "baghdad_clean.jpg",
            darken=0.24,
            tint=0.60,
            scrims=(("top", 0.92, 0.42), ("bottom", 0.92, 0.52)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الشركة العامة للأنظمة",
            accent=GOLD,
            title_size=46,
        )
        photo = card(
            A + "office_night_fix.jpg",
            width=3.85,
            ratio=0.58,
            darken=0.96,
            tint=0.06,
            rim=(240, 180, 41),
        )
        status = big("نظام حكومي", size=38, color=TEAL)
        right_col = Group(photo, status).arrange(DOWN, buff=0.20, aligned_edge=RIGHT)

        left_card = glass_card(
            "شنو ينتقل؟",
            body="ملاكات وأصول ومقرات — لو ماكو نقل مقرر؟",
            accent=CORAL,
            icon_name="question-circle-fill",
            width=6.55,
            min_height=2.60,
            title_size=40,
            body_size=38,
            content_align="top",
        )
        grid.split(right_col, left_card, buff=0.35, header_mob=hdr, gap=0.20)

        def go(scene):
            scene.play(_pulse_seq((status, left_card), scale=1.04))

        cine(self, p, None, [hdr, photo, status, left_card], motion=go)


class S57StaffWithoutAssets(ShotScene):
    """Unknown transfer share 3D gauge flanked by equalized full-transfer vs partial-transfer RTL cards."""

    def construct(self):
        p = bg(
            A + "dawn_baghdad.jpg",
            darken=0.48,
            tint=0.38,
            scrims=(("top", 0.88, 0.42), ("bottom", 0.90, 0.52)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "شگد ينتقل فعلياً؟",
            accent=GOLD,
            title_size=48,
        )
        right_card = glass_card(
            "كامل؟",
            body="نقل الملاكات والأصول",
            accent=GOLD,
            icon_name="check-circle-fill",
            width=4.05,
            min_height=2.30,
            title_size=38,
            body_size=38,
            content_align="top",
        )
        center_gauge = gauge_rtl(
            50,
            "غير معلنة",
            value_text="؟",
            is_percent=False,
            radius=0.82,
            stroke_width=16.0,
            color=GOLD,
            value_size=56,
            label_size=38,
        )
        center_gauge.ring.lint_ignore = True
        left_card = glass_card(
            "جزئي؟",
            body="صلاحيات ومهام مجزّأة",
            accent=CORAL,
            icon_name="question-circle-fill",
            width=4.05,
            min_height=2.30,
            title_size=38,
            body_size=38,
            content_align="top",
        )
        equalize_card_heights([right_card, left_card])
        grid.columns(right_card, center_gauge, left_card, buff=0.22, header_mob=hdr, gap=0.20, aligned_edge=None)

        def go(scene):
            scene.play(center_gauge.ring.animate.scale(1.08), run_time=0.45)
            scene.play(center_gauge.ring.animate.scale(1 / 1.08), run_time=0.45)

        cine(self, p, None, [hdr, right_card, center_gauge, left_card], motion=go)


class S59WhereFrom(ShotScene):
    """Five transferred bodies grouped by their three institutional origins in equalized bulleted RTL cards."""

    def construct(self):
        p = plate("ch11_14/baghdad_skyline.jpg", darken=0.42, tint=0.46)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "منين إجت الجهات الخمس؟",
            accent=GOLD,
            title_size=48,
        )
        cards = [
            glass_card(
                "الوزراء",
                bullets=["مكتب الوزراء", "التحول والأمن"],
                accent=TEAL,
                icon_name="building-fill",
                width=3.55,
                min_height=2.70,
                title_size=38,
                body_size=38,
                opacity=0.82,
                content_align="top",
            ),
            glass_card(
                "الأمن",
                bullets=["الأمن القومي", "الجغرافية"],
                accent=SKY,
                icon_name="geo-alt-fill",
                width=3.55,
                min_height=2.70,
                title_size=38,
                body_size=38,
                opacity=0.82,
                content_align="top",
            ),
            glass_card(
                "التعليم",
                bullets=["التعليم العالي", "البحث العلمي"],
                accent=GOLD,
                icon_name="mortarboard-fill",
                width=3.55,
                min_height=2.70,
                title_size=38,
                body_size=38,
                opacity=0.82,
                content_align="top",
            ),
        ]
        row = card_row(cards, buff=0.14, aligned_edge=UP, rtl=True)
        grid.place_in_body(row, header_mob=hdr, gap=0.22)

        def go(scene):
            scene.play(_pulse_seq(cards, scale=1.04))

        cine(self, p, None, [hdr, row], motion=go)


class S60BuiltOnTransferred(ShotScene):
    """Comparison columns: standalone transferred directorates vs merged work fields."""

    def construct(self):
        p = plate("servers_corridor.jpg", darken=0.52, tint=0.38)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "دائرة وحدها لو مدموجة؟",
            accent=GOLD,
            title_size=48,
        )
        right_col = glass_card(
            "جهات قائمة",
            body="الذكاء والأمن بملاكات قائمة",
            accent=VIOLET,
            icon_name="cpu-fill",
            width=5.45,
            min_height=2.30,
            title_size=38,
            body_size=38,
            content_align="top",
        )
        left_col = glass_card(
            "مدموجة؟",
            body="البيانات والابتكار بهيكل غير منشور",
            accent=GOLD,
            icon_name="diagram-3-fill",
            width=5.45,
            min_height=2.30,
            title_size=38,
            body_size=38,
            content_align="top",
        )
        comp = card_row([right_col, left_col], buff=0.28, aligned_edge=UP, rtl=True)
        grid.place_in_body(comp, header_mob=hdr, gap=0.22)

        def go(scene):
            scene.play(_pulse_seq((right_col, left_col), scale=1.04))

        cine(self, p, None, [hdr, right_col, left_col], motion=go)


class S61ToolsExisted(ShotScene):
    """Five existing tools with 1.33x styled icon_badges gathered under one roof + clear vs overlap outcomes."""

    def construct(self):
        p = plate("bridge_night.jpg", darken=0.46, tint=0.44)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "أدوات موجودة بسقف واحد",
            accent=GOLD,
            title_size=48,
        )
        tool_specs = (
            ("globe2", "التحول", TEAL),
            ("cpu-fill", "الذكاء", VIOLET),
            ("shield-lock-fill", "الأمن", CORAL),
            ("database-fill", "البيانات", SKY),
            ("mortarboard-fill", "البحث", GOLD),
        )
        tools = []
        for ic_name, label, col in tool_specs:
            lbl = ar(label, size=38, color=CREAM)
            badge = icon_badge(
                ic_name,
                col,
                size=paired_icon_height(lbl, min_height=0.52, max_height=0.62),
                shape="rounded",
            )
            tools.append(Group(badge, lbl).arrange(DOWN, buff=0.06))
        tools_row = rtl_row(*tools, buff=0.46)
        roof_rule = divider(color=GOLD, width=10.6, stroke_width=4, opacity=0.90)

        outcomes = card_row(
            [
                glass_card(
                    "تكامل",
                    body="أدوار واضحة تحت سقف واحد",
                    accent=TEAL,
                    icon_name="check-circle-fill",
                    width=5.25,
                    min_height=1.25,
                    title_size=38,
                    body_size=38,
                    opacity=0.82,
                    content_align="top",
                ),
                glass_card(
                    "ازدواجية",
                    body="عمل معزول وتضارب مهام",
                    accent=CORAL,
                    icon_name="exclamation-triangle-fill",
                    width=5.25,
                    min_height=1.25,
                    title_size=38,
                    body_size=38,
                    opacity=0.82,
                    content_align="top",
                ),
            ],
            buff=0.30,
            aligned_edge=UP,
            rtl=True,
        )
        body = Group(tools_row, roof_rule, outcomes).arrange(DOWN, buff=0.14)
        grid.place_in_body(body, header_mob=hdr, gap=0.14)

        def go(scene):
            scene.play(_pulse_seq(tools, scale=1.06))

        cine(self, p, None, [hdr, tools_row, roof_rule, outcomes], motion=go)


class S62NameShrunk(ShotScene):
    """Parliament-voted full ministry name vs shortened official website name."""

    def construct(self):
        p = plate("s62_ministry_name_shrunk.jpg", darken=0.42, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الاسم المختفي بالواجهة",
            accent=CORAL,
            title_size=46,
        )
        comp = comparison_columns(
            "البرلمان",
            "الموقع",
            right_body="الاقتصاد والحوكمة والعلوم والتكنولوجيا",
            left_body="الاقتصاد والحوكمة بدون العلوم",
            right_accent=GOLD,
            left_accent=CORAL,
            right_icon="building-fill",
            left_icon="globe2",
            col_width=5.45,
            min_height=2.30,
            buff=0.28,
        )
        grid.place_in_body(comp, header_mob=hdr, gap=0.18)

        def go(scene):
            scene.play(_pulse_seq((comp.right_col, comp.left_col), scale=1.04))

        cine(self, p, None, [hdr, comp.right_col, comp.left_col], motion=go)


class S65NotCosmetic(ShotScene):
    """Why the missing Science & Technology name matters to ~4,000 staff & researchers."""

    def construct(self):
        p = plate("researcher_fix2.jpg", darken=0.44, tint=0.44)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "اختفاء الاسم مو شكلي",
            accent=GOLD,
            title_size=48,
        )
        kpi = kpi_badge(
            RESEARCH_AUTHORITY_STAFF_AR,
            "موظف وباحث",
            accent=GOLD,
            icon_name="people-fill",
            value_size=42,
            label_size=38,
            width=5.05,
            opacity=0.82,
        )
        detail = glass_card(
            "أهمية الاسم",
            body="يربط نحو 4,000 موظف وباحث بالوزارة واختفى بلا تفسير",
            accent=CORAL,
            icon_name="link-45deg",
            width=5.45,
            min_height=2.40,
            title_size=38,
            body_size=38,
            content_align="top",
        )
        row = card_row([kpi, detail], buff=0.22, aligned_edge=UP, rtl=True)
        grid.place_in_body(row, header_mob=hdr, gap=0.22)

        def go(scene):
            scene.play(_pulse_seq((kpi, detail), scale=1.05))

        cine(self, p, None, [hdr, kpi, detail], motion=go)
