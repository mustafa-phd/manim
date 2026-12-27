"""Wave 19E: 4K plate grading matrix transform & split-seam strip paste tests (P1 insight 59014784)."""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

REPO_ROOT = Path(__file__).resolve().parent.parent


def _reference_grade_image(
    img: Image.Image,
    darken: float = 0.60,
    tint: float = 0.22,
    sat: float = 1.12,
    con: float = 1.08,
    tint_rgb: tuple[int, int, int] = (18, 0, 43),
    sharpen: bool = False,
) -> Image.Image:
    """Original 4-pass ImageEnhance + Image.blend implementation for parity/benchmark comparison."""
    out = ImageEnhance.Color(img).enhance(sat)
    out = ImageEnhance.Contrast(out).enhance(con)
    out = ImageEnhance.Brightness(out).enhance(darken)
    out = Image.blend(out, Image.new("RGB", out.size, tint_rgb), tint)
    if sharpen:
        out = out.filter(ImageFilter.UnsharpMask(2.2, 68, 2))
    return out


def _make_synthetic_plate(w: int, h: int, *, low: int = 40, high: int = 200, seed: int = 42) -> Image.Image:
    rng = np.random.default_rng(seed)
    sw, sh = max(16, w // 4), max(16, h // 4)
    yy, xx = np.mgrid[0:sh, 0:sw]
    span = float(high - low)
    arr_small = np.stack(
        [
            np.clip(low + span * (xx / float(sw)) + rng.integers(-12, 13, xx.shape), low, high),
            np.clip(low + span * (yy / float(sh)) + rng.integers(-12, 13, xx.shape), low, high),
            np.clip(low + span * ((xx + yy) / float(sw + sh)) + rng.integers(-12, 13, xx.shape), low, high),
        ],
        axis=-1,
    ).astype(np.uint8)
    return Image.fromarray(arr_small, mode="RGB").resize((w, h), Image.Resampling.BILINEAR)


# ---------------------------------------------------------------------------
# 1. Single-Pass 3x4 Color Matrix Transform in grade_image()
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "kwargs",
    [
        {"darken": 0.60, "tint": 0.22, "sat": 1.12, "con": 1.08, "tint_rgb": (18, 0, 43)},
        {"darken": 0.50, "tint": 0.12, "sat": 1.08, "con": 1.07, "tint_rgb": (6, 9, 20)},
        {"darken": 0.72, "tint": 0.22, "sat": 1.18, "con": 1.00, "tint_rgb": (18, 0, 43)},
        {"darken": 0.85, "tint": 0.00, "sat": 1.00, "con": 1.00, "tint_rgb": (18, 0, 43)},
        {"darken": 1.00, "tint": 0.30, "sat": 0.85, "con": 1.12, "tint_rgb": (18, 0, 43)},
        {"darken": 0.60, "tint": 0.22, "sat": 1.12, "con": 1.08, "tint_rgb": (18, 0, 43), "sharpen": True},
    ],
)
def test_grade_image_visual_parity_midrange(kwargs):
    from components import plates

    src = _make_synthetic_plate(640, 360, low=40, high=200, seed=7)
    src_copy = src.copy()

    ref = _reference_grade_image(src, **kwargs)
    opt = plates.grade_image(src, **kwargs)

    assert opt.mode == "RGB"
    assert opt.size == src.size
    # Input image must never be mutated in place
    assert np.array_equal(np.asarray(src), np.asarray(src_copy))

    diff = np.abs(np.asarray(ref, dtype=np.int16) - np.asarray(opt, dtype=np.int16))
    max_diff = int(diff.max())
    mean_diff = float(diff.mean())
    tol = 4 if kwargs.get("sharpen") else 3
    assert max_diff <= tol, f"grade_image max pixel diff {max_diff} > {tol} for {kwargs}"
    assert mean_diff <= 2.0, f"grade_image mean pixel diff {mean_diff:.3f} > 2.0 for {kwargs}"


def test_grade_image_handles_non_rgb_modes_and_photo_scrim_grade():
    from components import plates

    rgb = _make_synthetic_plate(320, 180, low=30, high=220, seed=11)
    rgba = rgb.convert("RGBA")
    gray = rgb.convert("L")

    out_rgb = plates.grade_image(rgb)
    out_rgba = plates.grade_image(rgba)
    out_gray = plates.grade_image(gray)

    assert out_rgba.mode == "RGB"
    assert out_gray.mode == "RGB"
    assert np.array_equal(np.asarray(out_rgb), np.asarray(out_rgba))

    # photo_scrim_grade delegates cleanly to single-pass grade_image
    scrim_opt = plates.photo_scrim_grade(rgb)
    scrim_ref = _reference_grade_image(
        rgb,
        darken=plates.REAL_PHOTO_DEFAULT_DARKEN,
        tint=plates.REAL_PHOTO_DEFAULT_TINT,
        sat=1.08,
        con=1.07,
        tint_rgb=plates.NEUTRAL_SCRIM_RGB,
    )
    diff = np.abs(np.asarray(scrim_ref, dtype=np.int16) - np.asarray(scrim_opt, dtype=np.int16))
    assert float(diff.mean()) <= 2.5


def test_grade_image_4k_single_pass_speedup():
    from components import plates

    img_4k = _make_synthetic_plate(3840, 2160, low=20, high=235, seed=99)

    # Warmup
    _reference_grade_image(img_4k)
    plates.grade_image(img_4k)

    runs = 3
    t0 = time.perf_counter()
    for _ in range(runs):
        ref = _reference_grade_image(img_4k)
    t_ref = (time.perf_counter() - t0) / runs

    t0 = time.perf_counter()
    for _ in range(runs):
        opt = plates.grade_image(img_4k)
    t_opt = (time.perf_counter() - t0) / runs

    speedup = t_ref / max(t_opt, 1e-9)
    assert speedup >= 2.5, (
        f"Expected >= 2.5x speedup on 4K grade_image, got {speedup:.2f}x "
        f"(ref={t_ref * 1000:.1f}ms, opt={t_opt * 1000:.1f}ms)"
    )

    diff = np.abs(np.asarray(ref, dtype=np.int16) - np.asarray(opt, dtype=np.int16))
    assert float(diff.mean()) <= 3.0


# ---------------------------------------------------------------------------
# 2. Strip Paste in render_split_to_cache()
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("seam", [0.0, 0.25, 0.5, 0.75, 1.0])
def test_split_seam_strip_paste_exact_pixel_parity(seam):
    w, h = 960, 540
    base = _make_synthetic_plate(w, h, low=20, high=230, seed=19)
    sx = int(w * seam)

    # Full-frame RGBA alpha_composite reference
    seam_1d = Image.new("RGBA", (w, 1), (0, 0, 0, 0))
    ImageDraw.Draw(seam_1d).rectangle([sx - 26, 0, sx + 26, 0], fill=(4, 0, 16, 120))
    seam_blurred = seam_1d.filter(ImageFilter.GaussianBlur(30))
    full_layer = seam_blurred.resize((w, h), Image.Resampling.NEAREST)
    ref = Image.alpha_composite(base.convert("RGBA"), full_layer).convert("RGB")

    # Strip-paste optimized path
    opt = base.copy()
    bbox = seam_blurred.getbbox()
    if bbox is not None:
        x0, _, x1, _ = bbox
        strip = seam_blurred.crop((x0, 0, x1, 1)).resize((x1 - x0, h), Image.Resampling.NEAREST)
        opt.paste(strip, (x0, 0), strip)

    diff = np.abs(np.asarray(ref, dtype=np.int16) - np.asarray(opt, dtype=np.int16))
    assert int(diff.max()) == 0, f"Strip paste seam diverged from alpha_composite at seam={seam}"


def test_render_split_to_cache_avoids_full_4k_rgba_seam_allocation(tmp_path, monkeypatch):
    from components import plates

    real_root = tmp_path / "real"
    ch_dir = real_root / "ch02_04"
    ch_dir.mkdir(parents=True)
    _make_synthetic_plate(640, 360, low=30, high=180, seed=1).save(ch_dir / "left.jpg", quality=92)
    _make_synthetic_plate(640, 360, low=60, high=220, seed=2).save(ch_dir / "right.jpg", quality=92)

    rgba_resize_sizes: list[tuple[int, int]] = []
    rgba_converts: list[tuple[tuple[int, int], str]] = []
    alpha_composite_calls: list[tuple[int, int]] = []
    paste_strip_sizes: list[tuple[tuple[int, int], tuple[int, int]]] = []

    orig_resize = Image.Image.resize
    orig_convert = Image.Image.convert
    orig_alpha_composite = Image.alpha_composite
    orig_paste = Image.Image.paste

    def _spy_resize(self, size, *args, **kwargs):
        if self.mode == "RGBA":
            rgba_resize_sizes.append(tuple(size))
        return orig_resize(self, size, *args, **kwargs)

    def _spy_convert(self, mode=None, *args, **kwargs):
        if mode == "RGBA":
            rgba_converts.append((self.size, mode))
        return orig_convert(self, mode, *args, **kwargs)

    def _spy_alpha_composite(im1, im2):
        alpha_composite_calls.append(im1.size)
        return orig_alpha_composite(im1, im2)

    def _spy_paste(self, im, box=None, mask=None):
        if isinstance(im, Image.Image) and im.mode == "RGBA" and isinstance(box, tuple):
            paste_strip_sizes.append((im.size, box))
        return orig_paste(self, im, box, mask)

    monkeypatch.setattr(Image.Image, "resize", _spy_resize)
    monkeypatch.setattr(Image.Image, "convert", _spy_convert)
    monkeypatch.setattr(Image, "alpha_composite", _spy_alpha_composite)
    monkeypatch.setattr(Image.Image, "paste", _spy_paste)

    eng = plates.ChapterPlateEngine("ch02_04", real_root=real_root, fetch_remote=False)
    out_path = eng.render_split_to_cache("right.jpg", "left.jpg")

    assert out_path.is_file()
    with Image.open(out_path) as rendered:
        assert rendered.size == (3840, 2160)

    # Zero full-4K RGBA seam allocations, zero RGBA conversions, zero alpha_composite calls
    full_4k_rgba = [sz for sz in rgba_resize_sizes if sz[0] >= 1920 and sz[1] >= 1080]
    assert full_4k_rgba == [], f"Unexpected full-4K RGBA resize allocations: {full_4k_rgba}"
    assert rgba_converts == [], f"Unexpected RGBA conversions in render_split_to_cache: {rgba_converts}"
    assert alpha_composite_calls == [], f"Unexpected alpha_composite calls: {alpha_composite_calls}"

    # Verify minimal strip paste was used at (x0, 0)
    assert len(paste_strip_sizes) == 1, f"Expected 1 RGBA seam strip paste, got {paste_strip_sizes}"
    (strip_w, strip_h), (x0, y0) = paste_strip_sizes[0]
    assert strip_h == 2160
    assert 50 <= strip_w <= 400, f"Expected narrow seam strip width, got {strip_w}"
    assert y0 == 0 and x0 > 0


def test_split_seam_4k_strip_paste_speedup():
    w, h = 3840, 2160
    seam = 0.5
    sx = int(w * seam)
    base = _make_synthetic_plate(w, h, low=20, high=220, seed=55)

    def _run_full_4k():
        seam_1d = Image.new("RGBA", (w, 1), (0, 0, 0, 0))
        ImageDraw.Draw(seam_1d).rectangle([sx - 26, 0, sx + 26, 0], fill=(4, 0, 16, 120))
        seam_layer = seam_1d.filter(ImageFilter.GaussianBlur(30)).resize((w, h), Image.Resampling.NEAREST)
        return Image.alpha_composite(base.convert("RGBA"), seam_layer).convert("RGB")

    def _run_strip():
        out = base.copy()
        seam_1d = Image.new("RGBA", (w, 1), (0, 0, 0, 0))
        ImageDraw.Draw(seam_1d).rectangle([sx - 26, 0, sx + 26, 0], fill=(4, 0, 16, 120))
        seam_blurred = seam_1d.filter(ImageFilter.GaussianBlur(30))
        bbox = seam_blurred.getbbox()
        if bbox is not None:
            x0, _, x1, _ = bbox
            strip = seam_blurred.crop((x0, 0, x1, 1)).resize((x1 - x0, h), Image.Resampling.NEAREST)
            out.paste(strip, (x0, 0), strip)
        return out

    # Warmup
    _run_full_4k()
    _run_strip()

    runs = 3
    t0 = time.perf_counter()
    for _ in range(runs):
        _run_full_4k()
    t_full = (time.perf_counter() - t0) / runs

    t0 = time.perf_counter()
    for _ in range(runs):
        _run_strip()
    t_strip = (time.perf_counter() - t0) / runs

    speedup = t_full / max(t_strip, 1e-9)
    assert speedup >= 2.0, (
        f"Expected >= 2.0x speedup on 4K seam compositing, got {speedup:.2f}x "
        f"(full={t_full * 1000:.1f}ms, strip={t_strip * 1000:.1f}ms)"
    )


# ---------------------------------------------------------------------------
# 3. Headless Import Safety, Atomic Disk Writes, and Path Containment
# ---------------------------------------------------------------------------


def test_plates_headless_import_safety():
    code = (
        "import sys; "
        "import components.plates as p; "
        "assert 'manim' not in sys.modules, 'manim imported at module import time'; "
        "assert callable(p.grade_image) and callable(p.atomic_save_image)"
    )
    res = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert res.returncode == 0, f"Headless import failed:\nstdout={res.stdout}\nstderr={res.stderr}"


def test_atomic_save_image_and_path_containment_preserved(tmp_path):
    from components import plates

    img = Image.new("RGB", (64, 36), (18, 0, 43))
    out = tmp_path / "nested" / "plate.jpg"
    saved = plates.atomic_save_image(img, out, quality=92)
    assert saved == out and out.is_file() and out.stat().st_size > 0
    leftover_tmps = [p for p in out.parent.iterdir() if ".tmp" in p.name]
    assert leftover_tmps == []

    # Strict path containment blocks traversal and absolute paths
    with pytest.raises(ValueError):
        plates.resolve_contained_asset_path(tmp_path, "../escape.jpg")
    with pytest.raises(ValueError):
        plates.resolve_contained_asset_path(tmp_path, "/etc/passwd")
    contained = plates.resolve_contained_asset_path(tmp_path, "sub/photo.jpg")
    assert contained.is_relative_to(tmp_path.resolve())
