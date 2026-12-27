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
import re
from functools import lru_cache
from pathlib import Path

from components.tokens import (
    C,
    WCAG_AA_LARGE,
    alpha_composite_hex,
    contrast_ratio,
    ensure_contrast,
    safe_ui_opacity,
    ui_color,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
ICONS_ROOT = REPO_ROOT / "assets" / "icons"
SUPPORTED_PACKS = ("bootstrap", "fa_pro", "material")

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
_HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
_UNSAFE_SEGMENT_RE = re.compile(r"^[a-zA-Z]:")
_SVG_DANGEROUS_TAGS = frozenset({
    "script", "foreignobject", "iframe", "object", "embed",
    "applet", "base", "meta", "link", "handler", "listener",
})
_SVG_SMIL_TAGS = frozenset({
    "set", "animate", "animatemotion", "animatetransform", "animatecolor",
})
_SVG_URI_ATTRS = frozenset({
    "href", "src", "action", "formaction", "poster", "data", "codebase", "cite", "longdesc",
})
_SVG_DTD_CHECK_RE = re.compile(
    r"(?:<!(?:DOCTYPE|ENTITY|ELEMENT|ATTLIST)\b|<\?xml-stylesheet\b)",
    flags=re.IGNORECASE,
)
_SVG_DOCTYPE_STRIP_RE = re.compile(
    r"<!DOCTYPE\b[^>\[]*(?:\[[^\]]*\])?\s*>",
    flags=re.IGNORECASE | re.DOTALL,
)
_SVG_ENTITY_STRIP_RE = re.compile(
    r"<!(?:ENTITY|ELEMENT|ATTLIST)\b[^>]*>",
    flags=re.IGNORECASE | re.DOTALL,
)
_SVG_PI_STRIP_RE = re.compile(
    r"<\?xml-stylesheet\b.*?\?>",
    flags=re.IGNORECASE | re.DOTALL,
)
_SVG_DANGEROUS_BLOCKS_RE = re.compile(
    r"<\s*(?:[a-zA-Z0-9_-]+:)?(?P<tag>script|foreignObject|iframe|object|embed|applet|base|meta|link|handler|listener)\b[^>]*>.*?"
    r"<\s*/\s*(?:[a-zA-Z0-9_-]+:)?(?P=tag)\s*>",
    flags=re.IGNORECASE | re.DOTALL,
)
_SVG_DANGEROUS_SELF_CLOSING_RE = re.compile(
    r"<\s*(?:[a-zA-Z0-9_-]+:)?(?:script|foreignObject|iframe|object|embed|applet|base|meta|link|handler|listener)\b[^>]*/>",
    flags=re.IGNORECASE | re.DOTALL,
)
_SVG_DANGEROUS_UNCLOSED_RE = re.compile(
    r"<\s*(?:[a-zA-Z0-9_-]+:)?(?:script|foreignObject|iframe|object|embed|applet|base|meta|link|handler|listener)\b[^>]*>.*$",
    flags=re.IGNORECASE | re.DOTALL,
)
_SVG_SMIL_UNSAFE_RE = re.compile(
    r"<\s*(?:[a-zA-Z0-9_-]+:)?(?:set|animate\w*)\b[^>]*?(?:attributeName\s*=\s*['\"]?\s*(?:on\w+|(?:[a-zA-Z0-9_-]+:)?(?:href|src|action|formaction|poster|data))|(?:javascript|vbscript|data)\s*:)[^>]*/?>",
    flags=re.IGNORECASE | re.DOTALL,
)
_SVG_EVENT_HANDLER_ATTR_RE = re.compile(
    r"""\s+(?:[a-zA-Z0-9_-]+:)?on[a-zA-Z0-9_-]+\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)""",
    flags=re.IGNORECASE,
)
_SVG_HREF_ATTR_RE = re.compile(
    r"""\s+(?:[a-zA-Z0-9_-]+:)?(?:href|src|action|formaction|poster|data)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""",
    flags=re.IGNORECASE,
)
_SVG_CTRL_WS_RE = re.compile(r"[\x00-\x20]+")
_SVG_UNSAFE_URI_RE = re.compile(r"""(?:javascript|vbscript|data)\s*:""", flags=re.IGNORECASE)
_SVG_EXTERNAL_URL_RE = re.compile(r"url\(\s*['\"]?(?!#)[^)'\"]+['\"]?\s*\)", re.IGNORECASE)
_SVG_CSS_DANGEROUS_RE = re.compile(r"(?:@import\b[^;]*;?|expression\s*\([^)]*\))", flags=re.IGNORECASE)
_SVG_SHAPE_TAGS = frozenset({"path", "circle", "rect", "polygon", "polyline", "ellipse"})


def _et():
    """Lazily import xml.etree.ElementTree only when XML sanitization/parsing is needed."""
    import xml.etree.ElementTree as ET
    return ET


def _has_unsafe_uri(value: str) -> bool:
    """Detect javascript:/vbscript:/data: URI schemes even with embedded control/whitespace chars."""
    collapsed = _SVG_CTRL_WS_RE.sub("", value)
    return bool(_SVG_UNSAFE_URI_RE.search(collapsed))


def _sanitize_css_text(css: str) -> str:
    """Strip @import, expression(), unsafe URI schemes, and external url(...) from CSS text."""
    cleaned = _SVG_CSS_DANGEROUS_RE.sub("", css)
    cleaned = _SVG_EXTERNAL_URL_RE.sub("none", cleaned)
    if _has_unsafe_uri(cleaned):
        cleaned = _SVG_UNSAFE_URI_RE.sub("", cleaned)
    return cleaned


def _validate_color(color: str | None) -> str | None:
    if color is None:
        return None
    s = str(color).strip()
    if not _HEX_COLOR_RE.match(s):
        raise ValueError(f"Invalid SVG hex color: {color!r}")
    return s


def _validate_token(raw: str, label: str = "icon path") -> str:
    if not isinstance(raw, str):
        raise ValueError(f"Invalid {label} type: {type(raw).__name__}")
    val = raw.strip()
    if not val or "\x00" in val:
        raise ValueError(f"Invalid or empty {label}: {raw!r}")
    if val.startswith(("/", "\\")) or Path(val).is_absolute() or _UNSAFE_SEGMENT_RE.match(val):
        raise ValueError(f"Absolute {label} is forbidden: {raw!r}")
    parts = [p for p in re.split(r"[/\\]+", val) if p]
    if not parts or any(p in (".", "..") for p in parts):
        raise ValueError(f"Path traversal is forbidden in {label}: {raw!r}")
    return "/".join(parts)


def _assert_contained(path: Path, icons_root: Path) -> Path:
    root_resolved = Path(icons_root).resolve()
    resolved = path.resolve()
    if not resolved.is_relative_to(root_resolved):
        raise ValueError(f"Icon path escapes {root_resolved}: {path}")
    return resolved


@lru_cache(maxsize=16)
def _build_pack_index(icons_root_str: str, pack: str) -> dict[str, tuple[str, ...]]:
    """Build {icon_stem: (relative_posix_paths, ...)} for a single pack using os.scandir."""
    root = Path(icons_root_str).resolve()
    pack_dir = (root / pack).resolve()
    if not pack_dir.is_relative_to(root) or not pack_dir.is_dir():
        return {}

    buckets: dict[str, list[tuple[int, str]]] = {}
    style_order = {s: idx for idx, s in enumerate(_PACK_DEFAULT_STYLES.get(pack, ()))}
    visited_dirs: set[Path] = {pack_dir}
    # Stack items: (fs_dir_path, rel_posix_prefix, style_rank)
    stack: list[tuple[str, str, int]] = [
        (str(pack_dir), pack, style_order.get("", 999))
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
                            resolved = Path(entry.path).resolve()
                        except OSError:
                            continue
                        if not resolved.is_relative_to(root):
                            continue
                        if resolved.is_dir():
                            if resolved not in visited_dirs:
                                visited_dirs.add(resolved)
                                sub_rank = style_order.get("" if name == pack else name, 999)
                                stack.append((entry.path, f"{rel_prefix}/{name}", sub_rank))
                        elif name.endswith(".svg") and resolved.is_file():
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


def index_icons(
    packs: tuple[str, ...] | list[str] | None = None,
    icons_root: Path = ICONS_ROOT,
) -> dict[str, dict[str, tuple[str, ...]]]:
    """Return {pack: {icon_name: (rel_paths, ...)}} across requested bundled packs."""
    root = Path(icons_root).resolve()
    selected = tuple(SUPPORTED_PACKS if packs is None else packs)
    for pack in selected:
        if pack not in SUPPORTED_PACKS:
            raise ValueError(f"Unsupported icon pack {pack!r}; expected one of {SUPPORTED_PACKS}")
    return {pack: _build_pack_index(str(root), pack) for pack in selected}


def resolve_icon_path(
    name: str,
    pack: str | None = None,
    style: str | None = None,
    icons_root: Path = ICONS_ROOT,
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

    root = Path(icons_root).resolve()

    # Case 1: Explicit slash-delimited path (e.g. "fa_pro/duotone/bank" or "bootstrap/alarm")
    if "/" in norm:
        candidate = root / f"{norm}.svg"
        contained = _assert_contained(candidate, root)
        if not contained.is_file():
            raise FileNotFoundError(f"Icon not found: {norm}.svg under {root}")
        return contained

    if pack is not None:
        pack_norm = _validate_token(pack, label="icon pack")
        if pack_norm not in SUPPORTED_PACKS:
            raise ValueError(f"Unsupported icon pack {pack!r}; expected one of {SUPPORTED_PACKS}")
        search_packs = (pack_norm,)
    else:
        search_packs = SUPPORTED_PACKS

    style_norm = _validate_token(style, label="icon style") if style is not None else None

    for p in search_packs:
        if style_norm is not None:
            candidate = (root / p / f"{norm}.svg") if p == "bootstrap" else (root / p / style_norm / f"{norm}.svg")
            contained = _assert_contained(candidate, root)
            if contained.is_file():
                return contained
            continue

        # Fast-path: probe default style directories in priority order without scanning the pack
        for default_style in _PACK_DEFAULT_STYLES.get(p, ()):
            candidate = (
                (root / p / f"{norm}.svg")
                if default_style == ""
                else (root / p / default_style / f"{norm}.svg")
            )
            if candidate.is_symlink() or candidate.is_file():
                contained = _assert_contained(candidate, root)
                if contained.is_file():
                    return contained

        idx = _build_pack_index(str(root), p)
        matches = idx.get(norm)
        if matches:
            contained = _assert_contained(root / matches[0], root)
            if contained.is_file():
                return contained

    detail = f"name={name!r}, pack={pack!r}, style={style!r}"
    raise FileNotFoundError(f"Icon not found ({detail}) in {root}")


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def _preclean_svg_text(svg_markup: str, *, reject_dtd: bool = False) -> str:
    text = str(svg_markup or "")
    if reject_dtd and _SVG_DTD_CHECK_RE.search(text):
        raise ValueError("Unsafe XML DTD/ENTITY declaration in SVG")
    text = _SVG_DOCTYPE_STRIP_RE.sub("", text)
    text = _SVG_ENTITY_STRIP_RE.sub("", text)
    text = _SVG_PI_STRIP_RE.sub("", text)
    text = _SVG_DANGEROUS_BLOCKS_RE.sub("", text)
    text = _SVG_DANGEROUS_SELF_CLOSING_RE.sub("", text)
    return text


def _sanitize_svg_element(root) -> None:
    """In-place XML tree sanitizer stripping dangerous tags, SMIL vectors, event handlers, and unsafe URIs."""
    for parent in list(root.iter()):
        for child in list(parent):
            ctag = _strip_ns(child.tag).lower()
            if ctag in _SVG_DANGEROUS_TAGS:
                parent.remove(child)
                continue
            if ctag in _SVG_SMIL_TAGS:
                attr_target = _strip_ns(child.attrib.get("attributeName", "")).strip().lower()
                if attr_target.startswith("on") or attr_target in _SVG_URI_ATTRS:
                    parent.remove(child)
                    continue
        if _strip_ns(parent.tag).lower() == "style" and parent.text:
            parent.text = _sanitize_css_text(parent.text)
        for attr in list(parent.attrib):
            local_attr = _strip_ns(attr).lower()
            val = parent.attrib[attr]
            if local_attr.startswith("on"):
                del parent.attrib[attr]
            elif local_attr in _SVG_URI_ATTRS:
                stripped = val.strip()
                if local_attr == "href":
                    if not stripped.startswith("#") or _has_unsafe_uri(stripped):
                        del parent.attrib[attr]
                else:
                    if not stripped.startswith("#") or _has_unsafe_uri(stripped):
                        del parent.attrib[attr]
            elif local_attr == "style":
                parent.attrib[attr] = _sanitize_css_text(val)
            elif _has_unsafe_uri(val):
                del parent.attrib[attr]
            elif _SVG_EXTERNAL_URL_RE.search(val):
                parent.attrib[attr] = _SVG_EXTERNAL_URL_RE.sub("none", val)


def _parse_and_sanitize_svg(svg_markup: str, *, reject_dtd: bool = False):
    """Parse and sanitize SVG markup in a single XML pass, returning `(root_el, ET)`."""
    ET = _et()
    text = _preclean_svg_text(svg_markup, reject_dtd=reject_dtd)
    ET.register_namespace("", _SVG_NS)
    ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
    root = ET.fromstring(text)
    _sanitize_svg_element(root)
    return root, ET


def sanitize_svg_markup(svg_markup: str, *, reject_dtd: bool = False) -> str:
    """Sanitize raw SVG markup before XML parsing, Manim SVGMobject loading, or browser rasterization.

    Strips (or rejects when `reject_dtd=True`):
    - DTD/ENTITY/ELEMENT/ATTLIST declarations and `<?xml-stylesheet?>` PIs to prevent XXE/entity expansion
    - `<script>`, `<foreignObject>`, `<iframe>`, `<object>`, `<embed>`, `<applet>`, `<base>`, `<meta>`, `<link>`
    - SMIL `<set>`/`<animate*>` elements targeting event handlers or `href`/`xlink:href`
    - Inline event handler attributes (`on*=`)
    - External or non-fragment `href` / `xlink:href` / `src` / `data` URLs (preserves internal `#id` refs)
    - `javascript:` / `vbscript:` / `data:` URI schemes (including whitespace/entity obfuscation)
    - External `url(...)`, `@import`, and `expression(...)` in styles
    """
    ET = _et()
    text = _preclean_svg_text(svg_markup, reject_dtd=reject_dtd)

    try:
        ET.register_namespace("", _SVG_NS)
        ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
        root = ET.fromstring(text)
        _sanitize_svg_element(root)
        return ET.tostring(root, encoding="unicode")
    except ET.ParseError:
        if reject_dtd:
            raise
        cleaned = _SVG_DANGEROUS_UNCLOSED_RE.sub("", text)
        cleaned = _SVG_SMIL_UNSAFE_RE.sub("", cleaned)
        cleaned = _SVG_EVENT_HANDLER_ATTR_RE.sub("", cleaned)

        def _filter_href(match):
            val = next((g for g in match.groups() if g is not None), "").strip()
            if val.startswith("#") and not _has_unsafe_uri(val):
                return match.group(0)
            return ""

        cleaned = _SVG_HREF_ATTR_RE.sub(_filter_href, cleaned)
        cleaned = _SVG_CSS_DANGEROUS_RE.sub("", cleaned)
        cleaned = _SVG_UNSAFE_URI_RE.sub("", cleaned)
        cleaned = _SVG_EXTERNAL_URL_RE.sub("none", cleaned)
        return cleaned


@lru_cache(maxsize=512)
def _load_sanitized_svg_cached(
    svg_path_str: str,
    file_size: int,
    mtime_ns: int,
    primary: str | None,
    secondary: str | None,
) -> str:
    """Single-parse, sanitize, optionally colorize, and cache an SVG file by path + stat identity."""
    svg_path = Path(svg_path_str)
    raw_text = svg_path.read_text(encoding="utf-8")
    ET = _et()
    try:
        root_el, ET = _parse_and_sanitize_svg(raw_text, reject_dtd=True)
    except ValueError as exc:
        raise ValueError(f"{exc}: {svg_path}") from exc
    except ET.ParseError as exc:
        raise ValueError(f"Malformed SVG XML in {svg_path}: {exc}") from exc

    if _strip_ns(root_el.tag).lower() != "svg":
        raise ValueError(f"Expected <svg> root element in {svg_path}, got <{root_el.tag}>")

    if primary is not None or secondary is not None:
        shapes = [el for el in root_el.iter() if _strip_ns(el.tag).lower() in _SVG_SHAPE_TAGS]
        for idx, el in enumerate(shapes):
            cls = el.attrib.get("class", "")
            is_sec = ("fa-secondary" in cls) or (secondary is not None and idx == 0 and len(shapes) >= 2)
            fill_col = secondary if (is_sec and secondary is not None) else primary
            if fill_col is not None:
                el.set("fill", fill_col)
                if "style" in el.attrib:
                    cleaned = re.sub(r"fill\s*:\s*[^;]+;?", "", el.attrib["style"]).strip()
                    if cleaned:
                        el.set("style", cleaned)
                    else:
                        del el.attrib["style"]

    return ET.tostring(root_el, encoding="unicode")


def clear_svg_cache() -> None:
    """Clear the in-process parsed/sanitized SVG icon text cache."""
    _load_sanitized_svg_cached.cache_clear()


def load_icon_svg_text(
    name: str,
    pack: str | None = None,
    style: str | None = None,
    color: str | None = None,
    secondary_color: str | None = None,
    icons_root: Path = ICONS_ROOT,
) -> str:
    """Safely parse, sanitize, optionally colorize, and cache a bundled SVG icon (headless-safe)."""
    primary = _validate_color(color)
    secondary = _validate_color(secondary_color)
    svg_path = resolve_icon_path(name, pack=pack, style=style, icons_root=icons_root)
    st = svg_path.stat()
    return _load_sanitized_svg_cached(str(svg_path), st.st_size, st.st_mtime_ns, primary, secondary)


def load_sanitized_svg_mobject(svg_path: Path | str, *, icons_root: Path | None = None):
    """Load an SVG file into a Manim SVGMobject after containment check & XML sanitization."""
    import tempfile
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


_DEFAULT_ICON_SECONDARY_FALLBACKS = (C.CLAY, C.SLATE_LIGHT, C.BORDER, C.GOLD, C.CREAM)


def flatten_icon_layers(mob):
    """Return all leaf vector submobjects of an SVGMobject in paint order."""
    if not mob.submobjects:
        return [mob]
    return [leaf for sub in mob.submobjects for leaf in flatten_icon_layers(sub)]


def _mobject_color_hex(color_obj) -> str:
    if hasattr(color_obj, "to_hex"):
        return str(color_obj.to_hex()).upper()
    return str(color_obj).upper()


def load_icon(
    name: str | Path,
    pack: str | None = None,
    style: str | None = None,
    color: str = C.TEXT,
    secondary_color: str | None = None,
    height: float = 0.8,
    icons_root: Path = ICONS_ROOT,
    *,
    secondary_opacity: float = 0.55,
    bg: str | None = None,
    duotone: bool = False,
    enforce_wcag: bool = True,
    secondary_fallbacks: tuple[str, ...] = _DEFAULT_ICON_SECONDARY_FALLBACKS,
):
    """Load a bundled SVG icon from bootstrap/fa_pro/material as a Manim SVGMobject.

    Supports optional WCAG 2.2 AA SC 1.4.11 (`>= 3.0:1`) contrast enforcement when
    `bg` is provided, as well as duotone secondary colouring and opacity tuning.
    """
    import tempfile
    from manim import SVGMobject

    safe_primary = ui_color(color, bg) if (bg is not None and enforce_wcag) else color
    effective_sec = secondary_color
    if effective_sec is None and duotone:
        effective_sec = C.GOLD if safe_primary != C.GOLD else C.CORAL
    sec_op = max(0.0, min(1.0, float(secondary_opacity)))
    if effective_sec is not None and bg is not None and enforce_wcag:
        if contrast_ratio(alpha_composite_hex(effective_sec, bg, sec_op), bg) < WCAG_AA_LARGE:
            effective_sec = ensure_contrast(
                effective_sec, bg, large=True, fallbacks=secondary_fallbacks
            )
            sec_op = safe_ui_opacity(effective_sec, bg, sec_op)

    if isinstance(name, Path):
        contained = _assert_contained(name, icons_root)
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
            icons_root=icons_root,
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
        fallback_sec = ensure_contrast(C.CLAY, bg, large=True, fallbacks=secondary_fallbacks)
        for layer in layers:
            op = float(layer.get_fill_opacity() or 0.0)
            if op <= 0.0:
                continue
            col_hex = _mobject_color_hex(layer.get_fill_color())
            if contrast_ratio(alpha_composite_hex(col_hex, bg, op), bg) < WCAG_AA_LARGE:
                layer.set_fill(fallback_sec, opacity=1.0).set_stroke(width=0)

    mob.scale_to_fit_height(height)
    return mob


def simple_icon(
    name: str,
    color: str = C.TEXT,
    height: float = 0.8,
    pack: str | None = None,
    style: str | None = None,
    icons_root: Path = ICONS_ROOT,
):
    """Load a clean, uncluttered single-color SVG icon from bundled `assets/icons/` (zero stacked layers)."""
    return load_icon(
        name,
        pack=pack,
        style=style,
        color=color,
        secondary_color=None,
        height=height,
        icons_root=icons_root,
    )


__all__ = [
    "ICONS_ROOT",
    "SUPPORTED_PACKS",
    "index_icons",
    "resolve_icon_path",
    "sanitize_svg_markup",
    "clear_svg_cache",
    "flatten_icon_layers",
    "load_sanitized_svg_mobject",
    "load_icon_svg_text",
    "load_icon",
    "simple_icon",
]
