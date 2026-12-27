"""Cinematic real-media compositing (2026-12-19): photos graded with PIL
(indigo tint, vignette, scrims, rounded masks, soft shadows, glow),
cached under assets/real/graded/, placed as ImageMobjects in Manim.
Simplified 2026-12-27: dead plates (document, phone_bleed/hero,
delivery_night, race, podium — imported by no shot) removed; one shared
_shadow_layer/_assemble; cache keys and pixels unchanged.
"""
import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageOps

from components.plates import (DEFAULT_H, DEFAULT_W, INDIGO_RGB as INDIGO,
                               assemble_rgba as _assemble,
                               atomic_save_image as _atomic_save,
                               cache_key as _cache_key,
                               get_frame_dimensions as _get_frame_dimensions,
                               grade_image as _grade, open_asset_rgb,
                               resolve_contained_asset_path as _resolve_contained,
                               rounded_mask as _rounded_mask,
                               scrim_image as _scrim,
                               shadow_layer as _shadow_layer,
                               vignette_image as _vignette)
from theme import C, ensure_contrast

REAL = Path(__file__).resolve().parent / "assets" / "real"
GRADED = REAL / "graded"


def _manim():
    """Lazily import Manim only when building scene mobjects (keeps realmedia headless-safe)."""
    import manim
    return manim


def _graded_path(filename):
    """Strictly contain graded cache output paths inside GRADED via is_relative_to()."""
    GRADED.mkdir(parents=True, exist_ok=True)
    return _resolve_contained(GRADED, filename)


def _open(name):
    return open_asset_rgb(REAL, "", name)


def _ensure_src_path(name):
    """Ensure source file is strictly contained under assets/real/ and return its Path."""
    p = _resolve_contained(REAL, name)
    if not p.exists():
        _open(name).close()
        p = _resolve_contained(REAL, name)
    return p


def _cover(img, w, h):
    return ImageOps.fit(img, (w, h), Image.LANCZOS)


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


def render_bg_plate(name, darken=0.5, tint=0.38, scrims=(("bottom", 0.9, 0.6), ("top", 0.55, 0.35))):
    """Headless 4K (3840x2160) graded background plate generator; returns cached file Path."""
    src_path = _ensure_src_path(name)
    key = _cache_key(
        f"bg4k_{Path(name).stem}",
        (DEFAULT_W, DEFAULT_H, darken, tint, tuple(scrims)),
        source_path=src_path,
    ) + ".jpg"
    out = _graded_path(key)
    if not out.exists():
        img = _vignette(_grade(_cover(_open(name), DEFAULT_W, DEFAULT_H), darken, tint))
        for side, s, f in scrims:
            img = _scrim(img, side, s, f)
        _atomic_save(img, out, quality=92)
    return out


def bg(name, darken=0.5, tint=0.38, scrims=(("bottom", 0.9, 0.6), ("top", 0.55, 0.35))):
    """Full-bleed 3840x2160 (4K) graded background plate."""
    return _plate(render_bg_plate(name, darken=darken, tint=tint, scrims=scrims))


def gauge_plate(name="baghdad_clean.jpg"):
    """Baghdad night bridge, heavily softened behind the gauges; lightened
    so the plate alone never reads black (mean ~33/255, 2026-12-19)."""
    src_path = _ensure_src_path(name)
    key = _cache_key(
        f"gaugeplate7_{Path(name).stem}",
        (DEFAULT_W, DEFAULT_H, "blur26", 1.02, 0.24, 0.95, 1.02),
        source_path=src_path,
    ) + ".jpg"
    out = _graded_path(key)
    if not out.exists():
        img = _cover(_open(name), DEFAULT_W, DEFAULT_H).filter(ImageFilter.GaussianBlur(26))
        img = _grade(img, darken=1.02, tint=0.24, sat=0.95, con=1.02)
        img = _scrim(_scrim(_vignette(img, 0.34), "top", 0.55, 0.40), "bottom", 0.49, 0.52)
        _atomic_save(img, out, quality=92)
    return _plate(out)


def card(name, width=5.0, ratio=0.72, radius=48, darken=0.92, tint=0.08,
         rim=(240, 180, 41), tilt=0):
    """Foreground photo card: rounded mask, gold rim, soft drop shadow."""
    src_path = _ensure_src_path(name)
    key = _cache_key(
        f"card_{Path(name).stem}",
        (1100, ratio, radius, darken, tint, tuple(rim), tilt),
        source_path=src_path,
    ) + ".png"
    out = _graded_path(key)
    if not out.exists():
        w, h = 1100, int(1100 * ratio)
        img = _scrim(_grade(_cover(_open(name), w, h), darken, tint, sat=1.12),
                     "bottom", 0.45, 0.4)
        photo = img.convert("RGBA")
        photo.putalpha(_rounded_mask(w, h, radius))
        out_img = _assemble(photo, (w + 160, h + 160), (80, 64), 32, radius, 28,
                            tilt=tilt, rim=rim + (235,))
        _atomic_save(out_img, out)
    return _plate(out, width)


def render_glow_plate(color=(240, 180, 41), alpha=110):
    """Headless vectorized radial light pool generator; returns cached file Path."""
    key = _cache_key("glow", (tuple(color), alpha, 900)) + ".png"
    out = _graded_path(key)
    if not out.exists():
        s = 900
        half = s / 2.0
        yy, xx = np.ogrid[:s, :s]
        dist = np.hypot(xx - half, yy - half) / half
        falloff = np.clip(1.0 - dist, 0.0, 1.0)
        a_arr = np.clip(alpha * (falloff * falloff), 0.0, 255.0).astype(np.uint8)
        rgba = np.empty((s, s, 4), dtype=np.uint8)
        rgba[:, :, 0] = color[0]
        rgba[:, :, 1] = color[1]
        rgba[:, :, 2] = color[2]
        rgba[:, :, 3] = a_arr
        img = Image.fromarray(rgba, mode="RGBA").filter(ImageFilter.GaussianBlur(40))
        _atomic_save(img, out)
    return out


def glow(color=(240, 180, 41), width=6.0, alpha=110):
    """Soft radial light pool behind a hero."""
    return _plate(render_glow_plate(color=color, alpha=alpha), width)


def split(right_name, left_name, darken=0.72, tint=0.18, seam=0.5, blur=60, half=False):
    """Two real photos fused full-bleed, soft vertical seam (RTL: first
    photo on the right). half=True covers each into its own half-frame."""
    r_src = _ensure_src_path(right_name)
    l_src = _ensure_src_path(left_name)
    key = _cache_key(
        f"split4k_{Path(right_name).stem}_{Path(left_name).stem}",
        (DEFAULT_W, DEFAULT_H, darken, tint, seam, blur, half),
        source_path=(r_src, l_src),
    ) + ".jpg"
    out = _graded_path(key)
    if not out.exists():
        w, h = DEFAULT_W, DEFAULT_H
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
        _atomic_save(img, out, quality=92)
    return _plate(out)


def render_phone_plate(tilt=3, *, top=(24, 46, 94), bottom=(12, 16, 48),
                       rim=(136, 152, 188), dots=True, show_cta=True, photo_path=None):
    """Headless realistic beveled/3D-styled smartphone hardware renderer; returns cached file Path.

    Features a brushed metallic chamfered outer titanium frame with directional
    specular bevels, side hardware buttons, recessed obsidian screen bezel,
    Dynamic Island camera pill with sapphire lens glint, diagonal glass specular
    sheen, soft studio depth shadow, and optional real photo/cutout compositing.
    """
    src_photo = Path(photo_path) if photo_path else None
    key = _cache_key(
        "phone_hw3d_v1",
        (tilt, tuple(top), tuple(bottom), tuple(rim), bool(dots), bool(show_cta), str(src_photo or "")),
        source_path=src_photo if (src_photo and src_photo.is_file()) else None,
    ) + ".png"
    out = _graded_path(key)
    if not out.exists():
        w, h = 600, 1220
        r_outer = 92
        pad_x, pad_y = 130, 120
        canvas = Image.new("RGBA", (w + pad_x * 2, h + pad_y * 2), (0, 0, 0, 0))

        # 1. Optional transparent cutout fast-path when caller supplies an alpha device PNG
        if src_photo is not None and src_photo.is_file():
            cut = Image.open(src_photo).convert("RGBA")
            alpha_min = cut.getchannel("A").getextrema()[0]
            if alpha_min < 245:
                cut.thumbnail((w, h), Image.LANCZOS)
                cw, ch = cut.size
                out_img = _assemble(cut, (cw + 200, ch + 200), (100, 88), 28, 36, 36, tilt=tilt)
                _atomic_save(out_img, out)
                return out

        # 2. Soft studio depth shadow + optional ambient rim glow
        glow_im = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(glow_im).rounded_rectangle(
            [pad_x - 24, pad_y - 24, pad_x + w + 24, pad_y + h + 24],
            r_outer + 24,
            fill=tuple(rim) + (68,),
        )
        canvas.alpha_composite(glow_im.filter(ImageFilter.GaussianBlur(44)), (0, 0))

        # Side metallic hardware buttons (volume rocker left, power/action right)
        bd = ImageDraw.Draw(canvas, "RGBA")
        btn_col = (146, 156, 182, 245)
        btn_hi = (224, 232, 248, 220)
        for by0, by1 in ((250, 326), (366, 468), (492, 594)):
            bd.rounded_rectangle([pad_x - 8, pad_y + by0, pad_x + 4, pad_y + by1], 4, fill=btn_col)
            bd.line([pad_x - 7, pad_y + by0 + 6, pad_x - 7, pad_y + by1 - 6], fill=btn_hi, width=2)
        bd.rounded_rectangle([pad_x + w - 4, pad_y + 340, pad_x + w + 9, pad_y + 492], 4, fill=btn_col)
        bd.line([pad_x + w + 7, pad_y + 348, pad_x + w + 7, pad_y + 484], fill=btn_hi, width=2)

        # 3. Metallic chamfered outer titanium frame (directional 3D key-to-shadow gradient)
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
        # Outer specular chamfer + dark inner lip
        fd.rounded_rectangle([2, 2, w - 3, h - 3], r_outer - 2, outline=(245, 248, 255, 130), width=3)
        fd.rounded_rectangle([7, 7, w - 8, h - 8], r_outer - 6, outline=(18, 20, 34, 220), width=4)
        # Recessed obsidian glass bezel
        bezel_in = 14
        fd.rounded_rectangle(
            [bezel_in, bezel_in, w - bezel_in, h - bezel_in],
            r_outer - 12,
            fill=(8, 9, 18, 255),
            outline=tuple(rim) + (175,),
            width=2,
        )

        # 4. Recessed OLED display panel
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
        # Home indicator pill
        sd.rounded_rectangle([sw // 2 - 106, sh - 54, sw // 2 + 106, sh - 40], 7, fill=(235, 238, 250, 215))

        # Subtle inner recessed bezel shadow + diagonal Gorilla Glass specular sheen
        sheen = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        ImageDraw.Draw(sheen).polygon(
            [(0, 0), (int(sw * 0.62), 0), (int(sw * 0.16), int(sh * 0.72)), (0, int(sh * 0.52))],
            fill=(255, 255, 255, 28),
        )
        screen = Image.alpha_composite(screen.convert("RGBA"), sheen.filter(ImageFilter.GaussianBlur(10)))
        smask = _rounded_mask(sw, sh, r_outer - 22)
        screen.putalpha(smask)
        frame.alpha_composite(screen, (scr_in, scr_in))

        # Inner recessed screen rim highlight
        fd.rounded_rectangle(
            [scr_in, scr_in, w - scr_in, h - scr_in],
            r_outer - 22,
            outline=(255, 255, 255, 42),
            width=2,
        )

        # 5. Dynamic Island camera pill with sapphire lens ring & specular glint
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

        # Composite metallic chassis onto studio canvas with soft directional depth shadow
        body_with_shadow = _assemble(frame, (w + pad_x * 2, h + pad_y * 2), (pad_x, pad_y), 28, r_outer, 40)
        canvas.alpha_composite(body_with_shadow, (0, 0))
        if tilt:
            canvas = canvas.rotate(tilt, resample=Image.BICUBIC, expand=True)
        _atomic_save(canvas, out)
    return out


def phone(width=3.1, tilt=3):
    """Smartphone object: realistic beveled 3D hardware, glowing app grid, soft shadow."""
    return _plate(render_phone_plate(tilt=tilt), width)


def render_document_real_plate(tilt=-1.6):
    """Headless vectorized photographic decree generator; returns cached file Path."""
    key = _cache_key("document_real_v6", (1500, 1020, tilt)) + ".png"
    out = _graded_path(key)
    if not out.exists():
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
        from arabic_text import load_kufi_pil_font
        font = load_kufi_pil_font(150, weight="Black")
        std.text((320, 152), "مؤقت", font=font, fill=ink, anchor="mm",
                 direction="rtl", language="ar")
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
        out_img = _assemble(body, (w + 260, h + 360), (130, 118), 24, 14, 85,
                            alpha=118, tilt=tilt)
        _atomic_save(out_img, out)
    return out


def document_real(width=8.6, tilt=-1.6):
    """Photographic decree: fibrous aged paper, raking light, curled
    corner, embossed seal, ink signature, distressed مؤقت stamp printed
    into the paper. Hero text is typeset in Manim on top."""
    return _plate(render_document_real_plate(tilt=tilt), width)


def delivery_driver_plate():
    """S03: real delivery driver, tight crop on hands+parcels, warm key
    light so the parcel is a lit hero. Source ch02_04/delivery_boxes.jpg."""
    src_path = _ensure_src_path("ch02_04/delivery_boxes.jpg")
    key = _cache_key(
        "delivery_driver_v3_4k",
        (DEFAULT_W, DEFAULT_H, "crop06-92", "warm-key"),
        source_path=src_path,
    ) + ".jpg"
    out = _graded_path(key)
    if not out.exists():
        w, h = DEFAULT_W, DEFAULT_H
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
        _atomic_save(img, out, quality=93)
    return _plate(out)


# --- GTMI gauge factory (S05): one geometry for every gauge. 240-degree
# sweep, 0 at right (-30 deg), 50 top, 100 left (210 deg) — RTL reading.
# angle(v) = -30 + 2.4*v, exactly proportional for needle and lit arc.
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
    """Dial face + WCAG 2.2 SC 1.4.11 track arc + ticks wholly OUTSIDE the arc."""
    m = _manim()
    cx, cy = center
    face_bg = C.SURFACE_DEEP
    track_col = ensure_contrast(C.TRACK, face_bg, large=True, fallbacks=(C.TRACK, C.BORDER, C.SLATE_LIGHT))
    minor_col = ensure_contrast(C.SLATE_LIGHT, face_bg, large=True, fallbacks=(C.SLATE_LIGHT, C.CREAM))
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
    """Real city photograph disc filling a gauge centre, accent rim, sheen."""
    src_path = _ensure_src_path(rel)
    key = _cache_key("gdisc2", (rel, rim_hex, 900), source_path=src_path) + ".png"
    out = _graded_path(key)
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
        out_img = Image.alpha_composite(canvas, sheen.filter(ImageFilter.GaussianBlur(26)))
        _atomic_save(out_img, out)
    return _plate(out, diam)
