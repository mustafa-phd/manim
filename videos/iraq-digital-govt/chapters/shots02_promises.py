"""Chapter 2 (S09–S17) — Studio Documentary Ground-Up RTL Rebuild.

Covers Goal 1 (Iraq Pass vs Ur Portal 1,048 services, 591 electronic vs 457 paper,
name collision with MoH COVID app, unify vs duplicate fork) and Goal 2 (Zero Cash,
Digital Dinar authority split with Mudher Mohammed Salih portrait, and 94% cash
outside banks) using full-80%-width editorial typography, vertical dividers, and
true-3D Manim charts/gauges on `RTLGrid`.
"""
from __future__ import annotations

from episode_facts import CASH_OUTSIDE_BANKS_PERCENT
from manim import DOWN, IN, LEFT, ORIGIN, RIGHT, UP, Dot, Group, Line, Rectangle, VGroup

from chapters._helpers import (
    CH02_PLATES,
    ar_title,
    bar_chart_rtl,
    chapter_plate as _ch02_plate,
    framed_portrait_clean,
    gauge_rtl,
    pct_value,
    play_pill_rehook as _play_rehook_beat,
    rtl_grid,
    rtl_row,
    rtl_stack,
    shot_bignum,
)
from chapters._helpers import (
    show_cued as show,
)
from components import ShotScene
from components.tokens import C, text_color, ui_color
from pipeline.common import CORAL, GOLD, TEAL


def _ch02_bullet_line(text: str, accent: str, max_width: float, size: int = 38) -> VGroup:
    """Single-line RTL editorial bullet with crisp dot marker (never wraps)."""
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


def _ch02_editorial_panel(
    heading: str,
    bullets: list[str],
    *,
    accent: str,
    width: float = 5.36,
    heading_size: int = 44,
    body_size: int = 38,
    hero_stat: str | None = None,
    hero_size: int = 62,
) -> VGroup:
    """Unboxed RTL documentary column with right-edge accent rail and crisp hairline."""
    col = ui_color(accent, C.BG)
    inner_w = width - 0.36
    parts = []
    if hero_stat is not None:
        stat_mob = shot_bignum(hero_stat, size=hero_size, color=text_color(col, C.BG))
        parts.append(stat_mob)
    head_mob = ar_title(
        heading,
        size=heading_size,
        color=text_color(C.CREAM if hero_stat else col, C.BG),
        max_width=inner_w,
        alignment="RIGHT",
        max_lines=1,
        strict_single_line=True,
    )
    parts.append(head_mob)
    rule = Line(ORIGIN, LEFT * inner_w, color=col, stroke_width=3.0, stroke_opacity=0.78)
    parts.append(rule)
    for item in bullets:
        parts.append(_ch02_bullet_line(item, accent, inner_w, size=body_size))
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


def _ch02_editorial_split(right_panel: VGroup, left_panel: VGroup, *, buff: float = 0.32) -> Group:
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


def _metric_column(
    value: str,
    label: str,
    *,
    accent: str,
    width: float = 3.52,
    value_size: int = 60,
    label_size: int = 38,
) -> VGroup:
    """Clean unboxed architectural metric block with right accent bar and top rule."""
    col = ui_color(accent, C.BG)
    inner_w = width - 0.30
    val_mob = shot_bignum(value, size=value_size, color=text_color(col, C.BG))
    rule = Line(ORIGIN, LEFT * inner_w, color=col, stroke_width=3.0, stroke_opacity=0.80)
    lbl_mob = ar_title(
        label,
        size=label_size,
        color=text_color(C.CREAM, C.BG),
        max_width=inner_w,
        alignment="RIGHT",
        max_lines=1,
        strict_single_line=True,
    )
    body = rtl_stack(val_mob, rule, lbl_mob, buff=0.18, aligned_edge=RIGHT)
    rail = Rectangle(
        width=0.09,
        height=float(body.height) + 0.12,
        fill_color=col,
        fill_opacity=0.92,
        stroke_width=0,
    )
    return rtl_row(rail, body, buff=0.20, aligned_edge=UP)


# ------------------------------------------------------------------ S09


class S09IraqPass(ShotScene):
    """Goal 1: Iraq Pass announcement (Nov 6) vs missing launch date & service list."""

    def construct(self):
        plate_mob = _ch02_plate(
            "fingerprint_macro_crop.jpg",
            darken=0.38,
            tint=0.28,
            focus=(0.45, 0.48),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الهدف الأول: عراق باس",
            accent=TEAL,
            title_size=48,
        )
        r_col = _ch02_editorial_panel(
            "المعلن رسمياً",
            [
                "تطبيق موحد",
                "تسهيل الخدمات",
            ],
            accent=TEAL,
            width=5.36,
        )
        l_col = _ch02_editorial_panel(
            "الغائب حالياً",
            [
                "بلا موعد إطلاق",
                "بلا قائمة خدمات",
            ],
            accent=CORAL,
            width=5.36,
        )
        split = _ch02_editorial_split(r_col, l_col, buff=0.32)
        grid.place_in_body(split, header_mob=hdr, gap=0.28)
        show(
            self,
            "S09",
            plate_mob,
            None,
            [
                ("الاستعداد", hdr, "rise"),
                ("لإطلاقه", r_col, "rise"),
                ("خدمات", Group(split.divider, l_col), "pop"),
            ],
        )


# ------------------------------------------------------------------ S10


class S10UrExisting(ShotScene):
    """Ur Portal existing since 2021 — the ministry is not starting from zero."""

    def construct(self):
        plate_mob = _ch02_plate("ziggurat.jpg", darken=0.38, tint=0.26, focus=(0.45, 0.48))
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الوزارة ما تبدي من الصفر",
            accent=GOLD,
            title_size=48,
        )
        anchor = _ch02_editorial_panel(
            "بوابة أور",
            ["قاعدة قائمة"],
            accent=GOLD,
            width=4.80,
            heading_size=42,
            hero_stat="2021",
            hero_size=74,
        )
        facts = _ch02_editorial_panel(
            "البنية القائمة",
            [
                "البيانات نُقلت 2025",
                "أور بلا نقل صريح",
            ],
            accent=TEAL,
            width=5.92,
            heading_size=42,
        )
        split = _ch02_editorial_split(anchor, facts, buff=0.32)
        grid.place_in_body(split, header_mob=hdr, gap=0.24)
        show(
            self,
            "S10",
            plate_mob,
            None,
            [
                ("وقبله", Group(hdr, anchor), "rise"),
                ("بوابة", Group(split.divider, facts), "pop"),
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
            title_size=48,
        )
        chart = bar_chart_rtl(
            [
                ("خدمات إلكترونية", 591, "591", TEAL),
                ("خدمات ورقية", 457, "457", CORAL),
            ],
            max_value=1048.0,
            width=6.40,
            bar_height=0.30,
            row_buff=0.34,
            label_size=38,
        )
        pct_hero = pct_value("43.6", size=68, color=CORAL)
        pct_lbl = ar_title(
            "خدمات ورقية",
            size=40,
            color=C.CREAM,
            max_width=4.20,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        rule = Line(ORIGIN, LEFT * 4.20, color=ui_color(CORAL, C.BG), stroke_width=3.0, stroke_opacity=0.80)
        date_lbl = ar_title(
            "نيسان 2025",
            size=38,
            color=text_color(GOLD, C.BG),
            max_width=4.20,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        callout_body = rtl_stack(pct_hero, pct_lbl, rule, date_lbl, buff=0.18, aligned_edge=RIGHT)
        rail = Rectangle(
            width=0.09,
            height=float(callout_body.height) + 0.14,
            fill_color=ui_color(CORAL, C.BG),
            fill_opacity=0.92,
            stroke_width=0,
        )
        callout = rtl_row(rail, callout_body, buff=0.22, aligned_edge=UP)
        grid.split(chart, callout, buff=0.42, header_mob=hdr, gap=0.24, equalize_heights=False)
        show(
            self,
            "S11",
            plate_mob,
            None,
            [
                ("إلكترونية", Group(hdr, chart.rows[0]), "rise"),
                ("ورقية", Group(chart.rows[1], callout), "pop"),
            ],
        )


# ------------------------------------------------------------------ S12


class S12Total1048(ShotScene):
    """1,048 total Ur Portal services announced in April 2025 (not today's count)."""

    def construct(self):
        plate_mob = _ch02_plate("s12_ur_portal_1048.jpg", darken=0.36, tint=0.30, blur=2)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "خدمات بوابة أور المعلنة",
            accent=GOLD,
            title_size=48,
        )
        m_total = _metric_column("1,048", "الإجمالي", accent=GOLD, width=3.66, value_size=64)
        m_elec = _metric_column("591", "إلكتروني", accent=TEAL, width=3.50, value_size=56)
        m_paper = _metric_column("457", "ورقي", accent=CORAL, width=3.50, value_size=56)
        metrics_row = rtl_row(m_total, m_elec, m_paper, buff=0.35, aligned_edge=UP)
        sep = Line(
            ORIGIN,
            LEFT * 11.34,
            color=ui_color(CORAL, C.BG),
            stroke_width=2.5,
            stroke_opacity=0.72,
        )
        caveat = ar_title(
            "إعلان نيسان 2025 — مو عدد اليوم",
            size=40,
            color=text_color(CORAL, C.BG),
            max_width=11.34,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        body = rtl_stack(metrics_row, sep, caveat, buff=0.34, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.26)
        show(
            self,
            "S12",
            plate_mob,
            None,
            [
                ("نيسان", hdr, "rise"),
                ("ألف", m_total, "pop"),
                ("خدماتها", Group(m_elec, m_paper), "rise"),
                ("اليوم", Group(sep, caveat), "pop"),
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
            tint=0.26,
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
            title_size=48,
        )
        r_col = _ch02_editorial_panel(
            "الوزارة الجديدة",
            [
                "تطبيق موحد",
                "بلا موعد إطلاق",
            ],
            accent=TEAL,
            width=5.36,
            heading_size=40,
            hero_stat="2026",
            hero_size=60,
        )
        l_col = _ch02_editorial_panel(
            "وزارة الصحة",
            [
                "فحوص كورونا",
                "شهادات التلقيح",
            ],
            accent=GOLD,
            width=5.36,
            heading_size=40,
            hero_stat="2021",
            hero_size=60,
        )
        split = _ch02_editorial_split(r_col, l_col, buff=0.32)
        grid.place_in_body(split, header_mob=hdr, gap=0.22)
        show(
            self,
            "S13",
            plate_mob,
            None,
            [
                ("الاسم", hdr, "rise"),
                ("نفسه", r_col, "rise"),
                ("انستعمل", Group(split.divider, l_col), "pop"),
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
            darken=0.40,
            tint=0.26,
            seam=0.5,
            rfocus=(0.52, 0.5),
            lfocus=(0.5, 0.5),
            lzoom=1.05,
            lsat=0.65,
            lblur=1,
            scrims=(("top", 0.86, 0.44), ("bottom", 0.90, 0.48)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "يوحّد بوابة أور… لو يكررها؟",
            accent=GOLD,
            title_size=48,
        )
        r_col = _ch02_editorial_panel(
            "خيار التوحيد",
            [
                "دمج بوابة أور",
                "إنهاء التشتت",
            ],
            accent=TEAL,
            width=5.36,
        )
        l_col = _ch02_editorial_panel(
            "خيار التكرار",
            [
                "تطبيق موازٍ",
                "تشتيت المواطن",
            ],
            accent=CORAL,
            width=5.36,
        )
        split = _ch02_editorial_split(r_col, l_col, buff=0.32)
        grid.place_in_body(split, header_mob=hdr, gap=0.28)
        show(
            self,
            "S14",
            plate_mob,
            None,
            [
                ("فالاختبار", hdr, "rise"),
                ("عراق", r_col, "rise"),
                ("يوحّد", None, "none"),
                ("لو", Group(split.divider, l_col), "pop"),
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
            tint=0.28,
            focus=(0.48, 0.48),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الهدف الثاني: صفر نقد؟",
            accent=GOLD,
            title_size=50,
        )
        zero_anchor = _ch02_editorial_panel(
            "صفر نقد؟",
            ["حرفياً أم تقليل؟"],
            accent=GOLD,
            width=5.00,
            heading_size=42,
            hero_stat="0",
            hero_size=82,
        )
        roadmap = _ch02_editorial_panel(
            "شروط الطريق",
            [
                "الثقة بالمصارف",
                "موعد معلن",
            ],
            accent=TEAL,
            width=5.72,
            heading_size=42,
        )
        split = _ch02_editorial_split(zero_anchor, roadmap, buff=0.32)
        grid.place_in_body(split, header_mob=hdr, gap=0.24)
        show(
            self,
            "S15",
            plate_mob,
            None,
            [
                ("الهدف", hdr, "rise"),
                ("صفر", zero_anchor, "pop"),
                ("نقد", None, "none"),
                ("بالحرف", Group(split.divider, roadmap), "rise"),
                ("تقليل", None, "none"),
            ],
        )


# ------------------------------------------------------------------ S16


class S16DigitalDinar(ShotScene):
    """Digital Dinar authority split: Central Bank sole issuer vs Ministry
    technical support, with uniform 2:3 bordered portrait of Mudher Mohammed Salih."""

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
            width=2.70,
            height=4.05,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.20),
        )
        info_w = 8.10
        speaker_name = ar_title(
            "مظهر محمد صالح",
            size=46,
            color=C.CREAM,
            max_width=info_w,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        speaker_role = ar_title(
            "المستشار الاقتصادي",
            size=38,
            color=text_color(GOLD, C.BG),
            max_width=info_w,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        rule = Line(ORIGIN, LEFT * info_w, color=ui_color(GOLD, C.BG), stroke_width=3.0, stroke_opacity=0.80)
        b1 = _ch02_bullet_line("البنك المركزي يصدر العملة", TEAL, info_w, size=38)
        b2 = _ch02_bullet_line("الوزارة تقدم الدعم التقني", GOLD, info_w, size=38)
        info = rtl_stack(speaker_name, speaker_role, rule, b1, b2, buff=0.24, aligned_edge=RIGHT)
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
    3D RTL donut gauge, 3D horizontal share bars, and clean methodological note."""

    def construct(self):
        plate_mob = _ch02_plate(
            "piggy.jpg",
            darken=0.26,
            tint=0.34,
            focus=(0.48, 0.56),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            f"{CASH_OUTSIDE_BANKS_PERCENT}% من العملة خارج المصارف",
            accent=CORAL,
            title_size=48,
        )
        gauge = gauge_rtl(
            CASH_OUTSIDE_BANKS_PERCENT,
            "خارج المصارف",
            max_value=100.0,
            value_text=f"{CASH_OUTSIDE_BANKS_PERCENT}%",
            is_percent=True,
            radius=1.74,
            stroke_width=22.0,
            color=CORAL,
            value_size=56,
            label_size=38,
        )
        bars = bar_chart_rtl(
            [
                ("خارج المصارف", CASH_OUTSIDE_BANKS_PERCENT, f"{CASH_OUTSIDE_BANKS_PERCENT}%", CORAL),
                ("داخل المصارف", 100 - CASH_OUTSIDE_BANKS_PERCENT, f"{100 - CASH_OUTSIDE_BANKS_PERCENT}%", TEAL),
            ],
            max_value=100.0,
            width=6.80,
            bar_height=0.28,
            row_buff=0.26,
            label_size=38,
            is_percent=True,
        )
        rule = Line(ORIGIN, LEFT * 6.80, color=ui_color(GOLD, C.BG), stroke_width=2.5, stroke_opacity=0.75)
        caveat = ar_title(
            "تداول يومي أم اكتناز؟",
            size=38,
            color=text_color(GOLD, C.BG),
            max_width=6.80,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        left_col = rtl_stack(bars, rule, caveat, buff=0.26, aligned_edge=RIGHT)
        grid.split(gauge, left_col, buff=0.52, header_mob=hdr, gap=0.18, equalize_heights=False)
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
                ("التداول", Group(rule, caveat), "pop"),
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
