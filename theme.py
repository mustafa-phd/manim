"""Design tokens: colour, type, spacing, motion, safe areas.

Edit this file (only) to re-brand:  from theme import C, SIZE, SP, DUR, EASE, safe_bounds
Contrast WCAG 2.2 AA (4.5:1 text, 3:1 large); data palette Okabe-Ito;
motion IBM Carbon tokens; safe areas SMPTE 80 % / title-safe 80 % / action-safe 93 %.

This module is intentionally headless-safe and can be imported without Manim installed.
"""
from types import SimpleNamespace

_DEFAULT_FRAME_WIDTH = 16.0 * 8.0 / 9.0  # Manim 16:9 default (14.2222...)
_DEFAULT_FRAME_HEIGHT = 8.0


def _get_frame_dimensions(frame_width=None, frame_height=None):
    """Return (frame_width, frame_height) from Manim config when available, else 16:9 defaults."""
    if frame_width is not None and frame_height is not None:
        return float(frame_width), float(frame_height)
    try:
        from manim import config as _manim_config
        w = _manim_config.frame_width if frame_width is None else frame_width
        h = _manim_config.frame_height if frame_height is None else frame_height
        return float(w), float(h)
    except Exception:
        w = _DEFAULT_FRAME_WIDTH if frame_width is None else frame_width
        h = _DEFAULT_FRAME_HEIGHT if frame_height is None else frame_height
        return float(w), float(h)


def _lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(hex_color):
    """WCAG 2.2 relative luminance for a 3- or 6-digit hex colour string."""
    h = str(hex_color).strip().lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    if len(h) != 6:
        raise ValueError(f"Invalid hex colour: {hex_color!r}")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contrast_ratio(fg, bg):
    """WCAG 2.2 contrast ratio between two hex colours (1.0 .. 21.0)."""
    a, b = sorted((luminance(fg), luminance(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)


WCAG_AA_NORMAL = 4.5
WCAG_AA_LARGE = 3.0


def wcag_ok(fg, bg, large=False):
    """Return True if (fg, bg) meets WCAG 2.2 AA (4.5:1 normal text, 3.0:1 large/UI)."""
    return contrast_ratio(fg, bg) >= (WCAG_AA_LARGE if large else WCAG_AA_NORMAL)


INDIGO = "#4B0082"
DARK_INDIGO = "#12002B"
HEADLINE_MAX_WIDTH = 10.4
MIN_FONT_SIZE = 38
SMPTE_SAFE_RATIO = 0.80
FONT = "Noto Kufi Arabic"
AR_FONT = FONT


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
    BG="#12002B",
    INDIGO="#4B0082",
    SURFACE="#241047",
    SURFACE_DEEP="#160836",
    SHADOW="#0B0120",
    INDIGO_SOFT="#5A4A8A",
    TRACK="#8B7AA8",       # chart/gauge tracks & inactive rails (>= 3.0:1 SC 1.4.11 on BG/SURFACE/INDIGO)
    BORDER="#9E8CC0",      # card/badge/panel borders & dividers (>= 3.0:1 SC 1.4.11 on BG/SURFACE/INDIGO)
    TEXT="#FFFFFF",
    TEXT_MUTED="#CFC6E6",
    MUTED="#9A92C4",
    CREAM="#FFF7E6",
    PAPER="#F6E8C8",
    SAND="#D8C9A3",
    BRONZE="#8A7648",
    INK="#12002B",
    ACCENT="#56B4E9",
    SKY_LIGHT="#7DD3FC",
    WARN="#E69F00",
    GOLD="#F0B429",
    GOLD_LIGHT="#FFD166",
    GOLD_DEEP="#8A5A00",
    AMBER_DARK="#3A2A12",
    GOOD="#00B383",        # Okabe-Ito bluish green (tuned for >= 4.5:1 WCAG AA on BG, SURFACE & INDIGO)
    GREEN="#4ADE80",
    TEAL="#2DD4BF",
    TEAL_LIGHT="#7CF7E3",
    TEAL_DEEP="#0B4F4A",
    BAD="#F27B29",         # Okabe-Ito vermillion (tuned for >= 4.5:1 WCAG AA on BG, SURFACE & INDIGO)
    CORAL="#FB7185",
    CORAL_LIGHT="#FFB3C6",
    CRIMSON_DARK="#240618",
    DANGER="#C82333",        # WCAG 2.2 AA danger surface (>= 4.5:1 with TEXT & CREAM)
    DANGER_LIGHT="#FF7080",  # WCAG 2.2 AA danger foreground on BG, SURFACE & INDIGO (>= 4.5:1)
    DANGER_FILL="#C62828",   # WCAG 2.2 AA danger fill (>= 4.5:1 for TEXT/CREAM on top; >= 3.0:1 UI on BG/SURFACE)
    DANGER_DEEP="#922A2A",
    VIOLET="#A78BFA",
    CLAY="#D08C60",
    NAVY_DEEP="#0D1B2E",
    SLATE="#46506B",
    SLATE_LIGHT="#8FA3C8",
    DATA=["#E69F00", "#56B4E9", "#00B383", "#F0E442", "#4AA3FF", "#F27B29", "#DB89B8"],
)

# Core 12 institutional WCAG 2.2 AA foreground/background pairs across dark BG,
# card/badge SURFACE, and brand INDIGO (4.5:1 normal text).
WCAG_PALETTE_PAIRS = (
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
    ("BAD", "SURFACE", False),
    ("TEXT", "INDIGO", False),
)

# Remaining semantic foregrounds on SURFACE and brand INDIGO (>= 4.5:1 SC 1.4.3)
INDIGO_AND_SURFACE_PAIRS = (
    ("GOOD", "SURFACE", False),
    ("TEXT_MUTED", "INDIGO", False),
    ("ACCENT", "INDIGO", False),
    ("WARN", "INDIGO", False),
    ("GOOD", "INDIGO", False),
    ("BAD", "INDIGO", False),
)

# Danger / alert pairs: light text on danger surfaces & bright danger foreground on dark surfaces (>= 4.5:1 SC 1.4.3 & >= 3.0:1 SC 1.4.11)
DANGER_PAIRS = (
    ("TEXT", "DANGER", False),
    ("CREAM", "DANGER", False),
    ("TEXT", "DANGER_DEEP", False),
    ("CREAM", "DANGER_DEEP", False),
    ("TEXT", "DANGER_FILL", False),
    ("CREAM", "DANGER_FILL", False),
    ("DANGER_LIGHT", "BG", False),
    ("DANGER_LIGHT", "SURFACE", False),
    ("DANGER_LIGHT", "INDIGO", False),
    ("DANGER_FILL", "BG", True),
    ("DANGER_FILL", "SURFACE", True),
)

# Non-text graphical UI objects: chart tracks & borders across BG, SURFACE, INDIGO (>= 3.0:1 SC 1.4.11)
UI_PAIRS = (
    ("TRACK", "BG", True),
    ("TRACK", "SURFACE", True),
    ("TRACK", "INDIGO", True),
    ("BORDER", "BG", True),
    ("BORDER", "SURFACE", True),
    ("BORDER", "INDIGO", True),
)

DATA_BACKGROUNDS = ("BG", "SURFACE", "INDIGO")
ALL_WCAG_PAIRS = WCAG_PALETTE_PAIRS + INDIGO_AND_SURFACE_PAIRS + DANGER_PAIRS + UI_PAIRS


def validate_all_wcag_pairs(palette=None):
    """Exhaustively validate all semantic, surface, indigo, non-text UI (>= 3.0:1),
    and data-series (>= 4.5:1) WCAG 2.2 AA pairs using exact 0.04045 sRGB linearization.

    Returns a list of (fg_label, bg_name, ratio, is_large) tuples.
    Raises ValueError listing every failing pair if any check falls below threshold.
    """
    pal = C if palette is None else palette
    results = []
    bad = []
    for f, b, large in ALL_WCAG_PAIRS:
        if not (hasattr(pal, f) and hasattr(pal, b)):
            continue
        fg_hex = getattr(pal, f)
        bg_hex = getattr(pal, b)
        ratio = contrast_ratio(fg_hex, bg_hex)
        results.append((f, b, ratio, large))
        if not wcag_ok(fg_hex, bg_hex, large=large):
            thresh = WCAG_AA_LARGE if large else WCAG_AA_NORMAL
            bad.append(f"{f} on {b}: {ratio:.2f}:1 (< {thresh:.1f}:1)")
    for b in DATA_BACKGROUNDS:
        if not hasattr(pal, b):
            continue
        bg_hex = getattr(pal, b)
        for idx, col in enumerate(getattr(pal, "DATA", ())):
            ratio = contrast_ratio(col, bg_hex)
            label = f"DATA[{idx}]"
            results.append((label, b, ratio, False))
            if not wcag_ok(col, bg_hex, large=False):
                bad.append(f"{label} ({col}) on {b}: {ratio:.2f}:1 (< {WCAG_AA_NORMAL:.1f}:1)")
    if bad:
        raise ValueError("WCAG contrast failures: " + "; ".join(bad))
    return results


def validate_palette(pairs=WCAG_PALETTE_PAIRS, palette=None, exhaustive=True):
    """Validate WCAG 2.2 AA palette pairs and return measured ratios for `pairs`.

    When `exhaustive=True` and `pairs` is the default `WCAG_PALETTE_PAIRS`, also
    exhaustively validates all indigo, surface, non-text UI (>= 3.0:1), and
    data-series (>= 4.5:1) pairs with zero blind spots.
    Raises ValueError if any pair falls below its WCAG 2.2 AA threshold.
    """
    pal = C if palette is None else palette
    results = []
    bad = []
    for f, b, large in pairs:
        fg_hex = getattr(pal, f)
        bg_hex = getattr(pal, b)
        ratio = contrast_ratio(fg_hex, bg_hex)
        results.append((f, b, ratio, large))
        if not wcag_ok(fg_hex, bg_hex, large=large):
            thresh = WCAG_AA_LARGE if large else WCAG_AA_NORMAL
            bad.append(f"{f} on {b}: {ratio:.2f}:1 (< {thresh:.1f}:1)")
    if bad:
        raise ValueError("WCAG contrast failures: " + "; ".join(bad))
    if exhaustive and pairs is WCAG_PALETTE_PAIRS:
        validate_all_wcag_pairs(palette=pal)
    return results


SIZE = SimpleNamespace(display=72, h1=52, h2=40, body=38, caption=38, minimum=MIN_FONT_SIZE)
SIZE_VERTICAL = SimpleNamespace(display=48, h1=40, h2=38, body=38, caption=38, minimum=MIN_FONT_SIZE)
SP = SimpleNamespace(xs=0.125, sm=0.25, md=0.5, lg=1.0, xl=1.5)
DUR = SimpleNamespace(fast_01=0.07, fast_02=0.11, moderate_01=0.15, moderate_02=0.24,
                      slow_01=0.40, slow_02=0.70, enter=0.40, exit=0.24, emphasis=0.70)


def size(frame_width=None, frame_height=None):
    """Type scale for the current frame (vertical frames need compact display caps)."""
    w, h = _get_frame_dimensions(frame_width, frame_height)
    return SIZE_VERTICAL if w < h else SIZE


def cubic_bezier(x1, y1, x2, y2):
    """CSS cubic-bezier easing as a Manim rate function."""
    def bez(a, b, s):
        return 3 * a * s * (1 - s) ** 2 + 3 * b * s ** 2 * (1 - s) + s ** 3

    def rate(t):
        if t <= 0:
            return 0.0
        if t >= 1:
            return 1.0
        lo, hi = 0.0, 1.0
        for _ in range(40):  # bisection: find s with x(s) = t, return y(s)
            mid = (lo + hi) / 2
            if bez(x1, x2, mid) < t:
                lo = mid
            else:
                hi = mid
        return bez(y1, y2, (lo + hi) / 2)
    return rate


EASE = SimpleNamespace(
    standard=cubic_bezier(0.2, 0, 0.38, 0.9), enter=cubic_bezier(0, 0, 0.38, 0.9),
    exit=cubic_bezier(0.2, 0, 1, 0.9), expressive=cubic_bezier(0.4, 0.14, 0.3, 1),
    expressive_enter=cubic_bezier(0, 0, 0.3, 1), emphasized=cubic_bezier(0.2, 0, 0, 1),
)
TITLE_SAFE, ACTION_SAFE = 0.80, 0.93


def safe_bounds(kind="title", frame_width=None, frame_height=None):
    """(x0, x1, y0, y1) scene units: smpte (80 %), title-safe (80 %), or action-safe (93 %)
    landscape; vertical ad safe zone (top 15 %, bottom 35 %, left 4.4 %, right 17.8 %)."""
    w, h = _get_frame_dimensions(frame_width, frame_height)
    if w < h:
        return (-w / 2 + 0.044 * w, w / 2 - 0.178 * w, -h / 2 + 0.35 * h, h / 2 - 0.15 * h)
    if kind == "smpte":
        r = SMPTE_SAFE_RATIO
    elif kind == "title":
        r = TITLE_SAFE
    else:
        r = ACTION_SAFE
    return (-w * r / 2, w * r / 2, -h * r / 2, h * r / 2)


if __name__ == "__main__":
    for f, b, ratio, large in validate_palette():
        tag = "AA-large" if large else "AA-normal"
        print(f"{f:10s} on {b:8s} {ratio:5.2f}:1  [{tag}]")

