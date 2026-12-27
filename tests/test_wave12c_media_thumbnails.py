"""Wave 12C regression tests: 4K photographic cover/thumbnails, fast blur/encoding,
media proxy/SSRF/magic-byte/format security, single-decode screening, vectorized
diagonal watermark detection, OCR short-circuiting, honest manifest preflight, and
modern Pillow Resampling usage.
"""
from __future__ import annotations

import ast
import io
import json
import socket
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image, ImageDraw

from pipeline import media_selector, thumbnail_gen

REPO_ROOT = Path(__file__).resolve().parent.parent


def _encode_image_bytes(img: Image.Image, fmt: str = "JPEG") -> bytes:
    buf = io.BytesIO()
    if fmt == "JPEG":
        img.convert("RGB").save(buf, format="JPEG", quality=90)
    else:
        img.save(buf, format=fmt)
    return buf.getvalue()


def _make_rich_landscape_photo(size: tuple[int, int] = (1920, 1080), seed: int = 12) -> Image.Image:
    rng = np.random.default_rng(seed)
    w, h = size
    sw, sh = max(64, w // 8), max(36, h // 8)
    yy = np.linspace(0.0, 1.0, sh, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, sw, dtype=np.float32)[None, :]
    r = np.clip(35.0 + 95.0 * xx + rng.normal(0, 10, (sh, sw)), 0, 255).astype(np.uint8)
    g = np.clip(28.0 + 80.0 * yy + rng.normal(0, 10, (sh, sw)), 0, 255).astype(np.uint8)
    b = np.clip(55.0 + 100.0 * (1.0 - 0.4 * xx) + rng.normal(0, 10, (sh, sw)), 0, 255).astype(np.uint8)
    small = Image.fromarray(np.stack([r, g, b], axis=-1), mode="RGB")
    return small.resize((w, h), Image.Resampling.BILINEAR)


# ---------------------------------------------------------------------------
# 1. Real 4K Photographic Cover & Thumbnail Backdrop + MODEG Emblem + Perf
# ---------------------------------------------------------------------------
def test_cover_and_ab_thumbnails_use_photographic_backdrop_and_modeg_emblem():
    cover_path = REPO_ROOT / "videos" / "iraq-digital-govt" / "cover.png"
    manifest_path = REPO_ROOT / "videos" / "iraq-digital-govt" / "thumbnails" / "manifest.json"
    assert cover_path.is_file()
    assert manifest_path.is_file()

    with Image.open(cover_path) as im:
        assert im.size == (3840, 2160)
        assert im.mode == "RGB"
        arr = np.asarray(im, dtype=np.float32)

    # Confirm subtle relief + typography dynamic range in left zone
    focal_crop = arr[350:1800, 120:1450]
    assert float(focal_crop.std()) > 12.0, "Expected rich visual dynamic range in cover left zone"
    # Confirm large commanding pure-white MoDEG emblem panel on the right side (>= 72% of frame height)
    right_white = (arr[:2070, 1920:].min(axis=2) >= 245.0)
    ys, _xs = np.where(right_white)
    assert ys.size > 0, "Expected pure-white MoDEG emblem panel on right side"
    emblem_h_ratio = float(ys.max() - ys.min() + 1) / 2160.0
    assert emblem_h_ratio >= 0.72, f"MoDEG emblem panel shrunk too small: {emblem_h_ratio:.3f} < 0.72"
    emblem_corner = arr[220:260, 2080:2120].mean(axis=(0, 1))
    assert float(emblem_corner.min()) > 245.0, f"Expected crisp pure white emblem panel, got {emblem_corner}"
    # Confirm deep #12002B indigo canvas on top-left corner
    tl_rgb = arr[20:80, 20:80].mean(axis=(0, 1))
    assert tl_rgb[2] > tl_rgb[0] > tl_rgb[1] and float(tl_rgb.mean()) < 40.0

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["hero_render_mode"] == "modeg_indigo_identity"
    assert manifest["backdrop_mode"] == "modeg_indigo_relief"
    assert manifest["backdrop_source"].startswith("assets/cover_plates/")
    assert (REPO_ROOT / manifest["backdrop_source"]).is_file()
    assert manifest["ministry_emblem"] == "assets/emblems/modeg-icon.jpg"
    assert manifest["emblem_style"] == "clean_white_square"
    assert manifest["divider_lines"] == 1
    assert manifest["has_channel_logo"] is False
    assert manifest["question_primary"] == thumbnail_gen.DEFAULT_HEADLINE_LINE1
    assert manifest["question_secondary"] == thumbnail_gen.DEFAULT_HEADLINE_LINE2
    assert manifest["subtitle"] == thumbnail_gen.DEFAULT_SUBTITLE
    for vid, vmeta in manifest["variants"].items():
        assert vmeta["hero_render_mode"] == "modeg_indigo_identity", vid
        assert vmeta["backdrop_mode"] == "modeg_indigo_relief", vid
        assert vmeta["backdrop_source"].startswith("assets/cover_plates/"), vid
        assert (REPO_ROOT / vmeta["backdrop_source"]).is_file(), vid
        assert vmeta["question_primary"] == thumbnail_gen.DEFAULT_HEADLINE_LINE1, vid
        assert vmeta["question_secondary"] == thumbnail_gen.DEFAULT_HEADLINE_LINE2, vid
        assert vmeta["subtitle"] == thumbnail_gen.DEFAULT_SUBTITLE, vid
        assert vmeta["ministry_emblem"] == "assets/emblems/modeg-icon.jpg", vid
        assert vmeta["emblem_style"] == "clean_white_square", vid
        assert vmeta["divider_lines"] == 1, vid
        assert len(vmeta["question_primary"].split()) <= 4, vid
        assert len(vmeta["question_secondary"].split()) <= 4, vid
        assert vmeta["wcag_contrast"]["question_primary"] >= 4.5, vid
        assert vmeta["wcag_contrast"]["question_secondary"] >= 4.5, vid
        assert vmeta["wcag_contrast"]["subtitle"] >= 4.5, vid

    # Guard against regressions to clip-art phone icons, crooked 3D plaques, or divider lines
    src = (REPO_ROOT / "pipeline" / "thumbnail_gen.py").read_text(encoding="utf-8")
    assert "institutional_plaque_3d" not in src
    assert "mobile-screen-button.svg" not in src

    # Over-wordy headlines (> 4 words per line) must be rejected
    with pytest.raises(ValueError, match="exceeds 4 words"):
        thumbnail_gen.ThumbnailSpec(
            question_primary="هذه جملة طويلة جداً تتجاوز الحد المسموح؟",
            question_secondary="لو ضرائب عالتوصيل؟",
        ).validate()


def test_platform_cover_profiles_youtube_4k_facebook_1080p_and_future_only_vertical(tmp_path):
    # 1. Canonical profile registry
    assert set(thumbnail_gen.COVER_PROFILES.keys()) == {"youtube-4k", "facebook-1080p", "vertical-9x16"}
    yt_prof = thumbnail_gen.get_cover_profile("youtube-4k")
    fb_prof = thumbnail_gen.get_cover_profile("facebook-1080p")
    v_prof = thumbnail_gen.get_cover_profile("vertical-9x16")
    assert (yt_prof["width"], yt_prof["height"]) == (3840, 2160)
    assert (fb_prof["width"], fb_prof["height"]) == (1920, 1080)
    assert (v_prof["width"], v_prof["height"]) == (1080, 1920)
    assert yt_prof["enabled_for_current_episode"] is True
    assert fb_prof["enabled_for_current_episode"] is True
    assert v_prof["future_episodes_only"] is True
    assert v_prof["enabled_for_current_episode"] is False

    # 2. Deliverable Facebook 1080p cover exists & matches 1920x1080 cinematic editorial standard
    fb_dist = REPO_ROOT / "videos" / "iraq-digital-govt" / "thumbnails" / "iraq_trillion_facebook_1080p.png"
    fb_ep = REPO_ROOT / "videos" / "iraq-digital-govt" / "cover_facebook_1080p.png"
    for p in (fb_dist, fb_ep):
        assert p.is_file(), f"Missing Facebook 1080p cover: {p}"
        with Image.open(p) as im:
            assert im.size == (1920, 1080)
            assert im.mode == "RGB"
            arr = np.asarray(im, dtype=np.float32)
        assert float(arr[175:900, 60:725].std()) > 12.0
        fb_right_white = (arr[:1035, 960:].min(axis=2) >= 245.0)
        fb_ys, _fb_xs = np.where(fb_right_white)
        assert fb_ys.size > 0 and (float(fb_ys.max() - fb_ys.min() + 1) / 1080.0) >= 0.72

    # 3. Manifest cleanly records youtube-4k and facebook-1080p without any forbidden Shorts keys
    manifest = json.loads((REPO_ROOT / "videos" / "iraq-digital-govt" / "thumbnails" / "manifest.json").read_text(encoding="utf-8"))
    platform_covers = manifest.get("platform_covers", {})
    assert set(platform_covers.keys()) == {"youtube-4k", "facebook-1080p"}
    assert platform_covers["youtube-4k"]["width"] == 3840
    assert platform_covers["youtube-4k"]["height"] == 2160
    assert platform_covers["facebook-1080p"]["width"] == 1920
    assert platform_covers["facebook-1080p"]["height"] == 1080
    assert platform_covers["facebook-1080p"]["output_path"] == "videos/iraq-digital-govt/thumbnails/iraq_trillion_facebook_1080p.png"
    assert platform_covers["facebook-1080p"]["cover_output_path"] == "videos/iraq-digital-govt/cover_facebook_1080p.png"
    for forbidden_key in ("vertical-9x16", "vertical_shorts", "facebook_companion", "shorts_to_long_funnel"):
        assert forbidden_key not in manifest
        assert forbidden_key not in platform_covers

    # 4. Future-only vertical-9x16 renders cleanly for future episodes (outside dist/ & iraq-digital-govt/)
    v_out = tmp_path / "future_ep_cover_9x16.png"
    v_meta = thumbnail_gen.generate_thumbnail(
        thumbnail_gen.ThumbnailSpec(
            profile="vertical-9x16",
            output_path=v_out,
            manifest_path=None,
        )
    )
    assert v_out.is_file()
    assert v_meta["profile"] == "vertical-9x16"
    assert (v_meta["width"], v_meta["height"]) == (1080, 1920)
    assert v_meta["aspect_ratio"] == "9:16"
    assert v_meta["wcag_contrast"]["question_primary"] >= 4.5
    assert v_meta["wcag_contrast"]["question_secondary"] >= 4.5
    with Image.open(v_out) as vim:
        assert vim.size == (1080, 1920)

    # 5. Strictly block vertical-9x16 emission into dist/ or videos/iraq-digital-govt/
    for bad_out in (
        REPO_ROOT / "dist" / "thumbnails" / "illegal_9x16.png",
        REPO_ROOT / "videos" / "iraq-digital-govt" / "illegal_9x16.png",
    ):
        with pytest.raises(ValueError, match="future episodes only"):
            thumbnail_gen.ThumbnailSpec(
                profile="vertical-9x16",
                output_path=bad_out,
                manifest_path=None,
            ).validate()


def test_thumbnail_custom_photographic_backdrop_and_fast_blur(tmp_path):
    custom_photo = tmp_path / "baghdad_4k.jpg"
    _make_rich_landscape_photo((1920, 1080), seed=99).save(custom_photo, format="JPEG", quality=90)

    out_png = tmp_path / "custom_thumb.png"
    spec = thumbnail_gen.ThumbnailSpec(
        variant_id="custom_photo",
        output_path=out_png,
        manifest_path=None,
        backdrop_image_path=str(custom_photo),
        include_logo=False,
    )
    meta = thumbnail_gen.generate_thumbnail(spec)
    assert out_png.is_file()
    assert meta["backdrop_mode"] == "modeg_indigo_relief"
    assert meta["backdrop_source"].endswith("baghdad_4k.jpg")
    assert meta["wcag_contrast"]["question_primary"] >= 4.5
    assert meta["wcag_contrast"]["question_secondary"] >= 4.5

    # Forbidden channel logo path in backdrop_image_path must be rejected
    with pytest.raises(ValueError, match="logo"):
        thumbnail_gen.ThumbnailSpec(
            output_path=tmp_path / "bad.png",
            manifest_path=None,
            backdrop_image_path="assets/brand/logo_nobg.png",
        ).validate()

    # _fast_blur preserves size/mode cleanly
    sample = Image.new("RGBA", (640, 360), (20, 10, 50, 200))
    blurred = thumbnail_gen._fast_blur(sample, radius=24, downscale=4)
    assert blurred.size == sample.size
    assert blurred.mode == "RGBA"
    assert thumbnail_gen.PNG_COMPRESS_LEVEL == 1


def test_qc_local_validates_modeg_indigo_identity_contract_without_numpy(tmp_path, monkeypatch):
    import sys
    from pipeline import qc_local

    # 1. Live dist/ must pass qc_local audit in pure Pillow mode (numpy blocked)
    monkeypatch.setitem(sys.modules, "numpy", None)
    live = qc_local.check_live_delivery_readiness(REPO_ROOT)
    assert live["checks"]["thumbnails_manifest"]["ok"] is True, live["checks"]["thumbnails_manifest"]["violations"]

    # 2. A shrunk emblem (< 72% of frame height) must be rejected by qc_local
    fake_root = tmp_path / "repo"
    (fake_root / "videos" / "iraq-digital-govt" / "thumbnails").mkdir(parents=True)
    (fake_root / "assets" / "cover_plates").mkdir(parents=True)
    (fake_root / "assets" / "cover_plates" / "ishtar_gate_relief_4k.jpg").write_bytes(b"stub")

    # Build a synthetic 1920x1080 indigo image with left texture and a SHRUNK 50% white box on right
    img = Image.new("RGB", (1920, 1080), (18, 0, 43))
    dr = ImageDraw.Draw(img)
    # Give left focal zone enough variance (std >= 12)
    for y in range(200, 900, 16):
        dr.rectangle((100, y, 700, y + 6), fill=(110, 90, 180))
    # Draw shrunk 50% height white box (540px out of 1080px)
    dr.rectangle((1100, 200, 1640, 740), fill=(255, 255, 255))
    shrunk_rel = "videos/iraq-digital-govt/thumbnails/iraq_trillion_4k.png"
    img.save(fake_root / shrunk_rel, format="PNG")

    entry = {
        "profile": "youtube-4k",
        "width": 3840,
        "height": 2160,
        "output_path": shrunk_rel,
        "bg_color": "#12002B",
        "has_channel_logo": False,
        "hero_render_mode": "modeg_indigo_identity",
        "hero_embedded_text": False,
        "backdrop_mode": "modeg_indigo_relief",
        "backdrop_source": "assets/cover_plates/ishtar_gate_relief_4k.jpg",
        "emblem_style": "clean_white_square",
        "emblem_height_ratio": 0.50,
        "divider_lines": 1,
        "question_primary": thumbnail_gen.DEFAULT_HEADLINE_LINE1,
        "question_secondary": thumbnail_gen.DEFAULT_HEADLINE_LINE2,
        "subtitle": thumbnail_gen.DEFAULT_SUBTITLE,
    }
    manifest = {
        **entry,
        "platform_covers": {
            "youtube-4k": entry,
            "facebook-1080p": {**entry, "profile": "facebook-1080p", "width": 1920, "height": 1080},
        },
        "variants": {"variant_a": entry, "variant_b": entry},
    }
    (fake_root / "videos" / "iraq-digital-govt" / "thumbnails" / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False), encoding="utf-8"
    )

    res = qc_local.check_live_delivery_readiness(fake_root)
    violations = res["checks"]["thumbnails_manifest"]["violations"]
    assert any("too small" in v for v in violations), f"Expected shrunk-emblem violation, got: {violations}"


# ---------------------------------------------------------------------------
# 2. Proxy, URL, Redirect-Loop, Magic-Byte, Format & Pixel-Bomb Security
# ---------------------------------------------------------------------------
def test_pinned_session_disables_env_proxies():
    sess = media_selector._get_thread_pinned_session(
        "upload.wikimedia.org", 443, [(socket.AF_INET, "208.80.154.240", 443)]
    )
    assert sess.trust_env is False
    assert sess.proxies == {}


def test_is_url_allowed_blocks_backslashes_controls_and_empty_labels():
    allowed = {"upload.wikimedia.org"}
    assert media_selector.is_url_allowed(
        "https://upload.wikimedia.org/wikipedia/commons/a/ab/Baghdad.jpg", allowed
    )
    bad_urls = [
        "https://upload.wikimedia.org\\@evil.com/a.jpg",
        "https://upload.wikimedia.org/a\x7fb.jpg",
        "https://upload.wikimedia.org/a\x01b.jpg",
        "https://upload..wikimedia.org/a.jpg",
        "http://upload.wikimedia.org/a.jpg",
        "https://user:pass@upload.wikimedia.org/a.jpg",
        "https://upload.wikimedia.org:8443/a.jpg",
        "https://127.0.0.1/a.jpg",
    ]
    for bad in bad_urls:
        assert media_selector.is_url_allowed(bad, allowed) is False, bad


def test_safe_http_get_blocks_redirect_loops(monkeypatch):
    import requests

    allowed = {"upload.wikimedia.org"}
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda host, port, *a, **kw: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("208.80.154.240", 443))],
    )

    def _loop_get(url, **kw):
        target = (
            "https://upload.wikimedia.org/b"
            if url.endswith("/a")
            else "https://upload.wikimedia.org/a"
        )
        return SimpleNamespace(status_code=302, headers={"Location": target}, close=lambda: None)

    monkeypatch.setattr(requests, "get", _loop_get)
    with pytest.raises(ValueError, match="Redirect loop"):
        media_selector._safe_http_get("https://upload.wikimedia.org/a", allowed, resolve_dns=True)


def test_magic_bytes_and_format_bypass_protection(tmp_path, monkeypatch):
    jpeg_bytes = _encode_image_bytes(_make_rich_landscape_photo((640, 360)), "JPEG")
    png_bytes = _encode_image_bytes(_make_rich_landscape_photo((640, 360)), "PNG")
    assert media_selector.validate_image_magic_bytes(jpeg_bytes) == "JPEG"
    assert media_selector.validate_image_magic_bytes(png_bytes) == "PNG"

    # Reject HTML, SVG, GIF, PDF, truncated bytes before Pillow decodes
    for bad_payload in (
        b"<html><body>not an image</body></html>",
        b"<svg xmlns='http://www.w3.org/2000/svg'></svg>",
        b"GIF89a\x01\x00\x01\x00\x00\x00\x00;",
        b"%PDF-1.7\n1 0 obj",
        b"short",
    ):
        with pytest.raises(ValueError):
            media_selector.validate_image_magic_bytes(bad_payload)

    # Disguised HTML with image/jpeg Content-Type must be rejected by download_verified_image
    allowed = {"upload.wikimedia.org"}
    fake_resp = SimpleNamespace(
        status_code=200,
        headers={"Content-Type": "image/jpeg"},
        _bounded_content=b"<html><body>spoofed</body></html>",
        raise_for_status=lambda: None,
    )
    monkeypatch.setattr(media_selector, "_safe_http_get", lambda *a, **kw: fake_resp)
    with pytest.raises(ValueError, match="magic bytes"):
        media_selector.download_verified_image(
            "https://upload.wikimedia.org/spoof.jpg",
            tmp_path / "spoof.jpg",
            allowed,
            resolve_dns=False,
        )

    # Decompression-bomb pixel cap enforced before img.load()
    monkeypatch.setattr(media_selector, "MAX_IMAGE_PIXELS", 100_000)
    big_resp = SimpleNamespace(
        status_code=200,
        headers={"Content-Type": "image/jpeg"},
        _bounded_content=jpeg_bytes,  # 640x360 = 230,400 px > 100,000
        raise_for_status=lambda: None,
    )
    monkeypatch.setattr(media_selector, "_safe_http_get", lambda *a, **kw: big_resp)
    with pytest.raises(ValueError, match="max pixel cap"):
        media_selector.download_verified_image(
            "https://upload.wikimedia.org/bomb.jpg",
            tmp_path / "bomb.jpg",
            allowed,
            resolve_dns=False,
        )


# ---------------------------------------------------------------------------
# 3. Single-Decode Crop+Harmony, Vectorized Diagonal & OCR Short-Circuit
# ---------------------------------------------------------------------------
def test_download_crop_and_harmony_reuse_working_image_without_disk_reopen(tmp_path, monkeypatch):
    photo_bytes = _encode_image_bytes(_make_rich_landscape_photo((1600, 900), seed=5), "JPEG")
    fake_resp = SimpleNamespace(
        status_code=200,
        headers={"Content-Type": "image/jpeg"},
        _bounded_content=photo_bytes,
        raise_for_status=lambda: None,
    )
    monkeypatch.setattr(media_selector, "_safe_http_get", lambda *a, **kw: fake_resp)

    dest = tmp_path / "cropped.jpg"
    ctx: dict = {}
    w, h, verdict = media_selector.download_verified_image(
        "https://upload.wikimedia.org/clean.jpg",
        dest,
        {"upload.wikimedia.org"},
        screen=True,
        return_verdict=True,
        min_width=400,
        min_height=250,
        resolve_dns=False,
        crop_box=(0.0, 0.0, 0.85, 0.85),
        out_context=ctx,
    )
    assert dest.is_file()
    assert verdict["passed"] is True
    assert (w, h) == (1360, 765)
    assert isinstance(ctx.get("working_image"), Image.Image)

    # Passing ctx["working_image"] to evaluate_aesthetic_harmony must perform ZERO Image.open calls
    open_calls = []
    real_open = media_selector.Image.open
    monkeypatch.setattr(media_selector.Image, "open", lambda *a, **kw: (open_calls.append(a), real_open(*a, **kw))[1])
    harmony = media_selector.evaluate_aesthetic_harmony(ctx["working_image"], motif="skyline")
    assert open_calls == []
    assert harmony["harmonious"] is True


def test_vectorized_diagonal_detection_and_ocr_short_circuit(monkeypatch):
    # AST guard: _detect_diagonal_and_tiled_watermarks must not call np.diagonal in a Python loop
    src = (REPO_ROOT / "pipeline" / "media_selector.py").read_text(encoding="utf-8")
    tree = ast.parse(src, filename="media_selector.py")
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "_detect_diagonal_and_tiled_watermarks":
            fn_src = ast.get_source_segment(src, node) or ""
            assert "np.diagonal" not in fn_src, "Expected vectorized np.bincount instead of np.diagonal loop"
            assert "np.bincount" in fn_src

    # Clean flat crop has zero text energy -> skips tesseract subprocess
    flat_crop = Image.new("RGB", (200, 120), (18, 0, 43))
    assert media_selector._crop_has_text_energy(flat_crop) is False

    # Short-circuit OCR when corner logo heuristic already rejects
    branded = _make_rich_landscape_photo((960, 540), seed=3)
    d = ImageDraw.Draw(branded)
    d.rectangle([10, 10, 150, 70], fill=(255, 255, 255))
    d.rectangle([20, 20, 140, 60], fill=(220, 20, 20))
    ocr_called = []
    monkeypatch.setattr(
        media_selector,
        "_ocr_extract_text",
        lambda crops, timeout=10: (ocr_called.append(len(crops)), (True, ""))[1],
    )
    verdict = media_selector.screen_image_for_watermarks_and_logos(branded, short_circuit_ocr=True)
    assert verdict["passed"] is False
    assert verdict["ocr_used"] is False
    assert ocr_called == [], "Expected OCR to short-circuit when corner heuristic already rejected"


# ---------------------------------------------------------------------------
# 4. Strengthened Branded/Stock Screening & Honest Manifest Preflight
# ---------------------------------------------------------------------------
def test_expanded_stock_screening_and_honest_manifest_preflight(tmp_path):
    for bad_meta in ("Pond5 stock footage", "WireImage editorial", "Associated Press photo", "Corbis archive"):
        assert media_selector.is_metadata_clean(title=bad_meta) is False, bad_meta
        assert media_selector.OCR_FORBIDDEN_RE.search(bad_meta) is not None, bad_meta

    real_dir = tmp_path / "real"
    real_dir.mkdir()
    photo_file = real_dir / "baghdad_night.jpg"
    _make_rich_landscape_photo((640, 360)).save(photo_file, format="JPEG")
    indigo_file = real_dir / "oil.jpg"
    Image.new("RGB", (640, 360), (18, 0, 43)).save(indigo_file, format="JPEG")

    # Manifest with an indigo fallback must NOT false-green ready_for_real_4k
    mpath = tmp_path / "media_manifest.json"
    mpath.write_text(
        json.dumps([
            {"path": "baghdad_night.jpg", "source_type": "remote", "source_category": "real_photo", "width": 3840, "height": 2160},
            {"path": "oil.jpg", "source_type": "indigo_backdrop", "source_category": "indigo_backdrop", "width": 3840, "height": 2160},
        ]),
        encoding="utf-8",
    )
    report = media_selector.preflight_media_manifest(manifest_path=mpath, real_dir=real_dir)
    assert report["ready_for_real_4k"] is False
    assert report["real_photo_count"] == 1
    assert report["indigo_fallback_count"] == 1
    assert report["fallback_paths"] == ["oil.jpg"]
    assert report["missing_files"] == []

    # Manifest with missing file must report missing_files and ready_for_real_4k=False
    mpath.write_text(
        json.dumps([
            {"path": "missing_photo.jpg", "source_type": "remote", "source_category": "real_photo", "width": 3840, "height": 2160},
        ]),
        encoding="utf-8",
    )
    report_missing = media_selector.preflight_media_manifest(manifest_path=mpath, real_dir=real_dir)
    assert report_missing["ready_for_real_4k"] is False
    assert report_missing["missing_files"] == ["missing_photo.jpg"]

    # Manifest where all non-transparent photos are real photos present on disk -> ready_for_real_4k=True
    mpath.write_text(
        json.dumps([
            {"path": "baghdad_night.jpg", "source_type": "remote", "source_category": "real_photo", "width": 3840, "height": 2160},
        ]),
        encoding="utf-8",
    )
    report_ok = media_selector.preflight_media_manifest(manifest_path=mpath, real_dir=real_dir)
    assert report_ok["ready_for_real_4k"] is True
    assert report_ok["native_4k_count"] == 1


# ---------------------------------------------------------------------------
# 5. Zero Legacy Pillow Resampling Aliases
# ---------------------------------------------------------------------------
def test_zero_legacy_pillow_resampling_aliases():
    legacy_attrs = {"ANTIALIAS", "LANCZOS", "BICUBIC", "BILINEAR", "NEAREST", "BOX", "HAMMING"}
    for rel in ("pipeline/thumbnail_gen.py", "pipeline/media_selector.py"):
        src = (REPO_ROOT / rel).read_text(encoding="utf-8")
        tree = ast.parse(src, filename=rel)
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Attribute)
                and isinstance(node.value, ast.Name)
                and node.value.id == "Image"
                and node.attr in legacy_attrs
            ):
                pytest.fail(f"Legacy Pillow resampling alias Image.{node.attr} found in {rel}:{node.lineno}")


def test_qc_local_png_inspection_works_without_numpy(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    """pipeline/qc_local.py PNG dynamic-range/corner & indigo checks must work without numpy."""
    import sys
    from PIL import Image
    from pipeline import qc_local

    # Simulate lightweight Python environment where numpy is not installed
    monkeypatch.setitem(sys.modules, "numpy", None)

    report = qc_local.check_live_delivery_readiness(REPO_ROOT)
    assert report["ok"] is True, f"qc_local live audit failed without numpy: {report['violations']}"
    assert report["checks"]["thumbnails_manifest"]["ok"] is True
    assert report["checks"]["thumbnails_manifest"]["violations"] == []

    # Also verify check_rendered_png_indigo_dominance works purely with Pillow
    indigo_png = tmp_path / "indigo_test.png"
    Image.new("RGB", (64, 36), (18, 0, 43)).save(indigo_png)
    res = qc_local.check_rendered_png_indigo_dominance(indigo_png)
    assert res["ok"] is True
    assert res["indigo_ratio"] == 1.0
    assert res["mean_rgb"] == (18.0, 0.0, 43.0)