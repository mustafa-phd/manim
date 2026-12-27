"""Thin delegation wrapper for studio design tokens and WCAG 2.2 AA helpers.

Delegates all canonical palette, WCAG 2.2 AA contrast (exact 0.04045 sRGB
linearization), typography scale, spacing, motion, and SMPTE safe-area tokens
to ``components.tokens`` so the starter template never drifts from production.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

from components.tokens import (
    ALL_WCAG_PAIRS,
    AR_FONT,
    C,
    DANGER_PAIRS,
    DARK_INDIGO,
    DATA_BACKGROUNDS,
    DUR,
    FONT,
    HEADLINE_MAX_WIDTH,
    INDIGO,
    INDIGO_AND_SURFACE_PAIRS,
    MIN_FONT_SIZE,
    SIZE,
    SMPTE_SAFE_RATIO,
    SP,
    UI_PAIRS,
    WCAG_AA_LARGE,
    WCAG_AA_NORMAL,
    WCAG_PALETTE_PAIRS,
    _DEFAULT_FRAME_HEIGHT as DEFAULT_FRAME_HEIGHT,
    _DEFAULT_FRAME_WIDTH as DEFAULT_FRAME_WIDTH,
    _get_frame_dimensions,  # noqa: F401
    _lin,  # noqa: F401
    best_text_color,
    contrast_ratio,
    ensure_contrast,
    luminance,
    safe_bounds,
    size,
    validate_all_wcag_pairs,
    wcag_ok,
)


def cubic_bezier(x1: float, y1: float, x2: float, y2: float):
    """CSS cubic-bezier easing as a Manim rate function using Newton-Raphson with bisection fallback."""
    cx = 3.0 * x1
    bx = 3.0 * (x2 - x1) - cx
    ax = 1.0 - cx - bx
    ax3 = 3.0 * ax
    bx2 = 2.0 * bx

    cy = 3.0 * y1
    by = 3.0 * (y2 - y1) - cy
    ay = 1.0 - cy - by

    is_linear = (x1 == y1 and x2 == y2 and 0.0 <= x1 <= 1.0 and 0.0 <= x2 <= 1.0)

    def rate(t: float) -> float:
        if t <= 0.0:
            return 0.0
        if t >= 1.0:
            return 1.0
        if is_linear:
            return float(t)

        tf = float(t)
        lo = 0.0
        hi = 1.0
        s = tf
        for _ in range(8):
            err = ((ax * s + bx) * s + cx) * s - tf
            if -1e-9 <= err <= 1e-9:
                return ((ay * s + by) * s + cy) * s
            if err < 0.0:
                lo = s
            else:
                hi = s
            dx = (ax3 * s + bx2) * s + cx
            if dx > 1e-6:
                s_next = s - err / dx
                if lo < s_next < hi:
                    s = s_next
                    continue
            s = 0.5 * (lo + hi)

        # Bisection fallback on the already-narrowed [lo, hi] bracket
        for _ in range(32):
            if hi - lo <= 1e-9:
                break
            s = 0.5 * (lo + hi)
            if (((ax * s + bx) * s + cx) * s) < tf:
                lo = s
            else:
                hi = s
        s = 0.5 * (lo + hi)
        return ((ay * s + by) * s + cy) * s

    return rate


EASE = SimpleNamespace(
    standard=cubic_bezier(0.2, 0, 0.38, 0.9),
    enter=cubic_bezier(0, 0, 0.38, 0.9),
    exit=cubic_bezier(0.2, 0, 1, 0.9),
    expressive=cubic_bezier(0.4, 0.14, 0.3, 1),
    expressive_enter=cubic_bezier(0, 0, 0.3, 1),
    emphasized=cubic_bezier(0.2, 0, 0, 1),
)

__all__ = [
    "ALL_WCAG_PAIRS",
    "AR_FONT",
    "C",
    "DANGER_PAIRS",
    "DARK_INDIGO",
    "DATA_BACKGROUNDS",
    "DEFAULT_FONT_MATCH_TIMEOUT",
    "DEFAULT_FRAME_HEIGHT",
    "DEFAULT_FRAME_WIDTH",
    "DUR",
    "EASE",
    "FONT",
    "HEADLINE_MAX_WIDTH",
    "INDIGO",
    "INDIGO_AND_SURFACE_PAIRS",
    "INDIGO_PAIRS",
    "KUFI_FONT_DIR_ENV_VAR",
    "KUFI_FONT_FILE_ENV_VARS",
    "MIN_FONT_SIZE",
    "PALETTE_PAIRS",
    "SAFE_X",
    "SAFE_Y",
    "SIZE",
    "SMPTE_SAFE_RATIO",
    "SP",
    "UI_PAIRS",
    "WCAG_AA_LARGE",
    "WCAG_AA_NORMAL",
    "WCAG_PALETTE_PAIRS",
    "best_text_color",
    "contrast_ratio",
    "cubic_bezier",
    "ensure_contrast",
    "luminance",
    "require_canonical_font",
    "resolve_kufi_font_path",
    "safe_bounds",
    "size",
    "validate_all_wcag_pairs",
    "validate_palette",
    "wcag_ok",
]


def validate_palette(palette=None):
    """Exhaustively validate all WCAG 2.2 AA palette pairs (delegates to components.tokens)."""
    return validate_all_wcag_pairs(palette=palette)

PALETTE_PAIRS = WCAG_PALETTE_PAIRS
INDIGO_PAIRS = INDIGO_AND_SURFACE_PAIRS

TITLE_SAFE = 0.80
ACTION_SAFE = 0.90
SAFE_X = round(DEFAULT_FRAME_WIDTH * TITLE_SAFE / 2.0, 4)
SAFE_Y = round(DEFAULT_FRAME_HEIGHT * TITLE_SAFE / 2.0, 4)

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
    """Resolve an installed Noto Kufi Arabic font file path across Linux, macOS, and Windows."""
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


if __name__ == "__main__":
    validate_palette()
    for f, b, large in ALL_WCAG_PAIRS:
        tag = "AA-UI" if large else "AA-text"
        print(f"{f:10s} on {b:8s} {contrast_ratio(getattr(C, f), getattr(C, b)):5.2f}:1  [{tag}]")
    for b in DATA_BACKGROUNDS:
        for idx, col in enumerate(C.DATA):
            print(f"DATA[{idx}]   on {b:8s} {contrast_ratio(col, getattr(C, b)):5.2f}:1  [AA-text]")
