"""Dedicated unit tests for top-left brand logo rasterization, loading, and fallback.

Verifies the root-level fix for the black top-left brand logo bug:
1. Bundled 4K-ready transparent RGBA PNG (assets/brand/logo_nobg.png) has transparent
   corners and full purple/blue/green brand colors.
2. header() returns a crisp full-color ImageMobject (never a black SVGMobject)
   positioned top-left at z_index=1000.
3. _rasterize_logo_png() uses the bundled PNG in minimal environments and
   _rasterize_svg_to_png() can live-rasterize assets/brand/logo_nobg.svg when needed.
4. Hardened SVGMobject fallback strips url(#...) gradients to actual <stop>
   brand hex colors so it can never silently render solid black.

Run via: pytest -v tests/test_logo_rendering.py
"""
import sys
from pathlib import Path

import numpy as np
import pytest
from manim import ImageMobject, SVGMobject
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) in sys.path:
    sys.path.remove(str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT))

import components.layout as layout  # noqa: E402


def _count_brand_palette_pixels(rgba: np.ndarray) -> dict[str, int]:
    """Count opaque purple (ziggurat), blue (orbit), and green (satellite) pixels."""
    opaque = rgba[rgba[:, :, 3] > 200]
    r = opaque[:, 0].astype(int)
    g = opaque[:, 1].astype(int)
    b = opaque[:, 2].astype(int)
    purple = int(((r > 60) & (b > 90) & (g < np.minimum(r, b) - 10)).sum())
    blue = int(((b > 140) & (b > r + 40) & (b > g + 20)).sum())
    green = int(((g > 130) & (g > r + 30) & (g > b + 30)).sum())
    non_black = int(((r + g + b) > 60).sum())
    return {
        "opaque": int(len(opaque)),
        "non_black": non_black,
        "purple": purple,
        "blue": blue,
        "green": green,
    }


def _assert_transparent_corners(rgba: np.ndarray) -> None:
    corners = [
        int(rgba[0, 0, 3]),
        int(rgba[0, -1, 3]),
        int(rgba[-1, 0, 3]),
        int(rgba[-1, -1, 3]),
    ]
    assert corners == [0, 0, 0, 0], f"Expected transparent corners (alpha==0), got {corners}"


# ---------------------------------------------------------------------------
# 1. Bundled 4K-ready transparent PNG (assets/brand/logo_nobg.png)
# ---------------------------------------------------------------------------

def test_bundled_logo_png_is_high_res_transparent_and_full_color():
    assert layout.LOGO_BUNDLED_PNG.exists(), "assets/brand/logo_nobg.png must be bundled"
    with Image.open(layout.LOGO_BUNDLED_PNG) as im:
        assert im.mode == "RGBA"
        assert im.width >= 1024 and im.height >= 400, (
            f"Expected crisp 4K-ready resolution, got {im.size}"
        )
        rgba = np.array(im)

    _assert_transparent_corners(rgba)
    counts = _count_brand_palette_pixels(rgba)
    assert counts["opaque"] > 100_000
    assert counts["non_black"] > counts["opaque"] * 0.7
    assert counts["purple"] > 50_000, f"Missing purple ziggurat pixels: {counts}"
    assert counts["blue"] > 50_000, f"Missing blue orbit pixels: {counts}"
    assert counts["green"] > 2_000, f"Missing green satellite pixels: {counts}"


# ---------------------------------------------------------------------------
# 2. header() returns full-color ImageMobject (NOT black SVGMobject)
# ---------------------------------------------------------------------------

def test_header_returns_full_color_image_mobject():
    logo = layout.header()
    assert isinstance(logo, ImageMobject), (
        f"header() must return an ImageMobject, got {type(logo).__name__}"
    )
    assert not isinstance(logo, SVGMobject)
    assert logo.width == pytest.approx(1.32, rel=0.05)
    assert logo.z_index == 1000
    assert logo.get_left()[0] < -5.0 and logo.get_top()[1] > 2.5

    rgba = logo.get_pixel_array()
    assert rgba.ndim == 3 and rgba.shape[2] == 4
    assert rgba.shape[1] >= 1024 and rgba.shape[0] >= 400
    _assert_transparent_corners(rgba)

    counts = _count_brand_palette_pixels(rgba)
    assert counts["purple"] > 50_000, f"Loaded logo missing purple ziggurat: {counts}"
    assert counts["blue"] > 50_000, f"Loaded logo missing blue orbit: {counts}"
    assert counts["green"] > 2_000, f"Loaded logo missing green satellite: {counts}"


# ---------------------------------------------------------------------------
# 3. _rasterize_logo_png() bundled fallback & live SVG rasterizer
# ---------------------------------------------------------------------------

def test_rasterize_logo_png_uses_bundled_png_without_live_renderers(monkeypatch, tmp_path):
    monkeypatch.setattr(layout, "LOGO_CACHE_DIR", tmp_path)
    monkeypatch.setattr(layout, "LOGO", tmp_path / "logo_nobg_trimmed.png")
    monkeypatch.setattr(layout, "_rasterize_svg_to_png", lambda *a, **kw: False)

    png_path = layout._rasterize_logo_png()
    assert png_path == layout.LOGO_BUNDLED_PNG
    assert png_path.exists()


def test_live_svg_to_png_rasterizer_renders_brand_colors(tmp_path):
    out_png = tmp_path / "live_logo.png"
    ok = layout._rasterize_svg_to_png(layout.LOGO_SVG, out_png, size=1080)
    assert ok is True, "Expected at least one sandbox SVG-to-PNG backend to succeed"
    assert out_png.exists() and out_png.stat().st_size > 0

    with Image.open(out_png) as im:
        rgba = np.array(im.convert("RGBA"))
    _assert_transparent_corners(rgba)
    counts = _count_brand_palette_pixels(rgba)
    assert counts["purple"] > 10_000
    assert counts["blue"] > 10_000
    assert counts["green"] > 500


# ---------------------------------------------------------------------------
# 4. Hardened SVGMobject fallback: gradient url(#...) -> <stop> hex colors
# ---------------------------------------------------------------------------

def test_strip_svg_gradients_resolves_url_refs_to_stop_hex_colors():
    svg_text = layout.LOGO_SVG.read_text(encoding="utf-8")
    assert "url(#zigMain)" in svg_text
    assert "url(#orbitFrontGrad)" in svg_text
    assert "url(#satGrad)" in svg_text

    flat_svg = layout._strip_svg_gradients(svg_text)
    assert "url(#" not in flat_svg, "All url(#...) gradient refs must be stripped"
    assert "<linearGradient" not in flat_svg
    assert "<radialGradient" not in flat_svg

    # Verify extracted <stop> brand colors are present
    assert "#6A1B9A" in flat_svg  # zigMain purple
    assert "#7C3AED" in flat_svg  # zigCenterButtress purple
    assert "#D8B4FE" in flat_svg  # zigStroke rim purple
    assert "#2563EB" in flat_svg  # orbitFrontGrad / orbitBackGrad blue
    assert "#86EFAC" in flat_svg  # satGrad emerald highlight
    assert "#22C55E" in flat_svg  # satGlow green


def test_header_hardened_svg_fallback_never_renders_solid_black(monkeypatch, tmp_path):
    monkeypatch.setattr(layout, "LOGO_CACHE_DIR", tmp_path)
    monkeypatch.setattr(layout, "_rasterize_logo_png", lambda: None)

    logo = layout.header()
    assert isinstance(logo, SVGMobject)
    assert logo.width == pytest.approx(1.32, rel=0.05)
    assert logo.z_index == 1000

    # Collect RGB values across all submobjects' fill and stroke colors
    has_purple = False
    has_blue = False
    has_green = False
    for sub in logo.family_members_with_points():
        for col in (sub.get_fill_color(), sub.get_stroke_color()):
            if col is None:
                continue
            r, g, b = col.to_rgb()
            if r > 0.25 and b > 0.35 and g < min(r, b) - 0.05:
                has_purple = True
            if b > 0.55 and b > r + 0.15 and b > g + 0.05:
                has_blue = True
            if g > 0.55 and g > r + 0.05 and g > b + 0.05:
                has_green = True

    assert has_purple, "Hardened SVGMobject fallback must retain purple ziggurat colors"
    assert has_blue, "Hardened SVGMobject fallback must retain blue orbit colors"
    assert has_green, "Hardened SVGMobject fallback must retain green satellite colors"


def test_no_image_sources_md():
    assert not (REPO_ROOT / "IMAGE-SOURCES.md").exists()
