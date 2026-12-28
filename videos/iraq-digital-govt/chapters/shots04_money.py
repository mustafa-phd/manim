"""Chapter 4 (S21–S29b) — Ground-up RTL Studio Rebuild (Wave 25C).

Covers Goal 4 (e-commerce volume jump $4B -> $5.5B -> $5.6B, IQD unit-error
conversion at 1,310, offshore tax gap, social-media ad outflow with MP Youssef
Al-Kilabi portrait, constitutional tax rule, pass-through cost to citizens,
cash-on-delivery market reality, $150M saving claim with Mustafa Al-Mousawi
portrait, sales vs profit distinction, $84M/$168M tax math, and the $840M
impossible ceiling) using Wave 25B RTL primitives on `RTLGrid`.
"""
from __future__ import annotations

from episode_facts import (
    CORPORATE_TAX_RATE_PERCENT,
    ECOMMERCE_SALES_BILLIONS,
    IMPOSSIBLE_TAX_CEILING_MILLIONS,
    PROFIT_TAX_HIGH_MILLIONS,
    PROFIT_TAX_LOW_MILLIONS,
)
from manim import IN, RIGHT, Group, ThreeDScene

from chapters._helpers import (
    CH02_PLATES,
    bar_chart_rtl,
    comparison_columns,
    gauge_rtl,
    glass_card,
    icon_label_block,
    kpi_row_rtl,
    progress_bar_rtl,
    rtl_grid,
    rtl_stack,
)
from chapters._helpers import (
    play_pill_rehook as _play_rehook_beat,
)
from chapters._helpers import (
    show_cued as show,
)
from components.shot_helpers import mobile_portrait_card
from components.sync import ShotScene
from components.tokens import C
from pipeline.common import CORAL, GOLD, SKY, TEAL

CREAM = C.CREAM


_LIGHT_SCRIMS = (("top", 0.60, 0.34), ("bottom", 0.62, 0.34))


def _ch04_plate(
    rel: str,
    *,
    darken: float = 0.40,
    tint: float = 0.30,
    focus=(0.5, 0.5),
    crop=None,
    blur: float = 0,
    scrims=(("top", 0.88, 0.46), ("bottom", 0.90, 0.52)),
):
    plate = CH02_PLATES.ext_plate(
        rel,
        darken=darken,
        tint=tint,
        focus=focus,
        sat=1.06,
        blur=blur,
        crop=crop,
        scrims=scrims,
    )
    plate.shade_in_3d = True
    plate.get_z_index_reference_point = lambda: IN * 1000
    return plate


# ------------------------------------------------------------------ S21


class S21TradeJump(ShotScene, ThreeDScene):
    """Three shifting e-commerce volume figures ($4B -> $5.5B -> $5.6B)
    without published methodology, plus the Nov 21 IQD unit-error warning."""

    def construct(self):
        plate_mob = _ch04_plate("ch05_07/terminal_cranes.jpg", darken=0.36, tint=0.40, focus=(0.5, 0.42), blur=4)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "تقديرات التجارة الإلكترونية",
            kicker="بالمليار دولار — بلا منهجية منشورة",
            accent=GOLD,
            title_size=48,
        )
        chart = bar_chart_rtl(
            [
                ("تشرين الأول 2026 — بلا سنة", 4.0, "4.0", SKY),
                ("4 تشرين الثاني — عن 2025", 5.5, "5.5", TEAL),
                ("23 تشرين الثاني — أعلى رقم", ECOMMERCE_SALES_BILLIONS, f"{ECOMMERCE_SALES_BILLIONS:.1f}", GOLD),
            ],
            max_value=6.0,
            width=10.2,
            bar_height=0.26,
            row_buff=0.28,
            label_size=38,
        )
        grid.place_in_body(chart, header_mob=hdr, gap=0.32)
        show(
            self,
            "S21",
            plate_mob,
            None,
            [
                ("أربعة", Group(hdr, chart.rows[0]), "rise"),
                ("خمسة", chart.rows[1], "rise"),
                ("وستمية", chart.rows[2], "pop"),
            ],
        )


# ------------------------------------------------------------------ S21b


class S21bDinarConversion(ShotScene, ThreeDScene):
    """IQD unit-error proof: 5.6B IQD / 1,310 official CBI rate = ~$4.3M USD."""

    def construct(self):
        plate_mob = _ch04_plate("s21b_dinar_exchange_rate.jpg", darken=0.40, tint=0.34, focus=(0.45, 0.45), blur=3)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الدينار خطأ وحدة بالنقل",
            kicker="بسعر بيع المركزي 2025",
            accent=CORAL,
            title_size=42,
        )
        kpis = kpi_row_rtl(
            [
                {"value": "5.6", "unit": "مليار د.ع", "label": "المنقول", "accent": CORAL, "value_size": 42, "label_size": 38},
                {"value": "1,310", "unit": "د.ع / $", "label": "سعر المركزي", "accent": TEAL, "value_size": 42, "label_size": 38},
                {"value": "4.3", "unit": "مليون $", "label": "الناتج فقط!", "accent": GOLD, "value_size": 42, "label_size": 38},
            ],
            buff=0.14,
            max_width=10.0,
            card_width=2.50,
        )
        verdict = icon_label_block(
            "ثبّتوا العملة قبل حساب الإيرادات",
            icon_name="clipboard-check-fill",
            accent=GOLD,
            title_size=38,
            max_width=10.0,
            icon_height=0.34,
        )
        body = rtl_stack(kpis, verdict, buff=0.08, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.14, align="CENTER", valign="CENTER")
        show(
            self,
            "S21b",
            plate_mob,
            None,
            [
                ("الأرجح", hdr, "rise"),
                ("بالدينار", kpis.badges[0], "pop"),
                ("ألف", kpis.badges[1], "rise"),
                ("يساوي", kpis.badges[2], "pop"),
                ("أربعة", verdict, "rise"),
            ],
        )


# ------------------------------------------------------------------ S22


class S22OutsideTax(ShotScene, ThreeDScene):
    """Offshore operations: e-commerce runs on foreign data centers/apps,
    making it practically outside tax collection (not legally exempt)."""

    def construct(self):
        plate_mob = CH02_PLATES.plate(
            "earth_night.jpg",
            darken=0.44,
            tint=0.24,
            focus=(0.52, 0.42),
            sat=1.14,
            scrims=(("bottom", 0.90, 0.52), ("top", 0.88, 0.44)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "تشتغل من خارج البلاد",
            kicker="خارج التحصيل عملياً — مو معفية بالقانون",
            accent=CORAL,
            title_size=44,
        )
        cols = comparison_columns(
            "الواقع التشغيلي",
            "الأثر الضريبي",
            right_items=[
                "بيانات خارج العراق",
                "بلا تمثيل محلي",
            ],
            left_items=[
                "خارج التحصيل عملياً",
                "ليست معفية قانوناً",
            ],
            right_accent=SKY,
            left_accent=CORAL,
            right_icon="globe-americas-fill",
            left_icon="shield-slash-fill",
            col_width=5.35,
            min_height=2.0,
            height_budget=2.8,
            buff=0.30,
        )
        grid.place_in_body(cols, header_mob=hdr, gap=0.18)
        show(
            self,
            "S22",
            plate_mob,
            None,
            [
                ("عملياتها", hdr, "rise"),
                ("مراكز", cols.right_col, "rise"),
                ("خارج", None, "none"),
                ("البلاد", cols.left_col, "pop"),
                ("التحصيل", None, "none"),
            ],
        )


# ------------------------------------------------------------------ S23


class S23AppTaxLaw(ShotScene, ThreeDScene):
    """Ministerial support for app taxes & global app fees vs Iraqi
    constitutional rule: no tax or fee without legislation."""

    def construct(self):
        plate_mob = _ch04_plate(
            "ch08_10/phone_blank.jpg",
            darken=0.46,
            tint=0.32,
            crop=(0.02, 0.16, 0.894, 0.814),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "لا ضريبة ولا رسم إلا بقانون",
            kicker="مقترح التطبيقات مقابل الدستور",
            accent=CORAL,
            title_size=44,
        )
        cols = comparison_columns(
            "توجّه الوزارة",
            "القاعدة الدستورية",
            right_items=[
                "ضرائب على التطبيقات",
                "رسوم تطبيقات عالمية",
            ],
            left_items=[
                "لا جباية إلا بقانون",
                "بلا ضريبة قيمة مضافة",
            ],
            right_accent=GOLD,
            left_accent=CORAL,
            right_icon="phone-fill",
            left_icon="bank2",
            col_width=5.30,
            min_height=2.1,
            height_budget=3.0,
            buff=0.34,
        )
        grid.place_in_body(cols, header_mob=hdr, gap=0.20)
        show(
            self,
            "S23",
            plate_mob,
            None,
            [
                ("فرض", hdr, "rise"),
                ("ضرائب", cols.right_col, "rise"),
                ("رسوم", None, "none"),
                ("بقانون", cols.left_col, "pop"),
            ],
        )


# ------------------------------------------------------------------ S24


class S24SocialAds(ShotScene, ThreeDScene):
    """Social-media ad outflow (Meta, TikTok, YouTube) without local offices,
    with uniform bordered portrait of MP Youssef Al-Kilabi + Ch04 re-hook."""

    def construct(self):
        plate_mob = _ch04_plate(
            "extra-sources/s24-empty-desk-commons-luca-bravo.jpg",
            darken=0.34,
            tint=0.28,
            focus=(0.45, 0.55),
            crop=(0.0, 0.42, 0.62, 0.98),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "إعلانات السوشال بلا مكاتب",
            kicker="تصريح 7 كانون الأول 2026",
            accent=CORAL,
            title_size=44,
        )
        card = glass_card(
            "أموال الإعلانات لبرّا",
            bullets=[
                "منصات بلا مكاتب محلية",
                "بلا ضرائب محلية",
            ],
            accent=CORAL,
            icon_name="megaphone-fill",
            width=6.6,
            min_height=2.1,
            height_budget=3.0,
            title_size=38,
            body_size=38,
            accent_bar="both",
        )
        portrait = mobile_portrait_card(
            "يوسف الكلابي",
            "يوسف الكلابي",
            "لجنة الاتصالات",
            width=2.10,
            height=2.15,
            border=GOLD,
            focus=(0.5, 0.20),
            caption_width=3.3,
        )
        grid.split(card, portrait, buff=0.38, header_mob=hdr, gap=0.20)
        show(
            self,
            "S24",
            plate_mob,
            None,
            [
                ("إعلانات", hdr, "rise"),
                ("ميديا", card, "rise"),
                ("بلا", portrait, "pop"),
                ("مكاتب", None, "none"),
                ("لبرّا", None, "none"),
            ],
        )
        _play_rehook_beat(
            self,
            "rehook.ch04_math_twist",
            "المفاجأة اللي تغيّر الحساب",
            word_timestamps=None,
        )


# ------------------------------------------------------------------ S25


class S25WhoPays(ShotScene, ThreeDScene):
    """Pass-through chain: per-order fee -> higher delivery prices -> citizen
    & small businesses pay the bill."""

    def construct(self):
        plate_mob = _ch04_plate("ch05_07/baghdad_path.jpg", darken=0.42, tint=0.34, focus=(0.55, 0.5), blur=3)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "رسم على كل طلب: منو يدفع؟",
            kicker="سلسلة انتقال الكلفة",
            accent=CORAL,
            title_size=42,
        )
        kpis = kpi_row_rtl(
            [
                {"value": "1", "label": "رسم الطلب", "accent": GOLD, "icon_name": "receipt", "value_size": 44, "label_size": 38},
                {"value": "2", "label": "توصيل أغلى", "accent": CORAL, "icon_name": "truck", "value_size": 44, "label_size": 38},
                {"value": "3", "label": "جيب المواطن", "accent": TEAL, "icon_name": "people-fill", "value_size": 44, "label_size": 38},
            ],
            buff=0.16,
            max_width=10.0,
            card_width=2.65,
        )
        note = icon_label_block(
            "بلا ضمان يمنع انتقال الكلفة للمواطن",
            icon_name="exclamation-triangle-fill",
            accent=CORAL,
            title_size=38,
            max_width=10.2,
            icon_height=0.36,
        )
        body = rtl_stack(kpis, note, buff=0.16, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.16, align="CENTER", valign="CENTER")
        show(
            self,
            "S25",
            plate_mob,
            None,
            [
                ("انفرض", hdr, "rise"),
                ("طلب", kpis.badges[0], "pop"),
                ("تنتقل", kpis.badges[1], "pop"),
                ("المواطن", Group(kpis.badges[2], note), "pop"),
            ],
        )


# ------------------------------------------------------------------ S26


class S26MarketReality(ShotScene, ThreeDScene):
    """Market reality: social-media sellers collecting cash on delivery
    (framed real Iraqi dinar bundles) with no published collection mechanism."""

    def construct(self):
        plate_mob = _ch04_plate(
            "kirkuk_bazaar2.jpg",
            darken=0.40,
            tint=0.34,
            focus=(0.42, 0.6),
            blur=4,
            crop=(0.0, 0.34, 1.0, 1.0),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "بيع السوشال بالكاش",
            kicker="واقع السوق العراقي اليوم",
            accent=GOLD,
            title_size=44,
        )
        card = glass_card(
            "شلون تنجمع الضريبة؟",
            bullets=[
                "دفع نقداً عند الاستلام",
                "بلا آلية جباية",
            ],
            accent=GOLD,
            icon_name="cash-stack",
            width=6.3,
            min_height=2.0,
            height_budget=2.8,
            title_size=38,
            body_size=38,
            accent_bar="both",
        )
        dinar_photo = CH02_PLATES.photo_obj(
            "iraqi_dinar_bundles_crop.jpg",
            width=3.6,
            ratio=0.72,
            rim=GOLD,
            focus=(0.45, 0.40),
            darken=0.96,
        )
        grid.split(card, dinar_photo, buff=0.36, header_mob=hdr, gap=0.18)
        show(
            self,
            "S26",
            plate_mob,
            None,
            [
                ("بائع", hdr, "rise"),
                ("ياخذ", card, "rise"),
                ("دفع", dinar_photo, "pop"),
                ("الاستلام", None, "none"),
            ],
        )


# ------------------------------------------------------------------ S27


class S27SavingClaim(ShotScene, ThreeDScene):
    """$150M efficiency-saving claim (Spokesperson Mustafa Al-Mousawi, Dec 10,
    2026) — saving != revenue, no published baseline or timeframe."""

    def construct(self):
        plate_mob = _ch04_plate(
            "extra-sources/s27-vault-door-commons-joe-mabel.jpg",
            darken=0.36,
            tint=0.26,
            focus=(0.48, 0.50),
            crop=(0.0, 0.0, 0.88, 1.0),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "150 مليون: توفير لو إيراد؟",
            kicker="تصريح 10 كانون الأول 2026",
            accent=GOLD,
            title_size=40,
        )
        card = glass_card(
            "أسئلة بلا إجابة",
            bullets=[
                "سنوية أم لمرة واحدة؟",
                "التوفير مو إيراد",
            ],
            accent=GOLD,
            icon_name="question-circle-fill",
            width=6.0,
            min_height=2.0,
            height_budget=2.8,
            title_size=38,
            body_size=38,
            accent_bar="both",
        )
        portrait = mobile_portrait_card(
            "مصطفى الموسوي",
            "مصطفى الموسوي",
            "متحدث الوزارة",
            width=1.90,
            height=2.05,
            border=GOLD,
            focus=(0.5, 0.16),
            caption_width=3.1,
        )
        grid.split(card, portrait, buff=0.30, header_mob=hdr, gap=0.18)
        show(
            self,
            "S27",
            plate_mob,
            None,
            [
                ("مية", hdr, "rise"),
                ("وخمسين", portrait, "pop"),
                ("مليون", card, "rise"),
                ("توفير", None, "none"),
            ],
        )


# ------------------------------------------------------------------ S28


class S28SalesNotProfit(ShotScene, ThreeDScene):
    """$5.6B is gross e-commerce sales, NOT net taxable profit."""

    def construct(self):
        plate_mob = _ch04_plate(
            "card_laptop.jpg",
            darken=0.58,
            tint=0.18,
            focus=(0.50, 0.50),
            scrims=_LIGHT_SCRIMS,
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "5.6 مليار مبيعات… مو أرباح",
            kicker="الفرق الحاسم في حساب الضريبة",
            accent=CORAL,
            title_size=44,
        )
        cols = comparison_columns(
            "مبيعات 5.6 مليار",
            "الربح الصافي",
            right_items=[
                "أعلى رقم معلن",
                "تداول لا صافي ربح",
            ],
            left_items=[
                "ضريبة شركات 15%",
                "هامش 10% – 20%",
            ],
            right_accent=GOLD,
            left_accent=TEAL,
            right_icon="cart-fill",
            left_icon="calculator-fill",
            col_width=5.30,
            min_height=2.1,
            height_budget=3.0,
            buff=0.34,
        )
        grid.place_in_body(cols, header_mob=hdr, gap=0.20)
        show(
            self,
            "S28",
            plate_mob,
            None,
            [
                ("خمسة", hdr, "rise"),
                ("مو", cols.right_col, "rise"),
                ("أرباح", cols.left_col, "pop"),
                ("صافي", None, "none"),
            ],
        )


# ------------------------------------------------------------------ S29


class S29TheMath(ShotScene, ThreeDScene):
    """Step-by-step profit-tax math at 15% corporate rate: $84M (10% margin)
    and $168M (20% margin) compared to the $840M impossible ceiling."""

    def construct(self):
        plate_mob = _ch04_plate(
            "kirkuk_bazaar.jpg",
            darken=0.38,
            tint=0.26,
            focus=(0.50, 0.50),
            blur=0,
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "حساب ضريبة الأرباح رقم برقم",
            kicker="سيناريو توضيحي — ضريبة شركات 15%",
            accent=GOLD,
            title_size=44,
        )
        bars = bar_chart_rtl(
            [
                (f"هامش 10% (ضريبة {CORPORATE_TAX_RATE_PERCENT}%)", PROFIT_TAX_LOW_MILLIONS, f"{PROFIT_TAX_LOW_MILLIONS}M", TEAL),
                (f"هامش 20% (ضريبة {CORPORATE_TAX_RATE_PERCENT}%)", PROFIT_TAX_HIGH_MILLIONS, f"{PROFIT_TAX_HIGH_MILLIONS}M", GOLD),
                ("فرض المستحيل (100% ربح)", IMPOSSIBLE_TAX_CEILING_MILLIONS, f"{IMPOSSIBLE_TAX_CEILING_MILLIONS}M", CORAL),
            ],
            max_value=float(IMPOSSIBLE_TAX_CEILING_MILLIONS),
            width=10.4,
            bar_height=0.26,
            row_buff=0.24,
            label_size=38,
        )
        grid.place_in_body(bars, header_mob=hdr, gap=0.24)
        show(
            self,
            "S29",
            plate_mob,
            None,
            [
                ("خمسة", hdr, "rise"),
                ("هامش", bars.rows[0], "rise"),
                ("ضريبة", None, "none"),
                ("الناتج", bars.rows[1], "rise"),
                ("مليون", None, "none"),
                ("عشرين", bars.rows[2], "pop"),
            ],
        )


# ------------------------------------------------------------------ S29b


class S29bImpossible840(ShotScene, ThreeDScene):
    """Impossible ceiling: even if 100% of $5.6B were net profit taxed at 15%,
    total tax is $840M — still $160M short of $1 billion."""

    def construct(self):
        plate_mob = _ch04_plate(
            "s29b_ecommerce_tax_ceiling.jpg",
            darken=0.34,
            tint=0.28,
            focus=(0.48, 0.52),
            blur=0,
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "فرض المستحيل: 840 مليون",
            kicker="لو كانت كل المبيعات ربحاً صافياً",
            accent=CORAL,
            title_size=44,
        )
        pbar = progress_bar_rtl(
            "مقابل مليار دولار",
            IMPOSSIBLE_TAX_CEILING_MILLIONS / 1000.0,
            value_text=f"{IMPOSSIBLE_TAX_CEILING_MILLIONS}M",
            color=GOLD,
            width=6.0,
            height=0.24,
            label_size=38,
        )
        details = glass_card(
            "أقل من مليار بـ 160 مليون",
            body="سيناريو توضيحي فقط",
            accent=CORAL,
            icon_name="exclamation-triangle-fill",
            width=6.0,
            min_height=1.35,
            height_budget=1.95,
            title_size=38,
            body_size=38,
            accent_bar="right",
        )
        right_col = rtl_stack(pbar, details, buff=0.20, aligned_edge=RIGHT)

        gauge = gauge_rtl(
            84,
            "من مليار",
            max_value=100.0,
            value_text="84%",
            is_percent=True,
            radius=1.14,
            stroke_width=18.0,
            color=GOLD,
            value_size=44,
            label_size=38,
        )
        grid.split(right_col, gauge, buff=0.48, header_mob=hdr, gap=0.22)
        show(
            self,
            "S29b",
            plate_mob,
            None,
            [
                ("المستحيل", hdr, "rise"),
                ("ثمانمية", Group(pbar, gauge), "pop"),
                ("أقل", details, "pop"),
            ],
        )


__all__ = [
    "S21TradeJump",
    "S21bDinarConversion",
    "S22OutsideTax",
    "S23AppTaxLaw",
    "S24SocialAds",
    "S25WhoPays",
    "S26MarketReality",
    "S27SavingClaim",
    "S28SalesNotProfit",
    "S29TheMath",
    "S29bImpossible840",
]
