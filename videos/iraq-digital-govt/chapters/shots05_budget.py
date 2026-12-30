"""Chapter 05 (S31–S36) — 2025 fiscal reality check & 'second after oil' audit.

Canonical 2025 CBI official exchange rate ("1,310" IQD/USD) is bound via
`CBI_OFFICIAL_RATE_2025_AR` from `episode_facts.py`.

Studio-grade RTL documentary layouts with concrete, subject-matched visual objects
(Central Bank FX terminal, 3D radial gauge with orbital telemetry, port conversion
console, 24h oil export clock, 3D shipping container stack & gantry crane, fiscal
gap caliper, and animated balance scale) plus continuous multi-layered Manim
animations throughout every shot.
"""
from __future__ import annotations

import math

from episode_facts import (
    CBI_OFFICIAL_RATE_2025_AR,
    CUSTOMS_REVENUE_IQD_HIGH_TRILLIONS,
    CUSTOMS_REVENUE_IQD_LOW_TRILLIONS,
    CUSTOMS_REVENUE_USD_FLOOR_BILLIONS,
    IMPOSSIBLE_TAX_CEILING_MILLIONS,
    NON_OIL_REVENUE_IQD_TRILLIONS,
    NON_OIL_REVENUE_USD_BILLIONS,
    OIL_REVENUE_SHARE_PERCENT,
    PROFIT_TAX_LOW_MILLIONS,
    REPORTED_SAVINGS_MILLIONS,
)
from manim import (
    DOWN,
    LEFT,
    ORIGIN,
    RIGHT,
    UP,
    Arc,
    Circle,
    Circumscribe,
    DashedLine,
    Dot,
    Flash,
    Group,
    Indicate,
    LaggedStart,
    Line,
    Polygon,
    Rectangle,
    RoundedRectangle,
    ShowPassingFlash,
    VGroup,
    Wiggle,
)

from chapters._helpers import (
    CH05_PLATES,
    ar_title,
    bar_chart_rtl,
    rtl_grid,
    rtl_row,
    rtl_stack,
)
from chapters._helpers import (
    cine_cued_hud as cine,
)
from chapters._helpers import (
    play_pill_rehook as _play_cta_beat,
)
from components import ShotScene
from components.arabic import ar_numeric_expr
from components.badges import bignum, fit_arabic_text
from components.layout import (
    bullet_line as _bullet_line,
    divider,
    orbital_telemetry_ring as _orbital_telemetry_ring,
    split_columns,
    takeaway_strip as _takeaway_strip,
)
from components.shot_helpers import attach_fg_flow_packets, attach_fg_updater
from components.three_d import radial_gauge_3d
from components.tokens import C
from pipeline.common import CORAL, GOLD, SKY, TEAL

CREAM = C.CREAM
_SURFACE_DARK = "#170C33"
_SURFACE_CARD = "#211245"


def _attach_sway(scene, mob, max_angle: float = 0.045, freq: float = 1.4, phase: float = 0.0) -> None:
    """Continuous gentle pendulum/balance sway in animate_mode."""
    if not getattr(scene, "animate_mode", False):
        return
    state = {"t": phase, "prev_a": 0.0}

    def _upd(m, dt):
        state["t"] += dt * freq
        a = max_angle * math.sin(state["t"])
        m.rotate(a - state["prev_a"])
        state["prev_a"] = a

    attach_fg_updater(scene, mob, _upd, kind="sway")




# ------------------------------------------------------------------ S31


class S31ExchangeRate1310(ShotScene):
    """Central Bank FX Terminal (1,310 IQD/USD) with animated currency pipeline & sparkline."""

    def construct(self):
        plate_mob = CH05_PLATES.plate(
            "extra-sources/s31-dollar-bundles-pexels-john-guccione.jpg",
            focus=(0.5, 0.45),
            darken=0.70,
            tint=0.36,
            scrims=(
                ("bottom", 0.90, 0.54),
                ("top", 0.86, 0.48),
                ("left", 0.82, 0.52),
                ("right", 0.76, 0.52),
            ),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "سعر بيع المركزي للمصارف",
            accent=GOLD,
            title_size=48,
        )

        # Concrete Visual Object on RIGHT: Central Bank Digital FX Terminal
        bezel = RoundedRectangle(
            corner_radius=0.22,
            width=6.15,
            height=4.35,
            fill_color=_SURFACE_DARK,
            fill_opacity=0.92,
            stroke_color=GOLD,
            stroke_width=3.2,
        )
        top_bar = RoundedRectangle(
            corner_radius=0.12,
            width=5.75,
            height=0.68,
            fill_color="#12002B",
            fill_opacity=0.96,
            stroke_color=GOLD,
            stroke_width=1.4,
            stroke_opacity=0.45,
        ).align_to(bezel, UP)
        top_bar.next_to(top_bar.get_center() + DOWN * 0.16, ORIGIN, buff=0)
        live_dot = Dot(radius=0.075, color=TEAL).align_to(top_bar, LEFT)
        live_dot.next_to(live_dot.get_center() + RIGHT * 0.24 + UP * (float(top_bar.get_y()) - float(live_dot.get_y())), ORIGIN, buff=0)
        live_ring = Circle(radius=0.14, stroke_color=TEAL, stroke_width=1.8, stroke_opacity=0.55).next_to(live_dot, ORIGIN, buff=0)
        bar_lbl = ar_title("السعر 2025", size=38, color="#5EEAD4", max_width=4.8, alignment="RIGHT", max_lines=1, strict_single_line=True)
        bar_lbl.align_to(top_bar, RIGHT)
        bar_lbl.next_to(bar_lbl.get_center() + LEFT * 0.18 + UP * (float(top_bar.get_y()) - float(bar_lbl.get_y())), ORIGIN, buff=0)

        # Hero digital ticker inside terminal
        hero_num = bignum(CBI_OFFICIAL_RATE_2025_AR, size=80, color=GOLD)
        hero_unit = ar_title(
            "دينار لكل دولار",
            size=40,
            color=CREAM,
            max_width=5.4,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        ticker_grp = rtl_stack(hero_num, hero_unit, buff=0.14, aligned_edge=RIGHT)
        ticker_grp.next_to(bezel.get_center() + UP * 0.20, ORIGIN, buff=0)

        # Animated FX conversion conduit inside lower terminal (IQD -> USD)
        node_iqd = RoundedRectangle(
            corner_radius=0.10, width=1.65, height=0.68,
            fill_color="#12002B", fill_opacity=0.96, stroke_color=GOLD, stroke_width=2.2,
        )
        lbl_iqd = bignum("IQD", size=38, color="#FDE047").next_to(node_iqd, ORIGIN, buff=0)
        badge_iqd = VGroup(node_iqd, lbl_iqd)

        node_usd = RoundedRectangle(
            corner_radius=0.10, width=1.65, height=0.68,
            fill_color="#0A1F24", fill_opacity=0.96, stroke_color=TEAL, stroke_width=2.2,
        )
        lbl_usd = bignum("USD", size=38, color="#5EEAD4").next_to(node_usd, ORIGIN, buff=0)
        badge_usd = VGroup(node_usd, lbl_usd)

        badge_iqd.next_to(bezel.get_bottom() + UP * 0.56 + RIGHT * 1.90, ORIGIN, buff=0)
        badge_usd.next_to(bezel.get_bottom() + UP * 0.56 + LEFT * 1.90, ORIGIN, buff=0)
        conduit = Line(badge_iqd.get_left() + LEFT * 0.08, badge_usd.get_right() + RIGHT * 0.08, color=GOLD, stroke_width=3.2, stroke_opacity=0.72)
        fx_packets = attach_fg_flow_packets(self, conduit, color=TEAL, count=3, radius=0.065, speed=0.58)

        # Subtle stable-rate sparkline above conduit
        spark_pts = [
            bezel.get_bottom() + UP * 1.12 + LEFT * 2.55 + RIGHT * (i * 0.64) + UP * (0.04 * math.sin(i * 1.3))
            for i in range(9)
        ]
        sparkline = VGroup(*[
            Line(spark_pts[i], spark_pts[i + 1], color=TEAL, stroke_width=2.4, stroke_opacity=0.65)
            for i in range(len(spark_pts) - 1)
        ])

        terminal = VGroup(bezel, top_bar, live_dot, live_ring, bar_lbl, ticker_grp, sparkline, badge_iqd, badge_usd, conduit, fx_packets)

        # Secondary context on LEFT (smaller, single-line statements)
        sec_title = ar_title(
            "أساس الحساب",
            size=44,
            color="#CCFBF1",
            max_width=4.5,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        sec_line1 = _bullet_line("تحويل للدولار", TEAL, max_width=4.5, size=38)
        sec_line2 = _bullet_line("مقياس موحّد", GOLD, max_width=4.5, size=38)
        sec_stack = rtl_stack(sec_title, divider(color=TEAL, width=4.1, opacity=0.5, stroke_width=1.6), sec_line1, sec_line2, buff=0.34, aligned_edge=RIGHT)
        secondary = rtl_row(divider(color=TEAL, width=0.09, height=float(sec_stack.height), orientation="v", style="bar", opacity=0.95), sec_stack, buff=0.24, aligned_edge=UP)

        split = rtl_row(terminal, secondary, buff=0.38)
        grid.place_in_body(split, header_mob=hdr, gap=0.20)

        def go(scene):
            scene.play(
                Indicate(terminal, color=GOLD, scale_factor=1.04, run_time=0.85),
                Flash(live_ring.get_center(), color=TEAL, line_length=0.16, flash_radius=0.22, run_time=0.55),
            )

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s31.label"),
                (terminal, "zoom", "s31.hero"),
                (secondary, "up", "s31.unit"),
            ],
            motion=go,
            fg_motion=[
                ("float", terminal, {"amp": 0.032, "freq": 1.3}),
                ("pulse", live_ring, {"base_op": 0.55, "amp": 0.35, "freq": 3.0}),
            ],
        )


# ------------------------------------------------------------------ S32


class S32OilShare(ShotScene):
    """Hero 3D RTL radial gauge (88%) with rotating orbital dial + live twin-column revenue flow."""

    def construct(self):
        plate_mob = CH05_PLATES.plate(
            "oilfield.jpg",
            focus=(0.5, 0.45),
            darken=0.54,
            tint=0.34,
            scrims=(
                ("top", 0.88, 0.50),
                ("left", 0.88, 0.58),
                ("right", 0.78, 0.52),
                ("bottom", 0.90, 0.54),
            ),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "النفط يغطي أغلب الإيرادات",
            accent=GOLD,
            title_size=48,
        )

        # Primary RIGHT: 3D radial gauge + rotating orbital telemetry ring
        oil_gauge = radial_gauge_3d(
            OIL_REVENUE_SHARE_PERCENT / 100.0,
            outer_radius=1.78,
            inner_radius=1.62,
            depth=0.14,
            color=GOLD,
            track_color=TEAL,
            center_label=f"{OIL_REVENUE_SHARE_PERCENT}%",
            subtitle="حصة النفط 2025",
            label_size=62,
            subtitle_size=38,
            value_weight="NORMAL",
            tilt_deg=(18.0, 0.0),
        )
        orbit_ring = _orbital_telemetry_ring(radius=1.84, color=GOLD, accent=TEAL).next_to(oil_gauge.get_center() + UP * 0.44, ORIGIN, buff=0)
        gauge_unit = VGroup(orbit_ring, oil_gauge)

        # Secondary LEFT: Proportional live fuel-level bars (109T vs 15T)
        sec_hdr = ar_title(
            "إيرادات 2025 بالدينار",
            size=42,
            color=GOLD,
            max_width=5.8,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )

        def _flow_metric(num_txt: str, lbl_txt: str, frac: float, col: str) -> tuple[VGroup, Line]:
            num_m = bignum(num_txt, size=50, color=col, weight="NORMAL")
            lbl_m = fit_arabic_text(lbl_txt, max_width=4.95, size=38, color=CREAM, max_lines=1, strict_single_line=True, weight="Regular")
            top = rtl_row(num_m, lbl_m, buff=0.22)
            track = RoundedRectangle(corner_radius=0.05, width=5.6, height=0.09, fill_color="#2A1C4E", fill_opacity=0.88, stroke_width=0)
            fill = RoundedRectangle(corner_radius=0.05, width=max(0.45, 5.6 * frac), height=0.09, fill_color=col, fill_opacity=0.95, stroke_width=0)
            fill.align_to(track, RIGHT)
            flow_ln = Line(fill.get_right() + LEFT * 0.05, fill.get_left() + RIGHT * 0.05, stroke_opacity=0)
            pkts = attach_fg_flow_packets(self, flow_ln, color=CREAM, count=2, radius=0.045, speed=0.65)
            bar_grp = VGroup(track, fill, flow_ln, pkts)
            return VGroup(top, bar_grp).arrange(DOWN, buff=0.14, aligned_edge=RIGHT), flow_ln

        oil_block, _ = _flow_metric("109", "تريليون · النفط", 0.88, GOLD)
        nonoil_block, _ = _flow_metric(f"{round(NON_OIL_REVENUE_IQD_TRILLIONS)}", "تريليون · غير النفط", 0.12, TEAL)

        breakdown = rtl_stack(sec_hdr, divider(color=GOLD, width=5.6, opacity=0.42, stroke_width=1.6), oil_block, nonoil_block, buff=0.28, aligned_edge=RIGHT)
        left_zone = rtl_row(divider(color=GOLD, width=0.08, height=float(breakdown.height), orientation="v", style="bar", opacity=0.95), breakdown, buff=0.26, aligned_edge=UP)

        split = split_columns(gauge_unit, left_zone, buff=0.52, align_y_target=oil_gauge.ring)
        grid.place_in_body(split, header_mob=hdr, gap=0.16)

        def go(scene):
            scene.play(
                Flash(oil_gauge.get_center(), color=GOLD, line_length=0.22, flash_radius=1.15, run_time=0.65),
                Indicate(left_zone, color=TEAL, scale_factor=1.03, run_time=0.85),
            )

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s32.ring"),
                (gauge_unit, "grow", "s32.centre"),
                (left_zone, "up", "s32.leader"),
            ],
            motion=go,
            fg_motion=[
                ("spin", orbit_ring, {"rate": 0.35}),
                ("float", oil_gauge, {"amp": 0.03, "freq": 1.4}),
            ],
        )


# ------------------------------------------------------------------ S33


class S33NonOilTotal(ShotScene):
    """Concrete Treasury FX Conversion Instrument (14.977T IQD -> $11.43B at 2025 CBI 1,310)
    + animated full-width RTL share bars with continuous hold motion."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "portcrane.jpg",
            focus=(0.5, 0.42),
            darken=0.60,
            tint=0.34,
            sat=0.76,
            blur=2.6,
            scrims=(
                ("top", 0.86, 0.50),
                ("right", 0.78, 0.52),
                ("left", 0.78, 0.52),
                ("bottom", 0.90, 0.54),
            ),
            glow=(0.5, 0.38, (45, 212, 191), 28),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الإيرادات غير النفطية والمقارنة",
            accent=TEAL,
            title_size=48,
        )

        # Concrete Visual Object: Dual-Node Treasury Conversion Instrument (14.977T IQD -> $11.43B USD)
        iqd_str = f"{NON_OIL_REVENUE_IQD_TRILLIONS:.3f}"
        usd_str = f"{NON_OIL_REVENUE_USD_BILLIONS:.2f}"

        r_bar = Rectangle(width=0.10, height=1.18, fill_color=TEAL, fill_opacity=0.96, stroke_width=0)
        p_val = bignum(iqd_str, size=50, color="#8EF2E3")
        p_unit = ar_title(
            "تريليون دينار (2025)",
            size=28,
            color=C.TEXT_SOFT,
            max_width=3.60,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
            weight="NORMAL",
        )
        p_stack = rtl_stack(p_val, p_unit, buff=0.08, aligned_edge=RIGHT)
        primary_node = rtl_row(r_bar, p_stack, buff=0.16)

        l_bar = Rectangle(width=0.10, height=1.18, fill_color=GOLD, fill_opacity=0.96, stroke_width=0)
        s_val = bignum(usd_str, size=50, color="#FBE08B")
        s_unit = ar_title(
            "مليار دولار (معادل)",
            size=28,
            color=C.TEXT_SOFT,
            max_width=3.40,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
            weight="NORMAL",
        )
        s_stack = rtl_stack(s_val, s_unit, buff=0.08, aligned_edge=RIGHT)
        secondary_node = rtl_row(l_bar, s_stack, buff=0.16)

        # Central Treasury Rate Converter Conduit showing official 2025 rate (1,310) above live flow line
        rate_box = RoundedRectangle(
            corner_radius=0.10,
            width=2.05,
            height=0.62,
            fill_color=_SURFACE_CARD,
            fill_opacity=0.96,
            stroke_color=GOLD,
            stroke_width=2.0,
        )
        rate_lbl = bignum(CBI_OFFICIAL_RATE_2025_AR, size=38, color="#FBE08B").next_to(rate_box, ORIGIN, buff=0)
        rate_badge = VGroup(rate_box, rate_lbl)
        bridge_line = Line(RIGHT * 1.05, LEFT * 1.05, color=GOLD, stroke_width=3.2, stroke_opacity=0.86)
        bridge_grp = VGroup(rate_badge, bridge_line).arrange(DOWN, buff=0.20)

        top_strip = rtl_row(primary_node, bridge_grp, secondary_node, buff=0.22)
        bridge_pkts = attach_fg_flow_packets(self, bridge_line, color=TEAL, count=3, radius=0.055, speed=0.62)
        top_console = VGroup(top_strip, bridge_pkts)
        sep_rule = divider(color=TEAL, width=11.10, opacity=0.35, stroke_width=1.6)

        # Full-width proportional RTL bars anchored to canonical USD billions
        non_oil_usd_millions = NON_OIL_REVENUE_USD_BILLIONS * 1000.0
        non_oil_pct = round((IMPOSSIBLE_TAX_CEILING_MILLIONS / non_oil_usd_millions) * 100.0, 1)
        oil_pct = round((IMPOSSIBLE_TAX_CEILING_MILLIONS / 83200.0) * 100.0, 1)
        shares_chart = bar_chart_rtl(
            [
                ("فرض المستحيل من غير النفطية", non_oil_pct, f"{round(non_oil_pct)}%", GOLD),
                ("فرض المستحيل من إيراد النفط", oil_pct, f"{round(oil_pct)}%", CORAL),
            ],
            max_value=100.0,
            width=11.10,
            bar_height=0.10,
            depth=0.08,
            row_buff=0.30,
            label_size=28,
            value_weight="NORMAL",
            is_percent=True,
        )
        for _row in shares_chart.rows:
            if getattr(_row, "value_mob", None) is not None:
                _row.value_mob.set_color(CREAM)
        body = rtl_stack(top_console, sep_rule, shares_chart, buff=0.36, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.22)

        def go(scene):
            scene.play(
                ShowPassingFlash(bridge_line.copy().set_stroke(GOLD, width=5.0), time_width=0.45, run_time=0.95),
                LaggedStart(
                    Indicate(primary_node, color=TEAL, scale_factor=1.05),
                    Indicate(secondary_node, color=GOLD, scale_factor=1.05),
                    lag_ratio=0.22,
                    run_time=0.95,
                ),
            )

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s33.year"),
                (primary_node, "zoom", "s33.hero"),
                (VGroup(bridge_grp, bridge_pkts, sep_rule), "create", "s33.approx"),
                (secondary_node, "zoom", "s33.approx"),
                (shares_chart, "up", "s33.customs"),
            ],
            motion=go,
            fg_motion=[
                ("float", rate_badge, {"amp": 0.025, "freq": 1.5}),
                ("pulse", rate_box, {"base_op": 0.82, "amp": 0.16, "freq": 2.2}),
            ],
        )


# ------------------------------------------------------------------ S33b


class S33bHalfOilDay(ShotScene):
    """24-Hour Oil Export Clock Dial + honest-scale RTL bars ($228M vs $114M vs $84M)."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s33b_half_oil_day_export.jpg",
            focus=(0.5, 0.45),
            darken=0.58,
            tint=0.40,
            sat=0.76,
            blur=2.8,
            scrims=(("top", 0.88, 0.52), ("bottom", 0.90, 0.56), ("left", 0.92, 0.62)),
            glow=(0.62, 0.40, (240, 180, 41), 18),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "أقل من نصف يوم نفطي واحد",
            accent=GOLD,
            title_size=52,
        )

        # Concrete Visual Object on RIGHT: 24-Hour Oil Export Clock Dial
        dial_bg = Circle(radius=1.08, fill_color=_SURFACE_DARK, fill_opacity=0.92, stroke_color=GOLD, stroke_width=2.0)
        half_arc = Arc(radius=0.88, start_angle=math.pi / 2.0, angle=-math.pi, stroke_color=TEAL, stroke_width=2.4, stroke_opacity=0.88)
        tax_arc = Arc(radius=0.88, start_angle=math.pi / 2.0, angle=-math.pi * (84.0 / 114.0), stroke_color=SKY, stroke_width=2.4, stroke_opacity=0.95)
        ticks = VGroup()
        for h in range(12):
            ang = math.pi / 2.0 - h * (2.0 * math.pi / 12.0)
            r0 = 0.94 if h % 3 == 0 else 0.98
            ticks.add(
                Line(
                    [r0 * math.cos(ang), r0 * math.sin(ang), 0],
                    [1.04 * math.cos(ang), 1.04 * math.sin(ang), 0],
                    color=GOLD if h % 3 == 0 else CREAM,
                    stroke_width=2.2 if h % 3 == 0 else 1.2,
                )
            )
        hand = Line(
            [0, 0, 0],
            [0.64 * math.cos(math.pi / 2.0 - 2.3), 0.64 * math.sin(math.pi / 2.0 - 2.3), 0],
            color=CORAL,
            stroke_width=3.4,
        )
        pivot = Dot(radius=0.075, color=GOLD)
        clock_dial = VGroup(dial_bg, half_arc, tax_arc, ticks, hand, pivot)

        # Honest-scale RTL bars on LEFT with generous vertical breathing room
        chart = bar_chart_rtl(
            [
                ("إيراد يوم نفطي واحد", 228, "228 مليون دولار", GOLD),
                ("نصف يوم نفطي", 114, "114 مليون دولار", TEAL),
                (
                    f"ضريبة أرباح ({ar_numeric_expr('10%')})",
                    PROFIT_TAX_LOW_MILLIONS,
                    f"{PROFIT_TAX_LOW_MILLIONS} مليون دولار",
                    SKY,
                ),
            ],
            max_value=228.0,
            width=8.25,
            bar_height=0.10,
            depth=0.08,
            row_buff=0.28,
            label_size=38,
            value_weight="NORMAL",
        )
        for _row in chart.rows:
            if getattr(_row, "value_mob", None) is not None:
                _row.value_mob.set_color(CREAM)

        main_row = rtl_row(clock_dial, chart, buff=0.48)
        t_lbl = ar_title(
            "أقل من نصف يوم نفطي بالسنة",
            size=38,
            color=C.TEXT_SOFT,
            max_width=10.4,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        takeaway = rtl_row(divider(color=CORAL, width=0.045, height=0.56, orientation="v", style="bar", opacity=0.95), t_lbl, buff=0.24)
        body = rtl_stack(main_row, takeaway, buff=0.34, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.22)

        attach_fg_updater(
            self,
            hand,
            lambda m, dt: m.rotate(-0.65 * dt, about_point=pivot.get_center()),
            kind="spin",
        )

        def go(scene):
            scene.play(
                Flash(clock_dial.get_center(), color=GOLD, line_length=0.20, flash_radius=0.95, run_time=0.60),
                LaggedStart(
                    *[Indicate(r, color=GOLD, scale_factor=1.03) for r in chart.rows],
                    lag_ratio=0.16,
                    run_time=0.90,
                ),
            )

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s33b.day"),
                (clock_dial, "grow", "s33b.day"),
                (chart.rows[0], "right", "s33b.day"),
                (chart.rows[1], "right", "s33b.half"),
                (chart.rows[2], "right", "s33b.tax"),
                (takeaway, "up", "s33b.half"),
            ],
            motion=go,
            fg_motion=[
                ("float", clock_dial, {"amp": 0.03, "freq": 1.5}),
            ],
        )
        _play_cta_beat(
            self,
            "rehook.ch05_customs_reality",
            "والكمارك وحدها شكد تطلع؟",
            word_timestamps=None,
        )


# ------------------------------------------------------------------ S34


class S34CustomsAlone(ShotScene):
    """3D-styled Port Container Stack & Gantry Crane + 2.4-2.6T IQD (> $1.8B) customs threshold."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "container_lift.jpg",
            crop=(0.025, 0.125, 0.975, 0.925),
            focus=(0.5, 0.5),
            darken=0.50,
            tint=0.36,
            sat=0.58,
            blur=3.6,
            scrims=(
                ("top", 0.84, 0.46),
                ("bottom", 0.88, 0.52),
                ("left", 0.65, 0.48),
                ("right", 0.65, 0.48),
            ),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الكمارك وحدها العتبة الأولى",
            accent=GOLD,
            title_size=52,
        )

        # Concrete Visual Object on RIGHT: Corrugated Shipping Container Stack + Gantry Crane
        def _ship_container(w: float, h: float, col: str) -> VGroup:
            body = RoundedRectangle(
                corner_radius=0.05,
                width=w,
                height=h,
                fill_color=col,
                fill_opacity=0.88,
                stroke_color=CREAM,
                stroke_width=1.8,
                stroke_opacity=0.65,
            )
            ribs = VGroup(
                *[
                    Line(
                        body.get_bottom() + RIGHT * (x * w * 0.42) + UP * 0.08,
                        body.get_top() + RIGHT * (x * w * 0.42) + DOWN * 0.08,
                        color=_SURFACE_DARK,
                        stroke_width=2.2,
                        stroke_opacity=0.45,
                    )
                    for x in (-0.8, -0.4, 0.0, 0.4, 0.8)
                ]
            )
            return VGroup(body, ribs)

        c_bot1 = _ship_container(1.82, 0.68, "#B8861A")
        c_bot2 = _ship_container(1.82, 0.68, "#1A6B6A").next_to(c_bot1, LEFT, buff=0.12)
        c_mid = _ship_container(1.82, 0.68, GOLD).next_to(c_bot1, UP, buff=0.06)
        c_lift = _ship_container(1.82, 0.68, TEAL).next_to(c_bot2, UP, buff=0.44)
        quay = Rectangle(width=4.05, height=0.14, fill_color=GOLD, fill_opacity=0.75, stroke_width=0)
        quay.next_to(VGroup(c_bot1, c_bot2), DOWN, buff=0.04)

        # Crane boom & cables suspending c_lift
        boom_y = c_lift.get_top()[1] + 0.48
        boom = Line([quay.get_left()[0], boom_y, 0], [quay.get_right()[0], boom_y, 0], color=GOLD, stroke_width=2.8)
        trolley = RoundedRectangle(
            corner_radius=0.04, width=0.52, height=0.15, fill_color=CREAM, fill_opacity=0.92, stroke_width=0
        ).next_to([c_lift.get_x(), boom_y - 0.075, 0], ORIGIN, buff=0)
        cable_l = Line(trolley.get_bottom() + LEFT * 0.14, c_lift.get_top() + LEFT * 0.56, color=CREAM, stroke_width=1.8, stroke_opacity=0.75)
        cable_r = Line(trolley.get_bottom() + RIGHT * 0.14, c_lift.get_top() + RIGHT * 0.56, color=CREAM, stroke_width=1.8, stroke_opacity=0.75)
        lifted_assembly = VGroup(cable_l, cable_r, c_lift)
        crane_scene = VGroup(quay, c_bot1, c_bot2, c_mid, boom, trolley, lifted_assembly)

        # Primary + Secondary fiscal readouts on LEFT of crane visual — single-line Arabic KPIs
        iqd_pre = ar_title("من", size=28, color=C.TEXT_SOFT, max_width=0.9, alignment="RIGHT", max_lines=1, strict_single_line=True, weight="NORMAL")
        iqd_lo = bignum(f"{CUSTOMS_REVENUE_IQD_LOW_TRILLIONS:.1f}", size=48, color=GOLD)
        iqd_to = ar_title("إلى", size=28, color=C.TEXT_SOFT, max_width=0.9, alignment="RIGHT", max_lines=1, strict_single_line=True, weight="NORMAL")
        iqd_hi = bignum(f"{CUSTOMS_REVENUE_IQD_HIGH_TRILLIONS:.1f}", size=48, color=GOLD)
        iqd_unit = ar_title(
            "تريليون دينار",
            size=28,
            color=CREAM,
            max_width=2.8,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
            weight="NORMAL",
        )
        iqd_row = rtl_row(iqd_pre, iqd_lo, iqd_to, iqd_hi, iqd_unit, buff=0.12)

        usd_pre = ar_title("أكثر من", size=28, color=C.TEXT_SOFT, max_width=1.9, alignment="RIGHT", max_lines=1, strict_single_line=True, weight="NORMAL")
        usd_num = bignum(f"{CUSTOMS_REVENUE_USD_FLOOR_BILLIONS:.1f}", size=50, color=TEAL)
        usd_unit = ar_title(
            "مليار دولار",
            size=28,
            color=C.TEXT_SOFT,
            max_width=3.2,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
            weight="NORMAL",
        )
        usd_row = rtl_row(usd_pre, usd_num, usd_unit, buff=0.16)

        metrics_stack = rtl_stack(
            iqd_row,
            divider(color=GOLD, width=5.8, opacity=0.45, stroke_width=1.6),
            usd_row,
            buff=0.34,
            aligned_edge=RIGHT,
        )
        metrics_col = rtl_row(divider(color=GOLD, width=0.10, height=float(metrics_stack.height), orientation="v", style="bar", opacity=0.95), metrics_stack, buff=0.28, aligned_edge=UP)

        main_split = rtl_row(crane_scene, metrics_col, buff=0.44)
        threshold_note = _takeaway_strip("العتبة الأولى التي يجب تجاوزها بعد النفط", GOLD, width=11.10)
        body = rtl_stack(main_split, threshold_note, buff=0.36, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.22)

        def go(scene):
            scene.play(
                Wiggle(lifted_assembly, scale_value=1.05, rotation_angle=0.03, n_wiggles=2, run_time=0.95),
                Indicate(metrics_col, color=GOLD, scale_factor=1.04, run_time=0.85),
            )

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s34.cables"),
                (VGroup(quay, c_bot1, c_bot2, c_mid, boom, trolley), "grow", "s34.box"),
                (lifted_assembly, "drop", "s34.box"),
                (metrics_col, "zoom", "s34.approx"),
                (threshold_note, "up", "s34.quay_gold"),
            ],
            motion=go,
            fg_motion=[
                ("float", lifted_assembly, {"amp": 0.055, "freq": 1.6}),
            ],
        )


# ------------------------------------------------------------------ S35


class S35FarFromSecond(ShotScene):
    """Honest-scale full-width RTL bars + animated Fiscal Gap Caliper ($1.8B vs $150M vs $84M)."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s35_digital_vs_oil_gap.jpg",
            focus=(0.5, 0.45),
            darken=0.28,
            tint=0.42,
            sat=0.58,
            blur=3.2,
            scrims=(("top", 0.88, 0.48), ("bottom", 0.92, 0.52), ("left", 0.88, 0.45)),
            glow=(0.72, 0.35, (240, 180, 41), 20),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الفجوة عن عتبة الكمارك",
            accent=GOLD,
            title_size=48,
        )

        customs_m = int(CUSTOMS_REVENUE_USD_FLOOR_BILLIONS * 1000)
        chart = bar_chart_rtl(
            [
                ("كمارك 2025 (أكثر من)", customs_m, f"{CUSTOMS_REVENUE_USD_FLOOR_BILLIONS:.1f} مليار دولار", C.GOLD_LIGHT),
                ("توفير منقول (ليس إيراداً)", REPORTED_SAVINGS_MILLIONS, f"{REPORTED_SAVINGS_MILLIONS} مليون دولار", C.TEAL_LIGHT),
                (
                    f"ضريبة افتراضية (هامش {ar_numeric_expr('10%')})",
                    PROFIT_TAX_LOW_MILLIONS,
                    f"{PROFIT_TAX_LOW_MILLIONS} مليون دولار",
                    "#B8E6FF",
                ),
            ],
            max_value=float(customs_m),
            width=11.10,
            bar_height=0.10,
            depth=0.08,
            row_buff=0.16,
            label_size=34,
            value_weight="NORMAL",
        )

        # Concrete Visual Object: Boxless Animated Fiscal Gap Caliper measuring the 21x chasm
        caliper_y = float(chart.get_bottom()[1]) - 0.34
        cal_left = float(chart.get_left()[0]) + 0.10
        cal_right = float(chart.get_right()[0]) - 0.60
        mid_x = (cal_left + cal_right) / 2.0
        cal_line_l = DashedLine([cal_left, caliper_y, 0], [mid_x - 1.15, caliper_y, 0], color=CORAL, stroke_width=2.8, dash_length=0.16)
        cal_line_r = DashedLine([mid_x + 1.15, caliper_y, 0], [cal_right, caliper_y, 0], color=CORAL, stroke_width=2.8, dash_length=0.16)
        cal_path_l = Line([cal_left, caliper_y, 0], [mid_x - 1.20, caliper_y, 0], stroke_opacity=0)
        cal_path_r = Line([cal_right, caliper_y, 0], [mid_x + 1.20, caliper_y, 0], stroke_opacity=0)
        jaw_l = Dot([cal_left, caliper_y, 0], radius=0.095, color=GOLD)
        jaw_r = Dot([cal_right, caliper_y, 0], radius=0.095, color=SKY)
        tick_l = Line([cal_left, caliper_y - 0.14, 0], [cal_left, caliper_y + 0.14, 0], color=GOLD, stroke_width=3.2)
        tick_r = Line([cal_right, caliper_y - 0.14, 0], [cal_right, caliper_y + 0.14, 0], color=SKY, stroke_width=3.2)
        gap_lbl = bignum("21×", size=44, color=CORAL).next_to([mid_x, caliper_y, 0], ORIGIN, buff=0)
        pkts_l = attach_fg_flow_packets(self, cal_path_l, color=CORAL, count=2, radius=0.055, speed=0.55)
        pkts_r = attach_fg_flow_packets(self, cal_path_r, color=CORAL, count=2, radius=0.055, speed=0.55)
        caliper = VGroup(cal_line_l, cal_line_r, cal_path_l, cal_path_r, tick_l, tick_r, jaw_l, jaw_r, pkts_l, pkts_r, gap_lbl)

        note = _takeaway_strip("التوفير لا يُجمع مع الضريبة كإيراد جديد", CORAL, width=11.10)
        body = rtl_stack(Group(chart, caliper), note, buff=0.10, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.30)

        def go(scene):
            scene.play(
                ShowPassingFlash(cal_line_l.copy().set_stroke(GOLD, width=5.0), time_width=0.45, run_time=0.85),
                ShowPassingFlash(cal_line_r.copy().set_stroke(GOLD, width=5.0), time_width=0.45, run_time=0.85),
                Indicate(gap_lbl, color=CORAL, scale_factor=1.14, run_time=0.85),
            )

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s35.title"),
                (chart.rows[0], "right", "s35.tower"),
                (chart.rows[1], "right", "s35.saving"),
                (chart.rows[2], "right", "s35.tax"),
                (caliper, "create", "s35.tax"),
                (note, "up", "s35.tower_lab"),
            ],
            motion=go,
            fg_motion=[
                ("pulse", jaw_l, {"base_op": 0.85, "amp": 0.15, "freq": 2.4}),
                ("pulse", jaw_r, {"base_op": 0.85, "amp": 0.15, "freq": 2.4, "phase": 1.2}),
            ],
        )
        _play_cta_beat(
            self,
            "cta.midroll_subscribe",
            "اشتركوا من هسه للمقارنة",
            word_timestamps=None,
        )


# ------------------------------------------------------------------ S36


class S36WhyMinistry(ShotScene):
    """Animated Fiscal Balance Scale Verdict: useful tax return vs far from second after oil."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s36_why_ministry_born.jpg",
            focus=(0.5, 0.45),
            darken=0.56,
            tint=0.36,
            sat=0.75,
            blur=2.6,
            scrims=(
                ("top", 0.88, 0.50),
                ("bottom", 0.90, 0.52),
                ("left", 0.76, 0.52),
                ("right", 0.76, 0.52),
            ),
            glow=(0.76, 0.42, (240, 180, 41), 32),
            w=3840,
            h=2160,
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "عائد مفيد.. لكنه ليس الثاني",
            accent=GOLD,
            title_size=48,
        )

        # Concrete Visual Object in Center: Animated Institutional Balance Scale
        pillar = Rectangle(width=0.14, height=2.25, fill_color=GOLD, fill_opacity=0.88, stroke_width=0)
        base = Polygon([-0.68, -1.18, 0], [0.68, -1.18, 0], [0.42, -0.96, 0], [-0.42, -0.96, 0], fill_color=GOLD, fill_opacity=0.85, stroke_width=0)
        fulcrum = Circle(radius=0.15, fill_color=_SURFACE_DARK, fill_opacity=1.0, stroke_color=GOLD, stroke_width=3.2).next_to(pillar.get_top(), ORIGIN, buff=0)

        # Tilted beam (heavier on LEFT = "ليس الثاني")
        beam_l = fulcrum.get_center() + LEFT * 0.56 + DOWN * 0.16
        beam_r = fulcrum.get_center() + RIGHT * 0.56 + UP * 0.16
        beam = Line(beam_l, beam_r, color=GOLD, stroke_width=2.6)
        pan_l = VGroup(
            Line(beam_l, beam_l + DOWN * 0.48, color=CORAL, stroke_width=2.0),
            Arc(radius=0.22, start_angle=math.pi, angle=math.pi, stroke_color=CORAL, stroke_width=2.4).next_to(beam_l + DOWN * 0.54, ORIGIN, buff=0),
            Dot(beam_l + DOWN * 0.48, radius=0.085, color=CORAL),
        )
        pan_r = VGroup(
            Line(beam_r, beam_r + DOWN * 0.48, color=TEAL, stroke_width=2.0),
            Arc(radius=0.22, start_angle=math.pi, angle=math.pi, stroke_color=TEAL, stroke_width=2.4).next_to(beam_r + DOWN * 0.54, ORIGIN, buff=0),
            Dot(beam_r + DOWN * 0.48, radius=0.072, color=TEAL),
        )
        beam_assembly = VGroup(beam, pan_l, pan_r)
        scale_prop = VGroup(base, pillar, beam_assembly, fulcrum)

        # Primary RIGHT (TEAL)
        r_head = ar_title("العائد الضريبي", size=40, color=CREAM, max_width=4.05, alignment="RIGHT", max_lines=1, strict_single_line=True)
        r_b1 = _bullet_line("عائد مفيد", TEAL, max_width=4.05, size=38)
        r_b2 = _bullet_line("يحتاج منهجية", TEAL, max_width=4.05, size=38)
        r_stack = rtl_stack(r_head, divider(color=TEAL, width=3.5, opacity=0.5, stroke_width=1.6), r_b1, r_b2, buff=0.26, aligned_edge=RIGHT)
        right_col = rtl_row(divider(color=TEAL, width=0.10, height=float(r_stack.height), orientation="v", style="bar", opacity=0.95), r_stack, buff=0.14, aligned_edge=UP)

        # Secondary LEFT (CORAL)
        l_head = ar_title("ليس الثاني", size=40, color=CREAM, max_width=4.74, alignment="RIGHT", max_lines=1, strict_single_line=True)
        l_b1 = _bullet_line("أقل من نصف يوم", CORAL, max_width=4.74, size=38)
        l_b2 = _bullet_line("بعيد عن الكمارك", CORAL, max_width=4.74, size=38)
        l_stack = rtl_stack(l_head, divider(color=CORAL, width=3.9, opacity=0.5, stroke_width=1.6), l_b1, l_b2, buff=0.26, aligned_edge=RIGHT)
        left_col = rtl_row(divider(color=CORAL, width=0.09, height=float(l_stack.height), orientation="v", style="bar", opacity=0.95), l_stack, buff=0.14, aligned_edge=UP)

        split = rtl_row(right_col, scale_prop, left_col, buff=0.26)
        verdict = _takeaway_strip("هل تحتاج هذه النتيجة وزارة مستقلة؟", GOLD, width=11.10)
        body = rtl_stack(split, verdict, buff=0.30, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.20)

        _attach_sway(self, beam_assembly, max_angle=0.06, freq=1.6)

        def go(scene):
            scene.play(
                Wiggle(scale_prop, scale_value=1.05, rotation_angle=0.04, n_wiggles=2, run_time=0.90),
                Circumscribe(verdict, color=GOLD, fade_out=True, run_time=0.85),
            )

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s36.useful"),
                (scale_prop, "grow", "s36.useful"),
                (right_col, "right", "s36.useful"),
                (left_col, "up", "s36.not_second"),
                (verdict, "up", "s36.not_second"),
            ],
            motion=go,
            fg_motion=[
                ("float", scale_prop, {"amp": 0.03, "freq": 1.4}),
                ("pulse", fulcrum, {"base_op": 0.85, "amp": 0.15, "freq": 2.2}),
            ],
        )
