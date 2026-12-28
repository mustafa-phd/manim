"""Chapter 11 (S87–S92b, sensitive data & Iraq Pass) — studio RTL rebuild."""
from __future__ import annotations

from manim import DOWN, RIGHT, Circle, Group, RoundedRectangle, ThreeDScene

from chapters._helpers import (
    CH11_PLATES,
    ar_paragraph,
    cine_linear_hud as _cine_linear_hud,
    comparison_columns,
    glass_card,
    icon_label_list,
    kpi_badge,
    rtl_grid,
    rtl_row,
)
from components.shot_helpers import mobile_portrait_card
from components.cards import equalize_card_heights
from components.sync import ShotScene
from components.tokens import C, ensure_contrast
from pipeline.common import (
    CORAL,
    GOLD,
    SKY,
    TEAL,
    clamp_safe,
    icon,
    num,
    qmark,
)

CREAM = C.CREAM
glow = CH11_PLATES.glow_mob


def cine(scene, *args, **kwargs):
    """Linear HUD wrapper that registers the persistent logo for ShotScene lint."""
    res = _cine_linear_hud(scene, *args, **kwargs)
    if not getattr(scene, "animate_mode", False) and getattr(scene, "mobjects", None):
        logo = scene.mobjects[-1]
        if getattr(logo, "z_index", 0) == 60:
            logo.set_z_index(1000)
            scene._logo_mob = logo
    return res


def _hdr_kw(grid, hdr):
    """Keep `cine()` headline aligned flush to the RTLGrid header position."""
    return {
        "head_x": float(hdr.get_center()[0]),
        "head_max_width": float(grid.safe_x - grid.LOGO_CLEAR_LEFT_X),
    }


# ================================================================ chapter 11
class S87SensitiveTransfer(ShotScene, ThreeDScene):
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
        hdr = g.header_zone("بيانات حساسة تحت تطبيق واحد", accent=CORAL, title_size=48)
        hub = glass_card(
            "تطبيق موحّد لثلاثة مسارات حساسة",
            accent=CORAL,
            icon_name="phone-fill",
            width=10.4,
            min_height=0.76,
            max_height=1.05,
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
                width=3.30,
                min_height=1.40,
                max_height=2.05,
                title_size=38,
                body_size=38,
                opacity=0.80,
                accent_bar="right",
                content_align="top",
            ),
            glass_card(
                "سيبرانية",
                body="بنى وأمن رقمي",
                accent=SKY,
                icon_name="shield-lock-fill",
                width=3.30,
                min_height=1.40,
                max_height=2.05,
                title_size=38,
                body_size=38,
                opacity=0.80,
                accent_bar="right",
                content_align="top",
            ),
            glass_card(
                "مواطنين",
                body="هويات وسجلات",
                accent=GOLD,
                icon_name="people-fill",
                width=3.30,
                min_height=1.40,
                max_height=2.05,
                title_size=38,
                body_size=38,
                opacity=0.80,
                accent_bar="right",
                content_align="top",
            ),
        ]
        equalize_card_heights(stream_cards)
        streams = rtl_row(*stream_cards, buff=0.24)
        body = Group(hub, streams).arrange(DOWN, buff=0.14, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.14)
        cine(
            self,
            p,
            hdr,
            [(hub, "rise")] + [(c, "pop") for c in stream_cards],
            **_hdr_kw(g, hdr),
        )


class S88FearNotTransfer(ShotScene, ThreeDScene):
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


class S89WhoSeesData(ShotScene, ThreeDScene):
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


class S90OneRoofOneApp(ShotScene, ThreeDScene):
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
        screen_glow = glow((45, 212, 191), 2.8, 36)
        phone_unit = Group(screen_glow, phone)
        pass_card = glass_card(
            "بطاقة عراق باس",
            bullets=[
                "هوية رقمية موحّدة",
                "بيانات جغرافية وسيبرانية",
                "تجميع يسبق القانون",
            ],
            accent=TEAL,
            icon_name="person-badge-fill",
            width=7.5,
            min_height=2.9,
            max_height=3.6,
            title_size=40,
            body_size=38,
            opacity=0.80,
            accent_bar="both",
        )
        g.place_in_body(rtl_row(pass_card, phone_unit, buff=0.38), header_mob=hdr, gap=0.30)
        cine(
            self,
            p,
            hdr,
            [(screen_glow, "fade"), (phone, "grow"), (pass_card, "rise")],
            **_hdr_kw(g, hdr),
        )


class S91DraftOnly(ShotScene, ThreeDScene):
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
        phone_glow = glow((45, 212, 191), 3.1, 44)
        badge_ink = ensure_contrast(C.INK, CORAL)
        badge = Group(
            Circle(radius=0.38, fill_color=CORAL, fill_opacity=1, stroke_color=badge_ink, stroke_width=5),
            icon("shield-fill-exclamation", badge_ink, 0.44, bg=CORAL),
        )
        badge.align_to(phone, DOWN).align_to(phone, RIGHT)
        phone_unit = Group(phone_glow, phone, badge)

        gaps = icon_label_list(
            [
                ("phone-fill", "تطبيق موحد معلن للخدمات", None, TEAL),
                ("file-earmark-x-fill", "بلا قانون حماية بيانات نافذ", None, CORAL),
                ("shield-fill-exclamation", "بلا جهة رقابة مختصة", None, GOLD),
            ],
            title_size=42,
            max_width=7.1,
            icon_height=0.54,
            item_buff=0.44,
        )
        g.place_in_body(rtl_row(gaps, phone_unit, buff=0.38), header_mob=hdr, gap=0.30)
        clamp_safe(badge)

        cine(
            self,
            p,
            hdr,
            [(phone_glow, "fade"), (phone, "grow"), (badge, "pop")]
            + [(r, "rise") for r in gaps.rows],
            **_hdr_kw(g, hdr),
        )


class S92NoDate(ShotScene, ThreeDScene):
    """Dark-indigo institutional 12-month schedule panel paired with unannounced-deadline cards."""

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

        # Cohesive dark-indigo institutional schedule card (100% pure relational layout)
        cw = 4.45
        top_bar = RoundedRectangle(
            corner_radius=0.04,
            width=cw - 0.56,
            height=0.06,
            fill_color=CORAL,
            fill_opacity=0.96,
            stroke_width=0,
        )
        cal_title = ar_paragraph(
            "حماية البيانات",
            max_width=cw - 1.35,
            size=38,
            color=C.CREAM,
            alignment="RIGHT",
            max_lines=1,
        )
        q_ring = Circle(
            radius=0.28,
            fill_color=C.BG,
            fill_opacity=0.95,
            stroke_color=CORAL,
            stroke_width=3.5,
        )
        q_sym = qmark(size=36, color=CORAL, bg=C.BG)
        q_badge = Group(q_ring, q_sym)
        cal_header = Group(q_badge, cal_title).arrange(RIGHT, buff=0.30)

        month_tiles = []
        for row_idx in range(3):
            row_months = range(row_idx * 4 + 1, row_idx * 4 + 5)
            for m in reversed(row_months):
                tile_bg = RoundedRectangle(
                    corner_radius=0.10,
                    width=0.84,
                    height=0.58,
                    fill_color=C.BG,
                    fill_opacity=0.85,
                    stroke_color=C.BORDER,
                    stroke_width=1.4,
                )
                m_txt = num(str(m), size=38, color=C.TEXT_SOFT, bg=C.BG)
                month_tiles.append(Group(tile_bg, m_txt))
        cal_grid = Group(*month_tiles).arrange_in_grid(rows=3, cols=4, buff=(0.14, 0.12))

        cal_content = Group(top_bar, cal_header, cal_grid).arrange(DOWN, buff=0.22)
        panel = RoundedRectangle(
            corner_radius=0.22,
            width=max(cw, float(cal_content.width) + 0.44),
            height=float(cal_content.height) + 0.36,
            fill_color=C.SURFACE_CARD,
            fill_opacity=0.90,
            stroke_color=CORAL,
            stroke_width=2.4,
        )
        cal_glow = glow((251, 113, 133), 4.6, 40)
        calendar = Group(panel, cal_content)
        calendar_unit = Group(cal_glow, calendar)

        status_badge = kpi_badge(
            "غير مُعلن",
            "موعد إقرار قانون حماية البيانات",
            accent=CORAL,
            icon_name="calendar-x-fill",
            value_size=58,
            label_size=38,
            width=5.65,
            opacity=0.84,
        )
        note_card = glass_card(
            "لا جدول زمني ملزم للإقرار",
            accent=GOLD,
            icon_name="file-earmark-x-fill",
            width=5.65,
            min_height=1.00,
            title_size=38,
            opacity=0.80,
        )
        right_col = Group(status_badge, note_card).arrange(DOWN, buff=0.20, aligned_edge=RIGHT)

        g.place_in_body(rtl_row(right_col, calendar_unit, buff=0.38), header_mob=hdr, gap=0.26)

        cine(
            self,
            p,
            hdr,
            [(cal_glow, "fade"), (calendar, "grow"), (status_badge, "pop"), (note_card, "rise")],
            **_hdr_kw(g, hdr),
        )


class S92bDataGovernance(ShotScene, ThreeDScene):
    """Supreme Committee data governance framework (17 Dec 2026) with mobile-safe portrait card."""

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
        chair = mobile_portrait_card(
            "علي الزيدي.png",
            "علي الزيدي",
            "رئيس اللجنة العليا",
            width=2.35,
            height=2.55,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.22),
            caption_width=3.6,
        )
        points = icon_label_list(
            [
                ("calendar-check-fill", "17 كانون الأول 2026", None, GOLD),
                ("file-earmark-check-fill", "الإطار الوطني لحوكمة البيانات", None, TEAL),
                ("shield-fill-exclamation", "مو قانون عام نافذ", None, CORAL),
                ("question-circle-fill", "هل قراراتها ملزمة للوزارات؟", None, SKY),
            ],
            title_size=38,
            max_width=6.9,
            icon_height=0.44,
            item_buff=0.22,
        )
        g.split(points, chair, buff=0.55, header_mob=hdr, gap=0.26)
        cine(
            self,
            p,
            hdr,
            [(chair.portrait, "grow"), (chair.caption, "rise")] + [(r, "rise") for r in points.rows],
            **_hdr_kw(g, hdr),
        )
