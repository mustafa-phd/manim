"""Design tokens: the single source of truth for colour, type, spacing, motion and safe areas.

Edit this file (and only this file) to re-brand a project. Everything else imports from it:
    from theme import C, SIZE, SP, DUR, EASE, safe_bounds

Standards behind the numbers (see references/standards.md):
  colour contrast  WCAG 2.2 SC 1.4.3 (4.5:1 text, 3:1 large text)
  data palette     Okabe-Ito colour-blind-safe set
  motion           IBM Carbon duration tokens and cubic-bezier easing curves
  safe areas       SMPTE ST 2046-1 / EBU R 95: title-safe 90 %, action-safe 93 %
"""
from types import SimpleNamespace

from manim import config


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


C = SimpleNamespace(
    BG="#12002B",          # dark indigo: the video background
    INDIGO="#4B0082",      # primary brand indigo
    SURFACE="#241047",     # raised panels, cards, caption boxes
    TEXT="#FFFFFF",
    TEXT_MUTED="#CFC6E6",
    ACCENT="#56B4E9",      # Okabe-Ito sky blue
    WARN="#E69F00",        # Okabe-Ito orange
    GOOD="#009E73",        # Okabe-Ito bluish green
    BAD="#D55E00",         # Okabe-Ito vermillion
    # Okabe-Ito: distinguishable under the common colour-vision deficiencies. Use for charts/series.
    DATA=["#E69F00", "#56B4E9", "#009E73", "#F0E442", "#0072B2", "#D55E00", "#CC79A7"],
)


def validate_palette():
    """Raise if a text colour fails WCAG AA on the background it is meant for."""
    pairs = [("TEXT", "BG", False), ("TEXT_MUTED", "BG", False), ("ACCENT", "BG", False),
             ("WARN", "BG", False), ("GOOD", "BG", True), ("TEXT", "SURFACE", False)]
    bad = [f"{f} on {b}: {contrast_ratio(getattr(C, f), getattr(C, b)):.2f}:1"
           for f, b, large in pairs if not wcag_ok(getattr(C, f), getattr(C, b), large)]
    if bad:
        raise ValueError("WCAG contrast failures: " + "; ".join(bad))


# ---------- typography (Manim font_size) -----------------------------------------------------
FONT = "Noto Kufi Arabic"
AR_FONT = FONT
SIZE = SimpleNamespace(display=72, h1=52, h2=40, body=32, caption=24, minimum=18)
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
TITLE_SAFE, ACTION_SAFE = 0.90, 0.93


def safe_bounds(kind="title"):
    """(x0, x1, y0, y1) in scene units. Landscape: SMPTE title-safe 90 % / action-safe 93 %.
    Vertical (Shorts/Reels/TikTok): conservative ad safe zone (top 15 %, bottom 35 %, left 4.4 %, right 17.8 %)."""
    w, h = config.frame_width, config.frame_height
    if w < h:
        return (-w / 2 + 0.044 * w, w / 2 - 0.178 * w, -h / 2 + 0.35 * h, h / 2 - 0.15 * h)
    r = TITLE_SAFE if kind == "title" else ACTION_SAFE
    return (-w * r / 2, w * r / 2, -h * r / 2, h * r / 2)


if __name__ == "__main__":
    validate_palette()
    for f, b in [("TEXT", "BG"), ("TEXT_MUTED", "BG"), ("ACCENT", "BG"), ("WARN", "BG"), ("GOOD", "BG"), ("TEXT", "SURFACE")]:
        print(f"{f:10s} on {b:8s} {contrast_ratio(getattr(C, f), getattr(C, b)):5.2f}:1")
