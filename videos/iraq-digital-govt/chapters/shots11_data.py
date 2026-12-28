"""Chapter 11 (S87–S92b, sensitive data & Iraq Pass) — Ground-up boxless documentary RTL rebuild.

Uses clean boxless editorial layouts with crisp vertical hairline dividers, enlarged
speedometer gauges, commanding 2:3 portraits, and strict 10% margins / 80% safe width
(`SAFE_X = 5.69`, `y >= -2.55`), with zero wrapped bullets or heavy card boxes.
"""
from __future__ import annotations

from functools import partial

from episode_facts import DATA_CENTER_OUTAGE_TARGET_PCT
from manim import DOWN, LEFT, RIGHT, UP, Group, Line, Rectangle

from chapters._helpers import (
    CH11_PLATES,
    ar,
    cine_linear_hud as cine,
    framed_portrait_clean,
    progress_bar_rtl,
    rtl_grid,
    rtl_row,
    rtl_stack,
)
from components import ShotScene
from components.badges import bignum, fit_arabic_text
from components.charts import speedometer_gauge
from components.shot_helpers import _hdr_kw, play_rehook_beat as _play_rehook_beat
from components.tokens import C
from pipeline.common import CORAL, GOLD, SKY, TEAL

CREAM = C.CREAM
glow = CH11_PLATES.glow_mob

play_rehook_beat = partial(
    _play_rehook_beat,
    cue_key="s91.no_law",
    text="تطبيق واحد… بلا قانون حماية",
    accent=CORAL,
    icon_name="shield-fill-exclamation",
    bottom_buff=1.55,
)


def _v_divider(height: float = 3.4, color: str = C.BORDER, opacity: float = 0.50) -> Line:
    return Line(
        UP * (height / 2.0),
        DOWN * (height / 2.0),
        color=color,
        stroke_width=2.0,
        stroke_opacity=opacity,
    )


def _h_divider(width: float = 10.8, color: str = C.BORDER, opacity: float = 0.45) -> Line:
    return Line(
        LEFT * (width / 2.0),
        RIGHT * (width / 2.0),
        color=color,
        stroke_width=2.0,
        stroke_opacity=opacity,
    )


def _accent_rule(width: float = 1.6, color: str = GOLD) -> Rectangle:
    return Rectangle(
        width=width,
        height=0.06,
        fill_color=color,
        fill_opacity=0.95,
        stroke_width=0,
    )


def _pillar_col(
    title: str,
    subtitle: str | None,
    accent: str,
    *,
    max_width: float = 3.3,
    title_size: int = 50,
    sub_size: int = 38,
) -> Group:
    rule = _accent_rule(width=min(1.5, max_width * 0.48), color=accent)
    ttl = fit_arabic_text(
        title,
        max_width=max_width,
        size=title_size,
        color=accent,
        bg=C.BG,
        max_lines=1,
        aligned_edge=RIGHT,
        strict_single_line=True,
    )
    parts: list = [rule, ttl]
    if subtitle:
        parts.append(
            fit_arabic_text(
                subtitle,
                max_width=max_width,
                size=sub_size,
                color=CREAM,
                bg=C.BG,
                max_lines=1,
                aligned_edge=RIGHT,
                strict_single_line=True,
            )
        )
    return rtl_stack(*parts, buff=0.22, aligned_edge=RIGHT)


def _bottom_strip(text: str, accent: str, *, width: float = 10.8, size: int = 38) -> Group:
    rule = _h_divider(width=width, color=accent, opacity=0.45)
    bar = Rectangle(width=0.08, height=0.46, fill_color=accent, fill_opacity=0.95, stroke_width=0)
    txt = fit_arabic_text(
        text,
        max_width=width - 0.35,
        size=size,
        color=accent,
        bg=C.BG,
        max_lines=1,
        aligned_edge=RIGHT,
        strict_single_line=True,
    )
    row = rtl_row(bar, txt, buff=0.20)
    return rtl_stack(rule, row, buff=0.22, aligned_edge=RIGHT)


def _editorial_line(
    text: str,
    accent: str,
    *,
    max_width: float = 6.2,
    size: int = 38,
    color: str = CREAM,
    bar_height: float = 0.48,
) -> Group:
    """Single-line boxless RTL editorial item with a slim right vertical accent bar."""
    bar = Rectangle(
        width=0.075,
        height=bar_height,
        fill_color=accent,
        fill_opacity=0.96,
        stroke_width=0,
    )
    txt = fit_arabic_text(
        text,
        max_width=max(2.0, max_width - 0.30),
        size=size,
        color=color,
        bg=C.BG,
        max_lines=1,
        aligned_edge=RIGHT,
        strict_single_line=True,
    )
    row = rtl_row(bar, txt, buff=0.20)
    row.bar = bar
    row.text_mob = txt
    return row


def _editorial_list(
    items: list[tuple[str, str]],
    *,
    max_width: float = 6.4,
    size: int = 38,
    item_buff: float = 0.42,
) -> Group:
    rows = [
        _editorial_line(txt, col, max_width=max_width, size=size)
        for txt, col in items
    ]
    col = rtl_stack(*rows, buff=item_buff, aligned_edge=RIGHT)
    col.rows = rows
    return col


def _editorial_col(
    title: str,
    lines: list[str],
    accent: str,
    *,
    max_width: float = 5.1,
    title_size: int = 46,
    body_size: int = 38,
    line_buff: float = 0.24,
) -> Group:
    """Boxless RTL editorial column with accent top rule, large title, and single-line items."""
    rule = _accent_rule(width=min(1.6, max_width * 0.36), color=accent)
    ttl = fit_arabic_text(
        title,
        max_width=max_width,
        size=title_size,
        color=accent,
        bg=C.BG,
        max_lines=1,
        aligned_edge=RIGHT,
        strict_single_line=True,
    )
    parts: list = [rule, ttl]
    for ln in lines:
        parts.append(
            fit_arabic_text(
                ln,
                max_width=max_width,
                size=body_size,
                color=CREAM,
                bg=C.BG,
                max_lines=1,
                aligned_edge=RIGHT,
                strict_single_line=True,
            )
        )
    col = rtl_stack(*parts, buff=line_buff, aligned_edge=RIGHT)
    col.title_mob = ttl
    return col


# ================================================================ chapter 11
class S87SensitiveTransfer(ShotScene):
    """Monumental '3 مسارات' hero focal block on RIGHT, crisp vertical divider, 3 boxless single-line streams on LEFT."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s87_sensitive_geo_cyber_transfer.jpg",
            darken=0.52,
            tint=0.44,
            blur=3,
            scrims=(("top", 0.90, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("بيانات حساسة بتطبيق واحد", accent=CORAL, title_size=50)

        hero_num = bignum("3", size=128, color=CORAL, bg=C.BG)
        hero_unit = ar("مسارات", size=46, color=CREAM)
        hero_rule = _accent_rule(width=1.8, color=CORAL)
        hero_sub = ar("تتجمع بمكان واحد", size=38, color=C.TEXT_SOFT)
        hero_top = rtl_row(hero_num, hero_unit, buff=0.22, aligned_edge=DOWN)
        hero_block = rtl_stack(hero_rule, hero_top, hero_sub, buff=0.24, aligned_edge=RIGHT)

        divider = _v_divider(height=3.3, color=CORAL, opacity=0.48)
        streams = _editorial_list(
            [
                ("جغرافية — خرائط", TEAL),
                ("سيبرانية — حماية", SKY),
                ("مواطنين — سجلات", GOLD),
            ],
            max_width=5.8,
            size=40,
            item_buff=0.44,
        )
        body = rtl_row(hero_block, divider, streams, buff=0.46)
        g.place_in_body(body, header_mob=hdr, gap=0.24)
        cine(
            self,
            p,
            hdr,
            [(hero_block, "pop"), (divider, "fade")] + [(r, "rise") for r in streams.rows],
            **_hdr_kw(g, hdr),
        )


class S88FearNotTransfer(ShotScene):
    """Enlarged 0% ('قانون عام') gauge on RIGHT over clean institutional backdrop, crisp divider, boxless legal points on LEFT."""

    RETIRED_LEGACY_PLATES = ("padlock.jpg",)

    def construct(self):
        p = CH11_PLATES.plate(
            "datacenter.jpg",
            darken=0.56,
            tint=0.44,
            blur=3,
            scrims=(("top", 0.90, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("مو النقل… الحماية", accent=GOLD, title_size=52)

        law_gauge = speedometer_gauge(
            0.0,
            "قانون عام",
            value_text=DATA_CENTER_OUTAGE_TARGET_PCT,
            is_percent=False,
            radius=1.72,
            size="hero",
            color=CORAL,
            value_size=70,
            label_size=38,
        )
        divider = _v_divider(height=3.5, color=GOLD, opacity=0.45)

        pt1 = _editorial_col(
            "ضوابط قطاعية",
            ["نظام التجارة فقط"],
            TEAL,
            max_width=5.8,
            title_size=44,
            body_size=38,
            line_buff=0.14,
        )
        pt2 = _editorial_col(
            "بلا قانون عام",
            ["ولا جهة رقابة مختصة"],
            CORAL,
            max_width=5.8,
            title_size=44,
            body_size=38,
            line_buff=0.14,
        )
        left_stack = rtl_stack(pt1, pt2, buff=0.44, aligned_edge=RIGHT)
        body = rtl_row(law_gauge, divider, left_stack, buff=0.44)
        g.place_in_body(body, header_mob=hdr, gap=0.18)
        cine(
            self,
            p,
            hdr,
            [(law_gauge, "pop"), (divider, "fade"), (pt1, "rise"), (pt2, "rise")],
            **_hdr_kw(g, hdr),
        )


class S89WhoSeesData(ShotScene):
    """Atmospheric CCTV left bleed; clean boxless editorial questions on RIGHT."""

    def construct(self):
        p = CH11_PLATES.bleed(
            "cctv.jpg",
            side="left",
            frac=0.44,
            darken=0.48,
            tint=0.40,
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("منو يحمي بياناتنا؟", accent=GOLD, title_size=54)

        accent_bar = _v_divider(height=3.4, color=GOLD, opacity=0.65)
        q_list = _editorial_list(
            [
                ("منو يطّلع على البيانات؟", GOLD),
                ("ليش يطّلع عليها؟", SKY),
                ("منو يتحاسب إذا تسربت؟", CORAL),
            ],
            max_width=6.8,
            size=40,
            item_buff=0.52,
        )
        block = rtl_row(accent_bar, q_list, buff=0.28)
        g.place_in_body(block, header_mob=hdr, gap=0.34, align="RIGHT")
        cine(
            self,
            p,
            hdr,
            [(accent_bar, "fade")] + [(r, "rise") for r in q_list.rows],
            **_hdr_kw(g, hdr),
        )


class S90OneRoofOneApp(ShotScene):
    """Enlarged crisp 'عراق باس' phone visual on RIGHT, crisp divider, 3 single-line boxless points on LEFT."""

    def construct(self):
        p = CH11_PLATES.plate(
            "ch08_10/s90_unified_hall_servers.jpg",
            darken=0.52,
            tint=0.44,
            focus=(0.50, 0.50),
            sat=0.95,
            scrims=(
                ("top", 0.90, 0.44),
                ("bottom", 0.92, 0.52),
                ("right", 0.78, 0.54),
            ),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("عراق باس: التطبيق الموحد", accent=TEAL, title_size=52)

        phone = CH11_PLATES.phone_obj(
            width=2.60,
            top=(20, 90, 92),
            bottom=(16, 10, 62),
            rim=(45, 212, 191),
            tilt=-3,
            screen_title="عراق باس",
            screen_subtitle="هوية رقمية",
        )
        divider = _v_divider(height=3.6, color=TEAL, opacity=0.48)
        points = _editorial_list(
            [
                ("هوية رقمية موحدة", TEAL),
                ("بيانات جغرافية وسيبرانية", SKY),
                ("تجميع يسبق القانون", CORAL),
            ],
            max_width=7.1,
            size=40,
            item_buff=0.48,
        )
        body = rtl_row(phone, divider, points, buff=0.46)
        g.place_in_body(body, header_mob=hdr, gap=0.18)
        cine(
            self,
            p,
            hdr,
            [(phone, "grow"), (divider, "fade")] + [(r, "rise") for r in points.rows],
            **_hdr_kw(g, hdr),
        )


class S91DraftOnly(ShotScene):
    """Clean boxless architectural split: promised app on RIGHT vs absent privacy law on LEFT (no phone-on-gavel)."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s91_privacy_law_draft_only.jpg",
            darken=0.34,
            tint=0.44,
            blur=3,
            focus=(0.45, 0.50),
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("تطبيق موعود… قانون غائب", accent=CORAL, title_size=52)

        right_col = _editorial_col(
            "تطبيق موعود للخدمات",
            ["توحيد الخدمات"],
            TEAL,
            max_width=5.70,
            title_size=40,
            body_size=38,
            line_buff=0.28,
        )
        divider = _v_divider(height=3.3, color=CORAL, opacity=0.50)
        left_col = _editorial_col(
            "قانون غائب",
            [
                "بلا قانون بيانات نافذ",
                "بلا جهة رقابة مختصة",
            ],
            CORAL,
            max_width=5.26,
            title_size=46,
            body_size=38,
            line_buff=0.26,
        )
        body = rtl_row(right_col, divider, left_col, buff=0.18, aligned_edge=UP)
        g.place_in_body(body, header_mob=hdr, gap=0.26)
        cine(
            self,
            p,
            hdr,
            [(right_col, "rise"), (divider, "fade"), (left_col, "pop")],
            **_hdr_kw(g, hdr),
        )
        play_rehook_beat(self, cue_key="s91.no_law")


class S92NoDate(ShotScene):
    """Enlarged 0% ('الإقرار الآن') gauge on RIGHT, crisp divider, boxless readout + 0% progress track on LEFT."""

    def construct(self):
        p = CH11_PLATES.plate(
            "calendar.jpg",
            darken=0.50,
            tint=0.42,
            blur=8,
            focus=(0.50, 0.45),
            scrims=(("top", 0.92, 0.46), ("bottom", 0.94, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("شوكت تبدي الحماية؟", accent=CORAL, title_size=54)

        deadline_gauge = speedometer_gauge(
            0.0,
            "الإقرار الآن",
            value_text=DATA_CENTER_OUTAGE_TARGET_PCT,
            is_percent=False,
            radius=1.72,
            size="hero",
            color=CORAL,
            value_size=70,
            label_size=38,
        )
        divider = _v_divider(height=3.5, color=CORAL, opacity=0.45)

        zero_num = bignum("0", size=88, color=CORAL, bg=C.BG)
        zero_unit = ar("موعد معلن", size=44, color=CREAM)
        readout_top = rtl_row(zero_num, zero_unit, buff=0.22, aligned_edge=DOWN)
        readout_sub = ar("بلا جدول ملزم", size=38, color=C.TEXT_SOFT)
        law_bar = progress_bar_rtl(
            "تقدم التشريع",
            0.0,
            value_text="0%",
            is_percent=True,
            color=CORAL,
            width=5.80,
            height=0.24,
            label_size=38,
        )
        left_col = rtl_stack(readout_top, readout_sub, law_bar, buff=0.30, aligned_edge=RIGHT)
        body = rtl_row(deadline_gauge, divider, left_col, buff=0.44)
        g.place_in_body(body, header_mob=hdr, gap=0.18)
        cine(
            self,
            p,
            hdr,
            [(deadline_gauge, "grow"), (divider, "fade"), (readout_top, "pop"), (readout_sub, "rise"), (law_bar, "rise")],
            **_hdr_kw(g, hdr),
        )


class S92bDataGovernance(ShotScene):
    """Commanding 2:3 portrait of Ali al-Zaidi on RIGHT, crisp divider, hairline-accented editorial points on LEFT."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s92b_data_governance_controls.jpg",
            darken=0.52,
            tint=0.44,
            focus=(0.50, 0.55),
            zoom=1.12,
            sat=1.05,
            scrims=(("top", 0.92, 0.44), ("bottom", 0.94, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("اللجنة العليا لحوكمة البيانات", accent=GOLD, title_size=50)

        chair_portrait = framed_portrait_clean(
            "علي الزيدي.png",
            width=2.64,
            height=3.96,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.22),
        )
        chair_caption = ar("علي الزيدي", size=38, color=GOLD)
        chair = Group(chair_portrait, chair_caption).arrange(DOWN, buff=0.12)

        divider = _v_divider(height=3.8, color=GOLD, opacity=0.45)
        points = _editorial_list(
            [
                ("17 كانون الأول 2026", GOLD),
                ("إطار بلا قانون عام", CORAL),
                ("هل قراراتها ملزمة؟", SKY),
            ],
            max_width=6.9,
            size=40,
            item_buff=0.48,
        )
        left_block = rtl_row(divider, points, buff=0.42)
        g.speaker_split(chair, left_block, buff=0.44, header_mob=hdr, gap=0.12)
        cine(
            self,
            p,
            hdr,
            [(chair_portrait, "grow"), (chair_caption, "rise"), (divider, "fade")]
            + [(r, "rise") for r in points.rows],
            **_hdr_kw(g, hdr),
        )
