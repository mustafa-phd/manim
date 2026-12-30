"""Cinematic real-media compositing: photos graded with PIL (indigo tint,
vignette, scrims, rounded masks, soft shadows, glow), cached under
`assets/real/graded/`, placed as ImageMobjects in Manim.

Canonical implementation inside `components/` (zero upward root imports).
Re-exported at root by `realmedia.py` for 100% backward compatibility.
"""
from __future__ import annotations

import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    import numpy as np
except ImportError:  # pragma: no cover - optional in bare headless environments
    np = None
try:
    from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps
except ImportError:  # pragma: no cover - optional in bare headless environments
    Image = ImageDraw = ImageEnhance = ImageFilter = ImageOps = None  # type: ignore[assignment]

from components.icons import validate_and_sanitize_svg_strict
from components.plates import (
    INDIGO_RGB as INDIGO,
    PLATE_CACHE_VER,
    _compensated_canvas_width,
    _is_valid_cached_file,
    _remote_photo_fetch_enabled,
    atomic_save_image as _atomic_save,
    cache_key as _cache_key,
    finish_plate_image as _finish_plate,
    get_frame_dimensions as _get_frame_dimensions,
    grade_image as _grade,
    make_radial_glow_image,
    open_asset_rgb,
    resolve_contained_asset_path as _resolve_contained,
    resolve_plate_resolution as _resolve_plate_resolution,
    rounded_mask as _rounded_mask,
    scrim_image as _scrim,
    shadow_layer as _shadow_layer,
)
from components.tokens import (
    CHROMIUM_SVG_ISOLATION_ARGS,
    MAX_IMAGE_PIXELS,
    C,
    _manim,
    hex_to_rgb,
    safe_open_image,
)

if Image is not None:
    Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS


def _open_image_safe(path: Path | str, mode: str = "RGB"):
    """Open an image with Pillow while strictly enforcing the 64MP pre-decode cap."""
    if Image is None:
        raise RuntimeError("Pillow is required to open raster images.")
    try:
        with safe_open_image(path, max_pixels=MAX_IMAGE_PIXELS) as img:
            return img.convert(mode)
    except ValueError as exc:
        if "max pixel cap" in str(exc) or "decompression bomb" in str(exc):
            raise Image.DecompressionBombError(str(exc)) from exc
        raise

_REPO_ROOT = Path(__file__).resolve().parent.parent
REAL = _REPO_ROOT / "assets" / "real"
PEOPLE_DIR = _REPO_ROOT / "assets" / "people"
GRADED = REAL / "graded"

_EPISODE_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
_PORTRAIT_REGISTRY_CACHE: dict[tuple[str, str], dict[str, str]] = {}

# Official 2:3 (1024x1536) speaker portrait aspect ratio and default Manim dimensions
PORTRAIT_ASPECT_RATIO = 2.0 / 3.0
MIN_PORTRAIT_HEIGHT = 3.8
MIN_PORTRAIT_WIDTH = round(MIN_PORTRAIT_HEIGHT * PORTRAIT_ASPECT_RATIO, 4)
DEFAULT_PORTRAIT_WIDTH = 3.6
DEFAULT_PORTRAIT_HEIGHT = 5.4
DEFAULT_PORTRAIT_PAIR_WIDTH = 3.2
DEFAULT_PORTRAIT_PAIR_HEIGHT = 4.8


def resolve_portrait_dimensions(
    width: float | None = None,
    height: float | None = None,
    *,
    aspect_ratio: float = PORTRAIT_ASPECT_RATIO,
    default_width: float = DEFAULT_PORTRAIT_WIDTH,
    default_height: float = DEFAULT_PORTRAIT_HEIGHT,
) -> tuple[float, float]:
    """Resolve portrait `(width, height)` preserving exact `2:3` aspect ratio when either axis is omitted."""
    ratio = float(aspect_ratio)
    if ratio <= 0:
        raise ValueError(f"Portrait aspect_ratio must be positive (got {aspect_ratio}).")
    if width is None and height is None:
        return float(default_width), float(default_height)
    if width is None:
        h = float(height)
        if h <= 0:
            raise ValueError(f"Portrait height must be positive (got {height}).")
        return round(h * ratio, 4), h
    if height is None:
        w = float(width)
        if w <= 0:
            raise ValueError(f"Portrait width must be positive (got {width}).")
        return w, round(w / ratio, 4)
    w, h = float(width), float(height)
    if w <= 0 or h <= 0:
        raise ValueError(f"Portrait dimensions must be positive (got {width}x{height}).")
    return w, h


def load_portrait_registry(
    episode_slug: str | None = None,
    *,
    repo_root: Path | None = None,
) -> dict[str, str]:
    """Dynamically load ``PORTRAIT_REGISTRY`` from ``videos/<slug>/episode_config.py``.

    Resolves ``episode_slug`` from the explicit argument, ``MANIM_EPISODE`` env var,
    or a single discovered episode directory under ``videos/`` (zero hardcoded slugs).
    Strictly enforces episode-directory containment and rejects symlinks escaping
    the episode root.
    """
    root = (Path(repo_root) if repo_root is not None else _REPO_ROOT).resolve()
    videos_dir = (root / "videos").resolve()
    slug = (
        str(episode_slug).strip()
        if episode_slug is not None and str(episode_slug).strip()
        else os.environ.get("MANIM_EPISODE", "").strip()
    )
    if not slug:
        candidates = (
            sorted(
                p.parent.name
                for p in videos_dir.glob("*/episode_config.py")
                if not p.parent.is_symlink() and not p.is_symlink()
            )
            if videos_dir.is_dir()
            else []
        )
        slug = candidates[0] if len(candidates) == 1 else ""
    if not slug or not _EPISODE_SLUG_RE.match(slug):
        return {}
    ep_dir_raw = videos_dir / slug
    ep_dir = ep_dir_raw.resolve()
    if ep_dir_raw.is_symlink() or not ep_dir.is_relative_to(videos_dir) or ep_dir == videos_dir:
        raise ValueError(f"Episode directory escapes {videos_dir}: {ep_dir_raw}")
    cfg_raw = ep_dir / "episode_config.py"
    cfg_path = cfg_raw.resolve()
    if not cfg_path.is_relative_to(ep_dir):
        raise ValueError(f"Episode config escapes episode directory {ep_dir}: {cfg_raw}")
    if cfg_raw.is_symlink():
        raise ValueError(f"Symlinked episode config is forbidden: {cfg_raw}")
    cache_key = (str(root), slug)
    cached = _PORTRAIT_REGISTRY_CACHE.get(cache_key)
    if cached is not None:
        return dict(cached)
    if not cfg_path.is_file():
        _PORTRAIT_REGISTRY_CACHE[cache_key] = {}
        return {}
    mod_name = f"_episode_config_{slug.replace('-', '_')}"
    mod = sys.modules.get(mod_name)
    if mod is None or getattr(mod, "__file__", None) != str(cfg_path):
        spec = importlib.util.spec_from_file_location(mod_name, cfg_path)
        if spec is None or spec.loader is None:
            _PORTRAIT_REGISTRY_CACHE[cache_key] = {}
            return {}
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    raw_reg = getattr(mod, "PORTRAIT_REGISTRY", None)
    registry = dict(raw_reg) if isinstance(raw_reg, dict) else {}
    _PORTRAIT_REGISTRY_CACHE[cache_key] = registry
    return dict(registry)


# Active-episode portrait registry loaded dynamically (empty dict for new episodes).
PORTRAIT_REGISTRY: dict[str, str] = load_portrait_registry()


def resolve_portrait_path(
    name_or_key: str,
    *,
    people_dir: Path | None = None,
    portrait_registry: dict[str, str] | None = None,
    episode_slug: str | None = None,
) -> Path:
    """Resolve a person portrait PNG strictly contained under `assets/people/` (or `people_dir`)."""
    raw = str(name_or_key or "").strip()
    if not raw:
        raise ValueError("Portrait name or key must be non-empty.")
    base_dir = Path(people_dir) if people_dir is not None else PEOPLE_DIR
    registry = (
        portrait_registry
        if portrait_registry is not None
        else (load_portrait_registry(episode_slug) if episode_slug is not None else PORTRAIT_REGISTRY)
    )
    filename = registry.get(raw) or registry.get(raw.lower()) or raw
    p = _resolve_contained(base_dir, filename)
    if not p.is_file():
        raise FileNotFoundError(
            f"High-resolution portrait not found in {base_dir}: {p}"
        )
    return p


def _compute_aspect_locked_portrait_geometry(
    width: float,
    height: float,
    *,
    base_px_w: int = 1200,
    min_pad: int = 42,
) -> tuple[int, int, int, int, int, int]:
    """Compute inner photo pixels and proportional outer shadow padding locked to `width / height`.

    Returns `(px_w, px_h, pad_x, pad_y, canvas_w, canvas_h)` such that both the inner
    photo box and the outer padded RGBA canvas match `width / height` within < 0.1%,
    eliminating anisotropic stretching when scaled isotropically in Manim.
    """
    target_ratio = float(width) / float(height)
    px_w = max(240, int(base_px_w))
    px_h = max(240, round(px_w / target_ratio))

    if px_w >= px_h:
        pad_y = max(int(min_pad), 16)
        canvas_h = px_h + 2 * pad_y
        canvas_w = max(px_w + 2 * int(min_pad), round(canvas_h * target_ratio))
        pad_x = (canvas_w - px_w) // 2
    else:
        pad_x = max(int(min_pad), 16)
        canvas_w = px_w + 2 * pad_x
        canvas_h = max(px_h + 2 * int(min_pad), round(canvas_w / target_ratio))
        pad_y = (canvas_h - px_h) // 2

    return px_w, px_h, pad_x, pad_y, canvas_w, canvas_h


def _foreground_raster_scale(manim_width: float, *, min_px: int, baseline_px: int, target_size=None) -> tuple[int, float]:
    """Derive target pixel width and effect scale factor for foreground plates from active render resolution."""
    plate_w, _ = _resolve_plate_resolution(target_size)
    frame_w, _ = _get_frame_dimensions()
    derived = round(float(manim_width) * float(plate_w) / max(1e-6, float(frame_w)))
    px_w = max(int(min_px), int(derived))
    scale = px_w / float(baseline_px)
    return px_w, scale


def _portrait_plate_layout(
    eff_w: float,
    eff_h: float,
    *,
    target_size=None,
) -> tuple[float, int, int, int, int, int, int]:
    """Compute resolution-scaled portrait geometry shared by renderer and mobject scaler."""
    base_px_w, res_scale = _foreground_raster_scale(eff_w, min_px=1200, baseline_px=1200, target_size=target_size)
    scaled_pad = max(42, round(42 * res_scale))
    px_w, px_h, pad_x, pad_y, canvas_w, canvas_h = _compute_aspect_locked_portrait_geometry(
        eff_w, eff_h, base_px_w=base_px_w, min_pad=scaled_pad,
    )
    return res_scale, px_w, px_h, pad_x, pad_y, canvas_w, canvas_h


def render_framed_portrait_plate(
    name_or_key: str,
    width: float | None = DEFAULT_PORTRAIT_WIDTH,
    height: float | None = DEFAULT_PORTRAIT_HEIGHT,
    *,
    border: str = C.GOLD,
    border_width: int = 10,
    radius: int = 44,
    focus: tuple[float, float] = (0.5, 0.22),
    people_dir: Path | None = None,
    target_size=None,
) -> Path:
    """Render a high-resolution 2:3 person portrait with a mandatory clean border and aspect-locked soft shadow."""
    if border_width <= 0:
        raise ValueError("Portrait border_width must be > 0 (every person portrait requires a clean border).")
    eff_w, eff_h = resolve_portrait_dimensions(width, height)

    src_path = resolve_portrait_path(name_or_key, people_dir=people_dir)
    res_scale, px_w, px_h, pad_x, pad_y, canvas_w, canvas_h = _portrait_plate_layout(
        eff_w, eff_h, target_size=target_size,
    )
    scaled_radius = max(8, round(int(radius) * res_scale))
    scaled_bw = max(2, round(int(border_width) * res_scale))
    scaled_blur = max(1, round(20 * res_scale))
    key = _cache_key(
        "portrait_framed_v4",
        (src_path.name, round(eff_w, 3), round(eff_h, 3), px_w, px_h, border, scaled_bw, scaled_radius, focus),
        source_path=src_path,
    ) + ".png"
    out = _graded_path(key)

    if not _is_valid_cached_file(out):
        src = _open_image_safe(src_path, "RGB")
        img = ImageOps.fit(src, (px_w, px_h), Image.Resampling.LANCZOS, centering=focus)
        img = ImageEnhance.Color(img).enhance(1.04)
        img = ImageEnhance.Contrast(img).enhance(1.04)
        img = img.filter(ImageFilter.UnsharpMask(radius=1.5 * res_scale, percent=115, threshold=2))

        canvas = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
        mask = _rounded_mask(px_w, px_h, scaled_radius)
        shadow = _shadow_layer(px_w, px_h, scaled_radius, blur=scaled_blur, alpha=185)
        shadow_x = min(canvas_w - px_w, max(0, pad_x + round(10 * res_scale)))
        shadow_y = min(canvas_h - px_h, max(0, pad_y + round(16 * res_scale)))
        canvas.alpha_composite(shadow, (shadow_x, shadow_y))

        photo = img.convert("RGBA")
        photo.putalpha(mask)
        canvas.alpha_composite(photo, (pad_x, pad_y))

        border_rgb = hex_to_rgb(border) if isinstance(border, str) else tuple(border)
        draw = ImageDraw.Draw(canvas, "RGBA")
        bw = scaled_bw
        # Subtle inner dark keyline + crisp outer institutional border
        draw.rounded_rectangle(
            [pad_x + bw, pad_y + bw, pad_x + px_w - 1 - bw, pad_y + px_h - 1 - bw],
            radius=max(8, scaled_radius - bw),
            outline=(18, 0, 43, 180),
            width=max(2, round(3 * res_scale)),
        )
        draw.rounded_rectangle(
            [pad_x, pad_y, pad_x + px_w - 1, pad_y + px_h - 1],
            radius=scaled_radius,
            outline=border_rgb + (255,),
            width=bw,
        )
        _atomic_save(canvas, out)
    return out


def framed_portrait(
    name_or_key: str,
    width: float | None = DEFAULT_PORTRAIT_WIDTH,
    height: float | None = DEFAULT_PORTRAIT_HEIGHT,
    *,
    border: str = C.GOLD,
    border_width: int = 10,
    radius: int = 44,
    focus: tuple[float, float] = (0.5, 0.22),
    people_dir: Path | None = None,
    target_size=None,
):
    """Build a framed high-resolution 2:3 person portrait ImageMobject with padding-compensated sizing."""
    eff_w, eff_h = resolve_portrait_dimensions(width, height)
    _res_scale, px_w, _px_h, _pad_x, _pad_y, canvas_w, _canvas_h = _portrait_plate_layout(
        eff_w, eff_h, target_size=target_size,
    )
    out = render_framed_portrait_plate(
        name_or_key,
        width=eff_w,
        height=eff_h,
        border=border,
        border_width=border_width,
        radius=radius,
        focus=focus,
        people_dir=people_dir,
        target_size=target_size,
    )
    m = _manim()
    mob = m.ImageMobject(str(out))
    # Compensate for transparent shadow padding so visible portrait matches (eff_w, eff_h) within 1%
    pad_scale = float(canvas_w) / float(max(1, px_w))
    mob.scale_to_fit_width(_compensated_canvas_width(eff_w, px_w, canvas_w))
    mob._canvas_to_visible_scale = pad_scale
    mob.visible_width = eff_w
    mob.visible_height = eff_h
    mob.portrait_width = eff_w
    mob.portrait_height = eff_h
    mob.portrait_aspect_ratio = eff_w / eff_h
    mob.portrait_border = border
    mob.portrait_border_width = int(border_width)
    mob.portrait_source = str(resolve_portrait_path(name_or_key, people_dir=people_dir))
    mob.portrait_plate_path = str(out)
    return mob


def enforce_uniform_portrait_dimensions(portraits, width: float | None = None, height: float | None = None):
    """Ensure every portrait in a multi-person shot has identical width and height dimensions without distortion."""
    items = list(portraits)
    if len(items) < 2:
        return items
    ref_h = float(items[0].height)
    ref_ratio = (float(items[0].width) / ref_h) if ref_h > 1e-6 else PORTRAIT_ASPECT_RATIO
    explicit_dims = (width is not None) or (height is not None)
    if width is not None and height is not None:
        target_w, target_h = float(width), float(height)
    elif height is not None:
        target_h = float(height)
        target_w = target_h * ref_ratio
    elif width is not None:
        target_w = float(width)
        target_h = target_w / ref_ratio
    else:
        target_h = min(float(p.height) for p in items)
        target_w = target_h * ref_ratio
    target_ratio = target_w / target_h if target_h > 0 else PORTRAIT_ASPECT_RATIO
    for p in items:
        pad_scale = float(getattr(p, "_canvas_to_visible_scale", 1.0)) if explicit_dims else 1.0
        eff_canvas_w = target_w * pad_scale
        eff_canvas_h = target_h * pad_scale
        cur_w = float(p.width)
        cur_h = float(p.height)
        cur_ratio = (cur_w / cur_h) if cur_h > 0 else target_ratio
        if abs(cur_ratio - target_ratio) / target_ratio <= 0.005:
            p.scale_to_fit_width(eff_canvas_w)
        else:
            p.stretch_to_fit_width(eff_canvas_w)
            p.stretch_to_fit_height(eff_canvas_h)
        p.portrait_width = target_w
        p.portrait_height = target_h
        p.visible_width = target_w
        p.visible_height = target_h
    return items


def framed_portrait_pair(
    names_or_keys,
    width: float | None = DEFAULT_PORTRAIT_PAIR_WIDTH,
    height: float | None = DEFAULT_PORTRAIT_PAIR_HEIGHT,
    *,
    border: str = C.GOLD,
    borders=None,
    border_width: int = 10,
    radius: int = 44,
    focus: tuple[float, float] = (0.5, 0.22),
    people_dir: Path | None = None,
):
    """Build multiple framed 2:3 person portraits with guaranteed identical width and height."""
    eff_w, eff_h = resolve_portrait_dimensions(
        width,
        height,
        default_width=DEFAULT_PORTRAIT_PAIR_WIDTH,
        default_height=DEFAULT_PORTRAIT_PAIR_HEIGHT,
    )
    keys = list(names_or_keys)
    border_list = list(borders) if borders is not None else [border] * len(keys)
    if len(border_list) != len(keys):
        raise ValueError("`borders` length must match `names_or_keys` length.")
    portraits = [
        framed_portrait(
            k,
            width=eff_w,
            height=eff_h,
            border=b,
            border_width=border_width,
            radius=radius,
            focus=focus,
            people_dir=people_dir,
        )
        for k, b in zip(keys, border_list)
    ]
    return enforce_uniform_portrait_dimensions(portraits, width=eff_w, height=eff_h)


def _get_real_dir() -> Path:
    """Resolve REAL directory."""
    return REAL


def _get_graded_dir() -> Path:
    """Resolve GRADED directory."""
    return GRADED


def _graded_path(filename):
    """Strictly contain graded cache output paths inside GRADED via is_relative_to()."""
    graded_dir = _get_graded_dir()
    graded_dir.mkdir(parents=True, exist_ok=True)
    return _resolve_contained(graded_dir, filename)


def _open(name):
    return open_asset_rgb(
        _get_real_dir(),
        "",
        name,
        allow_remote=_remote_photo_fetch_enabled(),
    )


def _ensure_src_path(name):
    """Ensure source file is strictly contained under assets/real/ and return its Path.

    Strictly honors offline environment guards (`MANIM_OFFLINE`, `MANIM_FETCH_REMOTE_PHOTOS`)
    so local rendering never leaks remote photo fetches offline.
    """
    real_dir = _get_real_dir()
    p = _resolve_contained(real_dir, name)
    if not p.exists():
        if not _remote_photo_fetch_enabled():
            raise FileNotFoundError(
                f"Photographic asset not found in offline mode: {name!r} (expected at {p})"
            )
        img = _open(name)
        if hasattr(img, "close"):
            img.close()
        p = _resolve_contained(real_dir, name)
    return p


def _cover(img, w, h):
    return ImageOps.fit(img, (w, h), Image.Resampling.LANCZOS)


DEFAULT_SVG_RASTER_TIMEOUT = 60
_DEFAULT_SVG_RASTER_SIZE = 1440
# Reuse canonical Chromium isolation flags (zero duplicate flag list)
_CHROMIUM_NETWORK_ISOLATION_ARGS = CHROMIUM_SVG_ISOLATION_ARGS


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


rasterize_svg_to_png = _rasterize_svg_to_png


def _plate_mobject(out, width=None):
    m = _manim()
    mob = m.ImageMobject(str(out))
    if width is None:
        fw, fh = _get_frame_dimensions()
        mob.scale_to_fit_width(fw)
        if mob.height < fh:
            mob.scale_to_fit_height(fh)
    else:
        mob.scale_to_fit_width(width)
    return mob


def render_bg_plate(
    name,
    darken=0.58,
    tint=0.22,
    scrims=(("bottom", 0.85, 0.55), ("top", 0.52, 0.32)),
    target_size=None,
):
    """Headless graded real-photo background plate generator; raises `FileNotFoundError` if photo is missing."""
    src_path = _ensure_src_path(name)
    if not src_path.exists():
        raise FileNotFoundError(
            f"Background photographic asset not found: {name!r} (expected at {src_path})"
        )
    w, h = _resolve_plate_resolution(target_size)
    norm_name = str(name).strip().replace("\\", "/")
    key = _cache_key(
        f"bg_{Path(name).stem}",
        (PLATE_CACHE_VER, w, h, norm_name, darken, tint, tuple(scrims)),
        source_path=src_path,
    ) + ".jpg"
    out = _graded_path(key)
    if not _is_valid_cached_file(out):
        img = _grade(_cover(_open(name), w, h), darken, tint)
        img = _finish_plate(img, scrims=scrims, vignette_strength=0.5)
        _atomic_save(img, out, quality=92)
    return out


def bg(
    name,
    darken=0.58,
    tint=0.22,
    scrims=(("bottom", 0.85, 0.55), ("top", 0.52, 0.32)),
    target_size=None,
):
    """Full-bleed graded real-photo background plate (8K default, or target_size)."""
    return _plate_mobject(render_bg_plate(name, darken=darken, tint=tint, scrims=scrims, target_size=target_size))


def _assemble_rgba(
    body,
    canvas_size,
    pos,
    shadow_dy,
    radius,
    blur,
    alpha=255,
    tilt=0,
    rim=None,
    rim_width: int = 6,
):
    """Composite an RGBA foreground body over its drop shadow with scaled rim stroke and optional tilt."""
    canvas = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
    canvas.alpha_composite(
        _shadow_layer(body.width, body.height, radius, blur, alpha),
        (pos[0], pos[1] + shadow_dy),
    )
    canvas.alpha_composite(body, pos)
    if rim is not None:
        ImageDraw.Draw(canvas).rounded_rectangle(
            [pos[0], pos[1], pos[0] + body.width - 1, pos[1] + body.height - 1],
            radius,
            outline=rim,
            width=max(1, int(rim_width)),
        )
    if tilt:
        canvas = canvas.rotate(tilt, resample=Image.Resampling.BICUBIC, expand=True)
    return canvas


def card(name, width=5.0, ratio=0.72, radius=48, darken=0.92, tint=0.08,
         rim=(240, 180, 41), tilt=0, target_size=None):
    """Foreground photo card: rounded mask, scaled gold rim, soft drop shadow, padding-compensated width."""
    src_path = _ensure_src_path(name)
    norm_name = str(name).strip().replace("\\", "/")
    w, res_scale = _foreground_raster_scale(width, min_px=1100, baseline_px=1100, target_size=target_size)
    h = max(200, round(w * ratio))
    scaled_radius = max(8, round(radius * res_scale))
    scaled_rim_w = max(2, round(6 * res_scale))
    pad_xy = round(160 * res_scale)
    pos = (round(80 * res_scale), round(64 * res_scale))
    shadow_dy = round(32 * res_scale)
    shadow_blur = max(1, round(28 * res_scale))
    key = _cache_key(
        f"card_{Path(name).stem}",
        (PLATE_CACHE_VER, norm_name, w, h, ratio, scaled_radius, scaled_rim_w, darken, tint, tuple(rim), tilt),
        source_path=src_path,
    ) + ".png"
    out = _graded_path(key)
    canvas_w = w + pad_xy
    if not _is_valid_cached_file(out):
        img = _scrim(_grade(_cover(_open(name), w, h), darken, tint, sat=1.12),
                     "bottom", 0.45, 0.4)
        photo = img.convert("RGBA")
        photo.putalpha(_rounded_mask(w, h, scaled_radius))
        out_img = _assemble_rgba(
            photo,
            (w + pad_xy, h + pad_xy),
            pos,
            shadow_dy,
            scaled_radius,
            shadow_blur,
            tilt=tilt,
            rim=rim + (235,),
            rim_width=scaled_rim_w,
        )
        canvas_w = out_img.width
        _atomic_save(out_img, out)
    elif tilt:
        with safe_open_image(out) as _im:
            canvas_w = _im.size[0]
    mob = _plate_mobject(out, _compensated_canvas_width(width, w, canvas_w))
    mob.visible_width = float(width)
    mob.visible_height = float(width) * (float(h) / float(w))
    return mob


def render_glow_plate(color=(240, 180, 41), alpha=110, size=900, blur=40):
    """Headless vectorized radial light pool generator; returns cached file Path."""
    key = _cache_key("glow", (PLATE_CACHE_VER, tuple(color), alpha, size, blur)) + ".png"
    out = _graded_path(key)
    if not _is_valid_cached_file(out):
        img = make_radial_glow_image(color=color, alpha=alpha, size=size, blur=blur)
        _atomic_save(img, out)
    return out


__all__ = [
    "DEFAULT_PORTRAIT_HEIGHT",
    "DEFAULT_PORTRAIT_PAIR_HEIGHT",
    "DEFAULT_PORTRAIT_PAIR_WIDTH",
    "DEFAULT_PORTRAIT_WIDTH",
    "DEFAULT_SVG_RASTER_TIMEOUT",
    "GRADED",
    "INDIGO",
    "MAX_IMAGE_PIXELS",
    "MIN_PORTRAIT_HEIGHT",
    "MIN_PORTRAIT_WIDTH",
    "PEOPLE_DIR",
    "PORTRAIT_ASPECT_RATIO",
    "PORTRAIT_REGISTRY",
    "REAL",
    "bg",
    "card",
    "enforce_uniform_portrait_dimensions",
    "framed_portrait",
    "framed_portrait_pair",
    "load_portrait_registry",
    "rasterize_svg_to_png",
    "render_bg_plate",
    "render_framed_portrait_plate",
    "render_glow_plate",
    "resolve_portrait_dimensions",
    "resolve_portrait_path",
]
