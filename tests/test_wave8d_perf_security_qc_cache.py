"""Wave 8D regression tests for performance, security, QC discovery, and deterministic caching.

Covers:
1. Unified test discovery (`qc_local.py`, `pyproject.toml`) + 5-key 100/100 `QUALITY_WEIGHTS`
   + `--audit-deliver` hooks (`validate_shorts_palette` and caption readability).
2. Deterministic SHA-256 content-only `_source_fingerprint()`, atomic writes, and disk-cache-first
   lazy plate building (`components/plates.py`).
3. `functools.lru_cache` on `arabic_text.resolve_kufi_font_path` & `load_kufi_pil_font`, plus
   AST enforcement of explicit `timeout=` on all subprocess calls in `arabic_text.py` and
   `components/layout.py`.
4. SSRF `ipaddress.is_global` (blocking CGNAT 100.64.0.0/10), single-resolution DNS pinning
   (anti-DNS-rebinding), strict `image/*` Content-Type validation before body read, 25 MiB
   streaming byte cap, and 3-tier aesthetic policy (`#12002B` never treated as an error).
5. SVG sanitization (`<script>`, `on*=`, external `href`/`xlink:href`, `<foreignObject>`) before
   headless Chromium rendering in `components/layout.py`.
"""
import ast
import io
import os
import socket
import sys
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


# ---------------------------------------------------------------------------
# 1. Unified Test Discovery, pyproject.toml, and --audit-deliver Hooks
# ---------------------------------------------------------------------------

def test_qc_local_dynamically_discovers_all_root_test_suites_and_uses_sys_executable(tmp_path):
    from pipeline import qc_local

    discovered = qc_local.discover_root_test_suites(REPO_ROOT)
    disk_suites = tuple(
        p.relative_to(REPO_ROOT).as_posix()
        for p in sorted((REPO_ROOT / "tests").glob("test_*.py"))
        if p.is_file()
    )
    assert discovered == disk_suites
    assert len(discovered) >= 28
    assert "tests/test_wave8d_perf_security_qc_cache.py" in discovered
    assert set(qc_local.ROOT_TEST_SUITES).issubset(set(discovered))
    assert set(qc_local.ALL_ROOT_TEST_SUITES) == set(discovered)

    # Preserve exact 5-key 100/100 QUALITY_WEIGHTS contract
    assert set(qc_local.QUALITY_WEIGHTS.keys()) == {
        "wcag_contrast",
        "retention_pacing",
        "root_pytest",
        "template_pytest",
        "core_and_smoke",
    }
    assert sum(qc_local.QUALITY_WEIGHTS.values()) == 100

    # Verify evaluate_quality_gate invokes sys.executable -m pytest with all discovered suites
    recorded_cmds = []

    def _fake_run(cmd, *, cwd=None, env=None, timeout=None):
        recorded_cmds.append((cmd, timeout))
        return SimpleNamespace(returncode=0)

    report = qc_local.evaluate_quality_gate(
        env=qc_local.build_qc_env(modified_only=True),
        repo_root=REPO_ROOT,
        run_fn=_fake_run,
    )
    assert report["score"] == 100
    assert report["passed"] is True
    assert len(recorded_cmds) == 2

    root_cmd, root_timeout = recorded_cmds[0]
    assert root_cmd[:4] == [sys.executable, "-m", "pytest", "-v"]
    assert root_timeout == qc_local.DEFAULT_PYTEST_TIMEOUT
    for suite in discovered:
        assert str(REPO_ROOT / suite) in root_cmd

    tpl_cmd, tpl_timeout = recorded_cmds[1]
    assert tpl_cmd[:4] == [sys.executable, "-m", "pytest", "-v"]
    assert str(REPO_ROOT / qc_local.TEMPLATE_TEST_SUITE) in tpl_cmd
    assert tpl_timeout == qc_local.DEFAULT_TEMPLATE_TIMEOUT


def test_pyproject_toml_discovers_root_and_template_without_shadowing():
    data = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    pytest_opts = data["tool"]["pytest"]["ini_options"]
    assert pytest_opts["testpaths"] == ["tests", "template/tests"]
    assert pytest_opts["pythonpath"] == ["."]
    assert not any(p.startswith("template") for p in pytest_opts["pythonpath"])


def test_audit_deliver_validates_shorts_palette_and_caption_readability(tmp_path, monkeypatch):
    from pipeline import qc_local
    import shorts.theme as shorts_theme

    # 1. Shorts palette check passes on current HEAD
    pal_ok = qc_local.check_shorts_palette()
    assert pal_ok["ok"] is True
    assert pal_ok["pairs_checked"] >= 10
    assert pal_ok["violations"] == []

    # 2. Shorts palette failure is caught when validate_shorts_palette raises
    monkeypatch.setattr(
        shorts_theme,
        "validate_shorts_palette",
        lambda: (_ for _ in ()).throw(ValueError("TEXT on BG: 2.10:1")),
    )
    pal_fail = qc_local.check_shorts_palette()
    assert pal_fail["ok"] is False
    assert any("2.10:1" in v for v in pal_fail["violations"])
    monkeypatch.undo()

    # 3. Live deliver/ captions pass readability audit
    live_cap = qc_local.check_captions_readability(REPO_ROOT / "deliver")
    assert live_cap["ok"] is True, live_cap["violations"]
    assert "captions_short.ar.vtt" in live_cap["files_checked"]
    assert "captions.ar.vtt" in live_cap["files_checked"]

    # 4. Bad captions (> 2 lines, > 42 chars/line, overlap, missing VTT header) are caught
    bad_deliver = tmp_path / "deliver"
    bad_deliver.mkdir()
    (bad_deliver / "captions_short.ar.vtt").write_text(
        "NOTVTT\n\n"
        "00:00:00.000 --> 00:00:03.000\n"
        "سطر أول طويل جداً يتجاوز الحد المسموح به وهو اثنان وأربعون حرفاً في السطر الواحد\n"
        "سطر ثاني\n"
        "سطر ثالث ممنوع\n\n"
        "00:00:02.500 --> 00:00:04.000\n"
        "متداخل\n",
        encoding="utf-8",
    )
    bad_cap = qc_local.check_captions_readability(bad_deliver)
    assert bad_cap["ok"] is False
    joined = "\n".join(bad_cap["violations"])
    assert "WEBVTT" in joined
    assert "3 lines > max 2" in joined
    assert "chars > max 42" in joined
    assert "overlaps previous cue" in joined


# ---------------------------------------------------------------------------
# 2. Deterministic 4K Plate Caching, Atomic Writes & Font Lookup Caching
# ---------------------------------------------------------------------------

def test_source_fingerprint_is_deterministic_content_sha256_ignoring_mtime(tmp_path):
    from components import plates

    asset = tmp_path / "plate_src.jpg"
    asset.write_bytes(b"original-4k-plate-bytes")
    fp1 = plates._source_fingerprint(asset)
    k1 = plates.cache_key("p_test", (3840, 2160), source_path=asset)

    # Touch mtime (simulating fresh git checkout / copy) -> fingerprint & cache key MUST NOT change
    os.utime(asset, (1700000000, 1700000000))
    fp2 = plates._source_fingerprint(asset)
    k2 = plates.cache_key("p_test", (3840, 2160), source_path=asset)
    assert fp1 == fp2
    assert len(fp1) == 2  # (size, sha256_hex) — no st_mtime_ns
    assert k1 == k2

    # Replace asset content with same byte length -> fingerprint & cache key MUST invalidate
    asset.write_bytes(b"replaced-4k-plate-bytes")
    fp3 = plates._source_fingerprint(asset)
    k3 = plates.cache_key("p_test", (3840, 2160), source_path=asset)
    assert fp3 != fp1
    assert k3 != k1


def test_plate_cache_hit_skips_lazy_decode_and_writes_atomically(tmp_path, monkeypatch):
    from components import plates

    cache_file = tmp_path / "cached_plate.jpg"
    calls = {"build": 0, "replace": 0}
    orig_replace = os.replace

    def _counting_replace(src, dst):
        calls["replace"] += 1
        return orig_replace(src, dst)

    monkeypatch.setattr(os, "replace", _counting_replace)

    def _builder():
        calls["build"] += 1
        return Image.new("RGB", (320, 180), (18, 0, 43))

    # Cold cache -> invokes builder once and writes atomically via os.replace
    mob1 = plates.build_plate_mob(_builder, cache_file)
    assert mob1 is not None
    assert cache_file.is_file()
    assert calls["build"] == 1
    assert calls["replace"] == 1

    # Warm cache -> checks disk cache BEFORE decoding/building (builder NOT called)
    mob2 = plates.build_plate_mob(_builder, cache_file)
    assert mob2 is not None
    assert calls["build"] == 1
    assert calls["replace"] == 1

    # No leftover .tmp files
    assert list(tmp_path.glob("*.tmp*")) == []


def test_arabic_text_lru_cache_and_explicit_subprocess_timeouts():
    from pipeline import arabic_text

    # Both font lookup helpers must be wrapped with functools.lru_cache
    assert hasattr(arabic_text.resolve_kufi_font_path, "cache_info")
    assert hasattr(arabic_text.load_kufi_pil_font, "cache_info")

    arabic_text.resolve_kufi_font_path.cache_clear()
    arabic_text.load_kufi_pil_font.cache_clear()

    p1 = arabic_text.resolve_kufi_font_path("Bold")
    p2 = arabic_text.resolve_kufi_font_path("Bold")
    assert p1 == p2
    assert arabic_text.resolve_kufi_font_path.cache_info().hits >= 1

    f1 = arabic_text.load_kufi_pil_font(48, weight="Bold")
    f2 = arabic_text.load_kufi_pil_font(48, weight="Bold")
    assert f1 is f2
    assert arabic_text.load_kufi_pil_font.cache_info().hits >= 1

    # AST audit: 100% of subprocess.run() calls in arabic_text.py and components/layout.py
    # must pass an explicit timeout= keyword argument.
    for rel in ("pipeline/arabic_text.py", "components/layout.py"):
        src_path = REPO_ROOT / rel
        tree = ast.parse(src_path.read_text(encoding="utf-8"), filename=str(src_path))
        sub_calls = 0
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "subprocess"
                and node.func.attr in ("run", "check_output", "check_call", "call")
            ):
                sub_calls += 1
                kw_names = {kw.arg for kw in node.keywords}
                assert "timeout" in kw_names, (
                    f"{rel}:{node.lineno} subprocess.{node.func.attr}() missing explicit timeout="
                )
        assert sub_calls >= 1


# ---------------------------------------------------------------------------
# 3. SSRF, DNS-Rebinding, Streaming Caps, Content-Type & 3-Tier Policy
# ---------------------------------------------------------------------------

def test_media_selector_ssrf_blocks_cgnat_and_non_global_ips():
    from pipeline import media_selector

    # CGNAT 100.64.0.0/10, private, loopback, link-local, multicast, reserved, IPv4-mapped
    blocked = (
        "100.64.0.1",
        "100.127.255.254",
        "::ffff:100.64.0.1",
        "127.0.0.1",
        "10.0.0.1",
        "172.16.0.1",
        "192.168.1.1",
        "169.254.169.254",
        "224.0.0.1",
        "0.0.0.0",
        "::1",
        "fc00::1",
        "fe80::1",
    )
    for ip in blocked:
        assert media_selector._is_ip_blocked(ip) is True, f"Expected {ip} to be blocked"

    # Public global IPs allowed
    for ip in ("93.184.216.34", "1.1.1.1", "2606:2800:220:1:248:1893:25c8:1946"):
        assert media_selector._is_ip_blocked(ip) is False, f"Expected {ip} to be allowed"


def test_media_selector_single_resolution_dns_pinning_prevents_rebinding(monkeypatch):
    import requests
    from pipeline import media_selector

    allowed = {"upload.wikimedia.org"}
    url = "https://upload.wikimedia.org/wikipedia/commons/a/ab/Test.jpg"
    public_info = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]
    evil_info = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("100.64.0.1", 443))]
    dns_calls = {"n": 0}

    def _rebinding_getaddrinfo(host, port, *args, **kwargs):
        dns_calls["n"] += 1
        # First lookup returns public IP; any second OS lookup would rebind to CGNAT!
        return public_info if dns_calls["n"] == 1 else evil_info

    monkeypatch.setattr(socket, "getaddrinfo", _rebinding_getaddrinfo)

    resolved_inside_fetch = []

    def _fake_requests_get(req_url, **kw):
        # Simulate urllib3 resolving hostname during requests.get()
        infos = socket.getaddrinfo("upload.wikimedia.org", 443, socket.AF_INET, socket.SOCK_STREAM)
        resolved_inside_fetch.extend(infos)
        return SimpleNamespace(status_code=200, headers={"Content-Type": "image/jpeg"}, content=b"")

    monkeypatch.setattr(requests, "get", _fake_requests_get)

    resp = media_selector._safe_http_get(url, allowed, resolve_dns=True)
    assert resp.status_code == 200
    # Underlying OS resolver was called ONLY ONCE; fetch saw the pinned public IP, NOT 100.64.0.1
    assert dns_calls["n"] == 1
    assert [info[4][0] for info in resolved_inside_fetch] == ["93.184.216.34"]


def test_media_selector_rejects_bad_content_type_and_enforces_streaming_cap(tmp_path, monkeypatch):
    import requests
    from pipeline import media_selector

    allowed = {"upload.wikimedia.org"}
    url = "https://upload.wikimedia.org/wikipedia/commons/a/ab/Test.jpg"
    assert media_selector.MAX_REMOTE_IMAGE_BYTES == 25 * 1024 * 1024

    # 1. Rejects non-image Content-Type BEFORE reading body
    body_read = {"called": False}

    class _HtmlResp:
        status_code = 200
        headers = {"Content-Type": "text/html; charset=utf-8"}

        def raise_for_status(self):
            return None

        def iter_content(self, chunk_size=65536):
            body_read["called"] = True
            yield b"<html>not an image</html>"

        def close(self):
            return None

    monkeypatch.setattr(requests, "get", lambda *a, **kw: _HtmlResp())
    with pytest.raises(ValueError, match="Content-Type"):
        media_selector.download_verified_image(url, tmp_path / "bad.jpg", allowed, resolve_dns=False)
    assert body_read["called"] is False

    # 2. Rejects image/svg+xml
    with pytest.raises(ValueError, match="Content-Type"):
        media_selector.validate_image_content_type("image/svg+xml")

    # 3. Rejects oversized Content-Length before streaming
    class _HugeHeaderResp:
        status_code = 200
        headers = {"Content-Type": "image/jpeg", "Content-Length": str(30 * 1024 * 1024)}

        def raise_for_status(self):
            return None

        def iter_content(self, chunk_size=65536):
            body_read["called"] = True
            yield b"x" * 1024

        def close(self):
            return None

    monkeypatch.setattr(requests, "get", lambda *a, **kw: _HugeHeaderResp())
    with pytest.raises(ValueError, match="max byte cap"):
        media_selector.download_verified_image(url, tmp_path / "huge.jpg", allowed, resolve_dns=False)
    assert body_read["called"] is False

    # 4. Rejects oversized chunked stream incrementally (no Content-Length header)
    chunks_yielded = {"n": 0}

    class _OversizedStreamResp:
        status_code = 200
        headers = {"Content-Type": "image/jpeg"}

        def raise_for_status(self):
            return None

        def iter_content(self, chunk_size=65536):
            for _ in range(100):
                chunks_yielded["n"] += 1
                yield b"\x00" * 1024

        def close(self):
            return None

    monkeypatch.setattr(requests, "get", lambda *a, **kw: _OversizedStreamResp())
    with pytest.raises(ValueError, match="max byte cap"):
        media_selector.download_verified_image(
            url, tmp_path / "stream_huge.jpg", allowed, resolve_dns=False, max_bytes=4096
        )
    # Stopped streaming right after crossing 4096 bytes (5 chunks), NOT reading all 100 chunks
    assert chunks_yielded["n"] <= 6

    # 5. Valid streaming image succeeds and preserves 3-tier aesthetic policy
    buf = io.BytesIO()
    Image.new("RGB", (640, 360), (20, 40, 80)).save(buf, format="JPEG", quality=90)
    raw_jpg = buf.getvalue()

    class _ValidStreamResp:
        status_code = 200
        headers = {"Content-Type": "image/jpeg", "Content-Length": str(len(raw_jpg))}

        def raise_for_status(self):
            return None

        def iter_content(self, chunk_size=65536):
            yield raw_jpg[:256]
            yield raw_jpg[256:]

        def close(self):
            return None

    monkeypatch.setattr(requests, "get", lambda *a, **kw: _ValidStreamResp())
    w, h = media_selector.download_verified_image(
        url, tmp_path / "ok.jpg", allowed, screen=False, resolve_dns=False
    )
    assert (w, h) == (640, 360)
    assert (tmp_path / "ok.jpg").is_file()

    # 3-tier aesthetic policy preserved (#12002B deep indigo is valid, never an error)
    assert media_selector.INDIGO_BG_HEX == "#12002B"
    for tier in ("real_photo", "ai_4k_plate", "indigo_backdrop", "deep_indigo"):
        assert media_selector.is_valid_background_source_type(tier) is True


# ---------------------------------------------------------------------------
# 4. SVG Sanitization in components/layout.py
# ---------------------------------------------------------------------------

def test_layout_sanitize_svg_markup_strips_dangerous_constructs_and_preserves_brand_svg():
    from components import layout

    malicious_svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        'onload="alert(1)" onclick=\'fetch("https://evil.test")\'>'
        '<defs><linearGradient id="g1"><stop offset="0%" stop-color="#8B5CF6"/></linearGradient></defs>'
        '<script>window.pwned = true;</script>'
        '<foreignObject width="100" height="100"><body xmlns="http://www.w3.org/1999/xhtml">bad</body></foreignObject>'
        '<image href="https://evil.example/tracker.png" xlink:href="http://169.254.169.254/meta" width="10" height="10"/>'
        '<use href="#g1" xlink:href="#g1"/>'
        '<path d="M0 0 L10 10" fill="url(#g1)" onmouseover="evil()"/>'
        '</svg>'
    )
    sanitized = layout.sanitize_svg_markup(malicious_svg)
    low = sanitized.lower()
    assert "<script" not in low
    assert "window.pwned" not in low
    assert "<foreignobject" not in low
    assert "onload=" not in low
    assert "onclick=" not in low
    assert "onmouseover=" not in low
    assert "evil.example" not in low
    assert "169.254.169.254" not in low
    # Internal fragment references & valid geometry preserved
    assert 'href="#g1"' in sanitized
    assert 'xlink:href="#g1"' in sanitized
    assert 'fill="url(#g1)"' in sanitized

    # Brand logo SVG remains intact after sanitization
    brand_raw = layout.LOGO_SVG.read_text(encoding="utf-8")
    brand_clean = layout.sanitize_svg_markup(brand_raw)
    assert "<svg" in brand_clean and "</svg>" in brand_clean
