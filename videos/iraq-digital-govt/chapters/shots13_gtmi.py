"""Chapter 13 (S102–S110, World Bank GTMI 2025 & Saudi/Jordan comparisons) — Rich animated visual rebuild.

Every shot pairs concrete animated instrumentation (sweeping speedometer gauges via
`animate_speedometer_gauge`, growing 3D horizontal bar charts, live `DecimalNumber` readouts,
3-country racing chart with dynamic gap brackets, multi-agency-to-single-ministry consolidation
diagram, and baseline target-marker meters) with continuous multi-layered Manim animations.
"""
from __future__ import annotations

from functools import partial

from episode_facts import (
    GTMI_IRAQ_SCORE,
    GTMI_JORDAN_SCORE,
    GTMI_JORDAN_SCORE_AR,
    GTMI_SAUDI_SCORE,
    GTMI_SAUDI_SCORE_AR,
)
from manim import (
    DOWN,
    LEFT,
    ORIGIN,
    RIGHT,
    UP,
    Cylinder,
    Group,
    Indicate,
    LaggedStart,
    Line,
    Prism,
    VGroup,
    Wiggle,
)

from chapters._helpers import (
    CH11_PLATES,
    ar,
    ar_title,
    bar_chart_rtl,
    cine_linear_hud as cine,
    progress_bar_rtl,
    rtl_grid,
    rtl_row,
    rtl_stack,
)
from components import ShotScene
from components.badges import bignum, fit_arabic_text
from components.charts import animate_speedometer_gauge, speedometer_gauge
from components.layout import (
    accent_rule as _accent_rule,
    animate_bar_chart_growth as _animate_bar_chart_growth,
    editorial_line as _editorial_line,
    h_divider as _h_divider,
    mark_lint_ignore as _mark_lint_ignore,
    mini_meter as _mini_meter,
    orbital_telemetry_ring as _orbital_telemetry_ring,
    play_live_beats as _play_live_beats,
    v_divider as _v_divider,
)
from components.shot_helpers import (
    _hdr_kw,
    attach_fg_flow_packets,
    play_rehook_beat as _play_rehook_beat,
)
from components.three_d import _apply_tilt, frame_3d_safe, plinth_3d
from components.tokens import C, EASE, SIZE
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
        size=SIZE.body,
        weight="Regular",
        color=C.TEXT_SOFT,
        bg=C.BG,
        max_lines=1,
        aligned_edge=RIGHT,
        strict_single_line=True,
    )
    return rtl_stack(meter, pri, sec, buff=0.16, aligned_edge=RIGHT)


def _signed_delta_mob(sign: str, value: str, color: str, *, size: int = SIZE.h1) -> VGroup:
    """Explicit LTR signed numeric delta (`+` strictly on LEFT of digits, never BiDi-inverted)."""
    sign_mob = bignum(sign, size=size, color=color, bg=C.BG)
    val_mob = bignum(value, size=size, color=color, bg=C.BG)
    return VGroup(sign_mob, val_mob).arrange(RIGHT, buff=0.04)


def _build_unified_ministry_hub_3d(scene) -> Group:
    """3D architectural unified ministry hub: stepped podium, pillared central hall, dome crown, merged wings & conduits."""
    base_plinth = Prism(dimensions=[2.70, 0.16, 1.48], fill_color=C.SURFACE_DEEP, fill_opacity=0.96, stroke_width=0)
    mid_step = Prism(dimensions=[2.12, 0.14, 1.16], fill_color=C.SURFACE_ELEVATED, fill_opacity=0.96, stroke_width=0)
    core = Prism(dimensions=[1.36, 1.18, 0.88], fill_color=C.SURFACE_DEEP, fill_opacity=0.96, stroke_width=0)
    pil_l = Prism(dimensions=[0.12, 1.06, 0.92], fill_color=GOLD, fill_opacity=0.92, stroke_width=0)
    pil_c = Prism(dimensions=[0.12, 1.06, 0.92], fill_color=GOLD, fill_opacity=0.92, stroke_width=0)
    pil_r = Prism(dimensions=[0.12, 1.06, 0.92], fill_color=GOLD, fill_opacity=0.92, stroke_width=0)
    cornice = Prism(dimensions=[1.54, 0.12, 0.98], fill_color=GOLD, fill_opacity=0.96, stroke_width=0)
    crown = Cylinder(radius=0.46, height=0.26, fill_color=C.GOLD_LIGHT, fill_opacity=0.96, stroke_width=0)

    mid_step.next_to(base_plinth, UP, buff=0.0)
    core.next_to(mid_step, UP, buff=0.0)
    pil_c.match_x(core).match_y(core)
    pil_l.next_to(pil_c, LEFT, buff=0.30).match_y(core)
    pil_r.next_to(pil_c, RIGHT, buff=0.30).match_y(core)
    cornice.next_to(core, UP, buff=0.0)
    crown.next_to(cornice, UP, buff=0.02)

    tower = Group(base_plinth, mid_step, core, pil_l, pil_c, pil_r, cornice, crown)
    for m in tower:
        m.set_shade_in_3d(False)
    _apply_tilt(tower, (16, 0))
    frame_3d_safe(tower)
    _mark_lint_ignore(tower)

    orbit = _mark_lint_ignore(
        _orbital_telemetry_ring(radius=1.56, color=GOLD, accent=TEAL)
    )
    orbit.match_x(tower).match_y(core)

    wing_r = Prism(dimensions=[0.56, 0.72, 0.44], fill_color=SKY, fill_opacity=0.92, stroke_width=0)
    wing_l = Prism(dimensions=[0.56, 0.72, 0.44], fill_color=TEAL, fill_opacity=0.92, stroke_width=0)
    for m in (wing_r, wing_l):
        m.set_shade_in_3d(False)
        _apply_tilt(m, (16, 0))
        _mark_lint_ignore(m)
    wing_r.next_to(tower, RIGHT, buff=0.38).align_to(base_plinth, DOWN)
    wing_l.next_to(tower, LEFT, buff=0.38).align_to(base_plinth, DOWN)

    link_r = _mark_lint_ignore(Line(wing_r.get_left(), core.get_right(), color=SKY, stroke_width=3.2, stroke_opacity=0.84))
    link_l = _mark_lint_ignore(Line(wing_l.get_right(), core.get_left(), color=TEAL, stroke_width=3.2, stroke_opacity=0.84))
    pkts_r = attach_fg_flow_packets(scene, link_r, color=GOLD, count=2, radius=0.065, speed=0.55)
    pkts_l = attach_fg_flow_packets(scene, link_l, color=GOLD, count=2, radius=0.065, speed=0.55)

    hub = Group(orbit, link_r, link_l, wing_r, wing_l, tower, pkts_r, pkts_l)
    hub.tower = tower
    hub.crown = crown
    hub.orbit = orbit
    return hub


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
            label_weight="Regular",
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
            bar_height=0.10,
            depth=0.08,
            row_buff=0.18,
            label_size=38,
            label_weight="Regular",
        )
        body = rtl_row(g_mob, divider, pillars, buff=0.38)
        g.place_in_body(body, header_mob=hdr, gap=0.38)
        cine(
            self,
            p,
            hdr,
            [(g_mob, "pop"), (divider, "fade")] + [(r, "rise") for r in pillars.rows],
            fg_motion=[("float", g_mob, {"amp": 0.03, "freq": 1.4})],
            **_hdr_kw(g, hdr),
            hold=0.0,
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
    """Animated 60.5 speedometer gauge on 3D plinth (RIGHT) + single-line comparative bars & hierarchy (LEFT)."""

    def construct(self):
        p = CH11_PLATES.plate(
            "calculator.jpg",
            darken=0.58,
            tint=0.60,
            blur=4,
            focus=(0.42, 0.48),
            scrims=(("top", 0.92, 0.48), ("bottom", 0.92, 0.58)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("الأنظمة الأساسية", accent=SKY, title_size=62)

        g_mob = speedometer_gauge(
            60.48,
            "من 100",
            max_value=100.0,
            value_text="60.5",
            is_percent=False,
            radius=1.32,
            size="hero",
            color=SKY,
            value_size=64,
            label_size=38,
            label_weight="Regular",
        )
        g_plinth = plinth_3d(2.45, SKY, height=0.07, depth=0.22, fill_opacity=0.88)
        right_col = Group(g_mob, g_plinth).arrange(DOWN, buff=0.14)
        divider = _v_divider(height=3.8, color=SKY, opacity=0.48)

        # Wide bar_chart_rtl so BOTH 'الأنظمة الأساسية' and 'متوسط العراق' stay strictly on one single line
        comp_bars = bar_chart_rtl(
            [
                ("الأنظمة الأساسية", 60.48, "60.5", "#B8E6FF"),
                ("متوسط العراق", GTMI_IRAQ_SCORE, GTMI_1DP, C.GOLD_LIGHT),
            ],
            max_value=100.0,
            width=6.45,
            bar_height=0.10,
            depth=0.08,
            row_buff=0.24,
            label_size=38,
            label_weight="Regular",
        )
        lead = fit_arabic_text(
            "البنية التقنية تعمل فعلاً",
            max_width=6.45,
            size=SIZE.card_title,
            color="#B8E6FF",
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        pt2 = _editorial_line("أعلى من المتوسط العام", GOLD, max_width=6.45, size=SIZE.body, color=C.TEXT_SOFT)
        left_col = rtl_stack(comp_bars, lead, pt2, buff=0.26, aligned_edge=RIGHT)
        body = rtl_row(right_col, divider, left_col, buff=0.46, aligned_edge=ORIGIN)
        g.place_in_body(body, header_mob=hdr, gap=0.38)
        cine(
            self,
            p,
            hdr,
            [(right_col, "pop"), (divider, "fade")] + [(r, "rise") for r in comp_bars.rows] + [(lead, "rise"), (pt2, "rise")],
            fg_motion=[
                ("pulse", g_plinth, {"base_opacity": 0.65, "amp": 0.25, "freq": 2.0}),
            ],
            **_hdr_kw(g, hdr),
            hold=0.0,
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
            height=0.10,
            depth=0.08,
            label_size=38,
            label_weight="Regular",
        )
        tick_line = _mark_lint_ignore(Line(UP * 0.24, DOWN * 0.24, color=GOLD, stroke_width=2.4))
        tick_lbl = ar(f"متوسط العراق {GTMI_1DP}", size=SIZE.body, color=C.GOLD_LIGHT, weight="NORMAL")
        bench_note = rtl_row(tick_line, tick_lbl, buff=0.14)

        sep = _h_divider(width=11.0, color=C.BORDER, opacity=0.42)
        s1 = _stat_meter_col("63.9", "أعلى محور", TEAL, 0.64, max_width=2.95, is_numeric=True, primary_size=54)
        s2 = _stat_meter_col("منصات", "واجهات تعمل", "#B8E6FF", 0.60, max_width=3.45, is_numeric=False, primary_size=SIZE.card_title)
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
            fg_motion=[("pulse", bar, {"base_opacity": 0.88, "amp": 0.10, "freq": 1.9})],
            **_hdr_kw(g, hdr),
            hold=0.0,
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
    """Animated 36.3 speedometer gauge on 3D plinth (RIGHT) + 5-enabler capability bars with generous padding (LEFT)."""

    def construct(self):
        p = CH11_PLATES.plate(
            "ch08_10/lab.jpg",
            darken=0.80,
            tint=0.60,
            blur=7,
            focus=(0.5, 0.45),
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("الممكنات: متأخرة", accent=VIOLET, title_size=62)

        g_mob = speedometer_gauge(
            36.31,
            "من 100",
            max_value=100.0,
            value_text="36.3",
            is_percent=False,
            radius=1.34,
            size="hero",
            color=VIOLET,
            value_size=62,
            label_size=38,
            label_weight="Regular",
        )
        g_plinth = plinth_3d(2.45, VIOLET, height=0.07, depth=0.22, fill_opacity=0.88)
        right_col = Group(g_mob, g_plinth).arrange(DOWN, buff=0.14)
        divider = _v_divider(height=3.8, color=VIOLET, opacity=0.48)

        lead = fit_arabic_text(
            "خمسة ممكنات",
            max_width=5.80,
            size=SIZE.h1,
            color="#E2D9FF",
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        r1 = rtl_stack(
            _editorial_line("الاستراتيجية", VIOLET, max_width=5.80, size=SIZE.body, color=CREAM),
            _mini_meter(0.38, VIOLET, width=5.35, height=0.09),
            buff=0.10,
            aligned_edge=RIGHT,
        )
        r2 = rtl_stack(
            _editorial_line("القوانين والمهارات", SKY, max_width=5.80, size=SIZE.body, color=CREAM),
            _mini_meter(0.35, SKY, width=5.35, height=0.09),
            buff=0.10,
            aligned_edge=RIGHT,
        )
        r3 = rtl_stack(
            _editorial_line("الابتكار الحكومي", GOLD, max_width=5.80, size=SIZE.body, color=CREAM),
            _mini_meter(0.32, GOLD, width=5.35, height=0.09),
            buff=0.10,
            aligned_edge=RIGHT,
        )
        left_col = rtl_stack(lead, r1, r2, r3, buff=0.26, aligned_edge=RIGHT)
        body = rtl_row(right_col, divider, left_col, buff=0.60, aligned_edge=ORIGIN)
        g.place_in_body(body, header_mob=hdr, gap=0.38)
        cine(
            self,
            p,
            hdr,
            [(right_col, "pop"), (divider, "fade"), (lead, "rise"), (r1, "rise"), (r2, "rise"), (r3, "rise")],
            fg_motion=[
                ("pulse", g_plinth, {"base_opacity": 0.65, "amp": 0.25, "freq": 2.0}),
            ],
            **_hdr_kw(g, hdr),
            hold=0.0,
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
    """Animated 25.0 speedometer gauge on 3D plinth (RIGHT) + 3-channel citizen participation meters (LEFT)."""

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
            "من 100",
            max_value=100.0,
            value_text="25.0",
            is_percent=False,
            radius=1.38,
            size="hero",
            color=CORAL,
            value_size=64,
            label_size=38,
            label_weight="Regular",
        )
        g_plinth = plinth_3d(2.55, CORAL, height=0.07, depth=0.22, fill_opacity=0.88)
        right_col = Group(g_mob, g_plinth).arrange(DOWN, buff=0.14)
        divider = _v_divider(height=3.8, color=CORAL, opacity=0.48)

        lead = fit_arabic_text(
            "غياب المواطن",
            max_width=5.40,
            size=SIZE.h1,
            color="#FFC8D4",
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        p1 = rtl_stack(
            _editorial_line("التغذية الراجعة", CORAL, max_width=5.40, size=SIZE.body, color=C.TEXT_SOFT),
            _mini_meter(0.22, CORAL, width=5.00, height=0.09),
            buff=0.10,
            aligned_edge=RIGHT,
        )
        p2 = rtl_stack(
            _editorial_line("البيانات المفتوحة", GOLD, max_width=5.40, size=SIZE.body, color=C.TEXT_SOFT),
            _mini_meter(0.25, GOLD, width=5.00, height=0.09),
            buff=0.10,
            aligned_edge=RIGHT,
        )
        p3 = rtl_stack(
            _editorial_line("الحكومة المفتوحة", SKY, max_width=5.40, size=SIZE.body, color=C.TEXT_SOFT),
            _mini_meter(0.28, SKY, width=5.00, height=0.09),
            buff=0.10,
            aligned_edge=RIGHT,
        )
        left_col = rtl_stack(lead, p1, p2, p3, buff=0.26, aligned_edge=RIGHT)
        body = rtl_row(right_col, divider, left_col, buff=0.60, aligned_edge=ORIGIN)
        g.place_in_body(body, header_mob=hdr, gap=0.38)
        cine(
            self,
            p,
            hdr,
            [(right_col, "pop"), (divider, "fade"), (lead, "rise"), (p1, "rise"), (p2, "rise"), (p3, "rise")],
            fg_motion=[
                ("pulse", g_plinth, {"base_opacity": 0.65, "amp": 0.25, "freq": 2.0}),
            ],
            **_hdr_kw(g, hdr),
            hold=0.0,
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
            label_weight="Regular",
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
            bar_height=0.10,
            depth=0.08,
            row_buff=0.18,
            label_size=38,
            label_weight="Regular",
        )
        body = rtl_row(g_mob, divider, chart, buff=0.38)
        g.place_in_body(body, header_mob=hdr, gap=0.38)
        cine(
            self,
            p,
            hdr,
            [(g_mob, "pop"), (divider, "fade")] + [(r, "rise") for r in chart.rows],
            fg_motion=[("float", g_mob, {"amp": 0.03, "freq": 1.4})],
            **_hdr_kw(g, hdr),
            hold=0.0,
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
            darken=0.84,
            tint=0.66,
            blur=3,
            scrims=(("top", 0.94, 0.46), ("bottom", 0.94, 0.56)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("وين الخلل الحقيقي؟", accent=GOLD, title_size=62)

        chart = bar_chart_rtl(
            [
                ("الخدمات", 63.88, "63.9", "#99F6E4"),
                ("الأنظمة", 60.48, "60.5", "#BAE6FD"),
                ("الممكنات", 36.31, "36.3", "#E9D5FF"),
                ("المشاركة", 25.04, "25.0", "#FECDD3"),
            ],
            max_value=100.0,
            width=4.75,
            bar_height=0.10,
            depth=0.08,
            row_buff=0.18,
            label_size=38,
            label_weight="Regular",
        )
        chart.rows[0].set_opacity(0.38)
        chart.rows[1].set_opacity(0.38)

        divider = _v_divider(height=3.6, color=GOLD, opacity=0.48)
        diag_title = fit_arabic_text(
            "فجوة الحوكمة",
            max_width=5.40,
            size=SIZE.h1,
            color=C.GOLD_LIGHT,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        diag_rule = _accent_rule(1.8, GOLD)
        gap_meter = _mini_meter(0.31, CORAL, width=4.35, height=0.12)
        diag_body = ar_title(
            "الممكنات والمشاركة هما الفجوة",
            size=SIZE.body,
            weight="NORMAL",
            color=CREAM,
            max_width=5.40,
            alignment="RIGHT",
            strict_single_line=True,
        )
        left_diag = rtl_stack(diag_title, diag_rule, gap_meter, diag_body, buff=0.34, aligned_edge=RIGHT)

        body = rtl_row(chart, divider, left_diag, buff=0.36)
        g.place_in_body(body, header_mob=hdr, gap=0.40)
        cine(
            self,
            p,
            hdr,
            [(r, "rise") for r in chart.rows] + [(divider, "fade"), (left_diag, "pop")],
            fg_motion=[
                ("pulse", gap_meter, {"base_opacity": 0.65, "amp": 0.28, "freq": 2.2}),
            ],
            **_hdr_kw(g, hdr),
            hold=0.0,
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
            darken=0.86,
            tint=0.66,
            blur=3,
            scrims=(("top", 0.94, 0.48), ("bottom", 0.96, 0.58)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("العراق وجيرانه بمؤشر النضج", accent=GOLD, title_size=58)

        chart = bar_chart_rtl(
            [
                ("السعودية · الفئة الأولى", GTMI_SAUDI_SCORE, GTMI_SAUDI_SCORE_AR, "#86EFAC"),
                ("الأردن · الفئة الأولى", GTMI_JORDAN_SCORE, GTMI_JORDAN_SCORE_AR, "#BAE6FD"),
                ("العراق · الفئة المتوسطة", GTMI_IRAQ_SCORE, GTMI_2DP, "#FDE68A"),
            ],
            max_value=100.0,
            width=10.8,
            bar_height=0.10,
            depth=0.08,
            row_buff=0.14,
            label_size=38,
            label_weight="Regular",
        )
        sep = _h_divider(width=10.8, color=C.BORDER, opacity=0.45)

        saudi_plus = _signed_delta_mob("+", "53.2", "#86EFAC", size=SIZE.h1)
        saudi_unit = ar("نقطة", size=38, color=CREAM, weight="NORMAL")
        saudi_top = rtl_row(saudi_plus, saudi_unit, buff=0.22, aligned_edge=DOWN)
        saudi_lbl = ar("فارق السعودية", size=38, color=CREAM, weight="NORMAL")
        saudi_gap = rtl_stack(saudi_top, saudi_lbl, buff=0.10, aligned_edge=RIGHT)

        jordan_plus = _signed_delta_mob("+", "45.0", "#BAE6FD", size=SIZE.h1)
        jordan_unit = ar("نقطة", size=38, color=CREAM, weight="NORMAL")
        jordan_top = rtl_row(jordan_plus, jordan_unit, buff=0.22, aligned_edge=DOWN)
        jordan_lbl = ar("فارق الأردن", size=38, color=CREAM, weight="NORMAL")
        jordan_gap = rtl_stack(jordan_top, jordan_lbl, buff=0.10, aligned_edge=RIGHT)

        v_div = _v_divider(height=1.25, color=C.BORDER, opacity=0.48)
        gaps = rtl_row(saudi_gap, v_div, jordan_gap, buff=0.65)

        body = rtl_stack(chart, sep, gaps, buff=0.16, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.34)
        cine(
            self,
            p,
            hdr,
            [(r, "rise") for r in chart.rows] + [(sep, "fade"), (saudi_gap, "pop"), (v_div, "fade"), (jordan_gap, "pop")],
            fg_motion=[
                ("pulse", v_div, {"base_opacity": 0.45, "amp": 0.30, "freq": 2.0}),
            ],
            **_hdr_kw(g, hdr),
            hold=0.0,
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
    """3D unified ministry hub mockup on RIGHT + boxless transformation comparison on LEFT."""

    def construct(self):
        p = CH11_PLATES.plate(
            "amman.jpg",
            darken=0.78,
            tint=0.60,
            zoom=1.5,
            focus=(0.5, 0.42),
            blur=3,
            scrims=(("top", 0.95, 0.48), ("bottom", 0.96, 0.58)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("الأردن: تحويل لا إضافة", accent=GOLD, title_size=62)

        # RIGHT (Primary): 3D Unified Ministry Hub Mockup with converging telecom conduits
        hub_3d = _build_unified_ministry_hub_3d(self)
        hub_cap = fit_arabic_text(
            "وزارة واحدة · 2019",
            max_width=4.85,
            size=SIZE.card_title,
            color=C.GOLD_LIGHT,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        right_col = Group(hub_3d, hub_cap).arrange(DOWN, buff=0.22)

        divider = _v_divider(height=3.8, color=GOLD, opacity=0.48)

        # LEFT (Secondary): Clean hierarchical transformation comparison
        old_ttl = fit_arabic_text(
            "سابقاً",
            max_width=5.40,
            size=SIZE.card_title,
            color="#B8E6FF",
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        old_sub = _editorial_line("تحويل الاتصالات", SKY, max_width=5.75, size=SIZE.body, color=CREAM)

        new_ttl = fit_arabic_text(
            "اليوم",
            max_width=5.40,
            size=SIZE.card_title,
            color=C.GOLD_LIGHT,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        new_sub = _editorial_line("وزارة الاقتصاد الرقمي", GOLD, max_width=5.95, size=SIZE.body, color=CREAM)
        new_sub2 = _editorial_line("بلا وزارة منافسة", TEAL, max_width=5.95, size=SIZE.body, color=CREAM)

        mid_sep = _h_divider(width=5.00, color=C.BORDER, opacity=0.45)
        left_col = rtl_stack(
            old_ttl,
            old_sub,
            mid_sep,
            new_ttl,
            new_sub,
            new_sub2,
            buff=0.24,
            aligned_edge=RIGHT,
        )

        row = rtl_row(right_col, divider, left_col, buff=0.36, aligned_edge=ORIGIN)
        g.place_in_body(row, header_mob=hdr, gap=0.38)
        cine(
            self,
            p,
            hdr,
            [(right_col, "grow"), (divider, "fade"), (old_ttl, "rise"), (old_sub, "rise"), (mid_sep, "fade"), (new_ttl, "pop"), (new_sub, "rise"), (new_sub2, "rise")],
            fg_motion=[
                ("float", hub_3d.tower, {"amp": 0.035, "freq": 1.5}),
                ("orbit", hub_3d.orbit, {"rate": 0.42}),
                ("pulse", hub_3d.orbit[0], {"base_opacity": 0.50, "amp": 0.30, "freq": 2.1}),
            ],
            **_hdr_kw(g, hdr),
            hold=0.0,
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        Indicate(hub_3d.crown, scale_factor=1.18, color=GOLD),
                        Indicate(new_sub.bar, scale_factor=1.16, color=GOLD),
                    ],
                    1.15,
                    EASE.expressive,
                ),
            ],
        )


class S110Benchmark(ShotScene):
    """Animated 46.4 baseline gauge on 3D plinth (RIGHT) + 3-test target marker meters with generous padding (LEFT)."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s110_gtmi_benchmark_tigris.jpg",
            darken=0.46,
            tint=0.44,
            blur=3,
            scrims=(("top", 0.90, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("خط الأساس قبل الحكم", accent=GOLD, title_size=62)

        g_mob = speedometer_gauge(
            GTMI_IRAQ_SCORE,
            "أساس 2025",
            max_value=100.0,
            value_text=GTMI_1DP,
            is_percent=False,
            radius=1.38,
            size="hero",
            color=GOLD,
            value_size=64,
            label_size=38,
            label_weight="Regular",
        )
        g_plinth = plinth_3d(2.55, GOLD, height=0.07, depth=0.22, fill_opacity=0.88)
        right_col = Group(g_mob, g_plinth).arrange(DOWN, buff=0.14)
        divider = _v_divider(height=3.8, color=GOLD, opacity=0.48)

        tests_hdr = fit_arabic_text(
            "ثلاثة معايير للحكم",
            max_width=5.15,
            size=SIZE.card_title,
            color=C.GOLD_LIGHT,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        t1 = rtl_stack(
            _editorial_line("حساب شفاف", GOLD, max_width=5.15, size=SIZE.body, color=C.TEXT_SOFT),
            _mini_meter(0.75, GOLD, width=4.75, height=0.09),
            buff=0.10,
            aligned_edge=RIGHT,
        )
        t2 = rtl_stack(
            _editorial_line("قانون واضح", TEAL, max_width=5.15, size=SIZE.body, color=C.TEXT_SOFT),
            _mini_meter(0.75, TEAL, width=4.75, height=0.09),
            buff=0.10,
            aligned_edge=RIGHT,
        )
        t3 = rtl_stack(
            _editorial_line("معاملة بالموبايل", VIOLET, max_width=5.15, size=SIZE.body, color=C.TEXT_SOFT),
            _mini_meter(0.75, VIOLET, width=4.75, height=0.09),
            buff=0.10,
            aligned_edge=RIGHT,
        )
        tests_col = rtl_stack(tests_hdr, t1, t2, t3, buff=0.26, aligned_edge=RIGHT)
        body = rtl_row(right_col, divider, tests_col, buff=0.60, aligned_edge=ORIGIN)
        g.place_in_body(body, header_mob=hdr, gap=0.40)
        cine(
            self,
            p,
            hdr,
            [(right_col, "pop"), (divider, "fade"), (tests_hdr, "rise"), (t1, "rise"), (t2, "rise"), (t3, "rise")],
            fg_motion=[
                ("pulse", g_plinth, {"base_opacity": 0.65, "amp": 0.25, "freq": 2.0}),
            ],
            **_hdr_kw(g, hdr),
            hold=0.0,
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
