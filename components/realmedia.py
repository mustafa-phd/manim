"""Cinematic real-media compositing: photos graded with PIL (indigo tint,
vignette, scrims, rounded masks, soft shadows, glow), cached under
`assets/real/graded/`, placed as ImageMobjects in Manim.

Canonical implementation inside `components/` (zero upward root imports).
Re-exported at root by `realmedia.py` for 100% backward compatibility.
"""
from __future__ import annotations

import hashlib
import math
import random
import shutil
import subprocess
import sys
import tempfile
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

from components.arabic import (
    load_kufi_pil_font as _load_kufi_pil_font,
    resolve_kufi_font_path as _resolve_kufi_font_path,
)
from components.icons import sanitize_svg_markup
from components.plates import (
    ChapterPlateEngine as ChapterPlateEngine,
    DEFAULT_H as DEFAULT_H,
    DEFAULT_W as DEFAULT_W,
    INDIGO_RGB as INDIGO,
    _is_valid_cached_file,
    assemble_rgba as _assemble,
    atomic_save_image as _atomic_save,
    atomic_save_image as atomic_save_image,
    composite_radial_glow,
    fast_gaussian_blur as _fast_blur,
    get_frame_dimensions as _get_frame_dimensions,
    grade_image as _grade,
    make_clean_indigo_backdrop as make_clean_indigo_backdrop,
    make_radial_glow_image,
    open_asset_rgb,
    resolve_contained_asset_path as _resolve_contained,
    resolve_plate_resolution as _resolve_plate_resolution,
    rounded_mask as _rounded_mask,
    scrim_image as _scrim,
    shadow_layer as _shadow_layer,  # noqa: F401
    vignette_image as _vignette,
)
from components.tokens import C, _manim, ensure_contrast, hex_to_rgb

REAL = Path(__file__).resolve().parent.parent / "assets" / "real"
PEOPLE_DIR = Path(__file__).resolve().parent.parent / "assets" / "people"
GRADED = REAL / "graded"
_DEFAULT_REAL = REAL
_DEFAULT_GRADED = GRADED

PORTRAIT_REGISTRY: dict[str, str] = {
    # Mohammed Sahib al-Darraji (Minister of Digital Economy & Governance)
    "darraji": "محمد صاحب الدراجي.png",
    "darraji.png": "محمد صاحب الدراجي.png",
    "mohammed_al_darraji": "محمد صاحب الدراجي.png",
    "mohammed_sahib_al_darraji": "محمد صاحب الدراجي.png",
    "محمد الدراجي": "محمد صاحب الدراجي.png",
    "محمد صاحب الدراجي": "محمد صاحب الدراجي.png",
    "محمد صاحب الدراجي.png": "محمد صاحب الدراجي.png",
    # Ali al-Zaidi (Prime Minister)
    "zaidi": "علي الزيدي.png",
    "zaidi.png": "علي الزيدي.png",
    "ali_al_zaidi": "علي الزيدي.png",
    "علي الزيدي": "علي الزيدي.png",
    "علي الزيدي.png": "علي الزيدي.png",
    # Mohammed Shia' al-Sudani (Former Prime Minister)
    "sudani": "محمد شياع السوداني.png",
    "sudani.png": "محمد شياع السوداني.png",
    "mohammed_shia_al_sudani": "محمد شياع السوداني.png",
    "السوداني": "محمد شياع السوداني.png",
    "محمد شياع السوداني": "محمد شياع السوداني.png",
    "محمد شياع السوداني.png": "محمد شياع السوداني.png",
    # Hayam al-Yasiri (MP / Former Minister of Communications)
    "yasiri": "هيام الياسري.png",
    "yasiri.png": "هيام الياسري.png",
    "hayam_al_yasiri": "هيام الياسري.png",
    "هيام الياسري": "هيام الياسري.png",
    "هيام الياسري.png": "هيام الياسري.png",
    # Haider al-Abadi (Former Prime Minister)
    "abadi": "حيدر العبادي.png",
    "abadi.png": "حيدر العبادي.png",
    "haider_al_abadi": "حيدر العبادي.png",
    "العبادي": "حيدر العبادي.png",
    "حيدر العبادي": "حيدر العبادي.png",
    "حيدر العبادي.png": "حيدر العبادي.png",
    # Mustafa Sanad (Minister of Communications)
    "sanad": "مصطفى سند.png",
    "sanad.png": "مصطفى سند.png",
    "mustafa_sanad": "مصطفى سند.png",
    "مصطفى سند": "مصطفى سند.png",
    "مصطفى سند.png": "مصطفى سند.png",
    # Mudher Mohammed Salih (Financial Advisor to the Prime Minister)
    "salih": "مظهر محمد صالح.png",
    "salih.png": "مظهر محمد صالح.png",
    "mudher_salih": "مظهر محمد صالح.png",
    "mudher_mohammed_salih": "مظهر محمد صالح.png",
    "مظهر صالح": "مظهر محمد صالح.png",
    "مظهر محمد صالح": "مظهر محمد صالح.png",
    "مظهر محمد صالح.png": "مظهر محمد صالح.png",
    # Yousef al-Kilabi (MP / Deputy Chair of Transport & Communications Committee)
    "kilabi": "يوسف الكلابي.png",
    "kilabi.png": "يوسف الكلابي.png",
    "yousef_al_kilabi": "يوسف الكلابي.png",
    "يوسف الكلابي": "يوسف الكلابي.png",
    "يوسف الكلابي.png": "يوسف الكلابي.png",
    # Mustafa al-Moussawi (Official Spokesperson, Ministry of Digital Economy & Governance)
    "moussawi": "مصطفى الموسوي.png",
    "moussawi.png": "مصطفى الموسوي.png",
    "mustafa_al_moussawi": "مصطفى الموسوي.png",
    "مصطفى الموسوي": "مصطفى الموسوي.png",
    "مصطفى الموسوي.png": "مصطفى الموسوي.png",
    # Riyadh al-Tamimi (Member of Parliament)
    "tamimi": "رياض التميمي.png",
    "tamimi.png": "رياض التميمي.png",
    "riyadh_al_tamimi": "رياض التميمي.png",
    "رياض التميمي": "رياض التميمي.png",
    "رياض التميمي.png": "رياض التميمي.png",
    # Nabil al-Marsoumi (Iraqi Economist)
    "marsoumi": "نبيل المرسومي.png",
    "marsoumi.png": "نبيل المرسومي.png",
    "nabil_al_marsoumi": "نبيل المرسومي.png",
    "نبيل المرسومي": "نبيل المرسومي.png",
    "نبيل المرسومي.png": "نبيل المرسومي.png",
}


def resolve_portrait_path(name_or_key: str, *, people_dir: Path | None = None) -> Path:
    """Resolve a person portrait PNG strictly contained under `assets/people/` (or `people_dir`)."""
    raw = str(name_or_key or "").strip()
    if not raw:
        raise ValueError("Portrait name or key must be non-empty.")
    base_dir = Path(people_dir) if people_dir is not None else PEOPLE_DIR
    filename = PORTRAIT_REGISTRY.get(raw) or PORTRAIT_REGISTRY.get(raw.lower()) or raw
    p = _resolve_contained(base_dir, filename)
    if not p.is_file():
        raise FileNotFoundError(
            f"High-resolution portrait not found in {base_dir}: {p}"
        )
    return p


def render_framed_portrait_plate(
    name_or_key: str,
    width: float = 4.4,
    height: float = 5.4,
    *,
    border: str = C.GOLD,
    border_width: int = 10,
    radius: int = 44,
    focus: tuple[float, float] = (0.5, 0.25),
    people_dir: Path | None = None,
) -> Path:
    """Render a high-resolution person portrait with a mandatory clean border and unified soft shadow."""
    if border_width <= 0:
        raise ValueError("Portrait border_width must be > 0 (every person portrait requires a clean border).")
    if width <= 0 or height <= 0:
        raise ValueError(f"Portrait dimensions must be positive (got {width}x{height}).")
    src_path = resolve_portrait_path(name_or_key, people_dir=people_dir)
    px_w = 1200
    px_h = max(240, round(px_w * float(height) / float(width)))
    key = _cache_key(
        "portrait_framed_v1",
        (src_path.name, round(float(width), 3), round(float(height), 3), border, int(border_width), int(radius), focus),
        source_path=src_path,
    ) + ".png"
    out = _graded_path(key)
    if not _is_valid_cached_file(out):
        src = Image.open(src_path).convert("RGB")
        img = ImageOps.fit(src, (px_w, px_h), Image.Resampling.LANCZOS, centering=focus)
        img = ImageEnhance.Color(img).enhance(1.04)
        img = ImageEnhance.Contrast(img).enhance(1.04)
        img = img.filter(ImageFilter.UnsharpMask(radius=1.5, percent=115, threshold=2))

        pad = 72
        canvas = Image.new("RGBA", (px_w + pad * 2, px_h + pad * 2), (0, 0, 0, 0))
        mask = _rounded_mask(px_w, px_h, radius)
        shadow = _shadow_layer(px_w, px_h, radius, blur=26, alpha=190)
        canvas.alpha_composite(shadow, (pad + 14, pad + 24))

        photo = img.convert("RGBA")
        photo.putalpha(mask)
        canvas.alpha_composite(photo, (pad, pad))

        border_rgb = hex_to_rgb(border) if isinstance(border, str) else tuple(border)
        draw = ImageDraw.Draw(canvas, "RGBA")
        # Outer clean institutional frame + subtle inner dark keyline for crisp separation
        draw.rounded_rectangle(
            [pad + border_width, pad + border_width, pad + px_w - 1 - border_width, pad + px_h - 1 - border_width],
            radius=max(8, radius - border_width),
            outline=(18, 0, 43, 180),
            width=3,
        )
        draw.rounded_rectangle(
            [pad, pad, pad + px_w - 1, pad + px_h - 1],
            radius=radius,
            outline=border_rgb + (255,),
            width=int(border_width),
        )
        _atomic_save(canvas, out)
    return out


def framed_portrait(
    name_or_key: str,
    width: float = 4.4,
    height: float = 5.4,
    *,
    border: str = C.GOLD,
    border_width: int = 10,
    radius: int = 44,
    focus: tuple[float, float] = (0.5, 0.25),
    people_dir: Path | None = None,
):
    """Build a framed high-resolution person portrait ImageMobject from `assets/people/`."""
    out = render_framed_portrait_plate(
        name_or_key,
        width=width,
        height=height,
        border=border,
        border_width=border_width,
        radius=radius,
        focus=focus,
        people_dir=people_dir,
    )
    m = _manim()
    mob = m.ImageMobject(str(out))
    mob.scale_to_fit_width(float(width))
    # Guarantee exact requested target height & width proportions
    if abs(mob.height - float(height)) > 1e-3 and mob.height > 0:
        mob.stretch_to_fit_height(float(height))
    mob.portrait_width = float(width)
    mob.portrait_height = float(height)
    mob.portrait_border = border
    mob.portrait_border_width = int(border_width)
    mob.portrait_source = str(resolve_portrait_path(name_or_key, people_dir=people_dir))
    mob.portrait_plate_path = str(out)
    return mob


def enforce_uniform_portrait_dimensions(portraits, width: float | None = None, height: float | None = None):
    """Ensure every portrait in a multi-person shot has identical width and height dimensions."""
    items = list(portraits)
    if len(items) < 2:
        return items
    target_w = float(width) if width is not None else min(float(p.width) for p in items)
    target_h = float(height) if height is not None else min(float(p.height) for p in items)
    for p in items:
        p.stretch_to_fit_width(target_w)
        p.stretch_to_fit_height(target_h)
        p.portrait_width = target_w
        p.portrait_height = target_h
    return items


def framed_portrait_pair(
    names_or_keys,
    width: float = 3.8,
    height: float = 4.6,
    *,
    border: str = C.GOLD,
    borders=None,
    border_width: int = 10,
    radius: int = 44,
    focus: tuple[float, float] = (0.5, 0.25),
    people_dir: Path | None = None,
):
    """Build multiple framed person portraits with guaranteed identical width and height."""
    keys = list(names_or_keys)
    border_list = list(borders) if borders is not None else [border] * len(keys)
    if len(border_list) != len(keys):
        raise ValueError("`borders` length must match `names_or_keys` length.")
    portraits = [
        framed_portrait(
            k,
            width=width,
            height=height,
            border=b,
            border_width=border_width,
            radius=radius,
            focus=focus,
            people_dir=people_dir,
        )
        for k, b in zip(keys, border_list)
    ]
    return enforce_uniform_portrait_dimensions(portraits, width=width, height=height)


def _get_real_dir() -> Path:
    """Resolve REAL directory, honoring monkeypatches on either components.realmedia or pipeline.realmedia facade."""
    if REAL != _DEFAULT_REAL:
        return REAL
    facade = sys.modules.get("pipeline.realmedia") or sys.modules.get("realmedia")
    if facade is not None:
        facade_real = getattr(facade, "REAL", _DEFAULT_REAL)
        if facade_real != _DEFAULT_REAL:
            return facade_real
    return REAL


def _get_graded_dir() -> Path:
    """Resolve GRADED directory, honoring monkeypatches on either components.realmedia or pipeline.realmedia facade."""
    if GRADED != _DEFAULT_GRADED:
        return GRADED
    facade = sys.modules.get("pipeline.realmedia") or sys.modules.get("realmedia")
    if facade is not None:
        facade_graded = getattr(facade, "GRADED", _DEFAULT_GRADED)
        if facade_graded != _DEFAULT_GRADED:
            return facade_graded
    return GRADED


def _graded_path(filename):
    """Strictly contain graded cache output paths inside GRADED via is_relative_to()."""
    graded_dir = _get_graded_dir()
    graded_dir.mkdir(parents=True, exist_ok=True)
    return _resolve_contained(graded_dir, filename)


def _open(name):
    return open_asset_rgb(_get_real_dir(), "", name)


def _ensure_src_path(name):
    """Ensure source file is strictly contained under assets/real/ and return its Path."""
    real_dir = _get_real_dir()
    p = _resolve_contained(real_dir, name)
    if not p.exists():
        img = _open(name)
        if hasattr(img, "close"):
            img.close()
        p = _resolve_contained(real_dir, name)
    return p


def _cover(img, w, h):
    return ImageOps.fit(img, (w, h), Image.Resampling.LANCZOS)


DEFAULT_SVG_RASTER_TIMEOUT = 60
_DEFAULT_SVG_RASTER_SIZE = 1440


@lru_cache(maxsize=512)
def _hash_asset_file_cached(resolved_path: str, st_size: int, st_mtime_ns: int) -> str:
    """Stream-hash an asset file with SHA-256, cached by `(resolved_path, st_size, st_mtime_ns)`."""
    h = hashlib.sha256()
    with Path(resolved_path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def get_asset_content_hash(path: Path | str) -> str:
    """Return SHA-256 hex digest for `path`, using a stat-keyed LRU cache for O(1) warm lookups."""
    p = Path(path)
    st = p.stat()
    return _hash_asset_file_cached(str(p.resolve()), st.st_size, st.st_mtime_ns)


def _cached_source_fingerprint(source_path):
    """Return `(st_size, sha256_hex)` using the stat-keyed 4K asset hash cache."""
    if source_path is None:
        return None
    if isinstance(source_path, (list, tuple)):
        return tuple(_cached_source_fingerprint(p) for p in source_path)
    p = Path(source_path)
    if not p.exists() or not p.is_file():
        return ("missing", str(p))
    st = p.stat()
    digest = _hash_asset_file_cached(str(p.resolve()), st.st_size, st.st_mtime_ns)
    return (st.st_size, digest)


def clear_asset_hash_cache() -> None:
    """Clear the in-process stat-keyed 4K asset hash cache."""
    _hash_asset_file_cached.cache_clear()


def asset_hash_cache_info():
    """Return `CacheInfo(hits, misses, maxsize, currsize)` for the 4K asset hash cache."""
    return _hash_asset_file_cached.cache_info()


def _cache_key(prefix, params, length=16, source_path=None):
    """Deterministic SHA-256 cache key backed by the stat-keyed 4K asset hash cache."""
    payload = repr(params)
    if source_path is not None:
        payload = f"{payload}|src={_cached_source_fingerprint(source_path)!r}"
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:length]
    return f"{prefix}_{digest}" if prefix else digest


def _rasterize_svg_to_png(
    svg_path: Path | str,
    out_png: Path | str,
    size: int = _DEFAULT_SVG_RASTER_SIZE,
    timeout: int = DEFAULT_SVG_RASTER_TIMEOUT,
) -> bool:
    """Sanitize an SVG file and rasterize it to a transparent RGBA PNG.

    ALL SVG input is strictly sanitized via `sanitize_svg_markup(..., reject_dtd=True)`
    BEFORE any rasterization backend (CairoSVG, rsvg-convert, resvg, Inkscape,
    ImageMagick, Playwright/Chromium, or headless Chrome CLI) is invoked. Raw
    unsanitized SVG file paths are never passed directly to any rasterizer.
    """
    svg_path = Path(svg_path)
    out_png = Path(out_png)
    if not svg_path.is_file():
        return False

    raw_markup = svg_path.read_text(encoding="utf-8")
    sanitized_markup = sanitize_svg_markup(raw_markup, reject_dtd=True)

    out_png.parent.mkdir(parents=True, exist_ok=True)
    out_png.unlink(missing_ok=True)

    tmp_svg_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".svg", encoding="utf-8", delete=False
        ) as tmp_svg:
            tmp_svg.write(sanitized_markup)
            tmp_svg_path = Path(tmp_svg.name)

        # 1. cairosvg (sanitized bytes only)
        try:
            import cairosvg
            cairosvg.svg2png(
                bytestring=sanitized_markup.encode("utf-8"),
                write_to=str(out_png),
                output_width=size,
                output_height=size,
            )
            if out_png.exists() and out_png.stat().st_size > 0:
                return True
        except Exception:
            out_png.unlink(missing_ok=True)

        # 2. rsvg-convert (sanitized temp file only)
        if shutil.which("rsvg-convert"):
            try:
                res = subprocess.run(
                    ["rsvg-convert", "-w", str(size), "-h", str(size), "-o", str(out_png), str(tmp_svg_path)],
                    capture_output=True, check=False, timeout=timeout,
                )
                if res.returncode == 0 and out_png.exists() and out_png.stat().st_size > 0:
                    return True
            except subprocess.TimeoutExpired:
                pass
            out_png.unlink(missing_ok=True)

        # 3. resvg (sanitized temp file only)
        if shutil.which("resvg"):
            try:
                res = subprocess.run(
                    ["resvg", "-w", str(size), "-h", str(size), str(tmp_svg_path), str(out_png)],
                    capture_output=True, check=False, timeout=timeout,
                )
                if res.returncode == 0 and out_png.exists() and out_png.stat().st_size > 0:
                    return True
            except subprocess.TimeoutExpired:
                pass
            out_png.unlink(missing_ok=True)

        # 4. inkscape (sanitized temp file only)
        if shutil.which("inkscape"):
            try:
                res = subprocess.run(
                    [
                        "inkscape",
                        str(tmp_svg_path),
                        "--export-type=png",
                        f"--export-filename={out_png}",
                        f"--export-width={size}",
                        f"--export-height={size}",
                        "--export-background-opacity=0",
                    ],
                    capture_output=True, check=False, timeout=timeout,
                )
                if res.returncode == 0 and out_png.exists() and out_png.stat().st_size > 0:
                    return True
            except subprocess.TimeoutExpired:
                pass
            out_png.unlink(missing_ok=True)

        # 5. ImageMagick (magick / convert, sanitized temp file only)
        im_bin = shutil.which("magick") or shutil.which("convert")
        if im_bin:
            try:
                res = subprocess.run(
                    [
                        im_bin,
                        "-background", "none",
                        "-density", "300",
                        str(tmp_svg_path),
                        "-resize", f"{size}x{size}",
                        f"PNG32:{out_png}",
                    ],
                    capture_output=True, check=False, timeout=timeout,
                )
                if res.returncode == 0 and out_png.exists() and out_png.stat().st_size > 0:
                    return True
            except subprocess.TimeoutExpired:
                pass
            out_png.unlink(missing_ok=True)

        html_doc = (
            "<!doctype html><html><head><meta charset='utf-8'><style>"
            "html,body{margin:0;padding:0;width:100%;height:100%;"
            "background:transparent;overflow:hidden;}"
            "svg{display:block;width:100%;height:100%;}"
            f"</style></head><body>{sanitized_markup}</body></html>"
        )

        # 6. Playwright headless Chromium (sanitized SVG)
        try:
            from playwright.sync_api import sync_playwright
            timeout_ms = int(timeout * 1000)
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
                try:
                    page = browser.new_page(viewport={"width": size, "height": size})
                    page.set_content(html_doc, wait_until="load", timeout=timeout_ms)
                    page.screenshot(path=str(out_png), omit_background=True, timeout=timeout_ms)
                finally:
                    browser.close()
            if out_png.exists() and out_png.stat().st_size > 0:
                return True
        except Exception:
            out_png.unlink(missing_ok=True)

        # 7. Headless Chromium / Google Chrome CLI (sanitized SVG)
        chrome_bin = (
            shutil.which("google-chrome")
            or shutil.which("chromium")
            or shutil.which("chromium-browser")
        )
        if chrome_bin:
            tmp_html_path: Path | None = None
            try:
                with tempfile.NamedTemporaryFile(
                    mode="w", suffix=".html", encoding="utf-8", delete=False
                ) as tmp_html:
                    tmp_html.write(html_doc)
                    tmp_html_path = Path(tmp_html.name)
                res = subprocess.run(
                    [
                        chrome_bin,
                        "--headless",
                        "--no-sandbox",
                        "--disable-gpu",
                        "--default-background-color=00000000",
                        f"--window-size={size},{size}",
                        f"--screenshot={out_png}",
                        tmp_html_path.as_uri(),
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
    finally:
        if tmp_svg_path is not None:
            tmp_svg_path.unlink(missing_ok=True)


rasterize_svg_to_png = _rasterize_svg_to_png


def _src_stamp(name):
    """Deterministic content-based source identity (SHA-256, cached by stat metadata)."""
    fp = _cached_source_fingerprint(_ensure_src_path(name))
    return f"{fp[0]}_{fp[1][:16]}" if isinstance(fp, tuple) and len(fp) >= 2 else str(fp)


def _plate(out, width=None):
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
    """Headless graded real-photo background plate generator (4K default, or target_size); returns cached Path."""
    src_path = _ensure_src_path(name)
    w, h = _resolve_plate_resolution(target_size)
    norm_name = str(name).strip().replace("\\", "/")
    key = _cache_key(
        f"bg4k_{Path(name).stem}",
        (w, h, norm_name, darken, tint, tuple(scrims)),
        source_path=src_path,
    ) + ".jpg"
    out = _graded_path(key)
    if not _is_valid_cached_file(out):
        if src_path.exists():
            img = _vignette(_grade(_cover(_open(name), w, h), darken, tint))
            for side, s, f in scrims:
                img = _scrim(img, side, s, f)
        else:
            img = make_clean_indigo_backdrop(w, h, vignette_strength=0.32)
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
    return _plate(render_bg_plate(name, darken=darken, tint=tint, scrims=scrims, target_size=target_size))


def gauge_plate(name="baghdad_clean.jpg", target_size=None):
    """Baghdad night bridge, heavily softened behind the gauges."""
    src_path = _ensure_src_path(name)
    w, h = _resolve_plate_resolution(target_size)
    norm_name = str(name).strip().replace("\\", "/")
    key = _cache_key(
        f"gaugeplate7_{Path(name).stem}",
        (w, h, norm_name, "blur26", 1.02, 0.24, 0.95, 1.02),
        source_path=src_path,
    ) + ".jpg"
    out = _graded_path(key)
    if not _is_valid_cached_file(out):
        img = _fast_blur(_cover(_open(name), w, h), 26)
        img = _grade(img, darken=1.02, tint=0.24, sat=0.95, con=1.02)
        img = _scrim(_scrim(_vignette(img, 0.34), "top", 0.55, 0.40), "bottom", 0.49, 0.52)
        _atomic_save(img, out, quality=92)
    return _plate(out)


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
    return _plate(out, width)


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
    return _plate(render_glow_plate(color=color, alpha=alpha), width)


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
        img = _scrim(_scrim(_vignette(img, 0.45), "top", 0.75, 0.4), "bottom", 0.8, 0.45)
        _atomic_save(img, out, quality=92)
    return _plate(out)


def _render_custom_phone_plate(tilt=3, *, top=(24, 46, 94), bottom=(12, 16, 48),
                               rim=(136, 152, 188), dots=True, show_cta=True, photo_path=None):
    """Parameterized beveled/3D-styled smartphone hardware & cutout renderer; returns cached Path."""
    src_photo = Path(photo_path) if photo_path else None
    key = _cache_key(
        "phone_hw3d_v1",
        (tilt, tuple(top), tuple(bottom), tuple(rim), bool(dots), bool(show_cta), str(src_photo or "")),
        source_path=src_photo if (src_photo and src_photo.is_file()) else None,
    ) + ".png"
    out = _graded_path(key)
    if not _is_valid_cached_file(out):
        w, h = 600, 1220
        r_outer = 92
        pad_x, pad_y = 130, 120
        canvas = Image.new("RGBA", (w + pad_x * 2, h + pad_y * 2), (0, 0, 0, 0))

        if src_photo is not None and src_photo.is_file():
            cut = Image.open(src_photo).convert("RGBA")
            alpha_min = cut.getchannel("A").getextrema()[0]
            if alpha_min < 245:
                cut.thumbnail((w, h), Image.Resampling.LANCZOS)
                cw, ch = cut.size
                out_img = _assemble(cut, (cw + 200, ch + 200), (100, 88), 28, 36, 36, tilt=tilt)
                _atomic_save(out_img, out)
                return out

        glow_im = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(glow_im).rounded_rectangle(
            [pad_x - 24, pad_y - 24, pad_x + w + 24, pad_y + h + 24],
            r_outer + 24,
            fill=tuple(rim) + (68,),
        )
        canvas.alpha_composite(glow_im.filter(ImageFilter.GaussianBlur(44)), (0, 0))

        bd = ImageDraw.Draw(canvas, "RGBA")
        btn_col = (146, 156, 182, 245)
        btn_hi = (224, 232, 248, 220)
        for by0, by1 in ((250, 326), (366, 468), (492, 594)):
            bd.rounded_rectangle([pad_x - 8, pad_y + by0, pad_x + 4, pad_y + by1], 4, fill=btn_col)
            bd.line([pad_x - 7, pad_y + by0 + 6, pad_x - 7, pad_y + by1 - 6], fill=btn_hi, width=2)
        bd.rounded_rectangle([pad_x + w - 4, pad_y + 340, pad_x + w + 9, pad_y + 492], 4, fill=btn_col)
        bd.line([pad_x + w + 7, pad_y + 348, pad_x + w + 7, pad_y + 484], fill=btn_hi, width=2)

        xs = (np.arange(w, dtype=np.float32) / float(w))[None, :]
        ys = (np.arange(h, dtype=np.float32) / float(h))[:, None]
        diag = 0.55 * xs + 0.45 * ys
        spec = np.exp(-((diag - 0.16) / 0.14) ** 2) * 0.45
        metal_r = np.clip(64.0 + 78.0 * (1.0 - diag) + 90.0 * spec + 0.18 * rim[0], 24, 246).astype(np.uint8)
        metal_g = np.clip(70.0 + 82.0 * (1.0 - diag) + 92.0 * spec + 0.18 * rim[1], 28, 248).astype(np.uint8)
        metal_b = np.clip(88.0 + 90.0 * (1.0 - diag) + 96.0 * spec + 0.18 * rim[2], 38, 255).astype(np.uint8)
        frame = Image.fromarray(np.stack([metal_r, metal_g, metal_b], axis=-1), mode="RGB").convert("RGBA")
        frame.putalpha(_rounded_mask(w, h, r_outer))

        fd = ImageDraw.Draw(frame, "RGBA")
        fd.rounded_rectangle([2, 2, w - 3, h - 3], r_outer - 2, outline=(245, 248, 255, 130), width=3)
        fd.rounded_rectangle([7, 7, w - 8, h - 8], r_outer - 6, outline=(18, 20, 34, 220), width=4)
        bezel_in = 14
        fd.rounded_rectangle(
            [bezel_in, bezel_in, w - bezel_in, h - bezel_in],
            r_outer - 12,
            fill=(8, 9, 18, 255),
            outline=tuple(rim) + (175,),
            width=2,
        )

        scr_in = 28
        sw, sh = w - scr_in * 2, h - scr_in * 2
        if src_photo is not None and src_photo.is_file():
            screen = _cover(Image.open(src_photo).convert("RGB"), sw, sh)
        else:
            t = np.arange(sh, dtype=np.float32)[:, None] / float(sh)
            grad_col = np.stack([
                np.clip(top[0] + (bottom[0] - top[0]) * t, 0, 255).astype(np.uint8),
                np.clip(top[1] + (bottom[1] - top[1]) * t, 0, 255).astype(np.uint8),
                np.clip(top[2] + (bottom[2] - top[2]) * t, 0, 255).astype(np.uint8),
            ], axis=-1)
            screen = Image.fromarray(grad_col, mode="RGB").resize((sw, sh), Image.Resampling.NEAREST)
            pool = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
            ImageDraw.Draw(pool).ellipse([-120, -220, sw + 120, int(sh * 0.48)], fill=tuple(rim) + (54,))
            screen = Image.alpha_composite(
                screen.convert("RGBA"), pool.filter(ImageFilter.GaussianBlur(64))
            ).convert("RGB")

        sd = ImageDraw.Draw(screen, "RGBA")
        if dots:
            tile_cols = [
                (230, 174, 52), (45, 212, 191), (226, 98, 128),
                (86, 180, 233), (167, 139, 250), (74, 222, 128),
            ]
            for row in range(4):
                for col in range(3):
                    tx, ty = 46 + col * 158, 168 + row * 158
                    tc = tile_cols[(row * 3 + col) % len(tile_cols)]
                    sd.rounded_rectangle(
                        [tx, ty, tx + 114, ty + 114], 30,
                        fill=tc + (225,), outline=(255, 255, 255, 85), width=2,
                    )
                    sd.ellipse([tx + 34, ty + 34, tx + 80, ty + 80], fill=(255, 255, 255, 210))
        if show_cta:
            sd.rounded_rectangle([48, sh - 240, sw - 48, sh - 138], 50,
                                 fill=(240, 180, 41, 250), outline=(255, 245, 214, 180), width=3)
            sd.ellipse([sw // 2 - 30, sh - 219, sw // 2 + 30, sh - 159], fill=(18, 0, 43, 240))
        sd.rounded_rectangle([sw // 2 - 106, sh - 54, sw // 2 + 106, sh - 40], 7, fill=(235, 238, 250, 215))

        sheen = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        ImageDraw.Draw(sheen).polygon(
            [(0, 0), (int(sw * 0.62), 0), (int(sw * 0.16), int(sh * 0.72)), (0, int(sh * 0.52))],
            fill=(255, 255, 255, 28),
        )
        screen = Image.alpha_composite(screen.convert("RGBA"), sheen.filter(ImageFilter.GaussianBlur(10)))
        smask = _rounded_mask(sw, sh, r_outer - 22)
        screen.putalpha(smask)
        frame.alpha_composite(screen, (scr_in, scr_in))

        fd.rounded_rectangle(
            [scr_in, scr_in, w - scr_in, h - scr_in],
            r_outer - 22,
            outline=(255, 255, 255, 42),
            width=2,
        )

        di_w, di_h = 166, 44
        di_x0, di_y0 = w // 2 - di_w // 2, scr_in + 22
        fd.rounded_rectangle(
            [di_x0, di_y0, di_x0 + di_w, di_y0 + di_h], 22,
            fill=(5, 6, 12, 255), outline=(42, 46, 66, 200), width=2,
        )
        lx, ly = di_x0 + di_w - 30, di_y0 + di_h // 2
        fd.ellipse([lx - 13, ly - 13, lx + 13, ly + 13], fill=(16, 24, 48, 255), outline=(58, 76, 118, 220), width=2)
        fd.ellipse([lx - 6, ly - 6, lx + 6, ly + 6], fill=(38, 78, 148, 240))
        fd.ellipse([lx - 4, ly - 5, lx - 1, ly - 2], fill=(210, 236, 255, 240))

        body_with_shadow = _assemble(frame, (w + pad_x * 2, h + pad_y * 2), (pad_x, pad_y), 28, r_outer, 40)
        canvas.alpha_composite(body_with_shadow, (0, 0))
        if tilt:
            canvas = canvas.rotate(tilt, resample=Image.Resampling.BICUBIC, expand=True)
        _atomic_save(canvas, out)
    return out


def render_phone_plate(tilt=3, *, top=None, bottom=None, rim=None,
                       dots=True, show_cta=True, photo_path=None):
    """Headless studio-grade hardware smartphone render; returns cached RGBA PNG Path."""
    if photo_path is not None or top is not None or bottom is not None or rim is not None or not dots or not show_cta:
        return _render_custom_phone_plate(
            tilt=tilt,
            top=(24, 46, 94) if top is None else top,
            bottom=(12, 16, 48) if bottom is None else bottom,
            rim=(136, 152, 188) if rim is None else rim,
            dots=dots,
            show_cta=show_cta,
            photo_path=photo_path,
        )

    key = _cache_key("phone_hw_v2", (tilt, 640, 1280)) + ".png"
    out = _graded_path(key)
    if not _is_valid_cached_file(out):
        cw, ch = 640, 1280
        btn_pad = 14
        bw, bh = cw + btn_pad * 2, ch
        ox = btn_pad
        outer_r = 96

        body = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))

        bd = ImageDraw.Draw(body)
        for y0, y1 in ((220, 276), (326, 424), (452, 550)):
            bd.rounded_rectangle([2, y0, ox + 6, y1], 5, fill=(138, 144, 168, 255))
            bd.line([(5, y0 + 6), (5, y1 - 6)], fill=(214, 218, 236, 235), width=2)
        bd.rounded_rectangle([ox + cw - 6, 356, bw - 2, 496], 5, fill=(122, 128, 152, 255))
        bd.line([(bw - 5, 364), (bw - 5, 488)], fill=(196, 202, 222, 225), width=2)

        yy = (np.arange(ch, dtype=np.float32) / float(ch))[:, None]
        xx = (np.arange(cw, dtype=np.float32) / float(cw))[None, :]
        diag = 0.62 * xx + 0.38 * yy
        spec1 = np.exp(-((diag - 0.18) / 0.14) ** 2)
        spec2 = np.exp(-((diag - 0.84) / 0.12) ** 2) * 0.55
        metal_r = np.clip(72.0 + 118.0 * spec1 + 78.0 * spec2 - 18.0 * yy, 36, 240).astype(np.uint8)
        metal_g = np.clip(74.0 + 120.0 * spec1 + 76.0 * spec2 - 16.0 * yy, 38, 242).astype(np.uint8)
        metal_b = np.clip(92.0 + 126.0 * spec1 + 88.0 * spec2 - 12.0 * yy, 48, 252).astype(np.uint8)
        metal_a = np.full((ch, cw), 255, dtype=np.uint8)
        chassis = Image.fromarray(
            np.stack([metal_r, metal_g, metal_b, metal_a], axis=-1), mode="RGBA"
        )
        chassis.putalpha(_rounded_mask(cw, ch, outer_r))
        body.alpha_composite(chassis, (ox, 0))

        bezel_in = 12
        bez_w, bez_h = cw - bezel_in * 2, ch - bezel_in * 2
        bezel = Image.new("RGBA", (bez_w, bez_h), (8, 8, 16, 255))
        bezel.putalpha(_rounded_mask(bez_w, bez_h, outer_r - 10))
        body.alpha_composite(bezel, (ox + bezel_in, bezel_in))

        bd = ImageDraw.Draw(body)
        bd.rounded_rectangle(
            [ox + 2, 2, ox + cw - 2, ch - 2], outer_r - 2,
            outline=(210, 214, 236, 130), width=3,
        )
        bd.rounded_rectangle(
            [ox + bezel_in, bezel_in, ox + cw - bezel_in, ch - bezel_in], outer_r - 10,
            outline=(102, 108, 138, 150), width=2,
        )

        scr_pad = 26
        sw, sh = cw - scr_pad * 2, ch - scr_pad * 2
        scr_r = outer_r - 22
        ty = (np.arange(sh, dtype=np.float32) / float(sh))[:, None]
        tx = (np.arange(sw, dtype=np.float32) / float(sw))[None, :]
        glow_d = np.hypot((tx - 0.52) * 1.15, (ty - 0.22) * 1.45)
        amb = np.exp(-(glow_d / 0.58) ** 2) * 28.0
        sr = np.clip(18.0 + 12.0 * (1.0 - ty) + amb * 0.9, 0, 255).astype(np.uint8)
        sg = np.clip(6.0 + 18.0 * ty + amb * 0.55, 0, 255).astype(np.uint8)
        sb = np.clip(44.0 + 30.0 * (1.0 - ty * 0.4) + amb * 1.35, 0, 255).astype(np.uint8)
        sa = np.full((sh, sw), 255, dtype=np.uint8)
        screen = Image.fromarray(np.stack([sr, sg, sb, sa], axis=-1), mode="RGBA")
        sd = ImageDraw.Draw(screen, "RGBA")

        font_status = _load_kufi_pil_font(22, weight="Bold")
        font_title = _load_kufi_pil_font(34, weight="Bold")
        font_sub = _load_kufi_pil_font(21, weight="Medium")
        font_tile = _load_kufi_pil_font(23, weight="Bold")
        font_cta = _load_kufi_pil_font(28, weight="Bold")

        sd.text((sw - 96, 42), "9", font=font_status, fill=(246, 242, 255, 240), anchor="rm")
        sd.ellipse([sw - 90, 35, sw - 86, 39], fill=(246, 242, 255, 240))
        sd.ellipse([sw - 90, 44, sw - 86, 48], fill=(246, 242, 255, 240))
        sd.text((sw - 42, 42), "41", font=font_status, fill=(246, 242, 255, 240), anchor="rm")

        bx0, by0 = 36, 32
        sd.rounded_rectangle([bx0, by0, bx0 + 38, by0 + 20], 5, outline=(232, 228, 248, 225), width=2)
        sd.rounded_rectangle([bx0 + 4, by0 + 4, bx0 + 30, by0 + 16], 3, fill=(45, 212, 191, 245))
        sd.rectangle([bx0 + 40, by0 + 6, bx0 + 43, by0 + 14], fill=(232, 228, 248, 220))
        for idx, bh_bar in enumerate((6, 10, 14, 18)):
            sx_bar = bx0 + 54 + idx * 7
            sd.rounded_rectangle(
                [sx_bar, by0 + 19 - bh_bar, sx_bar + 4, by0 + 19],
                1, fill=(232, 228, 248, 230),
            )

        sd.rounded_rectangle(
            [32, 118, sw - 32, 276], 30,
            fill=(36, 16, 71, 228), outline=(158, 140, 192, 185), width=2,
        )
        sd.rounded_rectangle([72, 120, sw - 72, 125], 2, fill=(240, 180, 41, 240))
        sd.text(
            (sw // 2, 178), "بوابة العراق الرقمية",
            font=font_title, fill=(255, 247, 230, 255), anchor="mm",
            direction="rtl", language="ar",
        )
        sd.text(
            (sw // 2, 230), "الخدمات الحكومية الموحدة",
            font=font_sub, fill=(207, 198, 230, 245), anchor="mm",
            direction="rtl", language="ar",
        )

        tiles = [
            ("الهوية الرقمية", (45, 212, 191), "shield"),
            ("الدفع الإلكتروني", (240, 180, 41), "card"),
            ("المعاملات", (86, 180, 233), "doc"),
            ("السحابة الوطنية", (167, 139, 250), "cloud"),
        ]
        tw, th = 250, 246
        gap_x, gap_y = 24, 24
        grid_x0 = (sw - (2 * tw + gap_x)) // 2
        grid_y0 = 312
        for idx, (label_ar, acc_rgb, kind) in enumerate(tiles):
            row, col = divmod(idx, 2)
            tx0 = grid_x0 + (1 - col) * (tw + gap_x)
            ty0 = grid_y0 + row * (th + gap_y)
            sd.rounded_rectangle(
                [tx0, ty0, tx0 + tw, ty0 + th], 32,
                fill=(28, 12, 58, 232), outline=acc_rgb + (180,), width=2,
            )
            icx, icy = tx0 + tw // 2, ty0 + 92
            sd.rounded_rectangle(
                [icx - 44, icy - 44, icx + 44, icy + 44], 24,
                fill=(16, 6, 38, 235), outline=acc_rgb + (215,), width=2,
            )
            if kind == "shield":
                pts = [
                    (icx, icy - 26), (icx + 22, icy - 16),
                    (icx + 19, icy + 8), (icx, icy + 26),
                    (icx - 19, icy + 8), (icx - 22, icy - 16),
                ]
                sd.polygon(pts, fill=acc_rgb + (235,))
                sd.line([(icx - 9, icy + 1), (icx - 2, icy + 9), (icx + 12, icy - 8)],
                        fill=(18, 0, 43, 255), width=4)
            elif kind == "card":
                sd.rounded_rectangle([icx - 26, icy - 17, icx + 26, icy + 17], 6, fill=acc_rgb + (235,))
                sd.rectangle([icx - 26, icy - 7, icx + 26, icy + 1], fill=(18, 0, 43, 245))
                sd.rounded_rectangle([icx - 18, icy + 6, icx - 4, icy + 12], 2, fill=(18, 0, 43, 230))
            elif kind == "doc":
                sd.rounded_rectangle([icx - 20, icy - 24, icx + 20, icy + 24], 5, fill=acc_rgb + (235,))
                for ly in (-10, 0, 10):
                    sd.line([(icx - 11, icy + ly), (icx + 11, icy + ly)],
                            fill=(18, 0, 43, 245), width=3)
            else:
                sd.rounded_rectangle([icx - 26, icy - 4, icx + 26, icy + 16], 10, fill=acc_rgb + (235,))
                sd.ellipse([icx - 18, icy - 20, icx + 10, icy + 8], fill=acc_rgb + (235,))
                sd.ellipse([icx - 2, icy - 14, icx + 22, icy + 10], fill=acc_rgb + (235,))

            sd.text(
                (tx0 + tw // 2, ty0 + 188), label_ar,
                font=font_tile, fill=(255, 247, 230, 255), anchor="mm",
                direction="rtl", language="ar",
            )

        cta_y0, cta_y1 = sh - 238, sh - 134
        sd.rounded_rectangle(
            [44, cta_y0, sw - 44, cta_y1], 52,
            fill=(240, 180, 41, 255), outline=(255, 232, 168, 255), width=2,
        )
        sd.text(
            (sw // 2, (cta_y0 + cta_y1) // 2), "إتمام المعاملة",
            font=font_cta, fill=(18, 0, 43, 255), anchor="mm",
            direction="rtl", language="ar",
        )

        sd.rounded_rectangle(
            [sw // 2 - 108, sh - 46, sw // 2 + 108, sh - 34], 6,
            fill=(216, 212, 236, 210),
        )

        sheen_band = np.exp(-(((tx * 0.85 + ty * 0.55) - 0.36) / 0.19) ** 2)
        sheen_top = np.clip(1.0 - ty * 1.15, 0.0, 1.0)
        sheen_alpha = np.clip((sheen_band * 26.0 + sheen_top * 14.0), 0, 38).astype(np.uint8)
        glass = np.zeros((sh, sw, 4), dtype=np.uint8)
        glass[:, :, 0] = 240
        glass[:, :, 1] = 244
        glass[:, :, 2] = 255
        glass[:, :, 3] = sheen_alpha
        screen = Image.alpha_composite(screen, Image.fromarray(glass, mode="RGBA"))

        sd2 = ImageDraw.Draw(screen, "RGBA")
        di_w, di_h = 186, 46
        di_x0, di_y0 = sw // 2 - di_w // 2, 18
        sd2.rounded_rectangle(
            [di_x0, di_y0, di_x0 + di_w, di_y0 + di_h], di_h // 2,
            fill=(6, 6, 12, 255), outline=(42, 44, 62, 190), width=2,
        )
        cam_cx, cam_cy = di_x0 + di_w - 30, di_y0 + di_h // 2
        sd2.ellipse([cam_cx - 12, cam_cy - 12, cam_cx + 12, cam_cy + 12],
                    fill=(18, 22, 42, 255), outline=(56, 66, 108, 230), width=2)
        sd2.ellipse([cam_cx - 6, cam_cy - 6, cam_cx + 6, cam_cy + 6], fill=(32, 54, 118, 255))
        sd2.ellipse([cam_cx - 4, cam_cy - 5, cam_cx - 1, cam_cy - 2], fill=(186, 220, 255, 235))

        screen.putalpha(_rounded_mask(sw, sh, scr_r))
        body.alpha_composite(screen, (ox + scr_pad, scr_pad))

        bd2 = ImageDraw.Draw(body, "RGBA")
        bd2.rounded_rectangle(
            [ox + cw // 2 - 46, 14, ox + cw // 2 + 46, 21], 3,
            fill=(26, 28, 40, 255), outline=(72, 76, 98, 175), width=1,
        )

        out_img = _assemble(body, (bw + 240, bh + 240), (120, 108), 34, outer_r, 38, alpha=165, tilt=tilt)
        _atomic_save(out_img, out)
    return out


def phone(width=3.1, tilt=3):
    """Smartphone object: realistic beveled 3D hardware, glowing app grid, soft shadow."""
    return _plate(render_phone_plate(tilt=tilt), width)


def render_document_real_plate(tilt=-1.6):
    """Headless vectorized photographic decree generator; returns cached file Path."""
    key = _cache_key("document_real_v6", (1500, 1020, tilt)) + ".png"
    out = _graded_path(key)
    if not _is_valid_cached_file(out):
        random.seed(590)
        w, h = 1500, 1020
        xs = (np.arange(w, dtype=np.float32) / float(w))[None, :]
        ys = (np.arange(h, dtype=np.float32) / float(h))[:, None]
        t = xs * 0.45 + ys * 0.55
        paper_arr = np.stack([
            np.clip(244.0 - 26.0 * t, 0, 255).astype(np.uint8),
            np.clip(233.0 - 30.0 * t, 0, 255).astype(np.uint8),
            np.clip(205.0 - 38.0 * t, 0, 255).astype(np.uint8),
        ], axis=-1)
        paper = Image.fromarray(paper_arr, mode="RGB")
        noise = Image.effect_noise((w, h), 22).convert("L")
        paper = Image.composite(
            ImageEnhance.Brightness(paper).enhance(1.05),
            ImageEnhance.Brightness(paper).enhance(0.93),
            noise.point(lambda v: 255 if v > 128 else 0).filter(ImageFilter.GaussianBlur(1)))
        d = ImageDraw.Draw(paper, "RGBA")
        for _ in range(2600):
            x, y = random.randrange(w), random.randrange(h)
            ln, ang = random.randrange(6, 26), random.uniform(0, 6.28)
            tone = random.choice([(190, 170, 130, 46), (255, 250, 235, 52),
                                  (160, 140, 105, 36)])
            d.line([x, y, x + ln * math.cos(ang), y + ln * math.sin(ang)], fill=tone, width=1)
        for _ in range(9):
            x, y, r = random.randrange(w), random.randrange(h), random.randrange(60, 220)
            stain = Image.new("RGBA", (r * 2, r * 2), (0, 0, 0, 0))
            ImageDraw.Draw(stain).ellipse([0, 0, r * 2, r * 2], fill=(168, 132, 80, 26))
            paper.paste(Image.alpha_composite(
                paper.crop((x - r, y - r, x + r, y + r)).convert("RGBA"),
                stain.filter(ImageFilter.GaussianBlur(r // 2))).convert("RGB"), (x - r, y - r))
            d = ImageDraw.Draw(paper, "RGBA")
        light = Image.new("L", (w, h), 0)
        ld = ImageDraw.Draw(light)
        for i in range(40):
            ld.ellipse([w * 0.35 - i * 30, -h * 0.75 - i * 22,
                        w * 1.35 + i * 30, h * 0.65 + i * 22], fill=max(0, 90 - i * 3))
        paper = Image.composite(ImageEnhance.Brightness(paper).enhance(1.10), paper,
                                _fast_blur(light, 90, scale_threshold=1000))
        d = ImageDraw.Draw(paper, "RGBA")
        d.rectangle([46, 46, w - 46, h - 46], outline=(122, 94, 52, 200), width=3)
        d.rectangle([60, 60, w - 60, h - 60], outline=(122, 94, 52, 110), width=1)
        d.line([110, 196, w - 110, 196], fill=(146, 40, 40, 220), width=5)
        d.line([110, 210, w - 110, 210], fill=(150, 118, 66, 190), width=2)
        for r in (300, 252, 204):
            d.ellipse([w / 2 - r, h / 2 - r + 60, w / 2 + r, h / 2 + r + 60],
                      outline=(150, 122, 74, 34), width=10)
        cx, cy, r = 300, 800, 128
        seal = Image.new("RGBA", (r * 2 + 40, r * 2 + 40), (0, 0, 0, 0))
        sd = ImageDraw.Draw(seal)
        for rr, col in ((r, (216, 196, 156, 255)), (r - 14, (232, 216, 178, 255)),
                        (r - 34, (220, 200, 160, 255)), (r - 44, (238, 224, 190, 255))):
            sd.ellipse([20 + r - rr, 20 + r - rr, 20 + r + rr, 20 + r + rr], fill=col)
        for i in range(36):
            a = i / 36 * 6.283
            x, yy = 20 + r + (r - 24) * math.cos(a), 20 + r + (r - 24) * math.sin(a)
            sd.ellipse([x - 5, yy - 5, x + 5, yy + 5], fill=(176, 152, 108, 255))
        pts = [(20 + r + (58 if i % 2 == 0 else 26) * math.cos(i / 16 * 6.283 - 1.57),
                20 + r + (58 if i % 2 == 0 else 26) * math.sin(i / 16 * 6.283 - 1.57))
               for i in range(16)]
        sd.polygon(pts, fill=(188, 164, 118, 255))
        sd.ellipse([20 + r - 17, 20 + r - 17, 20 + r + 17, 20 + r + 17],
                   fill=(244, 232, 202, 255))
        seal = seal.filter(ImageFilter.GaussianBlur(0.7))
        paper.paste(seal, (cx - r - 20, cy - r - 20), seal)
        d = ImageDraw.Draw(paper, "RGBA")
        sig = [(470 + t * 330, 838 - 62 * math.sin(t * 9.5) * (1 - t * 0.45)
                - 30 * math.sin(t * 23)) for t in (i / 119 for i in range(120))]
        d.line(sig, fill=(30, 36, 92, 235), width=7, joint="curve")
        d.line([(490, 884), (790, 862)], fill=(30, 36, 92, 200), width=5)
        stamp = Image.new("RGBA", (640, 300), (0, 0, 0, 0))
        std, ink = ImageDraw.Draw(stamp), (178, 38, 44, 225)
        std.rounded_rectangle([14, 14, 626, 286], 26, outline=ink, width=13)
        std.rounded_rectangle([40, 40, 600, 260], 18, outline=ink, width=4)
        font = _load_kufi_pil_font(150, weight="Black")
        std.text((320, 152), "مؤقت", font=font, fill=ink, anchor="mm",
                 direction="rtl", language="ar")
        holes = Image.effect_noise(stamp.size, 90).point(lambda v: 0 if v > 168 else 255)
        stamp.putalpha(Image.composite(stamp.split()[3],
                                       Image.new("L", stamp.size, 0), holes))
        stamp = stamp.rotate(9, resample=Image.Resampling.BICUBIC, expand=True)
        paper.paste(stamp, (int(w * 0.47), int(h * 0.60)), stamp)
        d = ImageDraw.Draw(paper, "RGBA")
        fold = 190
        d.polygon([(0, h), (fold, h), (0, h - fold)], fill=(206, 188, 152, 255))
        d.polygon([(0, h), (fold, h), (fold * 0.42, h - fold * 0.42)],
                  fill=(226, 212, 178, 255))
        d.line([(fold, h), (0, h - fold)], fill=(140, 118, 80, 160), width=3)
        body = paper.convert("RGBA")
        body.putalpha(_rounded_mask(w, h, 14))
        out_img = _assemble(body, (w + 260, h + 360), (130, 118), 24, 14, 85,
                            alpha=118, tilt=tilt)
        _atomic_save(out_img, out)
    return out


def document_real(width=8.6, tilt=-1.6):
    """Photographic decree with fibrous aged paper, embossed seal & مؤقت stamp."""
    return _plate(render_document_real_plate(tilt=tilt), width)


def delivery_driver_plate(target_size=None):
    """S03: clean Iraqi commercial street backdrop (zero U-Haul branding), warm key light."""
    src_path = _ensure_src_path("ch02_04/delivery_boxes.jpg")
    w, h = _resolve_plate_resolution(target_size)
    key = _cache_key(
        "delivery_driver_v4_iraq_4k",
        (w, h, "iraq-street-clean", "warm-key"),
        source_path=src_path,
    ) + ".jpg"
    out = _graded_path(key)
    if not _is_valid_cached_file(out):
        src = _open("ch02_04/delivery_boxes.jpg")
        img = ImageOps.fit(src, (w, h), Image.Resampling.LANCZOS, centering=(0.55, 0.52))
        img = img.filter(ImageFilter.UnsharpMask(radius=2.5, percent=120, threshold=2))
        img = ImageEnhance.Brightness(ImageEnhance.Contrast(
            ImageEnhance.Color(img).enhance(1.16)).enhance(1.12)).enhance(0.76)
        img = Image.blend(img, Image.new("RGB", (w, h), INDIGO), 0.28)
        img = composite_radial_glow(
            img,
            (w * 0.42, h * 0.05, w * 1.08, h * 1.02),
            (255, 168, 72),
            alpha=62,
            blur_radius=120,
        )
        img = _scrim(_scrim(_scrim(_vignette(img, 0.44), "left", 0.90, 0.56),
                            "top", 0.58, 0.34), "bottom", 0.64, 0.34)
        _atomic_save(img, out, quality=93)
    return _plate(out)


GAUGE_SWEEP, GAUGE_START = 240.0, -30.0


def gauge_angle(value):
    return GAUGE_START + GAUGE_SWEEP * value / 100.0


def _arc(center, radius, start_deg, sweep_deg, color, width, opacity=1.0, num_components=9):
    m = _manim()
    arc = m.Arc(radius=radius, start_angle=math.radians(start_deg),
                angle=math.radians(sweep_deg), color=color,
                stroke_width=width, stroke_opacity=opacity,
                num_components=num_components)
    arc.move_arc_center_to([center[0], center[1], 0])
    return arc


def _needle_vertices(center, radius, value):
    cx, cy = center
    a = math.radians(gauge_angle(value))
    ux, uy, px, py = math.cos(a), math.sin(a), -math.sin(a), math.cos(a)
    base, tail = radius * 0.052, radius * 0.20
    return [
        [cx + radius * 0.84 * ux, cy + radius * 0.84 * uy, 0],
        [cx + base * px, cy + base * py, 0],
        [cx - tail * ux + base * 0.72 * px, cy - tail * uy + base * 0.72 * py, 0],
        [cx - tail * ux - base * 0.72 * px, cy - tail * uy - base * 0.72 * py, 0],
        [cx - base * px, cy - base * py, 0],
    ]


def gauge_static(center, radius, accent, deep, light, cream=C.CREAM):
    """Dial face + WCAG 2.2 SC 1.4.11 track arc (>= 3.0:1 on BG & dial face) + ticks."""
    m = _manim()
    cx, cy = center
    face_bg = C.SURFACE_DEEP
    track_col = ensure_contrast(C.TRACK, face_bg, large=True, fallbacks=(C.TRACK, C.BORDER, C.SLATE_LIGHT, C.CREAM))
    track_col = ensure_contrast(track_col, C.BG, large=True, fallbacks=(C.BORDER, C.SLATE_LIGHT, C.CREAM))
    minor_col = ensure_contrast(C.SLATE_LIGHT, face_bg, large=True, fallbacks=(C.SLATE_LIGHT, C.BORDER, C.CREAM))
    face = m.Sector(radius=radius * 0.905, start_angle=math.radians(GAUGE_START),
                    angle=math.radians(GAUGE_SWEEP), arc_center=[cx, cy, 0],
                    fill_color=face_bg, fill_opacity=0.66, stroke_color=accent,
                    stroke_width=max(2.0, radius * 1.5), stroke_opacity=0.20)
    parts = [face,
             _arc(center, radius * 0.74, GAUGE_START, GAUGE_SWEEP, accent,
                  max(2.0, radius * 1.4), 0.16),
             _arc(center, radius, GAUGE_START, GAUGE_SWEEP, track_col,
                  max(10, radius * 15), 0.95)]
    for v in range(0, 101, 10):
        a, major = math.radians(gauge_angle(v)), v % 50 == 0
        r1, r2 = radius * 1.115, radius * (1.235 if major else 1.19)
        parts.append(m.Line([cx + r1 * math.cos(a), cy + r1 * math.sin(a), 0],
                            [cx + r2 * math.cos(a), cy + r2 * math.sin(a), 0],
                            color=cream if major else minor_col,
                            stroke_width=max(3.5, radius * (4.6 if major else 3.1)),
                            stroke_opacity=1.0 if major else 0.92))
    return m.VGroup(*parts)


def _gauge_parts(center, radius, value, accent, light):
    m = _manim()
    cx, cy = center
    needle = m.Polygon(
        *_needle_vertices(center, radius, value),
        fill_color=accent, fill_opacity=1, stroke_width=0,
    )
    hub = m.Circle(radius=radius * 0.155, fill_color=C.SURFACE_DEEP, fill_opacity=1,
                   stroke_color=accent, stroke_width=max(3, radius * 3.4))
    hub.move_to([cx, cy, 0])
    dot = m.Dot([cx, cy, 0], radius=radius * 0.052, color=light)
    return needle, hub, dot


def gauge_dynamic(center, radius, value, accent, deep, light):
    """Lightweight single-arc gradient gauge + tapered needle + hub."""
    m = _manim()
    clamped = max(0.0, min(100.0, float(value)))
    sweep = GAUGE_SWEEP * clamped / 100.0
    parts = []
    if sweep > 0.01:
        lit_arc = _arc(center, radius, GAUGE_START, sweep, accent,
                       max(11, radius * 16.5), num_components=12)
        lit_arc.set_color_by_gradient(deep, accent, light)
        parts.append(lit_arc)
    needle, hub, dot = _gauge_parts(center, radius, clamped, accent, light)
    return m.VGroup(*parts, needle, hub, dot)


def make_gauge_dynamic(center, radius, tracker, accent, deep, light):
    """Attach a lightweight in-place updater to a single-arc gradient gauge driven by `tracker`."""
    m = _manim()
    stroke_w = max(11, radius * 16.5)
    lit_arc = _arc(center, radius, GAUGE_START, 0.02, accent, stroke_w, num_components=12)
    lit_arc.set_color_by_gradient(deep, accent, light)
    needle, hub, dot = _gauge_parts(center, radius, float(tracker.get_value()), accent, light)
    grp = m.VGroup(lit_arc, needle, hub, dot)
    state = {"last_val": None}

    def _update(_mob):
        val = max(0.0, min(100.0, float(tracker.get_value())))
        if state["last_val"] is not None and abs(val - state["last_val"]) < 1e-4:
            return
        state["last_val"] = val
        sweep = GAUGE_SWEEP * val / 100.0
        if sweep > 0.01:
            updated_arc = _arc(center, radius, GAUGE_START, sweep, accent, stroke_w, num_components=12)
            updated_arc.set_color_by_gradient(deep, accent, light)
            lit_arc.become(updated_arc)
            lit_arc.set_stroke(opacity=1.0)
        else:
            lit_arc.set_stroke(opacity=0.0)
        verts = _needle_vertices(center, radius, val)
        needle.set_points_as_corners([*verts, verts[0]])

    _update(grp)
    grp.add_updater(_update)
    return grp


def gauge_face_disc(rel, diam, rim_hex):
    """Real city photograph disc filling a gauge centre with darkened sky scrim behind the yellow needle."""
    src_path = _ensure_src_path(rel)
    key = _cache_key("gdisc2_skyscrim", (rel, rim_hex, 900), source_path=src_path) + ".png"
    out = _graded_path(key)
    if not _is_valid_cached_file(out):
        rim = hex_to_rgb(rim_hex)
        s = 900
        img = ImageOps.fit(_open(rel), (s, s), Image.Resampling.LANCZOS, centering=(0.5, 0.42))
        img = ImageEnhance.Brightness(ImageEnhance.Contrast(
            ImageEnhance.Color(img).enhance(1.10)).enhance(1.12)).enhance(0.62)
        img = Image.blend(img, Image.new("RGB", (s, s), INDIGO), 0.38)
        # Strong upper-sky dark indigo scrim so the yellow needle pops with high contrast
        img = _scrim(_vignette(img, 0.36), "top", 0.82, 0.72)
        canvas = Image.new("RGBA", (s + 200, s + 200), (0, 0, 0, 0))
        mask = Image.new("L", (s, s), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, s, s], fill=255)
        photo = img.convert("RGBA")
        photo.putalpha(mask.filter(ImageFilter.GaussianBlur(2)))
        canvas.alpha_composite(photo, (100, 100))
        ImageDraw.Draw(canvas, "RGBA").ellipse(
            [100, 100, 100 + s, 100 + s], outline=rim + (245,), width=12)
        sheen = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(sheen).ellipse([100 + s * 0.18, 100 + s * 0.08,
                                       100 + s * 0.64, 100 + s * 0.36],
                                      fill=(255, 255, 255, 12))
        out_img = Image.alpha_composite(canvas, sheen.filter(ImageFilter.GaussianBlur(26)))
        _atomic_save(out_img, out)
    return _plate(out, diam)


__all__ = [
    "DEFAULT_SVG_RASTER_TIMEOUT",
    "GAUGE_START",
    "GAUGE_SWEEP",
    "GRADED",
    "INDIGO",
    "PEOPLE_DIR",
    "PORTRAIT_REGISTRY",
    "REAL",
    "_arc",
    "_cached_source_fingerprint",
    "_cover",
    "_ensure_src_path",
    "_gauge_parts",
    "_graded_path",
    "_load_kufi_pil_font",
    "_manim",
    "_needle_vertices",
    "_open",
    "_plate",
    "_rasterize_svg_to_png",
    "_render_custom_phone_plate",
    "_resolve_kufi_font_path",
    "_src_stamp",
    "asset_hash_cache_info",
    "bg",
    "card",
    "clear_asset_hash_cache",
    "delivery_driver_plate",
    "document_real",
    "enforce_uniform_portrait_dimensions",
    "framed_portrait",
    "framed_portrait_pair",
    "gauge_angle",
    "gauge_dynamic",
    "gauge_face_disc",
    "gauge_plate",
    "gauge_static",
    "get_asset_content_hash",
    "glow",
    "make_gauge_dynamic",
    "phone",
    "rasterize_svg_to_png",
    "render_bg_plate",
    "render_document_real_plate",
    "render_framed_portrait_plate",
    "render_glow_plate",
    "render_phone_plate",
    "resolve_portrait_path",
    "split",
]
