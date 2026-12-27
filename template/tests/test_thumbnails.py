"""Domain unit tests for template/scripts/thumbnails.py (RTL, WCAG 2.2 AA, emblem clearance, 2 MB YouTube JPEG)."""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = TEMPLATE_ROOT.parent
SCRIPTS_DIR = TEMPLATE_ROOT / "scripts"
if str(REPO_ROOT) in sys.path:
    sys.path.remove(str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT))
for _p in (TEMPLATE_ROOT, SCRIPTS_DIR):
    if str(_p) not in sys.path:
        sys.path.append(str(_p))

import thumbnails  # noqa: E402


# ---------------------------------------------------------------------------
# 1. Pure-Python Spec Validation, Terminology & Profile Geometry
# ---------------------------------------------------------------------------

def test_validate_thumbnail_spec_word_budget_terminology_and_no_logo():
    spec = thumbnails.validate_thumbnail_spec(
        "الوزارة الرقمية في العراق",
        subline="بيانات كوكل السحابية",
        profile="youtube-4k",
    )
    assert spec["width"] == 3840
    assert spec["height"] == 2160
    assert spec["aspect_ratio"] == "16:9"
    assert spec["font"] == "Noto Kufi Arabic"
    assert spec["logo_allowed"] is False
    assert spec["headline_contrast"] >= 4.5
    assert spec["accent_contrast"] >= 4.5

    # Empty headline rejected
    with pytest.raises(ValueError, match="empty"):
        thumbnails.validate_thumbnail_spec("   ")

    # > 4 words per line rejected
    with pytest.raises(ValueError, match="exceeds 4 words"):
        thumbnails.validate_thumbnail_spec("واحد اثنان ثلاثة أربعة خمسة")

    with pytest.raises(ValueError, match="exceeds 4 words"):
        thumbnails.validate_thumbnail_spec("عنوان قصير", subline="واحد اثنان ثلاثة أربعة خمسة")

    # Forbidden 'غوغل' rejected; 'كوكل' allowed
    with pytest.raises(ValueError, match="كوكل"):
        thumbnails.validate_thumbnail_spec("خدمات غوغل في العراق")

    # Channel logo tokens forbidden
    with pytest.raises(ValueError, match="forbidden"):
        thumbnails.validate_thumbnail_spec("عنوان", subline="logo_nobg")

    # Unknown profile rejected
    with pytest.raises(ValueError, match="Unknown cover profile"):
        thumbnails.validate_thumbnail_spec("عنوان", profile="invalid-profile")


def test_rtl_text_kwargs_raqm_and_graceful_fallback():
    raqm_ok = SimpleNamespace(check=lambda feat: feat == "raqm")
    kwargs_ok, mode_ok = thumbnails._rtl_text_kwargs(features_mod=raqm_ok)
    assert kwargs_ok == {"direction": "rtl", "language": "ar"}
    assert mode_ok == "raqm"

    raqm_missing = SimpleNamespace(check=lambda _feat: False)
    kwargs_fb, mode_fb = thumbnails._rtl_text_kwargs(features_mod=raqm_missing)
    assert kwargs_fb == {}
    assert mode_fb == "fallback"

    raqm_err = SimpleNamespace(check=lambda _feat: (_ for _ in ()).throw(RuntimeError("probe failed")))
    kwargs_err, mode_err = thumbnails._rtl_text_kwargs(features_mod=raqm_err)
    assert kwargs_err == {}
    assert mode_err == "fallback"


@pytest.mark.parametrize("profile", tuple(thumbnails.COVER_PROFILES.keys()))
def test_emblem_box_never_overlaps_timestamp_exclusion_zone(profile):
    width, height, safe_box, ts_box = thumbnails._compute_profile_boxes(profile)
    scale = (width / float(thumbnails.THUMB_WIDTH)) if width >= height else (width / 2160.0)
    (ex0, ey0, ex1, ey1), anchor_x, margin = thumbnails._compute_emblem_box(
        width, height, safe_box, ts_box, scale
    )
    # Square card strictly above timestamp exclusion zone with explicit margin
    assert ex1 - ex0 == ey1 - ey0
    assert ex0 >= 0 and ey0 >= safe_box[1]
    assert ex1 <= width
    assert ey1 <= ts_box[1] - margin, f"{profile}: emblem bottom {ey1} overlaps ts_box[1]={ts_box[1]} - {margin}"
    if width >= height:
        assert anchor_x < ex0


def test_default_youtube_upload_path():
    p = thumbnails.default_youtube_upload_path("thumbnails/episode_4k.png")
    assert p == Path("thumbnails/episode_4k_youtube_upload.jpg")


# ---------------------------------------------------------------------------
# 2. Pixel-Level WCAG Contrast & <= 2 MB Progressive JPEG Export (with PIL)
# ---------------------------------------------------------------------------

def test_measure_region_contrast_with_fake_canvas():
    class _FakeCrop:
        def __init__(self, pixels):
            self._pixels = pixels
            self.width = 10
            self.height = 10

        def convert(self, _mode):
            return self

        def thumbnail(self, _size):
            pass

        def getdata(self):
            return self._pixels

    class _FakeCanvas:
        def __init__(self, fill_rgb):
            self.width = 400
            self.height = 200
            self._fill = fill_rgb

        def crop(self, _box):
            return _FakeCrop([self._fill] * 100)

    dark_canvas = _FakeCanvas((18, 0, 43))  # #12002B
    white_ratio = thumbnails.measure_region_contrast(dark_canvas, (10, 10, 100, 50), "#FFFFFF")
    assert white_ratio >= 15.0

    # Dark text on dark canvas fails WCAG 2.2 AA (< 4.5:1)
    bad_ratio = thumbnails.measure_region_contrast(dark_canvas, (10, 10, 100, 50), "#241047")
    assert bad_ratio < 4.5

    # Empty bbox rejected
    with pytest.raises(ValueError, match="Empty bounding box"):
        thumbnails.measure_region_contrast(dark_canvas, (50, 50, 50, 100), "#FFFFFF")


def test_render_thumbnail_end_to_end_rtl_contrast_emblem_and_2mb_jpeg(tmp_path):
    PIL_Image = pytest.importorskip("PIL.Image")

    emblem = tmp_path / "official_emblem.png"
    PIL_Image.new("RGB", (256, 256), (20, 90, 160)).save(emblem, format="PNG")

    try:
        font_path = thumbnails.resolve_kufi_font_path(weight="Bold")
    except FileNotFoundError:
        pytest.skip("Noto Kufi Arabic Bold font not installed in this sandbox")
    assert font_path

    out_png = tmp_path / "episode_4k.png"
    spec = thumbnails.render_thumbnail(
        out_png,
        "الوزارة الرقمية في العراق",
        subline="بيانات كوكل السحابية",
        profile="youtube-4k",
        emblem_path=emblem,
    )

    assert out_png.is_file()
    assert spec["rtl_shaping"] in {"raqm", "fallback"}
    assert spec["emblem_clears_timestamp_box"] is True
    assert spec["emblem_box"][3] < spec["timestamp_exclusion_box"][1]
    assert spec["pixel_contrast"]["headline"] >= 4.5
    assert spec["pixel_contrast"]["subline"] >= 4.5
    assert spec["pixel_contrast"]["emblem_card"] >= 3.0

    # Verify <= 2 MB progressive JPEG YouTube upload export
    jpg_path = Path(spec["youtube_upload_path"])
    assert jpg_path.is_file()
    assert jpg_path.name == "episode_4k_youtube_upload.jpg"
    assert 0 < spec["youtube_upload_bytes"] <= thumbnails.YOUTUBE_MAX_UPLOAD_BYTES
    assert spec["youtube_upload_progressive"] is True
    with PIL_Image.open(jpg_path) as jpg_img:
        assert jpg_img.format == "JPEG"
        assert jpg_img.info.get("progressive") or jpg_img.info.get("progression")
        assert jpg_img.size[0] >= 1920


def test_export_youtube_upload_jpeg_enforces_tight_byte_budget(tmp_path):
    PIL_Image = pytest.importorskip("PIL.Image")

    img = PIL_Image.new("RGB", (3840, 2160), (18, 0, 43))
    dest = tmp_path / "tight_youtube_upload.jpg"
    meta = thumbnails.export_youtube_upload_jpeg(img, dest, max_bytes=200_000)
    assert dest.is_file()
    assert meta["youtube_upload_bytes"] <= 200_000
    assert meta["youtube_upload_progressive"] is True
    assert meta["youtube_upload_format"] == "JPEG"

    with pytest.raises(ValueError, match="positive"):
        thumbnails.export_youtube_upload_jpeg(img, dest, max_bytes=0)
