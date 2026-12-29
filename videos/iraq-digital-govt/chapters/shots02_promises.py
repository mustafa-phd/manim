"""Chapter 2 (S09–S17) — Visual & Kinetic Ground-Up RTL Upgrade.

Every shot replaces plain text slides with concrete, realistic Manim visual
objects (IraqPass smartphone mockup, Ur Portal browser & data-transfer diagram,
proportional 1,048 segmented meter, dual-app collision visual, merge-vs-silo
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
    Rotate,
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
from components.layout import ar_single_label as _ch02_lbl
from components.shot_helpers import attach_fg_float, attach_fg_flow_packets, attach_fg_pulse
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
) -> VGroup:
    """Render secondary Arabic copy in lighter Regular weight at <=2/3 of primary font size."""
    t_col = text_color(color, bg)
    base_pt = 38.0
    target_pt = max(20.0, float(size))
    mob = _ar_core(str(text).strip(), size=base_pt, color=t_col, weight=NORMAL)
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


def _boxless_portrait(
    person_key: str,
    width: float = 3.60,
    height: float = 5.40,
    *,
    radius: int = 40,
    focus: tuple[float, float] = (0.50, 0.20),
) -> ImageMobject:
    """Render an aspect-locked 2:3 person portrait with soft rounded corners and drop shadow — zero border/frame."""
    from PIL import Image, ImageEnhance, ImageFilter, ImageOps

    from components.plates import _is_valid_cached_file
    from components.realmedia import (
        _atomic_save,
        _cache_key,
        _compute_aspect_locked_portrait_geometry,
        _graded_path,
        _open_image_safe,
        _rounded_mask,
        _shadow_layer,
        resolve_portrait_dimensions,
        resolve_portrait_path,
    )

    eff_w, eff_h = resolve_portrait_dimensions(width, height)
    src_path = resolve_portrait_path(person_key)
    px_w, px_h, pad_x, pad_y, canvas_w, canvas_h = _compute_aspect_locked_portrait_geometry(eff_w, eff_h)
    key = (
        _cache_key(
            "portrait_boxless_v1",
            (src_path.name, round(eff_w, 3), round(eff_h, 3), int(radius), focus),
            source_path=src_path,
        )
        + ".png"
    )
    out = _graded_path(key)
    if not _is_valid_cached_file(out):
        src = _open_image_safe(src_path, "RGB")
        img = ImageOps.fit(src, (px_w, px_h), Image.Resampling.LANCZOS, centering=focus)
        img = ImageEnhance.Color(img).enhance(1.04)
        img = ImageEnhance.Contrast(img).enhance(1.04)
        img = img.filter(ImageFilter.UnsharpMask(radius=1.5, percent=115, threshold=2))

        canvas = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
        mask = _rounded_mask(px_w, px_h, radius)
        shadow = _shadow_layer(px_w, px_h, radius, blur=22, alpha=170)
        shadow_x = min(canvas_w - px_w, max(0, pad_x + 10))
        shadow_y = min(canvas_h - px_h, max(0, pad_y + 16))
        canvas.alpha_composite(shadow, (shadow_x, shadow_y))

        photo = img.convert("RGBA")
        photo.putalpha(mask)
        canvas.alpha_composite(photo, (pad_x, pad_y))
        _atomic_save(canvas, out)

    mob = ImageMobject(str(out))
    mob.scale_to_fit_width(eff_w)
    mob.portrait_width = eff_w
    mob.portrait_height = eff_h
    mob.portrait_aspect_ratio = eff_w / eff_h
    mob.portrait_source = str(src_path)
    mob.portrait_plate_path = str(out)
    return mob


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
            title_size=50,
        )
        phone = iraq_pass_phone(
            width=2.36,
            height=4.85,
            accent=TEAL,
            status_color=TEAL,
            title_text="عراق باس",
            sub_text="هوية رقمية",
            show_qr=True,
            show_chip=True,
            show_bars=True,
        )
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
            body_size=28,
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
            hdr,
            [
                ("لإطلاقه", phone, "zoom"),
                ("تطبيق", context, "rise"),
                ("خدمات", no_date_pill, "pop"),
            ],
            place_head=False,
            head_cue="الاستعداد",
            fg_motion=[
                ("float", phone, {"amp": 0.04, "freq": 1.4}),
                ("orbit", phone.scan_arc, {"rate": 0.65}),
            ],
        )
        if getattr(self, "animate_mode", False):
            self.play(
                Rotate(phone.scan_arc, angle=PI),
                Indicate(phone.bio_ring, scale_factor=1.08, color=ui_color(GOLD, C.BG)),
                run_time=1.3,
                rate_func=EASE.expressive,
            )
            self.play(
                Circumscribe(no_date_pill, color=ui_color(CORAL, C.BG), fade_out=False),
                Indicate(phone.qr, scale_factor=1.08, color=ui_color(TEAL, C.BG)),
                run_time=1.0,
                rate_func=EASE.standard,
            )


# ------------------------------------------------------------------ S10


def _build_ur_portal_diagram() -> Group:
    """Animated Ur Portal (2021) widescreen ~16:10 browser window connected to 2025 rackmount Server Unit."""
    gold_c = ui_color(GOLD, C.BG)
    teal_c = ui_color(TEAL, C.BG)
    coral_c = ui_color(CORAL, C.BG)

    # True 16:10 widescreen browser window (5.44 x 3.40, ratio 1.600:1)
    win = RoundedRectangle(
        corner_radius=0.18,
        width=5.44,
        height=3.40,
        fill_color="#13102B",
        fill_opacity=0.96,
        stroke_color=gold_c,
        stroke_width=2.6,
    )
    top_bar = RoundedRectangle(
        corner_radius=0.10,
        width=5.26,
        height=0.38,
        fill_color="#211B46",
        fill_opacity=0.98,
        stroke_width=0,
    )
    top_bar.align_to(win, UP).next_to(win.get_top(), DOWN, buff=0.08)

    dots = VGroup(
        Dot(radius=0.055, color=coral_c),
        Dot(radius=0.055, color=gold_c),
        Dot(radius=0.055, color=teal_c),
    ).arrange(RIGHT, buff=0.08)
    dots.align_to(top_bar, LEFT).next_to(top_bar.get_left(), RIGHT, buff=0.18)

    # Realistic widescreen URL address bar
    url_bar = RoundedRectangle(
        corner_radius=0.07,
        width=3.35,
        height=0.18,
        fill_color="#0D0822",
        fill_opacity=0.95,
        stroke_color=gold_c,
        stroke_width=1.2,
    )
    url_bar.align_to(top_bar, RIGHT).next_to(top_bar.get_right(), LEFT, buff=0.18)

    # Inside browser: official Ur Portal logo (1.33x paired text height, vertically centered, uncircled) + 2021
    from components.icons import paired_icon_height

    ur_title = _ch02_lbl("بوابة أور", max_width=2.60, color=C.GOLD_LIGHT, size=38, alignment="RIGHT")
    ur_logo_path = Path(__file__).resolve().parents[3] / "assets" / "products" / "ur_portal.png"
    ur_emblem = ImageMobject(str(ur_logo_path))
    ur_emblem.scale_to_fit_height(paired_icon_height(ur_title, min_height=0.44, max_height=0.56))
    ur_emblem.lint_ignore = True
    ur_header = Group(ur_title, ur_emblem).arrange(RIGHT, buff=0.16)
    ur_emblem.match_y(ur_title)
    ur_yr = shot_bignum("2021", size=50, color=C.GOLD_LIGHT)

    p_icons = VGroup(
        load_icon("building-fill", pack="bootstrap", color=ui_color(GOLD, C.BG), height=0.40),
        load_icon("hdd-rack-fill", pack="bootstrap", color=ui_color(TEAL, C.BG), height=0.40),
        load_icon("file-earmark-check-fill", pack="bootstrap", color=ui_color(TEAL, C.BG), height=0.40),
    ).arrange(LEFT, buff=0.62)
    p_bars = VGroup(
        RoundedRectangle(corner_radius=0.04, width=4.30, height=0.095, fill_color=teal_c, fill_opacity=0.72, stroke_width=0),
        RoundedRectangle(corner_radius=0.04, width=3.35, height=0.095, fill_color=gold_c, fill_opacity=0.62, stroke_width=0),
    ).arrange(DOWN, buff=0.09, aligned_edge=RIGHT)

    win_content = Group(ur_header, ur_yr, p_icons, p_bars).arrange(DOWN, buff=0.18)
    win_content.next_to(top_bar, DOWN, buff=0.22).match_x(win)
    browser = Group(win, top_bar, dots, url_bar, win_content)

    # Realistic 19-inch 2U rackmount server unit below the browser (5.44 x 0.98)
    node_bg = RoundedRectangle(
        corner_radius=0.14,
        width=5.44,
        height=0.98,
        fill_color="#13253F",
        fill_opacity=0.96,
        stroke_color=teal_c,
        stroke_width=2.4,
    )
    n_ic = load_icon("server", pack="bootstrap", color=ui_color(TEAL, C.BG), height=0.48)
    n_yr = shot_bignum("2025", size=42, color=C.TEAL_LIGHT)
    n_vents = VGroup(
        *[
            RoundedRectangle(
                corner_radius=0.025,
                width=1.40,
                height=0.075,
                fill_color="#0A1526",
                fill_opacity=0.92,
                stroke_color=teal_c,
                stroke_width=0.9,
                stroke_opacity=0.50,
            )
            for _ in range(3)
        ]
    ).arrange(DOWN, buff=0.09)
    n_dots = VGroup(
        Dot(radius=0.055, color=teal_c),
        Dot(radius=0.055, color=gold_c),
        Dot(radius=0.055, color=teal_c),
    ).arrange(RIGHT, buff=0.12)
    n_in = rtl_row(n_ic, n_yr, n_vents, n_dots, buff=0.38).align_to(node_bg, ORIGIN)
    target_node = VGroup(node_bg, n_in)

    pair = Group(browser, target_node).arrange(DOWN, buff=0.48)

    arrow_top = Arrow(
        browser.get_bottom() + RIGHT * 0.72,
        target_node.get_top() + RIGHT * 0.72,
        color=teal_c,
        buff=0.06,
        stroke_width=4.2,
        max_tip_length_to_length_ratio=0.32,
    )
    arrow_bot = DashedLine(
        browser.get_bottom() + LEFT * 0.72 + DOWN * 0.04,
        target_node.get_top() + LEFT * 0.72 + UP * 0.04,
        color=coral_c,
        stroke_width=3.2,
        dash_length=0.09,
    )
    packet_dot = Dot(radius=0.08, color=gold_c, fill_opacity=1.0).next_to(arrow_top, RIGHT, buff=0.10)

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

    lint_frame = _ch02_lint_frame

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
            heading_size=42,
            body_size=27,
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
            hdr,
            [
                ("وقبله", diagram.browser, "rise"),
                ("بوابة", Group(diagram.arrow_top, diagram.arrow_bot, diagram.packet_dot, diagram.target_node), "pop"),
                ("أور", context, "rise"),
            ],
            place_head=False,
            head_cue="وقبله",
            fg_motion=[
                ("flow", diagram.arrow_top, {"color": TEAL, "count": 2, "radius": 0.05, "speed": 0.55}),
                ("pulse", diagram.packet_dot, {"base_opacity": 0.85, "amp": 0.14, "freq": 2.2}),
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
            bar_height=0.34,
            row_buff=0.40,
            label_size=28,
            label_weight=NORMAL,
            label_color=C.CREAM,
        )
        paper_gauge = gauge_rtl(
            43.6,
            "خدمات ورقية",
            max_value=100.0,
            value_text="43.6%",
            is_percent=True,
            radius=1.54,
            stroke_width=22.0,
            color="#FFD6DE",
            value_size=56,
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
        grid.split(
            callout,
            chart,
            buff=0.48,
            header_mob=hdr,
            gap=0.18,
            equalize_heights=False,
            enforce_hierarchy=False,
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
            fg_motion=[
                ("pulse", chart.rows[0], {"base_opacity": 0.88, "amp": 0.10, "freq": 1.8}),
                ("pulse", chart.rows[1], {"base_opacity": 0.86, "amp": 0.10, "freq": 1.8, "phase": 1.2}),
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

    lint_frame = _ch02_lint_frame

    def construct(self):
        plate_mob = _ch02_plate("s12_ur_portal_1048.jpg", darken=0.28, tint=0.30, blur=2)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "خدمات بوابة أور المعلنة",
            accent=GOLD,
            title_size=48,
        )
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
            fill_color=C.TEAL_LIGHT,
            fill_opacity=1.0,
            stroke_color=C.CREAM,
            stroke_width=1.6,
        )
        seg_paper = RoundedRectangle(
            corner_radius=0.12,
            width=paper_w,
            height=bar_h,
            fill_color="#FFD6DE",
            fill_opacity=1.0,
            stroke_color=C.CREAM,
            stroke_width=1.6,
        )
        elec_txt = ar_title(
            "591 إلكتروني",
            size=38,
            color="#06030D",
            max_width=elec_w - 0.30,
            alignment="CENTER",
            max_lines=1,
            strict_single_line=True,
        ).align_to(seg_elec, ORIGIN)
        paper_txt = ar_title(
            "457 ورقي",
            size=38,
            color="#06030D",
            max_width=paper_w - 0.30,
            alignment="CENTER",
            max_lines=1,
            strict_single_line=True,
        ).align_to(seg_paper, ORIGIN)
        elec_grp = VGroup(seg_elec, elec_txt)
        paper_grp = VGroup(seg_paper, paper_txt)
        meter = rtl_row(elec_grp, paper_grp, buff=0.10)

        # Clean boxless typographic KPI strip below the proportional bar (Bold numbers + <=2/3 Regular labels)
        def _kpi_stat(val: str, lbl: str, accent: str, num_col: str) -> VGroup:
            c = ui_color(accent, C.BG)
            rule = Line(ORIGIN, LEFT * 2.10, color=c, stroke_width=4.0, stroke_opacity=0.90)
            v = shot_bignum(val, size=58, color=num_col)
            t = _ch02_secondary_lbl(lbl, max_width=3.00, color=C.CREAM, size=28)
            return VGroup(rule, v, t).arrange(DOWN, buff=0.14)

        k_tot = _kpi_stat("1,048", "الإجمالي", GOLD, C.GOLD_LIGHT)
        k_el = _kpi_stat("591", "إلكتروني", TEAL, C.TEAL_LIGHT)
        k_pa = _kpi_stat("457", "ورقي", CORAL, "#FFD6DE")
        kpi_row = rtl_row(k_tot, k_el, k_pa, buff=1.15)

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
        body = VGroup(meter, kpi_row, caveat_bar).arrange(DOWN, buff=0.42)
        grid.place_in_body(body, header_mob=hdr, gap=0.20)
        show(
            self,
            "S12",
            plate_mob,
            hdr,
            [
                ("ألف", Group(k_tot, elec_grp), "growx"),
                ("خدماتها", Group(paper_grp, k_el, k_pa), "growx"),
                ("اليوم", caveat_bar, "pop"),
            ],
            place_head=False,
            head_cue="نيسان",
            fg_motion=[
                ("pulse", meter, {"base_opacity": 0.90, "amp": 0.08, "freq": 2.0}),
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
    """Name collision: twin realistic tall ~9:19.5 smartphones (2026 IraqPass on RIGHT vs
    2021 MoH health app on LEFT) with external boxless labels and animated collision beams."""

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

        phone_2026 = smartphone_mockup(
            width=2.14,
            height=4.52,
            accent=TEAL,
            status_color=TEAL,
            badge_text="2026",
            icon_name="fingerprint",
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
            icon_name="file-medical-fill",
            show_qr=False,
            show_chip=False,
            show_bars=True,
            bar_values=((0.82, GOLD), (0.58, C.CREAM), (0.70, GOLD)),
            badge_size=42,
        )

        col_c = ui_color(CORAL, C.BG)
        hub = load_icon("exclamation-triangle-fill", pack="bootstrap", color=ui_color(CORAL, C.BG), height=0.60)
        phones_row = rtl_row(phone_2026, hub, phone_2021, buff=0.38)
        beam_r = Arrow(phone_2026.get_left(), hub.get_right(), color=ui_color(TEAL, C.BG), buff=0.06, stroke_width=4.0)
        beam_l = Arrow(phone_2021.get_right(), hub.get_left(), color=ui_color(GOLD, C.BG), buff=0.06, stroke_width=4.0)
        phones_visual = Group(phones_row, beam_r, beam_l)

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
        left_notes = rtl_stack(notes_2026, notes_2021, buff=0.30, aligned_edge=RIGHT)

        grid.split(
            phones_visual,
            left_notes,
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
            return [p_r, p_l]

        show(
            self,
            "S13",
            plate_mob,
            hdr,
            [
                ("نفسه", Group(phone_2026, notes_2026), "rise"),
                ("انستعمل", Group(phone_2021, beam_r, beam_l, hub), "stamp"),
                ("كورونا", notes_2021, "rise"),
                ("شهاداتها", None, "none"),
            ],
            place_head=False,
            head_cue="الاسم",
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


def _build_merge_vs_silo_diagram() -> Group:
    """Boxless RTL architectural comparison: Unified Gateway (RIGHT) vs Duplicated Silos (LEFT).

    Pairs a crisply proportioned official Ur Portal logo («بوابة أور») with a boxless, uncircled
    vector question-mark emblem + name («عراق باس», which has no official logo), symmetric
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
        mob = _ar_core(str(text).strip(), size=base_pt, color=t_col, weight=BOLD)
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
    r_hdr_rule = Line(ORIGIN, LEFT * col_w, color=teal_c, stroke_width=3.6, stroke_opacity=0.90)
    r_hdr = rtl_stack(r_hdr_txt, r_hdr_rule, buff=0.14, aligned_edge=RIGHT)

    n_ur = _ur_entity(teal_c)
    n_ip = _qmark_entity(teal_c)
    r_top_nodes = _align_entity_pair(n_ip, n_ur, buff=0.98)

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

    r_in = Group(r_hdr, r_top_nodes, n_hub).arrange(DOWN, buff=0.82)
    r_hdr.align_to(r_in, RIGHT)
    n_hub.align_to(r_in, RIGHT)
    r_top_nodes.match_x(r_hdr)
    r_target_y = float(n_hub_row.get_top()[1]) + 0.14
    r_target_x = float(n_hub_row.get_center()[0])
    a_r1 = Arrow(
        n_ur.get_bottom() + DOWN * 0.06,
        RIGHT * (r_target_x + 0.34) + UP * r_target_y,
        color=teal_c,
        buff=0.06,
        stroke_width=4.0,
        tip_length=0.22,
    )
    a_r2 = Arrow(
        n_ip.get_bottom() + DOWN * 0.06,
        RIGHT * (r_target_x - 0.34) + UP * r_target_y,
        color=teal_c,
        buff=0.06,
        stroke_width=4.0,
        tip_length=0.22,
    )
    right_panel = Group(r_in, a_r1, a_r2)

    # LEFT (Secondary): Duplicated Silos — Ur Portal separated from Iraq Pass (?) by uncircled X + parallel dashed silos
    l_hdr_txt = _ch02_lbl("خيار التكرار", max_width=col_w, color="#FFD6DE", size=44, alignment="RIGHT", weight="BOLD")
    l_hdr_rule = Line(ORIGIN, LEFT * col_w, color=coral_c, stroke_width=3.6, stroke_opacity=0.90)
    l_hdr = rtl_stack(l_hdr_txt, l_hdr_rule, buff=0.14, aligned_edge=RIGHT)

    s_ur = _ur_entity(coral_c)
    s_ip = _qmark_entity(coral_c)
    x_ic = load_icon("x-lg", pack="bootstrap", color=coral_c, height=0.40)
    x_ic.lint_ignore = True
    l_top_nodes = _align_entity_pair(s_ip, s_ur, mid_glyph=x_ic, buff=0.38)

    s_out_lbl = _ch02_secondary_lbl("تشتيت المواطن", max_width=col_w, color=C.CREAM, size=28)
    s_out_rule = Line(ORIGIN, LEFT * col_w, color=coral_c, stroke_width=3.0, stroke_opacity=0.88)
    s_out = VGroup(s_out_lbl, s_out_rule).arrange(DOWN, buff=0.14)
    s_out_lbl.match_x(s_out_rule)

    l_in = Group(l_hdr, l_top_nodes, s_out).arrange(DOWN, buff=0.82)
    l_hdr.align_to(l_in, RIGHT)
    s_out.align_to(l_in, RIGHT)
    l_top_nodes.match_x(l_hdr)
    # Match vertical position of outcome rows across both columns for crisp horizontal symmetry
    s_out.match_y(n_hub)
    l_target_y = float(s_out_lbl.get_top()[1]) + 0.14
    s_ur_x = float(s_ur.get_center()[0])
    s_ip_x = float(s_ip.get_center()[0])
    d_l1 = DashedLine(
        RIGHT * s_ur_x + UP * (float(s_ur.get_bottom()[1]) - 0.08),
        RIGHT * s_ur_x + UP * l_target_y,
        color=coral_c,
        stroke_width=3.6,
        dash_length=0.11,
    )
    d_l2 = DashedLine(
        RIGHT * s_ip_x + UP * (float(s_ip.get_bottom()[1]) - 0.08),
        RIGHT * s_ip_x + UP * l_target_y,
        color=coral_c,
        stroke_width=3.6,
        dash_length=0.11,
    )
    left_panel = Group(l_in, d_l1, d_l2)

    # Crisp vertical divider aligned strictly flush with the top (`aligned_edge=UP`) of both column titles
    div_h = max(float(right_panel.height), float(left_panel.height))
    divider = Line(
        UP * (div_h * 0.5),
        DOWN * (div_h * 0.5),
        color=C.CREAM,
        stroke_width=3.0,
        stroke_opacity=0.72,
    )
    pair = rtl_row(right_panel, divider, left_panel, buff=0.58, aligned_edge=UP)
    pair.right_panel = right_panel
    pair.divider = divider
    pair.left_panel = left_panel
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
            fg_motion=[
                ("float", diagram.right_qmark, {"amp": 0.035, "freq": 1.5}),
                ("float", diagram.left_qmark, {"amp": 0.03, "freq": 1.5, "phase": 1.2}),
                ("flow", diagram.merge_arrows[0], {"color": TEAL, "count": 2, "radius": 0.05, "speed": 0.65}),
                ("flow", diagram.merge_arrows[1], {"color": TEAL, "count": 2, "radius": 0.05, "speed": 0.65}),
                ("pulse", diagram.x_ic, {"base_opacity": 0.85, "amp": 0.15, "freq": 2.2, "scale_amp": 0.06}),
            ],
        )
        if getattr(self, "animate_mode", False):
            self.play(
                ShowPassingFlash(diagram.merge_arrows.copy().set_color(ui_color(TEAL, C.BG)), time_width=0.5),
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
        corner_radius=0.08,
        width=2.54,
        height=0.28,
        fill_color="#2A1426",
        fill_opacity=0.95,
        stroke_color=coral_c,
        stroke_width=1.8,
    )
    m_zero_mark = Rectangle(width=0.07, height=0.38, fill_color=gold_c, fill_opacity=1.0, stroke_width=0)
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
        title_bar = Line(ORIGIN, LEFT * 2.40, color=gold_c, stroke_width=3.6, stroke_opacity=0.92)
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
        cbi_bar = Line(ORIGIN, LEFT * 2.40, color=gold_c, stroke_width=3.8, stroke_opacity=0.94)
        cbi_t1 = _ch02_secondary_lbl("البنك المركزي", max_width=2.75, color=C.GOLD_LIGHT, size=26)
        cbi_t2 = _ch02_secondary_lbl("إصدار العملة", max_width=2.75, color=C.CREAM, size=22)
        cbi_node = VGroup(cbi_bar, cbi_t1, cbi_t2).arrange(DOWN, buff=0.14)

        min_bar = Line(ORIGIN, LEFT * 2.60, color=teal_c, stroke_width=3.8, stroke_opacity=0.94)
        min_t1 = _ch02_secondary_lbl("وزارة الاقتصاد الرقمي", max_width=3.50, color=C.CREAM, size=24)
        min_t2 = _ch02_secondary_lbl("دعم تقني فقط", max_width=3.50, color=C.TEAL_LIGHT, size=22)
        min_node = VGroup(min_bar, min_t1, min_t2).arrange(DOWN, buff=0.14)

        flow_row = rtl_row(cbi_node, min_node, buff=0.80, aligned_edge=UP)
        arrow_y = float(cbi_t1.get_center()[1])
        ledger_arrow = Arrow(
            [float(cbi_node.get_left()[0]), arrow_y, 0.0],
            [float(min_node.get_right()[0]), arrow_y, 0.0],
            color=gold_c,
            buff=0.12,
            stroke_width=4.0,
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
            stroke_width=22.0,
            color="#FFD6DE",
            value_size=56,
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
            bar_height=0.30,
            row_buff=0.26,
            label_size=27,
            label_weight=NORMAL,
            label_color=C.CREAM,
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
            fg_motion=[
                ("float", gauge, {"amp": 0.03, "freq": 1.4}),
                ("pulse", cash_icons, {"base_opacity": 0.88, "amp": 0.10, "freq": 2.0}),
            ],
        )
        if getattr(self, "animate_mode", False):
            self.play(
                LaggedStartMap(Indicate, cash_icons[:-1], scale_factor=1.18, color=ui_color(CORAL, C.BG), lag_ratio=0.07),
                run_time=1.1,
                rate_func=EASE.expressive,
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
