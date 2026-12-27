"""Wave 16A verification suite: Multi-Domain 4K Media Sourcing & Native-4K Asset Truthfulness.

Covers:
1. Domain allowlist sync between assets/image-source-domains.json and assets/image-source-domains.txt.
2. True multi-domain fetchers (Pexels, Unsplash, NASA Images API, Smithsonian Open Access,
   enhanced Library of Congress `fo=json` + fragment/IIIF extraction, enhanced Openverse with
   optional token + graceful 429 handling), reading API keys strictly from env vars with graceful
   offline/unauthenticated fallback.
3. Environment-configured AI 4K plate provider hook in `generate_ai_4k_plate` (configured provider,
   missing credentials clear error + deterministic 4K fallback, unconfigured offline fallback).
4. Native-4K truthfulness across all 173 entries in assets/media_manifest.json and all entries in
   CURATED_REMOTE_ASSETS (zero sub-4K assets, zero hardcoded 1920px thumbnails, multi-domain
   diversification, zero indigo/procedural fallbacks, and strict preflight_media_manifest enforcement).
"""
from __future__ import annotations

import base64
import io
import json
import sys
from pathlib import Path
from types import SimpleNamespace

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline import media_selector  # noqa: E402


# ---------------------------------------------------------------------------
# 1. Domain Allowlist JSON <-> TXT Sync
# ---------------------------------------------------------------------------

def test_wave16a_domain_allowlist_json_synced_with_txt():
    sync = media_selector.validate_domain_allowlist_sync()
    assert sync["ok"] is True, f"Domain allowlist out of sync: {sync}"
    assert sync["txt_count"] == sync["json_count"] >= 24
    assert sync["missing_in_json"] == []
    assert sync["extra_in_json"] == []
    assert sync["invalid_entries"] == []

    allowed = media_selector.load_allowed_domains()
    for api_host in (
        "commons.wikimedia.org",
        "api.openverse.org",
        "www.loc.gov",
        "tile.loc.gov",
        "images-api.nasa.gov",
        "images-assets.nasa.gov",
        "pixabay.com",
        "api.pexels.com",
        "api.unsplash.com",
        "api.si.edu",
        "ids.si.edu",
    ):
        assert api_host in allowed, f"Missing allowlisted multi-domain API/CDN host: {api_host}"


# ---------------------------------------------------------------------------
# 2. Multi-Domain Fetchers: Pexels, Unsplash, NASA, Smithsonian, LoC, Openverse
# ---------------------------------------------------------------------------

def test_wave16a_env_key_gated_fetchers_graceful_when_unauthenticated(monkeypatch):
    allowed = media_selector.load_allowed_domains()
    for key in (
        "PIXABAY_API_KEY",
        "PEXELS_API_KEY",
        "UNSPLASH_ACCESS_KEY",
        "SMITHSONIAN_API_KEY",
        "DATA_GOV_API_KEY",
    ):
        monkeypatch.delenv(key, raising=False)

    assert media_selector.fetch_pixabay_candidates("Baghdad skyline", allowed) == []
    assert media_selector.fetch_pexels_candidates("Baghdad skyline", allowed) == []
    assert media_selector.fetch_unsplash_candidates("Baghdad skyline", allowed) == []
    assert media_selector.fetch_smithsonian_candidates("Baghdad skyline", allowed) == []


def test_wave16a_pexels_unsplash_smithsonian_and_nasa_fetchers(monkeypatch):
    allowed = media_selector.load_allowed_domains()
    monkeypatch.setenv("PEXELS_API_KEY", "test-pexels-key")
    monkeypatch.setenv("UNSPLASH_ACCESS_KEY", "test-unsplash-key")
    monkeypatch.setenv("SMITHSONIAN_API_KEY", "test-si-key")

    seen_calls: list[tuple[str, dict]] = []

    def _fake_get(url, allowed_domains, params=None, headers=None, timeout=8, **_kw):
        seen_calls.append((url, dict(headers or {})))
        if url == "https://api.pexels.com/v1/search":
            assert (headers or {}).get("Authorization") == "test-pexels-key"
            return SimpleNamespace(
                status_code=200,
                json=lambda: {
                    "photos": [
                        {
                            "id": 101,
                            "width": 5472,
                            "height": 3648,
                            "photographer": "Pexels Pro",
                            "alt": "Modern data center server corridor blue lights",
                            "src": {"original": "https://images.pexels.com/photos/101/server-4k.jpg"},
                        },
                        {
                            "id": 102,
                            "width": 1200,
                            "height": 800,
                            "photographer": "Too Small",
                            "alt": "Small server",
                            "src": {"original": "https://images.pexels.com/photos/102/small.jpg"},
                        },
                    ]
                },
            )
        if url == "https://api.unsplash.com/search/photos":
            assert (headers or {}).get("Authorization") == "Client-ID test-unsplash-key"
            return SimpleNamespace(
                status_code=200,
                json=lambda: {
                    "results": [
                        {
                            "id": "u-1",
                            "width": 6000,
                            "height": 4000,
                            "alt_description": "Container port cranes sunset",
                            "description": "Shipping container terminal cranes",
                            "urls": {"raw": "https://images.unsplash.com/photo-123456"},
                            "user": {"name": "Unsplash Pro"},
                        }
                    ]
                },
            )
        if url == "https://api.si.edu/openaccess/api/v1.0/search":
            assert (params or {}).get("api_key") == "test-si-key"
            return SimpleNamespace(
                status_code=200,
                json=lambda: {
                    "response": {
                        "rows": [
                            {
                                "title": "Mesopotamian cuneiform tablet",
                                "content": {
                                    "descriptiveNonRepeating": {
                                        "online_media": {
                                            "media": [
                                                {
                                                    "content": "https://ids.si.edu/ids/deliveryService?id=NMNH-001",
                                                    "width": 4200,
                                                    "height": 2800,
                                                    "caption": "Ancient clay cuneiform tablet",
                                                    "usage": {"access": "CC0"},
                                                }
                                            ]
                                        }
                                    }
                                },
                            }
                        ]
                    }
                },
            )
        if url == "https://images-api.nasa.gov/search":
            return SimpleNamespace(
                status_code=200,
                json=lambda: {
                    "collection": {
                        "items": [
                            {
                                "href": "http://images-assets.nasa.gov/image/iss025e015176/collection.json",
                                "data": [
                                    {
                                        "nasa_id": "iss025e015176",
                                        "title": "Night view of Earth from ISS",
                                        "description": "City lights across the night horizon",
                                        "keywords": ["Earth", "night", "ISS"],
                                    }
                                ],
                            }
                        ]
                    }
                },
            )
        if url == "https://images-assets.nasa.gov/image/iss025e015176/collection.json":
            return SimpleNamespace(
                status_code=200,
                json=lambda: [
                    "http://images-assets.nasa.gov/image/iss025e015176/iss025e015176~orig.jpg",
                    "http://images-assets.nasa.gov/image/iss025e015176/metadata.json",
                ],
            )
        if url == "https://images-assets.nasa.gov/image/iss025e015176/metadata.json":
            return SimpleNamespace(
                status_code=200,
                json=lambda: {"File:ImageWidth": 4256, "File:ImageHeight": 2913},
            )
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(media_selector, "_safe_http_get", _fake_get)

    px = media_selector.fetch_pexels_candidates("data center server", allowed)
    assert len(px) == 1
    assert px[0]["source_domain"] == "images.pexels.com"
    assert px[0]["is_4k"] is True
    assert px[0]["width"] == 5472 and px[0]["height"] == 3648

    un = media_selector.fetch_unsplash_candidates("container port cranes", allowed)
    assert len(un) == 1
    assert un[0]["source_domain"] == "images.unsplash.com"
    assert un[0]["is_4k"] is True

    si = media_selector.fetch_smithsonian_candidates("cuneiform tablet", allowed)
    assert len(si) == 1
    assert si[0]["source_domain"] == "ids.si.edu"
    assert si[0]["license"] == "CC0 Public Domain"
    assert si[0]["is_4k"] is True

    nasa = media_selector.fetch_nasa_candidates("Earth at night", allowed)
    assert len(nasa) == 1
    assert nasa[0]["source_domain"] == "images-assets.nasa.gov"
    assert nasa[0]["url"] == "https://images-assets.nasa.gov/image/iss025e015176/iss025e015176~orig.jpg"
    assert nasa[0]["is_4k"] is True
    assert nasa[0]["width"] == 4256 and nasa[0]["height"] == 2913


def test_wave16a_loc_fragment_and_iiif_extraction_and_openverse_429(monkeypatch):
    allowed = media_selector.load_allowed_domains()

    def _fake_get(url, allowed_domains, params=None, headers=None, timeout=8, **_kw):
        if url == "https://www.loc.gov/photos/":
            assert (params or {}).get("fo") == "json"
            return SimpleNamespace(
                status_code=200,
                json=lambda: {
                    "results": [
                        {
                            "title": "Modern federal courthouse exterior",
                            "description": ["Courthouse architecture"],
                            "image_url": [
                                "https://tile.loc.gov/storage-services/service/pnp/test_150px.jpg#h=100&w=150",
                                "https://tile.loc.gov/image-services/iiif/service:pnp:highsmith:12345/full/pct:12.5/0/default.jpg#h=2800&w=4200",
                            ],
                        },
                        {
                            "title": "Tiny thumbnail only",
                            "description": ["Too small"],
                            "image_url": [
                                "https://tile.loc.gov/storage-services/service/pnp/tiny.jpg#h=450&w=640",
                            ],
                        },
                    ]
                },
            )
        if url == "https://api.openverse.org/v1/images/":
            assert "AlfarqadiManimPipeline" in (headers or {}).get("User-Agent", "")
            return SimpleNamespace(status_code=429, json=lambda: {"detail": "throttled"})
        raise AssertionError(f"Unexpected URL: {url}")

    monkeypatch.setattr(media_selector, "_safe_http_get", _fake_get)

    loc = media_selector.fetch_loc_candidates("courthouse", allowed)
    assert len(loc) == 1
    assert loc[0]["url"].endswith("/full/pct:100/0/default.jpg")
    assert "#" not in loc[0]["url"]
    assert loc[0]["width"] == 4200 and loc[0]["height"] == 2800
    assert loc[0]["is_4k"] is True

    # Openverse 429 falls back gracefully to [] without crashing
    assert media_selector.fetch_openverse_candidates("server room", allowed) == []


# ---------------------------------------------------------------------------
# 3. Environment-Configured AI 4K Plate Provider Hook
# ---------------------------------------------------------------------------

def test_wave16a_generate_ai_4k_plate_env_provider_wiring_and_missing_creds(tmp_path, monkeypatch):
    import requests

    # 1. Explicitly configured provider without credentials -> clear fallback_errors + deterministic 4K plate
    monkeypatch.setenv("AI_IMAGE_PROVIDER", "openai")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    out_missing = tmp_path / "missing_creds.jpg"
    meta_missing = media_selector.generate_ai_4k_plate("paper.jpg", out_missing)
    assert out_missing.is_file()
    assert meta_missing["source_type"] == "procedural_4k_plate"
    assert meta_missing["provider_used"] is False
    assert meta_missing["is_4k"] is True
    assert len(meta_missing["fallback_errors"]) == 1
    assert "OPENAI_API_KEY" in meta_missing["fallback_errors"][0]["reason"]

    # 2. Env-configured HTTP AI provider returning base64 PNG -> produces verified 4K ai_4k_plate
    monkeypatch.setenv("AI_IMAGE_PROVIDER", "http")
    monkeypatch.setenv("AI_4K_PLATE_API_URL", "https://ai.example.test/v1/generate")
    monkeypatch.setenv("AI_4K_PLATE_API_KEY", "test-secret-token")

    buf = io.BytesIO()
    Image.new("RGB", (640, 360), (18, 0, 43)).save(buf, format="PNG")
    b64_png = base64.b64encode(buf.getvalue()).decode("ascii")

    def _fake_post(url, headers=None, json=None, timeout=30):
        assert url == "https://ai.example.test/v1/generate"
        assert (headers or {}).get("Authorization") == "Bearer test-secret-token"
        assert timeout > 0
        return SimpleNamespace(
            status_code=200,
            headers={"Content-Type": "application/json"},
            raise_for_status=lambda: None,
            json=lambda: {"image_b64": b64_png},
        )

    monkeypatch.setattr(requests, "post", _fake_post)

    out_http = tmp_path / "env_http_plate.jpg"
    meta_http = media_selector.generate_ai_4k_plate("paper.jpg", out_http)
    assert out_http.is_file()
    with Image.open(out_http) as im:
        assert im.size == (3840, 2160)
    assert meta_http["source_type"] == "ai_4k_plate"
    assert meta_http["provider_used"] is True
    assert meta_http["is_4k"] is True
    assert meta_http["fallback_errors"] == []


# ---------------------------------------------------------------------------
# 4. Native-4K Truthfulness Across Manifest, Curated Assets & Preflight
# ---------------------------------------------------------------------------

def test_wave16a_manifest_and_curated_native_4k_truthfulness_and_multidomain_diversity():
    manifest_path = REPO_ROOT / "assets" / "media_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert len(manifest) == 173

    allowed = media_selector.load_allowed_domains()
    domains_used = set()
    for entry in manifest:
        rel = entry["path"]
        url = str(entry.get("source_url") or "")
        sw = int(entry.get("source_width") or 0)
        sh = int(entry.get("source_height") or 0)
        w = int(entry.get("width") or 0)
        h = int(entry.get("height") or 0)

        assert sw >= 3840 and sh >= 2160, f"Manifest entry {rel} below native 4K: {sw}x{sh}"
        assert w >= 3840 and h >= 2160, f"Manifest entry {rel} plate below 4K: {w}x{h}"
        assert entry.get("is_4k") is True
        assert "/thumb/" not in url.lower() and "1920px-" not in url.lower(), (
            f"Downscaled thumbnail URL found in manifest for {rel}: {url}"
        )
        assert media_selector.is_url_allowed(url, allowed), f"Disallowed URL for {rel}: {url}"
        domains_used.add(str(entry.get("source_domain") or "").lower())

    # Multi-domain diversification beyond Wikimedia alone
    assert len(domains_used) >= 2, f"Expected multi-domain sourcing, found only: {domains_used}"
    assert "images-assets.nasa.gov" in domains_used

    # CURATED_REMOTE_ASSETS: zero 1920px thumbs, all native >= 3840x2160, multi-domain
    curated_domains = set()
    for rel, item in media_selector.CURATED_REMOTE_ASSETS.items():
        u = str(item.get("url") or "")
        su = str(item.get("source_url") or "")
        assert "/thumb/" not in u.lower() and "1920px-" not in u.lower(), (
            f"Hardcoded thumbnail URL in CURATED_REMOTE_ASSETS[{rel!r}]: {u}"
        )
        assert media_selector.is_url_allowed(u, allowed)
        assert media_selector.is_url_allowed(su, allowed)
        sw = int(item.get("source_width") or 0)
        sh = int(item.get("source_height") or 0)
        assert sw >= 3840 and sh >= 2160, f"CURATED_REMOTE_ASSETS[{rel!r}] sub-4K: {sw}x{sh}"
        curated_domains.add(str(item.get("source_domain") or "").lower())
    assert len(curated_domains) >= 2


def test_wave16a_preflight_enforces_native_4k_truthfulness(tmp_path):
    real_dir = tmp_path / "real"
    real_dir.mkdir()
    img_path = real_dir / "portcrane.jpg"
    Image.new("RGB", (640, 360), (30, 40, 60)).save(img_path, format="JPEG")

    # Manifest entry with upscaled 3840x2160 plate but sub-4K native source_width/source_height MUST fail preflight
    mpath = tmp_path / "manifest_sub4k.json"
    mpath.write_text(
        json.dumps([
            {
                "path": "portcrane.jpg",
                "source_type": "remote",
                "source_category": "real_photo",
                "source_domain": "upload.wikimedia.org",
                "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/af/Port.jpg",
                "width": 3840,
                "height": 2160,
                "source_width": 1680,
                "source_height": 1116,
                "is_4k": True,
            }
        ]),
        encoding="utf-8",
    )
    report_bad = media_selector.preflight_media_manifest(manifest_path=mpath, real_dir=real_dir)
    assert report_bad["ready_for_real_4k"] is False
    assert report_bad["sub_4k_count"] == 1
    assert report_bad["sub_4k_paths"] == ["portcrane.jpg"]
    assert report_bad["native_4k_count"] == 0

    # Manifest entry with verified native >= 3840x2160 passes preflight
    mpath.write_text(
        json.dumps([
            {
                "path": "portcrane.jpg",
                "source_type": "remote",
                "source_category": "real_photo",
                "source_domain": "images-assets.nasa.gov",
                "source_url": "https://images-assets.nasa.gov/image/iss025e015176/iss025e015176~orig.jpg",
                "width": 3840,
                "height": 2160,
                "source_width": 4256,
                "source_height": 2913,
                "is_4k": True,
            }
        ]),
        encoding="utf-8",
    )
    report_ok = media_selector.preflight_media_manifest(manifest_path=mpath, real_dir=real_dir)
    assert report_ok["ready_for_real_4k"] is True
    assert report_ok["sub_4k_count"] == 0
    assert report_ok["native_4k_count"] == 1
    assert report_ok["domain_diversity_count"] == 1
