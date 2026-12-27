"""Theme, layout tokens, native 9:16 config, and WCAG 2.2 AA contrast for Vertical Shorts.

Aligned with Alfarqadi Aliraqi visual identity and full TikTok / YouTube Shorts /
Instagram Reels platform UI safe zones:
- Dark indigo base (#12002B), brand indigo (#4B0082), gold hero, green correct, red error, blue accent.
- Native 9:16 vertical master: 2160x3840 @ 60fps (frame 9.0 x 16.0, zero cropping/letterboxing).
- Full platform UI exclusion zones:
  * Bottom exclusion >= 35% of frame height (no captions, cards, or focal elements under bottom CTA/title).
  * Right exclusion >= 17.8% of frame width (no cards, charts, or text clipped by right action rail).
  * Top exclusion for status bar / platform chrome and safe left margin.
- Strict minimum Arabic font size >= 42pt enforced programmatically (including post-scaling).
- Reuses canonical headless-safe WCAG 2.2 contrast helpers from root `theme.py`.
"""
from __future__ import annotations

import sys
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

_SHORTS_DIR = str(Path(__file__).resolve().parent)
_REPO_ROOT = str(Path(__file__).resolve().parent.parent)
while _SHORTS_DIR in sys.path:
    sys.path.remove(_SHORTS_DIR)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from manim import config

from theme import (
    WCAG_AA_LARGE,
    WCAG_AA_NORMAL,
    _lin as _srgb_to_linear,
    best_text_color as _canonical_best_text_color,
    contrast_ratio,
    ensure_contrast as _canonical_ensure_contrast,
    luminance,
    wcag_ok,
)

# ---------------------------------------------------------------------------
# Brand Palette Tokens (Alfarqadi Aliraqi)
# ---------------------------------------------------------------------------
DARK_INDIGO = "#12002B"
INDIGO = "#4B0082"
SURFACE = "#1F0A40"
SURFACE_ALT = "#2C1259"
SURFACE_ELEVATED = "#37196B"

GOLD = "#F5B82E"
GREEN = "#10B981"
RED = "#F87171"
RED_ACCENT = "#FF8585"
BLUE = "#38BDF8"

TEXT = "#FFFFFF"
CREAM = "#FFF7E6"
TEXT_MUTED = "#D6CCEE"
DARK_INK = "#0B0120"

PALETTE = SimpleNamespace(
    BG=DARK_INDIGO,
    INDIGO=INDIGO,
    SURFACE=SURFACE,
    SURFACE_ALT=SURFACE_ALT,
    SURFACE_ELEVATED=SURFACE_ELEVATED,
    GOLD=GOLD,
    GREEN=GREEN,
    RED=RED,
    RED_ACCENT=RED_ACCENT,
    BLUE=BLUE,
    TEXT=TEXT,
    CREAM=CREAM,
    TEXT_MUTED=TEXT_MUTED,
    DARK_INK=DARK_INK,
)

# ---------------------------------------------------------------------------
# Native 9:16 Vertical Resolution & Platform UI Safe-Zone Geometry
# ---------------------------------------------------------------------------
VERTICAL_MASTER_WIDTH = 2160
VERTICAL_MASTER_HEIGHT = 3840
VERTICAL_MASTER_FPS = 60
VERTICAL_ASPECT_RATIO = 9.0 / 16.0  # 0.5625

FRAME_WIDTH = 9.0
FRAME_HEIGHT = 16.0

# Platform UI exclusion ratios (TikTok / YouTube Shorts / Instagram Reels):
# - Left margin: 5.0% (>= 4.4%)
# - Right exclusion rail (like/comment/share/subscribe): 18.0% (>= 17.8%)
# - Bottom exclusion zone (caption/description/audio/CTA): 35.0% (>= 35.0%)
# - Top status bar / chrome margin: 7.5% above logo, 17.2% above hero content
LEFT_MARGIN_RATIO = 0.05
RIGHT_EXCLUSION_RATIO = 0.18
BOTTOM_EXCLUSION_RATIO = 0.35
TOP_EXCLUSION_RATIO = 0.075
SIDE_MARGIN_RATIO = LEFT_MARGIN_RATIO  # Backwards-compatible alias

SAFE_X_MIN = round(-FRAME_WIDTH / 2.0 + LEFT_MARGIN_RATIO * FRAME_WIDTH, 3)     # -4.05
SAFE_X_MAX = round(FRAME_WIDTH / 2.0 - RIGHT_EXCLUSION_RATIO * FRAME_WIDTH, 3)  # +2.88
CONTENT_WIDTH = round(SAFE_X_MAX - SAFE_X_MIN, 3)                                # 6.93
SAFE_CENTER_X = round((SAFE_X_MIN + SAFE_X_MAX) / 2.0, 3)                        # -0.585

# Vertical zones (y in [-8.0, +8.0])
TOP_MARGIN_Y = round(FRAME_HEIGHT / 2.0 - TOP_EXCLUSION_RATIO * FRAME_HEIGHT, 3)  # +6.80

# Top-left fixed channel logo anchor box (strictly below status bar, inside left safe margin)
LOGO_MAX_WIDTH = 1.38
LOGO_ANCHOR_X = round(SAFE_X_MIN + LOGO_MAX_WIDTH / 2.0 + 0.04, 3)               # -3.32
LOGO_ANCHOR_Y = 6.15
LOGO_SAFE_BOX = (
    SAFE_X_MIN,
    round(SAFE_X_MIN + LOGO_MAX_WIDTH + 0.25, 3),
    5.55,
    TOP_MARGIN_Y,
)

# Bottom platform UI exclusion zone (>= 35% of frame height strictly clear)
# -8.0 + 0.35 * 16.0 = -2.40
PLATFORM_UI_EXCLUSION_Y = round(
    -FRAME_HEIGHT / 2.0 + BOTTOM_EXCLUSION_RATIO * FRAME_HEIGHT, 3
)  # -2.40

# Caption zone sits strictly above the 35% bottom platform UI exclusion zone
CAPTION_Y_MIN = -2.38
CAPTION_Y_MAX = -0.58
CAPTION_CENTER_Y = -1.48

# Primary content/hero zone sits strictly below the logo band and above the caption zone
HERO_Y_MIN = -0.45
HERO_Y_MAX = 5.25
HERO_CENTER_Y = 2.40


@dataclass(frozen=True)
class VerticalSafeArea:
    """Immutable safe-area geometry in Manim scene units for 9:16 vertical Shorts."""

    frame_width: float = FRAME_WIDTH
    frame_height: float = FRAME_HEIGHT
    x_min: float = SAFE_X_MIN
    x_max: float = SAFE_X_MAX
    safe_center_x: float = SAFE_CENTER_X
    hero_y_min: float = HERO_Y_MIN
    hero_y_max: float = HERO_Y_MAX
    caption_y_min: float = CAPTION_Y_MIN
    caption_y_max: float = CAPTION_Y_MAX
    platform_ui_y: float = PLATFORM_UI_EXCLUSION_Y
    top_margin_y: float = TOP_MARGIN_Y
    logo_box: tuple[float, float, float, float] = LOGO_SAFE_BOX
    left_margin_ratio: float = LEFT_MARGIN_RATIO
    right_exclusion_ratio: float = RIGHT_EXCLUSION_RATIO
    bottom_exclusion_ratio: float = BOTTOM_EXCLUSION_RATIO
    top_exclusion_ratio: float = TOP_EXCLUSION_RATIO

    @property
    def content_width(self) -> float:
        return round(self.x_max - self.x_min, 3)


SAFE_AREA = VerticalSafeArea()


# ---------------------------------------------------------------------------
# Strict Arabic Typography Scale (>= 42pt enforced programmatically)
# ---------------------------------------------------------------------------
MIN_ARABIC_FONT_SIZE = 42

SHORTS_TYPE = SimpleNamespace(
    hero=64,
    title=54,
    subtitle=48,
    body=44,
    caption=42,
    minimum=MIN_ARABIC_FONT_SIZE,
)


def validate_arabic_font_size(size: float) -> float:
    """Enforce strict minimum Arabic font size >= 42pt for mobile vertical readability."""
    if size < MIN_ARABIC_FONT_SIZE:
        raise ValueError(
            f"Arabic font size {size}pt is below the vertical Shorts minimum "
            f"of {MIN_ARABIC_FONT_SIZE}pt."
        )
    return float(size)


# ---------------------------------------------------------------------------
# Native 9:16 Manim Config Helpers
# ---------------------------------------------------------------------------
def configure_vertical_4k60() -> dict:
    """Configure Manim for native 4K60 9:16 vertical Shorts (2160x3840 @ 60fps)."""
    config.pixel_width = VERTICAL_MASTER_WIDTH
    config.pixel_height = VERTICAL_MASTER_HEIGHT
    config.frame_rate = VERTICAL_MASTER_FPS
    config.frame_width = FRAME_WIDTH
    config.frame_height = FRAME_HEIGHT
    config.background_color = DARK_INDIGO
    return {
        "pixel_width": config.pixel_width,
        "pixel_height": config.pixel_height,
        "frame_rate": config.frame_rate,
        "frame_width": config.frame_width,
        "frame_height": config.frame_height,
        "aspect_ratio": config.pixel_width / config.pixel_height,
        "background_color": DARK_INDIGO,
    }


def configure_vertical_preview(
    width: int = 1080,
    height: int = 1920,
    fps: int = 30,
) -> dict:
    """Configure Manim for fast native 9:16 preview (e.g., 1080x1920 or 540x960)."""
    ratio = width / height
    if abs(ratio - VERTICAL_ASPECT_RATIO) > 1e-3:
        raise ValueError(
            f"Preview resolution {width}x{height} is not 9:16 (got ratio {ratio:.4f})."
        )
    config.pixel_width = width
    config.pixel_height = height
    config.frame_rate = fps
    config.frame_width = FRAME_WIDTH
    config.frame_height = FRAME_HEIGHT
    config.background_color = DARK_INDIGO
    return {
        "pixel_width": config.pixel_width,
        "pixel_height": config.pixel_height,
        "frame_rate": config.frame_rate,
        "frame_width": config.frame_width,
        "frame_height": config.frame_height,
        "aspect_ratio": ratio,
        "background_color": DARK_INDIGO,
    }


# ---------------------------------------------------------------------------
# Canonical WCAG 2.2 AA Contrast & Alpha-Compositing Helpers (via theme.py)
# ---------------------------------------------------------------------------
def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    if len(h) != 6:
        raise ValueError(f"Invalid hex color: {hex_color!r}")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def rgb_to_hex(rgb: Sequence[float]) -> str:
    r, g, b = (max(0, min(255, int(round(float(c))))) for c in rgb[:3])
    return f"#{r:02X}{g:02X}{b:02X}"


def rgb_luminance(rgb: tuple[int, int, int]) -> float:
    """Compute WCAG 2.2 relative luminance using canonical `theme._lin`."""
    r, g, b = rgb
    return (
        0.2126 * _srgb_to_linear(r)
        + 0.7152 * _srgb_to_linear(g)
        + 0.0722 * _srgb_to_linear(b)
    )


def alpha_composite_hex(fg_hex: str, bg_hex: str, alpha: float) -> str:
    """Alpha-composite fg_hex at `alpha` (0..1) over opaque bg_hex (Porter-Duff source-over)."""
    a = max(0.0, min(1.0, float(alpha)))
    fr, fg, fb = hex_to_rgb(fg_hex)
    br, bg, bb = hex_to_rgb(bg_hex)
    return rgb_to_hex((
        a * fr + (1.0 - a) * br,
        a * fg + (1.0 - a) * bg,
        a * fb + (1.0 - a) * bb,
    ))


def contrast_over_frame(
    text_hex: str,
    backing_hex: str,
    backing_opacity: float,
    frame_hex: str = "#FFFFFF",
) -> float:
    """Compute WCAG 2.2 contrast of text_hex on a semi-transparent backing over frame_hex."""
    effective_bg = alpha_composite_hex(backing_hex, frame_hex, backing_opacity)
    return contrast_ratio(text_hex, effective_bg)


def best_text_color(
    bg_hex: str,
    candidates: Iterable[str] = (TEXT, CREAM, DARK_INK),
) -> str:
    """Select highest-contrast text color on bg_hex via canonical `theme.best_text_color`."""
    cands = tuple(candidates)
    if not cands:
        raise ValueError("candidates must be non-empty")
    return _canonical_best_text_color(bg_hex, candidates=cands)


def ensure_contrast(
    fg_hex: str,
    bg_hex: str,
    large: bool = False,
    fallbacks: Iterable[str] = (TEXT, CREAM, DARK_INK),
) -> str:
    """Enforce WCAG 2.2 AA contrast on bg_hex via canonical `theme.ensure_contrast`."""
    return _canonical_ensure_contrast(
        fg_hex, bg_hex, large=large, fallbacks=tuple(fallbacks)
    )


def validate_shorts_palette() -> dict:
    """Validate all core Shorts foreground/background pairs against WCAG 2.2 AA."""
    pairs = [
        ("TEXT", "BG", False),
        ("CREAM", "BG", False),
        ("TEXT_MUTED", "BG", False),
        ("GOLD", "BG", False),
        ("GREEN", "BG", False),
        ("RED", "BG", False),
        ("RED_ACCENT", "BG", False),
        ("BLUE", "BG", False),
        ("TEXT", "SURFACE", False),
        ("CREAM", "SURFACE", False),
        ("TEXT_MUTED", "SURFACE", False),
        ("GOLD", "SURFACE", False),
        ("GREEN", "SURFACE", False),
        ("RED", "SURFACE", False),
        ("RED_ACCENT", "SURFACE", False),
        ("BLUE", "SURFACE", False),
        ("TEXT", "SURFACE_ALT", False),
        ("CREAM", "SURFACE_ALT", False),
        ("TEXT_MUTED", "SURFACE_ALT", False),
        ("GOLD", "SURFACE_ALT", False),
        ("GREEN", "SURFACE_ALT", False),
        ("RED", "SURFACE_ALT", False),
        ("RED_ACCENT", "SURFACE_ALT", False),
        ("BLUE", "SURFACE_ALT", False),
        ("TEXT", "SURFACE_ELEVATED", False),
        ("CREAM", "SURFACE_ELEVATED", False),
        ("TEXT_MUTED", "SURFACE_ELEVATED", False),
        ("GOLD", "SURFACE_ELEVATED", False),
        ("GREEN", "SURFACE_ELEVATED", False),
        ("RED", "SURFACE_ELEVATED", False),
        ("RED_ACCENT", "SURFACE_ELEVATED", False),
        ("BLUE", "SURFACE_ELEVATED", False),
    ]
    report = {}
    failures = []
    for fg_name, bg_name, large in pairs:
        fg_val = getattr(PALETTE, fg_name)
        bg_val = getattr(PALETTE, bg_name)
        ratio = contrast_ratio(fg_val, bg_val)
        report[f"{fg_name}_on_{bg_name}"] = round(ratio, 2)
        if not wcag_ok(fg_val, bg_val, large=large):
            failures.append(f"{fg_name} on {bg_name}: {ratio:.2f}:1")
    if failures:
        raise ValueError("WCAG 2.2 AA palette failures: " + "; ".join(failures))
    return report
