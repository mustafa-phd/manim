"""Chapter 11 (S87–S92b, sensitive data & Iraq Pass) — Rich animated documentary visual rebuild.

Every shot builds concrete, custom-crafted Manim documentary props & diagrams (3-stream data
pipeline with traveling packets, circular radar security gauge, surveillance eye-beam access
diagram, high-detail Iraq Pass smartphone digital-ID UI mockup, smartphone vs empty legal
statute book, stalled 0% legislation gauge & track, and 2:3 portrait with animated governance
node framework) with continuous multi-layered Manim animations (`MoveAlongPath`, `Rotate`,
`UpdateFromAlphaFunc`, `ChangeDecimalToValue`, `ShowPassingFlash`, `LaggedStart`, `Indicate`).
"""
from __future__ import annotations

from functools import partial
import math

import numpy as np
from episode_facts import DATA_CENTER_OUTAGE_TARGET_PCT
from manim import (
    DOWN,
    LEFT,
    RIGHT,
    UP,
    Arc,
    Arrow,
    Circle,
    DashedLine,
    Dot,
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
    VGroup,
    Wiggle,
)
from manim.animation.numbers import ChangeDecimalToValue

from chapters._helpers import (
    CH11_PLATES,
    ar,
    cine_linear_hud as cine,
    framed_portrait_clean,
    progress_bar_rtl,
    rtl_grid,
    rtl_row,
    rtl_stack,
)
from components import ShotScene
from components.badges import bignum, fit_arabic_text
from components.charts import animate_speedometer_gauge, speedometer_gauge
from components.layout import (
    counter_num as _counter_num,
    direct_icon as _direct_icon,
    editorial_line as _editorial_line,
    mark_lint_ignore as _mark_lint_ignore,
    mini_meter as _mini_meter,
    play_live_beats as _play_live_beats,
    v_divider as _v_divider,
)
from components.shot_helpers import _hdr_kw, play_rehook_beat as _play_rehook_beat
from components.tokens import C, EASE, SIZE
from pipeline.common import CORAL, GOLD, SKY, TEAL

CREAM = C.CREAM
glow = CH11_PLATES.glow_mob

play_rehook_beat = partial(
    _play_rehook_beat,
    cue_key="s91.no_law",
    text="تطبيق واحد… بلا قانون حماية",
    accent=CORAL,
    icon_name="shield-fill-exclamation",
    bottom_buff=1.55,
)


# ---------------------------------------------------------------------------
# Shared Documentary Visual Helpers & Live Animation Primitives (Ch11)
# ---------------------------------------------------------------------------


def _editorial_list(
    items: list[tuple[str, str] | tuple[str, str, str]],
    *,
    max_width: float = 6.4,
    size: int = 38,
    item_buff: float = 0.36,
) -> Group:
    rows = []
    for spec in items:
        if len(spec) == 3:
            txt, col, ic = spec
            rows.append(_editorial_line(txt, col, max_width=max_width, size=size, icon_name=ic))
        else:
            txt, col = spec
            rows.append(_editorial_line(txt, col, max_width=max_width, size=size))
    col = rtl_stack(*rows, buff=item_buff, aligned_edge=RIGHT)
    col.rows = rows
    return col


def _build_tall_iraq_pass_phone(
    *,
    width: float = 2.12,
    height: float = 4.30,
    accent: str = TEAL,
    status_color: str = TEAL,
    title_text: str = "عراق باس",
    show_qr: bool = True,
) -> Group:
    """Realistic tall ~9:19.5 (height/width ≈ 2.0) Iraq Pass smartphone digital-ID UI mockup."""
    bezel = RoundedRectangle(
        corner_radius=0.30,
        width=width,
        height=height,
        fill_color=C.SURFACE_DEEP,
        fill_opacity=0.98,
        stroke_color=accent,
        stroke_width=3.4,
    )
    screen_w = width - 0.20
    screen_h = height - 0.24
    screen = RoundedRectangle(
        corner_radius=0.22,
        width=screen_w,
        height=screen_h,
        fill_color=C.BG_DEEP,
        fill_opacity=0.98,
        stroke_color=C.BORDER,
        stroke_width=1.4,
    )
    notch = RoundedRectangle(
        corner_radius=0.055,
        width=width * 0.34,
        height=0.10,
        fill_color=C.SURFACE_DEEP,
        fill_opacity=1.0,
        stroke_color=C.BORDER,
        stroke_width=1.0,
    )
    notch.align_to(screen, UP)

    chip = RoundedRectangle(
        corner_radius=0.05,
        width=0.38,
        height=0.27,
        fill_color=C.GOLD,
        fill_opacity=0.92,
        stroke_color=C.CREAM,
        stroke_width=1.3,
    )
    chip_h = Line(LEFT * 0.14, RIGHT * 0.14, color=C.BG_DEEP, stroke_width=1.5)
    chip_v = Line(UP * 0.10, DOWN * 0.10, color=C.BG_DEEP, stroke_width=1.5)
    chip_grp = VGroup(chip, chip_h, chip_v)

    verified = _direct_icon("patch-check-fill", status_color, height=0.28, bg=C.BG_DEEP)
    top_bar = rtl_row(chip_grp, verified, buff=0.46)
    top_bar.next_to(notch, DOWN, buff=0.14)

    ring_r = 0.38 if show_qr else 0.36
    outer_ring = Circle(radius=ring_r, color=accent, stroke_width=2.5, stroke_opacity=0.55)
    scan_arc = Arc(radius=ring_r, start_angle=0.3, angle=2.2, color=C.GOLD, stroke_width=3.8)
    bio_ic = _direct_icon("fingerprint", accent, height=0.44 if show_qr else 0.40, bg=C.BG_DEEP)
    bio_ring = Group(outer_ring, scan_arc, bio_ic)
    bio_ring.next_to(top_bar, DOWN, buff=0.14)

    ttl = fit_arabic_text(
        title_text,
        max_width=screen_w - 0.24,
        size=38,
        color=C.TEAL_LIGHT,
        bg=C.BG_DEEP,
        max_lines=2,
        strict_single_line=False,
    )
    ttl.next_to(bio_ring, DOWN, buff=0.12)

    qr_cells = VGroup()
    pattern = (
        (1, 1, 0, 1),
        (1, 0, 1, 0),
        (0, 1, 1, 1),
        (1, 0, 1, 1),
    )
    for row_vals in pattern:
        for val in row_vals:
            qr_cells.add(
                Rectangle(
                    width=0.09,
                    height=0.09,
                    fill_color=C.CREAM if val else C.SURFACE_ELEVATED,
                    fill_opacity=0.95 if val else 0.40,
                    stroke_width=0,
                )
            )
    qr_cells.arrange_in_grid(rows=4, cols=4, buff=0.022)
    qr_frame = RoundedRectangle(
        corner_radius=0.05,
        width=qr_cells.width + 0.11,
        height=qr_cells.height + 0.11,
        fill_color=C.SURFACE,
        fill_opacity=0.90,
        stroke_color=accent,
        stroke_width=1.5,
    )
    qr_grp = VGroup(qr_frame, qr_cells) if show_qr else VGroup()

    bar_w = 0.88 if show_qr else 1.24
    bar1 = _mini_meter(0.86, accent, width=bar_w, height=0.085)
    bar2 = _mini_meter(0.62, C.GOLD, width=bar_w, height=0.085)
    bar3 = _mini_meter(0.45, C.SKY_LIGHT, width=bar_w, height=0.085)
    bars = VGroup(bar1, bar2, bar3).arrange(DOWN, buff=0.09, aligned_edge=RIGHT)

    bottom_ui = rtl_row(qr_grp, bars, buff=0.12) if show_qr else bars
    bottom_ui.next_to(ttl, DOWN, buff=0.16)

    home_bar = RoundedRectangle(
        corner_radius=0.03,
        width=width * 0.36,
        height=0.055,
        fill_color=C.BORDER,
        fill_opacity=0.85,
        stroke_width=0,
    )
    home_bar.next_to(bottom_ui, DOWN, buff=0.16 if show_qr else 0.18)

    for m in (bezel, screen, notch, chip_grp, outer_ring, scan_arc, qr_grp, home_bar):
        _mark_lint_ignore(m)

    phone = Group(bezel, screen, notch, top_bar, bio_ring, ttl, bottom_ui, home_bar)
    phone.bezel = bezel
    phone.screen = screen
    phone.scan_arc = scan_arc
    phone.bio_ring = bio_ring
    phone.qr = qr_grp
    phone.bars = bars
    phone.verified = verified
    return phone


def _build_empty_statute_book(
    *,
    width: float = 3.25,
    height: float = 2.55,
    accent: str = CORAL,
) -> Group:
    """Concrete open legal statute book with blank dashed unwritten pages & missing shield badge."""
    cover = RoundedRectangle(
        corner_radius=0.14,
        width=width,
        height=height,
        fill_color=C.SURFACE_DEEP,
        fill_opacity=0.96,
        stroke_color=accent,
        stroke_width=2.8,
    )
    page_w = (width - 0.36) / 2.0
    page_h = height - 0.34
    right_page = RoundedRectangle(
        corner_radius=0.06,
        width=page_w,
        height=page_h,
        fill_color=C.SURFACE,
        fill_opacity=0.96,
        stroke_color=C.BORDER,
        stroke_width=1.4,
    )
    left_page = RoundedRectangle(
        corner_radius=0.06,
        width=page_w,
        height=page_h,
        fill_color=C.SURFACE,
        fill_opacity=0.96,
        stroke_color=C.BORDER,
        stroke_width=1.4,
    )
    spine = Line(UP * (page_h / 2.0), DOWN * (page_h / 2.0), color=accent, stroke_width=3.0)
    pages = VGroup(left_page, spine, right_page).arrange(RIGHT, buff=0.06)

    # Blank dashed statute lines on right page
    r_lines = VGroup(
        *[
            DashedLine(
                LEFT * (page_w * 0.34),
                RIGHT * (page_w * 0.34),
                color=C.BORDER,
                stroke_width=2.0,
                dash_length=0.14,
            )
            for _ in range(5)
        ]
    ).arrange(DOWN, buff=0.28)
    r_lines.next_to(spine, RIGHT, buff=0.22)

    # Missing shield emblem directly on left page (no circle wrapper)
    missing_shield = _direct_icon("shield-slash-fill", accent, height=0.78, bg=C.SURFACE)
    missing_shield.next_to(spine, LEFT, buff=0.32)

    _mark_lint_ignore(cover)
    _mark_lint_ignore(pages)
    _mark_lint_ignore(r_lines)

    book = Group(cover, pages, r_lines, missing_shield)
    book.cover = cover
    book.missing_shield = missing_shield
    book.lines = r_lines
    return book


# ================================================================ chapter 11
class S87SensitiveTransfer(ShotScene):
    """Animated 3-stream data pipeline with glowing packets flowing into a central Iraq Pass vault."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s87_sensitive_geo_cyber_transfer.jpg",
            darken=0.54,
            tint=0.44,
            blur=3,
            scrims=(("top", 0.90, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("بيانات حساسة بتطبيق واحد", accent=CORAL, title_size=58)

        # RIGHT: Central Data Vault (clean uncircled architectural vault chassis + direct database-fill icon)
        vault_chassis = _mark_lint_ignore(
            RoundedRectangle(
                corner_radius=0.22,
                width=2.36,
                height=2.24,
                fill_color=C.SURFACE_DEEP,
                fill_opacity=0.94,
                stroke_color=CORAL,
                stroke_width=2.8,
            )
        )
        vault_rail = _mark_lint_ignore(
            Rectangle(
                width=2.36,
                height=0.11,
                fill_color=GOLD,
                fill_opacity=0.92,
                stroke_width=0,
            ).align_to(vault_chassis, UP)
        )
        vault_ic = _direct_icon("database-fill", CORAL, height=1.02, bg=C.SURFACE_DEEP)
        vault_leds = _mark_lint_ignore(
            VGroup(
                Dot(radius=0.065, color=TEAL),
                Dot(radius=0.065, color=SKY),
                Dot(radius=0.065, color=GOLD),
            ).arrange(RIGHT, buff=0.18)
        )
        vault_inner = Group(vault_ic, vault_leds).arrange(DOWN, buff=0.26)
        vault_inner.next_to(vault_rail, DOWN, buff=0.34)
        vault_core = Group(vault_chassis, vault_rail, vault_inner)

        count_num = _counter_num(3, num_decimal_places=0, size=62, color=CORAL)
        count_lbl = ar("مسارات", size=38, color=CREAM)
        vault_readout = rtl_row(count_num, count_lbl, buff=0.16, aligned_edge=DOWN)
        vault_sub = ar("بمكان واحد", size=38, color=C.TEXT_SOFT)
        vault_col = rtl_stack(vault_core, vault_readout, vault_sub, buff=0.16, aligned_edge=RIGHT)

        # CENTER: 3 Animated Pipeline Conduits with live glowing data packets
        pipe_colors = (TEAL, SKY, GOLD)
        pipes = VGroup()
        packets = VGroup()
        for col in pipe_colors:
            pipe = _mark_lint_ignore(
                Line(LEFT * 0.52, RIGHT * 0.52, color=col, stroke_width=4.0, stroke_opacity=0.78)
            )
            tip = _mark_lint_ignore(
                Arrow(LEFT * 0.16, RIGHT * 0.22, buff=0, color=col, stroke_width=4.0, max_tip_length_to_length_ratio=0.55)
            )
            tip.align_to(pipe, RIGHT)
            pkt = _mark_lint_ignore(Dot(pipe.get_center(), radius=0.09, color=CREAM))
            pkt.set_stroke(col, width=3.5)
            pipes.add(VGroup(pipe, tip))
            packets.add(pkt)
        pipes_stack = VGroup(*[VGroup(pipes[i], packets[i]) for i in range(3)]).arrange(DOWN, buff=0.82)

        # LEFT: 3 Source Data Nodes (crisp right-edge accent rules + single-line labels)
        streams = _editorial_list(
            [
                ("جغرافية — خرائط", TEAL),
                ("سيبرانية — حماية", SKY),
                ("مواطنين — سجلات", GOLD),
            ],
            max_width=5.58,
            size=38,
            item_buff=0.44,
        )

        body = rtl_row(vault_col, pipes_stack, streams, buff=0.22)
        g.place_in_body(body, header_mob=hdr, gap=0.38)
        cine(
            self,
            p,
            hdr,
            [(vault_col, "pop"), (pipes_stack, "create")] + [(r, "rise") for r in streams.rows],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        ChangeDecimalToValue(count_num, 3),
                        ShowPassingFlash(vault_rail.copy().set_color(CREAM), time_width=0.5),
                        LaggedStart(
                            *[MoveAlongPath(packets[i], pipes[i][0]) for i in range(3)],
                            lag_ratio=0.20,
                        ),
                    ],
                    1.20,
                    EASE.expressive,
                ),
                (
                    [
                        Indicate(vault_ic, scale_factor=1.14, color=GOLD),
                        Indicate(vault_leds, scale_factor=1.18, color=CREAM),
                        LaggedStart(
                            *[ShowPassingFlash(pipes[i][0].copy().set_color(CREAM), time_width=0.45) for i in range(3)],
                            lag_ratio=0.15,
                        ),
                    ],
                    1.00,
                    EASE.standard,
                ),
            ],
        )


class S88FearNotTransfer(ShotScene):
    """Large animated circular 0% security gauge with rotating radar sweep & lock indicator."""

    def construct(self):
        p = CH11_PLATES.plate(
            "datacenter.jpg",
            darken=0.40,
            tint=0.54,
            blur=3,
            scrims=(("top", 0.90, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("مو النقل… الحماية", accent=GOLD, title_size=62)

        # RIGHT: Clean 0% general-law protection gauge (no overlapping outer ring or stray wedge)
        law_gauge = speedometer_gauge(
            0.0,
            "قانون عام",
            value_text=DATA_CENTER_OUTAGE_TARGET_PCT,
            is_percent=False,
            radius=1.62,
            size="hero",
            color=CORAL,
            value_size=68,
            label_size=38,
        )

        # LEFT: Concrete security-status meters (sectoral partial vs general law 0%)
        sec_title = _editorial_line("ضوابط قطاعية", TEAL, max_width=5.75, size=SIZE.card_title, color=C.TEAL_LIGHT)
        sec_meter = _mini_meter(0.38, TEAL, width=5.40, height=0.16)
        sec_sub = fit_arabic_text("نظام التجارة فقط", max_width=5.75, size=SIZE.body, color=CREAM, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        pt1 = rtl_stack(sec_title, sec_meter, sec_sub, buff=0.14, aligned_edge=RIGHT)

        gen_title = _editorial_line("بلا قانون عام", CORAL, max_width=5.75, size=SIZE.card_title, color=CREAM)
        gen_meter = _mini_meter(0.04, CORAL, width=5.40, height=0.16)
        gen_sub = fit_arabic_text("ولا جهة رقابة مختصة", max_width=5.75, size=SIZE.body, color=CREAM, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        pt2 = rtl_stack(gen_title, gen_meter, gen_sub, buff=0.14, aligned_edge=RIGHT)

        left_stack = rtl_stack(pt1, pt2, buff=0.38, aligned_edge=RIGHT)
        divider = _v_divider(height=max(law_gauge.height, left_stack.height), color=GOLD, opacity=0.45)
        body = rtl_row(law_gauge, divider, left_stack, buff=0.44, aligned_edge=UP)
        g.place_in_body(body, header_mob=hdr, gap=0.38)
        cine(
            self,
            p,
            hdr,
            [(law_gauge, "pop"), (divider, "fade"), (pt1, "rise"), (pt2, "rise")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        Indicate(law_gauge.hub_outer, scale_factor=1.18, color=CORAL),
                        Indicate(sec_title.bar, scale_factor=1.18, color=TEAL),
                    ],
                    1.15,
                    EASE.standard,
                ),
                (
                    [
                        Indicate(law_gauge.needle, scale_factor=1.08, color=GOLD),
                        Indicate(gen_title.bar, scale_factor=1.18, color=CORAL),
                    ],
                    0.95,
                    EASE.expressive,
                ),
            ],
        )


class S89WhoSeesData(ShotScene):
    """Balanced atmospheric CCTV plate + focal surveillance eye-beam diagram on RIGHT & oversight questions on LEFT."""

    def construct(self):
        p = CH11_PLATES.plate(
            "cctv.jpg",
            darken=0.52,
            tint=0.44,
            blur=3.2,
            focus=(0.25, 0.50),
            scrims=(
                ("right", 0.90, 0.56),
                ("left", 0.88, 0.52),
                ("top", 0.88, 0.44),
                ("bottom", 0.90, 0.48),
            ),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("منو يحمي بياناتنا؟", accent=GOLD, title_size=58)

        # RIGHT (Primary): Focal Surveillance Eye-Beam Access Diagram inside crisp dark instrument frame
        eye_frame = RoundedRectangle(
            corner_radius=0.18,
            width=3.55,
            height=4.15,
            fill_color=C.SURFACE_DEEP,
            fill_opacity=0.88,
            stroke_color=CORAL,
            stroke_width=2.4,
        )
        eye_node = _direct_icon("eye-fill", CORAL, height=0.76, bg=C.SURFACE_DEEP)
        db_node = _direct_icon("database-fill", GOLD, height=0.76, bg=C.SURFACE_DEEP)
        beam_cone = Polygon(
            [0.0, 0.82, 0.0],
            [-1.02, -0.82, 0.0],
            [1.02, -0.82, 0.0],
            fill_color=CORAL,
            fill_opacity=0.22,
            stroke_color=CORAL,
            stroke_width=1.8,
            stroke_opacity=0.70,
        )
        scan_line = Line(UP * 0.76, DOWN * 0.76, color=GOLD, stroke_width=3.0)
        probe_dot = Dot(np.array([0.0, 0.0, 0.0]), radius=0.10, color=CREAM)
        probe_dot.set_stroke(CORAL, width=3.0)
        beam_mid = VGroup(beam_cone, scan_line, probe_dot)
        eye_core = Group(eye_node, beam_mid, db_node).arrange(DOWN, buff=0.16)
        eye_core.match_x(eye_frame).match_y(eye_frame)
        eye_diagram = Group(eye_frame, eye_core)

        # LEFT (Secondary): 3 sharp oversight questions with crisp right-edge accent rules
        q_list = _editorial_list(
            [
                ("منو يطّلع على البيانات؟", GOLD),
                ("ليش يطّلع عليها؟", SKY),
                ("منو يتحاسب إذا تسربت؟", CORAL),
            ],
            max_width=6.80,
            size=38,
            item_buff=0.52,
        )
        divider = _v_divider(height=max(eye_diagram.height, q_list.height), color=GOLD, opacity=0.50)
        body = rtl_row(eye_diagram, divider, q_list, buff=0.44, aligned_edge=UP)
        g.place_in_body(body, header_mob=hdr, gap=0.38)
        cine(
            self,
            p,
            hdr,
            [(eye_diagram, "grow"), (divider, "fade")] + [(r, "rise") for r in q_list.rows],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        MoveAlongPath(probe_dot, scan_line),
                        Indicate(eye_node, scale_factor=1.14, color=CORAL),
                    ],
                    1.10,
                    EASE.expressive,
                ),
                (
                    [
                        Indicate(db_node, scale_factor=1.12, color=GOLD),
                        Wiggle(beam_cone, scale_value=1.06, rotation_angle=0.04, n_wiggles=2),
                    ],
                    0.95,
                    EASE.standard,
                ),
            ],
        )


class S90OneRoofOneApp(ShotScene):
    """High-detail Iraq Pass smartphone digital-ID UI mockup with biometric scan, QR, chip & live data streams."""

    def construct(self):
        p = CH11_PLATES.plate(
            "ch08_10/s90_unified_hall_servers.jpg",
            darken=0.54,
            tint=0.44,
            focus=(0.50, 0.50),
            sat=0.95,
            scrims=(
                ("top", 0.90, 0.44),
                ("bottom", 0.92, 0.52),
                ("right", 0.78, 0.54),
            ),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("عراق باس: التطبيق الموحد", accent=TEAL, title_size=60)

        # RIGHT: Realistic tall (~9:19.5) Iraq Pass smartphone UI mockup (height/width = 2.04)
        phone = _build_tall_iraq_pass_phone(
            width=2.12,
            height=4.32,
            accent=TEAL,
            status_color=TEAL,
            title_text="عراق باس",
        )

        # CENTER: 3 animated stream feed connectors into the phone
        stream_colors = (TEAL, SKY, CORAL)
        conduits = VGroup()
        pkts = VGroup()
        for col in stream_colors:
            ln = _mark_lint_ignore(Line(LEFT * 0.36, RIGHT * 0.36, color=col, stroke_width=3.6, stroke_opacity=0.80))
            pk = _mark_lint_ignore(Dot(ln.get_center(), radius=0.085, color=CREAM))
            pk.set_stroke(col, width=3.0)
            conduits.add(ln)
            pkts.add(pk)
        feed_stack = VGroup(*[VGroup(conduits[i], pkts[i]) for i in range(3)]).arrange(DOWN, buff=0.92)

        # LEFT: 3 crisp single-line features with styled icons
        points = _editorial_list(
            [
                ("هوية رقمية موحدة", TEAL, "fingerprint"),
                ("بيانات جغرافية وسيبرانية", SKY, "database-fill"),
                ("تجميع يسبق القانون", CORAL, "shield-fill-exclamation"),
            ],
            max_width=7.15,
            size=38,
            item_buff=0.46,
        )
        body = rtl_row(phone, feed_stack, points, buff=0.18)
        g.place_in_body(body, header_mob=hdr, gap=0.32)
        cine(
            self,
            p,
            hdr,
            [(phone, "grow"), (feed_stack, "create")] + [(r, "rise") for r in points.rows],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        Rotate(phone.scan_arc, angle=math.pi * 1.25),
                        LaggedStart(*[MoveAlongPath(pkts[i], conduits[i]) for i in range(3)], lag_ratio=0.18),
                    ],
                    1.20,
                    EASE.expressive,
                ),
                (
                    [
                        Indicate(phone.verified, scale_factor=1.18, color=GOLD),
                        Rotate(phone.scan_arc, angle=math.pi * 0.75),
                    ],
                    0.90,
                    EASE.standard,
                ),
            ],
        )


class S91DraftOnly(ShotScene):
    """Animated realistic smartphone mockup on RIGHT vs empty unwritten legal statute book + missing shield on LEFT."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s91_privacy_law_draft_only.jpg",
            darken=0.45,
            tint=0.62,
            blur=3,
            focus=(0.45, 0.50),
            scrims=(("top", 0.92, 0.48), ("bottom", 0.92, 0.58)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("تطبيق موعود… قانون غائب", accent=CORAL, title_size=60)

        # RIGHT: Realistic tall (~9:19.5) Iraq Pass smartphone mockup (height/width = 2.00) + single-line label
        phone = _build_tall_iraq_pass_phone(
            width=1.96,
            height=3.92,
            accent=C.TEAL_LIGHT,
            status_color=TEAL,
            title_text="عراق باس",
            show_qr=False,
        )
        r_ttl = fit_arabic_text(
            "تطبيق موعود",
            max_width=3.80,
            size=SIZE.card_title,
            color=C.TEAL_LIGHT,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        right_col = rtl_stack(phone, r_ttl, buff=0.22, aligned_edge=RIGHT)

        # LEFT: Concrete empty/unwritten legal statute book + missing shield + crisp single-line facts
        book = _build_empty_statute_book(width=3.75, height=2.25, accent=CORAL)
        l_ttl = fit_arabic_text(
            "قانون غائب",
            max_width=5.10,
            size=SIZE.card_title,
            color=CREAM,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        l1 = _editorial_line("بلا قانون بيانات نافذ", CORAL, max_width=5.65, size=38)
        l2 = _editorial_line("بلا جهة رقابة مختصة", CORAL, max_width=5.65, size=38)
        left_col = rtl_stack(book, l_ttl, l1, l2, buff=0.20, aligned_edge=RIGHT)

        # CENTER: Clean contrast divider flush with top of both columns
        vs_div = _v_divider(height=max(right_col.height, left_col.height), color=CORAL, opacity=0.55)
        body = rtl_row(right_col, vs_div, left_col, buff=0.58, aligned_edge=UP)
        g.place_in_body(body, header_mob=hdr, gap=0.36)
        cine(
            self,
            p,
            hdr,
            [(right_col, "grow"), (vs_div, "fade"), (left_col, "rise")],
            fg_motion=[
                ("orbit", phone.scan_arc, {"rate": 0.65}),
                ("float", book.missing_shield, {"amp": 0.035, "freq": 1.6}),
            ],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        Rotate(phone.scan_arc, angle=math.pi),
                        Wiggle(book.missing_shield, scale_value=1.14, rotation_angle=0.08, n_wiggles=3),
                    ],
                    1.15,
                    EASE.expressive,
                ),
            ],
        )
        play_rehook_beat(self, cue_key="s91.no_law")


class S92NoDate(ShotScene):
    """Large animated 0% legislation gauge on RIGHT + live stalled progress track & calendar indicator on LEFT."""

    def construct(self):
        p = CH11_PLATES.plate(
            "calendar.jpg",
            darken=0.36,
            tint=0.52,
            blur=8,
            focus=(0.50, 0.45),
            scrims=(("top", 0.92, 0.46), ("bottom", 0.94, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("شوكت تبدي الحماية؟", accent=CORAL, title_size=62)

        deadline_gauge = speedometer_gauge(
            0.0,
            "الإقرار الآن",
            value_text=DATA_CENTER_OUTAGE_TARGET_PCT,
            is_percent=False,
            radius=1.68,
            size="hero",
            color=CORAL,
            value_size=70,
            label_size=38,
        )
        deadline_gauge.value_mob.set_color(CREAM)

        zero_num = bignum("0", size=84, color=CREAM, bg=C.BG)
        zero_unit = ar("موعد معلن", size=38, color=CREAM)
        readout_top = rtl_row(zero_num, zero_unit, buff=0.20, aligned_edge=DOWN)
        readout_sub = ar("بلا جدول ملزم", size=38, color=CREAM)
        law_bar = progress_bar_rtl(
            "تقدم التشريع",
            0.0,
            value_text="0%",
            is_percent=True,
            color=CORAL,
            width=5.80,
            height=0.26,
            label_size=38,
        )
        if getattr(law_bar, "value_mob", None) is not None:
            law_bar.value_mob.set_color(CREAM)
        stall_dot = _mark_lint_ignore(Dot(law_bar.track.get_right(), radius=0.11, color=CORAL))
        stall_dot.set_stroke(CREAM, width=2.4)
        left_col = rtl_stack(readout_top, readout_sub, Group(law_bar, stall_dot), buff=0.28, aligned_edge=RIGHT)
        divider = _v_divider(height=max(deadline_gauge.height, left_col.height), color=CORAL, opacity=0.45)
        body = rtl_row(deadline_gauge, divider, left_col, buff=0.40, aligned_edge=UP)
        g.place_in_body(body, header_mob=hdr, gap=0.36)
        cine(
            self,
            p,
            hdr,
            [(deadline_gauge, "grow"), (divider, "fade"), (readout_top, "pop"), (readout_sub, "rise"), (law_bar, "rise")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        animate_speedometer_gauge(deadline_gauge, 12.0, start_value=0.0, run_time=0.55),
                        Indicate(zero_num, scale_factor=1.14, color=CORAL),
                    ],
                    0.55,
                    EASE.enter,
                ),
                (
                    [
                        animate_speedometer_gauge(deadline_gauge, 0.0, start_value=12.0, run_time=0.65),
                        Indicate(stall_dot, scale_factor=1.35, color=GOLD),
                    ],
                    0.65,
                    EASE.expressive,
                ),
            ],
        )


class S92bDataGovernance(ShotScene):
    """Commanding 2:3 portrait of Ali al-Zaidi on RIGHT + animated governance framework diagram & date seal on LEFT."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s92b_data_governance_controls.jpg",
            darken=0.42,
            tint=0.48,
            focus=(0.50, 0.55),
            zoom=1.12,
            sat=1.05,
            scrims=(("top", 0.92, 0.44), ("bottom", 0.94, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("اللجنة العليا لحوكمة البيانات", accent=GOLD, title_size=SIZE.headline)

        # RIGHT: Large 2:3 portrait of Ali al-Zaidi (height=4.40, width=2.933)
        chair_portrait = framed_portrait_clean(
            "علي الزيدي.png",
            width=2.933,
            height=4.40,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.22),
        )
        chair_caption = ar("علي الزيدي", size=SIZE.body, color=C.GOLD_LIGHT)
        chair = Group(chair_portrait, chair_caption).arrange(DOWN, buff=0.06)

        # LEFT: Official Date Header + Clean Geometric 3-Node Governance Flow + Crisp Editorial Lines
        date_seal = _editorial_line("17 كانون الأول 2026", GOLD, max_width=6.35, size=SIZE.card_title, color=C.GOLD_LIGHT)

        def _gov_node(col: str) -> VGroup:
            return _mark_lint_ignore(
                VGroup(
                    Circle(radius=0.22, fill_color=C.SURFACE_DEEP, fill_opacity=0.95, stroke_color=col, stroke_width=2.6),
                    Dot(radius=0.09, color=col),
                )
            )

        n1 = _gov_node(GOLD)
        n2 = _gov_node(SKY)
        n3 = _gov_node(CORAL)
        l12 = _mark_lint_ignore(Line(LEFT * 0.90, RIGHT * 0.90, color=GOLD, stroke_width=3.0))
        l23 = _mark_lint_ignore(DashedLine(LEFT * 0.90, RIGHT * 0.90, color=CORAL, stroke_width=3.0, dash_length=0.14))
        gov_pkt = _mark_lint_ignore(Dot(l12.get_center(), radius=0.08, color=CREAM))
        gov_pkt.set_stroke(GOLD, width=2.5)
        gov_diagram = rtl_row(n1, VGroup(l12, gov_pkt), n2, l23, n3, buff=0.12)

        pt1 = _editorial_line("إطار بلا قانون عام", CORAL, max_width=6.35, size=38)
        pt2 = _editorial_line("هل قراراتها ملزمة؟", SKY, max_width=6.35, size=38)
        left_col = rtl_stack(date_seal, gov_diagram, pt1, pt2, buff=0.28, aligned_edge=RIGHT)
        divider = _v_divider(height=left_col.height, color=GOLD, opacity=0.45)
        left_block = rtl_row(divider, left_col, buff=0.34, aligned_edge=UP)

        g.speaker_split(chair, left_block, buff=0.34, header_mob=hdr, gap=0.14)
        left_block.align_to(chair_portrait, UP)
        cine(
            self,
            p,
            hdr,
            [(chair_portrait, "grow"), (chair_caption, "rise"), (divider, "fade"), (date_seal, "pop"), (gov_diagram, "create"), (pt1, "rise"), (pt2, "rise")],
            fg_motion=[
                ("float", gov_diagram, {"amp": 0.03, "freq": 1.6}),
                ("pulse", n3[0], {"base_op": 0.78, "amp": 0.20, "freq": 2.2}),
            ],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        MoveAlongPath(gov_pkt, l12),
                        Indicate(date_seal.bar, scale_factor=1.18, color=GOLD),
                    ],
                    1.00,
                    EASE.expressive,
                ),
                (
                    [
                        Wiggle(n3, scale_value=1.12, rotation_angle=0.06, n_wiggles=3),
                        ShowPassingFlash(l12.copy().set_color(CREAM), time_width=0.45),
                    ],
                    0.90,
                    EASE.standard,
                ),
            ],
        )
