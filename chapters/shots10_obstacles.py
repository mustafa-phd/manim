"""Chapter 10 (S77-S86) — digital obstacles, payment gateway fees & governance."""

from manim import (DOWN, LEFT, RIGHT, UP, Arrow, Circle, Dot, Group,
                   LaggedStart, Line, MoveAlongPath, Scene, Succession, VGroup)

from pipeline.arabic_text import pop_in, write_rtl
from pipeline.common import (CORAL, GOLD, GREEN, HEADLINE_MAX_WIDTH, SKY, TEAL,
                    VIOLET, bignum as badge_bignum, clamp_safe, divider, fit,
                    frame_3d_safe, headline, icon, institutional_plaque_3d,
                    label_plate, load_icon, orbital_network_3d, rtl_row,
                    status_chip)
from components.charts import rtl_bar
from components.shot_helpers import (ch08_plate as plate,
                                     cine_graph as _cine_graph,
                                     disc_node, head_q, link, plaque, pulse,
                                     shot_big as big, shot_bignum as bignum)
from pipeline.realmedia import bg, card, glow, split
from pipeline.theme import C, EASE, ensure_contrast

A = "ch08_10/"
CREAM = C.CREAM


def _lock_2d_hud(scene, *mobs):
    """Keep 2D background plates and Arabic HUD text flat/fixed-in-frame during 3D camera moves."""
    if not getattr(scene, "animate_mode", False):
        return
    prev = getattr(scene, "_shot_fixed_hud", ())
    if prev and hasattr(scene, "remove_fixed_in_frame_mobjects"):
        scene.remove_fixed_in_frame_mobjects(*prev)
    valid = [m for m in mobs if m is not None]
    scene._shot_fixed_hud = tuple(valid)
    if valid and hasattr(scene, "register_fixed_hud"):
        scene.register_fixed_hud(*valid)


def cine(scene, plate_mob, head, chunks, motion=None, cues=None, shot_prefix=None):
    """Wrap `cine_graph` and lock 2D plate + Arabic headline HUD flat in frame."""
    _cine_graph(scene, plate_mob, head, chunks, motion=motion, cues=cues, shot_prefix=shot_prefix)
    _lock_2d_hud(scene, plate_mob, head)


def _cue_word_timestamps(scene, text: str, cue_key: str, run_time: float):
    """Build per-word (start, end) windows from scene cue alignment when available."""
    cue_times = getattr(scene, "cue_times", None) or {}
    words = [w for w in str(text).split() if w]
    if not words or cue_key not in cue_times:
        return None
    span = max(0.35, float(run_time))
    weights = [max(1, len(w)) for w in words]
    total_w = float(sum(weights))
    windows, acc = [], 0.0
    for wt in weights:
        s0 = span * (acc / total_w)
        acc += wt
        s1 = span * (acc / total_w)
        windows.append((round(s0, 4), round(s1, 4)))
    return windows


def play_rehook_beat(
    scene,
    cue_key: str = "rehook.ch10_peak_payoff",
    text: str = "اختبار الحساب والقانون",
    accent: str = GOLD,
    icon_name: str = "check-circle-fill",
):
    """Clean single-icon 60-70% peak-payoff re-hook beat using word-aligned WriteRTL."""
    if not getattr(scene, "animate_mode", False):
        return None
    cue_times = getattr(scene, "cue_times", None) or {}
    if cue_key not in cue_times:
        return None
    rt = min(scene.dur(cue_key, cap=1.1), 1.1) if hasattr(scene, "dur") else 0.85
    rt = max(0.35, min(float(rt), 1.2))
    ic = icon(icon_name, accent, 0.50)
    lbl = fit(big(text, size=42, color=CREAM), 6.2)
    row = rtl_row(ic, lbl, buff=0.22)
    pill = label_plate(
        row, accent, pad_x=0.34, pad_y=0.16, fill=C.BG,
        opacity=0.94, radius=0.22, stroke_width=3,
    )
    pill.to_edge(DOWN, buff=0.42)
    clamp_safe(pill)
    pill.set_z_index(40)
    word_ts = _cue_word_timestamps(scene, text, cue_key, rt)
    scene.play(
        pop_in(pill[0], shift=UP * 0.14),
        pop_in(ic, shift=UP * 0.14),
        write_rtl(lbl, word_timestamps=word_ts, total_duration=rt),
        run_time=rt,
        rate_func=EASE.enter,
    )
    if hasattr(scene, "register_fixed_hud"):
        scene.register_fixed_hud(pill)
    return pill


def _pulse_group(mobs, scale=1.05, run_time=1.2):
    """Native LaggedStart pulse animation replacing sequential for-play loops."""
    return LaggedStart(
        *[Succession(
            m.animate.scale(scale),
            m.animate.scale(1.0 / scale),
        ) for m in mobs],
        lag_ratio=0.25,
        run_time=run_time,
    )


class S77AppBreaksDayOne(Scene):
    """Phone upload interrupted mid-way with stalled RTL progress bar and clean
    status chip overlay."""
    def construct(self):
        p = bg(A + "baghdad_arches_fix2.jpg", darken=0.62, tint=0.34,
               scrims=(("top", 0.9, 0.42), ("bottom", 0.9, 0.5),
                       ("right", 0.72, 0.62)))
        photo = card(A + "phone_upload_crop.jpg", width=4.25,
                     ratio=1.14, darken=0.86, tint=0.1,
                     rim=(251, 113, 133))
        halo = glow((251, 113, 133), 5.6, 80)
        ui_chip = status_chip(
            "جار الرفع · %31", accent=CORAL,
            icon_name="file-earmark-arrow-up-fill",
            size=34, pad_x=0.28, pad_y=0.14, max_width=2.8,
        ).rotate(-0.24)
        hero = Group(halo, photo, ui_chip)

        chip_inner = rtl_row(
            icon("file-earmark-arrow-up-fill", TEAL, 0.56),
            big("رفع مستمسكاتك", size=42, color=CREAM),
            buff=0.3,
        )
        fit(chip_inner, 4.8)
        chip = label_plate(
            chip_inner, TEAL, pad_x=0.34, pad_y=0.18, fill=C.BG,
            opacity=0.88, radius=0.42, stroke_width=3,
        )
        line = fit(big("تنقطع بنص الطريق", size=68, color=CORAL), 6.2)
        sub = fit(big("تعيد من الصفر", size=58, color=CREAM), 6.2)
        words = VGroup(line, sub).arrange(DOWN, buff=0.34, aligned_edge=RIGHT)
        progress = rtl_bar(0.31, width=5.4, height=0.34, color=CORAL)

        def _icon_word(name, color, word):
            return VGroup(
                icon(name, color, 0.80),
                big(word, size=38, color=CREAM),
            ).arrange(DOWN, buff=0.16)

        icons = rtl_row(
            _icon_word("wifi-off", TEAL, "انقطع"),
            _icon_word("arrow-counterclockwise", GOLD, "إعادة"),
            buff=1.4,
        )
        right_col = Group(chip, words, progress, icons).arrange(
            DOWN, buff=0.36, aligned_edge=RIGHT,
        )
        layout = Group(hero, right_col).arrange(RIGHT, buff=0.55)
        fit(layout, HEADLINE_MAX_WIDTH + 1.0)
        layout.to_edge(DOWN, buff=0.62)
        clamp_safe(layout)

        def go(scene):
            play_rehook_beat(scene, cue_key="rehook.ch10_peak_payoff")
            scene.play(
                Succession(
                    hero.animate.shift(RIGHT * 0.07),
                    hero.animate.shift(LEFT * 0.14),
                    hero.animate.shift(RIGHT * 0.07),
                ),
                run_time=0.45,
            )
            scene.play(words.animate.scale(1.06), run_time=0.4)
            scene.play(words.animate.scale(1 / 1.06), run_time=0.4)

        cine(self, p, headline("مو العقبة الوحيدة", size=60),
             [chip, words, progress, icons, hero], motion=go)


class S78ThreeObstacles(Scene):
    """Three core digital obstacles as 3D institutional plaques in RTL order."""
    def construct(self):
        p = plate("s78_internet_legacy_training.jpg", darken=0.72, tint=0.38)
        items = [
            ("إنترنت", "ضعيف", "router-fill"),
            ("أنظمة", "ما تترابط", "database-fill"),
            ("نقص", "تدريب", "person-fill-gear"),
        ]
        nodes = []
        for a, b, ic in items:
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
            nodes.append(plq)
        row = rtl_row(*nodes, buff=0.38)
        fit(row, HEADLINE_MAX_WIDTH + 0.6)
        row.to_edge(DOWN, buff=0.62)
        clamp_safe(row)
        cine(self, p, headline("ثلاث عقبات", size=72),
             [*nodes], motion=pulse(*nodes))


class S79ElectronicThenPaper(Scene):
    """Electronic submission returning to paper review with a bottom arrow."""
    def construct(self):
        p = plate("phone_paper_fix.jpg", darken=0.82, tint=0.24)
        electronic_t = fit(big("تقديم إلكتروني", size=50, color=CREAM), 5.2)
        electronic = label_plate(electronic_t, TEAL)
        electronic.to_corner(UP + RIGHT, buff=0.75).shift(DOWN * 1.15)
        clamp_safe(electronic)

        paper = fit(big("تعال راجع بالورق", size=56, color=CORAL), 5.6)
        paper.to_corner(DOWN + LEFT, buff=0.75).shift(UP * 0.72)
        clamp_safe(paper)

        path = Arrow(RIGHT * 5.0, LEFT * 5.0, color=CORAL,
                     stroke_width=8, buff=0,
                     max_tip_length_to_length_ratio=0.08)
        path.to_edge(DOWN, buff=0.45)
        clamp_safe(path)
        traveller = Dot(path.get_right(), radius=0.15, color=CREAM)

        def go(scene):
            scene.play(
                MoveAlongPath(traveller, Line(path.get_right(), path.get_left())),
                run_time=1.5,
            )

        cine(self, p, headline("من الهاتف… للورق", size=66),
             [electronic, path, paper, traveller], motion=go)


class S80GatewaysUnavailable(Scene):
    """Merchant vs Stripe/PayPal blocked by a coral X between 3D plaques."""
    def construct(self):
        p = plate("s80_global_payment_gateways.jpg", darken=0.92, tint=0.17)
        gateways = institutional_plaque_3d(
            title="سترايب وباي بال",
            subtitle="ما يدعمون بائعاً مقيماً بالعراق",
            icon_name="globe",
            width=4.65,
            height=2.65,
            depth=0.34,
            accent=VIOLET,
            body_color=C.SURFACE,
            title_size=46,
            subtitle_size=38,
            tilt_deg=(9, -10),
        )
        frame_3d_safe(gateways)
        cross = load_icon("x-circle-fill", pack="bootstrap", color=CORAL, height=0.88)
        merchant = institutional_plaque_3d(
            title="بائع مقيم بالعراق",
            subtitle="حسابه ما ينفتح",
            icon_name="shop-window",
            width=4.45,
            height=2.65,
            depth=0.34,
            accent=TEAL,
            body_color=C.SURFACE,
            title_size=44,
            subtitle_size=38,
            tilt_deg=(9, 10),
        )
        frame_3d_safe(merchant)
        top_row = rtl_row(gateways, cross, merchant, buff=0.36)
        fit(top_row, HEADLINE_MAX_WIDTH)
        top_row.to_edge(DOWN, buff=0.62)
        clamp_safe(top_row)
        cost = big("ربط صعب ومكلف", size=50, color=GOLD)
        cost.next_to(top_row, DOWN, buff=0.52)
        clamp_safe(cost)

        def go(scene):
            scene.play(cross.animate.scale(1.22), run_time=0.4)
            scene.play(cross.animate.scale(1 / 1.22), run_time=0.4)

        cine(self, p, None, [gateways, cross, merchant, cost], motion=go)


def _dinar(color=CREAM, size=34):
    """Currency word always placed visually left of its amount (RTL)."""
    return big("دينار", size=size, color=color)


def _lane(color, plan, deduction, remainder):
    """One plan lane of the international sale effect read RTL."""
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
        buff=0.24,
    )
    fit(row, HEADLINE_MAX_WIDTH)
    return label_plate(
        row, color, pad_x=0.32, pad_y=0.16, fill=C.BG,
        opacity=0.86, radius=0.42, stroke_width=3,
    )


def _cond_pill(width, color, name, value, rest, h=0.88):
    """Join/fee condition pill built on the canonical plaque helper."""
    bg_pill = plaque(width, h, color=color, fill=C.BG, opacity=0.82)
    parts = [big(name, size=46, color=CREAM)] if name else []
    if value:
        parts.append(bignum(value, size=58, color=color))
    parts.append(big(rest, size=46, color=CREAM))
    lab = rtl_row(*parts, buff=0.26)
    fit(lab, width - 0.56)
    return Group(bg_pill, lab)


def _layer_bar(right_x, y, width, color, label, value, h=0.62,
               unit="", approx=False, font_scale=0.82):
    """Fee layer bar using canonical plaque() with WCAG >= 4.5:1 dark ink."""
    ink = ensure_contrast(C.INK, color)
    parts = [big(label, size=40, color=ink)[0]]
    if approx:
        parts.append(big("حوالي", size=40, color=ink)[0])
    if value:
        parts.append(badge_bignum(value, size=46, color=ink, bg=color))
    if unit:
        parts.append(big(unit, size=40, color=ink)[0])
    txt = rtl_row(*parts, buff=0.3)
    if txt.width > width - 0.55:
        txt.scale_to_fit_width(width - 0.55)
    txt.scale(font_scale)
    bar_h = max(h, txt.height + 0.14)
    bar = plaque(width, bar_h, color=color, fill=color, opacity=0.92)
    bar.set_stroke(width=0)
    grp = Group(bar, txt)
    if right_x is not None and y is not None:
        grp.shift([right_x - width / 2, y, 0])
    return grp


def _pair_legend(size=38):
    """Legend for paired values: right = أساسية (gold), left = ربط (sky)."""
    return rtl_row(
        Dot(radius=0.11, color=GOLD),
        big("أساسية", size=size, color=GOLD),
        Dot(radius=0.11, color=SKY),
        big("ربط", size=size, color=SKY),
        buff=0.28,
    )


class S81CommissionCap(Scene):
    """Two-layer international fee equation: gateway + intermediary = total."""
    def construct(self):
        p = plate("s81_gateway_commission_cap.jpg", darken=0.52, tint=0.46)
        bar1 = _layer_bar(None, None, 9.0, CORAL, "أريبا · بوابة",
                          "200 + %3", h=0.84, font_scale=0.95, unit="دينار")
        bar2 = _layer_bar(None, None, 9.0, VIOLET,
                          "سويفت باي آي كيو · منصة وسيطة",
                          "%1.5 / %1", h=0.84, font_scale=0.95)
        bars = [bar1, bar2]

        def _op_disc(sym):
            return Group(
                Circle(radius=0.32, fill_color=C.BG, fill_opacity=0.92,
                       stroke_color=GOLD, stroke_width=3),
                bignum(sym, size=54, color=CREAM),
            )

        plus_op = _op_disc("+")
        eq_op = _op_disc("=")
        total_t = rtl_row(
            big("المجموع", size=50, color=CREAM),
            bignum("%4", size=76, color=GOLD),
            bignum("/", size=68, color=CREAM),
            bignum("%4.5", size=76, color=SKY),
            bignum("+", size=68, color=CORAL),
            bignum("200", size=76, color=CORAL),
            _dinar(CORAL, 38),
            buff=0.30,
        )
        if total_t.width > HEADLINE_MAX_WIDTH - 1.0:
            total_t.scale_to_fit_width(HEADLINE_MAX_WIDTH - 1.0)
        total = label_plate(total_t, GOLD, pad_x=0.38, pad_y=0.18)
        legend = _pair_legend(size=38)
        note = big("مثال منشور واحد، مو سقف", size=44, color=GOLD)

        stack = Group(bar1, plus_op, bar2, eq_op, total, legend, note).arrange(DOWN, buff=0.18)
        if stack.width > HEADLINE_MAX_WIDTH:
            stack.scale_to_fit_width(HEADLINE_MAX_WIDTH)
        if stack.height > 5.15:
            stack.scale_to_fit_height(5.15)
        stack.to_edge(DOWN, buff=0.45)
        clamp_safe(stack)

        def go(scene):
            scene.play(_pulse_group((*bars, total), scale=1.05))

        cine(self, p, headline("أولاً: الدولي · طبقتان", size=58),
             [*bars, plus_op, eq_op, total, legend, note], motion=go)


class S81bSaleEffect(Scene):
    """Effect on a 100,000 dinar international sale with fixed-cost pills."""
    def construct(self):
        p = plate("s81b_international_sale_fee.jpg", darken=0.58, tint=0.42)
        sale = rtl_row(
            big("بيع دولي", size=48, color=CREAM),
            bignum("100,000", size=86, color=CREAM),
            _dinar(CREAM, 36),
            buff=0.30,
        )
        fit(sale, 7.2)
        lanes = [
            _lane(GOLD, "أساسية", "4,200", "95,800"),
            _lane(SKY, "ربط", "4,700", "95,300"),
        ]
        before_t = big("قبل الاشتراكات والتأسيس", size=52, color=GOLD)
        before = label_plate(before_t, GOLD, pad_x=0.45, pad_y=0.16)
        pills = [
            _cond_pill(5.5, GOLD, "تأسيس", "300", "ألف مرة وحدة", h=0.96),
            _cond_pill(5.5, CORAL, "اشتراك أريبا", "25", "ألف شهريا دوليا", h=0.96),
        ]
        pills_row = Group(*reversed(pills)).arrange(RIGHT, buff=0.36)
        stack = Group(sale, *lanes, before, pills_row).arrange(DOWN, buff=0.32)
        fit(stack, HEADLINE_MAX_WIDTH + 0.6)
        stack.to_edge(DOWN, buff=0.62)
        clamp_safe(stack)

        def go(scene):
            scene.play(_pulse_group((*lanes, before, *pills), scale=1.05))

        cine(self, p, headline("أثرها على البيع", size=58),
             [sale, *lanes, before, *pills], motion=go)


class S81cPlanLimits(Scene):
    """Limits scale + third-plan ring above, unified threshold scale below."""
    def construct(self):
        p = plate("market_baghdad.jpg", darken=0.40, tint=0.48)
        limits_title = fit(big("حدود العملية الواحدة", size=42, color=CREAM), 5.4)
        limits_bar = rtl_bar(0.66, width=5.6, height=0.30, color=GOLD)
        mark_items = []
        for val, col, lab in (
            ("100", CREAM, "حد أدنى"),
            ("10,000", GOLD, "أساسية"),
            ("15,000", SKY, "ربط"),
        ):
            num_m = fit(bignum(val, size=54, color=col), 1.8)
            tick = Circle(
                radius=0.13, fill_color=C.INK, fill_opacity=1,
                stroke_color=ensure_contrast(CREAM, C.INK, large=True),
                stroke_width=3,
            )
            lab_m = fit(big(lab, size=42, color=CREAM if col == CREAM else col), 1.8)
            mark_items.append(Group(num_m, tick, lab_m).arrange(DOWN, buff=0.22))
        marks_row = Group(*reversed(mark_items)).arrange(RIGHT, buff=0.45)
        limits_zone = Group(limits_title, marks_row, limits_bar).arrange(DOWN, buff=0.24)

        plan_title = big("خطة ثالثة", size=46, color=VIOLET)
        ring = Circle(radius=0.94, fill_color=C.BG, fill_opacity=0.82,
                      stroke_color=VIOLET, stroke_width=5)
        plan_inner = VGroup(
            fit(bignum("25,000", size=72, color=VIOLET), 1.45),
            fit(big("شهرياً", size=36, color=CREAM), 1.25),
        ).arrange(DOWN, buff=0.14)
        plan = Group(ring, plan_inner)
        note_t = rtl_row(
            big("رسم نسبي", size=42, color=CREAM),
            bignum("%0", size=54, color=VIOLET),
            big("· غير اشتراك أريبا", size=42, color=CREAM),
            buff=0.22,
        )
        fit(note_t, 5.2)
        note = label_plate(note_t, VIOLET, pad_x=0.32, pad_y=0.14)
        plan_zone = Group(plan_title, plan, note).arrange(DOWN, buff=0.24)

        top_row = Group(plan_zone, limits_zone).arrange(RIGHT, buff=0.72)

        cheaper_title = fit(big("أرخص فوق مبيعات شهر:", size=42, color=CREAM), 5.2)
        asasi_lab = rtl_row(
            big("أساسية", size=40, color=GOLD),
            bignum("2.5", size=52, color=GOLD),
            big("مليون دينار", size=38, color=GOLD),
            buff=0.22,
        )
        fit(asasi_lab, 4.4)
        scale_head = rtl_row(cheaper_title, asasi_lab, buff=0.85)
        scale = rtl_bar(1.7 / 2.5, width=HEADLINE_MAX_WIDTH - 0.4, height=0.48,
                        color=SKY, track_color=GOLD)
        rabt_lab = rtl_row(
            big("ربط حوالي", size=40, color=SKY),
            bignum("1.7", size=52, color=SKY),
            big("مليون دينار", size=38, color=SKY),
            buff=0.22,
        )
        fit(rabt_lab, 5.0)
        bottom_zone = Group(scale_head, scale, rabt_lab).arrange(DOWN, buff=0.24)

        layout = Group(top_row, bottom_zone).arrange(DOWN, buff=0.45)
        fit(layout, HEADLINE_MAX_WIDTH + 0.4)
        layout.to_edge(DOWN, buff=0.62)
        clamp_safe(layout)
        traveller = Dot(limits_bar.get_right(), radius=0.14, color=CREAM)

        def go(scene):
            scene.play(
                MoveAlongPath(traveller, Line(limits_bar.get_right(), limits_bar.get_left())),
                run_time=1.4,
            )
            scene.play(_pulse_group((plan, scale), scale=1.04))

        cine(self, p, headline("حدود الرسم وخطة ثالثة", size=56),
             [limits_title, limits_bar, *mark_items,
              plan_title, plan, note, cheaper_title, asasi_lab,
              scale, rabt_lab, traveller],
             motion=go)


class S81dLocal(Scene):
    """Local 100,000 dinar sale deduction and gateway fee bar."""
    def construct(self):
        p = plate("s81d_local_card_sale.jpg", darken=0.52, tint=0.42)
        sale = rtl_row(
            big("بيع محلي", size=54, color=CREAM),
            bignum("100,000", size=100, color=CREAM),
            _dinar(CREAM, 38),
            buff=0.32,
        )
        fit(sale, 8.0)
        ded = rtl_row(
            big("خصم", size=56, color=CREAM),
            bignum("2,100", size=124, color=GOLD),
            bignum("/", size=104, color=CREAM),
            bignum("2,600", size=124, color=SKY),
            _dinar(CREAM, 38),
            buff=0.30,
        )
        fit(ded, HEADLINE_MAX_WIDTH)
        legend = _pair_legend(size=36)
        bar = _layer_bar(None, None, 7.5, CORAL, "أريبا",
                         "100 + %1", h=0.84, font_scale=0.95, unit="دينار")
        note = fit(big("الخصم ويا رسم المنصة", size=52, color=CREAM), 8.0)

        stack = Group(sale, ded, legend, bar, note).arrange(DOWN, buff=0.34)
        fit(stack, HEADLINE_MAX_WIDTH)
        stack.to_edge(DOWN, buff=0.62)
        clamp_safe(stack)

        def go(scene):
            scene.play(_pulse_group((ded, bar, note), scale=1.06))

        cine(self, p, headline("ثانياً: المحلي", size=60),
             [sale, ded, legend, bar, note], motion=go)


class S81d2Small(Scene):
    """Small ticket (< 5,000 dinar) fee comparison strip and 200 dinar hero."""
    def construct(self):
        p = plate("s81d2_small_ticket_fee.jpg", darken=0.58, tint=0.38)
        sale_lab = rtl_row(
            big("بيع جوه", size=42, color=CREAM),
            bignum("5,000", size=56, color=CREAM),
            _dinar(CREAM, 38),
            buff=0.26,
        )
        fit(sale_lab, 4.9)
        fee_lab = rtl_row(
            big("رسومها", size=42, color=CORAL),
            bignum("200", size=56, color=CORAL),
            buff=0.26,
        )
        fit(fee_lab, 3.6)
        strip_labels = rtl_row(fee_lab, sale_lab, buff=1.8)
        strip_bar = rtl_bar(200 / 5000, width=HEADLINE_MAX_WIDTH - 0.4, height=0.50, color=CORAL)
        strip = Group(strip_labels, strip_bar).arrange(DOWN, buff=0.18)

        fee = rtl_row(
            big("رسوم", size=60, color=CREAM),
            bignum("200", size=165, color=CORAL),
            _dinar(CORAL, 44),
            buff=0.36,
        )
        fit(fee, 8.4)
        over_t = rtl_row(
            big("أكثر من", size=44, color=CREAM),
            bignum("%4", size=68, color=CORAL),
            big("قبل الاشتراك", size=44, color=CREAM),
            buff=0.28,
        )
        fit(over_t, 6.4)
        over = label_plate(
            over_t, CORAL, pad_x=0.45, pad_y=0.17, fill=C.BG,
            opacity=0.85, radius=0.45, stroke_width=3,
        )
        chips = [
            _cond_pill(5.5, CORAL, "أريبا", "100", "سعر خاص، مو صيغة", h=0.96),
            _cond_pill(5.5, VIOLET, "منصة", "100", "حدها الأدنى بالخطتين النسبيتين", h=0.96),
        ]
        chips_row = Group(*reversed(chips)).arrange(RIGHT, buff=0.36)
        layers = big("طبقتان، مو وحدة", size=54, color=CORAL)

        stack = Group(strip, fee, over, chips_row, layers).arrange(DOWN, buff=0.26)
        fit(stack, HEADLINE_MAX_WIDTH + 0.4)
        stack.to_edge(DOWN, buff=0.62)
        clamp_safe(stack)

        def go(scene):
            scene.play(_pulse_group((strip, fee, over, *chips, layers), scale=1.05))

        cine(self, p, headline("ثالثاً: الصغيرة", size=60),
             [strip, fee, over, *chips, layers], motion=go)


class S81eAlternatives(Scene):
    """Three open comparison columns (دفع / القاصة / أريبا) over a summary band."""
    def construct(self):
        p = plate("s81e_merchant_alternatives.jpg", darken=0.42, tint=0.48)
        cols = []
        specs = [
            (GOLD, "دفع", "daf", "محل ثابت أو زيارة", "shop-window"),
            (TEAL, "القاصة", "qas", "وثيقة أو موقع أو تطبيق", "file-earmark-text-fill"),
            (CORAL, "أريبا", "ar", "موقع بسياسة إرجاع وإلغاء", "arrow-return-left"),
        ]
        for col, name, key, cond, ic in specs:
            name_m = big(name, size=48, color=col)
            rule = divider(color=col, width=3.1, stroke_width=6, opacity=0.95)
            if key == "daf":
                hero = fit(bignum("225 + %2.5", size=72, color=GOLD), 3.4)
                sub = big("دولياً", size=38, color=CREAM)
            elif key == "qas":
                hero = fit(rtl_row(
                    bignum("%0", size=72, color=TEAL),
                    bignum("+", size=54, color=CORAL),
                    big("رسم منصة", size=40, color=CORAL),
                    buff=0.22,
                ), 3.4)
                sub = fit(rtl_row(
                    big("عمولة بوابة فقط · محلياً جوّه", size=32, color=CREAM),
                    bignum("5,000", size=40, color=TEAL),
                    buff=0.18,
                ), 3.6)
            else:
                hero = big("شرط فقط", size=52, color=CREAM)
                sub = fit(big("ذُكرت رسومها سابقاً", size=36, color=CORAL), 3.4)
            disc_grp = Group(
                Circle(radius=0.42, fill_color=C.BG, fill_opacity=0.85,
                       stroke_color=col, stroke_width=3),
                icon(ic, col, 0.54),
            )
            cond_m = fit(big(cond, size=36, color=CREAM), 3.6)
            cols.append(Group(name_m, rule, hero, sub, disc_grp, cond_m).arrange(DOWN, buff=0.20))

        div_col = ensure_contrast(C.BORDER, C.BG, large=True)
        vdiv1 = link([0, 1.8, 0], [0, -1.8, 0], div_col, 0.85, 3)
        vdiv2 = link([0, 1.8, 0], [0, -1.8, 0], div_col, 0.85, 3)
        cols_row = Group(cols[2], vdiv2, cols[1], vdiv1, cols[0]).arrange(RIGHT, buff=0.26)
        dividers = VGroup(vdiv1, vdiv2)

        badge_t = big("أمثلة شروط مختلفة", size=30, color=GOLD)
        badge = label_plate(
            badge_t, GOLD, pad_x=0.38, pad_y=0.08, fill=C.BG,
            opacity=0.96, radius=0.32, stroke_width=3,
        )

        band_title = fit(rtl_row(
            big("شنو يعني هذا لصاحب المشروع", size=36, color=GOLD),
            big("؟", size=52, color=GOLD),
            buff=0.18,
        ), 8.2)
        chips = [
            fit(rtl_row(icon(ic, col, 0.48), big(txt, size=36, color=col), buff=0.22), 3.2)
            for ic, col, txt in (
                ("diagram-3-fill", CORAL, "طبقتان"),
                ("receipt", CREAM, "رسم منصة فوق البوابة"),
                ("arrow-left-right", GOLD, "بنفس المقارنة"),
            )
        ]
        chips_row = Group(*reversed(chips)).arrange(RIGHT, buff=0.55)
        band_inner = Group(band_title, chips_row).arrange(DOWN, buff=0.22)
        band = label_plate(
            band_inner, GOLD, pad_x=0.55, pad_y=0.22, fill=C.BG,
            opacity=0.88, radius=0.32, stroke_width=3,
        )

        stack = Group(cols_row, badge, band).arrange(DOWN, buff=0.22)
        fit(stack, HEADLINE_MAX_WIDTH + 0.6)
        stack.to_edge(DOWN, buff=0.62)
        clamp_safe(stack)

        def go(scene):
            scene.play(_pulse_group((*cols, band), scale=1.04))

        cine(self, p, headline("رابعاً: البدائل وشروط الانضمام", size=56),
             [dividers, *cols, badge, band], motion=go)


class S82EcommerceSystem(Scene):
    """System No. 4 of 2025 paired with a relational 2x2 grid of covered areas."""
    def construct(self):
        p = plate("s82_ecommerce_regulation_2025.jpg", darken=0.84, tint=0.27)
        system = VGroup(
            rtl_row(big("رقم", size=60, color=CREAM),
                    bignum("4", size=220, color=GOLD), buff=0.28),
            rtl_row(big("لسنة", size=50, color=CREAM),
                    bignum("2025", size=104, color=CREAM), buff=0.24),
        ).arrange(DOWN, buff=0.3)

        def _cover(label, color, icon_name):
            disc = Circle(radius=0.80, fill_color=C.BG, fill_opacity=0.82,
                          stroke_color=color, stroke_width=5)
            ic = icon(icon_name, color, 0.94)
            head_disc = Group(disc, ic)
            lab = label_plate(big(label, size=38, color=CREAM), color, pad_x=0.22, pad_y=0.12)
            return Group(head_disc, lab).arrange(DOWN, buff=0.24), disc

        specs = [
            ("التراخيص", GREEN, "patch-check-fill"),
            ("حقوق المستهلك", SKY, "person-check-fill"),
            ("بيانات الزبائن", VIOLET, "shield-lock-fill"),
            ("آلية الضريبة", GOLD, "calculator-fill"),
        ]
        covers, discs = [], []
        for label, color, icn in specs:
            grp, disc = _cover(label, color, icn)
            covers.append(grp)
            discs.append(disc)

        q_badge = Group(
            Circle(radius=0.34, fill_color=C.BG, fill_opacity=0.96,
                   stroke_color=GOLD, stroke_width=4),
            big("؟", size=58, color=GOLD),
        )
        q_badge.next_to(discs[3], LEFT, buff=0.16).align_to(discs[3], UP)
        tag = label_plate(big("غير واضحة", size=38, color=GOLD), GOLD, pad_x=0.30, pad_y=0.12)
        tag.next_to(covers[3], DOWN, buff=0.16)
        covers[3] = Group(covers[3], q_badge, tag)

        grid = Group(covers[1], covers[0], covers[3], covers[2]).arrange_in_grid(
            rows=2, cols=2, buff=(0.65, 0.35),
        )
        layout = Group(grid, system).arrange(RIGHT, buff=0.75)
        fit(layout, HEADLINE_MAX_WIDTH + 0.8)
        layout.to_edge(DOWN, buff=0.62)
        clamp_safe(layout)

        def go(scene):
            scene.play(system.animate.scale(1.06), run_time=0.45)
            scene.play(system.animate.scale(1 / 1.06), run_time=0.45)
            pulse(*covers)(scene)

        cine(self, p, headline("نظام التجارة الإلكترونية", size=62),
             [system, *covers], motion=go)


class S83NoDisputeMechanism(Scene):
    """Merchant and buyer facing each other across one coral X."""
    def construct(self):
        p = plate("s83_payment_dispute_gap.jpg", darken=0.6, tint=0.44)
        merchant = disc_node("تاجر", GOLD, [0, 0, 0], "shop-window",
                             size=50, r=1.0, icon_h=1.15)
        buyer = disc_node("مشتري", GOLD, [0, 0, 0], "person-fill",
                          size=50, r=1.0, icon_h=1.15)
        cross = Group(
            glow((251, 113, 133), width=3.4, alpha=140),
            bignum("X", size=160, color=CORAL),
        )
        top_row = Group(buyer, cross, merchant).arrange(RIGHT, buff=1.15)
        missing = big("آلية الحسم مو واضحة", size=62, color=CORAL)
        layout = Group(top_row, missing).arrange(DOWN, buff=0.65)
        fit(layout, HEADLINE_MAX_WIDTH + 0.6)
        layout.to_edge(DOWN, buff=0.62)
        clamp_safe(layout)

        def go(scene):
            scene.play(cross.animate.scale(1.18), run_time=0.4)
            scene.play(cross.animate.scale(1 / 1.18), run_time=0.4)
            scene.play(missing.animate.scale(1.08), run_time=0.4)
            scene.play(missing.animate.scale(1 / 1.08), run_time=0.4)

        cine(self, p, head_q("منو يحسم الخلاف؟", size=68),
             [merchant, cross, buyer, missing], motion=go)


class S84AiNeedsGround(Scene):
    """3D orbital AI infrastructure network paired with a 3D summary plaque."""
    def construct(self):
        p = plate("s84_ai_power_cooling_compute.jpg", darken=0.82, tint=0.28)
        net_3d = orbital_network_3d(
            "الذكاء",
            ["مراكز البيانات", "السحابة", "الكهرباء", "التبريد"],
            orbit_radius=2.55,
            center_radius=0.48,
            node_radius=0.25,
            center_color=GOLD,
            node_colors=[TEAL, SKY, GOLD, VIOLET],
            center_icon="cpu-fill",
            node_icons=["hdd-stack-fill", "cloud-fill", "lightning-charge-fill", "snow"],
            ring_tilt_deg=20.0,
            label_size=34,
        )
        frame_3d_safe(net_3d)
        net_3d.scale_to_fit_height(3.65)

        summary = institutional_plaque_3d(
            title="بيانات · معالجة · كهرباء · تبريد",
            width=8.8,
            height=0.95,
            depth=0.22,
            accent=GOLD,
            body_color=C.SURFACE,
            title_size=38,
            tilt_deg=(6, 0),
        )
        frame_3d_safe(summary)
        stack = Group(net_3d, summary).arrange(DOWN, buff=0.32)
        stack.to_edge(DOWN, buff=0.62)
        clamp_safe(stack)

        def go(scene):
            scene.play(net_3d.hub.animate.scale(1.08), run_time=0.4)
            scene.play(net_3d.hub.animate.scale(1 / 1.08), run_time=0.4)
            scene.play(summary.animate.scale(1.04), run_time=0.4)
            scene.play(summary.animate.scale(1 / 1.04), run_time=0.4)

        cine(self, p, headline("مديرية الذكاء الاصطناعي", size=64),
             [net_3d.orbit_ring, net_3d.connectors, net_3d.hub,
              net_3d.nodes, net_3d.icons, net_3d.labels, summary], motion=go)


class S85WhoIsResponsible(Scene):
    """Four authorities contest digital governance around a 3D orbital hub."""
    def construct(self):
        p = plate("s85_four_authorities_mandate.jpg", darken=0.48, tint=0.5)
        net_3d = orbital_network_3d(
            "منو يقود؟",
            ["الاقتصاد الرقمي", "الاتصالات", "البنك المركزي", "الإعلام والاتصالات"],
            orbit_radius=2.25,
            center_radius=0.55,
            node_radius=0.28,
            center_color=GOLD,
            node_colors=[GOLD, TEAL, SKY, CORAL],
            center_icon="question-circle-fill",
            node_icons=["landmark", "broadcast", "bank", "diagram-3-fill"],
            ring_tilt_deg=26.0,
            label_size=38,
        )
        frame_3d_safe(net_3d)
        net_3d.scale_to_fit_height(4.85).shift(DOWN * 0.35)
        clamp_safe(net_3d)

        def go(scene):
            scene.play(net_3d.hub.animate.scale(1.12), run_time=0.45)
            scene.play(net_3d.hub.animate.scale(1 / 1.12), run_time=0.45)

        cine(self, p, head_q("منو يقود المنظومة الرقمية؟", size=64),
             [net_3d.orbit_ring, net_3d.connectors, net_3d.hub,
              net_3d.nodes, net_3d.icons, net_3d.labels], motion=go)


class S86SameSlogan(Scene):
    """Two-ministry 3D plaque comparison over split data-centre plate."""
    def construct(self):
        p = split(A + "ethernet.jpg", A + "s86_digital_sovereignty_center.jpg",
                  darken=0.52, tint=0.38, blur=12)
        comms = institutional_plaque_3d(
            title="الاتصالات",
            subtitle="مركز بيانات بغداد الرقمي · 5 تشرين الثاني 2026",
            icon_name="hdd-stack-fill",
            width=4.85,
            height=2.85,
            depth=0.34,
            accent=SKY,
            body_color=C.SURFACE,
            title_size=48,
            subtitle_size=38,
            tilt_deg=(9, -10),
        )
        frame_3d_safe(comms)
        ministry = institutional_plaque_3d(
            title="الاقتصاد الرقمي",
            subtitle="«تكامل مو تداخل»",
            icon_name="landmark",
            width=4.85,
            height=2.85,
            depth=0.34,
            accent=GOLD,
            body_color=C.SURFACE,
            title_size=48,
            subtitle_size=42,
            tilt_deg=(9, 10),
        )
        frame_3d_safe(ministry)
        pair = rtl_row(comms, ministry, buff=0.52)
        fit(pair, HEADLINE_MAX_WIDTH)
        pair.to_edge(DOWN, buff=0.62)
        clamp_safe(pair)

        tier_t = big("هدف معلن: السيادة الرقمية", size=44, color=CREAM)
        tier = label_plate(
            tier_t, GOLD, pad_x=0.39, pad_y=0.17, fill=C.SHADOW,
            opacity=0.94, radius=0.40, stroke_width=4,
        )
        tier.next_to(pair, DOWN, buff=0.42)
        clamp_safe(tier)

        def go(scene):
            scene.play(comms.animate.scale(1.05), run_time=0.4)
            scene.play(comms.animate.scale(1 / 1.05), run_time=0.4)
            scene.play(ministry.animate.scale(1.05), run_time=0.4)
            scene.play(ministry.animate.scale(1 / 1.05), run_time=0.4)

        cine(self, p, headline("السيادة الرقمية… منو يقود؟", size=66),
             [comms, ministry, tier], motion=go)
