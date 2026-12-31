"""Chapter 05 (S31–S36) — 2025 fiscal reality check & 'second after oil' audit.

Canonical 2025 CBI official exchange rate ("1,310" IQD/USD) is bound via
`CBI_OFFICIAL_RATE_2025_AR` from `episode_facts.py`.

Studio-grade RTL documentary layouts with concrete 2D/3D visual objects
(Central Bank FX terminal, 3D radial gauge with orbital telemetry, port conversion
console, 24h oil export clock, shipping container stack & gantry crane, 3D customs
gap towers, and animated balance scale), BOLD hero KPIs, 26pt NORMAL secondary copy,
and continuous multi-layered Manim animations throughout every shot.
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
    NORMAL,
    ORIGIN,
    RIGHT,
    UP,
    Arc,
    Circle,
    Circumscribe,
    Dot,
    Flash,
    Group,
    Indicate,
    LaggedStart,
    Line,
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
    shot_bignum,
)
from chapters._helpers import (
    cine_cued_hud as cine,
)
from chapters._helpers import (
    play_pill_rehook as _play_cta_beat,
)
from components import ShotScene
from components.arabic import ar_body_line, ar_numeric_expr
from components.badges import bignum, fit_arabic_text
from components.charts import rtl_bar_track
from components.layout import (
    align_rtl_columns,
    balance_scale,
    divider,
    flow_conduit,
    mark_lint_ignore as _mark_lint_ignore,
    orbital_telemetry_ring as _orbital_telemetry_ring,
    rtl_rail_column,
    scaled_ar_label,
    scaled_bullet_line as _scaled_bullet_line,
    split_columns,
)
from components.shot_helpers import attach_fg_flow_packets, attach_fg_updater
from components.three_d import plinth_3d, radial_gauge_3d, tower_3d
from components.tokens import C, SIZE, ui_color
from components.badges import CORAL, GOLD, SKY, TEAL

CREAM = C.CREAM
_SURFACE_DARK = C.PANEL_DARK
_SURFACE_CARD = C.PANEL_SURFACE


def _ch05_body_takeaway(text: str, accent: str, width: float = 11.10) -> VGroup:
    """Boxless editorial takeaway strip at SIZE.body (26pt Regular via ar_body_line)."""
    lbl = ar_body_line(
        text, size=SIZE.body, color=CREAM, max_width=width - 0.55,
        alignment="RIGHT", strict_single_line=True,
    )
    bar = divider(accent, width=0.07, height=max(0.50, float(lbl.height) + 0.10), orientation="v", style="bar", opacity=0.95)
    row = rtl_row(bar, lbl, buff=0.22)
    rule = divider(accent, width=width, opacity=0.38, stroke_width=1.6)
    return VGroup(rule, row).arrange(DOWN, buff=0.18, aligned_edge=RIGHT)


# ------------------------------------------------------------------ S31



# ---------------------------------------------------------------------------
# Chapter 05 (Budget) Episode-Scoped Visual Builders
# ---------------------------------------------------------------------------

def ch05_attach_sway(scene, mob, max_angle: float = 0.045, freq: float = 1.4, phase: float = 0.0) -> None:
    """Continuous gentle pendulum/balance sway in animate_mode."""
    import math
    from components.shot_helpers import attach_fg_updater

    if not getattr(scene, "animate_mode", False):
        return
    state = {"t": phase, "prev_a": 0.0}

    def _upd(m, dt):
        state["t"] += dt * freq
        a = max_angle * math.sin(state["t"])
        m.rotate(a - state["prev_a"])
        state["prev_a"] = a

    attach_fg_updater(scene, mob, _upd, kind="sway")


def _takeaway_strip(text: str, accent: str, width: float = 11.10, *, size: int = SIZE.body) -> VGroup:
    """Full-width bottom editorial takeaway anchored by a crisp right accent bar (light-weight body)."""
    from components.arabic import ar_body_line
    from components.layout import divider

    lbl = ar_body_line(
        text, size=int(size), color=C.CREAM, max_width=width - 0.55,
        alignment="RIGHT", strict_single_line=True,
    )
    bar = divider(accent, width=0.08, height=max(0.54, float(lbl.height) + 0.12), orientation="v", style="bar", opacity=0.95)
    row = rtl_row(bar, lbl, buff=0.22)
    rule = divider(accent, width=width, opacity=0.38, stroke_width=1.6)
    return VGroup(rule, row).arrange(DOWN, buff=0.18, aligned_edge=RIGHT)


def ch05_build_s35_customs_gap_visual(customs_usd_floor_b: float, savings_m: int, profit_tax_low_m: int):
    """Concrete 3D Customs Port Tower ($1.8B) vs Digital Saving ($150M) & Tax ($84M) plinths
    + proportional RTL bars + boxless 21x chasm metric for S35FarFromSecond."""
    from manim import DOWN, NORMAL, RIGHT, UP, VGroup
    from components.arabic import ar_numeric_expr
    from components.layout import divider, scaled_ar_label
    from components.three_d import plinth_3d, tower_3d
    from components.tokens import ui_color
    from components.badges import CORAL, SKY

    gold_c, teal_c, sky_c, coral_c = ui_color(GOLD, C.BG), ui_color(TEAL, C.BG), ui_color(SKY, C.BG), ui_color(CORAL, C.BG)
    customs_m = int(customs_usd_floor_b * 1000)

    # Concrete 3D proportional fiscal towers on RIGHT
    t_customs = tower_3d(height=2.55, width=0.82, depth=0.40, color=gold_c, fill_opacity=0.95)
    t_saving = tower_3d(height=0.38, width=0.68, depth=0.38, color=teal_c, fill_opacity=0.94)
    t_tax = tower_3d(height=0.26, width=0.68, depth=0.38, color=sky_c, fill_opacity=0.94)
    towers = VGroup(t_tax, t_saving, t_customs).arrange(RIGHT, buff=0.34, aligned_edge=DOWN)
    plinth = plinth_3d(width=3.15, color=gold_c, height=0.14, depth=0.44, fill_opacity=0.84, tilt_deg=None).next_to(towers, DOWN, buff=0.04)

    n_tax = shot_bignum(f"{profit_tax_low_m}M", size=38, color=C.SKY_TINT).scale(0.78).next_to(t_tax, UP, buff=0.08)
    n_sav = shot_bignum(f"{savings_m}M", size=38, color=C.TEAL_LIGHT).scale(0.78).next_to(t_saving, UP, buff=0.08)
    n_cus = shot_bignum(f"{customs_usd_floor_b:.1f}B", size=38, color=C.GOLD_LIGHT).scale(0.80).next_to(t_customs, UP, buff=0.08)
    gap_badge = rtl_row(
        shot_bignum("21×", size=38, color=coral_c),
        scaled_ar_label("فجوة الكمارك", max_width=2.10, color=C.CREAM, size=26, alignment="RIGHT", weight=NORMAL),
        buff=0.16,
    ).next_to(plinth, DOWN, buff=0.16)
    tower_stage = VGroup(plinth, towers, n_tax, n_sav, n_cus, gap_badge)
    tower_stage.towers = towers
    tower_stage.t_customs = t_customs
    tower_stage.plinth = plinth
    tower_stage.gap_badge = gap_badge

    chart = bar_chart_rtl(
        [
            ("كمارك 2025 (أكثر من)", customs_m, f"{customs_usd_floor_b:.1f} مليار دولار", C.GOLD_LIGHT),
            ("توفير منقول (ليس إيراداً)", savings_m, f"{savings_m} مليون دولار", C.TEAL_LIGHT),
            (f"ضريبة افتراضية (هامش {ar_numeric_expr('10%')})", profit_tax_low_m, f"{profit_tax_low_m} مليون دولار", C.SKY_TINT),
        ],
        max_value=float(customs_m),
        width=7.10,
        bar_height=0.12,
        depth=0.08,
        row_buff=0.30,
        label_size=26,
        value_size=36,
        value_weight="BOLD",
    )
    note = _takeaway_strip("التوفير لا يُجمع مع الضريبة كإيراد جديد", CORAL, width=11.00)
    sep = divider(color=gold_c, height=3.10, orientation="v", stroke_width=2.0, opacity=0.45)
    return tower_stage, sep, chart, note


class S31ExchangeRate1310(ShotScene):
    """Central Bank FX Terminal (1,310 IQD/USD) with animated currency pipeline & sparkline."""

    def construct(self):
        plate_mob = CH05_PLATES.plate(
            "extra-sources/s31-dollar-bundles-pexels-john-guccione.jpg",
            focus=(0.5, 0.45),
            darken=0.70,
            tint=0.36,
            scrims=(("bottom", 0.90, 0.54), ("top", 0.86, 0.48), ("left", 0.82, 0.52), ("right", 0.76, 0.52)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone("سعر بيع المركزي للمصارف", accent=GOLD, title_size=SIZE.main_title)

        bezel = RoundedRectangle(
            corner_radius=0.22, width=6.15, height=4.35,
            fill_color=_SURFACE_DARK, fill_opacity=0.92, stroke_color=GOLD, stroke_width=3.2,
        )
        top_bar = RoundedRectangle(
            corner_radius=0.12, width=5.75, height=0.68,
            fill_color=C.BG, fill_opacity=0.96, stroke_color=GOLD, stroke_width=1.4, stroke_opacity=0.80,
        ).align_to(bezel, UP)
        top_bar.next_to(top_bar.get_center() + DOWN * 0.16, ORIGIN, buff=0)
        live_dot = Dot(radius=0.075, color=TEAL).align_to(top_bar, LEFT)
        live_dot.next_to(live_dot.get_center() + RIGHT * 0.24 + UP * (float(top_bar.get_y()) - float(live_dot.get_y())), ORIGIN, buff=0)
        live_ring = Circle(radius=0.14, stroke_color=TEAL, stroke_width=1.8, stroke_opacity=0.78).next_to(live_dot, ORIGIN, buff=0)
        bar_lbl = ar_title("السعر 2025", size=34, color=C.TEAL, max_width=4.8, alignment="RIGHT", max_lines=1, strict_single_line=True)
        bar_lbl.align_to(top_bar, RIGHT)
        bar_lbl.next_to(bar_lbl.get_center() + LEFT * 0.18 + UP * (float(top_bar.get_y()) - float(bar_lbl.get_y())), ORIGIN, buff=0)

        hero_num = bignum(CBI_OFFICIAL_RATE_2025_AR, size=80, color=GOLD)
        hero_unit = ar_title("دينار لكل دولار", size=36, color=CREAM, max_width=5.4, alignment="RIGHT", max_lines=1, strict_single_line=True)
        ticker_grp = rtl_stack(hero_num, hero_unit, buff=0.14, aligned_edge=RIGHT).next_to(bezel.get_center() + UP * 0.20, ORIGIN, buff=0)

        node_iqd = RoundedRectangle(corner_radius=0.10, width=1.65, height=0.68, fill_color=C.BG, fill_opacity=0.96, stroke_color=GOLD, stroke_width=2.2)
        badge_iqd = VGroup(node_iqd, bignum("IQD", size=38, color=C.GOLD_LIGHT).next_to(node_iqd, ORIGIN, buff=0))
        node_usd = RoundedRectangle(corner_radius=0.10, width=1.65, height=0.68, fill_color=C.TEAL_SURFACE, fill_opacity=0.96, stroke_color=TEAL, stroke_width=2.2)
        badge_usd = VGroup(node_usd, bignum("USD", size=38, color=C.TEAL).next_to(node_usd, ORIGIN, buff=0))

        badge_iqd.next_to(bezel.get_bottom() + UP * 0.56 + RIGHT * 1.90, ORIGIN, buff=0)
        badge_usd.next_to(bezel.get_bottom() + UP * 0.56 + LEFT * 1.90, ORIGIN, buff=0)
        conduit = Line(badge_iqd.get_left() + LEFT * 0.08, badge_usd.get_right() + RIGHT * 0.08, color=GOLD, stroke_width=3.2, stroke_opacity=0.72)
        fx_packets = attach_fg_flow_packets(self, conduit, color=TEAL, count=3, radius=0.065, speed=0.58)

        spark_pts = [
            bezel.get_bottom() + UP * 1.12 + LEFT * 2.55 + RIGHT * (i * 0.64) + UP * (0.04 * math.sin(i * 1.3))
            for i in range(9)
        ]
        sparkline = VGroup(*[Line(spark_pts[i], spark_pts[i + 1], color=TEAL, stroke_width=2.4, stroke_opacity=0.65) for i in range(len(spark_pts) - 1)])
        terminal = VGroup(bezel, top_bar, live_ring, live_dot, bar_lbl, ticker_grp, sparkline, badge_iqd, badge_usd, conduit, fx_packets)

        sec_title = ar_title("أساس الحساب", size=44, color=C.TEAL_TINT, max_width=4.5, alignment="RIGHT", max_lines=1, strict_single_line=True)
        sec_line1 = _scaled_bullet_line("تحويل للدولار", TEAL, max_width=4.5, size=26, weight=NORMAL, fit_via_scale=False)
        sec_line2 = _scaled_bullet_line("مقياس موحّد", GOLD, max_width=4.5, size=26, weight=NORMAL, fit_via_scale=False)
        sec_stack = rtl_stack(sec_title, divider(color=TEAL, width=4.3, opacity=0.5, stroke_width=1.6), sec_line1, sec_line2, buff=0.34, aligned_edge=RIGHT)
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
            [(hdr, "right", "s31.label"), (terminal, "zoom", "s31.hero"), (secondary, "up", "s31.unit")],
            motion=go,
            fg_motion=[
                ("float", terminal, {"amp": 0.032, "freq": 1.3}),
                ("pulse", live_ring, {"base_opacity": 0.55, "amp": 0.35, "freq": 3.0}),
            ],
        )


# ------------------------------------------------------------------ S32


class S32OilShare(ShotScene):
    """Hero 3D RTL radial gauge (88% BOLD) with rotating orbital dial + live twin-column revenue flow."""

    def construct(self):
        plate_mob = CH05_PLATES.plate(
            "oilfield.jpg",
            focus=(0.5, 0.45),
            darken=0.54,
            tint=0.34,
            scrims=(("top", 0.88, 0.50), ("left", 0.88, 0.58), ("right", 0.78, 0.52), ("bottom", 0.90, 0.54)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone("النفط يغطي أغلب الإيرادات", accent=GOLD, title_size=SIZE.main_title)

        oil_gauge = radial_gauge_3d(
            OIL_REVENUE_SHARE_PERCENT / 100.0,
            outer_radius=1.82,
            inner_radius=1.66,
            depth=0.14,
            color=GOLD,
            track_color=TEAL,
            center_label=f"{OIL_REVENUE_SHARE_PERCENT}%",
            subtitle="حصة النفط 2025",
            label_size=62,
            subtitle_size=28,
            value_weight="BOLD",
            tilt_deg=(18.0, 0.0),
        )
        orbit_ring = _mark_lint_ignore(_orbital_telemetry_ring(radius=1.88, color=GOLD, accent=TEAL).next_to(oil_gauge.get_center() + UP * 0.44, ORIGIN, buff=0))
        for _gm in oil_gauge.get_family():
            if type(_gm).__name__ == "ThreeDVMobject":
                _gm.lint_ignore = True
        gauge_unit = VGroup(orbit_ring, oil_gauge)

        sec_hdr = ar_title("إيرادات 2025 بالدينار", size=42, color=GOLD, max_width=6.2, alignment="RIGHT", max_lines=1, strict_single_line=True)

        def _flow_metric(num_txt: str, lbl_txt: str, frac: float, col: str):
            num_m = bignum(num_txt, size=50, color=col, weight="BOLD")
            lbl_m = fit_arabic_text(lbl_txt, max_width=5.10, size=26, color=CREAM, max_lines=1, strict_single_line=True, weight="Regular")
            top = rtl_row(num_m, lbl_m, buff=0.22)
            track = rtl_bar_track(6.10, 0.10, corner_radius=0.05)
            fill = RoundedRectangle(corner_radius=0.05, width=max(0.45, 6.10 * frac), height=0.10, fill_color=col, fill_opacity=0.95, stroke_width=0).align_to(track, RIGHT)
            flow_ln = flow_conduit(fill.get_right() + LEFT * 0.05, fill.get_left() + RIGHT * 0.05, lint_ignore=False)
            pkts = _mark_lint_ignore(attach_fg_flow_packets(self, flow_ln, color=CREAM, count=2, radius=0.045, speed=0.65))
            return VGroup(top, VGroup(track, fill, flow_ln, pkts)).arrange(DOWN, buff=0.14, aligned_edge=RIGHT)

        oil_block = _flow_metric("109", "تريليون · النفط", 0.88, GOLD)
        nonoil_block = _flow_metric(f"{round(NON_OIL_REVENUE_IQD_TRILLIONS)}", "تريليون · غير النفط", 0.12, TEAL)

        breakdown = rtl_stack(sec_hdr, divider(color=GOLD, width=6.10, opacity=0.45, stroke_width=1.6), oil_block, nonoil_block, buff=0.28, aligned_edge=RIGHT)
        left_zone = rtl_row(divider(color=GOLD, width=0.08, height=float(breakdown.height), orientation="v", style="bar", opacity=0.95), breakdown, buff=0.26, aligned_edge=UP)

        split = split_columns(gauge_unit, left_zone, buff=0.56, align_y_target=oil_gauge.ring)
        grid.place_in_body(split, header_mob=hdr, gap=0.16)

        def go(scene):
            scene.play(
                Flash(oil_gauge.get_center(), color=GOLD, line_length=0.22, flash_radius=1.15, run_time=0.65),
                Indicate(left_zone, color=TEAL, scale_factor=1.03, run_time=0.85),
            )

        cine(
            self,
            plate_mob,
            [(hdr, "right", "s32.ring"), (gauge_unit, "grow", "s32.centre"), (left_zone, "up", "s32.leader")],
            motion=go,
            fg_motion=[
                ("spin", orbit_ring, {"rate": 0.35}),
                ("float", oil_gauge, {"amp": 0.03, "freq": 1.4}),
            ],
        )


# ------------------------------------------------------------------ S33


class S33NonOilTotal(ShotScene):
    """Concrete Treasury FX Conversion Instrument (14.977T IQD -> $11.43B at 2025 CBI 1,310)
    + animated full-width RTL share bars with BOLD KPIs and continuous hold motion."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "portcrane.jpg",
            focus=(0.5, 0.42),
            darken=0.60,
            tint=0.34,
            sat=0.76,
            blur=2.6,
            scrims=(("top", 0.86, 0.50), ("right", 0.78, 0.52), ("left", 0.78, 0.52), ("bottom", 0.90, 0.54)),
            glow=(0.5, 0.38, (45, 212, 191), 28),
        )
        grid = rtl_grid()
        hdr = grid.header_zone("غير النفطية: حجم المقارنة", accent=TEAL, title_size=SIZE.main_title)

        iqd_str = f"{NON_OIL_REVENUE_IQD_TRILLIONS:.3f}"
        usd_str = f"{NON_OIL_REVENUE_USD_BILLIONS:.2f}"

        r_bar = divider(color=TEAL, width=0.10, height=1.18, orientation="v", style="bar", opacity=0.96)
        p_val = bignum(iqd_str, size=50, color=C.TEAL_TINT)
        p_unit = ar_body_line("تريليون دينار (2025)", size=26, color=C.TEXT_SOFT, max_width=3.60, alignment="RIGHT", max_lines=1, strict_single_line=True, weight="NORMAL")
        primary_node = rtl_row(r_bar, rtl_stack(p_val, p_unit, buff=0.08, aligned_edge=RIGHT), buff=0.16)

        l_bar = divider(color=GOLD, width=0.10, height=1.18, orientation="v", style="bar", opacity=0.96)
        s_val = bignum(usd_str, size=50, color=C.GOLD_TINT)
        s_unit = ar_body_line("مليار دولار (معادل)", size=26, color=C.TEXT_SOFT, max_width=3.40, alignment="RIGHT", max_lines=1, strict_single_line=True, weight="NORMAL")
        secondary_node = rtl_row(l_bar, rtl_stack(s_val, s_unit, buff=0.08, aligned_edge=RIGHT), buff=0.16)

        from components.tokens import tag_ui_contrast
        rate_box = tag_ui_contrast(
            RoundedRectangle(corner_radius=0.10, width=2.05, height=0.62, fill_color=_SURFACE_CARD, fill_opacity=0.96, stroke_color=GOLD, stroke_width=2.0),
            check_stroke=True,
        )
        rate_badge = VGroup(rate_box, bignum(CBI_OFFICIAL_RATE_2025_AR, size=38, color=C.GOLD_TINT).next_to(rate_box, ORIGIN, buff=0))
        bridge_line = Line(RIGHT * 1.05, LEFT * 1.05, color=GOLD, stroke_width=3.2, stroke_opacity=0.86)
        bridge_grp = VGroup(rate_badge, bridge_line).arrange(DOWN, buff=0.20)

        top_strip = rtl_row(primary_node, bridge_grp, secondary_node, buff=0.22)
        bridge_pkts = attach_fg_flow_packets(self, bridge_line, color=TEAL, count=3, radius=0.055, speed=0.62)
        top_console = VGroup(top_strip, bridge_pkts)
        sep_rule = divider(color=TEAL, width=11.10, opacity=0.35, stroke_width=1.6)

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
            bar_height=0.11,
            depth=0.08,
            row_buff=0.30,
            label_size=26,
            value_weight="BOLD",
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
                LaggedStart(Indicate(primary_node, color=TEAL, scale_factor=1.05), Indicate(secondary_node, color=GOLD, scale_factor=1.05), lag_ratio=0.22, run_time=0.95),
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
                ("pulse", rate_box, {"base_opacity": 0.82, "amp": 0.16, "freq": 2.2}),
            ],
        )


# ------------------------------------------------------------------ S33b


class S33bHalfOilDay(ShotScene):
    """24-Hour Oil Export Clock Dial + honest-scale RTL bars ($228M vs $114M vs $84M) with BOLD KPIs."""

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
        hdr = grid.header_zone("أقل من نصف يوم نفطي", accent=GOLD, title_size=SIZE.main_title)

        dial_bg = Circle(radius=1.08, fill_color=_SURFACE_DARK, fill_opacity=0.92, stroke_color=GOLD, stroke_width=2.0)
        half_arc = Arc(radius=0.88, start_angle=math.pi / 2.0, angle=-math.pi, stroke_color=TEAL, stroke_width=2.4, stroke_opacity=0.88)
        tax_arc = Arc(radius=0.88, start_angle=math.pi / 2.0, angle=-math.pi * (84.0 / 114.0), stroke_color=SKY, stroke_width=2.4, stroke_opacity=0.95)
        ticks = VGroup(
            *[
                Line(
                    [(0.94 if h % 3 == 0 else 0.98) * math.cos(math.pi / 2.0 - h * math.pi / 6.0), (0.94 if h % 3 == 0 else 0.98) * math.sin(math.pi / 2.0 - h * math.pi / 6.0), 0],
                    [1.04 * math.cos(math.pi / 2.0 - h * math.pi / 6.0), 1.04 * math.sin(math.pi / 2.0 - h * math.pi / 6.0), 0],
                    color=GOLD if h % 3 == 0 else CREAM,
                    stroke_width=2.2 if h % 3 == 0 else 1.2,
                )
                for h in range(12)
            ]
        )
        hand = Line([0, 0, 0], [0.64 * math.cos(math.pi / 2.0 - 2.3), 0.64 * math.sin(math.pi / 2.0 - 2.3), 0], color=CORAL, stroke_width=3.4)
        pivot = Dot(radius=0.075, color=GOLD)
        clock_dial = VGroup(dial_bg, half_arc, tax_arc, ticks, hand, pivot)

        chart = bar_chart_rtl(
            [
                ("إيراد يوم نفطي واحد", 228, "228 مليون دولار", GOLD),
                ("نصف يوم نفطي", 114, "114 مليون دولار", TEAL),
                (f"ضريبة أرباح ({ar_numeric_expr('10%')})", PROFIT_TAX_LOW_MILLIONS, f"{PROFIT_TAX_LOW_MILLIONS} مليون دولار", SKY),
            ],
            max_value=228.0,
            width=8.25,
            bar_height=0.11,
            depth=0.08,
            row_buff=0.30,
            label_size=26,
            value_weight="BOLD",
        )
        for _row in chart.rows:
            if getattr(_row, "value_mob", None) is not None:
                _row.value_mob.set_color(CREAM)

        main_row = rtl_row(clock_dial, chart, buff=0.48)
        t_lbl = ar_body_line("أقل من نصف يوم نفطي بالسنة", size=26, color=C.TEXT_SOFT, max_width=10.4, alignment="RIGHT", max_lines=1, strict_single_line=True, weight="NORMAL")
        takeaway = rtl_row(divider(color=CORAL, width=0.055, height=0.52, orientation="v", style="bar", opacity=0.95), t_lbl, buff=0.24)
        body = rtl_stack(main_row, takeaway, buff=0.34, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.22)

        attach_fg_updater(self, hand, lambda m, dt: m.rotate(-0.65 * dt, about_point=pivot.get_center()), kind="spin")

        def go(scene):
            scene.play(
                Flash(clock_dial.get_center(), color=GOLD, line_length=0.20, flash_radius=0.95, run_time=0.60),
                LaggedStart(*[Indicate(r, color=GOLD, scale_factor=1.03) for r in chart.rows], lag_ratio=0.16, run_time=0.90),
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
            fg_motion=[("float", clock_dial, {"amp": 0.03, "freq": 1.5})],
        )
        _play_cta_beat(self, "rehook.ch05_customs_reality", "والكمارك وحدها شكد تطلع؟", word_timestamps=None)


# ------------------------------------------------------------------ S34


class S34CustomsAlone(ShotScene):
    """Port Container Stack & Gantry Crane + 2.4-2.6T IQD (> $1.8B) customs threshold."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "container_lift.jpg",
            crop=(0.025, 0.125, 0.975, 0.925),
            focus=(0.5, 0.5),
            darken=0.50,
            tint=0.36,
            sat=0.58,
            blur=3.6,
            scrims=(("top", 0.84, 0.46), ("bottom", 0.88, 0.52), ("left", 0.65, 0.48), ("right", 0.65, 0.48)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone("الكمارك وحدها العتبة الأولى", accent=GOLD, title_size=SIZE.main_title)

        def _ship_container(w: float, h: float, col: str) -> VGroup:
            body = RoundedRectangle(corner_radius=0.05, width=w, height=h, fill_color=col, fill_opacity=0.88, stroke_color=CREAM, stroke_width=1.8, stroke_opacity=0.65)
            ribs = VGroup(*[Line(body.get_bottom() + RIGHT * (x * w * 0.42) + UP * 0.08, body.get_top() + RIGHT * (x * w * 0.42) + DOWN * 0.08, color=_SURFACE_DARK, stroke_width=2.2, stroke_opacity=0.45) for x in (-0.8, -0.4, 0.0, 0.4, 0.8)])
            return VGroup(body, ribs)

        c_bot1 = _ship_container(1.82, 0.68, C.GOLD_WARM)
        c_bot2 = _ship_container(1.82, 0.68, C.TEAL_DEEP).next_to(c_bot1, LEFT, buff=0.12)
        c_mid = _ship_container(1.82, 0.68, GOLD).next_to(c_bot1, UP, buff=0.06)
        c_lift = _ship_container(1.82, 0.68, TEAL).next_to(c_bot2, UP, buff=0.44)
        quay = Rectangle(width=4.05, height=0.14, fill_color=GOLD, fill_opacity=0.75, stroke_width=0).next_to(VGroup(c_bot1, c_bot2), DOWN, buff=0.04)

        boom_y = c_lift.get_top()[1] + 0.48
        boom = Line([quay.get_left()[0], boom_y, 0], [quay.get_right()[0], boom_y, 0], color=GOLD, stroke_width=2.8)
        trolley = RoundedRectangle(corner_radius=0.04, width=0.52, height=0.15, fill_color=CREAM, fill_opacity=0.92, stroke_width=0).next_to([c_lift.get_x(), boom_y - 0.075, 0], ORIGIN, buff=0)
        cable_l = Line(trolley.get_bottom() + LEFT * 0.14, c_lift.get_top() + LEFT * 0.56, color=CREAM, stroke_width=1.8, stroke_opacity=0.75)
        cable_r = Line(trolley.get_bottom() + RIGHT * 0.14, c_lift.get_top() + RIGHT * 0.56, color=CREAM, stroke_width=1.8, stroke_opacity=0.75)
        lifted_assembly = VGroup(cable_l, cable_r, c_lift)
        crane_scene = VGroup(quay, c_bot1, c_bot2, c_mid, boom, trolley, lifted_assembly)

        iqd_pre = ar_body_line("من", size=26, color=C.TEXT_SOFT, max_width=0.9, alignment="RIGHT", max_lines=1, strict_single_line=True, weight="NORMAL")
        iqd_lo = bignum(f"{CUSTOMS_REVENUE_IQD_LOW_TRILLIONS:.1f}", size=48, color=GOLD)
        iqd_to = ar_body_line("إلى", size=26, color=C.TEXT_SOFT, max_width=0.9, alignment="RIGHT", max_lines=1, strict_single_line=True, weight="NORMAL")
        iqd_hi = bignum(f"{CUSTOMS_REVENUE_IQD_HIGH_TRILLIONS:.1f}", size=48, color=GOLD)
        iqd_unit = ar_body_line("تريليون دينار", size=26, color=CREAM, max_width=2.8, alignment="RIGHT", max_lines=1, strict_single_line=True, weight="NORMAL")
        iqd_row = rtl_row(iqd_pre, iqd_lo, iqd_to, iqd_hi, iqd_unit, buff=0.12)

        usd_pre = ar_body_line("أكثر من", size=26, color=C.TEXT_SOFT, max_width=1.9, alignment="RIGHT", max_lines=1, strict_single_line=True, weight="NORMAL")
        usd_num = bignum(f"{CUSTOMS_REVENUE_USD_FLOOR_BILLIONS:.1f}", size=50, color=TEAL)
        usd_unit = ar_body_line("مليار دولار", size=26, color=C.TEXT_SOFT, max_width=3.2, alignment="RIGHT", max_lines=1, strict_single_line=True, weight="NORMAL")
        usd_row = rtl_row(usd_pre, usd_num, usd_unit, buff=0.16)

        metrics_stack = rtl_stack(iqd_row, divider(color=GOLD, width=5.8, opacity=0.45, stroke_width=1.6), usd_row, buff=0.34, aligned_edge=RIGHT)
        metrics_col = rtl_row(divider(color=GOLD, width=0.10, height=float(metrics_stack.height), orientation="v", style="bar", opacity=0.95), metrics_stack, buff=0.28, aligned_edge=UP)

        main_split = rtl_row(crane_scene, metrics_col, buff=0.44)
        threshold_note = _ch05_body_takeaway("العتبة الأولى التي يجب تجاوزها بعد النفط", GOLD, width=11.10)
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
                ("pulse", trolley, {"base_opacity": 0.85, "amp": 0.14, "freq": 2.2}),
            ],
        )


# ------------------------------------------------------------------ S35


class S35FarFromSecond(ShotScene):
    """Concrete 3D Customs Port Tower ($1.8B) vs Digital Saving ($150M) & Tax ($84M) plinths
    + proportional RTL bars + boxless 21x chasm metric with >= 3 continuous motion layers."""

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
        hdr = grid.header_zone("الفجوة عن عتبة الكمارك", accent=GOLD, title_size=SIZE.main_title)
        gold_c, teal_c, sky_c, coral_c = ui_color(GOLD, C.BG), ui_color(TEAL, C.BG), ui_color(SKY, C.BG), ui_color(CORAL, C.BG)

        t_customs = tower_3d(height=2.55, width=0.82, depth=0.40, color=gold_c, fill_opacity=0.95, tilt_deg=(16, -20))
        t_saving = tower_3d(height=0.38, width=0.68, depth=0.38, color=teal_c, fill_opacity=0.94, tilt_deg=(16, -20))
        t_tax = tower_3d(height=0.26, width=0.68, depth=0.38, color=sky_c, fill_opacity=0.94, tilt_deg=(16, -20))
        towers = VGroup(t_tax, t_saving, t_customs).arrange(RIGHT, buff=0.22, aligned_edge=DOWN)
        plinth = plinth_3d(width=3.05, color=gold_c, height=0.14, depth=0.44, fill_opacity=0.84, tilt_deg=(16, -20)).next_to(towers, DOWN, buff=0.04)

        n_tax = scaled_ar_label(f"{PROFIT_TAX_LOW_MILLIONS} مليون", max_width=1.75, color=C.SKY_TINT, size=24, alignment="CENTER", weight="BOLD").next_to(t_tax, UP, buff=0.08).align_to(plinth, LEFT)
        n_sav = scaled_ar_label(f"{REPORTED_SAVINGS_MILLIONS} مليون", max_width=1.75, color=C.TEAL_LIGHT, size=24, alignment="CENTER", weight="BOLD").next_to(n_tax, UP, buff=0.16).align_to(plinth, LEFT)
        n_cus = scaled_ar_label(f"{CUSTOMS_REVENUE_USD_FLOOR_BILLIONS:.1f} مليار", max_width=1.75, color=C.GOLD_LIGHT, size=24, alignment="CENTER", weight="BOLD").next_to(t_customs, UP, buff=0.08).align_to(plinth, RIGHT)
        gap_badge = rtl_row(
            shot_bignum("21×", size=38, color=coral_c),
            scaled_ar_label("فجوة الكمارك", max_width=2.10, color=CREAM, size=SIZE.body, alignment="RIGHT", weight=NORMAL),
            buff=0.16,
        ).next_to(plinth, DOWN, buff=0.16)
        tower_stage = VGroup(plinth, towers, n_tax, n_sav, n_cus, gap_badge)
        tower_stage.towers = towers
        tower_stage.t_customs = t_customs
        tower_stage.plinth = plinth
        tower_stage.gap_badge = gap_badge

        _flat_stage, sep, chart, _flat_note = ch05_build_s35_customs_gap_visual(
            CUSTOMS_REVENUE_USD_FLOOR_BILLIONS,
            REPORTED_SAVINGS_MILLIONS,
            PROFIT_TAX_LOW_MILLIONS,
        )
        note = _ch05_body_takeaway("التوفير لا يُجمع مع الضريبة كإيراد جديد", CORAL, width=11.00)
        top_split = rtl_row(tower_stage, sep, chart, buff=0.24, aligned_edge=ORIGIN)
        body = rtl_stack(top_split, note, buff=0.26, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.22)

        def go(scene):
            scene.play(
                Indicate(tower_stage.t_customs, color=GOLD, scale_factor=1.08, run_time=0.80),
                Indicate(tower_stage.gap_badge, color=CORAL, scale_factor=1.12, run_time=0.80),
                ShowPassingFlash(sep.copy().set_stroke(GOLD, width=4.0), time_width=0.5, run_time=0.80),
            )

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s35.title"),
                (Group(tower_stage.plinth, tower_stage.t_customs, tower_stage[4], sep, chart.rows[0]), "right", "s35.tower"),
                (Group(tower_stage.towers[1], tower_stage[3], chart.rows[1]), "right", "s35.saving"),
                (Group(tower_stage.towers[0], tower_stage[2], tower_stage.gap_badge, chart.rows[2]), "right", "s35.tax"),
                (note, "up", "s35.tower_lab"),
            ],
            motion=go,
            fg_motion=[
                ("float", tower_stage.towers, {"amp": 0.03, "freq": 1.5}),
                ("pulse", tower_stage.plinth, {"base_opacity": 0.82, "amp": 0.14, "freq": 2.0}),
                ("pulse", tower_stage.gap_badge, {"base_opacity": 0.88, "amp": 0.12, "freq": 2.3}),
            ],
        )
        _play_cta_beat(self, "cta.midroll_subscribe", "اشتركوا من هسه للمقارنة", word_timestamps=None)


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
            scrims=(("top", 0.88, 0.50), ("bottom", 0.90, 0.52), ("left", 0.76, 0.52), ("right", 0.76, 0.52)),
            glow=(0.76, 0.42, (240, 180, 41), 32),
            w=3840,
            h=2160,
        )
        grid = rtl_grid()
        hdr = grid.header_zone("عائد مفيد.. لكنه ليس الثاني", accent=GOLD, title_size=SIZE.main_title)

        scale_prop = balance_scale(
            beam_half_width=0.56,
            pillar_height=2.25,
            base_style="trapezoid",
            tilt_dy=0.16,
            pan_radius=0.22,
            pan_drop=0.48,
            left_color=CORAL,
            right_color=TEAL,
            beam_color=GOLD,
            pivot_fill=_SURFACE_DARK,
            pivot_radius=0.15,
            cord_style="single",
            show_dots=True,
        )
        beam_assembly = scale_prop.beam
        fulcrum = scale_prop.pivot

        r_head = ar_title("العائد الضريبي", size=SIZE.subhead, color=CREAM, max_width=4.35, alignment="RIGHT", max_lines=1, strict_single_line=True)
        r_rule = divider(color=TEAL, width=4.15, opacity=0.55, stroke_width=1.6)
        r_b1 = _scaled_bullet_line("عائد مفيد", TEAL, max_width=4.35, size=SIZE.body, weight=NORMAL, fit_via_scale=False)
        r_b2 = _scaled_bullet_line("يحتاج منهجية", TEAL, max_width=4.35, size=SIZE.body, weight=NORMAL, fit_via_scale=False)
        r_stack = rtl_stack(r_head, r_rule, r_b1, r_b2, buff=0.28, aligned_edge=RIGHT)
        r_stack.title_mob, r_stack.rule = r_head, r_rule
        right_col = rtl_rail_column(r_stack, TEAL, rail_width=0.09, buff=0.16, aligned_edge=UP)

        l_head = ar_title("ليس الثاني", size=SIZE.subhead, color=CREAM, max_width=4.45, alignment="RIGHT", max_lines=1, strict_single_line=True)
        l_rule = divider(color=CORAL, width=4.15, opacity=0.55, stroke_width=1.6)
        l_b1 = _scaled_bullet_line("أقل من نصف يوم", CORAL, max_width=4.45, size=SIZE.body, weight=NORMAL, fit_via_scale=False)
        l_b2 = _scaled_bullet_line("بعيد عن الكمارك", CORAL, max_width=4.45, size=SIZE.body, weight=NORMAL, fit_via_scale=False)
        l_stack = rtl_stack(l_head, l_rule, l_b1, l_b2, buff=0.28, aligned_edge=RIGHT)
        l_stack.title_mob, l_stack.rule = l_head, l_rule
        left_col = rtl_rail_column(l_stack, CORAL, rail_width=0.09, buff=0.16, aligned_edge=UP)

        split = rtl_row(right_col, scale_prop, left_col, buff=0.38, aligned_edge=UP)
        align_rtl_columns([right_col, left_col])
        scale_prop.match_y(right_col)
        verdict = _ch05_body_takeaway("هل تحتاج هذه النتيجة وزارة مستقلة؟", GOLD, width=11.10)
        body = rtl_stack(split, verdict, buff=0.30, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.20)

        ch05_attach_sway(self, beam_assembly, max_angle=0.06, freq=1.6)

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
                (left_col, "up", "s36.second"),
                (verdict, "up", "s36.which_law"),
            ],
            motion=go,
            fg_motion=[
                ("float", scale_prop, {"amp": 0.03, "freq": 1.4}),
                ("pulse", fulcrum, {"base_opacity": 0.85, "amp": 0.15, "freq": 2.2}),
            ],
        )


__all__ = [
    "S31ExchangeRate1310",
    "S32OilShare",
    "S33NonOilTotal",
    "S33bHalfOilDay",
    "S34CustomsAlone",
    "S35FarFromSecond",
    "S36WhyMinistry",
]
