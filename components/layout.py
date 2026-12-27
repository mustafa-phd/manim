"""Brand logo, safe-bounds clamping, RTL layout helpers, and shot transitions.

Owns the persistent top-left logo rasterizer (`brand/logo_nobg.svg`),
direct image-to-image crossfade transitions (never through black), and
SMPTE title-safe bounds clamping.
"""
import json
import shutil
import subprocess
from pathlib import Path

from manim import (DOWN, LEFT, RIGHT, UP, FadeIn, Group, ImageMobject, Line,
                   Scene, SVGMobject, Triangle, VGroup)
from PIL import Image

from arabic_text import pop_in, write_rtl

REPO_ROOT = Path(__file__).resolve().parent.parent
LOGO_SVG = REPO_ROOT / "brand" / "logo_nobg.svg"
LOGO_CACHE_DIR = REPO_ROOT / "assets" / "real" / "graded"
LOGO = LOGO_CACHE_DIR / "logo_nobg_trimmed.png"

SAFE_X, SAFE_Y = 6.35, 3.55  # SMPTE title-safe bbox limits (frame 14.22 x 8.0)


def _rasterize_logo_png():
    """Rasterize brand/logo_nobg.svg to a crisp 4K-ready trimmed transparent PNG."""
    if not LOGO_SVG.exists():
        return None
    LOGO_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    if LOGO.exists() and LOGO.stat().st_mtime >= LOGO_SVG.stat().st_mtime and LOGO.stat().st_size > 0:
        return LOGO
    raw_png = LOGO_CACHE_DIR / "_logo_nobg_raw.png"
    rendered = False
    try:
        import cairosvg
        cairosvg.svg2png(url=str(LOGO_SVG), write_to=str(raw_png), output_width=1080, output_height=1080)
        rendered = raw_png.exists() and raw_png.stat().st_size > 0
    except Exception:
        rendered = False
    if not rendered and shutil.which("rsvg-convert"):
        res = subprocess.run(
            ["rsvg-convert", "-w", "1080", "-h", "1080", "-o", str(raw_png), str(LOGO_SVG)],
            capture_output=True, check=False,
        )
        rendered = res.returncode == 0 and raw_png.exists() and raw_png.stat().st_size > 0
    if not rendered:
        return None
    img = Image.open(raw_png).convert("RGBA")
    bbox = img.getbbox()
    if bbox:
        pad = 12
        x0 = max(0, bbox[0] - pad)
        y0 = max(0, bbox[1] - pad)
        x1 = min(img.width, bbox[2] + pad)
        y1 = min(img.height, bbox[3] + pad)
        img = img.crop((x0, y0, x1, y1))
    img.save(LOGO)
    raw_png.unlink(missing_ok=True)
    return LOGO


def header(chip_text=None):
    """Persistent top-left channel logo (width 1.32, z_index 1000) from brand/logo_nobg.svg.
    Never placed on thumbnails; chip_text accepted and ignored for compatibility."""
    png_path = _rasterize_logo_png()
    if png_path is not None and png_path.exists():
        logo = ImageMobject(str(png_path))
    else:
        logo = SVGMobject(str(LOGO_SVG))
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


def fit(mob, max_width):
    """Scale mob down proportionally only if it exceeds max_width."""
    if mob.width > max_width and mob.width > 0:
        mob.scale(max_width / mob.width)
    return mob


def safe_clamp(mob, margin=0.42):
    """Shift a settled group inside the title-safe frame."""
    dx = dy = 0.0
    if mob.get_right()[0] > 7.11 - margin:
        dx = 7.11 - margin - mob.get_right()[0]
    if mob.get_left()[0] < -7.11 + margin:
        dx = -7.11 + margin - mob.get_left()[0]
    if mob.get_top()[1] > 4.0 - margin:
        dy = 4.0 - margin - mob.get_top()[1]
    if mob.get_bottom()[1] < -4.0 + margin:
        dy = -4.0 + margin - mob.get_bottom()[1]
    if dx or dy:
        mob.shift([dx, dy, 0])
    return mob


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


def uniform_fit(mobs, max_width):
    """Scale every mob by the SAME factor so parallel rows keep one type size."""
    if not mobs:
        return mobs
    factor = min(1.0, min(max_width / m.width for m in mobs if m.width > 0))
    if factor < 1.0:
        for m in mobs:
            m.scale(factor)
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
    "REPO_ROOT", "LOGO_SVG", "LOGO_CACHE_DIR", "LOGO", "SAFE_X", "SAFE_Y",
    "_rasterize_logo_png", "header", "ensure_logo", "crossfade_plate",
    "transition_plate", "store_shot", "reveal_text", "rtl_row", "fit",
    "safe_clamp", "clamp_safe", "uniform_fit", "clear_of", "converge_arrow",
    "load_cue_times", "WordCuedScene",
]
