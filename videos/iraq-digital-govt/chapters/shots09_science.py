"""Chapter 9 (S66-S76) — Ministry of Science & Technology history and legal gap.

Rich documentary motion-graphics build: concrete Manim visual objects in every shot
(official gazette with laser scanline & magnifying lens, 3D-tracked timeline with
progress beam & milestone ripples, large 2:3 portraits paired with animated transfer
bars & seals, 9-year gap bridge with ticking markers, legislative law book & rising
3D pillars, comparative 3D dual-column bar chart, petition scroll & dipping rights
meter, directive card & binding gauge, courtroom justice balance scale, revenue bar
gears vs research atom orbital network) with continuous multi-layered animations.
"""
from __future__ import annotations

from functools import partial
import math

import numpy as np
from episode_facts import (
    RESEARCH_AUTHORITY_STAFF_2015_APPROX,
    RESEARCH_AUTHORITY_STAFF_2015_AR,
    RESEARCH_AUTHORITY_STAFF_AR,
    RESEARCH_AUTHORITY_STAFF_CAVEAT_AR,
    SCIENCE_MERGER_YEAR_AR,
)
from manim import (
    DOWN,
    LEFT,
    ORIGIN,
    RIGHT,
    UP,
    Arrow,
    Circle,
    Dot,
    Ellipse,
    Flash,
    Group,
    Indicate,
    LaggedStart,
    Line,
    MoveAlongPath,
    Prism,
    Rotate,
    ShowPassingFlash,
    UpdateFromAlphaFunc,
    VGroup,
)

from chapters._helpers import (
    ar_paragraph,
    ar_title,
    centered_stack,
    ch08_plate as plate,
    cine_graph_hud as cine,
    framed_portrait_clean,
    progress_bar_rtl,
    rtl_grid,
    rtl_row,
    rtl_stack,
)
from components import ShotScene
from components.arabic import ar
from components.charts import animate_speedometer_gauge, speedometer_gauge
from components.cards import layout_portrait_shot
from components.layout import (
    counter_num as _counter_num,
    divider,
    split_columns,
)
from components.realmedia import bg
from components.shot_helpers import (
    _pulse_seq,
    attach_fg_float,
    attach_fg_flow_packets,
    attach_fg_pulse,
    attach_fg_scan_line,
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
    cue_key="rehook.ch09_practical_wall",
    text="المفاجأة بالتطبيق العملي",
    accent=CORAL,
    icon_name="exclamation-circle-fill",
    bottom_buff=1.55,
)


def _official_seal(radius: float = 0.42, color: str = GOLD) -> VGroup:
    outer = Circle(radius=radius, color=color, fill_color=color, fill_opacity=0.14, stroke_width=3.0)
    inner = Circle(radius=radius * 0.72, color=color, fill_opacity=0.0, stroke_width=1.8, stroke_opacity=0.80)
    core = Circle(radius=radius * 0.24, color=color, fill_color=color, fill_opacity=0.90, stroke_width=0)
    star_dots = VGroup(*[
        Dot(
            point=np.array([radius * 0.88 * math.cos(k * math.pi / 4.0), radius * 0.88 * math.sin(k * math.pi / 4.0), 0.0]),
            radius=0.028,
            color=color,
        )
        for k in range(8)
    ])
    return VGroup(outer, inner, star_dots, core)


class S66NoExplanation(ShotScene):
    """Natural 1:1.414 Portrait 3D Gazette Dossier with Magnifying '?' Lens + Boxless Silence Flatline."""

    def construct(self):
        p = plate("ch11_14/s112_draft_law_signing.jpg", darken=0.40, tint=0.50)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "ليش اختفى اسم العلوم؟",
            accent=CORAL,
            title_size=SIZE.headline,
        )

        # RIGHT (Primary): Natural 1:1.414 portrait 3D Official Gazette dossier + magnifying '?' lens
        gazette_3d = dossier_3d(
            width=2.15,
            cover_color=PANEL_BG,
            accent=GOLD,
            clause_lines=5,
            tilt_deg=(14, -20),
        )
        lens_ring = Circle(radius=0.54, color=CORAL, fill_color=PANEL_ALT, fill_opacity=0.96, stroke_width=2.6)
        lens_q = ar("؟", size=54, color=CREAM).match_x(lens_ring).match_y(lens_ring)
        handle = Line(
            lens_ring.get_center() + np.array([-0.38, -0.38, 0.0]),
            lens_ring.get_center() + np.array([-0.82, -0.82, 0.0]),
            color=CORAL,
            stroke_width=4.0,
        )
        magnifier = VGroup(handle, lens_ring, lens_q)
        magnifier.next_to(gazette_3d, LEFT, buff=-0.35).align_to(gazette_3d, DOWN)
        doc_cap = ar_title(
            "الوقائع الرسمية",
            size=SIZE.body,
            color=C.GOLD_LIGHT,
            max_width=3.8,
            alignment="CENTER",
            strict_single_line=True,
            weight="NORMAL",
        )
        doc_visual = Group(gazette_3d, magnifier)
        doc_assembly = Group(doc_visual, doc_cap).arrange(DOWN, buff=0.20)

        # LEFT (Secondary): Boxless Silence Flatline Waveform + Clear Hierarchy
        l_head = ar_title(
            "بلا تفسير رسمي",
            size=SIZE.card_title,
            color="#FFD6DE",
            max_width=5.6,
            alignment="RIGHT",
            strict_single_line=True,
        )
        wave_pts = [
            np.array([2.5, 0.0, 0.0]),
            np.array([1.2, 0.0, 0.0]),
            np.array([0.9, 0.36, 0.0]),
            np.array([0.65, -0.28, 0.0]),
            np.array([0.45, 0.0, 0.0]),
            np.array([-2.5, 0.0, 0.0]),
        ]
        flatline = VGroup(*[
            Line(wave_pts[i], wave_pts[i + 1], color=CORAL, stroke_width=3.4)
            for i in range(len(wave_pts) - 1)
        ])
        l_rule = divider(color=CORAL, width=5.2, stroke_width=2.0, opacity=0.55)
        l_body = ar_title(
            "اختفى الاسم بلا بيان يوضّح السبب",
            max_width=6.0,
            size=SIZE.body,
            color=CREAM,
            alignment="RIGHT",
            strict_single_line=True,
            weight="NORMAL",
        )
        left_unit = rtl_stack(l_head, l_rule, flatline, l_body, buff=0.28, aligned_edge=RIGHT)

        vdiv = divider(color=HAIRLINE, height=max(doc_assembly.height, left_unit.height), orientation="v", stroke_width=1.4, opacity=0.38)
        comp = split_columns(
            doc_assembly,
            left_unit,
            buff=0.44,
            aligned_edge=ORIGIN,
            divider=vdiv,
            align_y_target=doc_visual,
        )
        grid.place_in_body(comp, header_mob=hdr, gap=0.48)

        attach_fg_pulse(self, lens_ring, base_opacity=0.80, amp=0.18, freq=2.2)

        def go(scene):
            scene.play(
                Indicate(lens_q, color=GOLD, scale_factor=1.20, run_time=1.0),
                *[ShowPassingFlash(seg.copy().set_stroke(GOLD, width=5.5), time_width=0.55, run_time=1.2) for seg in flatline],
            )

        cine(
            self,
            p,
            hdr,
            [doc_assembly, vdiv, left_unit],
            motion=go,
            place_head=False,
            fg_motion=[("float", doc_assembly, {"amp": 0.03, "freq": 1.4})],
        )


class S67Founded2003(ShotScene):
    """Concrete 3D Institutional Milestone Monoliths (2003 -> 2015 -> 2026) over Subject-Matched Baghdad Plate."""

    def construct(self):
        p = plate("datacenter2.jpg", darken=0.42, tint=0.52)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "قصة أقدم بهواي من 2026",
            accent=GOLD,
            title_size=SIZE.headline,
        )

        milestones = [
            ("2003", "تأسيس الوزارة", GOLD, C.GOLD_LIGHT, 0.85),
            (SCIENCE_MERGER_YEAR_AR, "دمج بالتعليم العالي", SKY, "#B8E6FF", 1.25),
            ("2026", "نقل واختفاء الاسم", CORAL, "#FFD6DE", 1.65),
        ]

        cols = []
        beacons = []
        for yr, desc, col, txt_col, h_val in milestones:
            pedestal = Prism(dimensions=[1.55, 0.16, 0.56], fill_color=PANEL_ALT, fill_opacity=0.96, stroke_width=0)
            pillar = Prism(dimensions=[1.12, h_val, 0.42], fill_color=col, fill_opacity=0.92, stroke_width=0)
            cap = Prism(dimensions=[1.22, 0.10, 0.48], fill_color=GOLD, fill_opacity=0.95, stroke_width=0)
            for m in (pedestal, pillar, cap):
                m.set_shade_in_3d(False)
            pillar.next_to(pedestal, UP, buff=0.0)
            cap.next_to(pillar, UP, buff=0.0)
            monolith = VGroup(pedestal, pillar, cap)
            _apply_level_tilt(monolith, 14)
            frame_3d_safe(monolith)

            yr_mob = ar(yr, size=SIZE.h1, color=txt_col)
            desc_mob = ar_title(
                desc,
                size=SIZE.body,
                color=CREAM,
                max_width=3.35,
                alignment="CENTER",
                strict_single_line=True,
                weight="NORMAL",
            )
            col_grp = VGroup(yr_mob, monolith, desc_mob).arrange(DOWN, buff=0.20)
            cols.append(col_grp)
            beacons.append(cap)

        # RTL chronological order: 2003 rightmost -> 2015 center -> 2026 leftmost
        pillars_row = rtl_row(*cols, buff=0.58, aligned_edge=DOWN)

        rail_3d = Prism(dimensions=[10.4, 0.14, 0.36], fill_color=GOLD, fill_opacity=0.84, stroke_width=0)
        rail_3d.set_shade_in_3d(False)
        _apply_level_tilt(rail_3d, 14)
        flow_track = Line(RIGHT * 4.9, LEFT * 4.9, stroke_opacity=0.0)
        flow_track.match_x(rail_3d).match_y(rail_3d)
        rail_grp = VGroup(rail_3d, flow_track)

        tl = VGroup(pillars_row, rail_grp).arrange(DOWN, buff=0.28)
        grid.place_in_body(tl, header_mob=hdr, gap=0.44)

        flow_pkts = attach_fg_flow_packets(self, flow_track, color=GOLD, count=4, radius=0.07, speed=0.46)
        for idx, b in enumerate(beacons):
            attach_fg_pulse(self, b, base_opacity=0.72, amp=0.24, freq=2.0, phase=idx * 0.9)

        def go(scene):
            scene.play(
                LaggedStart(
                    *[Indicate(c, color=GOLD, scale_factor=1.06) for c in cols],
                    lag_ratio=0.25,
                    run_time=1.35,
                ),
            )

        cine(
            self,
            p,
            hdr,
            [pillars_row, rail_grp, flow_pkts],
            motion=go,
            place_head=False,
            fg_motion=[("pulse", rail_grp, {"base_opacity": 0.86, "amp": 0.12, "freq": 2.0})],
        )


class S68Merged2015(ShotScene):
    """Commanding 2:3 Haider al-Abadi portrait (>= 4.80) on RIGHT + Animated 2015 Workforce Transfer Bar on LEFT."""

    def construct(self):
        p = plate("s68_merged2015_science_lab.jpg", darken=0.34, tint=0.52)
        grid = rtl_grid()

        portrait = framed_portrait_clean(
            "حيدر العبادي.png",
            width=3.36,
            height=5.04,
            border=SKY,
            border_width=10,
            focus=(0.5, 0.22),
        )

        title_mob = ar_title(
            f"دمج {SCIENCE_MERGER_YEAR_AR} بالتعليم العالي",
            size=SIZE.headline,
            color=CREAM,
            max_width=6.6,
            alignment="RIGHT",
            strict_single_line=True,
        )

        # LEFT: Live Transfer Counter + RTL Workforce Transfer Bar + Consistent 2015 Subtitle
        hero_num = _counter_num(RESEARCH_AUTHORITY_STAFF_2015_APPROX, num_decimal_places=0, group_with_commas=True, size=62, color=GOLD)
        hero_lbl = ar_title(
            "موظف للتعليم العالي",
            size=SIZE.body,
            color=CREAM,
            max_width=6.4,
            alignment="RIGHT",
            strict_single_line=True,
            weight="NORMAL",
        )
        top_stat = rtl_stack(hero_num, hero_lbl, buff=0.14, aligned_edge=RIGHT)

        transfer_bar = progress_bar_rtl(
            "نقل الملاكات",
            0.92,
            value_text=SCIENCE_MERGER_YEAR_AR,
            is_percent=False,
            color=C.TEAL_LIGHT,
            width=6.40,
            height=0.10,
            depth=0.08,
            label_size=SIZE.body,
            label_weight="Regular",
        )

        name_line = ar_title(
            "حيدر العبادي",
            size=SIZE.card_title,
            color=C.TEAL_LIGHT,
            max_width=6.2,
            alignment="RIGHT",
            strict_single_line=True,
        )
        sub_line = ar_title(
            f"ترشيق حكومة العبادي {SCIENCE_MERGER_YEAR_AR}",
            size=SIZE.body,
            color=CREAM,
            max_width=6.4,
            alignment="RIGHT",
            strict_single_line=True,
            weight="NORMAL",
        )
        speaker_info = rtl_stack(name_line, sub_line, buff=0.14, aligned_edge=RIGHT)

        left_col = Group(top_stat, transfer_bar, speaker_info).arrange(DOWN, buff=0.34, aligned_edge=RIGHT)
        hdr, left_col = layout_portrait_shot(grid, portrait, title_mob, left_col, accent=SKY, portrait_gap=0.52, title_gap=0.54)

        attach_fg_pulse(self, transfer_bar.fill, base_opacity=0.80, amp=0.18, freq=2.0)

        def go(scene):
            scene.play(
                Indicate(transfer_bar.fill, color=GOLD, scale_factor=1.04, run_time=0.95),
                Indicate(name_line, color=GOLD, scale_factor=1.06, run_time=0.95),
            )
            scene.play(_pulse_seq((top_stat, speaker_info), scale=1.05, run_time=0.80))

        cine(
            self,
            p,
            hdr,
            [portrait, left_col],
            motion=go,
            place_head=False,
            fg_motion=[("float", portrait, {"amp": 0.025, "freq": 1.35})],
        )


class S69NineYears(ShotScene):
    """Concrete 3D 9-Year Legal Gap Bridge with 9 Stepped Year-Marker Pillars, 3D Piers & Continuous Hold Motion."""

    def construct(self):
        p = plate("s69_nine_years_limbo.jpg", darken=0.66, tint=0.52)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "نحو تسع سنين بلا قانون",
            accent=CORAL,
            title_size=SIZE.headline,
        )

        # Right Anchor: 2015 الدمج
        r_yr = ar(SCIENCE_MERGER_YEAR_AR, size=SIZE.h1, color="#FFD6DE")
        r_lbl = ar_title("الدمج", size=SIZE.body, color=CREAM, max_width=2.4, alignment="CENTER", strict_single_line=True, weight="NORMAL")
        right_anchor = centered_stack(r_yr, r_lbl, buff=0.12)

        # Center Monumental Live Counter: 9 سنين بلا قانون
        c_num = _counter_num(9, num_decimal_places=0, size=92, color=C.GOLD_LIGHT)
        c_unit = ar_title("سنين بلا قانون", size=SIZE.body, color=CREAM, max_width=4.4, alignment="CENTER", strict_single_line=True, weight="NORMAL")
        center_gap = centered_stack(c_num, c_unit, buff=0.10)

        # Left Anchor: 2024 القانون
        l_yr = ar("2024", size=SIZE.h1, color=C.TEAL_LIGHT)
        l_lbl = ar_title("القانون", size=SIZE.body, color=CREAM, max_width=2.4, alignment="CENTER", strict_single_line=True, weight="NORMAL")
        left_anchor = centered_stack(l_yr, l_lbl, buff=0.12)

        top_row = rtl_row(right_anchor, center_gap, left_anchor, buff=1.10, aligned_edge=DOWN)

        # Concrete 3D 9-Year Architectural Bridge Span + End Piers + 9 Stepped Year-Marker Prisms
        span_w = min(10.2, max(8.2, float(top_row.width) + 0.40))
        deck_3d = plinth_3d(span_w, PANEL_ALT, height=0.09, depth=0.24, fill_opacity=0.96, tilt_deg=(14, 0))
        r_pier = Prism(dimensions=[0.44, 0.54, 0.40], fill_color=CORAL, fill_opacity=0.94, stroke_width=0)
        r_pier.set_shade_in_3d(False)
        _apply_level_tilt(r_pier, 14)
        r_pier.next_to(deck_3d, DOWN, buff=0.0).align_to(deck_3d, RIGHT)
        l_pier = Prism(dimensions=[0.44, 0.54, 0.40], fill_color=TEAL, fill_opacity=0.94, stroke_width=0)
        l_pier.set_shade_in_3d(False)
        _apply_level_tilt(l_pier, 14)
        l_pier.next_to(deck_3d, DOWN, buff=0.0).align_to(deck_3d, LEFT)

        year_ticks = VGroup()
        for idx in range(9):
            h_tick = 0.36 + 0.055 * idx
            tick = Prism(dimensions=[0.22, h_tick, 0.24], fill_color=GOLD if idx < 8 else TEAL, fill_opacity=0.92, stroke_width=0)
            tick.set_shade_in_3d(False)
            _apply_level_tilt(tick, 14)
            year_ticks.add(tick)
        year_ticks.arrange(LEFT, buff=max(0.36, (span_w - 9 * 0.22 - 1.10) / 8.0), aligned_edge=DOWN)
        year_ticks.next_to(deck_3d, UP, buff=0.04).match_x(deck_3d)

        bridge_path = Line([deck_3d.get_right()[0], deck_3d.get_center()[1], 0.0], [deck_3d.get_left()[0], deck_3d.get_center()[1], 0.0], stroke_opacity=0.0)
        r_dot = Circle(arc_center=bridge_path.get_start(), radius=0.14, color=CORAL, fill_color=CORAL, fill_opacity=1.0, stroke_width=0)
        l_dot = Circle(arc_center=bridge_path.get_end(), radius=0.14, color=TEAL, fill_color=TEAL, fill_opacity=1.0, stroke_width=0)
        bridge_grp = VGroup(r_pier, l_pier, deck_3d, year_ticks, bridge_path, r_dot, l_dot)
        frame_3d_safe(bridge_grp)

        timeline = centered_stack(top_row, bridge_grp, buff=0.40)
        grid.place_in_body(timeline, header_mob=hdr, gap=0.42)

        flow_pkts = attach_fg_flow_packets(self, bridge_path, color=GOLD, count=4, radius=0.075, speed=0.48)
        attach_fg_pulse(self, l_dot, base_opacity=0.75, amp=0.22, freq=2.2)

        def go(scene):
            scene.play(
                LaggedStart(
                    *[Indicate(t, color=CREAM, scale_factor=1.30) for t in year_ticks],
                    lag_ratio=0.10,
                    run_time=1.35,
                ),
            )
            scene.play(Flash(l_dot.get_center(), color=TEAL, line_length=0.22, flash_radius=0.36, run_time=0.55))

        cine(
            self,
            p,
            hdr,
            [top_row, bridge_grp, flow_pkts],
            motion=go,
            place_head=False,
            fg_motion=[("pulse", bridge_grp, {"base_opacity": 0.86, "amp": 0.12, "freq": 2.0})],
        )


class S70Law17(ShotScene):
    """Natural 1:1.414 Portrait 3D Legislative Dossier + Official Seal & 2 Rising 3D Pillars with Generous Spacing."""

    def construct(self):
        p = plate("signing_directive_fix.jpg", darken=0.40, tint=0.50)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "قانون 17… نتيجتان",
            accent=GOLD,
            title_size=SIZE.headline,
        )

        # RIGHT (Primary): Portrait 1:1.414 3D Legislative Statute Dossier + Official Seal + Caption
        statute_doc = dossier_3d(
            width=2.05,
            cover_color=PANEL_BG,
            accent=GOLD,
            clause_lines=5,
            tilt_deg=(14, -18),
        )
        seal = _official_seal(radius=0.36, color=TEAL)
        seal.next_to(statute_doc, LEFT, buff=-0.28).align_to(statute_doc, DOWN)
        doc_cap = ar_title(
            "قانون 17 · 2024",
            size=SIZE.body,
            color=C.GOLD_LIGHT,
            max_width=3.60,
            alignment="CENTER",
            strict_single_line=True,
            weight="NORMAL",
        )
        doc_visual = Group(statute_doc, seal)
        law_unit = Group(doc_visual, doc_cap).arrange(DOWN, buff=0.22)

        # LEFT (Secondary): Two Rising 3D Legislative Pillars with Generous Vertical Spacing & <= 2/3 Lighter Body
        def _pillar_item(num: str, title: str, desc: str, col: str, title_col: str) -> tuple[VGroup, Prism]:
            h_mob = ar_title(
                f"{num} · {title}",
                size=SIZE.card_title,
                color=title_col,
                max_width=5.6,
                alignment="RIGHT",
                strict_single_line=True,
            )
            d_mob = ar_title(
                desc,
                max_width=5.6,
                size=SIZE.body,
                color=CREAM,
                alignment="RIGHT",
                strict_single_line=True,
                weight="NORMAL",
            )
            txt = rtl_stack(h_mob, d_mob, buff=0.22, aligned_edge=RIGHT)
            prism = Prism(dimensions=[0.28, txt.height + 0.12, 0.24], fill_color=col, fill_opacity=0.95, stroke_width=0)
            prism.set_shade_in_3d(False)
            return rtl_row(prism, txt, buff=0.28, aligned_edge=UP), prism

        item1, p1 = _pillar_item("1", "تثبيت الدمج", "حسم الدمج بالتعليم العالي رسمياً", TEAL, C.TEAL_LIGHT)
        item2, p2 = _pillar_item("2", "هيئة البحث", "تأسيس هيئة البحث بالتعليم العالي", SKY, "#B8E6FF")
        pillars_col = rtl_stack(item1, item2, buff=0.48, aligned_edge=RIGHT)

        vdiv = divider(color=HAIRLINE, height=max(law_unit.height, pillars_col.height), orientation="v", stroke_width=1.4, opacity=0.38)
        comp = split_columns(
            law_unit,
            pillars_col,
            buff=0.44,
            aligned_edge=ORIGIN,
            divider=vdiv,
            align_y_target=doc_visual,
        )
        grid.place_in_body(comp, header_mob=hdr, gap=0.48)

        attach_fg_pulse(self, seal, base_opacity=0.80, amp=0.18, freq=2.0)

        def go(scene):
            scene.play(
                Rotate(seal, angle=-math.pi * 0.5, about_point=seal.get_center(), run_time=0.95, rate_func=EASE.expressive),
                Indicate(p1, color=GOLD, scale_factor=1.12, run_time=0.85),
                Indicate(p2, color=GOLD, scale_factor=1.12, run_time=0.85),
            )

        cine(
            self,
            p,
            hdr,
            [law_unit, vdiv, pillars_col],
            motion=go,
            place_head=False,
            fg_motion=[("float", law_unit, {"amp": 0.03, "freq": 1.4})],
        )


class S71FourThousand(ShotScene):
    """Animated Comparative Dual-Column 3D Bar Chart (11,000 vs ~4,000) with Live Gap Bracket."""

    def construct(self):
        p = plate("s71_four_thousand_researchers.jpg", darken=0.62, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "هيئة البحث لم تستقر بعد",
            accent=GOLD,
            title_size=60,
        )

        # RIGHT: Comparative 3D Dual-Column Bar Chart (2015: 11,000 vs 2026: حوالي 4,000)
        bar_2015 = Prism(dimensions=[1.15, 2.55, 0.34], fill_color=SKY, fill_opacity=0.92, stroke_width=0)
        bar_2015.set_shade_in_3d(False)
        val_2015 = ar(RESEARCH_AUTHORITY_STAFF_2015_AR, size=SIZE.subhead, color=CREAM)
        yr_2015 = ar(SCIENCE_MERGER_YEAR_AR, size=SIZE.card_title, color=CREAM)
        col_2015 = VGroup(val_2015, bar_2015, yr_2015).arrange(DOWN, buff=0.14)

        bar_2026 = Prism(dimensions=[1.10, 1.05, 0.34], fill_color=GOLD, fill_opacity=0.95, stroke_width=0)
        bar_2026.set_shade_in_3d(False)
        val_2026 = ar_title(RESEARCH_AUTHORITY_STAFF_AR, size=SIZE.subhead, color=C.GOLD_LIGHT, max_width=3.20, alignment="CENTER", strict_single_line=True)
        yr_2026 = ar("2026", size=SIZE.card_title, color=CREAM)
        col_2026 = VGroup(val_2026, bar_2026, yr_2026).arrange(DOWN, buff=0.14)

        chart_cols = rtl_row(col_2015, col_2026, buff=0.18, aligned_edge=DOWN)
        baseline = Line(chart_cols.get_left() + LEFT * 0.08, chart_cols.get_right() + RIGHT * 0.08, color=HAIRLINE, stroke_width=3.0)
        baseline.next_to(bar_2015, DOWN, buff=0.04).match_x(chart_cols)
        chart_unit = ar_title("موظف وباحث", size=SIZE.body, color=C.GOLD_LIGHT, max_width=4.4, alignment="CENTER", strict_single_line=True, weight="NORMAL")
        chart_unit.next_to(chart_cols, DOWN, buff=0.18).match_x(chart_cols)
        chart_grp = VGroup(chart_cols, baseline, chart_unit)

        # LEFT: Methodological Note (primary headline=58pt, secondary body=38pt -> 38/58=0.655 <= 2/3)
        l_head = ar_title("ملاحظة منهجية", size=SIZE.headline, color=CREAM, max_width=5.2, alignment="RIGHT", strict_single_line=True)
        caveat_words = RESEARCH_AUTHORITY_STAFF_CAVEAT_AR.split()
        caveat_l2 = " ".join(["مختلفتين", *caveat_words[:2]])
        caveat_l3 = " ".join(caveat_words[2:])
        l_body = ar_paragraph(
            f"إحصاءان لسنتين\n{caveat_l2}\n{caveat_l3}",
            max_width=5.2,
            size=SIZE.body,
            color=CREAM,
            alignment="RIGHT",
            line_buff=0.20,
        )
        left_unit = rtl_stack(l_head, divider(color=SKY, width=4.9, stroke_width=2.4, opacity=0.7), l_body, buff=0.24, aligned_edge=RIGHT)

        vdiv = divider(color=HAIRLINE, height=max(chart_grp.height, left_unit.height), orientation="v", stroke_width=1.4, opacity=0.38)
        comp = rtl_row(chart_grp, vdiv, left_unit, buff=0.24)
        grid.place_in_body(comp, header_mob=hdr, gap=0.52)

        def go(scene):
            bot_15 = bar_2015.get_bottom()[1]
            bot_26 = bar_2026.get_bottom()[1]
            h15 = bar_2015.height
            h26 = bar_2026.height
            scene.play(
                UpdateFromAlphaFunc(
                    bar_2015,
                    lambda m, a: m.stretch_to_fit_height(max(0.08, h15 * a)).align_to([0, bot_15, 0], DOWN),
                    run_time=1.05,
                    rate_func=EASE.enter,
                ),
                UpdateFromAlphaFunc(
                    bar_2026,
                    lambda m, a: m.stretch_to_fit_height(max(0.08, h26 * a)).align_to([0, bot_26, 0], DOWN),
                    run_time=1.05,
                    rate_func=EASE.enter,
                ),
            )
            scene.play(_pulse_seq((val_2015, val_2026), scale=1.10, run_time=0.80))

        cine(
            self,
            p,
            hdr,
            [chart_grp, vdiv, left_unit],
            motion=go,
            place_head=False,
            fg_motion=[("pulse", chart_grp, {"base_opacity": 0.88, "amp": 0.10, "freq": 1.9})],
        )


class S72Protests(ShotScene):
    """Concrete Interactive Institutional Dissent Meter + 3D Petition Document Stack (RIGHT) & Boxless Copy (LEFT)."""

    def construct(self):
        p = plate("univ_gate_baghdad.jpg", darken=0.28, tint=0.60)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "احتجاجات الكوادر بالجادرية",
            accent=CORAL,
            title_size=SIZE.headline,
        )

        # RIGHT (Primary): Interactive Institutional Dissent Meter + 3D Layered Petition Document Stack
        dissent_meter = speedometer_gauge(
            84,
            "تصاعد الاعتراض",
            value_text="مرتفع",
            is_percent=False,
            radius=1.18,
            size="compact",
            color=CORAL,
            value_size=56,
            label_size=SIZE.body,
        )
        dissent_meter.value_mob.set_color(CREAM)

        # 3D Layered Petition Document Stack (zero-stroke Prisms with level base tilt)
        slab_bot = Prism(dimensions=[3.10, 0.20, 0.48], fill_color=PANEL_ALT, fill_opacity=0.96, stroke_width=0)
        slab_mid = Prism(dimensions=[2.86, 0.20, 0.44], fill_color=GOLD, fill_opacity=0.88, stroke_width=0)
        slab_top = Prism(dimensions=[2.62, 0.22, 0.40], fill_color=CORAL, fill_opacity=0.92, stroke_width=0)
        for s in (slab_bot, slab_mid, slab_top):
            s.set_shade_in_3d(False)
            _apply_level_tilt(s, 14)
        doc_stack = VGroup(slab_top, slab_mid, slab_bot).arrange(DOWN, buff=0.08)
        scan_beam = Line(
            slab_bot.get_left() + LEFT * 0.15,
            slab_bot.get_right() + RIGHT * 0.15,
            color=GOLD,
            stroke_width=3.2,
            stroke_opacity=0.88,
        ).match_x(doc_stack).match_y(slab_mid)
        doc_unit = VGroup(doc_stack, scan_beam)
        frame_3d_safe(doc_unit)

        right_rig = Group(dissent_meter, doc_unit).arrange(DOWN, buff=0.28)

        # LEFT (Secondary): Clean boxless Arabic hierarchy + dipping rights progress bar
        r_head = ar_title("أسباب الرفض", size=SIZE.card_title, color="#FFD6DE", max_width=5.4, alignment="RIGHT", strict_single_line=True)
        r_body = ar_title("نقل بلا قانون برلماني", size=SIZE.body, color=CREAM, max_width=5.4, alignment="RIGHT", strict_single_line=True, weight="NORMAL")
        reason_blk = rtl_stack(r_head, r_body, buff=0.18, aligned_edge=RIGHT)

        l_head = ar_title("المخاوف", size=SIZE.card_title, color=C.GOLD_LIGHT, max_width=5.4, alignment="RIGHT", strict_single_line=True)
        rights_meter = progress_bar_rtl(
            "المخصصات",
            0.35,
            value_text="؟",
            is_percent=False,
            color=C.GOLD_LIGHT,
            width=5.20,
            height=0.10,
            depth=0.08,
            label_size=36,
        )
        l_body = ar_title("ضياع المخصصات", size=SIZE.body, color=SOFT, max_width=5.4, alignment="RIGHT", strict_single_line=True, weight="NORMAL")
        fear_blk = Group(l_head, rights_meter, l_body).arrange(DOWN, buff=0.18, aligned_edge=RIGHT)

        left_unit = Group(reason_blk, divider(color=CORAL, width=5.20, stroke_width=2.0, opacity=0.55), fear_blk).arrange(DOWN, buff=0.26, aligned_edge=RIGHT)

        vdiv = divider(color=HAIRLINE, height=max(right_rig.height, left_unit.height), orientation="v", stroke_width=1.4, opacity=0.38)
        comp = rtl_row(right_rig, vdiv, left_unit, buff=0.44, aligned_edge=ORIGIN)
        grid.place_in_body(comp, header_mob=hdr, gap=0.44)

        attach_fg_float(self, doc_stack, amp=0.04, freq=1.6)
        attach_fg_scan_line(self, scan_beam, axis="y", span=0.65, speed=1.8)
        attach_fg_pulse(self, dissent_meter.hub_outer, base_opacity=0.80, amp=0.18, freq=2.2)

        def go(scene):
            scene.play(
                animate_speedometer_gauge(dissent_meter, 84, start_value=32, run_time=1.05),
                Indicate(rights_meter.fill, color=CORAL, scale_factor=1.08, run_time=0.95),
            )
            scene.play(Indicate(slab_top, color=GOLD, scale_factor=1.06, run_time=0.65))

        cine(
            self,
            p,
            hdr,
            [right_rig, vdiv, left_unit],
            motion=go,
            place_head=False,
            fg_motion=[("float", right_rig, {"amp": 0.03, "freq": 1.4})],
        )


class S73PmGuarantee(ShotScene):
    """Commanding 2:3 Ali al-Zaidi portrait (>= 4.80) on RIGHT + Official Administrative Directive & Binding Bar on LEFT."""

    def construct(self):
        p = plate("ch11_14/pexels_744461.jpg", darken=0.40, tint=0.50)
        grid = rtl_grid()

        portrait = framed_portrait_clean(
            "علي الزيدي.png",
            width=3.36,
            height=5.04,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.22),
        )
        caption = ar_title("علي الزيدي", size=SIZE.body, color=C.GOLD_LIGHT, max_width=3.40, alignment="CENTER", strict_single_line=True, weight="NORMAL")
        right_unit = centered_stack(portrait, caption, buff=0.12)

        title_mob = ar_title(
            "ضمانة بتوجيه… مو بقانون",
            size=SIZE.headline,
            color=CREAM,
            max_width=6.6,
            alignment="RIGHT",
            strict_single_line=True,
        )

        # LEFT: Accented Directive Heading + Generous Clearance + <= 2/3 Lighter Secondary Copy + Binding Bar
        d_head = ar_title(
            "توجيه 28 تشرين الأول",
            size=SIZE.card_title,
            color="#FFD6DE",
            max_width=6.4,
            alignment="RIGHT",
            strict_single_line=True,
        )
        d_rule = divider(color=CORAL, width=6.30, stroke_width=2.2, opacity=0.65)
        d_l1 = ar_title(
            "توجيه إداري يحفظ المخصصات",
            max_width=6.40,
            size=SIZE.body,
            color=CREAM,
            alignment="RIGHT",
            strict_single_line=True,
            weight="NORMAL",
        )
        d_l2 = ar_title(
            "لكنه ليس قانوناً ملزماً",
            max_width=6.40,
            size=SIZE.body,
            color=SOFT,
            alignment="RIGHT",
            strict_single_line=True,
            weight="NORMAL",
        )
        d_body = rtl_stack(d_l1, d_l2, buff=0.18, aligned_edge=RIGHT)
        binding_bar = progress_bar_rtl(
            "الإلزام القانوني",
            0.25,
            value_text="إداري",
            is_percent=False,
            color="#FFC8D4",
            width=6.30,
            height=0.10,
            depth=0.08,
            label_size=SIZE.body,
            label_weight="Regular",
        )
        left_unit = Group(d_head, d_rule, d_body, binding_bar).arrange(DOWN, buff=0.30, aligned_edge=RIGHT)
        hdr, left_unit = layout_portrait_shot(grid, right_unit, title_mob, left_unit, accent=CORAL, portrait_gap=0.52, title_gap=0.54)

        attach_fg_pulse(self, binding_bar.fill, base_opacity=0.80, amp=0.18, freq=2.0)

        def go(scene):
            scene.play(
                Indicate(d_head, color=CORAL, scale_factor=1.06, run_time=0.95),
                Indicate(binding_bar.fill, color=GOLD, scale_factor=1.08, run_time=0.95),
            )

        cine(
            self,
            p,
            hdr,
            [right_unit, left_unit],
            motion=go,
            place_head=False,
            fg_motion=[("float", right_unit, {"amp": 0.03, "freq": 1.4})],
        )


class S74CourtCase(ShotScene):
    """Animated Courtroom Justice Balance Scale (قانون برلماني vs قرار إداري) with zero pillar/cord collisions."""

    def construct(self):
        p = bg(
            A + "gavel.jpg",
            darken=0.44,
            tint=0.48,
            scrims=(("top", 0.88, 0.42), ("bottom", 0.90, 0.52)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الاختبار القانوني لنقل الهيئة",
            accent=CORAL,
            title_size=SIZE.headline,
        )

        # Center-top Animated Courtroom Justice Scale (wide beam + labels cleanly BELOW pan trays)
        half_span = 3.15
        pillar = Prism(dimensions=[0.18, 1.38, 0.18], fill_color=GOLD, fill_opacity=0.92, stroke_width=0)
        pillar.set_shade_in_3d(False)
        base = Prism(dimensions=[1.24, 0.18, 0.24], fill_color=GOLD, fill_opacity=0.92, stroke_width=0)
        base.set_shade_in_3d(False).next_to(pillar, DOWN, buff=0.0)
        _apply_level_tilt(base, 10)
        pivot = Circle(arc_center=pillar.get_top(), radius=0.14, color=GOLD, fill_color=PANEL_BG, fill_opacity=1.0, stroke_width=3.2)

        # Tilted beam: RIGHT (قانون برلماني) heavier/lower, LEFT (قرار إداري) lighter/higher
        beam = Line(
            pivot.get_center() + np.array([-half_span, 0.22, 0.0]),
            pivot.get_center() + np.array([half_span, -0.22, 0.0]),
            color=GOLD,
            stroke_width=2.8,
        )

        def _court_pan(label_txt: str, col: str) -> tuple[VGroup, Prism]:
            bar = Prism(dimensions=[2.75, 0.16, 0.20], fill_color=col, fill_opacity=0.95, stroke_width=0)
            bar.set_shade_in_3d(False)
            _apply_level_tilt(bar, 10)
            lbl = ar_title(label_txt, size=SIZE.card_title, color=col, max_width=3.8, alignment="CENTER", strict_single_line=True)
            # Label hangs cleanly BELOW the 3D pan tray so suspension cords NEVER cross Arabic letters
            grp = VGroup(bar, lbl).arrange(DOWN, buff=0.20)
            return grp, bar

        pan_r, pan_r_bar = _court_pan("قانون برلماني", C.TEAL_LIGHT)
        pan_l, pan_l_bar = _court_pan("قرار إداري", "#FFC8D4")
        pan_r.next_to(beam.get_end(), DOWN, buff=0.46)
        pan_l.next_to(beam.get_start(), DOWN, buff=0.46)

        # Dual V-suspension cords anchored cleanly to the left & right edges of each 3D pan tray
        def _v_cords(top_pt, tray_bar, col: str) -> VGroup:
            return VGroup(
                Line(top_pt, tray_bar.get_top() + LEFT * 1.18, color=col, stroke_width=2.4, stroke_opacity=0.85),
                Line(top_pt, tray_bar.get_top() + RIGHT * 1.18, color=col, stroke_width=2.4, stroke_opacity=0.85),
            )

        cords_r = _v_cords(beam.get_end(), pan_r_bar, TEAL)
        cords_l = _v_cords(beam.get_start(), pan_l_bar, CORAL)
        scale_grp = VGroup(pillar, base, beam, cords_r, cords_l, pivot, pan_r, pan_l)

        # Bottom crisp boxless legal split (Secondary copy at SIZE.body)
        r_note = ar_title("طعن بلا رقم منشور", max_width=5.2, size=SIZE.body, color=CREAM, alignment="RIGHT", strict_single_line=True, weight="NORMAL")
        l_note = ar_title("قرار يغيّر قانوناً؟", max_width=5.2, size=SIZE.body, color=C.GOLD_LIGHT, alignment="RIGHT", strict_single_line=True, weight="NORMAL")
        vdiv = divider(color=HAIRLINE, height=0.85, orientation="v", stroke_width=1.4, opacity=0.38)
        notes_row = rtl_row(r_note, vdiv, l_note, buff=0.36)

        body = VGroup(scale_grp, divider(color=GOLD, width=10.6, stroke_width=2.0, opacity=0.45), notes_row).arrange(DOWN, buff=0.24)
        grid.place_in_body(body, header_mob=hdr, gap=0.44)

        attach_fg_pulse(self, pivot, base_opacity=0.85, amp=0.15, freq=2.2)

        def go(scene):
            piv_pt = pivot.get_center().copy()

            def _swing(m, alpha):
                ang = -0.075 - 0.045 * math.sin(alpha * 2.0 * math.pi)
                dy = math.sin(ang) * half_span
                beam.put_start_and_end_on(
                    piv_pt + np.array([-half_span * math.cos(ang), -dy, 0.0]),
                    piv_pt + np.array([half_span * math.cos(ang), dy, 0.0]),
                )
                pan_r.next_to(beam.get_end(), DOWN, buff=0.46)
                pan_l.next_to(beam.get_start(), DOWN, buff=0.46)
                cords_r[0].put_start_and_end_on(beam.get_end(), pan_r_bar.get_top() + LEFT * 1.18)
                cords_r[1].put_start_and_end_on(beam.get_end(), pan_r_bar.get_top() + RIGHT * 1.18)
                cords_l[0].put_start_and_end_on(beam.get_start(), pan_l_bar.get_top() + LEFT * 1.18)
                cords_l[1].put_start_and_end_on(beam.get_start(), pan_l_bar.get_top() + RIGHT * 1.18)

            scene.play(UpdateFromAlphaFunc(scale_grp, _swing, run_time=1.45, rate_func=EASE.standard))
            scene.play(_pulse_seq((r_note, l_note), scale=1.05, run_time=0.75))

        cine(
            self,
            p,
            hdr,
            [scale_grp, notes_row],
            motion=go,
            place_head=False,
            fg_motion=[("float", scale_grp, {"amp": 0.03, "freq": 1.4})],
        )


class S76ResearchFuture(ShotScene):
    """Revenue Rising Bars with clean overhead trend arrow (RIGHT) vs Scientific Research Atom (LEFT) + Ch09 Re-hook."""

    def construct(self):
        p = plate("s76_scientific_research_future.jpg", darken=0.36, tint=0.52)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "مصير البحث العلمي مفتوح؟",
            accent=GOLD,
            title_size=SIZE.headline,
        )

        # RIGHT (Primary): Rising Revenue/Projects 3D Bars with trend arrow tracing cleanly ABOVE bar tops
        r_head = ar_title("توجه الوزارة", size=SIZE.card_title, color=C.GOLD_LIGHT, max_width=5.2, alignment="RIGHT", strict_single_line=True)
        rev_bars = VGroup()
        for h_val, col in ((0.76, TEAL), (1.18, SKY), (1.64, GOLD)):
            b = Prism(dimensions=[0.74, h_val, 0.26], fill_color=col, fill_opacity=0.94, stroke_width=0)
            b.set_shade_in_3d(False)
            _apply_level_tilt(b, 8)
            rev_bars.add(b)
        rev_bars.arrange(LEFT, buff=0.46, aligned_edge=DOWN)

        # Overhead rising trend arrow strictly ABOVE every bar top (zero bar slicing)
        arrow_start = rev_bars[0].get_top() + UP * 0.28 + RIGHT * 0.14
        arrow_end = rev_bars[-1].get_top() + UP * 0.34 + LEFT * 0.14
        rev_arrow = Arrow(arrow_start, arrow_end, color=GOLD, stroke_width=2.6, buff=0.0)
        trend_track = Line(arrow_start, arrow_end, stroke_opacity=0.0)
        rev_chart = VGroup(rev_bars, rev_arrow, trend_track)
        r_body = ar_title("مشاريع وإيرادات", size=SIZE.body, color=CREAM, max_width=5.2, alignment="CENTER", strict_single_line=True, weight="NORMAL")

        # LEFT (Secondary): Scientific Research Orbital Atom / Lab Network (التهميش)
        l_head = ar_title("التهميش", size=SIZE.card_title, color="#FFD6DE", max_width=5.2, alignment="CENTER", strict_single_line=True)
        orb1 = Ellipse(width=2.85, height=1.02, color=CORAL, stroke_width=2.8, stroke_opacity=0.78)
        orb2 = Ellipse(width=2.85, height=1.02, color=VIOLET, stroke_width=2.8, stroke_opacity=0.78).rotate(math.pi / 3.0)
        orb3 = Ellipse(width=2.85, height=1.02, color=SKY, stroke_width=2.8, stroke_opacity=0.78).rotate(-math.pi / 3.0)
        nuc = Circle(radius=0.28, color=CORAL, fill_color=PANEL_BG, fill_opacity=0.96, stroke_width=3.0)
        nuc_core = Circle(arc_center=nuc.get_center(), radius=0.13, color=CORAL, fill_color=CORAL, fill_opacity=0.95, stroke_width=0)
        e_dot = Dot(point=orb1.point_from_proportion(0.25), radius=0.09, color=GOLD)
        atom_grp = VGroup(orb1, orb2, orb3, nuc, nuc_core, e_dot).scale(0.96)
        l_body = ar_title("حصة العلوم غامضة", size=SIZE.body, color=CREAM, max_width=5.4, alignment="CENTER", strict_single_line=True, weight="NORMAL")

        vdiv = divider(color=HAIRLINE, height=4.00, orientation="v", stroke_width=1.4, opacity=0.38)
        icon_gap = 1.10
        col_gap = 1.10
        rev_chart.next_to(vdiv, RIGHT, buff=icon_gap)
        atom_grp.next_to(vdiv, LEFT, buff=icon_gap)
        icon_row = Group(rev_chart, atom_grp)

        r_head.next_to(vdiv, RIGHT, buff=col_gap)
        l_head.next_to(vdiv, LEFT, buff=col_gap)
        r_head.next_to(icon_row, UP, buff=0.26, coor_mask=[0, 1, 0])
        l_head.next_to(icon_row, UP, buff=0.26, coor_mask=[0, 1, 0])

        r_body.next_to(vdiv, RIGHT, buff=col_gap)
        l_body.next_to(vdiv, LEFT, buff=col_gap)
        r_body.next_to(icon_row, DOWN, buff=0.26, coor_mask=[0, 1, 0])
        l_body.next_to(icon_row, DOWN, buff=0.26, coor_mask=[0, 1, 0])

        right_unit = Group(r_head, rev_chart, r_body)
        left_unit = Group(l_head, atom_grp, l_body)
        comp = Group(right_unit, vdiv, left_unit)
        grid.place_in_body(comp, header_mob=hdr, gap=0.38)
        self.divider = vdiv
        self.right_icon = rev_chart
        self.left_icon = atom_grp

        trend_pkts = attach_fg_flow_packets(self, trend_track, color=GOLD, count=2, radius=0.055, speed=0.55)
        attach_fg_float(self, atom_grp, amp=0.04, freq=1.6)
        attach_fg_pulse(self, nuc, base_opacity=0.78, amp=0.20, freq=2.2)

        def go(scene):
            scene.play(
                MoveAlongPath(e_dot, orb1, run_time=1.35, rate_func=EASE.standard),
                Rotate(VGroup(orb2, orb3), angle=math.pi * 0.45, about_point=nuc.get_center(), run_time=1.35, rate_func=EASE.standard),
                LaggedStart(*[Indicate(b, color=GOLD, scale_factor=1.12) for b in rev_bars], lag_ratio=0.20, run_time=1.2),
            )
            play_rehook_beat(scene, cue_key="rehook.ch09_practical_wall")

        cine(
            self,
            p,
            hdr,
            [right_unit, trend_pkts, vdiv, left_unit],
            motion=go,
            place_head=False,
            fg_motion=[
                ("float", right_unit, {"amp": 0.03, "freq": 1.4}),
                ("pulse", trend_pkts, {"base_opacity": 0.86, "amp": 0.12, "freq": 2.2}),
            ],
        )
