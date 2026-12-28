"""Chapter 10 (S77-S86) — digital obstacles, payment gateway fees & governance.

Wave 30F ground-up studio RTL rebuild with English tech/brand terms (`Stripe`,
`PayPal`, `Areeba`, `SwiftPay IQ`, `WooCommerce`, `Shopify`), standardized `%`
via `ar_numeric_expr`, explicit zoomed bar scale axis on S81, `card_row` height
equalization, and exact 2:3 side-by-side portraits on S86.
"""
from __future__ import annotations

from functools import partial

from manim import DOWN, RIGHT, UP, Group, Wiggle

from chapters._helpers import (
    bar_chart_rtl,
    ch08_plate as plate,
    cine_graph_hud as cine,
    comparison_columns,
    framed_portrait_clean,
    glass_card,
    kpi_badge,
    progress_bar_rtl,
    rtl_grid,
    rtl_row,
)
from components import ShotScene
from components.arabic import ar, ar_numeric_expr, ar_paragraph
from components.badges import divider, ensure_contrast, icon_badge, label_plate
from components.cards import CARD_DEFAULT_PAD_Y, CARD_DEFAULT_TOP_PAD, _build_card_shell, card_row
from components.icons import paired_icon_height
from components.realmedia import bg, card, enforce_uniform_portrait_dimensions
from components.shot_helpers import (
    _pulse_seq,
    play_rehook_beat as _play_rehook_beat,
    pulse,
    shot_big as big,
)
from components.tokens import C, MIN_FONT_SIZE, alpha_composite_hex, safe_ui_opacity, ui_color
from pipeline.common import CORAL, GOLD, GREEN, SKY, TEAL, VIOLET

A = "ch08_10/"


def _latin_title_glass_card(
    title: str,
    body: str,
    *,
    accent: str = CORAL,
    icon_name: str = "shield-lock-fill",
    width: float = 3.65,
    min_height: float = 2.25,
    title_size: int = 40,
    body_size: int = 38,
    opacity: float = 0.72,
):
    """Glass card with an English/Latin single-line title (`allow_latin=True`) compatible with `card_row`."""
    fill = C.SURFACE_CARD
    radius = 0.22
    eff_bg = alpha_composite_hex(fill, C.BG, opacity)
    safe_accent = ui_color(accent, eff_bg)
    fg_title = ensure_contrast(C.CREAM, eff_bg)
    fg_body = ensure_contrast(C.TEXT_SOFT, eff_bg)
    right_pad, left_pad = 0.48, 0.34
    max_inner = max(2.2, float(width) - right_pad - left_pad)

    t_mob = ar(str(title), size=max(MIN_FONT_SIZE, int(title_size)), color=fg_title, allow_latin=True)
    ic_dim = paired_icon_height(t_mob, min_height=0.54, max_height=min(1.20, max_inner * 0.34))
    ic = icon_badge(icon_name, safe_accent, size=ic_dim, shape="rounded", bg=eff_bg)
    title_row = rtl_row(ic, t_mob, buff=0.22)
    rule = divider(
        color=safe_accent,
        width=min(2.1, max_inner * 0.50),
        stroke_width=2.6,
        opacity=safe_ui_opacity(safe_accent, eff_bg, 0.80),
        bg=eff_bg,
    )
    b_mob = ar_paragraph(
        str(body),
        max_width=max_inner,
        size=max(MIN_FONT_SIZE, int(body_size)),
        color=fg_body,
        line_buff=0.12,
        aligned_edge=RIGHT,
        max_lines=4,
    )
    content = Group(title_row, rule, b_mob).arrange(DOWN, buff=0.14, aligned_edge=RIGHT)
    w = max(float(width), float(content.width) + right_pad + left_pad)
    h = max(float(min_height), float(content.height) + max(0.56, CARD_DEFAULT_PAD_Y))
    border_op = safe_ui_opacity(C.BORDER, eff_bg, 0.55)
    shell = _build_card_shell(
        w, h, radius, fill, opacity, safe_accent,
        bevel=False, depth_3d=False, accent_bar="right",
        stroke_color=C.BORDER, stroke_width=1.6, stroke_opacity=border_op,
    )
    shell_rect = getattr(shell, "bg", shell)
    content.align_to(shell_rect, RIGHT)
    content.align_to(shell_rect, UP)

    c_mob = Group(shell, content)
    c_mob.shell = shell
    c_mob.content = content
    c_mob.icon_mob = ic
    c_mob.title_mob = t_mob
    c_mob._glass_spec = {
        "kind": "glass",
        "width": w,
        "height": h,
        "radius": radius,
        "fill": fill,
        "opacity": opacity,
        "accent": safe_accent,
        "bevel": False,
        "depth_3d": False,
        "accent_bar": "right",
        "stroke_color": C.BORDER,
        "stroke_width": 1.6,
        "stroke_opacity": border_op,
        "border_op": border_op,
        "right_pad": right_pad,
        "left_pad": left_pad,
        "top_pad": CARD_DEFAULT_TOP_PAD,
        "is_right": True,
        "content_align": "top",
        "max_height": None,
    }
    return c_mob

play_rehook_beat = partial(
    _play_rehook_beat,
    cue_key="rehook.ch10_peak_payoff",
    text="اختبار الحساب والقانون",
    accent=GOLD,
    icon_name="check-circle-fill",
    bottom_buff=1.55,
)


class S77AppBreaksDayOne(ShotScene):
    """Phone upload interrupted mid-way with stalled RTL progress bar + Ch10 peak payoff re-hook."""

    def construct(self):
        p = bg(
            A + "baghdad_arches_fix2.jpg",
            darken=0.52,
            tint=0.40,
            scrims=(("top", 0.90, 0.42), ("bottom", 0.92, 0.52)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "معاملتك تنقطع بنص الطريق",
            accent=CORAL,
            title_size=46,
        )
        info = glass_card(
            "انقطاع مفاجئ",
            body="ترفع مستمسكاتك وينقطع الاتصال",
            accent=CORAL,
            icon_name="wifi-off",
            width=6.80,
            min_height=1.55,
            title_size=38,
            body_size=38,
            content_align="top",
        )
        pbar = progress_bar_rtl(
            "توقّف الرفع",
            0.31,
            value_text="31%",
            is_percent=True,
            color=CORAL,
            width=6.80,
            height=0.22,
            label_size=38,
        )
        right_col = Group(info, pbar).arrange(DOWN, buff=0.18, aligned_edge=RIGHT)
        photo = card(
            A + "phone_upload_crop.jpg",
            width=3.05,
            ratio=1.00,
            darken=0.88,
            tint=0.08,
            rim=(251, 113, 133),
        )
        grid.split(right_col, photo, buff=0.40, header_mob=hdr, gap=0.18)

        def go(scene):
            play_rehook_beat(scene, cue_key="rehook.ch10_peak_payoff")
            scene.play(
                Wiggle(photo, scale_value=1.03, rotation_angle=0.025, n_wiggles=3),
                run_time=0.45,
            )

        cine(self, p, None, [hdr, info, pbar, photo], motion=go)


class S78ThreeObstacles(ShotScene):
    """Three core digital obstacles in height-equalized RTL glass cards."""

    def construct(self):
        p = plate("s78_internet_legacy_training.jpg", darken=0.44, tint=0.46)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "ثلاث عقبات على الأرض",
            accent=GOLD,
            title_size=48,
        )
        cards = [
            glass_card(
                "الإنترنت",
                body="اتصال ضعيف متقطع ومكلف",
                accent=CORAL,
                icon_name="router-fill",
                width=3.55,
                min_height=2.35,
                title_size=38,
                body_size=38,
                content_align="top",
            ),
            glass_card(
                "الأنظمة",
                body="دوائر منفصلة غير مترابطة",
                accent=SKY,
                icon_name="database-fill",
                width=3.55,
                min_height=2.35,
                title_size=38,
                body_size=38,
                content_align="top",
            ),
            glass_card(
                "التدريب",
                body="موظف غير مدرّب تقنياً",
                accent=GOLD,
                icon_name="person-fill-gear",
                width=3.55,
                min_height=2.35,
                title_size=38,
                body_size=38,
                content_align="top",
            ),
        ]
        row = card_row(cards, buff=0.14, aligned_edge=UP, rtl=True)
        grid.place_in_body(row, header_mob=hdr, gap=0.22)
        cine(self, p, None, [hdr, row], motion=pulse(*cards))


class S79ElectronicThenPaper(ShotScene):
    """Electronic submission returning to paper review in crisp RTL comparison columns."""

    def construct(self):
        p = plate("phone_paper_fix.jpg", darken=0.50, tint=0.38)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "من الموبايل… ترجع للورق",
            accent=CORAL,
            title_size=46,
        )
        right_col = glass_card(
            "إلكتروني أولاً",
            body="رفع المستمسكات بالموبايل",
            accent=TEAL,
            icon_name="phone-fill",
            width=5.45,
            min_height=2.30,
            title_size=38,
            body_size=38,
            content_align="top",
        )
        left_col = glass_card(
            "ورقي بالنهاية",
            body="الرجوع للورق والازدواجية",
            accent=CORAL,
            icon_name="file-earmark-text-fill",
            width=5.45,
            min_height=2.30,
            title_size=38,
            body_size=38,
            content_align="top",
        )
        comp = card_row([right_col, left_col], buff=0.28, aligned_edge=UP, rtl=True)
        grid.place_in_body(comp, header_mob=hdr, gap=0.22)

        def go(scene):
            scene.play(_pulse_seq((right_col, left_col), scale=1.04))

        cine(self, p, None, [hdr, right_col, left_col], motion=go)


class S80GatewaysUnavailable(ShotScene):
    """Global payment gateways (`Stripe`, `PayPal` in English) unavailable in Iraq vs local licensed gateways."""

    def construct(self):
        p = plate("s80_global_payment_gateways.jpg", darken=0.50, tint=0.38)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "بوابات الدفع العالمية مغلقة",
            accent=CORAL,
            title_size=46,
        )
        stripe_txt = ar("Stripe", size=38, color=VIOLET, allow_latin=True)
        paypal_txt = ar("PayPal", size=38, color=SKY, allow_latin=True)
        brands = rtl_row(
            label_plate(
                rtl_row(
                    icon_badge("credit-card-fill", VIOLET, size=paired_icon_height(stripe_txt, min_height=0.52, max_height=0.68)),
                    stripe_txt,
                    buff=0.18,
                ),
                color=VIOLET,
                pad_x=0.30,
                pad_y=0.14,
            ),
            label_plate(
                rtl_row(
                    icon_badge("globe2", SKY, size=paired_icon_height(paypal_txt, min_height=0.52, max_height=0.68)),
                    paypal_txt,
                    buff=0.18,
                ),
                color=SKY,
                pad_x=0.30,
                pad_y=0.14,
            ),
            buff=0.32,
        )
        comp = card_row(
            [
                glass_card(
                    "العالمية",
                    body="غير مدعومة بالعراق",
                    accent=VIOLET,
                    icon_name="globe2",
                    width=5.15,
                    min_height=1.75,
                    title_size=38,
                    body_size=38,
                    opacity=0.82,
                    content_align="top",
                ),
                glass_card(
                    "المحلية",
                    body="تعمل بعمولة بيع",
                    accent=TEAL,
                    icon_name="shop-window",
                    width=5.15,
                    min_height=1.75,
                    title_size=38,
                    body_size=38,
                    opacity=0.82,
                    content_align="top",
                ),
            ],
            buff=0.24,
            aligned_edge=UP,
            rtl=True,
        )
        body = Group(brands, comp).arrange(DOWN, buff=0.24, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.20)

        def go(scene):
            scene.play(_pulse_seq((brands, *comp.cards), scale=1.04))

        cine(self, p, None, [hdr, brands, comp], motion=go)


class S81CommissionCap(ShotScene):
    """Two-layer international fee breakdown (`Areeba` + `SwiftPay IQ`) with standardized `%` & zoomed scale axis."""

    def construct(self):
        p = plate("s81_gateway_commission_cap.jpg", darken=0.34, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الدولي · طبقتان من الرسوم",
            accent=GOLD,
            title_size=48,
        )
        en_tag = ar("Areeba + SwiftPay IQ", size=38, color=GOLD, allow_latin=True)
        en_chip = label_plate(en_tag, color=GOLD, pad_x=0.24, pad_y=0.08)
        breakdown = glass_card(
            "طبقتا الرسم",
            body=f"البوابة {ar_numeric_expr('3%')} + المنصة {ar_numeric_expr('1%')}–{ar_numeric_expr('1.5%')}",
            accent=CORAL,
            icon_name="credit-card-fill",
            width=5.55,
            min_height=1.85,
            title_size=38,
            body_size=38,
            opacity=0.82,
            content_align="top",
        )
        right_col = Group(en_chip, breakdown).arrange(DOWN, buff=0.14, aligned_edge=RIGHT)
        chart = bar_chart_rtl(
            [
                ("البوابة فقط", 3.0, "3%", CORAL),
                ("الأساسية", 4.0, "4%", GOLD),
                ("خطة الربط", 4.5, "4.5%", SKY),
            ],
            max_value=5.0,
            width=4.75,
            bar_height=0.20,
            row_buff=0.12,
            label_size=38,
            is_percent=True,
            show_scale_axis=True,
        )
        grid.split(right_col, chart, buff=0.30, header_mob=hdr, gap=0.16)

        def go(scene):
            scene.play(_pulse_seq((breakdown, *chart.rows), scale=1.04))

        cine(self, p, None, [hdr, en_chip, breakdown, chart], motion=go)


class S81bSaleEffect(ShotScene):
    """Effect of two-layer fees on a 100,000 IQD international sale + fixed merchant costs."""

    def construct(self):
        p = plate("s81b_international_sale_fee.jpg", darken=0.48, tint=0.46)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "أثر الرسوم على 100,000 دينار",
            accent=GOLD,
            title_size=48,
        )
        kpis = card_row(
            [
                kpi_badge(
                    "4,200 دينار",
                    "الأساسية",
                    unit="يبقى 95,800",
                    accent=GOLD,
                    icon_name="cash-coin",
                    value_size=44,
                    label_size=38,
                    width=5.15,
                    opacity=0.82,
                ),
                kpi_badge(
                    "4,700 دينار",
                    "خطة الربط",
                    unit="يبقى 95,300",
                    accent=SKY,
                    icon_name="cash-stack",
                    value_size=44,
                    label_size=38,
                    width=5.15,
                    opacity=0.82,
                ),
            ],
            buff=0.28,
            aligned_edge=UP,
            rtl=True,
        )
        fixed_card = label_plate(
            big(
                "تأسيس 300 ألف · اشتراك 25 ألف/شهر",
                size=38,
                color=C.CREAM,
            ),
            color=CORAL,
            pad_x=0.26,
            pad_y=0.08,
        )
        body = Group(kpis, fixed_card).arrange(DOWN, buff=0.30, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.24)

        def go(scene):
            scene.play(_pulse_seq((*kpis.cards, fixed_card), scale=1.04))

        cine(self, p, None, [hdr, *kpis.cards, fixed_card], motion=go)


class S81cPlanLimits(ShotScene):
    """Per-transaction fee caps vs third flat-subscription plan."""

    def construct(self):
        p = plate("market_baghdad.jpg", darken=0.42, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "حدود الرسم وخطة الاشتراك",
            accent=GOLD,
            title_size=48,
        )
        comp = comparison_columns(
            "حدود المنصة",
            "الخطة الثالثة",
            right_body="أدنى 100 وأعلى 10 إلى 15 ألف لكل عملية",
            left_body="رسم صفر بـ 25 ألف شهرياً فوق 1.7 إلى 2.5 مليون",
            right_accent=GOLD,
            left_accent=VIOLET,
            right_icon="calculator-fill",
            left_icon="credit-card-fill",
            col_width=5.25,
            min_height=2.55,
            buff=0.32,
        )
        grid.place_in_body(comp, header_mob=hdr, gap=0.22)

        def go(scene):
            scene.play(_pulse_seq((comp.right_col, comp.left_col), scale=1.04))

        cine(self, p, None, [hdr, comp.right_col, comp.left_col], motion=go)


class S81dLocal(ShotScene):
    """Local 100,000 IQD card sale deductions + standardized `%` fee note."""

    def construct(self):
        p = plate("s81d_local_card_sale.jpg", darken=0.50, tint=0.38)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "ثانياً: البطاقة المحلية",
            accent=TEAL,
            title_size=48,
        )
        kpis = card_row(
            [
                kpi_badge(
                    "2,100 دينار",
                    "الأساسية",
                    accent=GOLD,
                    icon_name="credit-card-fill",
                    value_size=44,
                    label_size=38,
                    width=5.15,
                    opacity=0.82,
                ),
                kpi_badge(
                    "2,600 دينار",
                    "خطة الربط",
                    accent=SKY,
                    icon_name="credit-card-fill",
                    value_size=44,
                    label_size=38,
                    width=5.15,
                    opacity=0.82,
                ),
            ],
            buff=0.28,
            aligned_edge=UP,
            rtl=True,
        )
        areeba_chip = label_plate(
            ar("Areeba", size=38, color=TEAL, allow_latin=True),
            color=TEAL,
            pad_x=0.22,
            pad_y=0.06,
        )
        fee_note = big(
            f"{ar_numeric_expr('1%')} + 100 د.ع · المنصة {ar_numeric_expr('1%')}–{ar_numeric_expr('1.5%')}",
            size=38,
            color=TEAL,
        )
        detail = rtl_row(areeba_chip, fee_note, buff=0.20)
        body = Group(kpis, detail).arrange(DOWN, buff=0.28, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.22)

        def go(scene):
            scene.play(_pulse_seq((*kpis.cards, detail), scale=1.04))

        cine(self, p, None, [hdr, *kpis.cards, detail], motion=go)


class S81d2Small(ShotScene):
    """Small ticket (< 5,000 IQD) fee impact: 200 IQD (>4%) across two layers (`Areeba` + platform)."""

    def construct(self):
        p = plate("s81d2_small_ticket_fee.jpg", darken=0.48, tint=0.44)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "ثالثاً: العمليات الصغيرة",
            accent=CORAL,
            title_size=46,
        )
        kpi = kpi_badge(
            "200 دينار",
            "جوه 5,000 د.ع",
            unit=f"أكثر من {ar_numeric_expr('4%')}",
            accent=CORAL,
            icon_name="exclamation-triangle-fill",
            value_size=48,
            label_size=38,
            width=4.85,
            opacity=0.82,
        )
        detail = glass_card(
            "طبقتا الرسم",
            body="البوابة 100 د.ع + حد المنصة 100 د.ع",
            accent=VIOLET,
            icon_name="receipt",
            width=5.45,
            min_height=2.35,
            title_size=38,
            body_size=38,
            content_align="top",
        )
        row = card_row([kpi, detail], buff=0.26, aligned_edge=UP, rtl=True)
        areeba_tag = label_plate(
            ar("Areeba + SwiftPay IQ", size=38, color=VIOLET, allow_latin=True),
            color=VIOLET,
            pad_x=0.24,
            pad_y=0.06,
        )
        body = Group(row, areeba_tag).arrange(DOWN, buff=0.22, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.18)

        def go(scene):
            scene.play(_pulse_seq((kpi, detail, areeba_tag), scale=1.04))

        cine(self, p, None, [hdr, kpi, detail, areeba_tag], motion=go)


class S81eAlternatives(ShotScene):
    """Three local gateway alternatives (`دفع`, `القاصة`, `Areeba`) in height-equalized RTL glass cards."""

    def construct(self):
        p = plate("s81e_merchant_alternatives.jpg", darken=0.48, tint=0.40)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "البدائل والشروط بالسوق",
            accent=GOLD,
            title_size=44,
        )
        cards = [
            glass_card(
                "دفع",
                body=f"{ar_numeric_expr('2.5%')} + 225 د.ع",
                accent=GOLD,
                icon_name="shop-window",
                width=3.50,
                min_height=2.25,
                title_size=40,
                body_size=38,
                content_align="top",
            ),
            glass_card(
                "القاصة",
                body="صفر جوه 5,000",
                accent=TEAL,
                icon_name="file-earmark-text-fill",
                width=3.50,
                min_height=2.25,
                title_size=40,
                body_size=38,
                content_align="top",
            ),
            _latin_title_glass_card(
                "Areeba",
                body="عمولة + منصة",
                accent=CORAL,
                icon_name="shield-lock-fill",
                width=3.50,
                min_height=2.20,
                title_size=40,
                body_size=38,
            ),
        ]
        row = card_row(cards, buff=0.16, aligned_edge=UP, rtl=True)
        grid.place_in_body(row, header_mob=hdr, gap=0.18)
        cine(self, p, None, [hdr, row], motion=pulse(*cards))


class S82EcommerceSystem(ShotScene):
    """E-Commerce Regulation No. 4 of 2025: 2x2 RTL grid + English `WooCommerce` / `Shopify` store strip."""

    def construct(self):
        p = plate("s82_ecommerce_regulation_2025.jpg", darken=0.46, tint=0.44)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "نظام التجارة 4 لسنة 2025",
            accent=GOLD,
            title_size=46,
        )
        woo_txt = ar("WooCommerce", size=38, color=GOLD, allow_latin=True)
        shop_txt = ar("Shopify", size=38, color=TEAL, allow_latin=True)
        platforms = rtl_row(
            label_plate(
                rtl_row(
                    icon_badge("shop-window", GOLD, size=paired_icon_height(woo_txt, min_height=0.48, max_height=0.60)),
                    woo_txt,
                    buff=0.14,
                ),
                color=GOLD,
                pad_x=0.22,
                pad_y=0.05,
            ),
            label_plate(
                rtl_row(
                    icon_badge("bag-check-fill", TEAL, size=paired_icon_height(shop_txt, min_height=0.44, max_height=0.54)),
                    shop_txt,
                    buff=0.14,
                ),
                color=TEAL,
                pad_x=0.22,
                pad_y=0.05,
            ),
            buff=0.28,
        )
        top_row = card_row(
            [
                glass_card("التراخيص", body="ضوابط التاجر", accent=GREEN, icon_name="patch-check-fill", width=5.15, min_height=1.10, max_height=1.65, title_size=38, body_size=38, opacity=0.82, content_align="top"),
                glass_card("المستهلك", body="ضوابط الحماية", accent=SKY, icon_name="person-check-fill", width=5.15, min_height=1.10, max_height=1.65, title_size=38, body_size=38, opacity=0.82, content_align="top"),
            ],
            buff=0.24,
            rtl=True,
        )
        bot_row = card_row(
            [
                glass_card("البيانات", body="ضوابط قطاعية", accent=VIOLET, icon_name="shield-lock-fill", width=5.15, min_height=1.10, max_height=1.65, title_size=38, body_size=38, opacity=0.82, content_align="top"),
                glass_card("الضريبة", body="غير منشورة", accent=CORAL, icon_name="calculator-fill", width=5.15, min_height=1.10, max_height=1.65, title_size=38, body_size=38, opacity=0.82, content_align="top"),
            ],
            buff=0.24,
            rtl=True,
        )
        body = Group(platforms, top_row, bot_row).arrange(DOWN, buff=0.08, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.08)
        cine(self, p, None, [hdr, platforms, top_row, bot_row], motion=pulse(*top_row.cards, *bot_row.cards))


class S83NoDisputeMechanism(ShotScene):
    """Merchant vs buyer protection gaps in payment disputes."""

    def construct(self):
        p = plate("s83_payment_dispute_gap.jpg", darken=0.52, tint=0.46)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "منو يحسم نزاع الدفع؟",
            accent=CORAL,
            title_size=48,
        )
        comp = comparison_columns(
            "التاجر",
            "المشتري",
            right_body="حماية من الاحتيال بلا مسار تحكيم",
            left_body="استرجاع المبلغ بآلية حسم غامضة",
            right_accent=GOLD,
            left_accent=SKY,
            right_icon="shop-window",
            left_icon="person-fill",
            col_width=5.45,
            min_height=2.30,
            buff=0.28,
        )
        grid.place_in_body(comp, header_mob=hdr, gap=0.18)

        def go(scene):
            scene.play(_pulse_seq((comp.right_col, comp.left_col), scale=1.04))

        cine(self, p, None, [hdr, comp.right_col, comp.left_col], motion=go)


class S84AiNeedsGround(ShotScene):
    """2x2 equalized RTL grid of physical infrastructure prerequisites for AI & innovation."""

    def construct(self):
        p = plate("s84_ai_power_cooling_compute.jpg", darken=0.46, tint=0.44)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الذكاء يحتاج أرضية فعلية",
            accent=GOLD,
            title_size=50,
        )
        r1 = card_row(
            [
                glass_card("البيانات", body="محلية؟", accent=TEAL, icon_name="hdd-stack-fill", width=5.15, min_height=1.10, max_height=1.95, title_size=38, body_size=38, opacity=0.82, content_align="top"),
                glass_card("السحابة", body="مفتوحة؟", accent=SKY, icon_name="cloud-fill", width=5.15, min_height=1.10, max_height=1.95, title_size=38, body_size=38, opacity=0.82, content_align="top"),
            ],
            buff=0.22,
            rtl=True,
        )
        r2 = card_row(
            [
                glass_card("الكهرباء", body="مستمرة؟", accent=GOLD, icon_name="lightning-charge-fill", width=5.15, min_height=1.10, max_height=1.95, title_size=38, body_size=38, opacity=0.82, content_align="top"),
                glass_card("التبريد", body="صناعي؟", accent=VIOLET, icon_name="snow", width=5.15, min_height=1.10, max_height=1.95, title_size=38, body_size=38, opacity=0.82, content_align="top"),
            ],
            buff=0.22,
            rtl=True,
        )
        g2x2 = Group(r1, r2).arrange(DOWN, buff=0.12)
        grid.place_in_body(g2x2, header_mob=hdr, gap=0.12)
        cine(self, p, None, [hdr, g2x2], motion=pulse(*r1.cards, *r2.cards))


class S85WhoIsResponsible(ShotScene):
    """Four authorities contesting digital governance in a crisp equalized 2x2 RTL grid."""

    def construct(self):
        p = plate("s85_four_authorities_mandate.jpg", darken=0.52, tint=0.40)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "منو يقود المنظومة الرقمية؟",
            accent=GOLD,
            title_size=50,
        )
        r1 = card_row(
            [
                glass_card("الاقتصاد", body="التحول الرقمي", accent=GOLD, icon_name="building-fill", width=5.15, min_height=1.15, max_height=2.15, title_size=38, body_size=38, opacity=0.82, content_align="top"),
                glass_card("الاتصالات", body="البنية التحتية", accent=TEAL, icon_name="broadcast", width=5.15, min_height=1.15, max_height=2.15, title_size=38, body_size=38, opacity=0.82, content_align="top"),
            ],
            buff=0.22,
            rtl=True,
        )
        r2 = card_row(
            [
                glass_card("المركزي", body="المدفوعات والعملة", accent=SKY, icon_name="bank", width=5.15, min_height=1.15, max_height=2.15, title_size=38, body_size=38, opacity=0.82, content_align="top"),
                glass_card("الإعلام", body="التنظيم والرقابة", accent=CORAL, icon_name="diagram-3-fill", width=5.15, min_height=1.15, max_height=2.15, title_size=38, body_size=38, opacity=0.82, content_align="top"),
            ],
            buff=0.22,
            rtl=True,
        )
        g2x2 = Group(r1, r2).arrange(DOWN, buff=0.14)
        grid.place_in_body(g2x2, header_mob=hdr, gap=0.14)
        cine(self, p, None, [hdr, g2x2], motion=pulse(*r1.cards, *r2.cards))


class S86SameSlogan(ShotScene):
    """Two strictly identical 2:3 bordered minister portraits clear of bottom 15%."""

    def construct(self):
        p = plate("s86_digital_sovereignty_center.jpg", darken=0.48, tint=0.40)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "السيادة الرقمية… منو يقود؟",
            accent=GOLD,
            title_size=50,
        )
        sanad_portrait = framed_portrait_clean(
            "مصطفى سند.png",
            width=2.56,
            height=3.84,
            border=SKY,
            border_width=10,
            focus=(0.5, 0.22),
        )
        darraji_portrait = framed_portrait_clean(
            "محمد صاحب الدراجي.png",
            width=2.56,
            height=3.84,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.22),
        )
        enforce_uniform_portrait_dimensions(
            [sanad_portrait, darraji_portrait], width=2.56, height=3.84
        )
        sanad_label = ar("مصطفى سند", size=38, color=SKY)
        darraji_label = ar("محمد الدراجي", size=38, color=GOLD)
        sanad_unit = Group(sanad_portrait, sanad_label).arrange(DOWN, buff=0.14)
        darraji_unit = Group(darraji_portrait, darraji_label).arrange(DOWN, buff=0.14)
        pair = rtl_row(sanad_unit, darraji_unit, buff=1.80, aligned_edge=UP)
        grid.place_in_body(pair, header_mob=hdr, gap=0.18)

        def go(scene):
            scene.play(_pulse_seq((sanad_unit, darraji_unit), scale=1.05))

        cine(self, p, None, [hdr, pair], motion=go)
