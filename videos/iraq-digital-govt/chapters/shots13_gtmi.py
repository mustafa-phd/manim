"""Chapter 13 (S102–S110, World Bank GTMI 2025 & Saudi/Jordan comparisons) — Rich animated visual rebuild.

Every shot pairs concrete animated instrumentation (sweeping speedometer gauges via
`animate_speedometer_gauge`, growing 3D horizontal bar charts, live `DecimalNumber` readouts,
3-country racing chart with dynamic gap brackets, multi-agency-to-single-ministry consolidation
diagram, and baseline target-marker meters) with continuous multi-layered Manim animations.
"""
from __future__ import annotations

from episode_facts import (
    GTMI_IRAQ_SCORE,
    GTMI_JORDAN_SCORE,
    GTMI_JORDAN_SCORE_AR,
    GTMI_SAUDI_SCORE,
    GTMI_SAUDI_SCORE_AR,
    GTMI_SCALE_LABEL_AR,
    JORDAN_CURRENT_MINISTRY_NAME_AR,
    JORDAN_FORMER_MINISTRY_NAME_AR,
    JORDAN_TRC_CAVEAT_AR,
)
from manim import (
    DOWN,
    LEFT,
    ORIGIN,
    RIGHT,
    UP,
    DashedLine,
    Group,
    Indicate,
    LaggedStart,
    Line,
    VGroup,
    Wiggle,
)

from chapters._helpers import (
    speedometer_gauge,
    CH11_PLATES,
    bar_chart_rtl,
    cine_linear_hud as cine,
    fg_float_pulse,
    plinth_with_mob,
    progress_bar_rtl,
    rtl_grid,
    rtl_row,
    rtl_stack,
)
from components import ShotScene
from components.arabic import ar_body_line, ar_title
from components.badges import bignum, fit_arabic_text
from components.charts import animate_speedometer_gauge
from components.cards import editorial_line as _editorial_line
from components.layout import (
    centered_stack,
    divider as _divider,
    mark_lint_ignore as _mark_lint_ignore,
    orbital_telemetry_ring as _orbital_telemetry_ring,
)
from components.shot_helpers import attach_fg_flow_packets
from components.three_d import (
    block_3d,
    cylinder_3d,
    frame_3d_safe,
    pedestal_3d,
    plinth_3d,
    tower_3d,
)
from components.tokens import C, EASE, SIZE
from components.badges import CORAL, GOLD, GREEN, SKY, TEAL, VIOLET

CREAM = C.CREAM
GTMI_2DP = f"{GTMI_IRAQ_SCORE:.2f}"


def _animate_bar_chart_growth(chart, *, run_time: float = 1.15):
    """Return a LaggedStart animation growing every 3D RTL bar fill from right to left."""
    from manim import LaggedStart, UpdateFromAlphaFunc

    anims = []
    for row in getattr(chart, "rows", ()):
        fill = getattr(row, "fill", None)
        if fill is None or len(fill) == 0 or float(getattr(fill, "width", 0.0)) <= 1e-4:
            continue
        target_w = max(float(fill.width), 0.04)
        right_edge = fill.get_right().copy()

        def _grow_bar(mob, alpha, _tw=target_w, _re=right_edge):
            w = max(0.04, _tw * max(0.02, float(alpha)))
            mob.stretch_to_fit_width(w)
            mob.align_to(_re, RIGHT)

        anims.append(UpdateFromAlphaFunc(fill, _grow_bar, run_time=run_time, rate_func=EASE.expressive))
    return LaggedStart(*anims, lag_ratio=0.16)

def _fg_hub_motion(gauge, *, pulse_freq: float = 2.0) -> list:
    """Float a speedometer gauge while pulsing its outer hub ring."""
    return [
        ("float", gauge, {"amp": 0.03, "freq": 1.4}),
        ("pulse", gauge.hub_outer, {"base_opacity": 0.78, "amp": 0.18, "freq": pulse_freq}),
    ]




def _build_unified_ministry_hub_3d(scene) -> Group:
    """3D architectural unified ministry hub: stepped podium, pillared central tower, dome crown, merged wings & conduits."""
    base_plinth = pedestal_3d(width=2.70, height=0.18, depth=1.48, color=C.SURFACE_DEEP, top_color=C.SURFACE_ELEVATED, tilt_deg=(16, 0))
    core = tower_3d(width=1.36, height=1.24, depth=0.88, color=C.SURFACE_DEEP, accent=GOLD, floors=3, tilt_deg=(16, 0))
    crown = cylinder_3d(radius=0.46, height=0.26, color=C.GOLD_LIGHT, fill_opacity=0.96, tilt_deg=(16, 0))

    core.next_to(base_plinth, UP, buff=-0.02)
    crown.next_to(core, UP, buff=0.02)

    tower = Group(base_plinth, core, crown)
    frame_3d_safe(tower)

    orbit = _mark_lint_ignore(
        _orbital_telemetry_ring(radius=1.56, color=GOLD, accent=TEAL)
    )
    orbit.match_x(tower).match_y(core)

    wing_r = block_3d(width=0.56, height=0.72, depth=0.44, color=SKY, accent=GOLD, tilt_deg=(16, 0))
    wing_l = block_3d(width=0.56, height=0.72, depth=0.44, color=TEAL, accent=GOLD, tilt_deg=(16, 0))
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
        hdr = g.header_zone("مؤشر نضج الحكومة الرقمية", accent=GOLD, title_size=SIZE.main_title)

        g_mob = speedometer_gauge(
            GTMI_IRAQ_SCORE,
            GTMI_SCALE_LABEL_AR,
            max_value=100.0,
            value_text=GTMI_2DP,
            is_percent=False,
            radius=1.46,
            size="hero",
            color=GOLD,
            value_size=66,
            value_weight="Bold",
            label_size=SIZE.body,
            label_weight="Regular",
        )
        divider = _divider(color=GOLD, height=3.6, orientation="v", stroke_width=1.4, opacity=0.48)
        pillars = bar_chart_rtl(
            [
                ("الخدمات", 63.88, "63.88", TEAL),
                ("الأنظمة", 60.48, "60.48", SKY),
                ("الممكنات", 36.31, "36.31", VIOLET),
                ("المشاركة", 25.04, "25.04", CORAL),
            ],
            max_value=100.0,
            width=6.20,
            bar_height=0.10,
            depth=0.08,
            row_buff=0.20,
            label_size=SIZE.body,
            label_weight="Regular",
        )
        body = rtl_row(g_mob, divider, pillars, buff=0.44)
        g.place_in_body(body, header_mob=hdr, gap=0.38, fill_safe_width=True)
        cine(
            self,
            p,
            hdr,
            [(g_mob, "pop"), (divider, "fade")] + [(r, "rise") for r in pillars.rows],
            fg_motion=_fg_hub_motion(g_mob),
            grid=g,
            live_beats=lambda: [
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
        hdr = g.header_zone("الأنظمة الأساسية", accent=SKY, title_size=SIZE.main_title)

        g_mob = speedometer_gauge(
            60.48,
            "من 100",
            max_value=100.0,
            value_text="60.48",
            is_percent=False,
            radius=1.32,
            size="hero",
            color=SKY,
            value_size=64,
            value_weight="Bold",
            label_size=SIZE.body,
            label_weight="Regular",
        )
        right_col, g_plinth = plinth_with_mob(g_mob, SKY, width=2.45)
        divider = _divider(color=SKY, height=3.8, orientation="v", stroke_width=1.4, opacity=0.48)

        # Wide bar_chart_rtl so BOTH 'الأنظمة الأساسية' and 'متوسط العراق' stay strictly on one single line
        comp_bars = bar_chart_rtl(
            [
                ("الأنظمة الأساسية", 60.48, "60.48", C.SKY_TINT),
                ("متوسط العراق", GTMI_IRAQ_SCORE, GTMI_2DP, C.GOLD_LIGHT),
            ],
            max_value=100.0,
            width=6.45,
            bar_height=0.10,
            depth=0.08,
            row_buff=0.24,
            label_size=SIZE.body,
            label_weight="Regular",
        )
        lead = fit_arabic_text(
            "البنية التقنية تعمل فعلاً",
            max_width=6.45,
            size=SIZE.card_title,
            color=C.SKY_TINT,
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
            fg_motion=fg_float_pulse(g_mob, g_plinth),
            grid=g,
            live_beats=lambda: [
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
    """Animated 63.9 speedometer gauge on 3D plinth (RIGHT) + comparative chart & concrete service-portal indicators (LEFT)."""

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
        hdr = g.header_zone("تقديم الخدمات: الأقوى", accent=TEAL, title_size=SIZE.main_title)

        g_mob = speedometer_gauge(
            63.88,
            "من 100",
            max_value=100.0,
            value_text="63.88",
            is_percent=False,
            radius=1.34,
            size="hero",
            color=TEAL,
            value_size=64,
            value_weight="Bold",
            label_size=SIZE.body,
            label_weight="Regular",
        )
        right_col, g_plinth = plinth_with_mob(g_mob, TEAL, width=2.50)
        divider = _divider(color=TEAL, height=3.8, orientation="v", stroke_width=1.4, opacity=0.48)

        comp_bars = bar_chart_rtl(
            [
                ("تقديم الخدمات", 63.88, "63.88", C.TEAL_LIGHT),
                ("متوسط العراق", GTMI_IRAQ_SCORE, GTMI_2DP, C.GOLD_LIGHT),
            ],
            max_value=100.0,
            width=6.35,
            bar_height=0.10,
            depth=0.08,
            row_buff=0.24,
            label_size=SIZE.body,
            label_weight="Regular",
        )
        ic1 = _editorial_line("واجهات ومنصات تعمل فعلاً", TEAL, max_width=6.10, size=SIZE.body, color=CREAM)
        ic2 = _editorial_line("أعلى محور بمؤشر العراق", GOLD, max_width=6.10, size=SIZE.body, color=C.GOLD_LIGHT)

        left_col = rtl_stack(comp_bars, ic1, ic2, buff=0.28, aligned_edge=RIGHT)
        body = rtl_row(right_col, divider, left_col, buff=0.46, aligned_edge=ORIGIN)
        g.place_in_body(body, header_mob=hdr, gap=0.38)
        cine(
            self,
            p,
            hdr,
            [(right_col, "pop"), (divider, "fade")] + [(r, "rise") for r in comp_bars.rows] + [(ic1, "rise"), (ic2, "rise")],
            fg_motion=fg_float_pulse(g_mob, g_plinth),
            grid=g,
            live_beats=lambda: [
                (
                    [
                        animate_speedometer_gauge(g_mob, 63.88, start_value=0.0, run_time=1.20),
                        _animate_bar_chart_growth(comp_bars, run_time=1.10),
                    ],
                    1.20,
                    EASE.expressive,
                ),
            ],
        )


class S104Enablers36(ShotScene):
    """Animated 36.3 speedometer gauge on 3D plinth (RIGHT) + all 5 GTMI enablers & calibrated indicator (LEFT)."""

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
        hdr = g.header_zone("الممكنات: متأخرة", accent=VIOLET, title_size=SIZE.main_title)

        g_mob = speedometer_gauge(
            36.31,
            "من 100",
            max_value=100.0,
            value_text="36.31",
            is_percent=False,
            radius=1.32,
            size="hero",
            color=VIOLET,
            value_size=62,
            value_weight="Bold",
            label_size=SIZE.body,
            label_weight="Regular",
        )
        right_col, g_plinth = plinth_with_mob(g_mob, VIOLET, width=2.45)
        divider = _divider(color=VIOLET, height=4.0, orientation="v", stroke_width=1.6, opacity=0.72)

        lead = fit_arabic_text(
            "خمسة ممكنات",
            max_width=6.40,
            size=SIZE.subhead,
            color=C.VIOLET_TINT,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )

        def _enabler_item(label: str, col: str) -> Group:
            return _editorial_line(label, col, max_width=2.85, size=SIZE.body, color=CREAM)

        e1 = _enabler_item("الاستراتيجية", VIOLET)
        e2 = _enabler_item("المؤسسات", SKY)
        e3 = _enabler_item("القوانين", GOLD)
        e4 = _enabler_item("المهارات", TEAL)
        e5 = _enabler_item("الابتكار", CORAL)

        col_r = rtl_stack(e1, e2, e3, buff=0.24, aligned_edge=RIGHT)
        col_l = rtl_stack(e4, e5, buff=0.24, aligned_edge=RIGHT)
        enablers_grid = rtl_row(col_r, col_l, buff=0.56, aligned_edge=UP)

        cal_bar = progress_bar_rtl(
            "درجة الممكنات",
            0.3631,
            value_text="36.31 / 100",
            color=VIOLET,
            width=6.50,
            height=0.09,
            depth=0.07,
            label_size=SIZE.body,
            label_weight="Regular",
        )
        left_col = rtl_stack(lead, enablers_grid, cal_bar, buff=0.28, aligned_edge=RIGHT)
        body = rtl_row(right_col, divider, left_col, buff=0.46, aligned_edge=ORIGIN)
        g.place_in_body(body, header_mob=hdr, gap=0.36, fill_safe_width=True)
        cine(
            self,
            p,
            hdr,
            [(right_col, "pop"), (divider, "fade"), (lead, "rise"), (e1, "rise"), (e2, "rise"), (e3, "rise"), (e4, "rise"), (e5, "rise"), (cal_bar, "rise")],
            fg_motion=fg_float_pulse(g_mob, g_plinth),
            grid=g,
            live_beats=lambda: [
                (
                    [
                        animate_speedometer_gauge(g_mob, 36.31, start_value=0.0, run_time=1.20),
                        LaggedStart(
                            Indicate(e1.bar, scale_factor=1.15, color=VIOLET),
                            Indicate(e2.bar, scale_factor=1.15, color=SKY),
                            Indicate(e3.bar, scale_factor=1.15, color=GOLD),
                            Indicate(e4.bar, scale_factor=1.15, color=TEAL),
                            Indicate(e5.bar, scale_factor=1.15, color=CORAL),
                            lag_ratio=0.14,
                        ),
                    ],
                    1.20,
                    EASE.expressive,
                ),
            ],
        )


class S105Engagement25(ShotScene):
    """Animated 25.0 speedometer gauge on 3D plinth (RIGHT) + 3 concrete participation channels & calibrated bar (LEFT)."""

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
        hdr = g.header_zone("مشاركة المواطنين: الأضعف", accent=CORAL, title_size=SIZE.main_title)

        g_mob = speedometer_gauge(
            25.04,
            "من 100",
            max_value=100.0,
            value_text="25.04",
            is_percent=False,
            radius=1.34,
            size="hero",
            color=CORAL,
            value_size=64,
            value_weight="Bold",
            label_size=SIZE.body,
            label_weight="Regular",
        )
        right_col, g_plinth = plinth_with_mob(g_mob, CORAL, width=2.50)
        divider = _divider(color=CORAL, height=3.8, orientation="v", stroke_width=1.4, opacity=0.48)

        lead = fit_arabic_text(
            "غياب المواطن",
            max_width=6.30,
            size=SIZE.subhead,
            color=C.CORAL_SOFT,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        p1 = _editorial_line("التغذية الراجعة", CORAL, max_width=6.20, size=SIZE.body, color=CREAM)
        p2 = _editorial_line("البيانات المفتوحة", GOLD, max_width=6.20, size=SIZE.body, color=CREAM)
        p3 = _editorial_line("الحكومة المفتوحة", SKY, max_width=6.20, size=SIZE.body, color=CREAM)
        eng_bar = progress_bar_rtl(
            "المشاركة الرقمية",
            0.2504,
            value_text="25.04 / 100",
            color=CORAL,
            width=6.50,
            height=0.09,
            depth=0.07,
            label_size=SIZE.body,
            label_weight="Regular",
        )
        left_col = rtl_stack(lead, p1, p2, p3, eng_bar, buff=0.24, aligned_edge=RIGHT)
        body = rtl_row(right_col, divider, left_col, buff=0.48, aligned_edge=ORIGIN)
        g.place_in_body(body, header_mob=hdr, gap=0.38, fill_safe_width=True)
        cine(
            self,
            p,
            hdr,
            [(right_col, "pop"), (divider, "fade"), (lead, "rise"), (p1, "rise"), (p2, "rise"), (p3, "rise"), (eng_bar, "rise")],
            fg_motion=fg_float_pulse(g_mob, g_plinth),
            grid=g,
            live_beats=lambda: [
                (
                    [
                        animate_speedometer_gauge(g_mob, 25.04, start_value=0.0, run_time=1.20),
                        Wiggle(p1.bar, scale_value=1.12, rotation_angle=0.05, n_wiggles=2),
                    ],
                    1.20,
                    EASE.expressive,
                ),
            ],
        )


class S106CoreAndTotal(ShotScene):
    """3D Core-vs-Total comparative towers on RIGHT + strong-vs-weak drag breakdown & 50% threshold meter on LEFT."""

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
        hdr = g.header_zone("المحصلة: أقل من النصف", accent=GOLD, title_size=SIZE.main_title)

        # RIGHT (Primary): 3D Core-vs-Total comparative towers on pedestal (distinct from S102GtmiRecall)
        core_avg = round((63.88 + 60.48) / 2.0, 2)
        t_core = block_3d(1.10, 2.30, 0.36, TEAL, fill_opacity=0.95, tilt_deg=(14, -18))
        t_total = block_3d(1.10, 1.72, 0.36, GOLD, fill_opacity=0.95, tilt_deg=(14, -18))
        towers = VGroup(t_total, t_core).arrange(RIGHT, buff=1.18, aligned_edge=DOWN)
        plinth = plinth_3d(3.95, GOLD, height=0.14, depth=0.44, fill_opacity=0.86, tilt_deg=(14, -18)).next_to(towers, DOWN, buff=0.05)
        n_core = bignum(f"{core_avg:.1f}", size=42, color=C.TEAL_LIGHT, bg=C.BG).next_to(t_core, UP, buff=0.12)
        n_total = bignum(GTMI_2DP, size=44, color=C.GOLD_LIGHT, bg=C.BG).next_to(t_total, UP, buff=0.12)
        lbl_core = ar_body_line("متوسط القوة", size=SIZE.body, weight="NORMAL", color=C.TEAL_LIGHT, max_width=2.15, alignment="CENTER", strict_single_line=True).next_to(plinth, DOWN, buff=0.14).match_x(t_core)
        lbl_total = ar_body_line("المحصلة الكلية", size=SIZE.body, weight="NORMAL", color=C.GOLD_LIGHT, max_width=2.15, alignment="CENTER", strict_single_line=True).next_to(plinth, DOWN, buff=0.14).match_x(t_total)
        drag_line = DashedLine(
            [float(t_core.get_left()[0]) - 0.08, float(t_total.get_top()[1]), 0.0],
            [float(t_total.get_right()[0]) + 0.08, float(t_total.get_top()[1]), 0.0],
            color=CORAL,
            stroke_width=2.6,
            dash_length=0.12,
        )
        right_stage = Group(plinth, towers, n_core, n_total, lbl_core, lbl_total, drag_line)

        divider = _divider(color=GOLD, height=3.8, orientation="v", stroke_width=1.4, opacity=0.48)

        # LEFT (Secondary): Strong pillars vs Weak pillars drag breakdown + 50% threshold meter
        strong_hdr = ar_title("الأنظمة والخدمات: فوق 60", size=SIZE.h2, color=C.TEAL_LIGHT, max_width=5.45, alignment="RIGHT", strict_single_line=True)
        strong_sub = ar_body_line("الخدمات 63.88 · الأنظمة 60.48", size=SIZE.body, weight="NORMAL", color=CREAM, max_width=5.45, alignment="RIGHT", strict_single_line=True)
        weak_hdr = ar_title("الممكنات والمشاركة: دون 37", size=SIZE.h2, color=C.CORAL_TINT, max_width=5.45, alignment="RIGHT", strict_single_line=True)
        weak_sub = ar_body_line("الممكنات 36.31 · المشاركة 25.04", size=SIZE.body, weight="NORMAL", color=CREAM, max_width=5.45, alignment="RIGHT", strict_single_line=True)
        half_bar = progress_bar_rtl(
            "أقل من النصف",
            GTMI_IRAQ_SCORE / 100.0,
            value_text=f"{GTMI_2DP} / 100",
            color=GOLD,
            width=5.45,
            height=0.11,
            depth=0.08,
            label_size=SIZE.body,
            label_weight="Regular",
        )
        h_rule = _divider(color=C.BORDER, width=5.60, orientation="h", stroke_width=1.4, opacity=0.45)
        left_col = rtl_stack(strong_hdr, strong_sub, h_rule, weak_hdr, weak_sub, half_bar, buff=0.22, aligned_edge=RIGHT)

        body = rtl_row(right_stage, divider, left_col, buff=0.46)
        g.place_in_body(body, header_mob=hdr, gap=0.36, fill_safe_width=True)
        cine(
            self,
            p,
            hdr,
            [(right_stage, "pop"), (divider, "fade"), (left_col, "rise")],
            fg_motion=[
                ("float", towers, {"amp": 0.03, "freq": 1.45}),
                ("pulse", n_total, {"base_opacity": 0.84, "amp": 0.14, "freq": 2.2}),
            ],
            grid=g,
            live_beats=lambda: [
                (
                    [
                        Indicate(t_core, scale_factor=1.06, color=TEAL),
                        Indicate(t_total, scale_factor=1.08, color=GOLD),
                        Indicate(half_bar.value_mob, scale_factor=1.10, color=GOLD),
                    ],
                    1.15,
                    EASE.expressive,
                ),
            ],
        )


class S107RealProblem(ShotScene):
    """Hero governance-gap dial (30.7) on RIGHT (Primary-on-Right RTL) + 4-pillar 3D chart on LEFT."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s107_governance_real_problem.jpg",
            darken=0.52,
            tint=0.42,
            blur=3,
            scrims=(("top", 0.94, 0.46), ("bottom", 0.94, 0.56), ("left", 0.90, 0.52)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("وين الخلل الحقيقي؟", accent=GOLD, title_size=SIZE.main_title)

        # RIGHT (Primary): Governance Gap Hero Gauge (30.7)
        diag_title = fit_arabic_text(
            "فجوة الحوكمة",
            max_width=5.20,
            size=SIZE.subhead,
            color=C.GOLD_LIGHT,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        gap_gauge = speedometer_gauge(
            30.68,
            "متوسط الركيزتين",
            max_value=100.0,
            value_text="30.7",
            is_percent=False,
            radius=1.24,
            size="hero",
            color=CORAL,
            value_size=54,
            value_weight="Bold",
            label_size=SIZE.body,
            label_weight="Regular",
        )
        diag_body = ar_body_line(
            "الممكنات والمشاركة هما الفجوة",
            size=SIZE.body,
            weight="NORMAL",
            color=CREAM,
            max_width=5.20,
            alignment="CENTER",
            strict_single_line=True,
        )
        right_diag = centered_stack(diag_title, gap_gauge, diag_body, buff=0.20)

        divider = _divider(color=GOLD, height=3.8, orientation="v", stroke_width=1.4, opacity=0.48)

        # LEFT (Secondary): 4-pillar 3D chart spotlighting weak bars (36.31 & 25.04)
        chart = bar_chart_rtl(
            [
                ("الخدمات", 63.88, "63.88", C.TEAL_TINT),
                ("الأنظمة", 60.48, "60.48", C.SKY_TINT),
                ("الممكنات", 36.31, "36.31", C.VIOLET_TINT),
                ("المشاركة", 25.04, "25.04", C.CORAL_SOFT),
            ],
            max_value=100.0,
            width=5.40,
            bar_height=0.10,
            depth=0.08,
            row_buff=0.20,
            label_size=28,
            label_weight="Regular",
            show_scale_axis=False,
        )
        for strong_row in (chart.rows[0], chart.rows[1]):
            bar_part = getattr(strong_row, "fill", None)
            if bar_part is not None:
                for sub in bar_part.family_members_with_points():
                    sub.set_opacity(0.90)
            for txt_part in (getattr(strong_row, "label_mob", None), getattr(strong_row, "value_mob", None)):
                if txt_part is not None:
                    txt_part.set_color(C.TEXT_SOFT)
                    txt_part.set_opacity(0.96)

        body = rtl_row(right_diag, divider, chart, buff=0.46)
        g.place_in_body(body, header_mob=hdr, gap=0.38, fill_safe_width=True)
        cine(
            self,
            p,
            hdr,
            [(right_diag, "pop"), (divider, "fade")] + [(r, "rise") for r in chart.rows],
            fg_motion=_fg_hub_motion(gap_gauge, pulse_freq=2.2),
            grid=g,
            live_beats=lambda: [
                (
                    [
                        animate_speedometer_gauge(gap_gauge, 30.68, start_value=0.0, run_time=1.15),
                        _animate_bar_chart_growth(chart, run_time=1.15),
                    ],
                    1.20,
                    EASE.expressive,
                ),
            ],
        )


class S108SaudiJordan(ShotScene):
    """Animated 3-country racing 3D bar chart (السعودية 99.64, الأردن 91.40, العراق 46.42) + dynamic gap counters."""

    def construct(self):
        p = CH11_PLATES.plate(
            "riyadh.jpg",
            darken=0.45,
            tint=0.66,
            blur=3,
            scrims=(("top", 0.94, 0.48), ("bottom", 0.96, 0.58)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("العراق وجيرانه بمؤشر النضج", accent=GOLD, title_size=SIZE.main_title)

        chart = bar_chart_rtl(
            [
                ("السعودية · الفئة A", GTMI_SAUDI_SCORE, GTMI_SAUDI_SCORE_AR, C.GREEN_TINT),
                ("الأردن · الفئة A", GTMI_JORDAN_SCORE, GTMI_JORDAN_SCORE_AR, C.SKY_TINT),
                ("العراق · الفئة B", GTMI_IRAQ_SCORE, GTMI_2DP, C.GOLD_TINT),
            ],
            max_value=100.0,
            width=10.8,
            bar_height=0.10,
            depth=0.08,
            row_buff=0.18,
            label_size=30,
            label_weight="Regular",
        )
        sep = _divider(color=C.BORDER, width=10.8, orientation="h", stroke_width=1.4, opacity=0.45)

        saudi_plus = VGroup(bignum("+", size=SIZE.h1, color=C.GREEN_TINT, bg=C.BG), bignum("53.22", size=SIZE.h1, color=C.GREEN_TINT, bg=C.BG)).arrange(RIGHT, buff=0.04)
        saudi_unit = ar_body_line("نقطة", size=28, color=CREAM, max_width=2.2, alignment="RIGHT")
        saudi_top = rtl_row(saudi_plus, saudi_unit, buff=0.22, aligned_edge=DOWN)
        saudi_lbl = ar_body_line("فارق السعودية", size=SIZE.body, color=CREAM, max_width=4.2, alignment="RIGHT")
        saudi_gap = rtl_stack(saudi_top, saudi_lbl, buff=0.10, aligned_edge=RIGHT)

        jordan_plus = VGroup(bignum("+", size=SIZE.h1, color=C.SKY_TINT, bg=C.BG), bignum("44.98", size=SIZE.h1, color=C.SKY_TINT, bg=C.BG)).arrange(RIGHT, buff=0.04)
        jordan_unit = ar_body_line("نقطة", size=28, color=CREAM, max_width=2.2, alignment="RIGHT")
        jordan_top = rtl_row(jordan_plus, jordan_unit, buff=0.22, aligned_edge=DOWN)
        jordan_lbl = ar_body_line("فارق الأردن", size=SIZE.body, color=CREAM, max_width=4.2, alignment="RIGHT")
        jordan_gap = rtl_stack(jordan_top, jordan_lbl, buff=0.10, aligned_edge=RIGHT)

        v_div = _divider(color=C.BORDER, height=1.25, orientation="v", stroke_width=1.4, opacity=0.48)
        gaps = rtl_row(saudi_gap, v_div, jordan_gap, buff=1.15, aligned_edge=ORIGIN)

        body = centered_stack(chart, sep, gaps, buff=0.22)
        g.place_in_body(body, header_mob=hdr, gap=0.34)
        _fg = [
            ("float", saudi_gap, {"amp": 0.03, "freq": 1.45, "phase": 0.0}),
            ("float", jordan_gap, {"amp": 0.03, "freq": 1.45, "phase": 1.4}),
            ("pulse", chart.rows[2].fill, {"base_opacity": 0.80, "amp": 0.18, "freq": 2.0}),
            ("pulse", v_div, {"base_opacity": 0.45, "amp": 0.30, "freq": 2.0}),
        ]
        cine(
            self,
            p,
            hdr,
            [(r, "rise") for r in chart.rows] + [(sep, "fade"), (saudi_gap, "pop"), (v_div, "fade"), (jordan_gap, "pop")],
            fg_motion=_fg,
            grid=g,
            live_beats=lambda: [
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

    def _build_transformation_col(self):
        """Build the Jordan former-vs-current ministry transformation comparison column."""
        old_ttl = fit_arabic_text(
            "سابقاً",
            max_width=6.35,
            size=SIZE.card_title,
            color=C.SKY_TINT,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        old_sub = _editorial_line(
            JORDAN_FORMER_MINISTRY_NAME_AR,
            SKY,
            max_width=6.35,
            size=SIZE.body,
            color=CREAM,
        )
        new_ttl = fit_arabic_text(
            "اليوم",
            max_width=6.35,
            size=SIZE.card_title,
            color=C.GOLD_LIGHT,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        new_sub = _editorial_line(
            JORDAN_CURRENT_MINISTRY_NAME_AR,
            GOLD,
            max_width=6.35,
            size=SIZE.body,
            color=CREAM,
        )
        new_sub2 = _editorial_line("بلا وزارة منافسة", TEAL, max_width=6.35, size=SIZE.body, color=CREAM)
        trc_caveat = _editorial_line(JORDAN_TRC_CAVEAT_AR, SKY, max_width=6.35, size=SIZE.body, color=CREAM)
        mid_sep = _divider(color=C.BORDER, width=5.60, orientation="h", stroke_width=1.4, opacity=0.45)
        left_col = rtl_stack(
            old_ttl,
            old_sub,
            mid_sep,
            new_ttl,
            new_sub,
            new_sub2,
            trc_caveat,
            buff=0.20,
            aligned_edge=RIGHT,
        )
        return left_col, (old_ttl, old_sub, mid_sep, new_ttl, new_sub, new_sub2, trc_caveat)

    def construct(self):
        p = CH11_PLATES.plate(
            "amman.jpg",
            darken=0.45,
            tint=0.60,
            zoom=1.5,
            focus=(0.5, 0.42),
            blur=3,
            scrims=(("top", 0.95, 0.48), ("bottom", 0.96, 0.58)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("الأردن: تحويل لا إضافة", accent=GOLD, title_size=SIZE.main_title)

        hub_3d = _build_unified_ministry_hub_3d(self)
        hub_cap = fit_arabic_text(
            "وزارة واحدة · 2019",
            max_width=4.45,
            size=SIZE.card_title,
            color=C.GOLD_LIGHT,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        right_col = Group(hub_3d, hub_cap).arrange(DOWN, buff=0.22)
        divider = _divider(color=GOLD, height=3.8, orientation="v", stroke_width=1.4, opacity=0.48)
        left_col, (old_ttl, old_sub, mid_sep, new_ttl, new_sub, new_sub2, trc_caveat) = self._build_transformation_col()

        row = rtl_row(right_col, divider, left_col, buff=0.32, aligned_edge=ORIGIN)
        g.place_in_body(row, header_mob=hdr, gap=0.38)
        _fg = [
            ("float", hub_3d.tower, {"amp": 0.035, "freq": 1.5}),
            ("orbit", hub_3d.orbit, {"rate": 0.42}),
            ("pulse", hub_3d.orbit[0], {"base_opacity": 0.50, "amp": 0.30, "freq": 2.1}),
        ]
        cine(
            self,
            p,
            hdr,
            [(right_col, "grow"), (divider, "fade"), (old_ttl, "rise"), (old_sub, "rise"), (mid_sep, "fade"), (new_ttl, "pop"), (new_sub, "rise"), (new_sub2, "rise"), (trc_caveat, "rise")],
            fg_motion=_fg,
            grid=g,
            live_beats=lambda: [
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
        hdr = g.header_zone("خط الأساس قبل الحكم", accent=GOLD, title_size=SIZE.main_title)

        g_mob = speedometer_gauge(
            GTMI_IRAQ_SCORE,
            "أساس 2025",
            max_value=100.0,
            value_text=GTMI_2DP,
            is_percent=False,
            radius=1.48,
            size="hero",
            color=GOLD,
            value_size=64,
            value_weight="Bold",
            label_size=SIZE.body,
            label_weight="Regular",
        )
        right_col, g_plinth = plinth_with_mob(g_mob, GOLD, width=2.75)
        divider = _divider(color=GOLD, height=3.9, orientation="v", stroke_width=1.4, opacity=0.48)

        tests_hdr = fit_arabic_text(
            "ثلاثة معايير للحكم",
            max_width=6.00,
            size=SIZE.card_title,
            color=C.GOLD_LIGHT,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        t1 = _editorial_line("حساب شفاف", GOLD, max_width=5.85, size=SIZE.body, color=CREAM)
        t2 = _editorial_line("قانون واضح", TEAL, max_width=5.85, size=SIZE.body, color=CREAM)
        t3 = _editorial_line("معاملة بالموبايل", VIOLET, max_width=5.85, size=SIZE.body, color=CREAM)
        tests_col = rtl_stack(tests_hdr, _divider(color=GOLD, width=5.85, orientation="h", stroke_width=1.4, opacity=0.45), t1, t2, t3, buff=0.30, aligned_edge=RIGHT)
        body = rtl_row(right_col, divider, tests_col, buff=0.78, aligned_edge=ORIGIN)
        g.place_in_body(body, header_mob=hdr, gap=0.40, fill_safe_width=True)
        cine(
            self,
            p,
            hdr,
            [(right_col, "pop"), (divider, "fade"), (tests_hdr, "rise"), (t1, "rise"), (t2, "rise"), (t3, "rise")],
            fg_motion=fg_float_pulse(g_mob, g_plinth),
            grid=g,
            live_beats=lambda: [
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
