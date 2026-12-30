"""Chapter 8 (S54-S65) — ministry structure & institutional transfer choreography.

Rich documentary motion-graphics build: concrete Manim visual objects in every shot
(convergence networks, radial org-chart wheels, 3D architectural pillars, government
portal windows, mechanical balance scales, interlocking toothed gears, roof trusses,
official decree vs browser redaction mockups, workforce node grids) paired with
continuous multi-layered Manim animations (MoveAlongPath data packets, Rotate gears,
ValueTracker beam oscillations, DecimalNumber counters, ShowPassingFlash circuits).
"""
from __future__ import annotations

from functools import partial
import math

import numpy as np
from episode_facts import (
    CABINET_DECISION_AR,
    MERGED_ENTITIES_CAVEAT_AR,
    MERGED_ENTITIES_COUNT,
    MERGED_ENTITIES_COUNT_AR,
    MINISTRY_FIELDS_COUNT,
    MINISTRY_FIELDS_COUNT_AR,
    RESEARCH_AUTHORITY_STAFF_AR,
    RESEARCH_AUTHORITY_STAFF_CAVEAT_AR,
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
    Create,
    CubicBezier,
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
    ValueTracker,
    VGroup,
)

from chapters._helpers import (
    ar_paragraph,
    ar_title,
    ch08_plate as plate,
    cine_graph_hud as cine,
    rtl_grid,
    rtl_row,
    rtl_stack,
)
from components import ShotScene
from components.arabic import ar
from components.charts import animate_speedometer_gauge, speedometer_gauge
from components.layout import (
    centered_stack,
    counter_num as _counter_num,
    divider,
    labeled_visual,
    orbital_telemetry_ring,
    split_columns,
)
from components.realmedia import bg, card
from components.shot_helpers import (
    _pulse_seq,
    attach_fg_float,
    attach_fg_flow_packets,
    attach_fg_pulse,
    attach_fg_spin,
    play_rehook_beat as _play_rehook_beat,
)
from components.three_d import _apply_level_tilt, dossier_3d, frame_3d_safe, plinth_3d
from components.tokens import C, EASE, SIZE
from pipeline.common import CORAL, GOLD, SKY, TEAL, VIOLET

A = "ch08_10/"
CREAM = C.CREAM
SOFT = C.TEXT_SOFT
HAIRLINE = "#B8A6D9"
PANEL_BG = "#160C2E"
PANEL_ALT = "#1E113D"

play_rehook_beat = partial(
    _play_rehook_beat,
    cue_key="rehook.ch08_turning_point",
    text="نقطة التحوّل بالقصة",
    accent=GOLD,
    icon_name="lightning-charge-fill",
    bottom_buff=1.55,
)


def _make_gear(
    radius: float = 0.85,
    teeth: int = 10,
    color: str = GOLD,
    inner_radius: float = 0.34,
) -> VGroup:
    """Build a crisp mechanical toothed gear with hub and radial spokes."""
    pts: list[np.ndarray] = []
    r_in = radius * 0.84
    r_out = radius * 1.06
    step = 2.0 * math.pi / teeth
    for i in range(teeth):
        a0 = i * step
        a1 = a0 + step * 0.22
        a2 = a0 + step * 0.34
        a3 = a0 + step * 0.66
        a4 = a0 + step * 0.78
        for ang, rad in ((a0, r_in), (a1, r_in), (a2, r_out), (a3, r_out), (a4, r_in)):
            pts.append(np.array([rad * math.cos(ang), rad * math.sin(ang), 0.0]))
    body = Polygon(
        *pts,
        color=color,
        fill_color=color,
        fill_opacity=0.22,
        stroke_color=color,
        stroke_width=3.2,
    )
    hub = Circle(
        radius=inner_radius,
        color=color,
        fill_color=PANEL_BG,
        fill_opacity=0.96,
        stroke_width=3.0,
    )
    center_pin = Circle(radius=inner_radius * 0.36, color=color, fill_color=color, fill_opacity=0.95, stroke_width=0)
    spokes = VGroup()
    for k in range(4):
        ang = k * math.pi / 2.0
        spokes.add(
            Line(
                np.array([inner_radius * math.cos(ang), inner_radius * math.sin(ang), 0.0]),
                np.array([r_in * 0.92 * math.cos(ang), r_in * 0.92 * math.sin(ang), 0.0]),
                color=color,
                stroke_width=2.4,
                stroke_opacity=0.78,
            )
        )
    return VGroup(body, spokes, hub, center_pin)


class S54NotFromZero(ShotScene):
    """Animated institutional convergence network feeding the Ministry Hub + 3 live counter pedestals."""

    def construct(self):
        p = plate("baghdad_nasa.jpg", darken=0.40, tint=0.52)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الوزارة ما انبنت من الصفر",
            accent=GOLD,
            title_size=SIZE.headline,
        )

        # RIGHT (Primary): Animated RTL Institutional Convergence Network (5 source nodes -> Ministry Hub)
        hub_outer = Circle(radius=1.16, color=GOLD, fill_color=PANEL_BG, fill_opacity=0.94, stroke_width=2.2)
        hub_orbit = Arc(radius=1.30, start_angle=0.2, angle=math.pi * 1.45, color=TEAL, stroke_width=2.8, stroke_opacity=0.82)
        hub_lbl = ar_title("الوزارة", size=40, color=C.GOLD_LIGHT, max_width=1.78, alignment="CENTER", strict_single_line=True)
        hub_lbl.match_x(hub_outer).match_y(hub_outer)
        hub = VGroup(hub_orbit, hub_outer, hub_lbl)

        entity_specs = [
            ("التحول", TEAL),
            ("الذكاء", VIOLET),
            ("الأمن", CORAL),
            ("البيانات", SKY),
            ("البحث", GOLD),
        ]
        sat_rows = VGroup()
        sat_dots = []
        for name, col in entity_specs:
            node_bg = Circle(radius=0.14, color=col, fill_color=PANEL_ALT, fill_opacity=0.95, stroke_width=2.6)
            node_core = Dot(point=node_bg.get_center(), radius=0.055, color=col)
            nd = VGroup(node_bg, node_core)
            n_lbl = ar_title(name, size=SIZE.body, color=CREAM, max_width=1.95, alignment="RIGHT", strict_single_line=True, weight="NORMAL")
            sat_rows.add(rtl_row(n_lbl, nd, buff=0.14))
            sat_dots.append((nd, col))
        sat_rows.arrange(DOWN, buff=0.16, aligned_edge=LEFT)
        hub.next_to(sat_rows, LEFT, buff=0.66)

        links = VGroup()
        pulse_dots = VGroup()
        for nd, col in sat_dots:
            p0 = nd.get_left()
            p1 = hub_outer.get_right() + np.array([0.0, (p0[1] - hub_outer.get_y()) * 0.25, 0.0])
            c1 = p0 + LEFT * 0.28
            c2 = p1 + RIGHT * 0.28
            curve = CubicBezier(p0, c1, c2, p1, color=col, stroke_width=2.8, stroke_opacity=0.84)
            links.add(curve)
            pdot = Dot(point=curve.point_from_proportion(0.5), radius=0.07, color=col)
            pulse_dots.add(pdot)

        network_diag = VGroup(links, pulse_dots, hub, sat_rows)

        # LEFT (Secondary): 3 Concrete 3D Metric Pedestals (5 جهات | 7 مجالات | ؟ شركة) + Boxless Decree Footer
        def _pedestal(val_str: str, lbl_str: str, accent: str, numeric_val: int | None = None) -> VGroup:
            bar_base = Prism(dimensions=[1.10, 0.18, 0.18], fill_color=accent, fill_opacity=0.95, stroke_width=0)
            bar_base.set_shade_in_3d(False)
            _apply_level_tilt(bar_base, 10)
            if numeric_val is not None:
                num_mob = _counter_num(numeric_val, num_decimal_places=0, size=64, color=accent)
            else:
                num_mob = ar(val_str, size=64, color=accent)
            lbl_mob = ar_title(lbl_str, size=SIZE.body, color=SOFT, max_width=1.80, alignment="CENTER", strict_single_line=True, weight="NORMAL")
            return VGroup(num_mob, bar_base, lbl_mob).arrange(DOWN, buff=0.16)

        p1 = _pedestal(MERGED_ENTITIES_COUNT_AR, "جهات", SKY, numeric_val=MERGED_ENTITIES_COUNT)
        p2 = _pedestal(MINISTRY_FIELDS_COUNT_AR, "مجالات", TEAL, numeric_val=MINISTRY_FIELDS_COUNT)
        p3 = _pedestal("؟", "شركة", CORAL, numeric_val=None)
        ped_row = rtl_row(p1, p2, p3, buff=0.40, aligned_edge=DOWN)

        decree = rtl_row(
            ar("قرار", size=SIZE.card_title, color=CREAM),
            ar(CABINET_DECISION_AR, size=SIZE.h1, color=C.GOLD_LIGHT),
            buff=0.22,
            aligned_edge=DOWN,
        )
        caveat_note = ar_title(
            MERGED_ENTITIES_CAVEAT_AR,
            size=SIZE.body,
            color=C.GOLD_LIGHT,
            max_width=4.6,
            alignment="RIGHT",
            strict_single_line=True,
            weight="NORMAL",
        )
        footer_row = rtl_stack(decree, caveat_note, buff=0.14, aligned_edge=RIGHT)
        left_panel = VGroup(ped_row, divider(color=GOLD, width=4.6, stroke_width=2.2, opacity=0.55), footer_row).arrange(DOWN, buff=0.28, aligned_edge=RIGHT)

        vdiv = divider(color=HAIRLINE, height=max(network_diag.height, left_panel.height), orientation="v", stroke_width=1.4, opacity=0.38)
        main_layout = rtl_row(network_diag, vdiv, left_panel, buff=0.26, aligned_edge=ORIGIN)
        grid.place_in_body(main_layout, header_mob=hdr, gap=0.56)

        attach_fg_float(self, hub, amp=0.04, freq=1.5)
        attach_fg_pulse(self, hub_orbit, base_opacity=0.65, amp=0.22, freq=2.2)

        def go(scene):
            scene.play(
                Rotate(hub_orbit, angle=math.pi * 1.2, about_point=hub_outer.get_center(), run_time=1.35, rate_func=EASE.standard),
                *[
                    MoveAlongPath(d, lnk, run_time=1.25, rate_func=EASE.enter)
                    for d, lnk in zip(pulse_dots, links)
                ],
                LaggedStart(
                    *[ShowPassingFlash(lnk.copy().set_stroke(GOLD, width=5.0), time_width=0.45) for lnk in links],
                    lag_ratio=0.12,
                    run_time=1.30,
                ),
            )
            scene.play(
                Flash(hub_outer.get_center(), color=GOLD, line_length=0.24, flash_radius=0.95, run_time=0.55),
                _pulse_seq((p1, p2, p3), scale=1.08, run_time=0.95),
            )

        cine(
            self,
            p,
            hdr,
            [network_diag, vdiv, left_panel],
            motion=go,
            place_head=False,
            fg_motion=[("float", network_diag, {"amp": 0.03, "freq": 1.4})],
        )


class S55SevenDirectorates(ShotScene):
    """Radial org-chart wheel (7 directorates in 3 sectors) + 3D architectural pillars."""

    def construct(self):
        p = plate("s55_seven_directorates_org.jpg", darken=0.38, tint=0.54)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "سبع مجالات بثلاث مجموعات",
            accent=GOLD,
            title_size=60,
        )

        # RIGHT: Radial Org-Chart Wheel (3 color-coded sectors: 3/7 TEAL, 2/7 SKY, 2/7 CORAL)
        sector_specs = [
            ("المالية", 3, TEAL, ["اقتصاد", "دفع", "حوكمة"]),
            ("التقنية", 2, SKY, ["الذكاء", "الابتكار"]),
            ("الحماية", 2, CORAL, ["السيبراني", "البيانات"]),
        ]
        wheel_arcs = VGroup()
        wheel_nodes = VGroup()
        start_a = math.pi / 2.0
        for _name, count, col, _items in sector_specs:
            span = -2.0 * math.pi * (count / 7.0)
            sec = AnnularSector(
                inner_radius=1.24,
                outer_radius=1.46,
                angle=span * 0.94,
                start_angle=start_a + span * 0.03,
                fill_color=col,
                fill_opacity=0.86,
                stroke_color=PANEL_BG,
                stroke_width=2.0,
            )
            wheel_arcs.add(sec)
            for k in range(count):
                a_dot = start_a + span * ((k + 0.5) / count)
                pt = np.array([1.68 * math.cos(a_dot), 1.68 * math.sin(a_dot), 0.0])
                spoke = Line(
                    np.array([1.46 * math.cos(a_dot), 1.46 * math.sin(a_dot), 0.0]),
                    pt,
                    color=col,
                    stroke_width=2.5,
                )
                dot = Circle(arc_center=pt, radius=0.10, color=col, fill_color=col, fill_opacity=0.95, stroke_width=0)
                wheel_nodes.add(VGroup(spoke, dot))
            start_a += span

        orbit_ring = Arc(radius=1.84, start_angle=0.0, angle=math.pi * 1.65, color=GOLD, stroke_width=2.4, stroke_opacity=0.72)
        hub_bg = Circle(radius=0.82, color=GOLD, fill_color=PANEL_BG, fill_opacity=0.98, stroke_width=3.0)
        hub_core = Circle(arc_center=hub_bg.get_center(), radius=0.26, color=GOLD, fill_color=GOLD, fill_opacity=0.90, stroke_width=0)
        wheel_ring = VGroup(orbit_ring, wheel_arcs, wheel_nodes, hub_bg, hub_core).scale(0.96)
        wheel_lbl = ar_title(f"{MINISTRY_FIELDS_COUNT_AR} مجالات", size=SIZE.card_title, color=C.GOLD_LIGHT, max_width=4.0, alignment="CENTER", strict_single_line=True)
        wheel = VGroup(wheel_ring, wheel_lbl).arrange(DOWN, buff=0.22)

        # LEFT: 3 Stepped 3D Architectural Pillars with crisp accented group labels & lighter secondary copy
        pillar_rows = VGroup()
        pillar_prisms = []
        _label_colors = {TEAL: C.TEAL_LIGHT, SKY: "#B8E6FF", CORAL: "#FFD6DE"}
        for name, count, col, items in sector_specs:
            bar_w = 1.02 * count
            prism = Prism(dimensions=[bar_w, 0.16, 0.14], fill_color=col, fill_opacity=0.94, stroke_width=0)
            prism.set_shade_in_3d(False)
            pillar_prisms.append(prism)
            h_lbl = ar_title(name, size=SIZE.card_title, color=_label_colors[col], max_width=2.8, alignment="RIGHT", strict_single_line=True)
            item_str = " · ".join(items)
            i_lbl = ar_title(item_str, size=SIZE.body, color=CREAM, max_width=6.2, alignment="RIGHT", strict_single_line=True, weight="NORMAL")
            top_line = rtl_row(h_lbl, prism, buff=0.34)
            block = rtl_stack(top_line, i_lbl, buff=0.18, aligned_edge=RIGHT)
            pillar_rows.add(block)
        pillar_rows.arrange(DOWN, buff=0.38, aligned_edge=RIGHT)

        vdiv = divider(color=HAIRLINE, height=max(wheel.height, pillar_rows.height), orientation="v", stroke_width=1.4, opacity=0.38)
        layout = rtl_row(wheel, vdiv, pillar_rows, buff=0.68, aligned_edge=ORIGIN)
        grid.place_in_body(layout, header_mob=hdr, gap=0.42)

        def go(scene):
            scene.play(
                Rotate(orbit_ring, angle=-math.pi * 1.1, about_point=hub_bg.get_center(), run_time=1.3, rate_func=EASE.standard),
                LaggedStart(
                    *[Indicate(sec, color=GOLD, scale_factor=1.08) for sec in wheel_arcs],
                    lag_ratio=0.25,
                    run_time=1.2,
                ),
            )
            scene.play(_pulse_seq(pillar_rows, scale=1.05, run_time=0.9))
            play_rehook_beat(scene, cue_key="rehook.ch08_turning_point")

        cine(
            self,
            p,
            hdr,
            [wheel, vdiv, pillar_rows],
            motion=go,
            place_head=False,
            fg_motion=[("float", wheel, {"amp": 0.03, "freq": 1.4})],
        )


class S56TheCompany(ShotScene):
    """Realistic Government System Portal Window + Animated Institutional Blueprint Transfer Schematic."""

    def construct(self):
        p = bg(
            "ch11_14/baghdad_view_crop.jpg",
            darken=0.34,
            tint=0.52,
            scrims=(("top", 0.92, 0.42), ("bottom", 0.92, 0.52)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الشركة العامة للأنظمة",
            accent=GOLD,
            title_size=60,
        )

        # RIGHT: Realistic Government Portal Window wrapping HQ photo + live status bar
        win_dots = VGroup(
            Dot(radius=0.065, color=CORAL),
            Dot(radius=0.065, color=GOLD),
            Dot(radius=0.065, color=TEAL),
        ).arrange(RIGHT, buff=0.12)
        url_pill = RoundedRectangle(
            corner_radius=0.08, width=2.85, height=0.22,
            fill_color=PANEL_BG, fill_opacity=0.95, stroke_color=TEAL, stroke_width=1.6,
        )
        top_controls = VGroup(win_dots, url_pill).arrange(RIGHT, buff=0.95)
        top_bar = RoundedRectangle(
            corner_radius=0.12,
            width=4.75,
            height=0.44,
            fill_color=PANEL_ALT,
            fill_opacity=0.98,
            stroke_width=0,
        )
        top_controls.match_x(top_bar).match_y(top_bar)
        top_strip = VGroup(top_bar, top_controls)

        photo = card(
            A + "office_night_fix.jpg",
            width=4.30,
            ratio=0.62,
            darken=0.95,
            tint=0.06,
            rim=(240, 180, 41),
        )
        photo.next_to(top_strip, DOWN, buff=0.18).match_x(top_bar)
        win_content = Group(top_strip, photo)
        win_frame = RoundedRectangle(
            corner_radius=0.18,
            width=4.95,
            height=3.75,
            fill_color=PANEL_BG,
            fill_opacity=0.92,
            stroke_color=GOLD,
            stroke_width=2.8,
        ).match_x(win_content).match_y(win_content)
        scan_line = Line(
            photo.get_left() + RIGHT * 0.16,
            photo.get_right() + LEFT * 0.16,
            color=TEAL,
            stroke_width=3.2,
            stroke_opacity=0.85,
        ).match_y(photo)
        portal_window = Group(win_frame, win_content, scan_line)

        # LEFT: Animated Asset Transfer Blueprint Schematic
        bp_head = ar_title("شنو ينتقل فعلياً؟", size=SIZE.card_title, color="#FFC8D4", max_width=5.3, alignment="RIGHT", strict_single_line=True)
        rows = VGroup()
        pipe_lines = VGroup()
        packet_dots = VGroup()
        for label_txt, col in (("الملاكات", SKY), ("الأصول", GOLD), ("المقرات", CORAL)):
            pipe_vis = DashedLine(np.array([0.0, 0.0, 0.0]), LEFT * 1.55, color=col, stroke_width=3.0, dash_length=0.14)
            pipe_path = Line(np.array([0.0, 0.0, 0.0]), LEFT * 1.55, stroke_opacity=0.0)
            pipe = VGroup(pipe_vis, pipe_path)
            q_txt = ar("؟", size=48, color="#FFC8D4")
            lbl = ar_title(label_txt, size=SIZE.body, color=CREAM, max_width=2.6, alignment="RIGHT", strict_single_line=True, weight="NORMAL")
            row = rtl_row(lbl, pipe, q_txt, buff=0.20, aligned_edge=ORIGIN)
            rows.add(row)
            pipe_lines.add(pipe_path)
            pdot = Dot(point=pipe_path.point_from_proportion(0.5), radius=0.07, color=GOLD)
            packet_dots.add(pdot)
        rows.arrange(DOWN, buff=0.28, aligned_edge=RIGHT)
        bp_note = ar_title("بلا جدول نقل", size=SIZE.body, color=SOFT, max_width=5.1, alignment="RIGHT", strict_single_line=True, weight="NORMAL")
        blueprint_col = VGroup(bp_head, divider(color=CORAL, width=4.9, stroke_width=2.6, opacity=0.75), rows, bp_note).arrange(DOWN, buff=0.22, aligned_edge=RIGHT)

        layout = rtl_row(portal_window, blueprint_col, buff=0.52, aligned_edge=ORIGIN)
        grid.place_in_body(layout, header_mob=hdr, gap=0.60)
        # Re-align scanline & packet dots after grid placement
        scan_line.match_x(photo).match_y(photo)
        for d, pipe in zip(packet_dots, pipe_lines):
            d.match_x(pipe).match_y(pipe)

        def go(scene):
            x_l = photo.get_left()[0] + 0.16
            x_r = photo.get_right()[0] - 0.16
            y_top = photo.get_top()[1] - 0.18
            y_bot = photo.get_bottom()[1] + 0.18
            scene.play(
                UpdateFromAlphaFunc(
                    scan_line,
                    lambda m, a: m.put_start_and_end_on(
                        [x_l, y_top - (y_top - y_bot) * abs(math.sin(a * math.pi)), 0.0],
                        [x_r, y_top - (y_top - y_bot) * abs(math.sin(a * math.pi)), 0.0],
                    ),
                    run_time=1.35,
                ),
                *[
                    MoveAlongPath(d, pipe, run_time=1.25, rate_func=EASE.standard)
                    for d, pipe in zip(packet_dots, pipe_lines)
                ],
            )
            scene.play(_pulse_seq(rows, scale=1.06, run_time=0.85))

        cine(
            self,
            p,
            hdr,
            [portal_window, blueprint_col, packet_dots],
            motion=go,
            place_head=False,
            fg_motion=[
                ("float", portal_window, {"amp": 0.03, "freq": 1.4}),
                ("pulse", packet_dots, {"base_opacity": 0.84, "amp": 0.14, "freq": 2.2}),
            ],
        )


class S57TransferScope(ShotScene):
    """Animated Mechanical Balance Scale + Live Swinging Uncertainty Speedometer Gauge (chains clear text)."""

    def construct(self):
        p = bg(
            A + "dawn_baghdad.jpg",
            darken=0.44,
            tint=0.48,
            scrims=(("top", 0.90, 0.42), ("bottom", 0.92, 0.52)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "كم ينتقل فعلياً؟",
            accent=GOLD,
            title_size=SIZE.headline,
        )

        # Center Speedometer Gauge
        center_gauge = speedometer_gauge(
            50,
            "غير معلنة",
            value_text="؟",
            is_percent=False,
            radius=1.30,
            size="hero",
            color=GOLD,
            value_size=64,
            label_size=SIZE.body,
        )

        def _build_pan(title_txt: str, sub_txt: str, accent: str) -> tuple[VGroup, VGroup]:
            """Pan assembly with a top suspension yoke frame cleanly ABOVE the Arabic text."""
            yoke_ring = Circle(radius=0.09, color=accent, fill_color=PANEL_BG, fill_opacity=1.0, stroke_width=2.8)
            yoke_bar = Line(LEFT * 1.48, RIGHT * 1.48, color=accent, stroke_width=2.4)
            yoke_bar.next_to(yoke_ring, DOWN, buff=0.04)
            yoke = VGroup(yoke_ring, yoke_bar)

            head_col = C.GOLD_LIGHT if accent == GOLD else "#FFD6DE"
            head = ar_title(title_txt, size=SIZE.card_title, color=head_col, max_width=3.6, alignment="CENTER", strict_single_line=True)
            sub = ar_title(sub_txt, size=SIZE.body, color=CREAM, max_width=4.2, alignment="CENTER", strict_single_line=True, weight="NORMAL")
            plate_3d = Prism(dimensions=[3.40, 0.18, 0.22], fill_color=accent, fill_opacity=0.94, stroke_width=0)
            plate_3d.set_shade_in_3d(False)
            _apply_level_tilt(plate_3d, 10)

            txt_stack = VGroup(head, sub).arrange(DOWN, buff=0.18)
            pan_grp = VGroup(yoke, txt_stack, plate_3d).arrange(DOWN, buff=0.22)
            pan_grp.anchor = yoke_ring
            return pan_grp, yoke_ring

        r_pan, r_anchor = _build_pan("كامل؟", "ملاكات وأصول", GOLD)
        l_pan, l_anchor = _build_pan("جزئي؟", "صلاحيات مجزّأة", CORAL)

        row = rtl_row(r_pan, center_gauge, l_pan, buff=0.38, aligned_edge=DOWN)

        # Mechanical balance beam spanning cleanly across the top, chaining ONLY to yoke top rings
        beam_y = max(r_pan.get_top()[1], l_pan.get_top()[1], center_gauge.get_top()[1]) + 0.34
        beam = Line(
            [l_pan.get_center()[0], beam_y, 0.0],
            [r_pan.get_center()[0], beam_y, 0.0],
            color=GOLD,
            stroke_width=2.4,
        )
        pivot = Circle(arc_center=beam.get_center(), radius=0.15, color=GOLD, fill_color=PANEL_BG, fill_opacity=1.0, stroke_width=3.5)
        chain_r = Line(beam.get_right(), r_anchor.get_top(), color=GOLD, stroke_width=3.0, stroke_opacity=0.88)
        chain_l = Line(beam.get_left(), l_anchor.get_top(), color=CORAL, stroke_width=3.0, stroke_opacity=0.88)
        scale_rig = VGroup(beam, chain_r, chain_l, pivot)

        assembly = Group(scale_rig, row)
        grid.place_in_body(assembly, header_mob=hdr, gap=0.44)

        attach_fg_pulse(self, pivot, base_opacity=0.85, amp=0.15, freq=2.0)

        def go(scene):
            tilt = ValueTracker(0.0)
            pivot_pt = pivot.get_center().copy()
            r_drop = max(0.18, beam.get_end()[1] - r_anchor.get_top()[1])
            l_drop = max(0.18, beam.get_start()[1] - l_anchor.get_top()[1])
            half_span = beam.get_length() / 2.0

            def _sync_scale(m, alpha):
                ang = 0.085 * math.sin(alpha * 2.0 * math.pi)
                dy = math.sin(ang) * half_span * 0.48
                beam.put_start_and_end_on(
                    pivot_pt + np.array([-half_span * math.cos(ang), -dy, 0.0]),
                    pivot_pt + np.array([half_span * math.cos(ang), dy, 0.0]),
                )
                r_pan.next_to(beam.get_end(), DOWN, buff=r_drop)
                l_pan.next_to(beam.get_start(), DOWN, buff=l_drop)
                chain_r.put_start_and_end_on(beam.get_end(), r_pan.anchor.get_top())
                chain_l.put_start_and_end_on(beam.get_start(), l_pan.anchor.get_top())

            scene.play(
                animate_speedometer_gauge(center_gauge, 78, start_value=22, run_time=0.75),
                UpdateFromAlphaFunc(scale_rig, _sync_scale, run_time=1.35, rate_func=EASE.standard),
            )
            scene.play(animate_speedometer_gauge(center_gauge, 50, start_value=78, run_time=0.65))
            _ = tilt

        cine(
            self,
            p,
            hdr,
            [scale_rig, r_pan, center_gauge, l_pan],
            motion=go,
            place_head=False,
            fg_motion=[("float", center_gauge, {"amp": 0.03, "freq": 1.4})],
        )


class S59WhereFrom(ShotScene):
    """3D Multi-Ministry Routing Hub (RIGHT) with exact row-aligned horizontal conduits from 5 source entities (LEFT)."""

    def construct(self):
        p = plate("ch11_14/baghdad_skyline.jpg", darken=0.42, tint=0.52)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "منين إجت الجهات الخمس؟",
            accent=GOLD,
            title_size=SIZE.headline,
        )

        # RIGHT (Primary): 3D Multi-Ministry Routing Hub with stacked level-tilted Prism plinths & orbital ring
        base_plinth = Prism(dimensions=[3.35, 0.26, 0.40], fill_color=PANEL_ALT, fill_opacity=0.96, stroke_width=0)
        base_plinth.set_shade_in_3d(False)
        _apply_level_tilt(base_plinth, 14)

        mid_core = Prism(dimensions=[2.65, 0.24, 0.32], fill_color=GOLD, fill_opacity=0.92, stroke_width=0)
        mid_core.set_shade_in_3d(False)
        _apply_level_tilt(mid_core, 14)

        top_cap = Prism(dimensions=[1.95, 0.18, 0.24], fill_color=TEAL, fill_opacity=0.92, stroke_width=0)
        top_cap.set_shade_in_3d(False)
        _apply_level_tilt(top_cap, 14)

        hub_tower = VGroup(top_cap, mid_core, base_plinth).arrange(DOWN, buff=0.10)
        hub_ring = orbital_telemetry_ring(radius=1.14, color=GOLD, accent=TEAL)
        hub_ring_grp = VGroup(hub_ring, hub_tower)
        hub_tower.match_x(hub_ring).match_y(hub_ring)

        hub_title = ar_title(
            "الوزارة الجديدة",
            size=SIZE.card_title,
            color=C.GOLD_LIGHT,
            max_width=4.1,
            alignment="CENTER",
            strict_single_line=True,
        )
        hub_sub = ar_title(
            f"{MERGED_ENTITIES_COUNT_AR} جهات منقولة",
            size=SIZE.body,
            color=CREAM,
            max_width=4.1,
            alignment="CENTER",
            strict_single_line=True,
            weight="NORMAL",
        )
        hub_caveat = ar_title(
            MERGED_ENTITIES_CAVEAT_AR,
            size=SIZE.body,
            color=C.GOLD_LIGHT,
            max_width=4.1,
            alignment="CENTER",
            strict_single_line=True,
            weight="NORMAL",
        )
        hub_assembly = VGroup(hub_ring_grp, hub_title, hub_sub, hub_caveat).arrange(DOWN, buff=0.18)
        frame_3d_safe(hub_assembly)

        # LEFT (Secondary): Clean boxless 2-group institutional routing list
        # Accented bolder group headers (46pt Bold) > smaller lighter-weight (28pt Normal <= 2/3) agency rows
        def _source_group(title: str, items: list[str], accent: str, title_col: str) -> tuple[VGroup, list[VGroup]]:
            t_mob = ar_title(
                title,
                size=SIZE.card_title,
                color=title_col,
                max_width=5.3,
                alignment="RIGHT",
                strict_single_line=True,
            )
            rows = [
                ar_title(
                    txt,
                    size=SIZE.body,
                    color=CREAM,
                    max_width=5.1,
                    alignment="RIGHT",
                    strict_single_line=True,
                    weight="NORMAL",
                )
                for txt in items
            ]
            stack = rtl_stack(t_mob, *rows, buff=0.14, aligned_edge=RIGHT)
            bar = divider(color=accent, height=stack.height + 0.08, orientation="v", stroke_width=2.6, opacity=0.95)
            return rtl_row(bar, stack, buff=0.22, aligned_edge=UP), rows

        pmo_grp, pmo_rows = _source_group(
            "رئاسة الوزراء",
            ["التحول الرقمي", "الذكاء الاصطناعي", "الأمن السيبراني"],
            TEAL,
            C.TEAL_LIGHT,
        )
        other_grp, other_rows = _source_group(
            "الأمن والتعليم",
            ["البيانات الجغرافية", "البحث العلمي"],
            GOLD,
            C.GOLD_LIGHT,
        )
        sources_col = rtl_stack(pmo_grp, other_grp, buff=0.34, aligned_edge=RIGHT)
        all_rows = [*pmo_rows, *other_rows]
        conduit_colors = (TEAL, TEAL, TEAL, GOLD, GOLD)

        # Placeholder routing slot between hub (RIGHT) and sources (LEFT)
        conduit_tracks = VGroup(*[
            Line(LEFT * 0.72, RIGHT * 0.72, color=col, stroke_width=3.2, stroke_opacity=0.84)
            for col in conduit_colors
        ])
        conduit_tracks.arrange(DOWN, buff=0.42)

        body = split_columns(hub_assembly, conduit_tracks, sources_col, buff=0.34, aligned_edge=ORIGIN)
        grid.place_in_body(body, header_mob=hdr, gap=0.38)

        # Route all 5 agency rows cleanly into a vertical collector bus -> single trunk directly into 3D hub_ring_grp
        x_left_end = float(sources_col.get_right()[0]) + 0.14
        x_right_end = float(hub_ring_grp.get_left()[0]) - 0.14
        x_bus = x_left_end + (x_right_end - x_left_end) * 0.52
        row_ys = [float(row_m.get_center()[1]) for row_m in all_rows]
        hub_y = float(hub_ring_grp.get_center()[1])
        bus_top = max(max(row_ys), hub_y)
        bus_bot = min(min(row_ys), hub_y)
        collector_bus = Line(
            [x_bus, bus_top, 0.0],
            [x_bus, bus_bot, 0.0],
            color=GOLD,
            stroke_width=2.4,
            stroke_opacity=0.85,
        )
        main_trunk = Arrow(
            [x_bus, hub_y, 0.0],
            [x_right_end, hub_y, 0.0],
            color=GOLD,
            stroke_width=2.6,
            buff=0.0,
            max_tip_length_to_length_ratio=0.28,
        )
        flow_pkts = VGroup()
        for ln, ry, col in zip(conduit_tracks, row_ys, conduit_colors):
            ln.put_start_and_end_on([x_left_end, ry, 0.0], [x_bus, ry, 0.0])
            pkts = attach_fg_flow_packets(self, ln, color=col, count=1, radius=0.055, speed=0.60)
            flow_pkts.add(pkts)
        trunk_pkts = attach_fg_flow_packets(self, main_trunk, color=GOLD, count=2, radius=0.06, speed=0.62)
        flow_pkts.add(trunk_pkts)
        bus_grp = VGroup(conduit_tracks, collector_bus, main_trunk)

        attach_fg_float(self, hub_ring_grp, amp=0.04, freq=1.6)
        attach_fg_spin(self, hub_ring, rate=0.42)
        attach_fg_pulse(self, hub_ring[0], base_opacity=0.45, amp=0.25, freq=2.2)

        def go(scene):
            scene.play(
                LaggedStart(
                    *[ShowPassingFlash(ln.copy().set_stroke(CREAM, width=5.5), time_width=0.45) for ln in conduit_tracks],
                    lag_ratio=0.12,
                    run_time=1.15,
                ),
                ShowPassingFlash(collector_bus.copy().set_stroke(CREAM, width=5.5), time_width=0.45, run_time=1.15),
                ShowPassingFlash(main_trunk.copy().set_stroke(CREAM, width=6.0), time_width=0.50, run_time=1.15),
                LaggedStart(
                    *[Indicate(r, color=GOLD, scale_factor=1.05) for r in all_rows],
                    lag_ratio=0.10,
                    run_time=1.25,
                ),
            )
            scene.play(Indicate(hub_title, color=GOLD, scale_factor=1.06, run_time=0.55))

        cine(
            self,
            p,
            hdr,
            [hub_assembly, bus_grp, flow_pkts, sources_col],
            motion=go,
            place_head=False,
            fg_motion=[
                ("float", hub_assembly, {"amp": 0.03, "freq": 1.4}),
                ("pulse", flow_pkts, {"base_opacity": 0.84, "amp": 0.14, "freq": 2.2}),
            ],
        )


class S60StandaloneOrMerged(ShotScene):
    """Animated Interlocking Toothed Mechanical Gears over Clean Boxless Split Columns (جهات قائمة vs مدموجة؟)."""

    def construct(self):
        p = plate("ch11_14/s93_digital_transform_hub.jpg", darken=0.46, tint=0.44)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "دائرة وحدها لو مدموجة؟",
            accent=GOLD,
            title_size=SIZE.headline,
        )

        # Center-top Interlocking Mechanical Gears Assembly
        gear_r = _make_gear(radius=0.76, teeth=10, color=VIOLET, inner_radius=0.28)
        gear_l = _make_gear(radius=0.64, teeth=8, color=GOLD, inner_radius=0.24)
        gear_l.next_to(gear_r, LEFT, buff=-0.06)
        gear_l.rotate(math.pi / 8.0)
        gears_assembly = VGroup(gear_r, gear_l)

        # Clean boxless split columns (zero RoundedRectangle cards or sharp top_strip bleed)
        def _split_col(title: str, line1: str, line2: str, title_col: str, accent: str) -> VGroup:
            t_mob = ar_title(
                title,
                size=SIZE.card_title,
                color=title_col,
                max_width=4.80,
                alignment="RIGHT",
                strict_single_line=True,
            )
            rule = divider(color=accent, width=4.60, stroke_width=2.6, opacity=0.80)
            b1 = ar_title(
                line1,
                size=SIZE.body,
                color=CREAM,
                max_width=4.80,
                alignment="RIGHT",
                strict_single_line=True,
                weight="NORMAL",
            )
            b2 = ar_title(
                line2,
                size=SIZE.body,
                color=SOFT,
                max_width=4.80,
                alignment="RIGHT",
                strict_single_line=True,
                weight="NORMAL",
            )
            txt = rtl_stack(t_mob, rule, b1, b2, buff=0.22, aligned_edge=RIGHT)
            bar = divider(color=accent, height=txt.height, orientation="v", stroke_width=2.6, opacity=0.95)
            return rtl_row(bar, txt, buff=0.22, aligned_edge=UP)

        r_col = _split_col("جهات قائمة", "الذكاء والأمن السيبراني", "بملاكات وهياكل مستقلة", "#E2D9FF", VIOLET)
        l_col = _split_col("مدموجة؟", "البيانات والابتكار", "بهيكل غير منشور بعد", C.GOLD_LIGHT, GOLD)
        vdiv = divider(color=HAIRLINE, height=max(r_col.height, l_col.height) + 0.10, orientation="v", stroke_width=1.4, opacity=0.38)
        cols_row = rtl_row(r_col, vdiv, l_col, buff=0.38, aligned_edge=UP)

        body = VGroup(gears_assembly, cols_row).arrange(DOWN, buff=0.36)
        grid.place_in_body(body, header_mob=hdr, gap=0.36)

        attach_fg_spin(self, gear_r, rate=0.45)
        attach_fg_spin(self, gear_l, rate=-0.56)

        def go(scene):
            scene.play(
                Rotate(gear_r, angle=math.pi * 0.8, about_point=gear_r.get_center(), run_time=1.5, rate_func=EASE.standard),
                Rotate(gear_l, angle=-math.pi * 1.0, about_point=gear_l.get_center(), run_time=1.5, rate_func=EASE.standard),
                Indicate(gear_l, color=CORAL, scale_factor=1.08, run_time=1.0),
            )
            scene.play(_pulse_seq((r_col, l_col), scale=1.04, run_time=0.85))

        cine(
            self,
            p,
            hdr,
            [gears_assembly, cols_row],
            motion=go,
            place_head=False,
            fg_motion=[("float", gears_assembly, {"amp": 0.03, "freq": 1.5})],
        )


class S61ToolsExisted(ShotScene):
    """Concrete 3D Architectural Roof Truss uniting 5 3D tool monoliths -> Converged Circuit (تكامل) vs Clashing Blocks (ازدواجية)."""

    def construct(self):
        p = plate("bridge_night.jpg", darken=0.56, tint=0.52)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "أدوات موجودة بسقف واحد",
            accent=GOLD,
            title_size=60,
        )

        # Concrete 3D Architectural Roof Truss (3D gold beam + pitched rafters)
        beam_w = 10.4
        roof_beam = plinth_3d(beam_w, GOLD, height=0.08, depth=0.22, fill_opacity=0.95, tilt_deg=(14, 0))
        apex = UP * 0.56
        rafter_l = Line(roof_beam.get_left() + UP * 0.04, apex, color=GOLD, stroke_width=2.4, stroke_opacity=0.90)
        rafter_r = Line(roof_beam.get_right() + UP * 0.04, apex, color=GOLD, stroke_width=2.4, stroke_opacity=0.90)
        truss = VGroup(rafter_l, rafter_r, roof_beam)

        # 5 concrete 3D extruded tool monoliths beneath the unified roof
        tool_specs = (
            ("التحول", TEAL, C.TEAL_LIGHT),
            ("الذكاء", VIOLET, C.TEXT_LAVENDER),
            ("الأمن", CORAL, "#FFC8D4"),
            ("البيانات", SKY, CREAM),
            ("البحث", GOLD, "#FFF0B8"),
        )
        tool_nodes = []
        for label, bar_col, txt_col in tool_specs:
            pillar = Prism(dimensions=[0.66, 0.34, 0.28], fill_color=bar_col, fill_opacity=0.92, stroke_width=0)
            pillar.set_shade_in_3d(False)
            _apply_level_tilt(pillar, 14)
            lbl = ar_title(label, size=SIZE.body, weight="NORMAL", color=txt_col, max_width=1.85, alignment="CENTER", strict_single_line=True)
            tool_nodes.append(labeled_visual(pillar, lbl, buff=0.10))
        tools_band = rtl_row(*tool_nodes, buff=0.42, aligned_edge=UP)
        roof_section = centered_stack(truss, tools_band, buff=0.16)

        # RIGHT: Concrete 3D Converged Core & Unified Circuit (تكامل)
        core_3d = Prism(dimensions=[1.25, 0.34, 0.36], fill_color=TEAL, fill_opacity=0.92, stroke_width=0)
        core_3d.set_shade_in_3d(False)
        _apply_level_tilt(core_3d, 14)
        c_lines = VGroup(
            Line(RIGHT * 1.45 + UP * 0.16, RIGHT * 0.65, color=TEAL, stroke_width=3.0),
            Line(RIGHT * 1.45, LEFT * 1.45, color=C.TEAL_LIGHT, stroke_width=2.4),
            Line(RIGHT * 1.45 + DOWN * 0.16, RIGHT * 0.65, color=TEAL, stroke_width=3.0),
        )
        r_viz = VGroup(c_lines, core_3d)
        r_head = ar_title("تكامل", size=SIZE.card_title, color=C.TEAL_LIGHT, max_width=4.80, alignment="RIGHT", strict_single_line=True)
        r_body = ar_title("أدوار واضحة وموحدة", max_width=4.80, size=SIZE.body, color=CREAM, alignment="RIGHT", max_lines=1, strict_single_line=True, weight="NORMAL")
        right_col = rtl_stack(r_head, r_viz, r_body, buff=0.18, aligned_edge=RIGHT)

        # LEFT: Concrete 3D Clashing Blocks & Opposing Arrows (ازدواجية)
        blk_r = Prism(dimensions=[0.52, 0.34, 0.32], fill_color=CORAL, fill_opacity=0.90, stroke_width=0)
        blk_r.set_shade_in_3d(False)
        _apply_level_tilt(blk_r, 14)
        blk_l = Prism(dimensions=[0.52, 0.34, 0.32], fill_color="#FF8DA1", fill_opacity=0.90, stroke_width=0)
        blk_l.set_shade_in_3d(False)
        _apply_level_tilt(blk_l, 14)
        clash_r = Arrow(RIGHT * 0.80 + UP * 0.08, LEFT * 0.12 + UP * 0.08, color=CORAL, stroke_width=3.4, buff=0)
        clash_l = Arrow(LEFT * 0.80 + DOWN * 0.08, RIGHT * 0.12 + DOWN * 0.08, color=CORAL, stroke_width=3.4, buff=0)
        clash_grp = rtl_row(blk_r, VGroup(clash_r, clash_l), blk_l, buff=0.16)
        l_head = ar_title("ازدواجية", size=SIZE.card_title, color="#FFC8D4", max_width=4.80, alignment="RIGHT", strict_single_line=True)
        l_body = ar_title("تضارب مهام وعزلة", max_width=4.80, size=SIZE.body, color=CREAM, alignment="RIGHT", max_lines=1, strict_single_line=True, weight="NORMAL")
        left_col = rtl_stack(l_head, clash_grp, l_body, buff=0.18, aligned_edge=RIGHT)

        vdiv = divider(color=HAIRLINE, height=max(right_col.height, left_col.height) + 0.10, orientation="v", stroke_width=1.4, opacity=0.38)
        outcomes = split_columns(right_col, left_col, buff=0.46, aligned_edge=UP, divider=vdiv)

        body = centered_stack(roof_section, outcomes, buff=0.34)
        grid.place_in_body(body, header_mob=hdr, gap=0.36)

        def go(scene):
            scene.play(
                ShowPassingFlash(rafter_r.copy().set_stroke(CREAM, width=5.5), time_width=0.5, run_time=0.9),
                ShowPassingFlash(rafter_l.copy().set_stroke(CREAM, width=5.5), time_width=0.5, run_time=0.9),
                Indicate(core_3d, color=GOLD, scale_factor=1.08, run_time=0.9),
            )
            scene.play(
                *[ShowPassingFlash(ln.copy().set_stroke(CREAM, width=5.5), time_width=0.5) for ln in c_lines],
                clash_r.animate.shift(LEFT * 0.10),
                clash_l.animate.shift(RIGHT * 0.10),
                run_time=0.75,
                rate_func=EASE.expressive,
            )
            scene.play(
                clash_r.animate.shift(RIGHT * 0.10),
                clash_l.animate.shift(LEFT * 0.10),
                run_time=0.45,
                rate_func=EASE.standard,
            )

        cine(
            self,
            p,
            hdr,
            [roof_section, right_col, vdiv, left_col],
            motion=go,
            place_head=False,
            fg_motion=[("float", roof_section, {"amp": 0.025, "freq": 1.4})],
        )


class S62NameShrunk(ShotScene):
    """Concrete 3D Parliament Decree Dossier (RIGHT) vs Browser Chrome Redaction Mockup (LEFT)."""

    def construct(self):
        p = plate("s62_ministry_name_shrunk.jpg", darken=0.44, tint=0.52)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الاسم المختفي بالواجهة",
            accent=CORAL,
            title_size=SIZE.headline,
        )

        col_w = 4.80

        # RIGHT (Primary): Concrete 3D ISO A4 Parliament Decree Dossier + Full Name
        decree_3d = dossier_3d(
            width=1.22,
            cover_color=PANEL_ALT,
            page_color=CREAM,
            accent=GOLD,
            clause_lines=4,
            tilt_deg=(16, -20),
            bg=C.BG,
        )
        r_head = ar_title(
            "قرار البرلمان",
            size=SIZE.card_title,
            color=C.GOLD_LIGHT,
            max_width=col_w,
            alignment="RIGHT",
            strict_single_line=True,
        )
        r_rule = divider(color=GOLD, width=col_w, stroke_width=2.2, opacity=0.65)
        r_l1 = ar_title("الاقتصاد الرقمي", size=SIZE.body, color=CREAM, max_width=col_w, alignment="RIGHT", strict_single_line=True, weight="NORMAL")
        r_l2 = ar_title("والعلوم والتكنولوجيا", size=SIZE.body, color="#8DF9EA", max_width=col_w, alignment="RIGHT", strict_single_line=True, weight="NORMAL")
        r_status_bar = divider(color=TEAL, height=0.42, orientation="v", stroke_width=2.6, opacity=0.95)
        r_badge_lbl = ar_title("الاسم الكامل", size=SIZE.body, color=C.TEAL_LIGHT, max_width=4.0, alignment="RIGHT", strict_single_line=True, weight="NORMAL")
        r_badge = rtl_row(r_status_bar, r_badge_lbl, buff=0.18)
        r_text = rtl_stack(r_head, r_rule, r_l1, r_l2, r_badge, buff=0.20, aligned_edge=RIGHT)

        # LEFT (Secondary): Concrete Browser Window Frame (matching height of decree_3d) + Redacted Title
        browser_h = float(decree_3d.height)
        l_win = RoundedRectangle(
            corner_radius=0.12,
            width=2.85,
            height=browser_h,
            fill_color=PANEL_BG,
            fill_opacity=0.95,
            stroke_color=CORAL,
            stroke_width=2.2,
        )
        l_chrome = RoundedRectangle(
            corner_radius=0.08,
            width=2.62,
            height=0.34,
            fill_color="#2A164A",
            fill_opacity=0.96,
            stroke_width=0,
        ).next_to(l_win.get_top(), DOWN, buff=0.10).match_x(l_win)
        l_dots = VGroup(
            Dot(radius=0.05, color=CORAL),
            Dot(radius=0.05, color=GOLD),
            Dot(radius=0.05, color=TEAL),
        ).arrange(RIGHT, buff=0.09).next_to(l_chrome.get_left(), RIGHT, buff=0.14).match_y(l_chrome)
        l_url_pill = RoundedRectangle(
            corner_radius=0.06,
            width=1.60,
            height=0.16,
            fill_color=PANEL_BG,
            fill_opacity=0.92,
            stroke_color=HAIRLINE,
            stroke_width=1.0,
            stroke_opacity=0.45,
        ).next_to(l_chrome.get_right(), LEFT, buff=0.14).match_y(l_chrome)
        l_bar1 = Rectangle(width=2.10, height=0.12, fill_color=CREAM, fill_opacity=0.78, stroke_width=0)
        l_bar2 = Rectangle(width=1.75, height=0.12, fill_color=CORAL, fill_opacity=0.65, stroke_width=0)
        l_bar_x = Line(l_bar2.get_left() + LEFT * 0.08, l_bar2.get_right() + RIGHT * 0.08, color=CORAL, stroke_width=2.6)
        l_bar_x.intentional_strikethrough = True
        l_bars = VGroup(l_bar1, VGroup(l_bar2, l_bar_x)).arrange(DOWN, buff=0.22, aligned_edge=RIGHT)
        l_bars.next_to(l_chrome, DOWN, buff=0.34).match_x(l_win)
        browser_mockup = VGroup(l_win, l_chrome, l_dots, l_url_pill, l_bars)

        l_head = ar_title(
            "الموقع الرسمي",
            size=SIZE.card_title,
            color="#FFD6DE",
            max_width=col_w,
            alignment="RIGHT",
            strict_single_line=True,
        )
        l_rule = divider(color=CORAL, width=col_w, stroke_width=2.2, opacity=0.65)
        l_l1 = ar_title("الاقتصاد الرقمي", size=SIZE.body, color=CREAM, max_width=col_w, alignment="RIGHT", strict_single_line=True, weight="NORMAL")
        l_dropped = ar_title("والعلوم والتكنولوجيا", size=SIZE.body, color=SOFT, max_width=col_w, alignment="RIGHT", strict_single_line=True, weight="NORMAL")

        # Centered horizontal redaction strike-through bar across vertical midpoint of dropped phrase
        redact_bar = Line(
            l_dropped.get_left() + LEFT * 0.06,
            l_dropped.get_right() + RIGHT * 0.06,
            color=CORAL,
            stroke_width=2.8,
        ).next_to(l_dropped, ORIGIN, buff=0)
        redact_bar.intentional_strikethrough = True
        l_dropped_grp = VGroup(l_dropped, redact_bar)

        stamp_bar = divider(color=CORAL, height=0.42, orientation="v", stroke_width=2.6, opacity=0.95)
        stamp_lbl = ar_title("بدون العلوم", size=SIZE.body, color="#FFD6DE", max_width=4.0, alignment="RIGHT", strict_single_line=True, weight="NORMAL")
        stamp = rtl_row(stamp_bar, stamp_lbl, buff=0.18)

        l_text = rtl_stack(l_head, l_rule, l_l1, l_dropped_grp, stamp, buff=0.20, aligned_edge=RIGHT)

        vdiv = divider(color=HAIRLINE, height=max(decree_3d.height, browser_mockup.height) + max(r_text.height, l_text.height) + 0.32, orientation="v", stroke_width=1.4, opacity=0.38)
        icon_gap = 0.72
        col_gap = 0.46
        decree_3d.next_to(vdiv, RIGHT, buff=icon_gap)
        browser_mockup.next_to(vdiv, LEFT, buff=icon_gap)
        icon_row = Group(decree_3d, browser_mockup)
        icon_row.align_to(vdiv, UP)

        r_text.next_to(vdiv, RIGHT, buff=col_gap)
        l_text.next_to(vdiv, LEFT, buff=col_gap)
        r_text.next_to(icon_row, DOWN, buff=0.24, coor_mask=[0, 1, 0])
        l_text.next_to(icon_row, DOWN, buff=0.24, coor_mask=[0, 1, 0])

        decree_doc = Group(decree_3d, r_text)
        browser_doc = Group(browser_mockup, l_text)
        comp = Group(decree_doc, vdiv, browser_doc)
        grid.place_in_body(comp, header_mob=hdr, gap=0.34)
        self.divider = vdiv
        self.right_icon = decree_3d
        self.left_icon = browser_mockup

        attach_fg_pulse(self, redact_bar, base_opacity=0.85, amp=0.15, freq=2.4)

        def go(scene):
            scene.play(
                ShowPassingFlash(r_rule.copy().set_stroke(TEAL, width=4.8), time_width=0.45, run_time=0.95),
                Create(redact_bar, run_time=0.85, rate_func=EASE.expressive),
            )
            scene.play(
                Indicate(stamp, color=CORAL, scale_factor=1.10, run_time=0.75),
                Indicate(decree_3d.header_bar, color=GOLD, scale_factor=1.10, run_time=0.75),
            )

        cine(
            self,
            p,
            hdr,
            [decree_doc, vdiv, browser_doc],
            motion=go,
            place_head=False,
            fg_motion=[("float", decree_3d, {"amp": 0.03, "freq": 1.4})],
        )


class S65NotCosmetic(ShotScene):
    """Concrete 3D Workforce Monument (~4,000 staff) + Severed 3D Institutional Bridge with generous divider spacing."""

    def construct(self):
        p = plate("researcher_fix2.jpg", darken=0.50, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "اختفاء الاسم مو شكلي",
            accent=GOLD,
            title_size=60,
        )

        # RIGHT: Concrete 3D Stepped Workforce Monument + Cleanly Formatted 'حوالي 4,000 موظف وباحث'
        tier_base = plinth_3d(4.10, PANEL_ALT, height=0.10, depth=0.28, fill_opacity=0.96, tilt_deg=(14, 0))
        pillars_3d = VGroup()
        for _idx, (ph, col) in enumerate(((0.56, TEAL), (0.76, TEAL), (0.94, GOLD), (1.10, GOLD), (0.94, GOLD), (0.76, TEAL))):
            pr = Prism(dimensions=[0.46, ph, 0.34], fill_color=col, fill_opacity=0.92, stroke_width=0)
            pr.set_shade_in_3d(False)
            _apply_level_tilt(pr, 14)
            pillars_3d.add(pr)
        pillars_3d.arrange(LEFT, buff=0.16, aligned_edge=DOWN)
        pillars_3d.next_to(tier_base, UP, buff=0.04).match_x(tier_base)
        workforce_3d = VGroup(tier_base, pillars_3d)
        frame_3d_safe(workforce_3d)

        hero_line = ar_title(
            f"{RESEARCH_AUTHORITY_STAFF_AR} موظف وباحث",
            size=SIZE.card_title,
            color=C.GOLD_LIGHT,
            max_width=4.85,
            alignment="RIGHT",
            strict_single_line=True,
        )
        hero_caveat = ar_title(
            RESEARCH_AUTHORITY_STAFF_CAVEAT_AR,
            size=SIZE.body,
            color=CREAM,
            max_width=4.85,
            alignment="RIGHT",
            strict_single_line=True,
            weight="NORMAL",
        )
        r_text = rtl_stack(hero_line, hero_caveat, buff=0.22, aligned_edge=RIGHT)

        # LEFT: Concrete 3D Severed Institutional Bridge + Explanation
        l_head = ar_title("أهمية الاسم", size=SIZE.card_title, color=C.GOLD_LIGHT, max_width=4.75, alignment="RIGHT", strict_single_line=True)
        pier_r = Prism(dimensions=[0.72, 0.72, 0.36], fill_color=GOLD, fill_opacity=0.94, stroke_width=0)
        pier_r.set_shade_in_3d(False)
        _apply_level_tilt(pier_r, 14)
        pier_l = Prism(dimensions=[0.72, 0.72, 0.36], fill_color=CORAL, fill_opacity=0.92, stroke_width=0)
        pier_l.set_shade_in_3d(False)
        _apply_level_tilt(pier_l, 14)
        seg_r = Line(RIGHT * 0.72, RIGHT * 0.05, color=GOLD, stroke_width=2.6)
        gap_q = ar("؟", size=44, color=CREAM)
        seg_l = DashedLine(LEFT * 0.05, LEFT * 0.72, color=CORAL, stroke_width=2.4)
        link_diag = rtl_row(pier_r, seg_r, gap_q, seg_l, pier_l, buff=0.14)
        l_body = ar_paragraph(
            f"يربط {RESEARCH_AUTHORITY_STAFF_AR} موظف وباحث بالوزارة واختفى بلا تفسير",
            max_width=4.75,
            size=SIZE.body,
            color=CREAM,
            alignment="RIGHT",
            line_buff=0.20,
            weight="NORMAL",
        )
        l_text = rtl_stack(l_head, l_body, buff=0.22, aligned_edge=RIGHT)

        # Center vertical divider with paired visual icons on exact same Y and equal horizontal gap
        icon_gap = 0.56
        col_gap = 0.52
        vdiv = divider(color=HAIRLINE, height=max(workforce_3d.height, link_diag.height) + max(r_text.height, l_text.height) + 0.44, orientation="v", stroke_width=1.4, opacity=0.38)
        workforce_3d.next_to(vdiv, RIGHT, buff=icon_gap)
        link_diag.next_to(vdiv, LEFT, buff=icon_gap)
        link_diag.match_y(workforce_3d)
        icon_row = VGroup(workforce_3d, link_diag)
        icon_row.align_to(vdiv, UP)

        y_ref_txt = Line(LEFT * 0.01, RIGHT * 0.01, stroke_opacity=0).next_to(icon_row, DOWN, buff=0.34)
        r_text.next_to(vdiv, RIGHT, buff=col_gap).align_to(y_ref_txt, UP)
        l_text.next_to(vdiv, LEFT, buff=col_gap).align_to(y_ref_txt, UP)

        right_unit = VGroup(workforce_3d, r_text)
        left_unit = VGroup(link_diag, l_text)
        comp = VGroup(right_unit, vdiv, left_unit)
        grid.place_in_body(comp, header_mob=hdr, gap=0.44)
        self.divider = vdiv
        self.right_icon = workforce_3d
        self.left_icon = link_diag

        def go(scene):
            p_dot = Dot(point=seg_r.get_start(), radius=0.08, color=GOLD)
            scene.play(
                LaggedStart(*[Indicate(pr, color=CREAM, scale_factor=1.12) for pr in pillars_3d], lag_ratio=0.10, run_time=1.25),
                MoveAlongPath(p_dot, seg_r, run_time=0.95, rate_func=EASE.enter),
            )
            scene.play(
                Indicate(gap_q, color=CORAL, scale_factor=1.35, run_time=0.65),
                Flash(gap_q.get_center(), color=CORAL, line_length=0.20, flash_radius=0.35, run_time=0.55),
            )

        cine(
            self,
            p,
            hdr,
            [right_unit, vdiv, left_unit],
            motion=go,
            place_head=False,
            fg_motion=[("float", workforce_3d, {"amp": 0.03, "freq": 1.4})],
        )
