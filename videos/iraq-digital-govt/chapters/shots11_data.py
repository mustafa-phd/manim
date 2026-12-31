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

from episode_facts import (
    DATA_CENTER_OUTAGE_TARGET_PCT,
    DATA_GOVERNANCE_COMMITTEE_AR,
    DATA_GOVERNANCE_FRAMEWORK_AR,
)
from manim import (
    DOWN,
    LEFT,
    ORIGIN,
    RIGHT,
    UP,
    Arrow,
    DashedLine,
    Dot,
    Group,
    Indicate,
    LaggedStart,
    MoveAlongPath,
    ShowPassingFlash,
    VGroup,
    Wiggle,
)
from manim.animation.numbers import ChangeDecimalToValue

from chapters._helpers import (
    CH11_PLATES,
    ar_title,
    cine_linear_hud as cine,
    framed_portrait_clean,
    iraq_pass_phone as _build_iraq_pass_phone,
    progress_bar_rtl,
    rtl_grid,
    rtl_row,
    rtl_stack,
)
from components import ShotScene
from components.arabic import ar_body_line
from components.badges import bignum, fit_arabic_text
from components.cards import (
    editorial_line as _editorial_line,
    editorial_list as _editorial_list,
    layout_portrait_shot,
)
from components.layout import (
    centered_stack as _centered_stack,
    counter_num as _counter_num,
    divider as _divider,
    mark_lint_ignore as _mark_lint_ignore,
    split_columns,
)
from components.shot_helpers import (
    _hdr_kw,
    attach_fg_flow_packets,
    play_rehook_beat as _play_rehook_beat,
)
from components.three_d import (
    cabinet_3d,
    cylinder_3d,
    dossier_3d,
    pedestal_3d,
    plinth_3d,
    radial_gauge_3d,
)
from components.tokens import C, EASE, SIZE, ui_color
from components.badges import CORAL, GOLD, SKY, TEAL

CREAM = C.CREAM
glow = CH11_PLATES.glow_mob


def _geo_db_stack(color: str, *, height: float = 0.56) -> VGroup:
    """Clean geometric 3-tier database stack glyph."""
    from manim import Ellipse, RoundedRectangle
    col = ui_color(color, C.SURFACE_ELEVATED)
    tiers = VGroup()
    for _ in range(3):
        body = RoundedRectangle(corner_radius=0.05, width=0.52, height=0.14, fill_opacity=0.0, stroke_color=col, stroke_width=2.4)
        cap = Ellipse(width=0.52, height=0.08, color=col, fill_color=col, fill_opacity=0.92, stroke_width=0).move_to(body.get_top())
        tiers.add(VGroup(body, cap))
    tiers.arrange(DOWN, buff=0.05)
    tiers.scale_to_fit_height(height)
    return tiers


def _geo_oversight_eye(color: str, *, height: float = 0.54) -> VGroup:
    """Clean geometric oversight eye glyph."""
    import math
    from manim import Arc, Circle
    col = ui_color(color, C.SURFACE_ELEVATED)
    upper = Arc(radius=0.44, start_angle=math.pi / 4, angle=math.pi / 2, color=col, stroke_width=3.2).shift(DOWN * 0.28)
    lower = Arc(radius=0.44, start_angle=-3 * math.pi / 4, angle=math.pi / 2, color=col, stroke_width=3.2).shift(UP * 0.28)
    iris = Circle(radius=0.13, color=col, fill_opacity=0.0, stroke_width=2.6)
    pupil = Dot(radius=0.055, color=col, fill_opacity=0.98)
    g = VGroup(upper, lower, iris, pupil)
    g.scale_to_fit_height(height)
    return g


def _geo_slashed_shield(color: str, *, height: float = 1.06) -> VGroup:
    """Clean geometric shield with diagonal absence slash."""
    from manim import Line, Polygon
    col = ui_color(color, C.SURFACE_ELEVATED)
    hull = Polygon(
        [0.0, 0.50, 0], [0.42, 0.32, 0], [0.36, -0.16, 0], [0.0, -0.50, 0], [-0.36, -0.16, 0], [-0.42, 0.32, 0],
        fill_opacity=0.0, stroke_color=col, stroke_width=3.6,
    )
    slash = Line([-0.44, 0.44, 0], [0.44, -0.44, 0], color=col, stroke_width=5.0)
    g = VGroup(hull, slash)
    g.scale_to_fit_height(height)
    return g


def _geo_missing_calendar(color: str, *, height: float = 0.86) -> VGroup:
    """Clean geometric calendar frame with X mark."""
    from manim import Line, RoundedRectangle
    col = ui_color(color, C.SURFACE_ELEVATED)
    frame = RoundedRectangle(corner_radius=0.08, width=0.78, height=0.78, fill_opacity=0.0, stroke_color=col, stroke_width=3.2)
    hdr_bar = RoundedRectangle(corner_radius=0.04, width=0.78, height=0.18, fill_color=col, fill_opacity=0.92, stroke_width=0).align_to(frame, UP)
    ring_l = RoundedRectangle(corner_radius=0.02, width=0.06, height=0.14, fill_color=col, fill_opacity=0.95, stroke_width=0).move_to(frame.get_top() + LEFT * 0.20 + UP * 0.03)
    ring_r = RoundedRectangle(corner_radius=0.02, width=0.06, height=0.14, fill_color=col, fill_opacity=0.95, stroke_width=0).move_to(frame.get_top() + RIGHT * 0.20 + UP * 0.03)
    x_mark = VGroup(
        Line([-0.16, -0.16, 0], [0.16, 0.16, 0], color=col, stroke_width=4.2),
        Line([-0.16, 0.16, 0], [0.16, -0.16, 0], color=col, stroke_width=4.2),
    ).shift(DOWN * 0.10)
    g = VGroup(frame, hdr_bar, ring_l, ring_r, x_mark)
    g.scale_to_fit_height(height)
    return g

play_rehook_beat = partial(
    _play_rehook_beat,
    cue_key="s91.no_law",
    text="تطبيق واحد… بلا قانون حماية",
    accent=CORAL,
    icon_name="shield-fill-exclamation",
    bottom_buff=1.55,
)


# ================================================================ chapter 11
class S87SensitiveTransfer(ShotScene):
    """Animated 3-stream data pipeline with glowing packets flowing into a true-3D central data vault."""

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
        hdr = g.header_zone("بيانات حساسة بتطبيق واحد", accent=CORAL, title_size=SIZE.main_title)

        # RIGHT: Concrete 3D server storage cabinet atop stepped pedestal + crisp uncircled database icon
        vault_pedestal = pedestal_3d(
            width=2.50,
            height=0.18,
            depth=0.90,
            color=C.SURFACE_ELEVATED,
            top_color=CORAL,
            tilt_deg=(16, -12),
        )
        vault_cabinet = cabinet_3d(
            width=1.96,
            height=1.92,
            depth=0.80,
            color=C.SURFACE_ELEVATED,
            accent=GOLD,
            bays=4,
            tilt_deg=(16, -12),
        )
        vault_cabinet.next_to(vault_pedestal, UP, buff=0.0)
        vault_3d = Group(vault_pedestal, vault_cabinet)

        vault_ic = _geo_db_stack(GOLD, height=0.56)
        vault_leds = _mark_lint_ignore(
            VGroup(
                Dot(radius=0.065, color=TEAL),
                Dot(radius=0.065, color=SKY),
                Dot(radius=0.065, color=GOLD),
            ).arrange(RIGHT, buff=0.18)
        )
        vault_leds.next_to(vault_pedestal, DOWN, buff=0.14).match_x(vault_3d)
        vault_core = Group(vault_3d, vault_leds)

        initial_count = 0 if getattr(self, "animate_mode", False) else 3
        count_num = _counter_num(initial_count, num_decimal_places=0, size=62, color=CORAL, weight="BOLD")
        count_lbl = ar_body_line(
            "مسارات بوعاء واحد",
            size=SIZE.body,
            color=CREAM,
            max_width=3.20,
            alignment="RIGHT",
        )
        vault_readout = rtl_row(vault_ic, count_num, count_lbl, buff=0.16, aligned_edge=ORIGIN)
        vault_col = _centered_stack(vault_core, vault_readout, buff=0.20)

        # CENTER: 3 Animated Pipeline Conduits with continuous glowing data packets
        pipe_colors = (TEAL, SKY, GOLD)
        pipes = VGroup()
        packets = VGroup()
        for col in pipe_colors:
            pipe = _divider(color=col, width=1.84, orientation="h", stroke_width=2.4, opacity=0.82)
            tip = _mark_lint_ignore(
                Arrow(LEFT * 0.16, RIGHT * 0.22, buff=0, color=col, stroke_width=2.4, max_tip_length_to_length_ratio=0.55)
            )
            tip.align_to(pipe, RIGHT)
            pkt = _mark_lint_ignore(Dot(pipe.get_center(), radius=0.09, color=CREAM))
            pkt.set_stroke(col, width=3.5)
            pipes.add(VGroup(pipe, tip))
            packets.add(pkt)
        pipes_stack = VGroup(*[VGroup(pipes[i], packets[i]) for i in range(3)]).arrange(DOWN, buff=0.82)

        # LEFT: 3 Source Data Nodes (crisp right-edge accent rules + single-line SIZE.body labels)
        streams = _editorial_list(
            [
                ("جغرافية — خرائط", TEAL),
                ("سيبرانية — حماية", SKY),
                ("مواطنين — سجلات", GOLD),
            ],
            max_width=5.80,
            size=SIZE.body,
            item_buff=0.48,
        )

        body = rtl_row(vault_col, pipes_stack, streams, buff=0.42)
        streams.match_y(vault_3d)
        g.place_in_body(body, header_mob=hdr, gap=0.34)
        fg_pkts = VGroup()
        for idx, (col, row_m) in enumerate(zip(pipe_colors, streams.rows)):
            pipes_stack[idx].match_y(row_m)
            fg_pkts.add(
                attach_fg_flow_packets(
                    self,
                    pipes[idx][0],
                    color=col,
                    count=2,
                    radius=0.06,
                    speed=0.54,
                )
            )
        _fg = [
                ("float", vault_col, {"amp": 0.03, "freq": 1.4}),
                ("pulse", pipes_stack, {"base_opacity": 0.86, "amp": 0.12, "freq": 2.0}),
            ]
        cine(
            self,
            p,
            hdr,
            [(vault_col, "pop"), (pipes_stack, "create"), (fg_pkts, "fade")] + [(r, "rise") for r in streams.rows],
            fg_motion=_fg,
            **_hdr_kw(g, hdr),
            live_beats=lambda: [
                (
                    [
                        ChangeDecimalToValue(count_num, 3),
                        Indicate(vault_cabinet.bays, scale_factor=1.06, color=GOLD),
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
    """True-3D 0% general-law protection radial gauge atop 3D plinth + sectoral vs general-law status meters."""

    def construct(self):
        p = CH11_PLATES.plate(
            "datacenter.jpg",
            darken=0.40,
            tint=0.54,
            zoom=2.0,
            blur=3,
            scrims=(("top", 0.90, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("مو النقل… الحماية", accent=GOLD, title_size=SIZE.main_title)

        # RIGHT: True-3D extruded 0% general-law protection gauge atop 3D plinth
        law_gauge = radial_gauge_3d(
            0.0,
            outer_radius=1.50,
            inner_radius=1.36,
            depth=0.14,
            color=CORAL,
            center_label=DATA_CENTER_OUTAGE_TARGET_PCT,
            subtitle="قانون عام",
            label_size=56,
            subtitle_size=SIZE.body,
            subtitle_weight="Regular",
            tilt_deg=(16, 0),
        )
        for _gm in law_gauge.get_family():
            if type(_gm).__name__ == "ThreeDVMobject":
                _gm.lint_ignore = True
        gauge_plinth = plinth_3d(2.65, CORAL, height=0.07, depth=0.22, tilt_deg=(16, 0))
        right_rig = _centered_stack(law_gauge, gauge_plinth, buff=0.14)

        # LEFT: Boxless editorial status hierarchy (no unlabeled decorative mini-meter strips)
        sec_title = _editorial_line("ضوابط قطاعية", TEAL, max_width=5.75, size=SIZE.card_title, color=C.TEAL_LIGHT, weight="Bold")
        sec_sub = ar_body_line("نظام التجارة فقط", size=SIZE.body, weight="NORMAL", color=CREAM, max_width=5.75, alignment="RIGHT", strict_single_line=True)
        pt1 = rtl_stack(sec_title, sec_sub, buff=0.18, aligned_edge=RIGHT)

        gen_title = _editorial_line("بلا قانون عام", CORAL, max_width=5.75, size=SIZE.card_title, color=C.CORAL_TINT, weight="Bold")
        gen_sub = ar_body_line("ولا جهة رقابة مختصة", size=SIZE.body, weight="NORMAL", color=CREAM, max_width=5.75, alignment="RIGHT", strict_single_line=True)
        pt2 = rtl_stack(gen_title, gen_sub, buff=0.18, aligned_edge=RIGHT)

        left_stack = rtl_stack(pt1, pt2, buff=0.38, aligned_edge=RIGHT)
        divider = _divider(color=GOLD, height=max(right_rig.height, left_stack.height), orientation="v", stroke_width=1.4, opacity=0.45)
        body = split_columns(
            right_rig,
            left_stack,
            buff=0.48,
            aligned_edge=ORIGIN,
            divider=divider,
            align_y_target=law_gauge.ring,
        )
        g.place_in_body(body, header_mob=hdr, gap=0.38)
        _fg = [("float", right_rig, {"amp": 0.03, "freq": 1.4})]
        cine(
            self,
            p,
            hdr,
            [(right_rig, "pop"), (divider, "fade"), (pt1, "rise"), (pt2, "rise")],
            fg_motion=_fg,
            **_hdr_kw(g, hdr),
            live_beats=lambda: [
                (
                    [
                        Indicate(law_gauge.readout, scale_factor=1.14, color=CORAL),
                        Indicate(sec_title.bar, scale_factor=1.18, color=TEAL),
                    ],
                    1.15,
                    EASE.standard,
                ),
                (
                    [
                        Indicate(gauge_plinth, scale_factor=1.06, color=GOLD),
                        Indicate(gen_title.bar, scale_factor=1.18, color=CORAL),
                    ],
                    0.95,
                    EASE.expressive,
                ),
            ],
        )


class S89WhoSeesData(ShotScene):
    """Concrete 3D server cabinet & oversight dossier with live access conduit (RIGHT) + 3 accountability questions (LEFT)."""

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
        hdr = g.header_zone("منو يحمي بياناتنا؟", accent=GOLD, title_size=SIZE.main_title)

        # RIGHT (Primary): Concrete 3D server storage cabinet + oversight dossier + uncircled eye/shield conduit
        db_cabinet = cabinet_3d(
            width=1.55,
            height=2.20,
            depth=0.76,
            color=C.SURFACE_ELEVATED,
            accent=TEAL,
            bays=4,
            tilt_deg=(16, -16),
        )
        law_dossier = dossier_3d(
            width=1.22,
            cover_color=C.SURFACE_ELEVATED,
            page_color=C.CREAM,
            accent=CORAL,
            clause_lines=4,
            tilt_deg=(16, -18),
            bg=C.BG,
        )

        eye_ic = _geo_oversight_eye(GOLD, height=0.54)
        access_line = _divider(color=GOLD, width=1.15, orientation="h", stroke_width=2.8, opacity=0.88)
        probe_dot = _mark_lint_ignore(Dot(access_line.get_center(), radius=0.09, color=CREAM))
        probe_dot.set_stroke(CORAL, width=2.8)
        access_pkts = attach_fg_flow_packets(self, access_line, color=CORAL, count=2, radius=0.06, speed=0.52)
        conduit_mid = _centered_stack(eye_ic, Group(access_line, probe_dot, access_pkts), buff=0.22)

        objs_row = rtl_row(db_cabinet, conduit_mid, law_dossier, buff=0.22, aligned_edge=ORIGIN)
        base_plinth = pedestal_3d(
            width=4.40,
            height=0.16,
            depth=0.76,
            color=C.SURFACE_ELEVATED,
            top_color=GOLD,
            tilt_deg=(16, 0),
        )
        cap_lbl = ar_body_line(
            "وصول بلا رقابة مستقلة",
            size=SIZE.body,
            color=C.GOLD_LIGHT,
            max_width=4.40,
            alignment="CENTER",
        )
        eye_diagram = _centered_stack(objs_row, base_plinth, cap_lbl, buff=0.16)

        # LEFT (Secondary): 3 sharp oversight questions with crisp right-edge accent rules
        q_list = _editorial_list(
            [
                ("منو يطّلع على البيانات؟", GOLD),
                ("ليش يطّلع عليها؟", SKY),
                ("منو يتحاسب إذا تسربت؟", CORAL),
            ],
            max_width=5.80,
            size=34,
            item_buff=0.56,
        )
        divider = _divider(color=GOLD, height=max(eye_diagram.height, q_list.height), orientation="v", stroke_width=1.4, opacity=0.50)
        body = rtl_row(eye_diagram, divider, q_list, buff=0.48)
        g.place_in_body(body, header_mob=hdr, gap=0.34)
        _fg = [
            ("float", eye_ic, {"amp": 0.035, "freq": 1.6}),
            ("float", law_dossier, {"amp": 0.03, "freq": 1.4, "phase": 1.0}),
            ("pulse", db_cabinet.bays, {"base_opacity": 0.78, "amp": 0.20, "freq": 2.0}),
        ]
        cine(
            self,
            p,
            hdr,
            [(eye_diagram, "grow"), (divider, "fade")] + [(r, "rise") for r in q_list.rows],
            fg_motion=_fg,
            **_hdr_kw(g, hdr),
            live_beats=lambda: [
                (
                    [
                        MoveAlongPath(probe_dot, access_line),
                        Indicate(eye_ic, scale_factor=1.16, color=GOLD),
                    ],
                    1.10,
                    EASE.expressive,
                ),
                (
                    [
                        Indicate(db_cabinet.bays, scale_factor=1.08, color=TEAL),
                        Wiggle(law_dossier.header_bar, scale_value=1.10, rotation_angle=0.04, n_wiggles=2),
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
        hdr = g.header_zone("التطبيق الموحد للهوية", accent=TEAL, title_size=SIZE.main_title)

        # RIGHT (Primary / Hero in RTL): Commanding tall (~9:19.5) عراق باس smartphone mockup atop 3D pedestal plinth
        phone = _build_iraq_pass_phone(
            width=2.40,
            height=4.88,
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
        phone_plinth = plinth_3d(2.60, TEAL, height=0.07, depth=0.22, tilt_deg=(16, 0))
        phone_rig = _centered_stack(phone, phone_plinth, buff=0.06)

        # CENTER: 3 animated stream feed conduits flowing from LEFT sources into the RIGHT عراق باس phone
        stream_colors = (TEAL, SKY, CORAL)
        conduits = VGroup()
        pkts = VGroup()
        for col in stream_colors:
            ln = _divider(color=col, width=1.36, orientation="h", stroke_width=2.4, opacity=0.84)
            pk = _mark_lint_ignore(Dot(ln.get_center(), radius=0.085, color=CREAM))
            pk.set_stroke(col, width=3.0)
            conduits.add(ln)
            pkts.add(pk)
        feed_stack = VGroup(*[VGroup(conduits[i], pkts[i]) for i in range(3)]).arrange(DOWN, buff=0.92)

        # LEFT (Secondary): Bold Arabic عراق باس lockup + 3 crisp single-line features
        ip_lbl = ar_title(
            "عراق باس",
            size=SIZE.card_title,
            color=C.TEAL_LIGHT,
            max_width=5.80,
            alignment="RIGHT",
            strict_single_line=True,
        )
        points = _editorial_list(
            [
                ("هوية رقمية موحدة", TEAL),
                ("بيانات جغرافية وسيبرانية", SKY),
                ("تجميع يسبق القانون", CORAL),
            ],
            max_width=6.20,
            size=SIZE.body,
            item_buff=0.46,
        )
        left_col = rtl_stack(ip_lbl, points, buff=0.32, aligned_edge=RIGHT)
        body = rtl_row(phone_rig, feed_stack, left_col, buff=0.46)
        left_col.match_y(phone)
        feed_stack.match_y(phone)
        g.place_in_body(body, header_mob=hdr, gap=0.22)
        _fg = [
                ("float", phone, {"amp": 0.03, "freq": 1.5}),
                ("pulse", phone.bio_ring, {"base_opacity": 0.90, "amp": 0.10, "freq": 2.0, "scale_amp": 0.05}),
                ("pulse", feed_stack, {"base_opacity": 0.86, "amp": 0.12, "freq": 2.0}),
            ]
        cine(
            self,
            p,
            hdr,
            [(phone_rig, "grow"), (feed_stack, "create"), (ip_lbl, "pop")] + [(r, "rise") for r in points.rows],
            fg_motion=_fg,
            **_hdr_kw(g, hdr),
            live_beats=lambda: [
                (
                    [
                        Indicate(phone.bio_ring, scale_factor=1.14, color=GOLD),
                        LaggedStart(*[MoveAlongPath(pkts[i], conduits[i]) for i in range(3)], lag_ratio=0.18),
                    ],
                    1.20,
                    EASE.expressive,
                ),
                (
                    [
                        Indicate(phone.bio_ring, scale_factor=1.10, color=TEAL),
                    ],
                    0.90,
                    EASE.standard,
                ),
            ],
        )


class S91AppWithoutLaw(ShotScene):
    """Animated IraqPass smartphone on 3D plinth (RIGHT) vs true-3D unwritten statute dossier + missing shield (LEFT)."""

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
        hdr = g.header_zone("تطبيق موعود… قانون غائب", accent=CORAL, title_size=SIZE.main_title)

        # RIGHT (Primary / Hero in RTL): Large commanding (~9:19.5) عراق باس smartphone mockup atop slim 3D plinth
        phone = _build_iraq_pass_phone(
            width=2.48,
            height=5.06,
            accent=C.TEAL_LIGHT,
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
        phone_plinth = plinth_3d(2.68, TEAL, height=0.07, depth=0.22, tilt_deg=(16, 0))
        right_col = _centered_stack(phone, phone_plinth, buff=0.08)

        # LEFT (Secondary): Concrete true-3D unwritten legal statute dossier + missing shield + crisp single-line facts
        statute_doc = dossier_3d(
            width=1.78,
            cover_color=C.SURFACE_DEEP,
            page_color=C.CREAM,
            accent=CORAL,
            clause_lines=4,
            tilt_deg=(16, -20),
            bg=C.BG,
        )
        missing_shield = _geo_slashed_shield(CORAL, height=1.06)
        book_plinth = plinth_3d(5.10, CORAL, height=0.07, depth=0.22, tilt_deg=(16, 0))
        book_top = rtl_row(statute_doc, missing_shield, buff=0.86)
        book = _centered_stack(book_top, book_plinth, buff=0.14)

        l_ttl = fit_arabic_text(
            "قانون غائب",
            max_width=6.80,
            size=SIZE.card_title,
            color=C.CORAL_TINT,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
            weight="Bold",
        )
        l1 = _editorial_line("بلا قانون بيانات نافذ", CORAL, max_width=6.80, size=SIZE.body, weight="Regular")
        l2 = _editorial_line("بلا جهة رقابة مختصة", CORAL, max_width=6.80, size=SIZE.body, weight="Regular")
        left_col = rtl_stack(book, l_ttl, l1, l2, buff=0.24, aligned_edge=RIGHT)

        # CENTER: Clean contrast divider spanning the full 80% safe canvas with exact symmetric gaps
        vs_div = _divider(color=CORAL, height=max(right_col.height, left_col.height), orientation="v", stroke_width=1.4, opacity=0.55)
        body = split_columns(right_col, left_col, buff=1.35, aligned_edge=ORIGIN, divider=vs_div)
        g.place_in_body(body, header_mob=hdr, gap=0.22)
        self.divider = vs_div
        self.right_icon = right_col
        self.left_icon = left_col
        _fg = [
                ("pulse", phone.bio_ring, {"base_opacity": 0.90, "amp": 0.10, "freq": 2.0, "scale_amp": 0.05}),
                ("float", missing_shield, {"amp": 0.035, "freq": 1.6}),
            ]
        cine(
            self,
            p,
            hdr,
            [(right_col, "grow"), (vs_div, "fade"), (left_col, "rise")],
            fg_motion=_fg,
            **_hdr_kw(g, hdr),
            live_beats=lambda: [
                (
                    [
                        Indicate(phone.bio_ring, scale_factor=1.14, color=GOLD),
                        Wiggle(missing_shield, scale_value=1.14, rotation_angle=0.08, n_wiggles=3),
                    ],
                    1.15,
                    EASE.expressive,
                ),
            ],
        )
        play_rehook_beat(self, cue_key="s91.no_law")


class S92NoDate(ShotScene):
    """Concrete 3D unwritten legal dossier + missing-date calendar icon on pedestal (RIGHT) + live stalled 0% legislation track (LEFT)."""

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
        hdr = g.header_zone("شوكت تبدي الحماية؟", accent=CORAL, title_size=SIZE.main_title)

        # RIGHT (Primary): Concrete 3D unwritten legal dossier + uncircled missing-date calendar icon atop stepped pedestal
        law_doc = dossier_3d(
            width=1.48,
            cover_color=C.SURFACE_DEEP,
            page_color=C.CREAM,
            accent=CORAL,
            clause_lines=4,
            tilt_deg=(16, -20),
            bg=C.BG,
        )
        cal_ic = _geo_missing_calendar(CORAL, height=0.86)
        doc_row = rtl_row(law_doc, cal_ic, buff=0.34, aligned_edge=ORIGIN)
        doc_pedestal = pedestal_3d(
            width=3.65,
            height=0.16,
            depth=0.72,
            color=C.SURFACE_DEEP,
            top_color=CORAL,
            tilt_deg=(16, 0),
        )
        doc_cap = ar_body_line(
            "بلا تاريخ إقرار",
            size=SIZE.body,
            weight="NORMAL",
            color=C.CORAL_TINT,
            max_width=3.65,
            alignment="CENTER",
            strict_single_line=True,
        )
        right_rig = _centered_stack(doc_row, doc_pedestal, doc_cap, buff=0.16)

        # LEFT (Secondary): Bold hero KPI '0' + calibrated 0% legislative progress track with animated stalled beacon
        zero_num = bignum("0", size=84, color=C.CORAL_TINT, bg=C.BG)
        zero_unit = ar_body_line("موعد معلن", size=SIZE.body, weight="NORMAL", color=CREAM, max_width=4.2, alignment="RIGHT", strict_single_line=True)
        readout_top = rtl_row(zero_num, zero_unit, buff=0.20, aligned_edge=DOWN)
        readout_sub = ar_body_line("بلا جدول ملزم", size=SIZE.body, weight="NORMAL", color=CREAM, max_width=5.4, alignment="RIGHT", strict_single_line=True)
        law_bar = progress_bar_rtl(
            "تقدم التشريع",
            0.0,
            value_text=DATA_CENTER_OUTAGE_TARGET_PCT,
            is_percent=True,
            color=CORAL,
            width=5.80,
            height=0.10,
            depth=0.08,
            label_size=SIZE.body,
            label_weight="Regular",
        )
        if getattr(law_bar, "value_mob", None) is not None:
            law_bar.value_mob.set_color(C.CORAL_TINT)
        stall_dot = _mark_lint_ignore(Dot(law_bar.track.get_right(), radius=0.11, color=CORAL))
        stall_dot.set_stroke(CREAM, width=2.4)
        stall_rail = _divider(color=CORAL, width=5.40, orientation="h", stroke_width=2.0, opacity=0.0)
        stall_rail.match_x(law_bar.track).match_y(law_bar.track)
        stall_pkts = attach_fg_flow_packets(self, stall_rail, color=CORAL, count=2, radius=0.055, speed=0.35)
        law_bar_grp = Group(law_bar, stall_rail, stall_dot, stall_pkts)
        left_col = rtl_stack(readout_top, readout_sub, law_bar_grp, buff=0.28, aligned_edge=RIGHT)
        divider = _divider(color=CORAL, height=max(right_rig.height, left_col.height), orientation="v", stroke_width=1.4, opacity=0.48)
        body = split_columns(
            right_rig,
            left_col,
            buff=0.48,
            aligned_edge=ORIGIN,
            divider=divider,
        )
        g.place_in_body(body, header_mob=hdr, gap=0.36)
        _fg = [
            ("float", law_doc, {"amp": 0.035, "freq": 1.4}),
            ("float", cal_ic, {"amp": 0.035, "freq": 1.6, "phase": 1.1}),
            ("pulse", stall_dot, {"base_opacity": 0.72, "amp": 0.25, "freq": 2.2}),
        ]
        cine(
            self,
            p,
            hdr,
            [(right_rig, "grow"), (divider, "fade"), (readout_top, "pop"), (readout_sub, "rise"), (law_bar_grp, "rise")],
            fg_motion=_fg,
            **_hdr_kw(g, hdr),
            live_beats=lambda: [
                (
                    [
                        Wiggle(cal_ic, scale_value=1.14, rotation_angle=0.08, n_wiggles=3),
                        Indicate(zero_num, scale_factor=1.14, color=CORAL),
                    ],
                    0.80,
                    EASE.enter,
                ),
                (
                    [
                        Indicate(law_doc.header_bar, scale_factor=1.12, color=GOLD),
                        Indicate(stall_dot, scale_factor=1.35, color=GOLD),
                    ],
                    0.80,
                    EASE.expressive,
                ),
            ],
        )


def _build_governance_flow_3d() -> tuple[Group, VGroup, Dot, VGroup]:
    """Build 3-node 3D data-governance flow diagram atop a tilted plinth for S92bDataGovernance."""
    def _gov_node(col: str) -> VGroup:
        return cylinder_3d(radius=0.25, height=0.20, color=col, fill_opacity=0.96, tilt_deg=(24, 0))

    n_committee = _gov_node(GOLD)
    n_framework = _gov_node(SKY)
    n_law_gap = _gov_node(CORAL)
    link_approved = _divider(color=GOLD, width=1.70, orientation="h", stroke_width=3.2, opacity=0.95)
    link_missing = _mark_lint_ignore(
        DashedLine(LEFT * 0.85, RIGHT * 0.85, color=CORAL, stroke_width=3.2, dash_length=0.14)
    )
    gov_pkt = _mark_lint_ignore(Dot(link_approved.get_center(), radius=0.08, color=CREAM))
    gov_pkt.set_stroke(GOLD, width=2.5)
    gov_row = rtl_row(n_committee, VGroup(link_approved, gov_pkt), n_framework, link_missing, n_law_gap, buff=0.14)
    gov_plinth = plinth_3d(5.20, GOLD, height=0.07, depth=0.22, fill_opacity=0.72, tilt_deg=(16, 0))
    return _centered_stack(gov_row, gov_plinth, buff=0.10), n_law_gap, gov_pkt, link_approved


class S92bDataGovernance(ShotScene):
    """Commanding 2:3 Ali al-Zaidi portrait (>= 4.80) on RIGHT + single-line H1, 3D governance flow & editorial context on LEFT."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s92b_data_governance_controls.jpg",
            darken=0.44,
            tint=0.48,
            focus=(0.50, 0.55),
            zoom=1.12,
            sat=1.05,
            scrims=(("top", 0.92, 0.44), ("bottom", 0.94, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()

        chair_portrait = framed_portrait_clean(
            "علي الزيدي.png", width=3.36, height=5.04, border=GOLD, border_width=10, focus=(0.5, 0.22),
        )
        chair_caption = ar_body_line(
            "علي الزيدي", size=30, weight="NORMAL", color=C.GOLD_LIGHT,
            max_width=3.40, alignment="CENTER", strict_single_line=True,
        )
        chair = _centered_stack(chair_portrait, chair_caption, buff=0.10)

        title_mob = fit_arabic_text(
            "حوكمة البيانات", max_width=9.20, size=SIZE.main_title, color=CREAM, bg=C.BG,
            max_lines=1, aligned_edge=RIGHT, strict_single_line=True, weight="Bold",
        )
        date_seal = _editorial_line("17 كانون الأول 2026", GOLD, max_width=6.80, size=SIZE.subhead, color=C.GOLD_LIGHT)
        gov_diagram, n_law_gap, gov_pkt, link_approved = _build_governance_flow_3d()

        committee_line = _editorial_line(DATA_GOVERNANCE_COMMITTEE_AR, GOLD, max_width=7.10, size=SIZE.body, color=C.GOLD_LIGHT)
        framework_line = _editorial_line(DATA_GOVERNANCE_FRAMEWORK_AR, SKY, max_width=7.10, size=SIZE.body, color=CREAM)
        gap_line = _editorial_line("إطار إداري… بلا قانون عام", CORAL, max_width=7.10, size=SIZE.body, color=C.CORAL_TINT)
        editorial_block = rtl_stack(committee_line, framework_line, gap_line, buff=0.22, aligned_edge=RIGHT)
        left_col = rtl_stack(date_seal, gov_diagram, editorial_block, buff=0.30, aligned_edge=RIGHT)

        hdr, left_col = layout_portrait_shot(
            g, chair, title_mob, left_col, accent=GOLD, portrait_gap=0.52, title_gap=0.46, full_width_header=True,
        )
        _fg = [
            ("float", gov_diagram, {"amp": 0.03, "freq": 1.6}),
            ("pulse", n_law_gap, {"base_opacity": 0.78, "amp": 0.20, "freq": 2.2}),
        ]
        cine(
            self, p, None,
            [(hdr, "rise"), (chair_portrait, "grow"), (chair_caption, "rise"), (date_seal, "pop"),
             (gov_diagram, "create"), (committee_line, "rise"), (framework_line, "rise"), (gap_line, "rise")],
            fg_motion=_fg, live_beats=lambda: [
                ([MoveAlongPath(gov_pkt, link_approved), Indicate(date_seal.bar, scale_factor=1.18, color=GOLD)], 1.00, EASE.expressive),
                ([Wiggle(n_law_gap, scale_value=1.12, rotation_angle=0.06, n_wiggles=3),
                  ShowPassingFlash(link_approved.copy().set_color(CREAM), time_width=0.45)], 0.90, EASE.standard),
            ],
        )
