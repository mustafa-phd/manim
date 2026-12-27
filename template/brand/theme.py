"""Design tokens: the single source of truth for colour, type, spacing, motion and safe areas.

Edit this file (and only this file) to re-brand a project. Everything else imports from it:
    from theme import C, SIZE, SP, DUR, EASE, SAFE_X, SAFE_Y, safe_bounds

Standards behind the numbers (see references/standards.md):
  colour contrast  WCAG 2.2 SC 1.4.3 (4.5:1 text, 3:1 large text) across all 12 palette pairs
  data palette     Okabe-Ito colour-blind-safe set
  motion           IBM Carbon duration tokens and cubic-bezier easing curves
  safe areas       SMPTE 80 % title-safe / 90 % action-safe
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

try:
    from manim import config
except ImportError:  # pragma: no cover - allows pure-Python tests without Manim installed
    config = SimpleNamespace(frame_width=16.0 / 9.0 * 8.0, frame_height=8.0)


# ---------- colour + WCAG contrast ----------------------------------------------------------
WCAG_AA_NORMAL = 4.5
WCAG_AA_LARGE = 3.0


def _lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(hex_color):
    h = str(hex_color).strip().lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    if len(h) != 6:
        raise ValueError(f"Invalid hex colour: {hex_color!r}")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def contrast_ratio(fg, bg):
    a, b = sorted((luminance(fg), luminance(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def wcag_ok(fg, bg, large=False):
    """WCAG 2.2 AA: 4.5:1 for normal text (SC 1.4.3), 3.0:1 for large text / UI graphics (SC 1.4.11)."""
    return contrast_ratio(fg, bg) >= (WCAG_AA_LARGE if large else WCAG_AA_NORMAL)


def best_text_color(bg_hex, candidates=("#FFFFFF", "#0B0120")):
    """Pick the candidate text colour with the highest WCAG contrast ratio on bg_hex."""
    return max(candidates, key=lambda fg: contrast_ratio(fg, bg_hex))


def ensure_contrast(fg_hex, bg_hex, large=False, fallbacks=("#FFFFFF", "#FFF7E6", "#0B0120")):
    """Return fg_hex if it satisfies WCAG 2.2 AA on bg_hex (4.5:1 normal, 3.0:1 large/UI),
    otherwise return the highest-contrast fallback colour."""
    if wcag_ok(fg_hex, bg_hex, large=large):
        return fg_hex
    return best_text_color(bg_hex, candidates=(fg_hex, *fallbacks))


INDIGO = "#4B0082"
DARK_INDIGO = "#12002B"
HEADLINE_MAX_WIDTH = 10.4
MIN_FONT_SIZE = 38
SMPTE_SAFE_RATIO = 0.80

C = SimpleNamespace(
    BG=DARK_INDIGO,          # dark indigo: the video background
    BG_DEEP="#0A0018",
    BG_VOID="#050010",
    INDIGO=INDIGO,           # primary brand indigo
    INDIGO_ACCENT="#5B128C",
    INDIGO_DEEP="#3B0B78",
    SURFACE="#241047",       # raised panels, cards, caption boxes
    SURFACE_ALT="#2C1259",
    SURFACE_ELEVATED="#37196B",
    SURFACE_BADGE="#26104D",
    SURFACE_DEEP="#160836",
    SURFACE_CARD="#110428",
    DIAL_FACE="#150833",
    TRACK_DARK="#2A1254",
    BODY_DARK="#220C48",
    SHADOW="#0B0120",
    INDIGO_SOFT="#5A4A8A",
    TRACK="#8B7AA8",         # chart/gauge tracks & inactive rails (>= 3.0:1 SC 1.4.11 on BG/SURFACE/INDIGO)
    BORDER="#9E8CC0",        # card/badge/panel borders & dividers (>= 3.0:1 SC 1.4.11 on BG/SURFACE/INDIGO)
    TEXT="#FFFFFF",
    TEXT_MUTED="#CFC6E6",
    TEXT_SOFT="#D9D0F2",
    TEXT_LAVENDER="#E6DEFF",
    MUTED="#9A92C4",
    CREAM="#FFF7E6",
    PAPER="#F6E8C8",
    SAND="#D8C9A3",
    BRONZE="#8A7648",
    INK="#12002B",
    ACCENT="#56B4E9",        # Okabe-Ito sky blue
    SKY_LIGHT="#7DD3FC",
    WARN="#E69F00",          # Okabe-Ito orange
    GOLD="#F0B429",
    GOLD_LIGHT="#FFD166",
    GOLD_DEEP="#8A5A00",
    AMBER_DARK="#3A2A12",
    GOOD="#00B383",          # Okabe-Ito bluish green (tuned for >= 4.5:1 WCAG AA on BG, SURFACE & INDIGO)
    GREEN="#4ADE80",
    TEAL="#2DD4BF",
    TEAL_LIGHT="#7CF7E3",
    TEAL_DEEP="#0B4F4A",
    BAD="#F27B29",           # Okabe-Ito vermillion (tuned for >= 4.5:1 WCAG AA on BG, SURFACE & INDIGO)
    CORAL="#FB7185",
    CORAL_LIGHT="#FFB3C6",
    CRIMSON_DARK="#240618",
    DANGER="#C82333",        # WCAG 2.2 AA danger surface (>= 4.5:1 with TEXT & CREAM)
    DANGER_LIGHT="#FF7080",  # WCAG 2.2 AA danger foreground on BG, SURFACE & INDIGO (>= 4.5:1)
    DANGER_FILL="#C62828",   # WCAG 2.2 AA danger fill (>= 4.5:1 for TEXT/CREAM on top; >= 3.0:1 UI on BG/SURFACE)
    DANGER_DEEP="#922A2A",
    RED_ACCENT="#FF8585",    # WCAG 2.2 AA red accent foreground on BG, SURFACE & INDIGO (>= 4.5:1)
    VIOLET="#A78BFA",
    CLAY="#D08C60",
    NAVY_DEEP="#0D1B2E",
    SLATE="#46506B",
    SLATE_LIGHT="#8FA3C8",
    # Okabe-Ito colour-blind-safe series (every series passes >= 4.5:1 on BG, SURFACE & INDIGO)
    DATA=["#E69F00", "#56B4E9", "#00B383", "#F0E442", "#4AA3FF", "#F27B29", "#DB89B8"],
)

# Core 12 foreground x background palette pairs (6 foregrounds x 2 primary surfaces: BG, SURFACE)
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
WCAG_PALETTE_PAIRS = PALETTE_PAIRS

# All 6 semantic foregrounds on brand INDIGO (SC 1.4.3 normal text >= 4.5:1)
INDIGO_PAIRS = (
    ("TEXT", "INDIGO", False),
    ("TEXT_MUTED", "INDIGO", False),
    ("ACCENT", "INDIGO", False),
    ("WARN", "INDIGO", False),
    ("GOOD", "INDIGO", False),
    ("BAD", "INDIGO", False),
)
INDIGO_AND_SURFACE_PAIRS = INDIGO_PAIRS

# Danger & red-accent pairs: light text on danger surfaces & bright danger/red accents on dark surfaces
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
    ("RED_ACCENT", "BG", False),
    ("RED_ACCENT", "SURFACE", False),
    ("RED_ACCENT", "INDIGO", False),
    ("DANGER_FILL", "BG", True),
    ("DANGER_FILL", "SURFACE", True),
)

# Non-text graphical UI objects: chart tracks & borders across BG, SURFACE, INDIGO (SC 1.4.11 >= 3.0:1)
UI_PAIRS = (
    ("TRACK", "BG", True),
    ("TRACK", "SURFACE", True),
    ("TRACK", "INDIGO", True),
    ("BORDER", "BG", True),
    ("BORDER", "SURFACE", True),
    ("BORDER", "INDIGO", True),
)

DATA_BACKGROUNDS = ("BG", "SURFACE", "INDIGO")
ALL_WCAG_PAIRS = PALETTE_PAIRS + INDIGO_PAIRS + DANGER_PAIRS + UI_PAIRS


def validate_all_wcag_pairs(palette=None):
    """Exhaustively validate all semantic, indigo, danger, non-text UI (>= 3.0:1),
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
        if not wcag_ok(fg_hex, bg_hex, large):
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


def validate_palette(palette=None):
    """Exhaustively validate all semantic, indigo, danger, chart track/border, and data-series WCAG 2.2 AA pairs.

    Raises ValueError listing every failing pair if any check falls below WCAG 2.2 AA
    (4.5:1 for normal text & data labels, 3.0:1 for non-text UI graphics).
    """
    return validate_all_wcag_pairs(palette=palette)


# ---------- typography (Manim font_size) -----------------------------------------------------
FONT = "Noto Kufi Arabic"
AR_FONT = FONT
DEFAULT_FONT_MATCH_TIMEOUT = 15
KUFI_FONT_FILE_ENV_VARS = ("MANIM_KUFI_FONT_PATH", "NOTO_KUFI_ARABIC_FONT_PATH")
KUFI_FONT_DIR_ENV_VAR = "MANIM_FONT_DIR"
_KUFI_WEIGHT_FILES = {
    "Thin": "NotoKufiArabic-Thin.ttf",
    "ExtraLight": "NotoKufiArabic-ExtraLight.ttf",
    "Light": "NotoKufiArabic-Light.ttf",
    "Regular": "NotoKufiArabic-Regular.ttf",
    "Medium": "NotoKufiArabic-Medium.ttf",
    "SemiBold": "NotoKufiArabic-SemiBold.ttf",
    "Bold": "NotoKufiArabic-Bold.ttf",
    "ExtraBold": "NotoKufiArabic-ExtraBold.ttf",
    "Black": "NotoKufiArabic-Black.ttf",
}
_VALID_WEIGHT_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,31}$")
_FONT_SUBDIRS = ("", "noto", "NotoKufiArabic", "truetype/noto", "opentype/noto")


def require_canonical_font(font=None):
    """Enforce strict Noto Kufi Arabic usage with zero fallback to any other font."""
    if font is None:
        return AR_FONT
    if font != AR_FONT:
        raise ValueError(f"Only {AR_FONT!r} is permitted (zero fallback); got font={font!r}")
    return AR_FONT


def _is_noto_kufi_filename(path: Path) -> bool:
    """Return True only when the font filename belongs to Noto Kufi Arabic."""
    norm = re.sub(r"[^a-z0-9]", "", path.stem.lower())
    return "notokufiarabic" in norm and path.suffix.lower() in {".ttf", ".otf"}


def _platform_font_dirs(
    platform_name: str | None = None,
    env: dict[str, str] | None = None,
    home: Path | None = None,
) -> list[Path]:
    """Return portable candidate font search directories for Linux, macOS, and Windows."""
    plat = (platform_name or sys.platform).lower()
    environ = os.environ if env is None else env
    home_dir = Path.home() if home is None else Path(home)
    dirs: list[Path] = []

    custom_dirs = environ.get(KUFI_FONT_DIR_ENV_VAR, "").strip()
    if custom_dirs:
        for entry in custom_dirs.split(os.pathsep):
            entry = entry.strip()
            if entry:
                dirs.append(Path(entry))

    if plat.startswith("darwin"):
        dirs.extend([
            home_dir / "Library" / "Fonts",
            Path("/Library/Fonts"),
            Path("/System/Library/Fonts"),
            Path("/System/Library/Fonts/Supplemental"),
        ])
    elif plat.startswith(("win", "cygwin")):
        local_app_data = environ.get("LOCALAPPDATA")
        if local_app_data:
            dirs.append(Path(local_app_data) / "Microsoft" / "Windows" / "Fonts")
        else:
            dirs.append(home_dir / "AppData" / "Local" / "Microsoft" / "Windows" / "Fonts")
        windir = environ.get("WINDIR") or environ.get("SystemRoot") or r"C:\Windows"
        dirs.append(Path(windir) / "Fonts")
    else:
        xdg_data = environ.get("XDG_DATA_HOME", "").strip()
        if xdg_data:
            dirs.append(Path(xdg_data) / "fonts")
        else:
            dirs.append(home_dir / ".local" / "share" / "fonts")
        dirs.extend([
            home_dir / ".fonts",
            Path("/usr/local/share/fonts"),
            Path("/usr/share/fonts"),
        ])

    return dirs


def resolve_kufi_font_path(
    weight: str = "Bold",
    *,
    env: dict[str, str] | None = None,
    platform_name: str | None = None,
    home: Path | None = None,
    which_fn=shutil.which,
    run_fn=None,
    timeout: float = DEFAULT_FONT_MATCH_TIMEOUT,
) -> str:
    """Resolve an installed Noto Kufi Arabic font file path across Linux, macOS, and Windows.

    Resolution order (strictly Noto Kufi Arabic; zero fallback to other fonts):
      1. Explicit file environment override (``MANIM_KUFI_FONT_PATH`` or ``NOTO_KUFI_ARABIC_FONT_PATH``).
      2. Portable platform font directories (``MANIM_FONT_DIR`` + OS user/system font directories).
      3. ``fc-match`` with ``--`` option delimiter and explicit ``timeout=``, verifying exact family match.
    """
    if not isinstance(weight, str) or not _VALID_WEIGHT_RE.match(weight):
        raise ValueError(f"Invalid Noto Kufi Arabic font weight: {weight!r}")

    environ = os.environ if env is None else env
    for env_key in KUFI_FONT_FILE_ENV_VARS:
        raw_override = environ.get(env_key, "")
        if not raw_override:
            continue
        if any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in raw_override):
            raise ValueError(f"Unsafe font path in {env_key}: control characters are forbidden")
        override = raw_override.strip()
        if not override:
            continue
        override_path = Path(override)
        if not override_path.is_file():
            raise FileNotFoundError(f"{env_key} points to missing font file: {override_path}")
        if not _is_noto_kufi_filename(override_path):
            raise ValueError(
                f"{env_key} must point to a {AR_FONT!r} font file (zero fallback); got {override_path.name!r}"
            )
        return str(override_path)

    primary_ttf = _KUFI_WEIGHT_FILES.get(weight, f"NotoKufiArabic-{weight}.ttf")
    primary_otf = primary_ttf[:-4] + ".otf"
    candidate_names = (primary_ttf, primary_otf, "NotoKufiArabic-VariableFont_wght.ttf")

    for base_dir in _platform_font_dirs(platform_name=platform_name, env=environ, home=home):
        for sub in _FONT_SUBDIRS:
            search_dir = base_dir / sub if sub else base_dir
            for fname in candidate_names:
                candidate = search_dir / fname
                if candidate.is_file():
                    return str(candidate)

    if which_fn("fc-match"):
        query = f"{AR_FONT}:style={weight}"
        cmd = ["fc-match", "-f", "%{file}\n%{family}", "--", query]
        if run_fn is not None:
            res = run_fn(cmd, timeout=timeout)
        else:
            res = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=False,
                timeout=timeout,
            )
        lines = [ln.strip() for ln in (getattr(res, "stdout", "") or "").splitlines() if ln.strip()]
        if len(lines) >= 2 and AR_FONT.lower() in lines[1].lower():
            matched_path = Path(lines[0])
            if matched_path.is_file():
                return str(matched_path)

    raise FileNotFoundError(
        f"{AR_FONT} font file ({primary_ttf}) not found via environment override, "
        f"platform font directories, or fontconfig (zero fallback to other fonts)."
    )


SIZE = SimpleNamespace(display=72, h1=52, h2=40, body=38, caption=38, minimum=MIN_FONT_SIZE)
SIZE_VERTICAL = SimpleNamespace(display=64, h1=54, h2=48, body=44, caption=42, minimum=42)  # 9:16 2160x3840 Shorts >= 42pt


def _get_frame_dimensions(frame_width=None, frame_height=None):
    w = config.frame_width if frame_width is None else frame_width
    h = config.frame_height if frame_height is None else frame_height
    return float(w), float(h)


def size(frame_width=None, frame_height=None):
    """Type scale for the current frame (vertical frames need larger minimums)."""
    w, h = _get_frame_dimensions(frame_width, frame_height)
    return SIZE_VERTICAL if w < h else SIZE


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


def safe_bounds(kind="title", frame_width=None, frame_height=None):
    """(x0, x1, y0, y1) in scene units. Landscape: SMPTE 80 % title-safe / 90 % action-safe.
    Vertical (Shorts/Reels/TikTok): conservative ad safe zone (top 15 %, bottom 35 %, left 4.4 %, right 17.8 %)."""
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
    validate_palette()
    for f, b, large in ALL_WCAG_PAIRS:
        tag = "AA-UI" if large else "AA-text"
        print(f"{f:10s} on {b:8s} {contrast_ratio(getattr(C, f), getattr(C, b)):5.2f}:1  [{tag}]")
    for b in DATA_BACKGROUNDS:
        for idx, col in enumerate(C.DATA):
            print(f"DATA[{idx}]   on {b:8s} {contrast_ratio(col, getattr(C, b)):5.2f}:1  [AA-text]")
