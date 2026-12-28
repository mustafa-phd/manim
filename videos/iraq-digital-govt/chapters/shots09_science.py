"""Chapter 9 (S66-S76) — Ministry of Science & Technology history and legal gap.

Wave 30F ground-up studio RTL rebuild removing the manual top bar in S66,
aligning all speaker portraits to exact 2:3 official headshots, removing
cramped 3.20 height caps, and equalizing sibling cards via `card_row`.
"""
from __future__ import annotations

from functools import partial

from episode_facts import (
    RESEARCH_AUTHORITY_STAFF_2015_AR,
    RESEARCH_AUTHORITY_STAFF_AR,
)
from manim import DOWN, RIGHT, UP, Group

from chapters._helpers import (
    ch08_plate as plate,
    cine_graph_hud as cine,
    comparison_columns,
    framed_portrait_clean,
    glass_card,
    kpi_badge,
    progress_bar_rtl,
    rtl_grid,
    timeline_nodes_rtl,
)
from components import ShotScene
from components.cards import card_row
from components.realmedia import bg
from components.shot_helpers import (
    _pulse_seq,
    play_rehook_beat as _play_rehook_beat,
)
from components.tokens import OPACITY
from pipeline.common import CORAL, GOLD, SKY, TEAL

A = "ch08_10/"

play_rehook_beat = partial(
    _play_rehook_beat,
    cue_key="rehook.ch09_practical_wall",
    text="المفاجأة بالتطبيق العملي",
    accent=CORAL,
    icon_name="exclamation-circle-fill",
    bottom_buff=1.55,
)


class S66NoExplanation(ShotScene):
    """Clean ShotScene rebuild: official-response KPI plaque paired with RTL glass card (zero manual top bar)."""

    def construct(self):
        p = bg(
            A + "empty_office.jpg",
            darken=0.54,
            tint=0.36,
            scrims=(("top", 0.86, 0.42), ("bottom", 0.88, 0.50)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "ليش اختفى اسم العلوم؟",
            accent=CORAL,
            title_size=46,
        )
        right_card = glass_card(
            "بلا تفسير",
            body="اختفاء الاسم من الواجهة بلا بيان رسمي يوضّح السبب",
            accent=CORAL,
            icon_name="question-circle-fill",
            width=5.85,
            min_height=2.55,
            title_size=38,
            body_size=38,
            opacity=0.84,
            content_align="top",
        )
        answer_card = kpi_badge(
            "؟",
            "الجواب",
            accent=CORAL,
            icon_name="megaphone-fill",
            value_size=68,
            label_size=38,
            width=4.35,
            opacity=0.86,
        )
        row = card_row([right_card, answer_card], buff=0.32, aligned_edge=UP, rtl=True)
        grid.place_in_body(row, header_mob=hdr, gap=0.26)

        def go(scene):
            scene.play(_pulse_seq((right_card, answer_card), scale=1.05))

        cine(self, p, None, [hdr, right_card, answer_card], motion=go)


class S67Founded2003(ShotScene):
    """Vertical 3D RTL timeline: 2003 founding -> 2015 merger -> 2026 name disappearance."""

    def construct(self):
        p = plate("datacenter2.jpg", darken=0.48, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "قصة أقدم بهواي من 2026",
            accent=GOLD,
            title_size=48,
        )
        tl = timeline_nodes_rtl(
            [
                ("2003", "تأسيس وزارة العلوم والتكنولوجيا", GOLD),
                ("2015", "دمجها مع التعليم العالي", SKY),
                ("2026", "نقل الهيئة واختفاء الاسم", CORAL),
            ],
            orientation="vertical",
            accent=GOLD,
            max_item_width=9.8,
            label_size=38,
            tag_size=40,
            buff=0.24,
        )
        grid.place_in_body(tl, header_mob=hdr, gap=0.24, align="RIGHT", valign="CENTER")

        def go(scene):
            scene.play(_pulse_seq(tl.rows, scale=1.03))

        cine(self, p, None, [hdr, tl.rail, *tl.rows], motion=go)


class S68Merged2015(ShotScene):
    """2015 merger under Al-Abadi government: ~11,000 staff KPI + exact 2:3 bordered portrait."""

    def construct(self):
        p = plate("ch05_07/antar_square.jpg", darken=0.44, tint=0.44)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "دمج 2015 بالتعليم العالي",
            accent=SKY,
            title_size=48,
        )
        kpi = kpi_badge(
            RESEARCH_AUTHORITY_STAFF_2015_AR,
            "موظف للتعليم العالي",
            accent=GOLD,
            icon_name="people-fill",
            value_size=54,
            label_size=38,
            width=7.10,
            opacity=OPACITY.kpi,
        )
        note = glass_card(
            "حيدر العبادي",
            body="إلغاء الوزارة 2016",
            accent=SKY,
            icon_name="building-fill",
            width=7.10,
            min_height=1.95,
            title_size=40,
            body_size=38,
            opacity=OPACITY.glass,
        )
        left_col = Group(kpi, note).arrange(DOWN, buff=0.14, aligned_edge=RIGHT)
        portrait = framed_portrait_clean(
            "حيدر العبادي.png",
            width=2.60,
            height=3.90,
            border=SKY,
            border_width=10,
            focus=(0.5, 0.22),
        )
        grid.speaker_split(portrait, left_col, buff=0.50, header_mob=hdr, gap=0.20)

        def go(scene):
            scene.play(_pulse_seq((kpi, note), scale=1.04))

        cine(self, p, None, [hdr, kpi, note, portrait], motion=go)


class S69NineYears(ShotScene):
    """~9 years without a law between 2015 merger and 2024 Law 17."""

    def construct(self):
        p = plate("s69_nine_years_limbo.jpg", darken=0.46, tint=0.44)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "نحو تسع سنين بلا قانون",
            accent=CORAL,
            title_size=50,
        )
        badges = [
            kpi_badge("2015", "الدمج", accent=CORAL, icon_name="calendar-x-fill", value_size=48, width=3.50, opacity=0.82),
            kpi_badge("9", "انتظار", accent=GOLD, icon_name="hourglass-split", value_size=48, width=3.50, opacity=0.82),
            kpi_badge("2024", "القانون", accent=TEAL, icon_name="file-earmark-check-fill", value_size=48, width=3.50, opacity=0.82),
        ]
        kpis = card_row(badges, buff=0.16, aligned_edge=UP, rtl=True)
        span_bar = progress_bar_rtl(
            "الفجوة قبل القانون",
            1.0,
            value_text="9 سنين",
            color=CORAL,
            width=9.2,
            height=0.24,
            label_size=38,
        )
        body = Group(kpis, span_bar).arrange(DOWN, buff=0.28, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.20)

        def go(scene):
            scene.play(_pulse_seq(badges, scale=1.05))

        cine(self, p, None, [hdr, *badges, span_bar], motion=go)


class S70Law17(ShotScene):
    """Law 17 of 2024 (passed May, published 22 July) and its two institutional outcomes."""

    def construct(self):
        p = plate("signing_directive_fix.jpg", darken=0.44, tint=0.46)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "قانون 17… نتيجتان",
            accent=GOLD,
            title_size=48,
        )
        comp = comparison_columns(
            "تثبيت الدمج",
            "هيئة البحث",
            right_body="حسم الدمج بالتعليم بنص تشريعي رسمي",
            left_body="تأسيس هيئة البحث مرتبطة بالتعليم",
            right_accent=TEAL,
            left_accent=SKY,
            right_icon="mortarboard-fill",
            left_icon="beaker-fill",
            col_width=5.40,
            min_height=2.35,
            buff=0.30,
        )
        grid.place_in_body(comp, header_mob=hdr, gap=0.22)

        def go(scene):
            scene.play(_pulse_seq((comp.right_col, comp.left_col), scale=1.04))

        cine(self, p, None, [hdr, comp.right_col, comp.left_col], motion=go)


class S71FourThousand(ShotScene):
    """~4,000 staff & researchers in the new commission + methodological distinction from 2015."""

    def construct(self):
        p = plate("s71_four_thousand_researchers.jpg", darken=0.52, tint=0.44)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "هيئة البحث ما لحگت تستقر",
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
        method_card = glass_card(
            "ملاحظة",
            body="رقما 11 ألف و4 آلاف لسنتين — بلا جدول ملاك",
            accent=SKY,
            icon_name="clipboard-data-fill",
            width=5.45,
            min_height=2.45,
            title_size=38,
            body_size=38,
            content_align="top",
        )
        row = card_row([kpi, method_card], buff=0.22, aligned_edge=UP, rtl=True)
        grid.place_in_body(row, header_mob=hdr, gap=0.22)

        def go(scene):
            scene.play(_pulse_seq((kpi, method_card), scale=1.04))

        cine(self, p, None, [hdr, kpi, method_card], motion=go)


class S72Protests(ShotScene):
    """University of Baghdad Jadriya protests: clear RTL comparison of grievances & open status."""

    def construct(self):
        p = plate("univ_gate_baghdad.jpg", darken=0.44, tint=0.42)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "احتجاجات الكوادر بالجادرية",
            accent=CORAL,
            title_size=48,
        )
        right_col = glass_card(
            "أسباب الرفض",
            body="نقل بلا قانون خاص أو تعديل تشريعي",
            accent=CORAL,
            icon_name="megaphone-fill",
            width=5.45,
            min_height=2.35,
            title_size=38,
            body_size=38,
            content_align="top",
        )
        left_col = glass_card(
            "المخاوف",
            body="خشية فقد المخصصات بلا جدول ملاك",
            accent=GOLD,
            icon_name="shield-exclamation",
            width=5.45,
            min_height=2.35,
            title_size=38,
            body_size=38,
            content_align="top",
        )
        comp = card_row([right_col, left_col], buff=0.30, aligned_edge=UP, rtl=True)
        grid.place_in_body(comp, header_mob=hdr, gap=0.22)

        def go(scene):
            scene.play(_pulse_seq((right_col, left_col), scale=1.04))

        cine(self, p, None, [hdr, right_col, left_col], motion=go)


class S73PmGuarantee(ShotScene):
    """Ali Al-Zaidi 2:3 bordered portrait paired with 28 Oct directive vs law gap (zero PM title on-screen)."""

    def construct(self):
        p = bg(
            A + "baghdad_arches_fix2.jpg",
            darken=0.38,
            tint=0.46,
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
            width=2.76,
            height=4.14,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.22),
        )
        guarantee_card = glass_card(
            "علي الزيدي",
            body="توجيه 28 تشرين الأول ببقاء المخصصات — لكنه ليس قانوناً ملزماً",
            accent=CORAL,
            icon_name="shield-fill-x",
            width=6.80,
            min_height=2.80,
            title_size=44,
            body_size=38,
            opacity=OPACITY.glass,
            content_align="top",
        )
        grid.speaker_split(portrait, guarantee_card, buff=0.50, header_mob=hdr, gap=0.20)

        def go(scene):
            scene.play(_pulse_seq((portrait, guarantee_card), scale=1.04))

        cine(self, p, None, [hdr, portrait, guarantee_card], motion=go)


class S74CourtCase(ShotScene):
    """Reported court challenge vs constitutional question on moving a statutory commission."""

    def construct(self):
        p = bg(
            A + "gavel.jpg",
            darken=0.44,
            tint=0.44,
            scrims=(("top", 0.88, 0.42), ("bottom", 0.90, 0.52)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الاختبار القانوني لنقل الهيئة",
            accent=CORAL,
            title_size=46,
        )
        right_col = glass_card(
            "طعن منقول",
            body="أنباء عن طعن بلا رقم دعوى",
            accent=CORAL,
            icon_name="shield-exclamation",
            width=5.45,
            min_height=2.30,
            title_size=38,
            body_size=38,
            content_align="top",
        )
        left_col = glass_card(
            "دستورياً؟",
            body="نقل هيئة قانونية بقرار إداري؟",
            accent=GOLD,
            icon_name="file-earmark-text-fill",
            width=5.45,
            min_height=2.30,
            title_size=38,
            body_size=38,
            content_align="top",
        )
        comp = card_row([right_col, left_col], buff=0.28, aligned_edge=UP, rtl=True)
        grid.place_in_body(comp, header_mob=hdr, gap=0.18)

        def go(scene):
            scene.play(_pulse_seq((right_col, left_col), scale=1.04))

        cine(self, p, None, [hdr, right_col, left_col], motion=go)


class S76ResearchFuture(ShotScene):
    """Economic-projects direction vs long-term research marginalization fear + Ch09 re-hook."""

    def construct(self):
        p = plate("s76_scientific_research_future.jpg", darken=0.50, tint=0.38)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "مصير البحث العلمي مفتوح؟",
            accent=GOLD,
            title_size=46,
        )
        right_col = glass_card(
            "توجه الوزارة",
            body="توجيه البحث للربح والإيرادات",
            accent=GOLD,
            icon_name="lightbulb-fill",
            width=5.40,
            min_height=2.55,
            title_size=42,
            body_size=38,
            opacity=OPACITY.glass,
            content_align="top",
        )
        left_col = glass_card(
            "التهميش",
            body="حصة العلوم غير معلنة",
            accent=CORAL,
            icon_name="beaker-fill",
            width=5.40,
            min_height=2.55,
            title_size=42,
            body_size=38,
            opacity=OPACITY.glass,
            content_align="top",
        )
        comp = card_row([right_col, left_col], buff=0.32, aligned_edge=UP, rtl=True)
        grid.place_in_body(comp, header_mob=hdr, gap=0.24)

        def go(scene):
            scene.play(_pulse_seq((right_col, left_col), scale=1.04))
            play_rehook_beat(scene, cue_key="rehook.ch09_practical_wall")

        cine(self, p, None, [hdr, right_col, left_col], motion=go)
