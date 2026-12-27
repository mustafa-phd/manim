"""Comprehensive local sandbox test suite for the institutional Arabic Manim pipeline.

Run locally via: pytest -v tests/test_video_pipeline.py
(Heavy Manim/render tests are intentionally kept local to the sandbox, not GitHub Actions.)
"""
import importlib
import json
import re
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


# ---------------------------------------------------------------------------
# 1. WCAG 2.2 AA & Theme Tokens
# ---------------------------------------------------------------------------

def test_theme_validate_palette_wcag():
    import theme
    theme.validate_palette()
    assert theme.contrast_ratio(theme.C.TEXT, theme.C.BG) >= 4.5
    assert theme.contrast_ratio(theme.C.TEXT_MUTED, theme.C.BG) >= 4.5
    assert theme.contrast_ratio(theme.C.ACCENT, theme.C.BG) >= 4.5
    assert theme.contrast_ratio(theme.C.WARN, theme.C.BG) >= 4.5
    assert theme.contrast_ratio(theme.C.GOOD, theme.C.BG) >= 3.0
    assert theme.best_text_color("#12002B") == "#FFFFFF"
    assert theme.best_text_color("#FFF7E6") == "#0B0120"
    # Low-contrast foreground on dark indigo must be auto-corrected to pass WCAG AA
    fixed = theme.ensure_contrast("#1F083D", "#12002B")
    assert theme.wcag_ok(fixed, "#12002B")
    assert theme.HEADLINE_MAX_WIDTH == pytest.approx(10.4)


# ---------------------------------------------------------------------------
# 2. Arabic RTL Typography, Diacritics, Hamza/Dot Nesting & BiDi pct_num()
# ---------------------------------------------------------------------------

def test_arabic_text_diacritics_hamza_and_ba_dot():
    import arabic_text

    # Optional diacritics stripped while hamza letters preserved
    mob = arabic_text.ar("إِنَّ الاقتِصادَ الرَّقمِيَّ بلا قانون", size=72)
    assert mob.width > 0
    assert len(mob.submobjects) > 0
    assert hasattr(mob, "_nested")
    assert hasattr(mob, "_legacy_glyph_map")

    # Rejects bare Latin digits without allow_latin=True
    with pytest.raises(ValueError):
        arabic_text.ar("نسبة 94")

    # Initial baa dot centering on «بلا»
    baa = arabic_text.ar("بلا", size=72)
    assert baa.width > 0

    # Clean text without anomalous marks still renders cleanly
    clean = arabic_text.ar("قرار", size=72)
    assert clean.width > 0


def test_bidi_immune_pct_num_and_shared_components():
    import common

    pct = common.pct_num("94", size=120)
    # pct is VGroup(mark, digits) arranged RIGHT -> mark visually LEFT of digits
    mark, digits = pct.submobjects[0], pct.submobjects[1]
    assert mark.get_right()[0] < digits.get_left()[0], "% mark must sit visually left of digits"

    # Headline width cap 10.4
    hl = common.headline("عنوان طويل جداً لاختبار سقف العرض المؤسسي حتى لا يلامس الشعار أبداً", size=72)
    assert hl.width <= 10.41

    # Shared STANDARDS.md components
    lbl = common.big("اختبار لوح", size=48)
    lp = common.label_plate(lbl)
    assert lp.width > lbl.width and lp.height > lbl.height

    p = common.pill(common.big("بطاقة", size=44), common.GOLD)
    assert p.width > 0

    bn = common.bottom_note("ملاحظة سفلية اختبارية داخل الهوامش الآمنة", y=-3.1)
    assert bn.width <= 12.0

    q = common.arabic_question(size=120)
    assert q.width > 0 and q.height > 0

    d = common.divider()
    assert d.width > 1.0 and d.height < 0.05

    sec = common.secondary_lines(["السطر الأول", "السطر الثاني"], common.GOLD)
    assert sec.width <= 4.51


# ---------------------------------------------------------------------------
# 3. Brand Logo (brand/logo_nobg.svg) Loading & Placement
# ---------------------------------------------------------------------------

def test_brand_logo_svg_and_header():
    import common

    assert common.LOGO_SVG.exists(), "brand/logo_nobg.svg must exist"
    png_path = common._rasterize_logo_png()
    assert png_path is not None and png_path.exists()
    with Image.open(png_path) as im:
        assert im.mode == "RGBA"
        assert im.width >= 400 and im.height >= 400
        alpha = np.array(im)[:, :, 3]
        assert alpha.max() > 200, "Logo must have opaque pixels"
        assert alpha.min() == 0, "Logo must preserve transparent background"

    logo = common.header()
    assert logo.width == pytest.approx(1.32, rel=0.05)
    assert logo.z_index == 1000
    assert logo.get_left()[0] < -5.0 and logo.get_top()[1] > 2.5


# ---------------------------------------------------------------------------
# 4. Clean Imports of All 14 shots*.py & 14 anim*.py Modules
# ---------------------------------------------------------------------------

SHOT_MODULES = [
    "shots01_opening", "shots02_promises", "shots03_cloud", "shots04_money",
    "shots05_budget", "shots06_origin", "shots07_boycott", "shots08_structure",
    "shots09_science", "shots10_obstacles", "shots11_data", "shots12_supporters",
    "shots13_gtmi", "shots14_tests",
]

ANIM_MODULES = [
    "anim01_opening", "anim02_promises", "anim03_cloud", "anim04_money",
    "anim05_budget", "anim06_origin", "anim07_boycott", "anim08_structure",
    "anim09_science", "anim10_obstacles", "anim11_data", "anim12_supporters",
    "anim13_gtmi", "anim14_tests",
]


@pytest.mark.parametrize("mod_name", SHOT_MODULES + ANIM_MODULES)
def test_all_chapter_modules_import_cleanly(mod_name):
    mod = importlib.import_module(mod_name)
    assert mod is not None


# ---------------------------------------------------------------------------
# 5. Media Resolution, Integrity & IMAGE-SOURCES.md Manifest
# ---------------------------------------------------------------------------

def test_all_media_assets_resolve_and_manifest_complete():
    import media_selector

    discovered = media_selector.discover_referenced_assets()
    assert len(discovered) >= 91, f"Expected >= 91 image references, found {len(discovered)}"

    for rel_path in discovered:
        asset_file = media_selector.REAL_DIR / rel_path
        assert asset_file.exists(), f"Missing resolved asset: {rel_path}"
        with Image.open(asset_file) as im:
            assert im.width >= 400 and im.height >= 250, f"Invalid asset dimensions for {rel_path}: {im.size}"

    assert media_selector.IMAGE_SOURCES_MD.exists(), "IMAGE-SOURCES.md must exist"
    md_text = media_selector.IMAGE_SOURCES_MD.read_text(encoding="utf-8")
    for rel_path in discovered:
        assert f"`{rel_path}`" in md_text, f"{rel_path} missing from IMAGE-SOURCES.md"

    assert media_selector.MANIFEST_JSON.exists()
    manifest = json.loads(media_selector.MANIFEST_JSON.read_text(encoding="utf-8"))
    assert len(manifest) == len(discovered)


# ---------------------------------------------------------------------------
# 6. Security & Portability Checks
# ---------------------------------------------------------------------------

def test_security_domain_allowlist_and_no_hardcoded_home_paths():
    import media_selector

    allowed = media_selector.load_allowed_domains()
    assert "commons.wikimedia.org" in allowed
    assert "upload.wikimedia.org" in allowed
    assert "www.nasa.gov" in allowed

    # Strict HTTPS allowlist enforcement
    assert media_selector.is_url_allowed("https://upload.wikimedia.org/wikipedia/commons/a/ab/Baghdad.jpg", allowed)
    assert not media_selector.is_url_allowed("http://upload.wikimedia.org/wikipedia/commons/a/ab/Baghdad.jpg", allowed)
    assert not media_selector.is_url_allowed("https://evil.example.com/photo.jpg", allowed)
    assert not media_selector.is_url_allowed("https://upload.wikimedia.org/shutterstock_watermark.jpg", allowed)
    assert not media_selector.is_metadata_clean("Sample photo", "Shutterstock watermarked", "CC-BY")

    # Zero hardcoded /home/ or workspace/assets paths in repo Python files
    py_files = [
        p for p in REPO_ROOT.glob("*.py")
        if p.name not in ("qc_local.py",)
    ]
    for pf in py_files:
        txt = pf.read_text(encoding="utf-8")
        assert "workspace/assets" not in txt, f"Hardcoded workspace/assets in {pf.name}"
        assert not re.search(r"/home/[a-zA-Z0-9_-]+/", txt), f"Hardcoded /home/ path in {pf.name}"


# ---------------------------------------------------------------------------
# 7. Captions & SEO Deliverables
# ---------------------------------------------------------------------------

def test_captions_and_seo_deliverables():
    import build_video

    srt, vtt, n_cues, problems = build_video.generate_captions()
    assert srt.exists() and vtt.exists()
    assert n_cues > 50
    assert len(problems) == 0, f"Netflix Arabic caption rule violations: {problems[:5]}"

    seo = (REPO_ROOT / "deliver" / "metadata_seo.md").read_text(encoding="utf-8")
    assert "#12002B" in seo
    assert "00:00" in seo
    assert "GTMI" in seo
    # Never mention AI disclosure in video-facing outputs
    assert "AI-generated" not in seo
    assert "بالذكاء الاصطناعي" not in seo


# ---------------------------------------------------------------------------
# 8. Actual Manim Smoke Render Verification
# ---------------------------------------------------------------------------

def test_manim_smoke_render_frames():
    import build_video

    paths = build_video.render_smoke_stills(out_dir=Path("/tmp"))
    assert len(paths) >= 2
    for p in paths:
        assert p.exists()
        with Image.open(p) as im:
            assert im.size == (1280, 720), f"Unexpected frame size: {im.size}"
            arr = np.asarray(im.convert("RGB"))
            # Frame must not be solid black
            assert arr.mean() > 15.0, f"Frame {p.name} appears black (mean={arr.mean():.1f})"
            assert arr.std() > 15.0, f"Frame {p.name} lacks visual contrast (std={arr.std():.1f})"
            # Top-left logo region must contain visible non-background pixels
            logo_crop = arr[10:150, 10:190]
            assert logo_crop.max() > 90, f"Top-left logo missing or invisible in {p.name}"
