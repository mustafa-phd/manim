"""Brand logo, safe-bounds clamping, RTL layout helpers, and shot transitions.

Owns the persistent top-left logo rasterizer (`assets/brand/logo_nobg.svg`),
direct image-to-image crossfade transitions (never through black), and
SMPTE title-safe bounds clamping.
"""
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from manim import (DOWN, LEFT, RIGHT, UP, Arrow, FadeIn, ImageMobject,
                   SVGMobject, ThreeDScene, VGroup)
from PIL import Image

from components.arabic import pop_in, write_rtl
from components.cues import _load_cue_times as _canonical_load_cue_times
from components.tokens import C, EASE, HEADLINE_MAX_WIDTH, MIN_FONT_SIZE, SMPTE_SAFE_RATIO

REPO_ROOT = Path(__file__).resolve().parent.parent
LOGO_SVG = REPO_ROOT / "assets" / "brand" / "logo_nobg.svg"
LOGO_BUNDLED_PNG = REPO_ROOT / "assets" / "brand" / "logo_nobg.png"
LOGO_CACHE_DIR = REPO_ROOT / "assets" / "real" / "graded"
LOGO = LOGO_CACHE_DIR / "logo_nobg_trimmed.png"

# 80% SMPTE safe bounds on standard 16:9 frame (14.2222 x 8.0 -> ±5.69, ±3.20)
_FRAME_HALF_W = (16.0 * 8.0 / 9.0) / 2.0
_FRAME_HALF_H = 8.0 / 2.0
SAFE_X = round(_FRAME_HALF_W * SMPTE_SAFE_RATIO, 2)
SAFE_Y = round(_FRAME_HALF_H * SMPTE_SAFE_RATIO, 2)

_LOGO_RENDER_SIZE = 1440
_MTIME_TOLERANCE_SEC = 2.0
DEFAULT_SUBPROCESS_TIMEOUT = 30
DEFAULT_SVG_RASTER_TIMEOUT = 60

_SVG_DANGEROUS_TAGS = frozenset({"script", "foreignobject", "iframe", "object", "embed"})
_SVG_DANGEROUS_BLOCKS_RE = re.compile(
    r"<\s*(?:[a-zA-Z0-9_-]+:)?(?:script|foreignObject|iframe|object|embed)\b[^>]*>.*?"
    r"<\s*/\s*(?:[a-zA-Z0-9_-]+:)?(?:script|foreignObject|iframe|object|embed)\s*>",
    flags=re.IGNORECASE | re.DOTALL,
)
_SVG_DANGEROUS_SELF_CLOSING_RE = re.compile(
    r"<\s*(?:[a-zA-Z0-9_-]+:)?(?:script|foreignObject|iframe|object|embed)\b[^>]*/>",
    flags=re.IGNORECASE | re.DOTALL,
)
_SVG_EVENT_HANDLER_ATTR_RE = re.compile(
    r"""\s+on[a-zA-Z0-9_-]+\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)""",
    flags=re.IGNORECASE,
)
_SVG_HREF_ATTR_RE = re.compile(
    r"""\s+(?:[a-zA-Z0-9_-]+:)?href\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""",
    flags=re.IGNORECASE,
)
_SVG_JS_URI_RE = re.compile(r"""javascript\s*:""", flags=re.IGNORECASE)
_SVG_EXTERNAL_URL_RE = re.compile(r"url\(\s*['\"]?(?!#)[^)'\"]+['\"]?\s*\)", re.IGNORECASE)


def sanitize_svg_markup(svg_markup):
    """Sanitize raw SVG markup before rendering in headless Chromium/Playwright.

    Strips:
    - DTD/ENTITY declarations (`<!DOCTYPE`, `<!ENTITY`)
    - `<script>`, `<foreignObject>`, `<iframe>`, `<object>`, `<embed>` elements
    - Inline event handler attributes (`on*=`)
    - External or non-fragment `href` / `xlink:href` URLs (preserves internal `#id` refs)
    - `javascript:` URI schemes and external `url(...)` references
    """
    text = str(svg_markup or "")
    text = re.sub(r"<!DOCTYPE\b[^>]*>", "", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<!ENTITY\b[^>]*>", "", text, flags=re.IGNORECASE | re.DOTALL)
    text = _SVG_DANGEROUS_BLOCKS_RE.sub("", text)
    text = _SVG_DANGEROUS_SELF_CLOSING_RE.sub("", text)

    try:
        ET.register_namespace("", "http://www.w3.org/2000/svg")
        ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
        root = ET.fromstring(text)
        for parent in list(root.iter()):
            for child in list(parent):
                local_tag = child.tag.split("}", 1)[-1].lower()
                if local_tag in _SVG_DANGEROUS_TAGS:
                    parent.remove(child)
            for attr in list(parent.attrib):
                local_attr = attr.split("}", 1)[-1].lower()
                val = parent.attrib[attr]
                if local_attr.startswith("on"):
                    del parent.attrib[attr]
                elif local_attr == "href":
                    stripped = val.strip()
                    if not stripped.startswith("#") or _SVG_JS_URI_RE.search(stripped):
                        del parent.attrib[attr]
                elif _SVG_JS_URI_RE.search(val):
                    del parent.attrib[attr]
                elif _SVG_EXTERNAL_URL_RE.search(val):
                    parent.attrib[attr] = _SVG_EXTERNAL_URL_RE.sub("none", val)
        return ET.tostring(root, encoding="unicode")
    except ET.ParseError:
        cleaned = _SVG_EVENT_HANDLER_ATTR_RE.sub("", text)

        def _filter_href(match):
            val = next((g for g in match.groups() if g is not None), "").strip()
            if val.startswith("#") and not _SVG_JS_URI_RE.search(val):
                return match.group(0)
            return ""

        cleaned = _SVG_HREF_ATTR_RE.sub(_filter_href, cleaned)
        cleaned = _SVG_JS_URI_RE.sub("", cleaned)
        cleaned = _SVG_EXTERNAL_URL_RE.sub("none", cleaned)
        return cleaned


def _rasterize_svg_to_png(svg_path, out_png, size=_LOGO_RENDER_SIZE, timeout=DEFAULT_SVG_RASTER_TIMEOUT):
    """Render an SVG file to a transparent RGBA PNG using the first available backend.

    Priority order:
      1. cairosvg (Python)
      2. rsvg-convert (CLI)
      3. resvg (CLI)
      4. inkscape (CLI)
      5. magick / convert (ImageMagick CLI)
      6. playwright (Python headless Chromium with transparent background, sanitized SVG)
      7. google-chrome / chromium / chromium-browser (headless CLI, sanitized SVG)
    """
    svg_path = Path(svg_path)
    out_png = Path(out_png)
    if not svg_path.exists():
        return False
    out_png.parent.mkdir(parents=True, exist_ok=True)
    out_png.unlink(missing_ok=True)

    # 1. cairosvg
    try:
        import cairosvg
        cairosvg.svg2png(
            url=str(svg_path),
            write_to=str(out_png),
            output_width=size,
            output_height=size,
        )
        if out_png.exists() and out_png.stat().st_size > 0:
            return True
    except Exception:
        out_png.unlink(missing_ok=True)

    # 2. rsvg-convert
    if shutil.which("rsvg-convert"):
        try:
            res = subprocess.run(
                ["rsvg-convert", "-w", str(size), "-h", str(size), "-o", str(out_png), str(svg_path)],
                capture_output=True, check=False, timeout=timeout,
            )
            if res.returncode == 0 and out_png.exists() and out_png.stat().st_size > 0:
                return True
        except subprocess.TimeoutExpired:
            pass
        out_png.unlink(missing_ok=True)

    # 3. resvg
    if shutil.which("resvg"):
        try:
            res = subprocess.run(
                ["resvg", "-w", str(size), "-h", str(size), str(svg_path), str(out_png)],
                capture_output=True, check=False, timeout=timeout,
            )
            if res.returncode == 0 and out_png.exists() and out_png.stat().st_size > 0:
                return True
        except subprocess.TimeoutExpired:
            pass
        out_png.unlink(missing_ok=True)

    # 4. inkscape
    if shutil.which("inkscape"):
        try:
            res = subprocess.run(
                [
                    "inkscape",
                    str(svg_path),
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

    # 5. ImageMagick (magick / convert)
    im_bin = shutil.which("magick") or shutil.which("convert")
    if im_bin:
        try:
            res = subprocess.run(
                [
                    im_bin,
                    "-background", "none",
                    "-density", "300",
                    str(svg_path),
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

    # 6. Playwright headless Chromium (transparent RGBA screenshot, sanitized SVG)
    svg_markup = sanitize_svg_markup(svg_path.read_text(encoding="utf-8"))
    html_doc = (
        "<!doctype html><html><head><meta charset='utf-8'><style>"
        "html,body{margin:0;padding:0;width:100%;height:100%;"
        "background:transparent;overflow:hidden;}"
        "svg{display:block;width:100%;height:100%;}"
        f"</style></head><body>{svg_markup}</body></html>"
    )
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
        tmp_html = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", suffix=".html", encoding="utf-8", delete=False
            ) as fh:
                fh.write(html_doc)
                tmp_html = Path(fh.name)
            res = subprocess.run(
                [
                    chrome_bin,
                    "--headless=new",
                    "--no-sandbox",
                    "--disable-gpu",
                    "--hide-scrollbars",
                    "--default-background-color=00000000",
                    f"--window-size={size},{size}",
                    f"--screenshot={out_png}",
                    tmp_html.as_uri(),
                ],
                capture_output=True, check=False, timeout=timeout,
            )
            if res.returncode == 0 and out_png.exists() and out_png.stat().st_size > 0:
                return True
        except Exception:
            pass
        finally:
            if tmp_html is not None:
                tmp_html.unlink(missing_ok=True)
        out_png.unlink(missing_ok=True)

    return False


def _trim_transparent_png(src_png, dst_png, pad=12):
    """Crop transparent margins around non-transparent pixels with uniform padding."""
    img = Image.open(src_png).convert("RGBA")
    bbox = img.getbbox()
    if bbox:
        x0 = max(0, bbox[0] - pad)
        y0 = max(0, bbox[1] - pad)
        x1 = min(img.width, bbox[2] + pad)
        y1 = min(img.height, bbox[3] + pad)
        img = img.crop((x0, y0, x1, y1))
    Path(dst_png).parent.mkdir(parents=True, exist_ok=True)
    img.save(dst_png)
    return Path(dst_png)


def _strip_svg_gradients(svg_text):
    """Replace url(#gradId) gradient references with primary <stop> solid hex colors.

    Manim's SVGMobject cannot evaluate SVG <linearGradient>/<radialGradient> paints
    and silently falls back to solid black. Extracting each gradient's primary
    non-transparent <stop stop-color="..."> ensures fallback vector rendering keeps
    the brand's purple, blue, and green palette.
    """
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
    svg_text = src.read_text(encoding="utf-8")
    flat_text = _strip_svg_gradients(svg_text)
    LOGO_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    flat_svg = LOGO_CACHE_DIR / "_logo_nobg_flat.svg"
    flat_svg.write_text(flat_text, encoding="utf-8")
    return SVGMobject(str(flat_svg))


def _rasterize_logo_png():
    """Return a crisp 4K-ready trimmed transparent PNG for assets/brand/logo_nobg.svg.

    Uses the bundled assets/brand/logo_nobg.png when fresh so minimal environments without
    cairosvg/rsvg-convert always render the full-color transparent brand logo, and
    re-rasterizes via available sandbox renderers if assets/brand/logo_nobg.svg is updated.
    """
    svg_exists = LOGO_SVG.exists()
    bundled_ok = LOGO_BUNDLED_PNG.exists() and LOGO_BUNDLED_PNG.stat().st_size > 0
    if not svg_exists:
        return LOGO_BUNDLED_PNG if bundled_ok else None

    svg_mtime = LOGO_SVG.stat().st_mtime
    if LOGO.exists() and LOGO.stat().st_size > 0 and LOGO.stat().st_mtime >= svg_mtime:
        return LOGO
    if bundled_ok and LOGO_BUNDLED_PNG.stat().st_mtime + _MTIME_TOLERANCE_SEC >= svg_mtime:
        return LOGO_BUNDLED_PNG

    LOGO_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    raw_png = LOGO_CACHE_DIR / "_logo_nobg_raw.png"
    rendered = _rasterize_svg_to_png(LOGO_SVG, raw_png, size=_LOGO_RENDER_SIZE)
    if not rendered:
        return LOGO_BUNDLED_PNG if bundled_ok else None

    _trim_transparent_png(raw_png, LOGO, pad=12)
    raw_png.unlink(missing_ok=True)
    return LOGO


def header(chip_text=None):
    """Persistent top-left channel logo (width 1.32, z_index 1000) from assets/brand/logo_nobg.svg.
    Never placed on thumbnails; chip_text accepted and ignored for compatibility."""
    png_path = _rasterize_logo_png()
    if png_path is not None and png_path.exists():
        logo = ImageMobject(str(png_path))
    else:
        logo = _load_flat_logo_svg(LOGO_SVG)
    logo.scale_to_fit_width(1.32).to_corner(UP + LEFT, buff=0.28)
    logo.set_z_index(1000)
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
        if sweep_stray:
            keep = {id(getattr(scene, "_logo_mob", None))}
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
        scene._prev_shot_group = None
    ensure_logo(scene)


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


def reveal_text(scene, mob, run_time=0.9):
    """RTL headline reveal at full brightness (handles trailing Arabic ؟ cleanly)."""
    if isinstance(mob, VGroup) and len(mob.submobjects) == 2:
        a, b = mob.submobjects
        if abs(a.get_x() - b.get_x()) > 0.3:
            right, left = (a, b) if a.get_x() > b.get_x() else (b, a)
            scene.play(write_rtl(right), run_time=run_time, rate_func=EASE.enter)
            scene.play(pop_in(left), run_time=0.3, rate_func=EASE.enter)
            return
    if isinstance(mob, VGroup):
        scene.play(pop_in(mob, shift=UP * 0.18), run_time=0.6, rate_func=EASE.enter)
        return
    scene.play(write_rtl(mob), run_time=run_time, rate_func=EASE.enter)


def rtl_row(*items, buff=0.5, aligned_edge=None):
    """Row read right-to-left: first item lands rightmost."""
    kw = {"aligned_edge": aligned_edge} if aligned_edge is not None else {}
    return VGroup(*reversed(items)).arrange(RIGHT, buff=buff, **kw)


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


def effective_font_size(mob):
    """Return the minimum effective font size (pt) among text mobjects in mob, or None."""
    items = _text_descendants(mob)
    return min(fs for _, fs in items) if items else None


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


def safe_clamp(mob, margin=None):
    """Shift a settled group inside the 80% SMPTE safe frame (or custom margin)."""
    if margin is None:
        return clamp_safe(mob, safe_x=SAFE_X, safe_y=SAFE_Y)
    bound_x = min(SAFE_X, _FRAME_HALF_W - margin)
    bound_y = min(SAFE_Y, _FRAME_HALF_H - margin)
    return clamp_safe(mob, safe_x=bound_x, safe_y=bound_y)


def clamp_safe(mob, safe_x=SAFE_X, safe_y=SAFE_Y):
    """Shift mob (never scale) until its bbox is inside |x|<=safe_x, |y|<=safe_y."""
    dx = dy = 0.0
    if mob.get_right()[0] > safe_x:
        dx = safe_x - mob.get_right()[0]
    elif mob.get_left()[0] < -safe_x:
        dx = -safe_x - mob.get_left()[0]
    if mob.get_top()[1] > safe_y:
        dy = safe_y - mob.get_top()[1]
    elif mob.get_bottom()[1] < -safe_y:
        dy = -safe_y - mob.get_bottom()[1]
    if dx or dy:
        mob.shift([dx, dy, 0])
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


def clear_of(mob, obstacle, gap=0.35, side=LEFT):
    """Shift mob along side until its bbox clears obstacle by gap."""
    if side is LEFT and mob.get_right()[0] > obstacle.get_left()[0] - gap:
        mob.shift(LEFT * (mob.get_right()[0] - (obstacle.get_left()[0] - gap)))
    elif side is RIGHT and mob.get_left()[0] < obstacle.get_right()[0] + gap:
        mob.shift(RIGHT * ((obstacle.get_right()[0] + gap) - mob.get_left()[0]))
    elif side is DOWN and mob.get_top()[1] > obstacle.get_bottom()[1] - gap:
        mob.shift(DOWN * (mob.get_top()[1] - (obstacle.get_bottom()[1] - gap)))
    elif side is UP and mob.get_bottom()[1] < obstacle.get_top()[1] + gap:
        mob.shift(UP * ((obstacle.get_top()[1] + gap) - mob.get_bottom()[1]))
    return mob


def converge_arrow(plaque, frame, color, target_y):
    """Native Manim Arrow from a side plaque to a photo frame stopping 0.18 outside the frame."""
    right_side = plaque.get_center()[0] > frame.get_center()[0]
    if right_side:
        start = [plaque.get_left()[0], plaque.get_center()[1], 0]
        end = [frame.get_right()[0] + 0.18, target_y, 0]
    else:
        start = [plaque.get_right()[0], plaque.get_center()[1], 0]
        end = [frame.get_left()[0] - 0.18, target_y, 0]
    return Arrow(
        start=start,
        end=end,
        buff=0,
        color=color,
        stroke_width=6,
        stroke_opacity=0.95,
        tip_length=0.28,
        max_tip_length_to_length_ratio=0.35,
    )


class WordCuedScene(ThreeDScene):
    """Shared true-3D base class for word-cued chapter scenes (replaces duplicated
    load_cue_times / at / dur logic across anim01..anim14).

    Inherits `manim.ThreeDScene` (which subclasses `manim.Scene`) so 3D camera
    focus pushes execute real `move_camera` / `set_camera_orientation` calls
    while keeping 2D HUD overlays & the persistent top-left logo fixed in frame.
    """

    animate_mode = True
    asr_file = ""
    word_cues = []

    def init_cues(self, asr_filename=None, word_cues=None, build_dir=None):
        fname = asr_filename or self.asr_file
        cues = self.word_cues if word_cues is None else word_cues
        self.cue_times, self.cue_source = _canonical_load_cue_times(fname, cues, build_dir=build_dir)
        self._ordered = sorted(self.cue_times.items(), key=lambda kv: kv[1])
        print(f"[cues] source={self.cue_source} cues={len(self.cue_times)}")

    def at(self, cue_key):
        target = self.cue_times[cue_key]
        now = self.time
        if target > now:
            self.wait(target - now)
        elif now - target > 1 / 30:
            print(f"[cues] LATE {cue_key} by {now - target:.3f}s")

    def dur(self, cue_key, cap=None):
        start = self.cue_times[cue_key]
        nxt = [t for _k, t in self._ordered if t > start]
        span = (nxt[0] - start) if nxt else 1.2
        return min(span, cap) if cap else span


__all__ = [
    "REPO_ROOT", "LOGO_SVG", "LOGO_BUNDLED_PNG", "LOGO_CACHE_DIR", "LOGO",
    "SAFE_X", "SAFE_Y", "HEADLINE_MAX_WIDTH", "MIN_FONT_SIZE", "SMPTE_SAFE_RATIO",
    "DEFAULT_SUBPROCESS_TIMEOUT", "DEFAULT_SVG_RASTER_TIMEOUT", "sanitize_svg_markup",
    "_rasterize_svg_to_png", "_strip_svg_gradients", "_load_flat_logo_svg",
    "_rasterize_logo_png", "header", "ensure_logo", "crossfade_plate",
    "transition_plate", "store_shot", "reveal_text", "rtl_row",
    "effective_font_size", "fit",
    "safe_clamp", "clamp_safe", "uniform_fit", "clear_of", "converge_arrow",
    "WordCuedScene",
]
