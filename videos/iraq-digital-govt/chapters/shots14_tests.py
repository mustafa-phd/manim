"""Chapter 14 (S111–S124, three practical tests, verdict & YouTube end-bridge) — Rich animated visual rebuild.

Every shot builds concrete, custom-crafted Manim documentary instruments & diagrams (3-instrument
test rig, 133-page feasibility report stack & June 2026 dossier, animated countdown clock dial,
100-day milestone progress track, 4-agency jurisdictional grid with live boundary lines, citizen
data-shield diagram, sealed-envelope vs unpublished-document contrast, 3-stage milestone rail,
$150M financial ledger & breakdown bars, smartphone UI with 3-step citizen transaction flow,
animated comment-box mockup, 3-milestone return tracker, calendar flip cards 26→29, tilting
financial balance scale, 3-pillar verdict speedometer gauges, 2015–2024 historical gap bridge,
and animated closing CTA preserving YouTube End-Screen safe zones strictly above y = -0.95).
"""
from __future__ import annotations

import math

from episode_facts import (
    DRAFT_LAW_DEADLINE_CAVEAT_AR,
    EPISODE_FACTS,
    HUNDRED_DAY_PLAN_ANNOUNCED_DATE_AR,
    HUNDRED_DAY_PLAN_AR,
    SCIENCE_MERGER_YEAR_AR,
    VERDICT_NO_ANNOUNCED_COST_AR,
    VERDICT_NO_SETTLED_AUTHORITY_AR,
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
    Group,
    Indicate,
    LaggedStart,
    Line,
    Rectangle,
    Rotate,
    RoundedRectangle,
    ShowPassingFlash,
    VGroup,
    Wiggle,
)

from chapters._helpers import (
    plinth_with_mob,
    fg_float,
    fg_float_pulse,
    fg_pulse,
    ar_line,
    speedometer_gauge,
    CH11_PLATES,
    centered_stack,
    cine_linear_hud as cine,
    cue_word_timestamps as _cue_word_timestamps,
    lock_2d_hud as _lock_2d_hud,
    progress_bar_rtl,
    rtl_grid,
    rtl_row,
    rtl_stack,
    smartphone_mockup,
)
from components import ShotScene
from components.arabic import ar_body_line, ar_date_range
from components.badges import bignum, qmark
from components.charts import animate_speedometer_gauge, fixed_slot_timeline_rtl
from components.icons import PAIRED_ICON_SCALE, brand_lockup, load_product_logo
from components.cards import (
    bottom_strip as _bottom_strip,
    editorial_line as _editorial_line,
)
from components.layout import (
    align_rtl_columns,
    divider as _divider,
    fitted_rule,
    labeled_visual,
    split_columns,
)
from components.shot_helpers import (
    attach_fg_float,
    attach_fg_flow_packets,
    attach_fg_pulse,
    clear_fg_motion,
    grow_vertical_bars,
    kb_wait,
    shot_big as big,
)
from components.three_d import (
    _apply_tilt,
    block_3d,
    cabinet_3d,
    cylinder_3d,
    dossier_3d,
    frame_3d_safe,
    pedestal_3d,
    plinth_3d,
    radial_gauge_3d,
    tower_3d,
)
from components.tokens import C, EASE, SIZE
from components.badges import CORAL, GOLD, SKY, TEAL, VIOLET
from components.layout import balance_scale, clamp_safe, fit



def _bridge_word_timestamps(scene, text: str, run_time: float):
    """Build per-word (start, end) windows bound directly to the `s124.end_bridge` cue."""
    return _cue_word_timestamps(scene, text, "s124.end_bridge", run_time)


def _station_monolith_3d(width: float, height: float, accent: str, *, band_accent: str | None = None) -> Group:
    """Stepped true-3D milestone monolith column atop a dark institutional pedestal."""
    band_col = band_accent if band_accent is not None else (C.CREAM if accent == GOLD else GOLD)
    base = pedestal_3d(width=width + 0.32, height=0.16, depth=0.62, top_color=accent, tilt_deg=(16, -16))
    col = tower_3d(
        width=width,
        height=height,
        depth=0.44,
        color=accent,
        accent=band_col,
        floors=2,
        tilt_deg=(16, -16),
    )
    col.next_to(base, UP, buff=-0.04)
    mono = Group(base, col)
    frame_3d_safe(mono)
    mono.cap = col.crown
    return mono


def _build_encrypted_vault_3d(scene, accent: str = TEAL) -> Group:
    """Extruded true-3D encrypted data vault with front-mounted glowing dial core, orbital rings & live access packets."""
    from manim import OUT

    plinth = pedestal_3d(width=2.45, height=0.16, depth=1.35, top_color=accent, tilt_deg=None)
    chassis = cabinet_3d(width=1.95, height=1.85, depth=0.72, accent=accent, bays=0, tilt_deg=None)
    chassis.next_to(plinth, UP, buff=-0.04)
    dial = cylinder_3d(radius=0.52, height=0.28, color=GOLD, direction=OUT, fill_opacity=0.96, edge_stroke_width=0.9, tilt_deg=(24, -22))
    dial.move_to([float(chassis.get_x()), float(chassis.get_y()), 0.72 / 2.0 + 0.28 / 2.0 + 0.02])
    vault_3d = Group(plinth, chassis, dial)
    _apply_tilt(vault_3d, (16, -18))
    frame_3d_safe(vault_3d)

    ring_outer = Circle(radius=1.38, stroke_color=accent, stroke_width=2.6, stroke_opacity=0.92, fill_opacity=0.0)
    ring_inner = Circle(radius=0.98, stroke_color=GOLD, stroke_width=2.0, stroke_opacity=0.92, fill_opacity=0.0)
    ring_outer.match_x(chassis).match_y(chassis)
    ring_inner.match_x(chassis).match_y(chassis)
    access_path = _divider(color=GOLD, width=float(ring_outer.width), orientation="h", opacity=0.0)
    access_path.match_x(chassis).match_y(chassis)
    pkts = attach_fg_flow_packets(scene, access_path, color=GOLD, count=3, radius=0.065, speed=0.50)

    rig = Group(ring_outer, ring_inner, vault_3d, access_path, pkts)
    rig.vault = vault_3d
    rig.dial = dial
    rig.ring_outer = ring_outer
    return rig


def _build_archive_cabinet_3d(accent: str = CORAL) -> Group:
    """Extruded true-3D locked archive cabinet with 3 drawer bands and front-mounted padlock cylinder."""
    from manim import OUT

    plinth = pedestal_3d(width=2.05, height=0.14, depth=0.95, top_color=accent, tilt_deg=None)
    cabinet_body = cabinet_3d(width=1.68, height=1.52, depth=0.72, accent=accent, bays=3, tilt_deg=None)
    cabinet_body.next_to(plinth, UP, buff=-0.04)
    lock = cylinder_3d(radius=0.22, height=0.22, color=GOLD, direction=OUT, fill_opacity=0.96, edge_stroke_width=0.9, tilt_deg=(24, -22))
    lock.move_to([float(cabinet_body.get_x()), float(cabinet_body.get_y()), 0.72 / 2.0 + 0.22 / 2.0 + 0.03])
    cabinet = Group(plinth, cabinet_body, lock)
    _apply_tilt(cabinet, (16, -18))
    frame_3d_safe(cabinet)
    grp = Group(cabinet)
    grp.lock = lock
    grp.cabinet = cabinet
    return grp


def _build_balance_scale(tilt_rad: float = -0.10) -> Group:
    """Concrete geometric financial balance scale delegating to shared ``balance_scale()``."""
    return balance_scale(
        beam_half_width=2.15,
        pillar_height=0.96,
        base_style="trapezoid",
        tilt_rad=tilt_rad,
        pan_radius=0.42,
        pan_drop=0.34,
        left_color=VIOLET,
        right_color=CORAL,
        beam_color=GOLD,
        pivot_fill=C.CREAM,
        pivot_radius=0.11,
        cord_style="dual",
    )


# ================================================================ chapter 14
class S111ThreeTests(ShotScene):
    """Animated 3-instrument test rig atop 3D plinths with generous divider spacing."""

    @staticmethod
    def _build_test_columns():
        """Build the 3D test rig visuals and aligned RTL test columns."""
        ledger_base = pedestal_3d(width=1.48, height=0.12, depth=0.52, top_color=GOLD, tilt_deg=(16, -16))
        lb1 = block_3d(width=0.28, height=0.98, depth=0.26, color=GOLD, fill_opacity=0.95, tilt_deg=(16, -16))
        lb2 = block_3d(width=0.28, height=0.68, depth=0.26, color=SKY, fill_opacity=0.95, tilt_deg=(16, -16))
        lb3 = block_3d(width=0.28, height=0.44, depth=0.26, color=TEAL, fill_opacity=0.95, tilt_deg=(16, -16))
        lb_row = rtl_row(lb1, lb2, lb3, buff=0.14, aligned_edge=DOWN)
        lb_row.next_to(ledger_base, UP, buff=-0.02).match_x(ledger_base)
        vis1 = Group(ledger_base, lb_row)
        frame_3d_safe(vis1)

        vis2 = dossier_3d(
            width=1.18,
            cover_color=C.SURFACE_DEEP,
            page_color=C.CREAM,
            accent=TEAL,
            clause_lines=4,
            tilt_deg=(16, -20),
            bg=C.BG,
        )
        vis3 = smartphone_mockup(
            width=0.84,
            height=1.82,
            accent=VIOLET,
            status_color=VIOLET,
            icon_name=None,
            show_bars=True,
            show_status_chrome=True,
            show_scan_arc=False,
            bar_values=((0.85, VIOLET), (0.60, GOLD), (0.42, SKY)),
        )

        def _test_col(num_str: str, vis: Group, title: str, sub: str, accent: str, title_col: str, mw: float) -> Group:
            badge = bignum(num_str, size=40, color=title_col, bg=C.BG)
            ttl = ar_line(title, mw, size=SIZE.card_title, color=title_col)
            hdr_line = rtl_row(badge, ttl, buff=0.16, aligned_edge=ORIGIN)
            sub_m = _editorial_line(sub, accent, max_width=mw, size=28, color=C.CREAM)
            txt_blk = rtl_stack(hdr_line, sub_m, buff=0.16, aligned_edge=RIGHT)
            footer, pl = plinth_with_mob(txt_blk, accent, width=2.85, buff=0.22)
            col = centered_stack(vis, footer, buff=0.22)
            col.visual_mob = vis
            col.title_mob = footer
            col.plinth_mob = pl
            col.ic = vis
            return col

        c1 = _test_col("1", vis1, "الحساب", "كشف الكلفة", GOLD, C.GOLD_LIGHT, 3.20)
        c2 = _test_col("2", vis2, "القانون", "نشر المسودة", TEAL, C.TEAL_LIGHT, 3.20)
        c3 = _test_col("3", vis3, "الموبايل", "بلا ورق", VIOLET, C.TEXT_LAVENDER, 3.10)
        return c1, c2, c3

    def construct(self):
        p = CH11_PLATES.plate(
            "s111_three_practical_tests.jpg",
            darken=0.36,
            tint=0.48,
            blur=3,
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("ثلاثة اختبارات عملية", accent=GOLD, title_size=SIZE.main_title)

        c1, c2, c3 = self._build_test_columns()
        d1 = _divider(color=C.BORDER, height=3.4, orientation="v", stroke_width=1.4, opacity=0.85)
        d2 = _divider(color=C.BORDER, height=3.4, orientation="v", stroke_width=1.4, opacity=0.85)
        row = rtl_row(c1, d1, c2, d2, c3, buff=0.30, aligned_edge=UP)
        align_rtl_columns([c1, c2, c3])
        bottom = _bottom_strip(
            "معايير قابلة للقياس قبل الحكم النهائي",
            C.GOLD_LIGHT,
            width=10.8,
            size=SIZE.body,
            weight="Regular",
        )
        body = Group(row, bottom).arrange(DOWN, buff=0.38)
        g.place_in_body(body, header_mob=hdr, gap=0.34)
        _fg = [*fg_float(c1.ic, amp=0.035, freq=1.5, phase=0.0), *fg_float(c2.ic, amp=0.035, freq=1.5, phase=1.0), *fg_float(c3.ic, amp=0.035, freq=1.5, phase=2.0)]
        cine(
            self,
            p,
            hdr,
            [(c1, "pop"), (d1, "fade"), (c2, "pop"), (d2, "fade"), (c3, "pop"), (bottom, "rise")],
            fg_motion=_fg,
            grid=g,
            live_beats=lambda: [
                (
                    [
                        LaggedStart(
                            Indicate(c1.ic, scale_factor=1.12, color=GOLD),
                            Indicate(c2.ic, scale_factor=1.12, color=TEAL),
                            Indicate(c3.ic, scale_factor=1.12, color=VIOLET),
                            lag_ratio=0.25,
                        ),
                    ],
                    1.20,
                    EASE.expressive,
                ),
            ],
        )


class S112FeasibilityStudy(ShotScene):
    """Animated 3D 133-page study dossier & June 2026 feasibility dossier with generous divider spacing."""

    @staticmethod
    def _build_dossier_column(accent: str, title_txt: str, title_color: str, sub_txt: str):
        doc = dossier_3d(
            width=1.34,
            cover_color=C.SURFACE_DEEP,
            page_color=C.CREAM,
            accent=accent,
            clause_lines=4,
            tilt_deg=(16, -22),
            bg=C.BG,
        )
        ttl = ar_line(title_txt, 4.65, size=SIZE.card_title, color=title_color)
        sub = _editorial_line(sub_txt, CORAL, max_width=4.65, size=SIZE.body, color=C.CREAM)
        return doc, rtl_stack(ttl, sub, buff=0.18, aligned_edge=RIGHT)

    def construct(self):
        p = CH11_PLATES.split_rel(
            "archive.jpg",
            "s112_draft_law_signing.jpg",
            darken=0.40,
            tint=0.52,
            seam=0.5,
            rfocus=(0.5, 0.45),
            lfocus=(0.5, 0.45),
            rblur=4,
            lblur=4,
            scrims=(("top", 0.92, 0.48), ("bottom", 0.94, 0.62)),
        ).set_z_index(-10)
        g = rtl_grid()
        hdr = g.header_zone("الدراسة والجدوى: وثيقتان؟", accent=GOLD, title_size=SIZE.main_title)

        r_doc, r_text = self._build_dossier_column(TEAL, f"دراسة {EPISODE_FACTS.feasibility_study_pages_ar}", C.TEAL_LIGHT, "بلا نص منشور")
        divider = _divider(color=C.BORDER, height=3.4, orientation="v", stroke_width=1.4, opacity=0.85)
        l_doc, l_text = self._build_dossier_column(CORAL, "جدوى حزيران 2026", C.CORAL_TINT, "بلا كلفة معلنة")

        top_row = split_columns(
            (r_doc, r_text),
            (l_doc, l_text),
            buff=0.52,
            aligned_edge=UP,
            divider=divider,
            symmetric=True,
            pair_buff=0.22,
        )
        right_col, left_col = top_row[0], top_row[2]
        bottom = _bottom_strip(
            "المطلوب: المسودة · الكلفة · الجدوى",
            C.GOLD_LIGHT,
            width=10.8,
            size=SIZE.body,
            weight="Regular",
        )
        body = rtl_stack(top_row, bottom, buff=0.32, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.34)
        self.divider = divider
        self.right_icon = r_doc
        self.left_icon = l_doc
        _fg = [*fg_float(r_doc, amp=0.035, freq=1.5, phase=0.0), *fg_float_pulse(l_doc, r_doc.header_bar, amp=0.035, freq=1.5, phase=1.4, base_opacity=0.88, pulse_amp=0.10, pulse_freq=2.1, pulse_phase=0.0), *fg_pulse(l_doc.header_bar, base_opacity=0.88, amp=0.10, freq=2.1, phase=1.1), *fg_pulse(bottom, base_opacity=0.88, amp=0.10, freq=1.8)]
        cine(
            self,
            p,
            hdr,
            [(right_col, "rise"), (divider, "fade"), (left_col, "rise"), (bottom, "pop")],
            fg_motion=_fg,
            grid=g,
            live_beats=lambda: [
                (
                    [
                        Indicate(r_doc.header_bar, scale_factor=1.12, color=TEAL),
                        Wiggle(l_doc.header_bar, scale_value=1.10, rotation_angle=0.04, n_wiggles=2),
                    ],
                    1.05,
                    EASE.expressive,
                ),
            ],
        )


class S113DraftDeadline(ShotScene):
    """Commanding true-3D radial_gauge_3d countdown dial (3 أشهر) + balanced RTL columns + 0% stalled bar."""

    @staticmethod
    def _build_clock_hero():
        """Build the commanding true-3D radial countdown dial and '3 أشهر · غير ملزمة' hero stack."""
        clock_gauge = radial_gauge_3d(
            0.25,
            outer_radius=1.34,
            inner_radius=1.12,
            depth=0.18,
            color=GOLD,
            track_color=C.BORDER,
            center_label="3",
            label_size=68,
            tilt_deg=(14, 0),
            is_percent=False,
        )
        ticks = VGroup()
        rc = clock_gauge.ring.get_center()
        for k in range(12):
            ang = math.pi / 2.0 - k * (2.0 * math.pi / 12.0)
            r_in = 0.88 if k % 3 == 0 else 0.96
            r_out = 1.06
            ticks.add(Line(
                [rc[0] + r_in * math.cos(ang), rc[1] + r_in * math.sin(ang), 0.14],
                [rc[0] + r_out * math.cos(ang), rc[1] + r_out * math.sin(ang), 0.14],
                color=GOLD if k % 3 == 0 else C.TEXT_SOFT,
                stroke_width=2.6 if k % 3 == 0 else 1.4,
            ))
        clock_dial = Group(clock_gauge, ticks)
        hero_unit = ar_body_line("أشهر · غير ملزمة", size=SIZE.body, weight="NORMAL", color=C.CORAL_TINT, max_width=3.2, alignment="CENTER", strict_single_line=True)
        right_hero = centered_stack(clock_dial, hero_unit, buff=0.18)
        return right_hero, clock_dial, clock_gauge.arc, clock_gauge.readout

    def construct(self):
        p = CH11_PLATES.plate(
            "s113_draft_three_month_deadline.jpg",
            darken=0.28,
            tint=0.66,
            focus=(0.62, 0.45),
            blur=6,
            scrims=(("top", 0.94, 0.48), ("bottom", 0.94, 0.58)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("مهلة الثلاثة أشهر", accent=GOLD, title_size=SIZE.main_title)

        right_hero, clock_dial, clock_arc, readout = self._build_clock_hero()
        divider = _divider(color=GOLD, height=2.9, orientation="v", stroke_width=1.4, opacity=0.85)
        q_title = ar_line("أين نص المسودة وموعدها؟", 6.40, size=SIZE.card_title, color=C.GOLD_LIGHT)
        q_sub = ar_body_line("وعد سياسي بلا جدول نافذ", size=SIZE.body, weight="NORMAL", color=C.CREAM, max_width=6.40, alignment="RIGHT", strict_single_line=True)
        q_caveat = ar_body_line(DRAFT_LAW_DEADLINE_CAVEAT_AR, size=SIZE.body, weight="NORMAL", color=C.CORAL_TINT, max_width=6.40, alignment="RIGHT", strict_single_line=True)
        q_rule = fitted_rule([q_title, q_sub, q_caveat], color=CORAL, height=0.055, style="bar", opacity=0.92, max_width=5.80)
        left_q = rtl_stack(q_title, q_rule, q_sub, q_caveat, buff=0.20, aligned_edge=RIGHT)
        top_row = split_columns(right_hero, left_q, buff=0.56, min_divider_buff=0.48, aligned_edge=ORIGIN, divider=divider)

        published_bar = progress_bar_rtl(
            "المنشور من المسودة",
            0.0,
            value_text="0%",
            is_percent=True,
            color=CORAL,
            width=10.8,
            height=0.10,
            depth=0.08,
            label_size=SIZE.body,
            label_weight="Regular",
        )
        if getattr(published_bar, "fill", None) is not None:
            published_bar.fill.set_opacity(0.0)
        if getattr(published_bar, "value_mob", None) is not None:
            published_bar.value_mob.set_color(C.CORAL_TINT)
        body = rtl_stack(top_row, published_bar, buff=0.34, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.30)
        _fg = fg_float_pulse(clock_dial, clock_arc, phase=0.0, base_opacity=0.88, pulse_amp=0.10, pulse_freq=2.2, pulse_phase=0.8)
        cine(
            self,
            p,
            hdr,
            [(right_hero, "pop"), (divider, "fade"), (left_q, "rise"), (published_bar, "rise")],
            fg_motion=_fg,
            grid=g,
            live_beats=lambda: [
                (
                    [
                        Indicate(clock_arc, scale_factor=1.08, color=CORAL),
                        Indicate(readout, scale_factor=1.14, color=GOLD),
                    ],
                    1.15,
                    EASE.expressive,
                ),
            ],
        )


class S114HundredDayPlan(ShotScene):
    """Clean rebuild: fixed-slot 3D 100-day milestone track with equal beacon intervals inside 10% safe margins."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s114_hundred_day_plan.jpg",
            darken=0.38,
            tint=0.60,
            blur=3,
            scrims=(("top", 0.94, 0.50), ("bottom", 0.94, 0.62)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("خطة المئة يوم وحدها لا تكفي", accent=SKY, title_size=SIZE.main_title)

        def _mile_lbl(t: str, s: str, col: str, title_size: int = 30, mw: float = 3.10) -> Group:
            t_mob = ar_line(t, mw, size=title_size, color=col)
            s_mob = ar_line(s, mw, weight="Regular", color=C.TEXT_SOFT)
            blk = centered_stack(t_mob, s_mob, buff=0.16)
            blk.title_mob = t_mob
            return blk

        s1 = _mile_lbl(HUNDRED_DAY_PLAN_ANNOUNCED_DATE_AR, EPISODE_FACTS.hundred_day_plan_announced_label_ar, C.GOLD_LIGHT, title_size=30, mw=3.10)
        s2 = _mile_lbl(HUNDRED_DAY_PLAN_AR, "من بدئها", C.CORAL_SOFT, title_size=30, mw=3.10)
        s3 = _mile_lbl("الشرط", "إعلان النتائج", C.SKY_TINT, title_size=30, mw=3.10)

        timeline = fixed_slot_timeline_rtl(
            [s1, s2, s3],
            width=11.20,
            rail_color=SKY,
            beacon_colors=(GOLD, CORAL, SKY),
            beacon_radius=0.28,
            beacon_height=0.34,
            rail_height=0.16,
            rail_depth=0.36,
            col_buff=0.24,
            show_dividers=True,
            divider_color=(GOLD, SKY),
            divider_height=1.75,
        )
        n1, n2, n3 = timeline.beacons
        pkts = attach_fg_flow_packets(self, timeline.flow_line, color=GOLD, count=3, radius=0.07, speed=0.42)
        track_grp = Group(timeline.track, pkts)

        bottom = _bottom_strip(
            "الالتزام يبدأ بموعد البداية ونشر النتائج",
            C.SKY_TINT,
            width=11.0,
            size=SIZE.body,
            weight="Regular",
        )
        bottom.next_to(timeline.labels_group, DOWN, buff=0.42).match_x(timeline)
        body = Group(track_grp, timeline.labels_group, bottom)
        g.place_in_body(body, header_mob=hdr, gap=0.38)
        _fg = [*fg_pulse(n1, base_opacity=0.88, amp=0.10, phase=0.0), *fg_pulse(n2, base_opacity=0.88, amp=0.10, phase=1.0), *fg_pulse(n3, base_opacity=0.88, amp=0.10, phase=2.0)]
        cine(
            self,
            p,
            hdr,
            [(track_grp, "create"), (timeline.labels_group, "rise"), (bottom, "pop")],
            fg_motion=_fg,
            grid=g,
            live_beats=lambda: [
                (
                    [
                        LaggedStart(
                            Indicate(n1, scale_factor=1.18, color=GOLD),
                            Indicate(n2, scale_factor=1.18, color=CORAL),
                            Indicate(n3, scale_factor=1.18, color=SKY),
                            lag_ratio=0.22,
                        ),
                    ],
                    1.20,
                    EASE.expressive,
                ),
            ],
        )


class S115DraftMustSettle(ShotScene):
    """Concrete 3D Rebuild: Extruded 3D legislative draft folio with ratification seal fed by 4 3D agency pillar blocks."""

    @staticmethod
    def _build_agency_columns_and_folio():
        def _agency_pillar_3d(ttl: str, sub: str, col: str) -> Group:
            blk = tower_3d(
                width=0.38, height=0.88, depth=0.38, color=C.SURFACE_DEEP,
                accent=col, floors=2, tilt_deg=(14, -18),
            )
            t = ar_line(ttl, 3.35, size=SIZE.card_title, color=col)
            s = ar_body_line(sub, size=SIZE.body, weight="NORMAL", color=C.CREAM, max_width=3.35, alignment="RIGHT", strict_single_line=True)
            return rtl_row(blk, rtl_stack(t, s, buff=0.10, aligned_edge=RIGHT), buff=0.14)

        right_agencies = rtl_stack(
            _agency_pillar_3d("الاتصالات", "الشبكات", C.SKY_TINT),
            _agency_pillar_3d("هيئة الإعلام", "التنظيم", C.VIOLET_TINT),
            buff=0.52, aligned_edge=RIGHT,
        )
        law_folio = dossier_3d(
            width=1.48, cover_color=C.SURFACE_DEEP, page_color=C.CREAM,
            accent=GOLD, clause_lines=4, tilt_deg=(16, -20), bg=C.BG,
        )
        folio_cap = ar_body_line(
            "المسودة", size=SIZE.body, weight="NORMAL", color=C.GOLD_LIGHT,
            max_width=2.40, alignment="CENTER", strict_single_line=True,
        )
        center_hub = Group(law_folio, folio_cap).arrange(DOWN, buff=0.16)
        left_agencies = rtl_stack(
            _agency_pillar_3d("المركزي", "المدفوعات", C.TEAL_LIGHT),
            _agency_pillar_3d("الإقليم", "التنسيق", C.GOLD_LIGHT),
            buff=0.52, aligned_edge=RIGHT,
        )
        return right_agencies, center_hub, law_folio, left_agencies

    def construct(self):
        p = CH11_PLATES.plate(
            "s115_draft_must_settle_powers.jpg",
            darken=0.28,
            tint=0.60,
            blur=3,
            focus=(0.5, 0.45),
            scrims=(("top", 0.92, 0.48), ("bottom", 0.94, 0.60)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("القانون يحسم الصلاحيات", accent=GOLD, title_size=SIZE.main_title)
        right_agencies, center_hub, law_folio, left_agencies = self._build_agency_columns_and_folio()

        # Animated horizontal boundary conduits feeding into the central 3D law folio
        conduit_r = _divider(color=GOLD, width=0.56, orientation="h", stroke_width=2.4, opacity=0.80)
        conduit_l = _divider(color=GOLD, width=0.56, orientation="h", stroke_width=2.4, opacity=0.80)
        pkts_r = attach_fg_flow_packets(self, conduit_r, color=SKY, count=2, radius=0.06, speed=0.55)
        pkts_l = attach_fg_flow_packets(self, conduit_l, color=TEAL, count=2, radius=0.06, speed=0.55)
        link_r = Group(conduit_r, pkts_r)
        link_l = Group(conduit_l, pkts_l)

        main_row = rtl_row(right_agencies, link_r, center_hub, link_l, left_agencies, buff=0.10)
        bottom = _bottom_strip(
            "حسم الصلاحيات يمنع التضارب بين الجهات",
            C.GOLD_LIGHT,
            width=10.8,
            size=SIZE.body,
            weight="Regular",
        )
        body = Group(main_row, bottom).arrange(DOWN, buff=0.34)
        g.place_in_body(body, header_mob=hdr, gap=0.34)
        _fg = fg_float_pulse(law_folio, law_folio.header_bar, amp=0.04, freq=1.5, base_opacity=0.88, pulse_amp=0.10, pulse_freq=2.2)
        cine(
            self,
            p,
            hdr,
            [(center_hub, "grow"), (right_agencies, "pop"), (link_r, "create"), (left_agencies, "pop"), (link_l, "create"), (bottom, "rise")],
            fg_motion=_fg,
            grid=g,
            live_beats=lambda: [
                (
                    [
                        Indicate(law_folio.header_bar, scale_factor=1.14, color=GOLD),
                        ShowPassingFlash(conduit_r.copy().set_color(C.CREAM), time_width=0.5),
                        ShowPassingFlash(conduit_l.copy().set_color(C.CREAM), time_width=0.5),
                    ],
                    1.05,
                    EASE.expressive,
                ),
            ],
        )


class S116DataAndResearchers(ShotScene):
    """3D encrypted data vault with animated access rings/packets on RIGHT + 3 legal safeguard rows on LEFT."""

    def construct(self):
        p = CH11_PLATES.plate(
            "pexels_17155842.jpg",
            darken=0.28,
            tint=0.70,
            blur=10,
            scrims=(("top", 0.94, 0.48), ("bottom", 0.96, 0.58)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("حماية بنص قانوني صريح", accent=TEAL, title_size=SIZE.main_title)

        # RIGHT (Primary): 3D Encrypted Data Vault with animated access rings & flow packets
        vault_rig = _build_encrypted_vault_3d(self, TEAL)
        vault_lbl = ar_line("خزنة محمية", 3.80, size=SIZE.card_title, color=C.GOLD_LIGHT)
        right_col = Group(vault_rig, vault_lbl).arrange(DOWN, buff=0.20)

        divider = _divider(color=TEAL, height=3.6, orientation="v", stroke_width=1.4, opacity=0.85)

        # LEFT (Secondary): Hierarchical Legal Safeguard Rows
        sec_hdr = ar_line("ضمانات النص القانوني", 6.20, size=SIZE.card_title, color=C.TEAL_LIGHT)
        i1 = _editorial_line("حماية بيانات المواطنين", TEAL, max_width=6.20, size=SIZE.body, color=C.CREAM)
        i2 = _editorial_line("ضوابط البيانات السرية", CORAL, max_width=6.20, size=SIZE.body, color=C.CREAM)
        i3 = _editorial_line("ضمان حقوق الباحثين", GOLD, max_width=6.20, size=SIZE.body, color=C.CREAM)
        items = rtl_stack(sec_hdr, i1, i2, i3, buff=0.34, aligned_edge=RIGHT)

        body = split_columns(right_col, items, buff=0.46, divider=divider, align_y_target=vault_rig)
        g.place_in_body(body, header_mob=hdr, gap=0.40)
        _fg = fg_float_pulse(vault_rig.vault, vault_rig.ring_outer, amp=0.035, freq=1.5, base_opacity=0.88, pulse_amp=0.10, pulse_freq=2.2)
        cine(
            self,
            p,
            hdr,
            [(right_col, "grow"), (divider, "fade"), (sec_hdr, "rise"), (i1, "rise"), (i2, "rise"), (i3, "rise")],
            fg_motion=_fg,
            grid=g,
            live_beats=lambda: [
                (
                    [
                        Indicate(vault_rig.dial, scale_factor=1.18, color=GOLD),
                        Indicate(i1.bar, scale_factor=1.16, color=TEAL),
                    ],
                    1.15,
                    EASE.expressive,
                ),
            ],
        )


class S117PrepareNotPublish(ShotScene):
    """3D sealed draft dossier (RIGHT) vs 3D locked archive cabinet (LEFT) with full 80% safe framing."""

    @staticmethod
    def _build_contrast_columns():
        """Build the sealed dossier vs locked archive cabinet contrast columns."""
        r_dossier = dossier_3d(
            width=1.32,
            cover_color=C.SURFACE_DEEP,
            page_color=C.CREAM,
            accent=TEAL,
            clause_lines=4,
            tilt_deg=(16, -20),
            bg=C.BG,
        )
        r_ttl = ar_line("بلا إعلان إعداد", 4.85, size=SIZE.card_title, color=C.TEAL_LIGHT)
        r_sub = _editorial_line("غياب المصدر جواب", TEAL, max_width=4.95, size=SIZE.body, color=C.CREAM)
        r_text = rtl_stack(r_ttl, r_sub, buff=0.18, aligned_edge=RIGHT)

        divider = _divider(color=GOLD, height=3.4, orientation="v", stroke_width=1.4, opacity=0.85)
        l_cabinet = _build_archive_cabinet_3d(CORAL)
        l_ttl = ar_line("انكتبت بلا نشر", 4.85, size=SIZE.card_title, color=C.CORAL_TINT)
        l_sub = _editorial_line("إجراء بلا شفافية", CORAL, max_width=4.95, size=SIZE.body, color=C.CREAM)
        l_text = rtl_stack(l_ttl, l_sub, buff=0.18, aligned_edge=RIGHT)

        cols = split_columns(
            (r_dossier, r_text),
            (l_cabinet, l_text),
            buff=0.44,
            aligned_edge=UP,
            divider=divider,
            symmetric=True,
            pair_buff=0.22,
        )
        return cols, divider, r_dossier, l_cabinet

    def construct(self):
        p = CH11_PLATES.plate(
            "s111_test_transparent_account.jpg",
            darken=0.28,
            tint=0.68,
            blur=3,
            focus=(0.5, 0.45),
            scrims=(("top", 0.94, 0.48), ("bottom", 0.94, 0.58)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("المسودة: وين الدليل؟", accent=GOLD, title_size=SIZE.main_title)

        cols, divider, r_dossier, l_cabinet = self._build_contrast_columns()
        right_col, left_col = cols[0], cols[2]
        bottom = _bottom_strip(
            "النشر العلني معيار الشفافية الحقيقي",
            C.GOLD_LIGHT,
            width=10.8,
            size=SIZE.body,
            weight="Regular",
        )
        body = Group(cols, bottom).arrange(DOWN, buff=0.34)
        g.place_in_body(body, header_mob=hdr, gap=0.34)
        l_cabinet.match_y(r_dossier)
        self.divider = divider
        self.right_icon = r_dossier
        self.left_icon = l_cabinet
        _fg = [*fg_float(r_dossier, amp=0.035, freq=1.5, phase=0.0), *fg_float_pulse(l_cabinet, l_cabinet.lock, amp=0.035, freq=1.5, phase=1.3, base_opacity=0.88, pulse_amp=0.10, pulse_freq=2.2)]
        cine(
            self,
            p,
            hdr,
            [(right_col, "rise"), (divider, "fade"), (left_col, "pop"), (bottom, "rise")],
            fg_motion=_fg,
            grid=g,
            live_beats=lambda: [
                (
                    [
                        Indicate(r_dossier.header_bar, scale_factor=1.14, color=TEAL),
                        Wiggle(l_cabinet.lock, scale_value=1.16, rotation_angle=0.06, n_wiggles=3),
                    ],
                    1.05,
                    EASE.expressive,
                ),
            ],
        )


class S117bHundredDayRequirements(ShotScene):
    """Concrete 3D Rebuild: Stepped 3D 100-day milestone monoliths atop an animated operational dashboard rail."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s117b_hundred_day_requirements.jpg",
            darken=0.44,
            tint=0.44,
            blur=3,
            scrims=(("top", 0.92, 0.44), ("bottom", 0.94, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("مطلوب خطة المئة يوم", accent=SKY, title_size=SIZE.main_title)

        # 3 stepped rising 3D monoliths (RIGHT -> LEFT: البداية -> النهاية -> النتائج)
        m1 = _station_monolith_3d(1.30, 0.85, TEAL)
        m2 = _station_monolith_3d(1.30, 1.30, GOLD, band_accent=C.CREAM)
        m3 = _station_monolith_3d(1.30, 1.75, VIOLET)

        def _stage(mono: Group, ttl: str, sub: str, col: str, mw: float) -> Group:
            t = ar_line(ttl, mw, size=SIZE.card_title, color=col)
            s = ar_line(sub, mw, weight="Regular", color=C.TEXT_SOFT)
            return centered_stack(mono, t, s, buff=0.18)

        st1 = _stage(m1, "البداية", "الانطلاق", C.TEAL_LIGHT, 3.15)
        st2 = _stage(m2, "النهاية", "الختام", C.GOLD_LIGHT, 3.15)
        st3 = _stage(m3, "النتائج", "أرقام معلنة", C.VIOLET_TINT, 3.30)
        stages_only = rtl_row(st1, st2, st3, buff=1.18, aligned_edge=DOWN)
        a1 = Arrow(RIGHT * 0.44, LEFT * 0.44, buff=0, color=GOLD, stroke_width=2.6)
        a2 = Arrow(RIGHT * 0.44, LEFT * 0.44, buff=0, color=GOLD, stroke_width=2.6)
        a1.match_x(Group(m1, m2)).match_y(m1)
        a2.match_x(Group(m2, m3)).match_y(m2)
        stations_row = Group(stages_only, a1, a2)

        # Operational dashboard 3D base rail with continuous live progress packets
        dash_rail = plinth_3d(10.6, SKY, height=0.07, depth=0.22)
        flow_ln = _divider(color=GOLD, width=10.0, orientation="h", opacity=0.0)
        flow_ln.match_x(dash_rail).match_y(dash_rail)
        pkts = attach_fg_flow_packets(self, flow_ln, color=GOLD, count=4, radius=0.07, speed=0.46)
        rail_grp = Group(dash_rail, flow_ln, pkts)

        body = Group(stations_row, rail_grp).arrange(DOWN, buff=0.34)
        g.place_in_body(body, header_mob=hdr, gap=0.34)
        _fg = [*fg_pulse(m1.cap, base_opacity=0.88, amp=0.10, phase=0.0), *fg_pulse(m2.cap, base_opacity=0.88, amp=0.10, phase=1.0), *fg_pulse(m3.cap, base_opacity=0.88, amp=0.10, phase=2.0)]
        cine(
            self,
            p,
            hdr,
            [(rail_grp, "create"), (st1, "pop"), (a1, "fade"), (st2, "pop"), (a2, "fade"), (st3, "pop")],
            fg_motion=_fg,
            grid=g,
            live_beats=lambda: [
                (
                    [
                        LaggedStart(
                            Indicate(m1.cap, scale_factor=1.16, color=TEAL),
                            Indicate(m2.cap, scale_factor=1.16, color=GOLD),
                            Indicate(m3.cap, scale_factor=1.16, color=VIOLET),
                            lag_ratio=0.22,
                        ),
                    ],
                    1.20,
                    EASE.expressive,
                ),
            ],
        )


class S118TransparentAccount(ShotScene):
    """Animated $150M financial ledger & breakdown bars with live counter vs 3 audit questions."""

    @staticmethod
    def _build_ledger_band():
        """Build the 3D breakdown bars on RIGHT (primary) and $150M ledger metric on LEFT (secondary)."""
        bar_base = plinth_3d(4.40, GOLD, height=0.07, depth=0.22, fill_opacity=0.90)
        b_col1 = block_3d(width=0.64, height=1.34, depth=0.42, color=GOLD, fill_opacity=0.94, tilt_deg=(16, -16))
        b_col2 = block_3d(width=0.64, height=0.88, depth=0.42, color=SKY, fill_opacity=0.94, tilt_deg=(16, -16))
        b_col3 = block_3d(width=0.64, height=0.46, depth=0.42, color=CORAL, fill_opacity=0.94, tilt_deg=(16, -16))
        bars_3d = rtl_row(b_col1, b_col2, b_col3, buff=0.86, aligned_edge=DOWN)
        bars_3d.next_to(bar_base, UP, buff=0.02).match_x(bar_base)
        b_lbl1 = ar_line("الوفورات", 1.24, weight="Regular", color=C.GOLD_LIGHT, aligned_edge=ORIGIN).next_to(bar_base, DOWN, buff=0.12).match_x(b_col1)
        b_lbl2 = ar_line("الكلفة", 1.24, weight="Regular", color=C.SKY_TINT, aligned_edge=ORIGIN).next_to(bar_base, DOWN, buff=0.12).match_x(b_col2)
        b_lbl3 = ar_line("الفجوة", 1.24, weight="Regular", color=C.CORAL_TINT, aligned_edge=ORIGIN).next_to(bar_base, DOWN, buff=0.12).match_x(b_col3)
        ledger_bars = Group(bar_base, bars_3d, Group(b_lbl1, b_lbl2, b_lbl3))
        frame_3d_safe(bars_3d)

        savings_metric = ar_line(EPISODE_FACTS.reported_savings_ar, 4.85, size=SIZE.h1, color=C.GOLD_TINT)
        lead = ar_body_line(
            "بلا منهجية منشورة",
            size=SIZE.body,
            weight="NORMAL",
            color=C.CORAL_TINT,
            max_width=4.85,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        ledger_text = rtl_stack(savings_metric, lead, buff=0.16, aligned_edge=RIGHT)
        ledger_rail = RoundedRectangle(
            corner_radius=0.04, width=0.09, height=max(1.30, float(ledger_text.height)),
            fill_color=GOLD, fill_opacity=0.95, stroke_width=0,
        )
        ledger_left = rtl_row(ledger_rail, ledger_text, buff=0.20)

        divider = _divider(color=GOLD, height=1.75, orientation="v", stroke_width=1.4, opacity=0.85)
        ledger = split_columns(ledger_bars, ledger_left, divider=divider, buff=0.52)
        return ledger, ledger_bars, savings_metric, (b_col1, b_col2, b_col3)

    @staticmethod
    def _build_audit_questions():
        """Build the 3 symmetric single-line audit question columns."""
        def _audit_col(num_str: str, text: str, accent: str, light_col: str, *, max_width: float = 3.20) -> Group:
            badge = bignum(num_str, size=42, color=light_col, bg=C.BG)
            bar = RoundedRectangle(corner_radius=0.04, width=0.90, height=0.07, fill_color=accent, fill_opacity=0.95, stroke_width=0)
            lbl = ar_line(text, max_width, weight="Regular")
            col = rtl_stack(badge, bar, lbl, buff=0.14, aligned_edge=RIGHT)
            col.bar = bar
            return col

        q1 = _audit_col("1", "ما تعريف الثانية بعد النفط؟", GOLD, C.GOLD_LIGHT, max_width=4.05)
        q2 = _audit_col("2", "سنوي أم مرة واحدة؟", SKY, C.SKY_TINT, max_width=3.15)
        q3 = _audit_col("3", "أين كشف المنهجية؟", CORAL, C.CORAL_TINT, max_width=3.05)
        qd1 = _divider(color=C.BORDER, height=1.65, orientation="v", stroke_width=1.4, opacity=0.85)
        qd2 = _divider(color=C.BORDER, height=1.65, orientation="v", stroke_width=1.4, opacity=0.85)
        return rtl_row(q1, qd1, q2, qd2, q3, buff=0.26, aligned_edge=UP), (q1, qd1, q2, qd2, q3)

    def construct(self):
        p = CH11_PLATES.plate(
            "s118_transparent_savings_audit.jpg",
            darken=0.30,
            tint=0.46,
            blur=6,
            focus=(0.5, 0.45),
            scrims=(("top", 0.92, 0.46), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("اختبار الحساب الشفاف", accent=GOLD, title_size=SIZE.main_title)

        ledger, ledger_bars, savings_metric, (b_col1, b_col2, b_col3) = self._build_ledger_band()
        ledger_sep = _divider(color=GOLD, width=11.0, orientation="h", stroke_width=1.4, opacity=0.85)
        questions, (q1, qd1, q2, qd2, q3) = self._build_audit_questions()

        body = centered_stack(ledger, ledger_sep, questions, buff=0.34)
        g.place_in_body(body, header_mob=hdr, gap=0.36)
        _fg = fg_float_pulse(ledger_bars, q3.bar, phase=0.0, base_opacity=0.88, pulse_amp=0.10, pulse_freq=2.2, pulse_phase=0.7)
        cine(
            self,
            p,
            hdr,
            [(ledger, "grow"), (ledger_sep, "fade"), (q1, "rise"), (qd1, "fade"), (q2, "rise"), (qd2, "fade"), (q3, "pop")],
            fg_motion=_fg,
            grid=g,
            live_beats=lambda: [
                (
                    [
                        LaggedStart(
                            *grow_vertical_bars((b_col1, b_col2, b_col3), min_h=0.04, run_time=1.0),
                            lag_ratio=0.18,
                        ),
                        Indicate(savings_metric, scale_factor=1.08, color=GOLD),
                        Indicate(q3.bar, scale_factor=1.16, color=CORAL),
                    ],
                    1.15,
                    EASE.expressive,
                ),
            ],
        )


class S119RealTransaction(ShotScene):
    """Realistic tall ~9:19.5 smartphone UI on 3D plinth (RIGHT) + live 3-step citizen transaction flow."""

    def construct(self):
        p = CH11_PLATES.plate(
            "pexels_5807811.jpg",
            darken=0.28,
            tint=0.62,
            focus=(0.58, 0.5),
            blur=7,
            scrims=(("top", 0.95, 0.52), ("bottom", 0.94, 0.60)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("اختبار واحد يكفي", accent=TEAL, title_size=SIZE.main_title)

        # RIGHT (Primary / Hero in RTL): Commanding tall ~9:19.5 smartphone mockup atop 3D plinth
        ur_logo_phone = load_product_logo("ur_portal.png", height=0.46)
        phone = smartphone_mockup(
            width=2.44,
            height=4.98,
            accent=C.TEAL_LIGHT,
            status_color=TEAL,
            icon_name="file-earmark-check-fill",
            extra_content=ur_logo_phone,
            show_qr=True,
            show_chip=True,
            show_bars=True,
            show_scan_arc=False,
            show_status_chrome=True,
            bar_values=((0.86, C.TEAL_LIGHT), (0.62, GOLD), (0.45, C.SKY_LIGHT)),
        )
        right_col, phone_plinth = plinth_with_mob(phone, TEAL, width=2.60, buff=0.10)
        divider = _divider(color=TEAL, height=4.7, orientation="v", stroke_width=1.4, opacity=0.85)

        def _step_row(num_str: str, text: str, col: str) -> Group:
            n = bignum(num_str, size=48, color=col, bg=C.BG)
            bar = Rectangle(width=0.07, height=0.48, fill_color=col, fill_opacity=0.88, stroke_width=0)
            t = ar_line(text, 6.60, size=32, weight="Regular")
            return rtl_row(n, bar, t, buff=0.28)

        r1 = _step_row("1", "نختار معاملة منكم", C.TEAL_LIGHT)
        r2 = _step_row("2", "نعلنها قبل الاختبار", C.GOLD_LIGHT)
        r3 = _step_row("3", "ننجزها بلا ورق", C.SKY_TINT)
        steps = rtl_stack(r1, r2, r3, buff=0.56, aligned_edge=RIGHT)

        body = rtl_row(right_col, divider, steps, buff=0.85)
        steps.match_y(phone)
        g.place_in_body(body, header_mob=hdr, gap=0.24)
        _fg = [("pulse", phone.bio_ring, {"base_opacity": 0.90, "amp": 0.10, "freq": 2.0, "scale_amp": 0.05}), *fg_pulse(phone_plinth)]
        cine(
            self,
            p,
            hdr,
            [(right_col, "grow"), (divider, "fade"), (r1, "rise"), (r2, "rise"), (r3, "pop")],
            fg_motion=_fg,
            grid=g,
            live_beats=lambda: [
                (
                    [
                        Indicate(phone.bio_ring, scale_factor=1.12, color=GOLD),
                        LaggedStart(
                            Indicate(r1, scale_factor=1.04, color=TEAL),
                            Indicate(r2, scale_factor=1.04, color=GOLD),
                            Indicate(r3, scale_factor=1.04, color=SKY),
                            lag_ratio=0.22,
                        ),
                    ],
                    1.20,
                    EASE.expressive,
                ),
            ],
        )


class S120CommentsQuestion(ShotScene):
    """Interactive viewer comment thread mockup (RIGHT) + primary question & mobile test CTA (LEFT)."""

    @staticmethod
    def _build_thread_mockup():
        """Build the interactive viewer comment thread mockup."""
        thread_shell = RoundedRectangle(
            corner_radius=0.18, width=5.45, height=3.65,
            fill_color=C.SURFACE_DEEP, fill_opacity=0.95, stroke_color=TEAL, stroke_width=2.6,
        )
        top_bar = RoundedRectangle(corner_radius=0.04, width=5.06, height=0.09, fill_color=TEAL, fill_opacity=0.90, stroke_width=0)
        top_bar.next_to(thread_shell.get_top() + DOWN * 0.04, DOWN, buff=0).match_x(thread_shell)

        def _comment_row(txt: str, col: str, *, active: bool = False) -> Group:
            av = Circle(radius=0.22, fill_color=col, fill_opacity=0.28, stroke_color=col, stroke_width=2.6)
            av_dot = Dot(radius=0.07, color=col)
            av_dot.match_x(av).match_y(av)
            avatar = VGroup(av, av_dot)
            lbl = ar_line(txt, 4.15, weight="Regular", color=C.CREAM if active else C.TEXT_SOFT, bg=C.SURFACE_DEEP)
            row = rtl_row(avatar, lbl, buff=0.20)
            if active:
                hl = RoundedRectangle(
                    corner_radius=0.12, width=4.95, height=0.86,
                    fill_color=TEAL, fill_opacity=0.16, stroke_color=GOLD, stroke_width=2.2,
                )
                row.align_to(hl.get_right() + LEFT * 0.16, RIGHT).match_y(hl)
                grp = Group(hl, row)
                grp.highlight = hl
                return grp
            return row

        cm1 = _comment_row("الجواز والبطاقة", GOLD, active=True)
        cm2 = _comment_row("إجازة السوق", SKY, active=False)
        cm3 = _comment_row("التسجيل العقاري", TEAL, active=False)
        cursor_bar = Rectangle(width=4.70, height=0.08, fill_color=GOLD, fill_opacity=0.82, stroke_width=0)
        thread_inner = rtl_stack(cm1, cm2, cm3, cursor_bar, buff=0.24, aligned_edge=RIGHT)
        thread_inner.match_x(thread_shell).match_y(thread_shell)
        return Group(thread_shell, top_bar, thread_inner), cm1

    def construct(self):
        p = CH11_PLATES.plate(
            "extra-sources/s02-s08-paper-bundles-bound-string-pexels-bozo-gunjajevic.jpg",
            darken=0.28,
            tint=0.62,
            blur=4,
            focus=(0.50, 0.50),
            scrims=(("top", 0.92, 0.46), ("bottom", 0.94, 0.56)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("سؤال التعليقات", accent=GOLD, title_size=SIZE.main_title)

        thread_mockup, cm1 = self._build_thread_mockup()
        divider = _divider(color=GOLD, height=3.6, orientation="v", stroke_width=1.4, opacity=0.85)
        primary_q = ar_line("أي معاملة تعبتكم؟", 4.95, size=SIZE.card_title, color=C.GOLD_PALE)
        cta1 = _editorial_line("اكتبوها بالتعليقات", GOLD, max_width=4.95, size=SIZE.body, color=C.CREAM)
        cta2 = _editorial_line("نختبرها بالموبايل", TEAL, max_width=4.95, size=SIZE.body, color=C.CREAM)
        left_col = rtl_stack(primary_q, cta1, cta2, buff=0.30, aligned_edge=RIGHT)

        body = rtl_row(thread_mockup, divider, left_col, buff=0.44)
        g.place_in_body(body, header_mob=hdr, gap=0.38)
        _fg = fg_float_pulse(thread_mockup, cm1.highlight, base_opacity=0.88, pulse_amp=0.10, pulse_freq=2.4)
        cine(
            self,
            p,
            hdr,
            [(thread_mockup, "grow"), (divider, "fade"), (primary_q, "pop"), (cta1, "rise"), (cta2, "rise")],
            fg_motion=_fg,
            grid=g,
            live_beats=lambda: [
                (
                    [
                        Indicate(cm1.highlight, scale_factor=1.04, color=GOLD),
                        Indicate(cta2.bar, scale_factor=1.18, color=TEAL),
                    ],
                    1.10,
                    EASE.expressive,
                ),
            ],
        )


class S121DocumentedFollowUp(ShotScene):
    """Concrete 3D Rebuild: Three 3D document dossiers connected by an animated timeline conduit anchored to وزارة الاقتصاد الرقمي."""

    @staticmethod
    def _build_dossiers_row():
        """Build the 3 symmetrically spaced 3D document dossiers and dividers."""
        def _dossier_parts(t: str, s: str, col: str, mw: float):
            doc = dossier_3d(
                width=1.24, cover_color=C.SURFACE_DEEP, page_color=C.CREAM,
                accent=col, clause_lines=4, tilt_deg=(16, -20), bg=C.BG,
            )
            ttl = ar_line(t, mw, size=SIZE.card_title, color=col)
            sub = ar_body_line(s, size=SIZE.body, weight="NORMAL", color=C.CREAM, max_width=mw, alignment="RIGHT", strict_single_line=True)
            return doc, Group(ttl, sub).arrange(DOWN, buff=0.14)

        doc1, txt1 = _dossier_parts("المسودة", "نص القانون", C.GOLD_TINT, 3.10)
        doc2, txt2 = _dossier_parts("الموازنة", "الكلفة", C.SKY_TINT, 3.10)
        doc3, txt3 = _dossier_parts(HUNDRED_DAY_PLAN_AR, "النتائج", C.TEAL_LIGHT, 3.10)
        d1 = _divider(color=GOLD, height=2.8, orientation="v", stroke_width=1.4, opacity=0.85)
        d2 = _divider(color=SKY, height=2.8, orientation="v", stroke_width=1.4, opacity=0.85)
        icon_gap = 1.04
        d1.next_to(doc2, RIGHT, buff=icon_gap)
        doc1.next_to(d1, RIGHT, buff=icon_gap)
        d2.next_to(doc2, LEFT, buff=icon_gap)
        doc3.next_to(d2, LEFT, buff=icon_gap)
        doc1.match_y(doc2)
        doc3.match_y(doc2)
        icon_row = Group(doc1, doc2, doc3)
        icon_row.align_to(d1, UP)
        d2.match_y(d1)

        txt1.next_to(icon_row, DOWN, buff=0.18).match_x(doc1)
        txt2.next_to(icon_row, DOWN, buff=0.18).match_x(doc2).align_to(txt1, UP)
        txt3.next_to(icon_row, DOWN, buff=0.18).match_x(doc3).align_to(txt1, UP)

        m1, m2, m3 = Group(doc1, txt1), Group(doc2, txt2), Group(doc3, txt3)
        m1.doc, m2.doc, m3.doc = doc1, doc2, doc3
        return Group(m1, d1, m2, d2, m3), (m1, d1, m2, d2, m3), (doc1, doc2, doc3)

    def construct(self):
        p = CH11_PLATES.plate(
            "s121_subscribe_january_return.jpg",
            darken=0.28,
            tint=0.68,
            focus=(0.5, 0.55),
            sat=1.08,
            scrims=(("top", 0.96, 0.58), ("bottom", 0.96, 0.64)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("موعد المتابعة بالوثائق", accent=GOLD, title_size=SIZE.main_title)

        dossiers_row, (m1, d1, m2, d2, m3), (doc1, doc2, doc3) = self._build_dossiers_row()
        conduit = _divider(color=GOLD, width=9.6, orientation="h", stroke_width=2.4, opacity=0.80)
        pkts = attach_fg_flow_packets(self, conduit, color=TEAL, count=4, radius=0.07, speed=0.45)
        conduit_grp = Group(conduit, pkts)
        return_strip = _bottom_strip(
            "متابعة بالوثائق لوزارة الاقتصاد الرقمي",
            C.GOLD_LIGHT,
            width=10.8,
            size=SIZE.body,
            weight="Regular",
        )
        body = Group(dossiers_row, conduit_grp, return_strip).arrange(DOWN, buff=0.34)
        g.place_in_body(body, header_mob=hdr, gap=0.34)
        self.dividers = (d1, d2)
        self.row_icons = (doc1, doc2, doc3)
        _fg = [*fg_float(m1.doc, amp=0.035, freq=1.5, phase=0.0), *fg_float(m2.doc, amp=0.035, freq=1.5, phase=1.0), *fg_float(m3.doc, amp=0.035, freq=1.5, phase=2.0)]
        cine(
            self,
            p,
            hdr,
            [(m1, "pop"), (d1, "fade"), (m2, "pop"), (d2, "fade"), (m3, "pop"), (conduit_grp, "create"), (return_strip, "rise")],
            fg_motion=_fg,
            grid=g,
            live_beats=lambda: [
                (
                    [
                        LaggedStart(
                            Indicate(m1.doc.header_bar, scale_factor=1.14, color=GOLD),
                            Indicate(m2.doc.header_bar, scale_factor=1.14, color=SKY),
                            Indicate(m3.doc.header_bar, scale_factor=1.14, color=TEAL),
                            lag_ratio=0.22,
                        ),
                    ],
                    1.20,
                    EASE.expressive,
                ),
            ],
        )


class S121bWhoPaysWhoBenefits(ShotScene):
    """Animated financial balance scale atop 3D pedestal with generous divider spacing & single-line items."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s121b_who_pays_who_benefits.jpg",
            darken=0.32,
            tint=0.66,
            blur=3,
            focus=(0.5, 0.5),
            scrims=(("top", 0.92, 0.48), ("bottom", 0.94, 0.62)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("منو يدفع ومنو يستفيد؟", accent=GOLD, title_size=SIZE.main_title)

        scale_mob = _build_balance_scale(tilt_rad=-0.08)
        scale_rig, scale_plinth = plinth_with_mob(scale_mob, GOLD, width=2.20, buff=0.06)

        r_ttl = ar_line("منو يدفع؟", 4.65, size=SIZE.card_title, color=C.CORAL_SOFT)
        r1 = _editorial_line("رسوم الخدمات", CORAL, max_width=4.65, size=SIZE.body, color=C.CREAM)
        r2 = _editorial_line("كلفة الموازنة", CORAL, max_width=4.65, size=SIZE.body, color=C.CREAM)
        right_col = rtl_stack(r_ttl, r1, r2, buff=0.16, aligned_edge=RIGHT)
        right_col.title_mob = r_ttl

        divider = _divider(color=GOLD, height=2.1, orientation="v", stroke_width=1.4, opacity=0.85)

        l_ttl = ar_line("منو يستفيد؟", 4.80, size=SIZE.card_title, color=C.VIOLET_TINT)
        l1 = _editorial_line("تشكيلات ومناصب", VIOLET, max_width=4.80, size=SIZE.body, color=C.CREAM)
        l2 = _editorial_line("المواطن بالتنفيذ", TEAL, max_width=4.80, size=SIZE.body, color=C.CREAM)
        left_col = rtl_stack(l_ttl, l1, l2, buff=0.16, aligned_edge=RIGHT)
        left_col.title_mob = l_ttl

        cols = split_columns(right_col, left_col, buff=0.58, min_divider_buff=0.48, aligned_edge=UP, divider=divider, align_headings=True)
        condition_strip = _bottom_strip(
            "المعيار: الحساب · القانون · الموبايل",
            C.GOLD_LIGHT,
            width=10.8,
            size=SIZE.body,
            weight="Regular",
        )
        body = Group(scale_rig, cols, condition_strip).arrange(DOWN, buff=0.26)
        g.place_in_body(body, header_mob=hdr, gap=0.34)
        def _scale_fg_motion(scene):
            from components.shot_helpers import _register_fg_updater, attach_fg_pulse

            piv_pt = scale_mob.pivot.get_center().copy()
            state = {"t": 0.0, "prev": 0.0}

            def _rock(m, dt):
                state["t"] += float(dt) * 1.6
                ang = 0.08 * math.sin(state["t"])
                m.rotate(ang - state["prev"], about_point=piv_pt)
                state["prev"] = ang

            _register_fg_updater(scene, scale_mob.beam, _rock, kind="spin")
            attach_fg_pulse(scene, scale_plinth, base_opacity=0.88, amp=0.10, freq=2.0)

        cine(
            self,
            p,
            hdr,
            [(scale_rig, "grow"), (right_col, "rise"), (divider, "fade"), (left_col, "rise"), (condition_strip, "pop")],
            fg_motion=_scale_fg_motion,
            grid=g,
            live_beats=lambda: [
                (
                    [Rotate(scale_mob.beam, angle=0.16, about_point=scale_mob.pivot.get_center())],
                    0.65,
                    EASE.standard,
                ),
                (
                    [Rotate(scale_mob.beam, angle=-0.16, about_point=scale_mob.pivot.get_center())],
                    0.65,
                    EASE.expressive,
                ),
            ],
        )


class S122Verdict(ShotScene):
    """3-pillar verdict speedometer gauges atop 3D pedestals with accurate 0% needles & generous divider spacing."""

    @staticmethod
    def _build_verdict_row():
        """Build the 3 symmetrically spaced verdict speedometer gauges on 3D plinths."""
        def _verdict_parts(title: str, sub: str, col: str):
            gauge = speedometer_gauge(
                0.0, sub, max_value=100.0, value_text=title, is_percent=False,
                radius=0.86, size="compact", color=col, value_size=SIZE.card_title,
                label_size=SIZE.body, label_weight="Regular", label_buff=0.42, label_max_width=3.15, start_at_zero=True,
            )
            return gauge, plinth_3d(2.25, col)

        g1, p1 = _verdict_parts("القانون", EPISODE_FACTS.verdict_no_law_ar, C.CORAL_TINT)
        g2, p2 = _verdict_parts("الكلفة", VERDICT_NO_ANNOUNCED_COST_AR, C.GOLD_LIGHT)
        g3, p3 = _verdict_parts("القيادة", VERDICT_NO_SETTLED_AUTHORITY_AR, C.VIOLET_TINT)

        d1 = _divider(color=C.BORDER, height=3.2, orientation="v", stroke_width=1.4, opacity=0.85)
        d2 = _divider(color=C.BORDER, height=3.2, orientation="v", stroke_width=1.4, opacity=0.85)
        icon_gap = 0.28
        d1.next_to(g2, RIGHT, buff=icon_gap)
        g1.next_to(d1, RIGHT, buff=icon_gap)
        d2.next_to(g2, LEFT, buff=icon_gap)
        g3.next_to(d2, LEFT, buff=icon_gap)
        g1.match_y(g2)
        g3.match_y(g2)
        icon_row = Group(g1, g2, g3)
        icon_row.align_to(d1, UP)
        d2.match_y(d1)

        p1.next_to(icon_row, DOWN, buff=0.18).match_x(g1)
        p2.next_to(icon_row, DOWN, buff=0.18).match_x(g2).match_y(p1)
        p3.next_to(icon_row, DOWN, buff=0.18).match_x(g3).match_y(p1)

        c1, c2, c3 = Group(g1, p1), Group(g2, p2), Group(g3, p3)
        c1.gauge, c1.plinth = g1, p1
        c2.gauge, c2.plinth = g2, p2
        c3.gauge, c3.plinth = g3, p3
        return Group(c1, d1, c2, d2, c3), (c1, d1, c2, d2, c3), (g1, g2, g3)

    def construct(self):
        p = CH11_PLATES.plate(
            "s122_final_verdict_no_law.jpg",
            darken=0.40,
            tint=0.62,
            blur=4,
            scrims=(("top", 0.96, 0.56), ("bottom", 0.96, 0.64)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("الحكم بالنتائج لا بالنية", accent=GOLD, title_size=SIZE.main_title)

        row, (c1, d1, c2, d2, c3), (g1, g2, g3) = self._build_verdict_row()
        verdict_strip = _bottom_strip(
            "النجاح يُقاس بالمنجز الفعلي لا بالوعود",
            C.GOLD_LIGHT,
            width=10.8,
            size=SIZE.body,
            weight="Regular",
        )
        body = Group(row, verdict_strip).arrange(DOWN, buff=0.36)
        g.place_in_body(body, header_mob=hdr, gap=0.38)
        self.dividers = (d1, d2)
        self.row_icons = (g1, g2, g3)
        _fg = [*fg_float(c1.gauge, freq=1.5, phase=0.0), *fg_float(c2.gauge, freq=1.5, phase=1.0), *fg_float_pulse(c3.gauge, c1.plinth, freq=1.5, phase=2.0, pulse_phase=0.0), *fg_pulse(c2.plinth, phase=1.0), *fg_pulse(c3.plinth, phase=2.0)]
        cine(
            self,
            p,
            hdr,
            [(c1, "pop"), (d1, "fade"), (c2, "pop"), (d2, "fade"), (c3, "pop"), (verdict_strip, "rise")],
            fg_motion=_fg,
            grid=g,
            live_beats=lambda: [
                (
                    [
                        animate_speedometer_gauge(c1.gauge, 18.0, start_value=0.0, run_time=0.55),
                        animate_speedometer_gauge(c2.gauge, 18.0, start_value=0.0, run_time=0.55),
                        animate_speedometer_gauge(c3.gauge, 18.0, start_value=0.0, run_time=0.55),
                    ],
                    0.55,
                    EASE.enter,
                ),
                (
                    [
                        animate_speedometer_gauge(c1.gauge, 0.0, start_value=18.0, run_time=0.65),
                        animate_speedometer_gauge(c2.gauge, 0.0, start_value=18.0, run_time=0.65),
                        animate_speedometer_gauge(c3.gauge, 0.0, start_value=18.0, run_time=0.65),
                    ],
                    0.65,
                    EASE.expressive,
                ),
            ],
        )


class S123Year2015(ShotScene):
    """Animated 2015–2024 historical gap bridge with generous divider spacing, 3D plinths & flowing packets."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s123_year_2015_warning.jpg",
            darken=0.28,
            tint=0.66,
            blur=3,
            focus=(0.5, 0.45),
            scrims=(("top", 0.92, 0.48), ("bottom", 0.94, 0.60)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("سابقة دمج العلوم", accent=CORAL, title_size=SIZE.main_title)

        def _hist_col(num_str: str, label: str, col: str, *, max_w: float = 3.1, is_num: bool = True, pier_h: float = 0.72) -> Group:
            pier = _station_monolith_3d(0.76, pier_h, col)
            pri = (
                bignum(num_str, size=54, color=col, bg=C.BG)
                if is_num
                else ar_line(num_str, max_w, size=SIZE.card_title, color=col)
            )
            lbl = ar_body_line(label, size=SIZE.body, weight="NORMAL", color=C.CREAM, max_width=max_w, alignment="RIGHT", strict_single_line=True)
            return labeled_visual(pier, rtl_stack(pri, lbl, buff=0.12, aligned_edge=RIGHT), buff=0.16)

        c1 = _hist_col(SCIENCE_MERGER_YEAR_AR, "دمج العلوم", C.CORAL_TINT, max_w=2.95, is_num=True, pier_h=0.68)
        c2 = _hist_col(EPISODE_FACTS.research_authority_staff_2015_ar, "موظف تحولوا", C.GOLD_LIGHT, max_w=3.55, is_num=True, pier_h=0.92)
        c3 = _hist_col(EPISODE_FACTS.science_no_law_years_ar, "بلا غطاء قانوني", C.CORAL_TINT, max_w=4.00, is_num=False, pier_h=0.52)
        d1 = _divider(color=C.BORDER, height=2.6, orientation="v", stroke_width=1.4, opacity=0.85)
        d2 = _divider(color=C.BORDER, height=2.6, orientation="v", stroke_width=1.4, opacity=0.85)
        row = rtl_row(c1, d1, c2, d2, c3, buff=0.38, aligned_edge=DOWN)

        gap_bar = progress_bar_rtl(
            "فجوة بلا قانون",
            1.0,
            value_text=ar_date_range(SCIENCE_MERGER_YEAR_AR, "2024"),
            color=C.CORAL_SOFT,
            width=11.0,
            height=0.10,
            depth=0.08,
            label_size=SIZE.body,
            label_weight="Regular",
        )
        bridge_path = _divider(color=GOLD, width=float(gap_bar.track.width), orientation="h", opacity=0.0)
        bridge_path.match_x(gap_bar.track).match_y(gap_bar.track)
        bridge_pkts = attach_fg_flow_packets(self, bridge_path, color=GOLD, count=3, radius=0.075, speed=0.44)
        gap_grp = Group(gap_bar, bridge_path, bridge_pkts)

        body = centered_stack(row, gap_grp, buff=0.46)
        g.place_in_body(body, header_mob=hdr, gap=0.40)
        _fg = fg_float_pulse(c2, gap_bar.fill, amp=0.025, freq=1.3, base_opacity=0.88, pulse_amp=0.12, pulse_freq=1.8)
        cine(
            self,
            p,
            hdr,
            [(c1, "pop"), (d1, "fade"), (c2, "pop"), (d2, "fade"), (c3, "pop"), (gap_grp, "rise")],
            grid=g,
            live_beats=lambda: [
                (
                    [
                        Indicate(c2, scale_factor=1.06, color=GOLD),
                        Indicate(gap_bar.fill, scale_factor=1.03, color=CORAL),
                    ],
                    1.20,
                    EASE.expressive,
                ),
            ],
            fg_motion=_fg,
        )


# Explicit reusable Top Caption Safe Zone (WebVTT line:10%,start / TTML topRegion x=[10%,90%], y=[10%,25%]).
TOP_CAPTION_SAFE_ZONE = {
    "top_caption_band": {
        "scene": (-5.69, 5.69, 2.00, 3.20),
        "normalized": (0.10, 0.10, 0.90, 0.25),
        "kind": "top_caption",
    },
}

# Explicit reusable YouTube 16:9 End-Screen Overlay Safe Zones.
YOUTUBE_ENDSCREEN_SAFE_ZONES = {
    "left_video_card": {
        "scene": (-6.25, -1.85, -3.45, -0.95),
        "normalized": (0.0605, 0.6188, 0.3699, 0.9313),
        "kind": "video_card",
    },
    "right_video_card": {
        "scene": (1.85, 6.25, -3.45, -0.95),
        "normalized": (0.6301, 0.6188, 0.9395, 0.9313),
        "kind": "video_card",
    },
    "subscribe_element": {
        "scene": (-1.20, 1.20, -3.45, -1.05),
        "normalized": (0.4156, 0.6313, 0.5844, 0.9313),
        "kind": "subscribe_circle",
    },
}


def _build_endbridge_left_panel() -> Group:
    """Build the open RTL closing bridge panel sized for the middle band (strictly between top captions and end-screen cards)."""
    next_ep_lbl = ar_line("الحلقة القادمة", 8.40, size=30, color=C.GOLD_TINT)
    ur_sub_txt = ar_body_line(
        "بوابة أور",
        size=28,
        weight="NORMAL",
        color=C.TEAL_LIGHT,
        max_width=2.90,
        alignment="RIGHT",
        strict_single_line=True,
    )
    ip_sub_txt = ar_body_line(
        "عراق باس",
        size=28,
        weight="NORMAL",
        color=C.GOLD_LIGHT,
        max_width=2.90,
        alignment="RIGHT",
        strict_single_line=True,
    )
    ur_logo = load_product_logo("ur_portal.png", height=0.30)
    iraqpass_ic = qmark(size=42, color=GOLD, bg=C.BG)

    ur_lockup = brand_lockup(ur_logo, ur_sub_txt, rtl=True, buff=0.14, scale_ratio=PAIRED_ICON_SCALE)
    ip_lockup = brand_lockup(iraqpass_ic, ip_sub_txt, rtl=True, buff=0.14, scale_ratio=PAIRED_ICON_SCALE)
    sep_conj = ar_body_line("و", size=34, weight="NORMAL", color=C.CREAM, max_width=0.55, alignment="CENTER", strict_single_line=True)
    promise_sub = rtl_row(ur_lockup, sep_conj, ip_lockup, buff=0.20, aligned_edge=ORIGIN)

    sep = _divider(color=TEAL, width=8.40, orientation="h", stroke_width=1.4, opacity=0.85)

    act_r = _editorial_line("اختبار عملي", TEAL, max_width=3.30, size=28, color=C.CREAM)
    bridge_arrow = Arrow(RIGHT * 0.26, LEFT * 0.26, buff=0, color=GOLD, stroke_width=2.6)
    act_l = _editorial_line("اشترك الآن", GOLD, max_width=3.10, size=28, color=C.GOLD_TINT)
    action_row = rtl_row(act_r, bridge_arrow, act_l, buff=0.22)

    end_cue = _editorial_line("الحلقة المقترحة بالأسفل", GOLD, max_width=8.40, size=28, color=C.CREAM)
    lower_blk = rtl_stack(promise_sub, sep, action_row, end_cue, buff=0.06, aligned_edge=RIGHT)
    left_plaque = rtl_stack(next_ep_lbl, lower_blk, buff=0.06, aligned_edge=RIGHT)
    left_plaque.bridge_arrow = bridge_arrow
    left_plaque.act_l = act_l
    return left_plaque


def _play_endbridge_ambient(scene, p, right_plaque, left_plaque, bridge_arrow) -> float:
    """Drive cue-synchronized ambient beats up to `s124.followup` and `s124.out`
    (falling back cleanly to 4.8s continuous ambient beats in standalone mode)."""
    cue_times = getattr(scene, "cue_times", None) or {}
    step_bars = getattr(right_plaque, "step_bars", None) or []
    status_badge = getattr(right_plaque, "status_badge", None)
    act_l = getattr(left_plaque, "act_l", None)

    def _fit_beat_rt(target_cue: str, default_rt: float, remaining_beats: int) -> float:
        if target_cue in cue_times and isinstance(getattr(scene, "now", None), (int, float)):
            rem = max(0.0, float(cue_times[target_cue]) - float(scene.now))
            if rem <= 0.10:
                return 0.0
            return min(default_rt, max(0.25, rem / max(1, remaining_beats)))
        return default_rt

    def _run_phase(target_cue: str, beats) -> float:
        phase_dur = 0.0
        total = len(beats)
        for idx, (default_rt, beat_fn) in enumerate(beats):
            rt = _fit_beat_rt(target_cue, default_rt, total - idx)
            if rt > 0.0:
                beat_fn(rt)
                phase_dur += rt
        t_before_wait = float(getattr(scene, "now", 0.0)) if isinstance(getattr(scene, "now", None), (int, float)) else None
        kb_wait(scene, p, target_cue)
        if t_before_wait is not None and isinstance(getattr(scene, "now", None), (int, float)):
            phase_dur += max(0.0, float(scene.now) - t_before_wait)
        return phase_dur

    followup_beats = (
        (1.20, lambda rt: scene.play(
            p.animate.scale(1.016),
            Wiggle(bridge_arrow, scale_value=1.08, rotation_angle=0.04, n_wiggles=2),
            run_time=rt,
            rate_func=EASE.standard,
        )),
        (1.20, lambda rt: scene.play(
            p.animate.scale(1.012),
            *(
                [LaggedStart(*[Indicate(sb, scale_factor=1.05, color=GOLD) for sb in step_bars], lag_ratio=0.20)]
                if step_bars
                else [Wiggle(bridge_arrow, scale_value=1.05, rotation_angle=0.03, n_wiggles=2)]
            ),
            run_time=rt,
            rate_func=EASE.standard,
        )),
    )
    out_beats = (
        (1.20, lambda rt: scene.play(
            p.animate.scale(1.014),
            Wiggle(bridge_arrow, scale_value=1.06, rotation_angle=0.03, n_wiggles=2),
            *(
                [Indicate(status_badge, scale_factor=1.08, color=TEAL)]
                if status_badge is not None
                else []
            ),
            run_time=rt,
            rate_func=EASE.standard,
        )),
        (1.20, lambda rt: scene.play(
            p.animate.scale(1 / 1.012),
            *(
                [Indicate(act_l.bar, scale_factor=1.14, color=GOLD)]
                if act_l is not None and hasattr(act_l, "bar")
                else []
            ),
            run_time=rt,
            rate_func=EASE.standard,
        )),
    )
    duration = _run_phase("s124.followup", followup_beats)
    duration += _run_phase("s124.out", out_beats)
    return duration


class S124EndBridge(ShotScene):
    """Unbroken YouTube End-Screen Bridge (>= 6.0s active duration) rebuilt into three
    strictly non-overlapping vertical bands:
      1. Top band (y in [2.00, 4.00]): strictly clear for TOP_CAPTION_SAFE_ZONE (10%-25%).
      2. Middle band (y in [-0.92, 1.92]): single-line RTL headline, right-aligned tall
         smartphone preview, vertical gold divider, and left-side action cues.
      3. Bottom band (y in [-4.00, -0.95]): strictly clear for YOUTUBE_ENDSCREEN_SAFE_ZONES.
    """

    TOP_CAPTION_ZONE = TOP_CAPTION_SAFE_ZONE
    ENDSCREEN_ZONES = YOUTUBE_ENDSCREEN_SAFE_ZONES
    MIN_ACTIVE_DURATION = 6.0
    MIDDLE_BAND_TOP_Y = 1.92
    MIDDLE_BAND_BOTTOM_Y = -0.92

    def build(self):
        p = CH11_PLATES.plate(
            "s124_end_bridge_science_story.jpg",
            darken=0.28,
            tint=0.66,
            scrims=(("top", 0.94, 0.54), ("bottom", 0.90, 0.50)),
            z_index=-10,
        )

        # Middle band top edge sits strictly below TOP_CAPTION_SAFE_ZONE (y_bottom = +2.00)
        promise_main = fit(big("نختبر المعاملة من الموبايل، أمامكم", size=52, color=C.CREAM), 10.60)
        promise_main.next_to([0.0, self.MIDDLE_BAND_TOP_Y, 0.0], DOWN, buff=0.0)
        promise_main.align_to([5.58, 0, 0], RIGHT)
        clamp_safe(promise_main)

        # RIGHT (Primary RTL focal object): Realistic tall ~9:19.5 smartphone via shared smartphone_mockup()
        # Sized cleanly for the middle band strictly above y = -0.92 (0% overlap with YOUTUBE_ENDSCREEN_SAFE_ZONES)
        from components.tokens import tag_ui_contrast

        ur_logo_phone = load_product_logo("ur_portal.png", height=0.34)
        badge_bg = tag_ui_contrast(
            RoundedRectangle(
                corner_radius=0.10, width=0.84, height=0.22,
                fill_color=TEAL, fill_opacity=0.24, stroke_color=TEAL, stroke_width=2.0,
            ),
            check_stroke=True,
        )
        badge_bar = RoundedRectangle(
            corner_radius=0.04, width=0.48, height=0.07,
            fill_color=C.TEAL_LIGHT, fill_opacity=0.95, stroke_width=0,
        ).match_x(badge_bg).match_y(badge_bg)
        status_badge = VGroup(badge_bg, badge_bar)
        right_plaque = smartphone_mockup(
            target_height=1.74,
            accent=TEAL,
            emblem_mob=ur_logo_phone,
            show_chip=False,
            show_qr=False,
            show_scan_arc=False,
            show_bars=True,
            bar_values=((0.95, TEAL), (0.76, GOLD), (0.58, SKY)),
            extra_content=status_badge,
        )
        right_plaque.step_bars = list(right_plaque.bars)
        right_plaque.status_badge = status_badge
        divider = _divider(color=GOLD, height=1.70, orientation="v", stroke_width=1.4, opacity=0.85)
        left_plaque = _build_endbridge_left_panel()

        main_band = rtl_row(right_plaque, divider, left_plaque, buff=0.44, aligned_edge=ORIGIN)
        main_band.next_to(promise_main, DOWN, buff=0.08)
        main_band.align_to([5.58, 0, 0], RIGHT)
        avail_h = float(promise_main.get_bottom()[1]) - 0.08 - self.MIDDLE_BAND_BOTTOM_Y
        if avail_h > 0.2 and main_band.height > avail_h:
            main_band.scale(avail_h / main_band.height)
            main_band.next_to(promise_main, DOWN, buff=0.08)
            main_band.align_to([5.58, 0, 0], RIGHT)
        if main_band.get_bottom()[1] < self.MIDDLE_BAND_BOTTOM_Y:
            main_band.next_to([main_band.get_center()[0], self.MIDDLE_BAND_BOTTOM_Y, 0], UP, buff=0)
        clamp_safe(main_band)

        foreground = [promise_main, right_plaque, divider, left_plaque]
        return p, foreground

    @staticmethod
    def play_closing_bridge_beat(scene, p, foreground):
        """Clean visual beat handler for the Chapter 14 closing bridge using
        word-aligned WriteRTL on the primary promise and flat 2D HUD locking."""
        from components.arabic import pop_in, write_rtl

        promise_main, right_plaque, divider, left_plaque = foreground
        bridge_arrow = getattr(left_plaque, "bridge_arrow", left_plaque)
        status_badge = getattr(right_plaque, "status_badge", None)
        active_duration = 0.0

        kb_wait(scene, p, "s124.end_bridge")

        word_ts = _bridge_word_timestamps(
            scene, getattr(promise_main, "source_text", "نختبر المعاملة من الموبايل، أمامكم"), 0.75
        )
        scene.play(
            write_rtl(promise_main, word_timestamps=word_ts, total_duration=0.75),
            p.animate.scale(1 / 1.03),
            run_time=0.75,
            rate_func=EASE.enter,
        )
        active_duration += 0.75

        scene.play(
            pop_in(right_plaque, shift=LEFT * 0.22),
            pop_in(divider, shift=UP * 0.10),
            run_time=0.65,
            rate_func=EASE.enter,
        )
        active_duration += 0.65

        scene.play(
            pop_in(left_plaque, shift=UP * 0.22),
            run_time=0.65,
            rate_func=EASE.enter,
        )
        active_duration += 0.65

        attach_fg_float(scene, right_plaque, amp=0.025, freq=1.4)
        if status_badge is not None:
            attach_fg_pulse(scene, status_badge, base_opacity=0.88, amp=0.10, freq=2.0)
        active_duration += _play_endbridge_ambient(
            scene, p, right_plaque, left_plaque, bridge_arrow
        )
        clear_fg_motion(scene, *foreground)
        _lock_2d_hud(scene, p, promise_main)
        return active_duration

    def construct(self):
        from components.layout import ensure_logo, header, store_shot, transition_plate

        p, foreground = self.build()
        self.camera.background_color = C.BG
        logo = header()
        logo.set_z_index(1000)
        self._logo_mob = logo

        if not getattr(self, "animate_mode", False):
            for mob in foreground:
                mob.set_z_index(10)
            self.add(p, *foreground, logo)
            return

        ensure_logo(self)
        p.scale(1.05)

        active_duration = 0.0
        transition_plate(self, p, run_time=0.55)
        active_duration += 0.55

        if hasattr(self, "cue_sound"):
            self.cue_sound("hero_pop", label="S124EndBridge.promise")

        for mob in foreground:
            mob.set_z_index(10)

        active_duration += S124EndBridge.play_closing_bridge_beat(self, p, foreground)
        self._endbridge_active_duration = round(active_duration, 3)
        store_shot(self, Group(p, *foreground))
