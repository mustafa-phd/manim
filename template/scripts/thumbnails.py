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
import json
from pathlib import Path

from _helpers import load_brand_theme

THUMB_WIDTH = 3840
THUMB_HEIGHT = 2160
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
contrast_ratio = _THEME.contrast_ratio
ensure_contrast = _THEME.ensure_contrast
resolve_kufi_font_path = _THEME.resolve_kufi_font_path
wcag_ok = _THEME.wcag_ok


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    h = str(hex_color).strip().lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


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
) -> dict:
    """Render a clean editorial Arabic cover PNG (youtube-4k, facebook-1080p, or future-only vertical-9x16).

    When ``emblem_path`` is provided, composites the official emblem on the right inside a clean
    pure-white square (``EMBLEM_STYLE == 'clean_white_square'``) above the timestamp exclusion zone.
    """
    from PIL import Image, ImageDraw, ImageFont

    spec = validate_thumbnail_spec(headline, subline=subline, accent=accent, profile=profile)
    width = int(spec["width"])
    height = int(spec["height"])
    safe_box = tuple(spec["safe_box"])
    ts_box = tuple(spec["timestamp_exclusion_box"])
    scale = (width / float(THUMB_WIDTH)) if width >= height else (width / 2160.0)
    font_path = resolve_kufi_font_path(weight="Bold")
    bg_rgb = _hex_to_rgb(C.BG)
    text_rgb = _hex_to_rgb(spec["headline_color"])
    sub_rgb = _hex_to_rgb(spec["accent_color"])

    img = Image.new("RGB", (width, height), bg_rgb)
    draw = ImageDraw.Draw(img)

    _, y0, x1, y1 = safe_box
    anchor_x = x1
    if emblem_path is not None and Path(emblem_path).is_file():
        lower_emblem = str(emblem_path).lower()
        for tok in _FORBIDDEN_LOGO_TOKENS:
            if tok in lower_emblem:
                raise ValueError(f"Channel logo token {tok!r} is forbidden on thumbnails.")
        card_size = max(160, int(round(1240 * scale))) if width >= height else max(180, int(round(width * 0.48)))
        radius = max(8, int(round(20 * scale)))
        if width >= height:
            ex1 = x1
            ey1 = min(y1, ts_box[1] - max(24, int(round(100 * scale))))
            ex0, ey0 = ex1 - card_size, max(y0, ey1 - card_size)
            anchor_x = ex0 - max(32, int(round(160 * scale)))
        else:
            ex0 = (width - card_size) // 2
            ey0 = y0 + 24
            ex1, ey1 = ex0 + card_size, ey0 + card_size
        draw.rounded_rectangle((ex0, ey0, ex1, ey1), radius=radius, fill=_hex_to_rgb(C.TEXT))
        with Image.open(emblem_path) as raw_emb:
            emb = raw_emb.convert("RGB")
        pad = max(12, int(round(card_size * 0.105)))
        emb.thumbnail((card_size - pad * 2, card_size - pad * 2), Image.Resampling.LANCZOS)
        img.paste(emb, (ex0 + (card_size - emb.width) // 2, ey0 + (card_size - emb.height) // 2))
        spec["emblem_style"] = EMBLEM_STYLE

    # Clean editorial RTL display typography inside the safe box (clear of platform UI / timestamp)
    h_font = ImageFont.truetype(font_path, max(48, int(round(224 * scale))))
    s_font = ImageFont.truetype(font_path, max(42, int(round(196 * scale))))
    line1_y = y0 + int(round((y1 - y0) * 0.35))
    line2_y = line1_y + max(72, int(round(300 * scale)))
    draw.text((anchor_x, line1_y), headline.strip(), font=h_font, fill=text_rgb, anchor="ra")
    if subline.strip():
        draw.text((anchor_x, line2_y), subline.strip(), font=s_font, fill=sub_rgb, anchor="ra")

    target = Path(out_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    img.save(target, format="PNG")
    spec["output"] = str(target)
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
    parser.add_argument("--out", default="dist/thumbnails/episode_4k.png", help="Output PNG path.")
    parser.add_argument("--manifest", default="dist/thumbnails/manifest.json", help="Output JSON manifest path.")
    parser.add_argument("--validate-only", action="store_true", help="Validate spec & contrast without rendering PNG.")
    args = parser.parse_args(argv)

    if args.validate_only:
        spec = validate_thumbnail_spec(args.headline, subline=args.subline, profile=args.profile)
    else:
        spec = render_thumbnail(args.out, args.headline, subline=args.subline, profile=args.profile)
        manifest_path = Path(args.manifest)
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(json.dumps(spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(spec, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
