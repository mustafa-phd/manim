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

import os
from functools import lru_cache
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import re
    from pathlib import Path

_REPO_ROOT_STR = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))
_ICONS_ROOT_STR = os.path.join(_REPO_ROOT_STR, "assets", "icons")
_PRODUCTS_ROOT_STR = os.path.join(_REPO_ROOT_STR, "assets", "products")
SUPPORTED_PACKS = ("bootstrap", "fa_pro", "material")
PAIRED_ICON_SCALE = 4.0 / 3.0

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
        import re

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
    import re

    return re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def _et():
    """Lazily import xml.etree.ElementTree only when XML sanitization/parsing is needed."""
    import xml.etree.ElementTree as ET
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
    from pathlib import Path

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
    from pathlib import Path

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
    import re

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


def load_sanitized_svg_mobject(svg_path: Path | str, *, icons_root: Path | str | None = None):
    """Load an SVG file into a Manim SVGMobject after containment check & XML sanitization."""
    import tempfile
    from pathlib import Path
    from manim import SVGMobject

    path = Path(svg_path)
    if icons_root is not None:
        path = _assert_contained(path, icons_root)
    if not path.is_file():
        raise FileNotFoundError(f"SVG file not found: {path}")
    st = path.stat()
    sanitized = _load_sanitized_svg_cached(str(path), st.st_size, st.st_mtime_ns, None, None)
    with tempfile.NamedTemporaryFile(mode="w", suffix=".svg", encoding="utf-8", delete=True) as tmp:
        tmp.write(sanitized)
        tmp.flush()
        return SVGMobject(tmp.name)


def _default_icon_secondary_fallbacks() -> tuple[str, ...]:
    from components.tokens import C
    return (C.CLAY, C.SLATE_LIGHT, C.BORDER, C.GOLD, C.CREAM)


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
    from components.tokens import (
        C,
        WCAG_AA_LARGE,
        alpha_composite_hex,
        contrast_ratio,
        ensure_contrast,
    )

    for blend_bg, weight in ((bg_hex, 0.72), (bg_hex, 0.82), (C.CREAM, 0.72), (C.TEXT, 0.65)):
        cand = alpha_composite_hex(primary_hex, blend_bg, weight)
        if contrast_ratio(cand, bg_hex) >= WCAG_AA_LARGE:
            return cand
    return ensure_contrast(primary_hex, bg_hex, large=True, fallbacks=_default_icon_secondary_fallbacks())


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
    import tempfile
    from pathlib import Path
    from manim import SVGMobject
    from components.tokens import (
        C,
        WCAG_AA_LARGE,
        alpha_composite_hex,
        contrast_ratio,
        ensure_contrast,
        luminance,
        safe_ui_opacity,
        ui_color,
    )

    eff_color = C.TEXT if color is None else color
    eff_fallbacks = _default_icon_secondary_fallbacks() if secondary_fallbacks is None else secondary_fallbacks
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

    with tempfile.NamedTemporaryFile(mode="w", suffix=".svg", encoding="utf-8", delete=True) as tmp:
        tmp.write(svg_text)
        tmp.flush()
        mob = SVGMobject(tmp.name)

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
    import tempfile
    from pathlib import Path
    from manim import ImageMobject, SVGMobject
    from components.tokens import safe_open_image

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
        tmp_svg_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", suffix=".svg", encoding="utf-8", delete=False,
            ) as tmp_f:
                tmp_f.write(sanitized)
                tmp_svg_path = Path(tmp_f.name)
            mob = SVGMobject(str(tmp_svg_path))
        finally:
            if tmp_svg_path is not None:
                tmp_svg_path.unlink(missing_ok=True)
    else:
        with safe_open_image(path):
            pass
        mob = ImageMobject(str(path))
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
    from manim import ORIGIN, RIGHT, Group, SVGMobject, VGroup
    from components.layout import rtl_row

    target_h = max(float(min_height), float(label.height) * float(scale_ratio))
    logo.scale_to_fit_height(target_h)
    if rtl:
        return rtl_row(logo, label, buff=buff, aligned_edge=ORIGIN)
    cls = VGroup if isinstance(logo, SVGMobject) else Group
    return cls(logo, label).arrange(RIGHT, buff=buff, aligned_edge=ORIGIN)


def __getattr__(name: str):
    if name == "REPO_ROOT":
        from pathlib import Path
        val = Path(_REPO_ROOT_STR)
        globals()["REPO_ROOT"] = val
        return val
    if name == "ICONS_ROOT":
        from pathlib import Path
        val = Path(_ICONS_ROOT_STR)
        globals()["ICONS_ROOT"] = val
        return val
    if name == "_DEFAULT_ICON_SECONDARY_FALLBACKS":
        val = _default_icon_secondary_fallbacks()
        globals()["_DEFAULT_ICON_SECONDARY_FALLBACKS"] = val
        return val
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "ICONS_ROOT",
    "SUPPORTED_PACKS",
    "PAIRED_ICON_SCALE",
    "paired_icon_height",
    "resolve_icon_path",
    "sanitize_svg_markup",
    "validate_and_sanitize_svg_strict",
    "flatten_icon_layers",
    "load_sanitized_svg_mobject",
    "load_icon_svg_text",
    "load_icon",
    "load_brand_icon",
    "load_product_logo",
    "brand_lockup",
]
