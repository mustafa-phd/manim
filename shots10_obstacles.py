"""Chapter 10 (S77-S86) — radical rebuild after visual evaluator 75.6.

Same rules as chapters 8-9: no section chip, no sources footer, few
words, one hero colour, relevant real photo per shot (blank phone,
mouse and neon restaurant retired), big icons, equal labels, lines
centre-to-centre, documents with measured padding. Stripe/PayPal
are unavailable for an Iraq-resident seller, not banned.
Word sync: build/cues-ch08_10.md. Licences: SOURCES-ch08_10.md.
"""

from manim import DOWN, LEFT, RIGHT, Arrow, Circle, Dot, Group, Line, MoveAlongPath, RoundedRectangle, Scene, VGroup

from common import (CORAL, GOLD, GREEN, HEADLINE_MAX_WIDTH, SKY, TEAL,
                    VIOLET, bignum as badge_bignum, fit, frame_3d_safe,
                    headline, icon, institutional_plaque_3d, label_plate,
                    rtl_row)
from components.shot_helpers import (ch08_plate as plate, cine_graph as cine,
                                     disc_node, disc_node2, head_q, link,
                                     pulse, shot_big as big,
                                     shot_bignum as bignum, trim_link)
from realmedia import bg, card, glow, split
from theme import C, ensure_contrast

A = "ch08_10/"
CREAM = C.CREAM





class S77AppBreaksDayOne(Scene):
    """helium8-C: POS terminal retired -- the spoken scene is a
    government transaction from the phone («ترفع مستمسكاتك من
    الموبايل، وينقطع الاتصال بنص الطريق، فتعيد من الصفر», line
    59), not a card payment. Hero is a hand holding a phone
    (phone_blank.jpg, Santeri Viinamaki, CC BY-SA 4.0, documented
    with an upload-documents chip and a
    stalled progress bar; two icons only."""
    def construct(self):
        p = bg(A + "baghdad_arches_fix2.jpg", darken=0.62, tint=0.34,
               scrims=(("top", 0.9, 0.42), ("bottom", 0.9, 0.5),
                       ("right", 0.72, 0.62)))
        photo = card(A + "phone_upload_crop.jpg", width=4.35,
                     ratio=1.14, darken=0.86, tint=0.1,
                     rim=(251, 113, 133))
        photo.move_to([-4.1, -0.55, 0])
        halo = glow((251, 113, 133), 5.8, 80).move_to([-4.1, -0.55, 0])
        # helium10-C: the handset screen was blank white. Fill it
        # with the transaction itself -- header, document rows
        # being uploaded, stalled progress -- built upright, then
        # rotated onto the tilted screen in the photo (screen
        # centre/angle measured from the settled still).
        ui_screen_bg = RoundedRectangle(
            width=1.62, height=2.66, corner_radius=0.14,
            fill_color=C.BG, fill_opacity=0.96,
            stroke_color=ensure_contrast(C.BORDER, C.BG, large=True),
            stroke_width=2)
        ui_screen_bg.move_to([0, -0.06, 0])
        ui_head_bg = RoundedRectangle(
            width=1.42, height=0.44, corner_radius=0.1,
            fill_color=C.SURFACE, fill_opacity=1,
            stroke_color=ensure_contrast(C.BORDER, C.BG, large=True),
            stroke_width=1.5)
        ui_head_bg.move_to([0, 1.02, 0])
        ui_head = big("معاملة", size=42,
                      color=ensure_contrast(CREAM, C.SURFACE))
        fit(ui_head, 1.34).move_to(ui_head_bg.get_center())
        ui_rows = []
        for i, ry in enumerate((0.52, 0.08, -0.36)):
            tick_col = ensure_contrast(TEAL if i == 0 else GOLD, C.BG,
                                       large=True)
            tick = icon("check-circle-fill" if i == 0
                        else "file-earmark-arrow-up-fill",
                        tick_col, 0.38)
            tick.move_to([0.52, ry, 0])
            row_line = RoundedRectangle(
                width=0.78, height=0.13, corner_radius=0.065,
                fill_color=ensure_contrast(C.TRACK, C.BG, large=True),
                fill_opacity=0.95, stroke_width=0)
            row_line.move_to([-0.18, ry, 0])
            ui_rows.append(Group(tick, row_line))
        ui_status = big("جار الرفع", size=42,
                        color=ensure_contrast(CORAL, C.BG))
        fit(ui_status, 1.38).move_to([0, -0.82, 0])
        ui_track = RoundedRectangle(
            width=1.3, height=0.16, corner_radius=0.08,
            fill_color=C.SURFACE_DEEP, fill_opacity=1,
            stroke_color=ensure_contrast(C.BORDER, C.BG, large=True),
            stroke_width=2)
        ui_track.move_to([0, -1.14, 0])
        ui_fill = RoundedRectangle(
            width=1.3 * 0.31, height=0.16, corner_radius=0.08,
            fill_color=ensure_contrast(CORAL, C.SURFACE_DEEP, large=True),
            fill_opacity=1, stroke_width=0)
        ui_fill.align_to(ui_track, RIGHT).set_y(ui_track.get_y())
        ui = Group(ui_screen_bg, ui_head_bg, ui_head, *ui_rows, ui_status,
                   ui_track, ui_fill)
        ui.rotate(-0.28).move_to([-3.89, -0.43, 0])
        hero = Group(halo, photo, ui)
        chip_bg = RoundedRectangle(width=5.3, height=0.85,
                                   corner_radius=0.42,
                                   fill_color=C.BG,
                                   fill_opacity=0.88,
                                   stroke_color=TEAL, stroke_width=3)
        chip_bg.move_to([3.85, 1.95, 0])
        chip = rtl_row(icon("file-earmark-arrow-up-fill", TEAL, 0.58),
                       big("رفع مستمسكاتك", size=42, color=CREAM),
                       buff=0.3)
        fit(chip, 4.8).move_to(chip_bg.get_center())
        line = fit(big("تنقطع بنص الطريق", size=72, color=CORAL), 6.4)
        line.move_to([2.95, 0.85, 0])
        sub = fit(big("تعيد من الصفر", size=60, color=CREAM), 6.4)
        sub.next_to(line, DOWN, buff=0.5).align_to(line, RIGHT)
        # stalled progress: high-contrast track rail + coral fill anchored right (RTL)
        track = RoundedRectangle(
            width=5.6, height=0.34, corner_radius=0.17,
            fill_color=C.SURFACE_DEEP, fill_opacity=0.96,
            stroke_color=ensure_contrast(C.BORDER, C.BG, large=True),
            stroke_width=2.5)
        track.next_to(sub, DOWN, buff=0.65).align_to(line, RIGHT)
        fill = RoundedRectangle(
            width=5.6 * 0.31, height=0.34, corner_radius=0.17,
            fill_color=ensure_contrast(CORAL, C.SURFACE_DEEP, large=True),
            fill_opacity=1, stroke_width=0)
        fill.align_to(track, RIGHT).set_y(track.get_y())
        # F3: bottom icons carry their words -- an unlabelled
        # wifi-off / restart pair reads as decoration.
        def _icon_word(name, color, word):
            return VGroup(icon(name, color, 0.82),
                          big(word, size=38, color=CREAM)
                          ).arrange(DOWN, buff=0.16)
        icons = rtl_row(_icon_word("wifi-off", TEAL, "انقطع"),
                        _icon_word("arrow-counterclockwise", GOLD,
                                   "إعادة"),
                        buff=1.5)
        icons.next_to(track, DOWN, buff=0.42).align_to(line, RIGHT)
        icons.shift(LEFT * 1.55)
        words = VGroup(line, sub)

        def go(scene):
            for dx in (0.07, -0.14, 0.07):
                scene.play(hero.animate.shift(RIGHT * dx), run_time=0.13)
            scene.play(words.animate.scale(1.06), run_time=0.4)
            scene.play(words.animate.scale(1 / 1.06), run_time=0.4)
        cine(self, p, headline("مو العقبة الوحيدة", size=60),
             [chip_bg, chip, words, track, fill, icons, hero],
             motion=go)


class S78ThreeObstacles(Scene):
    """Old computer room instead of the repeated cable close-up;
    two-line narrow labels with clear air between them, no colour
    bars. One accent (gold)."""
    def construct(self):
        p = plate("s78_internet_legacy_training.jpg", darken=0.72, tint=0.38)
        # helium4-C: «تدريب موظفين» read as a service on offer;
        # the spoken obstacle is its absence («الموظف ما متدرب
        # عليها صدگ») -- نقص تدريب.
        items = [("إنترنت", "ضعيف", "router-fill", [4.05, -0.25, 0]),
                 ("أنظمة", "ما تترابط", "database-fill", [0.15, -0.25, 0]),
                 ("نقص", "تدريب", "person-fill-gear", [-3.75, -0.25, 0])]
        nodes = []
        for a, b, ic, pos in items:
            plq = institutional_plaque_3d(
                title=a,
                subtitle=b,
                icon_name=ic,
                width=3.35,
                height=2.75,
                depth=0.34,
                accent=GOLD,
                body_color=C.SURFACE,
                title_size=44,
                subtitle_size=40,
                tilt_deg=(10, -10),
            )
            frame_3d_safe(plq)
            plq.move_to(pos)
            nodes.append(plq)
        cine(self, p, headline("ثلاث عقبات", size=72),
             [*nodes], motion=pulse(*nodes))



class S79ElectronicThenPaper(Scene):
    """One real shot: hands hold a phone above an open paper
    notebook; a return arrow runs beneath, no split."""
    def construct(self):
        p = plate("phone_paper_fix.jpg", darken=0.82, tint=0.24)
        electronic = big("تقديم إلكتروني", size=50, color=CREAM)
        fit(electronic, 5.2).move_to([3.6, 1.8, 0])
        # F3: cream type sat on the hand -- shared contrast plate.
        electronic = label_plate(electronic, TEAL)
        paper = big("تعال راجع بالورق", size=56, color=CORAL)
        fit(paper, 5.6).move_to([-3.45, -2.45, 0])
        path = Arrow([5.2, -3.3, 0], [-5.0, -3.3, 0], color=CORAL,
                     stroke_width=8, buff=0,
                     max_tip_length_to_length_ratio=0.08)
        traveller = Dot([5.2, -3.3, 0], radius=0.15, color=CREAM)

        def go(scene):
            scene.play(MoveAlongPath(traveller,
                                     Line([5.2, -3.3, 0], [-5.0, -3.3, 0])),
                       run_time=1.5)
        cine(self, p, headline("من الهاتف… للورق", size=66),
             [electronic, path, paper, traveller], motion=go)

class S80GatewaysUnavailable(Scene):
    """helium4-C: the X sits on the DIRECT line merchant <-->
    Stripe/PayPal -- the spoken block («سترايب وباي بال ما
    يدعمون بائعاً مقيماً بالعراق... فحسابه ما ينفتح من العراق
    بهالمنصتين»). The old وسيط -> بوابة discs put the X between
    a gateway and a globe, which is not what is blocked."""
    def construct(self):
        p = plate("s80_global_payment_gateways.jpg", darken=0.92, tint=0.17)
        # F3: one long line forced fit() to shrink the whole
        # block; the qualifier now stands on two full-size lines.
        names = VGroup(bignum("Stripe", size=108, color=VIOLET),
                       bignum("PayPal", size=108, color=SKY),
                       big("ما يدعمون بائعا", size=54, color=CORAL),
                       big("مقيما بالعراق", size=54, color=CORAL))
        names.arrange(DOWN, buff=0.34)
        fit(names, 5.6).move_to([3.85, 0.32, 0])
        merchant = disc_node2("بائع مقيم", "بالعراق", TEAL,
                              [-4.85, 1.15, 0], "shop-window",
                              size=42, r=0.95, icon_h=1.1)
        # ONE direct line merchant <-> Stripe/PayPal, broken by the
        # X sitting exactly on it (helium5-C): two segments, gap at X
        line = VGroup(
            trim_link([-4.85, 1.15, 0], [-2.35, 1.15, 0], 1.1, 0.0,
                      GOLD, 0.95, 8),
            trim_link([-1.05, 1.15, 0], [1.45, 1.15, 0], 0.0, 0.0,
                      GOLD, 0.95, 8))
        cross = VGroup(link([-2.18, 1.68, 0], [-1.22, 0.62, 0],
                            CORAL, 1, 17),
                       link([-1.22, 1.68, 0], [-2.18, 0.62, 0],
                            CORAL, 1, 17))
        blocked = big("حسابه ما ينفتح", size=50, color=CORAL)
        blocked.move_to([-2.35, -2.05, 0])
        cost = big("ربط صعب ومكلف", size=52, color=GOLD)
        cost.move_to([-2.35, -3.18, 0])

        def go(scene):
            scene.play(cross.animate.scale(1.3), run_time=0.4)
            scene.play(cross.animate.scale(1 / 1.3), run_time=0.4)
        cine(self, p, None,
             [names, merchant, line, cross, blocked, cost], motion=go)


def _dinar(color=CREAM, size=34):
    """helium14-C: small currency word, always LEFT of its
    amount (read after the number, RTL)."""
    return big("دينار", size=size, color=color)


def _lane(y, color, plan, deduction, remainder):
    """One plan lane of the international sale effect
    (helium13-A S81b): full-width lane read RTL plan -> خصم ->
    يبقى للبائع, plan colour throughout. helium14-C: small
    «دينار» after each amount."""
    bg_lane = RoundedRectangle(
        width=11.6, height=0.92, corner_radius=0.46,
        fill_color=C.BG, fill_opacity=0.86,
        stroke_color=color, stroke_width=3)
    bg_lane.move_to([0.2, y, 0])
    row = rtl_row(
        big(plan, size=52, color=color),
        bignum("←", size=44, color=color),
        big("خصم", size=42, color=CREAM),
        bignum(deduction, size=72, color=color),
        _dinar(color, 36),
        bignum("←", size=44, color=color),
        big("يبقى للبائع", size=42, color=CREAM),
        bignum(remainder, size=72, color=color),
        _dinar(color, 36),
        buff=0.24)
    fit(row, 11.0).move_to(bg_lane.get_center())
    return Group(bg_lane, row)


def _cond_pill(x, y, width, color, name, value, rest, h=0.78):
    """Join/fee condition pill: name + value + qualifier, one line."""
    bg_pill = RoundedRectangle(
        width=width, height=h, corner_radius=h / 2,
        fill_color=C.BG, fill_opacity=0.78,
        stroke_color=color, stroke_width=3)
    bg_pill.move_to([x, y, 0])
    parts = [big(name, size=46, color=CREAM)] if name else []
    if value:
        parts.append(bignum(value, size=58, color=color))
    parts.append(big(rest, size=46, color=CREAM))
    lab = rtl_row(*parts, buff=0.26)
    fit(lab, width - 0.62).move_to(bg_pill.get_center())
    return Group(bg_pill, lab)


class S81CommissionCap(Scene):
    """helium13-A split 1/2: the two-layer EQUATION alone.
    أريبا بوابة %3+200 plus سويفت باي آي كيو منصة وسيطة
    %1/%1.5 equals المجموع %4/%4.5+200; + and = share one
    centre column so the arithmetic reads at a glance. Caveat
    kept verbatim: مثال منشور واحد، مو سقف. Percent left of
    digits; gold=أساسية, sky=ربط."""
    def construct(self):
        p = plate("s81_gateway_commission_cap.jpg", darken=0.52, tint=0.46)
        bars = [_layer_bar(4.7, 2.02, 9.0, CORAL, "أريبا · بوابة",
                           "200 + %3", h=0.84, font_scale=0.95,
                           unit="دينار"),
                _layer_bar(4.7, 0.62, 9.0, VIOLET,
                           "سويفت باي آي كيو · منصة وسيطة",
                           "%1.5 / %1", h=0.84, font_scale=0.95)]
        ops = []
        for sym, y in (("+", 1.32), ("=", -0.08)):
            disc = Circle(radius=0.36, fill_color=C.BG,
                          fill_opacity=0.92, stroke_color=GOLD,
                          stroke_width=3).move_to([0.2, y, 0])
            ops.append(Group(disc, bignum(sym, size=62, color=CREAM)
                             .move_to([0.2, y, 0])))
        total = rtl_row(big("المجموع", size=56, color=CREAM),
                        bignum("%4", size=96, color=GOLD),
                        bignum("/", size=84, color=CREAM),
                        bignum("%4.5", size=96, color=SKY),
                        bignum("+", size=84, color=CORAL),
                        bignum("200", size=96, color=CORAL),
                        _dinar(CORAL, 36),
                        buff=0.40)
        fit(total, HEADLINE_MAX_WIDTH).move_to([0.2, -1.22, 0])
        # F3: the card chip in the photo sat under + and %4.5 --
        # shared contrast plate behind the whole equation line.
        total = label_plate(total, GOLD, pad_x=0.45, pad_y=0.20)
        legend = _pair_legend(y=-2.28, x=0.2, size=40)
        note = big("مثال منشور واحد، مو سقف", size=46, color=GOLD)
        note.move_to([0.2, -2.92, 0])

        def go(scene):
            for mob in (*bars, total):
                scene.play(mob.animate.scale(1.05), run_time=0.36)
                scene.play(mob.animate.scale(1 / 1.05), run_time=0.36)
        cine(self, p, headline("أولاً: الدولي · طبقتان", size=58),
             [*bars, *ops, total, legend, note], motion=go)


class S81bSaleEffect(Scene):
    """helium13-A split 2/2 (new): effect on a 100,000
    international sale alone. خصم 4,200 أساسية / 4,700 ربط,
    يبقى للبائع 95,800 / 95,300, with «قبل الاشتراكات
    والتأسيس» directly under the deduction lanes (it qualifies
    the deduction, not the fixed costs), then the fixed costs
    as two pills: تأسيس 300 ألف مرة وحدة, اشتراك أريبا 25
    ألف شهرياً دولياً. Percent left of digits."""
    def construct(self):
        p = plate("s81b_international_sale_fee.jpg", darken=0.58, tint=0.42)
        sale = rtl_row(big("بيع دولي", size=48, color=CREAM),
                       bignum("100,000", size=86, color=CREAM),
                       _dinar(CREAM, 36),
                       buff=0.30)
        fit(sale, 7.2).move_to([0.2, 1.94, 0])
        lanes = [_lane(1.02, GOLD, "أساسية", "4,200", "95,800"),
                 _lane(-0.04, SKY, "ربط", "4,700", "95,300")]
        rule = link([6.0, -0.62, 0], [-5.6, -0.62, 0], GOLD, 0.75, 5)
        before = big("قبل الاشتراكات والتأسيس", size=52, color=GOLD)
        before.move_to([0.2, -1.08, 0])
        before = label_plate(before, GOLD, pad_x=0.45, pad_y=0.16)
        pills = [_cond_pill(3.15, -2.42, 5.9, GOLD, "تأسيس", "300",
                            "ألف مرة وحدة", h=1.02),
                 _cond_pill(-2.95, -2.42, 5.9, CORAL, "اشتراك أريبا",
                            "25", "ألف شهريا دوليا", h=1.02)]

        def go(scene):
            for mob in (*lanes, before, *pills):
                scene.play(mob.animate.scale(1.05), run_time=0.36)
                scene.play(mob.animate.scale(1 / 1.05), run_time=0.36)
        cine(self, p, headline("أثرها على البيع", size=58),
             [sale, *lanes, before, *pills], motion=go)


def _flow_node(x, hero, hero_color, label, hero_size=84,
               label_size=42, y=0.95):
    """One node of the fee flow: hero value, short label under it."""
    h = bignum(hero, size=hero_size, color=hero_color)
    fit(h, 3.9).move_to([x, y, 0])
    if not label:
        return Group(h)
    lines = label if isinstance(label, tuple) else (label,)
    lab = VGroup(*[big(t, size=label_size, color=CREAM) for t in lines])
    lab.arrange(DOWN, buff=0.14)
    fit(lab, 3.9).move_to([x, y - 1.15, 0])
    return Group(h, lab)


def _paired_node(x, right_val, right_color, left_val, left_color,
                 label, hero_size=70, y=0.95):
    """Paired basic/link values, each in its legend colour: the
    RIGHT value is read first (RTL) and takes the أساسية colour,
    the LEFT value the ربط colour."""
    hero = VGroup(bignum(left_val, size=hero_size, color=left_color),
                  bignum("/", size=hero_size, color=CREAM),
                  bignum(right_val, size=hero_size, color=right_color))
    hero.arrange(RIGHT, buff=0.22)
    fit(hero, 3.9).move_to([x, y, 0])
    if not label:
        return Group(hero)
    lab = big(label, size=42, color=CREAM)
    lab.move_to([x, y - 1.15, 0])
    return Group(hero, lab)


def _layer_bar(right_x, y, width, color, label, value, h=0.62,
               unit="", approx=False, font_scale=0.82):
    """A fee LAYER as a visual bar. Label + value sit inside,
    dark type on the bright fill. Percent stays left of digits."""
    ink = ensure_contrast(C.INK, color)
    parts = [big(label, size=40, color=ink)[0]]
    if approx:
        parts.append(big("حوالي", size=40, color=ink)[0])
    if value:
        parts.append(badge_bignum(value, size=46, color=ink, bg=color))
    if unit:
        parts.append(big(unit, size=40, color=ink)[0])
    txt = rtl_row(*parts, buff=0.3)
    fit(txt, width - 0.55)
    txt.scale(font_scale)
    bar_h = max(h, txt.height + 0.02)
    bar = RoundedRectangle(width=width, height=bar_h,
                           corner_radius=bar_h / 2,
                           fill_color=color, fill_opacity=0.92,
                           stroke_width=0)
    bar.move_to([right_x - width / 2, y, 0])
    txt.move_to(bar.get_center())
    return Group(bar, txt)


def _pair_legend(y=-3.5, x=0.2, size=38):
    """One legend for every paired value: right = أساسية (gold),
    left = ربط (sky), dot AND word in the plan colour."""
    row = rtl_row(Dot(radius=0.11, color=GOLD),
                  big("أساسية", size=size, color=GOLD),
                  Dot(radius=0.11, color=SKY),
                  big("ربط", size=size, color=SKY), buff=0.28)
    row.move_to([x, y, 0])
    return row


class S81cPlanLimits(Scene):
    """helium14-C: four crowded units merged into two calm
    zones, no number dropped. Top: one limits scale (100 /
    10,000 أساسية / 15,000 ربط) beside the third-plan ring
    (25,000 شهرياً, رسم نسبي %0, غير اشتراك أريبا) with no
    divider and no repeated titles. Bottom: the two cheaper
    bars become ONE threshold scale -- sky fill to حوالي 1.7
    (ربط), gold to 2.5 (أساسية), مليون دينار on both labels,
    title sharing the label row."""
    def construct(self):
        p = plate("market_baghdad.jpg", darken=0.40, tint=0.48)
        # --- top right: limits scale, wider and airier ---
        limits_title = fit(big("حدود العملية الواحدة", size=42,
                               color=CREAM), 5.6)
        limits_title.move_to([3.35, 2.28, 0])
        track = RoundedRectangle(
            width=5.7, height=0.30, corner_radius=0.15,
            fill_color=C.SURFACE_DEEP, fill_opacity=0.96,
            stroke_color=ensure_contrast(C.BORDER, C.BG, large=True),
            stroke_width=2.5)
        track.move_to([3.10, 0.92, 0])
        fill_gold = RoundedRectangle(
            width=2.55, height=0.30, corner_radius=0.15,
            fill_color=ensure_contrast(GOLD, C.SURFACE_DEEP, large=True),
            fill_opacity=0.95, stroke_width=0)
        fill_gold.move_to([4.42, 0.92, 0])
        fill_sky = RoundedRectangle(
            width=2.45, height=0.30, corner_radius=0.15,
            fill_color=ensure_contrast(SKY, C.SURFACE_DEEP, large=True),
            fill_opacity=0.95, stroke_width=0)
        fill_sky.move_to([2.02, 0.92, 0])
        marks = []
        for x, val, col, lab in (
                (5.50, "100", CREAM, "حد أدنى"),
                (3.25, "10,000", GOLD, "أساسية"),
                (0.85, "15,000", SKY, "ربط")):
            num_m = fit(bignum(val, size=58, color=col), 1.95)
            num_m.move_to([x, 1.58, 0])
            tick = Circle(
                radius=0.14, fill_color=C.INK, fill_opacity=1,
                stroke_color=ensure_contrast(CREAM, C.INK, large=True),
                stroke_width=3).move_to([x, 0.92, 0])
            lab_m = fit(big(lab, size=44,
                            color=CREAM if col == CREAM else col), 1.9)
            lab_m.move_to([x, 0.32, 0])
            # F3: a short stem links number -> tick -> label, so
            # each label visibly belongs to its mark.
            stem = VGroup(
                link([x, 1.24, 0], [x, 1.02, 0], CREAM, 0.85, 5),
                link([x, 0.82, 0], [x, 0.58, 0], CREAM, 0.85, 5))
            marks.append(Group(num_m, tick, lab_m, stem))
        # --- top left: third plan ring, note folded under it ---
        plan_title = big("خطة ثالثة", size=46, color=VIOLET)
        plan_title.move_to([-3.75, 2.28, 0])
        ring = Circle(radius=0.98, fill_color=C.BG,
                      fill_opacity=0.82, stroke_color=VIOLET,
                      stroke_width=5).move_to([-3.75, 0.92, 0])
        plan_num = fit(bignum("25,000", size=76, color=VIOLET), 1.48)
        plan_num.move_to(ring.get_center() + [0, 0.27, 0])
        plan_lab = fit(big("شهرياً", size=36, color=CREAM), 1.25)
        plan_lab.move_to(ring.get_center() + [0, -0.43, 0])
        plan = Group(ring, plan_num, plan_lab)
        note = rtl_row(big("رسم نسبي", size=44, color=CREAM),
                       bignum("%0", size=58, color=VIOLET),
                       big("· غير اشتراك أريبا", size=44,
                           color=CREAM),
                       buff=0.24)
        fit(note, 5.6).move_to([-3.75, -0.52, 0])
        note = label_plate(note, VIOLET, pad_x=0.34, pad_y=0.14)
        # --- bottom: ONE threshold scale for both plans ---
        cheaper_title = fit(big("أرخص فوق مبيعات شهر:", size=44,
                                color=CREAM), 5.4)
        cheaper_title.move_to([3.55, -1.28, 0])
        asasi_lab = rtl_row(big("أساسية", size=40, color=GOLD),
                            bignum("2.5", size=52, color=GOLD),
                            big("مليون دينار", size=38, color=GOLD),
                            buff=0.24)
        fit(asasi_lab, 4.6).move_to([-3.35, -1.28, 0])
        scale_w = HEADLINE_MAX_WIDTH
        scale = RoundedRectangle(
            width=scale_w, height=0.52, corner_radius=0.26,
            fill_color=ensure_contrast(GOLD, C.SURFACE_DEEP, large=True),
            fill_opacity=0.95,
            stroke_color=ensure_contrast(C.BORDER, C.BG, large=True),
            stroke_width=2.5)
        scale.move_to([0.2, -2.12, 0])
        sky_w = scale_w * 1.7 / 2.5
        sky_fill = RoundedRectangle(
            width=sky_w, height=0.52, corner_radius=0.26,
            fill_color=ensure_contrast(SKY, C.INK, large=True),
            fill_opacity=0.95,
            stroke_color=ensure_contrast(C.INK, SKY, large=True),
            stroke_width=3.5)
        sky_fill.align_to(scale, RIGHT).set_y(scale.get_y())
        tick_x = 0.2 + scale_w / 2 - sky_w
        tick = Circle(
            radius=0.17, fill_color=C.INK, fill_opacity=1,
            stroke_color=ensure_contrast(CREAM, C.INK, large=True),
            stroke_width=3.5).move_to([tick_x, -2.12, 0])
        rabt_lab = rtl_row(big("ربط حوالي", size=40, color=SKY),
                           bignum("1.7", size=52, color=SKY),
                           big("مليون دينار", size=38, color=SKY),
                           buff=0.24)
        fit(rabt_lab, 5.2).move_to([tick_x + 0.4, -2.98, 0])
        scale_stems = VGroup(
            link([tick_x, -2.38, 0], [tick_x, -2.62, 0], SKY, 0.9, 6))
        traveller = Dot([5.50, 0.92, 0], radius=0.15, color=CREAM)

        def go(scene):
            scene.play(MoveAlongPath(
                traveller, Line([5.50, 0.92, 0], [0.85, 0.92, 0])),
                run_time=1.4)
            for mob in (plan, scale, sky_fill):
                scene.play(mob.animate.scale(1.04), run_time=0.36)
                scene.play(mob.animate.scale(1 / 1.04), run_time=0.36)
        cine(self, p, headline("حدود الرسم وخطة ثالثة", size=56),
             [limits_title, track, fill_gold, fill_sky, *marks,
              plan_title, plan, note, cheaper_title, asasi_lab,
              scale, sky_fill, tick, scale_stems, rabt_lab, traveller],
             motion=go)


class S81dLocal(Scene):
    """helium13-A split 1/2: ثانياً المحلي ALONE, centred.
    Headline well clear of the 100,000 hero; خصم 2,100
    أساسية / 2,600 ربط much larger than the merged version;
    أريبا %1+100 bar; الخصم ويا رسم المنصة. Percent left of
    digits."""
    def construct(self):
        p = plate("s81d_local_card_sale.jpg", darken=0.52, tint=0.42)
        sale = rtl_row(big("بيع محلي", size=54, color=CREAM),
                       bignum("100,000", size=100, color=CREAM),
                       _dinar(CREAM, 38),
                       buff=0.32)
        fit(sale, 8.0).move_to([0.2, 1.50, 0])
        ded = rtl_row(big("خصم", size=56, color=CREAM),
                      bignum("2,100", size=124, color=GOLD),
                      bignum("/", size=104, color=CREAM),
                      bignum("2,600", size=124, color=SKY),
                      _dinar(CREAM, 38),
                      buff=0.30)
        fit(ded, HEADLINE_MAX_WIDTH).move_to([0.2, 0.28, 0])
        legend = _pair_legend(y=-0.60, x=0.2, size=36)
        bar = _layer_bar(3.95, -1.52, 7.5, CORAL, "أريبا",
                         "100 + %1", h=0.84, font_scale=0.95,
                         unit="دينار")
        note = fit(big("الخصم ويا رسم المنصة", size=52,
                       color=CREAM), 8.0)
        note.move_to([0.2, -2.56, 0])

        def go(scene):
            for mob in (ded, bar, note):
                scene.play(mob.animate.scale(1.06), run_time=0.38)
                scene.play(mob.animate.scale(1 / 1.06), run_time=0.38)
        cine(self, p, headline("ثانياً: المحلي", size=60),
             [sale, ded, legend, bar, note], motion=go)


class S81d2Small(Scene):
    """helium14-C: seven stacked lines become one comparison
    strip + one giant hero. The strip is the whole sale
    (جوّه 5,000 دينار) with the coral fee slice at its right
    end; رسوم 200 دينار stands huge under it, أكثر من %4 قبل
    الاشتراك as its pill. The two 100 explanations sit side
    by side as compact chips (أريبا سعر خاص، مو صيغة / منصة
    حدّها الأدنى بالخطتين النسبيتين); طبقتان، مو وحدة closes.
    Percent left of digits."""
    def construct(self):
        p = plate("s81d2_small_ticket_fee.jpg", darken=0.58, tint=0.38)
        # comparison strip: full track = the sale, coral slice
        # at the right (RTL start) = the 200 fee
        strip_w = HEADLINE_MAX_WIDTH
        track = RoundedRectangle(
            width=strip_w, height=0.56, corner_radius=0.28,
            fill_color=C.SURFACE_DEEP, fill_opacity=0.96,
            stroke_color=ensure_contrast(C.BORDER, C.BG, large=True),
            stroke_width=2.5, stroke_opacity=1.0)
        track.move_to([0.2, 1.42, 0])
        slice_w = max(strip_w * 200 / 5000, 0.62)
        # F3: the slice floated detached under the track's rounded
        # end. It now sits INSET inside the track, centred on the
        # track's own centreline by measurement.
        fee_slice = RoundedRectangle(
            width=slice_w, height=0.38, corner_radius=0.19,
            fill_color=ensure_contrast(CORAL, C.SURFACE_DEEP, large=True),
            fill_opacity=1,
            stroke_color=ensure_contrast(C.INK, CORAL, large=True),
            stroke_width=2.5)
        fee_slice.move_to([track.get_right()[0] - slice_w / 2 - 0.09,
                           track.get_y(), 0])
        sale_lab = rtl_row(big("بيع جوه", size=42, color=CREAM),
                           bignum("5,000", size=56, color=CREAM),
                           _dinar(CREAM, 38),
                           buff=0.26)
        fit(sale_lab, 4.9).move_to([-3.85, 2.06, 0])
        fee_lab = rtl_row(big("رسومها", size=42, color=CORAL),
                          bignum("200", size=56, color=CORAL),
                          buff=0.26)
        fit(fee_lab, 3.6).move_to([4.45, 2.06, 0])
        strip = Group(track, fee_slice, sale_lab, fee_lab)
        # giant hero
        fee = rtl_row(big("رسوم", size=60, color=CREAM),
                      bignum("200", size=175, color=CORAL),
                      _dinar(CORAL, 44),
                      buff=0.36)
        fit(fee, 8.6).move_to([0.2, 0.22, 0])
        over_t = rtl_row(big("أكثر من", size=44, color=CREAM),
                         bignum("%4", size=68, color=CORAL),
                         big("قبل الاشتراك", size=44, color=CREAM),
                         buff=0.28)
        fit(over_t, 6.4)
        over_bg = RoundedRectangle(
            width=over_t.width + 0.9, height=over_t.height + 0.34,
            corner_radius=0.45, fill_color=C.BG,
            fill_opacity=0.85, stroke_color=CORAL, stroke_width=3)
        over_bg.move_to([0.2, -1.14, 0])
        over_t.move_to(over_bg.get_center())
        over = Group(over_bg, over_t)
        # two compact chips side by side, not stacked full-width
        chips = [_cond_pill(3.15, -2.30, 5.9, CORAL, "أريبا",
                            "100", "سعر خاص، مو صيغة", h=1.02),
                 _cond_pill(-2.95, -2.30, 5.9, VIOLET, "منصة",
                            "100", "حدها الأدنى بالخطتين النسبيتين",
                            h=1.02)]
        layers = big("طبقتان، مو وحدة", size=54, color=CORAL)
        layers.move_to([0.2, -3.38, 0])

        def go(scene):
            for mob in (strip, fee, over, *chips, layers):
                scene.play(mob.animate.scale(1.05), run_time=0.38)
                scene.play(mob.animate.scale(1 / 1.05), run_time=0.38)
        cine(self, p, headline("ثالثاً: الصغيرة", size=60),
             [strip, fee, over, *chips, layers], motion=go)


class S81eAlternatives(Scene):
    """helium14-C: the 3x2 boxed table is gone. Three open
    columns (name, colour rule, fee hero, one short sub-line,
    icon + condition) carry ~30% less text at smaller sizes;
    دفع reads نسبة يميناً وثابت يساراً («225 + %2.5» in LTR
    string order, %2.5 on the right) like S81/S81d; أريبا
    «ذُكرت رسومها سابقاً». The closing strip becomes the
    summary band «شنو يعني هذا لصاحب المشروع؟» with three
    icon chips: طبقتان / رسم منصة فوق البوابة / بنفس
    المقارنة. Caveats kept: أمثلة شروط مختلفة, عمولة بوابة
    فقط, محلياً جوّه 5,000. Percent left of digits."""
    def construct(self):
        p = plate("s81e_merchant_alternatives.jpg", darken=0.42, tint=0.48)
        cols = []
        specs = [
            (4.55, GOLD, "دفع", "daf", "محل ثابت أو زيارة",
             "shop-window"),
            (0.2, TEAL, "القاصة", "qas", "وثيقة أو موقع أو تطبيق",
             "file-earmark-text-fill"),
            (-4.15, CORAL, "أريبا", "ar", "موقع بسياسة إرجاع وإلغاء",
             "arrow-return-left"),
        ]
        for x, col, name, key, cond, ic in specs:
            name_m = big(name, size=48, color=col).move_to([x, 2.04, 0])
            rule = RoundedRectangle(width=3.3, height=0.09,
                                    corner_radius=0.045,
                                    fill_color=col, fill_opacity=0.95,
                                    stroke_width=0)
            rule.move_to([x, 1.68, 0])
            if key == "daf":
                # نسبة يميناً وثابت يساراً, as S81/S81d
                hero = fit(bignum("225 + %2.5", size=76, color=GOLD),
                           3.7)
                hero.move_to([x, 1.00, 0])
                sub = big("دولياً", size=38, color=CREAM)
                sub.move_to([x, 0.34, 0])
                fee_parts = [hero, sub]
            elif key == "qas":
                hero = rtl_row(bignum("%0", size=76, color=TEAL),
                               bignum("+", size=58, color=CORAL),
                               big("رسم منصة", size=42, color=CORAL),
                               buff=0.24)
                fit(hero, 3.7).move_to([x, 1.00, 0])
                sub = rtl_row(big("عمولة بوابة فقط · محلياً جوّه",
                                  size=32, color=CREAM),
                              bignum("5,000", size=40, color=TEAL),
                              buff=0.20)
                fit(sub, 3.9).move_to([x, 0.34, 0])
                fee_parts = [hero, sub]
            else:
                hero = big("شرط فقط", size=54, color=CREAM)
                hero.move_to([x, 1.00, 0])
                sub = fit(big("ذُكرت رسومها سابقاً", size=36,
                              color=CORAL), 3.7)
                sub.move_to([x, 0.34, 0])
                fee_parts = [hero, sub]
            disc = Circle(radius=0.44, fill_color=C.BG,
                          fill_opacity=0.85, stroke_color=col,
                          stroke_width=3).move_to([x, -0.44, 0])
            icon_m = icon(ic, col, 0.56).move_to([x, -0.44, 0])
            cond_m = fit(big(cond, size=36, color=CREAM), 3.9)
            cond_m.move_to([x, -1.22, 0])
            cols.append(Group(name_m, rule, *fee_parts, disc,
                              icon_m, cond_m))
        # visible vertical dividers between the open columns (>= 3.0:1 on C.BG)
        div_col = ensure_contrast(C.BORDER, C.BG, large=True)
        dividers = VGroup(
            link([2.38, 2.40, 0], [2.38, -1.48, 0], div_col, 0.85, 3),
            link([-1.98, 2.40, 0], [-1.98, -1.48, 0], div_col, 0.85, 3))
        badge_t = big("أمثلة شروط مختلفة", size=30, color=GOLD)
        badge_bg = RoundedRectangle(
            corner_radius=0.32, width=badge_t.width + 0.75,
            height=badge_t.height + 0.14, fill_color=C.BG,
            fill_opacity=0.96, stroke_color=GOLD, stroke_width=3)
        badge_bg.move_to([0.2, -1.80, 0])
        badge_t.move_to(badge_bg.get_center())
        badge = Group(badge_bg, badge_t)
        # summary band: what it means for the project owner
        band_bg = RoundedRectangle(
            width=12.1, height=1.50, corner_radius=0.32,
            fill_color=C.BG, fill_opacity=0.88,
            stroke_color=GOLD, stroke_width=3)
        band_bg.move_to([0.2, -2.95, 0])
        band_title = rtl_row(
            big("شنو يعني هذا لصاحب المشروع", size=36, color=GOLD),
            big("؟", size=52, color=GOLD), buff=0.18)
        fit(band_title, 8.5).move_to([0.2, -2.56, 0])
        chip_specs = [(4.55, "diagram-3-fill", CORAL, "طبقتان"),
                      (0.2, "receipt", CREAM,
                       "رسم منصة فوق البوابة"),
                      (-4.00, "arrow-left-right", GOLD,
                       "بنفس المقارنة")]
        chips = []
        for cx, ic, col, txt in chip_specs:
            chip = rtl_row(icon(ic, col, 0.52),
                           big(txt, size=36, color=col), buff=0.24)
            fit(chip, 3.30).move_to([cx, -3.32, 0])
            chips.append(chip)
        band = Group(band_bg, band_title, *chips)

        def go(scene):
            for mob in (*cols, band):
                scene.play(mob.animate.scale(1.04), run_time=0.36)
                scene.play(mob.animate.scale(1 / 1.04), run_time=0.36)
        cine(self, p, headline("رابعاً: البدائل وشروط الانضمام",
                               size=56),
             [dividers, *cols, badge, band], motion=go)


class S82EcommerceSystem(Scene):
    """Bright Baghdad market; System No. 4 is giant type, the four
    covered areas are discs in a calm grid. No cream card, no fan
    of lines."""
    def construct(self):
        p = plate("s82_ecommerce_regulation_2025.jpg", darken=0.84, tint=0.27)
        system = VGroup(rtl_row(big("رقم", size=60, color=CREAM),
                                bignum("4", size=230, color=GOLD),
                                buff=0.28),
                        rtl_row(big("لسنة", size=50, color=CREAM),
                                bignum("2025", size=104, color=CREAM),
                                buff=0.24))
        system.arrange(DOWN, buff=0.3).move_to([3.9, -0.1, 0])
        # HeliumB fact fix: the regulation as narrated covers
        # licensing, consumer rights and customer data; the tax
        # mechanism is delegated and unpublished, so the fourth
        # disc is never a covered «الضرائب» area. helium14-C:
        # no red X (it read as exemption) -- a yellow ؟ badge
        # and a «غير واضحة» tag instead: آليات مو منشورة بوضوح.
        # F3: labels were 27-30pt on a bright market (حقوق
        # المستهلك unreadable). Every label now stands at 40pt
        # on the shared contrast plate; the ؟ badge sits wholly
        # outside the calculator disc (badge_clear).
        def _cover(label, color, pos, icon_name):
            disc = Circle(radius=0.82, fill_color=C.BG,
                          fill_opacity=0.82, stroke_color=color,
                          stroke_width=5).move_to(pos)
            ic = icon(icon_name, color, 0.98).move_to(pos)
            lab = big(label, size=38, color=CREAM)
            lab.move_to([pos[0], pos[1] - 1.32, 0])
            return Group(disc, ic, label_plate(lab, color,
                                               pad_x=0.22,
                                               pad_y=0.12)), disc
        covers, discs = [], []
        for label, color, pos, icn in (
                ("التراخيص", GREEN, [-0.55, 1.3, 0],
                 "patch-check-fill"),
                ("حقوق المستهلك", SKY, [-4.65, 1.3, 0],
                 "person-check-fill"),
                ("بيانات الزبائن", VIOLET, [-0.55, -1.5, 0],
                 "shield-lock-fill"),
                ("آلية الضريبة", GOLD, [-4.65, -1.5, 0],
                 "calculator-fill")):
            grp, disc = _cover(label, color, pos, icn)
            covers.append(grp)
            discs.append(disc)
        q_badge = Group(
            Circle(radius=0.36, fill_color=C.BG,
                   fill_opacity=0.96, stroke_color=GOLD, stroke_width=4),
            big("؟", size=62, color=GOLD))
        q_badge[1].move_to(q_badge[0].get_center())
        # badge left of the disc, clear of disc and calculator icon
        q_badge.move_to([discs[3].get_left()[0] - 0.18
                         - q_badge.width / 2, -0.82, 0])
        tag_t = big("غير واضحة", size=40, color=GOLD)
        tag_t.move_to([-4.65, -3.62, 0])
        tag = label_plate(tag_t, GOLD, pad_x=0.34, pad_y=0.14)
        covers[3] = Group(covers[3], q_badge, tag)

        def go(scene):
            scene.play(system.animate.scale(1.06), run_time=0.45)
            scene.play(system.animate.scale(1 / 1.06), run_time=0.45)
            pulse(*covers)(scene)
        head = headline("نظام التجارة الإلكترونية", size=62)
        cine(self, p, head, [system, *covers], motion=go)




class S83NoDisputeMechanism(Scene):
    """Merchant and buyer face each other across one X over the
    Kirkuk bazaar; بلا آلية حسم centred, no shield."""
    def construct(self):
        p = plate("s83_payment_dispute_gap.jpg", darken=0.6, tint=0.44)
        merchant = disc_node("تاجر", GOLD, [4.3, 0.65, 0], "shop-window",
                             size=50, r=1.0, icon_h=1.15)
        buyer = disc_node("مشتري", GOLD, [-4.3, 0.65, 0], "person-fill",
                          size=50, r=1.0, icon_h=1.15)
        cross = Group(glow((251, 113, 133), width=3.6, alpha=140)
                      .move_to([0.2, 0.65, 0]),
                      bignum("X", size=165, color=CORAL)
                      .move_to([0.2, 0.65, 0]))
        missing = big("آلية الحسم مو واضحة", size=62, color=CORAL)
        missing.move_to([0.2, -2.35, 0])

        def go(scene):
            scene.play(cross.animate.scale(1.18), run_time=0.4)
            scene.play(cross.animate.scale(1 / 1.18), run_time=0.4)
            scene.play(missing.animate.scale(1.08), run_time=0.4)
            scene.play(missing.animate.scale(1 / 1.08), run_time=0.4)
        cine(self, p, head_q("منو يحسم الخلاف؟", size=68),
             [merchant, cross, buyer, missing], motion=go)

class S84AiNeedsGround(Scene):
    """helium14-C: the script says «الذكاء الاصطناعي والابتكار
    مرتبطين بمراكز البيانات والسحابة», so that phrase is the
    main node -- a wide hub pill -- linked down to two big
    nodes, مراكز البيانات and السحابة. The old needs
    (بيانات / معالجة / كهرباء / تبريد) survive as one quiet
    chip row under them. Headline is only «مديرية الذكاء
    الاصطناعي». One accent (gold)."""
    def construct(self):
        p = plate("s84_ai_power_cooling_compute.jpg", darken=0.82, tint=0.28)
        # main node: AI + innovation, one wide hub pill
        hub_bg = RoundedRectangle(width=7.2, height=1.28,
                                  corner_radius=0.64,
                                  fill_color=C.BG,
                                  fill_opacity=0.90,
                                  stroke_color=GOLD, stroke_width=5)
        hub_bg.move_to([0.2, 1.72, 0])
        hub_txt = rtl_row(icon("lightbulb-fill", GOLD, 0.92),
                          big("الذكاء الاصطناعي والابتكار",
                              size=54, color=CREAM),
                          buff=0.34)
        fit(hub_txt, 6.7).move_to(hub_bg.get_center())
        hub = Group(glow((240, 180, 41), width=8.6, alpha=110)
                    .move_to([0.2, 1.72, 0]),
                    hub_bg, hub_txt)
        # two big linked nodes
        centres = disc_node("مراكز البيانات", GOLD, [3.45, -0.55, 0],
                            "hdd-stack-fill", size=46, r=1.02,
                            icon_h=1.18)
        cloud = disc_node("السحابة", GOLD, [-3.05, -0.55, 0],
                          "cloud-fill", size=46, r=1.02,
                          icon_h=1.18)
        links = VGroup(
            trim_link([2.1, 1.15, 0], [3.45, -0.55, 0], 0.15, 1.14,
                      GOLD, 0.8, 6),
            trim_link([-1.7, 1.15, 0], [-3.05, -0.55, 0], 0.15, 1.14,
                      GOLD, 0.8, 6))
        # quiet needs row, kept from the old shot
        need_specs = [("بيانات", "database-fill"),
                      ("معالجة", "cpu-fill"),
                      ("كهرباء", "lightning-charge-fill"),
                      ("تبريد", "snow")]
        needs = []
        for (lab, ic), x in zip(need_specs,
                                (4.95, 1.85, -1.25, -4.35)):
            chip_bg = RoundedRectangle(
                width=2.75, height=0.82, corner_radius=0.41,
                fill_color=C.BG, fill_opacity=0.85,
                stroke_color=GOLD, stroke_width=3,
                stroke_opacity=0.75)
            chip_bg.move_to([x, -2.95, 0])
            chip = rtl_row(icon(ic, GOLD, 0.52),
                           big(lab, size=40, color=CREAM), buff=0.26)
            fit(chip, 2.45).move_to(chip_bg.get_center())
            needs.append(Group(chip_bg, chip))

        def go(scene):
            scene.play(hub.animate.scale(1.05), run_time=0.4)
            scene.play(hub.animate.scale(1 / 1.05), run_time=0.4)
            pulse(centres, cloud)(scene)
        cine(self, p, headline("مديرية الذكاء الاصطناعي", size=64),
             [hub, links, centres, cloud, *needs], motion=go)


class S85WhoIsResponsible(Scene):
    """helium6-C: the empty middle is filled. The four
    authorities as narrated (الاقتصاد الرقمي، الاتصالات،
    البنك المركزي، الإعلام والاتصالات) stand in the four
    corners of the boardroom and four arrows cross diagonally
    through the centre toward a big ؟ disc over the head
    chair -- who leads is contested from every side."""
    def construct(self):
        p = plate("s85_four_authorities_mandate.jpg", darken=0.48, tint=0.5)
        centre = [0.2, -0.35, 0]
        halo = glow((240, 180, 41), width=5.5, alpha=120).move_to(centre)
        spots = [("الاقتصاد الرقمي", GOLD, [4.55, 1.7, 0]),
                 ("الاتصالات", TEAL, [-4.55, 1.7, 0]),
                 ("البنك المركزي", SKY, [4.55, -2.45, 0]),
                 ("الإعلام والاتصالات", CORAL, [-4.55, -2.45, 0])]
        pills, arrows = [], []
        for name, col, pos in spots:
            pill = RoundedRectangle(
                width=4.15, height=1.05, corner_radius=0.52,
                fill_color=C.BG, fill_opacity=0.85,
                stroke_color=col, stroke_width=4)
            pill.move_to(pos)
            lab = big(name, size=42, color=CREAM)
            fit(lab, 3.75).move_to(pos)
            pills.append(Group(pill, lab))
            # arrow from the pill's inner edge to just short of
            # the centre disc: the four diagonals cross there
            import numpy as np
            a = np.array(pos, dtype=float)
            c = np.array(centre, dtype=float)
            u = (c - a) / np.linalg.norm(c - a)
            start = a + u * 1.90
            end = c - u * 1.02
            arrows.append(Arrow(start, end, color=col,
                                stroke_width=8, buff=0,
                                stroke_opacity=0.92,
                                max_tip_length_to_length_ratio=0.16))
        qdisc = Group(
            Circle(radius=0.82, fill_color=C.BG, fill_opacity=0.92,
                   stroke_color=GOLD, stroke_width=6).move_to(centre),
            big("؟", size=112, color=GOLD).move_to(centre))

        def go(scene):
            scene.play(qdisc.animate.scale(1.15), run_time=0.45)
            scene.play(qdisc.animate.scale(1 / 1.15), run_time=0.45)
            for pill in pills:
                scene.play(pill.animate.scale(1.1), run_time=0.32)
                scene.play(pill.animate.scale(1 / 1.1), run_time=0.32)
        cine(self, p, head_q("منو يقود المنظومة الرقمية؟", size=64),
             [halo, *arrows, *pills, qdisc], motion=go)

class S86SameSlogan(Scene):
    """Two real photos facing each other: network cabling
    (الاتصالات, right) against the data-centre corridor
    (الاقتصاد الرقمي, left), no icons. One accent (gold).
    helium10-C: full name مركز بيانات بغداد الرقمي with its
    opening fact (افتتحه وزير الاتصالات مصطفى سند، الخميس
    5 تشرين الثاني 2026); the bright blue cables are
    dimmed/softened and both labels sit on dark backing so
    text contrast no longer fights the photo.
    helium11-C: Tier III is not in the script -- the pill now
    carries only the declared goal, هدف معلن: السيادة الرقمية."""
    def construct(self):
        p = split(A + "ethernet.jpg", A + "s86_digital_sovereignty_center.jpg",
                  darken=0.52, tint=0.38, blur=12)
        opened = rtl_row(big("افتتحه مصطفى سند ·", size=38,
                             color=CREAM),
                         bignum("5", size=44, color=CREAM),
                         big("تشرين الثاني", size=38, color=CREAM),
                         bignum("2026", size=44, color=CREAM),
                         buff=0.22)
        # helium13-A: balance the two boxes -- right text smaller
        # and less stacked, left lines spread to the same height,
        # both backs identical width and height.
        comms = VGroup(big("الاتصالات", size=56, color=CREAM),
                       big("مركز بيانات بغداد الرقمي", size=48,
                           color=GOLD),
                       opened)
        comms.arrange(DOWN, buff=0.28)
        fit(comms, 5.9).move_to([3.55, -1.28, 0])
        # F3: «...»؟ rendered the ؟ inside the quote -- the
        # headline already asks; the slogan stands as a quote.
        ministry = VGroup(big("الاقتصاد الرقمي", size=60, color=CREAM),
                          big("«تكامل مو تداخل»", size=56, color=GOLD))
        ministry.arrange(DOWN, buff=0.55)
        fit(ministry, 5.9).move_to([-3.55, -1.28, 0])
        backs = []
        back_h = max(comms.height, ministry.height) + 0.65
        for grp in (comms, ministry):
            back = RoundedRectangle(
                corner_radius=0.3, width=6.45,
                height=back_h, fill_color=C.SHADOW,
                fill_opacity=0.84, stroke_color=GOLD,
                stroke_width=3, stroke_opacity=0.65)
            back.move_to(grp.get_center())
            backs.append(back)
        # helium13-auditfix: boxes raised, strip lowered and a
        # step smaller -- it covered both box borders. The short
        # floating vertical line on the seam is deleted.
        tier_t = big("هدف معلن: السيادة الرقمية", size=46,
                     color=CREAM)
        tier_bg = RoundedRectangle(
            corner_radius=0.4, width=tier_t.width + 0.85,
            height=tier_t.height + 0.36, fill_color=C.SHADOW,
            fill_opacity=0.94, stroke_color=GOLD, stroke_width=4)
        tier_bg.move_to([0.2, -3.32, 0])
        tier_t.move_to(tier_bg.get_center())
        tier = Group(tier_bg, tier_t)

        def go(scene):
            scene.play(comms.animate.scale(1.06), run_time=0.4)
            scene.play(comms.animate.scale(1 / 1.06), run_time=0.4)
            scene.play(ministry.animate.scale(1.06), run_time=0.4)
            scene.play(ministry.animate.scale(1 / 1.06), run_time=0.4)
        cine(self, p, headline("السيادة الرقمية… منو يقود؟", size=66),
             [*backs, comms, ministry, tier], motion=go)
