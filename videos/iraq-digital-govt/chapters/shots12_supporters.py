"""Chapter 12 (S93–S101, supporters' argument, e-signature history & unsettled powers) — studio RTL rebuild."""
from __future__ import annotations

from manim import DOWN, LEFT, RIGHT, UP, Group, Rectangle, ThreeDScene

from chapters._helpers import (
    CH11_PLATES,
    ar_paragraph,
    cine_linear_hud as cine,
    comparison_columns,
    glass_card,
    icon_label_list,
    kpi_badge,
    progress_bar_rtl,
    rtl_grid,
    rtl_row,
)
from components.shot_helpers import mobile_portrait_card
from components.tokens import C
from pipeline.common import CORAL, GOLD, SKY, TEAL, VIOLET

CREAM = C.CREAM
photo_card = CH11_PLATES.photo_card_framed


def _hdr_kw(grid, hdr):
    """Keep `cine()` headline aligned flush to the RTLGrid header position."""
    return {
        "head_x": float(hdr.get_center()[0]),
        "head_max_width": float(grid.safe_x - grid.LOGO_CLEAR_LEFT_X),
    }


def _framed_labeled_photo(name, w, h, focal, border, text, *, darken=0.95):
    """Framed photo card with auto-wrapped Arabic caption inside a bottom dark strip."""
    card = photo_card(name, w, h, focal=focal, border=border, darken=darken)
    lab = ar_paragraph(
        text,
        max_width=w - 0.34,
        size=38,
        color=CREAM,
        line_buff=0.12,
        alignment="CENTER",
        max_lines=2,
        allow_latin=True,
    )
    strip_h = max(0.92, float(lab.height) + 0.30)
    strip = Rectangle(width=w, height=strip_h, fill_color=C.SHADOW, fill_opacity=0.86, stroke_width=0)
    strip.align_to(card[1], DOWN).align_to(card[1], LEFT)
    lab.align_to(strip, UP).align_to(strip, LEFT).shift(
        DOWN * ((strip_h - lab.height) / 2) + RIGHT * ((w - lab.width) / 2)
    )
    return Group(card, strip, lab)


# ================================================================ chapter 12
class S93ScatteredFields(ThreeDScene):
    """Three prior-home digital portfolios previously under the Prime Minister's Office."""

    def construct(self):
        p = CH11_PLATES.plate(
            "baghdad_view_crop.jpg",
            darken=0.50,
            tint=0.42,
            focus=(0.5, 0.78),
            zoom=1.6,
            scrims=(("top", 0.90, 0.44), ("bottom", 0.92, 0.52)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("حجة المؤيدين: ملفات مبعثرة", accent=GOLD, title_size=50)
        panels = [
            _framed_labeled_photo("s93_digital_transform_hub.jpg", 3.35, 2.95, (0.5, 0.45), TEAL, "التحول الرقمي"),
            _framed_labeled_photo("ch08_10/robot_gripper_helium7.jpg", 3.35, 2.95, (0.34, 0.34), VIOLET, "الذكاء الاصطناعي"),
            _framed_labeled_photo("ch08_10/ethernet_fix2.jpg", 3.35, 2.95, (0.5, 0.5), SKY, "الأمن السيبراني"),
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
            accent_bar="right",
        )
        body = Group(panels_row, note).arrange(DOWN, buff=0.32, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.28)
        cine(
            self,
            p,
            hdr,
            [(panels[0], "rise"), (panels[1], "rise"), (panels[2], "rise"), (note, "pop")],
            **_hdr_kw(g, hdr),
        )


class S93bAhmedKazem(ThreeDScene):
    """Supporters' voice (Ahmed Kazem, Al-Sabah) in a crisp RTL glass dossier."""

    def construct(self):
        p = CH11_PLATES.bleed(
            "ch05_07/newspapers.jpg",
            side="left",
            frac=0.45,
            darken=0.48,
            tint=0.42,
            blur=10,
            focus=(0.5, 0.5),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("صوت المؤيدين", accent=TEAL, title_size=54)
        quote_card = glass_card(
            "أحمد كاظم — خبير تحول رقمي",
            bullets=[
                "فرصة مهمة لتنظيم التحول",
                "بشرط صلاحيات واضحة",
                "المصدر: صحيفة الصباح",
            ],
            accent=TEAL,
            icon_name="patch-check-fill",
            width=7.1,
            min_height=3.45,
            title_size=40,
            body_size=38,
            opacity=0.82,
            accent_bar="both",
        )
        g.place_in_body(quote_card, header_mob=hdr, gap=0.34, align="RIGHT")
        quote_card.align_to(hdr, RIGHT)
        cine(self, p, hdr, [(quote_card, "rise")], **_hdr_kw(g, hdr))


class S94NoMinisterNoBudget(ThreeDScene):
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
            _framed_labeled_photo("s94_cabinet_table_chair.jpg", 3.35, 3.25, (0.55, 0.55), SKY, "لا وزير يمثّلها"),
            _framed_labeled_photo("iraqi_dinar_bundles_s101.jpg", 3.35, 3.25, (0.55, 0.50), GOLD, "لا ميزانية مستقلة"),
            _framed_labeled_photo("cables.jpg", 3.35, 3.25, (0.50, 0.40), CORAL, "يصعّب الربط"),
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


class S95MinisterSolved(ThreeDScene):
    """Uniform framed minister portrait paired with solved vs remaining RTL checklist."""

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
        minister = mobile_portrait_card(
            "darraji",
            "محمد الدراجي",
            "وزير الاقتصاد الرقمي",
            width=2.35,
            height=2.55,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.24),
            caption_width=3.6,
        )
        status = icon_label_list(
            [
                ("check-circle-fill", "صار إلها وزير يمثّلها", None, TEAL),
                ("file-earmark-x-fill", "بلا قانون خاص منشور", None, GOLD),
                ("wallet-fill", "بلا ميزانية مستقلة معلنة", None, CORAL),
            ],
            title_size=40,
            max_width=6.9,
            icon_height=0.48,
            item_buff=0.34,
        )
        g.place_in_body(rtl_row(status, minister, buff=0.60), header_mob=hdr, gap=0.26)
        cine(
            self,
            p,
            hdr,
            [(minister.portrait, "grow"), (minister.caption, "rise")] + [(r, "rise") for r in status.rows],
            **_hdr_kw(g, hdr),
        )


class S96DedicatedMinistry(ThreeDScene):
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
            right_items=[
                "فرض التكامل بين الوزارات",
                "توحيد المنصات والملفات",
            ],
            left_items=[
                "تحديث قوانين متأخرة",
                "حسم الأطر القانونية",
            ],
            right_accent=TEAL,
            left_accent=VIOLET,
            right_icon="link-45deg",
            left_icon="file-earmark-check-fill",
            col_width=5.35,
            min_height=3.1,
            buff=0.48,
            opacity=0.80,
        )
        g.place_in_body(cols, header_mob=hdr, gap=0.34)
        cine(
            self,
            p,
            hdr,
            [(cols.right_col, "rise"), (cols.left_col, "rise")],
            **_hdr_kw(g, hdr),
        )


class S97SignatureLaw2012(ThreeDScene):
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
        hdr = g.header_zone("قانون نام سنين", accent=GOLD, title_size=54)
        kpi = kpi_badge(
            "13 سنة",
            "قانون التوقيع الإلكتروني بلا تعليمات",
            accent=GOLD,
            icon_name="clock-history",
            value_size=68,
            label_size=38,
            width=6.8,
            opacity=0.82,
        )
        bar = progress_bar_rtl(
            "فترة الانتظار من 2012 إلى 2025",
            1.0,
            value_text="2012 – 2025",
            color=CORAL,
            width=6.8,
            height=0.28,
            label_size=38,
        )
        stack = Group(kpi, bar).arrange(DOWN, buff=0.45, aligned_edge=RIGHT)
        g.place_in_body(stack, header_mob=hdr, gap=0.34, align="RIGHT")
        stack.align_to(hdr, RIGHT)
        cine(self, p, hdr, [(kpi, "pop"), (bar, "rise")], **_hdr_kw(g, hdr))


class S98Instructions2025(ThreeDScene):
    """Instructions No. 1 of 2025 issued by MoC vs absent new ministry (zero ring overlap)."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s98_esignature_instructions_2025.jpg",
            darken=0.50,
            tint=0.40,
            scrims=(("top", 0.90, 0.44), ("bottom", 0.92, 0.52)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("منو أصدر التعليمات؟", accent=TEAL, title_size=54)
        cols = comparison_columns(
            "تعليمات 1 لسنة 2025",
            "الوزارة الجديدة",
            right_items=[
                "نُشرت بالوقائع العراقية في أيار",
                "صدرت عن الاتصالات وحدها",
            ],
            left_items=[
                "ما چانت موجودة أصلاً",
                "الإصدار سبق تأسيسها",
            ],
            right_accent=TEAL,
            left_accent=CORAL,
            right_icon="file-earmark-check-fill",
            left_icon="building-x",
            col_width=5.35,
            min_height=3.15,
            buff=0.48,
            opacity=0.82,
        )
        g.place_in_body(cols, header_mob=hdr, gap=0.34)
        cine(
            self,
            p,
            hdr,
            [(cols.right_col, "pop"), (cols.left_col, "rise")],
            **_hdr_kw(g, hdr),
        )


class S99MarketActivation(ThreeDScene):
    """Legislation on paper vs unknown actual market adoption."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s99_market_esignature_activation.jpg",
            darken=0.46,
            tint=0.42,
            focus=(0.5, 0.60),
            sat=1.12,
            scrims=(("top", 0.94, 0.54), ("bottom", 0.90, 0.48)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("التشريع وحده ما يكفي", accent=GOLD, title_size=52)
        cols = comparison_columns(
            "قانون وتعليمات",
            "شگد بالسوق؟",
            right_items=[
                "قانون التوقيع الإلكتروني موجود",
                "التعليمات التنفيذية نُشرت",
            ],
            left_items=[
                "الاستخدام الفعلي غير معلوم",
                "المعيار بالتطبيق لا بالنص",
            ],
            right_accent=TEAL,
            left_accent=CORAL,
            right_icon="file-earmark-check-fill",
            left_icon="question-circle-fill",
            col_width=5.35,
            min_height=3.15,
            buff=0.48,
            opacity=0.82,
        )
        g.place_in_body(cols, header_mob=hdr, gap=0.34)
        cine(
            self,
            p,
            hdr,
            [(cols.right_col, "rise"), (cols.left_col, "pop")],
            **_hdr_kw(g, hdr),
        )


class S100CompetitorNotUnifier(ThreeDScene):
    """Unifier vs competitor across the three existing digital/monetary institutions."""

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
            "الحجة تضعف إذا نافست الوزارة الجهات القائمة بدل توحيدها",
            accent=GOLD,
            icon_name="bank",
            width=10.4,
            min_height=1.05,
            title_size=38,
            opacity=0.82,
            accent_bar="right",
        )
        body_cards = [
            glass_card(
                "الاتصالات",
                body="البنية والبيانات",
                accent=SKY,
                icon_name="building-fill",
                width=3.25,
                min_height=1.95,
                title_size=40,
                body_size=38,
                opacity=0.80,
                accent_bar="right",
            ),
            glass_card(
                "الإعلام",
                body="هيئة التنظيم",
                accent=VIOLET,
                icon_name="broadcast",
                width=3.25,
                min_height=1.95,
                title_size=40,
                body_size=38,
                opacity=0.80,
                accent_bar="right",
            ),
            glass_card(
                "المركزي",
                body="السياسة النقدية",
                accent=TEAL,
                icon_name="bank",
                width=3.25,
                min_height=1.95,
                title_size=40,
                body_size=38,
                opacity=0.80,
                accent_bar="right",
            ),
        ]
        bodies = rtl_row(*body_cards, buff=0.32)
        body = Group(hub, bodies).arrange(DOWN, buff=0.38, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.32)
        cine(
            self,
            p,
            hdr,
            [(hub, "rise")] + [(c, "pop") for c in body_cards],
            **_hdr_kw(g, hdr),
        )


class S101PowersUnsettled(ThreeDScene):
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
            _framed_labeled_photo("telecom_mast_sunset.jpg", 3.35, 3.25, (0.36, 0.42), SKY, "الاتصالات موجودة أصلاً"),
            _framed_labeled_photo("s101_central_bank_monetary.jpg", 3.35, 3.25, (0.55, 0.50), TEAL, "العملة بيد المركزي"),
            _framed_labeled_photo("pexels_7968067.jpg", 3.35, 3.25, (0.58, 0.42), CORAL, "مسودة القانون ما منشورة"),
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
