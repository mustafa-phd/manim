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

from manim import ImageMobject, Rectangle, VGroup, config
import numpy as np
from PIL import Image

import components
from components.arabic import ar_numeric_expr, ar_paragraph, auto_isolate_bidi
from components.badges import big, icon_badge, kpi_badge
from components.cards import (
    card_row,
    framed_labeled_photo,
    glass_card,
    info_card,
)
from components.charts import progress_bar_rtl
from components.icons import paired_icon_height
from components.layout import RTLGrid, reveal_text
from components.shot_helpers import _cine_custom, _cine_graph, _cine_linear
from components.three_d import _DARK_GAUGE_TRACK, radial_gauge_3d
from components.tokens import C, contrast_ratio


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
    }
    assert required <= set(components._EXPORT_MAP.keys())
