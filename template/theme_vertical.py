"""Vertical 9:16 Shorts theme (2160x3840 @ 60fps master, 1080x1920 preview).

Enforces:
  - Minimum Shorts font size of **42 pt** (``MIN_FONT_SIZE = 42``) for mobile readability.
  - 9:16 Manim world frame ``4.5 x 8.0`` units so pixel resolution never letterboxes.
  - Conservative Shorts/Reels/TikTok platform-UI safe margins:
    top 15 %, bottom 35 %, left 4.4 %, right 17.8 %.
  - WCAG 2.2 AA contrast validation (4.5:1 normal text, 3.0:1 large text).
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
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

# ---------- WCAG 2.2 AA contrast helpers & palette (single source of truth in brand/theme.py; sRGB 0.04045) ---
def _load_canonical_theme():
    brand_theme = Path(__file__).resolve().parent / "brand" / "theme.py"
    for mod_name in ("theme", "brand.theme", "_template_brand_theme"):
        mod = sys.modules.get(mod_name)
        mod_file = getattr(mod, "__file__", None)
        if mod_file and Path(mod_file).resolve() == brand_theme:
            return mod
    brand_dir = brand_theme.parent.resolve()
    if any(Path(p).resolve() == brand_dir for p in sys.path if p):
        try:
            import theme as mod

            if getattr(mod, "__file__", None) and Path(mod.__file__).resolve() == brand_theme:
                return mod
        except ImportError:
            pass
    spec = importlib.util.spec_from_file_location("_template_brand_theme", brand_theme)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_template_brand_theme"] = mod
    spec.loader.exec_module(mod)
    return mod


_THEME = _load_canonical_theme()
_lin = _THEME._lin
luminance = _THEME.luminance
contrast_ratio = _THEME.contrast_ratio
wcag_ok = _THEME.wcag_ok
best_text_color = _THEME.best_text_color
ensure_contrast = _THEME.ensure_contrast
validate_palette = _THEME.validate_palette
validate_all_wcag_pairs = _THEME.validate_all_wcag_pairs

FONT = _THEME.FONT
AR_FONT = _THEME.AR_FONT
MIN_FONT_SIZE = _THEME.SIZE_VERTICAL.minimum

SIZE_VERTICAL = SimpleNamespace(**vars(_THEME.SIZE_VERTICAL))

SP_VERTICAL = SimpleNamespace(xs=0.125, sm=0.25, md=0.40, lg=0.75, xl=1.25)

# Mirror all canonical brand/theme.py colour tokens without duplicating raw hex literals
C_VERTICAL = SimpleNamespace(
    **{k: (list(v) if isinstance(v, list) else v) for k, v in vars(_THEME.C).items()}
)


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
    """Exhaustively validate all WCAG 2.2 AA palette pairs (via brand/theme.py) and >= 42 pt vertical Shorts type scale."""
    try:
        validate_palette(C_VERTICAL)
    except ValueError as exc:
        raise ValueError(f"Vertical theme {exc}") from exc
    for name, val in vars(SIZE_VERTICAL).items():
        if val < MIN_FONT_SIZE:
            raise ValueError(f"SIZE_VERTICAL.{name} = {val} < MIN_FONT_SIZE ({MIN_FONT_SIZE})")
