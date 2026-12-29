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
import subprocess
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
    enforce_typography_hierarchy,
)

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
        return str(override_path)

    fname = _KUFI_WEIGHT_FILES.get(weight, f"NotoKufiArabic-{weight}.ttf")
    candidate_names = (fname, fname[:-4] + ".otf", "NotoKufiArabic-VariableFont_wght.ttf")
    for base_dir in _portable_font_dirs():
        for sub in _FONT_SUBDIRS:
            search_dir = base_dir / sub if sub else base_dir
            for cand_name in candidate_names:
                p = search_dir / cand_name
                if p.is_file():
                    return str(p)

    if shutil.which("fc-match"):
        query = f"{AR_FONT}:style={weight}"
        res = subprocess.run(
            ["fc-match", "-f", "%{file}\n%{family}", "--", query],
            capture_output=True,
            text=True,
            check=False,
            timeout=DEFAULT_FONT_MATCH_TIMEOUT,
        )
        lines = [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]
        if len(lines) >= 2 and AR_FONT.lower() in lines[1].lower() and Path(lines[0]).is_file():
            return lines[0]
    raise FileNotFoundError(
        f"Noto Kufi Arabic font file ({fname}) not found in system font directories or fontconfig."
    )


@lru_cache(maxsize=128)
def load_kufi_pil_font(size: int, weight: str = "Bold"):
    """Load a PIL ImageFont strictly from Noto Kufi Arabic (no fallback to DejaVu/default)."""
    from PIL import ImageFont

    return ImageFont.truetype(resolve_kufi_font_path(weight=weight), size)


_LATIN = re.compile(r"[A-Za-z]")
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
_TRAILING_PERCENT_NUM_RE = re.compile(r"(?<![\w.%])([+-]?)(\d+(?:[.,]\d+)*)\s*%(\+?)")
_LEADING_PERCENT_SPACE_RE = re.compile(r"([+-]?)%\s+(\d+(?:[.,]\d+)*)(\+?)")
_TRAILING_PLUS_NUM_RE = re.compile(r"(?<![\w.%+-])(%?)(\d+(?:[.,]\d+)*)\+(?!\s*[+-]?[\d%٪$€£¥A-Za-z])")
_PREFIX_CMP_SPACE_RE = re.compile(r"(^|[\s(])(>=|<=|[><≥≤])\s*(?=[+-]?[\d%٪$€£¥])")
_BINARY_OP_SPACE_RE = re.compile(
    r"(?<=[^\s%(•<>≥≤])\s*(>=|<=|!=|==|[+\-–—×÷=←→/≥≤><])\s*(?=[+-]?[\d%٪$€£¥A-Za-z])"
)
_PCT_ISOLATED_TOKEN_RE = re.compile(r"^[\u2066-\u2069]*[+-]?%\d+(?:[.,]\d+)*[\u2066-\u2069]*$")
_PCT_RANGE_RE = re.compile(
    r"^[\u2066-\u2069]*(?P<first>[+-]?%\d+(?:[.,]\d+)*)[\u2066-\u2069]*"
    r"[\s\u00a0]*(?P<sep>[-–—])[\s\u00a0]*"
    r"[\u2066-\u2069]*(?P<second>[+-]?%\d+(?:[.,]\d+)*)[\u2066-\u2069]*$"
)


def _normalize_percent_tokens(text: str) -> str:
    """Standardize percent tokens to ASCII `%` placed left of digits for RTL logical order.

    Inside an LTR isolate embedded in Arabic RTL text, `%1.5` renders visually with `%`
    on the left of `1.5` (matching `components.badges.pct_num()`), so Arabic readers
    read `1.5` followed by `%` right-to-left without decimal reversal or mixed `٪`/`%`.
    Signed percentages keep their sign before `%` (e.g. `-15%` -> `-%15`, `15%+` -> `+%15`).
    Idempotent on already-normalized `%1.5` / `-%15` / `+%15` inputs.
    """
    out = str(text).replace("٪", "%")
    out = _MULTI_PERCENT_RE.sub("%", out)
    out = _TRAILING_PERCENT_NUM_RE.sub(lambda m: f"{m.group(1) or m.group(3)}%{m.group(2)}", out)
    out = _LEADING_PERCENT_SPACE_RE.sub(lambda m: f"{m.group(1) or m.group(3)}%{m.group(2)}", out)
    return out


def _canonicalize_unary_plus(text: str) -> str:
    """Enforce ONE canonical RTL BiDi rule for unary/quantity `+` signs.

    Normalizes trailing-plus numeric tokens (`75+`, `25+`, `%15+`, `53.2+`) into
    canonical leading-plus form (`+75`, `+25`, `+%15`, `+53.2`) inside LTR isolates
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
    r"|[+-]?\d+(?:[.,:/]\d+)*(?:[A-Za-z]+|[%٪$€£¥]|\+(?!\s*[+-]?[\d%٪$€£¥A-Za-z]))?"
    r"|[%٪$€£¥][+-]?\d+(?:[.,:/]\d+)*[A-Za-z]*"
    r"|[A-Za-z][A-Za-z0-9._:/+-]*)"
)
_NUM_ATOM_WITH_LATIN = rf"{_CMP_PREFIX}{_NUM_CORE_WITH_LATIN}"
_BIDI_AUTO_NO_LATIN_RE = re.compile(
    rf"(?P<date_start>\d+(?:[./-]\d+)*)\s*(?P<arrow>[←→])\s*(?P<date_end>\d+(?:[./-]\d+)*)"
    rf"|(?P<expr>{_NUM_ATOM_NO_LATIN}(?:\s*{_BIN_OP}\s*{_NUM_CORE_NO_LATIN})+)"
    rf"|(?P<atom>{_NUM_ATOM_NO_LATIN})"
)
_BIDI_AUTO_WITH_LATIN_RE = re.compile(
    rf"(?P<date_start>\d+(?:[./-]\d+)*)\s*(?P<arrow>[←→])\s*(?P<date_end>\d+(?:[./-]\d+)*)"
    rf"|(?P<expr>{_NUM_ATOM_WITH_LATIN}(?:\s*(?:{_BIN_OP}|(?<=\s)/(?=\s))\s*{_NUM_CORE_WITH_LATIN})+)"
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
        raw = _normalize_percent_tokens(raw)
    else:
        raw = _MULTI_PERCENT_RE.sub(lambda m: m.group(0)[0], raw)
    raw = _canonicalize_unary_plus(raw)
    if normalize_percent:
        pct_range = _PCT_RANGE_RE.match(raw)
        if pct_range is not None:
            first_iso = bidi_isolate(pct_range.group("first"), direction="LTR")
            second_iso = bidi_isolate(pct_range.group("second"), direction="LTR")
            sep = pct_range.group("sep")
            glue = "\u00a0" if bind_spaces else " "
            return bidi_isolate(f"{first_iso}{glue}{sep}{glue}{second_iso}", direction="RTL")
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
) -> str:
    """Automatically isolate mixed Arabic + numeric/operator/currency/date/Latin runs (idempotent).

    Preserves any existing UAX #9 directional isolate spans without double-wrapping while
    unifying numerals across the full string.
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
                bind_spaces=True,
            )
        atom = m.group("atom")
        if normalize_percent:
            atom = _normalize_percent_tokens(atom)
        atom = _canonicalize_unary_plus(atom)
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
            seg = _normalize_percent_tokens(seg)
        out_parts.append(pattern.sub(_replace_match, seg))
    return "".join(out_parts)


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
    normalized = _normalize_percent_tokens(normalized)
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
    from components.tokens import _boxes_overlap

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
                        if _boxes_overlap(shifted, ob):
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
    from manim import BOLD, MarkupText

    kw_copy = dict(kw)
    weight = kw_copy.pop("weight", BOLD)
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


def ar_numeric_markup(
    text,
    size=MIN_FONT_SIZE,
    color=C.TEXT,
    *,
    enforce_min_size=False,
    normalize_digits=True,
    **kw,
):
    """Canonical bold Noto Kufi Arabic MarkupText builder for numeric/symbol fragments."""
    from manim import BOLD, MarkupText

    if color is not None:
        color = _NUMERIC_TITLE_ACCENT_LIFT.get(str(color).strip().upper(), color)
    effective_size = max(float(size), float(MIN_FONT_SIZE)) if enforce_min_size else float(size)
    raw = unicodedata.normalize("NFC", str(text))
    shown = normalize_numerals(raw) if normalize_digits else raw
    kw_copy = dict(kw)
    weight = kw_copy.pop("weight", BOLD)
    mob = MarkupText(escape(shown), font=AR_FONT, weight=weight, font_size=effective_size, color=color, **kw_copy)
    mob.source_text = shown
    mob._base_font_size = effective_size
    mob._effective_font_size = effective_size
    mob._orig_height = float(mob.height)
    mob._orig_width = float(mob.width)
    return mob


def _ar_single_line(text, effective_size, color, allow_latin, keep_diacritics, kw):
    """Render a single Arabic line via MarkupText with Noto Kufi mark nesting."""
    from manim import BOLD, MarkupText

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
    weight = kw_copy.pop("weight", BOLD)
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
    mob._effective_font_size = effective_size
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
        return _ar_single_line(single, effective_size, color, allow_latin, keep_diacritics, kw)

    from manim import DOWN, VGroup

    edge = _resolve_alignment_edge(aligned_edge if aligned_edge is not None else alignment)
    line_mobs = [
        _ar_single_line(ln, effective_size, color, allow_latin, keep_diacritics, kw)
        for ln in raw_lines
    ]
    grp = VGroup(*line_mobs).arrange(DOWN, buff=line_buff, aligned_edge=edge)
    grp._is_ar_multiline = True
    grp._ar_alignment = alignment if isinstance(alignment, str) else "CUSTOM"
    grp.source_text = "\n".join(m.source_text for m in line_mobs)
    grp._base_font_size = effective_size
    grp._effective_font_size = effective_size
    grp._orig_height = float(grp.height)
    grp._orig_width = float(grp.width)
    return grp


def ar_text(
    text,
    size=MIN_FONT_SIZE,
    color=C.TEXT,
    *,
    alignment="RIGHT",
    max_width=None,
    max_lines=4,
    line_buff=0.18,
    allow_latin=False,
    keep_diacritics=False,
    **kw,
):
    """Right-aligned-by-default Arabic text helper with optional width-aware wrapping."""
    if max_width is not None and "\n" not in str(text):
        return ar_paragraph(
            str(text),
            max_width=max_width,
            size=size,
            color=color,
            line_buff=line_buff,
            alignment=alignment,
            max_lines=max_lines,
            allow_latin=allow_latin,
            keep_diacritics=keep_diacritics,
            **kw,
        )
    mob = ar(
        text,
        size=size,
        color=color,
        allow_latin=allow_latin,
        keep_diacritics=keep_diacritics,
        alignment=alignment,
        line_buff=line_buff,
        **kw,
    )
    if max_width is not None and mob.width > max_width:
        from components.layout import fit as _fit_mob

        _fit_mob(mob, max_width=max_width, min_font_size=MIN_FONT_SIZE)
    return mob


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
        from components.layout import fit as _fit_mob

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
    """Right-aligned-by-default multi-line Arabic paragraph utilizing full available `max_width`.

    Packs words greedily to full `max_width` by default (preventing narrow 50% column wraps
    with 35–45% empty left void), prevents lone wrapped percentages from stranding on line 2,
    and records `_is_ar_multiline` + `_line_height` for paired icon sizing.
    """
    from manim import DOWN, VGroup
    from components.layout import LayoutOverflowError, fit as _fit_mob

    effective_size = max(float(size), float(MIN_FONT_SIZE))
    edge = _resolve_alignment_edge(aligned_edge if aligned_edge is not None else alignment)
    raw = str(text).strip()
    if "\n" in raw:
        if strict_single_line and int(max_lines) == 1:
            raise LayoutOverflowError(
                f"Single-line Arabic text cannot contain explicit newlines: {raw!r}"
            )
        grp = ar_lines(
            raw.splitlines(),
            size=effective_size,
            color=color,
            buff=line_buff,
            alignment=alignment,
            aligned_edge=edge,
            max_width=max_width,
            allow_latin=allow_latin,
            keep_diacritics=keep_diacritics,
            **kw,
        )
        if getattr(grp, "submobjects", None):
            grp._line_height = max(float(sub.height) for sub in grp.submobjects)
        return grp

    prepared = prepare_arabic_text(
        raw,
        allow_latin=allow_latin,
        keep_diacritics=True,
        normalize_digits=True,
        isolate_bidi=True,
    )
    probe = _ar_single_line(
        prepared,
        effective_size,
        color,
        allow_latin,
        keep_diacritics,
        kw,
    )
    if max_width is None or max_width <= 0 or probe.width <= max_width:
        return probe

    # Avoid premature wraps stranding an orphan word when slight font fit >= MIN_FONT_SIZE fits 1 line
    if (
        prefer_full_width
        and effective_size > MIN_FONT_SIZE
        and probe.width <= float(max_width) * 1.10
        and probe.width * (float(MIN_FONT_SIZE) / effective_size) <= float(max_width)
    ):
        return _fit_mob(probe, max_width=max_width, min_font_size=MIN_FONT_SIZE)

    words = [w for w in re.split(r"[ \t\r\n]+", prepared) if w]
    if len(words) < 2 or max_lines < 2:
        fitted = _fit_mob(probe, max_width=max_width, min_font_size=MIN_FONT_SIZE)
        if strict_single_line and int(max_lines) == 1 and (
            getattr(fitted, "_fit_clamped", False)
            or float(fitted.width) > float(max_width) + 1e-3
        ):
            raise LayoutOverflowError(
                f"Single-line title {raw!r} (width={fitted.width:.2f}) exceeds max_width={float(max_width):.2f} "
                f"at MIN_FONT_SIZE={MIN_FONT_SIZE}pt."
            )
        return fitted

    def _assemble_multiline(lines_list: list[str]):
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
        grp._effective_font_size = effective_size
        grp._orig_height = float(grp.height)
        grp._orig_width = float(grp.width)
        grp._line_height = max(float(m.height) for m in mobs) if mobs else float(grp.height)
        return grp

    if prefer_full_width:
        # Clean greedy full-width packing fills wide RTL cards cleanly without 35-45% empty left void.
        # Strip edge middots if a break lands on a middot separator.
        pack_words = [w for w in words if w not in ("•", "·")] if ("•" in prepared or "·" in prepared) else words
        if "•" in prepared or "·" in prepared:
            # Keep inline middot clauses intact as greedy tokens when they fit, else pack words
            clauses = [_clean_line_middots(c) for c in _MIDDOT_SPLIT_RE.split(prepared) if c.strip()]
            if len(clauses) >= 2:
                sep = "•" if ("•" in prepared and "·" not in prepared) else "·"
                packed_clauses: list[str] = []
                cur_clause = ""
                for cl in clauses:
                    cand = f"{cur_clause}\u00a0{sep}\u00a0{cl}" if cur_clause else cl
                    cand_mob = _ar_single_line(cand, effective_size, color, allow_latin, keep_diacritics, kw)
                    if cur_clause and cand_mob.width > float(max_width) + 1e-6 and len(packed_clauses) < int(max_lines) - 1:
                        packed_clauses.append(cur_clause)
                        cur_clause = cl
                    else:
                        cur_clause = cand
                if cur_clause:
                    packed_clauses.append(cur_clause)
                if len(packed_clauses) >= 2:
                    grp = _assemble_multiline(packed_clauses)
                    if grp.width <= float(max_width) + 1e-6:
                        return grp

        packed_lines: list[str] = []
        cur_words: list[str] = []
        for word in pack_words:
            cand = " ".join([*cur_words, word]) if cur_words else word
            cand_mob = _ar_single_line(cand, effective_size, color, allow_latin, keep_diacritics, kw)
            if cur_words and cand_mob.width > float(max_width) + 1e-6 and len(packed_lines) < int(max_lines) - 1:
                packed_lines.append(" ".join(cur_words))
                cur_words = [word]
            else:
                cur_words.append(word)
        if cur_words:
            packed_lines.append(" ".join(cur_words))
        packed_lines = _prevent_stranded_trailing_token(packed_lines)
        if len(packed_lines) >= 2:
            grp = _assemble_multiline(packed_lines)
            if grp.width <= float(max_width) + 1e-6:
                return grp
            fitted = _fit_mob(grp, max_width=max_width, min_font_size=MIN_FONT_SIZE)
            if fitted.submobjects:
                fitted._line_height = max(float(s.height) for s in fitted.submobjects)
            return fitted

    best_grp = None
    limit = min(int(max_lines), len(words))
    for n_lines in range(2, limit + 1):
        wrapped = _prevent_stranded_trailing_token(split_arabic_lines(prepared, n_lines))
        grp = _assemble_multiline(wrapped)
        best_grp = grp
        if grp.width <= max_width + 1e-6:
            return grp
    if best_grp is not None:
        fitted = _fit_mob(best_grp, max_width=max_width, min_font_size=MIN_FONT_SIZE)
        if fitted.submobjects:
            fitted._line_height = max(float(s.height) for s in fitted.submobjects)
        return fitted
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
    """Mobile-first single-line Arabic chapter/shot headline (right-aligned by default).

    Defaults to `max_lines=1` and raises `LayoutOverflowError` if the title cannot fit
    within `max_width` without dropping below `MIN_FONT_SIZE` (38pt).
    """
    if color is not None:
        color = _NUMERIC_TITLE_ACCENT_LIFT.get(str(color).strip().upper(), color)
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
        **kw,
    )


_ROLE_SPECS: dict[str, tuple[int, int, float]] = {
    "hero_kpi": (SIZE.hero_kpi, 1, 0.16),
    "stat": (SIZE.stat, 1, 0.16),
    "display": (SIZE.display, 1, 0.18),
    "headline": (SIZE.headline, 1, 0.18),
    "h1": (SIZE.h1, 1, 0.18),
    "subhead": (SIZE.subhead, 1, 0.18),
    "card_title": (SIZE.card_title, 1, 0.16),
    "h2": (SIZE.h2, 1, 0.18),
    "body": (SIZE.body, 4, 0.20),
    "caption": (SIZE.caption, 2, 0.16),
    "footnote": (SIZE.footnote, 2, 0.16),
}


def ar_role(
    text,
    role: str = "body",
    *,
    color=C.TEXT,
    max_width: float | None = SAFE_CONTENT_WIDTH,
    alignment: str = "RIGHT",
    aligned_edge=None,
    max_lines: int | None = None,
    line_buff: float | None = None,
    allow_latin: bool = False,
    strict_single_line: bool = True,
    **kw,
):
    """Render Arabic text strictly on the mobile-first typography scale (`SIZE` tiers).

    Prominent heading/title/KPI roles (`display`, `headline`, `h1`, `subhead`, `card_title`,
    `h2`, `hero_kpi`, `stat`) default to `max_lines=1` and raise `LayoutOverflowError` when
    single-line text cannot fit `max_width` at `MIN_FONT_SIZE` (38pt).
    """
    key = str(role or "body").strip().lower()
    if key not in _ROLE_SPECS:
        raise ValueError(f"Unknown typography role {role!r}; expected one of {sorted(_ROLE_SPECS)}")
    pt, default_lines, default_buff = _ROLE_SPECS[key]
    eff_lines = default_lines if max_lines is None else int(max_lines)
    eff_buff = default_buff if line_buff is None else float(line_buff)
    return ar_paragraph(
        text,
        max_width=max_width,
        size=pt,
        color=color,
        line_buff=eff_buff,
        alignment=alignment,
        aligned_edge=aligned_edge,
        max_lines=eff_lines,
        allow_latin=allow_latin,
        strict_single_line=bool(strict_single_line and eff_lines == 1),
        **kw,
    )


def ar_bullets(
    items,
    size=MIN_FONT_SIZE,
    color=C.CREAM,
    *,
    bullet_color=C.GOLD,
    max_width=SAFE_CONTENT_WIDTH,
    buff=0.24,
    item_buff=0.26,
    icon_name=None,
    allow_latin=False,
    single_line=True,
    bg=C.BG,
):
    """RTL Arabic bullet list: 1.33x icon or bullet dot on the RIGHT, text flowing LEFT.

    By default (`single_line=True`), every bullet item stays on ONE single horizontal line
    (auto-fitting cleanly within `max_width` so short items never wrap onto two lines), with
    its marker atomically centered on the exact same horizontal row.
    """
    from manim import DOWN, RIGHT, Dot, Group, VGroup
    from components.badges import atomic_icon_text_row, icon_badge
    from components.icons import paired_icon_height
    from components.layout import fit as _fit_mob
    from components.tokens import text_color as _text_color, ui_color as _ui_color

    raw_items = [items] if isinstance(items, str) else list(items)
    clean = [
        _EDGE_MIDDOT_RE.sub("", " ".join(str(it).split()) if single_line else str(it).strip()).strip()
        for it in raw_items
        if str(it).strip()
    ]
    clean = [c for c in clean if c]
    if not clean:
        raise ValueError("ar_bullets requires at least one non-empty item")
    eff_bg = bg if bg is not None else C.BG
    fg = _text_color(color, bg) if bg is not None else color
    marker_col = _ui_color(bullet_color, eff_bg)
    marker_reserve = 0.86 if icon_name else 0.24
    text_max_w = max(2.0, float(max_width) - marker_reserve - float(buff))

    def _render_bullet_text(item_text: str, avail_w: float):
        has_latin = allow_latin or bool(_LATIN.search(item_text))
        if single_line:
            mob = ar(item_text, size=size, color=fg, allow_latin=has_latin, alignment="RIGHT")
            if float(mob.width) > avail_w + 1e-4:
                _fit_mob(mob, max_width=avail_w, min_font_size=MIN_FONT_SIZE)
                if float(mob.width) > avail_w + 1e-4:
                    mob.scale_to_fit_width(avail_w)
            mob._is_single_line_bullet = True
            return mob
        return ar_paragraph(
            item_text,
            max_width=avail_w,
            size=size,
            color=fg,
            line_buff=0.14,
            alignment="RIGHT",
            max_lines=3,
            allow_latin=has_latin,
            prefer_full_width=True,
        )

    rows = []
    # Pre-render bullet texts to compute one uniform 1.33x icon height across all sibling rows
    prelim_texts = [_render_bullet_text(item, text_max_w) for item in clean]
    uniform_glyph_h = None
    if icon_name and prelim_texts:
        glyph_heights = [
            paired_icon_height(t, min_height=0.46, max_height=0.82) for t in prelim_texts
        ]
        uniform_glyph_h = min(glyph_heights)

    for item, txt in zip(clean, prelim_texts):
        if icon_name:
            marker = icon_badge(
                icon_name,
                marker_col,
                glyph_height=uniform_glyph_h,
                shape="rounded",
                bg=eff_bg,
                stroke_width=1.8,
            )
            avail_w = max(2.0, float(max_width) - float(marker.width) - float(buff))
            if float(txt.width) > avail_w + 1e-4:
                txt = _render_bullet_text(item, avail_w)
        else:
            marker = Dot(radius=0.085, color=marker_col)
        # Atomic same-line RTL row: marker on RIGHT, text strictly to the LEFT, centered together
        row = atomic_icon_text_row(marker, txt, buff=buff)
        if not icon_name:
            row = VGroup(txt, marker)
            row.icon_mob = marker
            row.text_mob = txt
        row.marker = marker
        rows.append(row)

    lst = Group(*rows) if icon_name else VGroup(*rows)
    lst.arrange(DOWN, buff=item_buff, aligned_edge=RIGHT)
    # Re-align markers to a crisp common right column
    right_x = max(r.marker.get_right()[0] for r in rows)
    for r in rows:
        dx = right_x - r.marker.get_right()[0]
        if abs(dx) > 1e-6:
            r.shift(RIGHT * dx)
    lst.rows = rows
    lst._single_line_bullets = bool(single_line)
    return lst


def ar_numbered_list(
    items,
    size=MIN_FONT_SIZE,
    color=C.CREAM,
    *,
    num_color=C.GOLD,
    badge_fill=C.SURFACE,
    max_width=SAFE_CONTENT_WIDTH,
    buff=0.26,
    item_buff=0.28,
    start=1,
    allow_latin=False,
    bg=C.BG,
):
    """RTL Arabic numbered list: circular number badge on the RIGHT, right-aligned text flowing LEFT."""
    from manim import DOWN, LEFT, RIGHT, Circle, VGroup
    from components.tokens import text_color as _text_color, ui_color as _ui_color

    clean = [str(it).strip() for it in items if str(it).strip()]
    if not clean:
        raise ValueError("ar_numbered_list requires at least one non-empty item")
    fg = _text_color(color, bg) if bg is not None else color
    accent_col = _ui_color(num_color, bg if bg is not None else C.BG)
    num_fg = _text_color(accent_col, badge_fill)
    badge_r = 0.34
    text_max_w = max(2.0, float(max_width) - (badge_r * 2.0 + float(buff) + 0.1))

    rows = []
    for idx, item in enumerate(clean, start=int(start)):
        ring = Circle(
            radius=badge_r,
            fill_color=badge_fill,
            fill_opacity=0.92,
            stroke_color=accent_col,
            stroke_width=2.6,
        )
        num_mob = ar_numeric_markup(str(idx), size=MIN_FONT_SIZE, color=num_fg)
        if num_mob.width > badge_r * 1.45:
            ring.scale_to_fit_width(num_mob.width / 0.72)
        num_mob.move_to(ring.get_center())
        badge = VGroup(ring, num_mob)

        txt = ar_paragraph(
            item,
            max_width=text_max_w,
            size=size,
            color=fg,
            line_buff=0.14,
            alignment="RIGHT",
            max_lines=3,
            allow_latin=allow_latin,
        )
        txt.next_to(badge, LEFT, buff=buff)
        if getattr(txt, "_is_ar_multiline", False) and txt.submobjects:
            badge.set_y(txt.submobjects[0].get_center()[1])
        else:
            badge.set_y(txt.get_center()[1])
        row = VGroup(txt, badge)
        row.badge = badge
        row.text_mob = txt
        rows.append(row)

    lst = VGroup(*rows).arrange(DOWN, buff=item_buff, aligned_edge=RIGHT)
    right_x = max(r.badge.get_right()[0] for r in rows)
    for r in rows:
        dx = right_x - r.badge.get_right()[0]
        if abs(dx) > 1e-6:
            r.shift(RIGHT * dx)
    lst.rows = rows
    return lst


def ar_stat(
    value,
    label,
    *,
    unit=None,
    is_percent=False,
    value_size=120,
    label_size=44,
    value_color=C.GOLD,
    unit_color=None,
    label_color=C.CREAM,
    alignment="CENTER",
    aligned_edge=None,
    max_width=5.4,
    buff=0.18,
    bg=C.BG,
):
    """Hero KPI / statistic lockup with dual-color single-line RTL value+unit baseline and label below."""
    from manim import DOWN, VGroup
    from components.badges import build_inline_metric_unit

    edge = _resolve_alignment_edge(aligned_edge if aligned_edge is not None else alignment)
    val_pt, lbl_pt = enforce_typography_hierarchy(value_size, label_size, min_step=16)
    unit_pt = max(MIN_FONT_SIZE, int(round(min(val_pt - 8, lbl_pt * 1.1))))
    metric_line, val_mob, unit_mob = build_inline_metric_unit(
        value,
        unit=unit,
        is_percent=is_percent,
        value_size=val_pt,
        unit_size=unit_pt,
        value_color=value_color,
        unit_color=unit_color if unit_color is not None else label_color,
        max_width=max_width,
        buff=0.14,
        bg=bg,
        strict=True,
    )

    lbl_mob = ar_paragraph(
        str(label),
        max_width=max_width,
        size=lbl_pt,
        color=label_color,
        alignment=alignment,
        aligned_edge=edge,
        max_lines=2,
    )
    grp = VGroup(metric_line, lbl_mob).arrange(DOWN, buff=buff, aligned_edge=edge)
    grp.value_mob = val_mob
    grp.unit_mob = unit_mob
    grp.metric_line = metric_line
    grp.label_mob = lbl_mob
    grp.value_color = metric_line.value_color
    grp.unit_color = metric_line.unit_color
    return grp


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
_AR_NORM_PUNCT_RE = re.compile(r"[^\u0621-\u064AA-Za-z0-9]+")


def _norm_ar_match_token(token: str) -> str:
    t = _AR_NORM_DIACRITICS_RE.sub("", str(token or ""))
    t = (
        t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
        .replace("ى", "ي").replace("ة", "ه").replace("گ", "ك")
    )
    return _AR_NORM_PUNCT_RE.sub("", t).strip().lower()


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
    window_sec: float = 12.0,
) -> list[dict] | None:
    """Match an Arabic phrase's tokens against active word timestamps to return
    ordered `[{"word", "start", "end"}, ...]` for `WriteRTL` synchronization."""
    if not text:
        return None
    pool = words if words is not None else _ACTIVE_WORD_TIMESTAMPS
    if not pool:
        return None
    tokens = [_norm_ar_match_token(tok) for tok in str(text).split()]
    tokens = [t for t in tokens if t]
    if not tokens:
        return None

    # Filter to candidate window around current scene time if available
    if start_time is None and callable(_ACTIVE_WORD_CLOCK_FN):
        try:
            start_time = float(_ACTIVE_WORD_CLOCK_FN())
        except Exception:
            start_time = None

    candidates = []
    for entry in pool:
        if not isinstance(entry, dict) or "start" not in entry:
            continue
        s = float(entry["start"])
        if start_time is not None and (s < start_time - 1.5 or s > start_time + float(window_sec)):
            continue
        candidates.append({
            "word": str(entry.get("word") or entry.get("text") or ""),
            "norm": entry.get("norm") or _norm_ar_match_token(entry.get("word") or entry.get("text") or ""),
            "start": s,
            "end": max(s, float(entry.get("end", s + 0.25))),
        })
    if not candidates:
        # Fallback to full pool if narrow time window missed
        candidates = [
            {
                "word": str(e.get("word") or e.get("text") or ""),
                "norm": e.get("norm") or _norm_ar_match_token(e.get("word") or e.get("text") or ""),
                "start": float(e["start"]),
                "end": max(float(e["start"]), float(e.get("end", float(e["start"]) + 0.25))),
            }
            for e in pool
            if isinstance(e, dict) and "start" in e
        ]
    if not candidates:
        return None

    # Contiguous/subsequence greedy match in chronological order
    matched: list[dict] = []
    cursor = 0
    for tok in tokens:
        found_idx = None
        for idx in range(cursor, len(candidates)):
            cn = candidates[idx]["norm"]
            if cn == tok or (len(tok) >= 3 and (tok in cn or cn in tok)):
                found_idx = idx
                break
        if found_idx is not None:
            matched.append(candidates[found_idx])
            cursor = found_idx + 1
    if len(matched) >= max(1, (len(tokens) + 1) // 2):
        return matched
    return None


def _normalize_word_timestamps(word_timestamps, total_duration=None):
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
    span = float(total_duration) if (total_duration is not None and total_duration > 0) else (t_max - t_min)
    if span <= 1e-6:
        step = 1.0 / len(filled)
        return [(i * step, (i + 1) * step) for i in range(len(filled))]
    origin = 0.0 if (total_duration is not None and t_min >= 0.0 and t_max <= total_duration + 1e-6) else t_min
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
        words = [w for w in str(source_text).split() if w]
        if len(words) == num_words:
            weights = [max(1, len(w)) for w in words]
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


def _get_animation_classes():
    """Lazily define `WriteRTL` and `PopIn` subclasses of `manim.Animation`."""
    if _ANIMATION_CLASSES_CACHE:
        return _ANIMATION_CLASSES_CACHE["WriteRTL"], _ANIMATION_CLASSES_CACHE["PopIn"]

    from manim import Animation, ImageMobject, VMobject

    class WriteRTL(Animation):
        """Gradual RTL reveal at FULL brightness (no black/dim phase)."""

        def __init__(self, mob, word_timestamps=None, total_duration=None, **kw):
            self._src = mob
            lines = _lines(mob)
            self._ordered = ([g for line in lines for g in reversed(line)]
                             if lines else list(reversed(mob.submobjects)))
            self._orig = [(g.get_fill_opacity(), g.get_stroke_opacity()) for g in self._ordered]
            dur = total_duration if total_duration is not None else kw.get("run_time")
            effective_ts = word_timestamps
            if effective_ts is None and _ACTIVE_WORD_TIMESTAMPS:
                effective_ts = resolve_word_timestamps_for_text(
                    getattr(mob, "source_text", None) or getattr(mob, "text", None),
                )
            self._word_windows = _normalize_word_timestamps(effective_ts, total_duration=dur)
            if self._word_windows:
                self._word_groups = _partition_glyphs_into_words(
                    self._ordered,
                    len(self._word_windows),
                    source_text=getattr(mob, "source_text", None),
                )
            else:
                self._word_groups = None
            self._last_visible = None
            super().__init__(mob, **kw)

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

        def clean_up_from_scene(self, scene):
            self._set_visible(len(self._ordered))
            super().clean_up_from_scene(scene)
            if self._src not in scene.mobjects:
                scene.add(self._src)

    class PopIn(Animation):
        """Appear at full opacity (never FadeIn for words)."""

        def __init__(self, mob, shift=None, scale=None, **kw):
            self._shift, self._scale, self._prev, self._shown = shift, scale, 0.0, False
            self._leaves = [m for m in mob.get_family() if not m.submobjects]
            self._orig = [("img", leaf.stroke_opacity) if isinstance(leaf, ImageMobject)
                          else ("vm", leaf.get_fill_opacity(), leaf.get_stroke_opacity())
                          if isinstance(leaf, VMobject) else ("other",)
                          for leaf in self._leaves]
            super().__init__(mob, **kw)

        def _set_shown(self, shown):
            self._shown = shown
            for leaf, orig in zip(self._leaves, self._orig):
                if orig[0] == "img":
                    leaf.set_opacity(orig[1] if shown else 0)
                elif orig[0] == "vm":
                    leaf.set_fill(opacity=orig[1] if shown else 0)
                    leaf.set_stroke(opacity=orig[2] if shown else 0)

        def begin(self):
            super().begin()
            self._set_shown(False)
            if self._shift is not None:
                self.mobject.shift(-self._shift)
            if self._scale is not None:
                self.mobject.scale(self._scale)

        def interpolate_mobject(self, alpha):
            if alpha > 0 and not self._shown:
                self._set_shown(True)
            delta = alpha - self._prev
            if self._shift is not None and delta:
                self.mobject.shift(self._shift * delta)
            if self._scale is not None and delta:
                before = self._scale + (1 - self._scale) * self._prev
                after = self._scale + (1 - self._scale) * alpha
                self.mobject.scale(after / before)
            self._prev = alpha

        def finish(self):
            self.interpolate_mobject(1.0)
            if not self._shown:
                self._set_shown(True)
            super().finish()

        def clean_up_from_scene(self, scene):
            if not self._shown:
                self._set_shown(True)
            super().clean_up_from_scene(scene)
            if self.mobject not in scene.mobjects:
                scene.add(self.mobject)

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
    "FONT",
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
    "ar_bullets",
    "ar_date_range",
    "ar_lines",
    "ar_numbered_list",
    "ar_numeric_expr",
    "ar_numeric_markup",
    "ar_paragraph",
    "ar_role",
    "ar_stat",
    "ar_text",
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
