"""Cinematic real-media compositing (2026-12-19): photos graded with PIL
(indigo tint, vignette, scrims, rounded masks, soft shadows, glow),
cached under assets/real/graded/, placed as ImageMobjects in Manim.
Simplified 2026-12-27: dead plates (document, phone_bleed/hero,
delivery_night, race, podium — imported by no shot) removed; one shared
_shadow_layer/_assemble; cache keys and pixels unchanged.
"""
import hashlib
import math
import random
from pathlib import Path

from manim import Arc, Circle, Dot, ImageMobject, Line, Polygon, Sector, VGroup
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

REAL = Path(__file__).resolve().parent / "assets" / "real"
GRADED = REAL / "graded"
GRADED.mkdir(parents=True, exist_ok=True)
INDIGO = (18, 0, 43)


def _open(name):
    path = REAL / name
    if not path.exists():
        from media_selector import ensure_asset
        ensure_asset(name, fetch_remote=False)
    return Image.open(path).convert("RGB")


def _cover(img, w, h):
    return ImageOps.fit(img, (w, h), Image.LANCZOS)


def _grade(img, darken=0.55, tint=0.35, sat=1.15, con=1.08):
    img = ImageEnhance.Color(img).enhance(sat)
    img = ImageEnhance.Contrast(img).enhance(con)
    img = ImageEnhance.Brightness(img).enhance(darken)
    return Image.blend(img, Image.new("RGB", img.size, INDIGO), tint)


def _vignette(img, strength=0.55):
    w, h = img.size
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).ellipse([-w * 0.25, -h * 0.35, w * 1.25, h * 1.35], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(w // 8))
    dark = Image.new("RGB", (w, h), (6, 0, 18))
    return Image.composite(img, Image.blend(img, dark, strength), mask)


def _scrim(img, side="bottom", strength=0.85, frac=0.55):
    """Dark gradient scrim so big type sits on the photo with depth."""
    w, h = img.size
    n = w if side in ("left", "right") else h
    vals = []
    for i in range(n):
        t = i / n
        if side in ("bottom", "right"):
            a = max(0.0, (t - (1 - frac)) / frac)
        else:
            a = max(0.0, (frac - t) / frac)
        vals.append(int(255 * strength * a * a))
    grad = Image.new("L", (n, 1) if side in ("left", "right") else (1, n))
    grad.putdata(vals)
    return Image.composite(Image.new("RGB", (w, h), (8, 0, 24)), img, grad.resize((w, h)))


def _src_stamp(name):
    """Cache-key source identity: replacing a photo rebuilds its plate."""
    st = (REAL / name).stat()
    return f"{st.st_size}_{int(st.st_mtime)}"


def _plate(out, width=None):
    mob = ImageMobject(str(out))
    if width is None:
        mob.set_width(14.222).set_height(8.0)
    else:
        mob.set_width(width)
    return mob


def _rounded_mask(w, h, radius, blur=0):
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w, h], radius, fill=255)
    return mask.filter(ImageFilter.GaussianBlur(blur)) if blur else mask


def _shadow_layer(w, h, radius, blur, alpha=255):
    """Soft drop shadow. putalpha REPLACES alpha, so the blurred mask is
    scaled to `alpha` first — unscaled it keeps a solid black core (the
    old black-rectangle slab under the paper)."""
    shadow = Image.new("RGBA", (w, h), (0, 0, 0, alpha))
    mask = _rounded_mask(w, h, radius, blur)
    shadow.putalpha(mask.point(lambda v: v * alpha // 255))
    return shadow


def _assemble(body, canvas_size, pos, shadow_dy, radius, blur, alpha=255, tilt=0, rim=None):
    """Body on transparent canvas over its shadow, optional tilt. rim is
    drawn on the canvas last (ImageDraw replaces alpha; drawing it on the
    body first would blend it over the shadow and change the edge)."""
    canvas = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
    canvas.alpha_composite(_shadow_layer(body.width, body.height, radius, blur, alpha),
                           (pos[0], pos[1] + shadow_dy))
    canvas.alpha_composite(body, pos)
    if rim is not None:
        ImageDraw.Draw(canvas).rounded_rectangle(
            [pos[0], pos[1], pos[0] + body.width, pos[1] + body.height],
            radius, outline=rim, width=6)
    if tilt:
        canvas = canvas.rotate(tilt, resample=Image.BICUBIC, expand=True)
    return canvas


def bg(name, darken=0.5, tint=0.38, scrims=(("bottom", 0.9, 0.6), ("top", 0.55, 0.35))):
    """Full-bleed 1920x1080 graded background plate (built at 4K)."""
    key = (f"bg4k_{Path(name).stem}_{darken}_{tint}_"
           f"{'_'.join(f'{s}{a}-{f}' for s, a, f in scrims)}_{_src_stamp(name)}.jpg")
    out = GRADED / key
    if not out.exists():
        img = _vignette(_grade(_cover(_open(name), 3840, 2160), darken, tint))
        for side, s, f in scrims:
            img = _scrim(img, side, s, f)
        img.save(out, quality=92)
    return _plate(out)


def gauge_plate(name="baghdad_clean.jpg"):
    """Baghdad night bridge, heavily softened behind the gauges; lightened
    so the plate alone never reads black (mean ~33/255, 2026-12-19)."""
    out = GRADED / f"gaugeplate7_{Path(name).stem}_{_src_stamp(name)}.jpg"
    if not out.exists():
        img = _cover(_open(name), 3840, 2160).filter(ImageFilter.GaussianBlur(26))
        img = _grade(img, darken=1.02, tint=0.24, sat=0.95, con=1.02)
        img = _scrim(_scrim(_vignette(img, 0.34), "top", 0.55, 0.40), "bottom", 0.49, 0.52)
        img.save(out, quality=92)
    return _plate(out)


def card(name, width=5.0, ratio=0.72, radius=48, darken=0.92, tint=0.08,
         rim=(240, 180, 41), tilt=0):
    """Foreground photo card: rounded mask, gold rim, soft drop shadow."""
    out = GRADED / f"card_{Path(name).stem}_{ratio}_{darken}_{tilt}.png"
    if not out.exists():
        w, h = 1100, int(1100 * ratio)
        img = _scrim(_grade(_cover(_open(name), w, h), darken, tint, sat=1.12),
                     "bottom", 0.45, 0.4)
        photo = img.convert("RGBA")
        photo.putalpha(_rounded_mask(w, h, radius))
        _assemble(photo, (w + 160, h + 160), (80, 64), 32, radius, 28,
                  tilt=tilt, rim=rim + (235,)).save(out)
    return _plate(out, width)


def glow(color=(240, 180, 41), width=6.0, alpha=110):
    """Soft radial light pool behind a hero."""
    out = GRADED / f"glow_{color[0]}_{color[1]}_{color[2]}.png"
    if not out.exists():
        s = 900
        img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        for r in range(s // 2, 0, -4):
            a = int(alpha * (1 - r / (s // 2)) ** 2)
            d.ellipse([s // 2 - r, s // 2 - r, s // 2 + r, s // 2 + r], fill=color + (a,))
        img.filter(ImageFilter.GaussianBlur(40)).save(out)
    return _plate(out, width)


def split(right_name, left_name, darken=0.72, tint=0.18, seam=0.5, blur=60, half=False):
    """Two real photos fused full-bleed, soft vertical seam (RTL: first
    photo on the right). half=True covers each into its own half-frame."""
    key = (f"split4k_{Path(right_name).stem}_{Path(left_name).stem}_{blur}_"
           f"{darken}_{tint}_{half}_{_src_stamp(right_name)}_{_src_stamp(left_name)}.jpg")
    out = GRADED / key
    if not out.exists():
        w, h = 3840, 2160
        if half:
            hw = int(w * seam) + blur * 2
            r, l = Image.new("RGB", (w, h)), Image.new("RGB", (w, h))
            r.paste(_grade(_cover(_open(right_name), hw, h), darken, tint), (w - hw, 0))
            l.paste(_grade(_cover(_open(left_name), hw, h), darken, tint), (0, 0))
        else:
            r = _grade(_cover(_open(right_name), w, h), darken, tint)
            l = _grade(_cover(_open(left_name), w, h), darken, tint)
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).rectangle([int(w * seam), 0, w, h], fill=255)
        img = Image.composite(r, l, mask.filter(ImageFilter.GaussianBlur(blur)))
        img = _scrim(_scrim(_vignette(img, 0.45), "top", 0.75, 0.4), "bottom", 0.8, 0.45)
        img.save(out, quality=92)
    return _plate(out)


def phone(width=3.1, tilt=3):
    """Smartphone object: glowing app grid, gold pay button, soft shadow."""
    out = GRADED / f"phone_fg_{tilt}.png"
    if not out.exists():
        w, h = 560, 1140
        body = Image.new("RGBA", (w, h), (16, 14, 30, 255))
        screen = Image.new("RGB", (w - 44, h - 44))
        sd = ImageDraw.Draw(screen)
        for y in range(screen.height):
            t = y / screen.height
            sd.line([0, y, screen.width, y],
                    fill=(int(26 + 8 * t), int(10 + 52 * t), int(66 + 40 * t)))
        body.paste(screen, (22, 22), _rounded_mask(*screen.size, 60))
        d = ImageDraw.Draw(body)
        d.rounded_rectangle([0, 0, w, h], 78, outline=(120, 118, 150, 255), width=6)
        d.rounded_rectangle([w // 2 - 78, 40, w // 2 + 78, 72], 16, fill=(8, 6, 18, 255))
        cols = [(214, 164, 65), (64, 160, 150), (190, 110, 120),
                (96, 140, 180), (140, 125, 190), (96, 165, 120)]
        for row in range(4):
            for col in range(3):
                x, y = 62 + col * 158, 150 + row * 158
                d.rounded_rectangle([x, y, x + 112, y + 112], 30,
                                    fill=cols[(row * 3 + col) % 6] + (235,))
                d.ellipse([x + 34, y + 34, x + 78, y + 78], fill=(255, 255, 255, 215))
        d.rounded_rectangle([62, h - 300, w - 62, h - 196], 52, fill=(240, 180, 41, 255))
        d.ellipse([w // 2 - 34, h - 282, w // 2 + 34, h - 214], fill=(24, 16, 4, 255))
        d.rounded_rectangle([w // 2 - 110, h - 128, w // 2 + 110, h - 112], 8,
                            fill=(190, 190, 210, 255))
        _assemble(body, (w + 220, h + 220), (110, 100), 32, 78, 34, tilt=tilt).save(out)
    return _plate(out, width)


def document_real(width=8.6, tilt=-1.6):
    """Photographic decree: fibrous aged paper, raking light, curled
    corner, embossed seal, ink signature, distressed مؤقت stamp printed
    into the paper. Hero text is typeset in Manim on top."""
    out = GRADED / "document_real_v6.png"
    if not out.exists():
        random.seed(590)
        w, h = 1500, 1020
        paper = Image.new("RGB", (w, h), (238, 226, 198))
        px = paper.load()
        for y in range(h):
            for x in range(0, w, 4):
                t = x / w * 0.45 + y / h * 0.55
                base = (244 - int(26 * t), 233 - int(30 * t), 205 - int(38 * t))
                for dx in range(4):
                    if x + dx < w:
                        px[x + dx, y] = base
        noise = Image.effect_noise((w, h), 22).convert("L")
        paper = Image.composite(
            ImageEnhance.Brightness(paper).enhance(1.05),
            ImageEnhance.Brightness(paper).enhance(0.93),
            noise.point(lambda v: 255 if v > 128 else 0).filter(ImageFilter.GaussianBlur(1)))
        d = ImageDraw.Draw(paper, "RGBA")
        for _ in range(2600):  # fibres
            x, y = random.randrange(w), random.randrange(h)
            ln, ang = random.randrange(6, 26), random.uniform(0, 6.28)
            tone = random.choice([(190, 170, 130, 46), (255, 250, 235, 52),
                                  (160, 140, 105, 36)])
            d.line([x, y, x + ln * math.cos(ang), y + ln * math.sin(ang)], fill=tone, width=1)
        for _ in range(9):  # age stains
            x, y, r = random.randrange(w), random.randrange(h), random.randrange(60, 220)
            stain = Image.new("RGBA", (r * 2, r * 2), (0, 0, 0, 0))
            ImageDraw.Draw(stain).ellipse([0, 0, r * 2, r * 2], fill=(168, 132, 80, 26))
            paper.paste(Image.alpha_composite(
                paper.crop((x - r, y - r, x + r, y + r)).convert("RGBA"),
                stain.filter(ImageFilter.GaussianBlur(r // 2))).convert("RGB"), (x - r, y - r))
            d = ImageDraw.Draw(paper, "RGBA")
        light = Image.new("L", (w, h), 0)  # raking light top-right
        ld = ImageDraw.Draw(light)
        for i in range(40):
            ld.ellipse([w * 0.35 - i * 30, -h * 0.75 - i * 22,
                        w * 1.35 + i * 30, h * 0.65 + i * 22], fill=max(0, 90 - i * 3))
        paper = Image.composite(ImageEnhance.Brightness(paper).enhance(1.10), paper,
                                light.filter(ImageFilter.GaussianBlur(90)))
        d = ImageDraw.Draw(paper, "RGBA")
        d.rectangle([46, 46, w - 46, h - 46], outline=(122, 94, 52, 200), width=3)
        d.rectangle([60, 60, w - 60, h - 60], outline=(122, 94, 52, 110), width=1)
        d.line([110, 196, w - 110, 196], fill=(146, 40, 40, 220), width=5)
        d.line([110, 210, w - 110, 210], fill=(150, 118, 66, 190), width=2)
        for r in (300, 252, 204):  # watermark rings
            d.ellipse([w / 2 - r, h / 2 - r + 60, w / 2 + r, h / 2 + r + 60],
                      outline=(150, 122, 74, 34), width=10)
        cx, cy, r = 300, 800, 128  # embossed seal bottom-left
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
        stamp = Image.new("RGBA", (640, 300), (0, 0, 0, 0))  # مؤقت ink stamp
        std, ink = ImageDraw.Draw(stamp), (178, 38, 44, 225)
        std.rounded_rectangle([14, 14, 626, 286], 26, outline=ink, width=13)
        std.rounded_rectangle([40, 40, 600, 260], 18, outline=ink, width=4)
        try:
            font = ImageFont.truetype(
                "/usr/share/fonts/truetype/noto/NotoKufiArabic-Black.ttf", 150)
            std.text((320, 152), "مؤقت", font=font, fill=ink, anchor="mm",
                     direction="rtl", language="ar")
        except Exception:
            pass
        holes = Image.effect_noise(stamp.size, 90).point(lambda v: 0 if v > 168 else 255)
        stamp.putalpha(Image.composite(stamp.split()[3],
                                       Image.new("L", stamp.size, 0), holes))
        stamp = stamp.rotate(9, resample=Image.BICUBIC, expand=True)
        paper.paste(stamp, (int(w * 0.47), int(h * 0.60)), stamp)
        d = ImageDraw.Draw(paper, "RGBA")  # curled corner bottom-left
        fold = 190
        d.polygon([(0, h), (fold, h), (0, h - fold)], fill=(206, 188, 152, 255))
        d.polygon([(0, h), (fold, h), (fold * 0.42, h - fold * 0.42)],
                  fill=(226, 212, 178, 255))
        d.line([(fold, h), (0, h - fold)], fill=(140, 118, 80, 160), width=3)
        body = paper.convert("RGBA")
        body.putalpha(_rounded_mask(w, h, 14))
        # lighter/wider shadow (alpha 118, blur 85): no black slab
        _assemble(body, (w + 260, h + 360), (130, 118), 24, 14, 85,
                  alpha=118, tilt=tilt).save(out)
    return _plate(out, width)


def delivery_driver_plate():
    """S03: real delivery driver, tight crop on hands+parcels, warm key
    light so the parcel is a lit hero. Source ch02_04/delivery_boxes.jpg."""
    out = GRADED / "delivery_driver_v3_4k.jpg"
    if not out.exists():
        w, h = 3840, 2160
        src = _open("ch02_04/delivery_boxes.jpg")
        src = src.crop((int(src.width * 0.06), int(src.height * 0.02),
                        int(src.width * 0.92), int(src.height * 0.98)))
        img = ImageOps.fit(src, (w, h), Image.LANCZOS, centering=(0.60, 0.46))
        img = img.filter(ImageFilter.UnsharpMask(radius=3, percent=130, threshold=2))
        img = ImageEnhance.Brightness(ImageEnhance.Contrast(
            ImageEnhance.Color(img).enhance(1.24)).enhance(1.16)).enhance(0.92)
        img = Image.blend(img, Image.new("RGB", (w, h), INDIGO), 0.20)
        glow_img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(glow_img).ellipse([w * 0.38, h * 0.02, w * 1.08, h * 1.05],
                                         fill=(255, 158, 64, 74))
        img = Image.alpha_composite(img.convert("RGBA"),
                                    glow_img.filter(ImageFilter.GaussianBlur(120))).convert("RGB")
        img = _scrim(_scrim(_scrim(_vignette(img, 0.42), "left", 0.88, 0.52),
                            "top", 0.55, 0.34), "bottom", 0.62, 0.34)
        img.save(out, quality=93)
    return _plate(out)


# --- GTMI gauge factory (S05): one geometry for every gauge. 240-degree
# sweep, 0 at right (-30 deg), 50 top, 100 left (210 deg) — RTL reading.
# angle(v) = -30 + 2.4*v, exactly proportional for needle and lit arc.
GAUGE_SWEEP, GAUGE_START = 240.0, -30.0


def gauge_angle(value):
    return GAUGE_START + GAUGE_SWEEP * value / 100.0


def _lerp_color(c1, c2, t):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(a[i] + (b[i] - a[i]) * t):02X}" for i in range(3))


def _arc(center, radius, start_deg, sweep_deg, color, width, opacity=1.0):
    arc = Arc(radius=radius, start_angle=math.radians(start_deg),
              angle=math.radians(sweep_deg), color=color,
              stroke_width=width, stroke_opacity=opacity)
    arc.move_arc_center_to([center[0], center[1], 0])
    return arc


def gauge_static(center, radius, accent, deep, light, cream="#FFF3D6"):
    """Dial face + track arc + ticks wholly OUTSIDE the arc (ticks crossing
    it were eaten by the lit arc — evaluator fix 2026-12-19)."""
    cx, cy = center
    face = Sector(radius=radius * 0.905, start_angle=math.radians(GAUGE_START),
                  angle=math.radians(GAUGE_SWEEP), arc_center=[cx, cy, 0],
                  fill_color="#150833", fill_opacity=0.66, stroke_color=accent,
                  stroke_width=max(2.0, radius * 1.5), stroke_opacity=0.20)
    parts = [face,
             _arc(center, radius * 0.74, GAUGE_START, GAUGE_SWEEP, accent,
                  max(2.0, radius * 1.4), 0.16),
             _arc(center, radius, GAUGE_START, GAUGE_SWEEP, "#3A4666",
                  max(10, radius * 15), 0.85)]
    for v in range(0, 101, 10):
        a, major = math.radians(gauge_angle(v)), v % 50 == 0
        r1, r2 = radius * 1.115, radius * (1.235 if major else 1.19)
        parts.append(Line([cx + r1 * math.cos(a), cy + r1 * math.sin(a), 0],
                          [cx + r2 * math.cos(a), cy + r2 * math.sin(a), 0],
                          color=cream if major else "#B9C9E4",
                          stroke_width=max(3.5, radius * (4.6 if major else 3.1)),
                          stroke_opacity=1.0 if major else 0.92))
    return VGroup(*parts)


def gauge_dynamic(center, radius, value, accent, deep, light):
    """Lit gradient arc (60 segments deep->accent->light) + tapered needle
    stopping at 0.84r, no tip ball (it hid ticks) + hub."""
    cx, cy = center
    parts, sweep = [], GAUGE_SWEEP * value / 100.0
    if sweep > 0.01:
        for i in range(60):
            t = (i + 0.5) / 60
            col = (_lerp_color(deep, accent, t * 2) if t < 0.5
                   else _lerp_color(accent, light, (t - 0.5) * 2))
            parts.append(_arc(center, radius, GAUGE_START + sweep * i / 60,
                              sweep / 60 + 0.35, col, max(11, radius * 16.5)))
    a = math.radians(gauge_angle(value))
    ux, uy, px, py = math.cos(a), math.sin(a), -math.sin(a), math.cos(a)
    base, tail = radius * 0.052, radius * 0.20
    needle = Polygon(
        [cx + radius * 0.84 * ux, cy + radius * 0.84 * uy, 0],
        [cx + base * px, cy + base * py, 0],
        [cx - tail * ux + base * 0.72 * px, cy - tail * uy + base * 0.72 * py, 0],
        [cx - tail * ux - base * 0.72 * px, cy - tail * uy - base * 0.72 * py, 0],
        [cx - base * px, cy - base * py, 0],
        fill_color=accent, fill_opacity=1, stroke_width=0)
    hub = Circle(radius=radius * 0.155, fill_color="#1A0B3D", fill_opacity=1,
                 stroke_color=accent, stroke_width=max(3, radius * 3.4))
    hub.move_to([cx, cy, 0])
    return VGroup(*parts, needle, hub, Dot([cx, cy, 0], radius=radius * 0.052, color=light))


def gauge_face_disc(rel, diam, rim_hex):
    """Real city photograph disc filling a gauge centre, accent rim, sheen."""
    key = "gdisc2_" + hashlib.md5((rel + rim_hex).encode()).hexdigest()[:12] + ".png"
    out = GRADED / key
    if not out.exists():
        rim = tuple(int(rim_hex[i:i + 2], 16) for i in (1, 3, 5))
        s = 900
        img = ImageOps.fit(_open(rel), (s, s), Image.LANCZOS, centering=(0.5, 0.42))
        img = ImageEnhance.Brightness(ImageEnhance.Contrast(
            ImageEnhance.Color(img).enhance(1.18)).enhance(1.08)).enhance(0.94)
        img = Image.blend(img, Image.new("RGB", (s, s), INDIGO), 0.16)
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
                                      fill=(255, 255, 255, 34))
        Image.alpha_composite(canvas, sheen.filter(ImageFilter.GaussianBlur(26))).save(out)
    return _plate(out, diam)
