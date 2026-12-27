"""Chapter 4 (S21-S30) — radical rebuild 2026-12-19 after independent
visual rejection (ch4 64.8). One transforming scene, one hero, one
hero colour + muted, very few words, no headline/corner template on
rebuilt shots, no section chip, logo top-left. Passing shots
(S22 S27 S28) kept, hero colour unified only.
Cue words: build/cues-ch02_04.md. Photos: SOURCES-ch02_04.md.
"""
import math
import random

from manim import (Group, DOWN, LEFT, RIGHT, UP, Circle, DashedVMobject,
                   Dot, Line, Polygon, Rectangle, RoundedRectangle, Scene,
                   VGroup)
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

from common import (CORAL, GOLD, SKY, TEAL, bar_chart_3d, frame_3d_safe,
                    headline, rtl_row)
from components.shot_helpers import (CH02_PLATES, H, W, bar_rect as bar,
                                     path_mob, plaque, question_row,
                                     shot_big as big, shot_bignum as bignum,
                                     shot_counter as counter, show_shot as show,
                                     stamp_mob, support_icon)
from theme import C

CREAM = C.CREAM
MUTED = C.TEXT_MUTED
_base = CH02_PLATES.base
_cover = CH02_PLATES.cover
_finish = CH02_PLATES.finish
_glow_at = CH02_PLATES.glow_at
_mob = CH02_PLATES.mob
_obj_mob = CH02_PLATES.obj_mob
_open = CH02_PLATES.open
_open_rel = CH02_PLATES.open
ext_plate = CH02_PLATES.ext_plate
glow2 = CH02_PLATES.glow_mob
phone_black = CH02_PLATES.phone_black
photo_obj = CH02_PLATES.photo_obj
plate = CH02_PLATES.plate


def money(value, unit, color, size=76):
    return rtl_row(bignum(value, size=size, color=color),
                   big(unit, size=size - 18, color=color), buff=0.3)


def big_hamza(text, size, color):
    """Hamza nesting for إ/أ/ؤ/ئ/آ is handled at the root inside arabic_text.ar()."""
    return big(text, size=size, color=color)


# ------------------------------------------------------------------ S21

def _compare_column(value, color, hero=False):
    """helium14-F1 root fix (STANDARDS 3): ONE clean comparison
    column -- a solid bar on a zero baseline, height strictly
    proportional to value on one shared scale. The old column was
    a tile of miniature container-photo crops whose baked-in
    lettering was unreadable noise at any size; a comparison bar
    carries no texture and no text of its own, the direct value
    label above it is the only reading. Hero column gets a light
    top cap; the rest stay muted so one column is the hero."""
    height = value * 0.50
    bar_mob = RoundedRectangle(
        corner_radius=0.09, width=1.78, height=height,
        fill_color=color, fill_opacity=1.0 if hero else 0.88,
        stroke_color=C.CREAM, stroke_width=2, stroke_opacity=0.28)
    cap = RoundedRectangle(
        corner_radius=0.07, width=1.62, height=0.17,
        fill_color=C.TEXT, fill_opacity=0.38 if hero else 0.16,
        stroke_width=0)
    cap.move_to([0, height / 2 - 0.16, 0])
    # depth without texture: one soft side sheen, same geometry
    # on every column, so the bars read as objects not flat
    # stickers -- never a horizontal band, which would read as a
    # stacked segment and falsify the proportion.
    sheen = RoundedRectangle(
        corner_radius=0.07, width=0.30, height=height - 0.24,
        fill_color=C.TEXT, fill_opacity=0.16 if hero else 0.10,
        stroke_width=0)
    sheen.move_to([-0.62, 0, 0])
    return VGroup(bar_mob, sheen, cap), height


def _liquid_column(width_units=2.5, height_units=5.2):
    """Tall column of glowing gold liquid: gradient, bubbles,
    glass highlight — the 5.6 مليار before it shrinks."""
    w, h = 560, 1160
    canvas = Image.new("RGBA", (w + 260, h + 260), (0, 0, 0, 0))
    glow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).rounded_rectangle([70, 60, w + 190, h + 200], 90,
                                           fill=(240, 180, 41, 84))
    canvas.alpha_composite(glow.filter(ImageFilter.GaussianBlur(56)), (0, 0))
    grad = Image.new("RGB", (w, h))
    gd = ImageDraw.Draw(grad)
    for yy in range(h):
        t = yy / h
        gd.line([0, yy, w, yy],
                fill=(int(255 - 58 * t), int(202 - 92 * t), int(84 - 48 * t)))
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w, h], 64, fill=255)
    body = grad.convert("RGBA")
    body.putalpha(mask)
    canvas.alpha_composite(body, (130, 110))
    d = ImageDraw.Draw(canvas, "RGBA")
    d.ellipse([130, 110, 130 + w, 110 + 120], fill=(255, 232, 160, 255))
    d.ellipse([130 + w * 0.22, 126, 130 + w * 0.58, 196],
              fill=(255, 250, 228, 180))
    random.seed(29)
    for _ in range(46):
        bx = random.uniform(170, 90 + w)
        by = random.uniform(300, 60 + h)
        br = random.uniform(7, 30)
        d.ellipse([bx - br, by - br, bx + br, by + br],
                  outline=(255, 244, 200, 130), width=4)
    hl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(hl).rounded_rectangle([w * 0.14, 30, w * 0.34, h - 40], 50,
                                         fill=(255, 255, 255, 58))
    hl.putalpha(Image.composite(hl.split()[3], Image.new("L", (w, h), 0), mask))
    canvas.alpha_composite(hl.filter(ImageFilter.GaussianBlur(16)), (130, 110))
    d = ImageDraw.Draw(canvas, "RGBA")
    d.rounded_rectangle([130, 110, 130 + w, 110 + h], 64,
                        outline=(255, 226, 150, 240), width=8)
    mob = _obj_mob(canvas, "liquid_col.png", width_units)
    mob.scale_to_fit_height(height_units)
    return mob

def _box_tower(width_units, height_px, seed, lean=0):
    """Tower of stacked cardboard boxes (real box texture crops)."""
    src = _open("boxes.jpg")
    random.seed(seed)
    tw = 560
    canvas = Image.new("RGBA", (tw + 240, height_px + 240), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (tw, 90), (0, 0, 0, 190))
    shadow.putalpha(Image.new("L", (tw, 90), 0))
    sm = Image.new("L", (tw, 90), 0)
    ImageDraw.Draw(sm).ellipse([0, 0, tw, 90], fill=255)
    shadow.putalpha(sm.filter(ImageFilter.GaussianBlur(24)))
    canvas.alpha_composite(shadow, (120, height_px + 96))
    y = height_px + 110
    while y > 120:
        bh = random.randint(150, 230)
        bw = tw - random.randint(0, 70)
        x0 = 120 + (tw - bw) // 2 + random.randint(-16, 16)
        cx = random.uniform(0.15, 0.6); cy = random.uniform(0.15, 0.6)
        box = src.crop((int(src.width * cx), int(src.height * cy),
                        int(src.width * (cx + 0.34)), int(src.height * (cy + 0.34))))
        box = box.resize((bw, bh), Image.LANCZOS)
        box = ImageEnhance.Brightness(box).enhance(random.uniform(0.82, 1.02))
        box = ImageEnhance.Color(box).enhance(1.05)
        mask = Image.new("L", (bw, bh), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, bw, bh], 12, fill=255)
        canvas.paste(box, (x0, y - bh), mask)
        d = ImageDraw.Draw(canvas, "RGBA")
        d.rounded_rectangle([x0, y - bh, x0 + bw, y], 12, outline=(46, 28, 12, 220), width=6)
        d.line([x0 + bw // 2, y - bh, x0 + bw // 2, y], fill=(70, 46, 20, 130), width=5)
        d.rectangle([x0 + bw // 2 - 26, y - bh, x0 + bw // 2 + 26, y], fill=(226, 205, 165, 84))
        d.line([x0, y - bh + 8, x0 + bw, y - bh + 8], fill=(255, 226, 170, 110), width=5)
        y -= bh - 6
    if lean:
        canvas = canvas.rotate(lean, resample=Image.BICUBIC, expand=True)
    return _obj_mob(canvas, f"tower_{seed}_{height_px}_{lean}.png", width_units)


class S21TradeJump(Scene):
    """helium14-F1 radical rebuild: three CLEAN columns on one zero
    baseline, one hero (5.6 gold, glowing), the rest muted; every
    column carries exactly two label lines on shared rows (date,
    then qualifier) at one size, and the 21-dinar unit-error
    verdict is one wide centred line under the whole comparison
    instead of a third crowded line under the left column alone.
    Honesty content unchanged: 4 حوالي, تشرين الأول 2026, الرقم
    بلا سنة محددة; 5.5 on 4 تشرين الثاني عن 2025; 5.6 on
    23 تشرين الثاني بالدولار بلا سنة مكررة; خبر 21 بالدينار
    خطأ وحدة مرجّح. Cues: 4/4v/5.5/5.5v/5.6/5.6v/مليارات/اختلفت."""
    def construct(self):
        base_y = -0.58
        # (cue, value, x, value colour, column colour, hero,
        #  date line, qualifier line)
        columns = [
            ("4", 4.0, 4.35, MUTED, C.INDIGO_SOFT, False,
             rtl_row(big("تشرين الأول", size=46, color=CREAM),
                     bignum("2026", size=48, color=CREAM), buff=0.18),
             big("الرقم بلا سنة محددة", size=42, color=MUTED)),
            ("5.5", 5.5, 0.0, CREAM, C.MUTED, False,
             rtl_row(bignum("4", size=48, color=CREAM),
                     big("تشرين الثاني", size=46, color=CREAM), buff=0.18),
             rtl_row(big("عن", size=44, color=CREAM),
                     bignum("2025", size=48, color=CREAM), buff=0.16)),
            ("5.6", 5.6, -4.35, GOLD, GOLD, True,
             rtl_row(bignum("23", size=48, color=GOLD),
                     big("تشرين الثاني", size=46, color=GOLD), buff=0.18),
             big("بالدولار بلا سنة مكررة", size=42, color=GOLD)),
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
                halo = glow2((240, 180, 41), width=5.4, alpha=115)
                halo.scale_to_fit_height(col_h + 1.7)
                halo.move_to([x, base_y + col_h / 2 + 0.3, 0])
                extra.append(halo)
            steps += [(label, col, "growy"),
                      (label + "v",
                       Group(val, date, qual, *extra), "count")]
        baseline = bar(12.4, 0.07, CREAM, opacity=0.8)
        baseline.move_to([0, base_y - 0.05, 0])
        unit = rtl_row(big("تقديرات متباينة", size=58, color=GOLD),
                       big("— التجارة الإلكترونية", size=40,
                           color=CREAM),
                       big("مليار دولار", size=46, color=GOLD), buff=0.28)
        if unit.width > 11.6:
            unit.scale(11.6 / unit.width)
        unit.move_to([0.85, 3.52, 0])
        # the verdict, one centred line at full width: balanced
        # against the whole comparison, never stacked under one
        # column.
        verdict = rtl_row(big("وخبر", size=46, color=CORAL),
                          bignum("21", size=50, color=CORAL),
                          big("تشرين الثاني بالدينار — خطأ وحدة مرجّح",
                              size=46, color=CORAL), buff=0.20)
        if verdict.width > 12.2:
            verdict.scale(12.2 / verdict.width)
        verdict.move_to([0, base_y - 2.02, 0])
        plate_mob = ext_plate("ch05_07/terminal_cranes.jpg", darken=0.34,
                              tint=0.46, blur=7, focus=(0.5, 0.42), sat=0.9,
                              scrims=(("top", 0.7, 0.4), ("bottom", 0.9, 0.5)))
        steps += [("مليارات", Group(chart_3d.base, baseline, unit), "rise"),
                  ("اختلفت", verdict, "rise")]
        show(self, "S21", plate_mob, None, steps)


class S21bDinarConversion(Scene):
    """helium10-A NEW shot at its spoken place (script line 15,
    right after the 21/23 split): «الأرجح إن الدينار خطأ وحدة
    بالنقل... لأن الرقم بالدينار، بسعر بيع المركزي للمصارف بسنة
    ألفين وخمسة وعشرين، ألف وتلثمية وعشرة، يساوي بس حوالي أربعة
    ملايين وتلثمية ألف دولار. يعني أربعة وتلاثة أعشار المليون».
    5.6 مليار دينار / 1310 = about 4.3 مليون دولار -- the dinar
    figure is three orders of magnitude away from the dollar one.
    Cues: الأرجح/بالدينار/ألف/يساوي/أربعة."""
    def construct(self):
        title = big("خطأ وحدة مرجّح", size=72, color=CORAL)
        if title.width > 7.5:
            title.scale(7.5 / title.width)
        title.move_to([0.4, 3.08, 0])
        # helium11-A: ONE pure equation, read right-to-left --
        # 5.6 مليار دينار ÷ 1,310 ← حوالي 4.3 مليون دولار.
        # Dates/qualifiers leave the equation for one quiet
        # bottom line; no verdict line, no «بس».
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
        if equation.width > 12.7:
            equation.scale(12.7 / equation.width)
        equation.move_to([0.15, 0.55, 0])
        halo = glow2((240, 180, 41), width=5.2, alpha=85)
        halo.move_to(result.get_center())
        # quiet bottom line: both dates with their qualifiers and
        # the rate's source/year, muted, one line.
        foot = rtl_row(
            bignum("21", size=40, color=MUTED),
            big("تشرين الثاني بالدينار عن", size=38, color=MUTED),
            bignum("2025", size=42, color=MUTED),
            bignum("·", size=40, color=MUTED),
            bignum("23", size=40, color=MUTED),
            big("بالدولار بلا سنة مكررة", size=38, color=MUTED),
            bignum("·", size=40, color=MUTED),
            big("سعر المركزي", size=38, color=MUTED),
            bignum("2025", size=42, color=MUTED), buff=0.18)
        if foot.width > 12.4:
            foot.scale(12.4 / foot.width)
        foot.move_to([0.4, -2.62, 0])
        plate_mob = ext_plate("s21b_dinar_exchange_rate.jpg",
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


def _invoice_obj(width_units, tilt, seed):
    w, h = 860, 1120
    canvas = Image.new("RGBA", (w + 260, h + 260), (0, 0, 0, 0))
    shadow = Image.new("RGBA", (w, h), (0, 0, 0, 205))
    sm = Image.new("L", (w, h), 0)
    ImageDraw.Draw(sm).rounded_rectangle([0, 0, w, h], 22, fill=255)
    shadow.putalpha(sm.filter(ImageFilter.GaussianBlur(36)))
    canvas.alpha_composite(shadow, (130, 156))
    paper = Image.new("RGBA", (w, h), (244, 235, 216, 255))
    d = ImageDraw.Draw(paper, "RGBA")
    random.seed(seed)
    for _ in range(1400):
        x, y = random.randrange(w), random.randrange(h)
        d.line([x, y, x + random.randint(4, 18), y + random.randint(-3, 3)],
               fill=(196, 176, 138, 42), width=1)
    d.rectangle([36, 36, w - 36, h - 36], outline=(150, 122, 74, 190), width=3)
    d.line([70, 300, w - 70, 300], fill=(178, 44, 44, 230), width=6)
    y = 400
    for i in range(9):
        ln = w - 180 - (i % 3) * 130
        d.rounded_rectangle([w - 90 - ln, y, w - 90, y + 22], 11, fill=(110, 98, 78, 72))
        y += 66
    # total box
    d.rounded_rectangle([70, h - 210, w - 70, h - 90], 16, outline=(178, 44, 44, 220), width=6)
    d.ellipse([w // 2 - 44, h - 182, w // 2 + 44, h - 118], fill=(178, 44, 44, 200))
    canvas.alpha_composite(paper, (130, 118))
    canvas = canvas.rotate(tilt, resample=Image.BICUBIC, expand=True)
    return _obj_mob(canvas, f"invoice_{seed}_{tilt}.png", width_units)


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
    """Fix3 dec25: a REAL hand holding a REAL phone is the hero
    (phone_blank.jpg, Santeri Viinamaki, CC BY-SA 4.0 -- see
    SOURCES-ch02_04.md fix3); the tax notification sits ON the
    phone screen at the phone's own tilt, sized to the screen.
    helium7-A: direct taxes separated from reported fees by a
    divider on the card -- «ضرائب على التطبيقات / دعم مباشر» vs
    «رسوم محددة / على التطبيقات العالمية / (منقول عنه)» (script:
    دعم فرض ضرائب على التطبيقات التكنولوجية، واننقل عنه هم دعم
    رسوم محددة على التطبيقات العالمية); stamp «لا فرض بلا
    قانون» (script: الضرائب والرسوم ما تنفرض ولا تنجبى إلا
    بقانون). Cues: فرض/ضرائب/رسوم/بقانون."""
    def construct(self):
        tilt = -0.23
        cx, cy = 0.43, 0.62
        halo = glow2((251, 113, 133), width=7.2, alpha=70)
        halo.move_to([cx, cy, 0])
        # helium10-A: notification enlarged ~18% so its small
        # lines read at phone size; it pops off the screen edge.
        note = Group(halo, _notification_card(cx, cy))
        note.rotate(tilt, about_point=[cx, cy, 0])
        note._from_shift = RIGHT * 1.6
        axis = (math.sin(-tilt), math.cos(-tilt))
        def on_screen(text, along, size=54):
            lab = big(text, size=size, color=C.AMBER_DARK)
            if lab.width > 2.25:
                lab.scale(2.25 / lab.width)
            lab.move_to([cx + axis[0] * along, cy + axis[1] * along, 0])
            lab.rotate(tilt)
            return lab
        def on_screen_col(text, along, size, color, maxw=2.3):
            lab = big(text, size=size, color=color)
            if lab.width > maxw:
                lab.scale(maxw / lab.width)
            lab.move_to([cx + axis[0] * along, cy + axis[1] * along, 0])
            lab.rotate(tilt)
            return lab
        tax_lab = on_screen_col("ضرائب على التطبيقات", 0.84, 62, C.AMBER_DARK, maxw=2.88)
        tax_sub = on_screen_col("دعم مباشر", 0.32, 58, C.DANGER, maxw=2.5)
        divider = Line([cx - 1.22, cy - 0.10, 0], [cx + 1.22, cy - 0.10, 0],
                       color=C.DANGER, stroke_width=5, stroke_opacity=0.55)
        divider.rotate(tilt, about_point=[cx, cy, 0])
        fee_lab = on_screen_col("رسوم محددة", -0.56, 60, C.AMBER_DARK, maxw=2.7)
        fee_sub = on_screen_col("على التطبيقات العالمية", -1.08, 44, C.AMBER_DARK, maxw=2.85)
        fee_note = on_screen_col("(منقول عنه)", -1.52, 48, C.DANGER, maxw=2.5)
        lab_r = Group(tax_lab, tax_sub)
        lab_l = Group(divider, fee_lab, fee_sub, fee_note)
        # helium12-A: red ink straight on the grey wall read at
        # low contrast -- brighter ink on a dark backing inside
        # the stamp's own border, same tilt, same place.
        stamp = stamp_mob(["لا فرض", "بلا قانون"], color=C.DANGER,
                          width=3.2, rot=0)
        stamp_back = RoundedRectangle(
            corner_radius=0.20, width=stamp.width + 0.16,
            height=stamp.height + 0.16, fill_color=C.SURFACE_DEEP,
            fill_opacity=0.92, stroke_color=C.DANGER, stroke_width=3,
            stroke_opacity=0.9)
        stamp = Group(stamp_back, stamp).rotate(-0.13)
        stamp.scale(3.55 / stamp.width)  # two lines: fit the wall
        stamp.move_to([4.85, -1.3, 0])
        plate_mob = ext_plate("ch08_10/phone_blank.jpg", darken=0.64,
                              tint=0.3, sat=1.12,
                              crop=(0.02, 0.16, 0.894, 0.814),
                              scrims=(("bottom", 0.86, 0.44), ("top", 0.6, 0.34),
                                      ("right", 0.5, 0.42), ("left", 0.45, 0.4)))
        show(self, "S23", plate_mob, None,
             [("فرض", note, "from"),
              ("ضرائب", lab_r, "rise"), ("رسوم", lab_l, "rise"),
              ("بقانون", stamp, "stamp")])


class S24SocialAds(Scene):
    """Mustafa 2026-12-26: NO drawn floating phone, and «إعلانات»
    never inside a phone. Radical clean: the real empty desk, lone
    chair and real laptop in the photo carry the shot; «إعلانات /
    سوشال ميديا» is a big external title on the empty wood right,
    «بلا مكاتب محلية معلنة بالعراق» bottom-left (helium4-G: full
    qualifier, meaningless pink arrow deleted).
    (S23 keeps its real hand-held phone.) helium5-A: the empty
    middle chair now carries the shot's energy -- three glowing
    ad medallions stream from the laptop out to the left with
    «أموالها لبرّا» (script: أموال إعلاناتها تطلع لبرّا البلد).
    Cues: إعلانات/ميديا/بلا/مكاتب/لبرّا."""
    def construct(self):
        halo = glow2((255, 190, 110), width=7.6, alpha=72)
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
        plate_mob = ext_plate("extra-sources/s24-empty-desk-commons-luca-bravo.jpg",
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
            photo = photo_obj(rel, width=3.5, ratio=1.2, rim=color,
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
        plate_mob = ext_plate("ch05_07/baghdad_path.jpg", darken=0.42,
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
    img = _base("kirkuk_bazaar2.jpg", 0.40, 0.36, focus=(0.42, 0.6), sat=0.58,
                blur=6, crop=(0.0, 0.34, 1.0, 1.0))
    # warm shopfront light pool on the left where cash changes hands
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer, "RGBA")
    d.ellipse([int(-0.102 * W), int(0.292 * H), int(0.383 * W), H], fill=(255, 196, 100, 34))
    layer = layer.filter(ImageFilter.GaussianBlur(int(110 * W / 2560)))
    img = Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")
    img = _glow_at(img, int(0.320 * W), int(0.528 * H), int(0.242 * W), (255, 196, 100), 44)
    img = _glow_at(img, int(0.723 * W), int(0.486 * H), int(0.297 * W), (45, 212, 191), 38)
    return _mob(_finish(img, (("bottom", 0.78, 0.48), ("top", 0.78, 0.44),
                              ("right", 0.55, 0.42), ("left", 0.45, 0.40))),
                "scene_s26_helium12_4k.jpg")


def _cash_fan(width_units=2.6):
    canvas = Image.new("RGBA", (900, 620), (0, 0, 0, 0))
    for i, ang in enumerate((-26, -13, 0, 13, 26)):
        note = Image.new("RGBA", (520, 270), (0, 0, 0, 0))
        d = ImageDraw.Draw(note, "RGBA")
        tone = [(64, 140, 92), (84, 160, 104), (104, 178, 116), (84, 160, 104), (64, 140, 92)][i]
        d.rounded_rectangle([0, 0, 520, 270], 18, fill=tone + (255,),
                            outline=(230, 255, 235, 220), width=6)
        d.ellipse([190, 45, 330, 225], outline=(240, 255, 244, 200), width=7)
        d.ellipse([238, 92, 282, 178], fill=(240, 255, 244, 190))
        for cx, cy in ((52, 52), (468, 52), (52, 218), (468, 218)):
            d.ellipse([cx - 30, cy - 30, cx + 30, cy + 30], outline=(240, 255, 244, 170), width=5)
        note = note.rotate(ang, resample=Image.BICUBIC, expand=True)
        canvas.alpha_composite(note, (450 - note.width // 2, 560 - note.height))
    return _obj_mob(canvas, "cash_fan.png", width_units)


def _cash_blend(width_units=4.7):
    """helium10-A: ONE bundle row only -- the old crop carried the
    second stacked row, which read as a mirrored reflection under
    an ellipse mask. Tight crop on the top bundle, feathered
    rounded-rectangle mask (no ellipse bite), street-matched grade
    (slightly desaturated/darkened), no tilt against the street."""
    src = _open_rel("iraqi_dinar_bundles_crop.jpg")
    src = src.crop((int(src.width * 0.15), int(src.height * 0.05),
                    int(src.width * 0.80), int(src.height * 0.63)))
    img = _cover(src, 1300, 620, focus=(0.45, 0.5))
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
    return _obj_mob(canvas, "cash_blend_helium10.png", width_units)


class S26MarketReality(Scene):
    """Fix dec25: dinar bundles at a real Kirkuk market (left)
    against a black phone (right). helium4-G: «تم الدفع» + green
    check deleted -- they claimed a solved digital payment; the
    script asks how collection works from a cash-on-delivery
    seller. Phone now asks «الجباية شلون؟», cash is «كاش عند الباب».
    Cues: بائع/ياخذ/دفع/الاستلام."""
    def construct(self):
        # helium8-A radical rebuild: bright market, the seller named
        # (script: بائع سوشال ميديا ياخذ دفع عند الاستلام), the cash
        # as a real rectangular bundle photograph tilted on the
        # doorstep -- no circular composite disc -- and its label
        # on a plaque under it, clear of the frame bottom.
        seller = big("بائع سوشال ميديا", size=62, color=CREAM)
        if seller.width > 5.2:
            seller.scale(5.2 / seller.width)
        seller.move_to([-2.62, 2.82, 0])
        # helium12-A: hero halos + a size step for phone and cash
        phone_halo = glow2((45, 212, 191), width=6.2, alpha=95)
        phone_halo.move_to([4.15, 0.35, 0])
        phone = phone_black(width=3.35, rim=(45, 212, 191), tilt=3)
        phone.move_to([4.15, 0.35, 0])
        phone = Group(phone_halo, phone)
        # two lines INSIDE the screen (one line overflowed it)
        paid = VGroup(big("الجباية", size=66, color=CORAL),
                      big("شلون؟", size=66, color=CORAL),
                      ).arrange(DOWN, buff=0.22)
        if paid.width > 2.0:
            paid.scale(2.0 / paid.width)
        paid.move_to([4.15, 0.45, 0]).rotate(0.052)
        cash_halo = glow2((240, 180, 41), width=7.0, alpha=90)
        cash_halo.move_to([-3.55, -0.42, 0])
        cash = _cash_blend(width_units=5.15)
        cash.move_to([-3.55, -0.42, 0])
        cash = Group(cash_halo, cash)
        cash._from_shift = RIGHT * 1.6  # starts right of place, moves left (RTL)
        lab = big("كاش عند الباب", size=72, color=GOLD)
        if lab.width > 4.4:
            lab.scale(4.4 / lab.width)
        lab.move_to([-3.55, -2.72, 0])
        lab_glow = glow2((240, 180, 41), width=6.4, alpha=84)
        lab_glow.move_to([-3.55, -2.72, 0])
        lab_grp = Group(lab_glow, lab)
        plate_mob = _s26_plate()
        show(self, "S26", plate_mob, None,
             [("بائع", Group(seller, phone), "pop"),
              ("ياخذ", paid, "rise"),
              ("دفع", cash, "from"), ("الاستلام", lab_grp, "rise")])


def _funnel_obj(width_units=7.6):
    w, h = 1500, 1050
    canvas = Image.new("RGBA", (w + 300, h + 300), (0, 0, 0, 0))
    glow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([150, 60, w + 150, h + 240], fill=(240, 180, 41, 74))
    canvas.alpha_composite(glow.filter(ImageFilter.GaussianBlur(80)), (0, 0))
    body = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(body, "RGBA")
    # glass funnel: wide mouth -> narrow stem
    mouth = [(60, 90), (w - 60, 90), (w // 2 + 90, 760), (w // 2 + 90, h - 40),
             (w // 2 - 90, h - 40), (w // 2 - 90, 760)]
    d.polygon(mouth, fill=(170, 220, 255, 40), outline=(200, 235, 255, 235), width=10)
    # gold liquid filling upper funnel
    liq = [(120, 150), (w - 120, 150), (w // 2 + 210, 600), (w // 2 - 210, 600)]
    grad = Image.new("RGB", (w, h))
    gd = ImageDraw.Draw(grad)
    for y in range(h):
        t = y / h
        gd.line([0, y, w, y], fill=(int(255 - 46 * t), int(196 - 70 * t), int(74 - 40 * t)))
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).polygon(liq, fill=255)
    body.paste(grad, (0, 0), mask)
    d = ImageDraw.Draw(body, "RGBA")
    d.ellipse([120, 118, w - 120, 196], fill=(255, 226, 150, 255))
    d.ellipse([w * 0.30, 132, w * 0.52, 172], fill=(255, 250, 226, 170))
    # sieve bands across the funnel
    for yy, half in ((470, 470), (640, 300)):
        d.line([w // 2 - half, yy, w // 2 + half, yy], fill=(230, 245, 255, 235), width=9)
        for x in range(w // 2 - half + 26, w // 2 + half, 52):
            d.line([x, yy - 16, x, yy + 16], fill=(230, 245, 255, 170), width=5)
    # glass highlight + cylindrical shading for depth
    shade = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    for x in range(w):
        t = abs(x - w / 2) / (w / 2)
        sd.line([x, 0, x, h], fill=(30, 10, 60, int(120 * t * t)))
    smask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(smask).polygon(mouth, fill=255)
    shade.putalpha(Image.composite(shade.split()[3], Image.new("L", (w, h), 0), smask))
    body = Image.alpha_composite(body, shade)
    hl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(hl).polygon([(w * 0.30, 110), (w * 0.42, 110),
                                (w * 0.50, 740), (w * 0.44, 740)],
                               fill=(255, 255, 255, 52))
    hl.putalpha(Image.composite(hl.split()[3], Image.new("L", (w, h), 0), smask))
    body = Image.alpha_composite(body, hl.filter(ImageFilter.GaussianBlur(14)))
    canvas.alpha_composite(body, (150, 130))
    return _obj_mob(canvas, "funnel_r2.png", width_units)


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
    mob = _obj_mob(canvas, key, width_u)
    mob.move_to([(x_right + x_left) / 2, -0.6, 0])
    return mob


class S29TheMath(Scene):
    """Fix3 dec25: the calculation as ONE right-to-left reading path
    over a real Kirkuk market: a gold dollar stream starts
    wide at 5.6 مليار (right), narrows through two sieve gates
    (هامش ٪10, then ضريبة ٪15) and ends thin at 84 مليون (left).
    No waterfall, no droplet, no corner elements.
    Cues: خمسة/هامش/ضريبة/الناتج/مليون."""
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
        gate2 = gate(-2.0, 1.2, CORAL, "ضريبة شركات عامة", "%15",
                     sub="افتراض — مو قاعدة لكل بائع",
                     label_size=29, pct_size=42, sub_size=24, tag_x=-2.28)
        # helium12-A: air between the funnel's end, the «=» and
        # the 84 -- the equals touched the 4 before. Equals a
        # step smaller, result a step narrower and shifted left,
        # so a measured gap stands on both sides of «=».
        eq = bignum("=", size=96, color=CREAM)
        eq.move_to([-2.28, 0.92, 0])
        halo = glow2((240, 180, 41), width=4.8, alpha=110)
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
        plate_mob = ext_plate("kirkuk_bazaar.jpg", darken=0.38, tint=0.40,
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
    """helium8-A NEW shot at its spoken place (script line 19, right
    after the 84/168 scenario): «وحتى لو كل المبيعات ربح صافي خاضع
    هنا، وهذا فرض المستحيل، الضريبة ثمانمية وأربعين مليون: أقل من
    مليار بمية وستين مليون». Hero 840 against a مليار track; the
    160 gap is hatched coral. Numbers only from the script.
    Cues: المستحيل/ثمانمية/أقل."""
    def construct(self):
        title = big("فرض المستحيل", size=84, color=CORAL)
        if title.width > 6.5:
            title.scale(6.5 / title.width)
        title.move_to([0.4, 3.05, 0])
        sub = big("كل المبيعات ربح صافي خاضع هنا", size=46, color=CREAM)
        if sub.width > 8.5:
            sub.scale(8.5 / sub.width)
        sub.move_to([0.4, 2.12, 0])
        halo = glow2((251, 113, 133), width=8.4, alpha=95)
        halo.move_to([0.4, 0.55, 0])
        hero = rtl_row(counter(840, size=250, color=GOLD, decimals=0),
                       big("مليون دولار", size=72, color=GOLD), buff=0.34)
        if hero.width > 8.6:
            hero.scale(8.6 / hero.width)
        hero.move_to([0.4, 0.55, 0])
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
        # helium11-A: the 160 gap is EMPTY and dotted -- hollow
        # dashed coral outline, faint hatch, NO word crammed
        # inside it; its only label sits below (helium12-A).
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
        # helium12-A: «أقل بـ160 مليون» (script: أقل من مليار بمية
        # وستين مليون) -- the old «−160 مليون» read visually as
        # «160− مليون», minus stranded between number and unit.
        gap_lab = rtl_row(big("أقل بـ", size=54, color=CORAL),
                          bignum("160", size=66, color=CORAL),
                          big("مليون", size=54, color=CORAL), buff=0.22)
        gap_lab.move_to([gap_cx, -2.72, 0])
        leader = Line([gap_cx, track_y - 0.46, 0],
                      [gap_cx, -2.34, 0], color=CORAL,
                      stroke_width=4, stroke_opacity=0.6)
        # helium11-A: a clear end boundary where the «1 مليار»
        # track stops -- tall cream tick at the track's left end,
        # labelled «1 مليار» beyond it.
        end_x = right_x - track_w
        boundary = Line([end_x, track_y + 0.66, 0],
                        [end_x, track_y - 0.66, 0], color=CREAM,
                        stroke_width=8)
        billion_lab = rtl_row(bignum("1", size=52, color=CREAM),
                              big("مليار", size=46, color=CREAM), buff=0.18)
        billion_lab.next_to(boundary, LEFT, buff=0.28)
        # blurred bazaar, not the calculator photo: its screen
        # showed an unspoken 5,885 behind the hero (helium8-A audit)
        plate_mob = ext_plate("s29b_ecommerce_tax_ceiling.jpg", darken=0.42, tint=0.36,
                              focus=(0.42, 0.55), blur=7, sat=1.0,
                              scrims=(("bottom", 0.88, 0.48),
                                      ("top", 0.8, 0.42)))
        show(self, "S29b", plate_mob, None,
             [("المستحيل", Group(title, sub, halo), "rise"),
              ("ثمانمية", Group(hero, track, fill), "count"),
              ("أقل", Group(gap, leader, gap_lab, boundary,
                            billion_lab), "pop")])


# ------------------------------------------------- passing, colour-unified
class S22OutsideTax(Scene):
    """Passing shot kept; hero gold home, arcs muted, tax coral."""
    def construct(self):
        plate_mob = plate("earth_night.jpg", darken=0.78, tint=0.2,
                          focus=(0.52, 0.42), sat=1.2,
                          scrims=(("bottom", 0.92, 0.55), ("top", 0.85, 0.42),
                                  ("left", 0.65, 0.45)))
        home = Dot([0.5, 1.05, 0], radius=0.22, color=GOLD)
        halo = glow2((240, 180, 41), width=5.6, alpha=125)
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
        halo = glow2((240, 180, 41), width=7.8, alpha=110)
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
        plate_mob = ext_plate("extra-sources/s27-vault-door-commons-joe-mabel.jpg",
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
        halo = glow2((251, 113, 133), width=6.2, alpha=110)
        halo.move_to([0, 0.45, 0])
        plate_mob = ext_plate("card_laptop.jpg", darken=0.62, tint=0.28,
                              focus=(0.45, 0.5), sat=1.14,
                              scrims=(("bottom", 0.88, 0.48), ("top", 0.76, 0.42)))
        show(self, "S28", plate_mob, headline("مبيعات مو أرباح", size=72),
             [("خمسة", sales, "rise"), ("مو", halo, "fade"),
              ("أرباح", neq, "pop"), ("صافي", profit, "rise")])
