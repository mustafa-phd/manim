"""Chapter 9 (S66-S76) — Ministry of Science & Technology history and legal gap.

Wave 30F ground-up studio RTL rebuild removing the manual top bar in S66,
aligning all speaker portraits to exact 2:3 official headshots, removing
cramped 3.20 height caps, and equalizing sibling cards via `card_row`.
"""
from __future__ import annotations

from functools import partial

from manim import DOWN, RIGHT, UP, Group

from chapters._helpers import (
    ch08_plate as plate,
    cine_graph_hud as cine,
    comparison_columns,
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
    mobile_portrait_card,
    play_rehook_beat as _play_rehook_beat,
)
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
            kicker="أزمة العلوم والتكنولوجيا",
            accent=CORAL,
            title_size=46,
        )
        right_card = glass_card(
            "بلا تفسير رسمي",
            body="اختفاء الاسم من الواجهة بلا بيان يوضّح السبب",
            accent=CORAL,
            icon_name="question-circle-fill",
            width=5.65,
            min_height=2.55,
            title_size=40,
            body_size=38,
            opacity=0.84,
            content_align="top",
        )
        answer_card = kpi_badge(
            "؟",
            "الجواب الرسمي",
            accent=CORAL,
            icon_name="megaphone-fill",
            value_size=68,
            label_size=38,
            width=3.85,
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
            kicker="المسار الزمني لوزارة العلوم",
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
            "11,000",
            "موظف للتعليم العالي",
            accent=GOLD,
            icon_name="people-fill",
            value_size=54,
            label_size=38,
            width=6.60,
            opacity=0.84,
        )
        note = glass_card(
            "ترشيق حكومة العبادي · المدى 2016",
            accent=SKY,
            icon_name="building-fill",
            width=6.60,
            min_height=1.05,
            title_size=38,
            opacity=0.82,
        )
        right_col = Group(kpi, note).arrange(DOWN, buff=0.22, aligned_edge=RIGHT)
        portrait_card = mobile_portrait_card(
            "حيدر العبادي.png",
            "حيدر العبادي",
            role=None,
            width=2.70,
            height=4.05,
            border=SKY,
            border_width=10,
            focus=(0.5, 0.20),
            caption_width=3.6,
        )
        grid.split(right_col, portrait_card, buff=0.45, header_mob=hdr, gap=0.16)

        def go(scene):
            scene.play(_pulse_seq((kpi, note), scale=1.04))

        cine(self, p, None, [hdr, kpi, note, portrait_card], motion=go)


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
            kpi_badge("2015", "دمج إداري", accent=CORAL, icon_name="calendar-x-fill", value_size=52, width=3.15, opacity=0.82),
            kpi_badge("9", "سنين انتظار", accent=GOLD, icon_name="hourglass-split", value_size=52, width=3.15, opacity=0.82),
            kpi_badge("2024", "قانون 17", accent=TEAL, icon_name="file-earmark-check-fill", value_size=52, width=3.15, opacity=0.82),
        ]
        kpis = card_row(badges, buff=0.18, aligned_edge=UP, rtl=True)
        span_bar = progress_bar_rtl(
            "الفجوة التشريعية قبل القانون",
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
            kicker="أيار 2024 · نُشر 22 تموز",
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
            kicker="تأسست 2024 ونُقلت 2026",
            accent=GOLD,
            title_size=48,
        )
        kpi = kpi_badge(
            "4,000",
            "موظف وباحث",
            accent=GOLD,
            icon_name="people-fill",
            value_size=56,
            label_size=38,
            width=3.80,
            opacity=0.82,
        )
        method_card = glass_card(
            "ملاحظة منهجية",
            body="رقما 11 ألف و4 آلاف لسنتين — بلا جدول ملاك",
            accent=SKY,
            icon_name="clipboard-data-fill",
            width=5.80,
            min_height=2.45,
            title_size=40,
            body_size=38,
            content_align="top",
        )
        row = card_row([kpi, method_card], buff=0.26, aligned_edge=UP, rtl=True)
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
            kicker="حسب كلام الكوادر المحتجّة",
            accent=CORAL,
            title_size=48,
        )
        cards = [
            glass_card(
                "أسباب الرفض",
                body="نقل بلا قانون خاص أو تعديل تشريعي",
                accent=CORAL,
                icon_name="megaphone-fill",
                width=5.40,
                min_height=2.55,
                title_size=40,
                body_size=38,
                content_align="top",
            ),
            glass_card(
                "المخاوف المباشرة",
                body="خشية فقد المخصصات بلا جدول ملاك",
                accent=GOLD,
                icon_name="shield-exclamation",
                width=5.40,
                min_height=2.55,
                title_size=40,
                body_size=38,
                content_align="top",
            ),
        ]
        row = card_row(cards, buff=0.30, aligned_edge=UP, rtl=True)
        grid.place_in_body(row, header_mob=hdr, gap=0.22)

        def go(scene):
            scene.play(_pulse_seq(cards, scale=1.04))

        cine(self, p, None, [hdr, row], motion=go)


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
        portrait_card = mobile_portrait_card(
            "علي الزيدي.png",
            "علي الزيدي",
            role=None,
            width=2.70,
            height=4.05,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.20),
            caption_width=3.6,
        )
        guarantee_card = glass_card(
            "توجيه 28 تشرين الأول 2026",
            body="توجيه ببقاء المخصصات — لكنه ليس قانوناً ملزماً",
            accent=CORAL,
            icon_name="shield-fill-x",
            width=6.80,
            min_height=2.85,
            title_size=40,
            body_size=38,
            content_align="top",
        )
        grid.split(portrait_card, guarantee_card, buff=0.45, header_mob=hdr, gap=0.16)

        def go(scene):
            scene.play(_pulse_seq((portrait_card, guarantee_card), scale=1.04))

        cine(self, p, None, [hdr, portrait_card, guarantee_card], motion=go)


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
            kicker="قانون تشريعي مقابل قرار إداري",
            accent=CORAL,
            title_size=46,
        )
        comp = comparison_columns(
            "طعن منقول",
            "سؤال دستوري",
            right_body="أنباء عن طعن بلا رقم دعوى",
            left_body="نقل هيئة قانونية بقرار إداري؟",
            right_accent=CORAL,
            left_accent=GOLD,
            right_icon="shield-exclamation",
            left_icon="file-earmark-text-fill",
            col_width=5.45,
            min_height=2.30,
            buff=0.28,
        )
        grid.place_in_body(comp, header_mob=hdr, gap=0.18)

        def go(scene):
            scene.play(_pulse_seq((comp.right_col, comp.left_col), scale=1.04))

        cine(self, p, None, [hdr, comp.right_col, comp.left_col], motion=go)


class S76ResearchFuture(ShotScene):
    """Economic-projects direction vs long-term research marginalization fear + Ch09 re-hook."""

    def construct(self):
        p = plate("s76_scientific_research_future.jpg", darken=0.50, tint=0.38)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "مصير البحث العلمي مفتوح؟",
            kicker="ربح سريع لو أثر طويل الأمد",
            accent=GOLD,
            title_size=46,
        )
        comp = comparison_columns(
            "توجه الوزارة",
            "مخاوف التهميش",
            right_body="توجيه البحث للربح والإيرادات",
            left_body="حصة العلوم غير معلنة",
            right_accent=GOLD,
            left_accent=CORAL,
            right_icon="lightbulb-fill",
            left_icon="beaker-fill",
            col_width=5.25,
            min_height=2.55,
            buff=0.36,
        )
        grid.place_in_body(comp, header_mob=hdr, gap=0.24)

        def go(scene):
            scene.play(_pulse_seq((comp.right_col, comp.left_col), scale=1.04))
            play_rehook_beat(scene, cue_key="rehook.ch09_practical_wall")

        cine(self, p, None, [hdr, comp.right_col, comp.left_col], motion=go)
