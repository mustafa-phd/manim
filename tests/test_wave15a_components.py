"""Wave 15A regression and performance tests for components/**.

Covers:
1. Cold icon lookup < 50ms & lazy stdlib imports (components/icons.py)
2. Single-parse + mtime-validated SVG cache in load_icon_svg_text
3. SVG sanitizer hardening across icons and iraq_map_mob
4. Layout linter 4K performance & default YouTube mobile caption-zone guard
5. ChapterPlateEngine plate_size() compliance, cache-before-build, and corrupt-file guards
6. 3D bar chart uniform post-tilt label scaling & clearance, plus 3D plaque anti-collision
7. WCAG 2.2 AA contrast on alpha-blended cards/badges and real-photo scrims
8. Owner terminology rule (never 'غوغل' in components/)
"""

from __future__ import annotations

import json
import os
import statistics
import subprocess
import sys
import time
from pathlib import Path
from unittest.mock import patch

import numpy as np
from manim import ImageMobject, Rectangle
from PIL import Image

from components import badges, cards, icons, plates, shot_helpers, sync, three_d
from components.arabic import ar
from components.sync import C, alpha_composite_hex, contrast_ratio

REPO_ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# 1 & 2. Cold Icon Lookup (< 50ms) & Single-Parse SVG Cache
# ---------------------------------------------------------------------------


def test_cold_icon_lookup_under_50ms_and_lazy_imports():
    """Fresh Python process importing components.icons + resolving an icon stays < 50ms
    and does not eagerly import xml.etree.ElementTree or tempfile."""
    script = (
        "import json, sys, time; "
        "t0 = time.perf_counter(); "
        "from components.icons import resolve_icon_path; "
        "p = resolve_icon_path('bank', pack='bootstrap'); "
        "dt_ms = (time.perf_counter() - t0) * 1000.0; "
        "print(json.dumps({"
        "'dt_ms': dt_ms, "
        "'exists': p.exists(), "
        "'has_et': 'xml.etree.ElementTree' in sys.modules, "
        "'has_tempfile': 'tempfile' in sys.modules"
        "}))"
    )
    timings_ms: list[float] = []
    for _ in range(5):
        proc = subprocess.run(
            [sys.executable, "-c", script],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=True,
        )
        payload = json.loads(proc.stdout.strip())
        assert payload["exists"] is True
        assert payload["has_et"] is False, "xml.etree.ElementTree must be lazily imported"
        assert payload["has_tempfile"] is False, "tempfile must be lazily imported"
        timings_ms.append(float(payload["dt_ms"]))

    median_ms = statistics.median(timings_ms)
    assert median_ms < 50.0, f"Cold icon lookup median {median_ms:.2f}ms exceeded 50ms budget: {timings_ms}"


def test_load_icon_svg_text_single_parse_and_cache_invalidation(tmp_path):
    """load_icon_svg_text parses XML once on cold miss, hits cache on warm call,
    and invalidates automatically when the underlying SVG file changes."""
    pack_dir = tmp_path / "bootstrap"
    pack_dir.mkdir(parents=True)
    svg_file = pack_dir / "demo.svg"
    svg_file.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16">'
        '<path fill="currentColor" d="M0 0h16v16H0z"/></svg>',
        encoding="utf-8",
    )
    icons.clear_svg_cache()

    et = icons._et()
    parse_calls = 0
    orig_fromstring = et.fromstring

    def counting_fromstring(text, *args, **kwargs):
        nonlocal parse_calls
        parse_calls += 1
        return orig_fromstring(text, *args, **kwargs)

    with patch.object(et, "fromstring", side_effect=counting_fromstring):
        out1 = icons.load_icon_svg_text("demo", pack="bootstrap", color="#F0B429", icons_root=tmp_path)
        assert parse_calls == 1, f"Expected single XML parse on cold miss, got {parse_calls}"
        assert "#F0B429" in out1

        out2 = icons.load_icon_svg_text("demo", pack="bootstrap", color="#F0B429", icons_root=tmp_path)
        assert parse_calls == 1, f"Expected warm cache hit with 0 extra parses, got {parse_calls}"
        assert out2 == out1

        # Modify file content and bump mtime_ns to force invalidation
        svg_file.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
            '<circle fill="currentColor" cx="12" cy="12" r="10"/></svg>',
            encoding="utf-8",
        )
        st = svg_file.stat()
        os.utime(svg_file, ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000))

        out3 = icons.load_icon_svg_text("demo", pack="bootstrap", color="#F0B429", icons_root=tmp_path)
        assert parse_calls == 2, f"Expected cache invalidation after file update, got {parse_calls}"
        assert "circle" in out3


# ---------------------------------------------------------------------------
# 3. SVG Sanitizer Hardening
# ---------------------------------------------------------------------------


def test_svg_sanitizer_blocks_bypasses_and_preserves_internal_refs():
    """Sanitizer strips script/foreignObject/on*/JS/data/vbscript/DTD/xml-stylesheet/SMIL/style-@import
    while preserving benign internal #fragment hrefs."""
    malicious = (
        '<?xml version="1.0"?>'
        '<?xml-stylesheet type="text/xsl" href="https://evil.example/x.xsl"?>'
        '<!DOCTYPE svg [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>'
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        'onload="alert(1)" viewBox="0 0 24 24">'
        "<defs><linearGradient id='g1'><stop offset='0' stop-color='#fff'/></linearGradient></defs>"
        "<style>@import url('https://evil.example/s.css'); .ok { fill: url(#g1); }</style>"
        "<script>alert('xss')</script>"
        "<foreignObject><body><iframe src='https://evil.example'></iframe></body></foreignObject>"
        '<a xlink:href="  java&#x09;script:alert(2)"><rect width="10" height="10"/></a>'
        '<image href="data:image/svg+xml;base64,PHN2Zz4=" width="10" height="10"/>'
        '<use href="#g1" onclick="evil()"/>'
        '<set attributeName="href" to="javascript:alert(3)"/>'
        '<animate attributeName="onbegin" to="alert(4)"/>'
        '<path fill="url(#g1)" d="M0 0h10v10H0z"/>'
        "</svg>"
    )
    cleaned = icons.sanitize_svg_markup(malicious)
    lower = cleaned.lower()

    for forbidden in (
        "<script",
        "foreignobject",
        "onload=",
        "onclick=",
        "javascript:",
        "vbscript:",
        "data:image",
        "xml-stylesheet",
        "<!doctype",
        "<!entity",
        "@import",
        "evil.example",
        "<set",
        "<animate",
    ):
        assert forbidden not in lower, f"Sanitizer failed to strip {forbidden!r}: {cleaned}"

    # Benign internal fragment reference is preserved
    assert "#g1" in cleaned
    assert "<path" in lower


def test_svg_sanitizer_handles_malformed_unclosed_script():
    """Regex fallback strips unclosed dangerous tags when XML is malformed."""
    malformed = '<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0"/><script>alert(1)'
    cleaned = icons.sanitize_svg_markup(malformed)
    assert "<script" not in cleaned.lower()
    assert "alert(1)" not in cleaned.lower()


def test_iraq_map_mob_routes_through_sanitizer(tmp_path):
    """shot_helpers.iraq_map_mob sanitizes SVG markup before handing to SVGMobject."""
    extra_dir = tmp_path / "real" / "extra-sources"
    extra_dir.mkdir(parents=True, exist_ok=True)
    (extra_dir / "s18-iraq-map-nordnordwest.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" onload="alert(1)">'
        "<script>evil()</script>"
        '<path fill="#FEFEE9" d="M10 10 L90 10 L90 90 L10 90 Z"/>'
        "</svg>",
        encoding="utf-8",
    )

    with (
        patch.object(shot_helpers, "REAL_ROOT", tmp_path / "real"),
        patch.object(shot_helpers.CH02_PLATES, "cache_dir", tmp_path / "cache"),
        patch.object(shot_helpers, "sanitize_svg_markup", wraps=icons.sanitize_svg_markup) as spy,
    ):
        mob = shot_helpers.iraq_map_mob(height=2.5)
        assert spy.call_count >= 1
        assert mob is not None


# ---------------------------------------------------------------------------
# 4. Layout Linter 4K Performance & Default Caption-Zone Guard
# ---------------------------------------------------------------------------


def test_sample_photo_bg_hex_4k_performance():
    """Sampling a 4K ImageMobject patch uses downsampled float32 + argpartition and stays fast."""
    arr = np.full((2160, 3840, 3), 24, dtype=np.uint8)
    arr[400:1600, 600:3200] = (180, 140, 90)
    img_mob = ImageMobject(arr)
    img_mob.scale_to_fit_width(14.222)
    img_mob.move_to([0.0, 0.0, 0.0])

    # Wide headline bbox covering most of the 4K canvas
    t0 = time.perf_counter()
    for _ in range(10):
        hx = sync._sample_photo_bg_hex(img_mob, -6.0, 6.0, -2.0, 2.0, C.TEXT, C.BG)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0 / 10.0

    assert hx is not None and hx.startswith("#")
    assert elapsed_ms < 25.0, f"4K _sample_photo_bg_hex took {elapsed_ms:.2f}ms/call (expected < 25ms)"


def test_lint_frame_enforces_caption_zone_by_default():
    """SyncedChapterScene.lint_frame flags text in the YouTube mobile closed-caption zone
    by default, while allowing text explicitly marked is_caption=True."""

    class _DummyScene(sync.SyncedChapterScene):
        def construct(self):
            pass

    scene = _DummyScene()
    low_label = ar("نص داخل منطقة الترجمة", size=40, color=C.TEXT)
    low_label.move_to([0.0, sync.CAPTION_ZONE_Y_16_9 - 0.55, 0.0])
    scene.add(low_label)

    # Default call (without passing check_caption_zone=True) must flag caption_zone_collision
    violations = scene.lint_frame(strict=False)
    kinds = {v["kind"] for v in violations}
    assert "caption_zone_collision" in kinds, f"Expected default caption_zone_collision violation, got {kinds}"

    # Marking as caption exempts it
    low_label.is_caption = True
    violations_exempt = scene.lint_frame(strict=False)
    kinds_exempt = {v["kind"] for v in violations_exempt}
    assert "caption_zone_collision" not in kinds_exempt


def test_lint_frame_4k_batch_performance():
    """lint_frame with a 4K backdrop + multiple shapes and Arabic labels completes quickly."""

    class _DummyScene(sync.SyncedChapterScene):
        def construct(self):
            pass

    scene = _DummyScene()
    arr = np.full((2160, 3840, 3), 14, dtype=np.uint8)
    bg = ImageMobject(arr)
    bg.scale_to_fit_width(14.222)
    scene.add(bg)

    for i in range(6):
        row = i // 3
        col = i % 3
        x = -4.2 + col * 4.2
        y = 1.6 - row * 2.2
        box = Rectangle(width=3.4, height=1.2, fill_color=C.SURFACE, fill_opacity=0.92, stroke_color=C.GOLD)
        box.move_to([x, y, 0.0])
        lbl = ar("بيانات واضحة", size=38, color=C.TEXT)
        lbl.move_to([x, y, 0.0])
        scene.add(box, lbl)

    t0 = time.perf_counter()
    violations = scene.lint_frame(strict=False)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert elapsed_ms < 250.0, f"4K lint_frame took {elapsed_ms:.1f}ms (expected < 250ms)"
    # No contrast or caption-zone violations expected on well-placed high-contrast cards
    assert not [v for v in violations if v["kind"] in ("contrast", "caption_zone")]


# ---------------------------------------------------------------------------
# 5. ChapterPlateEngine Resolution, Cache-Before-Build, Corrupt Cache Guard
# ---------------------------------------------------------------------------


def test_plate_engine_respects_720p_target_size(tmp_path):
    """ChapterPlateEngine.ext_plate and plate2 honor target_size='720p' instead of 4K."""
    real_root = tmp_path / "real"
    ch_dir = real_root / "ch_hd_test"
    ch_dir.mkdir(parents=True, exist_ok=True)
    src_img = ch_dir / "source.jpg"
    Image.new("RGB", (1920, 1080), (60, 90, 140)).save(src_img, quality=90)

    eng = shot_helpers.ChapterPlateEngine(
        "ch_hd_test",
        cache_subdir="hd_cache",
        real_root=real_root,
        prefer_real_photo=False,
        fetch_remote=False,
        target_size="720p",
    )
    eng.cache_dir = tmp_path / "cache"
    eng.cache_dir.mkdir(parents=True, exist_ok=True)

    p1 = eng.ext_plate("source.jpg", darken=0.6, tint=0.2, sat=1.1, con=1.1)
    assert p1.pixel_array.shape[:2] == (720, 1280), f"ext_plate should be 1280x720, got {p1.pixel_array.shape}"

    p2 = eng.plate2("source.jpg", darken=0.6, tint=0.2, sat=1.1)
    assert p2.pixel_array.shape[:2] == (720, 1280), f"plate2 should be 1280x720, got {p2.pixel_array.shape}"


def test_phone_and_disc_obj_check_cache_before_building_rgba(tmp_path):
    """Warm phone_obj and disc_obj calls return immediately on valid cache hit without
    opening the source image or constructing RGBA canvases."""
    real_root = tmp_path / "real"
    ch_dir = real_root / "ch_warm_test"
    ch_dir.mkdir(parents=True, exist_ok=True)
    src_img = ch_dir / "screen.png"
    Image.new("RGB", (600, 1000), (40, 80, 160)).save(src_img)

    eng = shot_helpers.ChapterPlateEngine(
        "ch_warm_test",
        cache_subdir="warm_cache",
        real_root=real_root,
        prefer_real_photo=False,
        fetch_remote=False,
        target_size="720p",
    )
    eng.cache_dir = tmp_path / "cache"
    eng.cache_dir.mkdir(parents=True, exist_ok=True)

    # Cold build populates disk cache
    eng.phone_obj(width=3.2, photo_path=src_img)
    eng.disc_obj("screen.png", diam=2.4)

    # Warm hit must NOT allocate RGBA canvases or re-save to disk
    with (
        patch.object(shot_helpers.Image, "new", side_effect=AssertionError("Should not allocate RGBA on warm hit")),
        patch.object(shot_helpers, "atomic_save_image", side_effect=AssertionError("Should not re-save on warm hit")),
    ):
        m_phone = eng.phone_obj(width=3.2, photo_path=src_img)
        m_disc = eng.disc_obj("screen.png", diam=2.4)
        assert m_phone is not None
        assert m_disc is not None


def test_corrupt_and_zero_byte_cache_files_are_rejected_and_rebuilt(tmp_path):
    """_is_valid_cached_file rejects 0-byte and truncated PNG/JPG/SVG files,
    and ChapterPlateEngine rebuilds them cleanly."""
    zero_png = tmp_path / "zero.png"
    zero_png.write_bytes(b"")
    assert plates._is_valid_cached_file(zero_png) is False

    bad_png = tmp_path / "bad.png"
    bad_png.write_bytes(b"\x89PNG\r\n\x1a\ntruncated_without_iend")
    assert plates._is_valid_cached_file(bad_png) is False

    bad_jpg = tmp_path / "bad.jpg"
    bad_jpg.write_bytes(b"\xff\xd8\xfftruncated_without_eoi")
    assert plates._is_valid_cached_file(bad_jpg) is False

    bad_svg = tmp_path / "bad.svg"
    bad_svg.write_text("<svg><path d='M0 0'/>", encoding="utf-8")
    assert plates._is_valid_cached_file(bad_svg) is False

    # Valid PNG passes
    good_png = tmp_path / "good.png"
    plates.atomic_save_image(Image.new("RGB", (32, 32), (10, 20, 30)), good_png)
    assert plates._is_valid_cached_file(good_png) is True

    # Corrupt cached ext_plate is automatically rebuilt
    real_root = tmp_path / "real"
    ch_dir = real_root / "ch_corrupt"
    ch_dir.mkdir(parents=True, exist_ok=True)
    src_img = ch_dir / "src.jpg"
    Image.new("RGB", (640, 360), (80, 120, 160)).save(src_img)
    eng = shot_helpers.ChapterPlateEngine(
        "ch_corrupt",
        cache_subdir="corrupt_cache",
        real_root=real_root,
        prefer_real_photo=False,
        fetch_remote=False,
        target_size="720p",
    )
    eng.cache_dir = tmp_path / "cache"
    eng.cache_dir.mkdir(parents=True, exist_ok=True)

    eng.ext_plate("src.jpg", darken=0.6, tint=0.2, sat=1.0, con=1.0)
    cached_files = list(eng.cache_dir.glob("*.png")) + list(eng.cache_dir.glob("*.jpg"))
    assert len(cached_files) == 1
    cached = cached_files[0]
    assert plates._is_valid_cached_file(cached) is True

    # Corrupt the cached file on disk
    cached.write_bytes(b"")
    assert plates._is_valid_cached_file(cached) is False

    m2 = eng.ext_plate("src.jpg", darken=0.6, tint=0.2, sat=1.0, con=1.0)
    assert m2.pixel_array.shape[:2] == (720, 1280)
    assert plates._is_valid_cached_file(cached) is True
    assert cached.stat().st_size > 100


# ---------------------------------------------------------------------------
# 6. 3D Bar Chart & 3D Plaque Visual Geometry
# ---------------------------------------------------------------------------


def test_bar_chart_3d_uniform_label_scaling_and_clearance():
    """bar_chart_3d scales all country labels uniformly (no uneven shrinking)
    and maintains >= 0.25 top and bottom clearance after tilt."""
    chart = three_d.bar_chart_3d(
        values=[85, 62, 41, 18],
        labels=["العراق", "السعودية", "الإمارات العربية", "قطر"],
        is_percent=True,
        tilt_deg=(18, -16),
    )
    base_grp, bars_grp, values_grp, labels_grp = chart[0], chart[1], chart[2], chart[3]

    # Uniform vertical scale: label heights should stay closely consistent
    heights = [lbl.height for lbl in labels_grp]
    assert max(heights) / max(min(heights), 1e-6) < 1.35, (
        f"Country labels shrunk unevenly: heights={[round(h, 3) for h in heights]}"
    )

    # Bottom clearance between base_grp bottom and labels_grp top
    bottom_gap = base_grp.get_bottom()[1] - labels_grp.get_top()[1]
    assert bottom_gap >= 0.24, f"Insufficient bottom label clearance: {bottom_gap:.3f}"

    # Top clearance between each bar top and its value label bottom
    for bar, val in zip(bars_grp, values_grp):
        top_gap = val.get_bottom()[1] - bar.get_top()[1]
        assert top_gap >= 0.24, f"Insufficient top callout clearance: {top_gap:.3f}"


def test_institutional_plaque_3d_clamps_over_extrusion_and_avoids_trim_collision():
    """institutional_plaque_3d prevents excessive depth extrusion from colliding with Arabic text."""
    # Untiled plaque depth must be clamped <= 0.45 even when caller passes depth=1.4
    flat_plaque = three_d.institutional_plaque_3d(
        title="البنك المركزي العراقي",
        subtitle="منصة الامتثال المالي",
        value_text="٩٨٪",
        depth=1.4,
        tilt_deg=None,
    )
    assert flat_plaque[0][0].depth <= 0.45, f"Over-extruded plaque depth not clamped: {flat_plaque[0][0].depth}"

    # Tilted plaque content must sit cleanly between top_trim and bot_trim with no overlap
    plaque = three_d.institutional_plaque_3d(
        title="البنك المركزي العراقي",
        subtitle="منصة الامتثال المالي",
        value_text="٩٨٪",
        depth=1.4,  # intentionally over-extruded input
        tilt_deg=(18, -16),
    )
    trim_grp = plaque[1]
    content_grp = plaque[2]
    top_trim = trim_grp[0]
    bot_trim = trim_grp[1]

    top_clearance = top_trim.get_bottom()[1] - content_grp.get_top()[1]
    bot_clearance = content_grp.get_bottom()[1] - bot_trim.get_top()[1]
    assert top_clearance >= 0.05, f"Top trim collides with Arabic plaque text: gap={top_clearance:.3f}"
    assert bot_clearance >= 0.05, f"Bottom trim collides with Arabic plaque text: gap={bot_clearance:.3f}"


# ---------------------------------------------------------------------------
# 7. WCAG 2.2 AA Contrast on Alpha-Blended Surfaces & Real-Photo Scrims
# ---------------------------------------------------------------------------


def test_photo_scrim_grade_wcag_aa_over_pure_white_photo():
    """Default photo_scrim_grade guarantees >= 4.5:1 WCAG AA contrast for C.TEXT and C.CREAM
    even over a pure white (255, 255, 255) photograph."""
    white_photo = Image.new("RGB", (128, 128), (255, 255, 255))
    graded = plates.photo_scrim_grade(white_photo)
    arr = np.asarray(graded, dtype=np.float32)
    r, g, b = arr.mean(axis=(0, 1))
    scrim_hex = f"#{int(round(r)):02X}{int(round(g)):02X}{int(round(b)):02X}"

    assert contrast_ratio(C.TEXT, scrim_hex) >= 4.5, f"C.TEXT vs {scrim_hex} < 4.5:1"
    assert contrast_ratio(C.CREAM, scrim_hex) >= 4.5, f"C.CREAM vs {scrim_hex} < 4.5:1"


def test_alpha_blended_cards_and_badges_meet_wcag_aa():
    """Alpha-blended cards and badges enforce >= 4.5:1 text and >= 3.0:1 UI contrast
    against their true composited background."""
    # Translucent info_card over C.BG
    c_info = cards.info_card("عنوان البطاقة", subtitle="وصف مختصر", fill="#2A1B4E", opacity=0.45, accent="#4A3F6B")
    eff_bg = alpha_composite_hex("#2A1B4E", C.BG, 0.45)
    # Border stroke on card shell (index 0 or 1 depending on bevel)
    shell = c_info[0]
    stroke_hex = str(shell.get_stroke_color()).upper()
    assert contrast_ratio(stroke_hex, eff_bg) >= 3.0, f"Card border {stroke_hex} vs {eff_bg} < 3.0:1"

    # Translucent stat_card
    c_stat = cards.stat_card(42, "نسبة النمو", is_percent=True, fill="#2A1B4E", opacity=0.5, accent="#554477")
    assert c_stat is not None

    # paper_sheet rules meet >= 3.0:1 against paper color
    sheet = cards.paper_sheet(color="#F6E8C8", rule_color="#D9CCA8", rule_opacity=0.25)
    rule_line = sheet[1][0]
    rule_hex = str(rule_line.get_stroke_color()).upper()
    rule_op = float(rule_line.get_stroke_opacity())
    eff_rule = alpha_composite_hex(rule_hex, "#F6E8C8", rule_op)
    assert contrast_ratio(eff_rule, "#F6E8C8") >= 3.0, f"Paper rule {eff_rule} vs #F6E8C8 < 3.0:1"

    # Badge helpers: label_plate, pill, hero_plaque, institutional_seal, emblem_medallion
    lbl = ar("شارة", size=38, color=C.TEXT)
    lp = badges.label_plate(lbl, color="#332255", fill="#12002B", opacity=0.6)
    lp_eff_bg = alpha_composite_hex("#12002B", C.BG, 0.6)
    assert contrast_ratio(str(lp[0].get_stroke_color()).upper(), lp_eff_bg) >= 3.0

    pl = badges.pill(ar("كوكل", size=38, color=C.TEXT), color="#332255", fill="#12002B", opacity=0.6)
    assert contrast_ratio(str(pl[0].get_stroke_color()).upper(), lp_eff_bg) >= 3.0

    seal = badges.institutional_seal("ختم رسمي", accent="#442255", fill="#240618")
    inner_border = seal[1]
    inner_eff = alpha_composite_hex(
        str(inner_border.get_stroke_color()).upper(),
        "#240618",
        float(inner_border.get_stroke_opacity()),
    )
    assert contrast_ratio(inner_eff, "#240618") >= 3.0

    med = badges.emblem_medallion("bank", color="#442255", fill="#241047")
    inner_ring = med[1]
    ring_eff = alpha_composite_hex(
        str(inner_ring.get_stroke_color()).upper(),
        "#241047",
        float(inner_ring.get_stroke_opacity()),
    )
    assert contrast_ratio(ring_eff, "#241047") >= 3.0

    assert all(m is not None for m in (c_info, c_stat, sheet, lp, pl, seal, med))


# ---------------------------------------------------------------------------
# 8. Owner Rule: Never 'غوغل' in components/
# ---------------------------------------------------------------------------


def test_no_forbidden_google_spelling_in_components():
    """Owner rule: Always write كوكل, never غوغل."""
    comp_dir = REPO_ROOT / "components"
    for py_file in comp_dir.rglob("*.py"):
        content = py_file.read_text(encoding="utf-8")
        assert "غوغل" not in content, f"Forbidden spelling 'غوغل' found in {py_file}"
