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
10. Strict guard confirming zero forbidden illustration disclaimer phrase (or variants)
    across `shorts/`, `thumbnail_gen.py`, `deliver/thumbnails/`, and `tests/test_shorts_thumbnails.py`.
11. Strict `Noto Kufi Arabic` enforcement (zero fallback to DejaVu, Arial, sans-serif,
    or `ImageFont.load_default()`) across both `shorts/` and `thumbnail_gen.py`.
"""
from __future__ import annotations

import ast
import json
import subprocess
from pathlib import Path

import numpy as np
import pytest
from manim import ImageMobject, MarkupText, SVGMobject, ThreeDScene
from PIL import Image

import shorts.cards as shorts_cards
import shorts.theme as shorts_theme
from pipeline import theme as root_theme
from pipeline import thumbnail_gen
from shorts.captions import (
    BRIGHT_FRAME_HEX,
    DEFAULT_CAPTION_STYLE,
    LRI,
    PDI,
    RLM,
    format_rtl_bidi_cue,
    validate_caption_cues,
    validate_rtl_bidi_text,
    validate_webvtt,
    verify_caption_bright_frame_contrast,
)
from shorts.cards import (
    AR_FONT,
    discover_icon_path,
    ensure_noto_kufi_available,
    load_multicolor_icon,
    measure_effective_font_size,
    short_ar,
    short_num,
    short_pct,
    short_rtl_bar,
    validate_strict_noto_kufi_font,
    vertical_3d_bar_chart,
    vertical_3d_metric_gauge,
    vertical_3d_plaque,
    vertical_bridge_cta_card,
    vertical_caption_bar,
    vertical_comparison_card,
    vertical_hook_card,
    vertical_metric_card,
)
from shorts.scene import (
    DEFAULT_RETENTION_BEATS,
    IraqTrillionShortScene,
    LOGO_PNG_PATH,
    LOGO_SVG_PATH,
    VerticalShortScene,
)
from shorts.theme import (
    BOTTOM_EXCLUSION_RATIO,
    DARK_INDIGO,
    FRAME_HEIGHT,
    FRAME_WIDTH,
    GOLD,
    LEFT_MARGIN_RATIO,
    MIN_ARABIC_FONT_SIZE,
    PLATFORM_UI_EXCLUSION_Y,
    RIGHT_EXCLUSION_RATIO,
    SAFE_CENTER_X,
    SAFE_X_MAX,
    SAFE_X_MIN,
    SURFACE,
    TOP_MARGIN_Y,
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
from pipeline.thumbnail_gen import (
    DEFAULT_AB_VARIANTS,
    DEFAULT_MANIFEST_JSON,
    DEFAULT_OUTPUT_PNG,
    REQUIRED_FONT_FAMILY,
    THUMB_HEIGHT,
    THUMB_WIDTH,
    TIMESTAMP_EXCLUSION_BOX,
    ThumbnailSpec,
    build_default_ab_specs,
    generate_ab_variants,
    generate_thumbnail,
    hex_to_rgb,
    load_noto_kufi_font,
    resolve_noto_kufi_bold,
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
        title="المبيعات مقابل ضريبة الأرباح",
        right_label="حجم التجارة",
        right_value="5.6 مليار",
        left_label="ضريبة الأرباح",
        left_value="84–168 مليون",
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
            icon_path="assets/brand/logo_nobg.svg",
        ).validate()


def test_thumbnail_generator_4k_output_contrast_bg_and_safe_zones(tmp_path):
    out_png = tmp_path / "test_thumb_4k.png"
    out_json = tmp_path / "test_manifest.json"
    spec = ThumbnailSpec(
        question_primary="تخلصك من الورق؟",
        question_secondary="لو ضرائب عالتوصيل؟",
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
        REPO_ROOT / "videos" / "iraq-digital-govt" / "shorts" / "__init__.py",
        REPO_ROOT / "videos" / "iraq-digital-govt" / "shorts" / "theme.py",
        REPO_ROOT / "videos" / "iraq-digital-govt" / "shorts" / "cards.py",
        REPO_ROOT / "videos" / "iraq-digital-govt" / "shorts" / "scene.py",
        REPO_ROOT / "pipeline" / "thumbnail_gen.py",
        DEFAULT_MANIFEST_JSON,
    ]
    for path in created_files:
        assert path.is_file()
        content = path.read_text(encoding="utf-8")
        assert forbidden_name not in content, f"{forbidden_name} referenced in {path}"


# ---------------------------------------------------------------------------
# 10. Strict Guard: Zero Forbidden Illustration Disclaimer Phrase (or Variants)
# ---------------------------------------------------------------------------
def test_zero_forbidden_illustration_disclaimer_phrase():
    # Construct forbidden patterns via Unicode escapes so the literal phrase never
    # appears anywhere in the test file itself either.
    w_rasm = "\u0631\u0633\u0645"
    w_tawdihi = "\u062a\u0648\u0636\u064a\u062d\u064a"
    w_bas = "\u0628\u0633"
    w_mu = "\u0645\u0648"
    w_bmaqas = "\u0628\u0645\u0642\u0627\u0633"

    forbidden_variants = (
        f"{w_rasm} {w_tawdihi} - {w_bas} {w_mu} {w_bmaqas}",
        f"{w_rasm} {w_tawdihi}",
        f"{w_bas} {w_mu} {w_bmaqas}",
        f"{w_mu} {w_bmaqas}",
        w_bmaqas,
    )

    text_targets = [
        *sorted((REPO_ROOT / "videos" / "iraq-digital-govt" / "shorts").glob("*.py")),
        REPO_ROOT / "pipeline" / "thumbnail_gen.py",
        REPO_ROOT / "tests" / "test_shorts_thumbnails.py",
        *sorted(
            p
            for p in (REPO_ROOT / "deliver" / "thumbnails").glob("*")
            if p.suffix.lower() in {".json", ".txt", ".md", ".svg", ".py"}
        ),
    ]
    assert len(text_targets) >= 7
    for path in text_targets:
        assert path.is_file()
        content = path.read_text(encoding="utf-8")
        for variant in forbidden_variants:
            assert variant not in content, f"Forbidden phrase variant found in {path}"


# ---------------------------------------------------------------------------
# 11. Strict `Noto Kufi Arabic` Font Enforcement (Zero Fallback)
# ---------------------------------------------------------------------------
def test_shorts_strict_noto_kufi_arabic_enforcement(monkeypatch):
    assert AR_FONT == "Noto Kufi Arabic"
    assert ensure_noto_kufi_available().is_file()
    assert validate_strict_noto_kufi_font("Noto Kufi Arabic") == "Noto Kufi Arabic"

    # Reject any non-Noto-Kufi font (DejaVu, Arial, sans-serif, empty, None)
    for bad_font in ("DejaVu Sans", "Arial", "sans-serif", "Liberation Sans", "", "   ", None):
        with pytest.raises(ValueError, match="Noto Kufi Arabic"):
            validate_strict_noto_kufi_font(bad_font)
        with pytest.raises(ValueError, match="Noto Kufi Arabic"):
            short_ar("تجربة", font=bad_font)
        with pytest.raises(ValueError, match="Noto Kufi Arabic"):
            short_num("94", font=bad_font)
        with pytest.raises(ValueError, match="Noto Kufi Arabic"):
            short_pct("94", font=bad_font)

    # AST audit of all shorts/*.py: every MarkupText call must specify `font=`, zero Text() calls
    for py_file in sorted((REPO_ROOT / "videos" / "iraq-digital-govt" / "shorts").glob("*.py")):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                func_name = (
                    node.func.id
                    if isinstance(node.func, ast.Name)
                    else node.func.attr
                    if isinstance(node.func, ast.Attribute)
                    else None
                )
                assert func_name != "Text", f"Forbidden manim.Text() call in {py_file}"
                if func_name == "MarkupText":
                    kw_names = {kw.arg for kw in node.keywords}
                    assert "font" in kw_names, f"MarkupText missing explicit font= in {py_file}"

    # Runtime audit: every MarkupText across all Shorts cards & helpers uses strictly Noto Kufi Arabic
    samples = [
        short_ar("الفرقدي العراقي"),
        short_num("5.6"),
        short_pct("94"),
        vertical_hook_card("تطبيقات التوصيل راح تصير أغلى؟", "حسبناها بالأرقام الرسمية"),
        vertical_metric_card("النقد خارج المصارف", "94", is_percent=True, caption="البنك المركزي"),
        vertical_comparison_card("المبيعات مقابل الضريبة", "حجم التجارة", "5.6 مليار", "ضريبة الأرباح", "84–168 مليون"),
        vertical_bridge_cta_card("شوف الحساب الكامل", "الرابط بأول تعليق"),
        vertical_caption_bar("الحساب الكامل بالأرقام الرسمية"),
    ]
    checked_markup = 0
    for root in samples:
        for mob in root.get_family():
            if isinstance(mob, MarkupText):
                checked_markup += 1
                assert mob.font == "Noto Kufi Arabic"
                assert getattr(mob, "font_family", None) == "Noto Kufi Arabic"
    assert checked_markup >= 12

    # Fontconfig fallback (e.g. DejaVu Sans when Noto Kufi Arabic is absent) MUST raise FileNotFoundError
    monkeypatch.setattr(
        shorts_cards.subprocess,
        "check_output",
        lambda *args, **kwargs: "DejaVu Sans\t/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf\n",
    )
    with pytest.raises(FileNotFoundError, match="Noto Kufi Arabic"):
        shorts_cards._resolve_installed_noto_kufi(search_paths=[])

    # VerticalShortScene.validate_vertical_layout() must reject non-Noto-Kufi MarkupText
    configure_vertical_preview(540, 960, 30)
    scene = VerticalShortScene()
    scene.setup()
    bad_text = MarkupText("test", font="DejaVu Sans", font_size=48)
    bad_text.move_to([0.0, 1.0, 0.0])
    report = scene.validate_vertical_layout(content_mobjects=[bad_text])
    assert not report["ok"]
    assert any("Noto Kufi Arabic" in err for err in report["errors"])


def test_thumbnail_gen_strict_noto_kufi_arabic_enforcement(monkeypatch):
    assert REQUIRED_FONT_FAMILY == "Noto Kufi Arabic"

    # Source/AST guard: thumbnail_gen.py must never call ImageFont.load_default()
    src = (REPO_ROOT / "pipeline" / "thumbnail_gen.py").read_text(encoding="utf-8")
    tree = ast.parse(src, filename="thumbnail_gen.py")
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            assert node.func.attr != "load_default", "ImageFont.load_default() is strictly forbidden"

    # Valid resolution & loading must strictly yield Noto Kufi Arabic
    font_path = resolve_noto_kufi_bold()
    assert font_path.is_file()
    assert "notokufiarabic" in font_path.name.lower()
    loaded = load_noto_kufi_font(font_path, size=72)
    assert loaded.getname()[0] == "Noto Kufi Arabic"

    # Missing file must raise FileNotFoundError (no silent fallback)
    with pytest.raises(FileNotFoundError, match="does not exist"):
        load_noto_kufi_font(Path("/nonexistent/NotoKufiArabic-Bold.ttf"), size=72)

    # Non-Noto-Kufi font file (e.g. DejaVu Sans) must be rejected with ValueError
    dejavu_candidates = list(Path("/usr/share/fonts").rglob("DejaVuSans*.ttf"))
    if dejavu_candidates:
        with pytest.raises(ValueError, match="Noto Kufi Arabic"):
            load_noto_kufi_font(dejavu_candidates[0], size=72)

    # Fontconfig returning a fallback font when Noto Kufi Arabic is missing MUST raise FileNotFoundError
    monkeypatch.setattr(
        thumbnail_gen.subprocess,
        "check_output",
        lambda *args, **kwargs: "DejaVu Sans\t/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf\n",
    )
    with pytest.raises(FileNotFoundError, match="Noto Kufi Arabic"):
        resolve_noto_kufi_bold(search_paths=[])

    # Fontconfig execution error MUST also raise FileNotFoundError (no fallback)
    def _fail_fc(*args, **kwargs):
        raise subprocess.CalledProcessError(1, "fc-match")

    monkeypatch.setattr(thumbnail_gen.subprocess, "check_output", _fail_fc)
    with pytest.raises(FileNotFoundError, match="Noto Kufi Arabic"):
        resolve_noto_kufi_bold(search_paths=[])

    # Deliverable manifest must explicitly record Noto Kufi Arabic
    manifest = json.loads(DEFAULT_MANIFEST_JSON.read_text(encoding="utf-8"))
    assert manifest["font_family"] == "Noto Kufi Arabic"


# ---------------------------------------------------------------------------
# 12. Full Platform UI Safe Zones (>=35% Bottom, >=17.8% Right) & Canonical WCAG Reuse
# ---------------------------------------------------------------------------
def test_vertical_platform_safe_zones_and_canonical_wcag_reuse():
    bottom_ratio = (PLATFORM_UI_EXCLUSION_Y - (-FRAME_HEIGHT / 2.0)) / FRAME_HEIGHT
    right_ratio = (FRAME_WIDTH / 2.0 - SAFE_X_MAX) / FRAME_WIDTH
    left_ratio = (SAFE_X_MIN - (-FRAME_WIDTH / 2.0)) / FRAME_WIDTH

    assert BOTTOM_EXCLUSION_RATIO >= 0.35
    assert bottom_ratio >= 0.35 - 1e-6
    assert RIGHT_EXCLUSION_RATIO >= 0.178
    assert right_ratio >= 0.178 - 1e-6
    assert LEFT_MARGIN_RATIO >= 0.044 and left_ratio >= 0.044 - 1e-6
    assert TOP_MARGIN_Y < FRAME_HEIGHT / 2.0

    # Canonical WCAG contrast helpers reused directly from root theme.py (no duplicated math)
    assert shorts_theme.contrast_ratio is root_theme.contrast_ratio
    assert shorts_theme.luminance is root_theme.luminance
    assert shorts_theme.wcag_ok is root_theme.wcag_ok
    assert thumbnail_gen.contrast_ratio is root_theme.contrast_ratio
    assert thumbnail_gen.luminance is root_theme.luminance

    # Layout validator must reject elements invading right >= 17.8% rail or bottom >= 35% zone
    configure_vertical_preview(540, 960, 30)
    scene = VerticalShortScene()
    scene.setup()

    intruder_right = short_ar("تجاوز يمين", size=44)
    intruder_right.move_to([FRAME_WIDTH / 2.0 - 0.4, 2.0, 0.0])
    rep_r = scene.validate_vertical_layout(content_mobjects=[intruder_right])
    assert not rep_r["ok"]
    assert any("right rail" in err for err in rep_r["errors"])

    intruder_bottom = short_ar("تجاوز أسفل", size=44)
    intruder_bottom.move_to([SAFE_CENTER_X, PLATFORM_UI_EXCLUSION_Y - 1.2, 0.0])
    rep_b = scene.validate_vertical_layout(content_mobjects=[intruder_bottom])
    assert not rep_b["ok"]
    assert any("bottom UI zone" in err for err in rep_b["errors"])


# ---------------------------------------------------------------------------
# 13. Canonical arabic_text.py Routing & Post-Scaling Effective Font-Size Audit (>= 42pt)
# ---------------------------------------------------------------------------
def test_canonical_arabic_routing_and_post_scaling_font_audit():
    # Canonical arabic_text.ar() attaches `_nested` metadata (baa-dot & kaf-hamza nesting)
    mob = short_ar("بلا بيان كوكب", size=48)
    assert hasattr(mob, "_nested")
    assert measure_effective_font_size(mob) == 48.0

    # Scaling down below 42pt MUST be caught by measure_effective_font_size() & validate_vertical_layout()
    mob.scale(0.5)
    eff = measure_effective_font_size(mob)
    assert eff is not None and eff < MIN_ARABIC_FONT_SIZE

    configure_vertical_preview(540, 960, 30)
    scene = VerticalShortScene()
    scene.setup()
    mob.move_to([SAFE_CENTER_X, 2.0, 0.0])
    report = scene.validate_vertical_layout(content_mobjects=[mob])
    assert not report["ok"]
    assert report["min_effective_font_size"] < MIN_ARABIC_FONT_SIZE
    assert any("Post-scaling effective font size" in err for err in report["errors"])


# ---------------------------------------------------------------------------
# 14. Full-Color PNG Shorts Channel Logo (Zero Solid-Black SVGMobject)
# ---------------------------------------------------------------------------
def test_full_color_png_channel_logo_no_black_svgmobject():
    assert LOGO_PNG_PATH.is_file()
    configure_vertical_preview(540, 960, 30)
    scene = VerticalShortScene()
    scene.setup()

    assert isinstance(scene.channel_logo, ImageMobject)
    assert not isinstance(scene.channel_logo, SVGMobject)
    assert scene.channel_logo.logo_source_path.suffix.lower() == ".png"

    # Validator must reject a raw SVGMobject logo
    fake_svg_logo = SVGMobject(str(LOGO_SVG_PATH)).scale_to_fit_width(1.3).move_to([-3.3, 6.1, 0.0])
    scene.channel_logo = fake_svg_logo
    scene.add(fake_svg_logo)
    rep = scene.validate_vertical_layout(content_mobjects=[])
    assert not rep["ok"]
    assert any("ImageMobject PNG" in err for err in rep["errors"])


# ---------------------------------------------------------------------------
# 15. Shorts Captions: RTL BiDi Isolation, WebVTT Headers & Bright-Frame (#FFFFFF) Contrast
# ---------------------------------------------------------------------------
def test_shorts_captions_rtl_bidi_webvtt_and_bright_frame_contrast():
    raw_mixed = "النقد 94% خارج المصارف و $5.6B عبر GTMI"
    formatted = format_rtl_bidi_cue(raw_mixed)
    assert RLM in formatted
    assert LRI in formatted and PDI in formatted

    bidi_ok = validate_rtl_bidi_text(formatted)
    assert bidi_ok["ok"], f"BiDi validation failed: {bidi_ok['errors']}"
    assert bidi_ok["isolated_spans"] >= 3

    # Unisolated numbers inside Arabic text MUST fail validation
    bidi_bad = validate_rtl_bidi_text(f"{RLM}النقد 94% خارج المصارف")
    assert not bidi_bad["ok"]
    assert any("unisolated" in err for err in bidi_bad["errors"])

    # Legacy directional override MUST fail validation
    bidi_override = validate_rtl_bidi_text("\u202Eالنقد خارج المصارف")
    assert not bidi_override["ok"]

    # WebVTT & SRT export from VerticalShortScene (Netflix-segmented: PAYOFF_10_20S split <= 7.0s)
    configure_vertical_preview(540, 960, 30)
    scene = VerticalShortScene()
    scene.setup()
    cues = scene.build_caption_cues()
    assert len(cues) == 6
    cue_report = validate_caption_cues(cues)
    assert cue_report["ok"], f"Caption cues invalid: {cue_report['errors']}"

    vtt = scene.export_captions_vtt(language="ar")
    assert vtt.startswith("WEBVTT\n")
    assert "Kind: captions" in vtt
    assert "Language: ar" in vtt
    vtt_report = validate_webvtt(vtt)
    assert vtt_report["ok"], f"WebVTT invalid: {vtt_report['errors']}"
    assert vtt_report["cue_count"] == 6

    srt = scene.export_captions_srt()
    assert "00:00:00,000 --> 00:00:02,915" in srt

    # Bright-frame (#FFFFFF) alpha-composited WCAG 2.2 AA contrast >= 4.5:1
    bf = verify_caption_bright_frame_contrast(
        text_hex="#FFFFFF",
        backing_hex=DARK_INDIGO,
        backing_opacity=0.92,
        bright_frame_hex=BRIGHT_FRAME_HEX,
    )
    assert bf["ok"]
    assert bf["contrast_ratio"] >= 4.5

    # Low opacity backing (< 0.85) MUST fail bright-frame check
    bf_low = verify_caption_bright_frame_contrast(
        text_hex="#FFFFFF",
        backing_hex=DARK_INDIGO,
        backing_opacity=0.40,
        bright_frame_hex=BRIGHT_FRAME_HEX,
    )
    assert not bf_low["ok"]

    with pytest.raises(ValueError, match="backing_opacity"):
        vertical_caption_bar("نص تجريبي", backing_opacity=0.50)

    # FFmpeg ASS style parameters enforce Noto Kufi Arabic, BorderStyle=3, >=35% MarginV & >=17.8% MarginR
    ass = DEFAULT_CAPTION_STYLE.to_ffmpeg_ass_style(1080, 1920)
    assert ass["Fontname"] == "Noto Kufi Arabic"
    assert ass["Fontsize"] >= 42
    assert ass["BorderStyle"] == 3
    assert ass["MarginV"] >= int(1920 * 0.35)
    assert ass["MarginR"] >= int(1080 * 0.178)
    force_style = DEFAULT_CAPTION_STYLE.to_ffmpeg_force_style(1080, 1920)
    assert "Fontname=Noto Kufi Arabic" in force_style
    assert "BorderStyle=3" in force_style


# ---------------------------------------------------------------------------
# 16. True-3D Components in shorts/ (via components/three_d.py) & 25s Cadence + SFX Hooks
# ---------------------------------------------------------------------------
def test_shorts_true_3d_components_and_sfx_timeline_hooks():
    assert issubclass(VerticalShortScene, ThreeDScene)
    assert issubclass(IraqTrillionShortScene, ThreeDScene)

    configure_vertical_preview(540, 960, 30)
    scene = VerticalShortScene()
    scene.setup()

    gauge = vertical_3d_metric_gauge(
        label="النقد خارج المصارف",
        fraction=0.94,
        center_label="94",
        caption="البنك المركزي العراقي",
    )
    assert gauge.is_three_d is True
    assert gauge.three_d_source == "components.three_d.radial_gauge_3d"

    chart = vertical_3d_bar_chart(
        title="التجارة مقابل الضريبة",
        values=[5.6, 0.084],
        labels=["التجارة", "الضريبة"],
    )
    assert chart.is_three_d is True
    assert chart.three_d_source == "components.three_d.bar_chart_3d"

    plaque = vertical_3d_plaque(
        title="الاقتصاد الرقمي",
        value_text="94%",
        is_percent=True,
    )
    assert plaque.is_three_d is True
    assert plaque.three_d_source == "components.three_d.institutional_plaque_3d"

    scene.place_hero(gauge, y_center=2.40)
    cap = vertical_caption_bar("الحساب الكامل والاختبارات بالرابط")
    scene.set_caption(cap)
    scene.add(gauge)

    rep = scene.validate_vertical_layout(content_mobjects=[gauge], caption_mobject=cap)
    assert rep["ok"], f"3D Short layout validation failed: {rep['errors']}"
    assert rep["has_three_d"] is True
    assert rep["min_effective_font_size"] >= 42.0
    assert rep["caption_bright_frame_contrast"] >= 4.5

    # Full 25s retention cadence + SFX timeline hooks
    assert DEFAULT_RETENTION_BEATS[-1].end_s == 25.0
    ev = scene.cue_sound("hero_pop", time_s=0.0, note="HOOK_0_3S")
    assert ev["type"] == "hero_pop"
    assert len(scene.get_sfx_timeline()) == 1


# ---------------------------------------------------------------------------
# 17. Multi-Variant A/B/C 4K Institutional Thumbnails & Deliverable Manifest
# ---------------------------------------------------------------------------
def test_multi_variant_ab_4k_thumbnails_and_deliverable_manifest(tmp_path):
    assert len(DEFAULT_AB_VARIANTS) >= 3
    specs = build_default_ab_specs(output_dir=tmp_path)
    ab_manifest = generate_ab_variants(
        specs=specs,
        output_dir=tmp_path,
        primary_output_path=tmp_path / "primary_4k.png",
        manifest_path=tmp_path / "manifest.json",
    )
    assert ab_manifest["ab_test_ready"] is True
    assert ab_manifest["variant_count"] == 3
    assert set(ab_manifest["variants"].keys()) == {"variant_a", "variant_b", "variant_c"}

    styles = set()
    for vid, vmeta in ab_manifest["variants"].items():
        vpath = Path(vmeta["output_path"])
        assert vpath.is_file(), f"Missing generated variant {vid}"
        assert vmeta["width"] == 3840 and vmeta["height"] == 2160
        assert vmeta["has_channel_logo"] is False
        assert vmeta["font_family"] == "Noto Kufi Arabic"
        assert vmeta["bg_color"] == DARK_INDIGO
        assert vmeta["wcag_contrast"]["question_primary"] >= 4.5
        assert vmeta["wcag_contrast"]["question_secondary"] >= 4.5
        styles.add(vmeta["hero_style"])
    assert len(styles) == 3

    # Verify committed deliverable manifest & all 3 variant PNGs under deliver/thumbnails/
    deliver_manifest = json.loads(DEFAULT_MANIFEST_JSON.read_text(encoding="utf-8"))
    assert deliver_manifest["ab_test_ready"] is True
    assert deliver_manifest["variant_count"] >= 3
    for vid, vmeta in deliver_manifest["variants"].items():
        vfile = REPO_ROOT / "deliver" / "thumbnails" / Path(vmeta["output_path"]).name
        assert vfile.is_file(), f"Missing deliverable thumbnail for {vid}: {vfile}"
        with Image.open(vfile) as im:
            assert im.size == (3840, 2160)


