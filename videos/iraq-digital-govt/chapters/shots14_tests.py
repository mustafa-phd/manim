"""Chapter 14 (S111–S124, three practical tests, verdict & YouTube end-bridge) — Ground-up boxless RTL rebuild.

Eliminates stock-photo collages, repetitive purple cards, and wrapped bullet/numbered lines
in favor of monumental numbered columns, architectural 2x2 grids, full-width RTL milestone
progressions, and clean boxless editorial framing within strict 10% margins (`SAFE_X = 5.69`,
`y >= -2.55`), while preserving `S124EndBridge` YouTube End-Screen safe zones.
"""
from __future__ import annotations

from functools import partial

from episode_facts import (
    FEASIBILITY_STUDY_PAGES_AR,
    HUNDRED_DAY_PLAN_AR,
    REPORTED_SAVINGS_AR,
    RESEARCH_AUTHORITY_STAFF_2015_AR,
    SCIENCE_MERGER_YEAR_AR,
    SCIENCE_NO_LAW_YEARS_AR,
)
from manim import DOWN, RIGHT, UP, Group, Rectangle, Wiggle

from chapters._helpers import (
    CH11_PLATES,
    ar,
    ar_paragraph,
    cine_linear_hud as cine,
    cue_word_timestamps as _cue_word_timestamps,
    fit_width,
    lock_2d_hud as _lock_2d_hud,
    progress_bar_rtl,
    rtl_grid,
    rtl_row,
    rtl_stack,
)
from components import ShotScene
from components.badges import bignum, fit_arabic_text, icon_badge
from components.cards import framed_labeled_photo
from components.shot_helpers import (
    _hdr_kw,
    play_rehook_beat as _play_rehook_beat,
    shot_big as big,
)
from components.tokens import C, EASE
from pipeline.common import (
    CORAL,
    GOLD,
    HEADLINE_MAX_WIDTH,
    SKY,
    TEAL,
    VIOLET,
    clamp_safe,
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


from chapters.shots11_data import (
    _accent_rule,
    _bottom_strip,
    _editorial_line,
    _h_divider,
    _pillar_col,
    _v_divider,
)


def _numbered_col(
    num_str: str,
    title: str,
    desc: str,
    accent: str,
    *,
    max_width: float = 3.3,
) -> Group:
    num = bignum(num_str, size=92, color=accent, bg=C.BG)
    ttl = fit_arabic_text(
        title,
        max_width=max_width,
        size=46,
        color=CREAM,
        bg=C.BG,
        max_lines=1,
        aligned_edge=RIGHT,
        strict_single_line=True,
    )
    sub = fit_arabic_text(
        desc,
        max_width=max_width,
        size=38,
        color=C.TEXT_SOFT,
        bg=C.BG,
        max_lines=1,
        aligned_edge=RIGHT,
        strict_single_line=True,
    )
    return rtl_stack(num, ttl, sub, buff=0.20, aligned_edge=RIGHT)


# ================================================================ chapter 14
class S111ThreeTests(ShotScene):
    """Monumental 3-column numbered layout ('1' الحساب | '2' القانون | '3' الموبايل) with crisp vertical dividers."""

    RETIRED_LEGACY_PLATES = (
        "s111_test_transparent_account.jpg",
        "s111_test_law_transparency.jpg",
        "pexels_6282081.jpg",
    )

    def construct(self):
        p = CH11_PLATES.plate(
            "s111_three_practical_tests.jpg",
            darken=0.56,
            tint=0.44,
            blur=3,
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("ثلاثة اختبارات عملية", accent=GOLD, title_size=54)

        c1 = _numbered_col("1", "الحساب", "كشف الكلفة", GOLD, max_width=3.45)
        c2 = _numbered_col("2", "القانون", "نشر المسودة", TEAL, max_width=3.45)
        c3 = _numbered_col("3", "الموبايل", "بلا ورق", VIOLET, max_width=3.35)
        d1 = _v_divider(height=3.2, color=C.BORDER, opacity=0.48)
        d2 = _v_divider(height=3.2, color=C.BORDER, opacity=0.48)
        row = rtl_row(c1, d1, c2, d2, c3, buff=0.22, aligned_edge=UP)
        g.place_in_body(row, header_mob=hdr, gap=0.30)
        cine(
            self,
            p,
            hdr,
            [(c1, "rise"), (d1, "fade"), (c2, "rise"), (d2, "fade"), (c3, "pop")],
            **_hdr_kw(g, hdr),
        )


class S112FeasibilityStudy(ShotScene):
    """Clean boxless 2-column top comparison ('دراسة 133 صفحة' | 'جدوى حزيران 2026') + bottom publishing strip."""

    RETIRED_LEGACY_PLATES = (
        "s112_feasibility_133_pages.jpg",
        "s112_draft_law_signing.jpg",
    )

    def construct(self):
        p = CH11_PLATES.plate(
            "archive.jpg",
            darken=0.58,
            tint=0.44,
            blur=4,
            focus=(0.5, 0.45),
            scrims=(("top", 0.92, 0.44), ("bottom", 0.94, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("الدراسة والجدوى: وثيقتان؟", accent=GOLD, title_size=52)

        right_col = _pillar_col(
            f"دراسة {FEASIBILITY_STUDY_PAGES_AR}",
            "بلا نص منشور",
            TEAL,
            max_width=5.0,
            title_size=48,
        )
        divider = _v_divider(height=2.2, color=C.BORDER, opacity=0.48)
        left_col = _pillar_col(
            "جدوى حزيران 2026",
            "بلا كلفة معلنة",
            CORAL,
            max_width=5.0,
            title_size=48,
        )
        top_row = rtl_row(right_col, divider, left_col, buff=0.46, aligned_edge=UP)
        bottom = _bottom_strip(
            "المطلوب نشره: المسودة · الكلفة · الجدوى",
            GOLD,
            width=11.15,
            size=38,
        )
        body = rtl_stack(top_row, bottom, buff=0.56, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.26)
        cine(
            self,
            p,
            hdr,
            [(right_col, "rise"), (divider, "fade"), (left_col, "rise"), (bottom, "pop")],
            **_hdr_kw(g, hdr),
        )


class S113DraftDeadline(ShotScene):
    """Monumental '3 أشهر' on RIGHT, crisp divider, clean question on LEFT, full-width 0% bar below."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s113_draft_three_month_deadline.jpg",
            darken=0.58,
            tint=0.44,
            focus=(0.62, 0.45),
            blur=6,
            scrims=(("top", 0.90, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("مهلة الثلاثة أشهر", accent=GOLD, title_size=54)

        num = bignum("3", size=104, color=GOLD, bg=C.BG)
        unit = ar("أشهر", size=44, color=CREAM)
        hero_top = rtl_row(num, unit, buff=0.20, aligned_edge=DOWN)
        hero_sub = ar("غير ملزمة", size=38, color=CORAL)
        right_hero = rtl_stack(hero_top, hero_sub, buff=0.14, aligned_edge=RIGHT)

        divider = _v_divider(height=2.2, color=GOLD, opacity=0.48)
        q_rule = _accent_rule(width=1.6, color=CORAL)
        q_title = fit_arabic_text(
            "أين نص المسودة وموعدها؟",
            max_width=7.25,
            size=40,
            color=CREAM,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        q_sub = fit_arabic_text(
            "وعد سياسي بلا جدول نافذ",
            max_width=7.25,
            size=38,
            color=C.TEXT_SOFT,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        left_q = rtl_stack(q_rule, q_title, q_sub, buff=0.22, aligned_edge=RIGHT)
        top_row = rtl_row(right_hero, divider, left_q, buff=0.32)

        published_bar = progress_bar_rtl(
            "المنشور من المسودة",
            0.0,
            value_text="0%",
            is_percent=True,
            color=CORAL,
            width=10.8,
            height=0.26,
            label_size=38,
        )
        body = rtl_stack(top_row, published_bar, buff=0.46, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.20)
        cine(
            self,
            p,
            hdr,
            [(right_hero, "pop"), (divider, "fade"), (left_q, "rise"), (published_bar, "rise")],
            **_hdr_kw(g, hdr),
        )


class S114HundredDayPlan(ShotScene):
    """Full-width 80% 3-stage horizontal RTL milestone layout over dark-scrimmed Al-Zawra Tower."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s114_hundred_day_plan.jpg",
            darken=0.34,
            tint=0.46,
            blur=3,
            scrims=(("top", 0.94, 0.48), ("bottom", 0.94, 0.58)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("خطة المئة يوم وحدها", accent=SKY, title_size=54)

        s1 = _pillar_col("18 تشرين الثاني 2026", "إعلان البرلمان", GOLD, max_width=5.52, title_size=38)
        s2 = _pillar_col(HUNDRED_DAY_PLAN_AR, "من بدئها", CORAL, max_width=2.30, title_size=46)
        s3 = _pillar_col("الشرط", "إعلان النتائج", SKY, max_width=3.00, title_size=46)
        d1 = _v_divider(height=2.4, color=GOLD, opacity=0.48)
        d2 = _v_divider(height=2.4, color=SKY, opacity=0.48)
        row = rtl_row(s1, d1, s2, d2, s3, buff=0.12, aligned_edge=UP)
        g.place_in_body(row, header_mob=hdr, gap=0.34)
        cine(
            self,
            p,
            hdr,
            [(s1, "rise"), (d1, "fade"), (s2, "rise"), (d2, "fade"), (s3, "pop")],
            **_hdr_kw(g, hdr),
        )


class S115DraftMustSettle(ShotScene):
    """Clean 2x2 architectural grid separated by crisp hairline dividers filling 80% safe width."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s115_draft_must_settle_powers.jpg",
            darken=0.56,
            tint=0.46,
            blur=3,
            focus=(0.5, 0.45),
            scrims=(("top", 0.92, 0.44), ("bottom", 0.94, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("القانون يحسم الصلاحيات", accent=GOLD, title_size=52)

        c1 = _pillar_col("الاتصالات", "البنية التحتية", SKY, max_width=5.0, title_size=48)
        c2 = _pillar_col("البنك المركزي", "المدفوعات والنقد", TEAL, max_width=5.0, title_size=48)
        c3 = _pillar_col("هيئة الإعلام", "تنظيم الإعلام", VIOLET, max_width=5.0, title_size=48)
        c4 = _pillar_col("الإقليم", "التنسيق الاتحادي", GOLD, max_width=5.0, title_size=48)

        vd1 = _v_divider(height=1.6, color=C.BORDER, opacity=0.48)
        vd2 = _v_divider(height=1.6, color=C.BORDER, opacity=0.48)
        r1 = rtl_row(c1, vd1, c2, buff=0.44, aligned_edge=UP)
        h_div = _h_divider(width=10.8, color=C.BORDER, opacity=0.45)
        r2 = rtl_row(c3, vd2, c4, buff=0.44, aligned_edge=UP)
        grid = rtl_stack(r1, h_div, r2, buff=0.34, aligned_edge=RIGHT)
        g.place_in_body(grid, header_mob=hdr, gap=0.20)
        cine(
            self,
            p,
            hdr,
            [(c1, "pop"), (vd1, "fade"), (c2, "pop"), (h_div, "fade"), (c3, "pop"), (vd2, "fade"), (c4, "pop")],
            **_hdr_kw(g, hdr),
        )


class S116DataAndResearchers(ShotScene):
    """Clean institutional server backdrop with crisp boxless editorial checklist spanning 80% safe width."""

    RETIRED_LEGACY_PLATES = ("pexels_17155842.jpg",)

    def construct(self):
        p = CH11_PLATES.plate(
            "ch08_10/servers_corridor.jpg",
            darken=0.58,
            tint=0.44,
            blur=3,
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("حماية بنص قانوني صريح", accent=TEAL, title_size=52)

        i1 = _editorial_line("حماية بيانات المواطنين", TEAL, max_width=10.2, size=44, bar_height=0.54)
        i2 = _editorial_line("ضوابط البيانات الحساسة", CORAL, max_width=10.2, size=44, bar_height=0.54)
        i3 = _editorial_line("ضمان حقوق الباحثين", GOLD, max_width=10.2, size=44, bar_height=0.54)
        items = rtl_stack(i1, i2, i3, buff=0.52, aligned_edge=RIGHT)
        g.place_in_body(items, header_mob=hdr, gap=0.34, align="RIGHT")
        cine(self, p, hdr, [(i1, "rise"), (i2, "rise"), (i3, "rise")], **_hdr_kw(g, hdr))


class S117PrepareNotPublish(ShotScene):
    """Clean boxless 2-column editorial split ('بلا إعلان إعداد' on RIGHT | 'انكتبت بلا نشر' on LEFT)."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s117_prepare_not_publish.jpg",
            darken=0.56,
            tint=0.44,
            blur=3,
            focus=(0.5, 0.45),
            scrims=(("top", 0.94, 0.46), ("bottom", 0.94, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("المسودة: وين الدليل؟", accent=GOLD, title_size=54)

        r_rule = _accent_rule(width=1.6, color=TEAL)
        r_ttl = fit_arabic_text("بلا إعلان إعداد", max_width=5.0, size=46, color=TEAL, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        r_body = ar_paragraph("غياب مصدر الوعد وبدايته هو وحده جواب واضح", max_width=5.0, size=38, color=CREAM)
        right_col = rtl_stack(r_rule, r_ttl, r_body, buff=0.24, aligned_edge=RIGHT)

        divider = _v_divider(height=3.4, color=GOLD, opacity=0.48)

        l_rule = _accent_rule(width=1.6, color=CORAL)
        l_ttl = fit_arabic_text("انكتبت بلا نشر", max_width=5.0, size=46, color=CORAL, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        l_body = ar_paragraph("خطوة إجرائية صارت، بس الشفافية ما تحققت", max_width=5.0, size=38, color=CREAM)
        left_col = rtl_stack(l_rule, l_ttl, l_body, buff=0.24, aligned_edge=RIGHT)

        cols = rtl_row(right_col, divider, left_col, buff=0.46, aligned_edge=UP)
        g.place_in_body(cols, header_mob=hdr, gap=0.28)
        cine(
            self,
            p,
            hdr,
            [(right_col, "rise"), (divider, "fade"), (left_col, "pop")],
            **_hdr_kw(g, hdr),
        )
        play_rehook_beat(self, cue_key="s117.transparency")


class S117bHundredDayRequirements(ShotScene):
    """Clean 3-step horizontal RTL progression ('البداية' -> 'النهاية' -> 'النتائج') over Baghdad skyline."""

    RETIRED_LEGACY_PLATES = ("s117b_hundred_day_requirements.jpg",)

    def construct(self):
        p = CH11_PLATES.plate(
            "baghdad_skyline.jpg",
            darken=0.36,
            tint=0.44,
            blur=3,
            scrims=(("top", 0.92, 0.44), ("bottom", 0.94, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("مطلوب خطة المئة يوم", accent=SKY, title_size=52)

        s1 = _pillar_col("البداية", "تاريخ الانطلاق", TEAL, max_width=3.55, title_size=48)
        s2 = _pillar_col("النهاية", "موعد الختام", GOLD, max_width=3.05, title_size=48)
        s3 = _pillar_col("النتائج", "أرقام معلنة", VIOLET, max_width=3.05, title_size=48)
        a1 = icon_badge("arrow-left", TEAL, size=0.48, shape="circle", stroke_width=2.4)
        a2 = icon_badge("arrow-left", GOLD, size=0.48, shape="circle", stroke_width=2.4)
        row = rtl_row(s1, a1, s2, a2, s3, buff=0.14)
        g.place_in_body(row, header_mob=hdr, gap=0.34)
        cine(
            self,
            p,
            hdr,
            [(s1, "pop"), (a1, "fade"), (s2, "pop"), (a2, "fade"), (s3, "pop")],
            **_hdr_kw(g, hdr),
        )


class S118TransparentAccount(ShotScene):
    """Strong '150 مليون دولار' financial anchor on RIGHT, crisp divider, 3 sharp single-line questions boxless on LEFT."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s118_transparent_savings_audit.jpg",
            darken=0.58,
            tint=0.44,
            blur=6,
            focus=(0.5, 0.45),
            scrims=(("top", 0.92, 0.46), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("اختبار الحساب الشفاف", accent=GOLD, title_size=54)

        cash_card = framed_labeled_photo(
            "extra-sources/s31-dollar-bundles-pexels-john-guccione.jpg",
            REPORTED_SAVINGS_AR,
            width=4.55,
            height=3.40,
            accent=GOLD,
            focal=(0.5, 0.45),
            darken=0.90,
            pad_x=0.18,
            max_lines=1,
            photo_factory=photo_card,
        )
        divider = _v_divider(height=3.4, color=GOLD, opacity=0.48)
        lead = fit_arabic_text(
            "بلا منهجية منشورة",
            max_width=5.8,
            size=44,
            color=CORAL,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        q1 = _editorial_line("ما تعريف الثانية؟", GOLD, max_width=5.8, size=40)
        q2 = _editorial_line("سنوي أم مرة واحدة؟", SKY, max_width=5.8, size=40)
        q3 = _editorial_line("أين كشف المنهجية؟", CORAL, max_width=5.8, size=40)
        questions = rtl_stack(lead, q1, q2, q3, buff=0.34, aligned_edge=RIGHT)

        body = rtl_row(cash_card, divider, questions, buff=0.42)
        g.place_in_body(body, header_mob=hdr, gap=0.22)
        cine(
            self,
            p,
            hdr,
            [(cash_card, "grow"), (divider, "fade"), (lead, "rise"), (q1, "rise"), (q2, "rise"), (q3, "pop")],
            **_hdr_kw(g, hdr),
        )


class S119RealTransaction(ShotScene):
    """Full-width 80% 3-step numbered layout where every single item fits cleanly on ONE single line."""

    def construct(self):
        p = CH11_PLATES.plate(
            "pexels_5807811.jpg",
            darken=0.58,
            tint=0.42,
            focus=(0.58, 0.5),
            blur=7,
            scrims=(("top", 0.95, 0.50), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("اختبار واحد يكفي", accent=TEAL, title_size=54)

        def _step_row(num_str: str, text: str, col: str) -> Group:
            n = bignum(num_str, size=68, color=col, bg=C.BG)
            bar = Rectangle(width=0.06, height=0.56, fill_color=col, fill_opacity=0.80, stroke_width=0)
            t = fit_arabic_text(
                text,
                max_width=9.2,
                size=42,
                color=CREAM,
                bg=C.BG,
                max_lines=1,
                aligned_edge=RIGHT,
                strict_single_line=True,
            )
            return rtl_row(n, bar, t, buff=0.28)

        r1 = _step_row("1", "نختار معاملة من تعليقاتكم", TEAL)
        r2 = _step_row("2", "نعلنها قبل الاختبار للشفافية", GOLD)
        r3 = _step_row("3", "ننجزها بالموبايل بلا ورق", SKY)
        steps = rtl_stack(r1, r2, r3, buff=0.48, aligned_edge=RIGHT)
        g.place_in_body(steps, header_mob=hdr, gap=0.30, align="RIGHT")
        cine(self, p, hdr, [(r1, "rise"), (r2, "rise"), (r3, "pop")], **_hdr_kw(g, hdr))


class S120CommentsQuestion(ShotScene):
    """Commanding boxless editorial CTA across the 80% safe canvas."""

    def construct(self):
        p = CH11_PLATES.plate(
            "extra-sources/s02-s08-paper-bundles-bound-string-pexels-bozo-gunjajevic.jpg",
            darken=0.60,
            tint=0.42,
            blur=4,
            focus=(0.50, 0.50),
            scrims=(("top", 0.92, 0.46), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("سؤال التعليقات", accent=GOLD, title_size=54)

        rule = _accent_rule(width=2.4, color=GOLD)
        primary_q = fit_arabic_text(
            "أي معاملة تعبتكم؟",
            max_width=10.8,
            size=66,
            color=GOLD,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        sub_cta = ar_paragraph(
            "گولولنا اسمها بالتعليقات، ونختبرها گدامكم بالموبايل",
            max_width=10.6,
            size=40,
            color=CREAM,
        )
        cta_block = rtl_stack(rule, primary_q, sub_cta, buff=0.38, aligned_edge=RIGHT)
        g.place_in_body(cta_block, header_mob=hdr, gap=0.42, align="RIGHT")
        cine(
            self,
            p,
            hdr,
            [(rule, "fade"), (primary_q, "pop"), (sub_cta, "rise")],
            **_hdr_kw(g, hdr),
        )


class S121SubscribeReturn(ShotScene):
    """Atmospheric Ziggurat of Ur backdrop with 3 full-width RTL follow-up milestones."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s121_subscribe_january_return.jpg",
            darken=0.46,
            tint=0.48,
            focus=(0.5, 0.55),
            sat=1.08,
            scrims=(("top", 0.94, 0.50), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("موعد المتابعة بالوثائق", accent=GOLD, title_size=52)

        m1 = _pillar_col("المسودة", "نص القانون", GOLD, max_width=3.15, title_size=48)
        m2 = _pillar_col("الموازنة", "الكلفة الرسمية", SKY, max_width=3.90, title_size=48)
        m3 = _pillar_col(HUNDRED_DAY_PLAN_AR, "نتائج بالأرقام", TEAL, max_width=3.40, title_size=48)
        d1 = _v_divider(height=2.8, color=GOLD, opacity=0.48)
        d2 = _v_divider(height=2.8, color=SKY, opacity=0.48)
        row = rtl_row(m1, d1, m2, d2, m3, buff=0.20, aligned_edge=UP)
        g.place_in_body(row, header_mob=hdr, gap=0.34)
        cine(
            self,
            p,
            hdr,
            [(m1, "rise"), (d1, "fade"), (m2, "rise"), (d2, "fade"), (m3, "pop")],
            **_hdr_kw(g, hdr),
        )


class S121aBudgetVotePostponed(ShotScene):
    """Clean boxless date-shift visual: monumental '26' on RIGHT -> arrow -> monumental '29' on LEFT + bottom status."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s121a_budget_vote_postponed.jpg",
            darken=0.56,
            tint=0.44,
            blur=3,
            focus=(0.5, 0.45),
            scrims=(("top", 0.94, 0.46), ("bottom", 0.94, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("تأجّل التصويت إلى الثلاثاء", accent=GOLD, title_size=52)

        d26_num = bignum("26", size=96, color=CORAL, bg=C.BG)
        d26_mo = ar("كانون الأول", size=38, color=CREAM)
        d26_day = ar("السبت", size=38, color=C.TEXT_SOFT)
        d26_meta = rtl_stack(d26_mo, d26_day, buff=0.10, aligned_edge=RIGHT)
        prev_date = rtl_row(d26_num, d26_meta, buff=0.22)

        shift_arrow = icon_badge("arrow-left", GOLD, size=0.76, shape="circle", stroke_width=2.6)

        d29_num = bignum("29", size=96, color=GOLD, bg=C.BG)
        d29_mo = ar("كانون الأول", size=38, color=CREAM)
        d29_day = ar("الثلاثاء", size=38, color=GOLD)
        d29_meta = rtl_stack(d29_mo, d29_day, buff=0.10, aligned_edge=RIGHT)
        next_date = rtl_row(d29_num, d29_meta, buff=0.22)

        dates_row = rtl_row(prev_date, shift_arrow, next_date, buff=0.34)
        status_note = _bottom_strip(
            "تأجيل التصويت بانتظار الحسم البرلماني",
            SKY,
            width=10.8,
            size=38,
        )
        body = rtl_stack(dates_row, status_note, buff=0.56, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.26)
        cine(
            self,
            p,
            hdr,
            [(prev_date, "rise"), (shift_arrow, "pop"), (next_date, "pop"), (status_note, "rise")],
            **_hdr_kw(g, hdr),
        )


class S121bWhoPaysWhoBenefits(ShotScene):
    """Clean boxless 2-column split with strictly single-line bullets + bottom criteria bar."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s121b_who_pays_who_benefits.jpg",
            darken=0.56,
            tint=0.44,
            blur=3,
            focus=(0.5, 0.5),
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.56)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("منو يدفع ومنو يستفيد؟", accent=GOLD, title_size=52)

        r_ttl = fit_arabic_text("منو يدفع؟", max_width=5.25, size=48, color=CORAL, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        r1 = _editorial_line("رسوم الخدمات", CORAL, max_width=5.25, size=38)
        r2 = _editorial_line("كلفة الموازنة", CORAL, max_width=5.25, size=38)
        right_col = rtl_stack(r_ttl, r1, r2, buff=0.28, aligned_edge=RIGHT)

        divider = _v_divider(height=2.6, color=GOLD, opacity=0.48)

        l_ttl = fit_arabic_text("منو يستفيد؟", max_width=5.35, size=48, color=VIOLET, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        l1 = _editorial_line("تشكيلات ومناصب", VIOLET, max_width=5.35, size=38)
        l2 = _editorial_line("المواطن عند التنفيذ", TEAL, max_width=5.35, size=38)
        left_col = rtl_stack(l_ttl, l1, l2, buff=0.28, aligned_edge=RIGHT)

        cols = rtl_row(right_col, divider, left_col, buff=0.30, aligned_edge=UP)
        condition_strip = _bottom_strip(
            "المعيار: الحساب · القانون · الموبايل",
            GOLD,
            width=10.8,
            size=38,
        )
        body = rtl_stack(cols, condition_strip, buff=0.46, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.22)
        cine(
            self,
            p,
            hdr,
            [(right_col, "rise"), (divider, "fade"), (left_col, "rise"), (condition_strip, "pop")],
            **_hdr_kw(g, hdr),
        )


class S122Verdict(ShotScene):
    """Clean 3-column monumental verdict ('القانون' | 'الكلفة' | 'القيادة') separated by crisp vertical hairlines."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s122_final_verdict_no_law.jpg",
            darken=0.54,
            tint=0.48,
            blur=4,
            scrims=(("top", 0.96, 0.54), ("bottom", 0.94, 0.56)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("الحكم بالنتائج لا بالنية", accent=GOLD, title_size=52)

        c1 = _pillar_col("القانون", "بلا نص منشور", CORAL, max_width=3.55, title_size=50)
        c2 = _pillar_col("الكلفة", "بلا ميزانية", GOLD, max_width=3.15, title_size=50)
        c3 = _pillar_col("القيادة", "بلا صلاحيات", VIOLET, max_width=3.55, title_size=50)
        d1 = _v_divider(height=3.0, color=C.BORDER, opacity=0.48)
        d2 = _v_divider(height=3.0, color=C.BORDER, opacity=0.48)
        row = rtl_row(c1, d1, c2, d2, c3, buff=0.22, aligned_edge=UP)
        g.place_in_body(row, header_mob=hdr, gap=0.34)
        cine(
            self,
            p,
            hdr,
            [(c1, "rise"), (d1, "fade"), (c2, "rise"), (d2, "fade"), (c3, "pop")],
            **_hdr_kw(g, hdr),
        )


class S123Year2015(ShotScene):
    """Clean boxless 3-column historical summary (2015 | 11,000 | 9 سنين) + full-width 2015-2024 gap bar."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s123_year_2015_warning.jpg",
            darken=0.56,
            tint=0.44,
            blur=3,
            focus=(0.5, 0.45),
            scrims=(("top", 0.90, 0.46), ("bottom", 0.94, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("سابقة دمج العلوم", accent=CORAL, title_size=54)

        def _hist_col(num_str: str, label: str, col: str, *, max_w: float = 3.4, is_num: bool = True) -> Group:
            rule = _accent_rule(width=1.4, color=col)
            pri = (
                bignum(num_str, size=72, color=col, bg=C.BG)
                if is_num
                else fit_arabic_text(num_str, max_width=max_w, size=54, color=col, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
            )
            lbl = fit_arabic_text(label, max_width=max_w, size=38, color=CREAM, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
            return rtl_stack(rule, pri, lbl, buff=0.18, aligned_edge=RIGHT)

        c1 = _hist_col(SCIENCE_MERGER_YEAR_AR, "دمج العلوم", CORAL, max_w=2.95, is_num=True)
        c2 = _hist_col(RESEARCH_AUTHORITY_STAFF_2015_AR, "موظف تحولوا", GOLD, max_w=3.50, is_num=True)
        c3 = _hist_col(SCIENCE_NO_LAW_YEARS_AR, "بلا غطاء قانوني", CORAL, max_w=4.15, is_num=False)
        d1 = _v_divider(height=2.2, color=C.BORDER, opacity=0.48)
        d2 = _v_divider(height=2.2, color=C.BORDER, opacity=0.48)
        row = rtl_row(c1, d1, c2, d2, c3, buff=0.16, aligned_edge=UP)

        gap_bar = progress_bar_rtl(
            "فجوة بلا قانون",
            1.0,
            value_text="2015 – 2024",
            color=CORAL,
            width=10.8,
            height=0.26,
            label_size=38,
        )
        body = rtl_stack(row, gap_bar, buff=0.48, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.22)
        cine(
            self,
            p,
            hdr,
            [(c1, "pop"), (d1, "fade"), (c2, "pop"), (d2, "fade"), (c3, "pop"), (gap_bar, "rise")],
            **_hdr_kw(g, hdr),
        )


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
    YOUTUBE_ENDSCREEN_SAFE_ZONES and strictly inside SMPTE 80% X bounds) with clean boxless CTA."""

    ENDSCREEN_ZONES = YOUTUBE_ENDSCREEN_SAFE_ZONES
    MIN_ACTIVE_DURATION = 6.0
    RETIRED_OVERLAY_PHOTO = "pexels_744461.jpg"

    def build(self):
        p = CH11_PLATES.plate(
            "s124_end_bridge_science_story.jpg",
            darken=0.48,
            tint=0.44,
            scrims=(("top", 0.94, 0.54), ("bottom", 0.88, 0.48)),
            z_index=-10,
        )

        promise_main = fit_width(big("نختبر المعاملة من الموبايل، گدامكم", size=52, color=CREAM), 9.4)
        promise_main.to_edge(UP, buff=0.76)
        promise_main.align_to([5.69, 0, 0], RIGHT)
        clamp_safe(promise_main)

        r_bar = Rectangle(width=0.08, height=0.58, fill_color=TEAL, fill_opacity=0.96, stroke_width=0)
        r_txt = fit_arabic_text("اختبار عملي", max_width=4.0, size=44, color=TEAL, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        right_plaque = rtl_row(r_bar, r_txt, buff=0.20)

        l_bar = Rectangle(width=0.08, height=0.58, fill_color=GOLD, fill_opacity=0.96, stroke_width=0)
        l_txt = fit_arabic_text("اشتركوا", max_width=3.6, size=44, color=GOLD, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        left_plaque = rtl_row(l_bar, l_txt, buff=0.20)

        bridge_arrow = icon_badge("arrow-left", GOLD, size=0.72, shape="circle")
        plaques_row = rtl_row(right_plaque, bridge_arrow, left_plaque, buff=0.48)
        fit_width(plaques_row, HEADLINE_MAX_WIDTH)
        plaques_row.next_to(promise_main, DOWN, buff=0.48)
        plaques_row.align_to([5.69, 0, 0], RIGHT)
        clamp_safe(plaques_row)

        sep = _h_divider(width=9.2, color=TEAL, opacity=0.45)
        sep.next_to(plaques_row, DOWN, buff=0.38)
        sep.align_to([5.69, 0, 0], RIGHT)

        promise_sub = fit_width(big("ملف بوابة أور وعراق باس خطوة بخطوة", size=38, color=C.TEAL_LIGHT), 9.2)
        promise_sub.next_to(sep, DOWN, buff=0.24)
        promise_sub.align_to([5.69, 0, 0], RIGHT)
        clamp_safe(promise_sub)

        promise_group = Group(promise_main, Group(sep, promise_sub))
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
