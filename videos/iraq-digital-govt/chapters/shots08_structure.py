"""Chapter 8 (S54-S65) — ministry structure & institutional transfer choreography.

Ground-up studio RTL rebuild using Wave 25B `RTLGrid`, translucent `glass_card`,
`comparison_columns`, `kpi_row_rtl`, `kpi_badge`, `gauge_rtl`, and `icon_label_block`.
"""
from __future__ import annotations

from functools import partial

from manim import DOWN, RIGHT, UP, Group, LaggedStart, Succession, ThreeDScene

from chapters._helpers import (
    ch08_plate as plate,
    cine_graph_hud as cine,
    comparison_columns,
    decree_chip,
    gauge_rtl,
    glass_card,
    kpi_badge,
    kpi_row_rtl,
    rtl_grid,
    rtl_row,
)
from components.arabic import ar
from components.badges import divider
from components.realmedia import bg, card
from components.shot_helpers import (
    play_rehook_beat as _play_rehook_beat,
    pulse,
    shot_big as big,
)
from components.sync import ShotScene
from components.tokens import C
from pipeline.common import CORAL, GOLD, SKY, TEAL, VIOLET, icon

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


def _pulse_seq(mobs, scale: float = 1.04, run_time: float = 1.2):
    """Native LaggedStart pulse for settled studio cards."""
    return LaggedStart(
        *[
            Succession(
                m.animate.scale(scale),
                m.animate.scale(1.0 / scale),
            )
            for m in mobs
        ],
        lag_ratio=0.25,
        run_time=run_time,
    )


class S54NotFromZero(ShotScene, ThreeDScene):
    """Three translucent RTL KPI badges (5 bodies, 7 fields, ? company) + decree 590 source strip."""

    def construct(self):
        p = plate("baghdad_nasa.jpg", darken=0.44, tint=0.44)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الوزارة ما انبنت من الصفر",
            kicker="كتاب الأمانة العامة",
            accent=GOLD,
            title_size=50,
        )
        kpis = kpi_row_rtl(
            [
                {"value": "5", "label": "جهات منقولة", "accent": SKY, "icon_name": "building-fill"},
                {"value": "7", "label": "مجالات عمل", "accent": TEAL, "icon_name": "diagram-3-fill"},
                {"value": "؟", "label": "شركة قائمة", "accent": CORAL, "icon_name": "question-circle-fill"},
            ],
            buff=0.38,
            max_width=11.0,
            card_width=3.35,
            opacity=0.80,
        )
        decree = decree_chip(size=38, num_size=50)
        source_note = big("ضم خمس جهات وتشكيلات قائمة", size=38, color=SKY)
        footer = rtl_row(decree, source_note, buff=0.50)
        body = Group(kpis, footer).arrange(DOWN, buff=0.38, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.30)

        def go(scene):
            scene.play(_pulse_seq(kpis.badges, scale=1.05))

        cine(self, p, None, [hdr, *kpis.badges, footer], motion=go)


class S55SevenDirectorates(ShotScene, ThreeDScene):
    """Seven work fields organized into three equalized RTL glass cards + mid-video re-hook."""

    def construct(self):
        p = plate("s55_seven_directorates_org.jpg", darken=0.40, tint=0.52)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "سبع مجالات بثلاث مجموعات",
            kicker="مجالات عمل لا أسماء دوائر",
            accent=GOLD,
            title_size=48,
        )
        c_money = glass_card(
            "فلوس وخدمات",
            body="الاقتصاد · المدفوعات · الحوكمة",
            accent=TEAL,
            icon_name="cash-coin",
            width=3.35,
            min_height=2.35,
            max_height=3.20,
            title_size=38,
            body_size=38,
            accent_bar="both",
            content_align="top",
        )
        c_tech = glass_card(
            "تقنية وابتكار",
            body="الذكاء الاصطناعي · الابتكار",
            accent=SKY,
            icon_name="cpu-fill",
            width=3.35,
            min_height=2.35,
            max_height=3.20,
            title_size=38,
            body_size=38,
            accent_bar="both",
            content_align="top",
        )
        c_sec = glass_card(
            "حماية وبيانات",
            body="الأمن السيبراني · البيانات",
            accent=CORAL,
            icon_name="shield-lock-fill",
            width=3.35,
            min_height=2.35,
            max_height=3.20,
            title_size=38,
            body_size=38,
            accent_bar="both",
            content_align="top",
        )
        cols = grid.columns(c_money, c_tech, c_sec, buff=0.20, header_mob=hdr, gap=0.18, aligned_edge=UP)

        def go(scene):
            pulse(c_money, c_tech, c_sec)(scene)
            play_rehook_beat(scene, cue_key="rehook.ch08_turning_point")

        cine(self, p, None, [hdr, cols], motion=go)


class S56TheCompany(ShotScene, ThreeDScene):
    """General Company for Electronic Systems: framed building card on right, transfer questions on left."""

    def construct(self):
        p = bg(
            "baghdad_clean.jpg",
            darken=0.24,
            tint=0.60,
            scrims=(("top", 0.92, 0.42), ("bottom", 0.92, 0.52)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الشركة العامة للأنظمة",
            kicker="تابعة لوزارة الصناعة · 15 كانون الأول",
            accent=GOLD,
            title_size=50,
        )
        photo = card(
            A + "office_night_fix.jpg",
            width=4.35,
            ratio=0.54,
            darken=0.96,
            tint=0.06,
            rim=(240, 180, 41),
        )
        status = big("عقد نظام حكومي", size=38, color=TEAL)
        right_col = Group(photo, status).arrange(DOWN, buff=0.26, aligned_edge=RIGHT)

        left_card = glass_card(
            "شنو ينتقل؟",
            bullets=[
                "ملاكاتها وأصولها ومقراتها؟",
                "لو ماكو نقل مقرر أصلاً؟",
            ],
            accent=CORAL,
            icon_name="question-circle-fill",
            width=6.05,
            min_height=3.05,
            title_size=40,
            body_size=38,
            accent_bar="both",
            content_align="top",
        )
        grid.split(right_col, left_card, buff=0.42, header_mob=hdr, gap=0.28)

        def go(scene):
            scene.play(_pulse_seq((status, left_card), scale=1.04))

        cine(self, p, None, [hdr, photo, status, left_card], motion=go)


class S57StaffWithoutAssets(ShotScene, ThreeDScene):
    """Unknown transfer share 3D gauge flanked by full-transfer vs partial-transfer RTL glass cards."""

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
            kicker="حدود النقل لكل جهة غير معلنة",
            accent=GOLD,
            title_size=48,
        )
        right_card = glass_card(
            "ينتقل بالكامل؟",
            body="الملاكات والأصول والمقرات",
            accent=GOLD,
            icon_name="check-circle-fill",
            width=3.45,
            min_height=2.15,
            max_height=3.05,
            title_size=38,
            body_size=38,
            accent_bar="both",
            content_align="top",
        )
        center_gauge = gauge_rtl(
            50,
            "نسبة غير معلنة",
            value_text="؟",
            is_percent=False,
            radius=0.82,
            stroke_width=15.0,
            color=GOLD,
            value_size=56,
            label_size=38,
        )
        center_gauge.ring.lint_ignore = True
        left_card = glass_card(
            "لو جزء يبقى؟",
            body="تبعية معلّقة وصلاحيات مجزّأة",
            accent=CORAL,
            icon_name="question-circle-fill",
            width=3.45,
            min_height=2.15,
            max_height=3.05,
            title_size=38,
            body_size=38,
            accent_bar="both",
            content_align="top",
        )
        grid.columns(right_card, center_gauge, left_card, buff=0.20, header_mob=hdr, gap=0.18, aligned_edge=None)

        def go(scene):
            scene.play(center_gauge.ring.animate.scale(1.08), run_time=0.45)
            scene.play(center_gauge.ring.animate.scale(1 / 1.08), run_time=0.45)

        cine(self, p, None, [hdr, right_card, center_gauge, left_card], motion=go)


class S59WhereFrom(ShotScene, ThreeDScene):
    """Five transferred bodies grouped by their three institutional origins in clean RTL cards."""

    def construct(self):
        p = plate("ch11_14/baghdad_skyline.jpg", darken=0.42, tint=0.46)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "منين إجت الجهات الخمس؟",
            kicker="ثلاثة مصادر مؤسسية للضم",
            accent=GOLD,
            title_size=48,
        )
        pm_card = glass_card(
            "مكتب الوزراء",
            body="التحول والذكاء والأمن",
            accent=TEAL,
            icon_name="building-fill",
            width=3.85,
            min_height=2.15,
            max_height=3.05,
            title_size=38,
            body_size=38,
            accent_bar="both",
            content_align="top",
        )
        ns_card = glass_card(
            "الأمن القومي",
            body="البيانات الجغرافية",
            accent=SKY,
            icon_name="geo-alt-fill",
            width=3.40,
            min_height=2.15,
            max_height=3.05,
            title_size=38,
            body_size=38,
            accent_bar="both",
            content_align="top",
        )
        he_card = glass_card(
            "التعليم العالي",
            body="هيئة البحث العلمي",
            accent=GOLD,
            icon_name="mortarboard-fill",
            width=3.20,
            min_height=2.15,
            max_height=3.05,
            title_size=38,
            body_size=38,
            accent_bar="both",
            content_align="top",
        )
        cols = grid.columns(
            pm_card,
            ns_card,
            he_card,
            buff=0.22,
            header_mob=hdr,
            gap=0.20,
            aligned_edge=UP,
            equalize_heights=True,
        )

        def go(scene):
            scene.play(_pulse_seq((pm_card, ns_card, he_card), scale=1.04))

        cine(self, p, None, [hdr, cols], motion=go)


class S60BuiltOnTransferred(ShotScene, ThreeDScene):
    """Comparison columns: standalone transferred directorates vs merged work fields."""

    def construct(self):
        p = plate("servers_corridor.jpg", darken=0.52, tint=0.38)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "دائرة وحدها لو مدموجة؟",
            kicker="الكتاب المنقول دمج بعض المجالات",
            accent=GOLD,
            title_size=48,
        )
        comp = comparison_columns(
            "جهات قائمة",
            "مجالات مدموجة؟",
            right_body="الذكاء والأمن والتحول بملاكات قائمة",
            left_body="الابتكار والبيانات بهيكل غير منشور",
            right_accent=VIOLET,
            left_accent=GOLD,
            right_icon="cpu-fill",
            left_icon="diagram-3-fill",
            col_width=5.25,
            min_height=2.10,
            max_height=3.10,
            buff=0.28,
        )
        grid.place_in_body(comp, header_mob=hdr, gap=0.18)

        def go(scene):
            scene.play(_pulse_seq((comp.right_col, comp.left_col), scale=1.04))

        cine(self, p, None, [hdr, comp.right_col, comp.left_col], motion=go)


class S61ToolsExisted(ShotScene, ThreeDScene):
    """Five existing tools gathered under one roof with clear-mandate vs overlap outcomes."""

    def construct(self):
        p = plate("bridge_night.jpg", darken=0.46, tint=0.44)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "أدوات موجودة بسقف واحد",
            kicker="الجديد هو جمعها بوزارة وحدة",
            accent=GOLD,
            title_size=48,
        )
        tools = [
            Group(icon("globe2", TEAL, 0.42), ar("التحول", size=38, color=CREAM)).arrange(DOWN, buff=0.10),
            Group(icon("cpu-fill", VIOLET, 0.42), ar("الذكاء", size=38, color=CREAM)).arrange(DOWN, buff=0.10),
            Group(icon("shield-lock-fill", CORAL, 0.42), ar("الأمن", size=38, color=CREAM)).arrange(DOWN, buff=0.10),
            Group(icon("database-fill", SKY, 0.42), ar("البيانات", size=38, color=CREAM)).arrange(DOWN, buff=0.10),
            Group(icon("mortarboard-fill", GOLD, 0.42), ar("البحث", size=38, color=CREAM)).arrange(DOWN, buff=0.10),
        ]
        tools_row = rtl_row(*tools, buff=0.45)
        roof_rule = divider(color=GOLD, width=10.2, stroke_width=4, opacity=0.90)

        outcomes = comparison_columns(
            "قوة وتكامل",
            "تداخل وازدواج",
            right_body="صلاحيات وأدوار واضحة",
            left_body="عمل معزول بين الجهات",
            right_accent=TEAL,
            left_accent=CORAL,
            right_icon="check-circle-fill",
            left_icon="exclamation-triangle-fill",
            col_width=5.15,
            min_height=1.55,
            max_height=2.15,
            buff=0.30,
        )
        body = Group(tools_row, roof_rule, outcomes).arrange(DOWN, buff=0.20)
        grid.place_in_body(body, header_mob=hdr, gap=0.18)

        def go(scene):
            scene.play(_pulse_seq(tools, scale=1.06))

        cine(self, p, None, [hdr, tools_row, roof_rule, outcomes], motion=go)


class S62NameShrunk(ShotScene, ThreeDScene):
    """Parliament-voted full ministry name vs shortened official website name."""

    def construct(self):
        p = plate("s62_ministry_name_shrunk.jpg", darken=0.42, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الاسم المختفي بالواجهة",
            kicker="تصويت 15 تشرين الأول مقابل الموقع",
            accent=CORAL,
            title_size=50,
        )
        comp = comparison_columns(
            "البرلمان",
            "الموقع",
            right_items=[
                "الاقتصاد والحوكمة",
                "والعلوم والتكنولوجيا",
            ],
            left_items=[
                "الاقتصاد والحوكمة",
                "بدون العلوم والتكنولوجيا",
            ],
            right_accent=GOLD,
            left_accent=CORAL,
            right_icon="building-fill",
            left_icon="globe2",
            col_width=5.30,
            min_height=2.80,
            buff=0.42,
        )
        grid.place_in_body(comp, header_mob=hdr, gap=0.30)

        def go(scene):
            scene.play(_pulse_seq((comp.right_col, comp.left_col), scale=1.04))

        cine(self, p, None, [hdr, comp.right_col, comp.left_col], motion=go)


class S65NotCosmetic(ShotScene, ThreeDScene):
    """Why the missing Science & Technology name matters to ~4,000 staff & researchers."""

    def construct(self):
        p = plate("researcher_fix2.jpg", darken=0.44, tint=0.44)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "اختفاء الاسم مو شكلي",
            kicker="الاسم رابط مباشر لكوادر الهيئة",
            accent=GOLD,
            title_size=48,
        )
        kpi = kpi_badge(
            "4,000",
            "موظف وباحث",
            unit="حوالي",
            accent=GOLD,
            icon_name="people-fill",
            value_size=68,
            label_size=38,
            width=4.15,
            opacity=0.82,
        )
        detail = glass_card(
            "ليش يهمّهم الاسم؟",
            body="يربطهم بالوزارة واختفى بلا تفسير",
            accent=CORAL,
            icon_name="link-45deg",
            width=5.65,
            min_height=2.20,
            max_height=3.15,
            title_size=40,
            body_size=38,
            accent_bar="both",
            content_align="top",
        )
        grid.split(kpi, detail, buff=0.30, header_mob=hdr, gap=0.18)

        def go(scene):
            scene.play(_pulse_seq((kpi, detail), scale=1.05))

        cine(self, p, None, [hdr, kpi, detail], motion=go)
