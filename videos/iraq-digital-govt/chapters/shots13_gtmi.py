"""Chapter 13 (S102–S110, World Bank GTMI 2025 & Saudi/Jordan comparisons) — Ground-up boxless RTL rebuild.

Enlarges hero gauges on RIGHT, replaces repetitive purple glass cards with crisp boxless
editorial typography and vertical/horizontal hairlines, spotlights weak governance pillars,
and preserves canonical `GTMI_IRAQ_SCORE` (`46.42`) and regional benchmark figures.
"""
from __future__ import annotations

from functools import partial

from episode_facts import GTMI_IRAQ_SCORE
from manim import DOWN, RIGHT, UP, Group, Line

from chapters._helpers import (
    CH11_PLATES,
    ar,
    ar_paragraph,
    bar_chart_rtl,
    cine_linear_hud as cine,
    progress_bar_rtl,
    rtl_grid,
    rtl_row,
    rtl_stack,
)
from components import ShotScene
from components.arabic import ar_numeric_expr
from components.badges import bignum, fit_arabic_text, icon_badge
from components.charts import speedometer_gauge
from components.shot_helpers import _hdr_kw, play_rehook_beat as _play_rehook_beat
from components.tokens import C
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


from chapters.shots11_data import (
    _accent_rule,
    _editorial_line,
    _h_divider,
    _v_divider,
)


def _stat_col(
    primary: str,
    secondary: str,
    accent: str,
    *,
    max_width: float = 3.3,
    is_numeric: bool = True,
    primary_size: int = 56,
    sec_size: int = 38,
) -> Group:
    rule = _accent_rule(width=min(1.4, max_width * 0.44), color=accent)
    pri = (
        bignum(primary, size=primary_size, color=accent, bg=C.BG)
        if is_numeric
        else fit_arabic_text(
            primary,
            max_width=max_width,
            size=primary_size,
            color=accent,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
    )
    sec = fit_arabic_text(
        secondary,
        max_width=max_width,
        size=sec_size,
        color=CREAM,
        bg=C.BG,
        max_lines=1,
        aligned_edge=RIGHT,
        strict_single_line=True,
    )
    return rtl_stack(rule, pri, sec, buff=0.16, aligned_edge=RIGHT)


# ================================================================ chapter 13
class S102GtmiRecall(ShotScene):
    """Enlarged 46.4 gauge on RIGHT, crisp vertical divider, darker readability scrim, 4 clean pillar bars on LEFT."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s102_gtmi_index_recall.jpg",
            darken=0.60,
            tint=0.46,
            blur=3,
            scrims=(("top", 0.94, 0.46), ("bottom", 0.94, 0.56)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("مؤشر نضج الحكومة الرقمية", accent=GOLD, title_size=50)

        g_mob = speedometer_gauge(
            GTMI_IRAQ_SCORE,
            "من 100 · 197 اقتصادا",
            max_value=100.0,
            value_text=GTMI_1DP,
            is_percent=False,
            radius=1.46,
            size="hero",
            color=GOLD,
            value_size=66,
            label_size=38,
        )
        divider = _v_divider(height=3.6, color=GOLD, opacity=0.48)
        pillars = bar_chart_rtl(
            [
                ("الخدمات", 63.88, "63.9", TEAL),
                ("الأنظمة", 60.48, "60.5", SKY),
                ("الممكنات", 36.31, "36.3", VIOLET),
                ("المشاركة", 25.04, "25.0", CORAL),
            ],
            max_value=100.0,
            width=5.40,
            bar_height=0.20,
            row_buff=0.16,
            label_size=38,
        )
        body = rtl_row(g_mob, divider, pillars, buff=0.28)
        g.place_in_body(body, header_mob=hdr, gap=0.16)
        cine(
            self,
            p,
            hdr,
            [(g_mob, "pop"), (divider, "fade")] + [(r, "rise") for r in pillars.rows],
            **_hdr_kw(g, hdr),
        )


class S102bCore60(ShotScene):
    """Enlarged 60.5 gauge on RIGHT, crisp vertical divider, clean boxless editorial insight on LEFT (no redundant title)."""

    def construct(self):
        p = CH11_PLATES.plate(
            "calculator.jpg",
            darken=0.58,
            tint=0.44,
            blur=4,
            focus=(0.42, 0.48),
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.54)),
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
            radius=1.58,
            size="hero",
            color=SKY,
            value_size=68,
            label_size=38,
        )
        divider = _v_divider(height=3.5, color=SKY, opacity=0.48)
        rule = _accent_rule(width=1.8, color=SKY)
        lead = fit_arabic_text(
            "أعلى من متوسط العراق",
            max_width=6.20,
            size=42,
            color=SKY,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        insight = ar_paragraph(
            "البنية التحتية والواجهات موجودة فعلاً وتعمل، والخلل ليس ببناء منصات جديدة",
            max_width=6.20,
            size=38,
            color=CREAM,
        )
        left_col = rtl_stack(rule, lead, insight, buff=0.26, aligned_edge=RIGHT)
        body = rtl_row(g_mob, divider, left_col, buff=0.34)
        g.place_in_body(body, header_mob=hdr, gap=0.18)
        cine(
            self,
            p,
            hdr,
            [(g_mob, "pop"), (divider, "fade"), (left_col, "rise")],
            **_hdr_kw(g, hdr),
        )


class S103Services64(ShotScene):
    """Commanding full-width 63.9/100 bar with 46.4 benchmark tick + clean boxless 3-column stat strip below."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s103_public_services_64.jpg",
            darken=0.56,
            tint=0.46,
            blur=7,
            focus=(0.42, 0.55),
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("تقديم الخدمات: الأقوى", accent=TEAL, title_size=52)

        bar = progress_bar_rtl(
            "تقديم الخدمات الرقمية",
            0.6388,
            value_text="63.9 / 100",
            color=TEAL,
            width=10.8,
            height=0.36,
            label_size=40,
        )
        # Benchmark vertical tick aligned cleanly to 46.4% from right end of track
        tick_line = Line(UP * 0.24, DOWN * 0.24, color=GOLD, stroke_width=3.5)
        tick_lbl = ar(f"متوسط العراق {GTMI_1DP}", size=38, color=GOLD)
        bench_note = rtl_row(tick_line, tick_lbl, buff=0.14)

        sep = _h_divider(width=11.0, color=C.BORDER, opacity=0.42)
        s1 = _stat_col("63.9", "الأعلى بالمحاور", TEAL, max_width=3.80, is_numeric=True, primary_size=56)
        s2 = _stat_col("منصات", "واجهات تعمل", SKY, max_width=3.42, is_numeric=False, primary_size=46)
        s3 = _stat_col(GTMI_1DP, "متوسط العراق", GOLD, max_width=3.72, is_numeric=True, primary_size=56)
        d1 = _v_divider(height=1.7, color=C.BORDER, opacity=0.45)
        d2 = _v_divider(height=1.7, color=C.BORDER, opacity=0.45)
        strip = rtl_row(s1, d1, s2, d2, s3, buff=0.10, aligned_edge=UP)

        body = rtl_stack(bar, bench_note, sep, strip, buff=0.28, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.18)
        cine(
            self,
            p,
            hdr,
            [(bar, "rise"), (bench_note, "fade"), (sep, "fade"), (s1, "pop"), (d1, "fade"), (s2, "pop"), (d2, "fade"), (s3, "pop")],
            **_hdr_kw(g, hdr),
        )


class S104Enablers36(ShotScene):
    """Enlarged 36.3 gauge on RIGHT, crisp vertical divider, clean boxless 5-enabler breakdown on LEFT."""

    def construct(self):
        p = CH11_PLATES.plate(
            "ch08_10/lab.jpg",
            darken=0.56,
            tint=0.48,
            blur=7,
            focus=(0.5, 0.45),
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("الممكنات: متأخرة", accent=VIOLET, title_size=52)

        g_mob = speedometer_gauge(
            36.31,
            "نقطة من 100",
            max_value=100.0,
            value_text="36.3",
            is_percent=False,
            radius=1.42,
            size="hero",
            color=VIOLET,
            value_size=66,
            label_size=38,
        )
        divider = _v_divider(height=3.6, color=VIOLET, opacity=0.48)

        lead = fit_arabic_text(
            "خمسة ممكنات",
            max_width=6.80,
            size=46,
            color=VIOLET,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        row1 = _editorial_line("الاستراتيجية · المؤسسات", VIOLET, max_width=6.80, size=38)
        row2 = _editorial_line("القوانين · المهارات", SKY, max_width=6.80, size=38)
        row3 = _editorial_line("الابتكار الحكومي", GOLD, max_width=6.80, size=38)
        left_col = rtl_stack(lead, row1, row2, row3, buff=0.34, aligned_edge=RIGHT)
        body = rtl_row(g_mob, divider, left_col, buff=0.26)
        g.place_in_body(body, header_mob=hdr, gap=0.18)
        cine(
            self,
            p,
            hdr,
            [(g_mob, "pop"), (divider, "fade"), (lead, "rise"), (row1, "rise"), (row2, "rise"), (row3, "rise")],
            **_hdr_kw(g, hdr),
        )


class S105Engagement25(ShotScene):
    """Enlarged 25.0 gauge on RIGHT, crisp vertical divider, clean boxless 3-point breakdown on LEFT."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s105_citizen_engagement_25.jpg",
            darken=0.56,
            tint=0.48,
            blur=3,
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
            radius=1.72,
            size="hero",
            color=CORAL,
            value_size=70,
            label_size=38,
        )
        divider = _v_divider(height=3.6, color=CORAL, opacity=0.48)

        lead = fit_arabic_text(
            "غياب المواطن",
            max_width=5.8,
            size=46,
            color=CORAL,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        p1 = _editorial_line("التغذية الراجعة", CORAL, max_width=5.8, size=40)
        p2 = _editorial_line("البيانات المفتوحة", GOLD, max_width=5.8, size=40)
        p3 = _editorial_line("الحكومة المفتوحة", SKY, max_width=5.8, size=40)
        left_col = rtl_stack(lead, p1, p2, p3, buff=0.34, aligned_edge=RIGHT)
        body = rtl_row(g_mob, divider, left_col, buff=0.46)
        g.place_in_body(body, header_mob=hdr, gap=0.18)
        cine(
            self,
            p,
            hdr,
            [(g_mob, "pop"), (divider, "fade"), (lead, "rise"), (p1, "rise"), (p2, "rise"), (p3, "rise")],
            **_hdr_kw(g, hdr),
        )


class S106CoreAndTotal(ShotScene):
    """Monumental boxless 46.42 hero readout on RIGHT, crisp vertical divider, 4 clean horizontal bars on LEFT."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s106_gtmi_core_and_total.jpg",
            darken=0.56,
            tint=0.48,
            blur=3,
            focus=(0.5, 0.4),
            scrims=(("top", 0.92, 0.44), ("bottom", 0.94, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("المحصلة: أقل من النصف", accent=GOLD, title_size=50)

        rule = _accent_rule(width=2.0, color=GOLD)
        hero_val = bignum(GTMI_2DP, size=102, color=GOLD, bg=C.BG)
        hero_sub = fit_arabic_text(
            "من 100 · 197 اقتصادا",
            max_width=5.35,
            size=38,
            color=C.TEXT_SOFT,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        right_hero = rtl_stack(rule, hero_val, hero_sub, buff=0.22, aligned_edge=RIGHT)

        divider = _v_divider(height=3.6, color=GOLD, opacity=0.48)
        chart = bar_chart_rtl(
            [
                ("الخدمات", 63.88, "63.9", TEAL),
                ("الأنظمة", 60.48, "60.5", SKY),
                ("الممكنات", 36.31, "36.3", VIOLET),
                ("المشاركة", 25.04, "25.0", CORAL),
            ],
            max_value=100.0,
            width=5.20,
            bar_height=0.20,
            row_buff=0.16,
            label_size=38,
        )
        body = rtl_row(right_hero, divider, chart, buff=0.30)
        g.place_in_body(body, header_mob=hdr, gap=0.18)
        cine(
            self,
            p,
            hdr,
            [(right_hero, "pop"), (divider, "fade")] + [(r, "rise") for r in chart.rows],
            **_hdr_kw(g, hdr),
        )


class S107RealProblem(ShotScene):
    """Spotlights the 2 weak bars (36.3 & 25.0) on RIGHT with dimmed top 2 bars, crisp divider, boxless diagnosis on LEFT."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s107_governance_real_problem.jpg",
            darken=0.58,
            tint=0.44,
            blur=3,
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("وين الخلل الحقيقي؟", accent=GOLD, title_size=52)

        chart = bar_chart_rtl(
            [
                ("الخدمات", 63.88, "63.9", TEAL),
                ("الأنظمة", 60.48, "60.5", SKY),
                ("الممكنات", 36.31, "36.3", VIOLET),
                ("المشاركة", 25.04, "25.0", CORAL),
            ],
            max_value=100.0,
            width=5.75,
            bar_height=0.20,
            row_buff=0.16,
            label_size=38,
        )
        # Spotlight the 2 weak pillars by dimming the stronger top 2 bars
        chart.rows[0].set_opacity(0.38)
        chart.rows[1].set_opacity(0.38)

        divider = _v_divider(height=3.6, color=GOLD, opacity=0.48)
        rule = _accent_rule(width=1.8, color=GOLD)
        diag_title = fit_arabic_text(
            "الحوكمة",
            max_width=4.5,
            size=52,
            color=GOLD,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        diag_body = ar_paragraph(
            "الممكنات والمشاركة هي الفجوة الحقيقية",
            max_width=4.5,
            size=38,
            color=CREAM,
        )
        left_diag = rtl_stack(rule, diag_title, diag_body, buff=0.26, aligned_edge=RIGHT)

        body = rtl_row(chart, divider, left_diag, buff=0.48)
        g.place_in_body(body, header_mob=hdr, gap=0.16)
        cine(
            self,
            p,
            hdr,
            [(r, "rise") for r in chart.rows] + [(divider, "fade"), (left_diag, "pop")],
            **_hdr_kw(g, hdr),
        )
        play_rehook_beat(self, cue_key="s107.gap")


class S108SaudiJordan(ShotScene):
    """Enlarged 3-bar regional GTMI comparison above clean boxless 2-column gap strip with BiDi '+'."""

    def construct(self):
        p = CH11_PLATES.plate(
            "riyadh.jpg",
            darken=0.56,
            tint=0.44,
            blur=3,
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
            width=10.8,
            bar_height=0.20,
            row_buff=0.14,
            label_size=38,
        )
        sep = _h_divider(width=10.8, color=C.BORDER, opacity=0.45)

        saudi_num = bignum(ar_numeric_expr("+53.2"), size=50, color=GREEN, bg=C.BG)
        saudi_unit = ar("نقطة", size=38, color=CREAM)
        saudi_top = rtl_row(saudi_num, saudi_unit, buff=0.16, aligned_edge=DOWN)
        saudi_lbl = ar("فارق السعودية", size=38, color=C.TEXT_SOFT)
        saudi_gap = rtl_stack(saudi_top, saudi_lbl, buff=0.08, aligned_edge=RIGHT)

        jordan_num = bignum(ar_numeric_expr("+45.0"), size=50, color=SKY, bg=C.BG)
        jordan_unit = ar("نقطة", size=38, color=CREAM)
        jordan_top = rtl_row(jordan_num, jordan_unit, buff=0.16, aligned_edge=DOWN)
        jordan_lbl = ar("فارق الأردن", size=38, color=C.TEXT_SOFT)
        jordan_gap = rtl_stack(jordan_top, jordan_lbl, buff=0.08, aligned_edge=RIGHT)

        v_div = _v_divider(height=1.2, color=C.BORDER, opacity=0.48)
        gaps = rtl_row(saudi_gap, v_div, jordan_gap, buff=0.65)

        body = rtl_stack(chart, sep, gaps, buff=0.20, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.14)
        cine(
            self,
            p,
            hdr,
            [(r, "rise") for r in chart.rows] + [(sep, "fade"), (saudi_gap, "pop"), (v_div, "fade"), (jordan_gap, "pop")],
            **_hdr_kw(g, hdr),
        )


class S109JordanOneEntity(ShotScene):
    """Clean boxless before/after split ('سابقا' on RIGHT -> arrow -> 'الآن' on LEFT)."""

    def construct(self):
        p = CH11_PLATES.plate(
            "amman.jpg",
            darken=0.52,
            tint=0.46,
            zoom=1.5,
            focus=(0.5, 0.42),
            blur=3,
            scrims=(("top", 0.95, 0.48), ("bottom", 0.96, 0.58)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("الأردن: تحويل لا إضافة", accent=GOLD, title_size=50)

        r_rule = _accent_rule(width=1.6, color=SKY)
        r_ttl = fit_arabic_text("سابقا", max_width=4.5, size=50, color=SKY, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        r_body = ar_paragraph("تحوّلت وزارة الاتصالات بدل استحداث منافس", max_width=4.5, size=38, color=CREAM)
        right_col = rtl_stack(r_rule, r_ttl, r_body, buff=0.24, aligned_edge=RIGHT)

        arrow = icon_badge("arrow-left", GOLD, size=0.78, shape="circle", stroke_width=2.6)

        l_rule = _accent_rule(width=1.6, color=GOLD)
        l_ttl = fit_arabic_text("الآن", max_width=4.5, size=50, color=GOLD, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        l_body = ar_paragraph("الاقتصاد الرقمي جهة واحدة منذ 2019 بصلاحيات محسومة", max_width=4.5, size=38, color=CREAM)
        left_col = rtl_stack(l_rule, l_ttl, l_body, buff=0.24, aligned_edge=RIGHT)

        row = rtl_row(right_col, arrow, left_col, buff=0.48)
        g.place_in_body(row, header_mob=hdr, gap=0.26)
        cine(
            self,
            p,
            hdr,
            [(right_col, "rise"), (arrow, "pop"), (left_col, "pop")],
            **_hdr_kw(g, hdr),
        )


class S110Benchmark(ShotScene):
    """Enlarged 46.4 baseline gauge on RIGHT, crisp vertical divider, 3 clean boxless editorial lines on LEFT."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s110_gtmi_benchmark_tigris.jpg",
            darken=0.56,
            tint=0.44,
            blur=3,
            scrims=(("top", 0.90, 0.44), ("bottom", 0.92, 0.54)),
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
            radius=1.62,
            size="hero",
            color=GOLD,
            value_size=68,
            label_size=38,
        )
        divider = _v_divider(height=3.6, color=GOLD, opacity=0.48)
        t1 = _editorial_line("حساب شفاف", GOLD, max_width=5.6, size=42)
        t2 = _editorial_line("قانون واضح", TEAL, max_width=5.6, size=42)
        t3 = _editorial_line("معاملة بالموبايل", VIOLET, max_width=5.6, size=42)
        tests_col = rtl_stack(t1, t2, t3, buff=0.48, aligned_edge=RIGHT)
        body = rtl_row(g_mob, divider, tests_col, buff=0.48)
        g.place_in_body(body, header_mob=hdr, gap=0.18)
        cine(
            self,
            p,
            hdr,
            [(g_mob, "pop"), (divider, "fade"), (t1, "rise"), (t2, "rise"), (t3, "rise")],
            **_hdr_kw(g, hdr),
        )
