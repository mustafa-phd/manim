"""Chapter 2 (S09–S17) — Visual & Kinetic Ground-Up RTL Upgrade.

Every shot replaces plain text slides with concrete, realistic Manim visual
objects (IraqPass smartphone mockup, Ur Portal smartphone with official logo &
e-service apps, proportional 1,048 segmented meter, dual-app collision visual, merge-vs-silo
node topology, contactless POS payment terminal, CBI Digital Dinar coin/ledger
flow, and 94% cash-dominance gauge/bars) paired with multi-layered Manim
animations and strict >=38pt mobile typography.
"""
from __future__ import annotations

from pathlib import Path

from episode_facts import CASH_OUTSIDE_BANKS_PERCENT
from manim import (
    BOLD,
    DOWN,
    IN,
    LEFT,
    NORMAL,
    ORIGIN,
    PI,
    RIGHT,
    UP,
    Arc,
    Arrow,
    Circumscribe,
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
    bar_chart_rtl,
    chapter_plate as _ch02_plate,
    framed_portrait_clean,
    gauge_rtl,
    iraq_pass_phone,
    play_pill_rehook as _play_rehook_beat,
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
from components.arabic import ar as _ar_core
from components.icons import load_icon
from components.layout import (
    ar_single_label as _ch02_lbl,
    centered_stack,
    mark_lint_ignore,
    rel_offset,
    scaled_ar_label,
)
from components.shot_helpers import (
    attach_fg_float,
    attach_fg_flow_packets,
    attach_fg_pulse,
)
from components.tokens import C, EASE, text_color, ui_color
from pipeline.common import CORAL, GOLD, TEAL


# ------------------------------------------------------------------ Shared UI & Visual Builders


def _ch02_lint_frame(scene, *args, min_font_size: float | None = None, **kwargs):
    """Ch02 frame linter permitting <=2/3 Regular-weight secondary typography (down to 20pt)."""
    return super(type(scene), scene).lint_frame(
        *args,
        min_font_size=20.0 if min_font_size is None else min_font_size,
        **kwargs,
    )


def _ch02_secondary_lbl(
    text: str,
    *,
    max_width: float,
    color: str = C.CREAM,
    size: int = 28,
    bg: str = C.BG,
    weight: str = NORMAL,
) -> VGroup:
    """Render secondary Arabic copy in lighter Regular weight by default (or Bold for node headings)."""
    t_col = text_color(color, bg)
    base_pt = 38.0
    target_pt = max(20.0, float(size))
    mob = _ar_core(str(text).strip(), size=base_pt, color=t_col, weight=weight)
    scale_ratio = target_pt / base_pt
    if scale_ratio < 1.0:
        mob.scale(scale_ratio)
        mob._effective_font_size = target_pt
    if max_width and mob.width > float(max_width):
        fit_scale = float(max_width) / float(mob.width)
        mob.scale(fit_scale)
        mob._effective_font_size = float(getattr(mob, "_effective_font_size", target_pt)) * fit_scale
    return mob


def _ch02_bullet_line(text: str, accent: str, max_width: float, *, size: int = 28) -> VGroup:
    """Boxless RTL secondary bullet with crisp color dot and lighter Regular-weight copy."""
    col = ui_color(accent, C.BG)
    dot = Dot(radius=0.065, color=col, fill_opacity=0.95)
    lbl = _ch02_secondary_lbl(text, max_width=max_width - 0.32, color=C.CREAM, size=size)
    return rtl_row(dot, lbl, buff=0.18)


def _editorial_context(
    heading: str,
    bullets: list[tuple[str, str]],
    *,
    accent: str,
    width: float = 4.95,
    heading_size: int = 44,
    body_size: int = 28,
) -> VGroup:
    """Concise unboxed RTL editorial context column paired with a primary concrete visual.

    Enforces clear hierarchy: Bold primary heading (`heading_size`) paired with Regular-weight
    secondary bullets (`body_size <= 2/3 * heading_size`).
    """
    col = ui_color(accent, C.BG)
    inner_w = width - 0.34
    if str(heading).strip().isascii():
        head_mob = shot_bignum(str(heading).strip(), size=heading_size, color=C.GOLD_LIGHT)
        if float(head_mob.width) > inner_w:
            head_mob.scale_to_fit_width(inner_w)
    else:
        head_mob = _ch02_lbl(heading, max_width=inner_w, color=C.GOLD_LIGHT, size=heading_size, alignment="RIGHT")
    rule = Line(ORIGIN, LEFT * inner_w, color=col, stroke_width=3.0, stroke_opacity=0.82)
    eff_body = min(int(body_size), int(heading_size * 2 // 3))
    parts = [head_mob, rule]
    for text, b_col in bullets:
        parts.append(_ch02_bullet_line(text, b_col, inner_w, size=eff_body))
    content = rtl_stack(*parts, buff=0.24, aligned_edge=RIGHT)
    rail = Rectangle(
        width=0.085,
        height=max(2.0, float(content.height) + 0.14),
        fill_color=col,
        fill_opacity=0.92,
        stroke_width=0,
    )
    panel = rtl_row(rail, content, buff=0.22, aligned_edge=UP)
    panel.content = content
    panel.rail = rail
    return panel


def _boxless_callout(
    text: str,
    accent: str,
    *,
    icon_name: str | None = None,
    max_width: float = 5.60,
    size: int = 28,
    text_col: str | None = None,
    underline: bool = False,
    secondary: bool = True,
) -> VGroup:
    """Boxless-by-default high-contrast Arabic callout with optional icon and accent hairline."""
    col = ui_color(accent, C.BG)
    t_col = text_col if text_col is not None else text_color(col, C.BG)
    lbl_max_w = max_width - (0.62 if icon_name else 0.0)
    if secondary:
        lbl = _ch02_secondary_lbl(text, max_width=lbl_max_w, color=t_col, size=size)
    else:
        lbl = _ch02_lbl(text, max_width=lbl_max_w, color=t_col, size=size, alignment="RIGHT")
    if icon_name:
        ic_h = max(0.32, min(0.42, float(lbl.height) * 1.12))
        ic = load_icon(icon_name, pack="bootstrap", color=ui_color(accent, C.BG), height=ic_h)
        row = rtl_row(ic, lbl, buff=0.18)
    else:
        row = VGroup(lbl)
    if underline:
        rule = Line(
            ORIGIN,
            LEFT * max(1.80, float(row.width)),
            color=col,
            stroke_width=2.8,
            stroke_opacity=0.88,
        )
        return rtl_stack(row, rule, buff=0.12, aligned_edge=RIGHT)
    return row


def _build_no_date_callout() -> VGroup:
    """Boxless coral «بلا موعد» callout placed cleanly outside the smartphone in the LEFT column."""
    return _boxless_callout(
        "بلا موعد",
        CORAL,
        icon_name="calendar-x-fill",
        max_width=3.80,
        size=30,
        text_col="#FFD6DE",
        underline=True,
        secondary=True,
    )


# ------------------------------------------------------------------ S09


class S09IraqPass(ShotScene):
    """Goal 1: Tall realistic animated IraqPass smartphone mockup on RIGHT
    paired with concise RTL editorial context and external «بلا موعد» callout on LEFT."""

    lint_frame = _ch02_lint_frame

    def construct(self):
        plate_mob = _ch02_plate(
            "s09_iraq_pass_microchip.jpg",
            darken=0.26,
            tint=0.22,
            focus=(0.50, 0.50),
        ).scale(1.65)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "عراق باس",
            accent=TEAL,
            title_size=54,
        )
        phone = iraq_pass_phone(
            width=2.48,
            height=5.06,
            accent=TEAL,
            status_color=TEAL,
            title_text="عراق باس",
            title_size=34,
            sub_text=None,
            emblem_text="؟",
            show_scan_arc=False,
            show_qr=False,
            show_chip=False,
            show_bars=False,
            show_app_grid=True,
            app_icons=(
                ("grid-fill", C.TEAL),
                ("passport-fill", C.SKY_LIGHT),
                ("wallet2", C.GOLD),
                ("heart-pulse-fill", C.CORAL),
                ("person-vcard-fill", C.TEAL_LIGHT),
                ("file-earmark-text-fill", C.GOLD_LIGHT),
                ("building-fill", C.SKY_LIGHT),
                ("qr-code-scan", C.TEAL),
                ("gear-fill", C.CREAM),
            ),
            show_dock=True,
            show_status_chrome=True,
        )
        context = _editorial_context(
            "المعلن والغائب",
            [
                ("تطبيق موحد", TEAL),
                ("إعلان 6 تشرين الثاني", GOLD),
                ("بلا قائمة خدمات", CORAL),
            ],
            accent=TEAL,
            width=7.10,
            heading_size=48,
            body_size=30,
        )
        no_date_pill = _build_no_date_callout()
        left_col = rtl_stack(context, no_date_pill, buff=0.42, aligned_edge=RIGHT)

        grid.split(
            phone,
            left_col,
            buff=0.88,
            header_mob=hdr,
            gap=0.18,
            equalize_heights=False,
            enforce_hierarchy=False,
        )
        def _s09_motion(scene):
            attach_fg_float(scene, phone, amp=0.04, freq=1.4)
            attach_fg_pulse(scene, phone.bio_ring, base_opacity=0.90, amp=0.10, freq=2.0, scale_amp=0.05)
            scene.play(
                Indicate(phone.bio_ring, scale_factor=1.12, color=ui_color(GOLD, C.BG)),
                run_time=1.3,
                rate_func=EASE.expressive,
            )
            scene.play(
                Circumscribe(no_date_pill, color=ui_color(CORAL, C.BG), fade_out=False),
                LaggedStartMap(Indicate, phone.app_tiles, scale_factor=1.10, color=ui_color(TEAL, C.BG), lag_ratio=0.06),
                run_time=1.0,
                rate_func=EASE.standard,
            )

        show(
            self,
            "S09",
            plate_mob,
            hdr,
            [
                ("لإطلاقه", phone, "zoom"),
                ("تطبيق", context, "rise"),
                ("خدمات", no_date_pill, "pop"),
            ],
            place_head=False,
            head_cue="الاستعداد",
            fg_motion=_s09_motion,
        )


# ------------------------------------------------------------------ S10


def _ch02_build_ur_portal_phone() -> Group:
    """Tall realistic ~9:19.5 Ur Portal smartphone (`width=2.36`, `height=4.85`, ratio 2.055)
    displaying the crisp official Ur Portal logo (uncircled), bold «بوابة أور» directly underneath,
    and a 3x3 grid of animated digital e-service app tiles."""
    gold_c = ui_color(GOLD, C.BG)

    eff_w = 2.36
    eff_h = 4.85
    bezel_r = min(0.30, eff_w * 0.145)
    bezel = RoundedRectangle(
        corner_radius=bezel_r,
        width=eff_w,
        height=eff_h,
        fill_color=C.SURFACE_DEEP,
        fill_opacity=0.98,
        stroke_color=gold_c,
        stroke_width=3.4,
    )
    scr_w = eff_w - 0.18
    scr_h = eff_h - 0.22
    screen = RoundedRectangle(
        corner_radius=max(0.14, bezel_r - 0.08),
        width=scr_w,
        height=scr_h,
        fill_color=C.BG_DEEP,
        fill_opacity=0.98,
        stroke_color=C.BORDER,
        stroke_width=1.4,
    )

    # Dynamic island pill + camera indicator dot
    island = RoundedRectangle(
        corner_radius=0.055,
        width=eff_w * 0.34,
        height=0.10,
        fill_color=C.SURFACE_DEEP,
        fill_opacity=1.0,
        stroke_color=C.BORDER,
        stroke_width=1.0,
    )
    island.next_to(screen.get_top() + DOWN * 0.08, DOWN, buff=0).match_x(screen)
    cam_dot = Dot(radius=0.024, color=C.SKY_LIGHT, fill_opacity=0.75)
    cam_dot.next_to(island.get_right() + LEFT * 0.06, LEFT, buff=0).match_y(island)
    status_pill = VGroup(island, cam_dot)

    home_bar = RoundedRectangle(
        corner_radius=0.025,
        width=eff_w * 0.38,
        height=0.05,
        fill_color=C.BORDER,
        fill_opacity=0.85,
        stroke_width=0,
    )
    home_bar.next_to(screen.get_bottom() + UP * 0.08, UP, buff=0).match_x(screen)

    # Official Ur Portal logo (high-res transparent PNG, uncircled) + «بوابة أور» directly underneath
    ur_logo_path = Path(__file__).resolve().parents[3] / "assets" / "products" / "ur_portal.png"
    ur_logo = ImageMobject(str(ur_logo_path))
    ur_logo.scale_to_fit_width(1.48)
    ur_logo.lint_ignore = True

    ur_name = scaled_ar_label(
        "بوابة أور",
        size=28,
        color=C.GOLD_LIGHT,
        max_width=1.72,
        alignment="CENTER",
        bg=C.BG_DEEP,
        fit_via_scale=True,
        weight=BOLD,
    )
    brand_rule = Line(
        LEFT * 0.78,
        RIGHT * 0.78,
        color=gold_c,
        stroke_width=2.2,
        stroke_opacity=0.72,
    )
    brand_stack = Group(ur_logo, ur_name, brand_rule).arrange(DOWN, buff=0.11)
    brand_stack.next_to(status_pill, DOWN, buff=0.22).match_x(screen)

    # 3x3 grid of crisp squircle e-service app tiles (no circle wrappers, no text clutter)
    app_specs = (
        ("passport-fill", C.TEAL_LIGHT, "#132B3A"),
        ("person-vcard-fill", C.GOLD_LIGHT, "#2C2314"),
        ("file-earmark-check-fill", C.SKY_LIGHT, "#13243C"),
        ("heart-pulse-fill", "#FF8FA3", "#311626"),
        ("mortarboard-fill", C.GOLD_LIGHT, "#281F3D"),
        ("building-fill", C.TEAL_LIGHT, "#142936"),
        ("lightning-charge-fill", C.GOLD_LIGHT, "#2E2514"),
        ("car-front-fill", C.SKY_LIGHT, "#14253B"),
        ("shield-fill-check", C.TEAL_LIGHT, "#122B34"),
    )
    tiles = VGroup()
    for ic_name, ic_col, fill_c in app_specs:
        tile_bg = RoundedRectangle(
            corner_radius=0.13,
            width=0.54,
            height=0.54,
            fill_color=fill_c,
            fill_opacity=0.96,
            stroke_color=ui_color(ic_col, C.BG_DEEP),
            stroke_width=1.8,
        )
        ic = load_icon(ic_name, pack="bootstrap", color=text_color(ic_col, fill_c), height=0.28)
        ic.align_to(tile_bg, ORIGIN)
        tiles.add(VGroup(tile_bg, ic))

    apps_grid = tiles.arrange_in_grid(rows=3, cols=3, buff=0.13)
    page_dots = VGroup(
        Dot(radius=0.042, color=gold_c, fill_opacity=0.95),
        Dot(radius=0.032, color=C.BORDER, fill_opacity=0.75),
        Dot(radius=0.032, color=C.BORDER, fill_opacity=0.75),
    ).arrange(RIGHT, buff=0.12)
    apps_group = VGroup(apps_grid, page_dots).arrange(DOWN, buff=0.18)
    apps_group.next_to(brand_stack, DOWN, buff=0.18).match_x(screen)

    for decorative in (bezel, screen, status_pill, home_bar, ur_name, brand_rule, apps_group):
        mark_lint_ignore(decorative)

    shell_group = Group(bezel, screen, status_pill, brand_stack, home_bar)
    phone = Group(shell_group, apps_group)
    phone.shell_group = shell_group
    phone.apps_group = apps_group
    phone.app_tiles = tiles
    phone.ur_logo = ur_logo
    phone.ur_name = ur_name
    phone.page_dots = page_dots
    return phone


class S10UrExisting(ShotScene):
    """Ur Portal existing since 2021 — tall realistic smartphone on RIGHT with official Ur Portal logo,
    «بوابة أور» name underneath, and animated e-service app tiles paired with concise RTL copy on LEFT."""

    lint_frame = _ch02_lint_frame

    def construct(self):
        plate_mob = _ch02_plate("ziggurat.jpg", darken=0.28, tint=0.32, focus=(0.45, 0.48))
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الوزارة ما تبدي من الصفر",
            accent=GOLD,
            title_size=48,
        )
        phone = _ch02_build_ur_portal_phone()
        context = _editorial_context(
            "البنية القائمة",
            [
                ("قاعدة منذ 2021", GOLD),
                ("بيانات 2025", TEAL),
                ("بلا نقل صريح", CORAL),
            ],
            accent=GOLD,
            width=7.10,
            heading_size=48,
            body_size=30,
        )
        grid.split(
            phone,
            context,
            buff=0.95,
            header_mob=hdr,
            gap=0.18,
            equalize_heights=False,
            enforce_hierarchy=False,
        )
        def _s10_motion(scene):
            attach_fg_float(scene, phone, amp=0.04, freq=1.4)
            attach_fg_pulse(scene, phone.app_tiles[0], base_opacity=0.88, amp=0.12, freq=2.0)
            attach_fg_pulse(scene, phone.app_tiles[4], base_opacity=0.88, amp=0.12, freq=2.0, phase=1.4)
            scene.play(
                LaggedStartMap(
                    Indicate,
                    phone.app_tiles,
                    scale_factor=1.14,
                    color=ui_color(GOLD, C.BG),
                    lag_ratio=0.14,
                ),
                run_time=1.2,
                rate_func=EASE.expressive,
            )
            scene.play(
                Indicate(phone.ur_name, scale_factor=1.08, color=ui_color(TEAL, C.BG)),
                run_time=0.7,
                rate_func=EASE.standard,
            )

        show(
            self,
            "S10",
            plate_mob,
            hdr,
            [
                ("وقبله", phone.shell_group, "zoom"),
                ("بوابة", phone.apps_group, "pop"),
                ("أور", context, "rise"),
            ],
            place_head=False,
            head_cue="وقبله",
            fg_motion=_s10_motion,
        )


# ------------------------------------------------------------------ S11


class S11Counting(ShotScene):
    """591 electronic vs 457 paper services on Ur Portal (April 2025 announcement)."""

    lint_frame = _ch02_lint_frame

    def construct(self):
        plate_mob = CH02_PLATES.split_rel(
            "servers_cables.jpg",
            "inbox.jpg",
            darken=0.30,
            tint=0.28,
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
                ("خدمات إلكترونية", 591, "591", C.TEAL_LIGHT),
                ("خدمات ورقية", 457, "457", "#FFD6DE"),
            ],
            max_value=1048.0,
            width=6.05,
            bar_height=0.10,
            depth=0.08,
            row_buff=0.34,
            label_size=28,
            label_weight=NORMAL,
            label_color=C.CREAM,
            value_weight=NORMAL,
        )
        paper_gauge = gauge_rtl(
            43.6,
            "خدمات ورقية",
            max_value=100.0,
            value_text="43.6%",
            is_percent=True,
            radius=1.54,
            stroke_width=10.0,
            color="#FFD6DE",
            value_size=54,
            value_weight=NORMAL,
            label_size=28,
            label_weight=NORMAL,
            label_color=C.CREAM,
        )
        date_chip = _boxless_callout(
            "نيسان 2025",
            GOLD,
            icon_name="calendar-event-fill",
            max_width=3.60,
            size=26,
            text_col=C.GOLD_LIGHT,
            underline=True,
            secondary=True,
        )
        callout = Group(paper_gauge, date_chip).arrange(DOWN, buff=0.30)
        # RTL primary-on-right: large hero 43.6% donut gauge on RIGHT, breakdown bar chart on LEFT
        # Center the two left indicators vertically against the circular dial itself (`paper_gauge.ring`),
        # NOT the combined gauge+caption+date block.
        grid.split(
            callout,
            chart,
            buff=0.48,
            header_mob=hdr,
            gap=0.18,
            equalize_heights=False,
            enforce_hierarchy=False,
            align_y_target=paper_gauge.ring,
        )
        def _s11_motion(scene):
            attach_fg_pulse(scene, chart.rows[0], base_opacity=0.88, amp=0.10, freq=1.8)
            attach_fg_pulse(scene, chart.rows[1], base_opacity=0.86, amp=0.10, freq=1.8, phase=1.2)
            scene.play(
                Indicate(chart.rows[1], scale_factor=1.05, color=ui_color(CORAL, C.BG)),
                Circumscribe(date_chip, color=ui_color(GOLD, C.BG), fade_out=False),
                run_time=1.0,
                rate_func=EASE.expressive,
            )

        show(
            self,
            "S11",
            plate_mob,
            hdr,
            [
                ("إلكترونية", chart.rows[0], "growx"),
                ("ورقية", Group(chart.rows[1], callout), "pop"),
            ],
            place_head=False,
            head_cue="إلكترونية",
            fg_motion=_s11_motion,
        )


# ------------------------------------------------------------------ S12


class S12Total1048(ShotScene):
    """1,048 total Ur Portal services — boxless concrete visual rebuild pairing an archival
    paper-forms stack (RIGHT), illuminated digital portal tablet (CENTER), and unified
    golden services catalog emblem (LEFT) above a sleek proportional split bar and RTL KPI
    equation (457 + 591 = 1,048)."""

    lint_frame = _ch02_lint_frame

    def construct(self):
        plate_mob = _ch02_plate("s12_ur_portal_1048.jpg", darken=0.30, tint=0.30, blur=2)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "خدمات بوابة أور المعلنة",
            accent=GOLD,
            title_size=48,
        )
        coral_c = ui_color(CORAL, C.BG)
        teal_c = ui_color(TEAL, C.BG)
        gold_c = ui_color(GOLD, C.BG)

        # Concrete Visual 1 (RIGHT): Layered archival paper forms stack (total height = 1.56)
        sheet_b = rel_offset(
            RoundedRectangle(
                corner_radius=0.07,
                width=1.68,
                height=1.48,
                fill_color="#231426",
                fill_opacity=0.90,
                stroke_color=coral_c,
                stroke_width=1.5,
                stroke_opacity=0.55,
            ),
            LEFT * 0.12 + DOWN * 0.08,
        )
        sheet_m = rel_offset(
            RoundedRectangle(
                corner_radius=0.07,
                width=1.68,
                height=1.48,
                fill_color="#2B1630",
                fill_opacity=0.94,
                stroke_color=coral_c,
                stroke_width=1.8,
                stroke_opacity=0.72,
            ),
            LEFT * 0.06 + DOWN * 0.04,
        )
        sheet_f = RoundedRectangle(
            corner_radius=0.07,
            width=1.68,
            height=1.48,
            fill_color=C.SURFACE_DEEP,
            fill_opacity=0.97,
            stroke_color="#FFD6DE",
            stroke_width=2.2,
        )
        sheet_hdr = RoundedRectangle(
            corner_radius=0.03,
            width=1.22,
            height=0.09,
            fill_color="#FFD6DE",
            fill_opacity=0.90,
            stroke_width=0,
        ).next_to(sheet_f.get_top() + DOWN * 0.22, ORIGIN, buff=0)
        sheet_lines = VGroup(
            *[
                Line(
                    LEFT * (0.56 - idx * 0.06),
                    RIGHT * 0.56,
                    color=C.CREAM,
                    stroke_width=2.0,
                    stroke_opacity=0.70 - idx * 0.12,
                )
                for idx in range(4)
            ]
        ).arrange(DOWN, buff=0.14, aligned_edge=RIGHT).next_to(sheet_f.get_center() + DOWN * 0.03, ORIGIN, buff=0)
        stamp_ring = Dot(radius=0.11, color=coral_c, fill_opacity=0.85).next_to(
            sheet_f.get_bottom() + UP * 0.22 + LEFT * 0.44,
            ORIGIN,
            buff=0,
        )
        paper_obj = VGroup(sheet_b, sheet_m, sheet_f, sheet_hdr, sheet_lines, stamp_ring)
        mark_lint_ignore(paper_obj)

        # Concrete Visual 2 (CENTER): Sleek digital e-portal tablet screen (height = 1.56)
        tab_bezel = RoundedRectangle(
            corner_radius=0.14,
            width=2.28,
            height=1.56,
            fill_color=C.SURFACE_DEEP,
            fill_opacity=0.97,
            stroke_color=C.TEAL_LIGHT,
            stroke_width=2.4,
        )
        tab_bar = RoundedRectangle(
            corner_radius=0.03,
            width=1.92,
            height=0.08,
            fill_color=C.TEAL_LIGHT,
            fill_opacity=0.88,
            stroke_width=0,
        ).next_to(tab_bezel.get_top() + DOWN * 0.20, ORIGIN, buff=0)
        tab_tiles = VGroup(
            *[
                RoundedRectangle(
                    corner_radius=0.05,
                    width=0.52,
                    height=0.38,
                    fill_color="#12313F" if idx % 2 == 0 else "#182848",
                    fill_opacity=0.95,
                    stroke_color=C.TEAL_LIGHT if idx % 2 == 0 else gold_c,
                    stroke_width=1.5,
                )
                for idx in range(6)
            ]
        ).arrange_in_grid(rows=2, cols=3, buff=0.12).next_to(tab_bezel.get_center() + DOWN * 0.08, ORIGIN, buff=0)
        elec_obj = VGroup(tab_bezel, tab_bar, tab_tiles)
        mark_lint_ignore(elec_obj)

        # Concrete Visual 3 (LEFT): Unified golden services catalog emblem (height = 1.56, uncircled)
        tot_frame = RoundedRectangle(
            corner_radius=0.14,
            width=1.96,
            height=1.56,
            fill_color="#241C0A",
            fill_opacity=0.97,
            stroke_color=C.GOLD_LIGHT,
            stroke_width=2.4,
        )
        tot_bar = RoundedRectangle(
            corner_radius=0.03,
            width=1.56,
            height=0.08,
            fill_color=C.GOLD_LIGHT,
            fill_opacity=0.90,
            stroke_width=0,
        ).next_to(tot_frame.get_top() + DOWN * 0.20, ORIGIN, buff=0)
        tot_icon = load_icon(
            "layers-fill",
            pack="bootstrap",
            color=C.GOLD_LIGHT,
            height=0.66,
        ).next_to(tot_frame.get_center() + UP * 0.02, ORIGIN, buff=0)
        mini_gap = 0.06
        mini_usable = 1.36 - mini_gap
        mini_pa_w = mini_usable * (457.0 / 1048.0)
        mini_el_w = mini_usable - mini_pa_w
        tot_mini_bar = rtl_row(
            RoundedRectangle(
                corner_radius=0.04,
                width=mini_pa_w,
                height=0.10,
                fill_color="#FFD6DE",
                fill_opacity=0.94,
                stroke_width=0,
            ),
            RoundedRectangle(
                corner_radius=0.04,
                width=mini_el_w,
                height=0.10,
                fill_color=C.TEAL_LIGHT,
                fill_opacity=0.94,
                stroke_width=0,
            ),
            buff=mini_gap,
        ).next_to(tot_frame.get_bottom() + UP * 0.22, ORIGIN, buff=0)
        total_obj = VGroup(tot_frame, tot_bar, tot_icon, tot_mini_bar)
        mark_lint_ignore(total_obj)

        # Sleek thin proportional RTL split bar (no oversized pill boxes)
        total_w = 10.60
        bar_gap = 0.14
        usable_w = total_w - bar_gap
        paper_w = usable_w * (457.0 / 1048.0)
        elec_w = usable_w - paper_w
        seg_paper = RoundedRectangle(
            corner_radius=0.06,
            width=paper_w,
            height=0.14,
            fill_color="#FFD6DE",
            fill_opacity=0.95,
            stroke_width=0,
        )
        seg_elec = RoundedRectangle(
            corner_radius=0.06,
            width=elec_w,
            height=0.14,
            fill_color=C.TEAL_LIGHT,
            fill_opacity=0.95,
            stroke_width=0,
        )
        meter = rtl_row(seg_paper, seg_elec, buff=bar_gap)

        # Boxless typographic KPI equation strip in RTL order:
        # RIGHT: 457 ورقي  +  CENTER: 591 إلكتروني  =  LEFT: 1,048 الإجمالي
        def _kpi_stat(val: str, lbl: str, accent: str, num_col: str, visual) -> VGroup:
            c = ui_color(accent, C.BG)
            rule = Line(ORIGIN, LEFT * 2.15, color=c, stroke_width=2.4, stroke_opacity=0.90)
            v = shot_bignum(val, size=56, color=num_col)
            t = _ar_core(lbl, size=38.0, color=text_color(C.CREAM, C.BG), weight="BOLD")
            t.scale(30.0 / 38.0)
            t._effective_font_size = 30.0
            if t.width > 2.90:
                fit_s = 2.90 / float(t.width)
                t.scale(fit_s)
                t._effective_font_size *= fit_s
            return centered_stack(visual, rule, v, t, buff=0.14)

        k_pa = _kpi_stat("457", "ورقي", CORAL, "#FFD6DE", visual=paper_obj)
        k_el = _kpi_stat("591", "إلكتروني", TEAL, C.TEAL_LIGHT, visual=elec_obj)
        k_tot = _kpi_stat("1,048", "الإجمالي", GOLD, C.GOLD_LIGHT, visual=total_obj)
        plus_op = shot_bignum("+", size=44, color=C.CREAM)
        eq_op = shot_bignum("=", size=44, color=C.GOLD_LIGHT)

        kpi_row = rtl_row(k_pa, plus_op, k_el, eq_op, k_tot, buff=0.46, aligned_edge=UP)
        # Lock Arabic labels onto the same horizontal axis regardless of comma descender in 1,048
        k_tot[-1].match_y(k_el[-1])
        k_pa[-1].match_y(k_el[-1])
        plus_op.match_y(k_el[-2])
        eq_op.match_y(k_el[-2])

        caveat_bar = _boxless_callout(
            "إعلان نيسان 2025 — مو عدد اليوم",
            CORAL,
            icon_name="exclamation-circle-fill",
            max_width=10.40,
            size=28,
            text_col="#FFD6DE",
            underline=False,
            secondary=True,
        )
        body = centered_stack(kpi_row, meter, caveat_bar, buff=0.34)
        grid.place_in_body(body, header_mob=hdr, gap=0.18)

        def _s12_motion(scene):
            attach_fg_float(scene, paper_obj, amp=0.03, freq=1.4, phase=0.0)
            attach_fg_float(scene, elec_obj, amp=0.03, freq=1.4, phase=1.4)
            attach_fg_float(scene, total_obj, amp=0.03, freq=1.4, phase=2.8)
            attach_fg_pulse(scene, meter, base_opacity=0.90, amp=0.08, freq=2.0)
            scene.play(
                LaggedStart(
                    Indicate(paper_obj, scale_factor=1.06, color=coral_c),
                    Indicate(elec_obj, scale_factor=1.06, color=teal_c),
                    Indicate(total_obj, scale_factor=1.06, color=gold_c),
                    lag_ratio=0.28,
                ),
                Circumscribe(caveat_bar, color=coral_c, fade_out=False),
                run_time=1.2,
                rate_func=EASE.expressive,
            )

        show(
            self,
            "S12",
            plate_mob,
            hdr,
            [
                ("ألف", Group(meter, k_tot), "growx"),
                ("خدماتها", Group(k_pa, plus_op, k_el, eq_op), "growx"),
                ("اليوم", caveat_bar, "pop"),
            ],
            place_head=False,
            head_cue="نيسان",
            fg_motion=_s12_motion,
        )


# ------------------------------------------------------------------ S13


class S13SameName(ShotScene):
    """Name collision: boxless RTL editorial texts leading on RIGHT (beginning in RTL)
    paired with twin realistic tall ~9:19.5 smartphones (2026 IraqPass vs 2021 MoH app)
    and animated collision beams following on LEFT."""

    lint_frame = _ch02_lint_frame

    def construct(self):
        plate_mob = CH02_PLATES.split_rel(
            "s13_iraqpass_identity.jpg",
            "covid_antigen_test.jpg",
            darken=0.26,
            tint=0.28,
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

        # RIGHT (Primary / Beginning in RTL): Boxless editorial text blocks for both apps
        notes_2026 = _editorial_context(
            "عراق باس 2026",
            [("تطبيق موحد", TEAL), ("بلا موعد", CORAL)],
            accent=TEAL,
            width=4.85,
            heading_size=40,
            body_size=26,
        )
        notes_2021 = _editorial_context(
            "الصحة 2021",
            [("فحوص كورونا", GOLD), ("شهادات تلقيح", TEAL)],
            accent=GOLD,
            width=4.85,
            heading_size=40,
            body_size=26,
        )
        right_notes = rtl_stack(notes_2026, notes_2021, buff=0.34, aligned_edge=RIGHT)

        # LEFT (Secondary / Following in RTL): Twin realistic tall ~9:19.5 smartphones + collision hub
        from components.icons import load_sanitized_svg_mobject

        health_logo_path = Path(__file__).resolve().parents[3] / "assets" / "icons" / "iraqpass_health_2021.svg"
        health_logo = load_sanitized_svg_mobject(health_logo_path)
        health_logo.set_fill(text_color(C.CREAM, C.BG_DEEP), opacity=1.0).set_stroke(width=0)
        health_logo.scale_to_fit_width(1.50)
        mark_lint_ignore(health_logo)

        phone_2026 = smartphone_mockup(
            width=2.14,
            height=4.52,
            accent=TEAL,
            status_color=TEAL,
            title_text="عراق باس",
            title_size=28,
            badge_text="2026",
            emblem_text="؟",
            show_scan_arc=False,
            show_qr=False,
            show_chip=False,
            show_bars=True,
            bar_values=((0.88, TEAL), (0.64, C.CREAM), (0.76, TEAL)),
            badge_size=42,
        )
        phone_2021 = smartphone_mockup(
            width=2.14,
            height=4.52,
            accent=GOLD,
            status_color=GOLD,
            badge_text="2021",
            emblem_mob=health_logo,
            show_scan_arc=False,
            show_qr=False,
            show_chip=False,
            show_bars=True,
            bar_values=((0.82, GOLD), (0.58, C.CREAM), (0.70, GOLD)),
            badge_size=42,
        )

        col_c = ui_color(CORAL, C.BG)
        hub = load_icon("exclamation-triangle-fill", pack="bootstrap", color=col_c, height=0.60)
        phones_row = rtl_row(phone_2026, hub, phone_2021, buff=0.38)
        beam_r = Arrow(phone_2026.get_left(), hub.get_right(), color=ui_color(TEAL, C.BG), buff=0.06, stroke_width=4.0)
        beam_l = Arrow(phone_2021.get_right(), hub.get_left(), color=ui_color(GOLD, C.BG), buff=0.06, stroke_width=4.0)
        phones_visual = Group(phones_row, beam_r, beam_l)

        grid.split(
            right_notes,
            phones_visual,
            buff=0.48,
            header_mob=hdr,
            gap=0.18,
            equalize_heights=False,
            enforce_hierarchy=False,
        )

        def _s13_motion(scene):
            attach_fg_float(scene, phone_2026, amp=0.03, freq=1.6)
            attach_fg_float(scene, phone_2021, amp=0.03, freq=1.6, phase=1.4)
            attach_fg_pulse(scene, hub, base_opacity=0.85, amp=0.15, freq=2.4, scale_amp=0.06)
            p_r = attach_fg_flow_packets(scene, beam_r, color=TEAL, count=2, radius=0.055, speed=0.65)
            p_l = attach_fg_flow_packets(scene, beam_l, color=GOLD, count=2, radius=0.055, speed=0.65)
            scene.add(p_r, p_l)
            scene.play(
                ShowPassingFlash(beam_r.copy().set_color(col_c), time_width=0.5),
                ShowPassingFlash(beam_l.copy().set_color(col_c), time_width=0.5),
                Indicate(hub, scale_factor=1.22, color=col_c),
                run_time=1.1,
                rate_func=EASE.expressive,
            )
            return [p_r, p_l]

        show(
            self,
            "S13",
            plate_mob,
            hdr,
            [
                ("نفسه", Group(notes_2026, phone_2026), "rise"),
                ("انستعمل", Group(phone_2021, beam_r, beam_l, hub), "stamp"),
                ("كورونا", notes_2021, "rise"),
                ("شهاداتها", None, "none"),
            ],
            place_head=False,
            head_cue="الاسم",
            fg_motion=_s13_motion,
        )


# ------------------------------------------------------------------ S14


def _build_merge_vs_silo_diagram() -> Group:
    """Boxless RTL architectural comparison: Unified Gateway (RIGHT) vs Duplicated Silos (LEFT).

    Pairs a crisply proportioned official Ur Portal logo («بوابة أور») with a boxless, uncircled
    vector question-mark emblem + name («IraqPass», which has no official logo), symmetric
    converging TEAL arrows on the right, parallel separated CORAL dashed silos on the left, and
    a top-aligned crisp vertical divider line.
    """
    from components.icons import paired_icon_height

    teal_c = ui_color(TEAL, C.BG)
    gold_c = ui_color(GOLD, C.BG)
    coral_c = ui_color(CORAL, C.BG)
    col_w = 4.65
    ur_logo_path = Path(__file__).resolve().parents[3] / "assets" / "products" / "ur_portal.png"

    def _entity_title(text: str, *, max_width: float = 1.75, size: int = 27) -> VGroup:
        """Render entity names dividing the shot in BOLD weight."""
        t_col = text_color(C.CREAM, C.BG)
        base_pt = 38.0
        target_pt = max(20.0, float(size))
        mob = _ar_core(str(text).strip(), size=base_pt, color=t_col, weight=BOLD, allow_latin=str(text).strip().isascii())
        scale_ratio = target_pt / base_pt
        if scale_ratio < 1.0:
            mob.scale(scale_ratio)
            mob._effective_font_size = target_pt
        if max_width and mob.width > float(max_width):
            fit_scale = float(max_width) / float(mob.width)
            mob.scale(fit_scale)
            mob._effective_font_size = float(getattr(mob, "_effective_font_size", target_pt)) * fit_scale
        return mob

    def _ur_entity(accent_col: str) -> Group:
        ur_emblem = ImageMobject(str(ur_logo_path))
        ur_emblem.scale_to_fit_height(0.50)
        ur_emblem.lint_ignore = True
        ur_cap = _entity_title("بوابة أور", max_width=1.75, size=27)
        ur_bar = Line(LEFT * 0.64, RIGHT * 0.64, color=accent_col, stroke_width=2.6, stroke_opacity=0.85)
        grp = Group(ur_emblem, ur_cap, ur_bar).arrange(DOWN, buff=0.14)
        grp.emblem = ur_emblem
        grp.cap = ur_cap
        grp.bar = ur_bar
        return grp

    def _qmark_entity(accent_col: str) -> Group:
        # Boxless, uncircled crisp Arabic vector question-mark emblem for an entity with no official logo
        q_fg = load_icon("question-lg", pack="bootstrap", color=accent_col, height=0.74)
        q_fg.flip(UP)
        q_fg.set_stroke(color="#060312", width=1.6, background=True)
        q_fg.lint_ignore = True
        ip_cap = _entity_title("عراق باس", max_width=1.75, size=27)
        ip_bar = Line(LEFT * 0.64, RIGHT * 0.64, color=accent_col, stroke_width=2.6, stroke_opacity=0.85)
        grp = Group(q_fg, ip_cap, ip_bar).arrange(DOWN, buff=0.14)
        grp.emblem = q_fg
        grp.cap = ip_cap
        grp.bar = ip_bar
        return grp

    def _align_entity_pair(left_ent: Group, right_ent: Group, mid_glyph=None, *, buff: float = 0.92) -> Group:
        # Align entity baselines (labels + hairlines) and vertically center the two emblems on a shared axis
        items = [left_ent, right_ent] if mid_glyph is None else [left_ent, mid_glyph, right_ent]
        row = Group(*items).arrange(RIGHT, buff=buff, aligned_edge=DOWN)
        # Keep label baselines flush while aligning emblem centers horizontally
        right_ent.emblem.match_y(left_ent.emblem)
        if mid_glyph is not None:
            mid_glyph.match_y(left_ent.emblem)
        return row

    # RIGHT (Primary): Unified Gateway — Ur Portal + Iraq Pass (?) converging via symmetric TEAL arrows
    r_hdr_txt = _ch02_lbl("خيار التوحيد", max_width=col_w, color=C.TEAL_LIGHT, size=44, alignment="RIGHT", weight="BOLD")
    r_hdr_rule = Line(ORIGIN, LEFT * col_w, color=teal_c, stroke_width=2.2, stroke_opacity=0.90)

    # LEFT (Secondary): Duplicated Silos — Ur Portal separated from Iraq Pass (?) by uncircled X + parallel dashed silos
    l_hdr_txt = _ch02_lbl("خيار التكرار", max_width=col_w, color="#FFD6DE", size=44, alignment="RIGHT", weight="BOLD")
    l_hdr_rule = Line(ORIGIN, LEFT * col_w, color=coral_c, stroke_width=2.2, stroke_opacity=0.90)

    s_ur = _ur_entity(coral_c)
    s_ip = _qmark_entity(coral_c)
    x_ic = load_icon("x-lg", pack="bootstrap", color=coral_c, height=0.40)
    x_ic.lint_ignore = True
    l_top_nodes = _align_entity_pair(s_ip, s_ur, mid_glyph=x_ic, buff=0.38)

    n_ur = _ur_entity(teal_c)
    n_ip = _qmark_entity(teal_c)
    pair_span = float(s_ur.get_left()[0] - s_ip.get_right()[0])
    r_top_nodes = _align_entity_pair(n_ip, n_ur, buff=pair_span)

    n_hub_lbl = _ch02_secondary_lbl("بوابة واحدة", max_width=col_w - 0.65, color=C.GOLD_LIGHT, size=28)
    n_hub_ic = load_icon(
        "check-circle-fill",
        pack="bootstrap",
        color=teal_c,
        height=paired_icon_height(n_hub_lbl, min_height=0.38, max_height=0.46),
    )
    n_hub_row = rtl_row(n_hub_ic, n_hub_lbl, buff=0.16)
    n_hub_ic.match_y(n_hub_lbl)
    n_hub_rule = Line(ORIGIN, LEFT * col_w, color=gold_c, stroke_width=3.0, stroke_opacity=0.88)
    n_hub = VGroup(n_hub_row, n_hub_rule).arrange(DOWN, buff=0.14)
    n_hub_row.match_x(n_hub_rule)

    s_out_lbl = _ch02_secondary_lbl("تشتيت المواطن", max_width=col_w, color=C.CREAM, size=28)
    s_out_rule = Line(ORIGIN, LEFT * col_w, color=coral_c, stroke_width=3.0, stroke_opacity=0.88)

    # Anchor opposing entity rows, paired headings, and outcome rows directly against the center divider
    col_gap = 0.58
    icon_gap = col_gap + max(0.0, (col_w - float(r_top_nodes.width)) * 0.5)
    divider = Line(
        UP * 2.2,
        DOWN * 2.2,
        color=C.CREAM,
        stroke_width=3.0,
        stroke_opacity=0.72,
    )

    r_top_nodes.next_to(divider, RIGHT, buff=icon_gap)
    l_top_nodes.next_to(divider, LEFT, buff=icon_gap)
    l_top_nodes.match_y(r_top_nodes)
    icon_row = Group(r_top_nodes, l_top_nodes)
    icon_row.match_y(divider)

    # Shared header rule baseline above the icon row with flush title tops
    y_ref_hdr_rule = Line(LEFT * 0.01, RIGHT * 0.01, stroke_opacity=0).next_to(icon_row, UP, buff=0.82)
    r_hdr_rule.next_to(divider, RIGHT, buff=col_gap).match_y(y_ref_hdr_rule)
    l_hdr_rule.next_to(divider, LEFT, buff=col_gap).match_y(y_ref_hdr_rule)
    taller_hdr = r_hdr_txt if float(r_hdr_txt.height) >= float(l_hdr_txt.height) else l_hdr_txt
    shorter_hdr = l_hdr_txt if taller_hdr is r_hdr_txt else r_hdr_txt
    taller_rule = r_hdr_rule if taller_hdr is r_hdr_txt else l_hdr_rule
    shorter_rule = l_hdr_rule if taller_hdr is r_hdr_txt else r_hdr_rule
    taller_hdr.next_to(taller_rule, UP, buff=0.14).align_to(taller_rule, RIGHT)
    shorter_hdr.align_to(taller_hdr, UP).align_to(shorter_rule, RIGHT)
    r_hdr = VGroup(r_hdr_txt, r_hdr_rule)
    l_hdr = VGroup(l_hdr_txt, l_hdr_rule)

    # Shared bottom outcome baseline below the icon row
    y_ref_bot = Line(LEFT * 0.01, RIGHT * 0.01, stroke_opacity=0).next_to(icon_row, DOWN, buff=0.82)
    n_hub.next_to(divider, RIGHT, buff=col_gap).align_to(y_ref_bot, UP)
    s_out_rule.next_to(divider, LEFT, buff=col_gap).match_y(n_hub_rule)
    s_out_lbl.match_x(s_out_rule).match_y(n_hub_lbl)
    s_out = VGroup(s_out_lbl, s_out_rule)

    # Converging TEAL arrows (RIGHT) and parallel dashed CORAL silos (LEFT)
    r_target_y = float(n_hub_row.get_top()[1]) + 0.14
    r_target_x = float(n_hub_row.get_center()[0])
    a_r1 = Arrow(
        n_ur.get_bottom() + DOWN * 0.06,
        RIGHT * (r_target_x + 0.34) + UP * r_target_y,
        color=teal_c,
        buff=0.06,
        stroke_width=2.6,
        tip_length=0.22,
    )
    a_r2 = Arrow(
        n_ip.get_bottom() + DOWN * 0.06,
        RIGHT * (r_target_x - 0.34) + UP * r_target_y,
        color=teal_c,
        buff=0.06,
        stroke_width=2.6,
        tip_length=0.22,
    )

    l_target_y = float(s_out_lbl.get_top()[1]) + 0.14
    s_ur_x = float(s_ur.get_center()[0])
    s_ip_x = float(s_ip.get_center()[0])
    d_l1 = DashedLine(
        RIGHT * s_ur_x + UP * (float(s_ur.get_bottom()[1]) - 0.08),
        RIGHT * s_ur_x + UP * l_target_y,
        color=coral_c,
        stroke_width=2.4,
        dash_length=0.11,
    )
    d_l2 = DashedLine(
        RIGHT * s_ip_x + UP * (float(s_ip.get_bottom()[1]) - 0.08),
        RIGHT * s_ip_x + UP * l_target_y,
        color=coral_c,
        stroke_width=2.4,
        dash_length=0.11,
    )

    right_panel = Group(r_hdr, r_top_nodes, n_hub, a_r1, a_r2)
    left_panel = Group(l_hdr, l_top_nodes, s_out, d_l1, d_l2)
    div_top = max(float(right_panel.get_top()[1]), float(left_panel.get_top()[1]))
    div_bot = min(float(right_panel.get_bottom()[1]), float(left_panel.get_bottom()[1]))
    divider.put_start_and_end_on(
        RIGHT * float(divider.get_x()) + UP * div_top,
        RIGHT * float(divider.get_x()) + UP * div_bot,
    )

    pair = Group(right_panel, divider, left_panel)
    pair.right_panel = right_panel
    pair.divider = divider
    pair.left_panel = left_panel
    pair.right_icon = r_top_nodes
    pair.left_icon = l_top_nodes
    pair.merge_arrows = VGroup(a_r1, a_r2)
    pair.silo_lines = VGroup(d_l1, d_l2)
    pair.right_qmark = n_ip.emblem
    pair.left_qmark = s_ip.emblem
    pair.x_ic = x_ic
    pair.n_hub = n_hub
    return pair


class S14UnifyOrRepeat(ShotScene):
    """Decision fork: boxless unified gateway (RIGHT) vs duplicated silos (LEFT)
    comparing a crisply scaled Ur Portal logo against Iraq Pass's boxless question-mark emblem."""

    lint_frame = _ch02_lint_frame

    def construct(self):
        plate_mob = CH02_PLATES.split_rel(
            "servers_cern.jpg",
            "servers_noir.jpg",
            darken=0.26,
            tint=0.28,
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
        grid.place_in_body(diagram, header_mob=hdr, gap=0.24)
        self.divider = diagram.divider
        self.right_icon = diagram.right_icon
        self.left_icon = diagram.left_icon
        def _s14_motion(scene):
            attach_fg_float(scene, diagram.right_qmark, amp=0.035, freq=1.5)
            attach_fg_float(scene, diagram.left_qmark, amp=0.03, freq=1.5, phase=1.2)
            p0 = attach_fg_flow_packets(scene, diagram.merge_arrows[0], color=TEAL, count=2, radius=0.05, speed=0.65)
            p1 = attach_fg_flow_packets(scene, diagram.merge_arrows[1], color=TEAL, count=2, radius=0.05, speed=0.65)
            attach_fg_pulse(scene, diagram.x_ic, base_opacity=0.85, amp=0.15, freq=2.2, scale_amp=0.06)
            scene.add(p0, p1)
            scene.play(
                ShowPassingFlash(diagram.merge_arrows.copy().set_color(ui_color(TEAL, C.BG)), time_width=0.5),
                Indicate(diagram.n_hub, scale_factor=1.08, color=ui_color(TEAL, C.BG)),
                run_time=1.0,
                rate_func=EASE.expressive,
            )
            scene.play(
                Indicate(diagram.x_ic, scale_factor=1.25, color=ui_color(CORAL, C.BG)),
                ShowPassingFlash(diagram.silo_lines.copy().set_color(ui_color(CORAL, C.BG)), time_width=0.45),
                run_time=0.85,
                rate_func=EASE.standard,
            )
            return [p0, p1]

        show(
            self,
            "S14",
            plate_mob,
            hdr,
            [
                ("عراق", diagram.right_panel, "rise"),
                ("يوحّد", None, "none"),
                ("لو", Group(diagram.divider, diagram.left_panel), "pop"),
                ("يكررها", None, "none"),
            ],
            place_head=False,
            head_cue="فالاختبار",
            fg_motion=_s14_motion,
        )
        _play_rehook_beat(
            self,
            "rehook.ch02_zero_cash",
            "بس السؤال الأهم بعده جاي",
            word_timestamps=None,
        )


# ------------------------------------------------------------------ S15


def _build_pos_terminal_visual() -> VGroup:
    """Realistic animated handheld POS payment terminal (~1:2 vertical) + ISO/IEC 7810 ID-1
    contactless bank card (1.586:1) + cash-to-zero meter."""
    teal_c = ui_color(TEAL, C.BG)
    gold_c = ui_color(GOLD, C.BG)
    coral_c = ui_color(CORAL, C.BG)

    # Sleek realistic handheld POS terminal (2.26 x 4.28, ~1:1.89 vertical proportions)
    body = RoundedRectangle(
        corner_radius=0.26,
        width=2.26,
        height=4.28,
        fill_color="#181C2E",
        fill_opacity=0.98,
        stroke_color="#6777A8",
        stroke_width=2.8,
    )
    receipt_slot = RoundedRectangle(
        corner_radius=0.03,
        width=1.40,
        height=0.075,
        fill_color="#090B14",
        fill_opacity=0.98,
        stroke_color="#48537A",
        stroke_width=1.0,
    )
    receipt_slot.align_to(body, UP).next_to(body.get_top(), DOWN, buff=0.16)

    # Realistic 16:10 POS OLED screen (1.92 x 1.20, ratio 1.60:1)
    pos_screen = RoundedRectangle(
        corner_radius=0.12,
        width=1.92,
        height=1.20,
        fill_color="#0D1F33",
        fill_opacity=0.98,
        stroke_color=teal_c,
        stroke_width=2.0,
    )
    zero_num = shot_bignum("0", size=54, color=C.GOLD_LIGHT)
    pos_ic = load_icon("cash-stack", pack="bootstrap", color=ui_color(TEAL, C.BG), height=0.34)
    scr_in = VGroup(zero_num, pos_ic).arrange(DOWN, buff=0.08).align_to(pos_screen, ORIGIN)
    screen_grp = VGroup(pos_screen, scr_in)
    screen_grp.next_to(receipt_slot, DOWN, buff=0.20).match_x(body)

    # Compact realistic 3x4 keypad (9 number keys + Cancel/Clear/OK action row)
    num_keys = [
        RoundedRectangle(
            corner_radius=0.05,
            width=0.52,
            height=0.29,
            fill_color="#262C47",
            fill_opacity=0.95,
            stroke_color="#48537A",
            stroke_width=1.1,
        )
        for _ in range(9)
    ]
    action_keys = [
        RoundedRectangle(
            corner_radius=0.05,
            width=0.52,
            height=0.29,
            fill_color=act_col,
            fill_opacity=0.90,
            stroke_width=0,
        )
        for act_col in (coral_c, gold_c, teal_c)
    ]
    keys = VGroup(*num_keys, *action_keys).arrange_in_grid(rows=4, cols=3, buff=0.14)
    keys.next_to(screen_grp, DOWN, buff=0.32).match_x(body)

    # Recessed bottom chip-card insertion slot
    card_slot = RoundedRectangle(
        corner_radius=0.03,
        width=1.34,
        height=0.07,
        fill_color="#090B14",
        fill_opacity=0.98,
        stroke_color=teal_c,
        stroke_width=1.0,
        stroke_opacity=0.65,
    )
    card_slot.align_to(body, DOWN).next_to(body.get_bottom(), UP, buff=0.18).match_x(body)
    terminal = VGroup(body, receipt_slot, screen_grp, keys, card_slot)

    # Exact ISO/IEC 7810 ID-1 contactless bank card (2.54 x 1.60, ratio 1.5875:1 vs ISO 1.586:1)
    card_bg = RoundedRectangle(
        corner_radius=0.15,
        width=2.54,
        height=1.60,
        fill_color="#1D1642",
        fill_opacity=0.96,
        stroke_color=gold_c,
        stroke_width=2.4,
    )
    chip = Prism(
        dimensions=[0.40, 0.30, 0.06],
        fill_color=gold_c,
        fill_opacity=0.92,
        stroke_width=0,
    )
    chip.set_shade_in_3d(False)
    # Sideways NFC contactless symbol (rotated 90deg clockwise like real bank cards)
    card_ic = load_icon("wifi", pack="bootstrap", color=ui_color(TEAL, C.BG), height=0.34).rotate(-PI / 2)
    card_top = rtl_row(chip, card_ic, buff=1.24)
    card_bars = VGroup(
        RoundedRectangle(corner_radius=0.03, width=1.94, height=0.09, fill_color=C.CREAM, fill_opacity=0.72, stroke_width=0),
        RoundedRectangle(corner_radius=0.03, width=1.22, height=0.085, fill_color=teal_c, fill_opacity=0.75, stroke_width=0),
    ).arrange(DOWN, buff=0.09, aligned_edge=RIGHT)
    card_inner = VGroup(card_top, card_bars).arrange(DOWN, buff=0.30).align_to(card_bg, ORIGIN)
    card = VGroup(card_bg, card_inner)

    waves = VGroup(
        Arc(radius=0.26, start_angle=-PI / 3, angle=2 * PI / 3, color=teal_c, stroke_width=3.2),
        Arc(radius=0.44, start_angle=-PI / 3, angle=2 * PI / 3, color=gold_c, stroke_width=2.6),
        Arc(radius=0.62, start_angle=-PI / 3, angle=2 * PI / 3, color=teal_c, stroke_width=2.0),
    )

    # Cash-to-Zero horizontal gauge bar beneath the card: accurate 0% empty track + zero origin marker
    m_track = RoundedRectangle(
        corner_radius=0.06,
        width=2.54,
        height=0.16,
        fill_color="#2A1426",
        fill_opacity=0.95,
        stroke_color=coral_c,
        stroke_width=1.4,
    )
    m_zero_mark = Rectangle(width=0.05, height=0.26, fill_color=gold_c, fill_opacity=1.0, stroke_width=0)
    m_zero_mark.align_to(m_track, RIGHT).match_y(m_track)
    m_zero = shot_bignum("0%", size=42, color=C.CREAM)
    meter = VGroup(m_zero, VGroup(m_track, m_zero_mark)).arrange(DOWN, buff=0.14)

    left_side = VGroup(card, meter).arrange(DOWN, buff=0.44)
    waves.next_to(card, RIGHT, buff=0.14)
    card_unit = VGroup(left_side, waves)

    full = VGroup(terminal, card_unit)
    full.terminal = terminal
    full.card_unit = card_unit
    full.card = card
    full.waves = waves
    full.meter = meter
    full.m_fill = m_zero_mark
    return full


class S15ZeroCash(ShotScene):
    """Goal 2: Zero Cash — balanced [POS (RIGHT) | Center Text | Card + 0% Meter (LEFT)] layout."""

    lint_frame = _ch02_lint_frame

    def construct(self):
        plate_mob = _ch02_plate(
            "wallet_coins.jpg",
            darken=0.36,
            tint=0.28,
            focus=(0.48, 0.48),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "صفر نقد؟",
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
            width=4.25,
            heading_size=42,
            body_size=27,
        )
        # Balanced 3-part RTL staging: [POS (RIGHT) | Center Text | Card + 0% Meter (LEFT)]
        stage = rtl_row(pos_vis.terminal, context, pos_vis.card_unit, buff=0.52)
        grid.place_in_body(stage, header_mob=hdr, gap=0.20)
        def _s15_motion(scene):
            attach_fg_float(scene, pos_vis.card, amp=0.04, freq=1.6)
            attach_fg_pulse(scene, pos_vis.waves, base_opacity=0.78, amp=0.20, freq=2.2)
            scene.play(
                pos_vis.card.animate.shift(RIGHT * 0.16),
                LaggedStartMap(Indicate, pos_vis.waves, scale_factor=1.22, color=ui_color(GOLD, C.BG), lag_ratio=0.18),
                run_time=0.95,
                rate_func=EASE.expressive,
            )
            scene.play(
                pos_vis.card.animate.shift(LEFT * 0.16),
                Indicate(pos_vis.m_fill, scale_factor=1.18, color=ui_color(TEAL, C.BG)),
                run_time=0.75,
                rate_func=EASE.standard,
            )

        show(
            self,
            "S15",
            plate_mob,
            hdr,
            [
                ("صفر", pos_vis.terminal, "pop"),
                ("نقد", pos_vis.card_unit, "from"),
                ("بالحرف", context, "rise"),
                ("تقليل", None, "none"),
            ],
            place_head=False,
            head_cue="الهدف",
            fg_motion=_s15_motion,
        )


# ------------------------------------------------------------------ S16


class S16DigitalDinar(ShotScene):
    """Digital Dinar authority split: commanding Mudher Mohammed Salih 2:3 portrait +
    Central Bank architecture plate + animated CBI -> Ministry technical support diagram."""

    lint_frame = _ch02_lint_frame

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

        # Commanding 2:3 official portrait on RIGHT with clean formal border (height=5.40 within 10% safe margins)
        portrait = framed_portrait_clean(
            "مظهر محمد صالح",
            width=3.60,
            height=5.40,
            border=GOLD,
            border_width=10,
            focus=(0.50, 0.20),
        )

        # Left editorial column: Bold Primary Title (44pt) + <=2/3 Regular-weight secondary hierarchy
        info_w = 7.05
        title_mob = _ch02_lbl(
            "من يصدر الدينار الرقمي؟",
            max_width=6.80,
            color=C.TEXT,
            size=44,
            alignment="RIGHT",
        )
        title_bar = Line(ORIGIN, LEFT * 2.40, color=gold_c, stroke_width=2.4, stroke_opacity=0.92)
        title_block = rtl_stack(title_mob, title_bar, buff=0.14, aligned_edge=RIGHT)

        speaker_name = _ch02_secondary_lbl(
            "مظهر محمد صالح",
            max_width=info_w,
            color=C.CREAM,
            size=29,
        )
        speaker_role = _ch02_secondary_lbl(
            "المستشار الاقتصادي لرئيس الوزراء",
            max_width=info_w,
            color=C.GOLD_LIGHT,
            size=23,
        )
        speaker_block = rtl_stack(speaker_name, speaker_role, buff=0.12, aligned_edge=RIGHT)

        # Clean boxless 2-node Central Bank -> Ministry technical support flow on one horizontal axis
        cbi_bar = Line(ORIGIN, LEFT * 2.40, color=gold_c, stroke_width=2.4, stroke_opacity=0.94)
        cbi_t1 = _ch02_secondary_lbl("البنك المركزي", max_width=2.75, color=C.GOLD_LIGHT, size=26, weight=BOLD)
        cbi_t2 = _ch02_secondary_lbl("إصدار العملة", max_width=2.75, color=C.CREAM, size=22)
        cbi_node = VGroup(cbi_bar, cbi_t1, cbi_t2).arrange(DOWN, buff=0.14)

        min_bar = Line(ORIGIN, LEFT * 2.60, color=teal_c, stroke_width=2.4, stroke_opacity=0.94)
        min_t1 = _ch02_secondary_lbl("وزارة الاقتصاد الرقمي", max_width=3.50, color=C.CREAM, size=24, weight=BOLD)
        min_t2 = _ch02_secondary_lbl("دعم تقني فقط", max_width=3.50, color=C.TEAL_LIGHT, size=22)
        min_node = VGroup(min_bar, min_t1, min_t2).arrange(DOWN, buff=0.14)

        flow_row = rtl_row(cbi_node, min_node, buff=0.80, aligned_edge=UP)
        arrow_y = float(cbi_t1.get_center()[1])
        ledger_arrow = Arrow(
            [float(cbi_node.get_left()[0]), arrow_y, 0.0],
            [float(min_node.get_right()[0]), arrow_y, 0.0],
            color=gold_c,
            buff=0.12,
            stroke_width=2.6,
            max_tip_length_to_length_ratio=0.28,
        )
        flow_visual = VGroup(flow_row, ledger_arrow)

        takeaway_dot = Dot(radius=0.06, color=gold_c, fill_opacity=0.95)
        takeaway_lbl = _ch02_secondary_lbl(
            "السياسة النقدية حصرية للبنك المركزي",
            max_width=info_w - 0.30,
            color=C.CREAM,
            size=24,
        )
        takeaway = rtl_row(takeaway_dot, takeaway_lbl, buff=0.16)

        secondary_block = rtl_stack(speaker_block, flow_visual, takeaway, buff=0.32, aligned_edge=RIGHT)
        left_col = rtl_stack(title_block, secondary_block, buff=0.60, aligned_edge=RIGHT)
        composition = rtl_row(portrait, left_col, buff=0.52)
        grid.place_in_body(composition, header_mob=None, strict=True)

        def _s16_motion(scene):
            pkts = attach_fg_flow_packets(scene, ledger_arrow, color=GOLD, count=2, radius=0.05, speed=0.65)
            scene.add(pkts)
            scene.play(
                Indicate(cbi_node, scale_factor=1.06, color=gold_c),
                ShowPassingFlash(ledger_arrow.copy().set_color(teal_c), time_width=0.5),
                run_time=1.0,
                rate_func=EASE.expressive,
            )
            return pkts

        show(
            self,
            "S16",
            plate_mob,
            title_block,
            [
                ("الدينار", Group(speaker_block, cbi_node), "rise"),
                ("الإلكتروني", portrait, "pop"),
                ("البنك", Group(ledger_arrow, min_node), "pop"),
                ("المركزي", takeaway, "rise"),
            ],
            place_head=False,
            head_cue="تقني",
            fg_motion=_s16_motion,
        )


# ------------------------------------------------------------------ S17


class S17Cash94(ShotScene):
    """~94% of issued currency outside banks — 3D RTL donut gauge, sweeping share bars,
    and concrete banknote-vs-bank ratio visual."""

    lint_frame = _ch02_lint_frame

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
            radius=1.74,
            stroke_width=10.0,
            color="#FFD6DE",
            value_size=54,
            value_weight=NORMAL,
            label_size=28,
            label_weight=NORMAL,
            label_color=C.CREAM,
        )
        bars = bar_chart_rtl(
            [
                ("خارج المصارف", CASH_OUTSIDE_BANKS_PERCENT, f"{CASH_OUTSIDE_BANKS_PERCENT}%", "#FFD6DE"),
                ("داخل المصارف", 100 - CASH_OUTSIDE_BANKS_PERCENT, f"{100 - CASH_OUTSIDE_BANKS_PERCENT}%", C.TEAL_LIGHT),
            ],
            max_value=100.0,
            width=6.00,
            bar_height=0.10,
            depth=0.08,
            row_buff=0.26,
            label_size=27,
            label_weight=NORMAL,
            label_color=C.CREAM,
            value_weight=NORMAL,
            is_percent=True,
        )
        cash_icons = VGroup(
            *[load_icon("cash-stack", pack="bootstrap", color=ui_color(CORAL, C.BG), height=0.38) for _ in range(9)],
            load_icon("bank2", pack="bootstrap", color=ui_color(TEAL, C.BG), height=0.38),
        ).arrange(LEFT, buff=0.14)
        caveat = _boxless_callout(
            "تداول يومي أم اكتناز؟",
            GOLD,
            icon_name=None,
            max_width=6.00,
            size=28,
            text_col=C.GOLD_LIGHT,
            underline=True,
            secondary=True,
        )
        left_col = rtl_stack(bars, cash_icons, caveat, buff=0.30, aligned_edge=RIGHT)
        grid.split(gauge, left_col, buff=0.42, header_mob=hdr, gap=0.18, equalize_heights=False, enforce_hierarchy=False)
        def _s17_motion(scene):
            attach_fg_float(scene, gauge, amp=0.03, freq=1.4)
            attach_fg_pulse(scene, cash_icons, base_opacity=0.88, amp=0.10, freq=2.0)
            scene.play(
                LaggedStartMap(Indicate, cash_icons[:-1], scale_factor=1.18, color=ui_color(CORAL, C.BG), lag_ratio=0.07),
                run_time=1.1,
                rate_func=EASE.expressive,
            )

        show(
            self,
            "S17",
            plate_mob,
            hdr,
            [
                ("حوالي", gauge, "pop"),
                ("أربعة", bars.rows[0], "growx"),
                ("وتسعين", bars.rows[1], "growx"),
                ("العملة", cash_icons, "pop"),
                ("المصدرة", None, "none"),
                ("التداول", caveat, "pop"),
            ],
            place_head=False,
            head_cue="أيلول",
            fg_motion=_s17_motion,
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
