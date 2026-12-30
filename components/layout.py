"""Brand logo, safe-bounds clamping, RTL layout helpers, and shot transitions.

Owns the persistent top-left logo rasterizer (`assets/brand/logo_nobg.svg`),
direct image-to-image crossfade transitions (never through black), and
EBU R95 / SMPTE ST 2046-1 title-safe bounds clamping (10% side margins, 80% safe width).
"""
import hashlib
import json
import math
import os
import re
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from manim import (DOWN, LEFT, ORIGIN, RIGHT, UP, FadeIn, Group, ImageMobject,
                   Line, Rectangle, SVGMobject, VGroup)
from PIL import Image

from components.arabic import pop_in, write_rtl
from components.icons import sanitize_svg_markup as sanitize_svg_markup
from components.realmedia import _rasterize_svg_to_png
from components.tokens import (
    C,
    EASE,
    EBU_R95_SIDE_MARGIN_RATIO,
    EBU_R95_TITLE_SAFE_RATIO,
    HEADLINE_MAX_WIDTH,
    MIN_FONT_SIZE,
    SAFE_CONTENT_WIDTH,
    SAFE_X_DEFAULT,
    SAFE_Y_DEFAULT,
    SAFE_ZONES,
    SCALE_HIERARCHY,
    SIDE_MARGIN,
    SMPTE_SAFE_RATIO,
    SMPTE_ST_2046_1_ACTION_SAFE,
    _atomic_write_text,
    enforce_typography_hierarchy,
    safe_open_image,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
LOGO_SVG = REPO_ROOT / "assets" / "brand" / "logo_nobg.svg"
LOGO_BUNDLED_PNG = REPO_ROOT / "assets" / "brand" / "logo_nobg.png"
LOGO_CACHE_DIR = REPO_ROOT / "assets" / "real" / "graded"
LOGO = LOGO_CACHE_DIR / "logo_nobg_trimmed.png"

# 80% EBU R95 / SMPTE ST 2046-1 title-safe bounds on 16:9 frame (14.2222 x 8.0 -> ±5.69, ±3.20;
# exact 10% margins on all four sides: 1.42 left/right, 0.80 top/bottom -> 80% safe width 11.38)
_FRAME_HALF_W = (16.0 * 8.0 / 9.0) / 2.0
_FRAME_HALF_H = 8.0 / 2.0
SAFE_X = SAFE_X_DEFAULT
SAFE_Y = SAFE_Y_DEFAULT
SAFE_Y_TOP = SAFE_Y
SAFE_Y_BOTTOM = -SAFE_Y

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
_LOGO_ORBIT_START_THETA_RAD = math.radians(38.0)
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


class LayoutOverflowError(ValueError):
    """Raised when body content cannot fit between header and bottom caption floor at MIN_FONT_SIZE."""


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


def _strip_svg_gradients(svg_text):
    """Replace url(#gradId) gradient references with primary <stop> solid hex colors.

    Manim's SVGMobject cannot evaluate SVG <linearGradient>/<radialGradient> paints
    and silently falls back to solid black. Extracting each gradient's primary
    non-transparent <stop stop-color="..."> ensures fallback vector rendering keeps
    the brand's purple, blue, and green palette.
    """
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
    """Load LOGO_SVG as a hardened SVGMobject with all gradients flattened to stop hex colors.

    Deterministically caches the flattened SVG keyed by SHA-256 of the source SVG bytes
    to avoid unconditional rewrites and stale hits across git checkouts.
    """
    src = Path(svg_path) if svg_path is not None else LOGO_SVG
    raw_bytes = src.read_bytes()
    digest = hashlib.sha256(raw_bytes).hexdigest()[:16]
    LOGO_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    flat_svg = LOGO_CACHE_DIR / f"_logo_nobg_flat_{digest}.svg"
    if not (flat_svg.is_file() and flat_svg.stat().st_size > 0):
        svg_text = sanitize_svg_markup(raw_bytes.decode("utf-8"), reject_dtd=True)
        flat_text = _strip_svg_gradients(svg_text)
        _atomic_write_text(flat_svg, flat_text, encoding="utf-8")
    return SVGMobject(str(flat_svg))


def _rasterize_logo_png():
    """Return a crisp 4K-ready trimmed transparent PNG for assets/brand/logo_nobg.svg.

    Deterministically keys the rasterized cache file on SHA-256(SVG bytes) + `_LOGO_RENDER_SIZE`
    (zero `st_mtime` checks), falling back to `LOGO_BUNDLED_PNG` only when the SVG is absent
    or no rasterizer backend is available.
    """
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
    """Split assets/brand/logo_nobg.svg into 3 standalone SVGs preserving all masks:
    1) back_arc_svg (rear orbit arc behind the upper compass-diamond frame)
    2) emblem_front_svg (2D flat compass-diamond emblem + primary Farqad star + front orbit arc)
    3) satellite_svg (companion Farqad satellite beacon centered in a 200x200 viewBox).
    """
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

    def _clone_svg(children, *, viewbox: str | None = None, size: int | None = None) -> str:
        new_root = ET.Element(root.tag, dict(root.attrib))
        if viewbox is not None:
            new_root.attrib["viewBox"] = viewbox
        if size is not None:
            new_root.attrib["width"] = str(size)
            new_root.attrib["height"] = str(size)
        for el in defs_elems:
            new_root.append(ET.fromstring(ET.tostring(el, encoding="unicode")))
        for el in children:
            new_root.append(ET.fromstring(ET.tostring(el, encoding="unicode")))
        return ET.tostring(new_root, encoding="unicode")

    sat_copy = ET.fromstring(ET.tostring(sat_elem, encoding="unicode"))
    half_sat = _LOGO_SAT_VIEWBOX / 2.0
    sat_copy.attrib["transform"] = f"translate({half_sat:.1f}, {half_sat:.1f})"

    return (
        _clone_svg(back_elems),
        _clone_svg(emblem_front_elems),
        _clone_svg(
            [sat_copy],
            viewbox=f"0 0 {int(_LOGO_SAT_VIEWBOX)} {int(_LOGO_SAT_VIEWBOX)}",
            size=int(_LOGO_SAT_VIEWBOX),
        ),
    )


def _atomic_write_png(img: Image.Image, dst: Path) -> Path:
    """Save a PIL Image to dst atomically."""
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


def _rasterize_logo_layers() -> dict | None:
    """Rasterize and cache the 3 aligned transparent PNG layers of assets/brand/logo_nobg.svg.

    Deterministically keys all 3 layer PNGs and metadata JSON on SHA-256 of the source SVG bytes
    plus render/viewBox parameters (zero ``st_mtime`` checks), validating ``st_size > 0`` and
    exact ``render_size`` / ``sat_render_size`` metadata before returning a cache hit.

    Returns a dict with paths (`back_arc`, `emblem_front`, `satellite`) and exact
    crop/viewBox metadata so the companion Farqad satellite beacon aligns pixel-for-pixel with
    the orbital ring, or None if SVG layer rasterization is unavailable.
    """
    if not LOGO_SVG.exists():
        return None
    svg_bytes = LOGO_SVG.read_bytes()
    cache_key = (
        f"|{_LOGO_RENDER_SIZE}|{_LOGO_SAT_RENDER_SIZE}"
        f"|{_LOGO_SVG_VIEWBOX}|{_LOGO_SAT_VIEWBOX}"
    ).encode()
    cache_digest = hashlib.sha256(svg_bytes + cache_key).hexdigest()[:16]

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

    layers_svg = _split_logo_svg_layers(svg_bytes.decode("utf-8"))
    if layers_svg is None:
        return None
    back_svg, emb_svg, sat_svg = layers_svg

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
    logo: Group,
    back_arc: ImageMobject,
    emblem_front: ImageMobject,
    sat: ImageMobject,
    meta: dict,
    *,
    period: float = _LOGO_ORBIT_PERIOD_SEC,
):
    """Attach a continuous occluded elliptical orbital updater to the channel logo's companion Farqad beacon."""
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
        target = base_c + RIGHT * (nx * base_w) + UP * (ny * base_h)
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
    """Persistent top-left channel logo (width 1.32, z_index 1000) from assets/brand/logo_nobg.svg.

    Renders the 2D flat Compass-Diamond emblem with a continuously orbiting gold companion
    Farqad beacon along its tilted violet elliptical ring (passing in front on the front arc and
    behind the upper compass frame on the back arc). Never placed on thumbnails; `chip_text`
    is accepted and ignored for compatibility.
    """
    layers = _rasterize_logo_layers() if animated else None
    if layers is not None:
        back_arc = ImageMobject(str(layers["back_arc"]))
        emblem_front = ImageMobject(str(layers["emblem_front"]))
        sat = ImageMobject(str(layers["satellite"]))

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

        logo = Group(back_arc, emblem_front, sat)
        logo.to_corner(UP + LEFT, buff=0.28)
        # Re-anchor back_arc & emblem_front alignment and attach orbital motion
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
        logo = ImageMobject(str(png_path))
    else:
        logo = _load_flat_logo_svg(LOGO_SVG)
    logo.scale_to_fit_width(1.32).to_corner(UP + LEFT, buff=0.28)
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


def _dissolve_plate(scene, plate, run_time=0.55, sweep_stray=True):
    """Unified direct image-to-image plate dissolve (never through black, never FadeOut on text).

    Automatically registers the 2D background plate as fixed-in-frame on 3D scenes
    so 2D photo plates never tilt or skew during 3D camera focus pushes.
    """
    ensure_logo(scene)
    if plate is not None:
        plate._is_2d_plate = True
    prev = getattr(scene, "_prev_shot_group", None)
    if prev is None:
        scene.add(plate)
        if hasattr(scene, "register_fixed_hud"):
            scene.register_fixed_hud(plate)
        elif hasattr(scene, "add_fixed_in_frame_mobjects"):
            scene.add_fixed_in_frame_mobjects(plate)
    else:
        parts = list(prev.submobjects)  # parts[0] is the previous plate
        prev_plate = parts[0] if parts else None
        logo_id = id(getattr(scene, "_logo_mob", None))
        prev_hud = getattr(scene, "_shot_fixed_hud", ())
        if prev_hud:
            stale_hud = [
                m for m in prev_hud
                if m is not None and id(m) != logo_id and m is not prev_plate
            ]
            if stale_hud and hasattr(scene, "remove_fixed_in_frame_mobjects"):
                scene.remove_fixed_in_frame_mobjects(*stale_hud)
            fixed_list = getattr(scene, "_fixed_hud_mobjects", None)
            if isinstance(fixed_list, list) and stale_hud:
                stale_ids = {id(m) for m in stale_hud}
                fixed_list[:] = [m for m in fixed_list if id(m) not in stale_ids]
            scene._shot_fixed_hud = (prev_plate,) if prev_plate is not None else ()
        if sweep_stray:
            keep = {logo_id}
            if prev_plate is not None:
                keep.add(id(prev_plate))
                for m in prev_plate.get_family():
                    keep.add(id(m))
            for mob in list(scene.mobjects):
                if id(mob) not in keep:
                    scene.remove(mob)
        else:
            for m in parts[1:]:
                scene.remove(*m.get_family())
        if hasattr(scene, "register_fixed_hud"):
            scene.register_fixed_hud(plate)
        elif hasattr(scene, "add_fixed_in_frame_mobjects"):
            scene.add_fixed_in_frame_mobjects(plate)
        scene.play(FadeIn(plate), run_time=run_time, rate_func=EASE.standard)
        if prev_plate is not None:
            scene.remove(*prev_plate.get_family())
            if hasattr(scene, "remove_fixed_in_frame_mobjects"):
                scene.remove_fixed_in_frame_mobjects(prev_plate)
            fixed_list = getattr(scene, "_fixed_hud_mobjects", None)
            if isinstance(fixed_list, list):
                fixed_list[:] = [m for m in fixed_list if m is not prev_plate]
        scene._shot_fixed_hud = (plate,) if plate is not None else ()
        scene._prev_shot_group = None
    ensure_logo(scene)
    if plate is not None:
        scene._active_plate = plate


def crossfade_plate(scene, plate, run_time=0.55):
    """Image-to-image dissolve, never through black, no word dimmed."""
    _dissolve_plate(scene, plate, run_time=run_time, sweep_stray=True)


def transition_plate(scene, plate, run_time=0.55):
    """Direct dissolve sweeping all stray motion extras while keeping logo frontmost."""
    _dissolve_plate(scene, plate, run_time=run_time, sweep_stray=True)


def store_shot(scene, group):
    """Keep the settled shot on screen; the next shot crossfades from it."""
    scene._prev_shot_group = group
    ensure_logo(scene)


def _is_leaf_text_mobject(mob) -> bool:
    """Return True if `mob` is an atomic text block that `write_rtl()` animates directly."""
    from manim import MarkupText, Text

    if mob is None:
        return False
    if isinstance(mob, (Text, MarkupText)):
        return True
    if getattr(mob, "_is_ar_multiline", False) or getattr(mob, "_is_multiline_text", False):
        return True
    return False


def _collect_reveal_parts(mob) -> tuple[list, list]:
    """Classify children of `mob` into `(text_children, accent_children)` for semantic reveal."""
    from manim import Group

    if mob is None:
        return [], []
    if _is_leaf_text_mobject(mob):
        return [mob], []
    if getattr(mob, "_is_header_text", False):
        return [mob], []
    if not isinstance(mob, (VGroup, Group)) or not getattr(mob, "submobjects", None):
        if getattr(mob, "source_text", None) or getattr(mob, "text", None):
            return [mob], []
        return [], [mob]

    text_parts: list = []
    accent_parts: list = []
    for child in mob.submobjects:
        if _is_leaf_text_mobject(child) or getattr(child, "_is_header_text", False):
            text_parts.append(child)
        elif isinstance(child, (VGroup, Group)) and getattr(child, "submobjects", None):
            sub_texts, sub_accents = _collect_reveal_parts(child)
            if sub_texts:
                text_parts.extend(sub_texts)
                accent_parts.extend(sub_accents)
            else:
                accent_parts.append(child)
        elif getattr(child, "source_text", None) or getattr(child, "text", None):
            text_parts.append(child)
        else:
            accent_parts.append(child)
    return text_parts, accent_parts


def reveal_text(scene, mob, run_time=0.9, plate_mob=None, word_timestamps=None):
    """Kinetic RTL text reveal at full brightness while keeping background plates subtly drifting.

    Dispatches semantically by child type:
    - Arabic text children animate right-to-left with `write_rtl(child, word_timestamps=..., total_duration=...)`.
    - Non-text accent/badge children pair with `pop_in()`.
    - Pure non-text `VGroup` objects retain `pop_in()`.
    """
    active_plate = plate_mob if plate_mob is not None else getattr(scene, "_active_plate", None)

    def _play_with_drift(*anims, rt: float):
        if active_plate is not None and not getattr(active_plate, "updaters", None):
            scale_step = 1.0 + 0.006 * max(0.2, float(rt))
            scene.play(*anims, active_plate.animate.scale(scale_step), run_time=rt, rate_func=EASE.enter)
        else:
            scene.play(*anims, run_time=rt, rate_func=EASE.enter)

    text_parts, accent_parts = _collect_reveal_parts(mob)
    if not text_parts:
        _play_with_drift(pop_in(mob, shift=UP * 0.18), rt=0.6)
        return

    # Order text parts right-to-left when side-by-side, otherwise top-to-bottom.
    if len(text_parts) >= 2:
        xs = [float(m.get_x()) for m in text_parts]
        ys = [float(m.get_y()) for m in text_parts]
        if (max(xs) - min(xs)) > 0.3 and (max(ys) - min(ys)) < 0.8:
            text_parts.sort(key=lambda m: -float(m.get_x()))
        else:
            text_parts.sort(key=lambda m: -float(m.get_y()))

    from components.arabic import get_active_word_timestamps, resolve_word_timestamps_for_text

    def _entry_bounds(entry):
        if isinstance(entry, dict):
            s = float(entry["start"])
            e = float(entry.get("end", s))
            return s, max(s, e)
        if isinstance(entry, (tuple, list)) and len(entry) >= 2:
            if len(entry) >= 3 and isinstance(entry[0], str):
                s, e = float(entry[1]), float(entry[2])
            else:
                s, e = float(entry[0]), float(entry[1])
            return s, max(s, e)
        s = float(entry)
        return s, s

    def _ts_span(ts_list) -> float:
        if not ts_list:
            return 0.0
        bounds = [_entry_bounds(e) for e in ts_list]
        return max(0.0, max(e for _, e in bounds) - min(s for s, _ in bounds))

    active_asr = get_active_word_timestamps()
    total_rt = max(0.2, float(run_time))
    if len(text_parts) == 1:
        child = text_parts[0]
        child_ts = word_timestamps
        if not child_ts and active_asr:
            child_src = getattr(child, "source_text", None) or getattr(child, "text", None)
            asr_matched = resolve_word_timestamps_for_text(child_src)
            if asr_matched:
                child_ts = asr_matched
        anims = [write_rtl(child, word_timestamps=child_ts, total_duration=total_rt)]
        for acc in accent_parts:
            anims.append(pop_in(acc))
        _play_with_drift(*anims, rt=total_rt)
        return

    part_sources = [
        str(getattr(m, "source_text", None) or getattr(m, "text", None) or "").strip()
        for m in text_parts
    ]
    word_counts = [max(1, len(src.split())) for src in part_sources]
    per_part_ts: list = [None] * len(text_parts)

    if word_timestamps:
        ts_seq = list(word_timestamps)
        n_ts = len(ts_seq)
        n_parts = len(text_parts)
        anchor_start = _entry_bounds(ts_seq[0])[0]
        if n_ts >= n_parts:
            if n_ts == sum(word_counts):
                cursor = 0
                for idx, wc in enumerate(word_counts):
                    per_part_ts[idx] = ts_seq[cursor:cursor + wc]
                    cursor += wc
            else:
                total_wc = float(sum(word_counts))
                cursor = 0
                acc = 0.0
                for idx, wc in enumerate(word_counts):
                    acc += wc
                    if idx == n_parts - 1:
                        end_idx = n_ts
                    else:
                        end_idx = max(cursor + 1, min(n_ts - (n_parts - 1 - idx), round(n_ts * acc / total_wc)))
                    per_part_ts[idx] = ts_seq[cursor:end_idx]
                    cursor = end_idx
        else:
            cursor_t = anchor_start
            for idx, src in enumerate(part_sources):
                matched = (
                    resolve_word_timestamps_for_text(src, words=active_asr, start_time=cursor_t)
                    if active_asr and src
                    else None
                )
                if matched:
                    per_part_ts[idx] = matched
                    cursor_t = max(_entry_bounds(e)[1] for e in matched)
                elif idx == 0:
                    per_part_ts[idx] = ts_seq
    elif active_asr:
        cursor_t = None
        for idx, src in enumerate(part_sources):
            if not src:
                continue
            matched = resolve_word_timestamps_for_text(src, words=active_asr, start_time=cursor_t)
            if matched:
                per_part_ts[idx] = matched
                cursor_t = max(_entry_bounds(e)[1] for e in matched)

    char_weights = [max(1, len(src)) for src in part_sources]
    asr_spans = [_ts_span(ts) for ts in per_part_ts]
    if any(sp > 1e-4 for sp in asr_spans):
        matched_chars = sum(cw for cw, sp in zip(char_weights, asr_spans) if sp > 1e-4)
        matched_time = sum(sp for sp in asr_spans if sp > 1e-4)
        sec_per_char = matched_time / max(1.0, float(matched_chars))
        weights = [sp if sp > 1e-4 else (cw * sec_per_char) for cw, sp in zip(char_weights, asr_spans)]
    else:
        weights = [float(cw) for cw in char_weights]

    total_w = float(sum(weights))
    allocated = [total_rt * (w / total_w) for w in weights]
    for idx, (child, child_ts, child_rt) in enumerate(zip(text_parts, per_part_ts, allocated)):
        anims = [write_rtl(child, word_timestamps=child_ts, total_duration=child_rt)]
        if idx == 0 and accent_parts:
            for acc in accent_parts:
                anims.append(pop_in(acc))
        _play_with_drift(*anims, rt=child_rt)


def rtl_row(*items, buff=0.5, aligned_edge=ORIGIN):
    """Row read right-to-left: first item lands rightmost.

    Defaults to automatic vertical centering (`aligned_edge=ORIGIN`) so shorter
    elements/columns automatically center vertically against taller siblings.
    """
    from manim import Group, VMobject

    edge = ORIGIN if aligned_edge is None else aligned_edge
    cls = VGroup if all(isinstance(it, VMobject) for it in items) else Group
    return cls(*reversed(items)).arrange(RIGHT, buff=buff, aligned_edge=edge)


def rtl_stack(*items, buff=0.24, aligned_edge=RIGHT):
    """Vertical Arabic stack right-aligned (`aligned_edge=RIGHT`) by default."""
    from manim import Group, VMobject

    cls = VGroup if all(isinstance(it, VMobject) for it in items) else Group
    return cls(*items).arrange(DOWN, buff=buff, aligned_edge=aligned_edge)


def centered_stack(*items, buff=0.22):
    """Vertical stack horizontally centered (`aligned_edge=ORIGIN`) by default.

    Ideal for stacking a visual (e.g., `smartphone_mockup`, badge, or emblem) directly
    above a wider caption so the visual is always centered over the caption.
    """
    from manim import Group, VMobject

    cls = VGroup if all(isinstance(it, VMobject) for it in items) else Group
    return cls(*items).arrange(DOWN, buff=buff, aligned_edge=ORIGIN)


def labeled_visual(visual, label, *, buff: float = 0.22, position: str = "below"):
    """Pair a visual mobject with a label/caption automatically centered on the X-axis.

    Guarantees `abs(visual.get_x() - label.get_x()) < 1e-3` regardless of whether the
    caption is wider or narrower than the visual object.
    """
    pos = str(position or "below").strip().lower()
    if pos == "above":
        grp = centered_stack(label, visual, buff=float(buff))
    else:
        grp = centered_stack(visual, label, buff=float(buff))
    grp.visual = visual
    grp.label = label
    return grp


def _align_opposite_y(right_mob, left_mob, align_y_target) -> None:
    """Vertically center the opposite column to `align_y_target.get_y()`."""
    if align_y_target is None:
        return
    left_ids = {id(m) for m in left_mob.get_family()}
    mover = right_mob if id(align_y_target) in left_ids else left_mob
    dy = float(align_y_target.get_y()) - float(mover.get_y())
    if abs(dy) > 1e-6:
        mover.shift(UP * dy)


def split_columns(*items, buff: float = 0.50, aligned_edge=ORIGIN, divider=None, align_y_target=None):
    """Side-by-side RTL columns (index 0 rightmost) automatically vertically centered (`ORIGIN`).

    Optionally inserts `divider` between consecutive columns when provided.
    When `align_y_target` is supplied for a 2-column split (e.g., `gauge.ring`),
    the opposite column is centered vertically against `align_y_target.get_y()`
    rather than the combined visual+caption block center.
    """
    seq = list(items)
    if divider is not None and len(seq) == 2:
        seq = [seq[0], divider, seq[1]]
    row = rtl_row(*seq, buff=float(buff), aligned_edge=aligned_edge)
    if align_y_target is not None and len(items) == 2:
        _align_opposite_y(items[0], items[1], align_y_target)
    return row


def place_rtl(
    mob,
    *,
    x_right=SAFE_X,
    top_y=None,
    bottom_floor=SAFE_Y_BOTTOM,
    max_width=None,
    max_height=None,
):
    """Position an Arabic RTL block flush to `x_right` inside exact 10% SMPTE title-safe bounds
    (`x in [-5.69, +5.69]`, `y in [-3.20, +3.20]`)."""
    eff_max_w = min(float(max_width), 2.0 * SAFE_X) if max_width is not None else 2.0 * SAFE_X
    avail_h = max(0.5, float(SAFE_Y if top_y is None else min(float(top_y), SAFE_Y)) - float(bottom_floor))
    eff_max_h = min(float(max_height), avail_h) if max_height is not None else avail_h
    if mob.width > eff_max_w and mob.width > 0:
        fit(mob, max_width=eff_max_w, min_font_size=MIN_FONT_SIZE)
    if mob.height > eff_max_h and mob.height > 0 and mob.width > 0:
        fit(mob, max_width=mob.width * (eff_max_h / mob.height), min_font_size=MIN_FONT_SIZE)
    dx = float(x_right) - float(mob.get_right()[0])
    mob.shift(RIGHT * dx)
    if top_y is not None:
        mob.shift(UP * (float(top_y) - float(mob.get_top()[1])))
    if mob.get_left()[0] < -SAFE_X:
        mob.shift(RIGHT * (-SAFE_X - mob.get_left()[0]))
    if mob.get_right()[0] > SAFE_X:
        mob.shift(LEFT * (mob.get_right()[0] - SAFE_X))
    if mob.get_top()[1] > SAFE_Y:
        mob.shift(DOWN * (mob.get_top()[1] - SAFE_Y))
    if mob.get_bottom()[1] < float(bottom_floor):
        mob.shift(UP * (float(bottom_floor) - mob.get_bottom()[1]))
    return mob


class RTLGrid:
    """Clean, mobile-first 16:9 RTL composition grid bounded by exact 10% SMPTE safe margins
    (`x in [-5.69, +5.69]`, `y in [-3.20, +3.20]`).

    Automatically reserves top-left clearance for the persistent brand logo so
    chapter rebuild waves compose uncluttered, right-aligned shots with zero
    hand-guessed coordinates.
    """

    LOGO_CLEAR_LEFT_X = -3.85
    DEFAULT_PRIMARY_RATIO = SCALE_HIERARCHY.primary_ratio

    def __init__(
        self,
        *,
        safe_x: float = SAFE_X,
        safe_y_top: float = SAFE_Y,
        bottom_floor: float = SAFE_Y_BOTTOM,
    ):
        self.safe_x = float(safe_x)
        self.safe_y_top = float(safe_y_top)
        self.bottom_floor = float(bottom_floor)

    @property
    def width(self) -> float:
        return 2.0 * self.safe_x

    @property
    def height(self) -> float:
        return self.safe_y_top - self.bottom_floor

    def header_zone(
        self,
        title: str,
        *,
        subtitle: str | None = None,
        kicker: str | None = None,
        accent: str = C.GOLD,
        title_size: int = 56,
        sub_size: int = 38,
        kicker_size: int = 38,
        max_title_lines: int = 1,
        bg: str = C.BG,
    ):
        """Build a right-aligned single-line RTL shot header flush to `safe_x`, clearing the top-left logo."""
        from components.arabic import ar_paragraph, ar_title
        from components.tokens import text_color as _text_color, ui_color as _ui_color

        max_header_w = max(4.0, self.safe_x - self.LOGO_CLEAR_LEFT_X)
        title_pt, sub_pt = enforce_typography_hierarchy(title_size, sub_size, min_step=8)
        title_pt, kicker_pt = enforce_typography_hierarchy(title_pt, kicker_size, min_step=8)
        parts = []
        source_chunks = []
        kicker_mob = None
        if kicker:
            kicker_str = str(kicker).strip()
            kicker_mob = ar_paragraph(
                kicker_str,
                max_width=max_header_w,
                size=kicker_pt,
                color=_ui_color(accent, bg),
                alignment="RIGHT",
                max_lines=1,
                strict_single_line=True,
            )
            kicker_mob._is_header_text = True
            if not getattr(kicker_mob, "source_text", None):
                kicker_mob.source_text = kicker_str
            parts.append(kicker_mob)
            source_chunks.append(kicker_str)
        title_str = str(title).strip()
        title_mob = ar_title(
            title_str,
            size=title_pt,
            color=_text_color(C.TEXT, bg),
            max_width=max_header_w,
            alignment="RIGHT",
            max_lines=int(max_title_lines),
            strict_single_line=bool(int(max_title_lines) == 1),
        )
        title_mob._is_header_text = True
        if not getattr(title_mob, "source_text", None):
            title_mob.source_text = title_str
        parts.append(title_mob)
        source_chunks.append(title_str)
        sub_mob = None
        if subtitle:
            sub_str = str(subtitle).strip()
            sub_mob = ar_paragraph(
                sub_str,
                max_width=max_header_w,
                size=sub_pt,
                color=_text_color(C.TEXT_SOFT, bg),
                alignment="RIGHT",
                max_lines=2,
            )
            sub_mob._is_header_text = True
            if not getattr(sub_mob, "source_text", None):
                sub_mob.source_text = sub_str
            parts.append(sub_mob)
            source_chunks.append(sub_str)
        hdr = rtl_stack(*parts, buff=0.10, aligned_edge=RIGHT)
        place_rtl(
            hdr,
            x_right=self.safe_x,
            top_y=self.safe_y_top,
            bottom_floor=self.bottom_floor,
            max_width=max_header_w,
        )
        hdr.title_mob = title_mob
        hdr.subtitle_mob = sub_mob
        hdr.kicker_mob = kicker_mob
        hdr.source_text = " ".join(c for c in source_chunks if c)
        return hdr

    def body_bounds(self, header_mob=None, gap: float = 0.28) -> tuple[float, float, float, float]:
        """Return `(x_left, x_right, y_bottom, y_top)` for the safe body canvas."""
        y_top = (
            min(self.safe_y_top, float(header_mob.get_bottom()[1]) - float(gap))
            if header_mob is not None
            else self.safe_y_top
        )
        return (-self.safe_x, self.safe_x, self.bottom_floor, y_top)

    def place_in_body(
        self,
        mob,
        *,
        header_mob=None,
        gap: float = 0.28,
        align: str = "CENTER",
        valign: str = "CENTER",
        strict: bool = True,
    ):
        """Fit and position ``mob`` strictly inside the safe body zone.

        Bottom safe-zone protection (``y >= self.bottom_floor``, i.e. ``SAFE_Y_BOTTOM = -3.20``)
        is NEVER overridden by a trailing top shift. When content exceeds the available vertical
        span at ``MIN_FONT_SIZE``, cleanly compacts header gap and card vertical padding first;
        if it still cannot fit and ``strict=True``, raises ``LayoutOverflowError``.
        """
        x0, x1, y0, y1 = self.body_bounds(header_mob=header_mob, gap=gap)
        avail_w = max(1.0, x1 - x0)
        avail_h = max(0.8, y1 - y0)

        if mob.width > avail_w and mob.width > 0:
            fit(mob, max_width=avail_w, min_font_size=MIN_FONT_SIZE)
        if mob.height > avail_h and mob.height > 0 and mob.width > 0:
            fit(mob, max_width=mob.width * (avail_h / mob.height), min_font_size=MIN_FONT_SIZE)

        y1_eff = y1
        avail_h_eff = avail_h
        if mob.height > avail_h_eff + 1e-4:
            # Stage 1: compact header-to-body gap down to 0.12 before raising
            if header_mob is not None and float(gap) > 0.12:
                _, _, _, y1_eff = self.body_bounds(header_mob=header_mob, gap=0.12)
                avail_h_eff = max(0.8, y1_eff - y0)
                if mob.height > avail_h_eff and mob.height > 0 and mob.width > 0:
                    fit(mob, max_width=mob.width * (avail_h_eff / mob.height), min_font_size=MIN_FONT_SIZE)

            # Stage 2: compact excess vertical shell padding on glass/info cards
            if mob.height > avail_h_eff + 1e-4:
                from components.cards import _compact_card_padding

                if _compact_card_padding(mob, min_pad_y=0.22):
                    if mob.height > avail_h_eff and mob.height > 0 and mob.width > 0:
                        fit(mob, max_width=mob.width * (avail_h_eff / mob.height), min_font_size=MIN_FONT_SIZE)

        if mob.width > avail_w + 1e-4 and strict:
            raise LayoutOverflowError(
                f"Body content width ({mob.width:.2f}) exceeds safe body span "
                f"({avail_w:.2f}, x=[{x0:.2f}, {x1:.2f}]) at MIN_FONT_SIZE={MIN_FONT_SIZE}pt; "
                "pass a narrower card width or reduce copy."
            )

        if mob.height > avail_h_eff + 1e-4 and strict:
            raise LayoutOverflowError(
                f"Body content height ({mob.height:.2f}) exceeds safe body span "
                f"({avail_h_eff:.2f}, y=[{y0:.2f}, {y1_eff:.2f}]) at MIN_FONT_SIZE={MIN_FONT_SIZE}pt; "
                "pass a tighter height_budget/max_height or reduce copy."
            )

        if align.upper() == "RIGHT":
            cx = x1 - mob.width / 2.0
        elif align.upper() == "LEFT":
            cx = x0 + mob.width / 2.0
        else:
            cx = (x0 + x1) / 2.0
        if valign.upper() == "TOP":
            cy = y1_eff - mob.height / 2.0
        elif valign.upper() == "BOTTOM":
            cy = y0 + mob.height / 2.0
        else:
            cy = (y0 + y1_eff) / 2.0
        mob.move_to([cx, cy, 0.0])

        # Clamp horizontal bounds
        if mob.get_right()[0] > x1:
            mob.shift(LEFT * (mob.get_right()[0] - x1))
        if mob.get_left()[0] < x0:
            mob.shift(RIGHT * (x0 - mob.get_left()[0]))

        # Clamp top FIRST, then bottom LAST so y >= self.bottom_floor (-3.20) is NEVER overridden
        if mob.get_top()[1] > y1_eff:
            mob.shift(DOWN * (mob.get_top()[1] - y1_eff))
        if mob.get_bottom()[1] < y0:
            mob.shift(UP * (y0 - mob.get_bottom()[1]))

        if strict and (
            float(mob.get_left()[0]) < x0 - 1e-3
            or float(mob.get_right()[0]) > x1 + 1e-3
            or float(mob.get_bottom()[1]) < y0 - 1e-3
            or float(mob.get_top()[1]) > y1_eff + 1e-3
        ):
            raise LayoutOverflowError(
                f"Body content bbox ([{mob.get_left()[0]:.2f}, {mob.get_right()[0]:.2f}] x "
                f"[{mob.get_bottom()[1]:.2f}, {mob.get_top()[1]:.2f}]) breaches safe body bounds "
                f"([{x0:.2f}, {x1:.2f}] x [{y0:.2f}, {y1_eff:.2f}])."
            )
        return mob

    def columns(
        self,
        *items,
        buff: float = 0.45,
        header_mob=None,
        gap: float = 0.28,
        aligned_edge=ORIGIN,
        equalize_heights: bool = True,
        max_height: float | None = None,
        strict: bool = True,
    ):
        """Arrange items right-to-left (index 0 rightmost) cleanly inside the body zone.

        Automatically equalizes shell heights across sibling ``glass_card`` / ``info_card``
        items in the row so multi-card rows share uniform vertical shells.
        """
        seq = list(items)
        if equalize_heights and len(seq) >= 2:
            from components.cards import card_row

            row = card_row(seq, buff=buff, aligned_edge=aligned_edge, target_height=max_height, rtl=True)
        else:
            row = rtl_row(*seq, buff=buff, aligned_edge=aligned_edge)
        return self.place_in_body(
            row, header_mob=header_mob, gap=gap, align="CENTER", valign="CENTER", strict=strict
        )

    def grid_2x2(
        self,
        items,
        *,
        h_buff: float = 0.42,
        v_buff: float = 0.24,
        header_mob=None,
        gap: float = 0.24,
        equalize_heights: bool = True,
        strict: bool = True,
    ):
        """Arrange up to 4 items in a clean 2x2 RTL grid (0=top-right, 1=top-left, 2=bot-right, 3=bot-left).

        Enforces full sibling parity across BOTH rows: uniform card heights, uniform icon box
        dimensions across all 4 cards, and aligned divider baselines in every row.
        """
        from manim import Group, VMobject

        seq = list(items)
        if not seq:
            raise ValueError("grid_2x2 requires at least one item")
        top_items = seq[:2]
        bot_items = seq[2:4]
        if equalize_heights and len(seq) >= 2:
            from components.cards import (
                _unify_sibling_card_icons,
                card_row,
                equalize_card_heights,
            )

            _unify_sibling_card_icons(seq)
            equalize_card_heights(seq)
            shared_h = max(float(c.height) for c in seq)
            top_row = card_row(top_items, buff=h_buff, aligned_edge=UP, target_height=shared_h, rtl=True)
            if not bot_items:
                return self.place_in_body(top_row, header_mob=header_mob, gap=gap, strict=strict)
            bot_row = card_row(bot_items, buff=h_buff, aligned_edge=UP, target_height=shared_h, rtl=True)
        else:
            top_row = rtl_row(*top_items, buff=h_buff, aligned_edge=UP)
            if not bot_items:
                return self.place_in_body(top_row, header_mob=header_mob, gap=gap, strict=strict)
            bot_row = rtl_row(*bot_items, buff=h_buff, aligned_edge=UP)
        cls = VGroup if (isinstance(top_row, VMobject) and isinstance(bot_row, VMobject)) else Group
        grid = cls(top_row, bot_row).arrange(DOWN, buff=v_buff, aligned_edge=RIGHT)
        return self.place_in_body(grid, header_mob=header_mob, gap=gap, strict=strict)

    def split_widths(
        self,
        *,
        buff: float = 0.50,
        primary_ratio: float | None = None,
    ) -> tuple[float, float]:
        """Return `(primary_right_width, secondary_left_width)` inside `self.width` with Primary > Secondary."""
        ratio = self.DEFAULT_PRIMARY_RATIO if primary_ratio is None else float(primary_ratio)
        ratio = max(0.52, min(0.75, ratio))
        usable_w = max(2.0, self.width - float(buff))
        pri_w = round(usable_w * ratio, 2)
        sec_w = round(usable_w - pri_w, 2)
        return pri_w, sec_w

    def split(
        self,
        right_mob,
        left_mob,
        *,
        buff: float = 0.50,
        header_mob=None,
        gap: float = 0.34,
        aligned_edge=ORIGIN,
        equalize_heights: bool = True,
        primary_ratio: float | None = None,
        enforce_hierarchy: bool = True,
        strict: bool = True,
        align_y_target=None,
    ):
        """Asymmetric RTL 2-zone split (primary `right_mob` on RIGHT, secondary `left_mob` on LEFT).

        Enforces Visual Scale Hierarchy (`Primary > Secondary`) by default: the right-side primary
        focal element defaults to `primary_ratio=0.58` of usable width and is never shrunk smaller
        than its left-side secondary counterpart. Automatically enforces sibling parity when both
        sides are cards.
        """
        from components.cards import _get_card_spec, _tighten_card_width, card_row, equalize_card_heights

        x0, x1, y0, y1 = self.body_bounds(header_mob=header_mob, gap=gap)
        avail_w = max(2.0, x1 - x0)
        avail_h = max(1.0, y1 - y0)
        pri_ratio = self.DEFAULT_PRIMARY_RATIO if primary_ratio is None else float(primary_ratio)
        pri_ratio = max(0.52, min(0.75, pri_ratio))
        usable_w = max(2.0, avail_w - float(buff))
        pri_budget = usable_w * pri_ratio
        sec_budget = usable_w * (1.0 - pri_ratio)
        both_cards = _get_card_spec(right_mob) is not None and _get_card_spec(left_mob) is not None

        if enforce_hierarchy:
            r_w, l_w = float(right_mob.width), float(left_mob.width)
            # 1. Constrain oversized secondary element before primary is ever squeezed
            if l_w > sec_budget + 1e-4 and (l_w > r_w + 1e-4 or (r_w + l_w) > usable_w + 1e-4):
                _tighten_card_width(left_mob, sec_budget)
                if float(left_mob.width) > sec_budget + 1e-4:
                    fit(left_mob, max_width=sec_budget, min_font_size=MIN_FONT_SIZE)
                l_w = float(left_mob.width)
            # 2. If primary focal element is still smaller than secondary, scale primary up safely
            if not both_cards and r_w > 1e-4 and r_w < l_w - 1e-4:
                r_h = max(1e-4, float(right_mob.height))
                target_w = min(pri_budget, max(l_w * 1.10, usable_w - l_w))
                target_up = min(target_w / r_w, (avail_h * 0.96) / r_h, 2.20)
                if target_up > 1.02:
                    text_items = _text_descendants(right_mob)
                    right_mob.scale(target_up)
                    for m, fs in text_items:
                        m._effective_font_size = fs * target_up
                    r_w = float(right_mob.width)
            # 3. If secondary is still >= primary after safe primary lift, gently trim secondary
            if r_w > 1e-4 and l_w > r_w + 1e-4:
                cap_sec = max(2.0, min(sec_budget, r_w * 0.88))
                _tighten_card_width(left_mob, cap_sec)
                if float(left_mob.width) > cap_sec + 1e-4:
                    fit(left_mob, max_width=cap_sec, min_font_size=MIN_FONT_SIZE)

        if equalize_heights:
            if both_cards:
                row = card_row(
                    [right_mob, left_mob],
                    buff=buff,
                    aligned_edge=UP if aligned_edge is None else aligned_edge,
                    rtl=True,
                )
                placed = self.place_in_body(row, header_mob=header_mob, gap=gap, strict=strict)
                placed.primary_mob = right_mob
                placed.secondary_mob = left_mob
                placed.primary_ratio = pri_ratio
                return placed
            equalize_card_heights([right_mob, left_mob])
        row = rtl_row(right_mob, left_mob, buff=buff, aligned_edge=aligned_edge)
        if align_y_target is not None:
            _align_opposite_y(right_mob, left_mob, align_y_target)
        placed = self.place_in_body(row, header_mob=header_mob, gap=gap, strict=strict)
        placed.primary_mob = right_mob
        placed.secondary_mob = left_mob
        placed.primary_ratio = pri_ratio
        return placed

    def speaker_split(
        self,
        portrait_mob,
        content_mob,
        *,
        portrait_side: str = "RIGHT",
        buff: float = 0.45,
        header_mob=None,
        gap: float = 0.30,
        aligned_edge=ORIGIN,
        strict: bool = True,
    ):
        """Single-speaker RTL split placing the person's portrait on the RIGHT by default
        and the accompanying quote/bio/cards on the LEFT inside the 80% safe body canvas."""
        from components.cards import speaker_portrait_split

        row = speaker_portrait_split(
            portrait_mob,
            content_mob,
            portrait_side=portrait_side,
            buff=buff,
            max_width=self.width,
            aligned_edge=aligned_edge,
        )
        return self.place_in_body(row, header_mob=header_mob, gap=gap, strict=strict)


def rtl_grid(
    *,
    safe_x: float = SAFE_X,
    safe_y_top: float = SAFE_Y,
    bottom_floor: float = SAFE_Y_BOTTOM,
) -> RTLGrid:
    """Factory returning a configured SMPTE/caption-safe `RTLGrid`."""
    return RTLGrid(safe_x=safe_x, safe_y_top=safe_y_top, bottom_floor=bottom_floor)


def _text_descendants(mob):
    """Return mobjects in mob's family that carry a positive font_size attribute."""
    out = []
    for m in mob.get_family():
        fs = getattr(m, "_effective_font_size", None)
        if fs is None:
            fs = getattr(m, "_font_size", None)
        if fs is None:
            fs = getattr(m, "font_size", None)
        if isinstance(fs, (int, float)) and fs > 0:
            out.append((m, float(fs)))
    return out


def fit(mob, max_width=HEADLINE_MAX_WIDTH, min_font_size=MIN_FONT_SIZE):
    """Scale mob down proportionally only if it exceeds max_width, enforcing the
    38pt minimum typography floor so text is never silently shrunk below min_font_size."""
    if max_width is None or max_width <= 0 or mob.width <= 0 or mob.width <= max_width:
        mob._fit_clamped = False
        return mob
    desired = max_width / mob.width
    text_items = _text_descendants(mob)
    scale_factor = desired
    clamped = False
    if text_items and min_font_size is not None and min_font_size > 0:
        min_pt = min(fs for _, fs in text_items)
        if min_pt * desired < min_font_size:
            floor_scale = min(1.0, float(min_font_size) / min_pt)
            scale_factor = max(desired, floor_scale)
            clamped = bool(scale_factor > desired + 1e-12)
    if scale_factor < 1.0:
        mob.scale(scale_factor)
        for m, fs in text_items:
            m._effective_font_size = fs * scale_factor
    mob._fit_clamped = clamped
    return mob


def clamp_safe(mob, safe_x=SAFE_X, safe_y=SAFE_Y, safe_y_bottom=None, *, strict=True):
    """Clamp mob strictly inside horizontal |x|<=safe_x and vertical [safe_y_bottom, safe_y]
    (defaulting bottom to -abs(safe_y) = -3.20 for exact 10% margins on all four sides).

    Attempts proportional `fit()` while respecting the 38pt mobile floor and compacts
    excess card vertical padding before failing. When `strict=True` (default) and content
    still exceeds `2*safe_x` or `[y_bottom, y_top]` at `MIN_FONT_SIZE`, raises
    `LayoutOverflowError` instead of silently overflowing outside the safe frame.
    """
    sx = abs(float(safe_x))
    y_top = float(safe_y)
    y_bottom = float(safe_y_bottom) if safe_y_bottom is not None else -abs(y_top)
    max_safe_w = 2.0 * sx
    max_safe_h = y_top - y_bottom

    if max_safe_w > 0 and float(mob.width) > max_safe_w:
        fit(mob, max_width=max_safe_w, min_font_size=MIN_FONT_SIZE)
    if max_safe_h > 0 and float(mob.height) > max_safe_h and float(mob.width) > 0:
        desired_h_ratio = max_safe_h / float(mob.height)
        fit(mob, max_width=float(mob.width) * desired_h_ratio, min_font_size=MIN_FONT_SIZE)
    if max_safe_h > 0 and float(mob.height) > max_safe_h + 1e-4:
        from components.cards import _compact_card_padding

        if _compact_card_padding(mob, min_pad_y=0.22):
            if float(mob.height) > max_safe_h and float(mob.width) > 0:
                desired_h_ratio = max_safe_h / float(mob.height)
                fit(mob, max_width=float(mob.width) * desired_h_ratio, min_font_size=MIN_FONT_SIZE)

    if strict:
        if max_safe_w > 0 and float(mob.width) > max_safe_w + 1e-4:
            raise LayoutOverflowError(
                f"Content width ({mob.width:.2f}) exceeds safe span ({max_safe_w:.2f}, "
                f"|x|<={sx:.2f}) at MIN_FONT_SIZE={MIN_FONT_SIZE}pt."
            )
        if max_safe_h > 0 and float(mob.height) > max_safe_h + 1e-4:
            raise LayoutOverflowError(
                f"Content height ({mob.height:.2f}) exceeds safe vertical span ({max_safe_h:.2f}, "
                f"y=[{y_bottom:.2f}, {y_top:.2f}]) at MIN_FONT_SIZE={MIN_FONT_SIZE}pt."
            )

    dx = dy = 0.0
    if max_safe_w > 0 and float(mob.width) > max_safe_w + 1e-6:
        dx = -float(mob.get_center()[0])
    else:
        if float(mob.get_right()[0]) > sx:
            dx = sx - float(mob.get_right()[0])
        elif float(mob.get_left()[0]) < -sx:
            dx = -sx - float(mob.get_left()[0])

    if max_safe_h > 0 and float(mob.height) > max_safe_h + 1e-6:
        dy = y_bottom - float(mob.get_bottom()[1])
    else:
        if float(mob.get_top()[1]) > y_top:
            dy = y_top - float(mob.get_top()[1])
        if float(mob.get_bottom()[1]) + dy < y_bottom:
            dy = y_bottom - float(mob.get_bottom()[1])

    if dx or dy:
        mob.shift([dx, dy, 0])

    if strict and (
        float(mob.get_left()[0]) < -sx - 1e-3
        or float(mob.get_right()[0]) > sx + 1e-3
        or float(mob.get_bottom()[1]) < y_bottom - 1e-3
        or float(mob.get_top()[1]) > y_top + 1e-3
    ):
        raise LayoutOverflowError(
            f"Clamped bbox ([{mob.get_left()[0]:.2f}, {mob.get_right()[0]:.2f}] x "
            f"[{mob.get_bottom()[1]:.2f}, {mob.get_top()[1]:.2f}]) breaches safe bounds "
            f"([{-sx:.2f}, {sx:.2f}] x [{y_bottom:.2f}, {y_top:.2f}])."
        )
    return mob


def uniform_fit(mobs, max_width=HEADLINE_MAX_WIDTH, min_font_size=MIN_FONT_SIZE):
    """Scale every mob by the SAME factor so parallel rows keep one type size,
    respecting the 38pt minimum typography floor."""
    if not mobs or max_width is None or max_width <= 0:
        return mobs
    widths = [m.width for m in mobs if m.width > 0]
    if not widths:
        return mobs
    desired = min(1.0, min(max_width / w for w in widths))
    scale_factor = desired
    clamped = False
    all_text = [item for m in mobs for item in _text_descendants(m)]
    if all_text and min_font_size is not None and min_font_size > 0:
        min_pt = min(fs for _, fs in all_text)
        if min_pt * desired < min_font_size:
            floor_scale = min(1.0, float(min_font_size) / min_pt)
            scale_factor = max(desired, floor_scale)
            clamped = bool(scale_factor > desired + 1e-12)
    if scale_factor < 1.0:
        for m in mobs:
            m.scale(scale_factor)
            m._fit_clamped = clamped
        for t, fs in all_text:
            t._effective_font_size = fs * scale_factor
    else:
        for m in mobs:
            m._fit_clamped = clamped
    return mobs


def mark_lint_ignore(mob):
    """Mark decorative geometric rules/hairlines so FrameLinter skips intentional visual dividers."""
    for child in mob.get_family():
        child.lint_ignore = True
    return mob


def v_divider(
    height: float = 3.4,
    color: str = C.BORDER,
    opacity: float = 0.50,
    stroke_width: float = 1.5,
) -> Line:
    """Boxless vertical hairline divider for split documentary layouts."""
    return mark_lint_ignore(
        Line(
            UP * (float(height) / 2.0),
            DOWN * (float(height) / 2.0),
            color=color,
            stroke_width=stroke_width,
            stroke_opacity=opacity,
        )
    )


def h_divider(
    width: float = 10.8,
    color: str = C.BORDER,
    opacity: float = 0.45,
    stroke_width: float = 1.5,
) -> Line:
    """Boxless horizontal hairline divider for editorial rows and takeaway strips."""
    return mark_lint_ignore(
        Line(
            LEFT * (float(width) / 2.0),
            RIGHT * (float(width) / 2.0),
            color=color,
            stroke_width=stroke_width,
            stroke_opacity=opacity,
        )
    )


def accent_rule(
    width: float = 1.6,
    color: str = C.GOLD,
    *,
    height: float = 0.04,
    opacity: float = 0.95,
) -> Rectangle:
    """Crisp horizontal accent rule for boxless documentary headers and callouts."""
    return mark_lint_ignore(
        Rectangle(
            width=float(width),
            height=float(height),
            fill_color=color,
            fill_opacity=opacity,
            stroke_width=0,
        )
    )


def editorial_line(
    text: str,
    accent: str = C.GOLD,
    *,
    max_width: float = 6.2,
    size: int = MIN_FONT_SIZE,
    color: str = C.CREAM,
    bar_height: float = 0.48,
    icon_name: str | None = None,
    bg: str = C.BG,
    weight: str | None = None,
) -> Group:
    """Single-line RTL boxless editorial row with a slim right accent bar or uncircled 1.33x icon.

    Section/card headings (`size >= 42`) default to Bold while body/descriptive rows default to Regular.
    """
    from components.badges import fit_arabic_text, icon_text_row

    eff_weight = weight if weight is not None else ("Bold" if int(size) >= 42 else "Regular")
    if icon_name:
        txt_w = max(2.0, float(max_width) - 0.85)
        txt = fit_arabic_text(
            str(text),
            max_width=txt_w,
            size=size,
            color=color,
            bg=bg,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
            weight=eff_weight,
        )
        row = icon_text_row(icon_name, txt, accent, buff=0.20, bg=bg, circle=False, with_badge=False, aligned_edge=ORIGIN)
        row.bar = row.icon_mob
        return row

    marker = mark_lint_ignore(
        Rectangle(
            width=0.045,
            height=float(bar_height),
            fill_color=accent,
            fill_opacity=0.96,
            stroke_width=0,
        )
    )
    txt_w = max(2.0, float(max_width) - 0.30)
    txt = fit_arabic_text(
        str(text),
        max_width=txt_w,
        size=size,
        color=color,
        bg=bg,
        max_lines=1,
        aligned_edge=RIGHT,
        strict_single_line=True,
        weight=eff_weight,
    )
    row = rtl_row(marker, txt, buff=0.20, aligned_edge=ORIGIN)
    row.bar = marker
    row.text_mob = txt
    return row


def bottom_strip(
    text: str,
    accent: str = C.GOLD,
    *,
    width: float = 10.8,
    size: int = MIN_FONT_SIZE,
    bg: str = C.BG,
    weight: str | None = "Regular",
) -> Group:
    """Boxless editorial bottom takeaway strip: horizontal hairline + right accent bar + single-line copy."""
    from components.badges import fit_arabic_text

    rule = h_divider(width=width, color=accent, opacity=0.45)
    bar = mark_lint_ignore(
        Rectangle(width=0.045, height=0.46, fill_color=accent, fill_opacity=0.95, stroke_width=0)
    )
    txt = fit_arabic_text(
        str(text),
        max_width=max(2.0, float(width) - 0.35),
        size=size,
        color=accent,
        bg=bg,
        max_lines=1,
        aligned_edge=RIGHT,
        strict_single_line=True,
        weight=weight,
    )
    row = rtl_row(bar, txt, buff=0.20, aligned_edge=ORIGIN)
    strip = rtl_stack(rule, row, buff=0.18, aligned_edge=RIGHT)
    strip.rule = rule
    strip.bar = bar
    strip.text_mob = txt
    return strip


def direct_icon(
    name: str,
    color: str,
    *,
    height: float = 0.68,
    paired_text=None,
    bg: str = C.BG,
):
    """Render a clean, palette-recolored SVG icon directly with zero circle/box wrapper.

    When `paired_text` is provided, sizes the icon to ~1.33x (4/3) of the paired text height.
    """
    from components.badges import safe_deep_icon
    from components.icons import paired_icon_height

    h = (
        paired_icon_height(paired_text, min_height=0.42)
        if paired_text is not None
        else max(0.32, float(height))
    )
    return safe_deep_icon(name, color, bg, height=h, max_width=h)


def icon_text_inline(
    icon_name: str,
    text_mob,
    color: str,
    *,
    buff: float = 0.20,
    bg: str = C.BG,
):
    """Atomically pair a direct unboxed icon (1.33x text height) on the exact same horizontal line."""
    ic = direct_icon(icon_name, color, paired_text=text_mob, bg=bg)
    row = rtl_row(ic, text_mob, buff=buff, aligned_edge=ORIGIN)
    row.icon_mob = ic
    row.text_mob = text_mob
    return row


def mini_meter(
    fraction: float,
    accent: str,
    *,
    width: float = 2.6,
    height: float = 0.09,
):
    """Compact horizontal RTL fill meter with track, glowing fill, and terminal dot."""
    from manim import Dot, RoundedRectangle

    frac = max(0.04, min(1.0, float(fraction)))
    track = RoundedRectangle(
        corner_radius=height / 2.0,
        width=width,
        height=height,
        fill_color=C.SURFACE_ELEVATED,
        fill_opacity=0.92,
        stroke_color=C.BORDER,
        stroke_width=1.1,
    )
    fill_w = max(height, width * frac)
    fill = RoundedRectangle(
        corner_radius=height / 2.0,
        width=fill_w,
        height=height,
        fill_color=accent,
        fill_opacity=0.96,
        stroke_width=0,
    )
    fill.align_to(track, RIGHT)
    dot = Dot(fill.get_left(), radius=height * 0.56, color=C.CREAM)
    dot.set_stroke(accent, width=1.6)
    meter = mark_lint_ignore(VGroup(track, fill, dot))
    meter.track = track
    meter.fill = fill
    meter.dot = dot
    meter.target_fraction = frac
    return meter


def counter_num(
    value: float,
    *,
    num_decimal_places: int = 0,
    group_with_commas: bool = False,
    size: int = 62,
    color: str = C.GOLD,
    weight: str | None = "NORMAL",
):
    """LaTeX-free DecimalNumber backed by Noto Kufi Arabic `Text` for live animated counters."""
    from components.arabic import ar_decimal_number

    return ar_decimal_number(
        value,
        num_decimal_places=num_decimal_places,
        group_with_commas=group_with_commas,
        size=size,
        color=color,
        weight=weight,
    )


def _derive_live_beats_budget(scene) -> float | None:
    """Derive remaining time budget for `play_live_beats` from `scene.cue_times` and chapter duration."""
    now_val = getattr(scene, "now", None)
    now = float(now_val) if isinstance(now_val, (int, float)) else float(getattr(scene, "time", 0.0))
    bounds: list[float] = []

    t0 = float(getattr(scene, "t0", 0.0) or 0.0)
    target_dur = None
    if hasattr(scene, "compensated_target_duration"):
        try:
            target_dur = scene.compensated_target_duration()
        except Exception:
            target_dur = None
    if target_dur is None:
        raw_dur = getattr(scene, "audio_duration", None)
        if isinstance(raw_dur, (int, float)) and raw_dur > 0:
            target_dur = float(raw_dur)
    if target_dur is not None:
        bounds.append((t0 + float(target_dur)) - now)

    cue_times = getattr(scene, "cue_times", None) or {}
    if cue_times:
        consumed = getattr(scene, "_consumed_cues", None) or set()
        future_cues = [
            float(t)
            for k, t in cue_times.items()
            if k not in consumed and float(t) > now + 1e-4
        ]
        if future_cues:
            bounds.append(min(future_cues) - now)

    if not bounds:
        return None
    return max(0.0, min(bounds))


def play_live_beats(
    scene,
    plate_mob,
    beats,
    *,
    max_budget: float | None = None,
    min_beat_rt: float = 0.25,
    fg_motion=None,
):
    """Play multi-layered continuous Manim animations when `scene.animate_mode` is True,
    strictly respecting the remaining shot/chapter time budget.

    `beats` may be a zero-arg callable returning `list[tuple[list, float, object]]`
    (so animation factories like `animate_speedometer_gauge` never mutate static-frame
    mobjects when `animate_mode=False`) or a prebuilt list.

    When `fg_motion` is provided, foreground motion updaters are attached before beats
    begin and cleanly cleared in a `finally` block only after all beats complete.
    """
    if not getattr(scene, "animate_mode", False):
        return
    resolved = beats() if callable(beats) else beats
    valid_beats = []
    for anims, rt, rf in resolved:
        valid = [a for a in anims if a is not None]
        if valid:
            valid_beats.append((valid, max(0.05, float(rt)), rf))
    if not valid_beats:
        return

    budget = float(max_budget) if max_budget is not None else _derive_live_beats_budget(scene)
    if budget is not None:
        floor_rt = max(0.05, float(min_beat_rt))
        if budget < floor_rt:
            return
        total_req = sum(rt for _, rt, _ in valid_beats)
        if total_req > budget + 1e-6:
            scale = budget / total_req
            if all(rt * scale >= floor_rt for _, rt, _ in valid_beats):
                valid_beats = [(anims, rt * scale, rf) for anims, rt, rf in valid_beats]
            else:
                kept = list(valid_beats)
                while len(kept) > 1:
                    kept.pop()
                    kept_req = sum(rt for _, rt, _ in kept)
                    if kept_req <= budget + 1e-6:
                        break
                    k_scale = budget / kept_req
                    if all(rt * k_scale >= floor_rt for _, rt, _ in kept):
                        kept = [(anims, rt * k_scale, rf) for anims, rt, rf in kept]
                        break
                if len(kept) == 1 and kept[0][1] > budget:
                    kept = [(kept[0][0], budget, kept[0][2])]
                valid_beats = kept

    attached_fg = False
    if fg_motion is not None:
        from components.shot_helpers import _apply_fg_motion_specs

        _apply_fg_motion_specs(scene, fg_motion)
        attached_fg = True

    try:
        for valid, rt, rf in valid_beats:
            anims_to_play = list(valid)
            if plate_mob is not None:
                anims_to_play.append(plate_mob.animate.scale(1.0 + 0.006 * max(0.3, float(rt))))
            scene.play(*anims_to_play, run_time=float(rt), rate_func=rf)
    finally:
        if attached_fg:
            from components.shot_helpers import clear_fg_motion

            clear_fg_motion(scene)


def animate_bar_chart_growth(chart, *, run_time: float = 1.15):
    """Return a LaggedStart animation growing every 3D RTL bar fill from right to left."""
    from manim import LaggedStart, UpdateFromAlphaFunc

    anims = []
    for row in getattr(chart, "rows", ()):
        fill = getattr(row, "fill", None)
        if fill is None or len(fill) == 0 or float(getattr(fill, "width", 0.0)) <= 1e-4:
            continue
        target_w = max(float(fill.width), 0.04)
        right_edge = fill.get_right().copy()

        def _grow_bar(mob, alpha, _tw=target_w, _re=right_edge):
            w = max(0.04, _tw * max(0.02, float(alpha)))
            mob.stretch_to_fit_width(w)
            mob.align_to(_re, RIGHT)

        anims.append(UpdateFromAlphaFunc(fill, _grow_bar, run_time=run_time, rate_func=EASE.expressive))
    return LaggedStart(*anims, lag_ratio=0.16)


def smartphone_mockup(
    *,
    width: float = 2.08,
    height: float = 4.20,
    target_height: float | None = None,
    accent: str = C.TEAL,
    status_color: str | None = None,
    title_text: str | None = None,
    sub_text: str | None = None,
    badge_text: str | None = None,
    icon_name: str = "grid-fill",
    emblem_text: str | None = None,
    emblem_mob=None,
    extra_content=None,
    show_qr: bool = True,
    show_chip: bool = True,
    show_bars: bool = True,
    show_app_grid: bool = False,
    app_icons: tuple[tuple[str, str], ...] | None = None,
    show_dock: bool = False,
    dock_icons: tuple[tuple[str, str], ...] | None = None,
    show_status_chrome: bool = False,
    show_bio_header: bool = True,
    show_scan_arc: bool = True,
    bar_values: tuple[tuple[float, str], ...] | None = None,
    custom_bars=None,
    title_size: int = 28,
    sub_size: int = 22,
    badge_size: int = 34,
    caption_text: str | None = None,
    caption_color: str | None = None,
    caption_size: int = 42,
    caption_max_width: float = 3.80,
    caption_buff: float = 0.22,
    lint_ignore_text: bool = True,
):
    """Episode-agnostic tall modern smartphone vector mockup (`~9:19.5`, strictly `height >= 1.8 * width`).

    Supports animated interior UI via exposed `.bezel`, `.screen`, `.scan_arc`, `.bio_ring`,
    `.icon_mob`, `.qr`, `.bars`, `.verified`, `.title_mob`, `.sub_mob`, `.badge_mob`,
    `.app_tiles`, `.dock`, and `.status_chrome` attributes.
    """
    from manim import Arc, Circle, Dot, RoundedRectangle
    from components.badges import bignum, qmark
    from components.tokens import ui_color

    eff_h = max(2.8, float(height))
    eff_w = min(float(width), eff_h / 1.85)
    eff_status = accent if status_color is None else status_color

    bezel_r = min(0.30, eff_w * 0.145)
    bezel = RoundedRectangle(
        corner_radius=bezel_r,
        width=eff_w,
        height=eff_h,
        fill_color=C.SURFACE_DEEP,
        fill_opacity=0.98,
        stroke_color=accent,
        stroke_width=3.4,
    )
    scr_w = eff_w - 0.18
    scr_h = eff_h - 0.22
    screen = RoundedRectangle(
        corner_radius=max(0.14, bezel_r - 0.08),
        width=scr_w,
        height=scr_h,
        fill_color=C.BG_DEEP,
        fill_opacity=0.98,
        stroke_color=C.BORDER,
        stroke_width=1.4,
    )

    # Dynamic island pill + optional realistic status bar chrome (signal, wifi, battery — zero text)
    island = RoundedRectangle(
        corner_radius=0.055,
        width=eff_w * 0.34,
        height=0.10,
        fill_color=C.SURFACE_DEEP,
        fill_opacity=1.0,
        stroke_color=C.BORDER,
        stroke_width=1.0,
    )
    island.move_to([0.0, screen.get_top()[1] - 0.13, 0.0])
    cam_dot = Circle(
        radius=0.024,
        fill_color=C.SKY_LIGHT,
        fill_opacity=0.75,
        stroke_width=0,
    ).move_to([island.get_right()[0] - 0.08, island.get_center()[1], 0.0])
    status_chrome = Group()
    if show_status_chrome:
        st_h = max(0.068, min(0.092, eff_w * 0.038))
        side_gap = max(0.18, float(screen.get_right()[0] - island.get_right()[0]) - 0.14)
        sig_ic = direct_icon("reception-4", C.TEXT_SOFT, height=st_h, bg=C.BG_DEEP)
        wifi_ic = direct_icon("wifi", C.TEXT_SOFT, height=st_h * 0.96, bg=C.BG_DEEP)
        batt_ic = direct_icon("battery-full", C.TEAL_LIGHT, height=st_h * 1.08, bg=C.BG_DEEP)
        right_chrome = Group(wifi_ic, sig_ic).arrange(RIGHT, buff=0.04)
        if float(right_chrome.width) > side_gap:
            right_chrome.scale_to_fit_width(side_gap)
        if float(batt_ic.width) > side_gap * 0.72:
            batt_ic.scale_to_fit_width(side_gap * 0.72)
        right_chrome.move_to(
            [
                (float(island.get_right()[0]) + float(screen.get_right()[0])) / 2.0 - 0.01,
                float(island.get_center()[1]),
                0.0,
            ]
        )
        batt_ic.move_to(
            [
                (float(screen.get_left()[0]) + float(island.get_left()[0])) / 2.0 + 0.01,
                float(island.get_center()[1]),
                0.0,
            ]
        )
        status_chrome.add(batt_ic, right_chrome)
    status_pill = Group(island, cam_dot, status_chrome) if show_status_chrome else VGroup(island, cam_dot)

    home_bar = RoundedRectangle(
        corner_radius=0.025,
        width=eff_w * 0.38,
        height=0.05,
        fill_color=C.BORDER,
        fill_opacity=0.85,
        stroke_width=0,
    )
    home_bar.move_to([0.0, screen.get_bottom()[1] + 0.11, 0.0])

    inner_max_w = max(1.1, scr_w - 0.24)
    inner_top_y = float(island.get_bottom()[1]) - 0.12
    inner_bot_y = float(home_bar.get_top()[1]) + 0.12

    ui_sections: list = []

    verified = None
    chip_grp = None
    if show_chip:
        chip = RoundedRectangle(
            corner_radius=0.05,
            width=0.38,
            height=0.26,
            fill_color=C.GOLD,
            fill_opacity=0.92,
            stroke_color=C.CREAM,
            stroke_width=1.3,
        )
        chip_h = Line(LEFT * 0.14, RIGHT * 0.14, color=C.BG_DEEP, stroke_width=1.4)
        chip_v = Line(UP * 0.09, DOWN * 0.09, color=C.BG_DEEP, stroke_width=1.4)
        chip_grp = VGroup(chip, chip_h, chip_v)
        verified = direct_icon("patch-check-fill", eff_status, height=0.28, bg=C.BG_DEEP)
        top_bar = rtl_row(chip_grp, verified, buff=max(0.24, inner_max_w - chip_grp.width - verified.width - 0.12))
        ui_sections.append(top_bar)

    ring_r = min(0.32 if show_app_grid else 0.42, inner_max_w * (0.18 if show_app_grid else 0.24))
    scan_arc = Arc(radius=ring_r, start_angle=0.3, angle=2.2, color=C.GOLD, stroke_width=3.6 if show_app_grid else 3.8)
    if emblem_mob is not None:
        icon_mob = emblem_mob
        if float(icon_mob.width) > inner_max_w * 0.88 and float(icon_mob.width) > 1e-6:
            icon_mob.scale_to_fit_width(inner_max_w * 0.88)
        mark_lint_ignore(icon_mob)
    elif emblem_text is not None:
        if emblem_text in ("؟", "arabic-question"):
            icon_mob = qmark(size=120, color=accent, bg=C.BG_DEEP)
            icon_mob.scale_to_fit_height(ring_r * 1.62)
        else:
            icon_mob = scaled_ar_label(
                str(emblem_text),
                size=44,
                color=accent,
                max_width=inner_max_w * 0.65,
                alignment="CENTER",
                bg=C.BG_DEEP,
                fit_via_scale=True,
            )
        mark_lint_ignore(icon_mob)
    else:
        icon_mob = direct_icon(icon_name, accent, height=ring_r * 1.18, bg=C.BG_DEEP)
    if show_scan_arc:
        bio_ring = Group(scan_arc, icon_mob)
    else:
        scan_arc.set_stroke(opacity=0.0)
        bio_ring = Group(icon_mob)
    if show_bio_header:
        ui_sections.append(bio_ring)

    badge_mob = None
    if badge_text:
        badge_mob = bignum(str(badge_text), size=int(badge_size), color=accent, bg=C.BG_DEEP)
        if float(badge_mob.width) > inner_max_w:
            badge_mob.scale_to_fit_width(inner_max_w)
        ui_sections.append(badge_mob)

    title_mob = None
    if title_text:
        title_str = str(title_text)
        title_mob = scaled_ar_label(
            title_str,
            size=int(title_size),
            color=C.CREAM if badge_text else accent,
            max_width=inner_max_w,
            alignment="CENTER",
            bg=C.BG_DEEP,
            fit_via_scale=True,
            weight="Bold",
            allow_latin=any("A" <= ch <= "Z" or "a" <= ch <= "z" for ch in title_str),
        )
        ui_sections.append(title_mob)

    sub_mob = None
    if sub_text:
        sub_str = str(sub_text)
        sub_mob = scaled_ar_label(
            sub_str,
            size=int(sub_size),
            color=C.TEXT_SOFT,
            max_width=inner_max_w,
            alignment="CENTER",
            bg=C.BG_DEEP,
            fit_via_scale=True,
            weight="NORMAL",
            allow_latin=any("A" <= ch <= "Z" or "a" <= ch <= "z" for ch in sub_str),
        )
        ui_sections.append(sub_mob)

    app_tiles_grp = Group()
    if show_app_grid:
        default_apps: tuple[tuple[str, str], ...] = (
            ("grid-fill", C.TEAL),
            ("passport-fill", C.SKY_LIGHT),
            ("wallet2", C.GOLD),
            ("heart-pulse-fill", C.CORAL),
            ("person-vcard-fill", C.TEAL_LIGHT),
            ("file-earmark-text-fill", C.GOLD_LIGHT),
            ("building-fill", C.SKY_LIGHT),
            ("qr-code-scan", C.TEAL),
            ("gear-fill", C.CREAM),
        )
        tile_specs = app_icons if app_icons is not None else default_apps
        cols = 3
        rows = max(1, (len(tile_specs) + cols - 1) // cols)
        tile_buff = min(0.13, inner_max_w * 0.068)
        tile_sz = min(0.54, (inner_max_w - tile_buff * (cols - 1)) / float(cols))
        tiles = []
        for ic_name, ic_col in tile_specs:
            t_col = ui_color(ic_col, C.SURFACE_ELEVATED)
            tile_bg = RoundedRectangle(
                corner_radius=tile_sz * 0.24,
                width=tile_sz,
                height=tile_sz,
                fill_color=C.SURFACE_ELEVATED,
                fill_opacity=0.94,
                stroke_color=t_col,
                stroke_width=1.6,
                stroke_opacity=0.88,
            )
            tile_ic = direct_icon(ic_name, t_col, height=tile_sz * 0.54, bg=C.SURFACE_ELEVATED)
            tile = Group(tile_bg, tile_ic)
            tiles.append(tile)
        app_tiles_grp = Group(*tiles).arrange_in_grid(rows=rows, cols=cols, buff=tile_buff)
        page_dots = VGroup(
            Dot(radius=0.026, color=C.BORDER, fill_opacity=0.75),
            Dot(radius=0.032, color=ui_color(accent, C.BG_DEEP), fill_opacity=0.98),
            Dot(radius=0.026, color=C.BORDER, fill_opacity=0.75),
        ).arrange(RIGHT, buff=0.08)
        ui_sections.append(Group(app_tiles_grp, page_dots).arrange(DOWN, buff=0.11))

    if extra_content is not None:
        if float(extra_content.width) > inner_max_w and float(extra_content.width) > 1e-6:
            extra_content.scale_to_fit_width(inner_max_w)
        ui_sections.append(extra_content)

    qr_grp = VGroup()
    if show_qr:
        qr_cells = VGroup()
        pattern = (
            (1, 1, 0, 1),
            (1, 0, 1, 0),
            (0, 1, 1, 1),
            (1, 0, 1, 1),
        )
        cell_sz = min(0.10, inner_max_w * 0.055)
        for row_vals in pattern:
            for val in row_vals:
                qr_cells.add(
                    Rectangle(
                        width=cell_sz,
                        height=cell_sz,
                        fill_color=C.CREAM if val else C.SURFACE_ELEVATED,
                        fill_opacity=0.95 if val else 0.40,
                        stroke_width=0,
                    )
                )
        qr_cells.arrange_in_grid(rows=4, cols=4, buff=0.024)
        qr_frame = RoundedRectangle(
            corner_radius=0.05,
            width=qr_cells.width + 0.10,
            height=qr_cells.height + 0.10,
            fill_color=C.SURFACE,
            fill_opacity=0.90,
            stroke_color=accent,
            stroke_width=1.4,
        )
        qr_grp = VGroup(qr_frame, qr_cells)

    bars = VGroup()
    if custom_bars is not None:
        bars = custom_bars
    elif show_bars:
        specs = bar_values if bar_values is not None else ((0.86, accent), (0.62, C.GOLD), (0.45, C.SKY_LIGHT))
        bar_w = max(0.68, inner_max_w - (float(qr_grp.width) + 0.16 if show_qr else 0.12))
        bars = VGroup(*[mini_meter(frac, col, width=bar_w, height=0.085) for frac, col in specs]).arrange(
            DOWN, buff=0.08, aligned_edge=RIGHT
        )

    has_bars = custom_bars is not None or show_bars
    if show_qr and has_bars:
        bottom_ui = rtl_row(qr_grp, bars, buff=0.12)
        ui_sections.append(bottom_ui)
    elif show_qr:
        ui_sections.append(qr_grp)
    elif has_bars:
        ui_sections.append(bars)

    dock_grp = Group()
    content_bot_y = inner_bot_y
    if show_dock:
        default_dock: tuple[tuple[str, str], ...] = (
            ("house-door-fill", accent),
            ("search", C.TEXT_SOFT),
            ("bell-fill", C.GOLD),
            ("shield-check", C.TEAL_LIGHT),
        )
        d_specs = dock_icons if dock_icons is not None else default_dock
        dock_h = min(0.48, inner_max_w * 0.25)
        dock_bg = RoundedRectangle(
            corner_radius=dock_h * 0.34,
            width=inner_max_w,
            height=dock_h,
            fill_color=C.SURFACE,
            fill_opacity=0.92,
            stroke_color=C.BORDER,
            stroke_width=1.2,
        )
        d_ic_h = dock_h * 0.50
        d_items = [direct_icon(ic_name, ui_color(ic_col, C.SURFACE), height=d_ic_h, bg=C.SURFACE) for ic_name, ic_col in d_specs]
        d_row = Group(*d_items).arrange(RIGHT, buff=max(0.14, (inner_max_w - len(d_items) * d_ic_h - 0.36) / max(1, len(d_items) - 1)))
        if float(d_row.width) > inner_max_w - 0.24:
            d_row.scale_to_fit_width(inner_max_w - 0.24)
        dock_grp = Group(dock_bg, d_row)
        # Anchor bottom navigation dock cleanly right above the home indicator bar
        dock_grp.move_to([0.0, float(home_bar.get_top()[1]) + 0.08 + float(dock_grp.height) / 2.0, 0.0])
        content_bot_y = float(dock_grp.get_top()[1]) + 0.14

    content_avail_h = max(1.2, inner_top_y - content_bot_y)
    inner_stack = Group(*ui_sections).arrange(DOWN, buff=0.14 if show_app_grid else 0.15) if ui_sections else Group()
    if len(inner_stack) > 0:
        if float(inner_stack.width) > inner_max_w:
            inner_stack.scale_to_fit_width(inner_max_w)
        if float(inner_stack.height) > content_avail_h:
            inner_stack.scale_to_fit_height(content_avail_h)
        inner_stack.move_to([0.0, (inner_top_y + content_bot_y) / 2.0, 0.0])

    for m in (bezel, screen, status_pill, scan_arc, qr_grp, home_bar, app_tiles_grp, dock_grp, status_chrome):
        mark_lint_ignore(m)
    if chip_grp is not None:
        mark_lint_ignore(chip_grp)
    if lint_ignore_text:
        for tm in (title_mob, sub_mob, badge_mob):
            if tm is not None:
                mark_lint_ignore(tm)

    phone_body = Group(bezel, screen, status_pill, inner_stack, dock_grp, home_bar) if show_dock else Group(bezel, screen, status_pill, inner_stack, home_bar)
    if target_height is not None:
        phone_body.scale_to_fit_height(float(target_height))

    caption_mob = None
    if caption_text:
        from components.badges import fit_arabic_text

        caption_mob = fit_arabic_text(
            str(caption_text),
            max_width=float(caption_max_width),
            size=int(caption_size),
            color=accent if caption_color is None else caption_color,
            bg=C.BG,
            max_lines=1,
            aligned_edge=ORIGIN,
            strict_single_line=True,
        )
        phone = centered_stack(phone_body, caption_mob, buff=float(caption_buff))
    else:
        phone = phone_body

    phone.bezel = bezel
    phone.screen = screen
    phone.scan_arc = scan_arc
    phone.bio_ring = bio_ring
    phone.icon_mob = icon_mob
    phone.qr = qr_grp
    phone.bars = bars
    phone.verified = verified
    phone.title_mob = title_mob
    phone.sub_mob = sub_mob
    phone.badge_mob = badge_mob
    phone.caption_mob = caption_mob
    phone.extra_content = extra_content
    phone.app_tiles = app_tiles_grp
    phone.dock = dock_grp
    phone.status_chrome = status_chrome
    return phone


def accent_rail(height: float, color: str, width: float = 0.045, *, opacity: float = 0.95) -> Rectangle:
    """Clean vertical editorial accent bar (delegates to `accent_rule`)."""
    return accent_rule(width=width, color=color, height=height, opacity=opacity)


def hairline(width: float, color: str = C.GOLD, opacity: float = 0.45, stroke_width: float = 1.6) -> Line:
    """Subtle horizontal editorial separator (delegates to `h_divider`)."""
    return h_divider(width=width, color=color, opacity=opacity, stroke_width=stroke_width)


def v_hairline(height: float = 3.2, color: str = "#B8A6D9", stroke_width: float = 1.6, opacity: float = 0.60) -> Line:
    """Subtle vertical editorial separator (delegates to `v_divider`)."""
    return v_divider(height=height, color=color, opacity=opacity, stroke_width=stroke_width)


def rel_offset(mob, vec):
    """Pure-relational offset via `next_to(..., ORIGIN, buff=0)`."""
    return mob.next_to(mob.get_center() + vec, ORIGIN, buff=0)


def ar_single_label(
    text: str,
    *,
    max_width: float,
    color: str = C.CREAM,
    size: int = 38,
    alignment: str = "RIGHT",
    bg: str = C.BG,
    weight: str | None = None,
    allow_latin: bool = False,
) -> VGroup:
    """Strict >=38pt single-line RTL Arabic label guaranteed to pass mobile layout-lint."""
    from components.arabic import ar_title
    from components.tokens import text_color as _text_color

    kw = {"weight": weight} if weight is not None else {}
    return ar_title(
        text, size=max(MIN_FONT_SIZE, int(size)), color=_text_color(color, bg),
        max_width=max_width, alignment=alignment, max_lines=1, strict_single_line=True,
        allow_latin=allow_latin, **kw,
    )


def scaled_ar_label(
    text: str,
    *,
    max_width: float,
    color: str = C.CREAM,
    size: int = 26,
    alignment: str = "RIGHT",
    bg: str = C.BG,
    fit_via_scale: bool = False,
    weight: str | None = None,
    allow_latin: bool = False,
) -> VGroup:
    """Single-line RTL Arabic label scaled cleanly for primary/secondary hierarchy."""
    from components.arabic import _default_kufi_weight, ar, ar_title
    from components.tokens import text_color as _text_color

    eff_weight = weight if weight is not None else _default_kufi_weight(size)
    if fit_via_scale:
        base_pt = max(MIN_FONT_SIZE, int(size))
        mob = ar(
            text, size=base_pt, color=_text_color(color, bg),
            allow_latin=allow_latin, weight=eff_weight,
        )
        if float(size) < float(base_pt):
            mob.scale(float(size) / float(base_pt))
        if mob.width > max_width and mob.width > 0:
            mob.scale_to_fit_width(max_width)
        return VGroup(mob)

    target = max(18, int(size))
    base = max(MIN_FONT_SIZE, target)
    scale_ratio = target / float(base)
    lbl = ar_title(
        text, size=base, color=_text_color(color, bg), max_width=max_width / scale_ratio,
        alignment=alignment, max_lines=1, strict_single_line=True,
        allow_latin=allow_latin, weight=eff_weight,
    )
    if scale_ratio < 1.0:
        lbl.scale(scale_ratio)
    return lbl


def bullet_line(
    text: str,
    accent: str,
    max_width: float,
    size: int = MIN_FONT_SIZE,
    *,
    dot_radius: float = 0.075,
    text_pad: float = 0.34,
    use_ui_color: bool = False,
    bg: str = C.BG,
    weight: str | None = None,
) -> VGroup:
    """Strictly single-line RTL editorial bullet with crisp color dot (lighter Regular weight by default)."""
    from manim import Dot
    from components.arabic import ar_title
    from components.tokens import text_color as _text_color, ui_color as _ui_color

    col = _ui_color(accent, bg) if use_ui_color else accent
    dot = Dot(radius=dot_radius, color=col, fill_opacity=0.95)
    eff_weight = weight if weight is not None else "NORMAL"
    lbl = ar_title(
        text,
        size=max(MIN_FONT_SIZE, int(size)) if use_ui_color else size,
        color=_text_color(C.CREAM, bg) if use_ui_color else C.CREAM,
        max_width=max_width - text_pad,
        alignment="RIGHT",
        max_lines=1,
        strict_single_line=True,
        weight=eff_weight,
    )
    return rtl_row(dot, lbl, buff=0.18)


def scaled_bullet_line(
    text: str,
    accent: str,
    max_width: float,
    size: int = 24,
    *,
    dot_radius: float = 0.052,
    buff: float = 0.14,
    text_pad: float = 0.26,
    use_ui_color: bool = False,
    fit_via_scale: bool = True,
    bg: str = C.BG,
    color: str = C.CREAM,
    weight: str | None = None,
) -> VGroup:
    """Refined single-line RTL editorial bullet with proportional dot marker (lighter Regular weight by default)."""
    from manim import Dot
    from components.tokens import ui_color as _ui_color

    dot = Dot(radius=dot_radius, color=_ui_color(accent, bg) if use_ui_color else accent, fill_opacity=0.95)
    eff_weight = weight if weight is not None else "NORMAL"
    lbl = scaled_ar_label(
        text, size=size, color=color, max_width=max_width - text_pad,
        alignment="RIGHT", bg=bg, fit_via_scale=fit_via_scale, weight=eff_weight,
    )
    return rtl_row(dot, lbl, buff=buff)


def takeaway_strip(text: str, accent: str, width: float = 11.10) -> VGroup:
    """Full-width bottom editorial takeaway anchored by a crisp right accent bar."""
    from components.arabic import ar_title

    lbl = ar_title(
        text, size=40, color=C.CREAM, max_width=width - 0.55,
        alignment="RIGHT", max_lines=1, strict_single_line=True,
    )
    bar = accent_rail(max(0.66, float(lbl.height) + 0.14), accent, width=0.10)
    row = rtl_row(bar, lbl, buff=0.24)
    rule = hairline(width, color=accent, opacity=0.38)
    return VGroup(rule, row).arrange(DOWN, buff=0.20, aligned_edge=RIGHT)


def attach_float(scene, mob, amp: float = 0.045, freq: float = 1.6, phase: float = 0.0) -> None:
    """Smooth continuous vertical levitation in animate_mode (zero impact on static PNG)."""
    if not getattr(scene, "animate_mode", False):
        return
    state = {"t": phase, "prev_dy": 0.0}

    def _upd(m, dt):
        state["t"] += dt * freq
        dy = amp * math.sin(state["t"])
        rel_offset(m, UP * (dy - state["prev_dy"]))
        state["prev_dy"] = dy

    mob.add_updater(_upd)


def attach_pulse_glow(scene, mob, base_op: float = 0.28, amp: float = 0.18, freq: float = 2.4, phase: float = 0.0) -> None:
    """Continuous breathing opacity pulse on glow rings/beacons in animate_mode."""
    if not getattr(scene, "animate_mode", False):
        return
    state = {"t": phase}

    def _upd(m, dt):
        state["t"] += dt * freq
        op = max(0.05, min(0.95, base_op + amp * math.sin(state["t"])))
        m.set_stroke(opacity=op)
        if m.get_fill_opacity() > 0.01:
            m.set_fill(opacity=op * 0.45)

    mob.add_updater(_upd)


def attach_spin(scene, mob, rate: float = 0.38) -> None:
    """Continuous smooth orbital rotation around mob center in animate_mode."""
    if not getattr(scene, "animate_mode", False):
        return
    mob.add_updater(lambda m, dt: m.rotate(rate * dt))


def attach_flow_packets(
    scene,
    line_mob: Line,
    color: str = C.GOLD,
    count: int = 3,
    radius: float = 0.065,
    speed: float = 0.52,
    reverse: bool = False,
) -> VGroup:
    """Create glowing data/currency packets that travel continuously along `line_mob`."""
    from manim import Circle, Dot

    packets = VGroup()
    for i in range(count):
        alpha0 = (i + 0.35) / float(count)
        pos = line_mob.point_from_proportion(1.0 - alpha0 if reverse else alpha0)
        core = Dot(point=pos, radius=radius, color=color)
        halo = Circle(
            radius=radius * 2.0, stroke_color=color, stroke_width=1.8,
            stroke_opacity=0.45, fill_color=color, fill_opacity=0.16,
        ).next_to(pos, ORIGIN, buff=0)
        pkt = VGroup(halo, core)
        packets.add(pkt)
        if getattr(scene, "animate_mode", False):
            st = {"a": alpha0}

            def _make_upd(state_dict, ln, rev):
                def _upd(m, dt):
                    state_dict["a"] = (state_dict["a"] + dt * speed) % 1.0
                    p = 1.0 - state_dict["a"] if rev else state_dict["a"]
                    m.next_to(ln.point_from_proportion(p), ORIGIN, buff=0)
                return _upd

            pkt.add_updater(_make_upd(st, line_mob, reverse))
    return packets


def attach_scan_line(scene, beam_mob: Line, axis: str = "y", span: float = 1.4, speed: float = 1.5) -> None:
    """Continuous harmonic audit/radar scanner sweep along X or Y axis."""
    if not getattr(scene, "animate_mode", False):
        return
    state = {"t": 0.0, "prev": 0.0}
    vec = UP if axis == "y" else RIGHT

    def _upd(m, dt):
        state["t"] += dt * speed
        offset = (span * 0.5) * math.sin(state["t"])
        rel_offset(m, vec * (offset - state["prev"]))
        state["prev"] = offset

    beam_mob.add_updater(_upd)


def orbital_telemetry_ring(radius: float, color: str = C.GOLD, accent: str = C.TEAL) -> VGroup:
    """Crisp segmented orbital dial ring with glowing ticks for 3D gauges and emblems."""
    from manim import Arc, Circle

    outer = Circle(radius=radius, stroke_color=color, stroke_width=2.0, stroke_opacity=0.42, fill_opacity=0.0)
    arc1 = Arc(radius=radius + 0.10, start_angle=0.25, angle=1.15, stroke_color=color, stroke_width=3.6, stroke_opacity=0.88)
    arc2 = Arc(radius=radius + 0.10, start_angle=math.pi + 0.25, angle=1.15, stroke_color=accent, stroke_width=3.6, stroke_opacity=0.82)
    ticks = VGroup()
    for k in range(12):
        ang = k * (2.0 * math.pi / 12.0)
        p0 = np.array([(radius - 0.06) * math.cos(ang), (radius - 0.06) * math.sin(ang), 0.0])
        p1 = np.array([(radius + 0.05) * math.cos(ang), (radius + 0.05) * math.sin(ang), 0.0])
        ticks.add(Line(p0, p1, color=color if k % 3 == 0 else accent, stroke_width=2.4 if k % 3 == 0 else 1.4, stroke_opacity=0.72))
    return VGroup(outer, arc1, arc2, ticks)


def layout_portrait_shot(
    grid,
    portrait,
    title_mob,
    secondary_block,
    *,
    accent: str = C.GOLD,
    portrait_gap: float = 0.50,
    title_gap: float = 0.64,
):
    """Commanding full-height 2:3 portrait on RIGHT + Title / wide gap / Secondary block on LEFT."""
    safe_x, safe_top, safe_bot = grid.safe_x, grid.safe_y_top, grid.bottom_floor
    y_mid = (safe_top + safe_bot) / 2.0

    portrait.next_to([safe_x - portrait.width / 2.0, y_mid, 0.0], ORIGIN, buff=0)
    if portrait.get_top()[1] > safe_top:
        rel_offset(portrait, DOWN * (portrait.get_top()[1] - safe_top))
    if portrait.get_bottom()[1] < safe_bot:
        rel_offset(portrait, UP * (safe_bot - portrait.get_bottom()[1]))

    col_right = float(portrait.get_left()[0]) - float(portrait_gap)
    col_left = -safe_x
    col_w = max(2.0, col_right - col_left)

    logo_safe_title_w = max(3.5, col_right - grid.LOGO_CLEAR_LEFT_X)
    if title_mob.width > logo_safe_title_w:
        title_mob.scale_to_fit_width(logo_safe_title_w)
    title_accent = Rectangle(
        width=min(2.15, max(1.2, float(title_mob.width) * 0.42)),
        height=0.055, fill_color=accent, fill_opacity=0.92, stroke_width=0,
    )
    title_group = rtl_stack(title_mob, title_accent, buff=0.11, aligned_edge=RIGHT)
    title_top = min(safe_top - 0.04, float(portrait.get_top()[1]) - 0.04)
    title_group.next_to([col_right - title_group.width / 2.0, title_top - title_group.height / 2.0, 0.0], ORIGIN, buff=0)

    sec_top_limit = float(title_group.get_bottom()[1]) - float(title_gap)
    sec_avail_h = max(1.0, sec_top_limit - safe_bot)
    if secondary_block.width > col_w:
        secondary_block.scale_to_fit_width(col_w)
    if secondary_block.height > sec_avail_h:
        secondary_block.scale_to_fit_height(sec_avail_h)
    secondary_block.next_to([col_right - secondary_block.width / 2.0, sec_top_limit - secondary_block.height / 2.0, 0.0], ORIGIN, buff=0)
    if secondary_block.get_bottom()[1] < safe_bot:
        rel_offset(secondary_block, UP * (safe_bot - secondary_block.get_bottom()[1]))
    if secondary_block.get_left()[0] < col_left:
        rel_offset(secondary_block, RIGHT * (col_left - secondary_block.get_left()[0]))

    return title_group, secondary_block


def editorial_list(
    items: list[tuple[str, str] | tuple[str, str, str]],
    *,
    max_width: float = 6.4,
    size: int = MIN_FONT_SIZE,
    item_buff: float = 0.36,
    weight: str | None = None,
) -> Group:
    """Right-aligned vertical stack of boxless `editorial_line` rows with exposed `.rows`."""
    rows = []
    for spec in items:
        if len(spec) == 3:
            txt, col, ic = spec
            rows.append(editorial_line(txt, col, max_width=max_width, size=size, icon_name=ic, weight=weight))
        else:
            txt, col = spec
            rows.append(editorial_line(txt, col, max_width=max_width, size=size, weight=weight))
    col = rtl_stack(*rows, buff=item_buff, aligned_edge=RIGHT)
    col.rows = rows
    return col


def editorial_context(
    heading: str,
    bullets: list[tuple[str, str]],
    *,
    accent: str,
    width: float = 4.95,
    heading_size: int = 44,
    body_size: int = 28,
) -> VGroup:
    """Concise unboxed RTL editorial context column (Bold heading + Regular secondary bullets + right rail)."""
    from components.badges import bignum
    from components.tokens import ui_color as _ui_color

    col = _ui_color(accent, C.BG)
    inner_w = width - 0.34
    if str(heading).strip().isascii():
        head_mob = VGroup(bignum(str(heading).strip(), size=heading_size, color=C.GOLD_LIGHT))
        if float(head_mob.width) > inner_w:
            head_mob.scale_to_fit_width(inner_w)
    else:
        head_mob = ar_single_label(heading, max_width=inner_w, color=C.GOLD_LIGHT, size=heading_size, alignment="RIGHT")
    rule = Line(ORIGIN, LEFT * inner_w, color=col, stroke_width=3.0, stroke_opacity=0.82)
    eff_body = min(int(body_size), int(heading_size * 2 // 3))
    parts = [head_mob, rule]
    for text, b_col in bullets:
        parts.append(
            scaled_bullet_line(
                text,
                b_col,
                inner_w,
                size=eff_body,
                dot_radius=0.065,
                buff=0.18,
                text_pad=0.32,
                use_ui_color=True,
                fit_via_scale=True,
                weight="NORMAL",
            )
        )
    content = rtl_stack(*parts, buff=0.24, aligned_edge=RIGHT)
    rail = Rectangle(
        width=0.085,
        height=max(2.0, float(content.height) + 0.14),
        fill_color=col,
        fill_opacity=0.92,
        stroke_width=0,
    )
    panel = rtl_row(rail, content, buff=0.22, aligned_edge=UP)
    panel.content = content
    panel.rail = rail
    return panel


def boxless_callout(
    text: str,
    accent: str,
    *,
    icon_name: str | None = None,
    max_width: float = 5.60,
    size: int = 28,
    text_col: str | None = None,
    underline: bool = False,
    secondary: bool = True,
) -> VGroup:
    """Boxless-by-default high-contrast Arabic callout with optional direct icon and accent underline."""
    from components.tokens import text_color as _text_color, ui_color as _ui_color

    col = _ui_color(accent, C.BG)
    t_col = text_col if text_col is not None else _text_color(col, C.BG)
    lbl_max_w = max_width - (0.62 if icon_name else 0.0)
    if secondary:
        lbl = scaled_ar_label(
            text,
            max_width=lbl_max_w,
            color=t_col,
            size=size,
            alignment="RIGHT",
            fit_via_scale=True,
            weight="NORMAL",
        )
    else:
        lbl = ar_single_label(text, max_width=lbl_max_w, color=t_col, size=size, alignment="RIGHT")
    if icon_name:
        ic_h = max(0.32, min(0.42, float(lbl.height) * 1.12))
        ic = direct_icon(icon_name, col, height=ic_h, bg=C.BG)
        row = rtl_row(ic, lbl, buff=0.18)
    else:
        row = VGroup(lbl)
    if underline:
        rule = Line(
            ORIGIN,
            LEFT * max(1.80, float(row.width)),
            color=col,
            stroke_width=2.8,
            stroke_opacity=0.88,
        )
        return rtl_stack(row, rule, buff=0.12, aligned_edge=RIGHT)
    return row


def stat_meter_col(
    primary: str,
    secondary: str,
    accent: str,
    frac: float,
    *,
    max_width: float = 3.4,
    is_numeric: bool = True,
    primary_size: int = 54,
) -> Group:
    """Compact RTL stat column: mini progress meter + primary KPI/heading + lighter single-line label."""
    from components.badges import bignum, fit_arabic_text
    from components.tokens import SIZE

    meter = mini_meter(frac, accent, width=min(2.8, max_width - 0.35), height=0.14)
    pri = (
        bignum(primary, size=primary_size, color=accent, bg=C.BG)
        if is_numeric
        else fit_arabic_text(
            primary,
            max_width=max_width,
            size=primary_size,
            color=accent,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
            weight="Bold",
        )
    )
    sec = fit_arabic_text(
        secondary,
        max_width=max_width,
        size=SIZE.body,
        weight="Regular",
        color=C.TEXT_SOFT,
        bg=C.BG,
        max_lines=1,
        aligned_edge=RIGHT,
        strict_single_line=True,
    )
    return rtl_stack(meter, pri, sec, buff=0.16, aligned_edge=RIGHT)


def instrument_col(
    num_str: str,
    icon_name: str,
    title: str,
    desc: str,
    accent: str,
    *,
    title_color: str | None = None,
    max_width: float = 3.35,
) -> Group:
    """Numbered test/instrument column with inline 1.33x direct icon + bold single-line title & lighter subtitle."""
    from components.arabic import ar_title
    from components.badges import bignum, fit_arabic_text
    from components.tokens import SIZE

    num = bignum(num_str, size=56, color=title_color or accent, bg=C.BG)
    rule = accent_rule(min(1.4, max_width * 0.42), accent)
    top = rtl_row(num, rule, buff=0.20)
    ttl = fit_arabic_text(
        title,
        max_width=max(1.8, max_width - 0.80),
        size=SIZE.card_title,
        color=title_color or accent,
        bg=C.BG,
        max_lines=1,
        aligned_edge=RIGHT,
        strict_single_line=True,
        weight="Bold",
    )
    ttl_row = icon_text_inline(icon_name, ttl, accent, buff=0.18, bg=C.BG)
    sub = ar_title(
        desc,
        size=SIZE.body,
        weight="NORMAL",
        color=C.CREAM,
        max_width=max_width,
        alignment="RIGHT",
        strict_single_line=True,
    )
    col = rtl_stack(top, ttl_row, sub, buff=0.22, aligned_edge=RIGHT)
    col.ic = ttl_row.icon_mob
    return col


__all__ = [
    "REPO_ROOT", "LOGO_SVG", "LOGO_BUNDLED_PNG", "LOGO_CACHE_DIR", "LOGO",
    "SAFE_X", "SAFE_Y", "SAFE_Y_TOP", "SAFE_Y_BOTTOM",
    "SAFE_CONTENT_WIDTH", "SIDE_MARGIN", "SAFE_ZONES",
    "EBU_R95_TITLE_SAFE_RATIO", "EBU_R95_SIDE_MARGIN_RATIO", "SMPTE_ST_2046_1_ACTION_SAFE",
    "HEADLINE_MAX_WIDTH", "MIN_FONT_SIZE", "SMPTE_SAFE_RATIO",
    "DEFAULT_SUBPROCESS_TIMEOUT", "sanitize_svg_markup",
    "_rasterize_svg_to_png", "_strip_svg_gradients", "_load_flat_logo_svg",
    "_rasterize_logo_png", "header", "ensure_logo", "crossfade_plate",
    "transition_plate", "store_shot", "reveal_text", "rtl_row", "rtl_stack", "centered_stack", "labeled_visual", "split_columns", "place_rtl",
    "RTLGrid", "rtl_grid", "LayoutOverflowError",
    "fit",
    "clamp_safe", "uniform_fit",
    "mark_lint_ignore", "v_divider", "h_divider", "accent_rule", "editorial_line", "bottom_strip",
    "direct_icon", "icon_text_inline", "mini_meter", "counter_num",
    "play_live_beats", "animate_bar_chart_growth", "smartphone_mockup",
    "accent_rail", "hairline", "v_hairline", "rel_offset",
    "ar_single_label", "scaled_ar_label", "bullet_line", "scaled_bullet_line", "takeaway_strip",
    "attach_float", "attach_pulse_glow", "attach_spin", "attach_flow_packets", "attach_scan_line",
    "orbital_telemetry_ring", "layout_portrait_shot",
    "editorial_list", "editorial_context", "boxless_callout", "stat_meter_col", "instrument_col",
]
