"""Unit tests for the shared ``components/`` package.

Covers core component defect groups:
1. Full-width Arabic paragraph/card wrapping, full-width dividers, sibling parity,
   and bounded ``framed_labeled_photo`` caption scrims.
2. Inner SVG glyph ``1.33x`` paired-text sizing and circular ``icon_badge`` anti-clipping.
3. Single-line ``kpi_badge`` layout and canonical Arabic BiDi unary ``+`` rule.
4. High-contrast dark-mode ``radial_gauge_3d`` / ``progress_bar_rtl`` and unfrozen
   background plate Ken Burns drift across animation helpers.
5. Pruned dead exports in ``components._EXPORT_MAP`` with active exports intact.
"""

from __future__ import annotations

import ast
import importlib
import inspect
import math
import re
import sys
import types
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent

from conftest import (  # noqa: E402
    _DEFAULT_FRAME_HEIGHT,
    _DEFAULT_FRAME_WIDTH,
    FakeMobject,
    FakeVec,
    StubScene,
    _has_module,
    install_fake_manim_plate,
)
import components  # noqa: E402
from components import arabic, tokens as tok  # noqa: E402
from components.arabic import ar_numeric_expr, auto_isolate_bidi  # noqa: E402
from components.tokens import (  # noqa: E402
    APCA_LC_BODY,
    APCA_LC_FLUENT_BODY,
    APCA_LC_LARGE,
    C,
    EBU_R95_SIDE_MARGIN_RATIO,
    EBU_R95_TITLE_SAFE_RATIO,
    SAFE_CONTENT_WIDTH,
    SAFE_ZONES,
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
    text_color,
    ui_color,
    validate_all_apca_pairs,
    validate_all_wcag_pairs,
    validate_wcag30_hierarchy,
)


@pytest.fixture(scope="session")
def pil_filter():
    from PIL import ImageFilter

    return ImageFilter


def _make_layout_stub_mob(text: str = "", width: float = 0.5, height: float = 0.5) -> FakeMobject:
    m = FakeMobject(width=width, height=height, text=text, label=text, source_text=text)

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

    m.shift, m.match_y, m.align_to = _shift, _match_y, (lambda other, _edge: _match_y(other))
    return m


def _make_layout_stub_group(*items) -> FakeMobject:
    g = _make_layout_stub_mob("", width=0.0, height=0.0)
    g.submobjects = list(items)

    def _recompute():
        if not g.submobjects:
            g._w = g._h = g._x = g._y = 0.0
            return
        xs = [(m.get_left()[0], m.get_right()[0]) for m in g.submobjects]
        ys = [(m.get_bottom()[1], m.get_top()[1]) for m in g.submobjects]
        left, right = min(a for a, _ in xs), max(b for _, b in xs)
        bottom, top = min(a for a, _ in ys), max(b for _, b in ys)
        g._w, g._h, g._x, g._y = right - left, top - bottom, (left + right) / 2.0, (bottom + top) / 2.0

    def _arrange(direction, buff: float = 0.2, **_kw):
        cursor = 0.0
        vertical = direction == (0.0, -1.0, 0.0)
        for m in g.submobjects:
            delta = (
                (0.0, (cursor - m.height / 2.0) - m.get_center()[1], 0.0)
                if vertical
                else ((cursor + m.width / 2.0) - m.get_center()[0], 0.0, 0.0)
            )
            m.shift(delta)
            cursor = cursor - (m.height + float(buff)) if vertical else cursor + (m.width + float(buff))
        _recompute()
        return g

    g.arrange = _arrange
    _recompute()
    return g


def _build_sync_stub_modules(monkeypatch) -> types.SimpleNamespace:
    if "numpy" not in sys.modules and not _has_module("numpy"):
        stub_np = types.ModuleType("numpy")
        stub_np.array = lambda vals, dtype=float: FakeVec(vals)
        stub_np.linalg = types.SimpleNamespace(norm=lambda v: math.sqrt(sum(float(x) * float(x) for x in v)))
        monkeypatch.setitem(sys.modules, "numpy", stub_np)
    _StubPrism = type("_StubPrism", (FakeMobject,), {})
    _StubImage = type("_StubImage", (FakeMobject,), {})

    class _StubText(FakeMobject):
        def __init__(self, text="نص", **kw):
            super().__init__(width=kw.pop("width", 2.0), height=kw.pop("height", 1.0), source_text=text, **kw)

    class _StubThreeDScene(StubScene):
        def __init__(self, *args, **kwargs):
            super().__init__()
            self._fixed_in_frame = self.fixed

    stub_manim = types.ModuleType("manim")
    stub_manim.config = types.SimpleNamespace(
        frame_rate=30.0, frame_width=_DEFAULT_FRAME_WIDTH, frame_height=_DEFAULT_FRAME_HEIGHT
    )
    for name in (
        "Cube",
        "Cylinder",
        "DashedLine",
        "DecimalNumber",
        "Line",
        "Line3D",
        "MarkupText",
        "MathTex",
        "Paragraph",
        "Sphere",
        "Surface",
        "SVGMobject",
        "Tex",
        "Torus",
    ):
        setattr(stub_manim, name, type(name, (FakeMobject,), {}))
    stub_manim.Prism = _StubPrism
    stub_manim.Text = _StubText
    stub_manim.ImageMobject = _StubImage
    stub_manim.ThreeDScene = _StubThreeDScene

    stub_arabic = types.ModuleType("components.arabic")
    for fn in ("active_word_timestamps", "resolve_word_timestamps_for_text", "set_active_word_timestamps"):
        setattr(stub_arabic, fn, lambda *a, **k: None)
    stub_layout = types.ModuleType("components.layout")
    stub_layout.REPO_ROOT, stub_layout.SAFE_X = Path(REPO_ROOT), _DEFAULT_FRAME_WIDTH * 0.4
    stub_layout.SAFE_Y, stub_layout.SAFE_Y_BOTTOM = _DEFAULT_FRAME_HEIGHT * 0.4, -_DEFAULT_FRAME_HEIGHT * 0.4

    import components.tokens as real_tokens

    stub_tokens = types.ModuleType("components.tokens")
    for k in (
        "MAIN_TITLE_DEFAULT_PT",
        "SCALE_HIERARCHY",
        "SFX_MAX_GAIN_DB",
        "SFX_PRESETS",
        "WCAG_AA_LARGE",
        "WCAG_AA_NORMAL",
        "WCAG_AAA_LARGE",
        "WCAG_AAA_NORMAL",
        "clear_fg_motion_updaters",
        "clear_scene_fg_motion",
        "filter_pure_2d_hud_targets",
        "is_text_mobject",
        "is_world_3d_mob",
    ):
        setattr(stub_tokens, k, getattr(real_tokens, k))
    stub_tokens.__dict__.update(
        APCA_LC_BODY=60.0,
        APCA_LC_LARGE=45.0,
        C=types.SimpleNamespace(BG="#0A0E1A"),
        EASE=types.SimpleNamespace(standard=lambda t: t, exit=lambda t: t, enter=lambda t: t),
        FONT="Noto Kufi Arabic",
        MIN_FONT_SIZE=38,
        REPO_ROOT=Path(REPO_ROOT),
        _atomic_write_text=lambda *a, **k: None,
        alpha_composite_hex=lambda fg, bg, a: fg,
        apca_contrast=lambda *a, **k: 80.0,
        contrast_ratio=lambda *a, **k: 10.0,
        luminance=lambda *a, **k: 0.5,
        rgb_to_hex=lambda *a, **k: "#FFFFFF",
        wcag_ok=lambda *a, **k: True,
    )
    for mod_name, mod_obj in (
        ("manim", stub_manim),
        ("components.arabic", stub_arabic),
        ("components.layout", stub_layout),
        ("components.tokens", stub_tokens),
    ):
        monkeypatch.setitem(sys.modules, mod_name, mod_obj)
    return types.SimpleNamespace(Mob=FakeMobject, Prism=_StubPrism, Text=_StubText, Image=_StubImage)


def load_component_with_stub_manim(monkeypatch, target: str, *, prefer_real_manim: bool = False):
    """Unified parameterized loader for `components.sync` or `components.badges` under stubbed or real Manim."""
    if target == "sync":
        if "manim" in sys.modules or _has_module("manim"):
            return importlib.import_module("components.sync"), None
        stubs = _build_sync_stub_modules(monkeypatch)
        monkeypatch.delitem(sys.modules, "components.sync", raising=False)
        sync_mod = importlib.import_module("components.sync")
        monkeypatch.setitem(sys.modules, "components.sync", sync_mod)
        return sync_mod, stubs
    if target != "badges":
        raise ValueError(f"Unsupported stub Manim target: {target!r}")
    if prefer_real_manim and _has_module("manim"):
        return importlib.import_module("components.badges")
    fake_manim = types.ModuleType("manim")
    fake_manim.__dict__.update(
        UP=(0.0, 1.0, 0.0),
        DOWN=(0.0, -1.0, 0.0),
        LEFT=(-1.0, 0.0, 0.0),
        RIGHT=(1.0, 0.0, 0.0),
        ORIGIN=(0.0, 0.0, 0.0),
        VGroup=_make_layout_stub_group,
        Group=_make_layout_stub_group,
        BOLD="BOLD",
        Circle=lambda radius=0.1, **_kw: _make_layout_stub_mob("%o", width=radius * 2, height=radius * 2),
        Line=lambda start, end, **_kw: _make_layout_stub_mob(
            "/", width=abs(end[0] - start[0]), height=abs(end[1] - start[1])
        ),
        RoundedRectangle=lambda width=1.0, height=1.0, **_kw: _make_layout_stub_mob("rect", width=width, height=height),
        MarkupText=lambda text, **_kw: _make_layout_stub_mob(text, width=max(0.25, 0.22 * len(str(text))), height=0.5),
    )
    fake_icons = types.ModuleType("components.icons")
    fake_icons.__dict__.update(
        DEFAULT_ICON_SECONDARY_FALLBACKS={},
        ICONS_ROOT=Path("."),
        harmonious_secondary_color=lambda c, bg: c,
        flatten_icon_layers=lambda m: m,
        load_icon=lambda *a, **kw: _make_layout_stub_mob("icon"),
        paired_icon_height=lambda *a, **kw: 0.5,
        resolve_icon_path=lambda *a, **kw: Path("."),
    )
    fake_layout = types.ModuleType("components.layout")
    fake_layout.__dict__.update(
        LayoutOverflowError=RuntimeError,
        divider=lambda *a, **kw: _make_layout_stub_mob("divider"),
        fit=lambda m, **_kw: m,
        centered_stack=lambda *items, buff=0.22, **_kw: _make_layout_stub_group(*items).arrange(
            fake_manim.DOWN, buff=buff
        ),
    )
    for mod_name, mod_obj in (
        ("manim", fake_manim),
        ("components.icons", fake_icons),
        ("components.layout", fake_layout),
    ):
        monkeypatch.setitem(sys.modules, mod_name, mod_obj)
    monkeypatch.delitem(sys.modules, "components.badges", raising=False)
    badges = importlib.import_module("components.badges")
    monkeypatch.setattr(
        badges,
        "ar_numeric_markup",
        lambda text, size=24, color=None, **_kw: _make_layout_stub_mob(
            str(text), width=max(0.25, 0.22 * len(str(text))), height=0.5
        ),
    )
    return badges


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
        "الخدمات الرقمية الحكومية في العراق توفر وقت المواطن وتقلل الروتين الإداري بشكل ملحوظ", max_width=4.2, size=36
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
        "400", "مليار دينار", value_weight="BOLD", unit_weight="NORMAL", aligned_edge=DOWN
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
    from components.arabic import normalize_percent_tokens

    assert ar_numeric_expr(raw) == expected
    assert ar_numeric_expr(expected) == expected
    assert normalize_percent_tokens("10%") == "10%"
    assert normalize_percent_tokens("-15%") == "-15%"
    once = auto_isolate_bidi("أكثر من 75+ خدمة ونمو 15%+ سنوياً وهامش 10% - 20% ربح")
    assert auto_isolate_bidi(once) == once
    assert "\u2066+75\u2069" in once and "\u2066+15%\u2069" in once and "\u206610%\u00a0-\u00a020%\u2069" in once
    binary = auto_isolate_bidi("المجموع 3 + 5 خدمات")
    assert "3" in binary and "5" in binary and "+" in binary


# ---------------------------------------------------------------------------
# 4. High-Contrast 3D Gauges & Unfrozen Background Plates
# ---------------------------------------------------------------------------


@pytest.mark.requires_manim
@pytest.mark.requires_numpy
def test_radial_gauge_3d_dark_track_and_flat_subtitle():
    """radial_gauge_3d exposes WCAG 2.2 + APCA rimmed tracks and flat camera-facing text."""
    import numpy as np
    from components.three_d import radial_gauge_3d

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


@pytest.mark.requires_manim
def test_progress_bar_bar_chart_and_speedometer_rimmed_tracks():
    """progress_bar_rtl, bar_chart_rtl, and speedometer_gauge expose WCAG 2.2 + APCA rimmed tracks."""
    from components.charts import bar_chart_rtl, progress_bar_rtl, speedometer_gauge

    bgs = (C.BG, C.SURFACE, C.INDIGO)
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


def _DummyPlateScene(plate_mob):
    """Minimal headless scene double that steps updaters and plate animations during play()."""
    return StubScene(
        animate_mode=True,
        mobjects=[plate_mob],
        active_plate=plate_mob,
        step_updaters=True,
        step_family=False,
        step_count=4,
    )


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
    cine(s4, plate4, big("مخصص", size=48), [hero], animate_fn=lambda sc, _hd: sc.wait(0.6), mode="custom")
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
    required = {"C", "ShotScene"}
    assert set(components._EXPORT_MAP.keys()) == required


# ---------------------------------------------------------------------------
# 6. User Visual Directives
# ---------------------------------------------------------------------------


@pytest.mark.requires_manim
def test_dual_color_single_line_inline_metric_and_overrides():
    """Directive 1: build_inline_metric_unit keeps value+unit on 1 RTL line with distinct colors & weights."""
    from components.badges import build_inline_metric_unit

    line, val_mob, unit_mob = build_inline_metric_unit(
        "590", "قرار وزاري", value_color=C.ACCENT, unit_color=C.TEXT_SOFT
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
    # Moving needle & active arc sweep cleanly counter-clockwise RTL from right (0%) toward left (100%)
    anim = animate_speedometer_gauge(hero, target_value=75, start_value=0, run_time=1.0)
    anim.interpolate_mobject(0.0)
    angle_0 = hero.needle_angle_rad
    assert abs(hero.current_fraction - 0.0) < 1e-4
    assert abs(angle_0 - math.radians(90.0 - hero.arc_span_deg / 2.0)) < 1e-4
    anim.interpolate_mobject(1.0)
    angle_1 = hero.needle_angle_rad
    assert abs(hero.current_fraction - 0.75) < 1e-4
    assert angle_1 > angle_0  # Counter-clockwise RTL sweep from right (0%) toward left (100%)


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
        vals = [v for sub in mob.get_family() if (v := effective_font_size_for_mobject(sub)) is not None]
        assert vals, f"No text font size found on {mob!r}"
        return min(vals)

    grid = RTLGrid()
    split = grid.split(
        Rectangle(width=2.8, height=2.2), ar_paragraph("شرح مختصر للدعم الثانوي", max_width=4.8, size=38)
    )
    assert (
        split.primary_mob.get_center()[0] > split.secondary_mob.get_center()[0]
        and split.primary_mob.width > split.secondary_mob.width
    )
    p_split = layout_portrait_shot(
        Rectangle(width=1.5, height=2.25), ar_paragraph("مسؤول حكومي في قطاع التحول الرقمي", max_width=4.6, size=38)
    )
    assert (
        p_split.portrait_mob.get_center()[0] > p_split.content_mob.get_center()[0]
        and p_split.portrait_mob.height >= p_split.content_mob.height
    )
    hero_sp, compact_sp = (
        speedometer_gauge(42, "العراق", size="hero"),
        speedometer_gauge(86, "السعودية", size="compact"),
    )
    assert hero_sp.width > compact_sp.width * 1.25
    hero_3d, compact_3d = (
        radial_gauge_3d(0.65, subtitle="المؤشر", size="hero"),
        radial_gauge_3d(0.65, subtitle="مقارنة", size="compact"),
    )
    assert hero_3d.ring.width > compact_3d.ring.width * 1.35
    for a, b in ((38, 38), (44, 50)):
        p, s = enforce_typography_hierarchy(a, b)
        assert p > s and s <= p * (2.0 / 3.0) + 1e-6
    _ml, val_mob, unit_mob = build_inline_metric_unit("590", "قرار وزاري", value_size=56, unit_size=38)
    hdr = grid.header_zone("عنوان اللقطة", subtitle="تفصيل فرعي", kicker="المحور الأول", title_size=38, sub_size=38)
    pbar = progress_bar_rtl("نسبة الإنجاز", 0.72, value_text="72%", is_percent=True)
    for hi, lo in (
        (val_mob, unit_mob),
        (hdr.title_mob, hdr.subtitle_mob),
        (hdr.title_mob, hdr.kicker_mob),
        (pbar.value_mob, pbar.label_mob),
        (hero_sp.readout, hero_sp.label_mob),
        (hero_3d.readout, hero_3d.subtitle),
    ):
        assert eff_pt(hi) > eff_pt(lo)


def test_apca_wcag_contrast_helpers():
    """Pure-Python APCA (Lc >= 60 body, >= 45 large) and WCAG 2.2 AA lifting helpers."""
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


def test_safe_zone_ebu_r95_smpte_tokens():
    """Verify EBU R95 / SMPTE ST 2046-1 safe zone token constants and public exports."""
    assert EBU_R95_TITLE_SAFE_RATIO == 0.80
    assert EBU_R95_SIDE_MARGIN_RATIO == 0.10
    assert SMPTE_ST_2046_1_ACTION_SAFE == 0.93
    assert "EBU R95" in SAFE_ZONES.standard and "SMPTE ST 2046-1" in SAFE_ZONES.standard
    assert SAFE_ZONES.safe_content_width == SAFE_CONTENT_WIDTH == 11.38
    assert SAFE_ZONES.side_margin == SIDE_MARGIN == 1.42
    for sym in ("apca_contrast", "apca_contrast_ok", "contrast_ok", "validate_all_apca_pairs", "SAFE_ZONES"):
        assert hasattr(tok, sym)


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


def test_wcag30_standards_and_fluent_apca_tokens():
    """Verify WCAG 3.0 Working Draft constants, cognitive budget limits, and fluent APCA thresholds."""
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
    for sym in ("WCAG_30_STANDARDS", "WCAG_30_COGNITIVE_BUDGET", "validate_wcag30_hierarchy"):
        assert hasattr(tok, sym)


def test_wcag30_hierarchy_and_cognitive_budget_validation():
    """Verify APCA fluent-body lifting and Primary > Secondary / cognitive budget validation."""
    assert apca_contrast_ok(C.TEXT, C.BG, fluent=True) is True
    assert apca_contrast_ok(C.CREAM, C.BG, fluent=True) is True
    assert apca_contrast_ok(C.ACCENT, C.BG, fluent=False) is True
    assert apca_contrast_ok(C.ACCENT, C.BG, fluent=True) is False
    lifted_fluent = ensure_contrast(C.ACCENT, C.BG, fluent=True)
    assert abs(apca_contrast(lifted_fluent, C.BG)) >= APCA_LC_FLUENT_BODY
    ok_hier = validate_wcag30_hierarchy(SIZE.headline, SIZE.subhead, focal_groups=2)
    assert ok_hier["ok"] is True and ok_hier["step_pt"] >= 4
    bad_hier = validate_wcag30_hierarchy(40, 42, focal_groups=2)
    assert bad_hier["ok"] is False and any("Primary > Secondary" in v for v in bad_hier["violations"])
    bad_cog = validate_wcag30_hierarchy(SIZE.headline, SIZE.body, focal_groups=5)
    assert bad_cog["ok"] is False and any("cognitive budget" in v for v in bad_cog["violations"])


# ---------------------------------------------------------------------------
# 7. APCA FrameLinter, Uncircled Icons, Safe Margins + HUD Teardown,
#    and Shared Editorial Helpers (SVG/Chromium/64MP cap owned by test_suite_qc_perf_security.py)
# ---------------------------------------------------------------------------


@pytest.mark.requires_manim
def test_apca_frame_linter_enforcement():
    """FrameLinter enforces unified WCAG 3.0 APCA (Lc >= 45 large, Lc >= 60 body) + WCAG 2.2 AA."""
    from manim import ORIGIN
    from components.arabic import ar
    from components.sync import APCA_BODY_MIN_LC, APCA_LARGE_MIN_LC

    assert APCA_LARGE_MIN_LC == APCA_LC_LARGE == 45.0
    assert APCA_BODY_MIN_LC == APCA_LC_BODY == 60.0
    # 1. #00B383 on C.BG passes WCAG 2.2 AA (7.33:1) & APCA large (|Lc| ~ 49.7 >= 45),
    #    but fails APCA body (|Lc| ~ 49.7 < 60)
    ok_large = ar("عنوان اختباري", size=56, color="#00B383").move_to(ORIGIN)
    v_large = make_headless_frame_linter([ok_large], bg_color=C.BG).lint_frame(strict=False, require_logo=False)
    assert not [v for v in v_large if v["kind"] == "low_contrast"]
    low_apca_body = ar("نص اختباري", size=40, color="#00B383").move_to(ORIGIN)
    v_body = make_headless_frame_linter([low_apca_body], bg_color=C.BG).lint_frame(strict=False, require_logo=False)
    lc_hits = [v for v in v_body if v["kind"] == "low_contrast"]
    assert len(lc_hits) == 1
    assert "APCA" in lc_hits[0]["detail"]
    assert lc_hits[0]["required_apca_lc"] == 60.0
    # 2. #009B72 on C.BG passes WCAG 2.2 AA large (>= 3.0:1) but fails APCA large (|Lc| < 45)
    low_apca_large = ar("عنوان منخفض", size=56, color="#009B72").move_to(ORIGIN)
    v_low_large = make_headless_frame_linter([low_apca_large], bg_color=C.BG).lint_frame(
        strict=False, require_logo=False
    )
    large_hits = [v for v in v_low_large if v["kind"] == "low_contrast"]
    assert len(large_hits) == 1
    assert "APCA" in large_hits[0]["detail"]
    assert large_hits[0]["required_apca_lc"] == 45.0
    # 3. Semantic tokens in C (ACCENT, WARN, GOOD, BAD, CREAM) pass BOTH tokens.contrast_ok and FrameLinter
    for tok_hex in (C.ACCENT, C.WARN, C.GOOD, C.BAD, C.CREAM):
        assert contrast_ok(tok_hex, C.BG, large=False) is True
        mob = ar("نص متسق", size=40, color=tok_hex).move_to(ORIGIN)
        v_tok = make_headless_frame_linter([mob], bg_color=C.BG).lint_frame(strict=False, require_logo=False)
        assert not [v for v in v_tok if v["kind"] == "low_contrast"], tok_hex


@pytest.mark.requires_manim
def test_uncircled_icon_discipline_and_centerline_alignment():
    """Icons default to circle=False (no Circle wrapper) and align 1.33x on exact horizontal centerline."""
    from manim import ORIGIN, Circle
    from components.badges import atomic_icon_text_row, big, deep_icon, icon_badge, icon_text_row, safe_deep_icon
    from components.icons import paired_icon_height

    lbl = big("البنية الرقمية", size=44)
    # 1. Default icon helpers do NOT wrap in Circle
    for ic in (deep_icon("bank", C.TEAL, paired_text=lbl), safe_deep_icon("globe", C.ACCENT, C.BG, paired_text=lbl)):
        assert not any(isinstance(m, Circle) for m in ic.get_family())
        assert abs(ic.height - paired_icon_height(lbl)) < 0.08
    # 2. icon_badge defaults to circle=False (zero Circle wrapper)
    ib_default = icon_badge("shield-fill", C.GOLD, paired_text=lbl)
    assert not isinstance(ib_default.container, Circle)
    ib_circle = icon_badge("shield-fill", C.GOLD, paired_text=lbl, circle=True)
    assert isinstance(ib_circle.container, Circle)
    # 3. icon_text_row & atomic_icon_text_row align 1.33x uncircled icon on exact horizontal centerline
    # (aligned_edge=ORIGIN)
    row = icon_text_row("shield-fill", big("تحول رقمي", size=44), C.GOLD)
    assert not any(isinstance(m, Circle) for m in row.icon_mob.get_family())
    assert abs(row.icon_mob.height - paired_icon_height(row.text_mob)) < 0.08
    assert abs(row.icon_mob.get_center()[1] - row.text_mob.get_center()[1]) < 1e-4
    assert row.icon_mob.get_center()[0] > row.text_mob.get_center()[0]
    direct = safe_deep_icon("globe", C.TEAL, C.BG, paired_text=lbl)
    aligned = atomic_icon_text_row(direct, big("شبكة وطنية", size=44), aligned_edge=ORIGIN)
    assert abs(aligned.icon_mob.get_center()[1] - aligned.text_mob.get_center()[1]) < 1e-4


def _HudTeardownScene(plate_mob):
    return StubScene(
        animate_mode=True,
        mobjects=[plate_mob],
        active_plate=plate_mob,
        step_updaters=True,
        step_family=False,
        step_count=4,
        cue_times={"rehook": 0.0},
    )


@pytest.mark.requires_manim
def test_safe_margins_and_plate_hud_teardown():
    """Exact 10% safe margins (5.69/3.20/-3.20/11.38) and zero HUD leak across shot transitions."""
    from manim import Group
    from components.layout import SAFE_Y_BOTTOM, crossfade_plate, store_shot
    from components.shot_helpers import CAPTION_SAFE_BOTTOM_BUFF, SAFE_X, SAFE_Y, SMPTE_SAFE_WIDTH, play_rehook_beat

    assert (SAFE_X, SAFE_Y, SAFE_Y_BOTTOM, SMPTE_SAFE_WIDTH, CAPTION_SAFE_BOTTOM_BUFF) == (
        5.69,
        3.20,
        -3.20,
        11.38,
        0.80,
    )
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
def test_pruned_component_exports_and_divider_dimensions():
    """Verify unused top-level exports are pruned and shared divider helpers size accurately."""
    from components.layout import divider

    assert "apca_contrast_rgb" not in components._EXPORT_MAP
    for sym in ("mark_lint_ignore", "v_divider", "h_divider", "accent_rule", "editorial_line", "bottom_strip"):
        assert sym not in components._EXPORT_MAP
    vd = divider(height=3.0, orientation="v")
    hd = divider(width=10.4, orientation="h")
    ar_rule = divider(width=1.8, color=C.GOLD, style="rule")
    assert getattr(vd, "lint_ignore", False) is False
    assert getattr(hd, "lint_ignore", False) is False
    assert getattr(ar_rule, "lint_ignore", False) is False
    assert abs(vd.height - 3.0) < 0.05
    assert abs(hd.width - 10.4) < 0.05
    assert abs(ar_rule.width - 1.8) < 0.05


@pytest.mark.requires_manim
def test_editorial_line_bottom_strip_and_lint_ignore():
    """Verify editorial_line, bottom_strip, mark_lint_ignore, and icon_text_row geometry."""
    from manim import Rectangle
    from components.badges import icon_text_row
    from components.cards import bottom_strip, editorial_line
    from components.layout import mark_lint_ignore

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
    )

    assert abs(divider(color=C.GOLD, width=0.045, height=1.2, orientation="v", style="bar").height - 1.2) < 0.02
    assert abs(divider(width=6.0).width - 6.0) < 0.02
    assert abs(divider(height=2.8, orientation="v").height - 2.8) < 0.02
    assert ar_single_label("التحول الرقمي", max_width=5.0, size=38).width <= 5.05
    assert scaled_ar_label("تفاصيل ثانوية", max_width=4.0, size=24).width <= 4.05
    assert scaled_ar_label("تفاصيل ثانوية طويلة جداً", max_width=2.5, size=24, fit_via_scale=True).width <= 2.55
    assert bullet_line("نقطة تحريرية واضحة", C.GOLD, max_width=6.0, use_ui_color=True).width <= 6.05
    assert scaled_bullet_line("نقطة ثانوية", C.TEAL, max_width=5.0, size=24).width <= 5.05
    assert len(orbital_telemetry_ring(1.2).submobjects) == 4


@pytest.mark.requires_manim
def test_consolidated_motion_updaters_and_portrait_layout():
    """Shared tracked fg motion updaters and layout_portrait_shot safe-zone placement."""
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
    from manim import LEFT, RIGHT, Circle, Line, Rectangle
    from components.arabic import ar
    from components.shot_helpers import (
        attach_fg_float,
        attach_fg_flow_packets,
        attach_fg_pulse,
        attach_fg_scan_line,
        attach_fg_spin,
        cine,
        clear_fg_motion,
    )

    static_scene, anim_scene = SimpleNamespace(animate_mode=False), SimpleNamespace(animate_mode=True)
    c_mob, txt_mob, ln_mob = Circle(radius=0.4), ar("نص عربي ثابت", size=40), Line(LEFT * 1.5, RIGHT * 1.5)
    for sc, target in ((static_scene, c_mob), (anim_scene, txt_mob)):
        for fn in (attach_fg_float, attach_fg_spin, attach_fg_pulse, attach_fg_scan_line):
            assert fn(sc, target) is None
    assert len(txt_mob.updaters) == 0
    static_pkts = attach_fg_flow_packets(static_scene, ln_mob, count=2)
    assert len(static_pkts) == 2 and all(len(p.updaters) == 0 for p in static_pkts)
    assert attach_fg_float(anim_scene, c_mob) is not None and attach_fg_spin(anim_scene, c_mob, rate=0.45) is not None
    assert attach_fg_pulse(anim_scene, c_mob, scale_amp=0.02) is not None
    live_pkts = attach_fg_flow_packets(anim_scene, ln_mob, count=2)
    assert len(c_mob.updaters) == 3 and all(len(p.updaters) == 1 for p in live_pkts)
    clear_fg_motion(anim_scene, c_mob, live_pkts)
    assert len(c_mob.updaters) == 0 and all(len(p.updaters) == 0 for p in live_pkts)
    for mode, items_fn, fg_spec, exp_n, kw in (
        ("linear", lambda o: [(o, "pop")], lambda o: [("float", o), ("pulse", o)], 2, {"hold": 0.25}),
        ("show", lambda o: [("c1", o, "pop")], lambda o: [("spin", o)], 1, {"shot_id": "S1"}),
    ):
        plate, orb = Rectangle(width=14.2, height=8.0), Circle(radius=0.35)
        sc = _DummyPlateScene(plate)
        cine(sc, plate, None, items_fn(orb), mode=mode, fg_motion=fg_spec(orb), **kw)
        assert len(orb.updaters) == exp_n
        clear_fg_motion(sc, orb)
        assert len(orb.updaters) == 0 and not getattr(sc, "_fg_motion_entries", [])


@pytest.mark.requires_manim
def test_speedometer_gauge_zero_resting_alignment():
    """speedometer_gauge zero-resting alignment & divider-safe label padding."""
    from components.charts import GaugeSpec, speedometer_gauge

    zero_g = speedometer_gauge(
        0.0,
        "بلا نص منشور",
        max_value=100.0,
        value_text="القانون",
        is_percent=False,
        size="compact",
        color=C.CORAL,
        spec=GaugeSpec(radius=1.08, value_size=38, label_size=38),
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
    override_g = speedometer_gauge(
        0.0,
        "بلا نص",
        value_text="القانون",
        is_percent=False,
        size="compact",
        spec=GaugeSpec(value_weight="NORMAL"),
    )
    assert getattr(override_g.readout, "_resolved_weight", None) == "NORMAL"


# ---------------------------------------------------------------------------
# 10. Tall Smartphone Builder, Panel, Dead-API Pruning,
#     Motion Lifecycle + Safe Auto-Motion, & Kinetic RTL Headers
# ---------------------------------------------------------------------------


@pytest.mark.requires_manim
def test_smartphone_mockup_and_panel_contracts(make_panel_box, repo_ast_cache):
    """Unified tall smartphone_mockup() (height >= 1.8*width, episode-agnostic) & card_row equalization."""
    from components import cards as _cards_mod
    from components.arabic import ar_title
    from components.cards import build_card_shell, card_row, rtl_grid, PhoneSpec, smartphone_mockup
    from components.layout import centered_stack

    assert not hasattr(_cards_mod, "panel")
    phone = smartphone_mockup()
    assert phone.height / phone.width >= 1.90
    assert (phone.title_mob, phone.sub_mob, phone.badge_mob, phone.caption_mob) == (None, None, None, None)
    assert phone.bezel is not None and phone.screen is not None and phone.scan_arc is not None
    q_phone = smartphone_mockup(
        spec=PhoneSpec(
            width=2.30, height=4.88, emblem_text="؟", show_scan_arc=False, show_qr=False,
            show_chip=False, show_bars=False, show_app_grid=True, show_dock=True,
            caption_text="تطبيق حكومي موعود",
        ),
    )
    assert (
        q_phone.dock is not None
        and len(q_phone.dock) > 0
        and float(q_phone.dock.get_bottom()[1] - q_phone.screen.get_bottom()[1]) < 0.35
    )
    assert q_phone.scan_arc is not None and q_phone.icon_mob is not None and q_phone.caption_mob is not None
    assert abs(float(q_phone.bezel.get_center()[0]) - float(q_phone.caption_mob.get_center()[0])) < 1e-4
    stacked = centered_stack(phone, ar_title("عنوان طويل أسفل الهاتف", size=42, max_width=5.2), buff=0.22)
    assert abs(float(stacked[0].get_center()[0]) - float(stacked[1].get_center()[0])) < 1e-4
    cols = card_row(
        [
            build_card_shell(3.8, 3.2, 0.22, C.SURFACE_CARD, 0.90, C.TEAL),
            build_card_shell(3.8, 1.6, 0.22, C.SURFACE_CARD, 0.90, C.GOLD),
        ]
    )
    assert abs(float(cols[0].get_center()[1]) - float(cols[1].get_center()[1])) < 1e-4 and rtl_grid() is not None
    squat = smartphone_mockup(
        title_text="تطبيق رسمي",
        badge_text="10%",
        spec=PhoneSpec(width=3.2, height=3.8, show_qr=True),
    )
    assert squat.height >= squat.width * 1.80 - 1e-2 and squat.title_mob is not None and squat.badge_mob is not None
    for py_path in sorted((REPO_ROOT / "components").glob("*.py")):
        py_strings = repo_ast_cache.string_constants(repo_ast_cache.get_tree(py_path))
        assert not any("عراق باس" in s or "هوية رقمية" in s for s in py_strings), (
            f"Episode Arabic default leaked into {py_path.name}"
        )
    ep_dir = str(REPO_ROOT / "videos" / "iraq-digital-govt")
    if ep_dir not in sys.path:
        sys.path.insert(0, ep_dir)
    from chapters._helpers import iraq_pass_phone

    ip = iraq_pass_phone()
    assert ip.height >= ip.width * 1.80 - 1e-2 and ip.title_mob is not None and ip.sub_mob is not None
    row = card_row([make_panel_box(4.6, 1.5, C.TEAL), make_panel_box(4.6, 2.2, C.GOLD)], buff=0.3)
    assert abs(row[0].height - row[1].height) < 1e-2


def _ast_module_defined_names(py_path: Path, repo_ast_cache) -> set[str]:
    tree = repo_ast_cache.get_tree(py_path)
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


def test_zero_dead_exports_in_components_and_chapter_helpers(repo_ast_cache):
    """Verify deleted dead component/helper APIs stay gone while runtime-live symbols remain intact and used."""
    repo_root = Path(__file__).resolve().parents[1]
    components_dir = repo_root / "components"
    deleted = (
        (
            "cards",
            (
                "glass_card",
                "info_card",
                "stat_card",
                "compare_card",
                "comparison_columns",
                "framed_labeled_photo",
                "speaker_portrait_split",
            ),
        ),
        (
            "badges",
            (
                "icon",
                "status_chip",
                "institutional_seal",
                "bottom_note",
                "icon_label_block",
                "icon_label_list",
                "kpi_badge",
                "labeled_icon",
            ),
        ),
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
        (
            "plates",
            (
                "get_asset_content_hash",
                "clear_fingerprint_cache",
                "fingerprint_cache_info",
                "assemble_rgba",
                "REAL_PHOTO_DEFAULT_SCRIM_STRENGTH",
            ),
        ),
        ("realmedia", ("render_phone_plate", "phone", "glow", "split", "_DEFAULT_REAL", "_DEFAULT_GRADED")),
        ("shot_helpers", ("pulse", "mobile_portrait_card", "container", "chair", "attach_fg_orbit")),
        ("tokens", ("_get_frame_dimensions", "size", "SMPTE_SAFE_MAX_X", "SMPTE_SAFE_MAX_Y")),
    )
    module_names = {m: _ast_module_defined_names(components_dir / f"{m}.py", repo_ast_cache) for m, _ in deleted}
    for mod_name, names in deleted:
        assert not (set(names) & module_names[mod_name]) and not (set(names) & set(components._EXPORT_MAP))
    assert {"framed_portrait", "enforce_uniform_portrait_dimensions"}.issubset(module_names["realmedia"])
    assert {"rounded_mask", "shadow_layer"}.issubset(module_names["plates"]) and "divider" in module_names["layout"]
    ep_dir = repo_root / "videos" / "iraq-digital-govt"
    helpers_path = ep_dir / "chapters" / "_helpers.py"
    helpers_defined = _ast_module_defined_names(helpers_path, repo_ast_cache)
    helpers_all = next(
        (
            list(ast.literal_eval(n.value))
            for n in repo_ast_cache.get_tree(helpers_path).body
            if (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "__all__" for t in n.targets))
            or (isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name) and n.target.id == "__all__")
        ),
        None,
    )
    assert helpers_all is not None and not (
        {"decree_chip", "portrait_card_rtl", "_place_caption_safe"} & (helpers_defined | set(helpers_all))
    )
    chapter_imports = {
        a.name
        for f in sorted((ep_dir / "chapters").glob("shots*.py"))
        for n in ast.walk(repo_ast_cache.get_tree(f))
        if isinstance(n, ast.ImportFrom) and n.module == "chapters._helpers"
        for a in n.names
    }
    assert not (set(helpers_all) - chapter_imports), (
        f"Unused chapters._helpers.__all__ exports: {sorted(set(helpers_all) - chapter_imports)}"
    )


def _make_stepping_plate_scene(plate, *, animate_mode: bool = True):
    from manim import Circle

    logo = Circle(radius=0.1)
    logo._is_brand_logo = True
    return StubScene(
        animate_mode=animate_mode,
        mobjects=[plate],
        step_updaters=True,
        step_family=True,
        step_count=2,
        step_dt=0.05,
        _logo_mob=logo,
        _fg_motion_entries=[],
    )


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
    from components.shot_helpers import discover_default_fg_motion_targets, cine, clear_fg_motion

    plate = Rectangle(width=14.22, height=8.0)
    logo = Circle(radius=0.35)
    logo._is_brand_logo = True
    txt = ar_title("عنوان عربي", size=42, max_width=5.0)
    divider = Line([-4.0, 0.0, 0.0], [4.0, 0.0, 0.0])
    hero_orb = Circle(radius=0.55)
    targets = discover_default_fg_motion_targets(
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
    sc_override.play = lambda *a, **kw: (
        peak_updaters.__setitem__("count", max(peak_updaters["count"], len(orb_ov.updaters))),
        orig_play(*a, **kw),
    )
    sc_override.wait = lambda dur=0.1: (
        peak_updaters.__setitem__("count", max(peak_updaters["count"], len(orb_ov.updaters))),
        orig_wait(dur),
    )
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
    reveal_text(
        sc1, ar_title("عنوان مفرد", size=46, max_width=8.0), run_time=0.8, plate_mob=plate, word_timestamps=ts_sample
    )
    assert events == [("write_rtl", ts_sample)] and len(sc1.played) == 1 and len(sc1.played[0][0]) >= 2
    events.clear()
    sc2 = make_stub_scene(True)
    accent_hdr = rtl_row(
        divider(color=C.GOLD, width=0.045, height=0.65, orientation="v", style="bar"),
        ar_title("عنوان بفاصل", size=44, max_width=7.5),
        buff=0.22,
    )
    reveal_text(sc2, accent_hdr, run_time=0.8, plate_mob=plate)
    kinds = [k for k, _ in events]
    assert "write_rtl" in kinds and "pop_in" in kinds
    events.clear()
    reveal_text(
        make_stub_scene(True), VGroup(Circle(radius=0.3), Line([-1, 0, 0], [1, 0, 0])), run_time=0.5, plate_mob=plate
    )
    assert events == [("pop_in", None)]


@pytest.mark.requires_manim
def test_cine_modes_forward_word_timestamps_to_reveal_text(monkeypatch, make_stub_scene):
    """Verify cine show, graph, and linear modes forward resolved word_timestamps into reveal_text."""
    from manim import Circle, Rectangle
    from components import shot_helpers as sh_mod
    from components.arabic import ar_title

    captured_ts = []
    monkeypatch.setattr(
        sh_mod,
        "reveal_text",
        lambda _sc, _m, run_time=0.9, plate_mob=None, word_timestamps=None: captured_ts.append(
            (run_time, word_timestamps)
        ),
    )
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
@pytest.mark.requires_numpy
def test_channel_logo_satellite_orbits_continuously(make_stub_scene):
    """Companion satellite beacon orbits smoothly along the tilted ring, occludes behind emblem on rear arc, and
    survives clear_fg_motion.
    """
    import numpy as np
    from components.layout import ensure_logo, header
    from components.shot_helpers import clear_fg_motion

    logo = header()
    assert getattr(logo, "_is_brand_logo", False) is True and getattr(logo, "z_index", 0) >= 1000
    assert logo.get_left()[0] < -4.0 and logo.get_top()[1] > 2.0
    if hasattr(logo, "satellite") and hasattr(logo, "_orbit_state"):
        from components.icons import LOGO_ORBIT_PERIOD_SEC

        pos0 = logo.satellite.get_center().copy()
        front_order = [logo.back_arc, logo.front_arc, logo.emblem_core, logo.satellite]
        rear_order = [logo.back_arc, logo.front_arc, logo.satellite, logo.emblem_core]
        assert logo._orbit_state["in_front"] is True and logo.submobjects == front_order
        assert logo.back_arc.z_index < logo.front_arc.z_index < logo.emblem_core.z_index < logo.satellite.z_index
        logo.update(1.5)
        assert np.linalg.norm(logo.satellite.get_center() - pos0) > 0.15
        for rear_deg in (185.0, 270.0, 355.0):
            delta = (math.radians(rear_deg) - logo._orbit_state["theta"]) % (2.0 * math.pi)
            if delta > 1e-9:
                logo.update(delta * LOGO_ORBIT_PERIOD_SEC / (2.0 * math.pi))
            assert logo._orbit_state["in_front"] is False and logo.submobjects == rear_order
            assert logo.front_arc.z_index < logo.satellite.z_index < logo.emblem_core.z_index
        logo.update(LOGO_ORBIT_PERIOD_SEC - (logo._orbit_state["t"] % LOGO_ORBIT_PERIOD_SEC))
        assert logo._orbit_state["in_front"] is True and logo.submobjects == front_order
        assert logo.satellite.z_index > logo.emblem_core.z_index > logo.front_arc.z_index > logo.back_arc.z_index
        assert np.linalg.norm(logo.satellite.get_center() - pos0) < 1e-3
        sc = make_stub_scene(True, _logo_mob=logo, bring_to_front=lambda *_m: None)
        ensure_logo(sc)
        clear_fg_motion(sc, logo)
        assert len(logo.updaters) >= 1


@pytest.mark.requires_manim
@pytest.mark.requires_pil
def test_animated_logo_strips_satellite_knockout_mask_and_fills_orbit_gap(repo_ast_cache):
    """Animated logo front arc omits satelliteKnockoutMask, emblem keeps orbitKnockoutMask, and front ring is unbroken.
    """
    import xml.etree.ElementTree as ET
    from PIL import Image
    from components.icons import (
        LOGO_SVG,
        LOGO_ORBIT_START_X,
        LOGO_ORBIT_START_Y,
        rasterize_logo_layers,
        split_logo_svg_layers,
    )

    raw_svg = repo_ast_cache.get_text(LOGO_SVG)
    split = split_logo_svg_layers(raw_svg)
    assert split is not None
    _back_svg, emb_svg, front_svg, _sat_svg = split
    assert "satelliteKnockoutMask" not in front_svg
    emb_root = ET.fromstring(emb_svg)
    assert "orbitKnockoutMask" in {el.attrib.get("id") for el in emb_root.iter() if el.tag.split("}")[-1] == "mask"}
    emb_by_id = {el.attrib.get("id"): el for el in emb_root.iter() if el.attrib.get("id")}
    assert "emblemCore" in emb_by_id and "orbitFront" not in emb_by_id
    assert emb_by_id["emblemCore"].attrib.get("mask") == "url(#orbitKnockoutMask)"
    front_root = ET.fromstring(front_svg)
    assert "satelliteKnockoutMask" not in {
        el.attrib.get("id") for el in front_root.iter() if el.tag.split("}")[-1] == "mask"
    }
    front_by_id = {el.attrib.get("id"): el for el in front_root.iter() if el.attrib.get("id")}
    assert (
        "orbitFront" in front_by_id
        and "emblemCore" not in front_by_id
        and "mask" not in front_by_id["orbitFront"].attrib
    )
    variant_svg = raw_svg.replace('mask="url(#satelliteKnockoutMask)"', "mask=\"  url( '#satelliteKnockoutMask' )  \"")
    variant_split = split_logo_svg_layers(variant_svg)
    assert variant_split is not None
    variant_front = next(el for el in ET.fromstring(variant_split[2]).iter() if el.attrib.get("id") == "orbitFront")
    assert "mask" not in variant_front.attrib
    layers = rasterize_logo_layers()
    if layers is not None:
        assert layers["emblem_core"].is_file()
        with Image.open(layers["front_arc"]) as im_raw:
            im = im_raw.convert("RGBA")
            x0, y0, _x1, _y1 = layers["crop_box"]
            scale_px = float(layers["render_size"]) / float(layers["svg_viewbox"])
            px, py = int(round(LOGO_ORBIT_START_X * scale_px - x0)), int(round(LOGO_ORBIT_START_Y * scale_px - y0))
            assert 0 <= px < im.width and 0 <= py < im.height and im.getpixel((px, py))[3] > 0


@pytest.mark.requires_manim
def test_bidi_bignum_ranges_signs_and_percent_order():
    """BiDi-immune VGroup ranges, signed values, and percentages preserve LTR visual order."""
    from components.badges import bignum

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


@pytest.mark.requires_manim
def test_min_font_size_floor_and_kufi_decimal_counter():
    """Verify MIN_FONT_SIZE legibility floor and Noto Kufi DecimalNumber font binding."""
    from components.arabic import AR_FONT, MIN_FONT_SIZE, ar_decimal_number, ar_numeric_markup
    from components.badges import bignum
    from components.layout import counter_num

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
    calls: list[str] = []
    orig_single = arabic.ar_single_line

    def _spy_single(text, *args, **kwargs):
        calls.append(text)
        return orig_single(text, *args, **kwargs)

    monkeypatch.setattr(arabic, "ar_single_line", _spy_single)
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
def test_logo_sha256_cache_and_plate_cache_version_quality_determinism(
    tmp_path: Path, monkeypatch, make_fake_svg_rasterizer, repo_ast_cache
):
    """Verify SHA-256 content-hashed logo cache and PLATE_CACHE_VER / quality in plate cache keys."""
    from PIL import Image as pil_image
    import hashlib
    from components import icons, plates

    # 1. Logo PNG cache key is SHA-256(svg_bytes + size), not mtime-based
    svg_a = tmp_path / "logo.svg"
    svg_a.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32"><rect width="32" height="32" '
        'fill="#fff"/></svg>',
        encoding="utf-8",
    )
    cache_dir = tmp_path / "logo_cache"
    monkeypatch.setattr(icons, "LOGO_SVG", svg_a)
    monkeypatch.setattr(icons, "LOGO_CACHE_DIR", cache_dir)
    monkeypatch.setattr(icons, "LOGO_BUNDLED_PNG", tmp_path / "missing_bundled.png")
    monkeypatch.setattr(icons, "_rasterize_svg_to_png", make_fake_svg_rasterizer(fixed_size=32))
    png1 = icons._rasterize_logo_png()
    digest1 = hashlib.sha256(svg_a.read_bytes() + f"|{icons._LOGO_RENDER_SIZE}".encode()).hexdigest()[:16]
    assert png1 is not None and digest1 in png1.name
    # Mutating SVG bytes invalidates the cache deterministically even with identical mtime
    svg_a.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32"><circle cx="16" cy="16" r="12" '
        'fill="#0f0"/></svg>',
        encoding="utf-8",
    )
    png2 = icons._rasterize_logo_png()
    assert png2 is not None and png2 != png1
    # 2. Plate cache keys include PLATE_CACHE_VER (realmedia) and quality (plates)
    rm_tree = repo_ast_cache.get_tree(Path(__file__).resolve().parents[1] / "components" / "realmedia.py")
    assert "PLATE_CACHE_VER" in repo_ast_cache.names_used(rm_tree)
    pl_tree = repo_ast_cache.get_tree(Path(__file__).resolve().parents[1] / "components" / "plates.py")
    assert any(
        isinstance(n, ast.keyword) and n.arg == "quality" and isinstance(n.value, ast.Name) and n.value.id == "quality"
        for n in ast.walk(pl_tree)
    )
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
        72, "جاهزية البنية", label_weight="NORMAL", label_size=38, label_color=C.CREAM, label_max_width=3.8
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
@pytest.mark.parametrize("target_h", [2.30, 4.70])
def test_smartphone_mockup_sizing_aspect_extra_content_and_bars(target_h):
    """Verify smartphone_mockup preserves 9:19.5 aspect, single-line containment, target_height, extra_content, and
    custom_bars.
    """
    from components.arabic import ar_title
    from components.cards import PhoneSpec, smartphone_mockup
    from components.icons import load_product_logo
    from manim import RoundedRectangle, VGroup

    ph = smartphone_mockup(
        accent=C.TEAL,
        title_text="تطبيق دفع إلكتروني",
        sub_text="بوابة موحدة",
        badge_text="2026",
        spec=PhoneSpec(target_height=target_h, emblem_text="؟", show_app_grid=True),
    )
    assert (
        abs((float(ph.bezel.width) / float(ph.bezel.height)) - (9.0 / 19.5)) < 0.02
        and abs(float(ph.bezel.height) - target_h) < 0.05
    )
    assert float(ph.title_mob.width) <= float(ph.screen.width) + 1e-3
    assert (
        float(ph.title_mob.get_left()[0]) >= float(ph.screen.get_left()[0]) - 0.02
        and float(ph.title_mob.get_right()[0]) <= float(ph.screen.get_right()[0]) + 0.02
    )
    if target_h == 2.30:
        tall = smartphone_mockup(
            accent=C.TEAL,
            title_text="تطبيق",
            spec=PhoneSpec(
                width=2.12, target_height=4.02,
                extra_content=load_product_logo("ur_portal.png", height=0.42),
            ),
        )
        assert abs(tall.height - 4.02) < 0.05
        extra = ar_title("خدمة", size=38, max_width=1.8)
        bars = VGroup(
            RoundedRectangle(
                corner_radius=0.04, width=1.4, height=0.10, fill_color=C.TEAL, fill_opacity=0.8, stroke_width=0
            )
        )
        custom = smartphone_mockup(
            accent=C.GOLD,
            spec=PhoneSpec(width=2.18, target_height=3.95, extra_content=extra, custom_bars=bars),
        )
        assert abs(custom.height - 3.95) < 0.05 and custom.bars is bars and extra in custom.get_family()


@pytest.mark.requires_manim
def test_fg_motion_composite_subtree_and_loud_zero_target_error():
    """Composite graphics animate non-text visual subtrees while text/logo stay static; zero-target fg_motion raises."""
    from manim import Circle, RoundedRectangle, Text, VGroup
    from components.shot_helpers import (
        apply_fg_motion_specs,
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
        apply_fg_motion_specs(scene, [("float", lbl, {"amp": 0.03})])


@pytest.mark.requires_manim
def test_asr_word_sync_precedence_and_sfx_build_dir(tmp_path: Path, repo_ast_cache, write_json):
    """cue_word_timestamps/reveal_text prefer real ASR words; _cine_graph has no Dot placeholder; SFX uses
    self.build_dir.
    """
    from components.arabic import active_word_timestamps, write_rtl
    from components.shot_helpers import reveal_graph_body, cue_word_timestamps
    from components.sync import SyncedChapterScene

    graph_fn = repo_ast_cache.find_func(REPO_ROOT / "components" / "shot_helpers.py", "reveal_graph_body")
    assert (
        graph_fn is not None
        and callable(reveal_graph_body)
        and not any(
            isinstance(n, ast.Call)
            and isinstance(n.func, ast.Name)
            and n.func.id == "Dot"
            and any(
                kw.arg == "radius" and isinstance(kw.value, ast.Constant) and kw.value.value == 0.01
                for kw in n.keywords
            )
            for n in ast.walk(graph_fn)
        )
    )
    asr_words = [
        {"word": "وزارة", "start": 10.0, "end": 10.45},
        {"word": "الاقتصاد", "start": 10.50, "end": 11.15},
        {"word": "الرقمي", "start": 11.20, "end": 11.80},
    ]
    fake_scene = SimpleNamespace(cue_times={"s01.head": 10.0}, _active_word_timestamps=asr_words, now=10.0)
    with active_word_timestamps(asr_words, clock_fn=lambda: 10.0):
        assert cue_word_timestamps(fake_scene, "وزارة الاقتصاد الرقمي", "s01.head", 2.0, relative=False) == [
            (10.0, 10.45),
            (10.5, 11.15),
            (11.2, 11.8),
        ]
        assert cue_word_timestamps(fake_scene, "وزارة الاقتصاد الرقمي", "s01.head", 2.0, relative=True) == [
            (0.0, 0.45),
            (0.5, 1.15),
            (1.2, 1.8),
        ]
    no_asr_scene = SimpleNamespace(cue_times={"s01.head": 10.0}, _active_word_timestamps=[], now=10.0)
    with active_word_timestamps([], clock_fn=lambda: 10.0):
        syn_ts = cue_word_timestamps(no_asr_scene, "وزارة الاقتصاد الرقمي", "s01.head", 1.8, relative=False)
    assert syn_ts is not None and len(syn_ts) == 3 and syn_ts[0][0] == 10.0 and syn_ts[-1][1] == 11.8
    src_words_file = write_json(tmp_path / "words.json", asr_words)
    manifest_path = write_json(
        tmp_path / "alignment-manifest.json",
        {
            "source_words": str(src_words_file),
            "chapters": {"ch01": {"s01.head": {"start": 10.0, "end": 10.45}, "words": asr_words}},
        },
    )
    sc = SyncedChapterScene.__new__(SyncedChapterScene)
    sc.chapter_id, sc.build_dir, sc.sfx_timeline_path = "ch01", tmp_path, None
    sc._ensure_sync_state()
    loaded = sc._load_active_word_timestamps(build_dir=tmp_path, alignment_path=manifest_path)
    assert len(loaded) == 3 and loaded[0]["word"] == "وزارة"
    manifest_src_only = write_json(
        tmp_path / "manifest-src-only.json",
        {
            "source_words": str(src_words_file),
            "chapters": {"ch01": {"s01.head": {"start": 10.0}}},
        },
    )
    loaded_src = sc._load_active_word_timestamps(build_dir=tmp_path, alignment_path=manifest_src_only)
    assert len(loaded_src) == 3 and loaded_src[2]["end"] == 11.8
    sc.cue_sound("hero_pop", at=1.2, label="test_beat")
    payload, out_path = sc.export_sfx_timeline()
    assert out_path == tmp_path / "sfx-ch01.timeline.json" and out_path.is_file() and len(payload["sounds"]) == 1
    _ = write_rtl


def test_typography_scale_weights_and_wcag30_contrast():
    """Headless-safe verification: <=2/3 typography scale, lighter body weights, and WCAG 3.0/2.2 contrast."""
    for sec_name in ("body", "caption", "footnote"):
        sec_pt = getattr(tok.SIZE, sec_name)
        assert sec_pt >= tok.MIN_FONT_SIZE
        for pri_name in ("card_title", "h1", "headline", "subhead"):
            pri_pt = getattr(tok.SIZE, pri_name)
            assert sec_pt / pri_pt <= (2.0 / 3.0) + 1e-6, f"{sec_name}({sec_pt}) / {pri_name}({pri_pt}) > 2/3"
            assert tok.validate_wcag30_hierarchy(pri_pt, sec_pt, focal_groups=2)["ok"] is True
    assert tok.validate_wcag30_hierarchy(46, 38)["ok"] is False and tok.validate_wcag30_hierarchy(52, 38)["ok"] is False
    pri_e, sec_e = tok.enforce_typography_hierarchy(46, 38)
    assert sec_e / pri_e <= (2.0 / 3.0) + 1e-6 and pri_e >= sec_e + tok.SCALE_HIERARCHY.min_font_step
    for sz, expected in (
        (tok.SIZE.body, "Regular"),
        (tok.SIZE.caption, "Regular"),
        (tok.SIZE.footnote, "Regular"),
        (34, "Medium"),
        (tok.SIZE.card_title, "Bold"),
        (tok.SIZE.headline, "Bold"),
    ):
        assert arabic._kufi_weight_name(None, size=sz) == expected
    assert len(tok.validate_typography_token_contrast()) >= 80


@pytest.mark.requires_manim
def test_zero_fill_bar_boxless_phone_and_three_d_aspects():
    """Behavioral verification of zero-fill progress bar, boxless smartphone mockup, and 3D natural aspects."""
    from components import cards, charts, three_d

    zero_bar = charts.progress_bar_rtl("صفر", 0.0, width=5.0, color=C.GOLD)
    assert zero_bar.fill is None or float(zero_bar.fill.width) <= 0.05
    phone = cards.smartphone_mockup(title_text="عراق باس", sub_text="تطبيق رقمي")
    assert not hasattr(phone, "outer_ring")
    assert callable(three_d.dossier_3d) and callable(three_d.bank_card_3d)
    assert abs(three_d.A4_PORTRAIT_ASPECT - math.sqrt(2.0)) < 1e-6
    assert abs(three_d.ID1_CARD_ASPECT - (85.60 / 53.98)) < 1e-6
    dossier = three_d.dossier_3d(width=1.6)
    card = three_d.bank_card_3d(width=2.0)
    assert dossier.height > dossier.width and card.width > card.height


def test_episode_facts_gtmi_and_brand_copy_spelling(repo_ast_cache):
    """Verify episode facts GTMI scores/titles and canonical brand copy spelling across script and captions."""
    ep_dir = str(REPO_ROOT / "videos" / "iraq-digital-govt")
    if ep_dir not in sys.path:
        sys.path.insert(0, ep_dir)
    import episode_facts as ef

    assert ef.GTMI_SAUDI_SCORE == 99.64 and ef.GTMI_SAUDI_SCORE_AR == "99.64"
    assert ef.GTMI_JORDAN_SCORE == 91.40 and ef.GTMI_JORDAN_SCORE_AR == "91.40"
    assert ef.DATA_GOVERNANCE_COMMITTEE_AR == "اللجنة العليا للتحول الرقمي والذكاء الاصطناعي"
    assert ef.DATA_GOVERNANCE_FRAMEWORK_AR == "الإطار الوطني لحوكمة البيانات"
    assert ef.ALDARRAJI_ADVISOR_TENURE_AR == "2022–2025"
    for rel in (
        "script-round36.txt",
        "verification-round36.md",
        "script_segments.json",
        "captions/captions.ar.srt",
        "captions/captions.ar.vtt",
        "captions/captions.ar.ttml",
    ):
        txt = repo_ast_cache.get_text(REPO_ROOT / "videos" / "iraq-digital-govt" / rel)
        assert "Commercis" in txt and "غوغل" not in txt, rel
        assert not re.search(r"(?<!وو)كوميرسيس|(?<!وو)كومرسيس|(?<!وو)كوميرس\b", txt), rel
        assert not re.search(r"[پچگژڤ]", txt), rel


def test_badges_bidi_numeric_parser_ranges_percents_inequalities_and_signs(monkeypatch):
    """Headless-safe BiDi numeric parser checks for ranges, percents, inequalities, and signed values."""
    badges = load_component_with_stub_manim(monkeypatch, "badges", prefer_real_manim=True)
    for txt, exp in (
        ("10-20%", ["20%"]),
        ("2-6%", ["6%"]),
        ("10%–20%", ["10%", "20%"]),
        ("-20%", ["-20%"]),
        ("+15%", ["+15%"]),
    ):
        assert badges._PCT_TOKEN_RE.findall(txt) == exp
    for expr, exp_start, exp_end in (("2.4–2.6", "2.4", "2.6"), ("4–5", "4", "5")):
        rng = badges.bignum(expr, size=48)
        assert (rng.start_mob.source_text, rng.sep_mob.source_text, rng.end_mob.source_text) == (
            exp_start,
            "–",
            exp_end,
        )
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
            assert (
                pct_mob.source_text == pct_lit and pct_mob.digits_mob.get_center()[0] < pct_mob.mark_mob.get_center()[0]
            )
    for fn in (badges.num, badges.bignum, badges.pct_num):
        lt5 = fn("<5%", size=48)
        assert (lt5.sign_mob.source_text, lt5.value_mob.source_text) == ("<", "5%")
        assert (
            lt5.sign_mob.get_center()[0] < lt5.value_mob.get_center()[0]
            and lt5.value_mob.digits_mob.get_center()[0] < lt5.value_mob.mark_mob.get_center()[0]
        )
    for expr, exp_sign, exp_val in ((">10", ">", "10"), ("+25", "+", "25"), ("+1.8", "+", "1.8")):
        for fn in (badges.num, badges.bignum):
            sgn = fn(expr, size=48)
            assert (sgn.sign_mob.source_text, sgn.value_mob.source_text) == (
                exp_sign,
                exp_val,
            ) and sgn.sign_mob.get_center()[0] < sgn.value_mob.get_center()[0]


def test_size_tokens_and_two_thirds_hierarchy_scale():
    """Verify rebuilt SIZE tokens (MIN_FONT_SIZE=24) and <= 2/3 primary-to-secondary scale hierarchy."""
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


def test_typography_token_dual_wcag_apca_and_hierarchy_pairs():
    """Verify dual WCAG 2.2 AA/AAA + WCAG 3.0 APCA contrast across all typography token tiers."""
    for pri in (tok.SIZE.headline, tok.SIZE.h1, tok.SIZE.card_title, tok.SIZE.subhead, tok.SIZE.h2):
        for sec in (tok.SIZE.body, tok.SIZE.caption, tok.SIZE.footnote):
            assert sec / pri <= (2.0 / 3.0) + 1e-6
            assert tok.validate_wcag30_hierarchy(pri, sec, focal_groups=2)["ok"] is True
    aa_pairs = tok.validate_all_wcag_pairs()
    apca_pairs = tok.validate_all_apca_pairs()
    aaa_tier_pairs = tok.validate_typography_token_contrast()
    assert len(aa_pairs) >= 40 and len(apca_pairs) >= 40 and len(aaa_tier_pairs) >= 80
    for _tier, _fg, _bg, pt, weight, wcag_ratio, apca_lc in aaa_tier_pairs:
        is_body = pt <= int(tok.SIZE.body) or weight in ("Regular", "Medium")
        assert abs(apca_lc) >= (tok.APCA_LC_FLUENT_BODY if is_body else tok.APCA_LC_BODY)
        assert wcag_ratio >= (tok.WCAG_AAA_NORMAL if is_body else tok.WCAG_AAA_LARGE)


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
def test_auto_centering_horizontal_and_vertical_helpers():
    """Verify automatic X-axis and Y-axis centering across shared stack/visual/gauge/row/split/icon helpers."""
    from manim import ORIGIN, Line, Rectangle
    from components.arabic import ar_title
    from components.badges import big, icon_text_row
    from components.cards import card_row, rtl_grid, PhoneSpec, smartphone_mockup
    from components.charts import gauge_rtl, GaugeSpec, speedometer_gauge
    from components.icons import paired_icon_height
    from components.layout import centered_stack, labeled_visual, rtl_row, split_columns
    from components.three_d import radial_gauge_3d

    _x_eq = lambda a, b: abs(float(a.get_center()[0]) - float(b.get_center()[0])) < 1e-3  # noqa: E731
    _y_eq = lambda a, b: abs(float(a.get_center()[1]) - float(b.get_center()[1])) < 1e-3  # noqa: E731
    cs = centered_stack(
        Rectangle(width=1.4, height=2.2), ar_title("عنوان طويل أسفل الشكل", size=38, max_width=6.0), buff=0.22
    )
    lv_b = labeled_visual(
        Rectangle(width=1.5, height=2.0), ar_title("تسمية أسفل الشكل", size=36, max_width=5.6), position="below"
    )
    lv_a = labeled_visual(
        Rectangle(width=1.5, height=2.0), ar_title("تسمية أعلى الشكل", size=36, max_width=5.6), position="above"
    )
    phone = smartphone_mockup(spec=PhoneSpec(width=2.2, height=4.4, caption_text="تطبيق حكومي موعود"))
    g_rtl = gauge_rtl(42, "مؤشر الجاهزية", radius=1.05, color=C.TEAL)
    sg = speedometer_gauge(55, "مؤشر النضج", color=C.GOLD, spec=GaugeSpec(radius=1.05))
    rg3d = radial_gauge_3d(0.60, center_label="60%", subtitle="مؤشر تفصيلي أسفل الدائرة", color=C.TEAL)
    assert all(
        _x_eq(a, b)
        for a, b in (
            (cs[0], cs[1]),
            (lv_b.visual, lv_b.label),
            (lv_a.visual, lv_a.label),
            (phone.bezel, phone.caption_mob),
            (g_rtl.ring, g_rtl.label_mob),
            (sg.track, sg.label_mob),
            (rg3d.ring, rg3d.subtitle),
        )
    )
    assert (
        lv_b.label.get_top()[1] < lv_b.visual.get_bottom()[1] and lv_a.label.get_bottom()[1] > lv_a.visual.get_top()[1]
    )
    row = rtl_row(Rectangle(width=2.4, height=3.8), Rectangle(width=2.2, height=1.2), buff=0.5)
    sc_tall, sc_short, sc_div = (
        Rectangle(width=2.4, height=3.6),
        Rectangle(width=2.4, height=1.4),
        Line([0, -1.5, 0], [0, 1.5, 0]),
    )
    assert len(split_columns(sc_tall, sc_short, divider=sc_div, buff=0.5)) == 3
    grid = rtl_grid()
    s1, s2, sp1, sp2, cr1, cr2 = (
        Rectangle(width=2.2, height=3.5),
        Rectangle(width=2.2, height=1.5),
        Rectangle(width=2.0, height=3.2),
        Rectangle(width=3.0, height=1.4),
        Rectangle(width=2.0, height=3.0),
        Rectangle(width=2.0, height=1.2),
    )
    grid.split(s1, s2)
    grid.speaker_split(sp1, sp2)
    card_row([cr1, cr2])
    ic_inline = icon_text_row(
        "shield-fill",
        ar_title("نص سطري", size=38, max_width=4.0),
        C.TEAL,
        circle=False,
        with_badge=False,
        aligned_edge=ORIGIN,
    )
    itr = icon_text_row("shield-fill", big("هوية رقمية موحدة", size=40), C.GOLD)
    assert all(
        _y_eq(a, b)
        for a, b in (
            (row[0], row[1]),
            (sc_tall, sc_short),
            (sc_tall, sc_div),
            (s1, s2),
            (sp1, sp2),
            (cr1, cr2),
            (ic_inline[0], ic_inline[1]),
            (itr.icon_mob, itr.text_mob),
        )
    )
    assert abs(itr.icon_mob.height - paired_icon_height(itr.text_mob)) < 0.08


def test_normalize_word_timestamps_no_clamping():
    """normalize_word_timestamps preserves proportional pacing with zero (1.0, 1.0) clamping."""
    from components.arabic import normalize_word_timestamps

    # 5-word phrase spanning 2.0s compressed into shorter run_times (0.7s, 0.8s, 1.1s, 1.2s)
    five_words_tuples = [(10.0, 10.35), (10.35, 10.75), (10.75, 11.20), (11.20, 11.60), (11.60, 12.00)]
    five_words_dicts = [
        {"word": w, "start": s, "end": e}
        for w, (s, e) in zip(("هذا", "هو", "النظام", "الرقمي", "الجديد"), five_words_tuples)
    ]
    for sample in (five_words_tuples, five_words_dicts):
        for dur in (0.7, 0.8, 1.1, 1.2):
            norm = normalize_word_timestamps(sample, total_duration=dur)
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
    norm_rel = normalize_word_timestamps(rel_words, total_duration=1.2)
    assert len(norm_rel) == 2
    assert abs(norm_rel[0][0] - (0.1 / 1.2)) < 1e-6
    assert abs(norm_rel[1][1] - (0.8 / 1.2)) < 1e-6


def test_components_asr_budget_and_sfx_contracts(repo_ast_cache):
    """Verify AST/source contracts for reveal_text, shot_helpers budgets, and sync SFX coordinates."""
    repo_root = Path(__file__).resolve().parents[1]
    # 1. components/layout.py: reveal_text preserves/slices word_timestamps
    layout_tree = repo_ast_cache.get_tree(repo_root / "components" / "layout.py")
    layout_fns = {n.name: n for n in layout_tree.body if isinstance(n, ast.FunctionDef)}
    assert "reveal_text" in layout_fns
    reveal_fn = layout_fns["reveal_text"]
    assert not any(
        isinstance(n, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "child_ts" for t in n.targets)
        and isinstance(n.value, ast.Constant)
        and n.value.value is None
        for n in ast.walk(reveal_fn)
    ), "Multi-part reveal_text must not null out child_ts"
    assert "word_timestamps" in repo_ast_cache.names_used(reveal_fn)
    # 2. components/shot_helpers.py: unified _cine_engine, run_live_beats, and mode helpers budget-guarded
    sh_tree = repo_ast_cache.get_tree(repo_root / "components" / "shot_helpers.py")
    sh_fns = {n.name: n for n in sh_tree.body if isinstance(n, ast.FunctionDef)}
    for req_fn in (
        "_play_cine_step",
        "_cine_engine",
        "_reveal_cued_group",
        "_play_fg_micro_beat",
        "_run_budgeted_micro_beats",
        "_bounded_kinetic_hold",
        "run_live_beats",
        "_derive_live_beats_budget",
    ):
        assert req_fn in sh_fns, f"Missing {req_fn} in components/shot_helpers.py"
    assert "play_live_beats" not in sh_fns
    assert {"max_budget", "_derive_live_beats_budget"} <= repo_ast_cache.names_used(sh_fns["run_live_beats"])
    assert {"reveal_text", "cue_word_timestamps"} <= repo_ast_cache.names_used(sh_fns["_play_cine_step"])
    assert {"reveal_text", "write_rtl"} <= repo_ast_cache.names_used(sh_fns["_reveal_cued_group"])
    assert {"_run_budgeted_micro_beats", "_bounded_kinetic_hold"} <= repo_ast_cache.names_used(sh_fns["_cine_engine"])
    # 3. components/sync.py: cue_sound records local_t/global_t and export_sfx_timeline normalizes coordinates
    sync_tree = repo_ast_cache.get_tree(repo_root / "components" / "sync.py")
    cls_node = next(n for n in sync_tree.body if isinstance(n, ast.ClassDef) and n.name == "SyncedChapterScene")
    methods = {n.name: n for n in cls_node.body if isinstance(n, ast.FunctionDef)}
    assert {"local_t", "global_t", "is_global"} <= set(repo_ast_cache.string_constants(methods["cue_sound"]))
    assert {"local_t", "global_t", "is_global"} <= set(repo_ast_cache.string_constants(methods["export_sfx_timeline"]))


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
        ar_mod.ar_title("التحول الرقمي", size=44, max_width=7.0), ar_mod.ar_title("بنية وطنية", size=34, max_width=7.0)
    )
    caller_ts = [("التحول", 0.0, 0.3), ("الرقمي", 0.3, 0.6), ("بنية", 0.6, 0.9), ("وطنية", 0.9, 1.2)]
    layout_mod.reveal_text(sc, multi, run_time=1.2, plate_mob=plate, word_timestamps=caller_ts)
    write_calls = [r for r in recorded if r[0] == "write_rtl"]
    assert len(write_calls) == 2
    assert all(r[1] is not None and len(r[1]) == 2 for r in write_calls)
    # run_live_beats respects tight max_budget without overrun
    sc2 = _timed_scene()
    beats = [(("A",), 0.6, None), (("B",), 0.6, None), (("C",), 0.6, None)]
    sh_mod.run_live_beats(sc2, plate, beats, max_budget=0.9, min_beat_rt=0.25)
    assert sc2.now - 10.0 <= 0.9 + 1e-6
    # _play_fg_micro_beat respects max_budget=0.0 by skipping cleanly
    sc3 = _timed_scene()
    assert sh_mod._play_fg_micro_beat(sc3, [plate], plate, beat_idx=0, max_budget=0.0) is False


@pytest.mark.requires_manim
def test_secondary_label_weights_and_bidi_percent_range():
    """Verify BiDi percent-range isolation and Regular secondary label defaults across components."""
    from components.arabic import ar_title
    from components.cards import bottom_strip, editorial_line
    from components.charts import bar_chart_rtl, progress_bar_rtl, speedometer_gauge

    def _weights(mob) -> list[str]:
        return [str(getattr(m, "weight")).upper() for m in mob.get_family() if getattr(m, "weight", None)]

    merged = auto_isolate_bidi(f"عمولة {ar_numeric_expr('2%')} – {ar_numeric_expr('2.75%')} لكل عملية")
    assert "\u20662%\u00a0–\u00a02.75%\u2069" in merged and "%2" not in merged
    assert _weights(ar_title("عنوان رئيسي", size=46, max_width=6.0)) == ["BOLD"]
    assert _weights(editorial_line("تفصيل تحريري", C.GOLD, max_width=5.6).text_mob) == ["NORMAL"]
    assert _weights(bottom_strip("خلاصة ختامية", C.TEAL, width=10.2).text_mob) == ["NORMAL"]
    assert _weights(progress_bar_rtl("نسبة الإنجاز", 0.55, value_text="55%", width=6.2).label_mob) == ["NORMAL"]
    assert _weights(bar_chart_rtl([("بغداد", 65)], width=6.4, is_percent=True).rows[0].label_mob) == ["NORMAL"]
    assert _weights(speedometer_gauge(42, "العراق", size="compact").label_mob) == ["NORMAL"]


@pytest.mark.requires_manim
def test_gauge_aperture_timeline_clearance_and_iraqpass_defaults():
    """Verify gauge_rtl inner aperture clearance, timeline node offset, and iraq_pass_phone defaults."""
    from components.charts import gauge_rtl, timeline_nodes_rtl

    def _weights(mob) -> list[str]:
        return [str(getattr(m, "weight")).upper() for m in mob.get_family() if getattr(m, "weight", None)]

    g = gauge_rtl(43.6, "مؤشر التجربة", value_text="43.6%", radius=1.25, stroke_width=22.0, color=C.GOLD)
    inner_r = max(0.45, 1.25 - max(0.24, min(1.25 * 0.34, 22.0 / 72.0)))
    assert float(g.value_mob.width) <= inner_r * 1.40
    assert math.hypot(float(g.value_mob.width) / 2.0, float(g.value_mob.height) / 2.0) < inner_r * 0.96
    assert _weights(g.label_mob) == ["NORMAL"]
    tl = timeline_nodes_rtl(
        [("2023", "بداية"), ("2025", "توسع"), ("2026", "إطلاق")], orientation="horizontal", width=9.0
    )
    rail_y = float(tl.rail.get_center()[1])
    assert all(abs(float(n.get_center()[1]) - rail_y) >= 0.25 for n in tl.nodes)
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


def test_camera_focus_push_2d_3d_smpte_and_budget_clamping(monkeypatch):
    """Verify 2D parallax push, logo immunity, SMPTE clamping, 3D HUD dispatch, and shot-local budget clamping."""
    sync_mod, _HarnessScene, _make_mob = build_camera_focus_harness(monkeypatch)
    min_x, max_x, min_y, max_y = sync_mod.SMPTE_SAFE_BOUNDS
    _dist = lambda a, b: math.sqrt(sum((float(x) - float(y)) ** 2 for x, y in zip(a, b)))  # noqa: E731
    sc2d = _HarnessScene()
    plate, fg, logo = (
        _make_mob(14.222, 8.0, z_index=-10),
        _make_mob(6.0, 3.0, center=(0.5, 0.0, 0.0), z_index=10),
        _make_mob(1.2, 1.0, center=(-6.3, 3.3, 0.0), z_index=1000),
    )
    plate._is_2d_plate, logo._is_brand_logo = True, True
    sc2d._logo_mob, sc2d.mobjects = logo, [plate, fg, logo]
    fg_w0, fg_c0, plate_w0, logo_c0, logo_w0 = (
        float(fg.width),
        fg.get_center().copy(),
        float(plate.width),
        logo.get_center().copy(),
        float(logo.width),
    )
    rec2d = sc2d.camera_focus_push(
        zoom=1.08,
        phi_deg=18.0,
        theta_deg=-12.0,
        run_time=0.65,
        restore=True,
        label="S2dTest",
        next_shot_end=5.0,
        plate_mob=plate,
        fg_mobs=[fg],
    )
    assert (
        rec2d["mode"] == "2d_parallax_push"
        and sc2d.move_calls == []
        and rec2d["bg_scale"] > rec2d["fg_scale"] > 1.0
        and len(sc2d.played) == 2
    )
    assert (
        abs(float(plate.width) - plate_w0) < 1e-3
        and abs(float(fg.width) - fg_w0) < 1e-3
        and _dist(fg.get_center(), fg_c0) < 1e-3
        and _dist(logo.get_center(), logo_c0) < 1e-6
        and abs(float(logo.width) - logo_w0) < 1e-6
    )
    sc_edge = _HarnessScene()
    edge_plate, edge_fg = (
        _make_mob(14.222, 8.0, z_index=-10),
        _make_mob((max_x - min_x) - 0.08, (max_y - min_y) - 0.08, center=(0.0, 0.0, 0.0), z_index=10),
    )
    edge_plate._is_2d_plate, sc_edge.mobjects = True, [edge_plate, edge_fg]
    rec_edge = sc_edge.camera_focus_push(
        zoom=1.18,
        phi_deg=20.0,
        theta_deg=15.0,
        run_time=0.5,
        restore=False,
        label="SEdge",
        next_shot_end=5.0,
        plate_mob=edge_plate,
        fg_mobs=[edge_fg],
    )
    assert rec_edge["mode"] == "2d_parallax_push" and rec_edge["smpte_clamped"] is True
    assert (
        float(edge_fg.get_left()[0]) >= min_x - 1e-4
        and float(edge_fg.get_right()[0]) <= max_x + 1e-4
        and float(edge_fg.get_bottom()[1]) >= min_y - 1e-4
        and float(edge_fg.get_top()[1]) <= max_y + 1e-4
    )
    sc3d = _HarnessScene()
    p3, hud3, prism3, logo3 = (
        _make_mob(14.222, 8.0, z_index=-10),
        _make_mob(4.0, 0.8, center=(0.0, 2.5, 0.0), z_index=20, kind="text"),
        _make_mob(2.0, 2.0, center=(0.0, 0.0, 0.0), z_index=5, kind="prism"),
        _make_mob(1.2, 1.0, center=(-6.3, 3.3, 0.0), z_index=1000),
    )
    p3._is_2d_plate, logo3._is_brand_logo, sc3d._logo_mob, sc3d.mobjects = True, True, logo3, [p3, hud3, prism3, logo3]
    rec3d = sc3d.camera_focus_push(
        zoom=1.08,
        phi_deg=20.0,
        theta_deg=12.0,
        run_time=0.65,
        restore=True,
        label="S3dTest",
        next_shot_end=5.0,
        plate_mob=p3,
        fg_mobs=[hud3, prism3],
    )
    assert (
        rec3d["mode"] == "three_d_camera"
        and len(sc3d.move_calls) == 2
        and sc3d.move_calls[1]["zoom"] == 1.0
        and not hasattr(sc3d, "_camera_dirty")
    )
    fixed_ids = {id(m) for m in sc3d._fixed_hud_mobjects}
    assert {id(p3), id(hud3), id(logo3)}.issubset(fixed_ids) and id(prism3) not in fixed_ids
    sc_budget = _HarnessScene()
    sc_budget.time, sc_budget._ordered = 5.0, [("s1.end", 5.0), ("s2.start", 8.0)]
    b_plate, b_fg = _make_mob(14.222, 8.0, z_index=-10), _make_mob(4.0, 2.0, z_index=10)
    b_plate._is_2d_plate, sc_budget.mobjects = True, [b_plate, b_fg]
    assert abs(sc_budget._remaining_cue_budget(next_shot_end=5.40) - 0.40) < 1e-6
    rec_tight = sc_budget.camera_focus_push(
        zoom=1.08, run_time=0.65, restore=True, next_shot_end=5.40, plate_mob=b_plate, fg_mobs=[b_fg]
    )
    assert (
        rec_tight["mode"] == "2d_parallax_push"
        and rec_tight["budget_clamped"] is True
        and rec_tight["elapsed_s"] <= 0.40 + 1e-6
        and sc_budget.now <= 5.40 + 1e-6
    )
    sc_budget.time = 5.38
    rec_skip = sc_budget.camera_focus_push(
        zoom=1.08, run_time=0.65, restore=True, next_shot_end=5.40, plate_mob=b_plate, fg_mobs=[b_fg]
    )
    assert rec_skip["mode"] == "budget_skipped" and rec_skip["elapsed_s"] == 0.0 and sc_budget.orient_calls == []


def test_in_shot_camera_push_architecture_contracts(repo_ast_cache):
    """AST contract: zero post-shot pushes, zero _camera_dirty resets, zero dead fallback modes, and in-shot cine hold
    wiring.
    """
    repo_root = Path(__file__).resolve().parents[1]
    sync_tree = repo_ast_cache.get_tree(repo_root / "components" / "sync.py")
    sync_tokens = repo_ast_cache.names_used(sync_tree) | set(repo_ast_cache.string_constants(sync_tree))
    assert not ({"_camera_dirty", "moving_camera_2d", "target_focal_push", "instant_zero_drift"} & sync_tokens)
    cls_node = repo_ast_cache.find_class(repo_root / "components" / "sync.py", "SyncedChapterScene")
    assert cls_node is not None
    methods = {n.name: n for n in cls_node.body if isinstance(n, ast.FunctionDef)}
    runner_fn = methods["run_chapter_shots"]
    assert "camera_focus_push" not in repo_ast_cache.call_names(runner_fn)
    assert "_active_shot_focus_push" in repo_ast_cache.names_used(runner_fn)
    exec_fn = methods["_execute_camera_push"]
    exec_tokens = repo_ast_cache.names_used(exec_fn) | set(repo_ast_cache.string_constants(exec_fn))
    assert {"2d_parallax_push", "three_d_camera", "auto_protect_2d_hud_and_plates"}.issubset(exec_tokens)
    sh_tree = repo_ast_cache.get_tree(repo_root / "components" / "shot_helpers.py")
    sh_fns = {n.name: n for n in sh_tree.body if isinstance(n, ast.FunctionDef)}
    assert "_run_in_shot_camera_focus_push" in repo_ast_cache.call_names(sh_fns["_bounded_kinetic_hold"])
    eng_fn = sh_fns["_cine_engine"]
    eng_calls = [
        (n.lineno, n.func.id if isinstance(n.func, ast.Name) else n.func.attr)
        for n in ast.walk(eng_fn)
        if isinstance(n, ast.Call) and isinstance(n.func, (ast.Name, ast.Attribute))
    ]
    assert "clear_fg_motion" not in {name for _, name in eng_calls}
    hold_line = min(ln for ln, name in eng_calls if name == "_bounded_kinetic_hold")
    store_line = min(ln for ln, name in eng_calls if name == "store_shot")
    assert hold_line < store_line
    assert "clear_fg_motion" not in repo_ast_cache.call_names(sh_fns["reveal_custom_body"])
    dissolve_fn = repo_ast_cache.find_func(repo_root / "components" / "layout.py", "_dissolve_plate")
    assert dissolve_fn is not None
    dissolve_calls = [
        (n.lineno, n.func.id if isinstance(n.func, ast.Name) else n.func.attr)
        for n in ast.walk(dissolve_fn)
        if isinstance(n, ast.Call) and isinstance(n.func, (ast.Name, ast.Attribute))
    ]
    clear_line = min(ln for ln, name in dissolve_calls if name == "_clear_scene_fg_motion")
    fade_line = min(ln for ln, name in dissolve_calls if name == "FadeIn")
    assert clear_line < fade_line


def test_component_architecture_zero_cycles_and_function_size_bounds(repo_ast_cache):
    """Verify zero circular imports in layout.py, <=14 component modules, and zero functions >150 LOC."""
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
    """Verify resolve_word_timestamps_for_text matches exact, normalized, and paraphrased Arabic headlines without false
    positives.
    """
    from components.arabic import resolve_word_timestamps_for_text

    raw_words = [
        ("لو", 8.70, 8.95),
        ("رسوم", 9.10, 9.50),
        ("يدعمها", 9.55, 9.95),
        ("وزيرها", 10.00, 10.40),
        ("على", 10.45, 10.65),
        ("التطبيقات", 10.70, 11.10),
        ("ترفع", 11.15, 11.45),
        ("كلفة", 11.50, 11.80),
        ("التوصيل؟", 11.85, 12.25),
        ("لو", 12.30, 12.50),
        ("تفتح", 12.55, 12.85),
        ("البرلمان", 72.90, 73.30),
        ("صوّت", 73.35, 73.70),
        ("عليها", 73.75, 74.05),
        ("باسم", 74.10, 74.40),
        ("والعلوم", 79.00, 79.45),
        ("والتكنولوجيا.", 79.50, 80.10),
        ("موقعها", 81.00, 81.45),
        ("هاي", 101.00, 101.30),
        ("الأهداف", 101.35, 101.85),
        ("ما", 101.90, 102.10),
        ("إجت", 102.15, 102.45),
        ("بقائمة", 102.50, 102.95),
        ("وحدة؛", 103.00, 103.40),
    ]
    transcript = [{"word": w, "start": s, "end": e} for w, s, e in raw_words]
    for query, t0, exp_tail, min_len in (
        ("ترفع كلفة التوصيل", 10.5, ["ترفع", "كلفة", "التوصيل؟"], 3),
        ("لو رسوم ترفع كلفة التوصيل؟", 10.5, ["ترفع", "كلفة", "التوصيل؟"], 4),
        ("أربعة أهداف — بلا قائمة موحّدة", 101.2, ["الأهداف", "بقائمة", "وحدة؛"], 3),
        ("البرلمان صوّت — والموقع اختصر", 74.8, ["البرلمان", "صوّت", "موقعها"], 3),
    ):
        res = resolve_word_timestamps_for_text(query, words=transcript, start_time=t0)
        assert res is not None and len(res) >= min_len and [w["word"] for w in res[-len(exp_tail) :]] == exp_tail
    assert resolve_word_timestamps_for_text("كوكب المريخ والفضاء الخارجي", words=transcript, start_time=10.0) is None


@pytest.mark.requires_manim
def test_camera_push_relative_theta_and_headline_hud_exclusion():
    from manim import Dot, Rectangle
    from components import shot_helpers, sync

    def _init_mock_3d(self):
        self._cam = SimpleNamespace(
            get_phi=lambda: 0.0,
            get_theta=lambda: -math.pi / 2.0,
            get_zoom=lambda: 1.0,
            get_frame_center=lambda: [0.0, 0.0, 0.0],
        )
        self.moves, self.mobjects, self._fixed_hud_mobjects = [], [], set()

    _Mock3DScene = type(
        "_Mock3DScene",
        (sync.SyncedChapterScene,),
        {
            "camera": property(lambda self: self._cam, lambda self, v: setattr(self, "_cam", v)),
            "__init__": _init_mock_3d,
            "move_camera": lambda self, **kw: self.moves.append(dict(kw)),
            "wait": lambda self, _dt=0.0: None,
        },
    )
    s3d, cube_3d = _Mock3DScene(), Dot()
    cube_3d._is_3d = True
    s3d.mobjects = [cube_3d]
    s3d._execute_camera_push(
        {
            "zoom": 1.08,
            "phi_deg": 0.0,
            "theta_deg": 12.0,
            "frame_center": None,
            "in_rt": 0.2,
            "hold_rt": 0.1,
            "out_rt": 0.2,
        },
        target=None,
        rt=0.2,
        restore_rt=0.2,
        restore=True,
        do_restore=True,
    )
    assert len(s3d.moves) == 2
    assert math.isclose(s3d.moves[0]["theta"], -math.pi / 2.0 + math.radians(12.0), abs_tol=1e-5)
    assert math.isclose(s3d.moves[1]["theta"], -math.pi / 2.0, abs_tol=1e-5)
    hd = Rectangle(width=4.0, height=0.8)
    shot_helpers.place_headline(hd)
    assert getattr(hd, "_is_headline", False) is True and getattr(hd, "_is_fixed_hud", False) is True
    body_dot, s2d = Dot(), _Mock3DScene()
    s2d.camera, s2d.mobjects = None, [hd, body_dot]
    _is3d, _bg, fg_list = s2d._classify_camera_push_layers(plate_mob=None, fg_mobs=None, target=None)
    assert hd not in fg_list and body_dot in fg_list


@pytest.mark.requires_manim
def test_radial_gauge_3d_mixed_hud_auto_protection():
    """Verify auto_protect_2d_hud_and_plates fixes 2D text/readouts while excluding 3D geometry."""
    from manim import Prism, Text, VGroup
    from components import sync, three_d

    gauge = three_d.radial_gauge_3d(0.64, center_label="64%", subtitle="الخدمات")
    assert getattr(gauge.ring, "_is_3d", False) is True
    assert not hasattr(gauge.readout, "_is_2d_hud")
    assert not hasattr(gauge.subtitle, "_is_2d_hud")
    plinth = three_d.plinth_3d(2.4)
    dossier = three_d.dossier_3d(width=1.6)
    pedestal = Prism(dimensions=[1.2, 0.2, 0.3])
    lbl_a = Text("عراق باس")
    lbl_b = Text("قانون غائب")
    mixed_col = VGroup(plinth, dossier, pedestal, VGroup(lbl_a, lbl_b))
    fixed_seen: list[object] = []

    def _init_mock_hud(self):
        self.animate_mode = True
        self.mobjects = [VGroup(gauge), mixed_col]
        self._fixed_hud_mobjects = []

    sc = type(
        "_MockHudScene",
        (sync.SyncedChapterScene,),
        {"__init__": _init_mock_hud, "add_fixed_in_frame_mobjects": lambda self, *mobs: fixed_seen.extend(mobs)},
    )()
    sc.auto_protect_2d_hud_and_plates()
    assert gauge.readout in fixed_seen and gauge.subtitle in fixed_seen
    assert gauge.ring not in fixed_seen and plinth not in fixed_seen
    assert dossier not in fixed_seen and pedestal not in fixed_seen
    assert any(m is lbl_a or lbl_a in m.get_family() for m in fixed_seen)


@pytest.mark.requires_manim
def test_lock_2d_hud_excludes_3d_and_offline_phone_chrome():
    """Verify lock_2d_hud excludes 3D geometry and smartphone_mockup exposes offline status chrome."""
    from manim import Prism, Text, VGroup
    from components import cards, shot_helpers, sync, three_d

    plinth = three_d.plinth_3d(2.4)
    dossier = three_d.dossier_3d(width=1.6)
    pedestal = Prism(dimensions=[1.2, 0.2, 0.3])
    mixed_col = VGroup(plinth, dossier, pedestal, VGroup(Text("عراق باس"), Text("قانون غائب")))
    fixed_seen: list[object] = []

    def _init_mock_hud(self):
        self.animate_mode = True
        self.mobjects = [mixed_col]
        self._fixed_hud_mobjects = []

    sc = type(
        "_MockHudScene",
        (sync.SyncedChapterScene,),
        {"__init__": _init_mock_hud, "add_fixed_in_frame_mobjects": lambda self, *mobs: fixed_seen.extend(mobs)},
    )()
    shot_helpers.lock_2d_hud(sc, mixed_col, dossier, replace=True)
    assert dossier not in fixed_seen and plinth not in fixed_seen and pedestal not in fixed_seen
    assert all(not sc._contains_3d_geometry(m) for m in fixed_seen)
    phone = cards.smartphone_mockup(
        icon_name="wifi-off",
        title_text="توقّف الرفع",
        sub_text="انقطع الاتصال",
        spec=cards.PhoneSpec(show_status_chrome=True),
    )
    assert getattr(phone.status_chrome, "offline", False) is True


@pytest.mark.requires_manim
def test_progressive_fg_motion_attached_across_cine_modes():
    from manim import Rectangle
    from components import shot_helpers

    sc = types.SimpleNamespace(animate_mode=True)
    d1, d2 = Rectangle(width=1.4, height=1.0), Rectangle(width=1.4, height=1.0)
    attached: set[int] = set()
    n1 = shot_helpers._attach_progressive_fg_motion(sc, [d1], fg_motion=None, attached_ids=attached)
    assert n1 == 1 and len(d1.get_updaters()) >= 1 and len(d2.get_updaters()) == 0
    n2 = shot_helpers._attach_progressive_fg_motion(sc, [d2], fg_motion=None, attached_ids=attached)
    assert n2 == 1 and len(d2.get_updaters()) >= 1


# ---------------------------------------------------------------------------
# 11. Plate Scaling, Filter Parity, Padding Compensation & Tone-Mapping
# ---------------------------------------------------------------------------


@pytest.mark.requires_pil
def test_plate_resolution_respect_manim_config_and_8k_px_scale(tmp_path: Path, monkeypatch):
    """respect_manim_config=False returns 8K under 720p config, and profile='8k' resolves px_scale=540."""
    from PIL import Image as pil_image
    from components import plates

    install_fake_manim_plate(monkeypatch, pixel_w=1280, pixel_h=720, with_image_loader=True)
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
    install_fake_manim_plate(monkeypatch, pixel_w=1280, pixel_h=720, with_image_loader=True)
    monkeypatch.delenv("MANIM_PLATE_RESOLUTION", raising=False)
    monkeypatch.delenv("PLATE_RESOLUTION", raising=False)
    # 2. ChapterPlateEngine(profile='8k') resolves 8K target_size
    src_dir = tmp_path / "assets" / "ch02_04"
    src_dir.mkdir(parents=True, exist_ok=True)
    pil_image.new("RGB", (640, 480), (45, 70, 110)).save(src_dir / "sample.jpg")
    eng_8k = plates.ChapterPlateEngine(
        "ch02_04", cache_subdir="graded", real_root=tmp_path / "assets", profile="8k", offline=True
    )
    assert eng_8k.plate_size() == (7680, 4320)


@pytest.mark.requires_pil
def test_scale_filter_radius_and_grade_unsharp_mask_ratio(monkeypatch, pil_filter):
    """scale_filter_radius and grade_image UnsharpMask scale in exact 1:3:6 ratio across 720p, 4K, 8K."""
    from PIL import Image as pil_image
    from components import plates

    r_720 = plates.scale_filter_radius(3.0, 1280)
    r_4k = plates.scale_filter_radius(3.0, 3840)
    r_8k = plates.scale_filter_radius(3.0, 7680)
    assert math.isclose(r_4k / r_720, 3.0, rel_tol=1e-6)
    assert math.isclose(r_8k / r_720, 6.0, rel_tol=1e-6)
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


@pytest.mark.requires_pil
@pytest.mark.parametrize(
    "method", ["render_plate_to_cache", "render_split_to_cache", "_prep_image", "plate2", "render_bleed_to_cache"]
)
def test_plate_engine_blur_radii_scale_proportionally(tmp_path: Path, monkeypatch, pil_filter, method: str):
    """Caller blur and bleed seam GaussianBlur radii scale in exact 3x ratio between 640px and 1920px."""
    from PIL import Image as pil_image
    from components import plates

    src_dir = tmp_path / "assets" / "ch01"
    src_dir.mkdir(parents=True, exist_ok=True)
    pil_image.new("RGB", (320, 180), (60, 80, 120)).save(src_dir / "a.jpg")
    pil_image.new("RGB", (320, 180), (120, 80, 60)).save(src_dir / "b.jpg")
    install_fake_manim_plate(monkeypatch, pixel_w=1280, pixel_h=720, with_image_loader=True)
    eng = plates.ChapterPlateEngine("ch01", cache_subdir="graded", real_root=tmp_path / "assets", offline=True)
    radii: list[float] = []
    if method == "render_bleed_to_cache":
        orig_gb = pil_filter.GaussianBlur
        monkeypatch.setattr(
            pil_filter, "GaussianBlur", lambda radius=2: (radii.append(float(radius)), orig_gb(radius=radius))[1]
        )
        eng.render_bleed_to_cache("a.jpg", blur=0, target_size=(640, 360))
        r_small = radii[0]
        radii.clear()
        eng.render_bleed_to_cache("a.jpg", blur=0, target_size=(1920, 1080))
        assert math.isclose(radii[0] / r_small, 3.0, rel_tol=1e-6)
        return
    orig_fast_blur = plates.fast_gaussian_blur
    monkeypatch.setattr(
        plates,
        "fast_gaussian_blur",
        lambda im, radius, **kw: (radii.append(float(radius)), orig_fast_blur(im, radius, **kw))[1],
    )
    for sz in ((640, 360), (1920, 1080)):
        if method == "render_split_to_cache":
            eng.render_split_to_cache("a.jpg", "b.jpg", rblur=3.0, lblur=0.0, target_size=sz)
        else:
            getattr(eng, method)("a.jpg", blur=3.0, target_size=sz)
    assert math.isclose(radii[1] / radii[0], 3.0, rel_tol=1e-6)


@pytest.mark.requires_pil
def test_assemble_rgba_scaled_rim_and_exact_bounds():
    """assemble_rgba honors scaled rim_width and draws strictly within [pos, pos + size - 1]."""
    from PIL import Image as pil_image
    from components.realmedia import assemble_rgba

    body = pil_image.new("RGBA", (100, 80), (30, 60, 90, 255))
    pos = (20, 15)
    thin = assemble_rgba(
        body, (160, 140), pos, shadow_dy=0, radius=4, blur=0, alpha=0, rim=(255, 0, 0, 255), rim_width=3
    )
    thick = assemble_rgba(
        body, (160, 140), pos, shadow_dy=0, radius=4, blur=0, alpha=0, rim=(255, 0, 0, 255), rim_width=10
    )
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
def test_rgba_padding_compensated_foreground_sizing(tmp_path: Path, monkeypatch):
    """framed_portrait, framed_portrait_pair, and card compensate for shadow padding within 1%."""
    from PIL import Image as pil_image
    from components import realmedia

    install_fake_manim_plate(monkeypatch, pixel_w=1280, pixel_h=720, with_image_loader=True)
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
    # 2. realmedia.card compensates for pad_xy (both cached and uncached)
    c_mob = realmedia.card("demo_card.jpg", width=5.0, ratio=0.72, tilt=0)
    cw, res_scale = realmedia._foreground_raster_scale(5.0, min_px=1100, baseline_px=1100)
    ch = max(200, round(cw * 0.72))
    pad_xy = round(160 * res_scale)
    c_vis_w = c_mob.width * (cw / (cw + pad_xy))
    c_vis_h = c_mob.height * (ch / (ch + pad_xy))
    assert abs(c_vis_w - 5.0) / 5.0 < 0.01
    assert abs(c_vis_h - (5.0 * 0.72)) / (5.0 * 0.72) < 0.01


@pytest.mark.requires_pil
def test_bt709_smooth_tonemap_and_cache_hygiene(repo_ast_cache):
    """grade_image is smooth & monotonic around darken=0.85, restores dark detail, keeps WCAG/APCA compliance."""
    from PIL import Image as pil_image
    from components import plates
    from components.tokens import rgb_to_hex

    def _luma(rgb):
        r, g, b = rgb
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    # 1. Smooth, monotonic response across darken values spanning 0.85 (no step discontinuity)
    darkens = [0.50, 0.70, 0.80, 0.82, 0.84, 0.849, 0.85, 0.851, 0.86, 0.88, 0.92, 0.96]
    bright_patch = pil_image.new("RGB", (16, 16), (220, 220, 220))
    lumas = [
        _luma(plates.grade_image(bright_patch, darken=d, tint=0.0, sat=1.0, con=1.0).getpixel((8, 8))) for d in darkens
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
    mid_bright = plates.grade_image(
        pil_image.new("RGB", (16, 16), (170, 170, 170)), darken=0.55, tint=0.15, sat=1.0, con=1.0
    ).getpixel((8, 8))
    pure_white = plates.grade_image(
        pil_image.new("RGB", (16, 16), (255, 255, 255)), darken=0.55, tint=0.15, sat=1.0, con=1.0
    ).getpixel((8, 8))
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
    rm_strings = repo_ast_cache.string_constants(repo_ast_cache.get_tree(repo_root / "components" / "realmedia.py"))
    assert not any("bg4k_" in s for s in rm_strings)
    assert "4K (3840x2160)" not in (plates.ChapterPlateEngine.__doc__ or "")


def test_pure_python_resolution_filter_padding_and_tonemap_math(monkeypatch, repo_ast_cache):
    """Zero-dependency headless verification of resolution, px_scale, filter, padding, and tone-map math."""
    from conftest import install_fake_manim_plate
    from components import plates

    install_fake_manim_plate(monkeypatch, pixel_w=1280, pixel_h=720, with_image_loader=False)
    monkeypatch.delenv("MANIM_PLATE_RESOLUTION", raising=False)
    monkeypatch.delenv("PLATE_RESOLUTION", raising=False)
    # 1. Resolution
    assert plates.ChapterPlateEngine("ch02_04", respect_manim_config=False).plate_size() == (7680, 4320)
    assert plates.resolve_plate_resolution(respect_manim_config=False) == (7680, 4320)
    assert plates.resolve_plate_resolution(respect_manim_config=True) == (1280, 720)
    # 2. Filter radius proportionality (720p : 4K : 8K = 1 : 3 : 6)
    assert math.isclose(plates.scale_filter_radius(24.0, 1280), 8.0, rel_tol=1e-6)
    assert math.isclose(plates.scale_filter_radius(24.0, 3840), 24.0, rel_tol=1e-6)
    assert math.isclose(plates.scale_filter_radius(24.0, 7680), 48.0, rel_tol=1e-6)
    # 3. Padding compensation exactness
    comp = plates.compensated_canvas_width(4.0, 900, 1140)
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
    rm_strings = repo_ast_cache.string_constants(repo_ast_cache.get_tree(repo_root / "components" / "realmedia.py"))
    assert not any("bg4k_" in s for s in rm_strings)
    assert "4K (3840x2160)" not in (plates.ChapterPlateEngine.__doc__ or "")


def test_hud_partitioning_and_font_floor_contracts_headless(repo_ast_cache):
    """Headless AST verification for automatic 2D/3D HUD partitioning, 3D exclusion,
    24pt lint_frame floor, and Regular default weight in editorial_line."""
    repo_root = Path(__file__).resolve().parents[1]
    sync_tree = repo_ast_cache.get_tree(repo_root / "components" / "sync.py")
    three_d_tree = repo_ast_cache.get_tree(repo_root / "components" / "three_d.py")
    helpers_tree = repo_ast_cache.get_tree(repo_root / "components" / "shot_helpers.py")
    # 1. Zero legacy _is_2d_hud opt-in tags remain in sync.py or three_d.py
    assert "_is_2d_hud" not in (
        repo_ast_cache.names_used(three_d_tree) | set(repo_ast_cache.string_constants(three_d_tree))
    )
    assert "_is_2d_hud" not in (repo_ast_cache.names_used(sync_tree) | set(repo_ast_cache.string_constants(sync_tree)))
    # 2. Automatic recursive partitioning & 3D exclusion in sync.py and shot_helpers.py
    sync_names = repo_ast_cache.names_used(sync_tree)
    assert {"_is_atomic_3d", "_filter_pure_2d_hud_targets"}.issubset(sync_names)
    assert "_filter_2d_hud_mobs" in repo_ast_cache.names_used(helpers_tree)
    # 3. Hard MIN_FONT_SIZE (24pt) floor in lint_frame and Regular default in editorial_line
    assert any(
        isinstance(n, ast.Call)
        and isinstance(n.func, ast.Name)
        and n.func.id == "max"
        and any(
            isinstance(a, ast.Call)
            and isinstance(a.func, ast.Name)
            and a.func.id == "float"
            and a.args
            and isinstance(a.args[0], ast.Name)
            and a.args[0].id == "MIN_FONT_SIZE"
            for a in n.args
        )
        for n in ast.walk(sync_tree)
    )
    ed_fn = repo_ast_cache.find_func(repo_root / "components" / "cards.py", "editorial_line")
    assert ed_fn is not None
    assert "Regular" in repo_ast_cache.string_constants(ed_fn)
    assert any(
        isinstance(n, ast.IfExp) and isinstance(n.orelse, ast.Constant) and n.orelse.value == "Regular"
        for n in ast.walk(ed_fn)
    )
    assert not any(
        isinstance(n, ast.Compare)
        and any(isinstance(op, ast.GtE) for op in n.ops)
        and any(isinstance(c, ast.Constant) and c.value == 42 for c in n.comparators)
        for n in ast.walk(ed_fn)
    )
    assert any(
        isinstance(n, ast.keyword)
        and n.arg == "min_font_size"
        and isinstance(n.value, ast.Name)
        and n.value.id == "MIN_FONT_SIZE"
        for n in ast.walk(ed_fn)
    )


def test_shot_motion_controller_lifecycle_headless(repo_ast_cache):
    """Headless behavioral check for ShotMotionController lifecycle, suspension/resume, and logo preservation."""
    from components.tokens import clear_fg_motion_updaters

    tree = repo_ast_cache.get_tree(REPO_ROOT / "components" / "shot_helpers.py")
    top_defs = {n.name: n for n in tree.body if isinstance(n, (ast.ClassDef, ast.FunctionDef))}
    sh_tokens = repo_ast_cache.names_used(tree) | set(repo_ast_cache.string_constants(tree))
    assert "_fg_motion_entries" not in sh_tokens and {"ShotMotionController", "attach_fg_updater"} <= set(top_defs)
    assert {"_preroll_wait_on_prev_plate", "suspend_for_targets"}.issubset(sh_tokens)
    ns: dict[str, object] = {
        "_contains_arabic_text": lambda m: bool(getattr(m, "_is_text", False)),
        "clear_fg_motion_updaters": clear_fg_motion_updaters,
    }
    for name in (
        "_MotionEntry",
        "_mob_family_ids",
        "_is_brand_logo_family",
        "ShotMotionController",
        "_extract_animation_targets",
    ):
        exec(compile(ast.Module(body=[top_defs[name]], type_ignores=[]), "<shot_helpers>", "exec"), ns)
    ctrl, child = ns["ShotMotionController"](), FakeMobject()
    parent = FakeMobject(submobjects=[child])
    pkt, ar_txt, logo = FakeMobject(), FakeMobject(_is_text=True), FakeMobject(_is_brand_logo=True)
    u_parent, u_pkt, u_logo = (lambda m, dt: None), (lambda m, dt: None), (lambda m, dt: None)
    logo.add_updater(u_logo)
    assert ctrl.register(ar_txt, lambda m, dt: None, kind="float") is None
    assert ctrl.register(logo, lambda m, dt: None, kind="pulse") is None
    assert ctrl.register(parent, u_parent, kind="float") is not None
    assert ctrl.register(pkt, u_pkt, kind="flow") is not None
    targets = ns["_extract_animation_targets"](
        [types.SimpleNamespace(animations=[types.SimpleNamespace(mobject=child)])]
    )
    suspended = ctrl.suspend_for_targets(targets)
    assert u_parent not in parent.updaters and u_pkt in pkt.updaters
    ctrl.resume(suspended)
    assert u_parent in parent.updaters
    ctrl.clear_scope(None, parent, pkt, logo)
    assert not parent.updaters and not pkt.updaters and u_logo in logo.updaters


@pytest.mark.requires_manim
def test_play_rehook_beat_animates_label_and_icon_targets(monkeypatch):
    """Behavioral verification that play_rehook_beat passes full label to write_rtl and badge[0]/ic to pop_in."""
    from manim import Rectangle
    from components import shot_helpers

    write_targets: list[object] = []
    pop_targets: list[object] = []
    orig_write_rtl = shot_helpers.write_rtl
    orig_pop_in = shot_helpers.pop_in
    monkeypatch.setattr(shot_helpers, "kb_wait", lambda *a, **k: None)
    monkeypatch.setattr(shot_helpers, "lock_2d_hud", lambda *a, **k: None)
    monkeypatch.setattr(
        shot_helpers,
        "write_rtl",
        lambda mob, *a, **k: (write_targets.append(mob), orig_write_rtl(mob, *a, **k))[1],
    )
    monkeypatch.setattr(
        shot_helpers,
        "pop_in",
        lambda mob, *a, **k: (pop_targets.append(mob), orig_pop_in(mob, *a, **k))[1],
    )
    plate = Rectangle(width=14.222, height=8.0)
    sc = StubScene(animate_mode=True, cue_times={"rehook_1": (0.0, 1.0)}, mobjects=[plate])
    sc.dur = lambda _key, cap=1.0: min(0.8, cap)
    badge = shot_helpers.play_rehook_beat(sc, "rehook_1", "تابع القصة", plate_mob=plate)
    assert badge is not None
    assert len(write_targets) == 1 and write_targets[0] is badge[1][0]
    assert badge not in pop_targets and badge[0] in pop_targets and badge[1][1] in pop_targets


def test_bidi_phrase_isolation_and_unary_signs_headless():
    """auto_isolate_bidi and prepare_arabic_text wrap multi-word Latin phrases & unary signs in single LRI..PDI spans.
    """
    from components.arabic import LRI, PDI, auto_isolate_bidi, prepare_arabic_text

    # Plain-space mode (used by captions)
    s1 = auto_isolate_bidi(
        "3D Secure. فاختيار التاجر",
        allow_latin=True,
        normalize_digits=False,
        normalize_percent=False,
        bind_spaces=False,
    )
    assert s1 == f"{LRI}3D Secure{PDI}. فاختيار التاجر"
    assert (
        auto_isolate_bidi(s1, allow_latin=True, normalize_digits=False, normalize_percent=False, bind_spaces=False)
        == s1
    )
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


def test_components_import_graph_acyclic_and_hoisted_imports(repo_ast_cache):
    """components/ stays <= 14 modules with an acyclic top-level DAG and clean hoisted imports."""
    repo_root = Path(__file__).resolve().parents[1]
    comp_dir = repo_root / "components"
    py_files = sorted(comp_dir.glob("*.py"))
    assert len(py_files) <= 14
    edges: dict[str, set[str]] = {}
    allowed_lazy_prefixes = ("manim", "PIL", "playwright", "cairosvg")
    unexpected_lazy: list[tuple[str, str, int, str]] = []
    for path in py_files:
        mod = "components" if path.stem == "__init__" else f"components.{path.stem}"
        _src, tree = repo_ast_cache.get_source_and_tree(path)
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
                cycles.append(trail[trail.index(v) :] + [v])
            elif v not in visited:
                _dfs(v, trail + [v])
        active.remove(u)

    for mod in sorted(edges):
        if mod not in visited:
            _dfs(mod, [mod])
    assert cycles == [], f"Top-level import cycles detected: {cycles}"
    assert unexpected_lazy == [], f"Unexpected function-scoped imports: {unexpected_lazy}"


def test_components_dead_symbols_removed_and_plate_drift_preserved(repo_ast_cache):
    """Verify dead wrappers & unused constants are removed and _reveal_show_body uses _keep_plate_drifting."""
    comp_dir = REPO_ROOT / "components"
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
        defined = {n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))} | {
            t.id for n in tree.body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)
        }
        assert not (set(symbols) & defined), f"Dead symbol(s) still defined in components/{fname}"
    show_fn = repo_ast_cache.find_func(comp_dir / "shot_helpers.py", "_reveal_show_body")
    assert any(
        isinstance(n, ast.With)
        and any(
            isinstance(it.context_expr, ast.Call)
            and isinstance(it.context_expr.func, ast.Name)
            and it.context_expr.func.id == "_keep_plate_drifting"
            and len(it.context_expr.args) == 1
            and isinstance(it.context_expr.args[0], ast.Name)
            and it.context_expr.args[0].id == "plate_mob"
            for it in n.items
        )
        for n in ast.walk(show_fn)
    )
    assert not any(
        isinstance(n, ast.Call)
        and isinstance(n.func, ast.Attribute)
        and isinstance(n.func.value, ast.Name)
        and n.func.value.id == "plate_mob"
        and n.func.attr == "clear_updaters"
        for n in ast.walk(show_fn)
    )


@pytest.mark.requires_pil
def test_shadow_layer_padding_prevents_hard_edge_clipping(tmp_path: Path, monkeypatch):
    """shadow_layer pads by 3*blur+2 so blurred RGBA shadow alpha reaches 0 at all 4 canvas edges."""
    from PIL import Image
    from components import plates, realmedia

    sh = plates.shadow_layer(400, 400, radius=44, blur=20, alpha=185)
    pad = plates.shadow_blur_pad(20)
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
    install_fake_manim_plate(monkeypatch, pixel_w=1280, pixel_h=720, with_image_loader=True)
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
    _sync_mod, _HarnessScene, _make_mob = build_camera_focus_harness(monkeypatch)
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
    _sync_mod, _HarnessScene, _make_mob = build_camera_focus_harness(monkeypatch)
    scene = _HarnessScene()
    plate, fg = (
        _make_mob(14.22, 8.0, center=(0.0, 0.0, 0.0), z_index=-10, kind="rect"),
        _make_mob(4.0, 2.0, center=(0.0, 0.0, 0.0), z_index=10, kind="text"),
    )
    plate._is_2d_plate = True
    events: list[tuple[str, int]] = []
    scene.mobjects, scene._shot_motion_controller = [plate, fg], FakeMotionController(events=events)
    rec = scene.camera_focus_push(zoom=1.08, run_time=0.5, restore=True, plate_mob=plate, fg_mobs=[fg])
    assert rec["mode"] == "2d_parallax_push" and events == [("enter", 2), ("exit", 2)]
    sh_path = REPO_ROOT / "components" / "shot_helpers.py"
    bkh_node, rlb_node = (
        repo_ast_cache.find_func(sh_path, "_bounded_kinetic_hold"),
        repo_ast_cache.find_func(sh_path, "run_live_beats"),
    )
    assert "clear_fg_motion" not in repo_ast_cache.names_used(rlb_node)
    assert any(
        isinstance(n, ast.With)
        and any(
            isinstance(it.context_expr, ast.Call)
            and isinstance(it.context_expr.func, ast.Attribute)
            and isinstance(it.context_expr.func.value, ast.Name)
            and it.context_expr.func.value.id == "ctrl"
            and it.context_expr.func.attr == "suspended_targets"
            and len(it.context_expr.args) == 1
            and isinstance(it.context_expr.args[0], ast.Name)
            and it.context_expr.args[0].id == "beat_targets"
            for it in n.items
        )
        for n in ast.walk(rlb_node)
    )
    push_calls: list[str] = []
    ns = {
        "_run_in_shot_camera_focus_push": lambda *a, **k: push_calls.append("called") or 0.0,
        "scene_now": lambda _s: 0.0,
        "kinetic_hold": lambda *a, **k: None,
    }
    exec(compile(ast.Module(body=[bkh_node], type_ignores=[]), "<shot_helpers>", "exec"), ns)
    ns["_bounded_kinetic_hold"](types.SimpleNamespace(_active_shot_focus_push={"zoom": 1.08}), plate, 0.0)
    assert push_calls == ["called"]


def test_typography_roles_opacity_preservation_and_3d_builders_contracts(repo_ast_cache):
    """Verify explicit Kufi role weights, PopIn leaf opacity preservation, BOLD KPI defaults, and 3D builders."""
    for sz, role, expected in (
        (38, "heading", "Bold"),
        (42, "title", "Bold"),
        (64, "body", "Regular"),
        (64, "subtitle", "Regular"),
    ):
        assert arabic.default_kufi_weight(sz, role=role) == expected
    dim_mob = FakeMobject(fill_opacity=0.38, stroke_opacity=0.42)
    snap = arabic.snapshot_family_opacity(dim_mob)
    arabic.restore_family_opacity(snap, shown=False)
    assert dim_mob.get_fill_opacity() == 0 and dim_mob.get_stroke_opacity() == 0
    arabic.restore_family_opacity(snap, shown=True)
    assert abs(dim_mob.get_fill_opacity() - 0.38) < 1e-6 and abs(dim_mob.get_stroke_opacity() - 0.42) < 1e-6
    dim_img = FakeImageMobject(0.38)
    img_snap = arabic.snapshot_family_opacity(dim_img)
    arabic.restore_family_opacity(img_snap, shown=False)
    assert dim_img.opacity == 0
    arabic.restore_family_opacity(img_snap, shown=True)
    assert abs(dim_img.opacity - 0.38) < 1e-6 and dim_img.pixel_array[-1] == int(round(255 * 0.38))
    badges_tree = repo_ast_cache.get_tree(REPO_ROOT / "components" / "badges.py")
    td_tree = repo_ast_cache.get_tree(REPO_ROOT / "components" / "three_d.py")

    def _has_bold_default(tree_node: ast.AST, param_name: str) -> bool:
        for fn in ast.walk(tree_node):
            if isinstance(fn, ast.FunctionDef):
                all_args = list(fn.args.args) + list(fn.args.kwonlyargs)
                defaults = (
                    [None] * (len(fn.args.args) - len(fn.args.defaults))
                    + list(fn.args.defaults)
                    + list(fn.args.kw_defaults)
                )
                if any(
                    a.arg == param_name and isinstance(d, ast.Constant) and d.value == "BOLD"
                    for a, d in zip(all_args, defaults)
                ):
                    return True
        return any(
            isinstance(kw, ast.keyword)
            and kw.arg == param_name
            and isinstance(kw.value, ast.Constant)
            and kw.value.value == "BOLD"
            for kw in ast.walk(tree_node)
        )

    assert (
        _has_bold_default(badges_tree, "weight")
        and _has_bold_default(badges_tree, "value_weight")
        and _has_bold_default(td_tree, "value_weight")
    )
    td_fns = {n.name: n for n in td_tree.body if isinstance(n, ast.FunctionDef)}
    assert "faceted_prism" in td_fns and any(
        isinstance(c, ast.Call)
        and isinstance(c.func, ast.Attribute)
        and c.func.attr == "set_shade_in_3d"
        and c.args
        and isinstance(c.args[0], ast.Constant)
        and c.args[0].value is False
        for c in ast.walk(td_fns["faceted_prism"])
    )
    for builder_name in (
        "plinth_3d",
        "dossier_3d",
        "bank_card_3d",
        "block_3d",
        "pedestal_3d",
        "tower_3d",
        "cabinet_3d",
    ):
        assert builder_name in td_fns, f"Missing 3D builder {builder_name}"
        calls = repo_ast_cache.call_names(td_fns[builder_name])
        assert "faceted_prism" in calls and "mark_lint_ignore" not in calls and "frame_3d_safe" in calls
        assert ("apply_level_tilt" if builder_name in ("plinth_3d", "pedestal_3d") else "apply_tilt") in calls


def test_deferred_fg_motion_cleanup_at_plate_dissolve_headless(repo_ast_cache):
    """Verify FG motion cleanup is deferred to _dissolve_plate and preserves brand logo."""
    _layout_src, layout_tree = repo_ast_cache.get_source_and_tree(REPO_ROOT / "components" / "layout.py")
    layout_fns = {n.name: n for n in layout_tree.body if isinstance(n, ast.FunctionDef)}
    events: list[str] = []
    _noop = lambda m, dt=0.0: None
    _mk = lambda name, **kw: FakeMobject(
        name=name, updaters=[_noop], on_clear_updaters=lambda m: events.append(f"clear:{m.name}"), **kw
    )
    logo, prev_plate, prev_fg, stray_fg, next_plate = (
        _mk("logo", _is_brand_logo=True),
        _mk("prev_plate"),
        _mk("prev_fg"),
        _mk("stray_fg"),
        _mk("next_plate"),
    )
    scene = StubScene(
        mobjects=[logo, prev_plate, prev_fg, stray_fg],
        on_remove=lambda m: events.append(f"remove:{m.name}"),
        on_play=lambda *anims, **_kw: events.append(f"play:{anims[0]}"),
        _logo_mob=logo,
        _prev_shot_group=SimpleNamespace(submobjects=[prev_plate, prev_fg]),
        _shot_fixed_hud=(prev_plate, prev_fg),
        _fixed_hud_mobjects=[logo, prev_plate, prev_fg],
        _shot_motion_controller=FakeMotionController(events=events),
    )
    layout_ns = {
        "ensure_logo": lambda _s: logo,
        "FadeIn": lambda m: f"FadeIn({m.name})",
        "EASE": SimpleNamespace(standard="standard"),
        "clear_scene_fg_motion": tok.clear_scene_fg_motion,
    }
    exec(
        compile(
            ast.Module(body=[layout_fns["_clear_scene_fg_motion"], layout_fns["_dissolve_plate"]], type_ignores=[]),
            "<layout>",
            "exec",
        ),
        layout_ns,
    )
    layout_ns["_dissolve_plate"](scene, next_plate, run_time=0.55, sweep_stray=True)
    assert "ctrl.clear_scope" in events and events.index("ctrl.clear_scope") < events.index("play:FadeIn(next_plate)")
    assert prev_fg.updaters == [] and stray_fg.updaters == [] and len(logo.updaters) == 1
    assert scene._prev_shot_group is None and scene._active_plate is next_plate


def test_preroll_wait_and_chapter_fg_motion_cleanup_contracts(repo_ast_cache):
    """Verify _preroll_wait_on_prev_plate sequencing and chapter-end FG motion cleanup in SyncedChapterScene."""
    prev_plate, prev_fg, next_plate = (
        FakeMobject(name="prev_plate"),
        FakeMobject(name="prev_fg"),
        FakeMobject(name="next_plate"),
    )
    sh_tree = repo_ast_cache.get_tree(REPO_ROOT / "components" / "shot_helpers.py")
    sh_fns = {n.name: n for n in sh_tree.body if isinstance(n, ast.FunctionDef)}
    waits: list[tuple] = []
    sh_ns = {
        "scene_now": lambda _s: 2.0,
        "_kinetic_wait_until": lambda _s, pm, target, cue_key=None: waits.append((pm.name, round(target, 3), cue_key)),
    }
    exec(compile(ast.Module(body=[sh_fns["_preroll_wait_on_prev_plate"]], type_ignores=[]), "<sh>", "exec"), sh_ns)
    sh_ns["_preroll_wait_on_prev_plate"](
        SimpleNamespace(_prev_shot_group=SimpleNamespace(submobjects=[prev_plate, prev_fg])),
        next_plate,
        7.0,
        0.7,
        cue_key="s1:head",
    )
    assert waits == [("prev_plate", 6.3, "s1:head")]
    prelude_calls = {
        (sub.func.id if isinstance(sub.func, ast.Name) else sub.func.attr): sub.lineno
        for sub in ast.walk(sh_fns["_reveal_shot_prelude"])
        if isinstance(sub, ast.Call) and isinstance(sub.func, (ast.Name, ast.Attribute))
    }
    assert "_preroll_wait_on_prev_plate" in prelude_calls
    assert prelude_calls["_preroll_wait_on_prev_plate"] < prelude_calls["crossfade_plate"]
    assert prelude_calls["_preroll_wait_on_prev_plate"] < prelude_calls["transition_plate"]
    for fn_name in ("_reveal_show_body", "reveal_graph_body", "_reveal_linear_body"):
        assert "_reveal_shot_prelude" in repo_ast_cache.call_names(sh_fns[fn_name]), fn_name
    sync_tree = repo_ast_cache.get_tree(REPO_ROOT / "components" / "sync.py")
    cls_node = next(n for n in sync_tree.body if isinstance(n, ast.ClassDef) and n.name == "SyncedChapterScene")
    methods = {n.name: n for n in cls_node.body if isinstance(n, ast.FunctionDef)}
    for m_name in ("run_chapter_shots", "construct", "tear_down"):
        assert "_clear_fg_motion" in repo_ast_cache.call_names(methods[m_name]), m_name


def test_ttml_safe_margins_default_bidi_punctuation_and_script_hygiene(tmp_path, repo_ast_cache, write_files):
    """Verify validate_file enforces 10% TTML safe margins by default, BiDi strips stray space before ':'/'.', and
    scripts are clean.
    """
    from pipeline import captions

    write_files(
        {
            "bad_margins.ttml": (
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<tt xml:lang="en" ttp:timeBase="media" xmlns="http://www.w3.org/ns/ttml" '
                'xmlns:tts="http://www.w3.org/ns/ttml#styling" xmlns:ttp="http://www.w3.org/ns/ttml#parameter">\n'
                '  <head><layout><region xml:id="bottom" tts:origin="2% 75%" tts:extent="96% 20%"/></layout></head>\n'
                '  <body><div><p begin="00:00:01.000" end="00:00:03.000" region="bottom">Safe margin '
                'test.</p></div></body>\n'
                "</tt>\n"
            ),
        }
    )
    bad_ttml = tmp_path / "bad_margins.ttml"
    _cues, problems = captions.validate_file(bad_ttml, require_rtl_marks=False)
    margin_msgs = [msg for _idx, msg in problems if "safe margin" in msg]
    assert len(margin_msgs) == 3 and all(
        any(side in m for m in margin_msgs) for side in ("left safe margin", "right safe margin", "bottom safe margin")
    )
    assert not any(
        "safe margin" in msg
        for _idx, msg in captions.validate_file(bad_ttml, require_rtl_marks=False, check_regions=False)[1]
    )
    shipped = sorted(
        p
        for p in (REPO_ROOT / "videos" / "iraq-digital-govt" / "captions").iterdir()
        if p.suffix.lower() in (".srt", ".vtt", ".ttml")
    )
    assert len(shipped) >= 6
    for cap_path in shipped:
        assert captions.validate_file(cap_path, require_rtl_marks="-ar." in cap_path.name)[1] == [], cap_path.name
    for raw, expected_sub in (("SuperQi : الدفع", f"{captions.PDI}:"), ("SuperQi . الدفع", f"{captions.PDI}.")):
        fixed = captions.apply_rtl_marks(raw)
        assert expected_sub in fixed and captions.has_valid_rtl_marks(fixed) is True
    for punct in (":", "."):
        assert (
            captions.has_valid_rtl_marks(
                f"{captions.RLI}{captions.RLM}{captions.LRI}SuperQi{captions.PDI} {punct} الدفع{captions.PDI}"
            )
            is False
        )
    for rel in ("videos/iraq-digital-govt/script-round36.txt", "videos/iraq-digital-govt/script_segments.json"):
        assert "SuperQi ،" not in repo_ast_cache.get_text(REPO_ROOT / rel), rel


def test_framelinter_zorder_bg_compositing_and_text_contrast_headless(framelinter_helpers):
    """Verify FrameLinter z-order/draw-order background exclusion and WCAG 2.2 AA/AAA + APCA text contrast."""
    from components.tokens import C, WCAG_AAA_NORMAL

    ns = framelinter_helpers
    card_behind = FakeMobject(
        source_text="card_behind", bbox=(-2.0, 2.0, -1.0, 1.0), z_index=0, fill_color=C.SURFACE, fill_opacity=1.0
    )
    target_text = FakeMobject(source_text="title_text", bbox=(-1.0, 1.0, -0.3, 0.3), z_index=5)
    bright_higher_z = FakeMobject(
        source_text="bright_overlay", bbox=(-2.0, 2.0, -1.0, 1.0), z_index=10, fill_color="#FFFFFF", fill_opacity=1.0
    )
    bright_same_z_later = FakeMobject(
        source_text="bright_later", bbox=(-2.0, 2.0, -1.0, 1.0), z_index=5, fill_color="#FFFFFF", fill_opacity=1.0
    )
    draw_order = {id(card_behind): 0, id(target_text): 1, id(bright_same_z_later): 2, id(bright_higher_z): 3}
    shape_cache = ns["_precompute_shape_cache"](
        [bright_higher_z, bright_same_z_later, card_behind], draw_order=draw_order
    )
    bg_hex, opaque = ns["_effective_bg_from_cache"](
        0.0, 0.0, C.BG, shape_cache, exclude=target_text, target_z=5.0, target_draw_order=1
    )
    assert bg_hex == C.SURFACE, f"Higher-z / later-draw white shapes must not corrupt bg, got {bg_hex}"
    assert opaque is True
    dummy_self = types.SimpleNamespace(_extract_ui_element_colors=ns["_extract_ui_element_colors"])
    recs_aa: list[dict] = []
    ns["_lint_text_contrast"](
        dummy_self,
        target_text,
        "body",
        C.TEXT_MUTED,
        1.0,
        38.0,
        base_bg=C.BG,
        photo_cache=[],
        shape_cache=shape_cache,
        draw_order=draw_order,
        require_aaa=False,
        cached_bbox=lambda m: m._bbox,
        record=lambda kind, mob, lbl, detail, **kw: recs_aa.append({"kind": kind, **kw}),
    )
    assert recs_aa == [], f"High-contrast TEXT_MUTED on SURFACE should pass AA+APCA, got {recs_aa}"
    recs_aaa: list[dict] = []
    ns["_lint_text_contrast"](
        dummy_self,
        target_text,
        "muted_aaa",
        C.MUTED,
        1.0,
        38.0,
        base_bg=C.BG,
        photo_cache=[],
        shape_cache=[],
        draw_order=draw_order,
        require_aaa=True,
        cached_bbox=lambda m: m._bbox,
        record=lambda kind, mob, lbl, detail, **kw: recs_aaa.append({"kind": kind, **kw}),
    )
    assert any(r["kind"] == "low_contrast" and r["required_ratio"] == WCAG_AAA_NORMAL for r in recs_aaa)


def test_framelinter_nontext_ui_contrast_headless(framelinter_helpers):
    """Non-text UI contrast flags faint progress tracks and borders while passing canonical BORDER."""
    ns = framelinter_helpers
    dummy_self = types.SimpleNamespace(_extract_ui_element_colors=ns["_extract_ui_element_colors"])
    faint_track = FakeMobject(
        source_text="faint_track", bbox=(-2.0, 2.0, -0.1, 0.1), z_index=2, fill_color="#2A1A4A", fill_opacity=0.9
    )
    faint_border = FakeMobject(
        source_text="faint_border",
        bbox=(-1.5, 1.5, -0.8, 0.8),
        z_index=2,
        stroke_color=C.INDIGO_SOFT,
        stroke_opacity=0.9,
        stroke_width=2.0,
    )
    good_track = FakeMobject(
        source_text="good_track", bbox=(-2.0, 2.0, -0.1, 0.1), z_index=2, fill_color=C.BORDER, fill_opacity=1.0
    )
    good_border = FakeMobject(
        source_text="good_border",
        bbox=(-1.5, 1.5, -0.8, 0.8),
        z_index=2,
        stroke_color=C.BORDER,
        stroke_opacity=0.55,
        stroke_width=1.5,
    )
    ui_recs: list[dict] = []
    ns["_lint_non_text_ui_contrast"](
        dummy_self,
        [faint_track, faint_border, good_track, good_border],
        base_bg=C.BG,
        photo_cache=[],
        shape_cache=[],
        draw_order={},
        record=lambda kind, mob, lbl, detail, **kw: ui_recs.append({"kind": kind, "label": lbl, **kw}),
    )
    flagged = {r["label"]: r for r in ui_recs}
    assert "faint_track" in flagged and flagged["faint_track"]["kind"] == "low_ui_contrast"
    assert flagged["faint_track"]["wcag"] == "WCAG 2.2 SC 1.4.11"
    assert "faint_border" in flagged and flagged["faint_border"]["kind"] == "low_ui_contrast"
    assert "good_track" not in flagged and "good_border" not in flagged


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
    from components.three_d import rimmed_track_3d

    sc = type("_TestLintScene", (SyncedChapterScene,), {"construct": lambda self: None})()
    bad_bar = progress_bar_rtl("مسار", 0.5, width=4.0, track_color="#231942")
    bad_rim = rimmed_track_3d(0.84, 1.0, 0.2, 0.0, 3.14, channel_color="#231942", rim_color="#231942")
    bad_meter = mini_meter(0.5, "#231942", width=2.4)
    bad_stroked_track = Rectangle(
        width=3.2, height=0.28, fill_color="#231942", fill_opacity=0.95, stroke_color=C.BORDER, stroke_width=1.5
    )
    dark_icon = load_icon("shield-fill", color="#3d4654", height=0.6).shift([-3.0, 2.0, 0.0])
    sc.add(bad_bar, bad_rim, bad_meter, bad_stroked_track, dark_icon)
    issues = sc.lint_frame(strict=False)
    ui_issues = [i for i in issues if i["kind"] == "low_ui_contrast"]
    icon_issues = [i for i in issues if i["kind"] == "raw_icon_unadapted"]
    assert len(ui_issues) >= 3, f"Expected >=3 low_ui_contrast hits on 3D/2D tracks, got {ui_issues}"
    assert len(icon_issues) >= 1, f"Expected raw_icon_unadapted on #3d4654 icon, got {icon_issues}"


@pytest.mark.requires_manim
def test_brand_logo_z_preservation_unified_live_beats_and_decimal_isolation():
    """Verify logo z-indices survive cine_linear_hud/ensure_logo, unified live_beats retains flow packets, and
    ar_decimal_number is isolated.
    """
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
    sc_beats.camera_focus_push = lambda **kw: push_hits.append("pushed") or {"elapsed_s": 0.1}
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


def test_recalibrated_typography_tokens_and_contrast():
    """Verify recalibrated 52pt/42pt/40pt/39pt/26pt typography tiers and dual contrast."""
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


@pytest.mark.requires_manim
def test_bar_chart_and_speedometer_bold_value_defaults():
    """Verify bar_chart_rtl signature defaults and speedometer_gauge bold numeric readout default."""
    from components import charts

    bar_params = inspect.signature(charts.bar_chart_rtl).parameters
    assert bar_params["value_weight"].default == "BOLD"
    assert bar_params["label_size"].default == tok.SIZE.body
    assert bar_params["label_weight"].default == "Regular"
    sp_default = charts.speedometer_gauge(60.0, "مؤشر", color=C.GOLD)
    sp_regular = charts.speedometer_gauge(60.0, "مؤشر", color=C.GOLD, spec=charts.GaugeSpec(value_weight="Regular"))
    default_weights = [
        str(getattr(m, "weight")).upper() for m in sp_default.readout.get_family() if getattr(m, "weight", None)
    ]
    regular_weights = [
        str(getattr(m, "weight")).upper() for m in sp_regular.readout.get_family() if getattr(m, "weight", None)
    ]
    assert default_weights and all(w == "BOLD" for w in default_weights)
    assert regular_weights and all(w == "NORMAL" for w in regular_weights)


def test_boxless_ministry_emblem_ast_headless(repo_ast_cache):
    """Verify boxless ministry emblem non-docstring AST literals headlessly."""
    repo_root = Path(__file__).resolve().parents[1]
    helpers_path = repo_root / "videos" / "iraq-digital-govt" / "chapters" / "shots01_opening.py"
    helpers_tree = repo_ast_cache.get_tree(helpers_path)
    fns = {n.name: n for n in helpers_tree.body if isinstance(n, ast.FunctionDef)}
    emblem_fn = fns["ch01_ministry_emblem"]
    doc_node = (
        emblem_fn.body[0].value
        if (
            emblem_fn.body
            and isinstance(emblem_fn.body[0], ast.Expr)
            and isinstance(emblem_fn.body[0].value, ast.Constant)
            and isinstance(emblem_fn.body[0].value.value, str)
        )
        else None
    )
    code_str_literals = [
        node.value
        for node in ast.walk(emblem_fn)
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and node is not doc_node
    ]
    joined_literals = "\n".join(code_str_literals)
    assert "وزارة الاقتصاد" in joined_literals and "الرقمي" in joined_literals
    assert "والحوكمة" not in joined_literals and "MODEG" not in joined_literals
    assert not any(
        isinstance(n, ast.Tuple)
        and len(n.elts) == 4
        and all(isinstance(e, ast.Constant) and e.value == 255 for e in n.elts)
        for n in ast.walk(emblem_fn)
    )


@pytest.mark.requires_pil
def test_ministry_emblem_traces_and_distinct_superqi_png(repo_ast_cache):
    """Verify boxless ministry emblem RGBA traces and distinct uncircled SuperQi PNG."""
    from components.tokens import safe_open_image

    repo_root = Path(__file__).resolve().parents[1]
    helpers_path = repo_root / "videos" / "iraq-digital-govt" / "chapters" / "shots01_opening.py"
    _helpers_src, helpers_tree = repo_ast_cache.get_source_and_tree(helpers_path)
    fns = {n.name: n for n in helpers_tree.body if isinstance(n, ast.FunctionDef)}
    ns: dict = {}
    exec(
        compile(
            ast.Module(body=[fns["_build_ministry_emblem_traces_image"]], type_ignores=[]), str(helpers_path), "exec"
        ),
        ns,
    )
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


@pytest.mark.requires_manim
def test_shared_layout_portrait_and_device_mockup_primitives():
    """Verify symmetric split_columns, descender-safe align_rtl_columns, bounded_scan_line, full-width-header
    layout_portrait_shot, and balanced RTLGrid.
    """
    from manim import Group, Rectangle
    from components.arabic import ar_title
    from components.cards import layout_portrait_shot, rtl_grid
    from components.layout import (
        align_rtl_columns,
        bounded_scan_line,
        clamp_scan_line_to_parent,
        divider,
        split_columns,
    )

    v1, t1, v2, t2 = (
        Rectangle(width=1.2, height=1.0),
        Rectangle(width=3.2, height=0.8),
        Rectangle(width=1.4, height=1.0),
        Rectangle(width=2.8, height=0.8),
    )
    cols_row = split_columns((v1, t1), (v2, t2), divider=divider(C.GOLD, height=2.2, orientation="v"), buff=0.45)
    assert abs(float(v1.get_x()) - float(t1.get_x())) < 1e-3 and abs(float(v2.get_x()) - float(t2.get_x())) < 1e-3
    assert abs(float(cols_row.columns[0].get_x()) + float(cols_row.columns[1].get_x())) < 1e-3
    c_specs = []
    for idx, word in enumerate(("إنجاز", "رقمي", "متكامل")):
        vis, ttl, plinth = (
            Rectangle(width=1.4, height=1.0 + idx * 0.25),
            ar_title(word, size=39, max_width=2.8),
            Rectangle(width=2.4, height=0.14),
        )
        col = Group(vis, ttl, plinth)
        col.visual, col.title_mob, col.plinth = vis, ttl, plinth
        c_specs.append(col)
    align_rtl_columns(c_specs, buff=0.40)
    for getter in (
        lambda c: float(c.visual.get_top()[1]),
        lambda c: float(c.title_mob.get_top()[1]),
        lambda c: float(c.plinth.get_bottom()[1]),
    ):
        vals = [getter(c) for c in c_specs]
        assert max(vals) - min(vals) < 1e-3
    parent = Rectangle(width=4.0, height=2.6)
    beam = bounded_scan_line(parent, pad_x=0.20, pad_y=0.18)
    assert (
        float(beam.get_left()[0]) >= float(parent.get_left()[0]) + 0.19
        and float(beam.get_right()[0]) <= float(parent.get_right()[0]) - 0.19
    )
    beam.shift([0.0, 5.0, 0.0])
    clamp_scan_line_to_parent(beam, parent, pad_x=0.20, pad_y=0.18)
    assert float(beam.get_top()[1]) <= float(parent.get_top()[1]) - 0.17
    grid = rtl_grid()
    assert (
        len(grid.column_budgets(2, buff=0.50)) == 2
        and abs(sum(grid.column_budgets(2, buff=0.50)) + 0.50 - grid.width) < 1e-2
    )
    title_52 = ar_title("التحول الرقمي في العراق", size=52, max_width=9.2)
    orig_w, portrait = float(title_52.width), Rectangle(width=3.2, height=4.8)
    tg, _sb = layout_portrait_shot(grid, portrait, title_52, Rectangle(width=4.2, height=2.4))
    assert (
        getattr(tg, "full_width_header", False) is True
        and abs(float(title_52.width) - orig_w) < 1e-3
        and float(portrait.get_top()[1]) < float(tg.get_bottom()[1])
    )
    bal = grid.split(
        Rectangle(width=4.4, height=2.0), Rectangle(width=4.4, height=2.0), balanced=True, equalize_heights=False
    )
    assert bal.safe_width_utilization >= 0.85 and isinstance(SimpleNamespace(width=bal.width).width, float)


@pytest.mark.requires_pil
def test_plates_pil_only_fallbacks_and_portrait_cache_keys(tmp_path, monkeypatch, repo_ast_cache):
    """All 5 numpy-dependent plates.py functions work when np is None and portrait/card keys hash version+params."""
    from PIL import Image
    from components import plates

    repo_root = Path(__file__).resolve().parents[1]
    src = Image.new("RGB", (160, 90), (210, 180, 140))
    img_path = tmp_path / "sample.jpg"
    src.save(img_path, format="JPEG")
    monkeypatch.setattr(plates, "np", None)
    toned = plates._apply_bt709_tonemap_shoulder(src, 1.0)
    assert toned.size == src.size and toned.mode == "RGB"
    assert toned.getpixel((80, 45))[0] < 120
    scrimmed = plates.scrim_image(src, "bottom", 0.75, 0.45)
    assert scrimmed.size == src.size and scrimmed.getpixel((80, 89))[0] < scrimmed.getpixel((80, 0))[0]
    finished = plates.finish_plate_image(src, scrims=(("top", 0.6, 0.35), ("left", 0.5, 0.3)), vignette_strength=0.5)
    assert finished.size == src.size and finished.mode == "RGB"
    glow_comp = plates.composite_radial_glow(src, (20, 10, 140, 80), (240, 180, 41), alpha=120)
    assert glow_comp.size == src.size and glow_comp.mode == "RGB"
    glow_rgba = plates.make_radial_glow_image(color=(240, 180, 41), alpha=120, size=64, blur=4)
    assert glow_rgba.size == (64, 64) and glow_rgba.mode == "RGBA" and glow_rgba.getpixel((32, 32))[3] > 0
    eng = plates.ChapterPlateEngine(
        "", real_root=tmp_path, offline=True, target_size=(160, 90), respect_manim_config=False
    )
    bleed_out = eng.render_bleed_to_cache("sample.jpg", side="right", frac=0.6)
    assert bleed_out.exists() and bleed_out.stat().st_size > 100
    rm_tree = repo_ast_cache.get_tree(repo_root / "components" / "realmedia.py")
    rm_names = repo_ast_cache.names_used(rm_tree)
    assert {"PLATE_CACHE_VER", "scaled_blur", "shadow_blur"}.issubset(rm_names)


@pytest.mark.requires_manim
def test_three_d_level_bases_solid_vault_front_clearance_and_shot_lint(repo_ast_cache):
    """plinth_3d/pedestal_3d stay level, cabinet_3d(bays=0) renders 0 bays, server_rack 3D details clear front face, and
    ShotScene lints UI contrast.
    """
    from components.three_d import cabinet_3d, pedestal_3d, plinth_3d, server_rack
    from components.sync import ShotScene

    plinth = plinth_3d(width=3.0, tilt_deg=(16, -20))
    ped = pedestal_3d(width=2.6, tilt_deg=(16, -20))
    assert getattr(plinth, "_is_3d", False) and getattr(ped, "_is_3d", False)
    # Level bases must not slant vertically across left/right extremes
    assert abs(float(plinth.get_left()[1]) - float(plinth.get_right()[1])) < 1e-3
    assert abs(float(ped.get_left()[1]) - float(ped.get_right()[1])) < 1e-3
    vault = cabinet_3d(width=1.4, height=2.0, depth=0.7, bays=0)
    assert len(vault.bays) == 0
    rack = server_rack(mode="3d", blade_count=2, width=3.0)
    assert getattr(rack, "_is_3d", False)
    blade0 = rack.blades[0]
    body_front_z = float(blade0[0].get_z()) + 0.11
    for detail in (blade0[1], blade0[2], blade0[3]):
        assert float(detail.get_z()) > body_front_z
    sync_tree = repo_ast_cache.get_tree(Path(__file__).resolve().parents[1] / "components" / "sync.py")
    assert any(
        isinstance(c, ast.Call)
        and isinstance(c.func, ast.Attribute)
        and c.func.attr == "lint_frame"
        and any(
            kw.arg == "check_ui_contrast" and isinstance(kw.value, ast.Constant) and kw.value.value is True
            for kw in c.keywords
        )
        for c in ast.walk(sync_tree)
    )
    assert hasattr(ShotScene, "tear_down")


@pytest.mark.requires_manim
def test_choreography_custom_early_fg_motion_and_focus_push_budget():
    """Custom shots attach fg_motion after animate_fn, live beats reserve focus push budget, extra_cues fire mid-shot,
    and plates drop shade_in_3d.
    """
    from manim import Rectangle
    from components.shot_helpers import (
        anchor_plate_behind_3d,
        maybe_run_extra_focus_push,
        planned_focus_push_budget,
        reveal_custom_body,
        run_live_beats,
    )

    plate = _make_dummy_plate()
    anchor_plate_behind_3d(plate)
    assert not getattr(plate, "shade_in_3d", False)
    hero = Rectangle(width=1.6, height=1.0)
    had_updaters_during_animate = []
    s_custom = StubScene(animate_mode=True, mobjects=[plate, hero], step_updaters=True)
    reveal_custom_body(
        s_custom,
        plate,
        None,
        [hero],
        animate_fn=lambda _sc, _hd: had_updaters_during_animate.append(bool(hero.updaters)),
        fg_motion=[("float", hero, {"amp": 0.03, "freq": 1.4})],
    )
    assert had_updaters_during_animate == [False] and bool(hero.updaters)
    pushes: list[str] = []
    s_focus = StubScene(animate_mode=True, mobjects=[plate, hero], step_updaters=False)
    s_focus._active_shot_focus_push = {
        "run_time": 0.65,
        "restore": True,
        "extra_cues": ("s37.sep",),
        "label": "S37Timeline",
    }
    s_focus.camera_focus_push = lambda **kw: (pushes.append(kw.get("label", "")), {"elapsed_s": 0.65})[1]
    assert planned_focus_push_budget(s_focus) >= 1.29
    # Budget 1.4s minus 1.3s focus reserve leaves 0.1s < min_beat_rt (0.25s) -> live beats skipped to protect focus push
    run_live_beats(s_focus, plate, [([hero.animate.scale(1.02)], 0.8, None)], max_budget=1.4, min_beat_rt=0.25)
    assert len(s_focus.played) == 0
    # When plate already has an active updater, run_live_beats must not append plate.animate.scale
    plate.add_updater(lambda m, dt: m)
    s_focus._active_shot_focus_push = None
    run_live_beats(s_focus, plate, [([hero.animate.scale(1.02)], 0.4, None)], max_budget=1.0, min_beat_rt=0.25)
    assert len(s_focus.played) == 1 and len(s_focus.played[0][0]) == 1
    # extra_cues fires mid-shot once per cue key
    s_focus._active_shot_focus_push = {
        "run_time": 0.65,
        "restore": True,
        "extra_cues": ("s37.sep",),
        "label": "S37Timeline",
    }
    assert maybe_run_extra_focus_push(s_focus, "s37.sep", plate) > 0.0
    assert maybe_run_extra_focus_push(s_focus, "s37.sep", plate) == 0.0
    assert pushes == ["S37Timeline:s37.sep"]


def test_webvtt_safe_margin_settings_validation_and_shipped_tracks(tmp_path, repo_ast_cache):
    """WebVTT enforces 10% safe margins (line:90%,end position:50% size:80% align:center) with check_regions opt-out."""
    from pipeline import audio_master, captions, qc_local

    assert captions.WEBVTT_CUE_SETTINGS == "line:90%,end position:50% size:80% align:center"
    cue_obj = [captions.SubtitleCue(1, "00:00:00,000", "00:00:02,000", "Safe margin test.")]
    vtt_text = captions.format_vtt(cue_obj, language="en")
    assert captions.WEBVTT_CUE_SETTINGS in vtt_text
    assert captions.validate_vtt_headers(vtt_text, expected_language="en") == []
    ar_vtt_out = tmp_path / "fallback.ar.vtt"
    audio_master.write_vtt_ar(
        [{"start": 0.0, "end": 2.0, "lines": [captions.apply_rtl_marks("اختبار الهوامش")]}], ar_vtt_out
    )
    assert captions.WEBVTT_CUE_SETTINGS in ar_vtt_out.read_text(encoding="utf-8")
    assert captions.validate_vtt_headers(ar_vtt_out.read_text(encoding="utf-8"), expected_language="ar") == []
    bad_cases = (
        ("line:85% align:center", ",end"),
        ("line:95%,end position:50% size:80% align:center", "90% bottom safe margin"),
        ("line:90%,end position:50% size:90% align:center", "80% max width"),
        ("line:90%,end position:40% size:80% align:center", "left safe margin"),
        ("line:90%,end position:60% size:80% align:center", "right safe margin"),
    )
    for bad_settings, expected_sub in bad_cases:
        bad_vtt = (
            f"WEBVTT\nKind: captions\nLanguage: en\n\n00:00:00.000 --> 00:00:02.000 {bad_settings}\nHello world.\n"
        )
        hdr_errs = captions.validate_vtt_headers(bad_vtt, expected_language="en")
        assert any(expected_sub in e for e in hdr_errs), f"Expected {expected_sub!r} in {hdr_errs}"
        assert captions.validate_vtt_headers(bad_vtt, expected_language="en", check_regions=False) == []
        p = tmp_path / "bad.vtt"
        p.write_text(bad_vtt, encoding="utf-8")
        _, probs = captions.validate_file(p, require_rtl_marks=False)
        assert any(expected_sub in msg for _, msg in probs), f"Expected {expected_sub!r} in {probs}"
        _, probs_opt = captions.validate_file(p, require_rtl_marks=False, check_regions=False)
        assert not any("safe margin" in msg for _, msg in probs_opt)
    cap_dir = Path(__file__).resolve().parents[1] / "videos" / "iraq-digital-govt" / "captions"
    for fname, lang in (("captions.ar.vtt", "ar"), ("captions.en.vtt", "en")):
        fpath = cap_dir / fname
        raw = repo_ast_cache.get_text(fpath)
        assert captions.validate_vtt_headers(raw, expected_language=lang) == []
        cues, probs = captions.validate_file(fpath, require_rtl_marks=(lang == "ar"), check_line_end=(lang == "ar"))
        assert len(cues) >= 403 and probs == []
    readability = qc_local.check_captions_readability(cap_dir.parent)
    assert readability["ok"] is True
    assert "captions.ar.vtt" in readability["files_checked"] and "captions.en.vtt" in readability["files_checked"]


@pytest.mark.requires_pil
def test_bt709_tonemap_pure_pil_matches_numpy_and_passthrough(monkeypatch):
    """Pure-PIL fallback in _apply_bt709_tonemap_shoulder matches NumPy within 1 unit and passes darks untouched."""
    from PIL import Image as pil_image
    import builtins
    from components import plates

    img = pil_image.new("RGB", (2, 1))
    img.putpixel((0, 0), (255, 200, 50))
    img.putpixel((1, 0), (40, 30, 20))
    np_out = plates._apply_bt709_tonemap_shoulder(img.copy(), 1.0)
    np_hi = np_out.getpixel((0, 0))
    np_lo = np_out.getpixel((1, 0))
    assert np_lo == (40, 30, 20)
    real_import = builtins.__import__

    def _block_numpy(name, *args, **kwargs):
        if name == "numpy":
            raise ImportError("forced pure-PIL fallback")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", _block_numpy)
    pil_out = plates._apply_bt709_tonemap_shoulder(img.copy(), 1.0)
    pil_hi = pil_out.getpixel((0, 0))
    pil_lo = pil_out.getpixel((1, 0))
    assert pil_lo == (40, 30, 20)
    assert all(abs(a - b) <= 1 for a, b in zip(pil_hi, np_hi)), f"PIL {pil_hi} vs NumPy {np_hi}"
    assert all(abs(a - b) <= 2 for a, b in zip(pil_hi, (96, 76, 19))), f"Unexpected shoulder RGB {pil_hi}"


@pytest.mark.requires_manim
def test_unshaded_3d_timelines_and_card_plinth_hud_partitioning():
    """Verify horizontal & vertical 3D timelines and card depth_3d plinth are unshaded,
    and keep _is_3d strictly on 3D geometry so flat Arabic labels remain 2D HUD."""
    from components.cards import build_card_shell
    from components.charts import timeline_nodes_rtl
    from components.tokens import filter_pure_2d_hud_targets

    h_tl = timeline_nodes_rtl(
        [("2024", "مرحلة أولى", C.TEAL), ("2025", "مرحلة ثانية", C.GOLD), ("2026", "مرحلة ثالثة", C.CORAL)],
        orientation="horizontal",
        width=9.6,
    )
    assert not getattr(h_tl, "_is_3d", False), "Outer mixed timeline VGroup must not carry _is_3d=True"
    assert getattr(h_tl.geom_3d, "_is_3d", False) is True
    for leaf in h_tl.geom_3d.get_family():
        if hasattr(leaf, "shade_in_3d"):
            assert leaf.shade_in_3d is False
    pure_2d = filter_pure_2d_hud_targets(h_tl)
    assert len(pure_2d) > 0, "Flat Arabic timeline labels must be preserved as pure 2D HUD targets"
    v_tl = timeline_nodes_rtl(
        [("2025", "إقرار الخطة", C.TEAL), ("2026", "التنفيذ الفعلي", C.GOLD)], orientation="vertical", width=6.0
    )
    assert not getattr(v_tl, "_is_3d", False)
    assert getattr(v_tl.rail, "_is_3d", False) is True
    for leaf in v_tl.rail.get_family():
        if hasattr(leaf, "shade_in_3d"):
            assert leaf.shade_in_3d is False
    shell = build_card_shell(4.0, 2.4, 0.16, C.SURFACE, 0.94, C.GOLD, depth_3d=True)
    for leaf in shell.get_family():
        if hasattr(leaf, "shade_in_3d"):
            assert leaf.shade_in_3d is False


@pytest.mark.requires_manim
def test_fg_pulse_preserves_opaque_3d_prisms_and_strokeless_shapes():
    """Verify attach_fg_pulse never turns opaque 3D prisms translucent or adds strokes to stroke-less shapes."""
    from manim import Rectangle
    from components.shot_helpers import attach_fg_pulse
    from components.three_d import block_3d

    scene = SimpleNamespace()
    prism = block_3d(width=1.4, height=0.8, depth=0.3, color=C.GOLD, fill_opacity=0.96)
    leaf_faces = [m for m in prism.get_family() if not getattr(m, "submobjects", None) and hasattr(m, "fill_opacity")]
    attach_fg_pulse(scene, prism, base_opacity=0.65, amp=0.25, freq=2.0)
    for fn in list(prism.updaters):
        fn(prism, 0.25)
    after_opacities = [float(m.fill_opacity) for m in leaf_faces]
    assert len(after_opacities) >= 6 and all(op >= 0.90 for op in after_opacities), (
        f"3D prism turned translucent: {after_opacities}"
    )
    box = Rectangle(width=1.0, height=0.6, fill_color=C.TEAL, fill_opacity=0.90, stroke_width=0)
    attach_fg_pulse(scene, box, base_opacity=0.75, amp=0.15, freq=2.0)
    for fn in list(box.updaters):
        fn(box, 0.25)
    assert float(box.get_stroke_width()) == 0.0


@pytest.mark.requires_manim
def test_cylinder_3d_radial_gauge_3d_and_tilted_server_rack_3d():
    """Verify cylinder_3d and radial_gauge_3d are directionally shaded unshaded 3D geometry,
    and server_rack(mode='3d') applies a 3D tilt."""
    from components.three_d import cylinder_3d, radial_gauge_3d, server_rack

    cyl = cylinder_3d(radius=0.35, height=0.22, color=C.GOLD, tilt_deg=(20, -14))
    assert getattr(cyl, "_is_3d", False) is True
    for leaf in cyl.get_family():
        if hasattr(leaf, "shade_in_3d"):
            assert leaf.shade_in_3d is False
    gauge = radial_gauge_3d(0.75, color=C.TEAL, center_label="75%", subtitle="تحقق")
    assert getattr(gauge.ring, "_is_3d", False) is True
    for leaf in gauge.ring.get_family():
        if hasattr(leaf, "shade_in_3d"):
            assert leaf.shade_in_3d is False
    rack = server_rack(width=3.6, accent=C.SKY_LIGHT, mode="3d")
    assert getattr(rack, "_is_3d", False) is True
    z_span = max(float(p[2]) for m in rack.get_family() for p in getattr(m, "points", []) if len(p) == 3) - min(
        float(p[2]) for m in rack.get_family() for p in getattr(m, "points", []) if len(p) == 3
    )
    assert z_span > 0.05, "Tilted 3D server rack must have non-zero Z extent"


@pytest.mark.requires_manim
def test_frame_linter_tracks_all_3d_primitive_obstacles():
    """Verify is_obstacle_shape tracks all 7 THREE_D_PRIMITIVE_TYPES."""
    from manim import Cube, Cylinder, Line3D, Prism, Sphere, Surface, Torus
    from components.sync import is_obstacle_shape

    primitives = [
        Prism(dimensions=[0.5, 0.5, 0.5]),
        Cube(side_length=0.5),
        Sphere(radius=0.3, resolution=(4, 4)),
        Cylinder(radius=0.2, height=0.4, resolution=(1, 6)),
        Torus(major_radius=0.3, minor_radius=0.1, resolution=(4, 4)),
        Surface(lambda u, v: [u, v, 0.0], u_range=[0, 1], v_range=[0, 1], resolution=(2, 2)),
        Line3D(start=[0, 0, 0], end=[1, 0, 0]),
    ]
    for mob in primitives:
        assert is_obstacle_shape(mob) is True, f"{type(mob).__name__} must be tracked as a 3D obstacle"


@pytest.mark.requires_manim
def test_font_tracking_helper_updates_child_gauge_readout_and_public_decimal_number(repo_ast_cache):
    """Verify scale_with_font_tracking updates child text _effective_font_size in pct_num readouts
    and ar_decimal_number uses public DecimalNumber with bounded lru_cache(maxsize=256)."""
    from components.badges import pct_num
    from components.sync import effective_font_size_for_mobject
    from components.tokens import scale_with_font_tracking

    num = pct_num("94%", size=54, color=C.GOLD_LIGHT)
    before_pt = effective_font_size_for_mobject(num)
    scale_with_font_tracking(num, 0.5)
    after_pt = effective_font_size_for_mobject(num)
    assert after_pt < before_pt and abs(after_pt - before_pt * 0.5) < 1.5
    dec = arabic.ar_decimal_number(42.5, num_decimal_places=1, size=48, color=C.CREAM)
    assert dec.get_value() == 42.5
    assert not hasattr(arabic, "_KufiDecimalNumber")
    assert "_string_to_mob" not in repo_ast_cache.names_used(
        repo_ast_cache.get_tree(REPO_ROOT / "components" / "arabic.py")
    )
    assert arabic._kufi_decimal_glyph_template.cache_info().maxsize == 256


def test_declarative_rehook_registration_and_per_shot_extra_focus_scoping(monkeypatch, repo_ast_cache):
    """dispatch_retention_beats registers 4th-element visual configs (skipping 'custom'),
    and ChapterDriver scopes _fired_extra_focus_cues per shot."""
    repo_root = Path(__file__).resolve().parents[1]
    sync_mod, _stubs = load_component_with_stub_manim(monkeypatch, "sync")
    scene = sync_mod.SyncedChapterScene()
    scene.cue_times = {"s01.loop": 1.0, "s05.hook": 4.2}
    scene._sfx_events = []
    scene.RETENTION_BEATS = (
        ("s01.loop", "opening loop", "open_loop", "custom"),
        ("s05.hook", "mid hook", "rehook_pattern_interrupt", {"text": "أين الميزانية؟", "accent": "#E8B931"}),
    )
    scene.dispatch_retention_beats()
    pending = {spec["cue_key"]: spec for spec in getattr(scene, "_pending_visual_rehooks", ())}
    assert "s01.loop" not in pending
    assert "s05.hook" in pending
    assert pending["s05.hook"]["text"] == "أين الميزانية؟"
    # Per-shot _fired_extra_focus_cues reset check on sync.py AST
    sync_tree = repo_ast_cache.get_tree(repo_root / "components" / "sync.py")
    assert any(
        isinstance(n, ast.Assign)
        and any(isinstance(t, ast.Attribute) and t.attr == "_fired_extra_focus_cues" for t in n.targets)
        and isinstance(n.value, ast.Call)
        and isinstance(n.value.func, ast.Name)
        and n.value.func.id == "set"
        for n in ast.walk(sync_tree)
    )


def test_shot_helpers_rehook_plate_mob_contract_reveal_modes_and_grid_kw(repo_ast_cache):
    """Verify play_rehook_beat requires plate_mob, all 4 reveal bodies call complete_revealed_cue,
    and cine() accepts grid= directly without _hdr_kw."""
    repo_root = Path(__file__).resolve().parents[1]
    sh_tree = repo_ast_cache.get_tree(repo_root / "components" / "shot_helpers.py")
    fn_map = {n.name: n for n in sh_tree.body if isinstance(n, ast.FunctionDef)}
    assert "_hdr_kw" not in fn_map, "_hdr_kw helper must be deleted"
    assert "play_rehook_beat" in fn_map
    pr_fn = fn_map["play_rehook_beat"]
    pr_args = pr_fn.args
    kwonly_names = [a.arg for a in pr_args.kwonlyargs]
    assert "plate_mob" in kwonly_names
    pm_idx = kwonly_names.index("plate_mob")
    assert pr_args.kw_defaults[pm_idx] is None, "plate_mob must be a required keyword-only argument"
    assert any(
        isinstance(n, ast.If)
        and isinstance(n.test, ast.Compare)
        and isinstance(n.test.left, ast.Name)
        and n.test.left.id == "plate_mob"
        and any(isinstance(s, ast.Raise) for s in n.body)
        for n in ast.walk(pr_fn)
    )
    for fn_name in ("_reveal_show_body", "_reveal_cued_body", "reveal_graph_body", "_reveal_linear_body"):
        assert fn_name in fn_map, f"Missing reveal body {fn_name}"
        assert "complete_revealed_cue" in repo_ast_cache.call_names(fn_map[fn_name]), (
            f"{fn_name} must call complete_revealed_cue"
        )
    cine_kwonly = [a.arg for a in fn_map["cine"].args.kwonlyargs]
    assert "grid" in cine_kwonly
    assert {"_fire_pending_visual_rehooks", "_normalize_cue_candidates"}.issubset(fn_map)


def test_rehook_overlay_boundary_and_show_body_prewait(repo_ast_cache):
    """Overlay cue keys (rehook.*/cta.*/pending) are never shot boundaries, and _reveal_show_body fires pre-wait
    rehooks.
    """
    from components.cues import next_shot_boundary

    sh_tree = repo_ast_cache.get_tree(REPO_ROOT / "components" / "shot_helpers.py")
    fn_map = {n.name: n for n in sh_tree.body if isinstance(n, ast.FunctionDef)}
    sc = SimpleNamespace(
        now=47.2,
        ch_end=95.0,
        cue_times={"S13:شهاداتها": 47.17, "rehook.ch02_zero_cash": 50.03, "S13:beat1": 55.04, "S15:الهدف": 60.25},
        _pending_visual_rehooks=[{"cue_key": "custom_overlay", "t": 51.0}],
    )
    assert next_shot_boundary(sc, {"S13:شهاداتها"}, shot_id="S13") == 60.25
    sc_end = SimpleNamespace(
        now=85.0,
        ch_end=91.0,
        cue_times={"s76.last": 84.0, "rehook.ch09_practical_wall": 87.9, "cta.midroll_subscribe": 89.0},
        _pending_visual_rehooks=[],
    )
    assert next_shot_boundary(sc_end, {"s76.last"}, shot_prefixes=("s76.",)) == 91.0
    assert "_fire_pending_visual_rehooks" in repo_ast_cache.call_names(fn_map["_reveal_show_body"])
    assert "anchor_plate_behind_3d" in repo_ast_cache.call_names(fn_map["_cine_engine"])
    assert "_build_step_reveal_anim" in fn_map
    for name in ("_play_cine_step", "_reveal_cued_group", "_reveal_linear_body"):
        assert "_build_step_reveal_anim" in repo_ast_cache.call_names(fn_map[name])
        assert not any(isinstance(n, ast.ClassDef) for n in ast.walk(fn_map[name]))


def test_bidi_hyphens_ampersands_plates_mask_tonemap_and_cache_bounds(monkeypatch, repo_ast_cache):
    """Verify BiDi hyphens/ampersands, rounded_mask inclusive bounds, fast PIL tone-map, bounded portrait cache, and
    APCA 45.
    """
    from components import plates, realmedia
    from components.arabic import LRI, PDI

    assert (
        auto_isolate_bidi("منصة e-government و 3D-Secure", allow_latin=True)
        == f"منصة {LRI}e-government{PDI} و {LRI}3D-Secure{PDI}"
    )
    assert (
        auto_isolate_bidi("شركة S&P ومكتب Ernst & Young", allow_latin=True)
        == f"شركة {LRI}S&P{PDI} ومكتب {LRI}Ernst\u00a0&\u00a0Young{PDI}"
    )
    assert realmedia._load_portrait_registry_cached.cache_info().maxsize == 32
    assert "string_to_mob_map" not in repo_ast_cache.names_used(
        repo_ast_cache.get_tree(REPO_ROOT / "components" / "arabic.py")
    )
    assert "APCA_NON_TEXT_MIN_LC" in repo_ast_cache.names_used(
        repo_ast_cache.get_tree(REPO_ROOT / "components" / "sync.py")
    )
    assert "_lint_flat_3d_shading" in {
        n.name
        for n in ast.walk(repo_ast_cache.get_tree(REPO_ROOT / "components" / "sync.py"))
        if isinstance(n, ast.FunctionDef)
    }
    icons_tree = repo_ast_cache.get_tree(REPO_ROOT / "components" / "icons.py")
    lbi = next(n for n in icons_tree.body if isinstance(n, ast.FunctionDef) and n.name == "load_brand_icon")
    assert not any(isinstance(kw, ast.keyword) and kw.arg == "max_height" for kw in ast.walk(lbi))
    if plates.Image is not None:
        m = plates.rounded_mask(64, 48, 12)
        assert m.getpixel((0, 0)) == 0 and m.getpixel((63, 47)) == 0 and m.getpixel((32, 47)) == 255
        assert m.getpixel((4, 4)) == m.getpixel((59, 43))
        monkeypatch.setattr(plates, "np", None)
        out = plates._apply_bt709_tonemap_shoulder(plates.Image.new("RGB", (64, 64), (240, 190, 48)), 1.0)
        assert all(abs(a - b) <= 2 for a, b in zip(out.getpixel((0, 0)), (96, 76, 19)))


# ---------------------------------------------------------------------------
# Local Component-Only Fixtures & Headless Stub Helpers
# ---------------------------------------------------------------------------


@pytest.fixture
def patch_reveal_text_stubs(monkeypatch):
    """Patch `write_rtl` and `pop_in` on `components.layout` and `components.arabic`, returning recorded events."""

    def _patch(*, include_duration: bool = False):
        from components import arabic as ar_mod
        from components import layout as layout_mod

        events: list[tuple] = []

        def _fake_write_rtl(mob, run_time=0.9, word_timestamps=None, total_duration=None, **_kw):
            dur = float(total_duration if total_duration is not None else run_time)
            if include_duration:
                events.append(("write_rtl", word_timestamps, dur))
                return ("WRITE", mob)
            events.append(("write_rtl", word_timestamps))
            return ("WRITE", mob, dur)

        def _fake_pop_in(mob, run_time=0.35, **_kw):
            if include_duration:
                events.append(("pop_in", None, float(run_time)))
                return ("POP", mob)
            events.append(("pop_in", None))
            return ("POP", mob, run_time)

        for mod in (layout_mod, ar_mod):
            monkeypatch.setattr(mod, "write_rtl", _fake_write_rtl)
            monkeypatch.setattr(mod, "pop_in", _fake_pop_in)
        return events

    return _patch


class FakeMotionController:
    """Lightweight ShotMotionController stub for headless scene/dissolve tests."""

    def __init__(self, *, on_clear_scope=None, suspended=(), events: list | None = None):
        self._on_clear_scope = on_clear_scope
        self._suspended = list(suspended)
        self._events = events
        self.cleared_scopes: list[tuple] = []

    def suspended_targets(self, mobs=(), *_a, **_kw):
        from contextlib import contextmanager

        mobs_list = list(mobs)

        @contextmanager
        def _cm():
            if self._events is not None:
                self._events.append(("enter", len(mobs_list)))
            try:
                yield self._suspended
            finally:
                if self._events is not None:
                    self._events.append(("exit", len(mobs_list)))

        return _cm()

    def clear_scope(self, scope_id=None, *extra_mobs):
        if self._events is not None:
            self._events.append("ctrl.clear_scope")
        if callable(self._on_clear_scope):
            self._on_clear_scope(scope_id, *extra_mobs)
        self.cleared_scopes.append((scope_id, len(extra_mobs)))
        for m in extra_mobs:
            if m is not None and not getattr(m, "_is_brand_logo", False) and getattr(m, "updaters", None):
                m.clear_updaters()


class FakeImageMobject:
    """Minimal ImageMobject opacity double (has pixel_array/set_opacity without VMobject fill/stroke methods)."""

    def __init__(self, opacity: float = 1.0):
        self.opacity = float(opacity)
        self.pixel_array = [255, 255, 255, int(round(255 * self.opacity))]
        self.submobjects: list = []

    def get_family(self):
        return [self]

    def set_opacity(self, alpha: float):
        self.opacity = float(alpha)
        self.pixel_array = [255, 255, 255, int(round(255 * self.opacity))]
        return self


def build_camera_focus_harness(monkeypatch):
    """Build a SyncedChapterScene harness and mobject factory for camera focus push tests."""
    sync_mod, stubs = load_component_with_stub_manim(monkeypatch, "sync")

    class _HarnessScene(sync_mod.SyncedChapterScene):
        def __init__(self):
            super().__init__()
            self._harness_time, self.played, self.move_calls, self.orient_calls = 0.0, [], [], []

        time = property(lambda self: self._harness_time, lambda self, val: setattr(self, "_harness_time", float(val)))

        def play(self, *anims, **kw):
            rt = float(kw.get("run_time", 0.0))
            for a in anims:
                if hasattr(a, "apply"):
                    a.apply()
                elif hasattr(a, "mobject") and hasattr(a, "target_mobject"):
                    a.mobject.become(a.target_mobject)
            self.time += rt
            self.played.append((list(anims), rt))

        def move_camera(self, **kw):
            self.time += float(kw.get("run_time", 0.0))
            self.move_calls.append(dict(kw))

        def set_camera_orientation(self, **kw):
            self.orient_calls.append(dict(kw))

    def _make_mob(w, h, center=(0.0, 0.0, 0.0), z_index=0, kind="rect"):
        if stubs is not None:
            cls = {"prism": stubs.Prism, "text": stubs.Text, "image": stubs.Image}.get(kind, stubs.Mob)
            m = (
                cls("عنوان تجريبي", width=w, height=h, center=center, z_index=z_index)
                if kind == "text"
                else cls(width=w, height=h, center=center, z_index=z_index)
            )
            if kind == "prism":
                m._is_3d = True
            return m
        import numpy as np
        from manim import ImageMobject, Prism, Rectangle, Text

        if kind == "prism":
            m = Prism(dimensions=[w, h, 1.0]).move_to(center)
            m._is_3d = True
        elif kind == "text":
            m = Text("Test", font_size=38).move_to(center)
            m.source_text = "عنوان تجريبي"
        elif kind == "image":
            m = (
                ImageMobject(np.zeros((16, 16, 3), dtype=np.uint8))
                .stretch_to_fit_width(w)
                .stretch_to_fit_height(h)
                .move_to(center)
            )
        else:
            m = Rectangle(width=w, height=h).move_to(center)
        return m.set_z_index(z_index)

    return sync_mod, _HarnessScene, _make_mob


def make_headless_frame_linter(mobjects, bg_color: str | None = None):
    """Build a headless FrameLinter instance over the provided mobjects."""
    from components.sync import FrameLinter

    class _HeadlessLinter(FrameLinter):
        def __init__(self, mobs, bg):
            self.mobjects, self.camera = list(mobs), types.SimpleNamespace(background_color=bg)
            self._layout_violations, self._current_shot_name = [], "test_apca"

        now = property(lambda self: 0.0)

        def _ensure_sync_state(self):
            if not hasattr(self, "_layout_violations"):
                self._layout_violations = []

    return _HeadlessLinter(mobjects, C.BG if bg_color is None else bg_color)


@pytest.fixture
def framelinter_helpers(repo_ast_cache):
    """Extract FrameLinter contrast/background helpers from components/sync.py without importing Manim."""
    from components.tokens import (
        APCA_LC_BODY,
        APCA_LC_LARGE,
        WCAG_AA_LARGE,
        WCAG_AA_NORMAL,
        WCAG_AAA_LARGE,
        WCAG_AAA_NORMAL,
        alpha_composite_hex,
        apca_contrast,
        contrast_ratio,
        wcag_ok,
    )

    sync_tree = repo_ast_cache.get_tree(Path(REPO_ROOT) / "components" / "sync.py")
    top_fns = {n.name: n for n in sync_tree.body if isinstance(n, ast.FunctionDef)}
    fl_cls = next(n for n in sync_tree.body if isinstance(n, ast.ClassDef) and n.name == "FrameLinter")
    fl_methods = {n.name: n for n in fl_cls.body if isinstance(n, ast.FunctionDef)}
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
    body = [
        top_fns["_precompute_shape_cache"],
        top_fns["_effective_bg_from_cache"],
        fl_methods["_extract_ui_element_colors"],
        fl_methods["_lint_text_contrast"],
        fl_methods["_lint_non_text_ui_contrast"],
    ]
    exec(compile(ast.Module(body=body, type_ignores=[]), "<sync_framelinter>", "exec"), ns)
    return ns


def test_arabic_all_exports_and_sync_docstring(repo_ast_cache):
    """Verify components.arabic.__all__ exports without requiring manim/numpy and sync docstring cites |Lc| >= 45."""
    import components.arabic as arabic_mod

    lazy_manim_exports = {"WriteRTL", "PopIn"}
    assert "FONT" not in arabic_mod.__all__
    assert lazy_manim_exports.issubset(arabic_mod.__all__)
    assert callable(getattr(arabic_mod, "__getattr__", None))
    for sym in arabic_mod.__all__:
        if sym not in lazy_manim_exports:
            assert hasattr(arabic_mod, sym), f"Undefined symbol {sym!r} in components.arabic.__all__"

    sync_tree = repo_ast_cache.get_tree(Path(__file__).resolve().parents[1] / "components" / "sync.py")
    linter_cls = next(n for n in sync_tree.body if isinstance(n, ast.ClassDef) and n.name == "FrameLinter")
    method_node = next(
        n for n in linter_cls.body if isinstance(n, ast.FunctionDef) and n.name == "_lint_non_text_ui_contrast"
    )
    doc = ast.get_docstring(method_node) or ""
    assert "|Lc| >= 45" in doc and "|Lc| >= 20" not in doc


@pytest.mark.requires_manim
def test_arabic_lazy_exports_and_decimal_color_persistence():
    """Verify lazy Manim exports in components.arabic.__all__ resolve and ar_decimal_number persists color on set_value.
    """
    import components.arabic as arabic_mod
    from components.tokens import C

    for sym in arabic_mod.__all__:
        assert hasattr(arabic_mod, sym), f"Undefined symbol {sym!r} in components.arabic.__all__"

    dec = arabic_mod.ar_decimal_number(12, num_decimal_places=0, unit="%", color=C.GOLD)
    dec.set_color(C.TEAL)
    dec.set_value(42)
    expected_hex = str(dec.color).upper()
    for sub in dec.submobjects:
        assert str(sub.get_color()).upper() == expected_hex
    assert getattr(dec, "unit_sign", None) is not None
    assert str(dec.unit_sign.get_color()).upper() == expected_hex


@pytest.mark.requires_manim
def test_bounded_scan_line_instance_bounds_split_columns_and_flush_top_portrait():
    """Verify instance-bound get_visible_bounds clamping, symmetric 80%-width split_columns rail stripping, and
    flush-top portrait grid.
    """
    from manim import Rectangle, VGroup
    from components.arabic import ar_title
    from components.cards import layout_portrait_shot, rtl_grid
    from components.layout import (
        SAFE_CONTENT_WIDTH,
        bounded_scan_line,
        clamp_scan_line_to_parent,
        divider,
        rtl_rail_column,
        split_columns,
    )
    from components.tokens import C

    # 1. Instance-bound get_visible_bounds() (as set by components/realmedia.py:card())
    outer = Rectangle(width=6.0, height=4.0)
    outer.get_visible_bounds = lambda: (-2.0, 2.0, -1.2, 1.2)
    beam = bounded_scan_line(outer, pad_x=0.20, pad_y=0.15)
    assert beam.get_left()[0] >= -2.0 + 0.19
    assert beam.get_right()[0] <= 2.0 - 0.19
    assert abs(float(beam.width) - 3.60) < 0.05
    clamp_scan_line_to_parent(beam, outer, pad_x=0.25, pad_y=0.15)
    assert abs(float(beam.width) - 3.50) < 0.05

    # 2. split_columns enforces 80% safe width, symmetry, and strips redundant inner left-column rail
    r_col = rtl_rail_column(Rectangle(width=5.4, height=2.0), C.GOLD)
    l_col = rtl_rail_column(Rectangle(width=5.4, height=2.0), C.TEAL)
    assert l_col.rail is not None
    vdiv = divider(color=C.GOLD, height=2.4, orientation="v")
    row = split_columns(r_col, l_col, buff=0.45, divider=vdiv, symmetric=True)
    assert float(row.width) <= SAFE_CONTENT_WIDTH + 1e-2
    assert l_col.rail is None, "Redundant left-column rail beside center divider must be stripped"
    assert abs(float(r_col.get_center()[0]) + float(l_col.get_center()[0])) < 0.05

    # 3. Portrait grid column-header mode pins portrait flush-top on the right
    grid = rtl_grid()
    portrait = Rectangle(width=3.2, height=4.2)
    title = ar_title("عنوان اختباري", size=44, max_width=6.0)
    body = VGroup(Rectangle(width=4.0, height=1.2))
    layout_portrait_shot(grid, portrait, title, body, full_width_header=False)
    assert abs(float(portrait.get_top()[1]) - float(grid.safe_y_top)) < 0.05
    assert abs(float(portrait.get_right()[0]) - float(grid.safe_x)) < 0.05


@pytest.mark.requires_manim
def test_progressive_fg_motion_guard_and_custom_post_reveal_once():
    """Verify progressive float attaches on first cue when fg_motion=None, skips when explicit, and custom fg_motion
    runs once post-reveal.
    """
    from manim import Circle, Line
    from components.shot_helpers import complete_revealed_cue, reveal_custom_body, attach_fg_flow_packets

    plate = _make_dummy_plate()
    orb_default, orb_explicit = Circle(radius=0.5), Circle(radius=0.5)
    sc_prog = StubScene(animate_mode=True, mobjects=[plate, orb_default, orb_explicit])
    attached: set[int] = set()
    complete_revealed_cue(sc_prog, "c1", [orb_default], plate, fg_motion=None, attached_ids=attached)
    assert id(orb_default) in attached and len(orb_default.updaters) == 1
    attached_exp: set[int] = set()
    complete_revealed_cue(
        sc_prog, "c2", [orb_explicit], plate, fg_motion=[("float", orb_explicit)], attached_ids=attached_exp
    )
    assert not attached_exp and len(orb_explicit.updaters) == 0

    rail = Line([-1.0, 0.0, 0.0], [1.0, 0.0, 0.0])
    events: list[str] = []
    added_groups: list[object] = []
    sc_custom = StubScene(animate_mode=True, mobjects=[plate, rail])

    def _fg_cb(sc):
        events.append("fg_motion")
        pkts = attach_fg_flow_packets(sc, rail, count=2, radius=0.05, speed=0.6)
        sc.add(pkts)
        added_groups.append(pkts)
        return pkts

    reveal_custom_body(
        sc_custom, plate, None, [rail], animate_fn=lambda _s, _h: events.append("animate_fn"), fg_motion=_fg_cb
    )
    assert events == ["animate_fn", "fg_motion"]
    assert len(added_groups) == 1 and sc_custom.mobjects.count(added_groups[0]) == 1


@pytest.mark.requires_manim
def test_cine_show_mode_live_beats_budget_drift_and_no_double_hold():
    """Verify cine(mode='show', live_beats=...) and show_shot clamp beat durations, keep plate drift, and omit redundant
    0.85s tail hold.
    """
    from manim import Circle
    from components.shot_helpers import cine, show_shot

    plate, orb = _make_dummy_plate(), Circle(radius=0.5)
    sc = StubScene(animate_mode=True, mobjects=[plate, orb], cue_times={"s01.a": 0.1, "s02.b": 1.0}, now=0.0)
    cine(
        sc,
        plate,
        None,
        [("s01.a", orb, "pop")],
        mode="show",
        shot_id="S01",
        fg_motion=[("float", orb)],
        live_beats=lambda: [([orb.animate.scale(1.08)], 1.2, None), ([orb.animate.scale(0.95)], 1.2, None)],
        live_beats_max_budget=0.8,
        live_beats_min_rt=0.25,
    )
    beat_plays = [(anims, kw) for anims, kw in sc.played if len(anims) >= 2 and kw.get("run_time", 0) > 0]
    assert beat_plays, "Expected live_beats plays with plate drift animation"
    assert sum(kw["run_time"] for _, kw in sc.played[-2:]) <= 0.81
    assert not any(abs(kw.get("run_time", 0.0) - 0.85) < 1e-6 for _, kw in sc.played)

    plate2, orb2 = _make_dummy_plate(), Circle(radius=0.5)
    sc2 = StubScene(animate_mode=True, mobjects=[plate2, orb2], cue_times={"s03.a": 0.1}, now=0.0)
    show_shot(
        sc2,
        "S03",
        plate2,
        None,
        [("s03.a", orb2, "pop")],
        fg_motion=[("float", orb2)],
        live_beats=lambda: [([orb2.animate.scale(1.05)], 0.6, None)],
        live_beats_max_budget=0.5,
        live_beats_min_rt=0.25,
    )
    assert any(abs(kw.get("run_time", 0.0) - 0.5) < 1e-6 and len(anims) >= 2 for anims, kw in sc2.played)
    assert not any(abs(kw.get("run_time", 0.0) - 0.85) < 1e-6 for _, kw in sc2.played)


def test_fg_motion_guards_and_show_live_beats_headless(repo_ast_cache):
    """Headless runtime check of progressive guard, single post-reveal custom fg_motion, and show-mode live_beats
    hold=0.
    """
    from contextlib import nullcontext
    from dataclasses import dataclass

    sh_tree = repo_ast_cache.get_tree(REPO_ROOT / "components" / "shot_helpers.py")
    fn_map = {n.name: n for n in sh_tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    calls, holds, beats_ran = [], [], []
    ns = {
        "dataclass": dataclass,
        "C": SimpleNamespace(BG="#000"),
        "HEADLINE_MAX_WIDTH": 10.0,
        "Group": lambda *a: list(a),
        "discover_default_fg_motion_targets": lambda sc, mobs, **kw: list(mobs),
        "attach_fg_float": lambda sc, t, **kw: calls.append(("float", t)),
        "_fire_pending_visual_rehooks": lambda *a, **kw: None,
        "maybe_run_extra_focus_push": lambda *a, **kw: 0.0,
        "scene_now": lambda s: 0.0,
        "_place_opening_headline": lambda h: h,
        "_keep_plate_drifting": lambda p: nullcontext(),
        "next_shot_boundary": lambda *a, **kw: None,
        "store_shot": lambda *a: None,
        "anchor_plate_behind_3d": lambda p: None,
        "header": lambda: "logo",
        "ensure_logo": lambda s: None,
        "lock_2d_hud": lambda *a, **kw: None,
        "_bounded_kinetic_hold": lambda sc, p, dur, **kw: holds.append(dur),
        "_attach_fg_motion_or_default": lambda sc, fg, cands, **kw: (
            calls.append(("attach", fg)),
            fg(sc) if callable(fg) else [],
        )[1],
        "_reveal_show_body": lambda *a, **kw: (["m1"], set(), [], None),
        "run_live_beats": lambda sc, p, b, **kw: beats_ran.append((b(), kw)),
        "_run_budgeted_micro_beats": lambda *a, **kw: None,
    }
    for name in (
        "CineSpec",
        "_attach_progressive_fg_motion",
        "complete_revealed_cue",
        "reveal_custom_body",
        "_cine_engine",
        "show_shot",
        "cine",
    ):
        exec(compile(ast.Module(body=[fn_map[name]], type_ignores=[]), "<shot_helpers>", "exec"), ns)
    sc = SimpleNamespace(animate_mode=True, camera=SimpleNamespace(background_color=None), _shot_rehook_badges=[])
    attached: set[int] = set()
    ns["complete_revealed_cue"](sc, "c1", ["orb"], "plate", fg_motion=None, attached_ids=attached)
    assert id("orb") in attached and ("float", "orb") in calls
    calls.clear()
    ns["complete_revealed_cue"](sc, "c2", ["orb"], "plate", fg_motion=[("float", "orb")], attached_ids=set())
    assert calls == []
    order = []
    ns["reveal_custom_body"](
        sc,
        "plate",
        None,
        ["rail"],
        animate_fn=lambda _s, _h: order.append("anim"),
        fg_motion=lambda _s: order.append("fg"),
    )
    assert order == ["anim", "fg"]
    holds.clear()
    ns["show_shot"](sc, "S09", "plate", None, [], live_beats=lambda: [("b1", 0.5, None)], live_beats_max_budget=0.4)
    ns["cine"](sc, "plate", None, [], mode="show", shot_id="S10", live_beats=lambda: [("b2", 0.5, None)])
    ns["show_shot"](sc, "S11", "plate", None, [])
    assert holds == [0.0, 0.0, 0.85] and len(beats_ran) == 2 and beats_ran[0][1]["max_budget"] == 0.4


def test_shot_owned_rehook_classification_and_s87_s90_plate_ownership(repo_ast_cache):
    """Shot-owned cues stay non-overlay in is_overlay_cue_key/next_shot_boundary and never misfire on prior plates."""
    from components.cues import is_overlay_cue_key, next_shot_boundary

    sh_tree = repo_ast_cache.get_tree(REPO_ROOT / "components" / "shot_helpers.py")
    fn_map = {n.name: n for n in sh_tree.body if isinstance(n, ast.FunctionDef)}
    fired_log: list[tuple] = []
    ns: dict[str, object] = {
        "re": re,
        "GOLD": "GOLD",
        "OVERLAY_CUE_PREFIXES": ("rehook.", "cta."),
        "_SHOT_OWNER_KEY_RE": re.compile(r"^([sS]\d+[a-z]?)[.:].+"),
        "_SHOT_OWNER_NAME_RE": re.compile(r"^([sS]\d+[a-z]?)(?:[^a-z]|$)"),
        "chapter_end_time": lambda s: getattr(s, "ch_end", None),
        "scene_now": lambda s: float(getattr(s, "now", 0.0)),
        "is_overlay_cue_key": is_overlay_cue_key,
        "next_shot_boundary": next_shot_boundary,
        "play_rehook_beat": lambda sc, ck, txt, *, plate_mob=None, **_kw: (
            fired_log.append((ck, plate_mob)),
            f"b:{ck}",
        )[1],
        "_attach_progressive_fg_motion": lambda *a, **kw: None,
        "maybe_run_extra_focus_push": lambda *a, **kw: 0.0,
        "_run_in_shot_camera_focus_push": lambda *a, **kw: 0.0,
        "kinetic_hold": lambda *a, **kw: None,
    }
    for name in (
        "_scene_consumed_cues",
        "_extract_cue_shot_owner",
        "_active_shot_owner",
        "_normalize_cue_candidates",
        "_fire_pending_visual_rehooks",
        "complete_revealed_cue",
        "_bounded_kinetic_hold",
    ):
        exec(compile(ast.Module(body=[fn_map[name]], type_ignores=[]), "<shot_helpers>", "exec"), ns)
    sc = SimpleNamespace(
        animate_mode=True,
        now=37.5,
        ch_end=90.0,
        _current_shot_name="S87SensitiveTransfer",
        cue_times={
            "s87.sensitive": 37.5,
            "s90.unified_app": 40.586,
            "s92b.framework": 55.0,
            "rehook.mid": 39.0,
            "custom_overlay": 39.5,
        },
        _pending_visual_rehooks=[
            {"cue_key": "s90.unified_app", "t": 40.586, "text": "تطبيق"},
            {"cue_key": "custom_overlay", "t": 39.5, "text": "x"},
        ],
        _fired_visual_rehooks=set(),
        _consumed_cues={"s87.sensitive"},
        _shot_rehook_badges=[],
    )
    assert ns["is_overlay_cue_key"](sc, "s90.unified_app") is False
    assert ns["is_overlay_cue_key"](sc, "S24:beat2") is False
    assert ns["is_overlay_cue_key"](sc, ("S24", "beat2")) is False
    assert (
        ns["is_overlay_cue_key"](sc, "rehook.mid") is True and ns["is_overlay_cue_key"](sc, "custom_overlay") is True
    )
    bound = ns["next_shot_boundary"](sc, {"s87.sensitive"}, shot_prefixes=("s87.",))
    assert abs(bound - 40.586) < 1e-6
    ns["_bounded_kinetic_hold"](sc, "S87_plate", 0.85, next_shot_end=bound)
    assert "s90.unified_app" not in sc._fired_visual_rehooks and ("custom_overlay", "S87_plate") in fired_log
    sc._current_shot_name, sc.now = "S90OneRoofOneApp", 40.586
    ns["complete_revealed_cue"](sc, "s90.unified_app", ["m"], "S90_plate", consumed=sc._consumed_cues)
    assert ("s90.unified_app", "S90_plate") in fired_log


def test_live_beats_chains_micro_beats_overlay_budget_and_deferred_transition_sfx(repo_ast_cache):
    """S24->S28 simulation: consumed_cues sync, overlay budget, micro-beat chaining, extra_cues push, and
    crossfade-locked transition SFX.
    """
    from contextlib import nullcontext
    from dataclasses import dataclass

    fn_map = {
        n.name: n
        for n in repo_ast_cache.get_tree(REPO_ROOT / "components" / "shot_helpers.py").body
        if isinstance(n, (ast.FunctionDef, ast.ClassDef))
    }
    events, sfx_log, noop = [], [], (lambda *a, **kw: None)
    ns: dict[str, object] = {
        "dataclass": dataclass,
        "re": re,
        "C": SimpleNamespace(BG="#000"),
        "GOLD": "GOLD",
        "HEADLINE_MAX_WIDTH": 10.0,
        "Group": lambda *a: list(a),
        "OVERLAY_CUE_PREFIXES": ("rehook.", "cta."),
        "_SHOT_OWNER_KEY_RE": re.compile(r"^([sS]\d+[a-z]?)[.:].+"),
        "_SHOT_OWNER_NAME_RE": re.compile(r"^([sS]\d+[a-z]?)(?:[^a-z]|$)"),
        "chapter_end_time": lambda s: s.ch_end,
        "scene_now": lambda s: float(s.now),
        "_keep_plate_drifting": lambda p: nullcontext(),
        "play_rehook_beat": lambda sc, ck, txt, *, plate_mob=None, **_kw: (
            events.append(("rehook", ck, round(sc.now, 3))),
            f"b:{ck}",
        )[1],
        "_kinetic_wait_until": lambda sc, p, t, cue_key=None: setattr(sc, "now", max(sc.now, float(t))),
        "_preroll_wait_on_prev_plate": lambda sc, p, ft, lr, cue_key=None: (
            setattr(sc, "now", max(sc.now, float(ft))) if ft else None
        ),
        "crossfade_plate": lambda sc, p, run_time=0.7: events.append(("crossfade", p, round(sc.now, 3))),
        "_reveal_headline_cued": lambda sc, p, h, ck, **kw: setattr(sc, "now", sc.now + 0.2),
        "_play_cine_step": lambda sc, m, k, cue_key=None, plate_mob=None: setattr(sc, "now", sc.now + 0.2),
        "_play_fg_micro_beat": lambda sc, cands, p, idx, max_budget=None, min_budget=0.18: (
            events.append(("mb", idx)),
            setattr(sc, "now", sc.now + 0.2),
            True,
        )[2],
        "_attach_progressive_fg_motion": noop,
        "_attach_fg_motion_or_default": lambda *a, **kw: [],
        "anchor_plate_behind_3d": noop,
        "header": lambda: "logo",
        "ensure_logo": noop,
        "place_headline": noop,
        "lock_2d_hud": noop,
        "store_shot": noop,
        "kinetic_hold": lambda sc, p, d: setattr(sc, "now", sc.now + d),
        "_extract_animation_targets": lambda a: [],
        "get_shot_motion_controller": lambda sc: SimpleNamespace(suspended_targets=lambda *a: nullcontext()),
        "EASE": SimpleNamespace(standard=None, expressive=None),
    }
    from components.cues import is_overlay_cue_key, next_shot_boundary

    ns["is_overlay_cue_key"] = is_overlay_cue_key
    ns["next_shot_boundary"] = next_shot_boundary
    names = (
        "CineSpec",
        "_scene_consumed_cues",
        "_extract_cue_shot_owner",
        "_active_shot_owner",
        "_flush_pending_transition_sfx",
        "_normalize_cue_candidates",
        "_fire_pending_visual_rehooks",
        "planned_focus_push_budget",
        "maybe_run_extra_focus_push",
        "_run_in_shot_camera_focus_push",
        "complete_revealed_cue",
        "_run_budgeted_micro_beats",
        "_bounded_kinetic_hold",
        "_reveal_shot_prelude",
        "_finalize_reveal_boundary",
        "_reveal_show_body",
        "_derive_live_beats_budget",
        "run_live_beats",
        "_cine_engine",
    )
    exec(compile(ast.Module(body=[fn_map[n] for n in names], type_ignores=[]), "<shot_helpers>", "exec"), ns)
    sc = SimpleNamespace(
        animate_mode=True,
        now=80.0,
        ch_end=160.0,
        camera=SimpleNamespace(background_color=None),
        _current_shot_name="S24SocialAds",
        cue_times={
            "S24:إعلانات": 81.0,
            "S24:لبرّا": 84.5,
            "rehook.ch04_math_twist": 85.725,
            "S24:b1": 89.0,
            "S24:beat2": 94.0,
            "S24:b3": 99.0,
            "S24:b4": 104.0,
            "S24:b5": 109.0,
            "S28:مبيعات": 115.395,
        },
        _pending_visual_rehooks=[{"cue_key": "rehook.ch04_math_twist", "t": 85.725, "text": "المفاجأة"}],
        _fired_visual_rehooks=set(),
        _consumed_cues=set(),
        _shot_rehook_badges=[],
        _fired_extra_focus_cues=set(),
        _active_shot_focus_push={
            "zoom": 1.07,
            "run_time": 0.65,
            "restore": True,
            "extra_cues": ("S24:beat2",),
            "label": "S24SocialAds",
        },
        _pending_transition_sfx_label=None,
        cue_sound=lambda p, label="": sfx_log.append((p, label, round(sc.now, 3))),
        camera_focus_push=lambda **kw: (setattr(sc, "now", sc.now + 0.2), {"elapsed_s": 0.2})[1],
        play=lambda *a, run_time=0.5, **kw: setattr(sc, "now", sc.now + float(run_time)),
    )
    ns["_cine_engine"](
        sc,
        "S24_p",
        mode="show",
        head="H",
        payload=[("لبرّا", "m1", "pop")],
        spec=ns["CineSpec"](
            shot_id="S24",
            head_cue="إعلانات",
            live_beats=lambda: [(["a"], 1.05, None)],
        ),
    )
    sc._pending_transition_sfx_label, sc._current_shot_name, sc._active_shot_focus_push = (
        "S24SocialAds->S28SalesNotProfit",
        "S28SalesNotProfit",
        None,
    )
    ns["_cine_engine"](
        sc, "S28_p", mode="show", head="H2", payload=[], spec=ns["CineSpec"](shot_id="S28", head_cue="مبيعات")
    )
    assert (
        "S24:لبرّا" in sc._consumed_cues
        and "S24:beat2" in sc._fired_extra_focus_cues
        and all(f"S24:{k}" in sc._consumed_cues for k in ("b1", "beat2", "b3", "b4", "b5"))
    )
    assert any(
        e[0] == "rehook" and e[1] == "rehook.ch04_math_twist" and e[2] <= 85.725 for e in events
    ) and sfx_log == [("transition", "S24SocialAds->S28SalesNotProfit", 115.395)]


class _VecStub(list):
    def copy(self):
        return _VecStub(self)

    def __add__(self, other):
        return _VecStub(float(a) + float(b) for a, b in zip(self, other))

    def __sub__(self, other):
        return _VecStub(float(a) - float(b) for a, b in zip(self, other))

    def __mul__(self, scalar):
        return _VecStub(float(a) * float(scalar) for a in self)

    __rmul__ = __mul__

    def __neg__(self):
        return _VecStub(-float(a) for a in self)


class _AnimBuilderStub:
    def __init__(self, mob, **kw):
        self.mob, self.kw, self.ops = mob, kw, []

    def __call__(self, **kw):
        return _AnimBuilderStub(self.mob, **{**self.kw, **kw})

    def scale(self, factor):
        self.ops.append(("scale", float(factor)))
        return self

    def shift(self, vec):
        self.ops.append(("shift", tuple(float(v) for v in vec)))
        return self

    def set_x(self, x):
        self.ops.append(("set_x", float(x)))
        return self


class _MobStub:
    def __init__(self, center=(1.0, 2.0, 0.0), width=2.0, height=1.0, fill_op=0.65, stroke_op=0.8, scale_val=1.0):
        self.center = _VecStub(float(v) for v in center)
        self.width, self.height = float(width), float(height)
        self._fill_op, self._stroke_op = float(fill_op), float(stroke_op)
        self.scale_val, self.rot, self.value = float(scale_val), 0.0, 0.0
        self.submobjects, self.updaters = [], []

    @property
    def animate(self):
        return _AnimBuilderStub(self)

    def get_family(self):
        return [self]

    def get_center(self):
        return self.center.copy()

    def get_right(self):
        return self.center + _VecStub([self.width / 2.0, 0.0, 0.0])

    def get_bottom(self):
        return self.center + _VecStub([0.0, -self.height / 2.0, 0.0])

    def get_x(self):
        return float(self.center[0])

    def get_fill_opacity(self):
        return self._fill_op

    def get_stroke_opacity(self):
        return self._stroke_op

    def set_fill(self, opacity=1.0):
        self._fill_op = float(opacity)
        return self

    def set_stroke(self, opacity=1.0):
        self._stroke_op = float(opacity)
        return self

    def copy(self):
        c = _MobStub(self.center.copy(), self.width, self.height, self._fill_op, self._stroke_op, self.scale_val)
        c.rot, c.value = self.rot, self.value
        return c

    def become(self, other):
        self.center, self.width, self.height = other.center.copy(), other.width, other.height
        self._fill_op, self._stroke_op = other._fill_op, other._stroke_op
        self.scale_val, self.rot = other.scale_val, other.rot
        return self

    def stretch(self, factor, axis):
        if axis == 0:
            self.width *= float(factor)
        else:
            self.height *= float(factor)
        return self

    def scale(self, factor, about_point=None):
        f = float(factor)
        self.scale_val *= f
        self.width *= f
        self.height *= f
        if about_point is not None:
            ap = _VecStub(float(v) for v in about_point)
            self.center = ap + (self.center - ap) * f
        return self

    def rotate(self, angle, about_point=None):
        self.rot += float(angle)
        return self

    def shift(self, vec):
        self.center = self.center + _VecStub(float(v) for v in vec)
        return self

    def move_to(self, pt):
        self.center = _VecStub(float(v) for v in pt)
        return self

    def set_value(self, val):
        self.value = float(val)
        return self


def test_play_cine_step_count_snapshot_reveals_and_succession_drift(repo_ast_cache):
    """Verify _play_cine_step count (_final_value), snapshot growx/growy/from, and Succession+drift for stamp/tug/pulse.
    """
    _Update = type(
        "_Update",
        (),
        {"__init__": lambda self, mob, fn: (setattr(self, "mobject", mob), setattr(self, "fn", fn)) and None},
    )
    _ChangeDec = type(
        "_ChangeDec",
        (),
        {
            "__init__": lambda self, mob, target, **kw: (
                setattr(self, "mobject", mob),
                setattr(self, "target", target),
            )
            and None
        },
    )
    _GrowEdge = type(
        "_GrowEdge",
        (),
        {
            "__init__": lambda self, mob, edge, **kw: (
                setattr(self, "mobject", mob),
                setattr(self, "edge", edge),
            )
            and None
        },
    )
    _Succ = type("_Succ", (), {"__init__": lambda self, *anims: setattr(self, "anims", anims)})
    play_log: list[tuple] = []

    def _play(*anims, **kw):
        play_log.append((anims, kw))
        for a in anims:
            if isinstance(a, _Update):
                for alpha in (0.0, 0.5, 1.0):
                    a.fn(a.mobject, alpha)
            elif isinstance(a, _ChangeDec):
                a.mobject.set_value(a.target)

    sc = SimpleNamespace(add=lambda *_m: None, remove=lambda *_m: None, play=_play)
    fn_map = {
        n.name: n
        for n in repo_ast_cache.get_tree(REPO_ROOT / "components" / "shot_helpers.py").body
        if isinstance(n, ast.FunctionDef)
    }
    ns: dict[str, object] = {
        "np": SimpleNamespace(
            array=lambda vals, dtype=float: _VecStub(float(v) for v in vals),
            zeros=lambda n, dtype=float: _VecStub(0.0 for _ in range(int(n))),
            linalg=SimpleNamespace(norm=lambda v: sum(float(x) * float(x) for x in v) ** 0.5),
        ),
        "DOWN": _VecStub([0.0, -1.0, 0.0]),
        "LEFT": _VecStub([-1.0, 0.0, 0.0]),
        "RIGHT": _VecStub([1.0, 0.0, 0.0]),
        "VMobject": _MobStub,
        "ChangeDecimalToValue": _ChangeDec,
        "Create": lambda m: ("Create", m),
        "GrowFromEdge": _GrowEdge,
        "Rotate": lambda m, **kw: ("Rotate", m, kw),
        "Succession": _Succ,
        "UpdateFromAlphaFunc": _Update,
        "there_and_back": "there_and_back",
        "pop_in": lambda m, **kw: ("pop_in", m, kw),
        "snapshot_family_opacity": arabic.snapshot_family_opacity,
        "restore_family_opacity": arabic.restore_family_opacity,
        "EASE": SimpleNamespace(
            enter="enter", standard="standard", expressive="expressive", expressive_enter="expressive_enter"
        ),
        "_cue_run_time": lambda *_a, **_kw: 0.8,
        "cue_word_timestamps": lambda *_a, **_kw: None,
        "reveal_text": lambda *_a, **_kw: None,
        "_build_step_reveal_anim": lambda m, k, mode="show": (("step", m, k), "enter"),
    }
    exec(compile(ast.Module(body=[fn_map["_play_cine_step"]], type_ignores=[]), "<shot_helpers>", "exec"), ns)
    play_step, plate = ns["_play_cine_step"], _MobStub()

    cnt = _MobStub()
    cnt._final_value = 250.0
    cnt.add_updater = lambda _fn: cnt
    cnt.remove_updater = lambda _fn: cnt
    play_step(sc, cnt, "count", plate_mob=plate)
    assert cnt.value == 250.0 and isinstance(play_log[-1][0][0], _ChangeDec) and len(play_log[-1][0]) == 2

    for kind in ("growx", "growy"):
        play_log.clear()
        m = _MobStub(center=(1.5, -0.5, 0.0), width=2.0, height=1.0, fill_op=0.45, stroke_op=0.75)
        play_step(sc, m, kind, plate_mob=plate)
        anims = play_log[0][0]
        assert (
            len(play_log) == 1
            and isinstance(anims[0], _GrowEdge)
            and not any(isinstance(a, tuple) and a[0] == "pop_in" for a in anims)
        )

    play_log.clear()
    fm = _MobStub(center=(2.0, 1.0, 0.0), fill_op=0.55)
    fm._from_shift, fm._from_scale, fm._from_rot = [1.0, -0.5, 0.0], 0.0, 0.4
    play_step(sc, fm, "from", plate_mob=plate)
    assert len(play_log) == 1 and isinstance(play_log[0][0][0], _Update)
    assert (
        all(abs(a - b) < 1e-9 for a, b in zip(fm.get_center(), [2.0, 1.0, 0.0]))
        and abs(fm.get_fill_opacity() - 0.55) < 1e-6
    )

    for kind, sub_count in (("stamp", 2), ("tug", 4), ("pulse", 2)):
        play_log.clear()
        play_step(sc, _MobStub(), kind, plate_mob=plate)
        anims = play_log[0][0]
        assert len(play_log) == 1 and isinstance(anims[0], _Succ) and len(anims[0].anims) == sub_count
        assert isinstance(anims[1], _AnimBuilderStub) and anims[1].mob is plate


def test_cine_engine_skips_header_on_animated_shots(repo_ast_cache):
    """Verify _cine_engine only builds header() when animate_mode is False."""
    from dataclasses import dataclass

    fn_map = {
        n.name: n
        for n in repo_ast_cache.get_tree(REPO_ROOT / "components" / "shot_helpers.py").body
        if isinstance(n, (ast.FunctionDef, ast.ClassDef))
    }
    header_calls: list[int] = []
    static_mounts: list[object] = []
    noop = lambda *_a, **_kw: None
    ns: dict[str, object] = {
        "dataclass": dataclass,
        "C": SimpleNamespace(BG="#000"),
        "HEADLINE_MAX_WIDTH": 10.0,
        "Group": lambda *a: list(a),
        "anchor_plate_behind_3d": noop,
        "header": lambda: (header_calls.append(1), "LOGO")[1],
        "ensure_logo": noop,
        "place_headline": noop,
        "_cine_static_mount": lambda _sc, _p, _m, _h, _it, logo: static_mounts.append(logo),
        "_reveal_show_body": lambda *_a, **_kw: ([], set(), [], None),
        "_attach_fg_motion_or_default": lambda *_a, **_kw: [],
        "_run_budgeted_micro_beats": noop,
        "_bounded_kinetic_hold": noop,
        "store_shot": noop,
    }
    exec(
        compile(
            ast.Module(body=[fn_map["CineSpec"], fn_map["_cine_engine"]], type_ignores=[]),
            "<shot_helpers>",
            "exec",
        ),
        ns,
    )

    sc_anim = SimpleNamespace(animate_mode=True, camera=SimpleNamespace(background_color=None))
    ns["_cine_engine"](sc_anim, "plate", mode="show", payload=[])
    assert header_calls == [] and static_mounts == []

    sc_static = SimpleNamespace(animate_mode=False, camera=SimpleNamespace(background_color=None))
    ns["_cine_engine"](sc_static, "plate", mode="show", payload=[])
    assert len(header_calls) == 1 and static_mounts == ["LOGO"]


def test_write_rtl_and_pop_in_public_manim_animation_contracts():
    """Verify WriteRTL and PopIn pass introducer=True, omit clean_up_from_scene, and PopIn interpolates from
    starting_mobject.
    """

    class _BaseAnim:
        def __init__(self, mobject, **kw):
            self.mobject, self.introducer, self.starting_mobject = mobject, kw.get("introducer", False), None

        def begin(self):
            self.starting_mobject = self.mobject.copy()

        def finish(self):
            pass

    WriteRTL = arabic._build_write_rtl_class(_BaseAnim)
    PopIn = arabic._build_pop_in_class(_BaseAnim, type("_Img", (), {}), _MobStub)
    assert "clean_up_from_scene" not in WriteRTL.__dict__ and "clean_up_from_scene" not in PopIn.__dict__
    assert WriteRTL(_MobStub()).introducer is True

    p_mob = _MobStub(center=(3.0, -1.0, 0.0), scale_val=1.0, fill_op=0.42, stroke_op=0.68)
    p_anim = PopIn(p_mob, shift=_VecStub([0.0, 0.5, 0.0]), scale=0.0)
    assert p_anim.introducer is True
    p_anim.begin()
    assert p_mob.get_fill_opacity() == 0.0 and p_mob.get_stroke_opacity() == 0.0
    p_anim.interpolate_mobject(0.5)
    assert abs(p_mob.scale_val - 0.5) < 1e-9 and abs(p_mob.get_fill_opacity() - 0.42) < 1e-9
    assert all(abs(a - b) < 1e-9 for a, b in zip(p_mob.center, [3.0, -1.25, 0.0]))
    p_anim.interpolate_mobject(1.0)
    assert abs(p_mob.scale_val - 1.0) < 1e-12 and abs(p_mob.get_fill_opacity() - 0.42) < 1e-9
    assert all(abs(a - b) < 1e-12 for a, b in zip(p_mob.center, [3.0, -1.0, 0.0]))


def test_components_public_manim_api_and_mockup_boundaries(repo_ast_cache):
    """Enforce zero private Manim API overrides/mutations in components/ and mockup relocation to shots10_obstacles.py.
    """
    comp_dir = REPO_ROOT / "components"
    for py_path in sorted(comp_dir.glob("*.py")):
        tree = repo_ast_cache.get_tree(py_path)
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                assert node.name != "_set_submobjects_from_number", (
                    f"{py_path.name} overrides _set_submobjects_from_number"
                )
            if isinstance(node, ast.Attribute):
                assert node.attr not in ("_set_submobjects_from_number", "_get_num_string", "_font_size"), (
                    f"{py_path.name} accesses private Manim attribute .{node.attr}"
                )
            if isinstance(node, ast.Assign):
                for tgt in node.targets:
                    if isinstance(tgt, ast.Attribute) and tgt.attr == "submobjects":
                        raise AssertionError(f"{py_path.name} directly assigns .submobjects =")
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "getattr":
                if (
                    len(node.args) >= 2
                    and isinstance(node.args[1], ast.Constant)
                    and node.args[1].value == "_font_size"
                ):
                    raise AssertionError(f"{py_path.name} reads private _font_size via getattr")

    # Dead symbols removed from components/
    assert not hasattr(tok, "SMPTE_SAFE_RATIO")
    assert not hasattr(tok, "resolve_card_opacity")
    sync_tree = repo_ast_cache.get_tree(comp_dir / "sync.py")
    redefined_wcag = {
        tgt.id
        for n in sync_tree.body
        if isinstance(n, ast.Assign)
        for tgt in n.targets
        if isinstance(tgt, ast.Name)
        and tgt.id in {"WCAG_AA_NORMAL", "WCAG_AA_LARGE", "WCAG_AAA_NORMAL", "WCAG_AAA_LARGE"}
    }
    assert not redefined_wcag, f"components/sync.py redefines WCAG constants: {redefined_wcag}"

    cards_tree = repo_ast_cache.get_tree(comp_dir / "cards.py")
    cards_fns = {n.name: n for n in cards_tree.body if isinstance(n, ast.FunctionDef)}
    for fn_name in ("bank_card_mockup", "_browser_chrome_bar", "_browser_viewport", "browser_screen_mockup"):
        assert fn_name in cards_fns, f"Expected {fn_name} in components/cards.py"
    assert "scale_with_font_tracking" in repo_ast_cache.call_names(cards_fns["bank_card_mockup"])
    assert "fit_box_with_font_tracking" in repo_ast_cache.call_names(cards_fns["_browser_chrome_bar"])
    assert "fit_box_with_font_tracking" in repo_ast_cache.call_names(cards_fns["_browser_viewport"])
    for fn_name in ("bank_card_mockup", "_browser_chrome_bar", "_browser_viewport"):
        calls = repo_ast_cache.call_names(cards_fns[fn_name])
        assert "scale_to_fit_width" not in calls and "scale_to_fit_height" not in calls

    ch10_tree = repo_ast_cache.get_tree(
        REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters" / "shots10_obstacles.py"
    )
    ch10_fns = {n.name for n in ch10_tree.body if isinstance(n, ast.FunctionDef)}
    assert "bank_card_mockup" not in ch10_fns and "browser_screen_mockup" not in ch10_fns


def test_atomic_save_image_0644_and_rasterize_svg_single_sanitize(tmp_path, monkeypatch):
    """Verify atomic_save_image preserves 0644 permissions and rasterize_svg sanitizes SVG once."""
    import os
    import stat

    from pipeline import common as cmn

    class _StubImg:
        def save(self, path, **_kwargs):
            Path(path).write_bytes(b"\x89PNG\r\n\x1a\nstub")

    out_img = tok.atomic_save_image(_StubImg(), tmp_path / "plate.png")
    assert out_img.is_file() and out_img.read_bytes() == b"\x89PNG\r\n\x1a\nstub"
    if os.name != "nt":
        assert stat.S_IMODE(out_img.stat().st_mode) == 0o644

    calls = []
    orig_sanitize = cmn.sanitize_svg_markup

    def _spy_sanitize(markup, *args, **kwargs):
        calls.append(markup)
        return orig_sanitize(markup, *args, **kwargs)

    def _fake_backend(_backend, *, tmp_raw_png, **_kwargs):
        tmp_raw_png.write_bytes(b"\x89PNG\r\n\x1a\nfake")
        os.chmod(tmp_raw_png, 0o600)
        return True

    monkeypatch.setattr(cmn, "sanitize_svg_markup", _spy_sanitize)
    monkeypatch.setattr(cmn, "_cmn_try_rasterize_svg_backend", _fake_backend)

    out_svg_png = cmn.rasterize_svg(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><rect width="10" height="10"/></svg>',
        tmp_path / "icon.png",
        width=64,
        height=64,
        backends=("rsvg-convert",),
    )
    assert len(calls) == 1
    assert out_svg_png.is_file()
    if os.name != "nt":
        assert stat.S_IMODE(out_svg_png.stat().st_mode) == 0o644


@pytest.mark.requires_manim
def test_balance_scale_parametric_anchoring_and_upright_tower_3d():
    """Verify balance_scale parametric anchoring, beam-rig pedestal, and upright 4-tone tower_3d with flush cap."""
    from manim import Rectangle
    from components.layout import ScaleSpec, balance_scale
    from components.three_d import tower_3d

    for ph in (0.96, 1.50, 2.25):
        sc = balance_scale(spec=ScaleSpec(pillar_height=ph, base_style="trapezoid"))
        assert abs(float(sc.pillar.get_bottom()[1]) - float(sc.base.get_top()[1])) <= 0.01

    l_anc = Rectangle(width=1.2, height=0.2).move_to([-2.0, 0.0, 0.0])
    r_anc = Rectangle(width=1.2, height=0.2).move_to([2.0, 0.0, 0.0])
    rig = balance_scale(left_anchor=l_anc, right_anchor=r_anc, beam_y=0.9, spec=ScaleSpec(show_pedestal=True))
    assert rig.pillar is not None and rig.base is not None
    assert abs(float(rig.pillar.get_bottom()[1]) - float(rig.base.get_top()[1])) <= 0.01

    tw = tower_3d(height=2.20, width=0.72, depth=0.38, color=C.GOLD, cap_color=C.TEAL)
    face_colors = {str(f.get_fill_color()).upper() for f in tw.body.submobjects}
    assert len(face_colors) >= 4
    assert tw.cap is not None
    assert float(tw.cap.get_bottom()[1]) <= float(tw.crown.get_top()[1]) + 0.02


@pytest.mark.requires_manim
def test_fixed_grid_rtl_timeline_meters_fitted_rule_and_split_columns():
    """Verify fixed_slot_timeline_rtl, aligned_meter_table_rtl, fitted_rule, and split_columns clearance."""
    from manim import DOWN, UP, Rectangle, VGroup
    from components.charts import aligned_meter_table_rtl, fixed_slot_timeline_rtl
    from components.layout import SAFE_CONTENT_WIDTH, divider, fitted_rule, split_columns

    c1 = VGroup(Rectangle(width=2.8, height=0.5), Rectangle(width=2.2, height=0.4)).arrange(DOWN, buff=0.1)
    c2 = VGroup(Rectangle(width=1.1, height=0.5), Rectangle(width=1.0, height=0.4)).arrange(DOWN, buff=0.1)
    c3 = VGroup(Rectangle(width=1.5, height=0.5), Rectangle(width=1.3, height=0.4)).arrange(DOWN, buff=0.1)
    tl = fixed_slot_timeline_rtl([c1, c2, c3], width=SAFE_CONTENT_WIDTH)
    b_xs = [float(b.get_x()) for b in tl.beacons]
    assert abs((b_xs[0] - b_xs[1]) - (b_xs[1] - b_xs[2])) < 1e-3
    assert abs((float(tl.rail.get_right()[0]) - b_xs[0]) - (b_xs[-1] - float(tl.rail.get_left()[0]))) < 0.05

    tbl = aligned_meter_table_rtl([("خبرة", 0.80, C.GOLD, "عالية"), ("ملف التحول الرقمي", 0.25, C.CORAL, "؟")])
    assert abs(float(tbl.tracks[0].get_right()[0]) - float(tbl.tracks[1].get_right()[0])) < 1e-3
    assert abs(float(tbl.tracks[0].get_left()[0]) - float(tbl.tracks[1].get_left()[0])) < 1e-3

    sib = Rectangle(width=2.4, height=0.4)
    rule = fitted_rule([sib], color=C.GOLD)
    assert abs(float(rule.width) - 2.4) < 0.05

    col_r = VGroup(h_r := Rectangle(width=2.0, height=0.5), Rectangle(width=2.0, height=1.2)).arrange(DOWN, buff=0.2)
    col_l = VGroup(h_l := Rectangle(width=2.0, height=0.5), Rectangle(width=2.0, height=0.4)).arrange(DOWN, buff=0.2)
    col_r.title_mob, col_l.title_mob = h_r, h_l
    vdiv = divider(color=C.GOLD, height=2.0, orientation="v")
    row = split_columns(col_r, col_l, buff=0.20, divider=vdiv, aligned_edge=UP, align_headings=True)
    assert float(row.columns[0].get_left()[0]) - float(vdiv.get_right()[0]) >= 0.44
    assert abs(float(h_r.get_top()[1]) - float(h_l.get_top()[1])) < 1e-3


def test_components_zero_raw_subprocess_and_svg_deepcopy_clone(repo_ast_cache):
    """components/ has zero raw subprocess.run calls and split_logo_svg_layers clones via copy.deepcopy."""
    import xml.etree.ElementTree as ET
    from components import icons as icons_mod

    for py_path in sorted((REPO_ROOT / "components").glob("*.py")):
        tree = repo_ast_cache.get_tree(py_path)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                is_subp_run = (
                    node.func.attr == "run"
                    and isinstance(node.func.value, ast.Name)
                    and node.func.value.id == "subprocess"
                )
                assert not is_subp_run, f"Raw subprocess.run found in {py_path.name}:{node.lineno}"

    sample_svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">'
        '<defs><mask id="satelliteKnockoutMask"><rect width="10" height="10"/></mask></defs>'
        '<g id="orbitBack"><path d="M0 0 L10 10"/></g>'
        '<path id="star" d="M5 5 L15 15"/>'
        '<g id="orbitFront" mask="url(#satelliteKnockoutMask)"><path d="M1 1 L9 9"/></g>'
        '<g id="satelliteNode" transform="translate(20, 20)"><circle r="6"/></g>'
        "</svg>"
    )
    layers = icons_mod.split_logo_svg_layers(sample_svg)
    assert layers is not None
    back_svg, emblem_svg, front_svg, sat_svg = layers
    assert "satelliteKnockoutMask" in back_svg and "satelliteKnockoutMask" in emblem_svg
    assert "satelliteKnockoutMask" not in front_svg
    sat_root = ET.fromstring(sat_svg)
    assert sat_root.attrib.get("viewBox") == "0 0 200 200"
    assert "translate(100.0, 100.0)" in sat_svg


def test_percent_sign_after_normalization_and_numeric_markup_bidi():
    """Verify sign-after-percent normalization and UAX #9 BiDi isolation in ar_numeric_markup."""
    assert arabic.normalize_percent_tokens("%-5") == "-5%"
    assert arabic.normalize_percent_tokens("%+5") == "+5%"
    assert arabic.normalize_percent_tokens("٪-12.5") == "-12.5%"
    assert arabic.normalize_percent_tokens("10% - 25%") == "10% - 25%"
    assert arabic.normalize_percent_tokens("%2.75 - %2") == "2.75% - 2%"

    iso_range = arabic._prepare_numeric_markup_text("10% - 25%")
    assert iso_range.startswith(arabic.LRI) and iso_range.endswith(arabic.PDI)
    assert "10%" in iso_range and "25%" in iso_range and "\u00a0-\u00a0" in iso_range
    assert arabic._prepare_numeric_markup_text("%-5") == f"{arabic.LRI}-5%{arabic.PDI}"
    assert arabic._prepare_numeric_markup_text("%+5") == f"{arabic.LRI}+5%{arabic.PDI}"
    assert arabic._prepare_numeric_markup_text("15%+") == f"{arabic.LRI}+15%{arabic.PDI}"
    assert arabic._prepare_numeric_markup_text("٢٥٪") == f"{arabic.LRI}25%{arabic.PDI}"


def test_partition_glyphs_preserves_nbsp_and_write_rtl_ltr_runs():
    """Verify _partition_glyphs_into_words keeps NBSP isolates intact and WriteRTL reveals LTR runs L->R."""

    class _GlyphStub:
        def __init__(self, label: str, x: float, y: float = 0.0):
            self.label = label
            self._x = x
            self._y = y
            self.height = 0.4
            self._fill_op = 1.0
            self._stroke_op = 0.0

        def get_center(self):
            return (self._x, self._y, 0.0)

        def get_left(self):
            return (self._x - 0.1, self._y, 0.0)

        def get_right(self):
            return (self._x + 0.1, self._y, 0.0)

        def get_fill_opacity(self):
            return self._fill_op

        def get_stroke_opacity(self):
            return self._stroke_op

        def set_fill(self, opacity=1.0):
            self._fill_op = opacity
            return self

        def set_stroke(self, opacity=0.0):
            self._stroke_op = opacity
            return self

    class _TextStub:
        def __init__(self, glyphs, source_text, multiline=False):
            self.submobjects = list(glyphs)
            self.source_text = source_text
            self._is_ar_multiline = multiline

    class _BaseAnim:
        def __init__(self, mobject, **kw):
            self.mobject = mobject
            self.introducer = kw.get("introducer", False)

        def begin(self):
            pass

        def finish(self):
            pass

    # 1. NBSP preservation in _partition_glyphs_into_words
    # "خدمات" (5) + "Google\u00a0Cloud" (11 visible chars) + "الرقمية" (7) = 23 glyphs
    src_nbsp = f"خدمات {arabic.LRI}Google\u00a0Cloud{arabic.PDI} الرقمية"
    ordered_glyphs = [_GlyphStub(f"g{i}", x=float(23 - i)) for i in range(23)]
    groups = arabic._partition_glyphs_into_words(ordered_glyphs, 3, source_text=src_nbsp)
    assert len(groups) == 3
    assert [len(g) for g in groups] == [5, 11, 7]

    # 2. WriteRTL embedded LTR reveal order on mixed Arabic + Latin + percent line
    WriteRTL = arabic._build_write_rtl_class(_BaseAnim)
    # Visual left-to-right order for: "منصة \u2066WooCommerce\u2069 بنسبة \u206694%\u2069"
    # Leftmost: "94%" (L->R), then "بنسبة" (visual L->R: ة ب س ن ب),
    # then "WooCommerce" (L->R), rightmost: "منصة" (visual L->R: ة ص ن م)
    vis_chars = list("94%") + list("ةبسنب") + list("WooCommerce") + list("ةصنم")
    vis_glyphs = [_GlyphStub(ch, x=float(i)) for i, ch in enumerate(vis_chars)]
    mixed_mob = _TextStub(vis_glyphs, f"منصة {arabic.LRI}WooCommerce{arabic.PDI} بنسبة {arabic.LRI}94%{arabic.PDI}")
    anim = WriteRTL(mixed_mob)
    revealed = "".join(g.label for g in anim._ordered)
    assert revealed == "منصةWooCommerceبنسبة94%"

    # Pure LTR numeric range reveals left-to-right
    ltr_chars = list("10%-25%")
    ltr_mob = _TextStub(
        [_GlyphStub(ch, x=float(i)) for i, ch in enumerate(ltr_chars)],
        f"{arabic.LRI}10%\u00a0-\u00a025%{arabic.PDI}",
    )
    assert "".join(g.label for g in WriteRTL(ltr_mob)._ordered) == "10%-25%"

    # Date range with RLI outer + LRI inner reveals start L->R, arrow, end L->R
    dr_text = arabic.ar_date_range("26/12", "29/12")
    dr_vis = list("29/12") + ["←"] + list("26/12")
    dr_mob = _TextStub([_GlyphStub(ch, x=float(i)) for i, ch in enumerate(dr_vis)], dr_text)
    assert "".join(g.label for g in WriteRTL(dr_mob)._ordered) == "26/12←29/12"

    # Multi-line _is_ar_multiline preserves per-line BiDi reveal order top-to-bottom
    line1_mob = _TextStub([_GlyphStub(ch, x=float(i), y=1.0) for i, ch in enumerate(list("ةصنم"))], "منصة")
    line2_mob = _TextStub(
        [_GlyphStub(ch, x=float(i), y=0.0) for i, ch in enumerate(list("94%") + list("ةبسنب"))],
        f"بنسبة {arabic.LRI}94%{arabic.PDI}",
    )
    multi_mob = _TextStub([line1_mob, line2_mob], "منصة\nبنسبة 94%", multiline=True)
    assert "".join(g.label for g in WriteRTL(multi_mob)._ordered) == "منصةبنسبة94%"


def test_rtl_speedometer_single_line_guards_and_brand_lockup_contracts(monkeypatch, repo_ast_cache):
    """Verify RTL speedometer sweep, strict single-line guards, and brand_lockup paired_icon_height delegation."""
    from components import icons as icons_mod

    # 1. brand_lockup delegates to paired_icon_height (1.33x single-line height even for multiline labels)
    class _LogoStub:
        def __init__(self):
            self.scaled_to = None

        def scale_to_fit_height(self, h):
            self.scaled_to = float(h)
            return self

    class _MultilineLabelStub:
        height = 1.20
        _line_height = 0.42
        _is_ar_multiline = True

    class _SingleLineLabelStub:
        height = 0.45

    fake_manim = SimpleNamespace(
        ORIGIN=(0.0, 0.0, 0.0), RIGHT=(1.0, 0.0, 0.0), SVGMobject=tuple, VGroup=list, Group=list
    )
    monkeypatch.setattr(icons_mod, "manim_mod", lambda: fake_manim)
    monkeypatch.setattr(icons_mod, "rtl_row", lambda *items, **kw: (items, kw))

    logo_multi = _LogoStub()
    icons_mod.brand_lockup(logo_multi, _MultilineLabelStub(), rtl=True)
    expected_multi = icons_mod.paired_icon_height(
        _MultilineLabelStub(), scale=icons_mod.PAIRED_ICON_SCALE, min_height=0.42
    )
    assert logo_multi.scaled_to == pytest.approx(expected_multi)
    assert logo_multi.scaled_to < 0.65  # Uses 0.42 * 1.33 (~0.56), NOT raw 1.20 * 1.33 (~1.60)

    logo_single = _LogoStub()
    icons_mod.brand_lockup(logo_single, _SingleLineLabelStub(), rtl=True)
    expected_single = icons_mod.paired_icon_height(
        _SingleLineLabelStub(), scale=icons_mod.PAIRED_ICON_SCALE, min_height=0.42
    )
    assert logo_single.scaled_to == pytest.approx(expected_single)

    # 2. Behavioral AST checks on charts.py and cards.py via repo_ast_cache
    charts_tree = repo_ast_cache.get_tree(REPO_ROOT / "components" / "charts.py")
    charts_funcs = {n.name: n for n in ast.walk(charts_tree) if isinstance(n, ast.FunctionDef)}

    def _kw_const(call: ast.Call, name: str):
        for kw in call.keywords:
            if kw.arg == name and isinstance(kw.value, ast.Constant):
                return kw.value.value
        return None

    # No ar_numeric_markup(..., enforce_min_size=False) or strict_single_line=False in charts.py
    for node in ast.walk(charts_tree):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id == "ar_numeric_markup":
                assert _kw_const(node, "enforce_min_size") is not False
            assert _kw_const(node, "strict_single_line") is not False

    # _build_timeline_label, gauge_rtl, and _speedometer_build_readout_and_label enforce single-line
    for fn_name in ("_build_timeline_label", "gauge_rtl", "_speedometer_build_readout_and_label"):
        calls = [n for n in ast.walk(charts_funcs[fn_name]) if isinstance(n, ast.Call)]
        assert any(_kw_const(c, "strict_single_line") is True and _kw_const(c, "max_lines") == 1 for c in calls)

    # RTLGrid.header_zone enforces max_lines=1 and strict_single_line=True on subtitles
    cards_tree = repo_ast_cache.get_tree(REPO_ROOT / "components" / "cards.py")
    hdr_fn = next(n for n in ast.walk(cards_tree) if isinstance(n, ast.FunctionDef) and n.name == "header_zone")
    ar_para_calls = [
        n
        for n in ast.walk(hdr_fn)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "ar_paragraph"
    ]
    assert len(ar_para_calls) >= 2
    assert all(_kw_const(c, "max_lines") == 1 and _kw_const(c, "strict_single_line") is True for c in ar_para_calls)


@pytest.mark.requires_manim
def test_manim_bidi_decimal_units_and_strict_single_line_guards():
    """Manim integration: ar_numeric_markup BiDi, _IsolatedKufiDecimal unit side, and strict single-line guards."""
    from components.arabic import LRI, PDI, LayoutOverflowError, ar_decimal_number, ar_numeric_markup, ar_paragraph
    from components.cards import RTLGrid
    from components.charts import gauge_rtl, GaugeSpec, speedometer_gauge, timeline_nodes_rtl
    from components.icons import PAIRED_ICON_SCALE, brand_lockup, load_product_logo, paired_icon_height

    num_mob = ar_numeric_markup("10% - 25%")
    assert num_mob.source_text.startswith(LRI) and num_mob.source_text.endswith(PDI)

    dec_ar = ar_decimal_number(12, num_decimal_places=0, unit="مليون", size=48)
    assert dec_ar.unit_sign is not None
    digits_ar_x = sum(float(dec_ar[i].get_center()[0]) for i in range(len(dec_ar) - 1)) / max(1, len(dec_ar) - 1)
    assert float(dec_ar.unit_sign.get_center()[0]) < digits_ar_x

    dec_pct = ar_decimal_number(12, num_decimal_places=0, unit="%", size=48)
    assert dec_pct.unit_sign is not None
    digits_pct_x = sum(float(dec_pct[i].get_center()[0]) for i in range(len(dec_pct) - 1)) / max(1, len(dec_pct) - 1)
    assert float(dec_pct.unit_sign.get_center()[0]) > digits_pct_x

    long_text = "هذا نص عربي طويل جداً يتجاوز بكثير العرض المسموح به لسطر واحد في المكون"
    with pytest.raises(LayoutOverflowError):
        RTLGrid().header_zone("عنوان", subtitle=long_text)
    with pytest.raises(LayoutOverflowError):
        gauge_rtl(50, long_text, radius=1.0)
    with pytest.raises(LayoutOverflowError):
        speedometer_gauge(50, long_text, spec=GaugeSpec(radius=1.0))
    with pytest.raises(LayoutOverflowError):
        timeline_nodes_rtl([("2026", long_text, C.GOLD)], orientation="horizontal", max_item_width=2.0)

    multi_lbl = ar_paragraph("التحول الرقمي في العراق وبناء المنظومة الحكومية", max_width=4.0, size=34, max_lines=2)
    logo = load_product_logo("qi.svg")
    brand_lockup(logo, multi_lbl, rtl=True, scale_ratio=PAIRED_ICON_SCALE)
    assert float(logo.height) == pytest.approx(
        paired_icon_height(multi_lbl, scale=PAIRED_ICON_SCALE, min_height=0.42),
        rel=0.05,
    )


def test_dual_contrast_tokens_linter_pulse_and_rtl_builders(framelinter_helpers, repo_ast_cache):
    """Verify DANGER_FILL removal, 100% APCA/WCAG parity, axis-aligned Line & non-slender UI fill linting,
    attach_fg_pulse safe_ui_opacity trough floor, RTL tower/timeline builders, and paired portrait scaling."""
    import math as _math
    from components import tokens as tok

    # 1. DANGER_FILL deleted & validate_all_apca_pairs validates 100% of ALL_WCAG_PAIRS (zero skipped pairs)
    assert not hasattr(tok.C, "DANGER_FILL")
    assert all("DANGER_FILL" not in pair for pair in tok.DANGER_PAIRS)
    assert all("DANGER_FILL" not in pair for pair in tok.ALL_WCAG_PAIRS)
    wcag_res = tok.validate_all_wcag_pairs()
    apca_res = tok.validate_all_apca_pairs()
    assert len(apca_res) == len(wcag_res) and len(apca_res) >= 50

    # 2. FrameLinter._lint_non_text_ui_contrast audits axis-aligned Lines and non-slender borderless UI fills
    ns = framelinter_helpers
    dummy_self = types.SimpleNamespace(_extract_ui_element_colors=ns["_extract_ui_element_colors"])
    h_line_bad = FakeMobject(
        source_text="h_line_bad", bbox=(-2.0, 2.0, 0.0, 0.0), z_index=2,
        stroke_color=C.GOLD, stroke_opacity=0.35, stroke_width=1.5,
    )
    v_line_bad = FakeMobject(
        source_text="v_line_bad", bbox=(0.0, 0.0, -1.5, 1.5), z_index=2,
        stroke_color=C.BORDER, stroke_opacity=0.40, stroke_width=1.4,
    )
    h_line_good = FakeMobject(
        source_text="h_line_good", bbox=(-2.0, 2.0, 0.0, 0.0), z_index=2,
        stroke_color=C.GOLD, stroke_opacity=0.85, stroke_width=1.5,
    )
    non_slender_fill_bad = FakeMobject(
        source_text="non_slender_fill_bad", bbox=(-1.0, 1.0, -0.5, 0.5), z_index=2,
        fill_color=C.TEAL_DEEP, fill_opacity=0.92, stroke_width=0.0,
    )
    non_slender_fill_good = FakeMobject(
        source_text="non_slender_fill_good", bbox=(-1.0, 1.0, -0.5, 0.5), z_index=2,
        fill_color=C.TEAL, fill_opacity=0.92, stroke_width=0.0,
    )
    ui_recs: list[dict] = []
    ns["_lint_non_text_ui_contrast"](
        dummy_self,
        [h_line_bad, v_line_bad, h_line_good, non_slender_fill_bad, non_slender_fill_good],
        base_bg=C.BG,
        photo_cache=[],
        shape_cache=[],
        draw_order={},
        record=lambda kind, mob, lbl, detail, **kw: ui_recs.append({"kind": kind, "label": lbl, **kw}),
    )
    flagged = {r["label"]: r for r in ui_recs}
    assert "h_line_bad" in flagged and flagged["h_line_bad"]["kind"] == "low_ui_contrast"
    assert "v_line_bad" in flagged and flagged["v_line_bad"]["kind"] == "low_ui_contrast"
    assert "non_slender_fill_bad" in flagged and flagged["non_slender_fill_bad"]["kind"] == "low_ui_contrast"
    assert "h_line_good" not in flagged and "non_slender_fill_good" not in flagged

    # 3. attach_fg_pulse defaults (0.88/0.10) & enforces safe_ui_opacity floor at sin(t) == -1.0
    sh_tree = repo_ast_cache.get_tree(REPO_ROOT / "components" / "shot_helpers.py")
    sh_funcs = {n.name: n for n in ast.walk(sh_tree) if isinstance(n, ast.FunctionDef)}
    pulse_fn = sh_funcs["attach_fg_pulse"]
    kw_defaults = {
        a.arg: d.value
        for a, d in zip(pulse_fn.args.kwonlyargs, pulse_fn.args.kw_defaults)
        if isinstance(d, ast.Constant)
    }
    assert kw_defaults.get("base_opacity") == pytest.approx(0.88)
    assert kw_defaults.get("amp") == pytest.approx(0.10)

    pulse_ns = {
        "math": _math,
        "C": tok.C,
        "THREE_D_PRIMITIVE_TYPES": (),
        "is_world_3d_mob": lambda *a, **kw: False,
        "safe_ui_opacity": tok.safe_ui_opacity,
        "_is_fg_text_mobject": lambda m: False,
        "_resolve_fg_motion_targets": lambda mob, scene=None: [mob],
        "register_fg_updater": lambda scene, target, upd, kind="pulse": None,
    }
    for fn_name in ("_resolve_pulse_hex", "attach_fg_pulse"):
        mod = ast.Module(body=[sh_funcs[fn_name]], type_ignores=[])
        exec(compile(mod, "components/shot_helpers.py", "exec"), pulse_ns)

    class _PulseLeaf:
        stroke_width = 2.0
        submobjects = ()

        def __init__(self, col):
            self._col = col
            self.stroke_op = 0.90
            self.fill_op = 0.90

        def get_family(self):
            return [self]

        def get_stroke_opacity(self):
            return self.stroke_op

        def get_fill_opacity(self):
            return self.fill_op

        def get_stroke_color(self):
            return self._col

        def get_fill_color(self):
            return self._col

        def set_stroke(self, opacity=None, **_kw):
            if opacity is not None:
                self.stroke_op = float(opacity)

        def set_fill(self, opacity=None, **_kw):
            if opacity is not None:
                self.fill_op = float(opacity)

    leaf = _PulseLeaf(tok.C.GOLD)
    scene_stub = types.SimpleNamespace(animate_mode=True, camera=types.SimpleNamespace(background_color=tok.C.BG))
    upd = pulse_ns["attach_fg_pulse"](scene_stub, leaf, base_opacity=0.35, amp=0.22, freq=1.0, phase=-_math.pi / 2.0)
    upd(leaf, 0.0)
    expected_floor = tok.safe_ui_opacity(tok.C.GOLD, tok.C.BG, 0.0)
    assert leaf.stroke_op >= expected_floor - 1e-6
    assert leaf.fill_op >= expected_floor - 1e-6

    # 4. Shared RTL builders (towers_3d_rtl, fixed_slot_timeline_rtl gutter, component divider defaults >= 0.80)
    def _divider_opacities(node):
        ops = []
        for n in ast.walk(node):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "divider":
                for kw in n.keywords:
                    if (
                        kw.arg == "opacity"
                        and isinstance(kw.value, ast.Constant)
                        and isinstance(kw.value.value, (int, float))
                    ):
                        ops.append(float(kw.value.value))
        return ops

    charts_tree = repo_ast_cache.get_tree(REPO_ROOT / "components" / "charts.py")
    charts_funcs = {n.name: n for n in ast.walk(charts_tree) if isinstance(n, ast.FunctionDef)}
    assert "towers_3d_rtl" in charts_funcs
    assert any(
        isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "arrange"
        and n.args and isinstance(n.args[0], ast.Name) and n.args[0].id == "LEFT"
        for n in ast.walk(charts_funcs["towers_3d_rtl"])
    )
    tl_fn = charts_funcs["fixed_slot_timeline_rtl"]
    assert any(isinstance(n, ast.Constant) and n.value == pytest.approx(0.52) for n in ast.walk(tl_fn))
    assert all(op >= 0.80 for op in _divider_opacities(tl_fn))

    layout_tree = repo_ast_cache.get_tree(REPO_ROOT / "components" / "layout.py")
    layout_funcs = {n.name: n for n in ast.walk(layout_tree) if isinstance(n, ast.FunctionDef)}
    assert any(
        isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "tag_ui_contrast"
        for n in ast.walk(layout_funcs["divider"])
    )
    fr_fn = layout_funcs["fitted_rule"]
    fr_defaults = {
        a.arg: d.value for a, d in zip(fr_fn.args.kwonlyargs, fr_fn.args.kw_defaults) if isinstance(d, ast.Constant)
    }
    assert fr_defaults.get("opacity", 0.0) >= 0.80
    assert all(op >= 0.80 for op in _divider_opacities(layout_funcs["takeaway_strip"]))

    cards_tree = repo_ast_cache.get_tree(REPO_ROOT / "components" / "cards.py")
    cards_funcs = {n.name: n for n in ast.walk(cards_tree) if isinstance(n, ast.FunctionDef)}
    assert all(op >= 0.80 for op in _divider_opacities(cards_funcs["bottom_strip"]))

    td_tree = repo_ast_cache.get_tree(REPO_ROOT / "components" / "three_d.py")
    td_funcs = {n.name: n for n in ast.walk(td_tree) if isinstance(n, ast.FunctionDef)}
    assert all(op >= 0.80 for op in _divider_opacities(td_funcs["server_rack"]))

    # 5. _enforce_two_col_width_budget applies uniform scaling to paired portrait columns
    class _PortraitStub:
        def __init__(self, w, h):
            self.width = float(w)
            self.height = float(h)
            self.portrait_width = float(w)

        def scale_to_fit_width(self, target_w):
            ratio = float(target_w) / self.width
            self.width = float(target_w)
            self.height *= ratio

    class _ColStub:
        def __init__(self, w, portrait):
            self.width = float(w)
            self._portrait = portrait

        def get_family(self):
            return [self, self._portrait]

        def scale_by(self, factor):
            self.width *= factor
            self._portrait.scale_to_fit_width(self._portrait.width * factor)

    layout_ns = {
        "MIN_FONT_SIZE": 24,
        "fit": lambda mob, max_width=None, min_font_size=24: mob.scale_by(float(max_width) / mob.width)
        if (max_width is not None and mob.width > float(max_width))
        else mob,
    }
    for fn_name in ("_extract_column_portraits", "_enforce_two_col_width_budget"):
        mod = ast.Module(body=[layout_funcs[fn_name]], type_ignores=[])
        exec(compile(mod, "components/layout.py", "exec"), layout_ns)

    p0 = _PortraitStub(1.78, 2.67)
    p1 = _PortraitStub(1.78, 2.67)
    c0 = _ColStub(6.20, p0)
    c1 = _ColStub(5.10, p1)
    div_stub = types.SimpleNamespace(width=0.04)
    layout_ns["_enforce_two_col_width_budget"]([c0, c1], div_stub, 0.45, 11.38, False, False)
    assert p0.width == pytest.approx(p1.width, rel=1e-4)
    assert p0.height == pytest.approx(p1.height, rel=1e-4)


@pytest.mark.requires_numpy
@pytest.mark.requires_manim
def test_plinth_3d_accepts_bg_and_towers_3d_rtl_runs(np_mod):
    """plinth_3d() must accept keyword-only bg= so towers_3d_rtl(..., bg=C.BG) never raises TypeError."""
    _ = np_mod
    from components.charts import TowerSpec, towers_3d_rtl
    from components.three_d import plinth_3d
    from components.tokens import C

    p_default = plinth_3d(width=2.4, height=0.22, color=C.GOLD)
    p_with_bg = plinth_3d(width=2.4, height=0.22, color=C.GOLD, bg=C.BG)
    assert len(p_default.submobjects) >= 3
    assert len(p_with_bg.submobjects) >= 3

    grp = towers_3d_rtl([(80, "80%", C.GOLD), (40, "40%", C.TEAL)], max_value=100, spec=TowerSpec(bg=C.BG))
    assert len(grp.submobjects) >= 2


def _exec_shot_helpers(repo_ast_cache, fn_names):
    import ast
    import re
    from components import cues as cues_mod

    sh_tree = repo_ast_cache.get_tree(REPO_ROOT / "components" / "shot_helpers.py")
    sh_funcs = {n.name: n for n in ast.walk(sh_tree) if isinstance(n, ast.FunctionDef)}
    ns = {
        "re": re,
        "scene_now": cues_mod.scene_now,
        "chapter_end_time": cues_mod.chapter_end_time,
        "next_shot_boundary": cues_mod.next_shot_boundary,
        "_SHOT_OWNER_KEY_RE": re.compile(r"^([sS]\d+[a-z]?)[.:].+"),
        "_SHOT_OWNER_NAME_RE": re.compile(r"^([sS]\d+[a-z]?)(?:[^a-z]|$)"),
    }
    for name in fn_names:
        mod = ast.Module(body=[sh_funcs[name]], type_ignores=[])
        exec(compile(mod, "components/shot_helpers.py", "exec"), ns)
    return ns


def test_cued_monotonic_validation_and_ch06_bridge_cues(repo_ast_cache):
    """Verify _validate_monotonic_cued_items fails fast and CH06 s37 cues hold cleanly to 52.39s."""
    import ast
    import re
    import types
    from components import cues as cues_mod

    sh_ns = _exec_shot_helpers(
        repo_ast_cache,
        (
            "_extract_cue_shot_owner",
            "_active_shot_owner",
            "_finalize_reveal_boundary",
            "_validate_monotonic_cued_items",
        ),
    )
    sc = types.SimpleNamespace(
        _current_shot_name="S40Test",
        frame=1.0 / 60.0,
        cue_times={"s40.a": 10.0, "s40.b": 15.0, "s40.c": 20.0},
    )
    sh_ns["_validate_monotonic_cued_items"](sc, [(None, "right", "s40.a"), (None, "up", "s40.b")], motion_cue="s40.c")
    with pytest.raises(ValueError, match="S40Test"):
        sh_ns["_validate_monotonic_cued_items"](sc, [(None, "right", "s40.b"), (None, "up", "s40.a")])
    with pytest.raises(ValueError, match="S40Test"):
        sh_ns["_validate_monotonic_cued_items"](
            sc, [(None, "right", "s40.a"), (None, "up", "s40.c")], motion_cue="s40.b"
        )

    drivers_tree = repo_ast_cache.get_tree(REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters" / "drivers.py")
    key_re = re.compile(r"^(?:[sS]\d+(?:[a-z]\d?)?[.:]|rehook\.|cta\.)")
    ch06_cues = {}
    for node in drivers_tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            if re.match(r"^CH\d+_WORD_CUES$", name):
                rows = ast.literal_eval(node.value)
                for ck, _w, t_s in rows:
                    assert key_re.match(str(ck)), f"Unrecognized cue prefix in {name}: {ck!r}"
                    if name == "CH06_WORD_CUES":
                        ch06_cues[str(ck)] = float(t_s)
    sc6 = types.SimpleNamespace(now=44.54, cue_times=ch06_cues, _pending_visual_rehooks=[])
    consumed6 = {k for k, t in ch06_cues.items() if t <= 44.54 + 1e-6}
    rem6, next_end6 = sh_ns["_finalize_reveal_boundary"](sc6, consumed6, shot_prefixes={"s37."})
    assert next_end6 == pytest.approx(52.39, abs=1e-3)
    rem_keys = [k for k, _ in rem6]
    assert "s37.invention" in rem_keys and "s37.non_binding" in rem_keys
    end_t = cues_mod.chapter_end_time(
        types.SimpleNamespace(t0=0.0, audio_duration=60.0, _final_shot_outro_reserve_s=1.05)
    )
    assert end_t == pytest.approx(58.95)


def test_linear_scheduler_tail_allocator_and_gap_dispatch(repo_ast_cache):
    """Verify proportional tail allocation, inter-cue gap dispatch, and linear segment partitioning."""
    import types

    sh_ns = _exec_shot_helpers(
        repo_ast_cache,
        (
            "planned_focus_push_budget",
            "_allocate_tail_budgets",
            "_plan_mid_shot_gap_dispatch",
            "_partition_linear_segments",
        ),
    )
    b_alloc, f_alloc, h_alloc = sh_ns["_allocate_tail_budgets"](
        1.00, beats_req=1.50, focus_req=1.14, hold_req=0.85, min_beat_rt=0.20, min_focus_rt=0.20
    )
    assert b_alloc > 0.20 and f_alloc > 0.20 and abs((b_alloc + f_alloc) - 1.00) < 1e-6 and h_alloc == 0.0

    sc_gap = types.SimpleNamespace(
        now=10.0,
        cue_times={"S12:نيسان": 10.0, "S12:ألف": 14.5, "S12:اليوم": 16.0, "S13:next": 16.03},
        _active_shot_focus_push={"run_time": 0.65, "restore": True},
        camera_focus_push=lambda **_kw: {"elapsed_s": 0.5},
    )
    plan = sh_ns["_plan_mid_shot_gap_dispatch"](sc_gap, shot_id="S12", live_beats=lambda: [])
    assert plan is not None and plan["after_cue"] == "S12:نيسان"

    steps = [(object(), "grow"), (object(), "pop"), (object(), "rise"), (object(), "write")]
    segs, idx = sh_ns["_partition_linear_segments"](steps, [("s92.a", 1.0)], 0, {"s92.a": 1.0})
    assert idx == 1 and len(segs) == 1 and segs[0][0] == "s92.a" and len(segs[0][1]) == 4






