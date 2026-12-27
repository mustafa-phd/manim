"""Chapter 9 (S66-S76) — Ministry of Science & Technology history and legal gap.

Ground-up studio RTL rebuild using Wave 25B `RTLGrid`, `glass_card`,
`comparison_columns`, `timeline_nodes_rtl`, `kpi_row_rtl`, `kpi_badge`,
`progress_bar_rtl`, and uniform bordered `portrait_card_rtl`.
"""
from __future__ import annotations

from functools import partial

from manim import DOWN, RIGHT, UP, Group, LaggedStart, Succession, ThreeDScene

from chapters._helpers import (
    ch08_plate as plate,
    cine_graph_hud as cine,
    comparison_columns,
    glass_card,
    kpi_badge,
    kpi_row_rtl,
    portrait_card_rtl,
    progress_bar_rtl,
    rtl_grid,
    timeline_nodes_rtl,
)
from components.cards import paper_sheet
from components.realmedia import bg
from components.shot_helpers import (
    play_rehook_beat as _play_rehook_beat,
    shot_big as big,
)
from components.tokens import C
from pipeline.common import CORAL, GOLD, SKY, TEAL, fit

A = "ch08_10/"
INK = C.AMBER_DARK

play_rehook_beat = partial(
    _play_rehook_beat,
    cue_key="rehook.ch09_practical_wall",
    text="المفاجأة بالتطبيق العملي",
    accent=CORAL,
    icon_name="exclamation-circle-fill",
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


class S66NoExplanation(ThreeDScene):
    """Blank official answer sheet with ؟ paired with right-aligned RTL glass card."""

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
            title_size=50,
        )
        right_card = glass_card(
            "بلا تفسير رسمي",
            bullets=[
                "اختفاء الاسم من الواجهة",
                "لا بيان يوضح السبب",
            ],
            accent=CORAL,
            icon_name="question-circle-fill",
            width=6.10,
            min_height=2.85,
            title_size=40,
            body_size=38,
            accent_bar="both",
            content_align="top",
        )
        cw, ch = 3.95, 3.20
        sheet = paper_sheet(
            width=cw,
            height=ch,
            lines=3,
            color=C.CREAM,
            stroke_color=CORAL,
            rule_color=C.SAND,
            rule_opacity=0.9,
        )
        page_head = fit(big("الجواب الرسمي", size=38, color=INK), cw - 0.90)
        page_head.align_to(sheet, UP).shift(DOWN * 0.24)
        q = big("؟", size=120, color=CORAL)
        q.align_to(sheet, DOWN).shift(UP * 0.22)
        answer_page = Group(sheet, page_head, q).rotate(-0.03)

        grid.split(right_card, answer_page, buff=0.52, header_mob=hdr, gap=0.28)

        def go(scene):
            scene.play(q.animate.scale(1.14), run_time=0.42)
            scene.play(q.animate.scale(1 / 1.14), run_time=0.42)

        cine(self, p, None, [hdr, right_card, answer_page], motion=go)


class S67Founded2003(ThreeDScene):
    """Vertical RTL timeline: 2003 founding -> 2015 merger -> 2026 name disappearance."""

    def construct(self):
        p = plate("datacenter2.jpg", darken=0.48, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "قصة أقدم بهواي من ٢٠٢٦",
            kicker="المسار الزمني لوزارة العلوم",
            accent=GOLD,
            title_size=50,
        )
        tl = timeline_nodes_rtl(
            [
                ("2003", "تأسيس وزارة العلوم والتكنولوجيا", GOLD),
                ("2015", "دمجها مع التعليم العالي", SKY),
                ("2026", "نقل الهيئة واختفاء الاسم", CORAL),
            ],
            orientation="vertical",
            accent=GOLD,
            max_item_width=10.2,
            label_size=38,
            tag_size=42,
            buff=0.30,
        )
        grid.place_in_body(tl, header_mob=hdr, gap=0.32, align="RIGHT", valign="CENTER")

        def go(scene):
            scene.play(_pulse_seq(tl.rows, scale=1.03))

        cine(self, p, None, [hdr, tl.rail, *tl.rows], motion=go)


class S68Merged2015(ThreeDScene):
    """2015 merger under Al-Abadi government: ~11,000 staff KPI + uniform bordered portrait."""

    def construct(self):
        p = plate("ch05_07/antar_square.jpg", darken=0.44, tint=0.44)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "دمج ٢٠١٥ بالتعليم العالي",
            kicker="ترشيق حكومة حيدر العبادي",
            accent=SKY,
            title_size=50,
        )
        kpi = kpi_badge(
            "11,000",
            "موظف للتعليم العالي",
            unit="حوالي · المدى ٢٠١٦",
            accent=GOLD,
            icon_name="people-fill",
            value_size=76,
            label_size=38,
            width=6.50,
            opacity=0.82,
        )
        note = big("إلغاء الوزارة وضمها للتعليم العالي", size=38, color=SKY)
        right_col = Group(kpi, note).arrange(DOWN, buff=0.30, aligned_edge=RIGHT)
        portrait_card = portrait_card_rtl(
            "حيدر العبادي.png",
            "حيدر العبادي",
            role=None,
            width=2.25,
            height=2.55,
            border=SKY,
            border_width=10,
            focus=(0.5, 0.24),
        )
        grid.split(right_col, portrait_card, buff=0.55, header_mob=hdr, gap=0.28)

        def go(scene):
            scene.play(_pulse_seq((kpi, note), scale=1.04))

        cine(self, p, None, [hdr, kpi, note, portrait_card], motion=go)


class S69NineYears(ThreeDScene):
    """~9 years without a law between 2015 merger and 2024 Law 17."""

    def construct(self):
        p = plate("s69_nine_years_limbo.jpg", darken=0.46, tint=0.44)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "نحو تسع سنين بلا قانون",
            kicker="الفجوة بين الدمج والتثبيت",
            accent=CORAL,
            title_size=50,
        )
        kpis = kpi_row_rtl(
            [
                {"value": "2015", "label": "دمج بلا قانون", "accent": CORAL, "icon_name": "calendar-x-fill"},
                {"value": "9", "label": "سنين انتظار", "accent": GOLD, "icon_name": "hourglass-split"},
                {"value": "2024", "label": "صدور قانون ١٧", "accent": TEAL, "icon_name": "file-earmark-check-fill"},
            ],
            buff=0.36,
            max_width=11.0,
            card_width=3.35,
            opacity=0.82,
        )
        span_bar = progress_bar_rtl(
            "الفجوة التشريعية قبل القانون",
            1.0,
            value_text="9 سنين",
            color=CORAL,
            width=10.6,
            height=0.26,
            label_size=38,
        )
        body = Group(kpis, span_bar).arrange(DOWN, buff=0.38, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.30)

        def go(scene):
            scene.play(_pulse_seq(kpis.badges, scale=1.05))

        cine(self, p, None, [hdr, *kpis.badges, span_bar], motion=go)


class S70Law17(ThreeDScene):
    """Law 17 of 2024 (passed May, published 22 July) and its two institutional outcomes."""

    def construct(self):
        p = plate("signing_directive_fix.jpg", darken=0.44, tint=0.46)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "قانون ١٧… نتيجتان",
            kicker="أيار ٢٠٢٤ · نُشر ٢٢ تموز",
            accent=GOLD,
            title_size=50,
        )
        comp = comparison_columns(
            "تثبيت الدمج",
            "هيئة البحث",
            right_items=[
                "حسم دمج العلوم بالتعليم",
                "بنص تشريعي رسمي",
            ],
            left_items=[
                "تأسيس هيئة البحث العلمي",
                "مرتبطة بالتعليم العالي",
            ],
            right_accent=TEAL,
            left_accent=SKY,
            right_icon="mortarboard-fill",
            left_icon="beaker-fill",
            col_width=5.30,
            min_height=2.85,
            buff=0.42,
        )
        grid.place_in_body(comp, header_mob=hdr, gap=0.30)

        def go(scene):
            scene.play(_pulse_seq((comp.right_col, comp.left_col), scale=1.04))

        cine(self, p, None, [hdr, comp.right_col, comp.left_col], motion=go)


class S71FourThousand(ThreeDScene):
    """~4,000 staff & researchers in the new commission + methodological distinction from 2015."""

    def construct(self):
        p = plate("s71_four_thousand_researchers.jpg", darken=0.52, tint=0.44)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "هيئة البحث ما لحگت تستقر",
            kicker="تأسست ٢٠٢٤ ونُقلت ٢٠٢٦",
            accent=GOLD,
            title_size=50,
        )
        kpi = kpi_badge(
            "4,000",
            "موظف وباحث بالهيئة",
            unit="حوالي · ٢٠٢٦",
            accent=GOLD,
            icon_name="people-fill",
            value_size=76,
            label_size=38,
            width=4.65,
            opacity=0.82,
        )
        method_card = glass_card(
            "ملاحظة منهجية",
            bullets=[
                "رقما ١١ ألف و٤ آلاف لسنتين",
                "بلا جدول ملاك منشور",
            ],
            accent=SKY,
            icon_name="clipboard-data-fill",
            width=6.05,
            min_height=2.85,
            title_size=40,
            body_size=38,
            accent_bar="both",
            content_align="top",
        )
        grid.split(kpi, method_card, buff=0.42, header_mob=hdr, gap=0.28)

        def go(scene):
            scene.play(_pulse_seq((kpi, method_card), scale=1.04))

        cine(self, p, None, [hdr, kpi, method_card], motion=go)


class S72Protests(ThreeDScene):
    """University of Baghdad Jadriya protests: clear RTL comparison of grievances & open status."""

    def construct(self):
        p = plate("univ_gate_baghdad.jpg", darken=0.44, tint=0.42)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "احتجاجات الكوادر بالجادرية",
            kicker="حسب كلام الكوادر المحتجّة",
            accent=CORAL,
            title_size=50,
        )
        comp = comparison_columns(
            "أسباب الرفض",
            "المخاوف المباشرة",
            right_items=[
                "نقل مفاجئ بلا قانون خاص",
                "غياب تعديل لقانون الهيئة",
            ],
            left_items=[
                "خشية فقدان المخصصات",
                "بلا جدول ملاك منشور",
            ],
            right_accent=CORAL,
            left_accent=GOLD,
            right_icon="megaphone-fill",
            left_icon="shield-exclamation",
            col_width=5.30,
            min_height=2.85,
            buff=0.42,
        )
        grid.place_in_body(comp, header_mob=hdr, gap=0.32)

        def go(scene):
            scene.play(_pulse_seq((comp.right_col, comp.left_col), scale=1.04))

        cine(self, p, None, [hdr, comp.right_col, comp.left_col], motion=go)


class S73PmGuarantee(ThreeDScene):
    """Ali Al-Zaidi bordered portrait paired with 28 Oct directive vs law gap (zero PM title on-screen)."""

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
            kicker="توجيه ٢٨ تشرين الأول ٢٠٢٦",
            accent=CORAL,
            title_size=50,
        )
        portrait_card = portrait_card_rtl(
            "علي الزيدي.png",
            "علي الزيدي",
            role=None,
            width=2.25,
            height=2.55,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.22),
        )
        guarantee_card = glass_card(
            "حدود الضمانة",
            bullets=[
                "توجيه ببقاء المخصصات",
                "التوجيه ليس قانوناً ملزماً",
            ],
            accent=CORAL,
            icon_name="shield-slash-fill",
            width=7.15,
            min_height=2.85,
            title_size=40,
            body_size=38,
            accent_bar="both",
            content_align="top",
        )
        grid.split(portrait_card, guarantee_card, buff=0.52, header_mob=hdr, gap=0.28)

        def go(scene):
            scene.play(_pulse_seq((portrait_card, guarantee_card), scale=1.04))

        cine(self, p, None, [hdr, portrait_card, guarantee_card], motion=go)


class S74CourtCase(ThreeDScene):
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
            title_size=50,
        )
        comp = comparison_columns(
            "طعن منقول",
            "سؤال دستوري",
            right_items=[
                "أنباء عن طعن بالنقل",
                "بلا رقم دعوى منشور",
            ],
            left_items=[
                "نقل هيئة قانونية بقرار؟",
                "متى يتعدّل قانون ١٧؟",
            ],
            right_accent=CORAL,
            left_accent=GOLD,
            right_icon="shield-exclamation",
            left_icon="file-earmark-text-fill",
            col_width=5.30,
            min_height=2.80,
            buff=0.42,
        )
        grid.place_in_body(comp, header_mob=hdr, gap=0.30)

        def go(scene):
            scene.play(_pulse_seq((comp.right_col, comp.left_col), scale=1.04))

        cine(self, p, None, [hdr, comp.right_col, comp.left_col], motion=go)


class S76ResearchFuture(ThreeDScene):
    """Economic-projects direction vs long-term research marginalization fear + Ch09 re-hook."""

    def construct(self):
        p = plate("s76_scientific_research_future.jpg", darken=0.46, tint=0.44)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "مصير البحث العلمي مفتوح؟",
            kicker="ربح سريع لو أثر طويل الأمد",
            accent=GOLD,
            title_size=50,
        )
        comp = comparison_columns(
            "توجه الوزارة",
            "مخاوف التهميش",
            right_items=[
                "تحويل البحث لمشاريع ربحية",
                "تركيز على الإيرادات",
            ],
            left_items=[
                "شنو يضمن البحث الطويل؟",
                "حصة العلوم غير معلنة",
            ],
            right_accent=GOLD,
            left_accent=CORAL,
            right_icon="lightbulb-fill",
            left_icon="beaker-fill",
            col_width=5.30,
            min_height=2.80,
            buff=0.42,
        )
        grid.place_in_body(comp, header_mob=hdr, gap=0.30)

        def go(scene):
            scene.play(_pulse_seq((comp.right_col, comp.left_col), scale=1.04))
            play_rehook_beat(scene, cue_key="rehook.ch09_practical_wall")

        cine(self, p, None, [hdr, comp.right_col, comp.left_col], motion=go)
