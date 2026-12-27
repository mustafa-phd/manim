"""Wave 10A performance, parity, concurrency, and security regression tests.

Covers all 5 Media, Icons & 4K Plate Performance improvements:
1. Warm 4K manifest content-hash cache + single-open draft decode (`pipeline/media_selector.py`)
2. Pooled `requests.Session` + concurrent provider searches + bounded `resolve_all_assets` concurrency + 429 Retry-After
3. Lock-free DNS-pinned `HTTPAdapter` (zero global `_DNS_PIN_LOCK` serialization, SSRF & TLS SNI preserved)
4. Direct `_PACK_DEFAULT_STYLES` probing + `os.scandir` indexing (`components/icons.py`)
5. 1D mask blur & 1/4-resolution radial glow compositing (`components/plates.py`, `components/realmedia.py`)
"""
from __future__ import annotations

import concurrent.futures
import json
import socket
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFilter


def _make_4k_photo(path: Path, *, seed: int = 42, size: tuple[int, int] = (3840, 2160)) -> Path:
    """Write a realistic 4K JPEG with rich color diversity (> 600 unique colors in 64x36 thumb)."""
    rng = np.random.default_rng(seed)
    w, h = size
    # Smooth gradient + rich color texture at 1/8 scale upscaled so JPEG encodes quickly and has >1000 unique colors
    sw, sh = max(64, w // 8), max(36, h // 8)
    yy = np.linspace(0.0, 1.0, sh, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, sw, dtype=np.float32)[None, :]
    r = np.clip(40.0 + 140.0 * xx + rng.normal(0, 18, (sh, sw)), 0, 255).astype(np.uint8)
    g = np.clip(30.0 + 120.0 * yy + rng.normal(0, 18, (sh, sw)), 0, 255).astype(np.uint8)
    b = np.clip(60.0 + 130.0 * (1.0 - xx * 0.5) + rng.normal(0, 18, (sh, sw)), 0, 255).astype(np.uint8)
    small = Image.fromarray(np.stack([r, g, b], axis=-1), mode="RGB")
    img = small.resize((w, h), Image.Resampling.BILINEAR)
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, format="JPEG", quality=88)
    return path


# ---------------------------------------------------------------------------
# 1. Warm 4K Manifest Content-Hash Cache & Single-Open Draft Decode
# ---------------------------------------------------------------------------

def test_warm_4k_cache_hit_zero_image_open_and_invalidation(tmp_path, monkeypatch):
    from pipeline import media_selector

    real_dir = tmp_path / "assets" / "real"
    manifest_path = tmp_path / "assets" / "media_manifest.json"
    img_path = _make_4k_photo(real_dir / "ch02_04" / "sample_4k.jpg", seed=7)

    monkeypatch.setattr(media_selector, "REAL_DIR", real_dir)
    monkeypatch.setattr(media_selector, "MANIFEST_JSON", manifest_path)
    media_selector._MANIFEST_INDEX_CACHE.clear()

    open_calls = []
    real_open = media_selector.Image.open

    def _spy_open(*args, **kwargs):
        open_calls.append(args[0] if args else None)
        return real_open(*args, **kwargs)

    monkeypatch.setattr(media_selector.Image, "open", _spy_open)

    # Cold miss: opens file AT MOST ONCE (draft decode + shared working image for classification)
    cold_meta = media_selector.ensure_asset("ch02_04/sample_4k.jpg", fetch_remote=False)
    assert len(open_calls) == 1, f"Expected single Image.open on cold miss, got {len(open_calls)}"
    assert (cold_meta["width"], cold_meta["height"]) == (3840, 2160)
    assert cold_meta["source_category"] == "real_photo"
    assert cold_meta["aesthetic_tier"] == 1
    assert cold_meta["ai_fallback"] is False
    assert cold_meta["content_sha256"]
    assert cold_meta["file_size"] == img_path.stat().st_size
    assert cold_meta["screening_schema_version"] == media_selector.SCREENING_SCHEMA_VERSION

    # Persist manifest record
    manifest_path.write_text(json.dumps([cold_meta]), encoding="utf-8")

    # Warm hit: ZERO Image.open calls and ZERO screening/OCR work
    open_calls.clear()
    screen_calls = []
    orig_screen = media_selector.screen_image_for_watermarks_and_logos
    monkeypatch.setattr(
        media_selector,
        "screen_image_for_watermarks_and_logos",
        lambda *a, **kw: (screen_calls.append(a), orig_screen(*a, **kw))[1],
    )
    t0 = time.perf_counter()
    warm_meta = media_selector.ensure_asset("ch02_04/sample_4k.jpg", fetch_remote=False)
    warm_ms = (time.perf_counter() - t0) * 1000.0

    assert len(open_calls) == 0, f"Warm cache hit must perform 0 Image.open calls, got {len(open_calls)}"
    assert len(screen_calls) == 0, "Warm cache hit must perform 0 screening calls"
    assert warm_ms < 100.0, f"Warm cache hit too slow: {warm_ms:.2f}ms"
    for key in (
        "width", "height", "source_category", "aesthetic_tier",
        "ai_fallback", "screening_passed", "screening_score", "screening_flags",
    ):
        assert warm_meta[key] == cold_meta[key], f"Warm vs cold mismatch on {key}"

    # Schema version bump invalidates cache -> single-open re-screen
    monkeypatch.setattr(media_selector, "SCREENING_SCHEMA_VERSION", media_selector.SCREENING_SCHEMA_VERSION + 1)
    open_calls.clear()
    screen_calls.clear()
    bumped_meta = media_selector.ensure_asset("ch02_04/sample_4k.jpg", fetch_remote=False)
    assert len(open_calls) == 1
    assert len(screen_calls) == 1
    assert bumped_meta["screening_schema_version"] == media_selector.SCREENING_SCHEMA_VERSION

    # Restore schema version, persist, then mutate file on disk -> invalidates SHA-256 cache
    monkeypatch.setattr(media_selector, "SCREENING_SCHEMA_VERSION", 1)
    manifest_path.write_text(json.dumps([cold_meta]), encoding="utf-8")
    _make_4k_photo(img_path, seed=99)
    open_calls.clear()
    screen_calls.clear()
    mutated_meta = media_selector.ensure_asset("ch02_04/sample_4k.jpg", fetch_remote=False)
    assert len(open_calls) == 1
    assert len(screen_calls) == 1
    assert mutated_meta["content_sha256"] != cold_meta["content_sha256"]

    # Corrupt manifest is treated safely as a cache miss without raising
    manifest_path.write_text("{corrupt json", encoding="utf-8")
    media_selector._MANIFEST_INDEX_CACHE.clear()
    open_calls.clear()
    recovered_meta = media_selector.ensure_asset("ch02_04/sample_4k.jpg", fetch_remote=False)
    assert len(open_calls) == 1
    assert recovered_meta["width"] == 3840


# ---------------------------------------------------------------------------
# 2 & 3. Lock-Free Pinned HTTPAdapter, Pooled Sessions & Bounded Concurrency
# ---------------------------------------------------------------------------

def test_no_global_dns_pin_lock_and_concurrent_http_not_serialized(monkeypatch):
    import requests
    from pipeline import media_selector

    # Global _DNS_PIN_LOCK must no longer exist on media_selector
    assert not hasattr(media_selector, "_DNS_PIN_LOCK")

    allowed = {"commons.wikimedia.org", "api.openverse.org", "www.loc.gov", "upload.wikimedia.org"}
    host_ips = {
        "commons.wikimedia.org": "208.80.154.224",
        "api.openverse.org": "104.26.10.233",
        "www.loc.gov": "140.147.249.7",
        "upload.wikimedia.org": "208.80.154.240",
    }

    def _fake_dns(host, port, *args, **kwargs):
        ip = host_ips[host.rstrip(".").lower()]
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, port or 443))]

    monkeypatch.setattr(socket, "getaddrinfo", _fake_dns)

    in_flight = 0
    max_in_flight = 0
    counter_lock = threading.Lock()
    seen_ips_by_host: dict[str, str] = {}

    def _fake_requests_get(req_url, **kw):
        nonlocal in_flight, max_in_flight
        host = req_url.split("/")[2]
        infos = socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM)
        with counter_lock:
            seen_ips_by_host[host] = infos[0][4][0]
            in_flight += 1
            if in_flight > max_in_flight:
                max_in_flight = in_flight
        time.sleep(0.18)
        with counter_lock:
            in_flight -= 1
        return SimpleNamespace(status_code=200, headers={"Content-Type": "application/json"}, content=b"{}")

    monkeypatch.setattr(requests, "get", _fake_requests_get)

    urls = [f"https://{h}/test" for h in host_ips]
    t0 = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        resps = list(pool.map(lambda u: media_selector._safe_http_get(u, allowed, resolve_dns=True), urls))
    elapsed = time.perf_counter() - t0

    assert all(r.status_code == 200 for r in resps)
    # 4 concurrent requests across 4 hosts with 180ms sleep should complete near ~200ms, NOT ~720ms
    assert max_in_flight == 4, f"Expected 4/4 concurrent requests in flight, got {max_in_flight}"
    assert elapsed < 0.55, f"Concurrent requests appear serialized: {elapsed:.3f}s"
    assert seen_ips_by_host == host_ips


def test_pinned_https_connection_preserves_sni_and_blocks_rebinding(monkeypatch):
    from pipeline import media_selector

    # 1. Pinned HTTPSConnection connects directly to pre-validated IP while preserving original host for SNI/Host
    pinned_addrs = [(socket.AF_INET, "208.80.154.240", 443)]
    pool_cls = media_selector._make_pinned_https_pool_class("upload.wikimedia.org", 443, pinned_addrs)
    conn = pool_cls.ConnectionCls("upload.wikimedia.org", port=443)
    assert conn.host == "upload.wikimedia.org"

    connected_to = []
    dns_called = []

    class _FakeSock:
        def __init__(self, family, socktype):
            self.family = family
            self.socktype = socktype

        def setsockopt(self, *args):
            pass

        def settimeout(self, t):
            pass

        def connect(self, addr):
            connected_to.append(addr)

        def close(self):
            pass

    monkeypatch.setattr(media_selector.socket, "socket", _FakeSock)
    monkeypatch.setattr(
        media_selector.socket,
        "getaddrinfo",
        lambda *a, **kw: (dns_called.append(a), [])[1],
    )

    sock = conn._new_conn()
    assert isinstance(sock, _FakeSock)
    assert connected_to == [("208.80.154.240", 443)]
    assert dns_called == [], "Pinned _new_conn must perform zero OS DNS lookups"
    assert conn.host == "upload.wikimedia.org"

    # 2. Connect-time SSRF guard rejects CGNAT & loopback even if passed into pinned_addrs
    for evil_ip in ("100.64.0.1", "127.0.0.1"):
        evil_pool = media_selector._make_pinned_https_pool_class(
            "upload.wikimedia.org", 443, [(socket.AF_INET, evil_ip, 443)]
        )
        evil_conn = evil_pool.ConnectionCls("upload.wikimedia.org", port=443)
        with pytest.raises(ValueError, match="SSRF blocked at socket connect"):
            evil_conn._new_conn()

    # 3. Thread-local session pooling reuses session for identical (host, port, pinned_addrs)
    s1 = media_selector._get_thread_pinned_session("upload.wikimedia.org", 443, pinned_addrs)
    s2 = media_selector._get_thread_pinned_session("upload.wikimedia.org", 443, pinned_addrs)
    s3 = media_selector._get_thread_pinned_session(
        "upload.wikimedia.org", 443, [(socket.AF_INET, "208.80.154.241", 443)]
    )
    assert s1 is s2, "Expected pooled session reuse for identical pinned IPs"
    assert s3 is not s1, "Changed pinned IPs must not reuse stale session/sockets"


def test_per_host_semaphore_cap_and_429_retry_after(monkeypatch):
    import requests
    from pipeline import media_selector

    allowed = {"api.openverse.org"}
    host = "api.openverse.org"
    media_selector._HOST_SEMAPHORES.pop(host, None)

    # 1. Per-host concurrency cap <= MAX_CONCURRENT_PER_HOST
    in_flight = 0
    max_in_flight = 0
    lock = threading.Lock()

    def _slow_host_get(req_url, **kw):
        nonlocal in_flight, max_in_flight
        with lock:
            in_flight += 1
            max_in_flight = max(max_in_flight, in_flight)
        time.sleep(0.06)
        with lock:
            in_flight -= 1
        return SimpleNamespace(status_code=200, headers={"Content-Type": "application/json"}, content=b"{}")

    monkeypatch.setattr(requests, "get", _slow_host_get)
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        list(
            pool.map(
                lambda i: media_selector._safe_http_get(
                    f"https://{host}/v1/images/?q={i}", allowed, resolve_dns=False
                ),
                range(8),
            )
        )
    assert max_in_flight <= media_selector.MAX_CONCURRENT_PER_HOST

    # 2. HTTP 429 triggers Retry-After backoff and succeeds on retry
    attempts = {"n": 0}
    slept = []
    monkeypatch.setattr(media_selector.time, "sleep", lambda s: slept.append(s))

    def _flaky_429_get(req_url, **kw):
        attempts["n"] += 1
        if attempts["n"] == 1:
            return SimpleNamespace(
                status_code=429,
                headers={"Retry-After": "0.25"},
                content=b"",
                close=lambda: None,
            )
        return SimpleNamespace(
            status_code=200,
            headers={"Content-Type": "application/json"},
            content=b'{"ok":true}',
        )

    monkeypatch.setattr(requests, "get", _flaky_429_get)
    resp = media_selector._safe_http_get(
        f"https://{host}/v1/images/?q=retry", allowed, resolve_dns=False
    )
    assert resp.status_code == 200
    assert attempts["n"] == 2
    assert slept == [0.25]


def test_fetch_multidomain_4k_candidates_runs_providers_concurrently(monkeypatch):
    from pipeline import media_selector

    allowed = {"commons.wikimedia.org", "api.openverse.org", "www.loc.gov", "upload.wikimedia.org"}
    in_flight = 0
    max_in_flight = 0
    lock = threading.Lock()

    def _make_fetcher(tag):
        def _fetch(query, allowed_domains, timeout=8):
            nonlocal in_flight, max_in_flight
            with lock:
                in_flight += 1
                max_in_flight = max(max_in_flight, in_flight)
            time.sleep(0.12)
            with lock:
                in_flight -= 1
            return [
                {
                    "url": f"https://upload.wikimedia.org/wikipedia/commons/{tag}_baghdad_bridge.jpg",
                    "source_domain": "upload.wikimedia.org",
                    "license": "CC BY-SA 4.0",
                    "attribution": f"{tag} photographer",
                    "title": "Baghdad Tigris river bridge night lights",
                    "description": "Baghdad bridge night city lights",
                    "categories": "",
                    "width": 3840,
                    "height": 2160,
                    "is_4k": True,
                }
            ]
        return _fetch

    monkeypatch.setattr(media_selector, "fetch_wikimedia_candidates", _make_fetcher("wm"))
    monkeypatch.setattr(media_selector, "fetch_openverse_candidates", _make_fetcher("ov"))
    monkeypatch.setattr(media_selector, "fetch_loc_candidates", _make_fetcher("loc"))

    t0 = time.perf_counter()
    cands = media_selector.fetch_multidomain_4k_candidates(
        "Baghdad bridge night lights", allowed_domains=allowed
    )
    elapsed = time.perf_counter() - t0

    assert len(cands) == 3
    assert max_in_flight >= 2, f"Expected concurrent provider searches, max_in_flight={max_in_flight}"
    assert elapsed < 0.30, f"Provider searches ran serially: {elapsed:.3f}s"


def test_resolve_all_assets_workers_1_vs_6_deterministic_and_dedupes_stems(tmp_path, monkeypatch):
    from pipeline import media_selector

    discovered = {
        "ch02_04/alpha.jpg": ["S01"],
        "ch02_04/beta.jpg": ["S02"],
        "ch02_04/gamma.jpg": ["S03"],
        "ch05_07/alpha.jpg": ["S04"],  # sibling stem -> must reuse stem_cache, never fetch twice
        "ch05_07/delta.jpg": ["S05"],
        "ch08_10/epsilon.jpg": ["S06"],
    }
    monkeypatch.setattr(media_selector, "discover_referenced_assets", lambda: discovered)
    monkeypatch.setattr(media_selector, "load_allowed_domains", lambda: {"upload.wikimedia.org"})
    monkeypatch.setattr(media_selector, "REAL_DIR", tmp_path / "assets" / "real")
    monkeypatch.setattr(media_selector, "MANIFEST_JSON", tmp_path / "assets" / "media_manifest.json")

    fetch_counts: dict[str, int] = {}
    count_lock = threading.Lock()

    def _fake_ensure(rel_path, fetch_remote=False, allowed_domains=None, cache=None, used_urls=None, **kw):
        stem = Path(rel_path).stem
        if cache is not None and stem in cache:
            meta = dict(cache[stem]["meta"])
            meta["path"] = rel_path
            return meta
        time.sleep(0.04)
        with count_lock:
            fetch_counts[stem] = fetch_counts.get(stem, 0) + 1
        url = f"https://upload.wikimedia.org/wikipedia/commons/{stem}.jpg"
        if used_urls is not None:
            used_urls.add(url)
        dest = media_selector.REAL_DIR / rel_path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b"fake")
        meta = {
            "path": rel_path,
            "source_type": "remote",
            "source_url": url,
            "width": 3840,
            "height": 2160,
            "content_sha256": f"sha_{stem}",
            "file_size": 4,
            "screening_schema_version": media_selector.SCREENING_SCHEMA_VERSION,
        }
        if cache is not None:
            cache[stem] = {"file": str(dest), "meta": meta}
        return meta

    monkeypatch.setattr(media_selector, "ensure_asset", _fake_ensure)

    r1 = media_selector.resolve_all_assets(fetch_remote=True, write_manifest=False, workers=1)
    assert fetch_counts["alpha"] == 1
    fetch_counts.clear()

    t0 = time.perf_counter()
    r6 = media_selector.resolve_all_assets(fetch_remote=True, write_manifest=False, workers=6)
    elapsed_6 = time.perf_counter() - t0

    assert fetch_counts["alpha"] == 1, "Sibling stem must not be fetched twice in concurrent mode"
    assert [r["path"] for r in r1] == [r["path"] for r in r6] == list(discovered.keys())
    assert [r["source_url"] for r in r1] == [r["source_url"] for r in r6]
    assert [r["shots"] for r in r1] == [r["shots"] for r in r6]
    assert elapsed_6 < 0.18, f"Concurrent resolve_all_assets(workers=6) too slow: {elapsed_6:.3f}s"


# ---------------------------------------------------------------------------
# 4. Icon Direct Default-Style Probing & os.scandir Indexing
# ---------------------------------------------------------------------------

def test_icons_direct_probe_skips_full_index_and_scandir_is_fast(tmp_path, monkeypatch):
    from components import icons

    icons._build_pack_index.cache_clear()

    # Verify cold resolve_icon_path without style does NOT invoke _build_pack_index for bundled packs
    index_calls = []
    orig_build = icons._build_pack_index

    def _spy_build(root_str, pack):
        index_calls.append(pack)
        return orig_build(root_str, pack)

    monkeypatch.setattr(icons, "_build_pack_index", _spy_build)

    # Probe icons across bootstrap, fa_pro, material, and pack=None
    for name, pack in (
        ("bank", "bootstrap"),
        ("landmark", "fa_pro"),
        ("home", "material"),
        ("bank", None),
    ):
        t0 = time.perf_counter()
        p = icons.resolve_icon_path(name, pack=pack)
        dt_ms = (time.perf_counter() - t0) * 1000.0
        assert p.is_file()
        assert p.resolve().is_relative_to(icons.ICONS_ROOT.resolve())
        assert dt_ms < 5.0, f"Cold direct probe for ({name}, {pack}) took {dt_ms:.2f}ms"

    assert index_calls == [], f"Direct probe should not invoke _build_pack_index, got {index_calls}"

    # Verify fallback to _build_pack_index for custom non-default subdirectory
    fake_root = tmp_path / "icons"
    custom_svg = fake_root / "fa_pro" / "custom-subdir" / "my-special-icon.svg"
    custom_svg.parent.mkdir(parents=True)
    custom_svg.write_text('<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0"/></svg>', encoding="utf-8")

    found = icons.resolve_icon_path("my-special-icon", pack="fa_pro", icons_root=fake_root)
    assert found == custom_svg.resolve()
    assert "fa_pro" in index_calls

    # Verify escaping symlink in default style directory is strictly blocked
    outside = tmp_path / "outside.svg"
    outside.write_text('<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0"/></svg>', encoding="utf-8")
    (fake_root / "bootstrap").mkdir(parents=True)
    (fake_root / "bootstrap" / "evil_escape.svg").symlink_to(outside)
    with pytest.raises(ValueError, match="escapes"):
        icons.resolve_icon_path("evil_escape", pack="bootstrap", icons_root=fake_root)

    # Verify os.scandir full index_icons() on fa_pro completes rapidly (< 500ms even under load)
    monkeypatch.setattr(icons, "_build_pack_index", orig_build)
    orig_build.cache_clear()
    t0 = time.perf_counter()
    fa_idx = icons.index_icons(packs=("fa_pro",))["fa_pro"]
    fa_ms = (time.perf_counter() - t0) * 1000.0
    assert len(fa_idx) > 1000
    assert fa_ms < 500.0, f"os.scandir fa_pro indexing took {fa_ms:.1f}ms (expected < 500ms)"


# ---------------------------------------------------------------------------
# 5. 1D & Downscaled 4K Mask Blurs + Portrait Helpers Preserved
# ---------------------------------------------------------------------------

def test_1d_mask_blurs_exact_parity_and_no_full_4k_mask_blur(tmp_path, monkeypatch):
    from components import plates, realmedia

    # 1. Exact parity (max_px_diff == 0) between 1D blur + NEAREST resize vs 2D blur at 1920x1080
    w, h = 1920, 1080
    seam = 0.5
    # Split L-mask
    m_2d = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m_2d).rectangle([int(w * seam), 0, w, h], fill=255)
    ref_l = np.asarray(m_2d.filter(ImageFilter.GaussianBlur(46)), dtype=np.int16)

    m_1d = Image.new("L", (w, 1), 0)
    ImageDraw.Draw(m_1d).rectangle([int(w * seam), 0, w, 0], fill=255)
    opt_l = np.asarray(
        m_1d.filter(ImageFilter.GaussianBlur(46)).resize((w, h), Image.Resampling.NEAREST),
        dtype=np.int16,
    )
    assert int(np.max(np.abs(ref_l - opt_l))) == 0

    # Seam RGBA layer
    s_2d = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(s_2d).rectangle([int(w * seam) - 26, 0, int(w * seam) + 26, h], fill=(4, 0, 16, 120))
    ref_s = np.asarray(s_2d.filter(ImageFilter.GaussianBlur(30)), dtype=np.int16)

    s_1d = Image.new("RGBA", (w, 1), (0, 0, 0, 0))
    ImageDraw.Draw(s_1d).rectangle([int(w * seam) - 26, 0, int(w * seam) + 26, 0], fill=(4, 0, 16, 120))
    opt_s = np.asarray(
        s_1d.filter(ImageFilter.GaussianBlur(30)).resize((w, h), Image.Resampling.NEAREST),
        dtype=np.int16,
    )
    assert int(np.max(np.abs(ref_s - opt_s))) == 0

    # Bleed L-mask
    pw = int(w * 0.58)
    t_m = np.arange(pw, dtype=np.float32) / float(pw)
    a = np.clip(t_m / 0.36, 0.0, 1.0)
    mask_row = np.clip(255.0 * (a * a), 0, 255).astype(np.uint8)
    ref_b = np.asarray(
        Image.fromarray(mask_row[None, :], mode="L").resize((pw, h), Image.Resampling.NEAREST).filter(ImageFilter.GaussianBlur(24)),
        dtype=np.int16,
    )
    opt_b = np.asarray(
        Image.fromarray(mask_row[None, :], mode="L").filter(ImageFilter.GaussianBlur(24)).resize((pw, h), Image.Resampling.NEAREST),
        dtype=np.int16,
    )
    assert int(np.max(np.abs(ref_b - opt_b))) == 0

    # 2. composite_radial_glow visual parity (max_px_diff <= 2) vs full-res clean-color L-mask reference
    base = Image.new("RGB", (1920, 1080), (24, 16, 52))
    bbox = (500, 120, 1500, 960)
    color = (255, 168, 72)
    alpha = 80
    blur_r = 120

    ref_mask = Image.new("L", base.size, 0)
    ImageDraw.Draw(ref_mask).ellipse(list(bbox), fill=alpha)
    ref_mask = ref_mask.filter(ImageFilter.GaussianBlur(blur_r))
    ref_glow = Image.composite(Image.new("RGB", base.size, color), base, ref_mask)

    opt_glow = plates.composite_radial_glow(base, bbox, color, alpha=alpha, blur_radius=blur_r)
    max_diff = int(np.max(np.abs(np.asarray(ref_glow, dtype=np.int16) - np.asarray(opt_glow, dtype=np.int16))))
    assert max_diff <= 2, f"composite_radial_glow max pixel diff {max_diff} > 2"

    # Edge cases: alpha <= 0 returns copy, blur_radius == 0 skips blur
    assert plates.composite_radial_glow(base, bbox, color, alpha=0).size == base.size
    assert plates.composite_radial_glow(base, bbox, color, alpha=80, blur_radius=0).size == base.size

    # 3. Spy on GaussianBlur input sizes at 4K (3840x2160) — ZERO full-4K mask blurs allowed
    blur_input_sizes: list[tuple[int, int]] = []
    orig_filter = Image.Image.filter

    def _spy_filter(self, filt):
        if isinstance(filt, ImageFilter.GaussianBlur):
            blur_input_sizes.append(self.size)
        return orig_filter(self, filt)

    monkeypatch.setattr(Image.Image, "filter", _spy_filter)

    real_root = tmp_path / "real"
    ch_dir = real_root / "ch02_04"
    ch_dir.mkdir(parents=True)
    Image.new("RGB", (640, 360), (40, 60, 100)).save(ch_dir / "a.jpg")
    Image.new("RGB", (640, 360), (90, 50, 70)).save(ch_dir / "b.jpg")

    eng = plates.ChapterPlateEngine("ch02_04", real_root=real_root, fetch_remote=False)
    eng.render_bleed_to_cache("a.jpg")
    eng.render_split_to_cache("a.jpg", "b.jpg")
    eng.glow_at(Image.new("RGB", (3840, 2160), (18, 0, 43)), 1920, 1080, 400, (240, 180, 41))

    assert blur_input_sizes, "Expected GaussianBlur calls to be observed"
    full_4k_blurs = [sz for sz in blur_input_sizes if sz[0] >= 1920 and sz[1] >= 1080]
    assert full_4k_blurs == [], f"Unexpected full-4K mask blurs detected: {full_4k_blurs}"

    # 4. Portrait framing helpers remain exported and intact
    assert callable(realmedia.framed_portrait)
    assert callable(realmedia.framed_portrait_pair)
    assert callable(realmedia.enforce_uniform_portrait_dimensions)
