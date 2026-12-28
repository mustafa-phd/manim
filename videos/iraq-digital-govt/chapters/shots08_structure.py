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
from episode_facts import RESEARCH_AUTHORITY_STAFF_AR
from manim import (
    DOWN,
    LEFT,
    RIGHT,
    UP,
    AnnularSector,
    Arc,
    Arrow,
    Circle,
    Create,
    CubicBezier,
    DashedLine,
    DecimalNumber,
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
    Text,
    UpdateFromAlphaFunc,
    ValueTracker,
    VGroup,
)

from chapters._helpers import (
    ar_paragraph,
    ar_title,
    ch08_plate as plate,
    cine_graph_hud as cine,
    decree_chip,
    rtl_grid,
    rtl_row,
    rtl_stack,
)
from components import ShotScene
from components.arabic import ar
from components.badges import divider
from components.charts import animate_speedometer_gauge, speedometer_gauge
from components.realmedia import bg, card
from components.shot_helpers import (
    _pulse_seq,
    play_rehook_beat as _play_rehook_beat,
)
from components.tokens import C, EASE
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


def _ch08_hairline(height: float = 3.2, color: str = HAIRLINE, stroke_width: float = 2.2, opacity: float = 0.60) -> Line:
    return Line(UP * (height / 2.0), DOWN * (height / 2.0), color=color, stroke_width=stroke_width, stroke_opacity=opacity)


def _accent_bar(height: float, color: str, stroke_width: float = 5.0) -> Line:
    return Line(UP * (height / 2.0), DOWN * (height / 2.0), color=color, stroke_width=stroke_width, stroke_opacity=0.95)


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


def _packet_stream_anims(paths: list, color: str = GOLD, run_time: float = 1.25) -> list:
    """Create glowing MoveAlongPath dot animations + ShowPassingFlash along circuit paths."""
    anims = []
    for path in paths:
        dot = Dot(point=path.get_start(), radius=0.075, color=color).set_z_index(25)
        anims.append(MoveAlongPath(dot, path, run_time=run_time, rate_func=EASE.standard))
        anims.append(ShowPassingFlash(path.copy().set_stroke(color, width=5.5, opacity=0.95), time_width=0.45, run_time=run_time))
    return anims


class S54NotFromZero(ShotScene):
    """Animated institutional convergence network feeding the Ministry Hub + 3 live counter pedestals."""

    def construct(self):
        p = plate("baghdad_nasa.jpg", darken=0.40, tint=0.50)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الوزارة ما انبنت من الصفر",
            accent=GOLD,
            title_size=50,
        )

        # RIGHT: Animated RTL Institutional Convergence Network (5 source nodes -> Ministry Hub)
        hub_outer = Circle(radius=0.90, color=GOLD, fill_color=PANEL_BG, fill_opacity=0.92, stroke_width=3.5)
        hub_orbit = Arc(radius=1.02, start_angle=0.2, angle=math.pi * 1.45, color=TEAL, stroke_width=2.6, stroke_opacity=0.80)
        hub_lbl = ar_title("الوزارة", size=38, color=GOLD, max_width=1.80, alignment="CENTER", strict_single_line=True)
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
            node_core = Dot(point=node_bg.get_center(), radius=0.05, color=col)
            nd = VGroup(node_bg, node_core)
            n_lbl = ar_title(name, size=38, color=CREAM, max_width=1.90, alignment="RIGHT", strict_single_line=True)
            sat_rows.add(rtl_row(n_lbl, nd, buff=0.12))
            sat_dots.append((nd, col))
        sat_rows.arrange(DOWN, buff=0.16, aligned_edge=LEFT)
        hub.next_to(sat_rows, LEFT, buff=0.68)

        links = VGroup()
        pulse_dots = VGroup()
        for nd, col in sat_dots:
            p0 = nd.get_left()
            p1 = hub_outer.get_right() + np.array([0.0, (p0[1] - hub_outer.get_y()) * 0.25, 0.0])
            c1 = p0 + LEFT * 0.28
            c2 = p1 + RIGHT * 0.28
            curve = CubicBezier(p0, c1, c2, p1, color=col, stroke_width=2.8, stroke_opacity=0.82)
            links.add(curve)
            pdot = Dot(point=curve.point_from_proportion(0.5), radius=0.07, color=col)
            pulse_dots.add(pdot)

        network_diag = VGroup(links, pulse_dots, hub, sat_rows)

        # LEFT: 3 Concrete Metric Pedestals (5 جهات | 7 مجالات | ؟ شركة) + Decree footer
        def _pedestal(val_str: str, lbl_str: str, accent: str, numeric_val: int | None = None) -> VGroup:
            bar_base = Prism(dimensions=[1.12, 0.16, 0.16], fill_color=accent, fill_opacity=0.95, stroke_width=0)
            bar_base.set_shade_in_3d(False)
            if numeric_val is not None:
                num_mob = DecimalNumber(numeric_val, num_decimal_places=0, color=accent, font_size=58, mob_class=Text)
                num_mob._final_value = numeric_val
            else:
                num_mob = ar(val_str, size=58, color=accent)
            lbl_mob = ar_title(lbl_str, size=38, color=CREAM, max_width=2.00, alignment="CENTER", strict_single_line=True)
            return VGroup(num_mob, bar_base, lbl_mob).arrange(DOWN, buff=0.12)

        p1 = _pedestal("5", "جهات", SKY, numeric_val=5)
        p2 = _pedestal("7", "مجالات", TEAL, numeric_val=7)
        p3 = _pedestal("؟", "شركة", CORAL, numeric_val=None)
        ped_row = rtl_row(p1, p2, p3, buff=0.16, aligned_edge=DOWN)

        decree = decree_chip(size=38, num_size=42)
        source_note = ar_title("ضم 5 جهات قائمة", size=38, color=SKY, max_width=4.6, alignment="RIGHT", strict_single_line=True)
        footer_row = rtl_stack(source_note, decree, buff=0.14, aligned_edge=RIGHT)
        left_panel = VGroup(ped_row, divider(color=GOLD, width=4.6, stroke_width=2.2, opacity=0.55), footer_row).arrange(DOWN, buff=0.26, aligned_edge=RIGHT)

        vdiv = _ch08_hairline(height=3.45)
        main_layout = rtl_row(network_diag, vdiv, left_panel, buff=0.22)
        grid.place_in_body(main_layout, header_mob=hdr, gap=0.22)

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

        cine(self, p, None, [hdr, network_diag, vdiv, left_panel], motion=go)


class S55SevenDirectorates(ShotScene):
    """Radial org-chart wheel (7 directorates in 3 sectors) + 3D architectural pillars."""

    def construct(self):
        p = plate("s55_seven_directorates_org.jpg", darken=0.38, tint=0.54)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "سبع مجالات بثلاث مجموعات",
            accent=GOLD,
            title_size=50,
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
                inner_radius=0.94,
                outer_radius=1.46,
                angle=span * 0.94,
                start_angle=start_a + span * 0.03,
                fill_color=col,
                fill_opacity=0.86,
                stroke_color=PANEL_BG,
                stroke_width=3.0,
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
        wheel_ring = VGroup(orbit_ring, wheel_arcs, wheel_nodes, hub_bg, hub_core).scale(0.84)
        wheel_lbl = ar_title("7 مجالات", size=40, color=GOLD, max_width=3.2, alignment="CENTER", strict_single_line=True)
        wheel = VGroup(wheel_ring, wheel_lbl).arrange(DOWN, buff=0.18)

        # LEFT: 3 Stepped 3D Architectural Pillars with crisp group labels
        pillar_rows = VGroup()
        pillar_prisms = []
        for name, count, col, items in sector_specs:
            bar_w = 0.72 * count
            prism = Prism(dimensions=[bar_w, 0.32, 0.24], fill_color=col, fill_opacity=0.94, stroke_width=0)
            prism.set_shade_in_3d(False)
            pillar_prisms.append(prism)
            h_lbl = ar_title(name, size=42, color=col, max_width=2.2, alignment="RIGHT", strict_single_line=True)
            item_str = " · ".join(items)
            i_lbl = ar_title(item_str, size=38, color=CREAM, max_width=5.8, alignment="RIGHT", strict_single_line=True)
            top_line = rtl_row(h_lbl, prism, buff=0.28)
            block = rtl_stack(top_line, i_lbl, buff=0.14, aligned_edge=RIGHT)
            pillar_rows.add(block)
        pillar_rows.arrange(DOWN, buff=0.34, aligned_edge=RIGHT)

        vdiv = _ch08_hairline(height=3.80)
        layout = rtl_row(wheel, vdiv, pillar_rows, buff=0.44)
        grid.place_in_body(layout, header_mob=hdr, gap=0.22)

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

        cine(self, p, None, [hdr, wheel, vdiv, pillar_rows], motion=go)


class S56TheCompany(ShotScene):
    """Realistic Government System Portal Window + Animated Institutional Blueprint Transfer Schematic."""

    def construct(self):
        p = bg(
            A + "baghdad_clean.jpg",
            darken=0.28,
            tint=0.58,
            scrims=(("top", 0.92, 0.42), ("bottom", 0.92, 0.52)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الشركة العامة للأنظمة",
            accent=GOLD,
            title_size=48,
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
        top_bar = Rectangle(
            width=4.93,
            height=0.44,
            fill_color=PANEL_ALT,
            fill_opacity=0.98,
            stroke_width=0,
        )
        top_controls.match_x(top_bar).match_y(top_bar)
        top_strip = VGroup(top_bar, top_controls)

        photo = card(
            A + "office_night_fix.jpg",
            width=4.45,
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
            height=3.85,
            fill_color=PANEL_BG,
            fill_opacity=0.92,
            stroke_color=GOLD,
            stroke_width=2.8,
        ).match_x(top_bar).align_to(top_bar, UP)
        scan_line = Line(
            photo.get_left() + RIGHT * 0.16,
            photo.get_right() + LEFT * 0.16,
            color=TEAL,
            stroke_width=3.2,
            stroke_opacity=0.85,
        ).match_y(photo)
        portal_window = Group(win_frame, win_content, scan_line)

        # LEFT: Animated Asset Transfer Blueprint Schematic
        bp_head = ar_title("شنو ينتقل فعلياً؟", size=44, color=CORAL, max_width=5.1, alignment="RIGHT", strict_single_line=True)
        rows = VGroup()
        pipe_lines = VGroup()
        packet_dots = VGroup()
        for label_txt, col in (("الملاكات", SKY), ("الأصول", GOLD), ("المقرات", CORAL)):
            src_node = Circle(radius=0.14, color=col, fill_color=col, fill_opacity=0.92, stroke_width=0)
            pipe_vis = DashedLine(np.array([0.0, 0.0, 0.0]), LEFT * 1.45, color=col, stroke_width=3.0, dash_length=0.14)
            pipe_path = Line(np.array([0.0, 0.0, 0.0]), LEFT * 1.45, stroke_opacity=0.0)
            pipe = VGroup(pipe_vis, pipe_path)
            q_badge = Circle(radius=0.32, color=CORAL, fill_color=PANEL_BG, fill_opacity=0.96, stroke_width=2.6)
            q_txt = ar("؟", size=38, color=CORAL).match_x(q_badge).match_y(q_badge)
            q_node = VGroup(q_badge, q_txt)
            lbl = ar_title(label_txt, size=38, color=CREAM, max_width=2.6, alignment="RIGHT", strict_single_line=True)
            row = rtl_row(lbl, src_node, pipe, q_node, buff=0.18)
            rows.add(row)
            pipe_lines.add(pipe_path)
            pdot = Dot(point=pipe_path.point_from_proportion(0.5), radius=0.07, color=GOLD)
            packet_dots.add(pdot)
        rows.arrange(DOWN, buff=0.34, aligned_edge=RIGHT)
        bp_note = ar_title("بلا جدول نقل", size=38, color=SOFT, max_width=5.1, alignment="RIGHT", strict_single_line=True)
        blueprint_col = VGroup(bp_head, divider(color=CORAL, width=4.9, stroke_width=2.6, opacity=0.75), rows, bp_note).arrange(DOWN, buff=0.28, aligned_edge=RIGHT)

        layout = rtl_row(portal_window, blueprint_col, buff=0.52)
        grid.place_in_body(layout, header_mob=hdr, gap=0.20)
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

        cine(self, p, None, [hdr, portal_window, blueprint_col, packet_dots], motion=go)


class S57StaffWithoutAssets(ShotScene):
    """Animated Mechanical Balance Scale + Live Swinging Uncertainty Speedometer Gauge."""

    def construct(self):
        p = bg(
            A + "dawn_baghdad.jpg",
            darken=0.42,
            tint=0.46,
            scrims=(("top", 0.90, 0.42), ("bottom", 0.92, 0.52)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "شگد ينتقل فعلياً؟",
            accent=GOLD,
            title_size=50,
        )

        # Center Mechanical Balance Scale Beam + Pedestal integrated with Speedometer Gauge
        center_gauge = speedometer_gauge(
            50,
            "غير معلنة",
            value_text="؟",
            is_percent=False,
            radius=1.36,
            size="hero",
            color=GOLD,
            value_size=64,
            label_size=38,
        )

        # RIGHT pan: كامل؟ — نقل الملاكات والأصول
        r_head = ar_title("كامل؟", size=46, color=GOLD, max_width=3.8, alignment="CENTER", strict_single_line=True)
        r_sub = ar_title("ملاكات وأصول", size=38, color=CREAM, max_width=3.8, alignment="CENTER", strict_single_line=True)
        r_plate = Prism(dimensions=[3.10, 0.18, 0.22], fill_color=GOLD, fill_opacity=0.92, stroke_width=0)
        r_plate.set_shade_in_3d(False)
        r_pan = VGroup(r_head, r_sub, r_plate).arrange(DOWN, buff=0.14)

        # LEFT pan: جزئي؟ — صلاحيات مجزّأة
        l_head = ar_title("جزئي؟", size=46, color=CORAL, max_width=3.8, alignment="CENTER", strict_single_line=True)
        l_sub = ar_title("صلاحيات مجزّأة", size=38, color=CREAM, max_width=3.9, alignment="CENTER", strict_single_line=True)
        l_plate = Prism(dimensions=[3.10, 0.18, 0.22], fill_color=CORAL, fill_opacity=0.92, stroke_width=0)
        l_plate.set_shade_in_3d(False)
        l_pan = VGroup(l_head, l_sub, l_plate).arrange(DOWN, buff=0.14)

        row = rtl_row(r_pan, center_gauge, l_pan, buff=0.40)

        # Mechanical balance beam spanning cleanly across top of the scale
        beam_y = row.get_top()[1] + 0.26
        beam = Line(
            [l_pan.get_center()[0], beam_y, 0.0],
            [r_pan.get_center()[0], beam_y, 0.0],
            color=GOLD,
            stroke_width=5.5,
        )
        pivot = Circle(arc_center=beam.get_center(), radius=0.15, color=GOLD, fill_color=PANEL_BG, fill_opacity=1.0, stroke_width=3.5)
        chain_r = Line(beam.get_right(), r_pan.get_top() + UP * 0.05, color=GOLD, stroke_width=2.6, stroke_opacity=0.80)
        chain_l = Line(beam.get_left(), l_pan.get_top() + UP * 0.05, color=CORAL, stroke_width=2.6, stroke_opacity=0.80)
        scale_rig = VGroup(beam, chain_r, chain_l, pivot)

        assembly = Group(scale_rig, row)
        grid.place_in_body(assembly, header_mob=hdr, gap=0.16)

        def go(scene):
            tilt = ValueTracker(0.0)
            pivot_pt = pivot.get_center().copy()
            r_drop = beam.get_end()[1] - r_pan.get_top()[1]
            l_drop = beam.get_start()[1] - l_pan.get_top()[1]
            half_span = beam.get_length() / 2.0

            def _sync_scale(m, alpha):
                ang = 0.095 * math.sin(alpha * 2.0 * math.pi)
                dy = math.sin(ang) * half_span * 0.55
                beam.put_start_and_end_on(
                    pivot_pt + np.array([-half_span * math.cos(ang), -dy, 0.0]),
                    pivot_pt + np.array([half_span * math.cos(ang), dy, 0.0]),
                )
                r_pan.next_to(beam.get_end(), DOWN, buff=max(0.10, r_drop))
                l_pan.next_to(beam.get_start(), DOWN, buff=max(0.10, l_drop))
                chain_r.put_start_and_end_on(beam.get_end(), r_pan.get_top() + UP * 0.05)
                chain_l.put_start_and_end_on(beam.get_start(), l_pan.get_top() + UP * 0.05)

            scene.play(
                animate_speedometer_gauge(center_gauge, 78, start_value=22, run_time=0.75),
                UpdateFromAlphaFunc(scale_rig, _sync_scale, run_time=1.35, rate_func=EASE.standard),
            )
            scene.play(animate_speedometer_gauge(center_gauge, 50, start_value=78, run_time=0.65))
            _ = tilt

        cine(self, p, None, [hdr, scale_rig, r_pan, center_gauge, l_pan], motion=go)


class S59WhereFrom(ShotScene):
    """Animated 5-entity institutional convergence bus with glowing data packets streaming into the Ministry Hub."""

    def construct(self):
        p = plate("ch11_14/baghdad_skyline.jpg", darken=0.38, tint=0.50)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "منين إجت الجهات الخمس؟",
            accent=GOLD,
            title_size=50,
        )

        # Top 3D Ministry Hub Collector Bar
        hub_prism = Prism(dimensions=[10.6, 0.24, 0.20], fill_color=GOLD, fill_opacity=0.92, stroke_width=0)
        hub_prism.set_shade_in_3d(False)
        hub_lbl = ar_title("الوزارة الجديدة  ·  5 جهات منقولة", size=40, color=GOLD, max_width=10.4, alignment="CENTER", strict_single_line=True)
        hub = VGroup(hub_lbl, hub_prism).arrange(DOWN, buff=0.14)

        def _branch_col(title: str, items: list[str], accent: str) -> tuple[VGroup, list[Dot]]:
            t_mob = ar_title(title, size=42, color=accent, max_width=4.8, alignment="RIGHT", strict_single_line=True)
            rows = []
            node_dots = []
            for txt in items:
                nd = Circle(radius=0.13, color=accent, fill_color=accent, fill_opacity=0.95, stroke_width=0)
                lb = ar_title(txt, size=38, color=CREAM, max_width=4.8, alignment="RIGHT", strict_single_line=True)
                rows.append(rtl_row(nd, lb, buff=0.22))
                node_dots.append(nd)
            col_stack = rtl_stack(t_mob, *rows, buff=0.18, aligned_edge=RIGHT)
            bar = _accent_bar(col_stack.height + 0.10, accent)
            return rtl_row(bar, col_stack, buff=0.22, aligned_edge=UP), node_dots

        pmo_col, pmo_dots = _branch_col("رئاسة الوزراء", ["التحول الرقمي", "الذكاء الاصطناعي", "الأمن السيبراني"], TEAL)
        other_col, other_dots = _branch_col("الأمن والتعليم", ["البيانات الجغرافية", "البحث العلمي"], GOLD)

        vdiv = _ch08_hairline(height=max(pmo_col.height, other_col.height) + 0.10)
        branches = rtl_row(pmo_col, vdiv, other_col, buff=0.56, aligned_edge=UP)

        body = VGroup(hub, branches).arrange(DOWN, buff=0.42)
        grid.place_in_body(body, header_mob=hdr, gap=0.18)

        # Build animated convergence conduit arrows from each branch up to the Ministry hub
        y_hub_bot = hub_prism.get_bottom()[1] - 0.04
        conduit_r = Arrow(
            [pmo_col.get_center()[0], branches.get_top()[1] + 0.04, 0.0],
            [pmo_col.get_center()[0], y_hub_bot, 0.0],
            color=TEAL,
            stroke_width=4.5,
            buff=0.02,
        )
        conduit_l = Arrow(
            [other_col.get_center()[0], branches.get_top()[1] + 0.04, 0.0],
            [other_col.get_center()[0], y_hub_bot, 0.0],
            color=GOLD,
            stroke_width=4.5,
            buff=0.02,
        )
        p_r = Dot(point=conduit_r.point_from_proportion(0.5), radius=0.09, color=TEAL)
        p_l = Dot(point=conduit_l.point_from_proportion(0.5), radius=0.09, color=GOLD)
        conduits = VGroup(conduit_r, conduit_l, p_r, p_l)

        def go(scene):
            scene.play(
                MoveAlongPath(p_r, conduit_r, run_time=1.05, rate_func=EASE.enter),
                MoveAlongPath(p_l, conduit_l, run_time=1.05, rate_func=EASE.enter),
                ShowPassingFlash(conduit_r.copy().set_stroke(CREAM, width=6.0), time_width=0.5, run_time=1.05),
                ShowPassingFlash(conduit_l.copy().set_stroke(CREAM, width=6.0), time_width=0.5, run_time=1.05),
                LaggedStart(*[Indicate(d, color=GOLD, scale_factor=1.45) for d in (*pmo_dots, *other_dots)], lag_ratio=0.12, run_time=1.1),
            )
            scene.play(Indicate(hub_lbl, color=GOLD, scale_factor=1.06, run_time=0.55))

        cine(self, p, None, [hdr, hub, conduits, pmo_col, vdiv, other_col], motion=go)


class S60BuiltOnTransferred(ShotScene):
    """Animated Interlocking Toothed Mechanical Gears (جهات قائمة vs مدموجة؟)."""

    def construct(self):
        p = plate("servers_corridor.jpg", darken=0.44, tint=0.46)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "دائرة وحدها لو مدموجة؟",
            accent=GOLD,
            title_size=50,
        )

        # Center-top Interlocking Mechanical Gears Assembly
        gear_r = _make_gear(radius=0.92, teeth=10, color=VIOLET, inner_radius=0.34)
        gear_l = _make_gear(radius=0.78, teeth=8, color=GOLD, inner_radius=0.28)
        gear_l.next_to(gear_r, LEFT, buff=-0.08)
        gear_l.rotate(math.pi / 8.0)
        gears_assembly = VGroup(gear_r, gear_l)

        # RIGHT & LEFT crisp labels anchored beneath their corresponding gears
        r_head = ar_title("جهات قائمة", size=46, color=VIOLET, max_width=4.9, alignment="RIGHT", strict_single_line=True)
        r_body = ar_paragraph("الذكاء والأمن بملاكات مستقلة", max_width=4.9, size=38, color=CREAM, alignment="RIGHT", line_buff=0.18)
        r_col = rtl_stack(r_head, r_body, buff=0.16, aligned_edge=RIGHT)

        l_head = ar_title("مدموجة؟", size=46, color=GOLD, max_width=4.9, alignment="RIGHT", strict_single_line=True)
        l_body = ar_paragraph("البيانات والابتكار بهيكل غير منشور", max_width=4.9, size=38, color=CREAM, alignment="RIGHT", line_buff=0.18)
        l_col = rtl_stack(l_head, l_body, buff=0.16, aligned_edge=RIGHT)

        vdiv = _ch08_hairline(height=1.75)
        labels_row = rtl_row(r_col, vdiv, l_col, buff=0.48, aligned_edge=UP)

        body = VGroup(gears_assembly, labels_row).arrange(DOWN, buff=0.42)
        grid.place_in_body(body, header_mob=hdr, gap=0.18)

        def go(scene):
            scene.play(
                Rotate(gear_r, angle=math.pi * 0.8, about_point=gear_r.get_center(), run_time=1.5, rate_func=EASE.standard),
                Rotate(gear_l, angle=-math.pi * 1.0, about_point=gear_l.get_center(), run_time=1.5, rate_func=EASE.standard),
                Indicate(gear_l, color=CORAL, scale_factor=1.08, run_time=1.0),
            )
            scene.play(_pulse_seq((r_col, l_col), scale=1.05, run_time=0.85))

        cine(self, p, None, [hdr, gears_assembly, labels_row], motion=go)


class S61ToolsExisted(ShotScene):
    """Architectural Roof Truss uniting 5 tool medallions -> Converged Circuit (تكامل) vs Clashing Loops (ازدواجية)."""

    def construct(self):
        p = plate("bridge_night.jpg", darken=0.42, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "أدوات موجودة بسقف واحد",
            accent=GOLD,
            title_size=50,
        )

        # Architectural Roof Truss (pitched gold truss lines over horizontal beam)
        beam_w = 10.6
        roof_beam = Line(LEFT * (beam_w / 2.0), RIGHT * (beam_w / 2.0), color=GOLD, stroke_width=4.5)
        apex = UP * 0.56
        rafter_l = Line(roof_beam.get_left(), apex, color=GOLD, stroke_width=3.2, stroke_opacity=0.85)
        rafter_r = Line(roof_beam.get_right(), apex, color=GOLD, stroke_width=3.2, stroke_opacity=0.85)
        truss = VGroup(rafter_l, rafter_r, roof_beam)

        tool_specs = (
            ("التحول", TEAL),
            ("الذكاء", VIOLET),
            ("الأمن", CORAL),
            ("البيانات", SKY),
            ("البحث", GOLD),
        )
        tool_nodes = []
        for label, col in tool_specs:
            med = Circle(radius=0.14, color=col, fill_color=col, fill_opacity=0.95, stroke_width=0)
            lbl = ar_title(label, size=38, color=CREAM, max_width=2.4, alignment="CENTER", strict_single_line=True)
            tool_nodes.append(rtl_row(med, lbl, buff=0.10))
        tools_band = rtl_row(*tool_nodes, buff=0.32)
        roof_section = VGroup(truss, tools_band).arrange(DOWN, buff=0.16)

        # RIGHT: Converged Unified Circuit (تكامل)
        c_lines = VGroup(
            Line(RIGHT * 1.4 + UP * 0.24, LEFT * 0.1, color=TEAL, stroke_width=3.2),
            Line(RIGHT * 1.4, LEFT * 1.4, color=TEAL, stroke_width=4.0),
            Line(RIGHT * 1.4 + DOWN * 0.24, LEFT * 0.1, color=TEAL, stroke_width=3.2),
        )
        r_head = ar_title("تكامل", size=44, color=TEAL, max_width=4.6, alignment="RIGHT", strict_single_line=True)
        r_body = ar_paragraph("أدوار واضحة تحت سقف واحد", max_width=4.7, size=38, color=CREAM, alignment="RIGHT", line_buff=0.16)
        right_col = rtl_stack(r_head, c_lines, r_body, buff=0.14, aligned_edge=RIGHT)

        # LEFT: Clashing Opposing Arrows (ازدواجية)
        clash_r = Arrow(RIGHT * 1.35 + UP * 0.14, LEFT * 0.20 + UP * 0.14, color=CORAL, stroke_width=3.6, buff=0)
        clash_l = Arrow(LEFT * 1.35 + DOWN * 0.14, RIGHT * 0.20 + DOWN * 0.14, color=GOLD, stroke_width=3.6, buff=0)
        clash_grp = VGroup(clash_r, clash_l)
        l_head = ar_title("ازدواجية", size=44, color=CORAL, max_width=4.6, alignment="RIGHT", strict_single_line=True)
        l_body = ar_paragraph("عمل معزول وتضارب مهام", max_width=4.7, size=38, color=CREAM, alignment="RIGHT", line_buff=0.16)
        left_col = rtl_stack(l_head, clash_grp, l_body, buff=0.16, aligned_edge=RIGHT)

        vdiv = _ch08_hairline(height=2.25)
        outcomes = rtl_row(right_col, vdiv, left_col, buff=0.48, aligned_edge=UP)

        body = VGroup(roof_section, outcomes).arrange(DOWN, buff=0.34)
        grid.place_in_body(body, header_mob=hdr, gap=0.16)

        def go(scene):
            scene.play(
                ShowPassingFlash(rafter_r.copy().set_stroke(CREAM, width=5.5), time_width=0.5, run_time=0.9),
                ShowPassingFlash(rafter_l.copy().set_stroke(CREAM, width=5.5), time_width=0.5, run_time=0.9),
                ShowPassingFlash(roof_beam.copy().set_stroke(TEAL, width=6.0), time_width=0.45, run_time=1.0),
            )
            scene.play(
                *[ShowPassingFlash(ln.copy().set_stroke(CREAM, width=5.5), time_width=0.5) for ln in c_lines],
                clash_r.animate.shift(LEFT * 0.14),
                clash_l.animate.shift(RIGHT * 0.14),
                run_time=0.75,
                rate_func=EASE.expressive,
            )
            scene.play(
                clash_r.animate.shift(RIGHT * 0.14),
                clash_l.animate.shift(LEFT * 0.14),
                run_time=0.45,
                rate_func=EASE.standard,
            )

        cine(self, p, None, [hdr, roof_section, right_col, vdiv, left_col], motion=go)


class S62NameShrunk(ShotScene):
    """Official Parliament Decree Sheet vs Website Browser Mockup with Animated Redaction & Stamp."""

    def construct(self):
        p = plate("s62_ministry_name_shrunk.jpg", darken=0.40, tint=0.50)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الاسم المختفي بالواجهة",
            accent=CORAL,
            title_size=50,
        )

        # RIGHT: Official Parliament Decree Document Mockup
        r_sheet = RoundedRectangle(
            corner_radius=0.16, width=5.48, height=3.45,
            fill_color=PANEL_BG, fill_opacity=0.90, stroke_color=GOLD, stroke_width=2.8,
        )
        r_seal = Circle(radius=0.22, color=GOLD, fill_color=GOLD, fill_opacity=0.22, stroke_width=2.6)
        r_head = ar_title("قرار البرلمان", size=42, color=GOLD, max_width=4.2, alignment="RIGHT", strict_single_line=True)
        r_top = rtl_row(r_seal, r_head, buff=0.20)
        r_l1 = ar_title("الاقتصاد والحوكمة", size=38, color=CREAM, max_width=5.3, alignment="RIGHT", strict_single_line=True)
        r_l2 = ar_title("والعلوم والتكنولوجيا", size=38, color=TEAL, max_width=5.3, alignment="RIGHT", strict_single_line=True)
        r_inner = rtl_stack(r_top, divider(color=GOLD, width=4.7, stroke_width=2.0, opacity=0.55), r_l1, r_l2, buff=0.24, aligned_edge=RIGHT)
        r_inner.match_x(r_sheet).match_y(r_sheet)
        decree_doc = VGroup(r_sheet, r_inner)

        # LEFT: Ministry Website Browser Mockup with Redacted Underline & Coral Stamp
        l_dots = VGroup(Dot(radius=0.06, color=CORAL), Dot(radius=0.06, color=GOLD), Dot(radius=0.06, color=TEAL)).arrange(RIGHT, buff=0.10)
        l_head = ar_title("الموقع الرسمي", size=42, color=CORAL, max_width=4.2, alignment="RIGHT", strict_single_line=True)
        l_top = rtl_row(l_head, l_dots, buff=0.28)
        l_l1 = ar_title("الاقتصاد والحوكمة", size=38, color=CREAM, max_width=5.3, alignment="RIGHT", strict_single_line=True)
        l_dropped = ar_title("والعلوم والتكنولوجيا", size=38, color=SOFT, max_width=5.3, alignment="RIGHT", strict_single_line=True)
        redact_bar = Line(
            l_dropped.get_left(),
            l_dropped.get_right(),
            color=CORAL,
            stroke_width=4.5,
        ).next_to(l_dropped, DOWN, buff=0.08)
        l_dropped_grp = VGroup(l_dropped, redact_bar)
        stamp_lbl = ar_title("بدون العلوم", size=38, color=CORAL, max_width=3.6, alignment="CENTER", strict_single_line=True)
        stamp_box = RoundedRectangle(
            corner_radius=0.10, width=stamp_lbl.width + 0.44, height=stamp_lbl.height + 0.24,
            fill_color=PANEL_ALT, fill_opacity=0.95, stroke_color=CORAL, stroke_width=3.0,
        )
        stamp_lbl.match_x(stamp_box).match_y(stamp_box)
        stamp = VGroup(stamp_box, stamp_lbl)

        l_inner = rtl_stack(l_top, divider(color=CORAL, width=4.5, stroke_width=2.0, opacity=0.55), l_l1, l_dropped_grp, stamp, buff=0.18, aligned_edge=RIGHT)
        sheet_h = max(3.65, l_inner.height + 0.46, r_inner.height + 0.46)
        r_sheet.stretch_to_fit_height(sheet_h)
        r_inner.match_x(r_sheet).match_y(r_sheet)
        l_sheet = RoundedRectangle(
            corner_radius=0.16, width=5.48, height=sheet_h,
            fill_color=PANEL_BG, fill_opacity=0.90, stroke_color=CORAL, stroke_width=2.8,
        )
        l_inner.match_x(l_sheet).match_y(l_sheet)
        browser_doc = VGroup(l_sheet, l_inner)

        comp = rtl_row(decree_doc, browser_doc, buff=0.24)
        grid.place_in_body(comp, header_mob=hdr, gap=0.22)

        def go(scene):
            scene.play(
                ShowPassingFlash(r_sheet.copy().set_stroke(TEAL, width=5.5), time_width=0.45, run_time=0.95),
                Create(redact_bar, run_time=0.85, rate_func=EASE.expressive),
            )
            scene.play(
                Indicate(stamp, color=CORAL, scale_factor=1.18, run_time=0.75),
                Rotate(r_seal, angle=math.pi / 2.0, about_point=r_seal.get_center(), run_time=0.75),
            )

        cine(self, p, None, [hdr, decree_doc, browser_doc], motion=go)


class S65NotCosmetic(ShotScene):
    """Animated Workforce Node Matrix (40 nodes = ~4,000 staff) + Severed Institutional Link."""

    def construct(self):
        p = plate("researcher_fix2.jpg", darken=0.40, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "اختفاء الاسم مو شكلي",
            accent=GOLD,
            title_size=50,
        )

        # RIGHT: Animated Workforce Dot Matrix (8x4 = 32 glowing workforce nodes) + Hero Counter
        hero_num = ar_title(
            RESEARCH_AUTHORITY_STAFF_AR,
            size=56,
            color=GOLD,
            max_width=4.80,
            alignment="RIGHT",
            strict_single_line=True,
        )
        hero_lbl = ar_title("موظف وباحث", size=40, color=CREAM, max_width=4.80, alignment="RIGHT", strict_single_line=True)
        wf_nodes = VGroup()
        for _r in range(4):
            row_dots = VGroup(*[
                Circle(radius=0.11, color=GOLD if (_r < 2) else TEAL, fill_color=GOLD if (_r < 2) else TEAL, fill_opacity=0.88, stroke_width=0)
                for _c in range(8)
            ]).arrange(LEFT, buff=0.22)
            wf_nodes.add(row_dots)
        wf_nodes.arrange(DOWN, buff=0.20)
        right_unit = rtl_stack(hero_num, hero_lbl, wf_nodes, buff=0.22, aligned_edge=RIGHT)

        # LEFT: Severed Institutional Link Schematic + Explanation
        l_head = ar_title("أهمية الاسم", size=46, color=CORAL, max_width=5.2, alignment="RIGHT", strict_single_line=True)
        n_staff = Circle(radius=0.16, color=GOLD, fill_color=GOLD, fill_opacity=0.95, stroke_width=0)
        seg_r = Line(RIGHT * 1.4, RIGHT * 0.25, color=GOLD, stroke_width=4.0)
        gap_q = ar("؟", size=42, color=CORAL)
        seg_l = DashedLine(LEFT * 0.25, LEFT * 1.4, color=CORAL, stroke_width=3.5)
        n_min = Circle(radius=0.16, color=CORAL, fill_color=PANEL_BG, fill_opacity=0.95, stroke_width=3.2)
        link_diag = rtl_row(n_staff, seg_r, gap_q, seg_l, n_min, buff=0.14)
        l_body = ar_paragraph(
            f"يربط {RESEARCH_AUTHORITY_STAFF_AR} موظف وباحث بالوزارة واختفى بلا تفسير رسمي",
            max_width=5.20,
            size=38,
            color=CREAM,
            alignment="RIGHT",
            line_buff=0.20,
        )
        left_unit = rtl_stack(l_head, link_diag, l_body, buff=0.24, aligned_edge=RIGHT)

        vdiv = _ch08_hairline(height=3.45)
        comp = rtl_row(right_unit, vdiv, left_unit, buff=0.46)
        grid.place_in_body(comp, header_mob=hdr, gap=0.22)

        def go(scene):
            all_dots = [d for row in wf_nodes for d in row]
            p_dot = Dot(point=seg_r.get_start(), radius=0.08, color=GOLD)
            scene.play(
                LaggedStart(*[Indicate(d, color=CREAM, scale_factor=1.45) for d in all_dots], lag_ratio=0.03, run_time=1.3),
                MoveAlongPath(p_dot, seg_r, run_time=0.95, rate_func=EASE.enter),
            )
            scene.play(
                Indicate(gap_q, color=CORAL, scale_factor=1.35, run_time=0.65),
                Flash(gap_q.get_center(), color=CORAL, line_length=0.20, flash_radius=0.35, run_time=0.55),
            )

        cine(self, p, None, [hdr, right_unit, vdiv, left_unit], motion=go)
