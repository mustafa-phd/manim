"""Wave 19B verification suite: Media Selector SSRF Hardening, Cross-Host Redirect
Credential Stripping, Parallel NASA Candidate Fetching, and Persistent HTTP Keep-Alive
Worker Pool Reuse.

Covers:
1. SSRF protection on AI and media endpoints (HTTPS-only, literal IP & post-DNS private/
   loopback/link-local/metadata/IPv6 IP blocking, strict response byte caps).
2. Cross-host redirect `Authorization` / API-key / `Cookie` header stripping and redirect
   target SSRF re-validation in both `_safe_http_get` and `_safe_ai_http_request`.
3. Bounded parallel NASA collection/metadata fetching in `fetch_nasa_candidates`.
4. Reusable module-level persistent thread pool (`_get_provider_pool`) retaining
   `_THREAD_LOCAL_HTTP` keep-alive `requests.Session` objects across queries, plus clean
   `_shutdown_shared_pools()` teardown.
5. Zero stale `video/script-round36.txt` references in `pipeline/media_selector.py`.
"""
from __future__ import annotations

import base64
import io
import socket
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline import media_selector  # noqa: E402


# ---------------------------------------------------------------------------
# 1. SSRF Protection & Strict Response Byte Caps on AI & Media Endpoints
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
    [
        "127.0.0.1",
        "10.1.2.3",
        "172.16.4.5",
        "192.168.10.20",
        "169.254.169.254",
        "100.64.1.1",
        "::1",
        "fc00::1",
        "fe80::1",
        "::ffff:127.0.0.1",
    ],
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
        media_selector.validate_ai_endpoint_url(
            "https://ai-provider.example.com/v1/generate",
            resolve_dns=True,
        )


def test_openai_provider_blocks_ssrf_on_generated_image_url(monkeypatch):
    import requests

    media_selector.clear_dns_cache()
    monkeypatch.setenv("AI_IMAGE_PROVIDER", "openai")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key")
    monkeypatch.setenv("OPENAI_IMAGE_API_URL", "https://api.openai.com/v1/images/generations")

    def _fake_dns(host, port, type=0):
        if host == "api.openai.com":
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("104.18.7.192", port))]
        if host == "evil-internal.example.com":
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("169.254.169.254", port))]
        raise AssertionError(f"Unexpected DNS lookup: {host}")

    monkeypatch.setattr(media_selector.socket, "getaddrinfo", _fake_dns)

    def _fake_post(url, headers=None, json=None, timeout=30, **kw):
        return SimpleNamespace(
            status_code=200,
            headers={"Content-Type": "application/json"},
            content=b'{"data": [{"url": "https://evil-internal.example.com/meta"}]}',
            raise_for_status=lambda: None,
            json=lambda: {"data": [{"url": "https://evil-internal.example.com/meta"}]},
        )

    get_called = []
    monkeypatch.setattr(requests, "post", _fake_post)
    monkeypatch.setattr(requests, "get", lambda *a, **kw: get_called.append(a))

    provider = media_selector.resolve_env_ai_4k_provider()
    assert provider is not None
    with pytest.raises(ValueError, match="SSRF blocked"):
        provider(
            prompt="Baghdad night",
            rel_path="baghdad_night.jpg",
            dest_path=Path("/tmp/unused.jpg"),
            width=3840,
            height=2160,
            timeout=10,
        )
    assert get_called == [], "SSRF-blocked image URL must never issue an HTTP GET"


def test_safe_ai_http_request_enforces_strict_response_byte_cap(monkeypatch):
    import requests

    media_selector.clear_dns_cache()
    monkeypatch.setattr(
        media_selector.socket,
        "getaddrinfo",
        lambda host, port, type=0: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))],
    )

    # 1. Declared Content-Length exceeding cap aborts before streaming
    closed = {"cl": False, "stream": False}

    class _HugeCLResp:
        status_code = 200
        headers = {"Content-Type": "application/octet-stream", "Content-Length": "4096"}

        def close(self):
            closed["cl"] = True

    monkeypatch.setattr(requests, "get", lambda *a, **kw: _HugeCLResp())
    with pytest.raises(ValueError, match="exceeds max byte cap"):
        media_selector._safe_ai_http_request(
            "GET",
            "https://cdn.example.com/image.png",
            max_bytes=1024,
            timeout=5,
        )
    assert closed["cl"] is True

    # 2. Streaming response exceeding cap mid-stream aborts and closes response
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
        media_selector._safe_ai_http_request(
            "GET",
            "https://cdn.example.com/stream.png",
            max_bytes=1024,
            timeout=5,
        )
    assert closed["stream"] is True


# ---------------------------------------------------------------------------
# 2. Cross-Host Redirect Credential Stripping & SSRF Redirect Re-Validation
# ---------------------------------------------------------------------------

def test_safe_http_get_strips_auth_headers_on_cross_host_redirect_and_preserves_same_host(monkeypatch):
    import requests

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
            return SimpleNamespace(
                status_code=302,
                headers={"Location": "https://api.pexels.com/v2/search"},
                content=b"",
            )
        if url == "https://api.pexels.com/v2/search":
            return SimpleNamespace(
                status_code=302,
                headers={"Location": "https://images.pexels.com/photos/final.jpg"},
                content=b"",
            )
        return SimpleNamespace(
            status_code=200,
            headers={"Content-Type": "application/json"},
            content=b'{"ok": true}',
        )

    monkeypatch.setattr(requests, "get", _fake_get)

    resp = media_selector._safe_http_get(
        "https://api.pexels.com/v1/search",
        allowed,
        headers={
            "Authorization": "Bearer super-secret-pexels-key",
            "X-Api-Key": "secondary-secret",
            "Cookie": "session=abc",
            "User-Agent": media_selector.PIPELINE_USER_AGENT,
            "Accept": "application/json",
        },
        timeout=5,
    )
    assert resp.status_code == 200
    assert len(recorded_hops) == 3

    # Hop 1 (initial) and Hop 2 (same-host redirect) preserve Authorization
    assert recorded_hops[0][1]["Authorization"] == "Bearer super-secret-pexels-key"
    assert recorded_hops[1][1]["Authorization"] == "Bearer super-secret-pexels-key"

    # Hop 3 (cross-host redirect api.pexels.com -> images.pexels.com) MUST strip credentials
    hop3_headers = {k.lower(): v for k, v in recorded_hops[2][1].items()}
    assert "authorization" not in hop3_headers
    assert "x-api-key" not in hop3_headers
    assert "cookie" not in hop3_headers
    assert hop3_headers["user-agent"] == media_selector.PIPELINE_USER_AGENT
    assert hop3_headers["accept"] == "application/json"


def test_safe_ai_http_request_strips_auth_on_cross_host_redirect_and_blocks_ssrf_redirect(monkeypatch):
    import requests

    media_selector.clear_dns_cache()
    dns_map = {
        "ai-entry.example.com": "93.184.216.34",
        "cdn-target.example.com": "93.184.216.35",
        "metadata-evil.example.com": "169.254.169.254",
    }
    monkeypatch.setattr(
        media_selector.socket,
        "getaddrinfo",
        lambda host, port, type=0: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (dns_map[host], port))],
    )

    seen_calls: list[tuple[str, str, dict]] = []

    def _fake_post(url, headers=None, json=None, timeout=30, **kw):
        seen_calls.append(("POST", url, dict(headers or {})))
        return SimpleNamespace(
            status_code=302,
            headers={"Location": "https://cdn-target.example.com/result.json"},
            content=b"",
        )

    def _fake_get(url, headers=None, timeout=30, **kw):
        seen_calls.append(("GET", url, dict(headers or {})))
        return SimpleNamespace(
            status_code=200,
            headers={"Content-Type": "application/json"},
            content=b'{"ok": true}',
        )

    monkeypatch.setattr(requests, "post", _fake_post)
    monkeypatch.setattr(requests, "get", _fake_get)

    resp = media_selector._safe_ai_http_request(
        "POST",
        "https://ai-entry.example.com/v1/generate",
        headers={
            "Authorization": "Bearer ai-secret-token",
            "X-Api-Key": "ai-key-123",
            "User-Agent": media_selector.PIPELINE_USER_AGENT,
        },
        json_body={"prompt": "test"},
        timeout=5,
    )
    assert resp.status_code == 200
    assert len(seen_calls) == 2
    assert seen_calls[0][0] == "POST"
    assert seen_calls[0][2]["Authorization"] == "Bearer ai-secret-token"
    assert seen_calls[1][0] == "GET"
    hop2_low = {k.lower(): v for k, v in seen_calls[1][2].items()}
    assert "authorization" not in hop2_low
    assert "x-api-key" not in hop2_low
    assert hop2_low["user-agent"] == media_selector.PIPELINE_USER_AGENT

    # Redirect to metadata IP must be blocked before issuing second request
    monkeypatch.setattr(
        requests,
        "post",
        lambda url, **kw: SimpleNamespace(
            status_code=302,
            headers={"Location": "https://metadata-evil.example.com/latest/meta-data/"},
            content=b"",
        ),
    )
    evil_get_calls = []
    monkeypatch.setattr(requests, "get", lambda *a, **kw: evil_get_calls.append(a))

    with pytest.raises(ValueError, match="SSRF blocked"):
        media_selector._safe_ai_http_request(
            "POST",
            "https://ai-entry.example.com/v1/generate",
            headers={"Authorization": "Bearer ai-secret-token"},
            json_body={"prompt": "test"},
            timeout=5,
        )
    assert evil_get_calls == []


# ---------------------------------------------------------------------------
# 3. Parallel NASA Provider Fetching
# ---------------------------------------------------------------------------

def test_fetch_nasa_candidates_parallelizes_item_fetches_and_preserves_order(monkeypatch):
    allowed = media_selector.load_allowed_domains()
    n_items = 6
    delay_per_call = 0.06  # 12 sequential calls would take >= 0.72s; 4 workers take ~0.24s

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
                                "data": [
                                    {
                                        "nasa_id": f"nasa_item_{i}",
                                        "title": f"Earth Night Horizon {i}",
                                        "description": f"Orbital city lights view {i}",
                                        "keywords": ["Earth", "night", "orbit"],
                                    }
                                ],
                            }
                            for i in range(n_items)
                        ]
                    }
                },
            )

        with lock:
            in_flight += 1
            if in_flight > max_in_flight:
                max_in_flight = in_flight
        try:
            time.sleep(delay_per_call)
            if url.endswith("/collection.json"):
                item_id = url.split("/image/")[1].split("/")[0]
                return SimpleNamespace(
                    status_code=200,
                    json=lambda item_id=item_id: [
                        f"https://images-assets.nasa.gov/image/{item_id}/{item_id}~orig.jpg",
                        f"https://images-assets.nasa.gov/image/{item_id}/metadata.json",
                    ],
                )
            if url.endswith("/metadata.json"):
                return SimpleNamespace(
                    status_code=200,
                    json=lambda: {"File:ImageWidth": 4096, "File:ImageHeight": 2304},
                )
            raise AssertionError(f"Unexpected NASA URL: {url}")
        finally:
            with lock:
                in_flight -= 1

    monkeypatch.setattr(media_selector, "_safe_http_get", _fake_safe_get)

    t0 = time.perf_counter()
    cands = media_selector.fetch_nasa_candidates("Earth night lights", allowed, timeout=8)
    elapsed = time.perf_counter() - t0

    assert len(cands) == n_items
    # Exact deterministic item order preserved
    assert [c["title"] for c in cands] == [f"Earth Night Horizon {i}" for i in range(n_items)]
    assert all(c["is_4k"] is True and c["width"] == 4096 and c["height"] == 2304 for c in cands)
    # Parallel execution verified: bounded concurrency >= 2 and wall time well below serial 0.72s
    assert max_in_flight >= 2, f"Expected parallel NASA fetches, got max_in_flight={max_in_flight}"
    assert max_in_flight <= media_selector._NASA_ITEM_POOL_MAX_WORKERS
    assert elapsed < 0.55, f"NASA item fetches appear sequential: elapsed={elapsed:.3f}s"


# ---------------------------------------------------------------------------
# 4. Persistent Thread Pool & HTTP Keep-Alive Session Reuse
# ---------------------------------------------------------------------------

def test_multidomain_fetch_reuses_persistent_pool_and_thread_local_sessions(monkeypatch):
    allowed = media_selector.load_allowed_domains()
    # Ensure clean starting pool state
    media_selector._shutdown_shared_pools()

    pinned = [(socket.AF_INET, "208.80.154.224", 443)]
    query_thread_sessions: list[dict[int, int]] = []

    def _make_provider(tag: str):
        def _provider(query, allowed_domains, timeout=8):
            sess = media_selector._get_thread_pinned_session("commons.wikimedia.org", 443, pinned)
            tid = threading.get_ident()
            query_thread_sessions[-1][tid] = id(sess)
            return [
                {
                    "url": f"https://upload.wikimedia.org/wikipedia/commons/a/aa/{tag}_server_4k.jpg",
                    "source_domain": "upload.wikimedia.org",
                    "license": "CC BY-SA 4.0",
                    "attribution": f"Test {tag}",
                    "title": f"Modern data center server racks corridor {tag}",
                    "description": "Cloud computing server hall infrastructure",
                    "categories": "servers",
                    "width": 3840,
                    "height": 2160,
                    "is_4k": True,
                }
            ]
        return _provider

    monkeypatch.setattr(media_selector, "fetch_wikimedia_candidates", _make_provider("wm"))
    monkeypatch.setattr(media_selector, "fetch_openverse_candidates", _make_provider("ov"))
    monkeypatch.setattr(media_selector, "fetch_loc_candidates", lambda q, a, timeout=8: [])
    monkeypatch.setattr(media_selector, "fetch_nasa_candidates", lambda q, a, timeout=8: [])

    pool_before = media_selector._get_provider_pool()
    seen_session_by_tid: dict[int, int] = {}
    reused_session_hits = 0

    for _ in range(6):
        query_thread_sessions.append({})
        res = media_selector.fetch_multidomain_4k_candidates(
            "data center server racks corridor",
            allowed,
            motif="servers",
        )
        assert len(res) >= 2
        assert media_selector._get_provider_pool() is pool_before, "Provider pool must be reused across queries"
        for tid, sess_id in query_thread_sessions[-1].items():
            if tid in seen_session_by_tid:
                assert seen_session_by_tid[tid] == sess_id, (
                    "Worker thread must retain its _THREAD_LOCAL_HTTP keep-alive session across queries"
                )
                reused_session_hits += 1
            else:
                seen_session_by_tid[tid] = sess_id

    # Bounded persistent worker pool: total distinct worker threads <= max_workers and sessions reused
    assert len(seen_session_by_tid) <= media_selector._PROVIDER_POOL_MAX_WORKERS
    assert reused_session_hits >= 2, (
        f"Expected persistent worker threads to reuse keep-alive sessions across queries, "
        f"got reused_session_hits={reused_session_hits}, tids={len(seen_session_by_tid)}"
    )

    # Clean shutdown tears down the pool and allows lazy recreation
    media_selector._shutdown_shared_pools()
    pool_recreated = media_selector._get_provider_pool()
    assert pool_recreated is not pool_before


# ---------------------------------------------------------------------------
# 5. Stale Legacy Script References Removed
# ---------------------------------------------------------------------------

def test_media_selector_has_no_stale_legacy_script_references():
    src = (REPO_ROOT / "pipeline" / "media_selector.py").read_text(encoding="utf-8")
    assert "video/script-round36.txt" not in src
    assert "videos/iraq-digital-govt/script-round36.txt" in src


def test_http_ai_provider_end_to_end_with_bounded_base64_and_public_dns(tmp_path, monkeypatch):
    import requests

    media_selector.clear_dns_cache()
    monkeypatch.setenv("AI_IMAGE_PROVIDER", "http")
    monkeypatch.setenv("AI_4K_PLATE_API_URL", "https://ai.public.example.com/v1/generate")
    monkeypatch.setenv("AI_4K_PLATE_API_KEY", "test-ai-token")

    monkeypatch.setattr(
        media_selector.socket,
        "getaddrinfo",
        lambda host, port, type=0: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))],
    )

    buf = io.BytesIO()
    Image.new("RGB", (320, 180), (18, 0, 43)).save(buf, format="PNG")
    b64_png = base64.b64encode(buf.getvalue()).decode("ascii")

    monkeypatch.setattr(
        requests,
        "post",
        lambda url, headers=None, json=None, timeout=30, **kw: SimpleNamespace(
            status_code=200,
            headers={"Content-Type": "application/json"},
            content=b"",
            raise_for_status=lambda: None,
            json=lambda: {"image_b64": b64_png},
        ),
    )

    out_path = tmp_path / "ai_plate.jpg"
    meta = media_selector.generate_ai_4k_plate("paper.jpg", out_path)
    assert out_path.is_file()
    assert meta["source_type"] == "ai_4k_plate"
    assert meta["provider_used"] is True
    assert meta["fallback_errors"] == []
