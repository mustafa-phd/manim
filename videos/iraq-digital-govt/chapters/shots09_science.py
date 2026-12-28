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
    RESEARCH_AUTHORITY_STAFF_2015_AR,
    RESEARCH_AUTHORITY_STAFF_AR,
)
from manim import (
    DOWN,
    LEFT,
    RIGHT,
    UP,
    Arrow,
    Circle,
    Create,
    DashedLine,
    DecimalNumber,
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
    RoundedRectangle,
    ShowPassingFlash,
    Text,
    UpdateFromAlphaFunc,
    VGroup,
)

from chapters._helpers import (
    ar_paragraph,
    ar_title,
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
from components.badges import divider
from components.realmedia import bg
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
    cue_key="rehook.ch09_practical_wall",
    text="المفاجأة بالتطبيق العملي",
    accent=CORAL,
    icon_name="exclamation-circle-fill",
    bottom_buff=1.55,
)


def _ch09_hairline(height: float = 3.2, color: str = HAIRLINE, stroke_width: float = 2.2, opacity: float = 0.60) -> Line:
    return Line(UP * (height / 2.0), DOWN * (height / 2.0), color=color, stroke_width=stroke_width, stroke_opacity=opacity)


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
    """Official Gazette Decree Document with animated laser scanline & magnifying '?' lens + flatline silence meter."""

    def construct(self):
        p = plate("empty_office.jpg", darken=0.38, tint=0.52)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "ليش اختفى اسم العلوم؟",
            accent=CORAL,
            title_size=50,
        )

        # RIGHT: Official Gazette Document with Magnifying Glass + Laser Scanline
        doc_hdr = ar_title("الوقائع الرسمية", size=38, color=GOLD, max_width=4.4, alignment="RIGHT", strict_single_line=True)
        doc_div = divider(color=GOLD, width=4.1, stroke_width=2.0, opacity=0.6)
        doc_top = VGroup(doc_hdr, doc_div).arrange(DOWN, buff=0.14, aligned_edge=RIGHT)
        doc_lines = VGroup(*[
            Line(LEFT * 1.75, RIGHT * 1.75, color=HAIRLINE, stroke_width=3.0, stroke_opacity=0.45)
            for _ in range(4)
        ]).arrange(DOWN, buff=0.34)
        doc_inner = VGroup(doc_top, doc_lines).arrange(DOWN, buff=0.34, aligned_edge=RIGHT)
        sheet = RoundedRectangle(
            corner_radius=0.16, width=4.85, height=3.85,
            fill_color=PANEL_BG, fill_opacity=0.92, stroke_color=GOLD, stroke_width=2.8,
        ).match_x(doc_inner).match_y(doc_inner)

        # Magnifying lens hovering cleanly over the lower missing-name slot (well below doc_hdr)
        lens_ring = Circle(radius=0.62, color=CORAL, fill_color=PANEL_ALT, fill_opacity=0.88, stroke_width=4.2)
        lens_q = ar("؟", size=64, color=CORAL).match_x(lens_ring).match_y(lens_ring)
        handle = Line(
            lens_ring.get_center() + np.array([-0.44, -0.44, 0.0]),
            lens_ring.get_center() + np.array([-0.92, -0.92, 0.0]),
            color=CORAL,
            stroke_width=8.0,
        )
        magnifier = VGroup(handle, lens_ring, lens_q).next_to(doc_top, DOWN, buff=0.34).match_x(doc_lines)
        scanline = Line(sheet.get_left() + RIGHT * 0.16, sheet.get_right() + LEFT * 0.16, color=CORAL, stroke_width=3.2, stroke_opacity=0.88)
        scanline.match_y(sheet)
        gazette_prop = VGroup(sheet, doc_inner, scanline, magnifier)

        # LEFT: Official Silence Flatline Waveform + Concise Statement
        l_head = ar_title("بلا تفسير رسمي", size=46, color=CORAL, max_width=5.4, alignment="RIGHT", strict_single_line=True)
        wave_pts = [
            np.array([2.4, 0.0, 0.0]),
            np.array([1.2, 0.0, 0.0]),
            np.array([0.9, 0.35, 0.0]),
            np.array([0.65, -0.28, 0.0]),
            np.array([0.45, 0.0, 0.0]),
            np.array([-2.4, 0.0, 0.0]),
        ]
        flatline = VGroup(*[
            Line(wave_pts[i], wave_pts[i + 1], color=CORAL, stroke_width=3.4)
            for i in range(len(wave_pts) - 1)
        ])
        l_body = ar_paragraph(
            "اختفاء الاسم من الواجهة الرسمية بلا بيان يوضّح السبب",
            max_width=5.4,
            size=38,
            color=CREAM,
            alignment="RIGHT",
            line_buff=0.22,
        )
        left_unit = rtl_stack(l_head, flatline, l_body, buff=0.30, aligned_edge=RIGHT)

        comp = rtl_row(gazette_prop, left_unit, buff=0.52)
        grid.place_in_body(comp, header_mob=hdr, gap=0.22)

        def go(scene):
            x_l = sheet.get_left()[0] + 0.16
            x_r = sheet.get_right()[0] - 0.16
            y_top = sheet.get_top()[1] - 0.20
            y_bot = sheet.get_bottom()[1] + 0.20
            scene.play(
                UpdateFromAlphaFunc(
                    scanline,
                    lambda m, a: m.put_start_and_end_on(
                        [x_l, y_top - (y_top - y_bot) * abs(math.sin(a * math.pi)), 0.0],
                        [x_r, y_top - (y_top - y_bot) * abs(math.sin(a * math.pi)), 0.0],
                    ),
                    run_time=1.35,
                ),
                Indicate(lens_q, color=GOLD, scale_factor=1.20, run_time=1.0),
                *[ShowPassingFlash(seg.copy().set_stroke(GOLD, width=5.5), time_width=0.55, run_time=1.2) for seg in flatline],
            )

        cine(self, p, None, [hdr, gazette_prop, left_unit], motion=go)


class S67Founded2003(ShotScene):
    """Dynamic 3D/2D Tracked Timeline with Animated Progress Beam & Pulsing Radar Milestone Nodes."""

    def construct(self):
        p = plate("datacenter2.jpg", darken=0.42, tint=0.52)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "قصة أقدم بهواي من 2026",
            accent=GOLD,
            title_size=50,
        )

        milestones = [
            ("2003", "تأسيس الوزارة", GOLD),
            ("2015", "دمج بالتعليم العالي", SKY),
            ("2026", "نقل واختفاء الاسم", CORAL),
        ]
        nodes: list[VGroup] = []
        ripples: list[Circle] = []
        for _yr, _desc, col in milestones:
            outer_r = Circle(radius=0.34, color=col, fill_opacity=0.0, stroke_width=2.2, stroke_opacity=0.55)
            halo = Circle(radius=0.22, color=col, fill_color=col, fill_opacity=0.28, stroke_width=3.2)
            core = Circle(radius=0.11, color=col, fill_color=col, fill_opacity=1.0, stroke_width=0.0)
            nodes.append(VGroup(outer_r, halo, core))
            ripples.append(outer_r)

        # RTL chronological order: 2003 rightmost -> 2015 center -> 2026 leftmost
        nodes_grp = VGroup(*nodes).arrange(LEFT, buff=2.65)
        rail_bg = Prism(dimensions=[nodes[0].get_center()[0] - nodes[-1].get_center()[0], 0.14, 0.16], fill_color=PANEL_ALT, fill_opacity=0.95, stroke_width=0)
        rail_bg.set_shade_in_3d(False).match_x(nodes_grp).match_y(nodes_grp)
        progress_beam = Line(
            nodes[0].get_center(),
            nodes[-1].get_center(),
            color=GOLD,
            stroke_width=6.0,
            stroke_opacity=0.92,
        )
        comet = Dot(point=progress_beam.point_from_proportion(0.5), radius=0.11, color=CREAM)

        stems = VGroup()
        labels: list[VGroup] = []
        for idx, (yr, desc, col) in enumerate(milestones):
            yr_mob = ar(yr, size=62, color=col)
            desc_mob = ar_title(desc, size=38, color=CREAM, max_width=5.40, alignment="CENTER", strict_single_line=True)
            if idx == 1:
                stem = Line(nodes[idx].get_bottom(), nodes[idx].get_bottom() + DOWN * 0.36, color=col, stroke_width=3.0)
                yr_mob.next_to(stem, DOWN, buff=0.12)
                desc_mob.next_to(yr_mob, DOWN, buff=0.10)
            else:
                stem = Line(nodes[idx].get_top(), nodes[idx].get_top() + UP * 0.36, color=col, stroke_width=3.0)
                desc_mob.next_to(stem, UP, buff=0.10)
                yr_mob.next_to(desc_mob, UP, buff=0.10)
            stems.add(stem)
            labels.append(VGroup(yr_mob, desc_mob))

        tl = VGroup(rail_bg, progress_beam, stems, *nodes, *labels, comet)
        grid.place_in_body(tl, header_mob=hdr, gap=0.22)

        def go(scene):
            scene.play(
                Create(progress_beam, run_time=1.35, rate_func=EASE.standard),
                MoveAlongPath(comet, progress_beam, run_time=1.35, rate_func=EASE.standard),
                LaggedStart(
                    *[Indicate(r, color=GOLD, scale_factor=1.55) for r in ripples],
                    lag_ratio=0.35,
                    run_time=1.35,
                ),
            )
            scene.play(_pulse_seq(labels, scale=1.06, run_time=0.85))

        cine(self, p, None, [hdr, rail_bg, progress_beam, stems, *nodes, *labels, comet], motion=go)


class S68Merged2015(ShotScene):
    """Large 2:3 Haider al-Abadi portrait + Animated Workforce Transfer Bar & Official Decree Seal."""

    def construct(self):
        p = plate("ch05_07/antar_square.jpg", darken=0.40, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "دمج 2015 بالتعليم العالي",
            accent=SKY,
            title_size=50,
        )

        portrait = framed_portrait_clean(
            "حيدر العبادي.png",
            width=2.92,
            height=4.38,
            border=SKY,
            border_width=10,
            focus=(0.5, 0.22),
        )

        # LEFT: Live Transfer Counter + 3D RTL Workforce Transfer Bar + Official Decree Seal
        _ = RESEARCH_AUTHORITY_STAFF_2015_AR
        hero_num = DecimalNumber(11000, num_decimal_places=0, group_with_commas=True, color=GOLD, font_size=64, mob_class=Text)
        hero_num._final_value = 11000
        hero_lbl = ar_title("موظف للتعليم العالي", size=38, color=CREAM, max_width=6.4, alignment="RIGHT", strict_single_line=True)
        top_stat = rtl_stack(hero_num, hero_lbl, buff=0.08, aligned_edge=RIGHT)

        transfer_bar = progress_bar_rtl(
            "نقل الملاكات من العلوم للتعليم",
            0.92,
            value_text="2015",
            is_percent=False,
            color=SKY,
            width=6.45,
            height=0.20,
            label_size=38,
        )

        seal = _official_seal(radius=0.40, color=CORAL)
        name_line = ar_title("حيدر العبادي", size=42, color=SKY, max_width=5.2, alignment="RIGHT", strict_single_line=True)
        sub_line = ar_title("إلغاء الوزارة 2016", size=38, color=CREAM, max_width=5.2, alignment="RIGHT", strict_single_line=True)
        seal_txt = rtl_stack(name_line, sub_line, buff=0.08, aligned_edge=RIGHT)
        seal_row = rtl_row(seal, seal_txt, buff=0.24)

        left_col = Group(top_stat, transfer_bar, seal_row).arrange(DOWN, buff=0.14, aligned_edge=RIGHT)
        grid.speaker_split(portrait, left_col, buff=0.52, header_mob=hdr, gap=0.14)

        def go(scene):
            scene.play(
                Rotate(seal, angle=-math.pi * 0.45, about_point=seal.get_center(), run_time=0.95, rate_func=EASE.expressive),
                Indicate(transfer_bar.fill, color=GOLD, scale_factor=1.04, run_time=0.95),
            )
            scene.play(_pulse_seq((top_stat, seal_row), scale=1.05, run_time=0.80))

        cine(self, p, None, [hdr, portrait, left_col], motion=go)


class S69NineYears(ShotScene):
    """Animated 9-Year Gap Bridge Timeline with 9 Discrete Year-Marker Pillars & Live Counter."""

    def construct(self):
        p = plate("s69_nine_years_limbo.jpg", darken=0.42, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "نحو تسع سنين بلا قانون",
            accent=CORAL,
            title_size=52,
        )

        # Right Anchor: 2015 الدمج
        r_yr = ar("2015", size=58, color=CORAL)
        r_lbl = ar_title("الدمج", size=38, color=CREAM, max_width=2.4, alignment="CENTER", strict_single_line=True)
        right_anchor = VGroup(r_yr, r_lbl).arrange(DOWN, buff=0.12)

        # Center Monumental Live Counter: 9 سنين بلا قانون
        c_num = DecimalNumber(9, num_decimal_places=0, color=GOLD, font_size=102, mob_class=Text)
        c_num._final_value = 9
        c_unit = ar_title("سنين بلا قانون", size=38, color=GOLD, max_width=4.4, alignment="CENTER", strict_single_line=True)
        center_gap = VGroup(c_num, c_unit).arrange(DOWN, buff=0.08)

        # Left Anchor: 2024 القانون
        l_yr = ar("2024", size=58, color=TEAL)
        l_lbl = ar_title("القانون", size=38, color=CREAM, max_width=2.4, alignment="CENTER", strict_single_line=True)
        left_anchor = VGroup(l_yr, l_lbl).arrange(DOWN, buff=0.12)

        top_row = rtl_row(right_anchor, center_gap, left_anchor, buff=0.72, aligned_edge=DOWN)

        # Concrete 9-Year Bridge with 9 Year-Marker Pillars spanning 2015 -> 2024
        bridge_y = top_row.get_bottom()[1] - 0.56
        x_r = right_anchor.get_center()[0]
        x_l = left_anchor.get_center()[0]
        bridge_rail = DashedLine([x_r, bridge_y, 0.0], [x_l, bridge_y, 0.0], color=CORAL, stroke_width=4.5, dash_length=0.22)
        bridge_path = Line([x_r, bridge_y, 0.0], [x_l, bridge_y, 0.0], stroke_opacity=0.0)
        year_ticks = VGroup()
        for idx in range(9):
            tick = Prism(dimensions=[0.14, 0.42, 0.14], fill_color=GOLD if idx < 8 else TEAL, fill_opacity=0.90, stroke_width=0)
            tick.set_shade_in_3d(False)
            year_ticks.add(tick)
        year_ticks.arrange(LEFT, buff=max(0.30, (x_r - x_l - 9 * 0.14 - 0.80) / 8.0)).match_x(bridge_rail).match_y(bridge_rail)
        r_dot = Circle(arc_center=[x_r, bridge_y, 0.0], radius=0.16, color=CORAL, fill_color=CORAL, fill_opacity=1.0, stroke_width=0)
        l_dot = Circle(arc_center=[x_l, bridge_y, 0.0], radius=0.16, color=TEAL, fill_color=TEAL, fill_opacity=1.0, stroke_width=0)
        comet = Dot(point=bridge_path.point_from_proportion(0.5), radius=0.10, color=CREAM)
        bridge_grp = VGroup(bridge_rail, bridge_path, year_ticks, r_dot, l_dot, comet)

        timeline = VGroup(top_row, bridge_grp)
        grid.place_in_body(timeline, header_mob=hdr, gap=0.24)

        def go(scene):
            scene.play(
                MoveAlongPath(comet, bridge_path, run_time=1.35, rate_func=EASE.standard),
                LaggedStart(
                    *[Indicate(t, color=CREAM, scale_factor=1.35) for t in year_ticks],
                    lag_ratio=0.10,
                    run_time=1.35,
                ),
            )
            scene.play(Flash(l_dot.get_center(), color=TEAL, line_length=0.22, flash_radius=0.36, run_time=0.55))

        cine(self, p, None, [hdr, bridge_grp, right_anchor, center_gap, left_anchor], motion=go)


class S70Law17(ShotScene):
    """Animated Legislative Law Book Folio + Official Seal + 2 Rising 3D Legislative Pillars."""

    def construct(self):
        p = plate("signing_directive_fix.jpg", darken=0.40, tint=0.50)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "قانون 17… نتيجتان",
            accent=GOLD,
            title_size=50,
        )

        # RIGHT: Open Legislative Statute Folio (قانون 17 · 2024) + Official Seal
        book_lbl = ar_title("قانون 17", size=38, color=GOLD, max_width=2.80, alignment="CENTER", strict_single_line=True)
        book_yr = ar("2024", size=42, color=CREAM)
        page_r_txt = VGroup(book_lbl, book_yr).arrange(DOWN, buff=0.28)
        page_r = RoundedRectangle(corner_radius=0.10, width=max(2.35, book_lbl.width + 0.45), height=2.65, fill_color=PANEL_BG, fill_opacity=0.94, stroke_color=GOLD, stroke_width=2.8)
        page_r_txt.match_x(page_r).match_y(page_r)
        page_l = RoundedRectangle(corner_radius=0.10, width=1.65, height=2.65, fill_color=PANEL_ALT, fill_opacity=0.94, stroke_color=GOLD, stroke_width=2.8)
        page_l.next_to(page_r, LEFT, buff=0.06)
        spine = Line(page_r.get_left() + UP * 1.30, page_r.get_left() + DOWN * 1.30, color=GOLD, stroke_width=4.0)
        law_lines = VGroup(*[
            Line(LEFT * 0.56, RIGHT * 0.56, color=HAIRLINE, stroke_width=2.6, stroke_opacity=0.55)
            for _ in range(4)
        ]).arrange(DOWN, buff=0.20)
        seal = _official_seal(radius=0.36, color=TEAL)
        page_l_inner = VGroup(law_lines, seal).arrange(DOWN, buff=0.28).match_x(page_l).match_y(page_l)
        law_book = VGroup(page_r, page_l, spine, page_r_txt, page_l_inner)

        # LEFT: Two 3D Rising Legislative Pillars
        def _pillar_item(num: str, title: str, desc: str, col: str) -> tuple[VGroup, Prism]:
            prism = Prism(dimensions=[0.32, 1.28, 0.24], fill_color=col, fill_opacity=0.95, stroke_width=0)
            prism.set_shade_in_3d(False)
            h_mob = ar_title(f"{num} · {title}", size=42, color=col, max_width=5.4, alignment="RIGHT", strict_single_line=True)
            d_mob = ar_paragraph(desc, max_width=5.4, size=38, color=CREAM, alignment="RIGHT", line_buff=0.16)
            txt = rtl_stack(h_mob, d_mob, buff=0.14, aligned_edge=RIGHT)
            return rtl_row(prism, txt, buff=0.26), prism

        item1, p1 = _pillar_item("1", "تثبيت الدمج", "حسم الدمج بالتعليم العالي رسمياً", TEAL)
        item2, p2 = _pillar_item("2", "هيئة البحث", "تأسيس هيئة البحث بالتعليم العالي", SKY)
        pillars_col = rtl_stack(item1, item2, buff=0.46, aligned_edge=RIGHT)

        comp = rtl_row(law_book, pillars_col, buff=0.52)
        grid.place_in_body(comp, header_mob=hdr, gap=0.22)

        def go(scene):
            scene.play(
                ShowPassingFlash(page_r.copy().set_stroke(CREAM, width=5.5), time_width=0.5, run_time=0.95),
                Rotate(seal, angle=-math.pi * 0.5, about_point=seal.get_center(), run_time=0.95, rate_func=EASE.expressive),
                Indicate(p1, color=GOLD, scale_factor=1.12, run_time=0.85),
                Indicate(p2, color=GOLD, scale_factor=1.12, run_time=0.85),
            )

        cine(self, p, None, [hdr, law_book, pillars_col], motion=go)


class S71FourThousand(ShotScene):
    """Animated Comparative Dual-Column 3D Bar Chart (11,000 vs ~4,000) with Live Gap Bracket."""

    def construct(self):
        p = plate("s71_four_thousand_researchers.jpg", darken=0.44, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "هيئة البحث ما لحگت تستقر",
            accent=GOLD,
            title_size=50,
        )

        # RIGHT: Comparative 3D Dual-Column Bar Chart (2015: 11,000 vs 2026: حوالي 4,000)
        bar_2015 = Prism(dimensions=[1.25, 2.55, 0.34], fill_color=SKY, fill_opacity=0.92, stroke_width=0)
        bar_2015.set_shade_in_3d(False)
        val_2015 = ar("11,000", size=42, color=SKY)
        yr_2015 = ar("2015", size=38, color=CREAM)
        col_2015 = VGroup(val_2015, bar_2015, yr_2015).arrange(DOWN, buff=0.14)

        bar_2026 = Prism(dimensions=[1.25, 1.05, 0.34], fill_color=GOLD, fill_opacity=0.95, stroke_width=0)
        bar_2026.set_shade_in_3d(False)
        val_2026 = ar_title(RESEARCH_AUTHORITY_STAFF_AR, size=38, color=GOLD, max_width=3.5, alignment="CENTER", strict_single_line=True)
        yr_2026 = ar("2026", size=38, color=CREAM)
        col_2026 = VGroup(val_2026, bar_2026, yr_2026).arrange(DOWN, buff=0.14)

        chart_cols = rtl_row(col_2015, col_2026, buff=0.38, aligned_edge=DOWN)
        baseline = Line(chart_cols.get_left() + LEFT * 0.20, chart_cols.get_right() + RIGHT * 0.20, color=HAIRLINE, stroke_width=3.0)
        baseline.next_to(bar_2015, DOWN, buff=0.04).match_x(chart_cols)
        chart_grp = VGroup(chart_cols, baseline)

        # LEFT: Methodological Note + Gap Indicator
        l_head = ar_title("ملاحظة منهجية", size=44, color=SKY, max_width=4.7, alignment="RIGHT", strict_single_line=True)
        l_sub = ar_title("موظف وباحث", size=40, color=GOLD, max_width=4.7, alignment="RIGHT", strict_single_line=True)
        l_body = ar_paragraph(
            "رقما 11 ألف و4 آلاف لسنتين — بلا جدول ملاك منشور",
            max_width=4.7,
            size=38,
            color=CREAM,
            alignment="RIGHT",
            line_buff=0.20,
        )
        left_unit = rtl_stack(l_head, divider(color=SKY, width=4.4, stroke_width=2.4, opacity=0.7), l_sub, l_body, buff=0.22, aligned_edge=RIGHT)

        vdiv = _ch09_hairline(height=3.60)
        comp = rtl_row(chart_grp, vdiv, left_unit, buff=0.26)
        grid.place_in_body(comp, header_mob=hdr, gap=0.20)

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

        cine(self, p, None, [hdr, chart_grp, vdiv, left_unit], motion=go)


class S72Protests(ShotScene):
    """Animated Petition Scroll with Red X-Seal (RIGHT) + Dipping Rights/Allowances Meter (LEFT)."""

    def construct(self):
        p = plate("univ_gate_baghdad.jpg", darken=0.40, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "احتجاجات الكوادر بالجادرية",
            accent=CORAL,
            title_size=50,
        )

        # RIGHT: Petition Scroll Mockup with Red X-Seal
        x_ring = Circle(radius=0.30, color=CORAL, fill_color=CORAL, fill_opacity=0.18, stroke_width=3.2)
        x_l1 = Line(np.array([-0.14, 0.14, 0.0]), np.array([0.14, -0.14, 0.0]), color=CORAL, stroke_width=4.0)
        x_l2 = Line(np.array([0.14, 0.14, 0.0]), np.array([-0.14, -0.14, 0.0]), color=CORAL, stroke_width=4.0)
        x_seal = VGroup(x_ring, x_l1, x_l2)
        r_head = ar_title("أسباب الرفض", size=44, color=CORAL, max_width=3.8, alignment="RIGHT", strict_single_line=True)
        r_top = rtl_row(x_seal, r_head, buff=0.22)
        r_body = ar_paragraph(
            "نقل بلا قانون خاص أو تعديل تشريعي من البرلمان",
            max_width=4.50,
            size=38,
            color=CREAM,
            alignment="RIGHT",
            line_buff=0.18,
        )
        r_inner = rtl_stack(r_top, divider(color=CORAL, width=4.4, stroke_width=2.0, opacity=0.6), r_body, buff=0.20, aligned_edge=RIGHT)
        scroll_bg = RoundedRectangle(
            corner_radius=0.16, width=max(5.10, r_inner.width + 0.56), height=max(3.35, r_inner.height + 0.58),
            fill_color=PANEL_BG, fill_opacity=0.90, stroke_color=CORAL, stroke_width=2.8,
        )
        r_inner.match_x(scroll_bg).match_y(scroll_bg)
        petition_prop = VGroup(scroll_bg, r_inner)

        # LEFT: Dipping Rights & Allowances Stability Meter
        l_head = ar_title("المخاوف", size=44, color=GOLD, max_width=5.0, alignment="RIGHT", strict_single_line=True)
        rights_meter = progress_bar_rtl(
            "المخصصات والدرجات",
            0.35,
            value_text="؟",
            is_percent=False,
            color=GOLD,
            width=4.85,
            height=0.20,
            label_size=38,
        )
        l_body = ar_paragraph(
            "خشية فقد المخصصات والدرجات بلا جدول ملاك",
            max_width=4.95,
            size=38,
            color=CREAM,
            alignment="RIGHT",
            line_buff=0.14,
        )
        left_unit = Group(l_head, rights_meter, l_body).arrange(DOWN, buff=0.14, aligned_edge=RIGHT)

        comp = rtl_row(petition_prop, left_unit, buff=0.52)
        grid.place_in_body(comp, header_mob=hdr, gap=0.22)

        def go(scene):
            scene.play(
                ShowPassingFlash(scroll_bg.copy().set_stroke(GOLD, width=5.5), time_width=0.5, run_time=0.95),
                Indicate(x_seal, color=CORAL, scale_factor=1.25, run_time=0.85),
                Indicate(rights_meter.fill, color=CORAL, scale_factor=1.08, run_time=0.95),
            )

        cine(self, p, None, [hdr, petition_prop, left_unit], motion=go)


class S73PmGuarantee(ShotScene):
    """Large 2:3 Ali al-Zaidi portrait + Official Administrative Directive Document, Signature & Binding Gauge."""

    def construct(self):
        p = bg(
            A + "baghdad_arches_fix2.jpg",
            darken=0.36,
            tint=0.48,
            scrims=(("top", 0.92, 0.42), ("bottom", 0.95, 0.56)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "ضمانة بتوجيه… مو بقانون",
            accent=CORAL,
            title_size=50,
        )

        portrait = framed_portrait_clean(
            "علي الزيدي.png",
            width=2.66,
            height=3.99,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.22),
        )
        caption = ar_title("علي الزيدي", size=38, color=GOLD, max_width=3.20, alignment="CENTER", strict_single_line=True)
        right_unit = Group(portrait, caption).arrange(DOWN, buff=0.14)

        # LEFT: Official Directive Card + Animated Signature Wave + Binding Strength Bar
        seal = _official_seal(radius=0.36, color=CORAL)
        d_head = ar_title("توجيه 28 تشرين الأول", size=44, color=CORAL, max_width=5.8, alignment="RIGHT", strict_single_line=True)
        top_row = rtl_row(seal, d_head, buff=0.22)
        d_body = ar_paragraph(
            "توجيه إداري ببقاء المخصصات والحقوق — ليس قانوناً ملزماً",
            max_width=6.60,
            size=38,
            color=CREAM,
            alignment="RIGHT",
            line_buff=0.16,
        )
        binding_bar = progress_bar_rtl(
            "قوة الإلزام القانوني",
            0.25,
            value_text="إداري",
            is_percent=False,
            color=CORAL,
            width=6.55,
            height=0.20,
            label_size=38,
        )
        left_unit = Group(top_row, d_body, binding_bar).arrange(DOWN, buff=0.16, aligned_edge=RIGHT)
        grid.speaker_split(right_unit, left_unit, buff=0.52, header_mob=hdr, gap=0.16)

        def go(scene):
            scene.play(
                Rotate(seal, angle=math.pi * 0.65, about_point=seal.get_center(), run_time=1.0, rate_func=EASE.expressive),
                Indicate(binding_bar.fill, color=GOLD, scale_factor=1.08, run_time=0.95),
            )

        cine(self, p, None, [hdr, right_unit, left_unit], motion=go)


class S74CourtCase(ShotScene):
    """Animated Courtroom Justice Balance Scale (قانون برلماني vs قرار إداري) + Constitutional Scroll."""

    def construct(self):
        p = bg(
            A + "gavel.jpg",
            darken=0.40,
            tint=0.48,
            scrims=(("top", 0.88, 0.42), ("bottom", 0.90, 0.52)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الاختبار القانوني لنقل الهيئة",
            accent=CORAL,
            title_size=48,
        )

        # Center-top Animated Courtroom Justice Scale
        pillar = Prism(dimensions=[0.18, 1.48, 0.18], fill_color=GOLD, fill_opacity=0.92, stroke_width=0)
        pillar.set_shade_in_3d(False)
        base = Prism(dimensions=[1.55, 0.18, 0.24], fill_color=GOLD, fill_opacity=0.92, stroke_width=0)
        base.set_shade_in_3d(False).next_to(pillar, DOWN, buff=0.0)
        pivot = Circle(arc_center=pillar.get_top(), radius=0.14, color=GOLD, fill_color=PANEL_BG, fill_opacity=1.0, stroke_width=3.2)
        # Tilted beam: RIGHT (قانون) heavier/lower, LEFT (قرار إداري) lighter/higher
        beam = Line(
            pivot.get_center() + np.array([-2.35, 0.20, 0.0]),
            pivot.get_center() + np.array([2.35, -0.20, 0.0]),
            color=GOLD,
            stroke_width=5.0,
        )
        pan_r_lbl = ar_title("قانون برلماني", size=38, color=TEAL, max_width=3.8, alignment="CENTER", strict_single_line=True)
        pan_r_bar = Prism(dimensions=[2.75, 0.14, 0.18], fill_color=TEAL, fill_opacity=0.94, stroke_width=0)
        pan_r_bar.set_shade_in_3d(False)
        pan_r = VGroup(pan_r_lbl, pan_r_bar).arrange(DOWN, buff=0.08).next_to(beam.get_end(), DOWN, buff=0.44)

        pan_l_lbl = ar_title("قرار إداري", size=38, color=CORAL, max_width=3.8, alignment="CENTER", strict_single_line=True)
        pan_l_bar = Prism(dimensions=[2.75, 0.14, 0.18], fill_color=CORAL, fill_opacity=0.94, stroke_width=0)
        pan_l_bar.set_shade_in_3d(False)
        pan_l = VGroup(pan_l_lbl, pan_l_bar).arrange(DOWN, buff=0.08).next_to(beam.get_start(), DOWN, buff=0.44)

        cord_r = Line(beam.get_end(), pan_r.get_top() + UP * 0.04, color=TEAL, stroke_width=2.4)
        cord_l = Line(beam.get_start(), pan_l.get_top() + UP * 0.04, color=CORAL, stroke_width=2.4)
        scale_grp = VGroup(pillar, base, beam, cord_r, cord_l, pivot, pan_r, pan_l)

        # Bottom crisp legal split
        r_note = ar_paragraph("طعن منقول بلا رقم دعوى منشور", max_width=5.1, size=38, color=CORAL, alignment="RIGHT", line_buff=0.14)
        l_note = ar_paragraph("هل يُنقل كيان بقانون عبر قرار؟", max_width=5.1, size=38, color=GOLD, alignment="RIGHT", line_buff=0.14)
        vdiv = _ch09_hairline(height=1.10)
        notes_row = rtl_row(r_note, vdiv, l_note, buff=0.38)

        body = VGroup(scale_grp, divider(color=GOLD, width=10.6, stroke_width=2.0, opacity=0.45), notes_row).arrange(DOWN, buff=0.20)
        grid.place_in_body(body, header_mob=hdr, gap=0.18)

        def go(scene):
            piv_pt = pivot.get_center().copy()

            def _swing(m, alpha):
                ang = -0.10 - 0.055 * math.sin(alpha * 2.0 * math.pi)
                dy = math.sin(ang) * 2.35
                beam.put_start_and_end_on(
                    piv_pt + np.array([-2.35 * math.cos(ang), -dy, 0.0]),
                    piv_pt + np.array([2.35 * math.cos(ang), dy, 0.0]),
                )
                pan_r.next_to(beam.get_end(), DOWN, buff=0.44)
                pan_l.next_to(beam.get_start(), DOWN, buff=0.44)
                cord_r.put_start_and_end_on(beam.get_end(), pan_r.get_top() + UP * 0.04)
                cord_l.put_start_and_end_on(beam.get_start(), pan_l.get_top() + UP * 0.04)

            scene.play(UpdateFromAlphaFunc(scale_grp, _swing, run_time=1.45, rate_func=EASE.standard))
            scene.play(_pulse_seq((r_note, l_note), scale=1.05, run_time=0.75))

        cine(self, p, None, [hdr, scale_grp, notes_row], motion=go)


class S76ResearchFuture(ShotScene):
    """Revenue Rising Bars (RIGHT) vs Scientific Research Orbital Atom Network (LEFT) + Ch09 Re-hook."""

    def construct(self):
        p = plate("s76_scientific_research_future.jpg", darken=0.44, tint=0.46)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "مصير البحث العلمي مفتوح؟",
            accent=GOLD,
            title_size=48,
        )

        # RIGHT: Rising Revenue/Projects 3D Bars (توجه الوزارة)
        r_head = ar_title("توجه الوزارة", size=44, color=GOLD, max_width=4.8, alignment="RIGHT", strict_single_line=True)
        rev_bars = VGroup()
        for h_val, col in ((0.62, TEAL), (0.98, SKY), (1.38, GOLD)):
            b = Prism(dimensions=[0.52, h_val, 0.24], fill_color=col, fill_opacity=0.94, stroke_width=0)
            b.set_shade_in_3d(False)
            rev_bars.add(b)
        rev_bars.arrange(LEFT, buff=0.28, aligned_edge=DOWN)
        rev_arrow = Arrow(rev_bars.get_right() + DOWN * 0.15, rev_bars.get_left() + UP * 0.72, color=GOLD, stroke_width=4.0)
        rev_chart = VGroup(rev_bars, rev_arrow)
        r_body = ar_title("مشاريع وإيرادات", size=38, color=CREAM, max_width=4.8, alignment="RIGHT", strict_single_line=True)
        right_unit = rtl_stack(r_head, rev_chart, r_body, buff=0.24, aligned_edge=RIGHT)

        # LEFT: Scientific Research Orbital Atom / Lab Network (التهميش)
        l_head = ar_title("التهميش", size=44, color=CORAL, max_width=4.8, alignment="RIGHT", strict_single_line=True)
        orb1 = Ellipse(width=2.45, height=0.88, color=CORAL, stroke_width=2.8, stroke_opacity=0.78)
        orb2 = Ellipse(width=2.45, height=0.88, color=VIOLET, stroke_width=2.8, stroke_opacity=0.78).rotate(math.pi / 3.0)
        orb3 = Ellipse(width=2.45, height=0.88, color=SKY, stroke_width=2.8, stroke_opacity=0.78).rotate(-math.pi / 3.0)
        nuc = Circle(radius=0.24, color=CORAL, fill_color=PANEL_BG, fill_opacity=0.96, stroke_width=3.0)
        nuc_core = Circle(arc_center=nuc.get_center(), radius=0.11, color=CORAL, fill_color=CORAL, fill_opacity=0.95, stroke_width=0)
        e_dot = Dot(point=orb1.point_from_proportion(0.25), radius=0.08, color=GOLD)
        atom_grp = VGroup(orb1, orb2, orb3, nuc, nuc_core, e_dot).scale(0.84)
        l_body = ar_title("حصة العلوم غامضة", size=38, color=CREAM, max_width=5.2, alignment="RIGHT", strict_single_line=True)
        left_unit = rtl_stack(l_head, atom_grp, l_body, buff=0.22, aligned_edge=RIGHT)

        vdiv = _ch09_hairline(height=3.40)
        comp = rtl_row(right_unit, vdiv, left_unit, buff=0.52, aligned_edge=UP)
        grid.place_in_body(comp, header_mob=hdr, gap=0.24)

        def go(scene):
            scene.play(
                MoveAlongPath(e_dot, orb1, run_time=1.35, rate_func=EASE.standard),
                Rotate(VGroup(orb2, orb3), angle=math.pi * 0.45, about_point=nuc.get_center(), run_time=1.35, rate_func=EASE.standard),
                LaggedStart(*[Indicate(b, color=GOLD, scale_factor=1.12) for b in rev_bars], lag_ratio=0.20, run_time=1.2),
            )
            play_rehook_beat(scene, cue_key="rehook.ch09_practical_wall")

        cine(self, p, None, [hdr, right_unit, vdiv, left_unit], motion=go)
