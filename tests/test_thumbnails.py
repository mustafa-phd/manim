"""Isolated test suite for the 4K 16:9 institutional thumbnail generator (`pipeline/thumbnail_gen.py`).

Covers:
1. `thumbnail_gen.py`: exact 3840x2160 16:9 output, dark indigo #12002B background,
   two large Arabic questions with crisp glyphs, strictly NO channel logo, and
   bottom-right YouTube timestamp exclusion zone clearance.
2. Strict guard confirming `IMAGE-SOURCES.md` does not exist and is not referenced.
3. Strict guard confirming zero forbidden illustration disclaimer phrase (or variants)
   across `pipeline/thumbnail_gen.py`, `dist/thumbnails/`, and `tests/test_thumbnails.py`.
4. Strict `Noto Kufi Arabic` enforcement (zero fallback to DejaVu, Arial, sans-serif,
   or `ImageFont.load_default()`) in `pipeline/thumbnail_gen.py`.
5. Canonical WCAG 2.2 AA contrast reuse from `pipeline/theme.py`.
6. Multi-variant A/B/C 4K institutional thumbnails & committed deliverable manifest.
"""
from __future__ import annotations

import ast
import json
import subprocess
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from pipeline import theme as root_theme
from pipeline import thumbnail_gen
from pipeline.thumbnail_gen import (
    DEFAULT_AB_VARIANTS,
    DEFAULT_MANIFEST_JSON,
    DEFAULT_OUTPUT_PNG,
    REQUIRED_FONT_FAMILY,
    THUMB_HEIGHT,
    THUMB_WIDTH,
    TIMESTAMP_EXCLUSION_BOX,
    ThumbnailSpec,
    build_default_ab_specs,
    generate_ab_variants,
    generate_thumbnail,
    hex_to_rgb,
    load_noto_kufi_font,
    resolve_noto_kufi_bold,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
DARK_INDIGO = root_theme.C.BG


# ---------------------------------------------------------------------------
# 1. 4K 16:9 Institutional Thumbnail Generator & Deliverable Verification
# ---------------------------------------------------------------------------
def test_thumbnail_generator_rejects_channel_logo(tmp_path):
    with pytest.raises(ValueError, match="logo"):
        ThumbnailSpec(
            output_path=tmp_path / "bad.png",
            manifest_path=None,
            include_logo=True,
        ).validate()

    with pytest.raises(ValueError, match="logo"):
        ThumbnailSpec(
            output_path=tmp_path / "bad2.png",
            manifest_path=None,
            icon_path="assets/brand/logo_nobg.svg",
        ).validate()


def test_thumbnail_generator_4k_output_contrast_bg_and_safe_zones(tmp_path):
    out_png = tmp_path / "test_thumb_4k.png"
    out_json = tmp_path / "test_manifest.json"
    spec = ThumbnailSpec(
        question_primary="تخلصك من الورق؟",
        question_secondary="لو ضرائب عالتوصيل؟",
        output_path=out_png,
        manifest_path=out_json,
        include_logo=False,
    )
    meta = generate_thumbnail(spec)

    assert out_png.is_file()
    assert out_json.is_file()
    assert meta["has_channel_logo"] is False
    assert meta["width"] == THUMB_WIDTH == 3840
    assert meta["height"] == THUMB_HEIGHT == 2160

    img = Image.open(out_png)
    assert img.size == (3840, 2160)
    assert img.mode == "RGB"

    # Corner background pixels must reflect dark indigo #12002B base (not pure black, not white)
    arr = np.asarray(img, dtype=np.float32)
    corner_rgb = arr[20:80, 20:80].mean(axis=(0, 1))
    expected_bg = np.array(hex_to_rgb(DARK_INDIGO), dtype=np.float32)
    assert np.linalg.norm(corner_rgb - expected_bg) < 28.0
    assert corner_rgb[2] > corner_rgb[0] > corner_rgb[1]  # Indigo signature (B > R > G)

    # Both Arabic question regions must have non-empty crisp bright glyphs and >= 4.5:1 WCAG AA
    for key in ("question_primary", "question_secondary"):
        assert meta["wcag_contrast"][key] >= 4.5
        x0, y0, x1, y1 = meta["rendered_boxes"][key]
        crop = arr[y0:y1, x0:x1]
        # Verify bright rendered text pixels exist inside the question bounding box
        bright_pixels = int((crop.max(axis=2) > 180).sum())
        assert bright_pixels > 5000, f"Question {key} rendered too few bright glyph pixels."

        # Verify zero overlap with bottom-right YouTube timestamp exclusion zone
        tx0, ty0, tx1, ty1 = TIMESTAMP_EXCLUSION_BOX
        overlaps_ts = not (x1 <= tx0 or tx1 <= x0 or y1 <= ty0 or ty1 <= y0)
        assert not overlaps_ts, f"{key} invades bottom-right timestamp exclusion zone."

    # Verify commanding pure-white MoDEG emblem panel on right (>= 72% frame height, pure #FFFFFF)
    assert meta["emblem_height_ratio"] >= 0.72
    ex0, ey0, ex1, ey1 = meta["emblem_box"]
    assert (ey1 - ey0) / float(THUMB_HEIGHT) >= 0.72
    emblem_pad_crop = arr[ey0 + 16 : ey0 + 56, ex0 + 16 : ex0 + 56].mean(axis=(0, 1))
    assert float(emblem_pad_crop.min()) > 245.0, f"Expected pure-white emblem panel, got {emblem_pad_crop}"


def test_deliverable_thumbnail_exists_and_matches_4k_spec():
    assert DEFAULT_OUTPUT_PNG.is_file(), f"Missing deliverable thumbnail at {DEFAULT_OUTPUT_PNG}"
    assert DEFAULT_MANIFEST_JSON.is_file(), f"Missing deliverable manifest at {DEFAULT_MANIFEST_JSON}"

    img = Image.open(DEFAULT_OUTPUT_PNG)
    assert img.size == (3840, 2160)

    manifest = json.loads(DEFAULT_MANIFEST_JSON.read_text(encoding="utf-8"))
    assert manifest["has_channel_logo"] is False
    assert manifest["width"] == 3840 and manifest["height"] == 2160
    assert manifest["wcag_contrast"]["question_primary"] >= 4.5
    assert manifest["wcag_contrast"]["question_secondary"] >= 4.5


# ---------------------------------------------------------------------------
# 2. Strict Guard: IMAGE-SOURCES.md Must Not Exist or Be Referenced
# ---------------------------------------------------------------------------
def test_no_image_sources_md_exists_or_referenced():
    forbidden_name = "IMAGE-SOURCES" + ".md"
    assert not (REPO_ROOT / forbidden_name).exists()

    checked_files = [
        REPO_ROOT / "pipeline" / "thumbnail_gen.py",
        DEFAULT_MANIFEST_JSON,
    ]
    for path in checked_files:
        assert path.is_file()
        content = path.read_text(encoding="utf-8")
        assert forbidden_name not in content, f"{forbidden_name} referenced in {path}"


# ---------------------------------------------------------------------------
# 3. Strict Guard: Zero Forbidden Illustration Disclaimer Phrase (or Variants)
# ---------------------------------------------------------------------------
def test_zero_forbidden_illustration_disclaimer_phrase():
    # Construct forbidden patterns via Unicode escapes so the literal phrase never
    # appears anywhere in the test file itself either.
    w_rasm = "\u0631\u0633\u0645"
    w_tawdihi = "\u062a\u0648\u0636\u064a\u062d\u064a"
    w_bas = "\u0628\u0633"
    w_mu = "\u0645\u0648"
    w_bmaqas = "\u0628\u0645\u0642\u0627\u0633"

    forbidden_variants = (
        f"{w_rasm} {w_tawdihi} - {w_bas} {w_mu} {w_bmaqas}",
        f"{w_rasm} {w_tawdihi}",
        f"{w_bas} {w_mu} {w_bmaqas}",
        f"{w_mu} {w_bmaqas}",
        w_bmaqas,
    )

    text_targets = [
        REPO_ROOT / "pipeline" / "thumbnail_gen.py",
        REPO_ROOT / "tests" / "test_thumbnails.py",
        *sorted(
            p
            for p in (REPO_ROOT / "videos" / "iraq-digital-govt" / "thumbnails").glob("*")
            if p.suffix.lower() in {".json", ".txt", ".md", ".svg", ".py"}
        ),
    ]
    assert len(text_targets) >= 3
    for path in text_targets:
        assert path.is_file()
        content = path.read_text(encoding="utf-8")
        for variant in forbidden_variants:
            assert variant not in content, f"Forbidden phrase variant found in {path}"


# ---------------------------------------------------------------------------
# 4. Strict `Noto Kufi Arabic` Font Enforcement (Zero Fallback)
# ---------------------------------------------------------------------------
def test_thumbnail_gen_strict_noto_kufi_arabic_enforcement(monkeypatch):
    assert REQUIRED_FONT_FAMILY == "Noto Kufi Arabic"

    # Source/AST guard: thumbnail_gen.py must never call ImageFont.load_default()
    src = (REPO_ROOT / "pipeline" / "thumbnail_gen.py").read_text(encoding="utf-8")
    tree = ast.parse(src, filename="thumbnail_gen.py")
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            assert node.func.attr != "load_default", "ImageFont.load_default() is strictly forbidden"

    # Valid resolution & loading must strictly yield Noto Kufi Arabic
    font_path = resolve_noto_kufi_bold()
    assert font_path.is_file()
    assert "notokufiarabic" in font_path.name.lower()
    loaded = load_noto_kufi_font(font_path, size=72)
    assert loaded.getname()[0] == "Noto Kufi Arabic"

    # Missing file must raise FileNotFoundError (no silent fallback)
    with pytest.raises(FileNotFoundError, match="does not exist"):
        load_noto_kufi_font(Path("/nonexistent/NotoKufiArabic-Bold.ttf"), size=72)

    # Non-Noto-Kufi font file (e.g. DejaVu Sans) must be rejected with ValueError
    dejavu_candidates = list(Path("/usr/share/fonts").rglob("DejaVuSans*.ttf"))
    if dejavu_candidates:
        with pytest.raises(ValueError, match="Noto Kufi Arabic"):
            load_noto_kufi_font(dejavu_candidates[0], size=72)

    # Fontconfig returning a fallback font when Noto Kufi Arabic is missing MUST raise FileNotFoundError
    monkeypatch.setattr(
        thumbnail_gen.subprocess,
        "check_output",
        lambda *args, **kwargs: "DejaVu Sans\t/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf\n",
    )
    with pytest.raises(FileNotFoundError, match="Noto Kufi Arabic"):
        resolve_noto_kufi_bold(search_paths=[])

    # Fontconfig execution error MUST also raise FileNotFoundError (no fallback)
    def _fail_fc(*args, **kwargs):
        raise subprocess.CalledProcessError(1, "fc-match")

    monkeypatch.setattr(thumbnail_gen.subprocess, "check_output", _fail_fc)
    with pytest.raises(FileNotFoundError, match="Noto Kufi Arabic"):
        resolve_noto_kufi_bold(search_paths=[])

    # Deliverable manifest must explicitly record Noto Kufi Arabic
    manifest = json.loads(DEFAULT_MANIFEST_JSON.read_text(encoding="utf-8"))
    assert manifest["font_family"] == "Noto Kufi Arabic"


# ---------------------------------------------------------------------------
# 5. Canonical WCAG Reuse from Root theme.py
# ---------------------------------------------------------------------------
def test_thumbnail_gen_reuses_canonical_wcag_helpers():
    assert thumbnail_gen.contrast_ratio is root_theme.contrast_ratio
    assert thumbnail_gen.luminance is root_theme.luminance


# ---------------------------------------------------------------------------
# 6. Multi-Variant A/B/C 4K Institutional Thumbnails & Deliverable Manifest
# ---------------------------------------------------------------------------
def test_multi_variant_ab_4k_thumbnails_and_deliverable_manifest(tmp_path):
    assert len(DEFAULT_AB_VARIANTS) >= 3
    specs = build_default_ab_specs(output_dir=tmp_path)
    ab_manifest = generate_ab_variants(
        specs=specs,
        output_dir=tmp_path,
        primary_output_path=tmp_path / "primary_4k.png",
        manifest_path=tmp_path / "manifest.json",
    )
    assert ab_manifest["ab_test_ready"] is True
    assert ab_manifest["variant_count"] == 3
    assert set(ab_manifest["variants"].keys()) == {"variant_a", "variant_b", "variant_c"}

    styles = set()
    for vid, vmeta in ab_manifest["variants"].items():
        vpath = Path(vmeta["output_path"])
        assert vpath.is_file(), f"Missing generated variant {vid}"
        assert vmeta["width"] == 3840 and vmeta["height"] == 2160
        assert vmeta["has_channel_logo"] is False
        assert vmeta["font_family"] == "Noto Kufi Arabic"
        assert vmeta["bg_color"] == DARK_INDIGO
        assert vmeta["wcag_contrast"]["question_primary"] >= 4.5
        assert vmeta["wcag_contrast"]["question_secondary"] >= 4.5
        styles.add(vmeta["hero_style"])
    assert len(styles) == 3

    # Verify committed deliverable manifest & all 3 variant PNGs under dist/thumbnails/
    deliver_manifest = json.loads(DEFAULT_MANIFEST_JSON.read_text(encoding="utf-8"))
    assert deliver_manifest["ab_test_ready"] is True
    assert deliver_manifest["variant_count"] >= 3
    for vid, vmeta in deliver_manifest["variants"].items():
        vfile = REPO_ROOT / "videos" / "iraq-digital-govt" / "thumbnails" / Path(vmeta["output_path"]).name
        assert vfile.is_file(), f"Missing deliverable thumbnail for {vid}: {vfile}"
        with Image.open(vfile) as im:
            assert im.size == (3840, 2160)
