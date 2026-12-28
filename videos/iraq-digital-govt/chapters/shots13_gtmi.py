"""Chapter 13 (S102–S110, World Bank GTMI 2025 & Saudi/Jordan comparisons) — Wave 30F RTL rebuild.

Imports canonical `GTMI_IRAQ_SCORE` from `episode_facts.py`, removes all cramped
3.20/3.30/3.40 height caps so GTMI cards/gauges breathe cleanly on mobile, fixes
S108 Arabic BiDi ordering on gap cards, and equalizes rows via `card_row`.
"""
from __future__ import annotations

from functools import partial

from episode_facts import GTMI_IRAQ_SCORE
from manim import DOWN, RIGHT, UP, Group

from chapters._helpers import (
    CH11_PLATES,
    bar_chart_rtl,
    cine_linear_hud as cine,
    glass_card,
    icon_label_list,
    kpi_badge,
    progress_bar_rtl,
    rtl_grid,
)
from components import ShotScene
from components.arabic import ar_numeric_expr
from components.cards import card_row
from components.charts import speedometer_gauge
from components.shot_helpers import _hdr_kw, play_rehook_beat as _play_rehook_beat
from components.tokens import C, OPACITY
from pipeline.common import CORAL, GOLD, GREEN, SKY, TEAL, VIOLET

CREAM = C.CREAM
GTMI_1DP = f"{GTMI_IRAQ_SCORE:.1f}"
GTMI_2DP = f"{GTMI_IRAQ_SCORE:.2f}"

play_rehook_beat = partial(
    _play_rehook_beat,
    cue_key="s107.gap",
    text="الفجوة بالحوكمة والمشاركة",
    accent=GOLD,
    icon_name="exclamation-triangle-fill",
    bottom_buff=1.55,
)


# ================================================================ chapter 13
class S102GtmiRecall(ShotScene):
    """GTMI 2025 recall: studio 3D gauge (GTMI_IRAQ_SCORE) paired with all 4 pillar bars."""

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
        g_mob = speedometer_gauge(
            GTMI_IRAQ_SCORE,
            "من 100 · 197 اقتصاداً",
            max_value=100.0,
            value_text=GTMI_1DP,
            is_percent=False,
            radius=1.35,
            size="hero",
            color=GOLD,
            value_size=62,
            label_size=38,
        )
        pillars = bar_chart_rtl(
            [
                ("الخدمات", 63.88, "63.9", TEAL),
                ("الأنظمة", 60.48, "60.5", SKY),
                ("الممكنات", 36.31, "36.3", VIOLET),
                ("المشاركة", 25.04, "25.0", CORAL),
            ],
            max_value=100.0,
            width=5.65,
            bar_height=0.18,
            row_buff=0.12,
            label_size=38,
        )
        g.split(g_mob, pillars, buff=0.28, header_mob=hdr, gap=0.16)
        cine(
            self,
            p,
            hdr,
            [(g_mob, "pop")] + [(r, "rise") for r in pillars.rows],
            **_hdr_kw(g, hdr),
        )


class S102bCore60(ShotScene):
    """Core government systems (~60.5/100) hero speedometer gauge on RIGHT paired with RTL context card on LEFT."""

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
        g_mob = speedometer_gauge(
            60.48,
            "نقطة من 100",
            max_value=100.0,
            value_text="60.5",
            is_percent=False,
            radius=1.55,
            size="hero",
            color=SKY,
            value_size=64,
            label_size=38,
        )
        info = glass_card(
            "الأنظمة الأساسية",
            body="أعلى من متوسط العراق، والبنية والواجهات موجودة فعلاً",
            accent=SKY,
            icon_name="hdd-stack-fill",
            width=6.3,
            min_height=2.65,
            title_size=42,
            body_size=38,
            opacity=OPACITY.glass,
        )
        g.split(g_mob, info, buff=0.55, header_mob=hdr, gap=0.28)
        cine(
            self,
            p,
            hdr,
            [(g_mob, "pop"), (info, "rise")],
            **_hdr_kw(g, hdr),
        )


class S103Services64(ShotScene):
    """Public service delivery (~63.9/100) — strongest pillar with RTL progress bar & equalized `card_row`."""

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
                body="الأعلى بالمحاور",
                accent=TEAL,
                icon_name="list-check",
                width=3.50,
                min_height=2.05,
                title_size=40,
                body_size=38,
                opacity=0.82,
                content_align="top",
            ),
            glass_card(
                "منصات",
                body="واجهات تعمل",
                accent=SKY,
                icon_name="display-fill",
                width=3.50,
                min_height=2.05,
                title_size=40,
                body_size=38,
                opacity=0.82,
                content_align="top",
            ),
            glass_card(
                GTMI_1DP,
                body="متوسط العراق",
                accent=GOLD,
                icon_name="calculator-fill",
                width=3.50,
                min_height=2.05,
                title_size=40,
                body_size=38,
                opacity=0.82,
                content_align="top",
            ),
        ]
        kpis = card_row(cards, buff=0.22, aligned_edge=UP, rtl=True)
        body = Group(bar, kpis).arrange(DOWN, buff=0.26, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.20)
        cine(
            self,
            p,
            hdr,
            [(bar, "rise")] + [(c, "pop") for c in cards],
            **_hdr_kw(g, hdr),
        )


class S104Enablers36(ShotScene):
    """GovTech Enablers (~36.3/100) — high-contrast WCAG AA 3D arc gauge + bulleted 5 enablers card."""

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
        hdr = g.header_zone("الممكنات: متأخرة", accent=VIOLET, title_size=50)
        g_mob = speedometer_gauge(
            36.31,
            "نقطة من 100",
            max_value=100.0,
            value_text="36.3",
            is_percent=False,
            radius=1.55,
            size="hero",
            color=VIOLET,
            value_size=64,
            label_size=38,
        )
        enablers = glass_card(
            "خمسة ممكنات",
            body="الاستراتيجية · المؤسسات · القوانين · المهارات · الابتكار",
            accent=VIOLET,
            icon_name="gear-fill",
            width=6.35,
            min_height=2.65,
            title_size=42,
            body_size=38,
            opacity=OPACITY.glass,
        )
        g.split(g_mob, enablers, buff=0.55, header_mob=hdr, gap=0.24)
        cine(
            self,
            p,
            hdr,
            [(g_mob, "pop"), (enablers, "rise")],
            **_hdr_kw(g, hdr),
        )


class S105Engagement25(ShotScene):
    """Citizen Engagement (~25.0/100) — weakest link in GTMI 2025 with hero speedometer on RIGHT."""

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
        g_mob = speedometer_gauge(
            25.04,
            "نقطة من 100",
            max_value=100.0,
            value_text="25.0",
            is_percent=False,
            radius=1.55,
            size="hero",
            color=CORAL,
            value_size=64,
            label_size=38,
        )
        parts = glass_card(
            "غياب المواطن",
            body="التغذية الراجعة · البيانات المفتوحة · الحكومة المفتوحة",
            accent=CORAL,
            icon_name="people-fill",
            width=6.35,
            min_height=2.65,
            title_size=42,
            body_size=38,
            opacity=OPACITY.glass,
            content_align="top",
        )
        g.split(g_mob, parts, buff=0.55, header_mob=hdr, gap=0.24)
        cine(
            self,
            p,
            hdr,
            [(g_mob, "pop"), (parts, "rise")],
            **_hdr_kw(g, hdr),
        )


class S106CoreAndTotal(ShotScene):
    """Hero GTMI average on RIGHT paired with all 4 GTMI pillars on LEFT."""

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
        hdr = g.header_zone("المحصلة: أقل من النصف", accent=GOLD, title_size=50)
        total_kpi = kpi_badge(
            GTMI_2DP,
            "المتوسط",
            unit="من 100",
            unit_color=C.CREAM,
            sublabel="من 197 اقتصاداً",
            accent=GOLD,
            icon_name="calculator-fill",
            value_size=52,
            label_size=38,
            width=5.55,
            opacity=OPACITY.kpi,
        )
        chart = bar_chart_rtl(
            [
                ("الخدمات", 63.88, "63.9", TEAL),
                ("الأنظمة", 60.48, "60.5", SKY),
                ("الممكنات", 36.31, "36.3", VIOLET),
                ("المشاركة", 25.04, "25.0", CORAL),
            ],
            max_value=100.0,
            width=5.10,
            bar_height=0.18,
            row_buff=0.12,
            label_size=38,
        )
        g.split(total_kpi, chart, buff=0.26, header_mob=hdr, gap=0.22)
        cine(
            self,
            p,
            hdr,
            [(total_kpi, "pop")] + [(r, "rise") for r in chart.rows],
            **_hdr_kw(g, hdr),
        )


class S107RealProblem(ShotScene):
    """Shared-baseline 3D RTL bar chart on RIGHT proving the gap is governance & engagement + Ch13 rehook."""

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
        hdr = g.header_zone("وين الخلل الحقيقي؟", accent=GOLD, title_size=50)
        chart = bar_chart_rtl(
            [
                ("الخدمات", 63.88, "63.9", TEAL),
                ("الأنظمة", 60.48, "60.5", SKY),
                ("الممكنات", 36.31, "36.3", VIOLET),
                ("المشاركة", 25.04, "25.0", CORAL),
            ],
            max_value=100.0,
            width=5.55,
            bar_height=0.18,
            row_buff=0.12,
            label_size=38,
        )
        verdict = glass_card(
            "الحوكمة",
            body="الممكنات والمشاركة هي الفجوة",
            accent=GOLD,
            icon_name="exclamation-triangle-fill",
            width=5.15,
            min_height=2.40,
            title_size=42,
            body_size=38,
            opacity=OPACITY.glass,
            content_align="top",
        )
        g.split(chart, verdict, buff=0.35, header_mob=hdr, gap=0.16)
        cine(
            self,
            p,
            hdr,
            [(r, "rise") for r in chart.rows] + [(verdict, "pop")],
            **_hdr_kw(g, hdr),
        )
        play_rehook_beat(self, cue_key="s107.gap")


class S108SaudiJordan(ShotScene):
    """Regional GTMI 2025 comparison with explicit point units and dual-color gap `kpi_badge` plaques."""

    def construct(self):
        p = CH11_PLATES.plate(
            "riyadh.jpg",
            darken=0.46,
            tint=0.44,
            scrims=(("top", 0.92, 0.46), ("bottom", 0.94, 0.56)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("العراق وجيرانه بمؤشر النضج", accent=GOLD, title_size=48)
        chart = bar_chart_rtl(
            [
                ("السعودية · الفئة الأولى", 99.64, "99.64", GREEN),
                ("الأردن · الفئة الأولى", 91.40, "91.40", SKY),
                ("العراق · الفئة المتوسطة", GTMI_IRAQ_SCORE, GTMI_2DP, GOLD),
            ],
            max_value=100.0,
            width=10.4,
            bar_height=0.14,
            row_buff=0.04,
            label_size=38,
        )
        gap_cards = [
            kpi_badge(
                ar_numeric_expr("+53.2"),
                "السعودية",
                unit="نقطة",
                unit_color=C.CREAM,
                accent=GREEN,
                icon_name="graph-up-arrow",
                value_size=44,
                label_size=38,
                width=5.20,
                opacity=OPACITY.kpi,
            ),
            kpi_badge(
                ar_numeric_expr("+45.0"),
                "الأردن",
                unit="نقطة",
                unit_color=C.CREAM,
                accent=SKY,
                icon_name="graph-up-arrow",
                value_size=44,
                label_size=38,
                width=5.20,
                opacity=OPACITY.kpi,
            ),
        ]
        gaps = card_row(gap_cards, buff=0.24, aligned_edge=UP, rtl=True)
        body = Group(chart, gaps).arrange(DOWN, buff=0.12, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.08)
        cine(
            self,
            p,
            hdr,
            [(r, "rise") for r in chart.rows] + [(c, "pop") for c in gap_cards],
            **_hdr_kw(g, hdr),
        )


class S109JordanOneEntity(ShotScene):
    """Jordan 2019 transformation: generous mobile-safe comparison columns (no cramped 3.20 cap)."""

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
        hdr = g.header_zone("الأردن: تحويل لا إضافة", accent=GOLD, title_size=50)
        right_col = glass_card(
            "سابقاً",
            body="تحوّلت وزارة الاتصالات بدل استحداث منافس",
            accent=SKY,
            icon_name="broadcast",
            width=5.45,
            min_height=2.85,
            title_size=38,
            body_size=38,
            opacity=0.82,
            content_align="top",
        )
        left_col = glass_card(
            "الآن",
            body="الاقتصاد الرقمي جهة واحدة منذ 2019 بصلاحيات محسومة",
            accent=GOLD,
            icon_name="bank",
            width=5.45,
            min_height=2.85,
            title_size=38,
            body_size=38,
            opacity=0.82,
            content_align="top",
        )
        cols = card_row([right_col, left_col], buff=0.32, aligned_edge=UP, rtl=True)
        g.place_in_body(cols, header_mob=hdr, gap=0.24)
        cine(
            self,
            p,
            hdr,
            [(right_col, "rise"), (left_col, "pop")],
            **_hdr_kw(g, hdr),
        )


class S110Benchmark(ShotScene):
    """Baseline GTMI 2025 paired with the three measurement tests."""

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
        g_mob = speedometer_gauge(
            GTMI_IRAQ_SCORE,
            "أساس 2025 · من 100",
            max_value=100.0,
            value_text=GTMI_1DP,
            is_percent=False,
            radius=1.18,
            size="hero",
            color=GOLD,
            value_size=56,
            label_size=38,
        )
        tests = icon_label_list(
            [
                ("calculator-fill", "حساب شفاف", None, GOLD),
                ("file-earmark-text-fill", "قانون واضح", None, TEAL),
                ("phone-fill", "معاملة بالموبايل", None, VIOLET),
            ],
            title_size=38,
            max_width=5.8,
            icon_height=0.52,
            item_buff=0.36,
        )
        g.split(g_mob, tests, buff=0.20, header_mob=hdr, gap=0.22)
        cine(
            self,
            p,
            hdr,
            [(g_mob, "pop")] + [(r, "rise") for r in tests.rows],
            **_hdr_kw(g, hdr),
        )
