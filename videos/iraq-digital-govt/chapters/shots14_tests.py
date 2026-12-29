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
from pathlib import Path

from episode_facts import (
    FEASIBILITY_STUDY_PAGES_AR,
    HUNDRED_DAY_PLAN_AR,
    REPORTED_SAVINGS_AR,
    RESEARCH_AUTHORITY_STAFF_2015_AR,
    SCIENCE_MERGER_YEAR_AR,
    SCIENCE_NO_LAW_YEARS_AR,
)
from manim import (
    DOWN,
    LEFT,
    RIGHT,
    UP,
    Arc,
    Arrow,
    Circle,
    Cylinder,
    Dot,
    Group,
    ImageMobject,
    Indicate,
    LaggedStart,
    Line,
    Prism,
    Rectangle,
    Rotate,
    RoundedRectangle,
    ShowPassingFlash,
    VGroup,
    Wiggle,
)
from manim.animation.numbers import ChangeDecimalToValue

from chapters._helpers import (
    CH11_PLATES,
    ar,
    ar_paragraph,
    cine_linear_hud as cine,
    cue_word_timestamps as _cue_word_timestamps,
    fit_width,
    lock_2d_hud as _lock_2d_hud,
    progress_bar_rtl,
    rtl_grid,
    rtl_row,
    rtl_stack,
)
from components import ShotScene
from components.arabic import ar_date_range
from components.badges import bignum, fit_arabic_text, paired_icon_height
from components.charts import animate_speedometer_gauge, speedometer_gauge
from components.layout import (
    accent_rule as _accent_rule,
    bottom_strip as _bottom_strip,
    counter_num as _counter_num,
    direct_icon as _direct_icon,
    editorial_line as _editorial_line,
    h_divider as _h_divider,
    icon_text_inline as _icon_text_inline,
    iraq_pass_phone as _build_iraq_pass_phone,
    mark_lint_ignore as _mark_lint_ignore,
    mini_meter as _mini_meter,
    play_live_beats as _play_live_beats,
    v_divider as _v_divider,
)
from components.shot_helpers import (
    _hdr_kw,
    attach_fg_flow_packets,
    play_rehook_beat as _play_rehook_beat,
    shot_big as big,
)
from components.three_d import _apply_tilt, frame_3d_safe
from components.tokens import C, EASE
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
    """Build per-word (start, end) windows from S124 cue alignment when available."""
    cue_times = getattr(scene, "cue_times", None) or {}
    if not any(k.startswith("s124.") for k in cue_times):
        return None
    return _cue_word_timestamps(scene, text, None, run_time)


def _plinth_3d(width: float, color: str, *, height: float = 0.14, depth: float = 0.40) -> Prism:
    """Extruded flat-shaded 3D pedestal plinth (zero wireframe stroke)."""
    plinth = Prism(dimensions=[width, height, depth], fill_color=color, fill_opacity=0.90, stroke_width=0)
    plinth.set_shade_in_3d(False)
    _apply_tilt(plinth, (18, 0))
    _mark_lint_ignore(plinth)
    return plinth


def _dossier_3d(width: float, height: float, accent: str) -> Group:
    """Extruded true-3D legislative draft folio / document dossier with spine & clause lines."""
    cover = Prism(dimensions=[width, height, 0.28], fill_color=C.SURFACE_DEEP, fill_opacity=0.96, stroke_width=0)
    spine = Prism(dimensions=[0.18, height, 0.32], fill_color=accent, fill_opacity=0.96, stroke_width=0)
    spine.align_to(cover, RIGHT)
    seal = Cylinder(radius=min(0.24, width * 0.15), height=0.14, fill_color=GOLD, fill_opacity=0.96, stroke_width=0)
    seal.align_to(cover, DOWN).align_to(cover, LEFT)
    folio = Group(cover, spine, seal)
    for m in folio:
        m.set_shade_in_3d(False)
    _apply_tilt(folio, (14, -18))
    frame_3d_safe(folio)
    lines = VGroup(
        *[
            Line(
                LEFT * (width * 0.28),
                RIGHT * (width * 0.24),
                color=accent,
                stroke_width=2.6,
                stroke_opacity=0.80,
            )
            for _ in range(3)
        ]
    ).arrange(DOWN, buff=0.16)
    lines.match_x(cover).next_to(seal, UP, buff=0.18)
    _mark_lint_ignore(folio)
    _mark_lint_ignore(lines)
    grp = Group(folio, lines)
    grp.seal = seal
    grp.folio = folio
    return grp


def _station_monolith_3d(width: float, height: float, accent: str) -> Group:
    """Stepped true-3D milestone monolith column atop a dark institutional base."""
    base = Prism(dimensions=[width + 0.32, 0.16, 0.62], fill_color=C.SURFACE_DEEP, fill_opacity=0.96, stroke_width=0)
    col = Prism(dimensions=[width, height, 0.44], fill_color=accent, fill_opacity=0.92, stroke_width=0)
    cap = Prism(dimensions=[width + 0.10, 0.10, 0.50], fill_color=GOLD, fill_opacity=0.96, stroke_width=0)
    col.next_to(base, UP, buff=0.0)
    cap.next_to(col, UP, buff=0.0)
    mono = Group(base, col, cap)
    for m in mono:
        m.set_shade_in_3d(False)
    _apply_tilt(mono, (16, -16))
    frame_3d_safe(mono)
    _mark_lint_ignore(mono)
    mono.cap = cap
    return mono


def _milestone_dot(accent: str) -> VGroup:
    """Clean geometric timeline checkpoint node (no circle icon badge)."""
    return _mark_lint_ignore(
        VGroup(
            Circle(
                radius=0.24,
                fill_color=C.SURFACE_DEEP,
                fill_opacity=0.96,
                stroke_color=accent,
                stroke_width=3.0,
            ),
            Dot(radius=0.10, color=accent),
        )
    )


def _instrument_col(
    num_str: str,
    icon_name: str,
    title: str,
    desc: str,
    accent: str,
    *,
    max_width: float = 3.35,
) -> Group:
    """Numbered test instrument column with inline 1.33x direct icon + single-line title & subtitle."""
    num = bignum(num_str, size=56, color=accent, bg=C.BG)
    rule = _accent_rule(min(1.4, max_width * 0.42), accent)
    top = rtl_row(num, rule, buff=0.20)
    ttl = fit_arabic_text(
        title,
        max_width=max(1.8, max_width - 0.80),
        size=38,
        color=CREAM,
        bg=C.BG,
        max_lines=1,
        aligned_edge=RIGHT,
        strict_single_line=True,
    )
    ttl_row = _icon_text_inline(icon_name, ttl, accent, buff=0.18, bg=C.BG)
    sub = fit_arabic_text(
        desc,
        max_width=max_width,
        size=38,
        color=C.TEXT_SOFT,
        bg=C.BG,
        max_lines=1,
        aligned_edge=RIGHT,
        strict_single_line=True,
    )
    col = rtl_stack(top, ttl_row, sub, buff=0.22, aligned_edge=RIGHT)
    col.ic = ttl_row.icon_mob
    return col


def _build_calendar_card(day_num: str, month_ar: str, weekday_ar: str, accent: str) -> Group:
    """Concrete flip-calendar page mockup with header strip, ring bindings, big date & weekday."""
    body = RoundedRectangle(
        corner_radius=0.18,
        width=3.85,
        height=2.35,
        fill_color=C.SURFACE_DEEP,
        fill_opacity=0.96,
        stroke_color=accent,
        stroke_width=3.0,
    )
    top_bar = RoundedRectangle(
        corner_radius=0.14,
        width=3.85,
        height=0.56,
        fill_color=accent,
        fill_opacity=0.24,
        stroke_width=0,
    )
    top_bar.align_to(body, UP)
    mo = fit_arabic_text(month_ar, max_width=3.40, size=38, color=CREAM, bg=C.SURFACE_DEEP, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
    mo.align_to(top_bar, UP)
    num = bignum(day_num, size=82, color=accent, bg=C.SURFACE_DEEP)
    wd = fit_arabic_text(weekday_ar, max_width=3.40, size=38, color=accent, bg=C.SURFACE_DEEP, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
    inner = Group(mo, num, wd).arrange(DOWN, buff=0.10)
    _mark_lint_ignore(body)
    _mark_lint_ignore(top_bar)
    card = Group(body, top_bar, inner)
    card.num = num
    return card


def _build_balance_scale(tilt_rad: float = -0.10) -> Group:
    """Concrete geometric financial balance scale (fulcrum pillar, tilting beam, two pans)."""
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
        height=0.90,
        fill_color=GOLD,
        fill_opacity=0.92,
        stroke_width=0,
    )
    pillar.next_to(base, UP, buff=0)
    pivot = Circle(radius=0.11, fill_color=CREAM, fill_opacity=1.0, stroke_color=GOLD, stroke_width=2.6)
    pivot.align_to(pillar, UP)

    beam = Line(LEFT * 2.15, RIGHT * 2.15, color=GOLD, stroke_width=5.0)
    beam.align_to(pivot, UP)
    pan_r = Arc(radius=0.42, start_angle=math.pi, angle=math.pi, color=CORAL, stroke_width=4.0)
    pan_r.next_to(beam.get_right(), DOWN, buff=0.18)
    pan_l = Arc(radius=0.42, start_angle=math.pi, angle=math.pi, color=VIOLET, stroke_width=4.0)
    pan_l.next_to(beam.get_left(), DOWN, buff=0.18)
    arm_grp = VGroup(beam, pan_r, pan_l)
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
        hdr = g.header_zone("ثلاثة اختبارات عملية", accent=GOLD, title_size=62)

        c1_core = _instrument_col("1", "calculator-fill", "الحساب", "كشف الكلفة", GOLD, max_width=3.50)
        c2_core = _instrument_col("2", "book-fill", "القانون", "نشر المسودة", TEAL, max_width=3.50)
        c3_core = _instrument_col("3", "phone-fill", "الموبايل", "بلا ورق", VIOLET, max_width=3.10)
        p1 = _plinth_3d(2.85, GOLD)
        p2 = _plinth_3d(2.85, TEAL)
        p3 = _plinth_3d(2.70, VIOLET)
        c1 = rtl_stack(c1_core, p1, buff=0.28, aligned_edge=RIGHT)
        c2 = rtl_stack(c2_core, p2, buff=0.28, aligned_edge=RIGHT)
        c3 = rtl_stack(c3_core, p3, buff=0.28, aligned_edge=RIGHT)
        d1 = _v_divider(height=3.4, color=C.BORDER, opacity=0.48)
        d2 = _v_divider(height=3.4, color=C.BORDER, opacity=0.48)
        row = rtl_row(c1, d1, c2, d2, c3, buff=0.30, aligned_edge=UP)
        bottom = _bottom_strip(
            "معايير قابلة للقياس قبل الحكم النهائي",
            C.GOLD_LIGHT,
            width=10.8,
            size=38,
        )
        body = Group(row, bottom).arrange(DOWN, buff=0.42)
        g.place_in_body(body, header_mob=hdr, gap=0.40)
        cine(
            self,
            p,
            hdr,
            [(c1, "pop"), (d1, "fade"), (c2, "pop"), (d2, "fade"), (c3, "pop"), (bottom, "rise")],
            fg_motion=[
                ("float", c1_core.ic, {"amp": 0.035, "freq": 1.5, "phase": 0.0}),
                ("float", c2_core.ic, {"amp": 0.035, "freq": 1.5, "phase": 1.0}),
                ("float", c3_core.ic, {"amp": 0.035, "freq": 1.5, "phase": 2.0}),
            ],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        LaggedStart(
                            Indicate(c1_core.ic, scale_factor=1.18, color=GOLD),
                            Indicate(c2_core.ic, scale_factor=1.18, color=TEAL),
                            Indicate(c3_core.ic, scale_factor=1.18, color=VIOLET),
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
        hdr = g.header_zone("الدراسة والجدوى: وثيقتان؟", accent=GOLD, title_size=60)

        # RIGHT: 3D 133-page study dossier + crisp single-line status
        r_doc = _dossier_3d(1.65, 1.35, TEAL)
        r_ttl = fit_arabic_text(
            f"دراسة {FEASIBILITY_STUDY_PAGES_AR}", max_width=4.65, size=38, color=C.TEAL_LIGHT, bg=C.BG,
            max_lines=1, aligned_edge=RIGHT, strict_single_line=True,
        )
        r_sub = _editorial_line("بلا نص منشور", CORAL, max_width=4.65, size=38)
        right_col = rtl_stack(r_doc, r_ttl, r_sub, buff=0.22, aligned_edge=RIGHT)

        divider = _v_divider(height=3.4, color=C.BORDER, opacity=0.48)

        # LEFT: 3D June 2026 feasibility dossier + crisp single-line status
        l_doc = _dossier_3d(1.65, 1.35, CORAL)
        l_ttl = fit_arabic_text(
            "جدوى حزيران 2026", max_width=4.65, size=38, color="#FFD6DE", bg=C.BG,
            max_lines=1, aligned_edge=RIGHT, strict_single_line=True,
        )
        l_sub = _editorial_line("بلا كلفة معلنة", CORAL, max_width=4.65, size=38)
        left_col = rtl_stack(l_doc, l_ttl, l_sub, buff=0.22, aligned_edge=RIGHT)

        top_row = rtl_row(right_col, divider, left_col, buff=0.52, aligned_edge=UP)
        bottom = _bottom_strip(
            "المطلوب: المسودة · الكلفة · الجدوى",
            C.GOLD_LIGHT,
            width=10.8,
            size=38,
        )
        body = rtl_stack(top_row, bottom, buff=0.36, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.36)
        cine(
            self,
            p,
            hdr,
            [(right_col, "rise"), (divider, "fade"), (left_col, "rise"), (bottom, "pop")],
            fg_motion=[
                ("float", r_doc, {"amp": 0.035, "freq": 1.5, "phase": 0.0}),
                ("float", l_doc, {"amp": 0.035, "freq": 1.5, "phase": 1.4}),
            ],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        Indicate(r_doc.seal, scale_factor=1.18, color=TEAL),
                        Wiggle(l_doc.seal, scale_value=1.14, rotation_angle=0.06, n_wiggles=3),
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
            darken=0.58,
            tint=0.44,
            focus=(0.62, 0.45),
            blur=6,
            scrims=(("top", 0.90, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("مهلة الثلاثة أشهر", accent=GOLD, title_size=62)

        # RIGHT: Animated Countdown Clock Dial + '3 أشهر'
        clock_ring = _mark_lint_ignore(Circle(radius=0.52, fill_color=C.SURFACE_DEEP, fill_opacity=0.94, stroke_color=GOLD, stroke_width=3.0))
        clock_arc = _mark_lint_ignore(Arc(radius=0.52, start_angle=math.pi / 2.0, angle=-math.pi * 0.5, color=CORAL, stroke_width=4.2))
        clock_hand = _mark_lint_ignore(Line([0.0, 0.0, 0.0], [0.0, 0.34, 0.0], color=CREAM, stroke_width=3.2))
        clock_pivot = _mark_lint_ignore(Dot([0.0, 0.0, 0.0], radius=0.06, color=GOLD))
        clock_dial = Group(clock_ring, clock_arc, clock_hand, clock_pivot)

        num = _counter_num(3, num_decimal_places=0, size=72, color=GOLD)
        unit = ar("أشهر", size=38, color=CREAM)
        hero_top = rtl_row(num, unit, buff=0.14, aligned_edge=DOWN)
        hero_sub = ar("غير ملزمة", size=38, color=CORAL)
        right_hero = rtl_stack(clock_dial, hero_top, hero_sub, buff=0.10, aligned_edge=RIGHT)

        divider = _v_divider(height=2.2, color=GOLD, opacity=0.48)
        q_title = fit_arabic_text(
            "أين نص المسودة وموعدها؟",
            max_width=7.25,
            size=38,
            color=CREAM,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        q_sub = fit_arabic_text(
            "وعد سياسي بلا جدول نافذ",
            max_width=7.25,
            size=38,
            color=C.TEXT_SOFT,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        left_q = rtl_stack(_accent_rule(1.5, CORAL), q_title, q_sub, buff=0.18, aligned_edge=RIGHT)
        top_row = rtl_row(right_hero, divider, left_q, buff=0.24)

        published_bar = progress_bar_rtl(
            "المنشور من المسودة",
            0.0,
            value_text="0%",
            is_percent=True,
            color=CORAL,
            width=10.8,
            height=0.26,
            label_size=38,
        )
        body = rtl_stack(top_row, published_bar, buff=0.40, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.38)
        cine(
            self,
            p,
            hdr,
            [(right_hero, "pop"), (divider, "fade"), (left_q, "rise"), (published_bar, "rise")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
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
    """P0 Rebuild: 3D 100-day milestone track & spacious 3-column timeline strictly inside 10% safe margins."""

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
        hdr = g.header_zone("خطة المئة يوم وحدها", accent=SKY, title_size=62)

        # Extruded 3D milestone track rail + 3 cylindrical station beacons + live flowing packets
        rail_3d = Prism(dimensions=[9.8, 0.16, 0.36], fill_color=SKY, fill_opacity=0.86, stroke_width=0)
        rail_3d.set_shade_in_3d(False)
        _apply_tilt(rail_3d, (16, 0))
        _mark_lint_ignore(rail_3d)
        flow_ln = _mark_lint_ignore(Line(RIGHT * 4.7, LEFT * 4.7, stroke_opacity=0))
        pkts = attach_fg_flow_packets(self, flow_ln, color=GOLD, count=3, radius=0.07, speed=0.42)

        def _cyl_node(accent: str) -> Cylinder:
            c = Cylinder(radius=0.28, height=0.22, fill_color=accent, fill_opacity=0.96, stroke_width=0)
            c.set_shade_in_3d(False)
            _apply_tilt(c, (24, 0))
            _mark_lint_ignore(c)
            return c

        n1 = _cyl_node(GOLD)
        n2 = _cyl_node(CORAL)
        n3 = _cyl_node(SKY)
        nodes_row = rtl_row(n1, n2, n3, buff=3.65)
        track_grp = Group(rail_3d, flow_ln, nodes_row, pkts)

        def _mile_lbl(t: str, s: str, col: str, mw: float) -> Group:
            return rtl_stack(
                fit_arabic_text(t, max_width=mw, size=38, color=col, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True),
                fit_arabic_text(s, max_width=mw, size=38, color=CREAM, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True),
                buff=0.16,
                aligned_edge=RIGHT,
            )

        s1 = _mile_lbl("تشرين الثاني 2026", "قرار البرلمان", C.GOLD_LIGHT, 4.90)
        s2 = _mile_lbl(HUNDRED_DAY_PLAN_AR, "من بدئها", "#FFC8D4", 2.55)
        s3 = _mile_lbl("الشرط", "إعلان النتائج", "#B8E6FF", 3.15)
        d1 = _v_divider(height=1.8, color=GOLD, opacity=0.45)
        d2 = _v_divider(height=1.8, color=SKY, opacity=0.45)
        labels = rtl_row(s1, d1, s2, d2, s3, buff=0.28, aligned_edge=UP)

        bottom = _bottom_strip(
            "الالتزام يبدأ بموعد البداية ونشر النتائج",
            "#B8E6FF",
            width=10.8,
            size=38,
        )
        body = Group(track_grp, labels, bottom).arrange(DOWN, buff=0.42)
        g.place_in_body(body, header_mob=hdr, gap=0.38)
        cine(
            self,
            p,
            hdr,
            [(track_grp, "create"), (labels, "rise"), (bottom, "pop")],
            fg_motion=[
                ("pulse", n1, {"base_opacity": 0.72, "amp": 0.22, "freq": 2.0, "phase": 0.0}),
                ("pulse", n2, {"base_opacity": 0.72, "amp": 0.22, "freq": 2.0, "phase": 1.0}),
                ("pulse", n3, {"base_opacity": 0.72, "amp": 0.22, "freq": 2.0, "phase": 2.0}),
            ],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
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
        hdr = g.header_zone("القانون يحسم الصلاحيات", accent=GOLD, title_size=62)

        def _agency_pillar_3d(ttl: str, sub: str, col: str) -> Group:
            blk = Prism(dimensions=[0.38, 0.88, 0.38], fill_color=col, fill_opacity=0.94, stroke_width=0)
            blk.set_shade_in_3d(False)
            _apply_tilt(blk, (14, -18))
            _mark_lint_ignore(blk)
            t = fit_arabic_text(ttl, max_width=3.55, size=38, color=col, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
            s = fit_arabic_text(sub, max_width=3.55, size=38, color=CREAM, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
            return rtl_row(blk, rtl_stack(t, s, buff=0.08, aligned_edge=RIGHT), buff=0.18)

        # RIGHT column: 2 agency pillar blocks
        c1 = _agency_pillar_3d("الاتصالات", "الشبكات", "#B8E6FF")
        c3 = _agency_pillar_3d("هيئة الإعلام", "التنظيم", "#E2D9FF")
        right_agencies = rtl_stack(c1, c3, buff=0.52, aligned_edge=RIGHT)

        # CENTER: Extruded 3D legislative draft folio with clause checkpoints & ratification seal
        law_folio = _dossier_3d(1.50, 2.15, GOLD)
        folio_cap = fit_arabic_text(
            "المسودة", max_width=2.20, size=38, color=C.GOLD_LIGHT, bg=C.BG,
            max_lines=1, aligned_edge=RIGHT, strict_single_line=True,
        )
        center_hub = Group(law_folio, folio_cap).arrange(DOWN, buff=0.18)

        # LEFT column: 2 agency pillar blocks
        c2 = _agency_pillar_3d("المركزي", "المدفوعات", C.TEAL_LIGHT)
        c4 = _agency_pillar_3d("الإقليم", "التنسيق", C.GOLD_LIGHT)
        left_agencies = rtl_stack(c2, c4, buff=0.52, aligned_edge=RIGHT)

        # Animated horizontal boundary conduits feeding into the central 3D law folio
        conduit_r = _mark_lint_ignore(Line(RIGHT * 0.28, LEFT * 0.28, color=GOLD, stroke_width=3.8, stroke_opacity=0.80))
        conduit_l = _mark_lint_ignore(Line(LEFT * 0.28, RIGHT * 0.28, color=GOLD, stroke_width=3.8, stroke_opacity=0.80))
        pkts_r = attach_fg_flow_packets(self, conduit_r, color=SKY, count=2, radius=0.06, speed=0.55)
        pkts_l = attach_fg_flow_packets(self, conduit_l, color=TEAL, count=2, radius=0.06, speed=0.55)
        link_r = Group(conduit_r, pkts_r)
        link_l = Group(conduit_l, pkts_l)

        main_row = rtl_row(right_agencies, link_r, center_hub, link_l, left_agencies, buff=0.16)
        bottom = _bottom_strip(
            "حسم الصلاحيات يمنع التضارب بين الجهات",
            C.GOLD_LIGHT,
            width=10.8,
            size=38,
        )
        body = Group(main_row, bottom).arrange(DOWN, buff=0.38)
        g.place_in_body(body, header_mob=hdr, gap=0.36)
        cine(
            self,
            p,
            hdr,
            [(center_hub, "grow"), (right_agencies, "pop"), (link_r, "create"), (left_agencies, "pop"), (link_l, "create"), (bottom, "rise")],
            fg_motion=[
                ("float", law_folio, {"amp": 0.04, "freq": 1.5}),
                ("pulse", law_folio.seal, {"base_opacity": 0.72, "amp": 0.24, "freq": 2.2}),
            ],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        Indicate(law_folio.seal, scale_factor=1.22, color=GOLD),
                        ShowPassingFlash(conduit_r.copy().set_color(CREAM), time_width=0.5),
                        ShowPassingFlash(conduit_l.copy().set_color(CREAM), time_width=0.5),
                    ],
                    1.05,
                    EASE.expressive,
                ),
            ],
        )


class S116DataAndResearchers(ShotScene):
    """Direct unboxed citizen data-shield & researcher protection diagram feeding 3 legal safeguard rows."""

    def construct(self):
        p = CH11_PLATES.plate(
            "pexels_17155842.jpg",
            darken=0.58,
            tint=0.44,
            blur=3,
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("حماية بنص قانوني صريح", accent=TEAL, title_size=62)

        # RIGHT: Clean direct unboxed shield glyph + gold accent rule (zero circle wrapper)
        shield_ic = _direct_icon("shield-lock-fill", TEAL, height=2.15, bg=C.BG)
        shield_rule = _accent_rule(1.80, GOLD)
        shield_lbl = fit_arabic_text(
            "حماية قانونية",
            max_width=3.45,
            size=38,
            color=C.GOLD_LIGHT,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        shield_rig = Group(shield_ic, shield_rule, shield_lbl).arrange(DOWN, buff=0.22)

        divider = _v_divider(height=3.4, color=TEAL, opacity=0.48)

        # LEFT: 3 Single-line Legal Safeguard Rows with crisp right-edge accent rules
        i1 = _editorial_line("حماية بيانات المواطنين", TEAL, max_width=6.60, size=38)
        i2 = _editorial_line("ضوابط البيانات الحساسة", CORAL, max_width=6.60, size=38)
        i3 = _editorial_line("ضمان حقوق الباحثين", GOLD, max_width=6.60, size=38)
        items = rtl_stack(i1, i2, i3, buff=0.48, aligned_edge=RIGHT)

        body = rtl_row(shield_rig, divider, items, buff=0.40)
        g.place_in_body(body, header_mob=hdr, gap=0.44)
        cine(self, p, hdr, [(shield_rig, "grow"), (divider, "fade"), (i1, "rise"), (i2, "rise"), (i3, "rise")], **_hdr_kw(g, hdr))
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        Indicate(shield_ic, scale_factor=1.12, color=GOLD),
                        Indicate(shield_rule, scale_factor=1.14, color=TEAL),
                    ],
                    1.15,
                    EASE.expressive,
                ),
            ],
        )


class S117PrepareNotPublish(ShotScene):
    """Animated sealed-envelope vs unpublished-locked-document contrast."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s111_test_transparent_account.jpg",
            darken=0.34,
            tint=0.46,
            blur=3,
            focus=(0.5, 0.45),
            scrims=(("top", 0.94, 0.48), ("bottom", 0.94, 0.58)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("المسودة: وين الدليل؟", accent=GOLD, title_size=62)

        # RIGHT: Sealed Envelope Column (direct 1.33x inline icon on exact horizontal line)
        r_ttl = fit_arabic_text("بلا إعلان إعداد", max_width=4.05, size=38, color=C.TEAL_LIGHT, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        r_head = _icon_text_inline("envelope-fill", r_ttl, TEAL, buff=0.18, bg=C.BG)
        r_body = ar_paragraph("غياب مصدر الوعد وبدايته هو وحده جواب واضح", max_width=4.85, size=38, color=CREAM)
        right_col = rtl_stack(_accent_rule(1.5, TEAL), r_head, r_body, buff=0.22, aligned_edge=RIGHT)

        divider = _v_divider(height=3.5, color=GOLD, opacity=0.48)

        # LEFT: Locked Unpublished Document Column (direct 1.33x inline icon on exact horizontal line)
        l_ttl = fit_arabic_text("انكتبت بلا نشر", max_width=4.05, size=38, color="#FFC8D4", bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        l_head = _icon_text_inline("file-earmark-lock2-fill", l_ttl, CORAL, buff=0.18, bg=C.BG)
        l_body = ar_paragraph("خطوة إجرائية صارت، بس الشفافية ما تحققت", max_width=4.85, size=38, color=CREAM)
        left_col = rtl_stack(_accent_rule(1.5, CORAL), l_head, l_body, buff=0.22, aligned_edge=RIGHT)

        cols = rtl_row(right_col, divider, left_col, buff=0.40, aligned_edge=UP)
        g.place_in_body(cols, header_mob=hdr, gap=0.42)
        cine(
            self,
            p,
            hdr,
            [(right_col, "rise"), (divider, "fade"), (left_col, "pop")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        Indicate(r_head.icon_mob, scale_factor=1.14, color=TEAL),
                        Wiggle(l_head.icon_mob, scale_value=1.14, rotation_angle=0.08, n_wiggles=3),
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
        hdr = g.header_zone("مطلوب خطة المئة يوم", accent=SKY, title_size=62)

        # 3 stepped rising 3D monoliths (RIGHT -> LEFT: البداية -> النهاية -> النتائج)
        m1 = _station_monolith_3d(1.30, 0.85, TEAL)
        m2 = _station_monolith_3d(1.30, 1.30, GOLD)
        m3 = _station_monolith_3d(1.30, 1.75, VIOLET)

        def _stage(mono: Group, ttl: str, sub: str, col: str, mw: float) -> Group:
            t = fit_arabic_text(ttl, max_width=mw, size=40, color=col, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
            s = fit_arabic_text(sub, max_width=mw, size=38, color=CREAM, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
            return Group(mono, t, s).arrange(DOWN, buff=0.18)

        st1 = _stage(m1, "البداية", "الانطلاق", C.TEAL_LIGHT, 3.15)
        st2 = _stage(m2, "النهاية", "الختام", C.GOLD_LIGHT, 3.15)
        st3 = _stage(m3, "النتائج", "أرقام معلنة", "#E2D9FF", 3.30)
        a1 = _mark_lint_ignore(Arrow(RIGHT * 0.42, LEFT * 0.42, buff=0, color=TEAL, stroke_width=4.2))
        a2 = _mark_lint_ignore(Arrow(RIGHT * 0.42, LEFT * 0.42, buff=0, color=GOLD, stroke_width=4.2))
        stations_row = rtl_row(st1, a1, st2, a2, st3, buff=0.22, aligned_edge=DOWN)

        # Operational dashboard 3D base rail with continuous live progress packets
        dash_rail = _plinth_3d(10.6, SKY, height=0.16, depth=0.40)
        flow_ln = _mark_lint_ignore(Line(RIGHT * 5.0, LEFT * 5.0, stroke_opacity=0))
        flow_ln.match_x(dash_rail).match_y(dash_rail)
        pkts = attach_fg_flow_packets(self, flow_ln, color=GOLD, count=4, radius=0.07, speed=0.46)
        rail_grp = Group(dash_rail, flow_ln, pkts)

        body = Group(stations_row, rail_grp).arrange(DOWN, buff=0.34)
        g.place_in_body(body, header_mob=hdr, gap=0.34)
        cine(
            self,
            p,
            hdr,
            [(rail_grp, "create"), (st1, "pop"), (a1, "fade"), (st2, "pop"), (a2, "fade"), (st3, "pop")],
            fg_motion=[
                ("pulse", m1.cap, {"base_opacity": 0.72, "amp": 0.24, "freq": 2.0, "phase": 0.0}),
                ("pulse", m2.cap, {"base_opacity": 0.72, "amp": 0.24, "freq": 2.0, "phase": 1.0}),
                ("pulse", m3.cap, {"base_opacity": 0.72, "amp": 0.24, "freq": 2.0, "phase": 2.0}),
            ],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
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
        hdr = g.header_zone("اختبار الحساب الشفاف", accent=GOLD, title_size=62)

        # TOP BAND: Unified $150M Financial Ledger Card (RIGHT: single-line Cairo 150 مليون دولار + subtitle, LEFT: 3 breakdown bars)
        savings_metric = fit_arabic_text(
            REPORTED_SAVINGS_AR,
            max_width=5.40,
            size=48,
            color="#FFE082",
            bg=C.SURFACE_DEEP,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        lead = fit_arabic_text(
            "بلا منهجية منشورة",
            max_width=5.40,
            size=38,
            color="#FFD6DE",
            bg=C.SURFACE_DEEP,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        ledger_text = rtl_stack(savings_metric, lead, buff=0.14, aligned_edge=RIGHT)
        b1 = _mini_meter(0.85, GOLD, width=4.35, height=0.20)
        b2 = _mini_meter(0.52, SKY, width=4.35, height=0.20)
        b3 = _mini_meter(0.18, CORAL, width=4.35, height=0.20)
        ledger_bars = rtl_stack(b1, b2, b3, buff=0.22, aligned_edge=RIGHT)
        divider = _v_divider(height=1.55, color=GOLD, opacity=0.48)
        ledger_inner = rtl_row(ledger_text, divider, ledger_bars, buff=0.38)
        ledger_bg = _mark_lint_ignore(
            RoundedRectangle(
                corner_radius=0.18,
                width=11.00,
                height=max(2.05, float(ledger_inner.height) + 0.52),
                fill_color=C.SURFACE_DEEP,
                fill_opacity=0.95,
                stroke_color=GOLD,
                stroke_width=2.8,
            )
        )
        ledger_inner.match_x(ledger_bg).match_y(ledger_bg)
        ledger = Group(ledger_bg, ledger_inner)

        # BOTTOM BAND: 3 Sharp Single-Line Audit Questions with crisp right-edge accent rules
        def _compact_q(text: str, accent: str) -> Group:
            lbl = fit_arabic_text(
                text,
                max_width=10.40,
                size=38,
                color=CREAM,
                bg=C.BG,
                max_lines=1,
                aligned_edge=RIGHT,
                strict_single_line=True,
            )
            bar = _mark_lint_ignore(
                RoundedRectangle(
                    corner_radius=0.04,
                    width=0.09,
                    height=max(0.42, float(lbl.height) * 0.92),
                    fill_color=accent,
                    fill_opacity=0.95,
                    stroke_width=0,
                )
            )
            row = rtl_row(bar, lbl, buff=0.18)
            row.bar = bar
            return row

        q1 = _compact_q("ما تعريف الثانية بعد النفط؟", GOLD)
        q2 = _compact_q("سنوي أم مرة واحدة؟", SKY)
        q3 = _compact_q("أين كشف المنهجية؟", CORAL)
        questions = rtl_stack(q1, q2, q3, buff=0.28, aligned_edge=RIGHT)

        body = rtl_stack(ledger, questions, buff=0.38, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.34)
        cine(
            self,
            p,
            hdr,
            [(ledger, "grow"), (q1, "rise"), (q2, "rise"), (q3, "pop")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        Indicate(savings_metric, scale_factor=1.08, color=GOLD),
                        Indicate(q3.bar, scale_factor=1.16, color=CORAL),
                    ],
                    1.15,
                    EASE.expressive,
                ),
            ],
        )


class S119RealTransaction(ShotScene):
    """Realistic smartphone UI on 3D plinth (RIGHT) + live 3-step citizen transaction flow with generous divider padding."""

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
        hdr = g.header_zone("اختبار واحد يكفي", accent=TEAL, title_size=62)

        phone = _build_iraq_pass_phone(
            width=3.24,
            height=3.85,
            accent=C.TEAL_LIGHT,
            status_color=TEAL,
            title_text="عراق باس",
            show_qr=True,
        )
        phone_plinth = _plinth_3d(3.05, TEAL)
        right_col = Group(phone, phone_plinth).arrange(DOWN, buff=0.12)
        divider = _v_divider(height=3.8, color=TEAL, opacity=0.48)

        def _step_row(num_str: str, text: str, col: str) -> Group:
            n = bignum(num_str, size=48, color=col, bg=C.BG)
            bar = _mark_lint_ignore(Rectangle(width=0.06, height=0.48, fill_color=col, fill_opacity=0.88, stroke_width=0))
            t = fit_arabic_text(
                text,
                max_width=6.05,
                size=38,
                color=CREAM,
                bg=C.BG,
                max_lines=1,
                aligned_edge=RIGHT,
                strict_single_line=True,
            )
            return rtl_row(n, bar, t, buff=0.18)

        r1 = _step_row("1", "نختار معاملة منكم", C.TEAL_LIGHT)
        r2 = _step_row("2", "نعلنها قبل الاختبار", C.GOLD_LIGHT)
        r3 = _step_row("3", "ننجزها بلا ورق", "#B8E6FF")
        steps = rtl_stack(r1, r2, r3, buff=0.50, aligned_edge=RIGHT)

        body = rtl_row(right_col, divider, steps, buff=0.54)
        g.place_in_body(body, header_mob=hdr, gap=0.36)
        cine(
            self,
            p,
            hdr,
            [(right_col, "grow"), (divider, "fade"), (r1, "rise"), (r2, "rise"), (r3, "pop")],
            fg_motion=[
                ("orbit", phone.scan_arc, {"rate": 0.65}),
                ("pulse", phone_plinth, {"base_opacity": 0.65, "amp": 0.25, "freq": 2.0}),
            ],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        Rotate(phone.scan_arc, angle=math.pi),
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
    """Animated comment-box + mobile-test prompt mockup across the 80% safe canvas."""

    def construct(self):
        p = CH11_PLATES.plate(
            "extra-sources/s02-s08-paper-bundles-bound-string-pexels-bozo-gunjajevic.jpg",
            darken=0.60,
            tint=0.42,
            blur=4,
            focus=(0.50, 0.50),
            scrims=(("top", 0.92, 0.46), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("سؤال التعليقات", accent=GOLD, title_size=62)

        # Direct 1.33x inline icon + primary question on exact same horizontal line
        primary_q = fit_arabic_text(
            "أي معاملة تعبتكم؟",
            max_width=8.60,
            size=44,
            color=GOLD,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        q_row = _icon_text_inline("chat-dots-fill", primary_q, GOLD, buff=0.24, bg=C.BG)

        # Live comment input bar mockup with direct 1.33x phone glyph
        box = _mark_lint_ignore(
            RoundedRectangle(
                corner_radius=0.18,
                width=10.6,
                height=1.75,
                fill_color=C.SURFACE_DEEP,
                fill_opacity=0.92,
                stroke_color=TEAL,
                stroke_width=2.6,
            )
        )
        sub_cta = ar_paragraph(
            "اكتبولنا اسمها بالتعليقات، ونختبرها أمامكم بالموبايل",
            max_width=9.00,
            size=38,
            color=CREAM,
        )
        input_inner = _icon_text_inline("phone-fill", sub_cta, TEAL, buff=0.22, bg=C.SURFACE_DEEP)
        comment_box = Group(box, input_inner)

        cta_block = rtl_stack(q_row, comment_box, buff=0.42, aligned_edge=RIGHT)
        g.place_in_body(cta_block, header_mob=hdr, gap=0.44)
        cine(
            self,
            p,
            hdr,
            [(q_row, "pop"), (comment_box, "rise")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        Wiggle(q_row.icon_mob, scale_value=1.14, rotation_angle=0.06, n_wiggles=3),
                        Indicate(input_inner.icon_mob, scale_factor=1.18, color=TEAL),
                    ],
                    1.10,
                    EASE.expressive,
                ),
            ],
        )


class S121SubscribeReturn(ShotScene):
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
        hdr = g.header_zone("موعد المتابعة بالوثائق", accent=GOLD, title_size=62)

        def _dossier_col(t: str, s: str, col: str, mw: float) -> Group:
            doc = _dossier_3d(1.60, 1.38, col)
            ttl = fit_arabic_text(t, max_width=mw, size=40, color=col, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
            sub = fit_arabic_text(s, max_width=mw, size=38, color=CREAM, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
            col_grp = Group(doc, ttl, sub).arrange(DOWN, buff=0.18)
            col_grp.doc = doc
            return col_grp

        m1 = _dossier_col("المسودة", "نص القانون", "#FFE699", 3.20)
        m2 = _dossier_col("الموازنة", "الكلفة", "#B8E6FF", 3.20)
        m3 = _dossier_col(HUNDRED_DAY_PLAN_AR, "النتائج", C.TEAL_LIGHT, 3.20)
        d1 = _v_divider(height=2.8, color=GOLD, opacity=0.45)
        d2 = _v_divider(height=2.8, color=SKY, opacity=0.45)
        dossiers_row = rtl_row(m1, d1, m2, d2, m3, buff=0.36, aligned_edge=DOWN)

        # Animated timeline conduit beneath the 3D dossiers
        conduit = _mark_lint_ignore(Line(RIGHT * 4.8, LEFT * 4.8, color=GOLD, stroke_width=4.0, stroke_opacity=0.80))
        pkts = attach_fg_flow_packets(self, conduit, color=TEAL, count=4, radius=0.07, speed=0.45)
        conduit_grp = Group(conduit, pkts)

        return_strip = _bottom_strip(
            "متابعة بالوثائق لوزارة الاقتصاد الرقمي",
            C.GOLD_LIGHT,
            width=10.8,
            size=38,
        )
        body = Group(dossiers_row, conduit_grp, return_strip).arrange(DOWN, buff=0.34)
        g.place_in_body(body, header_mob=hdr, gap=0.34)
        cine(
            self,
            p,
            hdr,
            [(m1, "pop"), (d1, "fade"), (m2, "pop"), (d2, "fade"), (m3, "pop"), (conduit_grp, "create"), (return_strip, "rise")],
            fg_motion=[
                ("float", m1.doc, {"amp": 0.035, "freq": 1.5, "phase": 0.0}),
                ("float", m2.doc, {"amp": 0.035, "freq": 1.5, "phase": 1.0}),
                ("float", m3.doc, {"amp": 0.035, "freq": 1.5, "phase": 2.0}),
            ],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        LaggedStart(
                            Indicate(m1.doc.seal, scale_factor=1.18, color=GOLD),
                            Indicate(m2.doc.seal, scale_factor=1.18, color=SKY),
                            Indicate(m3.doc.seal, scale_factor=1.18, color=TEAL),
                            lag_ratio=0.22,
                        ),
                    ],
                    1.20,
                    EASE.expressive,
                ),
            ],
        )


class S121aBudgetVotePostponed(ShotScene):
    """Animated calendar flip (26 → 29 كانون الأول) with parliamentary vote status indicator."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s121a_budget_vote_postponed.jpg",
            darken=0.58,
            tint=0.44,
            blur=3,
            focus=(0.5, 0.45),
            scrims=(("top", 0.94, 0.46), ("bottom", 0.94, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("تأجّل التصويت إلى الثلاثاء", accent=GOLD, title_size=60)

        cal_26 = _build_calendar_card("26", "كانون الأول", "السبت", CORAL)
        shift_arrow = _mark_lint_ignore(Arrow(RIGHT * 0.65, LEFT * 0.65, buff=0, color=GOLD, stroke_width=5.0))
        cal_29 = _build_calendar_card("29", "كانون الأول", "الثلاثاء", GOLD)

        dates_row = rtl_row(cal_26, shift_arrow, cal_29, buff=0.46)
        status_note = _bottom_strip(
            "تأجيل التصويت بانتظار الحسم البرلماني",
            SKY,
            width=10.8,
            size=38,
        )
        body = rtl_stack(dates_row, status_note, buff=0.38, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.40)
        cine(
            self,
            p,
            hdr,
            [(cal_26, "rise"), (shift_arrow, "pop"), (cal_29, "pop"), (status_note, "rise")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        Wiggle(shift_arrow, scale_value=1.16, rotation_angle=0.06, n_wiggles=3),
                        Indicate(cal_29.num, scale_factor=1.14, color=GOLD),
                    ],
                    1.05,
                    EASE.expressive,
                ),
            ],
        )


class S121bWhoPaysWhoBenefits(ShotScene):
    """Animated financial balance scale atop 3D pedestal with generous divider spacing & single-line items."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s121b_who_pays_who_benefits.jpg",
            darken=0.72,
            tint=0.60,
            blur=3,
            focus=(0.5, 0.5),
            scrims=(("top", 0.92, 0.48), ("bottom", 0.94, 0.62)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("منو يدفع ومنو يستفيد؟", accent=GOLD, title_size=62)

        scale_mob = _build_balance_scale(tilt_rad=-0.08)
        scale_plinth = _plinth_3d(2.20, GOLD)
        scale_rig = Group(scale_mob, scale_plinth).arrange(DOWN, buff=0.06)

        r_ttl = fit_arabic_text("منو يدفع؟", max_width=4.65, size=40, color="#FFC8D4", bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        r1 = _editorial_line("رسوم الخدمات", CORAL, max_width=4.65, size=38)
        r2 = _editorial_line("كلفة الموازنة", CORAL, max_width=4.65, size=38)
        right_col = rtl_stack(r_ttl, r1, r2, buff=0.16, aligned_edge=RIGHT)

        divider = _v_divider(height=2.1, color=GOLD, opacity=0.50)

        l_ttl = fit_arabic_text("منو يستفيد؟", max_width=4.80, size=40, color="#E2D9FF", bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        l1 = _editorial_line("تشكيلات ومناصب", VIOLET, max_width=4.80, size=38)
        l2 = _editorial_line("المواطن بالتنفيذ", TEAL, max_width=4.80, size=38)
        left_col = rtl_stack(l_ttl, l1, l2, buff=0.16, aligned_edge=RIGHT)

        cols = rtl_row(right_col, divider, left_col, buff=0.58, aligned_edge=UP)
        condition_strip = _bottom_strip(
            "المعيار: الحساب · القانون · الموبايل",
            C.GOLD_LIGHT,
            width=10.8,
            size=38,
        )
        body = Group(scale_rig, cols, condition_strip).arrange(DOWN, buff=0.26)
        g.place_in_body(body, header_mob=hdr, gap=0.34)
        cine(
            self,
            p,
            hdr,
            [(scale_rig, "grow"), (right_col, "rise"), (divider, "fade"), (left_col, "rise"), (condition_strip, "pop")],
            fg_motion=[
                ("orbit", scale_mob.beam, {"oscillate_amp": 0.08, "freq": 1.6, "about_point": scale_mob.pivot.get_center()}),
            ],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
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
        hdr = g.header_zone("الحكم بالنتائج لا بالنية", accent=GOLD, title_size=62)

        def _verdict_col(title: str, sub: str, col: str) -> Group:
            gauge = speedometer_gauge(
                0.0,
                sub,
                max_value=100.0,
                value_text=title,
                is_percent=False,
                radius=0.86,
                size="compact",
                color=col,
                value_size=38,
                label_size=38,
                label_buff=0.34,
                start_at_zero=True,
            )
            plinth = _plinth_3d(2.15, col)
            col_grp = Group(gauge, plinth).arrange(DOWN, buff=0.16)
            col_grp.gauge = gauge
            col_grp.plinth = plinth
            return col_grp

        c1 = _verdict_col("القانون", "بلا نص منشور", "#FFD6DE")
        c2 = _verdict_col("الكلفة", "بلا ميزانية", C.GOLD_LIGHT)
        c3 = _verdict_col("القيادة", "بلا صلاحيات", "#E2D9FF")

        d1 = _v_divider(height=3.2, color=C.BORDER, opacity=0.48)
        d2 = _v_divider(height=3.2, color=C.BORDER, opacity=0.48)
        row = rtl_row(c1, d1, c2, d2, c3, buff=0.36, aligned_edge=DOWN)
        verdict_strip = _bottom_strip(
            "النجاح يُقاس بالمنجز الفعلي لا بالوعود",
            C.GOLD_LIGHT,
            width=10.8,
            size=38,
        )
        body = Group(row, verdict_strip).arrange(DOWN, buff=0.36)
        g.place_in_body(body, header_mob=hdr, gap=0.38)
        cine(
            self,
            p,
            hdr,
            [(c1, "pop"), (d1, "fade"), (c2, "pop"), (d2, "fade"), (c3, "pop"), (verdict_strip, "rise")],
            fg_motion=[
                ("pulse", c1.plinth, {"base_opacity": 0.65, "amp": 0.25, "freq": 2.0, "phase": 0.0}),
                ("pulse", c2.plinth, {"base_opacity": 0.65, "amp": 0.25, "freq": 2.0, "phase": 1.0}),
                ("pulse", c3.plinth, {"base_opacity": 0.65, "amp": 0.25, "freq": 2.0, "phase": 2.0}),
            ],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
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
            darken=0.70,
            tint=0.58,
            blur=3,
            focus=(0.5, 0.45),
            scrims=(("top", 0.92, 0.48), ("bottom", 0.94, 0.60)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("سابقة دمج العلوم", accent=CORAL, title_size=62)

        def _hist_col(num_str: str, label: str, col: str, *, max_w: float = 3.1, is_num: bool = True) -> Group:
            plinth = _plinth_3d(min(2.2, max_w - 0.35), col)
            pri = (
                bignum(num_str, size=54, color=col, bg=C.BG)
                if is_num
                else fit_arabic_text(num_str, max_width=max_w, size=38, color=col, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
            )
            lbl = fit_arabic_text(label, max_width=max_w, size=38, color=CREAM, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
            return rtl_stack(plinth, pri, lbl, buff=0.18, aligned_edge=RIGHT)

        c1 = _hist_col(SCIENCE_MERGER_YEAR_AR, "دمج العلوم", "#FFD6DE", max_w=2.95, is_num=True)
        c2 = _hist_col(RESEARCH_AUTHORITY_STAFF_2015_AR, "موظف تحولوا", C.GOLD_LIGHT, max_w=3.55, is_num=True)
        c3 = _hist_col(SCIENCE_NO_LAW_YEARS_AR, "بلا غطاء قانوني", "#FFD6DE", max_w=4.00, is_num=False)
        d1 = _v_divider(height=2.2, color=C.BORDER, opacity=0.48)
        d2 = _v_divider(height=2.2, color=C.BORDER, opacity=0.48)
        row = rtl_row(c1, d1, c2, d2, c3, buff=0.24, aligned_edge=UP)

        gap_bar = progress_bar_rtl(
            "فجوة بلا قانون",
            1.0,
            value_text=ar_date_range("2015", "2024"),
            color="#FFC8D4",
            width=10.6,
            height=0.28,
            label_size=38,
        )
        bridge_path = _mark_lint_ignore(Line(gap_bar.track.get_right(), gap_bar.track.get_left(), stroke_opacity=0))
        bridge_pkts = attach_fg_flow_packets(self, bridge_path, color=GOLD, count=3, radius=0.075, speed=0.44)
        gap_grp = Group(gap_bar, bridge_path, bridge_pkts)

        body = rtl_stack(row, gap_grp, buff=0.46, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.40)
        cine(
            self,
            p,
            hdr,
            [(c1, "pop"), (d1, "fade"), (c2, "pop"), (d2, "fade"), (c3, "pop"), (gap_grp, "rise")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        Indicate(c2, scale_factor=1.06, color=GOLD),
                        Indicate(gap_bar.fill, scale_factor=1.03, color=CORAL),
                    ],
                    1.20,
                    EASE.expressive,
                ),
            ],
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


class S124EndBridge(ShotScene):
    """Unbroken YouTube End-Screen Bridge (>= 6.0s active duration, 100% clear of
    YOUTUBE_ENDSCREEN_SAFE_ZONES strictly above y = -0.95) with live portal/app preview & subscribe pulse."""

    ENDSCREEN_ZONES = YOUTUBE_ENDSCREEN_SAFE_ZONES
    MIN_ACTIVE_DURATION = 6.0

    def build(self):
        p = CH11_PLATES.plate(
            "s124_end_bridge_science_story.jpg",
            darken=0.46,
            tint=0.44,
            scrims=(("top", 0.94, 0.54), ("bottom", 0.88, 0.48)),
            z_index=-10,
        )

        # Top RTL headline spanning the upper safe band (y ~ +2.82)
        promise_main = fit_width(big("نختبر المعاملة من الموبايل، أمامكم", size=54, color=CREAM), 10.6)
        promise_main.to_edge(UP, buff=0.80)
        promise_main.align_to([5.69, 0, 0], RIGHT)
        clamp_safe(promise_main)

        # RIGHT (Primary RTL focal object): Dark-mode Mobile & Ur Portal Live Test Preview
        # Generous internal card padding (phone_w=3.75, max_width=2.55) so zero text ever touches borders
        # Positioned strictly above y = -0.95 so 100% clear of YOUTUBE_ENDSCREEN_SAFE_ZONES
        phone_w, phone_h = 3.85, 2.95
        phone_shell = RoundedRectangle(
            corner_radius=0.22,
            width=phone_w,
            height=phone_h,
            fill_color="#12092B",
            fill_opacity=0.96,
            stroke_color=TEAL,
            stroke_width=3.2,
        )
        phone_notch = RoundedRectangle(
            corner_radius=0.05,
            width=0.78,
            height=0.10,
            fill_color="#070312",
            fill_opacity=1.0,
            stroke_width=0,
        ).next_to(phone_shell.get_top() + DOWN * 0.10, DOWN, buff=0)

        ur_logo_path = Path(__file__).resolve().parents[3] / "assets" / "products" / "ur_portal.png"
        ur_logo_phone = ImageMobject(str(ur_logo_path))
        ur_logo_phone.scale_to_fit_height(0.48)
        ur_logo_phone.lint_ignore = True

        def _step_row(txt: str, col: str) -> VGroup:
            dot = Dot(radius=0.065, color=col)
            lbl = fit_arabic_text(
                txt,
                max_width=3.00,
                size=38,
                color=CREAM,
                bg="#12092B",
                max_lines=1,
                aligned_edge=RIGHT,
                strict_single_line=True,
            )
            return rtl_row(dot, lbl, buff=0.14)

        st1 = _step_row("عراق باس", TEAL)
        st2 = _step_row("المستمسك", GOLD)
        st3 = _step_row("الإنجاز", SKY)

        prog_track = Rectangle(width=2.75, height=0.12, fill_color="#24164A", fill_opacity=0.95, stroke_width=0)
        prog_fill = Rectangle(width=1.95, height=0.12, fill_color=TEAL, fill_opacity=0.96, stroke_width=0)
        prog_fill.align_to(prog_track, RIGHT).match_y(prog_track)
        prog_bar = VGroup(prog_track, prog_fill)

        steps_col = Group(st1, st2, st3, prog_bar).arrange(DOWN, buff=0.12, aligned_edge=RIGHT)
        phone_inner = Group(ur_logo_phone, steps_col).arrange(DOWN, buff=0.14)
        phone_inner.match_x(phone_shell).match_y(phone_shell)
        right_plaque = Group(phone_shell, phone_notch, phone_inner)

        # LEFT (Secondary RTL): Structured Next-Episode Bridge Card with generous inner padding
        card_w, card_h = 7.05, 2.95
        bridge_card = RoundedRectangle(
            corner_radius=0.18,
            width=card_w,
            height=card_h,
            fill_color="#160B35",
            fill_opacity=0.92,
            stroke_color=GOLD,
            stroke_width=2.6,
        )
        card_accent = Rectangle(
            width=card_w,
            height=0.10,
            fill_color=GOLD,
            fill_opacity=0.88,
            stroke_width=0,
        ).align_to(bridge_card, UP)

        next_ep_lbl = fit_arabic_text(
            "الحلقة القادمة",
            max_width=6.00,
            size=40,
            color=C.GOLD_LIGHT,
            bg="#160B35",
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )

        promise_sub_txt = fit_arabic_text(
            "بوابة أور وعراق باس",
            max_width=5.55,
            size=38,
            color=C.TEAL_LIGHT,
            bg="#160B35",
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        ur_logo = ImageMobject(str(ur_logo_path))
        ur_logo.scale_to_fit_height(paired_icon_height(promise_sub_txt, min_height=0.42, max_height=0.50))
        ur_logo.lint_ignore = True
        promise_sub = Group(promise_sub_txt, ur_logo).arrange(RIGHT, buff=0.16)

        sep = _h_divider(width=6.05, color=TEAL, opacity=0.48)

        act_r_txt = fit_arabic_text("تجربة حية", max_width=2.65, size=38, color=C.TEAL_LIGHT, bg="#160B35", max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        act_r = _icon_text_inline("phone-fill", act_r_txt, TEAL, buff=0.14, bg="#160B35")
        bridge_arrow = _mark_lint_ignore(Arrow(RIGHT * 0.26, LEFT * 0.26, buff=0, color=GOLD, stroke_width=4.0))
        act_l_txt = fit_arabic_text("اشتركوا", max_width=2.30, size=38, color=C.GOLD_LIGHT, bg="#160B35", max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        act_l = _icon_text_inline("bell-fill", act_l_txt, GOLD, buff=0.14, bg="#160B35")
        action_row = rtl_row(act_r, bridge_arrow, act_l, buff=0.18)

        card_inner = Group(next_ep_lbl, promise_sub, sep, action_row).arrange(DOWN, buff=0.22, aligned_edge=RIGHT)
        card_inner.match_x(bridge_card).match_y(bridge_card)
        left_plaque = Group(bridge_card, card_accent, card_inner)
        left_plaque.bridge_arrow = bridge_arrow

        # Compose RIGHT focal mobile preview + LEFT bridge card cleanly above y = -0.95
        main_band = rtl_row(right_plaque, left_plaque, buff=0.38)
        main_band.next_to(promise_main, DOWN, buff=0.30)
        main_band.align_to([5.69, 0, 0], RIGHT)
        if main_band.get_bottom()[1] < -0.90:
            main_band.next_to(
                [main_band.get_center()[0], -0.90, 0],
                UP,
                buff=0,
            )
        clamp_safe(main_band)

        foreground = [promise_main, right_plaque, left_plaque]
        return p, foreground

    @staticmethod
    def play_closing_bridge_beat(scene, p, foreground):
        """Clean visual beat handler for the Chapter 14 closing bridge using
        word-aligned WriteRTL on the primary promise and flat 2D HUD locking."""
        from components.arabic import pop_in, write_rtl

        promise_main, right_plaque, left_plaque = foreground
        bridge_arrow = getattr(left_plaque, "bridge_arrow", left_plaque)
        active_duration = 0.0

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

        scene.play(pop_in(right_plaque, shift=LEFT * 0.22), run_time=0.65, rate_func=EASE.enter)
        active_duration += 0.65

        scene.play(
            pop_in(left_plaque, shift=UP * 0.22),
            run_time=0.65,
            rate_func=EASE.enter,
        )
        active_duration += 0.65

        ambient_beats = (
            (1.20, lambda: scene.play(
                p.animate.scale(1.016),
                Wiggle(bridge_arrow, scale_value=1.08, rotation_angle=0.04, n_wiggles=2),
                run_time=1.20,
                rate_func=EASE.standard,
            )),
            (1.20, lambda: scene.play(
                p.animate.scale(1.012),
                right_plaque.animate.scale(1.022),
                run_time=1.20,
                rate_func=EASE.standard,
            )),
            (1.20, lambda: scene.play(
                p.animate.scale(1.014),
                right_plaque.animate.scale(1 / 1.022),
                left_plaque.animate.scale(1.022),
                Wiggle(bridge_arrow, scale_value=1.06, rotation_angle=0.03, n_wiggles=2),
                run_time=1.20,
                rate_func=EASE.standard,
            )),
            (1.20, lambda: scene.play(
                p.animate.scale(1 / 1.012),
                left_plaque.animate.scale(1 / 1.022),
                run_time=1.20,
                rate_func=EASE.standard,
            )),
        )
        for beat_rt, beat_fn in ambient_beats:
            beat_fn()
            active_duration += beat_rt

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
