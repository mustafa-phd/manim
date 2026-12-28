"""Chapter 10 (S77-S86) — digital obstacles, payment gateway fees & governance.

Ground-up studio RTL rebuild using Wave 25B `RTLGrid`, `glass_card`,
`comparison_columns`, `bar_chart_rtl`, `progress_bar_rtl`, `kpi_row_rtl`,
`kpi_badge`, and uniform-dimension `portrait_card_rtl`.
"""
from __future__ import annotations

from functools import partial

from manim import DOWN, RIGHT, UP, Group, LaggedStart, Succession, Wiggle, ThreeDScene

from chapters._helpers import (
    bar_chart_rtl,
    ch08_plate as plate,
    cine_graph_hud as cine,
    comparison_columns,
    glass_card,
    kpi_badge,
    kpi_row_rtl,
    progress_bar_rtl,
    rtl_grid,
    rtl_row,
)
from components.arabic import ar_numeric_expr
from components.realmedia import bg, card
from components.shot_helpers import (
    play_rehook_beat as _play_rehook_beat,
    pulse,
    shot_big as big,
    uniform_portrait_cards,
)
from components.sync import ShotScene
from pipeline.common import CORAL, GOLD, GREEN, SKY, TEAL, VIOLET

A = "ch08_10/"

play_rehook_beat = partial(
    _play_rehook_beat,
    cue_key="rehook.ch10_peak_payoff",
    text="اختبار الحساب والقانون",
    accent=GOLD,
    icon_name="check-circle-fill",
    bottom_buff=1.55,
)


def _pulse_seq(mobs, scale: float = 1.04, run_time: float = 1.2):
    """Native LaggedStart pulse animation for settled studio cards."""
    return LaggedStart(
        *[
            Succession(
                m.animate.scale(scale),
                m.animate.scale(1.0 / scale),
            )
            for m in mobs
        ],
        lag_ratio=0.25,
        run_time=run_time,
    )


class S77AppBreaksDayOne(ShotScene, ThreeDScene):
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
            kicker="الاختبار العملي من الموبايل",
            accent=CORAL,
            title_size=50,
        )
        info = glass_card(
            "انقطاع مفاجئ",
            body="ترفع مستمسكاتك وينقطع الاتصال",
            accent=CORAL,
            icon_name="wifi-off",
            width=6.60,
            min_height=1.55,
            max_height=2.35,
            title_size=38,
            body_size=38,
            accent_bar="both",
            content_align="top",
        )
        pbar = progress_bar_rtl(
            "توقّف الرفع",
            0.31,
            value_text="31%",
            is_percent=True,
            color=CORAL,
            width=6.60,
            height=0.24,
            label_size=38,
        )
        right_col = Group(info, pbar).arrange(DOWN, buff=0.20, aligned_edge=RIGHT)
        photo = card(
            A + "phone_upload_crop.jpg",
            width=3.05,
            ratio=1.00,
            darken=0.88,
            tint=0.08,
            rim=(251, 113, 133),
        )
        grid.split(right_col, photo, buff=0.45, header_mob=hdr, gap=0.22)

        def go(scene):
            play_rehook_beat(scene, cue_key="rehook.ch10_peak_payoff")
            scene.play(
                Wiggle(photo, scale_value=1.03, rotation_angle=0.025, n_wiggles=3),
                run_time=0.45,
            )

        cine(self, p, None, [hdr, info, pbar, photo], motion=go)


class S78ThreeObstacles(ShotScene, ThreeDScene):
    """Three core digital obstacles in equalized RTL glass cards."""

    def construct(self):
        p = plate("s78_internet_legacy_training.jpg", darken=0.44, tint=0.46)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "ثلاث عقبات على الأرض",
            kicker="قبل ما تكتمل أي معاملة",
            accent=GOLD,
            title_size=48,
        )
        c1 = glass_card(
            "إنترنت ضعيف",
            body="اتصال متقطع ومكلف",
            accent=CORAL,
            icon_name="router-fill",
            width=3.45,
            min_height=2.10,
            max_height=3.00,
            title_size=38,
            body_size=38,
            accent_bar="both",
            content_align="top",
        )
        c2 = glass_card(
            "أنظمة منفصلة",
            body="دوائر غير مترابطة",
            accent=SKY,
            icon_name="database-fill",
            width=3.45,
            min_height=2.10,
            max_height=3.00,
            title_size=38,
            body_size=38,
            accent_bar="both",
            content_align="top",
        )
        c3 = glass_card(
            "نقص التدريب",
            body="موظف غير مدرّب",
            accent=GOLD,
            icon_name="person-fill-gear",
            width=3.45,
            min_height=2.10,
            max_height=3.00,
            title_size=38,
            body_size=38,
            accent_bar="both",
            content_align="top",
        )
        cols = grid.columns(
            c1,
            c2,
            c3,
            buff=0.22,
            header_mob=hdr,
            gap=0.18,
            aligned_edge=UP,
            equalize_heights=True,
        )
        cine(self, p, None, [hdr, cols], motion=pulse(c1, c2, c3))


class S79ElectronicThenPaper(ShotScene, ThreeDScene):
    """Electronic submission returning to paper review in crisp RTL comparison columns."""

    def construct(self):
        p = plate("phone_paper_fix.jpg", darken=0.50, tint=0.38)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "من الموبايل… ترجع للورق",
            kicker="لما الدوائر ما تترابط رقمياً",
            accent=CORAL,
            title_size=46,
        )
        comp = comparison_columns(
            "إلكتروني أولاً",
            "ورقي بالنهاية",
            right_body="تقديم المعاملة ورفع المستمسكات بالموبايل",
            left_body="تاليها راجع بالورق وازدواجية المعاملة",
            right_accent=TEAL,
            left_accent=CORAL,
            right_icon="phone-fill",
            left_icon="file-earmark-text-fill",
            col_width=5.20,
            min_height=2.35,
            max_height=3.15,
            buff=0.30,
        )
        grid.place_in_body(comp, header_mob=hdr, gap=0.20)

        def go(scene):
            scene.play(_pulse_seq((comp.right_col, comp.left_col), scale=1.04))

        cine(self, p, None, [hdr, comp.right_col, comp.left_col], motion=go)


class S80GatewaysUnavailable(ShotScene, ThreeDScene):
    """Global payment gateways unavailable in Iraq vs local licensed gateway reliance."""

    def construct(self):
        p = plate("s80_global_payment_gateways.jpg", darken=0.50, tint=0.38)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "بوابات الدفع العالمية مغلقة",
            kicker="عائق أمام المشاريع الناشئة",
            accent=CORAL,
            title_size=46,
        )
        comp = comparison_columns(
            "سترايب وباي بال",
            "البديل بالعراق",
            right_body="العراق غير مدعوم ولا حساب بائع",
            left_body="بوابات محلية مرخّصة بعمولة على كل بيع",
            right_accent=VIOLET,
            left_accent=TEAL,
            right_icon="globe2",
            left_icon="shop-window",
            col_width=5.20,
            min_height=2.35,
            max_height=3.15,
            buff=0.30,
        )
        grid.place_in_body(comp, header_mob=hdr, gap=0.20)

        def go(scene):
            scene.play(_pulse_seq((comp.right_col, comp.left_col), scale=1.04))

        cine(self, p, None, [hdr, comp.right_col, comp.left_col], motion=go)


class S81CommissionCap(ShotScene, ThreeDScene):
    """Two-layer international fee breakdown (Areeba + SwiftPay IQ) + 3D RTL comparison bar chart."""

    def construct(self):
        p = plate("s81_gateway_commission_cap.jpg", darken=0.46, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الدولي · طبقتان من الرسوم",
            kicker="أريبا + سويفت باي · كانون الأول 2026",
            accent=GOLD,
            title_size=48,
        )
        breakdown = glass_card(
            "الطبقتان",
            bullets=[
                f"أريبا: {ar_numeric_expr('3%')} و 200 دينار",
                f"المنصة: {ar_numeric_expr('1%')} أو {ar_numeric_expr('1.5%')} فوقها",
            ],
            accent=CORAL,
            icon_name="credit-card-fill",
            width=5.60,
            min_height=2.65,
            max_height=3.40,
            title_size=40,
            body_size=38,
            accent_bar="both",
            content_align="top",
        )
        chart = bar_chart_rtl(
            [
                ("أريبا فقط", 3.0, "3%", CORAL),
                ("الأساسية", 4.0, "4%", GOLD),
                ("خطة الربط", 4.5, "4.5%", SKY),
            ],
            max_value=5.0,
            width=4.70,
            bar_height=0.26,
            row_buff=0.28,
            label_size=38,
            is_percent=True,
        )
        grid.split(breakdown, chart, buff=0.36, header_mob=hdr, gap=0.24)

        def go(scene):
            scene.play(_pulse_seq((breakdown, *chart.rows), scale=1.04))

        cine(self, p, None, [hdr, breakdown, chart], motion=go)


class S81bSaleEffect(ShotScene, ThreeDScene):
    """Effect of two-layer fees on a 100,000 IQD international sale + fixed merchant costs."""

    def construct(self):
        p = plate("s81b_international_sale_fee.jpg", darken=0.48, tint=0.46)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "أثر الرسوم على 100,000 دينار",
            kicker="بطاقة دولية · قبل الاشتراكات",
            accent=GOLD,
            title_size=48,
        )
        kpis = kpi_row_rtl(
            [
                {
                    "value": "4,200",
                    "label": "الأساسية · يبقى 95,800",
                    "accent": GOLD,
                    "icon_name": "cash-coin",
                },
                {
                    "value": "4,700",
                    "label": "الربط · يبقى 95,300",
                    "accent": SKY,
                    "icon_name": "cash-stack",
                },
            ],
            buff=0.34,
            max_width=10.6,
            card_width=5.00,
            opacity=0.82,
        )
        fixed_card = big(
            "تأسيس 300 ألف · اشتراك 25 ألف/شهر",
            size=38,
            color=CORAL,
        )
        body = Group(kpis, fixed_card).arrange(DOWN, buff=0.30, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.24)

        def go(scene):
            scene.play(_pulse_seq((*kpis.badges, fixed_card), scale=1.04))

        cine(self, p, None, [hdr, *kpis.badges, fixed_card], motion=go)


class S81cPlanLimits(ShotScene, ThreeDScene):
    """Ground-up rebuild: per-transaction fee caps vs third flat-subscription plan."""

    def construct(self):
        p = plate("market_baghdad.jpg", darken=0.42, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "حدود الرسم وخطة الاشتراك",
            kicker="سقف العمولة مقابل الاشتراك الثابت",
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
            min_height=2.15,
            max_height=3.10,
            buff=0.28,
        )
        grid.place_in_body(comp, header_mob=hdr, gap=0.18)

        def go(scene):
            scene.play(_pulse_seq((comp.right_col, comp.left_col), scale=1.04))

        cine(self, p, None, [hdr, comp.right_col, comp.left_col], motion=go)


class S81dLocal(ShotScene, ThreeDScene):
    """Local 100,000 IQD card sale deductions + Areeba 1% + 100 IQD fee note."""

    def construct(self):
        p = plate("s81d_local_card_sale.jpg", darken=0.50, tint=0.38)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "ثانياً: البطاقة المحلية",
            kicker="عملية بيع بـ 100,000 دينار",
            accent=TEAL,
            title_size=48,
        )
        kpis = kpi_row_rtl(
            [
                {
                    "value": "2,100",
                    "label": "خصم الأساسية (دينار)",
                    "accent": GOLD,
                    "icon_name": "credit-card-fill",
                },
                {
                    "value": "2,600",
                    "label": "خصم الربط (دينار)",
                    "accent": SKY,
                    "icon_name": "credit-card-fill",
                },
            ],
            buff=0.34,
            max_width=10.6,
            card_width=5.00,
            opacity=0.82,
        )
        detail = big(
            f"أريبا {ar_numeric_expr('1%')} و 100 دينار · المنصة {ar_numeric_expr('1%')} أو {ar_numeric_expr('1.5%')}",
            size=38,
            color=TEAL,
        )
        body = Group(kpis, detail).arrange(DOWN, buff=0.30, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.24)

        def go(scene):
            scene.play(_pulse_seq((*kpis.badges, detail), scale=1.04))

        cine(self, p, None, [hdr, *kpis.badges, detail], motion=go)


class S81d2Small(ShotScene, ThreeDScene):
    """Small ticket (< 5,000 IQD) fee impact: 200 IQD (>4%) across two layers."""

    def construct(self):
        p = plate("s81d2_small_ticket_fee.jpg", darken=0.48, tint=0.44)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "ثالثاً: العمليات الصغيرة",
            kicker="أقل من 5,000 دينار · طبقتان",
            accent=CORAL,
            title_size=48,
        )
        kpi = kpi_badge(
            "200",
            "دينار جوه 5,000 دينار",
            unit=f"أكثر من {ar_numeric_expr('4%')}",
            accent=CORAL,
            icon_name="exclamation-triangle-fill",
            value_size=72,
            label_size=38,
            width=4.35,
            opacity=0.82,
        )
        detail = glass_card(
            "طبقتان مو وحدة",
            bullets=[
                "أريبا الثابتة: 100 دينار",
                "حد المنصة الأدنى: 100 ثانية",
            ],
            accent=VIOLET,
            icon_name="receipt",
            width=5.75,
            min_height=2.55,
            max_height=3.35,
            title_size=40,
            body_size=38,
            accent_bar="both",
            content_align="top",
        )
        grid.split(kpi, detail, buff=0.34, header_mob=hdr, gap=0.22)

        def go(scene):
            scene.play(_pulse_seq((kpi, detail), scale=1.04))

        cine(self, p, None, [hdr, kpi, detail], motion=go)


class S81eAlternatives(ShotScene, ThreeDScene):
    """Three local gateway alternatives (دفع / القاصة / أريبا) in equalized RTL glass cards."""

    def construct(self):
        p = plate("s81e_merchant_alternatives.jpg", darken=0.48, tint=0.40)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "البدائل والشروط بالسوق",
            kicker="رسم المنصة يبقى فوگ البوابة",
            accent=GOLD,
            title_size=48,
        )
        c_daf = glass_card(
            "دفع",
            body=f"{ar_numeric_expr('2.5%')} و 225 دينار · محل أو زيارة",
            accent=GOLD,
            icon_name="shop-window",
            width=3.35,
            min_height=2.20,
            max_height=3.15,
            title_size=40,
            body_size=38,
            accent_bar="both",
            content_align="top",
        )
        c_qas = glass_card(
            "القاصة",
            body="صفر جوه 5,000 · موقع أو تطبيق",
            accent=TEAL,
            icon_name="file-earmark-text-fill",
            width=3.35,
            min_height=2.20,
            max_height=3.15,
            title_size=40,
            body_size=38,
            accent_bar="both",
            content_align="top",
        )
        c_are = glass_card(
            "أريبا",
            body="عمولة + منصة · سياسة إرجاع",
            accent=CORAL,
            icon_name="shield-lock-fill",
            width=3.35,
            min_height=2.20,
            max_height=3.15,
            title_size=40,
            body_size=38,
            accent_bar="both",
            content_align="top",
        )
        cols = grid.columns(
            c_daf,
            c_qas,
            c_are,
            buff=0.20,
            header_mob=hdr,
            gap=0.16,
            aligned_edge=UP,
            equalize_heights=True,
        )
        cine(self, p, None, [hdr, cols], motion=pulse(c_daf, c_qas, c_are))


class S82EcommerceSystem(ShotScene, ThreeDScene):
    """E-Commerce Regulation No. 4 of 2025: 2x2 RTL grid of covered areas vs tax gap."""

    def construct(self):
        p = plate("s82_ecommerce_regulation_2025.jpg", darken=0.46, tint=0.44)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "نظام التجارة 4 لسنة 2025",
            kicker="التجارة · منصة التاجر نيسان 2026",
            accent=GOLD,
            title_size=46,
        )
        cards = [
            glass_card(
                "التراخيص",
                body="منصة التاجر",
                accent=GREEN,
                icon_name="patch-check-fill",
                width=5.35,
                min_height=1.25,
                height_budget=1.75,
                title_size=38,
                body_size=38,
            ),
            glass_card(
                "المستهلك",
                body="ضوابط منظّمة",
                accent=SKY,
                icon_name="person-check-fill",
                width=5.35,
                min_height=1.25,
                height_budget=1.75,
                title_size=38,
                body_size=38,
            ),
            glass_card(
                "البيانات",
                body="حماية قطاعية",
                accent=VIOLET,
                icon_name="shield-lock-fill",
                width=5.35,
                min_height=1.25,
                height_budget=1.75,
                title_size=38,
                body_size=38,
            ),
            glass_card(
                "الضريبة؟",
                body="آليتها غير منشورة",
                accent=CORAL,
                icon_name="calculator-fill",
                width=5.35,
                min_height=1.25,
                height_budget=1.75,
                title_size=38,
                body_size=38,
            ),
        ]
        g2x2 = grid.grid_2x2(cards, h_buff=0.36, v_buff=0.16, header_mob=hdr, gap=0.18)
        cine(self, p, None, [hdr, g2x2], motion=pulse(*cards))


class S83NoDisputeMechanism(ShotScene, ThreeDScene):
    """Merchant vs buyer protection gaps in payment disputes."""

    def construct(self):
        p = plate("s83_payment_dispute_gap.jpg", darken=0.52, tint=0.46)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "منو يحسم نزاع الدفع؟",
            kicker="حماية التاجر والمشتري غير منشورة",
            accent=CORAL,
            title_size=48,
        )
        comp = comparison_columns(
            "التاجر",
            "المشتري",
            right_items=[
                "حماية من الاحتيال",
                "بلا مسار تحكيم منشور",
            ],
            left_items=[
                "ضمان استرجاع المبلغ",
                "آلية حسم غير واضحة",
            ],
            right_accent=GOLD,
            left_accent=SKY,
            right_icon="shop-window",
            left_icon="person-fill",
            col_width=5.25,
            min_height=2.20,
            max_height=3.20,
            buff=0.28,
        )
        grid.place_in_body(comp, header_mob=hdr, gap=0.18)

        def go(scene):
            scene.play(_pulse_seq((comp.right_col, comp.left_col), scale=1.04))

        cine(self, p, None, [hdr, comp.right_col, comp.left_col], motion=go)


class S84AiNeedsGround(ShotScene, ThreeDScene):
    """2x2 RTL grid of physical infrastructure prerequisites for AI & innovation."""

    def construct(self):
        p = plate("s84_ai_power_cooling_compute.jpg", darken=0.46, tint=0.44)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الذكاء يحتاج أرضية فعلية",
            kicker="أسئلة البنية التحتية بلا جواب",
            accent=GOLD,
            title_size=50,
        )
        cards = [
            glass_card(
                "البيانات",
                body="معالجة محلية؟",
                accent=TEAL,
                icon_name="hdd-stack-fill",
                width=5.35,
                min_height=1.35,
                title_size=38,
                body_size=38,
            ),
            glass_card(
                "السحابة",
                body="لأي جهة تنفتح؟",
                accent=SKY,
                icon_name="cloud-fill",
                width=5.35,
                min_height=1.35,
                title_size=38,
                body_size=38,
            ),
            glass_card(
                "الكهرباء",
                body="طاقة مستمرة؟",
                accent=GOLD,
                icon_name="lightning-charge-fill",
                width=5.35,
                min_height=1.35,
                title_size=38,
                body_size=38,
            ),
            glass_card(
                "التبريد",
                body="جاهزية صناعية؟",
                accent=VIOLET,
                icon_name="snow",
                width=5.35,
                min_height=1.35,
                title_size=38,
                body_size=38,
            ),
        ]
        g2x2 = grid.grid_2x2(cards, h_buff=0.36, v_buff=0.22, header_mob=hdr, gap=0.24)
        cine(self, p, None, [hdr, g2x2], motion=pulse(*cards))


class S85WhoIsResponsible(ShotScene, ThreeDScene):
    """Four authorities contesting digital governance in a crisp 2x2 RTL grid."""

    def construct(self):
        p = plate("s85_four_authorities_mandate.jpg", darken=0.52, tint=0.40)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "منو يقود المنظومة الرقمية؟",
            kicker="أربع جهات + العلاقة ويا الإقليم",
            accent=GOLD,
            title_size=50,
        )
        cards = [
            glass_card(
                "الاقتصاد الرقمي",
                body="التحول والحوكمة",
                accent=GOLD,
                icon_name="building-fill",
                width=5.35,
                min_height=1.35,
                title_size=38,
                body_size=38,
            ),
            glass_card(
                "الاتصالات",
                body="البنية والمراكز",
                accent=TEAL,
                icon_name="broadcast",
                width=5.35,
                min_height=1.35,
                title_size=38,
                body_size=38,
            ),
            glass_card(
                "البنك المركزي",
                body="النقد والمدفوعات",
                accent=SKY,
                icon_name="bank",
                width=5.35,
                min_height=1.35,
                title_size=38,
                body_size=38,
            ),
            glass_card(
                "هيئة الإعلام",
                body="تنظيم الاتصالات",
                accent=CORAL,
                icon_name="diagram-3-fill",
                width=5.35,
                min_height=1.35,
                title_size=38,
                body_size=38,
            ),
        ]
        g2x2 = grid.grid_2x2(cards, h_buff=0.36, v_buff=0.22, header_mob=hdr, gap=0.24)
        cine(self, p, None, [hdr, g2x2], motion=pulse(*cards))


class S86SameSlogan(ShotScene, ThreeDScene):
    """Ground-up rebuild: two strictly identical-dimension bordered minister portraits clear of bottom 15%."""

    def construct(self):
        p = plate("s86_digital_sovereignty_center.jpg", darken=0.48, tint=0.40)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "السيادة الرقمية… منو يقود؟",
            kicker="شعار واحد بمسارين بين وزارتين",
            accent=GOLD,
            title_size=50,
        )
        sanad_card, darraji_card = uniform_portrait_cards(
            [
                {
                    "person_key": "مصطفى سند.png",
                    "name": "مصطفى سند",
                    "role": "الاتصالات · بغداد",
                    "border": SKY,
                    "focus": (0.5, 0.22),
                },
                {
                    "person_key": "محمد صاحب الدراجي.png",
                    "name": "محمد الدراجي",
                    "role": "الاقتصاد الرقمي",
                    "border": GOLD,
                    "focus": (0.5, 0.22),
                },
            ],
            width=2.35,
            height=2.50,
            border_width=10,
            caption_width=4.50,
        )
        pair = rtl_row(sanad_card, darraji_card, buff=1.20, aligned_edge=UP)
        grid.place_in_body(pair, header_mob=hdr, gap=0.24)

        def go(scene):
            scene.play(_pulse_seq((sanad_card, darraji_card), scale=1.05))

        cine(self, p, None, [hdr, pair], motion=go)
