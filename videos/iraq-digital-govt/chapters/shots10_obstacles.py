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
    Rectangle,
    Rotate,
    RoundedRectangle,
    ShowPassingFlash,
    UpdateFromAlphaFunc,
    VGroup,
    VMobject,
)

from components.badges import bignum, fit_arabic_text
from chapters._helpers import (
    ar_paragraph,
    ar_title,
    bar_chart_rtl,
    chapter_plate,
    cine_graph_hud as cine,
    framed_portrait_clean,
    progress_bar_rtl,
    rtl_grid,
    rtl_row,
    rtl_stack,
    smartphone_mockup,
)

plate = partial(
    chapter_plate,
    engine=None,
    prefix="ch08_10",
    darken=0.5,
    tint=0.45,
    scrims=(("top", 0.92, 0.42), ("bottom", 0.92, 0.52)),
)
from components import ShotScene
from components.arabic import ar, ar_body_line, ar_numeric_expr
from components.badges import build_inline_metric_unit
from components.charts import animate_speedometer_gauge, gauge_rtl, speedometer_gauge
from components.icons import brand_lockup, load_brand_icon, load_product_logo
from components.layout import (
    align_rtl_columns,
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
from components.three_d import server_rack, bank_card_3d, block_3d, dossier_3d, frame_3d_safe, pedestal_3d
from components.tokens import C, EASE, SIZE
from components.badges import CORAL, GOLD, GREEN, SKY, TEAL, VIOLET

CREAM = C.CREAM
SOFT = C.TEXT_SOFT
HAIRLINE = C.BORDER
PANEL_BG = C.PANEL_DARK


def _bank_card_chip_and_contactless(body, eff_w: float, eff_h: float, show_chip: bool, show_contactless: bool):
    """Build optional metallic EMV chip and contactless wave arcs for `bank_card_mockup`."""
    from manim import Arc

    chip_grp = None
    if show_chip:
        cw, ch = eff_w * 0.145, eff_h * 0.185
        chip_rect = RoundedRectangle(
            corner_radius=ch * 0.18, width=cw, height=ch,
            fill_color=C.GOLD, fill_opacity=0.95, stroke_color=C.GOLD_LIGHT, stroke_width=1.3,
        )
        chip_h = Line(LEFT * (cw * 0.42), RIGHT * (cw * 0.42), color=C.BG_DEEP, stroke_width=1.2)
        chip_v1 = Line(UP * (ch * 0.42), DOWN * (ch * 0.42), color=C.BG_DEEP, stroke_width=1.2).shift(LEFT * (cw * 0.16))
        chip_v2 = Line(UP * (ch * 0.42), DOWN * (ch * 0.42), color=C.BG_DEEP, stroke_width=1.2).shift(RIGHT * (cw * 0.16))
        chip_grp = VGroup(chip_rect, chip_h, chip_v1, chip_v2).move_to(
            [float(body.get_right()[0]) - eff_w * 0.18, float(body.get_center()[1]) + eff_h * 0.04, 0.0]
        )

    contactless = None
    if show_contactless:
        contactless = VGroup(
            *[
                Arc(
                    radius=eff_h * (0.060 + idx * 0.045), start_angle=-0.65, angle=1.30,
                    color=C.TEXT_SOFT, stroke_width=1.7, stroke_opacity=0.84 - idx * 0.12,
                )
                for idx in range(3)
            ]
        ).move_to([float(body.get_left()[0]) + eff_w * 0.16, float(body.get_center()[1]) + eff_h * 0.04, 0.0])
    return chip_grp, contactless


def bank_card_mockup(
    *,
    width: float | None = 3.80,
    height: float | None = None,
    accent: str = C.GOLD,
    card_color: str = C.SURFACE_ELEVATED,
    brand_text: str | None = None,
    holder_text: str | None = None,
    number_text: str | None = None,
    show_chip: bool = True,
    show_contactless: bool = True,
    show_stripe: bool = False,
    bg: str = C.BG,
):
    """Realistic-proportion ISO/IEC 7810 ID-1 bank card vector mockup (`~1.586:1` aspect ratio)."""
    from components.cards import BANK_CARD_ASPECT_RATIO
    from components.layout import mark_lint_ignore
    from components.tokens import MIN_FONT_SIZE, ui_color as _ui_color

    if height is not None and width is None:
        eff_h = max(0.90, float(height))
        eff_w = eff_h * BANK_CARD_ASPECT_RATIO
    else:
        eff_w = max(1.40, float(width if width is not None else 3.80))
        eff_h = eff_w / BANK_CARD_ASPECT_RATIO

    safe_accent = _ui_color(accent, bg)
    corner_r = eff_h * 0.085
    drop_shadow = RoundedRectangle(
        corner_radius=corner_r + 0.02, width=eff_w + 0.06, height=eff_h + 0.06,
        fill_color=C.SHADOW, fill_opacity=0.45, stroke_width=0,
    ).shift(RIGHT * 0.08 + DOWN * 0.09)
    body = RoundedRectangle(
        corner_radius=corner_r, width=eff_w, height=eff_h,
        fill_color=card_color, fill_opacity=0.96, stroke_color=safe_accent, stroke_width=2.6,
    )
    accent_band = RoundedRectangle(
        corner_radius=0.02, width=eff_w * 0.90, height=eff_h * 0.045,
        fill_color=safe_accent, fill_opacity=0.88, stroke_width=0,
    ).move_to([0.0, float(body.get_top()[1]) - eff_h * 0.12, 0.0])

    parts: list = [drop_shadow, body, accent_band]
    chrome_mobs: list = [drop_shadow, body, accent_band]

    if show_stripe:
        stripe = Rectangle(
            width=eff_w * 0.99, height=eff_h * 0.18,
            fill_color=C.BG_DEEP, fill_opacity=0.96, stroke_width=0,
        ).move_to([0.0, float(body.get_top()[1]) - eff_h * 0.28, 0.0])
        parts.append(stripe)
        chrome_mobs.append(stripe)

    chip_grp, contactless = _bank_card_chip_and_contactless(body, eff_w, eff_h, show_chip, show_contactless)
    for item in (chip_grp, contactless):
        if item is not None:
            parts.append(item)
            chrome_mobs.append(item)

    brand_mob = number_mob = holder_mob = None
    if brand_text:
        brand_mob = fit_arabic_text(
            str(brand_text), max_width=eff_w * 0.56, size=SIZE.body, color=C.CREAM, bg=card_color,
            max_lines=1, aligned_edge=RIGHT, strict_single_line=True, weight="Bold",
        ).move_to([float(body.get_right()[0]) - eff_w * 0.34, float(body.get_top()[1]) - eff_h * 0.28, 0.0])
        parts.append(brand_mob)
    if number_text:
        number_mob = bignum(str(number_text), size=MIN_FONT_SIZE, color=C.TEXT, bg=card_color, weight="NORMAL")
        if float(number_mob.width) > eff_w * 0.80:
            number_mob.scale_to_fit_width(eff_w * 0.80)
        number_mob.move_to([0.0, float(body.get_center()[1]) - eff_h * 0.16, 0.0])
        parts.append(number_mob)
    if holder_text:
        holder_mob = fit_arabic_text(
            str(holder_text), max_width=eff_w * 0.78, size=MIN_FONT_SIZE, color=C.TEXT_SOFT, bg=card_color,
            max_lines=1, aligned_edge=RIGHT, strict_single_line=True, weight="Regular",
        ).move_to([float(body.get_right()[0]) - eff_w * 0.45, float(body.get_bottom()[1]) + eff_h * 0.16, 0.0])
        parts.append(holder_mob)

    for m in chrome_mobs:
        mark_lint_ignore(m)
    card = Group(*parts)
    card.card_body, card.drop_shadow = body, drop_shadow
    card.chip, card.contactless = chip_grp, contactless
    card.brand_mob, card.number_mob, card.holder_mob = brand_mob, number_mob, holder_mob
    card.card_width, card.card_height, card.aspect_ratio = eff_w, eff_h, eff_w / eff_h
    return card


def browser_screen_mockup(
    *,
    width: float | None = 5.60,
    height: float | None = None,
    accent: str = C.TEAL,
    url_text: str | None = None,
    title_text: str | None = None,
    content_mob=None,
    show_controls: bool = True,
    show_url_bar: bool = True,
    bg: str = C.BG,
):
    """Realistic-proportion 16:10 desktop browser window vector mockup (`~1.60:1` aspect ratio)."""
    from components.cards import BROWSER_SCREEN_ASPECT_RATIO
    from components.layout import mark_lint_ignore
    from components.tokens import MIN_FONT_SIZE, ui_color as _ui_color

    if height is not None and width is None:
        eff_h = max(1.60, float(height))
        eff_w = eff_h * BROWSER_SCREEN_ASPECT_RATIO
    else:
        eff_w = max(2.40, float(width if width is not None else 5.60))
        eff_h = eff_w / BROWSER_SCREEN_ASPECT_RATIO

    safe_accent = _ui_color(accent, bg)
    corner_r = min(0.18, eff_h * 0.045)
    drop_shadow = RoundedRectangle(
        corner_radius=corner_r + 0.02,
        width=eff_w + 0.08,
        height=eff_h + 0.08,
        fill_color=C.SHADOW,
        fill_opacity=0.46,
        stroke_width=0,
    ).shift(RIGHT * 0.09 + DOWN * 0.10)
    frame = RoundedRectangle(
        corner_radius=corner_r,
        width=eff_w,
        height=eff_h,
        fill_color=C.SURFACE_DEEP,
        fill_opacity=0.98,
        stroke_color=safe_accent,
        stroke_width=2.6,
    )
    chrome_h = max(0.32, eff_h * 0.12)
    chrome_bar = Rectangle(
        width=eff_w - 0.06,
        height=chrome_h,
        fill_color=C.SURFACE_ELEVATED,
        fill_opacity=0.96,
        stroke_width=0,
    ).move_to([0.0, float(frame.get_top()[1]) - chrome_h / 2.0 - 0.02, 0.0])
    chrome_div = divider(color=C.BORDER, width=eff_w - 0.06, stroke_width=1.2, opacity=0.65).move_to(
        [0.0, float(chrome_bar.get_bottom()[1]), 0.0]
    )

    parts: list = [drop_shadow, frame, chrome_bar, chrome_div]
    chrome_mobs: list = [drop_shadow, frame, chrome_bar, chrome_div]

    if show_controls:
        dot_r = min(0.055, chrome_h * 0.16)
        ctrl_dots = VGroup(
            Dot(radius=dot_r, color=C.CORAL, fill_opacity=0.92),
            Dot(radius=dot_r, color=C.GOLD, fill_opacity=0.92),
            Dot(radius=dot_r, color=C.TEAL, fill_opacity=0.92),
        ).arrange(RIGHT, buff=dot_r * 1.4).move_to(
            [float(chrome_bar.get_left()[0]) + 0.34, float(chrome_bar.get_center()[1]), 0.0]
        )
        parts.append(ctrl_dots)
        chrome_mobs.append(ctrl_dots)

    url_bar = None
    url_mob = None
    if show_url_bar:
        url_w = eff_w * 0.62
        url_h = chrome_h * 0.56
        url_bar = RoundedRectangle(
            corner_radius=url_h / 2.0,
            width=url_w,
            height=url_h,
            fill_color=C.BG_DEEP,
            fill_opacity=0.94,
            stroke_color=C.BORDER,
            stroke_width=1.0,
            stroke_opacity=0.72,
        ).move_to([eff_w * 0.06, float(chrome_bar.get_center()[1]), 0.0])
        parts.append(url_bar)
        chrome_mobs.append(url_bar)
        if url_text:
            url_mob = bignum(str(url_text), size=MIN_FONT_SIZE, color=C.TEXT_SOFT, bg=C.BG_DEEP, weight="NORMAL")
            if float(url_mob.width) > url_w * 0.86:
                url_mob.scale_to_fit_width(url_w * 0.86)
            if float(url_mob.height) > url_h * 0.72:
                url_mob.scale_to_fit_height(url_h * 0.72)
            url_mob.move_to(url_bar.get_center())
            parts.append(url_mob)

    vp_w = eff_w - 0.16
    vp_h = max(0.80, eff_h - chrome_h - 0.18)
    viewport = Rectangle(
        width=vp_w,
        height=vp_h,
        fill_color=C.BG_DEEP,
        fill_opacity=0.96,
        stroke_color=C.BORDER,
        stroke_width=0.9,
        stroke_opacity=0.75,
    ).move_to([0.0, float(chrome_bar.get_bottom()[1]) - vp_h / 2.0 - 0.06, 0.0])
    parts.append(viewport)
    chrome_mobs.append(viewport)

    title_mob = None
    inner_items: list = []
    if title_text:
        title_mob = fit_arabic_text(
            str(title_text),
            max_width=vp_w * 0.86,
            size=SIZE.subhead,
            color=C.CREAM,
            bg=C.BG_DEEP,
            max_lines=1,
            aligned_edge=ORIGIN,
            strict_single_line=True,
            weight="Bold",
        )
        inner_items.append(title_mob)
    if content_mob is not None:
        inner_items.append(content_mob)
    if inner_items:
        inner = Group(*inner_items).arrange(DOWN, buff=0.18)
        if float(inner.width) > vp_w * 0.88:
            inner.scale_to_fit_width(vp_w * 0.88)
        if float(inner.height) > vp_h * 0.86:
            inner.scale_to_fit_height(vp_h * 0.86)
        inner.move_to(viewport.get_center())
        parts.append(inner)

    for m in chrome_mobs:
        mark_lint_ignore(m)
    browser = Group(*parts)
    browser.frame = frame
    browser.drop_shadow = drop_shadow
    browser.chrome_bar = chrome_bar
    browser.url_bar = url_bar
    browser.viewport = viewport
    browser.screen = viewport
    browser.url_mob = url_mob
    browser.title_mob = title_mob
    browser.content_mob = content_mob
    browser.screen_width = eff_w
    browser.screen_height = eff_h
    browser.aspect_ratio = eff_w / eff_h
    return browser
PANEL_ALT = C.PANEL_SURFACE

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


def _s78_disconnected_racks() -> tuple[VGroup, VGroup, DashedLine, VGroup]:
    """Build disconnected server rack pair for S78ThreeObstacles."""
    rack_r = server_rack(width=0.98, height=1.60, accent=SKY, mode="mini", fill_color=PANEL_BG)
    rack_l = server_rack(width=0.98, height=1.60, accent=SKY, mode="mini", fill_color=PANEL_BG)
    racks_pair = rtl_row(rack_r, rack_l, buff=1.05)
    broken_link = DashedLine(rack_r.get_left(), rack_l.get_right(), color=CORAL, stroke_width=2.4, dash_length=0.14)
    bx1 = Line(np.array([-0.14, 0.14, 0.0]), np.array([0.14, -0.14, 0.0]), color=CORAL, stroke_width=2.6).match_x(broken_link).match_y(broken_link)
    bx2 = Line(np.array([0.14, 0.14, 0.0]), np.array([-0.14, -0.14, 0.0]), color=CORAL, stroke_width=2.6).match_x(broken_link).match_y(broken_link)
    x_mark = VGroup(bx1, bx2)
    return VGroup(racks_pair, broken_link, x_mark), rack_r, broken_link, x_mark


def _s80_blocked_brand_row(brand: str, icon_name: str, brand_color: str) -> VGroup:
    """Boxless global gateway row with APCA-compliant brand tint and crisp coral X."""
    b_lbl = ar_body_line(
        brand,
        size=SIZE.body,
        weight="NORMAL",
        color=CREAM,
        max_width=2.4,
        alignment="LEFT",
        strict_single_line=True,
        allow_latin=True,
    )
    b_logo = load_brand_icon(icon_name, brand_color, bg=PANEL_ALT)
    brand_grp = brand_lockup(b_logo, b_lbl, rtl=False, buff=0.20)
    half = max(0.18, float(b_lbl.height) * 0.48)
    xl1 = Line(np.array([-half, half, 0.0]), np.array([half, -half, 0.0]), color=CORAL, stroke_width=2.8)
    xl2 = Line(np.array([half, half, 0.0]), np.array([-half, -half, 0.0]), color=CORAL, stroke_width=2.8)
    x_ic = VGroup(xl1, xl2)
    gap_w = max(0.55, 4.35 - float(brand_grp.width) - float(x_ic.width))
    top_row = VGroup(brand_grp, x_ic).arrange(RIGHT, buff=gap_w, aligned_edge=ORIGIN)
    rule = divider(color=CORAL, width=max(4.45, float(top_row.width)), stroke_width=1.8, opacity=0.45)
    return VGroup(top_row, rule).arrange(DOWN, buff=0.14)


class S77AppBreaksDayOne(ShotScene):
    """Realistic Smartphone App Mockup with live stalled upload UI, signal-drop waves & error state."""

    def construct(self):
        p = bg(
            "ch08_10/phone_upload_crop.jpg",
            darken=0.40,
            tint=0.52,
            scrims=(("top", 0.90, 0.42), ("bottom", 0.92, 0.52)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "معاملتك تنقطع بنص الطريق",
            accent=CORAL,
            title_size=SIZE.main_title,
        )

        # RIGHT (Primary / Hero in RTL): Commanding tall ~9:19.5 Smartphone Mockup with crisp vector interrupted-upload UI (no nested phone photo)
        phone_ui = smartphone_mockup(
            width=2.48,
            height=5.06,
            accent=CORAL,
            status_color=CORAL,
            badge_text="انقطاع",
            title_text="فشل الرفع",
            sub_text=None,
            icon_name="wifi-off",
            show_qr=False,
            show_chip=False,
            show_bars=True,
            bar_values=((0.42, CORAL), (0.18, C.BORDER)),
            show_scan_arc=False,
            show_status_chrome=True,
            badge_size=38,
            title_size=34,
        )

        # LEFT (Secondary): Stalled Upload Telemetry + Narrative + Wide Progress Bar + standalone documentary inset
        stall_lbl = ar_title(
            "توقّف الرفع",
            size=SIZE.card_title,
            color=C.CORAL_TINT,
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
        pbar.value_mob.set_color(C.CORAL_TINT)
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
            title_size=SIZE.main_title,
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
            value_size=32,
        )
        net_gauge.value_mob.set_color(C.CORAL_TINT)
        net_head = ar_title(
            "الإنترنت",
            size=SIZE.card_title,
            color=C.CORAL_TINT,
            max_width=3.6,
            alignment="CENTER",
            strict_single_line=True,
        )
        net_sub = ar_body_line(
            "اتصال متقطع",
            size=SIZE.body,
            color=CREAM,
            max_width=3.6,
            alignment="CENTER",
        )

        # 2. CENTER: Disconnected Server Rack Cluster (الأنظمة)
        sys_visual, rack_r, broken_link, x_mark = _s78_disconnected_racks()
        sys_head = ar_title("الأنظمة", size=SIZE.card_title, color=C.SKY_TINT, max_width=3.6, alignment="CENTER", strict_single_line=True)
        sys_sub = ar_body_line(
            "دوائر منفصلة",
            size=SIZE.body,
            color=CREAM,
            max_width=3.6,
            alignment="CENTER",
        )

        # 3. LEFT: 3D Training Progress Ring (التدريب) — qualitative, zero unsourced percentage
        train_ring = gauge_rtl(
            26,
            None,
            max_value=100.0,
            value_text="محدود",
            is_percent=False,
            radius=1.14,
            color=GOLD,
            value_size=32,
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
        train_sub = ar_body_line(
            "تأهيل غير مكتمل",
            size=SIZE.body,
            color=CREAM,
            max_width=3.6,
            alignment="CENTER",
        )
        d1 = divider(color=HAIRLINE, height=3.75, orientation="v", stroke_width=1.4, opacity=0.38)
        d2 = divider(color=HAIRLINE, height=3.75, orientation="v", stroke_width=1.4, opacity=0.38)
        icon_gap = 0.72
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

        net_head.next_to(visuals_row, DOWN, buff=0.38).match_x(net_gauge)
        sys_head.next_to(visuals_row, DOWN, buff=0.38).match_x(sys_visual).match_y(net_head)
        train_head.next_to(visuals_row, DOWN, buff=0.38).match_x(train_ring).match_y(net_head)
        sub_anchor = Group(net_head, sys_head, train_head)
        net_sub.next_to(sub_anchor, DOWN, buff=0.20).match_x(net_gauge)
        sys_sub.next_to(sub_anchor, DOWN, buff=0.20).match_x(sys_visual).match_y(net_sub)
        train_sub.next_to(sub_anchor, DOWN, buff=0.20).match_x(train_ring).match_y(net_sub)

        col1 = Group(net_gauge, net_head, net_sub)
        col1.visual = net_gauge
        col1.title_mob = net_head
        col2 = Group(sys_visual, sys_head, sys_sub)
        col2.visual = sys_visual
        col2.title_mob = sys_head
        col3 = Group(train_ring, train_head, train_sub)
        col3.visual = train_ring
        col3.title_mob = train_head
        align_rtl_columns([col1, col2, col3])
        net_gauge.match_y(sys_visual)
        train_ring.match_y(sys_visual)
        row = Group(col1, d1, col2, d2, col3)
        grid.place_in_body(row, header_mob=hdr, gap=0.46)
        self.dividers = (d1, d2)
        self.row_icons = (net_gauge, sys_visual, train_ring)

        def go(scene):
            pkt = Dot(point=rack_r.get_left(), radius=0.075, color=SKY)
            scene.play(
                animate_speedometer_gauge(net_gauge, 22, start_value=68, run_time=1.05),
                MoveAlongPath(pkt, Line(rack_r.get_left(), broken_link.get_center()), run_time=0.85),
                Indicate(x_mark, color=CORAL, scale_factor=1.35, run_time=0.95),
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
            title_size=SIZE.main_title,
        )

        # RIGHT: Unified tall ~9:19.5 Digital Smartphone Node (إلكتروني أولاً) — height balanced with 3D dossier
        phone_node = smartphone_mockup(
            width=1.66,
            height=3.32,
            accent=TEAL,
            status_color=TEAL,
            title_text="معاملة",
            sub_text=None,
            title_size=40,
            icon_name=None,
            show_bio_header=False,
            show_qr=False,
            show_chip=False,
            show_bars=True,
            bar_values=((0.78, TEAL), (0.45, GOLD)),
            show_scan_arc=False,
            show_status_chrome=True,
        )
        r_head = ar_title("إلكتروني أولاً", size=SIZE.card_title, color=C.TEAL_LIGHT, max_width=3.8, alignment="CENTER", strict_single_line=True)
        r_sub = ar_body_line("رفع بالموبايل", size=SIZE.body, color=CREAM, max_width=3.6, alignment="CENTER")
        r_txt = Group(r_head, r_sub).arrange(DOWN, buff=0.16)
        right_unit = Group(phone_node, r_txt).arrange(DOWN, buff=0.20)
        right_unit.visual = phone_node
        right_unit.title_mob = r_txt

        # CENTER: Geared Conveyor Belt + Reversal Arrow (wider span for 10% safe margins)
        belt_top = Line(RIGHT * 1.75 + UP * 0.16, LEFT * 1.75 + UP * 0.16, color=GOLD, stroke_width=2.4)
        belt_bot = Line(RIGHT * 1.75 + DOWN * 0.16, LEFT * 1.75 + DOWN * 0.16, color=GOLD, stroke_width=2.4)
        rollers = VGroup(*[
            Circle(arc_center=[x, 0.0, 0.0], radius=0.16, color=GOLD, fill_color=PANEL_BG, fill_opacity=1.0, stroke_width=2.8)
            for x in (-1.50, 0.0, 1.50)
        ])
        doc_pkt = RoundedRectangle(corner_radius=0.04, width=0.42, height=0.52, fill_color=TEAL, fill_opacity=0.92, stroke_color=CREAM, stroke_width=1.8).next_to(belt_top, UP, buff=0.08)
        belt_asm = VGroup(doc_pkt, belt_top, rollers, belt_bot)
        rev_arrow = Arrow(RIGHT * 1.65, LEFT * 1.65, color=CORAL, stroke_width=2.6)
        rev_lbl = ar_body_line("تراجع للورق", size=SIZE.body, color=C.CORAL_TINT, max_width=3.2, alignment="CENTER")
        conveyor = VGroup(belt_asm, rev_arrow, rev_lbl).arrange(DOWN, buff=0.22)

        # LEFT: True 3D A4 Document Stack (~1:1.414) + Ink Stamp (يعود للورق)
        paper_dossier = dossier_3d(
            width=1.78,
            cover_color=C.SURFACE_ELEVATED,
            page_color=CREAM,
            accent=CORAL,
            clause_lines=4,
            tilt_deg=(14, -18),
            bg=C.BG,
        )
        stamp_mark = Circle(radius=0.30, color=CORAL, fill_color=CORAL, fill_opacity=0.26, stroke_width=3.0)
        stamp_mark.next_to(paper_dossier, DOWN, buff=-0.46).align_to(paper_dossier, LEFT)
        paper_stack_3d = Group(paper_dossier, stamp_mark)
        frame_3d_safe(paper_stack_3d)
        l_head = ar_title("يعود للورق", size=SIZE.card_title, color=C.CORAL_TINT, max_width=3.85, alignment="CENTER", strict_single_line=True)
        l_sub = ar_body_line("ازدواجية العمل", size=SIZE.body, color=CREAM, max_width=3.85, alignment="CENTER")
        l_txt = Group(l_head, l_sub).arrange(DOWN, buff=0.16)
        left_unit = Group(paper_stack_3d, l_txt).arrange(DOWN, buff=0.20)
        left_unit.visual = paper_stack_3d
        left_unit.title_mob = l_txt

        diagram = rtl_row(right_unit, conveyor, left_unit, buff=0.54, aligned_edge=ORIGIN)
        align_rtl_columns([right_unit, left_unit])
        grid.place_in_body(diagram, header_mob=hdr, gap=0.46)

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
            title_size=SIZE.main_title,
        )

        # RIGHT (Primary): Boxless Global Gateways Column with Blocked Stripe (#A5A0FF APCA-safe) & PayPal rows
        r_title = ar_title(
            "البوابات العالمية",
            size=SIZE.card_title,
            color=C.CORAL_TINT,
            max_width=4.8,
            alignment="RIGHT",
            strict_single_line=True,
        )
        stripe_row = _s80_blocked_brand_row("Stripe", "stripe-s", C.BRAND_STRIPE)
        paypal_row = _s80_blocked_brand_row("PayPal", "paypal", C.BRAND_PAYPAL)
        global_cards = VGroup(stripe_row, paypal_row).arrange(DOWN, buff=0.26)
        r_status = ar_body_line(
            "غير مدعومة بالعراق",
            size=SIZE.body,
            weight="NORMAL",
            color=C.CORAL_TINT,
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
            width=2.82,
            card_color=PANEL_ALT,
            accent=TEAL,
            chip_color=GOLD,
            stripe_color=TEAL,
            show_chip=True,
            show_digits=True,
            tilt_deg=(14, -20),
            bg=PANEL_BG,
        )
        l_item1 = ar_body_line(
            "تعمل بعمولة بيع",
            size=SIZE.body,
            weight="NORMAL",
            color=CREAM,
            max_width=4.6,
            alignment="RIGHT",
            strict_single_line=True,
        )
        l_item2 = ar_body_line(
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
        icon_gap = 0.62
        col_gap = 0.58
        vdiv = divider(color=HAIRLINE, height=4.40, orientation="v", stroke_width=1.4, opacity=0.38)
        global_cards.next_to(vdiv, RIGHT, buff=icon_gap)
        pos_card.next_to(vdiv, LEFT, buff=icon_gap)
        pos_card.match_y(global_cards)
        icon_row = VGroup(global_cards, pos_card)
        icon_row.match_y(vdiv)

        r_title.next_to(vdiv, RIGHT, buff=col_gap).next_to(icon_row, UP, buff=0.30, coor_mask=[0, 1, 0])
        l_title.next_to(vdiv, LEFT, buff=col_gap).align_to(r_title, DOWN)

        r_status.next_to(vdiv, RIGHT, buff=col_gap).next_to(icon_row, DOWN, buff=0.30, coor_mask=[0, 1, 0])
        l_items.next_to(vdiv, LEFT, buff=col_gap).align_to(r_status, UP)

        r_inner = VGroup(r_title, global_cards, r_status)
        r_inner.visual = global_cards
        r_inner.title_mob = r_title
        l_inner = VGroup(l_title, pos_card, l_items)
        l_inner.visual = pos_card
        l_inner.title_mob = l_title
        align_rtl_columns([r_inner, l_inner])
        pos_card.match_y(global_cards)
        rail_h = max(float(r_inner.height), float(l_inner.height))
        r_rail = divider(color=CORAL, height=rail_h, orientation="v", stroke_width=2.6, opacity=1.0).next_to(r_inner, RIGHT, buff=0.24).match_y(r_inner)
        l_rail = divider(color=TEAL, height=rail_h, orientation="v", stroke_width=2.6, opacity=1.0).next_to(l_inner, RIGHT, buff=0.24).match_y(l_inner)
        global_ui = VGroup(r_rail, r_inner)
        local_ui = VGroup(l_rail, l_inner)
        vdiv.match_y(global_ui)

        comp = VGroup(global_ui, vdiv, local_ui)
        grid.place_in_body(comp, header_mob=hdr, gap=0.38)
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
            title_size=SIZE.main_title,
        )

        # RIGHT (Primary): Concrete 3D Qi Payment Card + Official Gateway Rate Column
        r_head_lbl = ar_title(
            "الدفع بواسطة كي",
            size=38,
            color=C.GOLD_LIGHT,
            max_width=4.15,
            alignment="RIGHT",
            strict_single_line=True,
        )
        r_head = brand_lockup(load_product_logo("qi.svg"), r_head_lbl, rtl=True, buff=0.18)
        qi_card = bank_card_3d(
            width=2.55,
            card_color=PANEL_ALT,
            accent=GOLD,
            chip_color=GOLD,
            stripe_color=TEAL,
            show_chip=True,
            show_digits=True,
            tilt_deg=(14, -18),
            bg=PANEL_BG,
        )
        col_w = max(4.45, float(r_head.width))
        r_rule = divider(color=GOLD, width=col_w, stroke_width=2.4, opacity=0.72)

        rate1 = ar_body_line(
            f"محلي: {ar_numeric_expr(QI_LOCAL_COMMISSION_PCT)}",
            size=SIZE.body,
            color=C.TEAL_LIGHT,
            max_width=col_w,
            alignment="RIGHT",
            strict_single_line=True,
            weight="NORMAL",
        )
        intl_range = f"{ar_numeric_expr(QI_INTL_COMMISSION_LOW_PCT)} إلى {ar_numeric_expr(QI_INTL_COMMISSION_HIGH_PCT)}"
        rate2 = ar_body_line(
            f"دولي: {intl_range}",
            size=SIZE.body,
            color=CREAM,
            max_width=col_w,
            alignment="RIGHT",
            strict_single_line=True,
            weight="NORMAL",
        )
        r_inner = rtl_stack(r_head, qi_card, r_rule, rate1, rate2, buff=0.22, aligned_edge=RIGHT)
        accent_rule = divider(color=GOLD, height=r_inner.height, orientation="v", stroke_width=2.6, opacity=1.0)
        terminal = rtl_row(accent_rule, r_inner, buff=0.26, aligned_edge=UP)

        # LEFT (Secondary): True-3D Horizontal RTL Bar Chart
        chart = bar_chart_rtl(
            [
                ("محلي · كي", 1.0, QI_LOCAL_COMMISSION_PCT, C.TEAL_LIGHT),
                ("دولي · أدنى", 2.0, QI_INTL_COMMISSION_LOW_PCT, C.GOLD_LIGHT),
                ("دولي أعلى", 2.75, QI_INTL_COMMISSION_HIGH_PCT, C.CORAL_SOFT),
            ],
            max_value=3.5,
            width=4.65,
            bar_height=0.10,
            depth=0.08,
            row_buff=0.24,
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
        layout = split_columns(terminal, chart, buff=0.52, aligned_edge=ORIGIN, divider=vdiv)
        grid.place_in_body(layout, header_mob=hdr, gap=0.36)

        attach_fg_pulse(self, accent_rule, base_opacity=0.82, amp=0.16, freq=2.2)
        attach_fg_float(self, qi_card, amp=0.035, freq=1.6)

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
            "عمولة 100,000 دينار",
            accent=GOLD,
            title_size=SIZE.main_title,
        )

        # RIGHT: 2,000 دينار calculator with concrete 3D international card + proportional 2% deduction split blocks
        r_card = bank_card_3d(width=1.85, card_color=PANEL_ALT, accent=GOLD, chip_color=GOLD, stripe_color=TEAL, tilt_deg=(12, -16), bg=PANEL_BG)
        r_hero, _, _ = build_inline_metric_unit(
            "2,000", "دينار", value_size=64, unit_size=SIZE.body, value_color=GOLD, unit_color=CREAM, aligned_edge=DOWN, buff=0.16
        )
        r_top = rtl_row(r_card, r_hero, buff=0.22, aligned_edge=ORIGIN)
        r_rate = ar_body_line(f"دولي · {ar_numeric_expr(QI_INTL_COMMISSION_LOW_PCT)}", size=SIZE.body, weight="NORMAL", color=C.GOLD_LIGHT, max_width=4.8, alignment="RIGHT", strict_single_line=True)
        r_bar = rtl_row(
            block_3d(4.42, 0.16, 0.12, TEAL, fill_opacity=0.92, tilt_deg=(10, 0)),
            block_3d(0.18, 0.16, 0.16, GOLD, fill_opacity=0.98, tilt_deg=(10, 0)),
            buff=0.05,
        )
        r_rem = ar_body_line("يبقى 98,000 دينار", size=SIZE.body, weight="NORMAL", color=C.TEAL_LIGHT, max_width=4.8, alignment="RIGHT", strict_single_line=True)
        right_col = rtl_stack(r_top, r_rate, r_bar, r_rem, buff=0.18, aligned_edge=RIGHT)

        # LEFT: 2,750 دينار calculator with concrete 3D international card + proportional 2.75% deduction split blocks
        l_card = bank_card_3d(width=1.85, card_color=PANEL_ALT, accent=CORAL, chip_color=GOLD, stripe_color=CORAL, tilt_deg=(12, -16), bg=PANEL_BG)
        l_hero, _, _ = build_inline_metric_unit(
            "2,750", "دينار", value_size=64, unit_size=SIZE.body, value_color=CORAL, unit_color=CREAM, aligned_edge=DOWN, buff=0.16
        )
        l_top = rtl_row(l_card, l_hero, buff=0.22, aligned_edge=ORIGIN)
        l_rate = ar_body_line(f"دولي · {ar_numeric_expr(QI_INTL_COMMISSION_HIGH_PCT)}", size=SIZE.body, weight="NORMAL", color=C.CORAL_SOFT, max_width=4.8, alignment="RIGHT", strict_single_line=True)
        l_bar = rtl_row(
            block_3d(4.36, 0.16, 0.12, TEAL, fill_opacity=0.92, tilt_deg=(10, 0)),
            block_3d(0.24, 0.16, 0.16, CORAL, fill_opacity=0.98, tilt_deg=(10, 0)),
            buff=0.05,
        )
        l_rem = ar_body_line("يبقى 97,250 دينار", size=SIZE.body, weight="NORMAL", color=C.TEAL_LIGHT, max_width=4.8, alignment="RIGHT", strict_single_line=True)
        left_col = rtl_stack(l_top, l_rate, l_bar, l_rem, buff=0.18, aligned_edge=RIGHT)

        vdiv = divider(color=HAIRLINE, height=3.15, orientation="v", stroke_width=1.4, opacity=0.38)
        cols = split_columns(right_col, left_col, buff=0.52, aligned_edge=ORIGIN, divider=vdiv)

        foot_rule = divider(color=TEAL, width=10.8, stroke_width=2.0, opacity=0.45)
        setup_lbl = ar_body_line("التنصيب والربط: مجاناً · بلا اشتراك معلن", size=SIZE.body, weight="NORMAL", color=C.TEAL_LIGHT, max_width=9.6, alignment="RIGHT", strict_single_line=True)
        setup_note = brand_lockup(load_product_logo("qi.svg"), setup_lbl, rtl=True, buff=0.22)
        footer = Group(foot_rule, setup_note).arrange(DOWN, buff=0.16, aligned_edge=RIGHT)

        body = Group(cols, footer).arrange(DOWN, buff=0.30)
        grid.place_in_body(body, header_mob=hdr, gap=0.40, valign="BOTTOM")

        attach_fg_float(self, r_card, amp=0.03, freq=1.5)
        attach_fg_float(self, l_card, amp=0.03, freq=1.5, phase=1.4)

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
            "سقف البوابة والمصغّر",
            accent=GOLD,
            title_size=SIZE.main_title,
        )

        # RIGHT: Concrete 3D Gateway Card + Cap Meter («الدفع بواسطة كي» via brand_lockup)
        r_head = ar_title("سقف البوابة", size=SIZE.card_title, color=C.TEAL_LIGHT, max_width=4.8, alignment="RIGHT", strict_single_line=True)
        r_brand_lbl = ar_body_line("الدفع بواسطة كي", size=SIZE.body, weight="NORMAL", color=C.GOLD_LIGHT, max_width=4.20, alignment="RIGHT", strict_single_line=True)
        r_brand = brand_lockup(load_product_logo("qi.svg"), r_brand_lbl, rtl=True, buff=0.20)
        gw_card = bank_card_3d(width=2.15, card_color=PANEL_ALT, accent=TEAL, chip_color=GOLD, stripe_color=TEAL, tilt_deg=(12, -18), bg=PANEL_BG)
        cap_meter = progress_bar_rtl(
            QI_TXN_CAP_IQD_AR,
            0.01,
            value_text="1%",
            is_percent=True,
            color=GOLD,
            width=4.70,
            height=0.10,
            depth=0.08,
            label_size=SIZE.body,
            label_weight="Regular",
        )
        if getattr(cap_meter, "value_mob", None) is not None:
            cap_meter.value_mob.set_color(CREAM)
        r_rate = ar_body_line(f"محلي: {ar_numeric_expr(QI_LOCAL_COMMISSION_PCT)}", size=SIZE.body, color=CREAM, max_width=4.8, alignment="RIGHT")
        r_inner = Group(r_head, r_brand, gw_card, cap_meter, r_rate).arrange(DOWN, buff=0.20, aligned_edge=RIGHT)
        r_rail = divider(color=TEAL, height=r_inner.height, orientation="v", stroke_width=2.6, opacity=1.0)
        right_unit = rtl_row(r_rail, r_inner, buff=0.26, aligned_edge=UP)

        # LEFT: Concrete Mini-App Smartphone Visual + SuperQi flat brand_lockup (rtl=False for Latin brand)
        mini_range = f"{ar_numeric_expr('2%')} إلى {ar_numeric_expr('6%')}"
        l_head = ar_title("تطبيق مصغّر", size=SIZE.card_title, color=C.TEXT_LAVENDER, max_width=4.8, alignment="RIGHT", strict_single_line=True)
        l_brand_lbl = ar_body_line("SuperQi", size=SIZE.body, weight="NORMAL", color=CREAM, max_width=4.20, alignment="RIGHT", strict_single_line=True, allow_latin=True)
        l_brand = brand_lockup(load_product_logo("superqi.png"), l_brand_lbl, rtl=False, buff=0.20)
        mini_phone = smartphone_mockup(
            width=0.92,
            height=2.00,
            accent=VIOLET,
            status_color=VIOLET,
            icon_name=None,
            show_bio_header=False,
            show_qr=False,
            show_chip=False,
            show_bars=False,
            show_app_grid=True,
            show_scan_arc=False,
            show_status_chrome=False,
        )
        layer_gw = block_3d(0.66, 0.15, 0.12, TEAL, fill_opacity=0.94, tilt_deg=(10, 0))
        layer_pl = block_3d(3.92, 0.15, 0.12, VIOLET, fill_opacity=0.94, tilt_deg=(10, 0))
        stack_bar = rtl_row(layer_gw, layer_pl, buff=0.06)
        l_gw = ar_body_line(f"بوابة: {ar_numeric_expr('1%')}", size=SIZE.body, color=CREAM, max_width=3.4, alignment="RIGHT")
        l_plat = ar_body_line(f"منصة: {mini_range}", size=SIZE.body, color=CREAM, max_width=3.4, alignment="RIGHT")
        l_info = rtl_stack(l_gw, l_plat, buff=0.14, aligned_edge=RIGHT)
        l_mid = rtl_row(mini_phone, l_info, buff=0.28, aligned_edge=ORIGIN)
        l_inner = Group(l_head, l_brand, l_mid, stack_bar).arrange(DOWN, buff=0.20, aligned_edge=RIGHT)
        l_rail = divider(color=VIOLET, height=l_inner.height, orientation="v", stroke_width=2.6, opacity=1.0)
        left_unit = rtl_row(l_rail, l_inner, buff=0.26, aligned_edge=UP)

        vdiv = divider(color=HAIRLINE, height=max(right_unit.height, left_unit.height), orientation="v", stroke_width=1.4, opacity=0.38)
        comp = split_columns(right_unit, left_unit, buff=0.56, aligned_edge=UP, divider=vdiv)
        grid.place_in_body(comp, header_mob=hdr, gap=0.36)
        attach_fg_float(self, gw_card, amp=0.03, freq=1.5)
        attach_fg_float(self, mini_phone, amp=0.03, freq=1.5, phase=1.4)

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
            [right_unit, vdiv, left_unit],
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
            title_size=SIZE.main_title,
        )

        # RIGHT (Primary): ISO 7810 ID-1 (1.586:1) Smart Bank Card + 1,000 دينار + explicit دينار remainder + deduction bar
        card_grp = bank_card_mockup(
            width=1.34,
            accent=TEAL,
            card_color=PANEL_ALT,
            show_chip=True,
            show_stripe=False,
            show_contactless=False,
        )
        chip = card_grp.chip
        r_hero, _, _ = build_inline_metric_unit(
            "1,000", "دينار", value_size=68, unit_size=SIZE.body, value_color=C.TEAL_LIGHT, unit_color=CREAM, aligned_edge=DOWN, buff=0.18
        )
        r_top = rtl_row(card_grp, r_hero, buff=0.22)
        r_lbl = ar_title("بطاقة محلية", size=SIZE.card_title, color=C.TEAL_LIGHT, max_width=4.8, alignment="RIGHT", strict_single_line=True)
        r_rem = ar_body_line("يبقى 99,000 دينار", size=SIZE.body, color=CREAM, max_width=4.8, alignment="RIGHT", strict_single_line=True, weight="NORMAL")
        # Proportional 1% deduction bar: dimensions=[0.048, 0.20, 0.15]
        r_bar = rtl_row(
            block_3d(4.712, 0.20, 0.12, TEAL, fill_opacity=0.90, tilt_deg=(10, 0)),
            block_3d(0.048, 0.20, 0.15, GOLD, fill_opacity=0.98, tilt_deg=(10, 0)),
            buff=0.04,
        )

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
            "500", "دينار", value_size=68, unit_size=SIZE.body, value_color=C.SKY_TINT, unit_color=CREAM, aligned_edge=DOWN, buff=0.18
        )
        l_top = rtl_row(qr_grp, l_hero, buff=0.22)
        l_lbl = ar_title("بطاقة بالرمز", size=SIZE.card_title, color=C.SKY_TINT, max_width=4.8, alignment="RIGHT", strict_single_line=True)
        l_rem = ar_body_line("يبقى 99,500 دينار", size=SIZE.body, color=CREAM, max_width=4.8, alignment="RIGHT", strict_single_line=True, weight="NORMAL")
        # Proportional 0.5% deduction bar: dimensions=[0.025, 0.20, 0.15]
        l_bar = rtl_row(
            block_3d(4.735, 0.20, 0.12, TEAL, fill_opacity=0.90, tilt_deg=(10, 0)),
            block_3d(0.025, 0.20, 0.15, CORAL, fill_opacity=0.98, tilt_deg=(10, 0)),
            buff=0.04,
        )

        # Anchor paired top rows directly to vdiv with exact Y and gap symmetry
        icon_gap = 0.50
        vdiv = divider(color=HAIRLINE, height=2.65, orientation="v", stroke_width=1.4, opacity=0.38)
        r_top.next_to(vdiv, RIGHT, buff=icon_gap)
        l_top.next_to(vdiv, LEFT, buff=icon_gap)
        l_top.match_y(r_top)
        top_row = Group(r_top, l_top)
        top_row.align_to(vdiv, UP)

        r_sub = rtl_stack(r_lbl, r_rem, r_bar, buff=0.14, aligned_edge=RIGHT)
        l_sub = rtl_stack(l_lbl, l_rem, l_bar, buff=0.14, aligned_edge=RIGHT)
        r_sub.next_to(vdiv, RIGHT, buff=icon_gap).next_to(top_row, DOWN, buff=0.16, coor_mask=[0, 1, 0])
        l_sub.next_to(vdiv, LEFT, buff=icon_gap).align_to(r_sub, UP)

        right_col = Group(r_top, r_sub)
        left_col = Group(l_top, l_sub)
        cols = Group(right_col, vdiv, left_col)
        self.divider = vdiv
        self.right_icon = r_top
        self.left_icon = l_top

        foot_rule = divider(color=TEAL, width=10.8, stroke_width=2.0, opacity=0.45)
        foot_l1_txt = ar_body_line("الدفع بواسطة كي · محفظة كي", size=SIZE.body, color=C.TEAL_LIGHT, max_width=9.6, alignment="RIGHT", strict_single_line=True, weight="NORMAL")
        foot_l1 = brand_lockup(load_product_logo("qi.svg"), foot_l1_txt, rtl=True, buff=0.22)
        foot_l2 = ar_body_line(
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
            title_size=SIZE.main_title,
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
            "0", "د.ع", value_size=76, unit_size=SIZE.body, value_color=GREEN, unit_color=CREAM, aligned_edge=DOWN, buff=0.18
        )
        r_top = rtl_row(shield_grp, r_hero, buff=0.28)
        r_sub = ar_body_line(
            f"جوه {QI_SMALL_TICKET_THRESHOLD_AR}",
            size=SIZE.body,
            weight="NORMAL",
            color=CREAM,
            max_width=4.8,
            alignment="RIGHT",
            strict_single_line=True,
        )
        slider_track = divider(color=HAIRLINE, width=4.4, stroke_width=2.4, opacity=0.75)
        slider_green = divider(color=GREEN, width=2.0, stroke_width=3.2, opacity=1.0).align_to(slider_track, RIGHT).match_y(slider_track)
        slider_knob = Circle(arc_center=slider_green.get_left() + RIGHT * 0.70, radius=0.14, color=GREEN, fill_color=CREAM, fill_opacity=1.0, stroke_width=3.0)
        slider = VGroup(slider_track, slider_green, slider_knob)
        right_col = rtl_stack(r_top, slider, r_sub, buff=0.24, aligned_edge=RIGHT)

        # LEFT: Merchant Onboarding Checklist (شروط الربط — subordinate bold section scale)
        l_head = ar_title(
            "شروط الربط",
            size=SIZE.card_title,
            color=C.GOLD_LIGHT,
            max_width=5.2,
            alignment="RIGHT",
            strict_single_line=True,
        )
        chk_rows = VGroup(
            *[
                ar_body_line(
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
        qi_tag_txt = ar_body_line(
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
            title_size=SIZE.main_title,
        )

        intl_range = f"{ar_numeric_expr(QI_INTL_COMMISSION_LOW_PCT)} إلى {ar_numeric_expr(QI_INTL_COMMISSION_HIGH_PCT)}"
        mini_range = f"{ar_numeric_expr('2%')} إلى {ar_numeric_expr('6%')}"

        def _channel_device(kind: str, accent: str) -> VMobject:
            if kind == "card":
                return bank_card_3d(
                    width=1.08,
                    card_color=PANEL_ALT,
                    accent=accent,
                    chip_color=GOLD,
                    stripe_color=accent,
                    show_chip=True,
                    show_digits=False,
                    tilt_deg=(10, -14),
                    bg=PANEL_BG,
                )
            if kind == "qr":
                q_frame = RoundedRectangle(corner_radius=0.06, width=0.68, height=0.68, fill_color=PANEL_ALT, fill_opacity=0.96, stroke_color=accent, stroke_width=2.2)
                q_grid = VGroup(
                    Rectangle(width=0.16, height=0.16, fill_color=accent, fill_opacity=0.95, stroke_width=0),
                    Rectangle(width=0.16, height=0.16, fill_color=accent, fill_opacity=0.95, stroke_width=0),
                    Rectangle(width=0.16, height=0.16, fill_color=accent, fill_opacity=0.95, stroke_width=0),
                    Rectangle(width=0.13, height=0.13, fill_color=GOLD, fill_opacity=0.95, stroke_width=0),
                ).arrange_in_grid(rows=2, cols=2, buff=0.11).match_x(q_frame).match_y(q_frame)
                return VGroup(q_frame, q_grid)
            return smartphone_mockup(
                height=0.94,
                accent=accent,
                status_color=accent,
                icon_name=None,
                show_bio_header=False,
                show_qr=True,
                show_chip=True,
                show_bars=True,
                bar_values=((0.84, accent), (0.58, GOLD)),
                show_scan_arc=False,
                show_status_chrome=False,
            )

        def _channel_row(
            heading: str,
            rate_lines: list[str],
            accent: str,
            bar_frac: float,
            *,
            logo_file: str,
            device_kind: str,
            allow_latin: bool = False,
        ) -> tuple[Group, VMobject]:
            h_mob = ar_title(heading, size=34, color=accent, max_width=4.15, alignment="RIGHT", strict_single_line=True, allow_latin=allow_latin)
            brand_grp = brand_lockup(load_product_logo(logo_file), h_mob, rtl=not allow_latin, buff=0.20)
            dev_mob = _channel_device(device_kind, accent)

            bar_w = 4.25
            track = block_3d(bar_w, 0.14, 0.10, PANEL_ALT, fill_opacity=0.95, tilt_deg=(10, 0))
            fill = block_3d(max(0.26, bar_w * bar_frac), 0.14, 0.14, accent, fill_opacity=0.96, tilt_deg=(10, 0))
            fill.align_to(track, RIGHT).match_y(track)
            bar_grp = VGroup(track, fill)

            txt_and_bar = rtl_stack(brand_grp, bar_grp, buff=0.14, aligned_edge=RIGHT)
            dev_slot = Rectangle(width=1.12, height=0.96, fill_opacity=0, stroke_opacity=0)
            dev_mob.match_x(dev_slot).match_y(dev_slot)
            right_inner = rtl_row(Group(dev_slot, dev_mob), txt_and_bar, buff=0.24, aligned_edge=ORIGIN)
            brand_slot = Rectangle(width=5.85, height=1.14, fill_opacity=0, stroke_opacity=0)
            right_inner.align_to(brand_slot, RIGHT).match_y(brand_slot)
            right_cell = Group(brand_slot, right_inner)

            rate_mobs = [
                ar_body_line(txt, size=SIZE.body, weight="NORMAL", color=CREAM, max_width=4.35, alignment="RIGHT", strict_single_line=True)
                for txt in rate_lines
            ]
            rate_inner = rtl_stack(*rate_mobs, buff=0.08, aligned_edge=RIGHT)
            rate_slot = Rectangle(width=4.35, height=1.08, fill_opacity=0, stroke_opacity=0)
            rate_inner.align_to(rate_slot, RIGHT).match_y(rate_slot)
            left_cell = Group(rate_slot, rate_inner)

            vsep = divider(color=HAIRLINE, height=0.96, orientation="v", stroke_width=1.4, opacity=0.38)
            return split_columns(right_cell, left_cell, buff=0.44, aligned_edge=ORIGIN, divider=vsep), fill

        r1, b1 = _channel_row("الدفع بواسطة كي", [f"محلي: {ar_numeric_expr('1%')}", f"دولي: {intl_range}"], C.TEAL_LIGHT, 0.48, logo_file="qi.svg", device_kind="card")
        r2, b2 = _channel_row("محفظة كي", [f"كي: {ar_numeric_expr('0%')}", f"محلي: {ar_numeric_expr('0.5%')}"], C.GOLD_LIGHT, 0.14, logo_file="qi.svg", device_kind="qr")
        r3, b3 = _channel_row("SuperQi", [f"بوابة: {ar_numeric_expr('1%')}", f"منصة: {mini_range}"], C.SKY_TINT, 0.92, logo_file="superqi.png", device_kind="phone", allow_latin=True)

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
            title_size=SIZE.main_title,
        )

        # RIGHT (Primary): Aspect-locked 16:10 E-Commerce Storefront Browser Mockup
        woo_lbl = ar_title("WooCommerce", size=34, color=CREAM, max_width=4.40, alignment="LEFT", strict_single_line=True, allow_latin=True)
        woo_lockup = brand_lockup(load_product_logo("woocommerce.svg"), woo_lbl, rtl=False, buff=0.14)
        shop_lbl = ar_title("Shopify", size=34, color=CREAM, max_width=4.40, alignment="LEFT", strict_single_line=True, allow_latin=True)
        shop_logo = load_brand_icon("shopify", C.BRAND_SHOPIFY, bg=PANEL_BG)
        shop_lockup = brand_lockup(shop_logo, shop_lbl, rtl=False, buff=0.14)

        # Mini interactive storefront product tiles & checkout bar
        tile_specs = (TEAL, SKY, GOLD)
        tiles = VGroup(*[
            RoundedRectangle(corner_radius=0.08, width=1.24, height=0.68, fill_color=col, fill_opacity=0.20, stroke_color=col, stroke_width=2.0)
            for col in tile_specs
        ]).arrange(RIGHT, buff=0.20)
        checkout_bar = block_3d(4.16, 0.24, 0.16, TEAL, fill_opacity=0.90, tilt_deg=(8, 0))

        win_body = Group(woo_lockup, shop_lockup, tiles, checkout_bar).arrange(DOWN, buff=0.22)
        storefront = browser_screen_mockup(
            width=5.28,
            accent=TEAL,
            content_mob=win_body,
            show_controls=True,
            show_url_bar=True,
            bg=C.BG,
        )

        # LEFT (Secondary): 4 Clean Boxless Regulatory Circuit Endpoints (generous vertical spacing)
        mod_specs = [
            ("التراخيص", "ضوابط التاجر", GREEN, C.GREEN_TINT),
            ("المستهلك", "ضوابط الحماية", SKY, C.SKY_TINT),
            ("البيانات", "ضوابط قطاعية", VIOLET, C.VIOLET_TINT),
            ("الضريبة", "غير منشورة", CORAL, C.CORAL_TINT),
        ]
        reg_rows = VGroup()
        reg_colors = []
        for title_txt, desc_txt, border_col, txt_col in mod_specs:
            t_mob = ar_title(title_txt, size=SIZE.card_title, color=txt_col, max_width=4.4, alignment="RIGHT", strict_single_line=True)
            d_mob = ar_body_line(desc_txt, size=SIZE.body, weight="NORMAL", color=CREAM, max_width=4.4, alignment="RIGHT", strict_single_line=True)
            row_txt = rtl_stack(t_mob, d_mob, buff=0.18, aligned_edge=RIGHT)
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
            title_size=SIZE.main_title,
        )

        # RIGHT (Primary): 3D Merchant Terminal Plinth + Storefront Awning + Boxless Typography
        r_plinth = pedestal_3d(2.50, 0.24, 0.36, GOLD, fill_opacity=0.94, tilt_deg=(12, 0))
        r_term = block_3d(1.75, 1.18, 0.34, C.SURFACE_ELEVATED, accent=GOLD, fill_opacity=0.98, tilt_deg=(12, 0))
        r_screen = Rectangle(width=1.32, height=0.62, fill_color=GOLD, fill_opacity=0.26, stroke_color=GOLD, stroke_width=2.2).match_x(r_term).match_y(r_term)
        r_model = VGroup(VGroup(r_term, r_screen), r_plinth).arrange(DOWN, buff=0.06)
        r_head = ar_title("التاجر", size=SIZE.card_title, color=C.GOLD_LIGHT, max_width=3.6, alignment="CENTER", strict_single_line=True)
        r_body = ar_body_line("بلا مسار تحكيم", size=SIZE.body, color=CREAM, max_width=3.85, alignment="CENTER")
        r_txt = VGroup(r_head, r_body).arrange(DOWN, buff=0.18)

        # CENTER: 3D Broken Escrow Bridge (two fractured 3D piers + bold uncircled Arabic '؟' emblem)
        pier_r = block_3d(1.05, 0.20, 0.26, GOLD, fill_opacity=0.94, tilt_deg=(12, 0))
        pier_l = block_3d(1.05, 0.20, 0.26, SKY, fill_opacity=0.94, tilt_deg=(12, 0))
        gap_q = ar("؟", size=72, color=C.CORAL_TINT, weight="BOLD")
        gap_beacon = gap_q
        bridge_deck = rtl_row(pier_r, gap_beacon, pier_l, buff=0.24)
        rail_r = Line(pier_r.get_right(), pier_r.get_left(), color=GOLD, stroke_width=3.2, stroke_opacity=0.75).next_to(pier_r, UP, buff=0.16)
        rail_l = Line(pier_l.get_left(), pier_l.get_right(), color=SKY, stroke_width=3.2, stroke_opacity=0.75).next_to(pier_l, UP, buff=0.16)
        bridge = VGroup(bridge_deck, rail_r, rail_l)

        # LEFT (Secondary): 3D Buyer Wallet / Tall ~9:19.5 Smartphone Terminal + Boxless Typography
        l_plinth = pedestal_3d(2.50, 0.24, 0.36, SKY, fill_opacity=0.94, tilt_deg=(12, 0))
        l_phone = smartphone_mockup(
            height=1.18,
            accent=SKY,
            status_color=SKY,
            icon_name=None,
            show_bio_header=False,
            show_qr=True,
            show_chip=True,
            show_bars=True,
            bar_values=((0.78, SKY), (0.52, GOLD)),
            show_scan_arc=False,
            show_status_chrome=False,
        )
        l_model = Group(l_phone, l_plinth).arrange(DOWN, buff=0.06)
        l_head = ar_title("المشتري", size=SIZE.card_title, color=C.SKY_TINT, max_width=3.6, alignment="CENTER", strict_single_line=True)
        l_body = ar_body_line("استرجاع غامض", size=SIZE.body, color=CREAM, max_width=3.85, alignment="CENTER")
        l_txt = VGroup(l_head, l_body).arrange(DOWN, buff=0.18)

        # Anchor both terminal models directly to center bridge with exact plinth-bottom alignment and equal horizontal gap
        icon_gap = 0.32
        r_model.next_to(bridge, RIGHT, buff=icon_gap)
        l_model.next_to(bridge, LEFT, buff=icon_gap)
        l_model.match_y(r_model)
        bridge.match_y(r_model)
        models_row = Group(r_model, l_model)

        r_txt.next_to(models_row, DOWN, buff=0.22).match_x(r_model)
        l_txt.next_to(models_row, DOWN, buff=0.22).match_x(l_model).align_to(r_txt, UP)

        merchant = VGroup(r_model, r_txt)
        buyer = Group(l_model, l_txt)
        frame_3d_safe(merchant)
        frame_3d_safe(buyer)

        comp = Group(merchant, bridge, buyer)
        grid.place_in_body(comp, header_mob=hdr, gap=0.46)
        self.divider = bridge
        self.right_icon = r_model
        self.left_icon = l_model

        pkts_r = attach_fg_flow_packets(self, rail_r, color=GOLD, count=2, radius=0.055, speed=0.55)
        pkts_l = attach_fg_flow_packets(self, rail_l, color=SKY, count=2, radius=0.055, speed=0.55)
        attach_fg_pulse(self, gap_q, base_opacity=0.80, amp=0.18, freq=2.4)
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
            title_size=SIZE.main_title,
        )

        # CENTER: 3D Isometric AI Server Rack with Spinning Cooling Fans & Cloud Uplink
        blades = VGroup()
        leds = VGroup()
        from components.tokens import tag_ui_contrast
        for col in (TEAL, SKY, GOLD, VIOLET):
            sl = tag_ui_contrast(
                Rectangle(width=1.78, height=0.26, fill_color=PANEL_ALT, fill_opacity=0.98, stroke_color=col, stroke_width=1.8),
                check_stroke=True,
            )
            led = Circle(arc_center=sl.get_right() + LEFT * 0.14, radius=0.06, color=col, fill_color=col, fill_opacity=1.0, stroke_width=0)
            blades.add(VGroup(sl, led))
            leds.add(led)
        blades.arrange(DOWN, buff=0.14)
        fan1 = _fan_blades(radius=0.32, color=VIOLET)
        fan2 = _fan_blades(radius=0.32, color=SKY)
        fans_row = rtl_row(fan1, fan2, buff=0.24)
        rack_inner = VGroup(blades, fans_row).arrange(DOWN, buff=0.22)
        chassis = block_3d(2.25, 2.75, 0.55, PANEL_BG, fill_opacity=0.96, tilt_deg=(12, -16)).match_x(rack_inner).match_y(rack_inner)
        uplink_arc = Arc(radius=0.55, start_angle=0.2, angle=math.pi - 0.4, color=SKY, stroke_width=2.4).next_to(chassis, UP, buff=0.08)
        rack_unit = VGroup(chassis, rack_inner, uplink_arc)

        # RIGHT & LEFT 4 Grounded Pillars wired directly to the AI Rack
        def _pillar_tag(title: str, q_txt: str, col: str) -> VGroup:
            h = ar_title(title, size=SIZE.card_title, color=col, max_width=3.4, alignment="RIGHT", strict_single_line=True)
            q = ar_body_line(q_txt, size=SIZE.body, weight="NORMAL", color=CREAM, max_width=3.4, alignment="RIGHT", strict_single_line=True)
            return rtl_stack(h, q, buff=0.12, aligned_edge=RIGHT)

        r_top = _pillar_tag("البيانات", "محلية؟", C.TEAL_LIGHT)
        r_bot = _pillar_tag("الكهرباء", "مستمرة؟", C.GOLD_LIGHT)
        right_col = rtl_stack(r_top, r_bot, buff=0.95, aligned_edge=RIGHT)

        l_top = _pillar_tag("السحابة", "مفتوحة؟", C.SKY_TINT)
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
            title_size=SIZE.main_title,
        )

        # CENTER: Open Governance Radar with Rotating Sweep Sector + Bold Uncircled Arabic '؟'
        r_outer = Circle(radius=1.10, color=GOLD, stroke_width=2.4, stroke_opacity=0.65)
        r_mid = Circle(radius=0.72, color=HAIRLINE, stroke_width=1.8, stroke_opacity=0.75)
        sweep = AnnularSector(
            inner_radius=0.62,
            outer_radius=1.08,
            start_angle=math.pi / 4.0,
            angle=math.pi / 3.2,
            fill_color=GOLD,
            fill_opacity=0.28,
            stroke_width=0,
        )
        sweep_arm = Line(
            np.array([0.62 * math.cos(math.pi / 4.0), 0.62 * math.sin(math.pi / 4.0), 0.0]),
            np.array([1.08 * math.cos(math.pi / 4.0), 1.08 * math.sin(math.pi / 4.0), 0.0]),
            color=GOLD,
            stroke_width=2.4,
        )
        q_center = ar("؟", size=56, color=C.GOLD_LIGHT, weight="BOLD").match_x(r_outer).match_y(r_outer)
        radar_sweep_grp = VGroup(sweep, sweep_arm)
        radar = VGroup(r_outer, r_mid, radar_sweep_grp, q_center)

        def _agency_tag(name: str, role: str, col: str) -> VGroup:
            h = ar_title(name, size=SIZE.card_title, color=col, max_width=4.2, alignment="RIGHT", strict_single_line=True)
            s = ar_body_line(role, size=SIZE.body, weight="NORMAL", color=CREAM, max_width=4.2, alignment="RIGHT", strict_single_line=True)
            return rtl_stack(h, s, buff=0.14, aligned_edge=RIGHT)

        a_tr = _agency_tag("الاقتصاد", "التحول الرقمي", C.GOLD_LIGHT)
        a_br = _agency_tag("المركزي", "المدفوعات", C.SKY_TINT)
        right_col = rtl_stack(a_tr, a_br, buff=1.18, aligned_edge=RIGHT)

        a_tl = _agency_tag("الاتصالات", "البنية التحتية", C.TEAL_LIGHT)
        a_bl = _agency_tag("الإعلام", "التنظيم والرقابة", C.CORAL_TINT)
        left_col = rtl_stack(a_tl, a_bl, buff=1.18, aligned_edge=RIGHT)

        layout = rtl_row(right_col, radar, left_col, buff=0.40)
        grid.place_in_body(layout, header_mob=hdr, gap=0.56)

        attach_fg_pulse(self, q_center, base_opacity=0.84, amp=0.14, freq=2.2)

        def go(scene):
            scene.play(
                Rotate(radar_sweep_grp, angle=-2.0 * math.pi, about_point=r_outer.get_center(), run_time=1.85, rate_func=EASE.standard),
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
            fg_motion=[("orbit", radar_sweep_grp, {"rate": 0.45})],
        )


class S86SameSlogan(ShotScene):
    """Large Dual 2:3 Portraits (مصطفى سند & محمد الدراجي) + Live Animated Slogan Audio Waveform."""

    def construct(self):
        p = plate("s86_digital_sovereignty_center.jpg", darken=0.42, tint=0.46)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "السيادة الرقمية… منو يقود؟",
            accent=GOLD,
            title_size=SIZE.main_title,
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
        sanad_label = ar_body_line("النائب مصطفى سند", size=SIZE.body, weight="NORMAL", color=CREAM, max_width=3.4, alignment="CENTER", strict_single_line=True)
        darraji_label = ar_body_line("الوزير محمد الدراجي", size=SIZE.body, weight="NORMAL", color=C.GOLD_LIGHT, max_width=3.4, alignment="CENTER", strict_single_line=True)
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
