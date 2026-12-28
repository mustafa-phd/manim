"""Chapter 14 (S111–S124, three practical tests, verdict & YouTube end-bridge) — Wave 30F RTL rebuild.

Equalizes multi-card rows via `card_row`, removes cramped height caps, replaces raw
icon in S124EndBridge with styled `icon_badge`, and preserves YouTube End-Screen safe zones.
"""
from __future__ import annotations

from functools import partial

from episode_facts import (
    FEASIBILITY_STUDY_PAGES_AR,
    REPORTED_SAVINGS_AR,
    RESEARCH_AUTHORITY_STAFF_2015_AR,
    SCIENCE_MERGER_YEAR_AR,
    SCIENCE_NO_LAW_YEARS_AR,
)
from manim import DOWN, RIGHT, UP, Group, Wiggle

from chapters._helpers import (
    CH11_PLATES,
    ar,
    ar_numbered_list,
    cine_linear_hud as cine,
    cue_word_timestamps as _cue_word_timestamps,
    equalize_card_heights,
    fit_width,
    glass_card,
    icon_label_list,
    kpi_badge,
    lock_2d_hud as _lock_2d_hud,
    progress_bar_rtl,
    rtl_grid,
    rtl_row,
    timeline_nodes_rtl,
)
from components import ShotScene
from components.badges import icon_badge
from components.cards import card_row, framed_labeled_photo
from components.shot_helpers import (
    _hdr_kw,
    play_rehook_beat as _play_rehook_beat,
    shot_big as big,
)
from components.tokens import C, EASE, OPACITY
from pipeline.common import (
    CORAL,
    GOLD,
    HEADLINE_MAX_WIDTH,
    SKY,
    TEAL,
    VIOLET,
    clamp_safe,
    label_plate,
)

CREAM = C.CREAM
photo_card = CH11_PLATES.photo_card_framed

play_rehook_beat = partial(
    _play_rehook_beat,
    cue_key="s117.transparency",
    text="المعيار: النشر والشفافية",
    accent=GOLD,
    icon_name="file-earmark-check-fill",
    bottom_buff=1.55,
)


def _bridge_word_timestamps(scene, text: str, run_time: float):
    """Build per-word (start, end) windows from S124 cue alignment when available."""
    cue_times = getattr(scene, "cue_times", None) or {}
    if not any(k.startswith("s124.") for k in cue_times):
        return None
    return _cue_word_timestamps(scene, text, None, run_time)


# ================================================================ chapter 14
class S111ThreeTests(ShotScene):
    """Three practical tests framed as uniform photo cards in RTL order."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s111_three_practical_tests.jpg",
            darken=0.44,
            tint=0.44,
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.52)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("ثلاثة اختبارات عملية", accent=GOLD, title_size=54)
        panels = [
            framed_labeled_photo(
                "s111_test_transparent_account.jpg",
                "1 · الحساب",
                width=3.55,
                height=3.20,
                accent=GOLD,
                focal=(0.36, 0.42),
                pad_x=0.18,
                max_lines=1,
                photo_factory=photo_card,
            ),
            framed_labeled_photo(
                "s111_test_law_transparency.jpg",
                "2 · القانون",
                width=3.55,
                height=3.20,
                accent=TEAL,
                focal=(0.50, 0.45),
                pad_x=0.18,
                max_lines=1,
                photo_factory=photo_card,
            ),
            framed_labeled_photo(
                "pexels_6282081.jpg",
                "3 · الموبايل",
                width=3.55,
                height=3.20,
                accent=VIOLET,
                focal=(0.58, 0.55),
                pad_x=0.18,
                max_lines=1,
                photo_factory=photo_card,
            ),
        ]
        row = Group(*reversed(panels)).arrange(RIGHT, buff=0.14)
        g.place_in_body(row, header_mob=hdr, gap=0.34)
        cine(self, p, hdr, [(pn, "rise") for pn in panels], **_hdr_kw(g, hdr))


class S112FeasibilityStudy(ShotScene):
    """Two subject-matched document cards with strict single-line titles above demands strip."""

    def construct(self):
        p = CH11_PLATES.plate(
            "archive.jpg",
            darken=0.50,
            tint=0.40,
            blur=4,
            focus=(0.5, 0.45),
            scrims=(("top", 0.92, 0.44), ("bottom", 0.94, 0.52)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("الدراسة والجدوى: وثيقتان؟", accent=GOLD, title_size=52)
        doc_r = framed_labeled_photo(
            "s112_feasibility_133_pages.jpg",
            f"دراسة {FEASIBILITY_STUDY_PAGES_AR}",
            width=5.20,
            height=2.05,
            accent=TEAL,
            focal=(0.50, 0.50),
            darken=0.85,
            pad_x=0.18,
            pad_y=0.14,
            caption_size=40,
            max_lines=1,
            photo_factory=photo_card,
        )
        doc_l = framed_labeled_photo(
            "s112_draft_law_signing.jpg",
            "جدوى حزيران 2026",
            width=5.20,
            height=2.05,
            accent=CORAL,
            focal=(0.55, 0.45),
            darken=0.85,
            pad_x=0.18,
            pad_y=0.14,
            caption_size=40,
            max_lines=1,
            photo_factory=photo_card,
        )
        docs_row = Group(doc_l, doc_r).arrange(RIGHT, buff=0.36)
        demands = glass_card(
            "المطلوب نشره",
            body="المسودة · الكلفة · دراسة الجدوى",
            accent=GOLD,
            icon_name="file-earmark-text-fill",
            width=10.76,
            min_height=1.90,
            title_size=42,
            body_size=38,
            opacity=OPACITY.glass,
        )
        body = Group(docs_row, demands).arrange(DOWN, buff=0.18, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.18)
        cine(
            self,
            p,
            hdr,
            [(doc_r, "rise"), (doc_l, "rise"), (demands, "pop")],
            **_hdr_kw(g, hdr),
        )


class S113DraftDeadline(ShotScene):
    """Reported three-month promise — dual-color KPI badge on RIGHT, questions on LEFT, and 3D progress bar below."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s113_draft_three_month_deadline.jpg",
            darken=0.56,
            tint=0.38,
            focus=(0.62, 0.45),
            blur=8,
            scrims=(("top", 0.90, 0.44), ("bottom", 0.92, 0.50)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("مهلة الثلاثة أشهر", accent=GOLD, title_size=54)
        badge = kpi_badge(
            "3",
            "غير ملزمة",
            unit="أشهر",
            unit_color=C.CREAM,
            accent=GOLD,
            icon_name="hourglass-split",
            value_size=50,
            label_size=38,
            width=4.70,
            opacity=OPACITY.kpi,
        )
        questions = glass_card(
            "أسئلة بلا جواب",
            body="أين نص المسودة وموعدها؟",
            accent=CORAL,
            icon_name="question-circle-fill",
            width=5.80,
            min_height=1.55,
            title_size=40,
            body_size=38,
            opacity=OPACITY.glass,
            content_align="top",
        )
        top_row = card_row([badge, questions], buff=0.24, aligned_edge=UP, rtl=True)
        published_bar = progress_bar_rtl(
            "المنشور من المسودة",
            0.0,
            value_text="0%",
            is_percent=True,
            color=CORAL,
            width=10.74,
            height=0.20,
            label_size=38,
        )
        body = Group(top_row, published_bar).arrange(DOWN, buff=0.16, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.14)
        cine(self, p, hdr, [(badge, "pop"), (questions, "rise"), (published_bar, "rise")], **_hdr_kw(g, hdr))


class S114HundredDayPlan(ShotScene):
    """Conditional 100-day plan presented as a clean RTL vertical timeline."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s114_hundred_day_plan.jpg",
            darken=0.46,
            tint=0.42,
            scrims=(("top", 0.92, 0.48), ("bottom", 0.94, 0.58)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("خطة المئة يوم وحدها", accent=SKY, title_size=54)
        tl = timeline_nodes_rtl(
            [
                ("18 تشرين الثاني 2026", "إعلان خطة المئة يوم بالبرلمان", GOLD),
                ("100 يوم", "تُقاس فقط من تاريخ بدئها المعلن", CORAL),
                ("الشرط", "إعلان البداية والنهاية والمخرجات", SKY),
            ],
            orientation="vertical",
            max_item_width=9.6,
            label_size=38,
            tag_size=40,
            buff=0.26,
        )
        g.place_in_body(tl, header_mob=hdr, gap=0.24, align="RIGHT")
        tl.align_to(hdr, RIGHT)
        cine(self, p, hdr, [(tl.rail, "fade")] + [(r, "rise") for r in tl.rows], **_hdr_kw(g, hdr))


class S115DraftMustSettle(ShotScene):
    """Four authorities whose powers the draft law must settle explicitly (equalized 2x2 `card_row`)."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s115_draft_must_settle_powers.jpg",
            darken=0.44,
            tint=0.46,
            blur=2,
            focus=(0.5, 0.45),
            scrims=(("top", 0.92, 0.44), ("bottom", 0.94, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("القانون يحسم الصلاحيات", accent=GOLD, title_size=50)
        r1 = card_row(
            [
                glass_card("الاتصالات", accent=SKY, icon_name="broadcast", width=5.40, min_height=1.08, title_size=38, opacity=0.80),
                glass_card("البنك المركزي", accent=TEAL, icon_name="bank", width=5.40, min_height=1.08, title_size=38, opacity=0.80),
            ],
            buff=0.24,
            rtl=True,
        )
        r2 = card_row(
            [
                glass_card("هيئة الإعلام", accent=VIOLET, icon_name="diagram-3-fill", width=5.40, min_height=1.08, title_size=38, opacity=0.80),
                glass_card("الإقليم", accent=GOLD, icon_name="building-fill", width=5.40, min_height=1.08, title_size=38, opacity=0.80),
            ],
            buff=0.24,
            rtl=True,
        )
        grid = Group(r1, r2).arrange(DOWN, buff=0.14)
        g.place_in_body(grid, header_mob=hdr, gap=0.14)
        cine(self, p, hdr, [(c, "pop") for c in (*r1.cards, *r2.cards)], **_hdr_kw(g, hdr))


class S116DataAndResearchers(ShotScene):
    """Three legal protection pillars right-aligned left of right-bleed reader photo."""

    def construct(self):
        p = CH11_PLATES.bleed(
            "pexels_17155842.jpg",
            side="left",
            frac=0.44,
            darken=0.54,
            tint=0.34,
            focus=(0.55, 0.5),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("حماية بنص قانوني صريح", accent=TEAL, title_size=52)
        items = icon_label_list(
            [
                ("people-fill", "حماية بيانات المواطنين", None, TEAL),
                ("shield-lock-fill", "ضوابط البيانات الحساسة", None, CORAL),
                ("mortarboard-fill", "ضمان حقوق الباحثين", None, GOLD),
            ],
            title_size=38,
            max_width=7.4,
            icon_height=0.54,
            item_buff=0.44,
        )
        g.place_in_body(items, header_mob=hdr, gap=0.36, align="RIGHT")
        items.align_to(hdr, RIGHT)
        cine(self, p, hdr, [(r, "rise") for r in items.rows], **_hdr_kw(g, hdr))


class S117PrepareNotPublish(ShotScene):
    """Two parallel RTL verification paths for the draft law."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s117_prepare_not_publish.jpg",
            darken=0.50,
            tint=0.40,
            blur=3,
            focus=(0.5, 0.45),
            scrims=(("top", 0.94, 0.46), ("bottom", 0.94, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("المسودة: وين الدليل؟", accent=GOLD, title_size=54)
        right_col = glass_card(
            "بلا إعلان إعداد",
            body="غياب مصدر الوعد وبدايته هو وحده جواب واضح",
            accent=TEAL,
            icon_name="megaphone-fill",
            width=5.45,
            min_height=2.85,
            title_size=42,
            body_size=38,
            opacity=OPACITY.glass,
        )
        left_col = glass_card(
            "انكتبت بلا نشر",
            body="خطوة إجرائية صارت، بس الشفافية ما تحققت",
            accent=CORAL,
            icon_name="eye-slash-fill",
            width=5.45,
            min_height=2.85,
            title_size=42,
            body_size=38,
            opacity=OPACITY.glass,
        )
        cols = card_row([right_col, left_col], buff=0.32, aligned_edge=UP, rtl=True)
        g.place_in_body(cols, header_mob=hdr, gap=0.30)
        cine(
            self,
            p,
            hdr,
            [(right_col, "rise"), (left_col, "rise")],
            **_hdr_kw(g, hdr),
        )
        play_rehook_beat(self, cue_key="s117.transparency")


class S117bHundredDayRequirements(ShotScene):
    """Three transparent requirements for the 100-day plan in equalized `card_row`."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s117b_hundred_day_requirements.jpg",
            darken=0.48,
            tint=0.42,
            focus=(0.5, 0.55),
            sat=1.12,
            scrims=(("top", 0.92, 0.44), ("bottom", 0.94, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("مطلوب خطة المئة يوم", accent=SKY, title_size=52)
        req_cards = [
            glass_card(
                "البداية",
                body="إعلان تاريخ الانطلاق",
                accent=TEAL,
                icon_name="calendar-check-fill",
                width=3.60,
                min_height=2.35,
                title_size=42,
                body_size=38,
                opacity=0.82,
                content_align="top",
            ),
            glass_card(
                "النهاية",
                body="موعد ختام محدد",
                accent=GOLD,
                icon_name="flag-fill",
                width=3.60,
                min_height=2.35,
                title_size=42,
                body_size=38,
                opacity=0.82,
                content_align="top",
            ),
            glass_card(
                "النتائج",
                body="شنو يخلص بالأرقام",
                accent=VIOLET,
                icon_name="box-seam-fill",
                width=3.60,
                min_height=2.35,
                title_size=42,
                body_size=38,
                opacity=0.82,
                content_align="top",
            ),
        ]
        row = card_row(req_cards, buff=0.14, aligned_edge=UP, rtl=True)
        g.place_in_body(row, header_mob=hdr, gap=0.30)
        cine(self, p, hdr, [(c, "pop") for c in req_cards], **_hdr_kw(g, hdr))


class S118TransparentAccount(ShotScene):
    """$150M savings audit with subject-matched 4K dollar cash photo, unified heights, and bulleted audit criteria."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s118_transparent_savings_audit.jpg",
            darken=0.52,
            tint=0.42,
            blur=6,
            focus=(0.5, 0.45),
            scrims=(("top", 0.92, 0.46), ("bottom", 0.92, 0.52), ("right", 0.86, 0.60)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("اختبار الحساب الشفاف", accent=GOLD, title_size=54)
        audit_card = glass_card(
            "بلا منهجية",
            bullets=[
                "ما تعريف الثانية؟",
                "سنوي أم مرة واحدة؟",
                "أين كشف المنهجية؟",
            ],
            accent=CORAL,
            icon_name="calculator-fill",
            width=6.45,
            min_height=3.20,
            title_size=42,
            body_size=38,
            opacity=OPACITY.glass,
            content_align="top",
        )
        cash_card = framed_labeled_photo(
            "extra-sources/s31-dollar-bundles-pexels-john-guccione.jpg",
            REPORTED_SAVINGS_AR,
            width=4.45,
            height=float(audit_card.height),
            accent=GOLD,
            focal=(0.5, 0.45),
            darken=0.92,
            pad_x=0.18,
            max_lines=1,
            photo_factory=photo_card,
        )
        g.split(cash_card, audit_card, buff=0.22, header_mob=hdr, gap=0.22)
        cine(self, p, hdr, [(cash_card, "grow"), (audit_card, "rise")], **_hdr_kw(g, hdr))


class S119RealTransaction(ShotScene):
    """Three numbered practical transaction test steps stacked right-aligned."""

    def construct(self):
        p = CH11_PLATES.plate(
            "pexels_5807811.jpg",
            darken=0.52,
            tint=0.38,
            focus=(0.58, 0.5),
            sat=1.08,
            blur=7,
            scrims=(("top", 0.95, 0.50), ("bottom", 0.92, 0.52), ("right", 0.94, 0.65)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("اختبار واحد يكفي", accent=TEAL, title_size=54)
        steps = ar_numbered_list(
            [
                "نختار معاملة من تعليقاتكم",
                "نعلنها قبل الاختبار للشفافية",
                "ننجزها بالموبايل بلا ورق",
            ],
            size=42,
            color=CREAM,
            num_color=TEAL,
            max_width=7.8,
            buff=0.32,
            item_buff=0.40,
        )
        g.place_in_body(steps, header_mob=hdr, gap=0.36, align="RIGHT")
        steps.align_to(hdr, RIGHT)
        cine(self, p, hdr, [(r, "rise") for r in steps], **_hdr_kw(g, hdr))


class S120CommentsQuestion(ShotScene):
    """Closing comments question right-aligned in a crisp glass card."""

    def construct(self):
        p = CH11_PLATES.bleed(
            "extra-sources/"
            "s02-s08-paper-bundles-bound-string-pexels-bozo-gunjajevic.jpg",
            side="left",
            frac=0.44,
            darken=0.56,
            tint=0.34,
            focus=(0.55, 0.5),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("سؤال التعليقات", accent=GOLD, title_size=54)
        card = glass_card(
            "أي معاملة تعبّتكم؟",
            body="گولولنا اسمها بالتعليقات، ونختبرها گدامكم بالموبايل",
            accent=GOLD,
            icon_name="chat-dots-fill",
            width=7.4,
            min_height=2.50,
            title_size=38,
            body_size=38,
            opacity=0.82,
        )
        g.place_in_body(card, header_mob=hdr, gap=0.28, align="RIGHT")
        card.align_to(hdr, RIGHT)
        cine(self, p, hdr, [(card, "rise")], **_hdr_kw(g, hdr))


class S121SubscribeReturn(ShotScene):
    """Evergreen RTL follow-up timeline tracking the draft law, budget, and 100-day plan."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s121_subscribe_january_return.jpg",
            darken=0.38,
            tint=0.52,
            focus=(0.5, 0.55),
            sat=1.08,
            scrims=(("top", 0.94, 0.50), ("bottom", 0.92, 0.52), ("right", 0.90, 0.72)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("موعد المتابعة بالوثائق", accent=GOLD, title_size=52)
        tl = timeline_nodes_rtl(
            [
                ("المسودة", "نص قانون الاقتصاد الرقمي", GOLD),
                ("الموازنة", "الكلفة والتخصيصات الرسمية", SKY),
                ("100 يوم", "نتائج الخطة بالأرقام", TEAL),
            ],
            orientation="vertical",
            max_item_width=9.6,
            label_size=38,
            tag_size=40,
            buff=0.20,
        )
        g.place_in_body(tl, header_mob=hdr, gap=0.22, align="RIGHT")
        tl.align_to(hdr, RIGHT)
        cine(self, p, hdr, [(tl.rail, "fade")] + [(r, "rise") for r in tl.rows], **_hdr_kw(g, hdr))


class S121aBudgetVotePostponed(ShotScene):
    """Dated vote-shift diagram: Saturday 26 Dec -> Tuesday 29 Dec 2026 with directional shift indicator."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s121a_budget_vote_postponed.jpg",
            darken=0.52,
            tint=0.42,
            focus=(0.5, 0.45),
            scrims=(("top", 0.94, 0.46), ("bottom", 0.94, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("تأجّل التصويت إلى الثلاثاء", accent=GOLD, title_size=52)
        prev_date = kpi_badge(
            "26",
            "كانون الأول",
            sublabel="السبت",
            accent=CORAL,
            icon_name="calendar-x-fill",
            value_size=50,
            label_size=38,
            width=4.65,
            opacity=0.84,
        )
        next_date = kpi_badge(
            "29",
            "كانون الأول",
            sublabel="الثلاثاء",
            accent=GOLD,
            icon_name="calendar-event-fill",
            value_size=50,
            label_size=38,
            width=4.65,
            opacity=0.84,
        )
        equalize_card_heights([prev_date, next_date])
        shift_arrow = icon_badge("arrow-left", GOLD, size=0.80, shape="circle", stroke_width=2.6)
        dates_row = rtl_row(prev_date, shift_arrow, next_date, buff=0.24)
        status_note = label_plate(
            ar("تأجيل التصويت بانتظار الحسم البرلماني", size=38, color=SKY),
            color=SKY,
            pad_x=0.30,
            pad_y=0.12,
            opacity=0.86,
        )
        body = Group(dates_row, status_note).arrange(DOWN, buff=0.26, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.20)
        cine(
            self,
            p,
            hdr,
            [(prev_date, "rise"), (shift_arrow, "pop"), (next_date, "pop"), (status_note, "rise")],
            **_hdr_kw(g, hdr),
        )


class S121bWhoPaysWhoBenefits(ShotScene):
    """Closing balance diagram: who pays vs who benefits, anchored by the three-test condition strip."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s121b_who_pays_who_benefits.jpg",
            darken=0.52,
            tint=0.42,
            focus=(0.5, 0.5),
            sat=1.12,
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.56)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("منو يدفع ومنو يستفيد؟", accent=GOLD, title_size=52)
        right_col = glass_card(
            "منو يدفع؟",
            bullets=[
                "رسوم الخدمات",
                "كلفة الموازنة",
            ],
            accent=CORAL,
            icon_name="wallet-fill",
            width=5.35,
            min_height=2.25,
            title_size=38,
            body_size=38,
            opacity=0.84,
            content_align="top",
        )
        left_col = glass_card(
            "منو يستفيد؟",
            bullets=[
                "تشكيلات ومناصب",
                "المواطن عند التنفيذ",
            ],
            accent=VIOLET,
            icon_name="building-fill",
            width=5.35,
            min_height=2.25,
            title_size=38,
            body_size=38,
            opacity=0.84,
            content_align="top",
        )
        cols = card_row([right_col, left_col], buff=0.26, aligned_edge=UP, rtl=True)
        condition_strip = label_plate(
            ar("المعيار: الحساب · القانون · الموبايل", size=38, color=GOLD),
            color=GOLD,
            pad_x=0.34,
            pad_y=0.12,
            opacity=0.86,
        )
        body = Group(cols, condition_strip).arrange(DOWN, buff=0.26, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.20)
        cine(
            self,
            p,
            hdr,
            [(right_col, "rise"), (left_col, "rise"), (condition_strip, "pop")],
            **_hdr_kw(g, hdr),
        )


class S122Verdict(ShotScene):
    """Verdict by results: three unmet institutional conditions in equalized `card_row`."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s122_final_verdict_no_law.jpg",
            darken=0.42,
            tint=0.50,
            blur=4,
            scrims=(("top", 0.96, 0.54), ("bottom", 0.94, 0.56)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("الحكم بالنتائج لا بالنية", accent=GOLD, title_size=52)
        verdict_cards = [
            glass_card(
                "القانون",
                body="بلا قانون خاص منشور",
                accent=CORAL,
                icon_name="file-earmark-x-fill",
                width=3.60,
                min_height=2.35,
                title_size=42,
                body_size=38,
                opacity=0.82,
                content_align="top",
            ),
            glass_card(
                "الكلفة",
                body="ميزانية غير معلنة",
                accent=GOLD,
                icon_name="wallet-fill",
                width=3.60,
                min_height=2.35,
                title_size=42,
                body_size=38,
                opacity=0.82,
                content_align="top",
            ),
            glass_card(
                "القيادة",
                body="صلاحيات مو محسومة",
                accent=VIOLET,
                icon_name="diagram-3-fill",
                width=3.60,
                min_height=2.35,
                title_size=42,
                body_size=38,
                opacity=0.82,
                content_align="top",
            ),
        ]
        row = card_row(verdict_cards, buff=0.14, aligned_edge=UP, rtl=True)
        g.place_in_body(row, header_mob=hdr, gap=0.30)
        cine(self, p, hdr, [(c, "rise") for c in verdict_cards], **_hdr_kw(g, hdr))


class S123Year2015(ShotScene):
    """2015 Science & Technology merger precedent as three equalized stat cards via `card_row`."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s123_year_2015_warning.jpg",
            darken=0.50,
            tint=0.38,
            focus=(0.5, 0.45),
            scrims=(("top", 0.90, 0.46), ("bottom", 0.94, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("سابقة دمج العلوم", accent=CORAL, title_size=54)
        stat_cards = [
            glass_card(
                SCIENCE_MERGER_YEAR_AR,
                body="دمج وزارة العلوم",
                accent=CORAL,
                icon_name="building-fill",
                width=3.55,
                min_height=2.20,
                title_size=44,
                body_size=38,
                opacity=OPACITY.glass,
                content_align="top",
            ),
            glass_card(
                RESEARCH_AUTHORITY_STAFF_2015_AR,
                body="موظف تحوّلوا",
                accent=GOLD,
                icon_name="people-fill",
                width=3.55,
                min_height=2.20,
                title_size=44,
                body_size=38,
                opacity=OPACITY.glass,
                content_align="top",
            ),
            glass_card(
                SCIENCE_NO_LAW_YEARS_AR,
                body="بلا غطاء قانوني",
                accent=CORAL,
                icon_name="clock-history",
                width=3.55,
                min_height=2.20,
                title_size=44,
                body_size=38,
                opacity=OPACITY.glass,
                content_align="top",
            ),
        ]
        row = card_row(stat_cards, buff=0.16, aligned_edge=UP, rtl=True)
        gap_bar = progress_bar_rtl(
            "فجوة بلا قانون",
            1.0,
            value_text="2015 – 2024",
            color=CORAL,
            width=10.97,
            height=0.24,
            label_size=38,
        )
        body = Group(row, gap_bar).arrange(DOWN, buff=0.24, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.22)
        cine(self, p, hdr, [(c, "pop") for c in stat_cards] + [(gap_bar, "rise")], **_hdr_kw(g, hdr))


# Explicit reusable YouTube 16:9 End-Screen Overlay Safe Zones.
YOUTUBE_ENDSCREEN_SAFE_ZONES = {
    "left_video_card": {
        "scene": (-6.25, -1.85, -3.45, -0.95),
        "normalized": (0.0605, 0.6188, 0.3699, 0.9313),
        "kind": "video_card",
    },
    "right_video_card": {
        "scene": (1.85, 6.25, -3.45, -0.95),
        "normalized": (0.6301, 0.6188, 0.9395, 0.9313),
        "kind": "video_card",
    },
    "subscribe_element": {
        "scene": (-1.20, 1.20, -3.45, -1.05),
        "normalized": (0.4156, 0.6313, 0.5844, 0.9313),
        "kind": "subscribe_circle",
    },
}


class S124EndBridge(ShotScene):
    """Unbroken YouTube End-Screen Bridge (>= 6.0s active duration, 100% clear of
    YOUTUBE_ENDSCREEN_SAFE_ZONES and strictly inside SMPTE 80% X bounds)."""

    ENDSCREEN_ZONES = YOUTUBE_ENDSCREEN_SAFE_ZONES
    MIN_ACTIVE_DURATION = 6.0
    RETIRED_OVERLAY_PHOTO = "pexels_744461.jpg"

    def build(self):
        p = CH11_PLATES.plate(
            "s124_end_bridge_science_story.jpg",
            darken=0.44,
            tint=0.42,
            scrims=(("top", 0.94, 0.54), ("bottom", 0.88, 0.48)),
            z_index=-10,
        )

        promise_main = fit_width(big("نختبر المعاملة من الموبايل، گدامكم", size=52, color=CREAM), 9.4)
        promise_main.to_edge(UP, buff=0.76)
        promise_main.align_to([5.69, 0, 0], RIGHT)
        clamp_safe(promise_main)

        right_plaque = glass_card(
            "اختبار عملي",
            accent=TEAL,
            icon_name="phone-fill",
            width=4.85,
            min_height=1.12,
            title_size=38,
            opacity=0.82,
        )
        left_plaque = glass_card(
            "اشتركوا",
            accent=GOLD,
            icon_name="bell-fill",
            width=4.85,
            min_height=1.12,
            title_size=38,
            opacity=0.82,
        )
        equalize_card_heights([right_plaque, left_plaque])

        bridge_arrow = icon_badge("arrow-left", GOLD, size=0.74, shape="circle")
        plaques_row = rtl_row(right_plaque, bridge_arrow, left_plaque, buff=0.22)
        fit_width(plaques_row, HEADLINE_MAX_WIDTH)
        plaques_row.next_to(promise_main, DOWN, buff=0.38)
        clamp_safe(plaques_row)

        promise_sub = fit_width(big("ملف بوابة أور وعراق باس خطوة بخطوة", size=38, color=C.TEAL_LIGHT), 9.0)
        promise_sub.next_to(plaques_row, DOWN, buff=0.32)
        promise_sub.align_to([5.69, 0, 0], RIGHT)
        clamp_safe(promise_sub)

        promise_group = Group(promise_main, promise_sub)
        foreground = [promise_group, right_plaque, left_plaque, bridge_arrow]
        return p, foreground

    @staticmethod
    def play_closing_bridge_beat(scene, p, foreground):
        """Clean visual beat handler for the Chapter 14 closing bridge using
        word-aligned WriteRTL on the primary promise and flat 2D HUD locking."""
        from components.arabic import pop_in, write_rtl

        promise_group, right_plaque, left_plaque, bridge_arrow = foreground
        promise_main, promise_sub = promise_group[0], promise_group[1]
        active_duration = 0.0

        word_ts = _bridge_word_timestamps(
            scene, getattr(promise_main, "source_text", "نختبر المعاملة من الموبايل، گدامكم"), 0.75
        )
        scene.play(
            write_rtl(promise_main, word_timestamps=word_ts, total_duration=0.75),
            pop_in(promise_sub, shift=UP * 0.24),
            p.animate.scale(1 / 1.03),
            run_time=0.75,
            rate_func=EASE.enter,
        )
        active_duration += 0.75

        scene.play(pop_in(right_plaque, shift=UP * 0.22), run_time=0.65, rate_func=EASE.enter)
        active_duration += 0.65

        scene.play(
            pop_in(left_plaque, shift=UP * 0.22),
            pop_in(bridge_arrow, shift=DOWN * 0.16),
            run_time=0.65,
            rate_func=EASE.enter,
        )
        active_duration += 0.65

        ambient_beats = (
            (1.20, lambda: scene.play(
                p.animate.scale(1.016),
                Wiggle(bridge_arrow, scale_value=1.08, rotation_angle=0.04, n_wiggles=2),
                run_time=1.20,
                rate_func=EASE.standard,
            )),
            (1.20, lambda: scene.play(
                p.animate.scale(1.012),
                right_plaque.animate.scale(1.022),
                run_time=1.20,
                rate_func=EASE.standard,
            )),
            (1.20, lambda: scene.play(
                p.animate.scale(1.014),
                right_plaque.animate.scale(1 / 1.022),
                left_plaque.animate.scale(1.022),
                Wiggle(bridge_arrow, scale_value=1.06, rotation_angle=0.03, n_wiggles=2),
                run_time=1.20,
                rate_func=EASE.standard,
            )),
            (1.20, lambda: scene.play(
                p.animate.scale(1 / 1.012),
                left_plaque.animate.scale(1 / 1.022),
                run_time=1.20,
                rate_func=EASE.standard,
            )),
        )
        for beat_rt, beat_fn in ambient_beats:
            beat_fn()
            active_duration += beat_rt

        _lock_2d_hud(scene, p, promise_group)
        return active_duration

    def construct(self):
        from pipeline.common import ensure_logo, header, store_shot, transition_plate

        p, foreground = self.build()

        self.camera.background_color = C.BG
        logo = header()
        logo.set_z_index(1000)
        self._logo_mob = logo

        if not getattr(self, "animate_mode", False):
            for mob in foreground:
                mob.set_z_index(10)
            self.add(p, *foreground, logo)
            return

        ensure_logo(self)
        p.scale(1.05)

        active_duration = 0.0
        transition_plate(self, p, run_time=0.55)
        active_duration += 0.55

        if hasattr(self, "cue_sound"):
            self.cue_sound("hero_pop", label="S124EndBridge.promise")

        for mob in foreground:
            mob.set_z_index(10)

        active_duration += S124EndBridge.play_closing_bridge_beat(self, p, foreground)

        self._endbridge_active_duration = round(active_duration, 3)
        store_shot(self, Group(p, *foreground))
