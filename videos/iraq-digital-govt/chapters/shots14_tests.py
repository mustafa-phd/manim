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
    DecimalNumber,
    Dot,
    Group,
    ImageMobject,
    Indicate,
    LaggedStart,
    Line,
    MoveAlongPath,
    Rectangle,
    Rotate,
    RoundedRectangle,
    ShowPassingFlash,
    Text,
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
from components.badges import bignum, fit_arabic_text, paired_icon_height, safe_deep_icon
from components.charts import animate_speedometer_gauge, speedometer_gauge
from components.layout import (
    accent_rule as _accent_rule,
    bottom_strip as _bottom_strip,
    editorial_line as _editorial_line,
    h_divider as _h_divider,
    mark_lint_ignore as _mark_lint_ignore,
    v_divider as _v_divider,
)
from components.shot_helpers import (
    _hdr_kw,
    play_rehook_beat as _play_rehook_beat,
    shot_big as big,
)
from components.tokens import C, EASE
from pipeline.common import (
    CORAL,
    GOLD,
    HEADLINE_MAX_WIDTH,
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


def _direct_icon(
    name: str,
    color: str,
    *,
    height: float = 0.68,
    paired_text=None,
    bg: str = C.BG,
):
    h = paired_icon_height(paired_text, min_height=0.42) if paired_text is not None else max(0.32, float(height))
    return safe_deep_icon(name, color, bg, height=h, max_width=h)


def _icon_text_inline(icon_name: str, text_mob, color: str, *, buff: float = 0.20, bg: str = C.BG) -> Group:
    ic = _direct_icon(icon_name, color, paired_text=text_mob, bg=bg)
    row = rtl_row(ic, text_mob, buff=buff)
    row.icon_mob = ic
    row.text_mob = text_mob
    return row


def _mini_meter(fraction: float, accent: str, *, width: float = 2.6, height: float = 0.14) -> VGroup:
    frac = max(0.04, min(1.0, float(fraction)))
    track = RoundedRectangle(
        corner_radius=height / 2.0,
        width=width,
        height=height,
        fill_color=C.SURFACE_ELEVATED,
        fill_opacity=0.92,
        stroke_color=C.BORDER,
        stroke_width=1.4,
    )
    fill = RoundedRectangle(
        corner_radius=height / 2.0,
        width=max(height, width * frac),
        height=height,
        fill_color=accent,
        fill_opacity=0.96,
        stroke_width=0,
    )
    fill.align_to(track, RIGHT)
    dot = Dot(fill.get_left(), radius=height * 0.62, color=CREAM)
    dot.set_stroke(accent, width=2.5)
    meter = _mark_lint_ignore(VGroup(track, fill, dot))
    meter.track = track
    meter.fill = fill
    meter.dot = dot
    meter.target_fraction = frac
    return meter


def _counter_num(value: float, *, num_decimal_places: int = 0, size: int = 62, color: str = GOLD) -> DecimalNumber:
    dn = DecimalNumber(value, num_decimal_places=num_decimal_places, font_size=size, color=color, mob_class=Text)
    dn._final_value = value
    return dn


def _play_live_beats(scene, plate_mob, beats):
    if not getattr(scene, "animate_mode", False):
        return
    resolved = beats() if callable(beats) else beats
    for anims, rt, rf in resolved:
        valid = [a for a in anims if a is not None]
        if not valid:
            continue
        if plate_mob is not None:
            valid.append(plate_mob.animate.scale(1.0 + 0.006 * max(0.3, float(rt))))
        scene.play(*valid, run_time=float(rt), rate_func=rf)


def _build_iraq_pass_phone(
    *,
    width: float = 2.98,
    height: float = 4.10,
    accent: str = TEAL,
    status_color: str = TEAL,
    title_text: str = "عراق باس",
    sub_text: str = "هوية رقمية",
    show_qr: bool = True,
) -> Group:
    """High-detail Iraq Pass smartphone digital-ID UI mockup."""
    bezel = RoundedRectangle(
        corner_radius=0.34, width=width, height=height,
        fill_color=C.SURFACE_DEEP, fill_opacity=0.98, stroke_color=accent, stroke_width=3.6,
    )
    screen = RoundedRectangle(
        corner_radius=0.24, width=width - 0.24, height=height - 0.28,
        fill_color=C.BG_DEEP, fill_opacity=0.98, stroke_color=C.BORDER, stroke_width=1.4,
    )
    notch = RoundedRectangle(
        corner_radius=0.06, width=width * 0.34, height=0.11,
        fill_color=C.SURFACE_DEEP, fill_opacity=1.0, stroke_color=C.BORDER, stroke_width=1.0,
    )
    notch.align_to(screen, UP)
    chip = RoundedRectangle(
        corner_radius=0.06, width=0.46, height=0.32,
        fill_color=GOLD, fill_opacity=0.92, stroke_color=CREAM, stroke_width=1.4,
    )
    chip_grp = VGroup(
        chip,
        Line(LEFT * 0.18, RIGHT * 0.18, color=C.BG_DEEP, stroke_width=1.6),
        Line(UP * 0.12, DOWN * 0.12, color=C.BG_DEEP, stroke_width=1.6),
    )
    verified = _direct_icon("patch-check-fill", status_color, height=0.34, bg=C.BG_DEEP)
    compact = (not show_qr) or (height < 3.80)
    top_bar = rtl_row(chip_grp, verified, buff=0.58)
    top_bar.next_to(notch, DOWN, buff=0.12 if compact else 0.16)
    ring_r = 0.40 if compact else 0.52
    outer_ring = Circle(radius=ring_r, color=accent, stroke_width=2.6, stroke_opacity=0.55)
    scan_arc = Arc(radius=ring_r, start_angle=0.3, angle=2.2, color=GOLD, stroke_width=4.2)
    bio_ic = _direct_icon("fingerprint", accent, height=0.46 if compact else 0.60, bg=C.BG_DEEP)
    bio_ring = Group(outer_ring, scan_arc, bio_ic)
    bio_ring.next_to(top_bar, DOWN, buff=0.10 if compact else 0.16)
    ttl = fit_arabic_text(
        title_text, max_width=max(2.58, width - 0.34), size=38, color=accent,
        bg=C.BG_DEEP, max_lines=1, aligned_edge=RIGHT, strict_single_line=True,
    )
    ttl.next_to(bio_ring, DOWN, buff=0.10 if compact else 0.14)
    qr_cells = VGroup()
    for row_vals in ((1, 1, 0, 1), (1, 0, 1, 0), (0, 1, 1, 1), (1, 0, 1, 1)):
        for val in row_vals:
            qr_cells.add(Rectangle(width=0.12, height=0.12, fill_color=CREAM if val else C.SURFACE_ELEVATED, fill_opacity=0.95 if val else 0.40, stroke_width=0))
    qr_cells.arrange_in_grid(rows=4, cols=4, buff=0.03)
    qr_frame = RoundedRectangle(corner_radius=0.06, width=qr_cells.width + 0.14, height=qr_cells.height + 0.14, fill_color=C.SURFACE, fill_opacity=0.90, stroke_color=accent, stroke_width=1.6)
    qr_grp = VGroup(qr_frame, qr_cells) if show_qr else VGroup()
    bars = VGroup(
        _mini_meter(0.86, accent, width=1.18, height=0.10),
        _mini_meter(0.62, GOLD, width=1.18, height=0.10),
        _mini_meter(0.45, SKY, width=1.18, height=0.10),
    ).arrange(DOWN, buff=0.08 if compact else 0.12, aligned_edge=RIGHT)
    bottom_ui = rtl_row(qr_grp, bars, buff=0.18) if show_qr else bars
    bottom_ui.next_to(ttl, DOWN, buff=0.12 if compact else 0.18)
    home_bar = RoundedRectangle(corner_radius=0.03, width=width * 0.36, height=0.06, fill_color=C.BORDER, fill_opacity=0.85, stroke_width=0)
    home_bar.next_to(bottom_ui, DOWN, buff=0.12 if compact else 0.18)
    for m in (bezel, screen, notch, chip_grp, outer_ring, scan_arc, qr_grp, home_bar):
        _mark_lint_ignore(m)
    phone = Group(bezel, screen, notch, top_bar, bio_ring, ttl, bottom_ui, home_bar)
    phone.bezel, phone.screen, phone.scan_arc, phone.bio_ring, phone.qr, phone.bars, phone.verified = bezel, screen, scan_arc, bio_ring, qr_grp, bars, verified
    return phone


def _bridge_word_timestamps(scene, text: str, run_time: float):
    """Build per-word (start, end) windows from S124 cue alignment when available."""
    cue_times = getattr(scene, "cue_times", None) or {}
    if not any(k.startswith("s124.") for k in cue_times):
        return None
    return _cue_word_timestamps(scene, text, None, run_time)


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
    """Animated 3-instrument test rig: calculator/ledger (1), legal gavel/statute (2), smartphone UI (3)."""

    RETIRED_LEGACY_PLATES = (
        "s111_test_transparent_account.jpg",
        "s111_test_law_transparency.jpg",
        "pexels_6282081.jpg",
    )

    def construct(self):
        p = CH11_PLATES.plate(
            "s111_three_practical_tests.jpg",
            darken=0.58,
            tint=0.44,
            blur=3,
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("ثلاثة اختبارات عملية", accent=GOLD, title_size=62)

        c1 = _instrument_col("1", "calculator-fill", "الحساب", "كشف الكلفة", GOLD, max_width=3.45)
        c2 = _instrument_col("2", "book-fill", "القانون", "نشر المسودة", TEAL, max_width=3.50)
        c3 = _instrument_col("3", "phone-fill", "الموبايل", "بلا ورق", VIOLET, max_width=3.20)
        d1 = _v_divider(height=3.2, color=C.BORDER, opacity=0.48)
        d2 = _v_divider(height=3.2, color=C.BORDER, opacity=0.48)
        row = rtl_row(c1, d1, c2, d2, c3, buff=0.18, aligned_edge=UP)
        g.place_in_body(row, header_mob=hdr, gap=0.48)
        cine(
            self,
            p,
            hdr,
            [(c1, "pop"), (d1, "fade"), (c2, "pop"), (d2, "fade"), (c3, "pop")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        LaggedStart(
                            Indicate(c1.ic, scale_factor=1.18, color=GOLD),
                            Indicate(c2.ic, scale_factor=1.18, color=TEAL),
                            Indicate(c3.ic, scale_factor=1.18, color=VIOLET),
                            lag_ratio=0.25,
                        ),
                    ],
                    1.20,
                    EASE.expressive,
                ),
            ],
        )


class S112FeasibilityStudy(ShotScene):
    """Animated 133-page feasibility report stack & June 2026 dossier with live publication checklist."""

    RETIRED_LEGACY_PLATES = (
        "s112_feasibility_133_pages.jpg",
        "s112_draft_law_signing.jpg",
    )

    def construct(self):
        p = CH11_PLATES.plate(
            "archive.jpg",
            darken=0.58,
            tint=0.44,
            blur=4,
            focus=(0.5, 0.45),
            scrims=(("top", 0.92, 0.44), ("bottom", 0.94, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("الدراسة والجدوى: وثيقتان؟", accent=GOLD, title_size=60)

        # RIGHT: 133-page report dossier column (direct 1.33x inline icon + crisp accent bar sub)
        r_ttl = fit_arabic_text(f"دراسة {FEASIBILITY_STUDY_PAGES_AR}", max_width=4.40, size=38, color=TEAL, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        r_head = _icon_text_inline("file-earmark-text-fill", r_ttl, TEAL, buff=0.18, bg=C.BG)
        r_sub = _editorial_line("بلا نص منشور", CORAL, max_width=4.80, size=38)
        right_col = rtl_stack(_accent_rule(1.5, TEAL), r_head, r_sub, buff=0.22, aligned_edge=RIGHT)

        divider = _v_divider(height=2.5, color=C.BORDER, opacity=0.48)

        # LEFT: June 2026 feasibility dossier column (direct 1.33x inline icon + crisp accent bar sub)
        l_ttl = fit_arabic_text("جدوى حزيران 2026", max_width=4.75, size=38, color=CORAL, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        l_head = _icon_text_inline("briefcase-fill", l_ttl, CORAL, buff=0.18, bg=C.BG)
        l_sub = _editorial_line("بلا كلفة معلنة", CORAL, max_width=4.80, size=38)
        left_col = rtl_stack(_accent_rule(1.5, CORAL), l_head, l_sub, buff=0.22, aligned_edge=RIGHT)

        top_row = rtl_row(right_col, divider, left_col, buff=0.28, aligned_edge=UP)
        bottom = _bottom_strip(
            "المطلوب نشره: المسودة · الكلفة · الجدوى",
            GOLD,
            width=11.15,
            size=38,
        )
        body = rtl_stack(top_row, bottom, buff=0.34, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.44)
        cine(
            self,
            p,
            hdr,
            [(right_col, "rise"), (divider, "fade"), (left_col, "rise"), (bottom, "pop")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        Indicate(r_head.icon_mob, scale_factor=1.15, color=TEAL),
                        Wiggle(l_head.icon_mob, scale_value=1.12, rotation_angle=0.06, n_wiggles=3),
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
    """Animated 100-day horizontal progress track with pulsing milestone checkpoints."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s114_hundred_day_plan.jpg",
            darken=0.42,
            tint=0.46,
            blur=3,
            scrims=(("top", 0.94, 0.48), ("bottom", 0.94, 0.58)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("خطة المئة يوم وحدها", accent=SKY, title_size=62)

        # Horizontal animated progress rail with 3 clean geometric milestone checkpoints
        rail = _mark_lint_ignore(Line(RIGHT * 4.8, LEFT * 4.8, color=SKY, stroke_width=4.5, stroke_opacity=0.75))
        n1 = _milestone_dot(GOLD)
        n2 = _milestone_dot(CORAL)
        n3 = _milestone_dot(SKY)
        nodes_row = rtl_row(n1, n2, n3, buff=3.60)
        pulse_dot = _mark_lint_ignore(Dot(rail.get_center(), radius=0.11, color=GOLD))
        pulse_dot.set_stroke(CREAM, width=3.0)
        track_grp = Group(rail, pulse_dot, nodes_row)

        def _mile_lbl(t: str, s: str, col: str, mw: float, ts: int = 42) -> Group:
            return rtl_stack(
                fit_arabic_text(t, max_width=mw, size=ts, color=col, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True),
                fit_arabic_text(s, max_width=mw, size=38, color=CREAM, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True),
                buff=0.14,
                aligned_edge=RIGHT,
            )

        s1_date = fit_arabic_text("18 تشرين الثاني", max_width=4.15, size=38, color=C.GOLD_LIGHT, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        s1_sub = fit_arabic_text("البرلمان · 2026", max_width=4.15, size=38, color=CREAM, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        s1 = rtl_stack(s1_date, s1_sub, buff=0.14, aligned_edge=RIGHT)
        s2 = _mile_lbl(HUNDRED_DAY_PLAN_AR, "من بدئها", "#FFC8D4", 2.35, 38)
        s3 = _mile_lbl("الشرط", "إعلان النتائج", "#B8E6FF", 3.05, 38)
        d1 = _v_divider(height=1.7, color=GOLD, opacity=0.45)
        d2 = _v_divider(height=1.7, color=SKY, opacity=0.45)
        labels = rtl_row(s1, d1, s2, d2, s3, buff=0.36, aligned_edge=UP)

        body = Group(track_grp, labels).arrange(DOWN, buff=0.38)
        g.place_in_body(body, header_mob=hdr, gap=0.48)
        cine(
            self,
            p,
            hdr,
            [(rail, "create"), (nodes_row, "pop"), (labels, "rise")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        MoveAlongPath(pulse_dot, rail),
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
    """Animated 4-agency jurisdictional grid with live connecting boundary lines & central law hub."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s115_draft_must_settle_powers.jpg",
            darken=0.58,
            tint=0.46,
            blur=3,
            focus=(0.5, 0.45),
            scrims=(("top", 0.92, 0.44), ("bottom", 0.94, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("القانون يحسم الصلاحيات", accent=GOLD, title_size=62)

        def _agency_cell(ttl: str, sub: str, col: str) -> Group:
            bar = _mark_lint_ignore(
                Rectangle(width=0.075, height=0.92, fill_color=col, fill_opacity=0.96, stroke_width=0)
            )
            t = fit_arabic_text(ttl, max_width=4.75, size=38, color=col, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
            s = fit_arabic_text(sub, max_width=4.75, size=38, color=CREAM, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
            return rtl_row(bar, rtl_stack(t, s, buff=0.08, aligned_edge=RIGHT), buff=0.20)

        c1 = _agency_cell("الاتصالات", "البنية التحتية", SKY)
        c2 = _agency_cell("البنك المركزي", "المدفوعات والنقد", TEAL)
        c3 = _agency_cell("هيئة الإعلام", "تنظيم الإعلام", VIOLET)
        c4 = _agency_cell("الإقليم", "التنسيق الاتحادي", GOLD)

        vd1 = _v_divider(height=1.5, color=GOLD, opacity=0.55)
        vd2 = _v_divider(height=1.5, color=GOLD, opacity=0.55)
        r1 = rtl_row(c1, vd1, c2, buff=0.22)
        h_div = _h_divider(width=10.8, color=GOLD, opacity=0.55)
        hub_ic = _mark_lint_ignore(Dot(radius=0.11, color=GOLD).set_stroke(CREAM, width=2.4))
        mid_hub = Group(h_div, hub_ic)
        r2 = rtl_row(c3, vd2, c4, buff=0.22)

        grid = rtl_stack(r1, mid_hub, r2, buff=0.26, aligned_edge=RIGHT)
        g.place_in_body(grid, header_mob=hdr, gap=0.42)
        cine(
            self,
            p,
            hdr,
            [(c1, "pop"), (vd1, "fade"), (c2, "pop"), (mid_hub, "pop"), (c3, "pop"), (vd2, "fade"), (c4, "pop")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        Indicate(hub_ic, scale_factor=1.22, color=GOLD),
                        ShowPassingFlash(h_div.copy().set_color(CREAM), time_width=0.5),
                    ],
                    1.05,
                    EASE.expressive,
                ),
            ],
        )


class S116DataAndResearchers(ShotScene):
    """Direct unboxed citizen data-shield & researcher protection diagram feeding 3 legal safeguard rows."""

    RETIRED_LEGACY_PLATES = ("ch08_10/servers_corridor.jpg",)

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

    RETIRED_LEGACY_PLATES = ("s117_prepare_not_publish.jpg",)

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
    """Animated 3-stage 100-day milestone progress bar (البداية → النهاية → النتائج)."""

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

        # Animated 3-stage milestone track rail (clean geometric checkpoints + Manim arrows)
        rail = _mark_lint_ignore(Line(RIGHT * 4.5, LEFT * 4.5, color=TEAL, stroke_width=4.5))
        n1 = _milestone_dot(TEAL)
        n2 = _milestone_dot(GOLD)
        n3 = _milestone_dot(VIOLET)
        a1 = _mark_lint_ignore(Arrow(RIGHT * 0.45, LEFT * 0.45, buff=0, color=TEAL, stroke_width=4.0))
        a2 = _mark_lint_ignore(Arrow(RIGHT * 0.45, LEFT * 0.45, buff=0, color=GOLD, stroke_width=4.0))
        nodes = rtl_row(n1, a1, n2, a2, n3, buff=1.12)
        pkt = _mark_lint_ignore(Dot(rail.get_center(), radius=0.11, color=CREAM))
        pkt.set_stroke(GOLD, width=3.0)
        rail_grp = Group(rail, pkt, nodes)

        def _stage(ttl: str, sub: str, col: str, mw: float) -> Group:
            return rtl_stack(
                fit_arabic_text(ttl, max_width=mw, size=38, color=col, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True),
                fit_arabic_text(sub, max_width=mw, size=38, color=CREAM, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True),
                buff=0.14,
                aligned_edge=RIGHT,
            )

        s1 = _stage("البداية", "تاريخ الانطلاق", C.TEAL_LIGHT, 3.55)
        s2 = _stage("النهاية", "موعد الختام", C.GOLD_LIGHT, 3.15)
        s3 = _stage("النتائج", "أرقام معلنة", "#E2D9FF", 3.15)
        lbl_row = rtl_row(s1, s2, s3, buff=0.48, aligned_edge=UP)

        body = Group(rail_grp, lbl_row).arrange(DOWN, buff=0.38)
        g.place_in_body(body, header_mob=hdr, gap=0.48)
        cine(
            self,
            p,
            hdr,
            [(rail, "create"), (nodes, "pop"), (lbl_row, "rise")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        MoveAlongPath(pkt, rail),
                        LaggedStart(
                            Indicate(n1, scale_factor=1.18, color=TEAL),
                            Indicate(n2, scale_factor=1.18, color=GOLD),
                            Indicate(n3, scale_factor=1.18, color=VIOLET),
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
            darken=0.58,
            tint=0.44,
            blur=6,
            focus=(0.5, 0.45),
            scrims=(("top", 0.92, 0.46), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("اختبار الحساب الشفاف", accent=GOLD, title_size=62)

        # RIGHT: Concrete $150M Financial Ledger Card with live counter & breakdown bars
        ledger_bg = _mark_lint_ignore(
            RoundedRectangle(
                corner_radius=0.16,
                width=4.42,
                height=3.45,
                fill_color=C.SURFACE_DEEP,
                fill_opacity=0.95,
                stroke_color=GOLD,
                stroke_width=2.8,
            )
        )
        dollar_sign = bignum("$", size=54, color=GOLD, bg=C.SURFACE_DEEP)
        num_150 = _counter_num(150, num_decimal_places=0, size=62, color=GOLD)
        hdr_row = rtl_row(dollar_sign, num_150, buff=0.14, aligned_edge=DOWN)
        _, sav_unit = REPORTED_SAVINGS_AR.split(" ", 1)
        sav_lbl = fit_arabic_text(sav_unit, max_width=4.18, size=38, color=CREAM, bg=C.SURFACE_DEEP, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        b1 = _mini_meter(0.85, GOLD, width=3.75, height=0.16)
        b2 = _mini_meter(0.52, SKY, width=3.75, height=0.16)
        b3 = _mini_meter(0.18, CORAL, width=3.75, height=0.16)
        ledger_inner = rtl_stack(hdr_row, sav_lbl, b1, b2, b3, buff=0.22, aligned_edge=RIGHT)
        ledger = Group(ledger_bg, ledger_inner)

        divider = _v_divider(height=3.5, color=GOLD, opacity=0.48)

        # LEFT: 3 Sharp Audit Questions with crisp right-edge accent rules
        lead = fit_arabic_text(
            "بلا منهجية منشورة",
            max_width=6.20,
            size=38,
            color=CORAL,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        q1 = _editorial_line("ما تعريف الثانية؟", GOLD, max_width=6.20, size=38)
        q2 = _editorial_line("سنوي أم مرة واحدة؟", SKY, max_width=6.20, size=38)
        q3 = _editorial_line("أين كشف المنهجية؟", CORAL, max_width=6.20, size=38)
        questions = rtl_stack(lead, q1, q2, q3, buff=0.32, aligned_edge=RIGHT)

        body = rtl_row(ledger, divider, questions, buff=0.24)
        g.place_in_body(body, header_mob=hdr, gap=0.42)
        cine(
            self,
            p,
            hdr,
            [(ledger, "grow"), (divider, "fade"), (lead, "rise"), (q1, "rise"), (q2, "rise"), (q3, "pop")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        ChangeDecimalToValue(num_150, 150),
                        Indicate(dollar_sign, scale_factor=1.16, color=GOLD),
                        Indicate(q3.bar, scale_factor=1.16, color=CORAL),
                    ],
                    1.15,
                    EASE.expressive,
                ),
            ],
        )


class S119RealTransaction(ShotScene):
    """Realistic smartphone UI on RIGHT + live 3-step citizen transaction flow (1, 2, 3 — strictly 1 line each!) on LEFT."""

    def construct(self):
        p = CH11_PLATES.plate(
            "pexels_5807811.jpg",
            darken=0.58,
            tint=0.42,
            focus=(0.58, 0.5),
            blur=7,
            scrims=(("top", 0.95, 0.50), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("اختبار واحد يكفي", accent=TEAL, title_size=62)

        phone = _build_iraq_pass_phone(
            width=2.82,
            height=3.90,
            accent=TEAL,
            status_color=TEAL,
            title_text="عراق باس",
            show_qr=True,
        )
        divider = _v_divider(height=3.6, color=TEAL, opacity=0.48)

        def _step_row(num_str: str, text: str, col: str) -> Group:
            n = bignum(num_str, size=48, color=col, bg=C.BG)
            bar = _mark_lint_ignore(Rectangle(width=0.055, height=0.46, fill_color=col, fill_opacity=0.85, stroke_width=0))
            t = fit_arabic_text(
                text,
                max_width=7.35,
                size=38,
                color=CREAM,
                bg=C.BG,
                max_lines=1,
                aligned_edge=RIGHT,
                strict_single_line=True,
            )
            return rtl_row(n, bar, t, buff=0.14)

        r1 = _step_row("1", "نختار معاملة من تعليقاتكم", TEAL)
        r2 = _step_row("2", "نعلنها قبل الاختبار للشفافية", GOLD)
        r3 = _step_row("3", "ننجزها بالموبايل بلا ورق", SKY)
        steps = rtl_stack(r1, r2, r3, buff=0.46, aligned_edge=RIGHT)

        body = rtl_row(phone, divider, steps, buff=0.16)
        g.place_in_body(body, header_mob=hdr, gap=0.36)
        cine(self, p, hdr, [(phone, "grow"), (divider, "fade"), (r1, "rise"), (r2, "rise"), (r3, "pop")], **_hdr_kw(g, hdr))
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
    """Animated 3-milestone return tracker over Ziggurat of Ur."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s121_subscribe_january_return.jpg",
            darken=0.48,
            tint=0.48,
            focus=(0.5, 0.55),
            sat=1.08,
            scrims=(("top", 0.94, 0.50), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("موعد المتابعة بالوثائق", accent=GOLD, title_size=62)

        rail = _mark_lint_ignore(Line(RIGHT * 4.5, LEFT * 4.5, color=GOLD, stroke_width=4.2))
        n1 = _milestone_dot(GOLD)
        n2 = _milestone_dot(SKY)
        n3 = _milestone_dot(TEAL)
        nodes = rtl_row(n1, n2, n3, buff=3.55)
        dot = _mark_lint_ignore(Dot(rail.get_center(), radius=0.11, color=CREAM))
        dot.set_stroke(GOLD, width=3.0)
        tracker = Group(rail, dot, nodes)

        def _mcol(t: str, s: str, col: str, mw: float) -> Group:
            return rtl_stack(
                fit_arabic_text(t, max_width=mw, size=38, color=col, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True),
                fit_arabic_text(s, max_width=mw, size=38, color=CREAM, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True),
                buff=0.14,
                aligned_edge=RIGHT,
            )

        m1 = _mcol("المسودة", "نص القانون", GOLD, 2.95)
        m2 = _mcol("الموازنة", "الكلفة الرسمية", SKY, 3.90)
        m3 = _mcol(HUNDRED_DAY_PLAN_AR, "نتائج بالأرقام", TEAL, 3.25)
        d1 = _v_divider(height=1.5, color=GOLD, opacity=0.45)
        d2 = _v_divider(height=1.5, color=SKY, opacity=0.45)
        row = rtl_row(m1, d1, m2, d2, m3, buff=0.35, aligned_edge=UP)

        body = Group(tracker, row).arrange(DOWN, buff=0.38)
        g.place_in_body(body, header_mob=hdr, gap=0.48)
        cine(
            self,
            p,
            hdr,
            [(rail, "create"), (nodes, "pop"), (row, "rise")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        MoveAlongPath(dot, rail),
                        LaggedStart(
                            Indicate(n1, scale_factor=1.18, color=GOLD),
                            Indicate(n2, scale_factor=1.18, color=SKY),
                            Indicate(n3, scale_factor=1.18, color=TEAL),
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
    """Animated financial balance scale (منو يدفع؟ vs منو يستفيد؟) with single-line items."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s121b_who_pays_who_benefits.jpg",
            darken=0.58,
            tint=0.44,
            blur=3,
            focus=(0.5, 0.5),
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.56)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("منو يدفع ومنو يستفيد؟", accent=GOLD, title_size=62)

        scale_mob = _build_balance_scale(tilt_rad=-0.08)

        r_ttl = fit_arabic_text("منو يدفع؟", max_width=5.15, size=38, color=CORAL, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        r1 = _editorial_line("رسوم الخدمات", CORAL, max_width=5.15, size=38)
        r2 = _editorial_line("كلفة الموازنة", CORAL, max_width=5.15, size=38)
        right_col = rtl_stack(r_ttl, r1, r2, buff=0.14, aligned_edge=RIGHT)

        divider = _v_divider(height=1.9, color=GOLD, opacity=0.48)

        l_ttl = fit_arabic_text("منو يستفيد؟", max_width=5.40, size=38, color=VIOLET, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        l1 = _editorial_line("تشكيلات ومناصب", VIOLET, max_width=5.40, size=38)
        l2 = _editorial_line("المواطن عند التنفيذ", TEAL, max_width=5.40, size=38)
        left_col = rtl_stack(l_ttl, l1, l2, buff=0.14, aligned_edge=RIGHT)

        cols = rtl_row(right_col, divider, left_col, buff=0.26, aligned_edge=UP)
        condition_strip = _bottom_strip(
            "المعيار: الحساب · القانون · الموبايل",
            GOLD,
            width=10.8,
            size=38,
        )
        body = Group(scale_mob, cols, condition_strip).arrange(DOWN, buff=0.20)
        g.place_in_body(body, header_mob=hdr, gap=0.34)
        cine(
            self,
            p,
            hdr,
            [(scale_mob, "grow"), (right_col, "rise"), (left_col, "rise"), (condition_strip, "pop")],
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
    """Animated 3-pillar verdict speedometer gauge dashboard (القانون، الكلفة، القيادة)."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s122_final_verdict_no_law.jpg",
            darken=0.56,
            tint=0.48,
            blur=4,
            scrims=(("top", 0.96, 0.54), ("bottom", 0.94, 0.56)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("الحكم بالنتائج لا بالنية", accent=GOLD, title_size=62)

        g1 = speedometer_gauge(0.0, "بلا نص منشور", max_value=100.0, value_text="القانون", is_percent=False, radius=1.08, size="compact", color=CORAL, value_size=38, label_size=38)
        g2 = speedometer_gauge(0.0, "بلا ميزانية", max_value=100.0, value_text="الكلفة", is_percent=False, radius=1.08, size="compact", color=GOLD, value_size=38, label_size=38)
        g3 = speedometer_gauge(0.0, "بلا صلاحيات", max_value=100.0, value_text="القيادة", is_percent=False, radius=1.08, size="compact", color=VIOLET, value_size=38, label_size=38)

        d1 = _v_divider(height=3.0, color=C.BORDER, opacity=0.48)
        d2 = _v_divider(height=3.0, color=C.BORDER, opacity=0.48)
        row = rtl_row(g1, d1, g2, d2, g3, buff=0.20)
        g.place_in_body(row, header_mob=hdr, gap=0.46)
        cine(
            self,
            p,
            hdr,
            [(g1, "pop"), (d1, "fade"), (g2, "pop"), (d2, "fade"), (g3, "pop")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        animate_speedometer_gauge(g1, 18.0, start_value=0.0, run_time=0.55),
                        animate_speedometer_gauge(g2, 18.0, start_value=0.0, run_time=0.55),
                        animate_speedometer_gauge(g3, 18.0, start_value=0.0, run_time=0.55),
                    ],
                    0.55,
                    EASE.enter,
                ),
                (
                    [
                        animate_speedometer_gauge(g1, 0.0, start_value=18.0, run_time=0.65),
                        animate_speedometer_gauge(g2, 0.0, start_value=18.0, run_time=0.65),
                        animate_speedometer_gauge(g3, 0.0, start_value=18.0, run_time=0.65),
                    ],
                    0.65,
                    EASE.expressive,
                ),
            ],
        )


class S123Year2015(ShotScene):
    """Animated 2015–2024 historical gap bridge with live counters (2015, 11,000, 9 سنين)."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s123_year_2015_warning.jpg",
            darken=0.58,
            tint=0.44,
            blur=3,
            focus=(0.5, 0.45),
            scrims=(("top", 0.90, 0.46), ("bottom", 0.94, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("سابقة دمج العلوم", accent=CORAL, title_size=62)

        def _hist_col(num_str: str, label: str, col: str, *, max_w: float = 3.4, is_num: bool = True) -> Group:
            rule = _accent_rule(min(1.4, max_w * 0.45), col)
            pri = (
                bignum(num_str, size=54, color=col, bg=C.BG)
                if is_num
                else fit_arabic_text(num_str, max_width=max_w, size=38, color=col, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
            )
            lbl = fit_arabic_text(label, max_width=max_w, size=38, color=CREAM, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
            return rtl_stack(rule, pri, lbl, buff=0.16, aligned_edge=RIGHT)

        c1 = _hist_col(SCIENCE_MERGER_YEAR_AR, "دمج العلوم", "#FFC8D4", max_w=2.80, is_num=True)
        c2 = _hist_col(RESEARCH_AUTHORITY_STAFF_2015_AR, "موظف تحولوا", C.GOLD_LIGHT, max_w=3.50, is_num=True)
        c3 = _hist_col(SCIENCE_NO_LAW_YEARS_AR, "بلا غطاء قانوني", "#FFC8D4", max_w=3.95, is_num=False)
        d1 = _v_divider(height=2.0, color=C.BORDER, opacity=0.48)
        d2 = _v_divider(height=2.0, color=C.BORDER, opacity=0.48)
        row = rtl_row(c1, d1, c2, d2, c3, buff=0.30, aligned_edge=UP)

        gap_bar = progress_bar_rtl(
            "فجوة بلا قانون",
            1.0,
            value_text="2015 – 2024",
            color="#FFC8D4",
            width=10.8,
            height=0.28,
            label_size=38,
        )
        bridge_path = _mark_lint_ignore(Line(gap_bar.track.get_right(), gap_bar.track.get_left(), stroke_opacity=0))
        bridge_dot = _mark_lint_ignore(Dot(gap_bar.track.get_left(), radius=0.13, color=GOLD))
        bridge_dot.set_stroke(CREAM, width=3.0)
        gap_grp = Group(gap_bar, bridge_path, bridge_dot)

        body = rtl_stack(row, gap_grp, buff=0.42, aligned_edge=RIGHT)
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
                        MoveAlongPath(bridge_dot, bridge_path),
                        Indicate(c2, scale_factor=1.06, color=GOLD),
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
    RETIRED_OVERLAY_PHOTO = "pexels_744461.jpg"

    def build(self):
        p = CH11_PLATES.plate(
            "s124_end_bridge_science_story.jpg",
            darken=0.50,
            tint=0.44,
            scrims=(("top", 0.94, 0.54), ("bottom", 0.88, 0.48)),
            z_index=-10,
        )

        promise_main = fit_width(big("نختبر المعاملة من الموبايل، أمامكم", size=58, color=CREAM), 9.4)
        promise_main.to_edge(UP, buff=0.76)
        promise_main.align_to([5.69, 0, 0], RIGHT)
        clamp_safe(promise_main)

        r_txt = fit_arabic_text("اختبار عملي", max_width=3.80, size=38, color=TEAL, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        right_plaque = _icon_text_inline("phone-fill", r_txt, TEAL, buff=0.18, bg=C.BG)

        l_txt = fit_arabic_text("اشتركوا", max_width=3.40, size=38, color=GOLD, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        left_plaque = _icon_text_inline("bell-fill", l_txt, GOLD, buff=0.18, bg=C.BG)

        bridge_arrow = _mark_lint_ignore(Arrow(RIGHT * 0.55, LEFT * 0.55, buff=0, color=GOLD, stroke_width=4.5))
        plaques_row = rtl_row(right_plaque, bridge_arrow, left_plaque, buff=0.42)
        fit_width(plaques_row, HEADLINE_MAX_WIDTH)
        plaques_row.next_to(promise_main, DOWN, buff=0.52)
        plaques_row.align_to([5.69, 0, 0], RIGHT)
        clamp_safe(plaques_row)

        sep = _h_divider(width=9.2, color=TEAL, opacity=0.45)
        sep.next_to(plaques_row, DOWN, buff=0.34)
        sep.align_to([5.69, 0, 0], RIGHT)

        promise_sub_txt = fit_arabic_text(
            "بوابة أور وعراق باس خطوة بخطوة",
            max_width=9.40,
            size=38,
            color=C.TEAL_LIGHT,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        ur_logo_path = Path(__file__).resolve().parents[3] / "assets" / "products" / "ur_portal.png"
        ur_logo = ImageMobject(str(ur_logo_path))
        ur_logo.scale_to_fit_height(paired_icon_height(promise_sub_txt, min_height=0.42))
        ur_logo.lint_ignore = True
        promise_sub = Group(promise_sub_txt, ur_logo).arrange(RIGHT, buff=0.22)
        promise_sub.next_to(sep, DOWN, buff=0.24)
        promise_sub.align_to([5.69, 0, 0], RIGHT)
        clamp_safe(promise_sub)

        promise_group = Group(promise_main, Group(sep, promise_sub))
        foreground = [promise_group, right_plaque, left_plaque, bridge_arrow]
        return p, foreground

    @staticmethod
    def play_closing_bridge_beat(scene, p, foreground):
        """Clean visual beat handler for the Chapter 14 closing bridge using
        word-aligned WriteRTL on the primary promise and flat 2D HUD locking."""
        from components.arabic import pop_in, write_rtl

        promise_group, right_plaque, left_plaque, bridge_arrow = foreground
        promise_main, promise_sub = promise_group[0], promise_group[1]
        active_duration = 0.0

        word_ts = _bridge_word_timestamps(
            scene, getattr(promise_main, "source_text", "نختبر المعاملة من الموبايل، أمامكم"), 0.75
        )
        scene.play(
            write_rtl(promise_main, word_timestamps=word_ts, total_duration=0.75),
            pop_in(promise_sub, shift=UP * 0.24),
            p.animate.scale(1 / 1.03),
            run_time=0.75,
            rate_func=EASE.enter,
        )
        active_duration += 0.75

        scene.play(pop_in(right_plaque, shift=UP * 0.22), run_time=0.65, rate_func=EASE.enter)
        active_duration += 0.65

        scene.play(
            pop_in(left_plaque, shift=UP * 0.22),
            pop_in(bridge_arrow, shift=DOWN * 0.16),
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

        _lock_2d_hud(scene, p, promise_group)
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
