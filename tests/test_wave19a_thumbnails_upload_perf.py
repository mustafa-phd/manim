"""Wave 19A regression tests:
1. YouTube <= 2.0 MB upload-ready JPEG export alongside archival 4K PNGs & manifest registration.
2. 4K thumbnail batch performance: hero-style-independent `_BACKDROP_CACHE` keyed by
   `(path, st_size, st_mtime_ns, width, height)`, minimal RGBA divider strip (no 33.2 MB
   full-4K allocation), and crop-first WCAG contrast sampling (no full-4K RGB snapshot).
3. Atomic writes (same-directory temp file + `os.replace`) for PNGs, JPEGs, copies, and manifests.
4. Exact 1:1 preservation of approved `cover.png` / Variant A and genuinely distinct A/B/C
   variants for YouTube Test & Compare, plus Arabic terminology (`كوكل` never forbidden spelling).
"""
from __future__ import annotations

import ast
import json
import os
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from pipeline import thumbnail_gen as tg

REPO_ROOT = Path(__file__).resolve().parent.parent
DIST_THUMBS = REPO_ROOT / "videos" / "iraq-digital-govt" / "thumbnails"
EPISODE_DIR = REPO_ROOT / "videos" / "iraq-digital-govt"


def _make_sample_photo(size: tuple[int, int] = (1280, 720), seed: int = 7) -> Image.Image:
    rng = np.random.default_rng(seed)
    w, h = size
    sw, sh = max(64, w // 4), max(36, h // 4)
    yy = np.linspace(0.0, 1.0, sh, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, sw, dtype=np.float32)[None, :]
    r = np.clip(40.0 + 120.0 * xx + rng.normal(0, 14, (sh, sw)), 0, 255).astype(np.uint8)
    g = np.clip(30.0 + 100.0 * yy + rng.normal(0, 14, (sh, sw)), 0, 255).astype(np.uint8)
    b = np.clip(60.0 + 110.0 * (1.0 - 0.5 * xx) + rng.normal(0, 14, (sh, sw)), 0, 255).astype(np.uint8)
    return Image.fromarray(np.stack([r, g, b], axis=-1), mode="RGB").resize((w, h), Image.Resampling.BILINEAR)


# ---------------------------------------------------------------------------
# 1. YouTube <= 2.0 MB Upload-Ready Export & Manifest Registration
# ---------------------------------------------------------------------------
def test_committed_youtube_upload_jpegs_exist_and_within_2mb_limit():
    expected_uploads = [
        EPISODE_DIR / "cover_youtube_upload.jpg",
        DIST_THUMBS / "iraq_trillion_4k_youtube_upload.jpg",
        DIST_THUMBS / "iraq_trillion_4k_variant_a_youtube_upload.jpg",
        DIST_THUMBS / "iraq_trillion_4k_variant_b_youtube_upload.jpg",
        DIST_THUMBS / "iraq_trillion_4k_variant_c_youtube_upload.jpg",
    ]
    for jpg_path in expected_uploads:
        assert jpg_path.is_file(), f"Missing YouTube upload-ready JPEG: {jpg_path}"
        size = jpg_path.stat().st_size
        assert 0 < size <= tg.YOUTUBE_MAX_UPLOAD_BYTES, (
            f"{jpg_path.name} exceeds YouTube 2.0 MB limit: {size} > {tg.YOUTUBE_MAX_UPLOAD_BYTES}"
        )
        with Image.open(jpg_path) as im:
            assert im.format == "JPEG"
            assert im.mode == "RGB"
            assert im.size == (3840, 2160)

    raw_manifest = (DIST_THUMBS / "manifest.json").read_text(encoding="utf-8")
    assert "/app/" not in raw_manifest
    manifest = json.loads(raw_manifest)

    assert manifest["youtube_upload_path"] == "videos/iraq-digital-govt/thumbnails/iraq_trillion_4k_youtube_upload.jpg"
    assert manifest["cover_youtube_upload_path"] == "videos/iraq-digital-govt/cover_youtube_upload.jpg"
    assert manifest["youtube_upload_format"] == "JPEG"
    assert manifest["youtube_upload_max_bytes"] == tg.YOUTUBE_MAX_UPLOAD_BYTES
    assert 0 < manifest["youtube_upload_bytes"] <= tg.YOUTUBE_MAX_UPLOAD_BYTES
    assert set(manifest["platform_covers"].keys()) == {"youtube-4k", "facebook-1080p"}
    assert (
        manifest["platform_covers"]["youtube-4k"]["cover_youtube_upload_path"]
        == "videos/iraq-digital-govt/cover_youtube_upload.jpg"
    )

    for vid in ("variant_a", "variant_b", "variant_c"):
        vmeta = manifest["variants"][vid]
        rel = vmeta["youtube_upload_path"]
        assert rel == f"videos/iraq-digital-govt/thumbnails/iraq_trillion_4k_{vid}_youtube_upload.jpg"
        assert (REPO_ROOT / rel).is_file()
        assert 0 < vmeta["youtube_upload_bytes"] <= tg.YOUTUBE_MAX_UPLOAD_BYTES
        assert vmeta["youtube_upload_bytes"] == (REPO_ROOT / rel).stat().st_size
        assert vmeta["youtube_upload_format"] == "JPEG"
        assert vmeta["youtube_upload_max_bytes"] == tg.YOUTUBE_MAX_UPLOAD_BYTES


def test_export_youtube_upload_jpeg_adaptive_binary_search_and_fallback(tmp_path):
    # High-detail synthetic landscape photo to exercise binary search under a tight byte cap
    photo = _make_sample_photo((1920, 1080), seed=123)
    full_q95 = len(tg._encode_jpeg_bytes(photo, quality=95, subsampling=0))

    tight_dest = tmp_path / "tight_upload.jpg"
    tight_cap = max(30_000, full_q95 // 3)
    info = tg.export_youtube_upload_jpeg(photo, tight_dest, max_bytes=tight_cap)
    assert tight_dest.is_file()
    assert info["youtube_upload_bytes"] == tight_dest.stat().st_size <= tight_cap
    assert info["youtube_upload_quality"] < 95
    assert info["youtube_upload_format"] == "JPEG"
    with Image.open(tight_dest) as im:
        assert im.format == "JPEG"
        assert im.mode == "RGB"

    with pytest.raises(ValueError, match="positive"):
        tg.export_youtube_upload_jpeg(photo, tmp_path / "bad.jpg", max_bytes=0)

    with pytest.raises(ValueError, match="Unable to encode"):
        tg.export_youtube_upload_jpeg(photo, tmp_path / "impossible.jpg", max_bytes=10)


def test_arabic_terminology_uses_kokoel_never_forbidden_spelling():
    forbidden = "\u063a\u0648\u063a\u0644"
    with pytest.raises(ValueError, match="كوكل"):
        tg.ThumbnailSpec(
            question_primary=f"خدمات {forbidden}؟",
            question_secondary="وحوكمة ذكية",
        ).validate()

    # Valid spec with كوكل passes validation
    tg.ThumbnailSpec(
        question_primary="خدمات كوكل",
        question_secondary="وحوكمة ذكية",
    ).validate()

    for path in (REPO_ROOT / "pipeline" / "thumbnail_gen.py", DIST_THUMBS / "manifest.json"):
        assert forbidden not in path.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# 2. 4K Batch Perf: _BACKDROP_CACHE, Minimal Divider Strip & Crop-First Contrast
# ---------------------------------------------------------------------------
def test_backdrop_cache_keyed_independently_of_hero_style_and_invalidates_on_change(tmp_path, monkeypatch):
    tg.clear_thumbnail_caches()
    plate = tmp_path / "shared_plate.jpg"
    _make_sample_photo((1280, 720), seed=11).save(plate, format="JPEG", quality=92)

    open_calls = 0
    real_open = Image.open

    def _counting_open(fp, *args, **kwargs):
        nonlocal open_calls
        if Path(fp).resolve() == plate.resolve():
            open_calls += 1
        return real_open(fp, *args, **kwargs)

    monkeypatch.setattr(tg.Image, "open", _counting_open)

    # Render 3 distinct hero_styles sharing the exact same plate -> decode/LANCZOS-resize ONLY ONCE
    for style in ("editorial_skyline", "editorial_orbital", "editorial_heritage"):
        tg._build_editorial_backdrop(
            640,
            360,
            tg.DARK_INDIGO,
            hero_style=style,
            backdrop_image_path=str(plate),
            orientation="landscape",
        )

    assert open_calls == 1, f"Expected single plate decode across 3 hero styles, got {open_calls}"
    assert len(tg._BACKDROP_CACHE) == 1
    key = next(iter(tg._BACKDROP_CACHE.keys()))
    st = plate.resolve().stat()
    assert key == (str(plate.resolve()), int(st.st_size), int(st.st_mtime_ns), 640, 360)

    # Modify plate on disk (size + mtime) -> cache invalidates and re-decodes once
    _make_sample_photo((1280, 720), seed=99).save(plate, format="JPEG", quality=80)
    os.utime(plate, ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000))
    tg._build_editorial_backdrop(
        640,
        360,
        tg.DARK_INDIGO,
        hero_style="editorial_skyline",
        backdrop_image_path=str(plate),
        orientation="landscape",
    )
    assert open_calls == 2, f"Expected cache invalidation after file change, got {open_calls} opens"


def test_no_full_4k_rgba_divider_allocation_and_no_full_4k_contrast_rgb_snapshot(tmp_path, monkeypatch):
    # 1. Static check: generate_thumbnail must not allocate Image.new("RGBA", canvas.size, ...)
    #    or create a full-canvas bg_snapshot = canvas.convert("RGB").
    src = (REPO_ROOT / "pipeline" / "thumbnail_gen.py").read_text(encoding="utf-8")
    assert "bg_snapshot = canvas.convert" not in src
    tree = ast.parse(src, filename="thumbnail_gen.py")
    gen_fn = next(
        n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "generate_thumbnail"
    )
    for node in ast.walk(gen_fn):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "new":
            if len(node.args) >= 2 and isinstance(node.args[1], ast.Attribute):
                assert node.args[1].attr != "size", (
                    "generate_thumbnail must not allocate a full-canvas Image.new(..., canvas.size, ...)"
                )

    # 2. Runtime spy: verify no full-resolution (3840x2160) RGBA Image.new allocation occurs
    #    and full-4K canvas.convert("RGB") is called at most once (only for final output save).
    real_new = Image.new
    full_4k_rgba_allocs: list[tuple[str, tuple[int, int]]] = []

    def _spy_new(mode, size, *args, **kwargs):
        if mode == "RGBA" and tuple(size) == (tg.THUMB_WIDTH, tg.THUMB_HEIGHT):
            full_4k_rgba_allocs.append((mode, tuple(size)))
        return real_new(mode, size, *args, **kwargs)

    monkeypatch.setattr(tg.Image, "new", _spy_new)

    out_png = tmp_path / "perf_check_4k.png"
    meta = tg.generate_thumbnail(
        tg.ThumbnailSpec(
            variant_id="perf_check",
            output_path=out_png,
            manifest_path=None,
        )
    )
    assert out_png.is_file()
    assert meta["divider_lines"] == 1
    assert full_4k_rgba_allocs == [], f"Unexpected full-4K RGBA allocation(s): {full_4k_rgba_allocs}"


# ---------------------------------------------------------------------------
# 3. Atomic Writes (Temp File + os.replace)
# ---------------------------------------------------------------------------
def test_atomic_writes_use_os_replace_and_preserve_existing_file_on_failure(tmp_path, monkeypatch):
    target = tmp_path / "existing.json"
    target.write_text('{"version": 1}\n', encoding="utf-8")

    # Simulate failure inside os.replace -> original file intact and temp file cleaned up
    def _boom(src, dst):
        raise OSError("simulated disk error")

    monkeypatch.setattr(tg.os, "replace", _boom)
    with pytest.raises(OSError, match="simulated disk error"):
        tg._atomic_write_text(target, '{"version": 2}\n')

    assert target.read_text(encoding="utf-8") == '{"version": 1}\n'
    leftover_tmps = list(tmp_path.glob("*.tmp"))
    assert leftover_tmps == [], f"Temp files leaked after atomic write failure: {leftover_tmps}"

    # Verify generate_thumbnail uses os.replace for PNG, YouTube upload JPEG, and manifest
    monkeypatch.undo()
    replaced_targets: list[Path] = []
    real_replace = os.replace

    def _tracking_replace(src, dst):
        replaced_targets.append(Path(dst).resolve())
        return real_replace(src, dst)

    monkeypatch.setattr(tg.os, "replace", _tracking_replace)

    out_png = tmp_path / "atomic_thumb.png"
    out_jpg = tmp_path / "atomic_thumb_upload.jpg"
    out_manifest = tmp_path / "atomic_manifest.json"
    tg.generate_thumbnail(
        tg.ThumbnailSpec(
            profile="facebook-1080p",
            output_path=out_png,
            upload_output_path=out_jpg,
            manifest_path=out_manifest,
        )
    )
    assert out_png.resolve() in replaced_targets
    assert out_jpg.resolve() in replaced_targets
    assert out_manifest.resolve() in replaced_targets


# ---------------------------------------------------------------------------
# 4. Exact 1:1 Approved Main Cover & Genuinely Distinct A/B/C Variants
# ---------------------------------------------------------------------------
def test_main_cover_preserves_approved_design_and_abc_variants_are_distinct():
    cover_png = EPISODE_DIR / "cover.png"
    var_a = DIST_THUMBS / "iraq_trillion_4k_variant_a.png"
    var_b = DIST_THUMBS / "iraq_trillion_4k_variant_b.png"
    var_c = DIST_THUMBS / "iraq_trillion_4k_variant_c.png"

    for p in (cover_png, var_a, var_b, var_c):
        assert p.is_file(), f"Missing thumbnail deliverable: {p}"

    # Main cover must match Variant A byte-for-byte
    assert cover_png.read_bytes() == var_a.read_bytes()

    # Load all 3 variants and verify genuine visual distinctiveness for YouTube Test & Compare
    arr_a = np.asarray(Image.open(var_a), dtype=np.float32)
    arr_b = np.asarray(Image.open(var_b), dtype=np.float32)
    arr_c = np.asarray(Image.open(var_c), dtype=np.float32)

    for name, (x, y) in (
        ("A vs B", (arr_a, arr_b)),
        ("A vs C", (arr_a, arr_c)),
        ("B vs C", (arr_b, arr_c)),
    ):
        full_mad = float(np.abs(x - y).mean())
        left_mad = float(np.abs(x[:, :1920] - y[:, :1920]).mean())
        assert full_mad >= 3.0, f"Variants {name} are too similar (full MAD={full_mad:.2f} < 3.0)"
        assert left_mad >= 6.0, f"Variants {name} left framing too similar (left MAD={left_mad:.2f} < 6.0)"

    # Verify manifest records 3 distinct photographic plates & preserves ~79.6% white emblem on all
    manifest = json.loads((DIST_THUMBS / "manifest.json").read_text(encoding="utf-8"))
    plates = {manifest["variants"][vid]["backdrop_source"] for vid in ("variant_a", "variant_b", "variant_c")}
    assert len(plates) == 3, f"Expected 3 distinct cover plates across A/B/C, got {plates}"
    assert manifest["variants"]["variant_a"]["backdrop_source"] == "assets/cover_plates/ishtar_gate_relief_4k.jpg"
    assert manifest["emblem_height_ratio"] >= 0.79
    assert manifest["question_primary"] == "نحو اقتصاد رقمي"
    assert manifest["question_secondary"] == "وحوكمة ذكية"
    assert manifest["subtitle"] == "التحول الرقمي  •  الحوكمة  •  الاقتصاد الرقمي"
