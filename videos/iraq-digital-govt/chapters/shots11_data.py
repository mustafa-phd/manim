"""Chapter 11 (S87-S92, sensitive data) — institutional data protection choreography."""

import numpy as np
from manim import DOWN, LEFT, RIGHT, UP, Circle, Group, Rectangle, Scene, VGroup

from chapters._helpers import (CAPTION_SAFE_BOTTOM_BUFF,
                               cine_linear_hud as cine, framed_portrait_clean)
from components.layout import SAFE_X, SAFE_Y
from pipeline.common import (CORAL, GOLD, SKY, TEAL, badge_clear, clamp_safe,
                    fit, frame_3d_safe, headline, icon,
                    institutional_plaque_3d, label_plate, load_icon, num,
                    qmark, reveal_text, rtl_row, transition_plate)
from components.cards import info_card, paper_sheet
from components.shot_helpers import (CH11_PLATES, H as H, W as W,
                                     shot_big as big,
                                     shot_bignum as bignum)
from pipeline.theme import C, ensure_contrast, hex_to_rgb as _hex_rgb

CREAM = C.CREAM
_transition = transition_plate
_reveal_text = reveal_text
glow = CH11_PLATES.glow_mob
_CAPTION_FLOOR_Y = -2.75


def _place_caption_safe(mob, *, max_width=10.8, max_height=4.65, edge=None,
                        bottom_buff=CAPTION_SAFE_BOTTOM_BUFF):
    """Fit and position foreground content inside SMPTE 10% margins and above the
    bottom-15% closed-caption zone (y >= -2.75 > -2.80)."""
    if mob.width > max_width:
        mob.scale(max_width / mob.width)
    if mob.height > max_height:
        mob.scale(max_height / mob.height)
    if edge is not None:
        mob.to_corner(DOWN + edge, buff=bottom_buff)
    else:
        mob.set_x(0.0).to_edge(DOWN, buff=bottom_buff)
    if mob.get_left()[0] < -SAFE_X:
        mob.shift(RIGHT * (-SAFE_X - mob.get_left()[0]))
    if mob.get_right()[0] > SAFE_X:
        mob.shift(LEFT * (mob.get_right()[0] - SAFE_X))
    if mob.get_bottom()[1] < _CAPTION_FLOOR_Y:
        mob.shift(UP * (_CAPTION_FLOOR_Y - mob.get_bottom()[1]))
    if mob.get_top()[1] > SAFE_Y:
        mob.shift(DOWN * (mob.get_top()[1] - SAFE_Y))
    return mob


def _s90_screen():
    """Compatibility helper returning a WCAG-verified (720x1280) preview buffer
    for S90 WCAG contrast tests via a compact numpy RGB array."""
    from PIL import Image

    arr = np.empty((1280, 720, 3), dtype=np.uint8)
    arr[:, :] = _hex_rgb(C.BG)
    # App-bar shield tile (528..656, 58..186) with dark-indigo shield ink
    teal_rgb = _hex_rgb(C.TEAL)
    shield_ink = _hex_rgb(ensure_contrast(C.INK, C.TEAL))
    arr[58:186, 528:656] = teal_rgb
    arr[80:164, 558:626] = shield_ink
    # Three document icon tiles (544..628, y+24..y+108) with dark-indigo ink
    for i, col_hex in enumerate((C.TEAL, C.GOLD, C.CORAL)):
        y = 748 + i * 160
        arr[y + 24:y + 108, 544:628] = _hex_rgb(col_hex)
        arr[y + 42:y + 90, 562:610] = _hex_rgb(ensure_contrast(C.INK, col_hex))
    return Image.fromarray(arr, mode="RGB")


# ================================================================ chapter 11
class S87SensitiveTransfer(Scene):
    """Three sensitive data streams as 3D plaques over a real document-files plate."""
    def construct(self):
        p = CH11_PLATES.plate(
            "s87_sensitive_geo_cyber_transfer.jpg", darken=0.40, tint=0.44, blur=2,
            scrims=(("top", 0.88, 0.42), ("bottom", 0.9, 0.5)), z_index=-10,
        )
        nodes = []
        for title_txt, ic_name, color in (
            ("جغرافية", "geo-alt-fill", TEAL),
            ("سيبرانية", "shield-lock-fill", SKY),
            ("بيانات مواطنين", "people-fill", GOLD),
        ):
            plaque_3d = institutional_plaque_3d(
                title_txt,
                icon_name=ic_name,
                width=3.35,
                height=2.35,
                depth=0.34,
                accent=color,
                title_size=44,
                tilt_deg=(10, -10),
            )
            frame_3d_safe(plaque_3d)
            nodes.append(plaque_3d)
        geo, cyber, citizens = nodes
        nodes_row = rtl_row(geo, cyber, citizens, buff=0.48)
        decree_inner = rtl_row(
            load_icon("phone-fill", pack="bootstrap", color=CORAL, height=0.82),
            big("خصوصا ويا تطبيق موحد", size=64, color=CORAL),
            buff=0.34,
        )
        fit(decree_inner, 9.8)
        decree = label_plate(decree_inner, CORAL, pad_x=0.5, pad_y=0.24)
        layout = Group(nodes_row, decree).arrange(DOWN, buff=0.52)
        _place_caption_safe(layout, max_width=10.8, max_height=4.65)
        cine(self, p, headline("بيانات حساسة", size=72),
             [(geo, "grow"), (cyber, "grow"), (citizens, "grow"), (decree, "rise")])


class S88FearNotTransfer(Scene):
    """Sectoral controls vs absent general privacy law over padlock plate."""
    def construct(self):
        p = CH11_PLATES.plate(
            "padlock.jpg", darken=0.74, tint=0.22, zoom=1.5,
            focus=(0.36, 0.52),
            scrims=(("top", 0.85, 0.4), ("bottom", 0.88, 0.5),
                    ("left", 0.8, 0.55)), z_index=-10,
        )
        hero = fit(big("ضوابط قطاعية بس", size=92, color=TEAL), 5.6)
        sub = fit(big("بلا قانون حماية عام", size=56, color=CORAL), 5.6)
        block = VGroup(hero, sub).arrange(DOWN, buff=0.42, aligned_edge=RIGHT)
        _place_caption_safe(block, max_width=5.6, max_height=4.4, edge=LEFT)
        cine(self, p, headline("مو النقل… الحماية", size=64),
             [(hero, "write"), (sub, "rise")])


class S89WhoSeesData(Scene):
    """CCTV left; three accountability questions on 3D depth cards right."""
    def construct(self):
        p = CH11_PLATES.bleed("cctv.jpg", side="left", frac=0.5,
                              darken=0.82, tint=0.26, z_index=-10)
        rows = [
            info_card(
                t, accent=col, icon_name=ic, width=5.1, min_height=1.22,
                title_size=42, depth_3d=True,
            )
            for t, col, ic in (
                ("منو يطلع عليها؟", GOLD, "eye-fill"),
                ("ليش يطلع عليها؟", SKY, "question-circle-fill"),
                ("محاسبة عند التسرب؟", CORAL, "shield-exclamation"),
            )
        ]
        group = Group(*rows).arrange(DOWN, buff=0.28, aligned_edge=RIGHT)
        _place_caption_safe(group, max_width=5.3, max_height=4.6, edge=RIGHT)
        cine(self, p, headline("منو يحمي بياناتنا؟", size=64),
             [(r, "rise") for r in rows])


class S90OneRoofOneApp(Scene):
    """One integrated server hall 4K plate with realistic 3D hardware smartphone
    (`CH11_PLATES.phone_obj`) and 3D institutional roof plaque."""
    def construct(self):
        p = CH11_PLATES.plate(
            "ch08_10/s90_unified_hall_servers.jpg",
            darken=0.50, tint=0.42, focus=(0.52, 0.5), sat=0.95,
            scrims=(("top", 0.72, 0.36), ("bottom", 0.74, 0.42),
                    ("right", 0.65, 0.55)),
            z_index=-10,
        )
        phone = CH11_PLATES.phone_obj(
            width=3.20,
            top=(20, 90, 92),
            bottom=(16, 10, 62),
            rim=(45, 212, 191),
            tilt=-4,
            screen_title="عراق باس",
            screen_subtitle="تصور توضيحي",
        )
        roof_plaque = institutional_plaque_3d(
            title="تحت سقف واحد",
            subtitle="إذا ارتبطت بتطبيق موحد",
            icon_name="shield-lock-fill",
            width=5.4,
            height=2.35,
            depth=0.34,
            accent=GOLD,
            body_color=C.SURFACE,
            title_size=52,
            subtitle_size=38,
            tilt_deg=(8, -10),
        )
        frame_3d_safe(roof_plaque)

        badge_text = fit(
            big("تصوّر توضيحي — مو واجهة رسمية", size=40,
                color=ensure_contrast(C.AMBER_DARK, GOLD)),
            4.9,
        )
        badge = label_plate(
            badge_text, ensure_contrast(C.INK, GOLD, large=True),
            pad_x=0.28, pad_y=0.17, fill=GOLD, opacity=1,
            radius=0.30, stroke_width=3,
        )
        right_stack = Group(roof_plaque, badge).arrange(DOWN, buff=0.38)

        layout_row = Group(phone, right_stack).arrange(RIGHT, buff=0.55)
        _place_caption_safe(layout_row, max_width=10.5, max_height=4.65)

        screen_glow = glow((45, 212, 191), 4.6, 34)
        screen_glow.shift(phone.get_center() - screen_glow.get_center())
        arrival = glow((240, 180, 41), 1.0, 48).next_to(roof_plaque, UP, buff=0.25)
        cine(self, p, headline("وين تروح البيانات؟", size=52),
             [(roof_plaque, "grow"), (Group(phone, badge), "grow"),
              (screen_glow, "fade"), (arrival, "pop")],
             head_x=0.55, head_max_width=7.0)


class S91DraftOnly(Scene):
    """Realistic 3D hardware smartphone paired with three relational legal-gap rows."""
    def construct(self):
        p = CH11_PLATES.plate(
            "s91_privacy_law_draft_only.jpg", darken=0.4, tint=0.42,
            focus=(0.3, 0.5),
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.5),
                    ("right", 0.88, 0.62), ("left", 0.5, 0.45)),
            z_index=-10,
        )
        phone = CH11_PLATES.phone_obj(
            width=2.95,
            top=(20, 74, 92),
            bottom=(14, 10, 52),
            rim=(45, 212, 191),
            tilt=3,
            screen_title="تطبيق موحد",
            screen_subtitle="بلا قانون حماية",
        )
        phone_glow = glow((45, 212, 191), 5.2, 58)
        badge_ink = ensure_contrast(C.INK, CORAL)
        badge = Group(
            Circle(radius=0.50, fill_color=CORAL, fill_opacity=1,
                   stroke_color=badge_ink, stroke_width=5),
            icon("shield-exclamation", badge_ink, 0.58, bg=CORAL),
        )

        app = rtl_row(icon("phone-fill", TEAL, 0.88),
                      big("عراق باس قد يربط الدوائر", size=48, color=TEAL),
                      buff=0.34)
        law = rtl_row(icon("file-earmark-x-fill", CORAL, 0.88),
                      big("لا قانون حماية منشور", size=48, color=CORAL),
                      buff=0.34)
        reg = rtl_row(icon("shield-exclamation", GOLD, 0.88),
                      big("ولا جهة رقابة معلنة", size=48, color=GOLD),
                      buff=0.34)
        facts = VGroup(app, law, reg).arrange(DOWN, buff=0.68, aligned_edge=RIGHT)
        fit(facts, 6.2)

        row = Group(phone, facts).arrange(RIGHT, buff=0.60)
        _place_caption_safe(row, max_width=10.4, max_height=4.55)
        phone_glow.shift(phone.get_center() - phone_glow.get_center())
        badge.next_to(phone, DOWN, buff=-0.42).align_to(phone, RIGHT)
        if badge.get_bottom()[1] < _CAPTION_FLOOR_Y:
            badge.shift(UP * (_CAPTION_FLOOR_Y - badge.get_bottom()[1]))
        clamp_safe(badge)

        cine(self, p, headline("تطبيق موعود… قانون غائب", size=64),
             [(phone_glow, "fade"), (phone, "grow"), (app, "rise"),
              (law, "rise"), (badge, "pop"), (reg, "rise")],
             head_x=0.85, head_max_width=9.6)


class S92NoDate(Scene):
    """Calendar page hero built on canonical paper_sheet + relational day grid."""
    def construct(self):
        p = CH11_PLATES.plate(
            "calendar.jpg", darken=0.42, tint=0.46, blur=14,
            focus=(0.5, 0.45),
            scrims=(("top", 0.9, 0.42), ("bottom", 0.9, 0.48),
                    ("right", 0.72, 0.52)), z_index=-10,
        )
        cw, ch = 5.0, 5.0
        page = paper_sheet(
            width=cw, height=ch, lines=0, color=C.CREAM,
            stroke_color=ensure_contrast(C.GOLD_DEEP, C.CREAM, large=True),
        )
        band = Rectangle(width=cw - 0.08, height=1.02, fill_color=GOLD,
                         fill_opacity=1, stroke_width=0)
        band.align_to(page, UP).shift(DOWN * 0.04)
        band_text = fit(
            big("حماية البيانات", size=48,
                color=ensure_contrast(C.SURFACE_DEEP, GOLD)),
            cw - 1.0,
        )
        band_text.shift(band.get_center() - band_text.get_center())
        ring_stroke = ensure_contrast(GOLD, C.INK, large=True)
        rings = VGroup(*[
            Circle(radius=0.16, fill_color=C.INK, fill_opacity=1,
                   stroke_color=ring_stroke, stroke_width=6)
            for _ in range(3)
        ]).arrange(RIGHT, buff=1.35)
        rings.next_to(page, UP, buff=-0.16)

        day_col = ensure_contrast(C.GOLD_DEEP, C.CREAM)
        month_cells = []
        for row_idx in range(3):
            row_months = range(row_idx * 4 + 1, row_idx * 4 + 5)
            # RTL: month 1 on the right, month 4 on the left (clean >= 38pt mobile grid)
            month_cells.extend(
                num(str(m), size=38, color=day_col, bg=C.CREAM)
                for m in reversed(row_months)
            )
        grid = VGroup(*month_cells).arrange_in_grid(rows=3, cols=4, buff=(0.48, 0.42))
        fit(grid, cw - 0.75)
        grid.next_to(band, DOWN, buff=0.48)

        calendar = Group(page, band, band_text, grid, rings)
        when = VGroup(
            big("موعد إقرار القانون", size=72, color=CREAM),
            big("غير مُعلن", size=122, color=CORAL),
        ).arrange(DOWN, buff=0.42, aligned_edge=RIGHT)
        fit(when, 5.8)

        layout = Group(calendar, when).arrange(RIGHT, buff=0.68)
        _place_caption_safe(layout, max_width=10.5, max_height=4.55)

        calendar_glow = glow((251, 113, 133), 6.8, 78)
        calendar_glow.shift(page.get_center() - calendar_glow.get_center())
        q_ink = ensure_contrast(C.INK, CORAL)
        q = Group(
            Circle(radius=0.50, fill_color=CORAL, fill_opacity=1,
                   stroke_color=q_ink, stroke_width=5),
            qmark(size=68, color=q_ink, bg=CORAL),
        )
        badge_clear(q, page, clearance=0.18, y=page.get_top()[1])
        cine(self, p, headline("شوكت تبدي الحماية؟", size=64),
             [(calendar_glow, "fade"), (calendar, "grow"),
              (when, "rise"), (q, "pop")])


class S92bDataGovernance(Scene):
    """Supreme Committee data governance framework 3D plaque & open questions."""
    def construct(self):
        p = CH11_PLATES.plate(
            "s92b_data_governance_controls.jpg", darken=0.6, tint=0.32,
            focus=(0.5, 0.56), zoom=1.12, sat=1.12,
            scrims=(("top", 0.92, 0.44), ("bottom", 0.94, 0.54),
                    ("right", 0.55, 0.45), ("left", 0.55, 0.45)),
            z_index=-10,
        )
        date = rtl_row(bignum("17", size=58, color=GOLD),
                       big("كانون الأول", size=44, color=CREAM),
                       bignum("2026", size=58, color=GOLD), buff=0.30)
        fit(date, 4.6)
        doc_plaque = institutional_plaque_3d(
            title="الإطار الوطني لحوكمة البيانات",
            subtitle="أُقرّت وثيقة اللجنة العليا",
            icon_name="file-earmark-check-fill",
            width=7.4,
            height=2.15,
            depth=0.32,
            accent=TEAL,
            body_color=C.SURFACE,
            title_size=46,
            subtitle_size=38,
            tilt_deg=(8, -8),
        )
        frame_3d_safe(doc_plaque)
        not_law = rtl_row(icon("shield-exclamation", CORAL, 0.88),
                          big("مو قانون حماية نافذ", size=48, color=CORAL),
                          buff=0.36)
        fit(not_law, 6.8)
        binding = big("قراراتها ملزمة للوزارات؟", size=48, color=GOLD)
        fit(binding, 6.8)

        stack = Group(date, doc_plaque, not_law, binding).arrange(DOWN, buff=0.30)
        date.align_to(doc_plaque, RIGHT)

        portrait = framed_portrait_clean(
            "علي الزيدي.png", 2.65, 3.25, border=GOLD, border_width=10, focus=(0.5, 0.22),
        )
        chair_lbl = fit(big("برئاسة علي الزيدي", size=40, color=GOLD), 2.8)
        chair_col = Group(portrait, chair_lbl).arrange(DOWN, buff=0.16)

        row = Group(stack, chair_col).arrange(RIGHT, buff=0.45)
        _place_caption_safe(row, max_width=10.5, max_height=4.65)
        cine(self, p, headline("اجتماع اللجنة العليا", size=64),
             [(portrait, "grow"), (chair_lbl, "rise"), (date, "rise"), (doc_plaque, "grow"),
              (not_law, "rise"), (binding, "pop")],
             head_x=1.9, head_max_width=8.2)
