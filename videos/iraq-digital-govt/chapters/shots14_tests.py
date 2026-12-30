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

from functools import partial
import math

from episode_facts import (
    DRAFT_LAW_DEADLINE_CAVEAT_AR,
    FEASIBILITY_STUDY_PAGES_AR,
    HUNDRED_DAY_PLAN_ANNOUNCED_DATE_AR,
    HUNDRED_DAY_PLAN_ANNOUNCED_LABEL_AR,
    HUNDRED_DAY_PLAN_AR,
    REPORTED_SAVINGS_AR,
    RESEARCH_AUTHORITY_STAFF_2015_AR,
    SCIENCE_MERGER_YEAR_AR,
    SCIENCE_NO_LAW_YEARS_AR,
)
from manim import (
    DOWN,
    LEFT,
    ORIGIN,
    RIGHT,
    UP,
    Arc,
    Arrow,
    Circle,
    Cylinder,
    Dot,
    Group,
    Indicate,
    LaggedStart,
    Line,
    Rectangle,
    Rotate,
    RoundedRectangle,
    ShowPassingFlash,
    UpdateFromAlphaFunc,
    VGroup,
    Wiggle,
)
from manim.animation.numbers import ChangeDecimalToValue

from chapters._helpers import (
    CH11_PLATES,
    ar_title,
    centered_stack,
    cine_linear_hud as cine,
    cue_word_timestamps as _cue_word_timestamps,
    fit_width,
    lock_2d_hud as _lock_2d_hud,
    progress_bar_rtl,
    rtl_grid,
    rtl_row,
    rtl_stack,
    smartphone_mockup,
)
from components import ShotScene
from components.arabic import ar_date_range
from components.badges import bignum, fit_arabic_text, qmark
from components.charts import animate_speedometer_gauge, rtl_bar_track, speedometer_gauge
from components.icons import PAIRED_ICON_SCALE, brand_lockup, load_product_logo
from components.cards import (
    bottom_strip as _bottom_strip,
    editorial_line as _editorial_line,
)
from components.layout import (
    align_rtl_columns,
    counter_num as _counter_num,
    divider as _divider,
    labeled_visual,
    mark_lint_ignore as _mark_lint_ignore,
    split_columns,
)
from components.shot_helpers import (
    _hdr_kw,
    attach_fg_float,
    attach_fg_flow_packets,
    attach_fg_pulse,
    clear_fg_motion,
    kb_wait,
    play_rehook_beat as _play_rehook_beat,
    shot_big as big,
)
from components.three_d import (
    _apply_tilt,
    block_3d,
    cabinet_3d,
    dossier_3d,
    frame_3d_safe,
    pedestal_3d,
    plinth_3d,
    tower_3d,
)
from components.tokens import C, EASE, SIZE
from pipeline.common import (
    CORAL,
    GOLD,
    SKY,
    TEAL,
    VIOLET,
    clamp_safe,
)

CREAM = C.CREAM

play_rehook_beat = partial(
    _play_rehook_beat,
    cue_key="s117.transparency",
    text="المعيار: النشر والشفافية",
    accent=GOLD,
    icon_name="file-earmark-check-fill",
    bottom_buff=1.55,
)


def _bridge_word_timestamps(scene, text: str, run_time: float):
    """Build per-word (start, end) windows bound directly to the `s124.end_bridge` cue."""
    return _cue_word_timestamps(scene, text, "s124.end_bridge", run_time)


def _station_monolith_3d(width: float, height: float, accent: str, *, band_accent: str | None = None) -> Group:
    """Stepped true-3D milestone monolith column atop a dark institutional pedestal."""
    band_col = band_accent if band_accent is not None else (CREAM if accent == GOLD else GOLD)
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
    _mark_lint_ignore(mono)
    mono.cap = col.crown
    return mono


def _build_encrypted_vault_3d(scene, accent: str = TEAL) -> Group:
    """Extruded true-3D encrypted data vault with glowing dial core, orbital rings & live access packets."""
    plinth = pedestal_3d(width=2.45, height=0.16, depth=1.35, top_color=accent, tilt_deg=(16, 0))
    chassis = cabinet_3d(width=1.95, height=1.85, depth=0.72, accent=accent, bays=0, tilt_deg=(16, 0))
    dial = Cylinder(radius=0.52, height=0.20, fill_color=GOLD, fill_opacity=0.94, stroke_width=0)
    dial.set_shade_in_3d(False)
    _apply_tilt(dial, (16, 0))
    chassis.next_to(plinth, UP, buff=-0.04)
    dial.match_x(chassis).match_y(chassis)
    vault_3d = Group(plinth, chassis, dial)
    frame_3d_safe(vault_3d)
    _mark_lint_ignore(vault_3d)

    ring_outer = _mark_lint_ignore(
        Circle(radius=1.38, stroke_color=accent, stroke_width=2.6, stroke_opacity=0.72, fill_opacity=0.0)
    )
    ring_inner = _mark_lint_ignore(
        Circle(radius=0.98, stroke_color=GOLD, stroke_width=2.0, stroke_opacity=0.58, fill_opacity=0.0)
    )
    ring_outer.match_x(chassis).match_y(chassis)
    ring_inner.match_x(chassis).match_y(chassis)
    access_path = _mark_lint_ignore(
        _divider(color=GOLD, width=float(ring_outer.width), orientation="h", opacity=0.0)
    )
    access_path.match_x(chassis).match_y(chassis)
    pkts = attach_fg_flow_packets(scene, access_path, color=GOLD, count=3, radius=0.065, speed=0.50)

    rig = Group(ring_outer, ring_inner, vault_3d, access_path, pkts)
    rig.vault = vault_3d
    rig.dial = dial
    rig.ring_outer = ring_outer
    return rig


def _build_archive_cabinet_3d(accent: str = CORAL) -> Group:
    """Extruded true-3D locked archive cabinet with 3 drawer bands and padlock cylinder."""
    plinth = pedestal_3d(width=2.05, height=0.14, depth=0.95, top_color=accent, tilt_deg=(16, 0))
    cabinet_body = cabinet_3d(width=1.68, height=1.52, depth=0.72, accent=accent, bays=3, tilt_deg=(16, 0))
    cabinet_body.next_to(plinth, UP, buff=-0.04)
    cabinet = Group(plinth, cabinet_body)
    frame_3d_safe(cabinet)
    lock = Cylinder(radius=0.22, height=0.14, fill_color=GOLD, fill_opacity=0.96, stroke_width=0)
    lock.set_shade_in_3d(False)
    _apply_tilt(lock, (16, 0))
    lock.match_x(cabinet_body).match_y(cabinet_body)
    _mark_lint_ignore(cabinet)
    _mark_lint_ignore(lock)
    grp = Group(cabinet, lock)
    grp.lock = lock
    grp.cabinet = cabinet
    return grp


def _build_balance_scale(tilt_rad: float = -0.10) -> Group:
    """Concrete geometric financial balance scale (fulcrum pillar, tilting beam, suspension cords & two pans)."""
    base = RoundedRectangle(
        corner_radius=0.04,
        width=1.40,
        height=0.12,
        fill_color=GOLD,
        fill_opacity=0.92,
        stroke_width=0,
    )
    pillar = Rectangle(
        width=0.12,
        height=0.96,
        fill_color=GOLD,
        fill_opacity=0.92,
        stroke_width=0,
    )
    pillar.next_to(base, UP, buff=0)
    pivot = Circle(radius=0.11, fill_color=CREAM, fill_opacity=1.0, stroke_color=GOLD, stroke_width=2.6)
    pivot.align_to(pillar, UP)

    beam = Line(LEFT * 2.15, RIGHT * 2.15, color=GOLD, stroke_width=2.8)
    beam.align_to(pivot, UP)
    pan_r = Arc(radius=0.42, start_angle=math.pi, angle=math.pi, color=CORAL, stroke_width=2.6)
    pan_r.next_to(beam.get_right(), DOWN, buff=0.34)
    pan_l = Arc(radius=0.42, start_angle=math.pi, angle=math.pi, color=VIOLET, stroke_width=2.6)
    pan_l.next_to(beam.get_left(), DOWN, buff=0.34)

    # Visible triangular suspension cords connecting beam tips to pan rims
    cord_r1 = Line(beam.get_right(), pan_r.get_left(), color=GOLD, stroke_width=2.2, stroke_opacity=0.88)
    cord_r2 = Line(beam.get_right(), pan_r.get_right(), color=GOLD, stroke_width=2.2, stroke_opacity=0.88)
    cord_l1 = Line(beam.get_left(), pan_l.get_left(), color=GOLD, stroke_width=2.2, stroke_opacity=0.88)
    cord_l2 = Line(beam.get_left(), pan_l.get_right(), color=GOLD, stroke_width=2.2, stroke_opacity=0.88)

    arm_grp = VGroup(beam, cord_r1, cord_r2, cord_l1, cord_l2, pan_r, pan_l)
    arm_grp.rotate(tilt_rad, about_point=pivot.get_center())

    scale_mob = _mark_lint_ignore(Group(base, pillar, arm_grp, pivot))
    scale_mob.beam = arm_grp
    scale_mob.pivot = pivot
    return scale_mob


# ================================================================ chapter 14
class S111ThreeTests(ShotScene):
    """Animated 3-instrument test rig atop 3D plinths with generous divider spacing."""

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
        hdr = g.header_zone("ثلاثة اختبارات عملية", accent=GOLD, title_size=52)

        # Concrete 3D domain objects atop level plinths (zero bare Bootstrap icons)
        ledger_base = pedestal_3d(width=1.48, height=0.12, depth=0.52, top_color=GOLD, tilt_deg=(16, -16))
        lb1 = block_3d(width=0.28, height=0.98, depth=0.26, color=GOLD, fill_opacity=0.95, tilt_deg=(16, -16))
        lb2 = block_3d(width=0.28, height=0.68, depth=0.26, color=SKY, fill_opacity=0.95, tilt_deg=(16, -16))
        lb3 = block_3d(width=0.28, height=0.44, depth=0.26, color=TEAL, fill_opacity=0.95, tilt_deg=(16, -16))
        lb_row = rtl_row(lb1, lb2, lb3, buff=0.14, aligned_edge=DOWN)
        lb_row.next_to(ledger_base, UP, buff=-0.02).match_x(ledger_base)
        vis1 = Group(ledger_base, lb_row)
        frame_3d_safe(vis1)
        _mark_lint_ignore(vis1)

        vis2 = dossier_3d(
            width=1.18,
            cover_color=C.SURFACE_DEEP,
            page_color=C.CREAM,
            accent=TEAL,
            clause_lines=4,
            tilt_deg=(16, -20),
            bg=C.BG,
        )
        _mark_lint_ignore(vis2)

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
        _mark_lint_ignore(vis3)

        def _test_col(num_str: str, vis: Group, title: str, sub: str, accent: str, title_col: str, mw: float) -> Group:
            badge = bignum(num_str, size=40, color=title_col, bg=C.BG)
            ttl = fit_arabic_text(
                title, max_width=mw, size=SIZE.card_title, color=title_col, bg=C.BG,
                max_lines=1, aligned_edge=RIGHT, strict_single_line=True,
            )
            hdr_line = rtl_row(badge, ttl, buff=0.16, aligned_edge=ORIGIN)
            sub_m = _editorial_line(sub, accent, max_width=mw, size=SIZE.body, color=CREAM)
            txt_blk = rtl_stack(hdr_line, sub_m, buff=0.16, aligned_edge=RIGHT)
            pl = plinth_3d(2.85, accent)
            col = centered_stack(vis, txt_blk, pl, buff=0.22)
            col.visual_mob = vis
            col.title_mob = ttl
            col.plinth_mob = pl
            col.ic = vis
            return col

        c1 = _test_col("1", vis1, "الحساب", "كشف الكلفة", GOLD, C.GOLD_LIGHT, 3.20)
        c2 = _test_col("2", vis2, "القانون", "نشر المسودة", TEAL, C.TEAL_LIGHT, 3.20)
        c3 = _test_col("3", vis3, "الموبايل", "بلا ورق", VIOLET, C.TEXT_LAVENDER, 3.10)
        d1 = _divider(color=C.BORDER, height=3.4, orientation="v", stroke_width=1.4, opacity=0.48)
        d2 = _divider(color=C.BORDER, height=3.4, orientation="v", stroke_width=1.4, opacity=0.48)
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
        _fg = [
            ("float", c1.ic, {"amp": 0.035, "freq": 1.5, "phase": 0.0}),
            ("float", c2.ic, {"amp": 0.035, "freq": 1.5, "phase": 1.0}),
            ("float", c3.ic, {"amp": 0.035, "freq": 1.5, "phase": 2.0}),
        ]
        cine(
            self,
            p,
            hdr,
            [(c1, "pop"), (d1, "fade"), (c2, "pop"), (d2, "fade"), (c3, "pop"), (bottom, "rise")],
            fg_motion=_fg,
            **_hdr_kw(g, hdr),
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

    def construct(self):
        p = CH11_PLATES.plate(
            "archive.jpg",
            darken=0.74,
            tint=0.62,
            blur=4,
            focus=(0.5, 0.45),
            scrims=(("top", 0.92, 0.48), ("bottom", 0.94, 0.62)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("الدراسة والجدوى: وثيقتان؟", accent=GOLD, title_size=52)

        # RIGHT: Shared 1:1.414 Portrait 3D 133-page study dossier + crisp single-line status
        r_doc = dossier_3d(
            width=1.34,
            cover_color=C.SURFACE_DEEP,
            page_color=C.CREAM,
            accent=TEAL,
            clause_lines=4,
            tilt_deg=(16, -22),
            bg=C.BG,
        )
        _mark_lint_ignore(r_doc)
        r_ttl = fit_arabic_text(
            f"دراسة {FEASIBILITY_STUDY_PAGES_AR}", max_width=4.65, size=SIZE.card_title, color=C.TEAL_LIGHT, bg=C.BG,
            max_lines=1, aligned_edge=RIGHT, strict_single_line=True,
        )
        r_sub = _editorial_line("بلا نص منشور", CORAL, max_width=4.65, size=SIZE.body, color=CREAM)
        r_text = rtl_stack(r_ttl, r_sub, buff=0.18, aligned_edge=RIGHT)

        divider = _divider(color=C.BORDER, height=3.4, orientation="v", stroke_width=1.4, opacity=0.48)

        # LEFT: Shared 1:1.414 Portrait 3D June 2026 feasibility dossier + crisp single-line status
        l_doc = dossier_3d(
            width=1.34,
            cover_color=C.SURFACE_DEEP,
            page_color=C.CREAM,
            accent=CORAL,
            clause_lines=4,
            tilt_deg=(16, -22),
            bg=C.BG,
        )
        _mark_lint_ignore(l_doc)
        l_ttl = fit_arabic_text(
            "جدوى حزيران 2026", max_width=4.65, size=SIZE.card_title, color="#FFD6DE", bg=C.BG,
            max_lines=1, aligned_edge=RIGHT, strict_single_line=True,
        )
        l_sub = _editorial_line("بلا كلفة معلنة", CORAL, max_width=4.65, size=SIZE.body, color=CREAM)
        l_text = rtl_stack(l_ttl, l_sub, buff=0.18, aligned_edge=RIGHT)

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
        _fg = [
                ("float", r_doc, {"amp": 0.035, "freq": 1.5, "phase": 0.0}),
                ("float", l_doc, {"amp": 0.035, "freq": 1.5, "phase": 1.4}),
            ]
        cine(
            self,
            p,
            hdr,
            [(right_col, "rise"), (divider, "fade"), (left_col, "rise"), (bottom, "pop")],
            fg_motion=_fg,
            **_hdr_kw(g, hdr),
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
    """Animated countdown/calendar clock dial (3 أشهر) + 0% live stalled progress bar."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s113_draft_three_month_deadline.jpg",
            darken=0.84,
            tint=0.66,
            focus=(0.62, 0.45),
            blur=6,
            scrims=(("top", 0.94, 0.48), ("bottom", 0.94, 0.58)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("مهلة الثلاثة أشهر", accent=GOLD, title_size=52)

        # RIGHT: Detailed 12-tick Countdown Clock Dial centered over '3 أشهر' (animated 0 -> 3)
        clock_ring = _mark_lint_ignore(Circle(radius=0.56, fill_color=C.SURFACE_DEEP, fill_opacity=0.95, stroke_color=GOLD, stroke_width=3.0))
        clock_ticks = VGroup()
        for k in range(12):
            ang = math.pi / 2.0 - k * (2.0 * math.pi / 12.0)
            r_in = 0.41 if k % 3 == 0 else 0.46
            r_out = 0.52
            tick = Line(
                [r_in * math.cos(ang), r_in * math.sin(ang), 0.0],
                [r_out * math.cos(ang), r_out * math.sin(ang), 0.0],
                color=GOLD if k % 3 == 0 else C.TEXT_MUTED,
                stroke_width=2.4 if k % 3 == 0 else 1.4,
            )
            clock_ticks.add(tick)
        _mark_lint_ignore(clock_ticks)
        clock_arc = _mark_lint_ignore(Arc(radius=0.56, start_angle=math.pi / 2.0, angle=-math.pi * 0.5, color=CORAL, stroke_width=3.4))
        clock_hand = _mark_lint_ignore(Line([0.0, 0.0, 0.0], [0.0, 0.36, 0.0], color=CREAM, stroke_width=3.2))
        clock_pivot = _mark_lint_ignore(Dot([0.0, 0.0, 0.0], radius=0.06, color=GOLD))
        clock_dial = Group(clock_ring, clock_ticks, clock_arc, clock_hand, clock_pivot)

        num = _counter_num(0, num_decimal_places=0, size=72, color=GOLD, weight="BOLD")
        unit = ar_title("أشهر", size=SIZE.body, weight="NORMAL", color=CREAM, max_width=2.2, alignment="RIGHT", strict_single_line=True)
        hero_top = rtl_row(num, unit, buff=0.14, aligned_edge=DOWN)
        hero_sub = ar_title("غير ملزمة", size=SIZE.body, weight="NORMAL", color="#FFD6DE", max_width=2.8, alignment="CENTER", strict_single_line=True)
        right_hero = centered_stack(clock_dial, hero_top, hero_sub, buff=0.14)

        divider = _divider(color=GOLD, height=2.2, orientation="v", stroke_width=1.4, opacity=0.48)
        q_title = fit_arabic_text(
            "أين نص المسودة وموعدها؟",
            max_width=7.25,
            size=SIZE.card_title,
            color=C.GOLD_LIGHT,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        q_sub = ar_title(
            "وعد سياسي بلا جدول نافذ",
            size=SIZE.body,
            weight="NORMAL",
            color=CREAM,
            max_width=7.25,
            alignment="RIGHT",
            strict_single_line=True,
        )
        q_caveat = ar_title(
            DRAFT_LAW_DEADLINE_CAVEAT_AR,
            size=SIZE.body,
            weight="NORMAL",
            color="#FFD6DE",
            max_width=7.25,
            alignment="RIGHT",
            strict_single_line=True,
        )
        left_q = rtl_stack(q_title, _divider(color=CORAL, width=1.5, height=0.055, orientation="h", style="bar", opacity=0.92), q_sub, q_caveat, buff=0.18, aligned_edge=RIGHT)
        top_row = rtl_row(right_hero, divider, left_q, buff=0.28)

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
            published_bar.value_mob.set_color("#FFD6DE")
        body = rtl_stack(top_row, published_bar, buff=0.34, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.32)
        _fg = [
            ("float", clock_dial, {"amp": 0.03, "freq": 1.4, "phase": 0.0}),
            ("pulse", clock_arc, {"base_opacity": 0.72, "amp": 0.24, "freq": 2.2, "phase": 0.8}),
        ]
        cine(
            self,
            p,
            hdr,
            [(right_hero, "pop"), (divider, "fade"), (left_q, "rise"), (published_bar, "rise")],
            fg_motion=_fg,
            **_hdr_kw(g, hdr),
            live_beats=lambda: [
                (
                    [
                        Rotate(clock_hand, angle=-math.pi * 0.75, about_point=clock_pivot.get_center()),
                        ChangeDecimalToValue(num, 3),
                    ],
                    1.15,
                    EASE.expressive,
                ),
            ],
        )


class S114HundredDayPlan(ShotScene):
    """Clean rebuild: 3D 100-day milestone track anchored to the 18 Nov 2026 announcement inside 10% safe margins."""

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
        hdr = g.header_zone("خطة المئة يوم وحدها", accent=SKY, title_size=52)

        def _mile_lbl(t: str, s: str, col: str, mw: float) -> Group:
            t_mob = fit_arabic_text(t, max_width=mw, size=SIZE.card_title, color=col, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
            s_mob = fit_arabic_text(s, max_width=mw, size=SIZE.body, weight="Regular", color=C.TEXT_SOFT, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
            blk = rtl_stack(t_mob, s_mob, buff=0.16, aligned_edge=RIGHT)
            blk.title_mob = t_mob
            return blk

        s1 = _mile_lbl(HUNDRED_DAY_PLAN_ANNOUNCED_DATE_AR, HUNDRED_DAY_PLAN_ANNOUNCED_LABEL_AR, C.GOLD_LIGHT, 4.90)
        s2 = _mile_lbl(HUNDRED_DAY_PLAN_AR, "من بدئها", "#FFC8D4", 2.55)
        s3 = _mile_lbl("الشرط", "إعلان النتائج", "#B8E6FF", 3.15)
        d1 = _divider(color=GOLD, height=1.8, orientation="v", stroke_width=1.4, opacity=0.45)
        d2 = _divider(color=SKY, height=1.8, orientation="v", stroke_width=1.4, opacity=0.45)
        labels = rtl_row(s1, d1, s2, d2, s3, buff=0.34, aligned_edge=UP)
        align_rtl_columns([s1, s2, s3])

        # Extruded 3D milestone track rail + 3 cylindrical station beacons aligned directly over each column
        def _cyl_node(accent: str) -> Cylinder:
            c = Cylinder(radius=0.28, height=0.22, fill_color=accent, fill_opacity=0.96, stroke_width=0)
            c.set_shade_in_3d(False)
            _apply_tilt(c, (24, 0))
            _mark_lint_ignore(c)
            return c

        n1 = _cyl_node(GOLD)
        n2 = _cyl_node(CORAL)
        n3 = _cyl_node(SKY)
        n1.match_x(s1)
        n2.match_x(s2)
        n3.match_x(s3)
        rail_span = max(9.6, float(n1.get_x() - n3.get_x()) + 1.20)
        rail_3d = block_3d(
            width=rail_span,
            height=0.16,
            depth=0.36,
            color=SKY,
            fill_opacity=0.86,
            tilt_deg=(16, 0),
        )
        _mark_lint_ignore(rail_3d)
        rail_3d.match_x(labels).match_y(n2)
        for nd in (n1, n2, n3):
            nd.match_y(rail_3d)
        flow_ln = _mark_lint_ignore(
            _divider(color=GOLD, width=max(8.4, float(n1.get_x() - n3.get_x())), orientation="h", opacity=0.0)
        )
        flow_ln.match_x(rail_3d).match_y(rail_3d)
        pkts = attach_fg_flow_packets(self, flow_ln, color=GOLD, count=3, radius=0.07, speed=0.42)
        nodes_row = Group(n1, n2, n3)
        track_grp = Group(rail_3d, flow_ln, nodes_row, pkts)
        track_grp.next_to(labels, UP, buff=0.46)

        bottom = _bottom_strip(
            "الالتزام يبدأ بموعد البداية ونشر النتائج",
            "#B8E6FF",
            width=11.0,
            size=SIZE.body,
            weight="Regular",
        )
        bottom.next_to(labels, DOWN, buff=0.42).match_x(labels)
        body = Group(track_grp, labels, bottom)
        g.place_in_body(body, header_mob=hdr, gap=0.38)
        _fg = [
            ("pulse", n1, {"base_opacity": 0.72, "amp": 0.22, "freq": 2.0, "phase": 0.0}),
            ("pulse", n2, {"base_opacity": 0.72, "amp": 0.22, "freq": 2.0, "phase": 1.0}),
            ("pulse", n3, {"base_opacity": 0.72, "amp": 0.22, "freq": 2.0, "phase": 2.0}),
        ]
        cine(
            self,
            p,
            hdr,
            [(track_grp, "create"), (labels, "rise"), (bottom, "pop")],
            fg_motion=_fg,
            **_hdr_kw(g, hdr),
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

    def construct(self):
        p = CH11_PLATES.plate(
            "s115_draft_must_settle_powers.jpg",
            darken=0.72,
            tint=0.60,
            blur=3,
            focus=(0.5, 0.45),
            scrims=(("top", 0.92, 0.48), ("bottom", 0.94, 0.60)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("القانون يحسم الصلاحيات", accent=GOLD, title_size=52)

        def _agency_pillar_3d(ttl: str, sub: str, col: str) -> Group:
            blk = tower_3d(
                width=0.38,
                height=0.88,
                depth=0.38,
                color=C.SURFACE_DEEP,
                accent=col,
                floors=2,
                tilt_deg=(14, -18),
            )
            _mark_lint_ignore(blk)
            t = fit_arabic_text(ttl, max_width=3.35, size=SIZE.card_title, color=col, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
            s = ar_title(sub, size=SIZE.body, weight="NORMAL", color=CREAM, max_width=3.35, alignment="RIGHT", strict_single_line=True)
            return rtl_row(blk, rtl_stack(t, s, buff=0.10, aligned_edge=RIGHT), buff=0.14)

        # RIGHT column: 2 agency pillar blocks
        c1 = _agency_pillar_3d("الاتصالات", "الشبكات", "#B8E6FF")
        c3 = _agency_pillar_3d("هيئة الإعلام", "التنظيم", "#E2D9FF")
        right_agencies = rtl_stack(c1, c3, buff=0.52, aligned_edge=RIGHT)

        # CENTER: Shared 1:1.414 Portrait 3D legislative draft folio
        law_folio = dossier_3d(
            width=1.48,
            cover_color=C.SURFACE_DEEP,
            page_color=C.CREAM,
            accent=GOLD,
            clause_lines=4,
            tilt_deg=(16, -20),
            bg=C.BG,
        )
        _mark_lint_ignore(law_folio)
        folio_cap = ar_title(
            "المسودة",
            size=SIZE.body,
            weight="NORMAL",
            color=C.GOLD_LIGHT,
            max_width=2.40,
            alignment="CENTER",
            strict_single_line=True,
        )
        center_hub = Group(law_folio, folio_cap).arrange(DOWN, buff=0.16)

        # LEFT column: 2 agency pillar blocks
        c2 = _agency_pillar_3d("المركزي", "المدفوعات", C.TEAL_LIGHT)
        c4 = _agency_pillar_3d("الإقليم", "التنسيق", C.GOLD_LIGHT)
        left_agencies = rtl_stack(c2, c4, buff=0.52, aligned_edge=RIGHT)

        # Animated horizontal boundary conduits feeding into the central 3D law folio
        conduit_r = _mark_lint_ignore(_divider(color=GOLD, width=0.56, orientation="h", stroke_width=2.4, opacity=0.80))
        conduit_l = _mark_lint_ignore(_divider(color=GOLD, width=0.56, orientation="h", stroke_width=2.4, opacity=0.80))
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
        _fg = [
                ("float", law_folio, {"amp": 0.04, "freq": 1.5}),
                ("pulse", law_folio.header_bar, {"base_opacity": 0.72, "amp": 0.24, "freq": 2.2}),
            ]
        cine(
            self,
            p,
            hdr,
            [(center_hub, "grow"), (right_agencies, "pop"), (link_r, "create"), (left_agencies, "pop"), (link_l, "create"), (bottom, "rise")],
            fg_motion=_fg,
            **_hdr_kw(g, hdr),
            live_beats=lambda: [
                (
                    [
                        Indicate(law_folio.header_bar, scale_factor=1.14, color=GOLD),
                        ShowPassingFlash(conduit_r.copy().set_color(CREAM), time_width=0.5),
                        ShowPassingFlash(conduit_l.copy().set_color(CREAM), time_width=0.5),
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
            darken=0.88,
            tint=0.70,
            blur=10,
            scrims=(("top", 0.94, 0.48), ("bottom", 0.96, 0.58)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("حماية بنص قانوني صريح", accent=TEAL, title_size=52)

        # RIGHT (Primary): 3D Encrypted Data Vault with animated access rings & flow packets
        vault_rig = _build_encrypted_vault_3d(self, TEAL)
        vault_lbl = fit_arabic_text(
            "خزنة محمية",
            max_width=3.80,
            size=SIZE.card_title,
            color=C.GOLD_LIGHT,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        right_col = Group(vault_rig, vault_lbl).arrange(DOWN, buff=0.20)

        divider = _divider(color=TEAL, height=3.6, orientation="v", stroke_width=1.4, opacity=0.48)

        # LEFT (Secondary): Hierarchical Legal Safeguard Rows
        sec_hdr = fit_arabic_text(
            "ضمانات النص القانوني",
            max_width=6.20,
            size=SIZE.card_title,
            color=C.TEAL_LIGHT,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        i1 = _editorial_line("حماية بيانات المواطنين", TEAL, max_width=6.20, size=SIZE.body, color=CREAM)
        i2 = _editorial_line("ضوابط البيانات السرية", CORAL, max_width=6.20, size=SIZE.body, color=CREAM)
        i3 = _editorial_line("ضمان حقوق الباحثين", GOLD, max_width=6.20, size=SIZE.body, color=CREAM)
        items = rtl_stack(sec_hdr, i1, i2, i3, buff=0.34, aligned_edge=RIGHT)

        body = split_columns(right_col, items, buff=0.46, divider=divider, align_y_target=vault_rig)
        g.place_in_body(body, header_mob=hdr, gap=0.40)
        _fg = [
                ("float", vault_rig.vault, {"amp": 0.035, "freq": 1.5}),
                ("pulse", vault_rig.ring_outer, {"base_opacity": 0.48, "amp": 0.30, "freq": 2.2}),
            ]
        cine(
            self,
            p,
            hdr,
            [(right_col, "grow"), (divider, "fade"), (sec_hdr, "rise"), (i1, "rise"), (i2, "rise"), (i3, "rise")],
            fg_motion=_fg,
            **_hdr_kw(g, hdr),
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

    def construct(self):
        p = CH11_PLATES.plate(
            "s111_test_transparent_account.jpg",
            darken=0.86,
            tint=0.68,
            blur=3,
            focus=(0.5, 0.45),
            scrims=(("top", 0.94, 0.48), ("bottom", 0.94, 0.58)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("المسودة: وين الدليل؟", accent=GOLD, title_size=52)

        # RIGHT (Primary): Shared 1:1.414 Portrait 3D Sealed Draft Dossier + clear Primary > Secondary hierarchy
        r_dossier = dossier_3d(
            width=1.32,
            cover_color=C.SURFACE_DEEP,
            page_color=C.CREAM,
            accent=TEAL,
            clause_lines=4,
            tilt_deg=(16, -20),
            bg=C.BG,
        )
        _mark_lint_ignore(r_dossier)
        r_ttl = fit_arabic_text(
            "بلا إعلان إعداد",
            max_width=4.85,
            size=SIZE.card_title,
            color=C.TEAL_LIGHT,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        r_sub = _editorial_line("غياب المصدر جواب", TEAL, max_width=4.95, size=SIZE.body, color=CREAM)
        r_text = rtl_stack(r_ttl, r_sub, buff=0.18, aligned_edge=RIGHT)

        divider = _divider(color=GOLD, height=3.4, orientation="v", stroke_width=1.4, opacity=0.48)

        # LEFT (Secondary): 3D Locked Archive Cabinet + clear Primary > Secondary hierarchy
        l_cabinet = _build_archive_cabinet_3d(CORAL)
        l_ttl = fit_arabic_text(
            "انكتبت بلا نشر",
            max_width=4.85,
            size=SIZE.card_title,
            color="#FFE4E9",
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        l_sub = _editorial_line("إجراء بلا شفافية", CORAL, max_width=4.95, size=SIZE.body, color=CREAM)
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
        self.divider = divider
        self.right_icon = r_dossier
        self.left_icon = l_cabinet
        _fg = [
                ("float", r_dossier, {"amp": 0.035, "freq": 1.5, "phase": 0.0}),
                ("float", l_cabinet, {"amp": 0.035, "freq": 1.5, "phase": 1.3}),
                ("pulse", l_cabinet.lock, {"base_opacity": 0.72, "amp": 0.24, "freq": 2.2}),
            ]
        cine(
            self,
            p,
            hdr,
            [(right_col, "rise"), (divider, "fade"), (left_col, "pop"), (bottom, "rise")],
            fg_motion=_fg,
            **_hdr_kw(g, hdr),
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
        play_rehook_beat(self, cue_key="s117.transparency")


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
        hdr = g.header_zone("مطلوب خطة المئة يوم", accent=SKY, title_size=52)

        # 3 stepped rising 3D monoliths (RIGHT -> LEFT: البداية -> النهاية -> النتائج)
        m1 = _station_monolith_3d(1.30, 0.85, TEAL)
        m2 = _station_monolith_3d(1.30, 1.30, GOLD, band_accent=CREAM)
        m3 = _station_monolith_3d(1.30, 1.75, VIOLET)

        def _stage(mono: Group, ttl: str, sub: str, col: str, mw: float) -> Group:
            t = fit_arabic_text(ttl, max_width=mw, size=SIZE.card_title, color=col, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
            s = fit_arabic_text(sub, max_width=mw, size=SIZE.body, weight="Regular", color=C.TEXT_SOFT, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
            return centered_stack(mono, t, s, buff=0.18)

        st1 = _stage(m1, "البداية", "الانطلاق", C.TEAL_LIGHT, 3.15)
        st2 = _stage(m2, "النهاية", "الختام", C.GOLD_LIGHT, 3.15)
        st3 = _stage(m3, "النتائج", "أرقام معلنة", "#E2D9FF", 3.30)
        stages_only = rtl_row(st1, st2, st3, buff=1.18, aligned_edge=DOWN)
        a1 = _mark_lint_ignore(Arrow(RIGHT * 0.44, LEFT * 0.44, buff=0, color=GOLD, stroke_width=2.6))
        a2 = _mark_lint_ignore(Arrow(RIGHT * 0.44, LEFT * 0.44, buff=0, color=GOLD, stroke_width=2.6))
        a1.match_x(Group(m1, m2)).match_y(m1)
        a2.match_x(Group(m2, m3)).match_y(m2)
        stations_row = Group(stages_only, a1, a2)

        # Operational dashboard 3D base rail with continuous live progress packets
        dash_rail = plinth_3d(10.6, SKY, height=0.07, depth=0.22)
        flow_ln = _mark_lint_ignore(_divider(color=GOLD, width=10.0, orientation="h", opacity=0.0))
        flow_ln.match_x(dash_rail).match_y(dash_rail)
        pkts = attach_fg_flow_packets(self, flow_ln, color=GOLD, count=4, radius=0.07, speed=0.46)
        rail_grp = Group(dash_rail, flow_ln, pkts)

        body = Group(stations_row, rail_grp).arrange(DOWN, buff=0.34)
        g.place_in_body(body, header_mob=hdr, gap=0.34)
        _fg = [
                ("pulse", m1.cap, {"base_opacity": 0.72, "amp": 0.24, "freq": 2.0, "phase": 0.0}),
                ("pulse", m2.cap, {"base_opacity": 0.72, "amp": 0.24, "freq": 2.0, "phase": 1.0}),
                ("pulse", m3.cap, {"base_opacity": 0.72, "amp": 0.24, "freq": 2.0, "phase": 2.0}),
            ]
        cine(
            self,
            p,
            hdr,
            [(rail_grp, "create"), (st1, "pop"), (a1, "fade"), (st2, "pop"), (a2, "fade"), (st3, "pop")],
            fg_motion=_fg,
            **_hdr_kw(g, hdr),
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
        hdr = g.header_zone("اختبار الحساب الشفاف", accent=GOLD, title_size=52)

        # TOP BAND: Concrete 3D $150M Financial Ledger (RIGHT: single-line Cairo 150 مليون دولار + subtitle, LEFT: 3D extruded ledger bars atop plinth)
        savings_metric = fit_arabic_text(
            REPORTED_SAVINGS_AR,
            max_width=5.40,
            size=SIZE.h1,
            color="#FFE082",
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        lead = ar_title(
            "بلا منهجية منشورة",
            size=SIZE.body,
            weight="NORMAL",
            color="#FFD6DE",
            max_width=5.40,
            alignment="RIGHT",
            strict_single_line=True,
        )
        ledger_text = rtl_stack(savings_metric, lead, buff=0.16, aligned_edge=RIGHT)
        ledger_rail = _mark_lint_ignore(
            RoundedRectangle(
                corner_radius=0.04,
                width=0.09,
                height=max(1.30, float(ledger_text.height)),
                fill_color=GOLD,
                fill_opacity=0.95,
                stroke_width=0,
            )
        )
        ledger_right = rtl_row(ledger_rail, ledger_text, buff=0.20)

        bar_base = plinth_3d(4.45, GOLD, height=0.07, depth=0.22, fill_opacity=0.90)
        b_col1 = block_3d(width=0.66, height=1.34, depth=0.42, color=GOLD, fill_opacity=0.94, tilt_deg=(16, -16))
        b_col2 = block_3d(width=0.66, height=0.88, depth=0.42, color=SKY, fill_opacity=0.94, tilt_deg=(16, -16))
        b_col3 = block_3d(width=0.66, height=0.46, depth=0.42, color=CORAL, fill_opacity=0.94, tilt_deg=(16, -16))
        for m in (b_col1, b_col2, b_col3):
            _mark_lint_ignore(m)
        bars_3d = rtl_row(b_col1, b_col2, b_col3, buff=0.48, aligned_edge=DOWN)
        bars_3d.next_to(bar_base, UP, buff=0.02).match_x(bar_base)
        b_lbl1 = fit_arabic_text(
            "الوفورات", max_width=1.28, size=SIZE.body, weight="Regular", color=C.GOLD_LIGHT, bg=C.BG,
            max_lines=1, aligned_edge=RIGHT, strict_single_line=True,
        ).next_to(bar_base, DOWN, buff=0.10).match_x(b_col1)
        b_lbl2 = fit_arabic_text(
            "الكلفة", max_width=1.18, size=SIZE.body, weight="Regular", color="#B8E6FF", bg=C.BG,
            max_lines=1, aligned_edge=RIGHT, strict_single_line=True,
        ).next_to(bar_base, DOWN, buff=0.10).match_x(b_col2)
        b_lbl3 = fit_arabic_text(
            "الفجوة", max_width=1.18, size=SIZE.body, weight="Regular", color="#FFD6DE", bg=C.BG,
            max_lines=1, aligned_edge=RIGHT, strict_single_line=True,
        ).next_to(bar_base, DOWN, buff=0.10).match_x(b_col3)
        bar_labels = Group(b_lbl1, b_lbl2, b_lbl3)
        ledger_bars = Group(bar_base, bars_3d, bar_labels)
        frame_3d_safe(bars_3d)

        divider = _divider(color=GOLD, height=1.75, orientation="v", stroke_width=1.4, opacity=0.48)
        ledger = split_columns(ledger_right, ledger_bars, divider=divider, buff=0.52)
        ledger_sep = _divider(color=GOLD, width=11.0, orientation="h", stroke_width=1.4, opacity=0.42)

        # BOTTOM BAND: 3 symmetric single-line audit question columns filling the full 80% safe width
        def _audit_col(num_str: str, text: str, accent: str, light_col: str, *, max_width: float = 3.20) -> Group:
            badge = bignum(num_str, size=42, color=light_col, bg=C.BG)
            bar = _mark_lint_ignore(
                RoundedRectangle(
                    corner_radius=0.04,
                    width=0.90,
                    height=0.07,
                    fill_color=accent,
                    fill_opacity=0.95,
                    stroke_width=0,
                )
            )
            lbl = fit_arabic_text(
                text,
                max_width=max_width,
                size=SIZE.body,
                weight="Regular",
                color=CREAM,
                bg=C.BG,
                max_lines=1,
                aligned_edge=RIGHT,
                strict_single_line=True,
            )
            col = rtl_stack(badge, bar, lbl, buff=0.14, aligned_edge=RIGHT)
            col.bar = bar
            return col

        q1 = _audit_col("1", "ما تعريف الثانية بعد النفط؟", GOLD, C.GOLD_LIGHT, max_width=4.05)
        q2 = _audit_col("2", "سنوي أم مرة واحدة؟", SKY, "#B8E6FF", max_width=3.15)
        q3 = _audit_col("3", "أين كشف المنهجية؟", CORAL, "#FFD6DE", max_width=3.05)
        qd1 = _divider(color=C.BORDER, height=1.65, orientation="v", stroke_width=1.4, opacity=0.45)
        qd2 = _divider(color=C.BORDER, height=1.65, orientation="v", stroke_width=1.4, opacity=0.45)
        questions = rtl_row(q1, qd1, q2, qd2, q3, buff=0.26, aligned_edge=UP)

        body = centered_stack(ledger, ledger_sep, questions, buff=0.34)
        g.place_in_body(body, header_mob=hdr, gap=0.36)
        _fg = [
            ("float", ledger_bars, {"amp": 0.03, "freq": 1.4, "phase": 0.0}),
            ("pulse", q3.bar, {"base_opacity": 0.72, "amp": 0.24, "freq": 2.2, "phase": 0.7}),
        ]

        def _grow_bar(bar_mob):
            base_pt = bar_mob.get_bottom().copy()
            prev = [1.0]

            def _upd(mob, alpha):
                t = max(0.08, float(alpha))
                mob.stretch_to_fit_height(max(0.04, mob.height * (t / prev[0])))
                mob.align_to(base_pt, DOWN)
                prev[0] = t

            return UpdateFromAlphaFunc(bar_mob, _upd)

        cine(
            self,
            p,
            hdr,
            [(ledger, "grow"), (ledger_sep, "fade"), (q1, "rise"), (qd1, "fade"), (q2, "rise"), (qd2, "fade"), (q3, "pop")],
            fg_motion=_fg,
            **_hdr_kw(g, hdr),
            live_beats=lambda: [
                (
                    [
                        LaggedStart(
                            _grow_bar(b_col1),
                            _grow_bar(b_col2),
                            _grow_bar(b_col3),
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
            darken=0.74,
            tint=0.62,
            focus=(0.58, 0.5),
            blur=7,
            scrims=(("top", 0.95, 0.52), ("bottom", 0.94, 0.60)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("اختبار واحد يكفي", accent=TEAL, title_size=52)

        # RIGHT (Primary / Hero in RTL): Commanding tall ~9:19.5 smartphone mockup atop 3D plinth
        ur_logo_phone = load_product_logo("ur_portal.png", height=0.46)
        ur_logo_phone.lint_ignore = True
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
        phone_plinth = plinth_3d(2.60, TEAL)
        right_col = Group(phone, phone_plinth).arrange(DOWN, buff=0.10)
        divider = _divider(color=TEAL, height=4.7, orientation="v", stroke_width=1.4, opacity=0.48)

        def _step_row(num_str: str, text: str, col: str) -> Group:
            n = bignum(num_str, size=52, color=col, bg=C.BG)
            bar = _mark_lint_ignore(Rectangle(width=0.07, height=0.52, fill_color=col, fill_opacity=0.88, stroke_width=0))
            t = fit_arabic_text(
                text,
                max_width=6.60,
                size=42,
                weight="Regular",
                color=CREAM,
                bg=C.BG,
                max_lines=1,
                aligned_edge=RIGHT,
                strict_single_line=True,
            )
            return rtl_row(n, bar, t, buff=0.22)

        r1 = _step_row("1", "نختار معاملة منكم", C.TEAL_LIGHT)
        r2 = _step_row("2", "نعلنها قبل الاختبار", C.GOLD_LIGHT)
        r3 = _step_row("3", "ننجزها بلا ورق", "#B8E6FF")
        steps = rtl_stack(r1, r2, r3, buff=0.56, aligned_edge=RIGHT)

        body = rtl_row(right_col, divider, steps, buff=1.45)
        steps.match_y(phone)
        g.place_in_body(body, header_mob=hdr, gap=0.24)
        _fg = [
                ("pulse", phone.bio_ring, {"base_opacity": 0.90, "amp": 0.10, "freq": 2.0, "scale_amp": 0.05}),
                ("pulse", phone_plinth, {"base_opacity": 0.65, "amp": 0.25, "freq": 2.0}),
            ]
        cine(
            self,
            p,
            hdr,
            [(right_col, "grow"), (divider, "fade"), (r1, "rise"), (r2, "rise"), (r3, "pop")],
            fg_motion=_fg,
            **_hdr_kw(g, hdr),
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

    def construct(self):
        p = CH11_PLATES.plate(
            "extra-sources/s02-s08-paper-bundles-bound-string-pexels-bozo-gunjajevic.jpg",
            darken=0.82,
            tint=0.62,
            blur=4,
            focus=(0.50, 0.50),
            scrims=(("top", 0.92, 0.46), ("bottom", 0.94, 0.56)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("سؤال التعليقات", accent=GOLD, title_size=52)

        # RIGHT (Primary): Interactive Viewer Comment Thread Mockup with live pulse highlight
        thread_shell = _mark_lint_ignore(
            RoundedRectangle(
                corner_radius=0.18,
                width=5.45,
                height=3.65,
                fill_color=C.SURFACE_DEEP,
                fill_opacity=0.95,
                stroke_color=TEAL,
                stroke_width=2.6,
            )
        )
        top_bar = _mark_lint_ignore(
            RoundedRectangle(corner_radius=0.04, width=5.06, height=0.09, fill_color=TEAL, fill_opacity=0.90, stroke_width=0)
        )
        top_bar.next_to(thread_shell.get_top() + DOWN * 0.04, DOWN, buff=0).match_x(thread_shell)

        def _comment_row(txt: str, col: str, *, active: bool = False) -> Group:
            av = _mark_lint_ignore(
                Circle(radius=0.22, fill_color=col, fill_opacity=0.28, stroke_color=col, stroke_width=2.6)
            )
            av_dot = _mark_lint_ignore(Dot(radius=0.07, color=col))
            av_dot.match_x(av).match_y(av)
            avatar = VGroup(av, av_dot)
            lbl = fit_arabic_text(
                txt,
                max_width=4.15,
                size=SIZE.body,
                weight="Regular",
                color=CREAM if active else C.TEXT_SOFT,
                bg=C.SURFACE_DEEP,
                max_lines=1,
                aligned_edge=RIGHT,
                strict_single_line=True,
            )
            row = rtl_row(avatar, lbl, buff=0.20)
            if active:
                hl = _mark_lint_ignore(
                    RoundedRectangle(
                        corner_radius=0.12,
                        width=4.95,
                        height=0.86,
                        fill_color=TEAL,
                        fill_opacity=0.16,
                        stroke_color=GOLD,
                        stroke_width=2.2,
                    )
                )
                row.align_to(hl.get_right() + LEFT * 0.16, RIGHT).match_y(hl)
                grp = Group(hl, row)
                grp.highlight = hl
                return grp
            return row

        cm1 = _comment_row("الجواز والبطاقة", GOLD, active=True)
        cm2 = _comment_row("إجازة السوق", SKY, active=False)
        cm3 = _comment_row("التسجيل العقاري", TEAL, active=False)
        cursor_bar = _mark_lint_ignore(
            Rectangle(width=4.70, height=0.08, fill_color=GOLD, fill_opacity=0.82, stroke_width=0)
        )
        thread_inner = rtl_stack(cm1, cm2, cm3, cursor_bar, buff=0.24, aligned_edge=RIGHT)
        thread_inner.match_x(thread_shell).match_y(thread_shell)
        thread_mockup = Group(thread_shell, top_bar, thread_inner)

        divider = _divider(color=GOLD, height=3.6, orientation="v", stroke_width=1.4, opacity=0.48)

        # LEFT (Secondary): Clear Primary question strictly below 52pt main title + compact CTA
        primary_q = fit_arabic_text(
            "أي معاملة تعبتكم؟",
            max_width=4.95,
            size=SIZE.card_title,
            color="#FFF3C4",
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        cta1 = _editorial_line("اكتبوها بالتعليقات", GOLD, max_width=4.95, size=SIZE.body, color=CREAM)
        cta2 = _editorial_line("نختبرها بالموبايل", TEAL, max_width=4.95, size=SIZE.body, color=CREAM)
        left_col = rtl_stack(primary_q, cta1, cta2, buff=0.30, aligned_edge=RIGHT)

        body = rtl_row(thread_mockup, divider, left_col, buff=0.44)
        g.place_in_body(body, header_mob=hdr, gap=0.38)
        _fg = [
                ("float", thread_mockup, {"amp": 0.03, "freq": 1.4}),
                ("pulse", cm1.highlight, {"base_opacity": 0.45, "amp": 0.35, "freq": 2.4}),
            ]
        cine(
            self,
            p,
            hdr,
            [(thread_mockup, "grow"), (divider, "fade"), (primary_q, "pop"), (cta1, "rise"), (cta2, "rise")],
            fg_motion=_fg,
            **_hdr_kw(g, hdr),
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

    def construct(self):
        p = CH11_PLATES.plate(
            "s121_subscribe_january_return.jpg",
            darken=0.80,
            tint=0.68,
            focus=(0.5, 0.55),
            sat=1.08,
            scrims=(("top", 0.96, 0.58), ("bottom", 0.96, 0.64)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("موعد المتابعة بالوثائق", accent=GOLD, title_size=52)

        def _dossier_parts(t: str, s: str, col: str, mw: float):
            doc = dossier_3d(
                width=1.24,
                cover_color=C.SURFACE_DEEP,
                page_color=C.CREAM,
                accent=col,
                clause_lines=4,
                tilt_deg=(16, -20),
                bg=C.BG,
            )
            _mark_lint_ignore(doc)
            ttl = fit_arabic_text(t, max_width=mw, size=SIZE.card_title, color=col, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
            sub = ar_title(s, size=SIZE.body, weight="NORMAL", color=CREAM, max_width=mw, alignment="RIGHT", strict_single_line=True)
            txt = Group(ttl, sub).arrange(DOWN, buff=0.14)
            return doc, txt

        doc1, txt1 = _dossier_parts("المسودة", "نص القانون", "#FFE699", 3.10)
        doc2, txt2 = _dossier_parts("الموازنة", "الكلفة", "#B8E6FF", 3.10)
        doc3, txt3 = _dossier_parts(HUNDRED_DAY_PLAN_AR, "النتائج", C.TEAL_LIGHT, 3.10)
        d1 = _divider(color=GOLD, height=2.8, orientation="v", stroke_width=1.4, opacity=0.45)
        d2 = _divider(color=SKY, height=2.8, orientation="v", stroke_width=1.4, opacity=0.45)
        icon_gap = 1.04
        # Anchor all 3 dossiers on exact same Y with exact equal horizontal gaps across d1 and d2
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

        m1 = Group(doc1, txt1)
        m1.doc = doc1
        m2 = Group(doc2, txt2)
        m2.doc = doc2
        m3 = Group(doc3, txt3)
        m3.doc = doc3
        dossiers_row = Group(m1, d1, m2, d2, m3)

        # Animated timeline conduit beneath the 3D dossiers
        conduit = _mark_lint_ignore(_divider(color=GOLD, width=9.6, orientation="h", stroke_width=2.4, opacity=0.80))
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
        _fg = [
                ("float", m1.doc, {"amp": 0.035, "freq": 1.5, "phase": 0.0}),
                ("float", m2.doc, {"amp": 0.035, "freq": 1.5, "phase": 1.0}),
                ("float", m3.doc, {"amp": 0.035, "freq": 1.5, "phase": 2.0}),
            ]
        cine(
            self,
            p,
            hdr,
            [(m1, "pop"), (d1, "fade"), (m2, "pop"), (d2, "fade"), (m3, "pop"), (conduit_grp, "create"), (return_strip, "rise")],
            fg_motion=_fg,
            **_hdr_kw(g, hdr),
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
            darken=0.68,
            tint=0.66,
            blur=3,
            focus=(0.5, 0.5),
            scrims=(("top", 0.92, 0.48), ("bottom", 0.94, 0.62)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("منو يدفع ومنو يستفيد؟", accent=GOLD, title_size=52)

        scale_mob = _build_balance_scale(tilt_rad=-0.08)
        scale_plinth = plinth_3d(2.20, GOLD)
        scale_rig = Group(scale_mob, scale_plinth).arrange(DOWN, buff=0.06)

        r_ttl = fit_arabic_text("منو يدفع؟", max_width=4.65, size=SIZE.card_title, color="#FFC8D4", bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        r1 = _editorial_line("رسوم الخدمات", CORAL, max_width=4.65, size=SIZE.body, color=CREAM)
        r2 = _editorial_line("كلفة الموازنة", CORAL, max_width=4.65, size=SIZE.body, color=CREAM)
        right_col = rtl_stack(r_ttl, r1, r2, buff=0.16, aligned_edge=RIGHT)

        divider = _divider(color=GOLD, height=2.1, orientation="v", stroke_width=1.4, opacity=0.50)

        l_ttl = fit_arabic_text("منو يستفيد؟", max_width=4.80, size=SIZE.card_title, color="#E2D9FF", bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        l1 = _editorial_line("تشكيلات ومناصب", VIOLET, max_width=4.80, size=SIZE.body, color=CREAM)
        l2 = _editorial_line("المواطن بالتنفيذ", TEAL, max_width=4.80, size=SIZE.body, color=CREAM)
        left_col = rtl_stack(l_ttl, l1, l2, buff=0.16, aligned_edge=RIGHT)

        cols = rtl_row(right_col, divider, left_col, buff=0.58, aligned_edge=UP)
        condition_strip = _bottom_strip(
            "المعيار: الحساب · القانون · الموبايل",
            C.GOLD_LIGHT,
            width=10.8,
            size=SIZE.body,
            weight="Regular",
        )
        body = Group(scale_rig, cols, condition_strip).arrange(DOWN, buff=0.26)
        g.place_in_body(body, header_mob=hdr, gap=0.34)
        _fg = [
                ("orbit", scale_mob.beam, {"oscillate_amp": 0.08, "freq": 1.6, "about_point": scale_mob.pivot.get_center()}),
            ]
        cine(
            self,
            p,
            hdr,
            [(scale_rig, "grow"), (right_col, "rise"), (divider, "fade"), (left_col, "rise"), (condition_strip, "pop")],
            fg_motion=_fg,
            **_hdr_kw(g, hdr),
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
    """P0 Rebuild: 3-pillar verdict speedometer gauges atop 3D pedestals with accurate 0% needles & generous divider spacing."""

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
        hdr = g.header_zone("الحكم بالنتائج لا بالنية", accent=GOLD, title_size=52)

        def _verdict_parts(title: str, sub: str, col: str):
            gauge = speedometer_gauge(
                0.0,
                sub,
                max_value=100.0,
                value_text=title,
                is_percent=False,
                radius=0.86,
                size="compact",
                color=col,
                value_size=SIZE.card_title,
                label_size=SIZE.body,
                label_weight="Regular",
                label_buff=0.42,
                start_at_zero=True,
            )
            plinth = plinth_3d(2.25, col)
            return gauge, plinth

        g1, p1 = _verdict_parts("القانون", "بلا نص منشور", "#FFD6DE")
        g2, p2 = _verdict_parts("الكلفة", "بلا ميزانية", C.GOLD_LIGHT)
        g3, p3 = _verdict_parts("القيادة", "بلا صلاحيات", "#E2D9FF")

        d1 = _divider(color=C.BORDER, height=3.2, orientation="v", stroke_width=1.4, opacity=0.48)
        d2 = _divider(color=C.BORDER, height=3.2, orientation="v", stroke_width=1.4, opacity=0.48)
        icon_gap = 0.42
        # Anchor all 3 speedometer gauges on exact same Y with exact equal horizontal gaps across d1 and d2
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

        c1 = Group(g1, p1)
        c1.gauge = g1
        c1.plinth = p1
        c2 = Group(g2, p2)
        c2.gauge = g2
        c2.plinth = p2
        c3 = Group(g3, p3)
        c3.gauge = g3
        c3.plinth = p3
        row = Group(c1, d1, c2, d2, c3)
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
        _fg = [
                ("pulse", c1.plinth, {"base_opacity": 0.65, "amp": 0.25, "freq": 2.0, "phase": 0.0}),
                ("pulse", c2.plinth, {"base_opacity": 0.65, "amp": 0.25, "freq": 2.0, "phase": 1.0}),
                ("pulse", c3.plinth, {"base_opacity": 0.65, "amp": 0.25, "freq": 2.0, "phase": 2.0}),
            ]
        cine(
            self,
            p,
            hdr,
            [(c1, "pop"), (d1, "fade"), (c2, "pop"), (d2, "fade"), (c3, "pop"), (verdict_strip, "rise")],
            fg_motion=_fg,
            **_hdr_kw(g, hdr),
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
            darken=0.82,
            tint=0.66,
            blur=3,
            focus=(0.5, 0.45),
            scrims=(("top", 0.92, 0.48), ("bottom", 0.94, 0.60)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("سابقة دمج العلوم", accent=CORAL, title_size=52)

        def _hist_col(num_str: str, label: str, col: str, *, max_w: float = 3.1, is_num: bool = True, pier_h: float = 0.72) -> Group:
            pier = _station_monolith_3d(0.76, pier_h, col)
            pri = (
                bignum(num_str, size=54, color=col, bg=C.BG)
                if is_num
                else fit_arabic_text(num_str, max_width=max_w, size=SIZE.card_title, color=col, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
            )
            lbl = ar_title(label, size=SIZE.body, weight="NORMAL", color=CREAM, max_width=max_w, alignment="RIGHT", strict_single_line=True)
            return labeled_visual(pier, rtl_stack(pri, lbl, buff=0.12, aligned_edge=RIGHT), buff=0.16)

        c1 = _hist_col(SCIENCE_MERGER_YEAR_AR, "دمج العلوم", "#FFD6DE", max_w=2.95, is_num=True, pier_h=0.68)
        c2 = _hist_col(RESEARCH_AUTHORITY_STAFF_2015_AR, "موظف تحولوا", C.GOLD_LIGHT, max_w=3.55, is_num=True, pier_h=0.92)
        c3 = _hist_col(SCIENCE_NO_LAW_YEARS_AR, "بلا غطاء قانوني", "#FFD6DE", max_w=4.00, is_num=False, pier_h=0.52)
        d1 = _divider(color=C.BORDER, height=2.6, orientation="v", stroke_width=1.4, opacity=0.48)
        d2 = _divider(color=C.BORDER, height=2.6, orientation="v", stroke_width=1.4, opacity=0.48)
        row = rtl_row(c1, d1, c2, d2, c3, buff=0.38, aligned_edge=DOWN)

        gap_bar = progress_bar_rtl(
            "فجوة بلا قانون",
            1.0,
            value_text=ar_date_range(SCIENCE_MERGER_YEAR_AR, "2024"),
            color="#FFC8D4",
            width=11.0,
            height=0.10,
            depth=0.08,
            label_size=SIZE.body,
            label_weight="Regular",
        )
        bridge_path = _mark_lint_ignore(_divider(color=GOLD, width=float(gap_bar.track.width), orientation="h", opacity=0.0))
        bridge_path.match_x(gap_bar.track).match_y(gap_bar.track)
        bridge_pkts = attach_fg_flow_packets(self, bridge_path, color=GOLD, count=3, radius=0.075, speed=0.44)
        gap_grp = Group(gap_bar, bridge_path, bridge_pkts)

        body = centered_stack(row, gap_grp, buff=0.46)
        g.place_in_body(body, header_mob=hdr, gap=0.40)
        _fg = [
            ("float", c2, {"amp": 0.025, "freq": 1.3}),
            ("pulse", gap_bar.fill, {"base_op": 0.88, "amp": 0.12, "freq": 1.8}),
        ]
        cine(
            self,
            p,
            hdr,
            [(c1, "pop"), (d1, "fade"), (c2, "pop"), (d2, "fade"), (c3, "pop"), (gap_grp, "rise")],
            **_hdr_kw(g, hdr),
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


def _build_endbridge_phone(phone_w: float, phone_h: float) -> Group:
    """Build the tall 9:19.5 smartphone preview with Ur Portal product logo and live step tracks."""
    phone_shell = _mark_lint_ignore(
        RoundedRectangle(
            corner_radius=0.19,
            width=phone_w,
            height=phone_h,
            fill_color="#12092B",
            fill_opacity=0.96,
            stroke_color=TEAL,
            stroke_width=3.0,
        )
    )
    phone_notch = _mark_lint_ignore(
        RoundedRectangle(
            corner_radius=0.04,
            width=0.44,
            height=0.065,
            fill_color="#070312",
            fill_opacity=1.0,
            stroke_width=0,
        ).next_to(phone_shell.get_top() + DOWN * 0.08, DOWN, buff=0)
    )
    ur_logo_phone = load_product_logo("ur_portal.png", height=0.34)
    ur_logo_phone.lint_ignore = True
    ur_logo_phone.next_to(phone_notch, DOWN, buff=0.15).match_x(phone_shell)

    def _phone_step_bar(frac: float, col: str) -> VGroup:
        dot = Dot(radius=0.05, color=col)
        track = rtl_bar_track(0.92, 0.10, corner_radius=0.0, bg="#12092B")
        fill = Rectangle(width=max(0.16, 0.92 * frac), height=0.10, fill_color=col, fill_opacity=0.96, stroke_width=0)
        fill.align_to(track, RIGHT).match_y(track)
        return rtl_row(dot, VGroup(track, fill), buff=0.08)

    ps1 = _mark_lint_ignore(_phone_step_bar(0.95, TEAL))
    ps2 = _mark_lint_ignore(_phone_step_bar(0.76, GOLD))
    ps3 = _mark_lint_ignore(_phone_step_bar(0.58, SKY))
    # Crisp vector verification bar (no circled generic Bootstrap icon)
    badge_bg = RoundedRectangle(
        corner_radius=0.12, width=0.92, height=0.26,
        fill_color=TEAL, fill_opacity=0.24, stroke_color=TEAL, stroke_width=2.0,
    )
    badge_bar = RoundedRectangle(
        corner_radius=0.05, width=0.52, height=0.08,
        fill_color=C.TEAL_LIGHT, fill_opacity=0.95, stroke_width=0,
    )
    badge_bar.match_x(badge_bg).match_y(badge_bg)
    status_badge = _mark_lint_ignore(VGroup(badge_bg, badge_bar))
    home_bar = _mark_lint_ignore(
        RoundedRectangle(corner_radius=0.03, width=0.50, height=0.05, fill_color=C.TEXT_SOFT, fill_opacity=0.72, stroke_width=0)
    )
    screen_flow = Group(ps1, ps2, ps3, status_badge).arrange(DOWN, buff=0.19)
    screen_flow.next_to(ur_logo_phone, DOWN, buff=0.18).match_x(phone_shell)
    home_bar.next_to(phone_shell.get_bottom() + UP * 0.11, UP, buff=0).match_x(phone_shell)
    phone = Group(phone_shell, phone_notch, ur_logo_phone, screen_flow, home_bar)
    phone.step_bars = [ps1, ps2, ps3]
    phone.status_badge = status_badge
    return phone


def _build_endbridge_left_panel() -> Group:
    """Build the open RTL closing bridge panel with 1.33x brand_lockup icons and balanced conjunction."""
    next_ep_lbl = fit_arabic_text(
        "الحلقة القادمة",
        max_width=8.60,
        size=SIZE.card_title,
        color="#FDE68A",
        bg=C.BG,
        max_lines=1,
        aligned_edge=RIGHT,
        strict_single_line=True,
    )
    ur_sub_txt = ar_title(
        "بوابة أور",
        size=SIZE.body,
        weight="NORMAL",
        color=C.TEAL_LIGHT,
        max_width=3.00,
        alignment="RIGHT",
        strict_single_line=True,
    )
    ip_sub_txt = ar_title(
        "عراق باس",
        size=SIZE.body,
        weight="NORMAL",
        color=C.GOLD_LIGHT,
        max_width=3.00,
        alignment="RIGHT",
        strict_single_line=True,
    )
    ur_logo = load_product_logo("ur_portal.png", height=0.46)
    ur_logo.lint_ignore = True
    iraqpass_ic = qmark(size=72, color=GOLD, bg=C.BG)
    iraqpass_ic.lint_ignore = True

    ur_lockup = brand_lockup(ur_logo, ur_sub_txt, rtl=True, buff=0.14, scale_ratio=PAIRED_ICON_SCALE)
    ip_lockup = brand_lockup(iraqpass_ic, ip_sub_txt, rtl=True, buff=0.14, scale_ratio=PAIRED_ICON_SCALE)
    sep_conj = ar_title("و", size=SIZE.body, weight="NORMAL", color=CREAM, max_width=0.60, alignment="CENTER", strict_single_line=True)
    promise_sub = rtl_row(ur_lockup, sep_conj, ip_lockup, buff=0.22, aligned_edge=ORIGIN)

    sep = _divider(color=TEAL, width=8.60, orientation="h", stroke_width=1.4, opacity=0.48)

    act_r = _editorial_line("اختبار عملي", TEAL, max_width=3.40, size=SIZE.body, color=CREAM)
    bridge_arrow = _mark_lint_ignore(Arrow(RIGHT * 0.28, LEFT * 0.28, buff=0, color=GOLD, stroke_width=2.6))
    act_l = _editorial_line("اشترك الآن", GOLD, max_width=3.20, size=SIZE.body, color="#FDE68A")
    action_row = rtl_row(act_r, bridge_arrow, act_l, buff=0.24)

    end_cue = _editorial_line("الحلقة المقترحة بالأسفل", GOLD, max_width=8.60, size=SIZE.body, color=CREAM)
    lower_blk = rtl_stack(promise_sub, sep, action_row, end_cue, buff=0.26, aligned_edge=RIGHT)
    left_plaque = rtl_stack(next_ep_lbl, lower_blk, buff=0.32, aligned_edge=RIGHT)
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
    """Unbroken YouTube End-Screen Bridge (>= 6.0s active duration, 100% clear of
    YOUTUBE_ENDSCREEN_SAFE_ZONES strictly above y = -0.95) with live portal/app preview & subscribe pulse."""

    ENDSCREEN_ZONES = YOUTUBE_ENDSCREEN_SAFE_ZONES
    MIN_ACTIVE_DURATION = 6.0

    def build(self):
        p = CH11_PLATES.plate(
            "s124_end_bridge_science_story.jpg",
            darken=0.84,
            tint=0.66,
            scrims=(("top", 0.94, 0.54), ("bottom", 0.90, 0.50)),
            z_index=-10,
        )

        # Top RTL headline strictly inside 10% top safe margin (y_top = +3.20) & clearing top-left logo
        promise_main = fit_width(big("نختبر المعاملة من الموبايل، أمامكم", size=52, color=CREAM), 10.40)
        promise_main.to_edge(UP, buff=0.80)
        promise_main.align_to([5.58, 0, 0], RIGHT)
        clamp_safe(promise_main)

        # RIGHT (Primary RTL focal object): Realistic tall ~9:19.5 smartphone (h/w = 1.97)
        # Positioned strictly above y = -0.92 so 100% clear of YOUTUBE_ENDSCREEN_SAFE_ZONES
        phone_w, phone_h = 1.50, 2.96
        right_plaque = _build_endbridge_phone(phone_w, phone_h)
        divider = _divider(color=GOLD, height=2.92, orientation="v", stroke_width=1.4, opacity=0.48)
        left_plaque = _build_endbridge_left_panel()

        main_band = rtl_row(right_plaque, divider, left_plaque, buff=0.50, aligned_edge=ORIGIN)
        main_band.next_to(promise_main, DOWN, buff=0.32)
        main_band.align_to([5.58, 0, 0], RIGHT)
        if main_band.get_bottom()[1] < -0.92:
            main_band.next_to([main_band.get_center()[0], -0.92, 0], UP, buff=0)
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
            attach_fg_pulse(scene, status_badge, base_opacity=0.72, amp=0.22, freq=2.0)
        active_duration += _play_endbridge_ambient(
            scene, p, right_plaque, left_plaque, bridge_arrow
        )
        clear_fg_motion(scene, *foreground)
        _lock_2d_hud(scene, p, promise_main)
        return active_duration

    def construct(self):
        from pipeline.common import ensure_logo, header, store_shot, transition_plate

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
