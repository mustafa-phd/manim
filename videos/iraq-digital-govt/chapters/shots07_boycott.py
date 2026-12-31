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
    BUDGET_2027_ARTICLE19_TITLE_AR,
    BUDGET_2027_CABINET_SESSION_DATE_AR,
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
    TAX_BASIS_HEDGED_STRIP_AR,
    YASIRI_DEPARTMENTS_MIN_AR,
    YASIRI_SECONDARY_SOURCE_CAVEAT_AR,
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
    LaggedStart,
    Line,
    Polygon,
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
    smartphone_mockup,
    timeline_nodes_rtl,
)
from chapters._helpers import (
    cine_cued_hud as cine,
)
from chapters._helpers import (
    play_pill_rehook as _play_rehook_beat,
)
from components import C, ShotScene
from components.arabic import ar, ar_body_line, ar_date_range
from components.badges import bignum
from components.cards import layout_portrait_shot as _ch07_layout_portrait_shot
from components.charts import rtl_bar_track
from components.layout import (
    align_rtl_columns,
    bullet_line as _ch07_bullet_line,
    centered_stack,
    divider,
    flow_conduit,
    mark_lint_ignore as _mark_lint_ignore,
    orbital_telemetry_ring as _ch07_orbital_telemetry_ring,
    rtl_rail_column,
    scaled_ar_label as _scaled_ar_label,
    scaled_bullet_line as _ch07_bullet_scaled,
    split_columns,
)
from components.shot_helpers import attach_fg_flow_packets, attach_fg_pulse
from components.three_d import dossier_3d, radial_gauge_3d
from components.tokens import SIZE
from components.badges import CORAL, GOLD, SKY, TEAL, pct_num

CREAM = C.CREAM
_SURFACE_DARK = C.PANEL_DARK

_ch07_ar_scaled = partial(_scaled_ar_label, fit_via_scale=True)


def _ch07_body_takeaway(text: str, accent: str, width: float = 11.10) -> VGroup:
    """Boxless editorial takeaway strip at SIZE.body (26pt Regular via ar_body_line)."""
    lbl = ar_body_line(
        text, size=SIZE.body, color=CREAM, max_width=width - 0.55,
        alignment="RIGHT", strict_single_line=True,
    )
    bar = divider(accent, width=0.07, height=max(0.50, float(lbl.height) + 0.10), orientation="v", style="bar", opacity=0.95)
    row = rtl_row(bar, lbl, buff=0.22)
    rule = divider(accent, width=width, opacity=0.38, stroke_width=1.6)
    return VGroup(rule, row).arrange(DOWN, buff=0.18, aligned_edge=RIGHT)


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
            title_size=SIZE.main_title,
        )

        # Primary RIGHT: proportional seat bars + accurately attributed 18-seat named bloc matrix (8+6+4)
        bars = bar_chart_rtl(
            [
                ("إشراقة كانون", 8, "8 نواب", TEAL),
                ("حقوق", 6, "6 نواب", GOLD),
                ("أبشر يا عراق", 4, "4 نواب", CORAL),
            ],
            max_value=8.0,
            width=6.15,
            bar_height=0.10,
            depth=0.08,
            row_buff=0.26,
            label_size=SIZE.body,
        )
        for _row in bars.rows:
            if getattr(_row, "value_mob", None) is not None:
                _row.value_mob.set_color(CREAM)

        # 18 color-coded seat tiles (8 TEAL + 6 GOLD + 4 CORAL) paired strictly with the 3 named blocs on RIGHT
        seat_colors = ([TEAL] * 8) + ([GOLD] * 6) + ([CORAL] * 4)
        seat_tiles = VGroup()
        for idx, col in enumerate(seat_colors):
            r, c = divmod(idx, 9)
            tile = RoundedRectangle(
                corner_radius=0.06,
                width=0.48,
                height=0.34,
                fill_color=col,
                fill_opacity=0.92,
                stroke_color=CREAM,
                stroke_width=1.0,
                stroke_opacity=0.35,
            )
            tile.next_to([(4.0 - c) * 0.58, (0.5 - r) * 0.44, 0], ORIGIN, buff=0)
            seat_tiles.add(tile)
        seat_tiles.next_to([0, 0, 0], ORIGIN, buff=0)
        seats_caption = ar_body_line("18 مقعداً للكتل الثلاث المعلنة", size=24, color=C.TEXT_SOFT, max_width=6.0, alignment="RIGHT", max_lines=1, strict_single_line=True, weight="NORMAL")
        named_col = rtl_stack(bars, seat_tiles, seats_caption, buff=0.22, aligned_edge=RIGHT)

        # Secondary LEFT: strictly "كتل أخرى" (no named-bloc seat tiles misattributed here)
        sec_hdr = ar_title(
            "كتل أخرى",
            size=SIZE.subhead,
            color=C.SKY_TINT,
            max_width=3.8,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        sec_b1 = _ch07_bullet_line("بدر ومستقلون", SKY, max_width=3.9, size=SIZE.body)
        sec_b2 = _ch07_bullet_line("مواقف متفرقة", SKY, max_width=3.9, size=SIZE.body)
        panel_content = rtl_stack(
            sec_hdr,
            divider(color=SKY, width=3.6, opacity=0.48, stroke_width=1.6),
            sec_b1,
            sec_b2,
            buff=0.28,
            aligned_edge=RIGHT,
        )
        others_rail = divider(color=SKY, width=0.09, height=float(panel_content.height), orientation="v", style="bar", opacity=0.95)
        others_col = rtl_row(others_rail, panel_content, buff=0.26, aligned_edge=UP)

        v_div = divider(color=GOLD, height=3.80, orientation="v", stroke_width=1.8, opacity=0.38)
        split = split_columns(named_col, others_col, buff=0.48, aligned_edge=ORIGIN, divider=v_div)
        grid.place_in_body(split, header_mob=hdr, gap=0.22)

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
                (Group(bars.rows[2], seat_tiles, seats_caption), "right", "s45.abshir"),
                (VGroup(v_div, others_col), "grow", "s45.badr"),
            ],
            motion=go,
            fg_motion=[
                ("float", seat_tiles, {"amp": 0.03, "freq": 1.4}),
                ("pulse", bars.rows[0], {"base_op": 0.88, "amp": 0.10, "freq": 2.0}),
                ("pulse", others_rail, {"base_op": 0.82, "amp": 0.16, "freq": 2.2, "phase": 1.1}),
            ],
        )


# ------------------------------------------------------------------ S46


class S46WhyBoycott(ShotScene):
    """26-Portfolio Cabinet Grid Schematic (25 filled + 1 flashing vacant + 3 deputies) + KPI strip."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s46_cabinet_expansion_25.jpg",
            focus=(0.5, 0.45),
            darken=0.26,
            tint=0.44,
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
            title_size=SIZE.main_title,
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

        def _metric(num_txt: str, unit_txt: str, col: str, num_col: str) -> VGroup:
            return rtl_row(
                divider(color=col, width=0.045, height=0.76, orientation="v", style="bar", opacity=0.95),
                bignum(num_txt, size=50, color=num_col),
                ar_body_line(unit_txt, size=SIZE.body, color=CREAM, max_width=3.35, alignment="RIGHT", max_lines=1, strict_single_line=True, weight="NORMAL"),
                buff=0.14,
            )

        m1 = _metric("25/26", "وزيراً", CORAL, C.CORAL_SOFT)
        m2 = _metric("1", "حقيبة شاغرة", GOLD, C.GOLD_TINT)
        m3 = _metric("3", "نواب رئيس", TEAL, C.TEAL)
        metrics_row = rtl_row(m1, m2, m3, buff=0.22)

        note = _ch07_body_takeaway("مقاطعة الجلسة كلها لا الوزارة وحدها", GOLD, width=11.10)
        body = rtl_stack(cab_schematic, metrics_row, note, buff=0.28, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.16)

        def go(scene):
            anims = [Indicate(metrics_row, color=GOLD, scale_factor=1.04, run_time=0.85)]
            if vacant_tile is not None:
                anims.append(Flash(vacant_tile.get_center(), color=CORAL, line_length=0.18, flash_radius=0.35, run_time=0.65))
            scene.play(*anims)

        fg_specs = [("float", dep_nodes, {"amp": 0.024, "freq": 1.5})]
        if vacant_tile is not None:
            fg_specs.append(("pulse", vacant_tile, {"base_op": 0.65, "amp": 0.30, "freq": 3.0}))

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
            fg_motion=fg_specs,
        )


# ------------------------------------------------------------------ S47


class S47Attendance261(ShotScene):
    """True Parliament Hemicycle Chamber Diagram (261 TEAL vs 68 CORAL) + live KPIs & RTL bars."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "antar_square.jpg",
            focus=(0.5, 0.45),
            darken=0.34,
            tint=0.32,
            sat=0.78,
            blur=1.8,
            scrims=(("top", 0.78, 0.40), ("bottom", 0.80, 0.42)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "حضور جلسة التصويت",
            accent=TEAL,
            title_size=SIZE.main_title,
        )

        # Concrete Visual Object on RIGHT: Full-presence Semi-Circular Parliament Hemicycle Chamber
        hemi = _hemicycle_chamber(present_ratio=261.0 / 329.0, radius=1.88)

        # KPI Counters on LEFT of hemicycle spanning full 11.20 safe width (zero side voids)
        def _kpi(val: str, lbl: str, col: str, sz: int) -> VGroup:
            return rtl_row(
                divider(color=col, width=0.055, height=0.60, orientation="v", style="bar", opacity=0.95),
                bignum(val, size=sz, color=CREAM),
                ar_title(lbl, size=34, color=CREAM, max_width=3.6, alignment="RIGHT", max_lines=1, strict_single_line=True, weight="BOLD"),
                buff=0.24,
            )

        k_pres = _kpi("261", "حاضر", TEAL, 54)
        k_abs = _kpi("68", "غائب", CORAL, 48)
        k_tot = _kpi("329", "مقعداً", GOLD, 46)
        kpis = rtl_stack(k_pres, k_abs, k_tot, buff=0.20, aligned_edge=RIGHT)

        vsep = divider(color=GOLD, height=2.25, orientation="v", stroke_width=1.6, opacity=0.40)
        top_split = split_columns(hemi, kpis, buff=1.05, aligned_edge=ORIGIN, divider=vsep)

        bars = bar_chart_rtl(
            [
                ("الحاضرون في القاعة", 261, "79%", TEAL),
                ("الغائبون عن الجلسة", 68, "21%", CORAL),
            ],
            max_value=329.0,
            width=11.10,
            bar_height=0.10,
            depth=0.08,
            row_buff=0.16,
            label_size=26,
            is_percent=True,
        )
        for _row in bars.rows:
            if getattr(_row, "value_mob", None) is not None:
                _row.value_mob.set_color(CREAM)
        body = rtl_stack(top_split, bars, buff=0.26, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.18)

        def go(scene):
            scene.play(
                Flash(hemi.get_center(), color=TEAL, line_length=0.20, flash_radius=0.95, run_time=0.60),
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
                (hemi, "grow", "s47.seats"),
                (k_pres, "zoom", "s47.present"),
                (k_tot, "up", "s47.total"),
                (k_abs, "grow", "s47.absent"),
                (bars, "right", "s47.seats"),
            ],
            motion=go,
            fg_motion=[
                ("float", hemi, {"amp": 0.03, "freq": 1.4}),
                ("pulse", hemi[1], {"base_op": 0.84, "amp": 0.14, "freq": 2.2}),
                ("pulse", k_pres[0], {"base_op": 0.85, "amp": 0.14, "freq": 2.0, "phase": 1.0}),
            ],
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
            "كم نائباً قاطع فعلياً؟",
            accent=GOLD,
            title_size=SIZE.main_title,
        )

        bars = bar_chart_rtl(
            [
                ("إجمالي الغائبين عن الجلسة", 68, "68 نائباً", C.SKY_TINT),
                ("المقاطعون المعلنون رسمياً", 18, "18 نائباً", CORAL),
            ],
            max_value=68.0,
            width=11.10,
            bar_height=0.10,
            depth=0.08,
            row_buff=0.22,
            label_size=SIZE.body,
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
        gap_txt = ar_body_line("نائباً غائباً بلا موقف معلن", size=SIZE.body, color=CREAM, max_width=8.6, alignment="RIGHT", strict_single_line=True)
        gap_row = rtl_row(divider(color=GOLD, width=0.045, height=0.96, orientation="v", style="bar", opacity=0.95), gap_num, gap_txt, buff=0.26)

        body = rtl_stack(bars, strip_grp, gap_row, buff=0.28, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.16)

        attach_fg_pulse(self, gold_bracket, base_opacity=0.72, amp=0.24, freq=2.6)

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
            fg_motion=[
                ("pulse", seat_strip[:9], {"base_op": 0.85, "amp": 0.15, "freq": 2.4}),
                ("float", seat_strip[9:], {"amp": 0.022, "freq": 1.4}),
            ],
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
            title_size=SIZE.main_title,
        )

        # Concrete Visual Object in Center: Institutional Gate / Doorway Valve Prop
        frame = RoundedRectangle(corner_radius=0.14, width=1.65, height=2.80, fill_color=_SURFACE_DARK, fill_opacity=0.90, stroke_color=GOLD, stroke_width=2.8)
        door_leaf = Polygon([-0.60, -1.14, 0], [0.16, -0.92, 0], [0.16, 0.92, 0], [-0.60, 1.14, 0], fill_color=CORAL, fill_opacity=0.28, stroke_color=CORAL, stroke_width=2.4)
        knob = Dot([0.02, 0.0, 0], radius=0.08, color=GOLD)
        glow_ring = Circle(radius=0.40, stroke_color=GOLD, stroke_width=2.0, stroke_opacity=0.55).next_to([0.34, 0.0, 0], ORIGIN, buff=0)
        gate_prop = VGroup(frame, glow_ring, door_leaf, knob)

        # Primary RIGHT (CORAL) — generously separated from center door frame
        r_head = ar_title("مخاوف الكتل", size=38, color=CORAL, max_width=3.85, alignment="RIGHT", max_lines=1, strict_single_line=True)
        r_b1 = _ch07_bullet_line("درجات خاصة", CORAL, max_width=3.85, size=26)
        r_b2 = _ch07_bullet_line("توسيع المحاصصة", CORAL, max_width=3.85, size=26)
        r_stack = rtl_stack(r_head, divider(color=CORAL, width=3.45, opacity=0.5, stroke_width=1.6), r_b1, r_b2, buff=0.30, aligned_edge=RIGHT)
        right_col = rtl_row(divider(color=CORAL, width=0.10, height=float(r_stack.height), orientation="v", style="bar", opacity=0.95), r_stack, buff=0.18, aligned_edge=UP)

        # Secondary LEFT (TEAL)
        l_head = ar_title("المطلب المعلن", size=38, color=TEAL, max_width=3.85, alignment="RIGHT", max_lines=1, strict_single_line=True)
        l_b1 = _ch07_bullet_line("تقليل المناصب", TEAL, max_width=3.85, size=26)
        l_b2 = _ch07_bullet_line("ضبط الإنفاق", TEAL, max_width=3.85, size=26)
        l_stack = rtl_stack(l_head, divider(color=TEAL, width=3.45, opacity=0.5, stroke_width=1.6), l_b1, l_b2, buff=0.30, aligned_edge=RIGHT)
        left_col = rtl_row(divider(color=TEAL, width=0.09, height=float(l_stack.height), orientation="v", style="bar", opacity=0.95), l_stack, buff=0.18, aligned_edge=UP)

        split = rtl_row(right_col, gate_prop, left_col, buff=0.44)
        grid.place_in_body(split, header_mob=hdr, gap=0.22)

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
            fg_motion=[
                ("float", gate_prop, {"amp": 0.032, "freq": 1.4}),
                ("pulse", glow_ring, {"base_op": 0.60, "amp": 0.28, "freq": 2.4}),
            ],
        )


# ------------------------------------------------------------------ S50


class S50YasiriWarning(ShotScene):
    """Commanding 2:3 Yasiri portrait on RIGHT + Branching Ministry Org-Chart Pyramid on LEFT."""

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

        full_hdr_w = grid.safe_x - grid.LOGO_CLEAR_LEFT_X
        title_mob = ar_title("تحذير من التوسع الهيكلي", size=SIZE.main_title, color=CREAM, max_width=full_hdr_w, alignment="RIGHT", max_lines=1, strict_single_line=True, weight="BOLD")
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
        org_pkts = _mark_lint_ignore(attach_fg_flow_packets(self, links[2], color=GOLD, count=2, radius=0.042, speed=0.55))
        org_tree = VGroup(links, apex, tier2, tier3, org_pkts)

        dept_row = rtl_row(
            divider(color=GOLD, width=0.045, height=0.48, orientation="v", style="bar", opacity=0.95),
            _ch07_ar_scaled(YASIRI_DEPARTMENTS_MIN_AR, size=26, color=C.GOLD_LIGHT, max_width=5.4, alignment="RIGHT", weight="BOLD"),
            buff=0.14,
        )
        sect_row = rtl_row(
            divider(color=CORAL, width=0.045, height=0.48, orientation="v", style="bar", opacity=0.95),
            _ch07_ar_scaled("أكثر من", size=24, color=C.TEXT_SOFT, max_width=1.45, alignment="RIGHT"),
            bignum("75", size=38, color=CORAL),
            _ch07_ar_scaled("شعبة إدارية جديدة", size=24, color=CREAM, max_width=3.8, alignment="RIGHT"),
            buff=0.14,
        )
        caveat_lbl = _ch07_ar_scaled(
            YASIRI_SECONDARY_SOURCE_CAVEAT_AR,
            size=24,
            color=C.TEXT_SOFT,
            max_width=6.6,
            alignment="RIGHT",
        )

        hl = divider(color=CORAL, width=6.8, opacity=0.45, stroke_width=1.6)
        col = rtl_stack(
            speaker_lbl,
            hl,
            org_tree,
            dept_row,
            sect_row,
            caveat_lbl,
            buff=0.20,
            aligned_edge=RIGHT,
        )
        hdr, col = _ch07_layout_portrait_shot(grid, portrait, title_mob, col, accent=CORAL, title_gap=0.58)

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
                (VGroup(speaker_lbl, hl), "right", "s50.who"),
                (org_tree, "grow", "s50.dept"),
                (dept_row, "zoom", "s50.dept"),
                (VGroup(sect_row, caveat_lbl), "zoom", "s50.section"),
            ],
            motion=go,
            fg_motion=[
                ("float", org_tree, {"amp": 0.025, "freq": 1.6}),
                ("pulse", apex, {"base_op": 0.86, "amp": 0.14, "freq": 2.2}),
                ("pulse", tier2, {"base_op": 0.84, "amp": 0.14, "freq": 2.0, "phase": 1.0}),
            ],
        )


# ------------------------------------------------------------------ S51


class S51CountingUnits(ShotScene):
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
            title_size=SIZE.main_title,
        )

        # Concrete Visual Object RIGHT: 5x5 = 25 GOLD Department Grid (clear Arabic phrasing: 25 قسماً على الأقل)
        r_head = ar_title(
            YASIRI_DEPARTMENTS_MIN_AR,
            size=34,
            color=C.GOLD_LIGHT,
            max_width=4.8,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
            weight="BOLD",
        )
        grid25 = _unit_grid(5, 5, GOLD, cell=0.31, gap=0.09)
        r_sub = _ch07_bullet_line("العدّ بالأقسام", GOLD, max_width=4.8, size=SIZE.body)
        r_rule = divider(color=GOLD, width=4.7, opacity=0.48, stroke_width=1.6)

        # Concrete Visual Object LEFT: 15x5 = 75 CORAL Section Grid (clear Arabic phrasing: أكثر من 75)
        l_head = rtl_row(
            ar_body_line("أكثر من", size=SIZE.body, color=C.TEXT_SOFT, max_width=1.7, alignment="RIGHT", max_lines=1, strict_single_line=True, weight="NORMAL"),
            bignum("75", size=58, color=C.CORAL_TINT),
            ar_body_line("شعبة", size=SIZE.body, color=CREAM, max_width=1.8, alignment="RIGHT", max_lines=1, strict_single_line=True, weight="NORMAL"),
            buff=0.14,
        )
        grid75 = _unit_grid(15, 5, CORAL, cell=0.22, gap=0.075)
        l_sub = _ch07_bullet_line("العدّ بالشعب", CORAL, max_width=4.8, size=SIZE.body)
        l_rule = divider(color=CORAL, width=4.7, opacity=0.48, stroke_width=1.6)

        # Symmetric RTL columns centering each grid cleanly under its own header & sub-label
        sep = divider(color=GOLD, width=0.03, height=3.85, orientation="v", style="bar", opacity=0.95).set_fill(opacity=0.38)
        r_top = rtl_stack(r_head, r_rule, buff=0.18, aligned_edge=RIGHT)
        l_top = rtl_stack(l_head, l_rule, buff=0.18, aligned_edge=RIGHT)
        r_body = centered_stack(r_top, grid25, r_sub, buff=0.28)
        l_body = centered_stack(l_top, grid75, l_sub, buff=0.28)
        r_body.title_mob, r_body.visual = r_top, grid25
        l_body.title_mob, l_body.visual = l_top, grid75

        col_h = max(float(r_body.height), float(l_body.height))
        right_col = rtl_rail_column(r_body, GOLD, rail_width=0.05, buff=0.24, aligned_edge=ORIGIN, height=col_h)
        left_col = rtl_rail_column(l_body, CORAL, rail_width=0.05, buff=0.24, aligned_edge=ORIGIN, height=col_h)
        right_col.title_mob, right_col.visual = r_top, grid25
        left_col.title_mob, left_col.visual = l_top, grid75

        split = split_columns(right_col, left_col, buff=0.46, aligned_edge=UP, divider=sep, symmetric=True)
        align_rtl_columns([right_col, left_col])
        l_top.align_to(r_top, DOWN)
        icon_gap = 0.85
        grid25.next_to(sep, RIGHT, buff=icon_gap, coor_mask=[1, 0, 0])
        grid75.next_to(sep, LEFT, buff=icon_gap, coor_mask=[1, 0, 0])
        grid75.match_y(grid25)
        l_sub.align_to(r_sub, UP)
        sep.match_y(right_col)

        caveat_note = _ch07_ar_scaled(
            YASIRI_SECONDARY_SOURCE_CAVEAT_AR,
            size=24,
            color=C.TEXT_SOFT,
            max_width=10.4,
            alignment="CENTER",
        )
        full_body = VGroup(split, caveat_note).arrange(DOWN, buff=0.22)
        grid.place_in_body(full_body, header_mob=hdr, gap=0.18)
        self.divider = sep
        self.right_icon = grid25
        self.left_icon = grid75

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
                (VGroup(left_col, caveat_note), "grow", "s51.over75"),
            ],
            motion=go,
            fg_motion=[
                ("float", grid25, {"amp": 0.028, "freq": 1.4, "phase": 0.0}),
                ("float", grid75, {"amp": 0.028, "freq": 1.4, "phase": 1.4}),
                ("pulse", r_rule, {"base_op": 0.72, "amp": 0.22, "freq": 2.2, "phase": 0.0}),
                ("pulse", l_rule, {"base_op": 0.72, "amp": 0.22, "freq": 2.2, "phase": 1.2}),
            ],
        )


# ------------------------------------------------------------------ S52


class S52Number950vs590(ShotScene):
    """Boxless Cabinet Decree Comparison (950 vs 590) with true-3D A4 (1:1.414) dossiers & digit-swap bridge."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "stamp_office.jpg",
            focus=(0.5, 0.5),
            darken=0.44,
            tint=0.40,
            sat=0.65,
            blur=5.2,
            scrims=(("bottom", 0.90, 0.54), ("top", 0.88, 0.48)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "خطأ استشهاد لو وثيقة؟",
            accent=GOLD,
            title_size=SIZE.main_title,
        )

        def _decree_unit(
            num_txt: str,
            sub1: str,
            sub2: str,
            col: str,
            cover_hex: str,
            sub2_col: str | None = None,
        ) -> VGroup:
            doss = dossier_3d(
                width=1.75,
                depth=0.22,
                cover_color=cover_hex,
                accent=col,
                clause_lines=4,
                tilt_deg=(14, -18),
            )
            head_row = rtl_row(
                ar_body_line(
                    "قرار",
                    size=28,
                    color=C.TEXT_SOFT,
                    max_width=1.30,
                    alignment="RIGHT",
                    max_lines=1,
                    strict_single_line=True,
                    weight="NORMAL",
                ),
                bignum(num_txt, size=56, color=col),
                buff=0.14,
            )
            b1 = _ch07_bullet_line(sub1, col, max_width=2.95, size=26)
            b2 = _ch07_bullet_line(sub2, sub2_col or col, max_width=2.95, size=26)
            meta = rtl_stack(head_row, divider(color=col, width=2.75, opacity=0.48, stroke_width=1.6), b1, b2, buff=0.22, aligned_edge=RIGHT)
            return rtl_row(doss, meta, buff=0.24, aligned_edge=UP)

        doc_950 = _decree_unit(CITED_DECISION_AR, "قول الياسري", "غير منشور", CORAL, C.CRIMSON_DARK)
        doc_590 = _decree_unit(CABINET_DECISION_AR, "القرار المتداول", MERGED_ENTITIES_CAVEAT_AR, TEAL, C.TEAL_SURFACE, GOLD)

        swap_txt = bignum("⇄", size=46, color=CREAM)
        split = rtl_row(doc_950, swap_txt, doc_590, buff=0.28)
        clash = _ch07_body_takeaway("خطأ استشهاد أم وثيقة أخرى لم تُنشر؟", GOLD, width=11.10)
        body = rtl_stack(split, clash, buff=0.40, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.24)

        attach_fg_pulse(self, swap_txt, base_opacity=0.84, amp=0.14, freq=2.8)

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
            fg_motion=[
                ("float", doc_950[0], {"amp": 0.028, "freq": 1.4, "phase": 0.0}),
                ("float", doc_590[0], {"amp": 0.028, "freq": 1.4, "phase": 1.5}),
            ],
        )


# ------------------------------------------------------------------ S52b


class S52bStaff300to600(ShotScene):
    """Honest full-width RTL bars + Category B staff caveat + Workforce Scale Strip with generous vertical spacing."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "ch05_07/s52b_ministry_staff_office.jpg",
            focus=(0.5, 0.42),
            darken=0.30,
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
            title_size=SIZE.main_title,
        )

        bars = bar_chart_rtl(
            [
                ("البداية المعلنة", MINISTRY_STAFF_START_TARGET, MINISTRY_STAFF_START_AR, C.SKY_TINT),
                ("الوصول بلا موعد محدد", MINISTRY_STAFF_GROWTH_TARGET, MINISTRY_STAFF_GROWTH_AR, C.GOLD_TINT),
                ("كوادر هيئة البحث العلمي", RESEARCH_AUTHORITY_STAFF_APPROX, RESEARCH_AUTHORITY_STAFF_AR, C.TEAL_TINT),
            ],
            max_value=float(RESEARCH_AUTHORITY_STAFF_APPROX),
            width=11.10,
            bar_height=0.10,
            depth=0.08,
            row_buff=0.22,
            label_size=28,
        )

        # Concrete Visual Object: Workforce Unit Scale Strip (each block = 100 staff)
        blocks = VGroup()
        for i in range(40):
            col = SKY if i < 3 else (GOLD if i < 6 else TEAL)
            b = RoundedRectangle(corner_radius=0.03, width=0.20, height=0.20, fill_color=col, fill_opacity=0.92, stroke_width=0)
            b.next_to([(19.5 - i) * 0.275, 0, 0], ORIGIN, buff=0)
            blocks.add(b)
        blocks.next_to([0, 0, 0], ORIGIN, buff=0)

        staff_caveat = ar_body_line(
            f"تقدير الهيئة: {RESEARCH_AUTHORITY_STAFF_CAVEAT_AR}",
            size=28,
            color=C.GOLD_TINT,
            max_width=10.40,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
            weight="NORMAL",
        )
        q_note = _ch07_body_takeaway("مركز الوزارة أم مع المنقولين؟", CORAL, width=10.40)
        body = rtl_stack(bars, staff_caveat, blocks, q_note, buff=0.24, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.24)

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
            fg_motion=[
                ("pulse", blocks[:6], {"base_op": 0.85, "amp": 0.15, "freq": 2.6}),
                ("float", blocks[:6], {"amp": 0.025, "freq": 1.8}),
            ],
        )


# ------------------------------------------------------------------ S53


class S53PostsBeforeBudget(ShotScene):
    """True-3D Portrait A4 (1:1.414) Fiscal Dossier + Redacted '???' Cost Strip & Boxless Cost Audit."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s53_budget_modern_office.jpg",
            focus=(0.5, 0.5),
            darken=0.26,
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
            title_size=SIZE.main_title,
        )

        # Concrete Visual Object on RIGHT: Portrait 3D A4 Fiscal Dossier + Boxless Redacted Cost Strip
        ledger_doc = dossier_3d(
            width=1.75,
            depth=0.24,
            cover_color=C.SURFACE_ELEVATED,
            accent=GOLD,
            clause_lines=4,
            tilt_deg=(14, -20),
        )
        r_hero = ar_title("بلا ميزانية", size=42, color=C.GOLD_LIGHT, max_width=3.80, alignment="RIGHT", max_lines=1, strict_single_line=True)
        redact_lbl = ar("؟؟؟ د.ع", size=38, color=CREAM)
        redact_rail = divider(color=CORAL, width=0.07, height=max(0.50, float(redact_lbl.height) + 0.08), orientation="v", style="bar", opacity=0.95)
        redact_row = rtl_row(redact_rail, redact_lbl, buff=0.18)
        redact_rule = divider(color=CORAL, width=3.40, opacity=0.72, stroke_width=1.6)
        redact_grp = rtl_stack(redact_row, redact_rule, buff=0.10, aligned_edge=RIGHT)
        r_sub = ar_body_line("جدول الكلفة غير منشور", size=SIZE.body, color=C.TEXT_SOFT, max_width=3.80, alignment="RIGHT", strict_single_line=True)
        r_meta = rtl_stack(r_hero, divider(color=GOLD, width=3.60, opacity=0.48, stroke_width=1.6), redact_grp, r_sub, buff=0.24, aligned_edge=RIGHT)
        ledger_prop = rtl_row(ledger_doc, r_meta, buff=0.28, aligned_edge=ORIGIN)

        # Secondary LEFT (Boxless CORAL 3 single-line bullets spanning full 80% safe width)
        l_head = ar_title("كلفة مجهولة", size=36, color=C.CORAL_TINT, max_width=4.40, alignment="RIGHT", max_lines=1, strict_single_line=True)
        l_b1 = _ch07_bullet_line("مناصب ورواتب", CORAL, max_width=4.40, size=26)
        l_b2 = _ch07_bullet_line("بلا كلفة معلنة", CORAL, max_width=4.40, size=26)
        l_b3 = _ch07_bullet_line("من أين تُدفع؟", GOLD, max_width=4.40, size=26)
        l_stack = rtl_stack(l_head, divider(color=CORAL, width=4.15, opacity=0.48, stroke_width=1.6), l_b1, l_b2, l_b3, buff=0.26, aligned_edge=RIGHT)
        secondary = rtl_rail_column(l_stack, CORAL, rail_width=0.09, buff=0.24, aligned_edge=UP)

        split = rtl_row(ledger_prop, secondary, buff=0.62, aligned_edge=ORIGIN)
        grid.place_in_body(split, header_mob=hdr, gap=0.24)

        def go(scene):
            scene.play(
                Indicate(redact_grp, color=CORAL, scale_factor=1.08, run_time=0.85),
                Flash(ledger_doc.get_center(), color=GOLD, line_length=0.20, flash_radius=1.00, run_time=0.65),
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
            fg_motion=[
                ("float", ledger_doc, {"amp": 0.03, "freq": 1.4}),
                ("pulse", redact_rule, {"base_op": 0.78, "amp": 0.20, "freq": 2.6}),
            ],
        )
        _play_rehook_beat(
            self,
            "rehook.ch07_pocket_tax",
            "والسؤال اللي يهم جيبك أكثر",
            word_timestamps=None,
        )


# ------------------------------------------------------------------ S53B


class S53BBudgetTax10(ShotScene):
    """Commanding 2:3 Marsoumi portrait on RIGHT + Crisp Native Manim Smartphone Screen & 10% tax."""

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

        full_hdr_w = grid.safe_x - grid.LOGO_CLEAR_LEFT_X
        title_mob = ar_title("ضريبة النقال والإنترنت", size=SIZE.main_title, color=CREAM, max_width=full_hdr_w, alignment="RIGHT", max_lines=1, strict_single_line=True, weight="BOLD")
        speaker_name = _ch07_ar_scaled("نبيل المرسومي — خبير اقتصادي", size=SIZE.body, color=C.GOLD_LIGHT, max_width=7.1, alignment="RIGHT", weight="SEMIBOLD")

        # Natural ~9:19.5 smartphone proportions (1.80 / 3.90 = 0.4615) with crisp, non-cramped text
        phone = smartphone_mockup(
            accent=TEAL,
            badge_text="10%",
            title_text="نقال وإنترنت",
            sub_text=None,
            icon_name="phone-fill",
            width=1.80,
            height=3.90,
            show_qr=False,
            show_chip=False,
            show_bars=False,
            title_size=30,
            sub_size=24,
            badge_size=34,
        )

        tax_row = rtl_row(
            divider(color=TEAL, width=0.045, height=0.50, orientation="v", style="bar", opacity=0.95),
            pct_num("10%", size=38, color=C.TEAL_TINT),
            _ch07_ar_scaled("نقال وإنترنت", size=SIZE.body, color=CREAM, max_width=2.8, alignment="RIGHT", weight="SEMIBOLD"),
            buff=0.14,
        )
        b1 = _ch07_bullet_scaled("ضمن مسودة موازنة 2027", GOLD, max_width=4.85, size=24, weight="NORMAL")
        b2 = _ch07_bullet_scaled("هل تفرض عبئاً جديداً؟", CORAL, max_width=4.85, size=24, weight="NORMAL")
        text_col = rtl_stack(tax_row, b1, b2, buff=0.28, aligned_edge=RIGHT)

        lower_split = rtl_row(phone, text_col, buff=0.44)
        hl_s53b = divider(color=GOLD, width=6.8, opacity=0.45, stroke_width=1.6)
        col = rtl_stack(
            speaker_name,
            hl_s53b,
            lower_split,
            buff=0.22,
            aligned_edge=RIGHT,
        )
        hdr, col = _ch07_layout_portrait_shot(grid, portrait, title_mob, col, accent=GOLD, title_gap=0.52)

        def go(scene):
            scene.play(
                Indicate(tax_row, color=CORAL, scale_factor=1.07, run_time=0.85),
                Wiggle(phone, scale_value=1.04, rotation_angle=0.03, n_wiggles=2, run_time=0.85),
            )

        s53b_fg = [
            ("float", phone, {"amp": 0.038, "freq": 1.6}),
            ("pulse", tax_row[0], {"base_op": 0.84, "amp": 0.14, "freq": 2.2}),
        ]
        if getattr(phone, "bio_ring", None) is not None:
            s53b_fg.append(("pulse", phone.bio_ring, {"base_op": 0.82, "amp": 0.16, "freq": 2.0, "phase": 1.0}))

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s53b.draft"),
                (portrait, "right", "s53b.draft"),
                (VGroup(speaker_name, hl_s53b), "right", "s53b.draft"),
                (phone, "grow", "s53b.ten"),
                (tax_row, "zoom", "s53b.ten"),
                (VGroup(b1, b2), "up", "s53b.description"),
            ],
            motion=go,
            fg_motion=s53b_fg,
        )


# ------------------------------------------------------------------ S53E


class S53EBudgetSessionDates(ShotScene):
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
            title_size=SIZE.main_title,
        )

        # Primary RIGHT: 3-station vertical RTL timeline spanning full 80% safe width
        tl = timeline_nodes_rtl(
            [
                ("15/12", "مناقشة المسودة", C.GOLD_LIGHT),
                ("19/12", "جلسة إضافية", CREAM),
                (ar_date_range("26/12", "29/12"), "تأجيل بلا تصويت", C.GOLD_LIGHT),
            ],
            orientation="vertical",
            accent=GOLD,
            max_item_width=6.0,
            label_size=SIZE.body,
            tag_size=34,
            buff=0.28,
        )

        # Secondary LEFT: Boxless Draft Budget Status Column with Date-Qualified Dec 29, 2026 Cutoff
        s_head = ar_title("حالة موازنة 2027", size=40, color=CREAM, max_width=4.8, alignment="RIGHT", max_lines=1, strict_single_line=True)
        s_b1 = _ch07_bullet_line("مسودة غير مصوتة", CORAL, max_width=4.8, size=26)
        s_b2 = _ch07_bullet_line(f"حتى {BUDGET_2027_CABINET_SESSION_DATE_AR}", GOLD, max_width=4.8, size=26)
        stamp_t = ar_title("بلا تصويت — 29/12", size=34, color=C.CORAL_TINT, max_width=4.20, alignment="RIGHT", max_lines=1, strict_single_line=True)
        stamp_bg = divider(color=CORAL, width=3.80, opacity=0.85, stroke_width=1.6)
        stamp = rtl_stack(stamp_t, stamp_bg, buff=0.10, aligned_edge=RIGHT)
        doc_content = rtl_stack(s_head, divider(color=CORAL, width=4.4, opacity=0.55, stroke_width=1.6), s_b1, s_b2, stamp, buff=0.26, aligned_edge=RIGHT)
        summary = rtl_rail_column(doc_content, CORAL, rail_width=0.09, buff=0.24, aligned_edge=UP, height=float(doc_content.height) + 0.14)

        split = rtl_row(tl, summary, buff=0.68)
        grid.place_in_body(split, header_mob=hdr, gap=0.20)

        tl_line = flow_conduit(tl.rail.get_top(), tl.rail.get_bottom(), lint_ignore=False)
        tl_pkts = attach_fg_flow_packets(self, tl_line, color=GOLD, count=2, radius=0.06, speed=0.48)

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
            fg_motion=[
                ("float", summary, {"amp": 0.025, "freq": 1.4}),
                ("pulse", stamp_bg, {"base_op": 0.78, "amp": 0.20, "freq": 2.6}),
            ],
        )


# ------------------------------------------------------------------ S53F


class S53FCelebrityAdFees(ShotScene):
    """Commanding 2:3 Marsoumi portrait on RIGHT + Crisp Native Manim Smartphone Screen showing
    sponsored ad fee audit ('بلا نسبة')."""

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

        full_hdr_w = grid.safe_x - grid.LOGO_CLEAR_LEFT_X
        title_mob = ar_title("رسوم إعلانات المشاهير", size=SIZE.main_title, color=CREAM, max_width=full_hdr_w, alignment="RIGHT", max_lines=1, strict_single_line=True, weight="BOLD")
        speaker_name = _ch07_ar_scaled("نبيل المرسومي — خبير اقتصادي", size=SIZE.body, color=C.GOLD_LIGHT, max_width=7.1, alignment="RIGHT", weight="SEMIBOLD")

        # Natural ~9:19.5 smartphone proportions (1.88 / 4.08 = 0.4608) with crisp, non-cramped text
        phone = smartphone_mockup(
            accent=CORAL,
            badge_text="غير معلنة",
            title_text="إعلان ممول",
            sub_text="بلا نسبة",
            icon_name="megaphone-fill",
            width=1.88,
            height=4.08,
            show_qr=False,
            show_chip=False,
            show_bars=False,
            title_size=30,
            sub_size=24,
            badge_size=32,
        )

        hero_row = rtl_row(
            divider(color=CORAL, width=0.045, height=0.48, orientation="v", style="bar", opacity=0.95),
            _ch07_ar_scaled("بلا نسبة منشورة", size=30, color=C.CORAL_TINT, max_width=4.55, alignment="RIGHT", weight="BOLD"),
            buff=0.14,
        )
        l_b1 = _ch07_bullet_scaled("رسوم مقترحة على الإعلانات", GOLD, max_width=4.85, size=24, weight="NORMAL")
        l_b2 = _ch07_bullet_scaled("مسودة بلا رقم منشور", CREAM, max_width=4.85, size=24, weight="NORMAL")
        text_col = rtl_stack(hero_row, l_b1, l_b2, buff=0.28, aligned_edge=RIGHT)

        lower_split = rtl_row(phone, text_col, buff=0.44)
        hl_s53f = divider(color=CORAL, width=6.8, opacity=0.48, stroke_width=1.6)
        col = rtl_stack(
            speaker_name,
            hl_s53f,
            lower_split,
            buff=0.24,
            aligned_edge=RIGHT,
        )
        hdr, col = _ch07_layout_portrait_shot(grid, portrait, title_mob, col, accent=CORAL, header_gap=0.22, full_width_header=True)
        col.align_to(portrait, UP)

        def go(scene):
            scene.play(
                Indicate(hero_row, color=GOLD, scale_factor=1.06, run_time=0.85),
                Wiggle(phone, scale_value=1.04, rotation_angle=0.03, n_wiggles=2, run_time=0.85),
            )

        s53f_fg = [
            ("float", phone, {"amp": 0.038, "freq": 1.6}),
            ("pulse", hero_row[0], {"base_op": 0.84, "amp": 0.14, "freq": 2.2}),
        ]
        if getattr(phone, "bio_ring", None) is not None:
            s53f_fg.append(("pulse", phone.bio_ring, {"base_op": 0.82, "amp": 0.16, "freq": 2.0, "phase": 1.0}))

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s53f.fees"),
                (portrait, "right", "s53f.fees"),
                (VGroup(speaker_name, hl_s53f), "right", "s53f.fees"),
                (hero_row, "zoom", "s53f.norate"),
                (VGroup(l_b1, l_b2), "up", "s53f.norate"),
                (phone, "grow", "s53f.creators"),
            ],
            motion=go,
            fg_motion=s53f_fg,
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
            title_size=SIZE.main_title,
        )

        # Primary RIGHT: commanding 3D radial gauge (80%) + rotating orbital telemetry ring
        gauge = radial_gauge_3d(
            0.80,
            outer_radius=1.78,
            inner_radius=1.62,
            depth=0.14,
            color=GOLD,
            center_label="80%",
            subtitle="يحتفظون بها",
            label_size=62,
            subtitle_size=28,
            tilt_deg=(18.0, 0.0),
        )
        orbit_ring = _mark_lint_ignore(_ch07_orbital_telemetry_ring(radius=1.84, color=GOLD, accent=TEAL).next_to(gauge.get_center() + UP * 0.44, ORIGIN, buff=0))
        for _gm in gauge.get_family():
            if type(_gm).__name__ == "ThreeDVMobject":
                _gm.lint_ignore = True
        gauge_unit = VGroup(orbit_ring, gauge)

        # Secondary LEFT: Article 19 draft budget breakdown + live 80%/20% retention split bar
        art_title = ar_title(BUDGET_2027_ARTICLE19_TITLE_AR, size=34, color=C.GOLD_LIGHT, max_width=6.0, alignment="RIGHT", max_lines=1, strict_single_line=True)
        detail_hl = divider(color=GOLD, width=5.8, opacity=0.48, stroke_width=1.6)
        p1 = _ch07_bullet_line("فرض وتعديل الرسوم", GOLD, max_width=6.0, size=26)
        p2 = _ch07_bullet_line("للمحافظين والوزراء", TEAL, max_width=6.0, size=26)

        # Animated 80% retain vs 20% treasury flow bar
        bar_bg = rtl_bar_track(5.8, 0.10, corner_radius=0.04)
        bar_80 = RoundedRectangle(corner_radius=0.04, width=5.8 * 0.80, height=0.10, fill_color=GOLD, fill_opacity=0.95, stroke_width=0).align_to(bar_bg, RIGHT)
        bar_20 = RoundedRectangle(corner_radius=0.04, width=5.8 * 0.18, height=0.10, fill_color=TEAL, fill_opacity=0.88, stroke_width=0).align_to(bar_bg, LEFT)
        flow_ln = flow_conduit(bar_80.get_right() + LEFT * 0.08, bar_80.get_left() + RIGHT * 0.08, lint_ignore=False)
        flow_pkts = _mark_lint_ignore(attach_fg_flow_packets(self, flow_ln, color=CREAM, count=3, radius=0.05, speed=0.58))
        split_bar = VGroup(bar_bg, bar_80, bar_20, flow_ln, flow_pkts)

        detail_stack = rtl_stack(art_title, detail_hl, p1, p2, split_bar, buff=0.28, aligned_edge=RIGHT)
        detail_rail = divider(color=GOLD, width=0.09, height=float(detail_stack.height) + 0.18, orientation="v", style="bar", opacity=0.95)
        detail = rtl_row(detail_rail, detail_stack, buff=0.26)

        split = split_columns(gauge_unit, detail, buff=0.52, align_y_target=gauge.ring)
        grid.place_in_body(split, header_mob=hdr, gap=0.16)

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
                (VGroup(detail_rail, art_title, detail_hl), "right", "s53c.who"),
                (VGroup(p1, p2, split_bar), "up", "s53c.who"),
            ],
            motion=go,
            fg_motion=[
                ("spin", orbit_ring, {"rate": 0.36}),
                ("float", gauge, {"amp": 0.03, "freq": 1.4}),
            ],
        )


# ------------------------------------------------------------------ S53D


class S53DTax20CancelledVs10(ShotScene):
    """Boxless 20% Judicial-Cancel vs 10% Draft Comparison with Animated Ratio Caliper & Clean Plate."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "documents.jpg",
            focus=(0.50, 0.48),
            darken=0.46,
            tint=0.40,
            sat=0.68,
            blur=3.2,
            scrims=(("top", 0.88, 0.48), ("bottom", 0.90, 0.52)),
            glow=(0.50, 0.42, (251, 113, 133), 16),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "فرق النسبتين وأساس الحساب",
            accent=GOLD,
            title_size=SIZE.main_title,
        )

        # Boxless status columns (pct_value for BiDi-safe %, <= 2/3 lighter secondary copy)
        def _status_col(code: str, lbl: str, col: str) -> VGroup:
            rail = divider(color=col, width=0.045, height=0.68, orientation="v", style="bar", opacity=0.95)
            num = pct_num(code, size=50, color=col)
            txt = ar_body_line(lbl, size=28, color=C.TEXT_SOFT, max_width=3.2, alignment="RIGHT", max_lines=1, strict_single_line=True, weight="NORMAL")
            return rtl_row(rail, num, txt, buff=0.18)

        st_cancel = _status_col("20%", "أُلغيت قضائياً", CORAL)
        st_draft = _status_col("10%", "مسودة 2027", TEAL)
        stamps_row = rtl_row(st_cancel, st_draft, buff=0.90)

        bars = bar_chart_rtl(
            [
                ("أُلغيت قضائياً (أيار 2026)", 20, "20%", CORAL),
                ("المقترحة بمسودة 2027", 10, "10%", TEAL),
            ],
            max_value=100.0,
            width=11.10,
            bar_height=0.10,
            depth=0.08,
            row_buff=0.22,
            label_size=28,
            is_percent=True,
        )

        # Concrete Visual Object: Animated Comparison Caliper highlighting the 2:1 rate spread
        cal_l = divider(color=CORAL, width=3.20, stroke_width=2.6, opacity=0.80)
        cal_r = divider(color=TEAL, width=3.20, stroke_width=2.6, opacity=0.80)
        cal_lbl = ar_body_line("الفرق ليس بالنسبة فقط", size=26, color=C.GOLD_LIGHT, max_width=4.00, alignment="CENTER", max_lines=1, strict_single_line=True, weight="NORMAL")
        caliper = rtl_row(cal_l, cal_lbl, cal_r, buff=0.22)
        cap_l = Dot(cal_l.get_right(), radius=0.085, color=CORAL)
        cap_r = Dot(cal_r.get_left(), radius=0.085, color=TEAL)
        pkts_l = attach_fg_flow_packets(self, cal_l, color=GOLD, count=2, radius=0.045, speed=0.55)
        pkts_r = attach_fg_flow_packets(self, cal_r, color=TEAL, count=2, radius=0.045, speed=0.55)
        caliper_grp = VGroup(caliper, cap_l, cap_r, pkts_l, pkts_r)

        basis = _ch07_body_takeaway(TAX_BASIS_HEDGED_STRIP_AR, GOLD, width=11.10)
        body = rtl_stack(stamps_row, bars, caliper_grp, basis, buff=0.26, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.18)

        attach_fg_pulse(self, cal_lbl, base_opacity=0.82, amp=0.16, freq=2.4)

        def go(scene):
            scene.play(
                LaggedStart(
                    Indicate(st_cancel, color=CORAL, scale_factor=1.06),
                    Indicate(st_draft, color=TEAL, scale_factor=1.06),
                    lag_ratio=0.22,
                    run_time=0.90,
                ),
                ShowPassingFlash(cal_l.copy().set_stroke(GOLD, width=4.5), time_width=0.5, run_time=0.85),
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
                (VGroup(caliper_grp, basis), "up", "s53d.basis"),
            ],
            motion=go,
            fg_motion=[
                ("pulse", cap_l, {"base_op": 0.85, "amp": 0.15, "freq": 2.4}),
                ("pulse", cap_r, {"base_op": 0.85, "amp": 0.15, "freq": 2.4, "phase": 1.2}),
            ],
        )
