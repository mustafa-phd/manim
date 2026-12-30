"""Chapter 4 (S21–S29b) — Concrete Visuals & Multi-Layered Animation Rebuild.

Covers Goal 4 (e-commerce volume jump $4.0B -> $5.5B -> $5.6B, IQD unit-error
conversion at 1,510, offshore tax gap, constitutional tax rule, social-media ad
outflow with MP Youssef Al-Kilabi portrait, pass-through cost to citizens,
cash-on-delivery market reality, $150M saving claim with Mustafa Al-Mousawi
portrait, sales vs profit distinction, $84M/$168M tax math, and the $840M
impossible ceiling) using concrete visual diagrams, currency/tax pipelines,
smartphone & law mockups, 3D charts/gauges, and multi-layered Manim animations
on `RTLGrid` (strictly relational layout, >= 38pt typography).
"""
from __future__ import annotations

from functools import partial
from pathlib import Path

from episode_facts import (
    CBI_OFFICIAL_RATE_AR,
    CORPORATE_TAX_RATE_PERCENT,
    DINAR_CONVERSION_USD_AR,
    ECOMMERCE_SALES_AR,
    ECOMMERCE_SALES_BILLIONS,
    IMPOSSIBLE_TAX_CEILING_MILLIONS,
    PROFIT_TAX_HIGH_MILLIONS,
    PROFIT_TAX_LOW_MILLIONS,
    REPORTED_SAVINGS_SHORT_AR,
)
from manim import (
    BOLD,
    DOWN,
    LEFT,
    ORIGIN,
    RIGHT,
    UP,
    Arrow,
    Circle,
    Circumscribe,
    DashedLine,
    Dot,
    Group,
    ImageMobject,
    Indicate,
    LaggedStartMap,
    Line,
    Polygon,
    Prism,
    Rectangle,
    RoundedRectangle,
    ShowPassingFlash,
    VGroup,
)

from chapters._helpers import (
    CH02_PLATES,
    bar_chart_rtl,
    chapter_plate,
    framed_portrait_clean,
    play_pill_rehook as _play_rehook_beat,
    progress_bar_rtl,
    rtl_grid,
    rtl_row,
    rtl_stack,
    shot_bignum,
    smartphone_mockup,
)
from chapters._helpers import (
    show_cued as show,
)
from components import ShotScene
from components.arabic import ar_numeric_expr, ar_title
from components.badges import bignum as _ch04_bignum, icon_text_row, pct_num as _ch04_pct_num, pill
from components.icons import load_brand_icon, load_icon
from components.layout import (
    ar_single_label as _ch04_lbl,
    bullet_line as _bullet_line,
    divider,
    scaled_ar_label as _ch04_scaled_lbl,
    scaled_bullet_line as _scaled_bullet_line,
)
from components.shot_helpers import attach_fg_float, attach_fg_flow_packets, attach_fg_pulse
from components.three_d import bank_card_3d, radial_gauge_3d
from components.tokens import EASE, C, text_color, ui_color
from pipeline.common import CORAL, GOLD, SKY, TEAL

_ch04_plate = partial(chapter_plate, tint=0.30, sat=1.06)


_bullet = partial(_bullet_line, dot_radius=0.075, text_pad=0.34, use_ui_color=True)
_ch04_scaled_bullet = partial(
    _scaled_bullet_line,
    dot_radius=0.06,
    buff=0.16,
    text_pad=0.30,
    use_ui_color=True,
    fit_via_scale=False,
)


# ------------------------------------------------------------------ S21


class S21TradeJump(ShotScene):
    """Three shifting e-commerce volume figures ($4.0B -> $5.5B -> $5.6B)
    with 3D RTL bars + concrete methodology warning strip."""

    def construct(self):
        plate_mob = _ch04_plate(
            "ch05_07/terminal_cranes.jpg",
            darken=0.36,
            tint=0.40,
            focus=(0.5, 0.42),
            blur=4,
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "تقديرات التجارة (مليار دولار)",
            accent=GOLD,
            title_size=48,
        )
        chart = bar_chart_rtl(
            [
                ("تشرين الأول 2026", 4.0, "4.0 مليار", SKY),
                ("4 تشرين الثاني 2026", 5.5, "5.5 مليار", TEAL),
                ("23 تشرين الثاني 2026", ECOMMERCE_SALES_BILLIONS, f"{ECOMMERCE_SALES_BILLIONS:.1f} مليار", GOLD),
            ],
            max_value=6.0,
            width=11.20,
            bar_height=0.10,
            depth=0.08,
            row_buff=0.22,
            label_size=38,
            value_size=44,
            value_weight="NORMAL",
        )
        for _row in chart.rows:
            if getattr(_row, "value_mob", None) is not None:
                _row.value_mob.set_color(C.CREAM)
        gold_c = ui_color(GOLD, C.BG)
        alert_lbl = _ch04_lbl(
            "ثلاثة تقديرات بلا منهجية منشورة",
            max_width=9.45,
            color=C.CREAM,
            size=38,
            alignment="RIGHT",
            weight="NORMAL",
        )
        alert_ico = load_icon(
            "exclamation-triangle-fill",
            pack="bootstrap",
            color=gold_c,
            height=max(0.42, float(alert_lbl.height) * 1.25),
        )
        alert_inner = rtl_row(alert_ico, alert_lbl, buff=0.18)
        alert_pill_w = max(float(alert_inner.width) + 0.64, min(10.4, float(alert_inner.width) + 0.72))
        alert_pill_h = max(0.80, float(alert_inner.height) + 0.24)
        alert_bg = RoundedRectangle(
            corner_radius=alert_pill_h / 2,
            width=alert_pill_w,
            height=alert_pill_h,
            fill_color="#14102C",
            fill_opacity=0.94,
            stroke_color=gold_c,
            stroke_width=1.3,
        )
        alert_pill = VGroup(alert_bg, alert_inner)
        body = rtl_stack(chart, alert_pill, buff=0.26, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.18)
        def _s21_motion(scene):
            attach_fg_pulse(scene, alert_pill[0], base_opacity=0.90, amp=0.08, freq=2.0)
            scene.play(
                Circumscribe(alert_pill, color=ui_color(GOLD, C.BG), fade_out=False),
                Indicate(chart.rows[2], scale_factor=1.04, color=ui_color(GOLD, C.BG)),
                run_time=1.05,
                rate_func=EASE.expressive,
            )

        show(
            self,
            "S21",
            plate_mob,
            hdr,
            [
                ("أربعة", chart.rows[0], "rise"),
                ("خمسة", chart.rows[1], "rise"),
                ("وستمية", Group(chart.rows[2], alert_pill), "pop"),
            ],
            place_head=False,
            head_cue="أربعة",
            fg_motion=_s21_motion,
        )


# ------------------------------------------------------------------ S21b


class S21bDinarConversion(ShotScene):
    """Concrete FX settlement instrument & valid LTR math equation: 5.6B IQD ÷ 1,510 (2026 CBI) = $3.7M USD."""

    def construct(self):
        plate_mob = _ch04_plate(
            "s21b_dinar_exchange_rate.jpg",
            darken=0.46,
            tint=0.34,
            focus=(0.45, 0.45),
            blur=3,
            scrims=(("top", 0.90, 0.46), ("bottom", 0.92, 0.54)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الدينار خطأ وحدة بالنقل",
            accent=CORAL,
            title_size=48,
        )

        coral_c = ui_color(CORAL, C.BG)
        teal_c = ui_color(TEAL, C.BG)
        gold_c = ui_color(GOLD, C.BG)

        def _iqd_banknote_stack() -> VGroup:
            """Layered Iraqi Dinar banknote bundle with security band & medallion."""
            b3 = RoundedRectangle(
                    corner_radius=0.06, width=1.42, height=0.76,
                    fill_color="#2A1228", fill_opacity=0.88, stroke_color=coral_c, stroke_width=1.4, stroke_opacity=0.55,
                )
            b3.next_to(b3.get_center() + (RIGHT * 0.10 + DOWN * 0.08), ORIGIN, buff=0)
            b2 = RoundedRectangle(
                    corner_radius=0.06, width=1.42, height=0.76,
                    fill_color="#351632", fill_opacity=0.92, stroke_color=coral_c, stroke_width=1.6, stroke_opacity=0.75,
                )
            b2.next_to(b2.get_center() + (RIGHT * 0.05 + DOWN * 0.04), ORIGIN, buff=0)
            b1 = RoundedRectangle(
                corner_radius=0.06, width=1.42, height=0.76,
                fill_color=C.SURFACE_DEEP, fill_opacity=0.97, stroke_color="#FFD6DE", stroke_width=2.2,
            )
            band = Rectangle(width=0.22, height=0.74, fill_color=coral_c, fill_opacity=0.78, stroke_width=0)
            medallion = Circle(radius=0.16, stroke_color="#FFD6DE", stroke_width=2.0, fill_color="#351632", fill_opacity=0.95)
            core = Dot(radius=0.055, color="#FFD6DE")
            grp = VGroup(b3, b2, b1, band, medallion, core)
            for m in grp.get_family():
                m.lint_ignore = True
            return grp

        def _cbi_facade() -> VGroup:
            """Architectural Central Bank facade with pediment roof, 4 columns & base."""
            roof = Polygon(
                [-0.78, 0.24, 0.0], [0.0, 0.56, 0.0], [0.78, 0.24, 0.0],
                fill_color="#12313F", fill_opacity=0.95, stroke_color=C.TEAL_LIGHT, stroke_width=2.0,
            )
            entablature = RoundedRectangle(
                corner_radius=0.02, width=1.48, height=0.10,
                fill_color=teal_c, fill_opacity=0.90, stroke_width=0,
            ).next_to([0.0, 0.18, 0.0], ORIGIN, buff=0)
            cols = VGroup(
                *[
                    RoundedRectangle(
                        corner_radius=0.02, width=0.15, height=0.44,
                        fill_color=C.SURFACE_DEEP, fill_opacity=0.96, stroke_color=C.TEAL_LIGHT, stroke_width=1.6,
                    ).next_to([x, -0.09, 0.0], ORIGIN, buff=0)
                    for x in (-0.48, -0.16, 0.16, 0.48)
                ]
            )
            base = RoundedRectangle(
                corner_radius=0.02, width=1.56, height=0.12,
                fill_color=C.TEAL_LIGHT, fill_opacity=0.88, stroke_width=0,
            ).next_to([0.0, -0.36, 0.0], ORIGIN, buff=0)
            grp = VGroup(roof, entablature, cols, base)
            for m in grp.get_family():
                m.lint_ignore = True
            return grp

        def _usd_coin() -> VGroup:
            """Beveled gold USD currency ingot with inner trim and bold dollar glyph."""
            outer = RoundedRectangle(
                corner_radius=0.12, width=1.42, height=0.82,
                fill_color="#2D220A", fill_opacity=0.96, stroke_color=C.GOLD_LIGHT, stroke_width=2.4,
            )
            inner = RoundedRectangle(
                corner_radius=0.08, width=1.22, height=0.62,
                fill_color="#3E2E0D", fill_opacity=0.90, stroke_color=gold_c, stroke_width=1.5,
            )
            sym = shot_bignum("$", size=42, color=C.GOLD_LIGHT)
            grp = VGroup(outer, inner, sym)
            for m in grp.get_family():
                m.lint_ignore = True
            return grp

        def _open_currency_col(
            visual_mob: VGroup,
            hero_str: str,
            unit_str: str,
            *,
            accent: str,
            num_color: str,
            icon_height: float = 0.88,
        ) -> VGroup:
            """Boxless currency column: concrete visual object + sleek hero number + <=2/3 lighter unit + 3D plinth."""
            col = ui_color(accent, C.BG)
            ico = visual_mob.scale_to_fit_height(icon_height)
            hero = _ch04_bignum(hero_str, size=68, color=num_color, weight="NORMAL")
            unit = ar_title(
                unit_str,
                size=28,
                color=text_color(C.TEXT_SOFT, C.BG),
                max_width=3.20,
                alignment="CENTER",
                max_lines=1,
                strict_single_line=True,
                weight="NORMAL",
            )
            content_w = max(float(hero.width), float(unit.width))
            plinth_w = max(1.80, min(2.85, content_w * 0.92))
            plinth = Prism(
                dimensions=[plinth_w, 0.06, 0.12],
                fill_color=col,
                fill_opacity=0.88,
                stroke_width=0,
            )
            plinth.set_shade_in_3d(False)
            col_grp = VGroup(ico, hero, unit, plinth).arrange(DOWN, buff=0.22)
            col_grp.ico = ico
            col_grp.hero = hero
            col_grp.unit = unit
            col_grp.plinth = plinth
            return col_grp

        # Valid LTR mathematical division order: 5.6 مليار دينار ÷ 1,510 سعر المركزي 2026 = 3.7 مليون دولار
        c_iqd = _open_currency_col(
            _iqd_banknote_stack(),
            f"{ECOMMERCE_SALES_BILLIONS:.1f}",
            "مليار دينار",
            accent=CORAL,
            num_color="#FFD6DE",
            icon_height=0.88,
        )
        op_div = _ch04_bignum("÷", size=50, color=C.CREAM, weight="NORMAL")
        c_rate = _open_currency_col(
            _cbi_facade(),
            CBI_OFFICIAL_RATE_AR,
            "سعر المركزي 2026",
            accent=TEAL,
            num_color=C.TEAL_LIGHT,
        )
        op_eq = _ch04_bignum("=", size=50, color=C.CREAM, weight="NORMAL")
        c_usd = _open_currency_col(
            _usd_coin(),
            DINAR_CONVERSION_USD_AR,
            "مليون دولار",
            accent=GOLD,
            num_color=C.GOLD_LIGHT,
        )

        # Strictly LTR mathematical arrangement (never ÷ inside rtl_row)
        pipe = VGroup(c_iqd, op_div, c_rate, op_eq, c_usd).arrange(RIGHT, buff=0.38)
        ico_y = float(c_rate.ico.get_center()[1])
        hero_y = float(c_rate.hero.get_center()[1])
        unit_top_y = float(c_rate.unit.get_top()[1])
        plinth_y = min(
            float(c_iqd.plinth.get_center()[1]),
            float(c_rate.plinth.get_center()[1]),
            float(c_usd.plinth.get_center()[1]),
        )
        for col_grp in (c_iqd, c_rate, c_usd):
            col_grp.ico.next_to(col_grp.ico.get_center() + (UP * (ico_y - float(col_grp.ico.get_center()[1]))), ORIGIN, buff=0)
            col_grp.hero.next_to(col_grp.hero.get_center() + (UP * (hero_y - float(col_grp.hero.get_center()[1]))), ORIGIN, buff=0)
            col_grp.unit.next_to(col_grp.unit.get_center() + (UP * (unit_top_y - float(col_grp.unit.get_top()[1]))), ORIGIN, buff=0)
            col_grp.plinth.next_to(col_grp.plinth.get_center() + (UP * (plinth_y - float(col_grp.plinth.get_center()[1]))), ORIGIN, buff=0)
        op_div.next_to(op_div.get_center() + (UP * (hero_y - float(op_div.get_center()[1]))), ORIGIN, buff=0)
        op_eq.next_to(op_eq.get_center() + (UP * (hero_y - float(op_eq.get_center()[1]))), ORIGIN, buff=0)

        # Concrete FX conversion conduit running left-to-right beneath the 3 plinths (IQD -> CBI 2026 -> USD)
        flow_rail = Arrow(
            [float(c_iqd.get_left()[0]), 0.0, 0.0],
            [float(c_usd.get_right()[0]), 0.0, 0.0],
            buff=0.0,
            color=gold_c,
            stroke_width=1.8,
            stroke_opacity=0.62,
            max_tip_length_to_length_ratio=0.032,
        )
        flow_rail.next_to(pipe, DOWN, buff=0.30)

        # Boxless editorial verdict strip (lighter <= 2/3 secondary typography)
        v_icon = load_icon("exclamation-triangle-fill", pack="bootstrap", color=gold_c, height=0.38)
        v_lbl = ar_title(
            "ثبّتوا العملة قبل حساب الإيرادات",
            size=28,
            color=text_color(C.TEXT_SOFT, C.BG),
            max_width=9.60,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
            weight="NORMAL",
        )
        v_bar = divider(color=gold_c, width=0.045, height=max(0.46, float(v_lbl.height) + 0.08), orientation="v", style="bar")
        verdict = rtl_row(v_bar, v_icon, v_lbl, buff=0.22)

        body = rtl_stack(VGroup(pipe, flow_rail), verdict, buff=0.36, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.32)

        def _s21b_motion(scene):
            attach_fg_float(scene, c_iqd.plinth, amp=0.02, freq=1.6, phase=0.0)
            attach_fg_float(scene, c_rate.plinth, amp=0.02, freq=1.6, phase=1.0)
            attach_fg_float(scene, c_usd.plinth, amp=0.02, freq=1.6, phase=2.0)
            attach_fg_pulse(scene, c_usd.ico, base_opacity=0.88, amp=0.12, freq=2.0, scale_amp=0.04)
            pkts = attach_fg_flow_packets(scene, flow_rail, color=GOLD, count=3, radius=0.055, speed=0.55)
            scene.add(pkts)
            scene.play(
                ShowPassingFlash(flow_rail.copy().set_color(coral_c), time_width=0.5),
                Indicate(op_div, scale_factor=1.22, color=teal_c),
                Indicate(op_eq, scale_factor=1.22, color=gold_c),
                Circumscribe(c_usd.hero, color=gold_c, fade_out=False),
                run_time=1.15,
                rate_func=EASE.expressive,
            )
            return pkts

        show(
            self,
            "S21b",
            plate_mob,
            hdr,
            [
                ("بالدينار", c_iqd, "pop"),
                ("ألف", Group(op_div, c_rate), "rise"),
                ("يساوي", Group(op_eq, c_usd, flow_rail), "pop"),
                ("ثلاثة", verdict, "rise"),
            ],
            place_head=False,
            head_cue="الأرجح",
            fg_motion=_s21b_motion,
        )


# ------------------------------------------------------------------ S22


class S22OutsideTax(ShotScene):
    """Concrete 3D cross-border offshore topology: 3D offshore server racks on RIGHT
    sending live data packets past a bypassed tax gate toward an empty 3D tax meter on LEFT."""

    def construct(self):
        plate_mob = CH02_PLATES.plate(
            "earth_night.jpg",
            darken=0.42,
            tint=0.24,
            focus=(0.52, 0.42),
            sat=1.14,
            scrims=(("bottom", 0.90, 0.52), ("top", 0.88, 0.44)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "تشتغل من خارج البلاد",
            accent=CORAL,
            title_size=48,
        )
        sky_c = ui_color(SKY, C.BG)
        coral_c = ui_color(CORAL, C.BG)
        gold_c = ui_color(GOLD, C.BG)

        # RIGHT (Primary): 3D Offshore Server Rack Assembly
        blades = VGroup()
        for idx in range(3):
            blade_body = Prism(dimensions=[3.45, 0.48, 0.24], fill_color="#11223A", fill_opacity=0.96, stroke_width=0)
            blade_body.set_shade_in_3d(False)
            blade_rim = RoundedRectangle(
                corner_radius=0.08,
                width=3.45,
                height=0.48,
                fill_opacity=0.0,
                stroke_color=sky_c,
                stroke_width=1.5,
            ).align_to(blade_body, ORIGIN)
            leds = VGroup(
                Dot(radius=0.055, color=sky_c),
                Dot(radius=0.055, color=gold_c if idx == 0 else sky_c),
                Dot(radius=0.055, color=ui_color(TEAL, C.BG)),
            ).arrange(RIGHT, buff=0.14)
            leds.align_to(blade_rim, RIGHT).next_to(blade_rim.get_right(), LEFT, buff=0.22)
            vent = RoundedRectangle(
                corner_radius=0.03,
                width=1.45,
                height=0.10,
                fill_color=sky_c,
                fill_opacity=0.45,
                stroke_width=0,
            )
            vent.align_to(blade_rim, LEFT).next_to(blade_rim.get_left(), RIGHT, buff=0.24)
            blades.add(VGroup(blade_body, blade_rim, leds, vent))
        blades.arrange(DOWN, buff=0.14)
        rack_plinth = Prism(dimensions=[3.65, 0.08, 0.18], fill_color=sky_c, fill_opacity=0.75, stroke_width=0)
        rack_plinth.set_shade_in_3d(False)
        rack_plinth.next_to(blades, DOWN, buff=0.06)
        r_title = _ch04_lbl("تشغيل خارجي", max_width=4.05, color=C.CREAM, size=40, alignment="CENTER")
        r_sub = _ch04_lbl("بلا تمثيل محلي", max_width=4.05, color=C.CREAM, size=38, alignment="CENTER", weight="NORMAL")
        r_unit = VGroup(r_title, blades, rack_plinth, r_sub).arrange(DOWN, buff=0.22)

        # CENTER: Bypassed Tax-Gate Shield + Live Data Flow Conduit
        bypass_node = load_icon("shield-fill-exclamation", pack="bootstrap", color=ui_color(CORAL, C.BG), height=0.74)
        a_top = Arrow(ORIGIN, LEFT * 1.65, buff=0.04, color=sky_c, stroke_width=2.2, max_tip_length_to_length_ratio=0.20)
        a_bot = DashedLine(ORIGIN, LEFT * 1.65, color=coral_c, stroke_width=1.8, dash_length=0.12)
        center_bridge = VGroup(a_top, bypass_node, a_bot).arrange(DOWN, buff=0.26)

        # LEFT (Secondary): Empty 3D Zero-Filled Tax Meter (0% collected)
        tax_gauge = radial_gauge_3d(
            0.0,
            outer_radius=1.18,
            inner_radius=1.05,
            depth=0.14,
            center_label="0%",
            subtitle="خارج التحصيل",
            color=CORAL,
            value_weight="NORMAL",
            tilt_deg=(16, 0),
        )
        for _m in tax_gauge.get_family():
            if hasattr(_m, "text"):
                _m.set_color(C.CREAM)
        l_sub = _ch04_lbl("مو معفية قانوناً", max_width=4.05, color=C.CREAM, size=38, alignment="CENTER", weight="NORMAL")
        l_unit = VGroup(tax_gauge, l_sub).arrange(DOWN, buff=0.22)

        row = rtl_row(r_unit, center_bridge, l_unit, buff=0.38)
        grid.place_in_body(row, header_mob=hdr, gap=0.18)

        def _s22_motion(scene):
            attach_fg_float(scene, rack_plinth, amp=0.02, freq=1.5)
            attach_fg_pulse(scene, bypass_node, base_opacity=0.85, amp=0.15, freq=2.2, scale_amp=0.06)
            pkts = attach_fg_flow_packets(scene, a_top, color=GOLD, count=3, radius=0.06, speed=0.70)
            scene.add(pkts)
            scene.play(
                ShowPassingFlash(a_top.copy().set_color(gold_c), time_width=0.6),
                Indicate(bypass_node, scale_factor=1.18, color=coral_c),
                run_time=1.1,
                rate_func=EASE.expressive,
            )
            return pkts

        show(
            self,
            "S22",
            plate_mob,
            hdr,
            [
                ("مراكز", r_unit, "rise"),
                ("خارج", center_bridge, "pop"),
                ("البلاد", l_unit, "pop"),
                ("التحصيل", None, "none"),
            ],
            place_head=False,
            head_cue="عملياتها",
            fg_motion=_s22_motion,
        )


# ------------------------------------------------------------------ S23


class S23AppTaxLaw(ShotScene):
    """Ground-up rebuild: Commanding ~9:19.5 Smartphone App-Tax Mockup (RIGHT) with crisp uncircled
    Arabic ؟ emblem & bottom-anchored nav dock confronting Constitutional Law (LEFT) with bold
    section headings and lighter <= 2/3 single-line bullets inside 10% safe margins."""

    def construct(self):
        plate_mob = _ch04_plate(
            "ch08_10/phone_blank.jpg",
            darken=0.46,
            tint=0.32,
            crop=(0.02, 0.16, 0.894, 0.814),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "لا ضريبة ولا رسم إلا بقانون",
            accent=CORAL,
            title_size=48,
        )
        gold_c = ui_color(GOLD, C.BG)
        coral_c = ui_color(CORAL, C.BG)

        # RIGHT (Primary): Boxless RTL ministry claims leading before commanding ~9:19.5 smartphone with Arabic ؟ emblem & bottom-anchored dock
        r_phone = smartphone_mockup(
            width=2.24,
            height=4.84,
            accent=GOLD,
            status_color=GOLD,
            title_text=None,
            sub_text=None,
            emblem_text="؟",
            show_scan_arc=False,
            show_qr=False,
            show_chip=False,
            show_bars=False,
            show_app_grid=True,
            app_icons=(
                ("cart-fill", GOLD),
                ("credit-card-2-front-fill", TEAL),
                ("receipt-cutoff", CORAL),
                ("bank2", C.SKY_LIGHT),
                ("wallet2", GOLD),
                ("megaphone-fill", CORAL),
            ),
            show_dock=True,
            show_status_chrome=True,
        )
        r_icon = load_icon("building-fill", pack="bootstrap", color=gold_c, height=0.44)
        r_head = _ch04_lbl("توجّه الوزارة", max_width=2.95, color=C.GOLD_LIGHT, size=42, alignment="RIGHT", weight="BOLD")
        r_hdr_row = rtl_row(r_icon, r_head, buff=0.16)
        r_bar = Line(ORIGIN, LEFT * 2.90, color=gold_c, stroke_width=1.8, stroke_opacity=0.85)
        r_b1 = _ch04_scaled_bullet("ضرائب تطبيقات", GOLD, 3.20, size=27, weight="NORMAL")
        r_b2 = _ch04_scaled_bullet("رسوم عالمية", GOLD, 3.20, size=27, weight="NORMAL")
        r_text = rtl_stack(r_hdr_row, r_bar, r_b1, r_b2, buff=0.30, aligned_edge=RIGHT)
        right_group = rtl_row(r_phone, r_text, buff=0.30, aligned_edge=ORIGIN)

        # CENTER: Full-height split vertical divider with generous breathing room around uncircled stop-shield
        div_top = divider(color=CORAL, height=1.74, orientation="v", stroke_width=1.5, opacity=0.48)
        stop_badge = load_icon("shield-lock-fill", pack="bootstrap", color=coral_c, height=0.62)
        div_bot = divider(color=CORAL, height=1.74, orientation="v", stroke_width=1.5, opacity=0.48)
        center_div = Group(div_top, stop_badge, div_bot).arrange(DOWN, buff=0.28)

        # LEFT (Secondary): Open boxless RTL Constitutional Law column vertically centered
        l_icon = load_icon("book-fill", pack="bootstrap", color=coral_c, height=0.44)
        l_head = _ch04_lbl("نص الدستور", max_width=2.95, color="#FFD6DE", size=42, alignment="RIGHT", weight="BOLD")
        l_hdr_row = rtl_row(l_icon, l_head, buff=0.16)
        l_bar = Line(ORIGIN, LEFT * 2.90, color=coral_c, stroke_width=1.8, stroke_opacity=0.85)
        l_b1 = _ch04_scaled_bullet("بقانون فقط", CORAL, 3.20, size=27, weight="NORMAL")
        l_b2 = _ch04_scaled_bullet("بلا قيمة مضافة", CORAL, 3.20, size=27, weight="NORMAL")
        l_folio = rtl_stack(l_hdr_row, l_bar, l_b1, l_b2, buff=0.30, aligned_edge=RIGHT)

        row = rtl_row(right_group, center_div, l_folio, buff=0.34, aligned_edge=ORIGIN)
        grid.place_in_body(row, header_mob=hdr, gap=0.24)
        def _s23_motion(scene):
            attach_fg_float(scene, r_phone, amp=0.03, freq=1.6)
            attach_fg_pulse(scene, r_phone.bio_ring, base_opacity=0.90, amp=0.10, freq=2.0, scale_amp=0.05)
            attach_fg_pulse(scene, stop_badge, base_opacity=0.88, amp=0.12, freq=2.2, scale_amp=0.05)
            scene.play(
                Indicate(r_phone.bio_ring, scale_factor=1.14, color=gold_c),
                Indicate(stop_badge, scale_factor=1.22, color=coral_c),
                Circumscribe(l_folio, color=coral_c, fade_out=False),
                run_time=1.1,
                rate_func=EASE.expressive,
            )

        show(
            self,
            "S23",
            plate_mob,
            hdr,
            [
                ("ضرائب", right_group, "rise"),
                ("رسوم", center_div, "pop"),
                ("بقانون", l_folio, "pop"),
            ],
            place_head=False,
            head_cue="فرض",
            fg_motion=_s23_motion,
        )


# ------------------------------------------------------------------ S24


class S24SocialAds(ShotScene):
    """Social-media ad outflow visual pipeline + commanding MP Youssef Al-Kilabi 2:3 portrait + Ch04 re-hook."""

    def construct(self):
        plate_mob = _ch04_plate(
            "s24_social_ads_skyline_dusk.jpg",
            darken=0.22,
            tint=0.32,
            focus=(0.50, 0.45),
        )
        grid = rtl_grid()
        coral_c = ui_color(CORAL, C.BG)
        gold_c = ui_color(GOLD, C.BG)

        # Commanding 2:3 official portrait on RIGHT (height=5.40 within 10% safe margins)
        portrait = framed_portrait_clean(
            "يوسف الكلابي",
            width=3.60,
            height=5.40,
            border=GOLD,
            border_width=12,
            focus=(0.50, 0.20),
        )

        # Left editorial column: crisp Main Title (38pt) + wide vertical gap (>=0.62) + smaller secondary block
        info_w = 7.05
        title_mob = _ch04_scaled_lbl(
            "إعلانات السوشال بلا مكاتب",
            max_width=6.80,
            color=C.TEXT,
            size=50,
            alignment="RIGHT",
            weight=BOLD,
        )
        title_bar = Line(ORIGIN, LEFT * 2.40, color=coral_c, stroke_width=2.4, stroke_opacity=0.92)
        title_block = rtl_stack(title_mob, title_bar, buff=0.14, aligned_edge=RIGHT)

        speaker_name = _ch04_scaled_lbl("يوسف الكلابي", max_width=info_w, color=C.CREAM, size=29, alignment="RIGHT")
        speaker_sub = _ch04_scaled_lbl(
            "عضو مجلس النواب — تصريح 7 كانون الأول",
            max_width=info_w,
            color=C.GOLD_LIGHT,
            size=24,
            alignment="RIGHT",
        )
        speaker_block = rtl_stack(speaker_name, speaker_sub, buff=0.12, aligned_edge=RIGHT)

        # Clean concrete 2-node ad-outflow diagram with ultra-HD official brand vector SVGs (NO circle wrappers)
        src_bg = RoundedRectangle(
            corner_radius=0.16,
            width=2.94,
            height=1.60,
            fill_color="#161230",
            fill_opacity=0.95,
            stroke_color=gold_c,
            stroke_width=1.8,
        )
        brand_logos = VGroup(
            load_brand_icon("facebook-f", "#4A9BFF", height=0.38, bg="#161230"),
            load_brand_icon("instagram", "#FF6B9D", height=0.38, bg="#161230"),
            load_brand_icon("tiktok", "#25F4EE", height=0.38, bg="#161230"),
        ).arrange(LEFT, buff=0.38)
        src_t1 = _ch04_scaled_lbl("إعلانات المنصات", max_width=2.68, color=C.GOLD_LIGHT, size=26, alignment="CENTER", weight=BOLD)
        src_t2 = _ch04_scaled_lbl("تمويل داخل العراق", max_width=2.68, color=C.CREAM, size=24, alignment="CENTER")
        src_in = VGroup(brand_logos, src_t1, src_t2).arrange(DOWN, buff=0.12)
        src_node = VGroup(src_bg, src_in)

        out_arr = Arrow(
            ORIGIN,
            LEFT * 0.72,
            buff=0.04,
            color=coral_c,
            stroke_width=2.6,
            max_tip_length_to_length_ratio=0.28,
        )

        offshore_bg = RoundedRectangle(
            corner_radius=0.16,
            width=2.94,
            height=1.60,
            fill_color="#241024",
            fill_opacity=0.95,
            stroke_color=coral_c,
            stroke_width=1.8,
        )
        offshore_ic = load_icon("globe2", pack="bootstrap", color=coral_c, height=0.38)
        offshore_t1 = _ch04_scaled_lbl("خارج العراق", max_width=2.68, color=C.CREAM, size=26, alignment="CENTER", weight=BOLD)
        offshore_t2 = _ch04_scaled_lbl("بلا مكاتب محلية", max_width=2.68, color=C.CREAM, size=24, alignment="CENTER")
        offshore_in = VGroup(offshore_ic, offshore_t1, offshore_t2).arrange(DOWN, buff=0.12)
        offshore = VGroup(offshore_bg, offshore_in)
        ad_strip = rtl_row(src_node, out_arr, offshore, buff=0.16)
        # Lock matching top icons and text rows onto identical horizontal baselines (relational)
        offshore_ic.align_to(brand_logos, UP)
        offshore_t1.align_to(src_t1, DOWN)
        offshore_t2.align_to(src_t2, DOWN)

        rule = Line(ORIGIN, LEFT * info_w, color=coral_c, stroke_width=1.5, stroke_opacity=0.68)
        b1 = _ch04_scaled_bullet("المنصات تعمل بلا مكاتب رسمية محلية", CORAL, info_w, size=24)
        b2 = _ch04_scaled_bullet("أموال الإعلانات تخرج بلا ضرائب محلية", CORAL, info_w, size=24)
        bullets_block = rtl_stack(b1, b2, buff=0.16, aligned_edge=RIGHT)

        secondary_block = rtl_stack(speaker_block, ad_strip, rule, bullets_block, buff=0.22, aligned_edge=RIGHT)
        left_col = rtl_stack(title_block, secondary_block, buff=0.52, aligned_edge=RIGHT)
        composition = rtl_row(portrait, left_col, buff=0.38)
        grid.place_in_body(composition, header_mob=None, strict=True)

        def _s24_motion(scene):
            attach_fg_pulse(scene, ad_strip, base_opacity=0.88, amp=0.10, freq=2.0)
            attach_fg_pulse(scene, rule, base_opacity=0.72, amp=0.18, freq=1.8)
            scene.play(
                LaggedStartMap(Indicate, brand_logos, scale_factor=1.18, color=gold_c, lag_ratio=0.14),
                ShowPassingFlash(out_arr.copy().set_color(gold_c), time_width=0.6),
                Indicate(offshore, scale_factor=1.10, color=coral_c),
                run_time=1.05,
                rate_func=EASE.expressive,
            )

        show(
            self,
            "S24",
            plate_mob,
            title_block,
            [
                ("ميديا", Group(speaker_block, ad_strip), "rise"),
                ("بلا", portrait, "pop"),
                ("مكاتب", Group(rule, b1), "rise"),
                ("لبرّا", b2, "pop"),
            ],
            place_head=False,
            head_cue="إعلانات",
            fg_motion=_s24_motion,
        )
        _play_rehook_beat(
            self,
            "rehook.ch04_math_twist",
            "المفاجأة اللي تغيّر الحساب",
            word_timestamps=None,
        )

    def tear_down(self):
        super(ShotScene, self).tear_down()
        if self.lint_enabled and self.mobjects:
            self.lint_frame()


# ------------------------------------------------------------------ S25


class S25WhoPays(ShotScene):
    """Concrete 3-stage financial settlement chain: 3D Payment Card Fee -> Delivery Surcharge -> Citizen Wallet
    with live RTL cost-transfer packets, continuous hold motion, and <= 2/3 lighter secondary text."""

    def construct(self):
        plate_mob = _ch04_plate(
            "ch05_07/baghdad_path.jpg",
            darken=0.46,
            tint=0.34,
            focus=(0.55, 0.5),
            blur=3,
            scrims=(("top", 0.88, 0.44), ("bottom", 0.92, 0.54)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "رسم على كل طلب: منو يدفع؟",
            accent=CORAL,
            title_size=48,
        )
        gold_c = ui_color(GOLD, C.BG)
        coral_c = ui_color(CORAL, C.BG)
        teal_c = ui_color(TEAL, C.BG)

        # Concrete Visual Stage 1 (RIGHT): 3D Payment Settlement Card + Fee Step 1
        card_3d = bank_card_3d(
            width=2.10,
            card_color="#23124A",
            accent=GOLD,
            chip_color="#FFD166",
            stripe_color=CORAL,
            tilt_deg=(14, -18),
        )
        s1_num = shot_bignum("1", size=54, color=C.GOLD_LIGHT)
        s1_lbl = ar_title(
            "رسم على الطلب",
            size=28,
            color=text_color(C.TEXT_SOFT, C.BG),
            max_width=2.95,
            alignment="CENTER",
            max_lines=1,
            strict_single_line=True,
            weight="NORMAL",
        )
        s1_plinth = Prism(dimensions=[2.35, 0.06, 0.14], fill_color=gold_c, fill_opacity=0.88, stroke_width=0)
        s1_plinth.set_shade_in_3d(False)
        s1 = VGroup(card_3d, s1_num, s1_lbl, s1_plinth).arrange(DOWN, buff=0.18)

        arr1 = Arrow(
            ORIGIN,
            LEFT * 0.92,
            buff=0.04,
            color=gold_c,
            stroke_width=2.6,
            max_tip_length_to_length_ratio=0.30,
        )

        # Concrete Visual Stage 2 (CENTER): Delivery Surcharge Node
        s2_ico = load_icon("truck", pack="bootstrap", color=coral_c, height=0.82)
        s2_num = shot_bignum("2", size=54, color="#FFD6DE")
        s2_lbl = ar_title(
            "شحن وتوصيل أغلى",
            size=28,
            color=text_color(C.TEXT_SOFT, C.BG),
            max_width=2.95,
            alignment="CENTER",
            max_lines=1,
            strict_single_line=True,
            weight="NORMAL",
        )
        s2_plinth = Prism(dimensions=[2.35, 0.06, 0.14], fill_color=coral_c, fill_opacity=0.88, stroke_width=0)
        s2_plinth.set_shade_in_3d(False)
        s2 = VGroup(s2_ico, s2_num, s2_lbl, s2_plinth).arrange(DOWN, buff=0.22)

        arr2 = Arrow(
            ORIGIN,
            LEFT * 0.92,
            buff=0.04,
            color=gold_c,
            stroke_width=2.6,
            max_tip_length_to_length_ratio=0.30,
        )

        # Concrete Visual Stage 3 (LEFT): Citizen Wallet Settlement
        s3_ico = load_icon("wallet2", pack="bootstrap", color=teal_c, height=0.82)
        s3_num = shot_bignum("3", size=54, color=C.TEAL_LIGHT)
        s3_lbl = ar_title(
            "جيب المواطن",
            size=28,
            color=text_color(C.TEXT_SOFT, C.BG),
            max_width=2.95,
            alignment="CENTER",
            max_lines=1,
            strict_single_line=True,
            weight="NORMAL",
        )
        s3_plinth = Prism(dimensions=[2.35, 0.06, 0.14], fill_color=teal_c, fill_opacity=0.88, stroke_width=0)
        s3_plinth.set_shade_in_3d(False)
        s3 = VGroup(s3_ico, s3_num, s3_lbl, s3_plinth).arrange(DOWN, buff=0.22)

        chain = rtl_row(s1, arr1, s2, arr2, s3, buff=0.30)
        # Align all 3 stages on crisp horizontal baselines
        vis_y = float(card_3d.get_center()[1])
        num_y = float(s1_num.get_center()[1])
        lbl_top_y = float(s1_lbl.get_top()[1])
        plinth_y = min(
            float(s1_plinth.get_center()[1]),
            float(s2_plinth.get_center()[1]),
            float(s3_plinth.get_center()[1]),
        )
        for vis_m, num_m, lbl_m, pl_m in (
            (card_3d, s1_num, s1_lbl, s1_plinth),
            (s2_ico, s2_num, s2_lbl, s2_plinth),
            (s3_ico, s3_num, s3_lbl, s3_plinth),
        ):
            vis_m.next_to(vis_m.get_center() + (UP * (vis_y - float(vis_m.get_center()[1]))), ORIGIN, buff=0)
            num_m.next_to(num_m.get_center() + (UP * (num_y - float(num_m.get_center()[1]))), ORIGIN, buff=0)
            lbl_m.next_to(lbl_m.get_center() + (UP * (lbl_top_y - float(lbl_m.get_top()[1]))), ORIGIN, buff=0)
            pl_m.next_to(pl_m.get_center() + (UP * (plinth_y - float(pl_m.get_center()[1]))), ORIGIN, buff=0)
        arr1.next_to(arr1.get_center() + (UP * (num_y - float(arr1.get_center()[1]))), ORIGIN, buff=0)
        arr2.next_to(arr2.get_center() + (UP * (num_y - float(arr2.get_center()[1]))), ORIGIN, buff=0)

        # Boxless bottom takeaway strip (<= 2/3 lighter secondary copy)
        rule = Line(ORIGIN, LEFT * 11.10, color=coral_c, stroke_width=1.5, stroke_opacity=0.45)
        n_ico = load_icon("exclamation-triangle-fill", pack="bootstrap", color=coral_c, height=0.38)
        n_lbl = ar_title(
            "بلا ضمان يمنع انتقال الكلفة للمواطن",
            size=28,
            color=text_color(C.TEXT_SOFT, C.BG),
            max_width=9.80,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
            weight="NORMAL",
        )
        n_rail = divider(color=coral_c, width=0.045, height=max(0.46, float(n_lbl.height) + 0.08), orientation="v", style="bar")
        note_strip = rtl_stack(rule, rtl_row(n_rail, n_ico, n_lbl, buff=0.22), buff=0.22, aligned_edge=RIGHT)

        body = rtl_stack(chain, note_strip, buff=0.42, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.24)

        def _s25_motion(scene):
            attach_fg_float(scene, card_3d, amp=0.03, freq=1.5, phase=0.0)
            attach_fg_float(scene, s1_plinth, amp=0.02, freq=1.6, phase=0.0)
            attach_fg_float(scene, s2_plinth, amp=0.02, freq=1.6, phase=1.0)
            attach_fg_float(scene, s3_plinth, amp=0.02, freq=1.6, phase=2.0)
            attach_fg_pulse(scene, s3_ico, base_opacity=0.88, amp=0.12, freq=2.2, scale_amp=0.05)
            p1 = attach_fg_flow_packets(scene, arr1, color=GOLD, count=2, radius=0.055, speed=0.65)
            p2 = attach_fg_flow_packets(scene, arr2, color=GOLD, count=2, radius=0.055, speed=0.65)
            scene.add(p1, p2)
            scene.play(
                ShowPassingFlash(arr1.copy().set_color(gold_c), time_width=0.6),
                ShowPassingFlash(arr2.copy().set_color(gold_c), time_width=0.6),
                Circumscribe(s3, color=coral_c, fade_out=False),
                run_time=1.15,
                rate_func=EASE.expressive,
            )
            return [p1, p2]

        show(
            self,
            "S25",
            plate_mob,
            hdr,
            [
                ("طلب", s1, "pop"),
                ("تنتقل", Group(arr1, s2), "pop"),
                ("المواطن", Group(arr2, s3, note_strip), "pop"),
            ],
            place_head=False,
            head_cue="انفرض",
            fg_motion=_s25_motion,
        )


# ------------------------------------------------------------------ S26


class S26MarketReality(ShotScene):
    """Primary Iraqi dinar cash card on RIGHT paired with COD delivery flow & bullets on LEFT."""

    def construct(self):
        plate_mob = _ch04_plate(
            "kirkuk_bazaar2.jpg",
            darken=0.26,
            tint=0.42,
            focus=(0.42, 0.6),
            blur=4,
            crop=(0.0, 0.34, 1.0, 1.0),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "بيع السوشال بالكاش",
            accent=GOLD,
            title_size=54,
        )
        gold_c = ui_color(GOLD, C.BG)
        teal_c = ui_color(TEAL, C.BG)

        # RIGHT (Primary): Verified Iraqi Dinar Banknote Photo Card + Dominant Gold Cash Pill
        dinar_path = Path(__file__).resolve().parents[3] / "assets" / "products" / "iraqi_dinar_banknote.jpg"
        dinar_raw = ImageMobject(str(dinar_path))
        dinar_raw.scale_to_fit_width(4.78)
        dinar_frame = RoundedRectangle(
            corner_radius=0.14,
            width=float(dinar_raw.width) + 0.16,
            height=float(dinar_raw.height) + 0.16,
            fill_color="#14102C",
            fill_opacity=0.96,
            stroke_color=gold_c,
            stroke_width=3.2,
        )
        dinar_raw.match_x(dinar_frame).match_y(dinar_frame)
        dinar_img = Group(dinar_frame, dinar_raw)
        dinar_lbl = pill(
            icon_text_row(
                "cash-stack",
                _ch04_lbl("الدفع بالكاش", max_width=3.97, color=C.CREAM, size=38, alignment="RIGHT"),
                GOLD,
                buff=0.18,
                bg="#14102C",
                circle=False,
                with_badge=False,
            ),
            GOLD,
            pad_x=0.34,
            pad_y=0.14,
            fill="#14102C",
            opacity=0.94,
            stroke_width=2.4,
        )
        dinar_photo = Group(dinar_img, dinar_lbl).arrange(DOWN, buff=0.20)

        # LEFT (Secondary): Concrete COD icon pipeline + supporting editorial bullets
        def _cod_chip(ico: str, col_k: str) -> VGroup:
            c = ui_color(col_k, C.BG)
            return VGroup(
                RoundedRectangle(
                    corner_radius=0.14,
                    width=0.88,
                    height=0.88,
                    fill_color=c,
                    fill_opacity=0.18,
                    stroke_color=c,
                    stroke_width=1.6,
                ),
                load_icon(ico, pack="bootstrap", color=ui_color(col_k, C.BG), height=0.44),
            )

        c_phone = _cod_chip("phone-fill", SKY)
        a1 = Arrow(ORIGIN, LEFT * 0.54, buff=0.04, color=gold_c, stroke_width=2.4, max_tip_length_to_length_ratio=0.30)
        c_truck = _cod_chip("truck", TEAL)
        a2 = Arrow(ORIGIN, LEFT * 0.54, buff=0.04, color=gold_c, stroke_width=2.4, max_tip_length_to_length_ratio=0.30)
        c_cash = _cod_chip("cash-stack", GOLD)
        cod_flow = rtl_row(c_phone, a1, c_truck, a2, c_cash, buff=0.12)

        panel_w = 5.20
        p_head = _ch04_lbl("شلون تنجمع؟", max_width=panel_w, color=C.GOLD_LIGHT, size=44)
        p_rule = Line(ORIGIN, LEFT * panel_w, color=gold_c, stroke_width=1.8, stroke_opacity=0.80)
        b1 = _bullet("دفع عند الاستلام", GOLD, panel_w, size=38)
        b2 = _bullet("بلا آلية جباية", CORAL, panel_w, size=38)
        b3 = _bullet("صفحات غير مسجلة", GOLD, panel_w, size=38)
        supporting_panel = rtl_stack(cod_flow, p_head, p_rule, b1, b2, b3, buff=0.18, aligned_edge=RIGHT)

        grid.split(
            dinar_photo,
            supporting_panel,
            buff=0.36,
            header_mob=hdr,
            gap=0.22,
            equalize_heights=False,
            primary_ratio=0.52,
        )
        def _s26_motion(scene):
            attach_fg_float(scene, dinar_photo, amp=0.03, freq=1.4)
            scene.play(
                ShowPassingFlash(a1.copy().set_color(teal_c), time_width=0.6),
                ShowPassingFlash(a2.copy().set_color(gold_c), time_width=0.6),
                Indicate(c_cash, scale_factor=1.18, color=gold_c),
                run_time=1.05,
                rate_func=EASE.expressive,
            )

        show(
            self,
            "S26",
            plate_mob,
            hdr,
            [
                ("ياخذ", dinar_photo, "pop"),
                ("دفع", supporting_panel, "rise"),
                ("الاستلام", None, "none"),
            ],
            place_head=False,
            head_cue="بائع",
            fg_motion=_s26_motion,
        )


# ------------------------------------------------------------------ S27


class S27SavingClaim(ShotScene):
    """$150M efficiency-saving claim with commanding Mustafa Al-Mousawi 2:3 portrait +
    institutional boardroom plate + animated Saving != New Revenue visual."""

    def construct(self):
        plate_mob = _ch04_plate(
            "extra-sources/s27-vault-door-commons-joe-mabel.jpg",
            darken=0.26,
            tint=0.30,
            focus=(0.50, 0.48),
        )
        grid = rtl_grid()
        gold_c = ui_color(GOLD, C.BG)
        coral_c = ui_color(CORAL, C.BG)

        # Commanding 2:3 official portrait on RIGHT (height=5.40 within 10% safe margins)
        portrait = framed_portrait_clean(
            "مصطفى الموسوي",
            width=3.60,
            height=5.40,
            border=GOLD,
            border_width=12,
            focus=(0.50, 0.25),
        )

        # Left editorial column: crisp Main Title (38pt) + wide vertical gap (>=0.62) + smaller secondary block
        info_w = 7.05
        title_mob = _ch04_scaled_lbl(
            f"{REPORTED_SAVINGS_SHORT_AR} دولار: توفير؟",
            max_width=6.30,
            color=C.TEXT,
            size=50,
            alignment="RIGHT",
            weight=BOLD,
        )
        title_bar = Line(ORIGIN, LEFT * 2.40, color=gold_c, stroke_width=2.4, stroke_opacity=0.92)
        title_block = rtl_stack(title_mob, title_bar, buff=0.14, aligned_edge=RIGHT)

        speaker_name = _ch04_scaled_lbl("مصطفى الموسوي", max_width=info_w, color=C.CREAM, size=29, alignment="RIGHT")
        speaker_sub = _ch04_scaled_lbl(
            "تصريح 10 كانون الأول",
            max_width=info_w,
            color=C.GOLD_LIGHT,
            size=24,
            alignment="RIGHT",
        )
        speaker_block = rtl_stack(speaker_name, speaker_sub, buff=0.12, aligned_edge=RIGHT)

        # Clean animated Savings vs New Revenue architectural comparison (zero forced icons or circle rings)
        save_bg = RoundedRectangle(
            corner_radius=0.16,
            width=2.84,
            height=1.48,
            fill_color="#1A1538",
            fill_opacity=0.95,
            stroke_color=gold_c,
            stroke_width=1.8,
        )
        save_bar = Line(ORIGIN, LEFT * 1.25, color=gold_c, stroke_width=2.2, stroke_opacity=0.92)
        save_in = VGroup(
            save_bar,
            _ch04_scaled_lbl("توفير إداري", max_width=2.56, color=C.GOLD_LIGHT, size=28, alignment="CENTER", weight=BOLD),
            _ch04_scaled_lbl("خفض نفقات", max_width=2.56, color=C.CREAM, size=24, alignment="CENTER"),
        ).arrange(DOWN, buff=0.14)
        save_chip = VGroup(save_bg, save_in)

        neq_badge = shot_bignum("≠", size=54, color=C.CREAM)

        rev_bg = RoundedRectangle(
            corner_radius=0.16,
            width=2.84,
            height=1.48,
            fill_color="#241024",
            fill_opacity=0.95,
            stroke_color=coral_c,
            stroke_width=1.8,
        )
        rev_bar = Line(ORIGIN, LEFT * 1.25, color=coral_c, stroke_width=2.2, stroke_opacity=0.92)
        rev_in = VGroup(
            rev_bar,
            _ch04_scaled_lbl("إيراد جديد", max_width=2.56, color=C.CREAM, size=28, alignment="CENTER", weight=BOLD),
            _ch04_scaled_lbl("دخل للخزينة", max_width=2.56, color=C.CREAM, size=24, alignment="CENTER"),
        ).arrange(DOWN, buff=0.14)
        rev_chip = VGroup(rev_bg, rev_in)

        eq_strip = rtl_row(save_chip, neq_badge, rev_chip, buff=0.30)

        rule = Line(ORIGIN, LEFT * info_w, color=gold_c, stroke_width=1.5, stroke_opacity=0.68)
        b1 = _ch04_scaled_bullet("هل الوفورات سنوية أم لمرة واحدة؟", GOLD, info_w, size=24)
        b2 = _ch04_scaled_bullet("التوفير الإداري لا يساوي الإيراد الجديد", CORAL, info_w, size=24)
        bullets_block = rtl_stack(b1, b2, buff=0.18, aligned_edge=RIGHT)

        secondary_block = rtl_stack(speaker_block, eq_strip, rule, bullets_block, buff=0.26, aligned_edge=RIGHT)
        left_col = rtl_stack(title_block, secondary_block, buff=0.64, aligned_edge=RIGHT)
        composition = rtl_row(portrait, left_col, buff=0.38)
        grid.place_in_body(composition, header_mob=None, strict=True)

        def _s27_motion(scene):
            attach_fg_pulse(scene, save_bar, base_opacity=0.88, amp=0.10, freq=2.1)
            attach_fg_pulse(scene, rev_bar, base_opacity=0.88, amp=0.10, freq=2.1, phase=1.2)
            scene.play(
                Indicate(neq_badge, scale_factor=1.24, color=coral_c),
                Circumscribe(save_chip, color=gold_c, fade_out=False),
                run_time=1.05,
                rate_func=EASE.expressive,
            )

        show(
            self,
            "S27",
            plate_mob,
            title_block,
            [
                ("وخمسين", portrait, "pop"),
                ("مليون", Group(speaker_block, eq_strip), "rise"),
                ("توفير", Group(rule, bullets_block), "pop"),
            ],
            place_head=False,
            head_cue="مية",
            fg_motion=_s27_motion,
        )

    def tear_down(self):
        super(ShotScene, self).tear_down()
        if self.lint_enabled and self.mobjects:
            self.lint_frame()


# ------------------------------------------------------------------ S28


class S28SalesNotProfit(ShotScene):
    """Boxless ground-up rebuild: 3D Gross-Sales vs Net-Profit breakdown with natural Arabic range
    `من %10 إلى %20` (replacing legacy `ar_numeric_expr("10% - 20%")` dash syntax) and top-aligned
    vertical dividers strictly inside 10% safe margins."""

    def construct(self):
        plate_mob = _ch04_plate(
            "card_laptop.jpg",
            darken=0.44,
            tint=0.30,
            focus=(0.35, 0.45),
            crop=(0.0, 0.0, 0.72, 0.80),
            blur=3,
            scrims=(("top", 0.88, 0.44), ("bottom", 0.90, 0.50)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            f"{ECOMMERCE_SALES_AR} دولار مبيعات… مو أرباح",
            accent=CORAL,
            title_size=48,
        )
        gold_c = ui_color(GOLD, C.BG)
        teal_c = ui_color(TEAL, C.BG)

        # RIGHT (Primary): Boxless 100% Gross Sales Volume Column with 3D proportional bar
        col_w = 4.55
        sales_hero = _ch04_lbl(
            f"{ECOMMERCE_SALES_AR} دولار",
            max_width=col_w,
            color=C.GOLD_LIGHT,
            size=46,
            alignment="RIGHT",
        )
        gross_bar = Prism(dimensions=[col_w - 0.15, 0.11, 0.09], fill_color=gold_c, fill_opacity=0.92, stroke_width=0)
        gross_bar.set_shade_in_3d(False)
        r_head = _ch04_scaled_lbl(
            "حجم المبيعات 100%",
            max_width=col_w,
            color=C.CREAM,
            size=32,
            alignment="RIGHT",
            weight=BOLD,
        )
        r_b1 = _ch04_scaled_lbl(
            "تداول لا يساوي ربحاً",
            max_width=col_w,
            color=C.GOLD_LIGHT,
            size=29,
            alignment="RIGHT",
            weight="NORMAL",
        )
        r_stack = rtl_stack(sales_hero, gross_bar, r_head, r_b1, buff=0.32, aligned_edge=RIGHT)
        r_col = rtl_row(divider(color=gold_c, width=0.045, height=float(r_stack.height), orientation="v", style="bar"), r_stack, buff=0.22, aligned_edge=UP)

        # CENTER: Clean directional funnel arrow with continuous live flow packets
        funnel_arr = Arrow(
            ORIGIN,
            LEFT * 0.86,
            buff=0.04,
            color=teal_c,
            stroke_width=2.4,
            max_tip_length_to_length_ratio=0.26,
        )

        # LEFT (Secondary): Boxless 20% Net Profit Slice + 15% Corporate Tax Column
        tax_hero = rtl_row(
            _ch04_pct_num(str(CORPORATE_TAX_RATE_PERCENT), size=46, color=C.TEAL_LIGHT, weight="NORMAL"),
            _ch04_scaled_lbl(
                "ضريبة أرباح",
                max_width=2.85,
                color=C.CREAM,
                size=32,
                alignment="RIGHT",
                weight="NORMAL",
            ),
            buff=0.20,
        )
        slice_track = RoundedRectangle(
            corner_radius=0.04,
            width=col_w - 0.15,
            height=0.11,
            fill_color="#1A2636",
            fill_opacity=0.90,
            stroke_color=teal_c,
            stroke_width=1.1,
        )
        slice_fill = Prism(dimensions=[(col_w - 0.15) * 0.20, 0.10, 0.09], fill_color=teal_c, fill_opacity=0.96, stroke_width=0)
        slice_fill.set_shade_in_3d(False)
        slice_fill.align_to(slice_track, RIGHT).match_y(slice_track)
        slice_bar = VGroup(slice_track, slice_fill)

        l_head = _ch04_scaled_lbl(
            "الربح الصافي",
            max_width=col_w,
            color=C.CREAM,
            size=32,
            alignment="RIGHT",
            weight=BOLD,
        )
        l_b1 = _ch04_scaled_lbl(
            f"هامش من {ar_numeric_expr('10%')} إلى {ar_numeric_expr('20%')}",
            max_width=col_w,
            color=C.TEAL_LIGHT,
            size=29,
            alignment="RIGHT",
            weight="NORMAL",
        )
        l_stack = rtl_stack(tax_hero, slice_bar, l_head, l_b1, buff=0.32, aligned_edge=RIGHT)
        l_col = rtl_row(divider(color=teal_c, width=0.045, height=float(l_stack.height), orientation="v", style="bar"), l_stack, buff=0.22, aligned_edge=UP)

        row = rtl_row(r_col, funnel_arr, l_col, buff=0.34, aligned_edge=UP)
        funnel_arr.next_to(funnel_arr.get_center() + (UP * (float(gross_bar.get_center()[1]) - float(funnel_arr.get_center()[1]))), ORIGIN, buff=0)
        grid.place_in_body(row, header_mob=hdr, gap=0.30)
        def _s28_motion(scene):
            attach_fg_float(scene, gross_bar, amp=0.02, freq=1.4)
            pkts = attach_fg_flow_packets(scene, funnel_arr, color=TEAL, count=2, radius=0.055, speed=0.65)
            scene.add(pkts)
            scene.play(
                ShowPassingFlash(funnel_arr.copy().set_color(teal_c), time_width=0.6),
                Indicate(slice_fill, scale_factor=1.18, color=teal_c),
                run_time=1.1,
                rate_func=EASE.expressive,
            )
            return pkts

        show(
            self,
            "S28",
            plate_mob,
            hdr,
            [
                ("مو", r_col, "rise"),
                ("أرباح", Group(funnel_arr, l_col), "pop"),
                ("صافي", None, "none"),
            ],
            place_head=False,
            head_cue="خمسة",
            fg_motion=_s28_motion,
        )

    def tear_down(self):
        super(ShotScene, self).tear_down()
        if self.lint_enabled and self.mobjects:
            self.lint_frame()


# ------------------------------------------------------------------ S29


class S29TheMath(ShotScene):
    """Step-by-step profit-tax 3D bars ($84M / $168M / $840M) paired with
    a concrete formula strip (5.6B × Margin × 15%)."""

    def construct(self):
        plate_mob = _ch04_plate(
            "kirkuk_bazaar.jpg",
            darken=0.36,
            tint=0.28,
            focus=(0.50, 0.50),
            blur=2,
        )
        grid = rtl_grid()
        tax_pct = ar_numeric_expr(f"{CORPORATE_TAX_RATE_PERCENT}%")
        hdr = grid.header_zone(
            "حساب ضريبة الأرباح رقم برقم",
            accent=GOLD,
            title_size=48,
        )
        bars = bar_chart_rtl(
            [
                (f"هامش {ar_numeric_expr('10%')} (ضريبة {tax_pct})", PROFIT_TAX_LOW_MILLIONS, f"{PROFIT_TAX_LOW_MILLIONS} مليون دولار", TEAL),
                (f"هامش {ar_numeric_expr('20%')} (ضريبة {tax_pct})", PROFIT_TAX_HIGH_MILLIONS, f"{PROFIT_TAX_HIGH_MILLIONS} مليون دولار", GOLD),
                (f"فرض المستحيل ({ar_numeric_expr('100%')} ربح)", IMPOSSIBLE_TAX_CEILING_MILLIONS, f"{IMPOSSIBLE_TAX_CEILING_MILLIONS} مليون دولار", CORAL),
            ],
            max_value=float(IMPOSSIBLE_TAX_CEILING_MILLIONS),
            width=11.20,
            bar_height=0.10,
            depth=0.08,
            row_buff=0.22,
            label_size=38,
            value_size=44,
            value_weight="NORMAL",
        )
        for _row in bars.rows:
            if getattr(_row, "value_mob", None) is not None:
                _row.value_mob.set_color(C.CREAM)
        formula_pill = pill(
            icon_text_row(
                "graph-up-arrow",
                _ch04_lbl(
                    f"ضريبة الأرباح: {PROFIT_TAX_LOW_MILLIONS} إلى {PROFIT_TAX_HIGH_MILLIONS} مليون دولار",
                    max_width=9.45,
                    color=C.CREAM,
                    size=38,
                    alignment="RIGHT",
                ),
                TEAL,
                buff=0.18,
                bg="#14102C",
                circle=False,
                with_badge=False,
            ),
            TEAL,
            pad_x=0.34,
            pad_y=0.14,
            fill="#14102C",
            opacity=0.94,
            stroke_width=2.4,
        )
        formula_pill[0].set_stroke(width=1.3)
        body = rtl_stack(bars, formula_pill, buff=0.20, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.16)
        def _s29_motion(scene):
            attach_fg_pulse(scene, bars.rows[0], base_opacity=0.88, amp=0.10, freq=1.8)
            attach_fg_pulse(scene, formula_pill[0], base_opacity=0.90, amp=0.08, freq=2.0)
            scene.play(
                Indicate(bars.rows[0], scale_factor=1.04, color=ui_color(TEAL, C.BG)),
                Indicate(bars.rows[1], scale_factor=1.04, color=ui_color(GOLD, C.BG)),
                Circumscribe(formula_pill, color=ui_color(TEAL, C.BG), fade_out=False),
                run_time=1.15,
                rate_func=EASE.expressive,
            )

        show(
            self,
            "S29",
            plate_mob,
            hdr,
            [
                ("هامش", bars.rows[0], "rise"),
                ("ضريبة", None, "none"),
                ("الناتج", bars.rows[1], "rise"),
                ("مليون", None, "none"),
                ("عشرين", Group(bars.rows[2], formula_pill), "pop"),
            ],
            place_head=False,
            head_cue="خمسة",
            fg_motion=_s29_motion,
        )


# ------------------------------------------------------------------ S29b


class S29bImpossible840(ShotScene):
    """Boxless impossible ceiling: 3D 84% gauge (strictly inside y >= -3.20) + single-line
    `840 مليون دولار` progress bar + boxless $160M shortfall coral accent callout."""

    def construct(self):
        plate_mob = _ch04_plate(
            "s29b_ecommerce_tax_ceiling.jpg",
            darken=0.38,
            tint=0.28,
            focus=(0.48, 0.52),
            blur=2,
            scrims=(("top", 0.88, 0.44), ("bottom", 0.92, 0.54)),
        )
        grid = rtl_grid()
        pct_of_b = round(IMPOSSIBLE_TAX_CEILING_MILLIONS / 10)
        shortfall = 1000 - IMPOSSIBLE_TAX_CEILING_MILLIONS
        coral_c = ui_color(CORAL, C.BG)
        hdr = grid.header_zone(
            f"فرض المستحيل: {IMPOSSIBLE_TAX_CEILING_MILLIONS} مليون دولار",
            accent=CORAL,
            title_size=48,
        )
        gauge = radial_gauge_3d(
            pct_of_b / 100.0,
            outer_radius=1.42,
            inner_radius=1.28,
            depth=0.14,
            center_label=f"{pct_of_b}%",
            subtitle="من المليار",
            label_size=54,
            subtitle_size=38,
            value_weight="NORMAL",
            color=GOLD,
            tilt_deg=(16, 0),
        )
        for _m in gauge.get_family():
            if hasattr(_m, "text"):
                _m.set_color(C.CREAM)
        pbar = progress_bar_rtl(
            "السقف",
            IMPOSSIBLE_TAX_CEILING_MILLIONS / 1000.0,
            value_text=f"{IMPOSSIBLE_TAX_CEILING_MILLIONS} مليون دولار",
            color=GOLD,
            width=6.95,
            height=0.10,
            depth=0.08,
            label_size=38,
            value_size=44,
            value_weight="NORMAL",
        )
        if getattr(pbar, "value_mob", None) is not None:
            pbar.value_mob.set_color(C.CREAM)

        # Boxless coral shortfall callout (zero pill frame, crisp normal weight & sleek rail)
        short_lbl = _ch04_lbl(
            f"نقص {shortfall} مليون دولار",
            max_width=6.30,
            color="#FFD6DE",
            size=42,
            alignment="RIGHT",
            weight="NORMAL",
        )
        short_rail = divider(color=coral_c, width=0.045, height=max(0.56, float(short_lbl.height) + 0.06), orientation="v", style="bar")
        short_callout = rtl_row(short_rail, short_lbl, buff=0.22, aligned_edge=UP)

        sub_lbl = _ch04_lbl(
            f"بفرض {ar_numeric_expr('100%')} ربحاً صافياً",
            max_width=6.60,
            color=C.CREAM,
            size=38,
            alignment="RIGHT",
            weight="NORMAL",
        )
        left_col = rtl_stack(pbar, short_callout, sub_lbl, buff=0.44, aligned_edge=RIGHT)
        grid.split(
            gauge,
            left_col,
            buff=0.58,
            header_mob=hdr,
            gap=0.28,
            equalize_heights=False,
            enforce_hierarchy=False,
            align_y_target=gauge.ring,
        )
        def _s29b_motion(scene):
            attach_fg_float(scene, gauge, amp=0.03, freq=1.4)
            attach_fg_pulse(scene, short_rail, base_opacity=0.85, amp=0.15, freq=2.2)
            scene.play(
                Circumscribe(short_callout, color=coral_c, fade_out=False),
                Indicate(gauge, scale_factor=1.05, color=ui_color(GOLD, C.BG)),
                run_time=1.1,
                rate_func=EASE.expressive,
            )

        show(
            self,
            "S29b",
            plate_mob,
            hdr,
            [
                ("ثمانمية", Group(pbar, gauge), "pop"),
                ("أقل", Group(short_callout, sub_lbl), "pop"),
            ],
            place_head=False,
            head_cue="المستحيل",
            fg_motion=_s29b_motion,
        )


__all__ = [
    "S21TradeJump",
    "S21bDinarConversion",
    "S22OutsideTax",
    "S23AppTaxLaw",
    "S24SocialAds",
    "S25WhoPays",
    "S26MarketReality",
    "S27SavingClaim",
    "S28SalesNotProfit",
    "S29TheMath",
    "S29bImpossible840",
]
