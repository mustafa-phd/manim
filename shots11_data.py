"""Chapter 11 (S87-S92, sensitive data) — approved visual language of
chapter 1 generalised 2026-12-19: full-bleed real media graded in PIL
(depth, indigo light, scrims), varied grammar per shot, no section chip,
no sources footer, few words, transparent logo top-left, RTL, few
multicolour duotone icons as support only.

This module also carries the shared plate/animation helpers for chapters
12-14 (shots12/13/14 import from here) so the language stays one system.
Animation is word-cued: every step below is tied to a literal narration
word in build/cues-ch11_14.md; provisional holds here are replaced by ASR
word stamps at the sync stage (absolute sync, never summed durations).
"""
import hashlib
import math
from pathlib import Path

from manim import (BOLD, DOWN, LEFT, RIGHT, UP, AnimationGroup, Arc, Circle, DashedLine,
                   Create, DecimalNumber, Dot, FadeIn, FadeOut, Group,
                   ImageMobject, LaggedStart, Line, MarkupText, Rectangle, Rotate, RoundedRectangle,
                   Scene, Text, Transform, VGroup, Write)
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

from arabic_text import ar, shift_glyph_subpath, write_rtl, pop_in
from common import (CORAL, GOLD, GREEN, SKY, TEAL, VIOLET, crossfade_plate,
                    ensure_logo, header, headline, icon, num, rtl_row,
                    store_shot)
from shots09_science import badge_clear, label_plate
from theme import C

CREAM = "#FFF3D6"
SHADOW = "#0A0018"
INDIGO = (18, 0, 43)

ASSETS = Path(__file__).resolve().parent / "assets" / "real" / "ch11_14"
PLATES = ASSETS / "plates"
PLATES.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------- plates
def _open(name):
    path = ASSETS / name
    if not path.exists():
        from media_selector import ensure_asset
        ensure_asset(f"ch11_14/{name}", fetch_remote=False)
    return Image.open(path).convert("RGB")


def _cover(img, w, h, focal=(0.5, 0.5)):
    """Cover-crop to w x h keeping the focal point in frame."""
    scale = max(w / img.width, h / img.height)
    nw, nh = round(img.width * scale), round(img.height * scale)
    img = img.resize((nw, nh), Image.LANCZOS)
    x = min(max(round(focal[0] * nw - w / 2), 0), nw - w)
    y = min(max(round(focal[1] * nh - h / 2), 0), nh - h)
    return img.crop((x, y, x + w, y + h))


def _grade(img, darken=0.55, tint=0.35, sat=1.15, con=1.08):
    img = ImageEnhance.Color(img).enhance(sat)
    img = ImageEnhance.Contrast(img).enhance(con)
    img = ImageEnhance.Brightness(img).enhance(darken)
    return Image.blend(img, Image.new("RGB", img.size, INDIGO), tint)


def _vignette(img, strength=0.5):
    w, h = img.size
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).ellipse([-w * 0.25, -h * 0.35, w * 1.25, h * 1.35], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(w // 8))
    dark = Image.new("RGB", (w, h), (6, 0, 18))
    return Image.composite(img, Image.blend(img, dark, strength), mask)


def _scrim(img, side, strength, frac):
    w, h = img.size
    if side in ("left", "right"):
        grad = Image.new("L", (w, 1), 0)
        for x in range(w):
            t = x / w
            a = max(0.0, (frac - t) / frac) if side == "left" else max(0.0, (t - (1 - frac)) / frac)
            grad.putpixel((x, 0), int(255 * strength * a * a))
        grad = grad.resize((w, h))
    else:
        grad = Image.new("L", (1, h), 0)
        for y in range(h):
            t = y / h
            a = max(0.0, (t - (1 - frac)) / frac) if side == "bottom" else max(0.0, (frac - t) / frac)
            grad.putpixel((0, y), int(255 * strength * a * a))
        grad = grad.resize((w, h))
    return Image.composite(Image.new("RGB", (w, h), (8, 0, 24)), img, grad)


def _finish(img, scrims):
    img = _vignette(img)
    for side, s, f in scrims:
        img = _scrim(img, side, s, f)
    return img


def _plate_mob(img, key):
    out = PLATES / f"{key}.jpg"
    if not out.exists():
        img.save(out, quality=93)
    mob = ImageMobject(str(out))
    mob.set_width(14.222).set_height(8.0)
    mob.set_z_index(-10)
    return mob


def _key(*parts):
    return hashlib.md5(repr(parts).encode()).hexdigest()[:12]


def plate(name, darken=0.55, tint=0.35, scrims=(("bottom", 0.9, 0.55), ("top", 0.6, 0.38)),
          focal=(0.5, 0.5), sat=1.15, blur=0, zoom=1.0):
    """Full-bleed graded real-photo plate, 2560x1440 cache.
    zoom>1 crops closer around focal before covering (fix2 2026-12-19)."""
    key = f"{Path(name).stem}_{_key(name, darken, tint, scrims, focal, sat, blur, zoom)}"
    if (PLATES / f"{key}.jpg").exists():
        return _plate_mob(None, key)
    src = _open(name)
    if zoom > 1.0:
        cw, ch = int(src.width / zoom), int(src.height / zoom)
        x = min(max(round(focal[0] * src.width - cw / 2), 0), src.width - cw)
        y = min(max(round(focal[1] * src.height - ch / 2), 0), src.height - ch)
        src = src.crop((x, y, x + cw, y + ch))
    img = _grade(_cover(src, 2560, 1440, focal), darken, tint, sat=sat)
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(blur))
    return _plate_mob(_finish(img, scrims), key)


def split_plate(right_name, left_name, darken=0.62, tint=0.3, seam=0.5,
                right_focal=(0.5, 0.5), left_focal=(0.5, 0.5),
                right_dark=None, left_dark=None, blur=0):
    """Two real photos fused full-bleed, soft vertical seam (RTL: first
    photo on the right)."""
    key = f"split_{Path(right_name).stem}_{Path(left_name).stem}_{_key(darken, tint, seam, right_focal, left_focal, right_dark, left_dark, blur)}"
    if (PLATES / f"{key}.jpg").exists():
        return _plate_mob(None, key)
    w, h = 2560, 1440
    r = _grade(_cover(_open(right_name), w, h, right_focal),
               right_dark if right_dark is not None else darken, tint)
    l = _grade(_cover(_open(left_name), w, h, left_focal),
               left_dark if left_dark is not None else darken, tint)
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rectangle([int(w * seam), 0, w, h], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(70))
    img = Image.composite(r, l, mask)
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(blur))
    img = _finish(img, (("top", 0.75, 0.4), ("bottom", 0.82, 0.45)))
    return _plate_mob(img, key)


def side_plate(name, side="right", frac=0.58, darken=0.72, tint=0.3,
               focal=(0.5, 0.5), blur=0):
    """Real photo bleeding in from one side over deep indigo, gradient
    mask, clean type space on the other side."""
    key = f"side_{Path(name).stem}_{_key(side, frac, darken, tint, focal, blur)}"
    if (PLATES / f"{key}.jpg").exists():
        return _plate_mob(None, key)
    w, h = 2560, 1440
    base = Image.new("RGB", (w, h), (14, 1, 36))
    bd = ImageDraw.Draw(base)
    for x in range(w):
        t = x / w
        bd.line([x, 0, x, h], fill=(int(13 + 20 * t), int(1 + 7 * t), int(34 + 30 * t)))
    pw = int(w * frac)
    ph = _grade(_cover(_open(name), pw, h, focal), darken, tint, sat=1.18)
    if blur:
        ph = ph.filter(ImageFilter.GaussianBlur(blur))
    mask = Image.new("L", (pw, h), 0)
    md = ImageDraw.Draw(mask)
    for x in range(pw):
        t = x / pw
        a = min(1.0, t / 0.38) if side == "right" else min(1.0, (1 - t) / 0.38)
        md.line([x, 0, x, h], fill=int(255 * a * a))
    mask = mask.filter(ImageFilter.GaussianBlur(24))
    base.paste(ph, (w - pw if side == "right" else 0, 0), mask)
    img = _finish(base, (("bottom", 0.7, 0.4), ("top", 0.55, 0.34)))
    return _plate_mob(img, key)


def strip_plate(names, darken=0.66, tint=0.3):
    """N real photos as fused vertical strips (triptych grammar)."""
    key = f"strips_{_key(names, darken, tint)}"
    if (PLATES / f"{key}.jpg").exists():
        return _plate_mob(None, key)
    w, h = 2560, 1440
    img = Image.new("RGB", (w, h), INDIGO)
    n = len(names)
    for i, name in enumerate(names):  # names[0] rightmost (RTL)
        sw = w // n + 160
        strip = _grade(_cover(_open(name), sw, h), darken, tint)
        x = w - (i + 1) * (w // n) - 80
        mask = Image.new("L", (sw, h), 0)
        md = ImageDraw.Draw(mask)
        for xx in range(sw):
            a = min(1.0, xx / 90, (sw - xx) / 90)
            md.line([xx, 0, xx, h], fill=int(255 * max(0.0, a)))
        img.paste(strip, (x, 0), mask.filter(ImageFilter.GaussianBlur(18)))
    img = _finish(img, (("top", 0.8, 0.42), ("bottom", 0.85, 0.48)))
    return _plate_mob(img, key)


def glow(color=(240, 180, 41), width=6.0, alpha=110):
    key = f"glow_{color[0]}_{color[1]}_{color[2]}_{alpha}"
    out = PLATES / f"{key}.png"
    if not out.exists():
        s = 900
        img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        for r in range(s // 2, 0, -4):
            a = int(alpha * (1 - r / (s // 2)) ** 2)
            d.ellipse([s // 2 - r, s // 2 - r, s // 2 + r, s // 2 + r], fill=color + (a,))
        img.filter(ImageFilter.GaussianBlur(40)).save(out)
    mob = ImageMobject(str(out))
    mob.set_width(width)
    mob.set_z_index(-5)
    return mob


# ------------------------------------------------- radical fix helpers
def photo_card(name, width, height, focal=(0.5, 0.5), darken=0.92,
               tint=0.12, border=CREAM, sat=1.18):
    """Real photo as a framed hero panel (sharp, vivid, depth shadow).
    name may point across assets/real subfolders, e.g. ../ch08_10/bank.jpg"""
    key = f"card_{Path(name).stem}_{_key(name, width, height, focal, darken, tint, sat)}"
    out = PLATES / f"{key}.jpg"
    if not out.exists():
        img = _grade(_cover(_open(name), round(width * 220), round(height * 220),
                            focal), darken, tint, sat=sat)
        img.save(out, quality=93)
    mob = ImageMobject(str(out))
    mob.set_width(width).set_height(height)
    frame = Rectangle(width=width, height=height, stroke_color=border,
                      stroke_width=3, stroke_opacity=0.85)
    shadow = Rectangle(width=width, height=height, fill_color="#050010",
                       fill_opacity=0.55, stroke_width=0)
    shadow.shift([0.09, -0.09, 0])
    return Group(shadow, mob, frame)


def _app_screen():
    """Real hand-held phone with its screen darkened to a deep glossy
    indigo (fix2 2026-12-19: drawn app tiles rejected as cheap; no fake
    UI at all — duotone icons around the phone carry the services)."""
    key = "dark_phone_v4"
    out = PLATES / f"{key}.jpg"
    if out.exists():
        return Image.open(out).convert("RGB")
    ui = Image.new("RGB", (720, 1280), (10, 2, 32))
    d = ImageDraw.Draw(ui)
    for y in range(1280):  # vertical indigo gradient, lighter at top
        d.line([0, y, 720, y], fill=(int(26 - 14 * y / 1280),
                                     int(8 - 5 * y / 1280),
                                     int(64 - 30 * y / 1280)))
    sheen = Image.new("RGBA", (720, 1280), (0, 0, 0, 0))
    ImageDraw.Draw(sheen).polygon([(0, 0), (430, 0), (120, 1280), (0, 1280)],
                                  fill=(120, 200, 220, 46))
    ui = Image.alpha_composite(ui.convert("RGBA"),
                               sheen.filter(ImageFilter.GaussianBlur(60))
                               ).convert("RGB")
    base = _open("phone_blank.jpg")
    quad = [(1605, 815), (2350, 950), (1975, 2170), (1215, 1985)]
    import numpy as np
    src = [(0, 0), (720, 0), (720, 1280), (0, 1280)]
    A = []
    for (x, y), (u, v) in zip(quad, src):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y])
    coeff = np.linalg.solve(np.array(A, float),
                            np.array([c for uv in src for c in uv], float))
    warped = ui.transform(base.size, Image.PERSPECTIVE, coeff,
                          Image.BICUBIC)
    mask = Image.new("L", base.size, 0)
    ImageDraw.Draw(mask).polygon(quad, fill=255)
    base.paste(warped, (0, 0), mask.filter(ImageFilter.GaussianBlur(3)))
    base.save(out, quality=93)
    return base


def app_phone_plate():
    """Side plate: app-alive phone bleeding from the right, indigo left."""
    key = "dark_phone_side_v4"
    if (PLATES / f"{key}.jpg").exists():
        return _plate_mob(None, key)
    w, h = 2560, 1440
    base = Image.new("RGB", (w, h), (14, 1, 36))
    bd = ImageDraw.Draw(base)
    for x in range(w):
        t = x / w
        bd.line([x, 0, x, h], fill=(int(13 + 20 * t), int(1 + 7 * t),
                                    int(34 + 30 * t)))
    pw = int(w * 0.60)
    ph = _grade(_cover(_app_screen(), pw, h, (0.46, 0.5)), 0.86, 0.16,
                sat=1.15)
    mask = Image.new("L", (pw, h), 0)
    md = ImageDraw.Draw(mask)
    for x in range(pw):
        a = min(1.0, (x / pw) / 0.34)
        md.line([x, 0, x, h], fill=int(255 * a * a))
    base.paste(ph, (w - pw, 0), mask.filter(ImageFilter.GaussianBlur(24)))
    return _plate_mob(_finish(base, (("bottom", 0.62, 0.38),
                                     ("top", 0.55, 0.34))), key)


def iraq_pass_phone_plate():
    """Fix3 2026-12-25 (S90): same real hand/phone and ONE clean
    «عراق باس» app, but the screen quad now covers the measured
    white screen corners (no white sliver at the top) and the whole
    photograph is rotated +12 degrees so the phone stands upright
    with correct perspective. Phone bleeds from the right."""
    key = "iraq_pass_phone_side_v3"
    if (PLATES / f"{key}.jpg").exists():
        return _plate_mob(None, key)
    from PIL import ImageFont
    ui = Image.new("RGB", (720, 1280), (13, 2, 40))
    d = ImageDraw.Draw(ui)
    for y in range(1280):
        d.line([0, y, 720, y], fill=(int(24 - 11 * y / 1280),
                                     int(6 - 4 * y / 1280),
                                     int(62 - 24 * y / 1280)))
    d.rounded_rectangle([205, 285, 515, 595], 72, fill=(45, 212, 191))
    # white shield + check inside the tile
    cx, cy = 360, 440
    shield = [(cx - 88, cy - 105), (cx + 88, cy - 105), (cx + 88, cy + 10),
              (cx, cy + 118), (cx - 88, cy + 10)]
    d.polygon(shield, fill=(255, 255, 255))
    d.line([(cx - 48, cy - 2), (cx - 14, cy + 36), (cx + 54, cy - 52)],
           fill=(13, 90, 80), width=26, joint="curve")
    font = ImageFont.truetype(
        "/usr/share/fonts/truetype/noto/NotoKufiArabic-Bold.ttf", 96)
    d.text((360, 735), "عراق باس", font=font, fill=(255, 243, 214),
           anchor="mm", direction="rtl", language="ar")
    for i, col in enumerate([(45, 212, 191), (240, 180, 41),
                             (251, 113, 133)]):
        x = 360 + (i - 1) * 64
        d.ellipse([x - 13, 905, x + 13, 931], fill=col)
    base = _open("phone_blank.jpg")
    # measured white-screen corners, expanded ~12px so no white
    # sliver survives at the top edge (fix3)
    quad = [(1608, 798), (2327, 948), (1995, 2192), (1248, 2012)]
    import numpy as np
    src = [(0, 0), (720, 0), (720, 1280), (0, 1280)]
    A = []
    for (x, y), (u, v) in zip(quad, src):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y])
    coeff = np.linalg.solve(np.array(A, float),
                            np.array([c for uv in src for c in uv], float))
    warped = ui.transform(base.size, Image.PERSPECTIVE, coeff,
                          Image.BICUBIC)
    mask = Image.new("L", base.size, 0)
    ImageDraw.Draw(mask).polygon(quad, fill=255)
    base.paste(warped, (0, 0), mask.filter(ImageFilter.GaussianBlur(3)))
    # straighten: the photographed phone leans 12 degrees; rotate
    # the whole frame so it stands upright, then crop to the phone
    base = base.rotate(12, resample=Image.BICUBIC, expand=False,
                       fillcolor=(158, 158, 158))
    base = base.crop((760, 120, 3160, 2760))
    w, h = 2560, 1440
    out = Image.new("RGB", (w, h), (14, 1, 36))
    bd = ImageDraw.Draw(out)
    for x in range(w):
        t = x / w
        bd.line([x, 0, x, h], fill=(int(13 + 20 * t), int(1 + 7 * t),
                                    int(34 + 30 * t)))
    pw = int(w * 0.56)
    ph = _grade(_cover(base, pw, h, (0.46, 0.5)), 0.84, 0.2, sat=1.12)
    m = Image.new("L", (pw, h), 0)
    md = ImageDraw.Draw(m)
    for x in range(pw):
        a = min(1.0, (x / pw) / 0.34)
        md.line([x, 0, x, h], fill=int(255 * a * a))
    out.paste(ph, (w - pw, 0), m.filter(ImageFilter.GaussianBlur(24)))
    return _plate_mob(_finish(out, (("bottom", 0.62, 0.38),
                                    ("top", 0.55, 0.34))), key)



def calendar_card(month, accent=GOLD, highlight=None, width=4.7,
                  first_weekday=5, days=31):
    """Crisp designed month card (the real calendar photo is a 2007
    English wall calendar: sharp would be wrong, blurred was rejected).
    HeliumB 2026-12-26: a REAL calendar -- weekday header RTL
    (Sunday rightmost), 1 Jan 2027 falls on Friday (first_weekday=5
    counting Sunday=0), every number centred in its own ruled cell
    so no column drifts. Returns (card, marker)."""
    h = width * 1.24
    card = RoundedRectangle(corner_radius=0.16, width=width, height=h,
                            fill_color="#FFF6E0", fill_opacity=1,
                            stroke_color=accent, stroke_width=5)
    band = Rectangle(width=width, height=h * 0.16, fill_color=accent,
                     fill_opacity=1, stroke_width=0)
    band.align_to(card, UP).set_x(card.get_x())
    title = ar(month, size=52, color="#1A0B3D")
    fit(title, width - 0.7).move_to(band.get_center())
    parts = [card, band, title]
    grid_top = card.get_top()[1] - h * 0.16
    grid_h = h * 0.84 - 0.24
    cw = (width - 0.36) / 7
    rows = 7  # weekday header + up to 6 week rows
    ch = grid_h / rows
    x_right = card.get_right()[0] - 0.18
    def cell(c, r):
        return (x_right - cw * (c + 0.5), grid_top - ch * (r + 0.5) - 0.06)
    # ruled grid, symmetric margins both sides
    for c in range(8):
        x = x_right - cw * c
        parts.append(Line([x, grid_top - 0.06, 0],
                          [x, grid_top - 0.06 - ch * rows, 0],
                          color="#D8C9A3", stroke_width=2,
                          stroke_opacity=0.8))
    for r in range(rows + 1):
        y = grid_top - 0.06 - ch * r
        parts.append(Line([x_right - cw * 7, y, 0], [x_right, y, 0],
                          color="#D8C9A3", stroke_width=2,
                          stroke_opacity=0.8))
    for c, name in enumerate(["أحد", "اثنين", "ثلاثاء", "أربعاء",
                              "خميس", "جمعة", "سبت"]):
        lab = ar(name, size=23, color="#7A5A10")
        fit(lab, cw - 0.06).move_to([*cell(c, 0), 0])
        parts.append(lab)
    marker = None
    for day in range(1, days + 1):
        idx = first_weekday + day - 1
        r, c = divmod(idx, 7)
        x, y = cell(c, r + 1)
        n = num(str(day), size=27, color="#3A2A5A")
        n.move_to([x, y, 0])
        parts.append(n)
        if highlight == day:
            marker = Circle(radius=min(cw, ch) * 0.54, stroke_color=CORAL,
                            stroke_width=9).move_to([x, y, 0])
    if marker is None:
        marker = big("؟", size=210, color=CORAL)
        marker.move_to([card.get_x(), card.get_y() - h * 0.13, 0])
    return VGroup(*parts), marker


def subscribe_pill(text="اشتركوا", width=4.4):
    """Unmistakable subscribe element: red pill, bell, white word."""
    pill = RoundedRectangle(corner_radius=0.42, width=width, height=1.05,
                            fill_color="#E62117", fill_opacity=1,
                            stroke_color=CREAM, stroke_width=3)
    bell = icon("bell-fill", "#FFFFFF", 0.62)
    word = big(text, size=58, color="#FFFFFF")
    inner = rtl_row(bell, word, buff=0.32)
    fit(inner, width - 0.8).move_to(pill.get_center())
    return VGroup(pill, inner)


# ---------------------------------------------------------------- type
def big(text, size=72, color=CREAM):
    """Arabic type, one layer, no dark shadow copy (helium12-final:
    zero blackness behind words, Mustafa 2026-12-26).
    A lone ؟ is extracted from «ه؟»: isolated, Pango falls back to
    the Latin one-dot glyph in both Kufi and Naskh; shaped after
    an Arabic letter it is the true two-dot Arabic ؟ (helium9-D
    still audit 2026-12-26, S92/S112 heroes)."""
    if text == "؟":
        def _q(col):
            return VGroup(ar("ه؟", size=size, color=col).submobjects[0])
        return VGroup(_q(color))
    return VGroup(ar(text, size=size, color=color))


def bignum(text, size=160, color=GOLD):
    return VGroup(num(text, size=size, color=color))


def counter(value, size=150, color=GOLD, decimals=2):
    """Animated counter; still state is the exact final value. The number
    lands exactly on `value` when its cue word is spoken."""
    from functools import partial
    from manim import BOLD
    mob = DecimalNumber(0, num_decimal_places=decimals,
                        mob_class=partial(Text, font="Noto Kufi Arabic",
                                          weight=BOLD),
                        color=color, font_size=size)
    mob._final_value = value
    return mob


def fit(mob, max_width):
    if mob.width > max_width:
        mob.scale(max_width / mob.width)
    return mob


# ---------------------------------------------------------------- data viz
def gauge(value, color=GOLD, center=(0, 0), r=2.3, label=None,
          value_text=None, value_size=104, ghost=None,
          scale_labels=True, needle_len=None):
    """Precise 240-degree gauge: scale 0 at right, 100 at left (RTL),
    lit arc and needle exactly proportional to value/100.
    ghost: list of (name, value, color) neighbour markers on the arc.
    Returns (group, needle, needle_final) — needle starts at 0 for the
    animated sweep; stills show needle_final."""
    cx, cy = center

    def ang(v):
        return math.radians(-30 + 240 * v / 100.0)

    def pt(v, rad):
        a = ang(v)
        return [cx + rad * math.cos(a), cy + rad * math.sin(a), 0]

    parts = []
    track = Arc(radius=r, start_angle=ang(0), angle=math.radians(240),
                color="#3A4666", stroke_width=30, stroke_opacity=0.8)
    track.move_arc_center_to([cx, cy, 0])
    # The lit arc is NOT part of the static group: it sweeps together
    # with the needle (0 at right -> value at left, RTL), so the arc
    # never shows the final value while the needle is still at 0.
    lit = Arc(radius=r, start_angle=ang(0),
              angle=math.radians(240 * value / 100.0),
              color=color, stroke_width=34)
    lit.move_arc_center_to([cx, cy, 0])
    lit0 = Arc(radius=r, start_angle=ang(0), angle=math.radians(0.01),
               color=color, stroke_width=34)
    lit0.move_arc_center_to([cx, cy, 0])
    parts += [track]
    for v in range(0, 101, 10):
        major = v % 50 == 0
        parts.append(Line(pt(v, r - (0.32 if major else 0.2)), pt(v, r + 0.09),
                          color=CREAM if major else "#8FA3C8",
                          stroke_width=6 if major else 3.5,
                          stroke_opacity=0.95 if major else 0.55))
    if scale_labels:
        zero = bignum("0", size=36, color=CREAM)
        zero.move_to(pt(0, r + 0.56))
        hundred = bignum("100", size=36, color=CREAM)
        hundred.move_to(pt(100, r + 0.6))
        parts += [zero, hundred]
    for name, gv, gcol in (ghost or []):
        parts.append(Dot(pt(gv, r), radius=0.13, color=gcol))
        parts.append(Circle(radius=0.2, stroke_color=gcol, stroke_width=4)
                     .move_to(pt(gv, r)))
    hub = Circle(radius=0.3, fill_color="#1A0B3D", fill_opacity=1,
                 stroke_color=color, stroke_width=6).move_to([cx, cy, 0])

    def needle_at(v):
        # short pointed needle, no ball tip (the approved S05 form):
        # tip stops well inside the arc, never reaches label/value text
        nl = needle_len if needle_len is not None else r - 0.62
        return Line([cx, cy, 0], pt(v, nl), color=color, stroke_width=14)

    needle = Group(needle_at(0), lit0)
    needle_final = Group(needle_at(value), lit)
    parts.append(hub)
    # No label inside the gauge: the headline names the axis and the
    # needle must never cross text. `label` kept for call compatibility.
    if value_text:
        vn = bignum(value_text, size=value_size, color=color)
        vn.move_to([cx, cy - r * 0.57, 0])
        parts.append(vn)
    return Group(*parts), needle, needle_final


def bar(value, color, width=7.6, height=0.62, scale_labels=True):
    """Precise RTL bar: fill width = value/100 * track width, anchored at
    the right (0 at right, 100 at left). Returns (group, fill, fill_final)."""
    track = Rectangle(width=width, height=height, fill_color="#2A1A52",
                      fill_opacity=0.92, stroke_color="#5A4A8A", stroke_width=2)
    fill_final = Rectangle(width=width * value / 100.0, height=height,
                           fill_color=color, fill_opacity=1, stroke_width=0)
    fill_final.align_to(track, RIGHT).set_y(track.get_y())
    fill = Rectangle(width=0.02, height=height, fill_color=color,
                     fill_opacity=1, stroke_width=0)
    fill.align_to(track, RIGHT).set_y(track.get_y())
    parts = [track]
    if scale_labels:
        zero = bignum("0", size=34, color=CREAM)
        zero.next_to(track, DOWN, buff=0.14).align_to(track, RIGHT)
        hundred = bignum("100", size=34, color=CREAM)
        hundred.next_to(track, DOWN, buff=0.14).align_to(track, LEFT)
        parts += [zero, hundred]
    return VGroup(*parts), fill, fill_final


def bar_row(label, value_text, value, color, width=6.2, height=0.6,
            label_size=46, value_size=58):
    """Label right, precise bar centre, value left. Returns
    (group, fill, fill_final) with fill placed in group coordinates."""
    lab = big(label, size=label_size, color=color)
    grp, fill, fill_final = bar(value, color, width=width, height=height,
                                scale_labels=False)
    val = bignum(value_text, size=value_size, color=color)
    row = rtl_row(lab, grp, val, buff=0.5)
    # fill/final were built against track at origin; shift with the track
    track = grp.submobjects[0]
    for f in (fill, fill_final):
        f.shift(track.get_center() - np_origin(track))
    return row, fill, fill_final


def np_origin(mob):
    import numpy as np
    return np.array([0.0, 0.0, 0.0])


# ---------------------------------------------------------------- cine
def _transition(scene, plate_mob, run_time=0.55):
    """Direct dissolve with ZERO dimming (Mustafa 2026-12-26): the
    outgoing shot's words leave at full brightness in a single frame
    (never faded/blackened), only the two background plates crossfade
    (never through black), and the logo stays frontmost throughout.
    Replaces common.crossfade_plate here, which faded the outgoing
    words out (visible dimming)."""
    ensure_logo(scene)
    prev = getattr(scene, "_prev_shot_group", None)
    if prev is None:
        scene.add(plate_mob)
    else:
        parts = list(prev.submobjects)
        # sweep EVERYTHING except the logo and the outgoing plate:
        # motion extras (arcs, travellers) are added outside the shot
        # group and otherwise leak into the next shot
        keep = {id(parts[0]), id(getattr(scene, "_logo_mob", None))}
        for mob in list(scene.mobjects):
            if id(mob) not in keep:
                scene.remove(mob)
        scene.play(FadeIn(plate_mob), run_time=run_time)
        scene.remove(parts[0])
        scene._prev_shot_group = None
    ensure_logo(scene)


def _reveal_text(scene, mob, run_time=0.9):
    """Headline reveal, RTL, full brightness from the first frame:
    a (text + trailing ؟) pair writes the text right-to-left first,
    then the ؟ pops in at the left end."""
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


def cine(scene, plate_mob, head, steps, hold=1.9,
         head_x=0.45, head_max_width=10.6):
    """Settled still or word-cued animation of the same layout.

    steps: list of (mob, kind) or (mob, kind, final_mob). Kinds:
    rise, fade, write, create, grow, pop, dim (mob already on screen),
    sweep (Transform mob -> final_mob: needle/bar/count target),
    count (DecimalNumber to its _final_value).
    Direct crossfade transitions: outgoing dissolves into incoming,
    never through empty indigo; logo always frontmost.
    Plate slow-zooms (Ken Burns) under the headline write.
    """
    scene.camera.background_color = C.BG
    logo = header()
    logo.set_z_index(60)
    if head is None:
        head = Dot(radius=0.01).set_opacity(0)
    else:
        fit(head, head_max_width)  # 90% safe area: |x| <= 6.4
        head.to_edge(UP, buff=0.42)
        head.set_x(head_x)
    head.set_z_index(30)
    if not getattr(scene, "animate_mode", False):
        mobs = []
        for step in steps:
            mob, kind = step[0], step[1]
            if kind == "count":
                mob.set_value(mob._final_value)
                mobs.append(mob)
            elif kind == "sweep" and len(step) > 2:
                mobs.append(step[2])
            elif kind == "dim":
                continue
            else:
                mobs.append(mob)
        for m in mobs:
            m.set_z_index(10)
        scene.add(plate_mob, *mobs, head, logo)
        return
    ensure_logo(scene)
    plate_mob.scale(1.07)
    _transition(scene, plate_mob, run_time=0.55)
    if head.width > 0.1:
        # plate settles from its slow zoom while the headline reveals
        scene.play(plate_mob.animate.scale(1 / 1.07), run_time=0.5)
        _reveal_text(scene, head, run_time=1.1)
    on_screen = [plate_mob, head]
    for step in steps:
        mob, kind = step[0], step[1]
        mob.set_z_index(10)
        if kind == "rise":
            scene.play(pop_in(mob, shift=UP * 0.28), run_time=0.6)
        elif kind == "fade":
            scene.play(pop_in(mob), run_time=0.6)
        elif kind == "write":
            _reveal_text(scene, mob, run_time=0.8)
        elif kind == "create":
            scene.play(Create(mob), run_time=0.9)
        elif kind == "grow":
            scene.play(pop_in(mob, scale=0.82), run_time=0.65)
        elif kind == "pop":
            scene.play(pop_in(mob, scale=1.18), run_time=0.45)
        elif kind == "dim":
            # Mustafa 2026-12-19: no blackening/dimming when gradual
            # words appear inside a shot. The previous row stays at
            # full opacity, exactly as in the settled still.
            continue
        elif kind == "sweep":
            scene.add(mob)
            scene.play(Transform(mob, step[2]), run_time=1.15)
            # keep the transformed original on the fade-out list;
            # step[2] itself never enters the scene
        elif kind == "count":
            from manim import ChangeDecimalToValue
            scene.add(mob)
            scene.play(ChangeDecimalToValue(mob, mob._final_value), run_time=1.15)
        else:
            scene.play(pop_in(mob), run_time=0.6)
        on_screen.append(mob)
    scene.wait(hold)
    store_shot(scene, Group(*on_screen))


def node_label(text, color, size=46, icon_name=None, fit_w=4.0):
    """Icon + label column only. No orb circles, no connector lines:
    decoration that crosses text is banned (evaluator 2026-12-19).
    fit_w is wide enough that paired labels keep ONE font size."""
    lab = big(text, size=size, color=CREAM)
    fit(lab, fit_w)
    if icon_name:
        return VGroup(icon(icon_name, color, 1.05), lab).arrange(DOWN, buff=0.26)
    return lab


# ================================================================ chapter 11
class S87SensitiveTransfer(Scene):
    """Three sensitive streams over a real data-centre corridor; no
    connector lines, no orbs. helium5-C: قرار 590 deleted (cut
    context here); the beat lands on «خصوصاً ويا تطبيق موحّد»
    (script: خصوصاً إذا ارتبطت بتطبيق موحد)."""
    def construct(self):
        # helium13-E: repeated server corridor retired --
        # real document files (CC BY-SA 2.0, SOURCES-ch11_14)
        p = plate("documents.jpg", darken=0.40, tint=0.44, blur=2,
                  scrims=(("top", 0.88, 0.42), ("bottom", 0.9, 0.5)))
        # F3: three small icons floated in a void. Nodes stand
        # 1.4x on measured contrast plates, decree line larger.
        geo = node_label("جغرافية", TEAL, size=58,
                         icon_name="geo-alt-fill", fit_w=3.6)
        cyber = node_label("سيبرانية", SKY, size=58,
                           icon_name="shield-lock-fill", fit_w=3.6)
        citizens = node_label("بيانات مواطنين", GOLD, size=54,
                              icon_name="people-fill", fit_w=3.55)
        nodes = []
        for node, color, x in ((geo, TEAL, 4.35), (cyber, SKY, 0),
                               (citizens, GOLD, -4.35)):
            node[0].scale(1.45)
            node.arrange(DOWN, buff=0.34)
            node.move_to([x, 0.62, 0])
            plate_bg = RoundedRectangle(
                corner_radius=0.32, width=4.05, height=3.15,
                fill_color="#12002B", fill_opacity=0.62,
                stroke_color=color, stroke_width=3,
                stroke_opacity=0.75).move_to([x, 0.62, 0])
            nodes.append(Group(plate_bg, node))
        geo, cyber, citizens = nodes
        # solid duotone icons: the translucent secondary layer read as
        # a broken half-icon against the racks
        for node in (geo, cyber, citizens):
            for part in node[1][0].get_family():
                part.set_fill(opacity=1)
        decree = rtl_row(icon("phone-fill", CORAL, 1.2),
                         big("خصوصا ويا تطبيق موحد", size=70,
                             color=CORAL), buff=0.4)
        fit(decree, 10.4).move_to([0, -2.62, 0])
        decree = label_plate(decree, CORAL, pad_x=0.5, pad_y=0.24)
        cine(self, p, headline("بيانات حساسة", size=72),
             [(geo, "grow"), (cyber, "grow"), (citizens, "grow"),
              (decree, "rise")])



class S88FearNotTransfer(Scene):
    """Helium4-D: sectoral controls are THIS shot's beat; the
    absent general law is one smaller line, so S91 (no published
    law / no regulator) and S92 (no date) do not repeat it."""
    def construct(self):
        p = plate("padlock.jpg", darken=0.74, tint=0.22, zoom=1.5,
                  focal=(0.36, 0.52),
                  scrims=(("top", 0.85, 0.4), ("bottom", 0.88, 0.5),
                          ("left", 0.8, 0.55)))
        hero = big("ضوابط قطاعية بس", size=92, color=TEAL)
        fit(hero, 5.9).move_to([-3.3, -1.35, 0])
        sub = big("بلا قانون حماية عام", size=56, color=CORAL)
        fit(sub, 5.9).next_to(hero, DOWN, buff=0.42).align_to(hero, RIGHT)
        cine(self, p, headline("مو النقل… الحماية", size=64),
             [(hero, "write"), (sub, "rise")])


class S89WhoSeesData(Scene):
    """Dec25: camera alone as hero left; three questions, no icons,
    clean indigo space right, nothing bitten by the camera."""
    def construct(self):
        p = side_plate("cctv.jpg", side="left", frac=0.5,
                       darken=0.82, tint=0.26)
        rows = [big(t, size=54, color=CREAM) for t in
                ("منو يطلع عليها؟", "ليش يطلع عليها؟",
                 "محاسبة عند التسرب؟")]
        group = VGroup(*rows).arrange(DOWN, buff=0.95, aligned_edge=RIGHT)
        fit(group, 6.1).move_to([2.85, -0.65, 0])
        cine(self, p, headline("منو يحمي بياناتنا؟", size=64),
             [(r, "rise") for r in rows])


def _s90_screen():
    """fix6 S90: a realistic «عراق باس» app screen — named documents
    only, no dots, no button, no generic bars."""
    from PIL import ImageFont
    bold = "/usr/share/fonts/truetype/noto/NotoKufiArabic-Bold.ttf"
    med = "/usr/share/fonts/truetype/noto/NotoKufiArabic-Medium.ttf"
    ui = Image.new("RGB", (720, 1280), (14, 4, 40))
    d = ImageDraw.Draw(ui, "RGBA")
    for y in range(1280):
        t = y / 1280
        d.line([0, y, 720, y], fill=(int(18 - 8 * t), int(6 + 26 * t),
                                     int(48 - 6 * t)))
    # app bar: shield tile at the right (RTL start), name beside it
    d.rounded_rectangle([528, 58, 656, 186], 34, fill=(45, 212, 191))
    cx, cy = 592, 122
    d.polygon([(cx - 34, cy - 42), (cx + 34, cy - 42), (cx + 34, cy + 6),
               (cx, cy + 48), (cx - 34, cy + 6)], fill=(255, 255, 255))
    d.line([(cx - 19, cy), (cx - 5, cy + 15), (cx + 22, cy - 20)],
           fill=(13, 90, 80), width=11, joint="curve")
    d.text((498, 122), "عراق باس", font=ImageFont.truetype(bold, 84),
           fill=(255, 243, 214), anchor="rm", direction="rtl",
           language="ar")
    # helium4-D: the mock-up is labelled as such ON the phone,
    # in place of the redundant subtitle (the card below already
    # says «الهوية الرقمية لكل الدوائر»)
    # helium6-D: full-width high-contrast badge, full phrase
    d.rounded_rectangle([48, 198, 672, 282], 42, fill=(240, 180, 41))
    # F3: full phrase at 36px was unreadable on the phone; the
    # short form stands large here, full phrase on the plaque.
    d.text((360, 240), "تصور توضيحي",
           font=ImageFont.truetype(bold, 52), fill=(26, 10, 0),
           anchor="mm", direction="rtl", language="ar")
    # digital-ID card, teal to sky
    card = Image.new("RGB", (624, 330))
    cd = ImageDraw.Draw(card)
    for x in range(624):
        t = x / 624
        cd.line([x, 0, x, 330], fill=(int(20 + 30 * t), int(150 + 30 * t),
                                      int(170 + 40 * t)))
    cmask = Image.new("L", (624, 330), 0)
    ImageDraw.Draw(cmask).rounded_rectangle([0, 0, 624, 330], 44, fill=255)
    ui.paste(card, (48, 300), cmask)
    d = ImageDraw.Draw(ui, "RGBA")
    d.rounded_rectangle([88, 512, 196, 588], 16, fill=(240, 180, 41))
    d.line([88, 550, 196, 550], fill=(120, 84, 10), width=6)
    d.line([142, 512, 142, 588], fill=(120, 84, 10), width=6)
    d.text((620, 402), "الهوية الرقمية",
           font=ImageFont.truetype(bold, 68), fill=(255, 255, 255),
           anchor="rm", direction="rtl", language="ar")
    d.text((620, 482), "لكل الدوائر", font=ImageFont.truetype(med, 52),
           fill=(230, 250, 245), anchor="rm", direction="rtl",
           language="ar")
    for r in (22, 40, 58):  # fingerprint arcs on the card
        d.arc([298 - r, 545 - r, 298 + r, 545 + r], start=140, end=400,
              fill=(255, 255, 255, 170), width=7)
    d.text((656, 700), "وثائقك", font=ImageFont.truetype(bold, 54),
           fill=(255, 243, 214), anchor="rm", direction="rtl",
           language="ar")
    rows = [("الهوية الوطنية", (45, 212, 191), "id"),
            ("جواز السفر", (240, 180, 41), "book"),
            ("رخصة القيادة", (251, 113, 133), "wheel")]
    for i, (label, col, glyph) in enumerate(rows):
        y = 748 + i * 160
        d.rounded_rectangle([48, y, 672, y + 132], 30,
                            fill=(255, 255, 255, 20),
                            outline=(255, 255, 255, 46), width=2)
        d.rounded_rectangle([544, y + 24, 628, y + 108], 24, fill=col)
        gx, gy = 586, y + 66
        if glyph == "id":
            d.rounded_rectangle([gx - 27, gy - 20, gx + 27, gy + 20], 7,
                                outline=(255, 255, 255), width=8)
            d.ellipse([gx - 8, gy - 13, gx + 8, gy + 3],
                      fill=(255, 255, 255))
            d.arc([gx - 16, gy - 2, gx + 16, gy + 26], 180, 360,
                  fill=(255, 255, 255), width=8)
        elif glyph == "book":
            d.rounded_rectangle([gx - 22, gy - 28, gx + 22, gy + 28], 6,
                                outline=(255, 255, 255), width=8)
            d.ellipse([gx - 13, gy - 13, gx + 13, gy + 13],
                      outline=(255, 255, 255), width=7)
        else:
            d.ellipse([gx - 27, gy - 27, gx + 27, gy + 27],
                      outline=(255, 255, 255), width=8)
            d.ellipse([gx - 7, gy - 7, gx + 7, gy + 7],
                      fill=(255, 255, 255))
            d.line([gx - 25, gy + 8, gx - 7, gy + 2],
                   fill=(255, 255, 255), width=8)
            d.line([gx + 25, gy + 8, gx + 7, gy + 2],
                   fill=(255, 255, 255), width=8)
            d.line([gx, gy + 7, gx, gy + 25], fill=(255, 255, 255),
                   width=8)
        d.text((520, y + 66), label, font=ImageFont.truetype(bold, 54),
               fill=(255, 255, 255), anchor="rm", direction="rtl",
               language="ar")
        d.line([(112, y + 42), (84, y + 66), (112, y + 90)],
               fill=(190, 200, 230), width=10, joint="curve")
    return ui


def _s90_hall_plate():
    """fix7 S90 (radical): ONE integrated full-frame scene — a real lit
    server corridor fills the whole frame (no split, no indigo panel,
    no hard edge), and a luminous gold vault arch spans corner to
    corner over racks and phone alike: the single roof itself is the
    hero. A soft indigo wash deepens only toward the text side."""
    key = "s90_helium14_hall_v5"
    if (PLATES / f"{key}.jpg").exists():
        return _plate_mob(None, key)
    w, h = 2560, 1440
    # HeliumB: a different corridor than S93's panel (the same
    # datacenter.jpg racks repeated across S90/S93)
    # helium11-C: lit racks competed with «تحت سقف واحد» --
    # darken/desaturate the hall and deepen the text-side wash;
    # phone and تصوّر توضيحي badge untouched.
    img = _grade(_cover(_open("../ch08_10/servers_corridor.jpg"),
                        w, h, (0.52, 0.5)),
                 darken=0.50, tint=0.42, sat=0.95)
    wash = Image.new("RGB", (w, h), (10, 0, 30))
    alpha = Image.new("L", (w, h), 0)
    ad = ImageDraw.Draw(alpha)
    for x in range(w):
        t = max(0.0, (x / w - 0.34) / 0.66)
        ad.line([x, 0, x, h], fill=int(165 * t * t))
    img = Image.composite(wash, img, alpha.filter(ImageFilter.GaussianBlur(60)))
    img = _finish(img, (("top", 0.72, 0.36), ("bottom", 0.74, 0.42)))
    img = img.convert("RGBA")
    # warm light pooling under the vault apex
    pool = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(pool).ellipse([w * 0.18, -h * 0.55, w * 0.82, h * 0.45],
                                 fill=(240, 180, 41, 38))
    img = Image.alpha_composite(img, pool.filter(ImageFilter.GaussianBlur(180)))
    # the one roof: gold vault arch, glow + core, feet exit both edges
    for wd, col, blur in [(46, (240, 180, 41, 56), 26),
                          (16, (240, 190, 70, 130), 10),
                          (6, (255, 226, 150, 240), 1)]:
        lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        # F3: arch feet land INSIDE both frame edges (was clipped
        # mid-curve at both sides).
        ImageDraw.Draw(lay).arc([150, 250, w - 150, 2050], start=180,
                                end=360, fill=col, width=wd)
        img = Image.alpha_composite(
            img, lay.filter(ImageFilter.GaussianBlur(blur)) if blur > 1 else lay)
    return _plate_mob(img.convert("RGB"), key)


def _s90_phone_mob():
    """fix7 S90: the real hand+phone cut out by its silhouette (the
    neutral-grey wall is segmented away) with a soft cast shadow, so
    the phone stands inside the server hall — never a pasted sticker."""
    out = PLATES / "s90_helium14_hand_phone_v9.png"
    if not out.exists():
        import numpy as np
        from scipy import ndimage
        base = _grade(_open("phone_blank.jpg"), darken=0.74, tint=0.2,
                      sat=1.08)
        quad = [(1638, 820), (2322, 940), (1992, 2188), (1278, 2018)]
        src = [(0, 0), (720, 0), (720, 1280), (0, 1280)]
        A = []
        for (x, y), (u, v) in zip(quad, src):
            A.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
            A.append([0, 0, 0, x, y, 1, -v * x, -v * y])
        coeff = np.linalg.solve(
            np.array(A, float),
            np.array([c for uv in src for c in uv], float))
        warped = _s90_screen().transform(base.size, Image.PERSPECTIVE,
                                         coeff, Image.BICUBIC)
        mask = Image.new("L", base.size, 0)
        ImageDraw.Draw(mask).polygon(quad, fill=255)
        base.paste(warped, (0, 0), mask.filter(ImageFilter.GaussianBlur(3)))
        # wall = neutral grey connected to the border; hand+phone stay
        arr = np.asarray(_open("phone_blank.jpg")).astype(int)
        mx, mn = arr.max(2), arr.min(2)
        wall = (mx - mn < 14) & (mx > 75) & (mx < 220)
        lab, _ = ndimage.label(wall)
        border = set(np.unique(np.concatenate(
            [lab[0, :], lab[-1, :], lab[:, 0], lab[:, -1]]))) - {0}
        fg = ~np.isin(lab, list(border))
        fg = ndimage.binary_fill_holes(ndimage.binary_closing(fg, iterations=3))
        fg = ndimage.binary_opening(fg, iterations=2)
        lab, n = ndimage.label(fg)
        sizes = ndimage.sum(fg, lab, range(1, n + 1))
        fg = lab == (1 + int(np.argmax(sizes)))
        alpha = Image.fromarray((fg * 255).astype(np.uint8))
        alpha = alpha.filter(ImageFilter.GaussianBlur(2))
        phone = base.convert("RGBA")
        phone.putalpha(alpha)
        phone = phone.crop(alpha.getbbox())
        ph = 1150
        phone = phone.resize((round(phone.width * ph / phone.height), ph),
                             Image.LANCZOS)
        canvas = Image.new("RGBA", (phone.width + 120, ph + 120), (0, 0, 0, 0))
        sil = Image.new("RGBA", phone.size, (2, 0, 14, 215))
        sil.putalpha(phone.split()[3])
        canvas.alpha_composite(sil, (86, 78))
        canvas = canvas.filter(ImageFilter.GaussianBlur(24))
        canvas.alpha_composite(phone, (60, 60))
        canvas.save(out)
    mob = ImageMobject(str(out))
    mob.set_height(1270 / 180 * 1.10)  # F3: phone text larger
    mob.move_to([-4.18, -1.28, 0])
    return mob


class S90OneRoofOneApp(Scene):
    """fix7 radical: one integrated hall under one luminous roof —
    lit server corridor full-frame, gold vault arch over everything,
    real hand+phone standing in the hall at lower-left, small question
    top-right, hero answer «تحت سقف واحد» huge in gold beneath the
    arch. No split, no dead third, no hard edge. Four steps and cue
    keys unchanged."""
    def construct(self):
        p = _s90_hall_plate()
        phone = _s90_phone_mob()
        roof_sub = big("إذا ارتبطت بتطبيق موحد", size=50, color=CREAM)
        # helium9-audit-C: hamza of إذا (glyph 18) lifted to nest
        shift_glyph_subpath(roof_sub, 18, 1, 0, 0.12)
        roof = VGroup(big("تحت سقف واحد", size=132, color=GOLD),
                      roof_sub).arrange(DOWN, buff=0.42)
        fit(roof, 5.6).move_to([3.45, -0.35, 0])
        # helium6-D: the disclaimer repeated LARGE under the hero
        # line -- gold plaque, near-black type, readable at phone
        # size; the on-phone badge alone was too small to read.
        badge_text = big("تصوّر توضيحي — مو واجهة رسمية", size=46,
                         color="#1A0A00")
        fit(badge_text, 5.5).move_to([3.45, -2.3, 0])
        badge_rect = RoundedRectangle(
            corner_radius=0.32, width=badge_text.width + 0.7,
            height=badge_text.height + 0.42, fill_color=GOLD,
            fill_opacity=1, stroke_color=CREAM, stroke_width=3)
        badge_rect.move_to(badge_text.get_center())
        badge = Group(badge_rect, badge_text)
        screen_glow = glow((45, 212, 191), 5.0, 34).move_to([-3.2, -0.9, 0])
        arrival = glow((240, 180, 41), 1.0, 48).move_to([0, 2.56, 0])
        cine(self, p, headline("وين تروح البيانات؟", size=52),
             [(roof, "write"), (Group(phone, badge), "grow"),
              (screen_glow, "fade"),
              (arrival, "pop")],
             head_x=0.55, head_max_width=7.0)


class S91DraftOnly(Scene):
    """HeliumB 2026-12-26 fact fix: «ولحد التسجيل ما اننشر هيچ
    قانون» -- no published data-protection law at all, not a
    «قانون الحماية: مسودة» presented as an existing text; and no
    announced regulator either.
    Helium12-D: the promised app IS the hero -- a tall phone whose
    screen holds three department nodes joined to one hub by
    DASHED links (قد يربط: promised, not done), a coral shield
    badge stamped over its corner for the missing protection.
    Facts and wording unchanged."""
    def construct(self):
        p = plate("documents.jpg", darken=0.4, tint=0.42,
                  focal=(0.3, 0.5),
                  scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.5),
                          ("right", 0.88, 0.62), ("left", 0.5, 0.45)))
        # ---- hero phone, left of frame
        cx, cy = -4.35, -0.42
        phone_glow = glow((45, 212, 191), 6.4, 66).move_to([cx, cy, 0])
        shadow = RoundedRectangle(corner_radius=0.42, width=2.78,
                                  height=5.42, fill_color="#050010",
                                  fill_opacity=0.62, stroke_width=0)
        shadow.move_to([cx + 0.16, cy - 0.16, 0])
        body = RoundedRectangle(corner_radius=0.42, width=2.78,
                                height=5.42, fill_color="#0D1B2E",
                                fill_opacity=1, stroke_color=TEAL,
                                stroke_width=6)
        body.move_to([cx, cy, 0])
        screen = RoundedRectangle(corner_radius=0.3, width=2.42,
                                  height=4.86, fill_color="#102A43",
                                  fill_opacity=1, stroke_color="#2DD4BF",
                                  stroke_width=2, stroke_opacity=0.55)
        screen.move_to([cx, cy - 0.08, 0])
        notch = RoundedRectangle(corner_radius=0.09, width=0.92,
                                 height=0.18, fill_color="#050010",
                                 fill_opacity=1, stroke_width=0)
        notch.move_to([cx, cy + 2.42, 0])
        phone = Group(shadow, body, screen, notch)
        hub = [cx, cy - 0.15, 0]
        node_pos = [(cx + 0.72, cy + 1.55), (cx - 0.72, cy + 1.55),
                    (cx, cy - 1.95)]
        links = VGroup(*[DashedLine(hub, [x, y, 0], color=TEAL,
                                    stroke_width=5, dash_length=0.14,
                                    stroke_opacity=0.9)
                         for x, y in node_pos])
        nodes = VGroup()
        for (x, y), color in zip(node_pos, (GOLD, SKY, VIOLET)):
            ring = Circle(radius=0.46, fill_color="#160636",
                          fill_opacity=1, stroke_color=color,
                          stroke_width=5).move_to([x, y, 0])
            nodes.add(VGroup(ring,
                             icon("building-fill", color, 0.52)
                             .move_to([x, y, 0])))
        hub_mob = VGroup(Circle(radius=0.52, fill_color=TEAL,
                                fill_opacity=1, stroke_color=CREAM,
                                stroke_width=5).move_to(hub),
                         icon("phone-fill", "#0D1B2E", 0.58)
                         .move_to(hub))
        # F3: shield badge stamped over the phone corner; it now
        # stands wholly outside the body (shared badge_clear).
        badge = Group(Circle(radius=0.58, fill_color=CORAL,
                             fill_opacity=1, stroke_color=CREAM,
                             stroke_width=5),
                      icon("shield-exclamation", CREAM, 0.66))
        badge[1].move_to(badge[0].get_center())
        badge_clear(badge, body, clearance=0.22, y=cy - 2.30)
        # ---- the three facts, right of frame
        app = rtl_row(icon("phone-fill", TEAL, 1.0),
                      big("عراق باس قد يربط الدوائر", size=56, color=TEAL),
                      buff=0.4)
        law = rtl_row(icon("file-earmark-x-fill", CORAL, 1.0),
                      big("لا قانون حماية منشور", size=56, color=CORAL),
                      buff=0.4)
        reg = rtl_row(icon("shield-exclamation", GOLD, 1.0),
                      big("ولا جهة رقابة معلنة", size=56, color=GOLD),
                      buff=0.4)
        group = VGroup(app, law, reg).arrange(DOWN, buff=0.85,
                                              aligned_edge=RIGHT)
        fit(group, 7.7).move_to([2.15, -0.42, 0])
        cine(self, p, headline("تطبيق موعود… قانون غائب", size=64),
             [(phone_glow, "fade"), (phone, "grow"), (app, "rise"),
              (links, "create"), (nodes, "pop"), (hub_mob, "pop"),
              (law, "rise"), (badge, "pop"), (reg, "rise")],
             head_x=0.85, head_max_width=9.6)




class S92NoDate(Scene):
    """Helium9-D: the calendar page IS the hero -- a real
    wall-calendar texture blurred behind (its printed year
    unreadable), a large cream page with faint day numbers and
    NO day marked, gold band naming the subject. One fact only
    (script: «ولا تاريخ لإقرار قانونها»): موعد إقرار القانون
    غير مُعلن. helium10-C: the giant ؟ is retired -- it hid day
    numbers and its dot read as one day marked, the opposite of
    the fact. A small ؟ badge now sits on the page's top corner,
    clear of every day cell."""
    def construct(self):
        p = plate("calendar.jpg", darken=0.42, tint=0.46, blur=14,
                  focal=(0.5, 0.45),
                  scrims=(("top", 0.9, 0.42), ("bottom", 0.9, 0.48),
                          ("right", 0.72, 0.52)))
        # ---- hero calendar page, left of frame, frame-breaking ؟
        cx, cy, cw, ch = -3.65, -0.92, 5.15, 5.32
        shadow = RoundedRectangle(corner_radius=0.18, width=cw,
                                  height=ch, fill_color="#050010",
                                  fill_opacity=0.62, stroke_width=0)
        shadow.move_to([cx + 0.16, cy - 0.16, 0])
        page = RoundedRectangle(corner_radius=0.18, width=cw,
                                height=ch, fill_color="#FFF6E0",
                                fill_opacity=1, stroke_color=GOLD,
                                stroke_width=6)
        page.move_to([cx, cy, 0])
        band = Rectangle(width=cw - 0.06, height=1.08,
                         fill_color=GOLD, fill_opacity=1,
                         stroke_width=0)
        band.align_to(page, UP).set_x(cx).shift([0, -0.03, 0])
        band_text = big("حماية البيانات", size=50, color="#1A0B3D")
        fit(band_text, cw - 1.1).move_to(band.get_center() + [0, -0.14, 0])
        rings = VGroup(*[Circle(radius=0.17, fill_color="#1A0B3D",
                                fill_opacity=1, stroke_color=CREAM,
                                stroke_width=6).move_to(
                                    [cx + dx, cy + ch / 2, 0])
                         for dx in (-1.7, 0, 1.7)])
        # day grid: faint numbers, not one of them marked
        grid = VGroup()
        gx0, gx1 = cx - cw / 2 + 0.38, cx + cw / 2 - 0.38
        gy_top = cy + ch / 2 - 1.32
        gy_bot = cy - ch / 2 + 0.38
        for i in range(8):
            x = gx0 + (gx1 - gx0) * i / 7
            grid.add(Line([x, gy_top, 0], [x, gy_bot, 0],
                          color="#D8C9A3", stroke_width=3,
                          stroke_opacity=0.9))
        for j in range(5):
            y = gy_bot + (gy_top - gy_bot) * j / 4
            grid.add(Line([gx0, y, 0], [gx1, y, 0],
                          color="#D8C9A3", stroke_width=3,
                          stroke_opacity=0.9))
        for day in range(1, 29):
            r, c = divmod(day - 1, 7)  # c=0 rightmost (RTL)
            x = gx1 - (gx1 - gx0) * (c + 0.5) / 7
            y = gy_top - (gy_top - gy_bot) * (r + 0.5) / 4
            grid.add(num(str(day), size=26, color="#B49B5E")
                     .move_to([x, y, 0]))
        calendar = Group(shadow, page, band, band_text, grid, rings)
        calendar_glow = glow((251, 113, 133), 7.2, 78)
        calendar_glow.move_to([cx, cy, 0])
        # small ؟ badge on the top corner: unknown date, and no
        # day cell covered or marked by its dot
        q = Group(Circle(radius=0.52, fill_color=CORAL,
                         fill_opacity=1, stroke_color=CREAM,
                         stroke_width=5),
                  big("؟", size=72, color=CREAM))
        q[1].move_to(q[0].get_center())
        badge_clear(q, page, clearance=0.20, y=cy + ch / 2)
        # ---- the fact, right of frame
        when_top = big("موعد إقرار القانون", size=74, color=CREAM)
        # helium9-audit-C: hamza of إقرار (glyph 11) lifted to nest
        shift_glyph_subpath(when_top, 11, 1, 0, 0.17)
        when = VGroup(when_top,
                      big("غير مُعلن", size=128, color=CORAL)
                      ).arrange(DOWN, buff=0.42, aligned_edge=RIGHT)
        fit(when, 6.1).move_to([3.35, -0.92, 0])
        cine(self, p, headline("شوكت تبدي الحماية؟", size=64),
             [(calendar_glow, "fade"), (calendar, "grow"),
              (when, "rise"), (q, "pop")])


class S92bDataGovernance(Scene):
    """Helium9-D new shot, narrative seat between S88 (sectoral
    controls) and S91 (no published law): «وبسبعطعش كانون الأول
    ألفين وستة وعشرين اجتمعت اللجنة العليا للتحول الرقمي
    والذكاء الاصطناعي برئاسة علي الزيدي. وأقرّت وثيقة الإطار
    الوطني لحوكمة البيانات، حسب بيان مكتبه… بس هل قراراتها
    ملزمة للوزارات؟ والوثيقة مو قانوناً عاماً نافذاً لحماية
    البيانات الشخصية». The real boardroom table is the
    leadership table; the approved document rides a plaque over
    it, and the two open questions close the shot. Never stated
    as an in-force data-protection law."""
    def construct(self):
        p = plate("../ch02_04/boardroom.jpg", darken=0.6, tint=0.32,
                  focal=(0.5, 0.56), zoom=1.12, sat=1.12,
                  scrims=(("top", 0.92, 0.44), ("bottom", 0.94, 0.54),
                          ("right", 0.55, 0.45), ("left", 0.55, 0.45)))
        date = rtl_row(bignum("17", size=64, color=GOLD),
                       big("كانون الأول", size=48, color=CREAM),
                       bignum("2026", size=64, color=GOLD), buff=0.34)
        fit(date, 4.8).move_to([3.9, 2.18, 0])  # audit-C: clear of headline ع
        doc_name = big("الإطار الوطني لحوكمة البيانات", size=72,
                       color=CREAM)
        # helium9-audit-C: hamza of الإطار (glyph 23) lifted to nest
        shift_glyph_subpath(doc_name, 23, 1, 0, 0.17)
        doc_lines = VGroup(
            rtl_row(icon("file-earmark-check-fill", TEAL, 1.05),
                    big("أُقرّت وثيقة", size=56, color=TEAL), buff=0.38),
            doc_name).arrange(DOWN, buff=0.34)
        fit(doc_lines, 9.6).move_to([0, 0.58, 0])
        plaque = RoundedRectangle(
            corner_radius=0.3, width=doc_lines.width + 1.15,
            height=doc_lines.height + 0.7, fill_color="#12002B",
            fill_opacity=0.88, stroke_color=TEAL, stroke_width=4,
            stroke_opacity=0.9)
        plaque.move_to(doc_lines.get_center())
        not_law = rtl_row(icon("shield-exclamation", CORAL, 1.0),
                          big("مو قانون حماية نافذ", size=56,
                              color=CORAL), buff=0.4)
        # F3: the two closing lines touched at the centre; they
        # now stack centred with a full line of air between.
        fit(not_law, 7.4).move_to([0, -1.82, 0])
        binding = big("قراراتها ملزمة للوزارات؟", size=56, color=GOLD)
        fit(binding, 7.4).move_to([0, -2.86, 0])
        cine(self, p, headline("اجتماع اللجنة العليا", size=64),
             [(date, "rise"), (Group(plaque, doc_lines), "grow"),
              (not_law, "rise"), (binding, "pop")],
             head_x=1.9, head_max_width=8.2)
