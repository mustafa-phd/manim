"""Chapter 4 (S21-S30) — radical rebuild 2026-12-19 after independent
visual rejection (ch4 64.8). One transforming scene, one hero, one
hero colour + muted, very few words, no headline/corner template on
rebuilt shots, no section chip, logo top-left. Passing shots
(S22 S27 S28) kept, hero colour unified only.
Cue words: build/cues-ch02_04.md. Photos: SOURCES-ch02_04.md.
"""
import math

from manim import (Group, DOWN, LEFT, RIGHT, UP, Circle, DashedVMobject,
                   Dot, Line, Polygon, Rectangle, RoundedRectangle, Scene,
                   VGroup)
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

from common import (CORAL, GOLD, SKY, TEAL, bar_chart_3d, frame_3d_safe,
                    headline, institutional_plaque_3d, radial_gauge_3d, rtl_row)
from components.shot_helpers import (CH02_PLATES, H, W, bar_rect as bar,
                                     path_mob, plaque, question_row,
                                     shot_big as big, shot_bignum as bignum,
                                     shot_counter as counter, show_shot as show,
                                     support_icon)
from theme import C, ensure_contrast

CREAM = C.CREAM
MUTED = C.TEXT_MUTED


def money(value, unit, color, size=76):
    return rtl_row(bignum(value, size=size, color=color),
                   big(unit, size=size - 18, color=color), buff=0.3)


def big_hamza(text, size, color):
    """Hamza nesting for إ/أ/ؤ/ئ/آ is handled at the root inside arabic_text.ar()."""
    return big(text, size=size, color=color)


# ------------------------------------------------------------------ S21






class S21TradeJump(Scene):
    """3D extruded comparison bars: $4B -> $5.5B -> $5.6B estimates with unit-error verdict."""
    def construct(self):
        base_y = -0.58
        columns = [
            ("4", 4.0, 4.35, MUTED, C.INDIGO_SOFT, False,
             rtl_row(big("تشرين الأول", size=46, color=CREAM),
                     bignum("2026", size=48, color=CREAM), buff=0.18),
             big("بلا سنة محددة", size=42, color=MUTED)),
            ("5.5", 5.5, 0.0, CREAM, C.MUTED, False,
             rtl_row(bignum("4", size=48, color=CREAM),
                     big("تشرين الثاني", size=46, color=CREAM), buff=0.18),
             rtl_row(big("عن", size=44, color=CREAM),
                     bignum("2025", size=48, color=CREAM), buff=0.16)),
            ("5.6", 5.6, -4.35, GOLD, GOLD, True,
             rtl_row(bignum("23", size=48, color=GOLD),
                     big("تشرين الثاني", size=46, color=GOLD), buff=0.18),
             big("بلا سنة مكررة", size=42, color=GOLD)),
        ]
        chart_3d = bar_chart_3d(
            [4.0, 5.5, 5.6],
            colors=[C.INDIGO_SOFT, C.MUTED, GOLD],
            max_value=5.6,
            bar_width=1.42,
            bar_depth=0.72,
            max_height=2.28,
            spacing=2.93,
            rtl=True,
            base_color=C.SURFACE,
            tilt_deg=(10, -8),
        )
        frame_3d_safe(chart_3d)
        chart_3d.base.move_to([0, base_y - 0.08, 0])
        steps = []
        for idx, (label, value, x, color, col_color, hero, date, qual) in enumerate(columns):
            col = chart_3d.bars[idx]
            col_h = col.height
            col.move_to([x, base_y + col_h / 2 + 0.06, 0])
            val = counter(value, size=92, color=color,
                          decimals=0 if value == int(value) else 1)
            val.move_to([x, base_y + col_h + 0.56, 0])
            # shared label rows: same y, same cap, centred on the
            # column -- neighbouring labels keep clear air.
            for mob, y in ((date, base_y - 0.78), (qual, base_y - 1.44)):
                if mob.width > 3.9:
                    mob.scale(3.9 / mob.width)
                mob.move_to([x, y, 0])
            extra = []
            if label == "4":
                # «حوالي 4»: approx word right of the counter (RTL
                # first), same step.
                val.shift(LEFT * 0.38)
                approx = big("حوالي", size=44, color=color)
                approx.next_to(val, RIGHT, buff=0.20)
                approx.align_to(val, UP)
                extra.append(approx)
            if hero:
                halo = CH02_PLATES.glow_mob((240, 180, 41), width=5.4, alpha=115)
                halo.scale_to_fit_height(col_h + 1.7)
                halo.move_to([x, base_y + col_h / 2 + 0.3, 0])
                extra.append(halo)
            steps += [(label, col, "growy"),
                      (label + "v",
                       Group(val, date, qual, *extra), "count")]
        baseline = bar(12.4, 0.07, CREAM, opacity=0.8)
        baseline.move_to([0, base_y - 0.05, 0])
        unit = rtl_row(big("التجارة الإلكترونية", size=54, color=CREAM),
                       big("مليار دولار", size=48, color=GOLD), buff=0.30)
        if unit.width > 10.4:
            unit.scale(10.4 / unit.width)
        unit.move_to([0.85, 3.52, 0])
        verdict = rtl_row(big("خبر", size=46, color=CORAL),
                          bignum("21", size=50, color=CORAL),
                          big("بالدينار — خطأ وحدة",
                              size=46, color=CORAL), buff=0.20)
        if verdict.width > 10.4:
            verdict.scale(10.4 / verdict.width)
        verdict.move_to([0, base_y - 2.02, 0])
        plate_mob = CH02_PLATES.ext_plate("ch05_07/terminal_cranes.jpg", darken=0.34,
                              tint=0.46, blur=7, focus=(0.5, 0.42), sat=0.9,
                              scrims=(("top", 0.7, 0.4), ("bottom", 0.9, 0.5)))
        steps += [("مليارات", Group(chart_3d.base, baseline, unit), "rise"),
                  ("اختلفت", verdict, "rise")]
        show(self, "S21", plate_mob, None, steps)


class S21bDinarConversion(Scene):
    """RTL unit conversion: 5.6B IQD / 1,310 = ~$4.3M with 3D central-bank rate plaque."""
    def construct(self):
        title = big("خطأ وحدة مرجّح", size=72, color=CORAL)
        if title.width > 7.5:
            title.scale(7.5 / title.width)
        title.move_to([0.4, 3.08, 0])
        dinar = rtl_row(bignum("5.6", size=150, color=CORAL),
                        big("مليار دينار", size=62, color=CORAL),
                        buff=0.30)
        if dinar.width > 4.35:
            dinar.scale(4.35 / dinar.width)
        rate = rtl_row(bignum("÷", size=84, color=CREAM),
                       bignum("1,310", size=96, color=GOLD), buff=0.18)
        arrow = VGroup(
            Line([0.45, 0, 0], [-0.35, 0, 0], color=GOLD,
                 stroke_width=10, stroke_opacity=0.95),
            Polygon([-0.35, 0.23, 0], [-0.35, -0.23, 0],
                    [-0.82, 0, 0], fill_color=GOLD,
                    fill_opacity=1, stroke_width=0))
        result = VGroup(
            rtl_row(big("حوالي", size=48, color=GOLD),
                    bignum("4.3", size=170, color=GOLD), buff=0.26),
            big("مليون دولار", size=62, color=GOLD),
        ).arrange(DOWN, buff=0.24)
        if result.width > 3.9:
            result.scale(3.9 / result.width)
        equation = rtl_row(dinar, rate, arrow, result, buff=0.42)
        if equation.width > 12.4:
            equation.scale(12.4 / equation.width)
        equation.move_to([0.15, 0.72, 0])
        halo = CH02_PLATES.glow_mob((240, 180, 41), width=5.2, alpha=85)
        halo.move_to(result.get_center())
        foot = institutional_plaque_3d(
            title="سعر المركزي 2025",
            subtitle="1,310 دينار للدولار",
            icon_name="currency-exchange",
            width=5.8,
            height=1.65,
            depth=0.24,
            accent=TEAL,
            body_color=C.SURFACE_DEEP,
            title_size=40,
            subtitle_size=38,
            tilt_deg=(8, -8),
        )
        frame_3d_safe(foot)
        foot.move_to([0.3, -2.35, 0])
        plate_mob = CH02_PLATES.ext_plate("s21b_dinar_exchange_rate.jpg",
                              darken=0.42, tint=0.38, blur=4, sat=1.02,
                              focus=(0.45, 0.45),
                              scrims=(("bottom", 0.9, 0.5),
                                      ("top", 0.82, 0.44)))
        show(self, "S21b", plate_mob, None,
             [("الأرجح", title, "rise"),
              ("بالدينار", dinar, "pop"),
              ("ألف", rate, "rise"),
              ("يساوي", arrow, "draw"),
              ("أربعة", Group(halo, result, foot), "pop")])




def _notification_card(cx, cy, width=3.08, height=3.72, band_h=0.62):
    """helium14-F1 root fix (STANDARDS 4): a notification card whose
    header band is a true top segment of the card and whose icon
    lives wholly inside the band. The old band was a free rounded
    rectangle floating inside the card: a white sliver showed
    above it, its rounded bottom corners cut across the bell, and
    the bell (taller than the band) spilled below it, leaving its
    cream clapper stranded on the card body. Here the band is
    inset by the card stroke, top-aligned with the card, square
    at the bottom (rounded top corners only, matching the card),
    and the icon is sized to the band height minus padding and
    centred in it with a measured right inset -- nothing can be
    clipped by the band edge in any shot that reuses this card."""
    card = RoundedRectangle(corner_radius=0.34, width=width, height=height,
                            fill_color=C.CREAM, fill_opacity=0.98,
                            stroke_color=C.DANGER, stroke_width=6)
    card.move_to([cx, cy, 0])
    inset = 0.015
    band_w = width - 2 * inset
    band_top = cy + height / 2 - inset
    band = RoundedRectangle(corner_radius=0.32, width=band_w,
                            height=band_h, fill_color=C.DANGER,
                            fill_opacity=0.97, stroke_width=0)
    band.move_to([cx, band_top - band_h / 2, 0])
    # square off the band's bottom corners: a plain rectangle over
    # its lower half, same fill, straight bottom edge.
    band_sq = Rectangle(width=band_w, height=band_h / 2,
                        fill_color=C.DANGER, fill_opacity=0.97,
                        stroke_width=0)
    band_sq.move_to([cx, band_top - band_h * 0.75, 0])
    bell = support_icon("bell-fill", C.CREAM, band_h - 0.18)
    bell.move_to([cx + band_w / 2 - bell.width / 2 - 0.30,
                  band_top - band_h / 2, 0])
    # header label beside the icon (RTL: icon at the right edge,
    # word to its left) so the band is a finished header, not an
    # empty strip with a lone glyph in the corner.
    label = big("تنبيه", size=40, color=C.CREAM)
    label.move_to([bell.get_left()[0] - label.width / 2 - 0.20,
                   band_top - band_h / 2, 0])
    return Group(card, band, band_sq, bell, label)


class S23AppTaxLaw(Scene):
    """Real phone notification card paired with 3D constitutional no-tax-without-law plaque."""
    def construct(self):
        tilt = -0.16
        cx, cy = -1.65, 0.18
        danger_on_cream = ensure_contrast(C.DANGER, C.CREAM)
        danger_on_dark = ensure_contrast(C.DANGER_LIGHT, C.SURFACE_DEEP)
        ink_on_cream = ensure_contrast(C.AMBER_DARK, C.CREAM)

        halo = CH02_PLATES.glow_mob((251, 113, 133), width=6.6, alpha=70)
        halo.move_to([cx, cy, 0])
        note = Group(halo, _notification_card(cx, cy))
        note.rotate(tilt, about_point=[cx, cy, 0])
        note._from_shift = RIGHT * 1.6
        axis = (math.sin(-tilt), math.cos(-tilt))

        def on_screen_col(text, along, size, color, maxw=2.3):
            lab = big(text, size=size, color=color)
            if lab.width > maxw:
                lab.scale(maxw / lab.width)
            lab.move_to([cx + axis[0] * along, cy + axis[1] * along, 0])
            lab.rotate(tilt)
            return lab

        tax_lab = on_screen_col("ضرائب التطبيقات", 0.84, 62, ink_on_cream, maxw=2.88)
        tax_sub = on_screen_col("دعم مباشر", 0.32, 58, danger_on_cream, maxw=2.5)
        divider = Line([cx - 1.22, cy - 0.10, 0], [cx + 1.22, cy - 0.10, 0],
                       color=danger_on_cream, stroke_width=5, stroke_opacity=0.88)
        divider.rotate(tilt, about_point=[cx, cy, 0])
        fee_lab = on_screen_col("رسوم عالمية", -0.62, 60, ink_on_cream, maxw=2.7)
        fee_note = on_screen_col("منقول عنه", -1.24, 50, danger_on_cream, maxw=2.5)
        lab_r = Group(tax_lab, tax_sub)
        lab_l = Group(divider, fee_lab, fee_note)
        stamp = institutional_plaque_3d(
            title="لا فرض بلا قانون",
            subtitle="قاعدة دستورية",
            icon_name="bank2",
            width=4.35,
            height=1.95,
            depth=0.26,
            accent=danger_on_dark,
            body_color=C.SURFACE_DEEP,
            title_size=40,
            subtitle_size=38,
            tilt_deg=(10, -10),
        )
        frame_3d_safe(stamp)
        stamp.move_to([3.10, -0.35, 0])
        plate_mob = CH02_PLATES.ext_plate(
            "ch08_10/phone_blank.jpg", darken=0.64,
            tint=0.3, sat=1.12,
            crop=(0.02, 0.16, 0.894, 0.814),
            scrims=(("bottom", 0.86, 0.44), ("top", 0.6, 0.34),
                    ("right", 0.5, 0.42), ("left", 0.45, 0.4)),
        )
        show(self, "S23", plate_mob, None,
             [("فرض", note, "from"),
              ("ضرائب", lab_r, "rise"), ("رسوم", lab_l, "rise"),
              ("بقانون", stamp, "stamp")])


class S24SocialAds(Scene):
    """Empty desk & laptop hero: ad-spend outflow medallions streaming off-frame left."""
    def construct(self):
        halo = CH02_PLATES.glow_mob((255, 190, 110), width=7.6, alpha=72)
        halo.move_to([5.0, 1.05, 0])
        ads = big_hamza("إعلانات", size=130, color=C.GOLD_LIGHT)
        if ads.width > 3.35:
            ads.scale(3.35 / ads.width)
        ads.move_to([5.0, 1.72, 0])
        social = big("سوشال ميديا", size=62, color=CREAM)
        if social.width > 3.1:
            social.scale(3.1 / social.width)
        social.move_to([5.0, 0.58, 0])
        rule = bar(2.9, 0.1, CORAL)
        rule.move_to([5.0, -0.08, 0])
        # helium4-G: pink arrow deleted (no meaning: it pointed at
        # nothing and said neither money nor exit). The qualifier
        # is the whole claim: no ANNOUNCED LOCAL offices in Iraq.
        empty = VGroup(big("بلا مكاتب محلية", size=72, color=CORAL),
                       big("معلنة بالعراق", size=72, color=CORAL),
                       ).arrange(DOWN, buff=0.2)
        if empty.width > 6.2:
            empty.scale(6.2 / empty.width)
        # helium9-audit-A: centre -3.95 put the left edge 9px from the
        # frame (width cap 6.2); -3.65 gives a ~49px margin, still
        # clear of the arrow tip above and «أموالها لبرّا» to the right.
        empty.move_to([-3.65, -2.55, 0])
        # ad stream: laptop (right) -> out of the frame (left),
        # medallions shrinking as the money leaves; no phone drawn.
        # helium9-A: the pink stream arcs BELOW the medallions with
        # clear air on both sides -- it never crosses an icon or a
        # word; the tip stops well above «بلا مكاتب محلية».
        stream_pts = [[3.15, 0.10, 0], [1.65, -0.30, 0],
                      [0.05, -0.64, 0], [-1.55, -0.94, 0],
                      [-2.65, -1.16, 0]]
        stream = path_mob(stream_pts, color=CORAL, width=7,
                          glow_width=26)
        tip = Polygon([-2.65, -0.90, 0], [-2.65, -1.42, 0],
                      [-3.22, -1.16, 0], fill_color=CORAL,
                      fill_opacity=1, stroke_width=0)
        medallions = Group()
        for (mx, my), r, icon_name, color in (
                ((2.55, 1.02), 0.62, "megaphone", GOLD),
                ((0.85, 0.58), 0.54, "play-circle-fill", CORAL),
                ((-0.85, 0.20), 0.47, "chat-dots-fill", SKY)):
            med = Circle(radius=r, fill_color=C.SURFACE_DEEP,
                         fill_opacity=0.92, stroke_color=color,
                         stroke_width=5)
            med.move_to([mx, my, 0])
            glyph = support_icon(icon_name, color, r * 1.15)
            glyph.move_to([mx, my, 0])
            medallions.add(Group(med, glyph))
        out_lab = big("أموالها لبرّا", size=46, color=C.GOLD_LIGHT)
        if out_lab.width > 3.4:
            out_lab.scale(3.4 / out_lab.width)
        out_lab.move_to([1.60, -1.62, 0])  # helium9-A: below the stream, clear of it
        outflow = Group(stream, tip, medallions, out_lab)
        # helium11-audit-1: coral qualifier sat on the pale chair
        # back at ~2:1 contrast; darken the plate and deepen the
        # bottom/left scrims so the text zone is dark throughout.
        plate_mob = CH02_PLATES.ext_plate("extra-sources/s24-empty-desk-commons-luca-bravo.jpg",
                              darken=0.58, tint=0.14, focus=(0.42, 0.52),
                              sat=1.14,
                              scrims=(("right", 0.88, 0.52), ("bottom", 0.92, 0.62),
                                      ("top", 0.55, 0.32), ("left", 0.85, 0.60)))
        show(self, "S24", plate_mob, None,
             [("إعلانات", Group(halo, ads), "rise"),
              ("ميديا", Group(social, rule), "rise"),
              ("بلا", empty, "rise"), ("مكاتب", None, "none"),
              ("لبرّا", outflow, "pop")])


class S25WhoPays(Scene):
    """Fix 19b: photographic dominoes — delivery driver, Mutanabbi
    market stall, market crowd — falling right-to-left over a dim
    Baghdad street; no dark cards covering the market.
    Cues: انفرض/طلب/تنتقل/المواطن."""
    def construct(self):
        def domino(rel, label, color, x, y, tilt, foc=(0.5, 0.45)):
            photo = CH02_PLATES.photo_obj(rel, width=3.5, ratio=1.2, rim=color,
                              focus=foc, tilt=tilt, darken=1.0)
            photo.move_to([x, y, 0])
            lab = (big_hamza(label, 64, CREAM) if label.startswith("إ")
                   else big(label, size=64, color=CREAM))
            lab.move_to([x, y - 2.42, 0]).rotate(tilt * math.pi / 180)
            g = Group(photo, lab)
            g._from_rot = -tilt * math.pi / 180
            return g
        d1 = domino("delivery_boxes.jpg", "توصيل", CORAL, 4.35, -0.15, -7, (0.62, 0.55))  # helium2
        d2 = domino("ch11_14/mutanabbi_market.jpg", "محل", GOLD, 0.15, -0.35, -5, (0.5, 0.42))
        d3 = domino("ch11_14/mutanabbi.jpg", "مواطن", TEAL, -4.05, -0.55, -3, (0.5, 0.45))
        q = big("منو يدفع؟", size=104, color=CREAM)
        if q.width > 6.4:
            q.scale(6.4 / q.width)
        q.move_to([3.05, 2.9, 0])
        arrow = VGroup(*[Dot([x, 1.62 - 0.09 * i, 0], radius=0.09, color=GOLD)
                         for i, x in enumerate((2.4, 1.2, 0.0, -1.2, -2.4))])
        plate_mob = CH02_PLATES.ext_plate("ch05_07/baghdad_path.jpg", darken=0.42,
                              tint=0.4, blur=4, sat=0.95, focus=(0.55, 0.5),
                              scrims=(("top", 0.78, 0.42), ("bottom", 0.9, 0.5)))
        show(self, "S25", plate_mob, None,
             [("انفرض", Group(q, arrow), "rise"), ("طلب", d1, "from"),
              ("تنتقل", d2, "from"), ("المواطن", d3, "from")])


# ------------------------------------------------------------------ S26
def _s26_plate():
    # helium9-A: background calmed -- darker, desaturated, softened
    # so the market stops shouting over the phone and the cash.
    # helium12-A: calmed much further (the crowd/taxi still fought
    # the heroes): strong dimming, low saturation, deeper blur and
    # scrims on all four sides; the phone and the bundle carry
    # their own halos and grow a step, so they are the heroes and
    # the market is only place.
    img = CH02_PLATES.base("kirkuk_bazaar2.jpg", 0.40, 0.36, focus=(0.42, 0.6), sat=0.58,
                blur=6, crop=(0.0, 0.34, 1.0, 1.0))
    # warm shopfront light pool on the left where cash changes hands
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer, "RGBA")
    d.ellipse([int(-0.102 * W), int(0.292 * H), int(0.383 * W), H], fill=(255, 196, 100, 34))
    layer = layer.filter(ImageFilter.GaussianBlur(int(110 * W / 2560)))
    img = Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")
    img = CH02_PLATES.glow_at(img, int(0.320 * W), int(0.528 * H), int(0.242 * W), (255, 196, 100), 44)
    img = CH02_PLATES.glow_at(img, int(0.723 * W), int(0.486 * H), int(0.297 * W), (45, 212, 191), 38)
    return CH02_PLATES.mob(CH02_PLATES.finish(img, (("bottom", 0.78, 0.48), ("top", 0.78, 0.44),
                              ("right", 0.55, 0.42), ("left", 0.45, 0.40))),
                "scene_s26_helium12_4k.jpg")




def _cash_blend(width_units=4.7):
    """helium10-A: ONE bundle row only -- the old crop carried the
    second stacked row, which read as a mirrored reflection under
    an ellipse mask. Tight crop on the top bundle, feathered
    rounded-rectangle mask (no ellipse bite), street-matched grade
    (slightly desaturated/darkened), no tilt against the street."""
    src = CH02_PLATES.open("iraqi_dinar_bundles_crop.jpg")
    src = src.crop((int(src.width * 0.15), int(src.height * 0.05),
                    int(src.width * 0.80), int(src.height * 0.63)))
    img = CH02_PLATES.cover(src, 1300, 620, focus=(0.45, 0.5))
    img = ImageEnhance.Color(img).enhance(0.94)
    img = ImageEnhance.Contrast(img).enhance(1.03)
    img = ImageEnhance.Brightness(img).enhance(0.88)
    pad = 170
    canvas = Image.new("RGBA", (1300 + pad * 2, 620 + pad * 2), (0, 0, 0, 0))
    # soft ground shadow only (ellipse under the bundle)
    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).ellipse(
        [pad + 60, pad + 500, pad + 1240, pad + 700], fill=(2, 0, 14, 150))
    canvas.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(46)), (0, 0))
    # clean rounded crop with a thin gold rim: a deliberate framed
    # bundle on the stall, no feathered ghost rectangle
    mask = Image.new("L", (1300, 620), 0)
    ImageDraw.Draw(mask).rounded_rectangle([6, 6, 1294, 614], 64, fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(5))
    photo = img.convert("RGBA"); photo.putalpha(mask)
    canvas.alpha_composite(photo, (pad, pad))
    ImageDraw.Draw(canvas).rounded_rectangle(
        [pad + 6, pad + 6, pad + 1294, pad + 614], 64,
        outline=(240, 180, 41, 215), width=7)
    return CH02_PLATES.obj_mob(canvas, "cash_blend_helium10.png", width_units)


class S26MarketReality(Scene):
    """Dinar bundles at a real Kirkuk market (left) paired with the realistic 3D
    hardware smartphone (`CH02_PLATES.phone_obj`, right). Phone asks «الجباية شلون؟»,
    cash is «كاش عند الباب». Cues: بائع/ياخذ/دفع/الاستلام."""
    def construct(self):
        phone_pos = [3.45, 0.10, 0]
        phone_halo = CH02_PLATES.glow_mob((45, 212, 191), width=5.6, alpha=95)
        phone_halo.move_to(phone_pos)
        phone_hw = CH02_PLATES.phone_obj(
            width=3.30,
            top=(20, 32, 68),
            bottom=(14, 6, 40),
            rim=(45, 212, 191),
            dots=False,
            tilt=3,
            screen_title=None,
            screen_subtitle=None,
        )
        phone_hw.move_to(phone_pos)
        phone = Group(phone_halo, phone_hw)

        # Two crisp lines centred inside the realistic OLED screen
        paid_fg = ensure_contrast(C.DANGER_LIGHT, C.BG)
        paid = VGroup(big("الجباية", size=64, color=paid_fg),
                      big("شلون؟", size=64, color=paid_fg),
                      ).arrange(DOWN, buff=0.20)
        if paid.width > 1.85:
            paid.scale(1.85 / paid.width)
        paid.move_to(phone_hw.get_center()).rotate(0.052)

        cash_pos = [-2.95, -0.32, 0]
        cash_halo = CH02_PLATES.glow_mob((240, 180, 41), width=6.2, alpha=90)
        cash_halo.move_to(cash_pos)
        cash_img = _cash_blend(width_units=4.85)
        cash_img.move_to(cash_pos)
        cash = Group(cash_halo, cash_img)
        cash._from_shift = RIGHT * 1.6  # starts right of place, moves left (RTL)

        seller = big("بائع سوشال ميديا", size=58, color=ensure_contrast(CREAM, C.BG))
        if seller.width > 4.9:
            seller.scale(4.9 / seller.width)
        seller.next_to(cash_img, UP, buff=0.45)

        lab = big("كاش عند الباب", size=66, color=ensure_contrast(GOLD, C.BG))
        if lab.width > 4.3:
            lab.scale(4.3 / lab.width)
        lab.next_to(cash_img, DOWN, buff=0.32)
        lab_glow = CH02_PLATES.glow_mob((240, 180, 41), width=5.6, alpha=84)
        lab_glow.move_to(lab.get_center())
        lab_grp = Group(lab_glow, lab)

        plate_mob = _s26_plate()
        show(self, "S26", plate_mob, None,
             [("بائع", Group(seller, phone), "pop"),
              ("ياخذ", paid, "rise"),
              ("دفع", cash, "from"), ("الاستلام", lab_grp, "rise")])




def _stream_seg(x_right, x_left, h_right, h_left, darken):
    """One narrowing segment of the money stream: neutral gold
    geometric gradient with faint dollar symbols (helium14-D --
    the 5.6 figure is DOLLARS, so no Iraqi-dinar note texture may
    skin the funnel after the dinar/dollar unit-error warning),
    clipped to a trapezoid, gold rim, top highlight, soft shadow.
    Right end tall, left end thin."""
    width_u = x_right - x_left
    height_u = max(h_right, h_left) + 0.7
    w, h = int(width_u * 300), int(height_u * 300)
    # gold gradient, bright at the top-right, deepening left/down
    grad = Image.new("RGB", (256, 256))
    gd = ImageDraw.Draw(grad)
    for yy in range(256):
        for xx in range(256):
            t = 0.55 * (yy / 255) + 0.45 * (1 - xx / 255)
            gd.point((xx, yy), fill=(int((255 - 79 * t) * darken),
                                     int((216 - 110 * t) * darken),
                                     int((112 - 82 * t) * darken)))
    tex = grad.resize((w, h), Image.BILINEAR)
    # faint geometric dollar pattern + diagonal sheen bands
    pat = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    pd = ImageDraw.Draw(pat, "RGBA")
    for bx in range(-h, w, 210):
        pd.line([bx, h, bx + h, 0], fill=(255, 248, 220, 26), width=34)
    def _draw_dollar(draw, x, y, fill):
        # Crisp geometric '$' watermark (avoids .notdef tofu in Noto Kufi Arabic)
        w_s, h_s, sw = 54, 86, 11
        cx = x + w_s // 2
        draw.line([(cx, y - 10), (cx, y + h_s + 10)], fill=fill, width=8)
        draw.arc([x, y, x + w_s, y + h_s // 2 + 6], start=130, end=355, fill=fill, width=sw)
        draw.arc([x, y + h_s // 2 - 6, x + w_s, y + h_s], start=310, end=175, fill=fill, width=sw)
        draw.line([(x + 8, y + h_s // 2 - 2), (x + w_s - 8, y + h_s // 2 + 2)], fill=fill, width=sw)

    row = 0
    for yy in range(30, h - 60, 168):
        off = 105 if row % 2 else 0
        for xx in range(40 + off, w - 60, 210):
            _draw_dollar(pd, xx + 3, yy + 3, (122, 66, 0, 58))
            _draw_dollar(pd, xx, yy, (255, 250, 226, 66))
        row += 1
    tex = Image.alpha_composite(tex.convert("RGBA"), pat).convert("RGB")
    pad = 42
    cy = h // 2
    pts = [(pad, cy - h_left * 150), (w - pad, cy - h_right * 150),
           (w - pad, cy + h_right * 150), (pad, cy + h_left * 150)]
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).polygon(pts, fill=255)
    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(glow).polygon(pts, fill=(240, 180, 41, 80))
    canvas.alpha_composite(glow.filter(ImageFilter.GaussianBlur(38)))
    shadow = Image.new("RGBA", (w, h), (0, 0, 0, 190))
    shadow.putalpha(mask.filter(ImageFilter.GaussianBlur(26)))
    canvas.alpha_composite(shadow, (0, 30))
    body = tex.convert("RGBA")
    body.putalpha(mask)
    canvas.alpha_composite(body)
    d = ImageDraw.Draw(canvas, "RGBA")
    d.polygon(pts, outline=(255, 220, 140, 245), width=8)
    d.line([pts[0], pts[1]], fill=(255, 248, 220, 200), width=6)
    key = f"stream_gold_{x_right}_{x_left}_{h_right}_{h_left}_{darken}.png"
    mob = CH02_PLATES.obj_mob(canvas, key, width_u)
    mob.move_to([(x_right + x_left) / 2, -0.6, 0])
    return mob


class S29TheMath(Scene):
    """RTL gold dollar funnel: $5.6B through 10% margin and 15% tax gates to $84M / $168M."""
    def construct(self):
        seg1 = _stream_seg(6.0, 1.9, 2.6, 1.55, 1.02)
        seg2 = _stream_seg(1.9, -2.0, 1.55, 0.8, 0.92)
        seg3 = _stream_seg(-2.0, -5.4, 0.8, 0.34, 0.84)
        # helium7-B: dollar named on BOTH figures (script: خمسة
        # مليارات وستمية مليون دولار ... الناتج أربعة وثمانين
        # مليون دولار), and the result tagged سيناريو افتراضي.
        top = money("5.6", "مليار دولار", GOLD, size=84)
        if top.width > 3.55:
            top.scale(3.55 / top.width)
        pl = plaque(top.width + 0.65, top.height + 0.5, color=GOLD)
        start_node = VGroup(pl, top)
        start_node.move_to([4.55, -0.6, 0])
        def gate(x, height, color, label, pct, sub=None, label_size=40, pct_size=54, sub_size=30, tag_x=None):
            bar_m = RoundedRectangle(corner_radius=0.1, width=0.24,
                                     height=height, fill_color=color,
                                     fill_opacity=0.96, stroke_color=CREAM,
                                     stroke_width=3, stroke_opacity=0.9)
            bar_m.move_to([x, -0.6, 0])
            holes = VGroup(*[Dot([x, -0.6 + dy, 0], radius=0.045,
                                 color=C.SURFACE_DEEP)
                             for dy in [i * 0.3 for i in range(-3, 4)]
                             if abs(dy) < height / 2 - 0.12])
            lab = rtl_row(big(label, size=label_size, color=color),
                          bignum(pct, size=pct_size, color=color), buff=0.2)
            if sub is not None:
                lab = VGroup(lab, big(sub, size=sub_size, color=CREAM)
                             ).arrange(DOWN, buff=0.10)
            # helium11-A: more vertical breathing inside/around
            # the badges (taller plaque, row lowered off the top).
            tag_pl = plaque(lab.width + 0.42, lab.height + 0.38, color=color)
            tag = VGroup(tag_pl, lab)
            tag.move_to([x if tag_x is None else tag_x, 2.56, 0])
            return Group(bar_m, holes, tag)
        gate1 = gate(1.9, 1.95, TEAL, "هامش", "%10", label_size=38,
                 pct_size=50, tag_x=2.78)
        # helium10-A: script -- «ضريبة شركات عامة خمسطعش بالمية،
        # وهي مو قاعدة لكل بائع»: the 15% is a general corporate
        # assumption, named as such on its gate. Funnel untouched.
        # helium11-audit-1: tag_x -2.95 put the plaque's top-left
        # corner under the fixed top-left logo; -2.57 clears the
        # logo orbit while keeping clear air to the هامش plaque.
        gate2 = gate(-2.0, 1.2, CORAL, "ضريبة شركات", "%15",
                     sub="افتراض عام",
                     label_size=34, pct_size=46, sub_size=28, tag_x=-2.28)
        # helium12-A: air between the funnel's end, the «=» and
        # the 84 -- the equals touched the 4 before. Equals a
        # step smaller, result a step narrower and shifted left,
        # so a measured gap stands on both sides of «=».
        eq = bignum("=", size=96, color=CREAM)
        eq.move_to([-2.28, 0.92, 0])
        halo = CH02_PLATES.glow_mob((240, 180, 41), width=4.8, alpha=110)
        halo.move_to([-4.88, 0.92, 0])
        # helium10-A: 84 enlarged to hero size
        result = rtl_row(counter(84, size=188, color=GOLD, decimals=0),
                         big("مليون دولار", size=66, color=GOLD), buff=0.30)
        if result.width > 3.78:
            result.scale(3.78 / result.width)
        result.move_to([-4.88, 0.92, 0])
        scen = big("سيناريو افتراضي", size=46, color=CREAM)
        if scen.width > 2.55:
            scen.scale(2.55 / scen.width)
        scen_pl = plaque(scen.width + 0.62, scen.height + 0.40, color=GOLD)
        scenario = Group(scen_pl, scen)
        # helium11-A: pulled in from the left edge.
        # helium12-A: centred under the shifted 84.
        scenario.move_to([-4.80, -1.48, 0])
        # helium13-C: the spoken alternative branch, in narration
        # order after the 84 and before فرض المستحيل (S29b):
        # هامش %20 ← 168 مليون دولار (5.6bn x %20 x %15). One
        # small card in the empty field under the funnel -- the
        # funnel itself is untouched and uncrowded. % sits
        # visually left of 20; the arrow points left (RTL onward).
        alt_arrow = VGroup(
            Line([0.30, 0, 0], [-0.18, 0, 0], color=TEAL,
                 stroke_width=9, stroke_opacity=0.95),
            Polygon([-0.18, 0.20, 0], [-0.18, -0.20, 0],
                    [-0.58, 0, 0], fill_color=TEAL,
                    fill_opacity=1, stroke_width=0))
        alt_text = rtl_row(big("هامش", size=46, color=TEAL),
                           bignum("%20", size=54, color=TEAL),
                           alt_arrow,
                           bignum("168", size=66, color=GOLD),
                           big("مليون دولار", size=46, color=CREAM),
                           buff=0.24)
        if alt_text.width > 5.9:
            alt_text.scale(5.9 / alt_text.width)
        alt_pl = plaque(alt_text.width + 0.70, alt_text.height + 0.52,
                        color=TEAL)
        alt_card = Group(alt_pl, alt_text)
        alt_card.move_to([-0.55, -2.62, 0])
        # helium11-A: background darkened deeper (funnel/content
        # untouched -- the stream segments are separate objects).
        plate_mob = CH02_PLATES.ext_plate("kirkuk_bazaar.jpg", darken=0.38, tint=0.40,
                              focus=(0.42, 0.55), blur=6, sat=1.02,
                              crop=(0.0, 0.3, 1.0, 1.0),
                              scrims=(("bottom", 0.9, 0.5), ("top", 0.8, 0.42)))
        show(self, "S29", plate_mob, None,
             [("خمسة", Group(seg1, start_node), "pop"),
              ("هامش", Group(gate1, seg2), "rise"),
              ("ضريبة", Group(gate2, seg3), "rise"),
              ("الناتج", Group(halo, eq), "pop"),
              ("مليون", result, "count"),
              ("مليون", scenario, "pop"),
              ("عشرين", alt_card, "pop")])


class S29bImpossible840(Scene):
    """Impossible-ceiling scenario: $840M vs $1B track paired with 3D radial gauge."""
    def construct(self):
        title = big("فرض المستحيل", size=84, color=CORAL)
        if title.width > 6.5:
            title.scale(6.5 / title.width)
        title.move_to([0.4, 3.05, 0])
        sub = big("كل المبيعات ربح صافي", size=46, color=CREAM)
        if sub.width > 8.5:
            sub.scale(8.5 / sub.width)
        sub.move_to([0.2, 2.25, 0])
        halo = CH02_PLATES.glow_mob((251, 113, 133), width=8.4, alpha=95)
        halo.move_to([-1.2, 0.45, 0])
        hero = rtl_row(counter(840, size=220, color=GOLD, decimals=0),
                       big("مليون دولار", size=66, color=GOLD), buff=0.34)
        if hero.width > 7.2:
            hero.scale(7.2 / hero.width)
        hero.move_to([-1.2, 0.45, 0])
        gauge = radial_gauge_3d(
            0.84,
            outer_radius=1.12,
            inner_radius=0.78,
            depth=0.28,
            color=GOLD,
            track_color=C.SURFACE_DEEP,
            center_label="84%",
            subtitle="من مليار",
            label_size=40,
            subtitle_size=38,
            tilt_deg=(14, -10),
        )
        frame_3d_safe(gauge)
        gauge.move_to([4.55, 0.38, 0])
        # track to one مليار (1,000 مليون): fill 840 from the right,
        # the remaining 160 stays as a coral gap segment.
        track_w, track_y, right_x = 9.6, -1.55, 5.2
        track = RoundedRectangle(corner_radius=0.12, width=track_w,
                                 height=0.72, fill_color=C.SURFACE_DEEP,
                                 fill_opacity=0.94, stroke_color=CREAM,
                                 stroke_width=3, stroke_opacity=0.7)
        track.move_to([right_x - track_w / 2, track_y, 0])
        fill_w = track_w * 840 / 1000
        fill = RoundedRectangle(corner_radius=0.12, width=fill_w,
                                height=0.72, fill_color=GOLD,
                                fill_opacity=0.98, stroke_width=0)
        fill.move_to([right_x - fill_w / 2, track_y, 0])
        gap_w = track_w - fill_w
        gap_fill = RoundedRectangle(corner_radius=0.12, width=gap_w,
                                    height=0.72, fill_color=CORAL,
                                    fill_opacity=0.05, stroke_width=0)
        gap_cx = right_x - fill_w - gap_w / 2
        gap_fill.move_to([gap_cx, track_y, 0])
        gap_box = DashedVMobject(
            RoundedRectangle(corner_radius=0.12, width=gap_w,
                             height=0.72, fill_opacity=0,
                             stroke_color=CORAL, stroke_width=5),
            num_dashes=26)
        gap_box.move_to([gap_cx, track_y, 0])
        hatch = VGroup(*[Line([gap_cx + dx - 0.16, track_y - 0.30, 0],
                              [gap_cx + dx + 0.16, track_y + 0.30, 0],
                              color=CORAL, stroke_width=4,
                              stroke_opacity=0.35)
                         for dx in (-0.52, -0.18, 0.18, 0.52)])
        gap = Group(gap_fill, gap_box, hatch)
        gap_lab = rtl_row(big("أقل بـ", size=54, color=CORAL),
                          bignum("160", size=66, color=CORAL),
                          big("مليون", size=54, color=CORAL), buff=0.22)
        gap_lab.move_to([gap_cx, -2.72, 0])
        leader = Line([gap_cx, track_y - 0.46, 0],
                      [gap_cx, -2.34, 0], color=CORAL,
                      stroke_width=4, stroke_opacity=0.6)
        end_x = right_x - track_w
        boundary = Line([end_x, track_y + 0.66, 0],
                        [end_x, track_y - 0.66, 0], color=CREAM,
                        stroke_width=8)
        billion_lab = rtl_row(bignum("1", size=52, color=CREAM),
                              big("مليار", size=46, color=CREAM), buff=0.18)
        billion_lab.next_to(boundary, LEFT, buff=0.28)
        plate_mob = CH02_PLATES.ext_plate("s29b_ecommerce_tax_ceiling.jpg", darken=0.42, tint=0.36,
                              focus=(0.42, 0.55), blur=7, sat=1.0,
                              scrims=(("bottom", 0.88, 0.48),
                                      ("top", 0.8, 0.42)))
        show(self, "S29b", plate_mob, None,
             [("المستحيل", Group(title, sub, halo), "rise"),
              ("ثمانمية", Group(hero, gauge, track, fill), "count"),
              ("أقل", Group(gap, leader, gap_lab, boundary,
                            billion_lab), "pop")])


# ------------------------------------------------- passing, colour-unified
class S22OutsideTax(Scene):
    """Passing shot kept; hero gold home, arcs muted, tax coral."""
    def construct(self):
        plate_mob = CH02_PLATES.plate("earth_night.jpg", darken=0.78, tint=0.2,
                          focus=(0.52, 0.42), sat=1.2,
                          scrims=(("bottom", 0.92, 0.55), ("top", 0.85, 0.42),
                                  ("left", 0.65, 0.45)))
        home = Dot([0.5, 1.05, 0], radius=0.22, color=GOLD)
        halo = CH02_PLATES.glow_mob((240, 180, 41), width=5.6, alpha=125)
        halo.move_to([0.5, 1.05, 0])
        arcs = VGroup()
        for end in ([-4.9, 1.9, 0], [-5.4, 0.2, 0], [-4.4, -1.5, 0]):
            pts = []
            for i in range(17):
                t = i / 16
                x = (1-t)**2*0.5 + 2*(1-t)*t*((0.5+end[0])/2) + t*t*end[0]
                y = (1-t)**2*1.05 + 2*(1-t)*t*((1.05+end[1])/2+1.15) + t*t*end[1]
                pts.append([x, y, 0])
            arc = path_mob(pts, color=MUTED, width=4, glow_width=14)
            arcs.add(arc, Dot(end, radius=0.15, color=MUTED))
        abroad = VGroup(big("مراكز وتطبيقات", size=56, color=CREAM),
                        big("خارج العراق", size=52, color=CREAM),
                        ).arrange(DOWN, buff=0.22)
        abroad.move_to([-3.55, -2.5, 0])
        # helium4-G: not «الجباية غائبة» (absolute) -- script: most
        # operations are in reality outside tax collection, not
        # exempt by law. Qualifier «أغلبها» stays on screen.
        tax = VGroup(big("أغلبها عملياً", size=58, color=CORAL),
                     big("خارج التحصيل", size=58, color=CORAL),
                     ).arrange(DOWN, buff=0.18)
        if tax.width > 4.9:
            tax.scale(4.9 / tax.width)
        tax.move_to([3.85, -2.35, 0])
        show(self, "S22", plate_mob, headline("تشتغل من برّه", size=66),
             [("عملياتها", halo, "fade"), ("مراكز", home, "pulse"),
              ("خارج", arcs, "draw"), ("البلاد", abroad, "rise"),
              ("التحصيل", tax, "rise")])


class S27SavingClaim(Scene):
    """Fix dec25: a closed armoured vault door in side light;
    150 alone as hero and one question. No brown coins, no rows.
    Cues: مية/وخمسين/مليون/توفير."""
    def construct(self):
        halo = CH02_PLATES.glow_mob((240, 180, 41), width=7.8, alpha=110)
        halo.move_to([3.85, 0.2, 0])
        cnt = counter(150, size=275, color=GOLD)
        if cnt.width > 6.1:
            cnt.scale(6.1 / cnt.width)
        cnt.move_to([3.7, 0.7, 0])
        unit = big("مليون دولار", size=64, color=CREAM)
        unit.move_to([3.7, -1.5, 0])
        question = question_row("توفير لو تخمين", size=72, color=CREAM,
                                qcolor=CORAL)
        if question.width > 7.8:
            question.scale(7.8 / question.width)
        question.move_to([0.55, 3.25, 0])
        plate_mob = CH02_PLATES.ext_plate("extra-sources/s27-vault-door-commons-joe-mabel.jpg",
                              darken=0.66, tint=0.2, focus=(0.4, 0.5),
                              zoom=1.12, sat=0.92, con=1.18,
                              crop=(0.0, 0.0, 0.88, 1.0),
                              scrims=(("right", 0.86, 0.6), ("bottom", 0.84, 0.44),
                                      ("top", 0.66, 0.38), ("left", 0.45, 0.4)))
        show(self, "S27", plate_mob, None,
             [("مية", halo, "fade"), ("وخمسين", cnt, "count"),
              ("مليون", unit, "rise"), ("توفير", question, "rise")])


class S28SalesNotProfit(Scene):
    """Fix 19b: ONE scene — bank card on laptop full bleed, ≠ hero,
    two glass plaques. No stitched collage.
    Cues: خمسة/مو/أرباح/صافي."""
    def construct(self):
        sales_lab = VGroup(money("5.6", "مليار دولار", GOLD, size=62),
                           big("مبيعات — حجم سنة واحدة", size=44, color=CREAM),  # helium2: no year asserted
                           ).arrange(DOWN, buff=0.22)
        if sales_lab.width > 5.0:  # helium2: label inside plaque
            sales_lab.scale(5.0 / sales_lab.width)
        pl_r = plaque(5.6, 2.5, color=GOLD)
        sales = VGroup(pl_r, sales_lab); sales.move_to([3.65, -2.2, 0])
        # helium5-A: treating 5.6 as one year's volume is an
        # assumption FOR THE COMPARISON (script: ونعاملها كحجم سنة
        # وحدة حتى نقارنها) -- badge straddling the plaque's top.
        badge_bg = RoundedRectangle(corner_radius=0.31, width=2.9,
                                    height=0.62, fill_color=CORAL,
                                    fill_opacity=0.97, stroke_width=0)
        badge_tx = big("افتراض للمقارنة", size=36, color=C.CREAM)
        if badge_tx.width > 2.6:
            badge_tx.scale(2.6 / badge_tx.width)
        badge = VGroup(badge_bg, badge_tx)
        badge.move_to([3.65, -0.95, 0])
        sales = Group(sales, badge)
        profit_lab = VGroup(big("الربح الصافي بعد الكلف", size=42, color=CREAM),
                            big("عليه الضريبة فقط", size=44, color=TEAL),
                            ).arrange(DOWN, buff=0.2)
        if profit_lab.width > 5.0:
            profit_lab.scale(5.0 / profit_lab.width)
        pl_l = plaque(5.6, 2.5, color=TEAL)
        profit = VGroup(pl_l, profit_lab); profit.move_to([-3.65, -2.2, 0])
        neq = bignum("≠", size=210, color=CORAL)
        neq.move_to([0, 0.45, 0])
        halo = CH02_PLATES.glow_mob((251, 113, 133), width=6.2, alpha=110)
        halo.move_to([0, 0.45, 0])
        plate_mob = CH02_PLATES.ext_plate("card_laptop.jpg", darken=0.62, tint=0.28,
                              focus=(0.45, 0.5), sat=1.14,
                              scrims=(("bottom", 0.88, 0.48), ("top", 0.76, 0.42)))
        show(self, "S28", plate_mob, headline("مبيعات مو أرباح", size=72),
             [("خمسة", sales, "rise"), ("مو", halo, "fade"),
              ("أرباح", neq, "pop"), ("صافي", profit, "rise")])
