"""Chapters 5-7 kit + S31-S36 — institutional budget and decree choreography."""
from manim import (DOWN, LEFT, UP, Arrow, Circle, DashedLine, Dot, Group,
                   Line, RoundedRectangle, Scene, SVGMobject as _SVG, VGroup)
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

from common import (CORAL, FA as _FA, GOLD, INDIGO_RGB as INDIGO, SKY, TEAL,
                    _flatten as _flat, big, bignum, clamp_safe, clear_of, fit,
                    frame_3d_safe, load_icon, pct_mark, pill, qmark,
                    radial_gauge_3d, rtl_row)
from components.shot_helpers import (CH05_PLATES, H, W, cine_cued as cine,
                                     container)
from theme import C

CREAM = C.CREAM
SHADOW = C.SHADOW
INK = C.SURFACE
_cover = CH05_PLATES.cover
_grade = CH05_PLATES.grade
_mob = CH05_PLATES.mob
_open = CH05_PLATES.open
_scrim = CH05_PLATES.scrim
_vignette = CH05_PLATES.vignette
clean_photo = CH05_PLATES.clean_photo
fg = CH05_PLATES.fg
glow_ellipse = CH05_PLATES.glow_ellipse
glow_mob = CH05_PLATES.glow_mob
photo_card = CH05_PLATES.photo_card_rounded
plate = CH05_PLATES.plate
plate2 = CH05_PLATES.plate2


def plate_crop(name, crop, **kwargs):
    return CH05_PLATES.plate2(name, crop=crop, **kwargs)


def container_plate(darken=0.30, tint=0.38, sat=0.55, blur=4.0):
    """fix3 S34: the lifted white container itself is the canvas.
    The carrier brand is painted out with the container's own row
    colours (ribs redrawn over the paint), so no foreign brand
    text ever stands behind the figure.
    helium12-A: graded hard down into indigo calm (S31/S33
    identity) -- strong dimming, low saturation, soft blur and
    scrims on all sides; the container is place, not hero."""
    import numpy as np
    src = _open("container_lift.jpg")
    if src.width >= 5850 and src.height >= 3706:
        src = src.crop((150, 500, 5850, 3706))
    else:
        src = src.crop((int(src.width * 0.025), int(src.height * 0.125),
                        int(src.width * 0.975), int(src.height * 0.925)))
    img = src.resize((W, H), Image.LANCZOS)
    x0, y0, x1, y1 = int(.085 * W), int(.425 * H), int(.862 * W), int(.735 * H)
    reg = np.asarray(img.crop((x0, y0, x1, y1))).astype(np.int16)
    r, g, b = reg[:, :, 0], reg[:, :, 1], reg[:, :, 2]
    mask = (r - g > 14) & (r - b > 14)
    # dilate the brand mask so anti-aliased letter edges go too
    m_img = Image.fromarray((mask * 255).astype("uint8"))
    mask = np.asarray(m_img.filter(ImageFilter.GaussianBlur(5))) > 24
    out = reg.copy()
    rng = np.random.default_rng(7)
    for yy in range(reg.shape[0]):
        keep = ~mask[yy]
        if keep.sum() > 20:
            fill = np.percentile(reg[yy, keep], 85, axis=0)
            n = int(mask[yy].sum())
            out[yy, mask[yy]] = fill + rng.integers(-6, 7, size=(n, 3))
    reg_img = Image.fromarray(np.clip(out, 0, 255).astype("uint8"))
    d = ImageDraw.Draw(reg_img, "RGBA")
    side_w = int(reg_img.width * 0.905)
    for i in range(30):
        x = int((i + 0.5) * side_w / 30)
        d.line([(x, 18), (x, reg_img.height - 18)],
               fill=(120, 128, 130, 52), width=5)
        d.line([(x + 4, 18), (x + 4, reg_img.height - 18)],
               fill=(255, 255, 255, 42), width=3)
    # paste only inside the container's sloped silhouette
    poly = Image.new("L", reg_img.size, 0)
    ImageDraw.Draw(poly).polygon(
        [(0, 30), (reg_img.width, 0), (reg_img.width, reg_img.height),
         (0, reg_img.height)], fill=255)
    img.paste(reg_img, (x0, y0), poly.filter(ImageFilter.GaussianBlur(2)))
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(blur))
    img = ImageEnhance.Color(img).enhance(sat)
    img = ImageEnhance.Contrast(img).enhance(1.06)
    img = ImageEnhance.Brightness(img).enhance(darken)
    img = Image.blend(img, Image.new("RGB", img.size, INDIGO), tint)
    bot = ImageEnhance.Brightness(
        img.filter(ImageFilter.GaussianBlur(12))).enhance(0.55)
    grad = Image.new("L", (1, H), 0)
    for yy in range(H):
        t = min(1.0, max(0.0, (yy / H - 0.72) / 0.12))
        grad.putpixel((0, yy), int(242 * t))
    img = Image.composite(bot, img, grad.resize((W, H)))
    img = _vignette(img)
    for side, a, f in (("top", 0.82, 0.46), ("bottom", 0.88, 0.52),
                       ("left", 0.62, 0.48), ("right", 0.62, 0.48)):
        img = _scrim(img, side, a, f)
    return _mob(img, f"helium12|container_plate|{darken}|{tint}|{sat}|{blur}")

class S31Accounts2025(Scene):
    """heliumB dec26: the unspoken 1510 «اليوم للمصارف» column is
    deleted from the screen (script untouched). The spoken 1310
    stands alone, centred, named «بسعر 2025» so it never reads as
    today's rate. Cue keys unchanged."""
    def construct(self):
        plate_mob = plate("extra-sources/s31-dollar-bundles-pexels-john-guccione.jpg", focus=(0.5, 0.45),
                          darken=0.52, tint=0.22,
                          scrims=(("bottom", 0.78, 0.42), ("top", 0.68, 0.36),
                                  ("left", 0.6, 0.5), ("right", 0.6, 0.5)))
        label = big("سعر بيع المركزي للمصارف", size=58, color=CREAM)
        fit(label, 9.0).move_to([0.3, 3.18, 0])
        # helium8-A: «بسعر 2025» integrated directly under the title
        # as its second line (same centre, no underline, no side
        # offset), still clear of the 1,310 hero below. Script:
        # بسعر بيع المركزي للمصارف بسنة ألفين وخمسة وعشرين، ألف
        # وتلثمية وعشرة.
        # helium9-A: no repeated «سعر» -- the title already says it
        year = rtl_row(big("لعام", size=44, color=TEAL),
                       bignum("2025", size=52, color=TEAL), buff=0.24)
        # helium9-audit-B: 2.38 put the ي dots of «المركزي» on the
        # top of «2025»; dropped clear of the title, hero untouched.
        year.move_to([0.3, 2.20, 0])
        hero = bignum("1,310", size=235, color=GOLD)  # helium6-A separator
        hero.move_to([0.3, -0.12, 0])
        stamp = big("دنانير للدولار", size=60, color=CREAM)
        # helium9-audit-B: -1.92 put the hero comma's tail on the
        # top of a letter in «للدولار»; unit line dropped clear.
        stamp.move_to([0.3, -2.10, 0])
        cine(self, plate_mob,
             [(label, "grow", "s31.label"),
              (year, "up", "s31.hero"), (hero, "grow", "s31.hero"),
              (stamp, "grow", "s31.unit")])

class S32OilShare(Scene):
    """True-3D extruded oil-share radial gauge (88% oil vs 12% non-oil) over 4K oilfield plate."""
    def construct(self):
        plate_mob = plate("oilfield.jpg", focus=(0.5, 0.42), darken=0.58,
                          tint=0.14, scrims=(("bottom", 0.45, 0.30),))
        cx, cy = 2.45, 0.05
        gauge_3d = radial_gauge_3d(
            0.88,
            outer_radius=2.15,
            inner_radius=1.52,
            depth=0.42,
            color=GOLD,
            track_color=TEAL,
            center_label="88%",
            subtitle="النفط من الإيرادات 2025",
            label_size=64,
            subtitle_size=40,
            tilt_deg=(14, -14),
        )
        frame_3d_safe(gauge_3d)
        gauge_3d.move_to([cx, cy, 0])
        oil_ic = load_icon("fuel-pump-fill", pack="bootstrap", color=GOLD, height=0.58)
        oil_ic.next_to(gauge_3d, UP, buff=0.18)
        other = rtl_row(
            load_icon("pie-chart-fill", pack="bootstrap", color=TEAL, height=0.56),
            big("غير النفط حوالي", size=54, color=TEAL),
            bignum("12", size=82, color=TEAL),
            bignum("%", size=72, color=TEAL),
            buff=0.24,
        )
        fit(other, 4.9).move_to([-3.65, 1.45, 0])
        clamp_safe(other)
        leader = Line([other.get_right()[0] + 0.18, 1.45, 0], [cx - 1.55, cy + 1.35, 0],
                      color=TEAL, stroke_width=5)
        cine(self, plate_mob,
             [(gauge_3d, "grow", "s32.ring"),
              (oil_ic, "fade", "s32.centre"),
              (leader, "create", "s32.leader"),
              (other, "right", "s32.other")])





class S33NonOilTotal(Scene):
    """helium9-A: one balanced RTL phrase -- «حوالي 15» on the same
    baseline as «تريليون دينار», nothing hanging. «غير نفطية — منها
    الكمارك» large and glowing in clear dark water below the ship,
    plate darkened/softened so no word fights the hull."""
    def construct(self):
        plate_mob = plate2("portcrane.jpg", focus=(0.5, 0.42), darken=0.36,
                           tint=0.30, sat=0.85, blur=2.2,
                           scrims=(("top", 0.80, 0.46), ("right", 0.72, 0.52),
                                   ("left", 0.72, 0.52),
                                   ("bottom", 0.86, 0.52)),
                           glow=(0.5, 0.38, (45, 212, 191), 36))
        main = rtl_row(big("حوالي", size=58, color=CREAM),
                       bignum("15", size=186, color=TEAL), buff=0.34)
        main.move_to([4.20, 1.62, 0])
        # helium11-B: 2025 leaves the top-right corner; it rides
        # above the main figure, right-aligned with it.
        year = bignum("2025", size=44, color=GOLD)
        year.next_to(main, UP, buff=0.42)
        unit = big("تريليون دينار", size=98, color=CREAM)
        fit(unit, 6.2).move_to([-2.55, 1.62, 0])
        customs = big("غير نفطية — منها الكمارك", size=66, color=GOLD)
        fit(customs, 8.2).move_to([0.2, -0.72, 0])
        customs_glow = glow_mob((240, 180, 41), width=9.5, alpha=92)
        customs_glow.move_to([0.2, -0.72, 0])
        # helium12-A: approx line a size step larger. Direction
        # verified on the still: «≈» stands visually RIGHT of the
        # digits (RTL first, the «حوالي» position, as in «حوالي
        # 15» above) -- this is the house direction to apply in
        # S106 as well; it is NOT left of the number here.
        approx = rtl_row(big("≈", size=56, color=GOLD),
                         bignum("11.5", size=94, color=GOLD),
                         big("مليار دولار", size=60, color=CREAM), buff=0.26)
        fit(approx, 7.4).move_to([0.2, -2.22, 0])
        cine(self, plate_mob,
             [(year, "fade", "s33.year"), (main, "zoom", "s33.hero"),
              (unit, "zoom", "s33.hero"),
              (customs_glow, "fade", "s33.customs"),
              (customs, "up", "s33.customs"),
              (approx, "up", "s33.approx")])

class S33bHalfOilDay(Scene):
    """helium8-A NEW shot at its spoken place (script line 21, after
    the non-oil total, before customs): «وإيراد النفط ذاك، إذا
    قسمناه على أيام السنة، يعادل تقريباً ميتين وثمانية وعشرين
    مليون دولار باليوم. فالأربعة وثمانين مليون أقل من نص يوم
    نفطي واحد». Two honest RTL bars on one scale; a dashed line
    marks نصف يوم on the 228 bar and the 84 bar ends before it.
    Numbers only from the script (84, 228).
    Cues: s33b.day «ميتين» / s33b.tax «فالأربعة» / s33b.half «نص»."""
    def construct(self):
        plate_mob = plate2("s33b_half_oil_day_export.jpg", focus=(0.5, 0.45),
                           darken=0.5, tint=0.26, sat=0.95, blur=2.5,
                           scrims=(("top", 0.72, 0.44),
                                   ("bottom", 0.74, 0.44)),
                           glow=(0.62, 0.4, (240, 180, 41), 40))
        title = big("يوم نفطي واحد", size=60, color=GOLD)
        fit(title, 6.5).move_to([0.4, 3.32, 0])
        right_x, track_w = 4.6, 8.8
        # 228 bar (full track), gold
        day_y = 1.35
        day_track = RoundedRectangle(corner_radius=0.14, width=track_w,
                                     height=0.95, fill_color=C.SURFACE_DEEP,
                                     fill_opacity=0.9, stroke_color=CREAM,
                                     stroke_width=3, stroke_opacity=0.65)
        day_track.move_to([right_x - track_w / 2, day_y, 0])
        day_fill = RoundedRectangle(corner_radius=0.14, width=track_w,
                                    height=0.95, fill_color=GOLD,
                                    fill_opacity=0.97, stroke_width=0)
        day_fill.move_to([right_x - track_w / 2, day_y, 0])
        # helium9-A: script says «يعادل تقريباً» -- حوالي on screen
        day_lab = rtl_row(big("حوالي", size=52, color=CREAM),
                          bignum("228", size=96, color=GOLD),
                          big("مليون دولار باليوم", size=48, color=CREAM),
                          buff=0.3)
        fit(day_lab, 8.4).move_to([0.4, 2.42, 0])
        # half-day dashed marker at the midpoint of the 228 bar
        half_x = right_x - track_w / 2
        # two segments: the line never strikes through the 84 label
        half_line = VGroup(
            DashedLine([half_x, day_y + 0.58, 0], [half_x, 0.62, 0],
                       color=CREAM, stroke_width=6, dash_length=0.16),
            DashedLine([half_x, -0.36, 0], [half_x, -1.50, 0],  # helium12-audit-1: clear of «نصف يوم»
                       color=CREAM, stroke_width=6, dash_length=0.16))
        half_lab = big("نصف يوم", size=46, color=CREAM)
        half_lab.move_to([half_x, -2.02, 0])
        # 84 bar at honest scale (84/228 of the track), sky
        tax_y = -0.85
        tax_w = track_w * 84 / 228
        tax_track = RoundedRectangle(corner_radius=0.14, width=track_w,
                                     height=0.95, fill_color=C.SURFACE_DEEP,
                                     fill_opacity=0.9, stroke_color=CREAM,
                                     stroke_width=3, stroke_opacity=0.65)
        tax_track.move_to([right_x - track_w / 2, tax_y, 0])
        tax_fill = RoundedRectangle(corner_radius=0.14, width=tax_w,
                                    height=0.95, fill_color=SKY,
                                    fill_opacity=0.98, stroke_color=CREAM,
                                    stroke_width=3, stroke_opacity=0.9)
        tax_fill.move_to([right_x - tax_w / 2, tax_y, 0])
        tax_lab = rtl_row(bignum("84", size=96, color=SKY),
                          big("مليون — أقل من نصف يوم نفطي", size=48,
                              color=CREAM), buff=0.3)
        fit(tax_lab, 8.5).move_to([0.4, 0.12, 0])
        cine(self, plate_mob,
             [(title, "grow", "s33b.day"),
              (day_lab, "grow", "s33b.day"),
              (Group(day_track, day_fill), "bar", "s33b.day"),
              (tax_lab, "grow", "s33b.tax"),
              (Group(tax_track, tax_fill), "bar", "s33b.tax"),
              (half_line, "create", "s33b.half"),
              (half_lab, "grow", "s33b.half")])


class S34CustomsAlone(Scene):
    """helium12-A radical redesign: the bright daylight container
    with white sticker rectangles is gone. Same identity as S31/
    S33 -- a real customs plate dimmed hard into indigo calm, one
    gold hero line «2.4–2.6 تريليون دينار» on a single baseline
    with no backing rectangle at all, «الكمارك وحدها 2025» above,
    the reported-figures tag and «أكثر من 1.8 مليار دولار» below.
    Cue keys unchanged: cables/box/hero/approx/quay_gold/quay_rest.
    """
    def construct(self):
        # brand painted out inside container_plate, then dimmed
        # hard -- never the raw plate (foreign brand text showed
        # behind the hero line on the first helium12-A render)
        plate_mob = container_plate()
        label = big("الكمارك وحدها", size=64, color=GOLD)
        year = bignum("2025", size=56, color=CREAM)
        head = rtl_row(label, year, buff=0.34)
        fit(head, 7.5).move_to([0.35, 3.12, 0])
        # one elegant visual line: range right, unit left, shared
        # baseline, nothing behind either -- the dimmed plate and
        # a soft gold halo carry the contrast (S31/S33 identity).
        hero = bignum("2.4–2.6", size=210, color=GOLD)
        unit = big("تريليون دينار", size=92, color=CREAM)
        line = rtl_row(hero, unit, buff=0.44, aligned_edge=DOWN)
        fit(line, 11.6).move_to([0.35, 0.62, 0])
        hero_glow = glow_mob((240, 180, 41), width=10.5, alpha=88)
        hero_glow.move_to([0.35, 0.62, 0])
        rail = Line([-4.15, -0.62, 0], [4.85, -0.62, 0], color=GOLD,
                    stroke_width=6, stroke_opacity=0.9)
        # the 2.4-2.6 range is reported figures that differ
        # between reports (helium11-B) -- kept, a size step up.
        tag_t = big("أرقام منقولة متباينة", size=42, color=GOLD)
        tag_bg = RoundedRectangle(
            corner_radius=0.30, width=tag_t.width + 0.72,
            height=tag_t.height + 0.30, fill_color=C.BG,
            fill_opacity=0.90, stroke_color=GOLD, stroke_width=2.5,
            stroke_opacity=0.80).move_to([0.35, -1.42, 0])
        tag_t.move_to(tag_bg.get_center())
        tag = Group(tag_bg, tag_t)
        approx = rtl_row(big("أكثر من", size=54, color=CREAM),
                         bignum("1.8", size=88, color=GOLD),
                         big("مليار دولار", size=54, color=CREAM), buff=0.28)
        fit(approx, 8.5).move_to([0.35, -2.62, 0])
        cine(self, plate_mob,
             [(label, "right", "s34.cables"),
              (hero_glow, "fade", "s34.box"),
              (hero, "zoom", "s34.box"),
              (tag, "fade", "s34.box"),
              (unit, "up", "s34.hero"),
              (approx, "up", "s34.approx"),
              (rail, "create", "s34.quay_gold"),
              (year, "fade", "s34.quay_rest")])


class S35FarFromSecond(Scene):
    """HeliumB dec26-E: unified with the new script (G14) -- the
    saving and the tax are NEVER added. Three columns on one
    baseline at honest scale, RTL: customs 2025 (more than 1800)
    tallest at the right, then the assumed saving 150 alone, then
    the tax 84 alone, each labelled above its own column.
    Cues: نقارن/التوفير/وضريبة/بعيد/كمارك/فوگ."""
    def construct(self):
        plate_mob = plate2("s35_digital_vs_oil_gap.jpg", focus=(0.5, 0.45),
                           darken=0.52, tint=0.32, sat=0.62, blur=3.5,
                           scrims=(("top", 0.68, 0.42), ("bottom", 0.66, 0.40)),
                           glow=(0.72, 0.35, (240, 180, 41), 38))
        base_y, tower_h = -2.85, 4.60
        title = fit(big("كل واحد وحده", size=72, color=CREAM),
                    5.0).move_to([-2.55, 3.0, 0])  # clear of the logo
        # customs tower, right
        tower = VGroup()
        layer_colors = [C.GOLD_DEEP, C.GOLD_DEEP, C.GOLD, C.GOLD,
                        C.GOLD, C.GOLD, C.GOLD, C.GOLD_LIGHT]
        for i, color in enumerate(layer_colors):
            layer = container(width=1.85, height=tower_h / 8, color=color)
            layer.move_to([4.55, base_y + tower_h * (i + 0.5) / 8, 0])
            tower.add(layer)
        tall_lab = VGroup(
            big("كمارك 2025", size=44, color=GOLD),
            rtl_row(big("أكثر من", size=42, color=CREAM),
                    bignum("1,800", size=96, color=GOLD),  # helium6-A
                    big("مليون دولار", size=42, color=CREAM), buff=0.24))
        tall_lab.arrange(DOWN, buff=0.08)
        fit(tall_lab, 4.85).move_to([3.70, 2.82, 0])
        clamp_safe(tall_lab)  # «أكثر من» off the right edge
        baseline = Line([-6.55, base_y, 0], [6.55, base_y, 0], color=CREAM,
                        stroke_width=7)
        # the two small columns, each alone, honest heights.
        # helium8-A: the 84 column was an invisible sliver and no
        # label was tied to its column -- columns are wider, the
        # 84 column carries a bright cream frame + glow so its
        # honest height still reads, and every label gets a leader
        # line down to its own column top.
        def small(value, label, sub, color, x, lab_y=-0.92):
            h = tower_h * value / 1800
            col = container(width=2.15, height=h, color=color)
            col.move_to([x, base_y + h / 2, 0])
            frame = RoundedRectangle(corner_radius=0.06, width=2.27,
                                     height=h + 0.14, fill_opacity=0,
                                     stroke_color=CREAM, stroke_width=5,
                                     stroke_opacity=0.95)
            frame.move_to([x, base_y + h / 2, 0])
            col_grp = Group(col, frame)
            # helium12-A: the 150/84 labels a clear size step up
            # (value, unit, title and sub alike); the block rides
            # a little higher so its leader still breathes.
            lab = VGroup(
                big(label, size=54, color=color),
                rtl_row(bignum(str(value), size=122, color=color),
                        big("مليون دولار", size=48, color=CREAM), buff=0.24),
                big(sub, size=42, color=CREAM))
            lab.arrange(DOWN, buff=0.10)
            # helium14-F2: narrower block, then measured clear
            # of the gold tower (right) and the safe edge (left)
            # instead of centred on the column by guess.
            fit(lab, 3.95).move_to([x, lab_y, 0])
            clear_of(lab, tower, gap=0.55, side=LEFT)
            clamp_safe(lab)
            lx = min(max(x, lab.get_left()[0] + 0.35),
                     lab.get_right()[0] - 0.35)
            leader = Line([lx, lab.get_bottom()[1] - 0.12, 0],
                          [x, base_y + h + 0.10, 0], color=color,
                          stroke_width=6, stroke_opacity=0.95)
            tip = Dot([x, base_y + h + 0.10, 0], radius=0.09, color=color)
            return col_grp, Group(lab, leader, tip)
        # helium7-B: script labels -- the saving is REPORTED with
        # no duration and no published methodology; the tax is a
        # hypothetical scenario, not a collection forecast.
        # helium14-D: the 150/84 label blocks were touching --
        # spread the columns apart (0.75/-3.75 -> 1.25/-4.35)
        # and stagger the labels (saving raised, tax lowered).
        saving, saving_lab = small(150, "توفير منقول",
                                   "بلا مدة ولا منهجية منشورة", TEAL, 1.08,
                                   lab_y=-0.62)
        tax, tax_lab = small(84, "ضريبة سيناريو افتراضي",
                             "مو توقع تحصيل", SKY, -4.35, lab_y=-1.18)
        tower_leader = Line([4.55, tall_lab.get_bottom()[1] - 0.10, 0],
                            [4.55, base_y + tower_h + 0.08, 0], color=GOLD,
                            stroke_width=6, stroke_opacity=0.95)
        tall_lab = Group(tall_lab, tower_leader,
                         Dot([4.55, base_y + tower_h + 0.08, 0],
                             radius=0.09, color=GOLD))
        cine(self, plate_mob,
             [(title, "grow", "s35.title"),
              (saving, "rise", "s35.saving"),
              (saving_lab, "grow", "s35.saving"),
              (tax, "rise", "s35.tax"),
              (tax_lab, "grow", "s35.tax"),
              (baseline, "create", "s35.baseline"),
              (tower, "rise", "s35.tower"),
              (tall_lab, "grow", "s35.tower_lab")])

def _duotone_fa(name, primary, secondary, height=0.8):
    """Load a bundled Font Awesome Pro duotone SVG from icons/fa_pro/duotone/."""
    mob = _SVG(str(_FA / f"{name}.svg"))
    layers = _flat(mob)
    for i, layer in enumerate(layers):
        if i == 0 and len(layers) >= 2:
            layer.set_fill(secondary, opacity=0.92).set_stroke(width=0)
        else:
            layer.set_fill(primary, opacity=1.0).set_stroke(width=0)
    mob.height = height
    return mob


class S36WhyMinistry(Scene):
    """«ثاني مصدر بعد النفط» — curated 4K graded oilfield plate + duotone icons.

    ONE sentence -- «خلصنا الحساب: العائد ممكن ومفيد، بس ما يوصل
    للثانية بعد النفط بالتعريف الضيق» -- as a ranking the eye reads
    without sound: a tall gold oil tower ranked 1 (right, first in RTL)
    crowned with an oil-well duotone emblem, a short teal digital-revenue
    column with a microchip emblem that visibly stops far below a dashed
    coral «الثانية» line, and a high-contrast institutional verdict plaque
    on the left. Elements enter in spoken order on Chapter05 cue words.
    """
    def construct(self):
        plate_mob = plate2("s36_why_ministry_born.jpg", focus=(0.5, 0.42),
                           darken=0.58, tint=0.26, sat=0.92, blur=1.8,
                           scrims=(("top", 0.72, 0.38),
                                   ("bottom", 0.76, 0.40),
                                   ("left", 0.62, 0.44)),
                           glow=(0.76, 0.42, (240, 180, 41), 54),
                           w=3840, h=2160)
        base_y = -2.48
        title = big("خلصنا الحساب", size=72, color=GOLD)
        fit(title, 5.8).move_to([0.35, 3.24, 0])
        baseline = Line([-6.35, base_y, 0], [6.35, base_y, 0],
                        color=CREAM, stroke_width=7)

        # Oil (Right, RTL #1): four stacked gold containers + oil-well duotone emblem
        oil = VGroup()
        for i, color in enumerate((C.GOLD_DEEP, C.GOLD,
                                   C.GOLD, C.GOLD_LIGHT)):
            layer = container(width=2.35, height=1.00, color=color)
            layer.move_to([4.55, base_y + 1.00 * (i + 0.5), 0])
            oil.add(layer)
        oil_ic = _duotone_fa("oil-well", GOLD, C.GOLD_DEEP, height=0.52)
        oil_txt = rtl_row(big("النفط", size=54, color=GOLD),
                          big("(الأول)", size=44, color=CREAM), buff=0.20)
        oil_inner = rtl_row(oil_ic, oil_txt, buff=0.22)
        fit(oil_inner, 3.15)
        oil_lab = pill(oil_inner, GOLD, pad_x=0.44, pad_y=0.24,
                       fill=C.SURFACE_DEEP, opacity=0.93, stroke_width=3.0)
        oil_lab.move_to([4.55, 2.22, 0])
        clamp_safe(oil_lab)

        # Digital revenue (Center): short teal column + microchip medallion
        digital = VGroup()
        for i, color in enumerate((C.TEAL_DEEP, C.TEAL)):
            layer = container(width=2.05, height=0.40, color=color)
            layer.move_to([0.75, base_y + 0.40 * (i + 0.5), 0])
            digital.add(layer)
        chip_ring = Circle(radius=0.56, fill_color=C.NAVY_DEEP, fill_opacity=0.95,
                           stroke_color=TEAL, stroke_width=3.2)
        chip_ic = _duotone_fa("microchip", TEAL, C.TEAL_DEEP, height=0.62)
        chip_ic.move_to(chip_ring.get_center())
        phone = VGroup(chip_ring, chip_ic)
        phone.move_to([0.75, -0.96, 0])

        useful_txt = VGroup(big("العائد", size=50, color=TEAL),
                            big("ممكن ومفيد", size=50, color=CREAM))
        useful_txt.arrange(DOWN, buff=0.08)
        fit(useful_txt, 2.70)
        useful = pill(useful_txt, TEAL, pad_x=0.46, pad_y=0.24,
                      fill=C.SURFACE_DEEP, opacity=0.92, stroke_width=2.5)
        useful.move_to([0.55, 1.56, 0])
        clear_of(useful, oil_lab, gap=0.45, side=LEFT)

        # Verdict plaque (Left): high-contrast coral-accented institutional panel
        warn_ic = _duotone_fa("triangle-exclamation", CREAM, CORAL, height=0.56)
        v_top = rtl_row(warn_ic, big("بس مو الثانية", size=62, color=CORAL), buff=0.24)
        v_bot = big("بعد النفط", size=66, color=CREAM)
        verdict_inner = VGroup(v_top, v_bot).arrange(DOWN, buff=0.14)
        fit(verdict_inner, 4.05)
        verdict = pill(verdict_inner, CORAL, pad_x=0.56, pad_y=0.34,
                       fill=C.CRIMSON_DARK, opacity=0.94, stroke_width=3.5)
        verdict.move_to([-4.08, 0.65, 0])
        clamp_safe(verdict)

        narrow_txt = big("بالتعريف الضيق", size=48, color=CREAM)
        fit(narrow_txt, 3.80)
        narrow = pill(narrow_txt, GOLD, pad_x=0.54, pad_y=0.26,
                      fill=C.SURFACE_DEEP, opacity=0.92, stroke_width=2.6)
        narrow.move_to([-4.08, -1.08, 0])
        clamp_safe(narrow)

        # Second-place dashed coral threshold & gap arrow (measured clear of verdict & oil)
        line_x0 = verdict.get_right()[0] + 0.18
        line_x1 = oil.get_left()[0] - 0.18
        second_line = DashedLine([line_x0, 0.42, 0], [line_x1, 0.42, 0],
                                 color=CORAL, stroke_width=7,
                                 dash_length=0.22)
        gap = Arrow([2.15, -1.58, 0], [2.15, 0.32, 0], color=CORAL,
                    stroke_width=9, buff=0,
                    max_tip_length_to_length_ratio=0.30)

        cine(self, plate_mob,
             [(title, "zoom", "s36.promise"),
              (baseline, "create", "s36.promise"),
              (digital, "rise", "s36.useful"),
              (phone, "grow", "s36.useful"),
              (useful, "up", "s36.useful"),
              (second_line, "create", "s36.second"),
              (gap, "create", "s36.second"),
              (verdict, "up", "s36.second"),
              (oil, "rise", "s36.second"),
              (oil_lab, "grow", "s36.second"),
              (narrow, "up", "s36.narrow")])
