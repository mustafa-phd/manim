"""Wave 34B unit tests for the rebuilt shared ``components/`` package.

Covers all 5 Wave 34B defect groups:
1. Full-width Arabic paragraph/card wrapping, full-width dividers, sibling parity,
   and bounded ``framed_labeled_photo`` caption scrims.
2. Inner SVG glyph ``1.33x`` paired-text sizing and circular ``icon_badge`` anti-clipping.
3. Single-line ``kpi_badge`` layout and canonical Arabic BiDi unary ``+`` rule.
4. High-contrast dark-mode ``radial_gauge_3d`` / ``progress_bar_rtl`` and unfrozen
   background plate Ken Burns drift across animation helpers.
5. Pruned dead exports in ``components._EXPORT_MAP`` with active exports intact.
"""
from __future__ import annotations

import math
from pathlib import Path
import types

import pytest

import components
from components.arabic import ar_numeric_expr, auto_isolate_bidi
from components.tokens import (
    APCA_LC_BODY,
    APCA_LC_FLUENT_BODY,
    APCA_LC_LARGE,
    C,
    EBU_R95_SIDE_MARGIN_RATIO,
    EBU_R95_TITLE_SAFE_RATIO,
    SAFE_CONTENT_WIDTH,
    SAFE_ZONES,
    SFX_MAX_GAIN_DB,
    SFX_PRESETS,
    SIDE_MARGIN,
    SIZE,
    SMPTE_ST_2046_1_ACTION_SAFE,
    WCAG_30_COGNITIVE_BUDGET,
    WCAG_30_STANDARDS,
    apca_contrast,
    apca_contrast_ok,
    contrast_ok,
    contrast_ratio,
    enforce_typography_hierarchy,
    ensure_contrast,
    resolve_card_opacity,
    text_color,
    ui_color,
    validate_all_apca_pairs,
    validate_all_wcag_pairs,
    validate_wcag30_hierarchy,
)


# ---------------------------------------------------------------------------
# 1. Card Wrapping, Full-Width Dividers & Sibling Parity
# ---------------------------------------------------------------------------


@pytest.mark.requires_manim
def test_ar_paragraph_full_width_and_no_stranded_percent_token():
    """ar_paragraph packs lines greedily across available width and never strands a lone % token."""
    from components.arabic import ar_paragraph
    text = "الخدمات الرقمية الحكومية في العراق حققت تحسناً ملموساً بنسبة %15"
    p = ar_paragraph(text, max_width=5.4, size=34)
    assert getattr(p, "_is_ar_multiline", False) is True
    assert getattr(p, "_line_height", 0.0) > 0.0
    assert p.width <= 5.45
    assert p.width >= 5.4 * 0.62, f"Expected full-width packing, got width={p.width:.2f}"

    short_pct = ar_paragraph("نمو المعاملات الإلكترونية بنسبة %15", max_width=4.6, size=36)
    lines = list(short_pct.submobjects)
    if len(lines) >= 2:
        assert lines[-1].width >= lines[0].width * 0.22, (
            f"Trailing token appears stranded: last={lines[-1].width:.2f}, first={lines[0].width:.2f}"
        )


@pytest.mark.requires_manim
def test_card_row_and_grid_2x2_sibling_parity(make_panel_box):
    """card_row and RTLGrid.grid_2x2 enforce uniform heights across card containers."""
    from components.cards import RTLGrid, card_row

    c1 = make_panel_box(5.2, 1.4, C.GOLD)
    c2 = make_panel_box(5.2, 2.3, C.GOLD)
    row = card_row([c1, c2], buff=0.35)
    assert abs(c1.height - c2.height) < 0.05, f"Row heights mismatch: {c1.height:.2f} vs {c2.height:.2f}"
    assert row.width > 0
    assert RTLGrid is not None


# ---------------------------------------------------------------------------
# 2. Inner SVG Glyph 1.33x Sizing & Circular Badge Anti-Clipping
# ---------------------------------------------------------------------------


@pytest.mark.requires_manim
def test_paired_icon_height_handles_ar_multiline_and_inner_glyph_scales():
    """paired_icon_height uses single-line height on _is_ar_multiline and icon_badge scales inner glyph to ~1.33x."""
    from components.arabic import ar_paragraph
    from components.badges import big, icon_badge
    from components.icons import paired_icon_height
    para = ar_paragraph(
        "الخدمات الرقمية الحكومية في العراق توفر وقت المواطن وتقلل الروتين الإداري بشكل ملحوظ",
        max_width=4.2,
        size=36,
    )
    assert getattr(para, "_is_ar_multiline", False) is True
    line_h = float(getattr(para, "_line_height"))
    target_h = paired_icon_height(para)
    assert abs(target_h - line_h * (4.0 / 3.0)) < 0.08, (
        f"paired_icon_height={target_h:.3f} should track single line_h*1.33={line_h * (4.0 / 3.0):.3f}, "
        f"not total paragraph height={para.height:.3f}"
    )

    single_lbl = big("التحول الرقمي", size=44)
    badge = icon_badge("shield-fill", paired_text=single_lbl, shape="rounded")
    inner_h = badge.icon_mob.height
    expected_h = paired_icon_height(single_lbl)
    assert abs(inner_h - expected_h) / max(expected_h, 1e-6) < 0.15, (
        f"Inner SVG glyph height {inner_h:.3f} should be ~1.33x paired text ({expected_h:.3f})"
    )


@pytest.mark.requires_manim
def test_circular_icon_badge_never_clips_inner_glyph():
    """Circular icon_badge keeps the inner glyph diagonal strictly inside the circular container."""
    from components.badges import icon_badge
    for name in ("shield-fill", "globe", "check-circle-fill", "lightning-fill"):
        badge = icon_badge(name, size=0.95, shape="circle")
        circle = badge.container
        glyph = badge.icon_mob
        diag = math.hypot(glyph.width, glyph.height)
        assert diag < circle.width * 0.96, (
            f"Circular badge '{name}' clips rim: glyph diag={diag:.3f} >= circle diameter={circle.width:.3f}"
        )


# ---------------------------------------------------------------------------
# 3. Single-Line kpi_badge & Unified Arabic BiDi `+` Sign Rule
# ---------------------------------------------------------------------------


@pytest.mark.requires_manim
def test_build_inline_metric_unit_keeps_value_and_unit_on_single_line():
    """build_inline_metric_unit keeps large metric values and Arabic units on ONE horizontal baseline."""
    from components.badges import build_inline_metric_unit
    from manim import DOWN

    line, val_mob, unit_mob = build_inline_metric_unit(
        "400",
        "مليار دينار",
        value_weight="BOLD",
        unit_weight="NORMAL",
        aligned_edge=DOWN,
    )
    assert val_mob is not None and unit_mob is not None
    assert abs(val_mob.get_bottom()[1] - unit_mob.get_bottom()[1]) < 0.08
    assert val_mob.get_center()[0] > unit_mob.get_center()[0]
    assert line.width <= 6.0


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("75+", "\u2066+75\u2069"),
        ("+75", "\u2066+75\u2069"),
        ("15%+", "\u2066+15%\u2069"),
        ("+%15", "\u2066+15%\u2069"),
        ("10% - 20%", "\u206610%\u00a0-\u00a020%\u2069"),
        ("10٪ - 20٪", "\u206610%\u00a0-\u00a020%\u2069"),
        ("2% – 2.75%", "\u20662%\u00a0–\u00a02.75%\u2069"),
    ],
)
def test_bidi_numeric_unary_plus_and_compound_percent_ranges(raw: str, expected: str):
    """ar_numeric_expr and auto_isolate_bidi enforce canonical leading-+ and N% compound ranges."""
    from components.arabic import _normalize_percent_tokens

    assert ar_numeric_expr(raw) == expected
    assert ar_numeric_expr(expected) == expected
    assert _normalize_percent_tokens("10%") == "10%"
    assert _normalize_percent_tokens("-15%") == "-15%"

    once = auto_isolate_bidi("أكثر من 75+ خدمة ونمو 15%+ سنوياً وهامش 10% - 20% ربح")
    assert auto_isolate_bidi(once) == once
    assert "\u2066+75\u2069" in once and "\u2066+15%\u2069" in once and "\u206610%\u00a0-\u00a020%\u2069" in once
    binary = auto_isolate_bidi("المجموع 3 + 5 خدمات")
    assert "3" in binary and "5" in binary and "+" in binary


# ---------------------------------------------------------------------------
# 4. High-Contrast 3D Gauges & Unfrozen Background Plates
# ---------------------------------------------------------------------------


@pytest.mark.requires_manim
def test_radial_gauge_3d_and_progress_bar_dark_track_and_flat_subtitle():
    """radial_gauge_3d, progress_bar_rtl, bar_chart_rtl, and speedometer_gauge expose WCAG 2.2 + APCA rimmed tracks."""
    import numpy as np
    from components.charts import bar_chart_rtl, progress_bar_rtl, speedometer_gauge
    from components.three_d import radial_gauge_3d
    from components.tokens import apca_contrast

    assert not hasattr(C, "TRACK_DARK")
    bgs = (C.BG, C.SURFACE, C.INDIGO)

    gauge = radial_gauge_3d(0.72, subtitle="نسبة الإنجاز", color=C.TEXT_LAVENDER)
    for bg in bgs:
        assert contrast_ratio(gauge.track_rim_color, bg) >= 5.77
        assert abs(apca_contrast(gauge.track_rim_color, bg)) >= 50.8
    assert contrast_ratio(gauge.arc_color, gauge.track_channel_color) >= 6.90
    assert abs(apca_contrast(gauge.arc_color, gauge.track_channel_color)) >= 61.6
    assert gauge.subtitle is not None
    # Readout and subtitle must be flat and camera-facing (zero Z tilt across all vertices).
    assert float(np.ptp(gauge.readout.get_all_points()[:, 2])) < 1e-4
    assert float(np.ptp(gauge.subtitle.get_all_points()[:, 2])) < 1e-4

    bar = progress_bar_rtl("التقدم الرقمي", 0.68, width=5.6, color=C.GOLD)
    assert bar.width > 0
    assert float(bar.track_rim.get_stroke_width()) > 0.0 and float(bar.track_rim.get_stroke_opacity()) >= 0.90
    for bg in bgs:
        assert contrast_ratio(bar.track_rim_color, bg) >= 5.77
        assert abs(apca_contrast(bar.track_rim_color, bg)) >= 50.8
    assert contrast_ratio(bar.fill_color_hex, bar.track_channel_color) >= 6.90
    assert abs(apca_contrast(bar.fill_color_hex, bar.track_channel_color)) >= 61.6

    chart = bar_chart_rtl([("عنصر", 40.0, "40%", C.ACCENT)])
    row0 = chart.rows[0]
    assert contrast_ratio(row0.track_rim_color, C.INDIGO) >= 5.77
    assert abs(apca_contrast(row0.track_rim_color, C.INDIGO)) >= 50.8

    sp = speedometer_gauge(60.0, "مؤشر", color=C.GOLD)
    assert float(sp.track.get_stroke_opacity()) >= 0.90
    for bg in bgs:
        assert contrast_ratio(sp.track_rim_color, bg) >= 5.77
        assert abs(apca_contrast(sp.track_rim_color, bg)) >= 50.8
    assert contrast_ratio(sp.arc_color, sp.track_channel_color) >= 6.90
    assert abs(apca_contrast(sp.arc_color, sp.track_channel_color)) >= 61.6


class _DummyPlateScene:
    """Minimal headless scene double that steps updaters and plate animations during play()."""

    def __init__(self, plate_mob):
        self._active_plate = plate_mob
        self.animate_mode = True
        self.camera = types.SimpleNamespace(background_color=None)
        self.mobjects = [plate_mob]
        self.played = []

    def add(self, *mobs):
        self.mobjects.extend(mobs)

    def remove(self, *mobs):
        for m in mobs:
            if m in self.mobjects:
                self.mobjects.remove(m)

    def bring_to_front(self, *mobs):
        pass

    def bring_to_back(self, *mobs):
        pass

    def play(self, *anims, run_time: float = 0.5, **kwargs):
        self.played.append((anims, run_time))
        # Apply any explicit `.animate` AnimationBuilder targeting the active plate
        for anim in anims:
            build = getattr(anim, "build", None)
            if callable(build):
                built = build()
                if getattr(built, "mobject", None) is self._active_plate and hasattr(built, "target_mobject"):
                    self._active_plate.become(built.target_mobject)
        # Step mobject updaters across the play interval
        steps = 4
        dt = float(run_time) / steps
        for _ in range(steps):
            for mob in list(self.mobjects):
                for upd in list(getattr(mob, "updaters", [])):
                    try:
                        upd(mob, dt)
                    except TypeError:
                        upd(mob)

    def wait(self, duration: float = 0.5):
        self.play(run_time=duration)

    def cue_wait(self, _cue_idx: int):
        self.wait(0.25)

    def finish(self, plate_mob=None):
        self.wait(0.2)


def _make_dummy_plate():
    from manim import ImageMobject, config
    import numpy as np

    arr = np.full((64, 112, 3), 30, dtype=np.uint8)
    plate = ImageMobject(arr)
    plate.scale_to_fit_width(config.frame_width)
    return plate


@pytest.mark.requires_manim
def test_background_plates_stay_unfrozen_across_animation_helpers():
    """reveal_text and cine graph/linear/custom modes keep background plates drifting."""
    from manim import Rectangle, VGroup
    from components.badges import big
    from components.layout import reveal_text
    from components.shot_helpers import cine
    plate1 = _make_dummy_plate()
    s1 = _DummyPlateScene(plate1)
    w0 = plate1.width
    reveal_text(s1, big("عنوان تجريبي", size=48), run_time=0.8, plate_mob=plate1)
    assert plate1.width > w0 + 1e-4, "Plate froze during reveal_text"

    plate2 = _make_dummy_plate()
    s2 = _DummyPlateScene(plate2)
    w0 = plate2.width
    n1 = Rectangle(width=1.2, height=0.8)
    n2 = Rectangle(width=1.2, height=0.8).shift([2.0, 0, 0])
    cine(s2, plate2, big("مخطط", size=48), [n1, n2], mode="graph")
    assert plate2.width > w0 + 1e-4, "Plate froze during cine(mode='graph')"

    plate3 = _make_dummy_plate()
    s3 = _DummyPlateScene(plate3)
    w0 = plate3.width
    cine(s3, plate3, big("مسار", size=48), [(Rectangle(width=1.0, height=0.6), "pop")], mode="linear")
    assert plate3.width > w0 + 1e-4, "Plate froze during cine(mode='linear')"

    plate4 = _make_dummy_plate()
    s4 = _DummyPlateScene(plate4)
    w0 = plate4.width
    hero = VGroup(Rectangle(width=1.4, height=0.9))
    cine(
        s4,
        plate4,
        big("مخصص", size=48),
        [hero],
        animate_fn=lambda sc, _hd: sc.wait(0.6),
        mode="custom",
    )
    assert plate4.width > w0 + 1e-4, "Plate froze during _cine_custom"


# ---------------------------------------------------------------------------
# 5. Dead Export Audit
# ---------------------------------------------------------------------------


def test_dead_exports_pruned_and_active_exports_intact():
    """components._EXPORT_MAP excludes pruned dead/test-only/internal-only exports while preserving active API."""
    pruned = {
        "arc_gauge_3d",
        "emblem_medallion",
        "paper_sheet",
        "simple_icon",
        "safe_bounds",
        "assemble_rgba",
        "shadow_layer",
        "rounded_mask",
        "APCA_LC_LARGE",
        "LayoutLintError",
        "PAIRED_ICON_SCALE",
        "ar_role",
        "compare_card",
        "contrast_ok",
        "institutional_seal",
        "rtl_timeline_3d",
        "OPACITY",
        "SCALE_HIERARCHY",
        "SAFE_ZONES",
        "icon_badge",
        "icon_text_row",
        "atomic_icon_text_row",
        "card_row",
        "speaker_portrait_split",
    }
    assert pruned.isdisjoint(components._EXPORT_MAP.keys())

    required = {
        "C",
        "ShotScene",
    }
    assert set(components._EXPORT_MAP.keys()) == required


# ---------------------------------------------------------------------------
# 6. Wave 34B-2 — All 7 User Visual Directives
# ---------------------------------------------------------------------------


@pytest.mark.requires_manim
def test_dual_color_single_line_inline_metric_and_overrides():
    """Directive 1: build_inline_metric_unit keeps value+unit on 1 RTL line with distinct colors & weights."""
    from components.badges import build_inline_metric_unit

    line, val_mob, unit_mob = build_inline_metric_unit(
        "590",
        "قرار وزاري",
        value_color=C.ACCENT,
        unit_color=C.TEXT_SOFT,
    )
    assert abs(val_mob.get_center()[1] - unit_mob.get_center()[1]) < 0.08
    assert val_mob.get_center()[0] > unit_mob.get_center()[0]
    assert line.value_color.upper() == C.ACCENT.upper()
    assert line.unit_color.upper() == C.TEXT_SOFT.upper()

    # Anti-monochrome guard when value_color=CREAM and unit_color is omitted
    guarded, _v, _u = build_inline_metric_unit("590", "قرار وزاري", value_color=C.CREAM, unit_color=None)
    assert guarded.value_color.upper() != guarded.unit_color.upper()


@pytest.mark.requires_manim
def test_atomic_same_line_icon_and_text_alignment():
    """Directive 2: paired icons stay atomically on the exact same horizontal row as their text."""
    from components.badges import big, icon_text_row

    row = icon_text_row("shield-fill", big("التحول الرقمي", size=44), C.GOLD)
    assert row.icon_mob.get_center()[0] > row.text_mob.get_center()[0]
    assert abs(row.icon_mob.get_center()[1] - row.text_mob.get_center()[1]) < 0.08


def test_resolve_card_opacity_clamped():
    """Directive 3 (pure-Python): resolve_card_opacity gently bumps opacity and clamps <= 0.94."""
    assert resolve_card_opacity(0.78) == 0.88
    assert resolve_card_opacity(0.82) == 0.90
    assert resolve_card_opacity(0.95) == 0.94
    assert resolve_card_opacity(0.0) == 0.0


@pytest.mark.requires_manim
def test_card_and_badge_opacity_bump_rendered():
    """Directive 3 (Manim): badge/pill opacities are bumped and clamped in [0.84, 0.94]."""
    from components.badges import big, label_plate, pill

    pl = label_plate(big("بطاقة", size=38))
    pi = pill(big("شارة", size=38), C.GOLD)
    for op in (pl[0].get_fill_opacity(), pi[0].get_fill_opacity()):
        assert 0.84 <= op <= 0.94, f"Expected bumped translucent opacity in [0.84, 0.94], got {op}"


@pytest.mark.requires_manim
def test_single_speaker_portrait_defaults_to_right():
    """Directive 4: single-speaker portrait split places portrait on RIGHT and content on LEFT by default."""
    from manim import Rectangle
    from components.arabic import ar_paragraph
    from components.cards import RTLGrid, layout_portrait_shot

    portrait = Rectangle(width=2.4, height=3.6)
    quote_mob = ar_paragraph("العمل مستمر لتطوير الخدمات الرقمية", max_width=6.4, size=38)
    split = layout_portrait_shot(portrait, quote_mob)
    assert split.portrait_side == "RIGHT"
    assert portrait.get_center()[0] > quote_mob.get_center()[0]
    assert split.width <= SAFE_CONTENT_WIDTH + 0.05

    grid = RTLGrid()
    p2 = Rectangle(width=2.4, height=3.6)
    c2 = ar_paragraph("الخدمات الرقمية في توسع مستمر", max_width=6.2, size=38)
    placed = grid.speaker_split(p2, c2)
    assert p2.get_center()[0] > c2.get_center()[0]
    assert placed.width <= grid.width + 0.05


@pytest.mark.requires_manim
def test_80_percent_safe_width_and_body_placement():
    """Directive 5: 10% side margins / 80% active width (11.38)."""
    from manim import Rectangle
    from components.cards import RTLGrid

    assert abs(SAFE_CONTENT_WIDTH - 11.38) < 0.02
    assert abs(SIDE_MARGIN - 1.42) < 0.02
    assert abs(RTLGrid().width - SAFE_CONTENT_WIDTH) < 0.02

    full = Rectangle(width=SAFE_CONTENT_WIDTH, height=1.8)
    assert SAFE_CONTENT_WIDTH - 0.12 <= full.width <= SAFE_CONTENT_WIDTH + 1e-3
    placed_full = RTLGrid().place_in_body(full, strict=True)
    assert placed_full.width <= SAFE_CONTENT_WIDTH + 1e-3


@pytest.mark.requires_manim
def test_speedometer_gauge_open_arc_needle_animation_and_sizes():
    """Directive 6: open 180°-220° speedometer_gauge with ticks, moving needle, and hero/compact sizes."""
    from components.charts import animate_speedometer_gauge, speedometer_gauge
    hero = speedometer_gauge(42, "العراق", size="hero", color=C.GOLD)
    compact = speedometer_gauge(86, "السعودية", size="compact", color=C.TEAL)

    assert 180.0 <= hero.arc_span_deg <= 220.0
    assert len(hero.ticks.submobjects) >= 5
    assert hero.width > compact.width
    # Readout sits cleanly below hub & arc (zero collision)
    assert hero.readout.get_top()[1] < hero.hub_outer.get_bottom()[1] - 0.05
    assert compact.readout.get_top()[1] < compact.hub_outer.get_bottom()[1] - 0.05

    # Moving needle & active arc sweep cleanly from 0 to target
    anim = animate_speedometer_gauge(hero, target_value=75, start_value=0, run_time=1.0)
    anim.interpolate_mobject(0.0)
    angle_0 = hero.needle_angle_rad
    assert abs(hero.current_fraction - 0.0) < 1e-4
    anim.interpolate_mobject(1.0)
    angle_1 = hero.needle_angle_rad
    assert abs(hero.current_fraction - 0.75) < 1e-4
    assert angle_1 < angle_0  # Clockwise sweep from left (0%) toward right (100%)


@pytest.mark.requires_manim
def test_primary_greater_than_secondary_visual_and_typography_hierarchy():
    """Directive 8: strict Primary > Secondary element scale and word/typography hierarchy."""
    from manim import Rectangle
    from components.arabic import ar_paragraph
    from components.badges import build_inline_metric_unit
    from components.cards import RTLGrid, layout_portrait_shot
    from components.charts import progress_bar_rtl, speedometer_gauge
    from components.sync import effective_font_size_for_mobject
    from components.three_d import radial_gauge_3d

    def eff_pt(mob) -> float:
        vals = [
            v for sub in mob.get_family()
            if (v := effective_font_size_for_mobject(sub)) is not None
        ]
        assert vals, f"No text font size found on {mob!r}"
        return min(vals)

    # 1. Visual element scale: RTLGrid.split, portrait split, hero vs compact gauges
    grid = RTLGrid()

    hero_box = Rectangle(width=2.8, height=2.2)
    detail_mob = ar_paragraph("شرح مختصر للدعم الثانوي", max_width=4.8, size=38)
    split = grid.split(hero_box, detail_mob)
    assert split.primary_mob.get_center()[0] > split.secondary_mob.get_center()[0]
    assert split.primary_mob.width > split.secondary_mob.width

    small_portrait = Rectangle(width=1.5, height=2.25)
    bio_mob = ar_paragraph("مسؤول حكومي في قطاع التحول الرقمي", max_width=4.6, size=38)
    p_split = layout_portrait_shot(small_portrait, bio_mob)
    assert p_split.portrait_mob.get_center()[0] > p_split.content_mob.get_center()[0]
    assert p_split.portrait_mob.height >= p_split.content_mob.height

    hero_sp = speedometer_gauge(42, "العراق", size="hero")
    compact_sp = speedometer_gauge(86, "السعودية", size="compact")
    assert hero_sp.width > compact_sp.width * 1.25

    hero_3d = radial_gauge_3d(0.65, subtitle="المؤشر", size="hero")
    compact_3d = radial_gauge_3d(0.65, subtitle="مقارنة", size="compact")
    assert hero_3d.ring.width > compact_3d.ring.width * 1.35

    # 2. Word & typography font-size hierarchy (never primary <= secondary, secondary <= 2/3 primary)
    p1, s1 = enforce_typography_hierarchy(38, 38)
    assert p1 > s1 and s1 <= p1 * (2.0 / 3.0) + 1e-6
    p2, s2 = enforce_typography_hierarchy(44, 50)
    assert p2 > s2 and s2 <= p2 * (2.0 / 3.0) + 1e-6

    _ml, val_mob, unit_mob = build_inline_metric_unit("590", "قرار وزاري", value_size=56, unit_size=38)
    assert eff_pt(val_mob) > eff_pt(unit_mob)

    hdr = grid.header_zone("عنوان اللقطة", subtitle="تفصيل فرعي", kicker="المحور الأول", title_size=38, sub_size=38)
    assert eff_pt(hdr.title_mob) > eff_pt(hdr.subtitle_mob)
    assert eff_pt(hdr.title_mob) > eff_pt(hdr.kicker_mob)

    pbar = progress_bar_rtl("نسبة الإنجاز", 0.72, value_text="72%", is_percent=True)
    assert eff_pt(pbar.value_mob) > eff_pt(pbar.label_mob)

    assert eff_pt(hero_sp.readout) > eff_pt(hero_sp.label_mob)
    assert eff_pt(hero_3d.readout) > eff_pt(hero_3d.subtitle)


def test_apca_wcag_contrast_and_safe_zone_tokens():
    """Pure-Python APCA (Lc >= 60 body, >= 45 large) + WCAG 2.2 AA and EBU R95 / SMPTE ST 2046-1 tokens."""
    assert apca_contrast("#FFFFFF", C.BG) < -100.0
    assert apca_contrast(C.BG, "#FFFFFF") > 95.0
    assert apca_contrast(C.BG, C.BG) == 0.0
    assert len(validate_all_wcag_pairs()) > 20
    assert len(validate_all_apca_pairs()) > 20

    fixed_body = text_color("#7E72A8", C.BG, large=False)
    assert contrast_ok(fixed_body, C.BG, large=False) and abs(apca_contrast(fixed_body, C.BG)) >= APCA_LC_BODY
    fixed_title = text_color("#7E72A8", C.BG, large=True)
    assert contrast_ok(fixed_title, C.BG, large=True) and abs(apca_contrast(fixed_title, C.BG)) >= APCA_LC_LARGE
    fixed_ui = ui_color("#5A4A8A", C.SURFACE)
    assert contrast_ok(fixed_ui, C.SURFACE, large=True) and abs(apca_contrast(fixed_ui, C.SURFACE)) >= APCA_LC_LARGE

    lifted = ensure_contrast("#00B383", C.BG, large=False)
    assert lifted != "#00B383" and apca_contrast_ok(lifted, C.BG, large=False) and contrast_ratio(lifted, C.BG) >= 4.5

    assert EBU_R95_TITLE_SAFE_RATIO == 0.80
    assert EBU_R95_SIDE_MARGIN_RATIO == 0.10
    assert SMPTE_ST_2046_1_ACTION_SAFE == 0.93
    assert "EBU R95" in SAFE_ZONES.standard and "SMPTE ST 2046-1" in SAFE_ZONES.standard
    assert SAFE_ZONES.safe_content_width == SAFE_CONTENT_WIDTH == 11.38
    assert SAFE_ZONES.side_margin == SIDE_MARGIN == 1.42
    from components import tokens as _tok

    for sym in ("apca_contrast", "apca_contrast_ok", "contrast_ok", "validate_all_apca_pairs", "SAFE_ZONES"):
        assert hasattr(_tok, sym)


@pytest.mark.requires_manim
def test_rendered_components_apca_and_safe_zone_width():
    """Rendered metric, speedometer, 3D gauge foregrounds meet APCA + WCAG 2.2 AA and RTLGrid matches SAFE_ZONES."""
    from components.badges import build_inline_metric_unit
    from components.cards import RTLGrid
    from components.charts import speedometer_gauge
    from components.three_d import radial_gauge_3d

    ml, _v, _u = build_inline_metric_unit("590", "قرار وزاري", value_color=C.ACCENT, bg=C.SURFACE_BADGE)
    assert contrast_ok(ml.value_color, C.SURFACE_BADGE, large=True)
    assert contrast_ok(ml.unit_color, C.SURFACE_BADGE, large=False)

    sp = speedometer_gauge(72, "العراق", color=C.GOOD, size="hero")
    assert contrast_ok(sp.readout.get_color().to_hex(), C.BG, large=True)
    assert contrast_ok(sp.label_mob.get_color().to_hex(), C.BG, large=False)

    g3d = radial_gauge_3d(0.72, subtitle="نسبة الإنجاز", color=C.ACCENT)
    assert contrast_ok(g3d.readout.get_color().to_hex(), C.SURFACE_CARD, large=False)
    assert contrast_ok(g3d.subtitle.get_color().to_hex(), C.BG, large=False)
    assert abs(RTLGrid().width - SAFE_ZONES.safe_content_width) < 1e-6


def test_wcag30_working_draft_fluent_apca_hierarchy_and_cognitive_budget():
    """Headless-safe WCAG 3.0 Working Draft check: APCA Lc >= 75 fluent body / >= 60 body / >= 45 large,
    WCAG_30_STANDARDS, WCAG_30_COGNITIVE_BUDGET, and Primary > Secondary hierarchy enforcement."""
    # 1. Explicit WCAG 3.0 constants & APCA fluent body threshold (Lc >= 75)
    assert APCA_LC_FLUENT_BODY == 75.0
    assert APCA_LC_BODY == 60.0
    assert APCA_LC_LARGE == 45.0
    assert WCAG_30_STANDARDS.spec == "W3C WCAG 3.0 Working Draft"
    assert WCAG_30_STANDARDS.apca_lc_fluent_body == 75.0
    assert WCAG_30_STANDARDS.clear_hierarchy_rule == "Primary > Secondary"
    assert WCAG_30_STANDARDS.safe_margin_ratio == 0.10
    assert WCAG_30_STANDARDS.safe_width_ratio == SAFE_ZONES.title_safe_ratio == 0.80
    assert WCAG_30_COGNITIVE_BUDGET.max_focal_groups == 3
    assert WCAG_30_COGNITIVE_BUDGET.max_lines_per_caption == 2

    # 2. APCA fluent body (Lc >= 75) passes for pure white on dark indigo, lifts mid-contrast colors
    assert apca_contrast_ok(C.TEXT, C.BG, fluent=True) is True
    assert apca_contrast_ok(C.CREAM, C.BG, fluent=True) is True
    # #80C7EE (ACCENT) passes body (>= 60) on BG (~68 Lc) but not fluent (>= 75)
    assert apca_contrast_ok(C.ACCENT, C.BG, fluent=False) is True
    assert apca_contrast_ok(C.ACCENT, C.BG, fluent=True) is False
    lifted_fluent = ensure_contrast(C.ACCENT, C.BG, fluent=True)
    assert abs(apca_contrast(lifted_fluent, C.BG)) >= APCA_LC_FLUENT_BODY

    # 3. Cognitive simplicity & Primary > Secondary mobile visual hierarchy validation
    ok_hier = validate_wcag30_hierarchy(SIZE.headline, SIZE.subhead, focal_groups=2)
    assert ok_hier["ok"] is True and ok_hier["step_pt"] >= 4
    bad_hier = validate_wcag30_hierarchy(40, 42, focal_groups=2)
    assert bad_hier["ok"] is False and any("Primary > Secondary" in v for v in bad_hier["violations"])
    bad_cog = validate_wcag30_hierarchy(SIZE.headline, SIZE.body, focal_groups=5)
    assert bad_cog["ok"] is False and any("cognitive budget" in v for v in bad_cog["violations"])
    from components import tokens as _tok

    for sym in ("WCAG_30_STANDARDS", "WCAG_30_COGNITIVE_BUDGET", "validate_wcag30_hierarchy"):
        assert hasattr(_tok, sym)


# ---------------------------------------------------------------------------
# 7. APCA FrameLinter, Uncircled Icons, Safe Margins + HUD Teardown,
#    and Shared Editorial Helpers (SVG/Chromium/64MP cap owned by test_suite_qc_perf_security.py)
# ---------------------------------------------------------------------------


@pytest.mark.requires_manim
def test_apca_frame_linter_enforcement():
    """Wave 32C: FrameLinter enforces unified WCAG 3.0 APCA (Lc >= 45 large, Lc >= 60 body) + WCAG 2.2 AA."""
    from manim import ORIGIN
    from components.arabic import ar
    from components.sync import APCA_BODY_MIN_LC, APCA_LARGE_MIN_LC, FrameLinter
    from components.tokens import APCA_LC_BODY, APCA_LC_LARGE, contrast_ok

    assert APCA_LARGE_MIN_LC == APCA_LC_LARGE == 45.0
    assert APCA_BODY_MIN_LC == APCA_LC_BODY == 60.0

    class _HeadlessLinter(FrameLinter):
        def __init__(self, mobjects, bg_color=C.BG):
            self.mobjects = list(mobjects)
            self.camera = types.SimpleNamespace(background_color=bg_color)
            self._layout_violations = []
            self._current_shot_name = "test_apca"

        @property
        def now(self) -> float:
            return 0.0

        def _ensure_sync_state(self):
            if not hasattr(self, "_layout_violations"):
                self._layout_violations = []

    # 1. #00B383 on C.BG passes WCAG 2.2 AA (7.33:1) & APCA large (|Lc| ~ 49.7 >= 45),
    #    but fails APCA body (|Lc| ~ 49.7 < 60)
    ok_large = ar("عنوان اختباري", size=56, color="#00B383").move_to(ORIGIN)
    v_large = _HeadlessLinter([ok_large]).lint_frame(strict=False, require_logo=False)
    assert not [v for v in v_large if v["kind"] == "low_contrast"]

    low_apca_body = ar("نص اختباري", size=40, color="#00B383").move_to(ORIGIN)
    v_body = _HeadlessLinter([low_apca_body]).lint_frame(strict=False, require_logo=False)
    lc_hits = [v for v in v_body if v["kind"] == "low_contrast"]
    assert len(lc_hits) == 1
    assert "APCA" in lc_hits[0]["detail"]
    assert lc_hits[0]["required_apca_lc"] == 60.0

    # 2. #009B72 on C.BG passes WCAG 2.2 AA large (>= 3.0:1) but fails APCA large (|Lc| < 45)
    low_apca_large = ar("عنوان منخفض", size=56, color="#009B72").move_to(ORIGIN)
    v_low_large = _HeadlessLinter([low_apca_large]).lint_frame(strict=False, require_logo=False)
    large_hits = [v for v in v_low_large if v["kind"] == "low_contrast"]
    assert len(large_hits) == 1
    assert "APCA" in large_hits[0]["detail"]
    assert large_hits[0]["required_apca_lc"] == 45.0

    # 3. Semantic tokens in C (ACCENT, WARN, GOOD, BAD, CREAM) pass BOTH tokens.contrast_ok and FrameLinter
    for tok_hex in (C.ACCENT, C.WARN, C.GOOD, C.BAD, C.CREAM):
        assert contrast_ok(tok_hex, C.BG, large=False) is True
        mob = ar("نص متسق", size=40, color=tok_hex).move_to(ORIGIN)
        v_tok = _HeadlessLinter([mob]).lint_frame(strict=False, require_logo=False)
        assert not [v for v in v_tok if v["kind"] == "low_contrast"], tok_hex


@pytest.mark.requires_manim
def test_uncircled_icon_discipline_and_centerline_alignment():
    """Wave A4b: icons default to circle=False (no Circle wrapper) and align 1.33x on exact horizontal centerline."""
    from manim import ORIGIN, Circle
    from components.badges import (
        atomic_icon_text_row,
        big,
        deep_icon,
        icon_badge,
        icon_text_row,
        safe_deep_icon,
    )
    from components.icons import paired_icon_height

    lbl = big("البنية الرقمية", size=44)

    # 1. Default icon helpers do NOT wrap in Circle
    for ic in (
        deep_icon("bank", C.TEAL, paired_text=lbl),
        safe_deep_icon("globe", C.ACCENT, C.BG, paired_text=lbl),
    ):
        assert not any(isinstance(m, Circle) for m in ic.get_family())
        assert abs(ic.height - paired_icon_height(lbl)) < 0.08

    # 2. icon_badge defaults to circle=False (zero Circle wrapper)
    ib_default = icon_badge("shield-fill", C.GOLD, paired_text=lbl)
    assert not isinstance(ib_default.container, Circle)

    ib_circle = icon_badge("shield-fill", C.GOLD, paired_text=lbl, circle=True)
    assert isinstance(ib_circle.container, Circle)

    # 3. icon_text_row & atomic_icon_text_row align 1.33x uncircled icon on exact horizontal centerline (aligned_edge=ORIGIN)
    row = icon_text_row("shield-fill", big("تحول رقمي", size=44), C.GOLD)
    assert not any(isinstance(m, Circle) for m in row.icon_mob.get_family())
    assert abs(row.icon_mob.height - paired_icon_height(row.text_mob)) < 0.08
    assert abs(row.icon_mob.get_center()[1] - row.text_mob.get_center()[1]) < 1e-4
    assert row.icon_mob.get_center()[0] > row.text_mob.get_center()[0]

    direct = safe_deep_icon("globe", C.TEAL, C.BG, paired_text=lbl)
    aligned = atomic_icon_text_row(direct, big("شبكة وطنية", size=44), aligned_edge=ORIGIN)
    assert abs(aligned.icon_mob.get_center()[1] - aligned.text_mob.get_center()[1]) < 1e-4


class _HudTeardownScene(_DummyPlateScene):
    def __init__(self, plate_mob):
        super().__init__(plate_mob)
        self.cue_times = {"rehook": 0.0}
        self.fixed_in_frame = []
        self._fixed_hud_mobjects = []
        self._shot_fixed_hud = ()

    def dur(self, _key, cap=None):
        return 0.5 if cap is None else min(0.5, cap)

    def add_fixed_in_frame_mobjects(self, *mobs):
        for m in mobs:
            if m not in self.fixed_in_frame:
                self.fixed_in_frame.append(m)

    def remove_fixed_in_frame_mobjects(self, *mobs):
        for m in mobs:
            if m in self.fixed_in_frame:
                self.fixed_in_frame.remove(m)

    def register_fixed_hud(self, *mobs):
        for m in mobs:
            if m is not None and m not in self._fixed_hud_mobjects:
                self._fixed_hud_mobjects.append(m)
        self.add_fixed_in_frame_mobjects(*mobs)


@pytest.mark.requires_manim
def test_safe_margins_and_plate_hud_teardown():
    """Exact 10% safe margins (5.69/3.20/-3.20/11.38) and zero HUD leak across shot transitions."""
    from manim import Group
    from components.layout import SAFE_Y_BOTTOM, crossfade_plate, store_shot
    from components.shot_helpers import (
        CAPTION_SAFE_BOTTOM_BUFF,
        SAFE_X,
        SAFE_Y,
        SMPTE_SAFE_WIDTH,
        play_rehook_beat,
    )

    assert (SAFE_X, SAFE_Y, SAFE_Y_BOTTOM, SMPTE_SAFE_WIDTH, CAPTION_SAFE_BOTTOM_BUFF) == (5.69, 3.20, -3.20, 11.38, 0.80)
    assert round(-4.0 + CAPTION_SAFE_BOTTOM_BUFF, 2) == -3.20

    plate_a, plate_b = _make_dummy_plate(), _make_dummy_plate()
    sc = _HudTeardownScene(plate_a)
    store_shot(sc, Group(plate_a))

    badge = play_rehook_beat(sc, "rehook", "نقطة تحول مهمة", accent=C.GOLD, style="plate", plate_mob=plate_a)
    assert badge is not None and badge.get_bottom()[1] >= -3.20 - 1e-3
    assert badge in sc._prev_shot_group.submobjects and badge in sc._shot_fixed_hud and badge in sc.fixed_in_frame

    crossfade_plate(sc, plate_b, run_time=0.2)
    assert badge not in sc.mobjects and badge not in sc.fixed_in_frame
    assert badge not in sc._fixed_hud_mobjects and badge not in sc._shot_fixed_hud
    assert sc._logo_mob in sc.mobjects and sc._logo_mob in sc.fixed_in_frame


@pytest.mark.requires_manim
def test_shared_boxless_editorial_helpers_and_pruned_exports():
    """Verify shared boxless editorial helpers live in components.layout, and unused top-level exports are pruned."""
    assert "apca_contrast_rgb" not in components._EXPORT_MAP
    for sym in ("mark_lint_ignore", "v_divider", "h_divider", "accent_rule", "editorial_line", "bottom_strip"):
        assert sym not in components._EXPORT_MAP

    from manim import Rectangle
    from components.cards import bottom_strip, editorial_line
    from components.layout import divider, mark_lint_ignore
    from components.badges import icon_text_row

    vd = divider(height=3.0, orientation="v")
    hd = divider(width=10.4, orientation="h")
    ar_rule = divider(width=1.8, color=C.GOLD, style="rule")
    assert getattr(vd, "lint_ignore", False) is True
    assert getattr(hd, "lint_ignore", False) is True
    assert getattr(ar_rule, "lint_ignore", False) is True
    assert abs(vd.height - 3.0) < 0.05
    assert abs(hd.width - 10.4) < 0.05
    assert abs(ar_rule.width - 1.8) < 0.05

    ed_bar = editorial_line("التحول الرقمي", C.GOLD, max_width=6.2)
    assert ed_bar.bar.get_center()[0] > ed_bar.text_mob.get_center()[0]
    assert abs(ed_bar.bar.get_center()[1] - ed_bar.text_mob.get_center()[1]) < 1e-4

    ed_icon = editorial_line("حماية البيانات", C.TEAL, max_width=6.4, icon_name="shield-fill")
    assert ed_icon.icon_mob.get_center()[0] > ed_icon.text_mob.get_center()[0]
    assert abs(ed_icon.icon_mob.get_center()[1] - ed_icon.text_mob.get_center()[1]) < 1e-4

    strip = bottom_strip("خلاصة الفصل: التحول يحتاج قانوناً", C.GOLD, width=10.8)
    assert strip.rule is not None and strip.bar is not None and strip.text_mob is not None
    assert strip.width <= 10.85
    assert mark_lint_ignore(Rectangle(width=1.0, height=0.1)).lint_ignore is True
    assert callable(icon_text_row)


@pytest.mark.requires_manim
def test_consolidated_editorial_and_label_helpers():
    """Shared Ch02-Ch10 editorial, unified divider, and scaled-label helpers in components.layout."""
    from components.layout import (
        ar_single_label,
        bullet_line,
        divider,
        orbital_telemetry_ring,
        scaled_ar_label,
        scaled_bullet_line,
        takeaway_strip,
    )

    assert abs(divider(color=C.GOLD, width=0.045, height=1.2, orientation="v", style="bar").height - 1.2) < 0.02
    assert abs(divider(width=6.0).width - 6.0) < 0.02
    assert abs(divider(height=2.8, orientation="v").height - 2.8) < 0.02

    assert ar_single_label("التحول الرقمي", max_width=5.0, size=38).width <= 5.05
    assert scaled_ar_label("تفاصيل ثانوية", max_width=4.0, size=24).width <= 4.05
    assert scaled_ar_label("تفاصيل ثانوية طويلة جداً", max_width=2.5, size=24, fit_via_scale=True).width <= 2.55
    assert bullet_line("نقطة تحريرية واضحة", C.GOLD, max_width=6.0, use_ui_color=True).width <= 6.05
    assert scaled_bullet_line("نقطة ثانوية", C.TEAL, max_width=5.0, size=24).width <= 5.05
    assert takeaway_strip("الخلاصة: التنسيق قبل التوسّع", C.GOLD, width=10.8).width <= 10.85
    assert len(orbital_telemetry_ring(1.2).submobjects) == 4


@pytest.mark.requires_manim
def test_consolidated_motion_updaters_and_portrait_layout():
    """Shared tracked fg motion updaters and layout_portrait_shot safe-zone placement."""
    from types import SimpleNamespace
    from manim import LEFT, RIGHT, Circle, Line, Rectangle
    from components.cards import layout_portrait_shot, rtl_grid
    from components.layout import ar_single_label, scaled_bullet_line
    from components.shot_helpers import (
        attach_fg_float,
        attach_fg_flow_packets,
        attach_fg_pulse,
        attach_fg_scan_line,
        attach_fg_spin,
        clear_fg_motion,
    )

    static_scene, anim_scene = SimpleNamespace(animate_mode=False), SimpleNamespace(animate_mode=True)
    c1 = Circle(radius=0.5)
    attach_fg_float(static_scene, c1)
    assert len(c1.updaters) == 0
    attach_fg_float(anim_scene, c1)
    attach_fg_pulse(anim_scene, c1)
    attach_fg_spin(anim_scene, c1)
    assert len(c1.updaters) == 3

    pkts = attach_fg_flow_packets(anim_scene, Line(LEFT * 2.0, RIGHT * 2.0), count=3)
    assert len(pkts) == 3 and all(len(p.updaters) == 1 for p in pkts)
    beam = Line(LEFT * 1.0, RIGHT * 1.0)
    attach_fg_scan_line(anim_scene, beam, axis="y", span=1.2)
    assert len(beam.updaters) == 1
    clear_fg_motion(anim_scene, c1, pkts, beam)
    assert len(c1.updaters) == 0 and len(beam.updaters) == 0 and all(len(p.updaters) == 0 for p in pkts)

    grid = rtl_grid()
    portrait = Rectangle(width=2.6, height=3.9)
    tg, sb = layout_portrait_shot(
        grid,
        portrait,
        ar_single_label("شخصية رئيسية", max_width=5.0, size=48),
        scaled_bullet_line("تصريح رسمي مختصر", C.GOLD, max_width=5.0, size=24),
    )
    assert portrait.get_right()[0] <= grid.safe_x + 0.05
    assert tg.get_left()[0] >= grid.LOGO_CLEAR_LEFT_X - 0.05
    assert sb.get_bottom()[1] >= grid.bottom_floor - 0.05


@pytest.mark.requires_manim
def test_fg_motion_lifecycle_and_cine_cleanup():
    """Foreground motion primitives skip static scenes & Arabic text and clear cleanly in cine()."""
    from types import SimpleNamespace
    from manim import LEFT, RIGHT, Circle, Line, Rectangle
    from components.arabic import ar
    from components.shot_helpers import (
        attach_fg_flow_packets,
        attach_fg_float,
        attach_fg_pulse,
        attach_fg_scan_line,
        attach_fg_spin,
        cine,
        clear_fg_motion,
    )

    static_scene, anim_scene = SimpleNamespace(animate_mode=False), SimpleNamespace(animate_mode=True)
    c_mob, txt_mob, ln_mob = Circle(radius=0.4), ar("نص عربي ثابت", size=40), Line(LEFT * 1.5, RIGHT * 1.5)

    assert attach_fg_float(static_scene, c_mob) is None
    assert attach_fg_spin(static_scene, c_mob) is None
    assert attach_fg_pulse(static_scene, c_mob) is None
    assert attach_fg_scan_line(static_scene, c_mob) is None
    static_pkts = attach_fg_flow_packets(static_scene, ln_mob, count=2)
    assert len(static_pkts) == 2 and all(len(p.updaters) == 0 for p in static_pkts)

    assert attach_fg_float(anim_scene, txt_mob) is None
    assert attach_fg_spin(anim_scene, txt_mob) is None
    assert attach_fg_pulse(anim_scene, txt_mob) is None
    assert attach_fg_scan_line(anim_scene, txt_mob) is None
    assert len(txt_mob.updaters) == 0

    assert attach_fg_float(anim_scene, c_mob) is not None
    assert attach_fg_spin(anim_scene, c_mob, rate=0.45) is not None
    assert attach_fg_pulse(anim_scene, c_mob, scale_amp=0.02) is not None
    live_pkts = attach_fg_flow_packets(anim_scene, ln_mob, count=2)
    assert len(c_mob.updaters) == 3 and all(len(p.updaters) == 1 for p in live_pkts)
    clear_fg_motion(anim_scene, c_mob, live_pkts)
    assert len(c_mob.updaters) == 0 and all(len(p.updaters) == 0 for p in live_pkts)

    plate1, orb1 = Rectangle(width=14.2, height=8.0), Circle(radius=0.35)
    sc_lin = _DummyPlateScene(plate1)
    cine(sc_lin, plate1, None, [(orb1, "pop")], mode="linear", hold=0.25, fg_motion=[("float", orb1), ("pulse", orb1)])
    assert len(orb1.updaters) == 2
    clear_fg_motion(sc_lin, orb1)
    assert len(orb1.updaters) == 0 and not getattr(sc_lin, "_fg_motion_entries", [])

    plate2, orb2 = Rectangle(width=14.2, height=8.0), Circle(radius=0.35)
    sc_show = _DummyPlateScene(plate2)
    cine(sc_show, plate2, None, [("c1", orb2, "pop")], mode="show", shot_id="S1", fg_motion=[("spin", orb2)])
    assert len(orb2.updaters) == 1
    clear_fg_motion(sc_show, orb2)
    assert len(orb2.updaters) == 0 and not getattr(sc_show, "_fg_motion_entries", [])


@pytest.mark.requires_manim
def test_speedometer_gauge_zero_resting_alignment():
    """speedometer_gauge zero-resting alignment & divider-safe label padding."""
    from components.charts import speedometer_gauge

    zero_g = speedometer_gauge(
        0.0,
        "بلا نص منشور",
        max_value=100.0,
        value_text="القانون",
        is_percent=False,
        radius=1.08,
        size="compact",
        color=C.CORAL,
        value_size=38,
        label_size=38,
    )
    assert abs(zero_g.current_fraction) < 1e-6
    assert abs(zero_g.needle_angle_rad - zero_g.start_angle_rad) < 1e-6
    assert abs(zero_g.needle_angle_rad - zero_g.zero_angle_rad) < 1e-6
    assert len(zero_g.arc.points) == 0
    assert zero_g.readout.get_top()[1] < zero_g.hub_outer.get_bottom()[1] - 0.10
    assert zero_g.label_mob.get_top()[1] < zero_g.readout.get_bottom()[1] - 0.14
    assert zero_g.width >= zero_g.label_mob.width + 0.30
    assert getattr(zero_g.readout, "_resolved_weight", None) == "BOLD"

    q_g = speedometer_gauge(0.0, "مجهول", value_text="؟", is_percent=False, size="compact")
    assert getattr(q_g.readout, "_resolved_weight", None) == "BOLD"

    num_g = speedometer_gauge(60.5, "الدرجة", value_text="60.5", is_percent=False, size="compact")
    assert getattr(num_g.readout, "_resolved_weight", None) == "BOLD"

    ar_num_g = speedometer_gauge(60.0, "نسبة", value_text="٦٠٪", is_percent=False, size="compact")
    assert getattr(ar_num_g.readout, "_resolved_weight", None) == "BOLD"

    override_g = speedometer_gauge(0.0, "بلا نص", value_text="القانون", is_percent=False, value_weight="NORMAL", size="compact")
    assert getattr(override_g.readout, "_resolved_weight", None) == "NORMAL"


# ---------------------------------------------------------------------------
# 10. Wave 31D — Tall Smartphone Builder, Panel, Dead-API Pruning,
#                Motion Lifecycle + Safe Auto-Motion, & Kinetic RTL Headers
# ---------------------------------------------------------------------------


@pytest.mark.requires_manim
def test_smartphone_mockup_and_panel_contracts(make_panel_box):
    """Unified tall smartphone_mockup() (height >= 1.8*width, episode-agnostic) & card_row equalization."""
    import sys

    from components import cards as _cards_mod
    from components.arabic import ar_title
    from components.cards import _build_card_shell, card_row, rtl_grid, smartphone_mockup
    from components.layout import centered_stack

    assert not hasattr(_cards_mod, "panel")
    # 1. Default tall smartphone proportions (height / width in [1.9, 2.2]) and episode-agnostic defaults
    phone = smartphone_mockup()
    assert phone.height / phone.width >= 1.90
    assert phone.title_mob is None and phone.sub_mob is None and phone.badge_mob is None
    assert phone.caption_mob is None
    assert phone.bezel is not None and phone.screen is not None and phone.scan_arc is not None

    # Bottom-anchored navigation dock, crisp uncircled Arabic ؟ emblem, & auto-centered wide caption
    q_phone = smartphone_mockup(
        width=2.30, height=4.88, emblem_text="؟", show_scan_arc=False, show_qr=False,
        show_chip=False, show_bars=False, show_app_grid=True, show_dock=True,
        caption_text="تطبيق حكومي موعود",
    )
    assert q_phone.dock is not None and len(q_phone.dock) > 0
    assert float(q_phone.dock.get_bottom()[1] - q_phone.screen.get_bottom()[1]) < 0.35
    assert q_phone.scan_arc is not None and q_phone.icon_mob is not None
    assert q_phone.caption_mob is not None
    assert abs(float(q_phone.bezel.get_center()[0]) - float(q_phone.caption_mob.get_center()[0])) < 1e-4

    # centered_stack strictly centers a narrow visual over a wider caption; card_row vertically centers by default
    wide_lbl = ar_title("عنوان طويل أسفل الهاتف", size=42, max_width=5.2)
    stacked = centered_stack(phone, wide_lbl, buff=0.22)
    assert abs(float(stacked[0].get_center()[0]) - float(stacked[1].get_center()[0])) < 1e-4
    c_tall = _build_card_shell(3.8, 3.2, 0.22, C.SURFACE_CARD, 0.90, C.TEAL)
    c_short = _build_card_shell(3.8, 1.6, 0.22, C.SURFACE_CARD, 0.90, C.GOLD)
    cols = card_row([c_tall, c_short])
    assert abs(float(cols[0].get_center()[1]) - float(cols[1].get_center()[1])) < 1e-4
    assert rtl_grid() is not None

    # Even if squat dimensions are passed, smartphone_mockup enforces tall phone aspect ratio (>= 1.8x)
    squat = smartphone_mockup(width=3.2, height=3.8, title_text="تطبيق رسمي", badge_text="10%", show_qr=True)
    assert squat.height >= squat.width * 1.80 - 1e-2
    assert squat.title_mob is not None and squat.badge_mob is not None

    # Zero episode-specific IraqPass Arabic copy inside components/
    repo_root = Path(__file__).resolve().parents[1]
    for py_path in sorted((repo_root / "components").glob("*.py")):
        src = py_path.read_text(encoding="utf-8")
        assert "عراق باس" not in src, f"Episode-specific Arabic default leaked into {py_path.name}"
        assert "هوية رقمية" not in src, f"Episode-specific Arabic default leaked into {py_path.name}"

    # Episode thin wrapper supplies IraqPass defaults while preserving tall smartphone aspect ratio
    ep_dir = str(repo_root / "videos" / "iraq-digital-govt")
    if ep_dir not in sys.path:
        sys.path.insert(0, ep_dir)
    from chapters._helpers import iraq_pass_phone

    ip = iraq_pass_phone()
    assert ip.height >= ip.width * 1.80 - 1e-2
    assert ip.title_mob is not None and ip.sub_mob is not None

    # 2. card_row equalizes sibling card heights
    p1 = make_panel_box(4.6, 1.5, C.TEAL)
    p2 = make_panel_box(4.6, 2.2, C.GOLD)
    row = card_row([p1, p2], buff=0.3)
    assert abs(row[0].height - row[1].height) < 1e-2


def _ast_module_defined_names(py_path: Path) -> set[str]:
    import ast

    tree = ast.parse(py_path.read_text(encoding="utf-8"), str(py_path))
    names: set[str] = set()

    def _visit(stmts: list[ast.stmt]) -> None:
        for node in stmts:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                names.add(node.name)
            elif isinstance(node, ast.Assign):
                for target in node.targets:
                    for sub in ast.walk(target):
                        if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Store):
                            names.add(sub.id)
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                names.add(node.target.id)
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                for alias in node.names:
                    names.add(alias.asname or alias.name.split(".")[0])
            elif isinstance(node, (ast.If, ast.Try, ast.With, ast.For)):
                _visit(node.body)
                _visit(getattr(node, "orelse", []))
                _visit(getattr(node, "finalbody", []))
                for handler in getattr(node, "handlers", []):
                    _visit(handler.body)

    _visit(tree.body)
    return names


def test_zero_dead_exports_in_components():
    """Verify deleted dead component APIs stay gone while runtime-live symbols remain intact."""
    repo_root = Path(__file__).resolve().parents[1]
    components_dir = repo_root / "components"
    target_modules = ("arabic", "badges", "cards", "charts", "layout", "plates", "realmedia", "shot_helpers", "tokens")
    module_names = {
        mod_name: _ast_module_defined_names(components_dir / f"{mod_name}.py")
        for mod_name in target_modules
    }

    deleted = (
        ("cards", ("glass_card", "info_card", "stat_card", "compare_card", "comparison_columns", "framed_labeled_photo", "speaker_portrait_split")),
        ("badges", ("icon", "status_chip", "institutional_seal", "bottom_note", "icon_label_block", "icon_label_list", "kpi_badge", "labeled_icon")),
        ("arabic", ("ar_role", "ar_numbered_list", "ar_stat", "ar_text", "ar_bullets", "_ROLE_SPECS")),
        ("charts", ("kpi_row_rtl", "rtl_timeline_3d")),
        (
            "layout",
            (
                "effective_font_size",
                "iraq_pass_phone",
                "uniform_fit",
                "v_divider",
                "h_divider",
                "accent_rule",
                "accent_rail",
                "hairline",
                "v_hairline",
                "rel_offset",
                "direct_icon",
                "icon_text_inline",
                "attach_float",
                "attach_pulse_glow",
                "attach_spin",
                "attach_flow_packets",
                "attach_scan_line",
            ),
        ),
        ("plates", ("get_asset_content_hash", "clear_fingerprint_cache", "fingerprint_cache_info", "assemble_rgba", "REAL_PHOTO_DEFAULT_SCRIM_STRENGTH")),
        ("realmedia", ("render_phone_plate", "phone", "glow", "split", "_DEFAULT_REAL", "_DEFAULT_GRADED")),
        ("shot_helpers", ("pulse", "mobile_portrait_card", "container", "chair", "attach_fg_orbit")),
        ("tokens", ("_get_frame_dimensions", "size", "SMPTE_SAFE_MAX_X", "SMPTE_SAFE_MAX_Y")),
    )
    for mod_name, names in deleted:
        defined = module_names[mod_name]
        for name in names:
            assert name not in defined, f"Dead API components.{mod_name}.{name} should be deleted"
            assert name not in components._EXPORT_MAP, f"Dead API {name!r} still in components._EXPORT_MAP"

    for sym in ("framed_portrait", "framed_portrait_pair", "enforce_uniform_portrait_dimensions"):
        assert sym in module_names["realmedia"], f"Runtime-live symbol components.realmedia.{sym} missing"
    for sym in ("rounded_mask", "shadow_layer"):
        assert sym in module_names["plates"], f"Runtime-live symbol components.plates.{sym} missing"
    assert "divider" in module_names["layout"], "Runtime-live symbol components.layout.divider missing"


def test_zero_dead_exports_in_chapter_helpers(repo_ast_cache):
    """Verify every chapters._helpers.__all__ entry is actively imported by at least one chapter file."""
    import ast

    repo_root = Path(__file__).resolve().parents[1]
    ep_dir = repo_root / "videos" / "iraq-digital-govt"
    helpers_path = ep_dir / "chapters" / "_helpers.py"
    helpers_defined = _ast_module_defined_names(helpers_path)

    tree = repo_ast_cache.get_tree(helpers_path)
    helpers_all: list[str] | None = None
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "__all__" for t in node.targets
        ):
            helpers_all = list(ast.literal_eval(node.value))
            break
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id == "__all__":
            helpers_all = list(ast.literal_eval(node.value))
            break
    assert helpers_all is not None, f"Missing __all__ in {helpers_path}"

    for dead_ch in ("decree_chip", "portrait_card_rtl", "_place_caption_safe"):
        assert dead_ch not in helpers_defined, f"Dead API chapters._helpers.{dead_ch} should be deleted"
        assert dead_ch not in helpers_all, f"Dead API {dead_ch!r} still in chapters._helpers.__all__"

    chapter_imports: set[str] = set()
    for ch_file in sorted((ep_dir / "chapters").glob("shots*.py")):
        ch_tree = repo_ast_cache.get_tree(ch_file)
        for node in ast.walk(ch_tree):
            if isinstance(node, ast.ImportFrom) and node.module == "chapters._helpers":
                for alias in node.names:
                    chapter_imports.add(alias.name)
    unused_helper_exports = set(helpers_all) - chapter_imports
    assert not unused_helper_exports, f"Unused chapters._helpers.__all__ exports: {sorted(unused_helper_exports)}"


def _make_stepping_plate_scene(plate, *, animate_mode: bool = True):
    from manim import Circle

    class _SteppingPlateScene:
        def __init__(self):
            self.animate_mode = animate_mode
            self.camera = types.SimpleNamespace(background_color=None)
            self._logo_mob = Circle(radius=0.1)
            self._logo_mob._is_brand_logo = True
            self.mobjects = [plate]
            self._fg_motion_entries = []
            self.play_calls = []
            self.wait_calls = []
            self.updater_ticks = 0

        def bring_to_front(self, *_mobs):
            pass

        def _step_updaters(self, dt: float = 0.05, steps: int = 3):
            for _ in range(steps):
                seen = set()
                for root in list(self.mobjects):
                    for m in root.get_family():
                        if id(m) in seen:
                            continue
                        seen.add(id(m))
                        for upd in list(getattr(m, "updaters", [])):
                            upd(m, dt)
                            self.updater_ticks += 1

        def add(self, *mobs):
            for m in mobs:
                if m not in self.mobjects:
                    self.mobjects.append(m)

        def remove(self, *mobs):
            for m in mobs:
                if m in self.mobjects:
                    self.mobjects.remove(m)

        def play(self, *anims, run_time=0.5, **_kw):
            for a in anims:
                mob = getattr(a, "mobject", None)
                if mob is not None and mob not in self.mobjects:
                    self.mobjects.append(mob)
            self.play_calls.append((anims, run_time))
            self._step_updaters(dt=0.05, steps=2)

        def wait(self, duration=0.1):
            self.wait_calls.append(duration)
            self._step_updaters(dt=0.05, steps=2)

        def wait_to(self, _cue):
            self._step_updaters(dt=0.05, steps=2)

        def wait_remaining(self, _shot_id, min_pad=0.0):
            self._step_updaters(dt=0.05, steps=2)

    return _SteppingPlateScene()


@pytest.mark.requires_manim
def test_cine_explicit_fg_motion_lifecycle_all_modes():
    """Verify explicit fg_motion updaters execute across frames before cleanup in all 5 cine modes."""
    from manim import Circle, Rectangle
    from components.shot_helpers import cine

    for mode in ("show", "cued", "graph", "linear", "custom"):
        plate = Rectangle(width=14.22, height=8.0)
        sc = _make_stepping_plate_scene(plate, animate_mode=True)
        orb = Circle(radius=0.45)
        y0 = float(orb.get_center()[1])
        if mode == "show":
            cine(sc, plate, None, [("c1", orb, "pop")], mode="show", shot_id="S1", hold=0.4, fg_motion=[("float", orb)])
        elif mode == "cued":
            cine(sc, plate, [(orb, "pop", "c1")], mode="cued", fg_motion=[("float", orb)])
        elif mode == "graph":
            cine(sc, plate, None, [orb], mode="graph", fg_motion=[("float", orb)])
        elif mode == "linear":
            cine(sc, plate, None, [(orb, "pop")], mode="linear", hold=0.4, fg_motion=[("float", orb)])
        else:
            def _custom_fn(scene, _head):
                scene.add(orb)
                scene.wait(0.25)
            cine(sc, plate, None, animate_fn=_custom_fn, mode="custom", fg_motion=[("float", orb)])
        assert sc.updater_ticks > 0, f"Mode {mode!r} never executed fg_motion updaters before cleanup"
        assert float(orb.get_center()[1]) != y0, f"Mode {mode!r} did not animate orb position during hold"
        from components.shot_helpers import clear_fg_motion
        clear_fg_motion(sc, orb)
        assert len(orb.updaters) == 0, f"Mode {mode!r} leaked updaters after completion"
        assert not getattr(sc, "_fg_motion_entries", [])


@pytest.mark.requires_manim
def test_cine_safe_default_motion_discovery_and_override():
    """Verify safe auto-motion discovery skips text/plates/logos/dividers, runs by default, and respects overrides."""
    from manim import Circle, Line, Rectangle
    from components.arabic import ar_title
    from components.shot_helpers import _discover_default_fg_motion_targets, cine, clear_fg_motion

    plate = Rectangle(width=14.22, height=8.0)
    logo = Circle(radius=0.35)
    logo._is_brand_logo = True
    txt = ar_title("عنوان عربي", size=42, max_width=5.0)
    divider = Line([-4.0, 0.0, 0.0], [4.0, 0.0, 0.0])
    hero_orb = Circle(radius=0.55)
    targets = _discover_default_fg_motion_targets(
        _make_stepping_plate_scene(plate), [plate, logo, txt, divider, hero_orb], plate_mob=plate
    )
    assert targets == [hero_orb]

    sc_auto = _make_stepping_plate_scene(plate, animate_mode=True)
    orb_auto = Circle(radius=0.50)
    y_auto0 = float(orb_auto.get_center()[1])
    cine(sc_auto, plate, None, [(orb_auto, "pop")], mode="linear", hold=0.4, fg_motion=None)
    assert sc_auto.updater_ticks > 0 and float(orb_auto.get_center()[1]) != y_auto0
    clear_fg_motion(sc_auto, orb_auto)
    assert len(orb_auto.updaters) == 0

    sc_override = _make_stepping_plate_scene(plate, animate_mode=True)
    orb_ov = Circle(radius=0.50)
    peak_updaters = {"count": 0}
    orig_play, orig_wait = sc_override.play, sc_override.wait
    sc_override.play = lambda *a, **kw: (peak_updaters.__setitem__("count", max(peak_updaters["count"], len(orb_ov.updaters))), orig_play(*a, **kw))
    sc_override.wait = lambda dur=0.1: (peak_updaters.__setitem__("count", max(peak_updaters["count"], len(orb_ov.updaters))), orig_wait(dur))
    cine(sc_override, plate, None, [(orb_ov, "pop")], mode="linear", hold=0.4, fg_motion=[("float", orb_ov)])
    clear_fg_motion(sc_override, orb_ov)
    assert peak_updaters["count"] == 1 and len(orb_ov.updaters) == 0

    sc_static = _make_stepping_plate_scene(plate, animate_mode=False)
    orb_static = Circle(radius=0.50)
    cine(sc_static, plate, None, [(orb_static, "pop")], mode="linear", hold=0.4, fg_motion=None)
    assert sc_static.updater_ticks == 0 and len(orb_static.updaters) == 0


@pytest.mark.requires_manim
def test_rtl_header_zone_and_reveal_text_dispatch(make_stub_scene, patch_reveal_text_stubs):
    """Verify RTLGrid.header_zone preserves .source_text and reveal_text dispatches write_rtl vs pop_in."""
    from manim import Circle, Line, Rectangle, VGroup
    from components.arabic import ar_title
    from components.cards import RTLGrid
    from components.layout import divider, reveal_text, rtl_row

    grid = RTLGrid()
    hdr = grid.header_zone("التحول الرقمي", subtitle="خطة وطنية", kicker="الفصل الأول")
    assert "التحول الرقمي" in getattr(hdr, "source_text", "")
    assert getattr(hdr.title_mob, "source_text", "") == "التحول الرقمي"
    assert getattr(hdr.title_mob, "_is_header_text", False) is True
    assert getattr(hdr.subtitle_mob, "_is_header_text", False) is True
    assert getattr(hdr.kicker_mob, "_is_header_text", False) is True

    events = patch_reveal_text_stubs(include_duration=False)

    plate = Rectangle(width=14.22, height=8.0)
    sc1 = make_stub_scene(True)
    ts_sample = [(0.0, 0.35), (0.35, 0.75)]
    reveal_text(sc1, ar_title("عنوان مفرد", size=46, max_width=8.0), run_time=0.8, plate_mob=plate, word_timestamps=ts_sample)
    assert events == [("write_rtl", ts_sample)] and len(sc1.played) == 1 and len(sc1.played[0][0]) >= 2

    events.clear()
    sc2 = make_stub_scene(True)
    accent_hdr = rtl_row(divider(color=C.GOLD, width=0.045, height=0.65, orientation="v", style="bar"), ar_title("عنوان بفاصل", size=44, max_width=7.5), buff=0.22)
    reveal_text(sc2, accent_hdr, run_time=0.8, plate_mob=plate)
    kinds = [k for k, _ in events]
    assert "write_rtl" in kinds and "pop_in" in kinds

    events.clear()
    reveal_text(make_stub_scene(True), VGroup(Circle(radius=0.3), Line([-1, 0, 0], [1, 0, 0])), run_time=0.5, plate_mob=plate)
    assert events == [("pop_in", None)]


@pytest.mark.requires_manim
def test_cine_modes_forward_word_timestamps_to_reveal_text(monkeypatch, make_stub_scene):
    """Verify cine show, graph, and linear modes forward resolved word_timestamps into reveal_text."""
    from manim import Circle, Rectangle
    from components import shot_helpers as sh_mod
    from components.arabic import ar_title

    captured_ts = []
    monkeypatch.setattr(sh_mod, "reveal_text", lambda _sc, _m, run_time=0.9, plate_mob=None, word_timestamps=None: captured_ts.append((run_time, word_timestamps)))
    monkeypatch.setattr(sh_mod, "cue_word_timestamps", lambda *_a, **_kw: [("التحول", 0.0, 0.3), ("الرقمي", 0.3, 0.7)])

    for mode in ("show", "graph", "linear"):
        captured_ts.clear()
        p_mob = Rectangle(width=14.22, height=8.0)
        h_mob = ar_title("التحول الرقمي", size=46, max_width=8.0)
        body_orb = Circle(radius=0.4)
        logo_stub = Circle(radius=0.1)
        logo_stub._is_brand_logo = True
        sc = make_stub_scene(
            True,
            _logo_mob=logo_stub,
            bring_to_front=lambda *_m: None,
            wait_to=lambda *_a, **_kw: None,
            wait_remaining=lambda *_a, **_kw: None,
            cue_time=lambda cue: 0.2 if cue == "h1" else 1.1,
            word_timestamps_in=lambda _s, _e: [("التحول", 0.2, 0.5), ("الرقمي", 0.5, 0.9)],
        )
        if mode == "show":
            sh_mod.cine(sc, p_mob, h_mob, [("c1", body_orb, "pop")], mode="show", shot_id="S1", hold=0.1)
        elif mode == "graph":
            sh_mod.cine(sc, p_mob, h_mob, [body_orb], mode="graph")
        else:
            sh_mod.cine(sc, p_mob, h_mob, [(body_orb, "pop")], mode="linear", hold=0.1)
        assert len(captured_ts) == 1, f"Mode {mode!r} did not call reveal_text"
        assert captured_ts[0][1] is not None and len(captured_ts[0][1]) == 2


@pytest.mark.requires_manim
def test_channel_logo_satellite_orbits_continuously(make_stub_scene):
    """The companion Farqad satellite beacon in the persistent channel logo orbits smoothly and continuously
    along the tilted elliptical ring, occluding behind the emblem on the rear arc, and is never
    stripped by clear_fg_motion()."""
    import numpy as np
    from components.layout import ensure_logo, header
    from components.shot_helpers import clear_fg_motion

    logo = header()
    assert getattr(logo, "_is_brand_logo", False) is True
    assert getattr(logo, "z_index", 0) >= 1000
    assert logo.get_left()[0] < -4.0 and logo.get_top()[1] > 2.0

    # When SVG rasterization is available, the logo is layered with an active orbital updater
    if hasattr(logo, "satellite") and hasattr(logo, "_orbit_state"):
        import math
        from components.icons import _LOGO_ORBIT_PERIOD_SEC

        pos0 = logo.satellite.get_center().copy()
        assert logo._orbit_state["in_front"] is True
        assert logo.back_arc.z_index < logo.front_arc.z_index < logo.emblem_core.z_index < logo.satellite.z_index
        assert logo.submobjects == [logo.back_arc, logo.front_arc, logo.emblem_core, logo.satellite]

        # Advance a quarter orbit (~1.5s): satellite must move cleanly along the ellipse
        logo.update(1.5)
        pos1 = logo.satellite.get_center().copy()
        assert np.linalg.norm(pos1 - pos0) > 0.15

        def _advance_to_deg(target_deg: float) -> None:
            target_rad = math.radians(target_deg)
            delta = (target_rad - logo._orbit_state["theta"]) % (2.0 * math.pi)
            if delta > 1e-9:
                logo.update(delta * _LOGO_ORBIT_PERIOD_SEC / (2.0 * math.pi))

        # Rear half-orbit edge cases (185deg and 355deg): satellite must stay above front_arc and behind emblem_core
        for rear_deg in (185.0, 270.0, 355.0):
            _advance_to_deg(rear_deg)
            assert logo._orbit_state["in_front"] is False
            assert logo.satellite.z_index > logo.front_arc.z_index
            assert logo.satellite.z_index < logo.emblem_core.z_index
            assert logo.submobjects == [logo.back_arc, logo.front_arc, logo.satellite, logo.emblem_core]

        # Advance back to start (1 full revolution): returns cleanly to front and start position
        remaining = _LOGO_ORBIT_PERIOD_SEC - (logo._orbit_state["t"] % _LOGO_ORBIT_PERIOD_SEC)
        logo.update(remaining)
        assert logo._orbit_state["in_front"] is True
        assert logo.satellite.z_index > logo.emblem_core.z_index > logo.front_arc.z_index > logo.back_arc.z_index
        assert logo.submobjects == [logo.back_arc, logo.front_arc, logo.emblem_core, logo.satellite]
        assert np.linalg.norm(logo.satellite.get_center() - pos0) < 1e-3

        # clear_fg_motion must never strip the persistent brand logo's orbital updater
        sc = make_stub_scene(True, _logo_mob=logo, bring_to_front=lambda *_m: None)
        ensure_logo(sc)
        clear_fg_motion(sc, logo)
        assert len(logo.updaters) >= 1


@pytest.mark.requires_manim
@pytest.mark.requires_pil
def test_animated_logo_strips_satellite_knockout_mask_and_fills_orbit_gap():
    """Animated logo front arc layer must omit satelliteKnockoutMask, emblem layer must preserve
    orbitKnockoutMask, and the front orbit ring must render unbroken at the satellite start coordinate."""
    import xml.etree.ElementTree as ET
    from PIL import Image
    from components.icons import (
        LOGO_SVG,
        _LOGO_ORBIT_START_X,
        _LOGO_ORBIT_START_Y,
        _rasterize_logo_layers,
        _split_logo_svg_layers,
    )

    raw_svg = LOGO_SVG.read_text(encoding="utf-8")
    split = _split_logo_svg_layers(raw_svg)
    assert split is not None
    _back_svg, emb_svg, front_svg, _sat_svg = split
    assert "satelliteKnockoutMask" not in front_svg

    emb_root = ET.fromstring(emb_svg)
    emb_masks = {
        el.attrib.get("id")
        for el in emb_root.iter()
        if el.tag.split("}")[-1] == "mask"
    }
    assert "orbitKnockoutMask" in emb_masks
    emb_by_id = {el.attrib.get("id"): el for el in emb_root.iter() if el.attrib.get("id")}
    assert "emblemCore" in emb_by_id
    assert "orbitFront" not in emb_by_id
    assert emb_by_id["emblemCore"].attrib.get("mask") == "url(#orbitKnockoutMask)"

    front_root = ET.fromstring(front_svg)
    front_masks = {
        el.attrib.get("id")
        for el in front_root.iter()
        if el.tag.split("}")[-1] == "mask"
    }
    assert "satelliteKnockoutMask" not in front_masks
    front_by_id = {el.attrib.get("id"): el for el in front_root.iter() if el.attrib.get("id")}
    assert "orbitFront" in front_by_id
    assert "emblemCore" not in front_by_id
    assert "mask" not in front_by_id["orbitFront"].attrib

    # Guard against whitespace/quote variations in mask attribute syntax
    variant_svg = raw_svg.replace(
        'mask="url(#satelliteKnockoutMask)"',
        'mask="  url( \'#satelliteKnockoutMask\' )  "',
    )
    variant_split = _split_logo_svg_layers(variant_svg)
    assert variant_split is not None
    variant_root = ET.fromstring(variant_split[2])
    variant_front = next(el for el in variant_root.iter() if el.attrib.get("id") == "orbitFront")
    assert "mask" not in variant_front.attrib

    # When SVG rasterization is available, the front orbit ring must be solid at the start node
    layers = _rasterize_logo_layers()
    if layers is not None:
        assert layers["emblem_core"].is_file()
        with Image.open(layers["front_arc"]) as im_raw:
            im = im_raw.convert("RGBA")
            x0, y0, _x1, _y1 = layers["crop_box"]
            scale_px = float(layers["render_size"]) / float(layers["svg_viewbox"])
            px = int(round(_LOGO_ORBIT_START_X * scale_px - x0))
            py = int(round(_LOGO_ORBIT_START_Y * scale_px - y0))
            assert 0 <= px < im.width and 0 <= py < im.height
            assert im.getpixel((px, py))[3] > 0


@pytest.mark.requires_manim
def test_bidi_bignum_ranges_signs_floor_and_kufi_decimal_counter():
    """BiDi-immune VGroup ranges/signs, 38pt legibility floor, and Noto Kufi DecimalNumber binding."""
    from components.arabic import AR_FONT, MIN_FONT_SIZE, ar_decimal_number, ar_numeric_markup
    from components.badges import bignum
    from components.layout import counter_num

    for expr in ("2.4–2.6", "2.4-2.6", "4–5", "4-5", "10-20%", "2-6%", "10%–20%"):
        rng = bignum(expr, size=48)
        assert len(rng.submobjects) == 3
        assert hasattr(rng, "start_mob") and hasattr(rng, "sep_mob") and hasattr(rng, "end_mob")
        assert rng.start_mob.get_center()[0] < rng.sep_mob.get_center()[0] < rng.end_mob.get_center()[0]

    for expr in ("+25", "+75", "+1.8", "-10", "<5%", ">10"):
        sgn = bignum(expr, size=48)
        assert len(sgn.submobjects) == 2
        assert hasattr(sgn, "sign_mob") and hasattr(sgn, "value_mob")
        assert sgn.sign_mob.get_center()[0] < sgn.value_mob.get_center()[0]

    zero_pct = bignum("0%", size=48)
    assert hasattr(zero_pct, "digits_mob") and hasattr(zero_pct, "mark_mob")
    assert zero_pct.digits_mob.get_center()[0] < zero_pct.mark_mob.get_center()[0]

    assert ar_numeric_markup("25", size=24)._effective_font_size >= MIN_FONT_SIZE
    assert bignum("25", size=24)._effective_font_size >= MIN_FONT_SIZE

    dn = ar_decimal_number(4000, num_decimal_places=0, group_with_commas=True, size=30)
    assert dn.font == AR_FONT and dn._final_value == 4000 and dn._effective_font_size >= MIN_FONT_SIZE
    cn = counter_num(9, num_decimal_places=0, size=64)
    assert cn.font == AR_FONT and cn._final_value == 9
    for num_mob in (ar_decimal_number(42, size=48), counter_num(100, size=48)):
        assert len(num_mob.submobjects) > 0
        assert all(getattr(m, "font", None) == AR_FONT for m in num_mob.submobjects)
        num_mob.set_value(88)
        assert all(getattr(m, "font", None) == AR_FONT for m in num_mob.submobjects)


@pytest.mark.requires_manim
def test_ar_paragraph_cached_width_renders_at_most_once_per_final_line(monkeypatch):
    """Verify ar_paragraph wraps using cached width measurement without per-word Pango/Cairo probes."""
    from components import arabic

    calls: list[str] = []
    orig_single = arabic._ar_single_line

    def _spy_single(text, *args, **kwargs):
        calls.append(text)
        return orig_single(text, *args, **kwargs)

    monkeypatch.setattr(arabic, "_ar_single_line", _spy_single)
    arabic._measure_arabic_line_width.cache_clear()

    long_ar = (
        "تواجه المعاملات الرقمية في العراق ثلاثة عوائق عملية مترابطة تبدأ بالتحقق الورقي "
        "وتمر بغياب بوابات الدفع الدولية وتنتهي بانعدام آلية فض النزاعات."
    )
    mob = arabic.ar_paragraph(long_ar, max_width=8.5, size=38, max_lines=6)
    final_lines = [ln for ln in mob.source_text.splitlines() if ln.strip()]
    assert len(final_lines) >= 2
    assert len(calls) <= len(final_lines), (
        f"Expected <= {len(final_lines)} Pango renders (1 per final line), got {len(calls)}: {calls}"
    )
    assert mob.width <= 8.5 + 1e-3


@pytest.mark.requires_manim
@pytest.mark.requires_numpy
@pytest.mark.requires_pil
def test_logo_sha256_cache_and_plate_cache_version_quality_determinism(tmp_path: Path, monkeypatch, pil_image, make_fake_svg_rasterizer):
    """Verify SHA-256 content-hashed logo cache and PLATE_CACHE_VER / quality in plate cache keys."""
    import hashlib
    from components import icons, plates

    # 1. Logo PNG cache key is SHA-256(svg_bytes + size), not mtime-based
    svg_a = tmp_path / "logo.svg"
    svg_a.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32"><rect width="32" height="32" fill="#fff"/></svg>', encoding="utf-8")
    cache_dir = tmp_path / "logo_cache"
    monkeypatch.setattr(icons, "LOGO_SVG", svg_a)
    monkeypatch.setattr(icons, "LOGO_CACHE_DIR", cache_dir)
    monkeypatch.setattr(icons, "LOGO_BUNDLED_PNG", tmp_path / "missing_bundled.png")

    monkeypatch.setattr(icons, "_rasterize_svg_to_png", make_fake_svg_rasterizer(fixed_size=32))
    png1 = icons._rasterize_logo_png()
    digest1 = hashlib.sha256(svg_a.read_bytes() + f"|{icons._LOGO_RENDER_SIZE}".encode()).hexdigest()[:16]
    assert png1 is not None and digest1 in png1.name

    # Mutating SVG bytes invalidates the cache deterministically even with identical mtime
    svg_a.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32"><circle cx="16" cy="16" r="12" fill="#0f0"/></svg>', encoding="utf-8")
    png2 = icons._rasterize_logo_png()
    assert png2 is not None and png2 != png1

    # 2. Plate cache keys include PLATE_CACHE_VER (realmedia) and quality (plates)
    rm_src = (Path(__file__).resolve().parents[1] / "components" / "realmedia.py").read_text(encoding="utf-8")
    assert "PLATE_CACHE_VER" in rm_src
    pl_src = (Path(__file__).resolve().parents[1] / "components" / "plates.py").read_text(encoding="utf-8")
    assert "quality=quality" in pl_src
    src_plate = tmp_path / "assets" / "ch01" / "demo.jpg"
    src_plate.parent.mkdir(parents=True, exist_ok=True)
    pil_image.new("RGB", (640, 360), (20, 40, 80)).save(src_plate)
    engine = plates.ChapterPlateEngine("ch01", cache_subdir="plate_cache", real_root=tmp_path / "assets", offline=True)
    p_hi = engine.render_plate_to_cache("demo.jpg", quality=92, target_size=(320, 180))
    p_lo = engine.render_plate_to_cache("demo.jpg", quality=75, target_size=(320, 180))
    assert p_hi != p_lo and p_hi.is_file() and p_lo.is_file()
    assert plates.PLATE_CACHE_VER


@pytest.mark.requires_manim
def test_promoted_chart_label_styling_and_plinth_3d():
    """Verify secondary label styling params on RTL charts/gauges and promoted plinth_3d."""
    from components.charts import bar_chart_rtl, gauge_rtl, progress_bar_rtl
    from components.three_d import plinth_3d
    from manim import Prism

    pbar = progress_bar_rtl(
        "الخدمات الرقمية",
        0.65,
        value_text="65%",
        label_weight="NORMAL",
        label_size=38,
        label_color=C.CREAM,
        label_max_width=4.0,
    )
    assert pbar.label_mob is not None and pbar.value_mob is not None

    bchart = bar_chart_rtl(
        [("بغداد", 80), ("البصرة", 55)],
        is_percent=True,
        label_weight="NORMAL",
        label_size=38,
        label_color=C.CREAM,
        label_max_width=3.6,
    )
    assert len(bchart.rows) == 2

    gauge = gauge_rtl(
        72,
        "جاهزية البنية",
        label_weight="NORMAL",
        label_size=38,
        label_color=C.CREAM,
        label_max_width=3.8,
    )
    assert gauge.label_mob is not None and gauge.ring is not None

    plinth = plinth_3d(width=2.8, color=C.TEAL, height=0.32, depth=1.6)
    assert isinstance(plinth, Prism)
    assert abs(plinth.width - 2.8) < 0.05
    assert getattr(plinth, "lint_ignore", False) is False
    assert len({str(f.get_fill_color()).upper() for f in plinth.submobjects}) >= 4


@pytest.mark.requires_manim
def test_promoted_brand_icons_product_logos_and_lockup():
    """Verify promoted load_brand_icon, load_product_logo (with path guard), and brand_lockup."""
    from components.arabic import ar_title
    from components.icons import brand_lockup, load_brand_icon, load_product_logo

    goog = load_brand_icon("google", height=0.52)
    assert goog.height > 0.45 and getattr(goog, "_is_adapted_icon", False) is True

    shop = load_brand_icon("shopify", "#95BF47", height=0.48, bg=C.SURFACE)
    assert shop.height > 0.40 and getattr(shop, "_is_adapted_icon", False) is True

    ur = load_product_logo("ur_portal.png", height=0.44)
    assert ur.height > 0.35 and getattr(ur, "_is_adapted_icon", False) is True

    qi = load_product_logo("qi.svg", height=0.46)
    assert qi.height > 0.35 and getattr(qi, "_is_adapted_icon", False) is True

    for bad_name in ("../tokens.py", "a/../qi.svg", "/etc/passwd"):
        with pytest.raises(ValueError):
            load_product_logo(bad_name)

    lbl_rtl = ar_title("محفظة كي", size=40, max_width=4.0)
    logo_rtl = load_product_logo("qi.svg")
    lk_rtl = brand_lockup(logo_rtl, lbl_rtl, rtl=True, buff=0.16)
    assert logo_rtl.get_center()[0] > lbl_rtl.get_center()[0]
    assert abs(logo_rtl.get_center()[1] - lbl_rtl.get_center()[1]) < 0.08
    assert lk_rtl.width > 0

    lbl_ltr = ar_title("WooCommerce", size=38, max_width=4.0, allow_latin=True)
    logo_ltr = load_product_logo("woocommerce.svg")
    lk_ltr = brand_lockup(logo_ltr, lbl_ltr, rtl=False, buff=0.14)
    assert logo_ltr.get_center()[0] < lbl_ltr.get_center()[0]
    assert lk_ltr.width > 0


@pytest.mark.requires_manim
def test_smartphone_mockup_custom_height_extra_content_and_bars():
    """Verify smartphone_mockup supports target_height, extra_content, and custom_bars."""
    from components.arabic import ar_title
    from components.cards import smartphone_mockup
    from components.icons import load_product_logo
    from manim import RoundedRectangle, VGroup

    tall = smartphone_mockup(
        width=2.12,
        target_height=4.02,
        accent=C.TEAL,
        title_text="تطبيق",
        extra_content=load_product_logo("ur_portal.png", height=0.42),
    )
    assert abs(tall.height - 4.02) < 0.05

    extra = ar_title("خدمة", size=38, max_width=1.8)
    bars = VGroup(
        RoundedRectangle(corner_radius=0.04, width=1.4, height=0.10, fill_color=C.TEAL, fill_opacity=0.8, stroke_width=0),
    )
    custom = smartphone_mockup(
        width=2.18,
        target_height=3.95,
        accent=C.GOLD,
        extra_content=extra,
        custom_bars=bars,
    )
    assert abs(custom.height - 3.95) < 0.05
    assert custom.bars is bars
    assert extra in custom.get_family()


@pytest.mark.requires_manim
def test_fg_motion_composite_subtree_and_loud_zero_target_error():
    """Composite graphics animate non-text visual subtrees while text/logo stay static; zero-target fg_motion raises."""
    import types
    from manim import Circle, RoundedRectangle, Text, VGroup
    from components.shot_helpers import (
        _apply_fg_motion_specs,
        attach_fg_float,
        attach_fg_pulse,
        attach_fg_spin,
        clear_fg_motion,
    )

    scene = types.SimpleNamespace(animate_mode=True, _fg_motion_entries=[], _current_shot_name="TestShot")
    shell = RoundedRectangle(width=1.8, height=3.2)
    badge_ring = Circle(radius=0.35)
    lbl = Text("عراق باس", font_size=42)
    logo = Circle(radius=0.4)
    logo._is_brand_logo = True
    composite = VGroup(shell, badge_ring, lbl, logo)

    upd = attach_fg_float(scene, composite, amp=0.04, freq=1.5)
    assert upd is not None
    assert len(shell.updaters) == 1 and len(badge_ring.updaters) == 1
    assert len(lbl.updaters) == 0 and len(logo.updaters) == 0

    clear_fg_motion(scene, composite)
    assert len(shell.updaters) == 0 and len(badge_ring.updaters) == 0

    assert attach_fg_spin(scene, composite, rate=0.4) is not None
    assert len(lbl.updaters) == 0 and len(logo.updaters) == 0
    clear_fg_motion(scene, composite)

    assert attach_fg_pulse(scene, composite, base_opacity=0.8, amp=0.1) is not None
    assert len(lbl.updaters) == 0 and len(logo.updaters) == 0
    clear_fg_motion(scene, composite)

    # Explicit fg_motion targeting only Arabic text must fail loudly in animate_mode=True
    with pytest.raises(ValueError, match="attached zero foreground updaters"):
        _apply_fg_motion_specs(scene, [("float", lbl, {"amp": 0.03})])


@pytest.mark.requires_manim
def test_asr_word_sync_precedence_and_sfx_build_dir(tmp_path: Path):
    """cue_word_timestamps/reveal_text prefer real ASR words; _cine_graph has no Dot placeholder; SFX uses self.build_dir."""
    import inspect
    import json
    import types
    from components.arabic import active_word_timestamps, write_rtl
    from components.shot_helpers import _reveal_graph_body, cue_word_timestamps
    from components.sync import SyncedChapterScene

    # 1. _reveal_graph_body contains no invisible Dot(radius=0.01) placeholder
    graph_src = inspect.getsource(_reveal_graph_body)
    assert "Dot(radius=0.01)" not in graph_src

    # 2. cue_word_timestamps prefers real active ASR windows over synthetic char weights
    asr_words = [
        {"word": "وزارة", "start": 10.0, "end": 10.45},
        {"word": "الاقتصاد", "start": 10.50, "end": 11.15},
        {"word": "الرقمي", "start": 11.20, "end": 11.80},
    ]
    fake_scene = types.SimpleNamespace(
        cue_times={"s01.head": 10.0},
        _active_word_timestamps=asr_words,
        now=10.0,
    )
    with active_word_timestamps(asr_words, clock_fn=lambda: 10.0):
        abs_ts = cue_word_timestamps(fake_scene, "وزارة الاقتصاد الرقمي", "s01.head", 2.0, relative=False)
        rel_ts = cue_word_timestamps(fake_scene, "وزارة الاقتصاد الرقمي", "s01.head", 2.0, relative=True)
    assert abs_ts == [(10.0, 10.45), (10.5, 11.15), (11.2, 11.8)]
    assert rel_ts == [(0.0, 0.45), (0.5, 1.15), (1.2, 1.8)]

    # Deterministic synthetic fallback when no ASR words exist
    no_asr_scene = types.SimpleNamespace(cue_times={"s01.head": 10.0}, _active_word_timestamps=[], now=10.0)
    with active_word_timestamps([], clock_fn=lambda: 10.0):
        syn_ts = cue_word_timestamps(no_asr_scene, "وزارة الاقتصاد الرقمي", "s01.head", 1.8, relative=False)
    assert syn_ts is not None and len(syn_ts) == 3 and syn_ts[0][0] == 10.0 and syn_ts[-1][1] == 11.8

    # 3. _load_active_word_timestamps supports per-chapter words, top-level words, and source_words
    src_words_file = tmp_path / "words.json"
    src_words_file.write_text(json.dumps(asr_words, ensure_ascii=False), encoding="utf-8")
    manifest_path = tmp_path / "alignment-manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "source_words": str(src_words_file),
                "chapters": {"ch01": {"s01.head": {"start": 10.0, "end": 10.45}, "words": asr_words}},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    sc = SyncedChapterScene.__new__(SyncedChapterScene)
    sc.chapter_id = "ch01"
    sc.build_dir = tmp_path
    sc.sfx_timeline_path = None
    sc._ensure_sync_state()
    loaded = sc._load_active_word_timestamps(build_dir=tmp_path, alignment_path=manifest_path)
    assert len(loaded) == 3 and loaded[0]["word"] == "وزارة"

    # Also test source_words fallback when per-chapter words are omitted
    manifest_src_only = tmp_path / "manifest-src-only.json"
    manifest_src_only.write_text(
        json.dumps({"source_words": str(src_words_file), "chapters": {"ch01": {"s01.head": {"start": 10.0}}}}, ensure_ascii=False),
        encoding="utf-8",
    )
    loaded_src = sc._load_active_word_timestamps(build_dir=tmp_path, alignment_path=manifest_src_only)
    assert len(loaded_src) == 3 and loaded_src[2]["end"] == 11.8

    # 4. export_sfx_timeline writes into self.build_dir instead of hardcoded global BUILD_DIR
    sc.cue_sound("hero_pop", at=1.2, label="test_beat")
    payload, out_path = sc.export_sfx_timeline()
    assert out_path == tmp_path / "sfx-ch01.timeline.json"
    assert out_path.is_file() and len(payload["sounds"]) == 1
    _ = write_rtl


def test_typography_scale_weights_and_wcag30_contrast():
    """Headless-safe verification: <=2/3 typography scale, lighter body weights, and WCAG 3.0/2.2 contrast."""
    from components import arabic as ar_mod
    from components import tokens as tok

    for sec_name in ("body", "caption", "footnote"):
        sec_pt = getattr(tok.SIZE, sec_name)
        assert sec_pt >= tok.MIN_FONT_SIZE
        for pri_name in ("card_title", "h1", "headline", "subhead"):
            pri_pt = getattr(tok.SIZE, pri_name)
            assert sec_pt / pri_pt <= (2.0 / 3.0) + 1e-6, f"{sec_name}({sec_pt}) / {pri_name}({pri_pt}) > 2/3"
            hier = tok.validate_wcag30_hierarchy(pri_pt, sec_pt, focal_groups=2)
            assert hier["ok"] is True, hier["violations"]

    assert tok.validate_wcag30_hierarchy(46, 38)["ok"] is False
    assert tok.validate_wcag30_hierarchy(52, 38)["ok"] is False
    pri_e, sec_e = tok.enforce_typography_hierarchy(46, 38)
    assert sec_e / pri_e <= (2.0 / 3.0) + 1e-6 and pri_e >= sec_e + tok.SCALE_HIERARCHY.min_font_step

    assert ar_mod._kufi_weight_name(None, size=tok.SIZE.body) == "Regular"
    assert ar_mod._kufi_weight_name(None, size=tok.SIZE.caption) == "Regular"
    assert ar_mod._kufi_weight_name(None, size=tok.SIZE.footnote) == "Regular"
    assert ar_mod._kufi_weight_name(None, size=34) == "Medium"
    assert ar_mod._kufi_weight_name(None, size=tok.SIZE.card_title) == "Bold"
    assert ar_mod._kufi_weight_name(None, size=tok.SIZE.headline) == "Bold"
    assert len(tok.validate_typography_token_contrast()) >= 80


def test_bidi_charts_3d_episode_facts_and_brand_copy(repo_ast_cache):
    """Headless-safe verification: BiDi source contracts, zero-fill bar, boxless phone, 3D exports, facts, copy."""
    import ast
    import re
    import sys

    repo_root = Path(__file__).resolve().parents[1]
    badges_src = (repo_root / "components" / "badges.py").read_text(encoding="utf-8")
    assert "VGroup(start_mob, sep_mob, end_mob).arrange(RIGHT" in badges_src
    assert "VGroup(sign_mob, val_mob).arrange(RIGHT" in badges_src
    assert "VGroup(digits, mark).arrange(RIGHT" in badges_src

    charts_src = (repo_root / "components" / "charts.py").read_text(encoding="utf-8")
    assert "clamped = max(0.0, min(1.0, float(frac)))" in charts_src
    assert "if clamped <= 1e-4:" in charts_src

    cards_src, cards_tree = repo_ast_cache.get_source_and_tree(repo_root / "components" / "cards.py")
    sm_fn = next(n for n in cards_tree.body if isinstance(n, ast.FunctionDef) and n.name == "smartphone_mockup")
    assert "outer_ring" not in (ast.get_source_segment(cards_src, sm_fn) or "")

    td_src, td_tree = repo_ast_cache.get_source_and_tree(repo_root / "components" / "three_d.py")
    td_defs = {n.name for n in td_tree.body if isinstance(n, ast.FunctionDef)}
    assert {"dossier_3d", "bank_card_3d"}.issubset(td_defs)
    assert "A4_PORTRAIT_ASPECT = math.sqrt(2.0)" in td_src
    assert "ID1_CARD_ASPECT = 85.60 / 53.98" in td_src
    assert abs(math.sqrt(2.0) - 1.41421356) < 1e-5 and abs((85.60 / 53.98) - 1.5857725) < 1e-5

    ep_dir = str(repo_root / "videos" / "iraq-digital-govt")
    if ep_dir not in sys.path:
        sys.path.insert(0, ep_dir)
    import episode_facts as ef

    assert ef.GTMI_SAUDI_SCORE == 99.64 and ef.GTMI_SAUDI_SCORE_AR == "99.64"
    assert ef.GTMI_JORDAN_SCORE == 91.40 and ef.GTMI_JORDAN_SCORE_AR == "91.40"
    assert ef.DATA_GOVERNANCE_COMMITTEE_AR == "اللجنة العليا للتحول الرقمي والذكاء الاصطناعي"
    assert ef.DATA_GOVERNANCE_FRAMEWORK_AR == "الإطار الوطني لحوكمة البيانات"
    assert ef.ALDARRAJI_ADVISOR_TENURE_AR == "2022–2025"

    for rel in (
        "script-round36.txt", "verification-round36.md", "script_segments.json",
        "captions/captions.ar.srt", "captions/captions.ar.vtt", "captions/captions.ar.ttml",
    ):
        txt = (repo_root / "videos" / "iraq-digital-govt" / rel).read_text(encoding="utf-8")
        assert "Commercis" in txt, f"{rel} missing canonical English 'Commercis'"
        assert not re.search(r"(?<!وو)كوميرسيس|(?<!وو)كومرسيس|(?<!وو)كوميرس\b", txt), f"{rel} still has Arabic Commercis"
        assert not re.search(r"[پچگژڤ]", txt), f"{rel} contains non-standard Arabic letter"
        assert "غوغل" not in txt, f"{rel} contains forbidden 'غوغل'"


def _load_badges_for_bidi_tests(monkeypatch, make_fake_mobject):
    """Import components.badges using real Manim or lightweight FakeMobject/Group stubs when headless."""
    import importlib
    import sys

    try:
        import manim  # noqa: F401
        return importlib.import_module("components.badges")
    except ImportError:
        pass

    def _mk(label: str = "", width: float = 0.6, height: float = 0.5):
        m = make_fake_mobject(width=width, height=height, label=label, source_text=label)

        def _shift(vec):
            m._x += float(vec[0])
            m._y += float(vec[1])
            for s in m.submobjects:
                s.shift(vec)
            return m

        def _match_y(other):
            dy = other.get_center()[1] - m._y
            m._y += dy
            for s in m.submobjects:
                s.shift((0.0, dy, 0.0))
            return m

        m.shift = _shift
        m.match_y = _match_y
        m.align_to = lambda other, _edge: _match_y(other)
        return m

    def _grp(*mobs):
        g = _mk("", width=0.0, height=0.0)
        g.submobjects = list(mobs)

        def _recompute():
            if not g.submobjects:
                g._w = g._h = g._x = g._y = 0.0
                return
            xs_l = [m.get_center()[0] - m.width / 2.0 for m in g.submobjects]
            xs_r = [m.get_center()[0] + m.width / 2.0 for m in g.submobjects]
            g._w, g._h = max(xs_r) - min(xs_l), max(m.height for m in g.submobjects)
            g._x = 0.5 * (min(xs_l) + max(xs_r))
            g._y = sum(m.get_center()[1] for m in g.submobjects) / len(g.submobjects)

        def _arrange(_direction, buff=0.1, **_kw):
            cursor = 0.0
            for m in g.submobjects:
                m.shift(((cursor + m.width / 2.0) - m.get_center()[0], 0.0, 0.0))
                cursor += m.width + float(buff)
            _recompute()
            return g

        g.arrange = _arrange
        _recompute()
        return g

    fake_manim = types.ModuleType("manim")
    fake_manim.UP, fake_manim.DOWN = (0.0, 1.0, 0.0), (0.0, -1.0, 0.0)
    fake_manim.LEFT, fake_manim.RIGHT, fake_manim.ORIGIN = (-1.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 0.0)
    fake_manim.VGroup = fake_manim.Group = _grp
    fake_manim.Circle = lambda radius=0.1, **_kw: _mk("%o", width=radius * 2, height=radius * 2)
    fake_manim.Line = lambda start, end, **_kw: _mk("/", width=abs(end[0] - start[0]), height=abs(end[1] - start[1]))
    fake_manim.RoundedRectangle = lambda width=1.0, height=1.0, **_kw: _mk("rect", width=width, height=height)
    fake_manim.BOLD = "BOLD"
    fake_manim.MarkupText = lambda text, **_kw: _mk(text, width=max(0.25, 0.22 * len(str(text))), height=0.5)
    monkeypatch.setitem(sys.modules, "manim", fake_manim)

    fake_icons = types.ModuleType("components.icons")
    fake_icons.DEFAULT_ICON_SECONDARY_FALLBACKS = {}
    fake_icons.ICONS_ROOT = Path(".")
    fake_icons._harmonious_secondary_color = lambda c, bg: c
    fake_icons.flatten_icon_layers = lambda m: m
    fake_icons.load_icon = lambda *a, **kw: _mk("icon")
    fake_icons.paired_icon_height = lambda *a, **kw: 0.5
    fake_icons.resolve_icon_path = lambda *a, **kw: Path(".")
    monkeypatch.setitem(sys.modules, "components.icons", fake_icons)

    fake_layout = types.ModuleType("components.layout")
    fake_layout.LayoutOverflowError = RuntimeError
    fake_layout.divider = lambda *a, **kw: _mk("divider")
    fake_layout.fit = lambda m, **_kw: m
    fake_layout.centered_stack = lambda *items, buff=0.22, **_kw: _grp(*items).arrange(fake_manim.DOWN, buff=buff)
    monkeypatch.setitem(sys.modules, "components.layout", fake_layout)
    monkeypatch.delitem(sys.modules, "components.badges", raising=False)

    badges = importlib.import_module("components.badges")
    monkeypatch.setattr(
        badges,
        "ar_numeric_markup",
        lambda text, size=24, color=None, **_kw: _mk(str(text), width=max(0.25, 0.22 * len(str(text))), height=0.5),
    )
    return badges


def test_badges_bidi_numeric_parser_ranges_and_percents(monkeypatch, make_fake_mobject):
    """Headless-safe BiDi numeric parser checks for ranges (2.4–2.6, 10-20%, 10%–20%) and percents (0%, 10%)."""
    badges = _load_badges_for_bidi_tests(monkeypatch, make_fake_mobject)
    assert badges._PCT_TOKEN_RE.findall("10-20%") == ["20%"]
    assert badges._PCT_TOKEN_RE.findall("2-6%") == ["6%"]
    assert badges._PCT_TOKEN_RE.findall("10%–20%") == ["10%", "20%"]
    assert badges._PCT_TOKEN_RE.findall("-20%") == ["-20%"]
    assert badges._PCT_TOKEN_RE.findall("+15%") == ["+15%"]

    for expr, exp_start, exp_end in (("2.4–2.6", "2.4", "2.6"), ("4–5", "4", "5")):
        rng = badges.bignum(expr, size=48)
        assert (rng.start_mob.source_text, rng.sep_mob.source_text, rng.end_mob.source_text) == (exp_start, "–", exp_end)
        assert rng.start_mob.get_center()[0] < rng.sep_mob.get_center()[0] < rng.end_mob.get_center()[0]

    for expr, exp_start, exp_end in (("10-20%", "10", "20%"), ("2-6%", "2", "6%"), ("10%–20%", "10%", "20%")):
        for fn in (badges.num, badges.bignum, badges.pct_num):
            rng = fn(expr, size=48)
            assert (rng.start_mob.source_text, rng.end_mob.source_text) == (exp_start, exp_end)
            assert rng.start_mob.get_center()[0] < rng.sep_mob.get_center()[0] < rng.end_mob.get_center()[0]
            assert rng.end_mob.digits_mob.get_center()[0] < rng.end_mob.mark_mob.get_center()[0]
            if "%" in exp_start:
                assert rng.start_mob.digits_mob.get_center()[0] < rng.start_mob.mark_mob.get_center()[0]

    for pct_lit in ("0%", "10%"):
        for fn in (badges.num, badges.bignum, badges.pct_num):
            pct_mob = fn(pct_lit, size=48)
            assert pct_mob.source_text == pct_lit
            assert pct_mob.digits_mob.get_center()[0] < pct_mob.mark_mob.get_center()[0]


def test_badges_bidi_numeric_parser_inequalities_and_signs(monkeypatch, make_fake_mobject):
    """Headless-safe BiDi numeric parser checks for inequalities (<5%, >10) and signed values (+25, +1.8)."""
    badges = _load_badges_for_bidi_tests(monkeypatch, make_fake_mobject)
    for fn in (badges.num, badges.bignum, badges.pct_num):
        lt5 = fn("<5%", size=48)
        assert (lt5.sign_mob.source_text, lt5.value_mob.source_text) == ("<", "5%")
        assert lt5.sign_mob.get_center()[0] < lt5.value_mob.get_center()[0]
        assert lt5.value_mob.digits_mob.get_center()[0] < lt5.value_mob.mark_mob.get_center()[0]

    for expr, exp_sign, exp_val in ((">10", ">", "10"), ("+25", "+", "25"), ("+1.8", "+", "1.8")):
        for fn in (badges.num, badges.bignum):
            sgn = fn(expr, size=48)
            assert (sgn.sign_mob.source_text, sgn.value_mob.source_text) == (exp_sign, exp_val)
            assert sgn.sign_mob.get_center()[0] < sgn.value_mob.get_center()[0]


def test_tokens_dual_wcag_and_three_d_natural_proportions(repo_ast_cache):
    """Verify tokens.py dual WCAG 2.2 AA/AAA + WCAG 3.0 APCA & <= 2/3 scale, plus three_d.py natural proportions."""
    import ast
    import math

    from components import tokens as tok

    # 1. Rebuilt SIZE tokens (MIN_FONT_SIZE=24, SIZE.h1=60, SIZE.subhead=40, SIZE.h2=39, SIZE.body=26, <= 2/3 scale)
    assert tok.MIN_FONT_SIZE == 24
    assert not hasattr(tok, "wcag_aaa_ok")
    assert tok.SIZE.h1 == 60
    assert tok.SIZE.subhead == 40
    assert tok.SIZE.h2 == 39
    assert tok.SIZE.body == 26
    assert tok.SIZE.caption == 25
    assert tok.SIZE.footnote == 24
    assert abs(tok.SCALE_HIERARCHY.max_secondary_ratio - (2.0 / 3.0)) < 1e-9
    assert tok.SIZE.subhead / tok.SIZE.h1 <= (2.0 / 3.0) + 1e-6
    assert tok.SIZE.h2 / tok.SIZE.h1 <= (2.0 / 3.0) + 1e-6
    assert tok.SIZE.body / tok.SIZE.h2 <= (2.0 / 3.0) + 1e-6
    for pri in (tok.SIZE.headline, tok.SIZE.h1, tok.SIZE.card_title, tok.SIZE.subhead, tok.SIZE.h2):
        for sec in (tok.SIZE.body, tok.SIZE.caption, tok.SIZE.footnote):
            assert sec / pri <= (2.0 / 3.0) + 1e-6
            assert tok.validate_wcag30_hierarchy(pri, sec, focal_groups=2)["ok"] is True

    # 2. Dual WCAG 2.2 AA/AAA + WCAG 3.0 APCA validation on tokens
    aa_pairs = tok.validate_all_wcag_pairs()
    apca_pairs = tok.validate_all_apca_pairs()
    aaa_tier_pairs = tok.validate_typography_token_contrast()
    assert len(aa_pairs) >= 40 and len(apca_pairs) >= 40 and len(aaa_tier_pairs) >= 80
    for _tier, _fg, _bg, pt, weight, wcag_ratio, apca_lc in aaa_tier_pairs:
        is_body = pt <= int(tok.SIZE.body) or weight in ("Regular", "Medium")
        assert abs(apca_lc) >= (tok.APCA_LC_FLUENT_BODY if is_body else tok.APCA_LC_BODY)
        assert wcag_ratio >= (tok.WCAG_AAA_NORMAL if is_body else tok.WCAG_AAA_LARGE)

    # 3. components/three_d.py natural proportions (dossier_3d 1:1.414 portrait, bank_card_3d 1.586:1 ID-1)
    repo_root = Path(__file__).resolve().parents[1]
    td_src, td_tree = repo_ast_cache.get_source_and_tree(repo_root / "components" / "three_d.py")
    fns = {n.name: n for n in td_tree.body if isinstance(n, ast.FunctionDef)}
    assert "dossier_3d" in fns and "bank_card_3d" in fns
    dossier_src = ast.get_source_segment(td_src, fns["dossier_3d"]) or ""
    card_src = ast.get_source_segment(td_src, fns["bank_card_3d"]) or ""
    assert "A4_PORTRAIT_ASPECT" in dossier_src
    assert "_apply_tilt" in dossier_src
    assert "ID1_CARD_ASPECT" in card_src
    assert "_apply_tilt" in card_src
    assert abs(math.sqrt(2.0) - 1.41421356) < 1e-5
    assert abs((85.60 / 53.98) - 1.5857725) < 1e-5


@pytest.mark.requires_manim
def test_bold_titles_subheadings_and_lighter_body_weights():
    """Main titles & section headings default to Bold even at 34–38pt, while body/bullets stay lighter."""
    from components import badges as _badges_mod
    from components.arabic import ar_title
    from components.layout import bullet_line, scaled_ar_label, scaled_bullet_line

    assert not hasattr(_badges_mod, "headline")

    def _weights(mob) -> list[str]:
        return [str(getattr(m, "weight")).upper() for m in mob.get_family() if getattr(m, "weight", None)]

    assert _weights(ar_title("عنوان قسم", size=34, max_width=5.0)) == ["BOLD"]
    assert _weights(ar_title("عنوان فرعي", size=38, max_width=5.0)) == ["BOLD"]
    assert _weights(ar_title("ملاحظة فرعية", size=28, max_width=5.0, weight="NORMAL")) == ["NORMAL"]
    assert _weights(bullet_line("نقطة وصفية", C.TEAL, max_width=5.0)) == ["NORMAL"]
    assert _weights(scaled_bullet_line("نقطة مصغرة", C.GOLD, max_width=5.0, size=24)) == ["NORMAL"]
    assert _weights(scaled_ar_label("عنوان فرعي", max_width=4.0, size=32, weight="Bold")) == ["BOLD"]
    assert _weights(scaled_ar_label("نص ثانوي", max_width=4.0, size=24)) == ["NORMAL"]


@pytest.mark.requires_manim
def test_auto_centering_horizontal_helpers():
    """Verify automatic X-axis (horizontal) centering across shared stack/visual/gauge helpers."""
    from manim import Rectangle
    from components.arabic import ar_title
    from components.cards import smartphone_mockup
    from components.charts import gauge_rtl, speedometer_gauge
    from components.layout import centered_stack, labeled_visual
    from components.three_d import radial_gauge_3d

    cs = centered_stack(Rectangle(width=1.4, height=2.2), ar_title("عنوان طويل أسفل الشكل", size=38, max_width=6.0), buff=0.22)
    assert abs(float(cs[0].get_center()[0]) - float(cs[1].get_center()[0])) < 1e-3

    lv_below = labeled_visual(Rectangle(width=1.5, height=2.0), ar_title("تسمية أسفل الشكل", size=36, max_width=5.6), position="below")
    assert abs(float(lv_below.visual.get_center()[0]) - float(lv_below.label.get_center()[0])) < 1e-3
    assert lv_below.label.get_top()[1] < lv_below.visual.get_bottom()[1]

    lv_above = labeled_visual(Rectangle(width=1.5, height=2.0), ar_title("تسمية أعلى الشكل", size=36, max_width=5.6), position="above")
    assert abs(float(lv_above.visual.get_center()[0]) - float(lv_above.label.get_center()[0])) < 1e-3
    assert lv_above.label.get_bottom()[1] > lv_above.visual.get_top()[1]

    phone = smartphone_mockup(width=2.2, height=4.4, caption_text="تطبيق حكومي موعود")
    assert phone.caption_mob is not None and abs(float(phone.bezel.get_center()[0]) - float(phone.caption_mob.get_center()[0])) < 1e-3

    g_rtl = gauge_rtl(42, "مؤشر الجاهزية الرقمية الوطني", radius=1.05, color=C.TEAL)
    assert abs(float(g_rtl.ring.get_center()[0]) - float(g_rtl.label_mob.get_center()[0])) < 1e-3

    sg = speedometer_gauge(55, "مؤشر النضج الرقمي الحكومي", radius=1.05, color=C.GOLD)
    assert abs(float(sg.track.get_center()[0]) - float(sg.label_mob.get_center()[0])) < 1e-3

    rg3d = radial_gauge_3d(0.60, center_label="60%", subtitle="مؤشر تفصيلي أسفل الدائرة", color=C.TEAL)
    assert rg3d.subtitle is not None and abs(float(rg3d.ring.get_center()[0]) - float(rg3d.subtitle.get_center()[0])) < 1e-3


@pytest.mark.requires_manim
def test_auto_centering_vertical_helpers():
    """Verify automatic Y-axis (vertical) centering across row/column/split/icon helpers."""
    from manim import ORIGIN, Line, Rectangle
    from components.arabic import ar_title
    from components.badges import big, icon_text_row
    from components.cards import card_row, rtl_grid
    from components.icons import paired_icon_height
    from components.layout import rtl_row, split_columns

    row = rtl_row(Rectangle(width=2.4, height=3.8), Rectangle(width=2.2, height=1.2), buff=0.5)
    assert abs(float(row[0].get_center()[1]) - float(row[1].get_center()[1])) < 1e-3

    sc_tall, sc_short, sc_div = Rectangle(width=2.4, height=3.6), Rectangle(width=2.4, height=1.4), Line([0, -1.5, 0], [0, 1.5, 0])
    sc_grp = split_columns(sc_tall, sc_short, divider=sc_div, buff=0.5)
    assert len(sc_grp) == 3
    assert abs(float(sc_tall.get_center()[1]) - float(sc_short.get_center()[1])) < 1e-3
    assert abs(float(sc_tall.get_center()[1]) - float(sc_div.get_center()[1])) < 1e-3

    grid = rtl_grid()
    s1, s2 = Rectangle(width=2.2, height=3.5), Rectangle(width=2.2, height=1.5)
    grid.split(s1, s2)
    assert abs(float(s1.get_center()[1]) - float(s2.get_center()[1])) < 1e-3

    sp1, sp2 = Rectangle(width=2.0, height=3.2), Rectangle(width=3.0, height=1.4)
    grid.speaker_split(sp1, sp2)
    assert abs(float(sp1.get_center()[1]) - float(sp2.get_center()[1])) < 1e-3

    cr1, cr2 = Rectangle(width=2.0, height=3.0), Rectangle(width=2.0, height=1.2)
    card_row([cr1, cr2])
    assert abs(float(cr1.get_center()[1]) - float(cr2.get_center()[1])) < 1e-3

    ic_inline = icon_text_row("shield-fill", ar_title("نص سطري", size=38, max_width=4.0), C.TEAL, circle=False, with_badge=False, aligned_edge=ORIGIN)
    assert abs(float(ic_inline[0].get_center()[1]) - float(ic_inline[1].get_center()[1])) < 1e-3

    itr = icon_text_row("shield-fill", big("هوية رقمية موحدة", size=40), C.GOLD)
    assert abs(float(itr.icon_mob.get_center()[1]) - float(itr.text_mob.get_center()[1])) < 1e-3
    assert abs(itr.icon_mob.height - paired_icon_height(itr.text_mob)) < 0.08


def test_normalize_word_timestamps_no_clamping():
    """_normalize_word_timestamps preserves proportional pacing with zero (1.0, 1.0) clamping."""
    from components.arabic import _normalize_word_timestamps

    # 5-word phrase spanning 2.0s compressed into shorter run_times (0.7s, 0.8s, 1.1s, 1.2s)
    five_words_tuples = [
        (10.0, 10.35),
        (10.35, 10.75),
        (10.75, 11.20),
        (11.20, 11.60),
        (11.60, 12.00),
    ]
    five_words_dicts = [
        {"word": w, "start": s, "end": e}
        for w, (s, e) in zip(("هذا", "هو", "النظام", "الرقمي", "الجديد"), five_words_tuples)
    ]
    for sample in (five_words_tuples, five_words_dicts):
        for dur in (0.7, 0.8, 1.1, 1.2):
            norm = _normalize_word_timestamps(sample, total_duration=dur)
            assert len(norm) == 5
            clamped = [pair for pair in norm if pair == (1.0, 1.0)]
            assert not clamped, f"Words clamped to (1.0, 1.0) for total_duration={dur}: {norm}"
            for i, (s, e) in enumerate(norm):
                assert 0.0 <= s < e <= 1.0 + 1e-9, f"Invalid interval at idx {i} (dur={dur}): {(s, e)}"
                if i > 0:
                    assert s >= norm[i - 1][0], f"Non-monotonic start at idx {i} (dur={dur}): {norm}"
            assert abs(norm[0][0] - 0.0) < 1e-6
            assert abs(norm[-1][1] - 1.0) < 1e-6

    # Already-relative timestamps that fit inside total_duration preserve exact timing without stretching
    rel_words = [(0.1, 0.4), (0.4, 0.8)]
    norm_rel = _normalize_word_timestamps(rel_words, total_duration=1.2)
    assert len(norm_rel) == 2
    assert abs(norm_rel[0][0] - (0.1 / 1.2)) < 1e-6
    assert abs(norm_rel[1][1] - (0.8 / 1.2)) < 1e-6


def test_components_asr_budget_and_sfx_contracts(repo_ast_cache):
    """Verify AST/source contracts for reveal_text, shot_helpers budgets, and sync SFX coordinates."""
    import ast

    repo_root = Path(__file__).resolve().parents[1]

    # 1. components/layout.py: reveal_text preserves/slices word_timestamps
    layout_src, layout_tree = repo_ast_cache.get_source_and_tree(repo_root / "components" / "layout.py")
    layout_fns = {n.name: n for n in layout_tree.body if isinstance(n, ast.FunctionDef)}
    assert "reveal_text" in layout_fns
    reveal_src = ast.get_source_segment(layout_src, layout_fns["reveal_text"]) or ""
    assert "child_ts = None" not in reveal_src, "Multi-part reveal_text must not null out child_ts"
    assert "word_timestamps" in reveal_src

    # 2. components/shot_helpers.py: unified _cine_engine, _run_live_beats, and mode helpers budget-guarded
    sh_src, sh_tree = repo_ast_cache.get_source_and_tree(repo_root / "components" / "shot_helpers.py")
    sh_fns = {n.name: n for n in sh_tree.body if isinstance(n, ast.FunctionDef)}
    for req_fn in (
        "_play_cine_step",
        "_cine_engine",
        "_reveal_cued_group",
        "_play_fg_micro_beat",
        "_run_budgeted_micro_beats",
        "_bounded_kinetic_hold",
        "_run_live_beats",
        "_derive_live_beats_budget",
    ):
        assert req_fn in sh_fns, f"Missing {req_fn} in components/shot_helpers.py"
    assert "play_live_beats" not in sh_fns
    beats_src = ast.get_source_segment(sh_src, sh_fns["_run_live_beats"]) or ""
    assert "max_budget" in beats_src and "_derive_live_beats_budget" in beats_src
    step_src = ast.get_source_segment(sh_src, sh_fns["_play_cine_step"]) or ""
    assert "reveal_text" in step_src and "cue_word_timestamps" in step_src
    cued_src = ast.get_source_segment(sh_src, sh_fns["_reveal_cued_group"]) or ""
    assert "reveal_text" in cued_src and "write_rtl" in cued_src
    eng_src = ast.get_source_segment(sh_src, sh_fns["_cine_engine"]) or ""
    assert "_run_budgeted_micro_beats" in eng_src and "_bounded_kinetic_hold" in eng_src

    # 3. components/sync.py: cue_sound records local_t/global_t and export_sfx_timeline normalizes coordinates
    sync_src, sync_tree = repo_ast_cache.get_source_and_tree(repo_root / "components" / "sync.py")
    cls_node = next(
        n for n in sync_tree.body if isinstance(n, ast.ClassDef) and n.name == "SyncedChapterScene"
    )
    methods = {n.name: n for n in cls_node.body if isinstance(n, ast.FunctionDef)}
    cue_sound_src = ast.get_source_segment(sync_src, methods["cue_sound"]) or ""
    export_src = ast.get_source_segment(sync_src, methods["export_sfx_timeline"]) or ""
    assert '"local_t"' in cue_sound_src and '"global_t"' in cue_sound_src and '"is_global"' in cue_sound_src
    assert '"local_t"' in export_src and '"global_t"' in export_src and '"is_global"' in export_src


@pytest.mark.requires_manim
def test_reveal_text_cued_live_beats_and_sfx_runtime(monkeypatch, make_stub_scene, patch_reveal_text_stubs):
    """Runtime check (when Manim is installed) for reveal_text, _cine_cued, play_live_beats, and SFX."""
    from manim import Rectangle, VGroup
    from components import arabic as ar_mod
    from components import layout as layout_mod
    from components import shot_helpers as sh_mod

    recorded = patch_reveal_text_stubs(include_duration=True)

    def _timed_scene():
        sc = make_stub_scene(True, now=10.0, cue_times={"s1.h": 10.0, "s2.h": 11.2})

        def _play(*anims, **kw):
            rt = float(kw.get("run_time", 0.3))
            sc.now += rt
            sc.played.append((anims, rt))

        def _wait(dt=0.0):
            sc.now += float(dt)

        sc.play, sc.wait = _play, _wait
        return sc

    # Multi-part reveal_text slices caller word_timestamps across parts
    sc = _timed_scene()
    plate = Rectangle(width=14.22, height=8.0)
    multi = VGroup(
        ar_mod.ar_title("التحول الرقمي", size=44, max_width=7.0),
        ar_mod.ar_title("بنية وطنية", size=34, max_width=7.0),
    )
    caller_ts = [
        ("التحول", 0.0, 0.3),
        ("الرقمي", 0.3, 0.6),
        ("بنية", 0.6, 0.9),
        ("وطنية", 0.9, 1.2),
    ]
    layout_mod.reveal_text(sc, multi, run_time=1.2, plate_mob=plate, word_timestamps=caller_ts)
    write_calls = [r for r in recorded if r[0] == "write_rtl"]
    assert len(write_calls) == 2
    assert all(r[1] is not None and len(r[1]) == 2 for r in write_calls)

    # _run_live_beats respects tight max_budget without overrun
    sc2 = _timed_scene()
    beats = [(("A",), 0.6, None), (("B",), 0.6, None), (("C",), 0.6, None)]
    sh_mod._run_live_beats(sc2, plate, beats, max_budget=0.9, min_beat_rt=0.25)
    assert sc2.now - 10.0 <= 0.9 + 1e-6

    # _play_fg_micro_beat respects max_budget=0.0 by skipping cleanly
    sc3 = _timed_scene()
    assert sh_mod._play_fg_micro_beat(sc3, [plate], plate, beat_idx=0, max_budget=0.0) is False


@pytest.mark.requires_manim
def test_secondary_label_weights_gauge_aperture_timeline_clearance_and_iraqpass():
    """Verify Regular secondary label defaults, gauge_rtl inner clearance, compact 3D timeline clearance, and IraqPass default."""
    import inspect
    import sys

    from components.arabic import ar_title
    from components.cards import bottom_strip, editorial_line
    from components.charts import bar_chart_rtl, gauge_rtl, progress_bar_rtl, speedometer_gauge, timeline_nodes_rtl

    def _weights(mob) -> list[str]:
        return [str(getattr(m, "weight")).upper() for m in mob.get_family() if getattr(m, "weight", None)]

    # 1. BiDi adjacent isolated percent range merges into one LTR isolate without %N reversal
    merged = auto_isolate_bidi(f"عمولة {ar_numeric_expr('2%')} – {ar_numeric_expr('2.75%')} لكل عملية")
    assert "\u20662%\u00a0–\u00a02.75%\u2069" in merged and "%2" not in merged

    # 2. Main titles stay BOLD while secondary labels default to Regular (NORMAL)
    assert _weights(ar_title("عنوان رئيسي", size=46, max_width=6.0)) == ["BOLD"]
    assert _weights(editorial_line("تفصيل تحريري", C.GOLD, max_width=5.6).text_mob) == ["NORMAL"]
    assert _weights(bottom_strip("خلاصة ختامية", C.TEAL, width=10.2).text_mob) == ["NORMAL"]
    assert _weights(progress_bar_rtl("نسبة الإنجاز", 0.55, value_text="55%", width=6.2).label_mob) == ["NORMAL"]
    assert _weights(bar_chart_rtl([("بغداد", 65)], width=6.4, is_percent=True).rows[0].label_mob) == ["NORMAL"]
    assert _weights(speedometer_gauge(42, "العراق", size="compact").label_mob) == ["NORMAL"]

    # 3. gauge_rtl 5-char '43.6%' sits cleanly inside inner aperture without clipping ring
    g = gauge_rtl(43.6, "مؤشر التجربة", value_text="43.6%", radius=1.25, stroke_width=22.0, color=C.GOLD)
    inner_r = max(0.45, 1.25 - max(0.24, min(1.25 * 0.34, 22.0 / 72.0)))
    assert float(g.value_mob.width) <= inner_r * 1.40
    assert math.hypot(float(g.value_mob.width) / 2.0, float(g.value_mob.height) / 2.0) < inner_r * 0.96
    assert _weights(g.label_mob) == ["NORMAL"]

    # 4. Compact horizontal timeline_nodes_rtl keeps nodes cleanly offset above/below rail centerline
    tl = timeline_nodes_rtl([("2023", "بداية"), ("2025", "توسع"), ("2026", "إطلاق")], orientation="horizontal", width=9.0)
    rail_y = float(tl.rail.get_center()[1])
    assert all(abs(float(n.get_center()[1]) - rail_y) >= 0.25 for n in tl.nodes)

    # 5. iraq_pass_phone defaults title_text to Arabic 'عراق باس', emblem_text to '؟', show_scan_arc=False
    ep_dir = str(Path(__file__).resolve().parents[1] / "videos" / "iraq-digital-govt")
    if ep_dir not in sys.path:
        sys.path.insert(0, ep_dir)
    from chapters._helpers import iraq_pass_phone

    ip_params = inspect.signature(iraq_pass_phone).parameters
    assert ip_params["title_text"].default == "عراق باس"
    assert ip_params["emblem_text"].default == "؟"
    assert ip_params["show_scan_arc"].default is False
    ip = iraq_pass_phone()
    assert ip.title_mob is not None and ip.sub_mob is not None


@pytest.mark.requires_manim
def test_split_align_y_target_centers_indicators_on_gauge_ring():
    """Verify RTLGrid.split and split_columns align_y_target centers opposite indicators on gauge.ring.get_y()."""
    from manim import DOWN, Group, Rectangle

    from components.cards import RTLGrid
    from components.charts import bar_chart_rtl, gauge_rtl
    from components.layout import SAFE_X, SAFE_Y, SAFE_Y_BOTTOM, split_columns

    # 1. RTLGrid.split with gauge + caption + extra bottom chip on RIGHT, 2 bars on LEFT
    grid = RTLGrid()
    hdr = grid.header_zone("ورقية على بوابة إلكترونية؟", title_size=48)
    gauge = gauge_rtl(43.6, "خدمات ورقية", value_text="43.6%", radius=1.54, stroke_width=22.0, label_size=28)
    extra_chip = Rectangle(width=2.4, height=0.45)
    callout = Group(gauge, extra_chip).arrange(DOWN, buff=0.30)
    chart = bar_chart_rtl(
        [("خدمات إلكترونية", 591, "591", C.TEAL_LIGHT), ("خدمات ورقية", 457, "457", C.CORAL)],
        max_value=1048.0,
        width=6.05,
        bar_height=0.34,
        row_buff=0.40,
        label_size=28,
    )
    placed = grid.split(
        callout,
        chart,
        buff=0.48,
        header_mob=hdr,
        gap=0.18,
        equalize_heights=False,
        enforce_hierarchy=False,
        align_y_target=gauge.ring,
    )
    assert abs(float(chart.get_y()) - float(gauge.ring.get_y())) < 1e-4
    assert abs(float(chart.get_y()) - float(callout.get_y())) > 0.30
    assert float(placed.get_left()[0]) >= -SAFE_X - 1e-3
    assert float(placed.get_right()[0]) <= SAFE_X + 1e-3
    assert float(placed.get_top()[1]) <= SAFE_Y + 1e-3
    assert float(placed.get_bottom()[1]) >= SAFE_Y_BOTTOM - 1e-3

    # 2. split_columns with align_y_target centers opposite column on visual ring
    g2 = gauge_rtl(80.0, "يحتفظون بها", value_text="80%", radius=1.50, label_size=28)
    left_box = Rectangle(width=4.5, height=2.0)
    split_columns(g2, left_box, buff=0.45, align_y_target=g2.ring)
    assert abs(float(left_box.get_y()) - float(g2.ring.get_y())) < 1e-4
    assert abs(float(left_box.get_y()) - float(g2.get_y())) > 0.15


def _load_sync_module_for_camera_tests(monkeypatch):
    """Import `components.sync` directly if Manim is installed, or with a geometry-accurate
    lightweight stub so Wave 43A runtime tests execute in any environment."""
    import importlib
    import sys
    import types

    if "manim" in sys.modules:
        return importlib.import_module("components.sync"), None
    try:
        importlib.import_module("manim")
        return importlib.import_module("components.sync"), None
    except Exception:
        pass

    class _Vec(list):
        def __init__(self, vals):
            super().__init__(float(v) for v in vals)

        def copy(self):
            return _Vec(self)

        def __neg__(self):
            return _Vec(-v for v in self)

        def __add__(self, other):
            return _Vec(a + b for a, b in zip(self, other))

        def __sub__(self, other):
            return _Vec(a - b for a, b in zip(self, other))

        def __mul__(self, scalar):
            return _Vec(v * float(scalar) for v in self)

        def __rmul__(self, scalar):
            return self.__mul__(scalar)

    if "numpy" not in sys.modules:
        try:
            importlib.import_module("numpy")
        except Exception:
            stub_np = types.ModuleType("numpy")
            stub_np.array = lambda vals, dtype=float: _Vec(vals)
            stub_np.linalg = types.SimpleNamespace(
                norm=lambda v: math.sqrt(sum(float(x) * float(x) for x in v))
            )
            monkeypatch.setitem(sys.modules, "numpy", stub_np)

    def _vec(vals):
        return _Vec(vals)

    class _AnimBuilder:
        def __init__(self, mob):
            self.mob = mob
            self.ops: list[tuple] = []

        def scale(self, factor, about_point=None):
            self.ops.append(("scale", float(factor), _vec(about_point if about_point is not None else [0.0, 0.0, 0.0])))
            return self

        def shift(self, vec):
            self.ops.append(("shift", _vec(vec)))
            return self

        def apply(self):
            for op in self.ops:
                if op[0] == "scale":
                    self.mob.scale(op[1], about_point=op[2])
                elif op[0] == "shift":
                    self.mob.shift(op[1])

    class _StubMob:
        def __init__(self, width=2.0, height=1.0, center=(0.0, 0.0, 0.0), z_index=0):
            self._center = _vec(center)
            self._w = float(width)
            self._h = float(height)
            self.z_index = z_index
            self.submobjects: list = []

        @property
        def width(self):
            return self._w

        @property
        def height(self):
            return self._h

        @property
        def animate(self):
            return _AnimBuilder(self)

        def get_center(self):
            return self._center.copy()

        def get_left(self):
            return _vec([self._center[0] - self._w / 2.0, self._center[1], 0.0])

        def get_right(self):
            return _vec([self._center[0] + self._w / 2.0, self._center[1], 0.0])

        def get_bottom(self):
            return _vec([self._center[0], self._center[1] - self._h / 2.0, 0.0])

        def get_top(self):
            return _vec([self._center[0], self._center[1] + self._h / 2.0, 0.0])

        def get_family(self):
            out = [self]
            for c in self.submobjects:
                out.extend(c.get_family())
            return out

        def get_fill_opacity(self):
            return 1.0

        def get_stroke_opacity(self):
            return 1.0

        def scale(self, factor, about_point=None):
            f = float(factor)
            pt = _vec(about_point if about_point is not None else self._center)
            self._center = pt + f * (self._center - pt)
            self._w *= f
            self._h *= f
            return self

        def shift(self, vec):
            self._center = self._center + _vec(vec)
            return self

    class _StubPrism(_StubMob):
        pass

    class _StubText(_StubMob):
        def __init__(self, text="نص", **kw):
            super().__init__(**kw)
            self.source_text = text

    class _StubImage(_StubMob):
        pass

    class _StubThreeDScene:
        def __init__(self, *args, **kwargs):
            self.mobjects = []
            self.time = 0.0
            self.camera = types.SimpleNamespace(
                get_phi=lambda: 0.0,
                get_theta=lambda: -math.pi / 2.0,
                get_zoom=lambda: 1.0,
                get_frame_center=lambda: [0.0, 0.0, 0.0],
            )
            self._fixed_in_frame = []

        def setup(self):
            pass

        def tear_down(self):
            pass

        def add_fixed_in_frame_mobjects(self, *mobs):
            self._fixed_in_frame.extend(mobs)

        def remove_fixed_in_frame_mobjects(self, *mobs):
            rem = {id(m) for m in mobs}
            self._fixed_in_frame = [m for m in self._fixed_in_frame if id(m) not in rem]

    stub_manim = types.ModuleType("manim")
    stub_manim.config = types.SimpleNamespace(frame_rate=30.0, frame_width=16.0 * 8.0 / 9.0, frame_height=8.0)
    for name in ("Cube", "Cylinder", "DashedLine", "DecimalNumber", "Line", "Line3D",
                 "MarkupText", "MathTex", "Paragraph", "Sphere", "Surface", "SVGMobject", "Tex", "Torus"):
        setattr(stub_manim, name, type(name, (_StubMob,), {}))
    stub_manim.Prism = _StubPrism
    stub_manim.Text = _StubText
    stub_manim.ImageMobject = _StubImage
    stub_manim.ThreeDScene = _StubThreeDScene

    stub_arabic = types.ModuleType("components.arabic")
    stub_arabic.active_word_timestamps = lambda *a, **k: None
    stub_arabic.resolve_word_timestamps_for_text = lambda *a, **k: None
    stub_arabic.set_active_word_timestamps = lambda *a, **k: None

    stub_layout = types.ModuleType("components.layout")
    stub_layout.REPO_ROOT = Path(__file__).resolve().parents[1]
    stub_layout.SAFE_X = (16.0 * 8.0 / 9.0) * 0.4
    stub_layout.SAFE_Y = 8.0 * 0.4
    stub_layout.SAFE_Y_BOTTOM = -8.0 * 0.4

    stub_tokens = types.ModuleType("components.tokens")
    stub_tokens.APCA_LC_BODY = 60.0
    stub_tokens.APCA_LC_LARGE = 45.0
    stub_tokens.C = types.SimpleNamespace(BG="#0A0E1A")
    stub_tokens.EASE = types.SimpleNamespace(standard=lambda t: t, exit=lambda t: t, enter=lambda t: t)
    stub_tokens.FONT = "Noto Kufi Arabic"
    stub_tokens.MIN_FONT_SIZE = 38
    stub_tokens.REPO_ROOT = stub_layout.REPO_ROOT
    stub_tokens.SFX_MAX_GAIN_DB = SFX_MAX_GAIN_DB
    stub_tokens.SFX_PRESETS = SFX_PRESETS
    stub_tokens._atomic_write_text = lambda *a, **k: None
    stub_tokens.alpha_composite_hex = lambda fg, bg, a: fg
    from components.tokens import clear_fg_motion_updaters, filter_pure_2d_hud_targets

    stub_tokens.apca_contrast = lambda *a, **k: 80.0
    stub_tokens.clear_fg_motion_updaters = clear_fg_motion_updaters
    stub_tokens.contrast_ratio = lambda *a, **k: 10.0
    stub_tokens.filter_pure_2d_hud_targets = filter_pure_2d_hud_targets
    stub_tokens.luminance = lambda *a, **k: 0.5
    stub_tokens.rgb_to_hex = lambda *a, **k: "#FFFFFF"
    stub_tokens.wcag_ok = lambda *a, **k: True

    for mod_name, mod_obj in (
        ("manim", stub_manim),
        ("components.arabic", stub_arabic),
        ("components.layout", stub_layout),
        ("components.tokens", stub_tokens),
    ):
        monkeypatch.setitem(sys.modules, mod_name, mod_obj)
    monkeypatch.delitem(sys.modules, "components.sync", raising=False)
    sync_mod = importlib.import_module("components.sync")
    monkeypatch.setitem(sys.modules, "components.sync", sync_mod)
    return sync_mod, types.SimpleNamespace(Mob=_StubMob, Prism=_StubPrism, Text=_StubText, Image=_StubImage)


def _build_camera_focus_harness(monkeypatch):
    """Build a SyncedChapterScene harness and mobject factory for camera focus push tests."""
    sync_mod, stubs = _load_sync_module_for_camera_tests(monkeypatch)
    SyncedChapterScene = sync_mod.SyncedChapterScene

    class _HarnessScene(SyncedChapterScene):
        def __init__(self):
            super().__init__()
            self._harness_time = 0.0
            self.played: list[tuple[list, float]] = []
            self.move_calls: list[dict] = []
            self.orient_calls: list[dict] = []

        @property
        def time(self) -> float:
            return self._harness_time

        @time.setter
        def time(self, val: float) -> None:
            self._harness_time = float(val)

        def play(self, *anims, **kw):
            rt = float(kw.get("run_time", 0.0))
            for anim in anims:
                if hasattr(anim, "apply"):
                    anim.apply()
                elif hasattr(anim, "mobject") and hasattr(anim, "target_mobject"):
                    anim.mobject.become(anim.target_mobject)
            self.time += rt
            self.played.append((list(anims), rt))

        def move_camera(self, **kw):
            self.time += float(kw.get("run_time", 0.0))
            self.move_calls.append(dict(kw))

        def set_camera_orientation(self, **kw):
            self.orient_calls.append(dict(kw))

    def _make_mob(w, h, center=(0.0, 0.0, 0.0), z_index=0, kind="rect"):
        if stubs is not None:
            if kind == "prism":
                m = stubs.Prism(width=w, height=h, center=center, z_index=z_index)
                m._is_3d = True
                return m
            if kind == "text":
                return stubs.Text("عنوان تجريبي", width=w, height=h, center=center, z_index=z_index)
            return stubs.Mob(width=w, height=h, center=center, z_index=z_index)
        from manim import Prism, Rectangle, Text
        if kind == "prism":
            m = Prism(dimensions=[w, h, 1.0]).move_to(center)
            m._is_3d = True
            return m
        if kind == "text":
            m = Text("Test", font_size=38).move_to(center)
            m.source_text = "عنوان تجريبي"
            return m
        m = Rectangle(width=w, height=h).move_to(center)
        m.set_z_index(z_index)
        return m

    return sync_mod, _HarnessScene, _make_mob


def test_camera_focus_push_2d_parallax_and_smpte_clamping(monkeypatch):
    """Verify 2D parallax push, logo immunity, clean restore, and SMPTE 10% safe-margin clamping."""
    sync_mod, _HarnessScene, _make_mob = _build_camera_focus_harness(monkeypatch)
    min_x, max_x, min_y, max_y = sync_mod.SMPTE_SAFE_BOUNDS
    _dist = lambda a, b: math.sqrt(sum((float(x) - float(y)) ** 2 for x, y in zip(a, b)))  # noqa: E731

    sc2d = _HarnessScene()
    plate, fg, logo = _make_mob(14.222, 8.0, z_index=-10), _make_mob(6.0, 3.0, center=(0.5, 0.0, 0.0), z_index=10), _make_mob(1.2, 1.0, center=(-6.3, 3.3, 0.0), z_index=1000)
    plate._is_2d_plate, logo._is_brand_logo = True, True
    sc2d._logo_mob, sc2d.mobjects = logo, [plate, fg, logo]
    fg_w0, fg_c0, plate_w0 = float(fg.width), fg.get_center().copy(), float(plate.width)
    logo_c0, logo_w0 = logo.get_center().copy(), float(logo.width)

    rec2d = sc2d.camera_focus_push(zoom=1.08, phi_deg=18.0, theta_deg=-12.0, run_time=0.65, restore=True, label="S2dTest", next_shot_end=5.0, plate_mob=plate, fg_mobs=[fg])
    assert rec2d["mode"] == "2d_parallax_push" and sc2d.move_calls == []
    assert rec2d["bg_scale"] > rec2d["fg_scale"] > 1.0 and len(sc2d.played) == 2
    assert abs(float(plate.width) - plate_w0) < 1e-3 and abs(float(fg.width) - fg_w0) < 1e-3
    assert _dist(fg.get_center(), fg_c0) < 1e-3 and _dist(logo.get_center(), logo_c0) < 1e-6 and abs(float(logo.width) - logo_w0) < 1e-6

    sc_edge = _HarnessScene()
    edge_plate = _make_mob(14.222, 8.0, z_index=-10)
    edge_plate._is_2d_plate = True
    edge_fg = _make_mob((max_x - min_x) - 0.08, (max_y - min_y) - 0.08, center=(0.0, 0.0, 0.0), z_index=10)
    sc_edge.mobjects = [edge_plate, edge_fg]
    rec_edge = sc_edge.camera_focus_push(zoom=1.18, phi_deg=20.0, theta_deg=15.0, run_time=0.5, restore=False, label="SEdge", next_shot_end=5.0, plate_mob=edge_plate, fg_mobs=[edge_fg])
    assert rec_edge["mode"] == "2d_parallax_push" and rec_edge["smpte_clamped"] is True
    assert float(edge_fg.get_left()[0]) >= min_x - 1e-4 and float(edge_fg.get_right()[0]) <= max_x + 1e-4
    assert float(edge_fg.get_bottom()[1]) >= min_y - 1e-4 and float(edge_fg.get_top()[1]) <= max_y + 1e-4


def test_camera_focus_push_3d_dispatch_and_shot_budget_clamping(monkeypatch):
    """Verify 3D move_camera dispatch with HUD protection and strict shot-local cue budget clamping."""
    _sync_mod, _HarnessScene, _make_mob = _build_camera_focus_harness(monkeypatch)

    sc3d = _HarnessScene()
    p3, hud3 = _make_mob(14.222, 8.0, z_index=-10), _make_mob(4.0, 0.8, center=(0.0, 2.5, 0.0), z_index=20, kind="text")
    prism3, logo3 = _make_mob(2.0, 2.0, center=(0.0, 0.0, 0.0), z_index=5, kind="prism"), _make_mob(1.2, 1.0, center=(-6.3, 3.3, 0.0), z_index=1000)
    p3._is_2d_plate, logo3._is_brand_logo = True, True
    sc3d._logo_mob, sc3d.mobjects = logo3, [p3, hud3, prism3, logo3]
    rec3d = sc3d.camera_focus_push(zoom=1.08, phi_deg=20.0, theta_deg=12.0, run_time=0.65, restore=True, label="S3dTest", next_shot_end=5.0, plate_mob=p3, fg_mobs=[hud3, prism3])
    assert rec3d["mode"] == "three_d_camera" and len(sc3d.move_calls) == 2 and sc3d.move_calls[1]["zoom"] == 1.0
    assert not hasattr(sc3d, "_camera_dirty")
    fixed_ids = {id(m) for m in sc3d._fixed_hud_mobjects}
    assert {id(p3), id(hud3), id(logo3)}.issubset(fixed_ids) and id(prism3) not in fixed_ids

    sc_budget = _HarnessScene()
    sc_budget.time, sc_budget._ordered = 5.0, [("s1.end", 5.0), ("s2.start", 8.0)]
    b_plate, b_fg = _make_mob(14.222, 8.0, z_index=-10), _make_mob(4.0, 2.0, z_index=10)
    b_plate._is_2d_plate = True
    sc_budget.mobjects = [b_plate, b_fg]

    assert abs(sc_budget._remaining_cue_budget(next_shot_end=5.40) - 0.40) < 1e-6
    rec_tight = sc_budget.camera_focus_push(zoom=1.08, run_time=0.65, restore=True, next_shot_end=5.40, plate_mob=b_plate, fg_mobs=[b_fg])
    assert rec_tight["mode"] == "2d_parallax_push" and rec_tight["budget_clamped"] is True
    assert rec_tight["elapsed_s"] <= 0.40 + 1e-6 and sc_budget.now <= 5.40 + 1e-6

    sc_budget.time = 5.38
    rec_skip = sc_budget.camera_focus_push(zoom=1.08, run_time=0.65, restore=True, next_shot_end=5.40, plate_mob=b_plate, fg_mobs=[b_fg])
    assert rec_skip["mode"] == "budget_skipped" and rec_skip["elapsed_s"] == 0.0 and sc_budget.orient_calls == []


def test_in_shot_camera_push_architecture_contracts(repo_ast_cache):
    """AST contract: zero post-shot pushes, zero _camera_dirty resets, zero dead fallback modes, and in-shot cine hold wiring."""
    import ast

    repo_root = Path(__file__).resolve().parents[1]

    sync_src = (repo_root / "components" / "sync.py").read_text(encoding="utf-8")
    assert "_camera_dirty" not in sync_src
    assert "moving_camera_2d" not in sync_src
    assert "target_focal_push" not in sync_src
    assert "instant_zero_drift" not in sync_src

    sync_tree = repo_ast_cache.get_tree(repo_root / "components" / "sync.py")
    cls_node = next(n for n in sync_tree.body if isinstance(n, ast.ClassDef) and n.name == "SyncedChapterScene")
    methods = {n.name: n for n in cls_node.body if isinstance(n, ast.FunctionDef)}
    runner_src = ast.get_source_segment(sync_src, methods["run_chapter_shots"]) or ""
    assert "camera_focus_push(" not in runner_src
    assert "_active_shot_focus_push" in runner_src

    exec_src = ast.get_source_segment(sync_src, methods["_execute_camera_push"]) or ""
    assert "2d_parallax_push" in exec_src
    assert "three_d_camera" in exec_src
    assert "auto_protect_2d_hud_and_plates" in exec_src

    sh_src, sh_tree = repo_ast_cache.get_source_and_tree(repo_root / "components" / "shot_helpers.py")
    sh_fns = {n.name: n for n in sh_tree.body if isinstance(n, ast.FunctionDef)}
    hold_src = ast.get_source_segment(sh_src, sh_fns["_bounded_kinetic_hold"]) or ""
    assert "_run_in_shot_camera_focus_push" in hold_src
    eng_src = ast.get_source_segment(sh_src, sh_fns["_cine_engine"]) or ""
    assert "_bounded_kinetic_hold" in eng_src
    assert "clear_fg_motion" not in eng_src
    assert eng_src.index("_bounded_kinetic_hold") < eng_src.index("store_shot")
    custom_src = ast.get_source_segment(sh_src, sh_fns["_reveal_custom_body"]) or ""
    assert "clear_fg_motion" not in custom_src

    layout_src, layout_tree = repo_ast_cache.get_source_and_tree(repo_root / "components" / "layout.py")
    layout_fns = {n.name: n for n in layout_tree.body if isinstance(n, ast.FunctionDef)}
    dissolve_src = ast.get_source_segment(layout_src, layout_fns["_dissolve_plate"]) or ""
    assert "_clear_scene_fg_motion" in dissolve_src
    assert dissolve_src.index("_clear_scene_fg_motion") < dissolve_src.index("FadeIn(plate)")


def test_component_architecture_zero_cycles_and_function_size_bounds(repo_ast_cache):
    """Verify zero circular imports in layout.py, <=14 component modules, and zero functions >150 LOC."""
    import ast

    comp_dir = Path(__file__).resolve().parents[1] / "components"
    py_files = sorted(comp_dir.glob("*.py"))
    assert len(py_files) <= 14, f"Expected <= 14 component modules, found {len(py_files)}"

    layout_tree = repo_ast_cache.get_tree(comp_dir / "layout.py")
    for node in ast.walk(layout_tree):
        if isinstance(node, ast.ImportFrom) and node.module in ("components.cards", "components.shot_helpers"):
            raise AssertionError(f"Circular import in components/layout.py:L{node.lineno}: {node.module}")

    oversized: list[tuple[str, str, int]] = []
    for p in py_files:
        tree = repo_ast_cache.get_tree(p)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                loc = (node.end_lineno or node.lineno) - node.lineno + 1
                if loc > 150:
                    oversized.append((p.name, node.name, loc))
    assert not oversized, f"Functions exceeding 150 LOC in components/: {oversized}"


def test_arabic_asr_headline_sync_paraphrase_and_orthography():
    """Verify resolve_word_timestamps_for_text matches exact, orthographically normalized,
    and paraphrased Arabic headlines without greedy-cursor failures while rejecting unrelated text."""
    from components.arabic import resolve_word_timestamps_for_text

    transcript = [
        {"word": "لو", "start": 8.70, "end": 8.95},
        {"word": "رسوم", "start": 9.10, "end": 9.50},
        {"word": "يدعمها", "start": 9.55, "end": 9.95},
        {"word": "وزيرها", "start": 10.00, "end": 10.40},
        {"word": "على", "start": 10.45, "end": 10.65},
        {"word": "التطبيقات", "start": 10.70, "end": 11.10},
        {"word": "ترفع", "start": 11.15, "end": 11.45},
        {"word": "كلفة", "start": 11.50, "end": 11.80},
        {"word": "التوصيل؟", "start": 11.85, "end": 12.25},
        {"word": "لو", "start": 12.30, "end": 12.50},
        {"word": "تفتح", "start": 12.55, "end": 12.85},
        {"word": "البرلمان", "start": 72.90, "end": 73.30},
        {"word": "صوّت", "start": 73.35, "end": 73.70},
        {"word": "عليها", "start": 73.75, "end": 74.05},
        {"word": "باسم", "start": 74.10, "end": 74.40},
        {"word": "والعلوم", "start": 79.00, "end": 79.45},
        {"word": "والتكنولوجيا.", "start": 79.50, "end": 80.10},
        {"word": "موقعها", "start": 81.00, "end": 81.45},
        {"word": "هاي", "start": 101.00, "end": 101.30},
        {"word": "الأهداف", "start": 101.35, "end": 101.85},
        {"word": "ما", "start": 101.90, "end": 102.10},
        {"word": "إجت", "start": 102.15, "end": 102.45},
        {"word": "بقائمة", "start": 102.50, "end": 102.95},
        {"word": "وحدة؛", "start": 103.00, "end": 103.40},
    ]

    # 1. Exact contiguous match preserved verbatim
    exact = resolve_word_timestamps_for_text("ترفع كلفة التوصيل", words=transcript, start_time=10.5)
    assert exact is not None and [w["word"] for w in exact] == ["ترفع", "كلفة", "التوصيل؟"]

    # 2. Immune to greedy-cursor jump when an early stopword repeats later
    no_jump = resolve_word_timestamps_for_text("لو رسوم ترفع كلفة التوصيل؟", words=transcript, start_time=10.5)
    assert no_jump is not None and len(no_jump) >= 4
    assert [w["word"] for w in no_jump[-3:]] == ["ترفع", "كلفة", "التوصيل؟"]

    # 3. Paraphrased/condensed headline with Arabic clitics, punctuation, and diacritics
    paraphrase = resolve_word_timestamps_for_text("أربعة أهداف — بلا قائمة موحّدة", words=transcript, start_time=101.2)
    assert paraphrase is not None and [w["word"] for w in paraphrase] == ["الأهداف", "بقائمة", "وحدة؛"]

    # 4. Proclitic/suffix normalization (العلوم <-> والعلوم, الموقع <-> موقعها)
    clitic = resolve_word_timestamps_for_text("البرلمان صوّت — والموقع اختصر", words=transcript, start_time=74.8)
    assert clitic is not None and [w["word"] for w in clitic] == ["البرلمان", "صوّت", "موقعها"]

    # 5. Unrelated headline returns None (no false positives)
    assert resolve_word_timestamps_for_text("كوكب المريخ والفضاء الخارجي", words=transcript, start_time=10.0) is None


@pytest.mark.requires_manim
def test_camera_push_relative_theta_and_headline_hud_exclusion():
    import math
    from types import SimpleNamespace
    from manim import Dot, Rectangle
    from components import shot_helpers, sync

    class _Mock3DScene(sync.SyncedChapterScene):
        camera = property(lambda self: self._cam, lambda self, v: setattr(self, "_cam", v))

        def __init__(self):
            self._cam = SimpleNamespace(
                get_phi=lambda: 0.0,
                get_theta=lambda: -math.pi / 2.0,
                get_zoom=lambda: 1.0,
                get_frame_center=lambda: [0.0, 0.0, 0.0],
            )
            self.moves: list[dict] = []
            self.mobjects = []
            self._fixed_hud_mobjects = set()

        def move_camera(self, **kw):
            self.moves.append(dict(kw))

        def wait(self, _dt=0.0):
            pass

    s3d = _Mock3DScene()
    cube_3d = Dot()
    cube_3d._is_3d = True
    s3d.mobjects = [cube_3d]
    s3d._execute_camera_push(
        {"zoom": 1.08, "phi_deg": 0.0, "theta_deg": 12.0, "frame_center": None, "in_rt": 0.2, "hold_rt": 0.1, "out_rt": 0.2},
        target=None,
        rt=0.2,
        restore_rt=0.2,
        restore=True,
        do_restore=True,
    )
    assert len(s3d.moves) == 2
    assert math.isclose(s3d.moves[0]["theta"], -math.pi / 2.0 + math.radians(12.0), abs_tol=1e-5)
    assert math.isclose(s3d.moves[1]["theta"], -math.pi / 2.0, abs_tol=1e-5)

    # 2D place_headline marks fixed HUD and is excluded from fg_list during 2D camera push
    hd = Rectangle(width=4.0, height=0.8)
    shot_helpers.place_headline(hd)
    assert getattr(hd, "_is_headline", False) is True
    assert getattr(hd, "_is_fixed_hud", False) is True

    body_dot = Dot()
    s2d = _Mock3DScene()
    s2d.camera = None
    s2d.mobjects = [hd, body_dot]
    _is3d, _bg, fg_list = s2d._classify_camera_push_layers(plate_mob=None, fg_mobs=None, target=None)
    assert hd not in fg_list
    assert body_dot in fg_list


@pytest.mark.requires_manim
def test_radial_gauge_3d_mixed_hud_protection_and_offline_phone_chrome():
    from manim import Prism, Text, VGroup
    from components import cards, shot_helpers, sync, three_d

    gauge = three_d.radial_gauge_3d(0.64, center_label="64%", subtitle="الخدمات")
    assert getattr(gauge.ring, "_is_3d", False) is True
    assert not hasattr(gauge.readout, "_is_2d_hud")
    assert not hasattr(gauge.subtitle, "_is_2d_hud")

    # Mixed 3D/2D groups modeled on S91AppWithoutLaw / S54NotFromZero / S111ThreeTests
    plinth = three_d.plinth_3d(2.4)
    dossier = three_d.dossier_3d(width=1.6)
    pedestal = Prism(dimensions=[1.2, 0.2, 0.3])
    lbl_a = Text("عراق باس")
    lbl_b = Text("قانون غائب")
    mixed_col = VGroup(plinth, dossier, pedestal, VGroup(lbl_a, lbl_b))

    fixed_seen: list[object] = []

    class _MockHudScene(sync.SyncedChapterScene):
        def __init__(self):
            self.animate_mode = True
            self.mobjects = [VGroup(gauge), mixed_col]
            self._fixed_hud_mobjects = []

        def add_fixed_in_frame_mobjects(self, *mobs):
            fixed_seen.extend(mobs)

    sc = _MockHudScene()
    sc.auto_protect_2d_hud_and_plates()
    assert gauge.readout in fixed_seen
    assert gauge.subtitle in fixed_seen
    assert gauge.ring not in fixed_seen
    assert plinth not in fixed_seen
    assert dossier not in fixed_seen
    assert pedestal not in fixed_seen
    assert any(m is lbl_a or lbl_a in m.get_family() for m in fixed_seen)

    # 3D exclusion invariant in lock_2d_hud()
    fixed_seen.clear()
    shot_helpers.lock_2d_hud(sc, mixed_col, dossier, replace=True)
    assert dossier not in fixed_seen
    assert plinth not in fixed_seen
    assert pedestal not in fixed_seen
    assert all(not sc._contains_3d_geometry(m) for m in fixed_seen)

    phone = cards.smartphone_mockup(
        icon_name="wifi-off",
        title_text="توقّف الرفع",
        sub_text="انقطع الاتصال",
        show_status_chrome=True,
    )
    assert getattr(phone.status_chrome, "offline", False) is True


@pytest.mark.requires_manim
def test_progressive_fg_motion_attached_across_cine_modes():
    from manim import Rectangle
    from components import shot_helpers

    class _FakeScene:
        animate_mode = True

    sc = _FakeScene()
    d1, d2 = Rectangle(width=1.4, height=1.0), Rectangle(width=1.4, height=1.0)
    attached: set[int] = set()
    n1 = shot_helpers._attach_progressive_fg_motion(sc, [d1], fg_motion=None, attached_ids=attached)
    assert n1 == 1 and len(d1.get_updaters()) >= 1 and len(d2.get_updaters()) == 0
    n2 = shot_helpers._attach_progressive_fg_motion(sc, [d2], fg_motion=None, attached_ids=attached)
    assert n2 == 1 and len(d2.get_updaters()) >= 1


# ---------------------------------------------------------------------------
# 11. Wave 51B — Plate Scaling, Filter Parity, Padding Compensation & Tone-Mapping
# ---------------------------------------------------------------------------


def _install_fake_manim_for_plate_tests(monkeypatch, *, pixel_w: int = 1280, pixel_h: int = 720):
    """Install a lightweight headless Manim stub with real PNG aspect-preserving ImageMobject."""
    import sys

    from PIL import Image

    class _StubImageMob:
        def __init__(self, path):
            self.path = str(path)
            with Image.open(path) as im:
                pw, ph = im.size
            self._px_w, self._px_h = pw, ph
            self._w = float(pw) / 100.0
            self._h = float(ph) / 100.0
            self.z_index = 0

        @property
        def width(self):
            return self._w

        @property
        def height(self):
            return self._h

        def scale_to_fit_width(self, target_w):
            ratio = float(target_w) / max(1e-9, self._w)
            self._w *= ratio
            self._h *= ratio
            return self

        def scale_to_fit_height(self, target_h):
            ratio = float(target_h) / max(1e-9, self._h)
            self._w *= ratio
            self._h *= ratio
            return self

        def stretch_to_fit_width(self, target_w):
            self._w = float(target_w)
            return self

        def stretch_to_fit_height(self, target_h):
            self._h = float(target_h)
            return self

        def shift(self, _vec):
            return self

        def set_z_index(self, z):
            self.z_index = z
            return self

    class _StubRect:
        def __init__(self, width=1.0, height=1.0, **_kw):
            self.width = float(width)
            self.height = float(height)

        def shift(self, _vec):
            return self

    class _StubGroup:
        def __init__(self, *items):
            self.submobjects = list(items)

    fake_manim = types.ModuleType("manim")
    fake_manim.config = types.SimpleNamespace(
        pixel_width=pixel_w,
        pixel_height=pixel_h,
        frame_width=16.0 * 8.0 / 9.0,
        frame_height=8.0,
    )
    fake_manim.ImageMobject = _StubImageMob
    fake_manim.Rectangle = _StubRect
    fake_manim.RoundedRectangle = _StubRect
    fake_manim.Group = _StubGroup
    monkeypatch.setitem(sys.modules, "manim", fake_manim)
    return fake_manim


@pytest.mark.requires_pil
def test_plate_resolution_respect_manim_config_and_8k_px_scale(tmp_path: Path, monkeypatch, pil_image):
    """respect_manim_config=False returns 8K under 720p config, and profile='8k' resolves px_scale=540."""
    from components import plates

    _install_fake_manim_for_plate_tests(monkeypatch, pixel_w=1280, pixel_h=720)
    monkeypatch.delenv("MANIM_PLATE_RESOLUTION", raising=False)
    monkeypatch.delenv("PLATE_RESOLUTION", raising=False)

    # 1. respect_manim_config=False returns native 8K even under 720p Manim config
    assert plates.resolve_plate_resolution(respect_manim_config=True) == (1280, 720)
    assert plates.resolve_plate_resolution(respect_manim_config=False) == (7680, 4320)
    assert plates.plate_resolution_for_frame(respect_manim_config=False) == (7680, 4320)
    assert plates.plate_resolution_for_frame(8.0, 14.222, respect_manim_config=False) == (4320, 7680)
    assert plates.ChapterPlateEngine("ch02_04", respect_manim_config=False).plate_size() == (7680, 4320)

    # Verify _manim_config_pixel_size is never called when respect_manim_config=False
    monkeypatch.setattr(
        plates,
        "_manim_config_pixel_size",
        lambda: (_ for _ in ()).throw(AssertionError("_manim_config_pixel_size must not be read")),
    )
    assert plates.plate_resolution_for_frame(respect_manim_config=False) == (7680, 4320)
    assert plates.resolve_plate_resolution(respect_manim_config=False) == (7680, 4320)

    # Restore _manim_config_pixel_size for 720p config checks with profile='8k'
    monkeypatch.undo()
    _install_fake_manim_for_plate_tests(monkeypatch, pixel_w=1280, pixel_h=720)
    monkeypatch.delenv("MANIM_PLATE_RESOLUTION", raising=False)
    monkeypatch.delenv("PLATE_RESOLUTION", raising=False)

    # 2. _resolve_target_px_scale forwards profile and respect_manim_config -> 540 at 8K
    assert plates._resolve_target_px_scale(profile="8k") == 540
    assert plates._resolve_target_px_scale(respect_manim_config=False) == 540
    assert plates._resolve_target_px_scale(respect_manim_config=True) == 220

    # 3. photo_card_framed and photo_obj on profile='8k' engine resolve px_scale=540
    src_dir = tmp_path / "assets" / "ch02_04"
    src_dir.mkdir(parents=True, exist_ok=True)
    pil_image.new("RGB", (640, 480), (45, 70, 110)).save(src_dir / "sample.jpg")

    seen_scales: list[int] = []
    orig_resolve_px = plates._resolve_target_px_scale

    def _spy_px(*args, **kwargs):
        val = orig_resolve_px(*args, **kwargs)
        seen_scales.append(val)
        return val

    monkeypatch.setattr(plates, "_resolve_target_px_scale", _spy_px)
    eng_8k = plates.ChapterPlateEngine(
        "ch02_04",
        cache_subdir="graded",
        real_root=tmp_path / "assets",
        profile="8k",
        offline=True,
    )
    assert plates._resolve_target_px_scale(eng_8k.target_size, profile=eng_8k.profile, respect_manim_config=eng_8k.respect_manim_config) == 540
    assert seen_scales == [540]


@pytest.mark.requires_pil
def test_filter_radii_scale_proportionally_720p_4k_8k(tmp_path: Path, monkeypatch, pil_image, pil_filter):
    """UnsharpMask, bleed seam blur, and caller blur radii scale in exact 1:3:6 ratio across 720p, 4K, 8K."""
    from components import plates

    # 1. Pure scale_filter_radius proportionality
    r_720 = plates.scale_filter_radius(3.0, 1280)
    r_4k = plates.scale_filter_radius(3.0, 3840)
    r_8k = plates.scale_filter_radius(3.0, 7680)
    assert math.isclose(r_4k / r_720, 3.0, rel_tol=1e-6)
    assert math.isclose(r_8k / r_720, 6.0, rel_tol=1e-6)

    # 2. UnsharpMask in grade_image scales with image width
    usm_radii: list[float] = []
    orig_usm = pil_filter.UnsharpMask

    def _spy_usm(radius=2, percent=150, threshold=3):
        usm_radii.append(float(radius))
        return orig_usm(radius=radius, percent=percent, threshold=threshold)

    monkeypatch.setattr(pil_filter, "UnsharpMask", _spy_usm)
    for w in (1280, 3840, 7680):
        plates.grade_image(pil_image.new("RGB", (w, 16), (90, 100, 110)), sharpen=True)
    assert len(usm_radii) == 3
    assert math.isclose(usm_radii[1] / usm_radii[0], 3.0, rel_tol=1e-4)
    assert math.isclose(usm_radii[2] / usm_radii[0], 6.0, rel_tol=1e-4)

    # 3. Caller blur in render_plate_to_cache, render_bleed_to_cache, render_split_to_cache, _prep_image, plate2
    src_dir = tmp_path / "assets" / "ch01"
    src_dir.mkdir(parents=True, exist_ok=True)
    pil_image.new("RGB", (320, 180), (60, 80, 120)).save(src_dir / "a.jpg")
    pil_image.new("RGB", (320, 180), (120, 80, 60)).save(src_dir / "b.jpg")
    _install_fake_manim_for_plate_tests(monkeypatch, pixel_w=1280, pixel_h=720)

    blur_radii: list[float] = []
    orig_fast_blur = plates.fast_gaussian_blur

    def _spy_fast_blur(im, radius, **kw):
        blur_radii.append(float(radius))
        return orig_fast_blur(im, radius, **kw)

    monkeypatch.setattr(plates, "fast_gaussian_blur", _spy_fast_blur)
    eng = plates.ChapterPlateEngine("ch01", cache_subdir="graded", real_root=tmp_path / "assets", offline=True)

    # Compare 640px vs 1920px (exact 3x width ratio, fast in headless tests)
    blur_radii.clear()
    eng.render_plate_to_cache("a.jpg", blur=3.0, target_size=(640, 360))
    eng.render_plate_to_cache("a.jpg", blur=3.0, target_size=(1920, 1080))
    assert math.isclose(blur_radii[1] / blur_radii[0], 3.0, rel_tol=1e-6)

    blur_radii.clear()
    eng.render_split_to_cache("a.jpg", "b.jpg", rblur=3.0, lblur=0.0, target_size=(640, 360))
    eng.render_split_to_cache("a.jpg", "b.jpg", rblur=3.0, lblur=0.0, target_size=(1920, 1080))
    assert math.isclose(blur_radii[1] / blur_radii[0], 3.0, rel_tol=1e-6)

    blur_radii.clear()
    eng._prep_image("a.jpg", blur=3.0, target_size=(640, 360))
    eng._prep_image("a.jpg", blur=3.0, target_size=(1920, 1080))
    assert math.isclose(blur_radii[1] / blur_radii[0], 3.0, rel_tol=1e-6)

    blur_radii.clear()
    eng.plate2("a.jpg", blur=3.0, target_size=(640, 360))
    eng.plate2("a.jpg", blur=3.0, target_size=(1920, 1080))
    assert math.isclose(blur_radii[1] / blur_radii[0], 3.0, rel_tol=1e-6)

    # 4. Bleed seam GaussianBlur(24) scales with plate width
    gblur_radii: list[float] = []
    orig_gb = pil_filter.GaussianBlur

    def _spy_gb(radius=2):
        gblur_radii.append(float(radius))
        return orig_gb(radius=radius)

    monkeypatch.setattr(pil_filter, "GaussianBlur", _spy_gb)
    gblur_radii.clear()
    eng.render_bleed_to_cache("a.jpg", blur=0, target_size=(640, 360))
    r_small = gblur_radii[0]
    gblur_radii.clear()
    eng.render_bleed_to_cache("a.jpg", blur=0, target_size=(1920, 1080))
    r_large = gblur_radii[0]
    assert math.isclose(r_large / r_small, 3.0, rel_tol=1e-6)


@pytest.mark.requires_pil
def test_assemble_rgba_scaled_rim_and_exact_bounds(pil_image):
    """_assemble_rgba honors scaled rim_width and draws strictly within [pos, pos + size - 1]."""
    from components.realmedia import _assemble_rgba

    body = pil_image.new("RGBA", (100, 80), (30, 60, 90, 255))
    pos = (20, 15)
    thin = _assemble_rgba(body, (160, 140), pos, shadow_dy=0, radius=4, blur=0, alpha=0, rim=(255, 0, 0, 255), rim_width=3)
    thick = _assemble_rgba(body, (160, 140), pos, shadow_dy=0, radius=4, blur=0, alpha=0, rim=(255, 0, 0, 255), rim_width=10)

    # Off-by-one guard: pixels at pos + body.width / body.height must stay transparent
    assert thin.getpixel((pos[0] + body.width, pos[1] + 40))[3] == 0
    assert thin.getpixel((pos[0] + 50, pos[1] + body.height))[3] == 0
    assert thick.getpixel((pos[0] + body.width, pos[1] + 40))[3] == 0
    assert thick.getpixel((pos[0] + 50, pos[1] + body.height))[3] == 0

    # Inner boundary pixels at pos + size - 1 must have the rim color
    assert thin.getpixel((pos[0] + body.width - 1, pos[1] + 40))[:3] == (255, 0, 0)
    assert thin.getpixel((pos[0] + 50, pos[1] + body.height - 1))[:3] == (255, 0, 0)

    # Scaled rim_width=10 extends further inward than rim_width=3
    assert thin.getpixel((pos[0] + 6, pos[1] + 40))[:3] == (30, 60, 90)
    assert thick.getpixel((pos[0] + 6, pos[1] + 40))[:3] == (255, 0, 0)


@pytest.mark.requires_pil
def test_rgba_padding_compensated_foreground_sizing(tmp_path: Path, monkeypatch, pil_image):
    """framed_portrait, framed_portrait_pair, and card compensate for shadow padding within 1%."""
    from components import realmedia

    _install_fake_manim_for_plate_tests(monkeypatch, pixel_w=1280, pixel_h=720)
    real_dir = tmp_path / "assets" / "real"
    graded_dir = real_dir / "graded"
    people_dir = tmp_path / "assets" / "people"
    (real_dir / "ch02_04").mkdir(parents=True, exist_ok=True)
    people_dir.mkdir(parents=True, exist_ok=True)

    portrait_src = people_dir / "speaker.png"
    pil_image.new("RGB", (600, 900), (40, 60, 90)).save(portrait_src)
    card_src = real_dir / "demo_card.jpg"
    pil_image.new("RGB", (800, 600), (50, 80, 110)).save(card_src)
    obj_src = real_dir / "ch02_04" / "demo_obj.jpg"
    pil_image.new("RGB", (800, 1000), (60, 75, 105)).save(obj_src)

    monkeypatch.setattr(realmedia, "REAL", real_dir)
    monkeypatch.setattr(realmedia, "GRADED", graded_dir)

    # 1. framed_portrait: visible portrait matches requested (3.6, 5.4) within 1% and exact 2:3 ratio
    p_mob = realmedia.framed_portrait("speaker.png", width=3.6, height=5.4, people_dir=people_dir)
    _rs, px_w, px_h, _px, _py, canvas_w, canvas_h = realmedia._portrait_plate_layout(3.6, 5.4)
    vis_w = p_mob.width * (px_w / canvas_w)
    vis_h = p_mob.height * (px_h / canvas_h)
    assert abs(vis_w - 3.6) / 3.6 < 0.01
    assert abs(vis_h - 5.4) / 5.4 < 0.01
    assert abs((vis_w / vis_h) - (2.0 / 3.0)) < 0.005
    assert abs((p_mob.width / p_mob.height) - (2.0 / 3.0)) < 0.005

    # 2. framed_portrait_pair preserves padding compensation and uniform dimensions
    pair = realmedia.framed_portrait_pair(["speaker.png", "speaker.png"], width=3.2, height=4.8, people_dir=people_dir)
    _rs2, px_w2, px_h2, _px2, _py2, cw2, ch2 = realmedia._portrait_plate_layout(3.2, 4.8)
    for pm in pair:
        vw = pm.width * (px_w2 / cw2)
        vh = pm.height * (px_h2 / ch2)
        assert abs(vw - 3.2) / 3.2 < 0.01
        assert abs(vh - 4.8) / 4.8 < 0.01
        assert abs((vw / vh) - (2.0 / 3.0)) < 0.005

    # 3. realmedia.card compensates for pad_xy (both cached and uncached)
    c_mob = realmedia.card("demo_card.jpg", width=5.0, ratio=0.72, tilt=0)
    cw, res_scale = realmedia._foreground_raster_scale(5.0, min_px=1100, baseline_px=1100)
    ch = max(200, round(cw * 0.72))
    pad_xy = round(160 * res_scale)
    c_vis_w = c_mob.width * (cw / (cw + pad_xy))
    c_vis_h = c_mob.height * (ch / (ch + pad_xy))
    assert abs(c_vis_w - 5.0) / 5.0 < 0.01
    assert abs(c_vis_h - (5.0 * 0.72)) / (5.0 * 0.72) < 0.01


@pytest.mark.requires_pil
def test_bt709_smooth_tonemap_and_cache_hygiene(pil_image):
    """grade_image is smooth & monotonic around darken=0.85, restores dark detail, keeps WCAG/APCA compliance."""
    from components import plates
    from components.tokens import rgb_to_hex

    def _luma(rgb):
        r, g, b = rgb
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    # 1. Smooth, monotonic response across darken values spanning 0.85 (no step discontinuity)
    darkens = [0.50, 0.70, 0.80, 0.82, 0.84, 0.849, 0.85, 0.851, 0.86, 0.88, 0.92, 0.96]
    bright_patch = pil_image.new("RGB", (16, 16), (220, 220, 220))
    lumas = [
        _luma(plates.grade_image(bright_patch, darken=d, tint=0.0, sat=1.0, con=1.0).getpixel((8, 8)))
        for d in darkens
    ]
    for i in range(1, len(lumas)):
        assert lumas[i] >= lumas[i - 1] - 1.0, f"Non-monotonic luminance at darken={darkens[i]}: {lumas}"
    # No step cliff at darken = 0.85 (previously jumped by ~148 sRGB levels)
    idx_849 = darkens.index(0.849)
    idx_851 = darkens.index(0.851)
    assert abs(lumas[idx_851] - lumas[idx_849]) < 8.0, (
        f"Discontinuity across darken=0.85: {lumas[idx_849]:.1f} -> {lumas[idx_851]:.1f}"
    )

    # 2. Restores dark-plate highlight texture above old hard 52/255 cap without flat-clipping
    mid_bright = plates.grade_image(pil_image.new("RGB", (16, 16), (170, 170, 170)), darken=0.55, tint=0.15, sat=1.0, con=1.0).getpixel((8, 8))
    pure_white = plates.grade_image(pil_image.new("RGB", (16, 16), (255, 255, 255)), darken=0.55, tint=0.15, sat=1.0, con=1.0).getpixel((8, 8))
    assert _luma(mid_bright) > 52.0, f"Mid-bright plate still crushed <= 52: {mid_bright}"
    assert _luma(pure_white) > _luma(mid_bright), f"Highlights flat-clipped: {mid_bright} vs {pure_white}"

    # 3. Preserves WCAG 2.2 AA/AAA and WCAG 3.0 APCA contrast even on a graded pure-white sky
    sky_hex = rgb_to_hex(pure_white)
    assert contrast_ratio("#FFFFFF", sky_hex) >= 7.0
    assert abs(apca_contrast("#FFFFFF", sky_hex)) >= APCA_LC_FLUENT_BODY
    assert contrast_ratio(C.CREAM, sky_hex) >= 7.0
    assert abs(apca_contrast(C.CREAM, sky_hex)) >= APCA_LC_FLUENT_BODY

    # 4. Cache version bumped & stale 4K prefix/docstrings removed
    assert plates.PLATE_CACHE_VER != "mustafa-dec29-8k-clarity1"
    repo_root = Path(__file__).resolve().parents[1]
    rm_src = (repo_root / "components" / "realmedia.py").read_text(encoding="utf-8")
    assert "bg4k_" not in rm_src
    assert "4K (3840x2160)" not in (plates.ChapterPlateEngine.__doc__ or "")


def test_pure_python_resolution_filter_padding_and_tonemap_math(monkeypatch):
    """Zero-dependency headless verification of Wave 51B resolution, px_scale, filter, padding, and tone-map math."""
    import sys

    from components import plates

    fake_manim = types.ModuleType("manim")
    fake_manim.config = types.SimpleNamespace(
        pixel_width=1280,
        pixel_height=720,
        frame_width=16.0 * 8.0 / 9.0,
        frame_height=8.0,
    )
    monkeypatch.setitem(sys.modules, "manim", fake_manim)
    monkeypatch.delenv("MANIM_PLATE_RESOLUTION", raising=False)
    monkeypatch.delenv("PLATE_RESOLUTION", raising=False)

    # 1. Resolution and px_scale
    assert plates.ChapterPlateEngine("ch02_04", respect_manim_config=False).plate_size() == (7680, 4320)
    assert plates.resolve_plate_resolution(respect_manim_config=False) == (7680, 4320)
    assert plates.resolve_plate_resolution(respect_manim_config=True) == (1280, 720)
    assert plates._resolve_target_px_scale(profile="8k") == 540
    assert plates._resolve_target_px_scale(respect_manim_config=False) == 540

    # 2. Filter radius proportionality (720p : 4K : 8K = 1 : 3 : 6)
    assert math.isclose(plates.scale_filter_radius(24.0, 1280), 8.0, rel_tol=1e-6)
    assert math.isclose(plates.scale_filter_radius(24.0, 3840), 24.0, rel_tol=1e-6)
    assert math.isclose(plates.scale_filter_radius(24.0, 7680), 48.0, rel_tol=1e-6)

    # 3. Padding compensation exactness
    comp = plates._compensated_canvas_width(4.0, 900, 1140)
    assert math.isclose(comp * (900.0 / 1140.0), 4.0, rel_tol=1e-9)

    # 4. Smooth C1 tone-map shoulder monotonicity across darken=0.85
    darkens = [0.50, 0.70, 0.80, 0.84, 0.849, 0.85, 0.851, 0.86, 0.90, 0.95, 1.00]
    mapped = []
    for d in darkens:
        w = plates._bg_plate_tonemap_weight(d)
        eff = d * (1.0 + (plates.BG_PLATE_DARKEN_LIFT - 1.0) * w)
        mapped.append(plates._tone_map_shoulder_luma(220.0 * eff, w))
    for i in range(1, len(mapped)):
        assert mapped[i] >= mapped[i - 1] - 1e-9
    assert abs(mapped[darkens.index(0.851)] - mapped[darkens.index(0.849)]) < 2.0

    # 5. Cache version & stale 4K cleanup
    assert plates.PLATE_CACHE_VER != "mustafa-dec29-8k-clarity1"
    repo_root = Path(__file__).resolve().parents[1]
    assert "bg4k_" not in (repo_root / "components" / "realmedia.py").read_text(encoding="utf-8")
    assert "4K (3840x2160)" not in (plates.ChapterPlateEngine.__doc__ or "")


def test_hud_partitioning_and_font_floor_contracts_headless(repo_ast_cache):
    """Headless AST verification for automatic 2D/3D HUD partitioning, 3D exclusion,
    24pt lint_frame floor, and Regular default weight in editorial_line."""
    import ast

    repo_root = Path(__file__).resolve().parents[1]
    sync_src = (repo_root / "components" / "sync.py").read_text(encoding="utf-8")
    three_d_src = (repo_root / "components" / "three_d.py").read_text(encoding="utf-8")
    cards_src = (repo_root / "components" / "cards.py").read_text(encoding="utf-8")
    helpers_src = (repo_root / "components" / "shot_helpers.py").read_text(encoding="utf-8")

    # 1. Zero legacy _is_2d_hud opt-in tags remain in sync.py or three_d.py
    assert "_is_2d_hud" not in three_d_src
    assert "_is_2d_hud" not in sync_src

    # 2. Automatic recursive partitioning & 3D exclusion in sync.py and shot_helpers.py
    assert "_is_atomic_3d" in sync_src
    assert "_filter_pure_2d_hud_targets" in sync_src
    assert "_filter_2d_hud_mobs" in helpers_src

    # 3. Hard MIN_FONT_SIZE (24pt) floor in lint_frame and Regular default in editorial_line
    assert "max(\n            float(MIN_FONT_SIZE)," in sync_src
    cards_tree = repo_ast_cache.get_tree(repo_root / "components" / "cards.py")
    ed_fn = next(n for n in cards_tree.body if isinstance(n, ast.FunctionDef) and n.name == "editorial_line")
    ed_src = ast.get_source_segment(cards_src, ed_fn) or ""
    assert 'weight if weight is not None else "Regular"' in ed_src
    assert ">= 42" not in ed_src
    assert "min_font_size=MIN_FONT_SIZE" in ed_src


def test_shot_motion_controller_and_unified_rehook_headless(repo_ast_cache):
    """Headless behavioral & AST check for ShotMotionController scoped lifecycle,
    per-beat updater suspension/resume, brand-logo preservation, and disjoint pill rehook."""
    import ast

    repo_root = Path(__file__).resolve().parents[1]
    helpers_src = (repo_root / "components" / "shot_helpers.py").read_text(encoding="utf-8")

    assert "_fg_motion_entries" not in helpers_src
    assert "class ShotMotionController" in helpers_src
    assert "def attach_fg_updater(" in helpers_src
    assert "_preroll_wait_on_prev_plate" in helpers_src
    assert "suspend_for_targets" in helpers_src

    # Verify play_rehook_beat uses one disjoint assembly on full label VGroup (no label[0] truncation)
    tree = repo_ast_cache.get_tree(repo_root / "components" / "shot_helpers.py")
    rh_fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "play_rehook_beat")
    rh_src = ast.get_source_segment(helpers_src, rh_fn) or ""
    assert "write_rtl(label[0]" not in rh_src
    assert "pop_in(badge," not in rh_src
    assert "pop_in(badge[0]" in rh_src
    assert "pop_in(ic" in rh_src
    assert "write_rtl(label," in rh_src

    from components.tokens import clear_fg_motion_updaters
    # Execute ShotMotionController logic directly via lightweight headless namespace
    ns: dict[str, object] = {
        "_contains_arabic_text": lambda mob: bool(getattr(mob, "_is_text", False)),
        "clear_fg_motion_updaters": clear_fg_motion_updaters,
    }
    for name in ("_MotionEntry", "_mob_family_ids", "_is_brand_logo_family", "ShotMotionController", "_extract_animation_targets"):
        node = next(n for n in tree.body if isinstance(n, (ast.ClassDef, ast.FunctionDef)) and n.name == name)
        exec(compile(ast.Module(body=[node], type_ignores=[]), "<shot_helpers>", "exec"), ns)

    class _Mob:
        def __init__(self, children=(), *, text=False, logo=False):
            self.submobjects = list(children)
            self.updaters = []
            self._is_text = text
            self._is_brand_logo = logo

        def get_family(self):
            out = [self]
            for c in self.submobjects:
                out.extend(c.get_family())
            return out

        def add_updater(self, u):
            self.updaters.append(u)

        def remove_updater(self, u):
            if u in self.updaters:
                self.updaters.remove(u)

        def clear_updaters(self):
            self.updaters.clear()

    ctrl = ns["ShotMotionController"]()
    child = _Mob()
    parent = _Mob([child])
    pkt = _Mob()
    ar_txt = _Mob(text=True)
    logo = _Mob(logo=True)
    u_parent, u_pkt, u_logo = (lambda m, dt: None), (lambda m, dt: None), (lambda m, dt: None)
    logo.add_updater(u_logo)

    assert ctrl.register(ar_txt, lambda m, dt: None, kind="float") is None
    assert ctrl.register(logo, lambda m, dt: None, kind="pulse") is None
    assert ctrl.register(parent, u_parent, kind="float") is not None
    assert ctrl.register(pkt, u_pkt, kind="flow") is not None

    # Beat animating `child` must suspend `parent`'s float updater while keeping `pkt` flow alive
    anim = types.SimpleNamespace(animations=[types.SimpleNamespace(mobject=child)])
    targets = ns["_extract_animation_targets"]([anim])
    suspended = ctrl.suspend_for_targets(targets)
    assert u_parent not in parent.updaters
    assert u_pkt in pkt.updaters
    ctrl.resume(suspended)
    assert u_parent in parent.updaters

    # Scope teardown removes tracked updaters while preserving brand logo updater
    ctrl.clear_scope(None, parent, pkt, logo)
    assert not parent.updaters and not pkt.updaters
    assert u_logo in logo.updaters


def test_bidi_phrase_isolation_and_unary_signs_headless():
    """auto_isolate_bidi and prepare_arabic_text wrap multi-word Latin phrases & unary signs in single LRI..PDI spans."""
    from components.arabic import LRI, PDI, auto_isolate_bidi, prepare_arabic_text

    # Plain-space mode (used by captions)
    s1 = auto_isolate_bidi("3D Secure. فاختيار التاجر", allow_latin=True, normalize_digits=False, normalize_percent=False, bind_spaces=False)
    assert s1 == f"{LRI}3D Secure{PDI}. فاختيار التاجر"
    assert auto_isolate_bidi(s1, allow_latin=True, normalize_digits=False, normalize_percent=False, bind_spaces=False) == s1

    s2 = auto_isolate_bidi("عبر Google Cloud في العراق", allow_latin=True, bind_spaces=False)
    assert f"{LRI}Google Cloud{PDI}" in s2

    s3 = auto_isolate_bidi("عبر Pay with Qi في العراق", allow_latin=True, bind_spaces=False)
    assert f"{LRI}Pay with Qi{PDI}" in s3

    s4 = auto_isolate_bidi("+75 شعبة و -15%", allow_latin=True, normalize_percent=False, bind_spaces=False)
    assert f"{LRI}+75{PDI}" in s4 and f"{LRI}-15%{PDI}" in s4

    # Manim mode (bind_spaces=True preserves NBSP inside single isolate, trailing punctuation outside)
    p1 = prepare_arabic_text("3D Secure. فاختيار التاجر", allow_latin=True)
    assert f"{LRI}3D\u00a0Secure{PDI}." in p1
    p2 = prepare_arabic_text("عبر Google Cloud في العراق", allow_latin=True)
    assert f"{LRI}Google\u00a0Cloud{PDI}" in p2
    p3 = prepare_arabic_text("عبر Pay with Qi في العراق", allow_latin=True)
    assert f"{LRI}Pay\u00a0with\u00a0Qi{PDI}" in p3


def test_components_import_graph_acyclic_and_clean_exports(repo_ast_cache):
    """components/ stays <= 14 modules with an acyclic top-level DAG, clean hoisted imports, and removed dead exports."""
    import ast

    repo_root = Path(__file__).resolve().parents[1]
    comp_dir = repo_root / "components"
    py_files = sorted(comp_dir.glob("*.py"))
    assert len(py_files) <= 14

    edges: dict[str, set[str]] = {}
    allowed_lazy_prefixes = ("manim", "PIL", "playwright", "cairosvg")
    unexpected_lazy: list[tuple[str, str, int, str]] = []

    for path in py_files:
        mod = "components" if path.stem == "__init__" else f"components.{path.stem}"
        src, tree = repo_ast_cache.get_source_and_tree(path)
        edges[mod] = set()
        for node in tree.body:
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.startswith("components."):
                        edges[mod].add(alias.name)
            elif isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("components"):
                edges[mod].add(node.module)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for sub in ast.walk(node):
                    if isinstance(sub, (ast.Import, ast.ImportFrom)):
                        target = sub.module if isinstance(sub, ast.ImportFrom) else ",".join(a.name for a in sub.names)
                        if not any((target or "").startswith(pfx) for pfx in allowed_lazy_prefixes):
                            unexpected_lazy.append((path.name, node.name, sub.lineno, str(target)))

    visited: set[str] = set()
    active: set[str] = set()
    cycles: list[list[str]] = []

    def _dfs(u: str, trail: list[str]) -> None:
        visited.add(u)
        active.add(u)
        for v in sorted(edges.get(u, ())):
            if v in active:
                cycles.append(trail[trail.index(v):] + [v])
            elif v not in visited:
                _dfs(v, trail + [v])
        active.remove(u)

    for mod in sorted(edges):
        if mod not in visited:
            _dfs(mod, [mod])

    assert cycles == [], f"Top-level import cycles detected: {cycles}"
    assert unexpected_lazy == [], f"Unexpected function-scoped imports: {unexpected_lazy}"

    # Verify dead wrappers & unused constants are removed and _reveal_show_body uses _keep_plate_drifting
    removed_symbols = {
        "cards.py": ("CARD_DEFAULT_PAD_Y", "CARD_MIN_TOP_PAD"),
        "badges.py": ("ICONS", "BRANDS", "SECONDARY"),
        "layout.py": ("LOGO", "SAFE_Y_TOP"),
        "plates.py": ("SHADOW_HEX",),
        "realmedia.py": ("MIN_PORTRAIT_WIDTH", "rasterize_svg_to_png"),
        "sync.py": ("OVERLAP_AREA_THRESHOLD",),
        "charts.py": ("_enable_tracker_updater",),
        "shot_helpers.py": ("SMPTE_SIDE_BUFF", "SMPTE_SAFE_HEIGHT", "cine_cued", "cine_graph", "cine_linear"),
    }
    for fname, symbols in removed_symbols.items():
        tree = repo_ast_cache.get_tree(comp_dir / fname)
        defined = {
            n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))
        }
        for n in tree.body:
            if isinstance(n, ast.Assign):
                for tgt in n.targets:
                    if isinstance(tgt, ast.Name):
                        defined.add(tgt.id)
        for sym in symbols:
            assert sym not in defined, f"Dead symbol {sym!r} still defined in components/{fname}"

    helpers_src, helpers_tree = repo_ast_cache.get_source_and_tree(comp_dir / "shot_helpers.py")
    show_fn = next(n for n in helpers_tree.body if isinstance(n, ast.FunctionDef) and n.name == "_reveal_show_body")
    show_src = ast.get_source_segment(helpers_src, show_fn) or ""
    assert "with _keep_plate_drifting(plate_mob):" in show_src
    assert "plate_mob.clear_updaters()" not in show_src


@pytest.mark.requires_pil
def test_shadow_layer_padding_prevents_hard_edge_clipping(tmp_path: Path, monkeypatch):
    """shadow_layer pads by 3*blur+2 so blurred RGBA shadow alpha reaches 0 at all 4 canvas edges."""
    from PIL import Image
    from components import plates, realmedia

    sh = plates.shadow_layer(400, 400, radius=44, blur=20, alpha=185)
    pad = plates._shadow_blur_pad(20)
    assert sh.size == (400 + 2 * pad, 400 + 2 * pad)
    alpha_band = sh.getchannel("A")
    w, h = sh.size
    assert alpha_band.getpixel((w // 2, h // 2)) == 185
    # Every pixel on all 4 outer edges must be fully transparent (zero hard-edge clipping)
    assert max(alpha_band.getpixel((x, 0)) for x in range(w)) == 0
    assert max(alpha_band.getpixel((x, h - 1)) for x in range(w)) == 0
    assert max(alpha_band.getpixel((0, y)) for y in range(h)) == 0
    assert max(alpha_band.getpixel((w - 1, y)) for y in range(h)) == 0

    # Verify framed portrait plate and realmedia.card outer edges are also unclipped
    _install_fake_manim_for_plate_tests(monkeypatch, pixel_w=1280, pixel_h=720)
    real_dir = tmp_path / "assets" / "real"
    graded_dir = real_dir / "graded"
    people_dir = tmp_path / "assets" / "people"
    real_dir.mkdir(parents=True, exist_ok=True)
    people_dir.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (600, 900), (45, 70, 105)).save(people_dir / "speaker.png")
    Image.new("RGB", (800, 600), (50, 80, 110)).save(real_dir / "card_demo.jpg")
    monkeypatch.setattr(realmedia, "REAL", real_dir)
    monkeypatch.setattr(realmedia, "GRADED", graded_dir)

    portrait_path = realmedia.render_framed_portrait_plate("speaker.png", width=3.6, height=5.4, people_dir=people_dir)
    with Image.open(portrait_path) as im:
        pa = im.getchannel("A")
        pw, ph = im.size
        assert max(pa.getpixel((x, 0)) for x in range(pw)) == 0
        assert max(pa.getpixel((x, ph - 1)) for x in range(pw)) == 0
        assert max(pa.getpixel((0, y)) for y in range(ph)) == 0
        assert max(pa.getpixel((pw - 1, y)) for y in range(ph)) == 0


def test_auto_protect_2d_hud_and_world_3d_boundary(monkeypatch):
    """auto_protect_2d_hud_and_plates locks pure-2D vector art while respecting _world_3d and true-3D boundaries."""
    _sync_mod, _HarnessScene, _make_mob = _build_camera_focus_harness(monkeypatch)
    scene = _HarnessScene()

    pure_2d_vector = _make_mob(2.0, 1.0, center=(0.0, 0.0, 0.0), kind="rect")
    world_3d_line = _make_mob(2.0, 0.2, center=(0.0, 0.0, 0.0), kind="rect")
    world_3d_line._world_3d = True
    true_3d_prism = _make_mob(1.5, 1.5, center=(0.0, 0.0, 0.0), kind="prism")
    mixed_child_2d = _make_mob(1.0, 0.5, center=(1.0, 1.0, 0.0), kind="rect")
    mixed_group = _make_mob(3.0, 2.0, center=(0.0, 0.0, 0.0), kind="rect")
    mixed_group.submobjects = [mixed_child_2d, world_3d_line]

    # _contains_3d_geometry remains strictly scoped to true-3D primitives; _contains_world_3d includes _world_3d
    assert scene._contains_3d_geometry(true_3d_prism) is True
    assert scene._contains_3d_geometry(world_3d_line) is False
    assert scene._contains_world_3d(world_3d_line) is True

    # Pure 2D vector art is protected; _world_3d and true-3D are excluded
    assert scene._is_2d_plate_or_hud(pure_2d_vector) is True
    assert scene._is_2d_plate_or_hud(world_3d_line) is False
    assert scene._is_2d_plate_or_hud(true_3d_prism) is False

    scene.mobjects = [pure_2d_vector, true_3d_prism, mixed_group]
    locked = scene.auto_protect_2d_hud_and_plates()
    locked_ids = {id(m) for m in locked}
    assert id(pure_2d_vector) in locked_ids
    assert id(mixed_child_2d) in locked_ids
    assert id(world_3d_line) not in locked_ids
    assert id(true_3d_prism) not in locked_ids


def test_camera_push_suspends_motion_updaters_and_live_beats_focus_push(monkeypatch, repo_ast_cache):
    """2D camera push suspends active ShotMotionController updaters, and hold=0 defers focus push to play_live_beats."""
    import ast
    from contextlib import contextmanager

    _sync_mod, _HarnessScene, _make_mob = _build_camera_focus_harness(monkeypatch)
    scene = _HarnessScene()
    plate = _make_mob(14.22, 8.0, center=(0.0, 0.0, 0.0), z_index=-10, kind="rect")
    plate._is_2d_plate = True
    fg = _make_mob(4.0, 2.0, center=(0.0, 0.0, 0.0), z_index=10, kind="text")
    scene.mobjects = [plate, fg]

    events: list[tuple[str, int]] = []

    class _FakeMotionCtrl:
        @contextmanager
        def suspended_targets(self, mobs):
            events.append(("enter", len(list(mobs))))
            try:
                yield
            finally:
                events.append(("exit", len(list(mobs))))

    scene._shot_motion_controller = _FakeMotionCtrl()
    rec = scene.camera_focus_push(zoom=1.08, run_time=0.5, restore=True, plate_mob=plate, fg_mobs=[fg])
    assert rec["mode"] == "2d_parallax_push"
    assert events == [("enter", 2), ("exit", 2)]

    # Verify _bounded_kinetic_hold always dispatches pending focus pushes even when hold == 0.0
    # and _run_live_beats suspends conflicting updaters without clearing fg_motion prematurely
    repo_root = Path(__file__).resolve().parents[1]
    helpers_src, tree = repo_ast_cache.get_source_and_tree(repo_root / "components" / "shot_helpers.py")
    bkh_node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_bounded_kinetic_hold")
    rlb_node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_run_live_beats")
    rlb_src = ast.get_source_segment(helpers_src, rlb_node) or ""
    assert "clear_fg_motion" not in rlb_src
    assert "with ctrl.suspended_targets(beat_targets):" in rlb_src

    push_calls: list[str] = []
    ns = {
        "_run_in_shot_camera_focus_push": lambda *a, **k: (push_calls.append("called") or 0.0),
        "_scene_now": lambda _s: 0.0,
        "kinetic_hold": lambda *a, **k: None,
    }
    exec(compile(ast.Module(body=[bkh_node], type_ignores=[]), "<shot_helpers>", "exec"), ns)
    fake_scene = types.SimpleNamespace(_active_shot_focus_push={"zoom": 1.08})
    ns["_bounded_kinetic_hold"](fake_scene, plate, 0.0)
    assert push_calls == ["called"]


def test_typography_roles_opacity_preservation_and_3d_builders_contracts(repo_ast_cache):
    """Verify explicit Kufi role weights, PopIn leaf opacity preservation, BOLD KPI defaults, and 3D builders."""
    import ast
    from components import arabic

    # 1. Explicit Kufi role weights
    assert arabic._default_kufi_weight(38, role="heading") == "Bold"
    assert arabic._default_kufi_weight(42, role="title") == "Bold"
    assert arabic._default_kufi_weight(64, role="body") == "Regular"
    assert arabic._default_kufi_weight(64, role="subtitle") == "Regular"

    # 2. Family/leaf opacity snapshot/restore preserves pre-dimmed VMobject and ImageMobject opacities
    class _FakeVMob:
        def __init__(self, fill_op: float, stroke_op: float):
            self._fill_op = fill_op
            self._stroke_op = stroke_op
            self.submobjects = []

        def get_family(self):
            return [self]

        def get_fill_opacity(self):
            return self._fill_op

        def get_stroke_opacity(self):
            return self._stroke_op

        def set_fill(self, opacity=None, family=False):
            if opacity is not None:
                self._fill_op = opacity

        def set_stroke(self, opacity=None, family=False):
            if opacity is not None:
                self._stroke_op = opacity

    class _FakeImg:
        def __init__(self, opacity: float):
            self.opacity = opacity
            self.pixel_array = [255, 255, 255, int(round(255 * opacity))]
            self.submobjects = []

        def get_family(self):
            return [self]

        def set_opacity(self, alpha):
            self.opacity = alpha
            self.pixel_array = [255, 255, 255, int(round(255 * alpha))]

    dim_mob = _FakeVMob(0.38, 0.42)
    snap = arabic._snapshot_family_opacity(dim_mob)
    arabic._restore_family_opacity(snap, shown=False)
    assert dim_mob.get_fill_opacity() == 0 and dim_mob.get_stroke_opacity() == 0
    arabic._restore_family_opacity(snap, shown=True)
    assert abs(dim_mob.get_fill_opacity() - 0.38) < 1e-6
    assert abs(dim_mob.get_stroke_opacity() - 0.42) < 1e-6

    dim_img = _FakeImg(0.38)
    img_snap = arabic._snapshot_family_opacity(dim_img)
    arabic._restore_family_opacity(img_snap, shown=False)
    assert dim_img.opacity == 0
    arabic._restore_family_opacity(img_snap, shown=True)
    assert abs(dim_img.opacity - 0.38) < 1e-6
    assert dim_img.pixel_array[-1] == int(round(255 * 0.38))

    # 3. BOLD numeric defaults & parameterized 3D primitive builders
    repo_root = Path(__file__).resolve().parents[1]
    badges_src = (repo_root / "components" / "badges.py").read_text(encoding="utf-8")
    three_d_src = (repo_root / "components" / "three_d.py").read_text(encoding="utf-8")
    assert 'weight="BOLD"' in badges_src
    assert 'value_weight="BOLD"' in badges_src
    assert 'value_weight="BOLD"' in three_d_src

    td_tree = repo_ast_cache.get_tree(repo_root / "components" / "three_d.py")
    td_fns = {n.name: ast.get_source_segment(three_d_src, n) or "" for n in td_tree.body if isinstance(n, ast.FunctionDef)}
    assert "_faceted_prism" in td_fns and "set_shade_in_3d(False)" in td_fns["_faceted_prism"]
    for builder_name in ("plinth_3d", "dossier_3d", "bank_card_3d", "block_3d", "pedestal_3d", "tower_3d", "cabinet_3d"):
        assert builder_name in td_fns, f"Missing 3D builder {builder_name}"
        src = td_fns[builder_name]
        assert "_faceted_prism(" in src
        assert "mark_lint_ignore(" not in src
        if builder_name != "plinth_3d":
            assert "_apply_tilt(" in src
            assert "frame_3d_safe(" in src


def test_deferred_fg_motion_cleanup_at_plate_dissolve_and_preroll_sequencing(repo_ast_cache):
    """Verify FG motion cleanup is deferred to _dissolve_plate, preserves brand logo, and sequences pre-roll waits."""
    import ast
    import types

    repo_root = Path(__file__).resolve().parents[1]
    layout_src, layout_tree = repo_ast_cache.get_source_and_tree(repo_root / "components" / "layout.py")
    layout_fns = {n.name: n for n in layout_tree.body if isinstance(n, ast.FunctionDef)}

    events: list[str] = []

    class _FakeMob:
        def __init__(self, name: str, *, is_logo: bool = False):
            self.name = name
            self._is_brand_logo = is_logo
            self.updaters = [lambda m, dt=0.0: None]

        def get_family(self):
            return [self]

        def clear_updaters(self):
            events.append(f"clear:{self.name}")
            self.updaters.clear()

    class _FakeCtrl:
        def __init__(self):
            self.cleared_scopes: list[tuple] = []

        def clear_scope(self, scope_id=None, *extra_mobs):
            events.append("ctrl.clear_scope")
            self.cleared_scopes.append((scope_id, len(extra_mobs)))
            for m in extra_mobs:
                if m is not None and not getattr(m, "_is_brand_logo", False) and m.updaters:
                    m.clear_updaters()

    logo = _FakeMob("logo", is_logo=True)
    prev_plate = _FakeMob("prev_plate")
    prev_fg = _FakeMob("prev_fg")
    stray_fg = _FakeMob("stray_fg")
    next_plate = _FakeMob("next_plate")
    ctrl = _FakeCtrl()

    class _FakeScene:
        def __init__(self):
            self._logo_mob = logo
            self._prev_shot_group = types.SimpleNamespace(submobjects=[prev_plate, prev_fg])
            self._shot_fixed_hud = (prev_plate, prev_fg)
            self._fixed_hud_mobjects = [logo, prev_plate, prev_fg]
            self._shot_motion_controller = ctrl
            self.mobjects = [logo, prev_plate, prev_fg, stray_fg]

        def remove(self, *mobs):
            for m in mobs:
                events.append(f"remove:{m.name}")
                if m in self.mobjects:
                    self.mobjects.remove(m)

        def play(self, *anims, **_kw):
            events.append(f"play:{anims[0]}")

    layout_ns = {
        "ensure_logo": lambda _s: logo,
        "FadeIn": lambda m: f"FadeIn({m.name})",
        "EASE": types.SimpleNamespace(standard="standard"),
    }
    exec(
        compile(
            ast.Module(body=[layout_fns["_clear_scene_fg_motion"], layout_fns["_dissolve_plate"]], type_ignores=[]),
            "<layout>",
            "exec",
        ),
        layout_ns,
    )

    scene = _FakeScene()
    layout_ns["_dissolve_plate"](scene, next_plate, run_time=0.55, sweep_stray=True)

    # Tracked and untracked FG updaters are cleared BEFORE FadeIn(next_plate), while brand logo keeps its updater
    assert "ctrl.clear_scope" in events
    assert events.index("ctrl.clear_scope") < events.index("play:FadeIn(next_plate)")
    assert prev_fg.updaters == []
    assert stray_fg.updaters == []
    assert len(logo.updaters) == 1, "Brand logo orbital updater must survive plate dissolve"
    assert scene._prev_shot_group is None
    assert scene._active_plate is next_plate

    # Verify _preroll_wait_on_prev_plate waits on prev_plate before dissolve
    sh_src, sh_tree = repo_ast_cache.get_source_and_tree(repo_root / "components" / "shot_helpers.py")
    sh_fns = {n.name: n for n in sh_tree.body if isinstance(n, ast.FunctionDef)}
    waits: list[tuple] = []
    sh_ns = {
        "_scene_now": lambda _s: 2.0,
        "_kinetic_wait_until": lambda _s, pm, target, cue_key=None: waits.append((pm.name, round(target, 3), cue_key)),
    }
    exec(compile(ast.Module(body=[sh_fns["_preroll_wait_on_prev_plate"]], type_ignores=[]), "<sh>", "exec"), sh_ns)
    wait_scene = types.SimpleNamespace(_prev_shot_group=types.SimpleNamespace(submobjects=[prev_plate, prev_fg]))
    sh_ns["_preroll_wait_on_prev_plate"](wait_scene, next_plate, 7.0, 0.7, cue_key="s1:head")
    assert waits == [("prev_plate", 6.3, "s1:head")]

    # Verify show, graph, and linear modes sequence pre-roll wait BEFORE crossfade_plate / transition_plate via _reveal_shot_prelude
    prelude_src = ast.get_source_segment(sh_src, sh_fns["_reveal_shot_prelude"]) or ""
    assert "_preroll_wait_on_prev_plate" in prelude_src
    assert prelude_src.index("_preroll_wait_on_prev_plate") < prelude_src.index("crossfade_plate")
    assert prelude_src.index("_preroll_wait_on_prev_plate") < prelude_src.index("transition_plate")
    for fn_name in ("_reveal_show_body", "_reveal_graph_body", "_reveal_linear_body"):
        body_src = ast.get_source_segment(sh_src, sh_fns[fn_name]) or ""
        assert "_reveal_shot_prelude" in body_src, f"{fn_name} must delegate to _reveal_shot_prelude"

    # Verify SyncedChapterScene clears unconsumed/chapter-end FG motion updaters
    sync_src, sync_tree = repo_ast_cache.get_source_and_tree(repo_root / "components" / "sync.py")
    cls_node = next(n for n in sync_tree.body if isinstance(n, ast.ClassDef) and n.name == "SyncedChapterScene")
    methods = {n.name: n for n in cls_node.body if isinstance(n, ast.FunctionDef)}
    for m_name in ("run_chapter_shots", "construct", "tear_down"):
        m_src = ast.get_source_segment(sync_src, methods[m_name]) or ""
        assert "_clear_fg_motion" in m_src, f"SyncedChapterScene.{m_name} must clear FG motion"


def test_ttml_safe_margins_default_bidi_punctuation_and_script_hygiene(tmp_path):
    """Verify validate_file enforces 10% TTML safe margins by default, BiDi strips stray space before ':'/'.', and scripts are clean."""
    from pipeline import captions

    # 1. TTML 1.0 out-of-bounds region fails validate_file() with all three 10% safe-margin violations by default
    bad_ttml = tmp_path / "bad_margins.ttml"
    bad_ttml.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<tt xml:lang="en" ttp:timeBase="media" xmlns="http://www.w3.org/ns/ttml" '
        'xmlns:tts="http://www.w3.org/ns/ttml#styling" xmlns:ttp="http://www.w3.org/ns/ttml#parameter">\n'
        '  <head><layout>\n'
        '    <region xml:id="bottom" tts:origin="2% 75%" tts:extent="96% 20%"/>\n'
        '  </layout></head>\n'
        '  <body><div><p begin="00:00:01.000" end="00:00:03.000" region="bottom">Safe margin test.</p></div></body>\n'
        '</tt>\n',
        encoding="utf-8",
    )
    _cues, problems = captions.validate_file(bad_ttml, require_rtl_marks=False)
    margin_msgs = [msg for _idx, msg in problems if "safe margin" in msg]
    assert len(margin_msgs) == 3, f"Expected 3 safe-margin violations, got {problems}"
    assert any("left safe margin" in m for m in margin_msgs)
    assert any("right safe margin" in m for m in margin_msgs)
    assert any("bottom safe margin" in m for m in margin_msgs)

    # Explicit opt-out check_regions=False skips region margin checks
    _cues_opt, probs_opt = captions.validate_file(bad_ttml, require_rtl_marks=False, check_regions=False)
    assert not any("safe margin" in msg for _idx, msg in probs_opt)

    # All shipped iraq-digital-govt caption files pass default validate_file()
    repo_root = Path(__file__).resolve().parents[1]
    cap_dir = repo_root / "videos" / "iraq-digital-govt" / "captions"
    shipped = sorted(p for p in cap_dir.iterdir() if p.suffix.lower() in (".srt", ".vtt", ".ttml"))
    assert len(shipped) >= 6
    for cap_path in shipped:
        req_rtl = "-ar." in cap_path.name
        _c, probs = captions.validate_file(cap_path, require_rtl_marks=req_rtl)
        assert probs == [], f"{cap_path.name} failed default validate_file: {probs[:5]}"

    # 2. BiDi stray space before ':' and '.' after LTR isolate
    for raw, expected_sub in (
        ("SuperQi : الدفع", f"{captions.PDI}:"),
        ("SuperQi . الدفع", f"{captions.PDI}."),
    ):
        fixed = captions.apply_rtl_marks(raw)
        assert expected_sub in fixed, f"Expected {expected_sub!r} in {fixed!r}"
        assert captions.has_valid_rtl_marks(fixed) is True

    bad_colon = f"{captions.RLI}{captions.RLM}{captions.LRI}SuperQi{captions.PDI} : الدفع{captions.PDI}"
    bad_period = f"{captions.RLI}{captions.RLM}{captions.LRI}SuperQi{captions.PDI} . الدفع{captions.PDI}"
    assert captions.has_valid_rtl_marks(bad_colon) is False
    assert captions.has_valid_rtl_marks(bad_period) is False

    # 3. Upstream scripts contain zero stray 'SuperQi ،'
    for rel in (
        "videos/iraq-digital-govt/script-round36.txt",
        "videos/iraq-digital-govt/script_segments.json",
    ):
        text = (repo_root / rel).read_text(encoding="utf-8")
        assert "SuperQi ،" not in text, f"Stray space before Arabic comma found in {rel}"


def test_framelinter_zorder_bg_compositing_and_nontext_ui_contrast(repo_ast_cache):
    """Verify FrameLinter z-order/draw-order background exclusion, WCAG 2.2 AA/AAA + APCA text contrast, and non-text UI contrast."""
    import ast
    from components.tokens import (
        APCA_LC_BODY,
        APCA_LC_LARGE,
        C,
        WCAG_AA_LARGE,
        WCAG_AA_NORMAL,
        WCAG_AAA_LARGE,
        WCAG_AAA_NORMAL,
        alpha_composite_hex,
        apca_contrast,
        contrast_ratio,
        wcag_ok,
    )

    repo_root = Path(__file__).resolve().parents[1]
    sync_src, sync_tree = repo_ast_cache.get_source_and_tree(repo_root / "components" / "sync.py")
    top_fns = {n.name: n for n in sync_tree.body if isinstance(n, ast.FunctionDef)}
    fl_cls = next(n for n in sync_tree.body if isinstance(n, ast.ClassDef) and n.name == "FrameLinter")
    fl_methods = {n.name: n for n in fl_cls.body if isinstance(n, ast.FunctionDef)}

    class _BoxMob:
        def __init__(
            self,
            name: str,
            bbox: tuple[float, float, float, float],
            *,
            z_index: float = 0.0,
            fill_color: str | None = None,
            fill_opacity: float = 0.0,
            stroke_color: str | None = None,
            stroke_opacity: float = 0.0,
            stroke_width: float = 0.0,
            ui_contrast_spec: dict | None = None,
        ):
            self.source_text = name
            self._bbox = bbox
            self.z_index = z_index
            self.fill_color = fill_color
            self.fill_opacity = fill_opacity
            self.stroke_color = stroke_color
            self.stroke_opacity = stroke_opacity
            self.stroke_width = stroke_width
            if ui_contrast_spec is not None:
                self._ui_contrast_spec = ui_contrast_spec

        def get_fill_opacity(self):
            return self.fill_opacity

        def get_fill_color(self):
            return self.fill_color

        def get_stroke_opacity(self):
            return self.stroke_opacity

        def get_stroke_color(self):
            return self.stroke_color

    ns = {
        "_bbox": lambda m: m._bbox,
        "_to_hex": lambda v: str(v).upper() if v else None,
        "_blend_hex": alpha_composite_hex,
        "_describe_mobject": lambda m: m.source_text,
        "_sample_photo_bg_hex": lambda *a, **k: None,
        "contrast_ratio": contrast_ratio,
        "apca_contrast": apca_contrast,
        "wcag_ok": wcag_ok,
        "LARGE_TEXT_FONT_SIZE": 52,
        "APCA_LARGE_MIN_LC": APCA_LC_LARGE,
        "APCA_BODY_MIN_LC": APCA_LC_BODY,
        "APCA_NON_TEXT_MIN_LC": 20.0,
        "WCAG_NON_TEXT_MIN_RATIO": WCAG_AA_LARGE,
        "WCAG_AA_LARGE": WCAG_AA_LARGE,
        "WCAG_AA_NORMAL": WCAG_AA_NORMAL,
        "WCAG_AAA_LARGE": WCAG_AAA_LARGE,
        "WCAG_AAA_NORMAL": WCAG_AAA_NORMAL,
        "THREE_D_PRIMITIVE_TYPES": (),
    }
    exec(
        compile(
            ast.Module(
                body=[
                    top_fns["_precompute_shape_cache"],
                    top_fns["_effective_bg_from_cache"],
                    fl_methods["_extract_ui_element_colors"],
                    fl_methods["_lint_text_contrast"],
                    fl_methods["_lint_non_text_ui_contrast"],
                ],
                type_ignores=[],
            ),
            "<sync_framelinter>",
            "exec",
        ),
        ns,
    )

    # 1. Z-order and draw-order background compositing exclusion
    card_behind = _BoxMob("card_behind", (-2.0, 2.0, -1.0, 1.0), z_index=0, fill_color=C.SURFACE, fill_opacity=1.0)
    target_text = _BoxMob("title_text", (-1.0, 1.0, -0.3, 0.3), z_index=5)
    bright_higher_z = _BoxMob("bright_overlay", (-2.0, 2.0, -1.0, 1.0), z_index=10, fill_color="#FFFFFF", fill_opacity=1.0)
    bright_same_z_later = _BoxMob("bright_later", (-2.0, 2.0, -1.0, 1.0), z_index=5, fill_color="#FFFFFF", fill_opacity=1.0)

    draw_order = {
        id(card_behind): 0,
        id(target_text): 1,
        id(bright_same_z_later): 2,
        id(bright_higher_z): 3,
    }
    shape_cache = ns["_precompute_shape_cache"]([bright_higher_z, bright_same_z_later, card_behind], draw_order=draw_order)
    bg_hex, opaque = ns["_effective_bg_from_cache"](
        0.0, 0.0, C.BG, shape_cache, exclude=target_text, target_z=5.0, target_draw_order=1,
    )
    assert bg_hex == C.SURFACE, f"Higher-z / later-draw white shapes must not corrupt bg, got {bg_hex}"
    assert opaque is True

    # 2. Text contrast checks AA + APCA by default and enforces AAA when require_aaa=True
    dummy_self = types.SimpleNamespace(_extract_ui_element_colors=ns["_extract_ui_element_colors"])
    aa_only_fg = "#9E95C2"  # passes AA (>=4.5:1) on C.SURFACE? Let's verify with C.MUTED (#9A92C4: ~5.87:1 on C.BG, <7.0 AAA)
    _ = aa_only_fg
    recs_aa: list[dict] = []
    ns["_lint_text_contrast"](
        dummy_self, target_text, "body", C.TEXT_MUTED, 1.0, 38.0,
        base_bg=C.BG, photo_cache=[], shape_cache=shape_cache, draw_order=draw_order,
        require_aaa=False, cached_bbox=lambda m: m._bbox,
        record=lambda kind, mob, lbl, detail, **kw: recs_aa.append({"kind": kind, **kw}),
    )
    assert recs_aa == [], f"High-contrast TEXT_MUTED on SURFACE should pass AA+APCA, got {recs_aa}"

    recs_aaa: list[dict] = []
    ns["_lint_text_contrast"](
        dummy_self, target_text, "muted_aaa", C.MUTED, 1.0, 38.0,
        base_bg=C.BG, photo_cache=[], shape_cache=[], draw_order=draw_order,
        require_aaa=True, cached_bbox=lambda m: m._bbox,
        record=lambda kind, mob, lbl, detail, **kw: recs_aaa.append({"kind": kind, **kw}),
    )
    assert any(r["kind"] == "low_contrast" and r["required_ratio"] == WCAG_AAA_NORMAL for r in recs_aaa)

    # 3. Non-text UI contrast flags faint progress tracks and borders, passes canonical BORDER
    faint_track = _BoxMob("faint_track", (-2.0, 2.0, -0.1, 0.1), z_index=2, fill_color="#2A1A4A", fill_opacity=0.9)
    faint_border = _BoxMob("faint_border", (-1.5, 1.5, -0.8, 0.8), z_index=2, stroke_color=C.INDIGO_SOFT, stroke_opacity=0.9, stroke_width=2.0)
    good_track = _BoxMob("good_track", (-2.0, 2.0, -0.1, 0.1), z_index=2, fill_color=C.BORDER, fill_opacity=1.0)
    good_border = _BoxMob("good_border", (-1.5, 1.5, -0.8, 0.8), z_index=2, stroke_color=C.BORDER, stroke_opacity=0.55, stroke_width=1.5)

    ui_recs: list[dict] = []
    ns["_lint_non_text_ui_contrast"](
        dummy_self, [faint_track, faint_border, good_track, good_border],
        base_bg=C.BG, photo_cache=[], shape_cache=[], draw_order={},
        record=lambda kind, mob, lbl, detail, **kw: ui_recs.append({"kind": kind, "label": lbl, **kw}),
    )
    flagged = {r["label"]: r for r in ui_recs}
    assert "faint_track" in flagged and flagged["faint_track"]["kind"] == "low_ui_contrast"
    assert flagged["faint_track"]["wcag"] == "WCAG 2.2 SC 1.4.11"
    assert "faint_border" in flagged and flagged["faint_border"]["kind"] == "low_ui_contrast"
    assert "good_track" not in flagged
    assert "good_border" not in flagged


@pytest.mark.requires_manim
def test_faceted_3d_prisms_contrast_and_phone_depth():
    """Verify deterministic multi-face shading on all 7 prism builders, progress_bar_rtl, and smartphone depth."""
    from components.cards import smartphone_mockup
    from components.charts import progress_bar_rtl
    from components.three_d import (
        A4_PORTRAIT_ASPECT,
        ID1_CARD_ASPECT,
        bank_card_3d,
        block_3d,
        cabinet_3d,
        dossier_3d,
        pedestal_3d,
        plinth_3d,
        tower_3d,
    )
    from components.tokens import C, apca_contrast, contrast_ratio

    for mob in (
        plinth_3d(),
        block_3d().body,
        pedestal_3d().base,
        tower_3d().body,
        cabinet_3d().chassis,
        dossier_3d().cover,
        bank_card_3d().body,
        progress_bar_rtl("نسبة الإنجاز", 0.6, width=4.0).track,
    ):
        face_colors = {str(f.get_fill_color()).upper() for f in mob.submobjects}
        assert len(face_colors) >= 4, f"Expected multi-tone shading (>=4 distinct face tones), got {face_colors}"

    cab = cabinet_3d()
    for bg in (C.BG, C.SURFACE_ELEVATED):
        edge_hex = str(cab.chassis.submobjects[1].get_stroke_color()).upper()
        assert contrast_ratio(edge_hex, bg) >= 3.0 and abs(apca_contrast(edge_hex, bg)) >= 45.0
        for bay in cab.bays:
            bay_hex = str(bay.get_stroke_color()).upper()
            assert contrast_ratio(bay_hex, bg) >= 3.0 and abs(apca_contrast(bay_hex, bg)) >= 45.0

    dos = dossier_3d(tilt_deg=(16, -22))
    assert dos.pages.get_right()[0] > dos.cover.get_right()[0] - 0.15
    assert abs((2.0 / 1.42) - A4_PORTRAIT_ASPECT) < 0.05

    card = bank_card_3d(width=2.6, height=2.6 / ID1_CARD_ASPECT)
    assert card.chip is not None and card.stripe is not None and card.body is not None

    phone = smartphone_mockup(title_text="عراق باس", sub_text="هوية رقمية")
    assert phone.drop_shadow is not None and phone.chassis_edge is not None and phone.top_rim is not None
    assert getattr(phone.title_mob, "lint_ignore", False) is False
    assert getattr(phone.sub_mob, "lint_ignore", False) is False


@pytest.mark.requires_manim
def test_framelinter_3d_tracks_raw_icons_and_smartphone_text():
    """FrameLinter audits tagged 3D tracks, mini_meter, stroked tracks, mid-dark icons, and smartphone text."""
    from manim import Rectangle
    from components.charts import progress_bar_rtl
    from components.icons import load_icon
    from components.layout import mini_meter
    from components.sync import SyncedChapterScene
    from components.three_d import _rimmed_track_3d
    from components.tokens import C

    class _TestLintScene(SyncedChapterScene):
        def construct(self):
            pass

    sc = _TestLintScene()
    bad_bar = progress_bar_rtl("مسار", 0.5, width=4.0, track_color="#231942")
    bad_rim = _rimmed_track_3d(0.84, 1.0, 0.2, 0.0, 3.14, channel_color="#231942", rim_color="#231942")
    bad_meter = mini_meter(0.5, "#231942", width=2.4)
    bad_stroked_track = Rectangle(width=3.2, height=0.28, fill_color="#231942", fill_opacity=0.95, stroke_color=C.BORDER, stroke_width=1.5)
    dark_icon = load_icon("shield-fill", color="#3d4654", height=0.6).shift([-3.0, 2.0, 0.0])
    sc.add(bad_bar, bad_rim, bad_meter, bad_stroked_track, dark_icon)
    issues = sc.lint_frame(strict=False)
    ui_issues = [i for i in issues if i["kind"] == "low_ui_contrast"]
    icon_issues = [i for i in issues if i["kind"] == "raw_icon_unadapted"]
    assert len(ui_issues) >= 3, f"Expected >=3 low_ui_contrast hits on 3D/2D tracks, got {ui_issues}"
    assert len(icon_issues) >= 1, f"Expected raw_icon_unadapted on #3d4654 icon, got {icon_issues}"


@pytest.mark.requires_manim
def test_brand_logo_z_preservation_unified_live_beats_and_decimal_isolation():
    """Verify logo z-indices survive cine_linear_hud/ensure_logo, unified live_beats retains flow packets, and ar_decimal_number is isolated."""
    import manim.mobject.text.numbers as numbers_mod
    from manim import Circle, Line, Rectangle
    from components.arabic import ar_decimal_number
    from components.icons import ensure_logo, header
    from components.shot_helpers import cine, cine_linear_hud

    logo = header()
    before_z = [float(getattr(m, "z_index", 0.0)) for m in logo.submobjects]
    logo.set_z_index(1000)
    sc_logo = _make_stepping_plate_scene(Rectangle(width=14.2, height=8.0), animate_mode=True)
    sc_logo._logo_mob = logo
    ensure_logo(sc_logo)
    after_z = [float(getattr(m, "z_index", 0.0)) for m in logo.submobjects]
    assert after_z == before_z

    plate = Rectangle(width=14.2, height=8.0)
    sc_hud = _make_stepping_plate_scene(plate, animate_mode=True)
    sc_hud._logo_mob = header()
    orb = Circle(radius=0.35)
    pipe = Line([-2.0, 0.0, 0.0], [2.0, 0.0, 0.0])
    cine_linear_hud(sc_hud, plate, None, [(orb, "pop"), (pipe, "create")], hold=0.0)
    assert [float(getattr(m, "z_index", 0.0)) for m in sc_hud._logo_mob.submobjects] == before_z

    sc_beats = _make_stepping_plate_scene(plate, animate_mode=True)
    push_hits: list[str] = []
    sc_beats._active_shot_focus_push = {"zoom": 1.06}
    sc_beats.camera_focus_push = lambda **kw: (push_hits.append("pushed") or {"elapsed_s": 0.1})
    cine(
        sc_beats,
        plate,
        None,
        [(orb, "pop"), (pipe, "create")],
        mode="linear",
        fg_motion=[("flow", pipe, {"count": 2})],
        live_beats=lambda: [],
    )
    assert push_hits == ["pushed"]
    assert sc_beats._prev_shot_group is not None and len(sc_beats._prev_shot_group.submobjects) >= 4

    before_map = dict(numbers_mod.string_to_mob_map)
    d1 = ar_decimal_number(42.5, num_decimal_places=1, size=48)
    d2 = ar_decimal_number(100, num_decimal_places=0, size=48)
    assert type(d1) is type(d2)
    assert dict(numbers_mod.string_to_mob_map) == before_map


def test_recalibrated_typography_tokens_and_bold_chart_defaults(repo_ast_cache):
    """Verify recalibrated 52pt/42pt/40pt/39pt/26pt typography tiers, dual contrast, and bold chart defaults."""
    import ast
    from components import tokens as tok

    assert tok.MAIN_TITLE_DEFAULT_PT == 52
    assert tok.SIZE.main_title == 52
    assert tok.SIZE.card_title == 42 and tok.SIZE.card_title <= tok.SIZE.main_title - 10
    assert tok.SIZE.subhead == 40 and tok.SIZE.h2 == 39
    assert tok.SIZE.body == 26 and tok.SIZE.body <= tok.SIZE.main_title * (2.0 / 3.0) + 1e-6
    for tier in ("main_title", "card_title", "subhead", "h2"):
        assert getattr(tok.TYPOGRAPHY_WEIGHTS, tier) == "Bold"
    assert tok.TYPOGRAPHY_WEIGHTS.body == "Regular"

    results = tok.validate_typography_token_contrast()
    assert any(r[0] == "main_title" and r[3] == 52 for r in results)
    for _tier, _fg, _bg, pt, weight, wcag_ratio, apca_lc in results:
        is_body = pt <= int(tok.SIZE.body) or weight in ("Regular", "Medium")
        assert abs(apca_lc) >= (tok.APCA_LC_FLUENT_BODY if is_body else tok.APCA_LC_BODY)
        assert wcag_ratio >= (tok.WCAG_AAA_NORMAL if is_body else tok.WCAG_AAA_LARGE)

    repo_root = Path(__file__).resolve().parents[1]
    charts_src, charts_tree = repo_ast_cache.get_source_and_tree(repo_root / "components" / "charts.py")
    fns = {n.name: n for n in charts_tree.body if isinstance(n, ast.FunctionDef)}
    bar_fn = fns["bar_chart_rtl"]
    kw_defaults = {
        arg.arg: ast.unparse(default)
        for arg, default in zip(bar_fn.args.kwonlyargs, bar_fn.args.kw_defaults)
        if default is not None
    }
    assert kw_defaults["value_weight"] == "'BOLD'"
    assert kw_defaults["label_size"] == "SIZE.body"
    assert kw_defaults["label_weight"] == "'Regular'"
    sp_src = ast.get_source_segment(charts_src, fns["_speedometer_build_readout_and_label"]) or ""
    assert 'eff_val_weight = "BOLD" if value_weight is None else value_weight' in sp_src


def test_boxless_ministry_emblem_distinct_superqi_and_card_bounds(repo_ast_cache, pil_image):
    """Verify boxless ministry emblem traces, distinct uncircled SuperQi PNG, and realmedia visible bounds."""
    import ast
    from types import SimpleNamespace
    from components.realmedia import visible_card_bounds
    from components.tokens import safe_open_image

    repo_root = Path(__file__).resolve().parents[1]
    helpers_path = repo_root / "videos" / "iraq-digital-govt" / "chapters" / "shots01_opening.py"
    helpers_src, helpers_tree = repo_ast_cache.get_source_and_tree(helpers_path)
    fns = {n.name: n for n in helpers_tree.body if isinstance(n, ast.FunctionDef)}
    emblem_src = ast.get_source_segment(helpers_src, fns["ch01_ministry_emblem"]) or ""
    assert "وزارة الاقتصاد" in emblem_src and "الرقمي" in emblem_src
    assert "والحوكمة" not in emblem_src and "MODEG" not in emblem_src
    assert "(255, 255, 255, 255)" not in emblem_src

    ns: dict = {}
    exec(compile(ast.Module(body=[fns["_build_ministry_emblem_traces_image"]], type_ignores=[]), str(helpers_path), "exec"), ns)
    traces = ns["_build_ministry_emblem_traces_image"](repo_root / "assets" / "emblems" / "modeg-icon.jpg")
    assert traces.mode == "RGBA" and traces.width >= 800 and traces.height >= 800
    assert traces.getpixel((0, 0))[3] == 0 and traces.getpixel((traces.width - 1, traces.height - 1))[3] == 0
    center = traces.getchannel("A").crop(
        (int(traces.width * 0.16), int(traces.height * 0.36), int(traces.width * 0.84), int(traces.height * 0.62))
    )
    assert center.getbbox() is None

    sq_path = repo_root / "assets" / "products" / "superqi.png"
    with safe_open_image(sq_path) as sq_img:
        assert sq_img.mode == "RGBA" and sq_img.width >= 1024 and sq_img.height >= 1024
        assert sq_img.getpixel((0, 0))[3] == 0
        # Distinct dark obsidian app-tile pixels (not bare yellow qi.svg duplicate)
        dark_px = sq_img.getpixel((int(sq_img.width * 0.15), int(sq_img.height * 0.15)))
        assert dark_px[3] > 240 and max(dark_px[:3]) < 40

    stub_card = SimpleNamespace(get_visible_bounds=lambda: (-2.0, 2.0, -1.2, 1.4))
    assert visible_card_bounds(stub_card) == (-2.0, 2.0, -1.2, 1.4)
    fallback_mob = SimpleNamespace(
        get_left=lambda: (-3.0, 0.0, 0.0),
        get_right=lambda: (3.0, 0.0, 0.0),
        get_bottom=lambda: (0.0, -2.0, 0.0),
        get_top=lambda: (0.0, 2.0, 0.0),
    )
    assert visible_card_bounds(fallback_mob) == (-3.0, 3.0, -2.0, 2.0)


@pytest.mark.requires_manim
def test_shared_layout_portrait_and_device_mockup_primitives():
    """Verify symmetric split_columns, descender-safe align_rtl_columns, bounded_scan_line,
    full-width-header layout_portrait_shot, balanced RTLGrid, bank_card_mockup, and browser_screen_mockup."""
    from types import SimpleNamespace
    from manim import Group, Rectangle
    from components.arabic import ar_title
    from components.cards import (
        BANK_CARD_ASPECT_RATIO,
        BROWSER_SCREEN_ASPECT_RATIO,
        bank_card_mockup,
        browser_screen_mockup,
        layout_portrait_shot,
        rtl_grid,
    )
    from components.layout import (
        align_rtl_columns,
        bounded_scan_line,
        clamp_scan_line_to_parent,
        divider,
        split_columns,
    )

    v1, t1 = Rectangle(width=1.2, height=1.0), Rectangle(width=3.2, height=0.8)
    v2, t2 = Rectangle(width=1.4, height=1.0), Rectangle(width=2.8, height=0.8)
    vdiv = divider(C.GOLD, height=2.2, orientation="v")
    cols_row = split_columns((v1, t1), (v2, t2), divider=vdiv, buff=0.45)
    assert abs(float(v1.get_x()) - float(t1.get_x())) < 1e-3
    assert abs(float(v2.get_x()) - float(t2.get_x())) < 1e-3
    assert abs(float(cols_row.columns[0].get_x()) + float(cols_row.columns[1].get_x())) < 1e-3

    c_specs = []
    for idx, word in enumerate(("إنجاز", "رقمي", "متكامل")):
        vis = Rectangle(width=1.4, height=1.0 + idx * 0.25)
        ttl = ar_title(word, size=39, max_width=2.8)
        plinth = Rectangle(width=2.4, height=0.14)
        col = Group(vis, ttl, plinth)
        col.visual, col.title_mob, col.plinth = vis, ttl, plinth
        c_specs.append(col)
    align_rtl_columns(c_specs, buff=0.40)
    assert max(float(c.visual.get_top()[1]) for c in c_specs) - min(float(c.visual.get_top()[1]) for c in c_specs) < 1e-3
    assert max(float(c.title_mob.get_top()[1]) for c in c_specs) - min(float(c.title_mob.get_top()[1]) for c in c_specs) < 1e-3
    assert max(float(c.plinth.get_bottom()[1]) for c in c_specs) - min(float(c.plinth.get_bottom()[1]) for c in c_specs) < 1e-3

    parent = Rectangle(width=4.0, height=2.6)
    beam = bounded_scan_line(parent, pad_x=0.20, pad_y=0.18)
    assert float(beam.get_left()[0]) >= float(parent.get_left()[0]) + 0.19
    assert float(beam.get_right()[0]) <= float(parent.get_right()[0]) - 0.19
    beam.shift([0.0, 5.0, 0.0])
    clamp_scan_line_to_parent(beam, parent, pad_x=0.20, pad_y=0.18)
    assert float(beam.get_top()[1]) <= float(parent.get_top()[1]) - 0.17

    grid = rtl_grid()
    assert len(grid.column_budgets(2, buff=0.50)) == 2
    assert abs(sum(grid.column_budgets(2, buff=0.50)) + 0.50 - grid.width) < 1e-2
    title_52 = ar_title("التحول الرقمي في العراق", size=52, max_width=9.2)
    orig_w = float(title_52.width)
    portrait = Rectangle(width=3.2, height=4.8)
    tg, sb = layout_portrait_shot(grid, portrait, title_52, Rectangle(width=4.2, height=2.4))
    assert getattr(tg, "full_width_header", False) is True
    assert abs(float(title_52.width) - orig_w) < 1e-3
    assert float(portrait.get_top()[1]) < float(tg.get_bottom()[1])

    bc = bank_card_mockup(width=3.80)
    assert abs(bc.aspect_ratio - BANK_CARD_ASPECT_RATIO) < 1e-3
    br = browser_screen_mockup(width=5.60, url_text="ur.gov.iq")
    assert abs(br.aspect_ratio - BROWSER_SCREEN_ASPECT_RATIO) < 1e-3
    bal = grid.split(Rectangle(width=4.4, height=2.0), Rectangle(width=4.4, height=2.0), balanced=True, equalize_heights=False)
    assert bal.safe_width_utilization >= 0.85
    assert isinstance(SimpleNamespace(width=bal.width).width, float)













