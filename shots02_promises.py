"""Chapter 2 (S09-S17) — radical rebuild 2026-12-19 after independent
visual rejection (ch2 65.6). One scene that transforms, one hero,
one hero colour + muted support, very few words, no headline/corner
template on rebuilt shots, no section chip, no sources footer, logo
top-left. Passing shots (S12 S15 S17) kept, hero colour unified only.

WORD-LEVEL SYNC: every element/motion carries its literal spoken cue
word (build/cues-ch02_04.md). With scene.cue_times {(shot, cue): sec}
from ASR, show() waits to the exact stamp. Preview durations are not
final timing. Photos: assets/real/SOURCES-ch02_04.md.
"""
import hashlib
import math
import random
from functools import partial
from pathlib import Path

from manim import (BOLD, DOWN, LEFT, RIGHT, UP, Arc, ChangeDecimalToValue,
                   Circle, Create, DecimalNumber, Dot, FadeIn, FadeOut,
                   Group, ImageMobject, Line, MarkupText, Polygon, Rectangle,
                   Rotate, RoundedRectangle, Scene, SVGMobject, Text,
                   Transform, VGroup, VMobject)
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

from arabic_text import ar, write_rtl, pop_in
from common import (CORAL, GOLD, SKY, TEAL, VIOLET, crossfade_plate,
                    ensure_logo, header, headline, icon, num, rtl_row,
                    store_shot)
from theme import C

CREAM = "#FFF3D6"
MUTED = "#E6DEFF"  # brightened 2026-12-26: support text must not read dimmed
SHADOW = "#0A0018"
ASSETS = Path(__file__).resolve().parent / "assets" / "real" / "ch02_04"
GRADED = ASSETS / "graded"
GRADED.mkdir(parents=True, exist_ok=True)
INDIGO = (18, 0, 43)
W, H = 2560, 1440


# ---------------------------------------------------------------- plates
def _open(name):
    path = ASSETS / name
    if not path.exists():
        from media_selector import ensure_asset
        ensure_asset(f"ch02_04/{name}", fetch_remote=False)
    return Image.open(path).convert("RGB")


def _key(prefix, params):
    return f"{prefix}_{hashlib.md5(repr(params).encode()).hexdigest()[:12]}.jpg"


def _cover(img, w, h, focus=(0.5, 0.5), zoom=1.0):
    if zoom > 1.0:
        cw, ch = img.width / zoom, img.height / zoom
        x = int((img.width - cw) * focus[0]); y = int((img.height - ch) * focus[1])
        img = img.crop((x, y, int(x + cw), int(y + ch)))
    scale = max(w / img.width, h / img.height)
    img = img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)
    x = int((img.width - w) * focus[0]); y = int((img.height - h) * focus[1])
    return img.crop((x, y, x + w, y + h))


def _grade(img, darken, tint, sat=1.14, con=1.09):
    img = ImageEnhance.Color(img).enhance(sat)
    img = ImageEnhance.Contrast(img).enhance(con)
    img = ImageEnhance.Brightness(img).enhance(darken)
    return Image.blend(img, Image.new("RGB", img.size, INDIGO), tint)


def _vignette(img, strength=0.5):
    w, h = img.size
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).ellipse([-w * 0.25, -h * 0.35, w * 1.25, h * 1.35], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(w // 8))
    return Image.composite(img, Image.blend(img, Image.new("RGB", (w, h), (6, 0, 18)), strength), mask)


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


def _finish(img, scrims=(("bottom", 0.75, 0.45), ("top", 0.55, 0.32))):
    img = _vignette(img)
    for side, s, f in scrims:
        img = _scrim(img, side, s, f)
    return img


def _mob(img, key):
    out = GRADED / key
    img.save(out, quality=92)
    mob = ImageMobject(str(out))
    mob.set_width(14.222).set_height(8.0)
    return mob


def _cached(key):
    mob = ImageMobject(str(GRADED / key))
    mob.set_width(14.222).set_height(8.0)
    return mob


def plate(name, darken=0.55, tint=0.34, focus=(0.5, 0.5), sat=1.14,
          scrims=(("bottom", 0.88, 0.55), ("top", 0.62, 0.38)), zoom=1.0):
    key = _key(f"p_{Path(name).stem}", (darken, tint, focus, sat, scrims, zoom))
    if (GRADED / key).exists():
        return _cached(key)
    img = _grade(_cover(_open(name), W, H, focus, zoom), darken, tint, sat)
    return _mob(_finish(img, scrims), key)


def split2(right_name, left_name, darken=0.62, tint=0.3, seam=0.5,
           rfocus=(0.5, 0.5), lfocus=(0.5, 0.5),
           scrims=(("top", 0.8, 0.4), ("bottom", 0.85, 0.45)), rzoom=1.0, lzoom=1.0):
    key = _key(f"s_{Path(right_name).stem}_{Path(left_name).stem}",
               (darken, tint, seam, rfocus, lfocus, scrims, rzoom, lzoom))
    if (GRADED / key).exists():
        return _cached(key)
    r = _grade(_cover(_open(right_name), W, H, rfocus, rzoom), darken, tint)
    l = _grade(_cover(_open(left_name), W, H, lfocus, lzoom), darken, tint)
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rectangle([int(W * seam), 0, W, H], fill=255)
    img = Image.composite(r, l, mask.filter(ImageFilter.GaussianBlur(70)))
    return _mob(_finish(img, scrims), key)


def bleed(name, side="right", frac=0.58, darken=0.72, tint=0.22, focus=(0.5, 0.5), zoom=1.0):
    key = _key(f"b_{Path(name).stem}", (side, frac, darken, tint, focus, zoom))
    if (GRADED / key).exists():
        return _cached(key)
    base = Image.new("RGB", (W, H), (14, 1, 36))
    bd = ImageDraw.Draw(base)
    for x in range(W):
        t = x / W
        bd.line([x, 0, x, H], fill=(int(13 + 20 * t), int(1 + 7 * t), int(34 + 30 * t)))
    pw = int(W * frac)
    ph = _grade(_cover(_open(name), pw, H, focus, zoom), darken, tint, sat=1.16)
    mask = Image.new("L", (pw, H), 0)
    md = ImageDraw.Draw(mask)
    for x in range(pw):
        t = x / pw
        a = min(1.0, t / 0.36) if side == "right" else min(1.0, (1 - t) / 0.36)
        md.line([x, 0, x, H], fill=int(255 * a * a))
    base.paste(ph, (W - pw if side == "right" else 0, 0), mask.filter(ImageFilter.GaussianBlur(24)))
    return _mob(_finish(base, (("bottom", 0.7, 0.4), ("top", 0.5, 0.32))), key)


def glow2(color=(240, 180, 41), width=6.0, alpha=115):
    key = f"glow_{color[0]}_{color[1]}_{color[2]}_{alpha}.png"
    out = GRADED / key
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
    return mob


# ------------------------------------------------------- painted objects
def _base(name, darken, tint, focus=(0.5, 0.5), zoom=1.0, sat=1.12, blur=0, crop=None):
    img = _open(name)
    if crop:
        img = img.crop((int(img.width * crop[0]), int(img.height * crop[1]),
                        int(img.width * crop[2]), int(img.height * crop[3])))
    img = _cover(img, W, H, focus, zoom)
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(blur))
    return _grade(img, darken, tint, sat)


def _dark_canvas(top=(22, 4, 52), bottom=(8, 0, 24)):
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        d.line([0, y, W, y], fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    return img


def _glow_at(img, cx, cy, r, color, alpha=110):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(layer).ellipse([cx - r, cy - r, cx + r, cy + r], fill=color + (alpha,))
    return Image.alpha_composite(img.convert("RGBA"),
                                 layer.filter(ImageFilter.GaussianBlur(r // 2))).convert("RGB")


def _shadow(img, cx, cy, rx, ry, alpha=170):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(layer).ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(0, 0, 0, alpha))
    return Image.alpha_composite(img.convert("RGBA"),
                                 layer.filter(ImageFilter.GaussianBlur(36))).convert("RGB")


def _obj_mob(img, key, width):
    out = GRADED / key
    img.save(out)
    mob = ImageMobject(str(out))
    mob.set_width(width)
    return mob


def phone_obj(width=3.4, top=(20, 90, 92), bottom=(16, 10, 62), rim=(45, 212, 191),
              dots=True, tilt=0):
    """Smartphone hero object: glowing screen, soft shadow, app dots."""
    w, h = 640, 1300
    canvas = Image.new("RGBA", (w + 260, h + 260), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (w, h), (0, 0, 0, 215))
    sm = Image.new("L", (w, h), 0)
    ImageDraw.Draw(sm).rounded_rectangle([0, 0, w, h], 92, fill=255)
    shadow.putalpha(sm.filter(ImageFilter.GaussianBlur(42)))
    canvas.alpha_composite(shadow, (130, 158))
    glow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).rounded_rectangle([96, 96, 96 + w + 68, 96 + h + 68], 120,
                                           fill=rim + (86,))
    canvas.alpha_composite(glow.filter(ImageFilter.GaussianBlur(52)), (0, 0))
    body = Image.new("RGBA", (w, h), (14, 12, 28, 255))
    screen = Image.new("RGB", (w - 40, h - 40))
    sd = ImageDraw.Draw(screen)
    for y in range(screen.height):
        t = y / screen.height
        sd.line([0, y, screen.width, y],
                fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    # light pool upper screen
    pool = Image.new("RGBA", screen.size, (0, 0, 0, 0))
    ImageDraw.Draw(pool).ellipse([-160, -260, screen.width + 160, 620], fill=(190, 255, 240, 52))
    screen = Image.alpha_composite(screen.convert("RGBA"),
                                   pool.filter(ImageFilter.GaussianBlur(70))).convert("RGB")
    smask = Image.new("L", screen.size, 0)
    ImageDraw.Draw(smask).rounded_rectangle([0, 0, *screen.size], 72, fill=255)
    body.paste(screen, (20, 20), smask)
    d = ImageDraw.Draw(body, "RGBA")
    d.rounded_rectangle([0, 0, w, h], 92, outline=rim + (235,), width=7)
    d.rounded_rectangle([w // 2 - 86, 42, w // 2 + 86, 78], 18, fill=(6, 5, 16, 255))
    if dots:
        random.seed(9)
        for row in range(4):
            for col in range(3):
                x, y = 76 + col * 172, 560 + row * 172
                d.rounded_rectangle([x, y, x + 118, y + 118], 34, fill=(255, 255, 255, 34),
                                    outline=(255, 255, 255, 66), width=3)
                d.ellipse([x + 36, y + 36, x + 82, y + 82], fill=(255, 255, 255, 92))
    d.rounded_rectangle([w // 2 - 120, h - 104, w // 2 + 120, h - 86], 9,
                        fill=(230, 230, 245, 220))
    bmask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(bmask).rounded_rectangle([0, 0, w, h], 92, fill=255)
    body.putalpha(bmask)
    canvas.alpha_composite(body, (130, 118))
    if tilt:
        canvas = canvas.rotate(tilt, resample=Image.BICUBIC, expand=True)
    key = f"phone_r2_{top[1]}_{rim[0]}_{tilt}.png"
    return _obj_mob(canvas, key, width)


def coin_obj(width=4.2):
    """One real gold coin extracted from the white-background hoard photo."""
    src = _open("gold_coins.jpg")
    box = (int(src.width * 0.292), int(src.height * 0.222),
           int(src.width * 0.436), int(src.height * 0.428))
    coin = src.crop(box)
    s = max(coin.size)
    canvas = Image.new("RGBA", (s + 320, s + 320), (0, 0, 0, 0))
    glow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([60, 60, s + 260, s + 260], fill=(240, 180, 41, 105))
    canvas.alpha_composite(glow.filter(ImageFilter.GaussianBlur(72)), (0, 0))
    mask = Image.new("L", coin.size, 0)
    ImageDraw.Draw(mask).ellipse([6, 6, coin.width - 6, coin.height - 6], fill=255)
    coin = ImageEnhance.Color(coin).enhance(1.12)
    coin = ImageEnhance.Contrast(coin).enhance(1.06)
    rgba = coin.convert("RGBA")
    rgba.putalpha(mask.filter(ImageFilter.GaussianBlur(3)))
    canvas.alpha_composite(rgba, (160 + (s - coin.width) // 2, 160 + (s - coin.height) // 2))
    d = ImageDraw.Draw(canvas, "RGBA")
    cx, cy = canvas.width // 2, canvas.height // 2
    r = min(coin.size) // 2
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(255, 220, 140, 190), width=6)
    return _obj_mob(canvas, "coin_r.png", width)


def droplet_obj(width=1.5):
    w, h = 520, 720
    canvas = Image.new("RGBA", (w + 240, h + 240), (0, 0, 0, 0))
    glow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([40, 180, w + 200, h + 220], fill=(240, 180, 41, 110))
    canvas.alpha_composite(glow.filter(ImageFilter.GaussianBlur(60)), (0, 0))
    drop = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(drop)
    pts = []
    for i in range(101):
        t = i / 100 * 2 * math.pi
        # teardrop param
        x = w / 2 + (w * 0.42) * math.sin(t) * (math.sin(t / 2) ** 3 if False else 1)
        y = h * 0.52 - (h * 0.48) * math.cos(t)
        x = w / 2 + (w * 0.44) * math.sin(t) * (0.55 + 0.45 * (y / h))
        pts.append((x, y))
    grad = Image.new("RGB", (w, h))
    gd = ImageDraw.Draw(grad)
    for y in range(h):
        t = y / h
        gd.line([0, y, w, y], fill=(int(255 - 60 * t), int(205 - 85 * t), int(90 - 55 * t)))
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).polygon(pts, fill=255)
    drop.paste(grad, (0, 0), mask.filter(ImageFilter.GaussianBlur(2)))
    d = ImageDraw.Draw(drop, "RGBA")
    d.ellipse([w * 0.30, h * 0.52, w * 0.44, h * 0.72], fill=(255, 246, 210, 150))
    drop = drop.filter(ImageFilter.GaussianBlur(1))
    canvas.alpha_composite(drop, (120, 110))
    return _obj_mob(canvas, "droplet_r.png", width)


# ------------------------------------------------- rich real-media objects
# Fix round 2026-12-19b (independent beauty/Shuhra evaluator): heroes are
# real photographs with depth (shadow, rim light, glass), never flat
# icons/cards on void. Paths are relative to assets/real/ch02_04, so
# "../ch05_07/x.jpg" reaches sibling chapter assets (documented in
# SOURCES-ch02_04.md, fix-round section).
def _open_rel(rel):
    path = ASSETS / rel
    if not path.exists():
        from media_selector import ensure_asset
        ensure_asset(f"ch02_04/{rel}", fetch_remote=False)
    return Image.open(path).convert("RGB")


def ext_plate(rel, darken=0.66, tint=0.28, focus=(0.5, 0.5), sat=1.16,
              scrims=(("bottom", 0.82, 0.46), ("top", 0.58, 0.34)),
              zoom=1.0, blur=0, crop=None, con=1.10):
    key = _key("xp_" + rel.replace("/", "_"),
               (darken, tint, focus, sat, scrims, zoom, blur, crop, con))
    if (GRADED / key).exists():
        return _cached(key)
    img = _open_rel(rel)
    if crop:
        img = img.crop((int(img.width * crop[0]), int(img.height * crop[1]),
                        int(img.width * crop[2]), int(img.height * crop[3])))
    img = _cover(img, W, H, focus, zoom)
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(blur))
    img = ImageEnhance.Color(img).enhance(sat)
    img = ImageEnhance.Contrast(img).enhance(con)
    img = ImageEnhance.Brightness(img).enhance(darken)
    img = Image.blend(img, Image.new("RGB", img.size, INDIGO), tint)
    # warm key light from upper right, cool fill lower left: depth
    img = _glow_at(img, int(W * 0.78), int(H * 0.22), 900, (255, 190, 110), 42)
    img = _glow_at(img, int(W * 0.14), int(H * 0.9), 800, (70, 90, 200), 36)
    return _mob(_finish(img, scrims), key)


def _rgb(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) if isinstance(c, str) else c


def photo_obj(rel, width=4.0, ratio=1.25, radius=44, rim=(240, 180, 41),
              tilt=0, focus=(0.5, 0.5), zoom=1.0, darken=0.96, sat=1.14,
              bottom_shade=0.55):
    """Foreground photograph with real depth: drop shadow, coloured rim,
    glass sheen, bottom gradient for labels. ratio = height/width."""
    rim = _rgb(rim)
    key = _key("po_" + rel.replace("/", "_"),
               (ratio, radius, rim, tilt, focus, zoom, darken, sat, bottom_shade))[:-4] + ".png"
    w = 900; h = int(w * ratio)
    img = _cover(_open_rel(rel), w, h, focus, zoom)
    img = ImageEnhance.Color(img).enhance(sat)
    img = ImageEnhance.Contrast(img).enhance(1.08)
    img = ImageEnhance.Brightness(img).enhance(darken)
    if bottom_shade:
        img = _scrim(img, "bottom", bottom_shade, 0.42)
    canvas = Image.new("RGBA", (w + 240, h + 240), (0, 0, 0, 0))
    glow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).rounded_rectangle([70, 70, w + 170, h + 170],
                                           radius + 30, fill=rim + (70,))
    canvas.alpha_composite(glow.filter(ImageFilter.GaussianBlur(46)), (0, 0))
    shadow = Image.new("RGBA", (w, h), (0, 0, 0, 215))
    sm = Image.new("L", (w, h), 0)
    ImageDraw.Draw(sm).rounded_rectangle([0, 0, w, h], radius, fill=255)
    shadow.putalpha(sm.filter(ImageFilter.GaussianBlur(34)))
    canvas.alpha_composite(shadow, (120, 148))
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w, h], radius, fill=255)
    photo = img.convert("RGBA"); photo.putalpha(mask)
    canvas.alpha_composite(photo, (120, 110))
    d = ImageDraw.Draw(canvas, "RGBA")
    d.rounded_rectangle([120, 110, 120 + w, 110 + h], radius,
                        outline=rim + (240,), width=7)
    # glass sheen diagonal
    sheen = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sheen).polygon([(0, 0), (w * 0.55, 0), (w * 0.18, h), (0, h)],
                                  fill=(255, 255, 255, 26))
    sheen.putalpha(Image.composite(sheen.split()[3], Image.new("L", (w, h), 0), mask))
    canvas.alpha_composite(sheen, (120, 110))
    if tilt:
        canvas = canvas.rotate(tilt, resample=Image.BICUBIC, expand=True)
    return _obj_mob(canvas, key, width)


def disc_obj(rel, diam=2.6, rim=(240, 180, 41), focus=(0.5, 0.5), zoom=1.0,
             darken=1.0):
    rim = _rgb(rim)
    key = _key("disc2_" + rel.replace("/", "_"), (rim, focus, zoom, darken))[:-4] + ".png"
    s = 800
    img = _cover(_open_rel(rel), s, s, focus, zoom)
    img = ImageEnhance.Color(img).enhance(1.16)
    img = ImageEnhance.Contrast(img).enhance(1.08)
    img = ImageEnhance.Brightness(img).enhance(darken)
    canvas = Image.new("RGBA", (s + 220, s + 220), (0, 0, 0, 0))
    glow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([40, 40, s + 180, s + 180], fill=rim + (86,))
    canvas.alpha_composite(glow.filter(ImageFilter.GaussianBlur(52)), (0, 0))
    mask = Image.new("L", (s, s), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, s, s], fill=255)
    photo = img.convert("RGBA"); photo.putalpha(mask.filter(ImageFilter.GaussianBlur(2)))
    canvas.alpha_composite(photo, (110, 118))
    d = ImageDraw.Draw(canvas, "RGBA")
    d.ellipse([110, 118, 110 + s, 118 + s], outline=rim + (245,), width=10)
    d.ellipse([126, 134, 94 + s, 102 + s], outline=(255, 255, 255, 70), width=3)
    sheen = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(sheen).ellipse([110 + s * 0.16, 118 + s * 0.08,
                                   110 + s * 0.62, 118 + s * 0.36],
                                  fill=(255, 255, 255, 36))
    canvas = Image.alpha_composite(canvas, sheen.filter(ImageFilter.GaussianBlur(24)))
    return _obj_mob(canvas, key, diam)


def _app_glyph(d, kind, cx, cy, r, col):
    """One recognisable app glyph (shield/card/calendar/bell/chart/doc)
    drawn in white on its coloured tile -- never a bare dot."""
    wht = (255, 255, 255, 245)
    if kind == 0:      # shield + check
        d.polygon([(cx, cy - r), (cx + r * 0.82, cy - r * 0.62),
                   (cx + r * 0.82, cy + r * 0.25), (cx, cy + r),
                   (cx - r * 0.82, cy + r * 0.25), (cx - r * 0.82, cy - r * 0.62)],
                  fill=wht)
        d.line([(cx - r * 0.42, cy), (cx - r * 0.12, cy + r * 0.34),
                (cx + r * 0.48, cy - r * 0.36)], fill=col + (255,), width=max(5, int(r * 0.22)))
    elif kind == 1:    # payment card
        d.rounded_rectangle([cx - r, cy - r * 0.68, cx + r, cy + r * 0.68], int(r * 0.22), fill=wht)
        d.rectangle([cx - r, cy - r * 0.34, cx + r, cy - r * 0.05], fill=col + (255,))
        d.rounded_rectangle([cx - r * 0.72, cy + r * 0.22, cx - r * 0.1, cy + r * 0.42],
                            int(r * 0.1), fill=col + (200,))
    elif kind == 2:    # calendar
        d.rounded_rectangle([cx - r * 0.88, cy - r * 0.8, cx + r * 0.88, cy + r * 0.88],
                            int(r * 0.2), fill=wht)
        d.rectangle([cx - r * 0.88, cy - r * 0.8, cx + r * 0.88, cy - r * 0.28], fill=col + (255,))
        for dx in (-0.45, 0.0, 0.45):
            for dy in (0.08, 0.48):
                d.ellipse([cx + dx * r - r * 0.13, cy + dy * r - r * 0.13,
                           cx + dx * r + r * 0.13, cy + dy * r + r * 0.13], fill=col + (220,))
    elif kind == 3:    # bell
        d.pieslice([cx - r * 0.78, cy - r * 0.95, cx + r * 0.78, cy + r * 0.62],
                   180, 360, fill=wht)
        d.rectangle([cx - r * 0.78, cy - r * 0.18, cx + r * 0.78, cy + r * 0.42], fill=wht)
        d.rounded_rectangle([cx - r * 0.95, cy + r * 0.42, cx + r * 0.95, cy + r * 0.62],
                            int(r * 0.1), fill=wht)
        d.ellipse([cx - r * 0.22, cy + r * 0.66, cx + r * 0.22, cy + r * 1.05], fill=wht)
    elif kind == 4:    # chart bars
        for i, hh in enumerate((0.55, 0.95, 1.35)):
            x = cx + (i - 1) * r * 0.62
            d.rounded_rectangle([x - r * 0.22, cy + r * 0.75 - hh * r, x + r * 0.22,
                                 cy + r * 0.75], int(r * 0.1), fill=wht)
    else:              # document
        d.rounded_rectangle([cx - r * 0.68, cy - r * 0.95, cx + r * 0.68, cy + r * 0.95],
                            int(r * 0.16), fill=wht)
        for i, ln in enumerate((0.85, 0.62, 0.85, 0.45)):
            y = cy - r * 0.5 + i * r * 0.36
            d.rounded_rectangle([cx - r * 0.42, y, cx - r * 0.42 + ln * r * 0.84,
                                 y + r * 0.16], int(r * 0.08), fill=col + (210,))


def phone_rich(width=3.5, header_rel=None, top=(18, 96, 88),
               bottom=(14, 8, 52), rim=(45, 212, 191), tilt=0,
               tiles=((240, 180, 41), (251, 113, 133), (45, 212, 191),
                      (86, 180, 233), (167, 139, 250), (74, 222, 128))):
    """Phone hero with a believable app screen: photo header, search
    pill, service tiles carrying real glyphs (shield/card/calendar/
    bell/chart/document) with label bars, a notification badge and a
    bottom nav. Three layout variants rotate by header/colour so the
    same phone never repeats verbatim across shots (fix2: the old
    coloured-dot grid read as a placeholder)."""
    rim = _rgb(rim)
    variant = (sum(str(header_rel).encode()) + top[0] + top[1]) % 3
    key = _key("phr4_" + str(header_rel).replace("/", "_"),
               (top, bottom, rim, tilt, tiles, variant))[:-4] + ".png"
    w, h = 640, 1300
    canvas = Image.new("RGBA", (w + 280, h + 280), (0, 0, 0, 0))
    glow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).rounded_rectangle([80, 80, w + 200, h + 200], 130,
                                           fill=rim + (80,))
    canvas.alpha_composite(glow.filter(ImageFilter.GaussianBlur(54)), (0, 0))
    shadow = Image.new("RGBA", (w, h), (0, 0, 0, 220))
    sm = Image.new("L", (w, h), 0)
    ImageDraw.Draw(sm).rounded_rectangle([0, 0, w, h], 92, fill=255)
    shadow.putalpha(sm.filter(ImageFilter.GaussianBlur(40)))
    canvas.alpha_composite(shadow, (140, 166))
    body = Image.new("RGBA", (w, h), (12, 10, 26, 255))
    screen = Image.new("RGB", (w - 36, h - 36))
    sd = ImageDraw.Draw(screen, "RGBA")
    for y in range(screen.height):
        t = y / screen.height
        sd.line([0, y, screen.width, y],
                fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
    sw = screen.width
    if header_rel:
        head = _cover(_open_rel(header_rel), sw, 400, (0.5, 0.42))
        head = ImageEnhance.Color(head).enhance(1.15)
        head = _scrim(head, "bottom", 0.78, 0.6)
        screen.paste(head, (0, 0))
        sd = ImageDraw.Draw(screen, "RGBA")
    # status bar: time pill left, signal/wifi/battery right
    sd.rounded_rectangle([34, 30, 118, 58], 14, fill=(8, 6, 20, 150))
    sd.rounded_rectangle([48, 40, 104, 48], 4, fill=(255, 255, 255, 220))
    for i in range(4):
        sd.rounded_rectangle([sw - 196 + i * 18, 52 - i * 7, sw - 184 + i * 18, 56],
                             3, fill=(255, 255, 255, 220))
    sd.rounded_rectangle([sw - 104, 34, sw - 40, 56], 7, outline=(255, 255, 255, 220), width=3)
    sd.rounded_rectangle([sw - 98, 39, sw - 58, 51], 4, fill=(74, 222, 128, 255))
    # search pill overlapping the header foot
    sd.rounded_rectangle([36, 368, sw - 36, 438], 35, fill=(255, 255, 255, 238))
    sd.ellipse([sw - 118, 386, sw - 82, 422], outline=(90, 90, 120, 255), width=7)
    sd.line([sw - 88, 418, sw - 68, 438 - 8], fill=(90, 90, 120, 255), width=8)
    sd.rounded_rectangle([70, 396, 300, 412], 8, fill=(150, 150, 175, 200))
    order = list(range(6))
    order = order[variant * 2:] + order[:variant * 2]
    cols = [tiles[i] for i in order]
    def tile(x, y, tw, th, kind, col, badge=False):
        sd.rounded_rectangle([x, y, x + tw, y + th], 34, fill=(255, 255, 255, 34),
                             outline=col + (215,), width=4)
        sd.rounded_rectangle([x + tw / 2 - 52, y + 26, x + tw / 2 + 52, y + 130],
                             30, fill=col + (242,))
        _app_glyph(sd, kind, x + tw / 2, y + 78, 34, col)
        sd.rounded_rectangle([x + 44, y + th - 54, x + tw - 44, y + th - 36], 9,
                             fill=(255, 243, 214, 210))
        sd.rounded_rectangle([x + 70, y + th - 28, x + tw - 70, y + th - 16], 6,
                             fill=(255, 255, 255, 110))
        if badge:
            sd.ellipse([x + tw - 58, y + 14, x + tw - 14, y + 58],
                       fill=(226, 59, 59, 255), outline=(255, 255, 255, 255), width=4)
    if variant == 1:
        # list rows: glyph chip + two text lines + chevron
        for i in range(4):
            x, y, tw, th = 36, 478 + i * 168, sw - 72, 140
            col = cols[i]
            sd.rounded_rectangle([x, y, x + tw, y + th], 32, fill=(255, 255, 255, 34),
                                 outline=col + (200,), width=4)
            sd.rounded_rectangle([x + tw - 128, y + 26, x + tw - 40, y + 114], 26,
                                 fill=col + (242,))
            _app_glyph(sd, order[i], x + tw - 84, y + 70, 30, col)
            sd.rounded_rectangle([x + 120, y + 42, x + tw - 170, y + 62], 10,
                                 fill=(255, 243, 214, 215))
            sd.rounded_rectangle([x + 190, y + 82, x + tw - 170, y + 98], 8,
                                 fill=(255, 255, 255, 115))
            sd.line([(x + 62, y + 48), (x + 38, y + 70), (x + 62, y + 92)],
                    fill=(255, 255, 255, 190), width=9)
    elif variant == 2:
        # hero service card + 2x2 grid
        col = cols[0]
        sd.rounded_rectangle([36, 478, sw - 36, 700], 36, fill=col + (235,))
        _app_glyph(sd, order[0], sw - 130, 589, 58, col)
        sd.rounded_rectangle([70, 540, 330, 568], 14, fill=(255, 255, 255, 235))
        sd.rounded_rectangle([120, 592, 330, 614], 11, fill=(255, 255, 255, 160))
        sd.rounded_rectangle([70, 636, 220, 676], 20, fill=(10, 8, 30, 190))
        for i in range(4):
            tile(36 + (i % 2) * 276, 734 + (i // 2) * 226, 252, 198,
                 order[i + 1], cols[i + 1], badge=(i == 1))
    else:
        for i in range(6):
            tile(36 + (i % 2) * 276, 478 + (i // 2) * 226, 252, 198,
                 order[i], cols[i], badge=(i == 3))
    # bottom nav: four glyphs, first lit
    sd.rectangle([0, screen.height - 118, sw, screen.height], fill=(8, 6, 24, 190))
    for i, kind in enumerate((0, 5, 3, 4)):
        cx = sw - 90 - i * 138
        col = rim if i == 0 else (170, 170, 200)
        if i == 0:
            sd.ellipse([cx - 42, screen.height - 104, cx + 42, screen.height - 20],
                       fill=rim + (70,))
        _app_glyph(sd, kind, cx, screen.height - 62, 24, col)
    smask = Image.new("L", screen.size, 0)
    ImageDraw.Draw(smask).rounded_rectangle([0, 0, *screen.size], 74, fill=255)
    body.paste(screen, (18, 18), smask)
    d = ImageDraw.Draw(body, "RGBA")
    d.rounded_rectangle([0, 0, w, h], 92, outline=rim + (240,), width=7)
    d.rounded_rectangle([w // 2 - 84, 40, w // 2 + 84, 74], 17, fill=(6, 5, 16, 255))
    sheen = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sheen).polygon([(0, 0), (w * 0.52, 0), (w * 0.16, h), (0, h)],
                                  fill=(255, 255, 255, 22))
    body = Image.alpha_composite(body, sheen)
    bmask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(bmask).rounded_rectangle([0, 0, w, h], 92, fill=255)
    body.putalpha(bmask)
    canvas.alpha_composite(body, (140, 126))
    if tilt:
        canvas = canvas.rotate(tilt, resample=Image.BICUBIC, expand=True)
    return _obj_mob(canvas, key, width)

def split_rel(right_rel, left_rel, darken=0.66, tint=0.28, seam=0.5,
              rfocus=(0.5, 0.5), lfocus=(0.5, 0.5), rzoom=1.0, lzoom=1.0,
              rsat=1.16, lsat=1.16, rblur=0, lblur=0,
              scrims=(("top", 0.62, 0.36), ("bottom", 0.86, 0.46))):
    """Two real worlds in one frame, soft seam, no card borders.
    Paths relative to assets/real/ch02_04 (../ reaches siblings)."""
    key = _key("xs_" + right_rel.replace("/", "_") + "_" + left_rel.replace("/", "_"),
               (darken, tint, seam, rfocus, lfocus, rzoom, lzoom, rsat, lsat,
                rblur, lblur, scrims))
    if (GRADED / key).exists():
        return _cached(key)
    def side(rel, focus, zoom, sat, blur):
        img = _cover(_open_rel(rel), W, H, focus, zoom)
        if blur:
            img = img.filter(ImageFilter.GaussianBlur(blur))
        return _grade(img, darken, tint, sat)
    r = side(right_rel, rfocus, rzoom, rsat, rblur)
    l = side(left_rel, lfocus, lzoom, lsat, lblur)
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rectangle([int(W * seam), 0, W, H], fill=255)
    img = Image.composite(r, l, mask.filter(ImageFilter.GaussianBlur(46)))
    # a hair of darkness on the seam so the two worlds read as two
    seam_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(seam_layer).rectangle(
        [int(W * seam) - 26, 0, int(W * seam) + 26, H], fill=(4, 0, 16, 120))
    img = Image.alpha_composite(
        img.convert("RGBA"), seam_layer.filter(ImageFilter.GaussianBlur(30))).convert("RGB")
    return _mob(_finish(img, scrims), key)


def qmark(size=120, color=GOLD):
    """Arabic ؟ — Noto Kufi's glyph is the Latin shape, so the mark
    alone is set in Noto Naskh Arabic where ؟ is truly mirrored."""
    return VGroup(MarkupText("؟", font="Noto Naskh Arabic",
                             weight=BOLD, font_size=size, color=color))


def question_row(text, size=64, color=CREAM, qcolor=None):
    """Arabic question with a true Arabic ؟ at its left end."""
    return rtl_row(big(text, size=size, color=color),
                   qmark(size=int(size * 1.15), color=qcolor or color), buff=0.18)


def iraq_map_mob(height=3.4, fill=TEAL, stroke=GOLD):
    """Glowing Iraq outline: the Iraq path isolated at runtime from
    the licensed NordNordWest location map in extra-sources
    (CC BY-SA 3.0 DE; see IMAGE-SOURCES.md)."""
    import re as _re
    src = ASSETS / ".." / "extra-sources" / "s18-iraq-map-nordnordwest.svg"
    out = GRADED / "iraq_only.svg"
    if not out.exists():
        svg = src.read_text(encoding="utf-8")
        m = _re.search(r'<path[^>]*fill="#FEFEE9"[^>]*d="([^"]+)"', svg, _re.S)
        if m is None:
            m = _re.search(r'<path[^>]*d="([^"]+)"[^>]*fill="#FEFEE9"', svg, _re.S)
        d = m.group(1)
        out.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1240.172 1263.234">'
            f'<path d="{d}" fill="#2DD4BF" fill-opacity="0.85" '
            'stroke="#F0B429" stroke-width="7" stroke-linejoin="round"/></svg>',
            encoding="utf-8")
    mob = SVGMobject(str(out))
    mob.set_height(height)
    mob.set_fill(fill, opacity=0.82)
    mob.set_stroke(stroke, width=5, opacity=0.95)
    return mob


def phone_black(width=3.2, rim=(45, 212, 191), tilt=0):
    """Black glowing handset, empty screen — Arabic words are laid
    on it as real text by the shot, never grey placeholder bars."""
    return phone_obj(width=width, top=(10, 14, 34), bottom=(4, 2, 18),
                     rim=rim, dots=False, tilt=tilt)


def plaque(width, height, color=GOLD, fill="#140A33", opacity=0.88):
    """Translucent glass plaque behind a label (depth, not a flat card)."""
    from manim import RoundedRectangle as _RR
    return _RR(corner_radius=0.18, width=width, height=height,
               fill_color=fill, fill_opacity=opacity,
               stroke_color=color, stroke_width=4, stroke_opacity=0.85)


# ------------------------------------------------------------------ type

def _nest_ba_dot(mob, size):
    """helium14-F1 root fix (STANDARDS 2): Noto Kufi sets the dot of
    an initial/medial ba tooth 0.056em right of the tooth centre
    (measured at font_size=72: tooth 0.279em wide, dot centre
    +0.056em), so before a lam-alef («بلا») the dot protrudes past
    the word start and reads as a stray full stop. Centre any lone
    below-tooth dot on its tooth, in the shared text builder, so
    every «بلا/بيان/بالدولار» in every shot is fixed at once.
    Geometry only: a narrow body (<0.35em) with exactly one small
    detached subpath below it whose centre sits >0.03em right of
    the body centre. Ya (two dots), jeem (wide body, dot already
    centred) and final ba (wide bowl) never match."""
    em = size / 72
    for glyph in mob.submobjects:
        subs = glyph.get_subpaths()
        if len(subs) < 2:
            continue
        boxes = [(s[:, 0].min(), s[:, 0].max(),
                  s[:, 1].min(), s[:, 1].max()) for s in subs]
        main = max(range(len(boxes)),
                   key=lambda i: (boxes[i][1] - boxes[i][0])
                   * (boxes[i][3] - boxes[i][2]))
        mx0, mx1, my0, my1 = boxes[main]
        if mx1 - mx0 > 0.35 * em:
            continue
        below = [i for i, b in enumerate(boxes)
                 if i != main and b[3] < my0
                 and b[1] - b[0] < 0.25 * em and b[3] - b[2] < 0.25 * em]
        if len(below) != 1:
            continue
        i = below[0]
        dx = (mx0 + mx1) / 2 - (boxes[i][0] + boxes[i][1]) / 2
        if dx > -0.03 * em:
            continue
        pts = glyph.points.copy()
        start = sum(len(s) for s in subs[:i])
        pts[start:start + len(subs[i]), 0] += dx
        glyph.set_points(pts)
    return mob

from common import big as _common_big, bignum as _common_bignum


def big(text, size=72, color=CREAM):
    return VGroup(_common_big(text, size=size, color=color))


def bignum(text, size=180, color=GOLD):
    return VGroup(_common_bignum(text, size=size, color=color))


def counter(value, size=170, color=GOLD, decimals=0, group_with_commas=False):
    # helium6-A: thousands separator only where asked (S12 1,048);
    # years (S10 2021) and small counts stay bare.
    mob = DecimalNumber(value, num_decimal_places=decimals,
                        group_with_commas=group_with_commas,
                        mob_class=partial(Text, font="Noto Kufi Arabic", weight=BOLD),
                        font_size=size, color=color)
    mob._final = value
    return mob


def support_icon(name, color, height=0.85):
    return icon(name, color, height)


def person(height=2.2, color="#0B0620", rim=TEAL, opacity=1.0):
    """Queue silhouette: head + shoulders, rim-lit."""
    head = Circle(radius=height * 0.16, fill_color=color, fill_opacity=opacity,
                  stroke_color=rim, stroke_width=1.6, stroke_opacity=0.4 * opacity)
    head.move_to([0, height * 0.34, 0])
    body = Polygon([-height * 0.30, -height * 0.5, 0], [-height * 0.24, height * 0.10, 0],
                   [-height * 0.10, height * 0.20, 0], [height * 0.10, height * 0.20, 0],
                   [height * 0.24, height * 0.10, 0], [height * 0.30, -height * 0.5, 0],
                   fill_color=color, fill_opacity=opacity,
                   stroke_color=rim, stroke_width=1.6, stroke_opacity=0.4 * opacity)
    return VGroup(body, head)


def stamp_mob(lines, color="#E23B3B", width=4.6, rot=-0.13):
    """Ink stamp: double border + lines, distressed by low opacity edge."""
    texts = VGroup(*[big(t, size=64, color=color) if not t.replace(".", "").isdigit()
                     else bignum(t, size=92, color=color) for t in lines]
                   ).arrange(DOWN, buff=0.14)
    w = max(width, texts.width + 0.9)
    h = texts.height + 0.75
    outer = RoundedRectangle(corner_radius=0.18, width=w, height=h, fill_opacity=0,
                             stroke_color=color, stroke_width=11, stroke_opacity=0.92)
    inner = RoundedRectangle(corner_radius=0.12, width=w - 0.28, height=h - 0.28,
                             fill_opacity=0, stroke_color=color, stroke_width=4,
                             stroke_opacity=0.75)
    mob = VGroup(outer, inner, texts)
    mob.rotate(rot)
    return mob


def bar(width, height, color, opacity=1.0):
    return Rectangle(width=width, height=height, fill_color=color,
                     fill_opacity=opacity, stroke_width=0)


def path_mob(pts, color=GOLD, width=7, glow_width=24):
    glow = VMobject(color=color, stroke_width=glow_width, stroke_opacity=0.3)
    glow.set_points_as_corners(pts)
    line = VMobject(color=color, stroke_width=width)
    line.set_points_as_corners(pts)
    return VGroup(glow, line)


# ------------------------------------------------------------- show/cues
def show(scene, shot_id, plate_mob, head, steps):
    """steps: [(cue, mob, kind)] spoken order. Kinds: rise fade pop draw
    growx growy count pulse zoom write stamp tug orbit from none.
    'from' reads mob._from_shift/_from_scale/_from_rot (initial state).
    Still = settled state. Animate: cue-stamp waits, plate parallax,
    direct crossfade into the next shot. Logo persists top-left,
    always frontmost."""
    scene.camera.background_color = C.BG
    logo = header()
    if head is not None:
        if head.width > 10.6:
            head.scale(10.6 / head.width)
        head.to_edge(UP, buff=0.42)
        head.set_x(0.55)
    mobs = [m for _, m, _ in steps if m is not None]
    if not getattr(scene, "animate_mode", False):
        scene.add(plate_mob, *mobs, *([head] if head is not None else []), logo)
        return
    ensure_logo(scene)
    cue_times = getattr(scene, "cue_times", None) or {}

    def wait_cue(cue):
        # helium8-A: shots moved across chapters (S23/S25/S26/S27/S30
        # now montage after the customs comparison in Chapter05)
        # carry string keys "S27:مية" in that chapter's cue table.
        t = cue_times.get((shot_id, cue),
                          cue_times.get(f"{shot_id}:{cue}"))
        if t is not None and t > scene.time:
            scene.wait(t - scene.time)

    crossfade_plate(scene, plate_mob, run_time=0.7)
    plate_mob.add_updater(lambda m, dt: m.scale(1 + 0.006 * dt))
    if head is not None:
        wait_cue(steps[0][0] if steps else shot_id)
        scene.play(write_rtl(head), run_time=0.8)
    for cue, mob, kind in steps:
        if mob is None or kind == "none":
            continue
        wait_cue(cue)
        if kind == "draw":
            # Create only accepts VMobjects: a group may carry a photo
            # halo (S12) or nested path groups (S16/S22). Draw the
            # vector leaves, fade the raster leaves in with them, then
            # swap in the settled group so store_shot keeps identity.
            def _leaves(m):
                if not m.submobjects:
                    return [m]
                out = []
                for s in m.submobjects:
                    out += _leaves(s)
                return out
            leaves = _leaves(mob)
            # Create() on a FILLED shape (text glyph, map, dot) draws
            # its border then fills grey-to-full = dimmed words.
            # Only stroke-only paths are drawn; everything filled or
            # raster pops in at full opacity (Mustafa 2026-12-26).
            def _anim(m):
                if isinstance(m, VMobject) and m.get_fill_opacity() == 0:
                    return Create(m)
                return pop_in(m)
            scene.play(*[_anim(m) for m in leaves], run_time=1.1)
            for m in leaves:
                scene.remove(m)
            scene.add(mob)
        elif kind == "growx":
            # Grow leftwards from a fixed RIGHT edge (RTL). Direct
            # stretch, no restore(): restore colour-interpolation
            # crashes on ImageMobject leaves (S25 domino photos).
            from manim import Animation as _Anim2
            right_x = mob.get_right()[0]; cy = mob.get_center()[1]
            state = {"f": 1.0}
            class _GrowX(_Anim2):
                def interpolate_mobject(self, alpha):
                    f = 0.02 + 0.98 * alpha
                    mob.stretch(f / state["f"], 0)
                    state["f"] = f
                    mob.shift([right_x - mob.get_right()[0],
                               cy - mob.get_center()[1], 0])
            scene.add(mob)
            scene.play(pop_in(mob), _GrowX(mob), run_time=0.9)
        elif kind == "growy":
            from manim import Animation as _Anim2
            bot_y = mob.get_bottom()[1]; cx = mob.get_center()[0]
            state = {"f": 1.0}
            class _GrowY(_Anim2):
                def interpolate_mobject(self, alpha):
                    f = 0.02 + 0.98 * alpha
                    mob.stretch(f / state["f"], 1)
                    state["f"] = f
                    mob.shift([cx - mob.get_center()[0],
                               bot_y - mob.get_bottom()[1], 0])
            scene.add(mob)
            scene.play(pop_in(mob), _GrowY(mob), run_time=1.0)
        elif kind == "count":
            # The counter may sit inside a group with its photo/date
            # (S11, S21): find it by its _final, count it in place and
            # reveal the rest of the group alongside.
            def _find(m):
                if hasattr(m, "_final"):
                    return m
                for s in m.submobjects:
                    hit = _find(s)
                    if hit is not None:
                        return hit
                return None
            cnt = _find(mob)
            if cnt is None:
                scene.play(pop_in(mob), run_time=0.6)
            else:
                # Mustafa 2026-12-26: counting is RTL -- the RIGHT
                # edge (units digit) is anchored for the whole count,
                # new digits appear to its LEFT, and there is NO
                # repositioning jump at the end. The old centred
                # count drifted right as digits grew, then snapped.
                right_x = cnt.get_right()[0]
                cy = cnt.get_center()[1]
                final = cnt._final
                cnt.set_value(0)
                cnt.shift([right_x - cnt.get_right()[0],
                           cy - cnt.get_center()[1], 0])
                scene.add(mob)
                from manim import Animation as _Anim
                class _CountRTL(_Anim):
                    def interpolate_mobject(self, alpha):
                        cnt.set_value(final * alpha)
                        cnt.shift([right_x - cnt.get_right()[0],
                                   cy - cnt.get_center()[1], 0])
                scene.play(_CountRTL(cnt), run_time=1.1)
                cnt.set_value(final)
                cnt.shift([right_x - cnt.get_right()[0],
                           cy - cnt.get_center()[1], 0])
        elif kind == "pop":
            scene.play(pop_in(mob, scale=0.55), run_time=0.5)
        elif kind == "stamp":
            scene.play(pop_in(mob, scale=2.6), run_time=0.34)
            scene.play(mob.animate.scale(1.04), run_time=0.12)
            scene.play(mob.animate.scale(1 / 1.04), run_time=0.12)
        elif kind == "tug":
            scene.play(pop_in(mob, scale=0.8), run_time=0.45)
            x = mob.get_x()
            # RTL: first movement is leftwards, never right first.
            scene.play(mob.animate.shift(LEFT * 0.34), run_time=0.3)
            scene.play(mob.animate.shift(RIGHT * 0.62), run_time=0.36)
            scene.play(mob.animate.set_x(x), run_time=0.3)
        elif kind == "orbit":
            angle, point = mob._orbit
            start = mob.copy().rotate(-angle, about_point=point)
            scene.add(start)
            scene.play(Rotate(start, angle=angle, about_point=point), run_time=1.2)
            scene.remove(start); scene.add(mob)
        elif kind == "from":
            # Direct motion at full opacity (no Transform morph that
            # smears glyphs, no restore(): its colour interpolation
            # crashes on ImageMobject leaves, S25 domino photos).
            from manim import Animation as _Anim2
            import numpy as _np
            fc = mob.get_center().copy()
            shift0 = _np.array(getattr(mob, "_from_shift", [0, 0, 0]),
                               dtype=float)
            scale0 = getattr(mob, "_from_scale", 1.0) or 1.0
            rot0 = getattr(mob, "_from_rot", 0.0) or 0.0
            state = {"s": 1.0, "r": 0.0}
            class _From(_Anim2):
                def interpolate_mobject(self, alpha):
                    s_now = 1.0 + (scale0 - 1.0) * (1 - alpha)
                    r_now = rot0 * (1 - alpha)
                    mob.rotate(r_now - state["r"], about_point=fc)
                    mob.scale(s_now / state["s"], about_point=fc)
                    state["s"], state["r"] = s_now, r_now
                    mob.move_to(fc + shift0 * (1 - alpha))
            scene.add(mob)
            scene.play(pop_in(mob), _From(mob), run_time=1.0)
            mob.move_to(fc)
        elif kind == "pulse":
            scene.play(pop_in(mob, scale=0.8), run_time=0.45)
            scene.play(mob.animate.scale(1.12), run_time=0.28)
            scene.play(mob.animate.scale(1 / 1.12), run_time=0.28)
        elif kind == "zoom":
            from manim import Animation as _Anim2
            fc = mob.get_center().copy()
            state = {"s": 1.0}
            class _Zoom(_Anim2):
                def interpolate_mobject(self, alpha):
                    s_now = 0.9 + 0.1 * alpha
                    mob.scale(s_now / state["s"], about_point=fc)
                    state["s"] = s_now
                    mob.move_to(fc + DOWN * 0.18 * (1 - alpha))
            scene.add(mob)
            scene.play(pop_in(mob), _Zoom(mob), run_time=1.0)
            mob.move_to(fc)
        elif kind == "write":
            scene.play(write_rtl(mob), run_time=0.8)
        elif kind == "fade":
            scene.play(pop_in(mob), run_time=0.6)
        else:
            scene.play(pop_in(mob, shift=UP * 0.22), run_time=0.6)
    scene.wait(1.1)
    plate_mob.clear_updaters()
    out = Group(plate_mob, *mobs, *([head] if head is not None else []))
    store_shot(scene, out)


# ------------------------------------------------------------------ S09
def _s09_plate():
    # Iraqi market (Kirkuk bazaar), sky cropped out, slight blur so no
    # background signage is readable; left scrim carries the two titles.
    img = _base("kirkuk_bazaar.jpg", 0.50, 0.36, focus=(0.40, 0.55),
                sat=1.08, blur=2, crop=(0.0, 0.28, 1.0, 1.0))
    img = _glow_at(img, 2030, 680, 640, (45, 212, 191), 66)
    img = _shadow(img, 2030, 1320, 430, 100, 160)
    return _mob(_finish(img, (("left", 0.78, 0.58), ("bottom", 0.72, 0.38),
                              ("top", 0.55, 0.3))), "scene_s09.jpg")


class S09IraqPass(Scene):
    """Fix dec25: a REAL hand holding a REAL phone (night tunnel,
    actual screen), no fake UI bars, no restaurant backdrop. Two
    words only: عراق باس; small ring on the phone screen.
    Cues: نبدي/بعراق/باس/الاستعداد/لإطلاقه/ما/خدمات."""
    def construct(self):
        halo = glow2((45, 212, 191), width=4.4, alpha=95)
        halo.move_to([-0.7, -0.15, 0])
        ring = Circle(radius=1.22, stroke_color=TEAL, stroke_width=6,
                      stroke_opacity=0.85, fill_opacity=0)
        ring.move_to([-0.7, -0.15, 0])  # centred on the fingerprint whorl
        app = big("عراق باس", size=104, color=CREAM)
        if app.width > 5.6:
            app.scale(5.6 / app.width)
        app.move_to([3.45, 1.05, 0])
        rule = bar(app.width * 0.92, 0.1, TEAL)
        rule.move_to([3.45, 0.12, 0])
        # Mustafa 2026-12-26: real digital-identity photo instead
        # of the camera phone -- macro fingerprint (Jovonni Pharr,
        # CC BY 3.0, SOURCES.md), watermark strip cropped out.
        plate_mob = ext_plate("fingerprint_macro_crop.jpg", darken=0.78,
                              tint=0.16, focus=(0.42, 0.5), zoom=1.0,
                              sat=1.12,
                              scrims=(("right", 0.8, 0.56), ("bottom", 0.8, 0.42),
                                      ("top", 0.55, 0.3)))
        show(self, "S09", plate_mob, None,
             [("نبدي", halo, "fade"), ("بعراق", ring, "draw"),
              ("باس", app, "rise"), ("الاستعداد", rule, "rise"),
              ("لإطلاقه", None, "none"), ("ما", None, "none"),
              ("خدمات", None, "none")])

# ------------------------------------------------------------------ S10
def _s10_plate():
    img = _base("filing_card.jpg", 0.78, 0.22, focus=(0.55, 0.5), sat=1.12)
    cx, cy, w, h = 1620, 760, 980, 600
    img = _glow_at(img, cx, cy - 60, 760, (255, 196, 92), 70)
    if False:
        pass
    img = _shadow(img, cx, cy + h // 2 + 90, 620, 110, 120)
    img = _glow_at(img, cx, cy - 300, 520, (255, 210, 120), 50)
    return _mob(_finish(img, (("bottom", 0.8, 0.4), ("top", 0.55, 0.3),
                              ("left", 0.55, 0.4))), "scene_s10.jpg")


class S10UrExisting(Scene):
    """Fix dec25: a real door opening onto soft digital light;
    2021 is the hero, بوابة أور one small line. No foreign drawers.
    Cues: وقبله/بوابة."""
    def construct(self):
        halo = glow2((255, 190, 110), width=7.4, alpha=80)
        halo.move_to([3.55, 0.45, 0])
        name = big("بوابة أور", size=68, color=CREAM)
        name.move_to([3.55, 2.35, 0])
        year = counter(2021, size=205, color=GOLD)
        if year.width > 5.7:
            year.scale(5.7 / year.width)
        year.move_to([3.55, 0.45, 0])
        rule = bar(3.4, 0.09, TEAL)
        rule.move_to([3.55, -1.25, 0])
        # Mustafa 2026-12-26: no house door -- Ur itself at sunset
        # (DVIDS, CC BY 2.0, SOURCES.md) carries بوابة أور.
        plate_mob = ext_plate("../ziggurat.jpg", darken=0.66,
                              tint=0.2, focus=(0.36, 0.45), zoom=1.05,
                              sat=1.16,
                              scrims=(("right", 0.84, 0.58), ("bottom", 0.8, 0.42),
                                      ("top", 0.58, 0.32)))
        show(self, "S10", plate_mob, None,
             [("وقبله", halo, "fade"),
              ("بوابة", Group(name, year, rule), "count")])

# ------------------------------------------------------------------ S11
class S11Counting(Scene):
    """helium9-A: no framed PowerPoint panels. The two real worlds
    fill the frame and melt into each other at a soft centre seam --
    server cables right (591 إلكترونية), paper stack left (457
    ورقية) -- numbers and labels integrated into the scene light,
    gold + medallion riding the seam. Cues unchanged:
    591/457/ورقية/إلكترونية/ورقية2."""
    def construct(self):
        # helium11-A: cable side blurred harder (rblur) so the
        # printed cable tags (11188...) stop competing with 591,
        # plus a dark indigo pool behind 591/إلكترونية below.
        plate_mob = split_rel(
            "servers_cables.jpg", "inbox.jpg", darken=0.80, tint=0.16,
            seam=0.5, rfocus=(0.5, 0.45), lfocus=(0.42, 0.5),
            rzoom=1.08, rsat=1.18, lsat=1.02, rblur=5,
            scrims=(("top", 0.78, 0.40), ("bottom", 0.90, 0.46)))
        dark_e = glow2((8, 0, 26), width=8.2, alpha=200)
        dark_e.move_to([3.55, -0.55, 0])
        glow_e = glow2((45, 212, 191), width=7.4, alpha=80)
        glow_e.move_to([3.55, -0.4, 0])
        glow_p = glow2((232, 185, 138), width=7.4, alpha=72)
        glow_p.move_to([-3.55, -0.4, 0])
        # helium13-C: 457 sat pale over the bright paper stack.
        # A local dark indigo pool behind the number plus a
        # saturated amber gives it the same punch as 591.
        dark_p = glow2((9, 3, 26), width=7.8, alpha=208)
        dark_p.set_height(3.3)
        dark_p.move_to([-3.55, -2.62, 0])
        n_e = counter(591, size=138, color=TEAL)
        n_e.move_to([3.55, -2.78, 0])
        n_p = counter(457, size=138, color="#FFA94D")
        n_p.move_to([-3.55, -2.78, 0])
        # helium11-A: unified term -- إلكترونية, not رقمية.
        lab_e = big("إلكترونية", size=76, color=TEAL)
        if lab_e.width > 4.6:
            lab_e.scale(4.6 / lab_e.width)
        lab_e.move_to([3.55, 2.92, 0])
        # helium13-auditfix: pale peach washed out over the white
        # paper stack -- saturated amber (457's own colour) on a
        # local dark pool behind the word only.
        dark_lab_p = Group()
        for _ in range(2):  # doubled: one pool left «و» washed out
            _pool = glow2((9, 3, 26), width=6.0, alpha=228)
            _pool.set_height(2.2)
            _pool.move_to([-3.55, 2.92, 0])
            dark_lab_p.add(_pool)
        lab_p = big("ورقية", size=80, color="#FFA94D")
        lab_p.move_to([-3.55, 2.92, 0])
        med = Circle(radius=0.52, fill_color="#140A33", fill_opacity=0.94,
                     stroke_color=GOLD, stroke_width=6)
        med.move_to([0, -0.35, 0])
        plus = bignum("+", size=96, color=GOLD)
        plus.move_to([0, -0.35, 0])
        halo = glow2((240, 180, 41), width=3.2, alpha=110)
        halo.move_to([0, -0.35, 0])
        # helium10-A: the count is dated on screen -- script:
        # «بإعلان لفريق الإعلام الحكومي بنيسان ألفين وخمسة
        # وعشرين وصلت خدماتها لألف وثمانية وأربعين». Chip rides
        # the seam between the two labels, clear of both.
        ann_text = rtl_row(big("إعلان نيسان", size=42, color=CREAM),
                           bignum("2025", size=46, color=GOLD), buff=0.22)
        ann_box = RoundedRectangle(
            corner_radius=0.32, width=ann_text.width + 0.72, height=0.82,
            fill_color="#140A33", fill_opacity=0.94,
            stroke_color=GOLD, stroke_width=3)
        ann = VGroup(ann_box, ann_text)
        # helium13-C: lowered off both titles -- its top edge
        # touched the dots of «ورقية» and the hamza of
        # «إلكترونية»; clear air now stands on both sides.
        ann.move_to([0, 1.56, 0])
        show(self, "S11", plate_mob, None,
             [("591", Group(dark_e, glow_e, n_e, ann), "count"),
              ("457", Group(dark_p, glow_p, n_p), "count"),
              ("ورقية", Group(halo, med, plus), "pop"),
              ("إلكترونية", lab_e, "rise"),
              ("ورقية2", Group(dark_lab_p, lab_p), "rise")])


class S13SameName(Scene):
    """helium7-A: fingerprint identity world (right) against a REAL
    COVID antigen test macro (left, covid_antigen_test.jpg, CC BY
    4.0 Burkhard Muecke -- IMAGE-SOURCES.md); the old Baghdad alley
    had no relation to كورونا. Same name colliding at the seam.
    Script: الاسم نفسه انستعمل قبل بتطبيق الصحة لفحوص كورونا
    وشهاداتها. Cues: الاسم/نفسه/انستعمل/كورونا/شهاداتها."""
    def construct(self):
        def sign(x, color, tilt, tag):
            # helium4: «التطبيق الجديد» (script never calls it a
            # unified identity) vs «فحوص كورونا» (health app).
            lab = big("عراق باس", size=62, color=CREAM)
            sub = big(tag, size=40, color=color)
            stack = VGroup(lab, sub).arrange(DOWN, buff=0.1)
            # helium12-audit-1: taller plaque (grown downward,
            # top edge unchanged) so sub-line dots clear its border
            pl = plaque(max(lab.width, sub.width) + 0.7, 1.76, color=color)
            g = VGroup(pl, stack)
            g.move_to([x, -2.79, 0]).rotate(tilt)
            return g
        right = sign(3.2, TEAL, -0.04, "التطبيق الجديد")
        left = sign(-3.2, GOLD, 0.04, "فحوص كورونا")
        # script: الاستعداد لإطلاقه، بس ما ظهر تاريخ إطلاق ولا
        # قائمة خدمات -- tagged above the new app's sign.
        nodetail_text = big("بلا تفاصيل منشورة", size=40, color="#FFD166")
        nodetail_box = RoundedRectangle(
            corner_radius=0.32, width=nodetail_text.width + 0.8, height=0.86,
            fill_color="#140A33", fill_opacity=0.92,
            stroke_color=CORAL, stroke_width=3)
        nodetail = VGroup(nodetail_box, nodetail_text)
        nodetail.move_to([3.2, -1.42, 0])
        pts = [[0.14, 1.95, 0], [-0.16, 1.1, 0], [0.18, 0.25, 0],
               [-0.15, -0.6, 0], [0.12, -1.45, 0], [-0.08, -2.25, 0]]
        crack = path_mob(pts, color=GOLD, width=6, glow_width=30)
        mark = qmark(size=155, color=GOLD)
        mark.move_to([0, 2.9, 0])
        halo = glow2((240, 180, 41), width=5.6, alpha=105)
        halo.move_to([0, -0.4, 0])
        plate_mob = split_rel("fingerprint_macro_crop.jpg",
                              "covid_antigen_test.jpg",
                              darken=0.66, tint=0.16, seam=0.5,
                              rfocus=(0.45, 0.5), rzoom=1.05,
                              lfocus=(0.82, 0.48), lzoom=1.42, lsat=1.06)
        show(self, "S13", plate_mob, None,
             [("الاسم", Group(right, nodetail), "rise"),
              ("نفسه", halo, "fade"),
              ("انستعمل", crack, "draw"), ("كورونا", left, "rise"),
              ("شهاداتها", mark, "pop")])

# ------------------------------------------------------------------ S14
class S14UnifyOrRepeat(Scene):
    """helium7-A: two SIMILAR server worlds -- lit CERN corridor
    (right, توحيد أور) against dimmed desaturated server racks
    (left, تكرار: a second interface like the first,
    not paper archive drawers); لو at the seam, عراق باس plank
    centred below. Script: عراق باس يوحّد أور، لو يكررها.
    Cues: فالاختبار/عراق/يوحّد/لو/يكررها."""
    def construct(self):
        # helium4 margins: plank taller (text padding top/bottom),
        # raised off the bottom edge; both branch labels pulled
        # inside the safe area (توحيد أور touched the right edge).
        plank = RoundedRectangle(corner_radius=0.18, width=3.95, height=1.04,
                                 fill_color="#140A33", fill_opacity=0.94,
                                 stroke_color=GOLD, stroke_width=5)
        plank.move_to([0, -3.12, 0])  # centred on the seam, under لو
        sign_text = big("عراق باس", size=54, color=GOLD)
        sign_text.move_to(plank.get_center())
        sign = VGroup(plank, sign_text)
        unify = big("توحيد أور", size=72, color=GOLD)
        if unify.width > 5.0:
            unify.scale(5.0 / unify.width)
        unify.move_to([3.05, 2.92, 0])
        # helium13-C: local dark pool behind «توحيد أور» only --
        # gold on the bright corridor ceiling/cables read weak.
        unify_pool = Group()
        for _ in range(2):  # doubled: one graduated pool was too faint
            _pool = glow2((8, 2, 26), width=6.4, alpha=225)
            _pool.set_height(2.5)
            _pool.move_to([3.05, 2.92, 0])
            unify_pool.add(_pool)
        repeat = big("تكرار", size=72, color=CREAM)
        repeat.move_to([-3.35, 2.92, 0])
        or_lab = big("لو", size=72, color=CREAM)
        med = Circle(radius=0.88, fill_color="#140A33", fill_opacity=0.95,
                     stroke_color=CREAM, stroke_width=5)
        med.move_to([0, 0.35, 0]); or_lab.move_to([0, 0.35, 0])
        halo = glow2((255, 186, 84), width=7.2, alpha=85)
        halo.move_to([3.7, -0.2, 0])
        # helium8-A: the empty middle/bottom is filled with living
        # data streams -- one bright stream climbs from the عراق باس
        # plank to «توحيد أور», a dimmer coral one to «تكرار», each
        # carrying node dots; a ring breathes around «لو».
        stream_r = path_mob([[0.55, -2.55, 0], [1.75, -1.45, 0],
                             [2.55, -0.15, 0], [3.0, 1.55, 0],
                             [3.05, 2.28, 0]], color=TEAL, width=7,
                            glow_width=26)
        stream_l = path_mob([[-0.55, -2.55, 0], [-1.75, -1.45, 0],
                             [-2.65, -0.15, 0], [-3.25, 1.55, 0],
                             [-3.35, 2.28, 0]], color=CORAL, width=6,
                            glow_width=22)
        nodes = VGroup(
            *[Dot(p, radius=r, color=TEAL) for p, r in
              (([1.75, -1.45, 0], 0.13), ([2.55, -0.15, 0], 0.16),
               ([3.0, 1.55, 0], 0.12))],
            *[Dot(p, radius=r, color=CORAL) for p, r in
              (([-1.75, -1.45, 0], 0.12), ([-2.65, -0.15, 0], 0.15),
               ([-3.25, 1.55, 0], 0.11))])
        lo_ring = Circle(radius=1.12, stroke_color=GOLD, stroke_width=5,
                         stroke_opacity=0.75)
        lo_ring.move_to([0, 0.35, 0])
        streams = Group(stream_r, stream_l, nodes)
        plate_mob = split_rel("servers_cern.jpg", "servers_noir.jpg",
                              darken=0.7, tint=0.22, seam=0.5,
                              rfocus=(0.52, 0.5), lfocus=(0.5, 0.5),
                              lzoom=1.05, lsat=0.55, lblur=1,
                              scrims=(("top", 0.78, 0.42),
                                      ("bottom", 0.86, 0.46)))
        show(self, "S14", plate_mob, None,
             [("فالاختبار", Group(halo, unify_pool), "fade"),
              ("عراق", sign, "rise"),
              ("يوحّد", unify, "rise"),
              ("لو", Group(streams, lo_ring, med, or_lab), "pop"),
              ("يكررها", repeat, "rise")])

class S16DigitalDinar(Scene):
    """helium7-A: the two arrows no longer mirror each other (equal
    arrows implied equal issuance). Bank = issuance hero: THICK
    solid gold arrow into the dinar, bigger medallion. Ministry =
    technical environment only: THIN dashed teal arrow, smaller
    medallion. Script: إصدار العملة بيد البنك المركزي وحده، ودور
    الوزارة تقني يبني البيئة اللي تدعمه. Cues: تقني/الدينار/
    الإلكتروني/البنك/المركزي."""
    def construct(self):
        def end_node(x, icon_name, color, label, size, role, radius,
                     role_size):
            med = Circle(radius=radius, fill_color="#140A33",
                         fill_opacity=0.94, stroke_color=color,
                         stroke_width=7 if radius > 1 else 5)
            med.move_to([x, 0.55, 0])
            glyph = support_icon(icon_name, color, radius * 1.18)
            glyph.move_to([x, 0.55, 0])
            lab = big(label, size=size, color=CREAM)
            if lab.width > 2.95:
                lab.scale(2.95 / lab.width)
            lab.move_to([x, 2.28, 0])
            sub = big(role, size=role_size, color=color)
            if sub.width > 2.95:
                sub.scale(2.95 / sub.width)
            sub.move_to([x, -0.92, 0])
            return Group(med, glyph, lab, sub)
        # RTL: ministry right first (supporting), bank left (issuer).
        ministry = end_node(5.35, "building-fill", TEAL, "الوزارة", 54,
                            "بيئة تقنية", 0.86, 38)
        bank = end_node(-5.35, "bank2", GOLD, "البنك المركزي", 52,
                        "إصدار العملة", 1.10, 46)
        # Supporting arrow: thin, dashed, teal, small head (right->coin)
        dashes = VGroup(*[Line([x, 0.55, 0], [x - 0.30, 0.55, 0],
                               color=TEAL, stroke_width=6,
                               stroke_opacity=0.9)
                          for x in (4.42, 3.92, 3.42)])
        sup_head = Polygon([3.02, 0.72, 0], [3.02, 0.38, 0],
                           [2.66, 0.55, 0], fill_color=TEAL,
                           fill_opacity=1, stroke_width=0)
        support_arrow = VGroup(dashes, sup_head)
        # Issuance arrow: thick, solid, gold, big head (bank->coin)
        hero_glow = Line([-4.18, 0.55, 0], [-3.05, 0.55, 0],
                         color=GOLD, stroke_width=38, stroke_opacity=0.28)
        hero_shaft = Line([-4.18, 0.55, 0], [-3.05, 0.55, 0],
                          color=GOLD, stroke_width=17)
        hero_head = Polygon([-3.12, 0.94, 0], [-3.12, 0.16, 0],
                            [-2.56, 0.55, 0], fill_color=GOLD,
                            fill_opacity=1, stroke_width=0)
        hero_arrow = VGroup(hero_glow, hero_shaft, hero_head)
        coin = disc_obj("../iraqi_dinar_bundles_crop.jpg", diam=4.05,
                        rim=(240, 180, 41), focus=(0.45, 0.5))
        coin.move_to([0, 0.68, 0])
        # helium8-A: the dinar is ELECTRONIC -- a dashed digital halo
        # ring with circuit nodes orbits the coin and a chip badge
        # sits on the ring (script: الدينار الإلكتروني امتداد رقمي
        # للعملة). Coin shrunk so arrows clear the ring.
        ring = VGroup()
        for start in range(0, 360, 30):
            ring.add(Arc(radius=2.42, start_angle=math.radians(start),
                         angle=math.radians(19), stroke_color=TEAL,
                         stroke_width=7, stroke_opacity=0.9)
                     .move_arc_center_to([0, 0.68, 0]))
        nodes = VGroup(*[Dot([2.42 * math.cos(math.radians(a)),
                              0.68 + 2.42 * math.sin(math.radians(a)), 0],
                             radius=0.10, color=GOLD)
                         for a in (45, 135, 225, 315)])
        chip_body = RoundedRectangle(corner_radius=0.14, width=0.92,
                                     height=0.92, fill_color="#0B2A3A",
                                     fill_opacity=0.97, stroke_color=TEAL,
                                     stroke_width=5)
        chip_core = RoundedRectangle(corner_radius=0.08, width=0.42,
                                     height=0.42, fill_color=TEAL,
                                     fill_opacity=0.9, stroke_width=0)
        pins = VGroup()
        for dx in (-0.28, 0.0, 0.28):
            pins.add(Line([dx, 0.46, 0], [dx, 0.72, 0], color=GOLD,
                          stroke_width=6),
                     Line([dx, -0.46, 0], [dx, -0.72, 0], color=GOLD,
                          stroke_width=6),
                     Line([0.46, dx, 0], [0.72, dx, 0], color=GOLD,
                          stroke_width=6),
                     Line([-0.46, dx, 0], [-0.72, dx, 0], color=GOLD,
                          stroke_width=6))
        chip = VGroup(pins, chip_body, chip_core)
        chip.move_to([1.78, 2.42, 0]).rotate(-0.18)
        digital = Group(ring, nodes, chip)
        coin = Group(coin, digital)
        lab = big("دينار إلكتروني", size=74, color=GOLD)
        if lab.width > 4.6:
            lab.scale(4.6 / lab.width)
        lab.move_to([0, -2.24, 0])  # helium12-audit-1: clear of the ring arc
        plate_mob = ext_plate("../ch11_14/baghdad_night.jpg", darken=0.8,
                              tint=0.3, focus=(0.5, 0.5), sat=1.12,
                              scrims=(("bottom", 0.88, 0.48), ("top", 0.66, 0.38)))
        show(self, "S16", plate_mob, None,
             [("تقني", ministry, "rise"),
              ("الدينار", support_arrow, "draw"),
              ("الإلكتروني", coin, "tug"),
              ("البنك", Group(bank, hero_arrow), "rise"),
              ("المركزي", lab, "rise")])

class S12Total1048(Scene):
    """Fix dec25: 1048 hero over Baghdad at sunset (Tigris), ONE
    line under it. No arch, no cable, no empty sky.
    Cues: نيسان/ألف/خدماتها/اليوم."""
    def construct(self):
        halo = glow2((240, 180, 41), width=8.8, alpha=105)
        halo.move_to([0, 1.15, 0])
        cnt = counter(1048, size=265, color=GOLD, group_with_commas=True)
        cnt.move_to([0, 1.35, 0])
        line = rtl_row(big("خدمات بوابة أور", size=58, color=CREAM),
                       big("نيسان", size=52, color=CREAM),
                       bignum("2025", size=56, color=CREAM),
                       big("مو عدد اليوم", size=50, color=CORAL), buff=0.34)
        if line.width > 11.4:
            line.scale(11.4 / line.width)
        line.move_to([0, -1.55, 0])
        # Mustafa 2026-12-26: no river -- the service network
        # itself (WMF servers, CC BY-SA 3.0) behind the 1048.
        plate_mob = ext_plate("servers_cables.jpg", darken=0.52,
                              tint=0.3, focus=(0.5, 0.5), sat=1.1, blur=3,
                              scrims=(("bottom", 0.9, 0.52), ("top", 0.72, 0.42)))
        show(self, "S12", plate_mob, None,
             [("نيسان", halo, "fade"), ("ألف", cnt, "count"),
              ("خدماتها", line, "rise"), ("اليوم", None, "none")])

class S15ZeroCash(Scene):
    """Mustafa 2026-12-26: the zero stands ALONE — no circle/ring
    around it, ever. helium5-A: the crowded wallet/terminal split
    seam is gone -- one heavily softened, darkened cash plate
    (depth, no competing detail), and the zero is visually LINKED:
    a glowing path runs right-to-left under it from «الكاش اليوم»
    to «دفع رقمي», its dots shrinking as cash thins to zero.
    Cues: الهدف/صفر/نقد/بالحرف/تقليل."""
    def construct(self):
        zero = bignum("0", size=355, color="#FFC53D")
        zero.move_to([0.2, 0.2, 0])
        # Soft diffuse glow only (wide, faint): no circular edge,
        # no ring outline around the hero.
        halo = glow2((240, 180, 41), width=8.8, alpha=78)
        halo.move_to([0.2, 0.2, 0])
        # the link: cash (right) -> zero -> digital (left)
        shaft = Line([3.35, -1.95, 0], [-3.05, -1.95, 0], color=TEAL,
                     stroke_width=9, stroke_opacity=0.95)
        shaft_glow = Line([3.35, -1.95, 0], [-3.05, -1.95, 0],
                          color=TEAL, stroke_width=30, stroke_opacity=0.22)
        tip = Polygon([-3.05, -1.72, 0], [-3.05, -2.18, 0],
                      [-3.55, -1.95, 0], fill_color=TEAL,
                      fill_opacity=1, stroke_width=0)
        dots = VGroup(*[Dot([x, -1.95, 0], radius=r, color=GOLD)
                        for x, r in ((2.75, 0.17), (1.85, 0.135),
                                     (0.95, 0.10), (0.05, 0.07),
                                     (-0.85, 0.05))])
        rule = VGroup(shaft_glow, shaft, tip, dots)
        cash = big("الكاش اليوم", size=58, color=CREAM)
        cash.move_to([4.35, -2.85, 0])
        pay = big("دفع رقمي", size=62, color=TEAL)
        pay.move_to([-4.1, -2.85, 0])
        head = headline("صفر نقد بالمعاملات؟", size=72)
        plate_mob = ext_plate("wallet_coins.jpg", darken=0.5,
                              tint=0.38, focus=(0.6, 0.45), blur=5,
                              sat=1.05,
                              scrims=(("top", 0.85, 0.42),
                                      ("bottom", 0.9, 0.5),
                                      ("left", 0.7, 0.5),
                                      ("right", 0.7, 0.5)))
        show(self, "S15", plate_mob, head,
             [("الهدف", cash, "rise"), ("صفر", halo, "fade"),
              ("نقد", zero, "pop"), ("بالحرف", rule, "draw"),
              ("تقليل", pay, "rise")])


class S17Cash94(Scene):
    """Mustafa 2026-12-26: 94% stands OUTSIDE any circle — no donut
    ring around it. Giant coral percent alone, caption under it,
    one horizontal 94% bar (filled right-to-left) below that.
    helium4: «حوالي» + «أيلول 2026 منقولة عن المركزي» on the shot
    (script: ببيانات أيلول 2026 المنقولة عن المركزي، حوالي 94%);
    jar lid cropped lower so it stops crowding headline/logo;
    %6 label given its own clear space under the bar."""
    def construct(self):
        # helium10-A: jar darker/narrower so the caveat text over
        # it stops fighting the glass and coins for contrast.
        plate_mob = bleed("piggy.jpg", side="left", frac=0.26, darken=0.34,
                          tint=0.42, focus=(0.45, 0.72), zoom=1.12)
        cx = 3.45
        halo = glow2((251, 113, 133), width=8.6, alpha=72)
        halo.move_to([cx, 0.35, 0])
        pct = bignum("%94", size=172, color=CORAL)
        pct.move_to([cx - 0.45, 1.28, 0])
        approx = big("حوالي", size=42, color=CORAL)
        approx.move_to([pct.get_right()[0] + approx.width / 2 + 0.28, 2.02, 0])
        pct_lab = big("من العملة المصدرة", size=52, color=CREAM)
        if pct_lab.width > 4.9:
            pct_lab.scale(4.9 / pct_lab.width)
        pct_lab.move_to([cx, -0.28, 0])
        date_line = rtl_row(big("أيلول", size=38, color=MUTED),
                            bignum("2026", size=42, color=MUTED),
                            big("منقولة عن المركزي", size=38, color=MUTED),
                            buff=0.26)
        if date_line.width > 5.2:
            date_line.scale(5.2 / date_line.width)
        date_line.move_to([cx, -1.02, 0])
        # Horizontal proportion bar: full track muted, 94% filled
        # from the RIGHT edge (RTL), the 6% remainder stays visible.
        track = RoundedRectangle(corner_radius=0.17, width=5.1, height=0.34,
                                 fill_color="#7C8DB5", fill_opacity=0.95,
                                 stroke_width=0)
        track.move_to([cx, -1.86, 0])
        fill = RoundedRectangle(corner_radius=0.17, width=5.1 * 0.94,
                                height=0.34, fill_color=CORAL,
                                fill_opacity=1.0, stroke_width=0)
        fill.move_to([cx + 5.1 / 2 - 5.1 * 0.94 / 2, -1.86, 0])
        bound_x = cx + 5.1 / 2 - 5.1 * 0.94
        tick = Line([bound_x, -1.52, 0], [bound_x, -2.20, 0],
                    color=CREAM, stroke_width=6)
        # helium8-A: the remainder is named as the script's own
        # complement -- «الباقي بالمصارف حوالي %6» (% left of 6).
        # helium11-A RTL fix: the line STARTS at the right, its
        # right edge aligned with the track's right edge (it hung
        # left of the bar before); words right, %6 last at the left
        # with % visually left of the 6.
        rest_lab = rtl_row(big("الباقي بالمصارف حوالي", size=38,
                               color=CREAM),
                           bignum("%6", size=50, color=CREAM), buff=0.22)
        if rest_lab.width > 4.6:
            rest_lab.scale(4.6 / rest_lab.width)
        rest_lab.move_to([cx, -2.72, 0])
        rest_lab.align_to(track, RIGHT)
        # helium11-A: side block shortened to the script's caveat
        # alone -- «لا يفرّق: تداول / اكتناز · ولا يقيس الدفع
        # الإلكتروني» -- three quiet lines, no icons, no heaviness.
        reasons = VGroup(
            big("لا يفرّق:", size=52, color=GOLD),
            rtl_row(big("تداول", size=52, color=CREAM),
                    bignum("/", size=48, color=MUTED),
                    big("اكتناز", size=52, color=CREAM), buff=0.24),
            big("ولا يقيس الدفع الإلكتروني", size=44, color=CORAL),
        ).arrange(DOWN, buff=0.34, aligned_edge=RIGHT)
        if reasons.width > 4.9:
            reasons.scale(4.9 / reasons.width)
        # helium10-A: pulled off the left edge (was clipping) and
        # given a dark indigo pool behind it, so every line reads
        # over the jar instead of through it.
        reasons.move_to([-3.62, -0.62, 0])
        reasons_pool = glow2((10, 0, 28), width=6.6, alpha=150)
        reasons_pool.move_to([-3.62, -0.62, 0])
        reasons = Group(reasons_pool, reasons)
        show(self, "S17", plate_mob, headline("الكاش خارج المصارف", size=58),
             [("أيلول", date_line, "rise"),
              ("حوالي", Group(halo, track, approx), "fade"),
              ("أربعة", pct, "pop"),
              ("وتسعين", fill, "growx"),
              ("العملة", Group(pct_lab, tick, rest_lab), "rise"),
              ("المصدرة", None, "none"), ("التداول", reasons, "rise")])
