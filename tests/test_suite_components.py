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

pytest.importorskip("manim")

from manim import ORIGIN, Dot, ImageMobject, Rectangle, VGroup, config
import numpy as np
from PIL import Image

import components
from components.arabic import ar_bullets, ar_numeric_expr, ar_paragraph, auto_isolate_bidi
from components.badges import (
    big,
    build_inline_metric_unit,
    icon_badge,
    icon_label_block,
    kpi_badge,
    label_plate,
    pill,
    status_chip,
)
from components.cards import (
    card_row,
    framed_labeled_photo,
    glass_card,
    info_card,
    speaker_portrait_split,
    stat_card,
)
from components.charts import animate_speedometer_gauge, progress_bar_rtl, speedometer_gauge
from components.icons import paired_icon_height
from components.layout import RTLGrid, effective_font_size, reveal_text
from components.shot_helpers import _cine_custom, _cine_graph, _cine_linear, mobile_portrait_card
from components.three_d import _DARK_GAUGE_TRACK, radial_gauge_3d
from components.tokens import (
    APCA_LC_BODY,
    APCA_LC_LARGE,
    C,
    EBU_R95_SIDE_MARGIN_RATIO,
    EBU_R95_TITLE_SAFE_RATIO,
    SAFE_CONTENT_WIDTH,
    SAFE_ZONES,
    SIDE_MARGIN,
    SMPTE_ST_2046_1_ACTION_SAFE,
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
)


# ---------------------------------------------------------------------------
# 1. Card Wrapping, Full-Width Dividers & Sibling Parity
# ---------------------------------------------------------------------------


def test_ar_paragraph_full_width_and_no_stranded_percent_token():
    """ar_paragraph packs lines greedily across available width and never strands a lone % token."""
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


def test_glass_card_and_info_card_full_width_dividers():
    """Card dividers in glass_card and info_card span full inner width (not half-width stubs)."""
    gc = glass_card(
        "الخدمات",
        body="تحول إلكتروني شامل للمؤسسات الحكومية وتقليل المعاملات الورقية",
        width=5.6,
        icon_name="shield-fill",
    )
    gc_div = gc.divider_mob
    assert gc_div is not None
    gc_max_inner = 5.6 - 0.72  # 2 * pad_x (0.36)
    assert gc_div.width >= gc_max_inner * 0.90, (
        f"glass_card divider is a stub: {gc_div.width:.2f} vs inner {gc_max_inner:.2f}"
    )

    ic = info_card(
        "البنية",
        "تطوير مراكز البيانات الوطنية وربط الوزارات بشبكة آمنة",
        width=5.2,
    )
    ic_div = ic.divider_mob
    assert ic_div is not None
    ic_max_inner = 5.2 - 0.64
    assert ic_div.width >= ic_max_inner * 0.90, (
        f"info_card divider is a stub: {ic_div.width:.2f} vs inner {ic_max_inner:.2f}"
    )


def test_card_row_and_grid_2x2_sibling_parity():
    """card_row and RTLGrid.grid_2x2 enforce uniform heights, icon sizing, and divider baselines."""
    c1 = glass_card("الشفافية", body="نص قصير", width=5.2, icon_name="shield-fill")
    c2 = glass_card(
        "الكفاءة",
        body="نص أطول بكثير يشرح كيف يتم اختصار الإجراءات الإدارية والورقية في المؤسسات الحكومية",
        width=5.2,
        icon_name="check-circle-fill",
    )
    row = card_row([c1, c2], buff=0.35)
    assert abs(c1.height - c2.height) < 0.05, f"Row heights mismatch: {c1.height:.2f} vs {c2.height:.2f}"
    d1 = c1.divider_mob
    d2 = c2.divider_mob
    assert d1 is not None and d2 is not None
    assert abs(d1.get_center()[1] - d2.get_center()[1]) < 0.08, (
        f"Divider baselines misaligned: {d1.get_center()[1]:.2f} vs {d2.get_center()[1]:.2f}"
    )
    i1 = c1.icon_mob
    i2 = c2.icon_mob
    assert i1 is not None and i2 is not None
    assert abs(i1.height - i2.height) < 0.08
    assert row.width > 0

    grid = RTLGrid()
    cards_4 = [
        glass_card("الأمن", body="حماية البيانات", width=5.2, min_height=1.9, height_budget=2.65, icon_name="shield-fill"),
        glass_card("الربط", body="تكامل البيانات", width=5.2, min_height=1.9, height_budget=2.65, icon_name="globe"),
        glass_card("السرعة", body="إنجاز فوري", width=5.2, min_height=1.9, height_budget=2.65, icon_name="lightning-fill"),
        glass_card("الدقة", body="تقليل الأخطاء", width=5.2, min_height=1.9, height_budget=2.65, icon_name="check-circle-fill"),
    ]
    g2x2 = grid.grid_2x2(cards_4)
    heights = [c.height for c in cards_4]
    assert max(heights) - min(heights) < 0.06, f"grid_2x2 heights not uniform: {heights}"
    assert g2x2.height <= 5.85


def test_framed_labeled_photo_bounded_scrim_and_sibling_parity(tmp_path: Path):
    """framed_labeled_photo bounds caption/scrim inside photo frame and unifies sibling scrim heights."""
    img_path = tmp_path / "sample_photo.png"
    Image.new("RGB", (640, 400), (40, 70, 120)).save(img_path)

    p1 = framed_labeled_photo(img_path, "بغداد", width=4.2, height=2.6)
    p2 = framed_labeled_photo(
        img_path,
        "مركز البيانات الوطني في العاصمة بغداد",
        width=4.2,
        height=2.6,
    )
    for p in (p1, p2):
        photo = p._framed_photo_spec["photo_ref"]
        scrim = p.strip
        assert scrim.width <= photo.width + 0.05
        assert scrim.height <= photo.height + 0.05
        assert scrim.get_bottom()[1] >= photo.get_bottom()[1] - 0.06

    card_row([p1, p2], buff=0.4)
    s1 = p1.strip
    s2 = p2.strip
    assert abs(s1.height - s2.height) < 0.05, (
        f"Sibling photo scrim heights not unified: {s1.height:.2f} vs {s2.height:.2f}"
    )


# ---------------------------------------------------------------------------
# 2. Inner SVG Glyph 1.33x Sizing & Circular Badge Anti-Clipping
# ---------------------------------------------------------------------------


def test_paired_icon_height_handles_ar_multiline_and_inner_glyph_scales():
    """paired_icon_height uses single-line height on _is_ar_multiline and icon_badge scales inner glyph to ~1.33x."""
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


def test_circular_icon_badge_never_clips_inner_glyph():
    """Circular icon_badge keeps the inner glyph diagonal strictly inside the circular container."""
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


def test_kpi_badge_keeps_large_value_and_unit_on_single_line():
    """kpi_badge keeps large metric values and Arabic units on ONE horizontal baseline."""
    badge = kpi_badge("400", "الإيرادات الرقمية", unit="مليار دينار", width=5.2)
    val_mob = badge.value_mob
    unit_mob = badge.unit_mob
    assert val_mob is not None and unit_mob is not None
    assert abs(val_mob.get_center()[1] - unit_mob.get_center()[1]) < max(val_mob.height, unit_mob.height) * 0.45, (
        f"kpi_badge stacked unit vertically: val_y={val_mob.get_center()[1]:.2f}, unit_y={unit_mob.get_center()[1]:.2f}"
    )
    assert badge.width <= 5.55


def test_canonical_arabic_bidi_unary_plus_rule():
    """ar_numeric_expr and auto_isolate_bidi enforce ONE canonical leading-+ rule and preserve binary +."""
    assert ar_numeric_expr("75+") == "\u2066+75\u2069"
    assert ar_numeric_expr("+75") == "\u2066+75\u2069"
    assert ar_numeric_expr("15%+") == "\u2066+%15\u2069"
    assert ar_numeric_expr("+%15") == "\u2066+%15\u2069"
    once = auto_isolate_bidi("أكثر من 75+ خدمة ونمو 15%+ سنوياً")
    twice = auto_isolate_bidi(once)
    assert once == twice
    assert "\u2066+75\u2069" in once
    assert "\u2066+%15\u2069" in once
    binary = auto_isolate_bidi("المجموع 3 + 5 خدمات")
    assert "3" in binary and "5" in binary and "+" in binary


# ---------------------------------------------------------------------------
# 4. High-Contrast 3D Gauges & Unfrozen Background Plates
# ---------------------------------------------------------------------------


def test_radial_gauge_3d_and_progress_bar_dark_track_and_flat_subtitle():
    """radial_gauge_3d and progress_bar_rtl use dark-mode tracks, WCAG AA contrast, and flat subtitles."""
    gauge = radial_gauge_3d(0.72, subtitle="نسبة الإنجاز", color=C.TEXT_LAVENDER)
    assert _DARK_GAUGE_TRACK.upper() != "#8B7AA8"
    assert gauge.track_color.upper() != "#8B7AA8"
    assert contrast_ratio(C.TEXT_LAVENDER, _DARK_GAUGE_TRACK) >= 3.0
    assert gauge.subtitle is not None
    # Readout and subtitle must be flat and camera-facing (zero Z tilt across all vertices).
    assert float(np.ptp(gauge.readout.get_all_points()[:, 2])) < 1e-4
    assert float(np.ptp(gauge.subtitle.get_all_points()[:, 2])) < 1e-4

    bar = progress_bar_rtl("التقدم الرقمي", 0.68, width=5.6)
    track = bar.track
    assert track.get_fill_color().to_hex().upper() != "#8B7AA8"
    assert bar.width > 0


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


def _make_dummy_plate() -> ImageMobject:
    arr = np.full((64, 112, 3), 30, dtype=np.uint8)
    plate = ImageMobject(arr)
    plate.scale_to_fit_width(config.frame_width)
    return plate


def test_background_plates_stay_unfrozen_across_animation_helpers():
    """reveal_text, _cine_graph, _cine_linear, and _cine_custom keep background plates drifting."""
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
    _cine_graph(s2, plate2, big("مخطط", size=48), chunks=[n1, n2])
    assert plate2.width > w0 + 1e-4, "Plate froze during _cine_graph"

    plate3 = _make_dummy_plate()
    s3 = _DummyPlateScene(plate3)
    w0 = plate3.width
    _cine_linear(s3, plate3, big("مسار", size=48), steps=[(Rectangle(width=1.0, height=0.6), "pop")])
    assert plate3.width > w0 + 1e-4, "Plate froze during _cine_linear"

    plate4 = _make_dummy_plate()
    s4 = _DummyPlateScene(plate4)
    w0 = plate4.width
    hero = VGroup(Rectangle(width=1.4, height=0.9))
    _cine_custom(
        s4,
        plate4,
        big("مخصص", size=48),
        chunks=[hero],
        animate_fn=lambda sc, _hd: sc.wait(0.6),
    )
    assert plate4.width > w0 + 1e-4, "Plate froze during _cine_custom"


# ---------------------------------------------------------------------------
# 5. Dead Export Audit
# ---------------------------------------------------------------------------


def test_dead_exports_pruned_and_active_exports_intact():
    """components._EXPORT_MAP excludes pruned dead builders while preserving active API."""
    pruned = {
        "arc_gauge_3d",
        "emblem_medallion",
        "paper_sheet",
        "simple_icon",
        "safe_bounds",
        "assemble_rgba",
        "shadow_layer",
        "rounded_mask",
    }
    assert pruned.isdisjoint(components._EXPORT_MAP.keys())

    required = {
        "ShotScene",
        "FrameLinter",
        "WordCuedScene",
        "glass_card",
        "info_card",
        "kpi_badge",
        "icon_badge",
        "radial_gauge_3d",
        "progress_bar_rtl",
        "RTLGrid",
        "ar_paragraph",
        "ar",
        "speedometer_gauge",
        "animate_speedometer_gauge",
        "build_inline_metric_unit",
        "atomic_icon_text_row",
        "speaker_portrait_split",
        "SAFE_CONTENT_WIDTH",
        "OPACITY",
    }
    assert required <= set(components._EXPORT_MAP.keys())


# ---------------------------------------------------------------------------
# 6. Wave 34B-2 — All 7 User Visual Directives
# ---------------------------------------------------------------------------


def test_dual_color_single_line_kpi_badge_and_overrides():
    """Directive 1: kpi_badge & build_inline_metric_unit keep value+unit on 1 RTL line with distinct colors."""
    badge = kpi_badge("590", "القرارات المنفذة", unit="قرار وزاري", accent=C.GOLD, width=5.4)
    assert badge.value_mob is not None and badge.unit_mob is not None
    assert abs(badge.value_mob.get_center()[1] - badge.unit_mob.get_center()[1]) < 0.08
    assert badge.value_mob.get_center()[0] > badge.unit_mob.get_center()[0]
    assert badge.value_color.upper() != badge.unit_color.upper()

    # Overridable value_color / unit_color and anti-monochrome guard when accent=CREAM
    custom = kpi_badge(
        "590",
        "القرارات",
        unit="قرار وزاري",
        value_color=C.ACCENT,
        unit_color=C.TEXT_SOFT,
        width=5.4,
    )
    assert custom.value_color.upper() == C.ACCENT.upper()
    assert custom.unit_color.upper() == C.TEXT_SOFT.upper()

    line, _v, _u = build_inline_metric_unit("590", "قرار وزاري", value_color=C.CREAM, unit_color=None)
    assert line.value_color.upper() != line.unit_color.upper()


def test_atomic_same_line_icon_and_text_alignment():
    """Directive 2: paired icons stay atomically on the exact same horizontal row as their text."""
    gc = glass_card("التحول الرقمي", body="نص موجز", icon_name="shield-fill", width=5.6)
    assert gc.icon_mob.get_center()[0] > gc.title_mob.get_center()[0]
    assert abs(gc.icon_mob.get_center()[1] - gc.title_mob.get_center()[1]) < 0.08

    ic_centered = info_card("الحوكمة", subtitle="خدمة إلكترونية", icon_name="globe", aligned_edge=ORIGIN, width=5.4)
    assert ic_centered.icon_mob.get_center()[0] > ic_centered.title_mob.get_center()[0]
    assert abs(ic_centered.icon_mob.get_center()[1] - ic_centered.title_mob.get_center()[1]) < 0.08

    kb = kpi_badge("590", "القرارات", unit="قرار", icon_name="check-circle-fill", width=5.6)
    assert kb.icon_mob.get_center()[0] > kb.metric_line.get_center()[0]
    assert abs(kb.icon_mob.get_center()[1] - kb.metric_line.get_center()[1]) < 0.08

    chip = status_chip("نظام فعال", icon_name="check-circle-fill")
    assert chip.icon_mob.get_center()[0] > chip.text_mob.get_center()[0]
    assert abs(chip.icon_mob.get_center()[1] - chip.text_mob.get_center()[1]) < 0.08


def test_card_and_badge_opacity_bump_clamped():
    """Directive 3: card/badge/pill opacities are gently increased (+0.08..+0.10) and clamped <= 0.94."""
    assert resolve_card_opacity(0.78) == 0.88
    assert resolve_card_opacity(0.82) == 0.90
    assert resolve_card_opacity(0.95) == 0.94
    assert resolve_card_opacity(0.0) == 0.0

    gc = glass_card("الشفافية", body="نص تجريبي")
    ic = info_card("الكفاءة", subtitle="نص تجريبي")
    sc = stat_card("590", "قرارات", unit="قرار")
    kb = kpi_badge("590", "قرارات", unit="قرار")
    pl = label_plate(big("بطاقة", size=38))
    pi = pill(big("شارة", size=38), C.GOLD)
    for op in (
        gc.fill_opacity,
        ic.fill_opacity,
        sc.fill_opacity,
        kb.fill_opacity,
        pl[0].get_fill_opacity(),
        pi[0].get_fill_opacity(),
    ):
        assert 0.84 <= op <= 0.94, f"Expected bumped translucent opacity in [0.84, 0.94], got {op}"


def test_single_speaker_portrait_defaults_to_right():
    """Directive 4: single-speaker portrait split places portrait on RIGHT and content on LEFT by default."""
    portrait = Rectangle(width=2.4, height=3.6)
    quote_card = glass_card("تصريح رسمي", body="العمل مستمر لتطوير الخدمات الرقمية", width=7.2)
    split = speaker_portrait_split(portrait, quote_card)
    assert split.portrait_side == "RIGHT"
    assert portrait.get_center()[0] > quote_card.get_center()[0]
    assert split.width <= SAFE_CONTENT_WIDTH + 0.05

    grid = RTLGrid()
    p2 = Rectangle(width=2.4, height=3.6)
    c2 = glass_card("تصريح", body="الخدمات الرقمية في توسع مستمر", width=7.0)
    placed = grid.speaker_split(p2, c2)
    assert p2.get_center()[0] > c2.get_center()[0]
    assert placed.width <= grid.width + 0.05


def test_80_percent_safe_width_and_single_line_bullets():
    """Directive 5: 10% side margins / 80% active width (11.38) and single-line ar_bullets by default."""
    assert abs(SAFE_CONTENT_WIDTH - 11.38) < 0.02
    assert abs(SIDE_MARGIN - 1.42) < 0.02
    assert abs(RTLGrid().width - SAFE_CONTENT_WIDTH) < 0.02

    full = glass_card("نطاق العمل", body="عرض كامل ضمن الهوامش الآمنة", full_width=True)
    assert SAFE_CONTENT_WIDTH - 0.12 <= full.width <= SAFE_CONTENT_WIDTH + 1e-3
    placed_full = RTLGrid().place_in_body(full, strict=True)
    assert placed_full.width <= SAFE_CONTENT_WIDTH + 1e-3

    bl = ar_bullets(
        [
            "الحساب: تفعيل الهوية الرقمية الموحدة للمواطن",
            "الدفع: بوابة إلكترونية مرتبطة بالبنك المركزي",
        ],
        icon_name="check-circle-fill",
    )
    assert bl.width <= SAFE_CONTENT_WIDTH + 0.05
    for row in bl.rows:
        assert not getattr(row.text_mob, "_is_ar_multiline", False)
        assert row.marker.get_center()[0] > row.text_mob.get_center()[0]
        assert abs(row.marker.get_center()[1] - row.text_mob.get_center()[1]) < 0.08


def test_speedometer_gauge_open_arc_needle_animation_and_sizes():
    """Directive 6: open 180°-220° speedometer_gauge with ticks, moving needle, and hero/compact sizes."""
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


def test_no_fake_bullets_on_wrapped_prose_inside_cards():
    """Directive 7: flowing prose inside glass_card/info_card has ZERO bullet dots; distinct items get 1-line bullets."""
    prose = "تعمل الحكومة على ربط المؤسسات والوزارات عبر شبكة رقمية موحدة تختصر الوقت وتقلل المعاملات الورقية بشكل ملموس"
    gc_prose = glass_card("ملخص الخطة", paragraph=prose, width=7.2)
    prose_dots = [m for m in gc_prose.body_mob.get_family() if isinstance(m, Dot)]
    assert len(prose_dots) == 0, f"Found fake bullet dots on wrapped prose: {len(prose_dots)}"

    # Passing a bare str to bullets= must also route to prose with zero fake bullets
    gc_str = glass_card("اقتباس", bullets=prose, width=7.2)
    str_dots = [m for m in gc_str.body_mob.get_family() if isinstance(m, Dot)]
    assert len(str_dots) == 0

    # Distinct list items get exactly 1 bullet marker per item, each on 1 line
    gc_list = glass_card(
        "المتطلبات",
        items=["تحديث البنية التحتية", "توحيد قواعد البيانات", "تأمين بوابات الدفع"],
        width=8.6,
    )
    assert len(gc_list.body_mob.rows) == 3
    for row in gc_list.body_mob.rows:
        assert not getattr(row.text_mob, "_is_ar_multiline", False)


def test_primary_greater_than_secondary_visual_and_typography_hierarchy():
    """Directive 8: strict Primary > Secondary element scale and word/typography hierarchy."""
    # 1. Visual element scale: default asymmetric split widths, RTLGrid.split, portrait split, hero vs compact gauges
    grid = RTLGrid()
    pri_w, sec_w = grid.split_widths()
    assert pri_w > sec_w
    assert abs((pri_w + sec_w + 0.50) - grid.width) < 0.05

    hero_box = Rectangle(width=2.8, height=2.2)
    detail_card = glass_card("تفاصيل إضافية", body="شرح مختصر للدعم الثانوي", width=5.6)
    split = grid.split(hero_box, detail_card)
    assert split.primary_mob.get_center()[0] > split.secondary_mob.get_center()[0]
    assert split.primary_mob.width > split.secondary_mob.width

    small_portrait = Rectangle(width=1.5, height=2.25)
    bio_card = glass_card("نبذة", body="مسؤول حكومي في قطاع التحول الرقمي", width=5.4)
    p_split = speaker_portrait_split(small_portrait, bio_card)
    assert p_split.portrait_mob.get_center()[0] > p_split.content_mob.get_center()[0]
    assert p_split.portrait_mob.height >= p_split.content_mob.height

    hero_sp = speedometer_gauge(42, "العراق", size="hero")
    compact_sp = speedometer_gauge(86, "السعودية", size="compact")
    assert hero_sp.width > compact_sp.width * 1.25

    hero_3d = radial_gauge_3d(0.65, subtitle="المؤشر", size="hero")
    compact_3d = radial_gauge_3d(0.65, subtitle="مقارنة", size="compact")
    assert hero_3d.ring.width > compact_3d.ring.width * 1.35

    # 2. Word & typography font-size hierarchy (never primary <= secondary)
    assert enforce_typography_hierarchy(38, 38) == (42, 38)
    assert enforce_typography_hierarchy(44, 50) == (44, 40)

    gc = glass_card("العنوان الرئيسي", body="نص ثانوي توضيحي", title_size=38, body_size=38)
    assert effective_font_size(gc.title_mob) > effective_font_size(gc.body_mob)

    ic = info_card("المؤشر الأساسي", subtitle="وصف فرعي", title_size=38, sub_size=42, width=5.4)
    assert effective_font_size(ic.title_mob) > effective_font_size(ic.body_mob)

    kb = kpi_badge("590", "القرارات المنفذة", unit="قرار وزاري", sublabel="خلال عام واحد", width=5.8)
    assert effective_font_size(kb.value_mob) > effective_font_size(kb.unit_mob)
    assert effective_font_size(kb.value_mob) > effective_font_size(kb.label_mob)
    assert effective_font_size(kb.label_mob) > effective_font_size(kb.sublabel_mob)

    hdr = grid.header_zone("عنوان اللقطة", subtitle="تفصيل فرعي", kicker="المحور الأول", title_size=38, sub_size=38)
    assert effective_font_size(hdr.title_mob) > effective_font_size(hdr.subtitle_mob)
    assert effective_font_size(hdr.title_mob) > effective_font_size(hdr.kicker_mob)

    pbar = progress_bar_rtl("نسبة الإنجاز", 0.72, value_text="72%", is_percent=True)
    assert effective_font_size(pbar.value_mob) > effective_font_size(pbar.label_mob)

    assert effective_font_size(hero_sp.readout) > effective_font_size(hero_sp.label_mob)
    assert effective_font_size(hero_3d.readout) > effective_font_size(hero_3d.subtitle)

    ilb = icon_label_block("نقطة رئيسية", subtitle="شرح فرعي مختصر", title_size=38, sub_size=38)
    assert effective_font_size(ilb.title_mob) > effective_font_size(ilb.subtitle_mob)

    import inspect
    mp_sig = inspect.signature(mobile_portrait_card)
    assert mp_sig.parameters["name_size"].default > mp_sig.parameters["role_size"].default


def test_apca_and_wcag_contrast_enforcement_and_ebu_r95_smpte_safe_zones():
    """Modern standards: APCA (Lc >= 60 body, >= 45 large) + WCAG 2.2 AA and EBU R95 / SMPTE ST 2046-1."""
    # 1. APCA-W3 reference polarity & exhaustive palette validation (WCAG 2.2 AA + APCA)
    assert apca_contrast("#FFFFFF", C.BG) < -100.0
    assert apca_contrast(C.BG, "#FFFFFF") > 95.0
    assert apca_contrast(C.BG, C.BG) == 0.0

    wcag_results = validate_all_wcag_pairs()
    apca_results = validate_all_apca_pairs()
    assert len(wcag_results) > 20
    assert len(apca_results) > 20

    # 2. ensure_contrast / text_color / ui_color reject WCAG-only or low-APCA custom colors
    # #7E72A8 has WCAG ~4.45 on C.BG and APCA |Lc| ~31 (< 60 body, < 45 large)
    fixed_body = text_color("#7E72A8", C.BG, large=False)
    assert contrast_ok(fixed_body, C.BG, large=False)
    assert abs(apca_contrast(fixed_body, C.BG)) >= APCA_LC_BODY

    fixed_title = text_color("#7E72A8", C.BG, large=True)
    assert contrast_ok(fixed_title, C.BG, large=True)
    assert abs(apca_contrast(fixed_title, C.BG)) >= APCA_LC_LARGE

    fixed_ui = ui_color("#5A4A8A", C.SURFACE)
    assert contrast_ok(fixed_ui, C.SURFACE, large=True)
    assert abs(apca_contrast(fixed_ui, C.SURFACE)) >= APCA_LC_LARGE

    # Custom color that passes WCAG 2.2 AA (>= 4.5:1) on BG (#00B383 -> 7.33:1) but fails APCA body (|Lc| ~49.7 < 60)
    lifted = ensure_contrast("#00B383", C.BG, large=False)
    assert lifted != "#00B383"
    assert apca_contrast_ok(lifted, C.BG, large=False)
    assert contrast_ratio(lifted, C.BG) >= 4.5

    # 3. Rendered badge, card, and gauge foregrounds meet APCA + WCAG 2.2 AA
    kb = kpi_badge("590", "القرارات", unit="قرار وزاري", accent=C.ACCENT, width=5.4)
    assert contrast_ok(kb.value_color, C.SURFACE_BADGE, large=True)
    assert contrast_ok(kb.unit_color, C.SURFACE_BADGE, large=False)

    sp = speedometer_gauge(72, "العراق", color=C.GOOD, size="hero")
    assert contrast_ok(sp.readout.get_color().to_hex(), C.BG, large=True)
    assert contrast_ok(sp.label_mob.get_color().to_hex(), C.BG, large=False)

    g3d = radial_gauge_3d(0.72, subtitle="نسبة الإنجاز", color=C.ACCENT)
    assert contrast_ok(g3d.readout.get_color().to_hex(), C.SURFACE_CARD, large=False)
    assert contrast_ok(g3d.subtitle.get_color().to_hex(), C.BG, large=False)

    # 4. EBU R95 / SMPTE ST 2046-1 explicit safe-zone geometry defaults (10% side margins, 80% safe width)
    assert EBU_R95_TITLE_SAFE_RATIO == 0.80
    assert EBU_R95_SIDE_MARGIN_RATIO == 0.10
    assert SMPTE_ST_2046_1_ACTION_SAFE == 0.93
    assert "EBU R95" in SAFE_ZONES.standard and "SMPTE ST 2046-1" in SAFE_ZONES.standard
    assert SAFE_ZONES.safe_content_width == SAFE_CONTENT_WIDTH == 11.38
    assert SAFE_ZONES.side_margin == SIDE_MARGIN == 1.42
    assert abs(RTLGrid().width - SAFE_ZONES.safe_content_width) < 1e-6
    for sym in ("apca_contrast", "apca_contrast_ok", "contrast_ok", "validate_all_apca_pairs", "SAFE_ZONES"):
        assert sym in components._EXPORT_MAP


def test_wcag30_working_draft_fluent_apca_hierarchy_and_cognitive_budget():
    """Headless-safe WCAG 3.0 Working Draft check: APCA Lc >= 75 fluent body / >= 60 body / >= 45 large,
    WCAG_30_STANDARDS, WCAG_30_COGNITIVE_BUDGET, and Primary > Secondary hierarchy enforcement."""
    from components import (
        APCA_LC_BODY,
        APCA_LC_FLUENT_BODY,
        APCA_LC_LARGE,
        SAFE_ZONES,
        SIZE,
        WCAG_30_COGNITIVE_BUDGET,
        WCAG_30_STANDARDS,
        apca_contrast,
        apca_contrast_ok,
        validate_wcag30_hierarchy,
    )
    from components.tokens import ensure_contrast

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
    for sym in ("APCA_LC_FLUENT_BODY", "WCAG_30_STANDARDS", "WCAG_30_COGNITIVE_BUDGET", "validate_wcag30_hierarchy"):
        assert sym in components._EXPORT_MAP




