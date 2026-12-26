"""Shared building blocks for the ministry video stills/scenes.

Relational layout only: arrange/next_to/align_to/to_corner, no guessed
coords (except the fixed brand corners defined by the shuhra skill).
Simplified 2026-12-27: the dead page()/panel-equalising family, labelled,
dashed_box and subline were removed (no shot imported them; shots build
their own _still/_begin/_end). Public API below is unchanged.
"""
from pathlib import Path

from manim import (BOLD, DOWN, LEFT, RIGHT, UP, FadeIn, ImageMobject,
                   SVGMobject, Text, VGroup)

from arabic_text import ar
from theme import C

ICONS = Path.home() / "workspace/assets/icons/bootstrap"
FA = Path.home() / "workspace/assets/icons/fa_pro/duotone"
BRANDS = Path.home() / "workspace/assets/icons/fa_pro/brands"
LOGO = Path(__file__).parent.parent / "assets/logo_trim.png"

GOLD, TEAL, CORAL = "#F0B429", "#2DD4BF", "#FB7185"
VIOLET, GREEN, SKY, CLAY = "#A78BFA", "#4ADE80", "#56B4E9", "#D08C60"
# Contrasting secondary tone for each primary (free colour, two degrees).
SECONDARY = {GOLD: CORAL, CORAL: GOLD, TEAL: SKY, SKY: VIOLET,
             VIOLET: TEAL, GREEN: GOLD, CLAY: GOLD}
BRAND_MAP = {"facebook": "facebook", "youtube": "youtube",
             "instagram": "instagram", "tiktok": "tiktok"}

# Bootstrap name -> Font Awesome duotone equivalent. Mustafa rejected flat
# single-colour icons (2026-12-18): saturated primary + contrasting layer.
FA_MAP = {
    "arrow-left": "arrow-left", "arrow-right": "arrow-right", "arrow-down": "arrow-down",
    "arrow-left-right": "arrow-left-arrow-right", "arrow-up-circle-fill": "circle-arrow-up", "graph-down-arrow": "arrow-trend-down",
    "file-earmark-text-fill": "file-lines", "file-earmark-text": "file-lines", "file-earmark-x-fill": "file-circle-xmark",
    "file-earmark-check-fill": "file-circle-check", "journal-text": "book-open", "clipboard-data-fill": "clipboard-list",
    "clipboard-check-fill": "clipboard-check", "list-check": "list-check", "copy": "copy",
    "folder-fill": "folder-open", "building-fill": "building", "building-x": "building-circle-xmark",
    "building-add": "building-circle-check", "building-fill-add": "building-circle-check", "building-fill-gear": "building-shield",
    "bank": "landmark", "bank2": "building-columns", "house-lock-fill": "house-lock",
    "door-open-fill": "door-open", "shop": "shop", "shop-window": "store",
    "cart-fill": "cart-shopping", "truck": "truck", "people-fill": "users",
    "person-fill": "user", "person-check-fill": "user-check", "person-x-fill": "user-xmark",
    "person-fill-gear": "user-gear", "person-badge-fill": "id-card", "person-workspace": "user",
    "person-fill-exclamation": "circle-exclamation", "phone": "mobile-screen", "phone-fill": "mobile-screen-button",
    "phone-vibrate-fill": "mobile-screen", "tablet-fill": "tablet-screen-button", "display-fill": "display",
    "cpu-fill": "microchip", "router-fill": "router", "wifi": "wifi",
    "broadcast": "tower-broadcast", "cloud-fill": "cloud", "cloud-check-fill": "cloud-check",
    "database-fill": "database", "hdd-stack-fill": "server", "hdd-rack-fill": "server",
    "grid-3x3-gap-fill": "grid-2", "diagram-3-fill": "diagram-project", "diagram-2-fill": "sitemap",
    "link-45deg": "link", "intersect": "object-intersect", "funnel-fill": "filter",
    "gear-fill": "gear", "shield-fill": "shield-halved", "shield-lock-fill": "shield-halved",
    "shield-slash-fill": "shield-slash", "shield-fill-exclamation": "shield-exclamation", "eye-fill": "eye",
    "eye-slash-fill": "eye-slash", "search": "magnifying-glass", "bell-fill": "bell",
    "calendar-fill": "calendar-day", "calendar-check-fill": "calendar-check", "calendar-x-fill": "calendar-xmark",
    "calendar-event-fill": "calendar-days", "clock-history": "clock-rotate-left", "hourglass-split": "hourglass-half",
    "calculator-fill": "calculator", "receipt": "receipt", "cash-stack": "money-bill-wave",
    "cash-coin": "coins", "wallet-fill": "wallet", "piggy-bank-fill": "piggy-bank",
    "credit-card-fill": "credit-card", "credit-card-2-front-fill": "credit-card", "globe2": "globe",
    "globe-americas-fill": "earth-americas", "geo-alt-fill": "location-dot", "megaphone-fill": "megaphone",
    "newspaper": "newspaper", "lightbulb-fill": "lightbulb", "mortarboard-fill": "graduation-cap",
    "beaker-fill": "flask-vial", "palette-fill": "palette", "pencil-fill": "pencil",
    "scissors": "scissors", "briefcase-fill": "briefcase", "box-seam-fill": "box",
    "chat-dots-fill": "message", "chat-quote-fill": "quote-left", "sunrise-fill": "sun",
    "snow": "snowflake", "droplet-fill": "droplet", "lightning-charge-fill": "bolt",
    "fuel-pump-fill": "gas-pump", "x-circle-fill": "circle-xmark", "check-circle-fill": "circle-check",
    "question-circle-fill": "circle-question", "patch-question-fill": "circle-question", "patch-check-fill": "badge-check",
    "exclamation-triangle-fill": "triangle-exclamation", "exclamation-circle-fill": "circle-exclamation", "ban-fill": "ban",
    "play-circle-fill": "circle-play", "circle-fill": "circle",
}

def _flatten(mob):
    if not mob.submobjects:
        return [mob]
    return [leaf for sub in mob.submobjects for leaf in _flatten(sub)]

def _svg(path, color, height, secondary=None):
    mob = SVGMobject(str(path))
    layers = _flatten(mob)
    for i, layer in enumerate(layers):
        if secondary is not None and i == 0 and len(layers) >= 2:
            layer.set_fill(secondary, opacity=0.55).set_stroke(width=0)
        else:
            layer.set_fill(color, opacity=1).set_stroke(width=0)
    mob.set_height(height)
    return mob

def icon(name, color, height=0.8):
    """Two-tone duotone icon; layered Bootstrap glyph only as fallback,
    so nothing renders flat."""
    secondary = SECONDARY.get(color, GOLD)
    fa_name = FA_MAP.get(name)
    if fa_name and (FA / f"{fa_name}.svg").exists():
        return _svg(FA / f"{fa_name}.svg", color, height, secondary)
    if name in BRAND_MAP and (BRANDS / f"{BRAND_MAP[name]}.svg").exists():
        return _svg(BRANDS / f"{BRAND_MAP[name]}.svg", color, height)
    back = SVGMobject(str(ICONS / f"{name}.svg"))
    back.set_fill(secondary, opacity=0.55).set_stroke(width=0)
    back.set_height(height)
    front = SVGMobject(str(ICONS / f"{name}.svg"))
    front.set_fill(color, opacity=1).set_stroke(width=0)
    front.set_height(height * 0.88)
    front.move_to(back.get_center())
    return VGroup(back, front)

def num(text, size=44, color=C.TEXT):
    # "%94" -> "٪94": the percent sign renders LEFT of the digits.
    return Text(text.replace("%", "٪"), font="Noto Kufi Arabic",
                weight=BOLD, font_size=size, color=color)

def headline(text, size=52, color=C.TEXT, max_width=11.6):
    mob = ar(text, size=size, color=color)
    if mob.width > max_width:
        mob.scale(max_width / mob.width)
    return mob

def header(chip_text=None):
    """Logo top-left only (section chip + sources footer removed
    2026-12-18; chip_text accepted and ignored for compatibility)."""
    logo = ImageMobject(str(LOGO))
    logo.set_width(1.32).to_corner(UP + LEFT, buff=0.28)  # aspect kept
    logo.set_z_index(1000)
    return logo

def ensure_logo(scene):
    """One persistent logo, always frontmost, never faded: added once,
    re-fronted after every transition so plates cannot cover it."""
    logo = getattr(scene, "_logo_mob", None)
    if logo is None:
        logo = header()
        scene._logo_mob, scene._logo_on = logo, True
        scene.add(logo)
    else:
        if logo not in scene.mobjects:
            scene.add(logo)
        scene.bring_to_front(logo)
    return logo

def crossfade_plate(scene, plate, run_time=0.55):
    """Image-to-image dissolve, never through black, no word dimmed:
    previous elements leave instantly at full brightness, only the
    previous plate stays opaque underneath while the new plate fades
    in over it, then it is removed for real. First shot: full opacity."""
    ensure_logo(scene)
    prev = getattr(scene, "_prev_shot_group", None)
    if prev is None:
        scene.add(plate)
    else:
        parts = list(prev.submobjects)  # parts[0] is the plate
        for m in parts[1:]:
            scene.remove(*m.get_family())
        scene.play(FadeIn(plate), run_time=run_time)
        scene.remove(*parts[0].get_family())
        scene._prev_shot_group = None
    ensure_logo(scene)

def store_shot(scene, group):
    """Keep the settled shot on screen; the next shot crossfades from it."""
    scene._prev_shot_group = group
    ensure_logo(scene)

def rtl_row(*items, buff=0.5, aligned_edge=None):
    """Row read right-to-left: first item lands rightmost."""
    kw = {"aligned_edge": aligned_edge} if aligned_edge is not None else {}
    return VGroup(*reversed(items)).arrange(RIGHT, buff=buff, **kw)
