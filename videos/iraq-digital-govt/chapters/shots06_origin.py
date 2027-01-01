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

from episode_facts import (
    ALDARRAJI_ADVISOR_TENURE_AR,
    FEASIBILITY_STUDY_PAGES_AR,
    PARLIAMENT_VOTE_DATE_AR,
    STUDY_START_APPROX_DATE_AR,
    STUDY_START_APPROX_LABEL_AR,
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
    Indicate,
    LaggedStart,
    Line,
    RoundedRectangle,
    ShowPassingFlash,
    VGroup,
    Wiggle,
)

from chapters._helpers import (
    CH05_PLATES,
    ar_title,
    ar_scaled,
    framed_portrait_clean,
    rtl_grid,
    rtl_row,
    rtl_stack,
)
from chapters._helpers import (
    cine_cued_hud as cine,
)
from components import C, ShotScene
from components.arabic import ar_body_line, ar_date_range
from components.badges import bignum
from components.cards import layout_portrait_shot as _layout_portrait_shot
from components.charts import rtl_bar_track
from components.layout import (
    bullet_line as _ch06_bullet_line,
    divider,
    scaled_bullet_line as _bullet_scaled,
    takeaway_strip,
)
from components.shot_helpers import (
    attach_fg_flow_packets,
    attach_fg_pulse,
    attach_fg_scan_line,
    attach_fg_updater,
)
from components.three_d import (
    _apply_tilt,
    _faceted_prism,
    _resolve_high_contrast_rim,
    dossier_3d,
    frame_3d_safe,
    pedestal_3d,
)
from components.tokens import SIZE, ui_color as _ui_color
from components.badges import CORAL, GOLD, SKY, TEAL, VIOLET

CREAM = C.CREAM
_SURFACE_DARK = C.PANEL_DARK
_SURFACE_CARD = C.PANEL_SURFACE


def parliament_hemicycle_3d(
    *,
    present_ratio: float = 261.0 / 329.0,
    radius: float = 1.60,
    present_color: str = C.TEAL,
    absent_color: str = C.CORAL,
    podium_color: str = C.GOLD,
    tilt_deg=(18, 0),
    bg: str = C.BG,
):
    """3D tiered semi-circular parliament hemicycle chamber with central podium dais."""
    import math as _math

    safe_pres = _ui_color(present_color, bg)
    safe_abs = _ui_color(absent_color, bg)
    safe_pod = _ui_color(podium_color, bg)
    r_base = max(0.75, float(radius))

    dais = pedestal_3d(
        width=r_base * 2.15,
        height=0.14,
        depth=0.52,
        color=C.SURFACE_ELEVATED,
        top_color=safe_pod,
        top_height=0.04,
        tilt_deg=(0, 0),
        bg=bg,
    )
    dais.move_to([0.0, -0.14, 0.0])

    podium = _faceted_prism(
        [r_base * 0.42, 0.22, 0.26],
        safe_pod,
        fill_opacity=0.96,
        edge_color=_resolve_high_contrast_rim(C.CREAM, safe_pod, bg),
        edge_stroke_width=1.1,
        edge_stroke_opacity=0.90,
        top_lift=0.22,
    )
    podium.move_to([0.0, 0.06, 0.10])

    tiers = (
        (r_base * 0.56, 9, 0.16),
        (r_base * 0.80, 13, 0.22),
        (r_base * 1.04, 17, 0.28),
    )
    total_seats = sum(n for _, n, _ in tiers)
    present_n = max(0, min(total_seats, int(round(total_seats * float(present_ratio)))))
    seat_blocks = VGroup()
    seat_idx = 0
    for tr, count, tier_h in tiers:
        for i in range(count):
            ang = _math.pi * (i / max(1, count - 1))
            sx = tr * _math.cos(ang)
            sy = tr * _math.sin(ang) * 0.62 + 0.10
            is_pres = seat_idx < present_n
            scol = safe_pres if is_pres else safe_abs
            seat = _faceted_prism(
                [0.14, tier_h, 0.14],
                scol,
                fill_opacity=0.95 if is_pres else 0.72,
                edge_color=_resolve_high_contrast_rim(C.CREAM, scol, bg),
                edge_stroke_width=0.75,
                edge_stroke_opacity=0.85,
                top_lift=0.24,
            )
            seat.move_to([sx, sy, 0.04 + tier_h * 0.25])
            seat_blocks.add(seat)
            seat_idx += 1

    mob = VGroup(dais, seat_blocks, podium)
    _apply_tilt(mob, tilt_deg)
    frame_3d_safe(mob)
    mob.dais = dais
    mob.podium = podium
    mob.seats = seat_blocks
    return mob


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

            attach_fg_updater(scene, bar, _make_upd(st), kind="waveform")
    return grp


# ------------------------------------------------------------------ S37



def framed_portrait_pair(
    names_or_keys,
    width: float | None = None,
    height: float | None = None,
    *,
    border: str = C.GOLD,
    borders=None,
    border_width: int = 10,
    radius: int = 44,
    focus: tuple[float, float] = (0.5, 0.22),
    people_dir=None,
):
    """Build multiple framed 2:3 person portraits with guaranteed identical width and height."""
    from components.realmedia import (
        DEFAULT_PORTRAIT_PAIR_HEIGHT,
        DEFAULT_PORTRAIT_PAIR_WIDTH,
        enforce_uniform_portrait_dimensions,
        framed_portrait,
        resolve_portrait_dimensions,
    )

    eff_w, eff_h = resolve_portrait_dimensions(
        width,
        height,
        default_width=DEFAULT_PORTRAIT_PAIR_WIDTH,
        default_height=DEFAULT_PORTRAIT_PAIR_HEIGHT,
    )
    keys = list(names_or_keys)
    border_list = list(borders) if borders is not None else [border] * len(keys)
    if len(border_list) != len(keys):
        raise ValueError("`borders` length must match `names_or_keys` length.")
    portraits = [
        framed_portrait(
            k,
            width=eff_w,
            height=eff_h,
            border=b,
            border_width=border_width,
            radius=radius,
            focus=focus,
            people_dir=people_dir,
        )
        for k, b in zip(keys, border_list)
    ]
    return enforce_uniform_portrait_dimensions(portraits, width=eff_w, height=eff_h)


def portrait_pair_uniform(
    person_keys: list[str] | tuple[str, ...],
    width: float = 2.6,
    height: float = 3.9,
    *,
    border: str = GOLD,
    border_width: int = 10,
):
    """Render multiple 2:3 people portraits in the same shot with identical dimensions and clean borders."""
    from components.realmedia import enforce_uniform_portrait_dimensions

    bw = max(8, int(border_width))
    pair = framed_portrait_pair(
        list(person_keys),
        width=width,
        height=height,
        border=border,
        border_width=bw,
    )
    enforce_uniform_portrait_dimensions(list(pair), width=width, height=height)
    return pair


class S37Timeline(ShotScene):
    """80%-width RTL 4-milestone 3D institutional timeline with pedestals, icons, and live flow packets."""

    @staticmethod
    def _build_milestone_stage():
        from components.arabic import ar_paragraph
        from components.badges import fit_arabic_text
        from components.icons import load_icon
        from components.layout import centered_stack
        from components.three_d import block_3d, plinth_3d, tower_3d

        milestones = [
            (STUDY_START_APPROX_DATE_AR, STUDY_START_APPROX_LABEL_AR, GOLD, C.GOLD_LIGHT, 0.78, "file-earmark-text-fill"),
            ("أيلول 2025", "نهاية المستشارية", TEAL, C.TEAL_LIGHT, 1.12, "briefcase-fill"),
            ("حزيران 2026", "دراسة الجدوى", SKY, C.SKY_TINT, 1.48, "clipboard-data-fill"),
            (PARLIAMENT_VOTE_DATE_AR, "تصويت البرلمان", GOLD, C.GOLD_LIGHT, 1.88, "bank2"),
        ]
        cols, pedestals, beacons = [], [], []
        for date_txt, label_txt, accent, txt_col, pillar_h, icon_name in milestones:
            pillar = tower_3d(height=pillar_h, width=0.74, depth=0.40, color=accent, fill_opacity=0.94, tilt_deg=(16, -20))
            base = plinth_3d(width=1.42, color=accent, height=0.14, depth=0.44, fill_opacity=0.84, tilt_deg=(16, -20)).next_to(pillar, DOWN, buff=0.04)
            cap = block_3d(width=0.58, height=0.10, depth=0.34, color=C.GOLD_LIGHT if accent == GOLD else accent, fill_opacity=0.92, tilt_deg=(16, -20)).next_to(pillar, UP, buff=0.02)
            icon_mob = load_icon(icon_name, height=0.42, color=CREAM, bg=C.BG).next_to(cap, UP, buff=0.14)
            pedestal = VGroup(base, pillar, cap, icon_mob)
            date_mob = fit_arabic_text(date_txt, max_width=2.55, size=30, color=txt_col, bg=C.BG, max_lines=2, aligned_edge=ORIGIN, weight="BOLD")
            lbl_mob = ar_paragraph(label_txt, size=26, color=CREAM, max_width=2.55, alignment="CENTER", weight="Regular", line_buff=0.08)
            col = centered_stack(pedestal, centered_stack(date_mob, lbl_mob, buff=0.12), buff=0.20)
            col.pedestal, col.base, col.beacon = pedestal, base, icon_mob
            cols.append(col)
            pedestals.append(pedestal)
            beacons.append(icon_mob)

        stage = rtl_row(*cols, buff=0.26, aligned_edge=DOWN)
        ref_base = min((c.base for c in cols), key=lambda m: float(m.get_bottom()[1]))
        base_y = float(ref_base.get_bottom()[1])
        for c in cols:
            c.pedestal.align_to(ref_base, DOWN)
            c[1].next_to(c.base, DOWN, buff=0.24, coor_mask=[0, 1, 0])
        rail_y = base_y + 0.07
        conduit = Line([float(cols[0].base.get_center()[0]), rail_y, 0.0], [float(cols[-1].base.get_center()[0]), rail_y, 0.0], color=GOLD, stroke_width=4.0, stroke_opacity=0.80)
        return VGroup(conduit, stage), conduit, cols, pedestals, beacons

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s37_timeline_iraq_flag.jpg",
            focus=(0.5, 0.45),
            darken=0.20,
            tint=0.38,
            warm=0.04,
            sat=0.72,
            blur=2.6,
            scrims=(("top", 0.90, 0.55), ("bottom", 0.90, 0.55)),
            glow=(0.5, 0.70, (255, 170, 70), 18),
        )
        grid = rtl_grid()
        hdr = grid.header_zone("مسار تأسيس الوزارة", accent=GOLD, title_size=SIZE.main_title)
        full_stage, conduit, cols, pedestals, beacons = self._build_milestone_stage()
        grid.place_in_body(full_stage, header_mob=hdr, gap=0.24, fill_safe_width=True)
        conduit.put_start_and_end_on(
            [float(cols[0].base.get_center()[0]), float(cols[0].base.get_center()[1]), 0.0],
            [float(cols[-1].base.get_center()[0]), float(cols[-1].base.get_center()[1]), 0.0],
        )

        def go(scene):
            scene.play(
                ShowPassingFlash(conduit.copy().set_stroke(C.GOLD_LIGHT, width=6.0), time_width=0.45, run_time=0.95),
                LaggedStart(*[Indicate(p, color=GOLD, scale_factor=1.08) for p in pedestals], lag_ratio=0.16, run_time=0.95),
            )

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s37.road"),
                (conduit, "create", "s37.road"),
                (cols[0], "up", "s37.apr"),
                (cols[1], "up", "s37.sep"),
                (cols[2], "up", "s37.jun"),
                (cols[3], "up", "s37.oct"),
            ],
            motion=go,
            fg_motion=[
                ("flow", conduit, {"color": C.GOLD_LIGHT, "count": 4, "radius": 0.055, "speed": 0.36}),
                ("float", pedestals[0], {"amp": 0.025, "freq": 1.4, "phase": 0.0}),
                ("float", pedestals[1], {"amp": 0.025, "freq": 1.4, "phase": 0.8}),
                ("float", pedestals[2], {"amp": 0.025, "freq": 1.4, "phase": 1.6}),
                ("float", pedestals[3], {"amp": 0.025, "freq": 1.4, "phase": 2.4}),
                ("pulse", beacons[3], {"base_opacity": 0.88, "amp": 0.10, "freq": 2.2}),
            ],
        )


# ------------------------------------------------------------------ S38


class S38Overlap(ShotScene):
    """Interactive RTL Dual-Track Gantt Scheduler with animated overlap scanner beam (4-5 months)."""

    def _build_tracks(self, track_w: float = 11.10):
        t1_lbl = ar_title("مستشارية الدراجي", size=SIZE.h2, color=C.TEXT_SOFT, max_width=5.4, alignment="RIGHT", max_lines=1, strict_single_line=True, weight="BOLD")
        t1_date = ar_body_line("← حتى 9/2025", size=SIZE.body, color=C.TEAL_LIGHT, max_width=4.2, alignment="LEFT", strict_single_line=True)
        t1_bg = rtl_bar_track(track_w, 0.10, corner_radius=0.04)
        t1_fill = RoundedRectangle(corner_radius=0.04, width=track_w * 0.72, height=0.10, fill_color=TEAL, fill_opacity=0.92, stroke_width=0)
        t1_fill.align_to(t1_bg, RIGHT)
        t1_end_dot = Dot(radius=0.07, color=TEAL, fill_opacity=1.0).next_to(t1_fill.get_left(), ORIGIN, buff=0)
        t1_head = VGroup(t1_lbl, t1_date)
        t1_lbl.align_to(t1_bg, RIGHT)
        t1_date.align_to(t1_bg, LEFT)
        t1_head.next_to(t1_bg, UP, buff=0.16)
        track1 = VGroup(t1_head, t1_bg, t1_fill, t1_end_dot)

        t2_lbl = ar_title("نقاش الوزارة (تقديراً)", size=SIZE.h2, color=C.TEXT_SOFT, max_width=5.6, alignment="RIGHT", max_lines=1, strict_single_line=True, weight="BOLD")
        t2_date = ar_body_line("← من 5/2025", size=SIZE.body, color=C.GOLD_LIGHT, max_width=4.2, alignment="LEFT", strict_single_line=True)
        t2_bg = rtl_bar_track(track_w, 0.10, corner_radius=0.04)
        t2_fill = RoundedRectangle(corner_radius=0.04, width=track_w * 0.68, height=0.10, fill_color=GOLD, fill_opacity=0.92, stroke_width=0)
        t2_fill.align_to(t2_bg, LEFT)
        t2_start_dot = Dot(radius=0.07, color=GOLD, fill_opacity=1.0).next_to(t2_fill.get_right(), ORIGIN, buff=0)
        t2_head = VGroup(t2_lbl, t2_date)
        t2_lbl.align_to(t2_bg, RIGHT)
        t2_date.align_to(t2_fill, LEFT)
        t2_head.next_to(t2_bg, DOWN, buff=0.16)
        track2 = VGroup(t2_bg, t2_fill, t2_start_dot, t2_head)

        tracks = VGroup(track1, track2).arrange(DOWN, buff=0.26, aligned_edge=RIGHT)
        return tracks, track1, track2, t1_bg, t1_fill, t2_bg, t2_fill

    def _build_overlap_band(self, t1_bg, t1_fill, t2_bg, t2_fill):
        ov_left = float(t1_fill.get_left()[0])
        ov_right = float(t2_fill.get_right()[0])
        ov_w = max(1.4, ov_right - ov_left)
        ov_h = float(t1_bg.get_top()[1] - t2_bg.get_bottom()[1]) + 0.16
        ov_band = RoundedRectangle(
            corner_radius=0.10, width=ov_w, height=ov_h,
            fill_color=GOLD, fill_opacity=0.20, stroke_color=GOLD, stroke_width=2.8,
        )
        ov_band.next_to([(ov_left + ov_right) / 2.0, (float(t1_bg.get_top()[1]) + float(t2_bg.get_bottom()[1])) / 2.0, 0], ORIGIN, buff=0)
        scan_beam = Line(
            [ov_band.get_x(), ov_band.get_top()[1], 0],
            [ov_band.get_x(), ov_band.get_bottom()[1], 0],
            color=CREAM, stroke_width=3.2, stroke_opacity=0.85,
        )
        ov_ticks = VGroup(*[
            DashedLine(
                [ov_left + k * (ov_w / 4.0), ov_band.get_top()[1], 0],
                [ov_left + k * (ov_w / 4.0), ov_band.get_bottom()[1], 0],
                color=GOLD, stroke_width=1.4, stroke_opacity=0.45, dash_length=0.08,
            )
            for k in (1, 2, 3)
        ])
        ov_pre = ar_body_line("من", size=28, color=C.TEXT_SOFT, max_width=1.0, alignment="RIGHT", max_lines=1, strict_single_line=True, weight="NORMAL")
        ov_n1 = bignum("4", size=62, color=C.GOLD_LIGHT)
        ov_mid = ar_body_line("إلى", size=28, color=C.TEXT_SOFT, max_width=1.0, alignment="RIGHT", max_lines=1, strict_single_line=True, weight="NORMAL")
        ov_n2 = bignum("5", size=62, color=C.GOLD_LIGHT)
        ov_unit = ar_body_line("أشهر تداخل زمني مشترك", size=28, color=CREAM, max_width=6.8, alignment="RIGHT", max_lines=1, strict_single_line=True, weight="NORMAL")
        callout = rtl_row(divider(color=GOLD, width=0.045, height=0.92, orientation="v", style="bar", opacity=0.95), ov_pre, ov_n1, ov_mid, ov_n2, ov_unit, buff=0.20)
        callout_wrap = VGroup(divider(color=GOLD, width=11.10, opacity=0.40, stroke_width=1.6), callout).arrange(DOWN, buff=0.22, aligned_edge=RIGHT)
        return ov_band, ov_ticks, scan_beam, callout_wrap, ov_w

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "planning_desk.jpg", focus=(0.5, 0.45), darken=0.42, tint=0.44, sat=0.68, blur=3.2,
            scrims=(("top", 0.90, 0.52), ("bottom", 0.92, 0.54), ("left", 0.72, 0.48), ("right", 0.72, 0.48)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone("تداخل المستشارية والنقاش", accent=GOLD, title_size=SIZE.main_title)
        tracks, track1, track2, t1_bg, t1_fill, t2_bg, t2_fill = self._build_tracks()
        ov_band, ov_ticks, scan_beam, callout_wrap, ov_w = self._build_overlap_band(t1_bg, t1_fill, t2_bg, t2_fill)

        body = VGroup(VGroup(ov_band, ov_ticks, tracks, scan_beam), callout_wrap).arrange(DOWN, buff=0.34, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.18)
        attach_fg_scan_line(self, scan_beam, axis="x", span=ov_w - 0.35, speed=1.45)

        def go(scene):
            scene.play(
                Indicate(ov_band, color=GOLD, scale_factor=1.06, run_time=0.85),
                Circumscribe(callout_wrap, color=GOLD, fade_out=True, run_time=0.90),
            )

        cine(
            self, plate_mob,
            [
                (hdr, "right", "s38.adviser"),
                (track1, "right", "s38.adviser"),
                (track2, "right", "s38.idea"),
                (VGroup(ov_band, ov_ticks, scan_beam, callout_wrap), "zoom", "s38.badge"),
            ],
            motion=go,
            fg_motion=[("pulse", ov_band, {"base_opacity": 0.65, "amp": 0.25, "freq": 2.0})],
        )


# ------------------------------------------------------------------ S39


class S39Study133(ShotScene):
    """True-3D ISO A4 (1:1.414) 133-Page Dossier vs Portrait June 2026 Folder with flush-top alignment."""

    def _build_dossier_side(self):
        dossier_obj = dossier_3d(
            width=1.95, depth=0.28, cover_color=C.SURFACE, accent=GOLD, clause_lines=4, tilt_deg=(14, -20),
        )
        r_hero = ar_title(
            FEASIBILITY_STUDY_PAGES_AR, size=SIZE.card_title, color=C.GOLD_LIGHT,
            max_width=3.20, alignment="RIGHT", max_lines=1, strict_single_line=True,
        )
        r_b1 = _ch06_bullet_line("بلا نص منشور", CORAL, max_width=3.20, size=SIZE.body)
        r_b2 = _ch06_bullet_line("النشر للتحقق", GOLD, max_width=3.20, size=SIZE.body)
        stamp_txt = ar_title(
            "غير منشور", size=30, color=CORAL, max_width=2.60, alignment="RIGHT", max_lines=1, strict_single_line=True,
        )
        stamp = rtl_row(divider(color=CORAL, width=0.045, height=0.44, orientation="v", style="bar", opacity=0.95), stamp_txt, buff=0.14)
        r_text = rtl_stack(r_hero, divider(color=GOLD, width=2.90, opacity=0.50, stroke_width=1.6), r_b1, r_b2, stamp, buff=0.24, aligned_edge=RIGHT)
        return rtl_row(dossier_obj, r_text, buff=0.30, aligned_edge=ORIGIN), dossier_obj, stamp

    def _build_folder_side(self):
        folder_w = 2.00
        folder_h = round(folder_w * 1.414, 3)
        folder_body = RoundedRectangle(
            corner_radius=0.12, width=folder_w, height=folder_h,
            fill_color=_SURFACE_CARD, fill_opacity=0.94, stroke_color=TEAL, stroke_width=2.6,
        )
        folder_tab = RoundedRectangle(
            corner_radius=0.08, width=0.92, height=0.28, fill_color=TEAL, fill_opacity=0.90, stroke_width=0,
        ).next_to(folder_body, UP, buff=-0.06).align_to(folder_body, RIGHT)
        folder_lines = VGroup(*[
            Line(
                [folder_body.get_right()[0] - 0.24, folder_body.get_center()[1] + y, 0],
                [folder_body.get_left()[0] + 0.24 + (0.28 if idx == 3 else 0.0), folder_body.get_center()[1] + y, 0],
                color=TEAL, stroke_width=2.0, stroke_opacity=0.55,
            )
            for idx, y in enumerate((0.55, 0.15, -0.25, -0.65))
        ])
        folder_icon = VGroup(folder_tab, folder_body, folder_lines)
        l_hero = ar_title("دراسة 2026", size=SIZE.h2, color=C.TEAL_LIGHT, max_width=3.00, alignment="RIGHT", max_lines=1, strict_single_line=True)
        l_b1 = _ch06_bullet_line("دراسة حكومية", TEAL, max_width=3.00, size=SIZE.body)
        l_b2 = _ch06_bullet_line("جهة متخصصة", GOLD, max_width=3.00, size=SIZE.body)
        f_content = rtl_stack(l_hero, divider(color=TEAL, width=2.75, opacity=0.50, stroke_width=1.6), l_b1, l_b2, buff=0.24, aligned_edge=RIGHT)
        return rtl_row(folder_icon, f_content, buff=0.28, aligned_edge=ORIGIN), folder_icon, folder_tab

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "ch08_10/paper_stack.jpg", focus=(0.45, 0.5), darken=0.56, tint=0.36, flip=True, sat=0.78, blur=2.8,
            scrims=(("left", 0.90, 0.58), ("right", 0.88, 0.56), ("top", 0.88, 0.48), ("bottom", 0.90, 0.52)),
            glow=(0.72, 0.45, (255, 190, 90), 22),
        )
        grid = rtl_grid()
        hdr = grid.header_zone("وثيقتان بلا نص منشور", accent=GOLD, title_size=SIZE.main_title)
        dossier_prop, dossier_obj, stamp = self._build_dossier_side()
        folder_prop, folder_icon, folder_tab = self._build_folder_side()

        split = rtl_row(dossier_prop, folder_prop, buff=0.52, aligned_edge=ORIGIN)
        grid.place_in_body(split, header_mob=hdr, gap=0.26)
        scan_track = Line([dossier_obj.get_right()[0] - 0.25, dossier_obj.get_top()[1] - 0.35, 0], [dossier_obj.get_right()[0] - 0.25, dossier_obj.get_bottom()[1] + 0.35, 0], stroke_width=0, stroke_opacity=0.0)
        dossier_scan = Line([dossier_obj.get_left()[0] + 0.20, dossier_obj.get_bottom()[1] - 0.08, 0], [dossier_obj.get_right()[0] - 0.20, dossier_obj.get_bottom()[1] - 0.08, 0], stroke_width=0, stroke_opacity=0.0)
        dossier_prop.add(scan_track, dossier_scan)

        def go(scene):
            scene.play(
                Indicate(stamp, color=CORAL, scale_factor=1.08, run_time=0.85),
                Flash(dossier_obj.get_center(), color=GOLD, line_length=0.20, flash_radius=1.00, run_time=0.60),
            )

        cine(
            self, plate_mob,
            [(hdr, "right", "s39.feasibility"), (folder_prop, "right", "s39.beat1"), (dossier_prop, "zoom", "s39.hero")],
            motion=go,
            fg_motion=[
                ("float", dossier_obj, {"amp": 0.03, "freq": 1.4, "phase": 0.0}),
                ("float", folder_icon, {"amp": 0.03, "freq": 1.4, "phase": 1.2}),
                ("pulse", stamp[0], {"base_opacity": 0.84, "amp": 0.14, "freq": 2.4}),
                ("pulse", folder_tab, {"base_opacity": 0.82, "amp": 0.14, "freq": 2.0, "phase": 1.0}),
            ],
        )


# ------------------------------------------------------------------ S40


class S40TwoStories(ShotScene):
    """Dual Broadcast Split-Screen: large uniform 2:3 portraits + refined RTL labels & live audio waveforms."""

    def _build_speaker_panel(self, portrait, name: str, tag: str, body_txt: str, *, color: str, fg_color: str, phase: float, row_buff: float):
        n_mob = ar_title(name, size=SIZE.h2, color=fg_color, max_width=2.70, alignment="RIGHT", max_lines=1, strict_single_line=True, weight="BOLD")
        t_mob = ar_body_line(tag, size=30, color=fg_color, max_width=2.70, alignment="RIGHT", strict_single_line=True)
        b_mob = ar_body_line(body_txt, size=30, color=CREAM, max_width=3.00, alignment="RIGHT", strict_single_line=True)
        wave = _audio_waveform(self, color, width=2.10, bars=9, phase_offset=phase)
        note = rtl_stack(n_mob, divider(color=color, width=2.10, opacity=0.55, stroke_width=1.6), t_mob, b_mob, wave, buff=0.20, aligned_edge=RIGHT)
        return rtl_row(portrait, note, buff=row_buff), note, wave

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "greenzone.jpg", focus=(0.5, 0.5), darken=0.34, tint=0.40, sat=0.84, blur=2.6,
            scrims=(("bottom", 0.90, 0.52), ("top", 0.88, 0.48)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone("روايتان لتأسيس الوزارة", accent=GOLD, title_size=SIZE.main_title)
        darraji_p, tamimi_p = portrait_pair_uniform(["darraji", "tamimi"], width=2.04, height=3.06, border=GOLD, border_width=10)

        right_half, r_note, r_wave = self._build_speaker_panel(
            darraji_p, "محمد الدراجي", "الرواية الأولى", "تحضير سنة ونصف",
            color=TEAL, fg_color=C.TEAL_LIGHT, phase=0.0, row_buff=0.16,
        )
        left_half, l_note, l_wave = self._build_speaker_panel(
            tamimi_p, "رياض التميمي", "الرواية الثانية", "حصة خدمات",
            color=VIOLET, fg_color=C.TEXT_LAVENDER, phase=1.7, row_buff=0.18,
        )
        sep_top = divider(color=GOLD, width=0.035, height=1.20, orientation="v", style="bar", opacity=0.95)
        vs_txt = ar_body_line("مقابل", size=30, color=C.GOLD_LIGHT, max_width=1.40, alignment="CENTER", strict_single_line=True)
        sep_bot = divider(color=GOLD, width=0.035, height=1.20, orientation="v", style="bar", opacity=0.95)
        sep = VGroup(sep_top, vs_txt, sep_bot).arrange(DOWN, buff=0.18)

        split = rtl_row(right_half, sep, left_half, buff=0.28)
        y_top_body = float(hdr.get_bottom()[1]) - 0.62
        avail_h = max(1.0, y_top_body - grid.bottom_floor)
        if split.width > grid.width:
            split.scale_to_fit_width(grid.width)
        if split.height > avail_h:
            split.scale_to_fit_height(avail_h)
        split.next_to([0.0, (y_top_body + grid.bottom_floor) / 2.0, 0.0], ORIGIN, buff=0)
        attach_fg_pulse(self, vs_txt, base_opacity=0.84, amp=0.14, freq=2.4)

        def go(scene):
            scene.play(
                Wiggle(vs_txt, scale_value=1.12, rotation_angle=0.05, n_wiggles=2, run_time=0.85),
                LaggedStart(Indicate(r_note, color=TEAL, scale_factor=1.04), Indicate(l_note, color=GOLD, scale_factor=1.04), lag_ratio=0.20, run_time=0.90),
            )

        cine(
            self, plate_mob,
            [
                (hdr, "right", "s40.vs"), (sep, "grow", "s40.vs"),
                (darraji_p, "right", "s40.darraji"), (r_note, "up", "s40.right_words"),
                (tamimi_p, "grow", "s40.left_words"), (l_note, "up", "s40.left_words"),
            ],
            motion=go,
            fg_motion=[
                ("float", r_wave, {"amp": 0.025, "freq": 1.6, "phase": 0.0}),
                ("float", l_wave, {"amp": 0.025, "freq": 1.6, "phase": 1.4}),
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
            title_size=SIZE.main_title,
        )

        # Concrete Visual Object in Center: Overlapping Glowing Venn Convergence Rings
        ring_r = Circle(radius=0.92, fill_color=TEAL, fill_opacity=0.16, stroke_color=TEAL, stroke_width=3.0).next_to(RIGHT * 0.48, ORIGIN, buff=0)
        ring_l = Circle(radius=0.92, fill_color=GOLD, fill_opacity=0.16, stroke_color=GOLD, stroke_width=3.0).next_to(LEFT * 0.48, ORIGIN, buff=0)
        core_dot = Dot(radius=0.12, color=CREAM)
        core_halo = Circle(radius=0.26, stroke_color=C.GOLD_LIGHT, stroke_width=2.4, stroke_opacity=0.95, fill_color=GOLD, fill_opacity=0.22)
        venn_prop = VGroup(ring_r, ring_l, core_halo, core_dot)

        # Primary RIGHT (TEAL)
        r_head = ar_title("تحضير مسبق", size=SIZE.subhead, color=TEAL, max_width=4.05, alignment="RIGHT", max_lines=1, strict_single_line=True)
        r_b1 = _ch06_bullet_line("دراسة مسبقة", TEAL, max_width=4.05, size=SIZE.body)
        r_b2 = _ch06_bullet_line("نشر الوثيقة", TEAL, max_width=4.05, size=SIZE.body)
        r_stack = rtl_stack(r_head, divider(color=TEAL, width=3.6, opacity=0.5, stroke_width=1.6), r_b1, r_b2, buff=0.26, aligned_edge=RIGHT)
        right_col = rtl_row(divider(color=TEAL, width=0.10, height=float(r_stack.height) + 0.16, orientation="v", style="bar", opacity=0.95), r_stack, buff=0.18)

        # Secondary LEFT (GOLD)
        l_head = ar_title("حصة سياسية", size=SIZE.subhead, color=GOLD, max_width=4.05, alignment="RIGHT", max_lines=1, strict_single_line=True)
        l_b1 = _ch06_bullet_line("تحالف خدمات", GOLD, max_width=4.05, size=28)
        l_b2 = _ch06_bullet_line("سؤال مفتوح", GOLD, max_width=4.05, size=SIZE.body)
        l_stack = rtl_stack(l_head, divider(color=GOLD, width=3.6, opacity=0.5, stroke_width=1.6), l_b1, l_b2, buff=0.26, aligned_edge=RIGHT)
        left_col = rtl_row(divider(color=GOLD, width=0.09, height=float(l_stack.height) + 0.16, orientation="v", style="bar", opacity=0.95), l_stack, buff=0.18)

        split = rtl_row(right_col, venn_prop, left_col, buff=0.18)
        bottom = takeaway_strip("الفيصل: نشر دراسة الجدوى كاملة", GOLD, width=11.10)
        body = rtl_stack(split, bottom, buff=0.34, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.20)

        def go(scene):
            scene.play(
                Flash(core_halo.get_center(), color=GOLD, line_length=0.20, flash_radius=0.80, run_time=0.60),
                Indicate(venn_prop, color=GOLD, scale_factor=1.05, run_time=0.85),
            )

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
            motion=go,
            fg_motion=[
                ("float", venn_prop, {"amp": 0.035, "freq": 1.4}),
                ("pulse", core_halo, {"base_opacity": 0.72, "amp": 0.24, "freq": 2.6}),
                ("pulse", ring_r, {"base_opacity": 0.75, "amp": 0.20, "freq": 1.9, "phase": 0.0}),
                ("pulse", ring_l, {"base_opacity": 0.75, "amp": 0.20, "freq": 1.9, "phase": 1.5}),
            ],
        )


# ------------------------------------------------------------------ S42


class S42VoteFirstMinister(ShotScene):
    """Commanding 2:3 Al-Darraji portrait on RIGHT + Parliament Confidence Hemicycle Widget on LEFT."""

    def _build_confidence_column(self):
        speaker_name = ar_scaled("محمد الدراجي", size=32, color=C.GOLD_LIGHT, max_width=6.90, alignment="RIGHT", weight="BOLD")
        speaker_role = ar_scaled("أول وزير للاقتصاد الرقمي", size=26, color=CREAM, max_width=6.90, alignment="RIGHT", weight="NORMAL")
        speaker_block = rtl_stack(speaker_name, speaker_role, buff=0.10, aligned_edge=RIGHT)
        date_title = ar_scaled("15 تشرين الأول 2026", size=26, color=CREAM, max_width=6.2, alignment="RIGHT")
        date_row = rtl_row(divider(color=TEAL, width=0.045, height=0.42, orientation="v", style="bar", opacity=0.95), date_title, buff=0.16)
        p1 = _bullet_scaled("تصويت مجلس النواب على الكابينة الجديدة", GOLD, max_width=6.90, size=26)
        p2 = _bullet_scaled("تأسيس أول حقيبة مستقلة للاقتصاد الرقمي", TEAL, max_width=6.90, size=26)
        hemi_3d = parliament_hemicycle_3d(
            present_ratio=261.0 / 329.0, radius=1.35, present_color=TEAL, absent_color=CORAL, podium_color=GOLD, tilt_deg=(18, 0),
        )
        conf_track = rtl_bar_track(6.0, 0.10, corner_radius=0.04, bg=C.BG)
        conf_fill = RoundedRectangle(
            corner_radius=0.04, width=6.0 * (261.0 / 329.0), height=0.10,
            fill_color=TEAL, fill_opacity=0.92, stroke_width=0,
        ).align_to(conf_track, RIGHT).match_y(conf_track)
        conf_bar = VGroup(hemi_3d, VGroup(conf_track, conf_fill)).arrange(DOWN, buff=0.14)
        sep_div = divider(color=GOLD, width=6.4, opacity=0.45, stroke_width=1.6)
        col = rtl_stack(speaker_block, sep_div, date_row, p1, p2, conf_bar, buff=0.24, aligned_edge=RIGHT)
        return col, speaker_block, sep_div, date_row, p1, p2, conf_bar, conf_fill

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s42_vote_parliament_hall.jpg", focus=(0.5, 0.42), darken=0.22, tint=0.38, sat=0.65, blur=2.2,
            scrims=(("top", 0.88, 0.52), ("bottom", 0.88, 0.52), ("left", 0.84, 0.55)),
            glow=(0.5, 0.45, (240, 180, 41), 18),
        )
        grid = rtl_grid()
        portrait = framed_portrait_clean("darraji", width=3.60, height=5.40, border=GOLD, border_width=10, focus=(0.5, 0.20))
        title_mob = ar_scaled("نيل الثقة البرلمانية", size=SIZE.main_title, color=CREAM, max_width=grid.safe_x - grid.LOGO_CLEAR_LEFT_X, alignment="RIGHT", weight="BOLD")
        col, speaker_block, sep_div, date_row, p1, p2, conf_bar, conf_fill = self._build_confidence_column()
        hdr, col = _layout_portrait_shot(grid, portrait, title_mob, col, accent=GOLD, title_gap=0.64)

        def go(scene):
            scene.play(
                Indicate(date_row, color=GOLD, scale_factor=1.05, run_time=0.80),
                Indicate(conf_bar, color=TEAL, scale_factor=1.04, run_time=0.80),
            )

        cine(
            self, plate_mob,
            [
                (hdr, "right", "s42.vote"), (portrait, "right", "s42.minister"),
                (VGroup(speaker_block, sep_div, date_row), "grow", "s42.box"),
                (VGroup(p1, p2, conf_bar), "up", "s42.box"),
            ],
            motion=go,
            fg_motion=[
                ("float", conf_bar, {"amp": 0.024, "freq": 1.4}),
                ("pulse", conf_fill, {"base_opacity": 0.88, "amp": 0.10, "freq": 2.2}),
                ("pulse", date_row[0], {"base_opacity": 0.84, "amp": 0.14, "freq": 2.0, "phase": 1.0}),
            ],
        )


# ------------------------------------------------------------------ S43


class S43CvMinistries(ShotScene):
    """Commanding 2:3 Minister portrait on RIGHT + Connected Vertical Career-Node Spine on LEFT."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "baghdad_medical.jpg",
            focus=(0.5, 0.45),
            darken=0.56,
            tint=0.38,
            sat=0.74,
            blur=2.6,
            scrims=(
                ("left", 0.88, 0.58),
                ("bottom", 0.88, 0.48),
                ("top", 0.86, 0.46),
            ),
            glow=(0.78, 0.42, (240, 180, 41), 26),
        )
        grid = rtl_grid()

        portrait = framed_portrait_clean(
            "darraji",
            width=3.60,
            height=5.40,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.20),
        )

        full_hdr_w = grid.safe_x - grid.LOGO_CLEAR_LEFT_X
        title_mob = ar_title("المسار الوزاري والأكاديمي", size=SIZE.main_title, color=CREAM, max_width=full_hdr_w, alignment="RIGHT", max_lines=1, strict_single_line=True, weight="BOLD")
        speaker_name = ar_title("محمد صاحب الدراجي", size=SIZE.h2, color=GOLD, max_width=7.20, alignment="RIGHT", max_lines=1, strict_single_line=True, weight="BOLD")

        def _cv_station(year_txt: str, role_txt: str, accent: str) -> tuple[VGroup, Dot]:
            node_dot = Dot(radius=0.10, color=accent)
            # Boxless year label with crisp RTL vertical accent rail (no bordered RoundedRectangle pills)
            y_mob = bignum(year_txt, size=38, color=accent)
            if float(y_mob.width) > 2.60:
                y_mob.scale_to_fit_width(2.60)
            y_rail = divider(color=accent, width=0.06, height=max(0.46, float(y_mob.height) + 0.08), orientation="v", style="bar", opacity=0.95)
            y_badge = rtl_row(y_rail, y_mob, buff=0.14)
            r_mob = ar_body_line(role_txt, size=SIZE.body, color=CREAM, max_width=3.80, alignment="RIGHT", strict_single_line=True)
            row = rtl_row(node_dot, y_badge, r_mob, buff=0.22)
            return row, node_dot

        row1, d1 = _cv_station("2001", "ماجستير تقنية — لندن", TEAL)
        row2, d2 = _cv_station(ar_date_range("2010", "2014"), "وزير الإعمار والإسكان", GOLD)
        row3, d3 = _cv_station(ar_date_range("2015", "2016"), "وزير الصناعة والمعادن", CORAL)

        rows_stack = rtl_stack(row1, row2, row3, buff=0.42, aligned_edge=RIGHT)
        sep_div = divider(color=GOLD, width=6.60, opacity=0.50, stroke_width=1.6)
        col = rtl_stack(
            speaker_name,
            sep_div,
            rows_stack,
            buff=0.34,
            aligned_edge=RIGHT,
        )
        hdr, col = _layout_portrait_shot(grid, portrait, title_mob, col, accent=GOLD, title_gap=0.56)

        # Connected vertical spine linking the 3 career nodes with glowing progression pulses
        spine_line = Line(d1.get_center(), d3.get_center(), color=GOLD, stroke_width=2.6, stroke_opacity=0.62)
        spine_pkts = attach_fg_flow_packets(self, spine_line, color=TEAL, count=2, radius=0.048, speed=0.48)

        def go(scene):
            scene.play(
                ShowPassingFlash(spine_line.copy().set_stroke(GOLD, width=5.0), time_width=0.45, run_time=0.90),
                LaggedStart(
                    Indicate(row1, color=GOLD, scale_factor=1.03),
                    Indicate(row2, color=TEAL, scale_factor=1.03),
                    Indicate(row3, color=SKY, scale_factor=1.03),
                    lag_ratio=0.18,
                    run_time=0.95,
                ),
            )

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s43.name"),
                (portrait, "right", "s43.masters"),
                (VGroup(speaker_name, sep_div), "right", "s43.masters"),
                (VGroup(spine_line, spine_pkts), "create", "s43.masters"),
                (row1, "right", "s43.masters"),
                (row2, "right", "s43.reconstruction"),
                (row3, "right", "s43.industry"),
            ],
            motion=go,
            fg_motion=[
                ("pulse", d1, {"base_opacity": 0.85, "amp": 0.15, "freq": 2.2, "phase": 0.0}),
                ("pulse", d2, {"base_opacity": 0.85, "amp": 0.15, "freq": 2.2, "phase": 0.8}),
                ("pulse", d3, {"base_opacity": 0.85, "amp": 0.15, "freq": 2.2, "phase": 1.6}),
            ],
        )


# ------------------------------------------------------------------ S44


class S44CvVerdict(ShotScene):
    """Commanding 2:3 Al-Darraji portrait + Digital-Infrastructure Plate & Dual Readiness Meters."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s44_cv_verdict_modern_plaza.jpg",
            focus=(0.48, 0.48),
            darken=0.34,
            tint=0.42,
            sat=0.76,
            blur=2.4,
            scrims=(
                ("top", 0.88, 0.48),
                ("bottom", 0.90, 0.52),
                ("right", 0.82, 0.52),
                ("left", 0.88, 0.56),
            ),
            glow=(0.55, 0.36, (45, 212, 191), 22),
        )
        grid = rtl_grid()

        portrait = framed_portrait_clean(
            "darraji",
            width=3.20,
            height=4.80,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.20),
        )

        full_hdr_w = grid.safe_x - grid.LOGO_CLEAR_LEFT_X
        title_mob = ar_scaled("هل تكفي الخبرة لقيادة التحول؟", size=SIZE.main_title, color=CREAM, max_width=full_hdr_w, alignment="RIGHT", weight="BOLD")
        speaker_name = ar_scaled("محمد صاحب الدراجي — مناصب سابقة", size=28, color=C.GOLD_LIGHT, max_width=7.10, alignment="RIGHT", weight="BOLD")
        p1 = _bullet_scaled("هيئة التصنيع الحربي — أُلغي تعيينه (2022)", CORAL, max_width=7.10, size=SIZE.body)
        _tenure_parts = [p.strip() for p in ALDARRAJI_ADVISOR_TENURE_AR.replace("–", "-").split("-", 1)]
        _tenure_rtl = ar_date_range(_tenure_parts[0], _tenure_parts[1]) if len(_tenure_parts) == 2 else ALDARRAJI_ADVISOR_TENURE_AR
        p2 = _bullet_scaled(f"مستشار فني لرئيس الوزراء ({_tenure_rtl})", TEAL, max_width=7.10, size=SIZE.body)

        # Concrete Visual Object: Dual Readiness Meter (Ministerial Experience vs Digital Transformation)
        def _meter_row(label: str, frac: float, col: str, tag: str) -> tuple[VGroup, VGroup, VGroup]:
            lbl = ar_scaled(label, size=SIZE.body, color=CREAM, max_width=2.95, alignment="RIGHT")
            tr = rtl_bar_track(2.70, 0.18, corner_radius=0.05)
            fl = RoundedRectangle(
                corner_radius=0.05,
                width=max(0.28, 2.70 * frac),
                height=0.18,
                fill_color=col,
                fill_opacity=0.95,
                stroke_width=0,
            ).align_to(tr, RIGHT)
            bar_grp = VGroup(tr, fl)
            tg = ar_scaled(tag, size=SIZE.body, color=C.GOLD_LIGHT if col == GOLD else CREAM, max_width=1.05, alignment="CENTER")
            return rtl_row(lbl, bar_grp, tg, buff=0.16), tg, bar_grp

        m_exp, _, m_exp_bar = _meter_row("خبرة وزارية", 0.85, GOLD, "عالية")
        m_dig, dig_tag, m_dig_bar = _meter_row("ملف التحول الرقمي", 0.22, CORAL, "؟")
        meters = rtl_stack(m_exp, m_dig, buff=0.22, aligned_edge=RIGHT)

        hl_top = divider(color=GOLD, width=6.9, opacity=0.45, stroke_width=1.6)
        hl_mid = divider(color=CORAL, width=6.9, opacity=0.40, stroke_width=1.6)
        col = rtl_stack(
            speaker_name,
            hl_top,
            p1,
            p2,
            hl_mid,
            meters,
            buff=0.26,
            aligned_edge=RIGHT,
        )
        hdr, col = _layout_portrait_shot(grid, portrait, title_mob, col, accent=GOLD, portrait_gap=0.45, header_gap=0.22)

        attach_fg_pulse(self, dig_tag, base_opacity=0.80, amp=0.18, freq=2.8)

        def go(scene):
            scene.play(
                Indicate(dig_tag, color=CORAL, scale_factor=1.08, run_time=0.80),
                Indicate(meters, color=GOLD, scale_factor=1.04, run_time=0.85),
            )

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s44.digital"),
                (portrait, "right", "s44.digital"),
                (VGroup(speaker_name, hl_top), "right", "s44.digital"),
                (p1, "right", "s44.military"),
                (VGroup(p2, hl_mid), "up", "s44.adviser"),
                (meters, "grow", "s44.adviser"),
            ],
            motion=go,
            fg_motion=[
                ("pulse", m_exp_bar, {"base_opacity": 0.90, "amp": 0.10, "freq": 2.0}),
                ("pulse", m_dig_bar, {"base_opacity": 0.85, "amp": 0.15, "freq": 2.6}),
            ],
        )
