"""Chapter 1 (S01-S08) — real-media cinematic model, S05 gauges v6.

Word-cue animation: every visual element/movement is bound to a literal
spoken word from the script (see build/cues-ch01.md). The animated scene
(anim01_opening.Chapter01) provides scene.at(cue_key) / scene.dur(cue_key)
backed by ASR word timestamps when available, provisional times otherwise.
An element appears/completes exactly at its cue word: at() syncs to the
word start, dur() spans to the next cue word start (the word's own span).
Still renders show the settled state of the same constructions.
"""
from manim import (DOWN, LEFT, RIGHT, UP, Circle, Create, Dot, FadeIn,
                   FadeOut, Group, Line, RoundedRectangle, Scene, SVGMobject,
                   ValueTracker, VGroup, always_redraw)
from manim.utils.rate_functions import ease_out_cubic

from arabic_text import ar, pop_in, write_rtl
from common import (CORAL, FA, GOLD, SKY, TEAL, _flatten, crossfade_plate,
                    ensure_contrast, ensure_logo, header, headline, icon, num,
                    rtl_row, store_shot)
from realmedia import (bg, delivery_driver_plate, document_real, gauge_angle,
                       gauge_dynamic, gauge_face_disc, gauge_plate,
                       gauge_static, glow, split)
from theme import C

CREAM = "#FFF3D6"
SHADOW = "#0A0018"



from common import big as _common_big, bignum as _common_bignum


def big(text, size=84, color=CREAM):
    return VGroup(_common_big(text, size=size, color=color))


def bignum(text, size=200, color=GOLD):
    return VGroup(_common_bignum(text, size=size, color=color))


def _head(head):
    if head is None:
        head = Dot(radius=0.01).set_opacity(0)
    if head.width > 10.6:
        head.scale(10.6 / head.width)
    head.to_edge(UP, buff=getattr(head, "head_buff", 0.42))
    head.set_x(0.55)
    return head


def _still(scene, plate, head, chunks):
    scene.camera.background_color = C.BG
    scene.add(plate, *chunks, _head(head), header())


def _begin(scene, plate, head, cue):
    """Animated entry: persistent logo frontmost; the plate
    crossfades directly from the previous shot at its cue word."""
    scene.camera.background_color = C.BG
    ensure_logo(scene)
    scene.at(cue)
    crossfade_plate(scene, plate, run_time=min(0.6, scene.dur(cue)))
    head = _head(head)
    if head.width > 0.1:
        scene.play(write_rtl(head), run_time=0.7)
    return head


def _end(scene, plate, head, chunks, cue):
    # No fade to empty indigo: the settled shot stays until the next
    # shot's plate crossfades straight over it.
    scene.at(cue)
    store_shot(scene, Group(plate, head, *chunks))


class S01Hook(Scene):
    def build(self):
        plate = bg("oil.jpg", darken=0.78, tint=0.16,
                   scrims=(("bottom", 0.92, 0.55), ("top", 0.5, 0.3)))
        q = big("ثاني مصدر بعد النفط؟", size=86, color=CREAM)
        q.move_to([0.4, -0.85, 0])
        # helium4: the sub-line is a question too (script: رسوم على
        # التطبيقات ترفع كلفة التوصيل؟) -- true Arabic ؟ at its end.
        sub = big("من جيبك… بالتطبيقات؟", size=56, color=GOLD)
        sub.next_to(q, DOWN, buff=0.3)
        return plate, None, [q, sub]

    def construct(self):
        plate, head, (q, sub) = self.build()
        if not getattr(self, "animate_mode", False):
            return _still(self, plate, head, [q, sub])
        head = _begin(self, plate, head, "s01.plate")
        # parallax push-in across the whole shot, under the text beats
        self.at("s01.q")
        self.play(write_rtl(q[0]),
                  plate.animate.scale(1.07).shift(LEFT * 0.18),
                  run_time=self.dur("s01.q", cap=1.6))
        self.at("s01.sub")
        self.play(pop_in(sub, shift=UP * 0.22), run_time=self.dur("s01.sub", cap=0.8))
        _end(self, plate, head, [q, sub], "s01.out")


def _duotone_svg(name, primary, secondary, height=0.8):
    """Load a bundled Font Awesome Pro duotone SVG from icons/fa_pro/duotone/."""
    mob = SVGMobject(str(FA / f"{name}.svg"))
    layers = _flatten(mob)
    for i, layer in enumerate(layers):
        if i == 0 and len(layers) >= 2:
            layer.set_fill(secondary, opacity=0.92).set_stroke(width=0)
        else:
            layer.set_fill(primary, opacity=1.0).set_stroke(width=0)
    mob.height = height
    return mob


class S02NoLaw(Scene):
    """Institutional architectural decree hero for Decision 590 («قرار 590 — بلا قانون خاص»).

    Rebuilt from scratch: full-bleed 4K deep-indigo graded background plate,
    elevated dark-glass institutional decree card with bundled duotone legal
    emblems (scale-balanced, landmark, ban), razor-sharp gold 590 hero numeral,
    and WCAG 2.2 AA verified coral-accented alert pill. Compatible with all
    Chapter01 word cues (s02.plate, s02.doc, s02.hero, s02.out).
    """

    def build(self):
        plate = bg("paper.jpg", darken=0.48, tint=0.46,
                   scrims=(("top", 0.78, 0.36), ("bottom", 0.84, 0.42),
                           ("left", 0.48, 0.32), ("right", 0.48, 0.32)))
        halo = glow((240, 180, 41), width=11.5, alpha=76)
        halo.move_to([0.25, -0.25, 0])

        # Top headline (SMPTE safe, clears top-left persistent logo)
        head = headline("شنو سند الوزارة؟", size=62)
        head.head_buff = 0.24

        # Attribution pill: minister's statement, not a published parliamentary law
        attr_fill = "#140834"
        attr_text = big("حسب بيان وزيرها", size=32,
                        color=ensure_contrast(GOLD, attr_fill))
        attr_box = RoundedRectangle(
            corner_radius=0.28, width=attr_text.width + 0.72, height=0.56,
            fill_color=attr_fill, fill_opacity=0.95,
            stroke_color=GOLD, stroke_width=2.5)
        attr = VGroup(attr_box, attr_text)
        attr.move_to([0.25, 2.24, 0])

        # Elevated dark-glass institutional decree card
        card_cx, card_cy = 0.25, -0.22
        card_w, card_h = 10.6, 3.74
        card_shadow = RoundedRectangle(
            corner_radius=0.28, width=card_w + 0.16, height=card_h + 0.16,
            fill_color="#050010", fill_opacity=0.58, stroke_width=0)
        card_shadow.move_to([card_cx + 0.08, card_cy - 0.10, 0])
        card_bg = RoundedRectangle(
            corner_radius=0.24, width=card_w, height=card_h,
            fill_color="#140732", fill_opacity=0.94,
            stroke_color=GOLD, stroke_width=3.2)
        card_bg.move_to([card_cx, card_cy, 0])
        card_inner = RoundedRectangle(
            corner_radius=0.18, width=card_w - 0.28, height=card_h - 0.28,
            fill_opacity=0, stroke_color=GOLD, stroke_width=1.2,
            stroke_opacity=0.35)
        card_inner.move_to([card_cx, card_cy, 0])
        top_accent = RoundedRectangle(
            corner_radius=0.04, width=card_w - 1.10, height=0.07,
            fill_color=GOLD, fill_opacity=0.95, stroke_width=0)
        top_accent.move_to([card_cx, card_cy + card_h / 2 - 0.13, 0])
        card_rule = Line(
            [card_cx - card_w / 2 + 0.55, card_cy + 0.84, 0],
            [card_cx + card_w / 2 - 0.55, card_cy + 0.84, 0],
            color=GOLD, stroke_width=1.8, stroke_opacity=0.45)
        doc = VGroup(card_shadow, card_bg, card_inner, top_accent, card_rule)

        # Card header metadata row: Cabinet Decree (right) + Parliamentary 76 (left)
        cab_icon = _duotone_svg("landmark", GOLD, "#8A4B00", height=0.42)
        cab_text = big("قرار مجلس الوزراء", size=38,
                       color=ensure_contrast(CREAM, "#140732"))
        small = rtl_row(cab_icon, cab_text, buff=0.24)
        if small.width > 4.6:
            small.scale(4.6 / small.width)
        small.move_to([card_cx + card_w / 2 - 0.60 - small.width / 2,
                       card_cy + 1.30, 0])

        parl = rtl_row(
            big("مع قرار نيابي", size=34,
                color=ensure_contrast("#CFC6E6", "#140732")),
            bignum("76", size=42, color=ensure_contrast(GOLD, "#140732")),
            buff=0.22)
        if parl.width > 3.6:
            parl.scale(3.6 / parl.width)
        parl.move_to([card_cx - card_w / 2 + 0.60 + parl.width / 2,
                      card_cy + 1.30, 0])

        # Hero row inside decree card: legal medallion (right) + «قرار 590» (left)
        medallion_outer = Circle(
            radius=0.84, fill_color="#1F0D4A", fill_opacity=0.96,
            stroke_color=GOLD, stroke_width=3.5)
        medallion_ring = Circle(
            radius=0.72, fill_opacity=0, stroke_color=GOLD,
            stroke_width=1.2, stroke_opacity=0.45)
        scales_ic = _duotone_svg("scale-balanced", GOLD, "#8A4B00", height=0.84)
        scales_ic.move_to(medallion_outer.get_center())
        emblem = VGroup(medallion_outer, medallion_ring, scales_ic)

        decree_label = big("قرار", size=86, color=ensure_contrast(CREAM, "#140732"))
        decree_num = bignum("590", size=188, color=ensure_contrast(GOLD, "#140732"))
        decree_pair = rtl_row(decree_label, decree_num, buff=0.48)
        hero = rtl_row(emblem, decree_pair, buff=0.68)
        if hero.width > card_w - 1.30:
            hero.scale((card_w - 1.30) / hero.width)
        hero.move_to([card_cx, card_cy - 0.44, 0])

        # Bottom contrasting institutional alert pill: «بلا قانون خاص» + ban emblem
        alert_fill = "#2A081A"
        ban_ic = _duotone_svg("ban", CORAL, "#7A1226", height=0.52)
        alert_txt = big("بلا قانون خاص", size=50,
                        color=ensure_contrast(CREAM, alert_fill))
        alert_inner = rtl_row(ban_ic, alert_txt, buff=0.30)
        alert_box = RoundedRectangle(
            corner_radius=0.44,
            width=alert_inner.width + 0.96,
            height=alert_inner.height + 0.36,
            fill_color=alert_fill, fill_opacity=0.97,
            stroke_color=CORAL, stroke_width=4.0)
        alert_inner.move_to(alert_box.get_center())
        stamp = VGroup(alert_box, alert_inner)
        stamp.move_to([card_cx, -2.92, 0])

        return plate, head, [halo, doc, hero, stamp, small, parl, attr]

    def construct(self):
        plate, head, (halo, doc, hero, stamp, small, parl, attr) = self.build()
        chunks = [halo, doc, hero, stamp, small, parl, attr]
        if not getattr(self, "animate_mode", False):
            return _still(self, plate, head, chunks)
        head = _begin(self, plate, head, "s02.plate")
        self.at("s02.doc")
        doc.save_state(); hero.save_state()
        doc.scale(0.94); hero.scale(0.94)
        self.play(pop_in(halo), pop_in(doc, shift=UP * 0.16),
                  pop_in(attr, shift=UP * 0.12),
                  run_time=self.dur("s02.doc", cap=0.8))
        self.at("s02.hero")
        self.play(pop_in(hero, shift=UP * 0.14), pop_in(small, shift=UP * 0.08),
                  pop_in(parl, shift=UP * 0.08),
                  doc.animate.restore(), hero.animate.restore(),
                  run_time=self.dur("s02.hero", cap=1.4), rate_func=ease_out_cubic)
        self.at("s02.out")
        self.play(pop_in(stamp, shift=UP * 0.14),
                  run_time=min(0.55, self.dur("s02.out")))
        store_shot(self, Group(plate, head, *chunks))


class S03Pocket(Scene):
    def build(self):
        plate = delivery_driver_plate()
        # heliumB dec26: gold line sat on the bright dashboard and
        # read weak. Soft indigo glow pool behind both lines (no
        # black slab), brighter gold, clear of the left edge/logo.
        # helium12-E: pool deepened (alpha 150 -> 190, darker
        # indigo) so both lines hold over the bright glass/dash.
        halo = glow((14, 4, 40), width=8.8, alpha=190)
        halo.move_to([-3.75, 1.35, 0])
        q = big("بأي ثمن؟", size=96, color=CREAM)
        q.move_to([-3.75, 2.15, 0])
        # helium11-A: one extra light graduated shadow pool behind
        # «بأي ثمن؟» only, where it crosses the bright car glass --
        # contrast only, opening content/positions untouched.
        # helium12-E: stronger and wider (alpha 170 -> 220,
        # width 7.4 -> 8.4, height 3.6 -> 4.0, darker core) --
        # still a graduated indigo pool, never a black slab or
        # a black copy of the words.
        q_shadow = glow((9, 2, 30), width=8.4, alpha=220)
        q_shadow.set_height(4.0)
        q_shadow.move_to(q.get_center())
        lab = big("خدمات… لو توصيل أغلى؟", size=52, color="#FFD166")
        if lab.width > 5.6:
            lab.scale(5.6 / lab.width)
        lab.move_to([-3.85, 0.45, 0])
        return plate, None, [halo, q_shadow, q, lab]

    def construct(self):
        plate, head, (halo, q_shadow, q, lab) = self.build()
        if not getattr(self, "animate_mode", False):
            return _still(self, plate, head, [halo, q_shadow, q, lab])
        head = _begin(self, plate, head, "s03.plate")
        self.add(halo, q_shadow)
        ensure_logo(self)
        self.at("s03.q")
        self.play(write_rtl(q[0]),
                  plate.animate.scale(1.06).shift(RIGHT * 0.15),
                  run_time=self.dur("s03.q", cap=1.4))
        self.at("s03.lab")
        self.play(pop_in(lab, shift=UP * 0.22), run_time=self.dur("s03.lab", cap=0.8))
        _end(self, plate, head, [halo, q_shadow, q, lab], "s03.out")


class S04Dollar(Scene):
    def build(self):
        # Iraqi dinar bundles at Mustafa's order 2026-12-19: real
        # bricks of 25,000-dinar notes, DVIDS public domain (Army
        # photo/Spc. Cody Miller, Joint Base Balad 2010, SOURCES.md),
        # cropped to the bundles so they fill the frame. The dollar
        # stacks moved to the dollar-price shot S31.
        plate = bg("iraqi_dinar_bundles_crop.jpg", darken=0.72, tint=0.18,
                   scrims=(("left", 0.88, 0.58), ("bottom", 0.65, 0.42)))
        # 1520 deleted 2026-12-19: unspoken in eval11 (spoken rate is
        # 1310, shown once in S31 at its word). Hero = literal opening.
        price = big("فلوسك", size=230, color=GOLD)
        if price.width > 6.4:  # measured fit: never spill off-frame
            price.scale(6.4 / price.width)
        price.move_to([-3.55, 0.55, 0])
        unit = big("على المحك", size=72, color=CREAM)
        unit.next_to(price, DOWN, buff=0.3)
        return plate, None, [price, unit]

    def construct(self):
        plate, head, (price, unit) = self.build()
        if not getattr(self, "animate_mode", False):
            return _still(self, plate, head, [price, unit])
        head = _begin(self, plate, head, "s04.plate")
        self.at("s04.hero")
        price.save_state(); price.scale(0.82)
        self.play(pop_in(price), price.animate.restore(),
                  plate.animate.scale(1.05),
                  run_time=self.dur("s04.hero", cap=1.0), rate_func=ease_out_cubic)
        self.at("s04.unit")
        self.play(pop_in(unit, shift=UP * 0.2), run_time=self.dur("s04.unit", cap=0.8))
        _end(self, plate, head, [price, unit], "s04.out")


# --- S05: Iraq gauge alone (helium7-A) -------------------------------
# Saudi/Jordan counters deleted from the opening so the GTMI peak
# (Saudi over 99.5, Jordan over 91) is not burned before its own
# chapter; script GTMI segment: Iraq about 46.4 of 100, below half.
# One hero gauge centred, 0 right / 100 left (gauge_angle), small
# Iraq name under the counter, headline «أقل من النصف».
GAUGES = {
    "iraq": dict(photo="ch11_14/baghdad_night.jpg", value=46.42, accent="#FFC53D", deep="#C2610A", light="#FFF0B8",
                 center=(0.55, -0.48), radius=2.08, name="العراق",
                 name_size=34, num_size=118, halo_opacity=0.55,
                 display="46.4", prefix="حوالي",
                 name_pos=(0.55, -3.52), num_pos=(0.55, -2.58)),  # helium12-audit-1: name clear of bottom edge
}


def gauge_group(spec, value=None):
    """Settled gauge: halo, static track/ticks, dynamic arc/needle,
    name and value placed clear of the needle sweep."""
    cx, cy = spec["center"]; r = spec["radius"]
    v = spec["value"] if value is None else value
    halo = glow(tuple(int(spec["accent"][i:i + 2], 16) for i in (1, 3, 5)),
                width=r * 2.7, alpha=90)
    halo.set_opacity(spec.get("halo_opacity", 0.4))
    halo.move_to([cx, cy, 0])
    static = gauge_static(spec["center"], r, spec["accent"], spec["deep"], spec["light"])
    # Fix 19b: centre filled with the real city (Baghdad/Riyadh/Amman)
    disc = gauge_face_disc(spec["photo"], r * 1.58, spec["accent"])
    disc.move_to([cx, cy, 0])
    dynamic = gauge_dynamic(spec["center"], r, v, spec["accent"], spec["deep"], spec["light"])
    # Name in the gauge's own accent colour (Mustafa: Jordan's name in
    # its gauge blue), placed at explicit clean spots clear of needles.
    # name=None (Iraq hero, Mustafa 2026-12-19): no label at all -- an
    # invisible placeholder keeps still/animation chunk handling uniform.
    if spec["name"] is None:
        name = Dot(radius=0.01).set_opacity(0)
    else:
        name = big(spec["name"], size=spec["name_size"],
                   color=spec.get("name_color", spec["accent"]))
    # helium10-A: early teaser burns NOTHING exact -- the Iraq
    # needle stops under half and a question mark stands where the
    # score will land in its own chapter (no 46.4, no neighbours).
    number = big("؟", size=108, color=spec["accent"])
    name.move_to([*spec["name_pos"], 0])
    number.move_to([*spec["num_pos"], 0])
    # Stacked pair: name and number stay centre-aligned on name_pos /
    # num_pos in the middle column (Mustafa 2026-12-19), no shared
    # right-edge shift.
    import math
    ends = VGroup()
    for val in (0, 100):
        a = math.radians(gauge_angle(val))
        # Bright, shadowed end labels clear of the outside ticks
        # (evaluator: 0/100 were faint). Radial distance clears the
        # major tick end at 1.235r.
        lab = num(str(val), size=27 if r > 1.5 else 21, color="#EDF2FA")
        dist = r + (0.82 if r > 1.5 else 0.46)
        lab.move_to([cx + dist * math.cos(a), cy + dist * math.sin(a), 0])
        ends.add(VGroup(lab))
    return dict(halo=halo, static=static, disc=disc, dynamic=dynamic, name=name,
                number=number, ends=ends)


class S05Gtmi(Scene):
    """One Iraq GTMI gauge, hero centred over a datacentre plate.
    0 right, 100 left; needle angle and lit sweep exactly
    proportional to 46.42 (gauge_angle)."""
    def build(self):
        plate = bg("ch11_14/datacenter.jpg", darken=0.38, tint=0.4,
                   scrims=(("top", 0.72, 0.4), ("bottom", 0.82, 0.44)))
        gauges = {k: gauge_group(spec) for k, spec in GAUGES.items()}
        head = headline("أقل من النصف", size=66)
        head.head_buff = 0.16  # helium13-C: clear of the larger context line
        # helium7-A: Iraq alone, centred hero; short headline,
        # one small context line (index + year + denominator),
        # 0 right / 100 left, small name under the counter only.
        # helium13-C: teaser legibility -- «الحكومة الرقمية 2025»
        # is the meaning a first glance must catch, so it is set
        # large and bright; the denominator stays supporting.
        # The score itself stays burned nowhere (؟ only).
        context = rtl_row(big("الحكومة الرقمية", size=50, color="#7DD3FC"),
                          bignum("2025", size=54, color="#7DD3FC"),
                          big("— الدرجة من", size=34, color=SKY),
                          bignum("100", size=38, color=SKY), buff=0.26)
        if context.width > 9.2:
            context.scale(9.2 / context.width)
        context.move_to([0.55, 2.42, 0])
        return plate, head, gauges, context

    def construct(self):
        plate, head, gauges, context = self.build()
        chunks = [context]
        for g in gauges.values():
            chunks += [g["halo"], g["static"], g["disc"], g["dynamic"], g["ends"],
                       g["name"], g["number"]]
        if not getattr(self, "animate_mode", False):
            return _still(self, plate, head, chunks)
        head = _begin(self, plate, head, "s05.plate")
        # Each needle sweeps from 0 and completes exactly at the spoken
        # value word; the name lands at the country-name word.
        for key in ("iraq",):
            spec, g = GAUGES[key], gauges[key]
            self.at(f"s05.{key}.name")
            # Iraq's name sits under its counter, so it lands WITH
            # the number at the value word, not floating alone first.
            early = [] if key == "iraq" else [pop_in(g["name"], shift=UP * 0.15)]
            self.play(pop_in(g["halo"]), pop_in(g["static"]), pop_in(g["disc"]),
                      pop_in(g["ends"]), *early,
                      run_time=min(0.6, self.dur(f"s05.{key}.name")))
            tracker = ValueTracker(0.0)
            dyn = always_redraw(lambda t=tracker, s=spec: gauge_dynamic(
                s["center"], s["radius"], t.get_value(),
                s["accent"], s["deep"], s["light"]))
            self.add(dyn)
            self.at(f"s05.{key}.value")
            late = [pop_in(g["name"], shift=UP * 0.1)] if key == "iraq" else []
            self.play(tracker.animate.set_value(spec["value"]),
                      pop_in(g["number"], shift=UP * 0.12), *late,
                      run_time=self.dur(f"s05.{key}.value", cap=1.8),
                      rate_func=ease_out_cubic)
            dyn.clear_updaters()
            self.remove(dyn); self.add(g["dynamic"])
            chunks.append(dyn)
        _end(self, plate, head, chunks, "s05.out")


def _modern_chip(cx=-3.55, cy=0.05, size=4.35):
    """helium13-C: a metallic modern chip with real depth and
    lighting, painted at 1600px (no licensed modern-chip photo in
    assets; the old plate was a 1992 i486 and the flat Manim
    clipart read as a sticker beside the clay tablet). Layered
    substrate thickness, gold LGA pads with specular specks,
    orthogonal traces, MLCC capacitors, a brushed-metal heat
    spreader with chamfered bevel, and an iridescent silicon die
    with glowing circuit traces. Cool teal rim on the left,
    warm amber rim on the right answering the clay tablet."""
    from pathlib import Path as _Path

    import numpy as _np
    from manim import ImageMobject as _ImageMobject
    from PIL import Image as _Image, ImageDraw as _Draw, ImageFilter as _Filter

    out = (_Path(__file__).resolve().parent / "assets" / "real" / "graded"
           / "chip_metallic_helium13c_v1.png")
    out.parent.mkdir(parents=True, exist_ok=True)
    if not out.exists():
        S = 1600
        rng = _np.random.default_rng(13)

        def grad(w, h, stops, diagonal=0.0):
            yy, xx = _np.mgrid[0:h, 0:w]
            t = (yy / max(h - 1, 1) + diagonal * xx / max(w - 1, 1))
            t = _np.clip(t / (1.0 + abs(diagonal)), 0, 1)
            pos = _np.array([s_[0] for s_ in stops], dtype=float)
            cols = _np.array([s_[1] for s_ in stops], dtype=float)
            arr = _np.stack([_np.interp(t, pos, cols[:, i])
                             for i in range(3)], axis=-1)
            return _Image.fromarray(arr.astype("uint8"), "RGB")

        def masked(img_rgb, mask):
            layer = img_rgb.convert("RGBA")
            layer.putalpha(mask)
            return layer

        canvas = _Image.new("RGBA", (S, S), (0, 0, 0, 0))
        # soft cast shadow, offset down-right
        shadow = _Image.new("RGBA", (S, S), (0, 0, 0, 0))
        _Draw.Draw(shadow).rounded_rectangle(
            [150, 150, 1550, 1550], 80, fill=(2, 0, 12, 205))
        canvas.alpha_composite(shadow.filter(_Filter.GaussianBlur(42)))
        # substrate thickness (side wall) behind the top face
        thick = _Image.new("RGBA", (S, S), (0, 0, 0, 0))
        _Draw.Draw(thick).rounded_rectangle(
            [104, 92, 1504, 1492], 72, fill=(3, 22, 24, 255))
        canvas.alpha_composite(thick)
        # top substrate: deep teal gradient + fine noise
        sub_mask = _Image.new("L", (S, S), 0)
        _Draw.Draw(sub_mask).rounded_rectangle([80, 60, 1480, 1460], 72,
                                               fill=255)
        sub = grad(S, S, [(0.0, (18, 84, 82)), (0.45, (10, 52, 56)),
                          (1.0, (5, 30, 38))], diagonal=0.55)
        noise = (rng.normal(0, 5, (S, S, 1))).repeat(3, axis=2)
        sub = _Image.fromarray(_np.clip(
            _np.asarray(sub).astype(float) + noise, 0, 255).astype("uint8"))
        canvas.alpha_composite(masked(sub, sub_mask))
        d = _Draw.Draw(canvas, "RGBA")
        # orthogonal circuit traces from the spreader to the pads
        for i in range(13):
            t = 190 + i * 102
            for x0, y0, x1, y1 in ((t, 330, t, 150), (t, 1190, t, 1370),
                                   (350, t - 20, 165, t - 20),
                                   (1210, t - 20, 1395, t - 20)):
                d.line([x0, y0, x1, y1], fill=(45, 212, 191, 105), width=6)
                d.ellipse([x1 - 9, y1 - 9, x1 + 9, y1 + 9],
                          fill=(240, 200, 90, 200))
        # gold LGA pads, two rings, each with shadow + specular speck
        pads = []
        for inset in (58, 122):
            lo, hi = 80 + inset, 1480 - inset
            n = 13 if inset == 58 else 11
            for i in range(n):
                t = lo + (hi - lo) * i / (n - 1)
                pads += [(t, 60 + inset), (t, 1460 - inset),
                         (80 + inset, t - 20), (1480 - inset, t - 20)]
        for x, y in pads:
            d.ellipse([x - 15, y - 12, x + 17, y + 18],
                      fill=(40, 26, 4, 190))
            d.ellipse([x - 16, y - 16, x + 16, y + 16],
                      fill=(232, 178, 62, 255), outline=(120, 82, 16, 255),
                      width=3)
            d.ellipse([x - 9, y - 11, x + 3, y - 2],
                      fill=(255, 244, 196, 235))
        # MLCC capacitors flanking the spreader (tan/silver blocks)
        for row_y in (262, 1228):
            for i in range(9):
                x = 430 + i * 88
                d.rounded_rectangle([x, row_y, x + 58, row_y + 34], 8,
                                    fill=(196, 164, 110, 255),
                                    outline=(70, 50, 24, 255), width=3)
                d.rectangle([x, row_y, x + 13, row_y + 34],
                            fill=(226, 232, 238, 255))
                d.rectangle([x + 45, row_y, x + 58, row_y + 34],
                            fill=(150, 158, 168, 255))
                d.line([x + 4, row_y + 5, x + 54, row_y + 5],
                       fill=(255, 250, 230, 190), width=4)
        # brushed-metal heat spreader, chamfered, bevelled
        def chamfer(x0, y0, x1, y1, c):
            return [(x0 + c, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1 - c),
                    (x1 - c, y1), (x0 + c, y1), (x0, y1 - c), (x0, y0 + c)]
        for inset, stops in (
                (0, [(0.0, (214, 226, 236)), (0.5, (122, 140, 158)),
                     (1.0, (58, 72, 92))]),
                (20, [(0.0, (70, 86, 108)), (0.5, (44, 58, 80)),
                      (1.0, (24, 34, 54))]),
                (44, [(0.0, (176, 192, 208)), (0.42, (108, 126, 148)),
                      (0.72, (76, 92, 116)), (1.0, (46, 60, 84))])):
            pts = chamfer(350 + inset, 330 + inset, 1210 - inset,
                          1190 - inset, 96 - inset // 2)
            m = _Image.new("L", (S, S), 0)
            _Draw.Draw(m).polygon(pts, fill=255)
            metal = grad(S, S, stops, diagonal=0.9)
            brushed = (rng.normal(0, 3.2, (S, 1, 1))).repeat(S, axis=1)
            brushed = brushed.repeat(3, axis=2)
            metal = _Image.fromarray(_np.clip(
                _np.asarray(metal).astype(float) + brushed,
                0, 255).astype("uint8"))
            canvas.alpha_composite(masked(metal, m))
        d = _Draw.Draw(canvas, "RGBA")
        # iridescent silicon die, recessed in the spreader
        die_mask = _Image.new("L", (S, S), 0)
        _Draw.Draw(die_mask).rounded_rectangle([545, 525, 1015, 995], 38,
                                               fill=255)
        die = grad(S, S, [(0.0, (88, 60, 190)), (0.38, (30, 90, 200)),
                          (0.68, (16, 160, 178)), (1.0, (24, 70, 130))],
                   diagonal=1.15)
        canvas.alpha_composite(masked(die, die_mask))
        d = _Draw.Draw(canvas, "RGBA")
        d.rounded_rectangle([545, 525, 1015, 995], 38,
                            outline=(10, 16, 40, 230), width=10)
        d.rounded_rectangle([558, 538, 1002, 982], 32,
                            outline=(190, 230, 255, 120), width=4)
        # glowing circuit traces + nodes on the die
        for i in range(6):
            t = 610 + i * 68
            d.line([575, t, 985, t], fill=(140, 240, 255, 66), width=4)
            d.line([t + 10, 555, t + 10, 965], fill=(140, 240, 255, 52),
                   width=4)
        for x0, y0, x1, y1 in ((620, 900, 620, 700), (620, 700, 800, 700),
                               (940, 620, 800, 620), (800, 620, 800, 760),
                               (660, 580, 660, 760), (660, 760, 760, 760),
                               (920, 940, 920, 800), (920, 800, 830, 800)):
            d.line([x0, y0, x1, y1], fill=(255, 214, 110, 225), width=9)
            d.ellipse([x0 - 13, y0 - 13, x0 + 13, y0 + 13],
                      fill=(255, 230, 150, 255))
        core = _Image.new("RGBA", (S, S), (0, 0, 0, 0))
        _Draw.Draw(core).rounded_rectangle([705, 675, 855, 845], 26,
                                           fill=(120, 240, 255, 120))
        canvas.alpha_composite(core.filter(_Filter.GaussianBlur(26)))
        d = _Draw.Draw(canvas, "RGBA")
        d.rounded_rectangle([715, 685, 845, 835], 22,
                            fill=(16, 42, 92, 235),
                            outline=(150, 240, 255, 235), width=6)
        d.rounded_rectangle([745, 715, 815, 805], 14,
                            fill=(45, 212, 191, 235))
        # specular sweep across the whole chip, clipped to substrate
        sheen = _Image.new("RGBA", (S, S), (0, 0, 0, 0))
        _Draw.Draw(sheen).polygon(
            [(180, 60), (760, 60), (360, 1460), (80, 1460)],
            fill=(255, 255, 255, 42))
        _Draw.Draw(sheen).polygon(
            [(820, 60), (980, 60), (580, 1460), (440, 1460)],
            fill=(255, 255, 255, 30))
        sheen = sheen.filter(_Filter.GaussianBlur(30))
        sheen.putalpha(_Image.composite(
            sheen.split()[3], _Image.new("L", (S, S), 0), sub_mask))
        canvas.alpha_composite(sheen)
        d = _Draw.Draw(canvas, "RGBA")
        # rim light: cool left/top, warm right/bottom (clay side)
        d.line([110, 66, 1450, 66], fill=(150, 240, 255, 190), width=7)
        d.line([86, 110, 86, 1410], fill=(90, 220, 210, 170), width=7)
        d.line([1474, 110, 1474, 1410], fill=(255, 186, 92, 175), width=7)
        d.line([110, 1454, 1450, 1454], fill=(255, 170, 80, 130), width=7)
        # gold corner marker (pin-1), top-left of the substrate
        d.polygon([(120, 100), (196, 100), (120, 176)],
                  fill=(240, 200, 90, 255))
        out.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(out)
    mob = _ImageMobject(str(out))
    # canvas padding: the substrate spans 1400/1600 of the width
    mob.set_width(size / 0.875)
    mob.move_to([cx, cy, 0])
    return mob


class S06Title(Scene):
    def build(self):
        # helium4: clay tablet right (real photo), modern chip left
        # over a darkened left field -- the 1992 i486 plate is gone.
        plate = bg("cuneiform.jpg", darken=0.62, tint=0.16,
                   scrims=(("left", 0.94, 0.58), ("top", 0.82, 0.40),
                           ("bottom", 0.85, 0.42)))
        clay = big("لوح طين", size=60, color=CREAM)
        clay.move_to([3.9, -3.0, 0])
        chip_glow = glow((45, 212, 191), width=7.4, alpha=95)
        chip_glow.move_to([-3.55, -0.18, 0])
        chip = _modern_chip(cy=-0.18, size=4.05)
        now = big("رقاقة اليوم", size=60, color=CREAM)
        now.move_to([-3.55, -3.0, 0])
        # script: «وينحچى عن هوية منقولة للوزارة: ... بلا مصدر
        # رسمي منشور لنسبتها» -- the quote is tagged as such.
        tag_text = big("عبارة منقولة بلا مصدر رسمي منشور", size=36, color="#FFD166")
        tag_box = RoundedRectangle(
            corner_radius=0.30, width=tag_text.width + 0.75, height=0.78,
            fill_color="#140A33", fill_opacity=0.92,
            stroke_color=CORAL, stroke_width=3)
        tag = VGroup(tag_box, tag_text)
        tag.move_to([0.55, 2.34, 0])
        head = headline("«حيث بدأت الكتابة، تبدأ الدولة الرقمية»", size=54)
        head.head_buff = 0.36  # helium12-audit-1: descenders clear of the tag pill
        return plate, head, [chip_glow, chip, clay, now, tag]

    def construct(self):
        plate, head, (chip_glow, chip, clay, now, tag) = self.build()
        chunks = [chip_glow, chip, clay, now, tag]
        if not getattr(self, "animate_mode", False):
            return _still(self, plate, head, chunks)
        head = _begin(self, plate, head, "s06.plate")
        self.at("s06.clay")
        self.play(pop_in(clay, shift=UP * 0.2), plate.animate.scale(1.05),
                  run_time=self.dur("s06.clay", cap=1.2))
        self.at("s06.now")
        self.play(pop_in(chip_glow), pop_in(chip, shift=UP * 0.18),
                  pop_in(now, shift=UP * 0.2),
                  run_time=self.dur("s06.now", cap=0.9))
        self.at("s06.tag")
        self.play(pop_in(tag, shift=UP * 0.12),
                  run_time=min(0.6, self.dur("s06.tag")))
        _end(self, plate, head, chunks, "s06.out")


class S07NameShrink(Scene):
    def build(self):
        plate = bg("ziggurat_first.jpg", darken=0.72, tint=0.3,
                   scrims=(("top", 0.72, 0.45), ("bottom", 0.82, 0.45)))
        keep = big("وزارة الاقتصاد الرقمي والحوكمة", size=64, color=CREAM)
        if keep.width > 12.4:
            keep.scale(12.4 / keep.width)
        keep.move_to([0, 2.15, 0])
        drop1 = big("والعلوم", size=60, color=CORAL)
        drop1.move_to([4.3, 0.55, 0]).rotate(-0.15)  # helium2: gentler tilt, readable
        # Original placement on the FIRST ziggurat photo (restored
        # 2026-12-26 at Mustafa's order, photo byte-identical):
        # both words lie along its two side ramps.
        drop2 = big("والتكنولوجيا", size=60, color="#E8B4B8")
        drop2.move_to([-4.2, -0.35, 0]).rotate(0.13)  # helium2: gentler tilt, readable
        q = big("ليش اختفى الباقي؟", size=64, color=GOLD)
        q.move_to([0, -2.6, 0])
        return plate, None, [keep, drop1, drop2, q]

    def construct(self):
        plate, head, (keep, drop1, drop2, q) = self.build()
        if not getattr(self, "animate_mode", False):
            return _still(self, plate, head, [keep, drop1, drop2, q])
        head = _begin(self, plate, head, "s07.plate")
        self.at("s07.keep")
        self.play(write_rtl(keep[0]),
                  run_time=self.dur("s07.keep", cap=1.2))
        # Each dropped word falls as it is spoken, landing tilted/faded
        # exactly at its settled still position.
        for mob, cue in ((drop1, "s07.drop1"), (drop2, "s07.drop2")):
            mob.save_state()
            mob.shift(UP * 2.6).rotate(0.35)  # full opacity fall, no dimming
            self.at(cue)
            self.play(mob.animate.restore(),
                      run_time=self.dur(cue, cap=1.1), rate_func=ease_out_cubic)
        self.at("s07.q")
        self.play(pop_in(q, shift=UP * 0.2), plate.animate.scale(1.05),
                  run_time=self.dur("s07.q", cap=1.0))
        _end(self, plate, head, [keep, drop1, drop2, q], "s07.out")


class S08PaperMaze(Scene):
    """Fix 19b: Baghdad arch street; the citizen's glowing route winds
    along the road through the arches to a lit doorway. No primitive
    wave, no paper stacks. Cues unchanged."""
    def build(self):
        from manim import VMobject
        # Mustafa 2026-12-26: archive-drawer maze (CC0, Raysonho);
        # the glowing route runs right-to-left along the carpet to
        # the far cabinets and the end glow sits EXACTLY on the
        # path's final point (same coordinates, no gap/offset).
        plate = bg("ch08_10/archive_shelves.jpg", darken=0.52, tint=0.38,
                   scrims=(("bottom", 0.78, 0.42), ("top", 0.82, 0.46),
                           ("right", 0.6, 0.42)))
        # helium8-A: a real maze route, not a straight laser line --
        # the citizen's path turns back on itself between the archive
        # rows (right-to-left), with two dead-end spurs that stop at
        # coral dots. Corners, not a smooth diagonal.
        pts = [[5.95, -3.30, 0], [3.35, -3.02, 0], [3.35, -2.05, 0],
               [0.85, -1.82, 0], [0.85, -2.78, 0], [-1.55, -2.55, 0],
               [-1.55, -1.62, 0], [-4.05, -1.40, 0]]
        path_glow = VMobject(color=GOLD, stroke_width=24, stroke_opacity=0.30)
        path_glow.set_points_as_corners(pts)
        path = VMobject(color=GOLD, stroke_width=8)
        path.set_points_as_corners(pts)
        spurs = VGroup()
        for spur_pts in ([[3.35, -2.05, 0], [4.85, -1.88, 0]],
                         [[-1.55, -2.55, 0], [-3.05, -2.38, 0]]):
            spur = VMobject(color=CORAL, stroke_width=6,
                            stroke_opacity=0.85)
            spur.set_points_as_corners(spur_pts)
            spurs.add(spur, Dot(spur_pts[-1], radius=0.13, color=CORAL))
        path = VGroup(path, spurs)
        checks = VGroup(*[Dot(p, radius=0.12, color=CREAM)
                          for p in pts[1:-1]])
        door = glow((255, 205, 110), width=4.2, alpha=170)
        door.move_to(pts[-1])  # glow centre == path end, exactly
        citizen = big("المواطن", size=88, color=CREAM)
        citizen.move_to([3.85, 2.6, 0])
        maze = big("متاهة معاملات", size=60, color=GOLD)
        if maze.width > 5.4:
            maze.scale(5.4 / maze.width)
        maze.next_to(citizen, DOWN, buff=0.26)
        maze.set_x(3.85)
        return plate, None, [door, path_glow, path, checks, citizen, maze]

    def construct(self):
        plate, head, (door, path_glow, path, checks, citizen, maze) = self.build()
        chunks = [door, path_glow, path, checks, citizen, maze]
        if not getattr(self, "animate_mode", False):
            return _still(self, plate, head, chunks)
        head = _begin(self, plate, head, "s08.plate")
        self.at("s08.citizen")
        self.play(write_rtl(citizen[0]),
                  pop_in(maze, shift=UP * 0.2),
                  plate.animate.scale(1.05).shift(LEFT * 0.15),
                  run_time=self.dur("s08.citizen", cap=1.0))
        self.at("s08.path")
        self.play(Create(path_glow), Create(path[0]),
                  FadeIn(path[1]),
                  run_time=self.dur("s08.path", cap=2.6), rate_func=ease_out_cubic)
        self.at("s08.door")
        self.play(pop_in(checks), pop_in(door),
                  run_time=self.dur("s08.door", cap=0.9))
        _end(self, plate, head, chunks, "s08.out")
