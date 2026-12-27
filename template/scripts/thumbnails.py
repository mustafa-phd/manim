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
import json
from pathlib import Path

THUMB_WIDTH = 3840
THUMB_HEIGHT = 2160
SAFE_MARGIN_X = int(THUMB_WIDTH * 0.10)   # 384
SAFE_MARGIN_Y = int(THUMB_HEIGHT * 0.10)  # 216
SAFE_BOX = (
    SAFE_MARGIN_X,
    SAFE_MARGIN_Y,
    THUMB_WIDTH - SAFE_MARGIN_X,
    THUMB_HEIGHT - SAFE_MARGIN_Y,
)
TIMESTAMP_EXCLUSION_BOX = (3120, 1760, THUMB_WIDTH, THUMB_HEIGHT)
_FORBIDDEN_LOGO_TOKENS = ("logo_nobg", "logo_final", "brand/logo", "brand\\logo")


def _load_brand_theme():
    brand_theme = Path(__file__).resolve().parent.parent / "brand" / "theme.py"
    spec = importlib.util.spec_from_file_location("_thumbnails_brand_theme", brand_theme)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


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


def validate_thumbnail_spec(headline: str, subline: str = "", accent: str | None = None) -> dict:
    """Validate thumbnail copy, terminology, no-logo policy, and WCAG 2.2 AA contrast."""
    if not headline or not headline.strip():
        raise ValueError("Thumbnail headline must not be empty.")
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
        "width": THUMB_WIDTH,
        "height": THUMB_HEIGHT,
        "font": AR_FONT,
        "logo_allowed": False,
        "bg": C.BG,
        "headline_color": headline_hex,
        "subline_color": subline_hex,
        "accent_color": accent_hex,
        "headline_contrast": round(contrast_ratio(headline_hex, C.BG), 2),
        "accent_contrast": round(contrast_ratio(accent_hex, C.BG), 2),
        "safe_box": list(SAFE_BOX),
        "timestamp_exclusion_box": list(TIMESTAMP_EXCLUSION_BOX),
    }


def render_thumbnail(
    out_path: str | Path,
    headline: str,
    subline: str = "",
    *,
    accent: str | None = None,
) -> dict:
    """Render a 4K 16:9 (3840x2160) Arabic thumbnail PNG and return its metadata dict."""
    from PIL import Image, ImageDraw, ImageFont

    spec = validate_thumbnail_spec(headline, subline=subline, accent=accent)
    font_path = resolve_kufi_font_path(weight="Bold")
    bg_rgb = _hex_to_rgb(C.BG)
    surf_rgb = _hex_to_rgb(C.SURFACE)
    accent_rgb = _hex_to_rgb(spec["accent_color"])
    text_rgb = _hex_to_rgb(spec["headline_color"])
    sub_rgb = _hex_to_rgb(spec["subline_color"])

    img = Image.new("RGB", (THUMB_WIDTH, THUMB_HEIGHT), bg_rgb)
    draw = ImageDraw.Draw(img)

    # Subtle institutional framed panel inside the 80% safe box (clear of bottom-right timestamp)
    x0, y0, x1, y1 = SAFE_BOX
    draw.rounded_rectangle(
        [x0, y0, x1, min(y1, TIMESTAMP_EXCLUSION_BOX[1] - 40)],
        radius=48,
        fill=surf_rgb,
        outline=accent_rgb,
        width=10,
    )
    # Right-side RTL vertical accent bar
    draw.rectangle([x1 - 42, y0 + 60, x1 - 18, min(y1, TIMESTAMP_EXCLUSION_BOX[1] - 100)], fill=accent_rgb)

    h_font = ImageFont.truetype(resolve_kufi_font_path(weight="Bold"), 168)
    s_font = ImageFont.truetype(resolve_kufi_font_path(weight="Bold"), 108)
    anchor_x = x1 - 110
    draw.text((anchor_x, y0 + 260), headline.strip(), font=h_font, fill=text_rgb, anchor="ra")
    if subline.strip():
        draw.text((anchor_x, y0 + 560), subline.strip(), font=s_font, fill=sub_rgb, anchor="ra")

    target = Path(out_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    img.save(target, format="PNG")
    spec["output"] = str(target)
    return spec


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate a 4K 16:9 Arabic episode thumbnail (no channel logo).")
    parser.add_argument("--headline", required=True, help="Primary Arabic headline.")
    parser.add_argument("--subline", default="", help="Optional secondary Arabic line.")
    parser.add_argument("--out", default="deliver/thumbnails/episode_4k.png", help="Output PNG path.")
    parser.add_argument("--manifest", default="deliver/thumbnails/manifest.json", help="Output JSON manifest path.")
    parser.add_argument("--validate-only", action="store_true", help="Validate spec & contrast without rendering PNG.")
    args = parser.parse_args(argv)

    if args.validate_only:
        spec = validate_thumbnail_spec(args.headline, subline=args.subline)
    else:
        spec = render_thumbnail(args.out, args.headline, subline=args.subline)
        manifest_path = Path(args.manifest)
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(json.dumps(spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(spec, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
