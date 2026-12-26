"""Chapter 8 (S54-S65) — radical rebuild after visual evaluator 75.6.

Rules (2026-12-19): no section chip, no sources footer, few words,
one hero colour per shot, relevant real photo per shot (no repeated
mouse / neon restaurant / circuit board / diagonal-wire city), big
duotone icons (never tiny circled glyphs), equal-size labels (fixed
font size, never scaled per label), connector lines drawn
centre-to-centre under the icons they join, documents built with
measured padding so text never touches ruled lines, seal or edge.
Settled stills; animate_mode adds real in-shot motion, direct
crossfade transitions. Word sync: build/cues-ch08_10.md. Licences:
assets/real/SOURCES-ch08_10.md.
"""
import math
from functools import partial

from manim import (BOLD, DOWN, LEFT, RIGHT, UP, Arc, Arrow, Circle,
                   DashedVMobject,
                   DecimalNumber, Dot, FadeIn, FadeOut, Group, Line,
                   MarkupText, MoveAlongPath, Rectangle, RoundedRectangle, Scene,
                   Text, VGroup)
from manim.animation.numbers import ChangeDecimalToValue

from arabic_text import ar, write_rtl, pop_in, shift_glyph_subpath
from common import (CORAL, GOLD, SKY, TEAL, VIOLET, crossfade_plate,
                    ensure_logo, header, headline, icon, num, rtl_row,
                    store_shot)
from realmedia import bg, card, glow, split
from theme import C

CREAM = "#FFF3D6"
SHADOW = "#0A0018"
INK = "#3A2A12"
A = "ch08_10/"


def _transition(scene, plate, run_time=0.55):
    """Direct dissolve with ZERO dimming (Mustafa 2026-12-26): the
    outgoing shot's words leave at full brightness in a single frame
    (never faded/blackened), only the two background plates crossfade
    (never through black), and the logo stays frontmost throughout.
    Replaces common.crossfade_plate here, which faded the outgoing
    words out (visible dimming)."""
    ensure_logo(scene)
    prev = getattr(scene, "_prev_shot_group", None)
    if prev is None:
        scene.add(plate)
    else:
        parts = list(prev.submobjects)
        # sweep EVERYTHING except the logo and the outgoing plate:
        # motion extras (arcs, travellers) are added outside the shot
        # group and otherwise leak into the next shot
        keep = {id(parts[0]), id(getattr(scene, "_logo_mob", None))}
        for mob in list(scene.mobjects):
            if id(mob) not in keep:
                scene.remove(mob)
        scene.play(FadeIn(plate), run_time=run_time)
        scene.remove(parts[0])
        scene._prev_shot_group = None
    ensure_logo(scene)


def _reveal_text(scene, mob, run_time=0.9):
    """Headline reveal, RTL, full brightness from the first frame:
    a (text + trailing ؟) pair writes the text right-to-left first,
    then the ؟ pops in at the left end."""
    if isinstance(mob, VGroup) and len(mob.submobjects) == 2:
        a, b = mob.submobjects
        if abs(a.get_x() - b.get_x()) > 0.3:
            right, left = (a, b) if a.get_x() > b.get_x() else (b, a)
            scene.play(write_rtl(right), run_time=run_time)
            scene.play(pop_in(left), run_time=0.3)
            return
    if isinstance(mob, VGroup):
        scene.play(pop_in(mob, shift=UP * 0.18), run_time=0.6)
        return
    scene.play(write_rtl(mob), run_time=run_time)


def _prime_counters(chunks):
    """Zero every counter BEFORE it appears, so the count starts at 0
    with no final->0 adjustment jump (Mustafa 2026-12-26)."""
    for chunk in chunks:
        for m in chunk.get_family():
            if isinstance(m, DecimalNumber) and hasattr(m, "_final_value"):
                m.set_value(0)


def cine(scene, plate, head, chunks, motion=None):
    scene.camera.background_color = C.BG
    logo = header()
    if head is None:
        head = Dot(radius=0.01).set_opacity(0)
    if head.width > 10.6:
        head.scale(10.6 / head.width)
    head.to_edge(UP, buff=0.42)
    head.set_x(0.55)
    if not getattr(scene, "animate_mode", False):
        scene.add(plate, *chunks, head, logo)
        return
    _prime_counters(chunks)
    _transition(scene, plate, run_time=0.55)
    if head.width > 0.1:
        _reveal_text(scene, head, run_time=0.9)
    for chunk in chunks:
        scene.play(pop_in(chunk, shift=UP * 0.22), run_time=0.55)
        # a counter counts as soon as it lands (0 -> value, RTL growth),
        # never sitting at 0 while later chunks appear
        for m in chunk.get_family():
            if isinstance(m, DecimalNumber) and hasattr(m, "_final_value") \
                    and m.get_value() != m._final_value:
                scene.play(ChangeDecimalToValue(m, m._final_value),
                           run_time=1.15)
    if motion is not None:
        motion(scene)
    scene.play(plate.animate.scale(1.05), run_time=1.4)
    store_shot(scene, Group(plate, head, *chunks))


def qmark(size=120, color=GOLD):
    """Arabic ؟ alone in Noto Naskh Arabic (mirrored, verified by
    render 2026-12-26): the isolated Kufi glyph is the Latin shape."""
    # helium12-final: zero blackness -- no dark shadow copy behind
    # any text (Mustafa 2026-12-26), one layer full brightness.
    return VGroup(MarkupText("؟", font="Noto Naskh Arabic",
                             weight=BOLD, font_size=size,
                             color=color))


def _ar_q(text, size, color):
    if text.endswith("؟") and len(text) > 1:
        main = ar(text[:-1], size=size, color=color)
        q = ar("؟", size=size, color=color)
        return VGroup(q, main).arrange(RIGHT, buff=0.1, aligned_edge=DOWN)
    return ar(text, size=size, color=color)


def big(text, size=64, color=CREAM):
    if text == "؟":
        return qmark(size=size, color=color)
    return VGroup(_ar_q(text, size, color))


def head_q(text, size=68):
    """Headline whose trailing ؟ is the mirrored Arabic mark."""
    if not text.endswith("؟"):
        return headline(text, size=size)
    main = headline(text[:-1], size=size)
    q = ar("؟", size=size, color="#FFFFFF")
    return VGroup(q, main).arrange(RIGHT, buff=0.12, aligned_edge=DOWN)


def bignum(text, size=160, color=GOLD):
    return VGroup(num(text, size=size, color=color))


class _SpaceCounter(DecimalNumber):
    """Counter with a VISIBLE thousands comma (helium5-B:
    11,000 / 4,000, never 11 000). Right-edge anchored so the
    count grows leftwards (RTL) from a fixed right edge."""
    pass


def counter(value, size=150, color=GOLD):
    mob = _SpaceCounter(value, num_decimal_places=0, group_with_commas=True,
                        mob_class=partial(Text, font="Noto Kufi Arabic",
                                          weight=BOLD),
                        color=color)
    mob.set_height(size / 95)
    mob.edge_to_fix = RIGHT
    mob._final_value = value
    mob.set_value(value)  # grouping comma visible from the first frame
    return mob


def count_motion(mob, value, run_time=1.2):
    # cine already zeroed the counter before it appeared: the count
    # runs 0 -> value with no final->0 adjustment jump.
    def go(scene):
        if mob.get_value() != value:  # cine usually counted already
            scene.play(ChangeDecimalToValue(mob, value), run_time=run_time)
    return go


def plate(name, darken=0.5, tint=0.45):
    return bg(A + name, darken=darken, tint=tint,
              scrims=(("top", 0.92, 0.42), ("bottom", 0.92, 0.52)))


def fit(mob, max_w):
    if mob.width > max_w:
        mob.scale(max_w / mob.width)
    return mob


# --- helium14-F2 shared layout kit (STANDARDS 2; same kit as
# shots05_budget, which shots06/07 import) ----------------------
SAFE_X, SAFE_Y = 6.35, 3.55


def clamp_safe(mob, safe_x=SAFE_X, safe_y=SAFE_Y):
    """Shift mob (never scale) until its bbox is inside the
    title-safe area; replaces guessed edge anchors."""
    dx = dy = 0.0
    if mob.get_right()[0] > safe_x:
        dx = safe_x - mob.get_right()[0]
    elif mob.get_left()[0] < -safe_x:
        dx = -safe_x - mob.get_left()[0]
    if mob.get_top()[1] > safe_y:
        dy = safe_y - mob.get_top()[1]
    elif mob.get_bottom()[1] < -safe_y:
        dy = -safe_y - mob.get_bottom()[1]
    if dx or dy:
        mob.shift([dx, dy, 0])
    return mob


def pill(text, color, pad_x=0.62, pad_y=0.38, fill="#12002B",
         opacity=0.92, stroke_width=3.5, radius=0.24):
    """Dark plaque measured FROM its text (padding by
    construction); position the returned group."""
    bg = RoundedRectangle(
        corner_radius=radius, width=text.width + pad_x,
        height=text.height + pad_y, fill_color=fill,
        fill_opacity=opacity, stroke_color=color,
        stroke_width=stroke_width)
    bg.move_to(text.get_center())
    return Group(bg, text)


def node(label, color, pos, icon_name, size=42, icon_h=1.05, label_dy=-0.95):
    """Big icon exactly at pos, equal-size label under it; connector
    lines therefore end on the icon centre, never near it."""
    ic = icon(icon_name, color, icon_h).move_to(pos)
    lab = big(label, size=size, color=CREAM)
    lab.move_to([pos[0], pos[1] + label_dy, 0])
    return VGroup(ic, lab)


def link(a, b, color=GOLD, opacity=0.55, width=5):
    return Line(a, b, color=color, stroke_width=width, stroke_opacity=opacity)


def pulse(*nodes):
    def go(scene):
        for n in nodes:
            scene.play(n[0].animate.scale(1.3), run_time=0.28)
            scene.play(n[0].animate.scale(1 / 1.3), run_time=0.28)
    return go


def trim_link(a, b, ra=0.0, rb=0.0, color=GOLD, opacity=0.65, width=5):
    """Connector that stops at both edges; never pierces an icon."""
    import numpy as np
    a, b = np.array(a, dtype=float), np.array(b, dtype=float)
    u = (b - a) / np.linalg.norm(b - a)
    return Line(a + u * ra, b - u * rb, color=color,
                stroke_width=width, stroke_opacity=opacity)


def disc_node(label, color, pos, icon_name, size=40, r=0.92,
              icon_h=1.05, icon_color=None):
    """Supporting icon on a dark glass disc, label clear below it.
    One fixed icon colour per shot (gold unless told otherwise)."""
    disc = Circle(radius=r, fill_color="#12002B", fill_opacity=0.78,
                  stroke_color=color, stroke_width=5).move_to(pos)
    ic = icon(icon_name, icon_color or GOLD, icon_h).move_to(pos)
    lab = big(label, size=size, color=CREAM)
    lab.move_to([pos[0], pos[1] - r - 0.45, 0])
    return Group(Group(disc, ic), lab)


def disc_node2(line1, line2, color, pos, icon_name, size=42, r=0.95,
               icon_h=1.1):
    """Disc with a two-line centred label: narrow labels that can
    never run into their neighbours (evaluator fix2, S57/S78)."""
    disc = Circle(radius=r, fill_color="#12002B", fill_opacity=0.78,
                  stroke_color=color, stroke_width=5).move_to(pos)
    ic = icon(icon_name, color, icon_h).move_to(pos)
    lab = VGroup(big(line1, size=size, color=CREAM),
                 big(line2, size=size, color=CREAM))
    lab.arrange(DOWN, buff=0.14)
    lab.move_to([pos[0], pos[1] - r - 0.72, 0])
    return Group(Group(disc, ic), lab)


def row_item(label, icon_name, size=44, icon_h=0.78, color=CREAM):
    return rtl_row(icon(icon_name, GOLD, icon_h),
                   big(label, size=size, color=color), buff=0.34)


def doc_obj(width=6.4, height=4.4):
    """Document with measured padding. Contract: hero text in the
    upper zone (centre y=+0.45, width <= width-1.1, bottom above
    -height/2+1.35); ruled lines only in the lower-right strip; seal
    bottom-left, 0.55 clear of both edges. Text can never collide
    with lines, seal or edge. Returns (group, content_centre_y)."""
    paper = RoundedRectangle(width=width, height=height, corner_radius=0.14,
                             fill_color="#F3EAD6", fill_opacity=1,
                             stroke_color="#B09868", stroke_width=4)
    inner = Rectangle(width=width - 0.36, height=height - 0.36,
                      stroke_color="#B09868", stroke_width=2, fill_opacity=0)
    rule = Line([-width / 2 + 0.55, height / 2 - 0.62, 0],
                [width / 2 - 0.55, height / 2 - 0.62, 0],
                color="#922A2A", stroke_width=5)
    lines = VGroup(*[
        Line([-width / 2 + 1.55, -height / 2 + dy, 0],
             [width / 2 - 0.55 - (0.7 if i == 2 else 0), -height / 2 + dy, 0],
             color="#786C58", stroke_width=4, stroke_opacity=0.65)
        for i, dy in enumerate((1.05, 0.72, 0.39))])
    seal = VGroup(
        Circle(radius=0.34, stroke_color="#B22C2C", stroke_width=7,
               fill_opacity=0).move_to([-width / 2 + 0.85, -height / 2 + 0.72, 0]),
        Circle(radius=0.24, stroke_color="#B22C2C", stroke_width=3,
               fill_opacity=0).move_to([-width / 2 + 0.85, -height / 2 + 0.72, 0]))
    shadow = RoundedRectangle(width=width, height=height, corner_radius=0.14,
                              fill_color="#000000", fill_opacity=0.45,
                              stroke_width=0).shift([0.12, -0.14, 0])
    return VGroup(shadow, paper, inner, rule, lines, seal), 0.45


def decree_chip(size=46, num_size=80):
    return rtl_row(big("قرار", size=size, color=CREAM),
                   bignum("590", size=num_size, color=GOLD), buff=0.26)


class S54NotFromZero(Scene):
    """helium2 dec26: no 8+5=13 equation and no company as a
    new formation. Script: five bodies transferred by a
    reported letter, seven reported FIELDS (مجالات عمل مو
    أسماء رسمية للدوائر), and an existing company whose fate
    is an open question. Three separate groups, no total
    asserted; decree 590 named as the minister's statement
    basis, not as a published certainty."""
    def construct(self):
        # helium10-B: aerial plate dimmed hard (it was bright
        # speckle competing with the numbers) and each group
        # sits in its own bubble so the three read as three
        # separate things, never one equation.
        p = plate("baghdad_nasa.jpg", darken=0.58, tint=0.38)
        halo = glow((240, 180, 41), width=9.5, alpha=110).move_to([0, -0.7, 0])

        def group(x, hero, lines, color):
            chunks = [hero] + [big(text, size=42, color=CREAM)
                               for text in lines]
            mob = VGroup(*chunks)
            mob.arrange(DOWN, buff=0.22)
            fit(mob, 3.35)  # F2: label clear of its bubble walls
            mob.shift([x - mob.get_center()[0], 0.72 - mob.get_top()[1], 0])
            return mob

        five = group(4.35, bignum("5", size=200, color=SKY),
                     ["جهات منقولة"], SKY)
        seven = group(0.2, bignum("7", size=200, color=TEAL),
                      ["مجالات منقولة", "مو أسماء رسمية"], TEAL)
        company = group(-3.95, big("؟", size=170, color=CORAL),
                        ["شركة قائمة", "مصيرها؟"], CORAL)
        # helium14-B: decree 590 is its OWN gold card in the
        # top-left header zone, far from the «5 جهات منقولة»
        # bubble (right) and from the sky letter pill under it
        # (bottom), so 590 can never read as the ضم letter
        # itself. Two sources, two regions, two colours.
        decree_t = VGroup(decree_chip(size=38, num_size=60),
                          big("حسب بيان الوزير", size=32, color=CREAM))
        decree_t.arrange(DOWN, buff=0.08)
        decree_bg = RoundedRectangle(
            corner_radius=0.18, width=decree_t.width + 0.54,
            height=decree_t.height + 0.38, fill_color="#241A05",
            fill_opacity=0.94, stroke_color=GOLD, stroke_width=4)
        decree_bg.move_to([-4.70, 1.82, 0])  # F2: clear of the headline
        decree_t.move_to(decree_bg.get_center())
        decree = Group(decree_bg, decree_t)
        # helium9-C: letter tag clear of «جهات منقولة» above
        # and of the 7 group to its left -- own pill, lower
        # and further right, with real air on every side.
        # helium13-E: pill enlarged (34 -> 48, wider seat under
        # the 5/7 bubbles, clear of their bottoms and the edge)
        # helium14-B: letter pill in SKY, the 5 bubble's own
        # colour, seated under that bubble -- the letter
        # belongs to the five, the gold decree card does not.
        letter_t = big("بكتاب منقول عن الأمانة العامة", size=48,
                       color=SKY)
        fit(letter_t, 4.90)
        letter_bg = RoundedRectangle(
            corner_radius=0.34, width=letter_t.width + 0.72,
            height=letter_t.height + 0.42, fill_color="#12002B",
            fill_opacity=0.88, stroke_color=SKY, stroke_width=3.5)
        letter_bg.move_to([3.70, -3.32, 0])
        letter_t.move_to(letter_bg.get_center())
        letter = Group(letter_bg, letter_t)
        bubbles = Group(*[
            RoundedRectangle(corner_radius=0.42, width=3.95,
                             height=3.80, fill_color="#12002B",
                             fill_opacity=0.72, stroke_color=col,
                             stroke_width=3.5, stroke_opacity=0.80
                             ).move_to([x, -0.90, 0])
            for x, col in ((4.35, SKY), (0.2, TEAL), (-3.95, CORAL))])
        cine(self, p, headline("مو من الصفر", size=68),
             [halo, bubbles, five, seven, company, decree, letter])


class S55SevenDirectorates(Scene):
    """helium5-B: seven WORK FIELDS in the script's three spoken
    groups (line 49: فلوس وخدمات 3 / تقنية 2 / حماية 2), each
    field its own chip -- no merged pairs, no «عنصر واحد», no
    dot numbering, one accent. مجالات عمل, مو أسماء رسمية."""
    def construct(self):
        p = plate("servers_noir.jpg", darken=0.40, tint=0.58)
        hero = Group(glow((240, 180, 41), width=5.2, alpha=135)
                     .move_to([5.05, 0.95, 0]),
                     bignum("7", size=225, color=GOLD).move_to([5.05, 0.95, 0]))
        # F2: no «مجالات عمل» under the 7 -- headline + hero said
        # سبعة/7 مجالات twice, and the label touched «حماية»
        groups = [("فلوس وخدمات",
                   ["اقتصاد رقمي", "مدفوعات إلكترونية", "حوكمة وتبسيط إجراءات"]),
                  ("تقنية", ["ذكاء اصطناعي", "ابتكار"]),
                  ("حماية", ["أمن سيبراني", "معلومات وبيانات"])]
        rows = []
        for i, (gname, fields) in enumerate(groups):
            y = 1.72 - i * 1.52
            glab = big(gname, size=44, color=GOLD)  # F2: group labels a size step up
            glab.shift([2.85 - glab.get_right()[0], (y + 0.44) - glab.get_center()[1], 0])
            chips = []
            for f in fields:
                t = big(f, size=46, color=CREAM)
                # helium12-audit-2: hamzas of إلكترونية (glyph 8)
                # and إجراءات (glyph 6) nested against the alif
                if f == "مدفوعات إلكترونية":
                    shift_glyph_subpath(t, 8, 1, 0, 0.09)
                elif f == "حوكمة وتبسيط إجراءات":
                    shift_glyph_subpath(t, 6, 1, 0, 0.09)
                t.set_height(0.52)  # F2: chip text a size step up
                # helium14-B: «حوكمة وتبسيط إجراءات» pad trimmed
                # (1.10 -> 0.72, still wider than the rest) so
                # the row cap below buys real left-edge margin
                # without shrinking its text below the others.
                pad = 0.72 if f.startswith("حوكمة") else 0.52
                chip = RoundedRectangle(
                    corner_radius=0.14, width=t.width + pad,
                    height=t.height + 0.34, fill_color="#12002B",
                    fill_opacity=0.88, stroke_color=GOLD, stroke_width=3)
                t.move_to(chip.get_center())
                chips.append(VGroup(chip, t))
            row = VGroup(*chips).arrange(LEFT, buff=0.22)
            # helium14-B: first (longest) row capped narrower
            # and seated 0.20 further right -- its left edge
            # moves from -6.45 to -5.80, a full 1.3 units of
            # margin from the frame edge, text size held by
            # the pad trim above.
            cap = 9.55 if i == 0 else 9.3  # F2: chip text held larger
            right_edge = 3.30 if i == 0 else 2.85
            if row.width > cap:
                row.scale(cap / row.width)
            row.shift([right_edge - row.get_right()[0], (y - 0.30) - row.get_center()[1], 0])
            rows.append(Group(glab, row))
        note = big("مو أسماء رسمية للدوائر", size=50, color=GOLD)
        fit(note, 8.5).move_to([-1.55, -2.95, 0])
        cine(self, p, headline("مجالات العمل", size=68),
             [hero, *rows, note], motion=pulse(*rows))


class S56TheCompany(Scene):
    """helium5-B: the company is the visual hero -- its building
    card large on the right with the name plate on it; the
    transfer questions stand left as three open chips and one
    verdict question. Script line 51: a 15 December official
    publication still calls it تابعة لوزارة الصناعة والمعادن,
    so أكو نقل مقرر أصلاً؟ stays open, nothing asserted."""
    def construct(self):
        # helium13-E: background no longer repeats the hero
        # building -- office binders (CC BY 2.0, documented in
        # SOURCES-ch08_10), dimmed hard behind the questions
        p = plate("binders.jpg", darken=0.16, tint=0.66)
        hero = card(A + "office_night_fix.jpg", width=5.6, ratio=0.62,
                    darken=0.98, tint=0.05)
        hero.move_to([3.85, 1.38, 0])  # F2: name plate clear below it
        name2 = big("للأنظمة الإلكترونية", size=58, color=GOLD)
        # helium12-audit-2: hamza of الإلكترونية (glyph 8) nested
        shift_glyph_subpath(name2, 8, 1, 0, 0.13)
        name = VGroup(big("الشركة العامة", size=58, color=CREAM),
                      name2)
        name.arrange(DOWN, buff=0.12)
        fit(name, 5.3).move_to([3.85, -1.18, 0])
        name_bg = RoundedRectangle(
            corner_radius=0.16, width=name.width + 0.62,
            height=name.height + 0.44, fill_color="#12002B",
            fill_opacity=0.90, stroke_color=GOLD, stroke_width=3
        ).move_to(name.get_center())
        # helium13-E: status split into two balanced bigger
        # lines (was one small line squeezed to 6.1 wide)
        status = VGroup(
            rtl_row(big("منشور", size=54, color=TEAL),
                    bignum("15", size=62, color=TEAL),
                    big("كانون الأول:", size=54, color=TEAL),
                    buff=0.24),
            big("تابعة للصناعة والمعادن", size=54, color=TEAL),
        ).arrange(DOWN, buff=0.14)
        fit(status, 5.65).move_to([3.78, -2.78, 0])
        clamp_safe(status)
        qhead = big("شنو ينتقل؟", size=64, color=CREAM)
        qhead.move_to([-3.55, 2.45, 0])
        chips = []
        for i, text in enumerate(["بملاكاتها؟", "بأصولها؟", "بمقراتها؟"]):
            t = big(text, size=52, color=CREAM)
            chip = RoundedRectangle(
                corner_radius=0.16, width=4.35, height=1.02,
                fill_color="#12002B", fill_opacity=0.88,
                stroke_color=CORAL, stroke_width=4)
            t.move_to(chip.get_center())
            chips.append(Group(chip, t).move_to([-3.55, 1.25 - i * 1.32, 0]))
        verdict = big("أكو نقل مقرر أصلاً؟", size=56, color=CORAL)
        fit(verdict, 5.9).move_to([-3.55, -2.55, 0])
        arrow = Arrow([0.55, 0.55, 0], [-1.05, 0.55, 0], color=GOLD,
                      stroke_width=8, buff=0,
                      max_tip_length_to_length_ratio=0.30)
        cine(self, p, None,
             [hero, Group(name_bg, name), status, arrow, qhead,
              *chips, verdict], motion=pulse(*chips))

class S57StaffWithoutAssets(Scene):
    """helium9-C: radical break from S56 (dark office card +
    question chips). Bright daylight Baghdad plate and ONE
    unknown-share ring: gold arc «ينتقل» against coral
    «يبقى؟», ؟ at the centre, because the split point is
    exactly what is unpublished (script line 51: تنتقل
    بملاكاتها وأصولها ومقراتها لو بجزء منها؟)."""
    def construct(self):
        # helium10-B: plate dimmed so ring/labels carry.
        p = bg(A + "dawn_baghdad.jpg", darken=0.60, tint=0.30,
               scrims=(("top", 0.85, 0.42), ("bottom", 0.88, 0.50),
                       ("left", 0.55, 0.42), ("right", 0.55, 0.42)))
        # helium14-B: ring calmed to two NEUTRALS (cream /
        # slate), exact dashed halves as before -- the split
        # is unpublished, so the ring asserts nothing and no
        # longer shouts gold/coral over the boats. Colour
        # lives only in the words. Each side's pair sits on
        # its own dimmed panel with a clear divider line
        # between the upper pair (ينتقل/يبقى؟) and the lower
        # pair (الكل/لو جزء منها؟), real air between them.
        centre = [0.55, -0.08, 0]
        halo = glow((237, 230, 214), width=7.2, alpha=85).move_to(centre)
        ring_bg = Circle(radius=1.88, stroke_color="#12002B",
                         stroke_width=46, stroke_opacity=0.55,
                         fill_opacity=0).move_to(centre)
        def half_arc(angle, color):
            arc = Arc(radius=1.88, start_angle=math.pi / 2,
                      angle=angle, color=color, stroke_width=40)
            arc.move_arc_center_to(centre)
            return DashedVMobject(arc, num_dashes=12,
                                  dashed_ratio=0.62)
        right_arc = half_arc(-math.pi, "#EDE6D6")
        left_arc = half_arc(math.pi, "#7E8AA0")
        hub = Group(Circle(radius=1.16, fill_color="#12002B",
                           fill_opacity=0.88, stroke_color="#EDE6D6",
                           stroke_width=5).move_to(centre),
                    big("؟", size=150, color=CREAM).move_to(centre))

        def side_panel(cx, width, top_text, top_color,
                       bot_text, bot_color):
            # F2: panel measured to its two lines (4.30 tall left
            # an empty middle band in both side boxes)
            panel = RoundedRectangle(
                corner_radius=0.22, width=width, height=3.35,
                fill_color="#12002B", fill_opacity=0.74,
                stroke_color="#7E8AA0", stroke_width=2.5,
                stroke_opacity=0.55).move_to([cx, -0.55, 0])
            top = big(top_text, size=76, color=top_color)
            fit(top, width - 0.75).move_to([cx, 0.32, 0])
            divider = Line([cx - width / 2 + 0.38, -0.55, 0],
                           [cx + width / 2 - 0.38, -0.55, 0],
                           color="#EDE6D6", stroke_width=3,
                           stroke_opacity=0.50)
            bot = big(bot_text, size=72, color=bot_color)
            fit(bot, width - 0.75).move_to([cx, -1.42, 0])
            return Group(panel, top, divider, bot)

        moved_panel = side_panel(5.12, 3.45, "ينتقل", GOLD,
                                 "الكل", GOLD)
        rest_panel = side_panel(-4.42, 5.15, "يبقى؟", CORAL,
                                "لو جزء منها؟", CORAL)

        def go(scene):
            scene.play(right_arc.animate.rotate(
                -0.22, about_point=centre), run_time=0.6)
            scene.play(right_arc.animate.rotate(
                0.22, about_point=centre), run_time=0.6)
            scene.play(hub.animate.scale(1.12), run_time=0.4)
            scene.play(hub.animate.scale(1 / 1.12), run_time=0.4)
        cine(self, p, head_q("شگد ينتقل؟", size=68),
             [halo, ring_bg, left_arc, right_arc, hub,
              moved_panel, rest_panel], motion=go)

# helium12-B: S58FiveBodies DELETED (was the five-body name
# list «كتاب منقول: ضم خمس جهات»). It repeated the same five
# bodies already counted in S54 («5 جهات منقولة»), mapped by
# origin in S59 and gathered under one roof in S61, so the
# list shot added a fourth telling with no new fact. Order
# now runs S57 -> S59 with no narrative break: S54 states
# the five, S59 names them by source, S61 closes the roof.
# FOR LATER cues/manifest UPDATE (not done here): drop the
# S58 row/elements from cues-ch08_10.md (its spoken span
# «قرار ضم خمس جهات إلها» -> «والخامسة هيئة البحث العلمي»
# must re-attach to S59's lanes) and remove S58 from the
# helium manifest/sheets; total shot count drops by one.


class S59WhereFrom(Scene):
    """helium6-C, angle = ORIGIN only; helium10-B simplified:
    three HORIZONTAL lanes (source right, body pills riding
    the lane) into one vertical bus and ONE arrow into the
    ministry hub -- no diagonal arrow fan. التحول/الذكاء/
    الأمن from the PM office, البيانات الجغرافية from
    مستشارية الأمن القومي, هيئة البحث from التعليم العالي.
    Count is S54 (S58 list deleted helium12-B), roof is S61.
    Map itself unchanged (protected)."""
    def construct(self):
        p = plate("../ch11_14/baghdad_skyline.jpg", darken=0.55, tint=0.34)
        hub_pos = [-4.95, -0.25, 0]  # F2: الوزارة off the edge
        bus_x = -3.35
        lanes = [
            ("مكتب رئيس الوزراء", 1.85,
             # helium13-auditfix: pills shifted left -- the hamza
             # of «الوزراء» touched the التحول pill's right edge.
             [("التحول", TEAL, 1.38), ("الذكاء", VIOLET, -0.62),  # F2: clear of source label
              ("الأمن", CORAL, -2.42)]),
            ("مستشارية الأمن القومي", 0.15,
             [("بيانات جغرافية", SKY, 0.35)]),
            ("التعليم العالي", -1.55,
             [("هيئة البحث", GOLD, 0.35)]),
        ]
        chunks = []
        for src, y, items in lanes:
            src_lab = big(src, size=34, color=GOLD)
            fit(src_lab, 3.4)
            src_lab.set_height(0.44)  # one measured height, all lanes
            src_lab.shift([6.30 - src_lab.get_right()[0],
                           y - src_lab.get_center()[1], 0])
            chunks.append(src_lab)
            # F2: lane drawn as segments that STOP clear of every
            # pill and of the source label -- one long line struck
            # through the black pill text and touched both edges.
            pills = []
            for lab, col, x in items:
                name = big(lab, size=36, color="#17082E")[0]
                pill_bg = RoundedRectangle(
                    width=name.width + 0.34, height=0.72,
                    corner_radius=0.36, fill_color=col,
                    fill_opacity=0.94, stroke_width=0)
                pill_bg.move_to([x, y, 0])
                name.move_to(pill_bg.get_center())
                pills.append(pill_bg)
                chunks.append(Group(pill_bg, name))
            stops = [src_lab.get_left()[0] - 0.30]
            for pill_bg in pills:
                stops += [pill_bg.get_right()[0] + 0.14,
                          pill_bg.get_left()[0] - 0.14]
            stops.append(bus_x)
            for a, b in zip(stops[::2], stops[1::2]):
                if a - b > 0.08:
                    chunks.append(Line(
                        [a, y, 0], [b, y, 0], color=GOLD,
                        stroke_width=5, stroke_opacity=0.55))
        bus = Line([bus_x, 1.85, 0], [bus_x, -1.55, 0], color=GOLD,
                   stroke_width=5, stroke_opacity=0.55)
        feed = Arrow([bus_x, hub_pos[1], 0],
                     [hub_pos[0] + 0.98, hub_pos[1], 0], color=GOLD,
                     stroke_width=9, buff=0,
                     max_tip_length_to_length_ratio=0.42)
        chunks += [bus, feed]
        hub = Group(glow((240, 180, 41), width=4.2, alpha=140)
                    .move_to(hub_pos),
                    Circle(radius=0.88, fill_color="#12002B",
                           fill_opacity=0.90, stroke_color=GOLD,
                           stroke_width=6).move_to(hub_pos),
                    icon("building-fill", GOLD, 1.0).move_to(hub_pos))
        hub_lab = big("الوزارة", size=52, color=GOLD)
        hub_lab.move_to([hub_pos[0], hub_pos[1] - 1.5, 0])

        def go(scene):
            scene.play(hub.animate.scale(1.14), run_time=0.4)
            scene.play(hub.animate.scale(1 / 1.14), run_time=0.4)
        hq = head_q("منين إجت؟", size=68)
        # helium12-audit-2: hamza of إجت (glyph 2 of the headline
        # main part) nested against its alif foot, not floating
        shift_glyph_subpath(hq[1], 2, 1, 0, 0.16)
        cine(self, p, hq,
             [*chunks, hub, hub_lab], motion=go)


class S60BuiltOnTransferred(Scene):
    """helium8-B: readable with the sound off. The abstract
    gripper/circuit split said nothing; now two named heroes
    face each other -- right (first in RTL) the EXISTING
    transferred body «مديرية الذكاء الاصطناعي / جهة موجودة
    منقولة» under a giant chip, left the reported work FIELD
    «مجال الابتكار / مجال عمل منقول» under a giant bulb --
    both arrows converging on one ؟, because the script's
    question is whether each field becomes its own directorate
    or is merged with another («الكتاب المنقول دمج بعضها»)."""
    def construct(self):
        p = plate("servers_corridor.jpg", darken=0.46, tint=0.38)

        def hero(x, color, icon_name, name, sub, sub_color):
            disc = Group(
                glow((240, 180, 41), width=5.2, alpha=110)
                .move_to([x, 0.62, 0]),
                Circle(radius=1.52, fill_color="#12002B",
                       fill_opacity=0.84, stroke_color=color,
                       stroke_width=7).move_to([x, 0.62, 0]),
                icon(icon_name, color, 1.85).move_to([x, 0.62, 0]))
            lab = big(name, size=52, color=CREAM)
            fit(lab, 4.9).move_to([x, -1.48, 0])
            sub_lab = big(sub, size=44, color=sub_color)
            fit(sub_lab, 4.6).move_to([x, -2.28, 0])
            return Group(disc, lab, sub_lab)

        right = hero(3.95, VIOLET, "cpu-fill",
                     "مديرية الذكاء الاصطناعي",
                     "جهة موجودة منقولة", TEAL)
        left = hero(-3.95, GOLD, "lightbulb-fill",
                    "مجال الابتكار", "مجال عمل منقول", GOLD)
        arrows = Group(
            Arrow([2.22, 0.62, 0], [0.88, 0.62, 0], color=VIOLET,
                  stroke_width=10, buff=0,
                  max_tip_length_to_length_ratio=0.34),
            Arrow([-2.22, 0.62, 0], [-0.88, 0.62, 0], color=GOLD,
                  stroke_width=10, buff=0,
                  max_tip_length_to_length_ratio=0.34))
        q = Group(glow((240, 180, 41), width=3.2, alpha=150)
                  .move_to([0, 0.62, 0]),
                  Circle(radius=0.74, fill_color="#12002B",
                         fill_opacity=0.90, stroke_color=CORAL,
                         stroke_width=6).move_to([0, 0.62, 0]),
                  big("؟", size=92, color=CORAL).move_to([0, 0.62, 0]))
        # helium9-C: the ذكاء+ابتكار pairing is a hypothetical
        # illustration of merging, not a reported merger --
        # said in small type above the ؟.
        example_t = big("مثال افتراضي", size=44, color=CORAL)  # F2: size step up
        example_bg = RoundedRectangle(
            corner_radius=0.30, width=example_t.width + 0.62,
            height=example_t.height + 0.34, fill_color="#12002B",
            fill_opacity=0.90, stroke_color=CORAL, stroke_width=3)
        example_bg.move_to([0, 2.02, 0])
        example_t.move_to(example_bg.get_center())
        example = Group(example_bg, example_t)
        merged_t = VGroup(big("الكتاب المنقول", size=52, color=CREAM),
                          big("دمج بعضها", size=52, color=GOLD))
        merged_t.arrange(DOWN, buff=0.16)
        fit(merged_t, 2.70).move_to([0, -2.88, 0])  # F2: bigger, clear of side labels
        # helium10-B: caption on its own dark pill -- cream/
        # gold directly on the server racks failed contrast.
        merged_bg = RoundedRectangle(
            corner_radius=0.20, width=merged_t.width + 0.52,
            height=merged_t.height + 0.48, fill_color="#12002B",
            fill_opacity=0.94, stroke_color=GOLD, stroke_width=3.5)
        merged_bg.move_to(merged_t.get_center())
        merged = Group(merged_bg, merged_t)

        def go(scene):
            scene.play(q.animate.scale(1.16), run_time=0.45)
            scene.play(q.animate.scale(1 / 1.16), run_time=0.45)
        cine(self, p,
             head_q("كل مجال دائرة وحدها لو مدموج؟", size=66),  # F2: no dangling comma
             [right, left, arrows, q, example, merged], motion=go)

class S61ToolsExisted(Scene):
    """One gold dome arc over the night bridge, five discs beneath
    it: tools that existed, gathered under one roof. No house
    outline."""
    def construct(self):
        p = plate("bridge_night.jpg", darken=0.86, tint=0.27)
        roof_word = big("سقف واحد", size=58, color=GOLD).move_to([0.2, 1.92, 0])  # F2: clear of headline and dome
        # F2: arc ends land ABOVE the outer discs (start 0.60),
        # never cutting through their icons
        dome = Arc(radius=3.9, start_angle=0.60, angle=1.94, color=GOLD,
                   stroke_width=8, stroke_opacity=0.95)
        dome.move_arc_center_to([0.2, -2.60, 0]).scale([1.59, 1, 1])
        items = [("التحول", TEAL, "globe2"),
                 ("الذكاء", VIOLET, "cpu-fill"),
                 ("الأمن", CORAL, "shield-lock-fill"),
                 ("البيانات", SKY, "database-fill"),
                 ("البحث", GOLD, "mortarboard-fill")]
        nodes = [disc_node(lab, col, [5.0 - i * 2.5, -1.35, 0], ic,
                           size=37, r=0.8, icon_h=0.95)
                 for i, (lab, col, ic) in enumerate(items)]
        cine(self, p, headline("موجودة قبل الوزارة", size=66),
             [roof_word, dome, *nodes], motion=pulse(*nodes))





class S62NameShrunk(Scene):
    """helium5-B, one idea only: the name as voted (full, science
    included) versus the name on the official website (short).
    Two nameplates, one downward arrow; no scissors, no strike,
    no river reflection. Script line 5."""
    def construct(self):
        p = plate("seats.jpg", darken=0.42, tint=0.46)
        def nameplate(lines, color, y, w=10.9):
            texts = VGroup(*[big(t, size=56, color=c) for t, c in lines])
            texts.arrange(DOWN, buff=0.14)
            fit(texts, w - 0.9)
            plate_bg = RoundedRectangle(
                corner_radius=0.18, width=w, height=texts.height + 0.62,
                fill_color="#12002B", fill_opacity=0.90,
                stroke_color=color, stroke_width=4).move_to([0.15, y, 0])
            texts.move_to(plate_bg.get_center())
            return Group(plate_bg, texts)
        voted_lab = big("كما صوّت البرلمان", size=46, color=GOLD)
        voted_lab.shift([5.45 - voted_lab.get_right()[0],
                         3.18 - voted_lab.get_center()[1], 0])
        voted = nameplate(
            [("الاقتصاد الرقمي والحوكمة", CREAM),
             ("والعلوم والتكنولوجيا", GOLD)], GOLD, 1.22)
        # F2: arrow in the centre gap, pointing at the site
        # plate itself (was at the far left, pointing at void);
        # x=0.35 is clear of the right-aligned site label
        arrow = Arrow([-0.55, 0.20, 0], [-0.55, -0.34, 0], color=CORAL,
                      stroke_width=22, buff=0,
                      max_tip_length_to_length_ratio=0.42)
        site_lab = big("كما يسميها الموقع الرسمي", size=46, color=CORAL)
        site_lab.shift([5.45 - site_lab.get_right()[0],
                        -0.72 - site_lab.get_center()[1], 0])
        site = rtl_row(big("وزارة الاقتصاد الرقمي والحوكمة", size=58,
                           color=CREAM),
                       big("بس", size=72, color=CORAL), buff=0.30)
        fit(site, 10.4)
        site_bg = RoundedRectangle(
            corner_radius=0.18, width=10.9, height=site.height + 0.62,
            fill_color="#12002B", fill_opacity=0.90,
            stroke_color=CORAL, stroke_width=4).move_to([0.15, -1.95, 0])
        site.move_to(site_bg.get_center())
        cine(self, p, None,
             [voted_lab, voted, arrow, site_lab, Group(site_bg, site)])


class S65NotCosmetic(Scene):
    """helium5-B, one idea only: the science name is the LINK
    between the ~4,000 staff and the new ministry -- one dashed
    line with a ؟ above it (helium6-C), not a cosmetic detail.
    No website, no strike, no
    decree (those live in S62/S74). Script line 51:
    «ما چان تفصيل شكلي عند كوادر الهيئة. لأن اسم العلوم هو
    اللي يربطهم بالوزارة الجديدة»."""
    def construct(self):
        p = plate("researcher_fix2.jpg", darken=0.46, tint=0.42)
        # helium7-C: the 4,000 is the staff's own figure («حسب
        # الكوادر المحتجّة... حوالي أربعة آلاف», بلا جدول ملاك
        # منشور) -- attribution sits directly under حوالي 4,000.
        staff = VGroup(
            rtl_row(big("حوالي", size=50, color=CREAM),
                    counter(4000, size=150, color=GOLD), buff=0.30),
            big("موظف وباحث", size=56, color=CREAM),
            big("حسب الكوادر", size=44, color=SKY))
        staff.arrange(DOWN, buff=0.20)
        fit(staff, 4.7).move_to([4.15, 0.75, 0])
        staff_bg = RoundedRectangle(
            corner_radius=0.18, width=staff.width + 0.85,
            height=staff.height + 0.75, fill_color="#12002B",
            fill_opacity=0.88, stroke_color=GOLD, stroke_width=4
        ).move_to(staff.get_center())
        ministry = VGroup(big("الوزارة", size=62, color=CREAM),
                          big("الجديدة", size=62, color=CREAM))
        ministry.arrange(DOWN, buff=0.12).move_to([-5.05, 0.75, 0])
        # helium6-C: the two red circular arcs and the crammed ؟
        # are gone. ONE clean dashed line spans the wide gap
        # between the 4,000 box and the ministry, arrowhead
        # pointing left (RTL), ؟ alone in a disc above its
        # midpoint, clear of both ends.
        dash_y = 0.55
        dashes = VGroup(*[
            link([x, dash_y, 0], [x - 0.42, dash_y, 0], GOLD, 0.95, 8)
            for x in (1.15, 0.35, -0.45, -1.25, -2.05)])
        tip = Arrow([-2.55, dash_y, 0], [-3.25, dash_y, 0],
                    color=GOLD, stroke_width=8, buff=0,
                    max_tip_length_to_length_ratio=0.55)
        qdisc = Group(
            Circle(radius=0.58, fill_color="#12002B", fill_opacity=0.92,
                   stroke_color=CORAL, stroke_width=5)
            .move_to([-0.85, 1.72, 0]),
            big("؟", size=72, color=CORAL).move_to([-0.85, 1.72, 0]))
        traveller = Dot([1.15, dash_y, 0], radius=0.14, color=CREAM)
        link_lab = big("اسم العلوم يربطهم", size=56, color=GOLD)
        fit(link_lab, 7.5).move_to([-0.85, -1.35, 0])
        def go(scene):
            scene.play(MoveAlongPath(
                traveller, Line([1.15, dash_y, 0], [-3.1, dash_y, 0])),
                run_time=1.3)
            scene.play(qdisc.animate.scale(1.16), run_time=0.4)
            scene.play(qdisc.animate.scale(1 / 1.16), run_time=0.4)
            count_motion(staff[0][1], 4000, 1.2)(scene)
        cine(self, p, headline("مو تفصيل شكلي", size=70),
             [Group(staff_bg, staff), dashes, tip, qdisc, traveller,
              ministry, link_lab],
             motion=go)

