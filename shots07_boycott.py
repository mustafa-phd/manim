"""Chapter 7 (S45-S53D) radical rebuild: seats emptying by bloc, 25 chairs
around one table, seat arcs on the chamber curve, a real door spilling
posts, an org tree growing 25 to 75, two document formulas with a fixed
25 between them, two decision stamps colliding, post floors built before
the funding crane arrives. No headlines, no bottom-20% text.
Cue order: cues-ch05_07.md."""
import math

from manim import (DOWN, LEFT, RIGHT, UP, Arrow, Circle, DashedVMobject, Dot,
                   Ellipse, FadeIn, GrowFromCenter,
                   FadeOut, Group, LaggedStart, Line, Polygon, Rectangle,
                   RoundedRectangle, Scene, Succession, VGroup, VMobject)

from arabic_text import shift_glyph_subpath
from common import CORAL, GOLD, SKY, TEAL, icon, rtl_row
from shots05_budget import (CREAM, GREEN, INK, VIOLET, big, bignum, chair,
                            cine, clamp_safe, clear_of, container, dark_band,
                            deep_icon, fg, fit, glow_dot, glow_ellipse,
                            glow_mob, open_drawer, paper, photo_strip,
                            paper_tower, photo_card, pct_num, pill, plate,
                            plate2, plate_crop, qmark, seat, stage,
                            _cover, _mob, _open, _scrim, _vignette, H, W)

CLAY = "#D08C60"




class S45BoycottBlocs(Scene):
    """fix2dec25: a closer, different angle of the chamber; each bloc
    name is colour-coded and sits on its own lit row of seats, the
    five lit rows are the hero - no wall of text."""
    def construct(self):
        plate_mob = plate_crop("seats.jpg", (0.02, 0.30, 0.98, 1.0),
                               focus=(0.5, 0.5), flip=True, darken=0.58,
                               tint=0.28, sat=0.78,
                               scrims=(("top", 0.68, 0.42),
                                       ("bottom", 0.68, 0.42)),
                               glow=(0.55, 0.45, (240, 180, 41), 32))
        question = rtl_row(big("من قاطع الجلسة", size=54, color=CREAM),
                           qmark(size=62, color=GOLD), buff=0.16)
        fit(question, 5.6)
        question.shift([6.15 - question.get_right()[0],
                        3.32 - question.get_center()[1], 0])
        blocs = [("حقوق", GOLD, (240, 180, 41)),
                 ("إشراقة كانون", TEAL, (45, 212, 191)),
                 ("أبشر يا عراق", CORAL, (251, 113, 133)),
                 ("نواب من بدر", SKY, (86, 180, 233)),
                 ("مستقلون", VIOLET, (167, 139, 250))]
        cues = ("s45.huquq", "s45.ishraqa", "s45.abshir", "s45.badr",
                "s45.independents")
        # helium4-C: one right-aligned Arabic list -- every
        # row's bar on the same right edge, never a diagonal.
        # helium9-audit-B: list dropped 0.12 so «حقوق» clears the
        # context band above it (band edge cut behind the word).
        spots = [(4.55, 2.00), (4.55, 1.06), (4.55, 0.12),
                 (4.55, -0.82), (4.55, -1.76)]
        # helium6-B: faint context line under the question -- the
        # boycott was of the whole cabinet-completion session,
        # not of this ministry alone (script).
        context = big("جلسة استكمال الكابينة كاملة", size=42, color=CREAM)
        context.set_opacity(0.80)
        fit(context, 5.6)
        context.shift([5.95 - context.get_right()[0],
                       2.58 - context.get_center()[1], 0])
        # helium14-F2: band measured FROM the text (pill kit);
        # height*0.94 was shorter than the line it carried, and
        # the old right anchor pushed its edge to the frame.
        context_pill = pill(context, GOLD, pad_x=0.56, pad_y=0.30,
                            opacity=0.55, stroke_width=0)
        clamp_safe(context_pill)
        items = [(question, "fade", "s45.question"),
                 (context_pill, "fade", "s45.question")]
        for (name, color, rgb), cue, (x, y) in zip(blocs, cues, spots):
            lit = glow_ellipse(4.9, 1.45, rgb, 165).move_to([4.75, y, 0])
            bar = RoundedRectangle(corner_radius=0.06, width=0.16, height=0.72,
                                   fill_color=color, fill_opacity=1,
                                   stroke_width=0)
            label = big(name, size=52, color=color)
            if name.startswith("إ"):
                # helium12-audit-2: hamza of إشراقة (glyph 10)
                # nested against its alif foot, not floating below
                shift_glyph_subpath(label, 10, 1, 0, 0.12)
            fit(label, 4.0)
            row = rtl_row(bar, label, buff=0.28)
            row.shift([6.15 - row.get_right()[0],
                       y - row.get_center()[1], 0])
            items += [(lit, "fade", cue), (row, "slide_l", cue)]
        cine(self, plate_mob, items)

class S46WhyBoycott(Scene):
    """dec25: a real meeting table with empty chairs that light up
    one by one to 25; one reason sign at a time. Flat chair icons
    and stacked slabs deleted."""
    def construct(self):
        plate_mob = plate2("../ch02_04/boardroom.jpg", focus=(0.5, 0.45),
                           darken=0.62, tint=0.24, sat=0.85,
                           scrims=(("top", 0.70, 0.44), ("bottom", 0.70, 0.42),
                                   ("left", 0.62, 0.48)),
                           glow=(0.55, 0.42, (251, 113, 133), 34))
        hero = VGroup(bignum("25", size=225, color=CORAL),
                      big("وزيراً", size=74, color=CREAM),
                      big("من 26 حقيبة · وحدة شاغرة", size=38,
                          color=CREAM))
        hero.arrange(DOWN, buff=0.14)
        fit(hero, 4.05).move_to([-4.80, 0.05, 0])
        # helium4-C: the yellow V of seat dots is deleted --
        # the table and chairs themselves carry the 25.
        # helium2: the script's reason only -- «اعتراض على توسيع
        # الحكومة», boycott of the whole cabinet-completion
        # session, «مو بس هاي الوزارة». The invented أزمة مالية /
        # دولار صاعد / بلا اتفاق signs are deleted.
        reasons = []
        for name, color in [("اعتراض على توسيع الحكومة", GOLD),
                            ("مقاطعة جلسة الكابينة كلها", TEAL),
                            ("مو بس هاي الوزارة", CORAL)]:
            text = fit(big(name, size=50, color=color), 7.6)
            sign = VGroup(dark_band(text.width + 0.85, 1.05, 0.82), text)
            sign[1].move_to(sign[0].get_center())
            # helium10-B: the reason sign is anchored over the
            # expansion panel (same centre x), never floating
            # alone at the top of an empty table.
            sign.move_to([2.05, 3.02, 0])
            reasons.append(sign)
        for extra in reasons[1:]:
            extra.set_opacity(0)
        sign_group = VGroup(*reasons)

        def cycle_reasons(scene):
            steps = [FadeIn(reasons[0], run_time=0.45)]
            for prev, nxt in zip(reasons, reasons[1:]):
                steps += [FadeOut(prev, run_time=0.35),
                          FadeIn(nxt, run_time=0.45)]
            return Succession(*steps)

        # helium6-B: the expansion made visible over the empty
        # table -- 26 ministry tiles (25 filled, one vacant
        # outline) and, above them, the 3 deputy PMs the script
        # adds on top («فوگاهم تلث نواب لرئيس الوزراء»).
        # helium10-B: panel grown up into the empty middle of
        # the table; tiles/deputies spread over its full height.
        panel = RoundedRectangle(
            corner_radius=0.20, width=8.15, height=3.55,
            fill_color="#12002B", fill_opacity=0.82,
            stroke_color=CORAL, stroke_width=3,
            stroke_opacity=0.65).move_to([2.05, -1.72, 0])
        deputies = rtl_row(
            big("وفوقهم", size=44, color=CREAM),
            bignum("3", size=76, color=GOLD),
            big("نواب رئيس وزراء", size=50, color=CREAM),
            *[chair(width=0.42, color=c)
              for c in (GOLD, TEAL, VIOLET)], buff=0.26)
        fit(deputies, 7.55).move_to([2.05, -0.72, 0])
        tile_colors = (TEAL, GOLD, SKY, VIOLET, CORAL)
        tiles = VGroup()
        for i in range(26):
            row, col = divmod(i, 13)  # RTL: first tile rightmost
            if i == 25:  # the one vacant portfolio
                tile = RoundedRectangle(
                    corner_radius=0.07, width=0.50, height=0.46,
                    fill_opacity=0, stroke_color=CREAM, stroke_width=3,
                    stroke_opacity=0.85)
            else:
                tile = RoundedRectangle(
                    corner_radius=0.07, width=0.50, height=0.46,
                    fill_color=tile_colors[i % len(tile_colors)],
                    fill_opacity=0.92, stroke_width=0)
            tile.move_to([5.62 - col * 0.585, -1.88 - row * 0.85, 0])
            tiles.add(tile)
        expansion = Group(panel, deputies, tiles)
        cine(self, plate_mob,
             [(hero, "zoom", "s46.hero"),
              (expansion, "up", "s46.hero"),
              (sign_group, cycle_reasons, "s46.reasons")])


class S47Attendance261(Scene):
    """Mustafa 2026-12-26: counting starts from the RIGHT (RTL) -
    the 261 present fill the arcs from the right, the 68 absent
    are the left wedge; seats light up right-to-left in order."""
    def construct(self):
        plate_mob = stage(glow=(45, 212, 191), cx=0.5)
        radii = [2.15, 2.45, 2.75, 3.05, 3.35, 3.65, 3.95]
        weights = [r for r in radii]
        counts = [round(329 * w / sum(weights)) for w in weights]
        counts[-1] += 329 - sum(counts)
        spots = []
        for radius, count in zip(radii, counts):
            for i in range(count):
                deg = 12 + i * (156 / max(count - 1, 1))  # right -> left
                ang = math.radians(deg)
                spots.append((deg, radius,
                              radius * math.cos(ang) * 1.52,
                              -2.45 + radius * math.sin(ang) * 0.98))
        spots.sort(key=lambda t: (t[0], t[1]))  # RTL count order
        seats = VGroup()
        for idx, (_deg, _r, x, y) in enumerate(spots):
            if idx < 261:
                s = Dot(radius=0.082, color=TEAL)
            else:
                s = Circle(radius=0.082, stroke_color=CORAL,
                           stroke_width=3.5)
            s.move_to([x, y, 0])
            seats.add(s)
        hero = rtl_row(bignum("261", size=200, color=TEAL),
                       big("حضر", size=72, color=CREAM), buff=0.34)
        fit(hero, 6.4).move_to([1.55, 2.72, 0])
        absent = rtl_row(bignum("68", size=92, color=CORAL),
                         big("غاب", size=54, color=CREAM), buff=0.28)
        fit(absent, 3.6).move_to([-4.85, 1.72, 0])
        total = rtl_row(big("من", size=46, color=CREAM),
                        bignum("329", size=80, color=GOLD),
                        big("نائباً", size=46, color=CREAM), buff=0.26)
        total.move_to([0, -2.62, 0])

        def light_rtl(scene):
            return LaggedStart(*[FadeIn(s, scale=0.4) for s in seats],
                               lag_ratio=0.004)

        cine(self, plate_mob,
             [(seats, light_rtl, "s47.seats"),
              (hero, "zoom", "s47.present"),
              (total, "up", "s47.total"), (absent, "grow", "s47.absent")])

class S48BoycottersVsAbsent(Scene):
    """helium12-B: the two panels are true AREA-proportional
    squares on one shared baseline -- side(68) = 4.2, so
    side(18) = 4.2*sqrt(18/68) = 2.160 and the areas stand
    68:18 exactly (the side ratio alone must never be read
    as the value ratio, hence the «المساحة متناسبة مع العدد»
    tag between them). 18 right (first spoken, RTL), 68
    left, the script's question on a pill in the gap.
    helium14-A: both squares scaled down together (ratio
    untouched) and pushed outward so the scale tag between
    them is genuinely larger with air on every side."""
    def construct(self):
        plate_mob = plate2("seats.jpg", focus=(0.62, 0.32), darken=0.42,
                           tint=0.26, flip=True,  # fix2: new angle
                           scrims=(("bottom", 0.62, 0.38), ("top", 0.45, 0.32)))
        # ثمنطعش spoken; «أكثر من 15» deleted 2026-12-19.
        side68 = 4.2
        side18 = side68 * math.sqrt(18 / 68)
        base_y = -2.45
        x68, x18 = -4.15, 4.55
        sq68 = RoundedRectangle(
            corner_radius=0.16, width=side68, height=side68,
            fill_color="#12002B", fill_opacity=0.78,
            stroke_color=SKY, stroke_width=5, stroke_opacity=0.90)
        sq68.move_to([x68, base_y + side68 / 2, 0])
        sq18 = RoundedRectangle(
            corner_radius=0.12, width=side18, height=side18,
            fill_color="#12002B", fill_opacity=0.78,
            stroke_color=CORAL, stroke_width=5, stroke_opacity=0.90)
        sq18.move_to([x18, base_y + side18 / 2, 0])
        absent = VGroup(bignum("68", size=230, color=SKY),
                        big("كل الغائبين", size=62, color=CREAM))
        absent.arrange(DOWN, buff=0.26)
        fit(absent, side68 - 0.62).move_to(sq68.get_center())
        declared = VGroup(bignum("18", size=118, color=CORAL),
                          big("نواب الكتل", size=40, color=CREAM),
                          big("الثلاث", size=40, color=CREAM))
        declared.arrange(DOWN, buff=0.14)
        fit(declared, side18 - 0.40).move_to(sq18.get_center())
        # helium10-B: the script's question «شگد من الغايبين
        # مقاطع صدگ؟» in words on a pill between the squares,
        # dashed link 18 (right) -> 68 (left) behind it.
        gap_cx = (sq68.get_right()[0] + sq18.get_left()[0]) / 2
        # helium14-F2: dashed link deleted -- behind the pill it
        # showed only as two floating dashes either side of it.
        q_text = VGroup(big("شگد منهم", size=44, color=GOLD),
                        big("مقاطع صدگ؟", size=44, color=CREAM))
        q_text.arrange(DOWN, buff=0.14)
        # helium14-A: the widened gap (5.52) lets the pill
        # breathe too; the dashed link still shows as two
        # clear segments either side of it.
        fit(q_text, 3.55)
        q_bg = RoundedRectangle(
            corner_radius=0.24, width=q_text.width + 0.72,
            height=q_text.height + 0.58, fill_color="#12002B",
            fill_opacity=0.94, stroke_color=GOLD, stroke_width=4)
        q_bg.move_to([gap_cx, 1.42, 0])
        q_text.move_to(q_bg.get_center())
        q = Group(q_bg, q_text)
        # scale tag: area, not side, carries the ratio
        # helium14-A: tag text fitted 4.30 wide (was 3.30,
        # effective ~29pt) with deeper padding and a full
        # 0.85 of clear air below the question pill.
        tag_t = VGroup(big("المساحة متناسبة", size=58, color=GOLD),
                       big("مع العدد", size=58, color=GOLD))
        tag_t.arrange(DOWN, buff=0.18)
        fit(tag_t, 4.30)
        tag_bg = RoundedRectangle(
            corner_radius=0.30, width=tag_t.width + 0.78,
            height=tag_t.height + 0.62, fill_color="#12002B",
            fill_opacity=0.92, stroke_color=GOLD, stroke_width=3.5)
        tag_bg.move_to([gap_cx, -1.18, 0])
        tag_t.move_to(tag_bg.get_center())
        tag = Group(tag_bg, tag_t)
        cine(self, plate_mob,
             [(sq18, "fade", "s48.declared"),
              (declared, "grow", "s48.declared"), (q, "grow", "s48.q"),
              (tag, "fade", "s48.q"),
              (sq68, "fade", "s48.absent"),
              (absent, "grow", "s48.absent")])




def _s49_plate():
    """helium9-B radical rebuild (was flat: beige wall + grey
    door split down the middle). Three real layers with depth:
    the chamber seat-rows receding as the back world, the ajar
    door as a tall foreground hero on the right with a warm
    rim of light down its opening edge, and the empty waiting
    chairs large in the left foreground; a wedge of door-light
    falls across the seats toward the chairs.
    Photos (already licensed in this project): seats.jpg and
    door_open.jpg CC BY 2.0 Shixart1985 (SOURCES-ch05_07),
    empty_office.jpg CC0 (SOURCES-ch08_10)."""
    import numpy as np
    from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

    # back world: chamber rows, deep indigo grade
    base = _cover(_open("seats.jpg"), W, H, (0.42, 0.42))
    base = ImageEnhance.Color(base).enhance(0.72)
    base = ImageEnhance.Contrast(base).enhance(1.12)
    base = ImageEnhance.Brightness(base).enhance(0.52)
    base = Image.blend(base, Image.new("RGB", (W, H), (18, 0, 43)), 0.34)
    base = base.filter(ImageFilter.GaussianBlur(1.6))

    # door hero, right foreground, full height
    door = _open("door_open.jpg")
    # tight on the door itself: a thin slit of lit room, the
    # black handle, the panel -- not the beige wall beyond
    door = door.crop((round(door.width * 0.44), round(door.height * 0.08),
                      round(door.width * 1.00), round(door.height * 0.74)))
    dw = round(W * 0.42)
    door = _cover(door, dw, H, (0.55, 0.50))
    door = ImageEnhance.Color(door).enhance(1.05)
    door = ImageEnhance.Contrast(door).enhance(1.12)
    # helium12-B: door darkened harder -- the gold «باب
    # محاصصة؟» sat on pale grey and lost contrast.
    door = ImageEnhance.Brightness(door).enhance(0.62)
    door = Image.blend(door, Image.new("RGB", (dw, H), (18, 0, 43)), 0.30)
    # warm light strengthening toward the opening (left) edge
    arr = np.asarray(door).astype(np.float32)
    a = np.repeat((np.clip(1 - np.linspace(0, 1, dw)[None, :] / 0.30,
                           0, 1) ** 1.7 * 0.17), H, axis=0)[..., None]
    arr = arr * (1 - a) + np.array([255, 176, 82], dtype=np.float32) * a
    door = Image.fromarray(np.clip(arr, 0, 255).astype("uint8"))
    xx = np.linspace(0, 1, dw)[None, :]
    mask = (np.clip(xx / 0.16, 0, 1) ** 1.3 * 255).astype("uint8")
    mask = Image.fromarray(np.repeat(mask, H, axis=0))
    mask = mask.filter(ImageFilter.GaussianBlur(16))
    base.paste(door, (W - dw, 0), mask)

    # wedge of door-light across the seats toward the chairs
    wedge = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(wedge).polygon(
        [(W * 0.585, H * 0.46), (W * 0.585, H * 0.86),
         (W * 0.02, H * 1.0), (W * 0.30, H * 0.62)],
        fill=(255, 176, 82, 32))
    wedge = wedge.filter(ImageFilter.GaussianBlur(130))
    base = Image.alpha_composite(base.convert("RGBA"), wedge).convert("RGB")

    # helium14-F2: ghost chairs layer deleted -- its feathered
    # mask left a translucent chair/door double-exposure over
    # the chamber rows. Chamber + door carry the shot cleanly.
    base = _vignette(base)
    # helium12-B: top/right scrims strengthened behind the title
    for side, strength, frac in (("top", 0.58, 0.36), ("bottom", 0.52, 0.34),
                                 ("right", 0.48, 0.44)):
        base = _scrim(base, side, strength, frac)
    base = base.filter(ImageFilter.UnsharpMask(2.2, 68, 2))
    # helium12-B: key bumped -- _mob caches by key alone, the
    # darkened door/title scrims must not serve the old plate
    return _mob(base, "helium14f2|s49|chamber+door-hero-dark")


class S49QuotaFear(Scene):
    """helium9-B radical: the door is the visual hero -- tall,
    lit down its opening edge, light wedging across receding
    chamber rows to the empty waiting chairs in the left
    foreground. «باب محاصصة؟» stands huge on the door; the two
    sides of the script question (line 37) are two choice
    chips with icons, neither asserted."""
    def construct(self):
        plate_mob = _s49_plate()
        spill = glow_ellipse(9.5, 6.2, (255, 175, 80), 46)
        spill.move_to([0.9, -0.5, 0])
        phrase = VGroup(
            big("باب", size=170, color=GOLD),
            rtl_row(big("محاصصة", size=150, color=GOLD),
                    qmark(size=150, color=CORAL), buff=0.16))
        # helium9-audit-B: buff 0.08 parked the ب dot of «باب»
        # on the ا of «محاصصة» (read as a floating hamza);
        # lines spread, phrase dropped a touch to keep the top.
        phrase.arrange(DOWN, buff=0.36, aligned_edge=RIGHT)
        fit(phrase, 4.85).move_to([3.70, 1.76, 0])
        clamp_safe(phrase)  # F2: باب محاصصة off the right edge
        # helium12-B: darker halo behind the title for contrast
        phrase_glow = glow_mob((18, 0, 43), 7.2, 215)
        phrase_glow.set_height(4.2)
        phrase_glow.move_to([3.70, 1.85, 0])

        def choice(x, color, icon_name, text):
            body = rtl_row(big(text, size=54, color=CREAM),
                           deep_icon(icon_name, color, height=0.72),
                           buff=0.30)
            fit(body, 4.55)
            card = RoundedRectangle(
                corner_radius=0.18, width=body.width + 0.85,
                height=1.18, fill_color="#12002B", fill_opacity=0.90,
                stroke_color=color, stroke_width=4,
                stroke_opacity=0.90).move_to([x, -2.82, 0])
            body.move_to(card.get_center())
            return Group(card, body)

        # RTL: first spoken (درجات حزبية) on the right
        chip_r = choice(3.55, CORAL, "people-fill", "درجات حزبية؟")
        chip_l = choice(-3.55, TEAL, "wallet-fill", "ضبط الصرف؟")
        or_word = big("لو", size=58, color=GOLD).move_to([0, -2.82, 0])
        cine(self, plate_mob,
             [(spill, "fade", "s49.door"),
              (phrase_glow, "fade", "s49.door_lab"),
              (phrase, "zoom", "s49.door_lab"),
              (chip_r, "up", "s49.posts"),
              (or_word, "grow", "s49.wanted"),
              (chip_l, "up", "s49.wanted")])


class S50YasiriWarning(Scene):
    """helium9-B: the two comparative bars are DELETED -- 25
    قسماً and 75 شعبة are different units and must never read
    on one shared scale. Two separate, staggered cards (no
    common baseline, no bar lengths to compare); the unit
    clarification itself stays in S51. Script line 37:
    حسب النقل عنها 25 قسم على الأقل وعشرات الشعب، وبعض
    النقلات عنها أكثر من 75 شعبة."""
    def construct(self):
        plate_mob = plate2("../ch08_10/archive_shelves.jpg", focus=(0.58, 0.45),
                           darken=0.54, tint=0.32, sat=0.52, blur=3.2,
                           scrims=(("left", 0.78, 0.54), ("right", 0.72, 0.52),
                                   ("top", 0.68, 0.42),
                                   ("bottom", 0.68, 0.42)),
                           glow=(0.74, 0.30, (251, 113, 133), 42))
        who = VGroup(big("تحذير", size=142, color=CORAL),
                     big("هيام الياسري", size=56, color=CREAM))
        who.arrange(DOWN, buff=0.16)
        fit(who, 5.2).move_to([3.55, 2.25, 0])

        def figure_card(x, y, width, color, icon_name, row):
            fit(row, width - 1.95).move_to([x + 0.45, y, 0])
            card = RoundedRectangle(
                corner_radius=0.20, width=width, height=1.92,
                fill_color="#12002B", fill_opacity=0.90,
                stroke_color=color, stroke_width=4,
                stroke_opacity=0.90).move_to([x, y, 0])
            icon_mob = deep_icon(icon_name, color, height=0.78)
            icon_mob.move_to([x - width / 2 + 0.62, y, 0])
            return Group(card, row, icon_mob)

        dept = figure_card(
            -3.75, 0.95, 6.05, GOLD, "building-fill",
            rtl_row(big("ما لا يقل عن", size=42, color=CREAM),
                    bignum("25", size=118, color=GOLD),
                    big("قسماً", size=56, color=CREAM), buff=0.26))
        # staggered right and wider: a different unit, a
        # different card -- nothing aligns into a scale.
        section = figure_card(
            -3.30, -1.55, 6.85, CORAL, "diagram-3-fill",
            rtl_row(big("بعض النقلات:", size=42, color=CORAL),
                    big("أكثر من", size=42, color=CREAM),
                    bignum("75", size=118, color=CORAL),
                    big("شعبة", size=56, color=CREAM), buff=0.24))
        # helium13-D: the small floating drawers photo is gone;
        # one unified archive plate plus a single balanced
        # archive hero icon under her name.
        hero_ring = Circle(radius=1.58, stroke_color=CORAL,
                           stroke_width=5, stroke_opacity=0.55)
        hero_ring.move_to([3.65, -1.30, 0])
        hero_icon = deep_icon("archive-fill", CORAL, height=2.05)
        hero_icon.move_to(hero_ring.get_center())
        drawers = Group(
            glow_ellipse(5.6, 4.6, (251, 113, 133), 46)
            .move_to([3.65, -1.30, 0]),
            hero_ring, hero_icon)
        cine(self, plate_mob,
             [(glow_ellipse(6.2, 4.4, (251, 113, 133), 54).move_to([3.55, 2.25, 0]),
               "fade", "s50.who"),
              (who, "right", "s50.who"),
              (drawers, "up", "s50.who"),
              (dept, "zoom", "s50.dept"),
              (section, "zoom", "s50.section")])


class S51SecondFormula(Scene):
    """helium5-B: two SEPARATE units, no shared plinth/baseline/
    scale. Right (first spoken): departments, ما لا يقل عن 25
    قسماً, a 5x5 dot grid. Left: sections as their own unit --
    عشرات الشعب (dashed, vague) and أكثر من 75 شعبة (solid
    report) -- never compared in height with the 25. Script
    line 37; the counting unit itself stays the open question."""
    def construct(self):
        plate_mob = plate2("seats.jpg", focus=(0.5, 0.45), darken=0.34,
                           tint=0.50, sat=0.45, blur=8.0,
                           scrims=(("top", 0.74, 0.42),
                                   ("bottom", 0.80, 0.42)))
        divider = Line([0.15, 2.55, 0], [0.15, -2.05, 0], color=CREAM,
                       stroke_width=4, stroke_opacity=0.45)
        # right unit: departments
        dept_panel = RoundedRectangle(
            corner_radius=0.20, width=5.55, height=4.75,
            fill_color="#12002B", fill_opacity=0.88,
            stroke_color=GOLD, stroke_width=5).move_to([3.55, 0.32, 0])
        dept_head = rtl_row(big("ما لا يقل عن", size=44, color=CREAM),
                            bignum("25", size=118, color=GOLD),
                            big("قسماً", size=58, color=GOLD), buff=0.26)
        fit(dept_head, 5.0).move_to([3.55, 1.95, 0])
        # helium6-audit-B: compressed grid so the last dot row clears
        # the hamza of أقسام below (was overlapping it)
        grid = VGroup(*[Dot([5.15 - (i % 5) * 0.80, 0.98 - (i // 5) * 0.42, 0],
                           radius=0.15, color=GOLD) for i in range(25)])
        dept_unit = big("وحدة: أقسام", size=38, color=CREAM)
        dept_unit.move_to([3.55, -1.36, 0])  # helium5-final: inside panel, level with sec_unit
        dept = Group(dept_panel, dept_head, grid, dept_unit)
        # left unit: sections, two reports, no solid scale
        sec_panel = RoundedRectangle(
            corner_radius=0.20, width=5.55, height=4.75,
            fill_color="#12002B", fill_opacity=0.88,
            stroke_color=CORAL, stroke_width=5).move_to([-3.30, 0.32, 0])
        dozens = big("عشرات الشعب", size=50, color=TEAL)
        # helium6-audit-B: narrower text + wider dashed box so the
        # dashes no longer cut through ع (right) and ب (left)
        fit(dozens, 4.25).move_to([-3.30, 1.98, 0])
        dozens_box = DashedVMobject(
            RoundedRectangle(corner_radius=0.14, width=5.05, height=1.28,
                             fill_opacity=0, stroke_color=TEAL,
                             stroke_width=4),
            num_dashes=36, dashed_ratio=0.55).move_to([-3.30, 1.98, 0])
        over75 = rtl_row(big("أكثر من", size=46, color=CREAM),
                         bignum("75", size=118, color=CORAL),
                         big("شعبة", size=58, color=CREAM), buff=0.26)
        fit(over75, 5.0).move_to([-3.30, 0.55, 0])
        sec_unit = big("وحدة: شعب", size=44, color=CREAM)
        sec_unit.move_to([-3.30, -1.42, 0])
        # helium14-F2: the 75 panel was empty below its figure
        # while the 25 panel carries the dot grid; one large
        # branching icon balances the two panels (dots untouched).
        sec_icon = deep_icon("diagram-3-fill", CORAL, height=0.95)
        sec_icon.move_to([-3.30, -0.72, 0])
        unit = big("وحدة العدّ تحتاج نص المؤتمر الكامل", size=50, color=GOLD)
        fit(unit, 10.5).move_to([0.15, -2.85, 0])
        cine(self, plate_mob,
             [(divider, "create", "s51.departments"),
              (dept, "zoom", "s51.departments"),
              (sec_panel, "fade", "s51.dozens"),
              (Group(dozens_box, dozens), "up", "s51.dozens"),
              (over75, "zoom", "s51.over75"),
              (sec_icon, "grow", "s51.over75"),
              (sec_unit, "up", "s51.over75"),
              (unit, "up", "s51.unit")])

class S52Number950vs590(Scene):
    """Two decision stamps collide; the 950 stamp has no publication."""
    def construct(self):
        plate_mob = plate("stamp_office.jpg", focus=(0.5, 0.5), darken=0.52,
                          tint=0.30, scrims=(("bottom", 0.70, 0.42),
                                             ("top", 0.66, 0.38)))

        def stamp(x, value, color, sub, tilt, faded=False):
            ring = Circle(radius=1.72, stroke_color=color, stroke_width=13,
                          stroke_opacity=0.45 if faded else 0.95)
            # helium9-audit-B: face 2.45 wide cut both numbers
            # through the inner ring; face narrowed and the
            # inner ring opened so digits sit wholly inside it.
            inner = Circle(radius=1.50, stroke_color=color, stroke_width=5,
                           stroke_opacity=0.4 if faded else 0.8)
            face = VGroup(big("قرار", size=54, color=color),
                          bignum(value, size=150, color=color))
            face.arrange(DOWN, buff=0.14)
            fit(face, 2.18)
            sub_mob = big(sub, size=52, color=CREAM)
            fit(sub_mob, 4.6).move_to([x, -1.85, 0])
            band = dark_band(sub_mob.width + 0.8, sub_mob.height + 0.55, 0.78)
            band.move_to(sub_mob.get_center())
            mob = VGroup(ring, inner, face)
            mob.rotate(math.radians(tilt)).move_to([x, 0.55, 0])
            return VGroup(mob, band, sub_mob)

        cited = stamp(3.70, "950", CORAL, "استشهاد الياسري", 0, faded=True)
        # helium2: 590 is «الرقم المتداول», never «منشور رسمياً»
        published = stamp(-3.70, "590", GREEN, "الرقم المتداول", 0)
        clash = qmark(size=96, color=GOLD).move_to([0, 0.45, 0])  # F2: clear of both rings
        # helium13-D: light dimming pool behind the ؟ so the
        # 950/590 confrontation stands out from the stamp plate.
        clash_pool = Group(
            glow_ellipse(3.6, 3.6, (18, 0, 43), 238)
            .move_to([0, 0.45, 0]),
            glow_ellipse(2.5, 2.5, (18, 0, 43), 232)
            .move_to([0, 0.45, 0]))
        question = big("خطأ استشهاد؟ لو وثيقة ما انشرت؟", size=64,
                       color=CREAM)
        fit(question, 9.6).move_to([0.35, 3.18, 0])  # F2: title size step up
        clamp_safe(question)
        cine(self, plate_mob,
             [(question, "fade", "s52.question"),
              (cited, "drop", "s52.cited"),
              (published, "drop", "s52.published"),
              (clash_pool, "fade", "s52.clash"),
              (clash, "grow", "s52.clash")])



class S52bStaff300to600(Scene):
    """helium14-A coverage shot, montage order after S52 and
    before S53. Script line 39: the minister said the new
    ministry starts at نحو تلثمية and reaches نحو ستمية
    موظف, بلا موعد للوصول; does the 600 include all the
    transferees or only the ministry centre, against the
    Authority staff's own حوالي أربعة آلاف? Giant numbers
    over the real Mutanabbi crowd (backs, flipped from its
    S71 angle, CC BY-SA 4.0 documented SOURCES-ch08_10):
    300 right, a left-pointing RTL arrow to 600, person
    icons doubling 3 -> 6 beneath them, the no-date tag
    under the arrow, then مقابل حوالي 4,000 كوادر الهيئة
    and the scope question. نحو/حوالي stay on screen --
    neither figure is asserted exact."""
    def construct(self):
        plate_mob = plate2("../ch08_10/mutanabbi_backs.jpg",
                           focus=(0.5, 0.42), darken=0.46, tint=0.38,
                           sat=0.82, blur=1.6, flip=True,
                           scrims=(("top", 0.80, 0.44),
                                   ("bottom", 0.84, 0.46),
                                   ("left", 0.55, 0.45),
                                   ("right", 0.55, 0.45)),
                           glow=(0.5, 0.42, (240, 180, 41), 34))

        def people(n, color):
            row = VGroup(*[icon("person-fill", color, 0.56)
                           for _ in range(n)])
            row.arrange(RIGHT, buff=0.16)
            return row

        # right, first spoken: نحو 300, three people beneath
        start = rtl_row(big("نحو", size=54, color=CREAM),
                        bignum("300", size=175, color=SKY), buff=0.30)
        fit(start, 3.55).move_to([4.45, 2.02, 0])
        start_people = people(3, SKY).move_to([4.65, 0.68, 0])
        start_block = Group(start, start_people)
        # RTL arrow points LEFT, 300 -> 600
        arrow = Arrow([2.42, 2.02, 0], [0.78, 2.02, 0], color=GOLD,
                      stroke_width=11, buff=0,
                      max_tip_length_to_length_ratio=0.30)
        # left of the arrow: نحو 600 موظف, six people beneath
        reach = rtl_row(big("نحو", size=54, color=CREAM),
                        bignum("600", size=175, color=GOLD),
                        big("موظف", size=58, color=CREAM), buff=0.30)
        fit(reach, 4.45).move_to([-1.95, 2.02, 0])
        reach_people = people(6, GOLD).move_to([-2.30, 0.68, 0])
        # no arrival date, tagged under the arrow itself
        nodate_t = big("بلا موعد وصول", size=46, color=CORAL)
        fit(nodate_t, 2.85)
        nodate_bg = RoundedRectangle(
            corner_radius=0.26, width=nodate_t.width + 0.52,
            height=nodate_t.height + 0.38, fill_color="#12002B",
            fill_opacity=0.92, stroke_color=CORAL, stroke_width=3.5)
        nodate_bg.move_to([1.58, 0.92, 0])  # F2: clear of both icon rows
        nodate_t.move_to(nodate_bg.get_center())
        nodate = Group(nodate_bg, nodate_t)
        reach_block = Group(arrow, reach, reach_people, nodate)
        # مقابل divider with its word on the line
        divider = DashedVMobject(
            Line([6.35, -0.28, 0], [-6.35, -0.28, 0], color=CREAM,
                 stroke_width=4, stroke_opacity=0.55), num_dashes=26)
        versus_t = big("مقابل", size=44, color=GOLD)
        fit(versus_t, 1.9)
        versus_bg = RoundedRectangle(
            corner_radius=0.24, width=versus_t.width + 0.56,
            height=versus_t.height + 0.34, fill_color="#12002B",
            fill_opacity=0.95, stroke_color=GOLD, stroke_width=3)
        versus_bg.move_to([0, -0.28, 0])
        versus_t.move_to(versus_bg.get_center())
        versus = Group(divider, versus_bg, versus_t)
        # bottom right: كوادر الهيئة حوالي 4,000, their own count
        staff_lab = rtl_row(big("كوادر الهيئة", size=56, color=CREAM),
                            big("حوالي", size=50, color=TEAL), buff=0.78)
        fit(staff_lab, 5.40)
        staff_num = bignum("4,000", size=195, color=TEAL)
        fit(staff_num, 4.9)
        staff = VGroup(staff_lab, staff_num)
        staff.arrange(DOWN, buff=0.14)
        staff.move_to([3.55, -1.98, 0])
        staff_block = Group(versus, staff)
        # bottom left: the scope question, two balanced lines
        q_t = VGroup(big("يشمل المنقولين", size=56, color=GOLD),
                     big("لو مركز الوزارة بس؟", size=56, color=CREAM))
        q_t.arrange(DOWN, buff=0.16)
        fit(q_t, 5.55)
        q_bg = RoundedRectangle(
            corner_radius=0.26, width=q_t.width + 0.72,
            height=q_t.height + 0.56, fill_color="#12002B",
            fill_opacity=0.92, stroke_color=CORAL, stroke_width=4)
        q_bg.move_to([-3.45, -1.98, 0])
        q_t.move_to(q_bg.get_center())
        question = Group(q_bg, q_t)
        cine(self, plate_mob,
             [(start_block, "zoom", "s52b.start300"),
              (reach_block, "zoom", "s52b.to600"),
              (question, "up", "s52b.question"),
              (staff_block, "zoom", "s52b.staff4000")])


class S53PostsBeforeBudget(Scene):
    """helium7-B: de-crowded. The repeated 25/75 figures (already
    S50/S51) are deleted; the crane plate is dimmed so its arm
    no longer crosses the title, and the title sits below the
    arm in clear sky. Script: مناصب تنخلق قبل ما نعرف منين
    تندفع، وبلا جدول بميزانية الوزارة وكلفة تأسيسها.
    helium14-A: the calm shot gets its hero -- «بلا ميزانية
    معلنة» scaled up to dominate the left half, and a giant
    gold ؟ in a lit ring hangs from a dashed cable in the
    empty sky over the building, the load the crane lifts
    instead of a budget. Content unchanged."""
    def construct(self):
        plate_mob = plate2("crane_night.jpg", focus=(0.46, 0.62),  # F2: arm lifted off the title
                           darken=0.46, tint=0.14, sat=0.95, blur=5.0,
                           scrims=(("bottom", 0.66, 0.38), ("left", 0.55, 0.46),
                                   ("top", 0.50, 0.34)))
        building = fg("../ch08_10/bank.jpg", 6.3, 6.4, focus=(0.45, 0.74),
                      feather=0.20, darken=0.90, tint=0.24, sat=0.85)
        building.move_to([4.05, -1.15, 0])
        posts = big("مناصب ورواتب تنخلق", size=64, color="#FDA4AF")
        fit(posts, 6.7).move_to([-3.40, -1.92, 0])
        late = VGroup(big("بلا ميزانية", size=165, color=TEAL),
                      big("معلنة", size=96, color=GOLD))
        late.arrange(DOWN, buff=0.24)
        fit(late, 6.95).move_to([-3.40, 0.02, 0])
        # helium8-B: the crane arm crosses «بلا ميزانية» itself,
        # so the title gets a strong feathered dimming pool
        # behind it (two stacked indigo ellipses, the tighter one
        # centred on the title line) -- the arm dissolves into
        # the pool instead of striking through the letters.
        late_glow = Group(
            glow_ellipse(10.6, 6.6, (18, 0, 43), 252)
            .move_to([-3.40, 0.28, 0]),
            glow_ellipse(9.6, 4.4, (18, 0, 43), 248)
            .move_to([-3.40, 1.02, 0]),
            glow_ellipse(8.6, 3.2, (18, 0, 43), 250)
            .move_to([-3.40, 0.85, 0]))
        # helium14-A hero symbol: giant ؟ ring hanging in the
        # sky over the building on a dashed crane cable.
        hero_c = [4.55, 2.02, 0]
        # F2: cable ends at a visible hook inside the frame,
        # never clipped by the top edge
        cable = Group(
            DashedVMobject(
                Line([hero_c[0], 3.58, 0],
                     [hero_c[0], hero_c[1] + 1.12, 0],
                     color=GOLD, stroke_width=5, stroke_opacity=0.80),
                num_dashes=5),
            Dot([hero_c[0], 3.58, 0], radius=0.10, color=GOLD))
        hero_ring = Circle(radius=1.12, stroke_color=GOLD, stroke_width=10,
                           fill_color="#12002B", fill_opacity=0.82)
        hero_ring.move_to(hero_c)
        hero_q = qmark(size=165, color=GOLD).move_to(hero_c)
        hero = Group(glow_ellipse(4.6, 4.6, (240, 180, 41), 120)
                     .move_to(hero_c),
                     cable, hero_ring, hero_q)
        question = big("منين تندفع؟", size=70, color=CREAM)
        fit(question, 5.6).move_to([-3.40, -2.88, 0])
        cine(self, plate_mob,
             [(building, "rise", "s53.building"),
              (late_glow, "fade", "s53.roof"),
              (posts, "up", "s53.crane"),
              (late, "zoom", "s53.late"),
              (hero, "drop", "s53.late"),
              (question, "up", "s53.late")])


class S53BBudgetTax10(Scene):
    """helium2 dec26, dedicated shot for the 2027 draft tax.
    Script: المسودة المتداولة تذكر ضريبة مبيعات عشرة بالمية
    على الهاتف النقال والإنترنت, and even its description --
    «استمرار» فرض or فرض جديد بالمسودة -- needs the official
    text. Draft, not enacted law, said on screen. The 20%
    comparison belongs to S53D, after Article 19 (S53C), in
    spoken order."""
    def construct(self):
        plate_mob = plate2("filecabinets.jpg", focus=(0.5, 0.45),
                           darken=0.55, tint=0.34, sat=0.80, blur=2.0,
                           scrims=(("top", 0.76, 0.44), ("bottom", 0.80, 0.46),
                                   ("left", 0.55, 0.45), ("right", 0.55, 0.45)),
                           glow=(0.5, 0.42, (240, 180, 41), 40))
        # helium9-B: the draft is المتداولة and known حسب
        # استعراض منقول (script line 43: حسب استعراض الخبير
        # الاقتصادي نبيل المرسومي وتقارير) -- said in the title.
        # helium11-B: cut to the essence -- circulated draft,
        # the 10% sales tax on mobile/internet, and the open
        # question. ٪ is a separate object left of the digits.
        title = rtl_row(big("مسودة موازنة", size=64, color=CREAM),
                        bignum("2027", size=72, color=GOLD),
                        big("المتداولة", size=64, color=CREAM), buff=0.28)
        fit(title, 10.5).move_to([0.35, 2.95, 0])
        attrib = big("حسب استعراض منقول · مو قانون نافذ", size=42,
                     color=GOLD)
        fit(attrib, 9.5).move_to([0.35, 2.12, 0])
        net = big("على النقال والإنترنت", size=66, color=CREAM)
        # helium12-audit-2: hamza of والإنترنت (glyph 5) nested
        shift_glyph_subpath(net, 5, 1, 0, 0.15)
        # F2: drawn ٪ via pct_num with measured buff -- the glyph
        # ٪ sat touching «على»
        hero = rtl_row(big("ضريبة مبيعات", size=66, color=CREAM),
                       pct_num("10", size=190, color=TEAL),
                       net,
                       buff=0.46)
        fit(hero, 11.8).move_to([0, 0.55, 0])
        question = big("استمرار لو فرض جديد؟", size=68, color=CORAL)
        fit(question, 10.5).move_to([0, -1.55, 0])
        cine(self, plate_mob,
             [(title, "up", "s53b.draft"),
              (attrib, "up", "s53b.draft"),
              (hero, "zoom", "s53b.ten"),
              (question, "up", "s53b.description")])

class S53ETwoBudgetDates(Scene):
    """helium13-D coverage shot. Script line 41: مشروع موازنة
    2027 ناقشه مجلس الوزراء بخمسطعش كانون الأول 2026; بيان
    المجلس قال جلسة إضافية السبت تسعطعش كانون الأول للتصويت
    والإحالة; تقارير إعلامية قالت صوّت وأحاله بيوم المناقشة
    نفسه. روايتان -- both accounts shown, neither asserted.
    Plate: boardroom.jpg (CC0, documented SOURCES-ch02_04).
    helium14-A: small update strip beneath it all -- the
    vote was postponed from 26 to 29 Dec 2026 (script line
    41: بجلسة ستة وعشرين كانون الأول تأجل التصويت عليها
    للثلاثاء تسعة وعشرين كانون الأول); the vertical rhythm
    is compressed so the strip breathes without crowding."""
    def construct(self):
        plate_mob = plate2("../ch02_04/boardroom.jpg", focus=(0.5, 0.45),
                           darken=0.40, tint=0.34, sat=0.72, blur=2.4,
                           scrims=(("top", 0.82, 0.46),
                                   ("bottom", 0.86, 0.48),
                                   ("left", 0.55, 0.45),
                                   ("right", 0.55, 0.45)),
                           glow=(0.5, 0.42, (240, 180, 41), 34))
        title = rtl_row(big("موازنة", size=64, color=CREAM),
                        bignum("2027", size=72, color=GOLD), buff=0.28)
        fit(title, 10.5).move_to([0.35, 3.18, 0])

        def date_card(x, color, day, lines):
            card = RoundedRectangle(
                corner_radius=0.20, width=5.50, height=3.12,
                fill_color="#12002B", fill_opacity=0.90,
                stroke_color=color, stroke_width=4,
                stroke_opacity=0.90).move_to([x, 0.92, 0])
            body = VGroup(
                bignum(day, size=150, color=color),
                rtl_row(big("كانون الأول", size=52, color=CREAM),
                        bignum("2026", size=56, color=CREAM), buff=0.24),
                *[big(s, size=46, color=CREAM) for s in lines])
            body.arrange(DOWN, buff=0.16)
            fit(body, 4.95).move_to(card.get_center())
            return Group(card, body)

        # right, first spoken: the discussion itself, 15 Dec
        discussed = date_card(3.42, GOLD, "15",
                              ("ناقشها مجلس الوزراء",))
        # left: the council statement's extra session, 19 Dec
        statement = date_card(-3.42, TEAL, "19",
                              ("بيان المجلس: جلسة إضافية",
                               "للتصويت والإحالة"))
        clash = qmark(size=96, color=GOLD).move_to([0, 0.92, 0])
        clash_pool = glow_ellipse(2.6, 2.6, (18, 0, 43), 235)
        clash_pool.move_to([0, 0.92, 0])
        # helium14-A vertical rhythm: cards end -0.64,
        # «روايتان» -1.18, reports strip -2.02, update strip
        # -3.02 -- clear air between every band.
        two = big("روايتان", size=50, color=GOLD)
        fit(two, 4.5).move_to([0, -1.08, 0])
        reports_t = big("تقارير إعلامية: صوّت وأحاله بيوم المناقشة نفسه",
                        size=44, color=CREAM)
        fit(reports_t, 10.6)
        reports_bg = RoundedRectangle(
            corner_radius=0.30, width=reports_t.width + 0.72,
            height=reports_t.height + 0.36, fill_color="#12002B",
            fill_opacity=0.92, stroke_color=CORAL, stroke_width=3.5)
        reports_bg.move_to([0, -2.02, 0])
        reports_t.move_to(reports_bg.get_center())
        reports = Group(reports_bg, reports_t)
        # helium14-A update strip: digits are separate objects
        # in the RTL row, reading right to left as spoken.
        update_t = rtl_row(
            big("تحديث: تأجّل التصويت من", size=40, color=GOLD),
            bignum("26", size=48, color=CREAM),
            big("إلى", size=40, color=GOLD),
            bignum("29", size=48, color=TEAL),
            big("كانون الأول", size=40, color=GOLD),
            bignum("2026", size=48, color=CREAM), buff=0.22)
        fit(update_t, 10.4)
        update_bg = RoundedRectangle(
            corner_radius=0.28, width=update_t.width + 0.72,
            height=update_t.height + 0.34, fill_color="#12002B",
            fill_opacity=0.94, stroke_color=GOLD, stroke_width=3)
        update_bg.move_to([0, -3.02, 0])
        update_t.move_to(update_bg.get_center())
        update = Group(update_bg, update_t)
        cine(self, plate_mob,
             [(title, "up", "s53e.discussed"),
              (discussed, "zoom", "s53e.discussed"),
              (statement, "zoom", "s53e.statement"),
              (reports, "up", "s53e.reports"),
              (clash_pool, "fade", "s53e.two"),
              (clash, "grow", "s53e.two"),
              (two, "zoom", "s53e.two"),
              (update, "up", "s53e.update")])


class S53FCelebrityAdFees(Scene):
    """helium13-D coverage shot. Script line 43: استعراض
    المرسومي يذكر رسوم على إعلانات المشاهير وصناع المحتوى،
    بلا نسبة منشورة نكدر نحسبها -- in the circulated draft,
    no published rate, so no number is invented on screen.
    Plate: phone_blank.jpg (CC BY-SA 4.0, documented
    SOURCES-ch11_14), the blank screen as the missing rate."""
    def construct(self):
        plate_mob = plate2("../ch08_10/phone_blank.jpg", focus=(0.5, 0.45),
                           darken=0.42, tint=0.32, sat=0.70, blur=2.6,
                           scrims=(("top", 0.84, 0.48),
                                   ("bottom", 0.86, 0.48),
                                   ("left", 0.60, 0.48),
                                   ("right", 0.60, 0.48)),
                           glow=(0.5, 0.40, (240, 180, 41), 36))
        attrib_t = big("بالمسودة المتداولة · حسب استعراض نبيل المرسومي",
                       size=44, color=GOLD)
        fit(attrib_t, 10.8)
        attrib_bg = RoundedRectangle(
            corner_radius=0.30, width=attrib_t.width + 0.72,
            height=attrib_t.height + 0.38, fill_color="#12002B",
            fill_opacity=0.92, stroke_color=GOLD, stroke_width=3)
        attrib_bg.move_to([0.35, 3.02, 0])
        attrib_t.move_to(attrib_bg.get_center())
        attrib = Group(attrib_bg, attrib_t)
        line1 = big("رسوم إعلانات المشاهير", size=76, color=CREAM)
        fit(line1, 10.6).move_to([0, 1.98, 0])
        line2 = big("وصناع المحتوى", size=84, color=GOLD)
        fit(line2, 11.2).move_to([0, 0.80, 0])
        hero_ring = Circle(radius=0.92, stroke_color=CORAL,
                           stroke_width=5, stroke_opacity=0.60)
        hero_ring.move_to([0, -0.52, 0])
        hero_icon = deep_icon("megaphone-fill", CORAL, height=1.15)
        hero_icon.move_to(hero_ring.get_center())
        hero = Group(glow_ellipse(4.2, 3.4, (251, 113, 133), 44)
                     .move_to([0, -0.52, 0]),
                     hero_ring, hero_icon)
        norate_t = big("بلا نسبة منشورة تُحسب", size=68, color=CORAL)
        fit(norate_t, 10.6)
        norate_bg = RoundedRectangle(
            corner_radius=0.34, width=norate_t.width + 0.84,
            height=norate_t.height + 0.46, fill_color="#12002B",
            fill_opacity=0.94, stroke_color=CORAL, stroke_width=4)
        norate_bg.move_to([0, -2.42, 0])
        norate_t.move_to(norate_bg.get_center())
        norate = Group(norate_bg, norate_t)
        cine(self, plate_mob,
             [(attrib, "up", "s53f.attrib"),
              (line1, "zoom", "s53f.fees"),
              (hero, "grow", "s53f.fees"),
              (line2, "zoom", "s53f.creators"),
              (norate, "zoom", "s53f.norate")])


class S53CArticle19Retain80(Scene):
    """helium10-B: the full Article 19 power on screen, per
    the settled fact -- draft 2027 budget, Article 19 grants
    a minister/governor authority to IMPOSE and AMEND fees
    under administrative controls, retaining 80% (المرسومي /
    analytical paper). Script: المادة تسعطعش بالمسودة تمنح
    الوزراء والمحافظين صلاحية فرض الرسوم وتعديلها بضوابط
    إدارية والاحتفاظ بثمانين بالمية من إيراداتها; تشمل
    وزارة الاقتصاد الرقمي إذا انقرت؟"""
    def construct(self):
        plate_mob = plate2("stamp_office.jpg", focus=(0.5, 0.5),
                           darken=0.38, tint=0.34, sat=0.72, blur=2.6,
                           scrims=(("top", 0.82, 0.46), ("bottom", 0.86, 0.48),
                                   ("left", 0.62, 0.48), ("right", 0.62, 0.48)),
                           glow=(0.5, 0.42, (240, 180, 41), 30))
        title = rtl_row(big("المادة", size=62, color=CREAM),
                        bignum("19", size=92, color=GOLD),
                        big("بمسودة موازنة", size=62, color=CREAM),
                        bignum("2027", size=72, color=GOLD), buff=0.26)
        # helium11-B: three main elements only -- (1) article +
        # attribution, (2) the fee power under administrative
        # controls, (3) the retained 80% and its bar. No
        # «ورقة تحليلية», no extra question line.
        fit(title, 10.6).move_to([0.75, 3.05, 0])  # F2: 2027 clear of the logo
        attrib = big("حسب استعراض نبيل المرسومي", size=42, color=GOLD)
        fit(attrib, 10.5).move_to([0, 2.10, 0])
        who = big("صلاحية للوزراء والمحافظين: فرض الرسوم وتعديلها",
                  size=54, color=CREAM)
        fit(who, 11.6).move_to([0, 1.32, 0])  # helium11-audit-2: clear of controls chip
        controls_t = big("بضوابط إدارية", size=42, color=TEAL)
        # helium12-audit-2: hamza of إدارية (glyph 5) nested
        shift_glyph_subpath(controls_t, 5, 1, 0, 0.10)
        controls_bg = RoundedRectangle(
            corner_radius=0.30, width=controls_t.width + 0.72,
            height=controls_t.height + 0.32, fill_color="#12002B",
            fill_opacity=0.92, stroke_color=TEAL, stroke_width=3.5)
        controls_bg.move_to([0, 0.40, 0])  # helium11-audit-2
        controls_t.move_to(controls_bg.get_center())
        controls = Group(controls_bg, controls_t)
        hero = rtl_row(pct_num("80", size=165, color=GOLD),
                       big("يحتفظون بيها", size=64, color=CREAM), buff=0.52)
        fit(hero, 9.4).move_to([0, -0.85, 0])  # F2: ٪ clear of the dots
        track_w = 11.6
        track = RoundedRectangle(corner_radius=0.24, width=track_w,
                                 height=0.52, fill_color="#46506B",
                                 fill_opacity=0.95, stroke_color=CREAM,
                                 stroke_width=2.5, stroke_opacity=0.5)
        track.move_to([0, -2.05, 0])
        fill = RoundedRectangle(corner_radius=0.24, width=track_w * 0.80,
                                height=0.52, fill_color=GOLD,
                                fill_opacity=1.0, stroke_width=0)
        fill.move_to([track_w / 2 - track_w * 0.80 / 2, -2.05, 0])
        bound_x = track_w / 2 - track_w * 0.80
        tick = Line([bound_x, -1.63, 0], [bound_x, -2.47, 0],
                    color=CREAM, stroke_width=6)
        _vig = glow_mob((18, 0, 43), 8.6, 235)
        _vig.set_height(2.9)
        _vig.move_to(hero.get_center())
        hero_vignette = Group(_vig, _vig.copy())
        cine(self, plate_mob,
             [(title, "up", "s53c.article"),
              (attrib, "up", "s53c.attrib"),
              (who, "up", "s53c.who"),
              (controls, "up", "s53c.who"),
              (hero_vignette, "fade", "s53c.retain"),
              (track, "grow", "s53c.retain"),
              (fill, "bar", "s53c.retain"),
              (tick, "grow", "s53c.retain"),
              (hero, "zoom", "s53c.eighty")])


class S53DTax20CancelledVs10(Scene):
    """helium2 dec26: the 10% against the cancelled 20%, in
    spoken order after Article 19. Script: ألغى القضاء بأيار
    2026 قرار جباية عشرين بالمية على بطاقات الشحن والتطبيقات
    لأنها ضريبة والضريبة بقانون; نسبة العشرة أقل من العشرين
    الملغية بس أساس الحساب يختلف, فالعبء الفعلي يحتاج نص
    القانون وطريقة الحساب مو مقارنة النسبتين وحدها. Bars at
    true 10:20 scale on one baseline, cancelled bar crossed."""
    def construct(self):
        plate_mob = plate2("documents.jpg", focus=(0.5, 0.45),
                           darken=0.48, tint=0.38, sat=0.70, blur=4.5,
                           scrims=(("top", 0.76, 0.44), ("bottom", 0.80, 0.46),
                                   ("left", 0.55, 0.45), ("right", 0.55, 0.45)),
                           glow=(0.5, 0.42, (251, 113, 133), 40))
        base_y = -2.15
        baseline = Line([5.9, base_y, 0], [-5.9, base_y, 0], color=CREAM,
                        stroke_width=6, stroke_opacity=0.9)

        def bar(x, pct, color):
            height = pct * 0.155  # true scale: 20 -> 3.10, 10 -> 1.55
            mob = RoundedRectangle(
                corner_radius=0.10, width=2.35, height=height,
                fill_color=color, fill_opacity=0.92, stroke_width=0)
            mob.move_to([x, base_y + height / 2, 0])
            return mob

        # right, first spoken here: the cancelled 20%
        bar20 = bar(3.55, 20, CORAL)
        # F2: X clipped inside the bar (was overshooting it),
        # and both bars carry an icon so neither reads empty
        cross = VGroup(
            Line([2.52, base_y + 0.18, 0], [4.58, base_y + 2.92, 0],
                 color=CREAM, stroke_width=9),
            Line([2.52, base_y + 2.92, 0], [4.58, base_y + 0.18, 0],
                 color=CREAM, stroke_width=9))
        bar20_icon = icon("credit-card-fill", CREAM, 0.95)
        bar20_icon.move_to([3.55, base_y + 1.55, 0])
        bar10_icon = icon("wifi", INK, 0.80)  # solid glyph, phone duotone washed out
        bar10_icon.move_to([-3.55, base_y + 0.78, 0])
        lab20 = VGroup(
            rtl_row(bignum("%20", size=118, color=CORAL),
                    big("أُلغيت قضائياً", size=52, color=CREAM), buff=0.26),
            big("بطاقات شحن وتطبيقات · أيار 2026", size=46, color=CREAM))
        lab20.arrange(DOWN, buff=0.16)
        fit(lab20, 5.3).move_to([3.45, 2.05, 0])
        clamp_safe(lab20)
        # left: the draft 10%, smaller rate, different base
        bar10 = bar(-3.55, 10, TEAL)
        net10 = big("هاتف نقال وإنترنت", size=50, color=CREAM)
        # helium12-audit-2: hamza of وإنترنت (glyph 5) nested
        shift_glyph_subpath(net10, 5, 1, 0, 0.12)
        lab10 = VGroup(
            rtl_row(bignum("%10", size=118, color=TEAL),
                    big("بالمسودة", size=52, color=CREAM), buff=0.26),
            net10)
        lab10.arrange(DOWN, buff=0.16)
        fit(lab10, 5.2).move_to([-3.45, 0.55, 0])
        clamp_safe(lab10)
        note = big("أساس الحساب قد يختلف", size=58, color=GOLD)
        fit(note, 11.0).move_to([0, -3.05, 0])
        cine(self, plate_mob,
             [(baseline, "create", "s53d.twenty"),
              (bar20, "rise", "s53d.twenty"),
              (bar20_icon, "grow", "s53d.twenty"),
              (lab20, "up", "s53d.twenty"),
              (cross, "create", "s53d.cancelled"),
              (bar10, "rise", "s53d.ten"),
              (bar10_icon, "grow", "s53d.ten"),
              (lab10, "up", "s53d.ten"),
              (note, "up", "s53d.basis")])

