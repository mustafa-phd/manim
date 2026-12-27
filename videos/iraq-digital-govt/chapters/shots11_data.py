"""Chapter 11 (S87–S92b, sensitive data & Iraq Pass) — studio RTL rebuild."""
from __future__ import annotations

from manim import DOWN, LEFT, RIGHT, UP, Circle, Group, Rectangle, ThreeDScene, VGroup

from chapters._helpers import (
    CH11_PLATES,
    cine_linear_hud as cine,
    comparison_columns,
    fit_width,
    glass_card,
    icon_label_list,
    kpi_badge,
    portrait_card_rtl,
    rtl_grid,
    rtl_row,
)
from components.cards import paper_sheet
from components.shot_helpers import shot_big as big
from components.tokens import C, ensure_contrast
from pipeline.common import (
    CORAL,
    GOLD,
    SKY,
    TEAL,
    badge_clear,
    clamp_safe,
    icon,
    num,
    qmark,
)

CREAM = C.CREAM
glow = CH11_PLATES.glow_mob


def _hdr_kw(grid, hdr):
    """Keep `cine()` headline aligned flush to the RTLGrid header position."""
    return {
        "head_x": float(hdr.get_center()[0]),
        "head_max_width": float(grid.safe_x - grid.LOGO_CLEAR_LEFT_X),
    }


# ================================================================ chapter 11
class S87SensitiveTransfer(ThreeDScene):
    """Three sensitive data streams converging on a unified application."""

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
        hdr = g.header_zone("بيانات حساسة تحت تطبيق واحد", accent=CORAL, title_size=50)
        hub = glass_card(
            "تطبيق حكومي موحّد يجمع ثلاثة مسارات حساسة",
            accent=CORAL,
            icon_name="phone-fill",
            width=10.4,
            min_height=1.05,
            title_size=38,
            opacity=0.80,
            accent_bar="right",
        )
        stream_cards = [
            glass_card(
                "جغرافية",
                body="خرائط ومواقع",
                accent=TEAL,
                icon_name="geo-alt-fill",
                width=3.25,
                min_height=1.95,
                title_size=40,
                body_size=38,
                opacity=0.80,
                accent_bar="right",
            ),
            glass_card(
                "سيبرانية",
                body="بنى وأمن رقمي",
                accent=SKY,
                icon_name="shield-lock-fill",
                width=3.25,
                min_height=1.95,
                title_size=40,
                body_size=38,
                opacity=0.80,
                accent_bar="right",
            ),
            glass_card(
                "مواطنين",
                body="هويات وسجلات",
                accent=GOLD,
                icon_name="people-fill",
                width=3.25,
                min_height=1.95,
                title_size=40,
                body_size=38,
                opacity=0.80,
                accent_bar="right",
            ),
        ]
        streams = rtl_row(*stream_cards, buff=0.32)
        body = Group(hub, streams).arrange(DOWN, buff=0.38, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.32)
        cine(
            self,
            p,
            hdr,
            [(hub, "rise")] + [(c, "pop") for c in stream_cards],
            **_hdr_kw(g, hdr),
        )


class S88FearNotTransfer(ThreeDScene):
    """Sectoral controls vs absent general personal-data protection law."""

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
        hdr = g.header_zone("مو النقل… الحماية", accent=GOLD, title_size=54)
        cols = comparison_columns(
            "ضوابط قطاعية",
            "بلا قانون عام",
            right_items=[
                "قواعد بيانات الزبائن",
                "بنظام التجارة الإلكترونية",
            ],
            left_items=[
                "لا قانون لحماية البيانات",
                "لا جهة رقابة مختصة",
            ],
            right_accent=TEAL,
            left_accent=CORAL,
            right_icon="shield-lock-fill",
            left_icon="shield-fill-exclamation",
            col_width=5.35,
            min_height=3.0,
            buff=0.48,
            opacity=0.78,
        )
        g.place_in_body(cols, header_mob=hdr, gap=0.34)
        cine(
            self,
            p,
            hdr,
            [(cols.right_col, "rise"), (cols.left_col, "rise")],
            **_hdr_kw(g, hdr),
        )


class S89WhoSeesData(ThreeDScene):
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
            title_size=42,
            max_width=6.2,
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


class S90OneRoofOneApp(ThreeDScene):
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
            width=2.35,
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
                "هوية رقمية موحّدة للخدمات",
                "بيانات جغرافية وسيبرانية",
                "تجميع يسبق قانون الحماية",
            ],
            accent=TEAL,
            icon_name="person-badge-fill",
            width=7.4,
            min_height=3.2,
            title_size=42,
            body_size=38,
            opacity=0.80,
            accent_bar="both",
        )
        g.place_in_body(rtl_row(pass_card, phone, buff=0.65), header_mob=hdr, gap=0.32)

        screen_glow = glow((45, 212, 191), 4.0, 36)
        screen_glow.align_to(phone, UP).align_to(phone, LEFT).shift(
            DOWN * ((phone.height - screen_glow.height) / 2) + RIGHT * ((phone.width - screen_glow.width) / 2)
        )
        cine(
            self,
            p,
            hdr,
            [(screen_glow, "fade"), (phone, "grow"), (pass_card, "rise")],
            **_hdr_kw(g, hdr),
        )


class S91DraftOnly(ThreeDScene):
    """Realistic 3D hardware smartphone paired with RTL legal-gap list."""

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
        gaps = icon_label_list(
            [
                ("phone-fill", "تطبيق موحد معلن للخدمات", None, TEAL),
                ("file-earmark-x-fill", "بلا قانون حماية بيانات نافذ", None, CORAL),
                ("shield-fill-exclamation", "بلا جهة رقابة مختصة", None, GOLD),
            ],
            title_size=42,
            max_width=7.2,
            icon_height=0.54,
            item_buff=0.44,
        )
        g.place_in_body(rtl_row(gaps, phone, buff=0.65), header_mob=hdr, gap=0.30)

        phone_glow = glow((45, 212, 191), 4.2, 46)
        phone_glow.align_to(phone, UP).align_to(phone, LEFT).shift(
            DOWN * ((phone.height - phone_glow.height) / 2) + RIGHT * ((phone.width - phone_glow.width) / 2)
        )
        badge_ink = ensure_contrast(C.INK, CORAL)
        badge = Group(
            Circle(radius=0.40, fill_color=CORAL, fill_opacity=1, stroke_color=badge_ink, stroke_width=5),
            icon("shield-fill-exclamation", badge_ink, 0.46, bg=CORAL),
        )
        badge.align_to(phone, DOWN).align_to(phone, RIGHT).shift(LEFT * 0.16 + UP * 0.16)
        clamp_safe(badge)

        cine(
            self,
            p,
            hdr,
            [(phone_glow, "fade"), (phone, "grow"), (badge, "pop")]
            + [(r, "rise") for r in gaps.rows],
            **_hdr_kw(g, hdr),
        )


class S92NoDate(ThreeDScene):
    """Calendar page hero paired with RTL unannounced-deadline KPI badge."""

    def construct(self):
        p = CH11_PLATES.plate(
            "calendar.jpg",
            darken=0.44,
            tint=0.46,
            blur=12,
            focus=(0.50, 0.45),
            scrims=(("top", 0.90, 0.44), ("bottom", 0.92, 0.50), ("right", 0.78, 0.56)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("شوكت تبدي الحماية؟", accent=CORAL, title_size=54)
        cw, ch = 3.75, 3.75
        page = paper_sheet(
            width=cw,
            height=ch,
            lines=0,
            color=C.CREAM,
            stroke_color=ensure_contrast(C.GOLD_DEEP, C.CREAM, large=True),
        )
        band = Rectangle(width=cw - 0.08, height=0.82, fill_color=GOLD, fill_opacity=1, stroke_width=0)
        band.align_to(page, UP).shift(DOWN * 0.04)
        band_text = fit_width(
            big("حماية البيانات", size=40, color=ensure_contrast(C.SURFACE_DEEP, GOLD)),
            cw - 0.70,
        )
        band_text.align_to(band, UP).align_to(band, LEFT).shift(
            DOWN * ((band.height - band_text.height) / 2) + RIGHT * ((band.width - band_text.width) / 2)
        )
        ring_stroke = ensure_contrast(GOLD, C.INK, large=True)
        rings = VGroup(*[
            Circle(radius=0.13, fill_color=C.INK, fill_opacity=1, stroke_color=ring_stroke, stroke_width=5)
            for _ in range(3)
        ]).arrange(RIGHT, buff=0.98)
        rings.next_to(page, UP, buff=-0.13)

        day_col = ensure_contrast(C.GOLD_DEEP, C.CREAM)
        month_cells = []
        for row_idx in range(3):
            row_months = range(row_idx * 4 + 1, row_idx * 4 + 5)
            month_cells.extend(num(str(m), size=38, color=day_col, bg=C.CREAM) for m in reversed(row_months))
        cal_grid = VGroup(*month_cells).arrange_in_grid(rows=3, cols=4, buff=(0.36, 0.28))
        fit_width(cal_grid, cw - 0.60)
        cal_grid.next_to(band, DOWN, buff=0.30)
        calendar = Group(page, band, band_text, cal_grid, rings)

        status_badge = kpi_badge(
            "غير مُعلن",
            "موعد إقرار قانون حماية البيانات",
            accent=CORAL,
            icon_name="calendar-x-fill",
            value_size=64,
            label_size=38,
            width=5.4,
            opacity=0.80,
        )
        note_card = glass_card(
            "لا جدول زمني ملزم للإقرار",
            accent=GOLD,
            icon_name="file-earmark-x-fill",
            width=5.4,
            min_height=1.10,
            title_size=38,
            opacity=0.76,
        )
        right_col = Group(status_badge, note_card).arrange(DOWN, buff=0.28, aligned_edge=RIGHT)

        g.place_in_body(rtl_row(right_col, calendar, buff=0.95), header_mob=hdr, gap=0.30)

        cal_glow = glow((251, 113, 133), 5.0, 56)
        cal_glow.align_to(page, UP).align_to(page, LEFT).shift(
            DOWN * ((page.height - cal_glow.height) / 2) + RIGHT * ((page.width - cal_glow.width) / 2)
        )
        q_ink = ensure_contrast(C.INK, CORAL)
        q = Group(
            Circle(radius=0.38, fill_color=CORAL, fill_opacity=1, stroke_color=q_ink, stroke_width=5),
            qmark(size=48, color=q_ink, bg=CORAL),
        )
        badge_clear(q, page, clearance=0.10, y=page.get_top()[1] - 0.08)
        clamp_safe(q)

        cine(
            self,
            p,
            hdr,
            [(cal_glow, "fade"), (calendar, "grow"), (status_badge, "pop"), (note_card, "rise"), (q, "pop")],
            **_hdr_kw(g, hdr),
        )


class S92bDataGovernance(ThreeDScene):
    """Supreme Committee data governance framework (17 Dec 2026) with uniform portrait card."""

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
        chair = portrait_card_rtl(
            "علي الزيدي.png",
            "علي الزيدي",
            "رئيس اللجنة العليا",
            width=2.55,
            height=2.95,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.22),
        )
        points = icon_label_list(
            [
                ("calendar-check-fill", "17 كانون الأول 2026", None, GOLD),
                ("file-earmark-check-fill", "الإطار الوطني لحوكمة البيانات", None, TEAL),
                ("shield-fill-exclamation", "مو قانون عام نافذ", None, CORAL),
                ("question-circle-fill", "هل قراراتها ملزمة للوزارات؟", None, SKY),
            ],
            title_size=38,
            max_width=7.1,
            icon_height=0.46,
            item_buff=0.28,
        )
        g.split(points, chair, buff=0.65, header_mob=hdr, gap=0.28)
        cine(
            self,
            p,
            hdr,
            [(chair.portrait, "grow"), (chair.caption, "rise")] + [(r, "rise") for r in points.rows],
            **_hdr_kw(g, hdr),
        )
