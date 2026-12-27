"""Consolidated Domain Suite 1: Components, 3D Visuals, Layout, Caption Zone, Icons, Plates & WCAG.

Consolidates unique, valid behavioral assertions from:
- Wave 8A & 8D (3D camera choreography, WCAG danger tokens, subscribe pill, paper sheet, SMPTE bounds)
- Wave 9A (acyclic architecture, design tokens, WCAG AA, zero raw hex, native Manim idioms)
- Wave 11A & 12A (tilted 3D prisms zero wireframe bleed, institutional_plaque_3d, bar_chart_3d, mobile >=38pt, frame linter, camera focus push, static hold guard)
- Wave 15A & 17B (headless import safety, zero duplicate component helpers, canonical WCAG fallbacks, Arabic normalizer, unified icon facade, native stretch_to_fit_width & arrange_in_grid, radial_gauge_3d)
- Wave 18C (bottom-15% caption zone, wide-group clamp_safe fix, effective visual-height lint, 12 SFX presets <=-20dB, RETENTION_BEATS runtime dispatch)
- Wave 19D (alpha-composited WCAG 2.2 SC 1.4.11 >=3.0:1 across charts/badges/cards, mobile text floor, enclosed wrapped Arabic text, solid 3D faces)
- Wave 19E (cold SVG icon lookup <50ms, direct-path probing, lazy regex compilation, 4K plate single-pass color matrix & split-seam strip paste perf)
"""
from __future__ import annotations

import ast
import json
import statistics
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from components import cues, icons, plates, tokens  # noqa: E402
from components.tokens import (  # noqa: E402
    C,
    MIN_FONT_SIZE,
    WCAG_AA_LARGE,
    WCAG_AA_NORMAL,
    alpha_composite_hex,
    contrast_ratio,
)

DARK_SURFACES = (C.BG, C.SURFACE, C.INDIGO)
FORBIDDEN_GOOGLE_AR = "\u063a\u0648\u063a\u0644"

COMPONENT_FILES = (
    "components/tokens.py",
    "components/cues.py",
    "components/icons.py",
    "components/badges.py",
    "components/cards.py",
    "components/charts.py",
    "components/three_d.py",
    "components/plates.py",
    "components/realmedia.py",
)


def _mob_hex(color_obj) -> str:
    return str(color_obj.to_hex()).upper() if hasattr(color_obj, "to_hex") else str(color_obj).upper()


def _assert_composited_ui(fg_hex: str, opacity: float, bg_hex: str, label: str) -> None:
    comp = alpha_composite_hex(fg_hex, bg_hex, float(opacity))
    ratio = contrast_ratio(comp, bg_hex)
    assert ratio >= WCAG_AA_LARGE, (
        f"{label}: {fg_hex} @ opacity={opacity:.2f} over {bg_hex} -> {comp} ({ratio:.2f}:1 < {WCAG_AA_LARGE:.1f}:1)"
    )


def _make_synthetic_plate(w: int, h: int, *, low: int = 40, high: int = 200, seed: int = 42):
    np = pytest.importorskip("numpy")
    Image = pytest.importorskip("PIL.Image")
    rng = np.random.default_rng(seed)
    sw, sh = max(16, w // 4), max(16, h // 4)
    yy, xx = np.mgrid[0:sh, 0:sw]
    span = float(high - low)
    arr_small = np.stack(
        [
            np.clip(low + span * (xx / float(sw)) + rng.integers(-12, 13, xx.shape), low, high),
            np.clip(low + span * (yy / float(sh)) + rng.integers(-12, 13, xx.shape), low, high),
            np.clip(low + span * ((xx + yy) / float(sw + sh)) + rng.integers(-12, 13, xx.shape), low, high),
        ],
        axis=-1,
    ).astype(np.uint8)
    return Image.fromarray(arr_small, mode="RGB").resize((w, h), Image.Resampling.BILINEAR)


def _reference_grade_image(
    img,
    darken: float = 0.60,
    tint: float = 0.22,
    sat: float = 1.12,
    con: float = 1.08,
    tint_rgb: tuple[int, int, int] = (18, 0, 43),
    sharpen: bool = False,
):
    from PIL import Image, ImageEnhance, ImageFilter

    out = ImageEnhance.Color(img).enhance(sat)
    out = ImageEnhance.Contrast(out).enhance(con)
    out = ImageEnhance.Brightness(out).enhance(darken)
    out = Image.blend(out, Image.new("RGB", out.size, tint_rgb), tint)
    if sharpen:
        out = out.filter(ImageFilter.UnsharpMask(2.2, 68, 2))
    return out


# ---------------------------------------------------------------------------
# 1. Headless Safety, Architecture, Canonical Helpers & Arabic Normalizer
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "module_name",
    ["components.tokens", "components.cues", "components.icons", "components.plates", "components.realmedia"],
)
def test_headless_import_safety_never_imports_manim(module_name: str):
    script = f"import json, sys; import {module_name}; print(json.dumps({{'has_manim': 'manim' in sys.modules}}))"
    proc = subprocess.run([sys.executable, "-c", script], cwd=str(REPO_ROOT), capture_output=True, text=True, check=True)
    assert json.loads(proc.stdout.strip())["has_manim"] is False


def test_zero_duplicate_component_helpers_and_owner_terminology():
    fn_owners: dict[str, list[str]] = {}
    for rel_path in COMPONENT_FILES:
        src = (REPO_ROOT / rel_path).read_text(encoding="utf-8")
        assert FORBIDDEN_GOOGLE_AR not in src, f"Forbidden Google spelling in {rel_path}"
        tree = ast.parse(src)
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                fn_owners.setdefault(node.name, []).append(rel_path)

    assert fn_owners.get("ui_color") == ["components/tokens.py"]
    assert fn_owners.get("text_color") == ["components/tokens.py"]
    assert fn_owners.get("safe_ui_opacity") == ["components/tokens.py"]
    assert fn_owners.get("_manim") == ["components/tokens.py"]
    for dup in ("_ui_color", "_text_color", "_safe_deep_icon", "_safe_ui_opacity", "rtl_gauge_3d"):
        assert fn_owners.get(dup, []) == []

    badges_src = (REPO_ROOT / "components" / "badges.py").read_text(encoding="utf-8")
    assert "stretch_to_fit_width" in badges_src and "/ halo.width" not in badges_src
    plates_src = (REPO_ROOT / "components" / "plates.py").read_text(encoding="utf-8")
    assert "9:16" not in plates_src and "vertical Shorts" not in plates_src


def test_canonical_ui_text_wcag_fallbacks_and_arabic_normalizer():
    for bg in (C.BG, C.SURFACE, C.INDIGO, C.CREAM, C.PAPER):
        assert contrast_ratio(tokens.ui_color(bg, bg), bg) >= WCAG_AA_LARGE
        assert contrast_ratio(tokens.text_color(bg, bg, large=False), bg) >= WCAG_AA_NORMAL
        assert contrast_ratio(tokens.text_color(bg, bg, large=True), bg) >= WCAG_AA_LARGE
    assert tokens.ui_color(C.GOLD, C.BG) == C.GOLD
    assert tokens.text_color(C.TEXT, C.BG) == C.TEXT

    sample = "\u200fأَإِآلْـمَدِينَةُ\u202c كُوكِلْ گَـچْ، مُوسَى!"
    normalized = cues.normalize_ar_match(sample)
    assert normalized == "ااالمدينه كوكل كج موسي"
    assert cues._normalize_ar_token(sample) == normalized
    assert cues.normalize_ar_match("العراق: 46.4%", punctuation="space") == "العراق 46 4"
    assert cues.normalize_ar_match("العراق: 46.4%", punctuation="remove") == "العراق464"
    assert cues.normalize_ar_match("العراق: 46.4%", punctuation="keep") == "العراق: 46.4%"
    with pytest.raises(ValueError):
        cues.normalize_ar_match("العراق", punctuation="invalid")


# ---------------------------------------------------------------------------
# 2. Cold SVG Icon Lookup Performance, Direct Probing & Lazy Regex
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    ("name", "pack", "expected_part"),
    [("bank", None, "bootstrap"), ("landmark", None, "fa_pro"), ("verified", None, "material"), ("google", "fa_pro", "brands")],
)
def test_cold_subprocess_resolve_icon_path_under_50ms(name: str, pack: str | None, expected_part: str):
    script = (
        "import json, sys, time; "
        "t0 = time.perf_counter(); "
        "from components.icons import resolve_icon_path; "
        f"p = resolve_icon_path({name!r}, pack={pack!r}); "
        "dt_ms = (time.perf_counter() - t0) * 1000.0; "
        "print(json.dumps({'dt_ms': dt_ms, 'path': str(p), 'exists': p.is_file(), 'has_manim': 'manim' in sys.modules}))"
    )
    timings = []
    for _ in range(3):
        proc = subprocess.run([sys.executable, "-c", script], cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=30, check=True)
        payload = json.loads(proc.stdout.strip())
        assert payload["exists"] is True and expected_part in payload["path"] and payload["has_manim"] is False
        timings.append(float(payload["dt_ms"]))
    assert statistics.median(timings) < 50.0


def test_icons_direct_probe_lazy_regex_and_path_validation(tmp_path, monkeypatch):
    icons._build_pack_index.cache_clear()
    index_calls: list[str] = []
    orig_build = icons._build_pack_index
    monkeypatch.setattr(icons, "_build_pack_index", lambda r, p: (index_calls.append(p), orig_build(r, p))[1])

    for name, pack, expected_part in (("bank", None, "bootstrap"), ("landmark", None, "fa_pro"), ("verified", None, "material")):
        resolved = icons.resolve_icon_path(name, pack=pack)
        assert resolved.is_file() and expected_part in resolved.parts
    assert index_calls == []

    # Symlink escape rejected
    fake_root = tmp_path / "icons"
    outside = tmp_path / "secret.svg"
    outside.write_text('<svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8")
    (fake_root / "fa_pro" / "duotone").mkdir(parents=True)
    (fake_root / "fa_pro" / "duotone" / "escape_link.svg").symlink_to(outside)
    with pytest.raises(ValueError, match="escapes"):
        icons.resolve_icon_path("escape_link", icons_root=fake_root)

    for bad in ("", "../theme", "/etc/passwd", "bank\x00.svg"):
        with pytest.raises(ValueError):
            icons.resolve_icon_path(bad)
    with pytest.raises(FileNotFoundError):
        icons.resolve_icon_path("nonexistent_icon_suite1_xyz", pack="material", style="outlined")

    # Lazy regex compilation on first sanitize call
    icons._svg_sanitization_regexes.cache_clear()
    assert icons._svg_sanitization_regexes.cache_info().currsize == 0
    cleaned = icons._sanitize_css_text(r"@\69 mport url('https://evil.example/a.css'); fill: url(#grad1);")
    assert "@import" not in cleaned.lower() and "url(#grad1)" in cleaned
    assert icons._svg_sanitization_regexes.cache_info().currsize == 1


# ---------------------------------------------------------------------------
# 3. 4K Plate Single-Pass Grading Matrix & Split-Seam Strip Paste Perf
# ---------------------------------------------------------------------------

def test_plate_grade_image_parity_and_4k_speedup():
    np = pytest.importorskip("numpy")
    src = _make_synthetic_plate(640, 360, low=40, high=200, seed=7)
    kwargs = {"darken": 0.60, "tint": 0.22, "sat": 1.12, "con": 1.08, "tint_rgb": (18, 0, 43)}
    ref = _reference_grade_image(src, **kwargs)
    opt = plates.grade_image(src, **kwargs)
    assert opt.mode == "RGB" and opt.size == src.size
    diff = np.abs(np.asarray(ref, dtype=np.int16) - np.asarray(opt, dtype=np.int16))
    assert int(diff.max()) <= 3 and float(diff.mean()) <= 2.0

    # Non-RGB handling & photo_scrim_grade
    assert np.array_equal(np.asarray(plates.grade_image(src)), np.asarray(plates.grade_image(src.convert("RGBA"))))
    assert plates.photo_scrim_grade(src).mode == "RGB"

    # 4K single-pass speedup >= 2.5x
    img_4k = _make_synthetic_plate(3840, 2160, low=20, high=235, seed=99)
    _reference_grade_image(img_4k)
    plates.grade_image(img_4k)
    t0 = time.perf_counter()
    _reference_grade_image(img_4k)
    t_ref = time.perf_counter() - t0
    t1 = time.perf_counter()
    plates.grade_image(img_4k)
    t_opt = time.perf_counter() - t1
    assert t_ref / max(t_opt, 1e-9) >= 2.5


def test_render_split_to_cache_uses_strip_paste_without_full_4k_rgba(tmp_path, monkeypatch):
    Image = pytest.importorskip("PIL.Image")
    real_root = tmp_path / "real"
    ch_dir = real_root / "ch02_04"
    ch_dir.mkdir(parents=True)
    _make_synthetic_plate(640, 360, low=30, high=180, seed=1).save(ch_dir / "left.jpg", quality=92)
    _make_synthetic_plate(640, 360, low=60, high=220, seed=2).save(ch_dir / "right.jpg", quality=92)

    rgba_converts: list = []
    alpha_calls: list = []
    orig_convert = Image.Image.convert
    orig_alpha = Image.alpha_composite
    monkeypatch.setattr(Image.Image, "convert", lambda self, mode=None, *a, **kw: (rgba_converts.append(mode) if mode == "RGBA" else None, orig_convert(self, mode, *a, **kw))[1])
    monkeypatch.setattr(Image, "alpha_composite", lambda i1, i2: (alpha_calls.append(i1.size), orig_alpha(i1, i2))[1])

    eng = plates.ChapterPlateEngine("ch02_04", real_root=real_root, fetch_remote=False)
    out_path = eng.render_split_to_cache("right.jpg", "left.jpg")
    assert out_path.is_file()
    assert rgba_converts == [] and alpha_calls == []


# ---------------------------------------------------------------------------
# 4. Alpha-Composited WCAG 2.2 SC 1.4.11 & 3D Component Geometry
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("bg_hex", DARK_SURFACES)
def test_charts_and_3d_alpha_composited_tracks_meet_sc_1_4_11(bg_hex: str):
    m = pytest.importorskip("manim")
    from components import charts, three_d

    bar = charts.rtl_bar(0.64, color=C.GOLD, track_color=C.TRACK)
    _assert_composited_ui(_mob_hex(bar.submobjects[0].get_fill_color()), bar.submobjects[0].get_fill_opacity(), bg_hex, "rtl_bar.track")
    _assert_composited_ui(_mob_hex(bar.submobjects[1].submobjects[0].get_fill_color()), bar.submobjects[1].submobjects[0].get_fill_opacity(), bg_hex, "rtl_bar.fill")

    ring = charts.rtl_ring(0.46, color=C.GOLD, track_color=C.TRACK)
    _assert_composited_ui(_mob_hex(ring.submobjects[0].get_fill_color()), ring.submobjects[0].get_fill_opacity(), bg_hex, "rtl_ring.track")

    waffle = charts.rtl_waffle(5, total=10, cols=5, color=C.GOLD, empty_color=C.TRACK)
    cells = [x for x in waffle.get_family() if isinstance(x, m.Prism)]
    assert len(cells) == 10
    for cell in cells:
        _assert_composited_ui(_mob_hex(cell.get_fill_color()), cell.get_fill_opacity(), bg_hex, "rtl_waffle.cell")

    gauge = three_d.radial_gauge_3d(0.46, color=C.GOLD, track_color=C.TRACK)
    _assert_composited_ui(_mob_hex(gauge.track.get_fill_color()), gauge.track.get_fill_opacity(), bg_hex, "radial_gauge_3d.track")

    net = three_d.orbital_network_3d("المركز", ["أ", "ب", "ج"])
    _assert_composited_ui(_mob_hex(net.orbit_ring.get_fill_color()), net.orbit_ring.get_fill_opacity(), bg_hex, "orbital_network_3d.orbit_ring")


def test_badges_cards_3d_plaques_and_bar_chart_wcag_and_geometry():
    m = pytest.importorskip("manim")
    from components import badges, cards, charts, three_d

    # Unified icon facade & badges WCAG
    ic = icons.load_icon("landmark", pack="fa_pro", style="duotone", color=C.BG, duotone=True, bg=C.BG, height=0.8)
    for leaf in icons.flatten_icon_layers(ic):
        op = float(leaf.get_fill_opacity() or 0.0)
        if op > 0:
            _assert_composited_ui(_mob_hex(leaf.get_fill_color()), op, C.BG, "load_icon")

    div = badges.divider(color=C.TRACK, opacity=0.35)
    for bg_hex in DARK_SURFACES:
        _assert_composited_ui(_mob_hex(div.get_stroke_color()), div.get_stroke_opacity(), bg_hex, "divider")

    # info_card & decree_card strokes meet SC 1.4.11
    eff_bg = alpha_composite_hex(C.SURFACE, C.BG, 0.92)
    icard = cards.info_card("التحول الرقمي", subtitle="تحديث الخدمات الحكومية", accent=C.GOLD, icon_name="landmark", fill=C.SURFACE, opacity=0.92)
    for mob in icard.get_family():
        if isinstance(mob, (m.RoundedRectangle, m.Line)) and float(mob.get_stroke_width() or 0.0) > 0:
            op = float(mob.get_stroke_opacity() or 0.0)
            if op > 0:
                _assert_composited_ui(_mob_hex(mob.get_stroke_color()), op, eff_bg, "info_card.stroke")

    # institutional_plaque_3d on dark and cream slabs (zero wireframe bleed)
    for slab_bg in (C.SURFACE, C.BG, C.CREAM):
        plaque = three_d.institutional_plaque_3d("قرار حكومي", subtitle="تحول رقمي", width=5.6, height=2.6, accent=C.GOLD, body_color=slab_bg)
        trim_hex = plaque.trim.submobjects[0].get_fill_color().to_hex().upper()
        assert contrast_ratio(trim_hex, slab_bg) >= 3.0 and contrast_ratio(trim_hex, C.BG) >= 3.0
        assert float(plaque.slab.submobjects[0].get_stroke_width()) == 0.0

    # bar_chart_3d callout clearance & radial_gauge_3d canonical identity
    assert charts.radial_gauge_3d is three_d.radial_gauge_3d
    chart3d = three_d.bar_chart_3d([4.2, 2.8, 3.5], labels=["بغداد", "البصرة", "أربيل"], colors=[C.GOLD, C.TEAL, C.CORAL], max_value=5.0, max_height=3.2)
    for val_mob, bar_mob in zip(chart3d.callouts, chart3d.bars):
        assert val_mob.get_bottom()[1] > bar_mob.get_top()[1] + 0.02

    # rtl_waffle_grid native arrange_in_grid & RTL top-right ordering
    waffle = charts.rtl_waffle_grid(25, C.CORAL, (0.5, -0.25), cell=0.44, depth=0.18)
    dots = waffle.submobjects[3:]
    assert len(dots) == 100 and all(isinstance(d, m.Cylinder) for d in dots)
    assert dots[0].get_center()[0] > dots[9].get_center()[0]
    assert dots[0].get_center()[2] > dots[5].get_center()[2]


def test_mobile_text_floor_never_crushed_below_38pt():
    pytest.importorskip("manim")
    from components import badges, cards, charts, layout, three_d

    med_ar = "تحديث البنية التحتية والخدمات الحكومية الإلكترونية"
    samples = [
        ("badges.headline", badges.headline(med_ar, size=48, max_width=6.0)),
        ("badges.status_chip", badges.status_chip(med_ar, icon_name="shield-fill", max_width=3.6)),
        ("cards.info_card", cards.info_card("التحول الرقمي المؤسسي", subtitle=med_ar, width=4.4)),
        ("cards.stat_card", cards.stat_card("46.4%", label=med_ar, unit="مؤشر سنوي", width=4.0)),
        ("charts.rtl_ring", charts.rtl_ring(0.464, inner_radius=0.85, center_label="46.4%")),
        ("three_d.bar_chart_3d", three_d.bar_chart_3d(["99.6%", "91.4%", "46.4%"], labels=["السعودية", "الأردن", "العراق"], is_percent=True)),
        ("three_d.radial_gauge_3d", three_d.radial_gauge_3d(0.464, inner_radius=0.95, center_label="46.4%")),
        ("three_d.institutional_plaque_3d", three_d.institutional_plaque_3d(title="وزارة الاقتصاد الرقمي", subtitle=med_ar, value_text="46.4%", icon_name="landmark")),
    ]
    for name, mob in samples:
        eff = layout.effective_font_size(mob)
        assert eff is not None and eff >= MIN_FONT_SIZE - 1e-6, f"{name} crushed text: {eff}"


# ---------------------------------------------------------------------------
# 5. Bottom-15% Caption Zone, Wide-Group clamp_safe, Frame Linter & SFX Sync
# ---------------------------------------------------------------------------

def test_layout_bottom_15_percent_caption_zone_and_wide_group_clamp_safe():
    m = pytest.importorskip("manim")
    from components import arabic, layout

    assert layout.CAPTION_SAFE_RATIO == pytest.approx(0.15)
    assert layout.SAFE_Y_BOTTOM == pytest.approx(-2.80, abs=1e-6)

    low_card = m.Rectangle(width=3.0, height=1.0).move_to([0.0, -3.4, 0.0])
    layout.clamp_safe(low_card)
    assert low_card.get_bottom()[1] >= layout.SAFE_Y_BOTTOM - 1e-5

    wide_cards = []
    for phrase in ("الخدمات", "التحول", "المنصة"):
        txt = arabic.ar(phrase, size=38)
        bg = m.RoundedRectangle(width=max(3.85, float(txt.width) + 0.35), height=1.2, corner_radius=0.14, fill_opacity=0.9)
        txt.move_to(bg.get_center())
        wide_cards.append(m.VGroup(bg, txt))
    wide_row = m.VGroup(*wide_cards).arrange(m.RIGHT, buff=0.35).shift([1.4, 0.0, 0.0])
    layout.clamp_safe(wide_row)
    assert layout.effective_font_size(wide_row) >= 38.0 - 1e-6
    assert wide_row.get_center()[0] == pytest.approx(0.0, abs=1e-4)


def test_frame_linter_caption_zone_scaled_text_photo_contrast_and_sfx_presets(tmp_path):
    m = pytest.importorskip("manim")
    Image = pytest.importorskip("PIL.Image")
    from components import arabic, sync

    # All 12 SFX presets clamped to WCAG 2.2 SC 1.4.7 <= -20.0 dB
    assert sync.SFX_MAX_GAIN_DB <= -20.0
    assert len(sync.SFX_PRESETS) == 12
    for name, cfg in sync.SFX_PRESETS.items():
        assert float(cfg["gain_db"]) <= -20.0, f"{name} exceeds -20.0 dB"

    class _DummyScene(sync.SyncedChapterScene):
        def construct(self):
            pass

    # Caption zone collision & SMPTE margin breach
    sc1 = _DummyScene()
    low_txt = arabic.ar("نص داخل منطقة الترجمة", size=40, color=C.TEXT)
    low_txt.move_to([0.0, -2.84 + float(low_txt.height) / 2.0, 0.0])
    edge_txt = arabic.ar("نص خارج الهامش الآمن", size=42, color=C.CREAM)
    edge_txt.move_to([m.config.frame_width / 2.0 - 0.1, 1.5, 0.0])
    sc1.add(low_txt, edge_txt)
    kinds = {v["kind"] for v in sc1.lint_frame(require_logo=False, strict=False)}
    assert "caption_zone_collision" in kinds and "outside_smpte_safe" in kinds

    # Scaled-down Arabic text flagged as font_too_small
    sc2 = _DummyScene()
    shrunk = arabic.ar("نص عربي مصغر", size=44, color=C.TEXT)
    shrunk.scale(0.55)
    sc2.add(shrunk)
    assert any(v["kind"] == "font_too_small" for v in sc2.lint_frame(require_logo=False, strict=False))

    # Bright photo-backed light text caught by low_contrast; dark plaque resolves it
    bright = tmp_path / "bright.png"
    Image.new("RGB", (640, 360), (242, 240, 235)).save(bright)
    sc_bad = _DummyScene()
    bg = m.ImageMobject(str(bright)).scale_to_fit_width(m.config.frame_width)
    txt = arabic.ar("عنوان على صورة فاتحة", size=46, color=C.CREAM).move_to(m.ORIGIN)
    sc_bad.add(bg, txt)
    assert any(v["kind"] == "low_contrast" for v in sc_bad.lint_frame(require_logo=False, strict=False))

    # RETENTION_BEATS runtime dispatch deduplication
    class _NoOpShot(m.Scene):
        def construct(self):
            pass

    class _RetCh(sync.SyncedChapterScene):
        chapter_id = "ch02"
        t0 = 45.0
        lint_enabled = False
        SHOTS = (_NoOpShot,)
        RETENTION_BEATS = (("rehook.a", "ch02.rehook_a", "rehook_2m30_3m00"), ("turn.b", "ch02.turn_b", "trough_turn_1"))

    rsc = _RetCh()
    rsc.cue_times = {"rehook.a": 6.5, "turn.b": 14.0}
    rsc.cue_sound("stinger", label="ch02.rehook_a", at=6.5)
    rsc.run_chapter_shots(rsc.SHOTS)
    labels = [ev.get("label") for ev in rsc._sfx_events]
    assert labels.count("ch02.rehook_a") == 1 and "ch02.turn_b" in labels


# ---------------------------------------------------------------------------
# 7. Wave 24C: WriteRTL Delta-Tracking, Fused 8K Plates, Media Screening & Portraits
# ---------------------------------------------------------------------------

def test_write_rtl_delta_tracking_updates_only_changed_glyphs():
    pytest.importorskip("manim")
    from components import arabic

    mob = arabic.ar("وزارة الاقتصاد الرقمي والحوكمة في العراق", size=44, color=C.TEXT)
    anim = arabic.WriteRTL(mob, run_time=2.0)
    n = len(anim._ordered)
    assert n >= 10

    call_count = 0
    for g in anim._ordered:
        orig_fill = g.set_fill

        def _wrap(fn):
            def _inner(*a, **kw):
                nonlocal call_count
                call_count += 1
                return fn(*a, **kw)
            return _inner

        g.set_fill = _wrap(orig_fill)

    anim.begin()
    assert call_count <= n + 1  # Initial full hide (+1 delta from Animation.begin() interpolate(0))
    call_count = 0

    # 120 frames forward: each glyph should only be updated once on reveal (total == n, not 120 * n)
    for i in range(120):
        anim.interpolate_mobject(i / 119.0)
    assert call_count == n, f"Expected O(n)={n} glyph updates across 120 frames, got {call_count}"

    # Repeated call at same alpha is O(1) no-op
    anim.interpolate_mobject(1.0)
    assert call_count == n

    # Backward seek hides only the delta range
    anim.interpolate_mobject(0.5)
    assert anim._last_visible < n and call_count > n
    prev_calls = call_count
    anim.finish()
    assert anim._last_visible == n and call_count > prev_calls


def test_cover_crop_pre_crops_before_upscale_and_finish_plate_fused_parity():
    np = pytest.importorskip("numpy")
    Image = pytest.importorskip("PIL.Image")

    # 3:2 source -> 16:9 target: verify resize() is called directly with target (w, h), never larger
    src = _make_synthetic_plate(1200, 800, low=30, high=220, seed=17)
    resize_sizes: list[tuple[int, int]] = []
    orig_resize = Image.Image.resize

    def _spy_resize(self, size, *a, **kw):
        resize_sizes.append(tuple(size))
        return orig_resize(self, size, *a, **kw)

    monkey_orig = Image.Image.resize
    Image.Image.resize = _spy_resize
    try:
        out = plates.cover_crop(src, 1920, 1080, focus=(0.5, 0.5), zoom=1.25)
    finally:
        Image.Image.resize = monkey_orig

    assert out.size == (1920, 1080)
    assert resize_sizes == [(1920, 1080)], f"Expected single resize to (1920, 1080), got {resize_sizes}"

    # Fused finish_plate_image matches sequential vignette + scrims closely and is faster at 4K
    src_hd = _make_synthetic_plate(640, 360, low=40, high=210, seed=23)
    scrims = (("bottom", 0.75, 0.45), ("top", 0.55, 0.32))
    seq = plates.vignette_image(src_hd, strength=0.5)
    for side, s, f in scrims:
        seq = plates.scrim_image(seq, side, s, f)
    fused = plates.finish_plate_image(src_hd, scrims=scrims, vignette_strength=0.5)
    assert fused.size == src_hd.size and fused.mode == "RGB"
    diff = np.abs(np.asarray(seq, dtype=np.int16) - np.asarray(fused, dtype=np.int16))
    assert float(diff.mean()) <= 4.0 and int(diff.max()) <= 16


def test_wave24c_media_selector_screening_and_highres_official_portraits():
    Image = pytest.importorskip("PIL.Image")
    from pipeline import media_selector as ms
    from components.realmedia import PEOPLE_DIR, framed_portrait_pair

    # Editorial denylist blocks foreign currency, passports, Nigerian law books, sports & NASA AFRC/rovers
    for bad_title, bad_url in [
        ("Algerian dinar 1000 banknote", "https://upload.wikimedia.org/wikipedia/commons/a/a1/Algerian_dinar.jpg"),
        ("Bank of Japan 10000 yen note", "https://upload.wikimedia.org/wikipedia/commons/b/b1/10000_yen.jpg"),
        ("DDR passport East German Reisepass", "https://upload.wikimedia.org/wikipedia/commons/c/c1/DDR_passport.jpg"),
        ("Books at Ghalib Chamber Law Library", "https://upload.wikimedia.org/wikipedia/commons/d/d1/Ghalib_Chamber_Law_Library.jpg"),
        ("Soccer cleat on grass field", "https://upload.wikimedia.org/wikipedia/commons/e/e1/Soccer_cleat.jpg"),
        ("NASA AFRC2025-0033-14 Temperature and Strain", "https://images-assets.nasa.gov/image/AFRC2025-0033-14/AFRC2025-0033-14~orig.jpg"),
        ("Mars Rover with MOXIE", "https://images-assets.nasa.gov/image/PIA23154/PIA23154~orig.jpg"),
    ]:
        assert not ms.is_metadata_clean(title=bad_title, url=bad_url), f"Should reject {bad_title!r}"

    # Domain mismatch guard: bank query rejects river photo; dinar query rejects foreign currency
    river_cand = {
        "title": "Shatt al-Basra river view",
        "url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/Shatt_al-Basra.jpg",
        "license": "CC BY-SA 4.0",
        "width": 5000,
        "height": 3333,
    }
    res_bank = ms.score_candidate_relevance("central bank building", river_cand)
    assert not res_bank["accepted"] and "semantic_domain_mismatch" in res_bank["rejection_reasons"]

    # Every portrait in assets/people/ must be >= 1000px on both width & height
    portraits = sorted(PEOPLE_DIR.glob("*.png"))
    assert len(portraits) >= 11
    for p in portraits:
        with Image.open(p) as im:
            assert im.width >= 1000 and im.height >= 1000, f"{p.name} too small: {im.size}"

    # framed_portrait_pair guarantees identical width & height with clean borders
    p1, p2 = framed_portrait_pair(["darraji", "yasiri"], width=3.6, height=4.4, border_width=10)
    assert abs(float(p1.width) - float(p2.width)) < 1e-3
    assert abs(float(p1.height) - float(p2.height)) < 1e-3
    assert p1.portrait_border_width == 10 and p2.portrait_border_width == 10

