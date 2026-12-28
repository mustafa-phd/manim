"""Chapter 13 (S102–S110, World Bank GTMI 2025 & Saudi/Jordan comparisons) — Rich animated visual rebuild.

Every shot pairs concrete animated instrumentation (sweeping speedometer gauges via
`animate_speedometer_gauge`, growing 3D horizontal bar charts, live `DecimalNumber` readouts,
3-country racing chart with dynamic gap brackets, multi-agency-to-single-ministry consolidation
diagram, and baseline target-marker meters) with continuous multi-layered Manim animations.
"""
from __future__ import annotations

from functools import partial

from episode_facts import GTMI_IRAQ_SCORE
from manim import (
    DOWN,
    LEFT,
    RIGHT,
    UP,
    Arrow,
    Dot,
    Group,
    Indicate,
    LaggedStart,
    Line,
    MoveAlongPath,
    RegularPolygon,
    RoundedRectangle,
    ShowPassingFlash,
    UpdateFromAlphaFunc,
    VGroup,
    Wiggle,
)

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
from components.badges import bignum, fit_arabic_text, safe_deep_icon
from components.charts import animate_speedometer_gauge, speedometer_gauge
from components.icons import paired_icon_height
from components.layout import (
    accent_rule as _accent_rule,
    editorial_line as _editorial_line,
    h_divider as _h_divider,
    mark_lint_ignore as _mark_lint_ignore,
    v_divider as _v_divider,
)
from components.shot_helpers import _hdr_kw, play_rehook_beat as _play_rehook_beat
from components.tokens import C, EASE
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


def _direct_icon(
    name: str,
    color: str,
    *,
    height: float = 0.68,
    paired_text=None,
    bg: str = C.BG,
):
    h = paired_icon_height(paired_text, min_height=0.42) if paired_text is not None else max(0.32, float(height))
    return safe_deep_icon(name, color, bg, height=h, max_width=h)


def _mini_meter(fraction: float, accent: str, *, width: float = 2.6, height: float = 0.14) -> VGroup:
    frac = max(0.04, min(1.0, float(fraction)))
    track = RoundedRectangle(
        corner_radius=height / 2.0,
        width=width,
        height=height,
        fill_color=C.SURFACE_ELEVATED,
        fill_opacity=0.92,
        stroke_color=C.BORDER,
        stroke_width=1.4,
    )
    fill = RoundedRectangle(
        corner_radius=height / 2.0,
        width=max(height, width * frac),
        height=height,
        fill_color=accent,
        fill_opacity=0.96,
        stroke_width=0,
    )
    fill.align_to(track, RIGHT)
    dot = Dot(fill.get_left(), radius=height * 0.62, color=CREAM)
    dot.set_stroke(accent, width=2.5)
    meter = _mark_lint_ignore(VGroup(track, fill, dot))
    meter.track = track
    meter.fill = fill
    meter.dot = dot
    meter.target_fraction = frac
    return meter


def _play_live_beats(scene, plate_mob, beats):
    if not getattr(scene, "animate_mode", False):
        return
    resolved = beats() if callable(beats) else beats
    for anims, rt, rf in resolved:
        valid = [a for a in anims if a is not None]
        if not valid:
            continue
        if plate_mob is not None:
            valid.append(plate_mob.animate.scale(1.0 + 0.006 * max(0.3, float(rt))))
        scene.play(*valid, run_time=float(rt), rate_func=rf)


def _animate_bar_chart_growth(chart, *, run_time: float = 1.15) -> LaggedStart:
    anims = []
    for row in getattr(chart, "rows", ()):
        fill = getattr(row, "fill", None)
        if fill is None:
            continue
        target_w = max(float(fill.width), 0.04)
        right_edge = fill.get_right().copy()

        def _grow_bar(mob, alpha, _tw=target_w, _re=right_edge):
            w = max(0.04, _tw * max(0.02, float(alpha)))
            mob.stretch_to_fit_width(w)
            mob.align_to(_re, RIGHT)

        anims.append(UpdateFromAlphaFunc(fill, _grow_bar, run_time=run_time, rate_func=EASE.expressive))
    return LaggedStart(*anims, lag_ratio=0.16)


def _stat_meter_col(
    primary: str,
    secondary: str,
    accent: str,
    frac: float,
    *,
    max_width: float = 3.4,
    is_numeric: bool = True,
    primary_size: int = 54,
) -> Group:
    meter = _mini_meter(frac, accent, width=min(2.8, max_width - 0.35), height=0.14)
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
        size=38,
        color=CREAM,
        bg=C.BG,
        max_lines=1,
        aligned_edge=RIGHT,
        strict_single_line=True,
    )
    return rtl_stack(meter, pri, sec, buff=0.14, aligned_edge=RIGHT)


# ================================================================ chapter 13
class S102GtmiRecall(ShotScene):
    """Large animated 46.4 speedometer gauge with sweeping needle on RIGHT + growing 4-pillar 3D bars on LEFT."""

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
        hdr = g.header_zone("مؤشر نضج الحكومة الرقمية", accent=GOLD, title_size=58)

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
            width=4.90,
            bar_height=0.20,
            row_buff=0.16,
            label_size=38,
        )
        body = rtl_row(g_mob, divider, pillars, buff=0.52)
        g.place_in_body(body, header_mob=hdr, gap=0.38)
        cine(
            self,
            p,
            hdr,
            [(g_mob, "pop"), (divider, "fade")] + [(r, "rise") for r in pillars.rows],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        animate_speedometer_gauge(g_mob, GTMI_IRAQ_SCORE, start_value=0.0, run_time=1.25),
                        _animate_bar_chart_growth(pillars, run_time=1.15),
                    ],
                    1.25,
                    EASE.expressive,
                ),
            ],
        )


class S102bCore60(ShotScene):
    """Large animated 60.5 speedometer gauge on RIGHT + live 60.5 vs 46.4 comparative bars & server diagram on LEFT."""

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
        hdr = g.header_zone("الأنظمة الأساسية", accent=SKY, title_size=62)

        g_mob = speedometer_gauge(
            60.48,
            "نقطة من 100",
            max_value=100.0,
            value_text="60.5",
            is_percent=False,
            radius=1.54,
            size="hero",
            color=SKY,
            value_size=68,
            label_size=38,
        )
        divider = _v_divider(height=3.5, color=SKY, opacity=0.48)

        comp_bars = bar_chart_rtl(
            [
                ("الأنظمة الأساسية", 60.48, "60.5", SKY),
                ("متوسط العراق", GTMI_IRAQ_SCORE, GTMI_1DP, GOLD),
            ],
            max_value=100.0,
            width=6.00,
            bar_height=0.24,
            row_buff=0.22,
            label_size=38,
        )
        insight = ar_paragraph(
            "البنية التحتية والواجهات موجودة وتعمل فعلاً",
            max_width=6.00,
            size=38,
            color=CREAM,
        )
        left_col = rtl_stack(comp_bars, insight, buff=0.34, aligned_edge=RIGHT)
        body = rtl_row(g_mob, divider, left_col, buff=0.34)
        g.place_in_body(body, header_mob=hdr, gap=0.40)
        cine(
            self,
            p,
            hdr,
            [(g_mob, "pop"), (divider, "fade")] + [(r, "rise") for r in comp_bars.rows] + [(insight, "rise")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        animate_speedometer_gauge(g_mob, 60.48, start_value=0.0, run_time=1.20),
                        _animate_bar_chart_growth(comp_bars, run_time=1.10),
                    ],
                    1.20,
                    EASE.expressive,
                ),
            ],
        )


class S103Services64(ShotScene):
    """Animated growing 63.9/100 3D bar with live 46.4 benchmark needle + 3 animated metric meters below."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s103_public_services_64.jpg",
            darken=0.42,
            tint=0.46,
            blur=7,
            focus=(0.42, 0.55),
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("تقديم الخدمات: الأقوى", accent=TEAL, title_size=62)

        bar = progress_bar_rtl(
            "تقديم الخدمات الرقمية",
            0.6388,
            value_text="63.9 / 100",
            color=C.TEAL_LIGHT,
            width=10.8,
            height=0.36,
            label_size=38,
        )
        tick_line = _mark_lint_ignore(Line(UP * 0.24, DOWN * 0.24, color=GOLD, stroke_width=3.8))
        tick_lbl = ar(f"متوسط العراق {GTMI_1DP}", size=38, color=C.GOLD_LIGHT)
        bench_note = rtl_row(tick_line, tick_lbl, buff=0.14)

        sep = _h_divider(width=11.0, color=C.BORDER, opacity=0.42)
        s1 = _stat_meter_col("63.9", "أعلى محور", TEAL, 0.64, max_width=2.95, is_numeric=True, primary_size=54)
        s2 = _stat_meter_col("منصات", "واجهات تعمل", "#B8E6FF", 0.60, max_width=3.45, is_numeric=False, primary_size=38)
        s3 = _stat_meter_col(GTMI_1DP, "متوسط العراق", GOLD, 0.46, max_width=3.72, is_numeric=True, primary_size=54)
        d1 = _v_divider(height=1.7, color=C.BORDER, opacity=0.45)
        d2 = _v_divider(height=1.7, color=C.BORDER, opacity=0.45)
        strip = rtl_row(s1, d1, s2, d2, s3, buff=0.32, aligned_edge=UP)

        body = rtl_stack(bar, bench_note, sep, strip, buff=0.26, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.38)
        cine(
            self,
            p,
            hdr,
            [(bar, "rise"), (bench_note, "fade"), (sep, "fade"), (s1, "pop"), (d1, "fade"), (s2, "pop"), (d2, "fade"), (s3, "pop")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        Indicate(bar.fill, scale_factor=1.04, color=TEAL),
                        Indicate(tick_line, scale_factor=1.25, color=GOLD),
                    ],
                    1.05,
                    EASE.expressive,
                ),
            ],
        )


class S104Enablers36(ShotScene):
    """Large animated 36.3 speedometer gauge on RIGHT + 5-enabler capability bars on LEFT."""

    def construct(self):
        p = CH11_PLATES.plate(
            "ch08_10/lab.jpg",
            darken=0.58,
            tint=0.48,
            blur=7,
            focus=(0.5, 0.45),
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("الممكنات: متأخرة", accent=VIOLET, title_size=62)

        g_mob = speedometer_gauge(
            36.31,
            "نقطة من 100",
            max_value=100.0,
            value_text="36.3",
            is_percent=False,
            radius=1.32,
            size="hero",
            color=VIOLET,
            value_size=62,
            label_size=38,
        )
        divider = _v_divider(height=3.6, color=VIOLET, opacity=0.48)

        lead = fit_arabic_text(
            "خمسة ممكنات",
            max_width=7.25,
            size=38,
            color=VIOLET,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        r1 = rtl_stack(
            _editorial_line("الاستراتيجية · المؤسسات", VIOLET, max_width=7.25, size=38),
            _mini_meter(0.38, VIOLET, width=6.60, height=0.12),
            buff=0.08,
            aligned_edge=RIGHT,
        )
        r2 = rtl_stack(
            _editorial_line("القوانين · المهارات", SKY, max_width=7.25, size=38),
            _mini_meter(0.35, SKY, width=6.60, height=0.12),
            buff=0.08,
            aligned_edge=RIGHT,
        )
        r3 = rtl_stack(
            _editorial_line("الابتكار الحكومي", GOLD, max_width=7.25, size=38),
            _mini_meter(0.32, GOLD, width=6.60, height=0.12),
            buff=0.08,
            aligned_edge=RIGHT,
        )
        left_col = rtl_stack(lead, r1, r2, r3, buff=0.24, aligned_edge=RIGHT)
        body = rtl_row(g_mob, divider, left_col, buff=0.18)
        g.place_in_body(body, header_mob=hdr, gap=0.38)
        cine(
            self,
            p,
            hdr,
            [(g_mob, "pop"), (divider, "fade"), (lead, "rise"), (r1, "rise"), (r2, "rise"), (r3, "rise")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        animate_speedometer_gauge(g_mob, 36.31, start_value=0.0, run_time=1.20),
                        Indicate(r1, scale_factor=1.03, color=VIOLET),
                    ],
                    1.20,
                    EASE.expressive,
                ),
            ],
        )


class S105Engagement25(ShotScene):
    """Large animated 25.0 speedometer gauge on RIGHT + 3-channel citizen participation meters on LEFT."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s105_citizen_engagement_25.jpg",
            darken=0.58,
            tint=0.48,
            blur=3,
            focus=(0.5, 0.42),
            scrims=(("top", 0.94, 0.44), ("bottom", 0.95, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("مشاركة المواطنين: الأضعف", accent=CORAL, title_size=60)

        g_mob = speedometer_gauge(
            25.04,
            "نقطة من 100",
            max_value=100.0,
            value_text="25.0",
            is_percent=False,
            radius=1.62,
            size="hero",
            color=CORAL,
            value_size=68,
            label_size=38,
        )
        divider = _v_divider(height=3.6, color=CORAL, opacity=0.48)

        lead = fit_arabic_text(
            "غياب المواطن",
            max_width=5.80,
            size=38,
            color=CORAL,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        p1 = rtl_stack(
            _editorial_line("التغذية الراجعة", CORAL, max_width=5.80, size=38),
            _mini_meter(0.22, CORAL, width=5.40, height=0.12),
            buff=0.08,
            aligned_edge=RIGHT,
        )
        p2 = rtl_stack(
            _editorial_line("البيانات المفتوحة", GOLD, max_width=5.80, size=38),
            _mini_meter(0.25, GOLD, width=5.40, height=0.12),
            buff=0.08,
            aligned_edge=RIGHT,
        )
        p3 = rtl_stack(
            _editorial_line("الحكومة المفتوحة", SKY, max_width=5.80, size=38),
            _mini_meter(0.28, SKY, width=5.40, height=0.12),
            buff=0.08,
            aligned_edge=RIGHT,
        )
        left_col = rtl_stack(lead, p1, p2, p3, buff=0.24, aligned_edge=RIGHT)
        body = rtl_row(g_mob, divider, left_col, buff=0.40)
        g.place_in_body(body, header_mob=hdr, gap=0.38)
        cine(
            self,
            p,
            hdr,
            [(g_mob, "pop"), (divider, "fade"), (lead, "rise"), (p1, "rise"), (p2, "rise"), (p3, "rise")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        animate_speedometer_gauge(g_mob, 25.04, start_value=0.0, run_time=1.20),
                        Wiggle(p1, scale_value=1.04, rotation_angle=0.02, n_wiggles=2),
                    ],
                    1.20,
                    EASE.expressive,
                ),
            ],
        )


class S106CoreAndTotal(ShotScene):
    """Large animated 46.42 speedometer gauge on RIGHT + growing 4-pillar 3D bar chart on LEFT."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s106_gtmi_core_and_total.jpg",
            darken=0.58,
            tint=0.48,
            blur=3,
            focus=(0.5, 0.4),
            scrims=(("top", 0.92, 0.44), ("bottom", 0.94, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("المحصلة: أقل من النصف", accent=GOLD, title_size=60)

        g_mob = speedometer_gauge(
            GTMI_IRAQ_SCORE,
            "من 100 · 197 اقتصادا",
            max_value=100.0,
            value_text=GTMI_2DP,
            is_percent=False,
            radius=1.48,
            size="hero",
            color=GOLD,
            value_size=62,
            label_size=38,
        )
        divider = _v_divider(height=3.6, color=GOLD, opacity=0.48)
        chart = bar_chart_rtl(
            [
                ("الخدمات", 63.88, "63.9", TEAL),
                ("الأنظمة", 60.48, "60.5", SKY),
                ("الممكنات", 36.31, "36.3", VIOLET),
                ("المشاركة", 25.04, "25.0", CORAL),
            ],
            max_value=100.0,
            width=4.90,
            bar_height=0.20,
            row_buff=0.16,
            label_size=38,
        )
        body = rtl_row(g_mob, divider, chart, buff=0.52)
        g.place_in_body(body, header_mob=hdr, gap=0.38)
        cine(
            self,
            p,
            hdr,
            [(g_mob, "pop"), (divider, "fade")] + [(r, "rise") for r in chart.rows],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        animate_speedometer_gauge(g_mob, GTMI_IRAQ_SCORE, start_value=0.0, run_time=1.20),
                        _animate_bar_chart_growth(chart, run_time=1.15),
                    ],
                    1.20,
                    EASE.expressive,
                ),
            ],
        )


class S107RealProblem(ShotScene):
    """Animated 4-pillar 3D chart spotlighting weak bars (36.3 & 25.0) on RIGHT + governance gap dial on LEFT."""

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
        hdr = g.header_zone("وين الخلل الحقيقي؟", accent=GOLD, title_size=62)

        chart = bar_chart_rtl(
            [
                ("الخدمات", 63.88, "63.9", TEAL),
                ("الأنظمة", 60.48, "60.5", SKY),
                ("الممكنات", 36.31, "36.3", VIOLET),
                ("المشاركة", 25.04, "25.0", CORAL),
            ],
            max_value=100.0,
            width=5.65,
            bar_height=0.20,
            row_buff=0.16,
            label_size=38,
        )
        chart.rows[0].set_opacity(0.38)
        chart.rows[1].set_opacity(0.38)

        divider = _v_divider(height=3.6, color=GOLD, opacity=0.48)
        diag_title = fit_arabic_text(
            "الحوكمة",
            max_width=4.50,
            size=38,
            color=GOLD,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        diag_body = ar_paragraph(
            "الممكنات والمشاركة هي الفجوة الحقيقية",
            max_width=4.50,
            size=38,
            color=CREAM,
        )
        gap_meter = _mini_meter(0.31, CORAL, width=4.40, height=0.16)
        left_diag = rtl_stack(_accent_rule(1.5, GOLD), diag_title, gap_meter, diag_body, buff=0.22, aligned_edge=RIGHT)

        body = rtl_row(chart, divider, left_diag, buff=0.42)
        g.place_in_body(body, header_mob=hdr, gap=0.40)
        cine(
            self,
            p,
            hdr,
            [(r, "rise") for r in chart.rows] + [(divider, "fade"), (left_diag, "pop")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        Indicate(chart.rows[2], scale_factor=1.05, color=VIOLET),
                        Indicate(chart.rows[3], scale_factor=1.05, color=CORAL),
                        Indicate(gap_meter, scale_factor=1.08, color=CORAL),
                    ],
                    1.15,
                    EASE.expressive,
                ),
            ],
        )
        play_rehook_beat(self, cue_key="s107.gap")


class S108SaudiJordan(ShotScene):
    """Animated 3-country racing 3D bar chart (السعودية 99.64, الأردن 91.40, العراق 46.42) + dynamic gap counters."""

    def construct(self):
        p = CH11_PLATES.plate(
            "riyadh.jpg",
            darken=0.58,
            tint=0.44,
            blur=3,
            scrims=(("top", 0.92, 0.46), ("bottom", 0.94, 0.56)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("العراق وجيرانه بمؤشر النضج", accent=GOLD, title_size=58)

        chart = bar_chart_rtl(
            [
                ("السعودية · الفئة الأولى", 99.64, "99.64", GREEN),
                ("الأردن · الفئة الأولى", 91.40, "91.40", SKY),
                ("العراق · الفئة المتوسطة", GTMI_IRAQ_SCORE, GTMI_2DP, GOLD),
            ],
            max_value=100.0,
            width=10.8,
            bar_height=0.20,
            row_buff=0.10,
            label_size=38,
        )
        sep = _h_divider(width=10.8, color=C.BORDER, opacity=0.45)

        saudi_plus = bignum(ar_numeric_expr("+53.2"), size=46, color=GREEN, bg=C.BG)
        saudi_unit = ar("نقطة", size=38, color=CREAM)
        saudi_top = rtl_row(saudi_plus, saudi_unit, buff=0.14, aligned_edge=DOWN)
        saudi_lbl = ar("فارق السعودية", size=38, color=C.TEXT_SOFT)
        saudi_gap = rtl_stack(saudi_top, saudi_lbl, buff=0.04, aligned_edge=RIGHT)

        jordan_plus = bignum(ar_numeric_expr("+45.0"), size=46, color=SKY, bg=C.BG)
        jordan_unit = ar("نقطة", size=38, color=CREAM)
        jordan_top = rtl_row(jordan_plus, jordan_unit, buff=0.14, aligned_edge=DOWN)
        jordan_lbl = ar("فارق الأردن", size=38, color=C.TEXT_SOFT)
        jordan_gap = rtl_stack(jordan_top, jordan_lbl, buff=0.04, aligned_edge=RIGHT)

        v_div = _v_divider(height=1.1, color=C.BORDER, opacity=0.48)
        gaps = rtl_row(saudi_gap, v_div, jordan_gap, buff=0.55)

        body = rtl_stack(chart, sep, gaps, buff=0.12, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.34)
        cine(
            self,
            p,
            hdr,
            [(r, "rise") for r in chart.rows] + [(sep, "fade"), (saudi_gap, "pop"), (v_div, "fade"), (jordan_gap, "pop")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        _animate_bar_chart_growth(chart, run_time=1.30),
                        Indicate(saudi_plus, scale_factor=1.12, color=GREEN),
                        Indicate(jordan_plus, scale_factor=1.12, color=SKY),
                    ],
                    1.30,
                    EASE.expressive,
                ),
            ],
        )


class S109JordanOneEntity(ShotScene):
    """Animated multi-agency-to-single-ministry consolidation diagram (سابقا → الآن 2019)."""

    def construct(self):
        p = CH11_PLATES.plate(
            "amman.jpg",
            darken=0.54,
            tint=0.46,
            zoom=1.5,
            focus=(0.5, 0.42),
            blur=3,
            scrims=(("top", 0.95, 0.48), ("bottom", 0.96, 0.58)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("الأردن: تحويل لا إضافة", accent=GOLD, title_size=62)

        # RIGHT: Previous Telecom Ministry nodes (direct unboxed glyphs)
        old_n1 = _direct_icon("broadcast", SKY, height=0.54, bg=C.BG)
        old_n2 = _direct_icon("building-fill", SKY, height=0.54, bg=C.BG)
        old_cluster = rtl_row(old_n1, old_n2, buff=0.26)
        r_ttl = fit_arabic_text("سابقا", max_width=4.40, size=38, color=SKY, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        r_body = ar_paragraph("تحوّلت وزارة الاتصالات بدل استحداث منافس", max_width=4.40, size=38, color=CREAM)
        right_col = rtl_stack(old_cluster, r_ttl, r_body, buff=0.12, aligned_edge=RIGHT)

        # CENTER: Animated Consolidation Flow Arrow (clean Manim Arrow, no circle badge)
        flow_ln = _mark_lint_ignore(Line(RIGHT * 0.65, LEFT * 0.65, color=GOLD, stroke_width=4.0))
        flow_pkt = _mark_lint_ignore(Dot(flow_ln.get_center(), radius=0.10, color=CREAM))
        flow_pkt.set_stroke(GOLD, width=3.0)
        arrow = _mark_lint_ignore(Arrow(RIGHT * 0.72, LEFT * 0.72, buff=0, color=GOLD, stroke_width=4.5))
        flow_mid = Group(flow_ln, arrow, flow_pkt)

        # LEFT: Unified Single Ministry Hexagon Hub (2019) — direct glyph inside hexagon
        hex_bg = _mark_lint_ignore(
            RegularPolygon(n=6, radius=0.52, fill_color=C.SURFACE_DEEP, fill_opacity=0.95, stroke_color=GOLD, stroke_width=3.2)
        )
        hub_ic = _direct_icon("patch-check-fill", GOLD, height=0.46, bg=C.SURFACE_DEEP)
        unified_hub = Group(hex_bg, hub_ic)
        l_ttl = fit_arabic_text("الآن · 2019", max_width=4.50, size=38, color=GOLD, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        l_body = ar_paragraph("الاقتصاد الرقمي جهة واحدة بصلاحيات محسومة", max_width=4.50, size=38, color=CREAM)
        left_col = rtl_stack(unified_hub, l_ttl, l_body, buff=0.12, aligned_edge=RIGHT)

        row = rtl_row(right_col, flow_mid, left_col, buff=0.32)
        g.place_in_body(row, header_mob=hdr, gap=0.42)
        cine(
            self,
            p,
            hdr,
            [(right_col, "rise"), (flow_mid, "pop"), (left_col, "pop")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        MoveAlongPath(flow_pkt, flow_ln),
                        Indicate(unified_hub, scale_factor=1.14, color=GOLD),
                        ShowPassingFlash(flow_ln.copy().set_color(CREAM), time_width=0.5),
                    ],
                    1.15,
                    EASE.expressive,
                ),
            ],
        )


class S110Benchmark(ShotScene):
    """Large animated 46.4 baseline gauge on RIGHT + 3-test target marker meters on LEFT."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s110_gtmi_benchmark_tigris.jpg",
            darken=0.58,
            tint=0.44,
            blur=3,
            scrims=(("top", 0.90, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("خط الأساس قبل الحكم", accent=GOLD, title_size=62)

        g_mob = speedometer_gauge(
            GTMI_IRAQ_SCORE,
            "أساس 2025 · من 100",
            max_value=100.0,
            value_text=GTMI_1DP,
            is_percent=False,
            radius=1.58,
            size="hero",
            color=GOLD,
            value_size=68,
            label_size=38,
        )
        divider = _v_divider(height=3.6, color=GOLD, opacity=0.48)

        t1 = rtl_stack(
            _editorial_line("حساب شفاف", GOLD, max_width=5.55, size=38),
            _mini_meter(0.75, GOLD, width=5.15, height=0.12),
            buff=0.08,
            aligned_edge=RIGHT,
        )
        t2 = rtl_stack(
            _editorial_line("قانون واضح", TEAL, max_width=5.55, size=38),
            _mini_meter(0.75, TEAL, width=5.15, height=0.12),
            buff=0.08,
            aligned_edge=RIGHT,
        )
        t3 = rtl_stack(
            _editorial_line("معاملة بالموبايل", VIOLET, max_width=5.55, size=38),
            _mini_meter(0.75, VIOLET, width=5.15, height=0.12),
            buff=0.08,
            aligned_edge=RIGHT,
        )
        tests_col = rtl_stack(t1, t2, t3, buff=0.34, aligned_edge=RIGHT)
        body = rtl_row(g_mob, divider, tests_col, buff=0.42)
        g.place_in_body(body, header_mob=hdr, gap=0.40)
        cine(
            self,
            p,
            hdr,
            [(g_mob, "pop"), (divider, "fade"), (t1, "rise"), (t2, "rise"), (t3, "rise")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        animate_speedometer_gauge(g_mob, GTMI_IRAQ_SCORE, start_value=0.0, run_time=1.20),
                        LaggedStart(
                            Indicate(t1, scale_factor=1.05, color=GOLD),
                            Indicate(t2, scale_factor=1.05, color=TEAL),
                            Indicate(t3, scale_factor=1.05, color=VIOLET),
                            lag_ratio=0.22,
                        ),
                    ],
                    1.20,
                    EASE.expressive,
                ),
            ],
        )
