"""Chapter 07 (S45-S53D) — boycott blocs, attendance, 950 vs 590 audit, and 2027 draft taxes.

Ground-up studio RTL rebuild using Wave 25B `RTLGrid`, `glass_card`, `kpi_badge`,
`kpi_row_rtl`, `bar_chart_rtl`, `gauge_rtl`, `comparison_columns`,
`timeline_nodes_rtl`, `icon_label_block`, `icon_label_list`, and bordered portraits.
"""
from __future__ import annotations

from episode_facts import (
    CABINET_DECISION_AR,
    CITED_DECISION_AR,
    MINISTRY_STAFF_GROWTH_AR,
    MINISTRY_STAFF_GROWTH_TARGET,
    MINISTRY_STAFF_START_AR,
    MINISTRY_STAFF_START_TARGET,
    RESEARCH_AUTHORITY_STAFF_APPROX,
    RESEARCH_AUTHORITY_STAFF_AR,
)
from manim import RIGHT

from chapters._helpers import (
    CH05_PLATES,
    ar_title,
    bar_chart_rtl,
    framed_portrait_clean,
    gauge_rtl,
    glass_card,
    icon_label_block,
    icon_label_list,
    kpi_badge,
    kpi_row_rtl,
    rtl_grid,
    rtl_stack,
    timeline_nodes_rtl,
)
from chapters._helpers import (
    cine_cued_hud as cine,
)
from chapters._helpers import (
    play_pill_rehook as _play_rehook_beat,
)
from components import C, ShotScene
from components.arabic import ar_date_range
from components.cards import card_row
from pipeline.common import CORAL, GOLD, SKY, TEAL

CREAM = C.CREAM

# ------------------------------------------------------------------ S45


class S45BoycottBlocs(ShotScene):
    """Right-aligned boycott blocs seat bars paired with Badr & independent note."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s45_boycott_blocs_chamber.jpg",
            crop=(0.02, 0.30, 0.98, 1.0),
            focus=(0.5, 0.5),
            flip=True,
            darken=0.28,
            tint=0.34,
            sat=0.78,
            scrims=(("top", 0.88, 0.48), ("bottom", 0.90, 0.52), ("right", 0.82, 0.54)),
            glow=(0.55, 0.45, (240, 180, 41), 16),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "من قاطع جلسة التصويت؟",
            accent=GOLD,
            title_size=48,
        )

        bars = bar_chart_rtl(
            [
                ("إشراقة كانون", 8, "8 نواب", TEAL),
                ("حقوق", 6, "6 نواب", GOLD),
                ("أبشر يا عراق", 4, "4 نواب", CORAL),
            ],
            max_value=8.0,
            width=5.70,
            bar_height=0.26,
            row_buff=0.24,
            label_size=38,
        )
        others_card = glass_card(
            "كتل أخرى",
            bullets=[
                "نواب من بدر",
                "ونواب مستقلون",
            ],
            accent=SKY,
            icon_name="people-fill",
            width=5.10,
            min_height=2.65,
            title_size=38,
            body_size=38,
            opacity=0.88,
            content_align="top",
            single_line_bullets=True,
        )
        grid.split(bars, others_card, buff=0.30, header_mob=hdr, gap=0.30)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s45.question"),
                (bars.rows[1], "right", "s45.huquq"),
                (bars.rows[0], "right", "s45.ishraqa"),
                (bars.rows[2], "right", "s45.abshir"),
                (others_card, "up", "s45.badr"),
            ],
        )


# ------------------------------------------------------------------ S46


class S46WhyBoycott(ShotScene):
    """Cabinet expansion KPIs (25 of 26 ministers, 1 vacant, 3 deputies) + boycott reason."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s46_cabinet_expansion_25.jpg",
            focus=(0.5, 0.45),
            darken=0.44,
            tint=0.32,
            sat=0.82,
            scrims=(
                ("top", 0.84, 0.48),
                ("bottom", 0.86, 0.50),
                ("left", 0.68, 0.48),
                ("right", 0.68, 0.48),
            ),
            glow=(0.55, 0.42, (251, 113, 133), 30),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "اعتراض على توسيع الكابينة",
            accent=CORAL,
            title_size=44,
        )

        kpis = kpi_row_rtl(
            [
                {"value": "25/26", "unit": "وزير", "label": "الكابينة", "accent": CORAL, "value_size": 38, "label_size": 38, "width": 3.70},
                {"value": "1", "unit": "حقيبة", "label": "شاغرة", "accent": GOLD, "value_size": 38, "label_size": 38, "width": 3.30},
                {"value": "3", "unit": "نواب", "label": "للرئيس", "accent": TEAL, "value_size": 38, "label_size": 38, "width": 3.30},
            ],
            card_width=3.45,
            buff=0.20,
            max_width=11.0,
            opacity=0.80,
        )
        note = icon_label_block(
            "مقاطعة الجلسة كلها لا الوزارة",
            icon_name="exclamation-triangle-fill",
            accent=GOLD,
            title_size=38,
            max_width=10.6,
        )
        body = rtl_stack(kpis, note, buff=0.18, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.16)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s46.hero"),
                (kpis, "zoom", "s46.hero"),
                (note, "up", "s46.reasons"),
            ],
        )


# ------------------------------------------------------------------ S47


class S47Attendance261(ShotScene):
    """Parliament attendance KPI row (261 present, 68 absent, 329 total) + honest bars."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s47_parliament_attendance_261.jpg",
            focus=(0.5, 0.45),
            darken=0.44,
            tint=0.42,
            sat=0.80,
            blur=3.0,
            scrims=(("top", 0.84, 0.46), ("bottom", 0.86, 0.48)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "حضور جلسة التصويت",
            accent=TEAL,
            title_size=48,
        )

        kpis = kpi_row_rtl(
            [
                {"value": "261", "unit": "حاضر", "label": "في القاعة", "accent": TEAL, "value_size": 38, "label_size": 38, "width": 3.55},
                {"value": "68", "unit": "غائب", "label": "عن الجلسة", "accent": CORAL, "value_size": 38, "label_size": 38, "width": 3.50},
                {"value": "329", "unit": "مقعداً", "label": "إجمالي", "accent": GOLD, "value_size": 38, "label_size": 38, "width": 3.55},
            ],
            card_width=3.55,
            buff=0.18,
            max_width=11.1,
            opacity=0.90,
        )
        bars = bar_chart_rtl(
            [
                ("الحاضرون", 261, "79%", TEAL),
                ("الغائبون", 68, "21%", CORAL),
            ],
            max_value=329.0,
            width=10.4,
            bar_height=0.22,
            row_buff=0.18,
            label_size=38,
            is_percent=True,
        )
        body = rtl_stack(kpis, bars, buff=0.34, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.22)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s47.seats"),
                (kpis.badges[0], "zoom", "s47.present"),
                (kpis.badges[2], "up", "s47.total"),
                (kpis.badges[1], "grow", "s47.absent"),
                (bars, "right", "s47.seats"),
            ],
        )


# ------------------------------------------------------------------ S48


class S48BoycottersVsAbsent(ShotScene):
    """Honest scale comparison: 68 total absent vs 18 declared boycotters."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s48_boycotters_vs_absent.jpg",
            focus=(0.50, 0.46),
            darken=0.36,
            tint=0.28,
            sat=0.95,
            blur=0.0,
            scrims=(
                ("top", 0.88, 0.48),
                ("bottom", 0.90, 0.52),
            ),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "كم نائب قاطع فعلياً؟",
            accent=GOLD,
            title_size=44,
        )

        bars = bar_chart_rtl(
            [
                ("إجمالي الغائبين", 68, "68 نائباً", SKY),
                ("المقاطعون المعلنون", 18, "18 نائباً", CORAL),
            ],
            max_value=68.0,
            width=10.4,
            bar_height=0.20,
            row_buff=0.12,
            label_size=38,
        )
        gap_kpi = kpi_badge(
            "50",
            "بلا موقف معلن",
            unit="نائباً",
            accent=GOLD,
            icon_name="question-circle-fill",
            value_size=44,
            label_size=38,
            width=7.10,
            opacity=0.80,
        )
        body = rtl_stack(bars, gap_kpi, buff=0.14, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.16)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s48.q"),
                (bars.rows[1], "right", "s48.declared"),
                (bars.rows[0], "right", "s48.absent"),
                (gap_kpi, "zoom", "s48.q"),
            ],
        )


# ------------------------------------------------------------------ S49


class S49QuotaFear(ShotScene):
    """Two-column contrast: quota & party posts fear vs spending control demand."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "door_open.jpg",
            crop=(0.12, 0.04, 0.96, 0.90),
            focus=(0.52, 0.48),
            darken=0.36,
            tint=0.28,
            sat=1.02,
            blur=0.0,
            scrims=(
                ("top", 0.88, 0.48),
                ("bottom", 0.90, 0.52),
            ),
            glow=(0.56, 0.50, (255, 176, 82), 24),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "باب محاصصة لو ضبط صرف؟",
            accent=GOLD,
            title_size=46,
        )

        r_col = glass_card(
            "مخاوف الكتل",
            bullets=[
                "درجات خاصة",
                "توسيع المحاصصة",
            ],
            accent=CORAL,
            icon_name="people-fill",
            width=5.45,
            min_height=2.0,
            height_budget=2.9,
            title_size=38,
            body_size=38,
            opacity=0.80,
            accent_bar="right",
            content_align="top",
        )
        l_col = glass_card(
            "المطلب المعلن",
            bullets=[
                "تقليل المناصب",
                "ضبط الإنفاق",
            ],
            accent=TEAL,
            icon_name="wallet-fill",
            width=5.45,
            min_height=2.0,
            height_budget=2.9,
            title_size=38,
            body_size=38,
            opacity=0.80,
            accent_bar="right",
            content_align="top",
        )
        cols = card_row([r_col, l_col], buff=0.20)
        grid.place_in_body(cols, header_mob=hdr, gap=0.16)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s49.door_lab"),
                (r_col, "right", "s49.posts"),
                (l_col, "up", "s49.wanted"),
            ],
        )


# ------------------------------------------------------------------ S50


class S50YasiriWarning(ShotScene):
    """Bordered Yasiri portrait on right paired with 25+ departments & 75+ sections KPIs."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s50_yasiri_25_departments.jpg",
            focus=(0.58, 0.45),
            darken=0.46,
            tint=0.34,
            sat=0.52,
            blur=3.2,
            scrims=(
                ("left", 0.82, 0.56),
                ("right", 0.78, 0.54),
                ("top", 0.82, 0.46),
                ("bottom", 0.86, 0.48),
            ),
            glow=(0.74, 0.30, (251, 113, 133), 36),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "تحذير هيام الياسري",
            accent=CORAL,
            title_size=48,
        )

        portrait = framed_portrait_clean(
            "هيام الياسري.png",
            width=2.56,
            height=3.84,
            border=CORAL,
            border_width=10,
            focus=(0.5, 0.20),
        )
        speaker_name = ar_title(
            "هيام الياسري",
            size=44,
            color=CREAM,
            max_width=7.9,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        points = icon_label_list(
            [
                {"icon": "building-fill", "title": "+25 قسماً بالحد الأدنى", "accent": GOLD},
                {"icon": "diagram-3-fill", "title": "+75 شعبة إدارية جديدة", "accent": CORAL},
            ],
            accent=CORAL,
            title_size=38,
            max_width=7.9,
            buff=0.24,
            item_buff=0.24,
            with_badge=False,
        )
        col = rtl_stack(speaker_name, points, buff=0.26, aligned_edge=RIGHT)
        grid.speaker_split(portrait, col, portrait_side="RIGHT", buff=0.48, header_mob=hdr, gap=0.18)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s50.who"),
                (portrait, "right", "s50.who"),
                (speaker_name, "right", "s50.who"),
                (points[0], "zoom", "s50.dept"),
                (points[1], "zoom", "s50.section"),
            ],
        )


# ------------------------------------------------------------------ S51


class S51SecondFormula(ShotScene):
    """Comparison columns: +25 departments vs +75 sections (counting unit open)."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s51_second_formula_sections.jpg",
            focus=(0.5, 0.45),
            darken=0.44,
            tint=0.40,
            sat=0.65,
            blur=2.4,
            scrims=(("top", 0.86, 0.48), ("bottom", 0.88, 0.50)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "وحدة العد غير محسومة",
            accent=GOLD,
            title_size=48,
        )

        r_col = glass_card(
            "+25 قسماً",
            bullets=[
                "العد بالأقسام",
                "الصيغة الأولى",
            ],
            accent=GOLD,
            icon_name="building-fill",
            width=5.45,
            min_height=2.2,
            height_budget=2.9,
            title_size=40,
            body_size=38,
            opacity=0.88,
            accent_bar="right",
            content_align="top",
            single_line_bullets=True,
        )
        l_col = glass_card(
            "+75 شعبة",
            bullets=[
                "العد بالشعب",
                "تقارير ثانية",
            ],
            accent=CORAL,
            icon_name="diagram-3-fill",
            width=5.45,
            min_height=2.2,
            height_budget=2.9,
            title_size=40,
            body_size=38,
            opacity=0.88,
            accent_bar="right",
            content_align="top",
            single_line_bullets=True,
        )
        cols = card_row([r_col, l_col], buff=0.22)
        grid.place_in_body(cols, header_mob=hdr, gap=0.20)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s51.unit"),
                (r_col, "zoom", "s51.departments"),
                (l_col, "zoom", "s51.over75"),
            ],
        )


# ------------------------------------------------------------------ S52


class S52Number950vs590(ShotScene):
    """Structured decision-ID comparison: nominal Decision 950 cited by Yasiri
    vs circulated Cabinet Decision 590 (never plotted as quantitative bar lengths)."""

    def construct(self):
        plate_mob = CH05_PLATES.plate(
            "stamp_office.jpg",
            focus=(0.5, 0.5),
            darken=0.42,
            tint=0.34,
            scrims=(("bottom", 0.88, 0.50), ("top", 0.86, 0.46)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "خطأ استشهاد لو وثيقة؟",
            accent=GOLD,
            title_size=46,
        )

        cited_card = glass_card(
            f"قرار {CITED_DECISION_AR}",
            bullets=[
                "استشهاد الياسري",
                "غير منشور رسمياً",
            ],
            accent=CORAL,
            icon_name="file-earmark-text-fill",
            width=5.40,
            min_height=1.70,
            height_budget=2.40,
            title_size=38,
            body_size=38,
            opacity=0.82,
            accent_bar="right",
            content_align="top",
        )
        official_card = glass_card(
            f"قرار {CABINET_DECISION_AR}",
            bullets=[
                "القرار المتداول",
                "سند الوزارة",
            ],
            accent=TEAL,
            icon_name="bank2",
            width=5.40,
            min_height=1.70,
            height_budget=2.40,
            title_size=38,
            body_size=38,
            opacity=0.82,
            accent_bar="right",
            content_align="top",
        )
        cards = card_row([cited_card, official_card], buff=0.22)
        clash = icon_label_block(
            "خطأ استشهاد أم وثيقة أخرى؟",
            icon_name="question-circle-fill",
            accent=GOLD,
            title_size=38,
            max_width=10.8,
        )
        body = rtl_stack(cards, clash, buff=0.14, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.14)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s52.question"),
                (cited_card, "right", "s52.cited"),
                (official_card, "right", "s52.published"),
                (clash, "up", "s52.clash"),
            ],
        )


# ------------------------------------------------------------------ S52b


class S52bStaff300to600(ShotScene):
    """Honest scale bars: ~300 start, ~600 target (no date) vs ~4,000 Authority staff."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "ch08_10/mutanabbi_backs.jpg",
            focus=(0.5, 0.42),
            darken=0.44,
            tint=0.40,
            sat=0.80,
            blur=2.0,
            flip=True,
            scrims=(
                ("top", 0.84, 0.46),
                ("bottom", 0.88, 0.50),
                ("left", 0.62, 0.46),
                ("right", 0.62, 0.46),
            ),
            glow=(0.5, 0.42, (240, 180, 41), 30),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "حجم كادر الوزارة الجديدة",
            accent=GOLD,
            title_size=42,
        )

        bars = bar_chart_rtl(
            [
                ("البداية المعلنة", MINISTRY_STAFF_START_TARGET, MINISTRY_STAFF_START_AR, SKY),
                ("الوصول بلا موعد", MINISTRY_STAFF_GROWTH_TARGET, MINISTRY_STAFF_GROWTH_AR, GOLD),
                ("كوادر الهيئة", RESEARCH_AUTHORITY_STAFF_APPROX, RESEARCH_AUTHORITY_STAFF_AR, TEAL),
            ],
            max_value=float(RESEARCH_AUTHORITY_STAFF_APPROX),
            width=10.4,
            bar_height=0.16,
            row_buff=0.06,
            label_size=38,
        )
        q_note = icon_label_block(
            "مركز الوزارة أم مع المنقولين؟",
            icon_name="people-fill",
            accent=CORAL,
            title_size=38,
            max_width=10.4,
        )
        body = rtl_stack(bars, q_note, buff=0.08, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.12)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s52b.start300"),
                (bars.rows[0], "right", "s52b.start300"),
                (bars.rows[1], "right", "s52b.to600"),
                (bars.rows[2], "right", "s52b.staff4000"),
                (q_note, "up", "s52b.question"),
            ],
        )


# ------------------------------------------------------------------ S53


class S53PostsBeforeBudget(ShotScene):
    """Posts announced before budget: clean RTL KPI + missing-cost audit card (no broken crop)."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "crane_night.jpg",
            focus=(0.46, 0.62),
            darken=0.46,
            tint=0.26,
            sat=0.88,
            blur=4.0,
            scrims=(
                ("bottom", 0.86, 0.48),
                ("left", 0.68, 0.48),
                ("top", 0.84, 0.46),
            ),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "مناصب قبل إعلان الميزانية",
            accent=CORAL,
            title_size=46,
        )

        q_badge = kpi_badge(
            "؟",
            "بلا ميزانية",
            accent=GOLD,
            icon_name="question-circle-fill",
            value_size=72,
            label_size=38,
            width=4.45,
            opacity=0.82,
        )
        audit_card = glass_card(
            "كلفة مجهولة",
            bullets=[
                "مناصب ورواتب",
                "بلا كلفة معلنة",
                "من أين تُدفع؟",
            ],
            accent=CORAL,
            icon_name="cash-stack",
            width=6.10,
            min_height=2.5,
            title_size=38,
            body_size=38,
            opacity=0.80,
            accent_bar="right",
        )
        row = card_row([q_badge, audit_card], buff=0.24)
        grid.place_in_body(row, header_mob=hdr, gap=0.26)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s53.building"),
                (q_badge, "zoom", "s53.late"),
                (audit_card, "up", "s53.crane"),
            ],
        )
        _play_rehook_beat(
            self,
            "rehook.ch07_pocket_tax",
            "والسؤال اللي يهم جيبك أكثر",
            word_timestamps=None,
        )


# ------------------------------------------------------------------ S53B


class S53BBudgetTax10(ShotScene):
    """2027 circulated draft: Marsoumi portrait on RIGHT + borderless 10% tax bullets."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "filecabinets.jpg",
            focus=(0.5, 0.45),
            darken=0.50,
            tint=0.34,
            sat=0.80,
            blur=1.6,
            scrims=(
                ("top", 0.86, 0.48),
                ("bottom", 0.88, 0.50),
                ("left", 0.74, 0.50),
                ("right", 0.74, 0.50),
            ),
            glow=(0.5, 0.42, (240, 180, 41), 34),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "ضريبة النقال والإنترنت",
            accent=GOLD,
            title_size=48,
        )

        portrait = framed_portrait_clean(
            "نبيل المرسومي.png",
            width=2.56,
            height=3.84,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.20),
        )
        speaker_name = ar_title(
            "نبيل المرسومي",
            size=44,
            color=CREAM,
            max_width=7.9,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        points = icon_label_list(
            [
                {"icon": "wifi", "title": "10% ضريبة نقال وإنترنت", "accent": TEAL},
                {"icon": "question-circle-fill", "title": "المرسومي: فرض جديد؟", "accent": CORAL},
            ],
            accent=GOLD,
            title_size=38,
            max_width=7.9,
            buff=0.24,
            item_buff=0.24,
            with_badge=False,
        )
        col = rtl_stack(speaker_name, points, buff=0.26, aligned_edge=RIGHT)
        grid.speaker_split(portrait, col, portrait_side="RIGHT", buff=0.48, header_mob=hdr, gap=0.18)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s53b.draft"),
                (portrait, "right", "s53b.draft"),
                (speaker_name, "right", "s53b.draft"),
                (points[0], "zoom", "s53b.ten"),
                (points[1], "up", "s53b.description"),
            ],
        )


# ------------------------------------------------------------------ S53E


class S53ETwoBudgetDates(ShotScene):
    """Vertical 3-station RTL timeline of 2027 budget cabinet dates paired with
    concise parliamentary-status glass card (zero outer margin crowding)."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s53e_budget_2027_dates.jpg",
            focus=(0.50, 0.48),
            darken=0.36,
            tint=0.28,
            sat=0.95,
            blur=1.8,
            scrims=(
                ("top", 0.88, 0.48),
                ("bottom", 0.90, 0.52),
            ),
            glow=(0.50, 0.42, (240, 180, 41), 18),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "مواعيد جلسات الموازنة",
            accent=GOLD,
            title_size=44,
        )

        tl = timeline_nodes_rtl(
            [
                ("15/12", "مناقشة المسودة", GOLD),
                ("19/12", "جلسة إضافية", TEAL),
                (ar_date_range("26/12", "29/12"), "تأجيل بلا تصويت", CORAL),
            ],
            orientation="vertical",
            accent=GOLD,
            max_item_width=5.4,
            label_size=38,
            tag_size=38,
            buff=0.18,
        )
        summary = glass_card(
            "حالة الموازنة",
            bullets=[
                "مسودة فقط حتى الآن",
                "لم تُصوَّت بالبرلمان",
            ],
            accent=CORAL,
            icon_name="calendar-x-fill",
            width=4.95,
            min_height=2.4,
            height_budget=3.2,
            title_size=38,
            body_size=38,
            opacity=0.84,
            accent_bar="right",
        )
        grid.split(tl, summary, buff=0.40, header_mob=hdr, gap=0.18)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s53e.discussed"),
                (tl.rail, "create", "s53e.discussed"),
                (tl.rows[0], "right", "s53e.discussed"),
                (tl.rows[1], "right", "s53e.statement"),
                (tl.rows[2], "right", "s53e.update"),
                (summary, "up", "s53e.two"),
            ],
        )


# ------------------------------------------------------------------ S53F


class S53FCelebrityAdFees(ShotScene):
    """Draft celebrity & creator ad fees: missing-rate badge + structured RTL glass card."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s53f_celebrity_ad_fees.jpg",
            focus=(0.50, 0.48),
            darken=0.36,
            tint=0.28,
            sat=0.98,
            blur=0.0,
            scrims=(
                ("top", 0.88, 0.48),
                ("bottom", 0.90, 0.52),
            ),
            glow=(0.50, 0.40, (240, 180, 41), 22),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "رسوم إعلانات المشاهير",
            accent=GOLD,
            title_size=44,
        )

        norate = kpi_badge(
            "؟%",
            "بلا نسبة",
            accent=CORAL,
            icon_name="megaphone-fill",
            value_size=54,
            label_size=38,
            width=4.20,
            opacity=0.82,
        )
        card = glass_card(
            "إعلانات المشاهير",
            bullets=[
                "رسوم مقترحة للإعلانات",
                "بلا نسبة منشورة",
            ],
            accent=GOLD,
            icon_name="file-earmark-text-fill",
            width=6.30,
            min_height=2.1,
            height_budget=3.0,
            title_size=38,
            body_size=38,
            opacity=0.80,
            accent_bar="right",
        )
        row = card_row([norate, card], buff=0.24)
        grid.place_in_body(row, header_mob=hdr, gap=0.20)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s53f.fees"),
                (norate, "zoom", "s53f.norate"),
                (card, "up", "s53f.creators"),
            ],
        )


# ------------------------------------------------------------------ S53C


class S53CArticle19Retain80(ShotScene):
    """Article 19 draft authority: 3D RTL radial gauge (80%) paired with authority glass card."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s53c_article19_retain80.jpg",
            focus=(0.5, 0.5),
            darken=0.42,
            tint=0.34,
            sat=0.72,
            blur=2.6,
            scrims=(
                ("top", 0.84, 0.46),
                ("bottom", 0.88, 0.50),
                ("left", 0.62, 0.48),
                ("right", 0.62, 0.48),
            ),
            glow=(0.5, 0.42, (240, 180, 41), 28),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "صلاحية الرسوم والاحتفاظ",
            accent=GOLD,
            title_size=48,
        )

        gauge = gauge_rtl(
            80.0,
            "يحتفظون بها",
            color=GOLD,
            radius=1.42,
            value_size=44,
            label_size=38,
        )
        art_title = ar_title(
            "المادة 19 لسنة 2027",
            size=42,
            color=GOLD,
            max_width=7.2,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        points = icon_label_list(
            [
                {"icon": "bank", "title": "فرض وتعديل الرسوم", "accent": GOLD},
                {"icon": "people-fill", "title": "للمحافظين والوزراء", "accent": TEAL},
            ],
            accent=GOLD,
            title_size=38,
            max_width=7.2,
            buff=0.24,
            item_buff=0.24,
            with_badge=False,
        )
        detail = rtl_stack(art_title, points, buff=0.24, aligned_edge=RIGHT)
        grid.split(gauge, detail, buff=0.44, header_mob=hdr, gap=0.18, equalize_heights=False)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s53c.article"),
                (gauge, "grow", "s53c.eighty"),
                (art_title, "right", "s53c.who"),
                (points, "up", "s53c.who"),
            ],
        )


# ------------------------------------------------------------------ S53D


class S53DTax20CancelledVs10(ShotScene):
    """True 20:10 RTL bar comparison: judicially cancelled 20% vs draft 10%."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "documents.jpg",
            focus=(0.50, 0.48),
            darken=0.24,
            tint=0.34,
            sat=0.96,
            blur=0.5,
            scrims=(
                ("top", 0.88, 0.48),
                ("bottom", 0.90, 0.52),
            ),
            glow=(0.50, 0.42, (251, 113, 133), 12),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "فرق النسبتين وأساس الحساب",
            accent=GOLD,
            title_size=46,
        )

        bars = bar_chart_rtl(
            [
                ("أُلغيت قضائياً (أيار 2026)", 20, "20%", CORAL),
                ("المقترحة بمسودة 2027", 10, "10%", TEAL),
            ],
            max_value=100.0,
            width=10.4,
            bar_height=0.28,
            row_buff=0.22,
            label_size=38,
            is_percent=True,
        )
        basis = icon_label_block(
            "أساس الحساب يختلف بين النسبتين",
            icon_name="info-circle-fill",
            accent=GOLD,
            title_size=38,
            max_width=10.4,
        )
        body = rtl_stack(bars, basis, buff=0.32, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.24)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s53d.twenty"),
                (bars.rows[0], "right", "s53d.cancelled"),
                (bars.rows[1], "right", "s53d.ten"),
                (basis, "up", "s53d.basis"),
            ],
        )
