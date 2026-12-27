#!/usr/bin/env python3
"""4K 16:9 (3840x2160) Arabic Thumbnail Generator for scaffolded studio episodes.

Enforces studio thumbnail standards programmatically:
  - Exact 4K 16:9 resolution: 3840x2160
  - Dark indigo base (``C.BG``) with radial institutional studio gradient (zero raw hex literals)
  - Strict ``Noto Kufi Arabic`` Bold typography (via ``brand/theme.py`` ``resolve_kufi_font_path``)
  - Strictly NO channel logo on thumbnails
  - Programmatic WCAG 2.2 AA contrast verification via ``brand/theme.py``
  - 10% safe margins (80% content zone) and bottom-right YouTube timestamp exclusion zone clear
"""
from __future__ import annotations

import argparse
import importlib.util
import io
import json
import os
import sys
import tempfile
from pathlib import Path
from types import ModuleType

if __name__ == "__main__" and __package__ in (None, ""):
    _repo_root = str(Path(__file__).resolve().parent.parent.parent)
    if _repo_root not in sys.path:
        sys.path.insert(0, _repo_root)


def load_brand_theme(
    template_root: str | Path | None = None,
    *,
    module_name: str = "_template_brand_theme",
) -> ModuleType:
    """Load ``template/brand/theme.py`` directly by file path without mutating ``sys.path``."""
    root = Path(template_root) if template_root is not None else Path(__file__).resolve().parent.parent
    brand_theme = root / "brand" / "theme.py"
    spec = importlib.util.spec_from_file_location(module_name, brand_theme)
    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to load template brand theme from {brand_theme}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

THUMB_WIDTH = 3840
THUMB_HEIGHT = 2160
YOUTUBE_MAX_UPLOAD_BYTES = 2_000_000
COVER_PROFILES: dict[str, tuple[int, int]] = {
    "youtube-4k": (3840, 2160),
    "facebook-1080p": (1920, 1080),
    "vertical-9x16": (1080, 1920),  # Future episodes only
}
DEFAULT_COVER_PROFILE = "youtube-4k"
SAFE_MARGIN_X = int(THUMB_WIDTH * 0.10)   # 384
SAFE_MARGIN_Y = int(THUMB_HEIGHT * 0.10)  # 216
SAFE_BOX = (
    SAFE_MARGIN_X,
    SAFE_MARGIN_Y,
    THUMB_WIDTH - SAFE_MARGIN_X,
    THUMB_HEIGHT - SAFE_MARGIN_Y,
)
TIMESTAMP_EXCLUSION_BOX = (3120, 1760, THUMB_WIDTH, THUMB_HEIGHT)
MAX_HEADLINE_WORDS_PER_LINE = 4
EMBLEM_STYLE = "clean_white_square"
_FORBIDDEN_LOGO_TOKENS = ("logo_nobg", "logo_final", "brand/logo", "brand\\logo")


def _compute_profile_boxes(profile: str) -> tuple[int, int, tuple[int, int, int, int], tuple[int, int, int, int]]:
    if profile not in COVER_PROFILES:
        raise ValueError(
            f"Unknown cover profile {profile!r}; expected one of {tuple(COVER_PROFILES.keys())}."
        )
    w, h = COVER_PROFILES[profile]
    if profile == "vertical-9x16" or h > w:
        mx = int(w * 0.10)
        safe = (mx, int(h * 0.15), w - mx, h - int(h * 0.35))
        ts = (0, h - int(h * 0.35), w, h)
    else:
        mx, my = int(w * 0.10), int(h * 0.10)
        safe = (mx, my, w - mx, h - my)
        ts = (int(round(w * 3120.0 / THUMB_WIDTH)), int(round(h * 1760.0 / THUMB_HEIGHT)), w, h)
    return w, h, safe, ts


def _load_brand_theme():
    return load_brand_theme(
        Path(__file__).resolve().parent.parent,
        module_name="_thumbnails_brand_theme",
    )


_THEME = _load_brand_theme()
C = _THEME.C
AR_FONT = _THEME.AR_FONT
_lin = _THEME._lin
contrast_ratio = _THEME.contrast_ratio
ensure_contrast = _THEME.ensure_contrast
resolve_kufi_font_path = _THEME.resolve_kufi_font_path
wcag_ok = _THEME.wcag_ok


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    h = str(hex_color).strip().lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _rgb_luminance(rgb: tuple[float, float, float]) -> float:
    r, g, b = rgb
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def _rgb_contrast_ratio(
    fg_rgb: tuple[float, float, float],
    bg_rgb: tuple[float, float, float],
) -> float:
    l1 = _rgb_luminance(fg_rgb)
    l2 = _rgb_luminance(bg_rgb)
    hi, lo = (l1, l2) if l1 >= l2 else (l2, l1)
    return (hi + 0.05) / (lo + 0.05)


def _rtl_text_kwargs(features_mod=None) -> tuple[dict[str, str], str]:
    """Return Pillow RTL text kwargs when libraqm is available, with graceful fallback."""
    if features_mod is None:
        try:
            from PIL import features as features_mod
        except ImportError:
            return {}, "fallback"
    try:
        has_raqm = bool(features_mod.check("raqm"))
    except Exception:
        has_raqm = False
    if has_raqm:
        return {"direction": "rtl", "language": "ar"}, "raqm"
    return {}, "fallback"


def measure_region_contrast(
    canvas,
    bbox: tuple[int, int, int, int],
    fg_hex: str,
) -> float:
    """Measure pixel-level WCAG 2.2 contrast of ``fg_hex`` against rendered pixels in ``bbox``."""
    x0 = max(0, int(bbox[0]))
    y0 = max(0, int(bbox[1]))
    x1 = min(int(canvas.width), int(bbox[2]))
    y1 = min(int(canvas.height), int(bbox[3]))
    if x1 <= x0 or y1 <= y0:
        raise ValueError(f"Empty bounding box for contrast measurement: {bbox}")

    crop = canvas.crop((x0, y0, x1, y1)).convert("RGB")
    if crop.width > 160 or crop.height > 160:
        crop.thumbnail((160, 160))
    pixels = list(crop.getdata())
    if not pixels:
        raise ValueError(f"No pixels available for contrast measurement in {bbox}")

    n = float(len(pixels))
    mean_rgb = (
        sum(p[0] for p in pixels) / n,
        sum(p[1] for p in pixels) / n,
        sum(p[2] for p in pixels) / n,
    )
    by_luma = sorted(pixels, key=lambda p: 0.2126 * p[0] + 0.7152 * p[1] + 0.0722 * p[2])
    p10_rgb = by_luma[int((len(by_luma) - 1) * 0.10)]
    p90_rgb = by_luma[int((len(by_luma) - 1) * 0.90)]
    fg_rgb = _hex_to_rgb(fg_hex)
    return min(
        _rgb_contrast_ratio(fg_rgb, mean_rgb),
        _rgb_contrast_ratio(fg_rgb, p10_rgb),
        _rgb_contrast_ratio(fg_rgb, p90_rgb),
    )


def default_youtube_upload_path(png_path: str | Path) -> Path:
    """Return the canonical ``*_youtube_upload.jpg`` sibling path for a 4K PNG master."""
    p = Path(png_path)
    return p.with_name(f"{p.stem}_youtube_upload.jpg")


def _encode_progressive_jpeg_bytes(img, *, quality: int, subsampling: int) -> bytes:
    buf = io.BytesIO()
    img.save(
        buf,
        format="JPEG",
        quality=int(quality),
        optimize=True,
        progressive=True,
        subsampling=subsampling,
    )
    return buf.getvalue()


def _atomic_write_bytes(dest: Path, data: bytes) -> int:
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(dest.parent), prefix=f".{dest.name}.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        os.replace(tmp_path, dest)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise
    return len(data)


def export_youtube_upload_jpeg(
    img,
    dest: str | Path,
    *,
    max_bytes: int = YOUTUBE_MAX_UPLOAD_BYTES,
    min_quality: int = 60,
    max_quality: int = 95,
) -> dict[str, object]:
    """Export an upload-ready progressive JPEG strictly ``<= max_bytes`` (YouTube Studio 2 MB limit)."""
    from PIL import Image

    if max_bytes <= 0:
        raise ValueError(f"max_bytes must be positive, got {max_bytes}")
    rgb = img if img.mode == "RGB" else img.convert("RGB")
    candidates = [rgb]
    if rgb.width > 1920 or rgb.height > 1080:
        candidates.append(rgb.resize((1920, 1080), Image.Resampling.LANCZOS))

    best_bytes: bytes | None = None
    best_quality = min_quality
    out_w, out_h = rgb.size

    for candidate in candidates:
        for subsampling, q_lo, q_hi in (
            (0, min_quality, max_quality),
            (2, min_quality, max_quality),
            (2, 20, max(20, min_quality - 1)),
        ):
            if q_lo > q_hi:
                continue
            lo, hi = q_lo, q_hi
            found_bytes: bytes | None = None
            found_q = q_lo
            while lo <= hi:
                mid = (lo + hi) // 2
                data = _encode_progressive_jpeg_bytes(candidate, quality=mid, subsampling=subsampling)
                if len(data) <= max_bytes:
                    found_bytes = data
                    found_q = mid
                    lo = mid + 1
                else:
                    hi = mid - 1
            if found_bytes is not None:
                best_bytes = found_bytes
                best_quality = found_q
                out_w, out_h = candidate.size
                break
        if best_bytes is not None:
            break

    if best_bytes is None:
        raise ValueError(f"Unable to encode YouTube upload JPEG within max_bytes={max_bytes}.")

    dest_path = Path(dest)
    written = _atomic_write_bytes(dest_path, best_bytes)
    return {
        "youtube_upload_path": str(dest_path),
        "youtube_upload_bytes": written,
        "youtube_upload_quality": int(best_quality),
        "youtube_upload_format": "JPEG",
        "youtube_upload_progressive": True,
        "youtube_upload_width": int(out_w),
        "youtube_upload_height": int(out_h),
        "youtube_upload_max_bytes": int(max_bytes),
    }


def _compute_emblem_box(
    width: int,
    height: int,
    safe_box: tuple[int, int, int, int],
    ts_box: tuple[int, int, int, int],
    scale: float,
) -> tuple[tuple[int, int, int, int], int, int]:
    """Compute a square emblem card strictly clear of ``ts_box`` (``ey1 <= ts_box[1] - margin``)."""
    _, y0, x1, y1 = safe_box
    if width >= height:
        margin = max(24, int(round(100 * scale)))
        card_size = max(160, int(round(1240 * scale)))
        ex1 = x1
        ey1 = min(y1, ts_box[1] - margin)
        actual_size = min(card_size, max(80, ey1 - y0))
        ex0 = ex1 - actual_size
        ey0 = ey1 - actual_size
        anchor_x = ex0 - max(32, int(round(160 * scale)))
    else:
        margin = max(24, int(round(48 * scale)))
        card_size = max(180, int(round(width * 0.48)))
        ey0 = y0 + 24
        max_ey1 = ts_box[1] - margin
        actual_size = min(card_size, max(80, max_ey1 - ey0))
        ex0 = (width - actual_size) // 2
        ex1 = ex0 + actual_size
        ey1 = ey0 + actual_size
        anchor_x = x1
    if ey1 > ts_box[1] - margin:
        raise ValueError(
            f"Emblem card bottom {ey1} overlaps timestamp exclusion zone {ts_box[1]} (margin={margin})."
        )
    return (ex0, ey0, ex1, ey1), anchor_x, margin


def _fit_font_to_width(
    draw,
    text: str,
    max_size: int,
    min_size: int,
    max_width: int,
    rtl_kwargs: dict[str, str],
    *,
    weight: str = "Bold",
):
    """Load Noto Kufi Arabic at ``max_size``, scaling down cleanly if ``text`` exceeds ``max_width``."""
    from PIL import ImageFont

    size = max(min_size, int(max_size))
    font = ImageFont.truetype(resolve_kufi_font_path(weight=weight), size)
    if max_width <= 0 or not text:
        return font
    bbox = draw.textbbox((0, 0), text, font=font, **rtl_kwargs)
    text_w = bbox[2] - bbox[0]
    if text_w > max_width and text_w > 0:
        scaled = max(min_size, int(size * (max_width / float(text_w)) * 0.96))
        font = ImageFont.truetype(resolve_kufi_font_path(weight=weight), scaled)
        while scaled > min_size:
            bbox = draw.textbbox((0, 0), text, font=font, **rtl_kwargs)
            if (bbox[2] - bbox[0]) <= max_width:
                break
            scaled = max(min_size, scaled - 4)
            font = ImageFont.truetype(resolve_kufi_font_path(weight=weight), scaled)
    return font


def validate_thumbnail_spec(
    headline: str,
    subline: str = "",
    accent: str | None = None,
    *,
    profile: str = DEFAULT_COVER_PROFILE,
) -> dict:
    """Validate thumbnail copy, word budget (<= 4 words/line), terminology, no-logo policy, and WCAG 2.2 AA."""
    width, height, safe_box, ts_box = _compute_profile_boxes(profile)
    if not headline or not headline.strip():
        raise ValueError("Thumbnail headline must not be empty.")
    if len(headline.strip().split()) > MAX_HEADLINE_WORDS_PER_LINE:
        raise ValueError(
            f"Thumbnail headline exceeds {MAX_HEADLINE_WORDS_PER_LINE} words: {headline!r}"
        )
    if subline.strip() and len(subline.strip().split()) > MAX_HEADLINE_WORDS_PER_LINE:
        raise ValueError(
            f"Thumbnail subline exceeds {MAX_HEADLINE_WORDS_PER_LINE} words: {subline!r}"
        )
    combined = f"{headline} {subline}"
    if "غوغل" in combined:
        raise ValueError("Use 'كوكل' (never 'غوغل') in Arabic thumbnail copy.")
    lower_combined = combined.lower()
    for tok in _FORBIDDEN_LOGO_TOKENS:
        if tok in lower_combined:
            raise ValueError(f"Channel logo token {tok!r} is forbidden on thumbnails.")

    accent_hex = ensure_contrast(accent or C.GOLD, C.BG, large=False)
    headline_hex = ensure_contrast(C.TEXT, C.BG, large=False)
    subline_hex = ensure_contrast(C.CREAM, C.BG, large=False)
    return {
        "profile": profile,
        "width": width,
        "height": height,
        "aspect_ratio": "9:16" if height > width else "16:9",
        "font": AR_FONT,
        "logo_allowed": False,
        "divider_lines": 0,
        "bg": C.BG,
        "headline_color": headline_hex,
        "subline_color": subline_hex,
        "accent_color": accent_hex,
        "headline_contrast": round(contrast_ratio(headline_hex, C.BG), 2),
        "accent_contrast": round(contrast_ratio(accent_hex, C.BG), 2),
        "safe_box": list(safe_box),
        "timestamp_exclusion_box": list(ts_box),
    }


def render_thumbnail(
    out_path: str | Path,
    headline: str,
    subline: str = "",
    *,
    accent: str | None = None,
    profile: str = DEFAULT_COVER_PROFILE,
    emblem_path: str | Path | None = None,
    youtube_upload_out: str | Path | None = None,
    export_youtube_jpeg: bool | None = None,
) -> dict:
    """Render a clean editorial Arabic cover PNG (youtube-4k, facebook-1080p, or future-only vertical-9x16).

    When ``emblem_path`` is provided, composites the official emblem on the right inside a clean
    pure-white square (``EMBLEM_STYLE == 'clean_white_square'``) strictly above the timestamp
    exclusion zone. For ``youtube-4k`` (or when ``youtube_upload_out`` is set), also exports a
    ``<= 2 MB`` progressive JPEG upload copy (``*_youtube_upload.jpg``).
    """
    from PIL import Image, ImageDraw

    spec = validate_thumbnail_spec(headline, subline=subline, accent=accent, profile=profile)
    width = int(spec["width"])
    height = int(spec["height"])
    safe_box = tuple(spec["safe_box"])
    ts_box = tuple(spec["timestamp_exclusion_box"])
    scale = (width / float(THUMB_WIDTH)) if width >= height else (width / 2160.0)
    bg_rgb = _hex_to_rgb(C.BG)
    text_rgb = _hex_to_rgb(spec["headline_color"])
    sub_rgb = _hex_to_rgb(spec["accent_color"])

    img = Image.new("RGB", (width, height), bg_rgb)
    draw = ImageDraw.Draw(img)
    rtl_kwargs, rtl_shaping = _rtl_text_kwargs()
    spec["rtl_shaping"] = rtl_shaping
    pixel_contrast: dict[str, float] = {}

    _, y0, x1, y1 = safe_box
    anchor_x = x1
    if emblem_path is not None and Path(emblem_path).is_file():
        lower_emblem = str(emblem_path).lower()
        for tok in _FORBIDDEN_LOGO_TOKENS:
            if tok in lower_emblem:
                raise ValueError(f"Channel logo token {tok!r} is forbidden on thumbnails.")
        (ex0, ey0, ex1, ey1), anchor_x, ts_margin = _compute_emblem_box(
            width, height, safe_box, ts_box, scale
        )
        card_size = ex1 - ex0
        radius = max(8, int(round(20 * scale)))
        emblem_ratio = measure_region_contrast(img, (ex0, ey0, ex1, ey1), C.TEXT)
        if emblem_ratio < 3.0:
            raise ValueError(
                f"WCAG 2.2 SC 1.4.11 contrast failure on emblem card: {emblem_ratio:.2f}:1 < 3.0:1."
            )
        pixel_contrast["emblem_card"] = round(emblem_ratio, 2)
        draw.rounded_rectangle((ex0, ey0, ex1, ey1), radius=radius, fill=_hex_to_rgb(C.TEXT))
        with Image.open(emblem_path) as raw_emb:
            emb = raw_emb.convert("RGB")
        pad = max(12, int(round(card_size * 0.105)))
        emb.thumbnail((card_size - pad * 2, card_size - pad * 2), Image.Resampling.LANCZOS)
        img.paste(emb, (ex0 + (card_size - emb.width) // 2, ey0 + (card_size - emb.height) // 2))
        spec["emblem_style"] = EMBLEM_STYLE
        spec["emblem_box"] = [ex0, ey0, ex1, ey1]
        spec["emblem_clears_timestamp_box"] = bool(ey1 <= ts_box[1] - ts_margin)

    # Clean editorial RTL display typography inside the safe box (clear of platform UI / timestamp)
    x0 = safe_box[0]
    max_text_width = max(120, anchor_x - x0)
    headline_clean = headline.strip()
    subline_clean = subline.strip()
    h_font = _fit_font_to_width(
        draw,
        headline_clean,
        max(48, int(round(224 * scale))),
        48,
        max_text_width,
        rtl_kwargs,
    )
    s_font = _fit_font_to_width(
        draw,
        subline_clean,
        max(42, int(round(196 * scale))),
        42,
        max_text_width,
        rtl_kwargs,
    )
    line1_y = y0 + int(round((y1 - y0) * 0.35))
    line2_y = line1_y + max(72, int(round(300 * scale)))

    h_bbox = draw.textbbox((anchor_x, line1_y), headline_clean, font=h_font, anchor="ra", **rtl_kwargs)
    h_contrast = measure_region_contrast(img, h_bbox, spec["headline_color"])
    if h_contrast < 4.5:
        raise ValueError(
            f"WCAG 2.2 SC 1.4.3 contrast failure on thumbnail headline: {h_contrast:.2f}:1 < 4.5:1."
        )
    pixel_contrast["headline"] = round(h_contrast, 2)
    draw.text((anchor_x, line1_y), headline_clean, font=h_font, fill=text_rgb, anchor="ra", **rtl_kwargs)

    if subline_clean:
        s_bbox = draw.textbbox((anchor_x, line2_y), subline_clean, font=s_font, anchor="ra", **rtl_kwargs)
        s_contrast = measure_region_contrast(img, s_bbox, spec["accent_color"])
        if s_contrast < 4.5:
            raise ValueError(
                f"WCAG 2.2 SC 1.4.3 contrast failure on thumbnail subline: {s_contrast:.2f}:1 < 4.5:1."
            )
        pixel_contrast["subline"] = round(s_contrast, 2)
        draw.text((anchor_x, line2_y), subline_clean, font=s_font, fill=sub_rgb, anchor="ra", **rtl_kwargs)

    spec["pixel_contrast"] = pixel_contrast

    target = Path(out_path)
    if target.name.lower().startswith("cover") and target.parent.name != "thumbnails":
        raise ValueError(
            f"Episode covers must live inside thumbnails/, never at episode root: {target}"
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    img.save(target, format="PNG")
    spec["output"] = str(target)

    should_export_jpeg = (
        export_youtube_jpeg
        if export_youtube_jpeg is not None
        else (profile == "youtube-4k" or youtube_upload_out is not None)
    )
    if should_export_jpeg:
        jpeg_target = Path(youtube_upload_out) if youtube_upload_out is not None else default_youtube_upload_path(target)
        spec.update(export_youtube_upload_jpeg(img, jpeg_target))

    return spec


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate an editorial Arabic episode cover (no channel logo).")
    parser.add_argument("--headline", required=True, help="Primary Arabic headline.")
    parser.add_argument("--subline", default="", help="Optional secondary Arabic line.")
    parser.add_argument(
        "--profile",
        default=DEFAULT_COVER_PROFILE,
        choices=tuple(COVER_PROFILES.keys()),
        help="Target platform cover profile (youtube-4k, facebook-1080p, or future-only vertical-9x16).",
    )
    parser.add_argument("--emblem", default=None, help="Optional official emblem image path.")
    parser.add_argument("--out", default="thumbnails/episode_4k.png", help="Output PNG path.")
    parser.add_argument(
        "--youtube-upload-out",
        default=None,
        help="Optional <= 2 MB progressive JPEG YouTube upload path (defaults to *_youtube_upload.jpg for youtube-4k).",
    )
    parser.add_argument("--manifest", default="thumbnails/manifest.json", help="Output JSON manifest path.")
    parser.add_argument("--validate-only", action="store_true", help="Validate spec & contrast without rendering PNG.")
    args = parser.parse_args(argv)

    if args.validate_only:
        spec = validate_thumbnail_spec(args.headline, subline=args.subline, profile=args.profile)
    else:
        spec = render_thumbnail(
            args.out,
            args.headline,
            subline=args.subline,
            profile=args.profile,
            emblem_path=args.emblem,
            youtube_upload_out=args.youtube_upload_out,
        )
        manifest_path = Path(args.manifest)
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(json.dumps(spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(spec, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
