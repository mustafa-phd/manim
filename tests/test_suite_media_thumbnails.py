"""Consolidated Domain Suite: Media Sourcing, Domain Allowlist (JSON-only), Thumbnails & Portraits."""
from __future__ import annotations

import ast
import copy
import hashlib
import io
import json
import sys
import types
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from conftest import FakeHttpResponse, make_jpeg_bytes, make_manifest_entry as _conftest_make_manifest_entry  # noqa: E402


def make_manifest_entry(path: str = "baghdad_clean.jpg", *, canonical: bool = False, **overrides) -> dict:
    if canonical and "screening_method" not in overrides:
        overrides["screening_method"] = "vision_ocr_verified_v8"
    return _conftest_make_manifest_entry(path, canonical=canonical, **overrides)
from pipeline import media_selector, qc_local, thumbnail_gen  # noqa: E402
from pipeline.common import read_png_dimensions, safe_open_image  # noqa: E402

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

def test_json_only_domain_allowlist_and_no_legacy_cover_plates(repo_ast_cache):
    assert not (REPO_ROOT / "assets" / "cover_plates").exists()
    assert not (REPO_ROOT / "assets" / "image-source-domains.txt").exists()
    assert ALLOWLIST_JSON.is_file()
    payload = repo_ast_cache.get_json(ALLOWLIST_JSON)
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


@pytest.mark.requires_pil
def test_thumbnail_spec_validation_terminology_and_word_budget():
    spec = thumbnail_gen.build_canonical_cover_spec()
    spec.validate()
    # Forbidden 'غوغل' rejected
    bad_google = thumbnail_gen.ThumbnailSpec(variant_id="bad", question_primary="خدمات غوغل", question_secondary="في العراق")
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


def test_shipped_covers_two_cover_rule_and_dimensions():
    """Pure-Python: shipped thumbnails obey two-cover rule, <=2 MiB cap, and exact 4K/1080p PNG dimensions."""
    yt_4k, yt_jpg, fb_1080, manifest_path = (
        THUMBS_DIR / "youtube_4k.png",
        THUMBS_DIR / "youtube_upload.jpg",
        THUMBS_DIR / "facebook_1080p.png",
        THUMBS_DIR / "manifest.json",
    )
    for p in (yt_4k, fb_1080, manifest_path):
        assert p.is_file(), f"Missing shipped cover asset: {p}"
    assert not yt_jpg.exists()
    image_exts = {".png", ".jpg", ".jpeg", ".webp"}
    shipped_images = {p.name for p in THUMBS_DIR.iterdir() if p.is_file() and p.suffix.lower() in image_exts}
    assert shipped_images == {"youtube_4k.png", "facebook_1080p.png"}
    assert thumbnail_gen.build_canonical_cover_spec(profile="youtube-4k").upload_output_path is None
    assert yt_4k.stat().st_size <= min(2_097_152, thumbnail_gen.YOUTUBE_MAX_UPLOAD_BYTES)
    assert read_png_dimensions(yt_4k) == (3840, 2160)
    assert read_png_dimensions(fb_1080) == (1920, 1080)


@pytest.mark.requires_pil
@pytest.mark.requires_numpy
@pytest.mark.parametrize(("cover_name", "exp_size"), [("youtube_4k.png", (3840, 2160)), ("facebook_1080p.png", (1920, 1080))])
def test_shipped_covers_emblem_tricolor_geometry(pil_image, np_mod, cover_name: str, exp_size: tuple[int, int]):
    """Pixel-level check that shipped 4K/1080p covers have balanced emblem margins above the tricolor bar."""
    cover_path = THUMBS_DIR / cover_name
    with pil_image.open(cover_path) as im:
        assert im.size == exp_size
        arr = np_mod.asarray(im.convert("RGB"))
    h, w, _ = arr.shape
    usable_h = h - thumbnail_gen.compute_tricolor_bar_height(h)
    right_half = arr[:usable_h, int(w * 0.50):]
    ys, _xs = np_mod.where((right_half[:, :, 0] > 245) & (right_half[:, :, 1] > 245) & (right_half[:, :, 2] > 245))
    assert ys.size > 0, f"White Ministry emblem card not detected in {cover_path.name}"
    top_r, bot_r = int(ys.min()) / float(h), (usable_h - (int(ys.max()) + 1)) / float(h)
    assert abs(top_r - bot_r) <= 0.03 and bot_r <= 0.13


def test_shipped_cover_manifest_schema_and_safe_zones(repo_ast_cache):
    """Pure-Python: cover manifest enforces Kufam font, backdrop provenance, and safe badge exclusion zones."""
    manifest = repo_ast_cache.get_json(THUMBS_DIR / "manifest.json")
    assert manifest.get("has_tricolor_bar") is True and manifest.get("font_family") == "Kufam"
    assert "kufam" in str(manifest.get("font_file", "")).lower() and manifest.get("question_count") == 2
    for scope_obj in (manifest, manifest["platform_covers"]["youtube-4k"], manifest["platform_covers"]["facebook-1080p"]):
        assert "youtube_upload_path" not in scope_obj
        assert scope_obj["backdrop_source"] == "assets/emblems/modeg-bg.png" and "cover_plates" not in scope_obj["backdrop_source"]
        w, h = int(scope_obj["width"]), int(scope_obj["height"])
        usable_h = h - thumbnail_gen.compute_tricolor_bar_height(h)
        yt_badge_zone = (int(round(w * 0.78)), int(round(h * 0.86)), w, h)
        ts_box = tuple(int(v) for v in scope_obj["timestamp_exclusion_box"])
        emblem_box = tuple(int(v) for v in scope_obj["emblem_box"])
        assert float(scope_obj["emblem_height_ratio"]) >= 0.72
        assert abs((emblem_box[1] / float(h)) - ((usable_h - emblem_box[3]) / float(h))) <= 0.03
        for box in scope_obj["rendered_boxes"].values():
            bx = tuple(int(v) for v in box)
            assert not thumbnail_gen._boxes_intersect(bx, yt_badge_zone)
            assert not thumbnail_gen._boxes_intersect(bx, ts_box)


@pytest.mark.requires_pil
def test_youtube_upload_jpeg_export_external_only(tmp_path: Path, pil_image):
    """export_youtube_upload_jpeg blocks writing into thumbnails/ and writes bounded JPEG externally."""
    sample = pil_image.new("RGB", (640, 360), (18, 0, 43))
    with pytest.raises(ValueError, match="thumbnails/"):
        thumbnail_gen.export_youtube_upload_jpeg(sample, THUMBS_DIR / "youtube_upload.jpg")
    out = tmp_path / "yt_test.jpg"
    res = thumbnail_gen.export_youtube_upload_jpeg(sample, out, max_bytes=120_000)
    assert out.is_file() and out.stat().st_size <= 120_000 and res["youtube_upload_bytes"] <= 120_000


@pytest.mark.requires_pil
@pytest.mark.parametrize("scale,width,height", [(1.0, 3840, 2160), (0.5, 1920, 1080)])
def test_typography_engine_shared_baseline_at_4k_and_1080p(scale: float, width: int, height: int, pil_image, pil_draw):
    pil_img = pil_image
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
        assert all(r.baseline_y == ln.baseline_y and r.bbox[1] - r.rel_bbox[1] == ln.baseline_y for r in ln.runs)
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
    """Pure-Python: verify all expected portrait PNGs exist and meet >=256px resolution via read_png_dimensions."""
    for key, filename in EXPECTED_PORTRAITS.items():
        p = PEOPLE_DIR / filename
        assert p.is_file(), f"Missing portrait for {key}: {p}"
        dims = read_png_dimensions(p)
        assert dims is not None and min(dims) >= 256, f"Low-res portrait {filename}: {dims}"


# ---------------------------------------------------------------------------
# 5. Canonical Plate Engine, Pillow Fallback, Resolution Floor & SVG Parity
# ---------------------------------------------------------------------------

@pytest.mark.requires_manim
@pytest.mark.requires_numpy
@pytest.mark.requires_pil
def test_canonical_plate_engine_pillow_fallback_cache_keys_and_offline(tmp_path: Path, monkeypatch, pil_image):
    pil_img = pil_image
    from components import plates, shot_helpers
    assert shot_helpers.ChapterPlateEngine is plates.ChapterPlateEngine
    # NumPy-backed scrim_image, make_radial_glow_image, and render_bleed_to_cache
    sample = pil_img.new("RGB", (320, 180), (60, 80, 120))
    scrimmed = plates.scrim_image(sample, "bottom", 0.7, 0.5)
    assert scrimmed.size == (320, 180) and scrimmed.mode == "RGB"
    glow = plates.make_radial_glow_image(color=(240, 180, 41), alpha=180, size=128)
    assert glow.size == (128, 128) and glow.mode == "RGBA"
    # crop_mode + resolution in cache keys & Pillow-only render_bleed_to_cache
    src_bleed = tmp_path / "ch01" / "bleed_sample.jpg"
    src_bleed.parent.mkdir(parents=True, exist_ok=True)
    pil_img.new("RGB", (640, 360), (50, 75, 115)).save(src_bleed)
    eng = plates.ChapterPlateEngine("ch01", real_root=tmp_path, offline=True)
    bleed_out = eng.render_bleed_to_cache("bleed_sample.jpg", side="right", frac=0.58, target_size=(320, 180))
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
    from conftest import install_fake_manim_plate
    install_fake_manim_plate(monkeypatch, pixel_w=7680, pixel_h=4320, with_image_loader=False)
    monkeypatch.delenv("MANIM_PLATE_RESOLUTION", raising=False)
    assert plates.resolve_plate_resolution(respect_manim_config=True) == (7680, 4320)


@pytest.mark.requires_pil
def test_media_selector_rejects_undersized_400x250_cached_thumbnail(tmp_path: Path, monkeypatch, pil_image, make_fake_resolve_background):
    pil_img = pil_image
    tiny_rel = "ch01/tiny_thumb_wave25h.jpg"
    fake_real = tmp_path / "assets" / "real"
    tiny_dest = fake_real / tiny_rel
    tiny_dest.parent.mkdir(parents=True, exist_ok=True)
    pil_img.new("RGB", (400, 250), (40, 50, 90)).save(tiny_dest)
    monkeypatch.setattr(media_selector, "REAL_DIR", fake_real)
    captured: dict[str, object] = {}
    def _build_res(rel, dest, **_kw):
        pil_img.new("RGB", (1920, 1080), (18, 0, 43)).save(dest)
        return {"path": rel, "width": 1920, "height": 1080, "resolution": "1920x1080", "source_type": "procedural-cinematic"}
    monkeypatch.setattr(
        media_selector,
        "resolve_aesthetic_background",
        make_fake_resolve_background(result_builder=_build_res, record_kwargs=captured),
    )
    meta = media_selector.ensure_asset(tiny_rel, fetch_remote=False)
    assert (captured["min_width"], captured["min_height"]) == (media_selector.MIN_REMOTE_WIDTH, media_selector.MIN_REMOTE_HEIGHT)
    assert meta["width"] >= 1600 and meta["height"] >= 900


# ---------------------------------------------------------------------------
# 6. _is_native_8k, Caps, Preflight Validation & Manifest Integrity
# ---------------------------------------------------------------------------

def test_is_native_8k_and_download_caps_preserved():
    assert media_selector.MAX_IMAGE_BYTES == 25 * 1024 * 1024
    assert media_selector.MAX_IMAGE_PIXELS == 120_000_000
    assert media_selector._is_native_8k(7680, 4320) is True
    assert media_selector._is_native_8k(8256, 5504) is True
    assert media_selector._is_native_8k(7679, 4320) is False
    assert media_selector._is_native_8k(7680, 4319) is False
    assert media_selector._is_native_8k(3840, 2160) is False
    assert media_selector._is_native_8k(None, None) is False
    assert media_selector.is_metadata_clean("Porcelanosa Bank Doors", "") is False


def test_preflight_media_manifest_detects_caps_flags_porcelanosa_unused_and_live_drift(tmp_path: Path, monkeypatch):
    real_dir = tmp_path / "real"
    real_dir.mkdir()
    for name in ("cap.jpg", "contradict.jpg", "porc.jpg", "dup.jpg", "unused.jpg"):
        (real_dir / name).write_bytes(b"\xff\xd8\xff\xd9")
    manifest_file = tmp_path / "media_manifest.json"
    manifest_file.write_text(json.dumps(make_preflight_manifest_entries()), encoding="utf-8")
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
    rep = media_selector.preflight_media_manifest(manifest_path=manifest_file, real_dir=real_dir, verify_live=True, check_unused=True)
    assert rep["metadata_valid"] is False and rep["ready_for_real_4k"] is False
    assert "cap.jpg" in rep["cap_violation_paths"]
    assert "contradict.jpg" in rep["flag_contradiction_paths"]
    assert "contradict.jpg" in rep["false_8k_paths"]
    assert "contradict.jpg" in rep["thumb_url_paths"]
    assert "porc.jpg" in rep["denylist_violation_paths"]
    assert "dup.jpg" in rep["duplicate_url_paths"]
    assert "dup.jpg" in rep["dimension_drift_paths"]
    assert "unused.jpg" in rep["unused_paths"]
    assert "unused.jpg" in rep["live_error_paths"]


def test_committed_media_manifest_schema_and_preflight_integrity(live_media_manifest_preflight_disk, repo_ast_cache):
    rep = live_media_manifest_preflight_disk
    assert rep["manifest_exists"] is True
    assert rep["schema_uniform"] is True, f"Manifest schema not uniform: {rep}"
    for key in (
        "legacy_field_paths", "schema_drift_paths", "false_4k_paths", "false_8k_paths",
        "flag_contradiction_paths", "cap_violation_paths",
        "duplicate_url_paths", "thumb_url_paths",
    ):
        assert rep[key] == [], f"Unexpected {key}: {rep[key]}"
    assert rep["sub_8k_count"] == rep["total_assets"] - rep["native_8k_count"]
    assert rep["unused_paths"] == [], f"Unexpected unused manifest paths: {rep['unused_paths']}"
    iraqi_dinar_banknote_paths = {"ch02_04/wallet_coins.jpg", "ch02_04/s21b_dinar_exchange_rate.jpg", "ch11_14/s101_central_bank_monetary.jpg"}
    assert set(rep["sub_4k_paths"]).issubset(iraqi_dinar_banknote_paths), f"Unexpected sub-4K: {rep['sub_4k_paths']}"
    assert rep["native_4k_count"] == rep["total_assets"] - len(rep["sub_4k_paths"])
    records = repo_ast_cache.get_json(media_selector.MANIFEST_JSON)
    assert len(records) == 145
    key_sets = {tuple(sorted(r.keys())) for r in records}
    assert len(key_sets) == 1 and next(iter(key_sets)) == tuple(sorted(media_selector.CANONICAL_MANIFEST_KEYS))
    for r in records:
        assert not any(k in r for k in ("width", "height", "is_4k")), f"Legacy 4K field in {r['path']}"
        assert r["plate_width"] == 7680 and r["plate_height"] == 4320 and r["resolution"] == "7680x4320"


def test_committed_media_manifest_landscape_composite_and_denylist_integrity(repo_ast_cache):
    manifest_text = repo_ast_cache.get_text(media_selector.MANIFEST_JSON)
    records = json.loads(manifest_text)
    by_path, allowed_domains = {r["path"]: r for r in records}, media_selector.load_allowed_domains()
    assert [r["path"] for r in records if int(r["source_width"]) / max(1, int(r["source_height"])) < 1.25] == []
    assert all(r.get("content_sha256") for r in records)
    for blocked in (
        "Nvidia_Jetson_Orin_NX_on_a_motherboard_Computex_2025.jpg", "Tower_Bridge_London_Feb_2006.jpg",
        "Lords_Chamber_(State_Opening_2023).jpg", "Centre_de_donnees_MTL8-S_-_2025-04-09_-_01.jpg",
        "Grafikplatine-11_hg.jpg", "Microchip_24LC512-9701.jpg", "European_style_folders_dossiers.jpg",
    ):
        assert blocked not in manifest_text, f"Blocked/legacy plate {blocked!r} found in media_manifest.json"
    for plate in ("cuneiform.jpg", "cpu_processor.jpg", "ch02_04/s09_iraq_pass_microchip.jpg", "ch05_07/documents.jpg"):
        rec = by_path[plate]
        assert rec["plate_width"] == 7680 and rec["plate_height"] == 4320 and "is_4k" not in rec
        assert int(rec["source_width"]) >= 3840 and int(rec["source_height"]) >= 2160
        assert int(rec["source_width"]) / int(rec["source_height"]) >= 1.25 and rec["visual_verified"] is True
    assert {"s03_pocket_baghdad_tigris.jpg", "baghdad_clean.jpg"} <= by_path.keys()
    assert not ({"ch02_04/s16_digital_dinar_coin.jpg", "ch08_10/bank.jpg", "ch11_14/mutanabbi.jpg", "iraqi_dinar_bundles_crop.jpg", "ch02_04/delivery_boxes.jpg"} & by_path.keys())
    iraqi_dinar_paths = {"ch02_04/wallet_coins.jpg", "ch02_04/s21b_dinar_exchange_rate.jpg", "ch11_14/s101_central_bank_monetary.jpg"}
    rebuilt_paths = {
        *iraqi_dinar_paths, "ch08_10/datacenter2.jpg", "ch08_10/s81d_local_card_sale.jpg",
        "ch11_14/s92b_data_governance_controls.jpg", "ch08_10/s78_internet_legacy_training.jpg",
        "ch11_14/s106_gtmi_core_and_total.jpg", "ch08_10/s60_standalone_or_merged.jpg",
        "ch08_10/office_night_fix.jpg", "ch08_10/s69_nine_years_limbo.jpg",
        "ch11_14/s99_market_esignature_activation.jpg", "ch11_14/s105_citizen_engagement_25.jpg", "ch08_10/univ_gate_baghdad.jpg",
    }
    forbidden_fragments = (
        "gouden_munten", "pile_of_cash", "amagill", "forex_money", "well-earned_cash", "exchange_money_conversion",
        "22370911658", "rostov-on-don", "cern_computer_center", "computer_keyboard_placed_on_a_black_desk",
        "modern_medical_office", "bazaar_in_erbil_02", "%d8%a8%d8%b1%d8%ac_%d8%ac%d8%a7%d9%85%d8%b9%d8%a9_%d8%a8%d8%ba%d8%af%d8%a7%d8%af",
    )
    for p in rebuilt_paths:
        rec = by_path[p]
        url = rec["source_url"]
        assert media_selector.is_url_allowed(url, allowed_domains) and rec["plate_width"] == 7680 and rec["plate_height"] == 4320
        assert int(rec["source_width"]) >= 1600 and int(rec["source_height"]) >= 900 and all(bad not in url.lower() for bad in forbidden_fragments)
        if p in iraqi_dinar_paths:
            assert rec["source_width"] >= 3840 and rec["source_height"] >= 2160 and rec["is_8k"] is (rec["source_width"] >= 7680 and rec["source_height"] >= 4320)


def test_portrait_2x3_dimensions_and_kufam_cover_font(tmp_path: Path):
    """Exact 2:3 portrait dimension math and configurable Kufam vs default cover font."""
    from components.realmedia import (DEFAULT_PORTRAIT_HEIGHT, DEFAULT_PORTRAIT_WIDTH, PORTRAIT_ASPECT_RATIO, resolve_portrait_dimensions)
    assert abs(PORTRAIT_ASPECT_RATIO - (2.0 / 3.0)) < 1e-9
    assert abs((DEFAULT_PORTRAIT_WIDTH / DEFAULT_PORTRAIT_HEIGHT) - (2.0 / 3.0)) < 1e-6
    w_def, h_def = resolve_portrait_dimensions()
    assert abs((w_def / h_def) - (2.0 / 3.0)) < 1e-6
    w_from_h, h_from_h = resolve_portrait_dimensions(height=4.5)
    assert abs(w_from_h - 3.0) < 1e-6 and abs(h_from_h - 4.5) < 1e-6
    w_from_w, h_from_w = resolve_portrait_dimensions(width=2.6)
    assert abs(w_from_w - 2.6) < 1e-6 and abs(h_from_w - 3.9) < 1e-6
    assert thumbnail_gen.resolve_episode_cover_font_family("iraq-digital-govt") == "Kufam"
    assert thumbnail_gen.build_canonical_cover_spec(episode="iraq-digital-govt").font_family == "Kufam"
    fake_ep_dir = tmp_path / "videos" / "other-ep"
    fake_ep_dir.mkdir(parents=True)
    (fake_ep_dir / "episode.json").write_text(
        json.dumps({
            "slug": "other-ep", "title_ar": "حلقة تجريبية", "output_stem": "other_ep",
            "script_filename": "script.txt",
            "chapters": [{"index": 1, "driver": "ch01.py", "scene": "Ch01Scene", "title_ar": "مقدمة"}],
            "thumbnail": {"headline": "عنوان تجريبي", "subtitle": "وصف فرعي", "kicker": "تحليل"},
        }),
        encoding="utf-8",
    )
    assert thumbnail_gen.resolve_episode_cover_font_family("other-ep", repo_root=tmp_path) == thumbnail_gen.REQUIRED_FONT_FAMILY


@pytest.mark.requires_manim
@pytest.mark.requires_pil
def test_framed_portrait_2x3_pair_and_equalization(tmp_path: Path, pil_image):
    """framed_portrait and equalize_card_heights preserve exact 2:3 aspect ratio."""
    from components.cards import equalize_card_heights
    from components.realmedia import framed_portrait
    p_img = tmp_path / "official_portrait_2x3.png"
    pil_image.new("RGB", (1024, 1536), (34, 48, 72)).save(p_img)
    card_single = framed_portrait(p_img.name, people_dir=tmp_path)
    assert abs((card_single.width / card_single.height) - (2.0 / 3.0)) < 0.02
    c_a = framed_portrait(p_img.name, width=2.4, height=None, people_dir=tmp_path)
    c_b = framed_portrait(p_img.name, width=3.0, height=None, people_dir=tmp_path)
    equalize_card_heights([c_a, c_b], target_height=4.2)
    assert abs(c_a.height - c_b.height) < 1e-3
    assert abs((c_a.width / c_a.height) - (2.0 / 3.0)) < 0.02 and abs((c_b.width / c_b.height) - (2.0 / 3.0)) < 0.02


def test_manifest_lock_military_domain_and_ocr_screening(tmp_path: Path, monkeypatch, repo_ast_cache):
    """Manifest-lock fail-fast, military domain removal, and foreign-script OCR screening."""
    # 1. CURATED_REMOTE_ASSETS override table is completely removed
    assert not hasattr(media_selector, "CURATED_REMOTE_ASSETS")
    # 2. Military photo domains are absent from assets/image-source-domains.json
    domains_cfg = repo_ast_cache.get_json(REPO_ROOT / "assets" / "image-source-domains.json")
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


def test_canonical_arabic_title_permanently_locked(repo_ast_cache, live_sources_payloads):
    """Permanently lock the canonical Arabic video title across all episode metadata files."""
    import importlib
    from pipeline import localization_and_publish as loc
    expected_title_ar = "وزارة الاقتصاد الرقمي - حيث بدأت الكتابة، تبدأ الدولة الرقمية"
    assert len(expected_title_ar) <= 70
    ep_dir = REPO_ROOT / "videos" / "iraq-digital-govt"
    ep_json = repo_ast_cache.get_json(ep_dir / "episode.json")
    ep_cfg = importlib.import_module("videos.iraq-digital-govt.episode_config")
    meta_path = ep_dir / "metadata_seo.md"
    meta_text = live_sources_payloads.metadata_seo_text
    loc_manifest = repo_ast_cache.get_json(ep_dir / "localization_manifest.json")
    engagement_text = repo_ast_cache.get_text(ep_dir / "engagement_kit.md")
    assert ep_json["title_ar"] == expected_title_ar
    assert ep_cfg.CANONICAL_PRIMARY_TITLE_AR == expected_title_ar
    assert ep_cfg.LOCKED_CANONICAL_PRIMARY_TITLE_AR == expected_title_ar
    assert loc.parse_primary_title_from_metadata_seo(meta_path) == expected_title_ar
    assert meta_text.splitlines()[0].strip() == f"# حزمة النشر والـ SEO — {expected_title_ar}"
    assert loc_manifest["primary_title_ar"] == expected_title_ar
    assert f"- **الحلقة:** {expected_title_ar}" in engagement_text
    assert f"«{expected_title_ar}»" in engagement_text


# ---------------------------------------------------------------------------
# 7. Uniform Manifest Schema, --strict-8k Gate, Local Hydration & 8K Upgrade
# ---------------------------------------------------------------------------

def test_preflight_strict_8k_gate_and_schema_uniformity(tmp_path: Path):
    real_dir = tmp_path / "real"
    for rel in ("ch02_04/native_8k.jpg", "ch05_07/sub_8k_4k.jpg"):
        (real_dir / rel).parent.mkdir(parents=True, exist_ok=True)
        (real_dir / rel).write_bytes(b"\xff\xd8\xff\xd9")
    manifest_file = tmp_path / "media_manifest.json"
    entries = [
        make_manifest_entry("ch02_04/native_8k.jpg", canonical=True, source_url="https://upload.wikimedia.org/wikipedia/commons/a/a1/Native8k.jpg", source_width=8192, source_height=5464),
        make_manifest_entry("ch05_07/sub_8k_4k.jpg", canonical=True, source_url="https://upload.wikimedia.org/wikipedia/commons/a/a2/Sub8k4k.jpg", source_width=4096, source_height=2732),
    ]
    manifest_file.write_text(json.dumps(entries), encoding="utf-8")
    rep_non_strict = media_selector.preflight_media_manifest(
        manifest_path=manifest_file, real_dir=real_dir, verify_live=False, check_unused=False, strict_8k=False,
    )
    assert rep_non_strict["schema_uniform"] is True and rep_non_strict["metadata_valid"] is True and rep_non_strict["ready_for_real_4k"] is True
    assert (rep_non_strict["native_8k_count"], rep_non_strict["sub_8k_count"]) == (1, 1)
    assert rep_non_strict["sub_8k_paths"] == ["ch05_07/sub_8k_4k.jpg"]
    assert rep_non_strict["strict_8k_passed"] is False and rep_non_strict["ready_for_native_8k"] is False
    rep_strict_all = media_selector.preflight_media_manifest(
        manifest_path=manifest_file, real_dir=real_dir, verify_live=False, check_unused=False, strict_8k=True,
    )
    assert rep_strict_all["strict_8k"] is True and rep_strict_all["strict_8k_passed"] is False and rep_strict_all["ready_for_native_8k"] is False
    rep_strict_ch02 = media_selector.preflight_media_manifest(
        manifest_path=manifest_file, real_dir=real_dir, verify_live=False, check_unused=False, strict_8k=True, chapter="ch02_04",
    )
    assert (rep_strict_ch02["total_assets"], rep_strict_ch02["sub_8k_count"]) == (1, 0)
    assert rep_strict_ch02["strict_8k_passed"] is True and rep_strict_ch02["ready_for_native_8k"] is True
    drifted = [dict(entries[0], width=3840, height=2160, is_4k=True), dict(entries[1])]
    drifted[1].pop("scrim_color")
    manifest_file.write_text(json.dumps(drifted), encoding="utf-8")
    rep_drifted = media_selector.preflight_media_manifest(manifest_path=manifest_file, real_dir=real_dir, verify_live=False, check_unused=False)
    assert rep_drifted["schema_uniform"] is False and rep_drifted["metadata_valid"] is False
    assert "ch02_04/native_8k.jpg" in rep_drifted["legacy_field_paths"] and len(rep_drifted["schema_drift_paths"]) == 1


def test_hydrate_local_assets_sha256_containment_and_allowlist(tmp_path: Path, monkeypatch):
    real_dir = tmp_path / "real"
    real_dir.mkdir()
    good_bytes = b"\xff\xd8\xff\xe0GOOD_IMAGE_BYTES\xff\xd9"
    good_sha = hashlib.sha256(good_bytes).hexdigest()
    entries = [
        make_manifest_entry("ch02_04/good.jpg", canonical=True, source_url="https://upload.wikimedia.org/wikipedia/commons/a/a1/Good.jpg", content_sha256=good_sha, file_size=len(good_bytes)),
        make_manifest_entry("ch02_04/bad_hash.jpg", canonical=True, source_url="https://upload.wikimedia.org/wikipedia/commons/a/a2/BadHash.jpg", content_sha256="0" * 64, file_size=len(good_bytes)),
        make_manifest_entry("../escape.jpg", canonical=True, source_url="https://upload.wikimedia.org/wikipedia/commons/a/a3/Escape.jpg", content_sha256=good_sha),
        make_manifest_entry("ch02_04/evil_host.jpg", canonical=True, source_url="https://evil.example.com/photo.jpg", content_sha256=good_sha),
    ]
    manifest_file = tmp_path / "media_manifest.json"
    manifest_file.write_text(json.dumps(entries), encoding="utf-8")
    def _fake_download(_url, dest, _allowed, **_kwargs):
        Path(dest).parent.mkdir(parents=True, exist_ok=True)
        Path(dest).write_bytes(good_bytes)
        return 7680, 4320
    monkeypatch.setattr(media_selector, "download_verified_image", _fake_download)
    rep = media_selector.hydrate_local_assets(manifest_path=manifest_file, real_dir=real_dir, workers=1, normalize_manifest=False)
    assert rep["ok"] is False and (rep["hydrated"], rep["already_present"]) == (1, 0)
    assert (real_dir / "ch02_04" / "good.jpg").is_file() and not (real_dir / "ch02_04" / "bad_hash.jpg").exists()
    assert "ch02_04/bad_hash.jpg" in rep["sha256_mismatches"]
    assert "../escape.jpg" in rep["containment_violations"] and "ch02_04/evil_host.jpg" in rep["invalid_url_paths"]
    manifest_file.write_text(json.dumps([entries[0]]), encoding="utf-8")
    rep2 = media_selector.hydrate_local_assets(manifest_path=manifest_file, real_dir=real_dir, workers=1)
    assert rep2["ok"] is True and (rep2["already_present"], rep2["hydrated"]) == (1, 0)


def test_upgrade_chapter_to_8k_enforces_8k_floor_and_atomic_update(tmp_path: Path, monkeypatch, make_fake_resolve_background):
    real_dir = tmp_path / "real"
    for rel in ("ch02_04/already_8k.jpg", "ch02_04/needs_8k.jpg", "ch05_07/other_ch_4k.jpg"):
        (real_dir / rel).parent.mkdir(parents=True, exist_ok=True)
        (real_dir / rel).write_bytes(b"\xff\xd8\xff\xd9")
    entries = [
        make_manifest_entry("ch02_04/already_8k.jpg", canonical=True, source_url="https://upload.wikimedia.org/wikipedia/commons/a/a1/Baghdad_Already8k.jpg", source_width=8192, source_height=5464),
        make_manifest_entry("ch02_04/needs_8k.jpg", canonical=True, source_url="https://upload.wikimedia.org/wikipedia/commons/a/a2/Baghdad_Old4k.jpg", source_width=4096, source_height=2732),
        make_manifest_entry("ch05_07/other_ch_4k.jpg", canonical=True, source_url="https://upload.wikimedia.org/wikipedia/commons/a/a3/Baghdad_Other4k.jpg", source_width=4096, source_height=2732),
    ]
    manifest_file = tmp_path / "media_manifest.json"
    manifest_file.write_text(json.dumps(entries), encoding="utf-8")
    captured_min_dims: list[tuple[int, int]] = []
    monkeypatch.setattr(
        media_selector,
        "resolve_aesthetic_background",
        make_fake_resolve_background(
            record_dims=captured_min_dims,
            write_bytes=b"\xff\xd8\xff\xe0UPGRADED_8K\xff\xd9",
            result_builder=lambda norm_rel, _dest, **_kw: {
                "path": norm_rel, "source_type": "remote", "source_category": "real_photo",
                "source_domain": "upload.wikimedia.org", "source_url": "https://upload.wikimedia.org/wikipedia/commons/b/b9/Baghdad_New8k.jpg",
                "license": "CC BY-SA 4.0", "attribution": "Wikimedia Commons (Baghdad_New8k.jpg)",
                "source_width": 8000, "source_height": 5333, "plate_width": 7680, "plate_height": 4320,
                "resolution": "7680x4320", "is_8k": True, "semantic_score": 0.92, "ai_fallback": False,
                "screening_passed": True, "screening_score": 1.0, "screening_flags": [], "screening_method": "visual_inspection_test",
            },
        ),
    )
    rep = media_selector.upgrade_chapter_to_8k("ch02_04", manifest_path=manifest_file, real_dir=real_dir, strict_8k=True)
    assert (rep["matched_count"], rep["already_8k_count"], rep["upgraded_count"], rep["remaining_sub_8k_count"]) == (2, 1, 1, 0)
    assert rep["upgraded_paths"] == ["ch02_04/needs_8k.jpg"] and rep["strict_8k_passed"] is True
    assert captured_min_dims == [(7680, 4320)]
    updated = json.loads(manifest_file.read_text(encoding="utf-8"))
    by_path = {r["path"]: r for r in updated}
    assert by_path["ch02_04/needs_8k.jpg"]["is_8k"] is True and by_path["ch02_04/needs_8k.jpg"]["source_width"] == 8000
    assert by_path["ch05_07/other_ch_4k.jpg"]["is_8k"] is False
    assert len({tuple(sorted(r.keys())) for r in updated}) == 1


def test_media_selector_subprocess_and_dead_helper_hygiene(repo_ast_cache):
    import inspect
    tree = repo_ast_cache.get_tree(REPO_ROOT / "pipeline" / "media_selector.py")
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


def test_8k_scoring_and_wikimedia_search_fallback(monkeypatch):
    """Verify native 8K outranks 4K/5K without 4800px cap and Wikimedia uses filew:>7679 with fallback."""
    scores = [media_selector._score_candidate(w, h, "CC-BY-SA 4.0") for w, h in ((3840, 2160), (4800, 2700), (7680, 4320), (8192, 4608))]
    assert 0 < scores[0] < scores[1] < scores[2] < scores[3]
    assert (scores[2] - scores[0]) < 1.5, f"Resolution/8K bonus must stay capped below semantic range: {scores[2] - scores[0]}"
    assert media_selector._score_candidate(4096, 2304, "CC0", min_width=7680, min_height=4320) == -1.0
    allowed, seen_params = media_selector.load_allowed_domains(), []
    wm_u = "https://upload.wikimedia.org/wikipedia/commons/"
    def _wm_item(fname, w, h, rel):
        return {"title": f"File:{fname}", "imageinfo": [{"mime": "image/jpeg", "width": w, "height": h, "url": wm_u + rel, "extmetadata": {
            "LicenseShortName": {"value": "CC BY-SA 4.0"}, "Artist": {"value": "Photographer"},
            "ImageDescription": {"value": "Baghdad skyline view"}, "Categories": {"value": "Baghdad"},
        }}]}
    monkeypatch.setattr(media_selector, "_safe_http_get", lambda _u, _a, *, params=None, **_kw: (
        seen_params.append(dict(params or {})),
        FakeHttpResponse(200, json_payload={"query": {"pages": {"1": _wm_item("Baghdad_skyline_8k.jpg", 8000, 4500, "a/a1/Baghdad_skyline_8k.jpg")}}}),
    )[1])
    hits_8k = media_selector.fetch_wikimedia_candidates("Baghdad skyline", allowed, min_width=7680, min_height=4320)
    assert len(hits_8k) == 1 and hits_8k[0]["is_8k"] is True and hits_8k[0]["width"] == 8000
    assert "filew:>7679" in seen_params[0]["gsrsearch"] and seen_params[0]["gsrlimit"] >= 30
    seen_params.clear()
    call_idx = {"n": 0}
    def _fake_wm_fallback(_u, _a, *, params=None, **_kw):
        seen_params.append(dict(params or {}))
        call_idx["n"] += 1
        if call_idx["n"] == 1:
            return FakeHttpResponse(200, json_payload={"query": {"pages": {}}})
        return FakeHttpResponse(200, json_payload={"query": {"pages": {
            "2": _wm_item("Baghdad_skyline_4k.jpg", 4096, 2304, "b/b2/Baghdad_skyline_4k.jpg"),
            "3": _wm_item("Baghdad_skyline_unindexed_8k.jpg", 8000, 4500, "c/c3/Baghdad_skyline_unindexed_8k.jpg"),
        }}})
    monkeypatch.setattr(media_selector, "_safe_http_get", _fake_wm_fallback)
    fb_hits = media_selector.fetch_wikimedia_candidates("Baghdad skyline", allowed, min_width=7680, min_height=4320)
    assert len(seen_params) == 2 and "filew:>7679" in seen_params[0]["gsrsearch"] and "filew:>" not in seen_params[1]["gsrsearch"]
    assert len(fb_hits) == 1 and fb_hits[0]["is_8k"] is True and fb_hits[0]["width"] == 8000


def test_multidomain_8k_ranking_and_min_dim_propagation(monkeypatch):
    """Verify fetch_multidomain_4k_candidates ranks native 8K above 4K and propagates min_width/min_height."""
    allowed = media_selector.load_allowed_domains()
    captured_wm_dims: list[tuple[int, int]] = []
    def _stub_wm(_q, _allowed, timeout=8, min_width=3840, min_height=2160):
        captured_wm_dims.append((min_width, min_height))
        base = {
            "source_domain": "upload.wikimedia.org", "license": "CC0", "attribution": "Test",
            "title": "Baghdad skyline", "description": "Baghdad skyline", "categories": "Baghdad", "is_4k": True,
        }
        return [
            {**base, "url": "https://upload.wikimedia.org/wikipedia/commons/c/c1/Baghdad_skyline_4k.jpg", "width": 4096, "height": 2304, "is_8k": False},
            {**base, "url": "https://upload.wikimedia.org/wikipedia/commons/c/c2/Baghdad_skyline_8k.jpg", "width": 7680, "height": 4320, "is_8k": True},
        ]
    monkeypatch.setattr(media_selector, "fetch_wikimedia_candidates", _stub_wm)
    for fn_name in (
        "fetch_openverse_candidates", "fetch_loc_candidates", "fetch_nasa_candidates",
        "fetch_wellcome_candidates", "fetch_archive_org_candidates",
    ):
        monkeypatch.setattr(media_selector, fn_name, lambda *_a, **_kw: [])
    ranked_all = media_selector.fetch_multidomain_4k_candidates("Baghdad skyline", allowed)
    assert len(ranked_all) == 2 and ranked_all[0]["is_8k"] is True and ranked_all[0]["width"] == 7680
    ranked_8k_only = media_selector.fetch_multidomain_4k_candidates("Baghdad skyline", allowed, min_width=7680, min_height=4320)
    assert captured_wm_dims[-1] == (7680, 4320) and len(ranked_8k_only) == 1 and ranked_8k_only[0]["is_8k"] is True


def test_rebuilt_multidomain_fetchers_allowlist_and_api_contracts(monkeypatch, make_fake_http_get):
    """Verify Wellcome IIIF and Archive.org fetchers use real APIs and dead fetchers including Met Museum are deleted."""
    allowed = media_selector.load_allowed_domains()
    for deleted_fn in ("fetch_stocksnap_candidates", "fetch_noaa_candidates", "fetch_usgs_candidates", "fetch_nypl_candidates", "fetch_metmuseum_candidates"):
        assert not hasattr(media_selector, deleted_fn)
    assert not ({"stocksnap.io", "www.noaa.gov", "www.usgs.gov", "digitalcollections.nypl.org", "collectionapi.metmuseum.org", "images.metmuseum.org", "www.metmuseum.org"} & allowed)
    assert {"api.wellcomecollection.org", "iiif.wellcomecollection.org", "archive.org", "*.ca.archive.org", "*.us.archive.org"} <= allowed
    payloads = {
        "api.wellcomecollection.org/catalogue/v2/images": {"results": [{
            "id": "w123", "source": {"title": "Baghdad medical research archive", "contributors": [{"agent": {"label": "Wellcome Archivist"}}]},
            "locations": [{"url": "https://iiif.wellcomecollection.org/image/V0012345/info.json", "license": {"label": "CC-BY 4.0"}}],
            "thumbnail": {"url": "https://iiif.wellcomecollection.org/image/V0012345/full/300,/0/default.jpg"},
        }]},
        "iiif.wellcomecollection.org/image/V0012345/info.json": {"width": 4800, "height": 3200},
        "archive.org/advancedsearch.php": {"response": {"docs": [{
            "identifier": "baghdad-skyline-pd", "title": "Baghdad skyline archive photo", "description": "Public domain Baghdad view",
            "creator": "Archivist", "licenseurl": "https://creativecommons.org/publicdomain/zero/1.0/",
        }]}},
        "archive.org/metadata/baghdad-skyline-pd": {
            "server": "dn710907.ca.archive.org",
            "files": [{"name": "baghdad-skyline-pd_thumb.jpg", "format": "JPEG Thumb", "size": "12000"},
                      {"name": "baghdad_skyline_full.jpg", "format": "JPEG", "size": "4500000", "width": "7680", "height": "4320"}],
        },
    }
    monkeypatch.setattr(media_selector, "_safe_http_get", make_fake_http_get(payloads))
    for fn, expected_domain in ((media_selector.fetch_wellcome_candidates, "iiif.wellcomecollection.org"), (media_selector.fetch_archive_org_candidates, "archive.org")):
        cands = fn("Baghdad", allowed, timeout=5)
        assert len(cands) == 1 and cands[0]["source_domain"] == expected_domain and cands[0]["dimensions_known"] is True
        assert media_selector.is_url_allowed(cands[0]["url"], allowed) and "/services/img/" not in cands[0]["url"]
        assert fn("Baghdad", set(), timeout=5) == []
    assert media_selector.fetch_wellcome_candidates("Baghdad", allowed, timeout=5)[0]["url"].endswith("/full/max/0/default.jpg")
    assert media_selector.fetch_archive_org_candidates("Baghdad", allowed, timeout=5)[0]["url"] == "https://archive.org/download/baghdad-skyline-pd/baghdad_skyline_full.jpg"
    for existing_fn in ("fetch_wikimedia_candidates", "fetch_openverse_candidates", "fetch_loc_candidates", "fetch_nasa_candidates"):
        monkeypatch.setattr(media_selector, existing_fn, lambda *_a, **_kw: [])
    combined = media_selector.fetch_multidomain_4k_candidates("Baghdad", allowed, timeout=5)
    assert {"archive.org", "iiif.wellcomecollection.org"} <= {c["source_domain"] for c in combined} and combined[0]["source_domain"] == "archive.org"


def test_archive_org_strict_license_whitelist_and_real_dimensions(monkeypatch, make_fake_http_get):
    """Archive.org drops missing/unknown/CC-NC/CC-ND licenses and resolves real dims via metadata or Range probe."""
    allowed = media_selector.load_allowed_domains()
    for url, expected in (("https://creativecommons.org/publicdomain/zero/1.0/", "CC0 Public Domain"), ("http://creativecommons.org/publicdomain/mark/1.0/", "Public Domain"), ("https://creativecommons.org/licenses/by/4.0/", "CC-BY"), ("https://creativecommons.org/licenses/by-sa/3.0/", "CC-BY-SA")):
        assert media_selector._classify_archive_org_license(url) == expected
    for bad_lic in (
        None, "", "   ", "https://creativecommons.org/licenses/by-nc/4.0/", "https://creativecommons.org/licenses/by-nd/4.0/",
        "https://creativecommons.org/licenses/by-nc-sa/4.0/", "https://creativecommons.org/licenses/by-nc-nd/4.0/",
        "https://rightsstatements.org/vocab/InC/1.0/", "https://evil.example/publicdomain/zero/1.0/",
    ):
        assert media_selector._classify_archive_org_license(bad_lic) is None
    jpeg_4k = make_jpeg_bytes(4096, 2304)[: media_selector.HEADER_PROBE_MAX_BYTES]
    seen_urls: list[tuple[str, dict | None, int | None]] = []
    docs = [
        {"identifier": "ok-ccby-meta", "title": "Baghdad bridge CC-BY", "licenseurl": "https://creativecommons.org/licenses/by/4.0/"},
        {"identifier": "ok-bysa-probe", "title": "Baghdad skyline BY-SA", "licenseurl": "https://creativecommons.org/licenses/by-sa/4.0/"},
        {"identifier": "drop-empty-lic", "title": "Senate Title Card", "licenseurl": ""},
        {"identifier": "drop-nc-lic", "title": "Non-commercial photo", "licenseurl": "https://creativecommons.org/licenses/by-nc/4.0/"},
        {"identifier": "drop-nd-lic", "title": "No-derivatives photo", "licenseurl": "https://creativecommons.org/licenses/by-nd/4.0/"},
        {"identifier": "drop-unknown-dims", "title": "Unverified dims photo", "licenseurl": "https://creativecommons.org/publicdomain/mark/1.0/"},
    ]
    routes = {
        "archive.org/advancedsearch.php": {"response": {"docs": docs}},
        "/metadata/ok-ccby-meta": {"server": "dn710907.ca.archive.org", "files": [{"name": "bridge.jpg", "size": "2000000", "width": "5120", "height": "2880"}]},
        "/metadata/ok-bysa-probe": {"server": "dn710907.ca.archive.org", "files": [{"name": "skyline.jpg", "size": "2500000"}]},
        "/metadata/drop-unknown-dims": {"server": "dn710907.ca.archive.org", "files": [{"name": "corrupt.jpg", "size": "1500000"}]},
        "/download/ok-bysa-probe/skyline.jpg": jpeg_4k,
        "/download/drop-unknown-dims/corrupt.jpg": b"not-an-image",
    }
    monkeypatch.setattr(media_selector, "_safe_http_get", make_fake_http_get(routes, record_to=seen_urls))
    cands = media_selector.fetch_archive_org_candidates("Baghdad", allowed, timeout=5)
    by_url = {c["url"]: c for c in cands}
    assert len(cands) == 2 and all(c["dimensions_known"] is True for c in cands)
    c_meta, c_probe = by_url["https://archive.org/download/ok-ccby-meta/bridge.jpg"], by_url["https://archive.org/download/ok-bysa-probe/skyline.jpg"]
    assert c_meta["license"] == "CC-BY" and (c_meta["width"], c_meta["height"]) == (5120, 2880)
    assert c_probe["license"] == "CC-BY-SA" and (c_probe["width"], c_probe["height"]) == (4096, 2304)
    fetched_meta_urls = [u for u, _, _ in seen_urls if "/metadata/" in u]
    assert not any(bad in u for u in fetched_meta_urls for bad in ("drop-empty-lic", "drop-nc-lic", "drop-nd-lic"))
    probe_calls = [(hdrs, cap) for u, hdrs, cap in seen_urls if "/download/ok-bysa-probe/skyline.jpg" in u]
    assert len(probe_calls) == 1 and probe_calls[0][0]["Range"] == f"bytes=0-{media_selector.HEADER_PROBE_MAX_BYTES - 1}" and probe_calls[0][1] == media_selector.HEADER_PROBE_MAX_BYTES


def test_wellcome_iiif_info_json_real_dimensions(monkeypatch, make_fake_http_get):
    """Wellcome queries IIIF info.json for real dims, rejects sub-4K/portrait/missing info.json."""
    allowed = media_selector.load_allowed_domains()
    search_payload = {
        "results": [
            {
                "id": "w-4k-ok",
                "source": {"title": "Baghdad observatory panorama"},
                "locations": [{"url": "https://iiif.wellcomecollection.org/image/V0001/info.json", "license": {"label": "CC-BY 4.0"}}],
            },
            {
                "id": "w-sub4k",
                "source": {"title": "Small archival scan"},
                "locations": [{"url": "https://iiif.wellcomecollection.org/image/V0002/info.json", "license": {"label": "CC-BY 4.0"}}],
            },
            {
                "id": "w-portrait",
                "source": {"title": "Vertical manuscript page"},
                "locations": [{"url": "https://iiif.wellcomecollection.org/image/V0003/info.json", "license": {"label": "Public Domain Mark"}}],
            },
            {
                "id": "w-missing-info",
                "source": {"title": "Broken IIIF item"},
                "locations": [{"url": "https://iiif.wellcomecollection.org/image/V0004/info.json", "license": {"label": "CC0"}}],
            },
        ]
    }
    info_map = {
        "/image/V0001/info.json": {"width": 5200, "height": 3400},
        "/image/V0002/info.json": {"width": 2400, "height": 1600},
        "/image/V0003/info.json": {"width": 3900, "height": 5400},
    }
    monkeypatch.setattr(
        media_selector,
        "_safe_http_get",
        make_fake_http_get({"api.wellcomecollection.org/catalogue/v2/images": search_payload, **info_map}),
    )
    cands = media_selector.fetch_wellcome_candidates("Baghdad", allowed, timeout=5)
    assert len(cands) == 1
    assert cands[0]["url"] == "https://iiif.wellcomecollection.org/image/V0001/full/max/0/default.jpg"
    assert (cands[0]["width"], cands[0]["height"]) == (5200, 3400)
    assert cands[0]["dimensions_known"] is True


def test_nasa_strict_real_dimensions_and_header_probe(monkeypatch, make_fake_http_get):
    """NASA resolves dims from metadata.json or bounded header probe and drops unknown-dim items."""
    allowed = media_selector.load_allowed_domains()
    jpeg_4k = make_jpeg_bytes(4200, 2400)[: media_selector.HEADER_PROBE_MAX_BYTES]
    base = "https://images-assets.nasa.gov/image"
    items = [
        {"href": f"{base}/{nid}/collection.json", "data": [{"nasa_id": nid, "title": title, "description": "Satellite view"}]}
        for nid, title in (("NASA001", "Baghdad from orbit metadata"), ("NASA002", "Baghdad from orbit probed"), ("NASA003", "Baghdad unknown dims"))
    ]
    json_map = {
        "images-api.nasa.gov/search": {"collection": {"items": items}},
        **{f"/{nid}/collection.json": [f"{base}/{nid}/{nid}~orig.jpg", f"{base}/{nid}/metadata.json"] for nid in ("NASA001", "NASA002", "NASA003")},
        "/NASA001/metadata.json": {"File:ImageWidth": 4608, "File:ImageHeight": 2592},
        "/NASA002/metadata.json": {},
        "/NASA003/metadata.json": {},
        "NASA002~orig.jpg": jpeg_4k,
    }
    monkeypatch.setattr(media_selector, "_safe_http_get", make_fake_http_get(json_map))
    cands = media_selector.fetch_nasa_candidates("Baghdad", allowed, timeout=5)
    by_url = {c["url"]: c for c in cands}
    assert len(cands) == 2 and all(c["dimensions_known"] is True for c in cands)
    assert (by_url[f"{base}/NASA001/NASA001~orig.jpg"]["width"], by_url[f"{base}/NASA001/NASA001~orig.jpg"]["height"]) == (4608, 2592)
    assert (by_url[f"{base}/NASA002/NASA002~orig.jpg"]["width"], by_url[f"{base}/NASA002/NASA002~orig.jpg"]["height"]) == (4200, 2400)


def test_openverse_token_gate_and_429_fast_fail(monkeypatch, make_fake_resolve_background):
    """Openverse works keyless (no Bearer header), sends Bearer when token set, and fails fast on 429 (max_retries=0)."""
    allowed = media_selector.load_allowed_domains()
    monkeypatch.delenv("OPENVERSE_ACCESS_TOKEN", raising=False)
    # 1. Token unset -> Openverse is included in multidomain and smoke tests without requiring credentials
    ov_invocations: list[str] = []
    monkeypatch.setattr(media_selector, "fetch_openverse_candidates", lambda q, *_a, **_kw: ov_invocations.append(q) or [])
    for fn_name in ("fetch_wikimedia_candidates", "fetch_loc_candidates", "fetch_nasa_candidates", "fetch_wellcome_candidates", "fetch_archive_org_candidates"):
        monkeypatch.setattr(media_selector, fn_name, lambda *_a, **_kw: [])
    media_selector.fetch_multidomain_4k_candidates("Baghdad", allowed, timeout=5)
    assert "Baghdad" in ov_invocations
    smoke_no_tok = media_selector.smoke_test_media_providers("Baghdad", timeout=5)
    assert "openverse" in {p["provider"] for p in smoke_no_tok["providers"]}
    monkeypatch.undo()
    # 2. Token unset + HTTP 429 -> keyless request omits Authorization header and retries with max_retries=2
    monkeypatch.delenv("OPENVERSE_ACCESS_TOKEN", raising=False)
    sleep_calls: list[float] = []
    req_attempts: list[dict] = []
    def _fake_requests_get(url, **kw):
        req_attempts.append({"url": url, "headers": kw.get("headers") or {}})
        return type("_R429", (), {"status_code": 429, "headers": {"Retry-After": "10"}, "content": b"", "close": lambda self: None})()
    fake_requests = types.ModuleType("requests")
    fake_requests.api = types.SimpleNamespace(get=object())
    fake_requests.get = _fake_requests_get
    monkeypatch.setitem(sys.modules, "requests", fake_requests)
    monkeypatch.setattr(media_selector, "resolve_and_validate_remote_url", make_fake_resolve_background(dns_ip="93.184.216.34"))
    monkeypatch.setattr(media_selector.time, "sleep", lambda s: sleep_calls.append(s))
    assert media_selector.fetch_openverse_candidates("Baghdad", allowed, timeout=5) == []
    assert len(req_attempts) == 3
    assert "Authorization" not in req_attempts[0]["headers"]
    assert len(sleep_calls) == 2
    # 3. Token set + HTTP 429 -> Bearer auth sent, max_retries=2 (3 attempts)
    req_attempts.clear()
    sleep_calls.clear()
    monkeypatch.setenv("OPENVERSE_ACCESS_TOKEN", "test-ov-token-123")
    assert media_selector.fetch_openverse_candidates("Baghdad", allowed, timeout=5) == []
    assert len(req_attempts) == 3
    assert req_attempts[0]["headers"].get("Authorization") == "Bearer test-ov-token-123"
    assert len(sleep_calls) == 2


def test_resolve_aesthetic_background_persists_screening_telemetry_and_propagates_8k(tmp_path: Path, patch_attrs):
    """resolve_aesthetic_background persists non-empty screening_method/notes and forwards min_width/min_height."""
    captured_search_dims: list[tuple[int, int]] = []
    def _fake_multidomain(_q, _allowed, **kwargs):
        captured_search_dims.append((kwargs.get("min_width"), kwargs.get("min_height")))
        return [{
            "url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/Baghdad_8k.jpg", "source_domain": "upload.wikimedia.org",
            "license": "CC BY-SA 4.0", "attribution": "Wikimedia Commons (Baghdad_8k.jpg)", "title": "Baghdad skyline",
            "description": "Baghdad skyline", "categories": "Baghdad", "width": 7680, "height": 4320,
            "is_4k": True, "is_8k": True, "semantic_score": 0.91,
        }]
    def _fake_download(_url, dest_path, _allowed, **_kwargs):
        Path(dest_path).parent.mkdir(parents=True, exist_ok=True)
        Path(dest_path).write_bytes(b"\xff\xd8\xff\xd9")
        return 7680, 4320, {"passed": True, "score": 0.985, "flags": [], "ocr_used": True, "metrics": {"corner_risk": 0.01, "diag_risk": 0.0}}
    patch_attrs(media_selector, fetch_multidomain_4k_candidates=_fake_multidomain, download_verified_image=_fake_download)
    meta = media_selector.resolve_aesthetic_background(
        "baghdad_clean.jpg", tmp_path / "baghdad_clean.jpg", fetch_remote=True, check_aesthetic_harmony=False, min_width=7680, min_height=4320,
    )
    assert captured_search_dims == [(7680, 4320)]
    assert meta["screening_passed"] is True and meta["screening_method"] == "automated_visual_ocr"
    assert all(tok in meta["screening_notes"] for tok in ("score=0.9850", "ocr_used=True", "flags=none"))
    method_h, notes_h = media_selector._build_screening_telemetry({"passed": True, "score": 1.0, "flags": [], "ocr_used": False, "metrics": {"corner_risk": 0.0, "diag_risk": 0.0}})
    assert method_h == "automated_visual_heuristic" and "ocr_used=False" in notes_h


def test_root_alias_unmasked_and_shot_photo_diversity_audit(tmp_path: Path, monkeypatch):
    """Unused root manifest entry is not masked by subdir basename, and audit_shot_photo_diversity tracks reuse."""
    real_dir = tmp_path / "real"
    (real_dir / "ch02_04").mkdir(parents=True)
    (real_dir / "ch02_04" / "shared.jpg").write_bytes(b"\xff\xd8\xff\xd9")
    (real_dir / "shared.jpg").write_bytes(b"\xff\xd8\xff\xd9")
    manifest_file = tmp_path / "media_manifest.json"
    entries = [
        make_manifest_entry(
            "ch02_04/shared.jpg",
            canonical=True, source_url="https://upload.wikimedia.org/wikipedia/commons/a/a1/SharedSub.jpg",
        ),
        make_manifest_entry("shared.jpg", canonical=True, source_url="https://upload.wikimedia.org/wikipedia/commons/a/a2/SharedRoot.jpg"),
    ]
    manifest_file.write_text(json.dumps(entries), encoding="utf-8")
    monkeypatch.setattr(media_selector, "discover_referenced_assets", lambda *_a, **_kw: {"ch02_04/shared.jpg": ["S01"]})
    rep = media_selector.preflight_media_manifest(manifest_path=manifest_file, real_dir=real_dir, verify_live=False, check_unused=True)
    assert rep["unused_paths"] == ["shared.jpg"]
    assert rep["metadata_valid"] is False
    # Synthetic episode chapters to test audit_shot_photo_diversity()
    ep_root = tmp_path / "repo"
    ch_dir = ep_root / "videos" / "test-ep" / "chapters"
    ch_dir.mkdir(parents=True)
    (ch_dir / "shots01_a.py").write_text('class S01:\n    p = "a.jpg"\nclass S02:\n    p = "shared.jpg"\n', encoding="utf-8")
    (ch_dir / "shots02_b.py").write_text('class S03:\n    p = "shared.jpg"\nclass S04:\n    p = "b.jpg"\n', encoding="utf-8")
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
    (ch_dir / "shots02_b.py").write_text('class S03:\n    p = "c.jpg"\nclass S04:\n    p = "b.jpg"\n', encoding="utf-8")
    div_ok = media_selector.audit_shot_photo_diversity("test-ep", repo_root=ep_root, min_diversity_ratio=0.90)
    assert div_ok["unique_photo_diversity_ratio"] == 1.0
    assert div_ok["cross_chapter_reuse_count"] == 0
    assert div_ok["passed"] is True


def test_preflight_unhydrated_checkout_and_manifest_only_mode(tmp_path: Path, monkeypatch, write_json):
    """--preflight cleanly separates manifest validity from local disk hydration via --manifest-only."""
    missing_real_dir = tmp_path / "nonexistent_real"
    manifest_file = write_json(tmp_path / "media_manifest.json", [make_manifest_entry(
        "ch02_04/native_8k.jpg", canonical=True, source_url="https://upload.wikimedia.org/wikipedia/commons/a/a1/Native8k.jpg",
        source_width=8192, source_height=5464,
    )])
    rep_unhydrated = media_selector.preflight_media_manifest(
        manifest_path=manifest_file, real_dir=missing_real_dir, verify_live=False, check_unused=False, manifest_only=False,
    )
    assert rep_unhydrated["metadata_valid"] is True and rep_unhydrated["manifest_4k_ready"] is True and rep_unhydrated["manifest_8k_ready"] is True
    assert rep_unhydrated["local_assets_dir_exists"] is False and rep_unhydrated["local_hydrated"] is False
    assert rep_unhydrated["hydration_status"] == "unhydrated" and rep_unhydrated["missing_files_count"] == 1 and rep_unhydrated["ready_for_real_4k"] is False
    rep_manifest_only = media_selector.preflight_media_manifest(
        manifest_path=manifest_file, real_dir=missing_real_dir, verify_live=False, check_unused=False, manifest_only=True,
    )
    assert rep_manifest_only["manifest_only"] is True and rep_manifest_only["hydration_status"] == "skipped_manifest_only"
    assert rep_manifest_only["missing_files"] == [] and rep_manifest_only["metadata_valid"] is True
    assert rep_manifest_only["ready_for_real_4k"] is True and rep_manifest_only["ready_for_native_8k"] is True
    monkeypatch.setattr(sys, "argv", ["media_selector.py", "--preflight", "--manifest-only", "--no-check-unused", "--manifest", str(manifest_file), "--real-dir", str(missing_real_dir)])
    media_selector.main()


def test_photo_diversity_gate_zero_cross_chapter_and_headless_wikimedia(monkeypatch, live_media_manifest_preflight, repo_ast_cache):
    """Episode achieves >=95% unique photo diversity with 0 cross-chapter reuse, and Wikimedia search works headless without requests."""
    rep = live_media_manifest_preflight
    div = rep["photo_diversity"]
    assert div["unique_photo_diversity_ratio"] >= 0.95, f"Diversity below 95%: {div}"
    assert div["cross_chapter_reuse_count"] == 0, f"Cross-chapter reuse found: {div['cross_chapter_reused_photos']}"
    assert div["passed"] is True
    assert rep["schema_uniform"] is True
    assert rep["unused_paths"] == []
    assert rep["diversity_passed"] is True
    # Verify S03ExpansionCost no longer uses the UN Conference Room XIX plate (ch02_04/delivery_boxes.jpg)
    s01_tree = repo_ast_cache.get_tree(REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters" / "shots01_opening.py")
    s01_strings = repo_ast_cache.string_constants(s01_tree)
    assert not any("delivery_boxes.jpg" in s for s in s01_strings)
    assert any("s03_pocket_baghdad_tigris.jpg" in s for s in s01_strings)
    # Verify fetch_wikimedia_candidates works when _safe_http_get is monkeypatched even if requests is absent
    monkeypatch.setitem(sys.modules, "requests", None)
    wm_payload = {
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
    monkeypatch.setattr(media_selector, "_safe_http_get", lambda *a, **k: FakeHttpResponse(200, json_payload=wm_payload))
    hits = media_selector.fetch_wikimedia_candidates("Baghdad Tigris", media_selector.load_allowed_domains())
    assert len(hits) == 1
    assert hits[0]["width"] == 5000


def test_cultural_signage_metadata_and_ocr_denylist():
    """Cultural/signage metadata denylist, positive anchors, and OCR screening reject off-subject/foreign plates."""
    assert media_selector.SCREENING_SCHEMA_VERSION == 8
    for sample in (
        "Historic church bell tower with crucifix in city square",
        "Gothic cathedral steeple overlooking town",
        "Western heraldic coat of arms above arched hall",
        "Stone plaque with Latin inscription IN MEMORIAM",
        "Political campaign poster عزم وبناء on street billboard",
        "Election billboard vote for candidate",
        "Empty dining chairs around wooden table",
        "Chairs in a meeting room (Unsplash)",
        "Conference room behind glass (Unsplash)",
    ):
        assert media_selector.is_metadata_clean(sample, "") is False, f"Expected rejection for: {sample}"
    assert media_selector.is_metadata_clean("Baghdad Tigris riverfront skyline at night", "Public domain photograph of Baghdad Iraq") is True
    # Positive geographic and domain anchor verification rejects false substring hits, archival scans, and labeled maps
    assert media_selector.verify_positive_geo_and_domain_anchors(
        "Baghdad Iraq cafe street",
        title="File:Johnny Baghdad's Café, Masham, North Yorkshire.jpg",
        categories="Cafés in North Yorkshire|Masham",
        url="https://upload.wikimedia.org/wikipedia/commons/a/a1/Johnny_Baghdad%27s_Caf%C3%A9.jpg",
    )
    assert media_selector.verify_positive_geo_and_domain_anchors(
        "ministry treasury budget document",
        title="File:U.S. TREASURY NEWS BULLETIN 1919.jpg",
        categories="Library of Congress|Newspapers",
        url="https://upload.wikimedia.org/wikipedia/commons/b/b1/U.S._TREASURY_NEWS_BULLETIN.jpg",
    )
    assert media_selector.verify_positive_geo_and_domain_anchors(
        "data center cloud infrastructure",
        title="File:Data center infrastructure in the United States.jpg",
        categories="Maps of the United States",
        url="https://upload.wikimedia.org/wikipedia/commons/c/c1/Data_center_infrastructure_in_the_United_States.jpg",
    )
    assert len(media_selector.clean_manifest_description("x" * 260, max_len=200)) <= 200
    for ocr_sample in ("IN MEMORIAM 1920", "ANNO DOMINI", "Coat of Arms", "Bell Tower", "Crucifix", "عزم وبناء", "Election Billboard"):
        flags = media_selector.scan_ocr_foreign_text(ocr_sample)
        assert any(f.startswith("ocr_watermark:") for f in flags), f"OCR_FORBIDDEN_RE failed to flag {ocr_sample!r}: {flags}"


def test_ch12_replacements_and_148_entry_manifest_preflight(live_media_manifest_preflight, repo_ast_cache):
    """Replaced Ch12 plates are schema v6, zero automated_* entries exist, and manifest passes preflight."""
    records = repo_ast_cache.get_json(media_selector.MANIFEST_JSON)
    by_path = {r["path"]: r for r in records}
    old_defective_fragments = (
        "chairs_in_a_meeting_room",
        "conference_room_behind_glass",
        "2013_street_baghdad_iraq_8559351701",
        "%d8%b3%d8%a7%d8%b9%d8%a9_%d8%a7%d9%84%d9%82%d8%b4%d9%84%d8%a9",
    )
    for rel in (
        "ch11_14/pexels_7968067.jpg",
        "ch11_14/pexels_3778622.jpg",
        "ch11_14/s100_competitor_not_unifier.jpg",
        "ch11_14/s101_central_bank_monetary.jpg",
    ):
        rec = by_path[rel]
        assert rec["screening_schema_version"] == 8
        assert float(rec.get("vision_semantic_score") or 0.0) >= 0.70
        assert len(str(rec.get("description") or "")) <= 200
        assert not str(rec.get("screening_method", "")).startswith("automated_")
        assert media_selector.is_metadata_clean(rec.get("attribution", ""), url=rec["source_url"]) is True
        assert all(frag not in rec["source_url"].lower() for frag in old_defective_fragments)
    assert [r["path"] for r in records if str(r.get("screening_method", "")).strip().lower().startswith("automated_")] == []
    rep = live_media_manifest_preflight
    assert rep["schema_uniform"] is True and rep["total_assets"] == 145
    assert rep["unused_paths"] == [] and rep["invalid_provenance_paths"] == []
    assert rep["photo_diversity"]["cross_chapter_reuse_count"] == 0 and rep["photo_diversity"]["unique_photo_diversity_ratio"] >= 0.95


@pytest.mark.requires_pil
def test_keyless_providers_wikimedia_retry_loc_svg_archive_cdn_and_ai_provenance(tmp_path: Path, monkeypatch, pil_image):
    """Verify Wikimedia JSON-error retry, LoC SVG rejection, Archive.org CDN allowlist, and AI native provenance."""
    allowed = media_selector.load_allowed_domains()
    assert media_selector.is_url_allowed("https://dn710907.ca.archive.org/0/items/x/photo.jpg", allowed) is True
    assert media_selector.is_url_allowed("https://ia800102.us.archive.org/0/items/x/photo.jpg", allowed) is True
    assert media_selector.is_url_allowed("https://evil.archive.org/0/items/x/photo.jpg", allowed) is False
    assert media_selector.is_url_allowed("https://127.0.0.1/photo.jpg", allowed) is False
    # Wikimedia HTTP 200 cirrussearch-too-busy-error retries and raises when exhausted with raise_on_error=True
    wm_calls = {"n": 0}
    monkeypatch.setattr(media_selector.time, "sleep", lambda _s: None)
    def _wm_busy(*_a, **_kw):
        wm_calls["n"] += 1
        return type("_R", (), {"status_code": 200, "json": lambda self: {"error": {"code": "cirrussearch-too-busy-error", "info": "busy"}}})()
    monkeypatch.setattr(media_selector, "_safe_http_get", _wm_busy)
    with pytest.raises(RuntimeError, match="cirrussearch-too-busy-error"):
        media_selector.fetch_wikimedia_candidates("Baghdad", allowed, raise_on_error=True)
    assert wm_calls["n"] >= 3
    # Library of Congress rejects .svg and /static/images/ placeholders and never fabricates 3840x2160
    assert media_selector._extract_loc_image_candidate(
        {"image_url": ["https://www.loc.gov/static/images/original-format/group-of-images.svg"]}, allowed
    ) == ("", 0, 0)
    loc_url, loc_w, loc_h = media_selector._extract_loc_image_candidate(
        {"image_url": ["https://tile.loc.gov/image-services/iiif/service:pnp:ppmsca:12345/full/pct:100/0/default.jpg"]}, allowed
    )
    assert loc_url.startswith("https://tile.loc.gov/image-services/iiif/") and (loc_w, loc_h) != (3840, 2160)
    # AI fallback records true pre-resize native 1536x1024 dimensions and is_8k=False
    out_jpg = tmp_path / "ai_plate.jpg"
    meta = media_selector.generate_ai_4k_plate(
        "ch01/ai_plate.jpg",
        out_jpg,
        prompt="Baghdad civic plaza",
        width=7680,
        height=4320,
        provider=lambda **_kw: pil_image.new("RGB", (1536, 1024), (24, 32, 48)),
    )
    assert meta["source_width"] == 1536 and meta["source_height"] == 1024
    assert meta["plate_width"] == 7680 and meta["plate_height"] == 4320
    assert meta["is_4k"] is False and meta["is_8k"] is False


def test_foreign_institution_denylist_ocr_and_semantic_mismatch_guards():
    """Verify expanded editorial denylist, OCR forbidden regex, and semantic mismatch guards block audited off-subject plates."""
    for bad in (
        "Dail Eireann legislative chamber Dublin",
        "Missouri Supreme Court courtroom interior",
        "Cornell University Baker Lab chemistry glassware",
        "Beijing Asia Financial Center lobby",
        "CBR Building Brussels lounge",
        "Winter quilt retail packaging",
        "DCI corporate wall logo office",
    ):
        assert media_selector.is_metadata_clean(bad, "") is False, f"Should reject: {bad}"
    for ocr_text in ("Winter quilt", "DCI", "DAIL EIREANN", "MISSOURI SUPREME COURT"):
        flags = media_selector.scan_ocr_foreign_text(ocr_text)
        assert any(f.startswith("ocr_watermark:") for f in flags), f"Should flag OCR: {ocr_text!r}"
    # Semantic mismatch guards reject airport, chemistry, parking-lot, and open-water candidates for institutional/server queries
    assert media_selector._semantic_relevance_score("Baghdad ministry office", "Airport terminal passengers baggage claim") == 0.0
    assert media_selector._semantic_relevance_score("University science building", "Chemistry flask beaker titration glassware") == 0.0
    assert media_selector._semantic_relevance_score("Baghdad civic skyline", "Pickup truck parking lot asphalt") == 0.0
    assert media_selector._semantic_relevance_score("Data center server racks", "Ocean yacht marina open water waves") == 0.0


def test_discover_referenced_assets_classdef_only(tmp_path: Path, monkeypatch):
    """discover_referenced_assets() scopes to ast.ClassDef only, ignoring uncalled module-level legacy stubs."""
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


def test_provenance_ban_automated_and_empty_screening_method(tmp_path: Path):
    """Both preflight_media_manifest and qc_local ban visual_verified=True with automated_* or empty screening_method."""
    import pipeline.qc_local as qc_local
    manifest_file = tmp_path / "media_manifest.json"
    bad_entries = [
        make_manifest_entry(
            "ch02_04/auto_bad.jpg",
            canonical=True, source_url="https://upload.wikimedia.org/wikipedia/commons/a/a1/Baghdad_Auto.jpg",
            source_width=4096,
            source_height=2304,
            content_sha256="1" * 64,
        ),
        make_manifest_entry(
            "ch02_04/empty_bad.jpg",
            canonical=True, source_url="https://upload.wikimedia.org/wikipedia/commons/a/a2/Baghdad_Empty.jpg",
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


def test_geographic_and_editorial_denylist_hardening():
    """Geographic mismatch check rejects foreign cities on Iraqi/MENA queries and expanded denylist blocks bad scenes."""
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
        cand = {"title": foreign_title, "description": "Modern skyscraper district", "categories": "Cityscapes", "width": 7680, "height": 4320}
        res = media_selector.score_candidate_relevance("Baghdad Iraq government finance skyline", cand)
        assert res["accepted"] is False, f"Expected geographic mismatch rejection for {foreign_title!r}, got {res}"
        assert any(
            ("geo" in r or "editorial_denylist" in r) for r in res["rejection_reasons"]
        ), f"Unexpected reasons: {res['rejection_reasons']}"


def test_same_series_wikimedia_reuse_limit(tmp_path: Path):
    """qc_local flags >2 plates sharing the same Wikimedia Commons photo series stem."""
    import pipeline.qc_local as qc_local
    manifest_file = tmp_path / "media_manifest.json"
    entries = [
        make_manifest_entry(
            f"ch05_07/oil_{i}.jpg",
            canonical=True, source_url=f"https://upload.wikimedia.org/wikipedia/commons/a/a{i}/Ministry_of_Oil_Baghdad_0{i}.jpg",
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


def test_discover_referenced_assets_excludes_product_logos():
    """Verify discover_referenced_assets ignores product logos loaded via load_product_logo, logo_file=, or products/."""
    live_refs = media_selector.discover_referenced_assets()
    assert not any(r.endswith(("ur_portal.png", "superqi.png")) or r.startswith("products/") for r in live_refs)
    tree = ast.parse(
        'class S01Demo:\n'
        '    def construct(self):\n'
        '        a = load_product_logo("ur_portal.png")\n'
        '        b = smartphone_mockup(logo_file="superqi.png")\n'
        '        c = load_real_photo("products/custom_brand.png")\n'
        '        d = load_real_photo("ch02_04/active_plate.jpg")\n'
    )
    assets, _callees = media_selector._extract_ast_image_literals_and_calls(
        tree.body[0], media_selector.REAL_DIR, media_selector.REAL_DIR.resolve()
    )
    assert assets == {"ch02_04/active_plate.jpg"}


def test_semantic_first_4k_vs_8k_ranking(monkeypatch):
    """Semantic relevance strictly outranks 8K resolution; 8K breaks ties only within the 0.05 band."""
    allowed = media_selector.load_allowed_domains()
    query = "Baghdad parliament chamber"
    u_8k = "https://upload.wikimedia.org/wikipedia/commons/a/a1/Barely_8K_Baghdad.jpg"
    u_4k = "https://upload.wikimedia.org/wikipedia/commons/b/b2/Perfect_4K_Baghdad_Parliament_Chamber.jpg"
    def _page(title, w, h, url, artist, desc, cats):
        return {"title": title, "imageinfo": [{"mime": "image/jpeg", "width": w, "height": h, "url": url, "extmetadata": {
            "LicenseShortName": {"value": "CC BY-SA 4.0"}, "Artist": {"value": artist},
            "ImageDescription": {"value": desc}, "Categories": {"value": cats},
        }}]}
    pages = {
        "1": _page("File:Barely_8K_Baghdad.jpg", 8192, 4608, u_8k, "Photog A", "Baghdad street near parliament", "Baghdad"),
        "2": _page("File:Perfect_4K_Baghdad_Parliament_Chamber.jpg", 3840, 2160, u_4k, "Photog B", "Baghdad parliament chamber interior", "Baghdad Parliament Chamber"),
    }
    wm_ranked = media_selector._parse_wikimedia_pages(pages, query, allowed)
    assert [r["url"] for r in wm_ranked] == [u_4k, u_8k]
    monkeypatch.setattr(media_selector, "fetch_wikimedia_candidates", lambda *_a, **_kw: [
        {"url": u_8k, "source_domain": "upload.wikimedia.org", "license": "CC BY-SA 4.0", "attribution": "Photog A",
         "title": "Barely 8K Baghdad", "description": "Baghdad street near parliament", "categories": "Baghdad",
         "width": 8192, "height": 4608, "is_4k": True, "is_8k": True},
        {"url": u_4k, "source_domain": "upload.wikimedia.org", "license": "CC BY-SA 4.0", "attribution": "Photog B",
         "title": "Perfect 4K Baghdad Parliament Chamber", "description": "Baghdad parliament chamber seats",
         "categories": "Parliament", "width": 3840, "height": 2160, "is_4k": True, "is_8k": False},
    ])
    for fn_name in ("fetch_openverse_candidates", "fetch_loc_candidates", "fetch_nasa_candidates", "fetch_wellcome_candidates", "fetch_archive_org_candidates"):
        monkeypatch.setattr(media_selector, fn_name, lambda *_a, **_kw: [])
    assert [r["url"] for r in media_selector.fetch_multidomain_4k_candidates(query, allowed)] == [u_4k, u_8k]


def test_unconditional_foreign_brand_and_non_orbital_iss_rejection():
    """Foreign landmarks/US states, corporate brands, and non-orbital ISS plates are rejected unconditionally."""
    # Foreign US courthouse rejected even when query has NO MENA_GEO_TOKENS
    foreign_cand = {
        "title": "Chase County Courthouse in Kansas",
        "description": "Legislative government building",
        "url": "https://upload.wikimedia.org/wikipedia/commons/8/8f/Chase_County_Courthouse.jpg",
        "license": "CC0", "width": 8160, "height": 6120,
    }
    res_geo = media_selector.score_candidate_relevance("modern government legislative building", foreign_cand)
    assert res_geo["accepted"] is False and "geographic_mismatch" in res_geo["rejection_reasons"]
    # Corporate brand (Microsoft/Bing/IBM/Apple) rejected unconditionally
    for brand_title in ("Microsoft Bing Maps datacenter server hall", "IBM supercomputer datacenter racks", "Apple server rack datacenter"):
        brand_cand = {
            "title": brand_title, "description": "datacenter server racks",
            "url": "https://upload.wikimedia.org/wikipedia/commons/5/53/Datacenter.jpg",
            "license": "CC BY 2.0", "width": 5616, "height": 3744,
        }
        res_brand = media_selector.score_candidate_relevance("datacenter server racks", brand_cand)
        assert res_brand["accepted"] is False and "corporate_brand_mismatch" in res_brand["rejection_reasons"]
    # ISS orbital photo rejected for ground-level Baghdad query, accepted for explicit orbital ISS query
    iss_cand = {
        "title": "ISS074-E-433645 - View of Iraq",
        "description": "Baghdad Tigris river skyline from space",
        "url": "https://upload.wikimedia.org/wikipedia/commons/8/8c/ISS074-E-433645_-_View_of_Iraq.jpg",
        "license": "Public domain", "width": 8256, "height": 5504,
    }
    res_ground = media_selector.score_candidate_relevance("Baghdad Tigris river skyline Iraq", iss_cand)
    assert res_ground["accepted"] is False and "non_orbital_iss_mismatch" in res_ground["rejection_reasons"]
    res_orbital = media_selector.score_candidate_relevance("NASA ISS orbital view of Iraq Baghdad", iss_cand)
    assert res_orbital["accepted"] is True and "non_orbital_iss_mismatch" not in res_orbital["rejection_reasons"]


def test_commercial_derivative_open_license_gate():
    """Centralized token-aware license gate enforces commercial+derivative-safe open licenses everywhere."""
    for good in (
        "CC0", "CC0 1.0", "CC0 Public Domain", "Public Domain", "Public domain",
        "PDM", "Public Domain Mark 1.0", "CC-BY", "CC BY 4.0", "CC BY-SA 4.0",
        "CC-BY-SA 3.0", "Pexels", "Pixabay", "Unsplash",
    ):
        assert media_selector.is_commercial_derivative_open_license(good) is True, f"Should allow: {good!r}"
    restricted_probes = (
        "", "   ", "NC", "ND", "BY-ND", "CC BY-NC-SA", "CC BY-ND",
        "Fair use", "All Rights Reserved", "In Copyright", "Copyrighted",
        "Wikimedia Commons Open License", "No restrictions", "FAL", "UPD", "PD-NC",
    )
    for bad in restricted_probes:
        assert media_selector.is_commercial_derivative_open_license(bad) is False, f"Should reject: {bad!r}"
        assert media_selector.is_metadata_clean("Baghdad skyline", "Clean photo", bad) is False
        assert media_selector._score_candidate(3840, 2160, bad) == -1.0
    cand = {
        "title": "Baghdad skyline sunset",
        "description": "Baghdad Tigris riverfront",
        "url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/Baghdad.jpg",
        "license": "CC BY-NC-SA 4.0", "width": 4096, "height": 2304,
    }
    verdict = media_selector.score_candidate_relevance("Baghdad skyline", cand)
    assert verdict["accepted"] is False and verdict["score"] == 0.0
    assert "restricted_or_missing_license" in verdict["rejection_reasons"]


def test_rebuilt_providers_wikimedia_openverse_loc_wellcome_archive_smithsonian(monkeypatch):
    """Institutional providers enforce strict open-license gates and real IIIF/API dimensions."""
    allowed, wm_u = media_selector.load_allowed_domains(), "https://upload.wikimedia.org/wikipedia/commons/a/"
    assert media_selector._parse_wikimedia_pages({
        "1": {"title": "File:Baghdad_no_lic.jpg", "imageinfo": [{"mime": "image/jpeg", "width": 4096, "height": 2304, "url": f"{wm_u}a1/Baghdad_no_lic.jpg", "extmetadata": {}}]},
        "2": {"title": "File:Baghdad_nd.jpg", "imageinfo": [{"mime": "image/jpeg", "width": 4096, "height": 2304, "url": f"{wm_u}a2/Baghdad_nd.jpg", "extmetadata": {"LicenseShortName": {"value": "CC BY-ND 4.0"}}}]},
    }, "Baghdad", allowed) == []
    monkeypatch.setenv("OPENVERSE_ACCESS_TOKEN", "tok")
    ov_params: list[dict] = []
    monkeypatch.setattr(media_selector, "_fetch_api_json", lambda _a, _al, *, params=None, **_kw: ov_params.append(dict(params or {})) or {"results": [
        {"url": f"{wm_u}a{i}/{n}.jpg", "width": 4096, "height": 2304, "title": "Baghdad", "license": lic} for i, (n, lic) in enumerate([("A", ""), ("B", "by-nd"), ("C", "by-sa")], 1)
    ]})
    ov_hits = media_selector.fetch_openverse_candidates("Baghdad", allowed)
    assert ov_params[0]["license_type"] == "commercial,modification" and len(ov_hits) == 1 and ov_hits[0]["license"] == "CC-BY-SA"
    iiif_thumb = "https://tile.loc.gov/image-services/iiif/service:pnp:ppmsca:9999/full/pct:25/0/default.jpg#w=320&h=240"
    loc_url, loc_w, loc_h = media_selector._extract_loc_image_candidate({"image_url": [iiif_thumb]}, allowed)
    assert loc_url.endswith("/full/pct:100/0/default.jpg") and (loc_w, loc_h) == (0, 0)
    monkeypatch.setattr(media_selector, "_fetch_api_json", lambda api, *_a, **_kw: {"width": 5000, "height": 3333} if "info.json" in api else {"results": [
        {"title": "Restricted item", "access_restricted": True, "rights": ["No known restrictions on publication."], "image_url": [iiif_thumb]},
        {"title": "Unknown rights", "access_restricted": False, "rights": [], "image_url": [iiif_thumb]},
        {"title": "Open PD item", "access_restricted": False, "rights": ["No known restrictions on publication."], "image_url": [iiif_thumb]},
    ]})
    loc_hits = media_selector.fetch_loc_candidates("Baghdad", allowed)
    assert len(loc_hits) == 1 and loc_hits[0]["license"] == "Public Domain" and (loc_hits[0]["width"], loc_hits[0]["height"]) == (5000, 3333)
    monkeypatch.setattr(media_selector, "_fetch_api_json", lambda api, *_a, **_kw: {"width": 4800, "height": 3200} if "info.json" in api else {"results": [{"id": "w1", "source": {"title": "Baghdad"}, "locations": [{"url": "https://iiif.wellcomecollection.org/image/V1/info.json", "license": {}}]}]})
    assert media_selector.fetch_wellcome_candidates("Baghdad", allowed) == []
    ia_params: list[dict] = []
    monkeypatch.setattr(media_selector, "_fetch_api_json", lambda _a, *_args, params=None, **_kw: ia_params.append(dict(params or {})) or {"response": {"docs": []}})
    media_selector.fetch_archive_org_candidates("Baghdad", allowed)
    assert "AND licenseurl:*creativecommons.org*" in ia_params[0]["q"]
    assert media_selector.is_metadata_clean("Archivist via Internet Archive (Baghdad skyline)", "", "CC-BY") is True
    assert media_selector.is_metadata_clean("Internet Archive Book Images scan", "", "Public Domain") is False
    monkeypatch.setenv("SMITHSONIAN_API_KEY", "si-key")
    _si = lambda t, m: {"title": t, "content": {"descriptiveNonRepeating": {"online_media": {"media": [m]}}}}
    monkeypatch.setattr(media_selector, "_fetch_api_json", lambda *_a, **_kw: {"response": {"rows": [
        _si("Empty access", {"content": "https://ids.si.edu/ids/deliveryService?id=1", "usage": {"access": ""}, "width": 5000, "height": 3000}),
        _si("Unknown dims", {"content": "https://ids.si.edu/ids/deliveryService?id=2", "usage": {"access": "CC0"}}),
        _si("Valid CC0 4K", {"content": "https://ids.si.edu/ids/deliveryService?id=3", "usage": {"access": "CC0"}, "width": 4500, "height": 3000}),
    ]}})
    si_hits = media_selector._fetch_provider_candidates("smithsonian", "Baghdad", allowed)
    assert len(si_hits) == 1 and (si_hits[0]["width"], si_hits[0]["height"]) == (4500, 3000)


def test_manifest_utm_stripping_and_zero_tracking_urls(repo_ast_cache):
    """normalize_manifest_entry strips utm_* params while preserving other params, and committed manifest has 0 utm_* URLs."""
    sample = make_manifest_entry(
        "ch02_04/utm_test.jpg",
        canonical=True, source_url="https://upload.wikimedia.org/wikipedia/commons/a/a1/Ok.jpg?utm_source=commons&keep=1&utm_campaign=info&v=2",
    )
    assert sample["source_url"] == "https://upload.wikimedia.org/wikipedia/commons/a/a1/Ok.jpg?keep=1&v=2"
    records = repo_ast_cache.get_json(media_selector.MANIFEST_JSON)
    assert [r["path"] for r in records if "utm_" in r.get("source_url", "").lower()] == []
    assert [r["path"] for r in records if not media_selector.is_commercial_derivative_open_license(r.get("license", ""))] == []
    assert len({r["source_url"] for r in records}) == len(records)


_BANNED_OFF_SUBJECT_URLS = (
    "Ancient_Borsippa_City.jpg", "Ziad_Zukkari_-_Baghdad_Door-_Raqa_Historical_Market.jpg",
    "Al-Ridwani_Mosque_Prayer_Hall_Mosul.jpg", "Alhasun_Museum_in_Basra_07.jpg",
    "Cabinet_meeting.jpg", "Basra%2CShatt-Al-Arab.jpg", "Karama%2C_Baghdad%2C_Iraq_-_panoramio.jpg",
    "Woman_writes_in_a_notebook_while_sitting_on_a_chair.jpg", "Bazaar_in_Kirkuk%27s_city_center_01.jpg",
    "Paying_with_a_Credit_Card_%2828886645201%29.jpg", "%D8%B3%D9%88%D9%82_%D8%A7%D9%84%D8%B5%D9%81%D8%A7%D9%81%D9%8A%D8%B1_%283%29.jpg",
    "Control_Room_of_LIGO_at_Hanford", "Xiaomi_Redmi_Note_10_Pro.jpg", "Al_Ukhaidir_Fortress_Karbala.jpg",
    "%D8%AA%D9%84_%D9%86%D8%A7%D8%AF%D8%B1_%D8%A7%D9%84%D8%A3%D8%AB%D8%B1%D9%8A", "Dewan_Tun_Canselor",
    "Congressional_Plaza_Container_Store_Rockville_MD", "Haji_Shariatullah_Bazaar", "Fukuoka_Art_Museum",
    "Wasserstadtbr%C3%BCcke_Berlin", "Karamyshevsky_bridge_and_lock_at_night", "Akademkniga_bookshop_01.jpg",
    "Kahramanmara%C5%9F_Bazaar_2024_8217.jpg", "Signing_ceremony_for_Affordable_Homes_Act", "NASA_astronaut_Jonny_Kim",
    "Zhivopisny_Bridge_02.jpg", "2017_Constitution_of_Thailand_Manuscript_02.jpg", "Old_Parliament_House_in_Adelaide",
    "Person_capturing_a_sunset_on_a_smartphone.jpg", "Part_of_an_IKEA_bookshelf_with_popular_fiction_etc.jpg",
    "Am486dx2-66", "Zamek_Prezydenta_RP", "Hol_w_Zamku_Prezydenta_RP", "Pal%C3%A1cio_da_Inconfid%C3%AAncia",
    "IA_Financial_Group_headquarters_in_Quebec_City.jpg", "Financial_District_Oct_2026_109.jpg",
    "Financial_District_Oct_2026_110.jpg", "Oukitel_WP6_phone.jpg", "Easton_Utilities_Fiber_Optic_Cable_Work_Demonstration",
    "District_Server_Station%2C_Kushtia.jpg", "Regional_Server_Station%2C_Faridpur.jpg",
    "Al-Nabi_Yunus_Mosque_-_Nineveh_-_Mosul_-_Iraq_02.jpg", "Al-Nabi_Yunus_Mosque_-_Nineveh_-_Mosul_-_Iraq_03.jpg",
    "Al-Ridwani_Mosque_Mihrab_Mosul.jpg", "Bakr_Efendi_Mosque_Entrance_Mosul.jpg",
    "معرض_لمقتنيات_وأدوات_ديانة_الصابئة_المندائية_في_العراق_01.jpg", "%D9%85%D8%B9%D8%B1%D8%B6_%D9%84%D9%85%D9%82%D8%AA%D9%86%D9%8A%D8%A7%D8%AA",
    "Maura_Healey_signing_the_Affordable_Homes_Act", "Kim_Driscoll_and_Lydia_Edwards_at_signing",
    "Slemani_Cigarette_Factory_01.jpg", "Slemani_Cigarette_Factory_03.jpg", "Alhasun_Museum_in_Basra_02.jpg",
    "Chibayish_Marshes_in_Iraq_01.jpg", "Chibayish_Marshes_in_Iraq_02.jpg", "Darwin_%28AU%29%2C_Parliament_House",
    "Art_Installation_on_Baghdad_St.jpg", "Arthur_Ortiz%2C_assembling_sets", "%D8%AF%D9%88%D8%B3%DA%A9%DB%8C.jpg",
    "Al-Saigh_School_Inscription_Mosul.jpg", "Mary_McLeod_Bethune_Council_House_NHS.jpg",
    "Android_Foldable_Smartphone.jpg", "Clock%2C_mantel_%2851361135060%29.jpg",
)
_VERIFIED_8K_FLAGGED_PATHS = (
    "s04_dollar_central_bank_baghdad.jpg", "ch02_04/wallet_coins.jpg", "ch05_07/baghdad_path.jpg",
    "ch02_04/kirkuk_bazaar2.jpg", "ch08_10/s60_standalone_or_merged.jpg",
    "ch08_10/bridge_night.jpg", "ch08_10/s62_ministry_name_shrunk.jpg", "ch08_10/phone_paper_fix.jpg",
    "ch11_14/s92b_data_governance_controls.jpg", "ch11_14/s107_governance_real_problem.jpg",
    "ch11_14/s124_end_bridge_science_story.jpg",
)
_REPLACED_LEGACY_PLATE_PATHS = (
    "s03_pocket_baghdad_tigris.jpg", "ch05_07/s36_why_ministry_born.jpg", "ch05_07/s53_budget_modern_office.jpg",
    "ch05_07/s53e_budget_dates_baghdad_view.jpg", "ch08_10/dawn_baghdad.jpg", "ch08_10/office_night_fix.jpg",
    "ch08_10/phone_blank.jpg", "ch08_10/s68_merged2015_science_lab.jpg", "ch08_10/signing_directive_fix.jpg",
    "ch11_14/baghdad_skyline.jpg", "ch11_14/baghdad_view_crop.jpg", "ch11_14/calendar.jpg",
    "ch11_14/pexels_7968067.jpg", "ch11_14/s102_gtmi_index_recall.jpg", "ch11_14/s110_gtmi_benchmark_tigris.jpg",
    "ch11_14/s114_hundred_day_plan.jpg", "ch11_14/s118_transparent_savings_audit.jpg",
    "ch11_14/s121_subscribe_january_return.jpg",
    "ch11_14/s121b_who_pays_who_benefits.jpg", "ch11_14/signing.jpg",
)


def test_off_subject_plates_eliminated_and_verified_8k_coverage(repo_ast_cache):
    """All banned off-subject/legacy URLs are absent and replaced plates meet verified 4K/8K coverage."""
    manifest_text = repo_ast_cache.get_text(media_selector.MANIFEST_JSON)
    records = json.loads(manifest_text)
    by_path = {r["path"]: r for r in records}
    for banned in _BANNED_OFF_SUBJECT_URLS:
        assert banned not in manifest_text, f"Off-subject plate {banned!r} still present in media_manifest.json"
    for rel in _VERIFIED_8K_FLAGGED_PATHS:
        rec = by_path[rel]
        assert int(rec["source_width"]) >= 3840 and int(rec["source_height"]) >= 2160
        assert rec["visual_verified"] is True and rec["screening_passed"] is True
        assert rec.get("content_sha256") and not str(rec.get("screening_method", "")).startswith("automated_")
    for rel in _REPLACED_LEGACY_PLATE_PATHS:
        rec = by_path[rel]
        assert int(rec["source_width"]) >= 3840 and int(rec["source_height"]) >= 2160, f"{rel} must be >= 4K"
        assert rec["plate_width"] == 7680 and rec["plate_height"] == 4320
        assert rec["visual_verified"] is True and rec["screening_passed"] is True
        assert rec.get("content_sha256") and not str(rec.get("screening_method", "")).startswith("automated_")
    native_8k_count = sum(1 for r in records if r.get("is_8k") is True)
    assert native_8k_count >= 73, f"Expected >= 73 verified native 8K plates, got {native_8k_count}/{len(records)}"


def test_smithsonian_wellcome_loc_provider_adapters(monkeypatch):
    """Rebuilt institutional adapters parse Smithsonian resources, scan all Wellcome locations, and handle non-numeric LoC dims."""
    allowed = media_selector.load_allowed_domains()
    monkeypatch.setenv("SMITHSONIAN_API_KEY", "si-key")
    probed_urls: list[str] = []
    monkeypatch.setattr(media_selector, "_probe_remote_image_dimensions", lambda u, *_a, **_kw: (probed_urls.append(u) or (4000, 2666)) if "need-probe" in u else (0, 0))
    _si_row = lambda title, content, resources: {"title": title, "content": {"descriptiveNonRepeating": {"online_media": {"media": [{"content": content, "usage": {"access": "CC0"}, "resources": resources}]}}}}
    monkeypatch.setattr(media_selector, "_fetch_api_json", lambda *_a, **_kw: {"response": {"rows": [
        _si_row("Baghdad archive photo", "https://ids.si.edu/ids/deliveryService?id=screen", [
            {"label": "Thumbnail Image", "url": "https://ids.si.edu/ids/deliveryService?id=thumb", "width": 640, "height": 420},
            {"label": "High-resolution JPEG", "url": "https://ids.si.edu/ids/deliveryService?id=hires", "width": 5200, "height": 3466},
        ]),
        _si_row("Baghdad probe fallback", "https://ids.si.edu/ids/deliveryService?id=need-probe", [{"label": "High-resolution JPEG", "url": "https://ids.si.edu/ids/deliveryService?id=need-probe"}]),
    ]}})
    si_hits = media_selector._fetch_provider_candidates("smithsonian", "Baghdad", allowed)
    assert len(si_hits) == 2 and si_hits[0]["url"].endswith("id=hires") and (si_hits[0]["width"], si_hits[0]["height"]) == (5200, 3466)
    assert si_hits[1]["url"].endswith("id=need-probe") and (si_hits[1]["width"], si_hits[1]["height"]) == (4000, 2666)
    assert probed_urls == ["https://ids.si.edu/ids/deliveryService?id=need-probe"]
    monkeypatch.setattr(media_selector, "_fetch_api_json", lambda api, *_a, **_kw: {"width": 4800, "height": 3200} if "info.json" in api else {
        "results": [{"id": "w-multi", "source": {"title": "Baghdad historical map"}, "locations": [
            {"url": "https://wellcomecollection.org/works/abc123", "license": {"id": "cc-by", "label": "CC BY 4.0"}},
            {"url": "https://iiif.wellcomecollection.org/image/V00999.jpg/info.json", "license": {"id": "cc-by", "label": "CC BY 4.0"}},
        ]}]
    })
    wc_hits = media_selector.fetch_wellcome_candidates("Baghdad", allowed)
    assert len(wc_hits) == 1 and wc_hits[0]["url"] == "https://iiif.wellcomecollection.org/image/V00999.jpg/full/max/0/default.jpg"
    assert (wc_hits[0]["width"], wc_hits[0]["height"]) == (4800, 3200)
    iiif_url = "https://tile.loc.gov/image-services/iiif/service:pnp:ppmsca:54321/full/pct:25/0/default.jpg"
    monkeypatch.setattr(media_selector, "_fetch_api_json", lambda api, *_a, **_kw: {"width": "4600", "height": "3066"} if "54321/info.json" in api else (
        {"width": "N/A", "height": "unknown"} if "info.json" in api else {"results": [
            {"title": "Valid fallback", "access_restricted": False, "rights": ["No known restrictions on publication."], "width": "unknown", "height": "N/A", "image_url": [iiif_url]},
            {"title": "Bad info dims", "access_restricted": False, "rights": ["No known restrictions on publication."], "width": "bad", "height": "bad", "image_url": [iiif_url.replace("54321", "99998")]},
        ]}
    ))
    loc_hits = media_selector.fetch_loc_candidates("Baghdad", allowed)
    assert len(loc_hits) == 1 and (loc_hits[0]["width"], loc_hits[0]["height"]) == (4600, 3066)


def test_pixabay_pexels_truthful_dimension_pairing(monkeypatch):
    """Pixabay and Pexels pair original dimensions only with original URLs; downscaled fallbacks use probed dims or drop."""
    allowed = media_selector.load_allowed_domains()
    monkeypatch.setenv("PIXABAY_API_KEY", "pb-key")
    monkeypatch.setenv("PEXELS_API_KEY", "px-key")
    monkeypatch.setattr(
        media_selector,
        "_probe_remote_image_dimensions",
        lambda u, *_a, **_kw: (3840, 2160) if "probed-4k" in u else ((1920, 1080) if "probed-hd" in u else (0, 0)),
    )
    monkeypatch.setattr(
        media_selector,
        "_fetch_api_json",
        lambda api, *_a, **_kw: (
            {"hits": [
                {"id": 1, "tags": "baghdad skyline", "user": "a", "imageURL": "https://cdn.pixabay.com/photo/orig.jpg", "imageWidth": 5000, "imageHeight": 3333},
                {"id": 2, "tags": "baghdad bridge", "user": "b", "fullHDURL": "https://cdn.pixabay.com/photo/probed-4k.jpg", "imageWidth": 6000, "imageHeight": 4000},
                {"id": 3, "tags": "baghdad plaza", "user": "c", "fullHDURL": "https://cdn.pixabay.com/photo/probed-hd.jpg", "imageWidth": 6000, "imageHeight": 4000},
                {"id": 4, "tags": "baghdad street", "user": "d", "largeImageURL": "https://cdn.pixabay.com/photo/unprobed.jpg", "imageWidth": 6000, "imageHeight": 4000},
            ]} if "pixabay.com" in api else {"photos": [
                {"id": 10, "alt": "baghdad skyline", "photographer": "p1", "width": 6000, "height": 4000, "src": {"original": "https://images.pexels.com/photos/10/orig.jpeg"}},
                {"id": 11, "alt": "baghdad bridge", "photographer": "p2", "width": 6000, "height": 4000, "src": {"large2x": "https://images.pexels.com/photos/11/probed-4k.jpeg"}},
                {"id": 12, "alt": "baghdad plaza", "photographer": "p3", "width": 6000, "height": 4000, "src": {"large2x": "https://images.pexels.com/photos/12/probed-hd.jpeg"}},
                {"id": 13, "alt": "baghdad night", "photographer": "p4", "width": 6000, "height": 4000, "src": {"large": "https://images.pexels.com/photos/13/unprobed.jpeg"}},
            ]}
        ),
    )
    pb_hits = media_selector._fetch_provider_candidates("pixabay", "Baghdad", allowed)
    assert [(h["width"], h["height"]) for h in pb_hits] == [(5000, 3333), (3840, 2160)]
    px_hits = media_selector._fetch_provider_candidates("pexels", "Baghdad", allowed)
    assert [(h["width"], h["height"]) for h in px_hits] == [(6000, 4000), (3840, 2160)]


@pytest.mark.requires_pil
def test_probe_remote_image_dimensions_http200_prefix_stream(monkeypatch, pil_image):
    """_probe_remote_image_dimensions reads at most 64 KiB on HTTP 200 with Content-Length > 64 KiB and closes stream."""
    buf = io.BytesIO()
    pil_image.new("RGB", (4000, 2250), (18, 0, 43)).save(buf, format="PNG")
    raw_png = buf.getvalue()
    # Pad well past 64 KiB to simulate a large range-ignoring HTTP 200 response
    large_body = raw_png + (b"\x00" * (200_000 - len(raw_png)))
    state = {"bytes_read": 0, "closed": False}
    def _make_streaming_resp(*_a, **_kw):
        def _chunk_gen(chunk_size: int = 16384):
            for offset in range(0, len(large_body), chunk_size):
                chunk = large_body[offset : offset + chunk_size]
                state["bytes_read"] += len(chunk)
                yield chunk
        resp = FakeHttpResponse(
            200,
            headers={"Content-Type": "image/png", "Content-Length": str(len(large_body))},
            on_close=lambda: state.__setitem__("closed", True),
        )
        resp.iter_content = _chunk_gen
        return resp
    fake_requests = types.SimpleNamespace(get=_make_streaming_resp, api=types.SimpleNamespace(get=object()))
    allowed = media_selector.load_allowed_domains()
    url = "https://upload.wikimedia.org/wikipedia/commons/a/a1/Large_4k.png"
    monkeypatch.setitem(sys.modules, "requests", fake_requests)
    monkeypatch.setattr(media_selector, "resolve_and_validate_remote_url", lambda u, *_a, **_kw: (u, ("91.198.174.208",), ()))
    w, h = media_selector._probe_remote_image_dimensions(url, allowed)
    assert (w, h) == (4000, 2250)
    assert state["bytes_read"] <= media_selector.HEADER_PROBE_MAX_BYTES
    assert state["closed"] is True


def test_license_negation_manifest_fail_closed_and_ranking(tmp_path: Path, monkeypatch):
    """Pure-Python: license negation, fail-closed manifest remote fetch, exact millipoint ranking, and Arabic law query."""
    for bad in (
        "Not Public Domain", "Not in Public Domain", "Non-PD",
        "CC BY No-Derivatives 4.0", "CC BY-No-Derivs 4.0", "CC BY 4.0 (No-Derivs)",
        "AI Generated", "AI Generated Photo",
    ):
        assert media_selector.is_commercial_derivative_open_license(bad) is False, f"Must reject: {bad!r}"
    allowed = media_selector.load_allowed_domains()
    called_direct = {"n": 0}
    monkeypatch.setattr(media_selector, "_try_fetch_direct_remote", lambda *_a, **_kw: called_direct.__setitem__("n", called_direct["n"] + 1))
    fb_errors: list[dict[str, str]] = []
    res = media_selector._try_manifest_remote(
        "ch01/missing_lic.jpg", tmp_path / "missing_lic.jpg", query="Baghdad skyline", ar_desc="بغداد", motif="skyline",
        allowed=allowed, manifest_index={"ch01/missing_lic.jpg": {"source_url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/Baghdad.jpg"}},
        check_aesthetic_harmony=False, min_harmony_score=0.45, used_urls=set(), fallback_errors=fb_errors,
    )
    assert res is None and called_direct["n"] == 0 and fb_errors and fb_errors[0]["error_type"] == "InvalidManifestLicense"
    c_4k = {"url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/A4k.jpg", "title": "Baghdad", "license": "CC0", "width": 3840, "height": 2160, "dimensions_known": True}
    c_8k = {"url": "https://upload.wikimedia.org/wikipedia/commons/a/a2/B8k.jpg", "title": "Baghdad", "license": "CC0", "width": 7680, "height": 4320, "dimensions_known": True}
    for fn_name in ("fetch_openverse_candidates", "fetch_loc_candidates", "fetch_nasa_candidates", "fetch_wellcome_candidates", "fetch_archive_org_candidates"):
        monkeypatch.setattr(media_selector, fn_name, lambda *_a, **_kw: [])
    monkeypatch.setattr(media_selector, "fetch_wikimedia_candidates", lambda *_a, **_kw: [c_8k, c_4k])
    monkeypatch.setattr(
        media_selector, "score_candidate_relevance",
        lambda _q, cand, **_kw: {"score": 0.70 if cand["width"] == 3840 else 0.65, "accepted": True, "is_4k": cand["width"] >= 3840, "is_8k": cand["width"] >= 7680, "components": {}, "rejection_reasons": []},
    )
    ranked = media_selector.fetch_multidomain_4k_candidates("Baghdad", allowed)
    assert ranked[0]["url"] == c_4k["url"] and ranked[1]["url"] == c_8k["url"]
    assert "courthouse" not in media_selector.ARABIC_TO_ENGLISH_CONCEPTS["قانون"]
    law_cand = {
        "title": "Official legal law document and gavel on wooden desk",
        "description": "Legislative bill signing document",
        "url": "https://upload.wikimedia.org/wikipedia/commons/a/a3/Legal_document.jpg",
        "license": "CC BY 4.0", "width": 4096, "height": 2304,
    }
    law_verdict = media_selector.score_candidate_relevance("legal document law", law_cand, context_ar="مشروع قانون جديد")
    assert law_verdict["accepted"] is True and "geographic_mismatch" not in law_verdict["rejection_reasons"]


@pytest.mark.requires_pil
def test_internal_ai_4k_plate_license_and_preflight(tmp_path: Path, pil_image):
    """Internal studio AI 4K plate passes license gate, metadata hygiene, and preflight_media_manifest."""
    real_dir = tmp_path / "real"
    real_dir.mkdir()
    ai_meta = media_selector.generate_ai_4k_plate(
        "ch01_ai_plate.jpg", real_dir / "ch01_ai_plate.jpg", prompt="Baghdad civic plaza",
        width=3840, height=2160, provider=lambda **_kw: pil_image.new("RGB", (3840, 2160), (24, 32, 48)),
    )
    assert media_selector.is_commercial_derivative_open_license(ai_meta["license"]) is True
    assert media_selector.is_metadata_clean(ai_meta["attribution"], ai_meta["query"], ai_meta["license"]) is True
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps([ai_meta]), encoding="utf-8")
    rep = media_selector.preflight_media_manifest(manifest_path=manifest_path, real_dir=real_dir, verify_live=False, check_unused=False)
    assert rep["denylist_violation_paths"] == []


def test_canonical_manifest_schema_normalizer_empty_report_and_url_contracts(tmp_path: Path):
    """Verify exact CANONICAL_MANIFEST_KEYS schema gate, normalizer visual_verified reset,
    empty-vs-live preflight report key parity, empty remote URL rejection, note checks, and relevance integration."""
    base = make_manifest_entry(
        "ch02_04/clean.jpg",
        canonical=True, source_url="https://upload.wikimedia.org/wikipedia/commons/a/a1/Baghdad_skyline_sunset.jpg",
        source_width=4096,
        source_height=2732,
        content_sha256="a" * 64,
    )
    # 1. _audit_manifest_schema rejects uniform unknown keys even when all records share them
    unknown_recs = [dict(base, custom_extra="x"), dict(base, path="ch02_04/clean2.jpg", custom_extra="y")]
    sch = media_selector._audit_manifest_schema(unknown_recs)
    assert sch["schema_uniform"] is False
    assert set(sch["schema_drift_paths"]) == {"ch02_04/clean.jpg", "ch02_04/clean2.jpg"}
    # 2. normalize_manifest_entry clears visual_verified on empty or automated_* screening_method
    norm_empty = media_selector.normalize_manifest_entry(dict(base, visual_verified=True, screening_method=""))
    norm_auto = media_selector.normalize_manifest_entry(dict(base, visual_verified=True, screening_method="automated_v1"))
    assert norm_empty["visual_verified"] is False and norm_auto["visual_verified"] is False
    # 3. _empty_preflight_report key set matches live preflight_media_manifest exactly
    mpath = tmp_path / "media_manifest.json"
    mpath.write_text(json.dumps([base]), encoding="utf-8")
    live_rep = media_selector.preflight_media_manifest(manifest_path=mpath, real_dir=tmp_path / "r", check_unused=False, manifest_only=True)
    empty_rep = media_selector._empty_preflight_report(manifest_only=True)
    assert set(empty_rep.keys()) == set(live_rep.keys())
    for k in ("diversity_passed", "invalid_provenance_paths", "photo_diversity"):
        assert k in empty_rep
    # 4. Empty source_url on remote/real_photo, stale dims, false native 8K, empty notes, domain mismatch, score drift
    bad_entries = [
        dict(base, path="ch02_04/empty_url.jpg", source_url=""),
        dict(base, path="ch02_04/stale_dim.jpg", source_url="https://upload.wikimedia.org/wikipedia/commons/a/a2/Baghdad_2.jpg", screening_notes="Verified native 8K (8192x5464)"),
        dict(base, path="ch02_04/empty_note.jpg", source_url="https://upload.wikimedia.org/wikipedia/commons/a/a3/Baghdad_3.jpg", screening_notes=""),
        dict(base, path="ch02_04/brand_bad.jpg", source_url="https://upload.wikimedia.org/wikipedia/commons/a/a4/Intel_Core_CPU.jpg", query="server rack datacenter", semantic_score=0.99),
    ]
    mpath.write_text(json.dumps(bad_entries), encoding="utf-8")
    bad_rep = media_selector.preflight_media_manifest(manifest_path=mpath, real_dir=tmp_path / "r", check_unused=False, manifest_only=True)
    assert bad_rep["metadata_valid"] is False
    assert "ch02_04/empty_url.jpg" in bad_rep["invalid_url_paths"]
    assert {"ch02_04/stale_dim.jpg", "ch02_04/empty_note.jpg"}.issubset(set(bad_rep["invalid_note_paths"]))
    assert "ch02_04/brand_bad.jpg" in bad_rep["domain_mismatch_paths"]
    assert "ch02_04/brand_bad.jpg" in bad_rep["semantic_score_drift_paths"]


def test_manifest_8k_ratio_floor_and_off_subject_coherence_guards(tmp_path: Path, write_json):
    """Verify MIN_MANIFEST_NATIVE_8K_RATIO=1.00 and rejection of brand, Iraqi-AR foreign lab, and domestic/sign/riverbank plates."""
    assert qc_local.MIN_MANIFEST_NATIVE_8K_RATIO == 1.00
    wm = "https://upload.wikimedia.org/wikipedia/commons/a/"
    bad_entries = [
        make_manifest_entry(p, canonical=True, source_url=wm + u, query=q, context_ar=ar, source_width=sw, source_height=sh,
                            is_8k=(sw >= 7680 and sh >= 4320), screening_method="visual_inspection_test", screening_notes=f"Verified plate ({sw}x{sh})")
        for p, u, q, ar, sw, sh in [
            ("ch08_10/office_night_fix.jpg", "a1/Kolb_home_office_interior_design_by_Zalaba.jpg", "modern corporate office architecture night", "الشركة التقنية في بغداد", 7680, 4320),
            ("ch08_10/s68_merged2015_science_lab.jpg", "a2/Ames_National_Laboratory%2C_Iowa_%28NHQ202609080014%29.jpg", "scientific research laboratory delegation", "دمج وزارة العلوم والتكنولوجيا في العراق", 7680, 4320),
            ("ch11_14/baghdad_skyline.jpg", "a3/Airport_street_in_baghdad.jpg", "Baghdad urban skyline architecture", "أفق بغداد", 5991, 3633),
            ("s03_pocket_baghdad_tigris.jpg", "a4/Shatt_al-Basra.jpg", "Baghdad government economic expansion skyline", "التوسع الحكومي في بغداد", 7500, 5000),
        ]
    ]
    mpath = write_json(tmp_path / "media_manifest.json", bad_entries)
    res = qc_local.check_media_manifest_native_resolution(manifest_path=mpath, repo_root=tmp_path, min_native_8k_ratio=qc_local.MIN_MANIFEST_NATIVE_8K_RATIO)
    joined = "\n".join(res["violations"])
    assert res["ok"] is False
    for needle in ("zalaba", "residential interior", "iowa", "traffic sign", "rural riverbank"):
        assert needle in joined


def test_ocr_cjk_cyrillic_hebrew_and_highres_tile_crops(repo_ast_cache):
    """CJK/Kanji/Kana, Cyrillic, Hebrew, unapproved Latin OCR detection + high-res tile crops."""
    # CJK / Kanji detection (e.g., Tokyo station signage '西新井')
    cjk_flags = media_selector.scan_ocr_foreign_text("西新井")
    assert any(f.startswith("ocr_foreign_cjk:") for f in cjk_flags), cjk_flags
    # Cyrillic detection (e.g., Krasnoyarsk signage)
    cyr_flags = media_selector.scan_ocr_foreign_text("Красноярск")
    assert any(f.startswith("ocr_foreign_cyrillic:") for f in cyr_flags), cyr_flags
    # Hebrew detection
    heb_flags = media_selector.scan_ocr_foreign_text("ירושלים")
    assert any(f.startswith("ocr_foreign_hebrew:") for f in heb_flags), heb_flags
    # Approved English terms remain allowed while unapproved brand/signage Latin text is flagged
    assert media_selector.scan_ocr_foreign_text("GTMI 2025") == []
    # High-res 2x2 tile crops wired via _run_screen_ocr_pass called from screen_image_for_watermarks_and_logos
    screen_fn = repo_ast_cache.find_func(REPO_ROOT / "pipeline" / "media_selector.py", "screen_image_for_watermarks_and_logos")
    ocr_fn = repo_ast_cache.find_func(REPO_ROOT / "pipeline" / "media_selector.py", "_run_screen_ocr_pass")
    assert screen_fn is not None and ocr_fn is not None
    assert "_run_screen_ocr_pass" in repo_ast_cache.call_names(screen_fn)
    assert "crop" in repo_ast_cache.call_names(ocr_fn)
    assert any(isinstance(n, ast.Constant) and n.value == 1920 for n in ast.walk(ocr_fn))


def test_contaminated_and_accented_geo_denylist_and_canonical_8k_manifest(repo_ast_cache):
    """NFKD diacritic folding, denylist/geo rejections, and 100% native-8K canonical manifest."""
    # NFKD diacritic folding catches accented geo bypasses
    assert "iran" in media_selector._extract_raw_alpha_tokens("Bazaar_de_Kerman,_Irán.jpg")
    assert "malmo" in media_selector._extract_raw_alpha_tokens("Malmö_tingsrätt10.jpg")
    for url in (
        "https://upload.wikimedia.org/wikipedia/commons/a/a1/Bazaar_de_Kerman,_Ir%C3%A1n.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/a/a2/Malm%C3%B6_tingsr%C3%A4tt10.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/a/a3/Istanbul_skyline_dawn.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/a/a4/Krasnoyarsk_gavel_court.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/a/a5/Tokyu_station_sign.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/a/a6/Lamar_billboard_Tulsa.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/a/a7/US_Tax_Court_building.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/a/a8/TPLink_router_rack.jpg",
    ):
        cand = {
            "url": url,
            "title": url.rsplit("/", 1)[-1],
            "description": "",
            "categories": [],
            "license": "CC BY-SA 4.0",
            "width": 8000,
            "height": 5000,
        }
        res = media_selector.score_candidate_relevance(
            "Baghdad Iraq government digital economy",
            cand,
            context_ar="بغداد العراق وزارة الاقتصاد الرقمي",
        )
        assert res["accepted"] is False and res["rejection_reasons"], f"Expected rejection for {url}: {res}"
    # Canonical manifest: coherence-first policy (100% native 4K+ and >=50% native 8K), 0 stale shots, real descriptions persisted
    records = repo_ast_cache.get_json(media_selector.MANIFEST_JSON)
    by_path = {r["path"]: r for r in records}
    assert len(records) == 145
    assert all(int(r["source_width"]) >= 3840 and int(r["source_height"]) >= 2160 for r in records)
    native_8k = sum(1 for r in records if r["is_8k"] is True and int(r["source_width"]) >= 7680 and int(r["source_height"]) >= 4320)
    assert native_8k / len(records) >= 0.50, f"Expected >=50% native 8K, got {native_8k}/{len(records)}"
    assert "shots05_budget" not in by_path["ch05_07/container_lift.jpg"]["shots"]
    assert "shots04_money" not in by_path["extra-sources/s27-vault-door-commons-joe-mabel.jpg"]["shots"]
    assert sum(1 for r in records if r.get("description") or r.get("categories")) >= 140


def test_license_loc_wellcome_and_tiered_probe_metadata(monkeypatch, make_fake_http_get):
    """License parser, LOC/Wellcome helpers, and tiered 64 KiB -> 256 KiB header probe."""
    assert media_selector.is_commercial_derivative_open_license("PD-not-free") is False
    assert media_selector.is_commercial_derivative_open_license("CC BY 4.0 (No-Derivs)") is False
    assert media_selector.is_commercial_derivative_open_license("Attribution 4.0 International") is True
    assert media_selector.is_commercial_derivative_open_license("No known copyright restrictions.") is True
    assert media_selector._is_loc_item_public_domain({"rights": ["No known copyright restrictions."]}) is True
    assert media_selector._is_loc_item_public_domain({"rights": ["All rights reserved"]}) is False
    wellcome_locations = [
        {
            "locationType": {"id": "iiif-image"},
            "url": "https://iiif.wellcomecollection.org/image/V0001.jpg/info.json",
            "license": {"id": "cc-by", "label": "Attribution 4.0 International"},
        }
    ]
    img_url, _info_url, lic_label = media_selector._select_wellcome_iiif_location(wellcome_locations, {})
    assert "iiif.wellcomecollection.org" in img_url and "Attribution 4.0" in lic_label
    # Tiered JPEG header probe: SOF0 placed past 64 KiB (~90 KiB) requires 256 KiB tier
    app1_chunk = b"\xff\xe1" + (65000).to_bytes(2, "big") + (b"\x00" * 64998)
    app2_chunk = b"\xff\xe2" + (30000).to_bytes(2, "big") + (b"\x00" * 29998)
    sof0 = b"\xff\xc0" + (11).to_bytes(2, "big") + b"\x08" + (5000).to_bytes(2, "big") + (8000).to_bytes(2, "big") + b"\x01\x01\x11\x00"
    fake_jpeg = b"\xff\xd8" + app1_chunk + app2_chunk + sof0 + b"\xff\xd9"
    range_headers: list[str] = []
    def _range_resp(_url, *, headers=None, **_kw):
        rng = (headers or {}).get("Range", "")
        range_headers.append(rng)
        end = int(rng.split("-")[-1]) + 1 if "-" in rng else len(fake_jpeg)
        return fake_jpeg[:end]
    monkeypatch.setattr(media_selector, "_safe_http_get", make_fake_http_get({"images.pexels.com": _range_resp}))
    w, h = media_selector._probe_remote_image_dimensions("https://images.pexels.com/photos/1/large.jpg", {"images.pexels.com"}, timeout=5)
    assert (w, h) == (8000, 5000)
    assert len(range_headers) == 2
    assert range_headers[0] == f"bytes=0-{media_selector.HEADER_PROBE_MAX_BYTES - 1}"
    assert range_headers[1] == f"bytes=0-{media_selector.HEADER_PROBE_EXTENDED_MAX_BYTES - 1}"


def test_opt_in_ai_provider_cli_and_no_1536_cap(monkeypatch, repo_ast_cache):
    """Opt-in --ai-provider CLI flag and removal of hardcoded 1536x1024 AI plate cap."""
    parser = media_selector._build_media_selector_arg_parser()
    args_default = parser.parse_args([])
    assert args_default.ai_provider is None
    args_env = parser.parse_args(["--ai-provider", "env"])
    assert args_env.ai_provider == "env"
    assert media_selector.resolve_ai_4k_provider_arg(None) is None
    assert media_selector.resolve_ai_4k_provider_arg("env") == "env"
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("AI_IMAGE_4K_ENDPOINT", raising=False)
    assert media_selector.resolve_env_ai_4k_provider() is None
    # Verify _build_openai_ai_4k_provider defaults to model-supported landscape size (1536x1024 for gpt-image-1)
    openai_fn = repo_ast_cache.find_func(REPO_ROOT / "pipeline" / "media_selector.py", "_build_openai_ai_4k_provider")
    assert openai_fn is not None
    openai_strs = repo_ast_cache.string_constants(openai_fn)
    assert "1536x1024" in openai_strs and "OPENAI_IMAGE_SIZE" in openai_strs


def test_arabic_concepts_normalized_score_parity_and_series_reuse(repo_ast_cache):
    """Pre-normalized Arabic concepts, stable relevance denominator, and series stem/repeat rules."""
    assert len(media_selector.ARABIC_TO_ENGLISH_CONCEPTS) >= 60
    assert all(media_selector._normalize_arabic(k) == k for k in media_selector.ARABIC_TO_ENGLISH_CONCEPTS)
    wm_u = "https://upload.wikimedia.org/wikipedia/commons/a/"
    assert media_selector.normalize_wikimedia_series_stem(f"{wm_u}a1/Local_shops.jpg") == media_selector.normalize_wikimedia_series_stem(f"{wm_u}a2/Local_shops1.jpg")
    assert media_selector.normalize_wikimedia_series_stem(f"{wm_u}a1/Banknote_front.jpg") == media_selector.normalize_wikimedia_series_stem(f"{wm_u}a2/Banknote_back.jpg")
    consec_records = [
        {"path": "ch02_04/a.jpg", "source_url": f"{wm_u}a1/Office_Hall_01.jpg", "shots": ["S10UrExisting"]},
        {"path": "ch02_04/b.jpg", "source_url": f"{wm_u}a2/Office_Hall_02.jpg", "shots": ["S11Counting"]},
    ]
    series_hits = media_selector._audit_manifest_series_reuse_entries(consec_records)
    assert any("consecutive" in h.lower() for h in series_hits), series_hits
    direct_fn = repo_ast_cache.find_func(REPO_ROOT / "pipeline" / "media_selector.py", "_try_fetch_direct_remote")
    assert direct_fn is not None
    assert not any(
        isinstance(n, ast.Dict) and any(isinstance(k, ast.Constant) and k.value == "description" and isinstance(v, ast.Name) and v.id == "query" for k, v in zip(n.keys, n.values))
        for n in ast.walk(direct_fn)
    )
    assert not any(
        isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "max" and n.args and isinstance(n.args[0], ast.Constant) and n.args[0].value == 0.75
        for n in ast.walk(direct_fn)
    )


def test_portrait_and_manifest_qc_hardening(tmp_path: Path, live_media_manifest_qc, repo_ast_cache):
    """Portrait 1024px floor, uniform metadata dims, missing height= AST check, and unhydrated skip counts."""
    # Canonical portraits_metadata.json has verified width & height on all entries
    pmeta = repo_ast_cache.get_json(REPO_ROOT / "assets" / "people" / "portraits_metadata.json")
    portraits = pmeta["portraits"]
    assert len(portraits) >= 12
    for fname, rec in portraits.items():
        assert int(rec.get("width", 0)) >= 1024 and int(rec.get("height", 0)) >= 1024, fname
    # Single-speaker framed_portrait_clean missing explicit height= must trigger AST violation
    ch_dir = tmp_path / "chapters"
    ch_dir.mkdir(parents=True, exist_ok=True)
    (ch_dir / "shots_demo.py").write_text(
        "class S01Demo:\n    def construct(self):\n        return framed_portrait_clean('speaker.png', 'Title')\n",
        encoding="utf-8",
    )
    import pipeline.qc_visual as qc_visual
    layout_hits = qc_visual._audit_portrait_shots_layout(tmp_path, min_single_speaker_height=4.8)
    assert any("omits explicit height=" in h for h in layout_hits), layout_hits
    # check_media_manifest_native_resolution reports unhydrated SHA-256 & OCR skip counts
    res = live_media_manifest_qc
    assert res["checked_count"] == 145
    assert "sha256_skipped_unhydrated_count" in res
    assert "ocr_skipped_unhydrated_count" in res


def test_loc_nested_rights_negated_pd_and_license_filters(monkeypatch):
    """Nested LoC item['item'] rights, negated PD rejection, and PD-not-commercial rejection."""
    # Nested LoC public domain record succeeds
    nested_pd_item = {
        "title": "Baghdad street scene",
        "image_url": ["https://tile.loc.gov/image-services/iiif/service:pnp:matpc:12345/full/pct:100/0/default.jpg"],
        "item": {"access_restricted": False, "rights_advisory": ["No known restrictions on publication."]},
    }
    assert media_selector._is_loc_item_public_domain(nested_pd_item) is True
    # Nested access_restricted or negated PD phrases fail closed
    assert media_selector._is_loc_item_public_domain({"rights": ["Not in public domain."]}) is False
    assert media_selector._is_loc_item_public_domain({"item": {"rights": ["Not in the public domain."]}}) is False
    assert media_selector._is_loc_item_public_domain({
        "item": {"access_restricted": True, "rights_advisory": ["No known copyright restrictions."]}
    }) is False
    assert media_selector._is_loc_item_public_domain({
        "rights_advisory": ["No known copyright restrictions."],
        "item": {"rights": ["Not in public domain."]},
    }) is False
    # fetch_loc_candidates returns verified candidate when rights live in item['item']
    def _fake_fetch_json(url, allowed_domains, **kwargs):
        if "www.loc.gov/photos/" in url:
            return {"results": [nested_pd_item]}
        if url.endswith("/info.json"):
            return {"width": 4200, "height": 2800}
        return None
    monkeypatch.setattr(media_selector, "_fetch_api_json", _fake_fetch_json)
    loc_hits = media_selector.fetch_loc_candidates("Baghdad", {"www.loc.gov", "tile.loc.gov"})
    assert len(loc_hits) == 1
    assert loc_hits[0]["width"] == 4200 and loc_hits[0]["height"] == 2800
    # License parser rejects PD-not-commercial & negated PD while preserving valid open licenses
    for bad_lic in ("PD-not-commercial", "Not commercial", "Not in public domain.", "Out of the public domain", "CC-BY-non-commercial"):
        assert media_selector.is_commercial_derivative_open_license(bad_lic) is False, bad_lic
    for ok_lic in ("CC0", "Public Domain", "CC-BY 4.0", "CC-BY-SA 4.0", "Attribution 4.0 International", "No known copyright restrictions."):
        assert media_selector.is_commercial_derivative_open_license(ok_lic) is True, ok_lic


def test_diacritic_folding_and_compound_token_denylists():
    """NFKD diacritic folding in is_metadata_clean and compound tokens (Hong Kong, TP-Link)."""
    assert media_selector.is_metadata_clean(title="İstanbul skyline", license_name="CC0") is False
    assert media_selector.is_metadata_clean(title="Baghdad skyline", license_name="CC0") is True
    hk_tokens = media_selector._extract_raw_alpha_tokens("Hong Kong skyline")
    assert "hongkong" in hk_tokens
    tp_tokens = media_selector._extract_raw_alpha_tokens("TP-Link router rack")
    assert "tplink" in tp_tokens
    hk_eval = media_selector.score_candidate_relevance(
        "Baghdad skyline night",
        {
            "title": "Hong Kong skyline night",
            "description": "Hong Kong skyline",
            "license": "CC0",
            "url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/Hong_Kong_skyline.jpg",
            "width": 7680,
            "height": 4320,
        },
    )
    assert hk_eval["accepted"] is False and "geographic_mismatch" in hk_eval["rejection_reasons"]
    tp_eval = media_selector.score_candidate_relevance(
        "datacenter router rack network",
        {
            "title": "TP-Link router rack network",
            "description": "TP-Link hardware",
            "license": "CC0",
            "url": "https://upload.wikimedia.org/wikipedia/commons/a/a2/TP-Link_router_rack.jpg",
            "width": 7680,
            "height": 4320,
        },
    )
    assert tp_eval["accepted"] is False and "corporate_brand_mismatch" in tp_eval["rejection_reasons"]


def test_nasa_large_probe_and_non_wikimedia_head_fallback(patch_attrs):
    """NASA ~large.jpg probes actual dimensions; _fetch_live_manifest_metadata falls back to Range GET on HEAD 405."""
    probed_urls: list[str] = []
    search_res = {"collection": {"items": [{"href": "https://images-assets.nasa.gov/image/TEST1/collection.json", "data": [
        {"nasa_id": "TEST1", "title": "Baghdad Tigris river night view", "description": "Baghdad Iraq orbital view", "keywords": ["Baghdad", "Iraq"], "width": 9000, "height": 6000},
    ]}]}}
    def _fake_http_get(url, _allowed, **_kwargs):
        if url.endswith("collection.json"):
            return FakeHttpResponse(200, json_payload=["https://images-assets.nasa.gov/image/TEST1/TEST1~large.jpg", "https://images-assets.nasa.gov/image/TEST1/metadata.json"])
        if url.endswith("metadata.json"):
            raise AssertionError("metadata.json must NOT be used for ~large.jpg fallback")
        return FakeHttpResponse(404)
    patch_attrs(
        media_selector,
        _fetch_api_json=lambda *_a, **_kw: search_res,
        _safe_http_get=_fake_http_get,
        _probe_remote_image_dimensions=lambda url, _al, timeout=8, max_bytes=None: (probed_urls.append(url), (4096, 2304))[1],
    )
    nasa_hits = media_selector.fetch_nasa_candidates("Baghdad", {"images-api.nasa.gov", "images-assets.nasa.gov"})
    assert len(nasa_hits) == 1 and nasa_hits[0]["url"].endswith("~large.jpg") and (nasa_hits[0]["width"], nasa_hits[0]["height"]) == (4096, 2304)
    assert probed_urls == ["https://images-assets.nasa.gov/image/TEST1/TEST1~large.jpg"]
    patch_attrs(media_selector, _probe_remote_image_dimensions=lambda *a, **k: (2048, 1365))
    assert media_selector.fetch_nasa_candidates("Baghdad", {"images-api.nasa.gov", "images-assets.nasa.gov"}) == []
    patch_attrs(
        media_selector,
        resolve_and_validate_remote_url=lambda url, allowed, resolve_dns=True: (url, ["93.184.216.34"], []),
        _safe_http_head=lambda *a, **k: FakeHttpResponse(405, headers={}),
        _probe_remote_image_dimensions=lambda url, allowed, timeout=8: (4096, 2304),
    )
    live = media_selector._fetch_live_manifest_metadata(
        [{"path": "ch02_04/loc_plate.jpg", "source_url": "https://tile.loc.gov/image-services/iiif/test/full/pct:100/0/default.jpg"}],
        allowed_domains={"tile.loc.gov"},
    )
    assert live["ch02_04/loc_plate.jpg"]["ok"] is True and (live["ch02_04/loc_plate.jpg"]["width"], live["ch02_04/loc_plate.jpg"]["height"]) == (4096, 2304)


def test_tier1_real_photo_propagates_description_and_categories(tmp_path: Path, monkeypatch):
    """_try_tier1_real_photo propagates description and categories headlessly."""
    sample_cand = {
        "url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/Baghdad_tigris_bridge.jpg",
        "source_domain": "upload.wikimedia.org",
        "license": "CC BY-SA 4.0",
        "attribution": "Photographer (Baghdad Tigris bridge)",
        "title": "Baghdad Tigris bridge",
        "description": "Panoramic dusk view over the Tigris River in Baghdad",
        "categories": "Baghdad, Tigris River",
        "width": 7680,
        "height": 4320,
        "semantic_score": 0.91,
    }
    monkeypatch.setattr(media_selector, "fetch_multidomain_4k_candidates", lambda *a, **k: [sample_cand])
    monkeypatch.setattr(media_selector, "download_verified_image", lambda *a, **k: (7680, 4320, {"passed": True, "score": 1.0, "flags": []}))
    tier1 = media_selector._try_tier1_real_photo(
        "ch02_04/baghdad_test.jpg",
        tmp_path / "baghdad_test.jpg",
        query="Baghdad Tigris bridge",
        ar_desc="بغداد دجلة",
        motif="skyline",
        allowed={"upload.wikimedia.org"},
        used_urls=set(),
        timeout=5,
        include_unaccepted=False,
        min_width=3840,
        min_height=2160,
        min_aspect=1.2,
        check_aesthetic_harmony=False,
        min_harmony_score=0.45,
        remote_source_type="real_photo",
        err_list=[],
        aesthetic_notes=[],
    )
    assert tier1 is not None
    assert tier1["description"] == "Panoramic dusk view over the Tigris River in Baghdad"
    assert tier1["categories"] == "Baghdad, Tigris River"


@pytest.mark.requires_pil
def test_openai_ai_4k_provider_default_size_and_override(tmp_path: Path, monkeypatch, make_png_bytes):
    """_build_openai_ai_4k_provider defaults to 1536x1024 for gpt-image-1 and honors OPENAI_IMAGE_SIZE."""
    import base64
    b64_png = base64.b64encode(make_png_bytes(64, 64)).decode("ascii")
    captured_bodies: list[dict] = []
    def _fake_ai_http(method, url, *, headers, json_body, timeout, max_bytes):
        captured_bodies.append(dict(json_body))
        return FakeHttpResponse(200, headers={"Content-Type": "application/json"}, json_payload={"data": [{"b64_json": b64_png}]})
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-key")
    monkeypatch.setenv("OPENAI_IMAGE_MODEL", "gpt-image-1")
    monkeypatch.delenv("OPENAI_IMAGE_SIZE", raising=False)
    monkeypatch.setattr(media_selector, "_safe_ai_http_request", _fake_ai_http)
    openai_fn = media_selector._build_openai_ai_4k_provider()
    img = openai_fn(prompt="Baghdad skyline", rel_path="test.jpg", dest_path=tmp_path / "o.jpg", width=7680, height=4320, timeout=10)
    assert img.size == (64, 64)
    assert captured_bodies[-1]["size"] == "1536x1024"
    monkeypatch.setenv("OPENAI_IMAGE_SIZE", "1024x1024")
    openai_fn(prompt="Baghdad skyline", rel_path="test.jpg", dest_path=tmp_path / "o2.jpg", width=7680, height=4320, timeout=10)
    assert captured_bodies[-1]["size"] == "1024x1024"


def test_ai_fallback_disallowed_and_procedural_stays_non_8k(tmp_path: Path, monkeypatch):
    """Disallowed procedural fallback raises cleanly and procedural plates stay is_8k=False."""
    for env_key in ("AI_IMAGE_PROVIDER", "AI_4K_PLATE_API_URL", "OPENAI_API_KEY"):
        monkeypatch.delenv(env_key, raising=False)
    monkeypatch.setattr(media_selector, "fetch_multidomain_4k_candidates", lambda *a, **k: [])
    no_proc_dest = tmp_path / "test_no_proc.jpg"
    with pytest.raises(RuntimeError, match="procedural fallback is disabled"):
        media_selector.resolve_aesthetic_background(
            "ch02_04/test_no_proc.jpg",
            no_proc_dest,
            fetch_remote=True,
            allowed_domains={"upload.wikimedia.org"},
            ai_provider="env",
            allow_procedural_fallback=False,
            min_width=7680,
            min_height=4320,
            check_aesthetic_harmony=False,
        )
    assert not no_proc_dest.exists()
    monkeypatch.setattr(
        media_selector,
        "generate_cinematic_plate",
        lambda _rel, dest, width=3840, height=2160: (
            Path(dest).write_bytes(b"\xff\xd8\xff\xe0" + b"\x00" * 64 + b"\xff\xd9"),
            (width, height),
        )[1],
    )
    proc_meta = media_selector.generate_ai_4k_plate(
        "ch02_04/test_proc_8k.jpg",
        tmp_path / "test_proc_8k.jpg",
        width=7680,
        height=4320,
        provider=None,
        use_env_provider=False,
        allow_procedural_fallback=True,
    )
    assert proc_meta["source_type"] == "procedural_4k_plate" and proc_meta["is_8k"] is False


def test_upgrade_single_entry_to_8k_gates_ai_provider_headless(tmp_path: Path, monkeypatch):
    """_upgrade_single_entry_to_8k requires an explicit ai_provider when remote candidates are absent."""
    def _fake_resolve_ai(norm_rel, tmp_dest, **kwargs):
        Path(tmp_dest).write_bytes(b"\xff\xd8\xff\xe0" + b"\x00" * 100 + b"\xff\xd9")
        return {
            "path": norm_rel, "source_type": "ai_4k_plate", "source_category": "ai_4k_plate",
            "source_domain": "ai://alfarqadi-4k-plate", "source_url": "",
            "license": media_selector.INTERNAL_AI_PLATE_LICENSE,
            "attribution": "Alfarqadi AI 4K Plate (skyline)",
            "source_width": 1536, "source_height": 1024, "plate_width": 7680, "plate_height": 4320,
            "is_8k": False, "provider_used": True, "screening_passed": True,
            "screening_score": 1.0, "screening_flags": [],
        }
    monkeypatch.setattr(media_selector, "resolve_aesthetic_background", _fake_resolve_ai)
    rec_in = {"path": "ch02_04/upgrade_ai.jpg", "query": "Baghdad skyline", "shots": ["S01"]}
    upgraded_none, _rel, err_none = media_selector._upgrade_single_entry_to_8k(
        rec_in, rdir=tmp_path, allowed_domains=set(), used_urls=set(), timeout=5, check_aesthetic_harmony=False, ai_provider=None
    )
    assert upgraded_none is None and err_none is not None
    upgraded_ai, _rel, err_ai = media_selector._upgrade_single_entry_to_8k(
        rec_in, rdir=tmp_path, allowed_domains=set(), used_urls=set(), timeout=5,
        check_aesthetic_harmony=False, ai_provider=lambda **kw: object(),
    )
    assert err_ai is None and upgraded_ai is not None and upgraded_ai["source_type"] == "ai_4k_plate"


def test_semantic_hard_gate_military_currency_and_arabic_stemming():
    """Hard semantic prerequisite, US military/currency denylists, and دجله -> tigris stemming."""
    _cand = lambda title, desc, fn: {"title": title, "description": desc, "license": "CC0", "url": f"https://upload.wikimedia.org/wikipedia/commons/a/a1/{fn}", "width": 7680, "height": 4320}
    for q, cand, reason in (
        ("Baghdad central bank vault", _cand("Unrelated abstract corridor", "Baghdad central bank vault interior", "Unrelated_corridor.jpg"), "weak_semantic_overlap"),
        ("Baghdad parliament legislative chamber vote", _cand("Baghdad street morning", "Baghdad street morning", "Baghdad_street.jpg"), "weak_semantic_overlap"),
        ("Iraqi dinar banknotes cash", _cand("Ukrainian hryvnia banknotes cash", "Hryvnia currency", "Hryvnia_banknotes.jpg"), "semantic_domain_mismatch"),
    ):
        ev = media_selector.score_candidate_relevance(q, cand)
        assert ev["accepted"] is False and reason in ev["rejection_reasons"]
        if reason == "weak_semantic_overlap":
            assert ev["score"] == 0.0
    good = media_selector.score_candidate_relevance("Baghdad parliament legislative chamber", _cand("Baghdad parliament chamber interior", "Legislative hall in Baghdad", "Baghdad_parliament_chamber.jpg"))
    assert good["accepted"] is True and good["score"] >= 0.45
    for mil_text in (
        "U.S. Air Force photo of cables", "U.S. Space Force operations center", "Connecting Incirlik Air Base",
        "39th Communications Squadron", "3rd Medical Battalion exercise", "Integrated defense across AFCENT",
    ):
        assert media_selector.is_metadata_clean(title=mil_text, license_name="Public Domain") is False, mil_text
    assert {"hryvnia", "zimbabwean"}.issubset(media_selector.FOREIGN_NON_IRAQ_CURRENCY_TOKENS)
    assert "tigris" in media_selector._tokenize_semantic("Tigris river Baghdad", include_arabic=False)
    assert "tigris" in media_selector._tokenize_semantic("نهر دجلة في بغداد", include_arabic=True)
    for key, mapped_vals in media_selector.ARABIC_TO_ENGLISH_CONCEPTS.items():
        assert all(val not in media_selector.QUERY_STOPWORDS for val in mapped_vals), key


def test_preflight_description_denylist_and_lccn_flickr_series_stems(tmp_path: Path, write_json):
    """preflight_media_manifest inspects description for editorial denylist and strips LCCN/Flickr series stems."""
    rec = media_selector.normalize_manifest_entry(make_manifest_entry(
        "ch05_07/desc_check.jpg", canonical=True, query="server rack cables", context_ar="خوادم وكابلات",
        source_url="https://upload.wikimedia.org/wikipedia/commons/a/a1/Server_rack_cables.jpg",
        license="Public Domain", attribution="Server rack cables",
        description="U.S. Air Force 39th Communications Squadron wiring closet", categories="Servers",
        plate_width=3840, plate_height=2160, source_width=7680, source_height=4320, is_8k=True, resolution="3840x2160",
        semantic_score=0.85, screening_method="manual_review", screening_notes="Verified 7680x4320 native 8K",
    ))
    mpath = write_json(tmp_path / "media_manifest.json", [rec])
    pf = media_selector.preflight_media_manifest(manifest_path=mpath, real_dir=tmp_path, verify_live=False, check_unused=False, manifest_only=True)
    assert "ch05_07/desc_check.jpg" in pf["denylist_violation_paths"]
    wm = "https://upload.wikimedia.org/wikipedia/commons/"
    for u1, u2, expected in [
        ("4/43/Man_at_desk_in_office_LCCN2016890131.jpg", "e/e2/Man_at_desk_in_office_LCCN2016890127.jpg", "man_at_desk_in_office"),
        ("a/a1/Nizwa_Souk,_Oman_-_49506268088.jpg", "a/a2/Nizwa_Souk,_Oman_-_49506268089.jpg", "nizwa_souk,_oman"),
    ]:
        assert media_selector.normalize_wikimedia_series_stem(wm + u1) == media_selector.normalize_wikimedia_series_stem(wm + u2) == expected
    lccn_consec = media_selector._audit_manifest_series_reuse_entries([
        {"path": "ch05_07/planning_desk.jpg", "source_url": f"{wm}4/43/Man_at_desk_in_office_LCCN2016890131.jpg", "shots": ["S38Overlap"]},
        {"path": "ch08_10/paper_stack.jpg", "source_url": f"{wm}e/e2/Man_at_desk_in_office_LCCN2016890127.jpg", "shots": ["S39Study133"]},
    ])
    assert any("consecutive" in v.lower() and "man_at_desk_in_office" in v for v in lccn_consec), lccn_consec


def test_qc_local_boilerplate_notes_and_coherence_policy():
    """Boilerplate screening_notes rejection and 100% native 8K resolution ratio policy."""
    assert qc_local.CANONICAL_MANIFEST_NATIVE_8K_RATIO == qc_local.MIN_MANIFEST_NATIVE_8K_RATIO == 1.00
    v_stamp: list[str] = []
    media_selector.audit_manifest_visual_verification(
        {"visual_verified": True, "screening_method": "visual_inspection_wave51a",
         "screening_notes": "Visually verified native 8K subject-matched plate (8256x5504, Public domain), verified SHA-256 & zero watermark/OCR flags."},
        "ch02_04/bad.jpg", require_provenance=True, violations=v_stamp,
    )
    assert any("visual_inspection_wave51a" in v for v in v_stamp) and any("boilerplate screening_notes" in v for v in v_stamp)
    wm = "https://upload.wikimedia.org/wikipedia/commons/a/"
    v_rep: list[str] = []
    media_selector.audit_manifest_boilerplate_notes([
        {"path": f"ch02_04/p{i}.jpg", "source_url": f"{wm}a{i}/Distinct_Photo_{i}.jpg", "visual_verified": True,
         "screening_notes": f"Checked clean {7680 + i}x4320 plate under CC BY-SA 4.0 with zero artifacts."}
        for i in range(3)
    ], v_rep)
    assert any("repeated boilerplate screening_notes template" in v for v in v_rep), v_rep
    v_ok: list[str] = []
    media_selector.audit_manifest_boilerplate_notes([
        {"path": p, "source_url": wm + u, "visual_verified": True, "screening_notes": note}
        for p, u, note in [
            ("ch02_04/a.jpg", "a1/Baghdad_Bridge.jpg", "Baghdad bridge over Tigris at twilight with crisp arches (7680x4320, CC BY-SA 4.0)."),
            ("ch02_04/b.jpg", "a2/Server_Corridor.jpg", "Dark enterprise server rack corridor with blue indicator LEDs (4096x2304, CC BY 4.0)."),
            ("ch02_04/c.jpg", "a3/Wooden_Gavel.jpg", "Studio macro of judicial wooden gavel on dark slate surface (5472x3648, CC0)."),
        ]
    ], v_ok)
    assert v_ok == []


@pytest.mark.parametrize("require_hydrated,exp_ok,exp_status", [(False, True, "UNHYDRATED"), (True, False, "FAIL")])
def test_qc_local_unhydrated_manifest_status_never_pass(tmp_path: Path, write_json, require_hydrated, exp_ok, exp_status):
    """Unhydrated manifest returns UNHYDRATED when require_hydrated=False and FAIL when require_hydrated=True."""
    fake_root = tmp_path / "repo"
    (fake_root / "assets" / "real" / "ch01").mkdir(parents=True)
    entry = make_manifest_entry(
        "ch01/plate_a.jpg", canonical=True, source_url="https://upload.wikimedia.org/wikipedia/commons/a/a1/Baghdad_Skyline_Night.jpg",
        source_width=4096, source_height=2304, content_sha256="a" * 64,
        screening_method="visual_inspection_manual",
        screening_notes="Baghdad skyline dusk photograph over Tigris river (4096x2304, CC BY-SA 4.0).",
    )
    mpath = write_json(fake_root / "assets" / "media_manifest.json", [entry])
    res = qc_local.check_media_manifest_native_resolution(mpath, repo_root=fake_root, require_hydrated=require_hydrated)
    assert res["ok"] is exp_ok and res["status"] == exp_status and res["status"] != "PASS"
    assert res["hydrated_count"] == 0 and res["missing_local_count"] == 1


def test_canonical_manifest_coherence_and_provenance(live_media_manifest_preflight_disk, live_media_manifest_qc, repo_ast_cache):
    """Canonical assets/media_manifest.json has zero legacy visual-inspection stamps, preserved CPU plate, and passes preflight."""
    assert not (REPO_ROOT / "IMAGE-SOURCES.md").exists(), "IMAGE-SOURCES.md must never be created"
    manifest = repo_ast_cache.get_json(REPO_ROOT / "assets" / "media_manifest.json")
    assert len(manifest) == 145
    assert not any(e.get("screening_method") == "visual_inspection_wave51a" for e in manifest)
    cpu_entry = next(e for e in manifest if e["path"] == "cpu_processor.jpg")
    assert "AMD_CPU" not in cpu_entry["source_url"] and "S06Title" in (cpu_entry.get("shots") or [])
    pf = live_media_manifest_preflight_disk
    assert pf["metadata_valid"] is True
    assert pf["manifest_4k_ready"] is True
    assert pf["native_8k_count"] >= 73
    qc_res = live_media_manifest_qc
    assert qc_res["ok"] is True and qc_res["violations"] == []
    if qc_res["hydrated_count"] == len(manifest):
        assert qc_res["status"] == "PASS"
        assert qc_res["sha256_skipped_unhydrated_count"] == 0
    else:
        assert qc_res["status"] == "UNHYDRATED"


@pytest.mark.requires_pil
def test_foreground_dinar_iraqpass_2021_and_mousawi_headshot_assets(pil_image, repo_ast_cache):
    """Verify tracked foreground assets: CBI Iraqi dinar banknote, 2021 IraqPass SVG, and 2:3 Mustafa Al-Mousawi headshot."""
    dinar = REPO_ROOT / "assets" / "products" / "iraqi_dinar_banknote.jpg"
    assert dinar.is_file() and dinar.stat().st_size > 50_000
    with pil_image.open(dinar) as im:
        assert im.size[0] >= 1200 and im.size[1] >= 600
    iraqpass = REPO_ROOT / "assets" / "products" / "iraqpass_2021.svg"
    assert iraqpass.is_file() and "<svg" in repo_ast_cache.get_text(iraqpass)
    portrait = REPO_ROOT / "assets" / "people" / "مصطفى الموسوي.png"
    assert portrait.is_file()
    with pil_image.open(portrait) as im:
        assert im.size == (1024, 1536)
    meta = repo_ast_cache.get_json(REPO_ROOT / "assets" / "people" / "portraits_metadata.json")
    rec = meta["portraits"]["مصطفى الموسوي.png"]
    assert rec["sha256"] == hashlib.sha256(portrait.read_bytes()).hexdigest()


def test_idn_host_normalization_ssrf_rejection_and_allowlist():
    """IDNA normalization blocks Unicode-dot internal hosts, fullwidth loopback IPs, and malformed labels."""
    assert media_selector._normalize_host_idna("BÜCHER.EXAMPLE.") == "xn--bcher-kva.example"
    assert media_selector._normalize_host_idna("foo.localhost。") == "foo.localhost"
    assert media_selector._normalize_host_idna("metadata.google.internal。") == "metadata.google.internal"
    assert media_selector._normalize_host_idna("１２７.０.０.１") == "127.0.0.1"
    assert media_selector._normalize_host_idna("[::1]") == "::1"
    assert media_selector._is_literal_ip("１２７.０.０.１") is True
    assert media_selector._is_literal_ip("::1") is True
    assert media_selector._is_internal_or_private_host("foo.localhost。") is True
    assert media_selector._is_internal_or_private_host("metadata.google.internal。") is True
    for bad_host in ("", ".", "。", "a..b.example", ".example.com", f"{'a' * 64}.example"):
        with pytest.raises(ValueError):
            media_selector._normalize_host_idna(bad_host)
    overlong_url = f"https://{'a' * 64}.example/a"
    for blocked_url in (
        "https://foo.localhost。/a",
        "https://metadata.google.internal。/a",
        "https://１２７.０.０.１/a",
        "https://[::1]/a",
        "https://a..b.example/a",
        overlong_url,
    ):
        with pytest.raises(ValueError):
            media_selector.resolve_and_validate_ai_url(blocked_url, resolve_dns=False)
        assert media_selector.is_url_allowed(blocked_url, ["bücher.example", "example.com"]) is False
    assert media_selector.is_url_allowed("https://bücher.example/img.jpg", ["xn--bcher-kva.example"]) is True
    assert media_selector.is_url_allowed("https://xn--bcher-kva.example/img.jpg", ["bücher.example"]) is True
    assert media_selector.is_url_allowed("https://cdn.bücher.example/img.jpg", ["*.bücher.example"]) is True
    assert media_selector._url_origin("https://bücher.example/a") == media_selector._url_origin("https://xn--bcher-kva.example/b")


def test_pinned_https_pool_idn_matching_and_fail_closed_mismatch(monkeypatch):
    """DNS pinning matches Unicode/punycode targets and fails closed on host or port mismatch."""
    import socket
    try:
        from urllib3.connection import HTTPSConnection
    except ImportError:
        HTTPSConnection = FakeUrllib3HTTPSConnection
        u3_conn, u3_pool, u3_exc = types.ModuleType("urllib3.connection"), types.ModuleType("urllib3.connectionpool"), types.ModuleType("urllib3.exceptions")
        u3_conn.HTTPSConnection = HTTPSConnection
        u3_pool.HTTPSConnectionPool = type("HTTPSConnectionPool", (), {})
        u3_exc.ConnectTimeoutError, u3_exc.NewConnectionError = type("ConnectTimeoutError", (Exception,), {}), type("NewConnectionError", (Exception,), {})
        for mod_name, mod_obj in (("urllib3", types.ModuleType("urllib3")), ("urllib3.connection", u3_conn), ("urllib3.connectionpool", u3_pool), ("urllib3.exceptions", u3_exc)):
            monkeypatch.setitem(sys.modules, mod_name, mod_obj)
    pinned_addrs, connect_calls, sentinel_sock = [(socket.AF_INET, "93.184.216.34", 443)], [], object()
    conn_cls = media_selector._make_pinned_https_pool_class("bücher.example", 443, pinned_addrs).ConnectionCls
    assert conn_cls._pinned_target_host == "xn--bcher-kva.example"
    monkeypatch.setattr(media_selector, "_connect_pinned_socket", lambda addrs, target_host, **_kw: (connect_calls.append((addrs, target_host)) or sentinel_sock))
    monkeypatch.setattr(HTTPSConnection, "_new_conn", lambda _self: (_ for _ in ()).throw(AssertionError("super()._new_conn() must not be called")))
    assert conn_cls("xn--bcher-kva.example", port=443)._new_conn() is sentinel_sock
    assert connect_calls == [(tuple(pinned_addrs), "xn--bcher-kva.example")]
    for bad_host, bad_port in (("evil.example", 443), ("xn--bcher-kva.example", 8443)):
        with pytest.raises(ValueError, match="DNS pinning mismatch"):
            conn_cls(bad_host, port=bad_port)._new_conn()
    fallback_sentinel = object()
    monkeypatch.setattr(HTTPSConnection, "_new_conn", lambda _self: fallback_sentinel)
    assert media_selector._make_pinned_https_pool_class("bücher.example", 443, []).ConnectionCls("xn--bcher-kva.example", port=443)._new_conn() is fallback_sentinel
    fake_rec = (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))
    with media_selector._pin_dns_resolution("bücher.example", 443, [fake_rec]):
        assert socket.getaddrinfo("xn--bcher-kva.example", 443, type=socket.SOCK_STREAM) == [fake_rec]


def test_word_boundary_forbidden_keywords_smithsonian_query_and_loc_open_rights():
    """Word-boundary FORBIDDEN_KEYWORDS + diacritic folding, parenthesized Smithsonian Lucene query, and LoC open rights."""
    allowed, wm_u = {"upload.wikimedia.org"}, "https://upload.wikimedia.org/wikipedia/commons/a/"
    for ok_rel in ("a1/Baghdad_modelled_plaza.jpg", "a2/Civic_concern_forum.jpg", "a3/Lucerne_bridge_dusk.jpg", "a4/Medell%C3%ADn_metro_station.jpg"):
        ok_url = wm_u + ok_rel
        assert media_selector.is_url_allowed(ok_url, allowed) is True and media_selector.is_metadata_clean(title="Modelled civic concern in Lucerne and Medellín", license_name="CC-BY 4.0", url=ok_url) is True
    for bad_rel in ("a1/dell_xps_13.jpg", "a2/watermark123.jpg", "a3/CERN-datacenter-rack.jpg", "a4/adobe_stock_banner.jpg"):
        bad_url = wm_u + bad_rel
        assert media_selector.is_url_allowed(bad_url, allowed) is False and media_selector.is_metadata_clean(title="Photo", license_name="CC0", url=bad_url) is False
    assert media_selector.is_metadata_clean(title="Wàtermárk sample", license_name="CC0") is False
    si_spec = media_selector._MEDIA_PROVIDER_SPECS["smithsonian"]
    params = si_spec.build_params("baghdad bridge OR tigris", "demo-key")
    assert params["q"] == "(baghdad bridge OR tigris) AND online_media_type:Images" and params["api_key"] == "demo-key"
    assert si_spec.build_params("   ", "demo-key")["q"] == "online_media_type:Images"
    for open_item in (
        {"rights": ["https://creativecommons.org/publicdomain/mark/1.0/"]},
        {"rights": ["https://creativecommons.org/publicdomain/zero/1.0/"]},
        {"rights_advisory": ["No known restrictions on publication. For more information about copyright and privacy rights, see the Library of Congress guidelines."]},
    ):
        assert media_selector._is_loc_item_public_domain(open_item) is True
    for closed_item in (
        {"rights_advisory": ["No known restrictions on publication. However, this image may be protected by copyright."]},
        {"access_restricted": True, "rights": ["https://creativecommons.org/publicdomain/mark/1.0/"]},
    ):
        assert media_selector._is_loc_item_public_domain(closed_item) is False


def test_strict_tier1_curation_gate_blocks_rejected_candidates(tmp_path: Path, monkeypatch):
    """ensure_asset with allow_curation_search=True never downloads rejected candidates and fails closed."""
    download_calls: list[str] = []
    def _fake_download(url, dest, *_a, **_kw):
        download_calls.append(url)
        Path(dest).parent.mkdir(parents=True, exist_ok=True)
        Path(dest).write_bytes(b"\xff\xd8\xff\xd9")
        return 7680, 4320, {"passed": True, "score": 1.0, "flags": []}
    monkeypatch.setattr(media_selector, "download_verified_image", _fake_download)
    rejected_cand = {
        "url": "https://upload.wikimedia.org/wikipedia/commons/b/b1/Unrelated_flower.jpg",
        "source_domain": "upload.wikimedia.org",
        "license": "CC0",
        "attribution": "Unrelated flower",
        "title": "Unrelated flower",
        "description": "Garden flower",
        "categories": "Flowers",
        "width": 7680,
        "height": 4320,
    }
    monkeypatch.setattr(
        media_selector,
        "_build_multidomain_providers",
        lambda _extra=None: [("fake", "https://upload.wikimedia.org", lambda *_a, **_kw: [rejected_cand], True)],
    )
    monkeypatch.setattr(media_selector, "require_online", lambda *_a, **_kw: None)
    target = tmp_path / "curation_blocked.jpg"
    monkeypatch.setattr(media_selector, "validate_asset_rel_path", lambda rel: (str(rel), target))
    with pytest.raises(RuntimeError, match="procedural fallback is disabled"):
        media_selector.ensure_asset(
            "ch02_04/baghdad_civic_test.jpg",
            fetch_remote=True,
            allowed_domains={"upload.wikimedia.org"},
            manifest_index={},
            allow_curation_search=True,
            check_aesthetic_harmony=False,
        )
    assert download_calls == []
    assert not target.exists()


def test_tier1_post_download_unaccepted_candidate_unlinks_temp_file(tmp_path: Path, patch_attrs):
    """_try_tier1_real_photo rejects post-download sub-4K candidates and unlinks the temp file."""
    post_reject_dest, err_list = tmp_path / "post_reject.jpg", []
    cand = {
        "url": "https://upload.wikimedia.org/wikipedia/commons/b/b2/Baghdad_bridge.jpg", "source_domain": "upload.wikimedia.org",
        "license": "CC BY-SA 4.0", "attribution": "Photographer", "title": "Baghdad bridge",
        "description": "Baghdad bridge over Tigris", "categories": "Baghdad", "width": 7680, "height": 4320,
    }
    patch_attrs(
        media_selector,
        fetch_multidomain_4k_candidates=lambda *_a, **_kw: [cand],
        download_verified_image=lambda _u, dest, *_a, **_kw: (Path(dest).write_bytes(b"\xff\xd8\xff\xd9") and None) or (1280, 720, {"passed": True, "score": 1.0, "flags": []}),
    )
    tier1_res = media_selector._try_tier1_real_photo(
        "ch02_04/baghdad_civic_test.jpg", post_reject_dest, query="Baghdad bridge", ar_desc="بغداد", motif="skyline",
        allowed={"upload.wikimedia.org"}, used_urls=set(), timeout=5, include_unaccepted=False, min_width=3840, min_height=2160,
        min_aspect=1.25, check_aesthetic_harmony=False, min_harmony_score=0.45, remote_source_type="remote", err_list=err_list, aesthetic_notes=[],
    )
    assert tier1_res is None and not post_reject_dest.exists() and any(e["error_type"] == "CandidateRejected" for e in err_list)


def test_unified_ai_8k_upgrade_idempotency_and_saved_schema(tmp_path: Path, monkeypatch):
    """upgrade_chapter_to_8k upgrades to verified AI 8K plate once and is idempotent on repeat runs."""
    real_dir, manifest_path, calls = setup_ai_8k_manifest_fixture(tmp_path, monkeypatch)
    run1 = media_selector.upgrade_chapter_to_8k(
        "ch02_04", manifest_path=manifest_path, real_dir=real_dir, check_aesthetic_harmony=False, ai_provider="openai",
    )
    assert calls["n"] == 1 and run1["upgraded_count"] == 1 and run1["already_8k_count"] == 0
    saved = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert len(saved) == 1
    rec = saved[0]
    assert rec["source_type"] == "ai_4k_plate" and rec["provider_used"] is True and rec["is_8k"] is True
    assert rec["plate_width"] == 7680 and rec["plate_height"] == 4320
    assert rec["source_width"] == 1536 and rec["source_height"] == 1024
    assert rec["visual_verified"] is False
    run2 = media_selector.upgrade_chapter_to_8k(
        "ch02_04", manifest_path=manifest_path, real_dir=real_dir, check_aesthetic_harmony=False, ai_provider="openai",
    )
    assert calls["n"] == 1 and run2["upgraded_count"] == 0 and run2["already_8k_count"] == 1


def test_unified_ai_8k_preflight_and_local_sha256_hydration(tmp_path: Path, monkeypatch):
    """Upgraded AI 8K manifest passes preflight and verifies local SHA-256 hydration including corruption detection."""
    real_dir, manifest_path, _calls = setup_ai_8k_manifest_fixture(tmp_path, monkeypatch)
    media_selector.upgrade_chapter_to_8k(
        "ch02_04", manifest_path=manifest_path, real_dir=real_dir, check_aesthetic_harmony=False, ai_provider="openai",
    )
    rep = media_selector.preflight_media_manifest(manifest_path=manifest_path, real_dir=real_dir, verify_live=False, check_unused=False)
    assert rep["schema_uniform"] is True and rep["procedural_fallback_count"] == 0 and rep["ai_8k_plate_count"] == 1
    for key in ("fallback_paths", "invalid_note_paths", "sub_8k_paths", "false_8k_paths", "invalid_url_paths"):
        assert rep[key] == []
    assert rep["metadata_valid"] is True
    hyd_ok = media_selector.hydrate_local_assets(manifest_path=manifest_path, real_dir=real_dir, normalize_manifest=False)
    assert hyd_ok["already_present"] == 1 and hyd_ok["invalid_url_paths"] == [] and hyd_ok["sha256_mismatches"] == []
    (real_dir / "ch02_04" / "ai_upgrade_demo.jpg").write_bytes(b"\xff\xd8\xff\xe0corrupted\xff\xd9")
    hyd_bad = media_selector.hydrate_local_assets(manifest_path=manifest_path, real_dir=real_dir, normalize_manifest=False)
    assert len(hyd_bad["sha256_mismatches"]) == 1 and hyd_bad["invalid_url_paths"] == []


@pytest.mark.requires_pil
def test_safe_open_image_exif_transpose_and_aesthetic_rejection_gates(tmp_path: Path, monkeypatch, pil_image):
    """EXIF transposition in safe_open_image and luminance/entropy/border aesthetic rejection gates."""
    exif_jpg = tmp_path / "rotated.jpg"
    raw_im = pil_image.new("RGB", (80, 40), (30, 60, 120))
    for y in range(40):
        for x in range(20):
            raw_im.putpixel((x, y), (220, 40, 40))
    exif = raw_im.getexif()
    exif[274] = 6
    raw_im.save(exif_jpg, format="JPEG", exif=exif)
    with safe_open_image(exif_jpg) as opened:
        assert opened.size == (40, 80)
    rich_im = pil_image.new("RGB", (160, 90), (60, 70, 95))
    for y in range(90):
        for x in range(160):
            rich_im.putpixel((x, y), (40 + (x * 110) // 160, 45 + (y * 90) // 90, 60 + ((x + y) * 60) // 250))
    letterboxed = rich_im.copy()
    for y in (*range(0, 12), *range(78, 90)):
        for x in range(160):
            letterboxed.putpixel((x, y), (0, 0, 0))
    monkeypatch.setattr(media_selector, "np", None)
    ev_black = media_selector.evaluate_aesthetic_harmony(pil_image.new("RGB", (160, 90), (4, 4, 4)))
    assert ev_black["harmonious"] is False and {"too_dark_near_black", "low_visual_entropy"}.issubset(ev_black["reasons"])
    ev_flat = media_selector.evaluate_aesthetic_harmony(pil_image.new("RGB", (160, 90), (110, 110, 110)))
    assert ev_flat["harmonious"] is False and "low_visual_entropy" in ev_flat["reasons"]
    ev_rich = media_selector.evaluate_aesthetic_harmony(rich_im)
    assert ev_rich["harmonious"] is True and ev_rich["metrics"]["luminance_entropy"] >= 2.2 and ev_rich["metrics"]["border_band_ratio"] == 0.0
    ev_lb = media_selector.evaluate_aesthetic_harmony(letterboxed)
    assert ev_lb["harmonious"] is False and "excessive_border_bands" in ev_lb["reasons"] and ev_lb["metrics"]["border_band_ratio"] >= 0.5
    indigo_im = pil_image.new("RGB", (160, 90), media_selector.INDIGO_BG)
    assert media_selector.evaluate_aesthetic_harmony(indigo_im, allow_studio_indigo=True)["harmonious"] is True
    assert media_selector.evaluate_aesthetic_harmony(indigo_im, allow_studio_indigo=False)["harmonious"] is False


@pytest.mark.requires_pil
@pytest.mark.requires_numpy
def test_exif_luhn_indic_border_and_homonym_screening(tmp_path: Path):
    """Verify EXIF format-preserving transpose, Luhn PAN/expiry & Indic OCR, film-border detection, and homonym rejection."""
    import numpy as np
    from PIL import Image as pil_image
    # 1. EXIF orientation 3 & 6 transpose preserves .format and produces upright pixels
    base = pil_image.new("RGB", (40, 20), (10, 20, 30))
    for x in range(40):
        for y in range(10):
            base.putpixel((x, y), (220, 30, 30))
    for orient, exp_size in ((3, (40, 20)), (6, (20, 40))):
        buf = io.BytesIO()
        exif = base.getexif()
        exif[274] = orient
        base.save(buf, format="JPEG", exif=exif.tobytes())
        raw = buf.getvalue()
        with safe_open_image(io.BytesIO(raw)) as im:
            assert im.format == "JPEG" and im.size == exp_size
            if orient == 3:
                assert im.getpixel((20, 17))[0] > 180
        dec = media_selector.decode_validated_image_bytes(raw, source="exif_test.jpg")
        assert dec.size == exp_size
    # 2. OCR rejects Luhn-valid payment card PAN + expiry, Tamil/Indic text, URLs, and ESA watermark
    pan_flags = media_selector.scan_ocr_foreign_text("MasterCard 5425 2334 3010 9903 VALID THRU 08/27")
    assert "ocr_payment_card_pan" in pan_flags and "ocr_payment_card_expiry" in pan_flags
    indic_flags = media_selector.scan_ocr_foreign_text("Elephant Corridor யானை வழித்தடம்")
    assert any(f.startswith("ocr_foreign_indic:") for f in indic_flags)
    url_flags = media_selector.scan_ocr_foreign_text("Visit consumerrights.ae and ESA172")
    assert any(f.startswith("ocr_url:") for f in url_flags)
    assert any(f.startswith("ocr_agency_logo:") for f in url_flags)
    # 3. Archival black/white film borders flagged by _detect_archival_film_borders
    arr = np.full((120, 200, 3), 130, dtype=np.uint8)
    arr[:10, :, :] = 4
    arr[-10:, :, :] = 4
    b_flags, b_risk, b_meta = media_selector._detect_archival_film_borders(arr)
    assert "archival_film_border:black" in b_flags and b_risk >= 0.8 and b_meta["border_clean"] is False


def test_plate_cache_ver_and_negative_content_homonym_relevance_guards():
    """Bumped PLATE_CACHE_VER and negative-content/homonym rejection in score_candidate_relevance."""
    from components import plates
    assert plates.PLATE_CACHE_VER == "mustafa-dec31-8k-lumafloor5"
    bad_cases = [
        ("government ministry coordination", "Small statuette of a naked woman.jpg", "nude figurine"),
        ("digital server rack", "Board on elephant corridor in Anaimalai Tiger Reserve.jpg", "wildlife sign"),
        ("parliament cabinet reform", "Antique wooden table cabinet furniture.jpg", "vintage cabinet"),
        ("national cloud datacenter", "Clouds in Iraq sky landscape.jpg", "weather clouds"),
        ("official paper documents", "Bark for making paper craft.jpg", "handmade paper"),
    ]
    for q, title, desc in bad_cases:
        res = media_selector.score_candidate_relevance(
            q, {"title": title, "description": desc, "categories": [], "source_url": f"https://upload.wikimedia.org/{title}", "width": 8000, "height": 5000, "is_8k": True}
        )
        assert res["accepted"] is False, f"Expected rejection for {title!r}: {res}"


def test_openverse_cdn_allowlist_and_license_validation(repo_ast_cache):
    """Openverse upstream CDNs are allowlisted with commercial-safe metadata while unsafe hosts/licenses stay blocked."""
    cfg = repo_ast_cache.get_json(ALLOWLIST_JSON)
    by_host = {d["host"]: d for d in cfg["domains"]}
    allowed = media_selector.load_allowed_domains()
    expected_hosts = ("live.staticflickr.com", "images.rawpixel.com", "cdn.stocksnap.io", "pd.w.org")
    for host in expected_hosts:
        entry = by_host.get(host)
        assert entry is not None, f"Missing Openverse CDN host {host}"
        assert entry["category"] and entry["role"] == "cdn" and entry["license"] and entry["commercial_safe"] is True
        assert media_selector.is_url_allowed(f"https://{host}/photo.jpg", allowed) is True
        assert media_selector.is_url_allowed(f"http://{host}/photo.jpg", allowed) is False
    for blocked in (
        "https://127.0.0.1/img.jpg",
        "https://169.254.169.254/img.jpg",
        "https://localhost/img.jpg",
        "https://unlisted.example.org/img.jpg",
    ):
        assert media_selector.is_url_allowed(blocked, allowed) is False
    ok_item = {
        "url": "https://live.staticflickr.com/65535/12345_k.jpg",
        "license": "by", "width": 4200, "height": 2800,
        "title": "Baghdad skyline dusk", "creator": "Photog", "tags": [{"name": "baghdad"}],
    }
    assert media_selector._norm_openverse_item(ok_item, allowed, 8, 3840, 2160, "baghdad") is not None
    for bad_lic in ("by-nc", "by-nd", "by-nc-sa"):
        bad_item = dict(ok_item, license=bad_lic)
        assert media_selector._norm_openverse_item(bad_item, allowed, 8, 3840, 2160, "baghdad") is None


def test_selector_gating_contracts_direct_batch_wikimedia_and_procedural(tmp_path: Path, monkeypatch):
    """Verify _try_fetch_direct_remote, include_unaccepted, _fetch_wikimedia_engine 8K floor, and generate_ai_4k_plate dims."""
    allowed = media_selector.load_allowed_domains()
    dest, seen_dims, errs, used = tmp_path / "direct_rej.jpg", {}, [], set()
    monkeypatch.setattr(media_selector, "download_verified_image", lambda _u, out_p, *_a, **_kw: (Path(out_p).write_bytes(b"\xff\xd8\xff\xe0" + b"\x00" * 32 + b"\xff\xd9"), (4000, 2667, {"passed": True, "score": 1.0, "flags": [], "ocr_used": False, "metrics": {}}))[1])
    monkeypatch.setattr(media_selector, "score_candidate_relevance", lambda _q, _c, **kw: (seen_dims.update(w=kw.get("min_width", 0), h=kw.get("min_height", 0)), {"accepted": False, "score": 0.2, "is_4k": True, "is_8k": False, "components": {}, "rejection_reasons": ["weak_semantic_overlap"]})[1])
    url = "https://upload.wikimedia.org/wikipedia/commons/a/a1/Test.jpg"
    res = media_selector._try_fetch_direct_remote(
        "ch01/test.jpg", dest, stage="manifest", download_url=url, source_url=url, source_domain="upload.wikimedia.org",
        attribution="Test", license_name="CC0", crop_box=None, query="Baghdad skyline", ar_desc="", motif="skyline",
        allowed=allowed, check_aesthetic_harmony=False, min_harmony_score=0.45, used_urls=used, fallback_errors=errs, min_width=7680, min_height=4320,
    )
    assert res is None and not dest.exists() and len(errs) == 1 and used == set() and seen_dims == {"w": 7680, "h": 4320}
    monkeypatch.setattr(media_selector, "require_online", lambda *_a, **_kw: None)
    monkeypatch.setattr(media_selector, "_build_multidomain_providers", lambda _e=None: [(
        "fake", "https://upload.wikimedia.org", lambda *_a, **_kw: [
            {"url": f"https://upload.wikimedia.org/wikipedia/commons/{i}/{i}{i}/{name}.jpg", "title": name, "description": "", "license": "CC0", "width": 4000, "height": 2667}
            for i, name in ((1, "Good"), (2, "Weak"))
        ], True,
    )])
    monkeypatch.setattr(media_selector, "score_candidate_relevance", lambda _q, c, **_kw: {
        "accepted": "Good" in c["url"], "score": 0.85 if "Good" in c["url"] else 0.35,
        "is_4k": True, "is_8k": False, "components": {}, "rejection_reasons": [] if "Good" in c["url"] else ["weak_semantic_overlap"],
    })
    only_ok = media_selector.fetch_multidomain_4k_candidates("Baghdad skyline", allowed, include_unaccepted=False)
    with_unacc = media_selector.fetch_multidomain_4k_candidates("Baghdad skyline", allowed, include_unaccepted=True)
    assert len(only_ok) == 1 and only_ok[0]["_rel_accepted"] is True
    assert len(with_unacc) == 2 and with_unacc[0]["_rel_accepted"] is True and with_unacc[1]["_rel_accepted"] is False and "weak_semantic_overlap" in with_unacc[1]["rejection_reasons"]
    _resp = lambda p: types.SimpleNamespace(status_code=200, json=lambda: p)
    monkeypatch.setattr(media_selector, "_safe_http_get", lambda _u, _a, *, params=None, **_kw: _resp({"query": {"pages": {}}}) if "filew:>" in str((params or {}).get("gsrsearch", "")) else _resp({"query": {"pages": {"1": {
        "title": "File:Baghdad_4k.jpg", "imageinfo": [{"url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/Baghdad_4k.jpg", "width": 4096, "height": 2160, "mime": "image/jpeg", "extmetadata": {"LicenseShortName": {"value": "CC0"}}}],
    }}}}))
    assert media_selector._fetch_wikimedia_engine("Baghdad skyline", allowed, min_width=7680, min_height=4320) == []
    monkeypatch.setattr(media_selector, "generate_cinematic_plate", lambda _r, d, width=3840, height=2160: (Path(d).write_bytes(b"\xff\xd8\xff\xd9"), (width, height))[1])
    proc = media_selector.generate_ai_4k_plate("ch01/p.jpg", tmp_path / "p.jpg", width=3840, height=2160, provider=None, use_env_provider=False)
    assert proc["plate_width"] == 3840 and proc["plate_height"] == 2160 and proc["resolution"] == "3840x2160" and proc["is_8k"] is False


def test_manifest_anti_stuffing_empty_dim_and_mosque_cluster_guards():
    """Verify query-echo rejection, empty-dimension note rejection, and mosque/location cluster reuse rejection."""
    stuffed = {
        "path": "ch02_04/inbox.jpg",
        "query": "government conference meeting table room",
        "source_type": "real_photo",
        "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/Random_Room.jpg",
        "license": "CC0",
        "attribution": "Random Room.jpg — Author (government conference meeting)",
        "description": "Unrelated dining room. — government conference meeting table room",
        "categories": "", "source_width": 8000, "source_height": 5000, "semantic_score": 0.80,
    }
    rel_ev = media_selector._audit_manifest_entry_relevance(stuffed)
    assert rel_ev["query_echo_stuffed"] is True and "query_echo_stuffed" in rel_ev["rejection_reasons"]
    bad_note_rec = {
        "visual_verified": True, "source_width": 8000, "source_height": 5000, "is_8k": True,
        "screening_notes": "Verified native 8K plate via upload.wikimedia.org (, CC BY-SA 4.0; SHA-256 abc).",
    }
    note_issues = media_selector._audit_manifest_provenance_notes(bad_note_rec)
    assert any("empty-dimension" in i for i in note_issues), note_issues
    s1 = media_selector.normalize_wikimedia_series_stem("https://upload.wikimedia.org/wikipedia/commons/a/a1/Bakr_Efendi_Mosque_Mihrab_Mosul_%2831982%29.jpg")
    s2 = media_selector.normalize_wikimedia_series_stem("https://upload.wikimedia.org/wikipedia/commons/b/b2/Bakr_Efendi_Mosque_Entrance_Mosul.jpg")
    assert s1 == s2 == "bakr_efendi_mosque_mosul"
    mosque_recs = [
        {"path": "ch02_04/a.jpg", "query": "office paper inbox", "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/Bakr_Efendi_Mosque_Mihrab_Mosul.jpg", "shots": ["S11"]},
        {"path": "ch02_04/b.jpg", "query": "cloud data center", "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/a2/Al-Ridwani_Mosque_Mihrab_Mosul.jpg", "shots": ["S19"]},
        {"path": "ch08_10/c.jpg", "query": "payment gateway", "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/a3/Shaykh_Abd_al-Halim_Mosque_Mosul.jpg", "shots": ["S80"]},
    ]
    cluster_hits = media_selector._audit_manifest_series_reuse_entries(mosque_recs)
    assert any("mosque:mosul" in h for h in cluster_hits), cluster_hits


def test_semantic_set_difference_mena_anchor_shot_order_and_single_token_guards():
    """Verify set-difference foreign/brand guards, non-scenic MENA anchor, S52<S52b ordering, and >=2-token relevance."""
    wm_u = "https://upload.wikimedia.org/wikipedia/commons/a/"
    for query, title, desc, rel, reason in (
        ("Courthouse government building", "US Courthouse Rock Island Illinois", "Courthouse architecture", "a1/US_Courthouse_Rock_Island_Illinois.jpg", "geographic_mismatch"),
        ("amazon cloud warehouse", "Amazon Apple store display", "Amazon retail showcase", "a2/Amazon_Apple_display.jpg", "corporate_brand_mismatch"),
        ("Baghdad Iraq hospital medical center", "Wolfson Medical Center Holon Israel", "Hospital clinical entrance", "a3/Wolfson_Medical_Center_Holon_Israel.jpg", "geographic_mismatch"),
        ("financial market regulation index", "Modern Market Facade", "Outdoor vendor stall", "a4/Modern_Market_Facade.jpg", "weak_semantic_overlap"),
    ):
        res = media_selector.score_candidate_relevance(query, {"title": title, "description": desc, "url": wm_u + rel, "license": "CC0", "width": 8000, "height": 5000})
        assert res["accepted"] is False and reason in res["rejection_reasons"]
    assert {"israel", "holon", "oregon", "illinois", "budapest", "wolfson"}.issubset(media_selector.FOREIGN_CITY_LANDMARK_TOKENS)
    assert {"nvidia", "apple", "huawei", "amazon", "google"}.issubset(media_selector.CORPORATE_BRAND_TOKENS)
    assert {"spacecraft", "cubesat", "moxie", "rover", "afrc"}.issubset(media_selector.OFF_SUBJECT_AEROSPACE_TOKENS)
    assert {"canadian", "algerian", "nigerian", "japanese", "euro"}.issubset(media_selector.FOREIGN_NON_IRAQ_CURRENCY_TOKENS)
    assert sorted(["S52b", "S52", "S51"], key=media_selector._shot_order_key) == ["S51", "S52", "S52b"]
    reuse_hits = media_selector._audit_manifest_series_reuse_entries([
        {"path": "ch05_07/a.jpg", "query": "parliament hall", "source_url": f"{wm_u}a1/Parliament_Hall_01.jpg", "shots": ["S51"]},
        {"path": "ch05_07/b.jpg", "query": "parliament hall", "source_url": f"{wm_u}a2/Parliament_Hall_02.jpg", "shots": ["S52"]},
    ])
    assert any("consecutive" in h or "parliament_hall" in h for h in reuse_hits), reuse_hits


@pytest.mark.requires_pil
def test_ocr_fail_closed_and_manifest_cross_chapter_wiring(tmp_path: Path, monkeypatch, pil_image):
    """OCR screening fails closed when tesseract is unavailable; cross-chapter wiring flags retired keys and mismatches."""
    import builtins
    img_path = tmp_path / "clean_plate.jpg"
    pil_image.new("RGB", (640, 360), (40, 60, 80)).save(img_path, format="JPEG")
    real_import = builtins.__import__
    def _block_pytesseract(name, *args, **kwargs):
        if name == "pytesseract":
            raise ImportError("no pytesseract")
        return real_import(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", _block_pytesseract)
    monkeypatch.setattr(media_selector.shutil, "which", lambda _cmd: None)
    ocr_res = media_selector.screen_image_for_watermarks_and_logos(img_path)
    assert ocr_res["passed"] is False and ocr_res["score"] == 0.0 and "ocr_unavailable" in ocr_res["flags"]
    recs = [{"path": "ch05_07/s35_tax_ledger.jpg", "shots": ["S77AppBreaksDayOne"]}]
    miswired_paths, wiring_viols = media_selector._audit_manifest_cross_chapter_wiring(recs)
    assert "ch05_07/s35_tax_ledger.jpg" in miswired_paths
    assert any("cross-chapter plate miswiring" in v for v in wiring_viols), wiring_viols
    assert "s118_savings_150m_dollars" in media_selector._RETIRED_THEME_KEYS


def test_ocr_extract_text_fail_closed_and_thread_safe_env(monkeypatch, patch_attrs):
    """_ocr_extract_text passes OMP_THREAD_LIMIT via subprocess env without mutating os.environ and fails closed."""
    import builtins
    import os
    import subprocess
    crop = type("_FakeCrop", (), {"save": lambda self, fp, **_kw: Path(fp).write_bytes(b"\x89PNG\r\n\x1a\n")})()
    real_import = builtins.__import__
    monkeypatch.setattr(builtins, "__import__", lambda name, *a, **kw: (_ for _ in ()).throw(ImportError("forced CLI fallback")) if name == "pytesseract" else real_import(name, *a, **kw))
    monkeypatch.setattr(media_selector.shutil, "which", lambda _cmd: "/usr/bin/tesseract")
    patch_attrs(media_selector, _crop_has_text_energy=lambda _c: True, _prepare_ocr_variants=lambda c: [c], _get_tesseract_langs=lambda: "eng")
    monkeypatch.delenv("OMP_THREAD_LIMIT", raising=False)
    captured_envs: list[dict] = []
    tsv = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext\n5\t1\t1\t1\t1\t1\t0\t0\t10\t10\t92\tCLEAN\n"
    monkeypatch.setattr(media_selector, "run_subprocess", lambda cmd, **_kw: (captured_envs.append(dict(_kw.get("env") or {})), subprocess.CompletedProcess(cmd, 0, stdout=tsv, stderr=""))[1])
    ok, text = media_selector._ocr_extract_text([crop])
    assert ok is True and "CLEAN" in text and captured_envs and captured_envs[-1].get("OMP_THREAD_LIMIT") == "1" and "OMP_THREAD_LIMIT" not in os.environ
    for runner in (
        lambda cmd, **_kw: subprocess.CompletedProcess(cmd, 1, stdout="partial", stderr="error"),
        lambda cmd, **_kw: (_ for _ in ()).throw(subprocess.TimeoutExpired(cmd=cmd, timeout=5)),
        lambda cmd, **_kw: (_ for _ in ()).throw(OSError("exec failed")),
    ):
        monkeypatch.setattr(media_selector, "run_subprocess", runner)
        assert media_selector._ocr_extract_text([crop]) == (False, "")


def test_v6_disk_ocr_no_suppression_and_cache_hygiene(tmp_path: Path, patch_attrs):
    """Self-attested v6 entries never suppress on-disk screening failures, and cache keys encode numpy availability."""
    img_path = tmp_path / "ch02_04" / "plate.jpg"
    img_path.parent.mkdir(parents=True, exist_ok=True)
    payload = b"fake-jpeg-bytes-for-screening"
    img_path.write_bytes(payload)
    sha = hashlib.sha256(payload).hexdigest()
    rec = {"path": "ch02_04/plate.jpg", "content_sha256": sha, "screening_schema_version": 6, "ocr_summary": "clean_ocr_verified_v6"}
    cache_file = tmp_path / "qc_disk_ocr_cache.json"
    patch_attrs(media_selector, _disk_ocr_cache_path=lambda _root=None: cache_file)
    for failure_flags in (["corner_logo:top_right"], ["edge_banner:bottom"], ["archival_film_border:black"], ["ocr_foreign_cjk:漢字"], ["high_text_density:0.42"]):
        if cache_file.exists():
            cache_file.unlink()
        patch_attrs(media_selector, _DISK_OCR_CACHE_LOADED=False, _DISK_OCR_CACHE_MEM={})
        viols: list[str] = []
        media_selector.validate_manifest_entry_sha256_and_disk_ocr(
            rec, "ch02_04/plate.jpg", rel_path_raw="ch02_04/plate.jpg", root=tmp_path, root_resolved=tmp_path.resolve(),
            require_provenance=True, check_disk_ocr=True,
            screen_image_fn=lambda _p, _f=failure_flags: {"passed": False, "score": 0.1, "flags": list(_f), "ocr_used": True},
            violations=viols,
        )
        assert viols, f"Expected violation for v6 entry with flags {failure_flags}"
    patch_attrs(media_selector, np=None)
    key_no_np = media_selector._disk_ocr_cache_key(sha)
    patch_attrs(media_selector, np=object())
    key_with_np = media_selector._disk_ocr_cache_key(sha)
    assert ":np0" in key_no_np and ":np1" in key_with_np and key_with_np != key_no_np
    media_selector._DISK_OCR_CACHE_MEM[key_with_np] = {"passed": True, "flags": [], "numpy_available": True}
    media_selector._save_disk_ocr_cache(tmp_path.resolve())
    patch_attrs(media_selector, _DISK_OCR_CACHE_LOADED=False, _DISK_OCR_CACHE_MEM={})
    loaded = media_selector._load_disk_ocr_cache(tmp_path.resolve())
    assert key_with_np in loaded and loaded[key_with_np]["numpy_available"] is True


def test_missing_provenance_keys_enforced_and_real_vision_score():
    """Missing screening_schema_version or ocr_summary fails provenance audit; vision_semantic_score is non-synthetic."""
    missing_v6 = {
        "path": "ch02_04/missing_v6.jpg",
        "visual_verified": True,
        "screening_method": "auto_screen_v6",
        "screening_notes": "Checked clean.",
        "vision_semantic_score": 0.90,
        "content_sha256": "a" * 64,
    }
    bad_viols: list[str] = []
    media_selector.audit_manifest_visual_verification(missing_v6, "ch02_04/missing_v6.jpg", require_provenance=True, violations=bad_viols)
    assert any("screening_schema_version" in v or "ocr_summary" in v for v in bad_viols), bad_viols
    # Real pixel/OCR/harmony vision_semantic_score behavior
    clean_v = {"passed": True, "ocr_used": True, "score": 0.95, "flags": [], "metrics": {"text_density": 0.02}}
    vss_clean = media_selector._compute_vision_semantic_score(0.84, clean_v, harmony={"score": 0.88})
    assert 0.80 <= vss_clean <= 0.98
    assert abs(vss_clean - round(0.5 + 0.5 * 0.84, 4)) > 1e-4
    no_ocr_v = {"passed": True, "ocr_used": False, "score": 0.95, "flags": [], "metrics": {"text_density": 0.02}}
    assert media_selector._compute_vision_semantic_score(0.95, no_ocr_v, harmony={"score": 0.95}) <= 0.55
    dense_v = {"passed": True, "ocr_used": True, "score": 0.90, "flags": ["high_text_density:0.45"], "metrics": {"text_density": 0.45}}
    assert media_selector._compute_vision_semantic_score(0.90, dense_v, harmony={"score": 0.90}) < 0.70


def test_loc_attribution_and_series_reuse_detection():
    """Library of Congress attribution prefix is not false-rejected; foreign venues and adjacent reuse are caught."""
    # Clean Library of Congress attribution on Baghdad photo should NOT trigger archival_document_scan
    loc_reasons = media_selector.verify_positive_geo_and_domain_anchors(
        "baghdad historic bridge architecture",
        title="Library of Congress (Baghdad Tigris Bridge, Iraq)",
        description="Historic masonry bridge crossing the Tigris river in Baghdad, Iraq.",
        categories="Baghdad|Bridges|Iraq",
    )
    assert not any(r.startswith("archival_document_scan") for r in loc_reasons), loc_reasons
    # Genuine archival scan patterns must still be rejected
    scan_reasons = media_selector.verify_positive_geo_and_domain_anchors(
        "baghdad historic bridge architecture",
        title="Library of Congress (Baghdad Tigris Bridge glass negative)",
        description="Harris & Ewing glass negative scan.",
        categories="Baghdad|Bridges",
    )
    assert any(r.startswith("archival_document_scan") for r in scan_reasons), scan_reasons
    # Foreign venue / official tokens must be rejected on Iraq/institutional queries
    for title in (
        "Oslo City Hall plenary chamber Norway",
        "Isabella Lovin addressing European Parliament Strasbourg",
        "Yatomi City Library reading hall Japan",
    ):
        f_reasons = media_selector.verify_positive_geo_and_domain_anchors("iraq government council hall", title=title, description=title)
        assert f_reasons, f"Expected rejection for {title!r}"
    # Exact plate reuse across adjacent shots must be caught
    adj_exact = [
        {"path": "ch05_07/same.jpg", "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/Unique_A.jpg", "content_sha256": "1" * 64, "shots": ["S60"]},
        {"path": "ch05_07/same.jpg", "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/Unique_A.jpg", "content_sha256": "1" * 64, "shots": ["S61"]},
    ]
    exact_hits = media_selector._audit_manifest_series_reuse_entries(adj_exact)
    assert any("exact plate reuse" in h or "consecutive" in h for h in exact_hits), exact_hits
    # Split-plate shot sharing stem with adjacent shot must be caught
    split_recs = [
        {"path": "ch05_07/s70a.jpg", "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/Ministry_Building_01.jpg", "content_sha256": "2" * 64, "shots": ["S70"]},
        {"path": "ch05_07/s70b.jpg", "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/a2/Other_Plaza_01.jpg", "content_sha256": "3" * 64, "shots": ["S70"]},
        {"path": "ch05_07/s71.jpg", "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/a3/Ministry_Building_02.jpg", "content_sha256": "4" * 64, "shots": ["S71"]},
    ]
    split_hits = media_selector._audit_manifest_series_reuse_entries(split_recs)
    assert any("ministry_building" in h for h in split_hits), split_hits


def test_manifest_and_themes_hygiene_invariants(repo_ast_cache):
    """Committed manifest and media_themes.json satisfy v6 screening and manifest hygiene invariants."""
    records = repo_ast_cache.get_json(media_selector.MANIFEST_JSON)
    by_path = {r["path"]: r for r in records}
    # 1. Zero duplicate content_sha256 across distinct entries
    shas = [r.get("content_sha256") for r in records if r.get("content_sha256")]
    assert len(shas) == len(set(shas)), "Duplicate content_sha256 detected in media_manifest.json"
    # 2. All aesthetic_tier values are integer 1 (no string 'real_photo')
    assert all(isinstance(r.get("aesthetic_tier"), int) and not isinstance(r.get("aesthetic_tier"), bool) for r in records)
    # 3. Missing shot name S112FeasibilityStudy restored on ch11_14/s112_draft_law_signing.jpg
    assert "S112FeasibilityStudy" in (by_path["ch11_14/s112_draft_law_signing.jpg"].get("shots") or [])
    # 4. Zero synthetic linear vision_semantic_score = round(0.5 + 0.5 * semantic_score, 4)
    synthetic = [
        r["path"]
        for r in records
        if r.get("semantic_score") is not None
        and r.get("vision_semantic_score") is not None
        and abs(float(r["vision_semantic_score"]) - round(0.5 + 0.5 * float(r["semantic_score"]), 4)) < 1e-4
    ]
    assert synthetic == [], f"Synthetic linear vision_semantic_score found on: {synthetic[:5]}"
    # 5. Zero hardcoded foreign venue queries in media_themes.json
    themes_text = repo_ast_cache.get_text(REPO_ROOT / "videos" / "iraq-digital-govt" / "media_themes.json").lower()
    for banned_q in ("oslo city hall", "yatomi", "stadtbibliothek", "teti", "mining and chemical combine", "houmt souk"):
        assert banned_q not in themes_text, f"Hardcoded foreign venue query {banned_q!r} still in media_themes.json"


# ---------------------------------------------------------------------------
# Local Media/Thumbnails-Only Fixtures & Helpers
# ---------------------------------------------------------------------------


class FakeUrllib3HTTPSConnection:
    """Minimal urllib3 HTTPSConnection stub for SSRF/pinned-IP tests."""

    def __init__(self, host, port=443, timeout=None, source_address=None, socket_options=None, **kw):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.source_address = source_address
        self.socket_options = socket_options

    def _new_conn(self):
        return ("real", self.host, self.port)


@pytest.fixture
def make_fake_resolve_background():
    """Return a factory building `resolve_aesthetic_background` or DNS-resolve stubs."""
    def _factory(
        *,
        result_builder=None,
        record_dims: list | None = None,
        record_kwargs: dict | None = None,
        write_bytes: bytes | None = None,
        dns_ip: str | None = None,
    ):
        if dns_ip is not None:
            def _dns(url, _allowed, resolve_dns: bool = True):
                return url, (dns_ip,), ()
            return _dns
        def _resolve(norm_rel, dest_path, **kwargs):
            if record_dims is not None:
                record_dims.append((kwargs.get("min_width"), kwargs.get("min_height")))
            if record_kwargs is not None:
                record_kwargs.update(kwargs)
            if write_bytes is not None:
                Path(dest_path).write_bytes(write_bytes)
            if callable(result_builder):
                return result_builder(norm_rel, dest_path, **kwargs)
            return {"path": norm_rel}
        return _resolve
    return _factory


@pytest.fixture(scope="session")
def _cached_live_media_manifest_preflight() -> dict:
    """Session-scoped live `assets/media_manifest.json` preflight audit (manifest-only)."""
    return media_selector.preflight_media_manifest(verify_live=False, check_unused=True, manifest_only=True)


@pytest.fixture
def live_media_manifest_preflight(_cached_live_media_manifest_preflight: dict) -> dict:
    """Isolated copy of the session-cached manifest-only preflight audit."""
    return copy.deepcopy(_cached_live_media_manifest_preflight)


@pytest.fixture(scope="session")
def _cached_live_media_manifest_preflight_disk() -> dict:
    """Session-scoped live `assets/media_manifest.json` preflight audit (including local disk status)."""
    return media_selector.preflight_media_manifest(verify_live=False, check_unused=True, manifest_only=False)


@pytest.fixture
def live_media_manifest_preflight_disk(_cached_live_media_manifest_preflight_disk: dict) -> dict:
    """Isolated copy of the session-cached disk+manifest preflight audit."""
    return copy.deepcopy(_cached_live_media_manifest_preflight_disk)


@pytest.fixture(scope="session")
def _cached_live_media_manifest_qc() -> dict:
    """Session-scoped live `assets/media_manifest.json` qc_local native-resolution & provenance audit."""
    return qc_local.check_media_manifest_native_resolution(require_provenance=True, check_disk_ocr=False)


@pytest.fixture
def live_media_manifest_qc(_cached_live_media_manifest_qc: dict) -> dict:
    """Isolated copy of the session-cached qc_local manifest audit."""
    return copy.deepcopy(_cached_live_media_manifest_qc)


def make_preflight_manifest_entries() -> list[dict]:
    """Build standard preflight test manifest entries exercising caps, contradictions, denylist, duplicates, and unused."""
    base = {"source_type": "remote", "source_category": "real_photo", "source_domain": "upload.wikimedia.org", "width": 3840, "height": 2160}
    return [
        make_manifest_entry(
            "cap.jpg", **base,
            source_url="https://upload.wikimedia.org/wikipedia/commons/a/a1/Cap.jpg",
            source_width=12288, source_height=8192, is_4k=True, is_8k=True,
            attribution="Wikimedia Commons (Cap.jpg)",
        ),
        make_manifest_entry(
            "contradict.jpg", **base,
            source_url="https://upload.wikimedia.org/wikipedia/commons/thumb/a/a2/Sub.jpg/1920px-Sub.jpg",
            source_width=2880, source_height=1515, is_4k=False, is_8k=True,
            attribution="Wikimedia Commons (Sub.jpg)",
        ),
        make_manifest_entry(
            "porc.jpg", **base,
            source_url="https://upload.wikimedia.org/wikipedia/commons/a/a3/Porc.jpg",
            source_width=4608, source_height=3456, is_4k=True, is_8k=False,
            attribution="Wikimedia Commons (File:Porcelanosa Bank Doors.jpg)",
        ),
        make_manifest_entry(
            "dup.jpg", **base,
            source_url="https://upload.wikimedia.org/wikipedia/commons/a/a3/Porc.jpg",
            source_width=5184, source_height=3456, is_4k=True, is_8k=False,
            attribution="Wikimedia Commons (Clean.jpg)",
        ),
        make_manifest_entry(
            "unused.jpg", **base,
            source_url="https://upload.wikimedia.org/wikipedia/commons/a/a4/Unused.jpg",
            source_width=4000, source_height=2667, is_4k=True, is_8k=False,
            attribution="Wikimedia Commons (Unused.jpg)",
        ),
    ]


def setup_ai_8k_manifest_fixture(tmp_path: Path, monkeypatch):
    """Prepare isolated real-media dir, sub-8K canonical manifest, and stub AI plate resolver."""
    real_dir = tmp_path / "real"
    (real_dir / "ch02_04").mkdir(parents=True)
    manifest_path = tmp_path / "media_manifest.json"
    initial_entry = make_manifest_entry(
        "ch02_04/ai_upgrade_demo.jpg",
        canonical=True,
        source_url="https://upload.wikimedia.org/wikipedia/commons/a/a1/Baghdad_sub8k.jpg",
        source_width=3840,
        source_height=2160,
        content_sha256="b" * 64,
    )
    manifest_path.write_text(json.dumps([initial_entry], indent=2), encoding="utf-8")
    calls = {"n": 0}
    def _fake_resolve_ai(norm_rel, tmp_dest, **kwargs):
        calls["n"] += 1
        Path(tmp_dest).write_bytes(b"\xff\xd8\xff\xe0" + b"\x11" * 256 + b"\xff\xd9")
        return {
            "path": norm_rel, "query": "Baghdad skyline", "context_ar": "بغداد",
            "source_type": "ai_4k_plate", "source_category": "ai_4k_plate",
            "source_domain": "ai://alfarqadi-4k-plate", "source_url": "",
            "license": media_selector.INTERNAL_AI_PLATE_LICENSE,
            "attribution": "Alfarqadi AI 4K Plate (skyline)",
            "source_width": 1536, "source_height": 1024, "plate_width": 7680, "plate_height": 4320,
            "is_8k": False, "provider_used": True, "screening_passed": True,
            "screening_score": 1.0, "screening_flags": [], "screening_method": "", "screening_notes": "",
        }
    monkeypatch.setattr(media_selector, "resolve_aesthetic_background", _fake_resolve_ai)
    return real_dir, manifest_path, calls


def _inject_png_exif_chunk(png_bytes: bytes, exif_payload: bytes, *, post_idat: bool) -> bytes:
    """Insert an `eXIf` PNG chunk either immediately after IHDR (pre-IDAT) or before IEND (post-IDAT)."""
    import struct
    import zlib
    raw_tiff = exif_payload[6:] if exif_payload.startswith(b"Exif\x00\x00") else exif_payload
    chunk = struct.pack(">I", len(raw_tiff)) + b"eXIf" + raw_tiff + struct.pack(">I", zlib.crc32(b"eXIf" + raw_tiff) & 0xFFFFFFFF)
    if not post_idat:
        ihdr_end = 8 + 4 + 4 + struct.unpack(">I", png_bytes[8:12])[0] + 4
        return png_bytes[:ihdr_end] + chunk + png_bytes[ihdr_end:]
    iend_pos = png_bytes.rfind(b"\x00\x00\x00\x00IEND")
    return png_bytes[:iend_pos] + chunk + png_bytes[iend_pos:]


@pytest.mark.requires_pil
def test_safe_open_image_png_lazy_load_pre_post_idat_exif_and_bomb_cap(tmp_path: Path, monkeypatch, pil_image):
    """safe_open_image skips PNG pixel decode without eXIf, transposes pre/post-IDAT eXIf & JPEG, and enforces bomb cap."""
    import io
    from PIL import ImageFile
    from pipeline import common

    plain_png = tmp_path / "plain.png"
    base_im = pil_image.new("RGB", (60, 30), (20, 40, 80))
    base_im.save(plain_png, format="PNG")
    load_calls: list[int] = []
    real_load = ImageFile.ImageFile.load
    monkeypatch.setattr(ImageFile.ImageFile, "load", lambda self: (load_calls.append(1) or real_load(self)))
    with common.safe_open_image(plain_png) as opened:
        assert opened.size == (60, 30) and load_calls == []
    with common.safe_open_image(io.BytesIO(plain_png.read_bytes())) as bio_im:
        assert bio_im.size == (60, 30) and load_calls == []
    exif = base_im.getexif()
    exif[274] = 6
    exif_bytes = exif.tobytes()
    for post_idat, name in ((False, "pre_idat.png"), (True, "post_idat.png")):
        raw = _inject_png_exif_chunk(plain_png.read_bytes(), exif_bytes, post_idat=post_idat)
        p = tmp_path / name
        p.write_bytes(raw)
        with common.safe_open_image(p) as im_t, common.safe_open_image(io.BytesIO(raw)) as bio_t:
            assert im_t.size == (30, 60) and bio_t.size == (30, 60)
        with common.safe_open_image(p, apply_exif_transpose=False) as im_no_t:
            assert im_no_t.size == (60, 30)
    jpg_p = tmp_path / "rot.jpg"
    base_im.save(jpg_p, format="JPEG", exif=exif_bytes)
    with common.safe_open_image(jpg_p) as j_im:
        assert j_im.size == (30, 60)
    with pytest.raises(ValueError, match="exceeds max pixel cap"):
        common.safe_open_image(plain_png, max_pixels=100)


def test_v7_provenance_parity_ocr_summary_and_legacy_v6_rejection():
    """Schema v8 enforces source_domain/source_url parity, host-matched source_category, measured ocr_summary, and rejects v6/v7."""
    assert media_selector.SCREENING_SCHEMA_VERSION == 8
    base = make_manifest_entry("ch02_04/v8_ok.jpg", canonical=True, content_sha256="a" * 64)
    ok_viols: list[str] = []
    media_selector.audit_manifest_visual_verification(base, base["path"], require_provenance=True, violations=ok_viols)
    assert ok_viols == [], ok_viols
    bad_cases = [
        {"source_domain": "images-assets.nasa.gov"},
        {"source_url": "https://images-assets.nasa.gov/image/iss073e0134535/iss073e0134535~orig.jpg", "source_domain": "images-assets.nasa.gov", "source_category": "wikimedia"},
        {"ocr_summary": "clean_ocr_verified_v6"},
        {"ocr_summary": "clean_zero_text"},
        {"screening_schema_version": 6},
        {"screening_schema_version": 7},
        {"screening_method": "vision_ocr_verified_v6"},
        {"screening_method": "vision_ocr_verified_v7"},
    ]
    for patch in bad_cases:
        rec = {**base, **patch}
        viols: list[str] = []
        media_selector.audit_manifest_visual_verification(rec, rec["path"], require_provenance=True, violations=viols)
        assert viols, f"Expected provenance violation for {patch}"


def test_v7_denylist_ocr_brands_palaces_and_geo_coherence():
    """v7 blocks foreign political logos, European palaces, consumer brands, Cyrillic OCR, MENA mismatches, and dark ISS on non-orbital shots."""
    for meta in (
        "POLAND25.EU Presidency Ministerial Meeting",
        "Hermitage Palace St Petersburg gallery hall",
        "Royal Palace of Turin ceremonial chamber",
        "Schloss_Neumarkt courtyard facade",
        "Golestan Palace Tehran mirrors hall",
        "Säynätsalo Town Hall courtyard Finland",
        "Kombinat_Espenhain industrial complex",
        "Souk_Al-Mubarakiya Kuwait market alley",
    ):
        assert media_selector.is_metadata_clean(meta, "") is False, f"Expected metadata rejection: {meta}"
    for foreign_url in (
        "https://upload.wikimedia.org/wikipedia/commons/a/a1/Marrakech_Medina_alley.jpg",
        "https://upload.wikimedia.org/wikipedia/commons/a/a2/Houmet_Souk_Djerba_Tunisia.jpg",
    ):
        viols: list[str] = []
        media_selector._validate_manifest_entry_subject_and_geo_coherence(
            {"query": "baghdad local market street", "description": "Market alley", "attribution": "Wikimedia Commons", "source_url": foreign_url},
            "geo_check.jpg", viols,
        )
        assert viols, f"Expected MENA geo mismatch rejection for {foreign_url}"
    for ocr_text in ("POLAND25.EU", "ZyXEL", "ViewSonic", "ASUS ROG", "Corsair", "Tenda", "AMD", "МИНИСТЕРСТВО ЦИФРОВОГО РАЗВИТИЯ"):
        flags = media_selector.scan_ocr_foreign_text(ocr_text)
        assert flags, f"Expected OCR flag for {ocr_text!r}"
    fab_viols: list[str] = []
    media_selector._validate_manifest_entry_subject_and_geo_coherence(
        {"query": "baghdad parliament session hall", "description": "Baghdad parliament chamber", "attribution": "Baghdad parliament session", "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/Schloss_Neumarkt_hall.jpg"},
        "fab_check.jpg", fab_viols,
    )
    assert fab_viols, "Expected fabricated Baghdad attribution mismatch to be rejected"
    orb_viols: list[str] = []
    media_selector._validate_manifest_entry_subject_and_geo_coherence(
        {"query": "baghdad ministry office desk paperwork", "description": "Night view from space", "attribution": "NASA ISS", "source_url": "https://images-assets.nasa.gov/image/iss073e0134535/iss073e0134535~orig.jpg"},
        "orb_check.jpg", orb_viols,
    )
    assert orb_viols, "Expected dark ISS orbital photo on non-orbital query to be rejected"


def test_v7_provider_agnostic_series_stems_clusters_and_waiver_deletion():
    """Series normalizer unifies NASA+Wikimedia ISS, LoC, Openverse, multi-word & Arabic landmarks; waivers are deleted."""
    assert not hasattr(media_selector, "_LEGACY_CROSS_CHAPTER_SHOT_PLATES")
    assert not hasattr(media_selector, "_LEGACY_ADJACENT_EXACT_PLATE_REUSE")
    assert not hasattr(media_selector, "_FOREIGN_LOCATION_CLUSTER_RE")
    nasa_stem = media_selector.normalize_media_series_stem("https://images-assets.nasa.gov/image/iss071e123456/iss071e123456~orig.jpg")
    wm_iss_stem = media_selector.normalize_media_series_stem("https://upload.wikimedia.org/wikipedia/commons/2/2f/Baghdad_at_night_%28iss073e0134535%29.jpg")
    assert nasa_stem == "nasa_iss_orbital" and wm_iss_stem == "nasa_iss_orbital"
    assert media_selector.normalize_media_series_stem("https://tile.loc.gov/image-services/iiif/service:pnp:matpc:12345/full/pct:100/0/default.jpg")
    assert media_selector.normalize_media_series_stem("https://api.openverse.org/v1/images/abcd1234-ef56/thumb/")
    assert media_selector.normalize_media_series_stem("https://upload.wikimedia.org/wikipedia/commons/a/a1/Courtyard_of_the_Iraq_Museum_01.jpg") == "iraq_museum"
    assert media_selector.normalize_media_series_stem("https://upload.wikimedia.org/wikipedia/commons/a/a2/S%C3%A4yn%C3%A4tsalo_Town_Hall_courtyard.jpg") == "saynatsalo_town_hall"
    assert media_selector.normalize_media_series_stem("https://upload.wikimedia.org/wikipedia/commons/a/a3/%D8%A7%D9%84%D8%A8%D8%A7%D8%A8_%D8%A7%D9%84%D9%88%D8%B3%D8%B7%D8%A7%D9%86%D9%8A_2022.jpg") == "bab_al_wastani"
    rec_foreign = {"source_url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/Marrakech_souk_market.jpg", "query": "baghdad local commerce"}
    assert media_selector._extract_subject_cluster_key(rec_foreign)
    rec_intended = {"source_url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/Estonia_Tallinn_e_gov_center.jpg", "query": "estonia tallinn digital government benchmark"}
    assert media_selector._extract_subject_cluster_key(rec_intended) == ""


def test_provider_telemetry_and_manifest_8k_upgrade(live_media_manifest_preflight, repo_ast_cache):
    """Verify preflight provider/bucket telemetry, >=3 keyless providers, 8K ratio bump, and Baghdad s124 replacement."""
    rep = live_media_manifest_preflight
    assert rep["metadata_valid"] is True and rep["manifest_4k_ready"] is True
    assert isinstance(rep["provider_counts"], dict)
    assert rep["provider_diversity_count"] >= 3
    assert {"wikimedia", "loc", "nasa"}.issubset(rep["provider_counts"].keys())
    assert sum(rep["provider_counts"].values()) == rep["total_assets"]
    assert isinstance(rep["resolution_buckets"], dict)
    assert sum(rep["resolution_buckets"].values()) == rep["total_assets"]
    assert rep["resolution_buckets"]["native_8k"] == rep["native_8k_count"]
    assert rep["native_8k_ratio"] >= media_selector.MIN_MANIFEST_NATIVE_8K_RATIO >= 0.60
    assert isinstance(rep["dominant_provider"], str) and rep["dominant_provider"]
    assert 0.0 < rep["dominant_provider_share"] <= 1.0
    assert rep["single_provider_dominance"] is (rep["dominant_provider_share"] > media_selector.SINGLE_PROVIDER_DOMINANCE_THRESHOLD)

    entries = repo_ast_cache.get_json(media_selector.MANIFEST_JSON)
    by_path = {r["path"]: r for r in entries}
    s124 = by_path["ch11_14/s124_end_bridge_science_story.jpg"]
    assert "Ayer_Keroh" not in s124["source_url"]
    assert s124["is_8k"] is True and s124["source_width"] >= 7680 and s124["source_height"] >= 4320
    assert "baghdad" in (s124["query"] + " " + s124["description"]).lower() or "بغداد" in (s124["description"] + " " + s124["attribution"])
    for bag_path in ("s04_dollar_central_bank_baghdad.jpg", "ch11_14/pexels_3778622.jpg"):
        rec = by_path[bag_path]
        assert "baghdad" in (rec["source_url"] + " " + rec["description"]).lower()


def test_keyless_8k_ranking_and_fullres_normalizers(monkeypatch):
    """Verify keyless native-8K provider-diversity ranking and full-size IIIF/master extraction in normalizers."""
    allowed = media_selector.load_allowed_domains()
    # 1. Keyless native-8K candidates from LoC & Wellcome compete fairly against Wikimedia within the same semantic band
    wm_base = {
        "source_domain": "upload.wikimedia.org", "license": "CC0", "attribution": "WM Test",
        "title": "Baghdad historic architecture courtyard", "description": "Baghdad historic architecture", "categories": "Baghdad", "is_4k": True,
    }
    monkeypatch.setattr(media_selector, "fetch_wikimedia_candidates", lambda *_a, **_kw: [
        {**wm_base, "url": "https://upload.wikimedia.org/wikipedia/commons/a/a1/Baghdad_arch_1.jpg", "width": 8000, "height": 4500, "is_8k": True},
        {**wm_base, "url": "https://upload.wikimedia.org/wikipedia/commons/a/a2/Baghdad_arch_2.jpg", "width": 7800, "height": 4388, "is_8k": True},
    ])
    monkeypatch.setattr(media_selector, "fetch_loc_candidates", lambda *_a, **_kw: [
        {
            "source_domain": "tile.loc.gov", "license": "Public Domain", "attribution": "LoC Test",
            "title": "Baghdad historic architecture", "description": "Baghdad architecture", "categories": "Baghdad",
            "url": "https://tile.loc.gov/image-services/iiif/service:pnp:matpc:10001/full/pct:100/0/default.jpg",
            "width": 8688, "height": 4887, "is_4k": True, "is_8k": True,
        }
    ])
    monkeypatch.setattr(media_selector, "fetch_wellcome_candidates", lambda *_a, **_kw: [
        {
            "source_domain": "iiif.wellcomecollection.org", "license": "CC-BY 4.0", "attribution": "Wellcome Test",
            "title": "Baghdad historic architecture", "description": "Baghdad architecture", "categories": "Baghdad",
            "url": "https://iiif.wellcomecollection.org/image/V0099999/full/max/0/default.jpg",
            "width": 8200, "height": 4612, "is_4k": True, "is_8k": True,
        }
    ])
    for fn_name in ("fetch_openverse_candidates", "fetch_nasa_candidates", "fetch_archive_org_candidates"):
        monkeypatch.setattr(media_selector, fn_name, lambda *_a, **_kw: [])
    ranked = media_selector.fetch_multidomain_4k_candidates("Baghdad historic architecture", allowed, min_width=7680, min_height=4320)
    top3_providers = {c["provider_family"] for c in ranked[:3]}
    assert {"loc", "wellcome", "wikimedia"} == top3_providers

    # 2. Expanded full-resolution extraction in _norm_openverse_item, _norm_loc_item, _norm_wellcome_item, _norm_archive_org_item
    monkeypatch.setattr(media_selector, "_probe_remote_image_dimensions", lambda *_a, **_kw: (8256, 5504))
    ov = media_selector._norm_openverse_item(
        {
            "url": "https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/Baghdad_Gate.jpg/1024px-Baghdad_Gate.jpg",
            "license": "by-sa", "width": 1024, "height": 683, "title": "Baghdad Gate", "creator": "Test",
        },
        allowed, 8, 7680, 4320, "Baghdad Gate",
    )
    assert ov is not None and "/thumb/" not in ov["url"] and ov["width"] == 8256

    monkeypatch.setattr(media_selector, "_fetch_api_json", lambda url, *_a, **_kw: (
        {"width": 8688, "height": 5792} if "info.json" in url else {
            "server": "ia800100.us.archive.org",
            "files": [
                {"name": "huge_master.tif", "source": "original", "size": str(media_selector.MAX_IMAGE_BYTES + 1024)},
                {"name": "highres_deriv.jpg", "source": "derivative", "size": "4500000", "width": "8000", "height": "5000"},
            ],
        }
    ))
    loc_cand = media_selector._norm_loc_item(
        {
            "title": "Civic Archive Hall", "rights": ["No known restrictions on publication."],
            "resources": [{"files": [[{"url": "https://tile.loc.gov/image-services/iiif/service:pnp:highsm:12345/info.json"}]]}],
        },
        allowed, 8, 7680, 4320, "Civic Archive Hall",
    )
    assert loc_cand is not None and loc_cand["url"].endswith("/full/pct:100/0/default.jpg") and loc_cand["width"] == 8688
    wc_cand = media_selector._norm_wellcome_item(
        {"source": {"title": "Historic Archive Building", "locations": [{"url": "https://iiif.wellcomecollection.org/image/V0054321", "license": {"label": "CC-BY 4.0"}}]}},
        allowed, 8, 7680, 4320, "Historic Archive Building",
    )
    assert wc_cand is not None and wc_cand["url"].endswith("/full/max/0/default.jpg") and wc_cand["width"] == 8688
    ia_cand = media_selector._norm_archive_org_item(
        {"identifier": "iraq-archive-8k", "title": "Iraq Archive", "licenseurl": "https://creativecommons.org/publicdomain/zero/1.0/"},
        allowed, 8, 7680, 4320, "Iraq Archive",
    )
    assert ia_cand is not None and ia_cand["url"].endswith("/highres_deriv.jpg") and ia_cand["width"] == 8000


def test_post_scrim_luminance_floor_monotonicity_and_pil_parity(monkeypatch, pil_image):
    """Verify grade_image and finish_plate_image enforce >15 outer-margin luma floor, <=84 ceiling, monotonicity, WCAG/APCA, and NumPy/PIL parity."""
    from components import plates
    from components.tokens import APCA_LC_FLUENT_BODY, C, apca_contrast, contrast_ratio, rgb_to_hex

    def _luma(rgb):
        return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]

    # 1. Crushed dark night plate stays > 15 outer-margin luma after heavy darkening + scrims, and <= BG_PLATE_TONEMAP_CEIL
    dark_night = pil_image.new("RGB", (160, 90), (14, 16, 22))
    graded_np = plates.grade_image(dark_night, darken=0.26, tint=0.32, sat=1.1, con=1.08)
    finished_np = plates.finish_plate_image(graded_np, scrims=(("top", 0.94, 0.40), ("bottom", 0.90, 0.45)), vignette_strength=0.55)
    luma_np = plates._measure_outer_margin_luma(finished_np)
    assert 15.0 < luma_np <= plates.BG_PLATE_TONEMAP_CEIL
    margin_hex = rgb_to_hex(finished_np.getpixel((4, 4)))
    assert contrast_ratio("#FFFFFF", margin_hex) >= 7.0
    assert abs(apca_contrast("#FFFFFF", margin_hex)) >= APCA_LC_FLUENT_BODY
    assert contrast_ratio(C.CREAM, margin_hex) >= 7.0

    # 2. Pure-black synthetic mask is NEVER lifted
    black_mask = pil_image.new("RGB", (64, 36), (0, 0, 0))
    assert plates.grade_image(black_mask, darken=0.30, tint=0.0, sat=1.0, con=1.0).getpixel((8, 8)) == (0, 0, 0)
    assert plates.finish_plate_image(black_mask, scrims=(("bottom", 0.8, 0.4),), vignette_strength=0.5).getpixel((8, 8)) == (0, 0, 0)

    # 3. Bright daytime plate monotonicity across darken=0.85 stays intact
    darkens = [0.50, 0.70, 0.80, 0.84, 0.849, 0.85, 0.851, 0.86, 0.92, 0.96]
    bright = pil_image.new("RGB", (16, 16), (220, 220, 220))
    lumas = [_luma(plates.grade_image(bright, darken=d, tint=0.0, sat=1.0, con=1.0).getpixel((8, 8))) for d in darkens]
    for i in range(1, len(lumas)):
        assert lumas[i] >= lumas[i - 1] - 1.0
    assert abs(lumas[darkens.index(0.851)] - lumas[darkens.index(0.849)]) < 8.0

    # 4. Pure-PIL fallback path matches NumPy path within ±1.5 sRGB levels
    monkeypatch.setattr(plates, "np", None)
    graded_pil = plates.grade_image(dark_night, darken=0.26, tint=0.32, sat=1.1, con=1.08)
    finished_pil = plates.finish_plate_image(graded_pil, scrims=(("top", 0.94, 0.40), ("bottom", 0.90, 0.45)), vignette_strength=0.55)
    luma_pil = plates._measure_outer_margin_luma(finished_pil)
    assert 15.0 < luma_pil <= plates.BG_PLATE_TONEMAP_CEIL
    assert abs(luma_pil - luma_np) <= 1.5


def test_atomic_copy_file_and_tts_checkpoint_preserve_0644(tmp_path):
    """Verify atomic_copy_file and _save_gemini_tts_checkpoint_atomic emit 0644 files."""
    import os
    import stat

    from pipeline import audio_master
    from pipeline.common import atomic_copy_file

    src = tmp_path / "secret.bin"
    src.write_bytes(b"payload-bytes")
    if os.name != "nt":
        os.chmod(src, 0o600)

    dst = atomic_copy_file(src, tmp_path / "copied.bin")
    assert dst.read_bytes() == b"payload-bytes"
    if os.name != "nt":
        assert stat.S_IMODE(dst.stat().st_mode) == 0o644

    ckpt = audio_master._save_gemini_tts_checkpoint_atomic(tmp_path / "ckpt", "deadbeef1234", b"\x01\x02\x03\x04")
    assert ckpt == tmp_path / "ckpt" / "chunk_deadbeef1234.pcm"
    assert ckpt.read_bytes() == b"\x01\x02\x03\x04"
    if os.name != "nt":
        assert stat.S_IMODE(ckpt.stat().st_mode) == 0o644


@pytest.mark.requires_pil
def test_schema_v8_pixel_subject_verification_and_clip_ocr_latin_enforcement(monkeypatch, pil_image):
    """Schema v8 verifies image pixels against subject metadata and enforces clip-mode Latin OCR screening."""
    green_img = pil_image.new("RGB", (120, 80), (20, 190, 30))
    px = green_img.load()
    for x in range(0, 120, 2):
        for y in range(0, 80, 2):
            px[x, y] = (10, 120, 20)
    pv_bad = media_selector._verify_image_pixel_subject(
        green_img, query="iraq dinar currency banknotes", description="Banknotes", context_ar="الدينار العراقي"
    )
    assert pv_bad["verified"] is False and pv_bad["mismatch_reason"] == "unexpected_green_dominant_subject"
    assert pv_bad["pixel_subject_summary"].startswith("pixel_v8:")
    clean_verdict = {"passed": True, "score": 1.0, "ocr_used": True, "flags": [], "metrics": {"text_density": 0.01}}
    low_score = media_selector._compute_vision_semantic_score(0.95, verdict=clean_verdict, pixel_verification=pv_bad)
    assert low_score < media_selector.MIN_VISION_SEMANTIC_SCORE
    pv_ok = media_selector._verify_image_pixel_subject(
        green_img, query="green circuit board pcb processor", description="PCB board", context_ar="لوحة إلكترونية"
    )
    assert pv_ok["verified"] is True
    ok_score = media_selector._compute_vision_semantic_score(0.95, verdict=clean_verdict, pixel_verification=pv_ok)
    assert ok_score >= media_selector.MIN_VISION_SEMANTIC_SCORE
    monkeypatch.setattr(media_selector, "_ocr_extract_text", lambda *_a, **_kw: (True, "MÜNCHEN HAUPTBAHNHOF SIEMENS"))
    res_bad = media_selector.screen_image_for_watermarks_and_logos(
        green_img, clip_mode=True, approved_terms={"GTMI", "IQD"}
    )
    assert res_bad["passed"] is False and any(f.startswith("ocr_foreign_latin:") for f in res_bad["flags"])
    monkeypatch.setattr(media_selector, "_ocr_extract_text", lambda *_a, **_kw: (True, "وزارة الاقتصاد الرقمي GTMI 2025"))
    res_ok = media_selector.screen_image_for_watermarks_and_logos(
        green_img, clip_mode=True, approved_terms={"GTMI", "IQD"}
    )
    assert not any(f.startswith("ocr_foreign_latin:") for f in res_ok["flags"])


def test_hydrate_single_entry_pre_hash_staging_and_upgrade_8k_unique_temp(tmp_path: Path, monkeypatch):
    """_hydrate_single_entry stages to unique temp before SHA-256 and _upgrade_single_entry_to_8k avoids PID-only paths."""
    import hashlib
    import os
    import stat

    rdir = tmp_path / "real"
    rdir.mkdir()
    good_bytes = b"\xff\xd8\xff\xe0" + b"clean-plate-bytes" + b"\xff\xd9"
    good_sha = hashlib.sha256(good_bytes).hexdigest()
    rec = {
        "path": "ch01/plate.jpg",
        "source_type": "remote",
        "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/ab/Clean.jpg",
        "content_sha256": good_sha,
    }
    seen_targets: list[Path] = []

    def _fake_dl(_url, dst_p, *_a, **_kw):
        seen_targets.append(Path(dst_p))
        Path(dst_p).write_bytes(b"\xff\xd8\xff\xe0tampered\xff\xd9")
        os.chmod(dst_p, 0o600)
        return 7680, 4320

    monkeypatch.setattr(media_selector, "download_verified_image", _fake_dl)
    _, status, _ = media_selector._hydrate_single_entry(rec, rdir=rdir, allowed_domains={"upload.wikimedia.org"}, timeout=5)
    dest = rdir / "ch01" / "plate.jpg"
    assert status == "sha256_mismatch" and not dest.exists()
    assert seen_targets and seen_targets[0] != dest and not seen_targets[0].exists()

    outside = tmp_path / "outside.jpg"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.symlink_to(outside)
    _, status_sym, _ = media_selector._hydrate_single_entry(rec, rdir=rdir, allowed_domains={"upload.wikimedia.org"}, timeout=5)
    assert status_sym == "containment_violation" and not outside.exists()
    dest.unlink()
    monkeypatch.setattr(
        media_selector,
        "download_verified_image",
        lambda _u, d, *_a, **_kw: (Path(d).write_bytes(good_bytes), os.chmod(d, 0o600), (7680, 4320))[2],
    )
    _, status_ok, _ = media_selector._hydrate_single_entry(rec, rdir=rdir, allowed_domains={"upload.wikimedia.org"}, timeout=5)
    assert status_ok == "hydrated" and not dest.is_symlink() and dest.read_bytes() == good_bytes
    if os.name != "nt":
        assert stat.S_IMODE(dest.stat().st_mode) == 0o644

    up_targets: list[Path] = []
    monkeypatch.setattr(
        media_selector,
        "resolve_aesthetic_background",
        lambda _rel, d, **_kw: (up_targets.append(Path(d)), {"source_type": "remote", "source_width": 1920, "source_height": 1080})[1],
    )
    res_rec, _, err = media_selector._upgrade_single_entry_to_8k(
        rec, rdir=rdir, allowed_domains={"upload.wikimedia.org"}, used_urls=set(), timeout=5, check_aesthetic_harmony=False
    )
    assert res_rec is None and err and up_targets
    assert up_targets[0].name != f".plate.upgrade8k.{os.getpid()}.jpg" and not up_targets[0].exists()


def test_media_screening_3dec_ocr_summary_and_no_query_token_subtraction(tmp_path: Path):
    """Exact 3-decimal text_density, non-subtracted foreign guards, and expanded denylist theme validation fail closed."""
    assert media_selector._MEASURED_OCR_SUMMARY_RE.fullmatch("clean (0 flags, text_density=0.000)")
    assert not media_selector._MEASURED_OCR_SUMMARY_RE.fullmatch("clean (0 flags, text_density=0.00)")
    bad_rec = make_manifest_entry(ocr_summary="clean (0 flags, text_density=0.00)")
    assert any("text_density" in issue for issue in media_selector._audit_record_provenance_parity(bad_rec, "t.jpg", require_measured_ocr=True))

    stuffed = make_manifest_entry(
        query="moscow ministry clock tower",
        context_ar="وزارة الاقتصاد الرقمي في بغداد",
        source_url="https://upload.wikimedia.org/wikipedia/commons/b/b2/Moscow_Ministry_Building.jpg",
        attribution="Baghdad Ministry of Finance in Moscow",
        description="Baghdad parliamentary ministry facade",
    )
    v_coh: list[str] = []
    media_selector._validate_manifest_entry_subject_and_geo_coherence(stuffed, "stuffed.jpg", v_coh)
    assert any("moscow" in v.lower() for v in v_coh), v_coh

    for term in ("plaque", "commemorative plaque", "inscription", "uhrenturm", "clock tower", "stained glass", "village", "forum entwicklung", "david rumsey"):
        assert term in media_selector.EDITORIAL_DENYLIST_SUBSTRINGS

    ep_dir = tmp_path / "videos" / "demo"
    ep_dir.mkdir(parents=True)
    (ep_dir / "media_themes.json").write_text(json.dumps({"s01": {"query": "historic commemorative plaque building", "context_ar": "بغداد"}}), encoding="utf-8")
    t_res = media_selector.audit_manifest_themes_parity([{"path": "ch01/s01.jpg", "query": "historic commemorative plaque building", "context_ar": "بغداد"}], root=tmp_path, episode="demo")
    assert any("denylisted query terms" in v for v in t_res["violations"]), t_res["violations"]


def test_get_tesseract_langs_fails_closed_on_missing_packs(monkeypatch):
    """_get_tesseract_langs raises RuntimeError by default when tesseract or required multi-script traineddata is missing."""
    import shutil
    import subprocess

    monkeypatch.setattr(media_selector, "_TESSERACT_LANGS_CACHE", None)
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    with pytest.raises(RuntimeError, match="tesseract"):
        media_selector._get_tesseract_langs()
    assert media_selector._get_tesseract_langs(strict=False) == "eng"

    monkeypatch.setattr(media_selector, "_TESSERACT_LANGS_CACHE", None)
    monkeypatch.setattr(shutil, "which", lambda _name: "/usr/bin/tesseract")
    monkeypatch.setattr(media_selector, "run_subprocess", lambda *_a, **_kw: subprocess.CompletedProcess([], 0, stdout="List of available languages:\neng\nrus\n", stderr=""))
    with pytest.raises(RuntimeError, match="jpn"):
        media_selector._get_tesseract_langs()
    assert media_selector._get_tesseract_langs(strict=False) == "eng+rus"

    monkeypatch.setattr(media_selector, "_TESSERACT_LANGS_CACHE", None)
    all_langs = "\n".join(media_selector.REQUIRED_TESSERACT_LANGS)
    monkeypatch.setattr(media_selector, "run_subprocess", lambda *_a, **_kw: subprocess.CompletedProcess([], 0, stdout=f"List:\n{all_langs}\n", stderr=""))
    assert media_selector._get_tesseract_langs() == "+".join(media_selector.REQUIRED_TESSERACT_LANGS)


@pytest.mark.requires_pil
def test_download_verified_image_preserves_raw_bytes_and_sha256_when_uncropped(tmp_path, monkeypatch, pil_image):
    """Uncropped downloads with matching format and normal orientation must preserve exact bytes & SHA-256."""
    import hashlib
    import io

    buf = io.BytesIO()
    pil_image.new("RGB", (64, 48), (24, 48, 96)).save(buf, format="JPEG", quality=85)
    raw_bytes = buf.getvalue()
    expected_sha = hashlib.sha256(raw_bytes).hexdigest()

    class _FakeResp:
        content = raw_bytes
        _bounded_content = raw_bytes
        def raise_for_status(self):
            return None

    monkeypatch.setattr(media_selector, "require_online", lambda *_a, **_kw: None)
    monkeypatch.setattr(media_selector, "_safe_http_get", lambda *_a, **_kw: _FakeResp())
    dest = tmp_path / "plate.jpg"
    w, h = media_selector.download_verified_image(
        "https://upload.wikimedia.org/wikipedia/commons/test.jpg",
        dest,
        allowed_domains={"upload.wikimedia.org"},
        screen=False,
        min_width=32,
        min_height=32,
        min_aspect=1.0,
        resolve_dns=False,
    )
    assert (w, h) == (64, 48)
    assert dest.read_bytes() == raw_bytes
    assert hashlib.sha256(dest.read_bytes()).hexdigest() == expected_sha


def test_clip_mode_ocr_strips_arabic_ui_bleed_but_fails_closed_on_real_foreign_text():
    """clip_mode must strip Arabic/UI geometric bleed while failing closed on real foreign-script text."""
    # Arabic UI bleed tokens (Katakana bars, vertical grid strokes, isolated Hebrew bleed, RTL-marked Latin)
    bleed_sample = (
        "24 デー 一 一 一\n"
        "وحدة العد 75 LLLLI LILIII\n"
        "تجميع التشكيلات daa」\u200f واحدة\n"
        "الذكاء الأمن ٠ רחב\n"
    )
    cleaned = media_selector._strip_clip_arabic_ocr_bleed(bleed_sample)
    assert media_selector.scan_ocr_foreign_text(cleaned) == []

    # Real foreign scripts MUST remain flagged after bleed stripping
    for real_sample, expected_prefix in (
        ("Getty Images watermark", "ocr_watermark:"),
        ("BREAKING NEWS LIVE", "ocr_foreign_latin:"),
        ("東京新聞 ニュース", "ocr_foreign_cjk:"),
        ("שלום עולם", "ocr_foreign_hebrew:"),
        ("Новости дня", "ocr_foreign_cyrillic:"),
    ):
        real_cleaned = media_selector._strip_clip_arabic_ocr_bleed(real_sample)
        flags = media_selector.scan_ocr_foreign_text(real_cleaned)
        assert any(f.startswith(expected_prefix) for f in flags), (real_sample, flags)


def test_editorial_query_lock_blocks_filename_copied_queries_and_geo_brand_bypass():
    """Filename-copied queries must never bypass relevance, foreign-geo, or corporate-brand checks."""
    # 1. PR #615-style celebrity filename copied into query (Tony Tornado / Silvio Santos)
    cand_celeb = {
        "url": "https://upload.wikimedia.org/wikipedia/commons/a/ab/Tony_Tornado_e_S%C3%ADlvio_Santos_restored.jpg",
        "source_domain": "upload.wikimedia.org",
        "title": "Tony Tornado e Silvio Santos restored.jpg",
        "description": "Tony Tornado e Silvio Santos television show in Brazil",
        "categories": "People of Brazil, Television in Brazil",
        "license": "CC BY-SA 4.0",
        "width": 8192,
        "height": 5464,
    }
    ev_celeb = media_selector.score_candidate_relevance(
        "tony tornado silvio santos restored",
        cand_celeb,
        context_ar="تأسيس شركة وطنية للتحول الرقمي في العراق",
        subject_tag="baghdad_corporate",
    )
    assert ev_celeb["accepted"] is False
    assert "filename_copied_query" in ev_celeb["rejection_reasons"]

    # 2. Foreign city/landmark token copied into query MUST NOT subtract from FOREIGN_CITY_LANDMARK_TOKENS
    cand_moscow = {
        "url": "https://upload.wikimedia.org/wikipedia/commons/b/b1/Moscow_Kremlin_night.jpg",
        "source_domain": "upload.wikimedia.org",
        "title": "Moscow Kremlin night.jpg",
        "description": "Moscow Kremlin skyline in Russia",
        "categories": "Buildings in Moscow, Russia",
        "license": "CC BY-SA 4.0",
        "width": 8192,
        "height": 5464,
    }
    ev_moscow = media_selector.score_candidate_relevance(
        "moscow kremlin night architecture",
        cand_moscow,
        context_ar="بغداد — وزارة الاقتصاد الرقمي",
        subject_tag="baghdad_skyline",
    )
    assert ev_moscow["accepted"] is False
    assert "geographic_mismatch" in ev_moscow["rejection_reasons"]

    # 3. Corporate brand token copied into query MUST NOT subtract from CORPORATE_BRAND_TOKENS
    cand_brand = {
        "url": "https://upload.wikimedia.org/wikipedia/commons/c/c1/Microsoft_Office_Headquarters.jpg",
        "source_domain": "upload.wikimedia.org",
        "title": "Microsoft Office Headquarters.jpg",
        "description": "Microsoft corporate campus building",
        "categories": "Microsoft buildings",
        "license": "CC BY-SA 4.0",
        "width": 8192,
        "height": 5464,
    }
    ev_brand = media_selector.score_candidate_relevance(
        "microsoft corporate building",
        cand_brand,
        context_ar="مبنى حكومي رقمي في العراق",
        subject_tag="gov_building",
    )
    assert ev_brand["accepted"] is False
    assert any(
        r in ("corporate_brand_mismatch", "semantic_domain_mismatch", "filename_copied_query")
        for r in ev_brand["rejection_reasons"]
    ), ev_brand["rejection_reasons"]

    # 4. audit_manifest_query_stuffing flags filename-copied manifest entries
    stuffed_entry = {
        "path": "ch08_10/s56_the_company.jpg",
        "query": "tony tornado silvio santos restored",
        "context_ar": "شركة حكومية رقمية في بغداد",
        "subject_tag": "baghdad_corporate",
        "source_url": cand_celeb["url"],
        "attribution": "Tony Tornado e Silvio Santos / Wikimedia Commons",
        "description": cand_celeb["description"],
        "categories": cand_celeb["categories"],
        "source_width": 8192,
        "source_height": 5464,
        "license": "CC BY-SA 4.0",
    }
    stuffing_issues: list[str] = []
    media_selector.audit_manifest_query_stuffing([stuffed_entry], stuffing_issues)
    assert any("filename" in msg.lower() for msg in stuffing_issues), stuffing_issues


def test_scan_ocr_foreign_text_rejects_forbidden_persian_letters_and_signage():
    """scan_ocr_foreign_text must reject forbidden Persian/non-standard letters (پ چ گ ژ ڤ) and foreign signage."""
    for ch in ("پ", "چ", "گ", "ژ", "ڤ"):
        flags = media_selector.scan_ocr_foreign_text(f"نیروگاه {ch}ائم منتظر")
        assert any(f.startswith("ocr_forbidden_arabic_letter:") for f in flags), (ch, flags)
        assert any(f.startswith("ocr_foreign_persian:") for f in flags), (ch, flags)

    # Foreign Cyrillic and Latin institutional signage
    cyr_flags = media_selector.scan_ocr_foreign_text("Управление Свердловской железной дороги")
    assert any(f.startswith("ocr_foreign_cyrillic:") for f in cyr_flags), cyr_flags
    lat_flags = media_selector.scan_ocr_foreign_text("GATEWAY TO THE FUTURE PURDUE UNIVERSITY")
    assert any(f.startswith("ocr_foreign_latin:") for f in lat_flags), lat_flags


def test_resolve_cached_asset_discards_stale_sha256_file(tmp_path):
    """_resolve_cached_asset must discard stale on-disk files on content_sha256 mismatch and return None."""
    import hashlib
    dest = tmp_path / "oilfield.jpg"
    dest.write_bytes(b"stale-male-model-bytes")
    expected_sha = hashlib.sha256(b"authentic-oilfield-bytes").hexdigest()
    manifest_map = {
        "ch05_07/oilfield.jpg": {
            "path": "ch05_07/oilfield.jpg",
            "source_url": "https://tile.loc.gov/image-services/iiif/service:pnp:highsm:34100:34100/full/pct:100/0/default.jpg",
            "source_domain": "tile.loc.gov",
            "source_type": "real_photo",
            "source_category": "loc",
            "license": "Public Domain",
            "content_sha256": expected_sha,
            "source_width": 8688,
            "source_height": 5792,
            "screening_passed": True,
        }
    }
    fallback_errors: list[dict[str, str]] = []
    res = media_selector._resolve_cached_asset(
        "ch05_07/oilfield.jpg",
        dest,
        query="oil pumpjack field industrial sunset",
        ar_desc="حقل نفط عراقي",
        is_transparent=False,
        manifest_index=manifest_map,
        fallback_errors=fallback_errors,
    )
    assert res is None
    assert not dest.exists(), "Stale mismatched cached file must be deleted from disk"
    assert any(e.get("stage") == "cached_sha256_mismatch" for e in fallback_errors), fallback_errors


def test_provider_health_report_and_unified_real_photo_metadata(monkeypatch):
    """Provider health must list all 10 families with skipped_missing_credentials; metadata must unify real_photo."""
    for env_k in ("PIXABAY_API_KEY", "PEXELS_API_KEY", "UNSPLASH_ACCESS_KEY", "SMITHSONIAN_API_KEY"):
        monkeypatch.delenv(env_k, raising=False)
    report = media_selector.get_provider_health_report()
    providers = report["providers"]
    assert len(providers) >= 10
    for cred_prov in ("pixabay", "pexels", "unsplash", "smithsonian"):
        assert cred_prov in providers
        assert providers[cred_prov]["status"] == "skipped_missing_credentials"
        assert providers[cred_prov]["missing_env_vars"]
    for keyless in ("wikimedia", "loc", "nasa", "openverse", "wellcome", "archive_org"):
        assert keyless in providers
        assert providers[keyless]["status"] == "active"

    # normalize_manifest_entry must unify source_type="remote" -> "real_photo" and canonical source_category
    drifted = {
        "path": "ch02_04/sample.jpg",
        "source_type": "remote",
        "source_category": "remote",
        "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/ab/Sample.jpg",
        "source_domain": "upload.wikimedia.org",
    }
    norm = media_selector.normalize_manifest_entry(drifted)
    assert norm["source_type"] == "real_photo"
    assert norm["source_category"] == "wikimedia"


def test_series_stem_normalization_and_photographer_cluster_cap():
    """normalize_wikimedia_series_stem handles Roman numerals/directions/short stems; photographer cap enforces <=2."""
    s1 = media_selector.normalize_wikimedia_series_stem(
        "https://upload.wikimedia.org/wikipedia/commons/a/a1/Atrium_I.jpg"
    )
    s2 = media_selector.normalize_wikimedia_series_stem(
        "https://upload.wikimedia.org/wikipedia/commons/a/a2/Atrium_II.jpg"
    )
    s3 = media_selector.normalize_wikimedia_series_stem(
        "https://upload.wikimedia.org/wikipedia/commons/a/a3/Facade%2C_%28N%29_Xiangyangdong_Railway_Station.jpg"
    )
    s4 = media_selector.normalize_wikimedia_series_stem(
        "https://upload.wikimedia.org/wikipedia/commons/a/a4/Facade%2C_%28S%29_Xiangyangdong_Railway_Station.jpg"
    )
    assert s1 == s2 == "atrium"
    assert s3 == s4 and "xiangyangdong" in s3

    # Photographer cluster cap (max_series_reuse=2) must flag 3 distinct-stem entries from the same photographer
    names = ("Alpha_Courtyard", "Beta_Archive", "Gamma_Colonnade")
    entries = [
        {
            "path": f"ch02_04/p{i}.jpg",
            "source_url": f"https://upload.wikimedia.org/wikipedia/commons/a/a{i}/{nm}.jpg",
            "attribution": "Jane Photographer / Wikimedia Commons",
            "context_ar": "بغداد",
        }
        for i, nm in enumerate(names, start=1)
    ]
    violations = media_selector._audit_manifest_series_reuse_entries(entries, max_series_reuse=2)
    assert any("photographer" in v.lower() for v in violations), violations


def test_screen_image_for_watermarks_and_logos_fails_closed_without_numpy(monkeypatch):
    """screen_image_for_watermarks_and_logos must fail closed (passed=False, score=0.0, numpy_unavailable) when np is None."""
    monkeypatch.setattr(media_selector, "np", None)
    stub = object()
    monkeypatch.setattr(media_selector, "_prepare_working_rgb_image", lambda img, _mw: (img, 64, 36))
    res = media_selector.screen_image_for_watermarks_and_logos(stub)
    assert res["passed"] is False
    assert res["score"] == 0.0
    assert "numpy_unavailable" in res["flags"]


def test_package_delivery_clip_ocr_fails_closed_by_default_on_ocr_unavailable(monkeypatch, tmp_path):
    """package_delivery.main must exit non-zero on OCR_UNAVAILABLE by default unless --no-check-clip-ocr is passed."""
    from pipeline import package_delivery

    clips_dir = tmp_path / "clips"
    clips_dir.mkdir()
    (clips_dir / "ch01_S01.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    sample_file = tmp_path / "notes.txt"
    sample_file.write_text("deliverable notes", encoding="utf-8")
    out_dir = tmp_path / "dist"
    # Default invocation (no --strict-clip-ocr, no --no-check-clip-ocr) MUST fail closed when OCR is unavailable!
    monkeypatch.setattr(
        media_selector,
        "screen_image_for_watermarks_and_logos",
        lambda *_a, **_kw: {"passed": False, "score": 0.0, "flags": ["ocr_unavailable"], "ocr_used": False},
    )
    with pytest.raises(SystemExit) as exc_info:
        package_delivery.main(["--files", str(sample_file), "--allow-missing-masters", "--clips-dir", str(clips_dir), "--out", str(out_dir)])
    assert exc_info.value.code != 0

    # Explicit opt-out (--no-check-clip-ocr) must NOT fail on OCR_UNAVAILABLE
    assert package_delivery.main(["--files", str(sample_file), "--allow-missing-masters", "--clips-dir", str(clips_dir), "--out", str(out_dir), "--no-check-clip-ocr"]) is None











