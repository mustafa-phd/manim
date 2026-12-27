"""Chapter 2 (S09-S17) — word-cued institutional visual choreography."""
import math

from manim import DOWN, RIGHT, Arc, Circle, Dot, Group, Line, Polygon, RoundedRectangle, Scene, VGroup
from PIL import Image, ImageDraw, ImageFilter

from common import (CORAL, GOLD, TEAL, bar_chart_3d, frame_3d_safe,
                    headline, institutional_plaque_3d, qmark, rtl_row)
from components.shot_helpers import CH02_PLATES, H, W, bar_rect as bar, path_mob, plaque, shot_big as big, shot_bignum as bignum, shot_counter as counter, show_shot as show, support_icon
from theme import C

CREAM = C.CREAM
MUTED = C.TEXT_MUTED
SHADOW = C.SHADOW
_base = CH02_PLATES.base
_cover = CH02_PLATES.cover
_finish = CH02_PLATES.finish
_glow_at = CH02_PLATES.glow_at
_mob = CH02_PLATES.mob
_open = CH02_PLATES.open
bleed = CH02_PLATES.bleed
disc_obj = CH02_PLATES.disc_obj
ext_plate = CH02_PLATES.ext_plate
glow2 = CH02_PLATES.glow_mob
phone_black = CH02_PLATES.phone_black
photo_obj = CH02_PLATES.photo_obj
plate = CH02_PLATES.plate
split_rel = CH02_PLATES.split_rel


def _shadow(img, cx, cy, rx, ry, alpha=170):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(layer).ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(0, 0, 0, alpha))
    return Image.alpha_composite(
        img.convert("RGBA"), layer.filter(ImageFilter.GaussianBlur(36))
    ).convert("RGB")


# ------------------------------------------------------------------ S09
def _s09_plate():
    # Iraqi market (Kirkuk bazaar), sky cropped out, slight blur so no
    # background signage is readable; left scrim carries the two titles.
    img = _base("kirkuk_bazaar.jpg", 0.50, 0.36, focus=(0.40, 0.55),
                sat=1.08, blur=2, crop=(0.0, 0.28, 1.0, 1.0))
    img = _glow_at(img, 2030, 680, 640, (45, 212, 191), 66)
    img = _shadow(img, 2030, 1320, 430, 100, 160)
    return _mob(_finish(img, (("left", 0.78, 0.58), ("bottom", 0.72, 0.38),
                              ("top", 0.55, 0.3))), "scene_s09.jpg")


class S09IraqPass(Scene):
    """Fix dec25: a REAL hand holding a REAL phone (night tunnel,
    actual screen), no fake UI bars, no restaurant backdrop. Two
    words only: عراق باس; small ring on the phone screen.
    Cues: نبدي/بعراق/باس/الاستعداد/لإطلاقه/ما/خدمات."""
    def construct(self):
        halo = glow2((45, 212, 191), width=4.4, alpha=95)
        halo.move_to([-0.7, -0.15, 0])
        ring = Circle(radius=1.22, stroke_color=TEAL, stroke_width=6,
                      stroke_opacity=0.85, fill_opacity=0)
        ring.move_to([-0.7, -0.15, 0])  # centred on the fingerprint whorl
        app = big("عراق باس", size=104, color=CREAM)
        if app.width > 5.6:
            app.scale(5.6 / app.width)
        app.move_to([3.45, 1.05, 0])
        rule = bar(app.width * 0.92, 0.1, TEAL)
        rule.move_to([3.45, 0.12, 0])
        # Mustafa 2026-12-26: real digital-identity photo instead
        # of the camera phone -- macro fingerprint (Jovonni Pharr,
        # CC BY 3.0, SOURCES.md), watermark strip cropped out.
        plate_mob = ext_plate("fingerprint_macro_crop.jpg", darken=0.78,
                              tint=0.16, focus=(0.42, 0.5), zoom=1.0,
                              sat=1.12,
                              scrims=(("right", 0.8, 0.56), ("bottom", 0.8, 0.42),
                                      ("top", 0.55, 0.3)))
        show(self, "S09", plate_mob, None,
             [("نبدي", halo, "fade"), ("بعراق", ring, "draw"),
              ("باس", app, "rise"), ("الاستعداد", rule, "rise"),
              ("لإطلاقه", None, "none"), ("ما", None, "none"),
              ("خدمات", None, "none")])

# ------------------------------------------------------------------ S10
def _s10_plate():
    img = _base("filing_card.jpg", 0.78, 0.22, focus=(0.55, 0.5), sat=1.12)
    cx, cy, w, h = 1620, 760, 980, 600
    img = _glow_at(img, cx, cy - 60, 760, (255, 196, 92), 70)
    if False:
        pass
    img = _shadow(img, cx, cy + h // 2 + 90, 620, 110, 120)
    img = _glow_at(img, cx, cy - 300, 520, (255, 210, 120), 50)
    return _mob(_finish(img, (("bottom", 0.8, 0.4), ("top", 0.55, 0.3),
                              ("left", 0.55, 0.4))), "scene_s10.jpg")


class S10UrExisting(Scene):
    """Fix dec25: a real door opening onto soft digital light;
    2021 is the hero, بوابة أور one small line. No foreign drawers.
    Cues: وقبله/بوابة."""
    def construct(self):
        halo = glow2((255, 190, 110), width=7.4, alpha=80)
        halo.move_to([3.55, 0.45, 0])
        name = big("بوابة أور", size=68, color=CREAM)
        name.move_to([3.55, 2.35, 0])
        year = counter(2021, size=205, color=GOLD)
        if year.width > 5.7:
            year.scale(5.7 / year.width)
        year.move_to([3.55, 0.45, 0])
        rule = bar(3.4, 0.09, TEAL)
        rule.move_to([3.55, -1.25, 0])
        # Mustafa 2026-12-26: no house door -- Ur itself at sunset
        # (DVIDS, CC BY 2.0, SOURCES.md) carries بوابة أور.
        plate_mob = ext_plate("ziggurat.jpg", darken=0.66,
                              tint=0.2, focus=(0.36, 0.45), zoom=1.05,
                              sat=1.16,
                              scrims=(("right", 0.84, 0.58), ("bottom", 0.8, 0.42),
                                      ("top", 0.58, 0.32)))
        show(self, "S10", plate_mob, None,
             [("وقبله", halo, "fade"),
              ("بوابة", Group(name, year, rule), "count")])

# ------------------------------------------------------------------ S11
class S11Counting(Scene):
    """helium9-A: no framed PowerPoint panels. The two real worlds
    fill the frame and melt into each other at a soft centre seam --
    server cables right (591 إلكترونية), paper stack left (457
    ورقية) -- numbers and labels integrated into the scene light,
    gold + medallion riding the seam. Cues unchanged:
    591/457/ورقية/إلكترونية/ورقية2."""
    def construct(self):
        # helium11-A: cable side blurred harder (rblur) so the
        # printed cable tags (11188...) stop competing with 591,
        # plus a dark indigo pool behind 591/إلكترونية below.
        plate_mob = split_rel(
            "servers_cables.jpg", "inbox.jpg", darken=0.80, tint=0.16,
            seam=0.5, rfocus=(0.5, 0.45), lfocus=(0.42, 0.5),
            rzoom=1.08, rsat=1.18, lsat=1.02, rblur=5,
            scrims=(("top", 0.78, 0.40), ("bottom", 0.90, 0.46)))
        dark_e = glow2((8, 0, 26), width=8.2, alpha=200)
        dark_e.move_to([3.55, -0.55, 0])
        glow_e = glow2((45, 212, 191), width=7.4, alpha=80)
        glow_e.move_to([3.55, -0.4, 0])
        glow_p = glow2((232, 185, 138), width=7.4, alpha=72)
        glow_p.move_to([-3.55, -0.4, 0])
        # helium13-C: 457 sat pale over the bright paper stack.
        # A local dark indigo pool behind the number plus a
        # saturated amber gives it the same punch as 591.
        dark_p = glow2((9, 3, 26), width=7.8, alpha=208)
        dark_p.scale_to_fit_height(3.3)
        dark_p.move_to([-3.55, -2.62, 0])
        n_e = counter(591, size=138, color=TEAL)
        n_e.move_to([3.55, -2.78, 0])
        n_p = counter(457, size=138, color=C.BAD)
        n_p.move_to([-3.55, -2.78, 0])
        # helium11-A: unified term -- إلكترونية, not رقمية.
        lab_e = big("إلكترونية", size=76, color=TEAL)
        if lab_e.width > 4.6:
            lab_e.scale(4.6 / lab_e.width)
        lab_e.move_to([3.55, 2.92, 0])
        # helium13-auditfix: pale peach washed out over the white
        # paper stack -- saturated amber (457's own colour) on a
        # local dark pool behind the word only.
        dark_lab_p = Group()
        for _ in range(2):  # doubled: one pool left «و» washed out
            _pool = glow2((9, 3, 26), width=6.0, alpha=228)
            _pool.scale_to_fit_height(2.2)
            _pool.move_to([-3.55, 2.92, 0])
            dark_lab_p.add(_pool)
        lab_p = big("ورقية", size=80, color=C.BAD)
        lab_p.move_to([-3.55, 2.92, 0])
        med = Circle(radius=0.52, fill_color=C.SURFACE_DEEP, fill_opacity=0.94,
                     stroke_color=GOLD, stroke_width=6)
        med.move_to([0, -0.35, 0])
        plus = bignum("+", size=96, color=GOLD)
        plus.move_to([0, -0.35, 0])
        halo = glow2((240, 180, 41), width=3.2, alpha=110)
        halo.move_to([0, -0.35, 0])
        # helium10-A: the count is dated on screen -- script:
        # «بإعلان لفريق الإعلام الحكومي بنيسان ألفين وخمسة
        # وعشرين وصلت خدماتها لألف وثمانية وأربعين». Chip rides
        # the seam between the two labels, clear of both.
        ann_text = rtl_row(big("إعلان نيسان", size=42, color=CREAM),
                           bignum("2025", size=46, color=GOLD), buff=0.22)
        ann_box = RoundedRectangle(
            corner_radius=0.32, width=ann_text.width + 0.72, height=0.82,
            fill_color=C.SURFACE_DEEP, fill_opacity=0.94,
            stroke_color=GOLD, stroke_width=3)
        ann = VGroup(ann_box, ann_text)
        # helium13-C: lowered off both titles -- its top edge
        # touched the dots of «ورقية» and the hamza of
        # «إلكترونية»; clear air now stands on both sides.
        ann.move_to([0, 1.56, 0])
        chart_3d = bar_chart_3d(
            [591, 457],
            colors=[TEAL, C.BAD],
            max_value=650.0,
            bar_width=0.92,
            bar_depth=0.68,
            max_height=1.75,
            spacing=1.55,
            rtl=True,
            base_color=C.SURFACE,
            tilt_deg=(12, -10),
        )
        frame_3d_safe(chart_3d)
        chart_3d.scale(0.86).move_to([0, -0.45, 0])
        show(self, "S11", plate_mob, None,
             [("591", Group(dark_e, glow_e, n_e, ann, chart_3d.base, chart_3d.bars[0]), "count"),
              ("457", Group(dark_p, glow_p, n_p, chart_3d.bars[1]), "count"),
              ("ورقية", Group(halo, med, plus), "pop"),
              ("إلكترونية", lab_e, "rise"),
              ("ورقية2", Group(dark_lab_p, lab_p), "rise")])


class S13SameName(Scene):
    """helium7-A: fingerprint identity world (right) against a REAL
    COVID antigen test macro (left, covid_antigen_test.jpg, CC BY
    4.0 Burkhard Muecke); the old Baghdad alley
    had no relation to كورونا. Same name colliding at the seam.
    Script: الاسم نفسه انستعمل قبل بتطبيق الصحة لفحوص كورونا
    وشهاداتها. Cues: الاسم/نفسه/انستعمل/كورونا/شهاداتها."""
    def construct(self):
        def sign(x, color, tilt_ry, tag, icon_name):
            # helium4: «التطبيق الجديد» (script never calls it a
            # unified identity) vs «فحوص كورونا» (health app).
            g = institutional_plaque_3d(
                title="عراق باس",
                subtitle=tag,
                icon_name=icon_name,
                width=4.35,
                height=1.95,
                depth=0.30,
                accent=color,
                body_color=C.SURFACE,
                title_size=46,
                subtitle_size=38,
                tilt_deg=(8, tilt_ry),
            )
            frame_3d_safe(g)
            g.move_to([x, -2.65, 0])
            return g
        right = sign(3.2, TEAL, -10, "التطبيق الجديد", "phone-fill")
        left = sign(-3.2, GOLD, 10, "فحوص كورونا", "shield-fill-exclamation")
        # script: الاستعداد لإطلاقه، بس ما ظهر تاريخ إطلاق ولا
        # قائمة خدمات -- tagged above the new app's sign.
        nodetail_text = big("بلا تفاصيل منشورة", size=40, color=C.GOLD_LIGHT)
        nodetail_box = RoundedRectangle(
            corner_radius=0.32, width=nodetail_text.width + 0.8, height=0.86,
            fill_color=C.SURFACE_DEEP, fill_opacity=0.92,
            stroke_color=CORAL, stroke_width=3)
        nodetail = VGroup(nodetail_box, nodetail_text)
        nodetail.move_to([3.2, -1.42, 0])
        pts = [[0.14, 1.95, 0], [-0.16, 1.1, 0], [0.18, 0.25, 0],
               [-0.15, -0.6, 0], [0.12, -1.45, 0], [-0.08, -2.25, 0]]
        crack = path_mob(pts, color=GOLD, width=6, glow_width=30)
        mark = qmark(size=155, color=GOLD)
        mark.move_to([0, 2.9, 0])
        halo = glow2((240, 180, 41), width=5.6, alpha=105)
        halo.move_to([0, -0.4, 0])
        plate_mob = split_rel("s13_iraqpass_identity.jpg",
                              "covid_antigen_test.jpg",
                              darken=0.66, tint=0.16, seam=0.5,
                              rfocus=(0.45, 0.5), rzoom=1.05,
                              lfocus=(0.82, 0.48), lzoom=1.42, lsat=1.06)
        show(self, "S13", plate_mob, None,
             [("الاسم", Group(right, nodetail), "rise"),
              ("نفسه", halo, "fade"),
              ("انستعمل", crack, "draw"), ("كورونا", left, "rise"),
              ("شهاداتها", mark, "pop")])

# ------------------------------------------------------------------ S14
class S14UnifyOrRepeat(Scene):
    """helium7-A: two SIMILAR server worlds -- lit CERN corridor
    (right, توحيد أور) against dimmed desaturated server racks
    (left, تكرار: a second interface like the first,
    not paper archive drawers); لو at the seam, عراق باس plank
    centred below. Script: عراق باس يوحّد أور، لو يكررها.
    Cues: فالاختبار/عراق/يوحّد/لو/يكررها."""
    def construct(self):
        # helium4 margins: plank taller (text padding top/bottom),
        # raised off the bottom edge; both branch labels pulled
        # inside the safe area (توحيد أور touched the right edge).
        plank = RoundedRectangle(corner_radius=0.18, width=3.95, height=1.04,
                                 fill_color=C.SURFACE_DEEP, fill_opacity=0.94,
                                 stroke_color=GOLD, stroke_width=5)
        plank.move_to([0, -3.12, 0])  # centred on the seam, under لو
        sign_text = big("عراق باس", size=54, color=GOLD)
        sign_text.move_to(plank.get_center())
        sign = VGroup(plank, sign_text)
        unify = big("توحيد أور", size=72, color=GOLD)
        if unify.width > 5.0:
            unify.scale(5.0 / unify.width)
        unify.move_to([3.05, 2.92, 0])
        # helium13-C: local dark pool behind «توحيد أور» only --
        # gold on the bright corridor ceiling/cables read weak.
        unify_pool = Group()
        for _ in range(2):  # doubled: one graduated pool was too faint
            _pool = glow2((8, 2, 26), width=6.4, alpha=225)
            _pool.scale_to_fit_height(2.5)
            _pool.move_to([3.05, 2.92, 0])
            unify_pool.add(_pool)
        repeat = big("تكرار", size=72, color=CREAM)
        repeat.move_to([-3.35, 2.92, 0])
        or_lab = big("لو", size=72, color=CREAM)
        med = Circle(radius=0.88, fill_color=C.SURFACE_DEEP, fill_opacity=0.95,
                     stroke_color=CREAM, stroke_width=5)
        med.move_to([0, 0.35, 0]); or_lab.move_to([0, 0.35, 0])
        halo = glow2((255, 186, 84), width=7.2, alpha=85)
        halo.move_to([3.7, -0.2, 0])
        # helium8-A: the empty middle/bottom is filled with living
        # data streams -- one bright stream climbs from the عراق باس
        # plank to «توحيد أور», a dimmer coral one to «تكرار», each
        # carrying node dots; a ring breathes around «لو».
        stream_r = path_mob([[0.55, -2.55, 0], [1.75, -1.45, 0],
                             [2.55, -0.15, 0], [3.0, 1.55, 0],
                             [3.05, 2.28, 0]], color=TEAL, width=7,
                            glow_width=26)
        stream_l = path_mob([[-0.55, -2.55, 0], [-1.75, -1.45, 0],
                             [-2.65, -0.15, 0], [-3.25, 1.55, 0],
                             [-3.35, 2.28, 0]], color=CORAL, width=6,
                            glow_width=22)
        nodes = VGroup(
            *[Dot(p, radius=r, color=TEAL) for p, r in
              (([1.75, -1.45, 0], 0.13), ([2.55, -0.15, 0], 0.16),
               ([3.0, 1.55, 0], 0.12))],
            *[Dot(p, radius=r, color=CORAL) for p, r in
              (([-1.75, -1.45, 0], 0.12), ([-2.65, -0.15, 0], 0.15),
               ([-3.25, 1.55, 0], 0.11))])
        lo_ring = Circle(radius=1.12, stroke_color=GOLD, stroke_width=5,
                         stroke_opacity=0.75)
        lo_ring.move_to([0, 0.35, 0])
        streams = Group(stream_r, stream_l, nodes)
        plate_mob = split_rel("servers_cern.jpg", "servers_noir.jpg",
                              darken=0.7, tint=0.22, seam=0.5,
                              rfocus=(0.52, 0.5), lfocus=(0.5, 0.5),
                              lzoom=1.05, lsat=0.55, lblur=1,
                              scrims=(("top", 0.78, 0.42),
                                      ("bottom", 0.86, 0.46)))
        show(self, "S14", plate_mob, None,
             [("فالاختبار", Group(halo, unify_pool), "fade"),
              ("عراق", sign, "rise"),
              ("يوحّد", unify, "rise"),
              ("لو", Group(streams, lo_ring, med, or_lab), "pop"),
              ("يكررها", repeat, "rise")])

class S16DigitalDinar(Scene):
    """helium7-A: the two arrows no longer mirror each other (equal
    arrows implied equal issuance). Bank = issuance hero: THICK
    solid gold arrow into the dinar, bigger medallion. Ministry =
    technical environment only: THIN dashed teal arrow, smaller
    medallion. Script: إصدار العملة بيد البنك المركزي وحده، ودور
    الوزارة تقني يبني البيئة اللي تدعمه. Cues: تقني/الدينار/
    الإلكتروني/البنك/المركزي."""
    def construct(self):
        def end_node(x, icon_name, color, label, size, role, radius,
                     role_size):
            med = Circle(radius=radius, fill_color=C.SURFACE_DEEP,
                         fill_opacity=0.94, stroke_color=color,
                         stroke_width=7 if radius > 1 else 5)
            med.move_to([x, 0.55, 0])
            glyph = support_icon(icon_name, color, radius * 1.18)
            glyph.move_to([x, 0.55, 0])
            lab = big(label, size=size, color=CREAM)
            if lab.width > 2.95:
                lab.scale(2.95 / lab.width)
            lab.move_to([x, 2.28, 0])
            sub = big(role, size=role_size, color=color)
            if sub.width > 2.95:
                sub.scale(2.95 / sub.width)
            sub.move_to([x, -0.92, 0])
            return Group(med, glyph, lab, sub)
        # RTL: ministry right first (supporting), bank left (issuer).
        ministry = end_node(5.35, "building-fill", TEAL, "الوزارة", 54,
                            "بيئة تقنية", 0.86, 38)
        bank = end_node(-5.35, "bank2", GOLD, "البنك المركزي", 52,
                        "إصدار العملة", 1.10, 46)
        # Supporting arrow: thin, dashed, teal, small head (right->coin)
        dashes = VGroup(*[Line([x, 0.55, 0], [x - 0.30, 0.55, 0],
                               color=TEAL, stroke_width=6,
                               stroke_opacity=0.9)
                          for x in (4.42, 3.92, 3.42)])
        sup_head = Polygon([3.02, 0.72, 0], [3.02, 0.38, 0],
                           [2.66, 0.55, 0], fill_color=TEAL,
                           fill_opacity=1, stroke_width=0)
        support_arrow = VGroup(dashes, sup_head)
        # Issuance arrow: thick, solid, gold, big head (bank->coin)
        hero_glow = Line([-4.18, 0.55, 0], [-3.05, 0.55, 0],
                         color=GOLD, stroke_width=38, stroke_opacity=0.28)
        hero_shaft = Line([-4.18, 0.55, 0], [-3.05, 0.55, 0],
                          color=GOLD, stroke_width=17)
        hero_head = Polygon([-3.12, 0.94, 0], [-3.12, 0.16, 0],
                            [-2.56, 0.55, 0], fill_color=GOLD,
                            fill_opacity=1, stroke_width=0)
        hero_arrow = VGroup(hero_glow, hero_shaft, hero_head)
        coin = disc_obj("s16_digital_dinar_coin.jpg", diam=4.05,
                        rim=(240, 180, 41), focus=(0.45, 0.5))
        coin.move_to([0, 0.68, 0])
        # helium8-A: the dinar is ELECTRONIC -- a dashed digital halo
        # ring with circuit nodes orbits the coin and a chip badge
        # sits on the ring (script: الدينار الإلكتروني امتداد رقمي
        # للعملة). Coin shrunk so arrows clear the ring.
        ring = VGroup()
        for start in range(0, 360, 30):
            ring.add(Arc(radius=2.42, start_angle=math.radians(start),
                         angle=math.radians(19), stroke_color=TEAL,
                         stroke_width=7, stroke_opacity=0.9)
                     .move_arc_center_to([0, 0.68, 0]))
        nodes = VGroup(*[Dot([2.42 * math.cos(math.radians(a)),
                              0.68 + 2.42 * math.sin(math.radians(a)), 0],
                             radius=0.10, color=GOLD)
                         for a in (45, 135, 225, 315)])
        chip_body = RoundedRectangle(corner_radius=0.14, width=0.92,
                                     height=0.92, fill_color=C.NAVY_DEEP,
                                     fill_opacity=0.97, stroke_color=TEAL,
                                     stroke_width=5)
        chip_core = RoundedRectangle(corner_radius=0.08, width=0.42,
                                     height=0.42, fill_color=TEAL,
                                     fill_opacity=0.9, stroke_width=0)
        pins = VGroup()
        for dx in (-0.28, 0.0, 0.28):
            pins.add(Line([dx, 0.46, 0], [dx, 0.72, 0], color=GOLD,
                          stroke_width=6),
                     Line([dx, -0.46, 0], [dx, -0.72, 0], color=GOLD,
                          stroke_width=6),
                     Line([0.46, dx, 0], [0.72, dx, 0], color=GOLD,
                          stroke_width=6),
                     Line([-0.46, dx, 0], [-0.72, dx, 0], color=GOLD,
                          stroke_width=6))
        chip = VGroup(pins, chip_body, chip_core)
        chip.move_to([1.78, 2.42, 0]).rotate(-0.18)
        digital = Group(ring, nodes, chip)
        coin = Group(coin, digital)
        lab = big("دينار إلكتروني", size=74, color=GOLD)
        if lab.width > 4.6:
            lab.scale(4.6 / lab.width)
        lab.move_to([0, -2.24, 0])  # helium12-audit-1: clear of the ring arc
        plate_mob = ext_plate("ch11_14/baghdad_night.jpg", darken=0.8,
                              tint=0.3, focus=(0.5, 0.5), sat=1.12,
                              scrims=(("bottom", 0.88, 0.48), ("top", 0.66, 0.38)))
        show(self, "S16", plate_mob, None,
             [("تقني", ministry, "rise"),
              ("الدينار", support_arrow, "draw"),
              ("الإلكتروني", coin, "tug"),
              ("البنك", Group(bank, hero_arrow), "rise"),
              ("المركزي", lab, "rise")])

class S12Total1048(Scene):
    """Fix dec25: 1048 hero over Baghdad at sunset (Tigris), ONE
    line under it. No arch, no cable, no empty sky.
    Cues: نيسان/ألف/خدماتها/اليوم."""
    def construct(self):
        halo = glow2((240, 180, 41), width=8.8, alpha=105)
        halo.move_to([0, 1.15, 0])
        cnt = counter(1048, size=265, color=GOLD, group_with_commas=True)
        cnt.move_to([0, 1.35, 0])
        line = rtl_row(big("خدمات بوابة أور", size=58, color=CREAM),
                       big("نيسان", size=52, color=CREAM),
                       bignum("2025", size=56, color=CREAM),
                       big("مو عدد اليوم", size=50, color=CORAL), buff=0.34)
        if line.width > 11.4:
            line.scale(11.4 / line.width)
        line.move_to([0, -1.55, 0])
        # Mustafa 2026-12-26: no river -- the service network
        # itself (WMF servers, CC BY-SA 3.0) behind the 1048.
        plate_mob = ext_plate("s12_ur_portal_1048.jpg", darken=0.52,
                              tint=0.3, focus=(0.5, 0.5), sat=1.1, blur=3,
                              scrims=(("bottom", 0.9, 0.52), ("top", 0.72, 0.42)))
        show(self, "S12", plate_mob, None,
             [("نيسان", halo, "fade"), ("ألف", cnt, "count"),
              ("خدماتها", line, "rise"), ("اليوم", None, "none")])

class S15ZeroCash(Scene):
    """Mustafa 2026-12-26: the zero stands ALONE — no circle/ring
    around it, ever. helium5-A: the crowded wallet/terminal split
    seam is gone -- one heavily softened, darkened cash plate
    (depth, no competing detail), and the zero is visually LINKED:
    a glowing path runs right-to-left under it from «الكاش اليوم»
    to «دفع رقمي», its dots shrinking as cash thins to zero.
    Cues: الهدف/صفر/نقد/بالحرف/تقليل."""
    def construct(self):
        zero = bignum("0", size=355, color=C.GOLD_LIGHT)
        zero.move_to([0.2, 0.2, 0])
        # Soft diffuse glow only (wide, faint): no circular edge,
        # no ring outline around the hero.
        halo = glow2((240, 180, 41), width=8.8, alpha=78)
        halo.move_to([0.2, 0.2, 0])
        # the link: cash (right) -> zero -> digital (left)
        shaft = Line([3.35, -1.95, 0], [-3.05, -1.95, 0], color=TEAL,
                     stroke_width=9, stroke_opacity=0.95)
        shaft_glow = Line([3.35, -1.95, 0], [-3.05, -1.95, 0],
                          color=TEAL, stroke_width=30, stroke_opacity=0.22)
        tip = Polygon([-3.05, -1.72, 0], [-3.05, -2.18, 0],
                      [-3.55, -1.95, 0], fill_color=TEAL,
                      fill_opacity=1, stroke_width=0)
        dots = VGroup(*[Dot([x, -1.95, 0], radius=r, color=GOLD)
                        for x, r in ((2.75, 0.17), (1.85, 0.135),
                                     (0.95, 0.10), (0.05, 0.07),
                                     (-0.85, 0.05))])
        rule = VGroup(shaft_glow, shaft, tip, dots)
        cash = big("الكاش اليوم", size=58, color=CREAM)
        cash.move_to([4.35, -2.85, 0])
        pay = big("دفع رقمي", size=62, color=TEAL)
        pay.move_to([-4.1, -2.85, 0])
        head = headline("صفر نقد بالمعاملات؟", size=72)
        plate_mob = ext_plate("wallet_coins.jpg", darken=0.5,
                              tint=0.38, focus=(0.6, 0.45), blur=5,
                              sat=1.05,
                              scrims=(("top", 0.85, 0.42),
                                      ("bottom", 0.9, 0.5),
                                      ("left", 0.7, 0.5),
                                      ("right", 0.7, 0.5)))
        show(self, "S15", plate_mob, head,
             [("الهدف", cash, "rise"), ("صفر", halo, "fade"),
              ("نقد", zero, "pop"), ("بالحرف", rule, "draw"),
              ("تقليل", pay, "rise")])


class S17Cash94(Scene):
    """Mustafa 2026-12-26: 94% stands OUTSIDE any circle — no donut
    ring around it. Giant coral percent alone, caption under it,
    one horizontal 94% bar (filled right-to-left) below that.
    helium4: «حوالي» + «أيلول 2026 منقولة عن المركزي» on the shot
    (script: ببيانات أيلول 2026 المنقولة عن المركزي، حوالي 94%);
    jar lid cropped lower so it stops crowding headline/logo;
    %6 label given its own clear space under the bar."""
    def construct(self):
        # helium10-A: jar darker/narrower so the caveat text over
        # it stops fighting the glass and coins for contrast.
        plate_mob = bleed("piggy.jpg", side="left", frac=0.26, darken=0.34,
                          tint=0.42, focus=(0.45, 0.72), zoom=1.12)
        cx = 3.45
        halo = glow2((251, 113, 133), width=8.6, alpha=72)
        halo.move_to([cx, 0.35, 0])
        pct = bignum("%94", size=172, color=CORAL)
        pct.move_to([cx - 0.45, 1.28, 0])
        approx = big("حوالي", size=42, color=CORAL)
        approx.move_to([pct.get_right()[0] + approx.width / 2 + 0.28, 2.02, 0])
        pct_lab = big("من العملة المصدرة", size=52, color=CREAM)
        if pct_lab.width > 4.9:
            pct_lab.scale(4.9 / pct_lab.width)
        pct_lab.move_to([cx, -0.28, 0])
        date_line = rtl_row(big("أيلول", size=38, color=MUTED),
                            bignum("2026", size=42, color=MUTED),
                            big("منقولة عن المركزي", size=38, color=MUTED),
                            buff=0.26)
        if date_line.width > 5.2:
            date_line.scale(5.2 / date_line.width)
        date_line.move_to([cx, -1.02, 0])
        # Horizontal proportion bar: full track muted, 94% filled
        # from the RIGHT edge (RTL), the 6% remainder stays visible.
        track = RoundedRectangle(corner_radius=0.17, width=5.1, height=0.34,
                                 fill_color=C.SLATE_LIGHT, fill_opacity=0.95,
                                 stroke_width=0)
        track.move_to([cx, -1.86, 0])
        fill = RoundedRectangle(corner_radius=0.17, width=5.1 * 0.94,
                                height=0.34, fill_color=CORAL,
                                fill_opacity=1.0, stroke_width=0)
        fill.move_to([cx + 5.1 / 2 - 5.1 * 0.94 / 2, -1.86, 0])
        bound_x = cx + 5.1 / 2 - 5.1 * 0.94
        tick = Line([bound_x, -1.52, 0], [bound_x, -2.20, 0],
                    color=CREAM, stroke_width=6)
        # helium8-A: the remainder is named as the script's own
        # complement -- «الباقي بالمصارف حوالي %6» (% left of 6).
        # helium11-A RTL fix: the line STARTS at the right, its
        # right edge aligned with the track's right edge (it hung
        # left of the bar before); words right, %6 last at the left
        # with % visually left of the 6.
        rest_lab = rtl_row(big("الباقي بالمصارف حوالي", size=38,
                               color=CREAM),
                           bignum("%6", size=50, color=CREAM), buff=0.22)
        if rest_lab.width > 4.6:
            rest_lab.scale(4.6 / rest_lab.width)
        rest_lab.move_to([cx, -2.72, 0])
        rest_lab.align_to(track, RIGHT)
        # helium11-A: side block shortened to the script's caveat
        # alone -- «لا يفرّق: تداول / اكتناز · ولا يقيس الدفع
        # الإلكتروني» -- three quiet lines, no icons, no heaviness.
        reasons = VGroup(
            big("لا يفرّق:", size=52, color=GOLD),
            rtl_row(big("تداول", size=52, color=CREAM),
                    bignum("/", size=48, color=MUTED),
                    big("اكتناز", size=52, color=CREAM), buff=0.24),
            big("ولا يقيس الدفع الإلكتروني", size=44, color=CORAL),
        ).arrange(DOWN, buff=0.34, aligned_edge=RIGHT)
        if reasons.width > 4.9:
            reasons.scale(4.9 / reasons.width)
        # helium10-A: pulled off the left edge (was clipping) and
        # given a dark indigo pool behind it, so every line reads
        # over the jar instead of through it.
        reasons.move_to([-3.62, -0.62, 0])
        reasons_pool = glow2((10, 0, 28), width=6.6, alpha=150)
        reasons_pool.move_to([-3.62, -0.62, 0])
        reasons = Group(reasons_pool, reasons)
        show(self, "S17", plate_mob, headline("الكاش خارج المصارف", size=58),
             [("أيلول", date_line, "rise"),
              ("حوالي", Group(halo, track, approx), "fade"),
              ("أربعة", pct, "pop"),
              ("وتسعين", fill, "growx"),
              ("العملة", Group(pct_lab, tick, rest_lab), "rise"),
              ("المصدرة", None, "none"), ("التداول", reasons, "rise")])
