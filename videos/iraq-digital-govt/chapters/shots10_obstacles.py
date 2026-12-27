"""Chapter 10 (S77-S86) — digital obstacles, payment gateway fees & governance."""

from functools import partial

from manim import (DOWN, LEFT, RIGHT, UP, Arrow, Circle, Dot, Group,
                   LaggedStart, Line, MoveAlongPath, Scene, Succession, VGroup)

from chapters._helpers import (CAPTION_SAFE_BOTTOM_BUFF,
                               cine_graph_hud as cine, pct_value as pct_num,
                               portrait_pair_uniform)
from pipeline.common import (CORAL, GOLD, GREEN, HEADLINE_MAX_WIDTH, SKY, TEAL,
                             VIOLET, clamp_safe, divider, fit, frame_3d_safe,
                             headline, icon, institutional_plaque_3d,
                             load_icon, orbital_network_3d, rtl_row)
from components.charts import rtl_bar
from components.shot_helpers import (ch08_plate as plate,
                                     disc_node, head_q, link,
                                     play_rehook_beat as _play_rehook_beat,
                                     pulse, shot_big as big,
                                     shot_bignum as bignum)
from pipeline.realmedia import bg, card, glow, split
from components.tokens import C, ensure_contrast

A = "ch08_10/"
CREAM = C.CREAM

play_rehook_beat = partial(
    _play_rehook_beat,
    cue_key="rehook.ch10_peak_payoff",
    text="اختبار الحساب والقانون",
    accent=GOLD,
    icon_name="check-circle-fill",
    bottom_buff=1.55,
)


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
    """Phone upload interrupted mid-way with stalled RTL progress bar (box-free text)."""
    def construct(self):
        p = bg(A + "baghdad_arches_fix2.jpg", darken=0.56, tint=0.36,
               scrims=(("top", 0.90, 0.42), ("bottom", 0.92, 0.52),
                       ("right", 0.78, 0.62)))
        photo = card(A + "phone_upload_crop.jpg", width=4.0,
                     ratio=1.10, darken=0.86, tint=0.1,
                     rim=(251, 113, 133))
        halo = glow((251, 113, 133), 5.2, 80)
        hero = Group(halo, photo)

        line = fit(big("تنقطع بنص الطريق", size=64, color=CORAL), 5.8)
        sub = fit(big("تعيد من الصفر", size=54, color=CREAM), 5.8)
        words = VGroup(line, sub).arrange(DOWN, buff=0.26, aligned_edge=RIGHT)
        pct_row = rtl_row(pct_num("31", size=48, color=CORAL),
                          big("رفع المستمسكات", size=40, color=TEAL), buff=0.24)
        progress = rtl_bar(0.31, width=5.2, height=0.32, color=CORAL)

        def _icon_word(name, color, word):
            return VGroup(
                icon(name, color, 0.72),
                big(word, size=38, color=CREAM),
            ).arrange(DOWN, buff=0.14)

        icons = rtl_row(
            _icon_word("wifi-off", TEAL, "انقطع"),
            _icon_word("arrow-counterclockwise", GOLD, "إعادة"),
            buff=1.4,
        )
        right_col = Group(words, pct_row, progress, icons).arrange(
            DOWN, buff=0.26, aligned_edge=RIGHT,
        )
        layout = Group(hero, right_col).arrange(RIGHT, buff=0.60)
        fit(layout, HEADLINE_MAX_WIDTH)
        if layout.height > 4.55:
            layout.scale_to_fit_height(4.55)
        layout.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF)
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
             [words, pct_row, progress, icons, hero], motion=go)


class S78ThreeObstacles(Scene):
    """Three core digital obstacles as 3D institutional plaques in RTL order."""
    def construct(self):
        p = plate("s78_internet_legacy_training.jpg", darken=0.68, tint=0.40)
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
                width=3.25,
                height=2.65,
                depth=0.34,
                accent=GOLD,
                body_color=C.SURFACE,
                title_size=44,
                subtitle_size=40,
                tilt_deg=(10, -10),
            )
            frame_3d_safe(plq)
            nodes.append(plq)
        row = rtl_row(*nodes, buff=0.36)
        fit(row, HEADLINE_MAX_WIDTH)
        if row.height > 4.55:
            row.scale_to_fit_height(4.55)
        row.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF)
        clamp_safe(row)
        cine(self, p, headline("ثلاث عقبات", size=72),
             [*nodes], motion=pulse(*nodes))


class S79ElectronicThenPaper(Scene):
    """Box-free electronic submission returning to paper review with a bottom arrow."""
    def construct(self):
        p = plate("phone_paper_fix.jpg", darken=0.72, tint=0.28)
        electronic = fit(big("تقديم إلكتروني", size=56, color=TEAL), 5.0)
        paper = fit(big("تعال راجع بالورق", size=56, color=CORAL), 5.2)
        labels = Group(paper, electronic).arrange(RIGHT, buff=1.2)
        fit(labels, HEADLINE_MAX_WIDTH)

        path = Arrow(RIGHT * 4.8, LEFT * 4.8, color=CORAL,
                     stroke_width=8, buff=0,
                     max_tip_length_to_length_ratio=0.08)
        layout = Group(labels, path).arrange(DOWN, buff=0.65)
        layout.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF + 0.35)
        clamp_safe(layout)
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
        p = plate("s80_global_payment_gateways.jpg", darken=0.82, tint=0.22)
        gateways = institutional_plaque_3d(
            title="سترايب وباي بال",
            subtitle="ما تدعم العراق",
            icon_name="globe",
            width=4.45,
            height=2.45,
            depth=0.34,
            accent=VIOLET,
            body_color=C.SURFACE,
            title_size=44,
            subtitle_size=38,
            tilt_deg=(9, -10),
        )
        frame_3d_safe(gateways)
        cross = load_icon("x-circle-fill", pack="bootstrap", color=CORAL, height=0.86)
        merchant = institutional_plaque_3d(
            title="بائع بالعراق",
            subtitle="حسابه ما ينفتح",
            icon_name="shop-window",
            width=4.25,
            height=2.45,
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
        cost = big("ربط صعب ومكلف", size=50, color=GOLD)
        layout = Group(top_row, cost).arrange(DOWN, buff=0.45)
        if layout.height > 4.65:
            layout.scale_to_fit_height(4.65)
        layout.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF + 0.20)
        clamp_safe(layout)

        def go(scene):
            scene.play(cross.animate.scale(1.22), run_time=0.4)
            scene.play(cross.animate.scale(1 / 1.22), run_time=0.4)

        cine(self, p, None, [gateways, cross, merchant, cost], motion=go)


def _dinar(color=CREAM, size=38):
    """Currency word always placed visually left of its amount (RTL)."""
    return big("دينار", size=size, color=color)


def _lane(color, plan, deduction, remainder):
    """Box-free plan lane of the international sale effect read RTL."""
    row = rtl_row(
        big(plan, size=50, color=color),
        bignum("←", size=44, color=color),
        big("خصم", size=42, color=CREAM),
        bignum(deduction, size=68, color=color),
        bignum("←", size=44, color=color),
        big("يبقى", size=42, color=CREAM),
        bignum(remainder, size=68, color=color),
        _dinar(color, 38),
        buff=0.22,
    )
    return fit(row, HEADLINE_MAX_WIDTH)


def _fee_row(color, label, value, unit=""):
    """Box-free fee equation row directly over dark-scrimmed background."""
    parts = [big(label, size=44, color=color)]
    if value:
        parts.append(bignum(value, size=56, color=CREAM))
    if unit:
        parts.append(big(unit, size=40, color=color))
    return fit(rtl_row(*parts, buff=0.28), HEADLINE_MAX_WIDTH - 0.6)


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
    """Box-free two-layer international fee equation: gateway + intermediary = total."""
    def construct(self):
        p = plate("s81_gateway_commission_cap.jpg", darken=0.44, tint=0.48)
        row1 = _fee_row(CORAL, "أريبا · بوابة:", "200 + %3", unit="دينار")
        row2 = _fee_row(VIOLET, "منصة وسيطة:", "%1.5 / %1")
        bars = [row1, row2]

        plus_op = bignum("+", size=56, color=GOLD)
        eq_op = bignum("=", size=56, color=GOLD)
        total = fit(
            rtl_row(
                big("المجموع", size=50, color=CREAM),
                pct_num("4", size=78, color=GOLD),
                bignum("/", size=68, color=CREAM),
                pct_num("4.5", size=78, color=SKY),
                bignum("+", size=64, color=CORAL),
                bignum("200", size=74, color=CORAL),
                _dinar(CORAL, 38),
                buff=0.28,
            ),
            HEADLINE_MAX_WIDTH,
        )
        legend = _pair_legend(size=38)

        stack = Group(row1, plus_op, row2, eq_op, total, legend).arrange(DOWN, buff=0.16)
        if stack.width > HEADLINE_MAX_WIDTH:
            stack.scale_to_fit_width(HEADLINE_MAX_WIDTH)
        if stack.height > 4.65:
            stack.scale_to_fit_height(4.65)
        stack.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF)
        clamp_safe(stack)

        def go(scene):
            scene.play(_pulse_group((*bars, total), scale=1.05))

        cine(self, p, headline("الدولي · طبقتان", size=60),
             [*bars, plus_op, eq_op, total, legend], motion=go)


class S81bSaleEffect(Scene):
    """Box-free effect on a 100,000 dinar international sale with fixed-cost summary."""
    def construct(self):
        p = plate("s81b_international_sale_fee.jpg", darken=0.48, tint=0.46)
        sale = fit(
            rtl_row(
                big("بيع دولي", size=48, color=CREAM),
                bignum("100,000", size=84, color=CREAM),
                _dinar(CREAM, 38),
                buff=0.28,
            ),
            7.4,
        )
        lanes = [
            _lane(GOLD, "أساسية", "4,200", "95,800"),
            _lane(SKY, "ربط", "4,700", "95,300"),
        ]
        before = big("قبل الاشتراكات والتأسيس", size=44, color=GOLD)
        fixed_row = fit(
            rtl_row(
                big("تأسيس", size=42, color=CREAM),
                bignum("300", size=54, color=GOLD),
                big("ألف  ·  اشتراك", size=42, color=CREAM),
                bignum("25", size=54, color=CORAL),
                big("ألف شهرياً", size=42, color=CREAM),
                buff=0.20,
            ),
            HEADLINE_MAX_WIDTH,
        )
        stack = Group(sale, *lanes, before, fixed_row).arrange(DOWN, buff=0.30)
        fit(stack, HEADLINE_MAX_WIDTH)
        if stack.height > 4.60:
            stack.scale_to_fit_height(4.60)
        stack.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF)
        clamp_safe(stack)

        def go(scene):
            scene.play(_pulse_group((*lanes, before, fixed_row), scale=1.05))

        cine(self, p, headline("أثرها على البيع", size=58),
             [sale, *lanes, before, fixed_row], motion=go)


class S81cPlanLimits(Scene):
    """Box-free limits scale + third-plan ring above, unified threshold scale below."""
    def construct(self):
        p = plate("market_baghdad.jpg", darken=0.38, tint=0.48)
        limits_title = fit(big("حدود العملية", size=42, color=CREAM), 5.0)
        limits_bar = rtl_bar(0.66, width=5.4, height=0.28, color=GOLD)
        mark_items = []
        for val, col, lab in (
            ("100", CREAM, "أدنى"),
            ("10,000", GOLD, "أساسية"),
            ("15,000", SKY, "ربط"),
        ):
            num_m = fit(bignum(val, size=50, color=col), 1.7)
            tick = Circle(
                radius=0.12, fill_color=C.INK, fill_opacity=1,
                stroke_color=ensure_contrast(CREAM, C.INK, large=True),
                stroke_width=3,
            )
            lab_m = fit(big(lab, size=38, color=CREAM if col == CREAM else col), 1.7)
            mark_items.append(Group(num_m, tick, lab_m).arrange(DOWN, buff=0.18))
        marks_row = Group(*reversed(mark_items)).arrange(RIGHT, buff=0.42)
        limits_zone = Group(limits_title, marks_row, limits_bar).arrange(DOWN, buff=0.20)

        plan_title = big("خطة ثالثة", size=44, color=VIOLET)
        ring = Circle(radius=0.88, fill_color=C.BG, fill_opacity=0.82,
                      stroke_color=VIOLET, stroke_width=5)
        plan_inner = VGroup(
            fit(bignum("25,000", size=68, color=VIOLET), 1.40),
            fit(big("شهرياً", size=38, color=CREAM), 1.30),
        ).arrange(DOWN, buff=0.12)
        plan = Group(ring, plan_inner)
        note = fit(
            rtl_row(big("رسم نسبي", size=40, color=CREAM),
                    pct_num("0", size=50, color=VIOLET), buff=0.20),
            4.2,
        )
        plan_zone = Group(plan_title, plan, note).arrange(DOWN, buff=0.18)

        top_row = Group(plan_zone, limits_zone).arrange(RIGHT, buff=0.72)

        asasi_lab = fit(
            rtl_row(big("أساسية فوق", size=38, color=GOLD),
                    bignum("2.5", size=48, color=GOLD),
                    big("مليون", size=38, color=GOLD), buff=0.18),
            4.4,
        )
        rabt_lab = fit(
            rtl_row(big("ربط فوق", size=38, color=SKY),
                    bignum("1.7", size=48, color=SKY),
                    big("مليون", size=38, color=SKY), buff=0.18),
            4.4,
        )
        scale_head = rtl_row(asasi_lab, rabt_lab, buff=1.10)
        scale = rtl_bar(1.7 / 2.5, width=HEADLINE_MAX_WIDTH - 0.6, height=0.42,
                        color=SKY, track_color=GOLD)
        bottom_zone = Group(scale_head, scale).arrange(DOWN, buff=0.20)

        layout = Group(top_row, bottom_zone).arrange(DOWN, buff=0.34)
        fit(layout, HEADLINE_MAX_WIDTH)
        if layout.height > 4.60:
            layout.scale_to_fit_height(4.60)
        layout.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF)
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
              plan_title, plan, note, asasi_lab,
              scale, rabt_lab, traveller],
             motion=go)


class S81dLocal(Scene):
    """Box-free local 100,000 dinar sale deduction and gateway fee."""
    def construct(self):
        p = plate("s81d_local_card_sale.jpg", darken=0.46, tint=0.44)
        sale = fit(
            rtl_row(
                big("بيع محلي", size=54, color=CREAM),
                bignum("100,000", size=96, color=CREAM),
                _dinar(CREAM, 38),
                buff=0.30,
            ),
            8.0,
        )
        ded = fit(
            rtl_row(
                big("خصم", size=54, color=CREAM),
                bignum("2,100", size=120, color=GOLD),
                bignum("/", size=100, color=CREAM),
                bignum("2,600", size=120, color=SKY),
                _dinar(CREAM, 38),
                buff=0.28,
            ),
            HEADLINE_MAX_WIDTH,
        )
        legend = _pair_legend(size=38)
        bar = _fee_row(CORAL, "أريبا:", "100 + %1", unit="دينار")

        stack = Group(sale, ded, legend, bar).arrange(DOWN, buff=0.36)
        fit(stack, HEADLINE_MAX_WIDTH)
        if stack.height > 4.60:
            stack.scale_to_fit_height(4.60)
        stack.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF)
        clamp_safe(stack)

        def go(scene):
            scene.play(_pulse_group((ded, bar), scale=1.06))

        cine(self, p, headline("ثانياً: المحلي", size=60),
             [sale, ded, legend, bar], motion=go)


class S81d2Small(Scene):
    """Box-free small ticket (< 5,000 dinar) fee comparison strip and 200 dinar hero."""
    def construct(self):
        p = plate("s81d2_small_ticket_fee.jpg", darken=0.50, tint=0.42)
        sale_lab = fit(
            rtl_row(big("جوه", size=42, color=CREAM),
                    bignum("5,000", size=54, color=CREAM),
                    _dinar(CREAM, 38), buff=0.22),
            4.6,
        )
        fee_lab = fit(
            rtl_row(big("رسومها", size=42, color=CORAL),
                    bignum("200", size=54, color=CORAL), buff=0.22),
            3.4,
        )
        strip_labels = rtl_row(fee_lab, sale_lab, buff=1.8)
        strip_bar = rtl_bar(200 / 5000, width=HEADLINE_MAX_WIDTH - 0.6, height=0.44, color=CORAL)
        strip = Group(strip_labels, strip_bar).arrange(DOWN, buff=0.16)

        fee = fit(
            rtl_row(big("رسوم", size=58, color=CREAM),
                    bignum("200", size=155, color=CORAL),
                    _dinar(CORAL, 44), buff=0.34),
            8.2,
        )
        over = fit(
            rtl_row(big("أكثر من", size=44, color=CREAM),
                    pct_num("4", size=66, color=CORAL), buff=0.26),
            5.6,
        )
        breakdown = fit(
            rtl_row(big("أريبا", size=42, color=CORAL),
                    bignum("100", size=52, color=CORAL),
                    big("·  منصة", size=42, color=VIOLET),
                    bignum("100", size=52, color=VIOLET), buff=0.22),
            8.2,
        )
        layers = big("طبقتان، مو وحدة", size=50, color=CORAL)

        stack = Group(strip, fee, over, breakdown, layers).arrange(DOWN, buff=0.22)
        fit(stack, HEADLINE_MAX_WIDTH)
        if stack.height > 4.60:
            stack.scale_to_fit_height(4.60)
        stack.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF)
        clamp_safe(stack)

        def go(scene):
            scene.play(_pulse_group((strip, fee, over, layers), scale=1.05))

        cine(self, p, headline("ثالثاً: الصغيرة", size=60),
             [strip, fee, over, breakdown, layers], motion=go)


class S81eAlternatives(Scene):
    """Box-free three open comparison columns (دفع / القاصة / أريبا)."""
    def construct(self):
        p = plate("s81e_merchant_alternatives.jpg", darken=0.38, tint=0.50)
        cols = []
        specs = [
            (GOLD, "دفع", "daf", "محل ثابت", "shop-window"),
            (TEAL, "القاصة", "qas", "موقع أو تطبيق", "file-earmark-text-fill"),
            (CORAL, "أريبا", "ar", "سياسة إرجاع", "arrow-return-left"),
        ]
        for col, name, key, cond, ic in specs:
            name_m = big(name, size=48, color=col)
            rule = divider(color=col, width=2.8, stroke_width=6, opacity=0.95)
            if key == "daf":
                hero = fit(rtl_row(
                    pct_num("2.5", size=68, color=GOLD),
                    bignum("+", size=52, color=GOLD),
                    bignum("225", size=68, color=GOLD),
                    buff=0.16,
                ), 3.2)
                sub = big("دولياً", size=38, color=CREAM)
            elif key == "qas":
                hero = fit(rtl_row(
                    pct_num("0", size=68, color=TEAL),
                    bignum("+", size=50, color=CORAL),
                    big("رسم منصة", size=38, color=CORAL),
                    buff=0.18,
                ), 3.2)
                sub = big("عمولة بوابة فقط", size=38, color=CREAM)
            else:
                hero = big("شرط فقط", size=48, color=CREAM)
                sub = big("رسومها سابقة", size=38, color=CORAL)
            disc_grp = Group(
                Circle(radius=0.40, fill_color=C.BG, fill_opacity=0.85,
                       stroke_color=col, stroke_width=3),
                icon(ic, col, 0.50),
            )
            cond_m = fit(big(cond, size=38, color=CREAM), 3.2)
            cols.append(Group(name_m, rule, hero, sub, disc_grp, cond_m).arrange(DOWN, buff=0.18))

        div_col = ensure_contrast(C.BORDER, C.BG, large=True)
        vdiv1 = link([0, 1.7, 0], [0, -1.7, 0], div_col, 0.85, 3)
        vdiv2 = link([0, 1.7, 0], [0, -1.7, 0], div_col, 0.85, 3)
        cols_row = Group(cols[2], vdiv2, cols[1], vdiv1, cols[0]).arrange(RIGHT, buff=0.28)
        dividers = VGroup(vdiv1, vdiv2)

        summary = fit(big("طبقتان: رسم منصة فوق البوابة", size=46, color=GOLD), 9.0)
        stack = Group(cols_row, summary).arrange(DOWN, buff=0.34)
        fit(stack, HEADLINE_MAX_WIDTH)
        if stack.height > 4.60:
            stack.scale_to_fit_height(4.60)
        stack.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF)
        clamp_safe(stack)

        def go(scene):
            scene.play(_pulse_group((*cols, summary), scale=1.04))

        cine(self, p, headline("البدائل والشروط", size=60),
             [dividers, *cols, summary], motion=go)


class S82EcommerceSystem(Scene):
    """Box-free System No. 4 of 2025 paired with a relational 2x2 grid of covered areas."""
    def construct(self):
        p = plate("s82_ecommerce_regulation_2025.jpg", darken=0.76, tint=0.32)
        system = VGroup(
            rtl_row(big("رقم", size=58, color=CREAM),
                    bignum("4", size=210, color=GOLD), buff=0.26),
            rtl_row(big("لسنة", size=48, color=CREAM),
                    bignum("2025", size=100, color=CREAM), buff=0.22),
        ).arrange(DOWN, buff=0.26)

        def _cover(label, color, icon_name):
            disc = Circle(radius=0.74, fill_color=C.BG, fill_opacity=0.82,
                          stroke_color=color, stroke_width=5)
            ic = icon(icon_name, color, 0.86)
            head_disc = Group(disc, ic)
            lab = big(label, size=40, color=CREAM)
            return Group(head_disc, lab).arrange(DOWN, buff=0.20), disc

        specs = [
            ("التراخيص", GREEN, "patch-check-fill"),
            ("حقوق المستهلك", SKY, "person-check-fill"),
            ("بيانات الزبائن", VIOLET, "shield-lock-fill"),
            ("آلية الضريبة؟", GOLD, "calculator-fill"),
        ]
        covers, discs = [], []
        for label, color, icn in specs:
            grp, disc = _cover(label, color, icn)
            covers.append(grp)
            discs.append(disc)

        q_badge = Group(
            Circle(radius=0.32, fill_color=C.BG, fill_opacity=0.96,
                   stroke_color=GOLD, stroke_width=4),
            big("؟", size=54, color=GOLD),
        )
        q_badge.next_to(discs[3], LEFT, buff=0.14).align_to(discs[3], UP)
        covers[3] = Group(covers[3], q_badge)

        grid = Group(covers[1], covers[0], covers[3], covers[2]).arrange_in_grid(
            rows=2, cols=2, buff=(0.65, 0.34),
        )
        layout = Group(grid, system).arrange(RIGHT, buff=0.75)
        fit(layout, HEADLINE_MAX_WIDTH)
        if layout.height > 4.60:
            layout.scale_to_fit_height(4.60)
        layout.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF)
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
        p = plate("s83_payment_dispute_gap.jpg", darken=0.55, tint=0.44)
        merchant = disc_node("تاجر", GOLD, [0, 0, 0], "shop-window",
                             size=50, r=0.95, icon_h=1.10)
        buyer = disc_node("مشتري", GOLD, [0, 0, 0], "person-fill",
                          size=50, r=0.95, icon_h=1.10)
        cross = Group(
            glow((251, 113, 133), width=3.4, alpha=140),
            bignum("X", size=155, color=CORAL),
        )
        top_row = Group(buyer, cross, merchant).arrange(RIGHT, buff=1.15)
        missing = big("آلية الحسم مو واضحة", size=60, color=CORAL)
        layout = Group(top_row, missing).arrange(DOWN, buff=0.55)
        fit(layout, HEADLINE_MAX_WIDTH)
        if layout.height > 4.55:
            layout.scale_to_fit_height(4.55)
        layout.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF)
        clamp_safe(layout)

        def go(scene):
            scene.play(cross.animate.scale(1.18), run_time=0.4)
            scene.play(cross.animate.scale(1 / 1.18), run_time=0.4)
            scene.play(missing.animate.scale(1.08), run_time=0.4)
            scene.play(missing.animate.scale(1 / 1.08), run_time=0.4)

        cine(self, p, head_q("منو يحسم الخلاف؟", size=68),
             [merchant, cross, buyer, missing], motion=go)


class S84AiNeedsGround(Scene):
    """3D orbital AI infrastructure network (zero redundant summary box)."""
    def construct(self):
        p = plate("s84_ai_power_cooling_compute.jpg", darken=0.76, tint=0.30)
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
            label_size=38,
        )
        frame_3d_safe(net_3d)
        net_3d.scale_to_fit_height(4.45)
        net_3d.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF)
        clamp_safe(net_3d)

        def go(scene):
            scene.play(net_3d.hub.animate.scale(1.08), run_time=0.4)
            scene.play(net_3d.hub.animate.scale(1 / 1.08), run_time=0.4)

        cine(self, p, headline("مديرية الذكاء الاصطناعي", size=64),
             [net_3d.orbit_ring, net_3d.connectors, net_3d.hub,
              net_3d.nodes, net_3d.icons, net_3d.labels], motion=go)


class S85WhoIsResponsible(Scene):
    """Four authorities contest digital governance around a 3D orbital hub."""
    def construct(self):
        p = plate("s85_four_authorities_mandate.jpg", darken=0.48, tint=0.50)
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
        net_3d.scale_to_fit_height(4.50)
        net_3d.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF)
        clamp_safe(net_3d)

        def go(scene):
            scene.play(net_3d.hub.animate.scale(1.12), run_time=0.45)
            scene.play(net_3d.hub.animate.scale(1 / 1.12), run_time=0.45)

        cine(self, p, head_q("منو يقود المنظومة؟", size=64),
             [net_3d.orbit_ring, net_3d.connectors, net_3d.hub,
              net_3d.nodes, net_3d.icons, net_3d.labels], motion=go)


class S86SameSlogan(Scene):
    """Two-ministry 3D plaque comparison with uniform-dimension minister portraits (zero extra box)."""
    def construct(self):
        p = split(A + "ethernet.jpg", A + "s86_digital_sovereignty_center.jpg",
                  darken=0.50, tint=0.40, blur=12)
        sanad_p, darraji_p = portrait_pair_uniform(
            ["مصطفى سند.png", "محمد صاحب الدراجي.png"],
            width=1.95,
            height=2.35,
            border=GOLD,
            border_width=10,
        )
        comms = institutional_plaque_3d(
            title="الاتصالات · مصطفى سند",
            subtitle="مركز بيانات بغداد",
            icon_name="hdd-stack-fill",
            width=4.75,
            height=2.05,
            depth=0.30,
            accent=SKY,
            body_color=C.SURFACE,
            title_size=42,
            subtitle_size=38,
            tilt_deg=(9, -10),
        )
        frame_3d_safe(comms)
        ministry = institutional_plaque_3d(
            title="الاقتصاد الرقمي · الدراجي",
            subtitle="«تكامل مو تداخل»",
            icon_name="landmark",
            width=4.75,
            height=2.05,
            depth=0.30,
            accent=GOLD,
            body_color=C.SURFACE,
            title_size=42,
            subtitle_size=40,
            tilt_deg=(9, 10),
        )
        frame_3d_safe(ministry)
        comms_col = Group(sanad_p, comms).arrange(DOWN, buff=0.18)
        ministry_col = Group(darraji_p, ministry).arrange(DOWN, buff=0.18)
        pair = Group(ministry_col, comms_col).arrange(RIGHT, buff=0.55)
        fit(pair, HEADLINE_MAX_WIDTH)
        if pair.height > 4.65:
            pair.scale_to_fit_height(4.65)
        pair.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF)
        clamp_safe(pair)

        def go(scene):
            scene.play(comms.animate.scale(1.05), run_time=0.4)
            scene.play(comms.animate.scale(1 / 1.05), run_time=0.4)
            scene.play(ministry.animate.scale(1.05), run_time=0.4)
            scene.play(ministry.animate.scale(1 / 1.05), run_time=0.4)

        cine(self, p, headline("السيادة الرقمية… منو يقود؟", size=64),
             [sanad_p, comms, darraji_p, ministry], motion=go)
