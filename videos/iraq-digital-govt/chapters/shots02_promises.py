"""Chapter 2 (S09–S17) — Ground-up RTL Studio Rebuild (Wave 25C).

Covers Goal 1 (Iraq Pass vs Ur Portal 1,048 services) and Goal 2 (Zero Cash,
Digital Dinar authority split with Mudher Mohammed Salih portrait, and 94%
cash outside banks) using Wave 25B RTL primitives on `RTLGrid`.
"""
from __future__ import annotations

from manim import RIGHT, Group, ThreeDScene

from chapters._helpers import (
    CH02_PLATES,
    bar_chart_rtl,
    comparison_columns,
    gauge_rtl,
    glass_card,
    kpi_badge,
    kpi_row_rtl,
    play_pill_rehook as _play_rehook_beat,
    rtl_grid,
    rtl_stack,
    show_cued as show,
)
from components.shot_helpers import mobile_portrait_card
from components.tokens import C
from episode_facts import CASH_OUTSIDE_BANKS_PERCENT
from pipeline.common import CORAL, GOLD, TEAL

CREAM = C.CREAM


_LIGHT_SCRIMS = (("top", 0.62, 0.34), ("bottom", 0.64, 0.34))


def _ch02_plate(
    rel: str,
    *,
    darken: float = 0.40,
    tint: float = 0.28,
    focus=(0.5, 0.5),
    crop=None,
    scrims=(("top", 0.88, 0.46), ("bottom", 0.90, 0.52)),
):
    return CH02_PLATES.ext_plate(
        rel,
        darken=darken,
        tint=tint,
        focus=focus,
        sat=1.10,
        crop=crop,
        scrims=scrims,
    )


# ------------------------------------------------------------------ S09


class S09IraqPass(ThreeDScene):
    """Goal 1: Iraq Pass announcement (Nov 6) vs missing launch date & service list."""

    def construct(self):
        plate_mob = _ch02_plate(
            "fingerprint_macro_crop.jpg",
            darken=0.58,
            tint=0.18,
            focus=(0.35, 0.55),
            crop=(0.0, 0.36, 0.54, 0.96),
            scrims=_LIGHT_SCRIMS,
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الهدف الأول: عراق باس",
            kicker="إعلان الوزير — ٦ تشرين الثاني ٢٠٢٦",
            accent=TEAL,
            title_size=44,
        )
        cols = comparison_columns(
            "المعلن رسمياً",
            "الغائب لحد الآن",
            right_items=[
                "تطبيق موحد للمعاملات",
                "تسهيل خدمات المواطن",
            ],
            left_items=[
                "بلا تاريخ إطلاق معلن",
                "بلا قائمة خدمات منشورة",
            ],
            right_accent=TEAL,
            left_accent=CORAL,
            right_icon="phone-fill",
            left_icon="calendar-x-fill",
            col_width=5.30,
            min_height=2.4,
            height_budget=3.4,
            buff=0.36,
            opacity=0.86,
        )
        grid.place_in_body(cols, header_mob=hdr, gap=0.22)
        show(
            self,
            "S09",
            plate_mob,
            None,
            [
                ("الاستعداد", hdr, "rise"),
                ("لإطلاقه", cols.right_col, "rise"),
                ("خدمات", cols.left_col, "pop"),
            ],
        )


# ------------------------------------------------------------------ S10


class S10UrExisting(ThreeDScene):
    """Ur Portal existing since 2021 — the ministry is not starting from zero."""

    def construct(self):
        plate_mob = _ch02_plate("ziggurat.jpg", darken=0.40, tint=0.26, focus=(0.38, 0.46))
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الوزارة ما تبدي من الصفر",
            kicker="بوابة أور قائمة قبل الوزارة",
            accent=GOLD,
            title_size=48,
        )
        year_badge = kpi_badge(
            "2021",
            "تأسيس بوابة أور",
            unit="قاعدة قائمة",
            accent=GOLD,
            icon_name="globe2",
            value_size=80,
            label_size=38,
            width=4.0,
        )
        facts_card = glass_card(
            "البنية القائمة ونقل المهام",
            bullets=[
                "نقل مركز البيانات ٢٠٢٥",
                "هل ملف أور منقول صراحة؟",
            ],
            accent=TEAL,
            icon_name="database-fill",
            width=6.0,
            min_height=2.6,
            title_size=40,
            body_size=38,
            accent_bar="both",
        )
        grid.split(year_badge, facts_card, buff=0.42, header_mob=hdr, gap=0.32)
        show(
            self,
            "S10",
            plate_mob,
            None,
            [
                ("وقبله", Group(hdr, year_badge), "rise"),
                ("بوابة", facts_card, "pop"),
            ],
        )


# ------------------------------------------------------------------ S11


class S11Counting(ThreeDScene):
    """591 electronic vs 457 paper services on Ur Portal (April 2025 announcement)."""

    def construct(self):
        plate_mob = CH02_PLATES.split_rel(
            "servers_cables.jpg",
            "inbox.jpg",
            darken=0.36,
            tint=0.26,
            seam=0.5,
            rfocus=(0.5, 0.45),
            lfocus=(0.42, 0.5),
            rzoom=1.08,
            rsat=1.08,
            lsat=0.95,
            rblur=4,
            scrims=(("top", 0.88, 0.46), ("bottom", 0.92, 0.50)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "ورقية على بوابة إلكترونية؟",
            kicker="تفصيل خدمات أور — نيسان 2025",
            accent=GOLD,
            title_size=48,
        )
        chart = bar_chart_rtl(
            [
                ("خدمات إلكترونية", 591, "591", TEAL),
                ("خدمات ورقية", 457, "457", CORAL),
            ],
            max_value=650.0,
            width=5.6,
            bar_height=0.30,
            row_buff=0.36,
            label_size=38,
        )
        note_card = glass_card(
            "مفارقة الأرقام",
            bullets=[
                "43% خدمات ورقية",
                "إعلان نيسان 2025 فقط",
            ],
            accent=CORAL,
            icon_name="file-earmark-text-fill",
            width=4.6,
            min_height=2.5,
            title_size=40,
            body_size=38,
            accent_bar="both",
        )
        grid.split(chart, note_card, buff=0.45, header_mob=hdr, gap=0.34)
        show(
            self,
            "S11",
            plate_mob,
            None,
            [
                ("إلكترونية", Group(hdr, chart.rows[0]), "rise"),
                ("ورقية", Group(chart.rows[1], note_card), "pop"),
            ],
        )


# ------------------------------------------------------------------ S12


class S12Total1048(ThreeDScene):
    """1,048 total Ur Portal services announced in April 2025 (not today's count)."""

    def construct(self):
        plate_mob = _ch02_plate("s12_ur_portal_1048.jpg", darken=0.40, tint=0.30)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "خدمات بوابة أور المعلنة",
            kicker="إعلان نيسان ٢٠٢٥ — مو عدد اليوم",
            accent=GOLD,
            title_size=48,
        )
        kpis = kpi_row_rtl(
            [
                {"value": "1,048", "label": "إجمالي الخدمات", "accent": GOLD, "icon_name": "grid-3x3-gap-fill"},
                {"value": "591", "label": "إلكترونية", "accent": TEAL, "icon_name": "check-circle-fill"},
                {"value": "457", "label": "ورقية", "accent": CORAL, "icon_name": "file-earmark-text-fill"},
            ],
            buff=0.32,
            max_width=10.8,
            card_width=3.25,
        )
        caveat = glass_card(
            "هذا رقم إعلان نيسان ٢٠٢٥… وليس عدد الخدمات اليوم",
            accent=CORAL,
            icon_name="clock-history",
            width=10.6,
            min_height=0.95,
            title_size=38,
            accent_bar="right",
        )
        body = rtl_stack(kpis, caveat, buff=0.30, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.30)
        show(
            self,
            "S12",
            plate_mob,
            None,
            [
                ("نيسان", hdr, "rise"),
                ("ألف", kpis.badges[0], "pop"),
                ("خدماتها", Group(kpis.badges[1], kpis.badges[2]), "rise"),
                ("اليوم", caveat, "pop"),
            ],
        )


# ------------------------------------------------------------------ S13


class S13SameName(ThreeDScene):
    """Name collision: 'Iraq Pass' was previously used for Ministry of Health
    COVID-19 tests and certificates."""

    def construct(self):
        plate_mob = CH02_PLATES.split_rel(
            "s13_iraqpass_identity.jpg",
            "covid_antigen_test.jpg",
            darken=0.36,
            tint=0.24,
            seam=0.5,
            rfocus=(0.45, 0.5),
            rzoom=1.05,
            lfocus=(0.82, 0.48),
            lzoom=1.42,
            lsat=1.04,
            scrims=(("top", 0.86, 0.44), ("bottom", 0.90, 0.50)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "تطبيقان بنفس الاسم",
            kicker="الاسم يحتاج تمييزاً عند المواطن",
            accent=GOLD,
            title_size=48,
        )
        cols = comparison_columns(
            "عراق باس ٢٠٢٦",
            "عراق باس سابقاً",
            right_items=[
                "تطبيق الوزارة الجديدة",
                "بلا موعد أو تفاصيل",
            ],
            left_items=[
                "تطبيق وزارة الصحة",
                "فحوص وشهادات كورونا",
            ],
            right_accent=TEAL,
            left_accent=GOLD,
            right_icon="phone-fill",
            left_icon="shield-fill-exclamation",
            col_width=5.15,
            min_height=2.6,
            buff=0.42,
        )
        grid.place_in_body(cols, header_mob=hdr, gap=0.32)
        show(
            self,
            "S13",
            plate_mob,
            None,
            [
                ("الاسم", hdr, "rise"),
                ("نفسه", cols.right_col, "rise"),
                ("انستعمل", cols.left_col, "pop"),
                ("كورونا", cols.left_col, "pulse"),
                ("شهاداتها", None, "none"),
            ],
        )


# ------------------------------------------------------------------ S14


class S14UnifyOrRepeat(ThreeDScene):
    """Decision fork: does Iraq Pass unify Ur Portal or duplicate it?
    Followed by the Ch02 retention re-hook beat."""

    def construct(self):
        plate_mob = CH02_PLATES.split_rel(
            "servers_cern.jpg",
            "servers_noir.jpg",
            darken=0.42,
            tint=0.26,
            seam=0.5,
            rfocus=(0.52, 0.5),
            lfocus=(0.5, 0.5),
            lzoom=1.05,
            lsat=0.55,
            lblur=1,
            scrims=(("top", 0.86, 0.44), ("bottom", 0.90, 0.48)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "يوحّد بوابة أور… لو يكررها؟",
            kicker="اختبار عراق باس أمام البنية القائمة",
            accent=GOLD,
            title_size=48,
        )
        cols = comparison_columns(
            "خيار التوحيد",
            "خيار التكرار",
            right_items=[
                "دمج أور بسقف واحد",
                "إنهاء تشتت المنصات",
            ],
            left_items=[
                "تطبيق موازٍ بكلفة إضافية",
                "تشتيت المواطن بين بوابتين",
            ],
            right_accent=TEAL,
            left_accent=CORAL,
            right_icon="link-45deg",
            left_icon="copy",
            col_width=5.15,
            min_height=2.9,
            buff=0.42,
        )
        grid.place_in_body(cols, header_mob=hdr, gap=0.32)
        show(
            self,
            "S14",
            plate_mob,
            None,
            [
                ("فالاختبار", hdr, "rise"),
                ("عراق", cols.right_col, "rise"),
                ("يوحّد", cols.right_col, "pulse"),
                ("لو", cols.left_col, "pop"),
                ("يكررها", cols.left_col, "pulse"),
            ],
        )
        _play_rehook_beat(
            self,
            "rehook.ch02_zero_cash",
            "بس السؤال الأهم بعده جاي",
            word_timestamps=None,
        )


# ------------------------------------------------------------------ S15


class S15ZeroCash(ThreeDScene):
    """Goal 2: Zero Cash — literal zero cash or major reduction in cash use?"""

    def construct(self):
        plate_mob = _ch02_plate(
            "wallet_coins.jpg",
            darken=0.54,
            tint=0.18,
            focus=(0.50, 0.48),
            scrims=_LIGHT_SCRIMS,
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الهدف الثاني: صفر نقد؟",
            kicker="من الكاش إلى الدفع الرقمي",
            accent=GOLD,
            title_size=44,
        )
        zero_kpi = kpi_badge(
            "0",
            "صفر نقد بالحرف؟",
            unit="أم تقليل للكاش؟",
            accent=GOLD,
            icon_name="wallet-fill",
            value_size=76,
            label_size=38,
            width=4.3,
        )
        roadmap = glass_card(
            "متطلبات الطريق الفعلي",
            bullets=[
                "بناء الثقة بالمصارف",
                "جدول وموعد معلن",
            ],
            accent=TEAL,
            icon_name="bank2",
            width=6.1,
            min_height=2.4,
            height_budget=3.4,
            title_size=38,
            body_size=38,
            accent_bar="both",
        )
        grid.split(zero_kpi, roadmap, buff=0.40, header_mob=hdr, gap=0.22)
        show(
            self,
            "S15",
            plate_mob,
            None,
            [
                ("الهدف", hdr, "rise"),
                ("صفر", zero_kpi, "pop"),
                ("نقد", zero_kpi, "pulse"),
                ("بالحرف", roadmap, "rise"),
                ("تقليل", roadmap, "pulse"),
            ],
        )


# ------------------------------------------------------------------ S16


class S16DigitalDinar(ThreeDScene):
    """Digital Dinar authority split: Central Bank sole issuer vs Ministry
    technical support, with uniform bordered portrait of Mudher Mohammed Salih."""

    def construct(self):
        plate_mob = _ch02_plate(
            "ch11_14/baghdad_night.jpg",
            darken=0.62,
            tint=0.18,
            focus=(0.50, 0.48),
            scrims=_LIGHT_SCRIMS,
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "منو يصدر الدينار الرقمي؟",
            kicker="الأداة النقدية مو بيد الوزارة وحدها",
            accent=GOLD,
            title_size=44,
        )
        info = glass_card(
            "توزيع الصلاحيات",
            bullets=[
                "المركزي وحده يصدر العملة",
                "دور الوزارة تقني داعم فقط",
            ],
            accent=GOLD,
            icon_name="bank2",
            width=6.7,
            min_height=2.4,
            height_budget=3.4,
            title_size=38,
            body_size=38,
            accent_bar="both",
        )
        portrait = mobile_portrait_card(
            "مظهر محمد صالح",
            "مظهر محمد صالح",
            "مستشار مالي",
            width=2.15,
            height=2.40,
            border=GOLD,
            focus=(0.5, 0.20),
            caption_width=3.6,
        )
        grid.split(info, portrait, buff=0.48, header_mob=hdr, gap=0.22)
        show(
            self,
            "S16",
            plate_mob,
            None,
            [
                ("تقني", hdr, "rise"),
                ("الدينار", info, "rise"),
                ("الإلكتروني", portrait, "pop"),
                ("البنك", info, "pulse"),
                ("المركزي", None, "none"),
            ],
        )


# ------------------------------------------------------------------ S17


class S17Cash94(ThreeDScene):
    """~94% of issued currency outside banks (Central Bank data, Sep 2026) with
    RTL donut gauge, horizontal share bar, and methodological caveat."""

    def construct(self):
        plate_mob = _ch02_plate(
            "piggy.jpg",
            darken=0.52,
            tint=0.18,
            focus=(0.48, 0.56),
            scrims=_LIGHT_SCRIMS,
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "٩٤٪ من العملة خارج المصارف",
            kicker="بيانات البنك المركزي — أيلول ٢٠٢٦",
            accent=CORAL,
            title_size=44,
        )
        bars = bar_chart_rtl(
            [
                ("خارج المصارف", CASH_OUTSIDE_BANKS_PERCENT, f"{CASH_OUTSIDE_BANKS_PERCENT}%", CORAL),
                ("داخل المصارف", 100 - CASH_OUTSIDE_BANKS_PERCENT, f"{100 - CASH_OUTSIDE_BANKS_PERCENT}%", TEAL),
            ],
            max_value=100.0,
            width=6.0,
            bar_height=0.24,
            row_buff=0.20,
            label_size=38,
            is_percent=True,
        )
        caveat = glass_card(
            "لا يفرّق بين التداول والاكتناز… ولا يقيس الإلكتروني",
            accent=GOLD,
            icon_name="exclamation-circle-fill",
            width=6.0,
            min_height=0.90,
            height_budget=1.40,
            title_size=38,
            accent_bar="right",
        )
        right_col = rtl_stack(bars, caveat, buff=0.18, aligned_edge=RIGHT)
        gauge = gauge_rtl(
            CASH_OUTSIDE_BANKS_PERCENT,
            "خارج المصارف",
            max_value=100.0,
            value_text=f"{CASH_OUTSIDE_BANKS_PERCENT}%",
            is_percent=True,
            radius=1.08,
            stroke_width=20.0,
            color=CORAL,
            value_size=54,
            label_size=38,
        )
        grid.split(right_col, gauge, buff=0.55, header_mob=hdr, gap=0.22)
        show(
            self,
            "S17",
            plate_mob,
            None,
            [
                ("أيلول", hdr, "rise"),
                ("حوالي", gauge, "pop"),
                ("أربعة", bars.rows[0], "rise"),
                ("وتسعين", bars.rows[1], "rise"),
                ("العملة", gauge, "pulse"),
                ("المصدرة", None, "none"),
                ("التداول", caveat, "pop"),
            ],
        )


__all__ = [
    "S09IraqPass",
    "S10UrExisting",
    "S11Counting",
    "S12Total1048",
    "S13SameName",
    "S14UnifyOrRepeat",
    "S15ZeroCash",
    "S16DigitalDinar",
    "S17Cash94",
]
