"""Chapter 4 (S21–S29b) — Ground-up RTL Studio Rebuild (Wave 25C).

Covers Goal 4 (e-commerce volume jump $4B -> $5.5B -> $5.6B, IQD unit-error
conversion at 1,310, offshore tax gap, social-media ad outflow with MP Youssef
Al-Kilabi portrait, constitutional tax rule, pass-through cost to citizens,
cash-on-delivery market reality, $150M saving claim with Mustafa Al-Mousawi
portrait, sales vs profit distinction, $84M/$168M tax math, and the $840M
impossible ceiling) using Wave 25B RTL primitives on `RTLGrid`.
"""
from __future__ import annotations

from functools import partial

from episode_facts import (
    CORPORATE_TAX_RATE_PERCENT,
    ECOMMERCE_SALES_AR,
    ECOMMERCE_SALES_BILLIONS,
    IMPOSSIBLE_TAX_CEILING_MILLIONS,
    PROFIT_TAX_HIGH_MILLIONS,
    PROFIT_TAX_LOW_MILLIONS,
)
from manim import RIGHT, Group

from chapters._helpers import (
    CH02_PLATES,
    bar_chart_rtl,
    chapter_plate,
    comparison_columns,
    framed_portrait_clean,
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
from components import ShotScene
from components.arabic import ar_numeric_expr
from components.cards import card_row, framed_labeled_photo
from components.realmedia import card as photo_card
from pipeline.common import CORAL, GOLD, SKY, TEAL

_ch04_plate = partial(chapter_plate, tint=0.30, sat=1.06)


# ------------------------------------------------------------------ S21


class S21TradeJump(ShotScene):
    """Three shifting e-commerce volume figures ($4B -> $5.5B -> $5.6B)
    without published methodology, plus the Nov 21 IQD unit-error warning."""

    def construct(self):
        plate_mob = _ch04_plate("ch05_07/terminal_cranes.jpg", darken=0.36, tint=0.40, focus=(0.5, 0.42), blur=4)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "تقديرات التجارة الإلكترونية",
            accent=GOLD,
            title_size=46,
        )
        chart = bar_chart_rtl(
            [
                ("تشرين الأول 2026", 4.0, "4.0B", SKY),
                ("4 تشرين الثاني 2026", 5.5, "5.5B", TEAL),
                ("23 تشرين الثاني 2026", ECOMMERCE_SALES_BILLIONS, f"{ECOMMERCE_SALES_BILLIONS:.1f}B", GOLD),
            ],
            max_value=6.0,
            width=10.2,
            bar_height=0.22,
            row_buff=0.14,
            label_size=38,
        )
        note = icon_label_block(
            "ثلاثة تقديرات بلا منهجية منشورة",
            icon_name="exclamation-circle-fill",
            accent=GOLD,
            title_size=38,
            max_width=10.4,
        )
        body = rtl_stack(chart, note, buff=0.18, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.16)
        show(
            self,
            "S21",
            plate_mob,
            None,
            [
                ("أربعة", Group(hdr, chart.rows[0]), "rise"),
                ("خمسة", chart.rows[1], "rise"),
                ("وستمية", Group(chart.rows[2], note), "pop"),
            ],
        )


# ------------------------------------------------------------------ S21b


class S21bDinarConversion(ShotScene):
    """IQD unit-error proof: 5.6B IQD / 1,310 official CBI rate = ~$4.3M USD."""

    def construct(self):
        plate_mob = _ch04_plate("s21b_dinar_exchange_rate.jpg", darken=0.40, tint=0.34, focus=(0.45, 0.45), blur=3)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الدينار خطأ وحدة بالنقل",
            accent=CORAL,
            title_size=42,
        )
        kpis = kpi_row_rtl(
            [
                {"value": "5.6", "unit": "مليار", "label": "بالدينار", "accent": CORAL, "value_size": 38, "label_size": 38, "width": 3.45},
                {"value": "1,310", "unit": "د.ع/$", "label": "المركزي", "accent": TEAL, "value_size": 44, "label_size": 38, "width": 3.62},
                {"value": "4.3", "unit": "مليون $", "label": "الناتج فقط!", "accent": GOLD, "value_size": 38, "label_size": 38, "width": 3.58},
            ],
            buff=0.08,
            max_width=11.36,
            card_width=3.55,
        )
        verdict = icon_label_block(
            "ثبّتوا العملة قبل حساب الإيرادات",
            icon_name="clipboard-check-fill",
            accent=GOLD,
            title_size=38,
            max_width=10.0,
        )
        body = rtl_stack(kpis, verdict, buff=0.06, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.10, align="CENTER", valign="CENTER")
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


class S22OutsideTax(ShotScene):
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
            accent=CORAL,
            title_size=40,
        )
        cols = comparison_columns(
            "التشغيل",
            "الضريبة",
            right_items=[
                "بيانات خارج البلد",
                "بلا تمثيل محلي",
            ],
            left_items=[
                "خارج التحصيل",
                "مو معفية قانوناً",
            ],
            right_accent=SKY,
            left_accent=CORAL,
            right_icon="globe-americas-fill",
            left_icon="shield-fill-x",
            col_width=5.40,
            min_height=1.7,
            height_budget=2.4,
            buff=0.28,
        )
        grid.place_in_body(cols, header_mob=hdr, gap=0.14)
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


class S23AppTaxLaw(ShotScene):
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
            accent=CORAL,
            title_size=44,
        )
        r_col = glass_card(
            "توجّه الوزارة",
            bullets=[
                "ضرائب تطبيقات",
                "رسوم عالمية",
            ],
            accent=GOLD,
            icon_name="phone-fill",
            width=5.45,
            min_height=2.0,
            height_budget=2.8,
            title_size=38,
            body_size=38,
            accent_bar="right",
            content_align="top",
        )
        l_col = glass_card(
            "نص الدستور",
            bullets=[
                "لا جباية إلا بقانون",
                "بلا قيمة مضافة",
            ],
            accent=CORAL,
            icon_name="bank2",
            width=5.45,
            min_height=2.0,
            height_budget=2.8,
            title_size=38,
            body_size=38,
            accent_bar="right",
            content_align="top",
        )
        cols = card_row([r_col, l_col], buff=0.20)
        grid.place_in_body(cols, header_mob=hdr, gap=0.16)
        show(
            self,
            "S23",
            plate_mob,
            None,
            [
                ("فرض", hdr, "rise"),
                ("ضرائب", r_col, "rise"),
                ("رسوم", None, "none"),
                ("بقانون", l_col, "pop"),
            ],
        )


# ------------------------------------------------------------------ S24


class S24SocialAds(ShotScene):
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
            accent=CORAL,
            title_size=44,
        )
        card = glass_card(
            "يوسف الكلابي",
            bullets=[
                "تصريح 7 كانون الأول",
                "بلا مكاتب محلية",
                "بلا ضرائب محلية",
            ],
            accent=CORAL,
            icon_name="megaphone-fill",
            width=7.60,
            min_height=2.5,
            height_budget=3.6,
            title_size=38,
            body_size=38,
        )
        portrait = framed_portrait_clean(
            "يوسف الكلابي",
            width=2.64,
            height=3.96,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.20),
        )
        grid.split(card, portrait, buff=0.38, header_mob=hdr, gap=0.14)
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


class S25WhoPays(ShotScene):
    """Pass-through chain: per-order fee -> higher delivery prices -> citizen
    & small businesses pay the bill."""

    def construct(self):
        plate_mob = _ch04_plate("ch05_07/baghdad_path.jpg", darken=0.42, tint=0.34, focus=(0.55, 0.5), blur=3)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "رسم على كل طلب: منو يدفع؟",
            accent=CORAL,
            title_size=42,
        )
        kpis = kpi_row_rtl(
            [
                {"value": "1", "label": "رسم طلب", "accent": GOLD, "value_size": 42, "label_size": 38, "width": 3.45},
                {"value": "2", "label": "توصيل أغلى", "accent": CORAL, "value_size": 42, "label_size": 38, "width": 3.95},
                {"value": "3", "label": "المواطن", "accent": TEAL, "value_size": 42, "label_size": 38, "width": 3.20},
            ],
            buff=0.18,
            max_width=11.2,
            card_width=3.50,
        )
        note = icon_label_block(
            "بلا ضمان يمنع انتقال الكلفة",
            icon_name="exclamation-triangle-fill",
            accent=CORAL,
            title_size=38,
            max_width=10.6,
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


class S26MarketReality(ShotScene):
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
            accent=GOLD,
            title_size=44,
        )
        card = glass_card(
            "شلون تنجمع؟",
            bullets=[
                "دفع نقداً عند الاستلام",
                "بلا آلية جباية للضريبة",
            ],
            accent=GOLD,
            icon_name="cash-stack",
            width=6.40,
            min_height=2.4,
            height_budget=3.4,
            title_size=38,
            body_size=38,
        )
        dinar_photo = framed_labeled_photo(
            photo_card(
                "ch02_04/iraqi_dinar_bundles_crop.jpg",
                width=4.1,
                ratio=0.70,
                darken=0.92,
            ),
            "الدفع بالكاش",
            width=4.1,
            height=2.9,
            accent=GOLD,
            caption_size=38,
        )
        grid.split(card, dinar_photo, buff=0.36, header_mob=hdr, gap=0.16)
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


class S27SavingClaim(ShotScene):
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
            accent=GOLD,
            title_size=42,
        )
        card = glass_card(
            "مصطفى الموسوي",
            bullets=[
                "تصريح 10 كانون الأول",
                "سنوية أم لمرة؟",
                "التوفير مو إيراد",
            ],
            accent=GOLD,
            icon_name="question-circle-fill",
            width=7.60,
            min_height=2.5,
            height_budget=3.6,
            title_size=38,
            body_size=38,
        )
        portrait = framed_portrait_clean(
            "مصطفى الموسوي",
            width=2.64,
            height=3.96,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.16),
        )
        grid.split(card, portrait, buff=0.38, header_mob=hdr, gap=0.14)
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


class S28SalesNotProfit(ShotScene):
    """$5.6B is gross e-commerce sales, NOT net taxable profit."""

    def construct(self):
        plate_mob = _ch04_plate(
            "card_laptop.jpg",
            darken=0.58,
            tint=0.18,
            focus=(0.50, 0.50),
            scrims=(("top", 0.60, 0.34), ("bottom", 0.62, 0.34)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            f"{ECOMMERCE_SALES_AR} مبيعات… مو أرباح",
            accent=CORAL,
            title_size=44,
        )
        r_col = glass_card(
            "المبيعات",
            bullets=[
                f"{ECOMMERCE_SALES_AR} تداول",
                "تداول لا ربح",
            ],
            accent=GOLD,
            icon_name="cart-fill",
            width=5.45,
            min_height=2.0,
            height_budget=2.8,
            title_size=38,
            body_size=38,
            accent_bar="right",
            content_align="top",
        )
        l_col = glass_card(
            "الربح الصافي",
            bullets=[
                f"ضريبة {ar_numeric_expr(f'{CORPORATE_TAX_RATE_PERCENT}%')}",
                f"هامش 10 إلى {ar_numeric_expr('20%')}",
            ],
            accent=TEAL,
            icon_name="calculator-fill",
            width=5.45,
            min_height=2.0,
            height_budget=2.8,
            title_size=38,
            body_size=38,
            accent_bar="right",
            content_align="top",
        )
        cols = card_row([r_col, l_col], buff=0.20)
        grid.place_in_body(cols, header_mob=hdr, gap=0.16)
        show(
            self,
            "S28",
            plate_mob,
            None,
            [
                ("خمسة", hdr, "rise"),
                ("مو", r_col, "rise"),
                ("أرباح", l_col, "pop"),
                ("صافي", None, "none"),
            ],
        )


# ------------------------------------------------------------------ S29


class S29TheMath(ShotScene):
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
        tax_pct = ar_numeric_expr(f"{CORPORATE_TAX_RATE_PERCENT}%")
        hdr = grid.header_zone(
            "حساب ضريبة الأرباح رقم برقم",
            accent=GOLD,
            title_size=44,
        )
        bars = bar_chart_rtl(
            [
                (f"هامش {ar_numeric_expr('10%')} (ضريبة {tax_pct})", PROFIT_TAX_LOW_MILLIONS, f"{PROFIT_TAX_LOW_MILLIONS}M", TEAL),
                (f"هامش {ar_numeric_expr('20%')} (ضريبة {tax_pct})", PROFIT_TAX_HIGH_MILLIONS, f"{PROFIT_TAX_HIGH_MILLIONS}M", GOLD),
                (f"فرض المستحيل ({ar_numeric_expr('100%')} ربح)", IMPOSSIBLE_TAX_CEILING_MILLIONS, f"{IMPOSSIBLE_TAX_CEILING_MILLIONS}M", CORAL),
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


class S29bImpossible840(ShotScene):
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
        pct_of_b = round(IMPOSSIBLE_TAX_CEILING_MILLIONS / 10)
        shortfall = 1000 - IMPOSSIBLE_TAX_CEILING_MILLIONS
        hdr = grid.header_zone(
            f"فرض المستحيل: {IMPOSSIBLE_TAX_CEILING_MILLIONS} مليون",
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
            f"نقص {shortfall} مليون",
            body="سيناريو توضيحي",
            accent=CORAL,
            icon_name="exclamation-triangle-fill",
            width=6.0,
            min_height=1.25,
            height_budget=1.80,
            title_size=38,
            body_size=38,
        )
        right_col = rtl_stack(pbar, details, buff=0.14, aligned_edge=RIGHT)

        gauge = gauge_rtl(
            pct_of_b,
            "من مليار",
            max_value=100.0,
            value_text=f"{pct_of_b}%",
            is_percent=True,
            radius=1.08,
            stroke_width=18.0,
            color=GOLD,
            value_size=44,
            label_size=38,
        )
        grid.split(right_col, gauge, buff=0.44, header_mob=hdr, gap=0.16)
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
