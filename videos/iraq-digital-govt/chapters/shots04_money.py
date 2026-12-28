"""Chapter 4 (S21–S29b) — Studio Documentary Ground-Up RTL Rebuild.

Covers Goal 4 (e-commerce volume jump $4.0B -> $5.5B -> $5.6B, IQD unit-error
conversion at 1,310, offshore tax gap, constitutional tax rule, social-media ad
outflow with MP Youssef Al-Kilabi portrait, pass-through cost to citizens,
cash-on-delivery market reality, $150M saving claim with Mustafa Al-Mousawi
portrait, sales vs profit distinction, $84M/$168M tax math, and the $840M
impossible ceiling) using full-80%-width editorial typography, vertical dividers,
and true-3D Manim charts/gauges on `RTLGrid`.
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
    REPORTED_SAVINGS_SHORT_AR,
)
from manim import DOWN, LEFT, ORIGIN, RIGHT, UP, Dot, Group, Line, Rectangle, VGroup

from chapters._helpers import (
    CH02_PLATES,
    ar_title,
    bar_chart_rtl,
    chapter_plate,
    framed_portrait_clean,
    gauge_rtl,
    pct_value,
    play_pill_rehook as _play_rehook_beat,
    progress_bar_rtl,
    rtl_grid,
    rtl_row,
    rtl_stack,
    shot_bignum,
)
from chapters._helpers import (
    show_cued as show,
)
from components import ShotScene
from components.arabic import ar_numeric_expr
from components.realmedia import card as photo_card
from components.tokens import C, text_color, ui_color
from pipeline.common import CORAL, GOLD, SKY, TEAL

_ch04_plate = partial(chapter_plate, tint=0.30, sat=1.06)


def _ch04_bullet_line(text: str, accent: str, max_width: float, size: int = 38) -> VGroup:
    """Single-line RTL editorial bullet with crisp dot marker."""
    col = ui_color(accent, C.BG)
    dot = Dot(radius=0.075, color=col, fill_opacity=0.95)
    lbl = ar_title(
        text,
        size=size,
        color=text_color(C.CREAM, C.BG),
        max_width=max_width - 0.34,
        alignment="RIGHT",
        max_lines=1,
        strict_single_line=True,
    )
    return rtl_row(dot, lbl, buff=0.20)


def _ch04_editorial_panel(
    heading: str,
    bullets: list[str],
    *,
    accent: str,
    width: float = 5.36,
    heading_size: int = 44,
    body_size: int = 38,
    hero_mob=None,
) -> VGroup:
    """Unboxed RTL documentary column with right-edge accent rail and crisp hairline."""
    col = ui_color(accent, C.BG)
    inner_w = width - 0.36
    parts = []
    if hero_mob is not None:
        parts.append(hero_mob)
    head_mob = ar_title(
        heading,
        size=heading_size,
        color=text_color(C.CREAM if hero_mob is not None else col, C.BG),
        max_width=inner_w,
        alignment="RIGHT",
        max_lines=1,
        strict_single_line=True,
    )
    parts.append(head_mob)
    rule = Line(ORIGIN, LEFT * inner_w, color=col, stroke_width=3.0, stroke_opacity=0.80)
    parts.append(rule)
    for item in bullets:
        parts.append(_ch04_bullet_line(item, accent, inner_w, size=body_size))
    content = rtl_stack(*parts, buff=0.22, aligned_edge=RIGHT)
    rail = Rectangle(
        width=0.09,
        height=max(2.6, float(content.height) + 0.16),
        fill_color=col,
        fill_opacity=0.92,
        stroke_width=0,
    )
    panel = rtl_row(rail, content, buff=0.24, aligned_edge=UP)
    panel.content = content
    panel.rail = rail
    return panel


def _ch04_editorial_split(right_panel: VGroup, left_panel: VGroup, *, buff: float = 0.32) -> Group:
    """Full-width 80% safe-area two-column editorial split with center hairline."""
    div_h = max(float(right_panel.height), float(left_panel.height))
    divider = Line(
        ORIGIN,
        DOWN * div_h,
        color=ui_color(C.BORDER, C.BG),
        stroke_width=2.0,
        stroke_opacity=0.55,
    )
    row = rtl_row(right_panel, divider, left_panel, buff=buff, aligned_edge=UP)
    row.right_col = right_panel
    row.left_col = left_panel
    row.divider = divider
    return row


def _step_column(
    num_text: str,
    label: str,
    *,
    accent: str,
    width: float = 3.54,
    unit: str | None = None,
    num_size: int = 58,
) -> VGroup:
    """Unboxed RTL architectural metric/step column with right accent rail."""
    col = ui_color(accent, C.BG)
    inner_w = width - 0.30
    num_mob = shot_bignum(num_text, size=num_size, color=text_color(col, C.BG))
    if unit:
        unit_mob = ar_title(
            unit,
            size=38,
            color=text_color(C.CREAM, C.BG),
            max_width=inner_w * 0.55,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        top_line = rtl_row(num_mob, unit_mob, buff=0.14)
    else:
        top_line = num_mob
    rule = Line(ORIGIN, LEFT * inner_w, color=col, stroke_width=3.0, stroke_opacity=0.80)
    lbl_mob = ar_title(
        label,
        size=38,
        color=text_color(C.CREAM, C.BG),
        max_width=inner_w,
        alignment="RIGHT",
        max_lines=1,
        strict_single_line=True,
    )
    body = rtl_stack(top_line, rule, lbl_mob, buff=0.18, aligned_edge=RIGHT)
    rail = Rectangle(
        width=0.09,
        height=float(body.height) + 0.12,
        fill_color=col,
        fill_opacity=0.92,
        stroke_width=0,
    )
    return rtl_row(rail, body, buff=0.20, aligned_edge=UP)


# ------------------------------------------------------------------ S21


class S21TradeJump(ShotScene):
    """Three shifting e-commerce volume figures ($4.0B -> $5.5B -> $5.6B)
    without published methodology."""

    def construct(self):
        plate_mob = _ch04_plate(
            "ch05_07/terminal_cranes.jpg",
            darken=0.36,
            tint=0.40,
            focus=(0.5, 0.42),
            blur=4,
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "تقديرات التجارة الإلكترونية",
            accent=GOLD,
            title_size=48,
        )
        chart = bar_chart_rtl(
            [
                ("تشرين الأول 2026", 4.0, "4.0B", SKY),
                ("4 تشرين الثاني 2026", 5.5, "5.5B", TEAL),
                ("23 تشرين الثاني 2026", ECOMMERCE_SALES_BILLIONS, f"{ECOMMERCE_SALES_BILLIONS:.1f}B", GOLD),
            ],
            max_value=6.0,
            width=11.30,
            bar_height=0.24,
            row_buff=0.14,
            label_size=38,
        )
        sep = Line(ORIGIN, LEFT * 11.30, color=ui_color(GOLD, C.BG), stroke_width=2.5, stroke_opacity=0.75)
        note = ar_title(
            "ثلاثة تقديرات بلا منهجية منشورة",
            size=38,
            color=text_color(GOLD, C.BG),
            max_width=11.30,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        body = rtl_stack(chart, sep, note, buff=0.18, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.16)
        show(
            self,
            "S21",
            plate_mob,
            None,
            [
                ("أربعة", Group(hdr, chart.rows[0]), "rise"),
                ("خمسة", chart.rows[1], "rise"),
                ("وستمية", Group(chart.rows[2], sep, note), "pop"),
            ],
        )


# ------------------------------------------------------------------ S21b


class S21bDinarConversion(ShotScene):
    """IQD unit-error proof: 5.6B IQD / 1,310 official CBI rate = ~$4.3M USD."""

    def construct(self):
        plate_mob = _ch04_plate(
            "s21b_dinar_exchange_rate.jpg",
            darken=0.38,
            tint=0.34,
            focus=(0.45, 0.45),
            blur=3,
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الدينار خطأ وحدة بالنقل",
            accent=CORAL,
            title_size=48,
        )
        c1 = _step_column("5.6", "بالدينار", unit="مليار", accent=CORAL, width=3.54, num_size=50)
        c2 = _step_column("1,310", "المركزي", unit="د.ع", accent=TEAL, width=3.54, num_size=50)
        c3 = _step_column("4.3", "دولار فقط!", unit="مليون", accent=GOLD, width=3.54, num_size=50)
        row = rtl_row(c1, c2, c3, buff=0.35, aligned_edge=UP)
        sep = Line(ORIGIN, LEFT * 11.32, color=ui_color(GOLD, C.BG), stroke_width=2.5, stroke_opacity=0.75)
        verdict = ar_title(
            "ثبّتوا العملة قبل حساب الإيرادات",
            size=40,
            color=text_color(GOLD, C.BG),
            max_width=11.32,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        body = rtl_stack(row, sep, verdict, buff=0.34, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.26)
        show(
            self,
            "S21b",
            plate_mob,
            None,
            [
                ("الأرجح", hdr, "rise"),
                ("بالدينار", c1, "pop"),
                ("ألف", c2, "rise"),
                ("يساوي", c3, "pop"),
                ("أربعة", Group(sep, verdict), "rise"),
            ],
        )


# ------------------------------------------------------------------ S22


class S22OutsideTax(ShotScene):
    """Offshore operations: e-commerce runs on foreign data centers/apps,
    making it practically outside tax collection (not legally exempt)."""

    def construct(self):
        plate_mob = CH02_PLATES.plate(
            "earth_night.jpg",
            darken=0.42,
            tint=0.24,
            focus=(0.52, 0.42),
            sat=1.14,
            scrims=(("bottom", 0.90, 0.52), ("top", 0.88, 0.44)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "تشتغل من خارج البلاد",
            accent=CORAL,
            title_size=48,
        )
        r_col = _ch04_editorial_panel(
            "التشغيل",
            [
                "بيانات خارج البلد",
                "بلا تمثيل محلي",
            ],
            accent=SKY,
            width=5.36,
        )
        l_col = _ch04_editorial_panel(
            "الضريبة",
            [
                "خارج التحصيل",
                "مو معفية قانوناً",
            ],
            accent=CORAL,
            width=5.36,
        )
        split = _ch04_editorial_split(r_col, l_col, buff=0.32)
        grid.place_in_body(split, header_mob=hdr, gap=0.28)
        show(
            self,
            "S22",
            plate_mob,
            None,
            [
                ("عملياتها", hdr, "rise"),
                ("مراكز", r_col, "rise"),
                ("خارج", None, "none"),
                ("البلاد", Group(split.divider, l_col), "pop"),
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
            darken=0.44,
            tint=0.32,
            crop=(0.02, 0.16, 0.894, 0.814),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "لا ضريبة ولا رسم إلا بقانون",
            accent=CORAL,
            title_size=48,
        )
        r_col = _ch04_editorial_panel(
            "توجّه الوزارة",
            [
                "ضرائب تطبيقات",
                "رسوم عالمية",
            ],
            accent=GOLD,
            width=5.36,
        )
        l_col = _ch04_editorial_panel(
            "نص الدستور",
            [
                "لا جباية إلا بقانون",
                "بلا قيمة مضافة",
            ],
            accent=CORAL,
            width=5.36,
        )
        split = _ch04_editorial_split(r_col, l_col, buff=0.32)
        grid.place_in_body(split, header_mob=hdr, gap=0.28)
        show(
            self,
            "S23",
            plate_mob,
            None,
            [
                ("فرض", hdr, "rise"),
                ("ضرائب", r_col, "rise"),
                ("رسوم", None, "none"),
                ("بقانون", Group(split.divider, l_col), "pop"),
            ],
        )


# ------------------------------------------------------------------ S24


class S24SocialAds(ShotScene):
    """Social-media ad outflow (Meta, TikTok, YouTube) without local offices,
    with uniform 2:3 bordered portrait of MP Youssef Al-Kilabi + Ch04 re-hook."""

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
            title_size=48,
        )
        portrait = framed_portrait_clean(
            "يوسف الكلابي",
            width=2.70,
            height=4.05,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.20),
        )
        info_w = 8.10
        speaker_name = ar_title(
            "يوسف الكلابي",
            size=46,
            color=C.CREAM,
            max_width=info_w,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        speaker_sub = ar_title(
            "تصريح 7 كانون الأول",
            size=38,
            color=text_color(GOLD, C.BG),
            max_width=info_w,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        rule = Line(ORIGIN, LEFT * info_w, color=ui_color(CORAL, C.BG), stroke_width=3.0, stroke_opacity=0.80)
        b1 = _ch04_bullet_line("بلا مكاتب محلية للمنصات", CORAL, info_w, size=38)
        b2 = _ch04_bullet_line("أموال تخرج بلا ضرائب محلية", CORAL, info_w, size=38)
        info = rtl_stack(speaker_name, speaker_sub, rule, b1, b2, buff=0.24, aligned_edge=RIGHT)
        grid.speaker_split(
            portrait,
            info,
            portrait_side="RIGHT",
            buff=0.52,
            header_mob=hdr,
            gap=0.18,
        )
        show(
            self,
            "S24",
            plate_mob,
            None,
            [
                ("إعلانات", hdr, "rise"),
                ("ميديا", info, "rise"),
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
        plate_mob = _ch04_plate(
            "ch05_07/baghdad_path.jpg",
            darken=0.40,
            tint=0.34,
            focus=(0.55, 0.5),
            blur=3,
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "رسم على كل طلب: منو يدفع؟",
            accent=CORAL,
            title_size=48,
        )
        s1 = _step_column("1", "رسم طلب", accent=GOLD, width=3.54, num_size=62)
        s2 = _step_column("2", "توصيل أغلى", accent=CORAL, width=3.54, num_size=62)
        s3 = _step_column("3", "المواطن", accent=TEAL, width=3.54, num_size=62)
        row = rtl_row(s1, s2, s3, buff=0.35, aligned_edge=UP)
        sep = Line(ORIGIN, LEFT * 11.32, color=ui_color(CORAL, C.BG), stroke_width=2.5, stroke_opacity=0.75)
        note = ar_title(
            "بلا ضمان يمنع انتقال الكلفة للمواطن",
            size=40,
            color=text_color(CORAL, C.BG),
            max_width=11.32,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        body = rtl_stack(row, sep, note, buff=0.34, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.26)
        show(
            self,
            "S25",
            plate_mob,
            None,
            [
                ("انفرض", hdr, "rise"),
                ("طلب", s1, "pop"),
                ("تنتقل", s2, "pop"),
                ("المواطن", Group(s3, sep, note), "pop"),
            ],
        )


# ------------------------------------------------------------------ S26


class S26MarketReality(ShotScene):
    """Market reality: social-media sellers collecting cash on delivery
    with no published collection mechanism."""

    def construct(self):
        plate_mob = _ch04_plate(
            "kirkuk_bazaar2.jpg",
            darken=0.38,
            tint=0.34,
            focus=(0.42, 0.6),
            blur=4,
            crop=(0.0, 0.34, 1.0, 1.0),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "بيع السوشال بالكاش",
            accent=GOLD,
            title_size=48,
        )
        panel = _ch04_editorial_panel(
            "شلون تنجمع؟",
            [
                "دفع عند الاستلام",
                "بلا آلية جباية",
                "صفحات غير مسجلة",
            ],
            accent=GOLD,
            width=6.45,
            heading_size=44,
        )
        dinar_img = photo_card(
            "ch02_04/iraqi_dinar_bundles_crop.jpg",
            width=4.35,
            ratio=0.66,
            darken=0.92,
        )
        dinar_lbl = ar_title(
            "الدفع بالكاش",
            size=38,
            color=text_color(GOLD, C.BG),
            max_width=4.40,
            alignment="CENTER",
            max_lines=1,
            strict_single_line=True,
        )
        dinar_photo = Group(dinar_img, dinar_lbl).arrange(DOWN, buff=0.18)
        grid.split(panel, dinar_photo, buff=0.48, header_mob=hdr, gap=0.20, equalize_heights=False)
        show(
            self,
            "S26",
            plate_mob,
            None,
            [
                ("بائع", hdr, "rise"),
                ("ياخذ", panel, "rise"),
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
            tint=0.28,
            focus=(0.48, 0.50),
            crop=(0.0, 0.0, 0.92, 1.0),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            f"{REPORTED_SAVINGS_SHORT_AR}: توفير لو إيراد؟",
            accent=GOLD,
            title_size=48,
        )
        portrait = framed_portrait_clean(
            "مصطفى الموسوي",
            width=2.70,
            height=4.05,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.16),
        )
        info_w = 8.10
        speaker_name = ar_title(
            "مصطفى الموسوي",
            size=46,
            color=C.CREAM,
            max_width=info_w,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        speaker_sub = ar_title(
            "تصريح 10 كانون الأول",
            size=38,
            color=text_color(GOLD, C.BG),
            max_width=info_w,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        rule = Line(ORIGIN, LEFT * info_w, color=ui_color(GOLD, C.BG), stroke_width=3.0, stroke_opacity=0.80)
        b1 = _ch04_bullet_line("سنوية أم لمرة واحدة؟", GOLD, info_w, size=38)
        b2 = _ch04_bullet_line("التوفير الإداري مو إيراد جديد", CORAL, info_w, size=38)
        info = rtl_stack(speaker_name, speaker_sub, rule, b1, b2, buff=0.24, aligned_edge=RIGHT)
        grid.speaker_split(
            portrait,
            info,
            portrait_side="RIGHT",
            buff=0.52,
            header_mob=hdr,
            gap=0.18,
        )
        show(
            self,
            "S27",
            plate_mob,
            None,
            [
                ("مية", hdr, "rise"),
                ("وخمسين", portrait, "pop"),
                ("مليون", info, "rise"),
                ("توفير", None, "none"),
            ],
        )


# ------------------------------------------------------------------ S28


class S28SalesNotProfit(ShotScene):
    """$5.6B is gross e-commerce sales, NOT net taxable profit."""

    def construct(self):
        plate_mob = _ch04_plate(
            "card_laptop.jpg",
            darken=0.38,
            tint=0.28,
            focus=(0.35, 0.45),
            crop=(0.0, 0.0, 0.72, 0.80),
            blur=3,
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            f"{ECOMMERCE_SALES_AR} مبيعات… مو أرباح",
            accent=CORAL,
            title_size=48,
        )
        sales_hero = ar_title(
            ECOMMERCE_SALES_AR,
            size=58,
            color=text_color(GOLD, C.BG),
            max_width=5.00,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        r_col = _ch04_editorial_panel(
            "حجم المبيعات",
            [
                "إجمالي التداول",
                "تداول لا ربح",
            ],
            accent=GOLD,
            width=5.36,
            heading_size=40,
            hero_mob=sales_hero,
        )
        tax_hero = pct_value(CORPORATE_TAX_RATE_PERCENT, size=62, color=TEAL)
        l_col = _ch04_editorial_panel(
            "الربح الصافي",
            [
                "ضريبة على الربح",
                f"هامش {ar_numeric_expr('10%')}–{ar_numeric_expr('20%')}",
            ],
            accent=TEAL,
            width=5.36,
            heading_size=40,
            hero_mob=tax_hero,
        )
        split = _ch04_editorial_split(r_col, l_col, buff=0.32)
        grid.place_in_body(split, header_mob=hdr, gap=0.22)
        show(
            self,
            "S28",
            plate_mob,
            None,
            [
                ("خمسة", hdr, "rise"),
                ("مو", r_col, "rise"),
                ("أرباح", Group(split.divider, l_col), "pop"),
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
            darken=0.36,
            tint=0.28,
            focus=(0.50, 0.50),
            blur=2,
        )
        grid = rtl_grid()
        tax_pct = ar_numeric_expr(f"{CORPORATE_TAX_RATE_PERCENT}%")
        hdr = grid.header_zone(
            "حساب ضريبة الأرباح رقم برقم",
            accent=GOLD,
            title_size=48,
        )
        bars = bar_chart_rtl(
            [
                (f"هامش {ar_numeric_expr('10%')} (ضريبة {tax_pct})", PROFIT_TAX_LOW_MILLIONS, f"${PROFIT_TAX_LOW_MILLIONS}M", TEAL),
                (f"هامش {ar_numeric_expr('20%')} (ضريبة {tax_pct})", PROFIT_TAX_HIGH_MILLIONS, f"${PROFIT_TAX_HIGH_MILLIONS}M", GOLD),
                (f"فرض المستحيل ({ar_numeric_expr('100%')} ربح)", IMPOSSIBLE_TAX_CEILING_MILLIONS, f"${IMPOSSIBLE_TAX_CEILING_MILLIONS}M", CORAL),
            ],
            max_value=float(IMPOSSIBLE_TAX_CEILING_MILLIONS),
            width=11.30,
            bar_height=0.32,
            row_buff=0.32,
            label_size=38,
        )
        grid.place_in_body(bars, header_mob=hdr, gap=0.26)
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
            blur=2,
        )
        grid = rtl_grid()
        pct_of_b = round(IMPOSSIBLE_TAX_CEILING_MILLIONS / 10)
        shortfall = 1000 - IMPOSSIBLE_TAX_CEILING_MILLIONS
        hdr = grid.header_zone(
            f"فرض المستحيل: {IMPOSSIBLE_TAX_CEILING_MILLIONS} مليون",
            accent=CORAL,
            title_size=48,
        )
        gauge = gauge_rtl(
            pct_of_b,
            "من المليار",
            max_value=100.0,
            value_text=f"{pct_of_b}%",
            is_percent=True,
            radius=1.74,
            stroke_width=22.0,
            color=GOLD,
            value_size=56,
            label_size=38,
        )
        pbar = progress_bar_rtl(
            "مقابل مليار دولار",
            IMPOSSIBLE_TAX_CEILING_MILLIONS / 1000.0,
            value_text=f"${IMPOSSIBLE_TAX_CEILING_MILLIONS}M",
            color=GOLD,
            width=6.80,
            height=0.30,
            label_size=38,
        )
        rule = Line(ORIGIN, LEFT * 6.80, color=ui_color(CORAL, C.BG), stroke_width=2.5, stroke_opacity=0.80)
        short_lbl = ar_title(
            f"نقص {shortfall} مليون عن المليار",
            size=40,
            color=text_color(CORAL, C.BG),
            max_width=6.80,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        sub_lbl = ar_title(
            f"بفرض {ar_numeric_expr('100%')} أرباحاً",
            size=38,
            color=C.CREAM,
            max_width=6.80,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        left_col = rtl_stack(pbar, rule, short_lbl, sub_lbl, buff=0.24, aligned_edge=RIGHT)
        grid.split(gauge, left_col, buff=0.52, header_mob=hdr, gap=0.18, equalize_heights=False)
        show(
            self,
            "S29b",
            plate_mob,
            None,
            [
                ("المستحيل", hdr, "rise"),
                ("ثمانمية", Group(pbar, gauge), "pop"),
                ("أقل", Group(rule, short_lbl, sub_lbl), "pop"),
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
