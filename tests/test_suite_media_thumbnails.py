"""Consolidated Domain Suite 3: Media Selector, RealMedia, Thumbnails, Portraits & Manifest.

Consolidates unique, valid behavioral assertions from:
- Wave 8B (streaming size cap, strict content-type, CGNAT/non-global IP blocking, domain allowlist, CLI help)
- Wave 10A (warm 4K manifest cache hit, lock-free concurrent HTTP, pinned HTTPS SNI & rebinding block, thread-local session pooling)
- Wave 12C (cover/A-B thumbnails photographic backdrop & emblem, platform cover profiles, redirect loop blocking, magic bytes)
- Wave 13A & 18A (100% native 4K allowlisted manifest, zero tracking params, zero foreign-museum/branded/banknote URLs, URL uniqueness, كوكل)
- Wave 16A (domain allowlist JSON/txt sync, env-key gated fetchers, AI 4K plate provider wiring, preflight native 4K)
- Wave 16B (all 11 official portraits present & high-res, PORTRAIT_REGISTRY coverage, mandatory clean border, HD previews)
- Wave 19A (committed YouTube <=2MB upload JPEGs, adaptive binary search export, backdrop cache, zero full-4K RGBA alloc, atomic writes, distinct A/B/C variants)
- Wave 19B (AI endpoint SSRF hardening, DNS SSRF blocking, response byte cap, cross-host redirect auth stripping, parallel NASA fetches, persistent pools)
"""
from __future__ import annotations

import ast
import base64
import collections
import io
import json
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qsl, urlparse

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline import media_selector  # noqa: E402
from pipeline import thumbnail_gen as tg  # noqa: E402

EPISODE_DIR = REPO_ROOT / "videos" / "iraq-digital-govt"
DIST_THUMBS = EPISODE_DIR / "thumbnails"
PEOPLE_DIR = REPO_ROOT / "assets" / "people"
MANIFEST_PATH = REPO_ROOT / "assets" / "media_manifest.json"
ALLOWLIST_TXT = REPO_ROOT / "assets" / "image-source-domains.txt"

FORBIDDEN_GOOGLE_AR = "\u063a\u0648\u063a\u0644"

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

TRACKING_PARAM_NAMES = frozenset({
    "fbclid", "gclid", "mc_cid", "mc_eid", "igsh", "igshid",
    "ref", "ref_src", "ref_url", "source", "campaign", "content",
    "auto", "cs", "fit", "w", "h",
})

FORBIDDEN_MANIFEST_TOKENS = (
    "palais_erzherzog", "wiener_hofburg", "nsa-museum", "computer_museum_of_america",
    "welsbach_museum", "stasimuseum", "beverley_guildhall", "fdr_library",
    "cpd_interdominios", "asperitas_aic24", "wikimedia_foundation_servers",
    "htc_desire", "ambigram_credit_card", "antigen-schnelltest",
    "archivesontario", "161129-dulles-ofo-ops", "loc_matpc.",
    "elite_container_terminals", "red_hook_container_terminal",
    "am_607476", "am_607511", "am_607500", "am_1996.30.13",
)


def _make_sample_photo(size: tuple[int, int] = (1280, 720), seed: int = 7):
    np = pytest.importorskip("numpy")
    Image = pytest.importorskip("PIL.Image")
    rng = np.random.default_rng(seed)
    w, h = size
    sw, sh = max(64, w // 4), max(36, h // 4)
    yy = np.linspace(0.0, 1.0, sh, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, sw, dtype=np.float32)[None, :]
    r = np.clip(40.0 + 120.0 * xx + rng.normal(0, 14, (sh, sw)), 0, 255).astype(np.uint8)
    g = np.clip(30.0 + 100.0 * yy + rng.normal(0, 14, (sh, sw)), 0, 255).astype(np.uint8)
    b = np.clip(60.0 + 110.0 * (1.0 - 0.5 * xx) + rng.normal(0, 14, (sh, sw)), 0, 255).astype(np.uint8)
    return Image.fromarray(np.stack([r, g, b], axis=-1), mode="RGB").resize((w, h), Image.Resampling.BILINEAR)


def _make_4k_photo(path: Path, *, seed: int = 42, size: tuple[int, int] = (3840, 2160)) -> Path:
    img = _make_sample_photo(size=size, seed=seed)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, format="JPEG", quality=88)
    return path


# ---------------------------------------------------------------------------
# 1. Media Selector SSRF Hardening, DNS Pinning & Redirect Credential Stripping
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "unsafe_url",
    [
        "",
        "http://api.openai.com/v1/images/generations",
        "ftp://api.openai.com/v1/images/generations",
        "file:///etc/passwd",
        "https://user:pass@api.openai.com/v1/images/generations",
        "https://api.openai.com:8443/v1/images/generations",
        "https://127.0.0.1/v1/images/generations",
        "https://10.0.0.5/v1/images/generations",
        "https://172.16.0.10/v1/images/generations",
        "https://192.168.1.20/v1/images/generations",
        "https://169.254.169.254/latest/meta-data/",
        "https://100.64.0.1/internal",
        "https://[::1]/v1/images/generations",
        "https://[fc00::1]/v1/images/generations",
        "https://[fe80::1]/v1/images/generations",
        "https://localhost/v1/images/generations",
        "https://sub.localhost/v1/images/generations",
        "https://printer.local/v1/images/generations",
        "https://api.openai.com/v1/\r\ninjected",
    ],
)
def test_ai_endpoint_url_rejects_non_https_and_literal_ssrf_targets(unsafe_url):
    with pytest.raises(ValueError):
        media_selector.validate_ai_endpoint_url(unsafe_url, resolve_dns=False)


@pytest.mark.parametrize(
    "blocked_ip",
    ["127.0.0.1", "10.1.2.3", "172.16.4.5", "192.168.10.20", "169.254.169.254", "100.64.1.1", "::1", "fc00::1", "fe80::1", "::ffff:127.0.0.1"],
)
def test_ai_endpoint_dns_ssrf_blocks_private_loopback_and_metadata_ips(monkeypatch, blocked_ip):
    media_selector.clear_dns_cache()
    family = socket.AF_INET6 if ":" in blocked_ip else socket.AF_INET
    monkeypatch.setattr(
        media_selector.socket,
        "getaddrinfo",
        lambda host, port, type=0: [(family, socket.SOCK_STREAM, 6, "", (blocked_ip, port))],
    )
    with pytest.raises(ValueError, match="SSRF blocked"):
        media_selector.validate_ai_endpoint_url("https://ai-provider.example.com/v1/generate", resolve_dns=True)


def test_openai_provider_blocks_ssrf_and_ai_request_enforces_byte_cap(monkeypatch):
    requests = pytest.importorskip("requests")
    media_selector.clear_dns_cache()
    monkeypatch.setenv("AI_IMAGE_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key")
    monkeypatch.setenv("OPENAI_IMAGE_API_URL", "https://api.openai.com/v1/images/generations")

    def _fake_dns(host, port, type=0):
        if host == "api.openai.com":
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("104.18.7.192", port))]
        if host == "evil-internal.example.com":
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("169.254.169.254", port))]
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))]

    monkeypatch.setattr(media_selector.socket, "getaddrinfo", _fake_dns)
    monkeypatch.setattr(
        requests,
        "post",
        lambda url, **kw: SimpleNamespace(
            status_code=200,
            headers={"Content-Type": "application/json"},
            content=b'{"data": [{"url": "https://evil-internal.example.com/meta"}]}',
            raise_for_status=lambda: None,
            json=lambda: {"data": [{"url": "https://evil-internal.example.com/meta"}]},
        ),
    )
    get_called = []
    monkeypatch.setattr(requests, "get", lambda *a, **kw: get_called.append(a))

    provider = media_selector.resolve_env_ai_4k_provider()
    assert provider is not None
    with pytest.raises(ValueError, match="SSRF blocked"):
        provider(prompt="Baghdad night", rel_path="baghdad_night.jpg", dest_path=Path("/tmp/unused.jpg"), width=3840, height=2160, timeout=10)
    assert get_called == []

    # Streaming byte cap abort
    closed = {"stream": False}

    class _StreamingOverflowResp:
        status_code = 200
        headers = {"Content-Type": "image/png"}

        def iter_content(self, chunk_size=65536):
            yield b"A" * 600
            yield b"B" * 600

        def close(self):
            closed["stream"] = True

    monkeypatch.setattr(requests, "get", lambda *a, **kw: _StreamingOverflowResp())
    with pytest.raises(ValueError, match="mid-stream"):
        media_selector._safe_ai_http_request("GET", "https://cdn.example.com/stream.png", max_bytes=1024, timeout=5)
    assert closed["stream"] is True


def test_cross_host_redirect_strips_auth_headers_and_blocks_ssrf_redirect(monkeypatch):
    requests = pytest.importorskip("requests")
    media_selector.clear_dns_cache()
    allowed = {"api.pexels.com", "images.pexels.com"}
    monkeypatch.setattr(
        media_selector.socket,
        "getaddrinfo",
        lambda host, port, type=0: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("104.18.10.10", port))],
    )

    recorded_hops: list[tuple[str, dict]] = []

    def _fake_get(url, params=None, headers=None, timeout=12, allow_redirects=False, stream=True):
        assert allow_redirects is False
        recorded_hops.append((url, dict(headers or {})))
        if url == "https://api.pexels.com/v1/search":
            return SimpleNamespace(status_code=302, headers={"Location": "https://api.pexels.com/v2/search"}, content=b"")
        if url == "https://api.pexels.com/v2/search":
            return SimpleNamespace(status_code=302, headers={"Location": "https://images.pexels.com/photos/final.jpg"}, content=b"")
        return SimpleNamespace(status_code=200, headers={"Content-Type": "application/json"}, content=b'{"ok": true}')

    monkeypatch.setattr(requests, "get", _fake_get)
    resp = media_selector._safe_http_get(
        "https://api.pexels.com/v1/search",
        allowed,
        headers={
            "Authorization": "Bearer secret",
            "X-Api-Key": "k2",
            "Cookie": "c=1",
            "User-Agent": media_selector.PIPELINE_USER_AGENT,
        },
        timeout=5,
    )
    assert resp.status_code == 200 and len(recorded_hops) == 3
    assert recorded_hops[0][1]["Authorization"] == "Bearer secret"
    assert recorded_hops[1][1]["Authorization"] == "Bearer secret"
    hop3 = {k.lower(): v for k, v in recorded_hops[2][1].items()}
    assert "authorization" not in hop3 and "x-api-key" not in hop3 and "cookie" not in hop3


def test_pinned_https_connection_preserves_sni_blocks_rebinding_and_no_global_lock(monkeypatch):
    assert not hasattr(media_selector, "_DNS_PIN_LOCK")
    pinned_addrs = [(socket.AF_INET, "208.80.154.240", 443)]
    pool_cls = media_selector._make_pinned_https_pool_class("upload.wikimedia.org", 443, pinned_addrs)
    conn = pool_cls.ConnectionCls("upload.wikimedia.org", port=443)
    assert conn.host == "upload.wikimedia.org"

    connected_to = []
    dns_called = []

    class _FakeSock:
        def __init__(self, family, socktype):
            self.family, self.socktype = family, socktype

        def setsockopt(self, *args):
            pass

        def settimeout(self, t):
            pass

        def connect(self, addr):
            connected_to.append(addr)

        def close(self):
            pass

    monkeypatch.setattr(media_selector.socket, "socket", _FakeSock)
    monkeypatch.setattr(media_selector.socket, "getaddrinfo", lambda *a, **kw: (dns_called.append(a), [])[1])

    sock = conn._new_conn()
    assert isinstance(sock, _FakeSock)
    assert connected_to == [("208.80.154.240", 443)]
    assert dns_called == []

    for evil_ip in ("100.64.0.1", "127.0.0.1"):
        evil_pool = media_selector._make_pinned_https_pool_class("upload.wikimedia.org", 443, [(socket.AF_INET, evil_ip, 443)])
        with pytest.raises(ValueError, match="SSRF blocked at socket connect"):
            evil_pool.ConnectionCls("upload.wikimedia.org", port=443)._new_conn()

    s1 = media_selector._get_thread_pinned_session("upload.wikimedia.org", 443, pinned_addrs)
    s2 = media_selector._get_thread_pinned_session("upload.wikimedia.org", 443, pinned_addrs)
    s3 = media_selector._get_thread_pinned_session("upload.wikimedia.org", 443, [(socket.AF_INET, "208.80.154.241", 443)])
    assert s1 is s2 and s3 is not s1


def test_http_ai_provider_e2e_and_no_stale_script_refs(tmp_path, monkeypatch):
    requests = pytest.importorskip("requests")
    Image = pytest.importorskip("PIL.Image")

    src = (REPO_ROOT / "pipeline" / "media_selector.py").read_text(encoding="utf-8")
    assert "video/script-round36.txt" not in src
    assert "videos/iraq-digital-govt/script-round36.txt" in src

    media_selector.clear_dns_cache()
    monkeypatch.setenv("AI_IMAGE_PROVIDER", "http")
    monkeypatch.setenv("AI_4K_PLATE_API_URL", "https://ai.public.example.com/v1/generate")
    monkeypatch.setenv("AI_4K_PLATE_API_KEY", "test-ai-token")
    monkeypatch.setattr(
        media_selector.socket, "getaddrinfo",
        lambda host, port, type=0: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))],
    )
    buf = io.BytesIO()
    Image.new("RGB", (320, 180), (18, 0, 43)).save(buf, format="PNG")
    b64_png = base64.b64encode(buf.getvalue()).decode("ascii")
    monkeypatch.setattr(
        requests, "post",
        lambda url, **kw: SimpleNamespace(
            status_code=200, headers={"Content-Type": "application/json"}, content=b"",
            raise_for_status=lambda: None, json=lambda: {"image_b64": b64_png},
        ),
    )
    out_path = tmp_path / "ai_plate.jpg"
    meta = media_selector.generate_ai_4k_plate("paper.jpg", out_path)
    assert out_path.is_file() and meta["source_type"] == "ai_4k_plate" and meta["provider_used"] is True


# ---------------------------------------------------------------------------
# 2. Media Selector Caching, Parallel NASA Fetch & Persistent Pools
# ---------------------------------------------------------------------------

def test_warm_4k_cache_hit_zero_image_open_and_invalidation(tmp_path, monkeypatch):
    real_dir = tmp_path / "assets" / "real"
    manifest_path = tmp_path / "assets" / "media_manifest.json"
    img_path = _make_4k_photo(real_dir / "ch02_04" / "sample_4k.jpg", seed=7)

    monkeypatch.setattr(media_selector, "REAL_DIR", real_dir)
    monkeypatch.setattr(media_selector, "MANIFEST_JSON", manifest_path)
    media_selector._MANIFEST_INDEX_CACHE.clear()

    open_calls = []
    real_open = media_selector.Image.open
    monkeypatch.setattr(media_selector.Image, "open", lambda *a, **kw: (open_calls.append(a[0] if a else None), real_open(*a, **kw))[1])

    cold_meta = media_selector.ensure_asset("ch02_04/sample_4k.jpg", fetch_remote=False)
    assert len(open_calls) == 1
    assert (cold_meta["width"], cold_meta["height"]) == (3840, 2160)
    assert cold_meta["source_category"] == "real_photo"

    manifest_path.write_text(json.dumps([cold_meta]), encoding="utf-8")
    open_calls.clear()
    warm_meta = media_selector.ensure_asset("ch02_04/sample_4k.jpg", fetch_remote=False)
    assert len(open_calls) == 0
    assert warm_meta["width"] == cold_meta["width"]

    _make_4k_photo(img_path, seed=99)
    open_calls.clear()
    mutated_meta = media_selector.ensure_asset("ch02_04/sample_4k.jpg", fetch_remote=False)
    assert len(open_calls) == 1
    assert mutated_meta["content_sha256"] != cold_meta["content_sha256"]


def test_fetch_nasa_parallel_and_persistent_provider_pool_reuse(monkeypatch):
    allowed = media_selector.load_allowed_domains()
    n_items = 6
    lock = threading.Lock()
    in_flight = 0
    max_in_flight = 0

    def _fake_safe_get(url, allowed_domains, params=None, headers=None, timeout=8, **_kw):
        nonlocal in_flight, max_in_flight
        if url == "https://images-api.nasa.gov/search":
            return SimpleNamespace(
                status_code=200,
                json=lambda: {
                    "collection": {
                        "items": [
                            {
                                "href": f"https://images-assets.nasa.gov/image/nasa_item_{i}/collection.json",
                                "data": [{"nasa_id": f"nasa_item_{i}", "title": f"Earth Night Horizon {i}", "description": f"Orbital view {i}", "keywords": ["Earth"]}],
                            }
                            for i in range(n_items)
                        ]
                    }
                },
            )
        with lock:
            in_flight += 1
            max_in_flight = max(max_in_flight, in_flight)
        try:
            time.sleep(0.05)
            if url.endswith("/collection.json"):
                item_id = url.split("/image/")[1].split("/")[0]
                return SimpleNamespace(
                    status_code=200,
                    json=lambda item_id=item_id: [
                        f"https://images-assets.nasa.gov/image/{item_id}/{item_id}~orig.jpg",
                        f"https://images-assets.nasa.gov/image/{item_id}/metadata.json",
                    ],
                )
            return SimpleNamespace(status_code=200, json=lambda: {"File:ImageWidth": 4096, "File:ImageHeight": 2304})
        finally:
            with lock:
                in_flight -= 1

    monkeypatch.setattr(media_selector, "_safe_http_get", _fake_safe_get)
    cands = media_selector.fetch_nasa_candidates("Earth night lights", allowed, timeout=8)
    assert len(cands) == n_items
    assert [c["title"] for c in cands] == [f"Earth Night Horizon {i}" for i in range(n_items)]
    assert max_in_flight >= 2

    # Persistent pool reuse
    media_selector._shutdown_shared_pools()
    pool_before = media_selector._get_provider_pool()
    assert media_selector._get_provider_pool() is pool_before
    media_selector._shutdown_shared_pools()
    assert media_selector._get_provider_pool() is not pool_before


def test_media_selector_cli_help_and_domain_allowlist_sync():
    res = subprocess.run([sys.executable, str(REPO_ROOT / "pipeline" / "media_selector.py"), "--help"], capture_output=True, text=True, timeout=15)
    assert res.returncode == 0

    allowed = media_selector.load_allowed_domains()
    assert len(allowed) > 0
    assert ALLOWLIST_TXT.is_file()
    assert not media_selector.is_url_allowed("https://evil.upload.wikimedia.org/x.jpg", allowed)
    assert not media_selector.is_url_allowed("https://upload.wikimedia.org/foo\\bar.jpg", allowed)


# ---------------------------------------------------------------------------
# 3. Media Manifest Cleanliness, Native 4K Truthfulness & Iraqi Terminology
# ---------------------------------------------------------------------------

def test_media_manifest_100_percent_native_4k_clean_and_zero_tracking_params():
    raw_text = MANIFEST_PATH.read_text(encoding="utf-8")
    assert FORBIDDEN_GOOGLE_AR not in raw_text
    manifest = json.loads(raw_text)
    assert isinstance(manifest, list) and len(manifest) == 173

    allowed = media_selector.load_allowed_domains()
    domains_used = set()
    urls = []

    for entry in manifest:
        url = str(entry.get("source_url") or "").strip()
        urls.append(url)
        parsed = urlparse(url)
        for k, _v in parse_qsl(parsed.query, keep_blank_values=True):
            assert not k.lower().startswith("utm_") and k.lower() not in TRACKING_PARAM_NAMES
        if parsed.netloc.lower() in ("upload.wikimedia.org", "images-assets.nasa.gov"):
            assert not parsed.query

        assert int(entry.get("source_width") or 0) >= 3840
        assert int(entry.get("source_height") or 0) >= 2160
        assert int(entry.get("width") or 0) >= 3840
        assert int(entry.get("height") or 0) >= 2160
        assert entry.get("is_4k") is True
        assert url.startswith("https://") and media_selector.is_url_allowed(url, allowed)
        assert "/thumb/" not in url.lower() and "1920px-" not in url.lower()
        host = (parsed.hostname or "").lower()
        assert str(entry.get("source_domain") or "").lower() == host
        domains_used.add(host)

        attr = str(entry.get("attribution") or "")
        haystack = f"{url} {attr}".lower()
        for tok in FORBIDDEN_MANIFEST_TOKENS:
            assert tok not in haystack, f"Forbidden token {tok!r} in {entry['path']}"
        assert media_selector.is_metadata_clean(
            title=attr, description=str(entry.get("query") or ""), license_name=str(entry.get("license") or ""), url=url
        )

    assert len(domains_used) >= 2
    assert "images-assets.nasa.gov" in domains_used and "upload.wikimedia.org" in domains_used
    counts = collections.Counter(urls)
    assert max(counts.values()) <= 2
    assert len(counts) >= int(len(manifest) * 0.90)


# ---------------------------------------------------------------------------
# 4. Thumbnails, <= 2 MB YouTube Upload JPEGs, Caching & Atomic Writes
# ---------------------------------------------------------------------------

def test_committed_youtube_upload_jpegs_and_distinct_abc_variants():
    np = pytest.importorskip("numpy")
    Image = pytest.importorskip("PIL.Image")

    # Episode root must have ZERO cover* files
    assert list(EPISODE_DIR.glob("cover*")) == []
    # Thumbnails dir must contain ONLY the canonical Variant B YouTube + Facebook covers + manifest
    assert set(p.name for p in DIST_THUMBS.iterdir()) == {
        "youtube_4k.png",
        "youtube_upload.jpg",
        "facebook_1080p.png",
        "manifest.json",
    }

    yt_4k = DIST_THUMBS / "youtube_4k.png"
    yt_jpg = DIST_THUMBS / "youtube_upload.jpg"
    fb_1080p = DIST_THUMBS / "facebook_1080p.png"

    assert 0 < yt_jpg.stat().st_size <= tg.YOUTUBE_MAX_UPLOAD_BYTES
    with Image.open(yt_jpg) as im:
        assert im.format == "JPEG" and im.mode == "RGB" and im.size == (3840, 2160)
    with Image.open(yt_4k) as im:
        assert im.size == (3840, 2160)
        arr_4k = np.asarray(im.convert("RGB"), dtype=np.float32)
    with Image.open(fb_1080p) as im:
        assert im.size == (1920, 1080)
        arr_fb = np.asarray(im.convert("RGB"), dtype=np.float32)

    # Confirm Iraqi flag tricolor bar (black / green / red) along bottom 1.5% edge of both native covers
    for arr in (arr_4k, arr_fb):
        h, w, _ = arr.shape
        bot = arr[int(h * 0.985):, :, :]
        bot_left = bot[:, int(w * 0.05):int(w * 0.28), :].mean(axis=(0, 1))
        bot_mid = bot[:, int(w * 0.40):int(w * 0.60), :].mean(axis=(0, 1))
        bot_right = bot[:, int(w * 0.72):int(w * 0.95), :].mean(axis=(0, 1))
        assert float(bot_left.max()) < 35.0
        assert bot_mid[1] >= 90.0 and bot_mid[1] > bot_mid[0] + 40.0 and bot_mid[1] > bot_mid[2] + 20.0
        assert bot_right[0] >= 160.0 and bot_right[0] > bot_right[1] + 100.0 and bot_right[0] > bot_right[2] + 100.0

    raw_manifest = (DIST_THUMBS / "manifest.json").read_text(encoding="utf-8")
    assert "/app/" not in raw_manifest and FORBIDDEN_GOOGLE_AR not in raw_manifest
    manifest = json.loads(raw_manifest)
    assert set(manifest["platform_covers"].keys()) == {"youtube-4k", "facebook-1080p"}
    assert "variants" not in manifest
    assert manifest["design_id"] == "variant_b"
    assert manifest["native_dual_render"] is True
    assert manifest["has_tricolor_bar"] is True
    assert manifest["hero_style"] == "editorial_orbital"
    assert manifest["backdrop_source"] == "assets/cover_plates/baghdad_orbital_night_4k.jpg"
    assert manifest["youtube_upload_quality"] >= 90
    assert manifest["emblem_height_ratio"] >= 0.79


def test_thumbnail_export_binary_search_backdrop_cache_atomic_writes_and_terminology(tmp_path, monkeypatch):
    Image = pytest.importorskip("PIL.Image")

    with pytest.raises(ValueError, match="كوكل"):
        tg.ThumbnailSpec(question_primary=f"خدمات {FORBIDDEN_GOOGLE_AR}؟", question_secondary="وحوكمة ذكية").validate()
    tg.ThumbnailSpec(question_primary="خدمات كوكل", question_secondary="وحوكمة ذكية").validate()

    photo = _make_sample_photo((1920, 1080), seed=123)
    full_q95 = len(tg._encode_jpeg_bytes(photo, quality=95, subsampling=0))
    tight_dest = tmp_path / "tight_upload.jpg"
    tight_cap = max(30_000, full_q95 // 3)
    info = tg.export_youtube_upload_jpeg(photo, tight_dest, max_bytes=tight_cap)
    assert tight_dest.is_file() and info["youtube_upload_bytes"] <= tight_cap and info["youtube_upload_quality"] < 95
    with pytest.raises(ValueError):
        tg.export_youtube_upload_jpeg(photo, tmp_path / "bad.jpg", max_bytes=0)

    # Backdrop cache keyed independently of hero_style
    tg.clear_thumbnail_caches()
    plate = tmp_path / "shared_plate.jpg"
    _make_sample_photo((640, 360), seed=11).save(plate, format="JPEG", quality=90)
    open_calls = 0
    real_open = Image.open

    def _counting_open(fp, *args, **kwargs):
        nonlocal open_calls
        if Path(fp).resolve() == plate.resolve():
            open_calls += 1
        return real_open(fp, *args, **kwargs)

    monkeypatch.setattr(tg.Image, "open", _counting_open)
    for style in ("editorial_skyline", "editorial_orbital", "editorial_heritage"):
        tg._build_editorial_backdrop(640, 360, tg.DARK_INDIGO, hero_style=style, backdrop_image_path=str(plate), orientation="landscape")
    assert open_calls == 1

    # No full-4K RGBA divider allocation or bg_snapshot copy in source
    src = (REPO_ROOT / "pipeline" / "thumbnail_gen.py").read_text(encoding="utf-8")
    assert "bg_snapshot = canvas.convert" not in src
    tree = ast.parse(src, filename="thumbnail_gen.py")
    gen_fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "generate_thumbnail")
    for node in ast.walk(gen_fn):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "new":
            if len(node.args) >= 2 and isinstance(node.args[1], ast.Attribute):
                assert node.args[1].attr != "size"

    # Atomic write failure preserves existing file
    target = tmp_path / "existing.json"
    target.write_text('{"version": 1}\n', encoding="utf-8")
    monkeypatch.setattr(tg.os, "replace", lambda s, d: (_ for _ in ()).throw(OSError("simulated")))
    with pytest.raises(OSError, match="simulated"):
        tg._atomic_write_text(target, '{"version": 2}\n')
    assert target.read_text(encoding="utf-8") == '{"version": 1}\n'
    assert list(tmp_path.glob("*.tmp")) == []


# ---------------------------------------------------------------------------
# 5. Official Portraits Inventory, Registry & Mandatory Clean Borders
# ---------------------------------------------------------------------------

def test_official_portraits_inventory_registry_borders_and_hd_previews():
    Image = pytest.importorskip("PIL.Image")
    from components.realmedia import PORTRAIT_REGISTRY, render_framed_portrait_plate, resolve_portrait_path
    from components.tokens import C

    for key, filename in EXPECTED_PORTRAITS.items():
        path = PEOPLE_DIR / filename
        assert path.is_file(), f"Missing portrait for '{key}': {path}"
        with Image.open(path) as im:
            assert im.mode in ("RGB", "RGBA")
            assert im.width >= 500 and im.height >= 500
        assert resolve_portrait_path(key) == path
        assert resolve_portrait_path(filename) == path

    disk_files = {p.name for p in PEOPLE_DIR.glob("*.png")}
    assert disk_files <= set(PORTRAIT_REGISTRY.values())
    assert resolve_portrait_path("mudher_salih") == PEOPLE_DIR / "مظهر محمد صالح.png"

    with pytest.raises(ValueError, match="border_width"):
        render_framed_portrait_plate("salih", border=C.GOLD, border_width=0)
    plate = render_framed_portrait_plate("salih", width=3.2, height=3.8, border=C.GOLD, border_width=10)
    assert plate.is_file()
    with Image.open(plate) as im:
        assert im.mode == "RGBA" and im.width >= 320 and im.height >= 380

    for png in ("ch06_S40TwoStories.png", "ch12_S95MinisterSolved.png"):
        path = EPISODE_DIR / "clips" / png
        assert path.is_file()
        with Image.open(path) as im:
            assert im.size == (1280, 720)


# ---------------------------------------------------------------------------
# 6. 8K Photo Background Plates, Scrims & Box-Free Arabic Typography Helpers
# ---------------------------------------------------------------------------

def test_8k_resolution_presets_and_plate_rendering(tmp_path: Path, monkeypatch):
    np = pytest.importorskip("numpy")
    Image = pytest.importorskip("PIL.Image")
    from components import plates
    from pipeline import realmedia

    monkeypatch.delenv("MANIM_PLATE_RESOLUTION", raising=False)
    assert (plates.MASTER_8K_W, plates.MASTER_8K_H) == (7680, 4320)
    assert (plates.PREVIEW_HD_W, plates.PREVIEW_HD_H) == (1280, 720)
    assert plates.resolve_plate_resolution("8k") == (7680, 4320)
    assert plates.resolve_plate_resolution("8k60") == (7680, 4320)
    assert plates.resolve_plate_resolution("hd") == (1280, 720)
    assert plates.plate_resolution_for_profile("youtube-8k60") == (7680, 4320)
    assert plates.plate_resolution_for_profile("youtube-8k60", preview=True) == (1280, 720)
    assert plates.plate_resolution_for_profile("facebook-1080p60") == (1920, 1080)

    arr = np.full((360, 640, 3), (140, 155, 185), dtype=np.uint8)
    src = Image.fromarray(arr, mode="RGB")
    assert plates.prepare_hd_photo_background(src).size == (1280, 720)
    assert plates.prepare_8k_photo_background(src, sharpen=False).size == (7680, 4320)

    real_dir = tmp_path / "real"
    graded_dir = real_dir / "graded"
    real_dir.mkdir(parents=True)
    src.save(real_dir / "baghdad_test.jpg", format="JPEG", quality=92)
    monkeypatch.setattr(realmedia, "REAL", real_dir)
    monkeypatch.setattr(realmedia, "GRADED", graded_dir)

    with Image.open(realmedia.render_bg_plate_8k("baghdad_test.jpg", preview=True)) as im:
        assert im.size == (1280, 720)
    monkeypatch.setenv("MANIM_PLATE_RESOLUTION", "720p")
    with Image.open(realmedia.render_bg_plate_8k("baghdad_test.jpg", preview=False)) as im:
        assert im.size == (1280, 720)
    monkeypatch.delenv("MANIM_PLATE_RESOLUTION", raising=False)
    with Image.open(realmedia.render_bg_plate_8k("baghdad_test.jpg", preview=False)) as im:
        assert im.size == (7680, 4320)


def test_scrim_and_box_free_arabic_typography_helpers():
    np = pytest.importorskip("numpy")
    Image = pytest.importorskip("PIL.Image")
    from manim import BackgroundRectangle, Rectangle, RoundedRectangle
    from components import plates
    from components.tokens import C, HEADLINE_MAX_WIDTH, MIN_FONT_SIZE, contrast_ratio
    from pipeline import realmedia

    bright = Image.fromarray(np.full((360, 640, 3), (210, 210, 220), dtype=np.uint8), mode="RGB")
    base_mean = float(np.asarray(bright, dtype=np.float32).mean())
    for region in ("center", "top", "bottom", "left", "right", "top_bottom"):
        scrimmed = plates.scrim_for_box_free_text(bright, region=region, strength=0.72, frac=0.55)
        arr = np.asarray(scrimmed, dtype=np.float32)
        assert float(arr.mean()) < base_mean * 0.92

    mob = plates.box_free_text("خدمات كوكل السحابية في العراق", size=24, color="#180530")
    assert mob.is_box_free is True
    assert mob.effective_font_size >= MIN_FONT_SIZE
    assert contrast_ratio(mob.effective_color, C.BG_DEEP) >= 4.5
    assert float(mob.width) <= HEADLINE_MAX_WIDTH + 0.15
    for sub in mob.get_family():
        assert not isinstance(sub, (Rectangle, RoundedRectangle, BackgroundRectangle))

    hl = plates.box_free_headline("الوزارة الجديدة بدون قانون", subtitle="شراكة كوكل والحوسبة السحابية")
    assert hl.is_box_free is True and hl.subtitle_mob is not None
    stack = plates.box_free_stack(["بلا صناديق زائدة", "وضوح عالي على الموبايل", "تباين مطابق للمعايير"])
    assert stack.is_box_free is True and len(stack.line_mobs) == 3
    for helper_mob in (hl, stack):
        for sub in helper_mob.get_family():
            assert not isinstance(sub, (Rectangle, RoundedRectangle, BackgroundRectangle))

    assert realmedia.box_free_text is plates.box_free_text
    assert realmedia.box_free_headline is plates.box_free_headline
    assert realmedia.box_free_stack is plates.box_free_stack
    assert realmedia.scrim_for_box_free_text is plates.scrim_for_box_free_text
