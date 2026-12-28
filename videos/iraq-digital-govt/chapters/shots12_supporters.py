"""Chapter 12 (S93–S101, supporters' argument, e-signature history & unsettled powers) — Wave 30F RTL rebuild.

Removes duplicated portrait name/title in S93b, aligns speaker portraits to exact 2:3
official headshots, removes cramped 3.20 height caps, and equalizes multi-card rows via `card_row`.
"""
from __future__ import annotations

from manim import DOWN, RIGHT, Group

from chapters._helpers import (
    CH11_PLATES,
    cine_linear_hud as cine,
    comparison_columns,
    glass_card,
    icon_label_list,
    kpi_badge,
    progress_bar_rtl,
    rtl_grid,
    rtl_row,
)
from components import ShotScene
from components.arabic import ar_numeric_expr
from components.cards import framed_labeled_photo
from components.shot_helpers import _hdr_kw, mobile_portrait_card
from components.tokens import C
from pipeline.common import CORAL, GOLD, SKY, TEAL, VIOLET

CREAM = C.CREAM
photo_card = CH11_PLATES.photo_card_framed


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
                "التحول الرقمي",
                width=3.35,
                height=2.48,
                accent=TEAL,
                focal=(0.5, 0.45),
                photo_factory=photo_card,
            ),
            framed_labeled_photo(
                "ch08_10/robot_gripper_helium7.jpg",
                "الذكاء الاصطناعي",
                width=3.35,
                height=2.48,
                accent=VIOLET,
                focal=(0.50, 0.42),
                photo_factory=photo_card,
            ),
            framed_labeled_photo(
                "ch08_10/ethernet_fix2.jpg",
                "الأمن السيبراني",
                width=3.35,
                height=2.48,
                accent=SKY,
                focal=(0.5, 0.5),
                photo_factory=photo_card,
            ),
        ]
        panels_row = Group(*reversed(panels)).arrange(RIGHT, buff=0.36)
        note = glass_card(
            "تشكيلات بمكتب رئيس الوزراء بتعليمات 2025",
            accent=GOLD,
            icon_name="building-fill",
            width=10.6,
            min_height=0.92,
            title_size=38,
            opacity=0.80,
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
    """Supporters' voice (Ahmed Kazem, Al-Sabah): 2:3 bordered portrait paired beside non-duplicated RTL quote card."""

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
        quote_card = glass_card(
            "رأي خبير التحول الرقمي",
            body="فرصة لتنظيم التحول بشرط صلاحيات واضحة · الصباح",
            accent=TEAL,
            icon_name="patch-check-fill",
            width=6.60,
            min_height=2.35,
            title_size=38,
            body_size=38,
            opacity=0.82,
            content_align="top",
        )
        portrait = mobile_portrait_card(
            "أحمد كاظم.png",
            "أحمد كاظم",
            role=None,
            width=2.70,
            height=4.05,
            border=TEAL,
            border_width=10,
            focus=(0.5, 0.24),
            caption_width=3.6,
        )
        g.split(quote_card, portrait, buff=0.38, header_mob=hdr, gap=0.14)
        cine(
            self,
            p,
            hdr,
            [(portrait.portrait, "grow"), (portrait.caption, "rise"), (quote_card, "rise")],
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
                "لا وزير يمثّلها",
                width=3.35,
                height=3.25,
                accent=SKY,
                focal=(0.55, 0.55),
                photo_factory=photo_card,
            ),
            framed_labeled_photo(
                "iraqi_dinar_bundles_s101.jpg",
                "لا ميزانية مستقلة",
                width=3.35,
                height=3.25,
                accent=GOLD,
                focal=(0.55, 0.50),
                photo_factory=photo_card,
            ),
            framed_labeled_photo(
                "cables.jpg",
                "يصعّب الربط",
                width=3.35,
                height=3.25,
                accent=CORAL,
                focal=(0.50, 0.40),
                photo_factory=photo_card,
            ),
        ]
        row = Group(*reversed(cards)).arrange(RIGHT, buff=0.38)
        g.place_in_body(row, header_mob=hdr, gap=0.34)
        cine(
            self,
            p,
            hdr,
            [(cards[0], "rise"), (cards[1], "rise"), (cards[2], "pop")],
            **_hdr_kw(g, hdr),
        )


class S95MinisterSolved(ShotScene):
    """Exact 2:3 framed minister portrait paired with solved vs remaining RTL checklist."""

    def construct(self):
        p = CH11_PLATES.plate(
            "pexels_3778622.jpg",
            darken=0.78,
            tint=0.68,
            blur=18,
            focus=(0.5, 0.45),
            scrims=(("top", 0.92, 0.44), ("bottom", 0.94, 0.52)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("شنو انحل؟ شنو بقى؟", accent=GOLD, title_size=52)
        minister = mobile_portrait_card(
            "darraji",
            "محمد الدراجي",
            role=None,
            width=2.70,
            height=4.05,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.20),
            caption_width=3.6,
        )
        status = icon_label_list(
            [
                ("check-circle-fill", "صار إلها وزير يمثّلها", None, TEAL),
                ("file-earmark-x-fill", "بلا قانون خاص منشور", None, GOLD),
                ("wallet-fill", "بلا ميزانية مستقلة معلنة", None, CORAL),
            ],
            title_size=40,
            max_width=6.6,
            icon_height=0.52,
            item_buff=0.24,
        )
        g.split(status, minister, buff=0.40, header_mob=hdr, gap=0.14)
        cine(
            self,
            p,
            hdr,
            [(minister.portrait, "grow"), (minister.caption, "rise")] + [(r, "rise") for r in status.rows],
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
        cols = comparison_columns(
            "ربط البيانات",
            "تحديث التشريعات",
            right_body="فرض التكامل وتوحيد المنصات بين الوزارات",
            left_body="تحديث القوانين المتأخرة وحسم الأطر",
            right_accent=TEAL,
            left_accent=VIOLET,
            right_icon="link-45deg",
            left_icon="file-earmark-check-fill",
            col_width=5.40,
            min_height=2.45,
            buff=0.32,
            opacity=0.80,
        )
        g.place_in_body(cols, header_mob=hdr, gap=0.22)
        cine(
            self,
            p,
            hdr,
            [(cols.right_col, "rise"), (cols.left_col, "rise")],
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
        kpi = kpi_badge(
            "13 سنة",
            "قانون التوقيع الإلكتروني بلا تعليمات",
            accent=GOLD,
            icon_name="clock-history",
            value_size=62,
            label_size=38,
            width=6.6,
            opacity=0.82,
        )
        bar = progress_bar_rtl(
            "فترة الانتظار بلا تعليمات",
            1.0,
            value_text=ar_numeric_expr("2012 – 2025"),
            color=CORAL,
            width=6.6,
            height=0.24,
            label_size=38,
        )
        stack = Group(kpi, bar).arrange(DOWN, buff=0.28, aligned_edge=RIGHT)
        g.place_in_body(stack, header_mob=hdr, gap=0.22, align="RIGHT")
        stack.align_to(hdr, RIGHT)
        cine(self, p, hdr, [(kpi, "pop"), (bar, "rise")], **_hdr_kw(g, hdr))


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
        cols = comparison_columns(
            "تعليمات 1 لسنة 2025",
            "الوزارة الجديدة",
            right_body="نُشرت بالوقائع في أيار عن الاتصالات وحدها",
            left_body="ما چانت موجودة أصلاً — الإصدار سبق تأسيسها",
            right_accent=TEAL,
            left_accent=CORAL,
            right_icon="file-earmark-check-fill",
            left_icon="building-x",
            col_width=5.40,
            min_height=2.45,
            buff=0.32,
            opacity=0.82,
        )
        g.place_in_body(cols, header_mob=hdr, gap=0.22)
        cine(
            self,
            p,
            hdr,
            [(cols.right_col, "pop"), (cols.left_col, "rise")],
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
        cols = comparison_columns(
            "قانون وتعليمات",
            "شگد بالسوق؟",
            right_body="قانون التوقيع موجود والتعليمات نُشرت 2025",
            left_body="الاستخدام غير معلوم والمعيار بالتطبيق",
            right_accent=TEAL,
            left_accent=CORAL,
            right_icon="file-earmark-check-fill",
            left_icon="question-circle-fill",
            col_width=5.40,
            min_height=2.45,
            buff=0.32,
            opacity=0.82,
        )
        g.place_in_body(cols, header_mob=hdr, gap=0.22)
        cine(
            self,
            p,
            hdr,
            [(cols.right_col, "rise"), (cols.left_col, "pop")],
            **_hdr_kw(g, hdr),
        )


class S100CompetitorNotUnifier(ShotScene):
    """Unifier vs competitor across the three existing digital/monetary institutions in equalized `card_row`."""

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
        hub = glass_card(
            "منافسة لا توحيد",
            body="تضعف الحجة إذا نافست الوزارة الجهات القائمة",
            accent=GOLD,
            icon_name="bank",
            width=4.65,
            min_height=2.60,
            title_size=38,
            body_size=38,
            opacity=0.82,
        )
        bodies = icon_label_list(
            [
                ("building-fill", "الاتصالات — البنية", None, SKY),
                ("broadcast", "الإعلام — التنظيم", None, VIOLET),
                ("bank", "المركزي — المدفوعات", None, TEAL),
            ],
            title_size=38,
            max_width=5.40,
            icon_height=0.52,
            item_buff=0.34,
        )
        g.place_in_body(rtl_row(bodies, hub, buff=0.32), header_mob=hdr, gap=0.26)
        cine(
            self,
            p,
            hdr,
            [(r, "rise") for r in bodies.rows] + [(hub, "pop")],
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
                "الاتصالات موجودة أصلاً",
                width=3.35,
                height=3.25,
                accent=SKY,
                focal=(0.36, 0.42),
                photo_factory=photo_card,
            ),
            framed_labeled_photo(
                "s101_central_bank_monetary.jpg",
                "العملة بيد المركزي",
                width=3.35,
                height=3.25,
                accent=TEAL,
                focal=(0.55, 0.50),
                photo_factory=photo_card,
            ),
            framed_labeled_photo(
                "pexels_7968067.jpg",
                "مسودة القانون ما منشورة",
                width=3.35,
                height=3.25,
                accent=CORAL,
                focal=(0.50, 0.48),
                photo_factory=photo_card,
            ),
        ]
        row = Group(*reversed(cards)).arrange(RIGHT, buff=0.38)
        g.place_in_body(row, header_mob=hdr, gap=0.34)
        cine(
            self,
            p,
            hdr,
            [(c, "rise") for c in cards],
            **_hdr_kw(g, hdr),
        )
