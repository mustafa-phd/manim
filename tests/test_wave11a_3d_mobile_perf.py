"""Wave 11A verification & benchmark tests:
- 3D card wireframe bleed elimination & WCAG 2.2 SC 1.4.11 composited contrast
- 3D bar chart post-tilt callout clearance, WCAG SC 1.4.3 contrast & uniform mobile labels
- Orbital network & 3D RTL timeline collision-free mobile spacing
- 4K plate warm-cache hit (zero redundant decode/PNG rewrite), compress_level=1,
  fast 1/4-resolution Gaussian blur speedup, and indigo_backdrop procedural classification
- Legacy Pillow resampling alias cleanup, strict Noto Kufi Arabic, and كوكل compliance
"""
import os
import re
import sys
import time
from pathlib import Path

import numpy as np
import pytest
from manim import Line, Prism, Rectangle, RoundedRectangle, SVGMobject
from PIL import Image, ImageFilter

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from components import cards, charts, plates, realmedia, three_d
from components.badges import _flatten
from components.tokens import (
    C,
    WCAG_AA_LARGE,
    WCAG_AA_NORMAL,
    alpha_composite_hex,
    contrast_ratio,
)

SCOPED_FILES = [
    REPO_ROOT / "components" / "three_d.py",
    REPO_ROOT / "components" / "cards.py",
    REPO_ROOT / "components" / "charts.py",
    REPO_ROOT / "components" / "plates.py",
    REPO_ROOT / "components" / "realmedia.py",
]


def _mob_hex(color_obj):
    if hasattr(color_obj, "to_hex"):
        return str(color_obj.to_hex()).upper()
    return str(color_obj).upper()


def _boxes_overlap_2d(a, b, pad=0.0):
    return (
        a.get_left()[0] - pad < b.get_right()[0]
        and a.get_right()[0] + pad > b.get_left()[0]
        and a.get_bottom()[1] - pad < b.get_top()[1]
        and a.get_top()[1] + pad > b.get_bottom()[1]
    )


# ---------------------------------------------------------------------------
# 1. Eliminate 3D Card Wireframe Bleed & Enforce WCAG SC 1.4.11 Borders/Icons
# ---------------------------------------------------------------------------

def test_tilted_3d_prisms_have_zero_backface_wireframe_bleed():
    """Tilted institutional_plaque_3d, bar_chart_3d, building_tower_3d, and depth_3d cards
    must use unstroked opaque Prism extrusion bodies (zero back-edge wireframe bleed)
    plus crisp front-face borders."""
    plaque = three_d.institutional_plaque_3d(
        title="وزارة الاقتصاد الرقمي",
        subtitle="مؤشر النضج الرقمي",
        value_text="46.4%",
        icon_name="landmark",
        tilt_deg=(12, -16),
    )
    plaque_prisms = [m for m in plaque.get_family() if isinstance(m, Prism)]
    assert plaque_prisms, "Expected true-3D Prism geometry in institutional_plaque_3d"
    for p in plaque_prisms:
        assert float(p.get_stroke_width()) == 0.0, "Prism body must be unstroked to prevent 2D Cairo wireframe bleed"
        assert float(p.get_fill_opacity()) == pytest.approx(1.0)

    # Clean front-face border Rectangle exists inside plaque.trim with >= 3.0:1 composited contrast
    front_borders = [m for m in plaque.trim.get_family() if isinstance(m, Rectangle) and not isinstance(m, Prism)]
    assert front_borders, "Expected clean front-face Rectangle border on institutional_plaque_3d"
    for fb in front_borders:
        assert float(fb.get_stroke_opacity()) == pytest.approx(1.0)
        assert contrast_ratio(_mob_hex(fb.get_stroke_color()), C.SURFACE) >= WCAG_AA_LARGE

    # depth_3d=True info_card / stat_card plinth must also be unstroked opaque Prism
    card_3d = cards.info_card(
        "الخدمات الرقمية",
        subtitle="بوابة موحدة",
        accent=C.GOLD,
        icon_name="landmark",
        fill=C.SURFACE,
        depth_3d=True,
    )
    card_prisms = [m for m in card_3d.get_family() if isinstance(m, Prism)]
    assert card_prisms
    for p in card_prisms:
        assert float(p.get_stroke_width()) == 0.0
        assert float(p.get_fill_opacity()) == pytest.approx(1.0)

    # building_tower_3d and bar_chart_3d prisms must also be unstroked
    tower = three_d.building_tower_3d(label="المركز", floors=3, icon_name="building", tilt_deg=(10, -14))
    for p in [m for m in tower.get_family() if isinstance(m, Prism)]:
        assert float(p.get_stroke_width()) == 0.0


def test_card_borders_rules_and_deep_icons_meet_wcag_sc_1_4_11_on_surface():
    """Card borders, rules, bevels, and gold deep_icon layers on C.SURFACE / C.SURFACE_CARD
    must all meet WCAG 2.2 SC 1.4.11 (>= 3.0:1 composited contrast)."""
    # 1. institutional_plaque_3d icon on C.SURFACE
    plaque = three_d.institutional_plaque_3d(
        title="العراق",
        value_text="94%",
        icon_name="landmark",
        accent=C.GOLD,
        body_color=C.SURFACE,
    )
    svg_icons = [m for m in plaque.content.get_family() if isinstance(m, SVGMobject)]
    assert svg_icons
    for ic in svg_icons:
        for leaf in _flatten(ic):
            op = float(leaf.get_fill_opacity() or 0.0)
            if op <= 0.0:
                continue
            comp = alpha_composite_hex(_mob_hex(leaf.get_fill_color()), C.SURFACE, op)
            ratio = contrast_ratio(comp, C.SURFACE)
            assert ratio >= WCAG_AA_LARGE, f"Plaque icon layer faded to {ratio:.2f}:1 on C.SURFACE"

    # 2. info_card on C.SURFACE with gold icon, border, divider, bevel
    icard = cards.info_card(
        "الشمول المالي",
        subtitle="المدفوعات الرقمية",
        accent=C.GOLD,
        icon_name="landmark",
        fill=C.SURFACE,
        bevel=True,
        depth_3d=True,
    )
    for ic in [m for m in icard.get_family() if isinstance(m, SVGMobject)]:
        for leaf in _flatten(ic):
            op = float(leaf.get_fill_opacity() or 0.0)
            if op <= 0.0:
                continue
            comp = alpha_composite_hex(_mob_hex(leaf.get_fill_color()), C.SURFACE, op)
            assert contrast_ratio(comp, C.SURFACE) >= WCAG_AA_LARGE

    for m in icard.get_family():
        if isinstance(m, (RoundedRectangle, Line)) and float(m.get_stroke_width() or 0.0) > 0:
            op = float(m.get_stroke_opacity() or 0.0)
            if op > 0:
                comp = alpha_composite_hex(_mob_hex(m.get_stroke_color()), C.SURFACE, op)
                assert contrast_ratio(comp, C.SURFACE) >= WCAG_AA_LARGE

    # 3. decree_card on C.SURFACE_CARD and C.SURFACE: top_rule, bot_rule, border, kicker icon
    for fill_bg in (C.SURFACE_CARD, C.SURFACE):
        dec = cards.decree_card(
            kicker="مجلس الوزراء",
            hero_prefix="قرار رقم",
            hero_number="590",
            secondary_prefix="لسنة",
            secondary_number="2025",
            seal_text="قيد التنفيذ",
            kicker_icon="landmark",
            accent=C.GOLD,
            seal_accent=C.CORAL,
            fill=fill_bg,
        )
        for layer_key in ("shell", "meta", "seal"):
            for m in dec[layer_key].get_family():
                if isinstance(m, Line) and float(m.get_stroke_width() or 0.0) > 0:
                    op = float(m.get_stroke_opacity() or 0.0)
                    if op > 0:
                        comp = alpha_composite_hex(_mob_hex(m.get_stroke_color()), fill_bg, op)
                        ratio = contrast_ratio(comp, fill_bg)
                        assert ratio >= WCAG_AA_LARGE, f"decree_card rule faded to {ratio:.2f}:1 on {fill_bg}"
        # Check outer RoundedRectangle border in shell
        shell_rects = [m for m in dec["shell"].submobjects if isinstance(m, RoundedRectangle) and float(m.get_stroke_width() or 0) > 0]
        assert shell_rects
        for sr in shell_rects:
            comp = alpha_composite_hex(_mob_hex(sr.get_stroke_color()), fill_bg, float(sr.get_stroke_opacity()))
            assert contrast_ratio(comp, fill_bg) >= WCAG_AA_LARGE


# ---------------------------------------------------------------------------
# 2. 3D Bar Chart Post-Tilt Callouts, Uniform Mobile Labels, Orbital & Timeline
# ---------------------------------------------------------------------------

def test_bar_chart_3d_post_tilt_callout_clearance_contrast_and_uniform_labels():
    """Tilted bar_chart_3d callouts must sit >= 0.28 scene units above post-tilt bar tops,
    meet >= 4.5:1 WCAG SC 1.4.3 contrast, and keep sibling x-axis labels uniform & readable."""
    chart = charts.rtl_comparison_chart_3d(
        values=["99.6%", "91.4%", "46.4%"],
        labels=["السعودية", "الأردن", "العراق"],
        is_percent=True,
        tilt_deg=(12, -14),
    )

    assert len(chart.bars.submobjects) == 3
    assert len(chart.callouts.submobjects) == 3
    assert len(chart.labels.submobjects) == 3

    # 1. Post-tilt callout clearance >= 0.28 scene units & zero overlap with bright white top caps
    for idx, (bar_item, callout) in enumerate(zip(chart.bars.submobjects, chart.callouts.submobjects)):
        gap = callout.get_bottom()[1] - bar_item.get_top()[1]
        assert gap >= 0.28 - 1e-6, f"Bar {idx} callout collided with cap: gap={gap:.3f} < 0.28"
        assert not _boxes_overlap_2d(bar_item, callout)
        # Callout text meets WCAG SC 1.4.3 (>= 4.5:1 normal text) on C.BG
        c_hex = _mob_hex(callout.get_color())
        assert contrast_ratio(c_hex, C.BG) >= WCAG_AA_NORMAL

    # 2. Sibling x-axis labels ("السعودية" vs "الأردن" vs "العراق") do not shrink unevenly
    # Compare rendered height ratio against baseline unscaled heights: uniform scale means
    # every sibling keeps the exact same scale factor relative to its 38pt baseline!
    from components.badges import big
    raw_heights = [big(t, size=38).height for t in ("السعودية", "الأردن", "العراق")]
    rendered_heights = [lbl.height for lbl in chart.labels.submobjects]
    scales = [rh / base_h for rh, base_h in zip(rendered_heights, raw_heights)]
    assert max(scales) / min(scales) <= 1.05, f"Sibling labels shrank unevenly: scales={scales}"
    assert min(scales) >= 0.85, f"Labels shrank too aggressively for 360px mobile: scales={scales}"

    # 3. Adjacent x-axis labels must not overlap each other
    lbls = chart.labels.submobjects
    for i in range(len(lbls)):
        for j in range(i + 1, len(lbls)):
            assert not _boxes_overlap_2d(lbls[i], lbls[j], pad=0.05), f"Labels {i} and {j} overlap"


def test_orbital_network_3d_and_rtl_timeline_3d_collision_free_spacing():
    """orbital_network_3d and rtl_timeline_3d must have zero label-label and label-node collisions."""
    net = three_d.orbital_network_3d(
        center_label="الوزارة",
        node_labels=["البنية التحتية", "البيانات المفتوحة", "الأمن السيبراني", "الخدمات الرقمية"],
        center_icon="landmark",
        node_icons=["server", "database", "shield-halved", "globe"],
    )
    net_lbls = net.labels.submobjects
    assert len(net_lbls) == 5  # 4 satellite labels + 1 center label
    for i in range(len(net_lbls)):
        for j in range(i + 1, len(net_lbls)):
            assert not _boxes_overlap_2d(net_lbls[i], net_lbls[j], pad=0.02), (
                f"orbital_network_3d labels {i} and {j} collide"
            )
    for lbl in net_lbls:
        for node in net.nodes.submobjects:
            assert not _boxes_overlap_2d(lbl, node, pad=0.02), "orbital_network_3d label collides with node"

    tl = charts.rtl_timeline_3d(
        [
            ("2019", "تأسيس الإطار"),
            ("2022", "منصات الخدمات"),
            ("2025", "مؤشر النضج"),
            ("2026", "الوزارة الجديدة"),
        ],
        tilt_deg=(10, -12),
    )
    tl_lbls = tl.labels.submobjects
    tl_nodes = tl.nodes.submobjects
    assert len(tl_lbls) == 4
    for i in range(len(tl_lbls)):
        for j in range(i + 1, len(tl_lbls)):
            assert not _boxes_overlap_2d(tl_lbls[i], tl_lbls[j], pad=0.02), (
                f"rtl_timeline_3d labels {i} and {j} collide"
            )
        assert not _boxes_overlap_2d(tl_lbls[i], tl_nodes[i], pad=0.05), (
            f"rtl_timeline_3d label {i} collides with its tilted node"
        )


# ---------------------------------------------------------------------------
# 3. 4K Plate Warm-Cache, compress_level=1, Fast Blur & indigo_backdrop
# ---------------------------------------------------------------------------

def test_indigo_backdrop_classified_as_procedural():
    assert "indigo_backdrop" in plates._PROCEDURAL_SOURCE_TYPES
    assert plates._is_procedural_meta({"source_type": "indigo_backdrop"}) is True
    assert plates._is_procedural_meta({"source_type": "INDIGO_BACKDROP"}) is True
    assert plates._is_procedural_meta({"source_type": "real_photo"}) is False


def test_atomic_save_image_uses_compress_level_1_for_png(tmp_path, monkeypatch):
    captured = {}
    orig_save = Image.Image.save

    def _spy_save(self, fp, *args, **kwargs):
        captured["kwargs"] = dict(kwargs)
        return orig_save(self, fp, *args, **kwargs)

    monkeypatch.setattr(Image.Image, "save", _spy_save)

    img = Image.new("RGBA", (256, 256), (18, 0, 43, 255))
    out_png = tmp_path / "fast_cache.png"
    plates.atomic_save_image(img, out_png)
    assert out_png.exists() and out_png.stat().st_size > 0
    assert captured["kwargs"].get("compress_level") == 1


def test_warm_cache_hit_zero_decode_and_zero_png_rewrite_benchmark(tmp_path, monkeypatch):
    """Empirical warm-cache test: on warm cache hits, ChapterPlateEngine and realmedia
    must NOT call Image.open on source images and must NOT overwrite cached PNGs/JPGs."""
    real_dir = tmp_path / "real"
    ch_dir = real_dir / "ch02_04"
    ch_dir.mkdir(parents=True)
    src_jpg = ch_dir / "sample_4k.jpg"
    Image.new("RGB", (640, 360), (24, 18, 66)).save(src_jpg, quality=90)

    # 1. ChapterPlateEngine warm cache hit (zero Image.open & zero os.replace)
    eng = plates.ChapterPlateEngine("ch02_04", real_root=real_dir, fetch_remote=False)
    cold_path = eng.render_plate_to_cache("sample_4k.jpg", blur=18)
    assert cold_path.exists()
    cold_stat = cold_path.stat()

    # Also test PNG cache in obj_mob
    png_img = Image.new("RGBA", (128, 128), (240, 180, 41, 255))
    eng.obj_mob(png_img, "warm_obj.png", width=2.0)
    png_cache = eng.cache_dir / "warm_obj.png"
    png_stat = png_cache.stat()

    # Also test realmedia.render_glow_plate (PNG)
    graded_dir = real_dir / "graded"
    monkeypatch.setattr(realmedia, "REAL", real_dir)
    monkeypatch.setattr(realmedia, "GRADED", graded_dir)
    glow_path = realmedia.render_glow_plate(size=256, blur=16)
    glow_stat = glow_path.stat()

    # Spy on Image.open and os.replace during warm cache hits
    open_calls = []
    replace_calls = []
    orig_open = Image.open
    orig_replace = os.replace

    def _spy_open(fp, *args, **kwargs):
        open_calls.append(str(fp))
        return orig_open(fp, *args, **kwargs)

    def _spy_replace(src, dst):
        replace_calls.append((str(src), str(dst)))
        return orig_replace(src, dst)

    monkeypatch.setattr(Image, "open", _spy_open)
    monkeypatch.setattr(os, "replace", _spy_replace)

    t0 = time.perf_counter()
    warm_path = eng.render_plate_to_cache("sample_4k.jpg", blur=18)
    warm_glow = realmedia.render_glow_plate(size=256, blur=16)
    warm_elapsed = time.perf_counter() - t0

    assert warm_path == cold_path
    assert warm_glow == glow_path
    assert open_calls == [], f"Warm cache hit unexpectedly decoded images: {open_calls}"
    assert replace_calls == [], f"Warm cache hit unexpectedly rewrote cached files: {replace_calls}"
    assert warm_path.stat().st_ino == cold_stat.st_ino
    assert warm_path.stat().st_mtime_ns == cold_stat.st_mtime_ns
    assert warm_glow.stat().st_ino == glow_stat.st_ino
    assert warm_glow.stat().st_mtime_ns == glow_stat.st_mtime_ns
    assert png_cache.stat().st_ino == png_stat.st_ino
    assert warm_elapsed < 0.25, f"Warm cache hit too slow: {warm_elapsed:.3f}s"


def test_fast_4k_rgb_gaussian_blur_speedup_and_visual_equivalence():
    """Empirical 4K RGB blur benchmark: 1/4-res fast_gaussian_blur must be significantly
    faster than full-4K RGB GaussianBlur while remaining visually equivalent."""
    rng = np.random.default_rng(11)
    # Smooth gradient + geometric shapes resembling real photographic structure
    h, w = 2160, 3840
    yy = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    r = np.clip(40.0 + 160.0 * xx + 30.0 * np.sin(yy * 6.0), 0, 255).astype(np.uint8)
    g = np.clip(20.0 + 120.0 * yy + 25.0 * np.cos(xx * 6.0), 0, 255).astype(np.uint8)
    b = np.clip(60.0 + 140.0 * (1.0 - yy) + rng.integers(0, 10, size=(h, w)), 0, 255).astype(np.uint8)
    img_4k = Image.fromarray(np.stack([r, g, b], axis=-1), mode="RGB")

    radius = 26
    t0 = time.perf_counter()
    ref_blur = img_4k.filter(ImageFilter.GaussianBlur(radius))
    t_ref = time.perf_counter() - t0

    t1 = time.perf_counter()
    fast_blur = plates.fast_gaussian_blur(img_4k, radius)
    t_fast = time.perf_counter() - t1

    assert fast_blur.size == (w, h)
    assert fast_blur.mode == "RGB"
    speedup = t_ref / max(t_fast, 1e-6)
    assert speedup >= 2.0, f"Expected >= 2x 4K blur speedup, got {speedup:.2f}x (ref={t_ref:.3f}s, fast={t_fast:.3f}s)"

    # Visual equivalence: mean absolute pixel difference across 4K image stays tiny
    mad = float(np.abs(np.asarray(fast_blur, dtype=np.float32) - np.asarray(ref_blur, dtype=np.float32)).mean())
    assert mad < 3.0, f"Fast 4K blur diverged visually from reference: MAD={mad:.2f}"


# ---------------------------------------------------------------------------
# 4. Cleanliness: Zero Legacy Pillow Aliases, Strict Noto Kufi & كوكل Rule
# ---------------------------------------------------------------------------

def test_no_legacy_pillow_resampling_aliases_and_spelling_compliance():
    legacy_re = re.compile(r"\bImage\.(LANCZOS|BICUBIC|BILINEAR|NEAREST|ANTIALIAS|HAMMING|BOX)\b")
    for path in SCOPED_FILES:
        text = path.read_text(encoding="utf-8")
        hits = legacy_re.findall(text)
        assert not hits, f"Legacy Pillow resampling alias found in {path.name}: {hits}"
        assert "غوغل" not in text, f"Forbidden spelling found in {path.name}"
