"""Chapter 13 (S102–S110, World Bank GTMI 2025 & Saudi/Jordan comparisons) — studio RTL rebuild."""
from __future__ import annotations

from manim import DOWN, RIGHT, Group, ThreeDScene

from chapters._helpers import (
    CH11_PLATES,
    bar_chart_rtl,
    cine_linear_hud as cine,
    comparison_columns,
    gauge_rtl,
    glass_card,
    icon_label_list,
    kpi_badge,
    progress_bar_rtl,
    rtl_grid,
    rtl_row,
)
from components.tokens import C
from pipeline.common import CORAL, GOLD, GREEN, SKY, TEAL, VIOLET

CREAM = C.CREAM


def _hdr_kw(grid, hdr):
    """Keep `cine()` headline aligned flush to the RTLGrid header position."""
    return {
        "head_x": float(hdr.get_center()[0]),
        "head_max_width": float(grid.safe_x - grid.LOGO_CLEAR_LEFT_X),
    }


# ================================================================ chapter 13
class S102GtmiRecall(ThreeDScene):
    """GTMI 2025 recall: studio 2D gauge (46.42) paired with all 4 pillar bars."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s102_gtmi_index_recall.jpg",
            darken=0.48,
            tint=0.42,
            sat=1.12,
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.52)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("مؤشر نضج الحكومة الرقمية", accent=GOLD, title_size=50)
        g_mob = gauge_rtl(
            46.42,
            "العراق · 197 اقتصاداً",
            max_value=100.0,
            value_text="46.4",
            is_percent=False,
            radius=1.42,
            stroke_width=22.0,
            color=GOLD,
            value_size=64,
            label_size=38,
        )
        pillars = bar_chart_rtl(
            [
                ("تقديم الخدمات", 63.88, "63.9", TEAL),
                ("الأنظمة الأساسية", 60.48, "60.5", SKY),
                ("الممكنات", 36.31, "36.3", VIOLET),
                ("مشاركة المواطنين", 25.04, "25.0", CORAL),
            ],
            max_value=100.0,
            width=6.4,
            bar_height=0.22,
            row_buff=0.22,
            label_size=38,
        )
        g.place_in_body(rtl_row(pillars, g_mob, buff=0.65), header_mob=hdr, gap=0.28)
        cine(
            self,
            p,
            hdr,
            [(g_mob.ring, "fade"), (g_mob.value_mob, "pop"), (g_mob.label_mob, "rise")]
            + [(r, "rise") for r in pillars.rows],
            **_hdr_kw(g, hdr),
        )


class S102bCore60(ThreeDScene):
    """Core government systems (~60.5/100) gauge paired with RTL context card."""

    def construct(self):
        p = CH11_PLATES.plate(
            "calculator.jpg",
            darken=0.52,
            tint=0.38,
            focus=(0.42, 0.48),
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.52)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("الأنظمة الأساسية", accent=SKY, title_size=54)
        g_mob = gauge_rtl(
            60.48,
            "نقطة من 100",
            max_value=100.0,
            value_text="60.5",
            is_percent=False,
            radius=1.48,
            stroke_width=22.0,
            color=SKY,
            value_size=64,
            label_size=38,
        )
        info = glass_card(
            "الأنظمة الأساسية · 60.5",
            bullets=[
                "أعلى من المتوسط العام للعراق",
                "البنية والواجهات موجودة فعلاً",
            ],
            accent=SKY,
            icon_name="hdd-stack-fill",
            width=6.4,
            min_height=3.0,
            title_size=42,
            body_size=38,
            opacity=0.80,
            accent_bar="both",
        )
        g.place_in_body(rtl_row(info, g_mob, buff=0.70), header_mob=hdr, gap=0.32)
        cine(
            self,
            p,
            hdr,
            [(g_mob.ring, "fade"), (g_mob.value_mob, "pop"), (g_mob.label_mob, "rise"), (info, "rise")],
            **_hdr_kw(g, hdr),
        )


class S103Services64(ThreeDScene):
    """Public service delivery (~63.9/100) — strongest pillar with RTL progress bar & KPIs."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s103_public_services_64.jpg",
            darken=0.46,
            tint=0.46,
            blur=7,
            focus=(0.42, 0.55),
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.52)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("تقديم الخدمات: الأقوى", accent=TEAL, title_size=52)
        bar = progress_bar_rtl(
            "تقديم الخدمات الرقمية",
            0.6388,
            value_text="63.9 / 100",
            color=TEAL,
            width=10.4,
            height=0.34,
            label_size=40,
        )
        cards = [
            glass_card(
                "63.9",
                body="الأعلى بين المحاور",
                accent=TEAL,
                icon_name="list-check",
                width=3.25,
                min_height=1.95,
                title_size=44,
                body_size=38,
                opacity=0.80,
                accent_bar="right",
            ),
            glass_card(
                "منصات",
                body="واجهات تعمل فعلاً",
                accent=SKY,
                icon_name="display-fill",
                width=3.25,
                min_height=1.95,
                title_size=42,
                body_size=38,
                opacity=0.80,
                accent_bar="right",
            ),
            glass_card(
                "46.4",
                body="المتوسط العام للعراق",
                accent=GOLD,
                icon_name="calculator-fill",
                width=3.25,
                min_height=1.95,
                title_size=44,
                body_size=38,
                opacity=0.80,
                accent_bar="right",
            ),
        ]
        kpis = rtl_row(*cards, buff=0.32)
        body = Group(bar, kpis).arrange(DOWN, buff=0.48, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.34)
        cine(
            self,
            p,
            hdr,
            [(bar, "rise")] + [(c, "pop") for c in cards],
            **_hdr_kw(g, hdr),
        )


class S104Enablers36(ThreeDScene):
    """GovTech Enablers (~36.3/100) — crisp gauge_rtl (zero ring/text overlap) + 5 enablers card."""

    def construct(self):
        p = CH11_PLATES.plate(
            "ch08_10/lab.jpg",
            darken=0.44,
            tint=0.48,
            blur=6,
            focus=(0.5, 0.45),
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.52)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("الممكنات: متأخرة", accent=VIOLET, title_size=54)
        g_mob = gauge_rtl(
            36.31,
            "نقطة من 100",
            max_value=100.0,
            value_text="36.3",
            is_percent=False,
            radius=1.48,
            stroke_width=22.0,
            color=VIOLET,
            value_size=64,
            label_size=38,
        )
        enablers = glass_card(
            "خمسة ممكنات ناقصة",
            bullets=[
                "الاستراتيجية والمؤسسات",
                "القوانين والأطر التشريعية",
                "المهارات والابتكار",
            ],
            accent=VIOLET,
            icon_name="gear-fill",
            width=6.4,
            min_height=3.2,
            title_size=42,
            body_size=38,
            opacity=0.80,
            accent_bar="both",
        )
        g.place_in_body(rtl_row(enablers, g_mob, buff=0.70), header_mob=hdr, gap=0.32)
        cine(
            self,
            p,
            hdr,
            [(g_mob.ring, "fade"), (g_mob.value_mob, "pop"), (g_mob.label_mob, "rise"), (enablers, "rise")],
            **_hdr_kw(g, hdr),
        )


class S105Engagement25(ThreeDScene):
    """Citizen Engagement (~25.0/100) — weakest link in GTMI 2025."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s105_citizen_engagement_25.jpg",
            darken=0.36,
            tint=0.52,
            focus=(0.5, 0.42),
            scrims=(("top", 0.94, 0.44), ("bottom", 0.95, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("مشاركة المواطنين: الأضعف", accent=CORAL, title_size=52)
        g_mob = gauge_rtl(
            25.04,
            "أضعف حلقة · من 100",
            max_value=100.0,
            value_text="25.0",
            is_percent=False,
            radius=1.48,
            stroke_width=22.0,
            color=CORAL,
            value_size=64,
            label_size=38,
        )
        parts = glass_card(
            "صوت المواطن غائب",
            bullets=[
                "التغذية الراجعة للمواطن",
                "البيانات المفتوحة",
                "الحكومة المفتوحة",
            ],
            accent=CORAL,
            icon_name="people-fill",
            width=6.4,
            min_height=3.2,
            title_size=42,
            body_size=38,
            opacity=0.80,
            accent_bar="both",
        )
        g.place_in_body(rtl_row(parts, g_mob, buff=0.70), header_mob=hdr, gap=0.32)
        cine(
            self,
            p,
            hdr,
            [(g_mob.ring, "fade"), (g_mob.value_mob, "pop"), (g_mob.label_mob, "rise"), (parts, "rise")],
            **_hdr_kw(g, hdr),
        )


class S106CoreAndTotal(ThreeDScene):
    """All 4 GTMI pillars alongside the 46.42 overall average across 197 economies."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s106_gtmi_core_and_total.jpg",
            darken=0.40,
            tint=0.50,
            focus=(0.5, 0.4),
            scrims=(("top", 0.92, 0.44), ("bottom", 0.94, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("المحصلة: أقل من النصف", accent=GOLD, title_size=52)
        total_kpi = kpi_badge(
            "46.42",
            "متوسط 4 محاور",
            unit="من 197 اقتصاداً",
            accent=GOLD,
            icon_name="calculator-fill",
            value_size=60,
            label_size=38,
            width=3.85,
            opacity=0.84,
        )
        chart = bar_chart_rtl(
            [
                ("تقديم الخدمات", 63.88, "63.9", TEAL),
                ("الأنظمة الأساسية", 60.48, "60.5", SKY),
                ("الممكنات", 36.31, "36.3", VIOLET),
                ("مشاركة المواطنين", 25.04, "25.0", CORAL),
            ],
            max_value=100.0,
            width=6.65,
            bar_height=0.22,
            row_buff=0.24,
            label_size=38,
        )
        g.place_in_body(rtl_row(chart, total_kpi, buff=0.45), header_mob=hdr, gap=0.28)
        cine(
            self,
            p,
            hdr,
            [(total_kpi, "pop")] + [(r, "rise") for r in chart.rows],
            **_hdr_kw(g, hdr),
        )


class S107RealProblem(ThreeDScene):
    """Shared-baseline RTL bar chart proving the gap is governance & engagement, not interfaces."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s107_governance_real_problem.jpg",
            darken=0.48,
            tint=0.42,
            sat=1.12,
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.52)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("وين الخلل الحقيقي؟", accent=GOLD, title_size=54)
        chart = bar_chart_rtl(
            [
                ("تقديم الخدمات", 63.88, "63.9", TEAL),
                ("الأنظمة الأساسية", 60.48, "60.5", SKY),
                ("الممكنات", 36.31, "36.3", VIOLET),
                ("مشاركة المواطنين", 25.04, "25.0", CORAL),
            ],
            max_value=100.0,
            width=10.4,
            bar_height=0.20,
            row_buff=0.14,
            label_size=38,
        )
        verdict = glass_card(
            "الواجهة تشتغل… الحوكمة متأخرة",
            accent=GOLD,
            icon_name="exclamation-triangle-fill",
            width=10.4,
            min_height=0.82,
            title_size=38,
            opacity=0.82,
            accent_bar="right",
        )
        body = Group(chart, verdict).arrange(DOWN, buff=0.22, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.20)
        cine(
            self,
            p,
            hdr,
            [(r, "rise") for r in chart.rows] + [(verdict, "pop")],
            **_hdr_kw(g, hdr),
        )


class S108SaudiJordan(ThreeDScene):
    """Restored regional GTMI 2025 comparison: Saudi Arabia (99.64) & Jordan (91.40) vs Iraq (46.42)."""

    def construct(self):
        p = CH11_PLATES.plate(
            "riyadh.jpg",
            darken=0.46,
            tint=0.44,
            scrims=(("top", 0.92, 0.46), ("bottom", 0.94, 0.56)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("العراق وجيرانه بمؤشر النضج", accent=GOLD, title_size=50)
        chart = bar_chart_rtl(
            [
                ("السعودية · الفئة الأولى", 99.64, "99.64", GREEN),
                ("الأردن · الفئة الأولى", 91.40, "91.40", SKY),
                ("العراق · الفئة المتوسطة", 46.42, "46.42", GOLD),
            ],
            max_value=100.0,
            width=10.4,
            bar_height=0.24,
            row_buff=0.18,
            label_size=38,
        )
        gap_cards = [
            glass_card(
                "53.2+",
                body="فارق السعودية",
                accent=GREEN,
                width=3.25,
                min_height=1.50,
                title_size=44,
                body_size=38,
                opacity=0.80,
                accent_bar="right",
            ),
            glass_card(
                "45.0+",
                body="فارق الأردن",
                accent=SKY,
                width=3.25,
                min_height=1.50,
                title_size=44,
                body_size=38,
                opacity=0.80,
                accent_bar="right",
            ),
            glass_card(
                "197",
                body="اقتصاداً بالمؤشر",
                accent=GOLD,
                width=3.25,
                min_height=1.50,
                title_size=44,
                body_size=38,
                opacity=0.80,
                accent_bar="right",
            ),
        ]
        gaps = rtl_row(*gap_cards, buff=0.32)
        body = Group(chart, gaps).arrange(DOWN, buff=0.24, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.20)
        cine(
            self,
            p,
            hdr,
            [(r, "rise") for r in chart.rows] + [(c, "pop") for c in gap_cards],
            **_hdr_kw(g, hdr),
        )


class S109JordanOneEntity(ThreeDScene):
    """Jordan 2019 transformation: converting existing ICT ministry instead of adding a rival."""

    def construct(self):
        p = CH11_PLATES.plate(
            "amman.jpg",
            darken=0.38,
            tint=0.46,
            zoom=1.7,
            focus=(0.5, 0.42),
            sat=1.15,
            scrims=(("top", 0.95, 0.48), ("bottom", 0.96, 0.58)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("الأردن: تحويل لا إضافة", accent=GOLD, title_size=52)
        cols = comparison_columns(
            "الاتصالات سابقاً",
            "الاقتصاد الرقمي 2019",
            right_items=[
                "وزارة الاتصالات وتكنولوجيا المعلومات",
                "تحوّلت بدلاً من استحداث منافس",
            ],
            left_items=[
                "جهة واحدة بصلاحيات محسومة",
                "مع هيئة تنظيم اتصالات مستقلة",
            ],
            right_accent=SKY,
            left_accent=GOLD,
            right_icon="broadcast",
            left_icon="bank",
            col_width=5.35,
            min_height=3.25,
            buff=0.48,
            opacity=0.82,
        )
        g.place_in_body(cols, header_mob=hdr, gap=0.34)
        cine(
            self,
            p,
            hdr,
            [(cols.right_col, "rise"), (cols.left_col, "pop")],
            **_hdr_kw(g, hdr),
        )


class S110Benchmark(ThreeDScene):
    """Baseline 46.42 (GTMI 2025) paired with the three measurement tests."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s110_gtmi_benchmark_tigris.jpg",
            darken=0.52,
            tint=0.40,
            scrims=(("top", 0.90, 0.44), ("bottom", 0.92, 0.52)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("خط الأساس قبل الحكم", accent=GOLD, title_size=54)
        g_mob = gauge_rtl(
            46.42,
            "خط أساس 2025",
            max_value=100.0,
            value_text="46.4",
            is_percent=False,
            radius=1.45,
            stroke_width=22.0,
            color=GOLD,
            value_size=64,
            label_size=38,
        )
        tests = icon_label_list(
            [
                ("calculator-fill", "حساب شفاف ومُدقق", None, GOLD),
                ("file-earmark-text-fill", "قانون يحسم الصلاحيات", None, TEAL),
                ("phone-fill", "معاملة تخلص بالموبايل", None, VIOLET),
            ],
            title_size=42,
            max_width=6.6,
            icon_height=0.54,
            item_buff=0.42,
        )
        g.split(tests, g_mob, buff=0.70, header_mob=hdr, gap=0.32)
        cine(
            self,
            p,
            hdr,
            [(g_mob.ring, "fade"), (g_mob.value_mob, "pop"), (g_mob.label_mob, "rise")]
            + [(r, "rise") for r in tests.rows],
            **_hdr_kw(g, hdr),
        )
