"""Consolidated Domain Suite: Media Sourcing, Domain Allowlist (JSON-only), Thumbnails & Portraits."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline import media_selector, thumbnail_gen  # noqa: E402

EPISODE_DIR = REPO_ROOT / "videos" / "iraq-digital-govt"
ALLOWLIST_JSON = REPO_ROOT / "assets" / "image-source-domains.json"
THUMBS_DIR = EPISODE_DIR / "thumbnails"
PEOPLE_DIR = REPO_ROOT / "assets" / "people"

EXPECTED_PORTRAITS = {
    "darraji": "محمد صاحب الدراجي.png",
    "zaidi": "علي الزيدي.png",
    "sudani": "محمد شياع السوداني.png",
    "yasiri": "هيام الياسري.png",
    "abadi": "حيدر العبادي.png",
    "sanad": "مصطفى سند.png",
    "salih": "مظهر محمد صالح.png",
    "kilabi": "يوسف الكلابي.png",
    "moussawi": "مصطفى الموسوي.png",
    "tamimi": "رياض التميمي.png",
    "marsoumi": "نبيل المرسومي.png",
}


# ---------------------------------------------------------------------------
# 1. JSON-Only Domain Allowlist & Cleanup Guardrails
# ---------------------------------------------------------------------------

def test_json_only_domain_allowlist_and_no_legacy_cover_plates():
    assert not (REPO_ROOT / "assets" / "cover_plates").exists()
    assert not (REPO_ROOT / "assets" / "image-source-domains.txt").exists()
    assert ALLOWLIST_JSON.is_file()

    payload = json.loads(ALLOWLIST_JSON.read_text(encoding="utf-8"))
    assert payload.get("source_of_truth") == "assets/image-source-domains.json"

    domains = media_selector.load_allowed_domains()
    assert len(domains) >= 20
    assert "commons.wikimedia.org" in domains
    assert "upload.wikimedia.org" in domains
    assert "api.openverse.org" in domains

    sync = media_selector.validate_domain_allowlist_sync()
    assert sync["ok"] is True, f"Domain allowlist validation failed: {sync}"
    assert sync["json_count"] == len(domains)
    assert sync["invalid_entries"] == []


# ---------------------------------------------------------------------------
# 2. SSRF / IP Blocking & Media Candidate Screening
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "ip_str,blocked",
    [
        ("127.0.0.1", True),
        ("10.0.0.1", True),
        ("192.168.1.1", True),
        ("169.254.169.254", True),
        ("100.64.0.1", True),
        ("::1", True),
        ("::ffff:127.0.0.1", True),
        ("::ffff:169.254.169.254", True),
        ("93.184.216.34", False),
    ],
)
def test_ssrf_ip_blocking(ip_str: str, blocked: bool):
    assert media_selector._is_ip_blocked(ip_str) is blocked


def test_url_allowlist_and_literal_ip_rejection():
    allowed = media_selector.load_allowed_domains()
    assert media_selector.is_url_allowed("https://upload.wikimedia.org/wikipedia/commons/a/a9/Example.jpg", allowed)
    assert not media_selector.is_url_allowed("http://upload.wikimedia.org/a.jpg", allowed)
    assert not media_selector.is_url_allowed("https://evil.example.com/a.jpg", allowed)
    assert not media_selector.is_url_allowed("https://127.0.0.1/secret.jpg", allowed)
    assert media_selector._is_literal_ip("127.0.0.1") is True
    assert media_selector._is_literal_ip("commons.wikimedia.org") is False


def test_candidate_metadata_cleanliness_rejects_watermarks_and_logos():
    assert media_selector.is_metadata_clean("Baghdad skyline at sunset", "Wikimedia Commons CC-BY") is True
    for bad in ("Shutterstock watermarked preview", "Getty Images stock photo", "iStock vector logo"):
        assert media_selector.is_metadata_clean(bad, "") is False


# ---------------------------------------------------------------------------
# 3. Thumbnails: Spec Validation, Fallback to modeg-bg.png & Shipped Covers
# ---------------------------------------------------------------------------

def test_thumbnail_backdrop_falls_back_to_modeg_bg_without_cover_plates():
    resolved = thumbnail_gen._resolve_backdrop_photo_path(None, hero_style="editorial_orbital")
    assert resolved == thumbnail_gen.OFFICIAL_MODEG_BANNER
    assert resolved.is_file()
    spec = thumbnail_gen.build_canonical_cover_spec()
    assert spec.backdrop_image_path == "assets/emblems/modeg-bg.png"
    assert spec.include_logo is False


def test_thumbnail_spec_validation_terminology_and_word_budget():
    pil_features = pytest.importorskip("PIL.features")
    if not pil_features.check("raqm"):
        pytest.skip("Pillow RAQM not available")

    spec = thumbnail_gen.build_canonical_cover_spec()
    spec.validate()

    # Forbidden 'غوغل' rejected
    bad_google = thumbnail_gen.ThumbnailSpec(
        variant_id="bad",
        question_primary="خدمات غوغل",
        question_secondary="في العراق",
    )
    with pytest.raises(ValueError, match="كوكل"):
        bad_google.validate()

    # Channel logo strictly forbidden
    bad_logo = thumbnail_gen.ThumbnailSpec(
        variant_id="bad_logo",
        question_primary="نحو اقتصاد رقمي",
        question_secondary="وحوكمة ذكية",
        include_logo=True,
    )
    with pytest.raises(ValueError):
        bad_logo.validate()


def test_shipped_variant_b_covers_intact_and_youtube_upload_under_2mb(tmp_path: Path):
    yt_4k = THUMBS_DIR / "youtube_4k.png"
    yt_jpg = THUMBS_DIR / "youtube_upload.jpg"
    fb_1080 = THUMBS_DIR / "facebook_1080p.png"
    manifest_path = THUMBS_DIR / "manifest.json"
    for p in (yt_4k, yt_jpg, fb_1080, manifest_path):
        assert p.is_file(), f"Missing shipped cover asset: {p}"
    assert yt_jpg.stat().st_size <= thumbnail_gen.YOUTUBE_MAX_UPLOAD_BYTES

    pil_img = pytest.importorskip("PIL.Image")
    with pil_img.open(yt_4k) as im:
        assert im.size == (3840, 2160)
    with pil_img.open(fb_1080) as im:
        assert im.size == (1920, 1080)

    # Export helper enforces tight byte budget
    sample = pil_img.new("RGB", (640, 360), (18, 0, 43))
    out = tmp_path / "yt_test.jpg"
    res = thumbnail_gen.export_youtube_upload_jpeg(sample, out, max_bytes=120_000)
    assert out.is_file() and out.stat().st_size <= 120_000 and res["youtube_upload_bytes"] <= 120_000


def test_subtitle_pillars_share_exact_typographic_baseline():
    pil_features = pytest.importorskip("PIL.features")
    if not pil_features.check("raqm"):
        pytest.skip("Pillow RAQM not available")
    pil_img = pytest.importorskip("PIL.Image")
    pil_draw = pytest.importorskip("PIL.ImageDraw")
    probe = pil_draw.Draw(pil_img.new("RGBA", (2000, 400)))
    layout = thumbnail_gen._layout_subtitle_pillars_rtl(
        probe, thumbnail_gen.DEFAULT_SUBTITLE, thumbnail_gen.resolve_noto_kufi_bold(), 1880, 100, 1500, 76, 52
    )
    assert layout is not None
    font, parts, bboxes, _, _, baseline_y, _ = layout
    assert len(parts) == 3 and all(
        thumbnail_gen._compute_rtl_text_bbox(probe, p, 1880, 100, font, baseline_y=baseline_y)[1] - b[1] == baseline_y
        for p, b in zip(parts, bboxes)
    )


# ---------------------------------------------------------------------------
# 4. Official Portraits Inventory
# ---------------------------------------------------------------------------

def test_official_portraits_inventory_present_and_high_res():
    pil_img = pytest.importorskip("PIL.Image")
    for key, filename in EXPECTED_PORTRAITS.items():
        p = PEOPLE_DIR / filename
        assert p.is_file(), f"Missing portrait for {key}: {p}"
        with pil_img.open(p) as im:
            w, h = im.size
            assert min(w, h) >= 256, f"Low-res portrait {filename}: {w}x{h}"
