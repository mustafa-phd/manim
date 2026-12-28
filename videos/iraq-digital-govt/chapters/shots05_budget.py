"""Chapter 05 (S31-S36) — 2025 fiscal reality check & 'second after oil' audit.

Ground-up studio RTL rebuild using Wave 25B `RTLGrid`, translucent `glass_card`,
`kpi_badge` / `kpi_row_rtl`, `bar_chart_rtl`, `gauge_rtl`, `comparison_columns`,
and `icon_label_block` strictly inside SMPTE & mobile caption bounds (`y >= -2.55`).
"""
from __future__ import annotations

from episode_facts import (
    CUSTOMS_REVENUE_IQD_RANGE_AR,
    CUSTOMS_REVENUE_USD_FLOOR_BILLIONS,
    IMPOSSIBLE_TAX_CEILING_MILLIONS,
    OIL_REVENUE_SHARE_PERCENT,
    PROFIT_TAX_LOW_MILLIONS,
)
from manim import RIGHT

from chapters._helpers import (
    CH05_PLATES,
    bar_chart_rtl,
    comparison_columns,
    gauge_rtl,
    glass_card,
    icon_label_block,
    kpi_badge,
    kpi_row_rtl,
    rtl_grid,
    rtl_stack,
)
from chapters._helpers import (
    cine_cued_hud as cine,
)
from chapters._helpers import (
    play_pill_rehook as _play_cta_beat,
)
from components import ShotScene
from components.arabic import ar_numeric_expr
from components.cards import card_row
from components.tokens import C
from pipeline.common import CORAL, GOLD, SKY, TEAL


def container_plate(darken=0.38, tint=0.36, sat=0.58, blur=3.6):
    """Graded 4K container-lift plate via unified CH05_PLATES builder (zero raw PIL)."""
    return CH05_PLATES.plate2(
        "container_lift.jpg",
        crop=(0.025, 0.125, 0.975, 0.925),
        focus=(0.5, 0.5),
        darken=darken,
        tint=tint,
        sat=sat,
        blur=blur,
        scrims=(
            ("top", 0.84, 0.46),
            ("bottom", 0.88, 0.52),
            ("left", 0.65, 0.48),
            ("right", 0.65, 0.48),
        ),
    )


# ------------------------------------------------------------------ S31


class S31Accounts2025(ShotScene):
    """Central Bank 2025 bank-selling rate (1,310 IQD/USD) over dollar bundles plate."""

    def construct(self):
        plate_mob = CH05_PLATES.plate(
            "extra-sources/s31-dollar-bundles-pexels-john-guccione.jpg",
            focus=(0.5, 0.45),
            darken=0.46,
            tint=0.28,
            scrims=(
                ("bottom", 0.88, 0.50),
                ("top", 0.82, 0.46),
                ("left", 0.68, 0.48),
                ("right", 0.68, 0.48),
            ),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "سعر بيع المركزي للمصارف",
            accent=GOLD,
            title_size=46,
        )

        rate_kpi = kpi_badge(
            "1,310",
            "سعر 2025",
            unit="دينار",
            accent=GOLD,
            icon_name="bank2",
            value_size=46,
            label_size=38,
            width=5.20,
            opacity=0.80,
        )
        context_card = glass_card(
            "أساس الحساب",
            body="السعر الرسمي لتحويل الإيرادات.",
            accent=TEAL,
            icon_name="calculator-fill",
            width=5.30,
            min_height=2.0,
            title_size=38,
            body_size=38,
            opacity=0.78,
            accent_bar="right",
        )
        row = card_row([rate_kpi, context_card], buff=0.22)
        grid.place_in_body(row, header_mob=hdr, gap=0.18)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s31.label"),
                (rate_kpi, "zoom", "s31.hero"),
                (context_card, "up", "s31.unit"),
            ],
        )


# ------------------------------------------------------------------ S32


class S32OilShare(ShotScene):
    """3D RTL radial gauge (88% oil vs 12% non-oil) with stacked 2025 revenue KPIs."""

    def construct(self):
        plate_mob = CH05_PLATES.plate(
            "oilfield.jpg",
            focus=(0.5, 0.45),
            darken=0.46,
            tint=0.30,
            scrims=(
                ("top", 0.86, 0.48),
                ("left", 0.84, 0.54),
                ("right", 0.72, 0.48),
                ("bottom", 0.88, 0.52),
            ),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "النفط يغطي أغلب الإيرادات",
            accent=GOLD,
            title_size=48,
        )

        oil_gauge = gauge_rtl(
            OIL_REVENUE_SHARE_PERCENT,
            "النفط 2025",
            radius=1.42,
            stroke_width=20.0,
            color=GOLD,
            track_color=TEAL,
            value_size=48,
            label_size=38,
        )

        breakdown = glass_card(
            "إيرادات 2025 (د.ع)",
            bullets=[
                "النفط: 109 تريليون",
                "غير النفط: 15 تريليون",
            ],
            accent=GOLD,
            icon_name="fuel-pump-fill",
            width=6.80,
            min_height=2.1,
            height_budget=2.9,
            title_size=40,
            body_size=38,
            single_line_bullets=True,
            opacity=0.90,
            accent_bar="right",
        )
        grid.split(oil_gauge, breakdown, buff=0.44, header_mob=hdr, gap=0.18, equalize_heights=False)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s32.ring"),
                (oil_gauge, "grow", "s32.centre"),
                (breakdown, "up", "s32.leader"),
            ],
        )


# ------------------------------------------------------------------ S33


class S33NonOilTotal(ShotScene):
    """~15T IQD (~$11.5B) non-oil revenue total vs impossible $840M ceiling share."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "portcrane.jpg",
            focus=(0.5, 0.42),
            darken=0.44,
            tint=0.32,
            sat=0.80,
            blur=2.6,
            scrims=(
                ("top", 0.84, 0.48),
                ("right", 0.74, 0.50),
                ("left", 0.74, 0.50),
                ("bottom", 0.88, 0.52),
            ),
            glow=(0.5, 0.38, (45, 212, 191), 32),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الإيرادات غير النفطية والمقارنة",
            accent=TEAL,
            title_size=48,
        )

        kpis = kpi_row_rtl(
            [
                {
                    "value": "15",
                    "unit": "تريليون د.ع",
                    "label": "غير نفطي",
                    "accent": TEAL,
                    "value_color": TEAL,
                    "unit_color": C.CREAM,
                    "icon_name": "cash-stack",
                    "value_size": 40,
                    "label_size": 38,
                    "width": 5.58,
                },
                {
                    "value": "11.5",
                    "unit": "مليار",
                    "label": "بالدولار",
                    "accent": GOLD,
                    "value_color": GOLD,
                    "unit_color": C.CREAM,
                    "icon_name": "bank2",
                    "value_size": 40,
                    "label_size": 38,
                    "width": 5.35,
                },
            ],
            buff=0.18,
            max_width=11.30,
            opacity=0.90,
        )

        non_oil_pct = round((IMPOSSIBLE_TAX_CEILING_MILLIONS / 11500.0) * 100.0, 1)
        oil_pct = round((IMPOSSIBLE_TAX_CEILING_MILLIONS / 83200.0) * 100.0, 1)
        shares_chart = bar_chart_rtl(
            [
                ("فرض المستحيل من غير النفطية", non_oil_pct, f"{round(non_oil_pct)}%", GOLD),
                ("فرض المستحيل من إيراد النفط", oil_pct, f"{round(oil_pct)}%", CORAL),
            ],
            max_value=100.0,
            width=10.6,
            bar_height=0.18,
            row_buff=0.16,
            label_size=38,
            is_percent=True,
        )
        body = rtl_stack(kpis, shares_chart, buff=0.34, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.18)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s33.year"),
                (kpis.badges[0], "zoom", "s33.hero"),
                (kpis.badges[1], "zoom", "s33.approx"),
                (shares_chart, "up", "s33.customs"),
            ],
        )


# ------------------------------------------------------------------ S33b


class S33bHalfOilDay(ShotScene):
    """Honest-scale RTL bars: $228M oil day vs $114M half day vs $84M annual profit tax."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s33b_half_oil_day_export.jpg",
            focus=(0.5, 0.45),
            darken=0.34,
            tint=0.38,
            sat=0.85,
            blur=2.8,
            scrims=(("top", 0.88, 0.50), ("bottom", 0.90, 0.52)),
            glow=(0.62, 0.40, (240, 180, 41), 24),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "أقل من نصف يوم نفطي واحد",
            accent=GOLD,
            title_size=48,
        )

        chart = bar_chart_rtl(
            [
                ("إيراد يوم نفطي واحد", 228, "228M", GOLD),
                ("نصف يوم نفطي", 114, "114M", TEAL),
                (f"ضريبة الأرباح (هامش {ar_numeric_expr('10%')})", PROFIT_TAX_LOW_MILLIONS, f"{PROFIT_TAX_LOW_MILLIONS}M", SKY),
            ],
            max_value=228.0,
            width=10.4,
            bar_height=0.18,
            row_buff=0.12,
            label_size=38,
        )
        takeaway = icon_label_block(
            "أقل من نصف يوم نفطي بالسنة",
            icon_name="exclamation-triangle-fill",
            accent=CORAL,
            title_size=38,
            max_width=10.4,
            with_badge=False,
        )
        body = rtl_stack(chart, takeaway, buff=0.22, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.14)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s33b.day"),
                (chart.rows[0], "right", "s33b.day"),
                (chart.rows[1], "right", "s33b.half"),
                (chart.rows[2], "right", "s33b.tax"),
                (takeaway, "up", "s33b.half"),
            ],
        )
        _play_cta_beat(
            self,
            "rehook.ch05_customs_reality",
            "والكمارك وحدها شكد تطلع؟",
            word_timestamps=None,
        )


# ------------------------------------------------------------------ S34


class S34CustomsAlone(ShotScene):
    """Customs alone 2025: 2.4-2.6T IQD (> $1.8B) — first threshold to surpass."""

    def construct(self):
        plate_mob = container_plate()
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الكمارك وحدها العتبة الأولى",
            accent=GOLD,
            title_size=48,
        )

        kpis = kpi_row_rtl(
            [
                {
                    "value": CUSTOMS_REVENUE_IQD_RANGE_AR.split()[0],
                    "unit": "تريليون د.ع",
                    "label": "كمارك 2025",
                    "accent": GOLD,
                    "value_color": GOLD,
                    "unit_color": C.CREAM,
                    "value_size": 42,
                    "label_size": 38,
                    "width": 5.85,
                },
                {
                    "value": f"+{CUSTOMS_REVENUE_USD_FLOOR_BILLIONS:.1f}",
                    "unit": "مليار",
                    "label": "بالدولار",
                    "accent": TEAL,
                    "value_color": TEAL,
                    "unit_color": C.CREAM,
                    "value_size": 42,
                    "label_size": 38,
                    "width": 5.15,
                },
            ],
            buff=0.24,
            max_width=11.30,
            opacity=0.90,
        )
        threshold_note = icon_label_block(
            "العتبة الأولى بعد النفط",
            icon_name="exclamation-circle-fill",
            accent=GOLD,
            title_size=38,
            max_width=10.4,
            with_badge=False,
        )
        body = rtl_stack(kpis, threshold_note, buff=0.34, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.18)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s34.cables"),
                (kpis.badges[0], "zoom", "s34.box"),
                (kpis.badges[1], "zoom", "s34.approx"),
                (threshold_note, "up", "s34.quay_gold"),
            ],
        )


# ------------------------------------------------------------------ S35


class S35FarFromSecond(ShotScene):
    """Honest-scale comparison: customs >$1,800M vs reported saving $150M vs tax $84M."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s35_digital_vs_oil_gap.jpg",
            focus=(0.5, 0.45),
            darken=0.38,
            tint=0.34,
            sat=0.60,
            blur=3.4,
            scrims=(("top", 0.84, 0.46), ("bottom", 0.88, 0.50)),
            glow=(0.72, 0.35, (240, 180, 41), 32),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الفجوة عن عتبة الكمارك",
            accent=GOLD,
            title_size=46,
        )

        customs_m = int(CUSTOMS_REVENUE_USD_FLOOR_BILLIONS * 1000)
        chart = bar_chart_rtl(
            [
                ("كمارك 2025 (أكثر من)", customs_m, f"{CUSTOMS_REVENUE_USD_FLOOR_BILLIONS:.1f}B", GOLD),
                ("توفير منقول (ليس إيراداً)", 150, "150M", TEAL),
                (f"ضريبة افتراضية (هامش {ar_numeric_expr('10%')})", PROFIT_TAX_LOW_MILLIONS, f"{PROFIT_TAX_LOW_MILLIONS}M", SKY),
            ],
            max_value=float(customs_m),
            width=10.4,
            bar_height=0.20,
            row_buff=0.14,
            label_size=38,
        )
        note = icon_label_block(
            "التوفير لا يُجمع مع الضريبة",
            icon_name="exclamation-circle-fill",
            accent=CORAL,
            title_size=38,
            max_width=10.4,
        )
        body = rtl_stack(chart, note, buff=0.20, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.20)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s35.title"),
                (chart.rows[0], "right", "s35.tower"),
                (chart.rows[1], "right", "s35.saving"),
                (chart.rows[2], "right", "s35.tax"),
                (note, "up", "s35.tower_lab"),
            ],
        )
        _play_cta_beat(
            self,
            "cta.midroll_subscribe",
            "اشتركوا من هسه للمقارنة",
            word_timestamps=None,
        )


# ------------------------------------------------------------------ S36


class S36WhyMinistry(ShotScene):
    """Conclusion of Test 1: useful return, but not second after oil under narrow definition."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s36_why_ministry_born.jpg",
            focus=(0.5, 0.42),
            darken=0.46,
            tint=0.32,
            sat=0.82,
            blur=2.6,
            scrims=(
                ("top", 0.86, 0.46),
                ("bottom", 0.88, 0.48),
                ("left", 0.72, 0.48),
                ("right", 0.72, 0.48),
            ),
            glow=(0.76, 0.42, (240, 180, 41), 44),
            w=3840,
            h=2160,
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "عائد مفيد.. لكنه ليس الثاني",
            accent=GOLD,
            title_size=42,
        )

        cols = comparison_columns(
            "العائد",
            "المستهدف",
            right_items=[
                "عائد ضريبي مفيد",
                "يحتاج منهجية",
            ],
            left_items=[
                "أقل من نصف يوم",
                "بعيد عن الكمارك",
            ],
            right_accent=TEAL,
            left_accent=CORAL,
            right_icon="check-circle-fill",
            left_icon="triangle-exclamation",
            col_width=5.35,
            min_height=1.8,
            height_budget=2.6,
            buff=0.30,
            opacity=0.80,
        )
        grid.place_in_body(cols, header_mob=hdr, gap=0.12)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s36.promise"),
                (cols.right_col, "right", "s36.useful"),
                (cols.left_col, "up", "s36.second"),
            ],
        )
