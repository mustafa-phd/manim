"""Parameterized PIL plate grading, scrims, vignettes, and framed photo cards.

Unifies the duplicated PIL helpers previously copy-pasted across shots02,
shots05, and shots11 into a single parameterized module with deterministic
disk caching.
"""
import hashlib
from pathlib import Path

from manim import Group, ImageMobject, Rectangle, RoundedRectangle
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

INDIGO_RGB = (18, 0, 43)
DARK_VIGNETTE_RGB = (6, 0, 18)
SCRIM_RGB = (8, 0, 24)
SHADOW_HEX = "#0A0018"
DEFAULT_W, DEFAULT_H = 2560, 1440


def open_asset_rgb(assets_dir, subdir_prefix, name):
    """Open an asset under assets_dir as RGB, auto-materializing via media_selector if missing."""
    path = Path(assets_dir) / name
    if not path.exists():
        from media_selector import ensure_asset
        rel = f"{subdir_prefix}/{name}" if subdir_prefix else str(name)
        ensure_asset(rel, fetch_remote=False)
    return Image.open(path).convert("RGB")


def cache_key(prefix, params, length=12):
    """Deterministic short MD5 cache key."""
    digest = hashlib.md5(repr(params).encode()).hexdigest()[:length]
    return f"{prefix}_{digest}" if prefix else digest


def cover_crop(img, w, h, focus=(0.5, 0.5), zoom=1.0, center_mode=False):
    """Cover-crop image to (w, h) preserving aspect ratio around focus/focal point."""
    if zoom > 1.0:
        cw, ch = img.width / zoom, img.height / zoom
        if center_mode:
            x = min(max(round(focus[0] * img.width - cw / 2), 0), img.width - int(cw))
            y = min(max(round(focus[1] * img.height - ch / 2), 0), img.height - int(ch))
        else:
            x = int((img.width - cw) * focus[0])
            y = int((img.height - ch) * focus[1])
        img = img.crop((x, y, int(x + cw), int(y + ch)))
    scale = max(w / img.width, h / img.height)
    nw, nh = round(img.width * scale), round(img.height * scale)
    img = img.resize((nw, nh), Image.LANCZOS)
    if center_mode:
        x = min(max(round(focus[0] * nw - w / 2), 0), nw - w)
        y = min(max(round(focus[1] * nh - h / 2), 0), nh - h)
    else:
        x = round((nw - w) * focus[0])
        y = round((nh - h) * focus[1])
    return img.crop((x, y, x + w, y + h))


def grade_image(img, darken=0.55, tint=0.34, sat=1.14, con=1.09,
                tint_rgb=INDIGO_RGB, sharpen=False):
    """Apply institutional indigo color grading (saturation, contrast, brightness, tint)."""
    img = ImageEnhance.Color(img).enhance(sat)
    img = ImageEnhance.Contrast(img).enhance(con)
    img = ImageEnhance.Brightness(img).enhance(darken)
    img = Image.blend(img, Image.new("RGB", img.size, tint_rgb), tint)
    if sharpen:
        img = img.filter(ImageFilter.UnsharpMask(2.2, 68, 2))
    return img


def vignette_image(img, strength=0.5, blur_div=8):
    """Soft radial dark-indigo vignette framing the focal center."""
    w, h = img.size
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).ellipse([-w * 0.25, -h * 0.35, w * 1.25, h * 1.35], fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(max(1, w // blur_div)))
    dark = Image.blend(img, Image.new("RGB", (w, h), DARK_VIGNETTE_RGB), strength)
    return Image.composite(img, dark, mask)


def scrim_image(img, side, strength, frac):
    """Quadratic edge scrim (top/bottom/left/right) for clean text contrast."""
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
    return Image.composite(Image.new("RGB", (w, h), SCRIM_RGB), img, grad)


def finish_plate_image(img, scrims=(("bottom", 0.75, 0.45), ("top", 0.55, 0.32)),
                       vignette_strength=0.5):
    """Apply vignette + ordered edge scrims to a graded plate."""
    img = vignette_image(img, strength=vignette_strength)
    for side, s, f in scrims:
        img = scrim_image(img, side, s, f)
    return img


def build_plate_mob(img, cache_path, width=14.222, height=8.0, quality=92, z_index=None):
    """Save (if needed) and wrap a graded PIL image as a full-frame ImageMobject."""
    cache_path = Path(cache_path)
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    if img is not None and not cache_path.exists():
        img.save(cache_path, quality=quality)
    mob = ImageMobject(str(cache_path))
    mob.scale_to_fit_width(width).scale_to_fit_height(height)
    if z_index is not None:
        mob.set_z_index(z_index)
    return mob


def make_photo_card(src_img, cache_path, width, height, focus=(0.5, 0.5),
                    darken=0.92, tint=0.12, sat=1.18, con=1.04,
                    border="#FFF7E6", border_width=3, rounded=False,
                    corner_radius=0.09, shadow_color="#050010",
                    shadow_opacity=0.55, shadow_offset=(0.09, -0.09),
                    px_scale=220, sharpen=False, center_mode=False):
    """Parameterized framed photo card with depth shadow (unifies shots05 & shots11)."""
    cache_path = Path(cache_path)
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    if not cache_path.exists():
        px_w = max(400, round(width * px_scale))
        px_h = max(200, round(height * px_scale))
        graded = grade_image(
            cover_crop(src_img, px_w, px_h, focus=focus, center_mode=center_mode),
            darken=darken, tint=tint, sat=sat, con=con, sharpen=sharpen,
        )
        graded.save(cache_path, quality=93)
    mob = ImageMobject(str(cache_path))
    mob.scale_to_fit_width(width).scale_to_fit_height(height)
    if rounded:
        frame = RoundedRectangle(
            corner_radius=corner_radius, width=width + 0.07, height=height + 0.07,
            fill_opacity=0, stroke_color=border, stroke_width=border_width,
        )
        shadow = RoundedRectangle(
            corner_radius=corner_radius, width=width + 0.07, height=height + 0.07,
            fill_color=shadow_color, fill_opacity=shadow_opacity, stroke_width=0,
        )
    else:
        frame = Rectangle(
            width=width, height=height, stroke_color=border,
            stroke_width=border_width, stroke_opacity=0.85,
        )
        shadow = Rectangle(
            width=width, height=height, fill_color=shadow_color,
            fill_opacity=shadow_opacity, stroke_width=0,
        )
    shadow.shift([shadow_offset[0], shadow_offset[1], 0])
    return Group(shadow, mob, frame)


def rounded_mask(w, h, radius, blur=0):
    """L-mode rounded rectangle alpha mask with optional Gaussian feather."""
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w, h], radius, fill=255)
    return mask.filter(ImageFilter.GaussianBlur(blur)) if blur else mask


def shadow_layer(w, h, radius, blur, alpha=255):
    """Unified soft drop shadow (scales blurred alpha by alpha/255 before
    putalpha so it never leaves a solid black rectangle under images/docs)."""
    shadow = Image.new("RGBA", (w, h), (0, 0, 0, alpha))
    mask = rounded_mask(w, h, radius, blur)
    shadow.putalpha(mask.point(lambda v: v * alpha // 255))
    return shadow


def assemble_rgba(body, canvas_size, pos, shadow_dy, radius, blur,
                  alpha=255, tilt=0, rim=None):
    """Composite an RGBA foreground body over its unified drop shadow with
    optional rim stroke (drawn last so alpha isn't pre-blended) and tilt."""
    canvas = Image.new("RGBA", canvas_size, (0, 0, 0, 0))
    canvas.alpha_composite(
        shadow_layer(body.width, body.height, radius, blur, alpha),
        (pos[0], pos[1] + shadow_dy),
    )
    canvas.alpha_composite(body, pos)
    if rim is not None:
        ImageDraw.Draw(canvas).rounded_rectangle(
            [pos[0], pos[1], pos[0] + body.width, pos[1] + body.height],
            radius, outline=rim, width=6,
        )
    if tilt:
        canvas = canvas.rotate(tilt, resample=Image.BICUBIC, expand=True)
    return canvas


__all__ = [
    "INDIGO_RGB", "DARK_VIGNETTE_RGB", "SCRIM_RGB", "SHADOW_HEX",
    "DEFAULT_W", "DEFAULT_H",
    "open_asset_rgb", "cache_key", "cover_crop", "grade_image",
    "vignette_image", "scrim_image", "finish_plate_image",
    "build_plate_mob", "make_photo_card",
    "rounded_mask", "shadow_layer", "assemble_rgba",
]
