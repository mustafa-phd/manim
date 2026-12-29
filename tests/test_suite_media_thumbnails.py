"""Consolidated Domain Suite: Media Sourcing, Domain Allowlist (JSON-only), Thumbnails & Portraits."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline import media_selector, thumbnail_gen  # noqa: E402

EPISODE_DIR = REPO_ROOT / "videos" / "iraq-digital-govt"
ALLOWLIST_JSON = REPO_ROOT / "assets" / "image-source-domains.json"
THUMBS_DIR = EPISODE_DIR / "thumbnails"
PEOPLE_DIR = REPO_ROOT / "assets" / "people"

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


# ---------------------------------------------------------------------------
# 1. JSON-Only Domain Allowlist & Cleanup Guardrails
# ---------------------------------------------------------------------------

def test_json_only_domain_allowlist_and_no_legacy_cover_plates():
    assert not (REPO_ROOT / "assets" / "cover_plates").exists()
    assert not (REPO_ROOT / "assets" / "image-source-domains.txt").exists()
    assert ALLOWLIST_JSON.is_file()

    payload = json.loads(ALLOWLIST_JSON.read_text(encoding="utf-8"))
    assert payload.get("source_of_truth") == "assets/image-source-domains.json"

    domains = media_selector.load_allowed_domains()
    assert len(domains) >= 20
    assert "commons.wikimedia.org" in domains
    assert "upload.wikimedia.org" in domains
    assert "api.openverse.org" in domains
    assert not hasattr(media_selector, "validate_domain_allowlist_sync")
    assert not hasattr(media_selector, "load_allowed_domains_json")

    entries = payload.get("domains", [])
    assert len(entries) == len(domains)
    for entry in entries:
        assert str(entry.get("origin") or "").startswith("https://")
        assert entry.get("license")
        assert entry.get("commercial_safe") is True


# ---------------------------------------------------------------------------
# 2. SSRF / IP Blocking & Media Candidate Screening
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "ip_str,blocked",
    [
        ("127.0.0.1", True),
        ("10.0.0.1", True),
        ("192.168.1.1", True),
        ("169.254.169.254", True),
        ("100.64.0.1", True),
        ("::1", True),
        ("::ffff:127.0.0.1", True),
        ("::ffff:169.254.169.254", True),
        ("93.184.216.34", False),
    ],
)
def test_ssrf_ip_blocking(ip_str: str, blocked: bool):
    assert media_selector._is_ip_blocked(ip_str) is blocked


def test_url_allowlist_and_literal_ip_rejection():
    allowed = media_selector.load_allowed_domains()
    assert media_selector.is_url_allowed("https://upload.wikimedia.org/wikipedia/commons/a/a9/Example.jpg", allowed)
    assert not media_selector.is_url_allowed("http://upload.wikimedia.org/a.jpg", allowed)
    assert not media_selector.is_url_allowed("https://evil.example.com/a.jpg", allowed)
    assert not media_selector.is_url_allowed("https://127.0.0.1/secret.jpg", allowed)
    assert media_selector._is_literal_ip("127.0.0.1") is True
    assert media_selector._is_literal_ip("commons.wikimedia.org") is False


def test_candidate_metadata_cleanliness_rejects_watermarks_and_logos():
    assert media_selector.is_metadata_clean("Baghdad skyline at sunset", "Wikimedia Commons CC-BY") is True
    for bad in ("Shutterstock watermarked preview", "Getty Images stock photo", "iStock vector logo"):
        assert media_selector.is_metadata_clean(bad, "") is False

    with pytest.raises(ValueError, match="SVG"):
        media_selector.decode_validated_image_bytes(b'<svg xmlns="http://www.w3.org/2000/svg"/>', source="bad.svg")
    with pytest.raises(ValueError, match="magic bytes"):
        media_selector.decode_validated_image_bytes(b"GIF89a\x01\x00\x01\x00\x00\x00\x00;", source="bad.gif")
    with pytest.raises(ValueError, match="Content-Type"):
        media_selector.validate_image_content_type("image/svg+xml")
    if media_selector.Image is not None:
        import io
        buf = io.BytesIO()
        media_selector.Image.new("RGB", (16, 16), (18, 0, 43)).save(buf, format="PNG")
        assert media_selector.decode_validated_image_bytes(buf.getvalue(), source="test.png").size == (16, 16)


# ---------------------------------------------------------------------------
# 3. Thumbnails: Spec Validation, Fallback to modeg-bg.png & Shipped Covers
# ---------------------------------------------------------------------------

def test_thumbnail_backdrop_falls_back_to_modeg_bg_without_cover_plates():
    resolved = thumbnail_gen._resolve_backdrop_photo_path(None, hero_style="editorial_orbital")
    assert resolved == thumbnail_gen.OFFICIAL_MODEG_BANNER
    assert resolved.is_file()
    spec = thumbnail_gen.build_canonical_cover_spec()
    assert spec.backdrop_image_path == "assets/emblems/modeg-bg.png"
    assert spec.include_logo is False


def test_thumbnail_spec_validation_terminology_and_word_budget():
    pil_features = pytest.importorskip("PIL.features")
    if not pil_features.check("raqm"):
        pytest.skip("Pillow RAQM not available")

    spec = thumbnail_gen.build_canonical_cover_spec()
    spec.validate()

    # Forbidden 'غوغل' rejected
    bad_google = thumbnail_gen.ThumbnailSpec(
        variant_id="bad",
        question_primary="خدمات غوغل",
        question_secondary="في العراق",
    )
    with pytest.raises(ValueError, match="كوكل"):
        bad_google.validate()

    # Channel logo strictly forbidden
    bad_logo = thumbnail_gen.ThumbnailSpec(
        variant_id="bad_logo",
        question_primary="نحو اقتصاد رقمي",
        question_secondary="وحوكمة ذكية",
        include_logo=True,
    )
    with pytest.raises(ValueError):
        bad_logo.validate()


def test_shipped_variant_b_covers_intact_and_two_cover_rule(tmp_path: Path):
    yt_4k = THUMBS_DIR / "youtube_4k.png"
    yt_jpg = THUMBS_DIR / "youtube_upload.jpg"
    fb_1080 = THUMBS_DIR / "facebook_1080p.png"
    manifest_path = THUMBS_DIR / "manifest.json"
    for p in (yt_4k, fb_1080, manifest_path):
        assert p.is_file(), f"Missing shipped cover asset: {p}"
    assert not yt_jpg.exists(), f"Unauthorized cover file must not exist in thumbnails/: {yt_jpg}"

    # Strict two-cover rule: ONLY youtube_4k.png and facebook_1080p.png image files inside thumbnails/
    image_exts = {".png", ".jpg", ".jpeg", ".webp"}
    shipped_images = {p.name for p in THUMBS_DIR.iterdir() if p.is_file() and p.suffix.lower() in image_exts}
    assert shipped_images == {"youtube_4k.png", "facebook_1080p.png"}, (
        f"Unexpected image files in thumbnails/: {sorted(shipped_images)}"
    )

    spec_yt = thumbnail_gen.build_canonical_cover_spec(profile="youtube-4k")
    assert spec_yt.upload_output_path is None

    pil_img = pytest.importorskip("PIL.Image")
    np = pytest.importorskip("numpy")
    with pil_img.open(yt_4k) as im:
        assert im.size == (3840, 2160)
    assert yt_4k.stat().st_size <= 2_097_152
    assert yt_4k.stat().st_size <= thumbnail_gen.YOUTUBE_MAX_UPLOAD_BYTES
    with pil_img.open(fb_1080) as im:
        assert im.size == (1920, 1080)

    # Geometric margin balance on both rendered PNGs above the bottom Iraqi flag tricolor stripe
    for cover_path, exp_size in ((yt_4k, (3840, 2160)), (fb_1080, (1920, 1080))):
        with pil_img.open(cover_path) as im:
            assert im.size == exp_size
            arr = np.asarray(im.convert("RGB"))
        h, w, _ = arr.shape
        bar_h = thumbnail_gen.compute_tricolor_bar_height(h)
        usable_h = h - bar_h
        right_half = arr[:usable_h, int(w * 0.50):]
        white_mask = (
            (right_half[:, :, 0] > 245)
            & (right_half[:, :, 1] > 245)
            & (right_half[:, :, 2] > 245)
        )
        ys, _xs = np.where(white_mask)
        assert ys.size > 0, f"White Ministry emblem card not detected in {cover_path.name}"
        top_margin_ratio = int(ys.min()) / float(h)
        bottom_margin_above_stripe_ratio = (usable_h - (int(ys.max()) + 1)) / float(h)
        assert abs(top_margin_ratio - bottom_margin_above_stripe_ratio) <= 0.03, (
            f"{cover_path.name} unbalanced top/bottom margins above tricolor stripe: "
            f"top={top_margin_ratio:.4f}, bottom={bottom_margin_above_stripe_ratio:.4f}"
        )
        assert bottom_margin_above_stripe_ratio <= 0.13, (
            f"{cover_path.name} has excessive empty bottom gap above tricolor stripe: "
            f"{bottom_margin_above_stripe_ratio:.4f}"
        )

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest.get("has_tricolor_bar") is True
    assert manifest.get("font_family") == "Kufam"
    assert "kufam" in str(manifest.get("font_file", "")).lower()
    assert manifest.get("question_count") == 2
    for scope_obj in (
        manifest,
        manifest["platform_covers"]["youtube-4k"],
        manifest["platform_covers"]["facebook-1080p"],
    ):
        assert "youtube_upload_path" not in scope_obj
        assert scope_obj["backdrop_source"] == "assets/emblems/modeg-bg.png"
        assert "cover_plates" not in scope_obj["backdrop_source"]
        w, h = int(scope_obj["width"]), int(scope_obj["height"])
        usable_h = h - thumbnail_gen.compute_tricolor_bar_height(h)
        # YouTube bottom-right duration badge zone (~22% width x ~14% height) + manifest ts_box
        yt_badge_zone = (int(round(w * 0.78)), int(round(h * 0.86)), w, h)
        ts_box = tuple(int(v) for v in scope_obj["timestamp_exclusion_box"])
        emblem_box = tuple(int(v) for v in scope_obj["emblem_box"])
        assert float(scope_obj["emblem_height_ratio"]) >= 0.72
        meta_top_ratio = emblem_box[1] / float(h)
        meta_bot_ratio = (usable_h - emblem_box[3]) / float(h)
        assert abs(meta_top_ratio - meta_bot_ratio) <= 0.03
        for box in scope_obj["rendered_boxes"].values():
            bx = tuple(int(v) for v in box)
            assert not thumbnail_gen._boxes_intersect(bx, yt_badge_zone)
            assert not thumbnail_gen._boxes_intersect(bx, ts_box)

    # Export helper rejects destinations inside thumbnails/ and enforces tight byte budget externally
    sample = pil_img.new("RGB", (640, 360), (18, 0, 43))
    with pytest.raises(ValueError, match="thumbnails/"):
        thumbnail_gen.export_youtube_upload_jpeg(sample, THUMBS_DIR / "youtube_upload.jpg")
    out = tmp_path / "yt_test.jpg"
    res = thumbnail_gen.export_youtube_upload_jpeg(sample, out, max_bytes=120_000)
    assert out.is_file() and out.stat().st_size <= 120_000 and res["youtube_upload_bytes"] <= 120_000


@pytest.mark.parametrize("scale,width,height", [(1.0, 3840, 2160), (0.5, 1920, 1080)])
def test_typography_engine_shared_baseline_at_4k_and_1080p(scale: float, width: int, height: int):
    pil_features = pytest.importorskip("PIL.features")
    if not pil_features.check("raqm"):
        pytest.skip("Pillow RAQM not available")
    pil_img = pytest.importorskip("PIL.Image")
    pil_draw = pytest.importorskip("PIL.ImageDraw")

    engine = thumbnail_gen.ArabicCoverTypographyEngine(thumbnail_gen.resolve_noto_kufi_bold())
    probe = pil_draw.Draw(pil_img.new("RGBA", (width, height)))
    lines = engine.layout_cover_block(
        probe,
        q1_text=thumbnail_gen.DEFAULT_HEADLINE_LINE1,
        q2_text=thumbnail_gen.DEFAULT_HEADLINE_LINE2,
        subtitle_text=thumbnail_gen.DEFAULT_SUBTITLE,
        right_x=int(round(1880 * scale)),
        max_width=int(round(1496 * scale)),
        center_y=height // 2,
        min_top_y=int(round(240 * scale)),
        scale=scale,
        primary_color=thumbnail_gen.PURE_WHITE,
        secondary_color=thumbnail_gen.GOLD,
        subtitle_color=thumbnail_gen.CREAM,
        accent_color=thumbnail_gen.GOLD,
        q1_start=int(round(204 * scale)),
        q1_min=max(48, int(round(124 * scale))),
        q2_start=int(round(214 * scale)),
        q2_min=max(44, int(round(116 * scale))),
        sub_start=max(28, int(round(76 * scale))),
        sub_min=max(22, int(round(52 * scale))),
        gap_lines=max(20, int(round(68 * scale))),
        sub_gap=max(28, int(round(104 * scale))),
    )
    assert [ln.role for ln in lines] == ["question_primary", "question_secondary", "subtitle"]
    for ln in lines:
        assert all(
            r.baseline_y == ln.baseline_y and r.bbox[1] - r.rel_bbox[1] == ln.baseline_y
            for r in ln.runs
        )

    sub_line = lines[2]
    assert [r.text for r in sub_line.runs] == list(thumbnail_gen.DEFAULT_SUBTITLE_PILLARS)
    assert len(sub_line.separators) == 2
    # Strictly RTL non-overlapping order: right run -> dot -> middle run -> dot -> left run
    assert sub_line.runs[0].bbox[0] > sub_line.separators[0].cx > sub_line.runs[1].bbox[2]
    assert sub_line.runs[1].bbox[0] > sub_line.separators[1].cx > sub_line.runs[2].bbox[2]


# ---------------------------------------------------------------------------
# 4. Official Portraits Inventory
# ---------------------------------------------------------------------------

def test_official_portraits_inventory_present_and_high_res():
    pil_img = pytest.importorskip("PIL.Image")
    for key, filename in EXPECTED_PORTRAITS.items():
        p = PEOPLE_DIR / filename
        assert p.is_file(), f"Missing portrait for {key}: {p}"
        with pil_img.open(p) as im:
            w, h = im.size
            assert min(w, h) >= 256, f"Low-res portrait {filename}: {w}x{h}"


# ---------------------------------------------------------------------------
# 5. Wave 25H: Canonical Plate Engine, Pillow Fallback, Resolution Floor & SVG Parity
# ---------------------------------------------------------------------------

def test_canonical_plate_engine_pillow_fallback_cache_keys_and_offline(tmp_path: Path, monkeypatch):
    pil_img = pytest.importorskip("PIL.Image")
    from components import plates, shot_helpers

    assert shot_helpers.ChapterPlateEngine is plates.ChapterPlateEngine

    # Pillow-only (NumPy-free) fallback for scrim_image, make_radial_glow_image, and render_bleed_to_cache
    monkeypatch.setattr(plates, "np", None)
    sample = pil_img.new("RGB", (320, 180), (60, 80, 120))
    scrimmed = plates.scrim_image(sample, "bottom", 0.7, 0.5)
    assert scrimmed.size == (320, 180) and scrimmed.mode == "RGB"

    glow = plates.make_radial_glow_image(color=(240, 180, 41), alpha=180, size=128)
    assert glow.size == (128, 128) and glow.mode == "RGBA"

    # crop_mode + resolution in cache keys & Pillow-only render_bleed_to_cache
    src_bleed = tmp_path / "ch01" / "wave25h_bleed.jpg"
    src_bleed.parent.mkdir(parents=True, exist_ok=True)
    pil_img.new("RGB", (640, 360), (50, 75, 115)).save(src_bleed)

    eng = plates.ChapterPlateEngine("ch01", real_root=tmp_path, offline=True)
    bleed_out = eng.render_bleed_to_cache(
        "wave25h_bleed.jpg", side="right", frac=0.58, target_size=(320, 180),
    )
    assert bleed_out.is_file()
    with pil_img.open(bleed_out) as im_b:
        assert im_b.size == (320, 180) and im_b.mode == "RGB"
    k_cover_4k = eng.key("demo", "a.jpg", crop_mode="cover", size=(3840, 2160))
    k_contain_4k = eng.key("demo", "a.jpg", crop_mode="contain", size=(3840, 2160))
    k_cover_8k = eng.key("demo", "a.jpg", crop_mode="cover", size=(7680, 4320))
    assert len({k_cover_4k, k_contain_4k, k_cover_8k}) == 3

    # offline=True fails fast with FileNotFoundError and never triggers network fetch for missing asset
    def _boom(*_a, **_kw):
        raise AssertionError("Network fetch must not be called when offline=True")

    monkeypatch.setattr(media_selector, "ensure_asset", _boom)
    with pytest.raises(FileNotFoundError, match="nonexistent_wave25h_plate.jpg"):
        eng.open("nonexistent_wave25h_plate.jpg")

    # Active Manim config.pixel_width/pixel_height is respected lazily
    fake_manim = type("FakeManim", (), {"config": type("Cfg", (), {"pixel_width": 7680, "pixel_height": 4320})()})()
    monkeypatch.setitem(sys.modules, "manim", fake_manim)
    monkeypatch.delenv("MANIM_PLATE_RESOLUTION", raising=False)
    assert plates.resolve_plate_resolution(respect_manim_config=True) == (7680, 4320)


def test_media_selector_rejects_undersized_400x250_cached_thumbnail(tmp_path: Path, monkeypatch):
    pil_img = pytest.importorskip("PIL.Image")
    tiny_rel = "ch01/tiny_thumb_wave25h.jpg"
    fake_real = tmp_path / "assets" / "real"
    tiny_dest = fake_real / tiny_rel
    tiny_dest.parent.mkdir(parents=True, exist_ok=True)
    pil_img.new("RGB", (400, 250), (40, 50, 90)).save(tiny_dest)

    monkeypatch.setattr(media_selector, "REAL_DIR", fake_real)
    captured: dict[str, int] = {}

    def _fake_resolve(rel, dest, **kwargs):
        captured["min_width"] = kwargs["min_width"]
        captured["min_height"] = kwargs["min_height"]
        pil_img.new("RGB", (1920, 1080), (18, 0, 43)).save(dest)
        return {"path": rel, "width": 1920, "height": 1080, "resolution": "1920x1080", "source_type": "procedural-cinematic"}

    monkeypatch.setattr(media_selector, "resolve_aesthetic_background", _fake_resolve)
    meta = media_selector.ensure_asset(tiny_rel, fetch_remote=False)
    assert captured == {"min_width": media_selector.MIN_REMOTE_WIDTH, "min_height": media_selector.MIN_REMOTE_HEIGHT}
    assert meta["width"] >= 1600 and meta["height"] >= 900


# ---------------------------------------------------------------------------
# 6. Wave 27A: _is_native_8k, Caps, Preflight Validation & Manifest Integrity
# ---------------------------------------------------------------------------

def test_is_native_8k_and_download_caps_preserved():
    assert media_selector.MAX_IMAGE_BYTES == 25 * 1024 * 1024
    assert media_selector.MAX_IMAGE_PIXELS == 64_000_000
    assert media_selector._is_native_8k(7680, 4320) is True
    assert media_selector._is_native_8k(8256, 5504) is True
    assert media_selector._is_native_8k(7679, 4320) is False
    assert media_selector._is_native_8k(7680, 4319) is False
    assert media_selector._is_native_8k(3840, 2160) is False
    assert media_selector._is_native_8k(None, None) is False
    assert media_selector.is_metadata_clean("Porcelanosa Bank Doors", "") is False


def test_preflight_media_manifest_detects_caps_flags_porcelanosa_unused_and_live_drift(
    tmp_path: Path, monkeypatch
):
    real_dir = tmp_path / "real"
    real_dir.mkdir()
    for name in ("cap.jpg", "contradict.jpg", "porc.jpg", "dup.jpg", "unused.jpg"):
        (real_dir / name).write_bytes(b"\xff\xd8\xff\xd9")

    manifest_file = tmp_path / "media_manifest.json"
    entries = [
        {
            "path": "cap.jpg",
            "source_type": "remote",
            "source_category": "real_photo",
            "source_domain": "upload.wikimedia.org",
            "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/Cap.jpg",
            "width": 3840,
            "height": 2160,
            "source_width": 12288,
            "source_height": 8192,
            "is_4k": True,
            "is_8k": True,
            "attribution": "Wikimedia Commons (Cap.jpg)",
        },
        {
            "path": "contradict.jpg",
            "source_type": "remote",
            "source_category": "real_photo",
            "source_domain": "upload.wikimedia.org",
            "source_url": "https://upload.wikimedia.org/wikipedia/commons/thumb/a/a2/Sub.jpg/1920px-Sub.jpg",
            "width": 3840,
            "height": 2160,
            "source_width": 2880,
            "source_height": 1515,
            "is_4k": False,
            "is_8k": True,
            "attribution": "Wikimedia Commons (Sub.jpg)",
        },
        {
            "path": "porc.jpg",
            "source_type": "remote",
            "source_category": "real_photo",
            "source_domain": "upload.wikimedia.org",
            "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/a3/Porc.jpg",
            "width": 3840,
            "height": 2160,
            "source_width": 4608,
            "source_height": 3456,
            "is_4k": True,
            "is_8k": False,
            "attribution": "Wikimedia Commons (File:Porcelanosa Bank Doors.jpg)",
        },
        {
            "path": "dup.jpg",
            "source_type": "remote",
            "source_category": "real_photo",
            "source_domain": "upload.wikimedia.org",
            "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/a3/Porc.jpg",
            "width": 3840,
            "height": 2160,
            "source_width": 5184,
            "source_height": 3456,
            "is_4k": True,
            "is_8k": False,
            "attribution": "Wikimedia Commons (Clean.jpg)",
        },
        {
            "path": "unused.jpg",
            "source_type": "remote",
            "source_category": "real_photo",
            "source_domain": "upload.wikimedia.org",
            "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/a4/Unused.jpg",
            "width": 3840,
            "height": 2160,
            "source_width": 4000,
            "source_height": 2667,
            "is_4k": True,
            "is_8k": False,
            "attribution": "Wikimedia Commons (Unused.jpg)",
        },
    ]
    manifest_file.write_text(json.dumps(entries), encoding="utf-8")

    monkeypatch.setattr(
        media_selector,
        "discover_referenced_assets",
        lambda *_a, **_kw: {p: ["S01"] for p in ("cap.jpg", "contradict.jpg", "porc.jpg", "dup.jpg")},
    )
    monkeypatch.setattr(
        media_selector,
        "_fetch_live_manifest_metadata",
        lambda _recs, timeout=15: {
            "cap.jpg": {"ok": True, "status": 200, "width": 12288, "height": 8192, "size": 30 * 1024 * 1024, "error": ""},
            "dup.jpg": {"ok": True, "status": 200, "width": 4000, "height": 2667, "size": 500_000, "error": ""},
            "unused.jpg": {"ok": False, "status": 404, "width": None, "height": None, "size": None, "error": "HTTP 404"},
        },
    )

    rep = media_selector.preflight_media_manifest(
        manifest_path=manifest_file,
        real_dir=real_dir,
        verify_live=True,
        check_unused=True,
    )
    assert rep["metadata_valid"] is False
    assert rep["ready_for_real_4k"] is False
    assert "cap.jpg" in rep["cap_violation_paths"]
    assert "contradict.jpg" in rep["flag_contradiction_paths"]
    assert "contradict.jpg" in rep["false_8k_paths"]
    assert "contradict.jpg" in rep["thumb_url_paths"]
    assert "porc.jpg" in rep["denylist_violation_paths"]
    assert "dup.jpg" in rep["duplicate_url_paths"]
    assert "dup.jpg" in rep["dimension_drift_paths"]
    assert "unused.jpg" in rep["unused_paths"]
    assert "unused.jpg" in rep["live_error_paths"]


def test_committed_media_manifest_integrity_4k_8k_caps_and_no_unused():
    rep = media_selector.preflight_media_manifest(verify_live=False, check_unused=False)
    assert rep["manifest_exists"] is True
    assert rep["metadata_valid"] is True, f"Manifest metadata violations: {rep}"
    assert rep["schema_uniform"] is True, f"Manifest schema not uniform: {rep}"
    assert rep["legacy_field_paths"] == []
    assert rep["schema_drift_paths"] == []
    assert rep["false_4k_paths"] == []
    assert rep["false_8k_paths"] == []
    assert rep["flag_contradiction_paths"] == []
    assert rep["cap_violation_paths"] == []
    assert rep["denylist_violation_paths"] == []
    assert rep["duplicate_url_paths"] == []
    assert rep["thumb_url_paths"] == []
    assert rep["sub_8k_count"] == rep["total_assets"] - rep["native_8k_count"]
    rep_unused = media_selector.preflight_media_manifest(verify_live=False, check_unused=True)
    assert rep_unused["unused_paths"] == [], (
        f"Unexpected unused manifest paths: {rep_unused['unused_paths']}"
    )

    # Authentic 2:1 Central Bank of Iraq dinar banknote scans are 2840x1419..3830x1979 (above 1600x900 floor)
    iraqi_dinar_banknote_paths = {
        "ch02_04/wallet_coins.jpg",
        "ch02_04/iraqi_dinar_bundles_crop.jpg",
        "ch02_04/s21b_dinar_exchange_rate.jpg",
        "ch11_14/s101_central_bank_monetary.jpg",
    }
    assert set(rep["sub_4k_paths"]).issubset(iraqi_dinar_banknote_paths), (
        f"Unexpected sub-4K paths outside Iraqi dinar banknotes: {rep['sub_4k_paths']}"
    )
    assert rep["native_4k_count"] == rep["total_assets"] - len(rep["sub_4k_paths"])

    records = json.loads(media_selector.MANIFEST_JSON.read_text(encoding="utf-8"))
    assert len(records) == 148
    # Wave 2D: 1 identical 36-key canonical schema across all entries, zero legacy 4K fields
    key_sets = {tuple(sorted(r.keys())) for r in records}
    assert len(key_sets) == 1, f"Schema key drift detected across manifest: {len(key_sets)} distinct key-sets"
    assert next(iter(key_sets)) == tuple(sorted(media_selector.CANONICAL_MANIFEST_KEYS))
    for r in records:
        assert not any(k in r for k in ("width", "height", "is_4k")), f"Legacy 4K field in {r['path']}"
        assert r["plate_width"] == 7680 and r["plate_height"] == 4320
        assert r["resolution"] == "7680x4320"
    by_path = {r["path"]: r for r in records}
    allowed_domains = media_selector.load_allowed_domains()

    # Wave 34C-2: every manifest asset must be landscape (>= 1.25), and both cuneiform.jpg + cpu_processor.jpg
    # must be verified >=4K landscape plates ready for Wave 34D blended composite framing.
    non_landscape = [
        r["path"] for r in records
        if int(r["source_width"]) / max(1, int(r["source_height"])) < 1.25
    ]
    assert non_landscape == [], f"Non-landscape manifest assets (AR < 1.25): {non_landscape}"
    for composite_plate in ("cuneiform.jpg", "cpu_processor.jpg"):
        assert composite_plate in by_path, f"Missing required composite plate: {composite_plate}"
        c_rec = by_path[composite_plate]
        assert int(c_rec["source_width"]) >= 3840 and int(c_rec["source_height"]) >= 2160
        assert "is_4k" not in c_rec
        assert int(c_rec["source_width"]) / int(c_rec["source_height"]) >= 1.25

    for kept in ("s03_pocket_baghdad_tigris.jpg", "baghdad_clean.jpg"):
        assert kept in by_path
    for pruned in (
        "ch02_04/s16_digital_dinar_coin.jpg",
        "ch08_10/bank.jpg",
        "ch11_14/mutanabbi.jpg",
        "iraqi_dinar_bundles_crop.jpg",
        "ch02_04/delivery_boxes.jpg",
    ):
        assert pruned not in by_path

    # Wave 29B: all active replaced/upgraded entries must have 8K plate specs, allowlisted HTTPS URLs,
    # and zero foreign-currency, CERN, DELL, Russian-bank, medical-clinic, lion-motorcycle, or dark-void URLs.
    rebuilt_paths = {
        *iraqi_dinar_banknote_paths,
        "ch08_10/datacenter2.jpg",
        "ch08_10/s81d_local_card_sale.jpg",
        "ch11_14/s92b_data_governance_controls.jpg",
        "ch08_10/s78_internet_legacy_training.jpg",
        "ch11_14/s106_gtmi_core_and_total.jpg",
        "ch11_14/s93_digital_transform_hub.jpg",
        "ch08_10/office_night_fix.jpg",
        "ch08_10/s69_nine_years_limbo.jpg",
        "ch11_14/s99_market_esignature_activation.jpg",
        "ch11_14/s105_citizen_engagement_25.jpg",
        "ch08_10/univ_gate_baghdad.jpg",
    }
    forbidden_fragments = (
        "gouden_munten", "pile_of_cash", "amagill", "forex_money", "well-earned_cash",
        "exchange_money_conversion", "22370911658", "rostov-on-don", "cern_computer_center",
        "computer_keyboard_placed_on_a_black_desk", "modern_medical_office",
        "bazaar_in_erbil_02", "%d8%a8%d8%b1%d8%ac_%d8%ac%d8%a7%d9%85%d8%b9%d8%a9_%d8%a8%d8%ba%d8%af%d8%a7%d8%af",
    )
    for p in rebuilt_paths:
        rec = by_path[p]
        url = rec["source_url"]
        assert media_selector.is_url_allowed(url, allowed_domains), f"Disallowed URL for {p}: {url}"
        assert rec["plate_width"] == 7680 and rec["plate_height"] == 4320, f"Non-8K plate for {p}"
        assert int(rec["source_width"]) >= 1600 and int(rec["source_height"]) >= 900
        low_url = url.lower()
        for bad in forbidden_fragments:
            assert bad not in low_url, f"Flagged URL fragment {bad!r} still present in {p}: {url}"
        if p in iraqi_dinar_banknote_paths:
            assert "central bank of iraq" in rec["attribution"].lower()


def test_wave30h_official_2x3_portraits_and_kufam_cover_font(tmp_path: Path):
    """Wave 30H: exact 2:3 portrait framing alignment and configurable Kufam cover font."""
    from components.realmedia import (
        DEFAULT_PORTRAIT_HEIGHT,
        DEFAULT_PORTRAIT_WIDTH,
        PORTRAIT_ASPECT_RATIO,
        resolve_portrait_dimensions,
    )
    from pipeline import thumbnail_gen

    assert abs(PORTRAIT_ASPECT_RATIO - (2.0 / 3.0)) < 1e-9
    assert abs((DEFAULT_PORTRAIT_WIDTH / DEFAULT_PORTRAIT_HEIGHT) - (2.0 / 3.0)) < 1e-6

    w_def, h_def = resolve_portrait_dimensions()
    assert abs((w_def / h_def) - (2.0 / 3.0)) < 1e-6
    w_from_h, h_from_h = resolve_portrait_dimensions(height=4.5)
    assert abs(w_from_h - 3.0) < 1e-6 and abs(h_from_h - 4.5) < 1e-6
    w_from_w, h_from_w = resolve_portrait_dimensions(width=2.6)
    assert abs(w_from_w - 2.6) < 1e-6 and abs(h_from_w - 3.9) < 1e-6

    # Kufam cover font configurability: iraq-digital-govt -> Kufam; other episodes -> Noto Kufi Arabic
    assert thumbnail_gen.resolve_episode_cover_font_family("iraq-digital-govt") == "Kufam"
    spec_iq = thumbnail_gen.build_canonical_cover_spec(episode="iraq-digital-govt")
    assert spec_iq.font_family == "Kufam"

    fake_ep_dir = tmp_path / "videos" / "other-ep"
    fake_ep_dir.mkdir(parents=True)
    (fake_ep_dir / "episode.json").write_text(
        json.dumps(
            {
                "slug": "other-ep",
                "title_ar": "حلقة تجريبية",
                "output_stem": "other_ep",
                "script_filename": "script.txt",
                "chapters": [{"index": 1, "driver": "ch01.py", "scene": "Ch01Scene", "title_ar": "مقدمة"}],
                "thumbnail": {
                    "headline": "عنوان تجريبي",
                    "subtitle": "وصف فرعي",
                    "kicker": "تحليل",
                },
            }
        ),
        encoding="utf-8",
    )
    assert (
        thumbnail_gen.resolve_episode_cover_font_family("other-ep", repo_root=tmp_path)
        == thumbnail_gen.REQUIRED_FONT_FAMILY
    )

    pytest.importorskip("manim")
    from PIL import Image

    from components.cards import equalize_card_heights
    from components.realmedia import framed_portrait, framed_portrait_pair
    from components.shot_helpers import mobile_portrait_card

    p_img = tmp_path / "official_portrait_2x3.png"
    Image.new("RGB", (1024, 1536), (34, 48, 72)).save(p_img)

    card_single = framed_portrait(p_img.name, people_dir=tmp_path)
    assert abs((card_single.width / card_single.height) - (2.0 / 3.0)) < 0.02

    pair = framed_portrait_pair([p_img.name, p_img.name], people_dir=tmp_path)
    assert abs(pair[0].width - pair[1].width) < 1e-3
    assert abs(pair[0].height - pair[1].height) < 1e-3
    assert abs((pair[0].width / pair[0].height) - (2.0 / 3.0)) < 0.02

    # equalize_card_heights preserves portrait aspect ratio isotropically when target_height is given
    c_a = framed_portrait(p_img.name, width=2.4, height=None, people_dir=tmp_path)
    c_b = framed_portrait(p_img.name, width=3.0, height=None, people_dir=tmp_path)
    equalize_card_heights([c_a, c_b], target_height=4.2)
    assert abs(c_a.height - c_b.height) < 1e-3
    assert abs((c_a.width / c_a.height) - (2.0 / 3.0)) < 0.02
    assert abs((c_b.width / c_b.height) - (2.0 / 3.0)) < 0.02

    import inspect
    mob_sig = inspect.signature(mobile_portrait_card)
    assert abs((mob_sig.parameters["width"].default / mob_sig.parameters["height"].default) - (2.0 / 3.0)) < 1e-6


def test_wave32a_manifest_lock_military_domain_and_ocr_screening(tmp_path: Path, monkeypatch):
    """Wave 32A: manifest-lock fail-fast, military domain removal, and foreign-script OCR screening."""
    from pipeline import media_selector

    # 1. CURATED_REMOTE_ASSETS override table is completely removed
    assert not hasattr(media_selector, "CURATED_REMOTE_ASSETS")

    # 2. Military photo domains are absent from assets/image-source-domains.json
    domains_cfg = json.loads((REPO_ROOT / "assets" / "image-source-domains.json").read_text(encoding="utf-8"))
    allowed_domains = set(domains_cfg.get("allowed_domains", []))
    assert "www.dvidshub.net" not in allowed_domains
    assert "d1ldvf68ux039x.cloudfront.net" not in allowed_domains

    # 3. Strict manifest-lock mode fails fast without calling fetch_multidomain_4k_candidates
    fake_real = tmp_path / "assets" / "real"
    fake_real.mkdir(parents=True)
    monkeypatch.setattr(media_selector, "REAL_DIR", fake_real)
    monkeypatch.setattr(media_selector, "MANIFEST_JSON", tmp_path / "missing_manifest.json")
    monkeypatch.setattr(
        media_selector,
        "fetch_multidomain_4k_candidates",
        lambda *_a, **_kw: (_ for _ in ()).throw(AssertionError("Unvetted search must not run in manifest-lock mode")),
    )
    with pytest.raises(RuntimeError, match="Manifest-lock"):
        media_selector.ensure_asset("ch01/missing_asset.jpg", fetch_remote=True)

    # 4. Foreign-script OCR scanner rejects unapproved Latin/Cyrillic/Hebrew while allowing approved English terms
    bad_latin = media_selector.scan_ocr_foreign_text("WELCOME TO RESTAURANT EXIT")
    assert any(flag.startswith("ocr_foreign_latin:") for flag in bad_latin)

    bad_cyrillic = media_selector.scan_ocr_foreign_text("ПРОДАЖА БИЛЕТОВ")
    assert any(flag.startswith("ocr_foreign_cyrillic:") for flag in bad_cyrillic)

    bad_hebrew = media_selector.scan_ocr_foreign_text("שלום עולם")
    assert any(flag.startswith("ocr_foreign_hebrew:") for flag in bad_hebrew)

    approved_text = "WooCommerce Shopify Stripe PayPal Commercis الدفع بواسطة كي Qi Gateway ZainCash AsiaPay FIB GTMI GovTech API URL QR IQD USD"
    assert media_selector.scan_ocr_foreign_text(approved_text) == []
    assert "الدفع بواسطة كي" in media_selector.APPROVED_ENGLISH_PHRASES
    assert "pay by qi" not in media_selector.APPROVED_ENGLISH_PHRASES


def test_wave34h_canonical_arabic_title_permanently_locked():
    """Wave 34H: permanently lock the canonical Arabic video title across all episode metadata files."""
    import importlib

    from pipeline import localization_and_publish as loc

    expected_title_ar = "وزارة الاقتصاد الرقمي - حيث بدأت الكتابة، تبدأ الدولة الرقمية"
    assert len(expected_title_ar) <= 70

    ep_dir = REPO_ROOT / "videos" / "iraq-digital-govt"
    ep_json = json.loads((ep_dir / "episode.json").read_text(encoding="utf-8"))
    ep_cfg = importlib.import_module("videos.iraq-digital-govt.episode_config")
    meta_path = ep_dir / "metadata_seo.md"
    meta_text = meta_path.read_text(encoding="utf-8")
    loc_manifest = json.loads((ep_dir / "localization_manifest.json").read_text(encoding="utf-8"))
    engagement_text = (ep_dir / "engagement_kit.md").read_text(encoding="utf-8")

    assert ep_json["title_ar"] == expected_title_ar
    assert ep_cfg.CANONICAL_PRIMARY_TITLE_AR == expected_title_ar
    assert ep_cfg.LOCKED_CANONICAL_PRIMARY_TITLE_AR == expected_title_ar
    assert loc.parse_primary_title_from_metadata_seo(meta_path) == expected_title_ar
    assert meta_text.splitlines()[0].strip() == f"# حزمة النشر والـ SEO — {expected_title_ar}"
    assert loc_manifest["primary_title_ar"] == expected_title_ar
    assert f"- **الحلقة:** {expected_title_ar}" in engagement_text
    assert f"«{expected_title_ar}»" in engagement_text


# ---------------------------------------------------------------------------
# 7. Wave 2D: Uniform Manifest Schema, --strict-8k Gate, Local Hydration & 8K Upgrade
# ---------------------------------------------------------------------------

def _make_canonical_entry(
    path: str,
    *,
    source_url: str,
    source_width: int = 7680,
    source_height: int = 4320,
    content_sha256: str = "",
    file_size: int = 1024,
) -> dict:
    return media_selector.normalize_manifest_entry({
        "path": path,
        "query": "baghdad skyline sunset",
        "context_ar": "بغداد",
        "source_type": "remote",
        "source_category": "real_photo",
        "source_domain": "upload.wikimedia.org",
        "source_url": source_url,
        "license": "CC BY-SA 4.0",
        "attribution": "Wikimedia Commons (Baghdad.jpg)",
        "plate_width": 7680,
        "plate_height": 4320,
        "source_width": source_width,
        "source_height": source_height,
        "file_size": file_size,
        "content_sha256": content_sha256,
        "visual_verified": True,
        "screening_method": "visual_inspection_test",
        "subject_tag": "baghdad",
    })


def test_wave2d_preflight_strict_8k_gate_and_schema_uniformity(tmp_path: Path):
    real_dir = tmp_path / "real"
    (real_dir / "ch02_04").mkdir(parents=True)
    (real_dir / "ch05_07").mkdir(parents=True)
    for rel in ("ch02_04/native_8k.jpg", "ch05_07/sub_8k_4k.jpg"):
        (real_dir / rel).write_bytes(b"\xff\xd8\xff\xd9")

    manifest_file = tmp_path / "media_manifest.json"
    entries = [
        _make_canonical_entry(
            "ch02_04/native_8k.jpg",
            source_url="https://upload.wikimedia.org/wikipedia/commons/a/a1/Native8k.jpg",
            source_width=8192,
            source_height=5464,
        ),
        _make_canonical_entry(
            "ch05_07/sub_8k_4k.jpg",
            source_url="https://upload.wikimedia.org/wikipedia/commons/a/a2/Sub8k4k.jpg",
            source_width=4096,
            source_height=2732,
        ),
    ]
    manifest_file.write_text(json.dumps(entries), encoding="utf-8")

    # Non-strict mode: uniform schema passes metadata_valid and reports sub_8k_count
    rep_non_strict = media_selector.preflight_media_manifest(
        manifest_path=manifest_file,
        real_dir=real_dir,
        verify_live=False,
        check_unused=False,
        strict_8k=False,
    )
    assert rep_non_strict["schema_uniform"] is True
    assert rep_non_strict["metadata_valid"] is True
    assert rep_non_strict["ready_for_real_4k"] is True
    assert rep_non_strict["native_8k_count"] == 1
    assert rep_non_strict["sub_8k_count"] == 1
    assert rep_non_strict["sub_8k_paths"] == ["ch05_07/sub_8k_4k.jpg"]
    assert rep_non_strict["strict_8k_passed"] is False
    assert rep_non_strict["ready_for_native_8k"] is False

    # Strict 8K mode on full manifest fails due to ch05_07/sub_8k_4k.jpg
    rep_strict_all = media_selector.preflight_media_manifest(
        manifest_path=manifest_file,
        real_dir=real_dir,
        verify_live=False,
        check_unused=False,
        strict_8k=True,
    )
    assert rep_strict_all["strict_8k"] is True
    assert rep_strict_all["strict_8k_passed"] is False
    assert rep_strict_all["ready_for_native_8k"] is False

    # Strict 8K mode scoped to ch02_04 passes because ch02_04 is 100% native 8K
    rep_strict_ch02 = media_selector.preflight_media_manifest(
        manifest_path=manifest_file,
        real_dir=real_dir,
        verify_live=False,
        check_unused=False,
        strict_8k=True,
        chapter="ch02_04",
    )
    assert rep_strict_ch02["total_assets"] == 1
    assert rep_strict_ch02["sub_8k_count"] == 0
    assert rep_strict_ch02["strict_8k_passed"] is True
    assert rep_strict_ch02["ready_for_native_8k"] is True

    # Legacy 4K fields and key-set drift are caught by _audit_manifest_schema
    drifted = [dict(entries[0], width=3840, height=2160, is_4k=True), dict(entries[1])]
    drifted[1].pop("scrim_color")
    manifest_file.write_text(json.dumps(drifted), encoding="utf-8")
    rep_drifted = media_selector.preflight_media_manifest(
        manifest_path=manifest_file,
        real_dir=real_dir,
        verify_live=False,
        check_unused=False,
    )
    assert rep_drifted["schema_uniform"] is False
    assert rep_drifted["metadata_valid"] is False
    assert "ch02_04/native_8k.jpg" in rep_drifted["legacy_field_paths"]
    assert len(rep_drifted["schema_drift_paths"]) == 1


def test_wave2d_hydrate_local_assets_sha256_containment_and_allowlist(tmp_path: Path, monkeypatch):
    import hashlib

    real_dir = tmp_path / "real"
    real_dir.mkdir()
    good_bytes = b"\xff\xd8\xff\xe0GOOD_IMAGE_BYTES\xff\xd9"
    good_sha = hashlib.sha256(good_bytes).hexdigest()
    bad_sha = "0" * 64

    entries = [
        _make_canonical_entry(
            "ch02_04/good.jpg",
            source_url="https://upload.wikimedia.org/wikipedia/commons/a/a1/Good.jpg",
            content_sha256=good_sha,
            file_size=len(good_bytes),
        ),
        _make_canonical_entry(
            "ch02_04/bad_hash.jpg",
            source_url="https://upload.wikimedia.org/wikipedia/commons/a/a2/BadHash.jpg",
            content_sha256=bad_sha,
            file_size=len(good_bytes),
        ),
        _make_canonical_entry(
            "../escape.jpg",
            source_url="https://upload.wikimedia.org/wikipedia/commons/a/a3/Escape.jpg",
            content_sha256=good_sha,
        ),
        _make_canonical_entry(
            "ch02_04/evil_host.jpg",
            source_url="https://evil.example.com/photo.jpg",
            content_sha256=good_sha,
        ),
    ]
    manifest_file = tmp_path / "media_manifest.json"
    manifest_file.write_text(json.dumps(entries), encoding="utf-8")

    def _fake_download(_url, dest, _allowed, **_kwargs):
        Path(dest).parent.mkdir(parents=True, exist_ok=True)
        Path(dest).write_bytes(good_bytes)
        return 7680, 4320

    monkeypatch.setattr(media_selector, "download_verified_image", _fake_download)

    rep = media_selector.hydrate_local_assets(
        manifest_path=manifest_file,
        real_dir=real_dir,
        workers=1,
        normalize_manifest=False,
    )
    assert rep["ok"] is False
    assert rep["hydrated"] == 1
    assert rep["already_present"] == 0
    assert (real_dir / "ch02_04" / "good.jpg").is_file()
    assert not (real_dir / "ch02_04" / "bad_hash.jpg").exists()
    assert "ch02_04/bad_hash.jpg" in rep["sha256_mismatches"]
    assert "../escape.jpg" in rep["containment_violations"]
    assert "ch02_04/evil_host.jpg" in rep["invalid_url_paths"]

    # Second run skips already-hydrated file with matching SHA-256
    manifest_file.write_text(json.dumps([entries[0]]), encoding="utf-8")
    rep2 = media_selector.hydrate_local_assets(
        manifest_path=manifest_file,
        real_dir=real_dir,
        workers=1,
    )
    assert rep2["ok"] is True
    assert rep2["already_present"] == 1
    assert rep2["hydrated"] == 0


def test_wave2d_upgrade_chapter_to_8k_enforces_8k_floor_and_atomic_update(tmp_path: Path, monkeypatch):
    real_dir = tmp_path / "real"
    (real_dir / "ch02_04").mkdir(parents=True)
    (real_dir / "ch05_07").mkdir(parents=True)
    (real_dir / "ch02_04" / "already_8k.jpg").write_bytes(b"\xff\xd8\xff\xd9")
    (real_dir / "ch02_04" / "needs_8k.jpg").write_bytes(b"\xff\xd8\xff\xd9")
    (real_dir / "ch05_07" / "other_ch_4k.jpg").write_bytes(b"\xff\xd8\xff\xd9")

    entries = [
        _make_canonical_entry(
            "ch02_04/already_8k.jpg",
            source_url="https://upload.wikimedia.org/wikipedia/commons/a/a1/Already8k.jpg",
            source_width=8192,
            source_height=5464,
        ),
        _make_canonical_entry(
            "ch02_04/needs_8k.jpg",
            source_url="https://upload.wikimedia.org/wikipedia/commons/a/a2/Old4k.jpg",
            source_width=4096,
            source_height=2732,
        ),
        _make_canonical_entry(
            "ch05_07/other_ch_4k.jpg",
            source_url="https://upload.wikimedia.org/wikipedia/commons/a/a3/Other4k.jpg",
            source_width=4096,
            source_height=2732,
        ),
    ]
    manifest_file = tmp_path / "media_manifest.json"
    manifest_file.write_text(json.dumps(entries), encoding="utf-8")

    captured_min_dims: list[tuple[int, int]] = []

    def _fake_resolve(norm_rel, dest_path, **kwargs):
        captured_min_dims.append((kwargs["min_width"], kwargs["min_height"]))
        Path(dest_path).write_bytes(b"\xff\xd8\xff\xe0UPGRADED_8K\xff\xd9")
        return {
            "path": norm_rel,
            "source_type": "remote",
            "source_category": "real_photo",
            "source_domain": "upload.wikimedia.org",
            "source_url": "https://upload.wikimedia.org/wikipedia/commons/b/b9/New8k.jpg",
            "license": "CC BY-SA 4.0",
            "attribution": "Wikimedia Commons (New8k.jpg)",
            "source_width": 8000,
            "source_height": 5333,
            "plate_width": 7680,
            "plate_height": 4320,
            "resolution": "7680x4320",
            "is_8k": True,
            "semantic_score": 0.92,
            "ai_fallback": False,
            "screening_passed": True,
            "screening_score": 1.0,
            "screening_flags": [],
            "screening_method": "visual_inspection_test",
        }

    monkeypatch.setattr(media_selector, "resolve_aesthetic_background", _fake_resolve)

    rep = media_selector.upgrade_chapter_to_8k(
        "ch02_04",
        manifest_path=manifest_file,
        real_dir=real_dir,
        strict_8k=True,
    )
    assert rep["matched_count"] == 2
    assert rep["already_8k_count"] == 1
    assert rep["upgraded_count"] == 1
    assert rep["upgraded_paths"] == ["ch02_04/needs_8k.jpg"]
    assert rep["remaining_sub_8k_count"] == 0
    assert rep["strict_8k_passed"] is True
    assert captured_min_dims == [(7680, 4320)]

    updated = json.loads(manifest_file.read_text(encoding="utf-8"))
    by_path = {r["path"]: r for r in updated}
    assert by_path["ch02_04/needs_8k.jpg"]["is_8k"] is True
    assert by_path["ch02_04/needs_8k.jpg"]["source_width"] == 8000
    assert by_path["ch05_07/other_ch_4k.jpg"]["is_8k"] is False  # untouched other chapter
    assert len({tuple(sorted(r.keys())) for r in updated}) == 1


def test_wave2d_media_selector_subprocess_and_dead_helper_hygiene():
    import ast
    import inspect

    src = (REPO_ROOT / "pipeline" / "media_selector.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            assert all(alias.name != "subprocess" for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.module != "subprocess"
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name):
            assert node.value.id != "subprocess"

    assert not hasattr(media_selector, "validate_domain_allowlist_sync")
    preflight_loc = len(inspect.getsourcelines(media_selector.preflight_media_manifest)[0])
    assert preflight_loc < 150, f"preflight_media_manifest must stay <150 LOC, got {preflight_loc}"


def test_wave3b2_8k_scoring_wikimedia_search_fallback_and_propagation(monkeypatch):
    """Wave 3B-2: Native 8K outranks 4K/5K without 4800px cap, Wikimedia uses filew:>7679 with fallback, and min dims propagate."""
    score_4k = media_selector._score_candidate(3840, 2160, "CC-BY-SA 4.0")
    score_5k = media_selector._score_candidate(4800, 2700, "CC-BY-SA 4.0")
    score_8k = media_selector._score_candidate(7680, 4320, "CC-BY-SA 4.0")
    score_8k_plus = media_selector._score_candidate(8192, 4608, "CC-BY-SA 4.0")
    assert score_5k > score_4k > 0
    assert score_8k > score_5k + 5.0
    assert score_8k_plus > score_8k
    assert media_selector._score_candidate(4096, 2304, "CC0", min_width=7680, min_height=4320) == -1.0

    allowed = media_selector.load_allowed_domains()
    seen_params: list[dict] = []

    class _FakeResp:
        def __init__(self, payload, status_code=200):
            self._payload = payload
            self.status_code = status_code

        def json(self):
            return self._payload

    def _fake_wm_get_8k_hit(_url, _allowed, *, params=None, **_kw):
        seen_params.append(dict(params or {}))
        return _FakeResp({
            "query": {
                "pages": {
                    "1": {
                        "title": "File:Baghdad_skyline_8k.jpg",
                        "imageinfo": [{
                            "mime": "image/jpeg",
                            "width": 8000,
                            "height": 4500,
                            "url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/Baghdad_skyline_8k.jpg",
                            "extmetadata": {
                                "LicenseShortName": {"value": "CC BY-SA 4.0"},
                                "Artist": {"value": "Photographer"},
                                "ImageDescription": {"value": "Baghdad skyline panorama"},
                                "Categories": {"value": "Baghdad"},
                            },
                        }],
                    }
                }
            }
        })

    monkeypatch.setattr(media_selector, "_safe_http_get", _fake_wm_get_8k_hit)
    hits_8k = media_selector.fetch_wikimedia_candidates(
        "Baghdad skyline", allowed, min_width=7680, min_height=4320
    )
    assert len(hits_8k) == 1
    assert hits_8k[0]["is_8k"] is True
    assert hits_8k[0]["width"] == 8000
    assert "filew:>7679" in seen_params[0]["gsrsearch"]
    assert seen_params[0]["gsrlimit"] >= 30

    # Fallback when 8K-filtered search returns zero hits
    seen_params.clear()
    call_idx = {"n": 0}

    def _fake_wm_get_fallback(_url, _allowed, *, params=None, **_kw):
        seen_params.append(dict(params or {}))
        call_idx["n"] += 1
        if call_idx["n"] == 1:
            return _FakeResp({"query": {"pages": {}}})
        return _FakeResp({
            "query": {
                "pages": {
                    "2": {
                        "title": "File:Baghdad_skyline_4k.jpg",
                        "imageinfo": [{
                            "mime": "image/jpeg",
                            "width": 4096,
                            "height": 2304,
                            "url": "https://upload.wikimedia.org/wikipedia/commons/b/b2/Baghdad_skyline_4k.jpg",
                            "extmetadata": {
                                "LicenseShortName": {"value": "CC BY-SA 4.0"},
                                "Artist": {"value": "Photographer"},
                                "ImageDescription": {"value": "Baghdad skyline view"},
                                "Categories": {"value": "Baghdad"},
                            },
                        }],
                    }
                }
            }
        })

    monkeypatch.setattr(media_selector, "_safe_http_get", _fake_wm_get_fallback)
    fb_hits = media_selector.fetch_wikimedia_candidates(
        "Baghdad skyline", allowed, min_width=7680, min_height=4320
    )
    assert len(seen_params) == 2
    assert "filew:>7679" in seen_params[0]["gsrsearch"]
    assert "filew:>" not in seen_params[1]["gsrsearch"]
    assert len(fb_hits) == 1
    assert fb_hits[0]["is_4k"] is True
    assert fb_hits[0]["is_8k"] is False

    # Verify fetch_multidomain_4k_candidates ranks native 8K strictly above 4K and propagates min_width/min_height
    captured_wm_dims: list[tuple[int, int]] = []

    def _stub_wm(_q, _allowed, timeout=8, min_width=3840, min_height=2160):
        captured_wm_dims.append((min_width, min_height))
        return [
            {
                "url": "https://upload.wikimedia.org/wikipedia/commons/c/c1/Baghdad_skyline_4k.jpg",
                "source_domain": "upload.wikimedia.org",
                "license": "CC0",
                "attribution": "Test",
                "title": "Baghdad skyline",
                "description": "Baghdad skyline",
                "categories": "Baghdad",
                "width": 4096,
                "height": 2304,
                "is_4k": True,
                "is_8k": False,
            },
            {
                "url": "https://upload.wikimedia.org/wikipedia/commons/c/c2/Baghdad_skyline_8k.jpg",
                "source_domain": "upload.wikimedia.org",
                "license": "CC0",
                "attribution": "Test",
                "title": "Baghdad skyline",
                "description": "Baghdad skyline",
                "categories": "Baghdad",
                "width": 7680,
                "height": 4320,
                "is_4k": True,
                "is_8k": True,
            },
        ]

    monkeypatch.setattr(media_selector, "fetch_wikimedia_candidates", _stub_wm)
    for fn_name in (
        "fetch_openverse_candidates",
        "fetch_loc_candidates",
        "fetch_nasa_candidates",
        "fetch_metmuseum_candidates",
        "fetch_wellcome_candidates",
        "fetch_archive_org_candidates",
    ):
        monkeypatch.setattr(media_selector, fn_name, lambda *_a, **_kw: [])

    ranked_all = media_selector.fetch_multidomain_4k_candidates("Baghdad skyline", allowed)
    assert len(ranked_all) == 2
    assert ranked_all[0]["is_8k"] is True
    assert ranked_all[0]["width"] == 7680

    ranked_8k_only = media_selector.fetch_multidomain_4k_candidates(
        "Baghdad skyline", allowed, min_width=7680, min_height=4320
    )
    assert captured_wm_dims[-1] == (7680, 4320)
    assert len(ranked_8k_only) == 1
    assert ranked_8k_only[0]["is_8k"] is True


def test_wave31b_rebuilt_multidomain_fetchers_and_allowlist_contract(monkeypatch):
    """Wave 31B: Rebuilt Met, Wellcome IIIF, and Archive.org fetchers use real APIs and broken fetchers are deleted."""
    allowed = media_selector.load_allowed_domains()

    # Broken/non-API fetchers must be deleted and their domains removed from allowlist
    for deleted_fn in (
        "fetch_stocksnap_candidates",
        "fetch_noaa_candidates",
        "fetch_usgs_candidates",
        "fetch_nypl_candidates",
    ):
        assert not hasattr(media_selector, deleted_fn), f"Broken fetcher {deleted_fn} must be removed"
    for removed_host in ("stocksnap.io", "www.noaa.gov", "www.usgs.gov", "digitalcollections.nypl.org"):
        assert removed_host not in allowed, f"Dead host {removed_host} must be removed from allowlist"
    for required_host in (
        "collectionapi.metmuseum.org",
        "images.metmuseum.org",
        "api.wellcomecollection.org",
        "iiif.wellcomecollection.org",
        "archive.org",
    ):
        assert required_host in allowed, f"Required API/image host {required_host} missing from allowlist"

    class _FakeResp:
        def __init__(self, payload, status_code=200):
            self._payload = payload
            self.status_code = status_code

        def json(self):
            return self._payload

    def _fake_http_get(url, _allowed, **_kw):
        if "collectionapi.metmuseum.org/public/collection/v1/search" in url:
            return _FakeResp({"objectIDs": [42]})
        if "collectionapi.metmuseum.org/public/collection/v1/objects/42" in url:
            return _FakeResp({
                "isPublicDomain": True,
                "primaryImage": "https://images.metmuseum.org/CRDImages/an/original/baghdad_tablet.jpg",
                "title": "Mesopotamian cuneiform tablet",
                "artistDisplayName": "Ancient Scribe",
                "department": "Ancient Near Eastern Art",
                "width": 4000,
                "height": 2600,
            })
        if "api.wellcomecollection.org/catalogue/v2/images" in url:
            return _FakeResp({
                "results": [{
                    "id": "w123",
                    "source": {
                        "title": "Baghdad medical research archive",
                        "contributors": [{"agent": {"label": "Wellcome Archivist"}}],
                    },
                    "locations": [{
                        "url": "https://iiif.wellcomecollection.org/image/V0012345/info.json",
                        "license": {"label": "CC-BY 4.0"},
                    }],
                    "thumbnail": {
                        "url": "https://iiif.wellcomecollection.org/image/V0012345/full/300,/0/default.jpg",
                    },
                }]
            })
        if "archive.org/advancedsearch.php" in url:
            return _FakeResp({
                "response": {
                    "docs": [{
                        "identifier": "baghdad-skyline-pd",
                        "title": "Baghdad skyline archive photo",
                        "description": "Public domain Baghdad view",
                        "creator": "Archivist",
                        "licenseurl": "https://creativecommons.org/publicdomain/zero/1.0/",
                    }]
                }
            })
        if "archive.org/metadata/baghdad-skyline-pd" in url:
            return _FakeResp({
                "files": [
                    {"name": "baghdad-skyline-pd_thumb.jpg", "format": "JPEG Thumb", "size": "12000"},
                    {"name": "baghdad_skyline_full.jpg", "format": "JPEG", "size": "4500000", "width": "7680", "height": "4320"},
                ]
            })
        return _FakeResp({}, status_code=404)

    monkeypatch.setattr(media_selector, "_safe_http_get", _fake_http_get)

    fetchers = [
        (media_selector.fetch_metmuseum_candidates, "images.metmuseum.org"),
        (media_selector.fetch_wellcome_candidates, "iiif.wellcomecollection.org"),
        (media_selector.fetch_archive_org_candidates, "archive.org"),
    ]
    for fn, expected_domain in fetchers:
        cands = fn("Baghdad", allowed, timeout=5)
        assert len(cands) == 1, f"{fn.__name__} returned {cands}"
        assert cands[0]["source_domain"] == expected_domain
        assert media_selector.is_url_allowed(cands[0]["url"], allowed)
        assert "/services/img/" not in cands[0]["url"]
        # Disallowed allowlist must return empty list
        assert fn("Baghdad", set(), timeout=5) == []

    # Wellcome must emit IIIF full/max URL; Archive.org must emit /download/ URL
    w_cand = media_selector.fetch_wellcome_candidates("Baghdad", allowed, timeout=5)[0]
    assert w_cand["url"].endswith("/full/max/0/default.jpg")
    a_cand = media_selector.fetch_archive_org_candidates("Baghdad", allowed, timeout=5)[0]
    assert a_cand["url"] == "https://archive.org/download/baghdad-skyline-pd/baghdad_skyline_full.jpg"

    # Verify wiring in fetch_multidomain_4k_candidates returns candidates from the rebuilt domains
    for existing_fn in (
        "fetch_wikimedia_candidates",
        "fetch_openverse_candidates",
        "fetch_loc_candidates",
        "fetch_nasa_candidates",
    ):
        monkeypatch.setattr(media_selector, existing_fn, lambda *_a, **_kw: [])

    combined = media_selector.fetch_multidomain_4k_candidates("Baghdad", allowed, timeout=5)
    found_domains = {c["source_domain"] for c in combined}
    assert "archive.org" in found_domains
    assert "images.metmuseum.org" in found_domains
    assert "iiif.wellcomecollection.org" in found_domains
    assert combined[0]["source_domain"] == "archive.org"  # 7680x4320 native 8K ranks first


def test_wave3b2_resolve_aesthetic_background_persists_screening_telemetry_and_propagates_8k(
    tmp_path: Path, monkeypatch
):
    """Wave 3B-2: resolve_aesthetic_background persists non-empty screening_method/notes and forwards min_width/min_height."""
    captured_search_dims: list[tuple[int, int]] = []

    def _fake_multidomain(_q, _allowed, **kwargs):
        captured_search_dims.append((kwargs.get("min_width"), kwargs.get("min_height")))
        return [{
            "url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/Baghdad_8k.jpg",
            "source_domain": "upload.wikimedia.org",
            "license": "CC BY-SA 4.0",
            "attribution": "Wikimedia Commons (Baghdad_8k.jpg)",
            "title": "Baghdad skyline",
            "description": "Baghdad skyline",
            "categories": "Baghdad",
            "width": 7680,
            "height": 4320,
            "is_4k": True,
            "is_8k": True,
            "semantic_score": 0.91,
        }]

    def _fake_download(_url, dest_path, _allowed, **_kwargs):
        Path(dest_path).parent.mkdir(parents=True, exist_ok=True)
        Path(dest_path).write_bytes(b"\xff\xd8\xff\xd9")
        return 7680, 4320, {
            "passed": True,
            "score": 0.985,
            "flags": [],
            "ocr_used": True,
            "metrics": {"corner_risk": 0.01, "diag_risk": 0.0},
        }

    monkeypatch.setattr(media_selector, "fetch_multidomain_4k_candidates", _fake_multidomain)
    monkeypatch.setattr(media_selector, "download_verified_image", _fake_download)

    dest = tmp_path / "baghdad_clean.jpg"
    meta = media_selector.resolve_aesthetic_background(
        "baghdad_clean.jpg",
        dest,
        fetch_remote=True,
        check_aesthetic_harmony=False,
        min_width=7680,
        min_height=4320,
    )
    assert captured_search_dims == [(7680, 4320)]
    assert meta["screening_passed"] is True
    assert meta["screening_method"] == "automated_visual_ocr"
    assert "score=0.9850" in meta["screening_notes"]
    assert "ocr_used=True" in meta["screening_notes"]
    assert "flags=none" in meta["screening_notes"]

    # Heuristic-only path (ocr_used=False) also produces non-empty method/notes
    method_h, notes_h = media_selector._build_screening_telemetry({
        "passed": True,
        "score": 1.0,
        "flags": [],
        "ocr_used": False,
        "metrics": {"corner_risk": 0.0, "diag_risk": 0.0},
    })
    assert method_h == "automated_visual_heuristic"
    assert "ocr_used=False" in notes_h


def test_wave3b2_root_alias_unmasked_and_shot_photo_diversity_audit(tmp_path: Path, monkeypatch):
    """Wave 3B-2: Unused root manifest entry is not masked by subdir basename, and audit_shot_photo_diversity tracks reuse."""
    real_dir = tmp_path / "real"
    (real_dir / "ch02_04").mkdir(parents=True)
    (real_dir / "ch02_04" / "shared.jpg").write_bytes(b"\xff\xd8\xff\xd9")
    (real_dir / "shared.jpg").write_bytes(b"\xff\xd8\xff\xd9")

    manifest_file = tmp_path / "media_manifest.json"
    entries = [
        _make_canonical_entry(
            "ch02_04/shared.jpg",
            source_url="https://upload.wikimedia.org/wikipedia/commons/a/a1/SharedSub.jpg",
        ),
        _make_canonical_entry(
            "shared.jpg",
            source_url="https://upload.wikimedia.org/wikipedia/commons/a/a2/SharedRoot.jpg",
        ),
    ]
    manifest_file.write_text(json.dumps(entries), encoding="utf-8")

    monkeypatch.setattr(
        media_selector,
        "discover_referenced_assets",
        lambda *_a, **_kw: {"ch02_04/shared.jpg": ["S01"]},
    )
    rep = media_selector.preflight_media_manifest(
        manifest_path=manifest_file,
        real_dir=real_dir,
        verify_live=False,
        check_unused=True,
    )
    assert rep["unused_paths"] == ["shared.jpg"]
    assert rep["metadata_valid"] is False

    # Synthetic episode chapters to test audit_shot_photo_diversity()
    ep_root = tmp_path / "repo"
    ch_dir = ep_root / "videos" / "test-ep" / "chapters"
    ch_dir.mkdir(parents=True)
    (ch_dir / "shots01_a.py").write_text(
        'class S01:\n    p = "a.jpg"\nclass S02:\n    p = "shared.jpg"\n',
        encoding="utf-8",
    )
    (ch_dir / "shots02_b.py").write_text(
        'class S03:\n    p = "shared.jpg"\nclass S04:\n    p = "b.jpg"\n',
        encoding="utf-8",
    )
    div = media_selector.audit_shot_photo_diversity("test-ep", repo_root=ep_root, min_diversity_ratio=0.90)
    assert div["total_shots"] == 4
    assert div["total_photo_usages"] == 4
    assert div["unique_photos"] == 3
    assert div["unique_photo_diversity_ratio"] == 0.75
    assert div["passed"] is False
    assert div["cross_chapter_reuse_count"] == 1
    assert "shared.jpg" in div["cross_chapter_reused_photos"]
    assert div["cross_chapter_reused_photos"]["shared.jpg"]["chapters"] == ["shots01_a", "shots02_b"]

    # When unique ratio >= 0.90, audit passes
    (ch_dir / "shots02_b.py").write_text(
        'class S03:\n    p = "c.jpg"\nclass S04:\n    p = "b.jpg"\n',
        encoding="utf-8",
    )
    div_ok = media_selector.audit_shot_photo_diversity("test-ep", repo_root=ep_root, min_diversity_ratio=0.90)
    assert div_ok["unique_photo_diversity_ratio"] == 1.0
    assert div_ok["cross_chapter_reuse_count"] == 0
    assert div_ok["passed"] is True


def test_wave3b2_preflight_unhydrated_checkout_and_manifest_only_mode(tmp_path: Path, monkeypatch):
    """Wave 3B-2: --preflight cleanly separates manifest validity from local disk hydration via --manifest-only."""
    missing_real_dir = tmp_path / "nonexistent_real"
    manifest_file = tmp_path / "media_manifest.json"
    entries = [
        _make_canonical_entry(
            "ch02_04/native_8k.jpg",
            source_url="https://upload.wikimedia.org/wikipedia/commons/a/a1/Native8k.jpg",
            source_width=8192,
            source_height=5464,
        ),
    ]
    manifest_file.write_text(json.dumps(entries), encoding="utf-8")

    # Default mode on unhydrated checkout reports hydration_status="unhydrated" while manifest_4k_ready=True
    rep_unhydrated = media_selector.preflight_media_manifest(
        manifest_path=manifest_file,
        real_dir=missing_real_dir,
        verify_live=False,
        check_unused=False,
        manifest_only=False,
    )
    assert rep_unhydrated["metadata_valid"] is True
    assert rep_unhydrated["manifest_4k_ready"] is True
    assert rep_unhydrated["manifest_8k_ready"] is True
    assert rep_unhydrated["local_assets_dir_exists"] is False
    assert rep_unhydrated["local_hydrated"] is False
    assert rep_unhydrated["hydration_status"] == "unhydrated"
    assert rep_unhydrated["missing_files_count"] == 1
    assert rep_unhydrated["ready_for_real_4k"] is False

    # Manifest-only mode passes cleanly on unhydrated checkout
    rep_manifest_only = media_selector.preflight_media_manifest(
        manifest_path=manifest_file,
        real_dir=missing_real_dir,
        verify_live=False,
        check_unused=False,
        manifest_only=True,
    )
    assert rep_manifest_only["manifest_only"] is True
    assert rep_manifest_only["hydration_status"] == "skipped_manifest_only"
    assert rep_manifest_only["missing_files"] == []
    assert rep_manifest_only["metadata_valid"] is True
    assert rep_manifest_only["ready_for_real_4k"] is True
    assert rep_manifest_only["ready_for_native_8k"] is True

    # CLI --preflight --manifest-only exits cleanly (no SystemExit)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "media_selector.py",
            "--preflight",
            "--manifest-only",
            "--no-check-unused",
            "--manifest",
            str(manifest_file),
            "--real-dir",
            str(missing_real_dir),
        ],
    )
    media_selector.main()


def test_wave3c_photo_diversity_gate_zero_cross_chapter_and_headless_wikimedia(monkeypatch):
    """Wave 3C: Episode achieves >=95% unique photo diversity with 0 cross-chapter reuse, and Wikimedia search works headless without requests."""
    div = media_selector.audit_shot_photo_diversity(min_diversity_ratio=0.95)
    assert div["unique_photo_diversity_ratio"] >= 0.95, f"Diversity below 95%: {div}"
    assert div["cross_chapter_reuse_count"] == 0, f"Cross-chapter reuse found: {div['cross_chapter_reused_photos']}"
    assert div["passed"] is True

    rep = media_selector.preflight_media_manifest(verify_live=False, check_unused=True, manifest_only=True)
    assert rep["metadata_valid"] is True
    assert rep["unused_paths"] == []
    assert rep["diversity_passed"] is True
    assert rep["photo_diversity"]["cross_chapter_reuse_count"] == 0

    # Verify S03Pocket no longer uses the UN Conference Room XIX plate (ch02_04/delivery_boxes.jpg)
    s01_src = (REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters" / "shots01_opening.py").read_text(encoding="utf-8")
    assert "delivery_boxes.jpg" not in s01_src
    assert "s03_pocket_baghdad_tigris.jpg" in s01_src

    # Verify fetch_wikimedia_candidates works when _safe_http_get is monkeypatched even if requests is absent
    monkeypatch.setitem(sys.modules, "requests", None)

    class _Resp:
        status_code = 200

        def json(self):
            return {
                "query": {
                    "pages": {
                        "1": {
                            "title": "File:Baghdad_tigris_headless.jpg",
                            "imageinfo": [{
                                "mime": "image/jpeg",
                                "width": 5000,
                                "height": 3000,
                                "url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/Baghdad_tigris_headless.jpg",
                                "extmetadata": {
                                    "LicenseShortName": {"value": "CC BY-SA 4.0"},
                                    "Artist": {"value": "Photographer"},
                                    "ImageDescription": {"value": "Baghdad Tigris river skyline"},
                                    "Categories": {"value": "Baghdad"},
                                },
                            }],
                        }
                    }
                }
            }

    monkeypatch.setattr(media_selector, "_safe_http_get", lambda *a, **k: _Resp())
    hits = media_selector.fetch_wikimedia_candidates("Baghdad Tigris", media_selector.load_allowed_domains())
    assert len(hits) == 1
    assert hits[0]["width"] == 5000


def test_wave4a2_cultural_signage_screening_ch12_replacements_and_native_8k_manifest():
    """Wave 31B: Cultural/signage denylist & OCR hardening, schema v3, Ch12 replacements, and 148-entry remediated manifest."""
    assert media_selector.SCREENING_SCHEMA_VERSION == 3

    # Metadata denylist rejects churches, bell towers, crucifixes, Western coats of arms,
    # Latin inscriptions, political campaign posters (including عزم وبناء), and empty chairs.
    rejected_metadata = [
        "Historic church bell tower with crucifix in city square",
        "Gothic cathedral steeple overlooking town",
        "Western heraldic coat of arms above arched hall",
        "Stone plaque with Latin inscription IN MEMORIAM",
        "Political campaign poster عزم وبناء on street billboard",
        "Election billboard vote for candidate",
        "Empty dining chairs around wooden table",
        "Chairs in a meeting room (Unsplash)",
        "Conference room behind glass (Unsplash)",
    ]
    for sample in rejected_metadata:
        assert media_selector.is_metadata_clean(sample, "") is False, f"Expected rejection for: {sample}"

    # Clean Iraqi civic / institutional metadata still passes
    assert media_selector.is_metadata_clean(
        "Baghdad Tigris riverfront skyline at night",
        "Public domain photograph of Baghdad Iraq",
    ) is True

    # OCR screening rejects Latin inscriptions, coats of arms, church bell towers, and عزم وبناء
    for ocr_sample in (
        "IN MEMORIAM 1920",
        "ANNO DOMINI",
        "Coat of Arms",
        "Bell Tower",
        "Crucifix",
        "عزم وبناء",
        "Election Billboard",
    ):
        flags = media_selector.scan_ocr_foreign_text(ocr_sample)
        assert any(f.startswith("ocr_watermark:") for f in flags), (
            f"OCR_FORBIDDEN_RE failed to flag {ocr_sample!r}: {flags}"
        )

    # All 4 replaced Chapter 12 plates must be schema v3, clean metadata, and not old defective URLs
    records = json.loads(media_selector.MANIFEST_JSON.read_text(encoding="utf-8"))
    by_path = {r["path"]: r for r in records}
    old_defective_fragments = (
        "chairs_in_a_meeting_room",
        "conference_room_behind_glass",
        "2013_street_baghdad_iraq_8559351701",
        "%d8%b3%d8%a7%d8%b9%d8%a9_%d8%a7%d9%84%d9%82%d8%b4%d9%84%d8%a9",
    )
    ch12_replaced = (
        "ch11_14/pexels_7968067.jpg",
        "ch11_14/pexels_3778622.jpg",
        "ch11_14/s100_competitor_not_unifier.jpg",
        "ch11_14/s101_central_bank_monetary.jpg",
    )
    for rel in ch12_replaced:
        rec = by_path[rel]
        assert rec["screening_schema_version"] == 3
        assert not str(rec.get("screening_method", "")).startswith("automated_")
        assert media_selector.is_metadata_clean(rec.get("attribution", ""), url=rec["source_url"]) is True
        low_url = rec["source_url"].lower()
        for frag in old_defective_fragments:
            assert frag not in low_url, f"Old defective URL fragment {frag!r} still in {rel}"

    # Zero automated_* screening_method entries across the entire 148-entry manifest
    automated_entries = [
        r["path"] for r in records
        if str(r.get("screening_method", "")).strip().lower().startswith("automated_")
    ]
    assert automated_entries == [], f"Unexpected automated_* manifest entries: {automated_entries}"

    # Full manifest preflight passes at 148 active assets with zero unused paths and high photo diversity
    rep = media_selector.preflight_media_manifest(
        verify_live=False, check_unused=True, manifest_only=True
    )
    assert rep["metadata_valid"] is True
    assert rep["manifest_4k_ready"] is True
    assert rep["total_assets"] == 148
    assert rep["unused_paths"] == []
    assert rep["invalid_provenance_paths"] == []
    assert rep["photo_diversity"]["cross_chapter_reuse_count"] == 0
    assert rep["photo_diversity"]["unique_photo_diversity_ratio"] >= 0.95


def test_wave31b_discover_referenced_assets_classdef_only(tmp_path: Path, monkeypatch):
    """Wave 31B: discover_referenced_assets() scopes to ast.ClassDef only, ignoring uncalled module-level legacy stubs."""
    ep_dir = tmp_path / "videos" / "test-ep"
    ch_dir = ep_dir / "chapters"
    ch_dir.mkdir(parents=True)
    (ch_dir / "shots01_opening.py").write_text(
        'def _legacy_uncalled_stub():\n'
        '    return (plate("dead_plate_1.jpg"), bg("ch02_04/dead_plate_2.jpg"))\n'
        '\n'
        'class S01Active(ShotScene):\n'
        '    def construct(self):\n'
        '        return bg("ch02_04/active_plate.jpg")\n',
        encoding="utf-8",
    )
    monkeypatch.setattr(media_selector, "REPO_ROOT", tmp_path)
    refs = media_selector.discover_referenced_assets("test-ep")
    assert "ch02_04/active_plate.jpg" in refs
    assert "dead_plate_1.jpg" not in refs
    assert "ch02_04/dead_plate_2.jpg" not in refs


def test_wave31b_provenance_ban_automated_and_empty_screening_method(tmp_path: Path):
    """Wave 31B: Both preflight_media_manifest and qc_local ban visual_verified=True with automated_* or empty screening_method."""
    import pipeline.qc_local as qc_local

    manifest_file = tmp_path / "media_manifest.json"
    bad_entries = [
        _make_canonical_entry(
            "ch02_04/auto_bad.jpg",
            source_url="https://upload.wikimedia.org/wikipedia/commons/a/a1/Baghdad_Auto.jpg",
            source_width=4096,
            source_height=2304,
            content_sha256="1" * 64,
        ),
        _make_canonical_entry(
            "ch02_04/empty_bad.jpg",
            source_url="https://upload.wikimedia.org/wikipedia/commons/a/a2/Baghdad_Empty.jpg",
            source_width=4096,
            source_height=2304,
            content_sha256="2" * 64,
        ),
    ]
    bad_entries[0]["screening_method"] = "automated_metadata_verified_wave4a2"
    bad_entries[1]["screening_method"] = ""
    manifest_file.write_text(json.dumps(bad_entries), encoding="utf-8")

    rep = media_selector.preflight_media_manifest(
        manifest_path=manifest_file,
        real_dir=tmp_path / "real",
        verify_live=False,
        check_unused=False,
        manifest_only=True,
    )
    assert rep["metadata_valid"] is False
    assert set(rep["invalid_provenance_paths"]) == {"ch02_04/auto_bad.jpg", "ch02_04/empty_bad.jpg"}

    qc_rep = qc_local.check_media_manifest_native_resolution(manifest_file, require_provenance=True)
    assert qc_rep["ok"] is False
    assert any("automated_metadata_verified_wave4a2" in v for v in qc_rep["violations"])
    assert any("empty_bad.jpg" in v for v in qc_rep["violations"])


def test_wave31b_geographic_and_editorial_denylist_hardening():
    """Wave 31B: Geographic mismatch check rejects foreign cities on Iraqi/MENA queries and expanded denylist blocks bad scenes."""
    # Expanded editorial denylist
    for bad_meta in (
        "Pensacola Flea Market stalls outdoor",
        "Street protest demonstration march",
        "University dining hall cafeteria tables",
        "No Trespassing warning sign on fence",
        "Al-Kadhimiya Mosque shrine golden dome",
    ):
        assert media_selector.is_metadata_clean(bad_meta, "") is False, f"Expected denylist rejection: {bad_meta}"

    # Geographic mismatch in score_candidate_relevance
    for foreign_title in (
        "Taipei 101 skyline tower at dusk",
        "Toronto CN Tower night panorama",
        "Boston financial district harbor skyline",
        "Hong Kong Victoria Harbour skyscrapers",
        "Tokyo financial district skyline at night",
    ):
        cand = {
            "title": foreign_title,
            "description": "Modern skyscraper district",
            "categories": "Cityscapes",
            "width": 7680,
            "height": 4320,
        }
        res = media_selector.score_candidate_relevance(
            "Baghdad Iraq government finance skyline", cand
        )
        assert res["accepted"] is False, f"Expected geographic mismatch rejection for {foreign_title!r}, got {res}"
        assert any(
            ("geo" in r or "editorial_denylist" in r) for r in res["rejection_reasons"]
        ), f"Unexpected reasons: {res['rejection_reasons']}"


def test_wave31b_same_series_wikimedia_reuse_limit(tmp_path: Path):
    """Wave 31B: qc_local flags >2 plates sharing the same Wikimedia Commons photo series stem."""
    import pipeline.qc_local as qc_local

    manifest_file = tmp_path / "media_manifest.json"
    entries = [
        _make_canonical_entry(
            f"ch05_07/oil_{i}.jpg",
            source_url=f"https://upload.wikimedia.org/wikipedia/commons/a/a{i}/Ministry_of_Oil_Baghdad_0{i}.jpg",
            source_width=4096,
            source_height=2304,
            content_sha256=str(i) * 64,
        )
        for i in (1, 2, 3)
    ]
    manifest_file.write_text(json.dumps(entries), encoding="utf-8")

    qc_fail = qc_local.check_media_manifest_native_resolution(manifest_file, require_provenance=True)
    assert qc_fail["ok"] is False
    assert any("series reuse" in v for v in qc_fail["violations"])

    # Keeping only 2 from the same series passes cleanly
    manifest_file.write_text(json.dumps(entries[:2]), encoding="utf-8")
    qc_ok = qc_local.check_media_manifest_native_resolution(manifest_file, require_provenance=True)
    assert qc_ok["ok"] is True, f"Unexpected violations: {qc_ok['violations']}"
    assert qc_ok["violations"] == []








