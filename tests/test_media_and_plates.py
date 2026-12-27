"""Tests for the Vision/OCR watermark screening gate and atomic 4K plate engine.

Run locally via: pytest -v tests/test_media_and_plates.py
"""
import hashlib
import io
import json
import os
import sys
import time
import types
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFilter

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


# ---------------------------------------------------------------------------
# Helpers for synthetic clean / watermarked / corner-logo test images
# ---------------------------------------------------------------------------

def _make_clean_cinematic_photo(w=960, h=540):
    """Smooth dusk sky gradient + soft distant horizon silhouette (no logos/watermarks)."""
    y = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None]
    x = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    r = 22.0 + 36.0 * (1.0 - y) + 12.0 * np.sin(x * np.pi)
    g = 14.0 + 28.0 * (1.0 - y) + 8.0 * np.cos(y * np.pi) + 0.0 * x
    b = 48.0 + 54.0 * (1.0 - y) + 10.0 * np.sin((x + y) * np.pi * 0.5)
    rgb = np.stack([r, g, b], axis=-1)
    # Soft rolling terrain in lower third
    horizon = (0.68 * h + 18.0 * np.sin(np.linspace(0, 4.0 * np.pi, w))).astype(np.int32)
    yy = np.arange(h)[:, None]
    mask = yy > horizon[None, :]
    rgb[mask] = np.array([16.0, 12.0, 34.0], dtype=np.float32)
    img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), mode="RGB")
    return img.filter(ImageFilter.GaussianBlur(radius=1.5))


def _add_corner_logo(img, corner="top_right"):
    """Stamp a high-contrast TV bug / corporate badge in the specified corner."""
    out = img.copy()
    d = ImageDraw.Draw(out)
    w, h = out.size
    bw, bh = 110, 42
    margin = 16
    if corner == "top_right":
        x0, y0 = w - bw - margin, margin
    elif corner == "top_left":
        x0, y0 = margin, margin
    elif corner == "bottom_right":
        x0, y0 = w - bw - margin, h - bh - margin
    else:
        x0, y0 = margin, h - bh - margin
    # Bright opaque red/white TV bug box with crisp internal letter-like strokes
    d.rectangle([x0, y0, x0 + bw, y0 + bh], fill=(235, 32, 42), outline=(255, 255, 255), width=3)
    for ix in range(x0 + 12, x0 + bw - 10, 14):
        d.line([(ix, y0 + 9), (ix, y0 + bh - 9)], fill=(255, 255, 255), width=3)
        d.line([(ix, y0 + 9), (ix + 7, y0 + bh // 2)], fill=(255, 255, 255), width=2)
    return out


def _add_diagonal_watermark(img):
    """Overlay a semi-transparent repeating diagonal crosshatch + tiled mark."""
    base = img.convert("RGBA")
    w, h = base.size
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    step = 64
    for offset in range(-h, w + h, step):
        d.line([(offset, 0), (offset + h, h)], fill=(255, 255, 255, 95), width=2)
        d.line([(offset, h), (offset + h, 0)], fill=(255, 255, 255, 75), width=2)
    for gy in range(40, h, 96):
        for gx in range(40, w, 128):
            d.ellipse([gx - 12, gy - 12, gx + 12, gy + 12], outline=(255, 255, 255, 110), width=2)
    return Image.alpha_composite(base, ov).convert("RGB")


def _reference_scrim_image(img, side, strength, frac):
    """Exact reference per-pixel quadratic scrim matching original implementation."""
    from components.plates import SCRIM_RGB
    w, h = img.size
    if side in ("left", "right"):
        grad = Image.new("L", (w, 1), 0)
        for x in range(w):
            t = x / w
            a = max(0.0, (frac - t) / frac) if side == "left" else max(0.0, (t - (1 - frac)) / frac)
            grad.putpixel((x, 0), int(255 * strength * a * a))
        grad = grad.resize((w, h))
    else:
        grad = Image.new("L", (1, h), 0)
        for y in range(h):
            t = y / h
            a = max(0.0, (t - (1 - frac)) / frac) if side == "bottom" else max(0.0, (frac - t) / frac)
            grad.putpixel((0, y), int(255 * strength * a * a))
        grad = grad.resize((w, h))
    return Image.composite(Image.new("RGB", (w, h), SCRIM_RGB), img, grad)


# ---------------------------------------------------------------------------
# 1. Vision/OCR Watermark & Corner-Logo Screening Gate
# ---------------------------------------------------------------------------

def test_screening_accepts_clean_photo_and_procedural_plates(tmp_path):
    from pipeline import media_selector

    clean_img = _make_clean_cinematic_photo()
    verdict = media_selector.screen_image_for_watermarks_and_logos(clean_img)
    assert verdict["passed"] is True, f"Clean photo falsely rejected: {verdict}"
    assert verdict["score"] >= 0.8
    assert verdict["flags"] == []

    # Procedural plates across diverse motifs must all pass screening
    for rel in ("baghdad_night.jpg", "ziggurat.jpg", "servers_corridor.jpg", "documents.jpg", "oil.jpg"):
        out = tmp_path / rel
        media_selector.generate_cinematic_plate(rel, out, width=960, height=540)
        v = media_selector.screen_image_for_watermarks_and_logos(out)
        assert v["passed"] is True, f"Procedural plate {rel} falsely rejected: {v}"
        assert v["flags"] == []


@pytest.mark.parametrize("corner", ["top_left", "top_right", "bottom_left", "bottom_right"])
def test_screening_rejects_corner_logo_badges(corner):
    from pipeline import media_selector

    bad_img = _add_corner_logo(_make_clean_cinematic_photo(), corner=corner)
    verdict = media_selector.screen_image_for_watermarks_and_logos(bad_img)
    assert verdict["passed"] is False, f"Corner logo ({corner}) was not rejected: {verdict}"
    assert verdict["score"] < 0.60
    assert any(f.startswith("corner_logo:") for f in verdict["flags"]), f"Missing corner_logo flag: {verdict}"


def test_screening_rejects_diagonal_and_tiled_watermarks():
    from pipeline import media_selector

    wm_img = _add_diagonal_watermark(_make_clean_cinematic_photo())
    verdict = media_selector.screen_image_for_watermarks_and_logos(wm_img)
    assert verdict["passed"] is False, f"Diagonal/tiled watermark was not rejected: {verdict}"
    assert verdict["score"] < 0.60
    assert any(
        f in ("tiled_watermark_fft", "diagonal_watermark_pattern") for f in verdict["flags"]
    ), f"Expected diagonal/tiled watermark flag, got: {verdict}"


def test_screening_ocr_hook_rejects_stock_strings_and_falls_back_gracefully(monkeypatch):
    from pipeline import media_selector

    clean_img = _make_clean_cinematic_photo()

    # 1. Mock pytesseract returning a stock agency watermark string
    fake_pytess = types.SimpleNamespace(
        image_to_string=lambda crop, config="": "Preview Shutterstock Adobe Stock",
    )
    monkeypatch.setitem(sys.modules, "pytesseract", fake_pytess)
    verdict = media_selector.screen_image_for_watermarks_and_logos(clean_img)
    assert verdict["passed"] is False
    assert verdict["ocr_used"] is True
    assert any("shutterstock" in f for f in verdict["flags"])

    # 2. Graceful fallback when neither pytesseract nor tesseract binary is available
    monkeypatch.setitem(sys.modules, "pytesseract", None)
    monkeypatch.setattr(media_selector.shutil, "which", lambda _cmd: None)
    verdict_no_ocr = media_selector.screen_image_for_watermarks_and_logos(clean_img)
    assert verdict_no_ocr["ocr_used"] is False
    assert verdict_no_ocr["passed"] is True


def test_candidate_selection_rejects_watermarked_remote_and_falls_back(tmp_path, monkeypatch):
    from pipeline import media_selector

    monkeypatch.setattr(media_selector, "REAL_DIR", tmp_path / "real")
    monkeypatch.setattr(media_selector, "MANIFEST_JSON", tmp_path / "media_manifest.json")

    bad_bytes = io.BytesIO()
    _add_diagonal_watermark(_make_clean_cinematic_photo()).save(bad_bytes, format="JPEG", quality=92)
    clean_bytes = io.BytesIO()
    _make_clean_cinematic_photo().save(clean_bytes, format="JPEG", quality=92)

    bad_url = "https://upload.wikimedia.org/wikipedia/commons/bad_watermarked.jpg"
    clean_url = "https://upload.wikimedia.org/wikipedia/commons/clean_plate.jpg"

    class _FakeResp:
        def __init__(self, content):
            self.content = content
            self.status_code = 200

        def raise_for_status(self):
            return None

    import requests
    monkeypatch.setattr(
        requests,
        "get",
        lambda url, **_kw: _FakeResp(bad_bytes.getvalue() if "bad_" in url else clean_bytes.getvalue()),
    )

    # Case A: Candidate #1 is watermarked, Candidate #2 is clean -> accepts Candidate #2
    monkeypatch.setattr(
        media_selector,
        "fetch_wikimedia_candidates",
        lambda _q, _allowed, timeout=8: [
            {"url": bad_url, "source_domain": "upload.wikimedia.org", "license": "CC-BY", "attribution": "Bad", "width": 960, "height": 540},
            {"url": clean_url, "source_domain": "upload.wikimedia.org", "license": "CC0", "attribution": "Clean", "width": 960, "height": 540},
        ],
    )
    allowed = {"upload.wikimedia.org", "commons.wikimedia.org"}
    meta_clean = media_selector.ensure_asset("test_clean_pick.jpg", fetch_remote=True, allowed_domains=allowed)
    assert meta_clean["source_type"] == "remote"
    assert meta_clean["source_url"] == clean_url
    assert meta_clean["screening_passed"] is True
    assert meta_clean["screening_score"] >= 0.8
    assert meta_clean["screening_flags"] == []

    # Case B: All remote candidates fail screening -> falls back to deep-indigo #12002B procedural plate
    monkeypatch.setattr(
        media_selector,
        "fetch_wikimedia_candidates",
        lambda _q, _allowed, timeout=8: [
            {"url": bad_url, "source_domain": "upload.wikimedia.org", "license": "CC-BY", "attribution": "Bad", "width": 960, "height": 540},
        ],
    )
    meta_fallback = media_selector.ensure_asset("test_fallback_pick.jpg", fetch_remote=True, allowed_domains=allowed)
    assert meta_fallback["source_type"] == "procedural-cinematic"
    assert "#12002B" in meta_fallback["license"]
    assert meta_fallback["screening_passed"] is True
    assert meta_fallback["screening_score"] == 1.0
    assert meta_fallback["screening_flags"] == []

    # Case C: resolve_all_assets writes screening_passed, screening_score, screening_flags to manifest JSON
    monkeypatch.setattr(
        media_selector,
        "discover_referenced_assets",
        lambda: {"test_clean_pick.jpg": ["S01"], "test_fallback_pick.jpg": ["S02"]},
    )
    records = media_selector.resolve_all_assets(fetch_remote=False, write_manifest=True)
    assert len(records) == 2
    manifest_data = json.loads(media_selector.MANIFEST_JSON.read_text(encoding="utf-8"))
    assert len(manifest_data) == 2
    for entry in manifest_data:
        assert "screening_passed" in entry and entry["screening_passed"] is True
        assert "screening_score" in entry and isinstance(entry["screening_score"], float)
        assert "screening_flags" in entry and isinstance(entry["screening_flags"], list)


# ---------------------------------------------------------------------------
# 2. Path-Traversal Validation in media_selector.py
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "bad_path",
    [
        "../evil.jpg",
        "../../etc/passwd",
        "ch02_04/../../escape.jpg",
        "ch02_04/../sneaky.jpg",
        "/etc/passwd",
        "/tmp/absolute.jpg",
        "\\windows\\escape.jpg",
        "C:\\evil\\file.jpg",
        "valid.jpg\x00.png",
        "",
    ],
)
def test_path_traversal_rejected(bad_path):
    from pipeline import media_selector

    with pytest.raises(ValueError):
        media_selector.validate_asset_rel_path(bad_path)
    with pytest.raises(ValueError):
        media_selector.ensure_asset(bad_path, fetch_remote=False)


def test_valid_relative_paths_accepted():
    from pipeline import media_selector

    norm, dest = media_selector.validate_asset_rel_path("ch02_04/oil.jpg")
    assert norm == "ch02_04/oil.jpg"
    assert dest == (media_selector.REAL_DIR / "ch02_04" / "oil.jpg").resolve()


# ---------------------------------------------------------------------------
# 3. SHA-256 Cache Key Determinism & Source-Change Invalidation
# ---------------------------------------------------------------------------

def test_sha256_cache_key_determinism_and_source_invalidation(tmp_path):
    from components import plates

    params = ("bg", 3840, 2160, 0.5, 0.34)
    k1 = plates.cache_key("plate", params)
    k2 = plates.cache_key("plate", params)
    assert k1 == k2
    assert k1.startswith("plate_")
    # Default length is 16 hex chars from SHA-256 (NOT MD5)
    expected_sha256 = hashlib.sha256(repr(params).encode("utf-8")).hexdigest()[:16]
    assert k1 == f"plate_{expected_sha256}"
    assert plates.cache_key("plate", params, length=12) == f"plate_{expected_sha256[:12]}"

    # Source file content change invalidates cache key even at same path
    src = tmp_path / "photo.jpg"
    Image.new("RGB", (64, 64), (10, 20, 30)).save(src)
    key_v1 = plates.cache_key("plate", params, source_path=src)
    Image.new("RGB", (64, 64), (200, 180, 160)).save(src)
    key_v2 = plates.cache_key("plate", params, source_path=src)
    assert key_v1 != key_v2

    # Resolution change invalidates cache key
    key_4k = plates.cache_key("plate", (3840, 2160, 0.5), source_path=src)
    key_hd = plates.cache_key("plate", (1920, 1080, 0.5), source_path=src)
    assert key_4k != key_hd


# ---------------------------------------------------------------------------
# 4. Native 4K Defaults & Atomic Temp-File + os.replace() Writes
# ---------------------------------------------------------------------------

def test_native_4k_defaults_and_explicit_override():
    from components import plates

    assert (plates.DEFAULT_W, plates.DEFAULT_H) == (3840, 2160)
    src = Image.new("RGB", (640, 360), (20, 10, 50))
    cropped = plates.cover_crop(src, 1280, 720)
    assert cropped.size == (1280, 720)


def test_atomic_writes_in_build_plate_mob_make_photo_card_and_realmedia(tmp_path, monkeypatch):
    from pipeline import realmedia
    from components import plates

    replace_calls = []
    real_replace = os.replace

    def _spy_replace(src, dst):
        src_p, dst_p = Path(src), Path(dst)
        assert src_p.parent == dst_p.parent, "Temp file must be sibling in same directory"
        assert src_p.name != dst_p.name
        assert src_p.exists() and src_p.stat().st_size > 0
        replace_calls.append((src_p, dst_p))
        return real_replace(src, dst)

    monkeypatch.setattr(os, "replace", _spy_replace)

    img = Image.new("RGB", (320, 180), (30, 12, 68))

    # 1. build_plate_mob
    plate_out = tmp_path / "plate_atomic.jpg"
    mob = plates.build_plate_mob(img, plate_out)
    assert plate_out.exists()
    assert mob is not None
    assert any(dst == plate_out for _, dst in replace_calls)

    # 2. make_photo_card
    card_out = tmp_path / "card_atomic.jpg"
    grp = plates.make_photo_card(img, card_out, width=4.0, height=2.5)
    assert card_out.exists()
    assert len(grp.submobjects) == 3
    assert any(dst == card_out for _, dst in replace_calls)

    # 3. realmedia.gauge_face_disc (atomic + SHA-256 key)
    real_dir = tmp_path / "real"
    graded_dir = real_dir / "graded"
    graded_dir.mkdir(parents=True)
    src_city = real_dir / "city_test.jpg"
    img.save(src_city)
    monkeypatch.setattr(realmedia, "REAL", real_dir)
    monkeypatch.setattr(realmedia, "GRADED", graded_dir)
    disc_mob = realmedia.gauge_face_disc("city_test.jpg", 2.0, "#F0B429")
    assert disc_mob is not None
    assert any(dst.parent == graded_dir and dst.name.startswith("gdisc2_") for _, dst in replace_calls)

    # Zero leftover .tmp files
    leftovers = list(tmp_path.rglob("*.tmp*"))
    assert leftovers == [], f"Leftover temp files found: {leftovers}"


# ---------------------------------------------------------------------------
# 5. Vectorized 4K scrim_image Accuracy & Speed
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("side", ["left", "right", "top", "bottom"])
def test_vectorized_scrim_image_matches_reference(side):
    from components import plates

    rng = np.random.default_rng(42)
    arr = rng.integers(20, 230, size=(180, 320, 3), dtype=np.uint8)
    src = Image.fromarray(arr, mode="RGB")

    got = np.asarray(plates.scrim_image(src, side, 0.78, 0.45), dtype=np.int16)
    ref = np.asarray(_reference_scrim_image(src, side, 0.78, 0.45), dtype=np.int16)
    max_diff = int(np.abs(got - ref).max())
    assert max_diff <= 1, f"Vectorized scrim_image drifted on side={side}: max_diff={max_diff}"


def test_vectorized_4k_scrim_image_speed():
    from components import plates

    img_4k = Image.new("RGB", (3840, 2160), (80, 60, 120))
    t0 = time.perf_counter()
    out = plates.scrim_image(img_4k, "bottom", 0.85, 0.45)
    elapsed = time.perf_counter() - t0
    assert out.size == (3840, 2160)
    assert elapsed < 1.5, f"4K vectorized scrim_image too slow: {elapsed:.3f}s"


# ---------------------------------------------------------------------------
# 6. IMAGE-SOURCES.md Prohibition Guard
# ---------------------------------------------------------------------------

def test_image_sources_md_does_not_exist():
    from pipeline import media_selector

    assert not (REPO_ROOT / "IMAGE-SOURCES.md").exists(), "IMAGE-SOURCES.md must NOT exist"
    assert not hasattr(media_selector, "IMAGE_SOURCES_MD")
    src_text = (REPO_ROOT / "pipeline" / "media_selector.py").read_text(encoding="utf-8")
    assert "IMAGE-SOURCES.md" not in src_text


# ---------------------------------------------------------------------------
# 7. SSRF / Private-IP / DNS / Redirect Re-Validation in media_selector.py
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "bad_url",
    [
        "http://upload.wikimedia.org/wikipedia/commons/a.jpg",
        "https://127.0.0.1/secret.jpg",
        "https://169.254.169.254/latest/meta-data/",
        "https://10.0.0.1/internal.jpg",
        "https://192.168.1.1/router.jpg",
        "https://[::1]/loopback.jpg",
        "https://[fe80::1]/linklocal.jpg",
        "https://user:pass@upload.wikimedia.org/a.jpg",
        "https://upload.wikimedia.org:8443/a.jpg",
        "https://evil.example.com/a.jpg",
        "https://upload.wikimedia.org.evil.com/a.jpg",
    ],
)
def test_ssrf_and_domain_allowlist_rejects_unsafe_urls(bad_url):
    from pipeline import media_selector

    allowed = {"upload.wikimedia.org", "commons.wikimedia.org"}
    assert media_selector.is_url_allowed(bad_url, allowed) is False
    with pytest.raises(ValueError):
        media_selector.validate_remote_url(bad_url, allowed, resolve_dns=False)


@pytest.mark.parametrize(
    "resolved_ip",
    [
        "127.0.0.1",
        "10.12.34.56",
        "172.16.0.1",
        "192.168.0.10",
        "169.254.169.254",
        "224.0.0.1",
        "0.0.0.0",
        "::1",
        "fe80::1",
        "fc00::1",
        "::ffff:127.0.0.1",
        "::ffff:169.254.169.254",
    ],
)
def test_ssrf_blocks_dns_resolved_private_and_reserved_ips(monkeypatch, resolved_ip):
    import socket
    from pipeline import media_selector

    allowed = {"upload.wikimedia.org"}
    family = socket.AF_INET6 if ":" in resolved_ip else socket.AF_INET
    monkeypatch.setattr(
        media_selector.socket,
        "getaddrinfo",
        lambda host, port, type=0: [(family, socket.SOCK_STREAM, 6, "", (resolved_ip, port))],
    )
    with pytest.raises(ValueError, match="SSRF blocked"):
        media_selector.validate_remote_url(
            "https://upload.wikimedia.org/wikipedia/commons/test.jpg",
            allowed,
            resolve_dns=True,
        )


def test_ssrf_redirect_revalidation_blocks_unsafe_hop_and_allows_safe_hop(tmp_path, monkeypatch):
    import socket
    import requests
    from pipeline import media_selector

    allowed = {"upload.wikimedia.org", "commons.wikimedia.org"}
    monkeypatch.setattr(
        media_selector.socket,
        "getaddrinfo",
        lambda host, port, type=0: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("208.80.154.240", port))],
    )

    # 1. Redirect to disallowed/private target must be blocked before fetching target
    class _RedirectResp:
        def __init__(self, location, status=302):
            self.status_code = status
            self.headers = {"Location": location}
            self.content = b""

        def raise_for_status(self):
            return None

    fetched_urls = []

    def _fake_get_bad_redirect(url, **kw):
        assert kw.get("allow_redirects") is False
        fetched_urls.append(url)
        return _RedirectResp("https://169.254.169.254/latest/meta-data/")

    monkeypatch.setattr(requests, "get", _fake_get_bad_redirect)
    with pytest.raises(ValueError, match="Blocked non-allowlisted"):
        media_selector.download_verified_image(
            "https://commons.wikimedia.org/wiki/Special:Redirect/file/test.jpg",
            tmp_path / "blocked.jpg",
            allowed,
        )
    assert len(fetched_urls) == 1

    # 2. Redirect to another allowlisted public HTTPS URL succeeds
    clean_buf = io.BytesIO()
    _make_clean_cinematic_photo().save(clean_buf, format="JPEG", quality=92)

    class _OkResp:
        status_code = 200
        headers = {}
        content = clean_buf.getvalue()

        def raise_for_status(self):
            return None

    hop_urls = []

    def _fake_get_good_redirect(url, **kw):
        assert kw.get("allow_redirects") is False
        hop_urls.append(url)
        if len(hop_urls) == 1:
            return _RedirectResp("https://upload.wikimedia.org/wikipedia/commons/final.jpg")
        return _OkResp()

    monkeypatch.setattr(requests, "get", _fake_get_good_redirect)
    w, h = media_selector.download_verified_image(
        "https://commons.wikimedia.org/wiki/Special:Redirect/file/final.jpg",
        tmp_path / "allowed.jpg",
        allowed,
    )
    assert (w, h) == (960, 540)
    assert len(hop_urls) == 2


# ---------------------------------------------------------------------------
# 8. Symlink Escape & Path Containment in realmedia.py, plates.py, media_selector.py
# ---------------------------------------------------------------------------

def test_symlink_escape_and_path_containment_blocked(tmp_path, monkeypatch):
    from pipeline import media_selector
    from pipeline import realmedia
    from components import plates

    real_dir = tmp_path / "assets" / "real"
    graded_dir = real_dir / "graded"
    graded_dir.mkdir(parents=True)
    outside_file = tmp_path / "outside_secret.jpg"
    Image.new("RGB", (64, 64), (20, 30, 40)).save(outside_file)
    escape_link = real_dir / "escape_link.jpg"
    escape_link.symlink_to(outside_file)

    monkeypatch.setattr(media_selector, "REAL_DIR", real_dir)
    monkeypatch.setattr(realmedia, "REAL", real_dir)
    monkeypatch.setattr(realmedia, "GRADED", graded_dir)

    # media_selector blocks symlink escape
    with pytest.raises(ValueError, match="escapes"):
        media_selector.validate_asset_rel_path("escape_link.jpg")

    # components/plates blocks traversal and symlink escape
    with pytest.raises(ValueError):
        plates.resolve_contained_asset_path(real_dir, "../outside_secret.jpg")
    with pytest.raises(ValueError, match="escapes"):
        plates.resolve_contained_asset_path(real_dir, "escape_link.jpg")

    # realmedia blocks traversal and symlink escape on source and graded cache paths
    with pytest.raises(ValueError):
        realmedia._ensure_src_path("../outside_secret.jpg")
    with pytest.raises(ValueError, match="escapes"):
        realmedia._ensure_src_path("escape_link.jpg")
    with pytest.raises(ValueError):
        realmedia._graded_path("../escape.jpg")


# ---------------------------------------------------------------------------
# 9. Zero Silent Media Fallbacks & Strict Mode
# ---------------------------------------------------------------------------

def test_zero_silent_media_fallbacks_and_strict_mode(tmp_path, monkeypatch):
    from pipeline import media_selector

    monkeypatch.setattr(media_selector, "REAL_DIR", tmp_path / "real")
    monkeypatch.setattr(media_selector, "MANIFEST_JSON", tmp_path / "media_manifest.json")

    def _boom(*_a, **_kw):
        raise ConnectionError("simulated network outage")

    monkeypatch.setattr(media_selector, "fetch_wikimedia_candidates", _boom)

    # Non-strict fallback records explicit structured fallback metadata
    meta = media_selector.ensure_asset("structured_fallback.jpg", fetch_remote=True, allowed_domains={"upload.wikimedia.org"})
    assert meta["source_type"] == "procedural-cinematic"
    assert meta["fallback_used"] is True
    assert "simulated network outage" in meta["fallback_reason"]
    assert len(meta["fallback_errors"]) >= 1
    assert meta["fallback_errors"][0]["error_type"] == "ConnectionError"

    # Strict mode raises loudly instead of falling back
    with pytest.raises(RuntimeError, match="Strict remote fetch failed"):
        media_selector.ensure_asset(
            "strict_must_fail.jpg",
            fetch_remote=True,
            allowed_domains={"upload.wikimedia.org"},
            strict=True,
        )


# ---------------------------------------------------------------------------
# 10. Headless Importability of realmedia.py & components/plates.py Without Manim
# ---------------------------------------------------------------------------

def test_realmedia_and_plates_import_headlessly_without_manim(tmp_path):
    import subprocess

    src_img = tmp_path / "headless_src.jpg"
    Image.new("RGB", (640, 360), (40, 20, 80)).save(src_img)
    graded_dir = tmp_path / "graded"

    probe = "\n".join([
        "import sys",
        "from pathlib import Path",
        "from PIL import Image",
        "sys.modules['manim'] = None",
        f"sys.path.insert(0, {str(REPO_ROOT)!r})",
        "from pipeline import realmedia",
        "from components import plates, icons",
        "assert sys.modules['manim'] is None",
        f"realmedia.REAL = Path({str(tmp_path)!r})",
        f"realmedia.GRADED = Path({str(graded_dir)!r})",
        "bg_path = realmedia.render_bg_plate('headless_src.jpg')",
        "assert bg_path.exists()",
        "with Image.open(bg_path) as im:",
        "    assert im.size == (3840, 2160)",
        "glow_path = realmedia.render_glow_plate()",
        "assert glow_path.exists()",
        "phone_path = realmedia.render_phone_plate()",
        "assert phone_path.exists()",
        "assert len(icons.index_icons()['bootstrap']) > 50",
        "print('HEADLESS_REALMEDIA_OK')",
    ])
    proc = subprocess.run(
        [sys.executable, "-c", probe],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert proc.returncode == 0, f"Headless realmedia import failed:\n{proc.stderr}\n{proc.stdout}"
    assert "HEADLESS_REALMEDIA_OK" in proc.stdout


# ---------------------------------------------------------------------------
# 11. Vectorized 4K Plate Grading Speed, Lightweight Gauge & Aspect-Aware Plates
# ---------------------------------------------------------------------------

def test_vectorized_4k_vignette_and_procedural_plate_speed(tmp_path):
    from pipeline import media_selector
    from components import plates

    img_4k = Image.new("RGB", (3840, 2160), (80, 60, 120))
    t0 = time.perf_counter()
    vig = plates.vignette_image(img_4k, strength=0.5)
    elapsed_vig = time.perf_counter() - t0
    assert vig.size == (3840, 2160)
    assert elapsed_vig < 2.0, f"4K vignette_image too slow: {elapsed_vig:.3f}s"

    out_4k = tmp_path / "proc_4k.jpg"
    t1 = time.perf_counter()
    w, h = media_selector.generate_cinematic_plate("baghdad_night.jpg", out_4k)
    elapsed_proc = time.perf_counter() - t1
    assert (w, h) == (3840, 2160)
    with Image.open(out_4k) as im:
        assert im.size == (3840, 2160)
    assert elapsed_proc < 4.0, f"4K procedural plate too slow: {elapsed_proc:.3f}s"


def test_lightweight_gauge_dynamic_and_updater():
    from manim import ValueTracker
    from pipeline import realmedia

    g = realmedia.gauge_dynamic((0, 0), 1.8, 46.42, "#F0B429", "#6B3800", "#FFF3D6")
    assert 3 <= len(g.submobjects) <= 6, f"Expected lightweight single-arc gauge, got {len(g.submobjects)} submobjects"

    tracker = ValueTracker(10.0)
    live = realmedia.make_gauge_dynamic((0, 0), 1.8, tracker, "#F0B429", "#6B3800", "#FFF3D6")
    assert len(live.submobjects) == 4
    assert len(live.updaters) == 1
    tracker.set_value(75.0)
    live.update(0.016)
    assert len(live.submobjects) == 4


def test_aspect_aware_plates_landscape_and_vertical(tmp_path, monkeypatch):
    from manim import config
    from components import plates

    img_land = Image.new("RGB", (320, 180), (24, 10, 56))
    img_vert = Image.new("RGB", (180, 320), (24, 10, 56))

    # 16:9 Landscape
    monkeypatch.setattr(config, "frame_width", 16.0 * 8.0 / 9.0)
    monkeypatch.setattr(config, "frame_height", 8.0)
    assert plates.plate_resolution_for_frame() == (3840, 2160)
    mob_land = plates.build_plate_mob(img_land, tmp_path / "land.jpg")
    assert mob_land.width == pytest.approx(config.frame_width, rel=1e-2)
    assert mob_land.height == pytest.approx(config.frame_height, rel=1e-2)

    # 9:16 Vertical Shorts
    monkeypatch.setattr(config, "frame_width", 9.0)
    monkeypatch.setattr(config, "frame_height", 16.0)
    assert plates.plate_resolution_for_frame() == (2160, 3840)
    mob_vert = plates.build_plate_mob(img_vert, tmp_path / "vert.jpg")
    assert mob_vert.width == pytest.approx(9.0, rel=1e-2)
    assert mob_vert.height == pytest.approx(16.0, rel=1e-2)

    # 16:9 source covering a 9:16 frame covers full height without letterboxing
    mob_cover = plates.build_plate_mob(img_land, tmp_path / "land_in_vert.jpg", cover=True)
    assert mob_cover.height >= 16.0 - 1e-2
    assert mob_cover.width >= 9.0 - 1e-2


# ---------------------------------------------------------------------------
# 12. Exhaustive WCAG 2.2 Contrast & Streaming Saturated Red-Flash Screener
# ---------------------------------------------------------------------------

def test_exhaustive_wcag_22_contrast_validation():
    from pipeline import theme

    results = theme.validate_all_wcag_pairs()
    # ALL_WCAG_PAIRS (core + indigo/surface + DANGER_PAIRS + UI) + DATA x DATA_BACKGROUNDS = 56 pairs
    expected_pairs = len(theme.ALL_WCAG_PAIRS) + len(theme.DATA_BACKGROUNDS) * len(theme.C.DATA)
    assert len(results) == expected_pairs == 56
    for fg_label, bg_name, ratio, is_large in results:
        thresh = theme.WCAG_AA_LARGE if is_large else theme.WCAG_AA_NORMAL
        assert ratio >= thresh, f"{fg_label} on {bg_name} failed: {ratio:.2f}:1 < {thresh}:1"

    # Verify blind-spot detection on INDIGO, TRACK, and DATA
    bad_pal = types.SimpleNamespace(**vars(theme.C))
    bad_pal.TRACK = "#1E1038"
    with pytest.raises(ValueError, match="TRACK on BG"):
        theme.validate_all_wcag_pairs(bad_pal)

    bad_data = types.SimpleNamespace(**vars(theme.C))
    bad_data.DATA = ["#180830", *theme.C.DATA[1:]]
    with pytest.raises(ValueError, match="DATA\\[0\\]"):
        theme.validate_all_wcag_pairs(bad_data)


def test_qc_local_streaming_red_and_general_flash_screener():
    from pipeline import qc_local

    w, h = 16, 16
    n_pix = w * h

    # 1. Steady dark-indigo frames pass
    steady = [bytes([18, 0, 43]) * n_pix for _ in range(24)]
    res_ok = qc_local.analyze_rgb_frames(steady, sample_fps=12)
    assert res_ok["pass"] is True
    assert res_ok["general_flash"]["pass"] is True
    assert res_ok["red_flash"]["pass"] is True

    # 2. Rapid white/black general luminance strobe (>3 flashes/s) fails hard
    white = bytes([255, 255, 255]) * n_pix
    black = bytes([0, 0, 0]) * n_pix
    gen_strobe = [white if i % 2 == 0 else black for i in range(14)]
    res_gen = qc_local.analyze_rgb_frames(gen_strobe, sample_fps=12)
    assert res_gen["pass"] is False
    assert res_gen["general_flash"]["pass"] is False

    # 3. Saturated red strobe (pure red #FF0000 <-> dark #000000) fails red_flash hard
    sat_red = bytes([255, 0, 0]) * n_pix
    dark = bytes([0, 0, 0]) * n_pix
    red_strobe = [sat_red if i % 2 == 0 else dark for i in range(14)]
    res_red = qc_local.analyze_rgb_frames(red_strobe, sample_fps=12)
    assert res_red["pass"] is False
    assert res_red["red_flash"]["pass"] is False
    assert res_red["red_flash"]["max_flashes_in_1s"] > 3.0

    # 4. FFmpeg filter path escaping rejects control chars and escapes metacharacters
    escaped = qc_local.escape_ffmpeg_filter_path("sub[1]:test'a,b;c.srt")
    assert r"\:" in escaped and r"\'" in escaped and r"\[" in escaped and r"\]" in escaped
    for bad in ("", "bad\n.srt", "bad\r.srt", "bad\x00.srt"):
        with pytest.raises(ValueError):
            qc_local.escape_ffmpeg_filter_path(bad)


# ---------------------------------------------------------------------------
# 13. Full Bundled icons/ Loader (bootstrap, fa_pro, material) & Containment
# ---------------------------------------------------------------------------

def test_full_icons_loader_all_packs_containment_and_sanitization(tmp_path):
    from components import icons

    idx = icons.index_icons()
    assert set(idx.keys()) == {"bootstrap", "fa_pro", "material"}
    for pack in ("bootstrap", "fa_pro", "material"):
        assert len(idx[pack]) > 50, f"Expected >50 icons in {pack}, got {len(idx[pack])}"
        sample_name = next(iter(idx[pack]))
        p = icons.resolve_icon_path(sample_name, pack=pack)
        assert p.is_file()
        assert p.resolve().is_relative_to(icons.ICONS_ROOT.resolve())
        svg_txt = icons.load_icon_svg_text(sample_name, pack=pack, color="#F0B429", secondary_color="#56B4E9")
        assert "<svg" in svg_txt and "#F0B429" in svg_txt

    # Missing icon raises FileNotFoundError
    with pytest.raises(FileNotFoundError):
        icons.resolve_icon_path("nonexistent_icon_xyz_999", pack="bootstrap")

    # Path traversal & symlink escapes raise ValueError
    with pytest.raises(ValueError):
        icons.resolve_icon_path("../theme", pack="bootstrap")
    with pytest.raises(ValueError):
        icons.resolve_icon_path("/etc/passwd")

    fake_root = tmp_path / "icons"
    (fake_root / "bootstrap").mkdir(parents=True)
    outside_svg = tmp_path / "evil.svg"
    outside_svg.write_text('<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0"/></svg>', encoding="utf-8")
    (fake_root / "bootstrap" / "link_escape.svg").symlink_to(outside_svg)
    with pytest.raises(ValueError, match="escapes"):
        icons.resolve_icon_path("bootstrap/link_escape", icons_root=fake_root)

    # Sanitization strips <script> and onload= attributes
    dirty_svg = fake_root / "bootstrap" / "dirty.svg"
    dirty_svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)">'
        '<script>evil()</script><path d="M0 0 L10 10" onclick="x()"/></svg>',
        encoding="utf-8",
    )
    cleaned = icons.load_icon_svg_text("bootstrap/dirty", color="#FFFFFF", icons_root=fake_root)
    assert "<script" not in cleaned
    assert "onload" not in cleaned
    assert "onclick" not in cleaned
    assert "#FFFFFF" in cleaned


# ---------------------------------------------------------------------------
# 14. AST Check: 100% Explicit timeout= on Subprocess Calls & qc_local Wiring
# ---------------------------------------------------------------------------

def test_ast_100_percent_subprocess_timeouts_in_primary_scope():
    import ast

    scope_files = [
        REPO_ROOT / "pipeline" / "media_selector.py",
        REPO_ROOT / "pipeline" / "realmedia.py",
        REPO_ROOT / "components" / "plates.py",
        REPO_ROOT / "pipeline" / "qc_local.py",
    ]
    missing = []
    for path in scope_files:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            fn = node.func
            if isinstance(fn, ast.Attribute) and fn.attr in ("run", "check_call", "check_output"):
                if isinstance(fn.value, ast.Name) and fn.value.id == "subprocess":
                    has_timeout = any(kw.arg == "timeout" for kw in node.keywords)
                    if not has_timeout:
                        missing.append(f"{path.relative_to(REPO_ROOT)}:{node.lineno}: subprocess.{fn.attr} missing timeout=")
            elif isinstance(fn, ast.Attribute) and fn.attr == "wait":
                # Popen.wait() calls must also specify explicit timeout=
                if isinstance(fn.value, ast.Name) and fn.value.id in ("p", "proc", "process"):
                    has_timeout = any(kw.arg == "timeout" for kw in node.keywords)
                    if not has_timeout:
                        missing.append(f"{path.relative_to(REPO_ROOT)}:{node.lineno}: {fn.value.id}.wait() missing timeout=")
    assert missing == [], "Subprocess calls missing explicit timeout=:\n" + "\n".join(missing)


def test_qc_local_wires_all_workspace_and_template_test_suites():
    from pipeline import qc_local

    expected_root_suites = {
        "tests/test_all_shots_4k_backgrounds.py",
        "tests/test_shorts_thumbnails.py",
        "tests/test_theme_and_components.py",
        "tests/test_domains_and_scripts.py",
        "tests/test_brand_and_sources.py",
        "tests/test_audio_and_workflow.py",
        "tests/test_media_and_plates.py",
        "tests/test_video_pipeline.py",
        "tests/test_chapter_sync.py",
        "tests/test_font_and_disclaimer_enforcement.py",
        "tests/test_logo_rendering.py",
        "tests/test_typography_and_visual_rebuilds.py",
    }
    assert set(qc_local.ROOT_TEST_SUITES) == expected_root_suites
    for suite in qc_local.ROOT_TEST_SUITES:
        assert (REPO_ROOT / suite).is_file(), f"Missing wired test suite: {suite}"
    assert qc_local.TEMPLATE_TEST_SUITE == "template/tests"
    assert (REPO_ROOT / qc_local.TEMPLATE_TEST_SUITE).is_dir()

