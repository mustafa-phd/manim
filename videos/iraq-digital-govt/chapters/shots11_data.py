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

import numpy as np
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
    Cylinder,
    DashedLine,
    Dot,
    Group,
    Indicate,
    LaggedStart,
    Line,
    MoveAlongPath,
    Polygon,
    Prism,
    ShowPassingFlash,
    Sphere,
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
from components.badges import bignum, fit_arabic_text, safe_deep_icon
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
    mini_meter as _mini_meter,
    split_columns,
)
from components.shot_helpers import (
    _hdr_kw,
    attach_fg_flow_packets,
    play_live_beats as _play_live_beats,
    play_rehook_beat as _play_rehook_beat,
)
from components.three_d import (
    _apply_tilt,
    dossier_3d,
    frame_3d_safe,
    plinth_3d,
    radial_gauge_3d,
)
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
        hdr = g.header_zone("بيانات حساسة بتطبيق واحد", accent=CORAL, title_size=58)

        # RIGHT: True-3D Extruded Data Vault (Prism chassis + gold cap + Cylinder core dial + plinth)
        vault_plinth = plinth_3d(2.60, CORAL, height=0.08, depth=0.42, tilt_deg=(16, 0))
        vault_chassis = Prism(dimensions=[2.12, 1.86, 0.80], fill_color=C.SURFACE_DEEP, fill_opacity=0.96, stroke_width=0)
        vault_rail = Prism(dimensions=[2.20, 0.14, 0.86], fill_color=GOLD, fill_opacity=0.95, stroke_width=0)
        vault_dial = Cylinder(radius=0.50, height=0.20, fill_color=CORAL, fill_opacity=0.92, stroke_width=0)
        vault_chassis.next_to(vault_plinth, UP, buff=0.0)
        vault_rail.next_to(vault_chassis, UP, buff=0.0)
        vault_dial.match_x(vault_chassis).match_y(vault_chassis)
        vault_3d = Group(vault_plinth, vault_chassis, vault_rail, vault_dial)
        for m in vault_3d:
            m.set_shade_in_3d(False)
        _apply_tilt(vault_3d, (16, -12))
        frame_3d_safe(vault_3d)
        _mark_lint_ignore(vault_3d)

        vault_ic = safe_deep_icon("database-fill", CREAM, C.SURFACE_DEEP, height=0.64, max_width=0.64)
        vault_ic.match_x(vault_dial).match_y(vault_dial)
        vault_leds = _mark_lint_ignore(
            VGroup(
                Dot(radius=0.065, color=TEAL),
                Dot(radius=0.065, color=SKY),
                Dot(radius=0.065, color=GOLD),
            ).arrange(RIGHT, buff=0.18)
        )
        vault_leds.next_to(vault_plinth, DOWN, buff=0.14).match_x(vault_3d)
        vault_core = Group(vault_3d, vault_ic, vault_leds)

        count_num = _counter_num(3, num_decimal_places=0, size=62, color=CORAL)
        count_lbl = ar_title(
            "مسارات بوعاء واحد",
            size=SIZE.body,
            weight="NORMAL",
            color=CREAM,
            max_width=3.20,
            alignment="RIGHT",
            strict_single_line=True,
        )
        vault_readout = rtl_row(count_num, count_lbl, buff=0.16, aligned_edge=DOWN)
        vault_col = _centered_stack(vault_core, vault_readout, buff=0.20)

        # CENTER: 3 Animated Pipeline Conduits with continuous glowing data packets
        pipe_colors = (TEAL, SKY, GOLD)
        pipes = VGroup()
        packets = VGroup()
        for col in pipe_colors:
            pipe = _mark_lint_ignore(
                Line(LEFT * 0.92, RIGHT * 0.92, color=col, stroke_width=2.4, stroke_opacity=0.82)
            )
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
            max_width=6.10,
            size=40,
            item_buff=0.48,
        )

        body = rtl_row(vault_col, pipes_stack, streams, buff=0.46)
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
            hold=0.0,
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
            fg_motion=_fg,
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
        hdr = g.header_zone("مو النقل… الحماية", accent=GOLD, title_size=62)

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
        gauge_plinth = plinth_3d(2.65, CORAL, height=0.07, depth=0.22, tilt_deg=(16, 0))
        right_rig = _centered_stack(law_gauge, gauge_plinth, buff=0.14)

        # LEFT: Concrete security-status meters (sectoral partial vs general law 0%)
        sec_title = _editorial_line("ضوابط قطاعية", TEAL, max_width=5.75, size=SIZE.card_title, color=C.TEAL_LIGHT)
        sec_meter = _mini_meter(0.38, TEAL, width=5.40, height=0.09)
        sec_sub = ar_title("نظام التجارة فقط", size=SIZE.body, weight="NORMAL", color=CREAM, max_width=5.75, alignment="RIGHT", strict_single_line=True)
        pt1 = rtl_stack(sec_title, sec_meter, sec_sub, buff=0.16, aligned_edge=RIGHT)

        gen_title = _editorial_line("بلا قانون عام", CORAL, max_width=5.75, size=SIZE.card_title, color="#FFD6DE")
        gen_meter = _mini_meter(0.04, CORAL, width=5.40, height=0.09)
        gen_sub = ar_title("ولا جهة رقابة مختصة", size=SIZE.body, weight="NORMAL", color=CREAM, max_width=5.75, alignment="RIGHT", strict_single_line=True)
        pt2 = rtl_stack(gen_title, gen_meter, gen_sub, buff=0.16, aligned_edge=RIGHT)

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
            hold=0.0,
        )
        _play_live_beats(
            self,
            p,
            lambda: [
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
            fg_motion=_fg,
        )


class S89WhoSeesData(ShotScene):
    """Boxless concrete 3D optical surveillance lens & 3D database tower on RIGHT + oversight questions on LEFT."""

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

        # RIGHT (Primary): Boxless Concrete 3D Optical Surveillance Lens + Scan Cone + 3D Database Cylinder Stack
        lens_bezel = Cylinder(radius=0.54, height=0.22, fill_color=C.SURFACE_DEEP, fill_opacity=0.96, stroke_width=0)
        lens_iris = Sphere(radius=0.34, fill_color=CORAL, fill_opacity=0.94, stroke_width=0, resolution=(10, 14))
        lens_pupil = Sphere(radius=0.14, fill_color=GOLD, fill_opacity=0.98, stroke_width=0, resolution=(8, 10))
        lens_grp = Group(lens_bezel, lens_iris, lens_pupil)
        for m in lens_grp:
            m.set_shade_in_3d(False)
        _apply_tilt(lens_grp, (18, 0))
        frame_3d_safe(lens_grp)
        _mark_lint_ignore(lens_grp)

        beam_cone = _mark_lint_ignore(
            Polygon(
                [0.0, 0.78, 0.0],
                [-1.34, -0.78, 0.0],
                [1.34, -0.78, 0.0],
                fill_color=CORAL,
                fill_opacity=0.22,
                stroke_color=CORAL,
                stroke_width=1.8,
                stroke_opacity=0.72,
            )
        )
        scan_line = _mark_lint_ignore(Line(UP * 0.74, DOWN * 0.74, color=GOLD, stroke_width=3.0))
        probe_dot = _mark_lint_ignore(Dot(np.array([0.0, 0.0, 0.0]), radius=0.10, color=CREAM))
        probe_dot.set_stroke(CORAL, width=3.0)
        beam_mid = VGroup(beam_cone, scan_line, probe_dot)

        # 3-tier stacked 3D database cylinder tower atop plinth
        db_plinth = plinth_3d(2.85, GOLD, height=0.07, depth=0.30, tilt_deg=(16, 0))
        db_drums = Group()
        for col in (GOLD, SKY, TEAL):
            drum = Cylinder(radius=0.86, height=0.28, fill_color=col, fill_opacity=0.92, stroke_width=0)
            drum.set_shade_in_3d(False)
            _apply_tilt(drum, (22, 0))
            db_drums.add(drum)
        db_drums.arrange(UP, buff=0.07)
        db_drums.next_to(db_plinth, UP, buff=0.02).match_x(db_plinth)
        db_tower = Group(db_plinth, db_drums)
        frame_3d_safe(db_tower)
        _mark_lint_ignore(db_tower)

        eye_diagram = _centered_stack(lens_grp, beam_mid, db_tower, buff=0.12)
        if eye_diagram.height > 4.65:
            eye_diagram.scale_to_fit_height(4.65)

        # LEFT (Secondary): 3 sharp oversight questions with crisp right-edge accent rules (Regular <= 2/3 heading)
        q_list = _editorial_list(
            [
                ("منو يطّلع على البيانات؟", GOLD),
                ("ليش يطّلع عليها؟", SKY),
                ("منو يتحاسب إذا تسربت؟", CORAL),
            ],
            max_width=6.80,
            size=SIZE.body,
            item_buff=0.58,
            weight="Regular",
        )
        divider = _divider(color=GOLD, height=max(eye_diagram.height, q_list.height), orientation="v", stroke_width=1.4, opacity=0.50)
        body = rtl_row(eye_diagram, divider, q_list, buff=1.42)
        g.place_in_body(body, header_mob=hdr, gap=0.32)
        _fg = [("float", lens_grp, {"amp": 0.03, "freq": 1.45})]
        cine(
            self,
            p,
            hdr,
            [(eye_diagram, "grow"), (divider, "fade")] + [(r, "rise") for r in q_list.rows],
            fg_motion=_fg,
            **_hdr_kw(g, hdr),
            hold=0.0,
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        MoveAlongPath(probe_dot, scan_line),
                        Indicate(lens_iris, scale_factor=1.14, color=CORAL),
                    ],
                    1.10,
                    EASE.expressive,
                ),
                (
                    [
                        Indicate(db_drums, scale_factor=1.08, color=GOLD),
                        Wiggle(beam_cone, scale_value=1.06, rotation_angle=0.04, n_wiggles=2),
                    ],
                    0.95,
                    EASE.standard,
                ),
            ],
            fg_motion=_fg,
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
        hdr = g.header_zone("التطبيق الموحد للهوية", accent=TEAL, title_size=60)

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
            ln = _mark_lint_ignore(Line(LEFT * 0.68, RIGHT * 0.68, color=col, stroke_width=2.4, stroke_opacity=0.84))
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
                ("هوية رقمية موحدة", TEAL, "person-vcard-fill"),
                ("بيانات جغرافية وسيبرانية", SKY, "database-fill"),
                ("تجميع يسبق القانون", CORAL, "shield-fill-exclamation"),
            ],
            max_width=6.20,
            size=40,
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
            hold=0.0,
        )
        _play_live_beats(
            self,
            p,
            lambda: [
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
            fg_motion=_fg,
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
        hdr = g.header_zone("تطبيق موعود… قانون غائب", accent=CORAL, title_size=60)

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
        _mark_lint_ignore(statute_doc)
        missing_shield = safe_deep_icon("shield-slash-fill", CORAL, C.BG, height=1.10, max_width=1.10)
        book_plinth = plinth_3d(5.10, CORAL, height=0.07, depth=0.22, tilt_deg=(16, 0))
        book_top = rtl_row(statute_doc, missing_shield, buff=0.86)
        book = _centered_stack(book_top, book_plinth, buff=0.14)

        l_ttl = fit_arabic_text(
            "قانون غائب",
            max_width=6.80,
            size=SIZE.card_title,
            color="#FFD6DE",
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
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
            hold=0.0,
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        Indicate(phone.bio_ring, scale_factor=1.14, color=GOLD),
                        Wiggle(missing_shield, scale_value=1.14, rotation_angle=0.08, n_wiggles=3),
                    ],
                    1.15,
                    EASE.expressive,
                ),
            ],
            fg_motion=_fg,
        )
        play_rehook_beat(self, cue_key="s91.no_law")


class S92NoDate(ShotScene):
    """True-3D 0% legislation gauge atop 3D plinth (RIGHT) + live stalled progress track (LEFT)."""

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

        deadline_gauge = radial_gauge_3d(
            0.0,
            outer_radius=1.52,
            inner_radius=1.38,
            depth=0.14,
            color=CORAL,
            center_label=DATA_CENTER_OUTAGE_TARGET_PCT,
            subtitle="الإقرار الآن",
            label_size=58,
            subtitle_size=SIZE.body,
            subtitle_weight="Regular",
            tilt_deg=(16, 0),
        )
        gauge_plinth = plinth_3d(2.70, CORAL, height=0.07, depth=0.22, tilt_deg=(16, 0))
        right_rig = _centered_stack(deadline_gauge, gauge_plinth, buff=0.14)

        zero_num = bignum("0", size=84, color="#FFD6DE", bg=C.BG)
        zero_unit = ar_title("موعد معلن", size=SIZE.body, weight="NORMAL", color=CREAM, max_width=4.2, alignment="RIGHT", strict_single_line=True)
        readout_top = rtl_row(zero_num, zero_unit, buff=0.20, aligned_edge=DOWN)
        readout_sub = ar_title("بلا جدول ملزم", size=SIZE.body, weight="NORMAL", color=CREAM, max_width=5.2, alignment="RIGHT", strict_single_line=True)
        law_bar = progress_bar_rtl(
            "تقدم التشريع",
            0.0,
            value_text="0%",
            is_percent=True,
            color=CORAL,
            width=5.80,
            height=0.10,
            depth=0.08,
            label_size=SIZE.body,
            label_weight="Regular",
        )
        if getattr(law_bar, "value_mob", None) is not None:
            law_bar.value_mob.set_color("#FFD6DE")
        stall_dot = _mark_lint_ignore(Dot(law_bar.track.get_right(), radius=0.11, color=CORAL))
        stall_dot.set_stroke(CREAM, width=2.4)
        law_bar_grp = Group(law_bar, stall_dot)
        left_col = rtl_stack(readout_top, readout_sub, law_bar_grp, buff=0.28, aligned_edge=RIGHT)
        divider = _divider(color=CORAL, height=max(right_rig.height, left_col.height), orientation="v", stroke_width=1.4, opacity=0.45)
        body = split_columns(
            right_rig,
            left_col,
            buff=0.44,
            aligned_edge=ORIGIN,
            divider=divider,
            align_y_target=deadline_gauge.ring,
        )
        g.place_in_body(body, header_mob=hdr, gap=0.36)
        _fg = [("float", right_rig, {"amp": 0.03, "freq": 1.4})]
        cine(
            self,
            p,
            hdr,
            [(right_rig, "grow"), (divider, "fade"), (readout_top, "pop"), (readout_sub, "rise"), (law_bar_grp, "rise")],
            fg_motion=_fg,
            **_hdr_kw(g, hdr),
            hold=0.0,
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        Indicate(deadline_gauge.readout, scale_factor=1.14, color=CORAL),
                        Indicate(zero_num, scale_factor=1.14, color=CORAL),
                    ],
                    0.75,
                    EASE.enter,
                ),
                (
                    [
                        Indicate(gauge_plinth, scale_factor=1.06, color=GOLD),
                        Indicate(stall_dot, scale_factor=1.35, color=GOLD),
                    ],
                    0.75,
                    EASE.expressive,
                ),
            ],
            fg_motion=_fg,
        )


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

        # RIGHT: Commanding 2:3 portrait of Ali al-Zaidi (height=5.04 >= 4.80, width=3.36)
        chair_portrait = framed_portrait_clean(
            "علي الزيدي.png",
            width=3.36,
            height=5.04,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.22),
        )
        chair_caption = ar_title(
            "علي الزيدي",
            size=SIZE.body,
            weight="NORMAL",
            color=C.GOLD_LIGHT,
            max_width=3.40,
            alignment="CENTER",
            strict_single_line=True,
        )
        chair = _centered_stack(chair_portrait, chair_caption, buff=0.10)

        # H1: Concise single-line bold heading (strict_single_line=True)
        title_mob = fit_arabic_text(
            "حوكمة البيانات",
            max_width=6.60,
            size=SIZE.h1,
            color=CREAM,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
            weight="Bold",
        )

        # LEFT: Date anchor + True-3D 3-node governance flow + 3 color-matched single-line editorial lines
        date_seal = _editorial_line(
            "17 كانون الأول 2026",
            GOLD,
            max_width=6.80,
            size=SIZE.subhead,
            color=C.GOLD_LIGHT,
        )

        def _gov_node_3d(col: str) -> Cylinder:
            cyl = Cylinder(radius=0.25, height=0.20, fill_color=col, fill_opacity=0.96, stroke_width=0)
            cyl.set_shade_in_3d(False)
            _apply_tilt(cyl, (24, 0))
            _mark_lint_ignore(cyl)
            return cyl

        n_committee = _gov_node_3d(GOLD)
        n_framework = _gov_node_3d(SKY)
        n_law_gap = _gov_node_3d(CORAL)
        link_approved = _mark_lint_ignore(Line(LEFT * 0.85, RIGHT * 0.85, color=GOLD, stroke_width=3.2))
        link_missing = _mark_lint_ignore(
            DashedLine(LEFT * 0.85, RIGHT * 0.85, color=CORAL, stroke_width=3.2, dash_length=0.14)
        )
        gov_pkt = _mark_lint_ignore(Dot(link_approved.get_center(), radius=0.08, color=CREAM))
        gov_pkt.set_stroke(GOLD, width=2.5)
        gov_row = rtl_row(n_committee, VGroup(link_approved, gov_pkt), n_framework, link_missing, n_law_gap, buff=0.14)
        gov_plinth = plinth_3d(5.20, GOLD, height=0.07, depth=0.22, fill_opacity=0.72, tilt_deg=(16, 0))
        gov_diagram = _centered_stack(gov_row, gov_plinth, buff=0.10)

        committee_line = _editorial_line(
            DATA_GOVERNANCE_COMMITTEE_AR,
            GOLD,
            max_width=7.10,
            size=SIZE.body,
            color=C.GOLD_LIGHT,
        )
        framework_line = _editorial_line(
            DATA_GOVERNANCE_FRAMEWORK_AR,
            SKY,
            max_width=7.10,
            size=SIZE.body,
            color=CREAM,
        )
        gap_line = _editorial_line(
            "إطار إداري… بلا قانون عام",
            CORAL,
            max_width=7.10,
            size=SIZE.body,
            color="#FFD6DE",
        )
        editorial_block = rtl_stack(committee_line, framework_line, gap_line, buff=0.22, aligned_edge=RIGHT)
        left_col = rtl_stack(date_seal, gov_diagram, editorial_block, buff=0.30, aligned_edge=RIGHT)

        hdr, left_col = layout_portrait_shot(
            g,
            chair,
            title_mob,
            left_col,
            accent=GOLD,
            portrait_gap=0.52,
            title_gap=0.46,
        )
        _fg = [
            ("float", gov_diagram, {"amp": 0.03, "freq": 1.6}),
            ("pulse", n_law_gap, {"base_opacity": 0.78, "amp": 0.20, "freq": 2.2}),
        ]
        cine(
            self,
            p,
            None,
            [
                (hdr, "rise"),
                (chair_portrait, "grow"),
                (chair_caption, "rise"),
                (date_seal, "pop"),
                (gov_diagram, "create"),
                (committee_line, "rise"),
                (framework_line, "rise"),
                (gap_line, "rise"),
            ],
            fg_motion=_fg,
            hold=0.0,
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        MoveAlongPath(gov_pkt, link_approved),
                        Indicate(date_seal.bar, scale_factor=1.18, color=GOLD),
                    ],
                    1.00,
                    EASE.expressive,
                ),
                (
                    [
                        Wiggle(n_law_gap, scale_value=1.12, rotation_angle=0.06, n_wiggles=3),
                        ShowPassingFlash(link_approved.copy().set_color(CREAM), time_width=0.45),
                    ],
                    0.90,
                    EASE.standard,
                ),
            ],
            fg_motion=_fg,
        )
