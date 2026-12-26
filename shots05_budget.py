"""Chapters 5-7 kit + S31-S36, radical rebuild 2026-12-19.

Evaluator rejection (70.9, only S32/S48 passed) killed the old grammar:
no headline+number over shaded stock, no section chip, no sources
footer, no text in the bottom 20% (all type above y=-2.35), few words,
one hero colour per shot, few multicolour support icons. Every shot is
ONE Iraqi/subject scene that physically transforms: a scale tilting on
one sheet, containers swallowing their sources, a ring devouring banks.
Real free 4K photos (assets/real/SOURCES-ch05_07.md) are the scene
itself, graded bright, never a dark backdrop for a title.
Animation: each element is bound to a literal narration cue word
(build/cues-ch05_07.md); anim05/06/07 expose scene.at(cue)/dur(cue)
backed by ASR word timestamps when present, provisional preview times
otherwise. Settled stills show the same constructions.
"""
import hashlib
import math
from pathlib import Path

from manim import (BOLD, DOWN, LEFT, RIGHT, UP, Arc, Arrow, Circle, Create,
                   DashedLine, Dot,
                   Ellipse, FadeIn, FadeOut, GrowFromCenter, Group,
                   ImageMobject, LaggedStart, Line, MarkupText, Polygon, Rectangle,
                   Rotate, RoundedRectangle, Scene, Transform, Triangle,
                   VGroup, VMobject)
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

from arabic_text import ar, write_rtl, pop_in
from common import (CORAL, GOLD, SKY, TEAL, crossfade_plate, ensure_logo,
                    header, icon, num, rtl_row, store_shot)
from theme import C

CREAM = "#FFF3D6"
SHADOW = "#0A0018"
INK = "#241536"
VIOLET = "#A78BFA"
GREEN = "#4ADE80"
CLAY = "#D08C60"
ASSETS = Path(__file__).parent.parent / "assets" / "real" / "ch05_07"
GRADED = ASSETS / "graded"
GRADED.mkdir(parents=True, exist_ok=True)
INDIGO = (18, 0, 43)
W, H = 2560, 1440
VER = "mustafa-dec26"


def _open(name):
    return Image.open(ASSETS / name).convert("RGB")


def _cover(img, w, h, focus=(0.5, 0.5)):
    scale = max(w / img.width, h / img.height)
    img = img.resize((round(img.width * scale), round(img.height * scale)),
                     Image.LANCZOS)
    x = round((img.width - w) * focus[0])
    y = round((img.height - h) * focus[1])
    return img.crop((x, y, x + w, y + h))


def _grade(img, darken=0.88, tint=0.10, sat=1.12, con=1.06):
    img = ImageEnhance.Color(img).enhance(sat)
    img = ImageEnhance.Contrast(img).enhance(con)
    img = ImageEnhance.Brightness(img).enhance(darken)
    img = Image.blend(img, Image.new("RGB", img.size, INDIGO), tint)
    return img.filter(ImageFilter.UnsharpMask(2.2, 68, 2))


def _vignette(img, strength=0.34):
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).ellipse(
        [-W * 0.25, -H * 0.35, W * 1.25, H * 1.35], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(W // 9))
    dark = Image.blend(img, Image.new("RGB", img.size, (6, 0, 18)), strength)
    return Image.composite(img, dark, mask)


def _scrim(img, side, strength, frac):
    if side in ("left", "right"):
        grad = Image.new("L", (W, 1), 0)
        for x in range(W):
            t = x / W
            a = max(0.0, (frac - t) / frac) if side == "left" else \
                max(0.0, (t - (1 - frac)) / frac)
            grad.putpixel((x, 0), int(255 * strength * a * a))
        grad = grad.resize((W, H))
    else:
        grad = Image.new("L", (1, H), 0)
        for y in range(H):
            t = y / H
            a = max(0.0, (t - (1 - frac)) / frac) if side == "bottom" else \
                max(0.0, (frac - t) / frac)
            grad.putpixel((0, y), int(255 * strength * a * a))
        grad = grad.resize((W, H))
    return Image.composite(Image.new("RGB", img.size, (8, 0, 24)), img, grad)


def _mob(img, key, width=14.222, height=8.0):
    out = GRADED / (hashlib.md5((VER + key).encode()).hexdigest()[:14] + ".jpg")
    if not out.exists():
        img.save(out, quality=92)
    mob = ImageMobject(str(out))
    mob.set_width(width).set_height(height)
    return mob


def plate(name, focus=(0.5, 0.5), darken=0.86, tint=0.10,
          scrims=(("bottom", 0.55, 0.34),)):
    """Bright full-bleed real scene plate (2560x1440 from 3840 sources)."""
    img = _vignette(_grade(_cover(_open(name), W, H, focus), darken, tint))
    for side, s, f in scrims:
        img = _scrim(img, side, s, f)
    return _mob(img, f"plate|{name}|{focus}|{darken}|{tint}|{scrims}")


def stage(glow=(240, 180, 41), cx=0.5):
    """Indigo stage with a floor glow: a set, not a stock backdrop."""
    img = Image.new("RGB", (W, H), INDIGO)
    g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(g).ellipse(
        [W * cx - 1500, H * 0.18, W * cx + 1500, H * 1.25],
        fill=glow + (46,))
    img = Image.alpha_composite(img.convert("RGBA"),
                                g.filter(ImageFilter.GaussianBlur(260))).convert("RGB")
    return _mob(_vignette(img), f"stage|{glow}|{cx}")


def photo_card(name, width, height, focus=(0.5, 0.4), border=GOLD, darken=0.98, crop=None):
    """A real photo as a physical card inside the scene."""
    px_w, px_h = 1400, max(200, round(1400 * height / width))
    src = _open(name)
    if crop:
        src = src.crop((round(src.width*crop[0]), round(src.height*crop[1]), round(src.width*crop[2]), round(src.height*crop[3])))
    img = _grade(_cover(src, px_w, px_h, focus), darken, 0.04,
                 sat=1.05, con=1.04)
    mob = _mob(img, f"card|{name}|{width}|{height}|{focus}|{darken}|{crop}",
               width, height)
    frame = RoundedRectangle(corner_radius=0.09, width=width + 0.07,
                             height=height + 0.07, fill_opacity=0,
                             stroke_color=border, stroke_width=5)
    shadow = RoundedRectangle(corner_radius=0.09, width=width + 0.07,
                              height=height + 0.07, fill_color=SHADOW,
                              fill_opacity=0.45, stroke_width=0)
    shadow.shift([0.07, -0.07, 0])
    return Group(shadow, mob, frame)


def big(text, size=84, color=CREAM, shadow=False):
    # Mustafa 2026-12-26: zero blackness on titles/words - no shadow
    # copy behind any text, ever. Readability comes from scrims/glow.
    allow = any(ch.isdigit() for ch in text)
    return ar(text, size=size, color=color, allow_latin=allow)


def bignum(text, size=200, color=GOLD, shadow=False):
    mob = num(text, size=size, color=color)
    # helium14-F2 (STANDARDS 2): the thousands comma in Noto Kufi
    # hangs far below the digit baseline at hero sizes (measured
    # 0.32 units at size 195) and reads as a dangling mark; nest
    # it up toward the baseline inside bignum itself, every shot.
    if "," in text and len(mob.submobjects) == len(text):
        mob.submobjects[text.index(",")].shift(
            UP * mob.height * 0.10)
    return mob


def fit(mob, max_width):
    if mob.width > max_width:
        mob.scale(max_width / mob.width)
    return mob


# --- helium14-F2 shared layout kit (STANDARDS 2) -----------------
# Recurring audit defects (text touching a neighbour/box/frame
# edge, unequal type in one row, bands smaller than their text,
# connectors striking through labels) are fixed here once, not
# per shot in pixels. shots06/07 import these; shots08 carries
# the same kit (its own cine/headline stack).
SAFE_X, SAFE_Y = 6.35, 3.55  # title-safe bbox limits (frame 7.11x4)


def clamp_safe(mob, safe_x=SAFE_X, safe_y=SAFE_Y):
    """Shift mob (never scale) until its bbox is inside the safe
    area; the measured replacement for guessed edge anchors."""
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
    """Scale every mob by the SAME factor (the tightest one), so
    a row of labels keeps one type size instead of fit() each."""
    factor = min(1.0, min(max_width / m.width for m in mobs))
    if factor < 1.0:
        for m in mobs:
            m.scale(factor)
    return mobs


def clear_of(mob, obstacle, gap=0.35, side=LEFT):
    """Shift mob along side until its bbox clears obstacle's bbox
    by gap on that axis; no-op when already clear."""
    if side is LEFT and mob.get_right()[0] > obstacle.get_left()[0] - gap:
        mob.shift(LEFT * (mob.get_right()[0]
                          - (obstacle.get_left()[0] - gap)))
    elif side is RIGHT and mob.get_left()[0] < obstacle.get_right()[0] + gap:
        mob.shift(RIGHT * ((obstacle.get_right()[0] + gap)
                           - mob.get_left()[0]))
    elif side is DOWN and mob.get_top()[1] > obstacle.get_bottom()[1] - gap:
        mob.shift(DOWN * (mob.get_top()[1]
                          - (obstacle.get_bottom()[1] - gap)))
    elif side is UP and mob.get_bottom()[1] < obstacle.get_top()[1] + gap:
        mob.shift(UP * ((obstacle.get_top()[1] + gap)
                        - mob.get_bottom()[1]))
    return mob


def pill(text, color, pad_x=0.62, pad_y=0.38, fill="#12002B",
         opacity=0.92, stroke_width=3.5, radius=0.24):
    """Dark plaque measured FROM its text: padding on every side
    by construction, so a band can never be smaller than, or cut
    across, the words it carries. Returns Group(bg, text) with
    the text centred; position the group, not the parts."""
    bg = RoundedRectangle(
        corner_radius=radius, width=text.width + pad_x,
        height=text.height + pad_y, fill_color=fill,
        fill_opacity=opacity, stroke_color=color,
        stroke_width=stroke_width)
    bg.move_to(text.get_center())
    return Group(bg, text)


def paper(width=8.6, height=5.4, tilt=0.0, lines=7, color="#F6E8C8"):
    """One blank sheet (unreadable ruled lines only, never foreign text)."""
    sheet = RoundedRectangle(corner_radius=0.08, width=width, height=height,
                             fill_color=color, fill_opacity=1,
                             stroke_color="#C9A86A", stroke_width=3)
    ruled = VGroup()
    for i in range(lines):
        y = height / 2 - 0.75 - i * (height - 1.5) / max(lines - 1, 1)
        ln = Line([-width / 2 + 0.55, y, 0], [width / 2 - 0.55, y, 0],
                  color="#B9A888", stroke_width=2, stroke_opacity=0.55)
        ruled.add(ln)
    mob = VGroup(sheet, ruled)
    if tilt:
        mob.rotate(math.radians(tilt))
    return mob


def container(width=2.2, height=0.95, color=SKY, label=None, label_color=CREAM):
    """A shipping container: ribbed box, optional painted label."""
    box = RoundedRectangle(corner_radius=0.05, width=width, height=height,
                           fill_color=color, fill_opacity=0.96,
                           stroke_color=SHADOW, stroke_width=3)
    ribs = VGroup()
    n = max(4, int(width / 0.34))
    for i in range(n):
        x = -width / 2 + (i + 0.5) * width / n
        ribs.add(Line([x, -height / 2 + 0.07, 0], [x, height / 2 - 0.07, 0],
                      color=SHADOW, stroke_width=2, stroke_opacity=0.28))
    mob = VGroup(box, ribs)
    if label:
        lab = big(label, size=40, color=label_color)
        fit(lab, width - 0.35)
        lab.move_to([0, 0, 0])
        mob.add(lab)
    return mob


def seat(width=0.52, color=TEAL, empty=False):
    """One chamber seat: back + cushion, or an empty outline."""
    if empty:
        back = RoundedRectangle(corner_radius=0.09, width=width,
                                height=width * 0.95, fill_opacity=0,
                                stroke_color=color, stroke_width=3)
        cush = RoundedRectangle(corner_radius=0.07, width=width * 1.06,
                                height=width * 0.34, fill_opacity=0,
                                stroke_color=color, stroke_width=3)
    else:
        back = RoundedRectangle(corner_radius=0.09, width=width,
                                height=width * 0.95, fill_color=color,
                                fill_opacity=0.95, stroke_width=0)
        cush = RoundedRectangle(corner_radius=0.07, width=width * 1.06,
                                height=width * 0.34, fill_color=color,
                                fill_opacity=0.72, stroke_width=0)
    cush.next_to(back, DOWN, buff=0.05)
    return VGroup(back, cush)


def glow_dot(color=GOLD, radius=0.30):
    halo = Dot(radius=radius, color=color).set_opacity(0.30)
    core = Dot(radius=radius * 0.38, color=color)
    return VGroup(halo, core)


def cine(scene, plate_mob, items):
    """Settled still, or word-cued animation. items: (mob, kind, cue).

    kind: fade|up|left|right|grow|create|bar|drop|write, or a callable
    scene->animation for the physical transform of the shot. No headline
    ever; the logo persists frontmost; transitions crossfade directly
    image-to-image, never through empty indigo.
    """
    scene.camera.background_color = C.BG
    logo = header()
    mobs = [it[0] for it in items]
    if not getattr(scene, "animate_mode", False):
        scene.add(plate_mob, *mobs, logo)
        return
    logo = ensure_logo(scene)
    plate_mob.scale(1.06)
    first_cue = items[0][2] if items else None
    cue_times = getattr(scene, "cue_times", None)
    if first_cue and cue_times and first_cue in cue_times:
        # plate fade finishes exactly on the first cue word; at a
        # chapter start there is no previous shot, so never wait on
        # empty indigo (black gap measured 2026-12-25)
        wait = cue_times[first_cue] - 0.6 - scene.time
        if wait > 0 and getattr(scene, "_prev_shot_group", None) is not None:
            scene.wait(wait)
    elif first_cue and hasattr(scene, "at"):
        scene.at(first_cue)
    crossfade_plate(scene, plate_mob, run_time=0.6)
    # consecutive items sharing one cue word enter together in one
    # play, so a cue never overruns into the next word
    groups = []
    for mob, kind, cue in items:
        if groups and cue is not None and groups[-1][0] == cue:
            groups[-1][1].append((mob, kind))
        else:
            groups.append((cue, [(mob, kind)]))
    for idx, (cue, group) in enumerate(groups):
        if cue and idx > 0 and hasattr(scene, "at"):
            scene.at(cue)
        cap = 1.9 if any(callable(k) for _m, k in group) else 1.1  # leave wait+crossfade room before next shot cue
        run = min(scene.dur(cue, cap=cap), cap) if cue and hasattr(scene, "dur") else 0.62
        run = max(run, 0.35)
        anims, starts = [], []
        for mob, kind in group:
            if callable(kind):
                anims.append(kind(scene))
            elif kind == "create":
                anims.append(Create(mob))
            elif kind == "grow":
                anims.append(GrowFromCenter(mob))
            elif kind in ("drop", "bar"):
                start = mob.copy()
                if kind == "drop":
                    start.shift(UP * 1.5)  # full opacity drop, no dimming
                else:
                    start.stretch_to_fit_width(0.02)
                    start.align_to(mob, RIGHT).set_y(mob.get_y())
                scene.add(start)
                starts.append((start, mob))
                anims.append(Transform(start, mob))
            elif kind == "zoom":
                anims.append(pop_in(mob, scale=0.55))
            elif kind == "rise":
                anims.append(pop_in(mob, shift=UP * 1.25))
            elif kind == "slide":
                anims.append(pop_in(mob, shift=RIGHT * 1.5))
            elif kind == "slide_l":
                anims.append(pop_in(mob, shift=LEFT * 1.5))
            elif kind == "left":
                anims.append(pop_in(mob, shift=RIGHT * 0.4))
            elif kind == "right":
                anims.append(pop_in(mob, shift=LEFT * 0.4))
            elif kind == "fade":
                anims.append(pop_in(mob))
            else:
                anims.append(pop_in(mob, shift=UP * 0.26))
        scene.play(*anims, plate_mob.animate.shift(LEFT * 0.04), run_time=run)
        for start, _mob in starts:
            scene.remove(start)
        # restore item z-order: a dropped card re-added after its face
        # would cover the face (fill opacity < 1 leaves it dim)
        for mob, _kind in group:
            scene.remove(mob)
            scene.add(mob)
    scene.wait(1.0)
    store_shot(scene, Group(plate_mob, *mobs))


# --- fixb (2026-12-19): cinematic compositing kit ---------------------
# Evaluator killed pastel rainbow / cards / recycled backdrops. New
# grammar: one real hero scene per shot, deep indigo+gold+teal (+coral
# only as warning), feathered photographic foregrounds with real depth
# and light, typography integrated into the scene, few words.
from common import FA as _FA, FA_MAP as _FA_MAP, _flatten as _flat
from manim import SVGMobject as _SVG

def plate2(name, focus=(0.5, 0.5), darken=0.82, tint=0.16,
           scrims=(("bottom", 0.62, 0.4),), flip=False, sat=1.18,
           warm=0.0, glow=None, blur=0):
    """Full-bleed real plate, rich grade + optional warm light pool.
    glow=(x_frac, y_frac, (r,g,b), alpha)."""
    img = _cover(_open(name), W, H, focus)
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(blur))
    if flip:
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
    img = ImageEnhance.Color(img).enhance(sat)
    img = ImageEnhance.Contrast(img).enhance(1.10)
    img = ImageEnhance.Brightness(img).enhance(darken)
    if warm:
        img = Image.blend(img, Image.new("RGB", img.size, (255, 166, 66)), warm)
    img = Image.blend(img, Image.new("RGB", img.size, INDIGO), tint)
    img = img.filter(ImageFilter.UnsharpMask(2.2, 68, 2))
    if glow:
        gx, gy, col, alpha = glow
        g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse(
            [W * gx - 1150, H * gy - 720, W * gx + 1150, H * gy + 720],
            fill=col + (alpha,))
        img = Image.alpha_composite(
            img.convert("RGBA"), g.filter(ImageFilter.GaussianBlur(210))).convert("RGB")
    img = _vignette(img)
    for side, a, f in scrims:
        img = _scrim(img, side, a, f)
    return _mob(img, f"fixb|plate|{name}|{focus}|{darken}|{tint}|{scrims}|{flip}|{sat}|{warm}|{glow}|{blur}")

def fg(name, width, height, focus=(0.5, 0.45), feather=0.10, darken=1.0,
       tint=0.05, flip=False, tilt=0, sat=1.12, shadow=True, blur=0):
    """Photographic foreground object: feathered edges bleeding into
    the scene (no card frame), soft drop shadow for depth."""
    px_w, px_h = 1500, max(220, round(1500 * height / width))
    img = _cover(_open(name), px_w, px_h, focus)
    if flip:
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
    img = _grade(img, darken, tint, sat=sat, con=1.07)
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(blur))
    pad = 130
    canvas = Image.new("RGBA", (px_w + pad * 2, px_h + pad * 2), (0, 0, 0, 0))
    mask = Image.new("L", (px_w, px_h), 0)
    inset = int(min(px_w, px_h) * feather)
    ImageDraw.Draw(mask).rounded_rectangle(
        [inset, inset, px_w - inset, px_h - inset], inset + 30, fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(max(8, inset // 2)))
    if shadow:
        sh = Image.new("RGBA", (px_w, px_h), (2, 0, 14, 215))
        sh.putalpha(mask.filter(ImageFilter.GaussianBlur(34)))
        canvas.alpha_composite(sh, (pad + 26, pad + 42))
    photo = img.convert("RGBA"); photo.putalpha(mask)
    canvas.alpha_composite(photo, (pad, pad))
    if tilt:
        canvas = canvas.rotate(tilt, resample=Image.BICUBIC, expand=True)
    out = GRADED / (hashlib.md5(
        f"{VER}|fg|{name}|{width}|{height}|{focus}|{feather}|{darken}|{tint}|{flip}|{tilt}|{sat}|{shadow}|{blur}".encode()
    ).hexdigest()[:14] + ".png")
    if not out.exists():
        canvas.save(out)
    mob = ImageMobject(str(out))
    mob.set_width(width * (px_w + pad * 2) / px_w)
    return mob

def glow_mob(color=(240, 180, 41), width=5.0, alpha=120):
    key = f"fixb|glow|{color}|{alpha}"
    out = GRADED / (hashlib.md5(key.encode()).hexdigest()[:14] + ".png")
    if not out.exists():
        s = 800
        img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        for r in range(s // 2, 0, -4):
            d.ellipse([s // 2 - r, s // 2 - r, s // 2 + r, s // 2 + r],
                      fill=color + (int(alpha * (1 - r / (s // 2)) ** 2),))
        img.filter(ImageFilter.GaussianBlur(36)).save(out)
    mob = ImageMobject(str(out)); mob.set_width(width); return mob

_DEEP_SECOND = {GOLD: "#8A4B00", TEAL: "#0B4F4A", CORAL: "#7A1226",
                SKY: "#123A5E", VIOLET: "#2E1065", GREEN: "#14532D",
                CLAY: "#5E2F16", CREAM: GOLD}
def deep_icon(name, color, height=0.9):
    """Multicolour support icon, saturated deep tones only (no pastel):
    primary colour over a deep shade of its own family."""
    fa = _FA_MAP.get(name)
    if fa and (_FA / f"{fa}.svg").exists():
        mob = _SVG(str(_FA / f"{fa}.svg"))
        layers = _flat(mob)
        if len(layers) >= 2:
            # helium14-F2: a secondary layer larger than the
            # primary in BOTH dims is a halo/shadow copy (archive
            # lid); left raw it peeks unevenly round the primary
            # and reads misaligned. Nest it to the primary bbox.
            # Detail secondaries (windows, dots) are smaller in
            # at least one dim and are never touched.
            halo = layers[0]
            p_w = max(l.get_right()[0] for l in layers[1:]) - \
                min(l.get_left()[0] for l in layers[1:])
            p_h = max(l.get_top()[1] for l in layers[1:]) - \
                min(l.get_bottom()[1] for l in layers[1:])
            p_c = [(max(l.get_right()[0] for l in layers[1:])
                    + min(l.get_left()[0] for l in layers[1:])) / 2,
                   (max(l.get_top()[1] for l in layers[1:])
                    + min(l.get_bottom()[1] for l in layers[1:])) / 2, 0]
            # ratio guard: a body layer (building) is far larger
            # than its detail layers and must never be nested
            if (p_w < halo.width < p_w * 1.35
                    and p_h < halo.height < p_h * 1.35):
                halo.scale([p_w * 1.02 / halo.width,
                            p_h * 1.02 / halo.height, 1])
                halo.move_to(p_c)
            layers[0].set_fill(_DEEP_SECOND.get(color, "#2E1065"), opacity=0.95).set_stroke(width=0)
            for layer in layers[1:]:
                layer.set_fill(color, opacity=1).set_stroke(width=0)
        elif layers:
            layers[0].set_fill(color, opacity=1).set_stroke(width=0)
        mob.set_height(height)
        return mob
    return icon(name, color, height)


def clean_photo(name, width, height, focus=(0.5, 0.4), border=GOLD):
    """Full photograph with a crisp clean mask: no feather bleed, no
    ghost seam; thin gold edge and a soft shadow only."""
    px_w, px_h = 1300, max(220, round(1300 * height / width))
    img = _grade(_cover(_open(name), px_w, px_h, focus), 1.0, 0.03,
                 sat=1.06, con=1.04)
    pad = 90
    canvas = Image.new("RGBA", (px_w + pad * 2, px_h + pad * 2), (0, 0, 0, 0))
    mask = Image.new("L", (px_w, px_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, px_w - 1, px_h - 1], 44, fill=255)
    sh = Image.new("RGBA", (px_w, px_h), (2, 0, 14, 200))
    sh.putalpha(mask.filter(ImageFilter.GaussianBlur(26)))
    canvas.alpha_composite(sh, (pad + 20, pad + 34))
    photo = img.convert("RGBA"); photo.putalpha(mask)
    canvas.alpha_composite(photo, (pad, pad))
    ImageDraw.Draw(canvas).rounded_rectangle(
        [pad, pad, pad + px_w - 1, pad + px_h - 1], 44,
        outline=(240, 180, 41, 255), width=7)
    out = GRADED / (hashlib.md5(
        f"{VER}|clean|{name}|{width}|{height}|{focus}".encode()).hexdigest()[:14] + ".png")
    if not out.exists():
        canvas.save(out)
    mob = ImageMobject(str(out))
    mob.set_width(width * (px_w + pad * 2) / px_w)
    return mob


def chair(width=0.8, color=TEAL, plate_text=None, squash=1.0):
    """A real chair silhouette: slatted back, cushion, legs, and an
    optional cream name plate screwed to the back."""
    h = width * 1.45 * squash
    back = RoundedRectangle(corner_radius=0.07, width=width, height=h * 0.58,
                            fill_color=color, fill_opacity=0.97, stroke_width=0)
    back.move_to([0, h * 0.21, 0])
    slats = VGroup(*[Line([x, h * 0.0, 0], [x, h * 0.42, 0], color=SHADOW,
                          stroke_width=3, stroke_opacity=0.35)
                     for x in (-width * 0.28, 0, width * 0.28)])
    cush = RoundedRectangle(corner_radius=0.06, width=width * 1.12,
                            height=h * 0.20, fill_color=color,
                            fill_opacity=0.78, stroke_width=0)
    cush.move_to([0, -h * 0.16, 0])
    legs = VGroup(Line([-width * 0.42, -h * 0.26, 0], [-width * 0.46, -h * 0.5, 0],
                       color=SHADOW, stroke_width=5),
                  Line([width * 0.42, -h * 0.26, 0], [width * 0.46, -h * 0.5, 0],
                       color=SHADOW, stroke_width=5))
    mob = VGroup(legs, back, slats, cush)
    if plate_text:
        plate_mob = RoundedRectangle(corner_radius=0.05, width=width * 0.86,
                                     height=h * 0.24, fill_color=CREAM,
                                     fill_opacity=1, stroke_color=SHADOW,
                                     stroke_width=2)
        plate_mob.move_to([0, h * 0.24, 0])
        lab = big(plate_text, size=38, color=INK, shadow=False)
        fit(lab, width * 0.72).move_to(plate_mob.get_center())
        mob.add(plate_mob, lab)
    return mob


def open_drawer(width=5.2, height=1.8, color=CORAL):
    """One archive drawer pulled open: front panel, dark interior,
    paper sheets rising out of it, handle. Counter goes on the front."""
    depth = 0.55
    front = RoundedRectangle(corner_radius=0.07, width=width, height=height,
                             fill_color=color, fill_opacity=0.96,
                             stroke_color=SHADOW, stroke_width=3)
    top = Polygon([-width / 2, height / 2, 0], [width / 2, height / 2, 0],
                  [width / 2 + depth, height / 2 + depth * 0.62, 0],
                  [-width / 2 + depth, height / 2 + depth * 0.62, 0],
                  fill_color="#1B0F30", fill_opacity=0.95, stroke_width=0)
    side = Polygon([width / 2, -height / 2, 0], [width / 2, height / 2, 0],
                   [width / 2 + depth, height / 2 + depth * 0.62, 0],
                   [width / 2 + depth, -height / 2 + depth * 0.62, 0],
                   fill_color=SHADOW, fill_opacity=0.55, stroke_width=0)
    sheets = VGroup()
    for i, dx in enumerate((-0.30, -0.05, 0.22)):
        sh = RoundedRectangle(corner_radius=0.04, width=width * 0.27,
                              height=height * 0.46, fill_color="#F6E8C8",
                              fill_opacity=1, stroke_color="#C9A86A",
                              stroke_width=2)
        sh.rotate(math.radians((-4, 2, 5)[i]))
        sh.move_to([dx * width, height / 2 + depth * 0.30, 0])
        sheets.add(sh)
    handle = RoundedRectangle(corner_radius=0.09, width=width * 0.30,
                              height=0.17, fill_opacity=0,
                              stroke_color=CREAM, stroke_width=6)
    handle.move_to([0, -height * 0.34, 0])
    return VGroup(top, sheets, side, front, handle)


def paper_tower(width=3.4, height=4.4, sheets=14):
    """A tower of stacked paper sheets, slight offsets, ruled top."""
    mob = VGroup()
    step = height / sheets
    for i in range(sheets):
        y = -height / 2 + step * (i + 0.5)
        dx = 0.07 * math.sin(i * 1.7)
        sheet = RoundedRectangle(
            corner_radius=0.04, width=width * (1 - 0.012 * i),
            height=step * 0.92,
            fill_color="#F6E8C8" if i % 2 == 0 else "#EBD9AE",
            fill_opacity=1, stroke_color="#8A7648", stroke_width=2)
        sheet.move_to([dx, y, 0])
        mob.add(sheet)
    return mob


def column_bar(width, height, color):
    """One solid comparison column with container-like segment seams."""
    bar = RoundedRectangle(corner_radius=0.06, width=width, height=height,
                           fill_color=color, fill_opacity=0.96,
                           stroke_color=SHADOW, stroke_width=3)
    mob = VGroup(bar)
    n = max(1, int(height / 0.78))
    for i in range(1, n):
        y = -height / 2 + i * height / n
        mob.add(Line([-width / 2 + 0.08, y, 0], [width / 2 - 0.08, y, 0],
                     color=SHADOW, stroke_width=3, stroke_opacity=0.30))
    return mob


def photo_strip(name, width, height, focus=(0.5, 0.5), crop=None,
                darken=0.98, tint=0.05, sat=1.05, flip=False):
    """Crisp real-photo strip (no frame): stackable container/paper layers."""
    px_w, px_h = 1400, max(160, round(1400 * height / width))
    src = _open(name)
    if crop:
        src = src.crop((round(src.width*crop[0]), round(src.height*crop[1]),
                        round(src.width*crop[2]), round(src.height*crop[3])))
    img = _cover(src, px_w, px_h, focus)
    if flip:
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
    img = _grade(img, darken, tint, sat=sat, con=1.05)
    return _mob(img, f"strip|{name}|{width}|{height}|{focus}|{crop}|{darken}|{flip}",
                width, height)


def dark_band(width, height, opacity=0.80):
    return RoundedRectangle(corner_radius=0.12, width=width, height=height,
                            fill_color="#12002B", fill_opacity=opacity,
                            stroke_width=0)


def glow_ellipse(width, height, color=(240, 180, 41), alpha=110):
    mob = glow_mob(color, width, alpha)
    mob.set_height(height)
    return mob



def plate_crop(name, crop, focus=(0.5, 0.5), darken=0.78, tint=0.20,
               scrims=(("bottom", 0.62, 0.4),), flip=False, sat=1.05,
               warm=0.0, glow=None, blur=0):
    """Full-bleed plate from a chosen crop of a licensed photo: a new
    angle of the same scene, never a pasted cutout."""
    src = _open(name)
    src = src.crop((round(src.width * crop[0]), round(src.height * crop[1]),
                    round(src.width * crop[2]), round(src.height * crop[3])))
    img = _cover(src, W, H, focus)
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(blur))
    if flip:
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
    img = ImageEnhance.Color(img).enhance(sat)
    img = ImageEnhance.Contrast(img).enhance(1.10)
    img = ImageEnhance.Brightness(img).enhance(darken)
    if warm:
        img = Image.blend(img, Image.new("RGB", img.size, (255, 166, 66)), warm)
    img = Image.blend(img, Image.new("RGB", img.size, INDIGO), tint)
    img = img.filter(ImageFilter.UnsharpMask(2.2, 68, 2))
    if glow:
        gx, gy, col, alpha = glow
        g = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse(
            [W * gx - 1150, H * gy - 720, W * gx + 1150, H * gy + 720],
            fill=col + (alpha,))
        img = Image.alpha_composite(
            img.convert("RGBA"), g.filter(ImageFilter.GaussianBlur(210))).convert("RGB")
    img = _vignette(img)
    for side, a, f in scrims:
        img = _scrim(img, side, a, f)
    return _mob(img, f"{VER}|platecrop|{name}|{crop}|{focus}|{darken}|{tint}|{scrims}|{flip}|{sat}|{warm}|{glow}|{blur}")


def pct_mark(height, color):
    """A clean drawn percent sign: two rings and a slash. Noto Kufi's
    U+066A glyph renders as square dots, so it is never typeset."""
    r = height * 0.15
    sw = max(4, height * 13)
    top = Circle(radius=r, stroke_color=color, stroke_width=sw)
    top.move_to([-height * 0.20, height * 0.32, 0])
    bot = Circle(radius=r, stroke_color=color, stroke_width=sw)
    bot.move_to([height * 0.20, -height * 0.32, 0])
    slash = Line([height * 0.30, height * 0.5, 0],
                 [-height * 0.30, -height * 0.5, 0],
                 color=color, stroke_width=sw)
    return VGroup(slash, top, bot)


def pct_num(text, size=138, color=GOLD):
    """Digits with a drawn % visually left of them, with shadow."""
    digits = bignum(text, size=size, color=color)
    mark = pct_mark(digits.height * 0.92, color)
    row = VGroup(mark, digits).arrange(RIGHT, buff=0.16)
    return row


def qmark(size=120, color=GOLD):
    """Arabic ؟ alone in Noto Naskh Arabic (mirrored), as chapter 2:
    Noto Kufi's glyph is the Latin shape."""
    return MarkupText("؟", font="Noto Naskh Arabic",
                      weight=BOLD, font_size=size, color=color)

def container_plate(darken=0.30, tint=0.38, sat=0.55, blur=4.0):
    """fix3 S34: the lifted white container itself is the canvas.
    The carrier brand is painted out with the container's own row
    colours (ribs redrawn over the paint), so no foreign brand
    text ever stands behind the figure.
    helium12-A: graded hard down into indigo calm (S31/S33
    identity) -- strong dimming, low saturation, soft blur and
    scrims on all sides; the container is place, not hero."""
    import numpy as np
    src = _open("container_lift.jpg").crop((150, 500, 5850, 3706))
    img = src.resize((W, H), Image.LANCZOS)
    x0, y0, x1, y1 = int(.085 * W), int(.425 * H), int(.862 * W), int(.735 * H)
    reg = np.asarray(img.crop((x0, y0, x1, y1))).astype(np.int16)
    r, g, b = reg[:, :, 0], reg[:, :, 1], reg[:, :, 2]
    mask = (r - g > 14) & (r - b > 14)
    # dilate the brand mask so anti-aliased letter edges go too
    m_img = Image.fromarray((mask * 255).astype("uint8"))
    mask = np.asarray(m_img.filter(ImageFilter.GaussianBlur(5))) > 24
    out = reg.copy()
    rng = np.random.default_rng(7)
    for yy in range(reg.shape[0]):
        keep = ~mask[yy]
        if keep.sum() > 20:
            fill = np.percentile(reg[yy, keep], 85, axis=0)
            n = int(mask[yy].sum())
            out[yy, mask[yy]] = fill + rng.integers(-6, 7, size=(n, 3))
    reg_img = Image.fromarray(np.clip(out, 0, 255).astype("uint8"))
    d = ImageDraw.Draw(reg_img, "RGBA")
    side_w = int(reg_img.width * 0.905)
    for i in range(30):
        x = int((i + 0.5) * side_w / 30)
        d.line([(x, 18), (x, reg_img.height - 18)],
               fill=(120, 128, 130, 52), width=5)
        d.line([(x + 4, 18), (x + 4, reg_img.height - 18)],
               fill=(255, 255, 255, 42), width=3)
    # paste only inside the container's sloped silhouette
    poly = Image.new("L", reg_img.size, 0)
    ImageDraw.Draw(poly).polygon(
        [(0, 30), (reg_img.width, 0), (reg_img.width, reg_img.height),
         (0, reg_img.height)], fill=255)
    img.paste(reg_img, (x0, y0), poly.filter(ImageFilter.GaussianBlur(2)))
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(blur))
    img = ImageEnhance.Color(img).enhance(sat)
    img = ImageEnhance.Contrast(img).enhance(1.06)
    img = ImageEnhance.Brightness(img).enhance(darken)
    img = Image.blend(img, Image.new("RGB", img.size, INDIGO), tint)
    bot = ImageEnhance.Brightness(
        img.filter(ImageFilter.GaussianBlur(12))).enhance(0.55)
    grad = Image.new("L", (1, H), 0)
    for yy in range(H):
        t = min(1.0, max(0.0, (yy / H - 0.72) / 0.12))
        grad.putpixel((0, yy), int(242 * t))
    img = Image.composite(bot, img, grad.resize((W, H)))
    img = _vignette(img)
    for side, a, f in (("top", 0.82, 0.46), ("bottom", 0.88, 0.52),
                       ("left", 0.62, 0.48), ("right", 0.62, 0.48)):
        img = _scrim(img, side, a, f)
    return _mob(img, f"helium12|container_plate|{darken}|{tint}|{sat}|{blur}")

class S31Accounts2025(Scene):
    """heliumB dec26: the unspoken 1510 «اليوم للمصارف» column is
    deleted from the screen (script untouched). The spoken 1310
    stands alone, centred, named «بسعر 2025» so it never reads as
    today's rate. Cue keys unchanged."""
    def construct(self):
        plate_mob = plate("../extra-sources/s31-dollar-bundles-pexels-john-guccione.jpg", focus=(0.5, 0.45),
                          darken=0.52, tint=0.22,
                          scrims=(("bottom", 0.78, 0.42), ("top", 0.68, 0.36),
                                  ("left", 0.6, 0.5), ("right", 0.6, 0.5)))
        label = big("سعر بيع المركزي للمصارف", size=58, color=CREAM)
        fit(label, 9.0).move_to([0.3, 3.18, 0])
        # helium8-A: «بسعر 2025» integrated directly under the title
        # as its second line (same centre, no underline, no side
        # offset), still clear of the 1,310 hero below. Script:
        # بسعر بيع المركزي للمصارف بسنة ألفين وخمسة وعشرين، ألف
        # وتلثمية وعشرة.
        # helium9-A: no repeated «سعر» -- the title already says it
        year = rtl_row(big("لعام", size=44, color=TEAL),
                       bignum("2025", size=52, color=TEAL), buff=0.24)
        # helium9-audit-B: 2.38 put the ي dots of «المركزي» on the
        # top of «2025»; dropped clear of the title, hero untouched.
        year.move_to([0.3, 2.20, 0])
        hero = bignum("1,310", size=235, color=GOLD)  # helium6-A separator
        hero.move_to([0.3, -0.12, 0])
        stamp = big("دنانير للدولار", size=60, color=CREAM)
        # helium9-audit-B: -1.92 put the hero comma's tail on the
        # top of a letter in «للدولار»; unit line dropped clear.
        stamp.move_to([0.3, -2.10, 0])
        cine(self, plate_mob,
             [(label, "grow", "s31.label"),
              (year, "up", "s31.hero"), (hero, "grow", "s31.hero"),
              (stamp, "grow", "s31.unit")])

class S32OilShare(Scene):
    """Passing shot kept, one fix: the non-oil segment is teal and its
    label sits on that segment. No headline."""
    def construct(self):
        plate_mob = plate("oilfield.jpg", focus=(0.5, 0.42), darken=0.58,
                          tint=0.14, scrims=(("bottom", 0.45, 0.30),))
        cx, cy, r = 2.75, 0.15, 2.35
        track = Circle(radius=r, stroke_color="#3A4666", stroke_width=42,
                       stroke_opacity=0.45).move_to([cx, cy, 0])
        # helium7-B: dimmed disc inside the ring so the centre
        # figures sit on calm ground, not the pumpjack silhouette.
        inner_dim = Circle(radius=r - 0.30, fill_color="#12002B",
                           fill_opacity=0.58, stroke_width=0)
        inner_dim.move_to([cx, cy, 0])
        oil_arc = Arc(radius=r, start_angle=math.pi / 2,
                      angle=-0.88 * 2 * math.pi, stroke_color=GOLD,
                      stroke_width=46)
        oil_arc.move_arc_center_to([cx, cy, 0])
        other_arc = Arc(radius=r, start_angle=math.pi / 2 - 0.88 * 2 * math.pi,
                        angle=-0.12 * 2 * math.pi, stroke_color=TEAL,
                        stroke_width=46)
        other_arc.move_arc_center_to([cx, cy, 0])
        # helium4-B: script says «حوالي ثمانية وثمانين بالمية من
        # الإيرادات» -- approximation AND denominator on screen.
        # helium6-A: ٪ and 88 were touching inside the ring --
        # separate objects with a measured gap (٪ visually left
        # of the digits, RTL row) and two size steps smaller.
        centre = VGroup(big("حوالي", size=44, color=CREAM),
                        rtl_row(bignum("88", size=116, color=GOLD),
                                bignum("%", size=104, color=GOLD),
                                buff=0.38),
                        fit(big("النفط من الإيرادات 2025", size=40,
                                color=CREAM), 3.05))
        centre.arrange(DOWN, buff=0.10).move_to([cx, cy, 0])
        # teal segment sits upper-left of the ring; label touches it
        seg = [cx + r * math.cos(math.radians(122)),
               cy + r * math.sin(math.radians(122)), 0]
        # helium11-B: ٪ inside one bignum reorders to the right
        # of the digits; separate objects, RTL: label first
        # (rightmost), then 12, then ٪ visually left of 12.
        # helium13-D: lowered well clear of the top edge and the
        # top-left logo, and set larger so it reads at phone size.
        other = rtl_row(big("غير النفط حوالي", size=60, color=TEAL),
                        bignum("12", size=88, color=TEAL),
                        bignum("%", size=78, color=TEAL), buff=0.28)
        fit(other, 5.3).move_to([-3.70, 1.82, 0])
        leader = Line([other.get_right()[0] + 0.18, 1.90, 0], seg,
                      color=TEAL, stroke_width=6)
        cine(self, plate_mob,
             [(track, "create", "s32.ring"), (inner_dim, "fade", "s32.ring"),
              (oil_arc, "create", "s32.arc"),
              (centre, "grow", "s32.centre"),
              (other_arc, "create", "s32.other_arc"),
              (leader, "create", "s32.leader"),
              (other, "right", "s32.other")])





class S33NonOilTotal(Scene):
    """helium9-A: one balanced RTL phrase -- «حوالي 15» on the same
    baseline as «تريليون دينار», nothing hanging. «غير نفطية — منها
    الكمارك» large and glowing in clear dark water below the ship,
    plate darkened/softened so no word fights the hull."""
    def construct(self):
        plate_mob = plate2("portcrane.jpg", focus=(0.5, 0.42), darken=0.36,
                           tint=0.30, sat=0.85, blur=2.2,
                           scrims=(("top", 0.80, 0.46), ("right", 0.72, 0.52),
                                   ("left", 0.72, 0.52),
                                   ("bottom", 0.86, 0.52)),
                           glow=(0.5, 0.38, (45, 212, 191), 36))
        main = rtl_row(big("حوالي", size=58, color=CREAM),
                       bignum("15", size=186, color=TEAL), buff=0.34)
        main.move_to([4.20, 1.62, 0])
        # helium11-B: 2025 leaves the top-right corner; it rides
        # above the main figure, right-aligned with it.
        year = bignum("2025", size=44, color=GOLD)
        year.next_to(main, UP, buff=0.42)
        unit = big("تريليون دينار", size=98, color=CREAM)
        fit(unit, 6.2).move_to([-2.55, 1.62, 0])
        customs = big("غير نفطية — منها الكمارك", size=66, color=GOLD)
        fit(customs, 8.2).move_to([0.2, -0.72, 0])
        customs_glow = glow_mob((240, 180, 41), width=9.5, alpha=92)
        customs_glow.move_to([0.2, -0.72, 0])
        # helium12-A: approx line a size step larger. Direction
        # verified on the still: «≈» stands visually RIGHT of the
        # digits (RTL first, the «حوالي» position, as in «حوالي
        # 15» above) -- this is the house direction to apply in
        # S106 as well; it is NOT left of the number here.
        approx = rtl_row(big("≈", size=56, color=GOLD),
                         bignum("11.5", size=94, color=GOLD),
                         big("مليار دولار", size=60, color=CREAM), buff=0.26)
        fit(approx, 7.4).move_to([0.2, -2.22, 0])
        cine(self, plate_mob,
             [(year, "fade", "s33.year"), (main, "zoom", "s33.hero"),
              (unit, "zoom", "s33.hero"),
              (customs_glow, "fade", "s33.customs"),
              (customs, "up", "s33.customs"),
              (approx, "up", "s33.approx")])

class S33bHalfOilDay(Scene):
    """helium8-A NEW shot at its spoken place (script line 21, after
    the non-oil total, before customs): «وإيراد النفط ذاك، إذا
    قسمناه على أيام السنة، يعادل تقريباً ميتين وثمانية وعشرين
    مليون دولار باليوم. فالأربعة وثمانين مليون أقل من نص يوم
    نفطي واحد». Two honest RTL bars on one scale; a dashed line
    marks نصف يوم on the 228 bar and the 84 bar ends before it.
    Numbers only from the script (84, 228).
    Cues: s33b.day «ميتين» / s33b.tax «فالأربعة» / s33b.half «نص»."""
    def construct(self):
        plate_mob = plate2("oilfield.jpg", focus=(0.5, 0.45),
                           darken=0.5, tint=0.26, sat=0.95, blur=2.5,
                           scrims=(("top", 0.72, 0.44),
                                   ("bottom", 0.74, 0.44)),
                           glow=(0.62, 0.4, (240, 180, 41), 40))
        title = big("يوم نفطي واحد", size=60, color=GOLD)
        fit(title, 6.5).move_to([0.4, 3.32, 0])
        right_x, track_w = 4.6, 8.8
        # 228 bar (full track), gold
        day_y = 1.35
        day_track = RoundedRectangle(corner_radius=0.14, width=track_w,
                                     height=0.95, fill_color="#1B0B38",
                                     fill_opacity=0.9, stroke_color=CREAM,
                                     stroke_width=3, stroke_opacity=0.65)
        day_track.move_to([right_x - track_w / 2, day_y, 0])
        day_fill = RoundedRectangle(corner_radius=0.14, width=track_w,
                                    height=0.95, fill_color=GOLD,
                                    fill_opacity=0.97, stroke_width=0)
        day_fill.move_to([right_x - track_w / 2, day_y, 0])
        # helium9-A: script says «يعادل تقريباً» -- حوالي on screen
        day_lab = rtl_row(big("حوالي", size=52, color=CREAM),
                          bignum("228", size=96, color=GOLD),
                          big("مليون دولار باليوم", size=48, color=CREAM),
                          buff=0.3)
        fit(day_lab, 8.4).move_to([0.4, 2.42, 0])
        # half-day dashed marker at the midpoint of the 228 bar
        half_x = right_x - track_w / 2
        # two segments: the line never strikes through the 84 label
        half_line = VGroup(
            DashedLine([half_x, day_y + 0.58, 0], [half_x, 0.62, 0],
                       color=CREAM, stroke_width=6, dash_length=0.16),
            DashedLine([half_x, -0.36, 0], [half_x, -1.50, 0],  # helium12-audit-1: clear of «نصف يوم»
                       color=CREAM, stroke_width=6, dash_length=0.16))
        half_lab = big("نصف يوم", size=46, color=CREAM)
        half_lab.move_to([half_x, -2.02, 0])
        # 84 bar at honest scale (84/228 of the track), sky
        tax_y = -0.85
        tax_w = track_w * 84 / 228
        tax_track = RoundedRectangle(corner_radius=0.14, width=track_w,
                                     height=0.95, fill_color="#1B0B38",
                                     fill_opacity=0.9, stroke_color=CREAM,
                                     stroke_width=3, stroke_opacity=0.65)
        tax_track.move_to([right_x - track_w / 2, tax_y, 0])
        tax_fill = RoundedRectangle(corner_radius=0.14, width=tax_w,
                                    height=0.95, fill_color=SKY,
                                    fill_opacity=0.98, stroke_color=CREAM,
                                    stroke_width=3, stroke_opacity=0.9)
        tax_fill.move_to([right_x - tax_w / 2, tax_y, 0])
        tax_lab = rtl_row(bignum("84", size=96, color=SKY),
                          big("مليون — أقل من نصف يوم نفطي", size=48,
                              color=CREAM), buff=0.3)
        fit(tax_lab, 8.5).move_to([0.4, 0.12, 0])
        cine(self, plate_mob,
             [(title, "grow", "s33b.day"),
              (day_lab, "grow", "s33b.day"),
              (Group(day_track, day_fill), "bar", "s33b.day"),
              (tax_lab, "grow", "s33b.tax"),
              (Group(tax_track, tax_fill), "bar", "s33b.tax"),
              (half_line, "create", "s33b.half"),
              (half_lab, "grow", "s33b.half")])


class S34CustomsAlone(Scene):
    """helium12-A radical redesign: the bright daylight container
    with white sticker rectangles is gone. Same identity as S31/
    S33 -- a real customs plate dimmed hard into indigo calm, one
    gold hero line «2.4–2.6 تريليون دينار» on a single baseline
    with no backing rectangle at all, «الكمارك وحدها 2025» above,
    the reported-figures tag and «أكثر من 1.8 مليار دولار» below.
    Cue keys unchanged: cables/box/hero/approx/quay_gold/quay_rest.
    """
    def construct(self):
        # brand painted out inside container_plate, then dimmed
        # hard -- never the raw plate (foreign brand text showed
        # behind the hero line on the first helium12-A render)
        plate_mob = container_plate()
        label = big("الكمارك وحدها", size=64, color=GOLD)
        year = bignum("2025", size=56, color=CREAM)
        head = rtl_row(label, year, buff=0.34)
        fit(head, 7.5).move_to([0.35, 3.12, 0])
        # one elegant visual line: range right, unit left, shared
        # baseline, nothing behind either -- the dimmed plate and
        # a soft gold halo carry the contrast (S31/S33 identity).
        hero = bignum("2.4–2.6", size=210, color=GOLD)
        unit = big("تريليون دينار", size=92, color=CREAM)
        line = rtl_row(hero, unit, buff=0.44, aligned_edge=DOWN)
        fit(line, 11.6).move_to([0.35, 0.62, 0])
        hero_glow = glow_mob((240, 180, 41), width=10.5, alpha=88)
        hero_glow.move_to([0.35, 0.62, 0])
        rail = Line([-4.15, -0.62, 0], [4.85, -0.62, 0], color=GOLD,
                    stroke_width=6, stroke_opacity=0.9)
        # the 2.4-2.6 range is reported figures that differ
        # between reports (helium11-B) -- kept, a size step up.
        tag_t = big("أرقام منقولة متباينة", size=42, color=GOLD)
        tag_bg = RoundedRectangle(
            corner_radius=0.30, width=tag_t.width + 0.72,
            height=tag_t.height + 0.30, fill_color="#12002B",
            fill_opacity=0.90, stroke_color=GOLD, stroke_width=2.5,
            stroke_opacity=0.80).move_to([0.35, -1.42, 0])
        tag_t.move_to(tag_bg.get_center())
        tag = Group(tag_bg, tag_t)
        approx = rtl_row(big("أكثر من", size=54, color=CREAM),
                         bignum("1.8", size=88, color=GOLD),
                         big("مليار دولار", size=54, color=CREAM), buff=0.28)
        fit(approx, 8.5).move_to([0.35, -2.62, 0])
        cine(self, plate_mob,
             [(label, "right", "s34.cables"),
              (hero_glow, "fade", "s34.box"),
              (hero, "zoom", "s34.box"),
              (tag, "fade", "s34.box"),
              (unit, "up", "s34.hero"),
              (approx, "up", "s34.approx"),
              (rail, "create", "s34.quay_gold"),
              (year, "fade", "s34.quay_rest")])


class S35FarFromSecond(Scene):
    """HeliumB dec26-E: unified with the new script (G14) -- the
    saving and the tax are NEVER added. Three columns on one
    baseline at honest scale, RTL: customs 2025 (more than 1800)
    tallest at the right, then the assumed saving 150 alone, then
    the tax 84 alone, each labelled above its own column.
    Cues: نقارن/التوفير/وضريبة/بعيد/كمارك/فوگ."""
    def construct(self):
        plate_mob = plate2("terminal_cranes.jpg", focus=(0.5, 0.45),
                           darken=0.52, tint=0.32, sat=0.62, blur=3.5,
                           scrims=(("top", 0.68, 0.42), ("bottom", 0.66, 0.40)),
                           glow=(0.72, 0.35, (240, 180, 41), 38))
        base_y, tower_h = -2.85, 4.60
        title = fit(big("كل واحد وحده", size=72, color=CREAM),
                    5.0).move_to([-2.55, 3.0, 0])  # clear of the logo
        # customs tower, right
        tower = VGroup()
        layer_colors = ["#8A5A00", "#A87408", "#C48A10", "#D99A1C",
                        "#E8AA28", "#F0B429", "#F5C04A", "#FFCE66"]
        for i, color in enumerate(layer_colors):
            layer = container(width=1.85, height=tower_h / 8, color=color)
            layer.move_to([4.55, base_y + tower_h * (i + 0.5) / 8, 0])
            tower.add(layer)
        tall_lab = VGroup(
            big("كمارك 2025", size=44, color=GOLD),
            rtl_row(big("أكثر من", size=42, color=CREAM),
                    bignum("1,800", size=96, color=GOLD),  # helium6-A
                    big("مليون دولار", size=42, color=CREAM), buff=0.24))
        tall_lab.arrange(DOWN, buff=0.08)
        fit(tall_lab, 4.85).move_to([3.70, 2.82, 0])
        clamp_safe(tall_lab)  # «أكثر من» off the right edge
        baseline = Line([-6.55, base_y, 0], [6.55, base_y, 0], color=CREAM,
                        stroke_width=7)
        # the two small columns, each alone, honest heights.
        # helium8-A: the 84 column was an invisible sliver and no
        # label was tied to its column -- columns are wider, the
        # 84 column carries a bright cream frame + glow so its
        # honest height still reads, and every label gets a leader
        # line down to its own column top.
        def small(value, label, sub, color, x, lab_y=-0.92):
            h = tower_h * value / 1800
            col = container(width=2.15, height=h, color=color)
            col.move_to([x, base_y + h / 2, 0])
            frame = RoundedRectangle(corner_radius=0.06, width=2.27,
                                     height=h + 0.14, fill_opacity=0,
                                     stroke_color=CREAM, stroke_width=5,
                                     stroke_opacity=0.95)
            frame.move_to([x, base_y + h / 2, 0])
            col_grp = Group(col, frame)
            # helium12-A: the 150/84 labels a clear size step up
            # (value, unit, title and sub alike); the block rides
            # a little higher so its leader still breathes.
            lab = VGroup(
                big(label, size=54, color=color),
                rtl_row(bignum(str(value), size=122, color=color),
                        big("مليون دولار", size=48, color=CREAM), buff=0.24),
                big(sub, size=42, color=CREAM))
            lab.arrange(DOWN, buff=0.10)
            # helium14-F2: narrower block, then measured clear
            # of the gold tower (right) and the safe edge (left)
            # instead of centred on the column by guess.
            fit(lab, 3.95).move_to([x, lab_y, 0])
            clear_of(lab, tower, gap=0.55, side=LEFT)
            clamp_safe(lab)
            lx = min(max(x, lab.get_left()[0] + 0.35),
                     lab.get_right()[0] - 0.35)
            leader = Line([lx, lab.get_bottom()[1] - 0.12, 0],
                          [x, base_y + h + 0.10, 0], color=color,
                          stroke_width=6, stroke_opacity=0.95)
            tip = Dot([x, base_y + h + 0.10, 0], radius=0.09, color=color)
            return col_grp, Group(lab, leader, tip)
        # helium7-B: script labels -- the saving is REPORTED with
        # no duration and no published methodology; the tax is a
        # hypothetical scenario, not a collection forecast.
        # helium14-D: the 150/84 label blocks were touching --
        # spread the columns apart (0.75/-3.75 -> 1.25/-4.35)
        # and stagger the labels (saving raised, tax lowered).
        saving, saving_lab = small(150, "توفير منقول",
                                   "بلا مدة ولا منهجية منشورة", TEAL, 1.08,
                                   lab_y=-0.62)
        tax, tax_lab = small(84, "ضريبة سيناريو افتراضي",
                             "مو توقع تحصيل", SKY, -4.35, lab_y=-1.18)
        tower_leader = Line([4.55, tall_lab.get_bottom()[1] - 0.10, 0],
                            [4.55, base_y + tower_h + 0.08, 0], color=GOLD,
                            stroke_width=6, stroke_opacity=0.95)
        tall_lab = Group(tall_lab, tower_leader,
                         Dot([4.55, base_y + tower_h + 0.08, 0],
                             radius=0.09, color=GOLD))
        cine(self, plate_mob,
             [(title, "grow", "s35.title"),
              (saving, "rise", "s35.saving"),
              (saving_lab, "grow", "s35.saving"),
              (tax, "rise", "s35.tax"),
              (tax_lab, "grow", "s35.tax"),
              (baseline, "create", "s35.baseline"),
              (tower, "rise", "s35.tower"),
              (tall_lab, "grow", "s35.tower_lab")])

class S36WhyMinistry(Scene):
    """helium8-B: a real visual hero, not a text card. ONE
    sentence -- «خلصنا الحساب: العائد ممكن ومفيد، بس ما يوصل
    للثانية بعد النفط بالتعريف الضيق» -- as a ranking the eye
    reads without sound: a tall gold oil tower ranked 1 (right,
    first in RTL), a short teal digital-revenue column with a
    phone on top that visibly stops far below a dashed coral
    «الثانية» line, the gap arrowed.
    Elements enter in spoken order on their cue words."""
    def construct(self):
        plate_mob = plate2("oilfield.jpg", focus=(0.5, 0.42),
                           darken=0.44, tint=0.34, sat=0.72, blur=3.0,
                           scrims=(("top", 0.78, 0.42),
                                   ("bottom", 0.80, 0.44),
                                   ("left", 0.55, 0.45)),
                           glow=(0.78, 0.40, (240, 180, 41), 40))
        base_y = -2.55
        title = big("خلصنا الحساب", size=76, color=GOLD)
        fit(title, 6.0).move_to([0.35, 3.18, 0])
        baseline = Line([-6.45, base_y, 0], [6.45, base_y, 0],
                        color=CREAM, stroke_width=7)
        # oil: four stacked gold containers, ranked 1
        oil = VGroup()
        for i, color in enumerate(("#A87408", "#C48A10",
                                   "#E8AA28", "#FFCE66")):
            layer = container(width=2.35, height=1.02, color=color)
            layer.move_to([4.55, base_y + 1.02 * (i + 0.5), 0])
            oil.add(layer)
        # helium9-A: «النفط (الأول)», never a bare ranking digit
        oil_lab = rtl_row(big("النفط", size=66, color=GOLD),
                          big("(الأول)", size=56, color=GOLD), buff=0.28)
        fit(oil_lab, 3.6).move_to([4.55, 2.12, 0])
        # digital revenue: a short teal column, phone on top
        # helium10-A: revenue column thinned (was ~1/3 of the oil
        # tower, implying a share the numbers never claim) and
        # labelled illustrative below.
        digital = VGroup()
        for i, color in enumerate(("#0B6E63", "#14B8A6")):
            layer = container(width=2.05, height=0.40, color=color)
            layer.move_to([0.85, base_y + 0.40 * (i + 0.5), 0])
            digital.add(layer)
        phone = deep_icon("phone-fill", TEAL, height=1.25)
        phone.move_to([0.85, -1.08, 0])
        scale_note_text = big("رسم توضيحي — مو بمقياس", size=34, color=CREAM)
        scale_note_box = RoundedRectangle(
            corner_radius=0.28, width=scale_note_text.width + 0.64,
            height=0.66, fill_color="#140A33", fill_opacity=0.92,
            stroke_color=TEAL, stroke_width=3)
        scale_note = VGroup(scale_note_box, scale_note_text)
        scale_note.move_to([0.85, -3.28, 0])
        useful = VGroup(big("العائد", size=58, color=TEAL),
                        big("ممكن ومفيد", size=58, color=TEAL))
        useful.arrange(DOWN, buff=0.10)
        fit(useful, 3.4).move_to([0.85, 1.28, 0])
        # the second-place line it never reaches, gap arrowed
        second_line = DashedLine([-1.75, 0.42, 0], [3.05, 0.42, 0],
                                 color=CORAL, stroke_width=7,
                                 dash_length=0.22)
        gap = Arrow([2.15, -1.62, 0], [2.15, 0.34, 0], color=CORAL,
                    stroke_width=9, buff=0,
                    max_tip_length_to_length_ratio=0.30)
        verdict = VGroup(big("بس مو الثانية", size=72, color=CORAL),
                         big("بعد النفط", size=72, color=CORAL))
        verdict.arrange(DOWN, buff=0.14)
        fit(verdict, 4.3).move_to([-4.05, 0.72, 0])
        narrow = big("بالتعريف الضيق", size=54, color=CREAM)
        fit(narrow, 4.0).move_to([-4.05, -0.92, 0])
        cine(self, plate_mob,
             [(title, "zoom", "s36.promise"),
              (baseline, "create", "s36.promise"),
              (digital, "rise", "s36.useful"),
              (phone, "grow", "s36.useful"),
              (useful, "up", "s36.useful"),
              (scale_note, "up", "s36.useful"),
              (second_line, "create", "s36.second"),
              (gap, "create", "s36.second"),
              (verdict, "up", "s36.second"),
              (oil, "rise", "s36.second"),
              (oil_lab, "grow", "s36.second"),
              (narrow, "up", "s36.narrow")])
