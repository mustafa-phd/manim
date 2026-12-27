"""Vertical 9:16 Shorts theme (2160x3840 @ 60fps master, 1080x1920 preview).

Enforces:
  - Minimum Shorts font size of **42 pt** (``MIN_FONT_SIZE = 42``) for mobile readability.
  - 9:16 Manim world frame ``4.5 x 8.0`` units so pixel resolution never letterboxes.
  - Conservative Shorts/Reels/TikTok platform-UI safe margins:
    top 15 %, bottom 35 %, left 4.4 %, right 17.8 %.
  - WCAG 2.2 AA contrast validation (4.5:1 normal text, 3.0:1 large text).
"""
from __future__ import annotations

from types import SimpleNamespace

PIXEL_WIDTH_4K = 2160
PIXEL_HEIGHT_4K = 3840
PIXEL_WIDTH_PREVIEW = 1080
PIXEL_HEIGHT_PREVIEW = 1920
FPS_MASTER = 60

FRAME_WIDTH = 4.5
FRAME_HEIGHT = 8.0

# Platform UI safe margins (fraction of frame width/height)
SAFE_MARGIN_TOP = 0.15
SAFE_MARGIN_BOTTOM = 0.35
SAFE_MARGIN_LEFT = 0.044
SAFE_MARGIN_RIGHT = 0.178

FONT = "Noto Kufi Arabic"
AR_FONT = FONT
MIN_FONT_SIZE = 42

SIZE_VERTICAL = SimpleNamespace(
    display=64,
    h1=54,
    h2=48,
    body=44,
    caption=42,
    minimum=MIN_FONT_SIZE,
)

SP_VERTICAL = SimpleNamespace(xs=0.125, sm=0.25, md=0.40, lg=0.75, xl=1.25)

C_VERTICAL = SimpleNamespace(
    BG="#12002B",
    INDIGO="#4B0082",
    SURFACE="#241047",
    TRACK="#8B7AA8",
    BORDER="#9E8CC0",
    TEXT="#FFFFFF",
    TEXT_MUTED="#CFC6E6",
    ACCENT="#56B4E9",
    WARN="#E69F00",
    GOOD="#00B383",
    BAD="#F27B29",
    DATA=["#E69F00", "#56B4E9", "#00B383", "#F0E442", "#4AA3FF", "#F27B29", "#DB89B8"],
)


def _lin(c: int) -> float:
    v = c / 255.0
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def luminance(hex_color: str) -> float:
    h = str(hex_color).lstrip("#")[:6]
    r, g, b = (int(h[i : i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contrast_ratio(fg: str, bg: str) -> float:
    hi, lo = sorted((luminance(fg), luminance(bg)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def wcag_ok(fg: str, bg: str, large: bool = False) -> bool:
    return contrast_ratio(fg, bg) >= (3.0 if large else 4.5)


def best_text_color(bg_hex: str, candidates: tuple[str, ...] = ("#FFFFFF", "#0B0120")) -> str:
    return max(candidates, key=lambda fg: contrast_ratio(fg, bg_hex))


def ensure_contrast(
    fg_hex: str,
    bg_hex: str,
    large: bool = False,
    fallbacks: tuple[str, ...] = ("#FFFFFF", "#FFF7E6", "#0B0120"),
) -> str:
    if wcag_ok(fg_hex, bg_hex, large=large):
        return fg_hex
    return best_text_color(bg_hex, candidates=(fg_hex, *fallbacks))


def enforce_vertical_font_size(font_size: float) -> float:
    """Clamp or validate a vertical Shorts font size so it never drops below ``MIN_FONT_SIZE`` (42 pt)."""
    return max(float(font_size), float(MIN_FONT_SIZE))


def vertical_safe_bounds(
    frame_width: float = FRAME_WIDTH,
    frame_height: float = FRAME_HEIGHT,
    top: float = SAFE_MARGIN_TOP,
    bottom: float = SAFE_MARGIN_BOTTOM,
    left: float = SAFE_MARGIN_LEFT,
    right: float = SAFE_MARGIN_RIGHT,
) -> tuple[float, float, float, float]:
    """Return ``(x0, x1, y0, y1)`` in scene units inside the 9:16 Shorts platform-UI safe zone."""
    x0 = -frame_width / 2.0 + left * frame_width
    x1 = frame_width / 2.0 - right * frame_width
    y0 = -frame_height / 2.0 + bottom * frame_height
    y1 = frame_height / 2.0 - top * frame_height
    return (x0, x1, y0, y1)


def configure_vertical_scene(cfg=None, master_4k: bool = False) -> None:
    """Configure Manim ``config`` for 9:16 vertical rendering without overriding an explicit vertical CLI ``-r``."""
    if cfg is None:
        from manim import config as cfg
    # Respect explicit vertical CLI dimensions (e.g. `manim -r 2160,3840`), otherwise apply default
    if getattr(cfg, "pixel_width", 1920) >= getattr(cfg, "pixel_height", 1080):
        if master_4k:
            cfg.pixel_width, cfg.pixel_height = PIXEL_WIDTH_4K, PIXEL_HEIGHT_4K
            cfg.frame_rate = FPS_MASTER
        else:
            cfg.pixel_width, cfg.pixel_height = PIXEL_WIDTH_PREVIEW, PIXEL_HEIGHT_PREVIEW
    cfg.frame_width = FRAME_WIDTH
    cfg.frame_height = FRAME_HEIGHT
    cfg.background_color = C_VERTICAL.BG


def validate_vertical_theme() -> None:
    """Exhaustively validate all WCAG 2.2 AA palette pairs (BG, SURFACE, INDIGO, UI tracks/borders, DATA) and >= 42 pt vertical Shorts type scale."""
    pairs = [
        ("TEXT", "BG", False),
        ("TEXT_MUTED", "BG", False),
        ("ACCENT", "BG", False),
        ("WARN", "BG", False),
        ("GOOD", "BG", False),
        ("BAD", "BG", False),
        ("TEXT", "SURFACE", False),
        ("TEXT_MUTED", "SURFACE", False),
        ("ACCENT", "SURFACE", False),
        ("WARN", "SURFACE", False),
        ("GOOD", "SURFACE", False),
        ("BAD", "SURFACE", False),
        ("TEXT", "INDIGO", False),
        ("TEXT_MUTED", "INDIGO", False),
        ("ACCENT", "INDIGO", False),
        ("WARN", "INDIGO", False),
        ("GOOD", "INDIGO", False),
        ("BAD", "INDIGO", False),
        ("TRACK", "BG", True),
        ("TRACK", "SURFACE", True),
        ("TRACK", "INDIGO", True),
        ("BORDER", "BG", True),
        ("BORDER", "SURFACE", True),
        ("BORDER", "INDIGO", True),
    ]
    bad = [
        f"{f} on {b}: {contrast_ratio(getattr(C_VERTICAL, f), getattr(C_VERTICAL, b)):.2f}:1"
        for f, b, large in pairs
        if not wcag_ok(getattr(C_VERTICAL, f), getattr(C_VERTICAL, b), large)
    ]
    for b in ("BG", "SURFACE", "INDIGO"):
        bg_hex = getattr(C_VERTICAL, b)
        for idx, col in enumerate(C_VERTICAL.DATA):
            if not wcag_ok(col, bg_hex, large=False):
                bad.append(f"DATA[{idx}] ({col}) on {b}: {contrast_ratio(col, bg_hex):.2f}:1")
    if bad:
        raise ValueError("Vertical theme WCAG contrast failures: " + "; ".join(bad))
    for name, val in vars(SIZE_VERTICAL).items():
        if val < MIN_FONT_SIZE:
            raise ValueError(f"SIZE_VERTICAL.{name} = {val} < MIN_FONT_SIZE ({MIN_FONT_SIZE})")
