"""Chapter 2 (S09–S17) — Ground-up RTL Studio Rebuild (Wave 25C).

Covers Goal 1 (Iraq Pass vs Ur Portal 1,048 services) and Goal 2 (Zero Cash,
Digital Dinar authority split with Mudher Mohammed Salih portrait, and 94%
cash outside banks) using Wave 25B RTL primitives on `RTLGrid`.
"""
from __future__ import annotations

from episode_facts import CASH_OUTSIDE_BANKS_PERCENT
from manim import IN, RIGHT, Group

from chapters._helpers import (
    CH02_PLATES,
    ar_title,
    bar_chart_rtl,
    chapter_plate as _ch02_plate,
    comparison_columns,
    framed_portrait_clean,
    gauge_rtl,
    glass_card,
    icon_label_block,
    icon_label_list,
    kpi_badge,
    kpi_row_rtl,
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
from components.cards import card_row
from components.tokens import C
from pipeline.common import CORAL, GOLD, TEAL


# ------------------------------------------------------------------ S09


class S09IraqPass(ShotScene):
    """Goal 1: Iraq Pass announcement (Nov 6) vs missing launch date & service list."""

    def construct(self):
        plate_mob = _ch02_plate(
            "fingerprint_macro_crop.jpg",
            darken=0.40,
            tint=0.26,
            focus=(0.35, 0.48),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الهدف الأول: عراق باس",
            accent=TEAL,
            title_size=44,
        )
        r_col = glass_card(
            "المعلن رسمياً",
            bullets=[
                "تطبيق موحد",
                "تسهيل الخدمات",
            ],
            accent=TEAL,
            icon_name="phone-fill",
            width=5.45,
            min_height=2.0,
            height_budget=2.8,
            title_size=38,
            body_size=38,
            opacity=0.86,
            accent_bar="right",
            content_align="top",
        )
        l_col = glass_card(
            "الغائب حالياً",
            bullets=[
                "بلا تاريخ إطلاق",
                "بلا قائمة خدمات",
            ],
            accent=CORAL,
            icon_name="calendar-x-fill",
            width=5.45,
            min_height=2.0,
            height_budget=2.8,
            title_size=38,
            body_size=38,
            opacity=0.86,
            accent_bar="right",
            content_align="top",
        )
        cols = card_row([r_col, l_col], buff=0.20)
        grid.place_in_body(cols, header_mob=hdr, gap=0.16)
        show(
            self,
            "S09",
            plate_mob,
            None,
            [
                ("الاستعداد", hdr, "rise"),
                ("لإطلاقه", r_col, "rise"),
                ("خدمات", l_col, "pop"),
            ],
        )


# ------------------------------------------------------------------ S10


class S10UrExisting(ShotScene):
    """Ur Portal existing since 2021 — the ministry is not starting from zero."""

    def construct(self):
        plate_mob = _ch02_plate("ziggurat.jpg", darken=0.40, tint=0.26, focus=(0.38, 0.46))
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الوزارة ما تبدي من الصفر",
            accent=GOLD,
            title_size=44,
        )
        year_badge = kpi_badge(
            "2021",
            "بوابة أور",
            sublabel="قاعدة قائمة",
            accent=GOLD,
            icon_name="globe2",
            value_size=56,
            label_size=38,
            width=4.75,
        )
        facts_card = glass_card(
            "البنية القائمة",
            bullets=[
                "البيانات نُقلت 2025",
                "أور بلا نقل صريح",
            ],
            accent=TEAL,
            icon_name="database-fill",
            width=5.55,
            min_height=2.0,
            height_budget=2.8,
            title_size=38,
            body_size=38,
            accent_bar="right",
        )
        row = card_row([year_badge, facts_card], buff=0.22)
        grid.place_in_body(row, header_mob=hdr, gap=0.18)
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


class S11Counting(ShotScene):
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
        plate_mob.shade_in_3d = True
        plate_mob.get_z_index_reference_point = lambda: IN * 1000
        grid = rtl_grid()
        hdr = grid.header_zone(
            "ورقية على بوابة إلكترونية؟",
            accent=GOLD,
            title_size=44,
        )
        chart = bar_chart_rtl(
            [
                ("خدمات إلكترونية", 591, "591", TEAL),
                ("خدمات ورقية", 457, "457", CORAL),
            ],
            max_value=1048.0,
            width=5.20,
            bar_height=0.26,
            row_buff=0.26,
            label_size=38,
        )
        note_card = glass_card(
            "أرقام البوابة",
            bullets=[
                f"{ar_numeric_expr('43.6%')} ورقية",
                "إعلان نيسان 2025",
            ],
            accent=CORAL,
            icon_name="file-earmark-text-fill",
            width=5.45,
            min_height=1.9,
            height_budget=2.8,
            title_size=38,
            body_size=38,
        )
        grid.split(chart, note_card, buff=0.28, header_mob=hdr, gap=0.16)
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


class S12Total1048(ShotScene):
    """1,048 total Ur Portal services announced in April 2025 (not today's count)."""

    def construct(self):
        plate_mob = _ch02_plate("s12_ur_portal_1048.jpg", darken=0.40, tint=0.30)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "خدمات بوابة أور المعلنة",
            accent=GOLD,
            title_size=44,
        )
        kpis = kpi_row_rtl(
            [
                {"value": "1,048", "label": "الإجمالي", "accent": GOLD, "value_size": 40, "label_size": 38, "width": 3.10},
                {"value": "591", "label": "إلكتروني", "accent": TEAL, "value_size": 40, "label_size": 38, "width": 3.10},
                {"value": "457", "label": "ورقي", "accent": CORAL, "value_size": 40, "label_size": 38, "width": 3.10},
            ],
            buff=0.16,
            max_width=10.2,
            card_width=3.10,
        )
        caveat = glass_card(
            "إعلان نيسان 2025 — مو عدد اليوم",
            accent=CORAL,
            icon_name="clock-history",
            width=10.60,
            min_height=0.80,
            height_budget=1.10,
            title_size=38,
            accent_bar="right",
        )
        body = rtl_stack(kpis, caveat, buff=0.16, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.16)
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


class S13SameName(ShotScene):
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
            accent=GOLD,
            title_size=44,
        )
        r_col = glass_card(
            "نسخة 2026",
            bullets=[
                "الوزارة الجديدة 2026",
                "بلا موعد إطلاق",
            ],
            accent=TEAL,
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
            "نسخة الصحة",
            bullets=[
                "وزارة الصحة",
                "فحوص كورونا",
            ],
            accent=GOLD,
            icon_name="shield-fill-exclamation",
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
            "S13",
            plate_mob,
            None,
            [
                ("الاسم", hdr, "rise"),
                ("نفسه", r_col, "rise"),
                ("انستعمل", l_col, "pop"),
                ("كورونا", None, "none"),
                ("شهاداتها", None, "none"),
            ],
        )


# ------------------------------------------------------------------ S14


class S14UnifyOrRepeat(ShotScene):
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
            accent=GOLD,
            title_size=44,
        )
        cols = comparison_columns(
            "خيار التوحيد",
            "خيار التكرار",
            right_items=[
                "دمج بوابة أور",
                "إنهاء التشتت",
            ],
            left_items=[
                "تطبيق موازٍ",
                "تشتيت المواطن",
            ],
            right_accent=TEAL,
            left_accent=CORAL,
            right_icon="link-45deg",
            left_icon="copy",
            col_width=5.35,
            min_height=2.0,
            height_budget=2.8,
            buff=0.30,
        )
        grid.place_in_body(cols, header_mob=hdr, gap=0.16)
        show(
            self,
            "S14",
            plate_mob,
            None,
            [
                ("فالاختبار", hdr, "rise"),
                ("عراق", cols.right_col, "rise"),
                ("يوحّد", None, "none"),
                ("لو", cols.left_col, "pop"),
                ("يكررها", None, "none"),
            ],
        )
        _play_rehook_beat(
            self,
            "rehook.ch02_zero_cash",
            "بس السؤال الأهم بعده جاي",
            word_timestamps=None,
        )


# ------------------------------------------------------------------ S15


class S15ZeroCash(ShotScene):
    """Goal 2: Zero Cash — literal zero cash or major reduction in cash use?"""

    def construct(self):
        plate_mob = _ch02_plate(
            "wallet_coins.jpg",
            darken=0.36,
            tint=0.26,
            focus=(0.50, 0.48),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الهدف الثاني: صفر نقد؟",
            accent=GOLD,
            title_size=50,
        )
        zero_kpi = kpi_badge(
            "0",
            "صفر نقد؟",
            accent=GOLD,
            value_color=GOLD,
            icon_name="wallet-fill",
            value_size=62,
            label_size=38,
            width=4.65,
        )
        roadmap = glass_card(
            "شروط الطريق",
            bullets=[
                "الثقة بالمصارف",
                "موعد معلن",
            ],
            accent=TEAL,
            icon_name="bank2",
            width=6.05,
            min_height=1.9,
            height_budget=2.7,
            title_size=40,
            body_size=38,
            single_line_bullets=True,
            accent_bar="right",
        )
        row = card_row([zero_kpi, roadmap], buff=0.28)
        grid.place_in_body(row, header_mob=hdr, gap=0.20)
        show(
            self,
            "S15",
            plate_mob,
            None,
            [
                ("الهدف", hdr, "rise"),
                ("صفر", zero_kpi, "pop"),
                ("نقد", None, "none"),
                ("بالحرف", roadmap, "rise"),
                ("تقليل", None, "none"),
            ],
        )


# ------------------------------------------------------------------ S16


class S16DigitalDinar(ShotScene):
    """Digital Dinar authority split: Central Bank sole issuer vs Ministry
    technical support, with uniform bordered portrait of Mudher Mohammed Salih."""

    def construct(self):
        plate_mob = _ch02_plate(
            "ch11_14/baghdad_night.jpg",
            darken=0.34,
            tint=0.28,
            focus=(0.50, 0.48),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "منو يصدر الدينار الرقمي؟",
            accent=GOLD,
            title_size=50,
        )
        portrait = framed_portrait_clean(
            "مظهر محمد صالح",
            width=2.56,
            height=3.84,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.20),
        )
        speaker_name = ar_title(
            "مظهر محمد صالح",
            size=44,
            color=C.CREAM,
            max_width=7.9,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        points = icon_label_list(
            [
                {"icon": "person-badge-fill", "title": "مستشار اقتصادي", "accent": GOLD},
                {"icon": "bank2", "title": "المركزي يصدر العملة", "accent": TEAL},
                {"icon": "cpu-fill", "title": "الوزارة دعم تقني", "accent": GOLD},
            ],
            accent=GOLD,
            title_size=38,
            max_width=7.9,
            buff=0.22,
            item_buff=0.22,
            with_badge=False,
        )
        info = rtl_stack(speaker_name, points, buff=0.22, aligned_edge=RIGHT)
        grid.speaker_split(
            portrait,
            info,
            portrait_side="RIGHT",
            buff=0.48,
            header_mob=hdr,
            gap=0.18,
        )
        show(
            self,
            "S16",
            plate_mob,
            None,
            [
                ("تقني", hdr, "rise"),
                ("الدينار", info, "rise"),
                ("الإلكتروني", portrait, "pop"),
                ("البنك", None, "none"),
                ("المركزي", None, "none"),
            ],
        )


# ------------------------------------------------------------------ S17


class S17Cash94(ShotScene):
    """~94% of issued currency outside banks (Central Bank data, Sep 2026) with
    RTL donut gauge, horizontal share bar, and methodological caveat."""

    def construct(self):
        plate_mob = _ch02_plate(
            "piggy.jpg",
            darken=0.24,
            tint=0.34,
            focus=(0.48, 0.56),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            f"{ar_numeric_expr(f'{CASH_OUTSIDE_BANKS_PERCENT}%')} من العملة خارج المصارف",
            accent=CORAL,
            title_size=48,
        )
        gauge = gauge_rtl(
            CASH_OUTSIDE_BANKS_PERCENT,
            "خارج المصارف",
            max_value=100.0,
            value_text=f"{CASH_OUTSIDE_BANKS_PERCENT}%",
            is_percent=True,
            radius=1.62,
            stroke_width=20.0,
            color=CORAL,
            value_size=50,
            label_size=38,
        )
        bars = bar_chart_rtl(
            [
                ("خارج المصارف", CASH_OUTSIDE_BANKS_PERCENT, f"{CASH_OUTSIDE_BANKS_PERCENT}%", CORAL),
                ("داخل المصارف", 100 - CASH_OUTSIDE_BANKS_PERCENT, f"{100 - CASH_OUTSIDE_BANKS_PERCENT}%", TEAL),
            ],
            max_value=100.0,
            width=6.00,
            bar_height=0.22,
            row_buff=0.22,
            label_size=38,
            is_percent=True,
        )
        caveat = icon_label_block(
            "تداول أم اكتناز؟",
            accent=GOLD,
            icon_name="exclamation-circle-fill",
            max_width=6.00,
            title_size=38,
            with_badge=False,
        )
        left_col = rtl_stack(bars, caveat, buff=0.32, aligned_edge=RIGHT)
        grid.split(gauge, left_col, buff=0.55, header_mob=hdr, gap=0.18, equalize_heights=False)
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
                ("العملة", None, "none"),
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
