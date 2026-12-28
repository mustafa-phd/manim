"""Chapter 12 (S93–S101, supporters' argument, e-signature history & unsettled powers) — Wave 30F RTL rebuild.

Removes duplicated portrait name/title in S93b, aligns speaker portraits to exact 2:3
official headshots, removes cramped 3.20 height caps, and equalizes multi-card rows via `card_row`.
"""
from __future__ import annotations

from functools import partial

from episode_facts import ESIGN_LAW_GAP_YEARS_AR
from manim import DOWN, RIGHT, UP, Group

from chapters._helpers import (
    CH11_PLATES,
    ar,
    cine_linear_hud as cine,
    framed_portrait_clean,
    glass_card,
    icon_label_list,
    kpi_badge,
    progress_bar_rtl,
    rtl_grid,
)
from components import ShotScene
from components.arabic import ar_numeric_expr
from components.cards import card_row, framed_labeled_photo
from components.shot_helpers import _hdr_kw, play_rehook_beat as _play_rehook_beat
from components.tokens import C, OPACITY
from pipeline.common import CORAL, GOLD, SKY, TEAL, VIOLET, label_plate

CREAM = C.CREAM
photo_card = CH11_PLATES.photo_card_framed

play_rehook_beat = partial(
    _play_rehook_beat,
    cue_key="s97.thirteen_years",
    text="13 سنة انتظار بلا تعليمات",
    accent=GOLD,
    icon_name="clock-history",
    bottom_buff=1.55,
)


# ================================================================ chapter 12
class S93ScatteredFields(ShotScene):
    """Three prior-home digital portfolios previously under the Prime Minister's Office."""

    def construct(self):
        p = CH11_PLATES.plate(
            "baghdad_view_crop.jpg",
            darken=0.50,
            tint=0.40,
            focus=(0.5, 0.78),
            zoom=1.6,
            scrims=(("top", 0.90, 0.44), ("bottom", 0.92, 0.52)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("حجة المؤيدين: ملفات مبعثرة", accent=GOLD, title_size=50)
        panels = [
            framed_labeled_photo(
                "s93_digital_transform_hub.jpg",
                "التحول",
                width=3.55,
                height=2.45,
                accent=TEAL,
                focal=(0.5, 0.45),
                pad_x=0.18,
                photo_factory=photo_card,
            ),
            framed_labeled_photo(
                "ch08_10/robot_gripper_helium7.jpg",
                "الذكاء",
                width=3.55,
                height=2.45,
                accent=VIOLET,
                focal=(0.50, 0.42),
                pad_x=0.18,
                photo_factory=photo_card,
            ),
            framed_labeled_photo(
                "ch08_10/ethernet_fix2.jpg",
                "الأمن",
                width=3.55,
                height=2.45,
                accent=SKY,
                focal=(0.5, 0.5),
                pad_x=0.18,
                photo_factory=photo_card,
            ),
        ]
        panels_row = Group(*reversed(panels)).arrange(RIGHT, buff=0.14)
        note = glass_card(
            "تشكيلات بمكتب رئيس الوزراء",
            body="بتعليمات 2025",
            accent=GOLD,
            icon_name="building-fill",
            width=10.93,
            min_height=1.45,
            title_size=38,
            body_size=38,
            opacity=0.80,
            content_align="top",
        )
        body = Group(panels_row, note).arrange(DOWN, buff=0.18, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.18)
        cine(
            self,
            p,
            hdr,
            [(panels[0], "rise"), (panels[1], "rise"), (panels[2], "rise"), (note, "pop")],
            **_hdr_kw(g, hdr),
        )


class S93bAhmedKazem(ShotScene):
    """Supporters' voice (Ahmed Kazem): upgraded Wave 34C-2 2:3 portrait on RIGHT beside bulleted RTL quote card on LEFT."""

    def construct(self):
        p = CH11_PLATES.plate(
            "ch05_07/newspapers.jpg",
            darken=0.46,
            tint=0.40,
            blur=4,
            focus=(0.5, 0.5),
            scrims=(("top", 0.90, 0.44), ("bottom", 0.92, 0.52)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("صوت المؤيدين", accent=TEAL, title_size=54)
        portrait = framed_portrait_clean(
            "أحمد كاظم.png",
            width=2.76,
            height=4.14,
            border=TEAL,
            border_width=10,
            focus=(0.5, 0.22),
        )
        quote_card = glass_card(
            "أحمد كاظم",
            bullets=[
                "خبير تحول رقمي",
                "فرصة لتنظيم الملف",
                "بشرط صلاحيات واضحة",
            ],
            accent=TEAL,
            icon_name="patch-check-fill",
            width=7.10,
            min_height=3.10,
            title_size=44,
            body_size=38,
            opacity=OPACITY.glass,
            content_align="top",
        )
        g.speaker_split(portrait, quote_card, buff=0.45, header_mob=hdr, gap=0.20)
        cine(
            self,
            p,
            hdr,
            [(portrait, "grow"), (quote_card, "rise")],
            **_hdr_kw(g, hdr),
        )


class S94NoMinisterNoBudget(ShotScene):
    """Three institutional bottlenecks cited by supporters before the ministry."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s94_no_minister_no_budget.jpg",
            darken=0.50,
            tint=0.38,
            focus=(0.5, 0.36),
            zoom=1.25,
            sat=1.20,
            blur=3,
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.50)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("توزيع يشتت المسؤولية", accent=CORAL, title_size=52)
        cards = [
            framed_labeled_photo(
                "s94_cabinet_table_chair.jpg",
                "بلا وزير",
                width=3.55,
                height=3.20,
                accent=SKY,
                focal=(0.55, 0.55),
                pad_x=0.18,
                max_lines=1,
                photo_factory=photo_card,
            ),
            framed_labeled_photo(
                "iraqi_dinar_bundles_s101.jpg",
                "بلا ميزانية",
                width=3.55,
                height=3.20,
                accent=GOLD,
                focal=(0.55, 0.50),
                pad_x=0.18,
                max_lines=1,
                photo_factory=photo_card,
            ),
            framed_labeled_photo(
                "cables.jpg",
                "يصعّب الربط",
                width=3.55,
                height=3.20,
                accent=CORAL,
                focal=(0.50, 0.40),
                pad_x=0.18,
                max_lines=1,
                photo_factory=photo_card,
            ),
        ]
        row = Group(*reversed(cards)).arrange(RIGHT, buff=0.14)
        g.place_in_body(row, header_mob=hdr, gap=0.34)
        cine(
            self,
            p,
            hdr,
            [(cards[0], "rise"), (cards[1], "rise"), (cards[2], "pop")],
            **_hdr_kw(g, hdr),
        )


class S95MinisterSolved(ShotScene):
    """Upgraded 2:3 framed minister portrait on RIGHT paired with solved vs remaining RTL checklist on LEFT."""

    def construct(self):
        p = CH11_PLATES.bleed(
            "pexels_3778622.jpg",
            side="left",
            frac=0.45,
            darken=0.46,
            tint=0.42,
            focus=(0.5, 0.45),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("شنو انحل؟ شنو بقى؟", accent=GOLD, title_size=52)
        minister_portrait = framed_portrait_clean(
            "darraji",
            width=2.64,
            height=3.96,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.22),
        )
        minister_caption = ar("محمد الدراجي", size=38, color=GOLD)
        minister = Group(minister_portrait, minister_caption).arrange(DOWN, buff=0.14)
        status = icon_label_list(
            [
                ("check-circle-fill", "صار إلها وزير يمثّلها", None, TEAL),
                ("file-earmark-x-fill", "بلا قانون خاص منشور", None, GOLD),
                ("wallet-fill", "بلا ميزانية مستقلة", None, CORAL),
            ],
            title_size=38,
            max_width=7.5,
            icon_height=0.52,
            item_buff=0.32,
        )
        g.speaker_split(minister, status, buff=0.50, header_mob=hdr, gap=0.20)
        cine(
            self,
            p,
            hdr,
            [(minister_portrait, "grow"), (minister_caption, "rise")] + [(r, "rise") for r in status.rows],
            **_hdr_kw(g, hdr),
        )


class S96DedicatedMinistry(ShotScene):
    """Two core promises of a dedicated ministry: data linking & legislation updates."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s96_dedicated_ministry_case.jpg",
            darken=0.46,
            tint=0.42,
            focus=(0.5, 0.34),
            zoom=1.30,
            sat=1.15,
            scrims=(("top", 0.94, 0.50), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("ليش وزارة متفرغة؟", accent=GOLD, title_size=52)
        right_col = glass_card(
            "ربط البيانات",
            body="فرض التكامل وتوحيد المنصات بين الوزارات",
            accent=TEAL,
            icon_name="link-45deg",
            width=5.45,
            min_height=2.45,
            title_size=38,
            body_size=38,
            opacity=0.80,
            content_align="top",
        )
        left_col = glass_card(
            "التشريعات",
            body="تحديث القوانين المتأخرة وحسم الأطر",
            accent=VIOLET,
            icon_name="file-earmark-check-fill",
            width=5.45,
            min_height=2.45,
            title_size=38,
            body_size=38,
            opacity=0.80,
            content_align="top",
        )
        cols = card_row([right_col, left_col], buff=0.32, aligned_edge=UP, rtl=True)
        g.place_in_body(cols, header_mob=hdr, gap=0.22)
        cine(
            self,
            p,
            hdr,
            [(right_col, "rise"), (left_col, "rise")],
            **_hdr_kw(g, hdr),
        )


class S97SignatureLaw2012(ShotScene):
    """2012 e-signature law + ~13 sleeping years without executive instructions."""

    def construct(self):
        p = CH11_PLATES.bleed(
            "signing.jpg",
            side="left",
            frac=0.44,
            darken=0.42,
            tint=0.46,
            blur=6,
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("قانون نام سنين", accent=GOLD, title_size=50)
        gap_num, gap_unit = ESIGN_LAW_GAP_YEARS_AR.split(" ", 1)
        kpi = kpi_badge(
            gap_num,
            "قانون بلا تعليمات",
            unit=gap_unit,
            unit_color=C.CREAM,
            accent=GOLD,
            icon_name="clock-history",
            value_size=64,
            label_size=38,
            width=7.3,
            opacity=OPACITY.kpi,
        )
        bar = progress_bar_rtl(
            "فترة الانتظار",
            1.0,
            value_text=ar_numeric_expr("2012 – 2025"),
            color=CORAL,
            width=7.3,
            height=0.24,
            label_size=38,
        )
        stack = Group(kpi, bar).arrange(DOWN, buff=0.28, aligned_edge=RIGHT)
        g.place_in_body(stack, header_mob=hdr, gap=0.22, align="RIGHT")
        stack.align_to(hdr, RIGHT)
        cine(self, p, hdr, [(kpi, "pop"), (bar, "rise")], **_hdr_kw(g, hdr))
        play_rehook_beat(self, cue_key="s97.thirteen_years")


class S98Instructions2025(ShotScene):
    """Instructions No. 1 of 2025 issued by MoC vs absent new ministry."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s98_esignature_instructions_2025.jpg",
            darken=0.52,
            tint=0.38,
            scrims=(("top", 0.90, 0.44), ("bottom", 0.92, 0.52)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("منو أصدر التعليمات؟", accent=TEAL, title_size=54)
        right_col = glass_card(
            "الاتصالات",
            body="أصدرت تعليمات 1 / 2025 بالوقائع في أيار",
            accent=TEAL,
            icon_name="file-earmark-check-fill",
            width=5.45,
            min_height=2.45,
            title_size=38,
            body_size=38,
            opacity=0.82,
            content_align="top",
        )
        left_col = glass_card(
            "الوزارة",
            body="ما چانت موجودة أصلاً — الإصدار سبق تأسيسها",
            accent=CORAL,
            icon_name="building-x",
            width=5.45,
            min_height=2.45,
            title_size=38,
            body_size=38,
            opacity=0.82,
            content_align="top",
        )
        cols = card_row([right_col, left_col], buff=0.32, aligned_edge=UP, rtl=True)
        g.place_in_body(cols, header_mob=hdr, gap=0.22)
        cine(
            self,
            p,
            hdr,
            [(right_col, "pop"), (left_col, "rise")],
            **_hdr_kw(g, hdr),
        )


class S99MarketActivation(ShotScene):
    """Legislation on paper vs unknown actual market adoption."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s99_market_esignature_activation.jpg",
            darken=0.50,
            tint=0.38,
            focus=(0.5, 0.55),
            sat=1.10,
            scrims=(("top", 0.92, 0.48), ("bottom", 0.90, 0.48)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("التشريع وحده ما يكفي", accent=GOLD, title_size=48)
        right_col = glass_card(
            "التشريع",
            body="قانون التوقيع موجود والتعليمات نُشرت 2025",
            accent=TEAL,
            icon_name="file-earmark-check-fill",
            width=5.45,
            min_height=2.45,
            title_size=38,
            body_size=38,
            opacity=0.82,
            content_align="top",
        )
        left_col = glass_card(
            "السوق؟",
            body="الاستخدام غير معلوم والمعيار بالتطبيق",
            accent=CORAL,
            icon_name="question-circle-fill",
            width=5.45,
            min_height=2.45,
            title_size=38,
            body_size=38,
            opacity=0.82,
            content_align="top",
        )
        cols = card_row([right_col, left_col], buff=0.32, aligned_edge=UP, rtl=True)
        g.place_in_body(cols, header_mob=hdr, gap=0.22)
        cine(
            self,
            p,
            hdr,
            [(right_col, "rise"), (left_col, "pop")],
            **_hdr_kw(g, hdr),
        )


class S100CompetitorNotUnifier(ShotScene):
    """Unifier vs competitor across the three existing institutions in a unified equalized `card_row`."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s100_competitor_not_unifier.jpg",
            darken=0.44,
            tint=0.46,
            zoom=1.45,
            focus=(0.5, 0.54),
            sat=1.05,
            scrims=(("top", 0.92, 0.48), ("bottom", 0.94, 0.56)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("إذا وحّد… ما نافس", accent=GOLD, title_size=54)
        cards = [
            glass_card(
                "الاتصالات",
                body="البنية التحتية",
                accent=SKY,
                icon_name="building-fill",
                width=3.65,
                min_height=1.70,
                max_height=2.20,
                title_size=38,
                body_size=38,
                opacity=0.82,
                content_align="top",
            ),
            glass_card(
                "الإعلام",
                body="التنظيم",
                accent=VIOLET,
                icon_name="broadcast",
                width=3.65,
                min_height=1.70,
                max_height=2.20,
                title_size=38,
                body_size=38,
                opacity=0.82,
                content_align="top",
            ),
            glass_card(
                "المركزي",
                body="المدفوعات",
                accent=TEAL,
                icon_name="bank",
                width=3.65,
                min_height=1.70,
                max_height=2.20,
                title_size=38,
                body_size=38,
                opacity=0.82,
                content_align="top",
            ),
        ]
        row = card_row(cards, buff=0.08, aligned_edge=UP, rtl=True)
        verdict = label_plate(
            ar("منافسة الجهات القائمة تضعف الحجة", size=38, color=GOLD),
            color=GOLD,
            pad_x=0.34,
            pad_y=0.14,
            opacity=0.86,
        )
        body = Group(row, verdict).arrange(DOWN, buff=0.28, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.22)
        cine(
            self,
            p,
            hdr,
            [(c, "rise") for c in cards] + [(verdict, "pop")],
            **_hdr_kw(g, hdr),
        )


class S101PowersUnsettled(ShotScene):
    """Three framed photo cards showing why ministerial powers remain unsettled."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s101_powers_unsettled_triad.jpg",
            darken=0.44,
            tint=0.46,
            blur=2,
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.52)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("الصلاحيات مو محسومة", accent=CORAL, title_size=54)
        cards = [
            framed_labeled_photo(
                "telecom_mast_sunset.jpg",
                "الاتصالات",
                width=3.55,
                height=3.20,
                accent=SKY,
                focal=(0.36, 0.42),
                pad_x=0.18,
                max_lines=1,
                photo_factory=photo_card,
            ),
            framed_labeled_photo(
                "s101_central_bank_monetary.jpg",
                "المركزي",
                width=3.55,
                height=3.20,
                accent=TEAL,
                focal=(0.55, 0.50),
                pad_x=0.18,
                max_lines=1,
                photo_factory=photo_card,
            ),
            framed_labeled_photo(
                "pexels_7968067.jpg",
                "المسودة",
                width=3.55,
                height=3.20,
                accent=CORAL,
                focal=(0.50, 0.48),
                pad_x=0.18,
                max_lines=1,
                photo_factory=photo_card,
            ),
        ]
        row = Group(*reversed(cards)).arrange(RIGHT, buff=0.14)
        g.place_in_body(row, header_mob=hdr, gap=0.34)
        cine(
            self,
            p,
            hdr,
            [(c, "rise") for c in cards],
            **_hdr_kw(g, hdr),
        )
