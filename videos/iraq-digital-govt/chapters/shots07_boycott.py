"""Chapter 07 (S45-S53D) — boycott blocs, attendance, 950 vs 590 audit, and 2027 draft taxes.

Ground-up studio RTL rebuild using Wave 25B `RTLGrid`, `glass_card`, `kpi_badge`,
`kpi_row_rtl`, `bar_chart_rtl`, `gauge_rtl`, `comparison_columns`,
`timeline_nodes_rtl`, `icon_label_block`, `icon_label_list`, and bordered portraits.
"""
from __future__ import annotations

from manim import RIGHT, ThreeDScene

from chapters._helpers import (
    CH05_PLATES,
    bar_chart_rtl,
    comparison_columns,
    framed_portrait_clean,
    gauge_rtl,
    glass_card,
    icon_label_block,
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
from components.arabic import ar_date_range
from components.sync import ShotScene
from pipeline.common import CORAL, GOLD, SKY, TEAL

# ------------------------------------------------------------------ S45


class S45BoycottBlocs(ShotScene, ThreeDScene):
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
            kicker="الكتل والنواب المقاطعون",
            accent=GOLD,
            title_size=46,
        )

        bars = bar_chart_rtl(
            [
                ("إشراقة كانون", 8, "8 نواب", TEAL),
                ("حقوق", 6, "6 نواب", GOLD),
                ("أبشر يا عراق", 4, "4 نواب", CORAL),
            ],
            max_value=8.0,
            width=6.2,
            bar_height=0.26,
            row_buff=0.24,
            label_size=38,
        )
        others_card = glass_card(
            "مقاطعون آخرون",
            bullets=[
                "نواب من بدر",
                "ونواب مستقلون",
            ],
            accent=SKY,
            icon_name="people-fill",
            width=4.5,
            min_height=2.65,
            title_size=40,
            body_size=38,
            opacity=0.84,
            accent_bar="both",
            content_align="top",
        )
        grid.split(bars, others_card, buff=0.48, header_mob=hdr, gap=0.30)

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


class S46WhyBoycott(ShotScene, ThreeDScene):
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
            kicker="أسباب مقاطعة الجلسة",
            accent=CORAL,
            title_size=44,
        )

        kpis = kpi_row_rtl(
            [
                ("25/26", "وزير صُوّت له", CORAL, "bank"),
                ("1", "حقيبة شاغرة", GOLD, "question-circle-fill"),
                ("3", "نواب رئيس", TEAL, "people-fill"),
            ],
            card_width=2.90,
            buff=0.20,
            max_width=10.4,
            opacity=0.80,
        )
        note = icon_label_block(
            "مقاطعة الجلسة كلها مو بس هاي الوزارة",
            icon_name="exclamation-triangle-fill",
            accent=GOLD,
            title_size=38,
            max_width=10.4,
            icon_height=0.38,
        )
        body = rtl_stack(kpis, note, buff=0.22, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.20)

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


class S47Attendance261(ShotScene, ThreeDScene):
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
            kicker="أرقام مجلس النواب",
            accent=TEAL,
            title_size=44,
        )

        kpis = kpi_row_rtl(
            [
                ("261", "حاضر", TEAL, "people-fill"),
                ("68", "غائب", CORAL, "person-fill"),
                ("329", "المقاعد", GOLD, "bank"),
            ],
            card_width=2.65,
            buff=0.18,
            max_width=10.2,
            opacity=0.80,
        )
        bars = bar_chart_rtl(
            [
                ("الحاضرون", 261, "79%", TEAL),
                ("الغائبون", 68, "21%", CORAL),
            ],
            max_value=329.0,
            width=10.4,
            bar_height=0.20,
            row_buff=0.12,
            label_size=38,
        )
        body = rtl_stack(kpis, bars, buff=0.16, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.18)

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


class S48BoycottersVsAbsent(ShotScene, ThreeDScene):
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
            kicker="الغائبون مقابل المقاطعين",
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
            "غائباً بلا موقف معلن",
            accent=GOLD,
            icon_name="question-circle-fill",
            value_size=44,
            label_size=38,
            width=10.2,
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


class S49QuotaFear(ShotScene, ThreeDScene):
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
            kicker="تخوف الكتل المقاطعة",
            accent=GOLD,
            title_size=46,
        )

        cols = comparison_columns(
            "مخاوف المقاطعين",
            "المطلب المعلن",
            right_items=[
                "درجات خاصة حزبية",
                "توسيع باب المحاصصة",
            ],
            left_items=[
                "تقليل المناصب العليا",
                "ضبط الإنفاق العام",
            ],
            right_accent=CORAL,
            left_accent=TEAL,
            right_icon="people-fill",
            left_icon="wallet-fill",
            col_width=5.2,
            min_height=2.3,
            height_budget=3.6,
            buff=0.48,
            opacity=0.80,
        )
        grid.place_in_body(cols, header_mob=hdr, gap=0.26)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s49.door_lab"),
                (cols.right_col, "right", "s49.posts"),
                (cols.left_col, "up", "s49.wanted"),
            ],
        )


# ------------------------------------------------------------------ S50


class S50YasiriWarning(ShotScene, ThreeDScene):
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
            kicker="توسع الهيكل الإداري",
            accent=CORAL,
            title_size=44,
        )

        portrait = framed_portrait_clean(
            "هيام الياسري.png",
            width=2.35,
            height=2.95,
            border=CORAL,
            border_width=10,
            focus=(0.5, 0.24),
        )
        dept_kpi = kpi_badge(
            "25+",
            "قسماً على الأقل",
            accent=GOLD,
            icon_name="building-fill",
            value_size=52,
            label_size=38,
            width=7.3,
            opacity=0.80,
        )
        sec_kpi = kpi_badge(
            "75+",
            "شعبة على الأقل",
            accent=CORAL,
            icon_name="diagram-3-fill",
            value_size=52,
            label_size=38,
            width=7.3,
            opacity=0.80,
        )
        kpis = rtl_stack(dept_kpi, sec_kpi, buff=0.16, aligned_edge=RIGHT)
        grid.split(portrait, kpis, buff=0.52, header_mob=hdr, gap=0.20)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s50.who"),
                (portrait, "right", "s50.who"),
                (dept_kpi, "zoom", "s50.dept"),
                (sec_kpi, "zoom", "s50.section"),
            ],
        )


# ------------------------------------------------------------------ S51


class S51SecondFormula(ShotScene, ThreeDScene):
    """Comparison columns: 25 departments vs dozens / 75+ sections (counting unit open)."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s51_second_formula_sections.jpg",
            focus=(0.5, 0.45),
            darken=0.40,
            tint=0.48,
            sat=0.45,
            blur=7.0,
            scrims=(("top", 0.84, 0.46), ("bottom", 0.86, 0.48)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "وحدة العد غير محسومة",
            kicker="صيغتان متداولتان للهيكل",
            accent=GOLD,
            title_size=44,
        )

        cols = comparison_columns(
            "25 قسماً على الأقل",
            "75+ شعبة وعشرات",
            right_items=[
                "وحدة العد: أقسام",
                "الصيغة الأولى",
            ],
            left_items=[
                "وحدة العد: شعب",
                "تقارير ثانية",
            ],
            right_accent=GOLD,
            left_accent=CORAL,
            right_icon="building-fill",
            left_icon="diagram-3-fill",
            col_width=5.35,
            min_height=2.0,
            height_budget=2.8,
            buff=0.30,
            opacity=0.80,
        )
        grid.place_in_body(cols, header_mob=hdr, gap=0.18)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s51.unit"),
                (cols.right_col, "zoom", "s51.departments"),
                (cols.left_col, "zoom", "s51.over75"),
            ],
        )


# ------------------------------------------------------------------ S52


class S52Number950vs590(ShotScene, ThreeDScene):
    """Honest RTL bar comparison: 950 cited by Yasiri vs 590 circulated decision."""

    def construct(self):
        plate_mob = CH05_PLATES.plate(
            "stamp_office.jpg",
            focus=(0.5, 0.5),
            darken=0.44,
            tint=0.34,
            scrims=(("bottom", 0.86, 0.48), ("top", 0.84, 0.46)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "خطأ استشهاد لو وثيقة؟",
            kicker="تضارب رقم الدرجات",
            accent=GOLD,
            title_size=46,
        )

        bars = bar_chart_rtl(
            [
                ("استشهاد الياسري", 950, "950", CORAL),
                ("القرار المتداول", 590, "590", TEAL),
            ],
            max_value=1000.0,
            width=10.4,
            bar_height=0.28,
            row_buff=0.22,
            label_size=38,
        )
        clash = icon_label_block(
            "فرق 360 درجة: خطأ رقم لو وثيقة غير منشورة؟",
            icon_name="question-circle-fill",
            accent=GOLD,
            title_size=38,
            max_width=10.4,
            icon_height=0.44,
        )
        body = rtl_stack(bars, clash, buff=0.32, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.24)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s52.question"),
                (bars.rows[0], "right", "s52.cited"),
                (bars.rows[1], "right", "s52.published"),
                (clash, "up", "s52.clash"),
            ],
        )


# ------------------------------------------------------------------ S52b


class S52bStaff300to600(ShotScene, ThreeDScene):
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
            kicker="مقارنة أعداد الموظفين",
            accent=GOLD,
            title_size=42,
        )

        bars = bar_chart_rtl(
            [
                ("البداية المعلنة", 300, "300", SKY),
                ("الوصول بلا موعد", 600, "600", GOLD),
                ("كوادر الهيئة", 4000, "4000", TEAL),
            ],
            max_value=4000.0,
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
            icon_height=0.32,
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


class S53PostsBeforeBudget(ShotScene, ThreeDScene):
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
            kicker="كلفة الوزارة غير المعلنة",
            accent=CORAL,
            title_size=46,
        )

        q_badge = kpi_badge(
            "؟",
            "بلا ميزانية معلنة",
            accent=GOLD,
            icon_name="question-circle-fill",
            value_size=72,
            label_size=38,
            width=4.3,
            opacity=0.82,
        )
        audit_card = glass_card(
            "ما الذي ينقص الإعلان؟",
            bullets=[
                "مناصب ورواتب",
                "بلا كلفة معلنة",
                "من أين تُدفع؟",
            ],
            accent=CORAL,
            icon_name="cash-stack",
            width=6.0,
            min_height=2.5,
            title_size=38,
            body_size=38,
            opacity=0.80,
            accent_bar="right",
        )
        grid.split(q_badge, audit_card, buff=0.48, header_mob=hdr, gap=0.28)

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


class S53BBudgetTax10(ShotScene, ThreeDScene):
    """2027 circulated draft: Marsoumi portrait + 10% mobile & internet tax KPI."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "filecabinets.jpg",
            focus=(0.5, 0.45),
            darken=0.50,
            tint=0.34,
            sat=0.80,
            blur=2.0,
            scrims=(
                ("top", 0.84, 0.46),
                ("bottom", 0.86, 0.48),
                ("left", 0.58, 0.45),
                ("right", 0.58, 0.45),
            ),
            glow=(0.5, 0.42, (240, 180, 41), 34),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "ضريبة النقال والإنترنت",
            kicker="مسودة الموازنة المتداولة",
            accent=GOLD,
            title_size=46,
        )

        portrait = framed_portrait_clean(
            "نبيل المرسومي.png",
            width=2.5,
            height=3.1,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.24),
        )
        tax_kpi = kpi_badge(
            "10%",
            "ضريبة مبيعات نقال وإنترنت",
            accent=TEAL,
            icon_name="wifi",
            value_size=66,
            label_size=38,
            width=7.4,
            opacity=0.80,
        )
        q_note = icon_label_block(
            "استمرار للقديم لو فرض جديد؟",
            icon_name="question-circle-fill",
            accent=CORAL,
            title_size=38,
            max_width=7.4,
            icon_height=0.44,
        )
        left_stack = rtl_stack(tax_kpi, q_note, buff=0.30, aligned_edge=RIGHT)
        grid.split(portrait, left_stack, buff=0.52, header_mob=hdr, gap=0.28)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s53b.draft"),
                (portrait, "right", "s53b.draft"),
                (tax_kpi, "zoom", "s53b.ten"),
                (q_note, "up", "s53b.description"),
            ],
        )


# ------------------------------------------------------------------ S53E


class S53ETwoBudgetDates(ShotScene, ThreeDScene):
    """Horizontal RTL timeline of 2027 budget cabinet dates (15 Dec -> 19 Dec -> 26-29 Dec)."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s53e_budget_2027_dates.jpg",
            focus=(0.50, 0.48),
            darken=0.34,
            tint=0.28,
            sat=1.02,
            blur=0.0,
            scrims=(
                ("top", 0.88, 0.48),
                ("bottom", 0.90, 0.52),
            ),
            glow=(0.50, 0.42, (240, 180, 41), 22),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "مواعيد جلسات الموازنة",
            kicker="مسار مجلس الوزراء",
            accent=GOLD,
            title_size=44,
        )

        tl = timeline_nodes_rtl(
            [
                ("15/12", "مناقشة المسودة", GOLD),
                ("19/12", "جلسة إضافية", TEAL),
                (ar_date_range("26/12", "29/12"), "تأجيل بلا تصويت", CORAL),
            ],
            orientation="horizontal",
            accent=GOLD,
            width=10.4,
            label_size=38,
            tag_size=38,
        )
        note = icon_label_block(
            "المسودة لم تُصوَّت بالبرلمان بعد",
            icon_name="calendar-x-fill",
            accent=CORAL,
            title_size=38,
            max_width=10.4,
            icon_height=0.40,
        )
        body = rtl_stack(tl, note, buff=0.20, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.18)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s53e.discussed"),
                (tl.rail, "create", "s53e.discussed"),
                (tl.nodes[0], "grow", "s53e.discussed"),
                (tl.labels[0], "up", "s53e.discussed"),
                (tl.nodes[1], "grow", "s53e.statement"),
                (tl.labels[1], "up", "s53e.statement"),
                (tl.nodes[2], "grow", "s53e.update"),
                (tl.labels[2], "up", "s53e.update"),
                (note, "up", "s53e.two"),
            ],
        )


# ------------------------------------------------------------------ S53F


class S53FCelebrityAdFees(ShotScene, ThreeDScene):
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
            kicker="بند مقترح في المسودة",
            accent=GOLD,
            title_size=44,
        )

        norate = kpi_badge(
            "؟%",
            "بلا نسبة منشورة",
            accent=CORAL,
            icon_name="megaphone-fill",
            value_size=54,
            label_size=38,
            width=4.0,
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
            width=6.2,
            min_height=2.1,
            height_budget=3.0,
            title_size=38,
            body_size=38,
            opacity=0.80,
            accent_bar="right",
        )
        grid.split(norate, card, buff=0.36, header_mob=hdr, gap=0.20)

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


class S53CArticle19Retain80(ShotScene, ThreeDScene):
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
            kicker="المادة التاسعة عشرة",
            accent=GOLD,
            title_size=44,
        )

        gauge = gauge_rtl(
            80.0,
            "يحتفظون بيها",
            color=GOLD,
            radius=1.14,
            value_size=44,
            label_size=38,
        )
        card = glass_card(
            "المادة 19 · موازنة 2027",
            bullets=[
                "تخول فرض وتعديل الرسوم",
                "للمحافظين والوزراء والجهات",
            ],
            accent=GOLD,
            icon_name="bank",
            width=6.8,
            min_height=2.2,
            height_budget=3.1,
            title_size=38,
            body_size=38,
            opacity=0.80,
            accent_bar="right",
        )
        grid.split(gauge, card, buff=0.48, header_mob=hdr, gap=0.22)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s53c.article"),
                (gauge, "grow", "s53c.eighty"),
                (card, "up", "s53c.who"),
            ],
        )


# ------------------------------------------------------------------ S53D


class S53DTax20CancelledVs10(ShotScene, ThreeDScene):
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
            kicker="مقارنة ضريبة الاتصالات",
            accent=GOLD,
            title_size=46,
        )

        bars = bar_chart_rtl(
            [
                ("أُلغيت قضائياً (أيار 2026)", 20, "20%", CORAL),
                ("المقترحة بمسودة 2027", 10, "10%", TEAL),
            ],
            max_value=20.0,
            width=10.4,
            bar_height=0.28,
            row_buff=0.22,
            label_size=38,
        )
        basis = icon_label_block(
            "أساس الحساب يختلف بين النسبتين",
            icon_name="info-circle-fill",
            accent=GOLD,
            title_size=38,
            max_width=10.4,
            icon_height=0.44,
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
