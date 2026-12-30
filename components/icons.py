"""Unified SVG icon loader across all bundled icon packs (bootstrap, fa_pro, material).

Features:
- Headless-safe (no top-level Manim import; XML parsing & colorization work without Manim).
- Indexes and loads SVG icons across ALL bundled packs:
  - `bootstrap` (`assets/icons/bootstrap/*.svg`)
  - `fa_pro` (`assets/icons/fa_pro/<style>/*.svg`, default styles: duotone, brands, solid, regular, ...)
  - `material` (`assets/icons/material/<style>/*.svg`, default styles: outlined, rounded, sharp)
- Strict `Path.resolve().is_relative_to(ICONS_ROOT.resolve())` containment blocking `..`,
  absolute paths, null bytes, and symlink escapes.
- Safe XML parsing/sanitization (strips `<script>` tags and `on*` event handler attributes)
  and deterministic primary/secondary colorization.
- Clear `ValueError` on unsafe paths and `FileNotFoundError` on missing icons.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from functools import lru_cache
from pathlib import Path

from components.tokens import (
    C,
    CHROMIUM_SVG_ISOLATION_ARGS,
    WCAG_AA_LARGE,
    _atomic_write_text,
    _manim,
    alpha_composite_hex,
    contrast_ratio,
    ensure_contrast,
    luminance,
    rtl_row,
    safe_open_image,
    safe_ui_opacity,
    ui_color,
)

_REPO_ROOT_STR = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
_ICONS_ROOT_STR = os.path.join(_REPO_ROOT_STR, "assets", "icons")
_PRODUCTS_ROOT_STR = os.path.join(_REPO_ROOT_STR, "assets", "products")
REPO_ROOT = Path(_REPO_ROOT_STR)
ICONS_ROOT = Path(_ICONS_ROOT_STR)
DEFAULT_ICON_SECONDARY_FALLBACKS: tuple[str, ...] = (
    C.CLAY, C.SLATE_LIGHT, C.BORDER, C.GOLD, C.CREAM,
)
_DEFAULT_ICON_SECONDARY_FALLBACKS = DEFAULT_ICON_SECONDARY_FALLBACKS
SUPPORTED_PACKS = ("bootstrap", "fa_pro", "material")
PAIRED_ICON_SCALE = 4.0 / 3.0

DEFAULT_SVG_RASTER_TIMEOUT = 60
_DEFAULT_SVG_RASTER_SIZE = 1440
_CHROMIUM_NETWORK_ISOLATION_ARGS = CHROMIUM_SVG_ISOLATION_ARGS

LOGO_SVG = REPO_ROOT / "assets" / "brand" / "logo_nobg.svg"
LOGO_BUNDLED_PNG = REPO_ROOT / "assets" / "brand" / "logo_nobg.png"
LOGO_CACHE_DIR = REPO_ROOT / "assets" / "real" / "graded"
_LOGO_RENDER_SIZE = 1440
DEFAULT_SUBPROCESS_TIMEOUT = 30

# Exact orbital geometry of the companion Farqad satellite node in assets/brand/logo_nobg.svg
# (viewBox 0 0 1080 1080, ascending blue ellipse centered at (540, 540), rx=408, ry=148, tilted -24°).
_LOGO_SVG_VIEWBOX = 1080.0
_LOGO_SAT_VIEWBOX = 200.0
_LOGO_SAT_RENDER_SIZE = 256
_LOGO_ORBIT_CX = 540.0
_LOGO_ORBIT_CY = 540.0
_LOGO_ORBIT_RX = 408.0
_LOGO_ORBIT_RY = 148.0
_LOGO_ORBIT_ROT_RAD = math.radians(-24.0)
_LOGO_ORBIT_START_THETA_RAD = math.radians(26.0)
_COS_ROT = math.cos(_LOGO_ORBIT_ROT_RAD)
_SIN_ROT = math.sin(_LOGO_ORBIT_ROT_RAD)
_LOGO_ORBIT_START_X = round(
    _LOGO_ORBIT_CX
    + _LOGO_ORBIT_RX * math.cos(_LOGO_ORBIT_START_THETA_RAD) * _COS_ROT
    - _LOGO_ORBIT_RY * math.sin(_LOGO_ORBIT_START_THETA_RAD) * _SIN_ROT,
    2,
)
_LOGO_ORBIT_START_Y = round(
    _LOGO_ORBIT_CY
    + _LOGO_ORBIT_RX * math.cos(_LOGO_ORBIT_START_THETA_RAD) * _SIN_ROT
    + _LOGO_ORBIT_RY * math.sin(_LOGO_ORBIT_START_THETA_RAD) * _COS_ROT,
    2,
)
_LOGO_ORBIT_PERIOD_SEC = 6.0
_DX0 = _LOGO_ORBIT_START_X - _LOGO_ORBIT_CX
_DY0 = _LOGO_ORBIT_START_Y - _LOGO_ORBIT_CY
_LOGO_ORBIT_THETA0 = math.atan2(
    (-_DX0 * _SIN_ROT + _DY0 * _COS_ROT) / _LOGO_ORBIT_RY,
    (_DX0 * _COS_ROT + _DY0 * _SIN_ROT) / _LOGO_ORBIT_RX,
)

_PACK_DEFAULT_STYLES = {
    "bootstrap": ("",),
    "fa_pro": (
        "duotone",
        "brands",
        "solid",
        "regular",
        "sharp-duotone-thin",
        "utility-duo",
        "jelly-duo",
        "slab-duo",
        "notdog-duo",
        "mosaic-solid",
        "graphite-thin",
    ),
    "material": ("outlined", "rounded", "sharp"),
}

_SVG_NS = "http://www.w3.org/2000/svg"
_SVG_DANGEROUS_TAGS = frozenset({
    "script", "foreignobject", "iframe", "object", "embed",
    "applet", "base", "meta", "link", "handler", "listener",
})
_SVG_SMIL_TAGS = frozenset({
    "set",
    "animate",
    "animatemotion",
    "animatetransform",
    "animatecolor",
    "discard",
    "mpath",
})
_SVG_URI_ATTRS = frozenset({
    "href", "src", "action", "formaction", "poster", "data", "codebase", "cite", "longdesc",
    "role", "arcrole", "about", "resource", "profile", "ping",
})
_SVG_FORBIDDEN_ATTRS = frozenset({"base"})
_SVG_SHAPE_TAGS = frozenset({"path", "circle", "rect", "polygon", "polyline", "ellipse"})


class _SvgSanitizationRegexes:
    """Lazily compiled SVG/CSS sanitization regex bundle (zero import-time compilation cost)."""

    __slots__ = (
        "dtd_check",
        "doctype_strip",
        "entity_strip",
        "pi_strip",
        "ctrl_ws",
        "unsafe_uri",
        "safe_fragment",
        "css_comment",
        "css_hex_escape",
        "css_char_escape",
        "css_url",
        "css_unclosed_url",
        "css_image_set_start",
        "css_dangerous",
        "style_fill",
        "style_stroke",
    )

    def __init__(self) -> None:
        self.dtd_check = re.compile(
            r"(?:<!\s*(?:DOCTYPE|ENTITY|ELEMENT|ATTLIST|NOTATION)\b|<\?\s*xml-stylesheet\b)",
            flags=re.IGNORECASE,
        )
        self.doctype_strip = re.compile(
            r"<!\s*DOCTYPE\b[^>\[]*(?:\[[^\]]*\])?\s*>",
            flags=re.IGNORECASE | re.DOTALL,
        )
        self.entity_strip = re.compile(
            r"<!\s*(?:ENTITY|ELEMENT|ATTLIST|NOTATION)\b[^>]*>",
            flags=re.IGNORECASE | re.DOTALL,
        )
        self.pi_strip = re.compile(
            r"<\?\s*xml-stylesheet\b.*?\?>",
            flags=re.IGNORECASE | re.DOTALL,
        )
        self.ctrl_ws = re.compile(r"[\x00-\x20]+")
        self.unsafe_uri = re.compile(
            r"""(?:javascript|vbscript|data|file)\s*:""",
            flags=re.IGNORECASE,
        )
        self.safe_fragment = re.compile(r"^#[A-Za-z0-9_.:-]+$")
        self.css_comment = re.compile(r"/\*.*?(?:\*/|$)", flags=re.DOTALL)
        self.css_hex_escape = re.compile(r"\\([0-9a-fA-F]{1,6})[ \t\r\n\f]?")
        self.css_char_escape = re.compile(r"\\([^\r\n\f])")
        self.css_url = re.compile(
            r"""url\s*\(\s*(?:"([^"]*)"|'([^']*)'|([^)]*))\s*\)""",
            flags=re.IGNORECASE | re.DOTALL,
        )
        self.css_unclosed_url = re.compile(r"url\s*\([^)]*$", flags=re.IGNORECASE | re.DOTALL)
        self.css_image_set_start = re.compile(r"(?:-webkit-)?image-set\s*\(", flags=re.IGNORECASE)
        self.css_dangerous = re.compile(
            r"(?:@import\b[^;{}]*(?:;|$)|@charset\b[^;{}]*(?:;|$)|"
            r"expression\s*\((?:[^()]*|\([^()]*\))*\)|expression\s*\([^;{}]*|"
            r"-moz-binding\s*:[^;{}]*(?:;|$)|behavior\s*:[^;{}]*(?:;|$))",
            flags=re.IGNORECASE | re.DOTALL,
        )
        self.style_fill = re.compile(r"fill\s*:\s*[^;]+;?", flags=re.IGNORECASE)
        self.style_stroke = re.compile(r"stroke(?:-[a-z]+)?\s*:\s*[^;]+;?", flags=re.IGNORECASE)


@lru_cache(maxsize=1)
def _svg_sanitization_regexes() -> _SvgSanitizationRegexes:
    """Compile and cache all SVG/CSS sanitization regexes on first sanitization call."""
    return _SvgSanitizationRegexes()


@lru_cache(maxsize=1)
def _hex_color_re() -> re.Pattern[str]:
    """Lazily compile the hex color validator regex on first color validation call."""
    return re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def _et():
    """Return xml.etree.ElementTree module."""
    return ET


def _local_name(name: str) -> str:
    """Return lowercased local XML name, stripping both `{ns}` Clark notation and `prefix:`."""
    s = str(name or "").strip()
    if "}" in s:
        s = s.split("}", 1)[-1]
    if ":" in s:
        s = s.split(":", 1)[-1]
    return s.strip().lower()


def _has_unsafe_uri(value: str) -> bool:
    """Detect javascript:/vbscript:/data:/file: URI schemes even with embedded control/whitespace chars."""
    rx = _svg_sanitization_regexes()
    collapsed = rx.ctrl_ws.sub("", str(value or ""))
    return bool(rx.unsafe_uri.search(collapsed))


def _is_safe_fragment_ref(value: str) -> bool:
    """Return True only for benign internal `#id` fragment references."""
    rx = _svg_sanitization_regexes()
    stripped = str(value or "").strip()
    return bool(rx.safe_fragment.fullmatch(stripped)) and not _has_unsafe_uri(stripped)


def _decode_css_escapes(css: str) -> str:
    """Decode CSS backslash escape sequences so obfuscated directives/schemes cannot bypass filtering."""
    rx = _svg_sanitization_regexes()

    def _hex_repl(match: re.Match[str]) -> str:
        code = int(match.group(1), 16)
        if code == 0 or code > 0x10FFFF or 0xD800 <= code <= 0xDFFF:
            return " "
        return chr(code)

    decoded = rx.css_hex_escape.sub(_hex_repl, css)
    decoded = rx.css_char_escape.sub(r"\1", decoded)
    return decoded


def _sanitize_css_url_match(match: re.Match[str]) -> str:
    raw_inner = next((g for g in match.groups() if g is not None), "")
    inner = raw_inner.strip().strip("'\"").strip()
    if _is_safe_fragment_ref(inner):
        return f"url({inner})"
    return "none"


def _strip_css_image_set(css: str) -> str:
    """Strip all CSS `image-set(...)` and `-webkit-image-set(...)` calls (nested or unclosed)."""
    rx = _svg_sanitization_regexes()
    out: list[str] = []
    pos = 0
    n = len(css)
    while pos < n:
        match = rx.css_image_set_start.search(css, pos)
        if match is None:
            out.append(css[pos:])
            break
        out.append(css[pos:match.start()])
        idx = match.end()
        depth = 1
        quote: str | None = None
        while idx < n and depth > 0:
            ch = css[idx]
            if quote is not None:
                if ch == "\\" and idx + 1 < n:
                    idx += 2
                    continue
                if ch == quote:
                    quote = None
            else:
                if ch in ("'", '"'):
                    quote = ch
                elif ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
            idx += 1
        out.append("none")
        pos = idx
    return "".join(out)


def _sanitize_css_text(css: str) -> str:
    """Strip CSS escapes, comments, @import, expression(), -moz-binding, unsafe schemes, image-set(), and external url(...)."""
    rx = _svg_sanitization_regexes()
    cleaned = str(css or "")
    for _ in range(6):
        prev = cleaned
        cleaned = rx.css_comment.sub("", cleaned)
        cleaned = _decode_css_escapes(cleaned)
        cleaned = rx.css_dangerous.sub("", cleaned)
        cleaned = _strip_css_image_set(cleaned)
        cleaned = rx.css_url.sub(_sanitize_css_url_match, cleaned)
        cleaned = rx.css_unclosed_url.sub("none", cleaned)
        if _has_unsafe_uri(cleaned):
            cleaned = rx.unsafe_uri.sub("", cleaned)
        cleaned = cleaned.replace("\\", "")
        if cleaned == prev:
            break
    return cleaned


def _validate_color(color: str | None) -> str | None:
    if color is None:
        return None
    s = str(color).strip()
    if not _hex_color_re().match(s):
        raise ValueError(f"Invalid SVG hex color: {color!r}")
    return s


def _validate_token(raw: str, label: str = "icon path") -> str:
    if not isinstance(raw, str):
        raise ValueError(f"Invalid {label} type: {type(raw).__name__}")
    val = raw.strip()
    if not val or "\x00" in val:
        raise ValueError(f"Invalid or empty {label}: {raw!r}")
    has_drive_prefix = len(val) >= 2 and val[1] == ":" and val[0].isascii() and val[0].isalpha()
    if val.startswith(("/", "\\")) or os.path.isabs(val) or has_drive_prefix:
        raise ValueError(f"Absolute {label} is forbidden: {raw!r}")
    parts = [p for p in val.replace("\\", "/").split("/") if p]
    if not parts or any(p in (".", "..") for p in parts):
        raise ValueError(f"Path traversal is forbidden in {label}: {raw!r}")
    return "/".join(parts)


def _is_contained_str(resolved: str, root_resolved: str) -> bool:
    if resolved == root_resolved:
        return True
    prefix = root_resolved if root_resolved.endswith(os.sep) else (root_resolved + os.sep)
    return resolved.startswith(prefix)


def _assert_contained_str(path_str: str, root_resolved: str) -> str:
    resolved = os.path.realpath(path_str)
    if not _is_contained_str(resolved, root_resolved):
        raise ValueError(f"Icon path escapes {root_resolved}: {path_str}")
    return resolved


def _assert_contained(path: Path | str, icons_root: Path | str) -> Path:
    root_resolved = os.path.realpath(os.fspath(icons_root))
    resolved = _assert_contained_str(os.fspath(path), root_resolved)
    return Path(resolved)


@lru_cache(maxsize=16)
def _build_pack_index(icons_root_str: str, pack: str) -> dict[str, tuple[str, ...]]:
    """Build {icon_stem: (relative_posix_paths, ...)} for a single pack using os.scandir."""
    root = os.path.realpath(icons_root_str)
    pack_dir = os.path.realpath(os.path.join(root, pack))
    if not _is_contained_str(pack_dir, root) or not os.path.isdir(pack_dir):
        return {}

    buckets: dict[str, list[tuple[int, str]]] = {}
    style_order = {s: idx for idx, s in enumerate(_PACK_DEFAULT_STYLES.get(pack, ()))}
    visited_dirs: set[str] = {pack_dir}
    # Stack items: (fs_dir_path, rel_posix_prefix, style_rank)
    stack: list[tuple[str, str, int]] = [
        (pack_dir, pack, style_order.get("", 999))
    ]

    while stack:
        cur_dir, rel_prefix, dir_rank = stack.pop()
        try:
            with os.scandir(cur_dir) as it:
                for entry in it:
                    name = entry.name
                    try:
                        is_sym = entry.is_symlink()
                    except OSError:
                        continue
                    if is_sym:
                        try:
                            resolved = os.path.realpath(entry.path)
                        except OSError:
                            continue
                        if not _is_contained_str(resolved, root):
                            continue
                        if os.path.isdir(resolved):
                            if resolved not in visited_dirs:
                                visited_dirs.add(resolved)
                                sub_rank = style_order.get("" if name == pack else name, 999)
                                stack.append((entry.path, f"{rel_prefix}/{name}", sub_rank))
                        elif name.endswith(".svg") and os.path.isfile(resolved):
                            rel = f"{rel_prefix}/{name}"
                            buckets.setdefault(name[:-4], []).append((dir_rank, rel))
                    else:
                        try:
                            if entry.is_dir(follow_symlinks=False):
                                sub_rank = style_order.get("" if name == pack else name, 999)
                                stack.append((entry.path, f"{rel_prefix}/{name}", sub_rank))
                            elif name.endswith(".svg") and entry.is_file(follow_symlinks=False):
                                rel = f"{rel_prefix}/{name}"
                                buckets.setdefault(name[:-4], []).append((dir_rank, rel))
                        except OSError:
                            continue
        except OSError:
            continue

    ordered: dict[str, tuple[str, ...]] = {}
    for stem, items in buckets.items():
        if len(items) > 1:
            items.sort()
        ordered[stem] = tuple(rel for _, rel in items)
    return ordered


def resolve_icon_path(
    name: str,
    pack: str | None = None,
    style: str | None = None,
    icons_root: Path | str | None = None,
) -> Path:
    """Resolve an SVG icon path across bootstrap, fa_pro, and material with strict containment.

    Accepts:
      - Bare name: `resolve_icon_path("bank", pack="bootstrap")`
      - Pack + style: `resolve_icon_path("home", pack="material", style="outlined")`
      - Explicit relative path inside assets/icons/: `resolve_icon_path("fa_pro/duotone/landmark")`
    """
    norm = _validate_token(name, label="icon name")
    if norm.lower().endswith(".svg"):
        norm = norm[:-4]

    root = _ICONS_ROOT_STR if icons_root is None else os.path.realpath(os.fspath(icons_root))

    # Case 1: Explicit slash-delimited path (e.g. "fa_pro/duotone/bank" or "bootstrap/alarm")
    if "/" in norm:
        candidate = os.path.join(root, *(norm.split("/"))) + ".svg"
        contained = _assert_contained_str(candidate, root)
        if not os.path.isfile(contained):
            raise FileNotFoundError(f"Icon not found: {norm}.svg under {root}")
        return Path(contained)

    if pack is not None:
        pack_norm = _validate_token(pack, label="icon pack")
        if pack_norm not in SUPPORTED_PACKS:
            raise ValueError(f"Unsupported icon pack {pack!r}; expected one of {SUPPORTED_PACKS}")
        search_packs = (pack_norm,)
    else:
        search_packs = SUPPORTED_PACKS

    style_norm = _validate_token(style, label="icon style") if style is not None else None
    fname = f"{norm}.svg"

    # Phase 1 (O(1) direct-path probe): check explicit style or all known default style
    # directories across every pack FIRST before falling back to any full directory scan.
    if style_norm is not None:
        for p in search_packs:
            candidate = (
                os.path.join(root, p, fname)
                if p == "bootstrap"
                else os.path.join(root, p, style_norm, fname)
            )
            contained = _assert_contained_str(candidate, root)
            if os.path.isfile(contained):
                return Path(contained)
    else:
        for p in search_packs:
            pack_dir = os.path.join(root, p)
            for default_style in _PACK_DEFAULT_STYLES.get(p, ()):
                candidate = (
                    os.path.join(pack_dir, fname)
                    if default_style == ""
                    else os.path.join(pack_dir, default_style, fname)
                )
                if os.path.islink(candidate) or os.path.isfile(candidate):
                    contained = _assert_contained_str(candidate, root)
                    if os.path.isfile(contained):
                        return Path(contained)

        # Phase 2 (fallback): only scan pack directories when no direct path matched in any pack
        for p in search_packs:
            idx = _build_pack_index(root, p)
            matches = idx.get(norm)
            if matches:
                contained = _assert_contained_str(os.path.join(root, *matches[0].split("/")), root)
                if os.path.isfile(contained):
                    return Path(contained)

    detail = f"name={name!r}, pack={pack!r}, style={style!r}"
    raise FileNotFoundError(f"Icon not found ({detail}) in {root}")


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def _preclean_svg_text(svg_markup: str, *, reject_dtd: bool = True) -> str:
    if not isinstance(svg_markup, str) or not svg_markup.strip():
        raise ValueError("Empty or invalid SVG markup")
    rx = _svg_sanitization_regexes()
    text = svg_markup
    if reject_dtd:
        if rx.dtd_check.search(text):
            raise ValueError("Unsafe XML DTD/ENTITY declaration in SVG")
        return text
    text = rx.doctype_strip.sub("", text)
    text = rx.entity_strip.sub("", text)
    text = rx.pi_strip.sub("", text)
    if rx.dtd_check.search(text):
        raise ValueError("Unsafe XML DTD/ENTITY declaration in SVG")
    return text


def _has_dangerous_attribute_target(el) -> bool:
    """Return True if an element has an `attributeName` targeting href/xlink:href/on*/style/URI attrs."""
    rx = _svg_sanitization_regexes()
    for attr_key, attr_val in el.attrib.items():
        if _local_name(attr_key) == "attributename":
            target = _local_name(rx.ctrl_ws.sub("", str(attr_val or "")))
            if target.startswith("on") or target == "style" or target in _SVG_URI_ATTRS:
                return True
    return False


def _use_has_external_href(el) -> bool:
    """Return True if a `<use>` element references an external or non-fragment `href`/`xlink:href`."""
    for attr_key, attr_val in el.attrib.items():
        if _local_name(attr_key) == "href":
            if not _is_safe_fragment_ref(attr_val):
                return True
    return False


def _sanitize_svg_element(root) -> None:
    """In-place XML tree sanitizer stripping dangerous tags, SMIL vectors, event handlers, and unsafe URIs."""
    for parent in list(root.iter()):
        for child in list(parent):
            ctag = _local_name(child.tag)
            if ctag in _SVG_DANGEROUS_TAGS or ctag in _SVG_SMIL_TAGS:
                parent.remove(child)
                continue
            if _has_dangerous_attribute_target(child):
                parent.remove(child)
                continue
            if ctag == "use" and _use_has_external_href(child):
                parent.remove(child)
                continue
        if _local_name(parent.tag) == "style":
            raw_css = "".join(parent.itertext())
            for style_child in list(parent):
                parent.remove(style_child)
            parent.text = _sanitize_css_text(raw_css) if raw_css else ""
        for attr in list(parent.attrib):
            local_attr = _local_name(attr)
            val = parent.attrib[attr]
            if local_attr.startswith("on") or local_attr in _SVG_FORBIDDEN_ATTRS:
                del parent.attrib[attr]
            elif local_attr in _SVG_URI_ATTRS:
                if not _is_safe_fragment_ref(val):
                    del parent.attrib[attr]
            elif local_attr == "style":
                parent.attrib[attr] = _sanitize_css_text(val)
            elif _has_unsafe_uri(val):
                del parent.attrib[attr]
            elif "url" in val.lower() or "image-set" in val.lower() or "\\" in val:
                sanitized_val = _sanitize_css_text(val)
                if sanitized_val != val:
                    parent.attrib[attr] = sanitized_val


def _parse_and_sanitize_svg(svg_markup: str, *, reject_dtd: bool = True):
    """Parse and sanitize SVG markup strictly in a single XML pass, returning `(root_el, ET)`."""
    ET = _et()
    text = _preclean_svg_text(svg_markup, reject_dtd=reject_dtd)
    ET.register_namespace("", _SVG_NS)
    ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise ValueError(f"Malformed SVG XML: {exc}") from exc
    if _local_name(root.tag) != "svg":
        raise ValueError(f"Expected <svg> root element, got <{root.tag}>")
    _sanitize_svg_element(root)
    return root, ET


def sanitize_svg_markup(svg_markup: str, *, reject_dtd: bool = True) -> str:
    """Strictly parse and sanitize SVG markup before Manim SVGMobject loading or rasterization.

    Rejects:
    - DTD/ENTITY/ELEMENT/ATTLIST/NOTATION declarations and `<?xml-stylesheet?>` PIs (XXE/billion-laughs)
    - Malformed/unparseable XML/SVG or non-`<svg>` root elements (never falls back to regex pass-through)

    Strips:
    - `<script>`, `<foreignObject>`, `<iframe>`, `<object>`, `<embed>`, `<applet>`, `<base>`, `<meta>`, `<link>`
    - All SMIL animation elements (`<animate>`, `<set>`, `<animateTransform>`, `<animateMotion>`, `<discard>`, ...)
      including prefixed/namespaced forms, and any `attributeName` targeting `href`/`xlink:href`/`on*`/`style`
    - `<use>` elements with external or non-fragment `href`/`xlink:href` (preserves internal `#id` refs)
    - All `on*` event handler attributes (case-insensitive, including namespaced variants)
    - CSS escape sequences, comments, `@import`, `expression(...)`, `-moz-binding`, and external `url(...)`
      inside `<style>` elements and `style="..."` attributes
    """
    root, ET = _parse_and_sanitize_svg(svg_markup, reject_dtd=reject_dtd)
    return ET.tostring(root, encoding="unicode")


def validate_and_sanitize_svg_strict(raw_markup: str) -> str:
    """Strictly reject DTD/ENTITY, <script>, and external http/https/file URIs before sanitizing SVG."""
    text = str(raw_markup or "")
    if not text.strip():
        raise ValueError("SVG markup must be a non-empty string.")
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY|ELEMENT|ATTLIST|NOTATION)\b|<\?\s*xml-stylesheet\b", text, flags=re.IGNORECASE):
        raise ValueError("SVG markup rejected: <!DOCTYPE> / <!ENTITY> declarations are forbidden.")
    if re.search(r"<\s*(?:[A-Za-z0-9_.-]+:)?script\b", text, flags=re.IGNORECASE):
        raise ValueError("SVG markup rejected: <script> elements are forbidden.")
    without_xmlns = re.sub(
        r"""\bxmlns(?::[A-Za-z0-9_.-]+)?\s*=\s*(?:"[^"]*"|'[^']*')""",
        "",
        text,
        flags=re.IGNORECASE,
    )
    if re.search(r"(?:https?|file)\s*://", without_xmlns, flags=re.IGNORECASE):
        raise ValueError("SVG markup rejected: external http://, https://, or file:// references are forbidden.")
    return sanitize_svg_markup(text, reject_dtd=True)


@lru_cache(maxsize=512)
def _load_sanitized_svg_cached(
    svg_path_str: str,
    file_size: int,
    mtime_ns: int,
    primary: str | None,
    secondary: str | None,
) -> str:
    """Single-parse, sanitize, optionally colorize, and cache an SVG file by path + stat identity."""
    with open(svg_path_str, encoding="utf-8") as fh:
        raw_text = fh.read()
    ET = _et()
    try:
        root_el, ET = _parse_and_sanitize_svg(raw_text, reject_dtd=True)
    except ValueError as exc:
        raise ValueError(f"{exc}: {svg_path_str}") from exc
    except ET.ParseError as exc:
        raise ValueError(f"Malformed SVG XML in {svg_path_str}: {exc}") from exc

    if _strip_ns(root_el.tag).lower() != "svg":
        raise ValueError(f"Expected <svg> root element in {svg_path_str}, got <{root_el.tag}>")

    if primary is not None or secondary is not None:
        rx = _svg_sanitization_regexes()
        shapes = [el for el in root_el.iter() if _strip_ns(el.tag).lower() in _SVG_SHAPE_TAGS]
        for idx, el in enumerate(shapes):
            cls_tokens = set(el.attrib.get("class", "").split())
            is_prim_cls = ("primary" in cls_tokens) or ("fa-primary" in cls_tokens)
            is_sec_cls = ("secondary" in cls_tokens) or ("fa-secondary" in cls_tokens)
            is_sec = is_sec_cls or (
                secondary is not None and not is_prim_cls and idx == 0 and len(shapes) >= 2
            )
            fill_col = secondary if (is_sec and secondary is not None) else primary
            if fill_col is not None:
                el.set("fill", fill_col)
                # Strip raw SVG stroke/currentColor artifacts so icons render cleanly without jagged seams
                for stroke_attr in ("stroke", "stroke-width", "stroke-opacity"):
                    if stroke_attr in el.attrib:
                        del el.attrib[stroke_attr]
                if "style" in el.attrib:
                    cleaned = rx.style_fill.sub("", el.attrib["style"])
                    cleaned = rx.style_stroke.sub("", cleaned).strip()
                    if cleaned:
                        el.set("style", cleaned)
                    else:
                        del el.attrib["style"]

    return ET.tostring(root_el, encoding="unicode")


def load_icon_svg_text(
    name: str,
    pack: str | None = None,
    style: str | None = None,
    color: str | None = None,
    secondary_color: str | None = None,
    icons_root: Path | str | None = None,
) -> str:
    """Safely parse, sanitize, optionally colorize, and cache a bundled SVG icon (headless-safe)."""
    primary = _validate_color(color)
    secondary = _validate_color(secondary_color)
    svg_path = resolve_icon_path(name, pack=pack, style=style, icons_root=icons_root)
    st = os.stat(svg_path)
    return _load_sanitized_svg_cached(str(svg_path), st.st_size, st.st_mtime_ns, primary, secondary)


def _svg_text_to_mobject(svg_text: str):
    """Canonical temp-file loader turning sanitized SVG markup into a Manim `SVGMobject`."""
    m = _manim()
    tmp_svg_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".svg", encoding="utf-8", delete=False,
        ) as tmp_f:
            tmp_f.write(svg_text)
            tmp_svg_path = Path(tmp_f.name)
        return m.SVGMobject(str(tmp_svg_path))
    finally:
        if tmp_svg_path is not None:
            tmp_svg_path.unlink(missing_ok=True)


def load_sanitized_svg_mobject(svg_path: Path | str, *, icons_root: Path | str | None = None):
    """Load an SVG file into a Manim SVGMobject after containment check & XML sanitization."""
    path = Path(svg_path)
    if icons_root is not None:
        path = _assert_contained(path, icons_root)
    if not path.is_file():
        raise FileNotFoundError(f"SVG file not found: {path}")
    st = path.stat()
    sanitized = _load_sanitized_svg_cached(str(path), st.st_size, st.st_mtime_ns, None, None)
    return _svg_text_to_mobject(sanitized)


def _default_icon_secondary_fallbacks() -> tuple[str, ...]:
    return DEFAULT_ICON_SECONDARY_FALLBACKS


def flatten_icon_layers(mob):
    """Return all leaf vector submobjects of an SVGMobject in paint order."""
    if not mob.submobjects:
        return [mob]
    return [leaf for sub in mob.submobjects for leaf in flatten_icon_layers(sub)]


def _mobject_color_hex(color_obj) -> str:
    if hasattr(color_obj, "to_hex"):
        return str(color_obj.to_hex()).upper()
    return str(color_obj).upper()


def _harmonious_secondary_color(primary_hex: str, bg_hex: str) -> str:
    """Compute a harmonious same-hue tonal tint of `primary_hex` guaranteed >= 3.0:1 on `bg_hex`.

    Avoids clashing hue pairs (e.g. coral + muddy brown or teal + blinding cream) while
    giving duotone icons crisp depth on dark glass/badge surfaces.
    """
    for blend_bg, weight in ((bg_hex, 0.72), (bg_hex, 0.82), (C.CREAM, 0.72), (C.TEXT, 0.65)):
        cand = alpha_composite_hex(primary_hex, blend_bg, weight)
        if contrast_ratio(cand, bg_hex) >= WCAG_AA_LARGE:
            return cand
    return ensure_contrast(primary_hex, bg_hex, large=True, fallbacks=DEFAULT_ICON_SECONDARY_FALLBACKS)


def load_icon(
    name: str | Path,
    pack: str | None = None,
    style: str | None = None,
    color: str | None = None,
    secondary_color: str | None = None,
    height: float = 0.8,
    icons_root: Path | str | None = None,
    *,
    max_width: float | None = None,
    secondary_opacity: float = 0.68,
    bg: str | None = None,
    duotone: bool = False,
    enforce_wcag: bool = True,
    secondary_fallbacks: tuple[str, ...] | None = None,
    paired_text=None,
):
    """Load a bundled SVG icon from bootstrap/fa_pro/material as an adapted Manim SVGMobject.

    Automatically strips raw SVG stroke artifacts, enforces high-contrast theme-matched
    fill colors (never rendering raw black `#000` on dark frames), supports harmonious
    tonal duotone secondary shading, and normalizes the icon bounding box to `(height, max_width)`.
    """
    eff_color = C.TEXT if color is None else color
    eff_fallbacks = DEFAULT_ICON_SECONDARY_FALLBACKS if secondary_fallbacks is None else secondary_fallbacks
    eff_root = _ICONS_ROOT_STR if icons_root is None else icons_root

    # Guard against raw black / near-black unmodified SVG colors on dark frames
    if enforce_wcag:
        if bg is not None:
            safe_primary = ui_color(eff_color, bg)
        elif luminance(eff_color) < 0.05:
            safe_primary = ui_color(eff_color, C.BG)
        else:
            safe_primary = eff_color
    else:
        safe_primary = eff_color

    eff_bg = C.BG if bg is None else bg
    effective_sec = secondary_color
    if effective_sec is None and duotone:
        effective_sec = _harmonious_secondary_color(safe_primary, eff_bg)
    sec_op = max(0.0, min(1.0, float(secondary_opacity)))
    if effective_sec is not None and bg is not None and enforce_wcag:
        if contrast_ratio(alpha_composite_hex(effective_sec, bg, sec_op), bg) < WCAG_AA_LARGE:
            effective_sec = _harmonious_secondary_color(safe_primary, bg)
            sec_op = safe_ui_opacity(effective_sec, bg, sec_op)

    if isinstance(name, Path):
        contained = _assert_contained(name, eff_root)
        if not contained.is_file():
            raise FileNotFoundError(f"SVG file not found: {contained}")
        st = contained.stat()
        svg_text = _load_sanitized_svg_cached(
            str(contained),
            st.st_size,
            st.st_mtime_ns,
            _validate_color(safe_primary),
            _validate_color(effective_sec),
        )
    else:
        svg_text = load_icon_svg_text(
            name,
            pack=pack,
            style=style,
            color=safe_primary,
            secondary_color=effective_sec,
            icons_root=eff_root,
        )

    mob = _svg_text_to_mobject(svg_text)

    layers = flatten_icon_layers(mob)
    for idx, layer in enumerate(layers):
        if effective_sec is not None and idx == 0 and len(layers) >= 2:
            layer.set_fill(effective_sec, opacity=sec_op).set_stroke(width=0)
        else:
            layer.set_fill(safe_primary, opacity=1.0).set_stroke(width=0)

    if bg is not None and enforce_wcag:
        fallback_sec = _harmonious_secondary_color(safe_primary, bg)
        if contrast_ratio(fallback_sec, bg) < WCAG_AA_LARGE:
            fallback_sec = ensure_contrast(C.CLAY, bg, large=True, fallbacks=eff_fallbacks)
        for layer in layers:
            op = float(layer.get_fill_opacity() or 0.0)
            if op <= 0.0:
                continue
            col_hex = _mobject_color_hex(layer.get_fill_color())
            if contrast_ratio(alpha_composite_hex(col_hex, bg, op), bg) < WCAG_AA_LARGE:
                layer.set_fill(fallback_sec, opacity=1.0).set_stroke(width=0)

    eff_height = (
        paired_icon_height(paired_text, max_height=max_width)
        if paired_text is not None
        else float(height)
    )
    mob.scale_to_fit_height(eff_height)
    eff_max_w = float(max_width) if max_width is not None else float(eff_height) * 1.30
    if float(mob.width) > eff_max_w and float(mob.width) > 1e-6:
        mob.scale_to_fit_width(eff_max_w)
    mob._is_adapted_icon = True
    mob._icon_color = safe_primary
    return mob


def paired_icon_height(
    text_mobj,
    *,
    scale: float = PAIRED_ICON_SCALE,
    min_height: float = 0.42,
    max_height: float | None = None,
    font_size: float | None = None,
) -> float:
    """Compute styled icon/badge height sized 1/3 larger (`4/3 ~= 1.33x`) than paired text.

    Accepts a Manim text mobject (single-line or multi-line wrapped VGroup), a numeric
    line height, or `font_size` (points), and clamps the result cleanly within
    `[min_height, max_height]` so icons never collide or overflow card/safe-area bounds.
    Headless-safe (zero Manim import).
    """
    if isinstance(text_mobj, (int, float)) and not isinstance(text_mobj, bool):
        base_h = float(text_mobj)
    elif text_mobj is None:
        base_h = (float(font_size) / 72.0) if (font_size is not None and float(font_size) > 0) else 0.0
    else:
        line_h = getattr(text_mobj, "_line_height", None)
        if line_h is not None and float(line_h) > 0:
            base_h = float(line_h)
        elif (
            getattr(text_mobj, "_is_multiline_text", False)
            or getattr(text_mobj, "_is_ar_multiline", False)
        ) and getattr(text_mobj, "submobjects", None):
            base_h = max(float(getattr(sub, "height", 0.0)) for sub in text_mobj.submobjects)
        else:
            base_h = float(getattr(text_mobj, "height", 0.0))
        if base_h <= 0.0:
            eff_pt = font_size or getattr(text_mobj, "_effective_font_size", None) or getattr(text_mobj, "font_size", None)
            if eff_pt is not None and float(eff_pt) > 0:
                base_h = float(eff_pt) / 72.0
    if base_h <= 0.0:
        base_h = 0.45
    target = base_h * float(scale)
    if min_height is not None:
        target = max(float(min_height), target)
    if max_height is not None:
        target = min(float(max_height), target)
    return float(target)


def load_brand_icon(
    name: str,
    color: str | None = None,
    *,
    height: float = 0.44,
    bg: str = "#161230",
    pack: str = "fa_pro",
    style: str | None = "brands",
    enforce_wcag: bool = True,
    paired_text=None,
    icons_root: Path | str | None = None,
):
    """Load an official brand vector SVG (either tinted `fa_pro/brands` or multi-color `assets/icons/brands/`).

    Multi-color brand marks (e.g. `name="brands/google_color"` or `pack="brands"`) preserve their
    original palette after strict XML sanitization, strip strokes, and scale cleanly to `1.33x`
    of `paired_text` (never circle-wrapped).
    """
    eff_root = _ICONS_ROOT_STR if icons_root is None else os.path.realpath(os.fspath(icons_root))
    norm = _validate_token(name, label="brand icon name")
    if norm.lower().endswith(".svg"):
        norm = norm[:-4]

    if pack == "brands" or norm.startswith("brands/"):
        rel_parts = norm.split("/") if norm.startswith("brands/") else ["brands", *norm.split("/")]
        candidate = os.path.join(eff_root, *rel_parts) + ".svg"
        contained = _assert_contained_str(candidate, eff_root)
        if not os.path.isfile(contained):
            raise FileNotFoundError(f"Brand icon not found: {norm}.svg under {eff_root}")
        mob = load_sanitized_svg_mobject(contained, icons_root=eff_root)
        mob.set_stroke(width=0)
        eff_h = (
            paired_icon_height(paired_text, min_height=0.44, max_height=0.58)
            if paired_text is not None
            else float(height)
        )
        mob.scale_to_fit_height(eff_h)
        mob._is_adapted_icon = True
        return mob

    return load_icon(
        norm,
        pack=pack,
        style=style,
        color=color,
        height=height,
        icons_root=eff_root,
        bg=bg,
        enforce_wcag=enforce_wcag,
        paired_text=paired_text,
    )


def load_product_logo(
    filename: str,
    *,
    height: float = 0.44,
    products_dir: Path | str | None = None,
):
    """Load a contained, sanitized official product logo (SVG or raster) from `assets/products/`."""
    root = _PRODUCTS_ROOT_STR if products_dir is None else os.path.realpath(os.fspath(products_dir))
    norm = _validate_token(filename, label="product logo filename")
    candidate = os.path.join(root, *norm.split("/"))
    contained = _assert_contained_str(candidate, root)
    path = Path(contained)
    if not path.is_file():
        raise FileNotFoundError(f"Product logo not found: {path}")

    if path.suffix.lower() == ".svg":
        raw_svg = path.read_text(encoding="utf-8")
        validated = validate_and_sanitize_svg_strict(raw_svg)
        sanitized = sanitize_svg_markup(validated, reject_dtd=True)
        mob = _svg_text_to_mobject(sanitized)
    else:
        with safe_open_image(path):
            pass
        mob = _manim().ImageMobject(str(path))
    mob.scale_to_fit_height(float(height))
    mob._is_adapted_icon = True
    return mob


def brand_lockup(
    logo,
    label,
    *,
    rtl: bool = True,
    buff: float = 0.18,
    scale_ratio: float = PAIRED_ICON_SCALE,
    min_height: float = 0.42,
):
    """Align an uncircled product/brand logo at `~1.33x` label height on the exact horizontal centerline."""
    m = _manim()
    target_h = max(float(min_height), float(label.height) * float(scale_ratio))
    logo.scale_to_fit_height(target_h)
    if rtl:
        return rtl_row(logo, label, buff=buff, aligned_edge=m.ORIGIN)
    cls = m.VGroup if isinstance(logo, m.SVGMobject) else m.Group
    return cls(logo, label).arrange(m.RIGHT, buff=buff, aligned_edge=m.ORIGIN)


# ---------------------------------------------------------------------------
# SVG Rasterization & Persistent Brand-Logo Pipeline (relocated from layout.py)
# ---------------------------------------------------------------------------

def _validate_and_sanitize_svg_for_raster(raw_markup: str) -> str:
    """Strictly reject DTD/ENTITY, <script>, and external http/https/file references before sanitizing SVG."""
    return validate_and_sanitize_svg_strict(raw_markup)


def _try_cli_svg_rasterizers(tmp_svg_path: Path, out_png: Path, size: int, timeout: int) -> bool:
    """Attempt native CLI SVG rasterizers (rsvg-convert, resvg, inkscape, ImageMagick)."""
    candidates: list[list[str]] = []
    if shutil.which("rsvg-convert"):
        candidates.append(["rsvg-convert", "-w", str(size), "-h", str(size), "-o", str(out_png), "--", str(tmp_svg_path)])
    if shutil.which("resvg"):
        candidates.append(["resvg", "-w", str(size), "-h", str(size), "--", str(tmp_svg_path), str(out_png)])
    if shutil.which("inkscape"):
        candidates.append([
            "inkscape", "--export-type=png", f"--export-filename={out_png}",
            f"--export-width={size}", f"--export-height={size}",
            "--export-background-opacity=0", "--", str(tmp_svg_path),
        ])
    im_bin = shutil.which("magick") or shutil.which("convert")
    if im_bin:
        candidates.append([
            im_bin, "-background", "none", "-density", "300",
            f"svg:{tmp_svg_path.resolve()}", "-resize", f"{size}x{size}", f"PNG32:{out_png.resolve()}",
        ])
    for cmd in candidates:
        try:
            res = subprocess.run(cmd, capture_output=True, check=False, timeout=timeout)
            if res.returncode == 0 and out_png.exists() and out_png.stat().st_size > 0:
                return True
        except subprocess.TimeoutExpired:
            pass
        out_png.unlink(missing_ok=True)
    return False


def _try_browser_svg_rasterizers(sanitized_markup: str, out_png: Path, size: int, timeout: int) -> bool:
    """Attempt network-isolated headless Chromium (Playwright or Chrome CLI) SVG rasterization."""
    html_doc = (
        "<!doctype html><html><head><meta charset='utf-8'><style>"
        "html,body{margin:0;padding:0;width:100%;height:100%;background:transparent;overflow:hidden;}"
        f"svg{{display:block;width:100%;height:100%;}}</style></head><body>{sanitized_markup}</body></html>"
    )
    try:
        from playwright.sync_api import sync_playwright
        timeout_ms = int(timeout * 1000)
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=list(CHROMIUM_SVG_ISOLATION_ARGS))
            try:
                context = browser.new_context(
                    viewport={"width": size, "height": size}, java_script_enabled=False, offline=True,
                )
                page = context.new_page()
                page.route("**/*", lambda route: route.abort())
                page.set_content(html_doc, wait_until="load", timeout=timeout_ms)
                page.screenshot(path=str(out_png), omit_background=True, timeout=timeout_ms)
            finally:
                browser.close()
        if out_png.exists() and out_png.stat().st_size > 0:
            return True
    except Exception:
        out_png.unlink(missing_ok=True)

    chrome_bin = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome_bin:
        return False
    tmp_html_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".html", encoding="utf-8", delete=False) as tmp_html:
            tmp_html.write(html_doc)
            tmp_html_path = Path(tmp_html.name).resolve()
        res = subprocess.run(
            [
                chrome_bin, "--headless", *CHROMIUM_SVG_ISOLATION_ARGS,
                "--default-background-color=00000000",
                f"--window-size={size},{size}", f"--screenshot={out_png}", tmp_html_path.as_uri(),
            ],
            capture_output=True, check=False, timeout=timeout,
        )
        if res.returncode == 0 and out_png.exists() and out_png.stat().st_size > 0:
            return True
    except subprocess.TimeoutExpired:
        pass
    finally:
        if tmp_html_path is not None:
            tmp_html_path.unlink(missing_ok=True)
    out_png.unlink(missing_ok=True)
    return False


def _rasterize_svg_to_png(
    svg_path: Path | str,
    out_png: Path | str,
    size: int = _DEFAULT_SVG_RASTER_SIZE,
    timeout: int = DEFAULT_SVG_RASTER_TIMEOUT,
) -> bool:
    """Validate/sanitize SVG markup and atomically rasterize to RGBA PNG via sibling temp file + os.replace()."""
    svg_path = Path(svg_path)
    out_png = Path(out_png).resolve()
    if not svg_path.is_file():
        return False

    sanitized_markup = _validate_and_sanitize_svg_for_raster(svg_path.read_text(encoding="utf-8"))
    out_png.parent.mkdir(parents=True, exist_ok=True)

    tmp_svg_path: Path | None = None
    tmp_png_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".svg", encoding="utf-8", delete=False) as tmp_svg:
            tmp_svg.write(sanitized_markup)
            tmp_svg_path = Path(tmp_svg.name).resolve()

        with tempfile.NamedTemporaryFile(
            dir=out_png.parent,
            prefix=f".{out_png.stem}.",
            suffix=".tmp.png",
            delete=False,
        ) as tmp_png:
            tmp_png_path = Path(tmp_png.name).resolve()

        rendered = False
        try:
            import cairosvg
            cairosvg.svg2png(
                bytestring=sanitized_markup.encode("utf-8"),
                write_to=str(tmp_png_path), output_width=size, output_height=size,
            )
            rendered = tmp_png_path.exists() and tmp_png_path.stat().st_size > 0
        except Exception:
            tmp_png_path.unlink(missing_ok=True)

        if not rendered:
            rendered = _try_cli_svg_rasterizers(tmp_svg_path, tmp_png_path, size, timeout)
        if not rendered:
            rendered = _try_browser_svg_rasterizers(sanitized_markup, tmp_png_path, size, timeout)

        if rendered and tmp_png_path.exists() and tmp_png_path.stat().st_size > 0:
            os.replace(tmp_png_path, out_png)
            tmp_png_path = None
            return True
        return False
    finally:
        if tmp_svg_path is not None:
            tmp_svg_path.unlink(missing_ok=True)
        if tmp_png_path is not None:
            tmp_png_path.unlink(missing_ok=True)


def _atomic_write_png(img, dst: Path) -> Path:
    """Save a PIL Image to dst atomically."""
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=dst.parent, prefix=f".{dst.stem}.", suffix=".tmp.png", delete=False
        ) as tmp_f:
            tmp_path = Path(tmp_f.name)
        img.save(tmp_path)
        os.replace(tmp_path, dst)
        tmp_path = None
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
    return dst


def _trim_transparent_png(src_png, dst_png, pad=12):
    """Crop transparent margins around non-transparent pixels and write atomically."""
    dst = Path(dst_png)
    with safe_open_image(src_png) as opened:
        img = opened.convert("RGBA")
    bbox = img.getbbox()
    if bbox:
        x0 = max(0, bbox[0] - pad)
        y0 = max(0, bbox[1] - pad)
        x1 = min(img.width, bbox[2] + pad)
        y1 = min(img.height, bbox[3] + pad)
        img = img.crop((x0, y0, x1, y1))
    return _atomic_write_png(img, dst)


def _strip_svg_gradients(svg_text):
    """Replace url(#gradId) gradient references with primary <stop> solid hex colors."""
    svg_text = sanitize_svg_markup(svg_text, reject_dtd=True)
    grad_colors = {}
    try:
        root = ET.fromstring(svg_text)
        for elem in root.iter():
            tag = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag
            if tag not in ("linearGradient", "radialGradient"):
                continue
            grad_id = elem.attrib.get("id")
            if not grad_id:
                continue
            primary_color = None
            for child in elem:
                ctag = child.tag.split("}")[-1] if "}" in child.tag else child.tag
                if ctag != "stop":
                    continue
                color = child.attrib.get("stop-color")
                opacity = child.attrib.get("stop-opacity", "1")
                if not color and "style" in child.attrib:
                    m_col = re.search(r"stop-color\s*:\s*([^;]+)", child.attrib["style"])
                    if m_col:
                        color = m_col.group(1).strip()
                    m_op = re.search(r"stop-opacity\s*:\s*([^;]+)", child.attrib["style"])
                    if m_op:
                        opacity = m_op.group(1).strip()
                if not color:
                    continue
                try:
                    op_val = float(opacity)
                except ValueError:
                    op_val = 1.0
                if op_val > 0:
                    primary_color = color.strip()
                    break
                if primary_color is None:
                    primary_color = color.strip()
            if primary_color:
                grad_colors[grad_id] = primary_color
    except ET.ParseError:
        pass

    def _replace_url(match):
        gid = match.group(1)
        return grad_colors.get(gid, C.VIOLET)

    flattened = re.sub(
        r"""url\(\s*['"]?#([^)'"]+)['"]?\s*\)""",
        _replace_url,
        svg_text,
    )
    flattened = re.sub(r"<defs\b[^>]*>.*?</defs>", "", flattened, flags=re.DOTALL)
    return flattened


def _load_flat_logo_svg(svg_path=None):
    """Load LOGO_SVG as a hardened SVGMobject with all gradients flattened to stop hex colors."""
    src = Path(svg_path) if svg_path is not None else LOGO_SVG
    raw_bytes = src.read_bytes()
    digest = hashlib.sha256(raw_bytes).hexdigest()[:16]
    LOGO_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    flat_svg = LOGO_CACHE_DIR / f"_logo_nobg_flat_{digest}.svg"
    if not (flat_svg.is_file() and flat_svg.stat().st_size > 0):
        svg_text = sanitize_svg_markup(raw_bytes.decode("utf-8"), reject_dtd=True)
        flat_text = _strip_svg_gradients(svg_text)
        _atomic_write_text(flat_svg, flat_text, encoding="utf-8")
    return _manim().SVGMobject(str(flat_svg))


def _rasterize_logo_png():
    """Return a crisp 4K-ready trimmed transparent PNG for assets/brand/logo_nobg.svg."""
    svg_exists = LOGO_SVG.exists()
    bundled_ok = LOGO_BUNDLED_PNG.exists() and LOGO_BUNDLED_PNG.stat().st_size > 0
    if not svg_exists:
        return LOGO_BUNDLED_PNG if bundled_ok else None

    svg_bytes = LOGO_SVG.read_bytes()
    cache_digest = hashlib.sha256(svg_bytes + f"|{_LOGO_RENDER_SIZE}".encode()).hexdigest()[:16]
    cached_png = LOGO_CACHE_DIR / f"logo_nobg_trimmed_{cache_digest}.png"
    if cached_png.is_file() and cached_png.stat().st_size > 0:
        return cached_png

    LOGO_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    raw_png: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=LOGO_CACHE_DIR, prefix="._logo_nobg_raw.", suffix=".tmp.png", delete=False
        ) as tmp_f:
            raw_png = Path(tmp_f.name)
        rendered = _rasterize_svg_to_png(LOGO_SVG, raw_png, size=_LOGO_RENDER_SIZE)
        if not rendered:
            return LOGO_BUNDLED_PNG if bundled_ok else None
        _trim_transparent_png(raw_png, cached_png, pad=12)
        return cached_png
    finally:
        if raw_png is not None:
            raw_png.unlink(missing_ok=True)


def _split_logo_svg_layers(svg_text: str) -> tuple[str, str, str] | None:
    """Split assets/brand/logo_nobg.svg into 3 standalone SVGs preserving all masks."""
    svg_text = sanitize_svg_markup(svg_text, reject_dtd=True)
    ET.register_namespace("", "http://www.w3.org/2000/svg")
    try:
        root = ET.fromstring(svg_text)
    except ET.ParseError:
        return None

    def _local_tag(elem) -> str:
        return elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag

    defs_elems = []
    back_elems = []
    emblem_front_elems = []
    sat_elem = None

    for child in list(root):
        tag = _local_tag(child)
        if tag in ("title", "desc", "defs"):
            defs_elems.append(child)
            continue
        if tag == "g":
            tr = child.attrib.get("transform", "")
            has_circle = any(_local_tag(sub) == "circle" for sub in child)
            if (child.attrib.get("id") == "satelliteNode" or ("translate(" in tr and has_circle)) and sat_elem is None:
                sat_elem = child
                continue
            if not back_elems and child.attrib.get("id") == "orbitBack":
                back_elems.append(child)
                continue
        emblem_front_elems.append(child)

    if not back_elems or not emblem_front_elems or sat_elem is None:
        return None

    def _clone_svg(
        children,
        *,
        viewbox: str | None = None,
        size: int | None = None,
        strip_satellite_knockout: bool = False,
    ) -> str:
        new_root = ET.Element(root.tag, dict(root.attrib))
        if viewbox is not None:
            new_root.attrib["viewBox"] = viewbox
        if size is not None:
            new_root.attrib["width"] = str(size)
            new_root.attrib["height"] = str(size)
        for el in defs_elems:
            cloned_def = ET.fromstring(ET.tostring(el, encoding="unicode"))
            if strip_satellite_knockout and _local_tag(cloned_def) == "defs":
                for sub in list(cloned_def):
                    if _local_tag(sub) == "mask" and sub.attrib.get("id") == "satelliteKnockoutMask":
                        cloned_def.remove(sub)
            new_root.append(cloned_def)
        for el in children:
            cloned_child = ET.fromstring(ET.tostring(el, encoding="unicode"))
            if strip_satellite_knockout:
                for node in cloned_child.iter():
                    if node.attrib.get("id") == "orbitFront":
                        mask_val = node.attrib.get("mask", "")
                        if re.fullmatch(r"""\s*url\(\s*['"]?#satelliteKnockoutMask['"]?\s*\)\s*""", mask_val):
                            del node.attrib["mask"]
            new_root.append(cloned_child)
        return ET.tostring(new_root, encoding="unicode")

    sat_copy = ET.fromstring(ET.tostring(sat_elem, encoding="unicode"))
    half_sat = _LOGO_SAT_VIEWBOX / 2.0
    sat_copy.attrib["transform"] = f"translate({half_sat:.1f}, {half_sat:.1f})"

    return (
        _clone_svg(back_elems),
        _clone_svg(emblem_front_elems, strip_satellite_knockout=True),
        _clone_svg(
            [sat_copy],
            viewbox=f"0 0 {int(_LOGO_SAT_VIEWBOX)} {int(_LOGO_SAT_VIEWBOX)}",
            size=int(_LOGO_SAT_VIEWBOX),
        ),
    )


def _rasterize_logo_layers() -> dict | None:
    """Rasterize and cache the 3 aligned transparent PNG layers of assets/brand/logo_nobg.svg."""
    if not LOGO_SVG.exists():
        return None
    svg_bytes = LOGO_SVG.read_bytes()
    layers_svg = _split_logo_svg_layers(svg_bytes.decode("utf-8"))
    if layers_svg is None:
        return None
    back_svg, emb_svg, sat_svg = layers_svg

    cache_hasher = hashlib.sha256()
    cache_hasher.update(svg_bytes)
    cache_hasher.update(b"|")
    cache_hasher.update(back_svg.encode("utf-8"))
    cache_hasher.update(b"|")
    cache_hasher.update(emb_svg.encode("utf-8"))
    cache_hasher.update(b"|")
    cache_hasher.update(sat_svg.encode("utf-8"))
    cache_hasher.update(
        (
            f"|{_LOGO_RENDER_SIZE}|{_LOGO_SAT_RENDER_SIZE}"
            f"|{_LOGO_SVG_VIEWBOX}|{_LOGO_SAT_VIEWBOX}"
        ).encode()
    )
    cache_digest = cache_hasher.hexdigest()[:16]

    back_arc_png = LOGO_CACHE_DIR / f"logo_nobg_back_arc_{cache_digest}.png"
    emb_front_png = LOGO_CACHE_DIR / f"logo_nobg_emblem_front_{cache_digest}.png"
    sat_png = LOGO_CACHE_DIR / f"logo_nobg_satellite_{cache_digest}.png"
    layers_meta = LOGO_CACHE_DIR / f"logo_nobg_layers_meta_{cache_digest}.json"

    if (
        back_arc_png.is_file()
        and back_arc_png.stat().st_size > 0
        and emb_front_png.is_file()
        and emb_front_png.stat().st_size > 0
        and sat_png.is_file()
        and sat_png.stat().st_size > 0
        and layers_meta.is_file()
        and layers_meta.stat().st_size > 0
    ):
        try:
            meta = json.loads(layers_meta.read_text(encoding="utf-8"))
            crop_box = meta.get("crop_box") if isinstance(meta, dict) else None
            if (
                isinstance(meta, dict)
                and isinstance(crop_box, list)
                and len(crop_box) == 4
                and all(isinstance(v, (int, float)) for v in crop_box)
                and meta.get("render_size") == _LOGO_RENDER_SIZE
                and meta.get("sat_render_size") == _LOGO_SAT_RENDER_SIZE
            ):
                return {
                    "back_arc": back_arc_png,
                    "emblem_front": emb_front_png,
                    "satellite": sat_png,
                    **meta,
                }
        except (OSError, ValueError):
            pass

    LOGO_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    tmp_files: list[Path] = []
    try:
        def _tmp_file(prefix: str, suffix: str) -> Path:
            with tempfile.NamedTemporaryFile(
                dir=LOGO_CACHE_DIR, prefix=prefix, suffix=suffix, delete=False
            ) as f:
                p = Path(f.name)
            tmp_files.append(p)
            return p

        full_raw = _tmp_file("._logo_full_raw.", ".png")
        back_svg_p = _tmp_file("._logo_back.", ".svg")
        emb_svg_p = _tmp_file("._logo_emb.", ".svg")
        sat_svg_p = _tmp_file("._logo_sat.", ".svg")
        back_raw = _tmp_file("._logo_back_raw.", ".png")
        emb_raw = _tmp_file("._logo_emb_raw.", ".png")
        sat_raw = _tmp_file("._logo_sat_raw.", ".png")

        back_svg_p.write_text(back_svg, encoding="utf-8")
        emb_svg_p.write_text(emb_svg, encoding="utf-8")
        sat_svg_p.write_text(sat_svg, encoding="utf-8")

        if not _rasterize_svg_to_png(LOGO_SVG, full_raw, size=_LOGO_RENDER_SIZE):
            return None
        if not _rasterize_svg_to_png(back_svg_p, back_raw, size=_LOGO_RENDER_SIZE):
            return None
        if not _rasterize_svg_to_png(emb_svg_p, emb_raw, size=_LOGO_RENDER_SIZE):
            return None
        if not _rasterize_svg_to_png(sat_svg_p, sat_raw, size=_LOGO_SAT_RENDER_SIZE):
            return None

        with safe_open_image(full_raw) as im_full:
            full_rgba = im_full.convert("RGBA")
            bbox = full_rgba.getbbox()
            if not bbox:
                return None
            pad = 12
            x0 = max(0, bbox[0] - pad)
            y0 = max(0, bbox[1] - pad)
            x1 = min(full_rgba.width, bbox[2] + pad)
            y1 = min(full_rgba.height, bbox[3] + pad)
            render_w = full_rgba.width

        with safe_open_image(back_raw) as im_b:
            _atomic_write_png(im_b.convert("RGBA").crop((x0, y0, x1, y1)), back_arc_png)
        with safe_open_image(emb_raw) as im_e:
            _atomic_write_png(im_e.convert("RGBA").crop((x0, y0, x1, y1)), emb_front_png)
        with safe_open_image(sat_raw) as im_s:
            _atomic_write_png(im_s.convert("RGBA"), sat_png)

        meta = {
            "crop_box": [x0, y0, x1, y1],
            "render_size": render_w,
            "sat_render_size": _LOGO_SAT_RENDER_SIZE,
            "svg_viewbox": _LOGO_SVG_VIEWBOX,
            "sat_viewbox": _LOGO_SAT_VIEWBOX,
        }
        meta_tmp = _tmp_file("._logo_meta.", ".json")
        meta_tmp.write_text(json.dumps(meta), encoding="utf-8")
        os.replace(meta_tmp, layers_meta)
        tmp_files.remove(meta_tmp)

        return {
            "back_arc": back_arc_png,
            "emblem_front": emb_front_png,
            "satellite": sat_png,
            **meta,
        }
    except Exception:
        return None
    finally:
        for p in tmp_files:
            p.unlink(missing_ok=True)


def _logo_svg_to_local_norm(sx: float, sy: float, crop_box: list[int], render_size: float, svg_viewbox: float):
    """Map an SVG point (sx, sy) into normalized [-0.5, 0.5] offsets relative to cropped base center."""
    x0, y0, x1, y1 = crop_box
    crop_w = max(1.0, float(x1 - x0))
    crop_h = max(1.0, float(y1 - y0))
    cx_px = 0.5 * (x0 + x1)
    cy_px = 0.5 * (y0 + y1)
    scale_px = float(render_size) / float(svg_viewbox)
    px = sx * scale_px
    py = sy * scale_px
    return (px - cx_px) / crop_w, -(py - cy_px) / crop_h


def _attach_logo_satellite_orbit(
    logo,
    back_arc,
    emblem_front,
    sat,
    meta: dict,
    *,
    period: float = _LOGO_ORBIT_PERIOD_SEC,
):
    """Attach a continuous occluded elliptical orbital updater to the channel logo's companion Farqad beacon."""
    m = _manim()
    crop_box = meta["crop_box"]
    render_size = float(meta["render_size"])
    svg_viewbox = float(meta.get("svg_viewbox", _LOGO_SVG_VIEWBOX))
    omega = (2.0 * math.pi) / max(0.5, float(period))
    state = {"t": 0.0, "theta": _LOGO_ORBIT_THETA0, "prev_scale": 1.0, "in_front": True}
    logo._orbit_state = state

    def _place(theta: float):
        u = _LOGO_ORBIT_RX * math.cos(theta)
        v = _LOGO_ORBIT_RY * math.sin(theta)
        sx = _LOGO_ORBIT_CX + u * _COS_ROT - v * _SIN_ROT
        sy = _LOGO_ORBIT_CY + u * _SIN_ROT + v * _COS_ROT
        nx, ny = _logo_svg_to_local_norm(sx, sy, crop_box, render_size, svg_viewbox)
        base_c = emblem_front.get_center()
        base_w = float(emblem_front.width)
        base_h = float(emblem_front.height)
        target = base_c + m.RIGHT * (nx * base_w) + m.UP * (ny * base_h)
        sat.move_to(target)

        s = math.sin(theta)
        in_front = s >= 0.0
        target_scale = (1.0 + 0.05 * s) if in_front else (1.0 + 0.12 * s)
        ratio = target_scale / state["prev_scale"]
        if abs(ratio - 1.0) > 1e-6:
            sat.scale(ratio)
            state["prev_scale"] = target_scale

        sat.set_z_index(1003 if in_front else 1001)
        desired_order = [back_arc, emblem_front, sat] if in_front else [back_arc, sat, emblem_front]
        if logo.submobjects != desired_order:
            logo.submobjects = desired_order
        state["in_front"] = in_front
        state["theta"] = theta

    _place(_LOGO_ORBIT_THETA0)

    def _upd(_mob, dt):
        if dt <= 0.0:
            return
        state["t"] += float(dt)
        _place(_LOGO_ORBIT_THETA0 + omega * state["t"])

    logo.add_updater(_upd)
    logo._orbit_updater = _upd
    return _upd


def header(chip_text=None, *, animated: bool = True):
    """Persistent top-left channel logo (width 1.32, z_index 1000) from assets/brand/logo_nobg.svg."""
    m = _manim()
    layers = _rasterize_logo_layers() if animated else None
    if layers is not None:
        back_arc = m.ImageMobject(str(layers["back_arc"]))
        emblem_front = m.ImageMobject(str(layers["emblem_front"]))
        sat = m.ImageMobject(str(layers["satellite"]))

        back_arc.scale_to_fit_width(1.32)
        emblem_front.scale_to_fit_width(1.32)
        emblem_front.move_to(back_arc.get_center())

        x0, _y0, x1, _y1 = layers["crop_box"]
        crop_w = max(1.0, float(x1 - x0))
        sat_w_in_base = float(layers["sat_viewbox"]) * float(layers["render_size"]) / float(layers["svg_viewbox"])
        sat.scale_to_fit_width(1.32 * (sat_w_in_base / crop_w))

        back_arc.set_z_index(1000)
        emblem_front.set_z_index(1002)
        sat.set_z_index(1003)

        logo = m.Group(back_arc, emblem_front, sat)
        logo.to_corner(m.UP + m.LEFT, buff=0.28)
        emblem_front.move_to(back_arc.get_center())
        _attach_logo_satellite_orbit(logo, back_arc, emblem_front, sat, layers)

        logo.set_z_index(1000)
        back_arc.set_z_index(1000)
        emblem_front.set_z_index(1002)
        sat.set_z_index(1003)
        logo.back_arc = back_arc
        logo.emblem_front = emblem_front
        logo.satellite = sat
        logo._is_brand_logo = True
        logo.lint_ignore = True
        for child in (back_arc, emblem_front, sat):
            child._is_brand_logo = True
            child.lint_ignore = True
        return logo

    png_path = _rasterize_logo_png()
    if png_path is not None and png_path.exists():
        logo = m.ImageMobject(str(png_path))
    else:
        logo = _load_flat_logo_svg(LOGO_SVG)
    logo.scale_to_fit_width(1.32).to_corner(m.UP + m.LEFT, buff=0.28)
    logo.set_z_index(1000)
    logo._is_brand_logo = True
    logo.lint_ignore = True
    return logo


def ensure_logo(scene):
    """One persistent logo, always frontmost, fixed in frame for 3D scenes, never faded."""
    logo = getattr(scene, "_logo_mob", None)
    if logo is None:
        logo = header()
        scene._logo_mob, scene._logo_on = logo, True
        scene.add(logo)
    else:
        if logo not in scene.mobjects:
            scene.add(logo)
        scene.bring_to_front(logo)
    if hasattr(scene, "add_fixed_in_frame_mobjects"):
        scene.add_fixed_in_frame_mobjects(logo)
    return logo


__all__ = [
    "DEFAULT_ICON_SECONDARY_FALLBACKS",
    "DEFAULT_SVG_RASTER_TIMEOUT",
    "ICONS_ROOT",
    "LOGO_BUNDLED_PNG",
    "LOGO_CACHE_DIR",
    "LOGO_SVG",
    "PAIRED_ICON_SCALE",
    "REPO_ROOT",
    "SUPPORTED_PACKS",
    "brand_lockup",
    "ensure_logo",
    "flatten_icon_layers",
    "header",
    "load_brand_icon",
    "load_icon",
    "load_icon_svg_text",
    "load_product_logo",
    "load_sanitized_svg_mobject",
    "paired_icon_height",
    "resolve_icon_path",
    "sanitize_svg_markup",
    "validate_and_sanitize_svg_strict",
]
