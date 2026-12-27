"""Shared building blocks for the institutional Arabic Manim pipeline.

Relational layout only: arrange/next_to/align_to/to_corner, no guessed
coords (except the fixed brand corners defined by the shuhra skill).
Unified STANDARDS.md root-fix components live here once so no defect can
recur across chapters or future videos.
"""
import shutil
import subprocess
from pathlib import Path

from manim import (BOLD, DOWN, LEFT, RIGHT, UP, Circle, FadeIn, Group,
                   ImageMobject, Line, RoundedRectangle, SVGMobject, Text,
                   Triangle, VGroup)
from PIL import Image

from arabic_text import ar
from theme import C, HEADLINE_MAX_WIDTH, best_text_color, ensure_contrast

REPO_ROOT = Path(__file__).resolve().parent
ICONS = REPO_ROOT / "icons" / "bootstrap"
FA = REPO_ROOT / "icons" / "fa_pro" / "duotone"
BRANDS = REPO_ROOT / "icons" / "fa_pro" / "brands"
LOGO_SVG = REPO_ROOT / "brand" / "logo_nobg.svg"
LOGO_CACHE_DIR = REPO_ROOT / "assets" / "real" / "graded"
LOGO = LOGO_CACHE_DIR / "logo_nobg_trimmed.png"

CREAM = "#FFF7E6"
GOLD, TEAL, CORAL = "#F0B429", "#2DD4BF", "#FB7185"
VIOLET, GREEN, SKY, CLAY = "#A78BFA", "#4ADE80", "#56B4E9", "#D08C60"
SAFE_X, SAFE_Y = 6.35, 3.55  # SMPTE title-safe bbox limits (frame 14.22 x 8.0)

# Contrasting secondary tone for each primary (free colour, two degrees).
SECONDARY = {GOLD: CORAL, CORAL: GOLD, TEAL: SKY, SKY: VIOLET,
             VIOLET: TEAL, GREEN: GOLD, CLAY: GOLD}
_DEEP_SECOND = {GOLD: "#8A4B00", TEAL: "#0B4F4A", CORAL: "#7A1226",
                SKY: "#123A5E", VIOLET: "#2E1065", GREEN: "#14532D",
                CLAY: "#5E2F16", CREAM: GOLD}
BRAND_MAP = {"facebook": "facebook", "youtube": "youtube",
             "instagram": "instagram", "tiktok": "tiktok"}

# Bootstrap name -> Font Awesome duotone equivalent. Flat single-colour
# icons are banned: saturated primary + contrasting secondary layer.
FA_MAP = {
    "arrow-left": "arrow-left", "arrow-right": "arrow-right", "arrow-down": "arrow-down",
    "arrow-left-right": "arrow-left-arrow-right", "arrow-up-circle-fill": "circle-arrow-up", "graph-down-arrow": "arrow-trend-down",
    "file-earmark-text-fill": "file-lines", "file-earmark-text": "file-lines", "file-earmark-x-fill": "file-circle-xmark",
    "file-earmark-check-fill": "file-circle-check", "journal-text": "book-open", "clipboard-data-fill": "clipboard-list",
    "clipboard-check-fill": "clipboard-check", "list-check": "list-check", "copy": "copy",
    "folder-fill": "folder-open", "building-fill": "building", "building-x": "building-circle-xmark",
    "building-add": "building-circle-check", "building-fill-add": "building-circle-check", "building-fill-gear": "building-shield",
    "bank": "landmark", "bank2": "building-columns", "house-lock-fill": "house-lock",
    "door-open-fill": "door-open", "shop": "shop", "shop-window": "store",
    "cart-fill": "cart-shopping", "truck": "truck", "people-fill": "users",
    "person-fill": "user", "person-check-fill": "user-check", "person-x-fill": "user-xmark",
    "person-fill-gear": "user-gear", "person-badge-fill": "id-card", "person-workspace": "user",
    "person-fill-exclamation": "circle-exclamation", "phone": "mobile-screen", "phone-fill": "mobile-screen-button",
    "phone-vibrate-fill": "mobile-screen", "tablet-fill": "tablet-screen-button", "display-fill": "display",
    "cpu-fill": "microchip", "router-fill": "router", "wifi": "wifi",
    "broadcast": "tower-broadcast", "cloud-fill": "cloud", "cloud-check-fill": "cloud-check",
    "database-fill": "database", "hdd-stack-fill": "server", "hdd-rack-fill": "server",
    "grid-3x3-gap-fill": "grid-2", "diagram-3-fill": "diagram-project", "diagram-2-fill": "sitemap",
    "link-45deg": "link", "intersect": "object-intersect", "funnel-fill": "filter",
    "gear-fill": "gear", "shield-fill": "shield-halved", "shield-lock-fill": "shield-halved",
    "shield-slash-fill": "shield-slash", "shield-fill-exclamation": "shield-exclamation", "eye-fill": "eye",
    "eye-slash-fill": "eye-slash", "search": "magnifying-glass", "bell-fill": "bell",
    "calendar-fill": "calendar-day", "calendar-check-fill": "calendar-check", "calendar-x-fill": "calendar-xmark",
    "calendar-event-fill": "calendar-days", "clock-history": "clock-rotate-left", "hourglass-split": "hourglass-half",
    "calculator-fill": "calculator", "receipt": "receipt", "cash-stack": "money-bill-wave",
    "cash-coin": "coins", "wallet-fill": "wallet", "piggy-bank-fill": "piggy-bank",
    "credit-card-fill": "credit-card", "credit-card-2-front-fill": "credit-card", "globe2": "globe",
    "globe-americas-fill": "earth-americas", "geo-alt-fill": "location-dot", "megaphone-fill": "megaphone",
    "newspaper": "newspaper", "lightbulb-fill": "lightbulb", "mortarboard-fill": "graduation-cap",
    "beaker-fill": "flask-vial", "palette-fill": "palette", "pencil-fill": "pencil",
    "scissors": "scissors", "briefcase-fill": "briefcase", "box-seam-fill": "box",
    "chat-dots-fill": "message", "chat-quote-fill": "quote-left", "sunrise-fill": "sun",
    "snow": "snowflake", "droplet-fill": "droplet", "lightning-charge-fill": "bolt",
    "fuel-pump-fill": "gas-pump", "x-circle-fill": "circle-xmark", "check-circle-fill": "circle-check",
    "question-circle-fill": "circle-question", "patch-question-fill": "circle-question", "patch-check-fill": "badge-check",
    "exclamation-triangle-fill": "triangle-exclamation", "exclamation-circle-fill": "circle-exclamation", "ban-fill": "ban",
    "play-circle-fill": "circle-play", "circle-fill": "circle",
}


def _flatten(mob):
    if not mob.submobjects:
        return [mob]
    return [leaf for sub in mob.submobjects for leaf in _flatten(sub)]


def _svg(path, color, height, secondary=None):
    mob = SVGMobject(str(path))
    layers = _flatten(mob)
    for i, layer in enumerate(layers):
        if secondary is not None and i == 0 and len(layers) >= 2:
            layer.set_fill(secondary, opacity=0.55).set_stroke(width=0)
        else:
            layer.set_fill(color, opacity=1).set_stroke(width=0)
    mob.set_height(height)
    return mob


def icon(name, color, height=0.8):
    """Two-tone duotone icon; layered Bootstrap glyph only as fallback,
    so nothing renders flat."""
    secondary = SECONDARY.get(color, GOLD)
    fa_name = FA_MAP.get(name)
    if fa_name and (FA / f"{fa_name}.svg").exists():
        return _svg(FA / f"{fa_name}.svg", color, height, secondary)
    if name in BRAND_MAP and (BRANDS / f"{BRAND_MAP[name]}.svg").exists():
        return _svg(BRANDS / f"{BRAND_MAP[name]}.svg", color, height)
    back = SVGMobject(str(ICONS / f"{name}.svg"))
    back.set_fill(secondary, opacity=0.55).set_stroke(width=0)
    back.set_height(height)
    front = SVGMobject(str(ICONS / f"{name}.svg"))
    front.set_fill(color, opacity=1).set_stroke(width=0)
    front.set_height(height * 0.88)
    front.move_to(back.get_center())
    return VGroup(back, front)


def deep_icon(name, color, height=0.9):
    """Multicolour support icon in saturated deep tones (STANDARDS.md §6).
    Nests oversized halo/shadow secondary layers (ratio < 1.35) to the primary
    bbox while leaving larger structural body layers untouched."""
    fa = FA_MAP.get(name)
    if fa and (FA / f"{fa}.svg").exists():
        mob = SVGMobject(str(FA / f"{fa}.svg"))
        layers = _flatten(mob)
        if len(layers) >= 2:
            halo = layers[0]
            p_w = max(l.get_right()[0] for l in layers[1:]) - min(l.get_left()[0] for l in layers[1:])
            p_h = max(l.get_top()[1] for l in layers[1:]) - min(l.get_bottom()[1] for l in layers[1:])
            p_c = [
                (max(l.get_right()[0] for l in layers[1:]) + min(l.get_left()[0] for l in layers[1:])) / 2,
                (max(l.get_top()[1] for l in layers[1:]) + min(l.get_bottom()[1] for l in layers[1:])) / 2,
                0,
            ]
            if p_w > 0 and p_h > 0 and (p_w < halo.width < p_w * 1.35 and p_h < halo.height < p_h * 1.35):
                halo.scale([p_w * 1.02 / halo.width, p_h * 1.02 / halo.height, 1])
                halo.move_to(p_c)
        sec = _DEEP_SECOND.get(color, "#3A2200")
        for i, layer in enumerate(layers):
            if i == 0 and len(layers) >= 2:
                layer.set_fill(sec, opacity=0.95).set_stroke(width=0)
            else:
                layer.set_fill(color, opacity=1).set_stroke(width=0)
        mob.set_height(height)
        return mob
    return icon(name, color, height)


def num(text, size=44, color=C.TEXT):
    """Latin digits/symbols in bold Noto Kufi Arabic (percent mapped to ٪)."""
    return Text(str(text).replace("%", "٪"), font="Noto Kufi Arabic",
                weight=BOLD, font_size=size, color=color)


def big(text, size=84, color=CREAM, shadow=False):
    """Primary Arabic display label at full brightness (no black shadow copy)."""
    allow = any(ch.isdigit() for ch in text)
    return ar(text, size=size, color=color, allow_latin=allow)


def bignum(text, size=200, color=GOLD, shadow=False):
    """Hero numeral with thousands-comma lifted 0.10*height toward baseline (STANDARDS.md §6)."""
    s = str(text)
    mob = num(s, size=size, color=color)
    if "," in s and len(mob.submobjects) == len(s):
        mob.submobjects[s.index(",")].shift(UP * mob.height * 0.10)
    return mob


def pct_mark(height, color=GOLD):
    """Drawn geometric % sign immune to BiDi glyph reordering."""
    w, r, sw = height * 0.62, height * 0.16, max(5.5, height * 8.5)
    slash = Line([-w / 2, -height / 2, 0], [w / 2, height / 2, 0], color=color, stroke_width=sw)
    top = Circle(radius=r, color=color, stroke_width=sw).move_to([-w * 0.30, height * 0.30, 0])
    bot = Circle(radius=r, color=color, stroke_width=sw).move_to([w * 0.30, -height * 0.30, 0])
    return VGroup(slash, top, bot)


def pct_num(text, size=138, color=GOLD):
    """BiDi-immune percentage: % explicitly placed visually LEFT of its digits in a VGroup."""
    clean = str(text).replace("%", "").replace("٪", "").strip()
    digits = bignum(clean, size=size, color=color)
    mark = pct_mark(digits.height * 0.92, color)
    return VGroup(mark, digits).arrange(RIGHT, buff=0.16)


def fit(mob, max_width):
    """Scale mob down proportionally only if it exceeds max_width."""
    if mob.width > max_width and mob.width > 0:
        mob.scale(max_width / mob.width)
    return mob


def headline(text, size=52, color=C.TEXT, max_width=HEADLINE_MAX_WIDTH):
    """Arabic headline capped at HEADLINE_MAX_WIDTH (10.4) so it never touches the top-left logo."""
    mob = ar(text, size=size, color=color)
    return fit(mob, max_width)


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
    logo.set_width(1.32).to_corner(UP + LEFT, buff=0.28)
    logo.set_z_index(1000)
    return logo


def ensure_logo(scene):
    """One persistent logo, always frontmost, never faded: added once,
    re-fronted after every transition so plates cannot cover it."""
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
    """Image-to-image dissolve, never through black, no word dimmed:
    previous elements leave instantly at full brightness, only the
    previous plate stays opaque underneath while the new plate fades
    in over it, then it is removed for real. First shot: full opacity."""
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


def store_shot(scene, group):
    """Keep the settled shot on screen; the next shot crossfades from it."""
    scene._prev_shot_group = group
    ensure_logo(scene)


def rtl_row(*items, buff=0.5, aligned_edge=None):
    """Row read right-to-left: first item lands rightmost."""
    kw = {"aligned_edge": aligned_edge} if aligned_edge is not None else {}
    return VGroup(*reversed(items)).arrange(RIGHT, buff=buff, **kw)


# --- Unified STANDARDS.md root-fix layout & plaque components -----------------

def label_plate(mob, color=GOLD, pad_x=0.38, pad_y=0.22, opacity=0.90, radius=0.28, fill="#12002B"):
    """Contrast plate sized FROM the measured label + fixed padding (STANDARDS.md §2/F3)."""
    bg = RoundedRectangle(
        corner_radius=radius, width=mob.width + 2 * pad_x,
        height=mob.height + 2 * pad_y, fill_color=fill,
        fill_opacity=opacity, stroke_color=color, stroke_width=3,
    )
    bg.move_to(mob.get_center())
    return Group(bg, mob)


def badge_clear(badge, host, clearance=0.18, y=None):
    """Place a badge wholly OUTSIDE its host's right edge by >= clearance (STANDARDS.md §2/F3)."""
    x = host.get_right()[0] + clearance + badge.width / 2
    badge.move_to([x, host.get_top()[1] if y is None else y, 0])
    return badge


def divider(color=GOLD, width=1.35):
    """Horizontal rule between stacked lines (vertical dotted stub banned — STANDARDS.md §2/F3)."""
    return Line([-width / 2, 0, 0], [width / 2, 0, 0],
                color=color, stroke_width=5, stroke_opacity=0.9)


def safe_clamp(mob, margin=0.42):
    """Shift a settled group inside the title-safe frame (STANDARDS.md §2/F3)."""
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
    """Shift mob (never scale) until its bbox is inside |x|<=safe_x, |y|<=safe_y (STANDARDS.md §6)."""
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
    """Scale every mob by the SAME factor so parallel rows keep one type size (STANDARDS.md §6)."""
    if not mobs:
        return mobs
    factor = min(1.0, min(max_width / m.width for m in mobs if m.width > 0))
    if factor < 1.0:
        for m in mobs:
            m.scale(factor)
    return mobs


def clear_of(mob, obstacle, gap=0.35, side=LEFT):
    """Shift mob along side until its bbox clears obstacle by gap (STANDARDS.md §6)."""
    if side is LEFT and mob.get_right()[0] > obstacle.get_left()[0] - gap:
        mob.shift(LEFT * (mob.get_right()[0] - (obstacle.get_left()[0] - gap)))
    elif side is RIGHT and mob.get_left()[0] < obstacle.get_right()[0] + gap:
        mob.shift(RIGHT * ((obstacle.get_right()[0] + gap) - mob.get_left()[0]))
    elif side is DOWN and mob.get_top()[1] > obstacle.get_bottom()[1] - gap:
        mob.shift(DOWN * (mob.get_top()[1] - (obstacle.get_bottom()[1] - gap)))
    elif side is UP and mob.get_bottom()[1] < obstacle.get_top()[1] + gap:
        mob.shift(UP * ((obstacle.get_top()[1] + gap) - mob.get_bottom()[1]))
    return mob


def pill(text, color, pad_x=0.62, pad_y=0.38, fill="#12002B",
         opacity=0.92, stroke_width=3.5, radius=0.24):
    """Dark plaque measured FROM its text with explicit padding on every side (STANDARDS.md §6)."""
    bg = RoundedRectangle(
        corner_radius=radius, width=text.width + pad_x,
        height=text.height + pad_y, fill_color=fill,
        fill_opacity=opacity, stroke_color=color,
        stroke_width=stroke_width,
    )
    bg.move_to(text.get_center())
    return Group(bg, text)


def hero_plaque(mob, color, pad_x=0.42, pad_y=0.30):
    """Near-opaque plaque measured from hero group so hero text/numbers never sit raw on busy photos (STANDARDS.md §5)."""
    rect = RoundedRectangle(
        corner_radius=0.22, width=mob.width + 2 * pad_x,
        height=mob.height + 2 * pad_y, fill_color="#0B0120",
        fill_opacity=0.90, stroke_color=color, stroke_width=3,
        stroke_opacity=0.85,
    )
    rect.move_to(mob.get_center())
    return Group(rect, mob)


def bottom_note(text, y, color=SKY):
    """Bottom note capped at 10.9 units on a plaque, never edge-to-edge (STANDARDS.md §5)."""
    note = big(text, size=56, color=CREAM)
    fit(note, 10.9).move_to([0, y, 0])
    return hero_plaque(note, color, pad_x=0.45, pad_y=0.20)


def secondary_lines(lines, color, max_width=4.5):
    """Stacked cream qualifier lines keeping readable effective size (STANDARDS.md §5)."""
    mob = VGroup(*[big(t, size=54, color=CREAM) for t in lines]).arrange(DOWN, buff=0.16)
    fit(mob, max_width)
    return mob


def arabic_question(size=235, color=GOLD):
    """Standalone Arabic hero ؟ extracted from Arabic context so it matches headline glyphs (STANDARDS.md §5)."""
    glyph = ar("ه؟", size=size, color=color).submobjects[0]
    return VGroup(glyph).move_to([0, 0, 0])


def converge_arrow(plaque, frame, color, target_y):
    """Arrow from a side plaque to a photo frame whose head stops 0.18 outside the frame (STANDARDS.md §5)."""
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


__all__ = [
    "REPO_ROOT", "ICONS", "FA", "BRANDS", "LOGO_SVG", "LOGO",
    "CREAM", "GOLD", "TEAL", "CORAL", "VIOLET", "GREEN", "SKY", "CLAY",
    "SAFE_X", "SAFE_Y", "HEADLINE_MAX_WIDTH", "SECONDARY", "BRAND_MAP", "FA_MAP",
    "ensure_contrast", "best_text_color",
    "icon", "deep_icon", "num", "big", "bignum", "pct_mark", "pct_num",
    "fit", "headline", "header", "ensure_logo", "crossfade_plate", "store_shot", "rtl_row",
    "label_plate", "badge_clear", "divider", "safe_clamp", "clamp_safe",
    "uniform_fit", "clear_of", "pill", "hero_plaque", "bottom_note",
    "secondary_lines", "arabic_question", "converge_arrow",
]
