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
import tempfile
import xml.etree.ElementTree as ET
from functools import lru_cache
from pathlib import Path

from components.tokens import C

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


def load_icon_svg_text(
    name: str,
    pack: str | None = None,
    style: str | None = None,
    color: str | None = None,
    secondary_color: str | None = None,
    icons_root: Path = ICONS_ROOT,
) -> str:
    """Safely parse, sanitize, and optionally colorize a bundled SVG icon (headless-safe)."""
    primary = _validate_color(color)
    secondary = _validate_color(secondary_color)
    svg_path = resolve_icon_path(name, pack=pack, style=style, icons_root=icons_root)
    raw_text = svg_path.read_text(encoding="utf-8")

    # Reject XML entity expansion / DTD declarations defensively
    if "<!DOCTYPE" in raw_text.upper() or "<!ENTITY" in raw_text.upper():
        raise ValueError(f"Unsafe XML DTD/ENTITY declaration in SVG: {svg_path}")

    ET.register_namespace("", _SVG_NS)
    try:
        root_el = ET.fromstring(raw_text)
    except ET.ParseError as exc:
        raise ValueError(f"Malformed SVG XML in {svg_path}: {exc}") from exc

    if _strip_ns(root_el.tag).lower() != "svg":
        raise ValueError(f"Expected <svg> root element in {svg_path}, got <{root_el.tag}>")

    # Strip dangerous <script>/<foreignObject> elements, inline event handlers (on*),
    # external href/xlink:href, javascript: URIs, and external url(...) references
    _external_url_re = re.compile(r"url\(\s*['\"]?(?!#)[^)'\"]+['\"]?\s*\)", re.IGNORECASE)
    for parent in list(root_el.iter()):
        for child in list(parent):
            if _strip_ns(child.tag).lower() in ("script", "foreignobject"):
                parent.remove(child)
        for attr in list(parent.attrib):
            local_attr = _strip_ns(attr).lower()
            val = parent.attrib[attr]
            if local_attr.startswith("on"):
                del parent.attrib[attr]
            elif local_attr == "href":
                if not val.strip().startswith("#"):
                    del parent.attrib[attr]
            elif "javascript:" in val.lower():
                del parent.attrib[attr]
            elif _external_url_re.search(val):
                cleaned_val = _external_url_re.sub("none", val)
                parent.attrib[attr] = cleaned_val

    # Deterministic colorization for shape elements
    if primary is not None or secondary is not None:
        shape_tags = {"path", "circle", "rect", "polygon", "polyline", "ellipse"}
        shapes = [el for el in root_el.iter() if _strip_ns(el.tag).lower() in shape_tags]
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


def load_icon(
    name: str,
    pack: str | None = None,
    style: str | None = None,
    color: str = C.TEXT,
    secondary_color: str | None = None,
    height: float = 0.8,
    icons_root: Path = ICONS_ROOT,
):
    """Load a bundled SVG icon from bootstrap/fa_pro/material as a Manim SVGMobject."""
    from manim import SVGMobject

    svg_text = load_icon_svg_text(
        name,
        pack=pack,
        style=style,
        color=color,
        secondary_color=secondary_color,
        icons_root=icons_root,
    )
    with tempfile.NamedTemporaryFile(mode="w", suffix=".svg", encoding="utf-8", delete=True) as tmp:
        tmp.write(svg_text)
        tmp.flush()
        mob = SVGMobject(tmp.name)

    def _flatten(m):
        if not m.submobjects:
            return [m]
        return [leaf for sub in m.submobjects for leaf in _flatten(sub)]

    layers = _flatten(mob)
    for idx, layer in enumerate(layers):
        if secondary_color is not None and idx == 0 and len(layers) >= 2:
            layer.set_fill(secondary_color, opacity=0.55).set_stroke(width=0)
        else:
            layer.set_fill(color, opacity=1.0).set_stroke(width=0)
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
    "load_icon_svg_text",
    "load_icon",
    "simple_icon",
]
