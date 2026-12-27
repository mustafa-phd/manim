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
    import media_selector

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
    import media_selector

    bad_img = _add_corner_logo(_make_clean_cinematic_photo(), corner=corner)
    verdict = media_selector.screen_image_for_watermarks_and_logos(bad_img)
    assert verdict["passed"] is False, f"Corner logo ({corner}) was not rejected: {verdict}"
    assert verdict["score"] < 0.60
    assert any(f.startswith("corner_logo:") for f in verdict["flags"]), f"Missing corner_logo flag: {verdict}"


def test_screening_rejects_diagonal_and_tiled_watermarks():
    import media_selector

    wm_img = _add_diagonal_watermark(_make_clean_cinematic_photo())
    verdict = media_selector.screen_image_for_watermarks_and_logos(wm_img)
    assert verdict["passed"] is False, f"Diagonal/tiled watermark was not rejected: {verdict}"
    assert verdict["score"] < 0.60
    assert any(
        f in ("tiled_watermark_fft", "diagonal_watermark_pattern") for f in verdict["flags"]
    ), f"Expected diagonal/tiled watermark flag, got: {verdict}"


def test_screening_ocr_hook_rejects_stock_strings_and_falls_back_gracefully(monkeypatch):
    import media_selector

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
    import media_selector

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
    import media_selector

    with pytest.raises(ValueError):
        media_selector.validate_asset_rel_path(bad_path)
    with pytest.raises(ValueError):
        media_selector.ensure_asset(bad_path, fetch_remote=False)


def test_valid_relative_paths_accepted():
    import media_selector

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
    import realmedia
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
    import media_selector

    assert not (REPO_ROOT / "IMAGE-SOURCES.md").exists(), "IMAGE-SOURCES.md must NOT exist"
    assert not hasattr(media_selector, "IMAGE_SOURCES_MD")
    src_text = (REPO_ROOT / "media_selector.py").read_text(encoding="utf-8")
    assert "IMAGE-SOURCES.md" not in src_text
