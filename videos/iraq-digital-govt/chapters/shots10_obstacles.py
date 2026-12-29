"""Chapter 10 (S77-S86) — digital obstacles, payment gateway fees & governance.

Rich documentary motion-graphics build: concrete Manim visual objects in every shot
(realistic smartphone upload UI with signal-drop waves & error alert, 3 live
infrastructure gauges [bandwidth speedometer, disconnected server rack, training ring],
digital-to-paper conveyor & stamp reversal machine, checkout payment terminal UI with
blocked Stripe/PayPal vs active local terminal, payment calculators with live dinar
deduction bars, smart card vs QR scanner matrix, zero-fee shield & threshold slider,
3-channel hardware comparison dashboard, WooCommerce/Shopify e-commerce circuit hub,
broken escrow dispute bridge, 3D isometric AI server rack with live spinning cooling
fans & cloud uplink, 4-agency governance radar sweep, and dual 2:3 portraits with
animated slogan audio waveform) with continuous multi-layered Manim animations.
"""
from __future__ import annotations

from functools import partial
import math
from pathlib import Path

import numpy as np
from episode_facts import (
    QI_INTL_COMMISSION_HIGH_PCT,
    QI_INTL_COMMISSION_LOW_PCT,
    QI_LOCAL_COMMISSION_PCT,
    QI_SMALL_TICKET_THRESHOLD_AR,
    QI_TXN_CAP_IQD_AR,
)
from manim import (
    DOWN,
    LEFT,
    ORIGIN,
    RIGHT,
    UP,
    AnnularSector,
    Arc,
    Arrow,
    Circle,
    DashedLine,
    Dot,
    Flash,
    Group,
    ImageMobject,
    Indicate,
    LaggedStart,
    Line,
    MoveAlongPath,
    Polygon,
    Prism,
    Rectangle,
    Rotate,
    RoundedRectangle,
    ShowPassingFlash,
    SVGMobject,
    UpdateFromAlphaFunc,
    VGroup,
)

from chapters._helpers import (
    ar_paragraph,
    ar_title,
    bar_chart_rtl,
    ch08_plate as plate,
    cine_graph_hud as cine,
    framed_portrait_clean,
    gauge_rtl,
    pct_value,
    progress_bar_rtl,
    rtl_grid,
    rtl_row,
    rtl_stack,
)
from components import ShotScene
from components.arabic import ar, ar_numeric_expr
from components.badges import divider
from components.charts import animate_speedometer_gauge, speedometer_gauge
from components.icons import load_icon
from components.layout import v_hairline as _ch10_hairline
from components.realmedia import bg, card, enforce_uniform_portrait_dimensions
from components.shot_helpers import (
    _pulse_seq,
    play_rehook_beat as _play_rehook_beat,
    shot_big as big,
)
from components.tokens import C, EASE
from pipeline.common import CORAL, GOLD, GREEN, SKY, TEAL, VIOLET

CREAM = C.CREAM
SOFT = C.TEXT_SOFT
HAIRLINE = "#B8A6D9"
PANEL_BG = "#160C2E"
PANEL_ALT = "#1E113D"
_PRODUCTS_DIR = Path(__file__).resolve().parents[3] / "assets" / "products"


def _fa_brand_logo(name: str, color: str, height: float = 0.44, bg_color: str = PANEL_ALT):
    """Load a crisp official brand vector SVG from assets/icons/fa_pro/brands."""
    return load_icon(
        name,
        pack="fa_pro",
        style="brands",
        color=color,
        height=height,
        bg=bg_color,
        enforce_wcag=True,
    )


def _product_logo(filename: str, height: float = 0.44):
    """Load an ultra-high-res official product logo (SVG or transparent PNG) from assets/products/."""
    path = _PRODUCTS_DIR / filename
    mob = SVGMobject(str(path)) if path.suffix.lower() == ".svg" else ImageMobject(str(path))
    mob.scale_to_fit_height(height)
    return mob


def _brand_lockup(logo, label, *, rtl: bool = True, buff: float = 0.18, scale_ratio: float = 1.33):
    """Align an un-circled product logo at ~1.33x text height on exact horizontal center line."""
    target_h = max(0.42, float(label.height) * scale_ratio)
    logo.scale_to_fit_height(target_h)
    if rtl:
        return rtl_row(logo, label, buff=buff, aligned_edge=ORIGIN)
    cls = VGroup if isinstance(logo, SVGMobject) else Group
    return cls(logo, label).arrange(RIGHT, buff=buff, aligned_edge=ORIGIN)

play_rehook_beat = partial(
    _play_rehook_beat,
    cue_key="rehook.ch10_peak_payoff",
    text="الاختبار الأهم: معاملتك بالموبايل",
    accent=GOLD,
    icon_name="phone-fill",
    bottom_buff=1.55,
)


def _metric_unit_line(num_text: str, unit_text: str, accent: str, *, num_size: int = 72, unit_size: int = 40) -> VGroup:
    """Strict single-line Arabic RTL hero metric + unit lockup (digits RIGHT, unit LEFT)."""
    num_mob = ar(num_text, size=num_size, color=accent)
    unit_mob = ar(unit_text, size=unit_size, color=CREAM)
    return rtl_row(num_mob, unit_mob, buff=0.18, aligned_edge=DOWN)


def _deduction_split_bar(fee_frac: float, fee_color: str, width: float = 4.45, height: float = 0.24) -> VGroup:
    """Strictly proportional split bar: TEAL retained-share portion + distinct accent fee slice (zero floor clamp)."""
    ratio = max(0.0, min(1.0, float(fee_frac)))
    gap = 0.04 if 0.0 < ratio < 1.0 else 0.0
    usable = max(0.2, float(width) - gap)
    fee_w = max(0.025, usable * ratio) if ratio > 0.0 else 0.0
    keep_w = max(0.05, usable - fee_w)
    keep_bar = Prism(dimensions=[keep_w, height, 0.16], fill_color=TEAL, fill_opacity=0.90, stroke_width=0)
    keep_bar.set_shade_in_3d(False)
    fee_bar = Prism(dimensions=[max(0.025, fee_w), height, 0.20], fill_color=fee_color, fill_opacity=0.98, stroke_width=0)
    fee_bar.set_shade_in_3d(False)
    grp = rtl_row(keep_bar, fee_bar, buff=gap)
    grp.keep_bar = keep_bar
    grp.fee_bar = fee_bar
    return grp


def _fan_blades(radius: float = 0.34, color: str = VIOLET) -> VGroup:
    """Spinning 4-blade cooling fan mobject."""
    ring = Circle(radius=radius, color=color, fill_color=PANEL_BG, fill_opacity=0.92, stroke_width=2.6)
    blades = VGroup()
    for k in range(4):
        ang = k * math.pi / 2.0
        b = AnnularSector(
            inner_radius=radius * 0.22,
            outer_radius=radius * 0.86,
            start_angle=ang,
            angle=math.pi / 3.4,
            fill_color=color,
            fill_opacity=0.85,
            stroke_width=0,
        )
        blades.add(b)
    hub = Circle(radius=radius * 0.22, color=CREAM, fill_color=color, fill_opacity=1.0, stroke_width=1.5)
    grp = VGroup(ring, blades, hub)
    grp.blades = blades
    return grp


class S77AppBreaksDayOne(ShotScene):
    """Realistic Smartphone App Mockup with live stalled 31% upload UI, signal-drop waves & error state."""

    def construct(self):
        p = bg(
            "ch11_14/s118_savings_150m_dollars.jpg",
            darken=0.36,
            tint=0.54,
            scrims=(("top", 0.90, 0.42), ("bottom", 0.92, 0.52)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "معاملتك تنقطع بنص الطريق",
            accent=CORAL,
            title_size=60,
        )

        # RIGHT: Realistic Smartphone Mockup with Real Photo Preview + Signal-Drop Arcs + Stalled 31% Bar
        notch = RoundedRectangle(corner_radius=0.06, width=0.72, height=0.12, fill_color="#090414", fill_opacity=1.0, stroke_width=0)
        wifi_arcs = VGroup(*[
            Arc(radius=0.14 + 0.11 * i, start_angle=math.pi / 4.0, angle=math.pi / 2.0, color=CORAL, stroke_width=2.8)
            for i in range(3)
        ])
        wifi_x1 = Line(np.array([-0.12, 0.12, 0.0]), np.array([0.12, -0.12, 0.0]), color=GOLD, stroke_width=3.2).match_x(wifi_arcs).match_y(wifi_arcs)
        wifi_x2 = Line(np.array([0.12, 0.12, 0.0]), np.array([-0.12, -0.12, 0.0]), color=GOLD, stroke_width=3.2).match_x(wifi_arcs).match_y(wifi_arcs)
        wifi_grp = VGroup(wifi_arcs, wifi_x1, wifi_x2)

        phone_photo = card(
            "ch08_10/phone_upload_crop.jpg",
            width=1.96,
            ratio=0.76,
            darken=0.92,
            tint=0.08,
            rim=(242, 159, 172),
        )
        mini_track = Rectangle(width=1.92, height=0.16, fill_color=PANEL_ALT, fill_opacity=1.0, stroke_width=0)
        mini_fill = Rectangle(width=1.92 * 0.31, height=0.16, fill_color=CORAL, fill_opacity=0.98, stroke_width=0)
        mini_fill.align_to(mini_track, RIGHT).match_y(mini_track)
        mini_bar = VGroup(mini_track, mini_fill)

        err_pill = RoundedRectangle(corner_radius=0.10, width=1.92, height=0.40, fill_color=CORAL, fill_opacity=0.22, stroke_color=CORAL, stroke_width=2.4)
        err_ring = Circle(radius=0.12, color=CORAL, fill_color=CORAL, fill_opacity=0.95, stroke_width=0)
        err_bars = VGroup(
            Line(LEFT * 0.45, RIGHT * 0.45, color=CORAL, stroke_width=3.8),
            Line(LEFT * 0.25, RIGHT * 0.25, color=GOLD, stroke_width=2.8),
        ).arrange(DOWN, buff=0.07)
        err_inner = rtl_row(err_ring, err_bars, buff=0.18).match_x(err_pill).match_y(err_pill)
        err_badge = VGroup(err_pill, err_inner)

        phone_inner = Group(notch, wifi_grp, phone_photo, mini_bar, err_badge).arrange(DOWN, buff=0.14)
        chassis = RoundedRectangle(
            corner_radius=0.26, width=2.48, height=3.65,
            fill_color=PANEL_BG, fill_opacity=0.96, stroke_color=CORAL, stroke_width=3.6,
        ).match_x(phone_inner).match_y(phone_inner)
        phone_ui = Group(chassis, phone_inner)

        # LEFT: Stalled Upload Telemetry + Narrative + Full-width 3D Progress Bar
        pct_hero = pct_value("31", size=72, color=CORAL)
        stall_lbl = ar_title("توقّف الرفع", size=38, color=CREAM, max_width=4.0, alignment="RIGHT", strict_single_line=True)
        stat_row = rtl_row(pct_hero, stall_lbl, buff=0.24, aligned_edge=DOWN)
        body_txt = ar_paragraph(
            "ترفع مستمسكاتك فينقطع\nالاتصال بمنتصف المعاملة",
            max_width=6.60,
            size=38,
            color=CREAM,
            alignment="RIGHT",
            line_buff=0.18,
        )
        pbar = progress_bar_rtl(
            "رفع المستمسكات",
            0.31,
            value_text="31%",
            is_percent=True,
            color=CORAL,
            width=6.60,
            height=0.18,
            label_size=38,
        )
        left_col = Group(stat_row, body_txt, pbar).arrange(DOWN, buff=0.22, aligned_edge=RIGHT)

        layout = rtl_row(phone_ui, left_col, buff=0.58)
        grid.place_in_body(layout, header_mob=hdr, gap=0.60)

        def pre_go(scene):
            play_rehook_beat(scene, cue_key="rehook.ch10_peak_payoff")

        def go(scene):
            r_edge = mini_fill.get_right()[0]
            w_final = mini_fill.width
            scene.play(
                UpdateFromAlphaFunc(
                    mini_fill,
                    lambda m, a: m.stretch_to_fit_width(max(0.05, w_final * a)).align_to([r_edge, 0, 0], RIGHT),
                    run_time=1.05,
                    rate_func=EASE.enter,
                ),
                LaggedStart(*[Indicate(arc, color=GOLD, scale_factor=1.18) for arc in wifi_arcs], lag_ratio=0.18, run_time=1.15),
                Indicate(err_badge, color=CORAL, scale_factor=1.12, run_time=0.95),
            )

        cine(self, p, None, [hdr, phone_ui, left_col], pre_motion=pre_go, motion=go)


class S78ThreeObstacles(ShotScene):
    """3 Animated Infrastructure Gauges: Bandwidth Speedometer | Disconnected Server Rack | Training Progress Ring."""

    def construct(self):
        p = plate("s78_internet_legacy_training.jpg", darken=0.40, tint=0.50)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "ثلاث عقبات على الأرض",
            accent=GOLD,
            title_size=60,
        )

        # 1. RIGHT: Bandwidth Speedometer Gauge (الإنترنت)
        net_gauge = speedometer_gauge(
            22,
            "الإنترنت",
            value_text="ضعيف",
            is_percent=False,
            radius=1.08,
            size="compact",
            color=CORAL,
            value_size=40,
            label_size=38,
        )
        net_sub = ar_title("اتصال متقطع", size=38, color=SOFT, max_width=3.6, alignment="CENTER", strict_single_line=True)
        col1 = Group(net_gauge, net_sub).arrange(DOWN, buff=0.12)

        # 2. CENTER: Disconnected Server Rack Cluster (الأنظمة)
        def _mini_rack(col: str) -> VGroup:
            box = RoundedRectangle(corner_radius=0.08, width=0.92, height=1.55, fill_color=PANEL_BG, fill_opacity=0.94, stroke_color=col, stroke_width=2.6)
            slots = VGroup(*[
                Rectangle(width=0.66, height=0.14, fill_color=col, fill_opacity=0.72, stroke_width=0)
                for _ in range(4)
            ]).arrange(DOWN, buff=0.14).match_x(box).match_y(box)
            return VGroup(box, slots)

        rack_r = _mini_rack(SKY)
        rack_l = _mini_rack(SKY)
        racks_pair = rtl_row(rack_r, rack_l, buff=0.95)
        broken_link = DashedLine(rack_r.get_left(), rack_l.get_right(), color=CORAL, stroke_width=3.6, dash_length=0.14)
        bx1 = Line(np.array([-0.14, 0.14, 0.0]), np.array([0.14, -0.14, 0.0]), color=CORAL, stroke_width=4.0).match_x(broken_link).match_y(broken_link)
        bx2 = Line(np.array([0.14, 0.14, 0.0]), np.array([-0.14, -0.14, 0.0]), color=CORAL, stroke_width=4.0).match_x(broken_link).match_y(broken_link)
        sys_visual = VGroup(racks_pair, broken_link, bx1, bx2)
        sys_head = ar_title("الأنظمة", size=38, color=SKY, max_width=3.6, alignment="CENTER", strict_single_line=True)
        sys_sub = ar_title("دوائر منفصلة", size=38, color=SOFT, max_width=3.6, alignment="CENTER", strict_single_line=True)
        col2 = VGroup(sys_visual, sys_head, sys_sub).arrange(DOWN, buff=0.18)

        # 3. LEFT: 3D Training Progress Ring (التدريب)
        train_ring = gauge_rtl(
            28,
            "التدريب",
            max_value=100.0,
            value_text="28%",
            is_percent=True,
            radius=1.08,
            color=GOLD,
            value_size=46,
            label_size=38,
            tilt_deg=14,
        )
        train_sub = ar_title("تأهيل محدود", size=38, color=SOFT, max_width=3.6, alignment="CENTER", strict_single_line=True)
        col3 = Group(train_ring, train_sub).arrange(DOWN, buff=0.12)

        d1 = _ch10_hairline(height=3.40)
        d2 = _ch10_hairline(height=3.40)
        row = rtl_row(col1, d1, col2, d2, col3, buff=0.34, aligned_edge=DOWN)
        grid.place_in_body(row, header_mob=hdr, gap=0.60)

        def go(scene):
            pkt = Dot(point=rack_r.get_left(), radius=0.075, color=SKY)
            scene.play(
                animate_speedometer_gauge(net_gauge, 22, start_value=68, run_time=1.05),
                MoveAlongPath(pkt, Line(rack_r.get_left(), broken_link.get_center()), run_time=0.85),
                Indicate(VGroup(bx1, bx2), color=CORAL, scale_factor=1.35, run_time=0.95),
                Indicate(train_ring.arc, color=GOLD, scale_factor=1.06, run_time=1.0),
            )

        cine(self, p, None, [hdr, col1, d1, col2, d2, col3], motion=go)


class S79ElectronicThenPaper(ShotScene):
    """Animated Digital-to-Paper Conveyor / Printer / Stamp Reversal Machine."""

    def construct(self):
        p = plate("phone_paper_fix.jpg", darken=0.44, tint=0.46)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "من الموبايل… ترجع للورق",
            accent=CORAL,
            title_size=60,
        )

        # RIGHT: Digital Smartphone Screen Node (إلكتروني أولاً)
        chip = RoundedRectangle(corner_radius=0.06, width=0.68, height=0.52, fill_color=TEAL, fill_opacity=0.25, stroke_color=TEAL, stroke_width=2.4)
        p_bars = VGroup(*[Line(LEFT * 0.45, RIGHT * 0.45, color=TEAL, stroke_width=2.8) for _ in range(3)]).arrange(DOWN, buff=0.14)
        phone_in = VGroup(chip, p_bars).arrange(DOWN, buff=0.34)
        phone_box = RoundedRectangle(corner_radius=0.18, width=1.65, height=2.35, fill_color=PANEL_BG, fill_opacity=0.95, stroke_color=TEAL, stroke_width=3.2).match_x(phone_in).match_y(phone_in)
        r_head = ar_title("إلكتروني أولاً", size=38, color=C.TEAL_LIGHT, max_width=3.6, alignment="CENTER", strict_single_line=True)
        r_sub = ar_title("رفع بالموبايل", size=38, color=CREAM, max_width=3.6, alignment="CENTER", strict_single_line=True)
        right_unit = VGroup(VGroup(phone_box, phone_in), r_head, r_sub).arrange(DOWN, buff=0.16)

        # CENTER: Geared Conveyor Belt + Reversal Arrow
        belt_top = Line(RIGHT * 1.45 + UP * 0.16, LEFT * 1.45 + UP * 0.16, color=GOLD, stroke_width=4.0)
        belt_bot = Line(RIGHT * 1.45 + DOWN * 0.16, LEFT * 1.45 + DOWN * 0.16, color=GOLD, stroke_width=4.0)
        rollers = VGroup(*[
            Circle(arc_center=[x, 0.0, 0.0], radius=0.16, color=GOLD, fill_color=PANEL_BG, fill_opacity=1.0, stroke_width=2.8)
            for x in (-1.25, 0.0, 1.25)
        ])
        doc_pkt = RoundedRectangle(corner_radius=0.04, width=0.42, height=0.52, fill_color=TEAL, fill_opacity=0.92, stroke_color=CREAM, stroke_width=1.8).next_to(belt_top, UP, buff=0.08)
        belt_asm = VGroup(doc_pkt, belt_top, rollers, belt_bot)
        rev_arrow = Arrow(RIGHT * 1.35, LEFT * 1.35, color=CORAL, stroke_width=4.5)
        rev_lbl = ar_title("تراجع للورق", size=38, color="#FFC8D4", max_width=3.2, alignment="CENTER", strict_single_line=True)
        conveyor = VGroup(belt_asm, rev_arrow, rev_lbl).arrange(DOWN, buff=0.22)

        # LEFT: Physical Paper Stack + Ink Stamp (يعود للورق)
        p_lines = VGroup(*[Line(LEFT * 0.52, RIGHT * 0.52, color=HAIRLINE, stroke_width=2.5, stroke_opacity=0.55) for _ in range(4)]).arrange(DOWN, buff=0.20)
        stamp_mark = Circle(radius=0.34, color=CORAL, fill_color=CORAL, fill_opacity=0.24, stroke_width=3.0)
        paper_in = VGroup(p_lines, stamp_mark).arrange(DOWN, buff=0.24)
        paper_front = Rectangle(width=1.65, height=2.20, fill_color=PANEL_BG, fill_opacity=0.96, stroke_color=CORAL, stroke_width=3.2).match_x(paper_in).match_y(paper_in)
        paper_back = Rectangle(width=1.78, height=2.32, fill_color=PANEL_ALT, fill_opacity=0.55, stroke_color=CORAL, stroke_width=1.8).match_x(paper_front).match_y(paper_front)
        l_head = ar_title("يعود للورق", size=38, color="#FFC8D4", max_width=3.85, alignment="CENTER", strict_single_line=True)
        l_sub = ar_title("ازدواجية العمل", size=38, color=CREAM, max_width=3.85, alignment="CENTER", strict_single_line=True)
        left_unit = VGroup(VGroup(paper_back, paper_front, paper_in), l_head, l_sub).arrange(DOWN, buff=0.16)

        diagram = rtl_row(right_unit, conveyor, left_unit, buff=0.28, aligned_edge=UP)
        grid.place_in_body(diagram, header_mob=hdr, gap=0.60)

        def go(scene):
            track = Line(belt_top.get_start() + UP * 0.30, belt_top.get_end() + UP * 0.30)
            scene.play(
                MoveAlongPath(doc_pkt, track, run_time=1.15, rate_func=EASE.standard),
                *[Rotate(r, angle=math.pi * 1.5, about_point=r.get_center(), run_time=1.15) for r in rollers],
            )
            scene.play(
                Indicate(stamp_mark, color=CORAL, scale_factor=1.35, run_time=0.70),
                ShowPassingFlash(rev_arrow.copy().set_stroke(GOLD, width=6.0), time_width=0.5, run_time=0.85),
            )

        cine(self, p, None, [hdr, right_unit, conveyor, left_unit], motion=go)


class S80GatewaysUnavailable(ShotScene):
    """Realistic Checkout Payment Terminal UI showing Blocked Stripe/PayPal vs Active Local Gateway."""

    def construct(self):
        p = plate("s80_global_payment_gateways.jpg", darken=0.44, tint=0.46)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "بوابات الدفع العالمية مغلقة",
            accent=CORAL,
            title_size=60,
        )

        # RIGHT: Global Checkout Window with Blocked Stripe & PayPal rows
        r_title = ar_title("البوابات العالمية", size=38, color=VIOLET, max_width=4.6, alignment="RIGHT", strict_single_line=True)

        def _blocked_row(brand: str, icon_name: str, brand_color: str) -> VGroup:
            b_lbl = ar_title(brand, size=38, color=SKY, max_width=2.1, alignment="LEFT", strict_single_line=True, allow_latin=True)
            icon_h = max(0.42, float(b_lbl.height) * 1.33)
            b_logo = _fa_brand_logo(icon_name, brand_color, height=icon_h, bg_color=PANEL_ALT)
            brand_grp = VGroup(b_logo, b_lbl).arrange(RIGHT, buff=0.18, aligned_edge=ORIGIN)
            half = icon_h / 2.0
            xl1 = Line(np.array([-half, half, 0.0]), np.array([half, -half, 0.0]), color=CORAL, stroke_width=4.2)
            xl2 = Line(np.array([half, half, 0.0]), np.array([-half, -half, 0.0]), color=CORAL, stroke_width=4.2)
            x_ic = VGroup(xl1, xl2)
            row_h = max(0.78, float(brand_grp.height) + 0.24, float(x_ic.height) + 0.24)
            row_bg = RoundedRectangle(corner_radius=0.10, width=4.55, height=row_h, fill_color=PANEL_ALT, fill_opacity=0.95, stroke_color=CORAL, stroke_width=2.0)
            gap_w = max(0.45, 3.88 - float(brand_grp.width) - float(x_ic.width))
            inner_row = VGroup(brand_grp, x_ic).arrange(RIGHT, buff=gap_w, aligned_edge=ORIGIN).match_x(row_bg).match_y(row_bg)
            return VGroup(row_bg, inner_row)

        stripe_row = _blocked_row("Stripe", "stripe-s", "#8B86FF")
        paypal_row = _blocked_row("PayPal", "paypal", "#38B6FF")
        r_status = ar_title("غير مدعومة بالعراق", size=38, color=CORAL, max_width=4.95, alignment="RIGHT", strict_single_line=True)
        r_inner = rtl_stack(r_title, stripe_row, paypal_row, r_status, buff=0.18, aligned_edge=RIGHT)

        # LEFT: Active Local Payment Terminal Panel
        l_title = ar_title("البوابات المحلية", size=38, color=TEAL, max_width=4.2, alignment="RIGHT", strict_single_line=True)
        # POS Card Chip + Contactless Signal Wave
        card_body = RoundedRectangle(corner_radius=0.10, width=2.20, height=1.12, fill_color=PANEL_ALT, fill_opacity=0.96, stroke_color=TEAL, stroke_width=2.6)
        gold_chip = RoundedRectangle(corner_radius=0.04, width=0.46, height=0.34, fill_color=GOLD, fill_opacity=0.88, stroke_width=0)
        sig_arcs = VGroup(*[
            Arc(radius=0.14 + 0.11 * i, start_angle=-math.pi / 4.0, angle=math.pi / 2.0, color=TEAL, stroke_width=2.6)
            for i in range(3)
        ])
        card_in = VGroup(sig_arcs, gold_chip).arrange(RIGHT, buff=0.48).match_x(card_body).match_y(card_body)
        pos_card = VGroup(card_body, card_in)
        l_item1 = ar_title("تعمل بعمولة بيع", size=38, color=CREAM, max_width=4.2, alignment="RIGHT", strict_single_line=True)
        l_item2 = ar_title("مرخصة محلياً", size=38, color=TEAL, max_width=4.2, alignment="RIGHT", strict_single_line=True)
        l_inner = rtl_stack(l_title, pos_card, l_item1, l_item2, buff=0.18, aligned_edge=RIGHT)

        panel_h = max(r_inner.height, l_inner.height) + 0.64
        r_panel = RoundedRectangle(
            corner_radius=0.18,
            width=r_inner.width + 0.72,
            height=panel_h,
            fill_color=PANEL_BG,
            fill_opacity=0.92,
            stroke_color=CORAL,
            stroke_width=2.8,
        )
        r_inner.match_x(r_panel).match_y(r_panel)
        global_ui = VGroup(r_panel, r_inner)

        l_panel = RoundedRectangle(
            corner_radius=0.18,
            width=max(l_inner.width + 0.72, 4.90),
            height=panel_h,
            fill_color=PANEL_BG,
            fill_opacity=0.92,
            stroke_color=TEAL,
            stroke_width=2.8,
        )
        l_inner.match_x(l_panel).match_y(l_panel)
        local_ui = VGroup(l_panel, l_inner)

        comp = rtl_row(global_ui, local_ui, buff=0.44)
        grid.place_in_body(comp, header_mob=hdr, gap=0.60)

        def go(scene):
            scene.play(
                Indicate(stripe_row, color=CORAL, scale_factor=1.05, run_time=0.65),
                Indicate(paypal_row, color=CORAL, scale_factor=1.05, run_time=0.65),
                LaggedStart(*[Indicate(a, color=GOLD, scale_factor=1.25) for a in sig_arcs], lag_ratio=0.18, run_time=1.05),
                ShowPassingFlash(l_panel.copy().set_stroke(GOLD, width=5.5), time_width=0.45, run_time=1.0),
            )

        cine(self, p, None, [hdr, global_ui, local_ui], motion=go)


class S81CommissionCap(ShotScene):
    """Official Gateway Rate Terminal («الدفع بواسطة كي») + Animated 3D Horizontal Bar Chart."""

    def construct(self):
        p = plate("s81_gateway_commission_cap.jpg", darken=0.38, tint=0.50)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "عمولات بوابة الدفع الرسمية",
            accent=GOLD,
            title_size=60,
        )

        # RIGHT: Clean Boxless Official Gateway Rate Column with Slim Right Gold Accent Rule
        r_head_lbl = ar_title("الدفع بواسطة كي", size=38, color=C.GOLD_LIGHT, max_width=4.70, alignment="RIGHT", strict_single_line=True)
        r_head = _brand_lockup(_product_logo("qi.svg"), r_head_lbl, rtl=True, buff=0.14)
        r_rule = divider(color=GOLD, width=4.65, stroke_width=2.6, opacity=0.75)
        rate1 = ar_title(f"محلي: {ar_numeric_expr(QI_LOCAL_COMMISSION_PCT)}", size=38, color=C.TEAL_LIGHT, max_width=4.55, alignment="RIGHT", strict_single_line=True)

        intl_range = f"{ar_numeric_expr(QI_INTL_COMMISSION_LOW_PCT)} – {ar_numeric_expr(QI_INTL_COMMISSION_HIGH_PCT)}"
        rate2 = ar_title(f"دولي: {intl_range}", size=38, color=CREAM, max_width=4.55, alignment="RIGHT", strict_single_line=True)
        r_inner = rtl_stack(r_head, r_rule, rate1, rate2, buff=0.30, aligned_edge=RIGHT)
        accent_rule = Line(
            UP * (r_inner.height / 2.0 + 0.16),
            DOWN * (r_inner.height / 2.0 + 0.16),
            color=GOLD,
            stroke_width=5.0,
        )
        terminal = rtl_row(accent_rule, r_inner, buff=0.18)

        # LEFT: True-3D Horizontal RTL Bar Chart
        chart = bar_chart_rtl(
            [
                ("محلي · كي", 1.0, QI_LOCAL_COMMISSION_PCT, C.TEAL_LIGHT),
                ("دولي · أدنى", 2.0, QI_INTL_COMMISSION_LOW_PCT, C.GOLD_LIGHT),
                ("دولي · أعلى", 2.75, QI_INTL_COMMISSION_HIGH_PCT, "#FFC8D4"),
            ],
            max_value=3.5,
            width=5.00,
            bar_height=0.22,
            row_buff=0.18,
            label_size=38,
            is_percent=True,
            show_scale_axis=True,
        )
        layout = rtl_row(terminal, chart, buff=0.48)
        grid.place_in_body(layout, header_mob=hdr, gap=0.60)

        def go(scene):
            anims = []
            for r in chart.rows:
                fill_m = r.fill
                r_x = fill_m.get_right()[0]
                w0 = fill_m.width
                anims.append(
                    UpdateFromAlphaFunc(
                        fill_m,
                        lambda m, a, rx=r_x, wf=w0: m.stretch_to_fit_width(max(0.06, wf * a)).align_to([rx, 0, 0], RIGHT),
                        run_time=1.0,
                        rate_func=EASE.enter,
                    )
                )
            scene.play(LaggedStart(*anims, lag_ratio=0.18, run_time=1.35))
            scene.play(ShowPassingFlash(accent_rule.copy().set_stroke(TEAL, width=6.5), time_width=0.5, run_time=0.85))

        cine(self, p, None, [hdr, terminal, chart], motion=go)


class S81bSaleEffect(ShotScene):
    """Live 100,000 IQD Payment Calculator & Animated Coin/Dinar Deduction Split Bars."""

    def construct(self):
        p = plate("s81b_international_sale_fee.jpg", darken=0.56, tint=0.52)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "أثر العمولة على 100,000 دينار",
            accent=GOLD,
            title_size=58,
        )

        # RIGHT: 2,000 دينار calculator panel with strictly proportional 2% deduction split bar
        r_hero = _metric_unit_line("2,000", "دينار", GOLD, num_size=70, unit_size=38)
        r_rate = ar_title(f"دولي · {ar_numeric_expr(QI_INTL_COMMISSION_LOW_PCT)}", size=38, color=C.GOLD_LIGHT, max_width=4.6, alignment="RIGHT", strict_single_line=True)
        r_bar = _deduction_split_bar(0.02, GOLD, width=4.65, height=0.24)
        r_rem = ar_title("يبقى 98,000 دينار", size=38, color=C.TEAL_LIGHT, max_width=4.6, alignment="RIGHT", strict_single_line=True)
        right_col = rtl_stack(r_hero, r_rate, r_bar, r_rem, buff=0.18, aligned_edge=RIGHT)

        # LEFT: 2,750 دينار calculator panel with strictly proportional 2.75% deduction split bar
        l_hero = _metric_unit_line("2,750", "دينار", CORAL, num_size=70, unit_size=38)
        l_rate = ar_title(f"دولي · {ar_numeric_expr(QI_INTL_COMMISSION_HIGH_PCT)}", size=38, color="#FFC8D4", max_width=4.6, alignment="RIGHT", strict_single_line=True)
        l_bar = _deduction_split_bar(0.0275, CORAL, width=4.65, height=0.24)
        l_rem = ar_title("يبقى 97,250 دينار", size=38, color=C.TEAL_LIGHT, max_width=4.6, alignment="RIGHT", strict_single_line=True)
        left_col = rtl_stack(l_hero, l_rate, l_bar, l_rem, buff=0.18, aligned_edge=RIGHT)

        vdiv = _ch10_hairline(height=2.85)
        cols = rtl_row(right_col, vdiv, left_col, buff=0.52)

        foot_rule = divider(color=TEAL, width=10.8, stroke_width=2.0, opacity=0.45)
        setup_lbl = big("التنصيب والربط: مجاناً · بلا اشتراك معلن", size=38, color=C.TEAL_LIGHT)
        setup_note = _brand_lockup(_product_logo("qi.svg"), setup_lbl, rtl=True, buff=0.18)
        footer = Group(foot_rule, setup_note).arrange(DOWN, buff=0.16, aligned_edge=RIGHT)

        body = Group(cols, footer).arrange(DOWN, buff=0.34)
        grid.place_in_body(body, header_mob=hdr, gap=0.60, valign="BOTTOM")

        def go(scene):
            scene.play(
                Indicate(r_bar.fee_bar, color=GOLD, scale_factor=1.22, run_time=0.85),
                Indicate(l_bar.fee_bar, color=CORAL, scale_factor=1.22, run_time=0.85),
                _pulse_seq((r_hero, l_hero), scale=1.06, run_time=0.95),
            )

        cine(self, p, None, [hdr, right_col, vdiv, left_col, footer], motion=go)


class S81cPlanLimits(ShotScene):
    """Animated Gateway Cap Meter («الدفع بواسطة كي») vs Mini-App Stacked Fee Frame (SuperQi)."""

    def construct(self):
        p = plate("market_baghdad.jpg", darken=0.40, tint=0.50)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "سقف البوابة والتطبيق المصغّر",
            accent=GOLD,
            title_size=60,
        )

        # RIGHT: Gateway Cap Meter Panel («الدفع بواسطة كي»)
        r_head = ar_title("سقف البوابة", size=38, color=C.TEAL_LIGHT, max_width=4.65, alignment="RIGHT", strict_single_line=True)
        r_brand_lbl = ar_title("الدفع بواسطة كي", size=38, color=C.GOLD_LIGHT, max_width=4.75, alignment="RIGHT", strict_single_line=True)
        r_brand = _brand_lockup(_product_logo("qi.svg"), r_brand_lbl, rtl=True, buff=0.16)
        cap_meter = progress_bar_rtl(
            QI_TXN_CAP_IQD_AR,
            0.01,
            value_text="1%",
            is_percent=True,
            color=GOLD,
            width=4.50,
            height=0.22,
            label_size=38,
        )
        if getattr(cap_meter, "value_mob", None) is not None:
            cap_meter.value_mob.set_color(CREAM)
        r_rate = ar_title(f"محلي: {ar_numeric_expr(QI_LOCAL_COMMISSION_PCT)}", size=38, color=CREAM, max_width=4.65, alignment="RIGHT", strict_single_line=True)
        r_inner = Group(r_head, r_brand, cap_meter, r_rate).arrange(DOWN, buff=0.18, aligned_edge=RIGHT)

        # LEFT: Mini-App Frame (SuperQi) with Proportional Stacked Fee Layer Bars (1% gateway vs up to 6% platform)
        mini_range = f"{ar_numeric_expr('2%')} إلى {ar_numeric_expr('6%')}"
        l_head = ar_title("تطبيق مصغّر", size=38, color=C.TEXT_LAVENDER, max_width=4.65, alignment="RIGHT", strict_single_line=True)
        l_brand_lbl = ar_title("SuperQi", size=38, color=CREAM, max_width=4.65, alignment="RIGHT", strict_single_line=True, allow_latin=True)
        l_brand = _brand_lockup(_product_logo("superqi.png"), l_brand_lbl, rtl=False, buff=0.16)
        layer_gw = Prism(dimensions=[0.62, 0.22, 0.16], fill_color=TEAL, fill_opacity=0.94, stroke_width=0)
        layer_gw.set_shade_in_3d(False)
        layer_pl = Prism(dimensions=[3.72, 0.22, 0.16], fill_color=VIOLET, fill_opacity=0.94, stroke_width=0)
        layer_pl.set_shade_in_3d(False)
        stack_bar = rtl_row(layer_gw, layer_pl, buff=0.06)
        l_gw = ar_title(f"بوابة: {ar_numeric_expr('1%')}", size=38, color=CREAM, max_width=4.65, alignment="RIGHT", strict_single_line=True)
        l_plat = ar_title(f"منصة: {mini_range}", size=38, color=CREAM, max_width=4.65, alignment="RIGHT", strict_single_line=True)
        l_inner = Group(l_head, l_brand, stack_bar, l_gw, l_plat).arrange(DOWN, buff=0.14, aligned_edge=RIGHT)

        r_panel_w = float(r_inner.width) + 0.40
        l_panel_w = max(float(l_inner.width) + 0.40, 4.95)
        panel_h = max(r_inner.height, l_inner.height) + 0.60
        r_panel = RoundedRectangle(corner_radius=0.18, width=r_panel_w, height=panel_h, fill_color=PANEL_BG, fill_opacity=0.92, stroke_color=TEAL, stroke_width=2.8)
        r_inner.match_x(r_panel).match_y(r_panel)
        right_unit = Group(r_panel, r_inner)

        l_panel = RoundedRectangle(corner_radius=0.18, width=l_panel_w, height=panel_h, fill_color=PANEL_BG, fill_opacity=0.92, stroke_color=VIOLET, stroke_width=2.8)
        l_inner.match_x(l_panel).match_y(l_panel)
        left_unit = Group(l_panel, l_inner)

        comp = rtl_row(right_unit, left_unit, buff=0.28)
        grid.place_in_body(comp, header_mob=hdr, gap=0.60)

        def go(scene):
            scene.play(
                Indicate(cap_meter.fill, color=GOLD, scale_factor=1.06, run_time=0.90),
                Indicate(layer_pl, color=GOLD, scale_factor=1.08, run_time=0.90),
                ShowPassingFlash(l_panel.copy().set_stroke(GOLD, width=5.5), time_width=0.45, run_time=1.0),
            )

        cine(self, p, None, [hdr, right_unit, left_unit], motion=go)


class S81dLocal(ShotScene):
    """Animated Smart Card vs QR Scanner Matrix Deduction Visual («الدفع بواسطة كي · محفظة كي»)."""

    def construct(self):
        p = plate("s81d_local_card_sale.jpg", darken=0.56, tint=0.50)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "ثانياً: المحلي والمحفظة",
            accent=TEAL,
            title_size=60,
        )

        # RIGHT: Smart Card Graphic + 1,000 دينار + deduction bar
        card_icon = RoundedRectangle(corner_radius=0.08, width=1.25, height=0.80, fill_color=PANEL_ALT, fill_opacity=0.96, stroke_color=TEAL, stroke_width=2.6)
        chip = RoundedRectangle(corner_radius=0.03, width=0.28, height=0.22, fill_color=GOLD, fill_opacity=0.90, stroke_width=0).match_x(card_icon).match_y(card_icon)
        card_grp = VGroup(card_icon, chip)
        r_hero = _metric_unit_line("1,000", "دينار", TEAL, num_size=68, unit_size=38)
        r_top = rtl_row(card_grp, r_hero, buff=0.24)
        r_lbl = ar_title("بطاقة محلية", size=38, color=C.TEAL_LIGHT, max_width=4.8, alignment="RIGHT", strict_single_line=True)
        r_rem = ar_title("يبقى 99,000", size=38, color=CREAM, max_width=4.8, alignment="RIGHT", strict_single_line=True)
        r_bar = _deduction_split_bar(0.01, GOLD, width=4.80, height=0.20)
        right_col = rtl_stack(r_top, r_lbl, r_rem, r_bar, buff=0.12, aligned_edge=RIGHT)

        # LEFT: QR Matrix Graphic + Scanline + 500 دينار + strictly proportional 0.5% deduction bar
        qr_frame = RoundedRectangle(corner_radius=0.08, width=0.86, height=0.86, fill_color=PANEL_ALT, fill_opacity=0.96, stroke_color=SKY, stroke_width=2.6)
        qr_sq = VGroup(
            Rectangle(width=0.20, height=0.20, fill_color=SKY, fill_opacity=0.95, stroke_width=0),
            Rectangle(width=0.20, height=0.20, fill_color=SKY, fill_opacity=0.95, stroke_width=0),
            Rectangle(width=0.20, height=0.20, fill_color=SKY, fill_opacity=0.95, stroke_width=0),
            Rectangle(width=0.16, height=0.16, fill_color=GOLD, fill_opacity=0.95, stroke_width=0),
        ).arrange_in_grid(rows=2, cols=2, buff=0.14).match_x(qr_frame).match_y(qr_frame)
        qr_scan = Line(qr_frame.get_left() + RIGHT * 0.08, qr_frame.get_right() + LEFT * 0.08, color=GOLD, stroke_width=2.8).match_x(qr_frame).match_y(qr_frame)
        qr_grp = VGroup(qr_frame, qr_sq, qr_scan)
        l_hero = _metric_unit_line("500", "دينار", SKY, num_size=68, unit_size=38)
        l_top = rtl_row(qr_grp, l_hero, buff=0.24)
        l_lbl = ar_title("بطاقة بالرمز", size=38, color=CREAM, max_width=4.8, alignment="RIGHT", strict_single_line=True)
        l_rem = ar_title("يبقى 99,500", size=38, color=CREAM, max_width=4.8, alignment="RIGHT", strict_single_line=True)
        l_bar = _deduction_split_bar(0.005, CORAL, width=4.80, height=0.20)
        left_col = rtl_stack(l_top, l_lbl, l_rem, l_bar, buff=0.12, aligned_edge=RIGHT)

        vdiv = _ch10_hairline(height=2.45)
        cols = rtl_row(right_col, vdiv, left_col, buff=0.44)

        foot_rule = divider(color=TEAL, width=10.8, stroke_width=2.0, opacity=0.45)
        foot_l1_txt = ar_title("الدفع بواسطة كي · محفظة كي", size=38, color=C.TEAL_LIGHT, max_width=10.0, alignment="RIGHT", strict_single_line=True)
        foot_l1 = _brand_lockup(_product_logo("qi.svg"), foot_l1_txt, rtl=True, buff=0.18)
        foot_l2 = ar_title(
            f"كي {ar_numeric_expr('0%')} · محلي {ar_numeric_expr('0.5%')}",
            size=38,
            color=C.GOLD_LIGHT,
            max_width=10.8,
            alignment="RIGHT",
            strict_single_line=True,
        )
        footer = Group(foot_rule, foot_l1, foot_l2).arrange(DOWN, buff=0.12, aligned_edge=RIGHT)

        body = Group(cols, footer).arrange(DOWN, buff=0.28)
        grid.place_in_body(body, header_mob=hdr, gap=0.60, valign="BOTTOM")

        def go(scene):
            xl = qr_frame.get_left()[0] + 0.08
            xr = qr_frame.get_right()[0] - 0.08
            yt = qr_frame.get_top()[1] - 0.12
            yb = qr_frame.get_bottom()[1] + 0.12
            scene.play(
                UpdateFromAlphaFunc(
                    qr_scan,
                    lambda m, a: m.put_start_and_end_on(
                        [xl, yt - (yt - yb) * abs(math.sin(a * math.pi)), 0.0],
                        [xr, yt - (yt - yb) * abs(math.sin(a * math.pi)), 0.0],
                    ),
                    run_time=1.15,
                ),
                Indicate(chip, color=GOLD, scale_factor=1.25, run_time=0.95),
                _pulse_seq((r_bar.fee_bar, l_bar.fee_bar), scale=1.15, run_time=0.95),
            )

        cine(self, p, None, [hdr, right_col, vdiv, left_col, footer], motion=go)


class S81d2Small(ShotScene):
    """Animated Zero-Fee Shield & Threshold Slider (0 د.ع under 5,000 د.ع) + Onboarding Checklist."""

    def construct(self):
        p = plate("s81d2_small_ticket_fee.jpg", darken=0.44, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "ثالثاً: العمليات الصغيرة",
            accent=TEAL,
            title_size=60,
        )

        # RIGHT: Glowing Zero-Fee Shield + Threshold Slider
        shield = Polygon(
            np.array([0.0, 0.72, 0.0]),
            np.array([0.62, 0.45, 0.0]),
            np.array([0.52, -0.22, 0.0]),
            np.array([0.0, -0.72, 0.0]),
            np.array([-0.52, -0.22, 0.0]),
            np.array([-0.62, 0.45, 0.0]),
            color=GREEN,
            fill_color=GREEN,
            fill_opacity=0.18,
            stroke_width=3.6,
        )
        shield_0 = ar("0", size=62, color=GREEN).match_x(shield).match_y(shield)
        shield_grp = VGroup(shield, shield_0)
        r_hero = _metric_unit_line("0", "د.ع", GREEN, num_size=76, unit_size=40)
        r_top = rtl_row(shield_grp, r_hero, buff=0.28)
        r_sub = ar_title(f"جوه {QI_SMALL_TICKET_THRESHOLD_AR}", size=38, color=CREAM, max_width=4.8, alignment="RIGHT", strict_single_line=True)
        slider_track = Line(RIGHT * 2.2, LEFT * 2.2, color=HAIRLINE, stroke_width=4.0)
        slider_green = Line(RIGHT * 2.2, RIGHT * 0.2, color=GREEN, stroke_width=6.0)
        slider_knob = Circle(arc_center=RIGHT * 0.9, radius=0.14, color=GREEN, fill_color=CREAM, fill_opacity=1.0, stroke_width=3.0)
        slider = VGroup(slider_track, slider_green, slider_knob)
        right_col = rtl_stack(r_top, slider, r_sub, buff=0.22, aligned_edge=RIGHT)

        # LEFT: Merchant Onboarding Checklist Window (شروط الربط)
        l_head = ar_title("شروط الربط", size=38, color=SKY, max_width=5.2, alignment="RIGHT", strict_single_line=True)
        chk_rows = VGroup(
            *[
                ar_title(item_txt, size=38, color=CREAM, max_width=4.8, alignment="RIGHT", strict_single_line=True)
                for item_txt in ("موقع إلكتروني", "سياسة إرجاع", "تحقق ثلاثي")
            ]
        )
        chk_rows.arrange(DOWN, buff=0.20, aligned_edge=RIGHT)
        left_col = rtl_stack(l_head, chk_rows, buff=0.24, aligned_edge=RIGHT)

        vdiv = _ch10_hairline(height=2.85)
        top_row = rtl_row(right_col, vdiv, left_col, buff=0.48)

        foot_rule = divider(color=TEAL, width=10.8, stroke_width=2.0, opacity=0.45)
        qi_tag_txt = ar_title("الدفع بواسطة كي · محفظة كي", size=38, color=TEAL, max_width=9.8, alignment="RIGHT", strict_single_line=True)
        qi_tag = _brand_lockup(_product_logo("qi.svg"), qi_tag_txt, rtl=True, buff=0.18)
        footer = Group(foot_rule, qi_tag).arrange(DOWN, buff=0.14, aligned_edge=RIGHT)

        body = Group(top_row, footer).arrange(DOWN, buff=0.32)
        grid.place_in_body(body, header_mob=hdr, gap=0.60, valign="BOTTOM")

        def go(scene):
            scene.play(
                slider_knob.animate.shift(RIGHT * 0.55),
                Indicate(shield_grp, color=GREEN, scale_factor=1.14, run_time=0.95),
                LaggedStart(*[Indicate(r, color=TEAL, scale_factor=1.06) for r in chk_rows], lag_ratio=0.20, run_time=1.05),
            )
            scene.play(slider_knob.animate.shift(LEFT * 0.55), run_time=0.45)

        cine(self, p, None, [hdr, right_col, vdiv, left_col, footer], motion=go)


class S81eAlternatives(ShotScene):
    """3-Channel Comparative Payment Hardware Dashboard («الدفع بواسطة كي» | «محفظة كي» | SuperQi)."""

    def construct(self):
        p = plate("s81e_merchant_alternatives.jpg", darken=0.40, tint=0.50)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "قنوات كي للتاجر",
            accent=GOLD,
            title_size=62,
        )

        intl_range = f"{ar_numeric_expr(QI_INTL_COMMISSION_LOW_PCT)}–{ar_numeric_expr(QI_INTL_COMMISSION_HIGH_PCT)}"
        mini_range = f"{ar_numeric_expr('2%')} إلى {ar_numeric_expr('6%')}"

        def _channel_row(
            heading: str,
            rate_lines: list[str],
            accent: str,
            bar_frac: float,
            *,
            logo_file: str,
            allow_latin: bool = False,
        ) -> tuple[Group, Prism]:
            logo_mob = _product_logo(logo_file, height=0.58)
            h_mob = ar_title(heading, size=40, color=accent, max_width=4.65, alignment="RIGHT", strict_single_line=True, allow_latin=allow_latin)
            brand_grp = rtl_row(logo_mob, h_mob, buff=0.22)

            bar_w = 4.65
            track = Prism(dimensions=[bar_w, 0.18, 0.12], fill_color=PANEL_ALT, fill_opacity=0.95, stroke_width=0)
            track.set_shade_in_3d(False)
            fill = Prism(dimensions=[max(0.26, bar_w * bar_frac), 0.18, 0.18], fill_color=accent, fill_opacity=0.96, stroke_width=0)
            fill.set_shade_in_3d(False).align_to(track, RIGHT).match_y(track)
            bar_grp = VGroup(track, fill)

            right_inner = rtl_stack(brand_grp, bar_grp, buff=0.14, aligned_edge=RIGHT)
            brand_slot = Rectangle(width=5.45, height=1.02, fill_opacity=0, stroke_opacity=0)
            right_inner.align_to(brand_slot, RIGHT).match_y(brand_slot)
            right_cell = Group(brand_slot, right_inner)

            rate_mobs = [
                ar_title(txt, size=38, color=CREAM, max_width=4.45, alignment="RIGHT", strict_single_line=True)
                for txt in rate_lines
            ]
            rate_inner = rtl_stack(*rate_mobs, buff=0.08, aligned_edge=RIGHT)
            rate_slot = Rectangle(width=4.45, height=1.02, fill_opacity=0, stroke_opacity=0)
            rate_inner.align_to(rate_slot, RIGHT).match_y(rate_slot)
            left_cell = Group(rate_slot, rate_inner)

            vsep = _ch10_hairline(height=0.96)
            return rtl_row(right_cell, vsep, left_cell, buff=0.38), fill

        r1, b1 = _channel_row("الدفع بواسطة كي", [f"محلي: {ar_numeric_expr('1%')}", f"دولي: {intl_range}"], C.TEAL_LIGHT, 0.48, logo_file="qi.svg")
        r2, b2 = _channel_row("محفظة كي", [f"كي: {ar_numeric_expr('0%')}", f"محلي: {ar_numeric_expr('0.5%')}"], C.GOLD_LIGHT, 0.14, logo_file="qi.svg")
        r3, b3 = _channel_row("SuperQi", [f"بوابة: {ar_numeric_expr('1%')}", f"منصة: {mini_range}"], "#B8E6FF", 0.92, logo_file="superqi.png", allow_latin=True)

        h1 = divider(color=GOLD, width=10.65, stroke_width=1.8, opacity=0.36)
        h2 = divider(color=GOLD, width=10.65, stroke_width=1.8, opacity=0.36)
        table = rtl_stack(r1, h1, r2, h2, r3, buff=0.14, aligned_edge=RIGHT)
        grid.place_in_body(table, header_mob=hdr, gap=0.28)

        def go(scene):
            anims = []
            for b in (b1, b2, b3):
                rx = b.get_right()[0]
                wf = b.width
                anims.append(
                    UpdateFromAlphaFunc(
                        b,
                        lambda m, a, r_x=rx, w_f=wf: m.stretch_to_fit_width(max(0.08, w_f * a)).align_to([r_x, 0, 0], RIGHT),
                        run_time=1.05,
                        rate_func=EASE.enter,
                    )
                )
            scene.play(LaggedStart(*anims, lag_ratio=0.20, run_time=1.35))

        cine(self, p, None, [hdr, r1, h1, r2, h2, r3], motion=go)


class S82EcommerceSystem(ShotScene):
    """Animated E-Commerce Store Dashboard (WooCommerce · Shopify) Wired to 4 Regulatory Circuit Modules."""

    def construct(self):
        p = plate("s82_ecommerce_regulation_2025.jpg", darken=0.42, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "نظام التجارة 4 لسنة 2025",
            accent=GOLD,
            title_size=60,
        )

        # Top E-Commerce Storefront Browser Bar with Official WooCommerce & Shopify Brand Vector Logos
        store_bar = RoundedRectangle(corner_radius=0.14, width=10.80, height=0.84, fill_color=PANEL_BG, fill_opacity=0.94, stroke_color=TEAL, stroke_width=2.6)
        stores_lbl = ar_title("متاجر:", size=38, color=C.TEAL_LIGHT, max_width=2.2, alignment="RIGHT", strict_single_line=True)
        woo_lbl = ar_title("WooCommerce", size=38, color=CREAM, max_width=4.2, alignment="LEFT", strict_single_line=True, allow_latin=True)
        woo_lockup = _brand_lockup(_product_logo("woocommerce.svg"), woo_lbl, rtl=False, buff=0.14)
        dot_sep = ar("·", size=38, color=CREAM)
        shop_lbl = ar_title("Shopify", size=38, color=CREAM, max_width=2.8, alignment="LEFT", strict_single_line=True, allow_latin=True)
        shop_logo = _fa_brand_logo("shopify", "#95BF47", height=max(0.42, float(shop_lbl.height) * 1.33), bg_color=PANEL_BG)
        shop_lockup = _brand_lockup(shop_logo, shop_lbl, rtl=False, buff=0.14)
        plat_band = rtl_row(stores_lbl, woo_lockup, dot_sep, shop_lockup, buff=0.22, aligned_edge=ORIGIN).match_x(store_bar).match_y(store_bar)
        store_hub = VGroup(store_bar, plat_band)

        # 4 Connected Regulatory Circuit Modules (2x2)
        mod_specs = [
            ("التراخيص", "ضوابط التاجر", GREEN, "#86EFAC"),
            ("المستهلك", "ضوابط الحماية", SKY, "#B8E6FF"),
            ("البيانات", "ضوابط قطاعية", VIOLET, "#E2D9FF"),
            ("الضريبة", "غير منشورة", CORAL, "#FFD1D9"),
        ]
        modules = []
        for title_txt, desc_txt, border_col, txt_col in mod_specs:
            box = RoundedRectangle(corner_radius=0.14, width=5.15, height=1.52, fill_color=PANEL_BG, fill_opacity=0.90, stroke_color=border_col, stroke_width=2.6)
            t_mob = ar_title(title_txt, size=38, color=txt_col, max_width=4.4, alignment="RIGHT", strict_single_line=True)
            d_mob = ar_title(desc_txt, size=38, color=CREAM, max_width=4.4, alignment="RIGHT", strict_single_line=True)
            col_in = rtl_stack(t_mob, d_mob, buff=0.12, aligned_edge=RIGHT)
            col_in.next_to(box.get_right() + LEFT * 0.34 + DOWN * 0.04, LEFT, buff=0)
            modules.append(VGroup(box, col_in))

        row_top = rtl_row(modules[0], modules[1], buff=0.38)
        row_bot = rtl_row(modules[2], modules[3], buff=0.38)
        mod_grid = VGroup(row_top, row_bot).arrange(DOWN, buff=0.18)

        body = VGroup(store_hub, mod_grid).arrange(DOWN, buff=0.20)
        grid.place_in_body(body, header_mob=hdr, gap=0.44)

        # Glowing circuit traces from Store Hub down to both columns
        trace_r = Line([modules[0].get_center()[0], store_bar.get_bottom()[1], 0], [modules[0].get_center()[0], row_top.get_top()[1], 0], color=TEAL, stroke_width=3.5)
        trace_l = Line([modules[1].get_center()[0], store_bar.get_bottom()[1], 0], [modules[1].get_center()[0], row_top.get_top()[1], 0], color=TEAL, stroke_width=3.5)
        traces = VGroup(trace_r, trace_l)

        def go(scene):
            d_r = Dot(point=trace_r.get_start(), radius=0.08, color=GOLD)
            d_l = Dot(point=trace_l.get_start(), radius=0.08, color=GOLD)
            scene.play(
                MoveAlongPath(d_r, trace_r, run_time=0.75),
                MoveAlongPath(d_l, trace_l, run_time=0.75),
                LaggedStart(*[ShowPassingFlash(m[0].copy().set_stroke(GOLD, width=5.5), time_width=0.5) for m in modules], lag_ratio=0.18, run_time=1.35),
            )
            scene.play(Indicate(modules[3], color=CORAL, scale_factor=1.06, run_time=0.75))

        cine(self, p, None, [hdr, store_hub, traces, mod_grid], motion=go)


class S83NoDisputeMechanism(ShotScene):
    """Animated Broken Escrow / Dispute Bridge Between Merchant (التاجر) & Buyer (المشتري)."""

    def construct(self):
        p = plate("s83_payment_dispute_gap.jpg", darken=0.44, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "منو يحسم نزاع الدفع؟",
            accent=CORAL,
            title_size=60,
        )

        # RIGHT: Merchant Store Node (التاجر)
        r_head = ar_title("التاجر", size=38, color=GOLD, max_width=3.4, alignment="CENTER", strict_single_line=True)
        r_body = ar_paragraph("حماية بلا مسار تحكيم", max_width=3.45, size=38, color=CREAM, alignment="RIGHT", line_buff=0.16)
        r_in = VGroup(r_head, r_body).arrange(DOWN, buff=0.18)

        # LEFT: Buyer Wallet Node (المشتري)
        l_head = ar_title("المشتري", size=38, color=SKY, max_width=3.4, alignment="CENTER", strict_single_line=True)
        l_body = ar_paragraph("استرجاع بآلية غير واضحة", max_width=3.45, size=38, color=CREAM, alignment="RIGHT", line_buff=0.16)
        l_in = VGroup(l_head, l_body).arrange(DOWN, buff=0.18)

        box_w = max(3.75, r_in.width + 0.56, l_in.width + 0.56)
        box_h = max(2.90, r_in.height + 0.64, l_in.height + 0.64)
        r_node = RoundedRectangle(corner_radius=0.16, width=box_w, height=box_h, fill_color=PANEL_BG, fill_opacity=0.92, stroke_color=GOLD, stroke_width=3.0)
        r_in.match_x(r_node).match_y(r_node)
        merchant = VGroup(r_node, r_in)

        # CENTER: Broken Escrow Bridge with Un-circled Glowing Coral '?' Gap
        seg_r = Line(RIGHT * 1.35, RIGHT * 0.42, color=GOLD, stroke_width=5.5)
        seg_l = Line(LEFT * 1.35, LEFT * 0.42, color=SKY, stroke_width=5.5)
        gap_q = ar("؟", size=64, color=CORAL)
        pkt_r = Dot(point=seg_r.point_from_proportion(0.5), radius=0.09, color=GOLD)
        pkt_l = Dot(point=seg_l.point_from_proportion(0.5), radius=0.09, color=SKY)
        bridge = VGroup(seg_r, seg_l, gap_q, pkt_r, pkt_l)

        l_node = RoundedRectangle(corner_radius=0.16, width=box_w, height=box_h, fill_color=PANEL_BG, fill_opacity=0.92, stroke_color=SKY, stroke_width=3.0)
        l_in.match_x(l_node).match_y(l_node)
        buyer = VGroup(l_node, l_in)

        comp = rtl_row(merchant, bridge, buyer, buff=0.22)
        grid.place_in_body(comp, header_mob=hdr, gap=0.60)

        def go(scene):
            scene.play(
                MoveAlongPath(pkt_r, seg_r, run_time=0.95, rate_func=EASE.enter),
                MoveAlongPath(pkt_l, seg_l, run_time=0.95, rate_func=EASE.enter),
            )
            scene.play(
                Flash(gap_q.get_center(), color=CORAL, line_length=0.26, flash_radius=0.52, run_time=0.65),
                Indicate(gap_q, color=CORAL, scale_factor=1.24, run_time=0.75),
            )

        cine(self, p, None, [hdr, merchant, bridge, buyer], motion=go)


class S84AiNeedsGround(ShotScene):
    """3D Isometric AI Server Rack with Live Spinning Cooling Fans, Power Bars & Cloud Uplink."""

    def construct(self):
        p = plate("s84_ai_power_cooling_compute.jpg", darken=0.42, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الذكاء يحتاج أرضية فعلية",
            accent=GOLD,
            title_size=60,
        )

        # CENTER: 3D Isometric AI Server Rack with Spinning Cooling Fans & Cloud Uplink
        blades = VGroup()
        leds = VGroup()
        for col in (TEAL, SKY, GOLD, VIOLET):
            sl = Rectangle(width=1.78, height=0.26, fill_color=PANEL_ALT, fill_opacity=0.98, stroke_color=col, stroke_width=1.8)
            led = Circle(arc_center=sl.get_right() + LEFT * 0.14, radius=0.06, color=col, fill_color=col, fill_opacity=1.0, stroke_width=0)
            blades.add(VGroup(sl, led))
            leds.add(led)
        blades.arrange(DOWN, buff=0.14)
        fan1 = _fan_blades(radius=0.32, color=VIOLET)
        fan2 = _fan_blades(radius=0.32, color=SKY)
        fans_row = rtl_row(fan1, fan2, buff=0.24)
        rack_inner = VGroup(blades, fans_row).arrange(DOWN, buff=0.22)
        chassis = Prism(dimensions=[2.25, 2.75, 0.55], fill_color=PANEL_BG, fill_opacity=0.96, stroke_color=GOLD, stroke_width=2.2)
        chassis.set_shade_in_3d(False).match_x(rack_inner).match_y(rack_inner)
        uplink_arc = Arc(radius=0.55, start_angle=0.2, angle=math.pi - 0.4, color=SKY, stroke_width=3.5).next_to(chassis, UP, buff=0.08)
        rack_unit = VGroup(chassis, rack_inner, uplink_arc)

        # RIGHT & LEFT 4 Grounded Pillars wired directly to the AI Rack
        def _pillar_tag(title: str, q_txt: str, col: str) -> VGroup:
            h = ar_title(title, size=38, color=col, max_width=3.4, alignment="RIGHT", strict_single_line=True)
            q = ar_title(q_txt, size=38, color=CREAM, max_width=3.4, alignment="RIGHT", strict_single_line=True)
            return rtl_stack(h, q, buff=0.08, aligned_edge=RIGHT)

        r_top = _pillar_tag("البيانات", "محلية؟", TEAL)
        r_bot = _pillar_tag("الكهرباء", "مستمرة؟", GOLD)
        right_col = rtl_stack(r_top, r_bot, buff=0.95, aligned_edge=RIGHT)

        l_top = _pillar_tag("السحابة", "مفتوحة؟", SKY)
        l_bot = _pillar_tag("التبريد", "صناعي؟", VIOLET)
        left_col = rtl_stack(l_top, l_bot, buff=0.95, aligned_edge=RIGHT)

        layout = rtl_row(right_col, rack_unit, left_col, buff=0.65)
        grid.place_in_body(layout, header_mob=hdr, gap=0.60)

        def go(scene):
            scene.play(
                Rotate(fan1.blades, angle=math.pi * 2.0, about_point=fan1.get_center(), run_time=1.45, rate_func=EASE.standard),
                Rotate(fan2.blades, angle=-math.pi * 2.0, about_point=fan2.get_center(), run_time=1.45, rate_func=EASE.standard),
                LaggedStart(*[Indicate(d, color=CREAM, scale_factor=1.6) for d in leds], lag_ratio=0.18, run_time=1.45),
                ShowPassingFlash(uplink_arc.copy().set_stroke(GOLD, width=6.0), time_width=0.5, run_time=1.2),
            )

        cine(self, p, None, [hdr, right_col, rack_unit, left_col], motion=go)


class S85WhoIsResponsible(ShotScene):
    """Animated 4-Agency Governance Radar / Compass with Live 360° Rotating Sweep Beam."""

    def construct(self):
        p = plate("s85_four_authorities_mandate.jpg", darken=0.36, tint=0.52)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "منو يقود المنظومة الرقمية؟",
            accent=GOLD,
            title_size=60,
        )

        # CENTER: Live Governance Radar with Rotating Sweep Sector
        r_outer = Circle(radius=1.10, color=GOLD, stroke_width=2.4, stroke_opacity=0.65)
        r_mid = Circle(radius=0.72, color=HAIRLINE, stroke_width=1.8, stroke_opacity=0.45)
        r_in = Circle(radius=0.38, color=GOLD, fill_color=PANEL_BG, fill_opacity=0.96, stroke_width=3.0)
        sweep = AnnularSector(
            inner_radius=0.38,
            outer_radius=1.08,
            start_angle=math.pi / 4.0,
            angle=math.pi / 3.2,
            fill_color=GOLD,
            fill_opacity=0.28,
            stroke_width=0,
        )
        sweep_arm = Line(
            np.array([0.42 * math.cos(math.pi / 4.0), 0.42 * math.sin(math.pi / 4.0), 0.0]),
            np.array([1.08 * math.cos(math.pi / 4.0), 1.08 * math.sin(math.pi / 4.0), 0.0]),
            color=GOLD,
            stroke_width=3.6,
        )
        q_center = ar("؟", size=44, color=GOLD).match_x(r_in).match_y(r_in)
        radar_sweep_grp = VGroup(sweep, sweep_arm)
        radar = VGroup(r_outer, r_mid, radar_sweep_grp, r_in, q_center)

        def _agency_tag(name: str, role: str, col: str) -> VGroup:
            h = ar_title(name, size=38, color=col, max_width=4.2, alignment="RIGHT", strict_single_line=True)
            s = ar_title(role, size=38, color=CREAM, max_width=4.2, alignment="RIGHT", strict_single_line=True)
            return rtl_stack(h, s, buff=0.08, aligned_edge=RIGHT)

        a_tr = _agency_tag("الاقتصاد", "التحول الرقمي", GOLD)
        a_br = _agency_tag("المركزي", "المدفوعات", SKY)
        right_col = rtl_stack(a_tr, a_br, buff=1.05, aligned_edge=RIGHT)

        a_tl = _agency_tag("الاتصالات", "البنية التحتية", TEAL)
        a_bl = _agency_tag("الإعلام", "التنظيم والرقابة", CORAL)
        left_col = rtl_stack(a_tl, a_bl, buff=1.05, aligned_edge=RIGHT)

        layout = rtl_row(right_col, radar, left_col, buff=0.26)
        grid.place_in_body(layout, header_mob=hdr, gap=0.60)

        def go(scene):
            scene.play(
                Rotate(radar_sweep_grp, angle=-2.0 * math.pi, about_point=r_in.get_center(), run_time=1.85, rate_func=EASE.standard),
                LaggedStart(
                    Indicate(a_tr, color=GOLD, scale_factor=1.08),
                    Indicate(a_br, color=SKY, scale_factor=1.08),
                    Indicate(a_bl, color=CORAL, scale_factor=1.08),
                    Indicate(a_tl, color=TEAL, scale_factor=1.08),
                    lag_ratio=0.25,
                    run_time=1.85,
                ),
            )

        cine(self, p, None, [hdr, right_col, radar, left_col], motion=go)


class S86SameSlogan(ShotScene):
    """Large Dual 2:3 Portraits (مصطفى سند & محمد الدراجي) + Live Animated Slogan Audio Waveform."""

    def construct(self):
        p = plate("s86_digital_sovereignty_center.jpg", darken=0.42, tint=0.46)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "السيادة الرقمية… منو يقود؟",
            accent=GOLD,
            title_size=60,
        )

        sanad_portrait = framed_portrait_clean(
            "مصطفى سند.png",
            width=2.76,
            height=4.14,
            border=SKY,
            border_width=10,
            focus=(0.5, 0.22),
        )
        darraji_portrait = framed_portrait_clean(
            "محمد صاحب الدراجي.png",
            width=2.76,
            height=4.14,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.22),
        )
        enforce_uniform_portrait_dimensions(
            [sanad_portrait, darraji_portrait], width=2.76, height=4.14
        )
        sanad_label = ar_title("مصطفى سند", size=38, color=SKY, max_width=3.6, alignment="CENTER", strict_single_line=True)
        darraji_label = ar_title("محمد الدراجي", size=38, color=GOLD, max_width=3.6, alignment="CENTER", strict_single_line=True)
        sanad_unit = Group(sanad_portrait, sanad_label).arrange(DOWN, buff=0.08)
        darraji_unit = Group(darraji_portrait, darraji_label).arrange(DOWN, buff=0.08)

        # CENTER: Animated Slogan Soundwave / Frequency Spectrum Bars
        bar_heights = (0.45, 0.95, 1.45, 0.85, 1.65, 0.85, 1.45, 0.95, 0.45)
        wave_bars = VGroup()
        for idx, bh in enumerate(bar_heights):
            col = SKY if idx < 4 else (GOLD if idx > 4 else CREAM)
            wb = RoundedRectangle(corner_radius=0.05, width=0.12, height=bh, fill_color=col, fill_opacity=0.92, stroke_width=0)
            wave_bars.add(wb)
        wave_bars.arrange(RIGHT, buff=0.10)
        slogan_lbl = ar_title("نفس الشعار", size=38, color=GOLD, max_width=3.3, alignment="CENTER", strict_single_line=True)
        center_wave = VGroup(wave_bars, slogan_lbl).arrange(DOWN, buff=0.28)

        pair = rtl_row(sanad_unit, center_wave, darraji_unit, buff=0.34, aligned_edge=UP)
        center_wave.match_y(sanad_portrait)
        grid.place_in_body(pair, header_mob=hdr, gap=0.60)

        def go(scene):
            base_h = [b.height for b in wave_bars]

            def _osc(m, alpha):
                for idx, b in enumerate(m):
                    h_new = max(0.28, base_h[idx] * (0.65 + 0.55 * abs(math.sin(alpha * 2.5 * math.pi + idx * 0.55))))
                    b.stretch_to_fit_height(h_new)

            scene.play(
                UpdateFromAlphaFunc(wave_bars, _osc, run_time=1.55, rate_func=EASE.standard),
                _pulse_seq((sanad_unit, darraji_unit), scale=1.04, run_time=1.35),
            )

        cine(self, p, None, [hdr, pair], motion=go)
