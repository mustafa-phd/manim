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

MAX_IMAGE_PIXELS = 64_000_000  # 64MP decompression cap (above 8K UHD 33.2MP, blocks decompression bombs)
if Image is not None:
    Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS


def _open_image_safe(path: Path | str, mode: str = "RGB"):
    """Open an image with Pillow while strictly enforcing the 64MP decompression cap."""
    if Image is None:
        raise RuntimeError("Pillow is required to open raster images.")
    Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
    with Image.open(path) as img:
        w, h = img.size
        if int(w) * int(h) > MAX_IMAGE_PIXELS:
            raise Image.DecompressionBombError(
                f"Image size ({w}x{h} = {w * h:,} pixels) exceeds {MAX_IMAGE_PIXELS:,} pixel (64MP) cap."
            )
        return img.convert(mode)

from components.icons import sanitize_svg_markup
from components.plates import (
    INDIGO_RGB as INDIGO,
    _is_valid_cached_file,
    _remote_photo_fetch_enabled,
    assemble_rgba as _assemble,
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
from components.tokens import C, _manim, hex_to_rgb

_REPO_ROOT = Path(__file__).resolve().parent.parent
REAL = _REPO_ROOT / "assets" / "real"
PEOPLE_DIR = _REPO_ROOT / "assets" / "people"
GRADED = REAL / "graded"
_DEFAULT_REAL = REAL
_DEFAULT_GRADED = GRADED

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
) -> Path:
    """Render a high-resolution 2:3 person portrait with a mandatory clean border and aspect-locked soft shadow."""
    if border_width <= 0:
        raise ValueError("Portrait border_width must be > 0 (every person portrait requires a clean border).")
    eff_w, eff_h = resolve_portrait_dimensions(width, height)

    src_path = resolve_portrait_path(name_or_key, people_dir=people_dir)
    px_w, px_h, pad_x, pad_y, canvas_w, canvas_h = _compute_aspect_locked_portrait_geometry(
        eff_w, eff_h
    )
    key = _cache_key(
        "portrait_framed_v3",
        (src_path.name, round(eff_w, 3), round(eff_h, 3), border, int(border_width), int(radius), focus),
        source_path=src_path,
    ) + ".png"
    out = _graded_path(key)

    if not _is_valid_cached_file(out):
        src = _open_image_safe(src_path, "RGB")
        img = ImageOps.fit(src, (px_w, px_h), Image.Resampling.LANCZOS, centering=focus)
        img = ImageEnhance.Color(img).enhance(1.04)
        img = ImageEnhance.Contrast(img).enhance(1.04)
        img = img.filter(ImageFilter.UnsharpMask(radius=1.5, percent=115, threshold=2))

        canvas = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
        mask = _rounded_mask(px_w, px_h, radius)
        shadow = _shadow_layer(px_w, px_h, radius, blur=20, alpha=185)
        shadow_x = min(canvas_w - px_w, max(0, pad_x + 10))
        shadow_y = min(canvas_h - px_h, max(0, pad_y + 16))
        canvas.alpha_composite(shadow, (shadow_x, shadow_y))

        photo = img.convert("RGBA")
        photo.putalpha(mask)
        canvas.alpha_composite(photo, (pad_x, pad_y))

        border_rgb = hex_to_rgb(border) if isinstance(border, str) else tuple(border)
        draw = ImageDraw.Draw(canvas, "RGBA")
        bw = int(border_width)
        # Subtle inner dark keyline + crisp outer institutional border
        draw.rounded_rectangle(
            [pad_x + bw, pad_y + bw, pad_x + px_w - 1 - bw, pad_y + px_h - 1 - bw],
            radius=max(8, radius - bw),
            outline=(18, 0, 43, 180),
            width=3,
        )
        draw.rounded_rectangle(
            [pad_x, pad_y, pad_x + px_w - 1, pad_y + px_h - 1],
            radius=radius,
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
):
    """Build a framed high-resolution 2:3 person portrait ImageMobject with zero aspect-ratio distortion."""
    eff_w, eff_h = resolve_portrait_dimensions(width, height)
    out = render_framed_portrait_plate(
        name_or_key,
        width=eff_w,
        height=eff_h,
        border=border,
        border_width=border_width,
        radius=radius,
        focus=focus,
        people_dir=people_dir,
    )
    m = _manim()
    mob = m.ImageMobject(str(out))
    # Pure isotropic scale: the rendered plate canvas is already aspect-locked to eff_w / eff_h
    mob.scale_to_fit_width(eff_w)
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
        cur_w = float(p.width)
        cur_h = float(p.height)
        cur_ratio = (cur_w / cur_h) if cur_h > 0 else target_ratio
        if abs(cur_ratio - target_ratio) / target_ratio <= 0.005:
            p.scale_to_fit_width(target_w)
        else:
            p.stretch_to_fit_width(target_w)
            p.stretch_to_fit_height(target_h)
        p.portrait_width = target_w
        p.portrait_height = target_h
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
    if Image is not None:
        Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
    img = open_asset_rgb(
        _get_real_dir(),
        "",
        name,
        allow_remote=_remote_photo_fetch_enabled(),
    )
    if Image is not None and hasattr(img, "size"):
        w, h = img.size
        if int(w) * int(h) > MAX_IMAGE_PIXELS:
            img.close()
            raise Image.DecompressionBombError(
                f"Image size ({w}x{h} = {w * h:,} pixels) exceeds {MAX_IMAGE_PIXELS:,} pixel (64MP) cap."
            )
    return img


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
# Security (de679a02): replaced legacy "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost"
# with zero-bypass "--host-resolver-rules=MAP * ~NOTFOUND" + "--proxy-bypass-list=<-loopback>".
_CHROMIUM_NETWORK_ISOLATION_ARGS = (
    "--no-sandbox",
    "--disable-gpu",
    "--proxy-server=http://127.0.0.1:0",
    "--proxy-bypass-list=<-loopback>",
    "--host-resolver-rules=MAP * ~NOTFOUND",
    "--disable-background-networking",
    "--disable-default-apps",
    "--disable-sync",
    "--disable-extensions",
)

_SVG_FORBIDDEN_DTD_RE = re.compile(r"<!\s*(?:DOCTYPE|ENTITY)\b", flags=re.IGNORECASE)
_SVG_FORBIDDEN_SCRIPT_RE = re.compile(r"<\s*script\b", flags=re.IGNORECASE)
_SVG_XMLNS_ATTR_RE = re.compile(
    r"""\bxmlns(?::[A-Za-z0-9_.-]+)?\s*=\s*(?:"[^"]*"|'[^']*')""",
    flags=re.IGNORECASE,
)
_SVG_EXTERNAL_REF_RE = re.compile(r"(?:https?|file)\s*://", flags=re.IGNORECASE)


def _validate_and_sanitize_svg_for_raster(raw_markup: str) -> str:
    """Strictly reject DTD/ENTITY, <script>, and external http/https/file references before sanitizing SVG."""
    text = str(raw_markup or "")
    if _SVG_FORBIDDEN_DTD_RE.search(text):
        raise ValueError("SVG markup rejected: <!DOCTYPE> / <!ENTITY> declarations are forbidden.")
    if _SVG_FORBIDDEN_SCRIPT_RE.search(text):
        raise ValueError("SVG markup rejected: <script> elements are forbidden.")
    without_xmlns = _SVG_XMLNS_ATTR_RE.sub("", text)
    if _SVG_EXTERNAL_REF_RE.search(without_xmlns):
        raise ValueError("SVG markup rejected: external http://, https://, or file:// references are forbidden.")
    return sanitize_svg_markup(text, reject_dtd=True)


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
            str(tmp_svg_path), "-resize", f"{size}x{size}", f"PNG32:{out_png}",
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
            browser = p.chromium.launch(headless=True, args=list(_CHROMIUM_NETWORK_ISOLATION_ARGS))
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
                chrome_bin, "--headless", *_CHROMIUM_NETWORK_ISOLATION_ARGS,
                "--disable-javascript", "--default-background-color=00000000",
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
        f"bg4k_{Path(name).stem}",
        (w, h, norm_name, darken, tint, tuple(scrims)),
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
    """Full-bleed graded real-photo background plate (4K default, or target_size)."""
    return _plate_mobject(render_bg_plate(name, darken=darken, tint=tint, scrims=scrims, target_size=target_size))


def card(name, width=5.0, ratio=0.72, radius=48, darken=0.92, tint=0.08,
         rim=(240, 180, 41), tilt=0):
    """Foreground photo card: rounded mask, gold rim, soft drop shadow."""
    src_path = _ensure_src_path(name)
    norm_name = str(name).strip().replace("\\", "/")
    key = _cache_key(
        f"card_{Path(name).stem}",
        (norm_name, 1100, ratio, radius, darken, tint, tuple(rim), tilt),
        source_path=src_path,
    ) + ".png"
    out = _graded_path(key)
    if not _is_valid_cached_file(out):
        w, h = 1100, int(1100 * ratio)
        img = _scrim(_grade(_cover(_open(name), w, h), darken, tint, sat=1.12),
                     "bottom", 0.45, 0.4)
        photo = img.convert("RGBA")
        photo.putalpha(_rounded_mask(w, h, radius))
        out_img = _assemble(photo, (w + 160, h + 160), (80, 64), 32, radius, 28,
                            tilt=tilt, rim=rim + (235,))
        _atomic_save(out_img, out)
    return _plate_mobject(out, width)


def render_glow_plate(color=(240, 180, 41), alpha=110, size=900, blur=40):
    """Headless vectorized radial light pool generator; returns cached file Path."""
    key = _cache_key("glow", (tuple(color), alpha, size, blur)) + ".png"
    out = _graded_path(key)
    if not _is_valid_cached_file(out):
        img = make_radial_glow_image(color=color, alpha=alpha, size=size, blur=blur)
        _atomic_save(img, out)
    return out


def glow(color=(240, 180, 41), width=6.0, alpha=110):
    """Soft radial light pool behind a hero."""
    return _plate_mobject(render_glow_plate(color=color, alpha=alpha), width)


def split(
    right_name,
    left_name,
    darken=0.72,
    tint=0.18,
    seam=0.5,
    blur=60,
    half=False,
    target_size=None,
):
    """Two real photos fused full-bleed, soft vertical seam (RTL: first photo on right)."""
    r_src = _ensure_src_path(right_name)
    l_src = _ensure_src_path(left_name)
    w, h = _resolve_plate_resolution(target_size)
    key = _cache_key(
        f"split4k_{Path(right_name).stem}_{Path(left_name).stem}",
        (w, h, str(right_name), str(left_name), darken, tint, seam, blur, half),
        source_path=(r_src, l_src),
    ) + ".jpg"
    out = _graded_path(key)
    if not _is_valid_cached_file(out):
        if half:
            hw = int(w * seam) + blur * 2
            r, l = Image.new("RGB", (w, h)), Image.new("RGB", (w, h))
            r.paste(_grade(_cover(_open(right_name), hw, h), darken, tint), (w - hw, 0))
            l.paste(_grade(_cover(_open(left_name), hw, h), darken, tint), (0, 0))
        else:
            r = _grade(_cover(_open(right_name), w, h), darken, tint)
            l = _grade(_cover(_open(left_name), w, h), darken, tint)
        mask_1d = Image.new("L", (w, 1), 0)
        ImageDraw.Draw(mask_1d).rectangle([int(w * seam), 0, w, 0], fill=255)
        if blur > 0:
            mask_1d = mask_1d.filter(ImageFilter.GaussianBlur(blur))
        mask = mask_1d.resize((w, h), Image.Resampling.NEAREST)
        img = Image.composite(r, l, mask)
        img = _finish_plate(img, scrims=(("top", 0.75, 0.4), ("bottom", 0.8, 0.45)), vignette_strength=0.45)
        _atomic_save(img, out, quality=92)
    return _plate_mobject(out)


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
    "glow",
    "load_portrait_registry",
    "rasterize_svg_to_png",
    "render_bg_plate",
    "render_framed_portrait_plate",
    "render_glow_plate",
    "resolve_portrait_dimensions",
    "resolve_portrait_path",
    "split",
]
