"""Wave 8B Comprehensive Regression Suite:
1. Hardened media_selector.py (streaming byte caps, Content-Type allowlist,
   CGNAT/non-global IP blocking, single-resolution DNS pinning, tightened domain allowlist).
2. Deterministic content-hash 4K plate caching, cache-before-build ChapterPlateEngine,
   canonical atomic_save_image, vectorized bleed, and thin components/realmedia.py facade.
3. WCAG 2.2 SC 1.4.11 non-text contrast (>= 3.0:1) in realmedia.gauge_static &
   components.cards.paper_sheet + 3D bevel card support.
4. Realistic hardware smartphone render in realmedia.render_phone_plate (strictly
   Noto Kufi Arabic, headless-safe, clean alpha cutout shadow).

Run via: pytest -v tests/test_wave8b_media_plates_contrast.py
"""
from __future__ import annotations

import io
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _alpha_composite_hex(fg_hex: str, bg_hex: str, alpha: float) -> str:
    def _to_rgb(h: str):
        h = str(h).strip().lstrip("#")
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

    fr, fg, fb = _to_rgb(fg_hex)
    br, bg, bb = _to_rgb(bg_hex)
    a = max(0.0, min(1.0, float(alpha)))
    r = round(fr * a + br * (1.0 - a))
    g = round(fg * a + bg * (1.0 - a))
    b = round(fb * a + bb * (1.0 - a))
    return f"#{r:02X}{g:02X}{b:02X}"


def _mob_hex(color_obj) -> str:
    if hasattr(color_obj, "to_hex"):
        return str(color_obj.to_hex()).upper()
    return str(color_obj).upper()


def _make_clean_jpeg_bytes(w=1600, h=900) -> bytes:
    y = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    x = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    r = 20.0 + 30.0 * (1.0 - y) + 8.0 * np.sin(x * np.pi)
    g = 12.0 + 22.0 * (1.0 - y) + 0.0 * x
    b = 46.0 + 48.0 * (1.0 - y) + 8.0 * np.cos(x * np.pi * 0.5)
    img = Image.fromarray(np.clip(np.stack([r, g, b], axis=-1), 0, 255).astype(np.uint8), mode="RGB")
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# 1. media_selector.py Hardening: Streaming Caps, Content-Type, DNS Pinning & Allowlist
# ---------------------------------------------------------------------------

def test_media_selector_streaming_size_cap_aborts_mid_stream(tmp_path, monkeypatch):
    import requests
    from pipeline import media_selector

    assert media_selector.MAX_IMAGE_BYTES == 25 * 1024 * 1024
    allowed = {"upload.wikimedia.org"}
    monkeypatch.setattr(
        media_selector.socket,
        "getaddrinfo",
        lambda host, port, type=0: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("208.80.154.240", port))],
    )

    # Case A: Content-Length header exceeds cap -> rejected immediately before reading chunks
    class _HugeHeaderResp:
        def __init__(self):
            self.status_code = 200
            self.headers = {"Content-Type": "image/jpeg", "Content-Length": str(50 * 1024 * 1024)}
            self.closed = False
            self.iter_called = False

        def iter_content(self, chunk_size=65536):
            self.iter_called = True
            yield b"x" * chunk_size

        def close(self):
            self.closed = True

        def raise_for_status(self):
            return None

    hdr_resp = _HugeHeaderResp()
    monkeypatch.setattr(requests, "get", lambda url, **kw: hdr_resp)
    with pytest.raises(ValueError, match="Content-Length"):
        media_selector.download_verified_image(
            "https://upload.wikimedia.org/wikipedia/commons/huge.jpg",
            tmp_path / "huge.jpg",
            allowed,
        )
    assert hdr_resp.closed is True
    assert hdr_resp.iter_called is False

    # Case B: No Content-Length, stream exceeds max_bytes mid-stream -> aborts early and closes
    class _MidStreamExceedResp:
        def __init__(self):
            self.status_code = 200
            self.headers = {"Content-Type": "image/jpeg"}
            self.closed = False
            self.chunks_yielded = 0

        def iter_content(self, chunk_size=65536):
            for _ in range(100):
                self.chunks_yielded += 1
                yield b"A" * 4096

        def close(self):
            self.closed = True

        def raise_for_status(self):
            return None

    stream_resp = _MidStreamExceedResp()
    monkeypatch.setattr(requests, "get", lambda url, **kw: stream_resp)
    with pytest.raises(ValueError, match="mid-stream"):
        media_selector.download_verified_image(
            "https://upload.wikimedia.org/wikipedia/commons/endless.jpg",
            tmp_path / "endless.jpg",
            allowed,
            max_bytes=10_000,
        )
    assert stream_resp.closed is True
    assert stream_resp.chunks_yielded == 3  # 3 * 4096 = 12288 > 10000 -> aborted immediately!


@pytest.mark.parametrize(
    "bad_ct",
    [
        "text/html; charset=utf-8",
        "text/plain",
        "application/octet-stream",
        "application/javascript",
        "image/svg+xml",
        "application/x-executable",
        "",
        None,
    ],
)
def test_media_selector_strict_content_type_allowlist(tmp_path, monkeypatch, bad_ct):
    import requests
    from pipeline import media_selector

    allowed = {"upload.wikimedia.org"}
    monkeypatch.setattr(
        media_selector.socket,
        "getaddrinfo",
        lambda host, port, type=0: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("208.80.154.240", port))],
    )

    class _StreamingResp:
        def __init__(self, headers, payload):
            self.status_code = 200
            self.headers = headers
            self._payload = payload
            self.closed = False

        def iter_content(self, chunk_size=65536):
            yield self._payload

        def close(self):
            self.closed = True

        def raise_for_status(self):
            return None

    hdrs = {} if bad_ct is None else {"Content-Type": bad_ct}
    resp = _StreamingResp(hdrs, b"<html>not an image</html>")
    monkeypatch.setattr(requests, "get", lambda url, **kw: resp)

    with pytest.raises(ValueError, match="(Disallowed Content-Type|Missing Content-Type)"):
        media_selector.download_verified_image(
            "https://upload.wikimedia.org/wikipedia/commons/payload.jpg",
            tmp_path / "payload.jpg",
            allowed,
        )
    assert resp.closed is True

    # Valid image/jpeg with parameters succeeds
    jpeg_bytes = _make_clean_jpeg_bytes(1600, 900)
    ok_resp = _StreamingResp({"Content-Type": "image/jpeg; charset=binary"}, jpeg_bytes)
    monkeypatch.setattr(requests, "get", lambda url, **kw: ok_resp)
    w, h = media_selector.download_verified_image(
        "https://upload.wikimedia.org/wikipedia/commons/good.jpg",
        tmp_path / "good.jpg",
        allowed,
        min_width=1600,
        min_height=900,
    )
    assert (w, h) == (1600, 900)
    assert ok_resp.closed is True


@pytest.mark.parametrize(
    "blocked_ip",
    [
        "100.64.0.1",        # CGNAT start
        "100.100.200.5",     # CGNAT mid
        "100.127.255.254",   # CGNAT end
        "::ffff:100.64.0.1", # IPv4-mapped CGNAT
        "127.0.0.1",
        "10.0.0.1",
        "172.16.0.1",
        "192.168.1.1",
        "169.254.169.254",
        "224.0.0.1",
        "0.0.0.0",
        "240.0.0.1",
        "::1",
        "fe80::1",
        "fc00::1",
    ],
)
def test_media_selector_blocks_cgnat_and_non_global_ips(monkeypatch, blocked_ip):
    from pipeline import media_selector

    assert media_selector._is_ip_blocked(blocked_ip) is True
    assert media_selector._is_ip_blocked("93.184.216.34") is False

    # Even if a host returns one public IP AND one CGNAT/private IP, ALL must be global
    family = socket.AF_INET6 if ":" in blocked_ip else socket.AF_INET
    monkeypatch.setattr(
        media_selector.socket,
        "getaddrinfo",
        lambda host, port, type=0: [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port)),
            (family, socket.SOCK_STREAM, 6, "", (blocked_ip, port)),
        ],
    )
    with pytest.raises(ValueError, match="SSRF blocked"):
        media_selector.resolve_and_validate_url(
            "https://upload.wikimedia.org/wikipedia/commons/test.jpg",
            {"upload.wikimedia.org"},
            resolve_dns=True,
        )


def test_media_selector_dns_rebinding_single_resolution_and_pinned_connect(monkeypatch):
    """Eliminate DNS rebinding TOCTOU: resolve once and connect strictly to pinned IP."""
    import urllib3.util.connection as urllib3_conn
    from pipeline import media_selector

    dns_calls = []

    def _rebinding_dns(host, port, type=0):
        dns_calls.append((host, port))
        if len(dns_calls) == 1:
            return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("208.80.154.240", port))]
        # Second DNS call would rebind to loopback!
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", port))]

    monkeypatch.setattr(media_selector.socket, "getaddrinfo", _rebinding_dns)
    clean_url, pinned = media_selector.resolve_and_validate_url(
        "https://upload.wikimedia.org/wikipedia/commons/a.jpg",
        {"upload.wikimedia.org"},
        resolve_dns=True,
    )
    assert clean_url == "https://upload.wikimedia.org/wikipedia/commons/a.jpg"
    assert len(dns_calls) == 1
    assert pinned == [(socket.AF_INET, "208.80.154.240", 443)]

    connected_targets = []

    class _FakeSocket:
        def __init__(self, family, socktype):
            self.family = family
            self.socktype = socktype

        def setsockopt(self, *args):
            pass

        def settimeout(self, t):
            pass

        def connect(self, addr):
            connected_targets.append(addr)

        def close(self):
            pass

    monkeypatch.setattr(media_selector.socket, "socket", _FakeSocket)
    with media_selector._pinned_dns_connection("upload.wikimedia.org", 443, pinned):
        sock = urllib3_conn.create_connection(("upload.wikimedia.org", 443), timeout=5)
        assert isinstance(sock, _FakeSocket)

    # DNS was NEVER queried a second time, and socket connected directly to pinned public IP
    assert len(dns_calls) == 1
    assert connected_targets == [("208.80.154.240", 443)]


def test_media_selector_tightened_domain_allowlist_blocks_arbitrary_subdomains():
    from pipeline import media_selector

    allowed = media_selector.load_allowed_domains()
    # Exact allowlisted hosts pass
    assert media_selector.is_url_allowed("https://upload.wikimedia.org/wikipedia/commons/a.jpg", allowed) is True
    assert media_selector.is_url_allowed("https://archive.org/download/item/photo.jpg", allowed) is True
    assert media_selector.is_url_allowed("https://images.unsplash.com/photo-123.jpg", allowed) is True

    # Arbitrary subdomains of broad/user-uploaded hosts must be REJECTED
    disallowed_subdomains = [
        "https://evil-user.archive.org/payload.jpg",
        "https://ia800100.us.archive.org/payload.jpg",
        "https://user-uploads.unsplash.com/payload.jpg",
        "https://evil.pixabay.com/payload.jpg",
        "https://sub.upload.wikimedia.org/payload.jpg",
        "https://attacker.d1ldvf68ux039x.cloudfront.net/payload.jpg",
        "https://evil.openverse.org/payload.jpg",
    ]
    for url in disallowed_subdomains:
        assert media_selector.is_url_allowed(url, allowed) is False, f"Subdomain should be rejected: {url}"

    # Explicit wildcard opt-in works ONLY when explicitly configured
    assert media_selector.is_url_allowed(
        "https://cdn1.example.org/img.jpg",
        {"*.example.org"},
    ) is True
    assert media_selector.is_url_allowed(
        "https://example.org/img.jpg",
        {"*.example.org"},
    ) is False


# ---------------------------------------------------------------------------
# 2. Deterministic Content-Hash Caching, Cache-Before-Build & Atomic Writes
# ---------------------------------------------------------------------------

def test_content_hash_fingerprint_immune_to_mtime_and_invalidates_on_byte_change(tmp_path):
    from components import plates

    src = tmp_path / "source_photo.jpg"
    Image.new("RGB", (120, 80), (20, 40, 80)).save(src)

    fp1 = plates._source_fingerprint(src)
    k1 = plates.cache_key("p_test", (3840, 2160, 0.5), source_path=src)

    # Simulate fresh git checkout / mtime change without changing bytes
    os.utime(src, (1_700_000_000, 1_700_000_000))
    fp2 = plates._source_fingerprint(src)
    k2 = plates.cache_key("p_test", (3840, 2160, 0.5), source_path=src)
    assert fp1 == fp2, "mtime change must NOT alter content-based fingerprint"
    assert k1 == k2, "mtime change must NOT invalidate 4K plate cache key"

    # Replace file bytes -> cache key MUST change immediately
    Image.new("RGB", (120, 80), (210, 140, 30)).save(src)
    fp3 = plates._source_fingerprint(src)
    k3 = plates.cache_key("p_test", (3840, 2160, 0.5), source_path=src)
    assert fp3 != fp1
    assert k3 != k1


def test_chapter_plate_engine_cache_before_build_zero_wasted_work_and_invalidation(tmp_path, monkeypatch):
    from components import plates

    real_root = tmp_path / "real"
    ch_dir = real_root / "ch02_04"
    ch_dir.mkdir(parents=True)
    src = ch_dir / "hero.jpg"
    Image.new("RGB", (640, 360), (28, 16, 62)).save(src)

    # Instantiating ChapterPlateEngine must NOT create cache_dir on disk
    eng = plates.ChapterPlateEngine("ch02_04", cache_subdir="graded", real_root=real_root)
    assert not eng.cache_dir.exists(), "ChapterPlateEngine.__init__ must not call mkdir()"

    # Cold render builds 4K plate atomically
    out1 = eng.render_plate_to_cache("hero.jpg", blur=4)
    assert out1.is_file()
    with Image.open(out1) as im:
        assert im.size == (3840, 2160)

    # Warm render: spy on Image.open and GaussianBlur -> ZERO calls allowed!
    def _forbid_open(*_a, **_kw):
        raise AssertionError("Warm cache hit must NOT decode source image via Image.open()")

    def _forbid_blur(*_a, **_kw):
        raise AssertionError("Warm cache hit must NOT invoke GaussianBlur()")

    monkeypatch.setattr(plates.Image, "open", _forbid_open)
    monkeypatch.setattr(plates.ImageFilter, "GaussianBlur", _forbid_blur)
    out2 = eng.render_plate_to_cache("hero.jpg", blur=4)
    assert out2 == out1

    # Restore and replace source asset -> cache key changes, no stale render served
    monkeypatch.undo()
    Image.new("RGB", (640, 360), (190, 120, 40)).save(src)
    out3 = eng.render_plate_to_cache("hero.jpg", blur=4)
    assert out3 != out1
    assert out3.is_file()


def test_chapter_plate_engine_vectorized_bleed_speed_and_canonical_atomic_save(tmp_path):
    from pipeline import media_selector
    from pipeline import realmedia
    from components import cards, plates, realmedia as comp_realmedia

    # Canonical atomic_save_image imported (not duplicated) across all modules
    assert realmedia._atomic_save is plates.atomic_save_image
    assert media_selector._atomic_save_pil is plates.atomic_save_image
    assert cards.atomic_save_image is plates.atomic_save_image
    assert comp_realmedia.atomic_save_image is plates.atomic_save_image
    assert comp_realmedia.ChapterPlateEngine is plates.ChapterPlateEngine

    real_root = tmp_path / "real"
    ch_dir = real_root / "ch05_07"
    ch_dir.mkdir(parents=True)
    Image.new("RGB", (640, 360), (40, 20, 80)).save(ch_dir / "bleed_src.jpg")

    eng = plates.ChapterPlateEngine("ch05_07", real_root=real_root)
    t0 = time.perf_counter()
    out = eng.render_bleed_to_cache("bleed_src.jpg", side="right", frac=0.58)
    elapsed = time.perf_counter() - t0
    assert out.is_file()
    with Image.open(out) as im:
        assert im.size == (3840, 2160)
    assert elapsed < 3.5, f"Vectorized 4K bleed too slow: {elapsed:.2f}s"


# ---------------------------------------------------------------------------
# 3. WCAG 2.2 SC 1.4.11 Non-Text Contrast (>= 3.0:1) & 3D Bevel Cards
# ---------------------------------------------------------------------------

def test_realmedia_gauge_static_track_meets_wcag_sc_1_4_11():
    from pipeline import realmedia
    from pipeline.theme import C, WCAG_AA_LARGE, contrast_ratio

    # Hardcoded low-contrast #3A4666 must be completely gone from realmedia.py
    src = (REPO_ROOT / "pipeline" / "realmedia.py").read_text(encoding="utf-8")
    assert "#3A4666" not in src.upper()

    grp = realmedia.gauge_static((0, 0), 1.8, C.GOLD, C.GOLD_DEEP, C.GOLD_LIGHT)
    # parts = [face, inner_arc, track_arc, *ticks]
    track_arc = grp.submobjects[2]
    track_hex = _mob_hex(track_arc.get_stroke_color())
    track_opacity = float(track_arc.get_stroke_opacity())

    for bg_name, bg_hex in (("C.BG", C.BG), ("dial_face #150833", "#150833")):
        opaque_ratio = contrast_ratio(track_hex, bg_hex)
        eff_hex = _alpha_composite_hex(track_hex, bg_hex, track_opacity)
        eff_ratio = contrast_ratio(eff_hex, bg_hex)
        assert opaque_ratio >= WCAG_AA_LARGE, (
            f"gauge_static track {track_hex} on {bg_name}: {opaque_ratio:.2f}:1 < 3.0:1"
        )
        assert eff_ratio >= WCAG_AA_LARGE, (
            f"gauge_static track {track_hex}@{track_opacity:.2f} on {bg_name}: {eff_ratio:.2f}:1 < 3.0:1"
        )


def test_cards_paper_sheet_meets_wcag_sc_1_4_11_and_3d_cards_work():
    from components import cards
    from pipeline.theme import WCAG_AA_LARGE, contrast_ratio

    # Hardcoded low-contrast #C9A86A and #B9A888 must be gone from components/cards.py
    src = (REPO_ROOT / "components" / "cards.py").read_text(encoding="utf-8")
    assert "#C9A86A" not in src.upper()
    assert "#B9A888" not in src.upper()

    # Default paper_sheet on #F6E8C8
    ps = cards.paper_sheet()
    sheet_mob, ruled_mob = ps.submobjects[0], ps.submobjects[1]
    paper_hex = _mob_hex(sheet_mob.get_fill_color())
    stroke_hex = _mob_hex(sheet_mob.get_stroke_color())
    assert contrast_ratio(stroke_hex, paper_hex) >= WCAG_AA_LARGE

    assert len(ruled_mob.submobjects) == 7
    for ln in ruled_mob.submobjects:
        rule_hex = _mob_hex(ln.get_stroke_color())
        rule_op = float(ln.get_stroke_opacity())
        eff_rule = _alpha_composite_hex(rule_hex, paper_hex, rule_op)
        assert contrast_ratio(rule_hex, paper_hex) >= WCAG_AA_LARGE
        assert contrast_ratio(eff_rule, paper_hex) >= WCAG_AA_LARGE

    # Even if a caller passes legacy low-contrast colors, ensure_contrast safeguards them >= 3.0:1
    ps_legacy = cards.paper_sheet(stroke_color="#C9A86A", rule_color="#B9A888")
    assert contrast_ratio(_mob_hex(ps_legacy.submobjects[0].get_stroke_color()), paper_hex) >= WCAG_AA_LARGE
    assert contrast_ratio(_mob_hex(ps_legacy.submobjects[1].submobjects[0].get_stroke_color()), paper_hex) >= WCAG_AA_LARGE

    # 3D depth/bevel support preserves backward compatibility and adds real 3D depth
    c2d = cards.info_card("وزارة الاقتصاد الرقمي", subtitle="اختبار")
    assert c2d.width > 0 and c2d.height > 0
    c3d = cards.info_card("وزارة الاقتصاد الرقمي", subtitle="اختبار", depth_3d=True)
    assert c3d.depth >= 0.15, f"Expected 3D card depth >= 0.15, got {c3d.depth}"
    s3d = cards.stat_card("46.42%", "مؤشر النضج الرقمي", depth_3d=True)
    assert s3d.depth >= 0.15, f"Expected 3D stat_card depth >= 0.15, got {s3d.depth}"
    cmp3d = cards.compare_card("اليمين", "اليسار", depth_3d=True)
    assert cmp3d.depth >= 0.15


# ---------------------------------------------------------------------------
# 4. Realistic Hardware Smartphone Plate (realmedia.render_phone_plate)
# ---------------------------------------------------------------------------

def test_render_phone_plate_hardware_quality_headless_and_alpha_shadow(tmp_path, monkeypatch):
    from pipeline import realmedia

    monkeypatch.setattr(realmedia, "GRADED", tmp_path / "graded")
    out = realmedia.render_phone_plate(tilt=3)
    assert out.is_file()
    assert out.name.startswith("phone_hw_v2_")

    with Image.open(out) as im:
        assert im.mode == "RGBA"
        assert im.width >= 800 and im.height >= 1400
        arr = np.asarray(im, dtype=np.uint8)

    # Clean alpha cutout: corners fully transparent, soft feathered shadow present
    alpha = arr[:, :, 3]
    assert alpha[0, 0] == 0 and alpha[0, -1] == 0 and alpha[-1, 0] == 0 and alpha[-1, -1] == 0
    semi_transparent = int(((alpha > 5) & (alpha < 250)).sum())
    assert semi_transparent > 5_000, f"Expected soft feathered alpha shadow, got {semi_transparent} px"

    # Rich hardware + UI color diversity (not a flat synthetic rectangle)
    opaque_rgb = arr[alpha == 255][:, :3]
    assert opaque_rgb.shape[0] > 400_000
    assert float(opaque_rgb.std()) > 30.0

    # Strictly Noto Kufi Arabic & headless-safe without Manim
    probe = "\n".join([
        "import sys",
        "from pathlib import Path",
        "sys.modules['manim'] = None",
        f"sys.path.insert(0, {str(REPO_ROOT)!r})",
        "from pipeline import realmedia",
        f"realmedia.GRADED = Path({str(tmp_path / 'headless_graded')!r})",
        "p = realmedia.render_phone_plate(tilt=2)",
        "assert p.is_file()",
        "print('PHONE_HEADLESS_OK')",
    ])
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        capture_output=True, text=True, timeout=60, check=False,
    )
    assert proc.returncode == 0, f"Headless render_phone_plate failed:\n{proc.stderr}\n{proc.stdout}"
    assert "PHONE_HEADLESS_OK" in proc.stdout


# ---------------------------------------------------------------------------
# 5. Follow-Up Media Insights: Bare CLI --help, Truthful is_4k & Scoring,
#    and Active resolve_aesthetic_background / Multi-Domain Wiring
# ---------------------------------------------------------------------------

def test_media_selector_cli_help_exits_zero_without_optional_deps():
    # 1. Blocked numpy & PIL inside current interpreter
    probe = "\n".join([
        "import sys, runpy",
        "sys.modules['numpy'] = None",
        "sys.modules['PIL'] = None",
        "sys.modules['PIL.Image'] = None",
        "sys.modules['PIL.ImageDraw'] = None",
        "sys.modules['PIL.ImageFilter'] = None",
        "sys.argv = ['pipeline/media_selector.py', '--help']",
        f"sys.path.insert(0, {str(REPO_ROOT)!r})",
        f"runpy.run_path({str(REPO_ROOT / 'pipeline' / 'media_selector.py')!r}, run_name='__main__')",
    ])
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        capture_output=True, text=True, timeout=30, check=False,
    )
    assert proc.returncode == 0, f"--help failed without numpy/PIL:\n{proc.stderr}\n{proc.stdout}"
    assert "--resolve" in proc.stdout and "--write-manifest" in proc.stdout

    # 2. Direct `python3 media_selector.py --help` invocation
    cli_proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "pipeline" / "media_selector.py"), "--help"],
        capture_output=True, text=True, timeout=30, check=False,
    )
    assert cli_proc.returncode == 0, f"CLI --help failed:\n{cli_proc.stderr}\n{cli_proc.stdout}"
    assert "--offline" in cli_proc.stdout


def test_media_selector_truthful_is_4k_and_honest_procedural_scores(tmp_path, monkeypatch):
    import requests
    from pipeline import media_selector

    monkeypatch.setattr(media_selector, "REAL_DIR", tmp_path / "real")
    monkeypatch.setattr(media_selector, "MANIFEST_JSON", tmp_path / "media_manifest.json")
    monkeypatch.setattr(
        media_selector.socket,
        "getaddrinfo",
        lambda host, port, type=0: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))],
    )

    allowed = {"upload.wikimedia.org", "commons.wikimedia.org", "www.loc.gov", "tile.loc.gov"}

    # 1. LoC API without width/height must NOT fabricate 4K dimensions or is_4k=True
    class _LocJsonResp:
        status_code = 200
        headers = {"Content-Type": "application/json"}

        def raise_for_status(self):
            return None

        def json(self):
            return {
                "results": [
                    {
                        "title": "Baghdad bridge river night",
                        "description": ["Night bridge over river"],
                        "image_url": ["https://tile.loc.gov/storage-services/master/baghdad_bridge.jpg"],
                    }
                ]
            }

    monkeypatch.setattr(requests, "get", lambda url, **kw: _LocJsonResp())
    loc_cands = media_selector.fetch_loc_candidates("Baghdad night bridge", allowed)
    assert len(loc_cands) == 1
    assert loc_cands[0]["is_4k"] is False
    assert loc_cands[0]["dimensions_known"] is False
    assert loc_cands[0]["width"] < media_selector.NATIVE_4K_WIDTH

    # 2. Sub-4K remote photo (1920x1080) must have is_4k=False; native 4K (3840x2160) has is_4k=True
    hd_bytes = _make_clean_jpeg_bytes(1920, 1080)
    uhd_bytes = _make_clean_jpeg_bytes(3840, 2160)

    class _ImgResp:
        def __init__(self, payload):
            self.status_code = 200
            self.headers = {"Content-Type": "image/jpeg"}
            self._payload = payload

        def iter_content(self, chunk_size=65536):
            yield self._payload

        def close(self):
            return None

        def raise_for_status(self):
            return None

    hd_url = "https://upload.wikimedia.org/wikipedia/commons/hd_servers_corridor.jpg"
    uhd_url = "https://upload.wikimedia.org/wikipedia/commons/4k_servers_corridor.jpg"

    monkeypatch.setattr(media_selector, "fetch_openverse_candidates", lambda q, a, timeout=8: [])
    monkeypatch.setattr(media_selector, "fetch_loc_candidates", lambda q, a, timeout=8: [])
    monkeypatch.setattr(
        media_selector,
        "fetch_wikimedia_candidates",
        lambda q, a, timeout=8: [
            {
                "url": hd_url,
                "source_domain": "upload.wikimedia.org",
                "license": "CC0",
                "attribution": "Wiki Contributor",
                "title": "Data center server racks corridor blue lights",
                "description": "Modern data center server racks corridor",
                "categories": "",
                "width": 1920,
                "height": 1080,
                "is_4k": False,
            }
        ],
    )
    monkeypatch.setattr(requests, "get", lambda url, **kw: _ImgResp(hd_bytes))
    hd_meta = media_selector.ensure_asset(
        "ch02_04/servers_corridor.jpg", fetch_remote=True, allowed_domains=allowed,
    )
    assert hd_meta["width"] == 1920 and hd_meta["height"] == 1080
    assert hd_meta["is_4k"] is False

    monkeypatch.setattr(
        media_selector,
        "fetch_wikimedia_candidates",
        lambda q, a, timeout=8: [
            {
                "url": uhd_url,
                "source_domain": "upload.wikimedia.org",
                "license": "CC0",
                "attribution": "Wiki Contributor",
                "title": "Data center server racks corridor blue lights",
                "description": "Modern data center server racks corridor",
                "categories": "",
                "width": 3840,
                "height": 2160,
                "is_4k": True,
            }
        ],
    )
    monkeypatch.setattr(requests, "get", lambda url, **kw: _ImgResp(uhd_bytes))
    uhd_meta = media_selector.resolve_aesthetic_background(
        "ch02_04/servers_corridor.jpg",
        tmp_path / "uhd_servers.jpg",
        fetch_remote=True,
        allowed_domains=allowed,
    )
    assert uhd_meta["width"] == 3840 and uhd_meta["height"] == 2160
    assert uhd_meta["is_4k"] is True

    # 3. Procedural plates & indigo backdrop must NOT hardcode 0.90 above real photos
    proc_meta = media_selector.ensure_asset("paper.jpg", fetch_remote=False)
    ai_proc_meta = media_selector.generate_ai_4k_plate("paper.jpg", tmp_path / "proc2.jpg", provider=None)
    indigo_meta = media_selector.generate_indigo_backdrop_plate("paper.jpg", tmp_path / "indigo2.jpg")
    for m in (proc_meta, ai_proc_meta, indigo_meta):
        assert m["semantic_score"] != 0.90
        assert m["semantic_score"] < uhd_meta["semantic_score"]
        assert m["semantic_score"] <= 0.60


def test_manifest_resolution_wires_resolve_aesthetic_background_and_multidomain_fetchers(tmp_path, monkeypatch):
    from pipeline import media_selector

    monkeypatch.setattr(media_selector, "REAL_DIR", tmp_path / "real")
    monkeypatch.setattr(media_selector, "MANIFEST_JSON", tmp_path / "media_manifest.json")
    monkeypatch.setattr(
        media_selector.socket,
        "getaddrinfo",
        lambda host, port, type=0: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))],
    )

    resolver_calls = []
    multidomain_calls = []
    orig_resolver = media_selector.resolve_aesthetic_background
    orig_multi = media_selector.fetch_multidomain_4k_candidates

    def _spy_resolver(*args, **kwargs):
        resolver_calls.append(args[0] if args else kwargs.get("rel_path"))
        return orig_resolver(*args, **kwargs)

    def _spy_multi(*args, **kwargs):
        multidomain_calls.append(args[0] if args else kwargs.get("query"))
        return orig_multi(*args, **kwargs)

    monkeypatch.setattr(media_selector, "resolve_aesthetic_background", _spy_resolver)
    monkeypatch.setattr(media_selector, "fetch_multidomain_4k_candidates", _spy_multi)
    monkeypatch.setattr(media_selector, "fetch_wikimedia_candidates", lambda q, a, timeout=8: [])
    monkeypatch.setattr(media_selector, "fetch_openverse_candidates", lambda q, a, timeout=8: [])
    monkeypatch.setattr(media_selector, "fetch_loc_candidates", lambda q, a, timeout=8: [])
    monkeypatch.setattr(
        media_selector,
        "discover_referenced_assets",
        lambda: {"ch02_04/servers_corridor.jpg": ["S18"]},
    )

    # Disharmonious Tier 2 AI provider forces Tier 3 deep indigo (#12002B) non-error fallback
    records = media_selector.resolve_all_assets(
        fetch_remote=True,
        write_manifest=True,
        ai_provider=lambda *, width, height, **kw: Image.new("RGB", (width, height), (255, 255, 0)),
    )
    assert len(records) == 1
    assert "ch02_04/servers_corridor.jpg" in resolver_calls
    assert len(multidomain_calls) == 1

    rec = records[0]
    assert rec["source_type"] == "indigo_backdrop"
    assert rec["background_color"] == "#12002B"
    assert rec["aesthetic_tier"] == 3
    assert rec["is_error"] is False
    assert rec["is_4k"] is True
    assert media_selector.MANIFEST_JSON.is_file()

