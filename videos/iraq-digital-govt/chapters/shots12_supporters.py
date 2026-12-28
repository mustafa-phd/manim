"""Chapter 12 (S93–S101, supporters' argument, e-signature history & unsettled powers) — Ground-up boxless RTL rebuild.

Eliminates random 3-photo stock collages and repetitive card boxes in favor of clean
boxless architectural splits, commanding 2:3 portraits, full-width timeline bars, and
crisp vertical/horizontal hairline dividers within strict 10% margins (`SAFE_X = 5.69`, `y >= -2.55`).
"""
from __future__ import annotations

from functools import partial

from episode_facts import ESIGN_LAW_GAP_YEARS_AR, ESIGN_LAW_SPAN_AR
from manim import DOWN, RIGHT, UP, Group

from chapters._helpers import (
    CH11_PLATES,
    ar,
    ar_paragraph,
    cine_linear_hud as cine,
    framed_portrait_clean,
    progress_bar_rtl,
    rtl_grid,
    rtl_row,
    rtl_stack,
)
from components import ShotScene
from components.arabic import ar_numeric_expr
from components.badges import bignum, fit_arabic_text
from components.shot_helpers import _hdr_kw, play_rehook_beat as _play_rehook_beat
from components.tokens import C
from pipeline.common import CORAL, GOLD, SKY, TEAL, VIOLET

CREAM = C.CREAM

play_rehook_beat = partial(
    _play_rehook_beat,
    cue_key="s97.thirteen_years",
    text="13 سنة انتظار بلا تعليمات",
    accent=GOLD,
    icon_name="clock-history",
    bottom_buff=1.55,
)


from chapters.shots11_data import (
    _accent_rule,
    _bottom_strip,
    _editorial_line,
    _pillar_col,
    _v_divider,
)


def _prose_col(
    title: str,
    body: str,
    accent: str,
    *,
    max_width: float = 5.1,
    title_size: int = 48,
    body_size: int = 38,
) -> Group:
    rule = _accent_rule(width=1.6, color=accent)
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
    para = ar_paragraph(body, max_width=max_width, size=body_size, color=CREAM)
    return rtl_stack(rule, ttl, para, buff=0.24, aligned_edge=RIGHT)


# ================================================================ chapter 12
class S93ScatteredFields(ShotScene):
    """Clean 3-pillar architectural diagram ('التحول' | 'الذكاء' | 'الأمن') converging to PMO 2025 bottom line."""

    RETIRED_LEGACY_PLATES = (
        "s93_digital_transform_hub.jpg",
        "ch08_10/robot_gripper_helium7.jpg",
        "ch08_10/ethernet_fix2.jpg",
    )

    def construct(self):
        p = CH11_PLATES.plate(
            "baghdad_view_crop.jpg",
            darken=0.36,
            tint=0.44,
            focus=(0.5, 0.72),
            zoom=1.4,
            scrims=(("top", 0.90, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("حجة المؤيدين: ملفات مبعثرة", accent=GOLD, title_size=50)

        p1 = _pillar_col("التحول", "المنصات", TEAL, max_width=3.30, title_size=50)
        p2 = _pillar_col("الذكاء", "البيانات", VIOLET, max_width=3.30, title_size=50)
        p3 = _pillar_col("الأمن", "الحماية", SKY, max_width=3.30, title_size=50)
        d1 = _v_divider(height=2.1, color=C.BORDER, opacity=0.48)
        d2 = _v_divider(height=2.1, color=C.BORDER, opacity=0.48)
        pillars = rtl_row(p1, d1, p2, d2, p3, buff=0.34, aligned_edge=UP)

        bottom = _bottom_strip(
            "تشكيلات مكتب رئيس الوزراء — 2025",
            GOLD,
            width=10.8,
            size=38,
        )
        body = rtl_stack(pillars, bottom, buff=0.58, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.28)
        cine(
            self,
            p,
            hdr,
            [(p1, "rise"), (d1, "fade"), (p2, "rise"), (d2, "fade"), (p3, "rise"), (bottom, "pop")],
            **_hdr_kw(g, hdr),
        )


class S93bAhmedKazem(ShotScene):
    """Commanding 2:3 portrait of Ahmed Kazem on RIGHT beside clean boxless editorial quote on LEFT."""

    def construct(self):
        p = CH11_PLATES.plate(
            "ch05_07/newspapers.jpg",
            darken=0.54,
            tint=0.42,
            blur=4,
            focus=(0.5, 0.5),
            scrims=(("top", 0.90, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("صوت المؤيدين", accent=TEAL, title_size=54)

        portrait = framed_portrait_clean(
            "أحمد كاظم.png",
            width=2.64,
            height=3.96,
            border=TEAL,
            border_width=10,
            focus=(0.5, 0.22),
        )
        caption = ar("أحمد كاظم", size=38, color=TEAL)
        speaker = Group(portrait, caption).arrange(DOWN, buff=0.12)

        divider = _v_divider(height=3.8, color=TEAL, opacity=0.48)
        role_title = fit_arabic_text(
            "أحمد كاظم",
            max_width=6.8,
            size=48,
            color=TEAL,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        role_sub = fit_arabic_text(
            "خبير تحول رقمي",
            max_width=6.8,
            size=38,
            color=C.TEXT_SOFT,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        pt1 = _editorial_line("فرصة لتنظيم الملف", TEAL, max_width=6.8, size=40)
        pt2 = _editorial_line("بشرط صلاحيات واضحة", GOLD, max_width=6.8, size=40)
        text_col = rtl_stack(role_title, role_sub, pt1, pt2, buff=0.34, aligned_edge=RIGHT)
        left_block = rtl_row(divider, text_col, buff=0.42)

        g.speaker_split(speaker, left_block, buff=0.44, header_mob=hdr, gap=0.12)
        cine(
            self,
            p,
            hdr,
            [(portrait, "grow"), (caption, "rise"), (divider, "fade"), (role_title, "rise"), (role_sub, "rise"), (pt1, "rise"), (pt2, "pop")],
            **_hdr_kw(g, hdr),
        )


class S94NoMinisterNoBudget(ShotScene):
    """Bold 3-column boxless typographic split ('بلا وزير' | 'بلا ميزانية' | 'يصعب الربط') over institutional Baghdad."""

    RETIRED_LEGACY_PLATES = (
        "s94_cabinet_table_chair.jpg",
        "iraqi_dinar_bundles_s101.jpg",
        "cables.jpg",
    )

    def construct(self):
        p = CH11_PLATES.plate(
            "s94_no_minister_no_budget.jpg",
            darken=0.34,
            tint=0.46,
            focus=(0.5, 0.36),
            zoom=1.20,
            blur=3,
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("توزيع يشتت المسؤولية", accent=CORAL, title_size=52)

        c1 = _pillar_col("بلا وزير", "بلا تمثيل", SKY, max_width=3.35, title_size=50)
        c2 = _pillar_col("بلا ميزانية", "بلا تمويل", GOLD, max_width=3.35, title_size=50)
        c3 = _pillar_col("يصعب الربط", "بلا تكامل", CORAL, max_width=3.45, title_size=50)
        d1 = _v_divider(height=3.0, color=C.BORDER, opacity=0.48)
        d2 = _v_divider(height=3.0, color=C.BORDER, opacity=0.48)
        row = rtl_row(c1, d1, c2, d2, c3, buff=0.30, aligned_edge=UP)
        g.place_in_body(row, header_mob=hdr, gap=0.34)
        cine(
            self,
            p,
            hdr,
            [(c1, "rise"), (d1, "fade"), (c2, "rise"), (d2, "fade"), (c3, "pop")],
            **_hdr_kw(g, hdr),
        )


class S95MinisterSolved(ShotScene):
    """Commanding 2:3 minister portrait on RIGHT paired with restrained boxless editorial status lines on LEFT."""

    def construct(self):
        p = CH11_PLATES.bleed(
            "pexels_3778622.jpg",
            side="left",
            frac=0.44,
            darken=0.52,
            tint=0.44,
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
        minister = Group(minister_portrait, minister_caption).arrange(DOWN, buff=0.12)

        divider = _v_divider(height=3.8, color=GOLD, opacity=0.48)
        s1 = _editorial_line("صار إلها وزير يمثلها", TEAL, max_width=6.8, size=40, color=TEAL)
        s2 = _editorial_line("بلا قانون خاص منشور", GOLD, max_width=6.8, size=40, color=CREAM)
        s3 = _editorial_line("بلا ميزانية مستقلة", CORAL, max_width=6.8, size=40, color=CORAL)
        status_col = rtl_stack(s1, s2, s3, buff=0.48, aligned_edge=RIGHT)
        left_block = rtl_row(divider, status_col, buff=0.42)

        g.speaker_split(minister, left_block, buff=0.44, header_mob=hdr, gap=0.12)
        cine(
            self,
            p,
            hdr,
            [(minister_portrait, "grow"), (minister_caption, "rise"), (divider, "fade"), (s1, "rise"), (s2, "rise"), (s3, "pop")],
            **_hdr_kw(g, hdr),
        )


class S96DedicatedMinistry(ShotScene):
    """Clean boxless 2-column split ('ربط البيانات' on RIGHT | 'التشريعات' on LEFT) with crisp vertical divider."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s96_dedicated_ministry_case.jpg",
            darken=0.54,
            tint=0.44,
            focus=(0.5, 0.34),
            zoom=1.25,
            scrims=(("top", 0.94, 0.50), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("ليش وزارة متفرغة؟", accent=GOLD, title_size=52)

        right_col = _prose_col(
            "ربط البيانات",
            "فرض التكامل وتوحيد المنصات بين الوزارات",
            TEAL,
            max_width=5.0,
            title_size=48,
            body_size=38,
        )
        divider = _v_divider(height=3.4, color=GOLD, opacity=0.48)
        left_col = _prose_col(
            "التشريعات",
            "تحديث القوانين المتأخرة وحسم الأطر",
            VIOLET,
            max_width=5.0,
            title_size=48,
            body_size=38,
        )
        cols = rtl_row(right_col, divider, left_col, buff=0.48, aligned_edge=UP)
        g.place_in_body(cols, header_mob=hdr, gap=0.28)
        cine(
            self,
            p,
            hdr,
            [(right_col, "rise"), (divider, "fade"), (left_col, "rise")],
            **_hdr_kw(g, hdr),
        )


class S97SignatureLaw2012(ShotScene):
    """Full-width 80% layout: monumental '13 سنة' hero stat on RIGHT + full-span 2012 -> 2025 timeline bar."""

    def construct(self):
        p = CH11_PLATES.plate(
            "signing.jpg",
            darken=0.56,
            tint=0.44,
            blur=5,
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("قانون نام سنين", accent=GOLD, title_size=52)

        gap_num, gap_unit = ESIGN_LAW_GAP_YEARS_AR.split(" ", 1)
        hero_num = bignum(gap_num, size=112, color=GOLD, bg=C.BG)
        hero_unit = ar(gap_unit, size=46, color=CREAM)
        hero_top = rtl_row(hero_num, hero_unit, buff=0.22, aligned_edge=DOWN)
        hero_sub = ar("قانون بلا تعليمات", size=38, color=C.TEXT_SOFT)
        right_hero = rtl_stack(hero_top, hero_sub, buff=0.14, aligned_edge=RIGHT)

        divider = _v_divider(height=1.9, color=GOLD, opacity=0.48)
        note_col = _prose_col(
            "التوقيع الإلكتروني",
            "أُقر عام 2012 وبقي معلّقاً بلا تعليمات تنفيذية",
            CORAL,
            max_width=5.6,
            title_size=42,
            body_size=38,
        )
        top_split = rtl_row(right_hero, divider, note_col, buff=0.40)

        bar = progress_bar_rtl(
            "فترة الانتظار",
            1.0,
            value_text=ar_numeric_expr(ESIGN_LAW_SPAN_AR),
            color=CORAL,
            width=10.8,
            height=0.24,
            label_size=38,
        )
        body = rtl_stack(top_split, bar, buff=0.30, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.14)
        cine(
            self,
            p,
            hdr,
            [(right_hero, "pop"), (divider, "fade"), (note_col, "rise"), (bar, "rise")],
            **_hdr_kw(g, hdr),
        )
        play_rehook_beat(self, cue_key="s97.thirteen_years")


class S98Instructions2025(ShotScene):
    """Clean boxless 2-column split (MoC issued 1/2025 vs absent new ministry) over Baghdad architecture."""

    RETIRED_LEGACY_PLATES = ("s98_esignature_instructions_2025.jpg",)

    def construct(self):
        p = CH11_PLATES.plate(
            "ch08_10/baghdad_arches_fix2.jpg",
            darken=0.56,
            tint=0.44,
            blur=3,
            scrims=(("top", 0.90, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("منو أصدر التعليمات؟", accent=TEAL, title_size=54)

        right_col = _prose_col(
            "الاتصالات",
            "أصدرت تعليمات 1 / 2025 بالوقائع في أيار",
            TEAL,
            max_width=5.1,
            title_size=48,
            body_size=38,
        )
        divider = _v_divider(height=3.4, color=TEAL, opacity=0.48)
        left_col = _prose_col(
            "الوزارة",
            "ما چانت موجودة أصلا — الإصدار سبق تأسيسها",
            CORAL,
            max_width=5.1,
            title_size=48,
            body_size=38,
        )
        cols = rtl_row(right_col, divider, left_col, buff=0.46, aligned_edge=UP)
        g.place_in_body(cols, header_mob=hdr, gap=0.28)
        cine(
            self,
            p,
            hdr,
            [(right_col, "pop"), (divider, "fade"), (left_col, "rise")],
            **_hdr_kw(g, hdr),
        )


class S99MarketActivation(ShotScene):
    """Clean boxless 2-column split ('التشريع' on RIGHT | 'السوق؟' on LEFT) over Baghdad skyline."""

    RETIRED_LEGACY_PLATES = ("s99_market_esignature_activation.jpg",)

    def construct(self):
        p = CH11_PLATES.plate(
            "baghdad_skyline.jpg",
            darken=0.56,
            tint=0.44,
            blur=3,
            scrims=(("top", 0.92, 0.46), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("التشريع وحده ما يكفي", accent=GOLD, title_size=50)

        right_col = _prose_col(
            "التشريع",
            "قانون التوقيع موجود والتعليمات نُشرت 2025",
            TEAL,
            max_width=5.1,
            title_size=48,
            body_size=38,
        )
        divider = _v_divider(height=3.4, color=GOLD, opacity=0.48)
        left_col = _prose_col(
            "السوق؟",
            "الاستخدام غير معلوم والمعيار بالتطبيق",
            CORAL,
            max_width=5.1,
            title_size=48,
            body_size=38,
        )
        cols = rtl_row(right_col, divider, left_col, buff=0.46, aligned_edge=UP)
        g.place_in_body(cols, header_mob=hdr, gap=0.28)
        cine(
            self,
            p,
            hdr,
            [(right_col, "rise"), (divider, "fade"), (left_col, "pop")],
            **_hdr_kw(g, hdr),
        )


class S100CompetitorNotUnifier(ShotScene):
    """Clean 3-column architectural split (MoC | CMC | CBI) + clean boxless bottom takeaway."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s100_competitor_not_unifier.jpg",
            darken=0.54,
            tint=0.46,
            zoom=1.35,
            focus=(0.5, 0.54),
            scrims=(("top", 0.92, 0.48), ("bottom", 0.94, 0.56)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("إذا وحّد… ما نافس", accent=GOLD, title_size=54)

        c1 = _pillar_col("الاتصالات", "البنية التحتية", SKY, max_width=3.30, title_size=48)
        c2 = _pillar_col("الإعلام", "التنظيم", VIOLET, max_width=3.20, title_size=48)
        c3 = _pillar_col("المركزي", "المدفوعات", TEAL, max_width=3.30, title_size=48)
        d1 = _v_divider(height=2.2, color=C.BORDER, opacity=0.48)
        d2 = _v_divider(height=2.2, color=C.BORDER, opacity=0.48)
        row = rtl_row(c1, d1, c2, d2, c3, buff=0.34, aligned_edge=UP)

        verdict = _bottom_strip(
            "منافسة الجهات القائمة تضعف الحجة",
            GOLD,
            width=10.8,
            size=38,
        )
        body = rtl_stack(row, verdict, buff=0.56, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.26)
        cine(
            self,
            p,
            hdr,
            [(c1, "rise"), (d1, "fade"), (c2, "rise"), (d2, "fade"), (c3, "rise"), (verdict, "pop")],
            **_hdr_kw(g, hdr),
        )


class S101PowersUnsettled(ShotScene):
    """Clean 3-column institutional split ('الاتصالات' | 'المركزي' | 'المسودة') over Al-Qishla Baghdad."""

    RETIRED_LEGACY_PLATES = (
        "s101_powers_unsettled_triad.jpg",
        "telecom_mast_sunset.jpg",
        "pexels_7968067.jpg",
    )

    def construct(self):
        p = CH11_PLATES.plate(
            "s101_central_bank_monetary.jpg",
            darken=0.56,
            tint=0.44,
            blur=3,
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("الصلاحيات مو محسومة", accent=CORAL, title_size=54)

        c1 = _pillar_col("الاتصالات", "الشبكات", SKY, max_width=3.30, title_size=50)
        c2 = _pillar_col("المركزي", "المدفوعات", TEAL, max_width=3.30, title_size=50)
        c3 = _pillar_col("المسودة", "غير منشورة", CORAL, max_width=3.30, title_size=50)
        d1 = _v_divider(height=3.0, color=C.BORDER, opacity=0.48)
        d2 = _v_divider(height=3.0, color=C.BORDER, opacity=0.48)
        row = rtl_row(c1, d1, c2, d2, c3, buff=0.34, aligned_edge=UP)
        g.place_in_body(row, header_mob=hdr, gap=0.34)
        cine(
            self,
            p,
            hdr,
            [(c1, "rise"), (d1, "fade"), (c2, "rise"), (d2, "fade"), (c3, "pop")],
            **_hdr_kw(g, hdr),
        )
