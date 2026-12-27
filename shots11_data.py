"""Chapter 11 (S87-S92, sensitive data) — institutional data protection choreography."""

from manim import DOWN, RIGHT, UP, Circle, DashedLine, Group, ImageMobject, Line, Rectangle, RoundedRectangle, Scene, VGroup
from PIL import Image, ImageDraw, ImageFilter

from common import (CORAL, GOLD, SKY, TEAL, VIOLET, badge_clear, fit,
                    frame_3d_safe, headline, icon, institutional_plaque_3d,
                    label_plate, load_icon, num, qmark, reveal_text, rtl_row,
                    transition_plate)
from components.shot_helpers import (CH11_PLATES, H, W, cine_linear as cine,
                                     shot_big as big, shot_bignum as bignum)
from theme import C, ensure_contrast


def _hex_rgb(hex_color):
    """Convert a #RRGGBB theme token to an (R, G, B) tuple for PIL rendering."""
    h = str(hex_color).strip().lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

CREAM = C.CREAM
SHADOW = C.SHADOW
PLATES = CH11_PLATES.cache_dir
_transition = transition_plate
_reveal_text = reveal_text
_cover = CH11_PLATES.cover
_finish = CH11_PLATES.finish
_grade = CH11_PLATES.grade
_open = CH11_PLATES.open
glow = CH11_PLATES.glow_mob
photo_card = CH11_PLATES.photo_card_framed


def _plate_mob(img, key):
    return CH11_PLATES.mob(img, f"{key}.jpg", quality=93, z_index=-10)


def plate(name, darken=0.55, tint=0.35, scrims=(("bottom", 0.9, 0.55), ("top", 0.6, 0.38)),
          focal=(0.5, 0.5), sat=1.15, blur=0, zoom=1.0):
    return CH11_PLATES.plate(name, darken=darken, tint=tint, focus=focal, sat=sat,
                             scrims=scrims, zoom=zoom, blur=blur, z_index=-10)


def side_plate(name, side="right", frac=0.58, darken=0.72, tint=0.3, focal=(0.5, 0.5), blur=0):
    return CH11_PLATES.bleed(name, side=side, frac=frac, darken=darken, tint=tint,
                             focus=focal, blur=blur, z_index=-10)


# ================================================================ chapter 11
class S87SensitiveTransfer(Scene):
    """Three sensitive streams over a real data-centre corridor; no
    connector lines, no orbs. helium5-C: قرار 590 deleted (cut
    context here); the beat lands on «خصوصاً ويا تطبيق موحّد»
    (script: خصوصاً إذا ارتبطت بتطبيق موحد)."""
    def construct(self):
        # helium13-E: repeated server corridor retired --
        # real document files (CC BY-SA 2.0, SOURCES-ch11_14)
        p = plate("s87_sensitive_geo_cyber_transfer.jpg", darken=0.40, tint=0.44, blur=2,
                  scrims=(("top", 0.88, 0.42), ("bottom", 0.9, 0.5)))
        nodes = []
        for title_txt, ic_name, color, x in (
            ("جغرافية", "geo-alt-fill", TEAL, 3.85),
            ("سيبرانية", "shield-lock-fill", SKY, 0.0),
            ("بيانات مواطنين", "people-fill", GOLD, -3.85),
        ):
            plaque_3d = institutional_plaque_3d(
                title_txt,
                icon_name=ic_name,
                width=3.35,
                height=2.35,
                depth=0.34,
                accent=color,
                title_size=44,
                tilt_deg=(10, -10),
            )
            frame_3d_safe(plaque_3d)
            plaque_3d.move_to([x, 0.55, 0])
            nodes.append(plaque_3d)
        geo, cyber, citizens = nodes
        decree = rtl_row(
            load_icon("phone-fill", pack="bootstrap", color=CORAL, height=0.85),
            big("خصوصا ويا تطبيق موحد", size=66, color=CORAL),
            buff=0.36,
        )
        fit(decree, 10.2).move_to([0, -2.52, 0])
        decree = label_plate(decree, CORAL, pad_x=0.5, pad_y=0.24)
        cine(self, p, headline("بيانات حساسة", size=72),
             [(geo, "grow"), (cyber, "grow"), (citizens, "grow"),
              (decree, "rise")])



class S88FearNotTransfer(Scene):
    """Helium4-D: sectoral controls are THIS shot's beat; the
    absent general law is one smaller line, so S91 (no published
    law / no regulator) and S92 (no date) do not repeat it."""
    def construct(self):
        p = plate("padlock.jpg", darken=0.74, tint=0.22, zoom=1.5,
                  focal=(0.36, 0.52),
                  scrims=(("top", 0.85, 0.4), ("bottom", 0.88, 0.5),
                          ("left", 0.8, 0.55)))
        hero = big("ضوابط قطاعية بس", size=92, color=TEAL)
        fit(hero, 5.9).move_to([-3.3, -1.35, 0])
        sub = big("بلا قانون حماية عام", size=56, color=CORAL)
        fit(sub, 5.9).next_to(hero, DOWN, buff=0.42).align_to(hero, RIGHT)
        cine(self, p, headline("مو النقل… الحماية", size=64),
             [(hero, "write"), (sub, "rise")])


class S89WhoSeesData(Scene):
    """Dec25: camera alone as hero left; three questions, no icons,
    clean indigo space right, nothing bitten by the camera."""
    def construct(self):
        p = side_plate("cctv.jpg", side="left", frac=0.5,
                       darken=0.82, tint=0.26)
        rows = [big(t, size=54, color=CREAM) for t in
                ("منو يطلع عليها؟", "ليش يطلع عليها؟",
                 "محاسبة عند التسرب؟")]
        group = VGroup(*rows).arrange(DOWN, buff=0.95, aligned_edge=RIGHT)
        fit(group, 6.1).move_to([2.85, -0.65, 0])
        cine(self, p, headline("منو يحمي بياناتنا؟", size=64),
             [(r, "rise") for r in rows])


def _s90_screen():
    """fix6 S90: a realistic «عراق باس» app screen — named documents
    only, no dots, no button, no generic bars."""
    from arabic_text import load_kufi_pil_font
    ui = Image.new("RGB", (720, 1280), (14, 4, 40))
    d = ImageDraw.Draw(ui, "RGBA")
    for y in range(1280):
        t = y / 1280
        d.line([0, y, 720, y], fill=(int(18 - 8 * t), int(6 + 26 * t),
                                     int(48 - 6 * t)))
    # app bar: shield tile at the right (RTL start), name beside it
    teal_rgb = _hex_rgb(C.TEAL)
    shield_ink = _hex_rgb(ensure_contrast(C.INK, C.TEAL))
    d.rounded_rectangle([528, 58, 656, 186], 34, fill=teal_rgb)
    cx, cy = 592, 122
    d.polygon([(cx - 34, cy - 42), (cx + 34, cy - 42), (cx + 34, cy + 6),
               (cx, cy + 48), (cx - 34, cy + 6)], fill=shield_ink)
    d.line([(cx - 19, cy), (cx - 5, cy + 15), (cx + 22, cy - 20)],
           fill=teal_rgb, width=11, joint="curve")
    d.text((498, 122), "عراق باس", font=load_kufi_pil_font(84, weight="Bold"),
           fill=_hex_rgb(ensure_contrast(C.CREAM, C.BG)), anchor="rm",
           direction="rtl", language="ar")
    # helium4-D: the mock-up is labelled as such ON the phone,
    # in place of the redundant subtitle (the card below already
    # says «الهوية الرقمية لكل الدوائر»)
    # helium6-D: full-width high-contrast badge, full phrase
    gold_rgb = _hex_rgb(C.GOLD)
    gold_ink = _hex_rgb(ensure_contrast(C.INK, C.GOLD))
    d.rounded_rectangle([48, 198, 672, 282], 42, fill=gold_rgb)
    # F3: full phrase at 36px was unreadable on the phone; the
    # short form stands large here, full phrase on the plaque.
    d.text((360, 240), "تصور توضيحي",
           font=load_kufi_pil_font(52, weight="Bold"), fill=gold_ink,
           anchor="mm", direction="rtl", language="ar")
    # digital-ID card, deep teal to deep navy (>= 8.8:1 text contrast)
    c0 = _hex_rgb(C.TEAL_DEEP)
    c1 = _hex_rgb(C.NAVY_DEEP)
    card = Image.new("RGB", (624, 330))
    cd = ImageDraw.Draw(card)
    for x in range(624):
        t = x / 624
        cd.line([x, 0, x, 330], fill=(
            int(c0[0] + (c1[0] - c0[0]) * t),
            int(c0[1] + (c1[1] - c0[1]) * t),
            int(c0[2] + (c1[2] - c0[2]) * t)))
    cmask = Image.new("L", (624, 330), 0)
    ImageDraw.Draw(cmask).rounded_rectangle([0, 0, 624, 330], 44, fill=255)
    ui.paste(card, (48, 300), cmask)
    d = ImageDraw.Draw(ui, "RGBA")
    d.rounded_rectangle([88, 512, 196, 588], 16, fill=gold_rgb)
    d.line([88, 550, 196, 550], fill=gold_ink, width=6)
    d.line([142, 512, 142, 588], fill=gold_ink, width=6)
    d.text((620, 402), "الهوية الرقمية",
           font=load_kufi_pil_font(68, weight="Bold"),
           fill=_hex_rgb(ensure_contrast(C.TEXT, C.TEAL_DEEP)),
           anchor="rm", direction="rtl", language="ar")
    d.text((620, 482), "لكل الدوائر", font=load_kufi_pil_font(52, weight="Medium"),
           fill=_hex_rgb(ensure_contrast(C.CREAM, C.TEAL_DEEP)),
           anchor="rm", direction="rtl", language="ar")
    for r in (22, 40, 58):  # fingerprint arcs on the card
        d.arc([298 - r, 545 - r, 298 + r, 545 + r], start=140, end=400,
              fill=(*_hex_rgb(C.TEXT), 190), width=7)
    d.text((656, 700), "وثائقك", font=load_kufi_pil_font(54, weight="Bold"),
           fill=_hex_rgb(ensure_contrast(C.CREAM, C.BG)), anchor="rm",
           direction="rtl", language="ar")
    border_rgba = (*_hex_rgb(ensure_contrast(C.BORDER, C.BG, large=True)), 215)
    chevron_rgb = _hex_rgb(ensure_contrast(C.TEXT_MUTED, C.BG, large=True))
    rows = [("الهوية الوطنية", C.TEAL, "id"),
            ("جواز السفر", C.GOLD, "book"),
            ("رخصة القيادة", C.CORAL, "wheel")]
    for i, (label, col_hex, glyph) in enumerate(rows):
        y = 748 + i * 160
        tile_rgb = _hex_rgb(col_hex)
        glyph_rgb = _hex_rgb(ensure_contrast(C.INK, col_hex))
        d.rounded_rectangle([48, y, 672, y + 132], 30,
                            fill=(*_hex_rgb(C.SURFACE), 220),
                            outline=border_rgba, width=2)
        d.rounded_rectangle([544, y + 24, 628, y + 108], 24, fill=tile_rgb)
        gx, gy = 586, y + 66
        if glyph == "id":
            d.rounded_rectangle([gx - 27, gy - 20, gx + 27, gy + 20], 7,
                                outline=glyph_rgb, width=8)
            d.ellipse([gx - 8, gy - 13, gx + 8, gy + 3],
                      fill=glyph_rgb)
            d.arc([gx - 16, gy - 2, gx + 16, gy + 26], 180, 360,
                  fill=glyph_rgb, width=8)
        elif glyph == "book":
            d.rounded_rectangle([gx - 22, gy - 28, gx + 22, gy + 28], 6,
                                outline=glyph_rgb, width=8)
            d.ellipse([gx - 13, gy - 13, gx + 13, gy + 13],
                      outline=glyph_rgb, width=7)
        else:
            d.ellipse([gx - 27, gy - 27, gx + 27, gy + 27],
                      outline=glyph_rgb, width=8)
            d.ellipse([gx - 7, gy - 7, gx + 7, gy + 7],
                      fill=glyph_rgb)
            d.line([gx - 25, gy + 8, gx - 7, gy + 2],
                   fill=glyph_rgb, width=8)
            d.line([gx + 25, gy + 8, gx + 7, gy + 2],
                   fill=glyph_rgb, width=8)
            d.line([gx, gy + 7, gx, gy + 25], fill=glyph_rgb,
                   width=8)
        d.text((520, y + 66), label, font=load_kufi_pil_font(54, weight="Bold"),
               fill=_hex_rgb(ensure_contrast(C.TEXT, C.SURFACE)),
               anchor="rm", direction="rtl", language="ar")
        d.line([(112, y + 42), (84, y + 66), (112, y + 90)],
               fill=chevron_rgb, width=10, joint="curve")
    return ui


def _s90_hall_plate():
    """fix7 S90 (radical): ONE integrated full-frame scene — a real lit
    server corridor fills the whole frame (no split, no indigo panel,
    no hard edge), and a luminous gold vault arch spans corner to
    corner over racks and phone alike: the single roof itself is the
    hero. A soft indigo wash deepens only toward the text side."""
    key = "s90_helium14_hall_v5_4k"
    if (PLATES / f"{key}.jpg").exists():
        return _plate_mob(None, key)
    w, h = W, H
    # HeliumB: a different corridor than S93's panel (the same
    # datacenter.jpg racks repeated across S90/S93)
    # helium11-C: lit racks competed with «تحت سقف واحد» --
    # darken/desaturate the hall and deepen the text-side wash;
    # phone and تصوّر توضيحي badge untouched.
    img = _grade(_cover(_open("ch08_10/s90_unified_hall_servers.jpg"),
                        w, h, (0.52, 0.5)),
                 darken=0.50, tint=0.42, sat=0.95)
    wash = Image.new("RGB", (w, h), (10, 0, 30))
    alpha = Image.new("L", (w, h), 0)
    ad = ImageDraw.Draw(alpha)
    for x in range(w):
        t = max(0.0, (x / w - 0.34) / 0.66)
        ad.line([x, 0, x, h], fill=int(165 * t * t))
    img = Image.composite(wash, img, alpha.filter(ImageFilter.GaussianBlur(int(60 * w / 2560))))
    img = _finish(img, (("top", 0.72, 0.36), ("bottom", 0.74, 0.42)))
    img = img.convert("RGBA")
    # warm light pooling under the vault apex
    pool = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(pool).ellipse([w * 0.18, -h * 0.55, w * 0.82, h * 0.45],
                                 fill=(240, 180, 41, 38))
    img = Image.alpha_composite(img, pool.filter(ImageFilter.GaussianBlur(int(180 * w / 2560))))
    # the one roof: gold vault arch, glow + core, feet exit both edges
    s = w / 2560.0
    for wd, col, blur in [(int(46 * s), (240, 180, 41, 56), int(26 * s)),
                          (int(16 * s), (240, 190, 70, 130), int(10 * s)),
                          (int(6 * s), (255, 226, 150, 240), 1)]:
        lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        # F3: arch feet land INSIDE both frame edges (was clipped
        # mid-curve at both sides).
        ImageDraw.Draw(lay).arc([int(150 * s), int(250 * s), w - int(150 * s), int(2050 * s)],
                                start=180, end=360, fill=col, width=wd)
        img = Image.alpha_composite(
            img, lay.filter(ImageFilter.GaussianBlur(blur)) if blur > 1 else lay)
    return _plate_mob(img.convert("RGB"), key)


def _s90_phone_mob():
    """fix7 S90: the real hand+phone cut out by its silhouette (the
    neutral-grey wall is segmented away) with a soft cast shadow, so
    the phone stands inside the server hall — never a pasted sticker."""
    out = PLATES / "s90_helium14_hand_phone_v11.png"
    if not out.exists():
        import numpy as np
        from scipy import ndimage
        base = _grade(_open("phone_blank.jpg"), darken=0.74, tint=0.2,
                      sat=1.08)
        quad = [(1638, 820), (2322, 940), (1992, 2188), (1278, 2018)]
        src = [(0, 0), (720, 0), (720, 1280), (0, 1280)]
        A = []
        for (x, y), (u, v) in zip(quad, src):
            A.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
            A.append([0, 0, 0, x, y, 1, -v * x, -v * y])
        coeff = np.linalg.solve(
            np.array(A, float),
            np.array([c for uv in src for c in uv], float))
        warped = _s90_screen().transform(base.size, Image.PERSPECTIVE,
                                         coeff, Image.BICUBIC)
        mask = Image.new("L", base.size, 0)
        ImageDraw.Draw(mask).polygon(quad, fill=255)
        base.paste(warped, (0, 0), mask.filter(ImageFilter.GaussianBlur(3)))
        # wall = neutral grey connected to the border; hand+phone stay
        arr = np.asarray(_open("phone_blank.jpg")).astype(int)
        mx, mn = arr.max(2), arr.min(2)
        wall = (mx - mn < 14) & (mx > 75) & (mx < 220)
        lab, _ = ndimage.label(wall)
        border = set(np.unique(np.concatenate(
            [lab[0, :], lab[-1, :], lab[:, 0], lab[:, -1]]))) - {0}
        fg = ~np.isin(lab, list(border))
        fg = ndimage.binary_fill_holes(ndimage.binary_closing(fg, iterations=3))
        fg = ndimage.binary_opening(fg, iterations=2)
        if fg.mean() > 0.85:
            # Fallback when phone_blank.jpg is a dark-indigo 4K plate rather than
            # a neutral-grey studio backdrop: clip cleanly to the phone bezel.
            bezel = Image.new("L", base.size, 0)
            ImageDraw.Draw(bezel).polygon(quad, fill=255)
            fg = ndimage.binary_dilation(np.asarray(bezel) > 127, iterations=28)
        else:
            lab, n = ndimage.label(fg)
            sizes = ndimage.sum(fg, lab, range(1, n + 1))
            fg = lab == (1 + int(np.argmax(sizes)))
        alpha = Image.fromarray((fg * 255).astype(np.uint8))
        alpha = alpha.filter(ImageFilter.GaussianBlur(2))
        phone = base.convert("RGBA")
        phone.putalpha(alpha)
        phone = phone.crop(alpha.getbbox())
        ph = 1150
        phone = phone.resize((round(phone.width * ph / phone.height), ph),
                             Image.LANCZOS)
        canvas = Image.new("RGBA", (phone.width + 120, ph + 120), (0, 0, 0, 0))
        sil = Image.new("RGBA", phone.size, (2, 0, 14, 215))
        sil.putalpha(phone.split()[3])
        canvas.alpha_composite(sil, (86, 78))
        canvas = canvas.filter(ImageFilter.GaussianBlur(24))
        canvas.alpha_composite(phone, (60, 60))
        canvas.save(out)
    mob = ImageMobject(str(out))
    mob.scale_to_fit_height(1270 / 180 * 1.10)  # F3: phone text larger
    mob.move_to([-4.18, -1.28, 0])
    return mob


class S90OneRoofOneApp(Scene):
    """fix7 radical: one integrated hall under one luminous roof —
    lit server corridor full-frame, gold vault arch over everything,
    real hand+phone standing in the hall at lower-left, small question
    top-right, hero answer «تحت سقف واحد» huge in gold beneath the
    arch. No split, no dead third, no hard edge. Four steps and cue
    keys unchanged."""
    def construct(self):
        p = _s90_hall_plate()
        phone = _s90_phone_mob()
        roof_sub = big("إذا ارتبطت بتطبيق موحد", size=50, color=CREAM)
        roof = VGroup(big("تحت سقف واحد", size=132, color=GOLD),
                      roof_sub).arrange(DOWN, buff=0.42)
        fit(roof, 5.6).move_to([3.45, -0.35, 0])
        # helium6-D: the disclaimer repeated LARGE under the hero
        # line -- gold plaque, near-black type, readable at phone
        # size; the on-phone badge alone was too small to read.
        badge_text = big("تصوّر توضيحي — مو واجهة رسمية", size=46,
                         color=ensure_contrast(C.AMBER_DARK, GOLD))
        fit(badge_text, 5.5).move_to([3.45, -2.3, 0])
        badge_rect = RoundedRectangle(
            corner_radius=0.32, width=badge_text.width + 0.7,
            height=badge_text.height + 0.42, fill_color=GOLD,
            fill_opacity=1,
            stroke_color=ensure_contrast(C.INK, GOLD, large=True),
            stroke_width=3)
        badge_rect.move_to(badge_text.get_center())
        badge = Group(badge_rect, badge_text)
        screen_glow = glow((45, 212, 191), 5.0, 34).move_to([-3.2, -0.9, 0])
        arrival = glow((240, 180, 41), 1.0, 48).move_to([0, 2.56, 0])
        cine(self, p, headline("وين تروح البيانات؟", size=52),
             [(roof, "write"), (Group(phone, badge), "grow"),
              (screen_glow, "fade"),
              (arrival, "pop")],
             head_x=0.55, head_max_width=7.0)


class S91DraftOnly(Scene):
    """HeliumB 2026-12-26 fact fix: «ولحد التسجيل ما اننشر هيچ
    قانون» -- no published data-protection law at all, not a
    «قانون الحماية: مسودة» presented as an existing text; and no
    announced regulator either.
    Helium12-D: the promised app IS the hero -- a tall phone whose
    screen holds three department nodes joined to one hub by
    DASHED links (قد يربط: promised, not done), a coral shield
    badge stamped over its corner for the missing protection.
    Facts and wording unchanged."""
    def construct(self):
        p = plate("s91_privacy_law_draft_only.jpg", darken=0.4, tint=0.42,
                  focal=(0.3, 0.5),
                  scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.5),
                          ("right", 0.88, 0.62), ("left", 0.5, 0.45)))
        # ---- hero phone, left of frame
        cx, cy = -4.35, -0.42
        phone_glow = glow((45, 212, 191), 6.4, 66).move_to([cx, cy, 0])
        shadow = RoundedRectangle(corner_radius=0.42, width=2.78,
                                  height=5.42, fill_color=C.SHADOW,
                                  fill_opacity=0.62, stroke_width=0)
        shadow.move_to([cx + 0.16, cy - 0.16, 0])
        body = RoundedRectangle(corner_radius=0.42, width=2.78,
                                height=5.42, fill_color=C.NAVY_DEEP,
                                fill_opacity=1, stroke_color=TEAL,
                                stroke_width=6)
        body.move_to([cx, cy, 0])
        screen = RoundedRectangle(corner_radius=0.3, width=2.42,
                                  height=4.86, fill_color=C.NAVY_DEEP,
                                  fill_opacity=1, stroke_color=C.TEAL,
                                  stroke_width=2, stroke_opacity=0.55)
        screen.move_to([cx, cy - 0.08, 0])
        notch = RoundedRectangle(corner_radius=0.09, width=0.92,
                                 height=0.18, fill_color=C.SHADOW,
                                 fill_opacity=1, stroke_width=0)
        notch.move_to([cx, cy + 2.42, 0])
        phone = Group(shadow, body, screen, notch)
        hub = [cx, cy - 0.15, 0]
        node_pos = [(cx + 0.72, cy + 1.55), (cx - 0.72, cy + 1.55),
                    (cx, cy - 1.95)]
        links = VGroup(*[DashedLine(hub, [x, y, 0], color=TEAL,
                                    stroke_width=5, dash_length=0.14,
                                    stroke_opacity=0.9)
                         for x, y in node_pos])
        nodes = VGroup()
        for (x, y), color in zip(node_pos, (GOLD, SKY, VIOLET)):
            ring = Circle(radius=0.46, fill_color=C.SURFACE_DEEP,
                          fill_opacity=1, stroke_color=color,
                          stroke_width=5).move_to([x, y, 0])
            nodes.add(VGroup(ring,
                             icon("building-fill", color, 0.52)
                             .move_to([x, y, 0])))
        hub_ink = ensure_contrast(C.NAVY_DEEP, TEAL)
        hub_mob = VGroup(Circle(radius=0.52, fill_color=TEAL,
                                fill_opacity=1, stroke_color=hub_ink,
                                stroke_width=5).move_to(hub),
                         icon("phone-fill", hub_ink, 0.58, bg=TEAL)
                         .move_to(hub))
        # F3: shield badge stamped over the phone corner; it now
        # stands wholly outside the body (shared badge_clear).
        badge_ink = ensure_contrast(C.INK, CORAL)
        badge = Group(Circle(radius=0.58, fill_color=CORAL,
                             fill_opacity=1, stroke_color=badge_ink,
                             stroke_width=5),
                      icon("shield-exclamation", badge_ink, 0.66, bg=CORAL))
        badge[1].move_to(badge[0].get_center())
        badge_clear(badge, body, clearance=0.22, y=cy - 2.30)
        # ---- the three facts, right of frame
        app = rtl_row(icon("phone-fill", TEAL, 1.0),
                      big("عراق باس قد يربط الدوائر", size=56, color=TEAL),
                      buff=0.4)
        law = rtl_row(icon("file-earmark-x-fill", CORAL, 1.0),
                      big("لا قانون حماية منشور", size=56, color=CORAL),
                      buff=0.4)
        reg = rtl_row(icon("shield-exclamation", GOLD, 1.0),
                      big("ولا جهة رقابة معلنة", size=56, color=GOLD),
                      buff=0.4)
        group = VGroup(app, law, reg).arrange(DOWN, buff=0.85,
                                              aligned_edge=RIGHT)
        fit(group, 7.7).move_to([2.15, -0.42, 0])
        cine(self, p, headline("تطبيق موعود… قانون غائب", size=64),
             [(phone_glow, "fade"), (phone, "grow"), (app, "rise"),
              (links, "create"), (nodes, "pop"), (hub_mob, "pop"),
              (law, "rise"), (badge, "pop"), (reg, "rise")],
             head_x=0.85, head_max_width=9.6)




class S92NoDate(Scene):
    """Helium9-D: the calendar page IS the hero -- a real
    wall-calendar texture blurred behind (its printed year
    unreadable), a large cream page with faint day numbers and
    NO day marked, gold band naming the subject. One fact only
    (script: «ولا تاريخ لإقرار قانونها»): موعد إقرار القانون
    غير مُعلن. helium10-C: the giant ؟ is retired -- it hid day
    numbers and its dot read as one day marked, the opposite of
    the fact. A small ؟ badge now sits on the page's top corner,
    clear of every day cell."""
    def construct(self):
        p = plate("calendar.jpg", darken=0.42, tint=0.46, blur=14,
                  focal=(0.5, 0.45),
                  scrims=(("top", 0.9, 0.42), ("bottom", 0.9, 0.48),
                          ("right", 0.72, 0.52)))
        # ---- hero calendar page, left of frame, frame-breaking ؟
        cx, cy, cw, ch = -3.65, -0.92, 5.15, 5.32
        shadow = RoundedRectangle(corner_radius=0.18, width=cw,
                                  height=ch, fill_color=C.SHADOW,
                                  fill_opacity=0.62, stroke_width=0)
        shadow.move_to([cx + 0.16, cy - 0.16, 0])
        page = RoundedRectangle(
            corner_radius=0.18, width=cw, height=ch,
            fill_color=C.CREAM, fill_opacity=1,
            stroke_color=ensure_contrast(C.GOLD_DEEP, C.CREAM, large=True),
            stroke_width=6)
        page.move_to([cx, cy, 0])
        band = Rectangle(width=cw - 0.06, height=1.08,
                         fill_color=GOLD, fill_opacity=1,
                         stroke_width=0)
        band.align_to(page, UP).set_x(cx).shift([0, -0.03, 0])
        band_text = big("حماية البيانات", size=50,
                        color=ensure_contrast(C.SURFACE_DEEP, GOLD))
        fit(band_text, cw - 1.1).move_to(band.get_center() + [0, -0.14, 0])
        ring_stroke = ensure_contrast(GOLD, C.INK, large=True)
        rings = VGroup(*[Circle(radius=0.17, fill_color=C.INK,
                                fill_opacity=1, stroke_color=ring_stroke,
                                stroke_width=6).move_to(
                                    [cx + dx, cy + ch / 2, 0])
                         for dx in (-1.7, 0, 1.7)])
        # day grid: WCAG-compliant warm gridlines & day numerals, none marked
        grid = VGroup()
        gx0, gx1 = cx - cw / 2 + 0.38, cx + cw / 2 - 0.38
        gy_top = cy + ch / 2 - 1.32
        gy_bot = cy - ch / 2 + 0.38
        grid_col = ensure_contrast(C.BRONZE, C.CREAM, large=True)
        day_col = ensure_contrast(C.GOLD_DEEP, C.CREAM)
        for i in range(8):
            x = gx0 + (gx1 - gx0) * i / 7
            grid.add(Line([x, gy_top, 0], [x, gy_bot, 0],
                          color=grid_col, stroke_width=3,
                          stroke_opacity=1.0))
        for j in range(5):
            y = gy_bot + (gy_top - gy_bot) * j / 4
            grid.add(Line([gx0, y, 0], [gx1, y, 0],
                          color=grid_col, stroke_width=3,
                          stroke_opacity=1.0))
        for day in range(1, 29):
            r, c = divmod(day - 1, 7)  # c=0 rightmost (RTL)
            x = gx1 - (gx1 - gx0) * (c + 0.5) / 7
            y = gy_top - (gy_top - gy_bot) * (r + 0.5) / 4
            grid.add(num(str(day), size=26, color=day_col, bg=C.CREAM)
                     .move_to([x, y, 0]))
        calendar = Group(shadow, page, band, band_text, grid, rings)
        calendar_glow = glow((251, 113, 133), 7.2, 78)
        calendar_glow.move_to([cx, cy, 0])
        # small ؟ badge on the top corner: unknown date, and no
        # day cell covered or marked by its dot
        q_ink = ensure_contrast(C.INK, CORAL)
        q = Group(Circle(radius=0.52, fill_color=CORAL,
                         fill_opacity=1, stroke_color=q_ink,
                         stroke_width=5),
                  qmark(size=72, color=q_ink, bg=CORAL))
        q[1].move_to(q[0].get_center())
        badge_clear(q, page, clearance=0.20, y=cy + ch / 2)
        # ---- the fact, right of frame
        when_top = big("موعد إقرار القانون", size=74, color=CREAM)
        when = VGroup(when_top,
                      big("غير مُعلن", size=128, color=CORAL)
                      ).arrange(DOWN, buff=0.42, aligned_edge=RIGHT)
        fit(when, 6.1).move_to([3.35, -0.92, 0])
        cine(self, p, headline("شوكت تبدي الحماية؟", size=64),
             [(calendar_glow, "fade"), (calendar, "grow"),
              (when, "rise"), (q, "pop")])


class S92bDataGovernance(Scene):
    """Helium9-D new shot, narrative seat between S88 (sectoral
    controls) and S91 (no published law): «وبسبعطعش كانون الأول
    ألفين وستة وعشرين اجتمعت اللجنة العليا للتحول الرقمي
    والذكاء الاصطناعي برئاسة علي الزيدي. وأقرّت وثيقة الإطار
    الوطني لحوكمة البيانات، حسب بيان مكتبه… بس هل قراراتها
    ملزمة للوزارات؟ والوثيقة مو قانوناً عاماً نافذاً لحماية
    البيانات الشخصية». The real boardroom table is the
    leadership table; the approved document rides a plaque over
    it, and the two open questions close the shot. Never stated
    as an in-force data-protection law."""
    def construct(self):
        p = plate("s92b_data_governance_controls.jpg", darken=0.6, tint=0.32,
                  focal=(0.5, 0.56), zoom=1.12, sat=1.12,
                  scrims=(("top", 0.92, 0.44), ("bottom", 0.94, 0.54),
                          ("right", 0.55, 0.45), ("left", 0.55, 0.45)))
        date = rtl_row(bignum("17", size=64, color=GOLD),
                       big("كانون الأول", size=48, color=CREAM),
                       bignum("2026", size=64, color=GOLD), buff=0.34)
        fit(date, 4.8).move_to([3.9, 2.18, 0])  # audit-C: clear of headline ع
        doc_name = big("الإطار الوطني لحوكمة البيانات", size=72,
                       color=CREAM)
        doc_lines = VGroup(
            rtl_row(icon("file-earmark-check-fill", TEAL, 1.05),
                    big("أُقرّت وثيقة", size=56, color=TEAL), buff=0.38),
            doc_name).arrange(DOWN, buff=0.34)
        fit(doc_lines, 9.6).move_to([0, 0.58, 0])
        plaque = RoundedRectangle(
            corner_radius=0.3, width=doc_lines.width + 1.15,
            height=doc_lines.height + 0.7, fill_color=C.BG,
            fill_opacity=0.88, stroke_color=TEAL, stroke_width=4,
            stroke_opacity=0.9)
        plaque.move_to(doc_lines.get_center())
        not_law = rtl_row(icon("shield-exclamation", CORAL, 1.0),
                          big("مو قانون حماية نافذ", size=56,
                              color=CORAL), buff=0.4)
        # F3: the two closing lines touched at the centre; they
        # now stack centred with a full line of air between.
        fit(not_law, 7.4).move_to([0, -1.82, 0])
        binding = big("قراراتها ملزمة للوزارات؟", size=56, color=GOLD)
        fit(binding, 7.4).move_to([0, -2.86, 0])
        cine(self, p, headline("اجتماع اللجنة العليا", size=64),
             [(date, "rise"), (Group(plaque, doc_lines), "grow"),
              (not_law, "rise"), (binding, "pop")],
             head_x=1.9, head_max_width=8.2)
