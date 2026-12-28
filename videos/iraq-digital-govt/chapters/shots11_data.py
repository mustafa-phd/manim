"""Chapter 11 (S87–S92b, sensitive data & Iraq Pass) — Wave 30F true-3D studio RTL rebuild.

Uses `components.three_d` (`radial_gauge_3d`, `frame_3d_safe`) and 3D `progress_bar_rtl`
so Chapter 11 delivers genuine non-flat 3D indicators on mobile screens, alongside
`card_row`, 1.33x `icon_badge`, and exact 2:3 official portraits.
"""
from __future__ import annotations

from episode_facts import DATA_CENTER_OUTAGE_TARGET_PCT
from manim import DOWN, RIGHT, Group

from chapters._helpers import (
    CH11_PLATES,
    ar,
    cine_linear_hud as cine,
    framed_portrait_clean,
    glass_card,
    icon_label_list,
    kpi_badge,
    rtl_grid,
    rtl_row,
)
from components import ShotScene
from components.badges import icon_badge
from components.shot_helpers import _hdr_kw
from components.three_d import frame_3d_safe, radial_gauge_3d
from components.tokens import C
from pipeline.common import CORAL, GOLD, SKY, TEAL

CREAM = C.CREAM
glow = CH11_PLATES.glow_mob


# ================================================================ chapter 11
class S87SensitiveTransfer(ShotScene):
    """Three sensitive data streams converging on a unified app with 3D concentration indicator."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s87_sensitive_geo_cyber_transfer.jpg",
            darken=0.44,
            tint=0.44,
            blur=2,
            scrims=(("top", 0.90, 0.44), ("bottom", 0.92, 0.52)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("بيانات حساسة بتطبيق واحد", accent=CORAL, title_size=48)
        streams = icon_label_list(
            [
                ("geo-alt-fill", "جغرافية — خرائط", None, TEAL),
                ("shield-lock-fill", "سيبرانية — حماية", None, SKY),
                ("people-fill", "مواطنين — سجلات", None, GOLD),
            ],
            title_size=38,
            max_width=6.60,
            icon_height=0.52,
            item_buff=0.34,
        )
        hub = kpi_badge(
            "3",
            "مسارات",
            accent=CORAL,
            icon_name="diagram-3-fill",
            value_size=64,
            label_size=38,
            width=4.05,
            opacity=0.84,
        )
        g.place_in_body(rtl_row(streams, hub, buff=0.28), header_mob=hdr, gap=0.26)
        cine(
            self,
            p,
            hdr,
            [(r, "rise") for r in streams.rows] + [(hub, "pop")],
            **_hdr_kw(g, hdr),
        )


class S88FearNotTransfer(ShotScene):
    """True-3D `radial_gauge_3d` (0% general data law) paired with sectoral vs general legal cards."""

    def construct(self):
        p = CH11_PLATES.plate(
            "padlock.jpg",
            darken=0.46,
            tint=0.40,
            zoom=1.35,
            focus=(0.45, 0.50),
            scrims=(("top", 0.90, 0.44), ("bottom", 0.92, 0.52)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("مو النقل… الحماية", accent=GOLD, title_size=52)
        law_gauge = frame_3d_safe(
            radial_gauge_3d(
                0.02,
                outer_radius=1.28,
                inner_radius=0.88,
                depth=0.34,
                color=CORAL,
                center_label=DATA_CENTER_OUTAGE_TARGET_PCT,
                subtitle="قانون عام",
                label_size=50,
                subtitle_size=42,
                tilt_deg=(18, -12),
            )
        )
        sectoral = glass_card(
            "ضوابط قطاعية",
            body="نظام التجارة فقط",
            accent=TEAL,
            icon_name="shield-lock-fill",
            width=6.35,
            min_height=1.65,
            title_size=38,
            body_size=38,
            opacity=0.82,
            content_align="top",
        )
        missing = glass_card(
            "بلا قانون عام",
            body="ولا جهة رقابة مختصة",
            accent=CORAL,
            icon_name="shield-fill-exclamation",
            width=6.35,
            min_height=1.65,
            title_size=38,
            body_size=38,
            opacity=0.82,
            content_align="top",
        )
        right_stack = Group(sectoral, missing).arrange(DOWN, buff=0.24, aligned_edge=RIGHT)
        g.place_in_body(rtl_row(right_stack, law_gauge, buff=0.45), header_mob=hdr, gap=0.24)
        cine(
            self,
            p,
            hdr,
            [(law_gauge, "pop"), (sectoral, "rise"), (missing, "rise")],
            **_hdr_kw(g, hdr),
        )


class S89WhoSeesData(ShotScene):
    """CCTV left bleed; three right-aligned accountability questions."""

    def construct(self):
        p = CH11_PLATES.bleed(
            "cctv.jpg",
            side="left",
            frac=0.46,
            darken=0.48,
            tint=0.40,
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("منو يحمي بياناتنا؟", accent=GOLD, title_size=54)
        q_list = icon_label_list(
            [
                ("eye-fill", "منو يطّلع على البيانات؟", None, GOLD),
                ("question-circle-fill", "ليش يطّلع عليها؟", None, SKY),
                ("shield-fill-exclamation", "منو يتحاسب إذا تسربت؟", None, CORAL),
            ],
            title_size=38,
            max_width=7.6,
            icon_height=0.56,
            item_buff=0.44,
        )
        g.place_in_body(q_list, header_mob=hdr, gap=0.38, align="RIGHT")
        cine(
            self,
            p,
            hdr,
            [(r, "rise") for r in q_list.rows],
            **_hdr_kw(g, hdr),
        )


class S90OneRoofOneApp(ShotScene):
    """Iraq Pass (`عراق باس`) standout studio infographic: digital ID pass + 3D phone + RTL capabilities."""

    def construct(self):
        p = CH11_PLATES.plate(
            "ch08_10/s90_unified_hall_servers.jpg",
            darken=0.44,
            tint=0.44,
            focus=(0.50, 0.50),
            sat=0.98,
            scrims=(
                ("top", 0.88, 0.44),
                ("bottom", 0.90, 0.50),
                ("right", 0.82, 0.58),
            ),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("عراق باس: التطبيق الموحد", accent=TEAL, title_size=52)

        phone = CH11_PLATES.phone_obj(
            width=2.15,
            top=(20, 90, 92),
            bottom=(16, 10, 62),
            rim=(45, 212, 191),
            tilt=-4,
            screen_title="عراق باس",
            screen_subtitle="تصوّر توضيحي",
        )
        pass_card = glass_card(
            "بطاقة عراق باس",
            bullets=[
                "هوية رقمية موحّدة",
                "بيانات جغرافية وسيبرانية",
                "تجميع يسبق القانون",
            ],
            accent=TEAL,
            icon_name="person-badge-fill",
            width=7.4,
            min_height=2.9,
            title_size=40,
            body_size=38,
            opacity=0.82,
        )
        g.place_in_body(rtl_row(pass_card, phone, buff=0.38), header_mob=hdr, gap=0.28)
        cine(
            self,
            p,
            hdr,
            [(phone, "grow"), (pass_card, "rise")],
            **_hdr_kw(g, hdr),
        )


class S91DraftOnly(ShotScene):
    """3D hardware smartphone with styled circular `icon_badge` paired with RTL legal-gap list."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s91_privacy_law_draft_only.jpg",
            darken=0.42,
            tint=0.44,
            focus=(0.35, 0.50),
            scrims=(
                ("top", 0.92, 0.44),
                ("bottom", 0.92, 0.50),
                ("right", 0.86, 0.60),
            ),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("تطبيق موعود… قانون غائب", accent=CORAL, title_size=52)
        phone = CH11_PLATES.phone_obj(
            width=2.35,
            top=(20, 74, 92),
            bottom=(14, 10, 52),
            rim=(45, 212, 191),
            tilt=3,
            screen_title="تطبيق موحد",
            screen_subtitle="بلا قانون حماية",
        )
        badge = icon_badge("shield-fill-exclamation", CORAL, size=0.72, shape="circle", stroke_width=3.0)
        phone_unit = Group(phone, badge).arrange(DOWN, buff=0.12)

        gaps = icon_label_list(
            [
                ("phone-fill", "تطبيق موحد للخدمات", None, TEAL),
                ("file-earmark-x-fill", "بلا قانون بيانات نافذ", None, CORAL),
                ("shield-fill-exclamation", "بلا جهة رقابة مختصة", None, GOLD),
            ],
            title_size=38,
            max_width=7.8,
            icon_height=0.54,
            item_buff=0.40,
        )
        g.place_in_body(rtl_row(gaps, phone_unit, buff=0.38), header_mob=hdr, gap=0.22)

        cine(
            self,
            p,
            hdr,
            [(phone, "grow"), (badge, "pop")] + [(r, "rise") for r in gaps.rows],
            **_hdr_kw(g, hdr),
        )


class S92NoDate(ShotScene):
    """True-3D `radial_gauge_3d` 0% empty-track emblem with flat un-tilted Arabic subtitle + unified RTL status stack."""

    def construct(self):
        p = CH11_PLATES.plate(
            "calendar.jpg",
            darken=0.44,
            tint=0.46,
            blur=10,
            focus=(0.50, 0.45),
            scrims=(("top", 0.90, 0.44), ("bottom", 0.92, 0.50), ("right", 0.78, 0.56)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("شوكت تبدي الحماية؟", accent=CORAL, title_size=54)

        deadline_gauge = frame_3d_safe(
            radial_gauge_3d(
                0.0,
                outer_radius=1.22,
                inner_radius=0.84,
                depth=0.34,
                color=CORAL,
                center_label=DATA_CENTER_OUTAGE_TARGET_PCT,
                subtitle="الإقرار الآن",
                label_size=48,
                subtitle_size=40,
                tilt_deg=(18, 0),
            )
        )
        status_badge = kpi_badge(
            "غير مُعلن",
            "موعد الإقرار",
            accent=CORAL,
            icon_name="calendar-x-fill",
            value_size=46,
            label_size=38,
            width=5.40,
            opacity=0.84,
        )
        note_card = glass_card(
            "بلا جدول ملزم",
            accent=GOLD,
            icon_name="file-earmark-x-fill",
            width=5.40,
            min_height=1.15,
            title_size=38,
            opacity=0.82,
        )
        right_col = Group(status_badge, note_card).arrange(DOWN, buff=0.22, aligned_edge=RIGHT)
        g.place_in_body(rtl_row(right_col, deadline_gauge, buff=0.48), header_mob=hdr, gap=0.22)

        cine(
            self,
            p,
            hdr,
            [(deadline_gauge, "grow"), (status_badge, "pop"), (note_card, "rise")],
            **_hdr_kw(g, hdr),
        )


class S92bDataGovernance(ShotScene):
    """Supreme Committee data governance framework (17 Dec 2026) with exact 2:3 bordered portrait."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s92b_data_governance_controls.jpg",
            darken=0.44,
            tint=0.42,
            focus=(0.50, 0.55),
            zoom=1.12,
            sat=1.10,
            scrims=(
                ("top", 0.92, 0.44),
                ("bottom", 0.94, 0.54),
                ("right", 0.72, 0.52),
                ("left", 0.72, 0.52),
            ),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("اللجنة العليا لحوكمة البيانات", accent=GOLD, title_size=50)
        chair_portrait = framed_portrait_clean(
            "علي الزيدي.png",
            width=2.60,
            height=3.90,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.22),
        )
        chair_caption = ar("علي الزيدي", size=38, color=GOLD)
        chair = Group(chair_portrait, chair_caption).arrange(DOWN, buff=0.14)
        points = icon_label_list(
            [
                ("calendar-check-fill", "17 كانون الأول 2026", None, GOLD),
                ("file-earmark-check-fill", "الإطار الوطني للبيانات", None, TEAL),
                ("shield-fill-exclamation", "مو قانون عام نافذ", None, CORAL),
                ("question-circle-fill", "هل قراراتها ملزمة؟", None, SKY),
            ],
            title_size=38,
            max_width=7.6,
            icon_height=0.48,
            item_buff=0.24,
        )
        g.split(points, chair, buff=0.55, header_mob=hdr, gap=0.20)
        cine(
            self,
            p,
            hdr,
            [(chair_portrait, "grow"), (chair_caption, "rise")] + [(r, "rise") for r in points.rows],
            **_hdr_kw(g, hdr),
        )
