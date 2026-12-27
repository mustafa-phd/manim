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

import math
import os
import re
import tempfile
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
    Indicate,
    LaggedStartMap,
    Line,
    Rectangle,
    Rotate,
    RoundedRectangle,
    Transform,
    VGroup,
    VMobject,
)
from manim.animation.numbers import ChangeDecimalToValue
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

from components.arabic import ar, load_kufi_pil_font, pop_in, write_rtl
from components.badges import (
    GOLD,
    SKY,
    TEAL,
    big as _common_big,
    bignum as _common_bignum,
    deep_icon,
    headline,
    icon,
    label_plate,
    pill,
    qmark,
)
from components.cards import paper_sheet
from components.charts import prime_counters, rtl_counter
from components.layout import (
    HEADLINE_MAX_WIDTH,
    REPO_ROOT,
    SAFE_X,
    SAFE_Y,
    clamp_safe,
    crossfade_plate,
    ensure_logo,
    fit,
    header,
    reveal_text,
    rtl_row,
    store_shot,
    transition_plate,
)
from components.icons import load_icon, load_sanitized_svg_mobject, sanitize_svg_markup
from components.plates import (
    DEFAULT_H,
    DEFAULT_W,
    INDIGO_RGB,
    ChapterPlateEngine as _BaseChapterPlateEngine,
    _is_valid_cached_file,
    atomic_save_image,
    cache_key,
    composite_radial_glow,
    fast_gaussian_blur,
    make_photo_card,
)
from components.realmedia import bg, render_glow_plate, render_phone_plate
from components.tokens import C, EASE, ensure_contrast, hex_to_rgb

REAL_ROOT = REPO_ROOT / "assets" / "real"
W, H = DEFAULT_W, DEFAULT_H
VER = "mustafa-dec26-4k"

# SMPTE 10% title-safe margins on 16:9 Manim frame (14.2222 x 8.0)
SMPTE_TOP_BUFF = round(4.0 - SAFE_Y, 2)        # 0.80 (10% of 8.0 frame height)
SMPTE_SIDE_BUFF = round((16.0 * 8.0 / 9.0) / 2.0 - SAFE_X, 2)  # 1.42 (10% of 14.22 width)
SMPTE_SAFE_WIDTH = round(SAFE_X * 2.0, 2)      # 11.38 (80% SMPTE safe width)
SMPTE_SAFE_HEIGHT = round(SAFE_Y * 2.0, 2)     # 6.40 (80% SMPTE safe height)
CAPTION_SAFE_BOTTOM_BUFF = 1.25                # Clears YouTube's bottom 15% caption zone (y >= -2.8)


def place_headline(head, *, x: float = 0.55, max_width: float = HEADLINE_MAX_WIDTH,
                   top_buff: float = SMPTE_TOP_BUFF):
    """Fit and position a shot headline strictly inside SMPTE 10% top/side title-safe bounds
    while preserving the >= 38pt mobile Arabic typography floor."""
    if head is None:
        return None
    cap_w = min(float(max_width), float(HEADLINE_MAX_WIDTH), float(SMPTE_SAFE_WIDTH))
    if head.width > 0.1:
        fit(head, cap_w)
    head.to_edge(UP, buff=max(SMPTE_TOP_BUFF, float(top_buff)))
    head.set_x(x)
    clamp_safe(head)
    return head


def clamp_container(mob, *, max_width: float = SMPTE_SAFE_WIDTH,
                    max_height: float = SMPTE_SAFE_HEIGHT,
                    safe_x: float = SAFE_X, safe_y: float = SAFE_Y):
    """Constrain a container/group to <= 11.38 SMPTE safe width (and <= 6.40 height)
    while respecting the >= 38pt mobile typography floor, then clamp inside safe bounds."""
    if mob is None:
        return None
    cap_w = min(float(max_width), float(SMPTE_SAFE_WIDTH))
    if mob.width > cap_w and mob.width > 0:
        fit(mob, cap_w)
        # If mob has no text descendants or still slightly exceeds cap_w for pure geometry, scale cleanly
        if mob.width > cap_w and not getattr(mob, "_fit_clamped", False):
            mob.scale_to_fit_width(cap_w)
    if max_height is not None and mob.height > max_height and mob.height > 0:
        # Scale proportionally only if it won't violate text floor (checked via fit equivalent)
        desired_h = float(max_height) / float(mob.height)
        fit(mob, mob.width * desired_h)
    clamp_safe(mob, safe_x=safe_x, safe_y=safe_y)
    return mob


def _rgb(color: str | tuple[int, int, int]) -> tuple[int, int, int]:
    return hex_to_rgb(color) if isinstance(color, str) else color


class ChapterPlateEngine(_BaseChapterPlateEngine):
    """Parameterized 4K (3840x2160) plate & photo-card builder for a chapter family.

    Subclasses `components.plates.ChapterPlateEngine` (cache-before-build, vectorized
    bleed/split, 1/4-res `glow_at`, cache-aware `obj_mob`, SHA-256 source fingerprints)
    and adds chapter-specific studio helpers (`plate2`, `ext_plate`, `glow_mob`,
    `photo_card_framed`, `phone_obj`, `photo_obj`, `disc_obj`).
    """

    def _prep_image(self, name: str, darken: float = 0.55, tint: float = 0.34,
                    focus: tuple[float, float] = (0.5, 0.5), zoom: float = 1.0,
                    sat: float = 1.14, blur: float = 0,
                    crop: tuple[float, float, float, float] | None = None,
                    con: float = 1.09, sharpen: bool = False,
                    target_size: tuple[int, int] | str | None = None) -> Image.Image:
        w, h = self.plate_size(target_size)
        img = self.open(name)
        if crop:
            img = img.crop((int(img.width * crop[0]), int(img.height * crop[1]),
                            int(img.width * crop[2]), int(img.height * crop[3])))
        img = self.cover(img, w, h, focus, zoom)
        if blur:
            img = fast_gaussian_blur(img, blur)
        return self.grade(img, darken=darken, tint=tint, sat=sat, con=con, sharpen=sharpen)

    def base(self, name: str, darken: float, tint: float,
             focus: tuple[float, float] = (0.5, 0.5), zoom: float = 1.0,
             sat: float = 1.12, blur: float = 0, crop: tuple[float, float, float, float] | None = None,
             target_size: tuple[int, int] | str | None = None) -> Image.Image:
        return self._prep_image(name, darken=darken, tint=tint, focus=focus, zoom=zoom,
                                sat=sat, blur=blur, crop=crop, target_size=target_size)

    def ext_plate(self, rel: str, darken: float = 0.66, tint: float = 0.28,
                  focus: tuple[float, float] = (0.5, 0.5), sat: float = 1.16,
                  scrims: tuple[tuple[str, float, float], ...] = (("bottom", 0.82, 0.46), ("top", 0.58, 0.34)),
                  zoom: float = 1.0, blur: float = 0, crop: tuple[float, float, float, float] | None = None,
                  con: float = 1.10, target_size: tuple[int, int] | str | None = None):
        src_path = self.resolve_source_path(rel)
        w, h = self.plate_size(target_size)
        key = self.key(
            "xp_" + rel.replace("/", "_"),
            (darken, tint, focus, sat, scrims, zoom, blur, crop, con),
            source_path=src_path,
            size=(w, h),
        )
        if _is_valid_cached_file(self.cache_dir / key):
            return self.mob(None, key)
        img = self._prep_image(rel, darken=darken, tint=tint, focus=focus, zoom=zoom,
                               sat=sat, blur=blur, crop=crop, con=con, target_size=(w, h))
        return self.mob(self.finish(img, scrims), key)

    def plate2(self, name: str, focus: tuple[float, float] = (0.5, 0.5), darken: float = 0.82,
               tint: float = 0.16, scrims: tuple[tuple[str, float, float], ...] = (("bottom", 0.62, 0.4),),
               flip: bool = False, sat: float = 1.18, warm: float = 0.0, glow: tuple | None = None,
               blur: float = 0, w: int | None = None, h: int | None = None,
               crop: tuple[float, float, float, float] | None = None,
               target_size: tuple[int, int] | str | None = None):
        src_path = self.resolve_source_path(name)
        if w is None or h is None:
            pw, ph = self.plate_size(target_size)
            w = pw if w is None else int(w)
            h = ph if h is None else int(h)
        key = self.key(
            f"fixb_{Path(name).stem}",
            (VER, name, crop, focus, darken, tint, scrims, flip, sat, warm, glow, blur, w, h),
            source_path=src_path,
            size=(w, h),
        )
        if _is_valid_cached_file(self.cache_dir / key):
            return self.mob(None, key)
        src = self.open(name)
        if crop:
            src = src.crop((round(src.width * crop[0]), round(src.height * crop[1]),
                            round(src.width * crop[2]), round(src.height * crop[3])))
        img = self.cover(src, w, h, focus)
        if blur:
            img = fast_gaussian_blur(img, blur)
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
            rx, ry = int(w * 0.45), int(h * 0.50)
            img = composite_radial_glow(
                img,
                (w * gx - rx, h * gy - ry, w * gx + rx, h * gy + ry),
                col,
                alpha=alpha,
                blur_radius=int(210 * w / 2560),
            )
        img = self.vignette(img, strength=0.34, blur_div=9)
        for side, a, f in scrims:
            img = self.scrim(img, side, a, f)
        return self.mob(img, key)

    def glow_mob(self, color: tuple[int, int, int] = (240, 180, 41), width: float = 5.0,
                 alpha: int = 120, z_index: int | None = None):
        mob = ImageMobject(str(render_glow_plate(color=color, alpha=alpha)))
        mob.scale_to_fit_width(width)
        mob._is_ambient_glow = True
        if z_index is not None:
            mob.set_z_index(z_index)
        return mob

    def glow_ellipse(self, width: float, height: float,
                     color: tuple[int, int, int] = (240, 180, 41), alpha: int = 110):
        mob = self.glow_mob(color, width, alpha)
        mob.stretch_to_fit_height(height)
        return mob

    def photo_card_framed(self, name: str, width: float, height: float,
                          focal: tuple[float, float] = (0.5, 0.5), darken: float = 0.92,
                          tint: float = 0.12, border: str = C.CREAM, sat: float = 1.18):
        src_path = self.resolve_source_path(name)
        key = cache_key(
            f"card_{Path(name).stem}",
            (name, width, height, focal, darken, tint, border, sat),
            source_path=src_path,
        )
        out = self.cache_dir / f"{key}.jpg"
        return make_photo_card(
            None if _is_valid_cached_file(out) else self.open(name),
            out, width, height, focus=focal,
            darken=darken, tint=tint, sat=sat, con=1.08, border=border,
            border_width=3, rounded=False, shadow_color=C.SHADOW,
            shadow_opacity=0.55, shadow_offset=(0.09, -0.09),
            px_scale=220, sharpen=False, center_mode=True,
        )

    def fg(self, name: str, width: float, height: float, focus: tuple[float, float] = (0.5, 0.45),
           feather: float = 0.10, darken: float = 1.0, tint: float = 0.05, flip: bool = False,
           tilt: float = 0, sat: float = 1.12, shadow: bool = True, blur: float = 0):
        px_w, px_h = 1500, max(220, round(1500 * height / width))
        pad = 130
        src_path = self.resolve_source_path(name)
        key = cache_key(
            "fg",
            (VER, name, width, height, focus, feather, darken, tint, flip, tilt, sat, shadow, blur),
            source_path=src_path,
        ) + ".png"
        out = self.cache_dir / key
        if not _is_valid_cached_file(out):
            img = self.cover(self.open(name), px_w, px_h, focus)
            if flip:
                img = img.transpose(Image.FLIP_LEFT_RIGHT)
            img = self.grade(img, darken, tint, sat=sat, con=1.07, sharpen=True)
            if blur:
                img = img.filter(ImageFilter.GaussianBlur(blur))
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
                canvas = canvas.rotate(tilt, resample=Image.Resampling.BICUBIC, expand=True)
            atomic_save_image(canvas, out)
        mob = ImageMobject(str(out))
        mob.scale_to_fit_width(width * (px_w + pad * 2) / px_w)
        return mob

    def photo_obj(self, rel: str, width: float = 4.0, ratio: float = 1.25, radius: int = 44,
                  rim: str | tuple[int, int, int] = (240, 180, 41), tilt: float = 0,
                  focus: tuple[float, float] = (0.5, 0.5), zoom: float = 1.0,
                  darken: float = 0.96, sat: float = 1.14, bottom_shade: float = 0.55):
        rim_rgb = _rgb(rim)
        src_path = self.resolve_source_path(rel)
        key = cache_key(
            "po_" + rel.replace("/", "_"),
            (rel, ratio, radius, rim_rgb, tilt, focus, zoom, darken, sat, bottom_shade),
            source_path=src_path,
        ) + ".png"
        out = self.cache_dir / key
        if _is_valid_cached_file(out):
            return self.obj_mob(None, key, width)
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
            canvas = canvas.rotate(tilt, resample=Image.Resampling.BICUBIC, expand=True)
        return self.obj_mob(canvas, key, width)

    def phone_obj(self, width: float = 3.4, top: tuple[int, int, int] = (20, 90, 92),
                  bottom: tuple[int, int, int] = (16, 10, 62), rim: tuple[int, int, int] = (45, 212, 191),
                  dots: bool = True, tilt: float = 0,
                  screen_title: str | None = "الخدمات الرقمية",
                  screen_subtitle: str | None = "بوابة العراق",
                  photo_path: str | Path | None = None):
        """Realistic 3D hardware smartphone with brushed metallic bezel, extruded chassis
        edge, hardware side buttons, Dynamic Island camera with sapphire optical glint,
        diagonal anti-reflective glass sheen, and crisp Noto Kufi Arabic screen."""
        if photo_path is not None:
            out = render_phone_plate(
                tilt=tilt, top=top, bottom=bottom, rim=rim,
                dots=dots, show_cta=False, photo_path=photo_path,
            )
            mob = ImageMobject(str(out))
            mob.scale_to_fit_width(width)
            return mob

        # Check disk cache BEFORE constructing the 640x1300 RGBA phone canvas
        cache_name = cache_key(
            "phone_3d_v3",
            (top, bottom, rim, dots, tilt, screen_title, screen_subtitle),
        ) + ".png"
        if _is_valid_cached_file(self.cache_dir / cache_name):
            return self.obj_mob(None, cache_name, width)

        w, h = 640, 1300
        pad_x, pad_y = 140, 130
        canvas = Image.new("RGBA", (w + pad_x * 2, h + pad_y * 2), (0, 0, 0, 0))

        # 1. Soft 3D contact shadow + ambient rim glow
        shadow = Image.new("RGBA", (w, h), (0, 0, 0, 225))
        sm = Image.new("L", (w, h), 0)
        ImageDraw.Draw(sm).rounded_rectangle([0, 0, w, h], 96, fill=255)
        shadow.putalpha(sm.filter(ImageFilter.GaussianBlur(44)))
        canvas.alpha_composite(shadow, (pad_x + 14, pad_y + 38))

        glow_im = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        ImageDraw.Draw(glow_im).rounded_rectangle(
            [pad_x - 32, pad_y - 32, pad_x + w + 32, pad_y + h + 32],
            124,
            fill=rim + (82,),
        )
        canvas.alpha_composite(glow_im.filter(ImageFilter.GaussianBlur(50)), (0, 0))

        # 2. 3D extruded metallic chassis side-edge + physical hardware buttons
        cd = ImageDraw.Draw(canvas, "RGBA")
        cd.rounded_rectangle(
            [pad_x + 10, pad_y + 12, pad_x + w + 12, pad_y + h + 14],
            96,
            fill=(42, 46, 66, 255),
            outline=(110, 122, 152, 200),
            width=4,
        )
        cd.rounded_rectangle([pad_x - 10, pad_y + 240, pad_x + 4, pad_y + 345], 6, fill=(148, 158, 184, 245))
        cd.rounded_rectangle([pad_x - 10, pad_y + 375, pad_x + 4, pad_y + 480], 6, fill=(148, 158, 184, 245))
        cd.rounded_rectangle([pad_x + w + 4, pad_y + 310, pad_x + w + 18, pad_y + 455], 6, fill=(168, 178, 204, 245))

        # 3. Brushed metallic titanium bezel body
        body = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        bezel_grad = Image.new("RGBA", (w, h), (22, 24, 38, 255))
        bgd = ImageDraw.Draw(bezel_grad, "RGBA")
        for y in range(h):
            t = y / max(1, h - 1)
            spec = int(42 * math.sin(t * math.pi * 2.5) ** 2)
            r_c = min(255, 58 + spec + int(rim[0] * 0.14))
            g_c = min(255, 62 + spec + int(rim[1] * 0.14))
            b_c = min(255, 82 + spec + int(rim[2] * 0.16))
            bgd.line([0, y, w, y], fill=(r_c, g_c, b_c, 255))
        bmask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(bmask).rounded_rectangle([0, 0, w - 1, h - 1], 96, fill=255)
        bezel_grad.putalpha(bmask)
        body.alpha_composite(bezel_grad, (0, 0))

        bd = ImageDraw.Draw(body, "RGBA")
        bd.rounded_rectangle([12, 12, w - 13, h - 13], 86, fill=(10, 10, 22, 255),
                             outline=(196, 208, 232, 145), width=3)

        # 4. OLED screen gradient + ambient light pool
        sx0, sy0 = 26, 26
        sw, sh = w - 52, h - 52
        screen = Image.new("RGB", (sw, sh))
        sd = ImageDraw.Draw(screen)
        for y in range(sh):
            t = y / max(1, sh - 1)
            sd.line([0, y, sw, y], fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))
        pool = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        ImageDraw.Draw(pool).ellipse([-150, -240, sw + 150, 580], fill=(190, 255, 240, 48))
        screen = Image.alpha_composite(
            screen.convert("RGBA"), pool.filter(ImageFilter.GaussianBlur(72))
        ).convert("RGBA")

        # 5. Crisp Noto Kufi Arabic screen UI on a dedicated RGBA layer
        ui_layer = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        scr_draw = ImageDraw.Draw(ui_layer, "RGBA")
        for bi, bh in enumerate((10, 15, 20, 25)):
            bx = sw - 92 + bi * 9
            scr_draw.rounded_rectangle([bx, 58 - bh, bx + 5, 58], 2, fill=(235, 242, 255, 215))
        scr_draw.rounded_rectangle([42, 38, 86, 56], 5, outline=(235, 242, 255, 200), width=2)
        scr_draw.rounded_rectangle([46, 42, 76, 52], 3, fill=(74, 222, 128, 230))

        from PIL import features as _pil_features
        _use_raqm = bool(_pil_features.check("raqm"))

        def _shape_ar(txt: str) -> str:
            if _use_raqm:
                return txt
            try:
                import arabic_reshaper
                from bidi.algorithm import get_display
                return get_display(arabic_reshaper.reshape(txt))
            except Exception:
                return txt

        _rtl_kw = {"direction": "rtl"} if _use_raqm else {}

        if dots and (screen_title or screen_subtitle):
            scr_draw.rounded_rectangle(
                [46, 148, sw - 46, 366], 34,
                fill=(14, 6, 38, 175),
                outline=rim + (195,),
                width=3,
            )
            try:
                title_font = load_kufi_pil_font(46, weight="Bold")
                sub_font = load_kufi_pil_font(32, weight="Bold")
                if screen_title:
                    t_shaped = _shape_ar(screen_title)
                    tb = scr_draw.textbbox((0, 0), t_shaped, font=title_font, **_rtl_kw)
                    tw = tb[2] - tb[0]
                    scr_draw.text(((sw - tw) // 2, 180), t_shaped, font=title_font, fill=(255, 247, 230, 250), **_rtl_kw)
                if screen_subtitle:
                    s_shaped = _shape_ar(screen_subtitle)
                    sb = scr_draw.textbbox((0, 0), s_shaped, font=sub_font, **_rtl_kw)
                    sw_txt = sb[2] - sb[0]
                    scr_draw.text(((sw - sw_txt) // 2, 272), s_shaped, font=sub_font, fill=(124, 247, 227, 250), **_rtl_kw)
            except Exception:
                pass

            tile_accents = [
                (86, 180, 233), (240, 180, 41), (45, 212, 191),
                (167, 139, 250), (74, 222, 128), (251, 113, 133),
                (230, 159, 0), (125, 211, 252), (45, 212, 191),
            ]
            for row in range(3):
                for col in range(3):
                    tx = 54 + col * 168
                    ty = 420 + row * 184
                    acc = tile_accents[row * 3 + col]
                    scr_draw.rounded_rectangle(
                        [tx, ty, tx + 132, ty + 132], 32,
                        fill=(255, 255, 255, 32),
                        outline=(255, 255, 255, 84),
                        width=3,
                    )
                    scr_draw.rounded_rectangle(
                        [tx + 34, ty + 34, tx + 98, ty + 98], 20,
                        fill=acc + (215,),
                    )
                    scr_draw.rounded_rectangle(
                        [tx + 24, ty + 146, tx + 108, ty + 156], 5,
                        fill=(230, 230, 245, 145),
                    )
            scr_draw.rounded_rectangle(
                [46, sh - 178, sw - 46, sh - 66], 36,
                fill=(255, 255, 255, 28),
                outline=(255, 255, 255, 70),
                width=2,
            )
            for di, acc in enumerate(((86, 180, 233), (45, 212, 191), (240, 180, 41), (167, 139, 250))):
                dx = 76 + di * 120
                scr_draw.rounded_rectangle([dx, sh - 154, dx + 72, sh - 88], 20, fill=acc + (210,))

        screen = Image.alpha_composite(screen, ui_layer)

        # 6. Multi-layer diagonal anti-reflective glass sheen across OLED display
        sheen = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        shd = ImageDraw.Draw(sheen, "RGBA")
        shd.polygon([(0, 0), (int(sw * 0.62), 0), (int(sw * 0.16), sh), (0, sh)], fill=(255, 255, 255, 30))
        shd.polygon([(int(sw * 0.72), 0), (int(sw * 0.84), 0), (int(sw * 0.38), sh), (int(sw * 0.26), sh)],
                    fill=(255, 255, 255, 14))
        screen = Image.alpha_composite(screen, sheen)

        smask = Image.new("L", (sw, sh), 0)
        ImageDraw.Draw(smask).rounded_rectangle([0, 0, sw - 1, sh - 1], 74, fill=255)
        screen.putalpha(smask)
        body.alpha_composite(screen, (sx0, sy0))

        # 7. Dynamic Island camera pill with sapphire lens ring + optical glint
        d = ImageDraw.Draw(body, "RGBA")
        island_l, island_t, island_r, island_b = w // 2 - 96, 46, w // 2 + 96, 94
        d.rounded_rectangle([island_l, island_t, island_r, island_b], 24,
                            fill=(5, 5, 12, 255), outline=(48, 52, 72, 220), width=2)
        d.rounded_rectangle([w // 2 - 42, 66, w // 2 + 12, 74], 4, fill=(28, 30, 44, 240))
        lx, ly = island_r - 32, (island_t + island_b) // 2
        d.ellipse([lx - 15, ly - 15, lx + 15, ly + 15], fill=(14, 18, 34, 255), outline=(72, 86, 128, 220), width=2)
        d.ellipse([lx - 9, ly - 9, lx + 9, ly + 9], fill=(24, 52, 92, 255))
        d.ellipse([lx - 5, ly - 6, lx + 1, ly], fill=(125, 211, 252, 220))

        d.rounded_rectangle([w // 2 - 118, h - 56, w // 2 + 118, h - 42], 7, fill=(235, 238, 250, 225))
        d.rounded_rectangle([1, 1, w - 2, h - 2], 96, outline=rim + (235,), width=6)
        d.rounded_rectangle([7, 7, w - 8, h - 8], 90, outline=(255, 255, 255, 95), width=2)

        body.putalpha(bmask)
        canvas.alpha_composite(body, (pad_x, pad_y))
        if tilt:
            canvas = canvas.rotate(tilt, resample=Image.Resampling.BICUBIC, expand=True)
        return self.obj_mob(canvas, cache_name, width)

    def phone_black(self, width: float = 3.2, rim: tuple[int, int, int] = (45, 212, 191), tilt: float = 0):
        return self.phone_obj(width=width, top=(10, 14, 34), bottom=(4, 2, 18), rim=rim, dots=False, tilt=tilt,
                              screen_title=None, screen_subtitle=None)

    def disc_obj(self, rel: str, diam: float = 2.6, rim: str | tuple[int, int, int] = (240, 180, 41),
                 focus: tuple[float, float] = (0.5, 0.5), zoom: float = 1.0, darken: float = 1.0):
        rim_rgb = _rgb(rim)
        src_path = self.resolve_source_path(rel)
        key = cache_key(
            "disc2_" + rel.replace("/", "_"),
            (rim_rgb, focus, zoom, darken),
            source_path=src_path,
        ) + ".png"
        # Check disk cache BEFORE opening source photo or constructing RGBA disc canvas
        if _is_valid_cached_file(self.cache_dir / key):
            return self.obj_mob(None, key, diam)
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
    """Glowing Iraq outline isolated from the licensed NordNordWest SVG map (sanitized & atomic)."""
    src = REAL_ROOT / "extra-sources" / "s18-iraq-map-nordnordwest.svg"
    out = CH02_PLATES.cache_dir / "iraq_only.svg"
    if not _is_valid_cached_file(out):
        svg = sanitize_svg_markup(src.read_text(encoding="utf-8"), reject_dtd=False)
        m = re.search(r'<path[^>]*fill="#FEFEE9"[^>]*d="([^"]+)"', svg, re.S)
        if m is None:
            m = re.search(r'<path[^>]*d="([^"]+)"[^>]*fill="#FEFEE9"', svg, re.S)
        d = m.group(1)
        isolated = sanitize_svg_markup(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1240.172 1263.234">'
            f'<path d="{d}" fill="{TEAL}" fill-opacity="0.85" '
            f'stroke="{GOLD}" stroke-width="7" stroke-linejoin="round"/></svg>',
            reject_dtd=True,
        )
        out.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=str(out.parent), prefix=".iraq_only.", suffix=".tmp.svg")
        os.close(fd)
        tmp_path = Path(tmp_name)
        try:
            tmp_path.write_text(isolated, encoding="utf-8")
            os.replace(tmp_path, out)
        except Exception:
            tmp_path.unlink(missing_ok=True)
            raise
    mob = load_sanitized_svg_mobject(out)
    mob.scale_to_fit_height(height)
    mob.set_fill(fill, opacity=0.82)
    mob.set_stroke(stroke, width=5, opacity=0.95)
    return mob


def plaque(width: float, height: float, color: str = GOLD, fill: str = C.SURFACE_DEEP, opacity: float = 0.88):
    safe_w = min(float(width), float(SMPTE_SAFE_WIDTH))
    safe_h = min(float(height), float(SMPTE_SAFE_HEIGHT))
    return RoundedRectangle(
        corner_radius=0.18, width=safe_w, height=safe_h,
        fill_color=fill, fill_opacity=opacity,
        stroke_color=color, stroke_width=4, stroke_opacity=0.85,
    )


def support_icon(name: str, color: str, height: float = 0.85):
    return icon(name, color, height)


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
    """Shipping container block backed by bundled `assets/icons/bootstrap/box-seam-fill.svg`."""
    safe_w = min(float(width), float(SMPTE_SAFE_WIDTH))
    safe_h = min(float(height), float(SMPTE_SAFE_HEIGHT))
    safe_color = ensure_contrast(color, C.BG, large=True)
    svg_box = load_icon(
        "box-seam-fill",
        pack="bootstrap",
        color=safe_color,
        height=max(0.18, safe_h),
    )
    svg_box.stretch_to_fit_width(safe_w)
    svg_box.stretch_to_fit_height(safe_h)
    svg_box.set_fill(safe_color, opacity=0.96).set_stroke(C.SHADOW, width=2.0, opacity=0.55)
    mob = VGroup(svg_box)
    if label:
        safe_label_color = ensure_contrast(label_color, safe_color, large=True)
        lab = _common_big(label, size=40, color=safe_label_color)
        fit(lab, max(0.4, safe_w - 0.35))
        lab.move_to(svg_box.get_center())
        mob.add(lab)
    return mob


def seat(width: float = 0.52, color: str = TEAL, empty: bool = False):
    """Seat icon backed by bundled `assets/icons/fa_pro/regular/chair-office.svg`."""
    safe_w = min(float(width), float(SMPTE_SAFE_WIDTH))
    safe_color = ensure_contrast(color, C.BG, large=True)
    ic = load_icon(
        "chair-office",
        pack="fa_pro",
        style="regular",
        color=safe_color,
        height=max(0.18, safe_w * 1.15),
    )
    ic.scale_to_fit_width(safe_w)
    if empty:
        ic.set_fill(opacity=0.0).set_stroke(safe_color, width=2.5, opacity=0.92)
    else:
        ic.set_fill(safe_color, opacity=0.95).set_stroke(width=0)
    return VGroup(ic)


def chair(width: float = 0.8, color: str = TEAL, plate_text: str | None = None, squash: float = 1.0):
    """Office chair icon backed by bundled `assets/icons/fa_pro/regular/chair-office.svg`."""
    safe_w = min(float(width), float(SMPTE_SAFE_WIDTH))
    safe_color = ensure_contrast(color, C.BG, large=True)
    h = min(safe_w * 1.45 * float(squash), float(SMPTE_SAFE_HEIGHT))
    ic = load_icon(
        "chair-office",
        pack="fa_pro",
        style="regular",
        color=safe_color,
        height=max(0.24, h),
    )
    ic.scale_to_fit_width(safe_w)
    if abs(float(squash) - 1.0) > 1e-4:
        ic.stretch(float(squash), 1)
    mob = VGroup(ic)
    if plate_text:
        plate_mob = RoundedRectangle(
            corner_radius=0.05,
            width=safe_w * 0.86,
            height=max(0.24, h * 0.24),
            fill_color=C.CREAM,
            fill_opacity=1,
            stroke_color=C.SHADOW,
            stroke_width=2,
        )
        plate_mob.move_to([ic.get_center()[0], ic.get_center()[1] + ic.height * 0.16, 0])
        safe_txt = ensure_contrast(C.SURFACE, C.CREAM, large=True)
        lab = _common_big(plate_text, size=38, color=safe_txt, shadow=False)
        fit(lab, max(0.35, safe_w * 0.72)).move_to(plate_mob.get_center())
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
            scene.play(ChangeDecimalToValue(mob, value), run_time=run_time, rate_func=EASE.standard)
    return go


def ch08_plate(name: str, darken: float = 0.5, tint: float = 0.45):
    canonical = name if any(name.startswith(p) for p in ("ch02_04/", "ch05_07/", "ch08_10/", "ch11_14/", "extra-sources/")) else f"ch08_10/{name}"
    return bg(canonical, darken=darken, tint=tint,
              scrims=(("top", 0.92, 0.42), ("bottom", 0.92, 0.52)))


def link(a, b, color: str = GOLD, opacity: float = 0.55, width: float = 5):
    return Line(a, b, color=color, stroke_width=width, stroke_opacity=opacity)


def pulse(*nodes, scale_factor: float = 1.25, color: str = GOLD, lag_ratio: float = 0.25):
    """Native Manim CE 0.22 staggered emphasis pulse using `LaggedStartMap(Indicate, ...)`."""
    def go(scene):
        items = [n[0] if getattr(n, "submobjects", None) else n for n in nodes if n is not None]
        if not items:
            return
        targets = Group(*items)
        scene.play(
            LaggedStartMap(
                Indicate,
                targets,
                scale_factor=scale_factor,
                color=color,
                lag_ratio=lag_ratio,
                run_time=max(0.55, 0.35 * len(items)),
            ),
            rate_func=EASE.expressive,
        )
    return go


def disc_node(label: str, color: str, pos, icon_name: str, size: int = 40,
              r: float = 0.92, icon_h: float = 1.05, icon_color: str | None = None):
    disc = Circle(radius=r, fill_color=C.BG, fill_opacity=0.84, stroke_color=color, stroke_width=3.5).move_to(pos)
    ic = icon(icon_name, icon_color or GOLD, icon_h).move_to(pos)
    lab = shot_big(label, size=size, color=C.CREAM)
    lab.move_to([pos[0], pos[1] - r - 0.45, 0])
    return Group(Group(disc, ic), lab)


def decree_chip(size: int = 46, num_size: int = 80):
    return rtl_row(shot_big("قرار", size=size, color=C.CREAM),
                   shot_bignum("590", size=num_size, color=GOLD), buff=0.26)


def subscribe_pill(text: str = "اشتركوا", width: float = 4.4):
    """WCAG 2.2 AA (>= 4.5:1) subscribe pill using verified C.DANGER surface & contrast-locked text."""
    pill_fill = C.DANGER
    fg_col = ensure_contrast(C.TEXT, pill_fill, large=False)
    border_col = ensure_contrast(C.CREAM, C.BG, large=True)
    pill_bg = RoundedRectangle(corner_radius=0.42, width=width, height=1.05,
                               fill_color=pill_fill, fill_opacity=1, stroke_color=border_col, stroke_width=3)
    bell = icon("bell-fill", fg_col, 0.62)
    word = shot_big(text, size=58, color=fg_col)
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

    track_col = ensure_contrast(C.TRACK, C.SURFACE, large=True, fallbacks=(C.TRACK, C.BORDER, C.SLATE_LIGHT))
    track_col = ensure_contrast(track_col, C.BG, large=True, fallbacks=(C.TRACK, C.BORDER, C.SLATE_LIGHT))
    minor_col = ensure_contrast(C.SLATE_LIGHT, C.SURFACE, large=True, fallbacks=(C.SLATE_LIGHT, C.CREAM))
    parts = []
    track = Arc(radius=r, start_angle=ang(0), angle=math.radians(240),
                color=track_col, stroke_width=30, stroke_opacity=0.95)
    track.move_arc_center_to([cx, cy, 0])
    lit = Arc(radius=r, start_angle=ang(0), angle=math.radians(240 * value / 100.0), color=color, stroke_width=34)
    lit.move_arc_center_to([cx, cy, 0])
    lit0 = Arc(radius=r, start_angle=ang(0), angle=math.radians(0.01), color=color, stroke_width=34)
    lit0.move_arc_center_to([cx, cy, 0])
    parts.append(track)
    for v in range(0, 101, 10):
        major = v % 50 == 0
        parts.append(Line(pt(v, r - (0.32 if major else 0.2)), pt(v, r + 0.09),
                          color=C.CREAM if major else minor_col,
                          stroke_width=6 if major else 3.5,
                          stroke_opacity=0.95 if major else 0.88))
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


# ---------------------------------------------------------------------------
# Unified Scene Choreographers (Continuous Kinetic Motion, Explicit EASE,
# WORD_CUES Lock, Zero Static Hold > 4.0s, Zero FadeOut on Arabic Text)
# ---------------------------------------------------------------------------

MAX_KINETIC_SEGMENT_SEC = 2.0


def _scene_now(scene) -> float:
    now = getattr(scene, "now", None)
    if isinstance(now, (int, float)):
        return float(now)
    return float(getattr(scene, "time", 0.0))


def kinetic_hold(scene, plate_mob, duration: float = 0.85, max_segment: float = MAX_KINETIC_SEGMENT_SEC):
    """Replace static waits with gentle continuous Ken Burns drift in <= 2.0s segments
    (strictly enforcing <= 4.0s max static hold with explicit theme.EASE motion)."""
    rem = max(0.0, float(duration))
    if rem <= 1e-4:
        return
    seg_cap = max(0.25, min(float(max_segment), 3.5))
    step_idx = 0
    while rem > 1e-4:
        seg = min(rem, seg_cap)
        if step_idx % 2 == 0:
            scene.play(plate_mob.animate.scale(1.0 + 0.012 * min(seg, 1.5)), run_time=seg, rate_func=EASE.standard)
        else:
            direction = LEFT if (step_idx % 4 == 1) else RIGHT
            scene.play(plate_mob.animate.shift(direction * 0.025), run_time=seg, rate_func=EASE.standard)
        rem -= seg
        step_idx += 1


def _kinetic_wait_until(scene, plate_mob, target_time: float, cue_key: str | None = None):
    """Advance to `target_time` using continuous subtle plate drift instead of a dead static wait."""
    dt = float(getattr(scene, "frame", 1.0 / 30.0))
    now = _scene_now(scene)
    gap = float(target_time) - now
    if gap >= dt:
        frames = round(gap / dt)
        kinetic_hold(scene, plate_mob, frames * dt)
    elif gap < -dt and hasattr(scene, "_late_cues"):
        scene._late_cues.append({
            "cue": cue_key if cue_key is not None else round(float(target_time), 4),
            "target": round(float(target_time), 4),
            "now": round(now, 4),
            "late_by": round(-gap, 4),
        })


def _cue_run_time(scene, cue_key, default: float, cap: float | None = None, minimum: float = 0.32) -> float:
    """Return cue-bounded animation duration when `cue_key` is active, else `default`."""
    cue_times = getattr(scene, "cue_times", None) or {}
    if cue_key and cue_key in cue_times and hasattr(scene, "dur"):
        upper = default if cap is None else cap
        return max(minimum, min(float(scene.dur(cue_key, cap=upper)), upper))
    return default


def _resolve_shot_cues(scene, explicit_cues=None, shot_prefix: str | None = None) -> list[tuple[str, float]]:
    """Resolve ordered `(cue_key, timestamp)` pairs for the active shot from `scene.cue_times`."""
    cue_times = getattr(scene, "cue_times", None) or {}
    if not cue_times:
        return []
    consumed = getattr(scene, "_consumed_cues", None)
    if consumed is None:
        consumed = set()
        scene._consumed_cues = consumed

    if explicit_cues:
        resolved = []
        for ck in explicit_cues:
            if ck in cue_times:
                resolved.append((ck, float(cue_times[ck])))
        return sorted(resolved, key=lambda kv: kv[1])

    prefix = shot_prefix
    if not prefix:
        shot_name = str(getattr(scene, "_current_shot_name", "") or "")
        m = re.match(r"^([sS]\d+[a-z]?)", shot_name)
        if m:
            prefix = f"{m.group(1).lower()}."

    if prefix:
        matched = [
            (k, float(t))
            for k, t in cue_times.items()
            if isinstance(k, str) and k.lower().startswith(prefix.lower()) and k not in consumed
        ]
        if matched:
            return sorted(matched, key=lambda kv: kv[1])

    return []


def _cine_show(scene, shot_id: str, plate_mob, head, steps: list, *, lock_hud: bool = False):
    """Internal word-cued strategy for Chapters 2-4 (dispatched by `cine(mode="show")`)."""
    scene.camera.background_color = C.BG
    logo = header()
    if head is not None:
        place_headline(head, x=0.55, max_width=HEADLINE_MAX_WIDTH)
    mobs = [m for _, m, _ in steps if m is not None]
    if not getattr(scene, "animate_mode", False):
        scene.add(plate_mob, *mobs, *([head] if head is not None else []), logo)
        return
    ensure_logo(scene)
    cue_times = getattr(scene, "cue_times", None) or {}

    def wait_cue(cue):
        t = cue_times.get((shot_id, cue), cue_times.get(f"{shot_id}:{cue}"))
        if t is not None and t > _scene_now(scene):
            _kinetic_wait_until(scene, plate_mob, t, cue_key=f"{shot_id}:{cue}")

    crossfade_plate(scene, plate_mob, run_time=0.7)
    plate_mob.add_updater(lambda m, dt: m.scale(1 + 0.006 * dt))
    if head is not None:
        wait_cue(steps[0][0] if steps else shot_id)
        scene.play(write_rtl(head), run_time=0.8, rate_func=EASE.enter)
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

            scene.play(*[_anim(m) for m in leaves], run_time=1.1, rate_func=EASE.enter)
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
            scene.play(pop_in(mob), _GrowX(mob), run_time=0.9, rate_func=EASE.enter)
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
            scene.play(pop_in(mob), _GrowY(mob), run_time=1.0, rate_func=EASE.enter)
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
                scene.play(pop_in(mob), run_time=0.6, rate_func=EASE.enter)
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

                scene.play(_CountRTL(cnt), run_time=1.1, rate_func=EASE.standard)
                cnt.set_value(final)
                cnt.shift([right_x - cnt.get_right()[0], cy - cnt.get_center()[1], 0])
        elif kind == "pop":
            scene.play(pop_in(mob, scale=0.55), run_time=0.5, rate_func=EASE.expressive_enter)
        elif kind == "stamp":
            scene.play(pop_in(mob, scale=2.6), run_time=0.34, rate_func=EASE.expressive)
            scene.play(mob.animate.scale(1.04), run_time=0.12, rate_func=EASE.expressive)
            scene.play(mob.animate.scale(1 / 1.04), run_time=0.12, rate_func=EASE.standard)
        elif kind == "tug":
            scene.play(pop_in(mob, scale=0.8), run_time=0.45, rate_func=EASE.enter)
            x = mob.get_x()
            scene.play(mob.animate.shift(LEFT * 0.34), run_time=0.3, rate_func=EASE.expressive)
            scene.play(mob.animate.shift(RIGHT * 0.62), run_time=0.36, rate_func=EASE.expressive)
            scene.play(mob.animate.set_x(x), run_time=0.3, rate_func=EASE.standard)
        elif kind == "orbit":
            angle, point = mob._orbit
            start = mob.copy().rotate(-angle, about_point=point)
            scene.add(start)
            scene.play(Rotate(start, angle=angle, about_point=point), run_time=1.2, rate_func=EASE.expressive)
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
            scene.play(pop_in(mob), _From(mob), run_time=1.0, rate_func=EASE.expressive_enter)
            mob.move_to(fc)
        elif kind == "pulse":
            scene.play(pop_in(mob, scale=0.8), run_time=0.45, rate_func=EASE.enter)
            scene.play(mob.animate.scale(1.12), run_time=0.28, rate_func=EASE.expressive)
            scene.play(mob.animate.scale(1 / 1.12), run_time=0.28, rate_func=EASE.standard)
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
            scene.play(pop_in(mob), _Zoom(mob), run_time=1.0, rate_func=EASE.expressive_enter)
            mob.move_to(fc)
        elif kind == "write":
            scene.play(write_rtl(mob), run_time=0.8, rate_func=EASE.enter)
        elif kind == "fade":
            scene.play(pop_in(mob), run_time=0.55, rate_func=EASE.enter)
        else:
            scene.play(pop_in(mob, shift=UP * 0.3), run_time=0.6, rate_func=EASE.enter)
    plate_mob.clear_updaters()
    store_shot(scene, Group(plate_mob, *([head] if head is not None else []), *mobs))
    if lock_hud:
        lock_2d_hud(scene, plate_mob, head)


def _cine_cued(scene, plate_mob, items: list):
    """Internal word-cued strategy for Chapters 5-7 (dispatched by `cine(mode="cued")`)."""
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
    prev_group = getattr(scene, "_prev_shot_group", None)
    if first_cue and cue_times and first_cue in cue_times:
        target_pre = float(cue_times[first_cue]) - 0.6
        if target_pre > _scene_now(scene) and prev_group is not None:
            prev_plate = prev_group.submobjects[0] if prev_group.submobjects else plate_mob
            _kinetic_wait_until(scene, prev_plate, target_pre, cue_key=first_cue)
    crossfade_plate(scene, plate_mob, run_time=0.6)
    groups: list = []
    for mob, kind, cue in items:
        if groups and cue is not None and groups[-1][0] == cue:
            groups[-1][1].append((mob, kind))
        else:
            groups.append((cue, [(mob, kind)]))
    for idx, (cue, group) in enumerate(groups):
        if cue and cue_times and cue in cue_times:
            if idx > 0 or float(cue_times[cue]) > _scene_now(scene):
                _kinetic_wait_until(scene, plate_mob, float(cue_times[cue]), cue_key=cue)
        cap = 1.9 if any(callable(k) for _m, k in group) else 1.1
        run = _cue_run_time(scene, cue, default=0.62, cap=cap, minimum=0.35)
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
        scene.play(*anims, plate_mob.animate.shift(LEFT * 0.04), run_time=run, rate_func=EASE.enter)
        for start, _mob in starts:
            scene.remove(start)
        for mob, _kind in group:
            scene.remove(mob)
            scene.add(mob)
    kinetic_hold(scene, plate_mob, 0.9)
    store_shot(scene, Group(plate_mob, *mobs))


def _cine_graph(scene, plate_mob, head, chunks: list, motion=None, cues=None, shot_prefix: str | None = None):
    """Internal diagram/network strategy for Chapters 8-10 (dispatched by `cine(mode="graph")`)."""
    scene.camera.background_color = C.BG
    logo = header()
    if head is None:
        head = Dot(radius=0.01).set_opacity(0)
    place_headline(head, x=0.55, max_width=HEADLINE_MAX_WIDTH)
    if not getattr(scene, "animate_mode", False):
        scene.add(plate_mob, *chunks, head, logo)
        return
    prime_counters(chunks)
    shot_cues = _resolve_shot_cues(scene, explicit_cues=cues, shot_prefix=shot_prefix)
    consumed = getattr(scene, "_consumed_cues", set())
    cue_idx = 0

    transition_plate(scene, plate_mob, run_time=0.55)
    if head.width > 0.1:
        if cue_idx < len(shot_cues):
            ck, ct = shot_cues[cue_idx]
            _kinetic_wait_until(scene, plate_mob, ct, cue_key=ck)
            consumed.add(ck)
            head_rt = min(scene.dur(ck, cap=1.1), 1.1) if hasattr(scene, "dur") else 0.9
            cue_idx += 1
        else:
            head_rt = 0.9
        reveal_text(scene, head, run_time=max(0.35, head_rt))
    for chunk in chunks:
        if cue_idx < len(shot_cues):
            ck, ct = shot_cues[cue_idx]
            _kinetic_wait_until(scene, plate_mob, ct, cue_key=ck)
            consumed.add(ck)
            chunk_rt = min(scene.dur(ck, cap=0.95), 0.95) if hasattr(scene, "dur") else 0.55
            cue_idx += 1
        else:
            chunk_rt = 0.55
        scene.play(
            pop_in(chunk, shift=UP * 0.22),
            plate_mob.animate.scale(1.006),
            run_time=max(0.35, chunk_rt),
            rate_func=EASE.enter,
        )
        for m in chunk.get_family():
            if isinstance(m, DecimalNumber) and hasattr(m, "_final_value") and m.get_value() != m._final_value:
                scene.play(ChangeDecimalToValue(m, m._final_value), run_time=1.15, rate_func=EASE.standard)
    if motion is not None:
        if cue_idx < len(shot_cues):
            ck, ct = shot_cues[cue_idx]
            _kinetic_wait_until(scene, plate_mob, ct, cue_key=ck)
            consumed.add(ck)
            cue_idx += 1
        motion(scene)
    while cue_idx < len(shot_cues):
        ck, ct = shot_cues[cue_idx]
        _kinetic_wait_until(scene, plate_mob, ct, cue_key=ck)
        consumed.add(ck)
        cue_idx += 1
    kinetic_hold(scene, plate_mob, 1.4)
    store_shot(scene, Group(plate_mob, head, *chunks))


def _cine_linear(scene, plate_mob, head, steps: list, hold: float = 0.85,
                 head_x: float = 0.45, head_max_width: float = HEADLINE_MAX_WIDTH,
                 cues=None, shot_prefix: str | None = None):
    """Internal linear kinetic strategy for Chapters 11-14 (dispatched by `cine(mode="linear")`)."""
    scene.camera.background_color = C.BG
    logo = header()
    logo.set_z_index(60)
    if head is None:
        head = Dot(radius=0.01).set_opacity(0)
    else:
        place_headline(head, x=head_x, max_width=head_max_width)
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
    shot_cues = _resolve_shot_cues(scene, explicit_cues=cues, shot_prefix=shot_prefix)
    cue_times = getattr(scene, "cue_times", None) or {}
    consumed = getattr(scene, "_consumed_cues", set())
    cue_idx = 0

    plate_mob.scale(1.07)
    transition_plate(scene, plate_mob, run_time=0.55)
    if head.width > 0.1:
        scene.play(plate_mob.animate.scale(1 / 1.07), run_time=0.5, rate_func=EASE.standard)
        if cue_idx < len(shot_cues):
            ck, ct = shot_cues[cue_idx]
            _kinetic_wait_until(scene, plate_mob, ct, cue_key=ck)
            consumed.add(ck)
            head_rt = min(scene.dur(ck, cap=1.2), 1.2) if hasattr(scene, "dur") else 1.1
            cue_idx += 1
        else:
            head_rt = 1.1
        reveal_text(scene, head, run_time=max(0.35, head_rt))
    on_screen = [plate_mob, head]
    for step in steps:
        mob, kind = step[0], step[1]
        if kind == "dim":
            continue
        step_cue = step[2] if (len(step) > 2 and kind != "sweep" and isinstance(step[2], str)) else None
        if step_cue and step_cue in cue_times:
            _kinetic_wait_until(scene, plate_mob, float(cue_times[step_cue]), cue_key=step_cue)
            consumed.add(step_cue)
        elif cue_idx < len(shot_cues):
            ck, ct = shot_cues[cue_idx]
            _kinetic_wait_until(scene, plate_mob, ct, cue_key=ck)
            consumed.add(ck)
            step_cue = ck
            cue_idx += 1

        mob.set_z_index(10)
        if kind == "rise":
            scene.play(pop_in(mob, shift=UP * 0.28), run_time=_cue_run_time(scene, step_cue, 0.6), rate_func=EASE.enter)
        elif kind == "fade":
            scene.play(pop_in(mob), run_time=_cue_run_time(scene, step_cue, 0.6), rate_func=EASE.enter)
        elif kind == "write":
            reveal_text(scene, mob, run_time=_cue_run_time(scene, step_cue, 0.8))
        elif kind == "create":
            scene.play(Create(mob), run_time=_cue_run_time(scene, step_cue, 0.9), rate_func=EASE.enter)
        elif kind == "grow":
            scene.play(pop_in(mob, scale=0.82), run_time=_cue_run_time(scene, step_cue, 0.65), rate_func=EASE.expressive_enter)
        elif kind == "pop":
            scene.play(pop_in(mob, scale=1.18), run_time=_cue_run_time(scene, step_cue, 0.45), rate_func=EASE.expressive)
        elif kind == "sweep":
            scene.add(mob)
            scene.play(Transform(mob, step[2]), run_time=_cue_run_time(scene, step_cue, 1.15), rate_func=EASE.standard)
        elif kind == "count":
            scene.add(mob)
            scene.play(ChangeDecimalToValue(mob, mob._final_value), run_time=_cue_run_time(scene, step_cue, 1.15), rate_func=EASE.standard)
        else:
            scene.play(pop_in(mob), run_time=_cue_run_time(scene, step_cue, 0.6), rate_func=EASE.enter)
        on_screen.append(mob)
    while cue_idx < len(shot_cues):
        ck, ct = shot_cues[cue_idx]
        if ck not in consumed:
            _kinetic_wait_until(scene, plate_mob, ct, cue_key=ck)
            consumed.add(ck)
        cue_idx += 1
    kinetic_hold(scene, plate_mob, hold)
    store_shot(scene, Group(*on_screen))


def _place_opening_headline(head):
    """Position a Chapter 01 opening headline preserving optional `head.head_buff`."""
    if head is None:
        head = Dot(radius=0.01).set_opacity(0)
    if head.width > HEADLINE_MAX_WIDTH:
        head.scale_to_fit_width(HEADLINE_MAX_WIDTH)
    head.to_edge(UP, buff=getattr(head, "head_buff", 0.42))
    head.align_to(Dot([5.69, 0, 0]), RIGHT)
    return head


def _active_plate_for_wait(scene, fallback_plate):
    prev = getattr(scene, "_prev_shot_group", None)
    if prev is not None and getattr(prev, "submobjects", None):
        return prev.submobjects[0]
    return fallback_plate


def _cine_custom(
    scene,
    plate_mob,
    head,
    chunks: list,
    *,
    begin_cue: str | None = None,
    end_cue: str | None = None,
    animate_fn=None,
    hud_mobs=None,
):
    """Internal custom-choreography strategy for Chapter 01 opening shots."""
    scene.camera.background_color = C.BG
    if not getattr(scene, "animate_mode", False):
        scene.add(plate_mob, *chunks, _place_opening_headline(head), header())
        return
    ensure_logo(scene)
    placed_head = head
    if begin_cue is not None:
        kb_wait(scene, _active_plate_for_wait(scene, plate_mob), begin_cue)
        crossfade_plate(scene, plate_mob, run_time=min(0.6, scene.dur(begin_cue)))
        placed_head = _place_opening_headline(head)
        if placed_head.width > 0.1:
            rt = min(0.7, scene.dur(begin_cue, cap=0.7))
            ts = cue_word_timestamps(scene, placed_head, begin_cue, rt)
            scene.play(write_rtl(placed_head, word_timestamps=ts, total_duration=rt), run_time=rt)
        lock_2d_hud(scene, plate_mob, placed_head)
    else:
        placed_head = _place_opening_headline(head)

    if animate_fn is not None:
        animate_fn(scene, placed_head)

    if end_cue is not None:
        lock_2d_hud(scene, plate_mob, placed_head, *(hud_mobs or ()))
        kb_wait(scene, plate_mob, end_cue)
        store_shot(scene, Group(plate_mob, placed_head, *chunks))


# Backwards-compatible variable aliases (single canonical implementation behind `cine()`).
show_shot = _cine_show
cine_cued = _cine_cued
cine_graph = _cine_graph
cine_linear = _cine_linear


# ---------------------------------------------------------------------------
# Canonical Chapter Helpers (HUD Lock, Word Timestamps, Ambient Cue Wait,
# Unified Cine Dispatcher, Mid-Video Re-Hook Beat)
# ---------------------------------------------------------------------------

def lock_2d_hud(scene, *mobs, replace: bool = False):
    """Keep 2D background plates and Arabic HUD text flat/fixed-in-frame during 3D camera moves."""
    if not getattr(scene, "animate_mode", False):
        return
    if replace:
        prev = getattr(scene, "_shot_fixed_hud", ())
        if prev and hasattr(scene, "remove_fixed_in_frame_mobjects"):
            scene.remove_fixed_in_frame_mobjects(*prev)
    valid = [m for m in mobs if m is not None]
    if replace:
        scene._shot_fixed_hud = tuple(valid)
    if valid and hasattr(scene, "register_fixed_hud"):
        scene.register_fixed_hud(*valid)


def cue_word_timestamps(
    scene,
    text_or_mob,
    cue_key: str | None,
    run_time: float,
    *,
    relative: bool = False,
):
    """Build character-weighted per-word `(start, end)` windows for `write_rtl()`.

    Accepts either a plain Arabic `str` or a mobject carrying `.source_text`.
    - `relative=False` (default): returns absolute `(start, end)` windows offset by
      `scene.cue_times[cue_key]`; returns `None` if `cue_key` is absent or `< 2` words exist.
    - `relative=True`: returns 0.0-based `(start, end)` windows spanning `max(0.35, run_time)`;
      accepts `cue_key=None` or an active `cue_key` in `scene.cue_times`.
    """
    cue_times = getattr(scene, "cue_times", None) or {}
    src = text_or_mob if isinstance(text_or_mob, str) else (getattr(text_or_mob, "source_text", None) or "")
    words = [w for w in str(src).split() if w]
    if relative:
        if not words:
            return None
        if cue_key is not None and cue_key not in cue_times:
            return None
        t0 = 0.0
        dur = max(0.35, float(run_time or 0.7))
    else:
        if not cue_key or cue_key not in cue_times or len(words) < 2:
            return None
        t0 = float(cue_times[cue_key])
        dur = max(0.15, float(run_time or 0.7))
    weights = [max(1, len(w)) for w in words]
    tot = float(sum(weights))
    out, acc = [], 0.0
    for wt in weights:
        s = t0 + dur * (acc / tot)
        acc += wt
        e = t0 + dur * (acc / tot)
        out.append((round(s, 4), round(e, 4)))
    return out


def kb_wait(scene, plate_mob, cue_key: str):
    """Advance to `cue_key` with continuous ambient Ken Burns plate drift (zero static freeze).

    Routes cleanly through `scene.at(cue_key)` when no plate mobject is supplied, and records
    every consumed cue in `scene._consumed_cues` so declared cues are never dropped.
    """
    cue_times = getattr(scene, "cue_times", None) or {}
    consumed = getattr(scene, "_consumed_cues", None)
    if consumed is None:
        consumed = set()
        scene._consumed_cues = consumed
    if cue_key not in cue_times:
        return
    if plate_mob is not None:
        _kinetic_wait_until(scene, plate_mob, float(cue_times[cue_key]), cue_key=cue_key)
    elif hasattr(scene, "at"):
        scene.at(cue_key)
    consumed.add(cue_key)


def cine(scene, plate_mob, head_or_items, chunks_or_steps=None, *, mode: str = "auto", **kw):
    """Canonical chapter choreography dispatcher locking 2D plate + headline HUD flat in frame.

    Dispatches cleanly to internal strategies `_cine_show`, `_cine_cued`, `_cine_graph`,
    `_cine_linear`, or `_cine_custom` based on `mode`
    (`"show"`, `"cued"`, `"graph"`, `"linear"`, `"custom"`, or `"auto"`).
    """
    resolved = mode
    if resolved == "auto":
        if "animate_fn" in kw or "begin_cue" in kw or "end_cue" in kw:
            resolved = "custom"
        elif "shot_id" in kw:
            resolved = "show"
        elif chunks_or_steps is None and isinstance(head_or_items, list):
            resolved = "cued"
        elif isinstance(chunks_or_steps, list) and chunks_or_steps and isinstance(chunks_or_steps[0], tuple):
            resolved = "linear"
        else:
            resolved = "graph"

    if resolved == "show":
        shot_id = kw.pop("shot_id", "")
        lock_hud = kw.pop("lock_hud", True)
        _cine_show(scene, shot_id, plate_mob, head_or_items, chunks_or_steps or [], lock_hud=lock_hud)
    elif resolved == "cued":
        _cine_cued(scene, plate_mob, head_or_items)
        lock_2d_hud(scene, plate_mob)
    elif resolved == "linear":
        _cine_linear(scene, plate_mob, head_or_items, chunks_or_steps or [], **kw)
        lock_2d_hud(scene, plate_mob, head_or_items, replace=True)
    elif resolved == "custom":
        _cine_custom(scene, plate_mob, head_or_items, chunks_or_steps or [], **kw)
    else:
        _cine_graph(scene, plate_mob, head_or_items, chunks_or_steps or [], **kw)
        lock_2d_hud(scene, plate_mob, head_or_items, replace=True)


def play_rehook_beat(
    scene,
    cue_key: str,
    text: str,
    accent: str = GOLD,
    icon_name: str | None = None,
    *,
    style: str = "plate",
    plate_mob=None,
    bottom_buff: float = CAPTION_SAFE_BOTTOM_BUFF,
    word_timestamps=None,
):
    """Canonical caption-safe, SMPTE-clamped mid-video re-hook / CTA beat.

    Supports two style presets:
    - `style="plate"` (default, Chapters 8-10): `label_plate` with `icon()` and relative word timestamps.
    - `style="pill"` (Chapters 2-7): `pill` with `deep_icon()` and absolute word timestamps.

    Routes cue advancement through `kb_wait` (which calls `scene.at(cue_key)` when `plate_mob is None`),
    keeps the badge clear of YouTube's bottom 15% caption zone (`bottom_buff >= 1.25`), reveals Arabic
    copy via `write_rtl(..., word_timestamps=...)`, and locks HUD via `lock_2d_hud(scene, badge)`.
    """
    cue_times = getattr(scene, "cue_times", None) or {}
    if not getattr(scene, "animate_mode", False) or cue_key not in cue_times:
        return None
    kb_wait(scene, plate_mob, cue_key)

    if style == "pill":
        resolved_icon = icon_name or "arrow-left-circle-fill"
        rt = min(0.75, float(scene.dur(cue_key, cap=0.75))) if hasattr(scene, "dur") else 0.65
        rt = max(0.35, rt)
        label = fit(shot_big(text, size=38, color=C.CREAM), 8.2)
        ic = deep_icon(resolved_icon, accent, height=0.44)
        badge = pill(
            rtl_row(ic, label, buff=0.22),
            accent,
            pad_x=0.52,
            pad_y=0.22,
            fill=C.BG,
            opacity=0.94,
            stroke_width=3.0,
        )
        badge.to_edge(DOWN, buff=max(CAPTION_SAFE_BOTTOM_BUFF, float(bottom_buff)))
        clamp_safe(badge)
        badge.set_z_index(40)
        ts = (
            word_timestamps
            if word_timestamps is not None
            else cue_word_timestamps(scene, text, cue_key, rt, relative=False)
        )
        scene.play(
            pop_in(badge, shift=UP * 0.14),
            write_rtl(label[0], word_timestamps=ts, total_duration=rt),
            run_time=rt,
            rate_func=EASE.enter,
        )
        lock_2d_hud(scene, badge)
        prev = getattr(scene, "_prev_shot_group", None)
        if prev is not None:
            prev.add(badge)
        return badge

    resolved_icon = icon_name or "lightning-charge-fill"
    rt = min(float(scene.dur(cue_key, cap=1.1)), 1.1) if hasattr(scene, "dur") else 0.85
    rt = max(0.35, min(rt, 1.2))
    ic = icon(resolved_icon, accent, 0.50)
    lbl = fit(shot_big(text, size=42, color=C.CREAM), 6.2)
    row = rtl_row(ic, lbl, buff=0.22)
    badge = label_plate(
        row,
        accent,
        pad_x=0.34,
        pad_y=0.16,
        fill=C.BG,
        opacity=0.94,
        radius=0.22,
        stroke_width=3,
    )
    badge.to_edge(DOWN, buff=max(CAPTION_SAFE_BOTTOM_BUFF, float(bottom_buff)))
    clamp_safe(badge)
    badge.set_z_index(40)
    ts = (
        word_timestamps
        if word_timestamps is not None
        else cue_word_timestamps(scene, text, cue_key, rt, relative=True)
    )
    scene.play(
        pop_in(badge[0], shift=UP * 0.14),
        pop_in(ic, shift=UP * 0.14),
        write_rtl(lbl, word_timestamps=ts, total_duration=rt),
        run_time=rt,
        rate_func=EASE.enter,
    )
    lock_2d_hud(scene, badge)
    return badge


__all__ = [
    "REAL_ROOT", "W", "H", "VER",
    "SMPTE_TOP_BUFF", "SMPTE_SIDE_BUFF", "SMPTE_SAFE_WIDTH", "SMPTE_SAFE_HEIGHT",
    "CAPTION_SAFE_BOTTOM_BUFF",
    "place_headline", "clamp_container",
    "ChapterPlateEngine", "CH02_PLATES", "CH05_PLATES", "CH11_PLATES",
    "shot_big", "shot_bignum", "shot_counter", "question_row",
    "iraq_map_mob", "plaque", "support_icon", "bar_rect", "path_mob",
    "paper", "container", "seat", "chair", "dark_band",
    "head_q", "count_motion", "ch08_plate", "link", "pulse",
    "disc_node", "decree_chip",
    "subscribe_pill", "gauge",
    "MAX_KINETIC_SEGMENT_SEC", "kinetic_hold", "kb_wait",
    "lock_2d_hud", "cue_word_timestamps", "cine", "play_rehook_beat",
    "show_shot", "cine_cued", "cine_graph", "cine_linear",
]
