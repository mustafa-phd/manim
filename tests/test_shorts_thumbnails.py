"""Isolated test suite for the native 9:16 vertical Shorts package (`shorts/`)
and 4K 16:9 institutional thumbnail generator (`thumbnail_gen.py`).

Covers:
1. Native 9:16 vertical Shorts config (2160x3840 @ 60fps, zero letterboxing/cropping).
2. Strict minimum Arabic font size >= 42pt enforcement (rejects < 42pt).
3. 3-5-10-20s retention hook cadence structure & cue metadata validation.
4. Fixed `brand/logo_nobg.svg` presence and top-left safe placement on Shorts (no overlap).
5. `icons/` multicolor SVG loader verification against real bundled icons.
6. `%` visually left of number & RTL right-to-left ordering assertions.
7. WCAG 2.2 AA contrast verification on both Shorts cards and generated 4K thumbnail pixels.
8. `thumbnail_gen.py`: exact 3840x2160 16:9 output, dark indigo #12002B background,
   two large Arabic questions with crisp glyphs, strictly NO channel logo, and
   bottom-right YouTube timestamp exclusion zone clearance.
9. Strict guard confirming `IMAGE-SOURCES.md` does not exist and is not referenced.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from shorts.cards import (
    discover_icon_path,
    load_multicolor_icon,
    short_ar,
    short_pct,
    short_rtl_bar,
    vertical_bridge_cta_card,
    vertical_caption_bar,
    vertical_comparison_card,
    vertical_hook_card,
    vertical_metric_card,
)
from shorts.scene import (
    DEFAULT_RETENTION_BEATS,
    LOGO_SVG_PATH,
    VerticalShortScene,
)
from shorts.theme import (
    DARK_INDIGO,
    GOLD,
    MIN_ARABIC_FONT_SIZE,
    PLATFORM_UI_EXCLUSION_Y,
    SAFE_X_MAX,
    SAFE_X_MIN,
    SURFACE,
    VERTICAL_ASPECT_RATIO,
    best_text_color,
    configure_vertical_4k60,
    configure_vertical_preview,
    contrast_ratio,
    ensure_contrast,
    validate_arabic_font_size,
    validate_shorts_palette,
    wcag_ok,
)
from thumbnail_gen import (
    DEFAULT_MANIFEST_JSON,
    DEFAULT_OUTPUT_PNG,
    THUMB_HEIGHT,
    THUMB_WIDTH,
    TIMESTAMP_EXCLUSION_BOX,
    ThumbnailSpec,
    generate_thumbnail,
    hex_to_rgb,
    measure_region_contrast,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# 1. Native 9:16 Vertical Shorts Config (2160x3840 @ 60fps)
# ---------------------------------------------------------------------------
def test_vertical_4k60_config_exact_dimensions_and_aspect_ratio():
    cfg = configure_vertical_4k60()
    assert cfg["pixel_width"] == 2160
    assert cfg["pixel_height"] == 3840
    assert cfg["frame_rate"] == 60
    assert cfg["frame_width"] == 9.0
    assert cfg["frame_height"] == 16.0
    assert abs(cfg["aspect_ratio"] - VERTICAL_ASPECT_RATIO) < 1e-6
    assert abs((cfg["frame_width"] / cfg["frame_height"]) - VERTICAL_ASPECT_RATIO) < 1e-6
    assert cfg["background_color"] == DARK_INDIGO


def test_vertical_preview_config_rejects_non_9_16():
    preview = configure_vertical_preview(1080, 1920, 30)
    assert preview["pixel_width"] == 1080
    assert preview["pixel_height"] == 1920
    assert abs(preview["aspect_ratio"] - VERTICAL_ASPECT_RATIO) < 1e-6

    with pytest.raises(ValueError, match="9:16"):
        configure_vertical_preview(1920, 1080, 30)


# ---------------------------------------------------------------------------
# 2. Strict Minimum Arabic Font Size >= 42pt
# ---------------------------------------------------------------------------
def test_minimum_arabic_font_size_enforced():
    assert MIN_ARABIC_FONT_SIZE == 42
    assert validate_arabic_font_size(42) == 42.0
    assert validate_arabic_font_size(56) == 56.0

    for bad_size in (18, 28, 36, 41, 41.9):
        with pytest.raises(ValueError, match="42"):
            validate_arabic_font_size(bad_size)
        with pytest.raises(ValueError, match="42"):
            short_ar("تجربة", size=bad_size)

    with pytest.raises(ValueError, match="42"):
        vertical_caption_bar("ترجمة قصيرة", font_size=38)


# ---------------------------------------------------------------------------
# 3. 3-5-10-20s Retention Hook Cadence Structure & Metadata
# ---------------------------------------------------------------------------
def test_retention_3_5_10_20s_cadence_structure():
    ids = [b.beat_id for b in DEFAULT_RETENTION_BEATS]
    assert ids == [
        "HOOK_0_3S",
        "PROMISE_3_5S",
        "ESCALATE_5_10S",
        "PAYOFF_10_20S",
        "BRIDGE_OUTRO",
    ]
    starts = [b.start_s for b in DEFAULT_RETENTION_BEATS]
    ends = [b.end_s for b in DEFAULT_RETENTION_BEATS]
    assert starts == [0.0, 3.0, 5.0, 10.0, 20.0]
    assert ends[:4] == [3.0, 5.0, 10.0, 20.0]
    for beat in DEFAULT_RETENTION_BEATS:
        meta = beat.to_dict()
        assert meta["duration_s"] > 0
        assert meta["purpose"]
        assert meta["cue_text"]


# ---------------------------------------------------------------------------
# 4. Fixed brand/logo_nobg.svg Top-Left Safe Placement & Zero Collision
# ---------------------------------------------------------------------------
def test_fixed_logo_top_left_safe_placement_and_no_collision():
    assert LOGO_SVG_PATH.is_file()
    configure_vertical_preview(540, 960, 30)

    scene = VerticalShortScene()
    scene.setup()

    hook = vertical_hook_card(
        question="تطبيقات التوصيل راح تصير أغلى؟",
        subline="حسبناها بالأرقام الرسمية",
    )
    scene.place_hero(hook, y_center=1.2)
    cap = vertical_caption_bar("هل ضرائب التطبيقات تزيد كلفة جيبك؟")
    scene.set_caption(cap)
    scene.add(hook, cap)

    assert scene.channel_logo in scene.mobjects
    # Logo must be top-left
    assert scene.channel_logo.get_left()[0] >= SAFE_X_MIN - 0.05
    assert scene.channel_logo.get_right()[0] < 0.0
    assert scene.channel_logo.get_bottom()[1] > hook.get_top()[1]

    # Caption must be strictly above platform UI exclusion zone
    assert cap.get_bottom()[1] >= PLATFORM_UI_EXCLUSION_Y

    report = scene.validate_vertical_layout(content_mobjects=[hook], caption_mobject=cap)
    assert report["ok"], f"Layout validation failed: {report['errors']}"
    assert report["audited_fonts"] >= 3
    assert report["audited_contrasts"] >= 3


# ---------------------------------------------------------------------------
# 5. Multicolor SVG Icon Loader Against Real Bundled Icons
# ---------------------------------------------------------------------------
@pytest.mark.parametrize(
    "name,pack",
    [
        ("wallet", "fa_pro/duotone"),
        ("coins", "fa_pro/duotone"),
        ("cash-stack", "bootstrap"),
        ("verified", "material/rounded"),
    ],
)
def test_multicolor_svg_icon_loader_real_bundled_icons(name, pack):
    path = discover_icon_path(name, pack=pack)
    assert path.is_file()
    assert path.suffix == ".svg"

    icon_mob = load_multicolor_icon(name, pack=pack, primary_color=GOLD, secondary_color="#38BDF8")
    assert icon_mob.width > 0 and icon_mob.height > 0
    assert icon_mob.icon_path == path
    # Must carry multiple distinct colors (never flat single-color wall)
    assert len(set(icon_mob.icon_colors)) >= 2


# ---------------------------------------------------------------------------
# 6. `%` Visually Left of Number & RTL Right-to-Left Ordering
# ---------------------------------------------------------------------------
def test_percent_visually_left_of_number_and_rtl_ordering():
    pct = short_pct("94", size=60, color=GOLD, bg_color=SURFACE)
    assert pct.pct_mobject.get_right()[0] < pct.num_mobject.get_left()[0], (
        "% symbol must be visually LEFT of the number"
    )

    bar = short_rtl_bar(percent=65.0, width=5.6)
    # RTL bar starts at 0 on RIGHT edge and fills leftward
    assert abs(bar.fill_bar.get_right()[0] - bar.track.get_right()[0]) < 1e-3
    assert bar.fill_bar.get_left()[0] > bar.track.get_left()[0]

    comp = vertical_comparison_card(
        title="المبيعات مقابل سقف الضريبة",
        right_label="حجم التجارة",
        right_value="5.5 مليار",
        left_label="سقف الضريبة",
        left_value="82.5 مليون",
    )
    # Right tile is visually to the RIGHT of left tile (RTL reading order)
    assert comp.right_tile.get_center()[0] > comp.left_tile.get_center()[0]
    assert comp.get_left()[0] >= SAFE_X_MIN - 0.05
    assert comp.get_right()[0] <= SAFE_X_MAX + 0.05

    bridge = vertical_bridge_cta_card(
        headline="شوف الحساب الكامل",
        subline="الرابط بأول تعليق",
    )
    assert bridge.width <= (SAFE_X_MAX - SAFE_X_MIN) + 0.05


# ---------------------------------------------------------------------------
# 7. WCAG 2.2 AA Contrast Verification (Shorts Palette & Cards)
# ---------------------------------------------------------------------------
def test_wcag_contrast_helpers_and_shorts_palette():
    report = validate_shorts_palette()
    assert all(ratio >= 4.5 for ratio in report.values())
    assert wcag_ok("#FFFFFF", DARK_INDIGO)
    assert not wcag_ok("#220044", DARK_INDIGO)
    assert best_text_color(DARK_INDIGO) in ("#FFFFFF", "#FFF7E6")
    fixed = ensure_contrast("#220044", DARK_INDIGO)
    assert contrast_ratio(fixed, DARK_INDIGO) >= 4.5


# ---------------------------------------------------------------------------
# 8. 4K 16:9 Institutional Thumbnail Generator & Deliverable Verification
# ---------------------------------------------------------------------------
def test_thumbnail_generator_rejects_channel_logo(tmp_path):
    with pytest.raises(ValueError, match="logo"):
        ThumbnailSpec(
            output_path=tmp_path / "bad.png",
            manifest_path=None,
            include_logo=True,
        ).validate()

    with pytest.raises(ValueError, match="logo"):
        ThumbnailSpec(
            output_path=tmp_path / "bad2.png",
            manifest_path=None,
            icon_path="brand/logo_nobg.svg",
        ).validate()


def test_thumbnail_generator_4k_output_contrast_bg_and_safe_zones(tmp_path):
    out_png = tmp_path / "test_thumb_4k.png"
    out_json = tmp_path / "test_manifest.json"
    spec = ThumbnailSpec(
        question_primary="تخلصك من الورق؟",
        question_secondary="لو ضرائب عالتوصيل؟",
        highlight_badge="بالأرقام الرسمية",
        output_path=out_png,
        manifest_path=out_json,
        include_logo=False,
    )
    meta = generate_thumbnail(spec)

    assert out_png.is_file()
    assert out_json.is_file()
    assert meta["has_channel_logo"] is False
    assert meta["width"] == THUMB_WIDTH == 3840
    assert meta["height"] == THUMB_HEIGHT == 2160

    img = Image.open(out_png)
    assert img.size == (3840, 2160)
    assert img.mode == "RGB"

    # Corner background pixels must reflect dark indigo #12002B base (not pure black, not white)
    arr = np.asarray(img, dtype=np.float32)
    corner_rgb = arr[20:80, 20:80].mean(axis=(0, 1))
    expected_bg = np.array(hex_to_rgb(DARK_INDIGO), dtype=np.float32)
    assert np.linalg.norm(corner_rgb - expected_bg) < 28.0
    assert corner_rgb[2] > corner_rgb[0] > corner_rgb[1]  # Indigo signature (B > R > G)

    # Both Arabic question regions must have non-empty crisp bright glyphs and >= 4.5:1 WCAG AA
    for key in ("question_primary", "question_secondary"):
        assert meta["wcag_contrast"][key] >= 4.5
        x0, y0, x1, y1 = meta["rendered_boxes"][key]
        crop = arr[y0:y1, x0:x1]
        # Verify bright rendered text pixels exist inside the question bounding box
        bright_pixels = int((crop.max(axis=2) > 180).sum())
        assert bright_pixels > 5000, f"Question {key} rendered too few bright glyph pixels."

        # Verify zero overlap with bottom-right YouTube timestamp exclusion zone
        tx0, ty0, tx1, ty1 = TIMESTAMP_EXCLUSION_BOX
        overlaps_ts = not (x1 <= tx0 or tx1 <= x0 or y1 <= ty0 or ty1 <= y0)
        assert not overlaps_ts, f"{key} invades bottom-right timestamp exclusion zone."

    # Verify timestamp corner itself remains clean background (no bright text/badges)
    tx0, ty0, tx1, ty1 = TIMESTAMP_EXCLUSION_BOX
    ts_crop = arr[ty0:ty1, tx0:tx1]
    assert float(ts_crop.mean()) < 45.0


def test_deliverable_thumbnail_exists_and_matches_4k_spec():
    assert DEFAULT_OUTPUT_PNG.is_file(), f"Missing deliverable thumbnail at {DEFAULT_OUTPUT_PNG}"
    assert DEFAULT_MANIFEST_JSON.is_file(), f"Missing deliverable manifest at {DEFAULT_MANIFEST_JSON}"

    img = Image.open(DEFAULT_OUTPUT_PNG)
    assert img.size == (3840, 2160)

    manifest = json.loads(DEFAULT_MANIFEST_JSON.read_text(encoding="utf-8"))
    assert manifest["has_channel_logo"] is False
    assert manifest["width"] == 3840 and manifest["height"] == 2160
    assert manifest["wcag_contrast"]["question_primary"] >= 4.5
    assert manifest["wcag_contrast"]["question_secondary"] >= 4.5


# ---------------------------------------------------------------------------
# 9. Strict Guard: IMAGE-SOURCES.md Must Not Exist or Be Referenced
# ---------------------------------------------------------------------------
def test_no_image_sources_md_exists_or_referenced():
    forbidden_name = "IMAGE-SOURCES" + ".md"
    assert not (REPO_ROOT / forbidden_name).exists()

    created_files = [
        REPO_ROOT / "shorts" / "__init__.py",
        REPO_ROOT / "shorts" / "theme.py",
        REPO_ROOT / "shorts" / "cards.py",
        REPO_ROOT / "shorts" / "scene.py",
        REPO_ROOT / "thumbnail_gen.py",
        DEFAULT_MANIFEST_JSON,
    ]
    for path in created_files:
        assert path.is_file()
        content = path.read_text(encoding="utf-8")
        assert forbidden_name not in content, f"{forbidden_name} referenced in {path}"
