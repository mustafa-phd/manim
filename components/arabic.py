"""Canonical Arabic text rendering & Noto Kufi Arabic font resolution.

Hosts both:
  1. Headless-safe PIL/fontconfig Noto Kufi Arabic font resolvers
     (`resolve_kufi_font_path`, `load_kufi_pil_font`) — importing this module
     does NOT eagerly import `manim` or `numpy`.
  2. Manim Arabic helpers (`ar`, `WriteRTL`, `write_rtl`, `PopIn`, `pop_in`,
     `shift_glyph_subpath`, `_lines`) loaded on demand when first accessed.

Re-exported at root by `arabic_text.py` for 100% backward compatibility.
"""
from __future__ import annotations

import os
import re
import shutil
import struct
import subprocess as subprocess
import sys
import unicodedata
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from xml.sax.saxutils import escape

from components.tokens import (
    AR_FONT,
    C,
    MIN_FONT_SIZE,
    SAFE_CONTENT_WIDTH,
    SIZE,
    TYPOGRAPHY_WEIGHTS,
    LayoutOverflowError,
    boxes_overlap,
    fit as _fit_mob,
    set_effective_font_size,
)
from pipeline.common import run_subprocess

DEFAULT_FONT_MATCH_TIMEOUT = 15
_VALID_FONT_WEIGHT_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{0,31}$")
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
_FONT_SUBDIRS = ("", "truetype/noto", "opentype/noto", "noto")
_KUFI_MIN_BOLD_WEIGHT_CLASS = 700
_KUFI_BOLD_WEIGHT_NAMES = frozenset({"Bold", "ExtraBold", "Black"})
_KUFI_BOLD_FALLBACK_CHAIN: dict[str, tuple[str, ...]] = {
    "Black": ("Black", "ExtraBold", "Bold"),
    "ExtraBold": ("ExtraBold", "Bold"),
    "Bold": ("Bold",),
}
_KUFI_NON_BOLD_STEM_TOKENS = ("thin", "extralight", "light", "regular", "medium", "semibold")
_SFNT_MAGIC = (b"\x00\x01\x00\x00", b"OTTO", b"true", b"typ1")


# Required alias for frozen pipeline/brand_assets.py
def inspect_sfnt_weight(font_path: Path) -> tuple[int | None, bool]:
    """Read OS/2 ``usWeightClass`` and variable-font ``fvar`` presence using pure stdlib.

    Returns ``(us_weight_class, is_variable)``. Non-SFNT files (e.g. unit-test stubs)
    return ``(None, False)``.
    """
    try:
        with font_path.open("rb") as fh:
            header = fh.read(12)
            if len(header) < 12 or header[:4] not in _SFNT_MAGIC:
                return None, False
            num_tables = struct.unpack(">H", header[4:6])[0]
            directory = fh.read(num_tables * 16)
            if len(directory) < num_tables * 16:
                return None, False
            is_variable = False
            os2_offset: int | None = None
            os2_length = 0
            for idx in range(num_tables):
                rec = directory[idx * 16 : (idx + 1) * 16]
                tag = rec[:4]
                if tag == b"fvar":
                    is_variable = True
                elif tag == b"OS/2":
                    os2_offset, os2_length = struct.unpack(">II", rec[8:16])
            us_weight: int | None = None
            if os2_offset is not None and os2_length >= 6:
                fh.seek(os2_offset + 4)
                raw_w = fh.read(2)
                if len(raw_w) == 2:
                    us_weight = struct.unpack(">H", raw_w)[0]
            return us_weight, is_variable
    except OSError:
        return None, False


def _is_acceptable_kufi_weight(font_path: Path, requested_weight: str) -> bool:
    """Return False when a static font resolved for Bold/ExtraBold/Black is thinner than Bold (< 700)."""
    if requested_weight not in _KUFI_BOLD_WEIGHT_NAMES:
        return True
    us_weight, is_variable = inspect_sfnt_weight(font_path)
    if is_variable:
        return True
    if us_weight is not None:
        return us_weight >= _KUFI_MIN_BOLD_WEIGHT_CLASS
    # Non-SFNT stub (e.g. unit test placeholder): reject obviously non-bold filenames.
    stem_tokens = re.sub(r"[^a-z0-9]+", " ", font_path.stem.lower()).split()
    return not any(tok in _KUFI_NON_BOLD_STEM_TOKENS for tok in stem_tokens)


def _safe_home_dir() -> Path | None:
    """Return ``Path.home()`` or ``None`` when the home directory cannot be resolved."""
    try:
        return Path.home()
    except (RuntimeError, KeyError, OSError):
        return None


def _portable_font_dirs() -> list[Path]:
    """Return portable candidate font search directories across Linux, macOS, and Windows."""
    dirs: list[Path] = []
    custom_dirs = os.environ.get("NOTO_KUFI_FONT_DIR", "").strip()
    if custom_dirs:
        for entry in custom_dirs.split(os.pathsep):
            entry = entry.strip()
            if entry:
                dirs.append(Path(entry))

    dirs.append(Path(__file__).resolve().parent.parent / "assets" / "fonts")

    home = _safe_home_dir()
    plat = sys.platform.lower()
    if plat.startswith("darwin"):
        if home is not None:
            dirs.append(home / "Library" / "Fonts")
        dirs.extend([
            Path("/Library/Fonts"),
            Path("/System/Library/Fonts"),
            Path("/System/Library/Fonts/Supplemental"),
        ])
    elif plat.startswith(("win", "cygwin")):
        local_app_data = os.environ.get("LOCALAPPDATA", "").strip()
        if local_app_data:
            dirs.append(Path(local_app_data) / "Microsoft" / "Windows" / "Fonts")
        elif home is not None:
            dirs.append(home / "AppData" / "Local" / "Microsoft" / "Windows" / "Fonts")
        windir = os.environ.get("WINDIR") or os.environ.get("SystemRoot") or r"C:\Windows"
        dirs.append(Path(windir) / "Fonts")
    else:
        xdg_data = os.environ.get("XDG_DATA_HOME", "").strip()
        if xdg_data:
            dirs.append(Path(xdg_data) / "fonts")
        elif home is not None:
            dirs.append(home / ".local" / "share" / "fonts")
        if home is not None:
            dirs.append(home / ".fonts")
        dirs.extend([
            Path("/usr/share/fonts"),
            Path("/usr/local/share/fonts"),
        ])
    return dirs


@lru_cache(maxsize=32)
def resolve_kufi_font_path(weight: str = "Bold") -> str:
    """Resolve an installed Noto Kufi Arabic font file path portably (never falls back to other fonts)."""
    if not isinstance(weight, str) or not _VALID_FONT_WEIGHT_RE.match(weight):
        raise ValueError(f"Invalid Noto Kufi Arabic font weight: {weight!r}")

    override = os.environ.get("NOTO_KUFI_FONT_PATH", "").strip()
    if override:
        if any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in override):
            raise ValueError("Unsafe NOTO_KUFI_FONT_PATH: control characters are forbidden")
        override_path = Path(override)
        if not override_path.is_file():
            raise FileNotFoundError(f"NOTO_KUFI_FONT_PATH points to missing font file: {override_path}")
        if "notokufiarabic" not in re.sub(r"[^a-z0-9]", "", override_path.stem.lower()):
            raise ValueError(f"NOTO_KUFI_FONT_PATH must point to {AR_FONT!r}; got {override_path.name!r}")
        if not _is_acceptable_kufi_weight(override_path, weight):
            us_weight, _ = inspect_sfnt_weight(override_path)
            detail = (
                f"usWeightClass={us_weight} < {_KUFI_MIN_BOLD_WEIGHT_CLASS}"
                if us_weight is not None
                else f"non-bold filename {override_path.name!r}"
            )
            raise ValueError(
                f"NOTO_KUFI_FONT_PATH ({override_path.name!r}) does not meet requested weight {weight!r} ({detail})"
            )
        return str(override_path)

    fname = _KUFI_WEIGHT_FILES.get(weight, f"NotoKufiArabic-{weight}.ttf")
    weight_chain = _KUFI_BOLD_FALLBACK_CHAIN.get(weight, (weight,))
    font_dirs = _portable_font_dirs()

    # 1. Search static weight files in descending preference order (e.g. Black -> ExtraBold -> Bold)
    for cand_weight in weight_chain:
        cand_fname = _KUFI_WEIGHT_FILES.get(cand_weight, f"NotoKufiArabic-{cand_weight}.ttf")
        static_names = (cand_fname, cand_fname[:-4] + ".otf")
        for base_dir in font_dirs:
            for sub in _FONT_SUBDIRS:
                search_dir = base_dir / sub if sub else base_dir
                for cand_name in static_names:
                    p = search_dir / cand_name
                    if p.is_file() and _is_acceptable_kufi_weight(p, weight):
                        return str(p)

    # 2. Fall back to VariableFont_wght.ttf if installed (can be instanced to the exact requested weight)
    for base_dir in font_dirs:
        for sub in _FONT_SUBDIRS:
            search_dir = base_dir / sub if sub else base_dir
            var_p = search_dir / "NotoKufiArabic-VariableFont_wght.ttf"
            if var_p.is_file():
                return str(var_p)

    # 3. Fontconfig fallback: try each weight in chain, rejecting static fonts thinner than Bold (< 700)
    if shutil.which("fc-match"):
        for cand_weight in weight_chain:
            query = f"{AR_FONT}:style={cand_weight}"
            res = run_subprocess(
                ["fc-match", "-f", "%{file}\n%{family}", "--", query],
                check=False,
                timeout=DEFAULT_FONT_MATCH_TIMEOUT,
            )
            lines = [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]
            if len(lines) >= 2 and AR_FONT.lower() in lines[1].lower():
                matched_path = Path(lines[0])
                if matched_path.is_file() and _is_acceptable_kufi_weight(matched_path, weight):
                    return lines[0]
    raise FileNotFoundError(
        f"Noto Kufi Arabic font file ({fname}) meeting weight {weight!r} not found in system font directories or fontconfig."
    )


@lru_cache(maxsize=128)
def load_kufi_pil_font(size: int, weight: str = "Bold"):
    """Load a PIL ImageFont strictly from Noto Kufi Arabic (no fallback to DejaVu/default)."""
    from PIL import ImageFont

    return ImageFont.truetype(resolve_kufi_font_path(weight=weight), size)


_LATIN = re.compile(r"[A-Za-z]")
_ARABIC_CHAR_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]")
_MIDDOT_SPLIT_RE = re.compile(r"[\s\u00a0]*[•·][\s\u00a0]*")
_EDGE_MIDDOT_RE = re.compile(r"^(?:[\s\u00a0]*[•·])+[\s\u00a0]*|[\s\u00a0]*(?:[•·][\s\u00a0]*)+$")
_INLINE_MIDDOT_RE = re.compile(r"[\s\u00a0]*([•·])[\s\u00a0]*")
_DIACRITICS = re.compile("[ً-ْٰۖ-ۜ۟-۪ۤۧۨ-ۭ]")
_HAMZA_GAP_EM, _DOT_GAP_EM, _DOT_ANOMALY_EM = 0.025, 0.045, 0.09
_DOT_MAX_W_EM, _DOT_MAX_H_EM = 0.18, 0.18
_DOT_CLUSTER_DX_EM, _DOT_CLUSTER_DY_EM = 0.35, 0.25
_KAF_HAMZA_DX_EM, _KAF_HAMZA_DY_EM = 0.030, -0.090

# Unified numeral translation: Eastern Arabic-Indic (٠-٩) and Extended Arabic-Indic (۰-۹) -> Western ASCII (0-9)
_NUMERAL_TRANS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_AR_DECIMAL_SEP_RE = re.compile(r"(?<=\d)٫(?=\d)")
_AR_THOUSANDS_SEP_RE = re.compile(r"(?<=\d)٬(?=\d)")

# Unicode UAX #9 directional isolates for BiDi-safe numeric, operator, and date ranges
LRI = "\u2066"  # Left-to-Right Isolate
RLI = "\u2067"  # Right-to-Left Isolate
FSI = "\u2068"  # First Strong Isolate
PDI = "\u2069"  # Pop Directional Isolate
_ISOLATE_OPENERS = {"LTR": LRI, "RTL": RLI, "AUTO": FSI}
_MULTI_PERCENT_RE = re.compile(r"[%٪]{2,}")
_LEADING_PERCENT_NUM_RE = re.compile(r"(?<![\w.%])([+-]?)%\s*([+-]?)(\d+(?:[.,]\d+)*)(\+?)")
_TRAILING_PERCENT_SPACE_RE = re.compile(r"(?<![\w.%])([+-]?)(\d+(?:[.,]\d+)*)\s+%(\+?)")
_TRAILING_PERCENT_PLUS_RE = re.compile(r"(?<![\w.%])(\d+(?:[.,]\d+)*)%\+(?!\s*[+-]?[\d%٪$€£¥A-Za-z])")
_TRAILING_PLUS_NUM_RE = re.compile(r"(?<![\w.%+-])(\d+(?:[.,]\d+)*)(%?)\+(?!\s*[+-]?[\d%٪$€£¥A-Za-z])")
_PREFIX_CMP_SPACE_RE = re.compile(r"(^|[\s(])(>=|<=|[><≥≤])\s*(?=[+-]?[\d%٪$€£¥])")
_BINARY_OP_SPACE_RE = re.compile(
    r"(?<=[^\s%(•<>≥≤])\s*(>=|<=|!=|==|[+\-–—×÷=←→/≥≤><])\s*(?=[+-]?[\d%٪$€£¥A-Za-z])"
)
_PCT_ISOLATED_TOKEN_RE = re.compile(r"^[\u2066-\u2069]*[+-]?\d+(?:[.,]\d+)*%[\u2066-\u2069]*$")
_PCT_RANGE_RE = re.compile(
    r"^[\u2066-\u2069]*(?P<first>[+-]?\d+(?:[.,]\d+)*%)[\u2066-\u2069]*"
    r"[\s\u00a0]*(?P<sep>[-–—])[\s\u00a0]*"
    r"[\u2066-\u2069]*(?P<second>[+-]?\d+(?:[.,]\d+)*%)[\u2066-\u2069]*$"
)
_ADJACENT_ISOLATED_PCT_RANGE_RE = re.compile(
    r"\u2066(?P<first>[+-]?\d+(?:[.,]\d+)*%)\u2069"
    r"[\s\u00a0]*(?P<sep>[-–—])[\s\u00a0]*"
    r"\u2066(?P<second>[+-]?\d+(?:[.,]\d+)*%)\u2069"
)


def normalize_percent_tokens(text: str) -> str:
    """Standardize percent tokens to canonical trailing ASCII `N%` matching `components.badges.pct_num()`.

    Inside an LTR isolate embedded in Arabic RTL text, `1.5%` renders visually with digits
    on the left and `%` on the right (`1.5%`, never `%1.5`), preventing contradiction with
    `pct_num()` and avoiding inverted compound ranges like `%2.75 - %2`.
    Signed percentages keep their sign before digits (e.g. `-15%`, `-%15` -> `-15%`,
    `15%+` / `+%15` -> `+15%`). Idempotent on already-normalized `1.5%` / `-15%` / `+15%` inputs.
    """
    out = str(text).replace("٪", "%")
    out = _MULTI_PERCENT_RE.sub("%", out)
    out = _LEADING_PERCENT_NUM_RE.sub(lambda m: f"{m.group(1) or m.group(2) or m.group(4)}{m.group(3)}%", out)
    out = _TRAILING_PERCENT_SPACE_RE.sub(lambda m: f"{m.group(1) or m.group(3)}{m.group(2)}%", out)
    out = _TRAILING_PERCENT_PLUS_RE.sub(r"+\1%", out)
    return out


def _canonicalize_unary_plus(text: str) -> str:
    """Enforce ONE canonical RTL BiDi rule for unary/quantity `+` signs.

    Normalizes trailing-plus numeric tokens (`75+`, `25+`, `15%+`, `53.2+`) into
    canonical leading-plus form (`+75`, `+25`, `+15%`, `+53.2`) inside LTR isolates
    so `+` never flips between left and right across adjacent shots, while leaving
    binary addition operators (`2.5% + 225`) intact.
    """
    return _TRAILING_PLUS_NUM_RE.sub(r"+\1\2", text)

# Ordered BiDi auto-isolation patterns (compound ranges/inequalities/expressions before standalone tokens)
_CMP_PREFIX = r"(?:(?:>=|<=|[><≥≤])\s*)?"
_BIN_OP = r"(?:>=|<=|!=|==|[+\-–—×÷=≥≤><])"
_NUM_CORE_NO_LATIN = (
    r"(?:[+-]?[$€£¥%٪]\d+(?:[.,:/]\d+)*"
    r"|[+-]?\d+(?:[.,:/]\d+)*(?:[%٪$€£¥]|\+(?!\s*[+-]?[\d%٪$€£¥]))?"
    r"|[%٪$€£¥][+-]?\d+(?:[.,:/]\d+)*)"
)
_NUM_ATOM_NO_LATIN = rf"{_CMP_PREFIX}{_NUM_CORE_NO_LATIN}"
_NUM_CORE_WITH_LATIN = (
    r"(?:[+-]?[$€£¥%٪]\d+(?:[.,:/]\d+)*[A-Za-z]*"
    r"|[+-]?\d+(?:[.,:/]\d+)*(?:[A-Za-z]+(?:-[A-Za-z0-9]+)*|[%٪$€£¥]|\+(?!\s*[+-]?[\d%٪$€£¥A-Za-z]))?"
    r"|[%٪$€£¥][+-]?\d+(?:[.,:/]\d+)*[A-Za-z]*"
    r"|[A-Za-z](?:[A-Za-z0-9._:/&+-]*[A-Za-z0-9%$])?)"
)
_NUM_ATOM_WITH_LATIN = rf"{_CMP_PREFIX}{_NUM_CORE_WITH_LATIN}"
_BIN_OP_WITH_LATIN = r"(?:>=|<=|!=|==|[+–—×÷=≥≤><]|(?<=\s)-(?=\s)|(?<=[0-9%٪$€£¥])-(?=[0-9%٪$€£¥]))"
_BIDI_AUTO_NO_LATIN_RE = re.compile(
    rf"(?P<date_start>\d+(?:[./-]\d+)*)\s*(?P<arrow>[←→])\s*(?P<date_end>\d+(?:[./-]\d+)*)"
    rf"|(?P<expr>{_NUM_ATOM_NO_LATIN}(?:\s*{_BIN_OP}\s*{_NUM_CORE_NO_LATIN})+)"
    rf"|(?P<atom>{_NUM_ATOM_NO_LATIN})"
)
_BIDI_AUTO_WITH_LATIN_RE = re.compile(
    rf"(?P<date_start>\d+(?:[./-]\d+)*)\s*(?P<arrow>[←→])\s*(?P<date_end>\d+(?:[./-]\d+)*)"
    rf"|(?P<expr>{_NUM_ATOM_WITH_LATIN}(?:\s*(?:{_BIN_OP_WITH_LATIN}|(?<=\s)/(?=\s))\s*{_NUM_CORE_WITH_LATIN})+)"
    rf"|(?P<phrase>{_NUM_ATOM_WITH_LATIN}(?:(?:[ \t]+(?:&[ \t]+)?|[ \t]*&[ \t]*){_NUM_CORE_WITH_LATIN})+)"
    rf"|(?P<atom>{_NUM_ATOM_WITH_LATIN})"
)


def normalize_numerals(text: str) -> str:
    """Unify Eastern/Extended Arabic-Indic digits (٠-٩, ۰-۹) and separators (٫, ٬) to Western ASCII."""
    raw = str(text)
    if not raw:
        return raw
    out = raw.translate(_NUMERAL_TRANS)
    if "٫" in out:
        out = _AR_DECIMAL_SEP_RE.sub(".", out)
    if "٬" in out:
        out = _AR_THOUSANDS_SEP_RE.sub(",", out)
    return out


def _split_isolate_spans(text: str) -> list[tuple[bool, str]]:
    """Partition ``text`` into alternating ``(is_isolated, chunk)`` spans by UAX #9 isolate depth."""
    if not any(ch in text for ch in (LRI, RLI, FSI, PDI)):
        return [(False, text)]
    spans: list[tuple[bool, str]] = []
    depth = 0
    start = 0
    for idx, ch in enumerate(text):
        if ch in (LRI, RLI, FSI):
            if depth == 0 and idx > start:
                spans.append((False, text[start:idx]))
                start = idx
            depth += 1
        elif ch == PDI and depth > 0:
            depth -= 1
            if depth == 0:
                spans.append((True, text[start : idx + 1]))
                start = idx + 1
    if start < len(text):
        spans.append((depth > 0, text[start:]))
    return spans


def _has_outer_isolate(text: str) -> bool:
    """Return True only when ``text[0]`` opens a single isolate spanning through ``text[-1]``."""
    if len(text) < 2 or text[0] not in (LRI, RLI, FSI) or text[-1] != PDI:
        return False
    depth = 0
    for idx, ch in enumerate(text):
        if ch in (LRI, RLI, FSI):
            depth += 1
        elif ch == PDI:
            depth -= 1
            if depth == 0 and idx < len(text) - 1:
                return False
    return depth == 0


def bidi_isolate(text: str, *, direction: str = "LTR") -> str:
    """Wrap ``text`` in a Unicode UAX #9 directional isolate (idempotent).

    Supported ``direction`` values: ``"LTR"`` (``\\u2066...\\u2069``),
    ``"RTL"`` (``\\u2067...\\u2069``), and ``"AUTO"`` (``\\u2068...\\u2069``).
    """
    key = str(direction or "LTR").strip().upper()
    if key not in _ISOLATE_OPENERS:
        raise ValueError(f"Unsupported BiDi isolate direction {direction!r}; expected 'LTR', 'RTL', or 'AUTO'")
    raw = str(text)
    if not raw:
        return raw
    opener = _ISOLATE_OPENERS[key]
    if _has_outer_isolate(raw):
        raw = raw[1:-1]
    return f"{opener}{raw}{PDI}"


def ar_numeric_expr(
    expr: str,
    *,
    normalize_percent: bool = True,
    normalize_digits: bool = True,
    isolate: str = "LTR",
    bind_spaces: bool = True,
) -> str:
    """Format a numeric/operator expression for BiDi-safe Arabic RTL rendering.

    Unifies Eastern/Western numerals, prevents Pango UAX #9 reordering on percentage
    ranges (``10% – 20%``), additive fee formulas (``2.5% + 225``), and slash dates
    (``26/12``), deduplicates repeated percent signs (``10%%`` -> ``10٪``), preserves
    unary leading signs (``-15٪``), and binds internal spaces with NBSP so line
    wrappers never split an isolate in half.
    """
    raw = unicodedata.normalize("NFC", str(expr)).strip()
    if not raw:
        return raw
    if _has_outer_isolate(raw):
        raw = raw[1:-1].strip()
    if normalize_digits:
        raw = normalize_numerals(raw)
    if normalize_percent:
        raw = normalize_percent_tokens(raw)
    else:
        raw = _MULTI_PERCENT_RE.sub(lambda m: m.group(0)[0], raw)
    raw = _canonicalize_unary_plus(raw)
    if normalize_percent:
        pct_range = _PCT_RANGE_RE.match(raw)
        if pct_range is not None:
            first_tok = pct_range.group("first")
            second_tok = pct_range.group("second")
            sep = pct_range.group("sep")
            glue = "\u00a0" if bind_spaces else " "
            return bidi_isolate(f"{first_tok}{glue}{sep}{glue}{second_tok}", direction="LTR")
    if bind_spaces:
        # Bind prefix inequality operators (>= 10%, < 5,000) without splitting >= or <=
        raw = _PREFIX_CMP_SPACE_RE.sub(lambda m: f"{m.group(1)}{m.group(2)}\u00a0", raw)

        # Preserve tight slash dates (e.g. 26/12) and canonical unary signs (+75, -15%)
        # while binding binary operators and ranges (2%-6%, 2%-2.75%, 10%-20%) with NBSP
        def _bind_op(m: re.Match[str]) -> str:
            op = m.group(1)
            full = m.group(0)
            if op == "/" and not any(ch.isspace() for ch in full):
                return "/"
            if op == "-" and not any(ch.isspace() for ch in full):
                prev_ch = raw[m.start() - 1] if m.start() > 0 else ""
                next_ch = raw[m.end()] if m.end() < len(raw) else ""
                if (prev_ch.isascii() and prev_ch.isalpha()) or (next_ch.isascii() and next_ch.isalpha()):
                    return "-"
            return f"\u00a0{op}\u00a0"

        raw = _BINARY_OP_SPACE_RE.sub(_bind_op, raw)
        raw = re.sub(r"[ \t]+", "\u00a0", raw)
    return bidi_isolate(raw, direction=isolate)


def ar_date_range(
    start: str,
    end: str,
    *,
    sep: str = "←",
    rtl: bool = True,
) -> str:
    """Format a chronological Arabic RTL date range without reversed arrows or flipped slashes.

    In RTL reading order (``rtl=True``), ``start`` sits on the RIGHT and ``end`` sits on
    the LEFT with the arrow pointing left (``←``) from ``start`` to ``end``:
    ``\\u2067\\u2066{start}\\u2069\\u00a0←\\u00a0\\u2066{end}\\u2069\\u2069``.
    """
    s_iso = ar_numeric_expr(str(start), normalize_percent=False, normalize_digits=True, isolate="LTR", bind_spaces=True)
    e_iso = ar_numeric_expr(str(end), normalize_percent=False, normalize_digits=True, isolate="LTR", bind_spaces=True)
    arrow = str(sep).strip() or ("←" if rtl else "→")
    joined = f"{s_iso}\u00a0{arrow}\u00a0{e_iso}"
    return bidi_isolate(joined, direction="RTL" if rtl else "LTR")


def auto_isolate_bidi(
    text: str,
    *,
    allow_latin: bool = False,
    normalize_digits: bool = True,
    normalize_percent: bool = True,
    bind_spaces: bool = True,
) -> str:
    """Automatically isolate mixed Arabic + numeric/operator/currency/date/Latin runs (idempotent).

    Preserves any existing UAX #9 directional isolate spans without double-wrapping while
    unifying numerals across the full string. Contiguous space-separated Latin/alphanumeric
    phrases (e.g. ``3D Secure``, ``Google Cloud``, ``Pay with Qi``) and leading unary
    ``+``/``-`` signs (e.g. ``+75``, ``-15%``) are wrapped in a single ``LRI..PDI`` span,
    leaving trailing sentence punctuation outside.
    """
    raw = str(text)
    if not raw:
        return raw

    pattern = _BIDI_AUTO_WITH_LATIN_RE if allow_latin else _BIDI_AUTO_NO_LATIN_RE

    def _replace_match(m: re.Match[str]) -> str:
        if m.group("arrow") is not None:
            arrow = m.group("arrow")
            return ar_date_range(
                m.group("date_start"),
                m.group("date_end"),
                sep=arrow,
                rtl=(arrow == "←"),
            )
        if m.group("expr") is not None:
            return ar_numeric_expr(
                m.group("expr"),
                normalize_percent=normalize_percent,
                normalize_digits=normalize_digits,
                isolate="LTR",
                bind_spaces=bind_spaces,
            )
        phrase = m.groupdict().get("phrase")
        if phrase is not None:
            tok = normalize_percent_tokens(phrase) if normalize_percent else phrase
            tok = _canonicalize_unary_plus(tok)
            if bind_spaces:
                tok = _PREFIX_CMP_SPACE_RE.sub(lambda pm: f"{pm.group(1)}{pm.group(2)}\u00a0", tok)
                tok = re.sub(r"[ \t]+", "\u00a0", tok)
            return bidi_isolate(tok, direction="LTR")
        atom = m.group("atom")
        if normalize_percent:
            atom = normalize_percent_tokens(atom)
        atom = _canonicalize_unary_plus(atom)
        if bind_spaces:
            atom = _PREFIX_CMP_SPACE_RE.sub(lambda pm: f"{pm.group(1)}{pm.group(2)}\u00a0", atom)
            atom = re.sub(r"[ \t]+", "\u00a0", atom)
        return bidi_isolate(atom, direction="LTR")

    out_parts: list[str] = []
    for is_isolated, chunk in _split_isolate_spans(raw):
        if is_isolated:
            out_parts.append(normalize_numerals(chunk) if normalize_digits else chunk)
            continue
        seg = normalize_numerals(chunk) if normalize_digits else chunk
        if normalize_percent:
            seg = normalize_percent_tokens(seg)
        out_parts.append(pattern.sub(_replace_match, seg))
    result = "".join(out_parts)
    if normalize_percent:
        glue = "\u00a0" if bind_spaces else " "
        result = _ADJACENT_ISOLATED_PCT_RANGE_RE.sub(
            lambda m: bidi_isolate(f"{m.group('first')}{glue}{m.group('sep')}{glue}{m.group('second')}", direction="LTR"),
            result,
        )
    return result


def prepare_arabic_text(
    text: str,
    *,
    allow_latin: bool = False,
    keep_diacritics: bool = False,
    normalize_digits: bool = True,
    isolate_bidi: bool = True,
) -> str:
    """Canonical headless-safe Arabic text preparation: NFC, punctuation, numerals, and BiDi isolation."""
    normalized = unicodedata.normalize("NFC", str(text))
    normalized = normalized.replace("...", "…").replace("?", "؟")
    normalized = normalize_percent_tokens(normalized)
    if not allow_latin and _LATIN.search(normalized):
        raise ValueError(f"Latin letters/digits in Arabic text {text!r}: use a separate mobject")
    shown = normalized if keep_diacritics else _DIACRITICS.sub("", normalized)
    if isolate_bidi:
        return auto_isolate_bidi(
            shown,
            allow_latin=allow_latin,
            normalize_digits=normalize_digits,
            normalize_percent=True,
        )
    return normalize_numerals(shown) if normalize_digits else shown


def _subpath_boxes(glyph):
    return [(s[:, 0].min(), s[:, 0].max(), s[:, 1].min(), s[:, 1].max())
            for s in glyph.get_subpaths()]


def _has_nestled_cluster_companion(side, cluster_boxes, nestled_boxes, em):
    """Return True when an above/below dot cluster sits directly over/under nestled dots.

    Protects 3-dot Arabic letters such as isolated/final ``ث`` (e.g. ``متحدث الوزارة``)
    and ``ش``/``پ``/``چ``, where the two base dots nestle inside the vertical span of the
    bowl's upturned walls while the apex dot extends past ``body[3]`` (or ``body[2]``).
    """
    max_dx = _DOT_CLUSTER_DX_EM * em
    max_dy = _DOT_CLUSTER_DY_EM * em
    for u in cluster_boxes:
        u_cx = (u[0] + u[1]) / 2.0
        u_cy = (u[2] + u[3]) / 2.0
        for d in nestled_boxes:
            d_cx = (d[0] + d[1]) / 2.0
            d_cy = (d[2] + d[3]) / 2.0
            if abs(d_cx - u_cx) > max_dx:
                continue
            if side == "above" and d_cy < u_cy and (u[2] - d[3]) <= max_dy:
                return True
            if side == "below" and d_cy > u_cy and (d[2] - u[3]) <= max_dy:
                return True
    return False


def _nest_marks(mob, size):
    """Nest hamza/madda + anomalous dots toward the letter body without collapsing multi-dot clusters."""
    em, nested = size / 72.0, {}
    for gi, glyph in enumerate(mob.submobjects):
        boxes = _subpath_boxes(glyph)
        if len(boxes) < 2:
            continue
        areas = [(b[1] - b[0]) * (b[3] - b[2]) for b in boxes]
        body_idx = max(range(len(boxes)), key=lambda i: areas[i])
        body = boxes[body_idx]
        moves, dots = {}, {"above": [], "below": []}
        nestled_dots = []
        for si, b in enumerate(boxes):
            if si == body_idx:
                continue
            w, h = (b[1] - b[0]) / em, (b[3] - b[2]) / em
            if b[2] >= body[3]:
                side, gap = "above", (b[2] - body[3]) / em
            elif b[3] <= body[2]:
                side, gap = "below", (body[2] - b[3]) / em
            else:
                if w <= _DOT_MAX_W_EM and h <= _DOT_MAX_H_EM:
                    nestled_dots.append(b)
                continue
            if 0.19 <= w <= 0.36 and 0.12 <= h <= 0.26:
                if gap > _HAMZA_GAP_EM:
                    moves[si] = (gap - _HAMZA_GAP_EM) * em
                    if side == "above":
                        moves[si] = -moves[si]
            elif w <= _DOT_MAX_W_EM and h <= _DOT_MAX_H_EM:
                dots[side].append((si, gap))
        for side, cluster in dots.items():
            if not cluster:
                continue
            cluster_boxes = [boxes[si] for si, _ in cluster]
            if nestled_dots and _has_nestled_cluster_companion(side, cluster_boxes, nestled_dots, em):
                continue
            if min(g for _, g in cluster) > _DOT_ANOMALY_EM:
                dy = (min(g for _, g in cluster) - _DOT_GAP_EM) * em
                shift_y = -dy if side == "above" else dy
                # Collision guard: never collapse a shifted dot into the body or another unmoved subpath
                cluster_ids = {si for si, _ in cluster}
                safe = True
                for si, _ in cluster:
                    b = boxes[si]
                    shifted = (b[0], b[1], b[2] + shift_y, b[3] + shift_y)
                    for oi, ob in enumerate(boxes):
                        if oi in cluster_ids:
                            continue
                        if boxes_overlap(shifted, ob):
                            safe = False
                            break
                    if not safe:
                        break
                if safe:
                    for si, _ in cluster:
                        moves[si] = shift_y
        if not moves:
            continue
        pts, start = glyph.points.copy(), 0
        for si, sub in enumerate(glyph.get_subpaths()):
            if si in moves:
                pts[start:start + len(sub), 1] += moves[si]
                nested[(gi, si)] = (0.0, moves[si])
            start += len(sub)
        glyph.set_points(pts)
    mob._nested = nested
    return mob


def _legacy_glyph_map(original, stripped, size, color, kw):
    """Glyph indices of the diacritic-bearing render -> stripped render."""
    from manim import MarkupText

    kw_copy = dict(kw)
    raw_weight = kw_copy.pop("weight", None)
    weight = _manim_weight_for_kufi(_kufi_weight_name(raw_weight, size=size))
    ref = MarkupText(escape(original), font=AR_FONT, weight=weight,
                     font_size=size, color=color, **kw_copy)

    def key(glyph):
        boxes = _subpath_boxes(glyph)
        return (len(boxes), max(b[1] for b in boxes) - min(b[0] for b in boxes),
                max(b[3] for b in boxes) - min(b[2] for b in boxes))

    ref_keys, mapping, cursor = [key(g) for g in ref.submobjects], {}, 0
    for gi, glyph in enumerate(stripped.submobjects):
        want = key(glyph)
        while cursor < len(ref_keys):
            ref_key = ref_keys[cursor]
            cursor += 1
            if ref_key[0] == want[0] and all(
                    abs(a - b) < 1e-3 for a, b in zip(ref_key[1:], want[1:])):
                mapping[cursor - 1] = gi
                break
    return mapping


def _nest_ba_dot(mob, size):
    """Geometrically centre any single small dot below a narrow baa tooth."""
    em = size / 72.0
    for glyph in mob.submobjects:
        subs = glyph.get_subpaths()
        if len(subs) < 2:
            continue
        boxes = _subpath_boxes(glyph)
        main = max(range(len(boxes)),
                   key=lambda i: (boxes[i][1] - boxes[i][0]) * (boxes[i][3] - boxes[i][2]))
        mx0, mx1, my0, _my1 = boxes[main]
        if mx1 - mx0 > 0.35 * em:
            continue
        below = [i for i, b in enumerate(boxes)
                 if i != main and b[3] < my0
                 and (b[1] - b[0]) < 0.25 * em and (b[3] - b[2]) < 0.25 * em]
        if len(below) != 1:
            continue
        i = below[0]
        dx = (mx0 + mx1) / 2 - (boxes[i][0] + boxes[i][1]) / 2
        if dx > -0.03 * em:
            continue
        pts = glyph.points.copy()
        start = sum(len(s) for s in subs[:i])
        pts[start:start + len(subs[i]), 0] += dx
        glyph.set_points(pts)
    return mob


def _nest_kaf_hamza(mob, size):
    """Nest final/isolated kaf (ك) inner hamza cleanly into the bowl."""
    em = size / 72.0
    nested = getattr(mob, "_nested", {})
    for gi, glyph in enumerate(mob.submobjects):
        subs = glyph.get_subpaths()
        if len(subs) != 2:
            continue
        boxes = _subpath_boxes(glyph)
        areas = [(b[1] - b[0]) * (b[3] - b[2]) for b in boxes]
        bi = 0 if areas[0] >= areas[1] else 1
        si = 1 - bi
        body, sub = boxes[bi], boxes[si]
        bw, bh = (body[1] - body[0]) / em, (body[3] - body[2]) / em
        sw, sh = (sub[1] - sub[0]) / em, (sub[3] - sub[2]) / em
        if not (0.68 <= bw <= 0.90 and 0.72 <= bh <= 0.80):
            continue
        if not (0.18 <= sw <= 0.25 and 0.18 <= sh <= 0.25):
            continue
        if not (sub[2] >= body[2] and sub[3] <= body[3]):
            continue
        top_c = (body[3] - sub[3]) / em
        bot_c = (sub[2] - body[2]) / em
        if not (0.18 <= top_c <= 0.28 and 0.26 <= bot_c <= 0.36):
            continue
        rel_x = ((sub[0] + sub[1]) / 2 - (body[0] + body[1]) / 2) / em
        dx = (_KAF_HAMZA_DX_EM * em) if rel_x < -0.02 else 0.0
        dy = _KAF_HAMZA_DY_EM * em
        pts = glyph.points.copy()
        start = sum(len(s) for s in subs[:si])
        pts[start:start + len(subs[si]), 0] += dx
        pts[start:start + len(subs[si]), 1] += dy
        glyph.set_points(pts)
        prev_dx, prev_dy = nested.get((gi, si), (0.0, 0.0))
        nested[(gi, si)] = (prev_dx + dx, prev_dy + dy)
    mob._nested = nested
    return mob


def _resolve_alignment_edge(alignment):
    """Map 'RIGHT' | 'CENTER' | 'LEFT' (or Manim direction vectors) to a Manim edge vector."""
    from manim import LEFT, ORIGIN, RIGHT

    if alignment is None:
        return RIGHT
    if isinstance(alignment, str):
        key = alignment.strip().upper()
        if key == "RIGHT":
            return RIGHT
        if key in ("CENTER", "CENTRE", "MID", "MIDDLE"):
            return ORIGIN
        if key == "LEFT":
            return LEFT
        raise ValueError(f"Unsupported Arabic alignment {alignment!r}; expected 'RIGHT', 'CENTER', or 'LEFT'")
    return alignment


_BODY_ACCENT_APCA_LIFT = {
    "#F0B429": "#FFD166",  # GOLD -> GOLD_LIGHT (APCA |Lc| 81.9 >= 75)
    "#2DD4BF": "#7CF7E3",  # TEAL -> TEAL_LIGHT (APCA |Lc| 89.2 >= 75)
    "#FDA7B3": "#FFD6DE",  # CORAL -> high-contrast light coral (APCA |Lc| 87.5 >= 75)
    "#FFB3C6": "#FFD6DE",  # CORAL_LIGHT -> high-contrast light coral (APCA |Lc| 87.5 >= 75)
    "#C6B4FC": "#E4DAFF",  # VIOLET -> high-contrast light violet (APCA |Lc| 85.1 >= 75)
    "#38BDF8": "#B8E6FE",  # SKY alt -> high-contrast light sky
    "#D9D0F2": "#F0EBFF",  # TEXT_MUTED -> high-contrast light lavender (APCA |Lc| 94+ >= 75)
    "#4ADE80": "#BBF7D0",  # GREEN -> high-contrast light green (APCA |Lc| 94+ >= 75)
}
_NUMERIC_TITLE_ACCENT_LIFT = {**_BODY_ACCENT_APCA_LIFT, "#80C7EE": "#B8E6FE"}


def _prepare_numeric_markup_text(text, *, normalize_digits: bool = True) -> str:
    """Normalize numerals, percent tokens, unary plus, and UAX #9 BiDi isolates for numeric markup."""
    raw = unicodedata.normalize("NFC", str(text))
    shown = normalize_numerals(raw) if normalize_digits else raw
    shown = normalize_percent_tokens(shown)
    shown = _canonicalize_unary_plus(shown)
    return auto_isolate_bidi(
        shown,
        allow_latin=True,
        normalize_digits=normalize_digits,
        normalize_percent=True,
    )


def ar_numeric_markup(
    text,
    size=MIN_FONT_SIZE,
    color=C.TEXT,
    *,
    enforce_min_size=True,
    normalize_digits=True,
    **kw,
):
    """Canonical bold Noto Kufi Arabic MarkupText builder for numeric/symbol fragments."""
    from manim import BOLD, MarkupText

    if color is not None:
        color = _NUMERIC_TITLE_ACCENT_LIFT.get(str(color).strip().upper(), color)
    effective_size = max(float(size), float(MIN_FONT_SIZE)) if enforce_min_size else float(size)
    shown = _prepare_numeric_markup_text(text, normalize_digits=normalize_digits)
    kw_copy = dict(kw)
    raw_weight = kw_copy.pop("weight", None)
    if raw_weight is None or not str(raw_weight).strip():
        weight = BOLD
    else:
        weight = _manim_weight_for_kufi(_kufi_weight_name(raw_weight, size=effective_size))
    mob = MarkupText(escape(shown), font=AR_FONT, weight=weight, font_size=effective_size, color=color, **kw_copy)
    mob.source_text = shown
    mob._base_font_size = effective_size
    set_effective_font_size(mob, effective_size)
    mob._orig_height = float(mob.height)
    mob._orig_width = float(mob.width)
    return mob


@lru_cache(maxsize=256)
def _kufi_decimal_glyph_template(font_name: str, weight: str, string: str):
    """Return a cached Noto Kufi Arabic `Text` glyph template for `ar_decimal_number`."""
    from manim import Text

    return Text(string, font=font_name, weight=weight)


def _make_kufi_decimal_mob_class(font_name: str, text_weight, font_size: float, color=None):
    """Return a public callable `mob_class` factory for `DecimalNumber` backed by a bounded LRU cache."""
    from manim import Text

    weight_key = str(text_weight)

    def _kufi_mob_factory(string: str, **kwargs):
        f_name = kwargs.pop("font", font_name)
        w_val = kwargs.pop("weight", text_weight)
        fs = kwargs.pop("font_size", font_size)
        col = kwargs.pop("color", color)
        if not kwargs:
            mob = _kufi_decimal_glyph_template(str(f_name), str(w_val) if w_val is not text_weight else weight_key, str(string)).copy()
            if fs is not None:
                mob.font_size = float(fs)
            if col is not None:
                mob.set_color(col)
            return mob
        mob = Text(string, font=f_name, weight=w_val, **kwargs)
        if fs is not None:
            mob.font_size = float(fs)
        if col is not None:
            mob.set_color(col)
        return mob

    return _kufi_mob_factory


@lru_cache(maxsize=1)
def _kufi_decimal_number_cls():
    """Return a cached `DecimalNumber` subclass that builds glyphs on public Manim CE 0.22 APIs."""
    from manim import DEFAULT_FONT_SIZE, DOWN, LEFT, ORIGIN, RIGHT, UP, DecimalNumber, VMobject

    class _IsolatedKufiDecimal(DecimalNumber):
        def __init__(
            self,
            number: float = 0,
            num_decimal_places: int = 2,
            mob_class=None,
            include_sign: bool = False,
            group_with_commas: bool = True,
            digit_buff_per_font_unit: float = 0.001,
            show_ellipsis: bool = False,
            unit: str | None = None,
            unit_buff_per_font_unit: float = 0.0,
            include_background_rectangle: bool = False,
            edge_to_fix=LEFT,
            font_size: float = DEFAULT_FONT_SIZE,
            stroke_width: float = 0,
            fill_opacity: float = 1.0,
            **kwargs,
        ):
            VMobject.__init__(
                self,
                stroke_width=stroke_width,
                fill_opacity=fill_opacity,
                **kwargs,
            )
            self.number = number
            self.num_decimal_places = int(num_decimal_places)
            self.include_sign = bool(include_sign)
            self.mob_class = mob_class
            self.group_with_commas = bool(group_with_commas)
            self.digit_buff_per_font_unit = float(digit_buff_per_font_unit)
            self.show_ellipsis = bool(show_ellipsis)
            self.unit = unit
            self.unit_buff_per_font_unit = float(unit_buff_per_font_unit)
            self.include_background_rectangle = bool(include_background_rectangle)
            self.edge_to_fix = edge_to_fix
            self.kufi_font_size = float(font_size)
            self.unit_sign = None
            self.initial_height = 0.0
            self._rebuild_glyphs(number)

        @property
        def font_size(self) -> float:
            return self.kufi_font_size

        @font_size.setter
        def font_size(self, value: float) -> None:
            new_size = float(value)
            old_size = self.kufi_font_size
            self.kufi_font_size = new_size
            if old_size > 0.0 and new_size > 0.0 and abs(new_size - old_size) > 1e-12:
                self.scale(new_size / old_size)

        def _format_number(self, number: float) -> str:
            dp = max(0, int(self.num_decimal_places))
            rounded = round(float(number), dp)
            if rounded == 0:
                rounded = 0.0
            sign_spec = "+" if self.include_sign else ""
            comma_spec = "," if self.group_with_commas else ""
            return f"{rounded:{sign_spec}{comma_spec}.{dp}f}"

        def _build_glyph(self, string: str, **kwargs):
            mob = self.mob_class(string, **kwargs)
            mob.font_size = self.font_size
            return mob

        def _rebuild_glyphs(self, number: float) -> None:
            self.number = number
            self.set_submobjects([])
            self.unit_sign = None

            num_string = self._format_number(number)
            self.add(*(self._build_glyph(ch, color=self.color) for ch in num_string))

            if self.show_ellipsis:
                self.add(self._build_glyph("...", color=self.color))

            self.arrange(
                buff=self.digit_buff_per_font_unit * self.font_size,
                aligned_edge=DOWN,
            )

            if self.unit is not None:
                unit_str = str(self.unit)
                unit_dir = LEFT if _ARABIC_CHAR_RE.search(unit_str) else RIGHT
                self.unit_sign = self._build_glyph(unit_str, color=self.color)
                self.add(
                    self.unit_sign.next_to(
                        self,
                        direction=unit_dir,
                        buff=(self.unit_buff_per_font_unit + self.digit_buff_per_font_unit)
                        * self.font_size,
                        aligned_edge=DOWN,
                    )
                )

            self.move_to(ORIGIN)

            for i, c in enumerate(num_string):
                if c == "-" and len(num_string) > i + 1:
                    self[i].align_to(self[i + 1], UP)
                    self[i].shift(self[i + 1].height * DOWN / 2)
                elif c == ",":
                    self[i].shift(self[i].height * DOWN / 2)
            if self.unit and self.unit.startswith("^") and self.unit_sign is not None:
                self.unit_sign.align_to(self, UP)

            self.initial_height = self.height

            if self.include_background_rectangle:
                self.add_background_rectangle()

        def set_value(self, number: float):
            move_to_point = (
                self.get_edge_center(self.edge_to_fix)
                if self.edge_to_fix is not None
                else self.get_center()
            )
            old_scale = (self.height / self.initial_height) if self.initial_height else 1.0
            self._rebuild_glyphs(number)
            if old_scale > 0.0 and abs(old_scale - 1.0) > 1e-6:
                self.scale(old_scale)
            if self.edge_to_fix is not None:
                self.move_to(move_to_point, aligned_edge=self.edge_to_fix)
            else:
                self.move_to(move_to_point)
            return self

    return _IsolatedKufiDecimal


def ar_decimal_number(
    value: float,
    *,
    num_decimal_places: int = 0,
    group_with_commas: bool = False,
    size: int = 62,
    color: str = C.GOLD,
    weight=None,
    **kw,
):
    """Canonical LaTeX-free DecimalNumber backed by bold Noto Kufi Arabic `Text`."""
    from manim import BOLD

    eff_size = max(float(size), float(MIN_FONT_SIZE))
    eff_weight = BOLD if weight is None else weight
    eff_color = _NUMERIC_TITLE_ACCENT_LIFT.get(str(color).strip().upper(), color) if color is not None else color

    dn = _kufi_decimal_number_cls()(
        value,
        num_decimal_places=num_decimal_places,
        group_with_commas=group_with_commas,
        font_size=eff_size,
        color=eff_color,
        mob_class=_make_kufi_decimal_mob_class(AR_FONT, eff_weight, eff_size, eff_color),
        **kw,
    )
    dn.font = AR_FONT
    dn._final_value = value
    dn._base_font_size = float(eff_size)
    set_effective_font_size(dn, eff_size)
    return dn


def ar_single_line(text, effective_size, color, allow_latin, keep_diacritics, kw):
    """Render a single Arabic line via MarkupText with Noto Kufi mark nesting and tier-aware weight."""
    from manim import MarkupText

    if color is not None:
        color = _BODY_ACCENT_APCA_LIFT.get(str(color).strip().upper(), color)
    prepared = prepare_arabic_text(
        text,
        allow_latin=allow_latin,
        keep_diacritics=True,
        normalize_digits=True,
        isolate_bidi=True,
    )
    shown = prepared if keep_diacritics else _DIACRITICS.sub("", prepared)
    kw_copy = dict(kw)
    raw_weight = kw_copy.pop("weight", None)
    kufi_weight = _kufi_weight_name(raw_weight, size=effective_size)
    weight = _manim_weight_for_kufi(kufi_weight)
    mob = MarkupText(escape(shown), font=AR_FONT, weight=weight, font_size=effective_size, color=color, **kw_copy)
    if len(mob) == 0 or mob.width == 0:
        raise ValueError(f"Arabic text rendered empty: {text!r}")
    if shown != prepared:
        mob._legacy_glyph_map = _legacy_glyph_map(prepared, mob, effective_size, color, kw)
    _nest_marks(mob, effective_size)
    _nest_ba_dot(mob, effective_size)
    _nest_kaf_hamza(mob, effective_size)
    mob.source_text = prepared
    mob._base_font_size = effective_size
    set_effective_font_size(mob, effective_size)
    mob._kufi_weight = kufi_weight
    mob._orig_height = float(mob.height)
    mob._orig_width = float(mob.width)
    return mob


def ar(
    text,
    size=MIN_FONT_SIZE,
    color=C.TEXT,
    allow_latin=False,
    keep_diacritics=False,
    alignment="RIGHT",
    line_buff=0.18,
    **kw,
):
    """Arabic label, bold Noto Kufi Arabic, via MarkupText (enforces >= 38pt mobile floor).

    Automatically unifies Eastern/Western numerals and isolates mixed BiDi numeric,
    percentage, currency, date-range, and Latin runs via UAX #9 directional isolates.
    Multi-line Arabic text (containing '\\n') is split per line and stacked with
    `aligned_edge=RIGHT` by default so Arabic lines always start from the RIGHT
    (never Pango's LTR left-aligned default). Pass `alignment="CENTER"` explicitly
    only when centered multi-line hero titles are desired.
    """
    effective_size = max(float(size), float(MIN_FONT_SIZE))
    requested_font = kw.pop("font", None)
    if requested_font is not None and requested_font != AR_FONT:
        raise ValueError(
            f"Only {AR_FONT!r} is permitted across the pipeline; got font={requested_font!r}"
        )
    # Strip any alignment/aligned_edge kwarg so MarkupText never fails with unexpected kwargs
    aligned_edge = kw.pop("aligned_edge", None)
    raw_lines = [ln.strip() for ln in str(text).splitlines() if ln.strip()]
    if len(raw_lines) <= 1:
        single = raw_lines[0] if raw_lines else str(text)
        return ar_single_line(single, effective_size, color, allow_latin, keep_diacritics, kw)

    from manim import DOWN, VGroup

    edge = _resolve_alignment_edge(aligned_edge if aligned_edge is not None else alignment)
    line_mobs = [
        ar_single_line(ln, effective_size, color, allow_latin, keep_diacritics, kw)
        for ln in raw_lines
    ]
    grp = VGroup(*line_mobs).arrange(DOWN, buff=line_buff, aligned_edge=edge)
    grp._is_ar_multiline = True
    grp._ar_alignment = alignment if isinstance(alignment, str) else "CUSTOM"
    grp.source_text = "\n".join(m.source_text for m in line_mobs)
    grp._base_font_size = effective_size
    set_effective_font_size(grp, effective_size)
    grp._orig_height = float(grp.height)
    grp._orig_width = float(grp.width)
    return grp


def ar_lines(
    lines,
    size=MIN_FONT_SIZE,
    color=C.TEXT,
    *,
    buff=0.20,
    alignment="RIGHT",
    aligned_edge=None,
    max_width=None,
    allow_latin=False,
    keep_diacritics=False,
    **kw,
):
    """Stack multiple Arabic lines vertically, right-aligned (`aligned_edge=RIGHT`) by default."""
    from manim import DOWN, VGroup

    clean = [str(ln).strip() for ln in lines if str(ln).strip()]
    if not clean:
        raise ValueError("ar_lines requires at least one non-empty line")
    edge = _resolve_alignment_edge(aligned_edge if aligned_edge is not None else alignment)
    mobs = [
        ar(
            ln,
            size=size,
            color=color,
            allow_latin=allow_latin,
            keep_diacritics=keep_diacritics,
            alignment=alignment,
            **kw,
        )
        for ln in clean
    ]
    grp = VGroup(*mobs).arrange(DOWN, buff=buff, aligned_edge=edge)
    if max_width is not None and grp.width > max_width:
        _fit_mob(grp, max_width=max_width, min_font_size=MIN_FONT_SIZE)
    grp._is_ar_multiline = True
    grp.source_text = "\n".join(clean)
    return grp


def _clean_line_middots(line: str) -> str:
    """Strip any leading/trailing orphan middots and bind inline middots with NBSP."""
    cleaned = _EDGE_MIDDOT_RE.sub("", str(line)).strip()
    cleaned = _INLINE_MIDDOT_RE.sub("\u00a0\\1\u00a0", cleaned)
    return cleaned


def _split_words_balanced(words: list[str], num_lines: int) -> list[str]:
    """Balance a list of word tokens across `num_lines` lines by character weight."""
    if len(words) <= 1 or num_lines <= 1:
        return [" ".join(words)] if words else []
    num_lines = min(int(num_lines), len(words))
    total_chars = sum(len(w) for w in words) + max(0, len(words) - 1)
    target = total_chars / float(num_lines)
    lines: list[str] = []
    cur: list[str] = []
    cur_len = 0
    for idx, word in enumerate(words):
        rem_words = len(words) - idx
        rem_lines = num_lines - len(lines)
        if cur and len(lines) < num_lines - 1:
            if rem_words == rem_lines - 1:
                lines.append(" ".join(cur))
                cur = [word]
                cur_len = len(word)
                continue
            with_word = cur_len + 1 + len(word)
            if with_word > target and abs(with_word - target) > abs(cur_len - target):
                lines.append(" ".join(cur))
                cur = [word]
                cur_len = len(word)
                continue
        cur.append(word)
        cur_len += len(word) + (1 if len(cur) > 1 else 0)
    if cur:
        lines.append(" ".join(cur))
    return lines


def split_arabic_lines(text: str, num_lines: int) -> list[str]:
    """Balance Arabic words across `num_lines` lines by character weight (headless-safe).

    Never leaves an orphan middot (`•` / `·`) at the start or end of a line:
    when a middot-separated phrase wraps across lines, the line break cleanly
    replaces the middot separator, inline middots are bound with NBSP, and
    NBSP-bound BiDi expressions are never split across line boundaries.
    """
    raw = _EDGE_MIDDOT_RE.sub("", str(text)).strip()
    if not raw:
        return [str(text).strip()] if str(text).strip() else [str(text)]
    if num_lines <= 1:
        return [_clean_line_middots(raw)]

    # If the text contains middot separators (`•` / `·`), split on clause boundaries
    # first so a middot never orphans at the start or end of a wrapped line.
    if "•" in raw or "·" in raw:
        sep_char = "•" if ("•" in raw and "·" not in raw) else "·"
        clauses = [c.strip() for c in _MIDDOT_SPLIT_RE.split(raw) if c.strip()]
        if len(clauses) >= 2:
            if len(clauses) == int(num_lines):
                return [_clean_line_middots(c) for c in clauses]
            if len(clauses) > int(num_lines):
                # Merge adjacent shortest clauses with NBSP-bound middot until count matches
                merged = list(clauses)
                while len(merged) > int(num_lines):
                    best_i = min(
                        range(len(merged) - 1),
                        key=lambda i: len(merged[i]) + len(merged[i + 1]),
                    )
                    merged[best_i : best_i + 2] = [f"{merged[best_i]}\u00a0{sep_char}\u00a0{merged[best_i + 1]}"]
                return [_clean_line_middots(m) for m in merged]
            # Fewer clauses than requested lines: allocate extra lines to longest clauses
            alloc = [1] * len(clauses)
            extra = int(num_lines) - len(clauses)
            for _ in range(extra):
                idx = max(range(len(clauses)), key=lambda i: len(clauses[i]) / float(alloc[i]))
                alloc[idx] += 1
            out: list[str] = []
            for clause, n_sub in zip(clauses, alloc):
                # Split on ASCII whitespace only so NBSP-bound BiDi isolates stay indivisible
                clause_words = [w for w in re.split(r"[ \t\r\n]+", clause) if w]
                out.extend(_split_words_balanced(clause_words, n_sub))
            return [ln for ln in (_clean_line_middots(x) for x in out) if ln]

    words = [w for w in re.split(r"[ \t\r\n]+", raw) if w]
    if len(words) <= 1:
        cleaned = _clean_line_middots(" ".join(words))
        return [cleaned] if cleaned else [str(text)]
    return [ln for ln in (_clean_line_middots(x) for x in _split_words_balanced(words, int(num_lines))) if ln]


def _prevent_stranded_trailing_token(lines: list[str]) -> list[str]:
    """Prevent a lone percentage token (e.g. `%15`) or tiny single-word orphan from stranding on the last line."""
    if len(lines) < 2:
        return lines
    out = list(lines)
    last_words = [w for w in re.split(r"[ \t\r\n]+", out[-1].strip()) if w]
    prev_words = [w for w in re.split(r"[ \t\r\n]+", out[-2].strip()) if w]
    if len(last_words) == 1 and len(prev_words) >= 3:
        is_pct = bool(_PCT_ISOLATED_TOKEN_RE.match(last_words[0])) or ("%" in last_words[0])
        if is_pct:
            # Pull the preceding word down so the percentage never sits alone on line 2
            moved = prev_words.pop()
            out[-2] = " ".join(prev_words)
            out[-1] = f"{moved} {last_words[0]}"
    return out


_MANIM_WEIGHT_TO_KUFI = {
    "THIN": "Thin",
    "ULTRALIGHT": "ExtraLight",
    "EXTRALIGHT": "ExtraLight",
    "LIGHT": "Light",
    "NORMAL": "Regular",
    "REGULAR": "Regular",
    "MEDIUM": "Medium",
    "SEMIBOLD": "SemiBold",
    "BOLD": "Bold",
    "ULTRABOLD": "ExtraBold",
    "EXTRABOLD": "ExtraBold",
    "HEAVY": "Black",
    "BLACK": "Black",
}


_KUFI_TO_MANIM_WEIGHT = {
    "Thin": "THIN",
    "ExtraLight": "ULTRALIGHT",
    "Light": "LIGHT",
    "Regular": "NORMAL",
    "Medium": "MEDIUM",
    "SemiBold": "SEMIBOLD",
    "Bold": "BOLD",
    "ExtraBold": "ULTRABOLD",
    "Black": "HEAVY",
}


_HEADING_ROLES = frozenset({"heading", "title", "h1", "h2", "header", "hero"})
_BODY_ROLES = frozenset({"body", "caption", "subtitle", "label", "bullet"})


def default_kufi_weight(size: float | int | None, *, role: str | None = None) -> str:
    """Resolve canonical Noto Kufi Arabic weight from explicit role or font size.

    Explicit heading roles always resolve to ``"Bold"`` and explicit body roles to
    ``"Regular"``; otherwise body/secondary sizes use lighter Regular/Medium weights.
    """
    if role is not None:
        norm_role = str(role).strip().lower()
        if norm_role in _HEADING_ROLES:
            return "Bold"
        if norm_role in _BODY_ROLES:
            return "Regular"
    if size is None:
        return "Bold"
    pt = float(size)
    if pt <= float(SIZE.body):
        return "Regular"
    if pt < float(SIZE.h2):
        return "Medium"
    return "Bold"


def _manim_weight_for_kufi(weight_name: str) -> str:
    """Map a canonical Noto Kufi Arabic weight name to a Pango/Manim weight constant string."""
    return _KUFI_TO_MANIM_WEIGHT.get(str(weight_name), "BOLD")


def _kufi_weight_name(weight=None, *, size: float | int | None = None) -> str:
    """Resolve a Noto Kufi Arabic weight name, defaulting secondary/body sizes to Regular/Medium."""
    if weight is None or not str(weight).strip():
        return default_kufi_weight(size)
    raw = str(weight).strip()
    if raw in _KUFI_WEIGHT_FILES:
        return raw
    return _MANIM_WEIGHT_TO_KUFI.get(raw.upper(), default_kufi_weight(size))


@lru_cache(maxsize=4096)
def _measure_arabic_line_width(
    text: str,
    effective_size: float,
    weight_name: str = "Bold",
    keep_diacritics: bool = False,
) -> float:
    """Fast O(1)-cached Arabic line width estimator in Manim scene units.

    Uses PIL ImageFont + libraqm (HarfBuzz/FriBidi) shaping scaled by 1/72.0
    (matching Manim MarkupText's 72-DPI Pango point-to-unit ratio) so paragraph
    wrapping avoids rendering temporary MarkupText probes on every word.
    """
    shown = str(text) if keep_diacritics else _DIACRITICS.sub("", str(text))
    if not shown.strip():
        return 0.0
    size_f = float(effective_size)
    pil_size = max(12, int(round(size_f)))
    try:
        from PIL import features as _pil_features

        font = load_kufi_pil_font(pil_size, weight=weight_name)
        if _pil_features.check("raqm"):
            px = float(font.getlength(shown, direction="rtl", language="ar"))
        else:
            px = float(font.getlength(shown))
        return px * (size_f / float(pil_size)) / 72.0
    except Exception:
        # Headless fallback when PIL/font file is unavailable
        units = sum(0.28 if ch.isspace() else 0.52 for ch in shown)
        return units * (size_f / 72.0)


def _ar_paragraph_assemble_multiline(
    lines_list: list[str],
    *,
    effective_size: float,
    color,
    allow_latin: bool,
    keep_diacritics: bool,
    alignment: str,
    line_buff: float,
    edge,
    kw: dict,
):
    """Render and stack wrapped Arabic lines with multiline metadata attached."""
    from manim import DOWN, VGroup

    mobs = [
        ar(
            ln,
            size=effective_size,
            color=color,
            allow_latin=allow_latin,
            keep_diacritics=keep_diacritics,
            alignment=alignment,
            **kw,
        )
        for ln in lines_list
    ]
    grp = VGroup(*mobs).arrange(DOWN, buff=line_buff, aligned_edge=edge)
    grp._is_ar_multiline = True
    grp._is_multiline_text = True
    grp.source_text = "\n".join(lines_list)
    grp._base_font_size = effective_size
    set_effective_font_size(grp, effective_size)
    grp._orig_height = float(grp.height)
    grp._orig_width = float(grp.width)
    grp._line_height = max(float(m.height) for m in mobs) if mobs else float(grp.height)
    return grp


def _ar_paragraph_fit_multiline(grp, max_width: float):
    """Fit a multiline Arabic VGroup to max_width and refresh its cached line height."""
    if grp.width <= float(max_width) + 1e-6:
        return grp
    fitted = _fit_mob(grp, max_width=max_width, min_font_size=MIN_FONT_SIZE)
    if fitted.submobjects:
        fitted._line_height = max(float(s.height) for s in fitted.submobjects)
    return fitted


def _ar_paragraph_pack_full_width(
    prepared: str,
    words: list[str],
    *,
    max_width: float,
    wrap_limit: float,
    max_lines: int,
    est_w,
    assemble_fn,
):
    """Greedily pack middot clauses or words to utilize full RTL max_width."""
    has_middot = "•" in prepared or "·" in prepared
    pack_words = [w for w in words if w not in ("•", "·")] if has_middot else words
    if has_middot:
        clauses = [_clean_line_middots(c) for c in _MIDDOT_SPLIT_RE.split(prepared) if c.strip()]
        if len(clauses) >= 2:
            sep = "•" if ("•" in prepared and "·" not in prepared) else "·"
            packed_clauses: list[str] = []
            cur_clause = ""
            for cl in clauses:
                cand = f"{cur_clause}\u00a0{sep}\u00a0{cl}" if cur_clause else cl
                if cur_clause and est_w(cand) > wrap_limit and len(packed_clauses) < int(max_lines) - 1:
                    packed_clauses.append(cur_clause)
                    cur_clause = cl
                else:
                    cur_clause = cand
            if cur_clause:
                packed_clauses.append(cur_clause)
            if len(packed_clauses) >= 2:
                grp = assemble_fn(packed_clauses)
                if grp.width <= float(max_width) + 1e-6:
                    return grp

    packed_lines: list[str] = []
    cur_words: list[str] = []
    for word in pack_words:
        cand = " ".join([*cur_words, word]) if cur_words else word
        if cur_words and est_w(cand) > wrap_limit and len(packed_lines) < int(max_lines) - 1:
            packed_lines.append(" ".join(cur_words))
            cur_words = [word]
        else:
            cur_words.append(word)
    if cur_words:
        packed_lines.append(" ".join(cur_words))
    packed_lines = _prevent_stranded_trailing_token(packed_lines)
    if len(packed_lines) >= 2:
        return _ar_paragraph_fit_multiline(assemble_fn(packed_lines), max_width)
    return None


def _ar_paragraph_fit_single(probe, raw, max_width, strict_single_line, max_lines):
    fitted = _fit_mob(probe, max_width=max_width, min_font_size=MIN_FONT_SIZE)
    if strict_single_line and int(max_lines) == 1 and (
        getattr(fitted, "_fit_clamped", False) or float(fitted.width) > float(max_width) + 1e-3
    ):
        raise LayoutOverflowError(
            f"Single-line title {raw!r} (width={fitted.width:.2f}) exceeds max_width={float(max_width):.2f} "
            f"at MIN_FONT_SIZE={MIN_FONT_SIZE}pt."
        )
    return fitted


def ar_paragraph(
    text,
    max_width=SAFE_CONTENT_WIDTH,
    size=MIN_FONT_SIZE,
    color=C.TEXT,
    *,
    line_buff=0.20,
    alignment="RIGHT",
    aligned_edge=None,
    max_lines=6,
    allow_latin=False,
    keep_diacritics=False,
    strict_single_line=False,
    prefer_full_width=True,
    **kw,
):
    """Right-aligned-by-default multi-line Arabic paragraph utilizing full available `max_width`."""
    effective_size = max(float(size), float(MIN_FONT_SIZE))
    edge = _resolve_alignment_edge(aligned_edge if aligned_edge is not None else alignment)
    raw = str(text).strip()
    if "\n" in raw:
        if strict_single_line and int(max_lines) == 1:
            raise LayoutOverflowError(f"Single-line Arabic text cannot contain explicit newlines: {raw!r}")
        grp = ar_lines(
            raw.splitlines(), size=effective_size, color=color, buff=line_buff,
            alignment=alignment, aligned_edge=edge, max_width=max_width,
            allow_latin=allow_latin, keep_diacritics=keep_diacritics, **kw,
        )
        if getattr(grp, "submobjects", None):
            grp._line_height = max(float(sub.height) for sub in grp.submobjects)
        return grp

    prepared = prepare_arabic_text(
        raw, allow_latin=allow_latin, keep_diacritics=True, normalize_digits=True, isolate_bidi=True
    )
    weight_name = _kufi_weight_name(kw.get("weight"), size=effective_size)
    words = [w for w in re.split(r"[ \t\r\n]+", prepared) if w]
    est_w = lambda cand: _measure_arabic_line_width(cand, effective_size, weight_name, keep_diacritics)

    probe = None
    skip_probe = (
        max_width is not None and float(max_width) > 0 and len(words) >= 2
        and int(max_lines) >= 2 and est_w(prepared) > float(max_width) * 1.12
    )
    if not skip_probe:
        probe = ar_single_line(prepared, effective_size, color, allow_latin, keep_diacritics, kw)
        if max_width is None or max_width <= 0 or probe.width <= max_width:
            return probe
        if (
            prefer_full_width and effective_size > MIN_FONT_SIZE
            and probe.width <= float(max_width) * 1.10
            and probe.width * (float(MIN_FONT_SIZE) / effective_size) <= float(max_width)
        ):
            return _fit_mob(probe, max_width=max_width, min_font_size=MIN_FONT_SIZE)

    if len(words) < 2 or max_lines < 2:
        probe = probe or ar_single_line(prepared, effective_size, color, allow_latin, keep_diacritics, kw)
        return _ar_paragraph_fit_single(probe, raw, max_width, strict_single_line, max_lines)

    def _assemble(lines_list: list[str]):
        return _ar_paragraph_assemble_multiline(
            lines_list, effective_size=effective_size, color=color, allow_latin=allow_latin,
            keep_diacritics=keep_diacritics, alignment=alignment, line_buff=line_buff, edge=edge, kw=kw,
        )

    wrap_limit = float(max_width) * 0.99
    if prefer_full_width:
        packed = _ar_paragraph_pack_full_width(
            prepared, words, max_width=float(max_width), wrap_limit=wrap_limit,
            max_lines=int(max_lines), est_w=est_w, assemble_fn=_assemble,
        )
        if packed is not None:
            return packed

    chosen_wrapped: list[str] | None = None
    for n_lines in range(2, min(int(max_lines), len(words)) + 1):
        chosen_wrapped = _prevent_stranded_trailing_token(split_arabic_lines(prepared, n_lines))
        if max((est_w(ln) for ln in chosen_wrapped), default=0.0) <= wrap_limit:
            break
    if chosen_wrapped is not None:
        return _ar_paragraph_fit_multiline(_assemble(chosen_wrapped), float(max_width))
    probe = probe or ar_single_line(prepared, effective_size, color, allow_latin, keep_diacritics, kw)
    return _fit_mob(probe, max_width=max_width, min_font_size=MIN_FONT_SIZE)


def ar_title(
    text,
    size=SIZE.headline,
    color=C.TEXT,
    *,
    max_width=10.4,
    alignment="RIGHT",
    aligned_edge=None,
    max_lines=1,
    line_buff=0.18,
    allow_latin=False,
    strict_single_line=True,
    **kw,
):
    """Mobile-first single-line Arabic chapter/shot title or section-dividing heading (right-aligned by default).

    Defaults to `weight="Bold"` (so both main titles and secondary/section-dividing titles stay bold
    even below 40pt) and `max_lines=1`, raising `LayoutOverflowError` if the title cannot fit
    within `max_width` without dropping below `MIN_FONT_SIZE`.
    """
    if color is not None:
        color = _NUMERIC_TITLE_ACCENT_LIFT.get(str(color).strip().upper(), color)
    kw_copy = dict(kw)
    if kw_copy.get("weight") is None:
        kw_copy["weight"] = "Bold"
    return ar_paragraph(
        text,
        max_width=max_width,
        size=max(float(size), float(MIN_FONT_SIZE)),
        color=color,
        line_buff=line_buff,
        alignment=alignment,
        aligned_edge=aligned_edge,
        max_lines=max_lines,
        allow_latin=allow_latin,
        strict_single_line=bool(strict_single_line and int(max_lines) == 1),
        **kw_copy,
    )


def ar_body_line(
    text,
    size=SIZE.body,
    color=C.CREAM,
    *,
    max_width=10.4,
    alignment="RIGHT",
    aligned_edge=None,
    weight=None,
    allow_latin=False,
    strict_single_line=True,
    **kw,
):
    """Dedicated single-line light-weight Arabic body/takeaway helper.

    Strictly resolves weight to `TYPOGRAPHY_WEIGHTS.body` (`Regular`/`NORMAL`) or `LIGHT`
    so body lines, takeaways, and secondary descriptions never inherit heading bold weight.
    """
    eff_weight = TYPOGRAPHY_WEIGHTS.body if weight is None else str(weight).strip()
    norm_w = eff_weight.upper()
    if norm_w in ("LIGHT", "THIN", "EXTRALIGHT", "ULTRALIGHT"):
        resolved_weight = "LIGHT"
    elif norm_w in ("NORMAL", "REGULAR", "BOOK", ""):
        resolved_weight = TYPOGRAPHY_WEIGHTS.body
    else:
        raise ValueError(
            f"ar_body_line only permits Regular/NORMAL or LIGHT weight (got {weight!r}); "
            "use ar_title for bold headings."
        )
    kw_copy = dict(kw)
    kw_copy.pop("max_lines", None)
    kw_copy["weight"] = resolved_weight
    mob = ar_paragraph(
        text,
        max_width=max_width,
        size=max(float(size), float(MIN_FONT_SIZE)),
        color=color,
        alignment=alignment,
        aligned_edge=aligned_edge,
        max_lines=1,
        allow_latin=allow_latin,
        strict_single_line=bool(strict_single_line),
        **kw_copy,
    )
    mob._is_body_text = True
    return mob


def _lines(mob):
    """Glyphs grouped by line, top to bottom, each line left-to-right."""
    if getattr(mob, "_is_ar_multiline", False) and mob.submobjects:
        return [list(line_mob.submobjects) for line_mob in mob.submobjects if line_mob.submobjects]
    subs = list(mob.submobjects)
    if not subs:
        return []
    tol = max(max((s.height for s in subs if s.height > 0), default=0.1) * 0.5, 0.05)
    lines = []
    for s in subs:
        y = s.get_center()[1]
        for line in lines:
            if abs(line[0] - y) <= tol:
                line[1].append(s)
                break
        else:
            lines.append([y, [s]])
    lines.sort(key=lambda ly: -ly[0])
    return [line[1] for line in lines]


_ACTIVE_WORD_TIMESTAMPS: list[dict] | None = None
_ACTIVE_WORD_CLOCK_FN = None
_AR_NORM_DIACRITICS_RE = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
_AR_NORM_BIDI_RE = re.compile(r"[\u200E\u200F\u202A-\u202E\u2066-\u2069]")
_AR_NORM_SPLIT_RE = re.compile(r"[^\u0621-\u064AA-Za-z0-9]+")
_AR_DIGIT_TRANS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_AR_STOPWORDS = frozenset({
    "في", "من", "علي", "عن", "الي", "و", "او", "لو", "ما", "لا", "بلا", "مو",
    "بس", "هو", "هي", "هاي", "هذا", "هذه", "مع", "ويا", "ان", "كل", "بعد",
    "قبل", "بين", "عند", "حتي", "ليش", "شنو", "شكد", "منو", "شلون", "اللي",
    "انها", "انه", "كان", "كانت", "جان", "جانت", "صار", "صارت", "اكو", "هنا",
})
_AR_PROCLITICS = ("وال", "فال", "بال", "كال", "لل", "ال", "و", "ف", "ب", "ك", "ل")
_AR_SUFFIXES = ("ها", "هم", "هن", "كم", "نا", "ون", "ين", "ات", "ه", "ي")


def _norm_ar_match_token(token: str) -> str:
    t = _AR_NORM_BIDI_RE.sub("", str(token or ""))
    t = _AR_NORM_DIACRITICS_RE.sub("", t).translate(_AR_DIGIT_TRANS)
    t = (
        t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ٱ", "ا")
        .replace("ى", "ي").replace("ة", "ه")
        .replace("ؤ", "و").replace("ئ", "ي")
        .replace("گ", "ك").replace("چ", "ج").replace("پ", "ب").replace("ڤ", "ف")
    )
    return _AR_NORM_SPLIT_RE.sub("", t).strip().lower()


def _tokenize_ar_match(text: str) -> list[str]:
    """Split an Arabic/bilingual headline on whitespace and punctuation, normalizing each token."""
    cleaned = _AR_NORM_BIDI_RE.sub("", str(text or ""))
    cleaned = _AR_NORM_DIACRITICS_RE.sub("", cleaned).translate(_AR_DIGIT_TRANS)
    cleaned = (
        cleaned.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ٱ", "ا")
        .replace("ى", "ي").replace("ة", "ه")
        .replace("ؤ", "و").replace("ئ", "ي")
        .replace("گ", "ك").replace("چ", "ج").replace("پ", "ب").replace("ڤ", "ف")
    )
    return [tok.lower() for tok in _AR_NORM_SPLIT_RE.split(cleaned) if tok]


def _ar_match_stem(tok: str) -> str:
    """Light Arabic clitic/suffix stemmer preserving stems of length >= 3."""
    s = tok
    for pref in _AR_PROCLITICS:
        if s.startswith(pref) and len(s) - len(pref) >= 3:
            s = s[len(pref):]
            break
    for suf in _AR_SUFFIXES:
        if s.endswith(suf) and len(s) - len(suf) >= 3:
            s = s[:-len(suf)]
            break
    return s


def _ar_token_match_score(tok: str, cand_norm: str) -> float:
    """Return pairwise match quality (> 0 if matched) between normalized headline token and ASR word."""
    if not tok or not cand_norm:
        return 0.0
    is_content = tok not in _AR_STOPWORDS and len(tok) >= 3
    bonus = 0.8 if is_content else 0.0
    if tok == cand_norm:
        return 3.0 + bonus
    s_tok = _ar_match_stem(tok)
    s_cand = _ar_match_stem(cand_norm)
    if len(s_tok) >= 3 and s_tok == s_cand:
        return 2.3 + bonus
    if len(tok) >= 3 and len(cand_norm) >= 3 and (tok in cand_norm or cand_norm in tok):
        return 1.9 + bonus
    if len(s_tok) >= 3 and len(s_cand) >= 3 and (s_tok in s_cand or s_cand in s_tok):
        return 1.6 + bonus
    return 0.0


def _match_tokens_in_candidates(
    tokens: list[str],
    candidates: list[dict],
    start_time: float | None = None,
) -> list[dict] | None:
    """Match headline tokens to ordered ASR candidates using exact-span priority + monotonic DP."""
    m, n = len(tokens), len(candidates)
    if m == 0 or n == 0:
        return None

    # Tier 1: exact or near-exact contiguous span match (preserves exact matches verbatim)
    best_contig: tuple[float, int] | None = None
    if n >= m:
        for i in range(n - m + 1):
            total = 0.0
            ok = True
            for k in range(m):
                sc = _ar_token_match_score(tokens[k], candidates[i + k]["norm"])
                if sc <= 0.0:
                    ok = False
                    break
                total += sc
            if ok:
                prox = 0.0
                if start_time is not None:
                    prox = -0.02 * min(20.0, abs(candidates[i]["start"] - start_time))
                cand_score = total + prox
                if best_contig is None or cand_score > best_contig[0]:
                    best_contig = (cand_score, i)
    if best_contig is not None:
        i0 = best_contig[1]
        return candidates[i0 : i0 + m]

    # Tier 2: monotonic best-score subsequence DP (immune to greedy-cursor jumps on stopwords)
    # State at token ti matching candidate ci: (score, matched_count, content_count, first_ci, prev_pair)
    content_flags = [tok not in _AR_STOPWORDS and len(tok) >= 3 for tok in tokens]
    total_content = sum(content_flags)
    # dp[ti] maps candidate index ci -> (best_score, match_cnt, content_cnt, first_ci, prev_ti, prev_ci)
    dp: list[dict[int, tuple[float, int, int, int, int, int]]] = [{} for _ in range(m)]
    best_end: tuple[float, int, int, int, int] | None = None  # (score, match_cnt, content_cnt, ti, ci)

    for ti, tok in enumerate(tokens):
        is_c = 1 if content_flags[ti] else 0
        for ci, cand in enumerate(candidates):
            w_sc = _ar_token_match_score(tok, cand["norm"])
            if w_sc <= 0.0:
                continue
            prox = -0.015 * min(20.0, abs(cand["start"] - start_time)) if start_time is not None else 0.0
            best_state = (w_sc + prox, 1, is_c, ci, -1, -1)
            for p_ti in range(ti):
                for p_ci, p_st in dp[p_ti].items():
                    if p_ci >= ci:
                        continue
                    gap_words = ci - p_ci - 1
                    span_words = ci - p_st[3]
                    if span_words > max(24, m * 6):
                        continue
                    # Mild penalty for wide gaps so matches stay clustered in one spoken sentence
                    cand_sc = p_st[0] + w_sc - 0.06 * min(gap_words, 12)
                    cand_cnt = p_st[1] + 1
                    cand_ccnt = p_st[2] + is_c
                    if cand_sc > best_state[0]:
                        best_state = (cand_sc, cand_cnt, cand_ccnt, p_st[3], p_ti, p_ci)
            dp[ti][ci] = best_state
            key = (best_state[0], best_state[1], best_state[2], ti, ci)
            if best_end is None or key[0] > best_end[0]:
                best_end = key

    if best_end is None:
        return None
    _sc, match_cnt, content_cnt, cur_ti, cur_ci = best_end
    min_all = max(1, (m + 1) // 2)
    min_content = max(1, (total_content + 1) // 2) if total_content > 0 else min_all
    if match_cnt < min_all and (total_content == 0 or content_cnt < min_content):
        return None
    if total_content >= 2 and content_cnt == 0:
        return None

    picked_indices: list[int] = []
    while cur_ti >= 0 and cur_ci >= 0:
        picked_indices.append(cur_ci)
        st = dp[cur_ti][cur_ci]
        cur_ti, cur_ci = st[4], st[5]
    picked_indices.reverse()
    return [candidates[idx] for idx in picked_indices]


def set_active_word_timestamps(words, clock_fn=None):
    """Set the active ASR/forced-alignment word timestamps consumed by `WriteRTL` / `write_rtl`."""
    global _ACTIVE_WORD_TIMESTAMPS, _ACTIVE_WORD_CLOCK_FN
    if words is None:
        _ACTIVE_WORD_TIMESTAMPS = None
        _ACTIVE_WORD_CLOCK_FN = None
        return None
    normalized = []
    for entry in words:
        if isinstance(entry, dict) and "start" in entry:
            w_text = str(entry.get("word") or entry.get("text") or "").strip()
            s = float(entry["start"])
            e = float(entry.get("end", s + 0.25))
            normalized.append({
                "word": w_text,
                "norm": _norm_ar_match_token(w_text),
                "start": s,
                "end": max(s, e),
            })
    _ACTIVE_WORD_TIMESTAMPS = normalized if normalized else None
    _ACTIVE_WORD_CLOCK_FN = clock_fn
    return _ACTIVE_WORD_TIMESTAMPS


def get_active_word_timestamps():
    """Return the currently active word-timestamp list (or None if inactive)."""
    return list(_ACTIVE_WORD_TIMESTAMPS) if _ACTIVE_WORD_TIMESTAMPS else None


@contextmanager
def active_word_timestamps(words, clock_fn=None):
    """Context manager scoping active word timestamps for `WriteRTL` / `write_rtl`."""
    prev_words = _ACTIVE_WORD_TIMESTAMPS
    prev_clock = _ACTIVE_WORD_CLOCK_FN
    set_active_word_timestamps(words, clock_fn=clock_fn)
    try:
        yield get_active_word_timestamps()
    finally:
        set_active_word_timestamps(prev_words, clock_fn=prev_clock)


def resolve_word_timestamps_for_text(
    text: str | None,
    words=None,
    *,
    start_time: float | None = None,
    window_sec: float = 14.0,
) -> list[dict] | None:
    """Match an Arabic phrase's tokens against active word timestamps to return
    ordered `[{"word", "start", "end"}, ...]` for `WriteRTL` synchronization."""
    if not text:
        return None
    pool = words if words is not None else _ACTIVE_WORD_TIMESTAMPS
    if not pool:
        return None
    tokens = _tokenize_ar_match(str(text))
    if not tokens:
        return None

    # Resolve current scene time if available
    if start_time is None and callable(_ACTIVE_WORD_CLOCK_FN):
        try:
            start_time = float(_ACTIVE_WORD_CLOCK_FN())
        except Exception:
            start_time = None

    all_candidates = [
        {
            "word": str(e.get("word") or e.get("text") or ""),
            "norm": _norm_ar_match_token(e.get("word") or e.get("text") or "") or str(e.get("norm") or ""),
            "start": float(e["start"]),
            "end": max(float(e["start"]), float(e.get("end", float(e["start"]) + 0.25))),
        }
        for e in pool
        if isinstance(e, dict) and "start" in e
    ]
    if not all_candidates:
        return None

    if start_time is not None:
        local_candidates = [
            c for c in all_candidates
            if (start_time - 3.5) <= c["start"] <= (start_time + float(window_sec))
        ]
        if local_candidates:
            hit = _match_tokens_in_candidates(tokens, local_candidates, start_time=start_time)
            if hit:
                return hit

    return _match_tokens_in_candidates(tokens, all_candidates, start_time=start_time)


def normalize_word_timestamps(word_timestamps, total_duration=None):
    """Normalize optional per-word cue timestamps into [(a_start, a_end), ...] in [0.0, 1.0]."""
    if not word_timestamps:
        return None
    raw = []
    for entry in word_timestamps:
        if isinstance(entry, dict):
            s = float(entry["start"])
            e = float(entry.get("end", s))
        elif isinstance(entry, (tuple, list)) and len(entry) >= 2:
            s, e = float(entry[0]), float(entry[1])
        else:
            s = float(entry)
            e = s
        raw.append((s, max(s, e)))
    if not raw:
        return None
    filled = []
    for idx, (s, e) in enumerate(raw):
        if e <= s:
            if idx + 1 < len(raw) and raw[idx + 1][0] > s:
                e = raw[idx + 1][0]
            else:
                e = s + 0.25
        filled.append((s, e))
    t_min = min(s for s, _ in filled)
    t_max = max(e for _, e in filled)
    spoken_span = t_max - t_min
    if total_duration is not None and float(total_duration) > 0:
        dur = float(total_duration)
        if t_min >= 0.0 and t_max <= dur + 1e-6:
            origin = 0.0
            span = dur
        else:
            origin = t_min
            span = max(spoken_span, dur)
    else:
        origin = t_min
        span = spoken_span
    if span <= 1e-6:
        step = 1.0 / len(filled)
        return [(i * step, (i + 1) * step) for i in range(len(filled))]
    windows = []
    for s, e in filled:
        a0 = max(0.0, min(1.0, (s - origin) / span))
        a1 = max(a0, min(1.0, (e - origin) / span))
        windows.append((a0, a1))
    return windows


def _partition_glyphs_into_words(ordered, num_words, source_text=None):
    """Partition RTL-ordered glyphs into `num_words` contiguous slices."""
    n = len(ordered)
    if n == 0 or num_words <= 1:
        return [ordered] if n else []
    num_words = min(num_words, n)

    if source_text:
        words = [w for w in re.split(r"[ \t\r\n]+", str(source_text)) if w]
        if len(words) == num_words:
            weights = [max(1, len(_AR_NORM_BIDI_RE.sub("", w).replace("\u00a0", ""))) for w in words]
            total_w = float(sum(weights))
            groups = []
            start = 0
            acc = 0.0
            for idx, wt in enumerate(weights):
                acc += wt
                if idx == num_words - 1:
                    end = n
                else:
                    end = max(start + 1, min(n - (num_words - 1 - idx), round(n * acc / total_w)))
                groups.append(ordered[start:end])
                start = end
            return groups

    gaps = []
    for i in range(n - 1):
        g_cur, g_nxt = ordered[i], ordered[i + 1]
        dy = abs(g_cur.get_center()[1] - g_nxt.get_center()[1])
        dx = g_cur.get_left()[0] - g_nxt.get_right()[0]
        score = (10.0 + dy) if dy > 0.25 else dx
        gaps.append((score, i + 1))
    gaps.sort(key=lambda pair: -pair[0])
    cuts = sorted(idx for _score, idx in gaps[:num_words - 1])
    groups = []
    prev = 0
    for c in cuts:
        groups.append(ordered[prev:c])
        prev = c
    groups.append(ordered[prev:])
    return groups


_ANIMATION_CLASSES_CACHE: dict[str, type] = {}


_BIDI_VISIBLE_STRIP_RE = re.compile(r"[\s\u00a0\u200E\u200F\u202A-\u202E\u2066-\u2069]+")
_AR_LAM_ALEF_RE = re.compile(r"ل[اأإآ]")


def _extract_bidi_runs(text: str) -> list[tuple[bool, int]]:
    """Return logical-order ``(is_ltr, visible_glyph_weight)`` runs for a line of mixed Arabic/LTR text."""
    cleaned = _DIACRITICS.sub("", str(text or ""))
    if not cleaned:
        return []
    raw_runs: list[tuple[bool, int]] = []

    def _walk(segment: str) -> None:
        for is_isolated, chunk in _split_isolate_spans(segment):
            if is_isolated:
                if chunk.startswith(LRI) and chunk.endswith(PDI):
                    visible = _BIDI_VISIBLE_STRIP_RE.sub("", chunk[1:-1])
                    if visible:
                        raw_runs.append((True, len(visible)))
                    continue
                if chunk.startswith((RLI, FSI)) and chunk.endswith(PDI):
                    _walk(chunk[1:-1])
                    continue
            isolated = auto_isolate_bidi(
                chunk,
                allow_latin=True,
                normalize_digits=False,
                normalize_percent=False,
            )
            if isolated != chunk:
                _walk(isolated)
                continue
            visible = _BIDI_VISIBLE_STRIP_RE.sub("", chunk)
            if visible:
                visible_lig = _AR_LAM_ALEF_RE.sub("X", visible)
                raw_runs.append((False, max(1, len(visible_lig))))

    _walk(cleaned)
    merged: list[tuple[bool, int]] = []
    for is_ltr, wt in raw_runs:
        if merged and merged[-1][0] == is_ltr:
            merged[-1] = (is_ltr, merged[-1][1] + wt)
        else:
            merged.append((is_ltr, wt))
    return merged


def _order_line_glyphs_bidi(line: list, line_text: str | None) -> list:
    """Order a single visual left-to-right glyph line into RTL reading order with LTR runs left-to-right."""
    n = len(line)
    if n <= 1:
        return list(line)
    if not line_text:
        return list(reversed(line))
    runs = _extract_bidi_runs(line_text)
    if not runs or not any(is_ltr for is_ltr, _ in runs):
        return list(reversed(line))
    if all(is_ltr for is_ltr, _ in runs):
        return list(line)

    rtl_glyphs = list(reversed(line))
    total_w = sum(wt for _, wt in runs)
    ordered: list = []
    start = 0
    if total_w == n:
        for is_ltr, wt in runs:
            seg = rtl_glyphs[start : start + wt]
            ordered.extend(reversed(seg) if is_ltr else seg)
            start += wt
        return ordered

    acc = 0.0
    total_f = float(total_w)
    num_runs = len(runs)
    for idx, (is_ltr, wt) in enumerate(runs):
        acc += wt
        if idx == num_runs - 1:
            end = n
        else:
            remaining = num_runs - 1 - idx
            end = max(start, min(n - remaining if n - start > remaining else n, round(n * acc / total_f)))
        seg = rtl_glyphs[start:end]
        ordered.extend(reversed(seg) if is_ltr else seg)
        start = end
    return ordered


def _order_mob_glyphs_bidi(mob) -> list:
    """Order all glyphs of ``mob`` top-to-bottom, RTL across Arabic runs, LTR within embedded LTR runs."""
    if getattr(mob, "_is_ar_multiline", False) and getattr(mob, "submobjects", None):
        ordered: list = []
        for line_mob in mob.submobjects:
            subs = list(getattr(line_mob, "submobjects", []) or [])
            if not subs:
                continue
            line_text = getattr(line_mob, "source_text", None) or getattr(line_mob, "text", None)
            ordered.extend(_order_line_glyphs_bidi(subs, line_text))
        return ordered

    lines = _lines(mob)
    src = getattr(mob, "source_text", None) or getattr(mob, "text", None)
    if not lines:
        subs = list(getattr(mob, "submobjects", []) or [])
        return _order_line_glyphs_bidi(subs, src) if subs else []

    text_lines = str(src).splitlines() if src else []
    ordered = []
    for idx, line in enumerate(lines):
        if len(text_lines) == len(lines):
            line_text = text_lines[idx]
        elif len(lines) == 1:
            line_text = src
        else:
            line_text = None
        ordered.extend(_order_line_glyphs_bidi(line, line_text))
    return ordered


def _build_write_rtl_class(Animation):
    """Construct the `WriteRTL` Manim Animation subclass."""

    class WriteRTL(Animation):
        """Gradual RTL reveal at configured brightness (no black/dim flash)."""

        def __init__(self, mob, word_timestamps=None, total_duration=None, **kw):
            self._ordered = _order_mob_glyphs_bidi(mob)
            self._orig = [(g.get_fill_opacity(), g.get_stroke_opacity()) for g in self._ordered]
            dur = total_duration if total_duration is not None else kw.get("run_time")
            effective_ts = word_timestamps
            if effective_ts is None and _ACTIVE_WORD_TIMESTAMPS:
                effective_ts = resolve_word_timestamps_for_text(
                    getattr(mob, "source_text", None) or getattr(mob, "text", None),
                )
            self._word_windows = normalize_word_timestamps(effective_ts, total_duration=dur)
            if self._word_windows:
                self._word_groups = _partition_glyphs_into_words(
                    self._ordered,
                    len(self._word_windows),
                    source_text=getattr(mob, "source_text", None),
                )
            else:
                self._word_groups = None
            self._last_visible = None
            introducer = kw.pop("introducer", True)
            super().__init__(mob, introducer=introducer, **kw)

        def _set_visible(self, count):
            n = len(self._ordered)
            target = max(0, min(n, int(count)))
            prev = self._last_visible
            if prev is None:
                for i, glyph in enumerate(self._ordered):
                    fill, stroke = self._orig[i] if i < target else (0, 0)
                    glyph.set_fill(opacity=fill).set_stroke(opacity=stroke)
                self._last_visible = target
                return
            if target == prev:
                return
            if target > prev:
                for i in range(prev, target):
                    fill, stroke = self._orig[i]
                    self._ordered[i].set_fill(opacity=fill).set_stroke(opacity=stroke)
            else:
                for i in range(target, prev):
                    self._ordered[i].set_fill(opacity=0).set_stroke(opacity=0)
            self._last_visible = target

        def begin(self):
            self._last_visible = None
            super().begin()
            self._set_visible(0)

        def interpolate_mobject(self, alpha):
            n = len(self._ordered)
            if alpha >= 1:
                self._set_visible(n)
                return
            if self._word_windows and self._word_groups:
                visible = 0
                for grp, (a0, a1) in zip(self._word_groups, self._word_windows):
                    gn = len(grp)
                    if alpha >= a1:
                        visible += gn
                    elif alpha >= a0:
                        span = max(a1 - a0, 1e-6)
                        frac = (alpha - a0) / span
                        visible += min(gn, int(frac * gn) + 1)
                    else:
                        break
                self._set_visible(min(n, visible))
                return
            self._set_visible(min(n, int(alpha * n) + 1))

        def finish(self):
            self._set_visible(len(self._ordered))
            super().finish()

    return WriteRTL


def _snapshot_leaf_opacity(leaf, ImageMobject=None, VMobject=None):
    """Capture original fill/stroke/image opacity (and pixel alpha array for images) before hiding."""
    is_img = (ImageMobject is not None and isinstance(leaf, ImageMobject)) or hasattr(leaf, "pixel_array")
    if is_img:
        pa = getattr(leaf, "pixel_array", None)
        pa_copy = pa.copy() if (pa is not None and hasattr(pa, "copy")) else None
        op = getattr(leaf, "opacity", None)
        if op is None:
            op = getattr(leaf, "fill_opacity", None)
        if op is None:
            op = getattr(leaf, "stroke_opacity", 1.0)
        return ("img", float(op), pa_copy)
    is_vm = (VMobject is not None and isinstance(leaf, VMobject)) or (
        hasattr(leaf, "get_fill_opacity") and hasattr(leaf, "get_stroke_opacity")
    )
    if is_vm:
        return ("vm", float(leaf.get_fill_opacity()), float(leaf.get_stroke_opacity()))
    return ("other",)


def _restore_leaf_opacity(leaf, orig, shown: bool) -> None:
    """Toggle a leaf between hidden (0 opacity) and its exact configured pre-reveal opacity."""
    kind = orig[0]
    if kind == "img":
        orig_op, orig_pa = orig[1], orig[2]
        if shown:
            if orig_pa is not None:
                leaf.pixel_array = orig_pa.copy()
                if hasattr(leaf, "opacity"):
                    leaf.opacity = orig_op
                if hasattr(leaf, "stroke_opacity"):
                    leaf.stroke_opacity = orig_op
            else:
                leaf.set_opacity(orig_op)
        else:
            leaf.set_opacity(0)
    elif kind == "vm":
        leaf.set_fill(opacity=orig[1] if shown else 0)
        leaf.set_stroke(opacity=orig[2] if shown else 0)


def snapshot_family_opacity(mob, ImageMobject=None, VMobject=None) -> list[tuple]:
    """Snapshot configured opacities across all leaf mobjects in `mob`."""
    get_fam = getattr(mob, "get_family", None)
    family = get_fam() if callable(get_fam) else (mob,)
    leaves = [m for m in family if not getattr(m, "submobjects", ())]
    return [(leaf, _snapshot_leaf_opacity(leaf, ImageMobject, VMobject)) for leaf in leaves]


def restore_family_opacity(snapshot: list[tuple], shown: bool = True) -> None:
    """Restore configured opacities across a previously captured leaf snapshot."""
    for leaf, orig in snapshot:
        _restore_leaf_opacity(leaf, orig, shown)


def _build_pop_in_class(Animation, ImageMobject, VMobject):
    """Construct the `PopIn` Manim Animation subclass preserving pre-dimmed leaf opacities."""

    class PopIn(Animation):
        """Appear at configured opacity (preserving pre-dimmed fill/stroke/image opacities)."""

        def __init__(self, mob, shift=None, scale=None, **kw):
            self._shift = None if shift is None else tuple(float(v) for v in shift)
            self._scale = None if scale is None else float(scale)
            introducer = kw.pop("introducer", True)
            super().__init__(mob, introducer=introducer, **kw)

        def begin(self):
            super().begin()
            self._opacity_snap = snapshot_family_opacity(self.mobject, ImageMobject, VMobject)
            self._base_center = tuple(float(v) for v in self.mobject.get_center())
            self._cur_scale = 1.0
            self._cur_shift = (0.0, 0.0, 0.0)
            self._hidden = False
            self.interpolate_mobject(0.0)

        def interpolate_mobject(self, alpha):
            a = float(alpha)
            if a <= 0.0:
                if not self._hidden:
                    restore_family_opacity(self._opacity_snap, shown=False)
                    self._hidden = True
                return
            if self._hidden:
                restore_family_opacity(self._opacity_snap, shown=True)
                self._hidden = False
            target_scale = (
                1.0
                if (self._scale is None or a >= 1.0)
                else max(1e-6, self._scale + (1.0 - self._scale) * a)
            )
            target_shift = (
                (0.0, 0.0, 0.0)
                if (self._shift is None or a >= 1.0)
                else tuple(-v * (1.0 - a) for v in self._shift)
            )
            rel_scale = target_scale / self._cur_scale
            if abs(rel_scale - 1.0) > 1e-12:
                about = tuple(b + c for b, c in zip(self._base_center, self._cur_shift))
                self.mobject.scale(rel_scale, about_point=about)
                self._cur_scale = target_scale
            delta_shift = tuple(t - c for t, c in zip(target_shift, self._cur_shift))
            if any(abs(d) > 1e-12 for d in delta_shift):
                self.mobject.shift(delta_shift)
                self._cur_shift = target_shift

        def finish(self):
            self.interpolate_mobject(1.0)
            super().finish()

    return PopIn


def _get_animation_classes():
    """Lazily define `WriteRTL` and `PopIn` subclasses of `manim.Animation`."""
    if _ANIMATION_CLASSES_CACHE:
        return _ANIMATION_CLASSES_CACHE["WriteRTL"], _ANIMATION_CLASSES_CACHE["PopIn"]

    from manim import Animation, ImageMobject, VMobject

    WriteRTL = _build_write_rtl_class(Animation)
    PopIn = _build_pop_in_class(Animation, ImageMobject, VMobject)
    _ANIMATION_CLASSES_CACHE["WriteRTL"] = WriteRTL
    _ANIMATION_CLASSES_CACHE["PopIn"] = PopIn
    return WriteRTL, PopIn


def write_rtl(mob, word_timestamps=None, total_duration=None, **kw):
    WriteRTL, _ = _get_animation_classes()
    effective_ts = word_timestamps
    if effective_ts is None and _ACTIVE_WORD_TIMESTAMPS:
        effective_ts = resolve_word_timestamps_for_text(
            getattr(mob, "source_text", None) or getattr(mob, "text", None),
        )
    return WriteRTL(mob, word_timestamps=effective_ts, total_duration=total_duration, **kw)


def pop_in(mob, shift=None, scale=None, **kw):
    _, PopIn = _get_animation_classes()
    return PopIn(mob, shift=shift, scale=scale, **kw)


def __getattr__(name: str):
    if name in ("WriteRTL", "PopIn"):
        WriteRTL, PopIn = _get_animation_classes()
        return WriteRTL if name == "WriteRTL" else PopIn
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "AR_FONT",
    "DEFAULT_FONT_MATCH_TIMEOUT",
    "FSI",
    "LRI",
    "MIN_FONT_SIZE",
    "PDI",
    "PopIn",
    "RLI",
    "WriteRTL",
    "_lines",
    "active_word_timestamps",
    "ar",
    "ar_body_line",
    "ar_date_range",
    "ar_decimal_number",
    "ar_lines",
    "ar_numeric_expr",
    "ar_numeric_markup",
    "ar_paragraph",
    "ar_title",
    "auto_isolate_bidi",
    "bidi_isolate",
    "get_active_word_timestamps",
    "load_kufi_pil_font",
    "normalize_numerals",
    "pop_in",
    "prepare_arabic_text",
    "resolve_kufi_font_path",
    "resolve_word_timestamps_for_text",
    "set_active_word_timestamps",
    "split_arabic_lines",
    "write_rtl",
]

# Required compatibility alias for frozen pipeline/brand_assets.py
_inspect_sfnt_weight = inspect_sfnt_weight
