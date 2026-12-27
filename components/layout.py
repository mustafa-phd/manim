"""Brand logo, safe-bounds clamping, RTL layout helpers, and shot transitions.

Owns the persistent top-left logo rasterizer (`brand/logo_nobg.svg`),
direct image-to-image crossfade transitions (never through black), and
SMPTE title-safe bounds clamping.
"""
import json
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from manim import (DOWN, LEFT, RIGHT, UP, FadeIn, Group, ImageMobject, Line,
                   Scene, SVGMobject, Triangle, VGroup)
from PIL import Image

from arabic_text import pop_in, write_rtl
from theme import HEADLINE_MAX_WIDTH, MIN_FONT_SIZE, SMPTE_SAFE_RATIO

REPO_ROOT = Path(__file__).resolve().parent.parent
LOGO_SVG = REPO_ROOT / "brand" / "logo_nobg.svg"
LOGO_BUNDLED_PNG = REPO_ROOT / "brand" / "logo_nobg.png"
LOGO_CACHE_DIR = REPO_ROOT / "assets" / "real" / "graded"
LOGO = LOGO_CACHE_DIR / "logo_nobg_trimmed.png"

# 80% SMPTE safe bounds on standard 16:9 frame (14.2222 x 8.0 -> ±5.69, ±3.20)
_FRAME_HALF_W = (16.0 * 8.0 / 9.0) / 2.0
_FRAME_HALF_H = 8.0 / 2.0
SAFE_X = round(_FRAME_HALF_W * SMPTE_SAFE_RATIO, 2)
SAFE_Y = round(_FRAME_HALF_H * SMPTE_SAFE_RATIO, 2)

_LOGO_RENDER_SIZE = 1440
_MTIME_TOLERANCE_SEC = 2.0


def _rasterize_svg_to_png(svg_path, out_png, size=_LOGO_RENDER_SIZE):
    """Render an SVG file to a transparent RGBA PNG using the first available backend.

    Priority order:
      1. cairosvg (Python)
      2. rsvg-convert (CLI)
      3. resvg (CLI)
      4. inkscape (CLI)
      5. magick / convert (ImageMagick CLI)
      6. playwright (Python headless Chromium with transparent background)
      7. google-chrome / chromium / chromium-browser (headless CLI)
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
        res = subprocess.run(
            ["rsvg-convert", "-w", str(size), "-h", str(size), "-o", str(out_png), str(svg_path)],
            capture_output=True, check=False,
        )
        if res.returncode == 0 and out_png.exists() and out_png.stat().st_size > 0:
            return True
        out_png.unlink(missing_ok=True)

    # 3. resvg
    if shutil.which("resvg"):
        res = subprocess.run(
            ["resvg", "-w", str(size), "-h", str(size), str(svg_path), str(out_png)],
            capture_output=True, check=False,
        )
        if res.returncode == 0 and out_png.exists() and out_png.stat().st_size > 0:
            return True
        out_png.unlink(missing_ok=True)

    # 4. inkscape
    if shutil.which("inkscape"):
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
            capture_output=True, check=False,
        )
        if res.returncode == 0 and out_png.exists() and out_png.stat().st_size > 0:
            return True
        out_png.unlink(missing_ok=True)

    # 5. ImageMagick (magick / convert)
    im_bin = shutil.which("magick") or shutil.which("convert")
    if im_bin:
        res = subprocess.run(
            [
                im_bin,
                "-background", "none",
                "-density", "300",
                str(svg_path),
                "-resize", f"{size}x{size}",
                f"PNG32:{out_png}",
            ],
            capture_output=True, check=False,
        )
        if res.returncode == 0 and out_png.exists() and out_png.stat().st_size > 0:
            return True
        out_png.unlink(missing_ok=True)

    # 6. Playwright headless Chromium (transparent RGBA screenshot)
    svg_markup = svg_path.read_text(encoding="utf-8")
    html_doc = (
        "<!doctype html><html><head><meta charset='utf-8'><style>"
        "html,body{margin:0;padding:0;width:100%;height:100%;"
        "background:transparent;overflow:hidden;}"
        "svg{display:block;width:100%;height:100%;}"
        f"</style></head><body>{svg_markup}</body></html>"
    )
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
            try:
                page = browser.new_page(viewport={"width": size, "height": size})
                page.set_content(html_doc, wait_until="load")
                page.screenshot(path=str(out_png), omit_background=True)
            finally:
                browser.close()
        if out_png.exists() and out_png.stat().st_size > 0:
            return True
    except Exception:
        out_png.unlink(missing_ok=True)

    # 7. Headless Chromium / Google Chrome CLI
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
                capture_output=True, check=False,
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
        return grad_colors.get(gid, "#7C3AED")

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
    """Return a crisp 4K-ready trimmed transparent PNG for brand/logo_nobg.svg.

    Uses the bundled brand/logo_nobg.png when fresh so minimal environments without
    cairosvg/rsvg-convert always render the full-color transparent brand logo, and
    re-rasterizes via available sandbox renderers if brand/logo_nobg.svg is updated.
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
    """Persistent top-left channel logo (width 1.32, z_index 1000) from brand/logo_nobg.svg.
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
    """One persistent logo, always frontmost, never faded."""
    logo = getattr(scene, "_logo_mob", None)
    if logo is None:
        logo = header()
        scene._logo_mob, scene._logo_on = logo, True
        scene.add(logo)
    else:
        if logo not in scene.mobjects:
            scene.add(logo)
        scene.bring_to_front(logo)
    return logo


def crossfade_plate(scene, plate, run_time=0.55):
    """Image-to-image dissolve, never through black, no word dimmed."""
    ensure_logo(scene)
    prev = getattr(scene, "_prev_shot_group", None)
    if prev is None:
        scene.add(plate)
    else:
        parts = list(prev.submobjects)  # parts[0] is the plate
        for m in parts[1:]:
            scene.remove(*m.get_family())
        scene.play(FadeIn(plate), run_time=run_time)
        scene.remove(*parts[0].get_family())
        scene._prev_shot_group = None
    ensure_logo(scene)


def transition_plate(scene, plate, run_time=0.55):
    """Direct dissolve sweeping all stray motion extras while keeping logo frontmost."""
    ensure_logo(scene)
    prev = getattr(scene, "_prev_shot_group", None)
    if prev is None:
        scene.add(plate)
    else:
        parts = list(prev.submobjects)
        keep = {id(parts[0]), id(getattr(scene, "_logo_mob", None))}
        for mob in list(scene.mobjects):
            if id(mob) not in keep:
                scene.remove(mob)
        scene.play(FadeIn(plate), run_time=run_time)
        scene.remove(parts[0])
        scene._prev_shot_group = None
    ensure_logo(scene)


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
            scene.play(write_rtl(right), run_time=run_time)
            scene.play(pop_in(left), run_time=0.3)
            return
    if isinstance(mob, VGroup):
        scene.play(pop_in(mob, shift=UP * 0.18), run_time=0.6)
        return
    scene.play(write_rtl(mob), run_time=run_time)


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
    if mob.width <= max_width or mob.width <= 0:
        return mob
    desired = max_width / mob.width
    text_items = _text_descendants(mob)
    scale_factor = desired
    if text_items and min_font_size is not None and min_font_size > 0:
        min_pt = min(fs for _, fs in text_items)
        if min_pt * desired < min_font_size:
            floor_scale = min(1.0, min_font_size / min_pt)
            scale_factor = max(desired, floor_scale)
    if scale_factor < 1.0:
        mob.scale(scale_factor)
        for m, fs in text_items:
            m._effective_font_size = fs * scale_factor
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
    if not mobs:
        return mobs
    widths = [m.width for m in mobs if m.width > 0]
    if not widths:
        return mobs
    desired = min(1.0, min(max_width / w for w in widths))
    scale_factor = desired
    all_text = [item for m in mobs for item in _text_descendants(m)]
    if all_text and min_font_size is not None and min_font_size > 0:
        min_pt = min(fs for _, fs in all_text)
        if min_pt * desired < min_font_size:
            scale_factor = max(desired, min(1.0, min_font_size / min_pt))
    if scale_factor < 1.0:
        for m in mobs:
            m.scale(scale_factor)
        for t, fs in all_text:
            t._effective_font_size = fs * scale_factor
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
    """Arrow from a side plaque to a photo frame whose head stops 0.18 outside the frame."""
    right_side = plaque.get_center()[0] > frame.get_center()[0]
    head = Triangle(fill_color=color, fill_opacity=1, stroke_width=0)
    head.scale(0.17)
    head.rotate(1.5708 if right_side else -1.5708)
    if right_side:
        tip_x = frame.get_right()[0] + 0.18
        head.shift([tip_x - head.get_left()[0], target_y - head.get_center()[1], 0])
        start_x = plaque.get_left()[0]
        base_x = head.get_right()[0]
    else:
        tip_x = frame.get_left()[0] - 0.18
        head.shift([tip_x - head.get_right()[0], target_y - head.get_center()[1], 0])
        start_x = plaque.get_right()[0]
        base_x = head.get_left()[0]
    shaft = Line([start_x, plaque.get_center()[1], 0], [base_x, target_y, 0],
                 color=color, stroke_width=6, stroke_opacity=0.95)
    return Group(shaft, head)


def load_cue_times(asr_filename, word_cues, build_dir=None):
    """Load ASR word timestamps from build/<asr_filename> or <build_dir>/<asr_filename>,
    falling back to provisional WORD_CUES tuples when ASR JSON is not yet generated."""
    candidates = [REPO_ROOT / "build" / asr_filename]
    if build_dir is not None:
        candidates.append(Path(build_dir) / asr_filename)
    candidates.append(REPO_ROOT / asr_filename)
    for asr in candidates:
        if asr.exists():
            data = json.loads(asr.read_text(encoding="utf-8"))
            return {k: float(v["start"]) for k, v in data.items()}, "asr"
    return {k: t for k, _w, t in word_cues}, "provisional"


class WordCuedScene(Scene):
    """Shared base class for word-cued chapter scenes (replaces duplicated
    load_cue_times / at / dur logic across anim01, anim05, anim06, anim07)."""

    animate_mode = True
    asr_file = ""
    word_cues = []

    def init_cues(self, asr_filename=None, word_cues=None, build_dir=None):
        fname = asr_filename or self.asr_file
        cues = self.word_cues if word_cues is None else word_cues
        self.cue_times, self.cue_source = load_cue_times(fname, cues, build_dir=build_dir)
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
    "_rasterize_svg_to_png", "_strip_svg_gradients", "_load_flat_logo_svg",
    "_rasterize_logo_png", "header", "ensure_logo", "crossfade_plate",
    "transition_plate", "store_shot", "reveal_text", "rtl_row",
    "effective_font_size", "fit",
    "safe_clamp", "clamp_safe", "uniform_fit", "clear_of", "converge_arrow",
    "load_cue_times", "WordCuedScene",
]
