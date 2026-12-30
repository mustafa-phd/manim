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
    GTMI_SCALE_LABEL_AR,
    JORDAN_CURRENT_MINISTRY_NAME_AR,
    JORDAN_FORMER_MINISTRY_NAME_AR,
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
from components.badges import bignum, fit_arabic_text, icon_text_row
from components.charts import animate_speedometer_gauge, speedometer_gauge
from components.cards import editorial_line as _editorial_line
from components.layout import (
    animate_bar_chart_growth as _animate_bar_chart_growth,
    centered_stack,
    divider as _divider,
    mark_lint_ignore as _mark_lint_ignore,
    orbital_telemetry_ring as _orbital_telemetry_ring,
)
from components.shot_helpers import (
    _hdr_kw,
    attach_fg_flow_packets,
    play_live_beats as _play_live_beats,
    play_rehook_beat as _play_rehook_beat,
)
from components.three_d import (
    _apply_tilt,
    block_3d,
    frame_3d_safe,
    pedestal_3d,
    plinth_3d,
    tower_3d,
)
from components.tokens import C, EASE, SIZE
from pipeline.common import CORAL, GOLD, GREEN, SKY, TEAL, VIOLET

CREAM = C.CREAM
GTMI_2DP = f"{GTMI_IRAQ_SCORE:.2f}"

play_rehook_beat = partial(
    _play_rehook_beat,
    cue_key="s107.gap",
    text="الفجوة بالحوكمة والمشاركة",
    accent=GOLD,
    icon_name="exclamation-triangle-fill",
    bottom_buff=1.55,
)




def _build_unified_ministry_hub_3d(scene) -> Group:
    """3D architectural unified ministry hub: stepped podium, pillared central tower, dome crown, merged wings & conduits."""
    base_plinth = pedestal_3d(width=2.70, height=0.18, depth=1.48, color=C.SURFACE_DEEP, top_color=C.SURFACE_ELEVATED, tilt_deg=(16, 0))
    core = tower_3d(width=1.36, height=1.24, depth=0.88, color=C.SURFACE_DEEP, accent=GOLD, floors=3, tilt_deg=(16, 0))
    crown = Cylinder(radius=0.46, height=0.26, fill_color=C.GOLD_LIGHT, fill_opacity=0.96, stroke_width=0)
    crown.set_shade_in_3d(False)
    _apply_tilt(crown, (16, 0))
    _mark_lint_ignore(crown)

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
        hdr = g.header_zone("مؤشر نضج الحكومة الرقمية", accent=GOLD, title_size=50)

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
            label_size=38,
            label_weight="Regular",
        )
        divider = _divider(color=GOLD, height=3.6, orientation="v", stroke_width=1.4, opacity=0.48)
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
        _fg = [("float", g_mob, {"amp": 0.03, "freq": 1.4})]
        cine(
            self,
            p,
            hdr,
            [(g_mob, "pop"), (divider, "fade")] + [(r, "rise") for r in pillars.rows],
            fg_motion=_fg,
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
            fg_motion=_fg,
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
        hdr = g.header_zone("الأنظمة الأساسية", accent=SKY, title_size=52)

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
        divider = _divider(color=SKY, height=3.8, orientation="v", stroke_width=1.4, opacity=0.48)

        # Wide bar_chart_rtl so BOTH 'الأنظمة الأساسية' and 'متوسط العراق' stay strictly on one single line
        comp_bars = bar_chart_rtl(
            [
                ("الأنظمة الأساسية", 60.48, "60.5", "#B8E6FF"),
                ("متوسط العراق", GTMI_IRAQ_SCORE, GTMI_2DP, C.GOLD_LIGHT),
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
        _fg = [
                ("pulse", g_plinth, {"base_opacity": 0.65, "amp": 0.25, "freq": 2.0}),
            ]
        cine(
            self,
            p,
            hdr,
            [(right_col, "pop"), (divider, "fade")] + [(r, "rise") for r in comp_bars.rows] + [(lead, "rise"), (pt2, "rise")],
            fg_motion=_fg,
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
            fg_motion=_fg,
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
        hdr = g.header_zone("تقديم الخدمات: الأقوى", accent=TEAL, title_size=52)

        g_mob = speedometer_gauge(
            63.88,
            "من 100",
            max_value=100.0,
            value_text="63.9",
            is_percent=False,
            radius=1.34,
            size="hero",
            color=TEAL,
            value_size=64,
            label_size=38,
            label_weight="Regular",
        )
        g_plinth = plinth_3d(2.50, TEAL, height=0.07, depth=0.22, fill_opacity=0.88)
        right_col = Group(g_mob, g_plinth).arrange(DOWN, buff=0.14)
        divider = _divider(color=TEAL, height=3.8, orientation="v", stroke_width=1.4, opacity=0.48)

        comp_bars = bar_chart_rtl(
            [
                ("تقديم الخدمات", 63.88, "63.9", C.TEAL_LIGHT),
                ("متوسط العراق", GTMI_IRAQ_SCORE, GTMI_2DP, C.GOLD_LIGHT),
            ],
            max_value=100.0,
            width=6.35,
            bar_height=0.10,
            depth=0.08,
            row_buff=0.24,
            label_size=38,
            label_weight="Regular",
        )
        ic1_txt = ar_title("واجهات ومنصات تعمل فعلاً", size=SIZE.body, weight="NORMAL", color=CREAM, max_width=5.60, alignment="RIGHT", strict_single_line=True)
        ic1 = icon_text_row("globe2", ic1_txt, TEAL, buff=0.18, bg=C.BG, circle=False, with_badge=False, aligned_edge=ORIGIN)
        ic2_txt = ar_title("أعلى محور بمؤشر العراق", size=SIZE.body, weight="NORMAL", color=C.GOLD_LIGHT, max_width=5.60, alignment="RIGHT", strict_single_line=True)
        ic2 = icon_text_row("building-check", ic2_txt, GOLD, buff=0.18, bg=C.BG, circle=False, with_badge=False, aligned_edge=ORIGIN)

        left_col = rtl_stack(comp_bars, ic1, ic2, buff=0.28, aligned_edge=RIGHT)
        body = rtl_row(right_col, divider, left_col, buff=0.46, aligned_edge=ORIGIN)
        g.place_in_body(body, header_mob=hdr, gap=0.38)
        _fg = [
            ("float", g_mob, {"amp": 0.03, "freq": 1.4}),
            ("pulse", g_plinth, {"base_opacity": 0.65, "amp": 0.25, "freq": 2.0}),
        ]
        cine(
            self,
            p,
            hdr,
            [(right_col, "pop"), (divider, "fade")] + [(r, "rise") for r in comp_bars.rows] + [(ic1, "rise"), (ic2, "rise")],
            fg_motion=_fg,
            **_hdr_kw(g, hdr),
            hold=0.0,
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        animate_speedometer_gauge(g_mob, 63.88, start_value=0.0, run_time=1.20),
                        _animate_bar_chart_growth(comp_bars, run_time=1.10),
                    ],
                    1.20,
                    EASE.expressive,
                ),
            ],
            fg_motion=_fg,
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
        hdr = g.header_zone("الممكنات: متأخرة", accent=VIOLET, title_size=52)

        g_mob = speedometer_gauge(
            36.31,
            "من 100",
            max_value=100.0,
            value_text="36.3",
            is_percent=False,
            radius=1.32,
            size="hero",
            color=VIOLET,
            value_size=62,
            label_size=38,
            label_weight="Regular",
        )
        g_plinth = plinth_3d(2.45, VIOLET, height=0.07, depth=0.22, fill_opacity=0.88)
        right_col = Group(g_mob, g_plinth).arrange(DOWN, buff=0.14)
        divider = _divider(color=VIOLET, height=4.0, orientation="v", stroke_width=1.4, opacity=0.48)

        lead = fit_arabic_text(
            "خمسة ممكنات",
            max_width=6.00,
            size=SIZE.subhead,
            color="#E2D9FF",
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )

        def _enabler_item(icon_name: str, label: str, col: str) -> Group:
            t = ar_title(label, size=SIZE.body, weight="NORMAL", color=CREAM, max_width=2.30, alignment="RIGHT", strict_single_line=True)
            return icon_text_row(icon_name, t, col, buff=0.14, bg=C.BG, circle=False, with_badge=False, aligned_edge=ORIGIN)

        e1 = _enabler_item("compass-fill", "الاستراتيجية", VIOLET)
        e2 = _enabler_item("building-fill", "المؤسسات", SKY)
        e3 = _enabler_item("book-fill", "القوانين", GOLD)
        e4 = _enabler_item("mortarboard-fill", "المهارات", TEAL)
        e5 = _enabler_item("lightbulb-fill", "الابتكار", CORAL)

        col_r = rtl_stack(e1, e2, e3, buff=0.24, aligned_edge=RIGHT)
        col_l = rtl_stack(e4, e5, buff=0.24, aligned_edge=RIGHT)
        enablers_grid = rtl_row(col_r, col_l, buff=0.52, aligned_edge=UP)

        cal_bar = progress_bar_rtl(
            "درجة الممكنات",
            0.3631,
            value_text="36.3 / 100",
            color=VIOLET,
            width=6.00,
            height=0.09,
            depth=0.07,
            label_size=SIZE.body,
            label_weight="Regular",
        )
        left_col = rtl_stack(lead, enablers_grid, cal_bar, buff=0.28, aligned_edge=RIGHT)
        body = rtl_row(right_col, divider, left_col, buff=0.46, aligned_edge=ORIGIN)
        g.place_in_body(body, header_mob=hdr, gap=0.36)
        _fg = [
            ("float", g_mob, {"amp": 0.03, "freq": 1.4}),
            ("pulse", g_plinth, {"base_opacity": 0.65, "amp": 0.25, "freq": 2.0}),
        ]
        cine(
            self,
            p,
            hdr,
            [(right_col, "pop"), (divider, "fade"), (lead, "rise"), (e1, "rise"), (e2, "rise"), (e3, "rise"), (e4, "rise"), (e5, "rise"), (cal_bar, "rise")],
            fg_motion=_fg,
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
                        LaggedStart(
                            Indicate(e1.icon_mob, scale_factor=1.15, color=VIOLET),
                            Indicate(e2.icon_mob, scale_factor=1.15, color=SKY),
                            Indicate(e3.icon_mob, scale_factor=1.15, color=GOLD),
                            Indicate(e4.icon_mob, scale_factor=1.15, color=TEAL),
                            Indicate(e5.icon_mob, scale_factor=1.15, color=CORAL),
                            lag_ratio=0.14,
                        ),
                    ],
                    1.20,
                    EASE.expressive,
                ),
            ],
            fg_motion=_fg,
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
        hdr = g.header_zone("مشاركة المواطنين: الأضعف", accent=CORAL, title_size=52)

        g_mob = speedometer_gauge(
            25.04,
            "من 100",
            max_value=100.0,
            value_text="25.0",
            is_percent=False,
            radius=1.34,
            size="hero",
            color=CORAL,
            value_size=64,
            label_size=38,
            label_weight="Regular",
        )
        g_plinth = plinth_3d(2.50, CORAL, height=0.07, depth=0.22, fill_opacity=0.88)
        right_col = Group(g_mob, g_plinth).arrange(DOWN, buff=0.14)
        divider = _divider(color=CORAL, height=3.8, orientation="v", stroke_width=1.4, opacity=0.48)

        lead = fit_arabic_text(
            "غياب المواطن",
            max_width=5.80,
            size=SIZE.subhead,
            color="#FFC8D4",
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        t1 = ar_title("التغذية الراجعة", size=SIZE.body, weight="NORMAL", color=CREAM, max_width=5.10, alignment="RIGHT", strict_single_line=True)
        p1 = icon_text_row("chat-square-dots-fill", t1, CORAL, buff=0.18, bg=C.BG, circle=False, with_badge=False, aligned_edge=ORIGIN)
        t2 = ar_title("البيانات المفتوحة", size=SIZE.body, weight="NORMAL", color=CREAM, max_width=5.10, alignment="RIGHT", strict_single_line=True)
        p2 = icon_text_row("database-fill", t2, GOLD, buff=0.18, bg=C.BG, circle=False, with_badge=False, aligned_edge=ORIGIN)
        t3 = ar_title("الحكومة المفتوحة", size=SIZE.body, weight="NORMAL", color=CREAM, max_width=5.10, alignment="RIGHT", strict_single_line=True)
        p3 = icon_text_row("door-open-fill", t3, SKY, buff=0.18, bg=C.BG, circle=False, with_badge=False, aligned_edge=ORIGIN)
        eng_bar = progress_bar_rtl(
            "المشاركة الرقمية",
            0.2504,
            value_text="25.0 / 100",
            color=CORAL,
            width=5.80,
            height=0.09,
            depth=0.07,
            label_size=SIZE.body,
            label_weight="Regular",
        )
        left_col = rtl_stack(lead, p1, p2, p3, eng_bar, buff=0.24, aligned_edge=RIGHT)
        body = rtl_row(right_col, divider, left_col, buff=0.52, aligned_edge=ORIGIN)
        g.place_in_body(body, header_mob=hdr, gap=0.38)
        _fg = [
            ("float", g_mob, {"amp": 0.03, "freq": 1.4}),
            ("pulse", g_plinth, {"base_opacity": 0.65, "amp": 0.25, "freq": 2.0}),
        ]
        cine(
            self,
            p,
            hdr,
            [(right_col, "pop"), (divider, "fade"), (lead, "rise"), (p1, "rise"), (p2, "rise"), (p3, "rise"), (eng_bar, "rise")],
            fg_motion=_fg,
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
                        Wiggle(p1.icon_mob, scale_value=1.12, rotation_angle=0.05, n_wiggles=2),
                    ],
                    1.20,
                    EASE.expressive,
                ),
            ],
            fg_motion=_fg,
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
        hdr = g.header_zone("المحصلة: أقل من النصف", accent=GOLD, title_size=52)

        g_mob = speedometer_gauge(
            GTMI_IRAQ_SCORE,
            GTMI_SCALE_LABEL_AR,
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
        divider = _divider(color=GOLD, height=3.6, orientation="v", stroke_width=1.4, opacity=0.48)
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
        _fg = [("float", g_mob, {"amp": 0.03, "freq": 1.4})]
        cine(
            self,
            p,
            hdr,
            [(g_mob, "pop"), (divider, "fade")] + [(r, "rise") for r in chart.rows],
            fg_motion=_fg,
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
            fg_motion=_fg,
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
        hdr = g.header_zone("وين الخلل الحقيقي؟", accent=GOLD, title_size=52)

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
        for strong_row in (chart.rows[0], chart.rows[1]):
            for bar_part in (getattr(strong_row, "fill", None), getattr(strong_row, "track", None)):
                if bar_part is not None:
                    for sub in bar_part.family_members_with_points():
                        sub.set_opacity(0.38)
            for txt_part in (getattr(strong_row, "label_mob", None), getattr(strong_row, "value_mob", None)):
                if txt_part is not None:
                    txt_part.set_color(C.TEXT_SOFT)
                    txt_part.set_opacity(0.94)

        divider = _divider(color=GOLD, height=3.6, orientation="v", stroke_width=1.4, opacity=0.48)
        diag_title = fit_arabic_text(
            "فجوة الحوكمة",
            max_width=5.40,
            size=SIZE.subhead,
            color=C.GOLD_LIGHT,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        diag_rule = _divider(color=GOLD, width=1.8, height=0.055, orientation="h", style="bar", opacity=0.92)
        gap_meter = progress_bar_rtl(
            "متوسط الركيزتين",
            0.3068,
            value_text="30.7 / 100",
            color=CORAL,
            width=5.20,
            height=0.10,
            depth=0.08,
            label_size=SIZE.body,
            label_weight="Regular",
        )
        diag_body = ar_title(
            "الممكنات والمشاركة هما الفجوة",
            size=SIZE.body,
            weight="NORMAL",
            color=CREAM,
            max_width=5.40,
            alignment="RIGHT",
            strict_single_line=True,
        )
        left_diag = rtl_stack(diag_title, diag_rule, gap_meter, diag_body, buff=0.30, aligned_edge=RIGHT)

        body = rtl_row(chart, divider, left_diag, buff=0.40)
        g.place_in_body(body, header_mob=hdr, gap=0.40)
        _fg = [
                ("pulse", gap_meter.fill, {"base_opacity": 0.72, "amp": 0.24, "freq": 2.2}),
            ]
        cine(
            self,
            p,
            hdr,
            [(r, "rise") for r in chart.rows] + [(divider, "fade"), (left_diag, "pop")],
            fg_motion=_fg,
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
                        Indicate(gap_meter.fill, scale_factor=1.06, color=CORAL),
                    ],
                    1.15,
                    EASE.expressive,
                ),
            ],
            fg_motion=_fg,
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
        hdr = g.header_zone("العراق وجيرانه بمؤشر النضج", accent=GOLD, title_size=50)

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
        sep = _divider(color=C.BORDER, width=10.8, orientation="h", stroke_width=1.4, opacity=0.45)

        saudi_plus = VGroup(bignum("+", size=SIZE.h1, color="#86EFAC", bg=C.BG), bignum("53.2", size=SIZE.h1, color="#86EFAC", bg=C.BG)).arrange(RIGHT, buff=0.04)
        saudi_unit = ar("نقطة", size=38, color=CREAM, weight="NORMAL")
        saudi_top = rtl_row(saudi_plus, saudi_unit, buff=0.22, aligned_edge=DOWN)
        saudi_lbl = ar("فارق السعودية", size=38, color=CREAM, weight="NORMAL")
        saudi_gap = rtl_stack(saudi_top, saudi_lbl, buff=0.10, aligned_edge=RIGHT)

        jordan_plus = VGroup(bignum("+", size=SIZE.h1, color="#BAE6FD", bg=C.BG), bignum("45.0", size=SIZE.h1, color="#BAE6FD", bg=C.BG)).arrange(RIGHT, buff=0.04)
        jordan_unit = ar("نقطة", size=38, color=CREAM, weight="NORMAL")
        jordan_top = rtl_row(jordan_plus, jordan_unit, buff=0.22, aligned_edge=DOWN)
        jordan_lbl = ar("فارق الأردن", size=38, color=CREAM, weight="NORMAL")
        jordan_gap = rtl_stack(jordan_top, jordan_lbl, buff=0.10, aligned_edge=RIGHT)

        v_div = _divider(color=C.BORDER, height=1.25, orientation="v", stroke_width=1.4, opacity=0.48)
        gaps = rtl_row(saudi_gap, v_div, jordan_gap, buff=1.15, aligned_edge=ORIGIN)

        body = centered_stack(chart, sep, gaps, buff=0.20)
        g.place_in_body(body, header_mob=hdr, gap=0.34)
        _fg = [
                ("pulse", v_div, {"base_opacity": 0.45, "amp": 0.30, "freq": 2.0}),
            ]
        cine(
            self,
            p,
            hdr,
            [(r, "rise") for r in chart.rows] + [(sep, "fade"), (saudi_gap, "pop"), (v_div, "fade"), (jordan_gap, "pop")],
            fg_motion=_fg,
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
            fg_motion=_fg,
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
        hdr = g.header_zone("الأردن: تحويل لا إضافة", accent=GOLD, title_size=52)

        # RIGHT (Primary): 3D Unified Ministry Hub Mockup with converging telecom conduits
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

        # LEFT (Secondary): Clean hierarchical transformation comparison (Jordan canonical names)
        old_ttl = fit_arabic_text(
            "سابقاً",
            max_width=6.35,
            size=SIZE.card_title,
            color="#B8E6FF",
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

        mid_sep = _divider(color=C.BORDER, width=5.60, orientation="h", stroke_width=1.4, opacity=0.45)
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
            [(right_col, "grow"), (divider, "fade"), (old_ttl, "rise"), (old_sub, "rise"), (mid_sep, "fade"), (new_ttl, "pop"), (new_sub, "rise"), (new_sub2, "rise")],
            fg_motion=_fg,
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
            fg_motion=_fg,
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
        hdr = g.header_zone("خط الأساس قبل الحكم", accent=GOLD, title_size=52)

        g_mob = speedometer_gauge(
            GTMI_IRAQ_SCORE,
            "أساس 2025",
            max_value=100.0,
            value_text=GTMI_2DP,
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
        divider = _divider(color=GOLD, height=3.8, orientation="v", stroke_width=1.4, opacity=0.48)

        tests_hdr = fit_arabic_text(
            "ثلاثة معايير للحكم",
            max_width=5.40,
            size=SIZE.card_title,
            color=C.GOLD_LIGHT,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        t1_lbl = ar_title("حساب شفاف", size=SIZE.body, weight="NORMAL", color=CREAM, max_width=4.60, alignment="RIGHT", strict_single_line=True)
        t1 = icon_text_row("calculator-fill", t1_lbl, GOLD, buff=0.18, bg=C.BG, circle=False, with_badge=False, aligned_edge=ORIGIN)
        t2_lbl = ar_title("قانون واضح", size=SIZE.body, weight="NORMAL", color=CREAM, max_width=4.60, alignment="RIGHT", strict_single_line=True)
        t2 = icon_text_row("book-fill", t2_lbl, TEAL, buff=0.18, bg=C.BG, circle=False, with_badge=False, aligned_edge=ORIGIN)
        t3_lbl = ar_title("معاملة بالموبايل", size=SIZE.body, weight="NORMAL", color=CREAM, max_width=4.60, alignment="RIGHT", strict_single_line=True)
        t3 = icon_text_row("phone-fill", t3_lbl, VIOLET, buff=0.18, bg=C.BG, circle=False, with_badge=False, aligned_edge=ORIGIN)
        tests_col = rtl_stack(tests_hdr, _divider(color=GOLD, width=5.20, orientation="h", stroke_width=1.4, opacity=0.45), t1, t2, t3, buff=0.30, aligned_edge=RIGHT)
        body = rtl_row(right_col, divider, tests_col, buff=0.60, aligned_edge=ORIGIN)
        g.place_in_body(body, header_mob=hdr, gap=0.40)
        _fg = [
                ("pulse", g_plinth, {"base_opacity": 0.65, "amp": 0.25, "freq": 2.0}),
            ]
        cine(
            self,
            p,
            hdr,
            [(right_col, "pop"), (divider, "fade"), (tests_hdr, "rise"), (t1, "rise"), (t2, "rise"), (t3, "rise")],
            fg_motion=_fg,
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
            fg_motion=_fg,
        )
