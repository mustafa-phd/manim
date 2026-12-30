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
    progress_bar_rtl,
    rtl_grid,
    rtl_row,
    rtl_stack,
    smartphone_mockup,
)
from components import ShotScene
from components.arabic import ar, ar_numeric_expr
from components.badges import build_inline_metric_unit
from components.charts import animate_speedometer_gauge, gauge_rtl, speedometer_gauge
from components.icons import brand_lockup, load_brand_icon, load_product_logo
from components.layout import (
    centered_stack,
    divider,
    split_columns,
)
from components.realmedia import bg, enforce_uniform_portrait_dimensions
from components.shot_helpers import (
    _pulse_seq,
    attach_fg_float,
    attach_fg_flow_packets,
    attach_fg_pulse,
    attach_fg_scan_line,
    play_rehook_beat as _play_rehook_beat,
)
from components.three_d import _apply_level_tilt, bank_card_3d, frame_3d_safe
from components.tokens import C, EASE, SIZE
from pipeline.common import CORAL, GOLD, GREEN, SKY, TEAL, VIOLET

CREAM = C.CREAM
SOFT = C.TEXT_SOFT
HAIRLINE = "#B8A6D9"
PANEL_BG = "#160C2E"
PANEL_ALT = "#1E113D"
_PRODUCTS_DIR = Path(__file__).resolve().parents[3] / "assets" / "products"


def _product_logo(filename: str, height: float = 0.44):
    return load_product_logo(filename, height=height, products_dir=_PRODUCTS_DIR)

play_rehook_beat = partial(
    _play_rehook_beat,
    cue_key="rehook.ch10_peak_payoff",
    text="الاختبار الأهم: معاملتك بالموبايل",
    accent=GOLD,
    icon_name="phone-fill",
    bottom_buff=1.55,
)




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
    """Realistic Smartphone App Mockup with live stalled upload UI, signal-drop waves & error state."""

    # Retained manifest reference from pre-Wave-48A boxed inset (removed to avoid phone-in-phone duplication).
    _DEPRECATED_INSET_PLATE = "ch08_10/phone_upload_crop.jpg"

    def construct(self):
        p = bg(
            "ch11_14/s118_savings_150m_dollars.jpg",
            darken=0.40,
            tint=0.52,
            scrims=(("top", 0.90, 0.42), ("bottom", 0.92, 0.52)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "معاملتك تنقطع بنص الطريق",
            accent=CORAL,
            title_size=60,
        )

        # RIGHT (Primary / Hero in RTL): Commanding tall ~9:19.5 Smartphone Mockup with crisp vector interrupted-upload UI (no nested phone photo)
        phone_ui = smartphone_mockup(
            width=2.48,
            height=5.06,
            accent=CORAL,
            status_color=CORAL,
            badge_text="انقطاع",
            title_text="توقّف الرفع",
            sub_text="انقطع الاتصال",
            icon_name="wifi-off",
            show_qr=False,
            show_chip=False,
            show_bars=True,
            bar_values=((0.42, CORAL), (0.18, C.BORDER)),
            show_scan_arc=False,
            show_status_chrome=True,
            badge_size=38,
        )

        # LEFT (Secondary): Stalled Upload Telemetry + Narrative + Wide Progress Bar + standalone documentary inset
        stall_lbl = ar_title(
            "توقّف الرفع",
            size=SIZE.h1,
            color="#FFD6DE",
            max_width=7.40,
            alignment="RIGHT",
            strict_single_line=True,
        )
        body_txt = ar_paragraph(
            "ترفع مستمسكاتك فينقطع\nالاتصال بمنتصف المعاملة",
            max_width=7.70,
            size=SIZE.body,
            weight="NORMAL",
            color=CREAM,
            alignment="RIGHT",
            line_buff=0.24,
        )
        pbar = progress_bar_rtl(
            "رفع المستمسكات",
            0.42,
            value_text="متوقّف",
            is_percent=False,
            color=CORAL,
            width=7.80,
            height=0.11,
            depth=0.08,
            label_size=SIZE.body,
        )
        pbar.value_mob.set_color("#FFD6DE")
        left_col = Group(stall_lbl, body_txt, pbar).arrange(DOWN, buff=0.38, aligned_edge=RIGHT)

        layout = rtl_row(phone_ui, left_col, buff=0.72, aligned_edge=ORIGIN)
        grid.place_in_body(layout, header_mob=hdr, gap=0.30)

        attach_fg_pulse(self, phone_ui.bio_ring, base_opacity=0.55, amp=0.25, freq=2.4)

        def pre_go(scene):
            play_rehook_beat(scene, cue_key="rehook.ch10_peak_payoff")

        def go(scene):
            scene.play(
                Rotate(phone_ui.scan_arc, angle=math.pi, run_time=1.05),
                Indicate(phone_ui.bio_ring, color=GOLD, scale_factor=1.12, run_time=1.05),
                Indicate(pbar.fill, color=CORAL, scale_factor=1.06, run_time=0.95),
            )

        cine(
            self,
            p,
            hdr,
            [phone_ui, left_col],
            pre_motion=pre_go,
            motion=go,
            place_head=False,
            fg_motion=[("float", phone_ui, {"amp": 0.03, "freq": 1.5})],
        )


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
            None,
            value_text="ضعيف",
            is_percent=False,
            radius=1.08,
            size="compact",
            color=CORAL,
            value_size=38,
        )
        net_gauge.value_mob.set_color("#FFD6DE")
        net_head = ar_title(
            "الإنترنت",
            size=SIZE.card_title,
            color="#FFD6DE",
            max_width=3.6,
            alignment="CENTER",
            strict_single_line=True,
        )
        net_sub = ar_title(
            "اتصال متقطع",
            size=SIZE.body,
            weight="NORMAL",
            color=CREAM,
            max_width=3.6,
            alignment="CENTER",
            strict_single_line=True,
        )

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
        broken_link = DashedLine(rack_r.get_left(), rack_l.get_right(), color=CORAL, stroke_width=2.4, dash_length=0.14)
        bx1 = Line(np.array([-0.14, 0.14, 0.0]), np.array([0.14, -0.14, 0.0]), color=CORAL, stroke_width=2.6).match_x(broken_link).match_y(broken_link)
        bx2 = Line(np.array([0.14, 0.14, 0.0]), np.array([-0.14, -0.14, 0.0]), color=CORAL, stroke_width=2.6).match_x(broken_link).match_y(broken_link)
        sys_visual = VGroup(racks_pair, broken_link, bx1, bx2)
        sys_head = ar_title("الأنظمة", size=SIZE.card_title, color="#B8E6FF", max_width=3.6, alignment="CENTER", strict_single_line=True)
        sys_sub = ar_title(
            "دوائر منفصلة",
            size=SIZE.body,
            weight="NORMAL",
            color=CREAM,
            max_width=3.6,
            alignment="CENTER",
            strict_single_line=True,
        )

        # 3. LEFT: 3D Training Progress Ring (التدريب) — qualitative, zero unsourced percentage
        train_ring = gauge_rtl(
            26,
            None,
            max_value=100.0,
            value_text="محدود",
            is_percent=False,
            radius=1.08,
            color=GOLD,
            value_size=36,
            tilt_deg=14,
        )
        train_ring.value_mob.set_color(C.GOLD_LIGHT)
        train_head = ar_title(
            "التدريب",
            size=SIZE.card_title,
            color=C.GOLD_LIGHT,
            max_width=3.6,
            alignment="CENTER",
            strict_single_line=True,
        )
        train_sub = ar_title(
            "تأهيل غير مكتمل",
            size=SIZE.body,
            weight="NORMAL",
            color=CREAM,
            max_width=3.6,
            alignment="CENTER",
            strict_single_line=True,
        )
        d1 = divider(color=HAIRLINE, height=3.40, orientation="v", stroke_width=1.4, opacity=0.38)
        d2 = divider(color=HAIRLINE, height=3.40, orientation="v", stroke_width=1.4, opacity=0.38)
        icon_gap = 0.40
        # Anchor all 3 visual gauges/racks on exact same Y with exact equal horizontal gaps across d1 and d2
        d1.next_to(sys_visual, RIGHT, buff=icon_gap)
        net_gauge.next_to(d1, RIGHT, buff=icon_gap)
        d2.next_to(sys_visual, LEFT, buff=icon_gap)
        train_ring.next_to(d2, LEFT, buff=icon_gap)
        net_gauge.match_y(sys_visual)
        train_ring.match_y(sys_visual)
        visuals_row = Group(net_gauge, sys_visual, train_ring)
        visuals_row.align_to(d1, UP)
        d2.match_y(d1)

        net_head.next_to(visuals_row, DOWN, buff=0.22).match_x(net_gauge)
        sys_head.next_to(visuals_row, DOWN, buff=0.22).match_x(sys_visual).match_y(net_head)
        train_head.next_to(visuals_row, DOWN, buff=0.22).match_x(train_ring).match_y(net_head)
        sub_anchor = Group(net_head, sys_head, train_head)
        net_sub.next_to(sub_anchor, DOWN, buff=0.18).match_x(net_gauge)
        sys_sub.next_to(sub_anchor, DOWN, buff=0.18).match_x(sys_visual).match_y(net_sub)
        train_sub.next_to(sub_anchor, DOWN, buff=0.18).match_x(train_ring).match_y(net_sub)

        col1 = Group(net_gauge, net_head, net_sub)
        col2 = Group(sys_visual, sys_head, sys_sub)
        col3 = Group(train_ring, train_head, train_sub)
        row = Group(col1, d1, col2, d2, col3)
        grid.place_in_body(row, header_mob=hdr, gap=0.50)
        self.dividers = (d1, d2)
        self.row_icons = (net_gauge, sys_visual, train_ring)

        def go(scene):
            pkt = Dot(point=rack_r.get_left(), radius=0.075, color=SKY)
            scene.play(
                animate_speedometer_gauge(net_gauge, 22, start_value=68, run_time=1.05),
                MoveAlongPath(pkt, Line(rack_r.get_left(), broken_link.get_center()), run_time=0.85),
                Indicate(VGroup(bx1, bx2), color=CORAL, scale_factor=1.35, run_time=0.95),
                Indicate(train_ring.arc, color=GOLD, scale_factor=1.06, run_time=1.0),
            )

        cine(
            self,
            p,
            hdr,
            [col1, d1, col2, d2, col3],
            motion=go,
            place_head=False,
            fg_motion=[
                ("pulse", col1, {"base_opacity": 0.88, "amp": 0.10, "freq": 1.9}),
                ("pulse", col2, {"base_opacity": 0.88, "amp": 0.10, "freq": 1.9, "phase": 1.0}),
                ("pulse", col3, {"base_opacity": 0.88, "amp": 0.10, "freq": 1.9, "phase": 2.0}),
            ],
        )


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

        # RIGHT: Unified tall ~9:19.5 Digital Smartphone Node (إلكتروني أولاً)
        phone_node = smartphone_mockup(
            width=1.78,
            height=3.66,
            accent=TEAL,
            status_color=TEAL,
            icon_name="phone-fill",
            show_qr=False,
            show_chip=False,
            show_bars=True,
            show_scan_arc=False,
            show_status_chrome=True,
            bar_values=((0.82, TEAL), (0.58, SKY)),
        )
        r_head = ar_title("إلكتروني أولاً", size=SIZE.card_title, color=C.TEAL_LIGHT, max_width=3.8, alignment="CENTER", strict_single_line=True)
        r_sub = ar_title("رفع بالموبايل", size=SIZE.body, weight="NORMAL", color=CREAM, max_width=3.6, alignment="CENTER", strict_single_line=True)
        right_unit = Group(phone_node, r_head, r_sub).arrange(DOWN, buff=0.16)

        # CENTER: Geared Conveyor Belt + Reversal Arrow
        belt_top = Line(RIGHT * 1.45 + UP * 0.16, LEFT * 1.45 + UP * 0.16, color=GOLD, stroke_width=2.4)
        belt_bot = Line(RIGHT * 1.45 + DOWN * 0.16, LEFT * 1.45 + DOWN * 0.16, color=GOLD, stroke_width=2.4)
        rollers = VGroup(*[
            Circle(arc_center=[x, 0.0, 0.0], radius=0.16, color=GOLD, fill_color=PANEL_BG, fill_opacity=1.0, stroke_width=2.8)
            for x in (-1.25, 0.0, 1.25)
        ])
        doc_pkt = RoundedRectangle(corner_radius=0.04, width=0.42, height=0.52, fill_color=TEAL, fill_opacity=0.92, stroke_color=CREAM, stroke_width=1.8).next_to(belt_top, UP, buff=0.08)
        belt_asm = VGroup(doc_pkt, belt_top, rollers, belt_bot)
        rev_arrow = Arrow(RIGHT * 1.35, LEFT * 1.35, color=CORAL, stroke_width=2.6)
        rev_lbl = ar_title("تراجع للورق", size=SIZE.body, weight="NORMAL", color="#FFD6DE", max_width=3.2, alignment="CENTER", strict_single_line=True)
        conveyor = VGroup(belt_asm, rev_arrow, rev_lbl).arrange(DOWN, buff=0.22)

        # LEFT: Physical Paper Stack + Ink Stamp (يعود للورق)
        p_lines = VGroup(*[Line(LEFT * 0.52, RIGHT * 0.52, color=HAIRLINE, stroke_width=2.5, stroke_opacity=0.55) for _ in range(4)]).arrange(DOWN, buff=0.20)
        stamp_mark = Circle(radius=0.34, color=CORAL, fill_color=CORAL, fill_opacity=0.24, stroke_width=3.0)
        paper_in = VGroup(p_lines, stamp_mark).arrange(DOWN, buff=0.24)
        paper_front = Rectangle(width=1.65, height=2.20, fill_color=PANEL_BG, fill_opacity=0.96, stroke_color=CORAL, stroke_width=3.2).match_x(paper_in).match_y(paper_in)
        paper_back = Rectangle(width=1.78, height=2.32, fill_color=PANEL_ALT, fill_opacity=0.55, stroke_color=CORAL, stroke_width=1.8).match_x(paper_front).match_y(paper_front)
        l_head = ar_title("يعود للورق", size=SIZE.card_title, color="#FFD6DE", max_width=3.85, alignment="CENTER", strict_single_line=True)
        l_sub = ar_title("ازدواجية العمل", size=SIZE.body, weight="NORMAL", color=CREAM, max_width=3.85, alignment="CENTER", strict_single_line=True)
        left_unit = VGroup(VGroup(paper_back, paper_front, paper_in), l_head, l_sub).arrange(DOWN, buff=0.16)

        diagram = rtl_row(right_unit, conveyor, left_unit, buff=0.28, aligned_edge=ORIGIN)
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

        cine(
            self,
            p,
            hdr,
            [right_unit, conveyor, left_unit],
            motion=go,
            place_head=False,
            fg_motion=[("pulse", conveyor, {"base_opacity": 0.86, "amp": 0.12, "freq": 2.1})],
        )


class S80GatewaysUnavailable(ShotScene):
    """Boxless split comparison: Blocked global Stripe/PayPal (RIGHT) vs ISO 7810 3D Local Payment Card (LEFT)."""

    def construct(self):
        p = plate("s80_global_payment_gateways.jpg", darken=0.44, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "بوابات الدفع العالمية مغلقة",
            accent=CORAL,
            title_size=60,
        )

        # RIGHT (Primary): Boxless Global Gateways Column with Blocked Stripe & PayPal rows
        r_title = ar_title(
            "البوابات العالمية",
            size=SIZE.card_title,
            color="#FFD6DE",
            max_width=4.8,
            alignment="RIGHT",
            strict_single_line=True,
        )

        def _blocked_row(brand: str, icon_name: str, brand_color: str) -> VGroup:
            b_lbl = ar_title(
                brand,
                size=SIZE.body,
                weight="NORMAL",
                color=CREAM,
                max_width=2.1,
                alignment="LEFT",
                strict_single_line=True,
                allow_latin=True,
            )
            icon_h = max(0.42, float(b_lbl.height) * 1.33)
            b_logo = load_brand_icon(icon_name, brand_color, height=icon_h, bg=PANEL_ALT)
            brand_grp = VGroup(b_logo, b_lbl).arrange(RIGHT, buff=0.18, aligned_edge=ORIGIN)
            half = icon_h * 0.44
            xl1 = Line(np.array([-half, half, 0.0]), np.array([half, -half, 0.0]), color=CORAL, stroke_width=2.6)
            xl2 = Line(np.array([half, half, 0.0]), np.array([-half, -half, 0.0]), color=CORAL, stroke_width=2.6)
            x_ic = VGroup(xl1, xl2)
            row_h = max(0.76, float(brand_grp.height) + 0.24)
            row_bg = RoundedRectangle(
                corner_radius=0.10,
                width=4.55,
                height=row_h,
                fill_color=PANEL_ALT,
                fill_opacity=0.92,
                stroke_color=CORAL,
                stroke_width=2.0,
            )
            gap_w = max(0.45, 3.88 - float(brand_grp.width) - float(x_ic.width))
            inner_row = VGroup(brand_grp, x_ic).arrange(RIGHT, buff=gap_w, aligned_edge=ORIGIN).match_x(row_bg).match_y(row_bg)
            return VGroup(row_bg, inner_row)

        stripe_row = _blocked_row("Stripe", "stripe-s", "#8B86FF")
        paypal_row = _blocked_row("PayPal", "paypal", "#38B6FF")
        global_cards = VGroup(stripe_row, paypal_row).arrange(DOWN, buff=0.20)
        r_status = ar_title(
            "غير مدعومة بالعراق",
            size=SIZE.body,
            weight="NORMAL",
            color="#FFD6DE",
            max_width=4.8,
            alignment="RIGHT",
            strict_single_line=True,
        )

        # LEFT (Secondary): Boxless Local Gateway Column with Shared ISO 7810 ID-1 3D Bank Card
        l_title = ar_title(
            "البوابات المحلية",
            size=SIZE.card_title,
            color=C.TEAL_LIGHT,
            max_width=4.8,
            alignment="RIGHT",
            strict_single_line=True,
        )
        pos_card = bank_card_3d(
            width=2.68,
            card_color=PANEL_ALT,
            accent=TEAL,
            chip_color=GOLD,
            stripe_color=TEAL,
            show_chip=True,
            show_digits=True,
            tilt_deg=(14, -20),
            bg=PANEL_BG,
        )
        l_item1 = ar_title(
            "تعمل بعمولة بيع",
            size=SIZE.body,
            weight="NORMAL",
            color=CREAM,
            max_width=4.6,
            alignment="RIGHT",
            strict_single_line=True,
        )
        l_item2 = ar_title(
            "مرخصة محلياً",
            size=SIZE.body,
            weight="NORMAL",
            color=C.TEAL_LIGHT,
            max_width=4.6,
            alignment="RIGHT",
            strict_single_line=True,
        )
        l_items = rtl_stack(l_item1, l_item2, buff=0.16, aligned_edge=RIGHT)

        # Anchor paired visual emblems directly to center divider vdiv with exact Y & gap symmetry
        icon_gap = 0.56
        col_gap = 0.52
        vdiv = divider(color=HAIRLINE, height=4.35, orientation="v", stroke_width=1.4, opacity=0.38)
        global_cards.next_to(vdiv, RIGHT, buff=icon_gap)
        pos_card.next_to(vdiv, LEFT, buff=icon_gap)
        pos_card.match_y(global_cards)
        icon_row = VGroup(global_cards, pos_card)
        icon_row.match_y(vdiv)

        y_ref_top = Line(LEFT * 0.01, RIGHT * 0.01, stroke_opacity=0).next_to(icon_row, UP, buff=0.28)
        r_title.next_to(vdiv, RIGHT, buff=col_gap).align_to(y_ref_top, DOWN)
        l_title.next_to(vdiv, LEFT, buff=col_gap).align_to(y_ref_top, DOWN)

        y_ref_bot = Line(LEFT * 0.01, RIGHT * 0.01, stroke_opacity=0).next_to(icon_row, DOWN, buff=0.28)
        r_status.next_to(vdiv, RIGHT, buff=col_gap).align_to(y_ref_bot, UP)
        l_items.next_to(vdiv, LEFT, buff=col_gap).align_to(y_ref_bot, UP)

        r_inner = VGroup(r_title, global_cards, r_status)
        l_inner = VGroup(l_title, pos_card, l_items)
        rail_h = max(float(r_inner.height), float(l_inner.height))
        r_rail = divider(color=CORAL, height=rail_h, orientation="v", stroke_width=2.6, opacity=1.0).next_to(r_inner, RIGHT, buff=0.22).match_y(r_inner)
        l_rail = divider(color=TEAL, height=rail_h, orientation="v", stroke_width=2.6, opacity=1.0).next_to(l_inner, LEFT, buff=0.22).match_y(l_inner)
        global_ui = VGroup(r_rail, r_inner)
        local_ui = VGroup(l_rail, l_inner)
        vdiv.match_y(global_ui)

        comp = VGroup(global_ui, vdiv, local_ui)
        grid.place_in_body(comp, header_mob=hdr, gap=0.40)
        self.divider = vdiv
        self.right_icon = global_cards
        self.left_icon = pos_card

        attach_fg_pulse(self, l_rail, base_opacity=0.82, amp=0.16, freq=2.2)

        def go(scene):
            scene.play(
                Indicate(stripe_row, color=CORAL, scale_factor=1.05, run_time=0.65),
                Indicate(paypal_row, color=CORAL, scale_factor=1.05, run_time=0.65),
                Indicate(pos_card, color=GOLD, scale_factor=1.05, run_time=0.85),
                ShowPassingFlash(l_rail.copy().set_stroke(GOLD, width=6.0), time_width=0.45, run_time=0.95),
            )

        cine(
            self,
            p,
            hdr,
            [global_ui, vdiv, local_ui],
            motion=go,
            place_head=False,
            fg_motion=[
                ("float", global_ui, {"amp": 0.03, "freq": 1.4}),
                ("float", local_ui, {"amp": 0.03, "freq": 1.4, "phase": 1.2}),
            ],
        )


class S81QiGatewayFees(ShotScene):
    """Official Gateway Rate Column («الدفع بواسطة كي» with crisp Qi logo) + Animated 3D Horizontal Bar Chart."""

    def construct(self):
        p = plate("s81_gateway_commission_cap.jpg", darken=0.42, tint=0.52)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "عمولات بوابة الدفع الرسمية",
            accent=GOLD,
            title_size=SIZE.headline,
        )

        # RIGHT (Primary): Boxless Official Gateway Rate Column with generous breathing room around Qi lockup & dividers
        r_head_lbl = ar_title(
            "الدفع بواسطة كي",
            size=38,
            color=C.GOLD_LIGHT,
            max_width=4.15,
            alignment="RIGHT",
            strict_single_line=True,
        )
        r_head = brand_lockup(load_product_logo("qi.svg", height=0.50), r_head_lbl, rtl=True, buff=0.18)
        col_w = max(4.35, float(r_head.width))
        r_rule = divider(color=GOLD, width=col_w, stroke_width=2.6, opacity=0.75)

        rate1 = ar_title(
            f"محلي: {ar_numeric_expr(QI_LOCAL_COMMISSION_PCT)}",
            size=SIZE.body,
            color=C.TEAL_LIGHT,
            max_width=col_w,
            alignment="RIGHT",
            strict_single_line=True,
            weight="NORMAL",
        )
        intl_range = f"{ar_numeric_expr(QI_INTL_COMMISSION_LOW_PCT)} إلى {ar_numeric_expr(QI_INTL_COMMISSION_HIGH_PCT)}"
        rate2 = ar_title(
            f"دولي: {intl_range}",
            size=SIZE.body,
            color=CREAM,
            max_width=col_w,
            alignment="RIGHT",
            strict_single_line=True,
            weight="NORMAL",
        )
        r_inner = rtl_stack(r_head, r_rule, rate1, rate2, buff=0.30, aligned_edge=RIGHT)
        accent_rule = divider(color=GOLD, height=r_inner.height, orientation="v", stroke_width=2.6, opacity=1.0)
        terminal = rtl_row(accent_rule, r_inner, buff=0.26, aligned_edge=UP)

        # LEFT (Secondary): True-3D Horizontal RTL Bar Chart
        chart = bar_chart_rtl(
            [
                ("محلي · كي", 1.0, QI_LOCAL_COMMISSION_PCT, C.TEAL_LIGHT),
                ("دولي · أدنى", 2.0, QI_INTL_COMMISSION_LOW_PCT, C.GOLD_LIGHT),
                ("دولي أعلى", 2.75, QI_INTL_COMMISSION_HIGH_PCT, "#FFC8D4"),
            ],
            max_value=3.5,
            width=4.35,
            bar_height=0.10,
            depth=0.08,
            row_buff=0.22,
            label_size=SIZE.body,
            label_weight="Regular",
            is_percent=True,
            show_scale_axis=True,
        )
        # Keep scale-axis tick labels ('0%', '3.5%') above the 0.280 mobile readability floor
        for tick in chart.submobjects[-1].submobjects:
            tick.scale(1.22)
        # CENTER: Crisp vertical separator with generous breathing room on both sides
        vdiv = divider(color=HAIRLINE, height=max(terminal.height, chart.height), orientation="v", stroke_width=1.4, opacity=0.38)
        layout = split_columns(terminal, chart, buff=0.50, aligned_edge=ORIGIN, divider=vdiv)
        grid.place_in_body(layout, header_mob=hdr, gap=0.52)

        attach_fg_pulse(self, accent_rule, base_opacity=0.82, amp=0.16, freq=2.2)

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

        cine(
            self,
            p,
            hdr,
            [terminal, vdiv, chart],
            motion=go,
            place_head=False,
            fg_motion=[("float", terminal, {"amp": 0.03, "freq": 1.5})],
        )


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
        r_hero, _, _ = build_inline_metric_unit(
            "2,000", "دينار", value_size=70, unit_size=SIZE.body, value_color=GOLD, unit_color=CREAM, aligned_edge=DOWN, buff=0.18
        )
        r_rate = ar_title(f"دولي · {ar_numeric_expr(QI_INTL_COMMISSION_LOW_PCT)}", size=SIZE.body, weight="NORMAL", color=C.GOLD_LIGHT, max_width=4.6, alignment="RIGHT", strict_single_line=True)
        r_bar = rtl_row(Prism(dimensions=[4.517, 0.14, 0.12], fill_color=TEAL, fill_opacity=0.90, stroke_width=0).set_shade_in_3d(False), Prism(dimensions=[0.092, 0.14, 0.15], fill_color=GOLD, fill_opacity=0.98, stroke_width=0).set_shade_in_3d(False), buff=0.04)
        r_rem = ar_title("يبقى 98,000 دينار", size=SIZE.body, weight="NORMAL", color=C.TEAL_LIGHT, max_width=4.6, alignment="RIGHT", strict_single_line=True)
        right_col = rtl_stack(r_hero, r_rate, r_bar, r_rem, buff=0.20, aligned_edge=RIGHT)

        # LEFT: 2,750 دينار calculator panel with strictly proportional 2.75% deduction split bar
        l_hero, _, _ = build_inline_metric_unit(
            "2,750", "دينار", value_size=70, unit_size=SIZE.body, value_color=CORAL, unit_color=CREAM, aligned_edge=DOWN, buff=0.18
        )
        l_rate = ar_title(f"دولي · {ar_numeric_expr(QI_INTL_COMMISSION_HIGH_PCT)}", size=SIZE.body, weight="NORMAL", color="#FFC8D4", max_width=4.6, alignment="RIGHT", strict_single_line=True)
        l_bar = rtl_row(Prism(dimensions=[4.483, 0.14, 0.12], fill_color=TEAL, fill_opacity=0.90, stroke_width=0).set_shade_in_3d(False), Prism(dimensions=[0.127, 0.14, 0.15], fill_color=CORAL, fill_opacity=0.98, stroke_width=0).set_shade_in_3d(False), buff=0.04)
        l_rem = ar_title("يبقى 97,250 دينار", size=SIZE.body, weight="NORMAL", color=C.TEAL_LIGHT, max_width=4.6, alignment="RIGHT", strict_single_line=True)
        left_col = rtl_stack(l_hero, l_rate, l_bar, l_rem, buff=0.20, aligned_edge=RIGHT)

        vdiv = divider(color=HAIRLINE, height=2.85, orientation="v", stroke_width=1.4, opacity=0.38)
        cols = split_columns(right_col, left_col, buff=0.52, aligned_edge=ORIGIN, divider=vdiv)

        foot_rule = divider(color=TEAL, width=10.8, stroke_width=2.0, opacity=0.45)
        setup_lbl = ar_title("التنصيب والربط: مجاناً · بلا اشتراك معلن", size=SIZE.body, weight="NORMAL", color=C.TEAL_LIGHT, max_width=9.6, alignment="RIGHT", strict_single_line=True)
        setup_note = brand_lockup(load_product_logo("qi.svg", height=0.48), setup_lbl, rtl=True, buff=0.22)
        footer = Group(foot_rule, setup_note).arrange(DOWN, buff=0.16, aligned_edge=RIGHT)

        body = Group(cols, footer).arrange(DOWN, buff=0.34)
        grid.place_in_body(body, header_mob=hdr, gap=0.60, valign="BOTTOM")

        def go(scene):
            scene.play(
                Indicate(r_bar[1], color=GOLD, scale_factor=1.22, run_time=0.85),
                Indicate(l_bar[1], color=CORAL, scale_factor=1.22, run_time=0.85),
                _pulse_seq((r_hero, l_hero), scale=1.06, run_time=0.95),
            )

        cine(
            self,
            p,
            hdr,
            [right_col, vdiv, left_col, footer],
            motion=go,
            place_head=False,
            fg_motion=[
                ("pulse", right_col, {"base_opacity": 0.88, "amp": 0.10, "freq": 1.9}),
                ("pulse", left_col, {"base_opacity": 0.88, "amp": 0.10, "freq": 1.9, "phase": 1.2}),
            ],
        )


class S81cGatewayCapMiniApp(ShotScene):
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
        r_head = ar_title("سقف البوابة", size=SIZE.card_title, color=C.TEAL_LIGHT, max_width=4.65, alignment="RIGHT", strict_single_line=True)
        r_brand_lbl = ar_title("الدفع بواسطة كي", size=SIZE.body, weight="NORMAL", color=C.GOLD_LIGHT, max_width=4.20, alignment="RIGHT", strict_single_line=True)
        r_brand = brand_lockup(load_product_logo("qi.svg", height=0.48), r_brand_lbl, rtl=True, buff=0.20)
        cap_meter = progress_bar_rtl(
            QI_TXN_CAP_IQD_AR,
            0.01,
            value_text="1%",
            is_percent=True,
            color=GOLD,
            width=4.50,
            height=0.10,
            depth=0.08,
            label_size=SIZE.body,
            label_weight="Regular",
        )
        if getattr(cap_meter, "value_mob", None) is not None:
            cap_meter.value_mob.set_color(CREAM)
        r_rate = ar_title(f"محلي: {ar_numeric_expr(QI_LOCAL_COMMISSION_PCT)}", size=SIZE.body, weight="NORMAL", color=CREAM, max_width=4.65, alignment="RIGHT", strict_single_line=True)
        r_inner = Group(r_head, r_brand, cap_meter, r_rate).arrange(DOWN, buff=0.24, aligned_edge=RIGHT)
        r_rail = divider(color=TEAL, height=r_inner.height, orientation="v", stroke_width=2.6, opacity=1.0)
        right_unit = rtl_row(r_rail, r_inner, buff=0.26, aligned_edge=UP)

        # LEFT: Mini-App Column (SuperQi) with Proportional Stacked Fee Layer Bars (1% gateway vs up to 6% platform)
        mini_range = f"{ar_numeric_expr('2%')} إلى {ar_numeric_expr('6%')}"
        l_head = ar_title("تطبيق مصغّر", size=SIZE.card_title, color=C.TEXT_LAVENDER, max_width=4.65, alignment="RIGHT", strict_single_line=True)
        l_brand_lbl = ar_title("SuperQi", size=SIZE.body, weight="NORMAL", color=CREAM, max_width=4.20, alignment="RIGHT", strict_single_line=True, allow_latin=True)
        l_brand = brand_lockup(load_product_logo("superqi.png", height=0.48), l_brand_lbl, rtl=False, buff=0.20)
        layer_gw = Prism(dimensions=[0.62, 0.14, 0.12], fill_color=TEAL, fill_opacity=0.94, stroke_width=0)
        layer_gw.set_shade_in_3d(False)
        layer_pl = Prism(dimensions=[3.72, 0.14, 0.12], fill_color=VIOLET, fill_opacity=0.94, stroke_width=0)
        layer_pl.set_shade_in_3d(False)
        stack_bar = rtl_row(layer_gw, layer_pl, buff=0.06)
        l_gw = ar_title(f"بوابة: {ar_numeric_expr('1%')}", size=SIZE.body, weight="NORMAL", color=CREAM, max_width=4.65, alignment="RIGHT", strict_single_line=True)
        l_plat = ar_title(f"منصة: {mini_range}", size=SIZE.body, weight="NORMAL", color=CREAM, max_width=4.65, alignment="RIGHT", strict_single_line=True)
        l_inner = Group(l_head, l_brand, stack_bar, l_gw, l_plat).arrange(DOWN, buff=0.20, aligned_edge=RIGHT)
        l_rail = divider(color=VIOLET, height=l_inner.height, orientation="v", stroke_width=2.6, opacity=1.0)
        left_unit = rtl_row(l_rail, l_inner, buff=0.26, aligned_edge=UP)

        comp = split_columns(right_unit, left_unit, buff=0.72, aligned_edge=UP)
        grid.place_in_body(comp, header_mob=hdr, gap=0.56)

        def go(scene):
            scene.play(
                Indicate(cap_meter.fill, color=GOLD, scale_factor=1.06, run_time=0.90),
                Indicate(layer_pl, color=GOLD, scale_factor=1.08, run_time=0.90),
                ShowPassingFlash(l_rail.copy().set_stroke(GOLD, width=6.5), time_width=0.45, run_time=1.0),
            )

        cine(
            self,
            p,
            hdr,
            [right_unit, left_unit],
            motion=go,
            place_head=False,
            fg_motion=[
                ("float", right_unit, {"amp": 0.03, "freq": 1.4}),
                ("float", left_unit, {"amp": 0.03, "freq": 1.4, "phase": 1.2}),
            ],
        )


class S81dLocal(ShotScene):
    """Boxless Smart Card vs QR Scanner Matrix Deduction Visual with explicit دينار currency units."""

    def construct(self):
        p = plate("s81d_local_card_sale.jpg", darken=0.36, tint=0.56)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "ثانياً: المحلي والمحفظة",
            accent=TEAL,
            title_size=SIZE.headline,
        )

        # RIGHT (Primary): Smart Card Graphic + 1,000 دينار + explicit دينار remainder + deduction bar
        card_icon = RoundedRectangle(corner_radius=0.08, width=1.22, height=0.84, fill_color=PANEL_ALT, fill_opacity=0.96, stroke_color=TEAL, stroke_width=2.6)
        chip = RoundedRectangle(corner_radius=0.03, width=0.28, height=0.22, fill_color=GOLD, fill_opacity=0.92, stroke_width=0).match_x(card_icon).match_y(card_icon)
        card_grp = VGroup(card_icon, chip)
        r_hero, _, _ = build_inline_metric_unit(
            "1,000", "دينار", value_size=68, unit_size=SIZE.body, value_color=C.TEAL_LIGHT, unit_color=CREAM, aligned_edge=DOWN, buff=0.18
        )
        r_top = rtl_row(card_grp, r_hero, buff=0.22)
        r_lbl = ar_title("بطاقة محلية", size=SIZE.card_title, color=C.TEAL_LIGHT, max_width=4.8, alignment="RIGHT", strict_single_line=True)
        r_rem = ar_title("يبقى 99,000 دينار", size=SIZE.body, color=CREAM, max_width=4.8, alignment="RIGHT", strict_single_line=True, weight="NORMAL")
        r_bar = rtl_row(Prism(dimensions=[4.712, 0.20, 0.12], fill_color=TEAL, fill_opacity=0.90, stroke_width=0).set_shade_in_3d(False), Prism(dimensions=[0.048, 0.20, 0.15], fill_color=GOLD, fill_opacity=0.98, stroke_width=0).set_shade_in_3d(False), buff=0.04)

        # LEFT (Secondary): QR Matrix Graphic + Scanline + 500 دينار + explicit دينار remainder + 0.5% deduction bar
        qr_frame = RoundedRectangle(corner_radius=0.08, width=0.84, height=0.84, fill_color=PANEL_ALT, fill_opacity=0.96, stroke_color=SKY, stroke_width=2.6)
        qr_sq = VGroup(
            Rectangle(width=0.20, height=0.20, fill_color=SKY, fill_opacity=0.95, stroke_width=0),
            Rectangle(width=0.20, height=0.20, fill_color=SKY, fill_opacity=0.95, stroke_width=0),
            Rectangle(width=0.20, height=0.20, fill_color=SKY, fill_opacity=0.95, stroke_width=0),
            Rectangle(width=0.16, height=0.16, fill_color=GOLD, fill_opacity=0.95, stroke_width=0),
        ).arrange_in_grid(rows=2, cols=2, buff=0.14).match_x(qr_frame).match_y(qr_frame)
        qr_scan = Line(qr_frame.get_left() + RIGHT * 0.08, qr_frame.get_right() + LEFT * 0.08, color=GOLD, stroke_width=2.8).match_x(qr_frame).match_y(qr_frame)
        qr_grp = VGroup(qr_frame, qr_sq, qr_scan)
        l_hero, _, _ = build_inline_metric_unit(
            "500", "دينار", value_size=68, unit_size=SIZE.body, value_color="#B8E6FF", unit_color=CREAM, aligned_edge=DOWN, buff=0.18
        )
        l_top = rtl_row(qr_grp, l_hero, buff=0.22)
        l_lbl = ar_title("بطاقة بالرمز", size=SIZE.card_title, color="#B8E6FF", max_width=4.8, alignment="RIGHT", strict_single_line=True)
        l_rem = ar_title("يبقى 99,500 دينار", size=SIZE.body, color=CREAM, max_width=4.8, alignment="RIGHT", strict_single_line=True, weight="NORMAL")
        l_bar = rtl_row(Prism(dimensions=[4.735, 0.20, 0.12], fill_color=TEAL, fill_opacity=0.90, stroke_width=0).set_shade_in_3d(False), Prism(dimensions=[0.025, 0.20, 0.15], fill_color=CORAL, fill_opacity=0.98, stroke_width=0).set_shade_in_3d(False), buff=0.04)

        # Anchor paired top rows directly to vdiv with exact Y and gap symmetry
        icon_gap = 0.50
        vdiv = divider(color=HAIRLINE, height=2.65, orientation="v", stroke_width=1.4, opacity=0.38)
        r_top.next_to(vdiv, RIGHT, buff=icon_gap)
        l_top.next_to(vdiv, LEFT, buff=icon_gap)
        l_top.match_y(r_top)
        top_row = VGroup(r_top, l_top)
        top_row.align_to(vdiv, UP)

        r_sub = rtl_stack(r_lbl, r_rem, r_bar, buff=0.14, aligned_edge=RIGHT)
        l_sub = rtl_stack(l_lbl, l_rem, l_bar, buff=0.14, aligned_edge=RIGHT)
        y_ref_sub = Line(LEFT * 0.01, RIGHT * 0.01, stroke_opacity=0).next_to(top_row, DOWN, buff=0.16)
        r_sub.next_to(vdiv, RIGHT, buff=icon_gap).align_to(y_ref_sub, UP)
        l_sub.next_to(vdiv, LEFT, buff=icon_gap).align_to(y_ref_sub, UP)

        right_col = VGroup(r_top, r_sub)
        left_col = VGroup(l_top, l_sub)
        cols = VGroup(right_col, vdiv, left_col)
        self.divider = vdiv
        self.right_icon = r_top
        self.left_icon = l_top

        foot_rule = divider(color=TEAL, width=10.8, stroke_width=2.0, opacity=0.45)
        foot_l1_txt = ar_title("الدفع بواسطة كي · محفظة كي", size=SIZE.body, color=C.TEAL_LIGHT, max_width=9.6, alignment="RIGHT", strict_single_line=True, weight="NORMAL")
        foot_l1 = brand_lockup(load_product_logo("qi.svg", height=0.48), foot_l1_txt, rtl=True, buff=0.22)
        foot_l2 = ar_title(
            f"كي {ar_numeric_expr('0%')} · محلي {ar_numeric_expr('0.5%')}",
            size=SIZE.body,
            color=C.GOLD_LIGHT,
            max_width=10.0,
            alignment="RIGHT",
            strict_single_line=True,
            weight="NORMAL",
        )
        footer = Group(foot_rule, foot_l1, foot_l2).arrange(DOWN, buff=0.12, aligned_edge=RIGHT)

        body = Group(cols, footer).arrange(DOWN, buff=0.26)
        grid.place_in_body(body, header_mob=hdr, gap=0.48, valign="BOTTOM")

        attach_fg_scan_line(self, qr_scan, axis="y", span=0.56, speed=2.0)
        attach_fg_pulse(self, chip, base_opacity=0.80, amp=0.18, freq=2.2)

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
                _pulse_seq((r_bar[1], l_bar[1]), scale=1.15, run_time=0.95),
            )

        cine(
            self,
            p,
            hdr,
            [right_col, vdiv, left_col, footer],
            motion=go,
            place_head=False,
            fg_motion=[
                ("pulse", r_bar[1], {"base_opacity": 0.88, "amp": 0.10, "freq": 2.0}),
                ("pulse", l_bar[1], {"base_opacity": 0.88, "amp": 0.10, "freq": 2.0, "phase": 1.2}),
            ],
        )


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
            stroke_width=2.4,
        )
        shield_0 = ar("0", size=62, color=GREEN).match_x(shield).match_y(shield)
        shield_grp = VGroup(shield, shield_0)
        r_hero, _, _ = build_inline_metric_unit(
            "0", "د.ع", value_size=76, unit_size=40, value_color=GREEN, unit_color=CREAM, aligned_edge=DOWN, buff=0.18
        )
        r_top = rtl_row(shield_grp, r_hero, buff=0.28)
        r_sub = ar_title(
            f"جوه {QI_SMALL_TICKET_THRESHOLD_AR}",
            size=SIZE.body,
            weight="NORMAL",
            color=CREAM,
            max_width=4.8,
            alignment="RIGHT",
            strict_single_line=True,
        )
        slider_track = Line(RIGHT * 2.2, LEFT * 2.2, color=HAIRLINE, stroke_width=2.4)
        slider_green = Line(RIGHT * 2.2, RIGHT * 0.2, color=GREEN, stroke_width=3.2)
        slider_knob = Circle(arc_center=RIGHT * 0.9, radius=0.14, color=GREEN, fill_color=CREAM, fill_opacity=1.0, stroke_width=3.0)
        slider = VGroup(slider_track, slider_green, slider_knob)
        right_col = rtl_stack(r_top, slider, r_sub, buff=0.24, aligned_edge=RIGHT)

        # LEFT: Merchant Onboarding Checklist (شروط الربط — prominent accented title + clear vertical gap)
        l_head = ar_title(
            "شروط الربط",
            size=SIZE.h1,
            color=C.GOLD_LIGHT,
            max_width=5.2,
            alignment="RIGHT",
            strict_single_line=True,
        )
        chk_rows = VGroup(
            *[
                ar_title(
                    item_txt,
                    size=SIZE.body,
                    weight="NORMAL",
                    color=CREAM,
                    max_width=4.8,
                    alignment="RIGHT",
                    strict_single_line=True,
                )
                for item_txt in ("موقع إلكتروني", "سياسة إرجاع", "تحقق ثلاثي")
            ]
        )
        chk_rows.arrange(DOWN, buff=0.26, aligned_edge=RIGHT)
        left_col = rtl_stack(l_head, chk_rows, buff=0.36, aligned_edge=RIGHT)

        vdiv = divider(color=HAIRLINE, height=max(right_col.height, left_col.height), orientation="v", stroke_width=1.4, opacity=0.38)
        top_row = rtl_row(right_col, vdiv, left_col, buff=0.52, aligned_edge=ORIGIN)

        foot_rule = divider(color=TEAL, width=10.8, stroke_width=2.0, opacity=0.45)
        qi_tag_txt = ar_title(
            "الدفع بواسطة كي · محفظة كي",
            size=SIZE.body,
            weight="NORMAL",
            color=C.TEAL_LIGHT,
            max_width=9.8,
            alignment="RIGHT",
            strict_single_line=True,
        )
        qi_tag = brand_lockup(load_product_logo("qi.svg"), qi_tag_txt, rtl=True, buff=0.18)
        footer = Group(foot_rule, qi_tag).arrange(DOWN, buff=0.16, aligned_edge=RIGHT)

        body = Group(top_row, footer).arrange(DOWN, buff=0.34)
        grid.place_in_body(body, header_mob=hdr, gap=0.52, valign="BOTTOM")

        attach_fg_pulse(self, shield, base_opacity=0.18, amp=0.14, freq=2.2)

        def go(scene):
            scene.play(
                slider_knob.animate.shift(RIGHT * 0.55),
                Indicate(shield_grp, color=GREEN, scale_factor=1.14, run_time=0.95),
                LaggedStart(*[Indicate(r, color=TEAL, scale_factor=1.06) for r in chk_rows], lag_ratio=0.20, run_time=1.05),
            )
            scene.play(slider_knob.animate.shift(LEFT * 0.55), run_time=0.45)

        cine(
            self,
            p,
            hdr,
            [right_col, vdiv, left_col, footer],
            motion=go,
            place_head=False,
            fg_motion=[
                ("pulse", slider_knob, {"base_opacity": 0.90, "amp": 0.08, "freq": 2.1, "scale_amp": 0.05}),
            ],
        )


class S81eQiMerchantChannels(ShotScene):
    """3-Channel Comparative Payment Hardware Dashboard («الدفع بواسطة كي» | «محفظة كي» | SuperQi)."""

    def construct(self):
        p = plate("s81e_merchant_alternatives.jpg", darken=0.40, tint=0.50)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "قنوات كي للتاجر",
            accent=GOLD,
            title_size=62,
        )

        intl_range = f"{ar_numeric_expr(QI_INTL_COMMISSION_LOW_PCT)} إلى {ar_numeric_expr(QI_INTL_COMMISSION_HIGH_PCT)}"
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
            logo_mob = load_product_logo(logo_file, height=0.54)
            h_mob = ar_title(heading, size=SIZE.card_title, color=accent, max_width=4.35, alignment="RIGHT", strict_single_line=True, allow_latin=allow_latin)
            brand_grp = rtl_row(logo_mob, h_mob, buff=0.24)

            bar_w = 4.65
            track = Prism(dimensions=[bar_w, 0.14, 0.10], fill_color=PANEL_ALT, fill_opacity=0.95, stroke_width=0)
            track.set_shade_in_3d(False)
            fill = Prism(dimensions=[max(0.26, bar_w * bar_frac), 0.14, 0.14], fill_color=accent, fill_opacity=0.96, stroke_width=0)
            fill.set_shade_in_3d(False).align_to(track, RIGHT).match_y(track)
            bar_grp = VGroup(track, fill)

            right_inner = rtl_stack(brand_grp, bar_grp, buff=0.14, aligned_edge=RIGHT)
            brand_slot = Rectangle(width=5.45, height=1.02, fill_opacity=0, stroke_opacity=0)
            right_inner.align_to(brand_slot, RIGHT).match_y(brand_slot)
            right_cell = Group(brand_slot, right_inner)

            rate_mobs = [
                ar_title(txt, size=SIZE.body, weight="NORMAL", color=CREAM, max_width=4.45, alignment="RIGHT", strict_single_line=True)
                for txt in rate_lines
            ]
            rate_inner = rtl_stack(*rate_mobs, buff=0.08, aligned_edge=RIGHT)
            rate_slot = Rectangle(width=4.45, height=1.02, fill_opacity=0, stroke_opacity=0)
            rate_inner.align_to(rate_slot, RIGHT).match_y(rate_slot)
            left_cell = Group(rate_slot, rate_inner)

            vsep = divider(color=HAIRLINE, height=0.96, orientation="v", stroke_width=1.4, opacity=0.38)
            return split_columns(right_cell, left_cell, buff=0.46, aligned_edge=ORIGIN, divider=vsep), fill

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

        cine(
            self,
            p,
            hdr,
            [r1, h1, r2, h2, r3],
            motion=go,
            place_head=False,
            fg_motion=[
                ("pulse", r1, {"base_opacity": 0.88, "amp": 0.10, "freq": 1.9}),
                ("pulse", r2, {"base_opacity": 0.88, "amp": 0.10, "freq": 1.9, "phase": 1.0}),
                ("pulse", r3, {"base_opacity": 0.88, "amp": 0.10, "freq": 1.9, "phase": 2.0}),
            ],
        )


class S82EcommerceSystem(ShotScene):
    """Interactive WooCommerce & Shopify Storefront Mockup (RIGHT) wired to 4 live regulatory circuit rails (LEFT)."""

    def construct(self):
        p = plate("s82_ecommerce_regulation_2025.jpg", darken=0.46, tint=0.50)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "نظام التجارة 4 لسنة 2025",
            accent=GOLD,
            title_size=SIZE.headline,
        )

        # RIGHT (Primary): Interactive E-Commerce Storefront Browser Mockup (inset rounded chrome bar, zero corner bleed)
        chrome_bar = RoundedRectangle(
            corner_radius=0.12,
            width=4.96,
            height=0.44,
            fill_color=PANEL_ALT,
            fill_opacity=0.98,
            stroke_width=0,
        )
        dots = VGroup(
            Dot(radius=0.055, color=CORAL),
            Dot(radius=0.055, color=GOLD),
            Dot(radius=0.055, color=TEAL),
        ).arrange(RIGHT, buff=0.10)
        url_pill = RoundedRectangle(
            corner_radius=0.08,
            width=2.75,
            height=0.20,
            fill_color=PANEL_BG,
            fill_opacity=0.92,
            stroke_color=HAIRLINE,
            stroke_width=1.2,
            stroke_opacity=0.45,
        )
        chrome_in = VGroup(dots, url_pill).arrange(RIGHT, buff=0.66).match_x(chrome_bar).match_y(chrome_bar)
        chrome_unit = VGroup(chrome_bar, chrome_in)

        woo_lbl = ar_title("WooCommerce", size=SIZE.card_title, color=CREAM, max_width=4.20, alignment="LEFT", strict_single_line=True, allow_latin=True)
        woo_lockup = brand_lockup(load_product_logo("woocommerce.svg"), woo_lbl, rtl=False, buff=0.14)
        shop_lbl = ar_title("Shopify", size=SIZE.card_title, color=CREAM, max_width=3.00, alignment="LEFT", strict_single_line=True, allow_latin=True)
        shop_logo = load_brand_icon("shopify", "#95BF47", height=max(0.42, float(shop_lbl.height) * 1.33), bg=PANEL_BG)
        shop_lockup = brand_lockup(shop_logo, shop_lbl, rtl=False, buff=0.14)

        # Mini interactive storefront product tiles & checkout bar
        tile_specs = (TEAL, SKY, GOLD)
        tiles = VGroup(*[
            RoundedRectangle(corner_radius=0.08, width=1.24, height=0.68, fill_color=col, fill_opacity=0.20, stroke_color=col, stroke_width=2.0)
            for col in tile_specs
        ]).arrange(RIGHT, buff=0.20)
        checkout_bar = Prism(dimensions=[4.16, 0.24, 0.16], fill_color=TEAL, fill_opacity=0.90, stroke_width=0)
        checkout_bar.set_shade_in_3d(False)
        _apply_level_tilt(checkout_bar, 8)

        win_body = VGroup(woo_lockup, shop_lockup, tiles, checkout_bar).arrange(DOWN, buff=0.24)
        win_stack = Group(chrome_unit, win_body).arrange(DOWN, buff=0.28)
        win_frame = RoundedRectangle(
            corner_radius=0.18,
            width=max(5.26, float(win_stack.width) + 0.30),
            height=max(3.96, float(win_stack.height) + 0.32),
            fill_color=PANEL_BG,
            fill_opacity=0.94,
            stroke_color=TEAL,
            stroke_width=2.8,
        ).match_x(win_stack).match_y(win_stack)
        storefront = Group(win_frame, win_stack)

        # LEFT (Secondary): 4 Clean Boxless Regulatory Circuit Endpoints (generous vertical spacing)
        mod_specs = [
            ("التراخيص", "ضوابط التاجر", GREEN, "#86EFAC"),
            ("المستهلك", "ضوابط الحماية", SKY, "#B8E6FF"),
            ("البيانات", "ضوابط قطاعية", VIOLET, "#E2D9FF"),
            ("الضريبة", "غير منشورة", CORAL, "#FFD1D9"),
        ]
        reg_rows = VGroup()
        reg_colors = []
        for title_txt, desc_txt, border_col, txt_col in mod_specs:
            t_mob = ar_title(title_txt, size=SIZE.card_title, color=txt_col, max_width=4.4, alignment="RIGHT", strict_single_line=True)
            d_mob = ar_title(desc_txt, size=SIZE.body, weight="NORMAL", color=CREAM, max_width=4.4, alignment="RIGHT", strict_single_line=True)
            row_txt = rtl_stack(t_mob, d_mob, buff=0.08, aligned_edge=RIGHT)
            bar = divider(color=border_col, height=row_txt.height, orientation="v", stroke_width=2.6, opacity=1.0)
            reg_rows.add(rtl_row(bar, row_txt, buff=0.18))
            reg_colors.append(border_col)
        reg_rows.arrange(DOWN, buff=0.28, aligned_edge=RIGHT)

        # CENTER: 4 Live Regulatory Circuit Rails wired from Storefront -> Regulatory Endpoints
        rails = VGroup(*[
            Line(LEFT * 0.40, RIGHT * 0.40, color=col, stroke_width=3.4, stroke_opacity=0.84)
            for col in reg_colors
        ]).arrange(DOWN, buff=0.82)

        body = rtl_row(storefront, rails, reg_rows, buff=0.22)
        grid.place_in_body(body, header_mob=hdr, gap=0.36)

        # Align each circuit rail vertically with its target regulatory row & wire live flow packets
        flow_pkts = VGroup()
        for ln, row_m, col in zip(rails, reg_rows, reg_colors):
            ln.match_y(row_m)
            pkts = attach_fg_flow_packets(self, ln, color=col, count=2, radius=0.055, speed=0.58, reverse=True)
            flow_pkts.add(pkts)

        attach_fg_float(self, storefront, amp=0.035, freq=1.5)

        def go(scene):
            scene.play(
                LaggedStart(
                    *[ShowPassingFlash(ln.copy().set_stroke(GOLD, width=5.5), time_width=0.5) for ln in rails],
                    lag_ratio=0.14,
                    run_time=1.25,
                ),
                LaggedStart(
                    *[Indicate(r, color=GOLD, scale_factor=1.05) for r in reg_rows],
                    lag_ratio=0.14,
                    run_time=1.25,
                ),
            )
            scene.play(Indicate(reg_rows[3], color=CORAL, scale_factor=1.08, run_time=0.75))

        cine(
            self,
            p,
            hdr,
            [storefront, rails, flow_pkts, reg_rows],
            motion=go,
            place_head=False,
            fg_motion=[
                ("float", storefront, {"amp": 0.03, "freq": 1.4}),
                ("pulse", flow_pkts, {"base_opacity": 0.86, "amp": 0.12, "freq": 2.2}),
            ],
        )


class S83NoDisputeMechanism(ShotScene):
    """3D Broken Escrow Bridge between Merchant (RIGHT) and Buyer (LEFT) Terminals with live signal pulse."""

    def construct(self):
        p = plate("s83_payment_dispute_gap.jpg", darken=0.50, tint=0.52)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "منو يحسم نزاع الدفع؟",
            accent=CORAL,
            title_size=SIZE.headline,
        )

        # RIGHT (Primary): 3D Merchant Terminal Plinth + Storefront Awning + Boxless Typography
        r_plinth = Prism(dimensions=[2.50, 0.24, 0.36], fill_color=GOLD, fill_opacity=0.92, stroke_width=0)
        r_plinth.set_shade_in_3d(False)
        _apply_level_tilt(r_plinth, 12)
        r_term = Prism(dimensions=[1.75, 0.92, 0.30], fill_color=PANEL_ALT, fill_opacity=0.96, stroke_width=0)
        r_term.set_shade_in_3d(False)
        _apply_level_tilt(r_term, 12)
        r_screen = Rectangle(width=1.32, height=0.50, fill_color=GOLD, fill_opacity=0.22, stroke_color=GOLD, stroke_width=2.0).match_x(r_term).match_y(r_term)
        r_model = VGroup(VGroup(r_term, r_screen), r_plinth).arrange(DOWN, buff=0.06)
        r_head = ar_title("التاجر", size=SIZE.card_title, color=C.GOLD_LIGHT, max_width=3.6, alignment="CENTER", strict_single_line=True)
        r_body = ar_title("بلا مسار تحكيم", size=SIZE.body, weight="NORMAL", color=CREAM, max_width=3.85, alignment="CENTER", strict_single_line=True)
        r_txt = VGroup(r_head, r_body).arrange(DOWN, buff=0.18)

        # CENTER: 3D Broken Escrow Bridge (two fractured 3D piers + pulsing coral '?' beacon)
        pier_r = Prism(dimensions=[1.05, 0.20, 0.26], fill_color=GOLD, fill_opacity=0.92, stroke_width=0)
        pier_l = Prism(dimensions=[1.05, 0.20, 0.26], fill_color=SKY, fill_opacity=0.92, stroke_width=0)
        for pr in (pier_r, pier_l):
            pr.set_shade_in_3d(False)
            _apply_level_tilt(pr, 12)
        gap_ring = Circle(radius=0.52, color=CORAL, fill_color=CORAL, fill_opacity=0.14, stroke_width=2.8)
        gap_q = ar("؟", size=62, color=CREAM).match_x(gap_ring).match_y(gap_ring)
        gap_beacon = VGroup(gap_ring, gap_q)
        bridge_deck = rtl_row(pier_r, gap_beacon, pier_l, buff=0.18)
        rail_r = Line(pier_r.get_right(), pier_r.get_left(), color=GOLD, stroke_width=3.2, stroke_opacity=0.75).next_to(pier_r, UP, buff=0.16)
        rail_l = Line(pier_l.get_left(), pier_l.get_right(), color=SKY, stroke_width=3.2, stroke_opacity=0.75).next_to(pier_l, UP, buff=0.16)
        bridge = VGroup(bridge_deck, rail_r, rail_l)

        # LEFT (Secondary): 3D Buyer Wallet / Mobile Terminal (tall phone ratio ~2.0) + Boxless Typography
        l_plinth = Prism(dimensions=[2.50, 0.24, 0.36], fill_color=SKY, fill_opacity=0.92, stroke_width=0)
        l_plinth.set_shade_in_3d(False)
        _apply_level_tilt(l_plinth, 12)
        l_phone = RoundedRectangle(corner_radius=0.12, width=0.54, height=1.06, fill_color=PANEL_ALT, fill_opacity=0.96, stroke_color=SKY, stroke_width=2.6)
        l_phone_bar = Rectangle(width=0.34, height=0.14, fill_color=SKY, fill_opacity=0.70, stroke_width=0).match_x(l_phone).match_y(l_phone)
        l_model = VGroup(VGroup(l_phone, l_phone_bar), l_plinth).arrange(DOWN, buff=0.06)
        l_head = ar_title("المشتري", size=SIZE.card_title, color="#B8E6FF", max_width=3.6, alignment="CENTER", strict_single_line=True)
        l_body = ar_title("استرجاع غامض", size=SIZE.body, weight="NORMAL", color=CREAM, max_width=3.85, alignment="CENTER", strict_single_line=True)
        l_txt = VGroup(l_head, l_body).arrange(DOWN, buff=0.18)

        # Anchor both terminal models directly to center bridge with exact Y and equal horizontal gap
        icon_gap = 0.28
        r_model.next_to(bridge, RIGHT, buff=icon_gap)
        l_model.next_to(bridge, LEFT, buff=icon_gap)
        l_model.match_y(r_model)
        bridge.match_y(r_model)
        models_row = VGroup(r_model, l_model)

        r_txt.next_to(models_row, DOWN, buff=0.22).match_x(r_model)
        l_txt.next_to(models_row, DOWN, buff=0.22).match_x(l_model).align_to(r_txt, UP)

        merchant = VGroup(r_model, r_txt)
        buyer = VGroup(l_model, l_txt)
        frame_3d_safe(merchant)
        frame_3d_safe(buyer)

        comp = VGroup(merchant, bridge, buyer)
        grid.place_in_body(comp, header_mob=hdr, gap=0.46)
        self.divider = bridge
        self.right_icon = r_model
        self.left_icon = l_model

        pkts_r = attach_fg_flow_packets(self, rail_r, color=GOLD, count=2, radius=0.055, speed=0.55)
        pkts_l = attach_fg_flow_packets(self, rail_l, color=SKY, count=2, radius=0.055, speed=0.55)
        attach_fg_pulse(self, gap_ring, base_opacity=0.45, amp=0.30, freq=2.6)
        attach_fg_float(self, r_model, amp=0.03, freq=1.6)
        attach_fg_float(self, l_model, amp=0.03, freq=1.6, phase=math.pi)

        def go(scene):
            scene.play(
                ShowPassingFlash(rail_r.copy().set_stroke(CREAM, width=5.5), time_width=0.5, run_time=0.95),
                ShowPassingFlash(rail_l.copy().set_stroke(CREAM, width=5.5), time_width=0.5, run_time=0.95),
            )
            scene.play(
                Flash(gap_q.get_center(), color=CORAL, line_length=0.26, flash_radius=0.56, run_time=0.65),
                Indicate(gap_beacon, color=CORAL, scale_factor=1.16, run_time=0.75),
            )

        cine(
            self,
            p,
            hdr,
            [merchant, bridge, pkts_r, pkts_l, buyer],
            motion=go,
            place_head=False,
            fg_motion=[
                ("pulse", gap_beacon, {"base_opacity": 0.86, "amp": 0.12, "freq": 2.2, "scale_amp": 0.05}),
                ("pulse", pkts_r, {"base_opacity": 0.84, "amp": 0.14, "freq": 2.0}),
            ],
        )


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
        chassis = Prism(dimensions=[2.25, 2.75, 0.55], fill_color=PANEL_BG, fill_opacity=0.96, stroke_width=0)
        chassis.set_shade_in_3d(False).match_x(rack_inner).match_y(rack_inner)
        uplink_arc = Arc(radius=0.55, start_angle=0.2, angle=math.pi - 0.4, color=SKY, stroke_width=2.4).next_to(chassis, UP, buff=0.08)
        rack_unit = VGroup(chassis, rack_inner, uplink_arc)

        # RIGHT & LEFT 4 Grounded Pillars wired directly to the AI Rack
        def _pillar_tag(title: str, q_txt: str, col: str) -> VGroup:
            h = ar_title(title, size=SIZE.card_title, color=col, max_width=3.4, alignment="RIGHT", strict_single_line=True)
            q = ar_title(q_txt, size=SIZE.body, weight="NORMAL", color=CREAM, max_width=3.4, alignment="RIGHT", strict_single_line=True)
            return rtl_stack(h, q, buff=0.12, aligned_edge=RIGHT)

        r_top = _pillar_tag("البيانات", "محلية؟", C.TEAL_LIGHT)
        r_bot = _pillar_tag("الكهرباء", "مستمرة؟", C.GOLD_LIGHT)
        right_col = rtl_stack(r_top, r_bot, buff=0.95, aligned_edge=RIGHT)

        l_top = _pillar_tag("السحابة", "مفتوحة؟", "#B8E6FF")
        l_bot = _pillar_tag("التبريد", "صناعي؟", C.TEXT_LAVENDER)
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

        cine(
            self,
            p,
            hdr,
            [right_col, rack_unit, left_col],
            motion=go,
            place_head=False,
            fg_motion=[("float", rack_unit, {"amp": 0.03, "freq": 1.4})],
        )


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
            stroke_width=2.4,
        )
        q_center = ar("؟", size=44, color=C.GOLD_LIGHT).match_x(r_in).match_y(r_in)
        radar_sweep_grp = VGroup(sweep, sweep_arm)
        radar = VGroup(r_outer, r_mid, radar_sweep_grp, r_in, q_center)

        def _agency_tag(name: str, role: str, col: str) -> VGroup:
            h = ar_title(name, size=SIZE.card_title, color=col, max_width=4.2, alignment="RIGHT", strict_single_line=True)
            s = ar_title(role, size=SIZE.body, weight="NORMAL", color=CREAM, max_width=4.2, alignment="RIGHT", strict_single_line=True)
            return rtl_stack(h, s, buff=0.14, aligned_edge=RIGHT)

        a_tr = _agency_tag("الاقتصاد", "التحول الرقمي", C.GOLD_LIGHT)
        a_br = _agency_tag("المركزي", "المدفوعات", "#B8E6FF")
        right_col = rtl_stack(a_tr, a_br, buff=1.18, aligned_edge=RIGHT)

        a_tl = _agency_tag("الاتصالات", "البنية التحتية", C.TEAL_LIGHT)
        a_bl = _agency_tag("الإعلام", "التنظيم والرقابة", "#FFD6DE")
        left_col = rtl_stack(a_tl, a_bl, buff=1.18, aligned_edge=RIGHT)

        layout = rtl_row(right_col, radar, left_col, buff=0.40)
        grid.place_in_body(layout, header_mob=hdr, gap=0.56)

        attach_fg_pulse(self, r_in, base_opacity=0.84, amp=0.14, freq=2.2)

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

        cine(
            self,
            p,
            hdr,
            [right_col, radar, left_col],
            motion=go,
            place_head=False,
            fg_motion=[("orbit", radar, {"rate": 0.45})],
        )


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
            width=3.20,
            height=4.80,
            border=SKY,
            border_width=10,
            focus=(0.5, 0.22),
        )
        darraji_portrait = framed_portrait_clean(
            "محمد صاحب الدراجي.png",
            width=3.20,
            height=4.80,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.22),
        )
        enforce_uniform_portrait_dimensions(
            [sanad_portrait, darraji_portrait], width=3.20, height=4.80
        )
        sanad_label = ar_title("مصطفى سند", size=SIZE.body, weight="NORMAL", color=CREAM, max_width=3.4, alignment="CENTER", strict_single_line=True)
        darraji_label = ar_title("محمد الدراجي", size=SIZE.body, weight="NORMAL", color=C.GOLD_LIGHT, max_width=3.4, alignment="CENTER", strict_single_line=True)
        sanad_unit = centered_stack(sanad_portrait, sanad_label, buff=0.10)
        darraji_unit = centered_stack(darraji_portrait, darraji_label, buff=0.10)

        # CENTER: Animated Slogan Soundwave / Frequency Spectrum Bars
        bar_heights = (0.45, 0.95, 1.45, 0.85, 1.65, 0.85, 1.45, 0.95, 0.45)
        wave_bars = VGroup()
        for idx, bh in enumerate(bar_heights):
            col = SKY if idx < 4 else (GOLD if idx > 4 else CREAM)
            wb = RoundedRectangle(corner_radius=0.05, width=0.12, height=bh, fill_color=col, fill_opacity=0.92, stroke_width=0)
            wave_bars.add(wb)
        wave_bars.arrange(RIGHT, buff=0.10)
        slogan_lbl = ar_title("نفس الشعار", size=SIZE.card_title, color=C.GOLD_LIGHT, max_width=3.2, alignment="CENTER", strict_single_line=True)
        center_wave = centered_stack(wave_bars, slogan_lbl, buff=0.26)

        pair = rtl_row(sanad_unit, center_wave, darraji_unit, buff=0.42, aligned_edge=UP)
        center_wave.match_y(sanad_portrait)
        grid.place_in_body(pair, header_mob=hdr, gap=0.26)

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

        cine(
            self,
            p,
            hdr,
            [pair],
            motion=go,
            place_head=False,
            fg_motion=[("float", pair, {"amp": 0.025, "freq": 1.35})],
        )
