"""Chapter 07 (S45–S53D) — boycott blocs, attendance, 950 vs 590 audit, staffing, and 2027 draft taxes.

Studio-grade RTL documentary layouts commanding the full 80% safe area
(11.38 × 5.75 units, strict 10% margins), primary-right > secondary-left
hierarchy, 3D radial gauge, commanding 2:3 bordered portraits on RIGHT,
honest-scale full-width RTL bars, and zero box clutter, icon spam, or wrapped bullets.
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
from manim import DOWN, RIGHT, VGroup

from chapters._helpers import (
    CH05_PLATES,
    ar_title,
    bar_chart_rtl,
    framed_portrait_clean,
    rtl_grid,
    rtl_row,
    rtl_stack,
    timeline_nodes_rtl,
)
from chapters._helpers import (
    cine_cued_hud as cine,
)
from chapters._helpers import (
    play_pill_rehook as _play_rehook_beat,
)
from chapters.shots05_budget import (
    _accent_rail,
    _bullet_line,
    _hairline,
    _takeaway_strip,
)
from components import C, ShotScene
from components.arabic import ar_date_range
from components.badges import bignum
from components.three_d import radial_gauge_3d
from pipeline.common import CORAL, GOLD, SKY, TEAL

CREAM = C.CREAM


# ------------------------------------------------------------------ S45


class S45BoycottBlocs(ShotScene):
    """Asymmetric RTL split: boycott blocs seat bars (RIGHT) + other blocs column (LEFT)."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s45_boycott_blocs_chamber.jpg",
            crop=(0.02, 0.30, 0.98, 1.0),
            focus=(0.5, 0.5),
            flip=True,
            darken=0.42,
            tint=0.36,
            sat=0.72,
            scrims=(("top", 0.88, 0.50), ("bottom", 0.90, 0.52), ("right", 0.84, 0.54)),
            glow=(0.55, 0.45, (240, 180, 41), 16),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "من قاطع جلسة التصويت؟",
            accent=GOLD,
            title_size=48,
        )

        # Primary RIGHT: proportional seat bars (55% width)
        bars = bar_chart_rtl(
            [
                ("إشراقة كانون", 8, "8 نواب", TEAL),
                ("حقوق", 6, "6 نواب", GOLD),
                ("أبشر يا عراق", 4, "4 نواب", CORAL),
            ],
            max_value=8.0,
            width=5.90,
            bar_height=0.28,
            row_buff=0.32,
            label_size=38,
        )

        sep = _accent_rail(3.6, GOLD, width=0.03)
        sep.set_fill(opacity=0.40)

        # Secondary LEFT: clean unboxed column for other boycotting MPs (40% width)
        sec_hdr = ar_title("كتل أخرى", size=44, color=SKY, max_width=4.2, alignment="RIGHT", max_lines=1, strict_single_line=True)
        sec_b1 = _bullet_line("نواب من بدر", SKY, max_width=4.2, size=38)
        sec_b2 = _bullet_line("ومستقلون", SKY, max_width=4.2, size=38)
        sec_stack = rtl_stack(sec_hdr, _hairline(3.6, SKY, 0.5), sec_b1, sec_b2, buff=0.34, aligned_edge=RIGHT)
        others_col = rtl_row(_accent_rail(float(sec_stack.height) + 0.20, SKY, width=0.09), sec_stack, buff=0.22)

        split = rtl_row(bars, sep, others_col, buff=0.28)
        grid.place_in_body(split, header_mob=hdr, gap=0.24)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s45.question"),
                (bars.rows[1], "right", "s45.huquq"),
                (bars.rows[0], "right", "s45.ishraqa"),
                (bars.rows[2], "right", "s45.abshir"),
                (others_col, "up", "s45.badr"),
            ],
        )


# ------------------------------------------------------------------ S46


class S46WhyBoycott(ShotScene):
    """Full-width unboxed 3-metric cabinet expansion strip + boycott takeaway."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s46_cabinet_expansion_25.jpg",
            focus=(0.5, 0.45),
            darken=0.34,
            tint=0.40,
            sat=0.72,
            scrims=(
                ("top", 0.88, 0.52),
                ("bottom", 0.92, 0.58),
                ("left", 0.78, 0.52),
                ("right", 0.78, 0.52),
            ),
            glow=(0.55, 0.42, (251, 113, 133), 10),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "اعتراض على توسيع الكابينة",
            accent=CORAL,
            title_size=48,
        )

        def _metric(num_txt: str, unit_txt: str, sub_txt: str, col: str, num_sz: int = 62) -> VGroup:
            n_m = bignum(num_txt, size=num_sz, color=col)
            u_m = ar_title(unit_txt, size=38, color=CREAM, max_width=3.30, alignment="RIGHT", max_lines=1, strict_single_line=True)
            s_m = ar_title(sub_txt, size=38, color=col, max_width=3.30, alignment="RIGHT", max_lines=1, strict_single_line=True)
            st = rtl_stack(n_m, u_m, s_m, buff=0.18, aligned_edge=RIGHT)
            return rtl_row(_accent_rail(float(st.height) + 0.16, col, width=0.10), st, buff=0.18)

        m1 = _metric("25/26", "وزيراً", "حجم أكبر", CORAL, num_sz=62)
        m2 = _metric("1", "حقيبة شاغرة", "بلا حسم", GOLD, num_sz=62)
        m3 = _metric("3", "نواب رئيس", "مناصب عليا", TEAL, num_sz=62)

        s1 = _accent_rail(2.3, GOLD, width=0.03)
        s1.set_fill(opacity=0.35)
        s2 = _accent_rail(2.3, GOLD, width=0.03)
        s2.set_fill(opacity=0.35)
        metrics_row = rtl_row(m1, s1, m2, s2, m3, buff=0.24)

        note = _takeaway_strip("مقاطعة الجلسة كلها لا الوزارة وحدها", GOLD, width=11.38)
        body = rtl_stack(metrics_row, note, buff=0.46, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.26)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s46.hero"),
                (metrics_row, "zoom", "s46.hero"),
                (note, "up", "s46.reasons"),
            ],
        )


# ------------------------------------------------------------------ S47


class S47Attendance261(ShotScene):
    """Parliament attendance: asymmetric hero KPI strip (261/68/329) + full-width 11.38 bars."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s47_parliament_attendance_261.jpg",
            focus=(0.5, 0.45),
            darken=0.52,
            tint=0.38,
            sat=0.72,
            blur=2.4,
            scrims=(("top", 0.86, 0.48), ("bottom", 0.88, 0.50)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "حضور جلسة التصويت",
            accent=TEAL,
            title_size=48,
        )

        def _kpi(val: str, lbl: str, col: str, sz: int) -> VGroup:
            v = bignum(val, size=sz, color=col)
            t = ar_title(lbl, size=38, color=CREAM, max_width=2.8, alignment="RIGHT", max_lines=1, strict_single_line=True)
            return rtl_row(_accent_rail(0.95, col, width=0.09), v, t, buff=0.20)

        k_pres = _kpi("261", "حاضر", TEAL, 60)
        k_abs = _kpi("68", "غائب", CORAL, 54)
        k_tot = _kpi("329", "مقعداً", GOLD, 50)
        sep1 = _accent_rail(0.95, GOLD, width=0.03)
        sep1.set_fill(opacity=0.35)
        sep2 = _accent_rail(0.95, GOLD, width=0.03)
        sep2.set_fill(opacity=0.35)
        top_strip = rtl_row(k_pres, sep1, k_abs, sep2, k_tot, buff=0.34)

        bars = bar_chart_rtl(
            [
                ("الحاضرون في القاعة", 261, "79%", TEAL),
                ("الغائبون عن الجلسة", 68, "21%", CORAL),
            ],
            max_value=329.0,
            width=11.10,
            bar_height=0.28,
            row_buff=0.32,
            label_size=38,
            is_percent=True,
        )
        body = rtl_stack(top_strip, _hairline(11.10, TEAL, 0.35), bars, buff=0.38, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.24)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s47.seats"),
                (k_pres, "zoom", "s47.present"),
                (k_tot, "up", "s47.total"),
                (k_abs, "grow", "s47.absent"),
                (bars, "right", "s47.seats"),
            ],
        )


# ------------------------------------------------------------------ S48


class S48BoycottersVsAbsent(ShotScene):
    """Honest full-width scale comparison: 68 total absent vs 18 declared boycotters -> 50 undeclared."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s48_boycotters_vs_absent.jpg",
            focus=(0.50, 0.46),
            darken=0.46,
            tint=0.32,
            sat=0.82,
            blur=1.6,
            scrims=(("top", 0.88, 0.50), ("bottom", 0.90, 0.54)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "كم نائب قاطع فعلياً؟",
            accent=GOLD,
            title_size=48,
        )

        bars = bar_chart_rtl(
            [
                ("إجمالي الغائبين عن الجلسة", 68, "68 نائباً", SKY),
                ("المقاطعون المعلنون رسمياً", 18, "18 نائباً", CORAL),
            ],
            max_value=68.0,
            width=11.10,
            bar_height=0.28,
            row_buff=0.30,
            label_size=38,
        )
        gap_num = bignum("50", size=66, color=GOLD)
        gap_txt = ar_title(
            "نائباً غائباً بلا موقف معلن",
            size=40,
            color=CREAM,
            max_width=8.6,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        gap_row = rtl_row(_accent_rail(1.05, GOLD, width=0.11), gap_num, gap_txt, buff=0.28)
        callout = VGroup(_hairline(11.10, GOLD, 0.40), gap_row).arrange(DOWN, buff=0.24, aligned_edge=RIGHT)

        body = rtl_stack(bars, callout, buff=0.42, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.22)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s48.q"),
                (bars.rows[1], "right", "s48.declared"),
                (bars.rows[0], "right", "s48.absent"),
                (callout, "zoom", "s48.q"),
            ],
        )


# ------------------------------------------------------------------ S49


class S49QuotaFear(ShotScene):
    """Clean editorial split: quota & party posts fear (RIGHT) vs spending control demand (LEFT)."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "door_open.jpg",
            crop=(0.12, 0.04, 0.96, 0.90),
            focus=(0.52, 0.48),
            darken=0.50,
            tint=0.34,
            sat=0.82,
            blur=2.0,
            scrims=(("top", 0.88, 0.50), ("bottom", 0.90, 0.52)),
            glow=(0.56, 0.50, (255, 176, 82), 20),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "باب محاصصة لو ضبط صرف؟",
            accent=GOLD,
            title_size=48,
        )

        # Primary RIGHT (CORAL)
        r_head = ar_title("مخاوف الكتل", size=46, color=CORAL, max_width=5.2, alignment="RIGHT", max_lines=1, strict_single_line=True)
        r_b1 = _bullet_line("درجات خاصة", CORAL, max_width=5.2, size=38)
        r_b2 = _bullet_line("توسيع المحاصصة", CORAL, max_width=5.2, size=38)
        r_stack = rtl_stack(r_head, _hairline(4.8, CORAL, 0.5), r_b1, r_b2, buff=0.34, aligned_edge=RIGHT)
        right_col = rtl_row(_accent_rail(float(r_stack.height) + 0.24, CORAL, width=0.11), r_stack, buff=0.30)

        sep = _accent_rail(3.5, GOLD, width=0.03)
        sep.set_fill(opacity=0.40)

        # Secondary LEFT (TEAL)
        l_head = ar_title("المطلب المعلن", size=44, color=TEAL, max_width=5.1, alignment="RIGHT", max_lines=1, strict_single_line=True)
        l_b1 = _bullet_line("تقليل المناصب", TEAL, max_width=5.1, size=38)
        l_b2 = _bullet_line("ضبط الإنفاق", TEAL, max_width=5.1, size=38)
        l_stack = rtl_stack(l_head, _hairline(4.7, TEAL, 0.5), l_b1, l_b2, buff=0.34, aligned_edge=RIGHT)
        left_col = rtl_row(_accent_rail(float(l_stack.height) + 0.24, TEAL, width=0.09), l_stack, buff=0.28)

        split = rtl_row(right_col, sep, left_col, buff=0.38)
        grid.place_in_body(split, header_mob=hdr, gap=0.28)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s49.door_lab"),
                (right_col, "right", "s49.posts"),
                (left_col, "up", "s49.wanted"),
            ],
        )


# ------------------------------------------------------------------ S50


class S50YasiriWarning(ShotScene):
    """Commanding 2:3 bordered Yasiri portrait on RIGHT + borderless editorial warning (zero icon spam)."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s50_yasiri_25_departments.jpg",
            focus=(0.58, 0.45),
            darken=0.54,
            tint=0.36,
            sat=0.52,
            blur=3.0,
            scrims=(
                ("left", 0.86, 0.58),
                ("right", 0.80, 0.54),
                ("top", 0.86, 0.48),
                ("bottom", 0.88, 0.50),
            ),
            glow=(0.74, 0.30, (251, 113, 133), 28),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "تحذير هيام الياسري",
            accent=CORAL,
            title_size=48,
        )

        portrait = framed_portrait_clean(
            "هيام الياسري.png",
            width=2.80,
            height=4.20,
            border=CORAL,
            border_width=10,
            focus=(0.5, 0.20),
        )
        speaker_name = ar_title(
            "هيام الياسري",
            size=48,
            color=CORAL,
            max_width=7.8,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        dept_row = rtl_row(
            _accent_rail(0.62, GOLD, width=0.09),
            bignum("+25", size=50, color=GOLD),
            ar_title("قسماً بالحد الأدنى", size=38, color=CREAM, max_width=5.6, alignment="RIGHT", max_lines=1, strict_single_line=True),
            buff=0.24,
        )
        sect_row = rtl_row(
            _accent_rail(0.62, CORAL, width=0.09),
            bignum("+75", size=50, color=CORAL),
            ar_title("شعبة إدارية جديدة", size=38, color=CREAM, max_width=5.6, alignment="RIGHT", max_lines=1, strict_single_line=True),
            buff=0.24,
        )
        col = rtl_stack(speaker_name, _hairline(7.4, CORAL, 0.48), dept_row, sect_row, buff=0.34, aligned_edge=RIGHT)
        grid.speaker_split(portrait, col, portrait_side="RIGHT", buff=0.52, header_mob=hdr, gap=0.18)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s50.who"),
                (portrait, "right", "s50.who"),
                (speaker_name, "right", "s50.who"),
                (dept_row, "zoom", "s50.dept"),
                (sect_row, "zoom", "s50.section"),
            ],
        )


# ------------------------------------------------------------------ S51


class S51SecondFormula(ShotScene):
    """Clean editorial split: +25 departments vs +75 sections (counting unit open)."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s51_second_formula_sections.jpg",
            focus=(0.5, 0.45),
            darken=0.54,
            tint=0.38,
            sat=0.65,
            blur=2.4,
            scrims=(("top", 0.88, 0.50), ("bottom", 0.90, 0.52)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "وحدة العد غير محسومة",
            accent=GOLD,
            title_size=48,
        )

        # RIGHT: +25 departments
        r_num = bignum("+25", size=72, color=GOLD)
        r_unit = ar_title("قسماً", size=42, color=GOLD, max_width=3.2, alignment="RIGHT", max_lines=1, strict_single_line=True)
        r_head = rtl_row(r_num, r_unit, buff=0.22)
        r_b1 = _bullet_line("العدّ بالأقسام", GOLD, max_width=5.2, size=38)
        r_b2 = _bullet_line("الصيغة الأولى", GOLD, max_width=5.2, size=38)
        r_stack = rtl_stack(r_head, _hairline(4.8, GOLD, 0.5), r_b1, r_b2, buff=0.32, aligned_edge=RIGHT)
        right_col = rtl_row(_accent_rail(float(r_stack.height) + 0.22, GOLD, width=0.11), r_stack, buff=0.30)

        sep = _accent_rail(3.5, GOLD, width=0.03)
        sep.set_fill(opacity=0.40)

        # LEFT: +75 sections
        l_num = bignum("+75", size=72, color=CORAL)
        l_unit = ar_title("شعبة", size=42, color=CORAL, max_width=3.2, alignment="RIGHT", max_lines=1, strict_single_line=True)
        l_head = rtl_row(l_num, l_unit, buff=0.22)
        l_b1 = _bullet_line("العدّ بالشعب", CORAL, max_width=5.1, size=38)
        l_b2 = _bullet_line("تقارير ثانية", CORAL, max_width=5.1, size=38)
        l_stack = rtl_stack(l_head, _hairline(4.7, CORAL, 0.5), l_b1, l_b2, buff=0.32, aligned_edge=RIGHT)
        left_col = rtl_row(_accent_rail(float(l_stack.height) + 0.22, CORAL, width=0.09), l_stack, buff=0.28)

        split = rtl_row(right_col, sep, left_col, buff=0.38)
        grid.place_in_body(split, header_mob=hdr, gap=0.26)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s51.unit"),
                (right_col, "zoom", "s51.departments"),
                (left_col, "zoom", "s51.over75"),
            ],
        )


# ------------------------------------------------------------------ S52


class S52Number950vs590(ShotScene):
    """Clean editorial decision-ID comparison: nominal Decision 950 vs circulated Cabinet Decision 590."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "stamp_office.jpg",
            focus=(0.5, 0.5),
            darken=0.38,
            tint=0.40,
            sat=0.65,
            blur=5.2,
            scrims=(("bottom", 0.90, 0.54), ("top", 0.88, 0.48)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "خطأ استشهاد لو وثيقة؟",
            accent=GOLD,
            title_size=48,
        )

        # RIGHT: Cited Decision 950 (CORAL)
        r_head = rtl_row(
            ar_title("قرار", size=44, color=CREAM, max_width=2.0, alignment="RIGHT", max_lines=1, strict_single_line=True),
            bignum(CITED_DECISION_AR, size=66, color=CORAL),
            buff=0.22,
        )
        r_b1 = _bullet_line("استشهاد الياسري", CORAL, max_width=5.2, size=38)
        r_b2 = _bullet_line("غير منشور رسمياً", CORAL, max_width=5.2, size=38)
        r_stack = rtl_stack(r_head, _hairline(4.8, CORAL, 0.5), r_b1, r_b2, buff=0.28, aligned_edge=RIGHT)
        cited_col = rtl_row(_accent_rail(float(r_stack.height) + 0.18, CORAL, width=0.11), r_stack, buff=0.28)

        sep = _accent_rail(3.1, GOLD, width=0.03)
        sep.set_fill(opacity=0.40)

        # LEFT: Official Decision 590 (TEAL)
        l_head = rtl_row(
            ar_title("قرار", size=44, color=CREAM, max_width=2.0, alignment="RIGHT", max_lines=1, strict_single_line=True),
            bignum(CABINET_DECISION_AR, size=66, color=TEAL),
            buff=0.22,
        )
        l_b1 = _bullet_line("القرار المتداول", TEAL, max_width=5.1, size=38)
        l_b2 = _bullet_line("سند الوزارة", TEAL, max_width=5.1, size=38)
        l_stack = rtl_stack(l_head, _hairline(4.7, TEAL, 0.5), l_b1, l_b2, buff=0.28, aligned_edge=RIGHT)
        official_col = rtl_row(_accent_rail(float(l_stack.height) + 0.18, TEAL, width=0.09), l_stack, buff=0.26)

        split = rtl_row(cited_col, sep, official_col, buff=0.38)
        clash = _takeaway_strip("خطأ استشهاد أم وثيقة أخرى لم تُنشر؟", GOLD, width=11.38)
        body = rtl_stack(split, clash, buff=0.40, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.20)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s52.question"),
                (cited_col, "right", "s52.cited"),
                (official_col, "right", "s52.published"),
                (clash, "up", "s52.clash"),
            ],
        )


# ------------------------------------------------------------------ S52b


class S52bStaff300to600(ShotScene):
    """Honest full-width scale bars: ~300 start, ~600 target (no date) vs ~4,000 Authority staff."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "ch08_10/mutanabbi_backs.jpg",
            focus=(0.5, 0.42),
            darken=0.54,
            tint=0.38,
            sat=0.72,
            blur=2.4,
            scrims=(
                ("top", 0.86, 0.48),
                ("bottom", 0.90, 0.52),
                ("left", 0.68, 0.48),
                ("right", 0.68, 0.48),
            ),
            glow=(0.5, 0.42, (240, 180, 41), 24),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "حجم كادر الوزارة الجديدة",
            accent=GOLD,
            title_size=48,
        )

        bars = bar_chart_rtl(
            [
                ("البداية المعلنة", MINISTRY_STAFF_START_TARGET, MINISTRY_STAFF_START_AR, SKY),
                ("الوصول بلا موعد محدد", MINISTRY_STAFF_GROWTH_TARGET, MINISTRY_STAFF_GROWTH_AR, GOLD),
                ("كوادر هيئة البحث العلمي", RESEARCH_AUTHORITY_STAFF_APPROX, RESEARCH_AUTHORITY_STAFF_AR, TEAL),
            ],
            max_value=float(RESEARCH_AUTHORITY_STAFF_APPROX),
            width=11.10,
            bar_height=0.24,
            row_buff=0.20,
            label_size=38,
        )
        q_note = _takeaway_strip("مركز الوزارة أم مع المنقولين؟", CORAL, width=11.10)
        body = rtl_stack(bars, q_note, buff=0.32, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.18)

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
    """Posts announced before budget: asymmetric editorial split (no double question-mark box)."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "crane_night.jpg",
            focus=(0.5, 0.5),
            darken=0.38,
            tint=0.40,
            sat=0.65,
            blur=5.2,
            scrims=(
                ("bottom", 0.90, 0.52),
                ("left", 0.72, 0.50),
                ("top", 0.88, 0.48),
            ),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "مناصب قبل إعلان الميزانية",
            accent=CORAL,
            title_size=48,
        )

        # Primary RIGHT (GOLD hero)
        r_hero = ar_title("بلا ميزانية", size=60, color=GOLD, max_width=5.2, alignment="RIGHT", max_lines=1, strict_single_line=True)
        r_sub = ar_title("مناصب قبل الكلفة", size=38, color=CREAM, max_width=5.2, alignment="RIGHT", max_lines=1, strict_single_line=True)
        r_stack = rtl_stack(r_hero, _hairline(4.8, GOLD, 0.5), r_sub, buff=0.32, aligned_edge=RIGHT)
        primary = rtl_row(_accent_rail(max(3.0, float(r_stack.height) + 0.30), GOLD, width=0.11), r_stack, buff=0.30)

        sep = _accent_rail(3.4, GOLD, width=0.03)
        sep.set_fill(opacity=0.40)

        # Secondary LEFT (CORAL 3 single-line bullets)
        l_head = ar_title("كلفة مجهولة", size=44, color=CORAL, max_width=5.1, alignment="RIGHT", max_lines=1, strict_single_line=True)
        l_b1 = _bullet_line("مناصب ورواتب", CORAL, max_width=5.1, size=38)
        l_b2 = _bullet_line("بلا كلفة معلنة", CORAL, max_width=5.1, size=38)
        l_b3 = _bullet_line("من أين تُدفع؟", GOLD, max_width=5.1, size=38)
        l_stack = rtl_stack(l_head, _hairline(4.7, CORAL, 0.48), l_b1, l_b2, l_b3, buff=0.26, aligned_edge=RIGHT)
        secondary = rtl_row(_accent_rail(float(l_stack.height) + 0.16, CORAL, width=0.09), l_stack, buff=0.28)

        split = rtl_row(primary, sep, secondary, buff=0.38)
        grid.place_in_body(split, header_mob=hdr, gap=0.24)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s53.building"),
                (primary, "zoom", "s53.late"),
                (secondary, "up", "s53.crane"),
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
    """2027 circulated draft: commanding Marsoumi portrait on RIGHT + borderless 10% tax hierarchy."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "filecabinets.jpg",
            focus=(0.5, 0.45),
            darken=0.52,
            tint=0.34,
            sat=0.80,
            blur=2.0,
            scrims=(
                ("top", 0.86, 0.48),
                ("bottom", 0.88, 0.50),
                ("left", 0.80, 0.54),
                ("right", 0.74, 0.50),
            ),
            glow=(0.5, 0.42, (240, 180, 41), 28),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "ضريبة النقال والإنترنت",
            accent=GOLD,
            title_size=48,
        )

        portrait = framed_portrait_clean(
            "نبيل المرسومي.png",
            width=2.80,
            height=4.20,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.20),
        )
        speaker_name = ar_title(
            "نبيل المرسومي",
            size=48,
            color=GOLD,
            max_width=7.8,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        tax_row = rtl_row(
            _accent_rail(0.64, TEAL, width=0.09),
            bignum("10%", size=50, color=TEAL),
            ar_title("ضريبة نقال وإنترنت", size=38, color=CREAM, max_width=5.8, alignment="RIGHT", max_lines=1, strict_single_line=True),
            buff=0.22,
        )
        q_row = _bullet_line("المرسومي: فرض جديد؟", CORAL, max_width=7.8, size=38)
        col = rtl_stack(speaker_name, _hairline(7.4, GOLD, 0.48), tax_row, q_row, buff=0.34, aligned_edge=RIGHT)
        grid.speaker_split(portrait, col, portrait_side="RIGHT", buff=0.52, header_mob=hdr, gap=0.18)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s53b.draft"),
                (portrait, "right", "s53b.draft"),
                (speaker_name, "right", "s53b.draft"),
                (tax_row, "zoom", "s53b.ten"),
                (q_row, "up", "s53b.description"),
            ],
        )


# ------------------------------------------------------------------ S53E


class S53ETwoBudgetDates(ShotScene):
    """Vertical 3-station RTL timeline of 2027 budget cabinet dates + clean unboxed status column."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s53e_budget_2027_dates.jpg",
            focus=(0.50, 0.48),
            darken=0.38,
            tint=0.38,
            sat=0.72,
            blur=2.0,
            scrims=(("top", 0.88, 0.50), ("bottom", 0.90, 0.52), ("right", 0.90, 0.58)),
            glow=(0.50, 0.42, (240, 180, 41), 18),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "مواعيد جلسات الموازنة",
            accent=GOLD,
            title_size=48,
        )

        # Primary RIGHT: 3-station vertical RTL timeline
        tl = timeline_nodes_rtl(
            [
                ("15/12", "مناقشة المسودة", GOLD),
                ("19/12", "جلسة إضافية", TEAL),
                (ar_date_range("26/12", "29/12"), "تأجيل بلا تصويت", CORAL),
            ],
            orientation="vertical",
            accent=GOLD,
            max_item_width=6.0,
            label_size=38,
            tag_size=42,
            buff=0.26,
        )

        sep = _accent_rail(3.7, GOLD, width=0.03)
        sep.set_fill(opacity=0.40)

        # Secondary LEFT: unboxed status column (zero wrapped bullets!)
        s_head = ar_title("حالة الموازنة", size=44, color=CORAL, max_width=4.6, alignment="RIGHT", max_lines=1, strict_single_line=True)
        s_b1 = _bullet_line("مسودة فقط", CORAL, max_width=4.6, size=38)
        s_b2 = _bullet_line("لم تُصوَّت بعد", CORAL, max_width=4.6, size=38)
        s_stack = rtl_stack(s_head, _hairline(4.2, CORAL, 0.5), s_b1, s_b2, buff=0.34, aligned_edge=RIGHT)
        summary = rtl_row(_accent_rail(float(s_stack.height) + 0.22, CORAL, width=0.09), s_stack, buff=0.26)

        split = rtl_row(tl, sep, summary, buff=0.38)
        grid.place_in_body(split, header_mob=hdr, gap=0.22)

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
    """Draft celebrity & creator ad fees: clean asymmetric editorial split (zero wrap, zero void)."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s53f_celebrity_ad_fees.jpg",
            focus=(0.50, 0.48),
            darken=0.50,
            tint=0.32,
            sat=0.84,
            blur=1.6,
            scrims=(("top", 0.88, 0.50), ("bottom", 0.90, 0.52)),
            glow=(0.50, 0.40, (240, 180, 41), 20),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "رسوم إعلانات المشاهير",
            accent=GOLD,
            title_size=48,
        )

        # Primary RIGHT (CORAL hero)
        r_hero = ar_title("بلا نسبة", size=64, color=CORAL, max_width=5.0, alignment="RIGHT", max_lines=1, strict_single_line=True)
        r_sub = ar_title("بلا رقم منشور", size=38, color=CREAM, max_width=5.0, alignment="RIGHT", max_lines=1, strict_single_line=True)
        r_stack = rtl_stack(r_hero, _hairline(4.6, CORAL, 0.5), r_sub, buff=0.32, aligned_edge=RIGHT)
        primary = rtl_row(_accent_rail(max(3.0, float(r_stack.height) + 0.30), CORAL, width=0.11), r_stack, buff=0.30)

        sep = _accent_rail(3.4, GOLD, width=0.03)
        sep.set_fill(opacity=0.40)

        # Secondary LEFT (GOLD single-line details)
        l_head = ar_title("إعلانات المشاهير", size=44, color=GOLD, max_width=5.3, alignment="RIGHT", max_lines=1, strict_single_line=True)
        l_b1 = _bullet_line("رسوم مقترحة", GOLD, max_width=5.3, size=38)
        l_b2 = _bullet_line("بلا نسبة منشورة", GOLD, max_width=5.3, size=38)
        l_stack = rtl_stack(l_head, _hairline(4.9, GOLD, 0.5), l_b1, l_b2, buff=0.34, aligned_edge=RIGHT)
        secondary = rtl_row(_accent_rail(float(l_stack.height) + 0.22, GOLD, width=0.09), l_stack, buff=0.28)

        split = rtl_row(primary, sep, secondary, buff=0.38)
        grid.place_in_body(split, header_mob=hdr, gap=0.26)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s53f.fees"),
                (primary, "zoom", "s53f.norate"),
                (secondary, "up", "s53f.creators"),
            ],
        )


# ------------------------------------------------------------------ S53C


class S53CArticle19Retain80(ShotScene):
    """Article 19 draft authority: hero 3D RTL radial gauge (80%) on RIGHT + borderless breakdown."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s53c_article19_retain80.jpg",
            focus=(0.5, 0.5),
            darken=0.38,
            tint=0.40,
            sat=0.65,
            blur=5.0,
            scrims=(
                ("top", 0.86, 0.48),
                ("bottom", 0.90, 0.52),
                ("left", 0.72, 0.52),
                ("right", 0.72, 0.50),
            ),
            glow=(0.5, 0.42, (240, 180, 41), 24),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "صلاحية الرسوم والاحتفاظ",
            accent=GOLD,
            title_size=48,
        )

        # Primary RIGHT: commanding 3D radial gauge (80%)
        gauge = radial_gauge_3d(
            0.80,
            outer_radius=1.82,
            inner_radius=1.28,
            depth=0.36,
            color=GOLD,
            track_color="#3A2468",
            center_label="80%",
            subtitle="يحتفظون بها",
            label_size=64,
            subtitle_size=38,
            tilt_deg=(18.0, 0.0),
        )

        # Secondary LEFT: clean borderless breakdown (zero icon spam!)
        art_title = ar_title(
            "المادة 19 لسنة 2027",
            size=46,
            color=GOLD,
            max_width=6.4,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        p1 = _bullet_line("فرض وتعديل الرسوم", GOLD, max_width=6.4, size=38)
        p2 = _bullet_line("للمحافظين والوزراء", TEAL, max_width=6.4, size=38)
        detail_stack = rtl_stack(art_title, _hairline(6.0, GOLD, 0.48), p1, p2, buff=0.34, aligned_edge=RIGHT)
        detail = rtl_row(_accent_rail(float(detail_stack.height) + 0.22, GOLD, width=0.09), detail_stack, buff=0.28)

        split = rtl_row(gauge, detail, buff=0.60)
        grid.place_in_body(split, header_mob=hdr, gap=0.20)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s53c.article"),
                (gauge, "grow", "s53c.eighty"),
                (art_title, "right", "s53c.who"),
                (VGroup(p1, p2), "up", "s53c.who"),
            ],
        )


# ------------------------------------------------------------------ S53D


class S53DTax20CancelledVs10(ShotScene):
    """True 20:10 full-width RTL bar comparison: judicially cancelled 20% vs draft 10%."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "documents.jpg",
            focus=(0.50, 0.48),
            darken=0.50,
            tint=0.36,
            sat=0.78,
            blur=1.6,
            scrims=(("top", 0.88, 0.48), ("bottom", 0.90, 0.52)),
            glow=(0.50, 0.42, (251, 113, 133), 16),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "فرق النسبتين وأساس الحساب",
            accent=GOLD,
            title_size=48,
        )

        bars = bar_chart_rtl(
            [
                ("أُلغيت قضائياً (أيار 2026)", 20, "20%", CORAL),
                ("المقترحة بمسودة 2027", 10, "10%", TEAL),
            ],
            max_value=100.0,
            width=11.10,
            bar_height=0.30,
            row_buff=0.34,
            label_size=38,
            is_percent=True,
        )
        basis = _takeaway_strip("أساس الحساب يختلف كلياً بين النسبتين", GOLD, width=11.10)
        body = rtl_stack(bars, basis, buff=0.44, aligned_edge=RIGHT)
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
