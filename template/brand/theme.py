"""Design tokens: the single source of truth for colour, type, spacing, motion and safe areas.

Edit this file (and only this file) to re-brand a project. Everything else imports from it:
    from theme import C, SIZE, SP, DUR, EASE, SAFE_X, SAFE_Y, safe_bounds

Standards behind the numbers (see references/standards.md):
  colour contrast  WCAG 2.2 SC 1.4.3 (4.5:1 text, 3:1 large text) across all 12 palette pairs
  data palette     Okabe-Ito colour-blind-safe set
  motion           IBM Carbon duration tokens and cubic-bezier easing curves
  safe areas       SMPTE 80 % title-safe / 90 % action-safe
"""
from types import SimpleNamespace

try:
    from manim import config
except ImportError:  # pragma: no cover - allows pure-Python tests without Manim installed
    config = SimpleNamespace(frame_width=16.0 / 9.0 * 8.0, frame_height=8.0)


# ---------- colour + WCAG contrast ----------------------------------------------------------
def _lin(c):
    c = c / 255
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def luminance(hex_color):
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contrast_ratio(fg, bg):
    a, b = sorted((luminance(fg), luminance(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def wcag_ok(fg, bg, large=False):
    """WCAG 2.2 AA: 4.5:1 for text, 3:1 for large text (>= 24 px, or >= 18.66 px bold)."""
    return contrast_ratio(fg, bg) >= (3.0 if large else 4.5)


def best_text_color(bg_hex, candidates=("#FFFFFF", "#0B0120")):
    """Pick the candidate text colour with the highest WCAG contrast ratio on bg_hex."""
    return max(candidates, key=lambda fg: contrast_ratio(fg, bg_hex))


def ensure_contrast(fg_hex, bg_hex, large=False, fallbacks=("#FFFFFF", "#FFF7E6", "#0B0120")):
    """Return fg_hex if it satisfies WCAG 2.2 AA on bg_hex (4.5:1 normal, 3.0:1 large),
    otherwise return the highest-contrast fallback colour."""
    if wcag_ok(fg_hex, bg_hex, large=large):
        return fg_hex
    return best_text_color(bg_hex, candidates=(fg_hex, *fallbacks))


INDIGO = "#4B0082"
DARK_INDIGO = "#12002B"
HEADLINE_MAX_WIDTH = 10.4

C = SimpleNamespace(
    BG=DARK_INDIGO,        # dark indigo: the video background
    INDIGO=INDIGO,         # primary brand indigo
    SURFACE="#241047",     # raised panels, cards, caption boxes
    TEXT="#FFFFFF",
    TEXT_MUTED="#CFC6E6",
    ACCENT="#56B4E9",      # Okabe-Ito sky blue
    WARN="#E69F00",        # Okabe-Ito orange
    GOOD="#009E73",        # Okabe-Ito bluish green
    BAD="#E66B14",         # Okabe-Ito vermillion (tuned for >= 4.5:1 WCAG AA on BG & SURFACE)
    # Okabe-Ito: distinguishable under the common colour-vision deficiencies. Use for charts/series.
    DATA=["#E69F00", "#56B4E9", "#009E73", "#F0E442", "#0072B2", "#E66B14", "#CC79A7"],
)

# All 12 foreground x background palette pairs (6 foregrounds x 2 backgrounds)
PALETTE_PAIRS = (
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
)


def validate_palette(palette=None):
    """Raise if any of the 12 foreground/background palette pairs fails WCAG 2.2 AA."""
    pal = C if palette is None else palette
    bad = [
        f"{f} on {b}: {contrast_ratio(getattr(pal, f), getattr(pal, b)):.2f}:1"
        for f, b, large in PALETTE_PAIRS
        if not wcag_ok(getattr(pal, f), getattr(pal, b), large)
    ]
    if bad:
        raise ValueError("WCAG contrast failures: " + "; ".join(bad))


# ---------- typography (Manim font_size) -----------------------------------------------------
FONT = "Noto Kufi Arabic"
AR_FONT = FONT


def require_canonical_font(font=None):
    """Enforce strict Noto Kufi Arabic usage with zero fallback to any other font."""
    if font is None:
        return AR_FONT
    if font != AR_FONT:
        raise ValueError(f"Only {AR_FONT!r} is permitted (zero fallback); got font={font!r}")
    return AR_FONT


SIZE = SimpleNamespace(display=72, h1=52, h2=44, body=40, caption=38, minimum=38)
SIZE_VERTICAL = SimpleNamespace(display=64, h1=54, h2=48, body=44, caption=42, minimum=42)  # 9:16 2160x3840 Shorts >= 42pt


def size():
    """Type scale for the current frame (vertical frames need larger minimums)."""
    return SIZE_VERTICAL if config.frame_width < config.frame_height else SIZE


# ---------- spacing (Manim units, 0.125 grid) ------------------------------------------------
SP = SimpleNamespace(xs=0.125, sm=0.25, md=0.5, lg=1.0, xl=1.5)

# ---------- motion: IBM Carbon duration tokens (seconds) --------------------------------------
DUR = SimpleNamespace(fast_01=0.07, fast_02=0.11, moderate_01=0.15, moderate_02=0.24,
                      slow_01=0.40, slow_02=0.70,
                      enter=0.40, exit=0.24, emphasis=0.70)   # aliases for video: entrance, exit, emphasis


def cubic_bezier(x1, y1, x2, y2):
    """CSS-style cubic-bezier easing as a Manim rate function (progress in [0,1] -> eased progress)."""
    def bez(a, b, s):
        return 3 * a * s * (1 - s) ** 2 + 3 * b * s ** 2 * (1 - s) + s ** 3

    def rate(t):
        if t <= 0:
            return 0.0
        if t >= 1:
            return 1.0
        lo, hi = 0.0, 1.0
        for _ in range(40):                  # bisection: find s with x(s) = t, return y(s)
            mid = (lo + hi) / 2
            if bez(x1, x2, mid) < t:
                lo = mid
            else:
                hi = mid
        return bez(y1, y2, (lo + hi) / 2)
    return rate


EASE = SimpleNamespace(
    standard=cubic_bezier(0.2, 0, 0.38, 0.9),      # Carbon productive: elements that stay on screen
    enter=cubic_bezier(0, 0, 0.38, 0.9),           # Carbon productive entrance
    exit=cubic_bezier(0.2, 0, 1, 0.9),             # Carbon productive exit
    expressive=cubic_bezier(0.4, 0.14, 0.3, 1),    # Carbon expressive: the one big moment per scene
    expressive_enter=cubic_bezier(0, 0, 0.3, 1),
    emphasized=cubic_bezier(0.2, 0, 0, 1),         # Material 3 emphasized
)


# ---------- safe areas -----------------------------------------------------------------------
# 80 % SMPTE title-safe / 90 % action-safe on 16:9 Manim frame (14.2222 x 8.0)
TITLE_SAFE, ACTION_SAFE = 0.80, 0.90
DEFAULT_FRAME_WIDTH = 16.0 / 9.0 * 8.0
DEFAULT_FRAME_HEIGHT = 8.0
SAFE_X = round(DEFAULT_FRAME_WIDTH * TITLE_SAFE / 2.0, 4)   # 5.6889 (80 % of 14.2222)
SAFE_Y = round(DEFAULT_FRAME_HEIGHT * TITLE_SAFE / 2.0, 4)  # 3.2000 (80 % of 8.0)


def safe_bounds(kind="title"):
    """(x0, x1, y0, y1) in scene units. Landscape: SMPTE 80 % title-safe / 90 % action-safe.
    Vertical (Shorts/Reels/TikTok): conservative ad safe zone (top 15 %, bottom 35 %, left 4.4 %, right 17.8 %)."""
    w, h = config.frame_width, config.frame_height
    if w < h:
        return (-w / 2 + 0.044 * w, w / 2 - 0.178 * w, -h / 2 + 0.35 * h, h / 2 - 0.15 * h)
    r = TITLE_SAFE if kind == "title" else ACTION_SAFE
    return (-w * r / 2, w * r / 2, -h * r / 2, h * r / 2)


if __name__ == "__main__":
    validate_palette()
    for f, b, _ in PALETTE_PAIRS:
        print(f"{f:10s} on {b:8s} {contrast_ratio(getattr(C, f), getattr(C, b)):5.2f}:1")
