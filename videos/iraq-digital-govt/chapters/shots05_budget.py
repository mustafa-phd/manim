"""Chapter 05 (S31–S36) — 2025 fiscal reality check & 'second after oil' audit.

Studio-grade RTL documentary layouts commanding the full 80% safe area
(11.38 × 5.75 units, strict 10% margins), primary-right > secondary-left
visual hierarchy, native 3D gauges, honest-scale RTL bars, and zero box clutter
or wrapped bullets.
"""
from __future__ import annotations

from episode_facts import (
    CUSTOMS_REVENUE_IQD_RANGE_AR,
    CUSTOMS_REVENUE_USD_FLOOR_BILLIONS,
    IMPOSSIBLE_TAX_CEILING_MILLIONS,
    OIL_REVENUE_SHARE_PERCENT,
    PROFIT_TAX_LOW_MILLIONS,
)
from manim import DOWN, LEFT, RIGHT, Dot, Line, Rectangle, VGroup

from chapters._helpers import (
    CH05_PLATES,
    ar_title,
    bar_chart_rtl,
    rtl_grid,
    rtl_row,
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
from components.badges import bignum
from components.three_d import radial_gauge_3d
from components.tokens import C
from pipeline.common import CORAL, GOLD, SKY, TEAL

CREAM = C.CREAM


def _accent_rail(height: float, color: str, width: float = 0.08) -> Rectangle:
    """Clean vertical editorial accent bar (no box clutter)."""
    return Rectangle(
        width=width,
        height=height,
        fill_color=color,
        fill_opacity=0.95,
        stroke_width=0,
    )


def _hairline(width: float, color: str = GOLD, opacity: float = 0.45) -> Line:
    """Subtle horizontal editorial separator."""
    return Line(
        LEFT * (width / 2.0),
        RIGHT * (width / 2.0),
        color=color,
        stroke_width=2.2,
        stroke_opacity=opacity,
    )


def _bullet_line(text: str, accent: str, max_width: float, size: int = 38) -> VGroup:
    """Strictly single-line RTL editorial bullet with crisp color dot (zero wrap)."""
    dot = Dot(radius=0.075, color=accent)
    lbl = ar_title(
        text,
        size=size,
        color=CREAM,
        max_width=max_width - 0.34,
        alignment="RIGHT",
        max_lines=1,
        strict_single_line=True,
    )
    return rtl_row(dot, lbl, buff=0.18)


def _takeaway_strip(text: str, accent: str, width: float = 11.38) -> VGroup:
    """Full-width bottom editorial takeaway anchored by a crisp right accent bar."""
    lbl = ar_title(
        text,
        size=40,
        color=CREAM,
        max_width=width - 0.55,
        alignment="RIGHT",
        max_lines=1,
        strict_single_line=True,
    )
    bar = _accent_rail(max(0.68, float(lbl.height) + 0.14), accent, width=0.10)
    row = rtl_row(bar, lbl, buff=0.26)
    rule = _hairline(width, color=accent, opacity=0.38)
    grp = VGroup(rule, row).arrange(DOWN, buff=0.22, aligned_edge=RIGHT)
    return grp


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
    """Central Bank 2025 bank-selling rate (1,310 IQD/USD) in an asymmetric RTL split."""

    def construct(self):
        plate_mob = CH05_PLATES.plate(
            "extra-sources/s31-dollar-bundles-pexels-john-guccione.jpg",
            focus=(0.5, 0.45),
            darken=0.52,
            tint=0.34,
            scrims=(
                ("bottom", 0.90, 0.54),
                ("top", 0.86, 0.48),
                ("left", 0.72, 0.50),
                ("right", 0.72, 0.50),
            ),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "سعر بيع المركزي للمصارف",
            accent=GOLD,
            title_size=48,
        )

        # Primary hero on RIGHT (larger, commanding)
        hero_num = bignum("1,310", size=84, color=GOLD)
        hero_unit = ar_title(
            "دينار لكل دولار",
            size=42,
            color=CREAM,
            max_width=5.8,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        hero_sub = ar_title(
            "السعر الرسمي 2025",
            size=38,
            color=TEAL,
            max_width=5.8,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        right_stack = rtl_stack(hero_num, hero_unit, hero_sub, buff=0.28, aligned_edge=RIGHT)
        right_rail = _accent_rail(max(3.1, float(right_stack.height) + 0.30), GOLD, width=0.11)
        primary = rtl_row(right_rail, right_stack, buff=0.34)

        # Vertical split divider
        sep = _accent_rail(3.4, GOLD, width=0.03)
        sep.set_fill(opacity=0.40)

        # Secondary context on LEFT (smaller, single-line statements)
        sec_title = ar_title(
            "أساس الحساب",
            size=42,
            color=TEAL,
            max_width=4.8,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        sec_line1 = _bullet_line("تحويل للدولار", TEAL, max_width=5.1, size=38)
        sec_line2 = _bullet_line("مقياس موحّد", GOLD, max_width=5.1, size=38)
        secondary = rtl_stack(sec_title, sec_line1, sec_line2, buff=0.34, aligned_edge=RIGHT)

        split = rtl_row(primary, sep, secondary, buff=0.42)
        grid.place_in_body(split, header_mob=hdr, gap=0.28)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s31.label"),
                (primary, "zoom", "s31.hero"),
                (sep, "grow", "s31.unit"),
                (secondary, "up", "s31.unit"),
            ],
        )


# ------------------------------------------------------------------ S32


class S32OilShare(ShotScene):
    """Hero 3D RTL radial gauge (88% oil vs 12% non-oil) + clean typographic breakdown."""

    def construct(self):
        plate_mob = CH05_PLATES.plate(
            "oilfield.jpg",
            focus=(0.5, 0.45),
            darken=0.52,
            tint=0.34,
            scrims=(
                ("top", 0.88, 0.50),
                ("left", 0.88, 0.58),
                ("right", 0.78, 0.52),
                ("bottom", 0.90, 0.54),
            ),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "النفط يغطي أغلب الإيرادات",
            accent=GOLD,
            title_size=48,
        )

        # Commanding 3D radial gauge on RIGHT (primary)
        oil_gauge = radial_gauge_3d(
            OIL_REVENUE_SHARE_PERCENT / 100.0,
            outer_radius=1.82,
            inner_radius=1.28,
            depth=0.36,
            color=GOLD,
            track_color=TEAL,
            center_label=f"{OIL_REVENUE_SHARE_PERCENT}%",
            subtitle="حصة النفط 2025",
            label_size=64,
            subtitle_size=38,
            tilt_deg=(18.0, 0.0),
        )

        # Clean unboxed editorial breakdown on LEFT (secondary)
        sec_hdr = ar_title(
            "إيرادات 2025 بالدينار",
            size=42,
            color=GOLD,
            max_width=6.2,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        oil_val = bignum("109", size=58, color=GOLD)
        oil_lbl = ar_title(
            "تريليون · النفط",
            size=38,
            color=CREAM,
            max_width=4.6,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        oil_row = rtl_row(oil_val, oil_lbl, buff=0.26)

        nonoil_val = bignum("15", size=54, color=TEAL)
        nonoil_lbl = ar_title(
            "تريليون · غير النفط",
            size=38,
            color=CREAM,
            max_width=4.9,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        nonoil_row = rtl_row(nonoil_val, nonoil_lbl, buff=0.26)

        div = _hairline(6.0, color=GOLD, opacity=0.40)
        breakdown = rtl_stack(sec_hdr, div, oil_row, nonoil_row, buff=0.30, aligned_edge=RIGHT)
        rail = _accent_rail(float(breakdown.height) + 0.16, GOLD, width=0.08)
        left_zone = rtl_row(rail, breakdown, buff=0.30)

        split = rtl_row(oil_gauge, left_zone, buff=0.62)
        grid.place_in_body(split, header_mob=hdr, gap=0.20)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s32.ring"),
                (oil_gauge, "grow", "s32.centre"),
                (left_zone, "up", "s32.leader"),
            ],
        )


# ------------------------------------------------------------------ S33


class S33NonOilTotal(ShotScene):
    """~15T IQD (~$11.5B) non-oil revenue total vs impossible $840M ceiling share."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "portcrane.jpg",
            focus=(0.5, 0.42),
            darken=0.50,
            tint=0.34,
            sat=0.76,
            blur=2.6,
            scrims=(
                ("top", 0.86, 0.50),
                ("right", 0.78, 0.52),
                ("left", 0.78, 0.52),
                ("bottom", 0.90, 0.54),
            ),
            glow=(0.5, 0.38, (45, 212, 191), 28),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الإيرادات غير النفطية والمقارنة",
            accent=TEAL,
            title_size=48,
        )

        # Top asymmetric editorial KPI band (no boxes!)
        p_num = bignum("15", size=66, color=TEAL)
        p_unit = ar_title(
            "تريليون د.ع",
            size=40,
            color=CREAM,
            max_width=4.6,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        primary_kpi = rtl_row(_accent_rail(1.05, TEAL, width=0.10), p_num, p_unit, buff=0.24)

        s_num = bignum("$11.5B", size=56, color=GOLD)
        s_unit = ar_title(
            "بالدولار",
            size=38,
            color=CREAM,
            max_width=3.2,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        secondary_kpi = rtl_row(_accent_rail(0.95, GOLD, width=0.08), s_num, s_unit, buff=0.22)

        sep = _accent_rail(1.10, GOLD, width=0.03)
        sep.set_fill(opacity=0.40)
        top_strip = rtl_row(primary_kpi, sep, secondary_kpi, buff=0.38)

        # Full-width 11.38 proportional RTL bars
        non_oil_pct = round((IMPOSSIBLE_TAX_CEILING_MILLIONS / 11500.0) * 100.0, 1)
        oil_pct = round((IMPOSSIBLE_TAX_CEILING_MILLIONS / 83200.0) * 100.0, 1)
        shares_chart = bar_chart_rtl(
            [
                ("فرض المستحيل من غير النفطية", non_oil_pct, f"{round(non_oil_pct)}%", GOLD),
                ("فرض المستحيل من إيراد النفط", oil_pct, f"{round(oil_pct)}%", CORAL),
            ],
            max_value=100.0,
            width=11.10,
            bar_height=0.26,
            row_buff=0.30,
            label_size=38,
            is_percent=True,
        )
        body = rtl_stack(top_strip, _hairline(11.10, TEAL, 0.35), shares_chart, buff=0.38, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.22)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s33.year"),
                (primary_kpi, "zoom", "s33.hero"),
                (secondary_kpi, "zoom", "s33.approx"),
                (shares_chart, "up", "s33.customs"),
            ],
        )


# ------------------------------------------------------------------ S33b


class S33bHalfOilDay(ShotScene):
    """Honest-scale full-width RTL bars: $228M oil day vs $114M half day vs $84M annual profit tax."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s33b_half_oil_day_export.jpg",
            focus=(0.5, 0.45),
            darken=0.42,
            tint=0.38,
            sat=0.80,
            blur=2.8,
            scrims=(("top", 0.88, 0.50), ("bottom", 0.90, 0.54)),
            glow=(0.62, 0.40, (240, 180, 41), 22),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "أقل من نصف يوم نفطي واحد",
            accent=GOLD,
            title_size=48,
        )

        chart = bar_chart_rtl(
            [
                ("إيراد يوم نفطي واحد", 228, "$228M", GOLD),
                ("نصف يوم نفطي", 114, "$114M", TEAL),
                (
                    f"ضريبة الأرباح (هامش {ar_numeric_expr('10%')})",
                    PROFIT_TAX_LOW_MILLIONS,
                    f"${PROFIT_TAX_LOW_MILLIONS}M",
                    SKY,
                ),
            ],
            max_value=228.0,
            width=11.10,
            bar_height=0.20,
            row_buff=0.12,
            label_size=38,
        )
        takeaway = _takeaway_strip("أقل من نصف يوم نفطي بالسنة", CORAL, width=11.10)
        body = rtl_stack(chart, takeaway, buff=0.20, aligned_edge=RIGHT)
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
        plate_mob = container_plate(darken=0.46)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الكمارك وحدها العتبة الأولى",
            accent=GOLD,
            title_size=48,
        )

        # Primary hero on RIGHT
        iqd_num = bignum(CUSTOMS_REVENUE_IQD_RANGE_AR.split()[0], size=76, color=GOLD)
        iqd_unit = ar_title(
            "تريليون د.ع",
            size=42,
            color=CREAM,
            max_width=5.8,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        iqd_sub = ar_title(
            "كمارك 2025",
            size=38,
            color=GOLD,
            max_width=5.8,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        r_stack = rtl_stack(iqd_num, iqd_unit, iqd_sub, buff=0.24, aligned_edge=RIGHT)
        primary = rtl_row(_accent_rail(max(2.9, float(r_stack.height) + 0.2), GOLD, width=0.11), r_stack, buff=0.32)

        sep = _accent_rail(3.0, GOLD, width=0.03)
        sep.set_fill(opacity=0.40)

        # Secondary on LEFT
        usd_num = bignum(f"+${CUSTOMS_REVENUE_USD_FLOOR_BILLIONS:.1f}B", size=60, color=TEAL)
        usd_sub = ar_title(
            "مليار دولار",
            size=38,
            color=CREAM,
            max_width=4.6,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        l_stack = rtl_stack(usd_num, usd_sub, buff=0.28, aligned_edge=RIGHT)
        secondary = rtl_row(_accent_rail(max(2.1, float(l_stack.height) + 0.16), TEAL, width=0.08), l_stack, buff=0.28)

        split = rtl_row(primary, sep, secondary, buff=0.44)
        threshold_note = _takeaway_strip("العتبة الأولى التي يجب تجاوزها بعد النفط", GOLD, width=11.38)
        body = rtl_stack(split, threshold_note, buff=0.44, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.24)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s34.cables"),
                (primary, "zoom", "s34.box"),
                (secondary, "zoom", "s34.approx"),
                (threshold_note, "up", "s34.quay_gold"),
            ],
        )


# ------------------------------------------------------------------ S35


class S35FarFromSecond(ShotScene):
    """Honest-scale full-width comparison: customs >$1,800M vs reported saving $150M vs tax $84M."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s35_digital_vs_oil_gap.jpg",
            focus=(0.5, 0.45),
            darken=0.44,
            tint=0.36,
            sat=0.58,
            blur=3.2,
            scrims=(("top", 0.86, 0.48), ("bottom", 0.90, 0.52)),
            glow=(0.72, 0.35, (240, 180, 41), 26),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الفجوة عن عتبة الكمارك",
            accent=GOLD,
            title_size=48,
        )

        customs_m = int(CUSTOMS_REVENUE_USD_FLOOR_BILLIONS * 1000)
        chart = bar_chart_rtl(
            [
                ("كمارك 2025 (أكثر من)", customs_m, f"${CUSTOMS_REVENUE_USD_FLOOR_BILLIONS:.1f}B", GOLD),
                ("توفير منقول (ليس إيراداً)", 150, "$150M", TEAL),
                (
                    f"ضريبة افتراضية (هامش {ar_numeric_expr('10%')})",
                    PROFIT_TAX_LOW_MILLIONS,
                    f"${PROFIT_TAX_LOW_MILLIONS}M",
                    SKY,
                ),
            ],
            max_value=float(customs_m),
            width=11.10,
            bar_height=0.26,
            row_buff=0.22,
            label_size=38,
        )
        note = _takeaway_strip("التوفير لا يُجمع مع الضريبة كإيراد جديد", CORAL, width=11.10)
        body = rtl_stack(chart, note, buff=0.34, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.18)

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
    """Conclusion of Test 1: useful return, but not second after oil (clean editorial split)."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s36_why_ministry_born.jpg",
            focus=(0.5, 0.45),
            darken=0.56,
            tint=0.36,
            sat=0.75,
            blur=2.6,
            scrims=(
                ("top", 0.88, 0.50),
                ("bottom", 0.90, 0.52),
                ("left", 0.76, 0.52),
                ("right", 0.76, 0.52),
            ),
            glow=(0.76, 0.42, (240, 180, 41), 32),
            w=3840,
            h=2160,
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "عائد مفيد.. لكنه ليس الثاني",
            accent=GOLD,
            title_size=48,
        )

        # Primary column on RIGHT (TEAL)
        r_head = ar_title(
            "العائد الضريبي",
            size=46,
            color=TEAL,
            max_width=5.2,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        r_b1 = _bullet_line("عائد ضريبي مفيد", TEAL, max_width=5.2, size=38)
        r_b2 = _bullet_line("يحتاج منهجية", TEAL, max_width=5.2, size=38)
        r_stack = rtl_stack(r_head, _hairline(4.8, TEAL, 0.5), r_b1, r_b2, buff=0.26, aligned_edge=RIGHT)
        right_col = rtl_row(_accent_rail(float(r_stack.height) + 0.16, TEAL, width=0.11), r_stack, buff=0.30)

        sep = _accent_rail(3.0, GOLD, width=0.03)
        sep.set_fill(opacity=0.40)

        # Secondary column on LEFT (CORAL)
        l_head = ar_title(
            "لكن ليس الثاني",
            size=44,
            color=CORAL,
            max_width=5.1,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        l_b1 = _bullet_line("أقل من نصف يوم", CORAL, max_width=5.1, size=38)
        l_b2 = _bullet_line("بعيد عن الكمارك", CORAL, max_width=5.1, size=38)
        l_stack = rtl_stack(l_head, _hairline(4.7, CORAL, 0.5), l_b1, l_b2, buff=0.26, aligned_edge=RIGHT)
        left_col = rtl_row(_accent_rail(float(l_stack.height) + 0.16, CORAL, width=0.09), l_stack, buff=0.28)

        split = rtl_row(right_col, sep, left_col, buff=0.38)
        verdict = _takeaway_strip("هل تحتاج هذه النتيجة وزارة مستقلة؟", GOLD, width=11.38)
        body = rtl_stack(split, verdict, buff=0.30, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.24)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s36.promise"),
                (right_col, "right", "s36.useful"),
                (left_col, "up", "s36.second"),
                (verdict, "up", "s36.second"),
            ],
        )
