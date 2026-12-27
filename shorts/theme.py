"""Theme, layout tokens, native 9:16 config, and WCAG 2.2 AA contrast for Vertical Shorts.

Self-contained and isolated from landscape modules so parallel work on main never conflicts.
Aligned with Alfarqadi Aliraqi visual identity:
- Dark indigo base (#12002B), brand indigo (#4B0082), gold hero, green correct, red error, blue accent.
- Native 9:16 vertical master: 2160x3840 @ 60fps (frame 9.0 x 16.0, zero cropping/letterboxing).
- Strict minimum Arabic font size >= 42pt enforced programmatically.
- 80% content zone (10% side margins), fixed top-left logo zone, bottom platform UI exclusion zone.
"""
from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace
from typing import Iterable, Tuple

from manim import config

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
RED_ACCENT = "#EF4444"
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
# Native 9:16 Vertical Resolution & Frame Geometry (Zero Cropping / Letterboxing)
# ---------------------------------------------------------------------------
VERTICAL_MASTER_WIDTH = 2160
VERTICAL_MASTER_HEIGHT = 3840
VERTICAL_MASTER_FPS = 60
VERTICAL_ASPECT_RATIO = 9.0 / 16.0  # 0.5625

FRAME_WIDTH = 9.0
FRAME_HEIGHT = 16.0

# 10% side margins -> 80% horizontal content zone
SIDE_MARGIN_RATIO = 0.10
CONTENT_WIDTH = FRAME_WIDTH * (1.0 - 2.0 * SIDE_MARGIN_RATIO)  # 7.20
SAFE_X_MIN = -CONTENT_WIDTH / 2.0  # -3.60
SAFE_X_MAX = CONTENT_WIDTH / 2.0   # +3.60

# Vertical zones (y in [-8.0, +8.0])
TOP_MARGIN_Y = 7.20
# Top-left fixed channel logo anchor box
LOGO_MAX_WIDTH = 1.45
LOGO_ANCHOR_X = SAFE_X_MIN + LOGO_MAX_WIDTH / 2.0  # -2.875
LOGO_ANCHOR_Y = 6.35
LOGO_SAFE_BOX = (SAFE_X_MIN, SAFE_X_MIN + LOGO_MAX_WIDTH + 0.25, 5.65, 7.10)

# Bottom platform UI exclusion zone (YouTube Shorts / TikTok / Reels action rail + metadata)
# Reserve bottom ~18.75% (y < -5.0) strictly clear of captions and cards.
PLATFORM_UI_EXCLUSION_Y = -5.00

# Caption zone sits strictly above the platform UI exclusion zone
CAPTION_Y_MIN = -4.85
CAPTION_Y_MAX = -3.45
CAPTION_CENTER_Y = -4.15

# Primary content/hero zone sits strictly below the logo band and above the caption zone
HERO_Y_MIN = -3.20
HERO_Y_MAX = 5.35
HERO_CENTER_Y = 1.05


@dataclass(frozen=True)
class VerticalSafeArea:
    """Immutable safe-area geometry in Manim scene units for 9:16 vertical Shorts."""

    frame_width: float = FRAME_WIDTH
    frame_height: float = FRAME_HEIGHT
    x_min: float = SAFE_X_MIN
    x_max: float = SAFE_X_MAX
    hero_y_min: float = HERO_Y_MIN
    hero_y_max: float = HERO_Y_MAX
    caption_y_min: float = CAPTION_Y_MIN
    caption_y_max: float = CAPTION_Y_MAX
    platform_ui_y: float = PLATFORM_UI_EXCLUSION_Y
    logo_box: Tuple[float, float, float, float] = LOGO_SAFE_BOX

    @property
    def content_width(self) -> float:
        return self.x_max - self.x_min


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
# Programmatic WCAG 2.2 AA Contrast Enforcement
# ---------------------------------------------------------------------------
def _srgb_to_linear(channel_0_255: float) -> float:
    c = channel_0_255 / 255.0
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    h = hex_color.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    if len(h) != 6:
        raise ValueError(f"Invalid hex color: {hex_color!r}")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def rgb_luminance(rgb: Tuple[int, int, int]) -> float:
    r, g, b = rgb
    return (
        0.2126 * _srgb_to_linear(r)
        + 0.7152 * _srgb_to_linear(g)
        + 0.0722 * _srgb_to_linear(b)
    )


def luminance(hex_color: str) -> float:
    """Compute WCAG 2.2 relative luminance for a #RRGGBB hex string."""
    return rgb_luminance(hex_to_rgb(hex_color))


def contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    """Compute WCAG 2.2 contrast ratio between two hex colors (1.0 to 21.0)."""
    l1, l2 = sorted((luminance(fg_hex), luminance(bg_hex)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def wcag_ok(fg_hex: str, bg_hex: str, large: bool = False) -> bool:
    """Return True if fg_hex on bg_hex meets WCAG 2.2 AA (>= 4.5 normal, >= 3.0 large)."""
    threshold = 3.0 if large else 4.5
    return contrast_ratio(fg_hex, bg_hex) >= threshold


def best_text_color(
    bg_hex: str,
    candidates: Iterable[str] = (TEXT, CREAM, DARK_INK),
) -> str:
    """Select the candidate color with the highest WCAG contrast ratio against bg_hex."""
    cands = tuple(candidates)
    if not cands:
        raise ValueError("candidates must be non-empty")
    return max(cands, key=lambda fg: contrast_ratio(fg, bg_hex))


def ensure_contrast(
    fg_hex: str,
    bg_hex: str,
    large: bool = False,
    fallbacks: Iterable[str] = (TEXT, CREAM, DARK_INK),
) -> str:
    """Return fg_hex if it satisfies WCAG 2.2 AA on bg_hex, else highest-contrast fallback."""
    if wcag_ok(fg_hex, bg_hex, large=large):
        return fg_hex
    return best_text_color(bg_hex, candidates=(fg_hex, *tuple(fallbacks)))


def validate_shorts_palette() -> dict:
    """Validate all core Shorts foreground/background pairs against WCAG 2.2 AA."""
    pairs = [
        ("TEXT", "BG", False),
        ("CREAM", "BG", False),
        ("TEXT_MUTED", "BG", False),
        ("GOLD", "BG", False),
        ("GREEN", "BG", False),
        ("RED", "BG", False),
        ("BLUE", "BG", False),
        ("TEXT", "SURFACE", False),
        ("CREAM", "SURFACE", False),
        ("GOLD", "SURFACE", False),
        ("GREEN", "SURFACE", False),
        ("RED", "SURFACE", False),
        ("BLUE", "SURFACE", False),
        ("TEXT", "SURFACE_ALT", False),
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
