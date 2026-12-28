"""Chapter 06 (S37–S44) — origin timeline, overlap audit, unpublished studies, two accounts, and minister CV.

Studio-grade RTL documentary layouts with concrete, subject-matched visual objects
(animated RTL timeline with signal pulses, interactive Gantt overlap scanner,
133-page dossier binder with 'غير منشور' seal & audit laser, broadcast split-screen
with live audio-spectrum bars, overlapping Venn convergence diagram, parliament
confidence hemicycle badge, connected career-node spine, and traditional-vs-digital
readiness meter) plus continuous multi-layered Manim animations throughout every shot.
"""
from __future__ import annotations

import math

from episode_facts import FEASIBILITY_STUDY_PAGES_AR
from manim import (
    DOWN,
    LEFT,
    ORIGIN,
    RIGHT,
    UP,
    Arc,
    Circle,
    DashedLine,
    Dot,
    Line,
    Rectangle,
    RoundedRectangle,
    VGroup,
)

from chapters._helpers import (
    CH05_PLATES,
    ar_title,
    framed_portrait_clean,
    portrait_pair_uniform,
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
from chapters.shots05_budget import (
    _SURFACE_CARD,
    _SURFACE_DARK,
    _accent_rail,
    _attach_float,
    _attach_flow_packets,
    _attach_pulse_glow,
    _attach_scan_line,
    _bullet_line,
    _hairline,
    _offset,
    _takeaway_strip,
)
from components import C, ShotScene
from components.arabic import ar_date_range
from components.badges import bignum
from pipeline.common import CORAL, GOLD, SKY, TEAL, VIOLET

CREAM = C.CREAM


def _audio_waveform(scene, color: str, width: float = 2.6, bars: int = 9, phase_offset: float = 0.0) -> VGroup:
    """Animated broadcast audio-spectrum waveform bars for documentary speaker quotes."""
    heights = [0.16, 0.34, 0.24, 0.44, 0.28, 0.38, 0.20, 0.32, 0.18]
    grp = VGroup()
    step = width / max(1, bars)
    for i in range(bars):
        h = heights[i % len(heights)]
        bar = RoundedRectangle(
            corner_radius=0.03,
            width=max(0.08, step * 0.46),
            height=h,
            fill_color=color,
            fill_opacity=0.88,
            stroke_width=0,
        )
        bar.next_to([-(width / 2.0) + (i + 0.5) * step, 0.0, 0.0], ORIGIN, buff=0)
        grp.add(bar)
        if getattr(scene, "animate_mode", False):
            st = {"t": phase_offset + i * 0.65, "base_h": h}

            def _make_upd(s):
                def _upd(m, dt):
                    s["t"] += dt * 4.2
                    nh = max(0.10, s["base_h"] * (0.65 + 0.55 * abs(math.sin(s["t"]))))
                    m.stretch_to_fit_height(nh)
                return _upd

            bar.add_updater(_make_upd(st))
    return grp


# ------------------------------------------------------------------ S37


class S37Timeline(ShotScene):
    """Full-width RTL horizontal 4-milestone origin timeline with flowing chronological pulses."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s37_ministry_origin_timeline.jpg",
            focus=(0.5, 0.45),
            darken=0.52,
            tint=0.34,
            warm=0.04,
            sat=0.76,
            blur=2.6,
            scrims=(("top", 0.88, 0.50), ("bottom", 0.88, 0.50)),
            glow=(0.5, 0.70, (255, 170, 70), 26),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "مسار تأسيس الوزارة",
            accent=GOLD,
            title_size=48,
        )

        tl = timeline_nodes_rtl(
            [
                ("أيار 2025", "نقاش الوزارة", GOLD),
                ("أيلول 2025", "نهاية المستشارية", TEAL),
                ("حزيران 2026", "دراسة الجدوى", SKY),
                ("تشرين 2026", "تصويت البرلمان", CORAL),
            ],
            orientation="horizontal",
            accent=GOLD,
            max_item_width=2.65,
            label_size=38,
            tag_size=40,
            buff=0.24,
        )
        grid.place_in_body(tl, header_mob=hdr, gap=0.26)

        # Glowing chronological signal rail + breathing halos around each milestone node
        rail_y = float(tl.rail.get_center()[1])
        pulse_line = Line(
            [float(tl.rail.get_right()[0]) - 0.15, rail_y, 0],
            [float(tl.rail.get_left()[0]) + 0.15, rail_y, 0],
            stroke_opacity=0,
        )
        rail_packets = _attach_flow_packets(self, pulse_line, color=GOLD, count=4, radius=0.075, speed=0.42)
        node_halos = VGroup()
        colors = (GOLD, TEAL, SKY, CORAL)
        for idx, node in enumerate(tl.nodes):
            halo = Circle(
                radius=0.24,
                stroke_color=colors[idx % len(colors)],
                stroke_width=2.2,
                stroke_opacity=0.55,
                fill_color=colors[idx % len(colors)],
                fill_opacity=0.14,
            ).next_to(node.get_center(), ORIGIN, buff=0)
            _attach_pulse_glow(self, halo, base_op=0.52, amp=0.28, freq=2.2, phase=idx * 0.8)
            node_halos.add(halo)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s37.road"),
                (VGroup(tl.rail, pulse_line, rail_packets), "create", "s37.road"),
                (VGroup(node_halos[0], tl.nodes[0], tl.labels[0]), "up", "s37.apr"),
                (VGroup(node_halos[1], tl.nodes[1], tl.labels[1]), "up", "s37.sep"),
                (VGroup(node_halos[2], tl.nodes[2], tl.labels[2]), "up", "s37.jun"),
                (VGroup(node_halos[3], tl.nodes[3], tl.labels[3]), "up", "s37.oct"),
            ],
        )


# ------------------------------------------------------------------ S38


class S38Overlap(ShotScene):
    """Interactive RTL Dual-Track Gantt Scheduler with animated overlap scanner beam (4-5 months)."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "planning_desk.jpg",
            focus=(0.5, 0.45),
            darken=0.60,
            tint=0.40,
            sat=0.68,
            blur=3.2,
            scrims=(("top", 0.90, 0.52), ("bottom", 0.92, 0.54)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "تداخل المستشارية مع النقاش",
            accent=GOLD,
            title_size=46,
        )

        track_w = 11.10
        # Track 1: Adviser term (up to 9/2025)
        t1_lbl = ar_title("مستشارية الدراجي", size=38, color=TEAL, max_width=6.0, alignment="RIGHT", max_lines=1, strict_single_line=True)
        t1_date = bignum("← 9/2025", size=38, color=TEAL)
        t1_bg = RoundedRectangle(corner_radius=0.08, width=track_w, height=0.32, fill_color="#2A1C4E", fill_opacity=0.88, stroke_width=0)
        t1_fill = RoundedRectangle(corner_radius=0.08, width=track_w * 0.72, height=0.32, fill_color=TEAL, fill_opacity=0.92, stroke_width=0)
        t1_fill.align_to(t1_bg, RIGHT)
        t1_head = VGroup(t1_lbl, t1_date)
        t1_lbl.align_to(t1_bg, RIGHT)
        t1_date.align_to(t1_bg, LEFT)
        t1_head.next_to(t1_bg, UP, buff=0.14)
        track1 = VGroup(t1_head, t1_bg, t1_fill)

        # Track 2: Ministry discussions (from ~5/2025 onward)
        t2_lbl = ar_title("نقاش الوزارة (تقديراً)", size=38, color=CREAM, max_width=6.0, alignment="RIGHT", max_lines=1, strict_single_line=True)
        t2_date = bignum("5/2025 →", size=38, color=CREAM)
        t2_bg = RoundedRectangle(corner_radius=0.08, width=track_w, height=0.32, fill_color="#2A1C4E", fill_opacity=0.88, stroke_width=0)
        t2_fill = RoundedRectangle(corner_radius=0.08, width=track_w * 0.68, height=0.32, fill_color=GOLD, fill_opacity=0.92, stroke_width=0)
        t2_fill.align_to(t2_bg, LEFT)
        t2_head = VGroup(t2_lbl, t2_date)
        t2_lbl.align_to(t2_bg, RIGHT)
        t2_date.align_to(t2_bg, LEFT)
        t2_head.next_to(t2_bg, DOWN, buff=0.14)
        track2 = VGroup(t2_bg, t2_fill, t2_head)

        tracks = VGroup(track1, track2).arrange(DOWN, buff=0.26, aligned_edge=RIGHT)

        # Highlighted overlap scanner window + live vertical scan laser
        ov_left = float(t1_fill.get_left()[0])
        ov_right = float(t2_fill.get_right()[0])
        ov_w = max(1.4, ov_right - ov_left)
        ov_h = float(t1_bg.get_top()[1] - t2_bg.get_bottom()[1]) + 0.16
        ov_band = RoundedRectangle(
            corner_radius=0.10,
            width=ov_w,
            height=ov_h,
            fill_color=GOLD,
            fill_opacity=0.20,
            stroke_color=GOLD,
            stroke_width=2.8,
        )
        ov_band.next_to([(ov_left + ov_right) / 2.0, (float(t1_bg.get_top()[1]) + float(t2_bg.get_bottom()[1])) / 2.0, 0], ORIGIN, buff=0)
        scan_beam = Line(
            [ov_band.get_x(), ov_band.get_top()[1], 0],
            [ov_band.get_x(), ov_band.get_bottom()[1], 0],
            color=CREAM,
            stroke_width=3.2,
            stroke_opacity=0.85,
        )
        # Month grid ticks inside overlap window
        ov_ticks = VGroup(*[
            DashedLine(
                [ov_left + k * (ov_w / 4.0), ov_band.get_top()[1], 0],
                [ov_left + k * (ov_w / 4.0), ov_band.get_bottom()[1], 0],
                color=GOLD,
                stroke_width=1.4,
                stroke_opacity=0.45,
                dash_length=0.08,
            )
            for k in (1, 2, 3)
        ])

        ov_num = bignum("4–5", size=68, color=GOLD)
        ov_unit = ar_title("أشهر تداخل زمني مشترك", size=40, color=CREAM, max_width=7.8, alignment="RIGHT", max_lines=1, strict_single_line=True)
        callout = rtl_row(_accent_rail(1.02, GOLD, width=0.11), ov_num, ov_unit, buff=0.28)
        callout_wrap = VGroup(_hairline(11.10, GOLD, 0.40), callout).arrange(DOWN, buff=0.22, aligned_edge=RIGHT)

        body = VGroup(VGroup(ov_band, ov_ticks, tracks, scan_beam), callout_wrap).arrange(DOWN, buff=0.34, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.18)

        _attach_scan_line(self, scan_beam, axis="x", span=ov_w - 0.35, speed=1.45)
        _attach_pulse_glow(self, ov_band, base_op=0.65, amp=0.25, freq=2.0)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s38.adviser"),
                (track1, "right", "s38.adviser"),
                (track2, "right", "s38.idea"),
                (VGroup(ov_band, ov_ticks, scan_beam, callout_wrap), "zoom", "s38.badge"),
            ],
        )


# ------------------------------------------------------------------ S39


class S39Study133(ShotScene):
    """Layered 133-Page Dossier Binder with 'غير منشور' Stamp & Audit Laser vs June 2026 Folder."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "ch08_10/paper_stack.jpg",
            focus=(0.45, 0.5),
            darken=0.54,
            tint=0.36,
            flip=True,
            sat=0.78,
            blur=2.8,
            scrims=(
                ("left", 0.90, 0.58),
                ("right", 0.88, 0.56),
                ("top", 0.88, 0.48),
                ("bottom", 0.90, 0.52),
            ),
            glow=(0.72, 0.45, (255, 190, 90), 22),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "وثيقتان بلا نص منشور",
            accent=GOLD,
            title_size=48,
        )

        # Concrete Visual Object on RIGHT: 3D Stacked 133-Page Official Dossier Binder
        page_back2 = _offset(RoundedRectangle(corner_radius=0.14, width=5.35, height=4.15, fill_color="#3A2A60", fill_opacity=0.78, stroke_color=GOLD, stroke_width=1.4, stroke_opacity=0.45), LEFT * 0.16 + DOWN * 0.14)
        page_back1 = _offset(RoundedRectangle(corner_radius=0.14, width=5.35, height=4.15, fill_color="#2B1C50", fill_opacity=0.88, stroke_color=GOLD, stroke_width=1.6, stroke_opacity=0.60), LEFT * 0.08 + DOWN * 0.07)
        cover = RoundedRectangle(corner_radius=0.16, width=5.35, height=4.15, fill_color=_SURFACE_DARK, fill_opacity=0.95, stroke_color=GOLD, stroke_width=3.2)
        spine = Rectangle(width=0.22, height=4.15, fill_color=GOLD, fill_opacity=0.92, stroke_width=0).align_to(cover, RIGHT)
        rings = VGroup(*[
            RoundedRectangle(corner_radius=0.04, width=0.28, height=0.10, fill_color=CREAM, fill_opacity=0.85, stroke_width=0)
            .next_to([cover.get_right()[0] - 0.11, cover.get_center()[1] + y, 0], ORIGIN, buff=0)
            for y in (-1.2, -0.4, 0.4, 1.2)
        ])

        r_hero = ar_title(
            FEASIBILITY_STUDY_PAGES_AR,
            size=56,
            color=GOLD,
            max_width=4.5,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        r_b1 = _bullet_line("بلا نص منشور", CORAL, max_width=4.5, size=38)
        r_b2 = _bullet_line("النشر للتحقق", GOLD, max_width=4.5, size=38)
        cover_content = rtl_stack(r_hero, _hairline(4.2, GOLD, 0.5), r_b1, r_b2, buff=0.22, aligned_edge=RIGHT)
        cover_content.next_to(cover.get_center() + LEFT * 0.18 + UP * 0.44, ORIGIN, buff=0)

        # Crisp red/coral stamp badge at bottom-left of dossier cover (full 38pt, clear gap)
        stamp_box = RoundedRectangle(corner_radius=0.08, width=3.15, height=0.72, fill_color="#3A1025", fill_opacity=0.92, stroke_color=CORAL, stroke_width=2.6)
        stamp_txt = ar_title("غير منشور", size=38, color=CORAL, max_width=2.85, alignment="CENTER", max_lines=1, strict_single_line=True).next_to(stamp_box, ORIGIN, buff=0)
        stamp = _offset(VGroup(stamp_box, stamp_txt).align_to(cover, LEFT).align_to(cover, DOWN), RIGHT * 0.28 + UP * 0.22)

        # Live audit scanner beam sweeping vertically across dossier
        dossier_scan = Line(
            [cover.get_left()[0] + 0.18, cover.get_center()[1], 0],
            [cover.get_right()[0] - 0.30, cover.get_center()[1], 0],
            color=TEAL,
            stroke_width=2.6,
            stroke_opacity=0.65,
        )
        dossier_prop = VGroup(page_back2, page_back1, cover, spine, rings, cover_content, stamp, dossier_scan)

        # Concrete Visual Object on LEFT: Secondary Official Folder Tab Prop ("دراسة 2026")
        folder_tab = RoundedRectangle(corner_radius=0.10, width=2.10, height=0.46, fill_color=TEAL, fill_opacity=0.88, stroke_width=0)
        folder_body = RoundedRectangle(corner_radius=0.16, width=4.85, height=3.65, fill_color=_SURFACE_CARD, fill_opacity=0.92, stroke_color=TEAL, stroke_width=2.6)
        folder_tab.align_to(folder_body, RIGHT).next_to(folder_body, UP, buff=-0.10)
        l_hero = ar_title("دراسة 2026", size=46, color=TEAL, max_width=4.2, alignment="RIGHT", max_lines=1, strict_single_line=True)
        l_b1 = _bullet_line("دراسة حكومية", TEAL, max_width=4.2, size=38)
        l_b2 = _bullet_line("جهة متخصصة", GOLD, max_width=4.2, size=38)
        f_content = rtl_stack(l_hero, _hairline(3.9, TEAL, 0.5), l_b1, l_b2, buff=0.30, aligned_edge=RIGHT).next_to(folder_body, ORIGIN, buff=0)
        folder_prop = VGroup(folder_tab, folder_body, f_content)

        split = rtl_row(dossier_prop, folder_prop, buff=0.44, aligned_edge=DOWN)
        grid.place_in_body(split, header_mob=hdr, gap=0.18)

        _attach_scan_line(self, dossier_scan, axis="y", span=3.2, speed=1.35)
        _attach_pulse_glow(self, stamp_box, base_op=0.75, amp=0.22, freq=2.6)
        _attach_float(self, folder_prop, amp=0.032, freq=1.4, phase=1.2)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s39.feasibility"),
                (folder_prop, "right", "s39.feasibility"),
                (dossier_prop, "zoom", "s39.hero"),
            ],
        )


# ------------------------------------------------------------------ S40


class S40TwoStories(ShotScene):
    """Dual Broadcast Split-Screen: uniform 2:3 portraits + live audio-spectrum waveforms & VS badge."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "greenzone.jpg",
            focus=(0.5, 0.5),
            darken=0.54,
            tint=0.34,
            sat=0.86,
            blur=2.4,
            scrims=(("bottom", 0.90, 0.52), ("top", 0.86, 0.48)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "روايتان لولادة الوزارة",
            accent=GOLD,
            title_size=48,
        )

        darraji_p, tamimi_p = portrait_pair_uniform(
            ["darraji", "tamimi"],
            width=2.14,
            height=3.21,
            border=GOLD,
            border_width=10,
        )

        # Right half: Mohammed al-Darraji + live broadcast waveform
        r_name = ar_title("محمد الدراجي", size=42, color=TEAL, max_width=5.30, alignment="RIGHT", max_lines=1, strict_single_line=True)
        r_tag = ar_title("الأولى", size=40, color=TEAL, max_width=3.05, alignment="RIGHT", max_lines=1, strict_single_line=True)
        r_text = ar_title("سنة ونصف", size=38, color=CREAM, max_width=3.05, alignment="RIGHT", max_lines=1, strict_single_line=True)
        r_wave = _audio_waveform(self, TEAL, width=2.45, bars=9, phase_offset=0.0)
        r_note = rtl_stack(r_tag, _hairline(2.55, TEAL, 0.55), r_text, r_wave, buff=0.22, aligned_edge=RIGHT)
        r_pair = rtl_row(darraji_p, r_note, buff=0.14)
        right_half = rtl_stack(r_name, r_pair, buff=0.16, aligned_edge=RIGHT)

        # Central VS conflict divider with glowing emblem
        sep_top = _accent_rail(1.65, GOLD, width=0.04).set_fill(opacity=0.55)
        vs_circle = Circle(radius=0.34, fill_color=_SURFACE_DARK, fill_opacity=0.96, stroke_color=GOLD, stroke_width=2.8)
        vs_txt = bignum("VS", size=38, color=GOLD).next_to(vs_circle, ORIGIN, buff=0)
        vs_badge = VGroup(vs_circle, vs_txt)
        sep_bot = _accent_rail(1.65, GOLD, width=0.04).set_fill(opacity=0.55)
        sep = VGroup(sep_top, vs_badge, sep_bot).arrange(DOWN, buff=0.10)

        # Left half: Riyad al-Tamimi + live broadcast waveform
        l_name = ar_title("رياض التميمي", size=42, color=VIOLET, max_width=5.30, alignment="RIGHT", max_lines=1, strict_single_line=True)
        l_tag = ar_title("الثانية", size=40, color=VIOLET, max_width=3.05, alignment="RIGHT", max_lines=1, strict_single_line=True)
        l_text = ar_title("حصة خدمات", size=38, color=CREAM, max_width=3.05, alignment="RIGHT", max_lines=1, strict_single_line=True)
        l_wave = _audio_waveform(self, VIOLET, width=2.45, bars=9, phase_offset=1.7)
        l_note = rtl_stack(l_tag, _hairline(2.55, VIOLET, 0.55), l_text, l_wave, buff=0.22, aligned_edge=RIGHT)
        l_pair = rtl_row(tamimi_p, l_note, buff=0.18)
        left_half = rtl_stack(l_name, l_pair, buff=0.16, aligned_edge=RIGHT)

        split = rtl_row(right_half, sep, left_half, buff=0.16, aligned_edge=DOWN)
        grid.place_in_body(split, header_mob=hdr, gap=0.12)

        _attach_pulse_glow(self, vs_circle, base_op=0.80, amp=0.18, freq=2.4)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s40.vs"),
                (sep, "grow", "s40.vs"),
                (r_name, "right", "s40.darraji"),
                (darraji_p, "right", "s40.darraji"),
                (r_note, "up", "s40.right_words"),
                (l_name, "grow", "s40.left_words"),
                (tamimi_p, "grow", "s40.left_words"),
                (l_note, "up", "s40.left_words"),
            ],
        )


# ------------------------------------------------------------------ S41


class S41BothExplain(ShotScene):
    """Animated Overlapping Venn Convergence Diagram: technical prep + political allocation."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "ch02_04/boardroom.jpg",
            crop=(0.18, 0.26, 0.82, 0.96),
            focus=(0.5, 0.62),
            darken=0.54,
            tint=0.34,
            sat=0.60,
            scrims=(
                ("top", 0.86, 0.48),
                ("bottom", 0.90, 0.52),
                ("left", 0.72, 0.48),
                ("right", 0.72, 0.48),
            ),
            glow=(0.5, 0.58, (255, 190, 90), 30),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الروايتان يمكن أن تجتمعا",
            accent=GOLD,
            title_size=48,
        )

        # Concrete Visual Object in Center: Overlapping Glowing Venn Convergence Rings
        ring_r = _offset(Circle(radius=0.92, fill_color=TEAL, fill_opacity=0.16, stroke_color=TEAL, stroke_width=3.0), RIGHT * 0.48)
        ring_l = _offset(Circle(radius=0.92, fill_color=GOLD, fill_opacity=0.16, stroke_color=GOLD, stroke_width=3.0), LEFT * 0.48)
        core_dot = Dot(radius=0.12, color=CREAM)
        core_halo = Circle(radius=0.26, stroke_color=GOLD, stroke_width=2.2, stroke_opacity=0.72, fill_color=GOLD, fill_opacity=0.22)
        venn_prop = VGroup(ring_r, ring_l, core_halo, core_dot)

        # Primary RIGHT (TEAL)
        r_head = ar_title("تحضير مسبق", size=42, color=TEAL, max_width=4.05, alignment="RIGHT", max_lines=1, strict_single_line=True)
        r_b1 = _bullet_line("دراسة مسبقة", TEAL, max_width=4.05, size=38)
        r_b2 = _bullet_line("نشر الوثيقة", TEAL, max_width=4.05, size=38)
        r_stack = rtl_stack(r_head, _hairline(3.6, TEAL, 0.5), r_b1, r_b2, buff=0.26, aligned_edge=RIGHT)
        right_col = rtl_row(_accent_rail(float(r_stack.height) + 0.16, TEAL, width=0.10), r_stack, buff=0.18)

        # Secondary LEFT (GOLD)
        l_head = ar_title("حصة سياسية", size=42, color=GOLD, max_width=4.05, alignment="RIGHT", max_lines=1, strict_single_line=True)
        l_b1 = _bullet_line("تحالف خدمات", GOLD, max_width=4.05, size=38)
        l_b2 = _bullet_line("سؤال مفتوح", GOLD, max_width=4.05, size=38)
        l_stack = rtl_stack(l_head, _hairline(3.6, GOLD, 0.5), l_b1, l_b2, buff=0.26, aligned_edge=RIGHT)
        left_col = rtl_row(_accent_rail(float(l_stack.height) + 0.16, GOLD, width=0.09), l_stack, buff=0.18)

        split = rtl_row(right_col, venn_prop, left_col, buff=0.18)
        bottom = _takeaway_strip("الفيصل: نشر دراسة الجدوى كاملة", GOLD, width=11.10)
        body = rtl_stack(split, bottom, buff=0.34, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.20)

        _attach_pulse_glow(self, core_halo, base_op=0.72, amp=0.24, freq=2.6)
        _attach_float(self, venn_prop, amp=0.035, freq=1.4)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s41.verdict"),
                (right_col, "right", "s41.right"),
                (venn_prop, "grow", "s41.verdict"),
                (left_col, "up", "s41.left"),
                (bottom, "up", "s41.left"),
            ],
        )
        _play_rehook_beat(
            self,
            "rehook.ch06_budget_stakes",
            "بس قبل لا نحكم على ولادة الوزارة",
            word_timestamps=None,
        )


# ------------------------------------------------------------------ S42


class S42VoteFirstMinister(ShotScene):
    """Al-Darraji portrait on RIGHT + Parliament Confidence Vote Hemicycle Widget on LEFT."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "seats.jpg",
            focus=(0.5, 0.42),
            darken=0.52,
            tint=0.36,
            sat=0.65,
            blur=2.0,
            scrims=(("top", 0.86, 0.48), ("bottom", 0.88, 0.50), ("left", 0.78, 0.50)),
            glow=(0.5, 0.45, (240, 180, 41), 28),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "محمد الدراجي أول وزير",
            accent=GOLD,
            title_size=48,
        )

        portrait = framed_portrait_clean(
            "darraji",
            width=2.80,
            height=4.20,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.20),
        )

        # Concrete Visual Object on LEFT: Parliament Confidence Hemicycle Meter
        hemi_arcs = VGroup(
            Arc(radius=0.86, start_angle=0.08, angle=math.pi - 0.16, stroke_color=TEAL, stroke_width=7.0, stroke_opacity=0.92),
            Arc(radius=0.64, start_angle=0.10, angle=math.pi - 0.20, stroke_color=GOLD, stroke_width=5.5, stroke_opacity=0.85),
            Arc(radius=0.42, start_angle=0.14, angle=math.pi - 0.28, stroke_color=TEAL, stroke_width=4.0, stroke_opacity=0.72),
        )
        podium = RoundedRectangle(corner_radius=0.05, width=0.46, height=0.20, fill_color=GOLD, fill_opacity=0.92, stroke_width=0).next_to([0, 0.10, 0], ORIGIN, buff=0)
        hemi_widget = VGroup(hemi_arcs, podium)

        date_title = ar_title("15 تشرين الأول 2026", size=44, color=GOLD, max_width=5.5, alignment="RIGHT", max_lines=1, strict_single_line=True)
        top_widget_row = rtl_row(date_title, hemi_widget, buff=0.26)

        p1 = _bullet_line("نال الثقة بالبرلمان", GOLD, max_width=7.6, size=40)
        p2 = _bullet_line("أول وزير للحوكمة الرقمية", TEAL, max_width=7.6, size=38)

        # Confidence status bar
        conf_track = RoundedRectangle(corner_radius=0.07, width=7.2, height=0.18, fill_color="#2A1C4E", fill_opacity=0.88, stroke_width=0)
        conf_fill = RoundedRectangle(corner_radius=0.07, width=5.70, height=0.18, fill_color=TEAL, fill_opacity=0.94, stroke_width=0).align_to(conf_track, RIGHT)
        conf_ln = Line(conf_fill.get_right() + LEFT * 0.05, conf_fill.get_left() + RIGHT * 0.05, stroke_opacity=0)
        conf_pkts = _attach_flow_packets(self, conf_ln, color=GOLD, count=2, radius=0.048, speed=0.55)
        conf_bar = VGroup(conf_track, conf_fill, conf_ln, conf_pkts)

        col = rtl_stack(top_widget_row, _hairline(7.3, GOLD, 0.48), p1, p2, conf_bar, buff=0.28, aligned_edge=RIGHT)
        grid.speaker_split(portrait, col, portrait_side="RIGHT", buff=0.48, header_mob=hdr, gap=0.16)

        _attach_pulse_glow(self, hemi_arcs[0], base_op=0.82, amp=0.16, freq=2.4)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s42.vote"),
                (portrait, "right", "s42.minister"),
                (top_widget_row, "grow", "s42.box"),
                (VGroup(p1, p2, conf_bar), "up", "s42.box"),
            ],
        )


# ------------------------------------------------------------------ S43


class S43CvMinistries(ShotScene):
    """Minister portrait on RIGHT paired with Connected Vertical Career-Node Track (BiDi-safe years)."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "baghdad_medical.jpg",
            focus=(0.5, 0.45),
            darken=0.54,
            tint=0.36,
            sat=0.76,
            blur=2.4,
            scrims=(
                ("left", 0.88, 0.58),
                ("bottom", 0.88, 0.48),
                ("top", 0.86, 0.46),
            ),
            glow=(0.78, 0.42, (240, 180, 41), 28),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "سيرة محمد الدراجي",
            accent=GOLD,
            title_size=48,
        )

        portrait = framed_portrait_clean(
            "darraji",
            width=2.80,
            height=4.20,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.20),
        )
        speaker_name = ar_title("محمد صاحب الدراجي", size=46, color=GOLD, max_width=7.6, alignment="RIGHT", max_lines=1, strict_single_line=True)

        def _cv_station(year_txt: str, role_txt: str, accent: str) -> tuple[VGroup, Dot]:
            node_halo = Circle(radius=0.16, stroke_color=accent, stroke_width=2.4, stroke_opacity=0.70, fill_color=accent, fill_opacity=0.18)
            node_dot = Dot(radius=0.08, color=accent).next_to(node_halo, ORIGIN, buff=0)
            node_grp = VGroup(node_halo, node_dot)
            y_mob = bignum(year_txt, size=38, color=accent)
            y_pill = RoundedRectangle(
                corner_radius=0.08,
                width=max(2.15, float(y_mob.width) + 0.36),
                height=max(0.64, float(y_mob.height) + 0.24),
                fill_color=_SURFACE_CARD,
                fill_opacity=0.92,
                stroke_color=accent,
                stroke_width=2.0,
            )
            y_mob.next_to(y_pill, ORIGIN, buff=0)
            y_badge = VGroup(y_pill, y_mob)
            r_mob = ar_title(role_txt, size=38, color=CREAM, max_width=5.1, alignment="RIGHT", max_lines=1, strict_single_line=True)
            row = rtl_row(node_grp, y_badge, r_mob, buff=0.18)
            return row, node_dot

        row1, d1 = _cv_station("2001", "ماجستير تقنية لندن", TEAL)
        row2, d2 = _cv_station(ar_date_range("2010", "2014"), "وزير الإعمار", GOLD)
        row3, d3 = _cv_station(ar_date_range("2015", "2016"), "وزير الصناعة", CORAL)

        rows_stack = rtl_stack(row1, row2, row3, buff=0.34, aligned_edge=RIGHT)
        col = rtl_stack(speaker_name, _hairline(7.3, GOLD, 0.45), rows_stack, buff=0.28, aligned_edge=RIGHT)
        grid.speaker_split(portrait, col, portrait_side="RIGHT", buff=0.48, header_mob=hdr, gap=0.18)

        # Connected vertical spine linking the 3 career nodes with glowing progression pulses
        spine_line = Line(d1.get_center(), d3.get_center(), color=GOLD, stroke_width=3.0, stroke_opacity=0.62)
        spine_pkts = _attach_flow_packets(self, spine_line, color=TEAL, count=2, radius=0.055, speed=0.48)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s43.name"),
                (portrait, "right", "s43.masters"),
                (speaker_name, "right", "s43.masters"),
                (VGroup(spine_line, spine_pkts), "create", "s43.masters"),
                (row1, "right", "s43.masters"),
                (row2, "right", "s43.reconstruction"),
                (row3, "right", "s43.industry"),
            ],
        )


# ------------------------------------------------------------------ S44


class S44CvVerdict(ShotScene):
    """Al-Darraji portrait + Dual Traditional-vs-Digital Readiness Meter & institutional posts."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "steel.jpg",
            focus=(0.5, 0.42),
            darken=0.54,
            tint=0.36,
            sat=0.72,
            blur=2.8,
            scrims=(
                ("top", 0.88, 0.48),
                ("bottom", 0.90, 0.52),
                ("right", 0.84, 0.52),
                ("left", 0.86, 0.54),
            ),
            glow=(0.5, 0.30, (240, 180, 41), 18),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "تكفي السيرة لقيادة التحول؟",
            accent=GOLD,
            title_size=48,
        )

        portrait = framed_portrait_clean(
            "darraji",
            width=2.80,
            height=4.20,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.20),
        )
        speaker_name = ar_title("محمد صاحب الدراجي", size=46, color=GOLD, max_width=7.6, alignment="RIGHT", max_lines=1, strict_single_line=True)
        p1 = _bullet_line("هيئة التصنيع الحربي (أُلغي)", CORAL, max_width=7.6, size=38)
        p2 = _bullet_line("مستشار السوداني (2025)", TEAL, max_width=7.6, size=38)

        # Concrete Visual Object: Dual Readiness Meter (Ministerial Experience vs Digital File)
        def _meter_row(label: str, frac: float, col: str, tag: str) -> VGroup:
            lbl = ar_title(label, size=38, color=CREAM, max_width=3.6, alignment="RIGHT", max_lines=1, strict_single_line=True)
            tr = RoundedRectangle(corner_radius=0.06, width=3.15, height=0.22, fill_color="#2A1C4E", fill_opacity=0.90, stroke_color=col, stroke_width=1.4, stroke_opacity=0.55)
            fl = RoundedRectangle(corner_radius=0.06, width=max(0.32, 3.15 * frac), height=0.22, fill_color=col, fill_opacity=0.95, stroke_width=0).align_to(tr, RIGHT)
            tg = bignum(tag, size=38, color=col)
            return rtl_row(lbl, VGroup(tr, fl), tg, buff=0.18)

        m_exp = _meter_row("خبرة وزارية", 0.85, GOLD, "عالية")
        m_dig = _meter_row("تحول رقمي", 0.22, CORAL, "؟")
        meters = rtl_stack(m_exp, m_dig, buff=0.20, aligned_edge=RIGHT)

        col = rtl_stack(
            speaker_name,
            _hairline(7.3, GOLD, 0.45),
            p1,
            p2,
            _hairline(7.3, CORAL, 0.42),
            meters,
            buff=0.24,
            aligned_edge=RIGHT,
        )
        grid.speaker_split(portrait, col, portrait_side="RIGHT", buff=0.48, header_mob=hdr, gap=0.16)

        _attach_pulse_glow(self, m_dig[2], base_op=0.80, amp=0.18, freq=2.8)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s44.digital"),
                (portrait, "right", "s44.digital"),
                (speaker_name, "right", "s44.digital"),
                (p1, "right", "s44.military"),
                (p2, "up", "s44.adviser"),
                (meters, "grow", "s44.adviser"),
            ],
        )
