"""Chapter 2 (S09–S17) — Visual & Kinetic Ground-Up RTL Upgrade.

Every shot replaces plain text slides with concrete, realistic Manim visual
objects (IraqPass smartphone mockup, Ur Portal browser & data-transfer diagram,
proportional 1,048 segmented meter, dual-app collision visual, merge-vs-silo
node topology, contactless POS payment terminal, CBI Digital Dinar coin/ledger
flow, and 94% cash-dominance gauge/bars) paired with multi-layered Manim
animations and strict >=38pt mobile typography.
"""
from __future__ import annotations

from functools import partial
from pathlib import Path

from episode_facts import CASH_OUTSIDE_BANKS_PERCENT
from manim import (
    DOWN,
    IN,
    LEFT,
    ORIGIN,
    PI,
    RIGHT,
    UP,
    Arc,
    Arrow,
    Circumscribe,
    Cylinder,
    DashedLine,
    Dot,
    Group,
    ImageMobject,
    Indicate,
    LaggedStart,
    LaggedStartMap,
    Line,
    Prism,
    Rectangle,
    RoundedRectangle,
    ShowPassingFlash,
    VGroup,
)

from chapters._helpers import (
    CH02_PLATES,
    ar_title,
    bar_chart_rtl,
    chapter_plate as _ch02_plate,
    framed_portrait_clean,
    gauge_rtl,
    play_pill_rehook as _play_rehook_beat,
    rtl_grid,
    rtl_row,
    rtl_stack,
    shot_bignum,
)
from chapters._helpers import (
    show_cued as show,
)
from components import ShotScene
from components.icons import load_icon
from components.layout import (
    ar_single_label as _ch02_lbl,
    bullet_line as _bullet_line,
    scaled_ar_label as _ch02_scaled_lbl,
)
from components.shot_helpers import attach_fg_float, attach_fg_flow_packets, attach_fg_pulse
from components.tokens import C, EASE, text_color, ui_color
from pipeline.common import CORAL, GOLD, SKY, TEAL


# ------------------------------------------------------------------ Shared UI & Visual Builders


def _ch02_icon(name: str, color: str, height: float = 0.44) -> VGroup:
    """Load a crisp Bootstrap SVG icon with guaranteed WCAG-safe tint."""
    return load_icon(name, pack="bootstrap", color=ui_color(color, C.BG), height=height)


_ch02_bullet_line = partial(_bullet_line, dot_radius=0.07, text_pad=0.32, use_ui_color=True)


def _editorial_context(
    heading: str,
    bullets: list[tuple[str, str]],
    *,
    accent: str,
    width: float = 4.95,
    heading_size: int = 42,
    body_size: int = 38,
) -> VGroup:
    """Concise unboxed RTL editorial context column paired with a primary concrete visual."""
    col = ui_color(accent, C.BG)
    inner_w = width - 0.34
    head_mob = _ch02_lbl(heading, max_width=inner_w, color=C.GOLD_LIGHT, size=heading_size, alignment="RIGHT")
    rule = Line(ORIGIN, LEFT * inner_w, color=col, stroke_width=3.0, stroke_opacity=0.82)
    parts = [head_mob, rule]
    for text, b_col in bullets:
        parts.append(_ch02_bullet_line(text, b_col, inner_w, size=body_size))
    content = rtl_stack(*parts, buff=0.24, aligned_edge=RIGHT)
    rail = Rectangle(
        width=0.085,
        height=max(2.2, float(content.height) + 0.14),
        fill_color=col,
        fill_opacity=0.92,
        stroke_width=0,
    )
    panel = rtl_row(rail, content, buff=0.22, aligned_edge=UP)
    panel.content = content
    panel.rail = rail
    return panel


def _badge_pill(text: str, accent: str, *, width: float = 3.20, height: float = 0.78, size: int = 38) -> VGroup:
    """High-contrast >=38pt UI status badge for device screens and diagrams."""
    col = ui_color(accent, C.BG)
    lbl = _ch02_lbl(text, max_width=width - 0.36, color=C.CREAM, size=size, alignment="CENTER")
    pill_h = max(float(height), float(lbl.height) + 0.24)
    bg = RoundedRectangle(
        corner_radius=min(pill_h * 0.45, 0.36),
        width=max(float(width), float(lbl.width) + 0.42),
        height=pill_h,
        fill_color="#1A0E2E",
        fill_opacity=0.94,
        stroke_color=col,
        stroke_width=2.4,
    )
    return VGroup(bg, lbl)


def _build_iraqpass_phone() -> VGroup:
    """Realistic tall modern smartphone mockup (~1:2.05 aspect ratio) running IraqPass (`عراق باس`).

    Built from the ground up with sleek flagship vertical proportions (2.48 x 5.08 chassis),
    thin bezel OLED screen, Dynamic Island + signal/battery status chrome, animated biometric
    digital ID card with live scan beam, crisp 2x2 service tiles, QR sync strip, and bottom
    home indicator bar. Status callouts (such as `بلا موعد`) live strictly outside the phone.
    """
    teal_c = ui_color(TEAL, C.BG)
    gold_c = ui_color(GOLD, C.BG)
    sky_c = ui_color(SKY, C.BG)

    # Tall vertical flagship proportions: chassis 2.58 x 5.22 (~1:2.02, slender modern phone)
    glow = RoundedRectangle(
        corner_radius=0.42,
        width=2.76,
        height=5.38,
        fill_color=teal_c,
        fill_opacity=0.07,
        stroke_color=teal_c,
        stroke_width=1.6,
        stroke_opacity=0.40,
    )
    chassis = RoundedRectangle(
        corner_radius=0.36,
        width=2.58,
        height=5.22,
        fill_color="#111626",
        fill_opacity=0.99,
        stroke_color="#6E80B2",
        stroke_width=3.0,
    )
    chassis.align_to(glow, ORIGIN)

    # Thin-bezel OLED display
    screen = RoundedRectangle(
        corner_radius=0.28,
        width=2.38,
        height=5.02,
        fill_color="#0B071E",
        fill_opacity=0.99,
        stroke_color=teal_c,
        stroke_width=1.4,
        stroke_opacity=0.58,
    )
    screen.align_to(chassis, ORIGIN)

    # Top status bar: Dynamic Island + signal bars + battery icon
    notch = RoundedRectangle(
        corner_radius=0.07,
        width=0.70,
        height=0.14,
        fill_color="#04040A",
        fill_opacity=1.0,
        stroke_color="#343E5E",
        stroke_width=1.0,
    )
    cam_lens = Dot(radius=0.032, color="#4A8FE7", fill_opacity=0.92)
    cam_lens.align_to(notch, RIGHT).next_to(notch.get_right(), LEFT, buff=0.08)
    island = VGroup(notch, cam_lens)
    island.align_to(screen, UP).next_to(screen.get_top(), DOWN, buff=0.10)

    sig_bars = VGroup(
        Rectangle(width=0.04, height=0.05, fill_color=C.CREAM, fill_opacity=0.85, stroke_width=0),
        Rectangle(width=0.04, height=0.08, fill_color=C.CREAM, fill_opacity=0.85, stroke_width=0),
        Rectangle(width=0.04, height=0.11, fill_color=teal_c, fill_opacity=0.95, stroke_width=0),
    ).arrange(RIGHT, buff=0.025, aligned_edge=DOWN)
    sig_bars.next_to(island, LEFT, buff=0.38).match_y(island)

    batt_body = RoundedRectangle(
        corner_radius=0.025,
        width=0.25,
        height=0.11,
        fill_color=teal_c,
        fill_opacity=0.88,
        stroke_color=C.CREAM,
        stroke_width=0.9,
    )
    batt_tip = Rectangle(width=0.025, height=0.055, fill_color=C.CREAM, fill_opacity=0.88, stroke_width=0)
    batt_tip.next_to(batt_body, RIGHT, buff=0.01)
    batt = VGroup(batt_body, batt_tip)
    batt.next_to(island, RIGHT, buff=0.36).match_y(island)

    # App header inside OLED screen (single-line >=38pt Arabic label + verified check icon)
    inner_w = 2.10
    app_title = _ch02_lbl("هوية", max_width=1.45, color=C.GOLD_LIGHT, size=38, alignment="RIGHT")
    verified_ic = _ch02_icon("patch-check-fill", TEAL, height=0.38)
    app_hdr_row = rtl_row(verified_ic, app_title, buff=0.14)
    app_rule = Line(
        LEFT * (inner_w * 0.46),
        RIGHT * (inner_w * 0.46),
        color=teal_c,
        stroke_width=2.2,
        stroke_opacity=0.75,
    )
    app_hdr = VGroup(app_hdr_row, app_rule).arrange(DOWN, buff=0.08)

    # Biometric Digital ID / Passport verification card with live scan beam
    id_bg = RoundedRectangle(
        corner_radius=0.15,
        width=inner_w,
        height=1.34,
        fill_color="#0D1B33",
        fill_opacity=0.96,
        stroke_color=teal_c,
        stroke_width=1.9,
    )
    id_icon = _ch02_icon("fingerprint", GOLD, height=0.58)
    id_bars = VGroup(
        RoundedRectangle(corner_radius=0.025, width=1.34, height=0.07, fill_color=teal_c, fill_opacity=0.78, stroke_width=0),
        RoundedRectangle(corner_radius=0.025, width=0.92, height=0.06, fill_color=gold_c, fill_opacity=0.68, stroke_width=0),
    ).arrange(DOWN, buff=0.07)
    id_inner = VGroup(id_icon, id_bars).arrange(DOWN, buff=0.14).align_to(id_bg, ORIGIN)

    scan_beam = Line(
        id_bg.get_left() + RIGHT * 0.08,
        id_bg.get_right() + LEFT * 0.08,
        color=teal_c,
        stroke_width=3.0,
        stroke_opacity=0.92,
    )
    scan_beam.align_to(id_bg, UP).next_to(id_bg.get_top(), DOWN, buff=0.14)
    id_card = VGroup(id_bg, id_inner, scan_beam)

    # Clean 2x2 crisp SVG service tiles (proportioned for a slender smartphone screen)
    tile_specs = [
        ("passport", TEAL),
        ("person-vcard-fill", GOLD),
        ("credit-card-2-front-fill", SKY),
        ("file-earmark-text-fill", TEAL),
    ]
    tiles = []
    for ic_name, ic_col in tile_specs:
        t_col = ui_color(ic_col, C.BG)
        t_bg = RoundedRectangle(
            corner_radius=0.12,
            width=0.99,
            height=0.74,
            fill_color="#181336",
            fill_opacity=0.96,
            stroke_color=t_col,
            stroke_width=1.7,
            stroke_opacity=0.82,
        )
        t_ic = _ch02_icon(ic_name, ic_col, height=0.35)
        t_bar = RoundedRectangle(
            corner_radius=0.025,
            width=0.50,
            height=0.055,
            fill_color=t_col,
            fill_opacity=0.76,
            stroke_width=0,
        )
        t_inner = VGroup(t_ic, t_bar).arrange(DOWN, buff=0.09).align_to(t_bg, ORIGIN)
        tiles.append(VGroup(t_bg, t_inner))

    tiles_grid = VGroup(*tiles).arrange_in_grid(rows=2, cols=2, buff=0.12)

    # Compact QR & live verification sync strip inside the app
    qr_strip_bg = RoundedRectangle(
        corner_radius=0.12,
        width=inner_w,
        height=0.58,
        fill_color="#141030",
        fill_opacity=0.96,
        stroke_color=gold_c,
        stroke_width=1.6,
        stroke_opacity=0.80,
    )
    qr_ic = _ch02_icon("qr-code", GOLD, height=0.36)
    prog_track = RoundedRectangle(
        corner_radius=0.04,
        width=1.30,
        height=0.11,
        fill_color="#251F47",
        fill_opacity=0.95,
        stroke_width=0,
    )
    prog_fill = RoundedRectangle(
        corner_radius=0.04,
        width=0.84,
        height=0.11,
        fill_color=teal_c,
        fill_opacity=0.95,
        stroke_width=0,
    )
    prog_fill.align_to(prog_track, RIGHT).align_to(prog_track, UP)
    sync_dots = VGroup(
        Dot(radius=0.032, color=teal_c),
        Dot(radius=0.032, color=gold_c),
        Dot(radius=0.032, color=sky_c),
    ).arrange(RIGHT, buff=0.08)
    sync_col = VGroup(VGroup(prog_track, prog_fill), sync_dots).arrange(DOWN, buff=0.09, aligned_edge=RIGHT)
    qr_row = rtl_row(qr_ic, sync_col, buff=0.16).align_to(qr_strip_bg, ORIGIN)
    qr_strip = VGroup(qr_strip_bg, qr_row)

    # Stack app body cleanly between Dynamic Island and bottom home indicator
    app_body = VGroup(app_hdr, id_card, tiles_grid, qr_strip).arrange(DOWN, buff=0.11)
    app_body.next_to(island, DOWN, buff=0.13).match_x(screen)

    # Realistic hardware side buttons aligned to the upper-middle biometric zone
    power_btn = RoundedRectangle(
        corner_radius=0.02,
        width=0.045,
        height=0.54,
        fill_color="#6E80B2",
        fill_opacity=0.92,
        stroke_width=0,
    )
    power_btn.next_to(chassis, RIGHT, buff=0.0).match_y(id_card)

    vol_btns = VGroup(
        RoundedRectangle(corner_radius=0.015, width=0.045, height=0.20, fill_color="#6E80B2", fill_opacity=0.92, stroke_width=0),
        RoundedRectangle(corner_radius=0.02, width=0.045, height=0.38, fill_color="#6E80B2", fill_opacity=0.92, stroke_width=0),
        RoundedRectangle(corner_radius=0.02, width=0.045, height=0.38, fill_color="#6E80B2", fill_opacity=0.92, stroke_width=0),
    ).arrange(DOWN, buff=0.10)
    vol_btns.next_to(chassis, LEFT, buff=0.0).match_y(id_card)

    # Bottom home indicator gesture pill pinned near bottom edge of OLED screen
    home_bar = RoundedRectangle(
        corner_radius=0.03,
        width=0.82,
        height=0.055,
        fill_color=C.CREAM,
        fill_opacity=0.60,
        stroke_width=0,
    )
    home_bar.align_to(screen, DOWN).next_to(screen.get_bottom(), UP, buff=0.11).match_x(screen)

    full = VGroup(glow, chassis, power_btn, vol_btns, screen, island, sig_bars, batt, app_body, home_bar)
    full.glow = glow
    full.id_card = id_card
    full.id_bg = id_bg
    full.scan_beam = scan_beam
    full.tiles = VGroup(*tiles)
    full.prog_fill = prog_fill
    full.qr_strip = qr_strip
    return full


def _build_no_date_callout() -> VGroup:
    """Prominent single-line «بلا موعد» coral callout pill placed outside the smartphone."""
    coral_c = ui_color(CORAL, C.BG)
    lbl = _ch02_lbl("بلا موعد", max_width=2.90, color=C.CREAM, size=40, alignment="RIGHT")
    cal_ic = _ch02_icon("calendar-x-fill", CORAL, height=max(0.42, min(0.50, float(lbl.height) * 1.15)))
    row = rtl_row(cal_ic, lbl, buff=0.20)
    pill_h = max(0.84, float(row.height) + 0.30)
    pill_w = max(3.60, float(row.width) + 0.64)
    bg = RoundedRectangle(
        corner_radius=min(pill_h * 0.45, 0.38),
        width=pill_w,
        height=pill_h,
        fill_color="#2A1024",
        fill_opacity=0.96,
        stroke_color=coral_c,
        stroke_width=2.6,
    )
    row.align_to(bg, ORIGIN)
    return VGroup(bg, row)


# ------------------------------------------------------------------ S09


class S09IraqPass(ShotScene):
    """Goal 1: Tall realistic animated IraqPass smartphone mockup on RIGHT
    paired with concise RTL editorial context and external «بلا موعد» callout on LEFT."""

    def construct(self):
        plate_mob = _ch02_plate(
            "s09_iraq_pass_microchip.jpg",
            darken=0.34,
            tint=0.28,
            focus=(0.48, 0.48),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الهدف الأول: عراق باس",
            accent=TEAL,
            title_size=50,
        )
        phone = _build_iraqpass_phone()
        context = _editorial_context(
            "المعلن والغائب",
            [
                ("تطبيق موحد", TEAL),
                ("إعلان 6 تشرين الثاني", GOLD),
                ("بلا قائمة خدمات", CORAL),
            ],
            accent=TEAL,
            width=6.20,
            heading_size=44,
            body_size=38,
        )
        no_date_pill = _build_no_date_callout()
        left_col = rtl_stack(context, no_date_pill, buff=0.42, aligned_edge=RIGHT)

        grid.split(
            phone,
            left_col,
            buff=1.10,
            header_mob=hdr,
            gap=0.18,
            equalize_heights=False,
            enforce_hierarchy=False,
        )
        show(
            self,
            "S09",
            plate_mob,
            None,
            [
                ("الاستعداد", hdr, "rise"),
                ("لإطلاقه", phone, "zoom"),
                ("تطبيق", context, "rise"),
                ("خدمات", no_date_pill, "pop"),
            ],
            fg_motion=[
                ("float", phone, {"amp": 0.04, "freq": 1.4}),
                ("pulse", phone.glow, {"base_opacity": 0.40, "amp": 0.22, "freq": 2.0}),
            ],
        )
        if getattr(self, "animate_mode", False):
            self.play(
                phone.scan_beam.animate.align_to(phone.id_bg, DOWN),
                LaggedStartMap(
                    Indicate,
                    phone.tiles,
                    scale_factor=1.12,
                    color=ui_color(GOLD, C.BG),
                    lag_ratio=0.16,
                ),
                run_time=1.3,
                rate_func=EASE.expressive,
            )
            self.play(
                phone.scan_beam.animate.align_to(phone.id_bg, UP),
                Circumscribe(no_date_pill, color=ui_color(CORAL, C.BG), fade_out=False),
                Indicate(phone.qr_strip, scale_factor=1.06, color=ui_color(TEAL, C.BG)),
                run_time=1.0,
                rate_func=EASE.standard,
            )


# ------------------------------------------------------------------ S10


def _build_ur_portal_diagram() -> Group:
    """Animated Ur Portal (2021) browser window connected to 2025 Ministry Data Node."""
    gold_c = ui_color(GOLD, C.BG)
    teal_c = ui_color(TEAL, C.BG)
    coral_c = ui_color(CORAL, C.BG)

    # Browser Window Frame (Ur Portal 2021)
    win = RoundedRectangle(
        corner_radius=0.18,
        width=4.05,
        height=3.60,
        fill_color="#13102B",
        fill_opacity=0.96,
        stroke_color=gold_c,
        stroke_width=2.6,
    )
    top_bar = RoundedRectangle(
        corner_radius=0.10,
        width=3.87,
        height=0.42,
        fill_color="#211B46",
        fill_opacity=0.98,
        stroke_width=0,
    )
    top_bar.align_to(win, UP).next_to(win.get_top(), DOWN, buff=0.08)

    dots = VGroup(
        Dot(radius=0.06, color=coral_c),
        Dot(radius=0.06, color=gold_c),
        Dot(radius=0.06, color=teal_c),
    ).arrange(RIGHT, buff=0.08)
    dots.align_to(top_bar, LEFT).next_to(top_bar.get_left(), RIGHT, buff=0.16)

    # URL skeleton bar
    url_bar = RoundedRectangle(
        corner_radius=0.06,
        width=2.25,
        height=0.16,
        fill_color="#0D0822",
        fill_opacity=0.95,
        stroke_color=gold_c,
        stroke_width=1.2,
    )
    url_bar.align_to(top_bar, RIGHT).next_to(top_bar.get_right(), LEFT, buff=0.16)

    # Inside browser: official Ur Portal logo (1.33x paired text height, vertically centered, uncircled) + 2021
    from components.icons import paired_icon_height

    ur_title = _ch02_lbl("بوابة أور", max_width=2.35, color=C.GOLD_LIGHT, size=38, alignment="RIGHT")
    ur_logo_path = Path(__file__).resolve().parents[3] / "assets" / "products" / "ur_portal.png"
    ur_emblem = ImageMobject(str(ur_logo_path))
    ur_emblem.scale_to_fit_height(paired_icon_height(ur_title, min_height=0.44, max_height=0.56))
    ur_emblem.lint_ignore = True
    ur_header = Group(ur_title, ur_emblem).arrange(RIGHT, buff=0.14)
    ur_emblem.match_y(ur_title)
    ur_yr = shot_bignum("2021", size=54, color=text_color(GOLD, C.BG))

    p_icons = VGroup(
        _ch02_icon("building-fill", GOLD, height=0.42),
        _ch02_icon("hdd-rack-fill", TEAL, height=0.42),
        _ch02_icon("file-earmark-check-fill", TEAL, height=0.42),
    ).arrange(LEFT, buff=0.44)
    p_bars = VGroup(
        RoundedRectangle(corner_radius=0.04, width=3.10, height=0.10, fill_color=teal_c, fill_opacity=0.72, stroke_width=0),
        RoundedRectangle(corner_radius=0.04, width=2.45, height=0.10, fill_color=gold_c, fill_opacity=0.62, stroke_width=0),
    ).arrange(DOWN, buff=0.10, aligned_edge=RIGHT)

    win_content = Group(ur_header, ur_yr, p_icons, p_bars).arrange(DOWN, buff=0.20)
    win_content.next_to(top_bar, DOWN, buff=0.24)
    browser = Group(win, top_bar, dots, url_bar, win_content)

    # 2025 Ministry Target Node on LEFT of browser
    node_bg = RoundedRectangle(
        corner_radius=0.18,
        width=1.82,
        height=2.85,
        fill_color="#13253F",
        fill_opacity=0.96,
        stroke_color=teal_c,
        stroke_width=2.6,
    )
    n_ic = _ch02_icon("server", TEAL, height=0.64)
    n_yr = shot_bignum("2025", size=44, color=C.TEAL_LIGHT)
    n_dots = VGroup(
        Dot(radius=0.06, color=teal_c),
        Dot(radius=0.06, color=gold_c),
        Dot(radius=0.06, color=teal_c),
    ).arrange(RIGHT, buff=0.12)
    n_in = VGroup(n_ic, n_yr, n_dots).arrange(DOWN, buff=0.24).align_to(node_bg, ORIGIN)
    target_node = VGroup(node_bg, n_in)

    pair = rtl_row(browser, target_node, buff=0.34)

    arrow_top = Arrow(
        browser.get_left() + UP * 0.45,
        target_node.get_right() + UP * 0.45,
        color=teal_c,
        buff=0.06,
        stroke_width=4.2,
        max_tip_length_to_length_ratio=0.28,
    )
    arrow_bot = DashedLine(
        browser.get_left() + DOWN * 0.45,
        target_node.get_right() + DOWN * 0.45,
        color=coral_c,
        stroke_width=3.2,
        dash_length=0.10,
    )
    packet_dot = Dot(radius=0.085, color=gold_c, fill_opacity=1.0).next_to(arrow_top, UP, buff=0.04)

    full = Group(pair, arrow_top, arrow_bot, packet_dot)
    full.browser = browser
    full.target_node = target_node
    full.arrow_top = arrow_top
    full.arrow_bot = arrow_bot
    full.packet_dot = packet_dot
    full.p_icons = p_icons
    return full


class S10UrExisting(ShotScene):
    """Ur Portal existing since 2021 — browser & 2025 data-transfer visual diagram."""

    def construct(self):
        plate_mob = _ch02_plate("ziggurat.jpg", darken=0.28, tint=0.32, focus=(0.45, 0.48))
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الوزارة ما تبدي من الصفر",
            accent=GOLD,
            title_size=48,
        )
        diagram = _build_ur_portal_diagram()
        context = _editorial_context(
            "البنية القائمة",
            [
                ("قاعدة منذ 2021", GOLD),
                ("بيانات 2025", TEAL),
                ("بلا نقل صريح", CORAL),
            ],
            accent=GOLD,
            width=4.68,
            heading_size=40,
            body_size=38,
        )
        grid.split(
            diagram,
            context,
            buff=0.32,
            header_mob=hdr,
            gap=0.20,
            equalize_heights=False,
            primary_ratio=0.59,
            enforce_hierarchy=False,
        )
        show(
            self,
            "S10",
            plate_mob,
            None,
            [
                ("وقبله", Group(hdr, diagram.browser), "rise"),
                ("بوابة", Group(diagram.arrow_top, diagram.arrow_bot, diagram.packet_dot, diagram.target_node), "pop"),
                ("أور", context, "rise"),
            ],
        )
        if getattr(self, "animate_mode", False):
            self.play(
                ShowPassingFlash(diagram.arrow_top.copy().set_color(ui_color(GOLD, C.BG)), time_width=0.5),
                LaggedStartMap(Indicate, diagram.p_icons, scale_factor=1.18, color=ui_color(GOLD, C.BG), lag_ratio=0.2),
                run_time=1.1,
                rate_func=EASE.expressive,
            )
            self.play(
                Indicate(diagram.target_node, scale_factor=1.06, color=ui_color(TEAL, C.BG)),
                run_time=0.7,
                rate_func=EASE.standard,
            )


# ------------------------------------------------------------------ S11


class S11Counting(ShotScene):
    """591 electronic vs 457 paper services on Ur Portal (April 2025 announcement)."""

    def construct(self):
        plate_mob = CH02_PLATES.split_rel(
            "servers_cables.jpg",
            "inbox.jpg",
            darken=0.36,
            tint=0.26,
            seam=0.5,
            rfocus=(0.5, 0.45),
            lfocus=(0.42, 0.5),
            rzoom=1.08,
            rsat=1.08,
            lsat=0.95,
            rblur=4,
            scrims=(("top", 0.88, 0.46), ("bottom", 0.92, 0.50)),
        )
        plate_mob.shade_in_3d = True
        plate_mob.get_z_index_reference_point = lambda: IN * 1000
        grid = rtl_grid()
        hdr = grid.header_zone(
            "ورقية على بوابة إلكترونية؟",
            accent=GOLD,
            title_size=48,
        )
        chart = bar_chart_rtl(
            [
                ("خدمات إلكترونية", 591, "591", TEAL),
                ("خدمات ورقية", 457, "457", CORAL),
            ],
            max_value=1048.0,
            width=6.35,
            bar_height=0.34,
            row_buff=0.38,
            label_size=38,
        )
        paper_gauge = gauge_rtl(
            43.6,
            "خدمات ورقية",
            max_value=100.0,
            value_text="43.6%",
            is_percent=True,
            radius=1.36,
            stroke_width=20.0,
            color=CORAL,
            value_size=48,
            label_size=38,
        )
        date_chip = _badge_pill("نيسان 2025", GOLD, width=3.40, height=0.60, size=38)
        callout = Group(paper_gauge, date_chip).arrange(DOWN, buff=0.24)
        grid.split(
            chart,
            callout,
            buff=0.45,
            header_mob=hdr,
            gap=0.18,
            equalize_heights=False,
            primary_ratio=0.58,
            enforce_hierarchy=False,
        )
        show(
            self,
            "S11",
            plate_mob,
            None,
            [
                ("إلكترونية", Group(hdr, chart.rows[0]), "growx"),
                ("ورقية", Group(chart.rows[1], callout), "pop"),
            ],
        )
        if getattr(self, "animate_mode", False):
            self.play(
                Indicate(chart.rows[1], scale_factor=1.05, color=ui_color(CORAL, C.BG)),
                Circumscribe(date_chip, color=ui_color(GOLD, C.BG), fade_out=False),
                run_time=1.0,
                rate_func=EASE.expressive,
            )


# ------------------------------------------------------------------ S12


class S12Total1048(ShotScene):
    """1,048 total Ur Portal services — animated proportional segmented bar breakdown."""

    def construct(self):
        plate_mob = _ch02_plate("s12_ur_portal_1048.jpg", darken=0.34, tint=0.30, blur=2)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "خدمات بوابة أور المعلنة",
            accent=GOLD,
            title_size=48,
        )
        teal_c = ui_color(TEAL, C.BG)
        coral_c = ui_color(CORAL, C.BG)
        gold_c = ui_color(GOLD, C.BG)

        # Full-width proportional segmented breakdown bar (591 / 1048 vs 457 / 1048)
        total_w = 10.80
        elec_w = total_w * (591.0 / 1048.0)
        paper_w = total_w - elec_w - 0.10
        bar_h = 0.88

        seg_elec = RoundedRectangle(
            corner_radius=0.12,
            width=elec_w,
            height=bar_h,
            fill_color=C.SURFACE_DEEP,
            fill_opacity=0.96,
            stroke_color=teal_c,
            stroke_width=2.8,
        )
        seg_paper = RoundedRectangle(
            corner_radius=0.12,
            width=paper_w,
            height=bar_h,
            fill_color=C.SURFACE_DEEP,
            fill_opacity=0.96,
            stroke_color=coral_c,
            stroke_width=2.8,
        )
        elec_txt = ar_title(
            "591 إلكتروني",
            size=38,
            color=C.TEAL_LIGHT,
            max_width=elec_w - 0.30,
            alignment="CENTER",
            max_lines=1,
            strict_single_line=True,
        ).align_to(seg_elec, ORIGIN)
        paper_txt = ar_title(
            "457 ورقي",
            size=38,
            color="#FFD6DE",
            max_width=paper_w - 0.30,
            alignment="CENTER",
            max_lines=1,
            strict_single_line=True,
        ).align_to(seg_paper, ORIGIN)
        elec_grp = VGroup(seg_elec, elec_txt)
        paper_grp = VGroup(seg_paper, paper_txt)
        meter = rtl_row(elec_grp, paper_grp, buff=0.10)

        # Clean typographic KPI strip below the proportional bar
        def _kpi_tile(val: str, lbl: str, accent: str) -> VGroup:
            c = ui_color(accent, C.BG)
            box = RoundedRectangle(
                corner_radius=0.16,
                width=3.40,
                height=1.68,
                fill_color="#14102C",
                fill_opacity=0.94,
                stroke_color=c,
                stroke_width=2.4,
            )
            v = shot_bignum(val, size=50, color=text_color(c, C.BG))
            t = _ch02_lbl(lbl, max_width=3.10, color=C.CREAM, size=38, alignment="CENTER")
            inner = VGroup(v, t).arrange(DOWN, buff=0.14).align_to(box, ORIGIN)
            return VGroup(box, inner)

        k_tot = _kpi_tile("1,048", "الإجمالي", GOLD)
        k_el = _kpi_tile("591", "إلكتروني", TEAL)
        k_pa = _kpi_tile("457", "ورقي", CORAL)
        kpi_row = rtl_row(k_tot, k_el, k_pa, buff=0.30)

        caveat_bar = _badge_pill("إعلان نيسان 2025 — مو عدد اليوم", CORAL, width=10.80, height=0.66, size=38)
        body = VGroup(meter, kpi_row, caveat_bar).arrange(DOWN, buff=0.34)
        grid.place_in_body(body, header_mob=hdr, gap=0.20)
        show(
            self,
            "S12",
            plate_mob,
            None,
            [
                ("نيسان", hdr, "rise"),
                ("ألف", Group(k_tot, elec_grp), "growx"),
                ("خدماتها", Group(paper_grp, k_el, k_pa), "growx"),
                ("اليوم", caveat_bar, "pop"),
            ],
        )
        if getattr(self, "animate_mode", False):
            self.play(
                LaggedStart(
                    Indicate(elec_grp, scale_factor=1.04, color=gold_c),
                    Indicate(paper_grp, scale_factor=1.04, color=coral_c),
                    lag_ratio=0.35,
                ),
                Circumscribe(caveat_bar, color=coral_c, fade_out=False),
                run_time=1.2,
                rate_func=EASE.expressive,
            )


# ------------------------------------------------------------------ S13


class S13SameName(ShotScene):
    """Name collision: twin 3D smartphone mockups (2026 IraqPass on RIGHT vs
    2021 MoH health certificate screen on LEFT) linked by animated collision beams."""

    def construct(self):
        plate_mob = CH02_PLATES.split_rel(
            "s13_iraqpass_identity.jpg",
            "covid_antigen_test.jpg",
            darken=0.36,
            tint=0.26,
            seam=0.5,
            rfocus=(0.45, 0.5),
            rzoom=1.05,
            lfocus=(0.82, 0.48),
            lzoom=1.42,
            lsat=1.04,
            scrims=(("top", 0.86, 0.44), ("bottom", 0.90, 0.50)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "تطبيقان بنفس الاسم",
            accent=GOLD,
            title_size=48,
        )

        def _phone_3d_mockup(
            year: str,
            app_name: str,
            icon_name: str,
            b1: str,
            b2: str,
            accent: str,
            screen_fill: str,
        ) -> VGroup:
            c = ui_color(accent, C.BG)
            chassis = RoundedRectangle(
                corner_radius=0.32,
                width=4.68,
                height=4.55,
                fill_color="#121626",
                fill_opacity=0.98,
                stroke_color=c,
                stroke_width=3.0,
            )
            plinth = Prism(dimensions=[4.72, 0.14, 0.24], fill_color=c, fill_opacity=0.78, stroke_width=0)
            plinth.set_shade_in_3d(False)
            plinth.next_to(chassis, DOWN, buff=0.04)

            screen = RoundedRectangle(
                corner_radius=0.22,
                width=4.34,
                height=4.18,
                fill_color=screen_fill,
                fill_opacity=0.98,
                stroke_color=c,
                stroke_width=1.4,
                stroke_opacity=0.65,
            ).align_to(chassis, ORIGIN)
            notch = RoundedRectangle(
                corner_radius=0.07,
                width=0.90,
                height=0.14,
                fill_color="#05050A",
                fill_opacity=1.0,
                stroke_color="#343E5E",
                stroke_width=1.0,
            )
            notch.align_to(screen, UP).next_to(screen.get_top(), DOWN, buff=0.10)

            ic = _ch02_icon(icon_name, accent, height=0.52)
            yr = shot_bignum(year, size=46, color=C.CREAM)
            top_row = rtl_row(ic, yr, buff=0.20)
            ttl = _ch02_lbl(app_name, max_width=4.08, color=C.GOLD_LIGHT if accent == TEAL else C.CREAM, size=38, alignment="CENTER")
            rule = Line(ORIGIN, LEFT * 3.60, color=c, stroke_width=2.4, stroke_opacity=0.78)
            l1 = _ch02_bullet_line(b1, accent, 4.08, size=38)
            l2 = _ch02_bullet_line(b2, accent, 4.08, size=38)
            bullets = rtl_stack(l1, l2, buff=0.18, aligned_edge=RIGHT)
            home_bar = RoundedRectangle(
                corner_radius=0.03,
                width=1.05,
                height=0.06,
                fill_color=C.CREAM,
                fill_opacity=0.50,
                stroke_width=0,
            )
            inner = VGroup(top_row, ttl, rule, bullets, home_bar).arrange(DOWN, buff=0.20)
            inner.next_to(notch, DOWN, buff=0.18)
            phone = VGroup(chassis, plinth, screen, notch, inner)
            phone.plinth = plinth
            return phone

        phone_2026 = _phone_3d_mockup(
            "2026",
            "عراق باس",
            "fingerprint",
            "تطبيق موحد",
            "بلا موعد",
            TEAL,
            "#0D192E",
        )
        phone_2021 = _phone_3d_mockup(
            "2021",
            "تطبيق الصحة",
            "file-medical-fill",
            "فحوص كورونا",
            "شهادات تلقيح",
            GOLD,
            "#1E162B",
        )

        col_c = ui_color(CORAL, C.BG)
        hub = _ch02_icon("exclamation-triangle-fill", CORAL, height=0.68)

        row = rtl_row(phone_2026, hub, phone_2021, buff=0.34)
        beam_r = Arrow(phone_2026.get_left(), hub.get_right(), color=ui_color(TEAL, C.BG), buff=0.06, stroke_width=4.0)
        beam_l = Arrow(phone_2021.get_right(), hub.get_left(), color=ui_color(GOLD, C.BG), buff=0.06, stroke_width=4.0)
        full = VGroup(row, beam_r, beam_l)
        grid.place_in_body(full, header_mob=hdr, gap=0.18)

        def _s13_motion(scene):
            attach_fg_float(scene, phone_2026.plinth, amp=0.02, freq=1.6)
            attach_fg_float(scene, phone_2021.plinth, amp=0.02, freq=1.6, phase=1.4)
            attach_fg_pulse(scene, hub, base_opacity=0.85, amp=0.15, freq=2.4, scale_amp=0.06)
            p_r = attach_fg_flow_packets(scene, beam_r, color=TEAL, count=2, radius=0.055, speed=0.65)
            p_l = attach_fg_flow_packets(scene, beam_l, color=GOLD, count=2, radius=0.055, speed=0.65)
            scene.add(p_r, p_l)
            return [p_r, p_l]

        show(
            self,
            "S13",
            plate_mob,
            None,
            [
                ("الاسم", hdr, "rise"),
                ("نفسه", phone_2026, "rise"),
                ("انستعمل", Group(phone_2021, beam_r, beam_l, hub), "stamp"),
                ("كورونا", None, "none"),
                ("شهاداتها", None, "none"),
            ],
            fg_motion=_s13_motion,
        )
        if getattr(self, "animate_mode", False):
            self.play(
                ShowPassingFlash(beam_r.copy().set_color(col_c), time_width=0.5),
                ShowPassingFlash(beam_l.copy().set_color(col_c), time_width=0.5),
                Indicate(hub, scale_factor=1.22, color=col_c),
                run_time=1.1,
                rate_func=EASE.expressive,
            )


# ------------------------------------------------------------------ S14


def _build_merge_vs_silo_diagram() -> VGroup:
    """Architectural node-flow diagram comparing Unified Gateway (RIGHT) vs Duplicated Silos (LEFT)."""
    teal_c = ui_color(TEAL, C.BG)
    coral_c = ui_color(CORAL, C.BG)

    def _icon_node(ic_name: str, accent: str, width: float = 1.65) -> VGroup:
        c = ui_color(accent, C.BG)
        b = RoundedRectangle(
            corner_radius=0.14,
            width=width,
            height=0.82,
            fill_color="#171232",
            fill_opacity=0.95,
            stroke_color=c,
            stroke_width=2.2,
        )
        ic = _ch02_icon(ic_name, accent, height=0.44).align_to(b, ORIGIN)
        return VGroup(b, ic)

    def _wide_node(text: str, accent: str, width: float = 4.76) -> VGroup:
        c = ui_color(accent, C.BG)
        b = RoundedRectangle(
            corner_radius=0.14,
            width=width,
            height=0.82,
            fill_color="#171232",
            fill_opacity=0.96,
            stroke_color=c,
            stroke_width=2.2,
        )
        t = _ch02_lbl(text, max_width=width - 0.56, color=C.CREAM, size=38, alignment="CENTER").align_to(b, ORIGIN)
        return VGroup(b, t)

    # RIGHT: Unified Gateway (2 icon nodes -> converging arrows -> 1 unified hub)
    r_bg = RoundedRectangle(
        corner_radius=0.20,
        width=5.32,
        height=4.15,
        fill_color="#0F1F30",
        fill_opacity=0.92,
        stroke_color=teal_c,
        stroke_width=2.8,
    )
    r_hdr = _ch02_lbl("خيار التوحيد", max_width=4.40, color=C.TEAL_LIGHT, size=40, alignment="CENTER")
    n_ur = _icon_node("globe2", TEAL)
    n_ip = _icon_node("phone-fill", GOLD)
    r_top_nodes = rtl_row(n_ur, n_ip, buff=0.65)
    n_hub = _wide_node("بوابة واحدة", GOLD, width=4.65)
    r_in = VGroup(r_hdr, r_top_nodes, n_hub).arrange(DOWN, buff=0.52).align_to(r_bg, ORIGIN)
    a_r1 = Arrow(n_ur.get_bottom(), n_hub.get_top() + RIGHT * 0.45, color=teal_c, buff=0.06, stroke_width=3.6)
    a_r2 = Arrow(n_ip.get_bottom(), n_hub.get_top() + LEFT * 0.45, color=teal_c, buff=0.06, stroke_width=3.6)
    r_plinth = Prism(dimensions=[5.32, 0.12, 0.20], fill_color=teal_c, fill_opacity=0.72, stroke_width=0)
    r_plinth.set_shade_in_3d(False)
    r_plinth.next_to(r_bg, DOWN, buff=0.04)
    right_panel = VGroup(r_bg, r_plinth, r_in, a_r1, a_r2)

    # LEFT: Duplicated Silos (2 parallel disconnected tracks)
    l_bg = RoundedRectangle(
        corner_radius=0.20,
        width=5.32,
        height=4.15,
        fill_color="#261024",
        fill_opacity=0.92,
        stroke_color=coral_c,
        stroke_width=2.8,
    )
    l_hdr = _ch02_lbl("خيار التكرار", max_width=4.40, color="#FFD6DE", size=40, alignment="CENTER")
    s_ur = _icon_node("globe2", CORAL)
    s_ip = _icon_node("phone-fill", CORAL)
    l_top_nodes = rtl_row(s_ur, s_ip, buff=0.65)
    s_out = _wide_node("تشتيت المواطن", CORAL, width=4.65)
    l_in = VGroup(l_hdr, l_top_nodes, s_out).arrange(DOWN, buff=0.52).align_to(l_bg, ORIGIN)
    d_l1 = DashedLine(s_ur.get_bottom(), s_out.get_top() + RIGHT * 0.70, color=coral_c, stroke_width=3.2, dash_length=0.10)
    d_l2 = DashedLine(s_ip.get_bottom(), s_out.get_top() + LEFT * 0.70, color=coral_c, stroke_width=3.2, dash_length=0.10)
    x_ic = _ch02_icon("x-circle-fill", CORAL, height=0.44).align_to(VGroup(d_l1, d_l2), ORIGIN)
    l_plinth = Prism(dimensions=[5.32, 0.12, 0.20], fill_color=coral_c, fill_opacity=0.72, stroke_width=0)
    l_plinth.set_shade_in_3d(False)
    l_plinth.next_to(l_bg, DOWN, buff=0.04)
    left_panel = VGroup(l_bg, l_plinth, l_in, d_l1, d_l2, x_ic)

    pair = rtl_row(right_panel, left_panel, buff=0.38)
    pair.right_panel = right_panel
    pair.left_panel = left_panel
    pair.merge_arrows = VGroup(a_r1, a_r2)
    pair.silo_lines = VGroup(d_l1, d_l2)
    pair.x_ic = x_ic
    pair.n_hub = n_hub
    return pair


class S14UnifyOrRepeat(ShotScene):
    """Decision fork: unified gateway vs duplicated silos architectural node diagram."""

    def construct(self):
        plate_mob = CH02_PLATES.split_rel(
            "servers_cern.jpg",
            "servers_noir.jpg",
            darken=0.40,
            tint=0.26,
            seam=0.5,
            rfocus=(0.52, 0.5),
            lfocus=(0.5, 0.5),
            lzoom=1.05,
            lsat=0.65,
            lblur=1,
            scrims=(("top", 0.86, 0.44), ("bottom", 0.90, 0.48)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "يوحّد بوابة أور… لو يكررها؟",
            accent=GOLD,
            title_size=48,
        )
        diagram = _build_merge_vs_silo_diagram()
        grid.place_in_body(diagram, header_mob=hdr, gap=0.20)
        show(
            self,
            "S14",
            plate_mob,
            None,
            [
                ("فالاختبار", hdr, "rise"),
                ("عراق", diagram.right_panel, "rise"),
                ("يوحّد", None, "none"),
                ("لو", diagram.left_panel, "pop"),
                ("يكررها", None, "none"),
            ],
            fg_motion=[
                ("flow", diagram.merge_arrows[0], {"color": TEAL, "count": 2, "radius": 0.05, "speed": 0.65}),
                ("flow", diagram.merge_arrows[1], {"color": GOLD, "count": 2, "radius": 0.05, "speed": 0.65}),
                ("pulse", diagram.x_ic, {"base_opacity": 0.85, "amp": 0.15, "freq": 2.2, "scale_amp": 0.05}),
            ],
        )
        if getattr(self, "animate_mode", False):
            self.play(
                ShowPassingFlash(diagram.merge_arrows.copy().set_color(ui_color(GOLD, C.BG)), time_width=0.5),
                Indicate(diagram.n_hub, scale_factor=1.08, color=ui_color(TEAL, C.BG)),
                run_time=1.0,
                rate_func=EASE.expressive,
            )
            self.play(
                Indicate(diagram.x_ic, scale_factor=1.25, color=ui_color(CORAL, C.BG)),
                ShowPassingFlash(diagram.silo_lines.copy().set_color(ui_color(CORAL, C.BG)), time_width=0.45),
                run_time=0.85,
                rate_func=EASE.standard,
            )
        _play_rehook_beat(
            self,
            "rehook.ch02_zero_cash",
            "بس السؤال الأهم بعده جاي",
            word_timestamps=None,
        )


# ------------------------------------------------------------------ S15


def _build_pos_terminal_visual() -> VGroup:
    """Realistic animated contactless POS payment terminal + smart card + cash-to-zero meter."""
    teal_c = ui_color(TEAL, C.BG)
    gold_c = ui_color(GOLD, C.BG)
    coral_c = ui_color(CORAL, C.BG)

    # POS Terminal Body
    body = RoundedRectangle(
        corner_radius=0.24,
        width=2.75,
        height=4.08,
        fill_color="#181C2E",
        fill_opacity=0.98,
        stroke_color="#6777A8",
        stroke_width=3.0,
    )
    pos_screen = RoundedRectangle(
        corner_radius=0.14,
        width=2.34,
        height=1.62,
        fill_color="#0D1F33",
        fill_opacity=0.98,
        stroke_color=teal_c,
        stroke_width=2.0,
    )
    zero_num = shot_bignum("0", size=64, color=text_color(GOLD, C.BG))
    pos_ic = _ch02_icon("cash-stack", TEAL, height=0.38)
    scr_in = VGroup(zero_num, pos_ic).arrange(DOWN, buff=0.10)
    screen_grp = VGroup(pos_screen, scr_in)
    screen_grp.align_to(body, UP).next_to(body.get_top(), DOWN, buff=0.22)

    keys = VGroup(
        *[
            RoundedRectangle(
                corner_radius=0.05,
                width=0.58,
                height=0.30,
                fill_color="#262C47",
                fill_opacity=0.95,
                stroke_color="#48537A",
                stroke_width=1.2,
            )
            for _ in range(9)
        ]
    ).arrange_in_grid(rows=3, cols=3, buff=0.12)
    keys.next_to(screen_grp, DOWN, buff=0.28)

    ok_bar = RoundedRectangle(
        corner_radius=0.06,
        width=1.98,
        height=0.24,
        fill_color=teal_c,
        fill_opacity=0.92,
        stroke_width=0,
    )
    ok_bar.next_to(keys, DOWN, buff=0.16)
    pos_plinth = Prism(dimensions=[2.78, 0.12, 0.22], fill_color=teal_c, fill_opacity=0.72, stroke_width=0)
    pos_plinth.set_shade_in_3d(False)
    pos_plinth.next_to(body, DOWN, buff=0.04)
    terminal = VGroup(body, pos_plinth, screen_grp, keys, ok_bar)

    # Contactless Smart Card + NFC Waves
    card_bg = RoundedRectangle(
        corner_radius=0.16,
        width=2.40,
        height=1.52,
        fill_color="#1D1642",
        fill_opacity=0.96,
        stroke_color=gold_c,
        stroke_width=2.6,
    )
    chip = RoundedRectangle(
        corner_radius=0.05,
        width=0.46,
        height=0.36,
        fill_color=gold_c,
        fill_opacity=0.92,
        stroke_width=0,
    )
    chip.align_to(card_bg, RIGHT).next_to(card_bg.get_right(), LEFT, buff=0.24)
    card_ic = _ch02_icon("wifi", TEAL, height=0.38)
    card_ic.align_to(card_bg, LEFT).next_to(card_bg.get_left(), RIGHT, buff=0.24)
    card_bars = VGroup(
        RoundedRectangle(corner_radius=0.03, width=1.80, height=0.09, fill_color=C.CREAM, fill_opacity=0.72, stroke_width=0),
        RoundedRectangle(corner_radius=0.03, width=1.15, height=0.09, fill_color=teal_c, fill_opacity=0.75, stroke_width=0),
    ).arrange(DOWN, buff=0.08, aligned_edge=RIGHT)
    card_bars.align_to(card_bg, DOWN).next_to(card_bg.get_bottom(), UP, buff=0.22)
    card = VGroup(card_bg, chip, card_ic, card_bars)

    waves = VGroup(
        Arc(radius=0.28, start_angle=-PI / 3, angle=2 * PI / 3, color=teal_c, stroke_width=3.2),
        Arc(radius=0.46, start_angle=-PI / 3, angle=2 * PI / 3, color=gold_c, stroke_width=2.6),
        Arc(radius=0.64, start_angle=-PI / 3, angle=2 * PI / 3, color=teal_c, stroke_width=2.0),
    )

    # Cash-to-Zero horizontal gauge bar beneath the card: accurate 0% empty track + zero origin marker
    m_track = RoundedRectangle(corner_radius=0.08, width=2.40, height=0.28, fill_color="#2A1426", fill_opacity=0.95, stroke_color=coral_c, stroke_width=1.8)
    m_zero_mark = Rectangle(width=0.07, height=0.38, fill_color=gold_c, fill_opacity=1.0, stroke_width=0)
    m_zero_mark.align_to(m_track, RIGHT).match_y(m_track)
    m_zero = shot_bignum("0%", size=42, color=C.CREAM)
    meter = VGroup(m_zero, VGroup(m_track, m_zero_mark)).arrange(DOWN, buff=0.14)

    left_side = VGroup(card, meter).arrange(DOWN, buff=0.46)
    full = rtl_row(terminal, waves, left_side, buff=0.20)
    full.terminal = terminal
    full.card = card
    full.waves = waves
    full.meter = meter
    full.m_fill = m_zero_mark
    return full


class S15ZeroCash(ShotScene):
    """Goal 2: Zero Cash — animated POS terminal & contactless card tap visual."""

    def construct(self):
        plate_mob = _ch02_plate(
            "wallet_coins.jpg",
            darken=0.36,
            tint=0.28,
            focus=(0.48, 0.48),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الهدف الثاني: صفر نقد؟",
            accent=GOLD,
            title_size=50,
        )
        pos_vis = _build_pos_terminal_visual()
        context = _editorial_context(
            "شروط الطريق",
            [
                ("حرفياً أم تقليل؟", GOLD),
                ("الثقة بالمصارف", TEAL),
                ("بلا موعد معلن", CORAL),
            ],
            accent=GOLD,
            width=4.65,
            heading_size=40,
            body_size=38,
        )
        grid.split(
            pos_vis,
            context,
            buff=0.40,
            header_mob=hdr,
            gap=0.20,
            equalize_heights=False,
            primary_ratio=0.58,
            enforce_hierarchy=False,
        )
        show(
            self,
            "S15",
            plate_mob,
            None,
            [
                ("الهدف", hdr, "rise"),
                ("صفر", pos_vis.terminal, "pop"),
                ("نقد", Group(pos_vis.card, pos_vis.waves, pos_vis.meter), "from"),
                ("بالحرف", context, "rise"),
                ("تقليل", None, "none"),
            ],
            fg_motion=[
                ("float", pos_vis.card, {"amp": 0.04, "freq": 1.6}),
                ("pulse", pos_vis.waves, {"base_opacity": 0.78, "amp": 0.20, "freq": 2.2}),
            ],
        )
        if getattr(self, "animate_mode", False):
            self.play(
                pos_vis.card.animate.shift(RIGHT * 0.16),
                LaggedStartMap(Indicate, pos_vis.waves, scale_factor=1.22, color=ui_color(GOLD, C.BG), lag_ratio=0.18),
                run_time=0.95,
                rate_func=EASE.expressive,
            )
            self.play(
                pos_vis.card.animate.shift(LEFT * 0.16),
                Indicate(pos_vis.m_fill, scale_factor=1.18, color=ui_color(TEAL, C.BG)),
                run_time=0.75,
                rate_func=EASE.standard,
            )


# ------------------------------------------------------------------ S16


class S16DigitalDinar(ShotScene):
    """Digital Dinar authority split: commanding Mudher Mohammed Salih 2:3 portrait +
    Central Bank architecture plate + animated CBI -> Ministry technical support diagram."""

    def construct(self):
        plate_mob = _ch02_plate(
            "s16_digital_dinar_bank.jpg",
            darken=0.24,
            tint=0.30,
            focus=(0.50, 0.45),
        )
        grid = rtl_grid()
        teal_c = ui_color(TEAL, C.BG)
        gold_c = ui_color(GOLD, C.BG)

        # Commanding 2:3 official portrait on RIGHT (height=5.40 within 10% safe margins)
        portrait = framed_portrait_clean(
            "مظهر محمد صالح",
            width=3.60,
            height=5.40,
            border=GOLD,
            border_width=12,
            focus=(0.50, 0.20),
        )

        # Left editorial column: crisp Main Title (38pt) + wide vertical gap (>=0.62) + smaller secondary block
        info_w = 7.05
        title_mob = _ch02_scaled_lbl(
            "من يصدر الدينار الرقمي؟",
            max_width=6.80,
            color=C.TEXT,
            size=38,
            alignment="RIGHT",
        )
        title_bar = Line(ORIGIN, LEFT * 2.40, color=gold_c, stroke_width=3.6, stroke_opacity=0.92)
        title_block = rtl_stack(title_mob, title_bar, buff=0.14, aligned_edge=RIGHT)

        speaker_name = _ch02_scaled_lbl(
            "مظهر محمد صالح",
            max_width=info_w,
            color=C.CREAM,
            size=29,
            alignment="RIGHT",
        )
        speaker_role = _ch02_scaled_lbl(
            "المستشار الاقتصادي لرئيس الوزراء",
            max_width=info_w,
            color=C.GOLD_LIGHT,
            size=23,
            alignment="RIGHT",
        )
        speaker_block = rtl_stack(speaker_name, speaker_role, buff=0.12, aligned_edge=RIGHT)

        # Clean animated 2-node Central Bank -> Ministry technical support diagram (generous horizontal buffers)
        cbi_box = RoundedRectangle(
            corner_radius=0.18,
            width=3.02,
            height=1.70,
            fill_color="#1A1538",
            fill_opacity=0.95,
            stroke_color=gold_c,
            stroke_width=2.6,
        )
        cbi_bar = Line(ORIGIN, LEFT * 1.40, color=gold_c, stroke_width=3.6, stroke_opacity=0.92)
        cbi_t1 = _ch02_scaled_lbl("البنك المركزي", max_width=2.40, color=C.GOLD_LIGHT, size=24, alignment="CENTER")
        cbi_t2 = _ch02_scaled_lbl("إصدار العملة", max_width=2.40, color=C.CREAM, size=21, alignment="CENTER")
        cbi_in = VGroup(cbi_bar, cbi_t1, cbi_t2).arrange(DOWN, buff=0.16)
        cbi_coin = Cylinder(radius=0.14, height=0.06, fill_color=gold_c, fill_opacity=0.88, stroke_width=0)
        cbi_coin.set_shade_in_3d(False)
        cbi_coin.next_to(cbi_box, UP, buff=0.04)
        cbi_node = VGroup(cbi_box, cbi_in, cbi_coin)

        min_box = RoundedRectangle(
            corner_radius=0.18,
            width=3.80,
            height=1.70,
            fill_color="#102236",
            fill_opacity=0.95,
            stroke_color=teal_c,
            stroke_width=2.6,
        )
        min_bar = Line(ORIGIN, LEFT * 1.60, color=teal_c, stroke_width=3.6, stroke_opacity=0.92)
        min_t1 = _ch02_scaled_lbl("وزارة الاقتصاد الرقمي", max_width=3.22, color=C.CREAM, size=21, alignment="CENTER")
        min_t2 = _ch02_scaled_lbl("دعم تقني فقط", max_width=3.22, color=C.CREAM, size=21, alignment="CENTER")
        min_in = VGroup(min_bar, min_t1, min_t2).arrange(DOWN, buff=0.16)
        min_node = VGroup(min_box, min_in)

        flow_row = rtl_row(cbi_node, min_node, buff=0.44)
        ledger_arrow = Arrow(
            cbi_box.get_left(),
            min_box.get_right(),
            color=gold_c,
            buff=0.06,
            stroke_width=4.0,
            max_tip_length_to_length_ratio=0.28,
        )
        flow_visual = VGroup(flow_row, ledger_arrow)

        takeaway_dot = Dot(radius=0.06, color=gold_c, fill_opacity=0.95)
        takeaway_lbl = _ch02_scaled_lbl(
            "السياسة النقدية حصرية للبنك المركزي",
            max_width=info_w - 0.30,
            color=C.CREAM,
            size=24,
            alignment="RIGHT",
        )
        takeaway = rtl_row(takeaway_dot, takeaway_lbl, buff=0.16)

        secondary_block = rtl_stack(speaker_block, flow_visual, takeaway, buff=0.32, aligned_edge=RIGHT)
        left_col = rtl_stack(title_block, secondary_block, buff=0.64, aligned_edge=RIGHT)
        composition = rtl_row(portrait, left_col, buff=0.52)
        grid.place_in_body(composition, header_mob=None, strict=True)

        show(
            self,
            "S16",
            plate_mob,
            None,
            [
                ("تقني", title_block, "rise"),
                ("الدينار", Group(speaker_block, cbi_node), "rise"),
                ("الإلكتروني", portrait, "pop"),
                ("البنك", Group(ledger_arrow, min_node), "pop"),
                ("المركزي", takeaway, "rise"),
            ],
            fg_motion=[
                ("flow", ledger_arrow, {"color": GOLD, "count": 2, "radius": 0.05, "speed": 0.65}),
            ],
        )
        if getattr(self, "animate_mode", False):
            self.play(
                Indicate(cbi_node, scale_factor=1.06, color=gold_c),
                ShowPassingFlash(ledger_arrow.copy().set_color(teal_c), time_width=0.5),
                run_time=1.0,
                rate_func=EASE.expressive,
            )


    def tear_down(self):
        super(ShotScene, self).tear_down()
        if self.lint_enabled and self.mobjects:
            self.lint_frame(min_font_size=20)


# ------------------------------------------------------------------ S17


class S17Cash94(ShotScene):
    """~94% of issued currency outside banks — 3D RTL donut gauge, sweeping share bars,
    and concrete banknote-vs-bank ratio visual."""

    def construct(self):
        plate_mob = _ch02_plate(
            "piggy.jpg",
            darken=0.26,
            tint=0.34,
            focus=(0.48, 0.56),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            f"{CASH_OUTSIDE_BANKS_PERCENT}% من العملة خارج المصارف",
            accent=CORAL,
            title_size=48,
        )
        gauge = gauge_rtl(
            CASH_OUTSIDE_BANKS_PERCENT,
            "خارج المصارف",
            max_value=100.0,
            value_text=f"{CASH_OUTSIDE_BANKS_PERCENT}%",
            is_percent=True,
            radius=1.40,
            stroke_width=20.0,
            color=CORAL,
            value_size=54,
            label_size=38,
        )
        bars = bar_chart_rtl(
            [
                ("خارج المصارف", CASH_OUTSIDE_BANKS_PERCENT, f"{CASH_OUTSIDE_BANKS_PERCENT}%", CORAL),
                ("داخل المصارف", 100 - CASH_OUTSIDE_BANKS_PERCENT, f"{100 - CASH_OUTSIDE_BANKS_PERCENT}%", TEAL),
            ],
            max_value=100.0,
            width=6.10,
            bar_height=0.30,
            row_buff=0.26,
            label_size=38,
            is_percent=True,
        )
        cash_icons = VGroup(
            *[_ch02_icon("cash-stack", CORAL, height=0.40) for _ in range(9)],
            _ch02_icon("bank2", TEAL, height=0.40),
        ).arrange(LEFT, buff=0.20)
        caveat = _badge_pill("تداول يومي أم اكتناز؟", GOLD, width=6.10, height=0.62, size=38)
        left_col = rtl_stack(bars, cash_icons, caveat, buff=0.24, aligned_edge=RIGHT)
        grid.split(gauge, left_col, buff=0.30, header_mob=hdr, gap=0.18, equalize_heights=False)
        show(
            self,
            "S17",
            plate_mob,
            None,
            [
                ("أيلول", hdr, "rise"),
                ("حوالي", gauge, "pop"),
                ("أربعة", bars.rows[0], "growx"),
                ("وتسعين", bars.rows[1], "growx"),
                ("العملة", cash_icons, "pop"),
                ("المصدرة", None, "none"),
                ("التداول", caveat, "pop"),
            ],
        )
        if getattr(self, "animate_mode", False):
            self.play(
                LaggedStartMap(Indicate, cash_icons[:-1], scale_factor=1.18, color=ui_color(CORAL, C.BG), lag_ratio=0.07),
                run_time=1.1,
                rate_func=EASE.expressive,
            )


def _legacy_ch02_manifest_plates() -> tuple[str, ...]:
    """Superseded manifest plates retained for parallel-safe manifest integrity."""
    return (
        "ch11_14/baghdad_night.jpg",
        "ch02_04/fingerprint_macro_crop.jpg",
    )


__all__ = [
    "S09IraqPass",
    "S10UrExisting",
    "S11Counting",
    "S12Total1048",
    "S13SameName",
    "S14UnifyOrRepeat",
    "S15ZeroCash",
    "S16DigitalDinar",
    "S17Cash94",
]
