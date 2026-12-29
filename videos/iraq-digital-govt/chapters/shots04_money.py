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
    DOWN,
    LEFT,
    ORIGIN,
    RIGHT,
    UP,
    Arrow,
    Circumscribe,
    DashedLine,
    Dot,
    Group,
    Indicate,
    LaggedStartMap,
    Line,
    Prism,
    RoundedRectangle,
    ShowPassingFlash,
    VGroup,
)

from chapters._helpers import (
    CH02_PLATES,
    bar_chart_rtl,
    chapter_plate,
    framed_portrait_clean,
    pct_value,
    play_pill_rehook as _play_rehook_beat,
    progress_bar_rtl,
    rtl_grid,
    rtl_row,
    rtl_stack,
    shot_bignum,
)
from chapters._helpers import (
    show_cued as show,
)
from components import ShotScene
from components.arabic import ar_numeric_expr, ar_title
from components.icons import load_icon
from components.layout import (
    accent_rail as _accent_rail,
    ar_single_label as _ch04_lbl,
    bullet_line as _bullet_line,
    rel_offset as _rel_offset,
    scaled_ar_label as _ch04_scaled_lbl,
    scaled_bullet_line as _scaled_bullet_line,
)
from components.realmedia import card as photo_card
from components.shot_helpers import attach_fg_float, attach_fg_flow_packets, attach_fg_pulse
from components.three_d import radial_gauge_3d
from components.tokens import EASE, C, text_color, ui_color
from pipeline.common import CORAL, GOLD, SKY, TEAL

_ch04_plate = partial(chapter_plate, tint=0.30, sat=1.06)


def _ch04_icon(name: str, color: str, height: float = 0.50):
    """Load a crisp Bootstrap SVG icon tinted to the scene's accent palette."""
    return load_icon(name, color=ui_color(color, C.BG), height=height, pack="bootstrap")


def _ch04_brand_icon(name: str, color: str, height: float = 0.40, bg: str = "#161230"):
    """Load a crisp official brand vector SVG from fa_pro/brands with WCAG-safe brand color."""
    return load_icon(
        name,
        pack="fa_pro",
        style="brands",
        color=color,
        height=height,
        bg=bg,
        enforce_wcag=True,
    )


_bullet = partial(_bullet_line, dot_radius=0.075, text_pad=0.34, use_ui_color=True)
_ch04_scaled_bullet = partial(
    _scaled_bullet_line,
    dot_radius=0.06,
    buff=0.16,
    text_pad=0.30,
    use_ui_color=True,
    fit_via_scale=False,
)


def _pill_badge(
    text: str,
    *,
    icon_name: str | None = None,
    accent: str,
    max_width: float = 11.20,
    height: float = 0.84,
) -> VGroup:
    """High-contrast horizontal alert/takeaway pill with optional 1.33x icon aligned on center_y."""
    col = ui_color(accent, C.BG)
    if icon_name:
        lbl = _ch04_lbl(text, max_width=max_width - 1.15, color=C.CREAM, size=38, alignment="RIGHT")
        ico = _ch04_icon(icon_name, accent, height=max(0.42, float(lbl.height) * 1.33))
        inner = rtl_row(ico, lbl, buff=0.22)
    else:
        lbl = _ch04_lbl(text, max_width=max_width - 0.56, color=C.CREAM, size=38, alignment="CENTER")
        inner = lbl
    pill_w = max(float(inner.width) + 0.64, min(max_width, float(inner.width) + 0.72))
    pill_h = max(height, float(inner.height) + 0.24)
    bg = RoundedRectangle(
        corner_radius=pill_h / 2,
        width=pill_w,
        height=pill_h,
        fill_color="#14102C",
        fill_opacity=0.94,
        stroke_color=col,
        stroke_width=2.4,
    )
    return VGroup(bg, inner)


def _op_badge(symbol: str, accent: str) -> VGroup:
    """Crisp uncircled operator symbol (÷, =, ≠) connecting concrete pipeline nodes."""
    return shot_bignum(symbol, size=54, color=C.CREAM)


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
            title_size=46,
        )
        chart = bar_chart_rtl(
            [
                ("تشرين الأول 2026", 4.0, "4.0 مليار", SKY),
                ("4 تشرين الثاني 2026", 5.5, "5.5 مليار", TEAL),
                ("23 تشرين الثاني 2026", ECOMMERCE_SALES_BILLIONS, f"{ECOMMERCE_SALES_BILLIONS:.1f} مليار", GOLD),
            ],
            max_value=6.0,
            width=11.20,
            bar_height=0.26,
            row_buff=0.14,
            label_size=38,
        )
        for _row in chart.rows:
            if getattr(_row, "value_mob", None) is not None:
                _row.value_mob.set_color(C.CREAM)
        alert_pill = _pill_badge(
            "ثلاثة تقديرات بلا منهجية منشورة",
            icon_name="exclamation-triangle-fill",
            accent=GOLD,
            max_width=11.20,
            height=0.84,
        )
        body = rtl_stack(chart, alert_pill, buff=0.22, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.16)
        show(
            self,
            "S21",
            plate_mob,
            None,
            [
                ("أربعة", Group(hdr, chart.rows[0]), "rise"),
                ("خمسة", chart.rows[1], "rise"),
                ("وستمية", Group(chart.rows[2], alert_pill), "pop"),
            ],
            fg_motion=[
                ("pulse", alert_pill[0], {"base_opacity": 0.90, "amp": 0.08, "freq": 2.0}),
            ],
        )
        if getattr(self, "animate_mode", False):
            self.play(
                Circumscribe(alert_pill, color=ui_color(GOLD, C.BG), fade_out=False),
                Indicate(chart.rows[2], scale_factor=1.04, color=ui_color(GOLD, C.BG)),
                run_time=1.05,
                rate_func=EASE.expressive,
            )


# ------------------------------------------------------------------ S21b


class S21bDinarConversion(ShotScene):
    """Boxless currency conversion pipeline: 5.6B IQD ÷ 1,510 CBI rate = $3.7M USD."""

    def construct(self):
        plate_mob = _ch04_plate(
            "s21b_dinar_exchange_rate.jpg",
            darken=0.44,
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

        def _open_currency_col(
            icon_name: str,
            hero_str: str,
            unit_str: str,
            *,
            accent: str,
            num_color: str,
            icon_height: float = 0.56,
        ) -> VGroup:
            """Boxless currency column: unboxed icon + bold hero number + lighter unit + 3D plinth."""
            col = ui_color(accent, C.BG)
            ico = _ch04_icon(icon_name, accent, height=icon_height)
            hero = shot_bignum(hero_str, size=76, color=num_color)
            unit = ar_title(
                unit_str,
                size=38,
                color=text_color(C.CREAM, C.BG),
                max_width=3.10,
                alignment="CENTER",
                max_lines=1,
                strict_single_line=True,
                weight="NORMAL",
            )
            content_w = max(float(hero.width), float(unit.width))
            plinth_w = max(1.75, min(2.75, content_w * 0.90))
            plinth = Prism(
                dimensions=[plinth_w, 0.075, 0.14],
                fill_color=col,
                fill_opacity=0.86,
                stroke_width=0,
            )
            plinth.set_shade_in_3d(False)
            col_grp = VGroup(ico, hero, unit, plinth).arrange(DOWN, buff=0.24)
            col_grp.ico = ico
            col_grp.hero = hero
            col_grp.unit = unit
            col_grp.plinth = plinth
            return col_grp

        # RTL Primary-on-Right: 5.6 مليار دينار -> ÷ -> 1,510 سعر المركزي -> = -> 3.7 مليون دولار
        c_iqd = _open_currency_col(
            "cash-stack",
            f"{ECOMMERCE_SALES_BILLIONS:.1f}",
            "مليار دينار",
            accent=CORAL,
            num_color="#FFD6DE",
            icon_height=0.52,
        )
        op_div = shot_bignum("÷", size=58, color=C.CREAM)
        c_rate = _open_currency_col(
            "bank2",
            CBI_OFFICIAL_RATE_AR,
            "سعر المركزي",
            accent=TEAL,
            num_color=C.TEAL_LIGHT,
            icon_height=0.56,
        )
        op_eq = shot_bignum("=", size=58, color=C.CREAM)
        c_usd = _open_currency_col(
            "currency-dollar",
            DINAR_CONVERSION_USD_AR,
            "مليون دولار",
            accent=GOLD,
            num_color=C.GOLD_LIGHT,
            icon_height=0.62,
        )

        # Align all 3 columns on razor-sharp horizontal baselines (pure-relational)
        pipe = rtl_row(c_iqd, op_div, c_rate, op_eq, c_usd, buff=0.44)
        ico_y = float(c_rate.ico.get_center()[1])
        hero_y = float(c_rate.hero.get_center()[1])
        unit_top_y = float(c_rate.unit.get_top()[1])
        plinth_y = min(
            float(c_iqd.plinth.get_center()[1]),
            float(c_rate.plinth.get_center()[1]),
            float(c_usd.plinth.get_center()[1]),
        )
        for col_grp in (c_iqd, c_rate, c_usd):
            _rel_offset(col_grp.ico, UP * (ico_y - float(col_grp.ico.get_center()[1])))
            _rel_offset(col_grp.hero, UP * (hero_y - float(col_grp.hero.get_center()[1])))
            _rel_offset(col_grp.unit, UP * (unit_top_y - float(col_grp.unit.get_top()[1])))
            _rel_offset(col_grp.plinth, UP * (plinth_y - float(col_grp.plinth.get_center()[1])))
        _rel_offset(op_div, UP * (hero_y - float(op_div.get_center()[1])))
        _rel_offset(op_eq, UP * (hero_y - float(op_eq.get_center()[1])))

        # Single crisp boxless animated RTL currency flow rail spanning beneath the 3 plinths
        flow_rail = Line(
            [float(c_iqd.get_right()[0]), 0.0, 0.0],
            [float(c_usd.get_left()[0]), 0.0, 0.0],
            color=gold_c,
            stroke_width=1.8,
            stroke_opacity=0.46,
        )
        flow_rail.next_to(pipe, DOWN, buff=0.34)

        # Boxless editorial verdict strip (no rounded pill box, no duplicate hairline)
        v_icon = _ch04_icon("exclamation-triangle-fill", GOLD, height=0.44)
        v_lbl = ar_title(
            "ثبّتوا العملة قبل حساب الإيرادات",
            size=38,
            color=text_color(C.CREAM, C.BG),
            max_width=9.60,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
            weight="NORMAL",
        )
        v_bar = _accent_rail(max(0.52, float(v_lbl.height) + 0.08), gold_c, width=0.07)
        verdict = rtl_row(v_bar, v_icon, v_lbl, buff=0.22)

        body = rtl_stack(VGroup(pipe, flow_rail), verdict, buff=0.34, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.34)

        def _s21b_motion(scene):
            attach_fg_float(scene, c_iqd.plinth, amp=0.02, freq=1.6, phase=0.0)
            attach_fg_float(scene, c_rate.plinth, amp=0.02, freq=1.6, phase=1.0)
            attach_fg_float(scene, c_usd.plinth, amp=0.02, freq=1.6, phase=2.0)
            pkts = attach_fg_flow_packets(scene, flow_rail, color=GOLD, count=3, radius=0.055, speed=0.55)
            scene.add(pkts)
            return pkts

        show(
            self,
            "S21b",
            plate_mob,
            None,
            [
                ("الأرجح", hdr, "rise"),
                ("بالدينار", c_iqd, "pop"),
                ("ألف", Group(op_div, c_rate), "rise"),
                ("يساوي", Group(op_eq, c_usd, flow_rail), "pop"),
                ("ثلاثة", verdict, "rise"),
            ],
            fg_motion=_s21b_motion,
        )
        if getattr(self, "animate_mode", False):
            self.play(
                ShowPassingFlash(flow_rail.copy().set_color(coral_c), time_width=0.5),
                Indicate(op_div, scale_factor=1.22, color=teal_c),
                Indicate(op_eq, scale_factor=1.22, color=gold_c),
                Circumscribe(c_usd.hero, color=gold_c, fade_out=False),
                run_time=1.15,
                rate_func=EASE.expressive,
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
                stroke_width=2.0,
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
        rack_plinth = Prism(dimensions=[3.65, 0.14, 0.26], fill_color=sky_c, fill_opacity=0.75, stroke_width=0)
        rack_plinth.set_shade_in_3d(False)
        rack_plinth.next_to(blades, DOWN, buff=0.06)
        r_title = _ch04_lbl("تشغيل خارجي", max_width=4.05, color=C.CREAM, size=40, alignment="CENTER")
        r_sub = _ch04_lbl("بلا تمثيل محلي", max_width=4.05, color=C.CREAM, size=38, alignment="CENTER")
        r_unit = VGroup(r_title, blades, rack_plinth, r_sub).arrange(DOWN, buff=0.22)

        # CENTER: Bypassed Tax-Gate Shield + Live Data Flow Conduit
        bypass_node = _ch04_icon("shield-fill-exclamation", CORAL, height=0.74)
        a_top = Arrow(ORIGIN, LEFT * 1.65, buff=0.04, color=sky_c, stroke_width=3.8, max_tip_length_to_length_ratio=0.22)
        a_bot = DashedLine(ORIGIN, LEFT * 1.65, color=coral_c, stroke_width=3.2, dash_length=0.12)
        center_bridge = VGroup(a_top, bypass_node, a_bot).arrange(DOWN, buff=0.26)

        # LEFT (Secondary): Empty 3D Zero-Filled Tax Meter (0% collected)
        tax_gauge = radial_gauge_3d(
            0.0,
            outer_radius=1.18,
            inner_radius=0.84,
            center_label="0%",
            subtitle="خارج التحصيل",
            color=CORAL,
            tilt_deg=(16, 0),
        )
        for _m in tax_gauge.get_family():
            if hasattr(_m, "text"):
                _m.set_color(C.CREAM)
        l_sub = _ch04_lbl("مو معفية قانوناً", max_width=4.05, color=C.CREAM, size=38, alignment="CENTER")
        l_unit = VGroup(tax_gauge, l_sub).arrange(DOWN, buff=0.22)

        row = rtl_row(r_unit, center_bridge, l_unit, buff=0.38)
        grid.place_in_body(row, header_mob=hdr, gap=0.18)

        def _s22_motion(scene):
            attach_fg_float(scene, rack_plinth, amp=0.02, freq=1.5)
            attach_fg_pulse(scene, bypass_node, base_opacity=0.85, amp=0.15, freq=2.2, scale_amp=0.06)
            pkts = attach_fg_flow_packets(scene, a_top, color=GOLD, count=3, radius=0.06, speed=0.70)
            scene.add(pkts)
            return pkts

        show(
            self,
            "S22",
            plate_mob,
            None,
            [
                ("عملياتها", hdr, "rise"),
                ("مراكز", r_unit, "rise"),
                ("خارج", center_bridge, "pop"),
                ("البلاد", l_unit, "pop"),
                ("التحصيل", None, "none"),
            ],
            fg_motion=_s22_motion,
        )
        if getattr(self, "animate_mode", False):
            self.play(
                ShowPassingFlash(a_top.copy().set_color(gold_c), time_width=0.6),
                Indicate(bypass_node, scale_factor=1.18, color=coral_c),
                run_time=1.1,
                rate_func=EASE.expressive,
            )


# ------------------------------------------------------------------ S23


class S23AppTaxLaw(ShotScene):
    """Concrete 3D Smartphone App-Fee Mockup (RIGHT) confronting an extruded 3D
    Constitutional Law Folio (LEFT) across a central stop-shield."""

    def construct(self):
        plate_mob = _ch04_plate(
            "ch08_10/phone_blank.jpg",
            darken=0.44,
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

        # RIGHT (Primary): 3D Smartphone App-Fee Mockup
        p_chassis = RoundedRectangle(
            corner_radius=0.32,
            width=4.72,
            height=4.45,
            fill_color="#141428",
            fill_opacity=0.98,
            stroke_color=gold_c,
            stroke_width=3.0,
        )
        p_plinth = Prism(dimensions=[4.76, 0.14, 0.24], fill_color=gold_c, fill_opacity=0.76, stroke_width=0)
        p_plinth.set_shade_in_3d(False)
        p_plinth.next_to(p_chassis, DOWN, buff=0.04)
        p_screen = RoundedRectangle(
            corner_radius=0.22,
            width=4.42,
            height=4.08,
            fill_color="#1B1536",
            fill_opacity=0.98,
            stroke_color=gold_c,
            stroke_width=1.4,
            stroke_opacity=0.65,
        ).align_to(p_chassis, ORIGIN)
        p_notch = RoundedRectangle(
            corner_radius=0.07,
            width=0.88,
            height=0.14,
            fill_color="#05050A",
            fill_opacity=1.0,
            stroke_width=0,
        )
        p_notch.align_to(p_screen, UP).next_to(p_screen.get_top(), DOWN, buff=0.10)
        p_icon = _ch04_icon("phone-fill", GOLD, height=0.50)
        p_head = _ch04_lbl("توجّه الوزارة", max_width=4.15, color=C.GOLD_LIGHT, size=40, alignment="CENTER")
        p_bar = Line(ORIGIN, LEFT * 3.40, color=gold_c, stroke_width=2.6, stroke_opacity=0.80)
        r_b1 = _bullet("ضرائب تطبيقات", GOLD, 4.28, size=38)
        r_b2 = _bullet("رسوم عالمية", GOLD, 4.28, size=38)
        p_inner = VGroup(p_icon, p_head, p_bar, rtl_stack(r_b1, r_b2, buff=0.20, aligned_edge=RIGHT)).arrange(DOWN, buff=0.20)
        p_inner.next_to(p_notch, DOWN, buff=0.18)
        r_phone = VGroup(p_chassis, p_plinth, p_screen, p_notch, p_inner)

        # CENTER: Uncircled Constitutional Stop-Shield
        stop_badge = _ch04_icon("shield-lock-fill", CORAL, height=0.72)

        # LEFT (Secondary): Extruded 3D Constitutional Law Folio
        folio_spine = Prism(dimensions=[0.24, 4.45, 0.30], fill_color=coral_c, fill_opacity=0.92, stroke_width=0)
        folio_spine.set_shade_in_3d(False)
        folio_cover = RoundedRectangle(
            corner_radius=0.16,
            width=4.54,
            height=4.45,
            fill_color="#261024",
            fill_opacity=0.96,
            stroke_color=coral_c,
            stroke_width=2.8,
        )
        folio_spine.next_to(folio_cover, RIGHT, buff=0.0)
        folio_pages = Prism(dimensions=[4.54, 0.14, 0.26], fill_color=C.CREAM, fill_opacity=0.72, stroke_width=0)
        folio_pages.set_shade_in_3d(False)
        folio_pages.next_to(folio_cover, DOWN, buff=0.03)
        l_icon = _ch04_icon("book-fill", CORAL, height=0.50)
        l_head = _ch04_lbl("نص الدستور", max_width=4.15, color="#FFD6DE", size=40, alignment="CENTER")
        l_bar = Line(ORIGIN, LEFT * 3.40, color=coral_c, stroke_width=2.6, stroke_opacity=0.80)
        l_b1 = _bullet("بقانون فقط", CORAL, 4.28, size=38)
        l_b2 = _bullet("بلا قيمة مضافة", CORAL, 4.28, size=38)
        l_inner = VGroup(l_icon, l_head, l_bar, rtl_stack(l_b1, l_b2, buff=0.20, aligned_edge=RIGHT)).arrange(DOWN, buff=0.20).align_to(folio_cover, ORIGIN)
        l_folio = VGroup(folio_spine, folio_cover, folio_pages, l_inner)

        row = rtl_row(r_phone, stop_badge, l_folio, buff=0.24)
        grid.place_in_body(row, header_mob=hdr, gap=0.18)
        show(
            self,
            "S23",
            plate_mob,
            None,
            [
                ("فرض", hdr, "rise"),
                ("ضرائب", r_phone, "rise"),
                ("رسوم", stop_badge, "pop"),
                ("بقانون", l_folio, "pop"),
            ],
            fg_motion=[
                ("float", p_plinth, {"amp": 0.02, "freq": 1.6}),
                ("pulse", stop_badge, {"base_opacity": 0.88, "amp": 0.12, "freq": 2.2, "scale_amp": 0.05}),
            ],
        )
        if getattr(self, "animate_mode", False):
            self.play(
                Indicate(stop_badge, scale_factor=1.22, color=coral_c),
                Circumscribe(l_folio, color=coral_c, fade_out=False),
                run_time=1.1,
                rate_func=EASE.expressive,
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
            size=38,
            alignment="RIGHT",
        )
        title_bar = Line(ORIGIN, LEFT * 2.40, color=coral_c, stroke_width=3.6, stroke_opacity=0.92)
        title_block = rtl_stack(title_mob, title_bar, buff=0.14, aligned_edge=RIGHT)

        speaker_name = _ch04_scaled_lbl("يوسف الكلابي", max_width=info_w, color=C.CREAM, size=29, alignment="RIGHT")
        speaker_sub = _ch04_scaled_lbl(
            "عضو مجلس النواب — تصريح 7 كانون الأول",
            max_width=info_w,
            color=C.GOLD_LIGHT,
            size=22,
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
            stroke_width=2.4,
        )
        brand_logos = VGroup(
            _ch04_brand_icon("facebook-f", "#4A9BFF", height=0.38),
            _ch04_brand_icon("instagram", "#FF6B9D", height=0.38),
            _ch04_brand_icon("tiktok", "#25F4EE", height=0.38),
        ).arrange(LEFT, buff=0.38)
        src_t1 = _ch04_scaled_lbl("إعلانات المنصات", max_width=2.68, color=C.GOLD_LIGHT, size=23, alignment="CENTER")
        src_t2 = _ch04_scaled_lbl("تمويل داخل العراق", max_width=2.68, color=C.CREAM, size=20, alignment="CENTER")
        src_in = VGroup(brand_logos, src_t1, src_t2).arrange(DOWN, buff=0.12)
        src_node = VGroup(src_bg, src_in)

        out_arr = Arrow(
            ORIGIN,
            LEFT * 0.72,
            buff=0.04,
            color=coral_c,
            stroke_width=4.0,
            max_tip_length_to_length_ratio=0.28,
        )

        offshore_bg = RoundedRectangle(
            corner_radius=0.16,
            width=2.86,
            height=1.60,
            fill_color="#241024",
            fill_opacity=0.95,
            stroke_color=coral_c,
            stroke_width=2.4,
        )
        offshore_bar = Line(ORIGIN, LEFT * 1.25, color=coral_c, stroke_width=3.4, stroke_opacity=0.92)
        offshore_t1 = _ch04_scaled_lbl("خارج العراق", max_width=2.64, color=C.CREAM, size=23, alignment="CENTER")
        offshore_t2 = _ch04_scaled_lbl("بلا مكاتب محلية", max_width=2.64, color=C.CREAM, size=20, alignment="CENTER")
        offshore_in = VGroup(offshore_bar, offshore_t1, offshore_t2).arrange(DOWN, buff=0.14)
        offshore = VGroup(offshore_bg, offshore_in)
        ad_strip = rtl_row(src_node, out_arr, offshore, buff=0.16)

        rule = Line(ORIGIN, LEFT * info_w, color=coral_c, stroke_width=2.0, stroke_opacity=0.68)
        b1 = _ch04_scaled_bullet("المنصات تعمل بلا مكاتب رسمية محلية", CORAL, info_w, size=24)
        b2 = _ch04_scaled_bullet("أموال الإعلانات تخرج بلا ضرائب محلية", CORAL, info_w, size=24)
        bullets_block = rtl_stack(b1, b2, buff=0.16, aligned_edge=RIGHT)

        secondary_block = rtl_stack(speaker_block, ad_strip, rule, bullets_block, buff=0.24, aligned_edge=RIGHT)
        left_col = rtl_stack(title_block, secondary_block, buff=0.62, aligned_edge=RIGHT)
        composition = rtl_row(portrait, left_col, buff=0.52)
        grid.place_in_body(composition, header_mob=None, strict=True)

        show(
            self,
            "S24",
            plate_mob,
            None,
            [
                ("إعلانات", title_block, "rise"),
                ("ميديا", Group(speaker_block, ad_strip), "rise"),
                ("بلا", portrait, "pop"),
                ("مكاتب", Group(rule, b1), "rise"),
                ("لبرّا", b2, "pop"),
            ],
        )
        if getattr(self, "animate_mode", False):
            self.play(
                LaggedStartMap(Indicate, brand_logos, scale_factor=1.18, color=gold_c, lag_ratio=0.14),
                ShowPassingFlash(out_arr.copy().set_color(gold_c), time_width=0.6),
                Indicate(offshore, scale_factor=1.10, color=coral_c),
                run_time=1.05,
                rate_func=EASE.expressive,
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
            self.lint_frame(min_font_size=20)


# ------------------------------------------------------------------ S25


class S25WhoPays(ShotScene):
    """Boxless 3-stage 3D pass-through chain: Receipt Fee -> Delivery Truck -> Citizen Wallet
    with unified consistent GOLD arrows and boxless coral takeaway strip."""

    def construct(self):
        plate_mob = _ch04_plate(
            "ch05_07/baghdad_path.jpg",
            darken=0.44,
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

        def _stage_node(
            icon_name: str,
            step_num: str,
            label_text: str,
            *,
            accent: str,
            num_color: str,
        ) -> VGroup:
            """Boxless 3D stage column: unboxed icon + bold step numeral + lighter label + 3D plinth."""
            col = ui_color(accent, C.BG)
            ico = _ch04_icon(icon_name, accent, height=0.68)
            num = shot_bignum(step_num, size=62, color=num_color)
            lbl = ar_title(
                label_text,
                size=38,
                color=text_color(C.CREAM, C.BG),
                max_width=2.95,
                alignment="CENTER",
                max_lines=1,
                strict_single_line=True,
                weight="NORMAL",
            )
            plinth = Prism(
                dimensions=[2.40, 0.11, 0.22],
                fill_color=col,
                fill_opacity=0.88,
                stroke_width=0,
            )
            plinth.set_shade_in_3d(False)
            col_grp = VGroup(ico, num, lbl, plinth).arrange(DOWN, buff=0.24)
            col_grp.ico = ico
            col_grp.num = num
            col_grp.lbl = lbl
            col_grp.plinth = plinth
            return col_grp

        s1 = _stage_node("receipt", "1", "رسم طلب", accent=GOLD, num_color=C.GOLD_LIGHT)
        arr1 = Arrow(
            ORIGIN,
            LEFT * 0.92,
            buff=0.04,
            color=gold_c,
            stroke_width=4.2,
            max_tip_length_to_length_ratio=0.30,
        )
        s2 = _stage_node("truck", "2", "شحن أغلى", accent=CORAL, num_color="#FFD6DE")
        arr2 = Arrow(
            ORIGIN,
            LEFT * 0.92,
            buff=0.04,
            color=gold_c,
            stroke_width=4.2,
            max_tip_length_to_length_ratio=0.30,
        )
        s3 = _stage_node("wallet2", "3", "المواطن", accent=TEAL, num_color=C.TEAL_LIGHT)

        chain = rtl_row(s1, arr1, s2, arr2, s3, buff=0.30)
        # Align all 3 stage elements on crisp horizontal baselines
        ico_y = float(s2.ico.get_center()[1])
        num_y = float(s2.num.get_center()[1])
        lbl_top_y = float(s2.lbl.get_top()[1])
        plinth_y = min(
            float(s1.plinth.get_center()[1]),
            float(s2.plinth.get_center()[1]),
            float(s3.plinth.get_center()[1]),
        )
        for st in (s1, s2, s3):
            _rel_offset(st.ico, UP * (ico_y - float(st.ico.get_center()[1])))
            _rel_offset(st.num, UP * (num_y - float(st.num.get_center()[1])))
            _rel_offset(st.lbl, UP * (lbl_top_y - float(st.lbl.get_top()[1])))
            _rel_offset(st.plinth, UP * (plinth_y - float(st.plinth.get_center()[1])))
        _rel_offset(arr1, UP * (num_y - float(arr1.get_center()[1])))
        _rel_offset(arr2, UP * (num_y - float(arr2.get_center()[1])))

        # Boxless bottom takeaway strip (vertical coral rail + unboxed warning icon + single-line copy)
        rule = Line(ORIGIN, LEFT * 11.10, color=coral_c, stroke_width=1.8, stroke_opacity=0.45)
        n_ico = _ch04_icon("exclamation-triangle-fill", CORAL, height=0.44)
        n_lbl = ar_title(
            "بلا ضمان يمنع انتقال الكلفة للمواطن",
            size=38,
            color=text_color(C.CREAM, C.BG),
            max_width=9.80,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
            weight="NORMAL",
        )
        n_rail = _accent_rail(max(0.52, float(n_lbl.height) + 0.08), coral_c, width=0.08)
        note_strip = rtl_stack(rule, rtl_row(n_rail, n_ico, n_lbl, buff=0.22), buff=0.24, aligned_edge=RIGHT)

        body = rtl_stack(chain, note_strip, buff=0.46, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.26)

        def _s25_motion(scene):
            attach_fg_float(scene, s1.plinth, amp=0.02, freq=1.6, phase=0.0)
            attach_fg_float(scene, s2.plinth, amp=0.02, freq=1.6, phase=1.0)
            attach_fg_float(scene, s3.plinth, amp=0.02, freq=1.6, phase=2.0)
            p1 = attach_fg_flow_packets(scene, arr1, color=GOLD, count=2, radius=0.055, speed=0.65)
            p2 = attach_fg_flow_packets(scene, arr2, color=GOLD, count=2, radius=0.055, speed=0.65)
            scene.add(p1, p2)
            return [p1, p2]

        show(
            self,
            "S25",
            plate_mob,
            None,
            [
                ("انفرض", hdr, "rise"),
                ("طلب", s1, "pop"),
                ("تنتقل", Group(arr1, s2), "pop"),
                ("المواطن", Group(arr2, s3, note_strip), "pop"),
            ],
            fg_motion=_s25_motion,
        )
        if getattr(self, "animate_mode", False):
            self.play(
                ShowPassingFlash(arr1.copy().set_color(gold_c), time_width=0.6),
                ShowPassingFlash(arr2.copy().set_color(gold_c), time_width=0.6),
                Circumscribe(s3, color=coral_c, fade_out=False),
                run_time=1.15,
                rate_func=EASE.expressive,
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

        # RIGHT (Primary): Real Iraqi Dinar Bundles Photo Card + Dominant Gold Cash Pill
        dinar_img = photo_card(
            "ch02_04/iraqi_dinar_bundles_crop.jpg",
            width=4.92,
            ratio=0.62,
            darken=0.92,
        )
        dinar_lbl = _pill_badge(
            "الدفع بالكاش",
            icon_name="cash-stack",
            accent=GOLD,
            max_width=4.92,
            height=0.80,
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
                    stroke_width=2.2,
                ),
                _ch04_icon(ico, col_k, height=0.44),
            )

        c_phone = _cod_chip("phone-fill", SKY)
        a1 = Arrow(ORIGIN, LEFT * 0.54, buff=0.04, color=gold_c, stroke_width=3.6, max_tip_length_to_length_ratio=0.30)
        c_truck = _cod_chip("truck", TEAL)
        a2 = Arrow(ORIGIN, LEFT * 0.54, buff=0.04, color=gold_c, stroke_width=3.6, max_tip_length_to_length_ratio=0.30)
        c_cash = _cod_chip("cash-stack", GOLD)
        cod_flow = rtl_row(c_phone, a1, c_truck, a2, c_cash, buff=0.12)

        panel_w = 5.20
        p_head = _ch04_lbl("شلون تنجمع؟", max_width=panel_w, color=C.GOLD_LIGHT, size=44)
        p_rule = Line(ORIGIN, LEFT * panel_w, color=gold_c, stroke_width=2.8, stroke_opacity=0.80)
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
        show(
            self,
            "S26",
            plate_mob,
            None,
            [
                ("بائع", hdr, "rise"),
                ("ياخذ", dinar_photo, "pop"),
                ("دفع", supporting_panel, "rise"),
                ("الاستلام", None, "none"),
            ],
        )
        if getattr(self, "animate_mode", False):
            self.play(
                ShowPassingFlash(a1.copy().set_color(teal_c), time_width=0.6),
                ShowPassingFlash(a2.copy().set_color(gold_c), time_width=0.6),
                Indicate(c_cash, scale_factor=1.18, color=gold_c),
                run_time=1.05,
                rate_func=EASE.expressive,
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
            focus=(0.50, 0.22),
        )

        # Left editorial column: crisp Main Title (38pt) + wide vertical gap (>=0.62) + smaller secondary block
        info_w = 7.05
        title_mob = _ch04_scaled_lbl(
            f"{REPORTED_SAVINGS_SHORT_AR} دولار: توفير؟",
            max_width=6.80,
            color=C.TEXT,
            size=38,
            alignment="RIGHT",
        )
        title_bar = Line(ORIGIN, LEFT * 2.40, color=gold_c, stroke_width=3.6, stroke_opacity=0.92)
        title_block = rtl_stack(title_mob, title_bar, buff=0.14, aligned_edge=RIGHT)

        speaker_name = _ch04_scaled_lbl("مصطفى الموسوي", max_width=info_w, color=C.CREAM, size=29, alignment="RIGHT")
        speaker_sub = _ch04_scaled_lbl(
            "تصريح 10 كانون الأول",
            max_width=info_w,
            color=C.GOLD_LIGHT,
            size=23,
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
            stroke_width=2.4,
        )
        save_bar = Line(ORIGIN, LEFT * 1.25, color=gold_c, stroke_width=3.4, stroke_opacity=0.92)
        save_in = VGroup(
            save_bar,
            _ch04_scaled_lbl("توفير إداري", max_width=2.56, color=C.GOLD_LIGHT, size=25, alignment="CENTER"),
            _ch04_scaled_lbl("خفض نفقات", max_width=2.56, color=C.CREAM, size=21, alignment="CENTER"),
        ).arrange(DOWN, buff=0.14)
        save_chip = VGroup(save_bg, save_in)

        neq_badge = _op_badge("≠", CORAL)

        rev_bg = RoundedRectangle(
            corner_radius=0.16,
            width=2.84,
            height=1.48,
            fill_color="#241024",
            fill_opacity=0.95,
            stroke_color=coral_c,
            stroke_width=2.4,
        )
        rev_bar = Line(ORIGIN, LEFT * 1.25, color=coral_c, stroke_width=3.4, stroke_opacity=0.92)
        rev_in = VGroup(
            rev_bar,
            _ch04_scaled_lbl("إيراد جديد", max_width=2.56, color=C.CREAM, size=25, alignment="CENTER"),
            _ch04_scaled_lbl("دخل للخزينة", max_width=2.56, color=C.CREAM, size=21, alignment="CENTER"),
        ).arrange(DOWN, buff=0.14)
        rev_chip = VGroup(rev_bg, rev_in)

        eq_strip = rtl_row(save_chip, neq_badge, rev_chip, buff=0.30)

        rule = Line(ORIGIN, LEFT * info_w, color=gold_c, stroke_width=2.0, stroke_opacity=0.68)
        b1 = _ch04_scaled_bullet("هل الوفورات سنوية أم لمرة واحدة؟", GOLD, info_w, size=24)
        b2 = _ch04_scaled_bullet("التوفير الإداري لا يساوي الإيراد الجديد", CORAL, info_w, size=24)
        bullets_block = rtl_stack(b1, b2, buff=0.18, aligned_edge=RIGHT)

        secondary_block = rtl_stack(speaker_block, eq_strip, rule, bullets_block, buff=0.26, aligned_edge=RIGHT)
        left_col = rtl_stack(title_block, secondary_block, buff=0.64, aligned_edge=RIGHT)
        composition = rtl_row(portrait, left_col, buff=0.52)
        grid.place_in_body(composition, header_mob=None, strict=True)

        show(
            self,
            "S27",
            plate_mob,
            None,
            [
                ("مية", title_block, "rise"),
                ("وخمسين", portrait, "pop"),
                ("مليون", Group(speaker_block, eq_strip), "rise"),
                ("توفير", Group(rule, bullets_block), "pop"),
            ],
            fg_motion=[
                ("pulse", neq_badge, {"base_opacity": 0.90, "amp": 0.10, "freq": 2.2}),
            ],
        )
        if getattr(self, "animate_mode", False):
            self.play(
                Indicate(neq_badge, scale_factor=1.24, color=coral_c),
                Circumscribe(save_chip, color=gold_c, fade_out=False),
                run_time=1.05,
                rate_func=EASE.expressive,
            )

    def tear_down(self):
        super(ShotScene, self).tear_down()
        if self.lint_enabled and self.mobjects:
            self.lint_frame(min_font_size=20)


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
            title_size=46,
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
        gross_bar = Prism(dimensions=[col_w - 0.15, 0.34, 0.20], fill_color=gold_c, fill_opacity=0.92, stroke_width=0)
        gross_bar.set_shade_in_3d(False)
        r_head = _ch04_scaled_lbl(
            "حجم المبيعات 100%",
            max_width=col_w,
            color=C.CREAM,
            size=32,
            alignment="RIGHT",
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
        r_col = rtl_row(_accent_rail(float(r_stack.height), gold_c, width=0.09), r_stack, buff=0.22, aligned_edge=UP)

        # CENTER: Clean directional funnel arrow with continuous live flow packets
        funnel_arr = Arrow(
            ORIGIN,
            LEFT * 0.86,
            buff=0.04,
            color=teal_c,
            stroke_width=4.4,
            max_tip_length_to_length_ratio=0.30,
        )

        # LEFT (Secondary): Boxless 20% Net Profit Slice + 15% Corporate Tax Column
        tax_hero = rtl_row(
            pct_value(CORPORATE_TAX_RATE_PERCENT, size=48, color=C.TEAL_LIGHT),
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
            corner_radius=0.09,
            width=col_w - 0.15,
            height=0.34,
            fill_color="#1A2636",
            fill_opacity=0.90,
            stroke_color=teal_c,
            stroke_width=1.6,
        )
        slice_fill = Prism(dimensions=[(col_w - 0.15) * 0.20, 0.30, 0.20], fill_color=teal_c, fill_opacity=0.96, stroke_width=0)
        slice_fill.set_shade_in_3d(False)
        slice_fill.align_to(slice_track, RIGHT).match_y(slice_track)
        slice_bar = VGroup(slice_track, slice_fill)

        l_head = _ch04_scaled_lbl(
            "الربح الصافي",
            max_width=col_w,
            color=C.CREAM,
            size=32,
            alignment="RIGHT",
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
        l_col = rtl_row(_accent_rail(float(l_stack.height), teal_c, width=0.09), l_stack, buff=0.22, aligned_edge=UP)

        row = rtl_row(r_col, funnel_arr, l_col, buff=0.34, aligned_edge=UP)
        _rel_offset(funnel_arr, UP * (float(gross_bar.get_center()[1]) - float(funnel_arr.get_center()[1])))
        grid.place_in_body(row, header_mob=hdr, gap=0.30)
        show(
            self,
            "S28",
            plate_mob,
            None,
            [
                ("خمسة", hdr, "rise"),
                ("مو", r_col, "rise"),
                ("أرباح", Group(funnel_arr, l_col), "pop"),
                ("صافي", None, "none"),
            ],
            fg_motion=[
                ("float", gross_bar, {"amp": 0.02, "freq": 1.4}),
                ("flow", funnel_arr, {"color": TEAL, "count": 2, "radius": 0.055, "speed": 0.65}),
            ],
        )
        if getattr(self, "animate_mode", False):
            self.play(
                ShowPassingFlash(funnel_arr.copy().set_color(teal_c), time_width=0.6),
                Indicate(slice_fill, scale_factor=1.18, color=teal_c),
                run_time=1.1,
                rate_func=EASE.expressive,
            )

    def tear_down(self):
        super(ShotScene, self).tear_down()
        if self.lint_enabled and self.mobjects:
            self.lint_frame(min_font_size=20)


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
                (f"هامش {ar_numeric_expr('10%')} (ضريبة {tax_pct})", PROFIT_TAX_LOW_MILLIONS, f"${PROFIT_TAX_LOW_MILLIONS}M", TEAL),
                (f"هامش {ar_numeric_expr('20%')} (ضريبة {tax_pct})", PROFIT_TAX_HIGH_MILLIONS, f"${PROFIT_TAX_HIGH_MILLIONS}M", GOLD),
                (f"فرض المستحيل ({ar_numeric_expr('100%')} ربح)", IMPOSSIBLE_TAX_CEILING_MILLIONS, f"${IMPOSSIBLE_TAX_CEILING_MILLIONS}M", CORAL),
            ],
            max_value=float(IMPOSSIBLE_TAX_CEILING_MILLIONS),
            width=11.20,
            bar_height=0.26,
            row_buff=0.16,
            label_size=38,
        )
        for _row in bars.rows:
            if getattr(_row, "value_mob", None) is not None:
                _row.value_mob.set_color(C.CREAM)
        formula_pill = _pill_badge(
            f"ضريبة الأرباح: {PROFIT_TAX_LOW_MILLIONS} إلى {PROFIT_TAX_HIGH_MILLIONS} مليون دولار",
            icon_name="graph-up-arrow",
            accent=TEAL,
            max_width=11.20,
            height=0.82,
        )
        body = rtl_stack(bars, formula_pill, buff=0.20, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.16)
        show(
            self,
            "S29",
            plate_mob,
            None,
            [
                ("خمسة", hdr, "rise"),
                ("هامش", bars.rows[0], "rise"),
                ("ضريبة", None, "none"),
                ("الناتج", bars.rows[1], "rise"),
                ("مليون", None, "none"),
                ("عشرين", Group(bars.rows[2], formula_pill), "pop"),
            ],
        )
        if getattr(self, "animate_mode", False):
            self.play(
                Indicate(bars.rows[0], scale_factor=1.04, color=ui_color(TEAL, C.BG)),
                Indicate(bars.rows[1], scale_factor=1.04, color=ui_color(GOLD, C.BG)),
                Circumscribe(formula_pill, color=ui_color(TEAL, C.BG), fade_out=False),
                run_time=1.15,
                rate_func=EASE.expressive,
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
            title_size=46,
        )
        gauge = radial_gauge_3d(
            pct_of_b / 100.0,
            outer_radius=1.42,
            inner_radius=1.00,
            center_label=f"{pct_of_b}%",
            subtitle="من المليار",
            label_size=56,
            subtitle_size=38,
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
            height=0.34,
            label_size=38,
        )
        if getattr(pbar, "value_mob", None) is not None:
            pbar.value_mob.set_color(C.CREAM)

        # Boxless coral shortfall callout (zero pill frame)
        short_lbl = ar_title(
            f"نقص {shortfall} مليون دولار",
            size=42,
            color="#FFD6DE",
            max_width=6.30,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        short_rail = _accent_rail(max(0.56, float(short_lbl.height) + 0.06), coral_c, width=0.09)
        short_callout = rtl_row(short_rail, short_lbl, buff=0.22, aligned_edge=UP)

        sub_lbl = ar_title(
            f"بفرض {ar_numeric_expr('100%')} ربحاً صافياً",
            size=38,
            color=C.CREAM,
            max_width=6.60,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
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
        )
        show(
            self,
            "S29b",
            plate_mob,
            None,
            [
                ("المستحيل", hdr, "rise"),
                ("ثمانمية", Group(pbar, gauge), "pop"),
                ("أقل", Group(short_callout, sub_lbl), "pop"),
            ],
            fg_motion=[
                ("float", gauge, {"amp": 0.03, "freq": 1.4}),
                ("pulse", short_rail, {"base_opacity": 0.85, "amp": 0.15, "freq": 2.2}),
            ],
        )
        if getattr(self, "animate_mode", False):
            self.play(
                Circumscribe(short_callout, color=coral_c, fade_out=False),
                Indicate(gauge, scale_factor=1.05, color=ui_color(GOLD, C.BG)),
                run_time=1.1,
                rate_func=EASE.expressive,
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
