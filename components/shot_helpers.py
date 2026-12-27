"""Unified chapter plate engines, scene choreographers, and shared shot helpers.

Centralizes all reusable helpers previously duplicated or cross-imported across
`shots02_promises.py` .. `shots14_tests.py` so every chapter file depends ONLY on
`common.py`, `components/`, `theme.py`, and `realmedia.py` (strict DAG, zero
cross-chapter `shots*.py` imports).

All asset resolution uses canonical paths strictly contained under `assets/real/`
via `components.plates.open_asset_rgb` / `resolve_canonical_asset_path` (zero `..`),
all sizing uses modern `.scale_to_fit_width()` / `.scale_to_fit_height()`, and all
colors resolve through `theme.C` tokens.
"""
from __future__ import annotations

import hashlib
import math
import random
import re
from pathlib import Path

import numpy as np
from manim import (
    DOWN,
    LEFT,
    RIGHT,
    UP,
    Animation,
    Arc,
    Circle,
    Create,
    DecimalNumber,
    Dot,
    Group,
    GrowFromCenter,
    ImageMobject,
    Line,
    Polygon,
    Rectangle,
    Rotate,
    RoundedRectangle,
    SVGMobject,
    Transform,
    VGroup,
    VMobject,
)
from manim.animation.numbers import ChangeDecimalToValue
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

from arabic_text import ar, pop_in, write_rtl
from components.badges import (
    CORAL,
    CREAM,
    GOLD,
    SKY,
    TEAL,
    big as _common_big,
    bignum as _common_bignum,
    headline,
    icon,
    num,
    qmark,
)
from components.cards import paper_sheet
from components.charts import prime_counters, rtl_counter
from components.layout import (
    HEADLINE_MAX_WIDTH,
    REPO_ROOT,
    crossfade_plate,
    ensure_logo,
    fit,
    header,
    reveal_text,
    rtl_row,
    store_shot,
    transition_plate,
)
from components.plates import (
    DEFAULT_H,
    DEFAULT_W,
    INDIGO_RGB,
    atomic_save_image,
    build_plate_mob,
    cache_key,
    cover_crop,
    finish_plate_image,
    grade_image,
    make_photo_card,
    open_asset_rgb,
    scrim_image,
    vignette_image,
)
from realmedia import bg
from theme import C

REAL_ROOT = REPO_ROOT / "assets" / "real"
W, H = DEFAULT_W, DEFAULT_H
VER = "mustafa-dec26-4k"


def _rgb(color: str | tuple[int, int, int]) -> tuple[int, int, int]:
    if isinstance(color, str):
        hx = color.lstrip("#")
        return (int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16))
    return color


class ChapterPlateEngine:
    """Parameterized 4K (3840x2160) plate & photo-card builder for a chapter family."""

    def __init__(self, subdir: str, cache_subdir: str = "graded", center_mode: bool = False):
        self.subdir = subdir
        self.assets_dir = REAL_ROOT / subdir if subdir else REAL_ROOT
        self.cache_dir = self.assets_dir / cache_subdir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.center_mode = center_mode

    def open(self, name: str) -> Image.Image:
        return open_asset_rgb(self.assets_dir, self.subdir, name)

    def key(self, prefix: str, params: object) -> str:
        return f"{cache_key(prefix, (W, H, params))}.jpg"

    def cover(self, img: Image.Image, w: int, h: int, focus: tuple[float, float] = (0.5, 0.5),
              zoom: float = 1.0) -> Image.Image:
        return cover_crop(img, w, h, focus=focus, zoom=zoom, center_mode=self.center_mode)

    def grade(self, img: Image.Image, darken: float = 0.55, tint: float = 0.34,
              sat: float = 1.14, con: float = 1.09, sharpen: bool = False) -> Image.Image:
        return grade_image(img, darken=darken, tint=tint, sat=sat, con=con,
                           tint_rgb=INDIGO_RGB, sharpen=sharpen)

    def vignette(self, img: Image.Image, strength: float = 0.5, blur_div: int = 8) -> Image.Image:
        return vignette_image(img, strength=strength, blur_div=blur_div)

    def scrim(self, img: Image.Image, side: str, strength: float, frac: float) -> Image.Image:
        return scrim_image(img, side, strength, frac)

    def finish(self, img: Image.Image,
               scrims: tuple[tuple[str, float, float], ...] = (("bottom", 0.75, 0.45), ("top", 0.55, 0.32)),
               vignette_strength: float = 0.5) -> Image.Image:
        return finish_plate_image(img, scrims=scrims, vignette_strength=vignette_strength)

    def mob(self, img: Image.Image | None, key: str, width: float | None = None,
            height: float | None = None, quality: int = 92, z_index: int | None = None):
        return build_plate_mob(img, self.cache_dir / key, width=width, height=height,
                               quality=quality, z_index=z_index)

    def obj_mob(self, img: Image.Image, key: str, width: float):
        out = self.cache_dir / key
        atomic_save_image(img, out)
        mob = ImageMobject(str(out))
        mob.scale_to_fit_width(width)
        return mob

    def glow_at(self, img: Image.Image, cx: int, cy: int, r: int,
                color: tuple[int, int, int], alpha: int = 110) -> Image.Image:
        layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(layer).ellipse([cx - r, cy - r, cx + r, cy + r], fill=color + (alpha,))
        return Image.alpha_composite(
            img.convert("RGBA"), layer.filter(ImageFilter.GaussianBlur(r // 2))
        ).convert("RGB")

    def base(self, name: str, darken: float, tint: float,
             focus: tuple[float, float] = (0.5, 0.5), zoom: float = 1.0,
             sat: float = 1.12, blur: float = 0, crop: tuple[float, float, float, float] | None = None) -> Image.Image:
        img = self.open(name)
        if crop:
            img = img.crop((int(img.width * crop[0]), int(img.height * crop[1]),
                            int(img.width * crop[2]), int(img.height * crop[3])))
        img = self.cover(img, W, H, focus, zoom)
        if blur:
            img = img.filter(ImageFilter.GaussianBlur(blur))
        return self.grade(img, darken, tint, sat)

    def plate(self, name: str, darken: float = 0.55, tint: float = 0.34,
              focus: tuple[float, float] = (0.5, 0.5), sat: float = 1.14,
              scrims: tuple[tuple[str, float, float], ...] = (("bottom", 0.88, 0.55), ("top", 0.62, 0.38)),
              zoom: float = 1.0, blur: float = 0, sharpen: bool = False,
              z_index: int | None = None):
        key = self.key(f"p_{Path(name).stem}", (darken, tint, focus, sat, scrims, zoom, blur, sharpen))
        if (self.cache_dir / key).exists():
            return self.mob(None, key, z_index=z_index)
        img = self.grade(self.cover(self.open(name), W, H, focus, zoom), darken, tint, sat, sharpen=sharpen)
        if blur:
            img = img.filter(ImageFilter.GaussianBlur(blur))
        return self.mob(self.finish(img, scrims), key, z_index=z_index)

    def ext_plate(self, rel: str, darken: float = 0.66, tint: float = 0.28,
                  focus: tuple[float, float] = (0.5, 0.5), sat: float = 1.16,
                  scrims: tuple[tuple[str, float, float], ...] = (("bottom", 0.82, 0.46), ("top", 0.58, 0.34)),
                  zoom: float = 1.0, blur: float = 0, crop: tuple[float, float, float, float] | None = None,
                  con: float = 1.10):
        key = self.key("xp_" + rel.replace("/", "_"),
                       (darken, tint, focus, sat, scrims, zoom, blur, crop, con))
        if (self.cache_dir / key).exists():
            return self.mob(None, key)
        img = self.open(rel)
        if crop:
            img = img.crop((int(img.width * crop[0]), int(img.height * crop[1]),
                            int(img.width * crop[2]), int(img.height * crop[3])))
        img = self.cover(img, W, H, focus, zoom)
        if blur:
            img = img.filter(ImageFilter.GaussianBlur(blur))
        img = self.grade(img, darken=darken, tint=tint, sat=sat, con=con)
        img = self.glow_at(img, int(W * 0.78), int(H * 0.22), 900, (255, 190, 110), 42)
        img = self.glow_at(img, int(W * 0.14), int(H * 0.9), 800, (70, 90, 200), 36)
        return self.mob(self.finish(img, scrims), key)

    def bleed(self, name: str, side: str = "right", frac: float = 0.58,
              darken: float = 0.72, tint: float = 0.22,
              focus: tuple[float, float] = (0.5, 0.5), zoom: float = 1.0,
              blur: float = 0, z_index: int | None = None):
        key = self.key(f"b_{Path(name).stem}", (side, frac, darken, tint, focus, zoom, blur))
        if (self.cache_dir / key).exists():
            return self.mob(None, key, z_index=z_index)
        base_img = Image.new("RGB", (W, H), (14, 1, 36))
        bd = ImageDraw.Draw(base_img)
        for x in range(W):
            t = x / W
            bd.line([x, 0, x, H], fill=(int(13 + 20 * t), int(1 + 7 * t), int(34 + 30 * t)))
        pw = int(W * frac)
        ph = self.grade(self.cover(self.open(name), pw, H, focus, zoom), darken, tint, sat=1.18)
        if blur:
            ph = ph.filter(ImageFilter.GaussianBlur(blur))
        mask = Image.new("L", (pw, H), 0)
        md = ImageDraw.Draw(mask)
        for x in range(pw):
            t = x / pw
            a = min(1.0, t / 0.36) if side == "right" else min(1.0, (1 - t) / 0.36)
            md.line([x, 0, x, H], fill=int(255 * a * a))
        base_img.paste(ph, (W - pw if side == "right" else 0, 0), mask.filter(ImageFilter.GaussianBlur(24)))
        return self.mob(self.finish(base_img, (("bottom", 0.7, 0.4), ("top", 0.5, 0.32))), key, z_index=z_index)

    def split_rel(self, right_rel: str, left_rel: str, darken: float = 0.66, tint: float = 0.28,
                  seam: float = 0.5, rfocus: tuple[float, float] = (0.5, 0.5),
                  lfocus: tuple[float, float] = (0.5, 0.5), rzoom: float = 1.0, lzoom: float = 1.0,
                  rsat: float = 1.16, lsat: float = 1.16, rblur: float = 0, lblur: float = 0,
                  scrims: tuple[tuple[str, float, float], ...] = (("top", 0.62, 0.36), ("bottom", 0.86, 0.46))):
        key = self.key(
            "xs_" + right_rel.replace("/", "_") + "_" + left_rel.replace("/", "_"),
            (darken, tint, seam, rfocus, lfocus, rzoom, lzoom, rsat, lsat, rblur, lblur, scrims),
        )
        if (self.cache_dir / key).exists():
            return self.mob(None, key)

        def _side(rel, focus, zoom, sat, blur):
            im = self.cover(self.open(rel), W, H, focus, zoom)
            if blur:
                im = im.filter(ImageFilter.GaussianBlur(blur))
            return self.grade(im, darken, tint, sat)

        r_img = _side(right_rel, rfocus, rzoom, rsat, rblur)
        l_img = _side(left_rel, lfocus, lzoom, lsat, lblur)
        mask = Image.new("L", (W, H), 0)
        ImageDraw.Draw(mask).rectangle([int(W * seam), 0, W, H], fill=255)
        img = Image.composite(r_img, l_img, mask.filter(ImageFilter.GaussianBlur(46)))
        seam_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(seam_layer).rectangle(
            [int(W * seam) - 26, 0, int(W * seam) + 26, H], fill=(4, 0, 16, 120)
        )
        img = Image.alpha_composite(
            img.convert("RGBA"), seam_layer.filter(ImageFilter.GaussianBlur(30))
        ).convert("RGB")
        return self.mob(self.finish(img, scrims), key)

    def plate2(self, name: str, focus: tuple[float, float] = (0.5, 0.5), darken: float = 0.82,
               tint: float = 0.16, scrims: tuple[tuple[str, float, float], ...] = (("bottom", 0.62, 0.4),),
               flip: bool = False, sat: float = 1.18, warm: float = 0.0, glow: tuple | None = None,
               blur: float = 0, w: int = W, h: int = H, crop: tuple[float, float, float, float] | None = None):
        key = self.key(
            f"fixb_{Path(name).stem}",
            (VER, name, crop, focus, darken, tint, scrims, flip, sat, warm, glow, blur, w, h),
        )
        if (self.cache_dir / key).exists():
            return self.mob(None, key)
        src = self.open(name)
        if crop:
            src = src.crop((round(src.width * crop[0]), round(src.height * crop[1]),
                            round(src.width * crop[2]), round(src.height * crop[3])))
        img = self.cover(src, w, h, focus)
        if blur:
            img = img.filter(ImageFilter.GaussianBlur(blur))
        if flip:
            img = img.transpose(Image.FLIP_LEFT_RIGHT)
        img = ImageEnhance.Color(img).enhance(sat)
        img = ImageEnhance.Contrast(img).enhance(1.10)
        img = ImageEnhance.Brightness(img).enhance(darken)
        if warm:
            img = Image.blend(img, Image.new("RGB", img.size, (255, 166, 66)), warm)
        img = Image.blend(img, Image.new("RGB", img.size, INDIGO_RGB), tint)
        img = img.filter(ImageFilter.UnsharpMask(2.2, 68, 2))
        if glow:
            gx, gy, col, alpha = glow
            g = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            rx, ry = int(w * 0.45), int(h * 0.50)
            ImageDraw.Draw(g).ellipse([w * gx - rx, h * gy - ry, w * gx + rx, h * gy + ry], fill=col + (alpha,))
            img = Image.alpha_composite(
                img.convert("RGBA"), g.filter(ImageFilter.GaussianBlur(int(210 * w / 2560)))
            ).convert("RGB")
        img = self.vignette(img, strength=0.34, blur_div=9)
        for side, a, f in scrims:
            img = self.scrim(img, side, a, f)
        return self.mob(img, key)

    def glow_mob(self, color: tuple[int, int, int] = (240, 180, 41), width: float = 5.0,
                 alpha: int = 120, z_index: int | None = None):
        key = f"glow_{color[0]}_{color[1]}_{color[2]}_{alpha}.png"
        out = self.cache_dir / key
        if not out.exists():
            s = 800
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
            atomic_save_image(Image.fromarray(rgba, mode="RGBA").filter(ImageFilter.GaussianBlur(36)), out)
        mob = ImageMobject(str(out))
        mob.scale_to_fit_width(width)
        if z_index is not None:
            mob.set_z_index(z_index)
        return mob

    def glow_ellipse(self, width: float, height: float,
                     color: tuple[int, int, int] = (240, 180, 41), alpha: int = 110):
        mob = self.glow_mob(color, width, alpha)
        mob.stretch_to_fit_height(height)
        return mob

    def photo_card_rounded(self, name: str, width: float, height: float,
                           focus: tuple[float, float] = (0.5, 0.4), border: str = GOLD,
                           darken: float = 0.98, crop: tuple[float, float, float, float] | None = None):
        src = self.open(name)
        if crop:
            src = src.crop((round(src.width * crop[0]), round(src.height * crop[1]),
                            round(src.width * crop[2]), round(src.height * crop[3])))
        key = hashlib.md5((VER + f"card|{name}|{width}|{height}|{focus}|{darken}|{crop}").encode()).hexdigest()[:14]
        return make_photo_card(
            src, self.cache_dir / f"{key}.jpg", width, height, focus=focus,
            darken=darken, tint=0.04, sat=1.05, con=1.04, border=border,
            border_width=5, rounded=True, corner_radius=0.09,
            shadow_color=C.SHADOW, shadow_opacity=0.45, shadow_offset=(0.07, -0.07),
            px_scale=round(1400 / max(width, 0.1)), sharpen=True, center_mode=False,
        )

    def photo_card_framed(self, name: str, width: float, height: float,
                          focal: tuple[float, float] = (0.5, 0.5), darken: float = 0.92,
                          tint: float = 0.12, border: str = C.CREAM, sat: float = 1.18):
        key = cache_key(f"card_{Path(name).stem}", (name, width, height, focal, darken, tint, sat))
        return make_photo_card(
            self.open(name), self.cache_dir / f"{key}.jpg", width, height, focus=focal,
            darken=darken, tint=tint, sat=sat, con=1.08, border=border,
            border_width=3, rounded=False, shadow_color=C.SHADOW,
            shadow_opacity=0.55, shadow_offset=(0.09, -0.09),
            px_scale=220, sharpen=False, center_mode=True,
        )

    def fg(self, name: str, width: float, height: float, focus: tuple[float, float] = (0.5, 0.45),
           feather: float = 0.10, darken: float = 1.0, tint: float = 0.05, flip: bool = False,
           tilt: float = 0, sat: float = 1.12, shadow: bool = True, blur: float = 0):
        px_w, px_h = 1500, max(220, round(1500 * height / width))
        img = self.cover(self.open(name), px_w, px_h, focus)
        if flip:
            img = img.transpose(Image.FLIP_LEFT_RIGHT)
        img = self.grade(img, darken, tint, sat=sat, con=1.07, sharpen=True)
        if blur:
            img = img.filter(ImageFilter.GaussianBlur(blur))
        pad = 130
        canvas = Image.new("RGBA", (px_w + pad * 2, px_h + pad * 2), (0, 0, 0, 0))
        mask = Image.new("L", (px_w, px_h), 0)
        inset = int(min(px_w, px_h) * feather)
        ImageDraw.Draw(mask).rounded_rectangle([inset, inset, px_w - inset, px_h - inset], inset + 30, fill=255)
        mask = mask.filter(ImageFilter.GaussianBlur(max(8, inset // 2)))
        if shadow:
            sh = Image.new("RGBA", (px_w, px_h), (2, 0, 14, 215))
            sh.putalpha(mask.filter(ImageFilter.GaussianBlur(34)))
            canvas.alpha_composite(sh, (pad + 26, pad + 42))
        photo = img.convert("RGBA")
        photo.putalpha(mask)
        canvas.alpha_composite(photo, (pad, pad))
        if tilt:
            canvas = canvas.rotate(tilt, resample=Image.BICUBIC, expand=True)
        key = cache_key("fg", (VER, name, width, height, focus, feather, darken, tint, flip, tilt, sat, shadow, blur)) + ".png"
        out = self.cache_dir / key
        if not out.exists():
            atomic_save_image(canvas, out)
        mob = ImageMobject(str(out))
        mob.scale_to_fit_width(width * (px_w + pad * 2) / px_w)
        return mob

    def clean_photo(self, name: str, width: float, height: float,
                    focus: tuple[float, float] = (0.5, 0.4), border: str = GOLD):
        px_w, px_h = 1300, max(220, round(1300 * height / width))
        img = self.grade(self.cover(self.open(name), px_w, px_h, focus), 1.0, 0.03, sat=1.06, con=1.04, sharpen=True)
        pad = 90
        canvas = Image.new("RGBA", (px_w + pad * 2, px_h + pad * 2), (0, 0, 0, 0))
        mask = Image.new("L", (px_w, px_h), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, px_w - 1, px_h - 1], 44, fill=255)
        sh = Image.new("RGBA", (px_w, px_h), (2, 0, 14, 200))
        sh.putalpha(mask.filter(ImageFilter.GaussianBlur(26)))
        canvas.alpha_composite(sh, (pad + 20, pad + 34))
        photo = img.convert("RGBA")
        photo.putalpha(mask)
        canvas.alpha_composite(photo, (pad, pad))
        ImageDraw.Draw(canvas).rounded_rectangle(
            [pad, pad, pad + px_w - 1, pad + px_h - 1], 44, outline=_rgb(border) + (255,), width=7
        )
        key = cache_key("clean", (VER, name, width, height, focus, border)) + ".png"
        out = self.cache_dir / key
        if not out.exists():
            atomic_save_image(canvas, out)
        mob = ImageMobject(str(out))
        mob.scale_to_fit_width(width * (px_w + pad * 2) / px_w)
        return mob

    def photo_obj(self, rel: str, width: float = 4.0, ratio: float = 1.25, radius: int = 44,
                  rim: str | tuple[int, int, int] = (240, 180, 41), tilt: float = 0,
                  focus: tuple[float, float] = (0.5, 0.5), zoom: float = 1.0,
                  darken: float = 0.96, sat: float = 1.14, bottom_shade: float = 0.55):
        rim_rgb = _rgb(rim)
        key = cache_key("po_" + rel.replace("/", "_"),
                        (ratio, radius, rim_rgb, tilt, focus, zoom, darken, sat, bottom_shade)) + ".png"
        w, h = 900, int(900 * ratio)
        img = self.cover(self.open(rel), w, h, focus, zoom)
        img = ImageEnhance.Color(img).enhance(sat)
        img = ImageEnhance.Contrast(img).enhance(1.08)
        img = ImageEnhance.Brightness(img).enhance(darken)
        if bottom_shade:
            img = self.scrim(img, "bottom", bottom_shade, 0.42)
        canvas = Image.new("RGBA", (w + 240, h + 240), (0, 0, 0, 0))
        glow_im = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(glow_im).rounded_rectangle([70, 70, w + 170, h + 170], radius + 30, fill=rim_rgb + (70,))
        canvas.alpha_composite(glow_im.filter(ImageFilter.GaussianBlur(46)), (0, 0))
        shadow = Image.new("RGBA", (w, h), (0, 0, 0, 215))
        sm = Image.new("L", (w, h), 0)
        ImageDraw.Draw(sm).rounded_rectangle([0, 0, w, h], radius, fill=255)
        shadow.putalpha(sm.filter(ImageFilter.GaussianBlur(34)))
        canvas.alpha_composite(shadow, (120, 148))
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, w, h], radius, fill=255)
        photo = img.convert("RGBA")
        photo.putalpha(mask)
        canvas.alpha_composite(photo, (120, 110))
        d = ImageDraw.Draw(canvas, "RGBA")
        d.rounded_rectangle([120, 110, 120 + w, 110 + h], radius, outline=rim_rgb + (240,), width=7)
        sheen = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(sheen).polygon([(0, 0), (w * 0.55, 0), (w * 0.18, h), (0, h)], fill=(255, 255, 255, 26))
        sheen.putalpha(Image.composite(sheen.split()[3], Image.new("L", (w, h), 0), mask))
        canvas.alpha_composite(sheen, (120, 110))
        if tilt:
            canvas = canvas.rotate(tilt, resample=Image.BICUBIC, expand=True)
        return self.obj_mob(canvas, key, width)

    def phone_obj(self, width: float = 3.4, top: tuple[int, int, int] = (20, 90, 92),
                  bottom: tuple[int, int, int] = (16, 10, 62), rim: tuple[int, int, int] = (45, 212, 191),
                  dots: bool = True, tilt: float = 0):
        w, h = 640, 1300
        canvas = Image.new("RGBA", (w + 260, h + 260), (0, 0, 0, 0))
        shadow = Image.new("RGBA", (w, h), (0, 0, 0, 215))
        sm = Image.new("L", (w, h), 0)
        ImageDraw.Draw(sm).rounded_rectangle([0, 0, w, h], 92, fill=255)
        shadow.putalpha(sm.filter(ImageFilter.GaussianBlur(42)))
        canvas.alpha_composite(shadow, (130, 158))
        glow_im = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(glow_im).rounded_rectangle([96, 96, 96 + w + 68, 96 + h + 68], 120, fill=rim + (86,))
        canvas.alpha_composite(glow_im.filter(ImageFilter.GaussianBlur(52)), (0, 0))
        body = Image.new("RGBA", (w, h), (14, 12, 28, 255))
        screen = Image.new("RGB", (w - 40, h - 40))
        sd = ImageDraw.Draw(screen)
        for y in range(screen.height):
            t = y / screen.height
            sd.line([0, y, screen.width, y], fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
        pool = Image.new("RGBA", screen.size, (0, 0, 0, 0))
        ImageDraw.Draw(pool).ellipse([-160, -260, screen.width + 160, 620], fill=(190, 255, 240, 52))
        screen = Image.alpha_composite(screen.convert("RGBA"), pool.filter(ImageFilter.GaussianBlur(70))).convert("RGB")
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
        d.rounded_rectangle([w // 2 - 120, h - 104, w // 2 + 120, h - 86], 9, fill=(230, 230, 245, 220))
        bmask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(bmask).rounded_rectangle([0, 0, w, h], 92, fill=255)
        body.putalpha(bmask)
        canvas.alpha_composite(body, (130, 118))
        if tilt:
            canvas = canvas.rotate(tilt, resample=Image.BICUBIC, expand=True)
        return self.obj_mob(canvas, f"phone_r2_{top[1]}_{rim[0]}_{tilt}.png", width)

    def phone_black(self, width: float = 3.2, rim: tuple[int, int, int] = (45, 212, 191), tilt: float = 0):
        return self.phone_obj(width=width, top=(10, 14, 34), bottom=(4, 2, 18), rim=rim, dots=False, tilt=tilt)

    def disc_obj(self, rel: str, diam: float = 2.6, rim: str | tuple[int, int, int] = (240, 180, 41),
                 focus: tuple[float, float] = (0.5, 0.5), zoom: float = 1.0, darken: float = 1.0):
        rim_rgb = _rgb(rim)
        key = cache_key("disc2_" + rel.replace("/", "_"), (rim_rgb, focus, zoom, darken)) + ".png"
        s = 800
        img = self.cover(self.open(rel), s, s, focus, zoom)
        img = ImageEnhance.Color(img).enhance(1.16)
        img = ImageEnhance.Contrast(img).enhance(1.08)
        img = ImageEnhance.Brightness(img).enhance(darken)
        canvas = Image.new("RGBA", (s + 220, s + 220), (0, 0, 0, 0))
        glow_im = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(glow_im).ellipse([40, 40, s + 180, s + 180], fill=rim_rgb + (86,))
        canvas.alpha_composite(glow_im.filter(ImageFilter.GaussianBlur(52)), (0, 0))
        mask = Image.new("L", (s, s), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, s, s], fill=255)
        photo = img.convert("RGBA")
        photo.putalpha(mask.filter(ImageFilter.GaussianBlur(2)))
        canvas.alpha_composite(photo, (110, 118))
        d = ImageDraw.Draw(canvas, "RGBA")
        d.ellipse([110, 118, 110 + s, 118 + s], outline=rim_rgb + (245,), width=10)
        d.ellipse([126, 134, 94 + s, 102 + s], outline=(255, 255, 255, 70), width=3)
        sheen = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(sheen).ellipse([110 + s * 0.16, 118 + s * 0.08,
                                       110 + s * 0.62, 118 + s * 0.36],
                                      fill=(255, 255, 255, 36))
        canvas = Image.alpha_composite(canvas, sheen.filter(ImageFilter.GaussianBlur(24)))
        return self.obj_mob(canvas, key, diam)


CH02_PLATES = ChapterPlateEngine("ch02_04", cache_subdir="graded", center_mode=False)
CH05_PLATES = ChapterPlateEngine("ch05_07", cache_subdir="graded", center_mode=False)
CH11_PLATES = ChapterPlateEngine("ch11_14", cache_subdir="plates", center_mode=True)


# ---------------------------------------------------------------------------
# Shared Typography, Diagram & Institutional Visual Helpers
# ---------------------------------------------------------------------------

def shot_big(text: str, size: int = 72, color: str = C.CREAM):
    if text == "؟":
        return VGroup(qmark(size=size, color=color))
    if text.endswith("؟") and len(text) > 1:
        main = ar(text[:-1], size=size, color=color)
        q = ar("؟", size=size, color=color)
        return VGroup(q, main).arrange(RIGHT, buff=0.1, aligned_edge=DOWN)
    return VGroup(_common_big(text, size=size, color=color))


def shot_bignum(text: str, size: int = 180, color: str = GOLD):
    return VGroup(_common_bignum(text, size=size, color=color))


def shot_counter(value: float, size: int = 170, color: str = GOLD,
                 decimals: int = 0, group_with_commas: bool = False):
    return rtl_counter(
        value, size=size, color=color, decimal_places=decimals,
        group_with_commas=group_with_commas, use_font_size=True,
    )


def question_row(text: str, size: int = 64, color: str = C.CREAM, qcolor: str | None = None):
    return rtl_row(shot_big(text, size=size, color=color),
                   qmark(size=int(size * 1.15), color=qcolor or color), buff=0.18)


def iraq_map_mob(height: float = 3.4, fill: str = TEAL, stroke: str = GOLD):
    """Glowing Iraq outline isolated from the licensed NordNordWest SVG map."""
    src = REAL_ROOT / "extra-sources" / "s18-iraq-map-nordnordwest.svg"
    out = CH02_PLATES.cache_dir / "iraq_only.svg"
    if not out.exists():
        svg = src.read_text(encoding="utf-8")
        m = re.search(r'<path[^>]*fill="#FEFEE9"[^>]*d="([^"]+)"', svg, re.S)
        if m is None:
            m = re.search(r'<path[^>]*d="([^"]+)"[^>]*fill="#FEFEE9"', svg, re.S)
        d = m.group(1)
        out.write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1240.172 1263.234">'
            f'<path d="{d}" fill="{TEAL}" fill-opacity="0.85" '
            f'stroke="{GOLD}" stroke-width="7" stroke-linejoin="round"/></svg>',
            encoding="utf-8",
        )
    mob = SVGMobject(str(out))
    mob.scale_to_fit_height(height)
    mob.set_fill(fill, opacity=0.82)
    mob.set_stroke(stroke, width=5, opacity=0.95)
    return mob


def plaque(width: float, height: float, color: str = GOLD, fill: str = C.SURFACE_DEEP, opacity: float = 0.88):
    return RoundedRectangle(
        corner_radius=0.18, width=width, height=height,
        fill_color=fill, fill_opacity=opacity,
        stroke_color=color, stroke_width=4, stroke_opacity=0.85,
    )


def support_icon(name: str, color: str, height: float = 0.85):
    return icon(name, color, height)


def stamp_mob(lines: list[str], color: str = C.DANGER, width: float = 4.6, rot: float = -0.13):
    texts = VGroup(*[
        shot_big(t, size=64, color=color) if not t.replace(".", "").isdigit()
        else shot_bignum(t, size=92, color=color)
        for t in lines
    ]).arrange(DOWN, buff=0.14)
    w = max(width, texts.width + 0.9)
    h = texts.height + 0.75
    outer = RoundedRectangle(corner_radius=0.18, width=w, height=h, fill_opacity=0,
                             stroke_color=color, stroke_width=11, stroke_opacity=0.92)
    inner = RoundedRectangle(corner_radius=0.12, width=w - 0.28, height=h - 0.28,
                             fill_opacity=0, stroke_color=color, stroke_width=4, stroke_opacity=0.75)
    mob = VGroup(outer, inner, texts)
    mob.rotate(rot)
    return mob


def bar_rect(width: float, height: float, color: str, opacity: float = 1.0):
    return Rectangle(width=width, height=height, fill_color=color, fill_opacity=opacity, stroke_width=0)


def path_mob(pts: list[list[float]], color: str = GOLD, width: float = 7, glow_width: float = 24):
    glow_vm = VMobject(color=color, stroke_width=glow_width, stroke_opacity=0.3)
    glow_vm.set_points_as_corners(pts)
    line = VMobject(color=color, stroke_width=width)
    line.set_points_as_corners(pts)
    return VGroup(glow_vm, line)


def paper(width: float = 8.6, height: float = 5.4, tilt: float = 0.0, lines: int = 7, color: str = C.PAPER):
    return paper_sheet(width=width, height=height, tilt=tilt, lines=lines, color=color)


def container(width: float = 2.2, height: float = 0.95, color: str = SKY,
              label: str | None = None, label_color: str = C.CREAM):
    """Shipping container block with ribbed vertical seams and optional Arabic label."""
    box = RoundedRectangle(corner_radius=0.05, width=width, height=height,
                           fill_color=color, fill_opacity=0.96,
                           stroke_color=C.SHADOW, stroke_width=3)
    ribs = VGroup()
    n = max(4, int(width / 0.34))
    for i in range(n):
        x = -width / 2 + (i + 0.5) * width / n
        ribs.add(Line([x, -height / 2 + 0.07, 0], [x, height / 2 - 0.07, 0],
                      color=C.SHADOW, stroke_width=2, stroke_opacity=0.28))
    mob = VGroup(box, ribs)
    if label:
        lab = _common_big(label, size=40, color=label_color)
        fit(lab, width - 0.35)
        lab.move_to([0, 0, 0])
        mob.add(lab)
    return mob


def seat(width: float = 0.52, color: str = TEAL, empty: bool = False):
    if empty:
        back = RoundedRectangle(corner_radius=0.09, width=width, height=width * 0.95,
                                fill_opacity=0, stroke_color=color, stroke_width=3)
        cush = RoundedRectangle(corner_radius=0.07, width=width * 1.06, height=width * 0.34,
                                fill_opacity=0, stroke_color=color, stroke_width=3)
    else:
        back = RoundedRectangle(corner_radius=0.09, width=width, height=width * 0.95,
                                fill_color=color, fill_opacity=0.95, stroke_width=0)
        cush = RoundedRectangle(corner_radius=0.07, width=width * 1.06, height=width * 0.34,
                                fill_color=color, fill_opacity=0.72, stroke_width=0)
    cush.next_to(back, DOWN, buff=0.05)
    return VGroup(back, cush)


def chair(width: float = 0.8, color: str = TEAL, plate_text: str | None = None, squash: float = 1.0):
    h = width * 1.45 * squash
    back = RoundedRectangle(corner_radius=0.07, width=width, height=h * 0.58,
                            fill_color=color, fill_opacity=0.97, stroke_width=0)
    back.move_to([0, h * 0.21, 0])
    slats = VGroup(*[
        Line([x, 0.0, 0], [x, h * 0.42, 0], color=C.SHADOW, stroke_width=3, stroke_opacity=0.35)
        for x in (-width * 0.28, 0, width * 0.28)
    ])
    cush = RoundedRectangle(corner_radius=0.06, width=width * 1.12, height=h * 0.20,
                            fill_color=color, fill_opacity=0.78, stroke_width=0)
    cush.move_to([0, -h * 0.16, 0])
    legs = VGroup(
        Line([-width * 0.42, -h * 0.26, 0], [-width * 0.46, -h * 0.5, 0], color=C.SHADOW, stroke_width=5),
        Line([width * 0.42, -h * 0.26, 0], [width * 0.46, -h * 0.5, 0], color=C.SHADOW, stroke_width=5),
    )
    mob = VGroup(legs, back, slats, cush)
    if plate_text:
        plate_mob = RoundedRectangle(corner_radius=0.05, width=width * 0.86, height=h * 0.24,
                                     fill_color=C.CREAM, fill_opacity=1, stroke_color=C.SHADOW, stroke_width=2)
        plate_mob.move_to([0, h * 0.24, 0])
        lab = _common_big(plate_text, size=38, color=C.SURFACE, shadow=False)
        fit(lab, width * 0.72).move_to(plate_mob.get_center())
        mob.add(plate_mob, lab)
    return mob


def dark_band(width: float, height: float, opacity: float = 0.80):
    return RoundedRectangle(corner_radius=0.12, width=width, height=height,
                            fill_color=C.BG, fill_opacity=opacity, stroke_width=0)


def head_q(text: str, size: int = 68):
    if not text.endswith("؟"):
        return headline(text, size=size)
    main = headline(text[:-1], size=size)
    q = ar("؟", size=size, color=C.TEXT)
    return VGroup(q, main).arrange(RIGHT, buff=0.12, aligned_edge=DOWN)


def count_motion(mob, value: float, run_time: float = 1.2):
    def go(scene):
        if mob.get_value() != value:
            scene.play(ChangeDecimalToValue(mob, value), run_time=run_time)
    return go


def ch08_plate(name: str, darken: float = 0.5, tint: float = 0.45):
    canonical = name if any(name.startswith(p) for p in ("ch02_04/", "ch05_07/", "ch08_10/", "ch11_14/", "extra-sources/")) else f"ch08_10/{name}"
    return bg(canonical, darken=darken, tint=tint,
              scrims=(("top", 0.92, 0.42), ("bottom", 0.92, 0.52)))


def link(a, b, color: str = GOLD, opacity: float = 0.55, width: float = 5):
    return Line(a, b, color=color, stroke_width=width, stroke_opacity=opacity)


def pulse(*nodes):
    def go(scene):
        for n in nodes:
            scene.play(n[0].animate.scale(1.3), run_time=0.28)
            scene.play(n[0].animate.scale(1 / 1.3), run_time=0.28)
    return go


def trim_link(a, b, ra: float = 0.0, rb: float = 0.0, color: str = GOLD, opacity: float = 0.65, width: float = 5):
    va, vb = np.array(a, dtype=float), np.array(b, dtype=float)
    u = (vb - va) / np.linalg.norm(vb - va)
    return Line(va + u * ra, vb - u * rb, color=color, stroke_width=width, stroke_opacity=opacity)


def disc_node(label: str, color: str, pos, icon_name: str, size: int = 40,
              r: float = 0.92, icon_h: float = 1.05, icon_color: str | None = None):
    disc = Circle(radius=r, fill_color=C.BG, fill_opacity=0.78, stroke_color=color, stroke_width=5).move_to(pos)
    ic = icon(icon_name, icon_color or GOLD, icon_h).move_to(pos)
    lab = shot_big(label, size=size, color=C.CREAM)
    lab.move_to([pos[0], pos[1] - r - 0.45, 0])
    return Group(Group(disc, ic), lab)


def disc_node2(line1: str, line2: str, color: str, pos, icon_name: str,
               size: int = 42, r: float = 0.95, icon_h: float = 1.1):
    disc = Circle(radius=r, fill_color=C.BG, fill_opacity=0.78, stroke_color=color, stroke_width=5).move_to(pos)
    ic = icon(icon_name, color, icon_h).move_to(pos)
    lab = VGroup(shot_big(line1, size=size, color=C.CREAM), shot_big(line2, size=size, color=C.CREAM))
    lab.arrange(DOWN, buff=0.14)
    lab.move_to([pos[0], pos[1] - r - 0.72, 0])
    return Group(Group(disc, ic), lab)


def doc_obj(width: float = 6.4, height: float = 4.4):
    paper_rect = RoundedRectangle(width=width, height=height, corner_radius=0.14,
                                  fill_color=C.PAPER, fill_opacity=1, stroke_color=C.SAND, stroke_width=4)
    inner = Rectangle(width=width - 0.36, height=height - 0.36, stroke_color=C.SAND, stroke_width=2, fill_opacity=0)
    rule = Line([-width / 2 + 0.55, height / 2 - 0.62, 0], [width / 2 - 0.55, height / 2 - 0.62, 0],
                color=C.DANGER_DEEP, stroke_width=5)
    lines = VGroup(*[
        Line([-width / 2 + 1.55, -height / 2 + dy, 0],
             [width / 2 - 0.55 - (0.7 if i == 2 else 0), -height / 2 + dy, 0],
             color=C.BRONZE, stroke_width=4, stroke_opacity=0.65)
        for i, dy in enumerate((1.05, 0.72, 0.39))
    ])
    seal = VGroup(
        Circle(radius=0.34, stroke_color=C.DANGER_DEEP, stroke_width=7, fill_opacity=0)
        .move_to([-width / 2 + 0.85, -height / 2 + 0.72, 0]),
        Circle(radius=0.24, stroke_color=C.DANGER_DEEP, stroke_width=3, fill_opacity=0)
        .move_to([-width / 2 + 0.85, -height / 2 + 0.72, 0]),
    )
    shadow = RoundedRectangle(width=width, height=height, corner_radius=0.14,
                              fill_color=C.SHADOW, fill_opacity=0.45, stroke_width=0).shift([0.12, -0.14, 0])
    return VGroup(shadow, paper_rect, inner, rule, lines, seal), 0.45


def decree_chip(size: int = 46, num_size: int = 80):
    return rtl_row(shot_big("قرار", size=size, color=C.CREAM),
                   shot_bignum("590", size=num_size, color=GOLD), buff=0.26)


def subscribe_pill(text: str = "اشتركوا", width: float = 4.4):
    pill_bg = RoundedRectangle(corner_radius=0.42, width=width, height=1.05,
                               fill_color=C.DANGER, fill_opacity=1, stroke_color=C.CREAM, stroke_width=3)
    bell = icon("bell-fill", C.TEXT, 0.62)
    word = shot_big(text, size=58, color=C.TEXT)
    inner = rtl_row(bell, word, buff=0.32)
    fit(inner, width - 0.8).move_to(pill_bg.get_center())
    return VGroup(pill_bg, inner)


def gauge(value: float, color: str = GOLD, center: tuple[float, float] = (0, 0), r: float = 2.3,
          label: str | None = None, value_text: str | None = None, value_size: int = 104,
          ghost: list | None = None, scale_labels: bool = True, needle_len: float | None = None):
    cx, cy = center

    def ang(v):
        return math.radians(-30 + 240 * v / 100.0)

    def pt(v, rad):
        a = ang(v)
        return [cx + rad * math.cos(a), cy + rad * math.sin(a), 0]

    parts = []
    track = Arc(radius=r, start_angle=ang(0), angle=math.radians(240),
                color=C.SLATE, stroke_width=30, stroke_opacity=0.8)
    track.move_arc_center_to([cx, cy, 0])
    lit = Arc(radius=r, start_angle=ang(0), angle=math.radians(240 * value / 100.0), color=color, stroke_width=34)
    lit.move_arc_center_to([cx, cy, 0])
    lit0 = Arc(radius=r, start_angle=ang(0), angle=math.radians(0.01), color=color, stroke_width=34)
    lit0.move_arc_center_to([cx, cy, 0])
    parts.append(track)
    for v in range(0, 101, 10):
        major = v % 50 == 0
        parts.append(Line(pt(v, r - (0.32 if major else 0.2)), pt(v, r + 0.09),
                          color=C.CREAM if major else C.SLATE_LIGHT,
                          stroke_width=6 if major else 3.5,
                          stroke_opacity=0.95 if major else 0.55))
    if scale_labels:
        zero = shot_bignum("0", size=38, color=C.CREAM)
        zero.move_to(pt(0, r + 0.56))
        hundred = shot_bignum("100", size=38, color=C.CREAM)
        hundred.move_to(pt(100, r + 0.6))
        parts += [zero, hundred]
    for _name, gv, gcol in (ghost or []):
        parts.append(Dot(pt(gv, r), radius=0.13, color=gcol))
        parts.append(Circle(radius=0.2, stroke_color=gcol, stroke_width=4).move_to(pt(gv, r)))
    hub = Circle(radius=0.3, fill_color=C.SURFACE_DEEP, fill_opacity=1,
                 stroke_color=color, stroke_width=6).move_to([cx, cy, 0])

    def needle_at(v):
        nl = needle_len if needle_len is not None else r - 0.62
        return Line([cx, cy, 0], pt(v, nl), color=color, stroke_width=14)

    needle = Group(needle_at(0), lit0)
    needle_final = Group(needle_at(value), lit)
    parts.append(hub)
    if value_text:
        vn = shot_bignum(value_text, size=value_size, color=color)
        vn.move_to([cx, cy - r * 0.57, 0])
        parts.append(vn)
    return Group(*parts), needle, needle_final


def node_label(text: str, color: str, size: int = 46, icon_name: str | None = None, fit_w: float = 4.0):
    lab = shot_big(text, size=size, color=C.CREAM)
    fit(lab, fit_w)
    if icon_name:
        return VGroup(icon(icon_name, color, 1.05), lab).arrange(DOWN, buff=0.26)
    return lab


# ---------------------------------------------------------------------------
# Unified Scene Choreographers (Zero Static Hold > 1.0s)
# ---------------------------------------------------------------------------

def kinetic_hold(scene, plate_mob, duration: float = 0.85):
    """Replace long static waits (> 1.0s) with gentle Ken Burns drift and micro-beats."""
    rem = max(0.0, float(duration))
    if rem <= 0.0:
        return
    if rem <= 1.0:
        scene.play(plate_mob.animate.scale(1.012), run_time=rem)
        return
    # Split into smooth kinetic drift segments so no single static wait exceeds 1.0s
    drift_rt = min(1.2, rem * 0.65)
    scene.play(plate_mob.animate.scale(1.018), run_time=drift_rt)
    tail = rem - drift_rt
    if tail > 0.05:
        scene.play(plate_mob.animate.shift(LEFT * 0.03), run_time=min(tail, 1.0))


def show_shot(scene, shot_id: str, plate_mob, head, steps: list):
    """Word-cued choreography for Chapters 2-4 (replaces shots02_promises.show)."""
    scene.camera.background_color = C.BG
    logo = header()
    if head is not None:
        if head.width > HEADLINE_MAX_WIDTH:
            head.scale(HEADLINE_MAX_WIDTH / head.width)
        head.to_edge(UP, buff=0.42)
        head.set_x(0.55)
    mobs = [m for _, m, _ in steps if m is not None]
    if not getattr(scene, "animate_mode", False):
        scene.add(plate_mob, *mobs, *([head] if head is not None else []), logo)
        return
    ensure_logo(scene)
    cue_times = getattr(scene, "cue_times", None) or {}

    def wait_cue(cue):
        t = cue_times.get((shot_id, cue), cue_times.get(f"{shot_id}:{cue}"))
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
            def _leaves(m):
                if not m.submobjects:
                    return [m]
                out = []
                for s in m.submobjects:
                    out += _leaves(s)
                return out
            leaves = _leaves(mob)

            def _anim(m):
                if isinstance(m, VMobject) and m.get_fill_opacity() == 0:
                    return Create(m)
                return pop_in(m)

            scene.play(*[_anim(m) for m in leaves], run_time=1.1)
            for m in leaves:
                scene.remove(m)
            scene.add(mob)
        elif kind == "growx":
            right_x, cy = mob.get_right()[0], mob.get_center()[1]
            state = {"f": 1.0}

            class _GrowX(Animation):
                def interpolate_mobject(self, alpha):
                    f = 0.02 + 0.98 * alpha
                    mob.stretch(f / state["f"], 0)
                    state["f"] = f
                    mob.shift([right_x - mob.get_right()[0], cy - mob.get_center()[1], 0])

            scene.add(mob)
            scene.play(pop_in(mob), _GrowX(mob), run_time=0.9)
        elif kind == "growy":
            bot_y, cx = mob.get_bottom()[1], mob.get_center()[0]
            state = {"f": 1.0}

            class _GrowY(Animation):
                def interpolate_mobject(self, alpha):
                    f = 0.02 + 0.98 * alpha
                    mob.stretch(f / state["f"], 1)
                    state["f"] = f
                    mob.shift([cx - mob.get_center()[0], bot_y - mob.get_bottom()[1], 0])

            scene.add(mob)
            scene.play(pop_in(mob), _GrowY(mob), run_time=1.0)
        elif kind == "count":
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
                right_x, cy = cnt.get_right()[0], cnt.get_center()[1]
                final = cnt._final
                cnt.set_value(0)
                cnt.shift([right_x - cnt.get_right()[0], cy - cnt.get_center()[1], 0])
                scene.add(mob)

                class _CountRTL(Animation):
                    def interpolate_mobject(self, alpha):
                        cnt.set_value(final * alpha)
                        cnt.shift([right_x - cnt.get_right()[0], cy - cnt.get_center()[1], 0])

                scene.play(_CountRTL(cnt), run_time=1.1)
                cnt.set_value(final)
                cnt.shift([right_x - cnt.get_right()[0], cy - cnt.get_center()[1], 0])
        elif kind == "pop":
            scene.play(pop_in(mob, scale=0.55), run_time=0.5)
        elif kind == "stamp":
            scene.play(pop_in(mob, scale=2.6), run_time=0.34)
            scene.play(mob.animate.scale(1.04), run_time=0.12)
            scene.play(mob.animate.scale(1 / 1.04), run_time=0.12)
        elif kind == "tug":
            scene.play(pop_in(mob, scale=0.8), run_time=0.45)
            x = mob.get_x()
            scene.play(mob.animate.shift(LEFT * 0.34), run_time=0.3)
            scene.play(mob.animate.shift(RIGHT * 0.62), run_time=0.36)
            scene.play(mob.animate.set_x(x), run_time=0.3)
        elif kind == "orbit":
            angle, point = mob._orbit
            start = mob.copy().rotate(-angle, about_point=point)
            scene.add(start)
            scene.play(Rotate(start, angle=angle, about_point=point), run_time=1.2)
            scene.remove(start)
            scene.add(mob)
        elif kind == "from":
            fc = mob.get_center().copy()
            shift0 = np.array(getattr(mob, "_from_shift", [0, 0, 0]), dtype=float)
            scale0 = getattr(mob, "_from_scale", 1.0) or 1.0
            rot0 = getattr(mob, "_from_rot", 0.0) or 0.0
            state = {"s": 1.0, "r": 0.0}

            class _From(Animation):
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
            fc = mob.get_center().copy()
            state = {"s": 1.0}

            class _Zoom(Animation):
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
            scene.play(pop_in(mob), run_time=0.55)
        else:
            scene.play(pop_in(mob, shift=UP * 0.3), run_time=0.6)
    plate_mob.clear_updaters()
    store_shot(scene, Group(plate_mob, *([head] if head is not None else []), *mobs))


def cine_cued(scene, plate_mob, items: list):
    """Word-cued choreography for Chapters 5-7 (replaces shots05_budget.cine)."""
    scene.camera.background_color = C.BG
    logo = header()
    mobs = [it[0] for it in items]
    if not getattr(scene, "animate_mode", False):
        scene.add(plate_mob, *mobs, logo)
        return
    ensure_logo(scene)
    plate_mob.scale(1.06)
    first_cue = items[0][2] if items else None
    cue_times = getattr(scene, "cue_times", None)
    if first_cue and cue_times and first_cue in cue_times:
        wait = cue_times[first_cue] - 0.6 - scene.time
        if wait > 0 and getattr(scene, "_prev_shot_group", None) is not None:
            scene.wait(wait)
    elif first_cue and hasattr(scene, "at"):
        scene.at(first_cue)
    crossfade_plate(scene, plate_mob, run_time=0.6)
    groups: list = []
    for mob, kind, cue in items:
        if groups and cue is not None and groups[-1][0] == cue:
            groups[-1][1].append((mob, kind))
        else:
            groups.append((cue, [(mob, kind)]))
    for idx, (cue, group) in enumerate(groups):
        if cue and idx > 0 and hasattr(scene, "at"):
            scene.at(cue)
        cap = 1.9 if any(callable(k) for _m, k in group) else 1.1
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
                    start.shift(UP * 1.5)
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
        for mob, _kind in group:
            scene.remove(mob)
            scene.add(mob)
    kinetic_hold(scene, plate_mob, 0.9)
    store_shot(scene, Group(plate_mob, *mobs))


def cine_graph(scene, plate_mob, head, chunks: list, motion=None):
    """Diagram/network choreography for Chapters 8-10 (replaces shots08_structure.cine)."""
    scene.camera.background_color = C.BG
    logo = header()
    if head is None:
        head = Dot(radius=0.01).set_opacity(0)
    if head.width > HEADLINE_MAX_WIDTH:
        head.scale(HEADLINE_MAX_WIDTH / head.width)
    head.to_edge(UP, buff=0.42)
    head.set_x(0.55)
    if not getattr(scene, "animate_mode", False):
        scene.add(plate_mob, *chunks, head, logo)
        return
    prime_counters(chunks)
    transition_plate(scene, plate_mob, run_time=0.55)
    if head.width > 0.1:
        reveal_text(scene, head, run_time=0.9)
    for chunk in chunks:
        scene.play(pop_in(chunk, shift=UP * 0.22), run_time=0.55)
        for m in chunk.get_family():
            if isinstance(m, DecimalNumber) and hasattr(m, "_final_value") and m.get_value() != m._final_value:
                scene.play(ChangeDecimalToValue(m, m._final_value), run_time=1.15)
    if motion is not None:
        motion(scene)
    scene.play(plate_mob.animate.scale(1.05), run_time=1.4)
    store_shot(scene, Group(plate_mob, head, *chunks))


def cine_linear(scene, plate_mob, head, steps: list, hold: float = 0.85,
                head_x: float = 0.45, head_max_width: float = HEADLINE_MAX_WIDTH):
    """Linear kinetic choreography for Chapters 11-14 (replaces shots11_data.cine; zero static wait > 1.0s)."""
    scene.camera.background_color = C.BG
    logo = header()
    logo.set_z_index(60)
    if head is None:
        head = Dot(radius=0.01).set_opacity(0)
    else:
        fit(head, head_max_width)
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
    transition_plate(scene, plate_mob, run_time=0.55)
    if head.width > 0.1:
        scene.play(plate_mob.animate.scale(1 / 1.07), run_time=0.5)
        reveal_text(scene, head, run_time=1.1)
    on_screen = [plate_mob, head]
    for step in steps:
        mob, kind = step[0], step[1]
        mob.set_z_index(10)
        if kind == "rise":
            scene.play(pop_in(mob, shift=UP * 0.28), run_time=0.6)
        elif kind == "fade":
            scene.play(pop_in(mob), run_time=0.6)
        elif kind == "write":
            reveal_text(scene, mob, run_time=0.8)
        elif kind == "create":
            scene.play(Create(mob), run_time=0.9)
        elif kind == "grow":
            scene.play(pop_in(mob, scale=0.82), run_time=0.65)
        elif kind == "pop":
            scene.play(pop_in(mob, scale=1.18), run_time=0.45)
        elif kind == "dim":
            continue
        elif kind == "sweep":
            scene.add(mob)
            scene.play(Transform(mob, step[2]), run_time=1.15)
        elif kind == "count":
            scene.add(mob)
            scene.play(ChangeDecimalToValue(mob, mob._final_value), run_time=1.15)
        else:
            scene.play(pop_in(mob), run_time=0.6)
        on_screen.append(mob)
    kinetic_hold(scene, plate_mob, hold)
    store_shot(scene, Group(*on_screen))


__all__ = [
    "REAL_ROOT", "W", "H", "VER",
    "ChapterPlateEngine", "CH02_PLATES", "CH05_PLATES", "CH11_PLATES",
    "shot_big", "shot_bignum", "shot_counter", "question_row",
    "iraq_map_mob", "plaque", "support_icon", "stamp_mob", "bar_rect", "path_mob",
    "paper", "container", "seat", "chair", "dark_band",
    "head_q", "count_motion", "ch08_plate", "link", "pulse", "trim_link",
    "disc_node", "disc_node2", "doc_obj", "decree_chip",
    "subscribe_pill", "gauge", "node_label",
    "kinetic_hold", "show_shot", "cine_cued", "cine_graph", "cine_linear",
]
