"""Wave 13A regression suite: real photographic media manifest & zero indigo fallbacks.

Verifies that assets/media_manifest.json has:
- Zero indigo_backdrop / procedural fallback entries (preflight indigo_fallback_count == 0)
- 100% real photographic entries (real_photo_count == total_assets == 173)
- 100% approved-domain HTTPS URLs passing media_selector.is_url_allowed()
- Zero forbidden watermark / stock agency domains or keywords
- Zero branded CERN_Server or off-topic/branded legacy references
- Strict URL deduplication (no excessive duplicate URLs across unrelated shots)
- Honest, clean manifest metadata and valid 16:9 preview renders
"""

from __future__ import annotations

import collections
import json
import pathlib
import sys
from urllib.parse import urlparse

from PIL import Image

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline import media_selector

MANIFEST_PATH = REPO_ROOT / "assets" / "media_manifest.json"
IMAGES_DIR = REPO_ROOT / "videos" / "iraq-digital-govt" / "images"

FORBIDDEN_STOCK_DOMAINS = (
    "shutterstock.com",
    "gettyimages.com",
    "alamy.com",
    "istockphoto.com",
    "dreamstime.com",
    "123rf.com",
    "depositphotos.com",
    "stock.adobe.com",
    "vecteezy.com",
    "pond5.com",
    "canstockphoto.com",
    "bigstockphoto.com",
    "corbis.com",
)

FORBIDDEN_BRANDED_TOKENS = (
    "cern_server",
    "duga-1",
    "telstra",
    "lenovo",
    "m%26t_bank",
    "m&t bank",
    "scottish_parliament",
    "dvids187933",
)


def _load_manifest() -> list[dict]:
    assert MANIFEST_PATH.is_file(), "assets/media_manifest.json is missing"
    data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    assert isinstance(data, list) and len(data) > 0
    return data


def test_wave13a_preflight_zero_indigo_fallbacks_and_all_real_photos():
    report = media_selector.preflight_media_manifest()
    assert report["manifest_exists"] is True
    assert report["total_assets"] >= 173
    assert report["indigo_fallback_count"] == 0, (
        f"Expected 0 indigo_backdrop fallbacks, found {report['indigo_fallback_count']}: "
        f"{report['fallback_paths'][:10]}"
    )
    assert report["procedural_fallback_count"] == 0, (
        f"Expected 0 procedural fallbacks, found {report['procedural_fallback_count']}"
    )
    assert report["real_photo_count"] == report["total_assets"], (
        f"Expected all {report['total_assets']} assets to be real photos, got {report['real_photo_count']}"
    )
    assert report["fallback_paths"] == []


def test_wave13a_zero_indigo_entries_and_honest_real_photo_metadata():
    manifest = _load_manifest()
    for entry in manifest:
        rel = entry["path"]
        src_type = str(entry.get("source_type") or "").strip().lower()
        src_cat = str(entry.get("source_category") or "").strip().lower()
        assert src_type in ("real_photo", "remote"), f"{rel} has non-photo source_type={src_type!r}"
        assert src_cat == "real_photo", f"{rel} has non-photo source_category={src_cat!r}"
        assert "procedural://" not in str(entry.get("source_domain") or "").lower(), (
            f"{rel} still references procedural source_domain"
        )
        assert entry.get("license"), f"{rel} missing license"
        assert entry.get("attribution"), f"{rel} missing attribution"
        assert "procedural plate" not in str(entry.get("attribution") or "").lower(), (
            f"{rel} still has procedural attribution"
        )
        assert entry.get("is_error") is False
        assert entry.get("screening_passed") is True
        assert entry.get("screening_flags") == []
        assert int(entry.get("plate_width") or 0) == 3840
        assert int(entry.get("plate_height") or 0) == 2160


def test_wave13a_100_percent_approved_domain_urls_and_zero_stock_agencies():
    manifest = _load_manifest()
    allowed = media_selector.load_allowed_domains()
    assert len(allowed) > 0

    for entry in manifest:
        rel = entry["path"]
        url = str(entry.get("source_url") or "").strip()
        assert url.startswith("https://"), f"{rel} missing HTTPS source_url: {url!r}"
        assert media_selector.is_url_allowed(url, allowed), (
            f"{rel} URL not in assets/image-source-domains.txt: {url}"
        )
        host = (urlparse(url).hostname or "").lower()
        for bad_domain in FORBIDDEN_STOCK_DOMAINS:
            assert bad_domain not in host and bad_domain not in url.lower(), (
                f"{rel} references forbidden stock agency {bad_domain}: {url}"
            )
        assert media_selector.is_metadata_clean(
            title=str(entry.get("attribution") or ""),
            description=str(entry.get("query") or ""),
            license_name=str(entry.get("license") or ""),
            url=url,
        ), f"{rel} failed editorial/watermark metadata cleanliness check"


def test_wave13a_zero_branded_cern_or_legacy_offtopic_references():
    manifest = _load_manifest()
    for entry in manifest:
        rel = entry["path"]
        blob = " ".join([
            str(entry.get("source_url") or ""),
            str(entry.get("attribution") or ""),
            str(entry.get("license") or ""),
        ]).lower()
        for token in FORBIDDEN_BRANDED_TOKENS:
            assert token not in blob, f"{rel} still contains forbidden branded/off-topic token {token!r}: {blob}"


def test_wave13a_url_deduplication_across_shots():
    manifest = _load_manifest()
    urls = [str(entry.get("source_url") or "").strip() for entry in manifest]
    counts = collections.Counter(urls)
    max_reuse = max(counts.values())
    unique_count = len(counts)
    assert max_reuse <= 2, f"Excessive URL reuse detected (max={max_reuse}): {counts.most_common(5)}"
    assert unique_count >= int(len(manifest) * 0.90), (
        f"Too few unique photo URLs: {unique_count}/{len(manifest)}"
    )


def test_wave13a_updated_16x9_preview_images_valid():
    assert IMAGES_DIR.is_dir(), "videos/iraq-digital-govt/images/ directory missing"
    expected_updated = [
        "04_S04Dollar.png",
        "05_S05Gtmi.png",
        "06_S06Title.png",
        "ch02_S14UnifyOrRepeat.png",
        "ch02_S17Cash94.png",
        "ch03_S19bGoogleCommerce.png",
        "ch04_S29TheMath.png",
        "ch05_S32OilShare.png",
        "ch06_S37Timeline.png",
        "ch07_S47Attendance261.png",
        "ch07_S53CArticle19Retain80.png",
        "ch08_S55SevenDirectorates.png",
        "ch09_S67Founded2003.png",
        "ch10_S78ThreeObstacles.png",
        "ch11_S90OneRoofOneApp.png",
        "ch12_S97SignatureLaw2012.png",
        "ch13_S106CoreAndTotal.png",
        "ch14_S111ThreeTests.png",
        "ch14_S124EndBridge.png",
    ]
    for name in expected_updated:
        path = IMAGES_DIR / name
        assert path.is_file() and path.stat().st_size > 50_000, f"Missing or tiny preview PNG: {name}"
        with Image.open(path) as im:
            w, h = im.size
            assert (w, h) == (1280, 720), f"Preview {name} must be HD 1280x720, got {w}x{h}"
            assert w > h, f"Preview {name} must be 16:9 landscape, not vertical: {w}x{h}"
