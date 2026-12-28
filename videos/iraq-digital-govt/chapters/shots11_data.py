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
    AnnularSector,
    Arc,
    Arrow,
    Circle,
    DashedLine,
    DecimalNumber,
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
    Text,
    UpdateFromAlphaFunc,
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
from components.badges import bignum, fit_arabic_text, icon_badge
from components.charts import animate_speedometer_gauge, speedometer_gauge
from components.shot_helpers import _hdr_kw, play_rehook_beat as _play_rehook_beat
from components.tokens import C, EASE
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
# Shared Documentary Visual Helpers & Live Animation Primitives (Ch11–Ch14)
# ---------------------------------------------------------------------------

def _mark_lint_ignore(mob):
    """Mark decorative geometric layers so FrameLinter skips intentional visual frames/arcs."""
    for child in mob.get_family():
        child.lint_ignore = True
    return mob


def _v_divider(height: float = 3.4, color: str = C.BORDER, opacity: float = 0.50) -> Line:
    return _mark_lint_ignore(
        Line(
            UP * (height / 2.0),
            DOWN * (height / 2.0),
            color=color,
            stroke_width=2.0,
            stroke_opacity=opacity,
        )
    )


def _h_divider(width: float = 10.8, color: str = C.BORDER, opacity: float = 0.45) -> Line:
    return _mark_lint_ignore(
        Line(
            LEFT * (width / 2.0),
            RIGHT * (width / 2.0),
            color=color,
            stroke_width=2.0,
            stroke_opacity=opacity,
        )
    )


def _accent_rule(width: float = 1.6, color: str = GOLD) -> Rectangle:
    return _mark_lint_ignore(
        Rectangle(
            width=width,
            height=0.06,
            fill_color=color,
            fill_opacity=0.95,
            stroke_width=0,
        )
    )


def _bottom_strip(text: str, accent: str, *, width: float = 10.8, size: int = 38) -> Group:
    rule = _h_divider(width=width, color=accent, opacity=0.45)
    bar = _mark_lint_ignore(
        Rectangle(width=0.08, height=0.46, fill_color=accent, fill_opacity=0.95, stroke_width=0)
    )
    txt = fit_arabic_text(
        text,
        max_width=width - 0.35,
        size=size,
        color=accent,
        bg=C.BG,
        max_lines=1,
        aligned_edge=RIGHT,
        strict_single_line=True,
    )
    row = rtl_row(bar, txt, buff=0.20)
    return rtl_stack(rule, row, buff=0.18, aligned_edge=RIGHT)


def _editorial_line(
    text: str,
    accent: str,
    *,
    max_width: float = 6.2,
    size: int = 38,
    color: str = CREAM,
    bar_height: float = 0.48,
    icon_name: str | None = None,
) -> Group:
    """Single-line RTL editorial row with a styled icon badge or slim right accent bar."""
    if icon_name:
        marker = icon_badge(
            icon_name,
            accent,
            size=max(0.50, bar_height + 0.06),
            shape="rounded",
            fill=C.SURFACE_DEEP,
            bg=C.BG,
            stroke_width=2.0,
        )
        txt_w = max(2.0, max_width - float(marker.width) - 0.24)
    else:
        marker = _mark_lint_ignore(
            Rectangle(
                width=0.075,
                height=bar_height,
                fill_color=accent,
                fill_opacity=0.96,
                stroke_width=0,
            )
        )
        txt_w = max(2.0, max_width - 0.30)
    txt = fit_arabic_text(
        text,
        max_width=txt_w,
        size=size,
        color=color,
        bg=C.BG,
        max_lines=1,
        aligned_edge=RIGHT,
        strict_single_line=True,
    )
    row = rtl_row(marker, txt, buff=0.20)
    row.bar = marker
    row.text_mob = txt
    return row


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


def _mini_meter(
    fraction: float,
    accent: str,
    *,
    width: float = 2.6,
    height: float = 0.14,
) -> VGroup:
    """Compact horizontal RTL fill meter with track, glowing fill, and terminal dot."""
    frac = max(0.04, min(1.0, float(fraction)))
    track = RoundedRectangle(
        corner_radius=height / 2.0,
        width=width,
        height=height,
        fill_color=C.SURFACE_ELEVATED,
        fill_opacity=0.92,
        stroke_color=C.BORDER,
        stroke_width=1.4,
    )
    fill_w = max(height, width * frac)
    fill = RoundedRectangle(
        corner_radius=height / 2.0,
        width=fill_w,
        height=height,
        fill_color=accent,
        fill_opacity=0.96,
        stroke_width=0,
    )
    fill.align_to(track, RIGHT)
    dot = Dot(fill.get_left(), radius=height * 0.62, color=CREAM)
    dot.set_stroke(accent, width=2.5)
    meter = _mark_lint_ignore(VGroup(track, fill, dot))
    meter.track = track
    meter.fill = fill
    meter.dot = dot
    meter.target_fraction = frac
    return meter


def _counter_num(
    value: float,
    *,
    num_decimal_places: int = 0,
    size: int = 62,
    color: str = GOLD,
) -> DecimalNumber:
    """LaTeX-free DecimalNumber backed by Pango `Text` for live animated counters."""
    dn = DecimalNumber(
        value,
        num_decimal_places=num_decimal_places,
        font_size=size,
        color=color,
        mob_class=Text,
    )
    dn._final_value = value
    return dn


def _play_live_beats(scene, plate_mob, beats):
    """Play multi-layered continuous Manim animations when `scene.animate_mode` is True.

    `beats` may be a zero-arg callable returning `list[tuple[list, float, object]]`
    (so animation factories like `animate_speedometer_gauge` never mutate static-frame
    mobjects when `animate_mode=False`) or a prebuilt list.
    """
    if not getattr(scene, "animate_mode", False):
        return
    resolved = beats() if callable(beats) else beats
    for anims, rt, rf in resolved:
        valid = [a for a in anims if a is not None]
        if not valid:
            continue
        if plate_mob is not None:
            valid.append(plate_mob.animate.scale(1.0 + 0.006 * max(0.3, float(rt))))
        scene.play(*valid, run_time=float(rt), rate_func=rf)


def _animate_bar_chart_growth(chart, *, run_time: float = 1.15) -> LaggedStart:
    """Return a LaggedStart animation growing every 3D RTL bar fill from right to left."""
    anims = []
    for row in getattr(chart, "rows", ()):
        fill = getattr(row, "fill", None)
        if fill is None:
            continue
        target_w = max(float(fill.width), 0.04)
        right_edge = fill.get_right().copy()

        def _grow_bar(mob, alpha, _tw=target_w, _re=right_edge):
            w = max(0.04, _tw * max(0.02, float(alpha)))
            mob.stretch_to_fit_width(w)
            mob.align_to(_re, RIGHT)

        anims.append(UpdateFromAlphaFunc(fill, _grow_bar, run_time=run_time, rate_func=EASE.expressive))
    return LaggedStart(*anims, lag_ratio=0.16)


def _build_iraq_pass_phone(
    *,
    width: float = 2.98,
    height: float = 4.10,
    accent: str = TEAL,
    status_color: str = TEAL,
    title_text: str = "عراق باس",
    sub_text: str = "هوية رقمية",
    show_qr: bool = True,
) -> Group:
    """High-detail Iraq Pass smartphone digital-ID UI mockup with biometric scan ring,
    gold smart chip, QR matrix, live status bars, and speaker notch."""
    bezel = RoundedRectangle(
        corner_radius=0.34,
        width=width,
        height=height,
        fill_color=C.SURFACE_DEEP,
        fill_opacity=0.98,
        stroke_color=accent,
        stroke_width=3.6,
    )
    screen = RoundedRectangle(
        corner_radius=0.24,
        width=width - 0.24,
        height=height - 0.28,
        fill_color=C.BG_DEEP,
        fill_opacity=0.98,
        stroke_color=C.BORDER,
        stroke_width=1.4,
    )
    notch = RoundedRectangle(
        corner_radius=0.06,
        width=width * 0.34,
        height=0.11,
        fill_color=C.SURFACE_DEEP,
        fill_opacity=1.0,
        stroke_color=C.BORDER,
        stroke_width=1.0,
    )
    notch.align_to(screen, UP)

    # Top status dots + smart chip
    chip = RoundedRectangle(
        corner_radius=0.06,
        width=0.46,
        height=0.32,
        fill_color=GOLD,
        fill_opacity=0.92,
        stroke_color=CREAM,
        stroke_width=1.4,
    )
    chip_h = Line(LEFT * 0.18, RIGHT * 0.18, color=C.BG_DEEP, stroke_width=1.6)
    chip_v = Line(UP * 0.12, DOWN * 0.12, color=C.BG_DEEP, stroke_width=1.6)
    chip_grp = VGroup(chip, chip_h, chip_v)

    verified = icon_badge("patch-check-fill", status_color, size=0.42, shape="circle", stroke_width=1.8)
    compact = (not show_qr) or (height < 3.80)
    top_bar = rtl_row(chip_grp, verified, buff=0.58)
    top_bar.next_to(notch, DOWN, buff=0.12 if compact else 0.16)

    # Biometric scan ring + fingerprint icon
    ring_r = 0.40 if compact else 0.52
    outer_ring = Circle(radius=ring_r, color=accent, stroke_width=2.6, stroke_opacity=0.55)
    scan_arc = Arc(radius=ring_r, start_angle=0.3, angle=2.2, color=GOLD, stroke_width=4.2)
    bio_ic = icon_badge(
        "fingerprint",
        accent,
        size=0.56 if compact else 0.72,
        shape="circle",
        fill=C.SURFACE,
        stroke_width=2.0,
    )
    bio_ring = Group(outer_ring, scan_arc, bio_ic)
    bio_ring.next_to(top_bar, DOWN, buff=0.10 if compact else 0.16)

    # Title & subtitle inside screen
    ttl = fit_arabic_text(
        title_text,
        max_width=max(2.58, width - 0.34),
        size=38,
        color=accent,
        bg=C.BG_DEEP,
        max_lines=1,
        aligned_edge=RIGHT,
        strict_single_line=True,
    )
    ttl.next_to(bio_ring, DOWN, buff=0.10 if compact else 0.14)

    # Mini QR grid + live telemetry bars at bottom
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
                    width=0.12,
                    height=0.12,
                    fill_color=CREAM if val else C.SURFACE_ELEVATED,
                    fill_opacity=0.95 if val else 0.40,
                    stroke_width=0,
                )
            )
    qr_cells.arrange_in_grid(rows=4, cols=4, buff=0.03)
    qr_frame = RoundedRectangle(
        corner_radius=0.06,
        width=qr_cells.width + 0.14,
        height=qr_cells.height + 0.14,
        fill_color=C.SURFACE,
        fill_opacity=0.90,
        stroke_color=accent,
        stroke_width=1.6,
    )
    qr_grp = VGroup(qr_frame, qr_cells) if show_qr else VGroup()

    bar1 = _mini_meter(0.86, accent, width=1.18, height=0.10)
    bar2 = _mini_meter(0.62, GOLD, width=1.18, height=0.10)
    bar3 = _mini_meter(0.45, SKY, width=1.18, height=0.10)
    bars = VGroup(bar1, bar2, bar3).arrange(DOWN, buff=0.08 if compact else 0.12, aligned_edge=RIGHT)

    bottom_ui = rtl_row(qr_grp, bars, buff=0.18) if show_qr else bars
    bottom_ui.next_to(ttl, DOWN, buff=0.12 if compact else 0.18)

    # Home indicator pill at very bottom
    home_bar = RoundedRectangle(
        corner_radius=0.03,
        width=width * 0.36,
        height=0.06,
        fill_color=C.BORDER,
        fill_opacity=0.85,
        stroke_width=0,
    )
    home_bar.next_to(bottom_ui, DOWN, buff=0.12 if compact else 0.18)

    _mark_lint_ignore(bezel)
    _mark_lint_ignore(screen)
    _mark_lint_ignore(notch)
    _mark_lint_ignore(chip_grp)
    _mark_lint_ignore(outer_ring)
    _mark_lint_ignore(scan_arc)
    _mark_lint_ignore(qr_grp)
    _mark_lint_ignore(home_bar)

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

    # Missing shield emblem on left page
    missing_shield = icon_badge("shield-slash-fill", accent, size=0.92, shape="circle", fill=C.BG_DEEP, stroke_width=2.6)
    missing_shield.next_to(spine, LEFT, buff=0.28)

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

        # RIGHT: Central Data Vault (concentric security rings + vault icon + live counter)
        vault_outer = _mark_lint_ignore(
            Circle(radius=1.22, fill_color=C.SURFACE_DEEP, fill_opacity=0.92, stroke_color=CORAL, stroke_width=3.2)
        )
        vault_dash = _mark_lint_ignore(
            Arc(radius=1.38, start_angle=0.2, angle=4.6, color=GOLD, stroke_width=3.2)
        )
        vault_ic = icon_badge("database-fill", CORAL, size=0.96, shape="circle", fill=C.BG_DEEP, stroke_width=2.4)
        vault_core = Group(vault_outer, vault_dash, vault_ic)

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

        # LEFT: 3 Source Data Nodes (Icon badge + crisp single-line label)
        streams = _editorial_list(
            [
                ("جغرافية — خرائط", TEAL, "geo-alt-fill"),
                ("سيبرانية — حماية", SKY, "shield-lock-fill"),
                ("مواطنين — سجلات", GOLD, "people-fill"),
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
                        Rotate(vault_dash, angle=math.pi * 0.75),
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
                        Rotate(vault_dash, angle=math.pi * 0.5),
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

    RETIRED_LEGACY_PLATES = ("padlock.jpg",)

    def construct(self):
        p = CH11_PLATES.plate(
            "datacenter.jpg",
            darken=0.58,
            tint=0.44,
            blur=3,
            scrims=(("top", 0.90, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("مو النقل… الحماية", accent=GOLD, title_size=62)

        # RIGHT: Large 0% gauge + rotating radar sweep sector + lock indicator badge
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
        radar_ring = _mark_lint_ignore(
            Circle(radius=1.74, color=GOLD, stroke_width=2.0, stroke_opacity=0.40)
        )
        radar_sweep = _mark_lint_ignore(
            AnnularSector(
                inner_radius=0.52,
                outer_radius=1.70,
                angle=math.radians(48),
                start_angle=math.radians(65),
                fill_color=CORAL,
                fill_opacity=0.22,
                stroke_width=0,
            )
        )
        radar_ring.align_to(law_gauge.track, UP)
        radar_sweep.align_to(law_gauge.track, UP)
        lock_ic = icon_badge("unlock-fill", CORAL, size=0.62, shape="circle", fill=C.SURFACE_DEEP, stroke_width=2.2)
        lock_ic.next_to(law_gauge.track, UP, buff=-0.26)
        gauge_rig = Group(radar_ring, radar_sweep, law_gauge, lock_ic)

        divider = _v_divider(height=3.5, color=GOLD, opacity=0.45)

        # LEFT: Concrete security-status meters (sectoral partial vs general law 0%)
        sec_title = _editorial_line("ضوابط قطاعية", TEAL, max_width=5.75, size=38, color=TEAL, icon_name="shield-fill-check")
        sec_meter = _mini_meter(0.38, TEAL, width=5.40, height=0.16)
        sec_sub = fit_arabic_text("نظام التجارة فقط", max_width=5.75, size=38, color=CREAM, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        pt1 = rtl_stack(sec_title, sec_meter, sec_sub, buff=0.14, aligned_edge=RIGHT)

        gen_title = _editorial_line("بلا قانون عام", CORAL, max_width=5.75, size=38, color=CORAL, icon_name="shield-fill-exclamation")
        gen_meter = _mini_meter(0.04, CORAL, width=5.40, height=0.16)
        gen_sub = fit_arabic_text("ولا جهة رقابة مختصة", max_width=5.75, size=38, color=CREAM, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        pt2 = rtl_stack(gen_title, gen_meter, gen_sub, buff=0.14, aligned_edge=RIGHT)

        left_stack = rtl_stack(pt1, pt2, buff=0.38, aligned_edge=RIGHT)
        body = rtl_row(gauge_rig, divider, left_stack, buff=0.38)
        g.place_in_body(body, header_mob=hdr, gap=0.38)
        cine(
            self,
            p,
            hdr,
            [(gauge_rig, "pop"), (divider, "fade"), (pt1, "rise"), (pt2, "rise")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        Rotate(radar_sweep, angle=-math.pi * 0.9, about_point=law_gauge.hub_outer.get_center()),
                        Wiggle(lock_ic, scale_value=1.12, rotation_angle=0.06, n_wiggles=3),
                    ],
                    1.20,
                    EASE.standard,
                ),
                (
                    [
                        Rotate(radar_sweep, angle=-math.pi * 0.7, about_point=law_gauge.hub_outer.get_center()),
                        Indicate(gen_title.bar, scale_factor=1.18, color=CORAL),
                    ],
                    0.95,
                    EASE.expressive,
                ),
            ],
        )


class S89WhoSeesData(ShotScene):
    """Atmospheric CCTV left bleed + animated surveillance eye-beam data-access diagram."""

    def construct(self):
        p = CH11_PLATES.bleed(
            "cctv.jpg",
            side="left",
            frac=0.44,
            darken=0.50,
            tint=0.40,
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("منو يحمي بياناتنا؟", accent=GOLD, title_size=62)

        # LEFT-OF-CENTER: Animated Surveillance Eye-Beam Access Diagram
        eye_node = icon_badge("eye-fill", CORAL, size=0.88, shape="circle", fill=C.SURFACE_DEEP, stroke_width=2.6)
        db_node = icon_badge("database-fill", GOLD, size=0.88, shape="rounded", fill=C.SURFACE_DEEP, stroke_width=2.6)
        beam_cone = _mark_lint_ignore(
            Polygon(
                [0.0, 0.78, 0.0],
                [-0.95, -0.78, 0.0],
                [0.95, -0.78, 0.0],
                fill_color=CORAL,
                fill_opacity=0.22,
                stroke_color=CORAL,
                stroke_width=1.8,
                stroke_opacity=0.65,
            )
        )
        scan_line = _mark_lint_ignore(Line(UP * 0.72, DOWN * 0.72, color=GOLD, stroke_width=2.8))
        probe_dot = _mark_lint_ignore(Dot(np.array([0.0, 0.0, 0.0]), radius=0.10, color=CREAM))
        probe_dot.set_stroke(CORAL, width=3.0)
        beam_mid = VGroup(beam_cone, scan_line, probe_dot)
        eye_diagram = Group(eye_node, beam_mid, db_node).arrange(DOWN, buff=0.06)

        # RIGHT: 3 sharp oversight questions with styled icon badges
        q_list = _editorial_list(
            [
                ("منو يطّلع على البيانات؟", GOLD, "eye-fill"),
                ("ليش يطّلع عليها؟", SKY, "search"),
                ("منو يتحاسب إذا تسربت؟", CORAL, "shield-fill-exclamation"),
            ],
            max_width=7.10,
            size=38,
            item_buff=0.48,
        )
        divider = _v_divider(height=3.5, color=GOLD, opacity=0.45)
        body = rtl_row(q_list, divider, eye_diagram, buff=0.38)
        g.place_in_body(body, header_mob=hdr, gap=0.42)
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

        # RIGHT: Custom high-detail Iraq Pass smartphone UI mockup
        phone = _build_iraq_pass_phone(
            width=3.05,
            height=4.18,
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
            darken=0.44,
            tint=0.44,
            blur=3,
            focus=(0.45, 0.50),
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("تطبيق موعود… قانون غائب", accent=CORAL, title_size=60)

        # RIGHT: Concrete Iraq Pass smartphone mockup + crisp single-line label
        phone = _build_iraq_pass_phone(
            width=2.92,
            height=3.45,
            accent=TEAL,
            status_color=TEAL,
            title_text="عراق باس",
            show_qr=False,
        )
        r_ttl = fit_arabic_text(
            "تطبيق موعود",
            max_width=4.20,
            size=38,
            color=TEAL,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        right_col = rtl_stack(phone, r_ttl, buff=0.16, aligned_edge=RIGHT)

        # CENTER: Gap / conflict divider with alert icon
        vs_ic = icon_badge("exclamation-triangle-fill", CORAL, size=0.68, shape="circle", fill=C.SURFACE_DEEP, stroke_width=2.4)

        # LEFT: Concrete empty/unwritten legal statute book + missing shield + single-line facts
        book = _build_empty_statute_book(width=3.55, height=2.20, accent=CORAL)
        l_ttl = fit_arabic_text(
            "قانون غائب",
            max_width=5.45,
            size=38,
            color=CORAL,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        l1 = _editorial_line("بلا قانون بيانات نافذ", CORAL, max_width=5.65, size=38)
        l2 = _editorial_line("بلا جهة رقابة مختصة", CORAL, max_width=5.65, size=38)
        left_col = rtl_stack(book, l_ttl, l1, l2, buff=0.14, aligned_edge=RIGHT)

        body = rtl_row(right_col, vs_ic, left_col, buff=0.26)
        g.place_in_body(body, header_mob=hdr, gap=0.34)
        cine(
            self,
            p,
            hdr,
            [(right_col, "grow"), (vs_ic, "pop"), (left_col, "rise")],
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
            darken=0.52,
            tint=0.42,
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
        divider = _v_divider(height=3.5, color=CORAL, opacity=0.45)

        cal_ic = icon_badge("calendar-event-fill", CORAL, size=0.78, shape="rounded", fill=C.SURFACE_DEEP, stroke_width=2.2)
        zero_num = bignum("0", size=84, color=CORAL, bg=C.BG)
        zero_unit = ar("موعد معلن", size=38, color=CREAM)
        readout_top = rtl_row(cal_ic, zero_num, zero_unit, buff=0.20)
        readout_sub = ar("بلا جدول ملزم", size=38, color=C.TEXT_SOFT)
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
        stall_dot = _mark_lint_ignore(Dot(law_bar.track.get_right(), radius=0.11, color=CORAL))
        stall_dot.set_stroke(CREAM, width=2.4)
        left_col = rtl_stack(readout_top, readout_sub, Group(law_bar, stall_dot), buff=0.28, aligned_edge=RIGHT)
        body = rtl_row(deadline_gauge, divider, left_col, buff=0.40)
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
                        Indicate(cal_ic, scale_factor=1.14, color=CORAL),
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
            darken=0.54,
            tint=0.44,
            focus=(0.50, 0.55),
            zoom=1.12,
            sat=1.05,
            scrims=(("top", 0.92, 0.44), ("bottom", 0.94, 0.54)),
            z_index=-10,
        )
        g = rtl_grid(bottom_floor=-2.79)
        hdr = g.header_zone("اللجنة العليا لحوكمة البيانات", accent=GOLD, title_size=58)

        # RIGHT: Large 2:3 portrait of Ali al-Zaidi (height=4.40, width=2.933)
        chair_portrait = framed_portrait_clean(
            "علي الزيدي.png",
            width=2.933,
            height=4.40,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.22),
        )
        chair_caption = ar("علي الزيدي", size=38, color=GOLD)
        chair = Group(chair_portrait, chair_caption).arrange(DOWN, buff=0.04)

        divider = _v_divider(height=3.6, color=GOLD, opacity=0.45)

        # LEFT: Official Date Seal + Animated Governance Node Framework (3 linked nodes)
        seal_ic = icon_badge("award-fill", GOLD, size=0.58, shape="circle", fill=C.SURFACE_DEEP, stroke_width=2.2)
        seal_txt = fit_arabic_text(
            "17 كانون الأول 2026",
            max_width=5.55,
            size=38,
            color=GOLD,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        date_seal = rtl_row(seal_ic, seal_txt, buff=0.18)

        # Governance node diagram: 3 connected committee nodes
        n1 = icon_badge("building-fill", GOLD, size=0.64, shape="rounded", fill=C.SURFACE_DEEP, stroke_width=2.2)
        n2 = icon_badge("diagram-3-fill", SKY, size=0.64, shape="rounded", fill=C.SURFACE_DEEP, stroke_width=2.2)
        n3 = icon_badge("shield-fill-exclamation", CORAL, size=0.64, shape="rounded", fill=C.SURFACE_DEEP, stroke_width=2.2)
        l12 = _mark_lint_ignore(Line(LEFT * 0.68, RIGHT * 0.68, color=GOLD, stroke_width=3.0))
        l23 = _mark_lint_ignore(DashedLine(LEFT * 0.68, RIGHT * 0.68, color=CORAL, stroke_width=3.0, dash_length=0.14))
        gov_pkt = _mark_lint_ignore(Dot(l12.get_center(), radius=0.08, color=CREAM))
        gov_pkt.set_stroke(GOLD, width=2.5)
        gov_diagram = rtl_row(n1, VGroup(l12, gov_pkt), n2, l23, n3, buff=0.12)

        pt1 = _editorial_line("إطار بلا قانون عام", CORAL, max_width=6.35, size=38, icon_name="file-earmark-lock2-fill")
        pt2 = _editorial_line("هل قراراتها ملزمة؟", SKY, max_width=6.35, size=38, icon_name="exclamation-triangle-fill")
        left_col = rtl_stack(date_seal, gov_diagram, pt1, pt2, buff=0.26, aligned_edge=RIGHT)
        left_block = rtl_row(divider, left_col, buff=0.34)

        g.speaker_split(chair, left_block, buff=0.34, header_mob=hdr, gap=0.14)
        cine(
            self,
            p,
            hdr,
            [(chair_portrait, "grow"), (chair_caption, "rise"), (divider, "fade"), (date_seal, "pop"), (gov_diagram, "create"), (pt1, "rise"), (pt2, "rise")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        MoveAlongPath(gov_pkt, l12),
                        Indicate(seal_ic, scale_factor=1.18, color=GOLD),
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
