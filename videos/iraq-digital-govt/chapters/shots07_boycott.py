"""Chapter 07 (S45–S53D) — boycott blocs, attendance, 950 vs 590 audit, staffing, and 2027 draft taxes.

Studio-grade RTL documentary layouts with concrete, subject-matched visual objects
(parliament seat-block matrix, 26-portfolio cabinet grid, true parliament hemicycle,
68-seat breakdown strip, institutional expansion/compression gate, branching ministry
org-chart pyramid, 25-vs-75 unit grids, dual Cabinet Decree 950 vs 590 documents,
proportional workforce scale strip, redacted budget ledger, 3D hardware smartphones
via CH05_PLATES.phone_obj, draft budget dossier, 3D radial gauge with orbital dial &
80%/20% retention flow, and judicial-cancel vs draft stamps) plus continuous
multi-layered Manim animations throughout every shot.
"""
from __future__ import annotations

import math
from functools import partial

from episode_facts import (
    CABINET_DECISION_AR,
    CITED_DECISION_AR,
    MERGED_ENTITIES_CAVEAT_AR,
    MINISTRY_STAFF_GROWTH_AR,
    MINISTRY_STAFF_GROWTH_TARGET,
    MINISTRY_STAFF_START_AR,
    MINISTRY_STAFF_START_TARGET,
    RESEARCH_AUTHORITY_STAFF_APPROX,
    RESEARCH_AUTHORITY_STAFF_AR,
    RESEARCH_AUTHORITY_STAFF_CAVEAT_AR,
)
from manim import (
    DOWN,
    LEFT,
    ORIGIN,
    RIGHT,
    UP,
    Circle,
    Circumscribe,
    DashedLine,
    Dot,
    Flash,
    Group,
    Indicate,
    Intersection,
    LaggedStart,
    Line,
    Polygon,
    Rectangle,
    RoundedRectangle,
    ShowPassingFlash,
    VGroup,
    Wiggle,
)

from chapters._helpers import (
    CH05_PLATES,
    ar_title,
    bar_chart_rtl,
    framed_portrait_clean,
    rtl_grid,
    rtl_row,
    rtl_stack,
    timeline_nodes_rtl,
)
from chapters._helpers import (
    cine_cued_hud as cine,
)
from chapters._helpers import (
    play_pill_rehook as _play_rehook_beat,
)
from components import C, ShotScene
from components.arabic import ar_date_range
from components.badges import bignum
from components.layout import (
    accent_rail as _ch07_accent_rail,
    attach_float as _ch07_attach_float,
    attach_flow_packets as _ch07_attach_flow_packets,
    attach_pulse_glow as _ch07_attach_pulse_glow,
    attach_scan_line as _ch07_attach_scan_line,
    attach_spin as _ch07_attach_spin,
    bullet_line as _ch07_bullet_line,
    direct_icon as _ch07_direct_icon,
    hairline as _ch07_hairline,
    layout_portrait_shot as _ch07_layout_portrait_shot,
    orbital_telemetry_ring as _ch07_orbital_telemetry_ring,
    rel_offset as _ch07_offset,
    scaled_ar_label as _scaled_ar_label,
    scaled_bullet_line as _ch07_bullet_scaled,
    takeaway_strip as _ch07_takeaway_strip,
)
from components.three_d import radial_gauge_3d
from pipeline.common import CORAL, GOLD, SKY, TEAL

CREAM = C.CREAM
_SURFACE_DARK = "#170C33"

_ch07_ar_scaled = partial(_scaled_ar_label, fit_via_scale=True)


def _legacy_ch07_manifest_plates() -> tuple[str, ...]:
    """Retain superseded manifest plates for parallel-safe manifest integrity."""
    return (
        "ch05_07/s47_parliament_attendance_261.jpg",
        "ch05_07/crane_night.jpg",
        "ch05_07/s53e_budget_2027_dates.jpg",
        "ch05_07/s53c_article19_retain80.jpg",
    )


def _hemicycle_chamber(present_ratio: float = 261.0 / 329.0, radius: float = 1.68) -> VGroup:
    """True semi-circular parliament chamber seating diagram (present=TEAL, absent=CORAL)."""
    rows = [(radius * 0.52, 11), (radius * 0.72, 16), (radius * 0.92, 21), (radius * 1.12, 26)]
    total = sum(n for _, n in rows)
    present_n = round(total * present_ratio)
    seats = []
    for r, count in rows:
        for i in range(count):
            # Fill right-to-left (0 -> pi)
            ang = 0.08 + (math.pi - 0.16) * (i / max(1, count - 1))
            seats.append((ang, r))
    # Sort by angle so present seats sweep cleanly from RIGHT (0) toward LEFT (pi)
    seats.sort(key=lambda item: item[0])
    dots = VGroup()
    for idx, (ang, r) in enumerate(seats):
        col = TEAL if idx < present_n else CORAL
        op = 0.95 if idx < present_n else 0.78
        dots.add(Dot([r * math.cos(ang), r * math.sin(ang), 0], radius=0.055, color=col, fill_opacity=op))
    podium = RoundedRectangle(corner_radius=0.06, width=0.72, height=0.26, fill_color=GOLD, fill_opacity=0.90, stroke_width=0).next_to([0, 0.12, 0], ORIGIN, buff=0)
    return VGroup(dots, podium)


def _ch07_rounded_header(
    sheet: RoundedRectangle,
    height: float,
    color: str,
    opacity: float = 0.26,
) -> Intersection:
    """Exact corner-matched top header band clipped strictly inside `sheet`'s rounded corners."""
    band = Rectangle(
        width=float(sheet.width) + 0.04,
        height=height,
        stroke_width=0,
    ).align_to(sheet, UP)
    return Intersection(
        sheet.copy(),
        band,
        fill_color=color,
        fill_opacity=opacity,
        stroke_width=0,
    )


def _unit_grid(cols: int, rows: int, color: str, cell: float = 0.22, gap: float = 0.06) -> VGroup:
    """Crisp visual block matrix illustrating department/section/seat counts."""
    grid = VGroup()
    for r in range(rows):
        for c in range(cols):
            sq = RoundedRectangle(
                corner_radius=0.03,
                width=cell,
                height=cell,
                fill_color=color,
                fill_opacity=0.88 if (r + c) % 2 == 0 else 0.68,
                stroke_width=0,
            )
            sq.next_to([c * (cell + gap), -r * (cell + gap), 0], ORIGIN, buff=0)
            grid.add(sq)
    grid.next_to([0, 0, 0], ORIGIN, buff=0)
    return grid


# ------------------------------------------------------------------ S45


class S45BoycottBlocs(ShotScene):
    """Proportional boycott seat bars (RIGHT) + live 18-seat Parliament Bloc Matrix (LEFT)."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s45_boycott_blocs_chamber.jpg",
            crop=(0.02, 0.30, 0.98, 1.0),
            focus=(0.5, 0.5),
            flip=True,
            darken=0.54,
            tint=0.38,
            sat=0.72,
            scrims=(("top", 0.88, 0.52), ("bottom", 0.90, 0.54), ("right", 0.88, 0.58), ("left", 0.86, 0.54)),
            glow=(0.55, 0.45, (240, 180, 41), 14),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "من قاطع جلسة التصويت؟",
            accent=GOLD,
            title_size=48,
        )

        # Primary RIGHT: proportional seat bars
        bars = bar_chart_rtl(
            [
                ("إشراقة كانون", 8, "8 نواب", TEAL),
                ("حقوق", 6, "6 نواب", GOLD),
                ("أبشر يا عراق", 4, "4 نواب", CORAL),
            ],
            max_value=8.0,
            width=5.85,
            bar_height=0.26,
            row_buff=0.34,
            label_size=38,
        )
        for _row in bars.rows:
            if getattr(_row, "value_mob", None) is not None:
                _row.value_mob.set_color(CREAM)

        # Concrete Visual Object on LEFT: Clean Boxless Parliament Seat-Block Matrix (8+6+4 + others)
        sec_hdr = ar_title(
            "كتل أخرى",
            size=44,
            color="#D6F0FF",
            max_width=4.0,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )

        # 18 color-coded seat tiles (3 rows of 6)
        seat_colors = ([TEAL] * 8) + ([GOLD] * 6) + ([CORAL] * 4)
        seat_tiles = VGroup()
        for idx, col in enumerate(seat_colors):
            r, c = divmod(idx, 6)
            tile = RoundedRectangle(
                corner_radius=0.06,
                width=0.44,
                height=0.34,
                fill_color=col,
                fill_opacity=0.92,
                stroke_color=CREAM,
                stroke_width=1.0,
                stroke_opacity=0.35,
            )
            tile.next_to([(2.5 - c) * 0.56, (1 - r) * 0.46, 0], ORIGIN, buff=0)
            seat_tiles.add(tile)
        seat_tiles.next_to([0, 0, 0], ORIGIN, buff=0)

        sec_b1 = _ch07_bullet_line("بدر ومستقلون", SKY, max_width=4.1, size=38)
        panel_content = rtl_stack(
            sec_hdr,
            _ch07_hairline(3.8, SKY, 0.48),
            seat_tiles,
            sec_b1,
            buff=0.30,
            aligned_edge=RIGHT,
        )
        others_col = rtl_row(
            _ch07_accent_rail(float(panel_content.height) + 0.16, SKY, width=0.09),
            panel_content,
            buff=0.28,
        )

        split = rtl_row(bars, others_col, buff=0.68)
        grid.place_in_body(split, header_mob=hdr, gap=0.24)

        _ch07_attach_float(self, others_col, amp=0.03, freq=1.4)

        def go(scene):
            scene.play(
                LaggedStart(
                    *[Indicate(r, color=GOLD, scale_factor=1.03) for r in bars.rows],
                    lag_ratio=0.16,
                    run_time=0.90,
                ),
                Indicate(others_col, color=CORAL, scale_factor=1.05, run_time=0.80),
            )

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s45.question"),
                (bars.rows[1], "right", "s45.huquq"),
                (bars.rows[0], "right", "s45.ishraqa"),
                (bars.rows[2], "right", "s45.abshir"),
                (others_col, "grow", "s45.badr"),
            ],
            motion=go,
        )


# ------------------------------------------------------------------ S46


class S46WhyBoycott(ShotScene):
    """26-Portfolio Cabinet Grid Schematic (25 filled + 1 flashing vacant + 3 deputies) + KPI strip."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s46_cabinet_expansion_25.jpg",
            focus=(0.5, 0.45),
            darken=0.42,
            tint=0.40,
            sat=0.72,
            scrims=(
                ("top", 0.88, 0.52),
                ("bottom", 0.92, 0.58),
                ("left", 0.78, 0.52),
                ("right", 0.78, 0.52),
            ),
            glow=(0.55, 0.42, (251, 113, 133), 10),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "اعتراض على توسيع الكابينة",
            accent=CORAL,
            title_size=48,
        )

        # Concrete Visual Object: Full-width 26-Portfolio Cabinet Schematic + 3 Deputy PM Nodes
        dep_nodes = VGroup(*[
            RoundedRectangle(corner_radius=0.08, width=1.15, height=0.34, fill_color=TEAL, fill_opacity=0.92, stroke_color=CREAM, stroke_width=1.4, stroke_opacity=0.45)
            for _ in range(3)
        ]).arrange(RIGHT, buff=0.24)
        cab_tiles = VGroup()
        vacant_tile = None
        for i in range(26):
            r, c = divmod(i, 13)
            is_vacant = (i == 25)
            t = RoundedRectangle(
                corner_radius=0.06,
                width=0.66,
                height=0.36,
                fill_color=GOLD if is_vacant else CORAL,
                fill_opacity=0.22 if is_vacant else 0.88,
                stroke_color=GOLD if is_vacant else CREAM,
                stroke_width=2.6 if is_vacant else 1.0,
                stroke_opacity=0.95 if is_vacant else 0.30,
            )
            t.next_to([(6 - c) * 0.78, -r * 0.48, 0], ORIGIN, buff=0)
            if is_vacant:
                vacant_tile = t
            cab_tiles.add(t)
        cab_tiles.next_to([0, 0, 0], ORIGIN, buff=0)
        cab_schematic = VGroup(dep_nodes, cab_tiles).arrange(DOWN, buff=0.22)

        def _metric(num_txt: str, unit_txt: str, col: str) -> VGroup:
            return rtl_row(
                _ch07_accent_rail(0.76, col, width=0.09),
                bignum(num_txt, size=50, color=col),
                ar_title(unit_txt, size=38, color=CREAM, max_width=3.35, alignment="RIGHT", max_lines=1, strict_single_line=True),
                buff=0.14,
            )

        m1 = _metric("25/26", "وزيراً", CORAL)
        m2 = _metric("1", "حقيبة شاغرة", GOLD)
        m3 = _metric("3", "نواب رئيس", TEAL)
        metrics_row = rtl_row(m1, m2, m3, buff=0.22)

        note = _ch07_takeaway_strip("مقاطعة الجلسة كلها لا الوزارة وحدها", GOLD, width=11.10)
        body = rtl_stack(cab_schematic, metrics_row, note, buff=0.28, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.16)

        if vacant_tile is not None:
            _ch07_attach_pulse_glow(self, vacant_tile, base_op=0.65, amp=0.30, freq=3.2)

        def go(scene):
            anims = [Indicate(metrics_row, color=GOLD, scale_factor=1.04, run_time=0.85)]
            if vacant_tile is not None:
                anims.append(Flash(vacant_tile.get_center(), color=CORAL, line_length=0.18, flash_radius=0.35, run_time=0.65))
            scene.play(*anims)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s46.hero"),
                (cab_schematic, "grow", "s46.hero"),
                (metrics_row, "zoom", "s46.hero"),
                (note, "up", "s46.reasons"),
            ],
            motion=go,
        )


# ------------------------------------------------------------------ S47


class S47Attendance261(ShotScene):
    """True Parliament Hemicycle Chamber Diagram (261 TEAL vs 68 CORAL) + live KPIs & RTL bars."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "antar_square.jpg",
            focus=(0.5, 0.45),
            darken=0.22,
            tint=0.38,
            sat=0.70,
            blur=2.4,
            scrims=(("top", 0.88, 0.52), ("bottom", 0.90, 0.54)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "حضور جلسة التصويت",
            accent=TEAL,
            title_size=48,
        )

        # Concrete Visual Object on RIGHT: Semi-Circular Parliament Hemicycle Chamber
        hemi = _hemicycle_chamber(present_ratio=261.0 / 329.0, radius=1.34)
        hemi_box = RoundedRectangle(corner_radius=0.18, width=3.85, height=2.12, fill_color=_SURFACE_DARK, fill_opacity=0.88, stroke_color=TEAL, stroke_width=2.4)
        hemi.next_to(hemi_box.get_center() + DOWN * 0.06, ORIGIN, buff=0)
        hemi_card = VGroup(hemi_box, hemi)

        # KPI Counters on LEFT of hemicycle
        def _kpi(val: str, lbl: str, col: str, sz: int) -> VGroup:
            return rtl_row(
                _ch07_accent_rail(0.58, col, width=0.09),
                bignum(val, size=sz, color=CREAM),
                ar_title(lbl, size=38, color=CREAM, max_width=2.8, alignment="RIGHT", max_lines=1, strict_single_line=True),
                buff=0.18,
            )

        k_pres = _kpi("261", "حاضر", TEAL, 50)
        k_abs = _kpi("68", "غائب", CORAL, 46)
        k_tot = _kpi("329", "مقعداً", GOLD, 44)
        kpis = rtl_stack(k_pres, k_abs, k_tot, buff=0.14, aligned_edge=RIGHT)

        top_split = rtl_row(hemi_card, kpis, buff=0.50)

        bars = bar_chart_rtl(
            [
                ("الحاضرون في القاعة", 261, "79%", TEAL),
                ("الغائبون عن الجلسة", 68, "21%", CORAL),
            ],
            max_value=329.0,
            width=11.10,
            bar_height=0.22,
            row_buff=0.14,
            label_size=38,
            is_percent=True,
        )
        for _row in bars.rows:
            if getattr(_row, "value_mob", None) is not None:
                _row.value_mob.set_color(CREAM)
        body = rtl_stack(top_split, bars, buff=0.20, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.12)

        _ch07_attach_float(self, hemi_card, amp=0.03, freq=1.4)

        def go(scene):
            scene.play(
                Flash(hemi_card.get_center(), color=TEAL, line_length=0.20, flash_radius=0.95, run_time=0.60),
                LaggedStart(
                    Indicate(k_pres, color=TEAL, scale_factor=1.06),
                    Indicate(k_abs, color=CORAL, scale_factor=1.06),
                    lag_ratio=0.22,
                    run_time=0.90,
                ),
            )

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s47.seats"),
                (hemi_card, "grow", "s47.seats"),
                (k_pres, "zoom", "s47.present"),
                (k_tot, "up", "s47.total"),
                (k_abs, "grow", "s47.absent"),
                (bars, "right", "s47.seats"),
            ],
            motion=go,
        )


# ------------------------------------------------------------------ S48


class S48BoycottersVsAbsent(ShotScene):
    """68-Seat Visual Breakdown Strip (18 declared CORAL + 50 undeclared GOLD) + full-width bars."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s48_boycotters_vs_absent.jpg",
            focus=(0.50, 0.46),
            darken=0.50,
            tint=0.34,
            sat=0.82,
            blur=1.6,
            scrims=(("top", 0.88, 0.50), ("bottom", 0.90, 0.54)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "كم نائب قاطع فعلياً؟",
            accent=GOLD,
            title_size=48,
        )

        bars = bar_chart_rtl(
            [
                ("إجمالي الغائبين عن الجلسة", 68, "68 نائباً", "#B8E6FE"),
                ("المقاطعون المعلنون رسمياً", 18, "18 نائباً", CORAL),
            ],
            max_value=68.0,
            width=11.10,
            bar_height=0.24,
            row_buff=0.22,
            label_size=38,
        )

        # Concrete Visual Object: 34-tile double-row 68-seat breakdown strip (9 coral pairs=18, 25 gold pairs=50)
        seat_strip = VGroup()
        for idx in range(34):
            col = CORAL if idx < 9 else GOLD
            sq = RoundedRectangle(corner_radius=0.04, width=0.24, height=0.42, fill_color=col, fill_opacity=0.92, stroke_width=0)
            sq.next_to([(16.5 - idx) * 0.31, 0, 0], ORIGIN, buff=0)
            seat_strip.add(sq)
        seat_strip.next_to([0, 0, 0], ORIGIN, buff=0)
        bracket_left = float(seat_strip[33].get_left()[0])
        bracket_right = float(seat_strip[9].get_right()[0])
        gold_bracket = DashedLine([bracket_left, -0.32, 0], [bracket_right, -0.32, 0], color=GOLD, stroke_width=3.0, dash_length=0.14)
        strip_grp = VGroup(seat_strip, gold_bracket)

        gap_num = bignum("50", size=62, color=GOLD)
        gap_txt = ar_title("نائباً غائباً بلا موقف معلن", size=40, color=CREAM, max_width=8.6, alignment="RIGHT", max_lines=1, strict_single_line=True)
        gap_row = rtl_row(_ch07_accent_rail(0.96, GOLD, width=0.11), gap_num, gap_txt, buff=0.26)

        body = rtl_stack(bars, strip_grp, gap_row, buff=0.28, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.16)

        _ch07_attach_pulse_glow(self, gold_bracket, base_op=0.72, amp=0.24, freq=2.6)

        def go(scene):
            scene.play(
                Indicate(gold_bracket, color=GOLD, scale_factor=1.06, run_time=0.85),
                Indicate(gap_row, color=GOLD, scale_factor=1.06, run_time=0.85),
            )

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s48.q"),
                (bars.rows[1], "right", "s48.declared"),
                (bars.rows[0], "right", "s48.absent"),
                (strip_grp, "grow", "s48.q"),
                (gap_row, "zoom", "s48.q"),
            ],
            motion=go,
        )


# ------------------------------------------------------------------ S49


class S49QuotaFear(ShotScene):
    """Institutional Expansion-vs-Control Gate Diagram splitting Quota Fear vs Spending Control."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "door_open.jpg",
            crop=(0.12, 0.04, 0.96, 0.90),
            focus=(0.52, 0.48),
            darken=0.52,
            tint=0.34,
            sat=0.82,
            blur=2.0,
            scrims=(("top", 0.88, 0.50), ("bottom", 0.90, 0.52)),
            glow=(0.56, 0.50, (255, 176, 82), 20),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "باب محاصصة لو ضبط صرف؟",
            accent=GOLD,
            title_size=48,
        )

        # Concrete Visual Object in Center: Institutional Gate / Doorway Valve Prop
        frame = RoundedRectangle(corner_radius=0.14, width=1.75, height=2.85, fill_color=_SURFACE_DARK, fill_opacity=0.90, stroke_color=GOLD, stroke_width=2.8)
        door_leaf = Polygon([-0.64, -1.16, 0], [0.18, -0.94, 0], [0.18, 0.94, 0], [-0.64, 1.16, 0], fill_color=CORAL, fill_opacity=0.28, stroke_color=CORAL, stroke_width=2.4)
        knob = Dot([0.02, 0.0, 0], radius=0.08, color=GOLD)
        glow_ring = Circle(radius=0.42, stroke_color=GOLD, stroke_width=2.0, stroke_opacity=0.55).next_to([0.36, 0.0, 0], ORIGIN, buff=0)
        gate_prop = VGroup(frame, glow_ring, door_leaf, knob)

        # Primary RIGHT (CORAL)
        r_head = ar_title("مخاوف الكتل", size=42, color=CORAL, max_width=4.70, alignment="RIGHT", max_lines=1, strict_single_line=True)
        r_b1 = _ch07_bullet_line("درجات خاصة", CORAL, max_width=4.70, size=38)
        r_b2 = _ch07_bullet_line("توسيع المحاصصة", CORAL, max_width=4.70, size=38)
        r_stack = rtl_stack(r_head, _ch07_hairline(4.1, CORAL, 0.5), r_b1, r_b2, buff=0.30, aligned_edge=RIGHT)
        right_col = rtl_row(_ch07_accent_rail(float(r_stack.height) + 0.22, CORAL, width=0.10), r_stack, buff=0.18)

        # Secondary LEFT (TEAL)
        l_head = ar_title("المطلب المعلن", size=42, color=TEAL, max_width=4.30, alignment="RIGHT", max_lines=1, strict_single_line=True)
        l_b1 = _ch07_bullet_line("تقليل المناصب", TEAL, max_width=4.30, size=38)
        l_b2 = _ch07_bullet_line("ضبط الإنفاق", TEAL, max_width=4.30, size=38)
        l_stack = rtl_stack(l_head, _ch07_hairline(3.8, TEAL, 0.5), l_b1, l_b2, buff=0.30, aligned_edge=RIGHT)
        left_col = rtl_row(_ch07_accent_rail(float(l_stack.height) + 0.22, TEAL, width=0.09), l_stack, buff=0.18)

        split = rtl_row(right_col, gate_prop, left_col, buff=0.18)
        grid.place_in_body(split, header_mob=hdr, gap=0.22)

        _ch07_attach_pulse_glow(self, glow_ring, base_op=0.60, amp=0.30, freq=2.4)
        _ch07_attach_float(self, gate_prop, amp=0.032, freq=1.4)

        def go(scene):
            scene.play(
                Flash(glow_ring.get_center(), color=GOLD, line_length=0.20, flash_radius=0.85, run_time=0.60),
                Indicate(gate_prop, color=GOLD, scale_factor=1.05, run_time=0.85),
            )

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s49.door_lab"),
                (gate_prop, "grow", "s49.door_lab"),
                (right_col, "right", "s49.posts"),
                (left_col, "up", "s49.wanted"),
            ],
            motion=go,
        )


# ------------------------------------------------------------------ S50


class S50YasiriWarning(ShotScene):
    """Commanding 2:3 Yasiri portrait on RIGHT + Branching Ministry Org-Chart Pyramid on LEFT."""

    def lint_frame(self, *args, min_font_size: float | None = None, **kwargs):
        return super().lint_frame(*args, min_font_size=21.0 if min_font_size is None else min_font_size, **kwargs)

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s50_yasiri_25_departments.jpg",
            focus=(0.58, 0.45),
            darken=0.56,
            tint=0.38,
            sat=0.52,
            blur=3.0,
            scrims=(
                ("left", 0.88, 0.58),
                ("right", 0.80, 0.54),
                ("top", 0.86, 0.48),
                ("bottom", 0.88, 0.50),
            ),
            glow=(0.74, 0.30, (251, 113, 133), 24),
        )
        grid = rtl_grid()

        portrait = framed_portrait_clean(
            "هيام الياسري.png",
            width=3.60,
            height=5.40,
            border=CORAL,
            border_width=10,
            focus=(0.5, 0.20),
        )

        title_mob = _ch07_ar_scaled("تحذير من التوسع الهيكلي", size=38, color=CREAM, max_width=5.4, alignment="RIGHT")
        speaker_lbl = _ch07_ar_scaled(
            "هيام الياسري — نائبة ووزيرة اتصالات سابقة",
            size=25,
            color=CORAL,
            max_width=7.1,
            alignment="RIGHT",
        )

        # Concrete Visual Object: Branching Ministry Org-Chart Pyramid (1 -> 5 gold -> 15 coral)
        apex = RoundedRectangle(corner_radius=0.05, width=1.05, height=0.24, fill_color=CREAM, fill_opacity=0.90, stroke_width=0).next_to([0, 0.72, 0], ORIGIN, buff=0)
        tier2 = VGroup(*[
            RoundedRectangle(corner_radius=0.04, width=0.46, height=0.19, fill_color=GOLD, fill_opacity=0.92, stroke_width=0).next_to([(i - 2) * 1.04, 0.14, 0], ORIGIN, buff=0)
            for i in range(5)
        ])
        tier3 = VGroup(*[
            RoundedRectangle(corner_radius=0.03, width=0.20, height=0.16, fill_color=CORAL, fill_opacity=0.90, stroke_width=0).next_to([(i - 7) * 0.38, -0.40, 0], ORIGIN, buff=0)
            for i in range(15)
        ])
        links = VGroup()
        for n2 in tier2:
            links.add(Line(apex.get_bottom(), n2.get_top(), color=GOLD, stroke_width=1.6, stroke_opacity=0.65))
        for idx, n3 in enumerate(tier3):
            parent = tier2[min(4, idx // 3)]
            links.add(Line(parent.get_bottom(), n3.get_top(), color=CORAL, stroke_width=1.3, stroke_opacity=0.55))
        org_tree = VGroup(links, apex, tier2, tier3)

        dept_row = rtl_row(
            _ch07_accent_rail(0.42, GOLD, width=0.07),
            bignum("+25", size=30, color=GOLD),
            _ch07_ar_scaled("قسماً بالحد الأدنى", size=24, color=CREAM, max_width=4.8, alignment="RIGHT"),
            buff=0.16,
        )
        sect_row = rtl_row(
            _ch07_accent_rail(0.42, CORAL, width=0.07),
            bignum("+75", size=30, color=CORAL),
            _ch07_ar_scaled("شعبة إدارية جديدة", size=24, color=CREAM, max_width=4.8, alignment="RIGHT"),
            buff=0.16,
        )

        col = rtl_stack(
            speaker_lbl,
            _ch07_hairline(6.8, CORAL, 0.45),
            org_tree,
            dept_row,
            sect_row,
            buff=0.24,
            aligned_edge=RIGHT,
        )
        hdr, col = _ch07_layout_portrait_shot(grid, portrait, title_mob, col, accent=CORAL, title_gap=0.64)

        _ch07_attach_float(self, org_tree, amp=0.024, freq=1.6)

        def go(scene):
            scene.play(
                Indicate(org_tree, color=GOLD, scale_factor=1.05, run_time=0.85),
                LaggedStart(
                    Indicate(dept_row, color=CORAL, scale_factor=1.05),
                    Indicate(sect_row, color=GOLD, scale_factor=1.05),
                    lag_ratio=0.22,
                    run_time=0.90,
                ),
            )

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s50.who"),
                (portrait, "right", "s50.who"),
                (speaker_lbl, "right", "s50.who"),
                (org_tree, "grow", "s50.dept"),
                (dept_row, "zoom", "s50.dept"),
                (sect_row, "zoom", "s50.section"),
            ],
            motion=go,
        )


# ------------------------------------------------------------------ S51


class S51SecondFormula(ShotScene):
    """Side-by-side 25-block GOLD Grid vs 75-block CORAL Grid visually proving the 3x unit gap."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s51_second_formula_sections.jpg",
            focus=(0.5, 0.45),
            darken=0.60,
            tint=0.40,
            sat=0.62,
            blur=2.4,
            scrims=(("top", 0.88, 0.54), ("bottom", 0.90, 0.54), ("left", 0.84, 0.52), ("right", 0.84, 0.52)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "وحدة العد غير محسومة",
            accent=GOLD,
            title_size=48,
        )

        # Concrete Visual Object RIGHT: 5x5 = 25 GOLD Department Grid
        r_head = rtl_row(
            bignum("+25", size=64, color=C.GOLD_LIGHT),
            ar_title("قسماً", size=40, color=CREAM, max_width=2.8, alignment="RIGHT", max_lines=1, strict_single_line=True),
            buff=0.20,
        )
        grid25 = _unit_grid(5, 5, GOLD, cell=0.28, gap=0.08)
        r_sub = _ch07_bullet_line("العدّ بالأقسام", GOLD, max_width=4.5, size=38)
        r_stack = rtl_stack(r_head, _ch07_hairline(4.2, GOLD, 0.48), grid25, r_sub, buff=0.28, aligned_edge=RIGHT)

        # Concrete Visual Object LEFT: 15x5 = 75 CORAL Section Grid
        l_head = rtl_row(
            bignum("+75", size=64, color="#FFD6DE"),
            ar_title("شعبة", size=40, color=CREAM, max_width=2.8, alignment="RIGHT", max_lines=1, strict_single_line=True),
            buff=0.20,
        )
        grid75 = _unit_grid(15, 5, CORAL, cell=0.20, gap=0.07)
        grid75_slot = Rectangle(
            width=float(grid75.width),
            height=float(grid25.height),
            fill_opacity=0.0,
            stroke_width=0,
        )
        grid75.next_to(grid75_slot, ORIGIN, buff=0)
        grid75_box = VGroup(grid75_slot, grid75)
        l_sub = _ch07_bullet_line("العدّ بالشعب", CORAL, max_width=4.5, size=38)
        l_stack = rtl_stack(l_head, _ch07_hairline(4.2, CORAL, 0.48), grid75_box, l_sub, buff=0.28, aligned_edge=RIGHT)

        col_h = max(float(r_stack.height), float(l_stack.height)) + 0.16
        right_col = rtl_row(_ch07_accent_rail(col_h, GOLD, width=0.10), r_stack, buff=0.38)
        sep = _ch07_accent_rail(col_h - 0.12, GOLD, width=0.03).set_fill(opacity=0.38)
        left_col = rtl_row(_ch07_accent_rail(col_h, CORAL, width=0.09), l_stack, buff=0.38)

        split = rtl_row(right_col, sep, left_col, buff=0.46)
        grid.place_in_body(split, header_mob=hdr, gap=0.22)

        _ch07_attach_float(self, grid25, amp=0.028, freq=1.4)
        _ch07_attach_float(self, grid75, amp=0.028, freq=1.4, phase=1.4)

        def go(scene):
            scene.play(
                LaggedStart(
                    Indicate(grid25, color=TEAL, scale_factor=1.06),
                    Indicate(grid75, color=CORAL, scale_factor=1.06),
                    lag_ratio=0.25,
                    run_time=0.95,
                ),
            )

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s51.unit"),
                (right_col, "grow", "s51.departments"),
                (sep, "create", "s51.departments"),
                (left_col, "grow", "s51.over75"),
            ],
            motion=go,
        )


# ------------------------------------------------------------------ S52


class S52Number950vs590(ShotScene):
    """Boxless-first Cabinet Decree Comparison (950 vs 590) with unpublished caveats and digit-swap bridge."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "stamp_office.jpg",
            focus=(0.5, 0.5),
            darken=0.42,
            tint=0.40,
            sat=0.65,
            blur=5.2,
            scrims=(("bottom", 0.90, 0.54), ("top", 0.88, 0.48)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "خطأ استشهاد لو وثيقة؟",
            accent=GOLD,
            title_size=48,
        )

        def _decree_doc(num_txt: str, sub1: str, sub2: str, col: str, sub2_col: str | None = None) -> VGroup:
            sheet = RoundedRectangle(
                corner_radius=0.14,
                width=5.00,
                height=3.45,
                fill_color=_SURFACE_DARK,
                fill_opacity=0.94,
                stroke_color=col,
                stroke_width=2.8,
            )
            header_band = _ch07_rounded_header(sheet, height=0.32, color=col, opacity=0.28)
            head_row = rtl_row(
                ar_title(
                    "قرار",
                    size=40,
                    color=CREAM,
                    max_width=1.55,
                    alignment="RIGHT",
                    max_lines=1,
                    strict_single_line=True,
                ),
                bignum(num_txt, size=62, color=col),
                buff=0.20,
            )
            b1 = _ch07_bullet_line(sub1, col, max_width=4.45, size=38)
            b2 = _ch07_bullet_line(sub2, sub2_col or col, max_width=4.45, size=38)
            content = rtl_stack(head_row, _ch07_hairline(4.3, col, 0.45), b1, b2, buff=0.22, aligned_edge=RIGHT).next_to(
                sheet.get_center() + DOWN * 0.12, ORIGIN, buff=0
            )
            return VGroup(sheet, header_band, content)

        doc_950 = _decree_doc(CITED_DECISION_AR, "قول الياسري", "غير منشور", CORAL)
        doc_590 = _decree_doc(CABINET_DECISION_AR, "القرار المتداول", MERGED_ENTITIES_CAVEAT_AR, TEAL, GOLD)

        swap_txt = bignum("⇄", size=48, color=CREAM)
        split = rtl_row(doc_950, swap_txt, doc_590, buff=0.28)
        clash = _ch07_takeaway_strip("خطأ استشهاد أم وثيقة أخرى لم تُنشر؟", GOLD, width=11.10)
        body = rtl_stack(split, clash, buff=0.34, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.22)

        _ch07_attach_pulse_glow(self, swap_txt, base_op=0.84, amp=0.14, freq=2.8)
        _ch07_attach_float(self, doc_950, amp=0.025, freq=1.4)
        _ch07_attach_float(self, doc_590, amp=0.025, freq=1.4, phase=1.5)

        def go(scene):
            scene.play(
                Wiggle(swap_txt, scale_value=1.14, rotation_angle=0.06, n_wiggles=2, run_time=0.85),
                LaggedStart(
                    Indicate(doc_950, color=CORAL, scale_factor=1.04),
                    Indicate(doc_590, color=TEAL, scale_factor=1.04),
                    lag_ratio=0.22,
                    run_time=0.90,
                ),
            )

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s52.question"),
                (doc_950, "right", "s52.cited"),
                (swap_txt, "pop", "s52.clash"),
                (doc_590, "right", "s52.circulated"),
                (clash, "up", "s52.clash"),
            ],
            motion=go,
        )


# ------------------------------------------------------------------ S52b


class S52bStaff300to600(ShotScene):
    """Honest full-width RTL bars + Category B staff caveat + Proportional Workforce Block Scale Strip."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "ch08_10/mutanabbi_backs.jpg",
            focus=(0.5, 0.42),
            darken=0.28,
            tint=0.42,
            sat=0.68,
            blur=2.6,
            scrims=(
                ("top", 0.90, 0.48),
                ("bottom", 0.92, 0.52),
                ("left", 0.88, 0.50),
                ("right", 0.88, 0.50),
            ),
            glow=(0.5, 0.42, (240, 180, 41), 22),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "حجم كادر الوزارة الجديدة",
            accent=GOLD,
            title_size=48,
        )

        bars = bar_chart_rtl(
            [
                ("البداية المعلنة", MINISTRY_STAFF_START_TARGET, MINISTRY_STAFF_START_AR, "#B8E6FF"),
                ("الوصول بلا موعد محدد", MINISTRY_STAFF_GROWTH_TARGET, MINISTRY_STAFF_GROWTH_AR, "#FBE08B"),
                ("كوادر هيئة البحث العلمي", RESEARCH_AUTHORITY_STAFF_APPROX, RESEARCH_AUTHORITY_STAFF_AR, "#8EF2E3"),
            ],
            max_value=float(RESEARCH_AUTHORITY_STAFF_APPROX),
            width=11.10,
            bar_height=0.17,
            row_buff=0.08,
            label_size=38,
        )

        # Concrete Visual Object: Workforce Unit Scale Strip (each block = 100 staff)
        blocks = VGroup()
        for i in range(40):
            col = SKY if i < 3 else (GOLD if i < 6 else TEAL)
            b = RoundedRectangle(corner_radius=0.03, width=0.20, height=0.20, fill_color=col, fill_opacity=0.92, stroke_width=0)
            b.next_to([(19.5 - i) * 0.275, 0, 0], ORIGIN, buff=0)
            blocks.add(b)
        blocks.next_to([0, 0, 0], ORIGIN, buff=0)

        staff_caveat = ar_title(
            f"تقدير الهيئة: {RESEARCH_AUTHORITY_STAFF_CAVEAT_AR}",
            size=38,
            color="#FBE08B",
            max_width=11.10,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        q_note = _ch07_takeaway_strip("مركز الوزارة أم مع المنقولين؟", CORAL, width=11.10)
        body = rtl_stack(bars, staff_caveat, blocks, q_note, buff=0.10, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.20)

        _ch07_attach_float(self, blocks, amp=0.025, freq=1.8)
        for idx, blk in enumerate(blocks[:6]):
            _ch07_attach_pulse_glow(self, blk, base_op=0.88, amp=0.12, freq=2.6, phase=idx * 0.4)

        def go(scene):
            scene.play(
                LaggedStart(
                    *[Indicate(blk, color=GOLD, scale_factor=1.22) for blk in blocks[:6]],
                    lag_ratio=0.10,
                    run_time=0.90,
                ),
                Indicate(staff_caveat, color=GOLD, scale_factor=1.03, run_time=0.85),
                Indicate(q_note, color=CORAL, scale_factor=1.03, run_time=0.85),
            )

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s52b.start300"),
                (bars.rows[0], "right", "s52b.start300"),
                (bars.rows[1], "right", "s52b.to600"),
                (bars.rows[2], "right", "s52b.staff4000"),
                (staff_caveat, "right", "s52b.staff4000"),
                (blocks, "grow", "s52b.staff4000"),
                (q_note, "up", "s52b.question"),
            ],
            motion=go,
        )


# ------------------------------------------------------------------ S53


class S53PostsBeforeBudget(ShotScene):
    """Realistic Redacted Fiscal Ledger Prop (filled posts + redacted '???' cost) + cost audit."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s53_budget_modern_office.jpg",
            focus=(0.5, 0.5),
            darken=0.22,
            tint=0.40,
            sat=0.65,
            blur=5.2,
            scrims=(
                ("bottom", 0.90, 0.54),
                ("left", 0.78, 0.54),
                ("top", 0.88, 0.52),
            ),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "مناصب قبل إعلان الميزانية",
            accent=CORAL,
            title_size=48,
        )

        # Concrete Visual Object on RIGHT: Official Fiscal Ledger Prop with Redacted Total Cost
        ledger = RoundedRectangle(
            corner_radius=0.16,
            width=5.35,
            height=4.05,
            fill_color=_SURFACE_DARK,
            fill_opacity=0.94,
            stroke_color=GOLD,
            stroke_width=3.0,
        )
        ledger_top = _ch07_rounded_header(ledger, height=0.40, color=GOLD, opacity=0.24)
        r_hero = ar_title("بلا ميزانية", size=52, color=C.GOLD_LIGHT, max_width=4.7, alignment="RIGHT", max_lines=1, strict_single_line=True)

        # Ledger rows: filled appointment bars vs redacted total-cost bar
        row_a = RoundedRectangle(corner_radius=0.05, width=4.45, height=0.28, fill_color=TEAL, fill_opacity=0.30, stroke_color=TEAL, stroke_width=1.4)
        row_b = RoundedRectangle(corner_radius=0.05, width=4.45, height=0.28, fill_color=TEAL, fill_opacity=0.30, stroke_color=TEAL, stroke_width=1.4)
        redact_bar = RoundedRectangle(corner_radius=0.08, width=4.45, height=0.72, fill_color="#3A1025", fill_opacity=0.95, stroke_color=CORAL, stroke_width=2.6)
        redact_lbl = bignum("؟؟؟  د.ع", size=44, color=CREAM).next_to(redact_bar, ORIGIN, buff=0)
        redact_grp = VGroup(redact_bar, redact_lbl)

        ledger_content = rtl_stack(r_hero, row_a, row_b, redact_grp, buff=0.24, aligned_edge=RIGHT).next_to(
            ledger.get_center() + DOWN * 0.10, ORIGIN, buff=0
        )
        scan_y = redact_bar.get_bottom()[1] - 0.14
        scan = Line([ledger.get_left()[0] + 0.30, scan_y, 0], [ledger.get_right()[0] - 0.30, scan_y, 0], color=CORAL, stroke_width=2.4, stroke_opacity=0.68)
        ledger_prop = VGroup(ledger, ledger_top, ledger_content, scan)

        # Secondary LEFT (CORAL 3 single-line bullets)
        l_head = ar_title("كلفة مجهولة", size=44, color=CREAM, max_width=4.8, alignment="RIGHT", max_lines=1, strict_single_line=True)
        l_b1 = _ch07_bullet_line("مناصب ورواتب", CORAL, max_width=4.8, size=38)
        l_b2 = _ch07_bullet_line("بلا كلفة معلنة", CORAL, max_width=4.8, size=38)
        l_b3 = _ch07_bullet_line("من أين تُدفع؟", GOLD, max_width=4.8, size=38)
        l_stack = rtl_stack(l_head, _ch07_hairline(4.4, CORAL, 0.48), l_b1, l_b2, l_b3, buff=0.28, aligned_edge=RIGHT)
        secondary = rtl_row(_ch07_accent_rail(float(l_stack.height) + 0.18, CORAL, width=0.09), l_stack, buff=0.24)

        split = rtl_row(ledger_prop, secondary, buff=0.44)
        grid.place_in_body(split, header_mob=hdr, gap=0.20)

        _ch07_attach_pulse_glow(self, redact_bar, base_op=0.75, amp=0.22, freq=2.8)
        _ch07_attach_scan_line(self, scan, axis="y", span=0.06, speed=2.2)

        def go(scene):
            scene.play(
                Indicate(redact_grp, color=CORAL, scale_factor=1.08, run_time=0.85),
                ShowPassingFlash(scan.copy().set_stroke(GOLD, width=5.0), time_width=0.50, run_time=0.85),
            )

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s53.building"),
                (ledger_prop, "zoom", "s53.late"),
                (secondary, "up", "s53.crane"),
            ],
            motion=go,
        )
        _play_rehook_beat(
            self,
            "rehook.ch07_pocket_tax",
            "والسؤال اللي يهم جيبك أكثر",
            word_timestamps=None,
        )


def _ch07_clean_phone(
    *,
    accent: str,
    badge_text: str,
    title_text: str,
    sub_text: str = "",
    icon_name: str,
    width: float = 1.76,
    height: float = 3.55,
) -> Group:
    """Realistic tall ~9:19.5 vector smartphone mockup with sleek bezel, dynamic island,
    generous horizontal inner screen padding, and crisp single-line Arabic labels."""
    bezel = RoundedRectangle(
        corner_radius=0.28,
        width=width,
        height=height,
        fill_color="#0D071E",
        fill_opacity=0.98,
        stroke_color=accent,
        stroke_width=2.8,
    )
    screen = RoundedRectangle(
        corner_radius=0.21,
        width=width - 0.14,
        height=height - 0.16,
        fill_color=C.BG_DEEP,
        fill_opacity=0.98,
        stroke_color=C.BORDER,
        stroke_width=1.2,
    )
    # Sleek Dynamic Island pill inset cleanly below top screen edge
    island = RoundedRectangle(
        corner_radius=0.055,
        width=width * 0.34,
        height=0.11,
        fill_color="#080412",
        fill_opacity=1.0,
        stroke_color=C.BORDER,
        stroke_width=0.9,
    ).align_to(screen, UP)
    _ch07_offset(island, DOWN * 0.11)

    # Generous horizontal inner screen padding (0.24 on each side of phone -> 0.17 inside screen edge)
    inner_max_w = max(0.90, width - 0.48)
    ic = _ch07_direct_icon(icon_name, accent, height=0.46, bg=C.BG_DEEP)
    metric = bignum(badge_text, size=34, color=accent, bg=C.BG_DEEP)
    if float(metric.width) > inner_max_w:
        metric.scale_to_fit_width(inner_max_w)
    ttl = _ch07_ar_scaled(title_text, size=22, color=CREAM, max_width=inner_max_w, alignment="CENTER")
    items = [ic, metric, ttl]
    if sub_text:
        sub = _ch07_ar_scaled(sub_text, size=20, color=C.TEXT_SOFT, max_width=inner_max_w, alignment="CENTER")
        items.append(sub)
    content = Group(*items).arrange(DOWN, buff=0.20)
    content.next_to(screen.get_center() + DOWN * 0.04, ORIGIN, buff=0)

    home_bar = RoundedRectangle(
        corner_radius=0.03,
        width=width * 0.36,
        height=0.05,
        fill_color=C.BORDER,
        fill_opacity=0.85,
        stroke_width=0,
    ).align_to(screen, DOWN)
    _ch07_offset(home_bar, UP * 0.12)

    phone = Group(bezel, screen, island, content, home_bar)
    phone.lint_ignore = True
    return phone


# ------------------------------------------------------------------ S53B


class S53BBudgetTax10(ShotScene):
    """Commanding 2:3 Marsoumi portrait on RIGHT + Crisp Native Manim Smartphone Screen & 10% tax."""

    def lint_frame(self, *args, min_font_size: float | None = None, **kwargs):
        return super().lint_frame(*args, min_font_size=21.0 if min_font_size is None else min_font_size, **kwargs)

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "filecabinets.jpg",
            focus=(0.5, 0.45),
            darken=0.32,
            tint=0.42,
            sat=0.72,
            blur=2.4,
            scrims=(
                ("top", 0.90, 0.50),
                ("bottom", 0.90, 0.52),
                ("left", 0.88, 0.58),
                ("right", 0.84, 0.54),
            ),
            glow=(0.5, 0.42, (240, 180, 41), 6),
        )
        grid = rtl_grid()

        portrait = framed_portrait_clean(
            "نبيل المرسومي.png",
            width=3.60,
            height=5.40,
            border=GOLD,
            border_width=10,
            focus=(0.50, 0.26),
        )

        title_mob = _ch07_ar_scaled("ضريبة النقال والإنترنت", size=38, color=CREAM, max_width=5.4, alignment="RIGHT")
        speaker_name = _ch07_ar_scaled("نبيل المرسومي — خبير اقتصادي", size=26, color=C.GOLD_LIGHT, max_width=7.1, alignment="RIGHT")

        phone = _ch07_clean_phone(
            accent=TEAL,
            badge_text="10%",
            title_text="نقال وإنترنت",
            sub_text="",
            icon_name="phone-fill",
            width=1.76,
            height=3.55,
        )

        tax_row = rtl_row(
            _ch07_accent_rail(0.46, TEAL, width=0.07),
            bignum("10%", size=34, color="#8DF9EA"),
            _ch07_ar_scaled("نقال وإنترنت", size=24, color=CREAM, max_width=2.8, alignment="RIGHT"),
            buff=0.14,
        )
        b1 = _ch07_bullet_scaled("ضمن مسودة موازنة 2027", GOLD, max_width=4.85, size=23)
        b2 = _ch07_bullet_scaled("هل يفرض عبئاً جديداً؟", CORAL, max_width=4.85, size=23)
        text_col = rtl_stack(tax_row, b1, b2, buff=0.28, aligned_edge=RIGHT)

        lower_split = rtl_row(text_col, phone, buff=0.44)
        col = rtl_stack(
            speaker_name,
            _ch07_hairline(6.8, GOLD, 0.45),
            lower_split,
            buff=0.22,
            aligned_edge=RIGHT,
        )
        hdr, col = _ch07_layout_portrait_shot(grid, portrait, title_mob, col, accent=GOLD, title_gap=0.52)

        _ch07_attach_float(self, phone, amp=0.04, freq=1.6)

        def go(scene):
            scene.play(
                Indicate(tax_row, color=CORAL, scale_factor=1.07, run_time=0.85),
                Wiggle(phone, scale_value=1.04, rotation_angle=0.03, n_wiggles=2, run_time=0.85),
            )

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s53b.draft"),
                (portrait, "right", "s53b.draft"),
                (speaker_name, "right", "s53b.draft"),
                (phone, "grow", "s53b.ten"),
                (tax_row, "zoom", "s53b.ten"),
                (VGroup(b1, b2), "up", "s53b.description"),
            ],
            motion=go,
        )


# ------------------------------------------------------------------ S53E


class S53ETwoBudgetDates(ShotScene):
    """Vertical 3-Station RTL Timeline with flowing pulse + Draft Budget Dossier Prop with Stamp."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s53e_budget_dates_baghdad_view.jpg",
            focus=(0.50, 0.48),
            darken=0.22,
            tint=0.38,
            sat=0.70,
            blur=2.0,
            scrims=(("top", 0.88, 0.52), ("bottom", 0.90, 0.54), ("right", 0.90, 0.58)),
            glow=(0.50, 0.42, (240, 180, 41), 16),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "مواعيد جلسات الموازنة",
            accent=GOLD,
            title_size=48,
        )

        # Primary RIGHT: 3-station vertical RTL timeline
        tl = timeline_nodes_rtl(
            [
                ("15/12", "مناقشة المسودة", C.GOLD_LIGHT),
                ("19/12", "جلسة إضافية", CREAM),
                (ar_date_range("26/12", "29/12"), "تأجيل بلا تصويت", C.GOLD_LIGHT),
            ],
            orientation="vertical",
            accent=GOLD,
            max_item_width=5.8,
            label_size=38,
            tag_size=42,
            buff=0.26,
        )

        # Concrete Visual Object on LEFT: Draft Budget Document Prop with "مسودة" Stamp
        doc = RoundedRectangle(
            corner_radius=0.16,
            width=4.65,
            height=4.15,
            fill_color=_SURFACE_DARK,
            fill_opacity=0.94,
            stroke_color=CORAL,
            stroke_width=2.8,
        )
        doc_top = _ch07_rounded_header(doc, height=0.30, color=CORAL, opacity=0.26)
        s_head = ar_title("حالة الموازنة", size=42, color=CREAM, max_width=4.1, alignment="RIGHT", max_lines=1, strict_single_line=True)
        s_b1 = _ch07_bullet_line("مسودة فقط", CORAL, max_width=4.1, size=38)
        s_b2 = _ch07_bullet_line("لم تُصوَّت بعد", GOLD, max_width=4.1, size=38)
        stamp_bg = RoundedRectangle(corner_radius=0.08, width=2.95, height=0.72, fill_color="#3A1025", fill_opacity=0.95, stroke_color=CORAL, stroke_width=2.4)
        stamp_t = ar_title("بلا تصويت", size=38, color=CREAM, max_width=2.70, alignment="CENTER", max_lines=1, strict_single_line=True).next_to(stamp_bg, ORIGIN, buff=0)
        stamp = VGroup(stamp_bg, stamp_t)
        doc_content = rtl_stack(s_head, _ch07_hairline(3.9, CORAL, 0.48), s_b1, s_b2, stamp, buff=0.22, aligned_edge=RIGHT).next_to(
            doc.get_center() + DOWN * 0.14, ORIGIN, buff=0
        )
        summary = VGroup(doc, doc_top, doc_content)

        split = rtl_row(tl, summary, buff=0.44)
        grid.place_in_body(split, header_mob=hdr, gap=0.20)

        tl_line = Line(tl.rail.get_top(), tl.rail.get_bottom(), stroke_opacity=0)
        tl_pkts = _ch07_attach_flow_packets(self, tl_line, color=GOLD, count=2, radius=0.06, speed=0.48)
        _ch07_attach_pulse_glow(self, stamp_bg, base_op=0.78, amp=0.20, freq=2.6)

        def go(scene):
            scene.play(
                ShowPassingFlash(tl_line.copy().set_stroke(GOLD, width=5.0), time_width=0.45, run_time=0.90),
                Indicate(stamp_bg, color=CORAL, scale_factor=1.08, run_time=0.85),
            )

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s53e.discussed"),
                (VGroup(tl.rail, tl_line, tl_pkts), "create", "s53e.discussed"),
                (tl.rows[0], "right", "s53e.discussed"),
                (tl.rows[1], "right", "s53e.statement"),
                (tl.rows[2], "right", "s53e.update"),
                (summary, "grow", "s53e.two"),
            ],
            motion=go,
        )


# ------------------------------------------------------------------ S53F


class S53FCelebrityAdFees(ShotScene):
    """Commanding 2:3 Marsoumi portrait on RIGHT + Crisp Native Manim Smartphone Screen showing
    sponsored ad fee audit ('بلا نسبة')."""

    def lint_frame(self, *args, min_font_size: float | None = None, **kwargs):
        return super().lint_frame(*args, min_font_size=21.0 if min_font_size is None else min_font_size, **kwargs)

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s53f_celebrity_ad_fees.jpg",
            focus=(0.50, 0.48),
            darken=0.32,
            tint=0.42,
            sat=0.72,
            blur=2.2,
            scrims=(
                ("top", 0.90, 0.50),
                ("bottom", 0.90, 0.52),
                ("left", 0.88, 0.58),
                ("right", 0.84, 0.54),
            ),
            glow=(0.50, 0.40, (240, 180, 41), 6),
        )
        grid = rtl_grid()

        portrait = framed_portrait_clean(
            "نبيل المرسومي.png",
            width=3.60,
            height=5.40,
            border=CORAL,
            border_width=10,
            focus=(0.50, 0.26),
        )

        title_mob = _ch07_ar_scaled("رسوم إعلانات المشاهير", size=38, color=CREAM, max_width=5.4, alignment="RIGHT")
        speaker_name = _ch07_ar_scaled("نبيل المرسومي — خبير اقتصادي", size=26, color=C.GOLD_LIGHT, max_width=7.1, alignment="RIGHT")

        phone = _ch07_clean_phone(
            accent=CORAL,
            badge_text="غير معلنة",
            title_text="إعلان ممول",
            sub_text="بلا نسبة",
            icon_name="megaphone-fill",
            width=1.78,
            height=3.55,
        )

        hero_row = rtl_row(
            _ch07_accent_rail(0.48, CORAL, width=0.07),
            _ch07_ar_scaled("بلا نسبة منشورة", size=30, color="#FFD6DE", max_width=4.55, alignment="RIGHT"),
            buff=0.14,
        )
        l_b1 = _ch07_bullet_scaled("رسوم مقترحة على الإعلانات", GOLD, max_width=4.85, size=23)
        l_b2 = _ch07_bullet_scaled("مسودة بلا رقم منشور", CREAM, max_width=4.85, size=23)
        text_col = rtl_stack(hero_row, l_b1, l_b2, buff=0.28, aligned_edge=RIGHT)

        lower_split = rtl_row(text_col, phone, buff=0.44)
        col = rtl_stack(
            speaker_name,
            _ch07_hairline(6.8, CORAL, 0.48),
            lower_split,
            buff=0.22,
            aligned_edge=RIGHT,
        )
        hdr, col = _ch07_layout_portrait_shot(grid, portrait, title_mob, col, accent=CORAL, title_gap=0.52)

        _ch07_attach_float(self, phone, amp=0.04, freq=1.6)

        def go(scene):
            scene.play(
                Indicate(hero_row, color=GOLD, scale_factor=1.06, run_time=0.85),
                Wiggle(phone, scale_value=1.04, rotation_angle=0.03, n_wiggles=2, run_time=0.85),
            )

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s53f.fees"),
                (portrait, "right", "s53f.fees"),
                (speaker_name, "right", "s53f.fees"),
                (hero_row, "zoom", "s53f.norate"),
                (VGroup(l_b1, l_b2), "up", "s53f.norate"),
                (phone, "grow", "s53f.creators"),
            ],
            motion=go,
        )


# ------------------------------------------------------------------ S53C


class S53CArticle19Retain80(ShotScene):
    """Hero 3D Radial Gauge (80%) with rotating orbital dial + animated 80%/20% retention pipeline."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s53c_article19_court_hall.jpg",
            focus=(0.5, 0.5),
            darken=0.22,
            tint=0.40,
            sat=0.65,
            blur=5.0,
            scrims=(
                ("top", 0.88, 0.52),
                ("bottom", 0.90, 0.54),
                ("left", 0.78, 0.54),
                ("right", 0.78, 0.52),
            ),
            glow=(0.5, 0.42, (240, 180, 41), 18),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "صلاحية الرسوم والاحتفاظ",
            accent=GOLD,
            title_size=48,
        )

        # Primary RIGHT: commanding 3D radial gauge (80%) + rotating orbital telemetry ring
        gauge = radial_gauge_3d(
            0.80,
            outer_radius=1.78,
            inner_radius=1.24,
            depth=0.36,
            color=GOLD,
            track_color="#3A2468",
            center_label="80%",
            subtitle="يحتفظون بها",
            label_size=64,
            subtitle_size=38,
            tilt_deg=(18.0, 0.0),
        )
        orbit_ring = _ch07_orbital_telemetry_ring(radius=1.84, color=GOLD, accent=TEAL).next_to(gauge.get_center() + UP * 0.44, ORIGIN, buff=0)
        gauge_unit = VGroup(orbit_ring, gauge)

        # Secondary LEFT: Article 19 breakdown + live 80%/20% retention split bar
        art_title = ar_title("المادة 19 لسنة 2027", size=44, color=C.GOLD_LIGHT, max_width=6.0, alignment="RIGHT", max_lines=1, strict_single_line=True)
        p1 = _ch07_bullet_line("فرض وتعديل الرسوم", GOLD, max_width=6.0, size=38)
        p2 = _ch07_bullet_line("للمحافظين والوزراء", TEAL, max_width=6.0, size=38)

        # Animated 80% retain vs 20% treasury flow bar
        bar_bg = RoundedRectangle(corner_radius=0.08, width=5.8, height=0.30, fill_color="#2A1C4E", fill_opacity=0.90, stroke_color=GOLD, stroke_width=1.6, stroke_opacity=0.55)
        bar_80 = RoundedRectangle(corner_radius=0.08, width=5.8 * 0.80, height=0.30, fill_color=GOLD, fill_opacity=0.95, stroke_width=0).align_to(bar_bg, RIGHT)
        bar_20 = RoundedRectangle(corner_radius=0.08, width=5.8 * 0.18, height=0.30, fill_color=TEAL, fill_opacity=0.88, stroke_width=0).align_to(bar_bg, LEFT)
        flow_ln = Line(bar_80.get_right() + LEFT * 0.08, bar_80.get_left() + RIGHT * 0.08, stroke_opacity=0)
        flow_pkts = _ch07_attach_flow_packets(self, flow_ln, color=CREAM, count=3, radius=0.05, speed=0.58)
        split_bar = VGroup(bar_bg, bar_80, bar_20, flow_ln, flow_pkts)

        detail_stack = rtl_stack(art_title, _ch07_hairline(5.8, GOLD, 0.48), p1, p2, split_bar, buff=0.28, aligned_edge=RIGHT)
        detail = rtl_row(_ch07_accent_rail(float(detail_stack.height) + 0.18, GOLD, width=0.09), detail_stack, buff=0.26)

        split = rtl_row(gauge_unit, detail, buff=0.52)
        grid.place_in_body(split, header_mob=hdr, gap=0.16)

        _ch07_attach_spin(self, orbit_ring, rate=0.36)
        _ch07_attach_float(self, gauge, amp=0.03, freq=1.4)

        def go(scene):
            scene.play(
                Flash(gauge.get_center(), color=GOLD, line_length=0.20, flash_radius=1.05, run_time=0.60),
                Indicate(split_bar, color=TEAL, scale_factor=1.05, run_time=0.85),
            )

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s53c.article"),
                (gauge_unit, "grow", "s53c.eighty"),
                (art_title, "right", "s53c.who"),
                (VGroup(p1, p2, split_bar), "up", "s53c.who"),
            ],
            motion=go,
        )


# ------------------------------------------------------------------ S53D


class S53DTax20CancelledVs10(ShotScene):
    """Honest 20:10 RTL bars + Judicial-Cancel vs Draft Status Stamps & Animated Comparison Caliper."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "documents.jpg",
            focus=(0.50, 0.48),
            darken=0.52,
            tint=0.36,
            sat=0.78,
            blur=1.6,
            scrims=(("top", 0.88, 0.48), ("bottom", 0.90, 0.52)),
            glow=(0.50, 0.42, (251, 113, 133), 16),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "فرق النسبتين وأساس الحساب",
            accent=GOLD,
            title_size=48,
        )

        # Concrete Visual Object: Dual Status Stamp Badges (أُلغيت قضائياً vs مسودة 2027)
        def _status_stamp(code: str, lbl: str, col: str) -> VGroup:
            box = RoundedRectangle(corner_radius=0.14, width=5.25, height=0.84, fill_color=_SURFACE_DARK, fill_opacity=0.92, stroke_color=col, stroke_width=2.6)
            row = rtl_row(
                bignum(code, size=46, color=col),
                ar_title(lbl, size=38, color=CREAM, max_width=3.6, alignment="RIGHT", max_lines=1, strict_single_line=True),
                buff=0.20,
            ).next_to(box, ORIGIN, buff=0)
            return VGroup(box, row)

        st_cancel = _status_stamp("20%", "أُلغيت قضائياً", CORAL)
        st_draft = _status_stamp("10%", "مسودة 2027", TEAL)
        stamps_row = rtl_row(st_cancel, st_draft, buff=0.52)

        bars = bar_chart_rtl(
            [
                ("أُلغيت قضائياً (أيار 2026)", 20, "20%", CORAL),
                ("المقترحة بمسودة 2027", 10, "10%", TEAL),
            ],
            max_value=100.0,
            width=11.10,
            bar_height=0.22,
            row_buff=0.16,
            label_size=38,
            is_percent=True,
        )
        basis = _ch07_takeaway_strip("أساس الحساب يختلف كلياً بين النسبتين", GOLD, width=11.10)
        body = rtl_stack(stamps_row, bars, basis, buff=0.20, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.12)

        _ch07_attach_pulse_glow(self, st_cancel[0], base_op=0.76, amp=0.20, freq=2.6)
        _ch07_attach_pulse_glow(self, st_draft[0], base_op=0.76, amp=0.20, freq=2.6, phase=1.3)

        def go(scene):
            scene.play(
                LaggedStart(
                    Indicate(st_cancel, color=CORAL, scale_factor=1.07),
                    Indicate(st_draft, color=GOLD, scale_factor=1.07),
                    lag_ratio=0.22,
                    run_time=0.90,
                ),
                Circumscribe(basis, color=GOLD, fade_out=True, run_time=0.85),
            )

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s53d.twenty"),
                (st_cancel, "pop", "s53d.cancelled"),
                (bars.rows[0], "right", "s53d.cancelled"),
                (st_draft, "pop", "s53d.ten"),
                (bars.rows[1], "right", "s53d.ten"),
                (basis, "up", "s53d.basis"),
            ],
            motion=go,
        )
