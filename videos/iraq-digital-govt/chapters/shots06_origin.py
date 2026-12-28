"""Chapter 06 (S37-S44) — origin timeline, study audit, two accounts, and minister CV.

Ground-up studio RTL rebuild using Wave 25B `RTLGrid`, `timeline_nodes_rtl`,
`glass_card`, `comparison_columns`, `bar_chart_rtl`, `kpi_badge`, and uniform
bordered portraits (`framed_portrait_clean` / `portrait_pair_uniform`).
"""
from __future__ import annotations

from manim import DOWN, RIGHT, UP, Group

from chapters._helpers import (
    CH05_PLATES,
    bar_chart_rtl,
    comparison_columns,
    equalize_card_heights,
    framed_portrait_clean,
    glass_card,
    kpi_badge,
    portrait_pair_uniform,
    rtl_grid,
    rtl_row,
    rtl_stack,
    timeline_nodes_rtl,
)
from chapters._helpers import (
    cine_cued_hud as cine,
)
from chapters._helpers import (
    play_pill_rehook as _play_rehook_beat,
)
from components import ShotScene
from pipeline.common import CORAL, GOLD, SKY, TEAL, VIOLET

# ------------------------------------------------------------------ S37


class S37Timeline(ShotScene):
    """RTL horizontal 4-milestone origin timeline inside SMPTE & mobile caption bounds."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s37_ministry_origin_timeline.jpg",
            focus=(0.5, 0.45),
            darken=0.46,
            tint=0.30,
            warm=0.04,
            sat=0.80,
            blur=2.8,
            scrims=(("top", 0.88, 0.50), ("bottom", 0.84, 0.46)),
            glow=(0.5, 0.72, (255, 170, 70), 30),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "مسار تأسيس الوزارة",
            kicker="التسلسل الزمني المنقول",
            accent=GOLD,
            title_size=46,
        )

        tl = timeline_nodes_rtl(
            [
                ("أيار 2025", "نقاش الوزارة (تقديراً)", GOLD),
                ("أيلول 2025", "نهاية المستشارية", TEAL),
                ("حزيران 2026", "دراسة الجدوى", SKY),
                ("تشرين 2026", "تصويت البرلمان", CORAL),
            ],
            orientation="horizontal",
            accent=GOLD,
            width=10.6,
            label_size=38,
            tag_size=38,
        )
        grid.place_in_body(tl, header_mob=hdr, gap=0.30)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s37.road"),
                (tl.rail, "create", "s37.road"),
                (tl.nodes[0], "grow", "s37.apr"),
                (tl.labels[0], "up", "s37.apr"),
                (tl.nodes[1], "grow", "s37.sep"),
                (tl.labels[1], "up", "s37.sep"),
                (tl.nodes[2], "grow", "s37.jun"),
                (tl.labels[2], "up", "s37.jun"),
                (tl.nodes[3], "grow", "s37.oct"),
                (tl.labels[3], "up", "s37.oct"),
            ],
        )


# ------------------------------------------------------------------ S38


class S38Overlap(ShotScene):
    """Overlap audit: 4-5 months intersection between adviser term and ministry talks."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "planning_desk.jpg",
            focus=(0.5, 0.45),
            darken=0.46,
            tint=0.34,
            sat=0.70,
            blur=3.4,
            scrims=(("top", 0.86, 0.48), ("bottom", 0.88, 0.50)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "تداخل المستشارية مع النقاش",
            kicker="تقاطع المدد الزمنية",
            accent=GOLD,
            title_size=42,
        )

        tracks = bar_chart_rtl(
            [
                ("مستشارية الدراجي", 100, "9/2025", TEAL),
                ("نقاش الوزارة (تقديراً)", 75, "5/2025", GOLD),
            ],
            max_value=100.0,
            width=10.4,
            bar_height=0.18,
            row_buff=0.10,
            label_size=38,
        )
        overlap_kpi = kpi_badge(
            "4–5",
            "أشهر تداخل زمني",
            accent=GOLD,
            icon_name="clock-history",
            value_size=42,
            label_size=38,
            width=10.2,
            opacity=0.80,
        )
        body = rtl_stack(tracks, overlap_kpi, buff=0.12, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.14)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s38.adviser"),
                (tracks.rows[0], "right", "s38.adviser"),
                (tracks.rows[1], "right", "s38.idea"),
                (overlap_kpi, "zoom", "s38.badge"),
            ],
        )


# ------------------------------------------------------------------ S39


class S39Study133(ShotScene):
    """Two reported documents: June 2026 feasibility study vs 133-page study (unpublished)."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "ch08_10/paper_stack.jpg",
            focus=(0.42, 0.5),
            darken=0.44,
            tint=0.28,
            flip=True,
            sat=0.86,
            blur=2.6,
            scrims=(
                ("left", 0.90, 0.58),
                ("right", 0.86, 0.56),
                ("top", 0.86, 0.46),
                ("bottom", 0.90, 0.50),
            ),
            glow=(0.72, 0.45, (255, 190, 90), 26),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "وثيقتان بلا نص منشور",
            kicker="ملف الدراسة والجدوى",
            accent=GOLD,
            title_size=44,
        )

        cols = comparison_columns(
            "دراسة الجدوى · 2026",
            "دراسة 133 صفحة",
            right_items=[
                "حزيران بحكومة الزيدي",
                "أوصت بجهة متخصصة",
            ],
            left_items=[
                "بلا وثيقة منشورة",
                "النشر طريق التحقق",
            ],
            right_accent=TEAL,
            left_accent=GOLD,
            right_icon="file-earmark-text-fill",
            left_icon="journal-text",
            col_width=5.30,
            min_height=2.1,
            height_budget=3.0,
            buff=0.34,
            opacity=0.80,
        )
        grid.place_in_body(cols, header_mob=hdr, gap=0.20)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s39.feasibility"),
                (cols.right_col, "right", "s39.feasibility"),
                (cols.left_col, "zoom", "s39.hero"),
            ],
        )


# ------------------------------------------------------------------ S40


class S40TwoStories(ShotScene):
    """Visual parity: uniform-dimension portraits + twin translucent account cards."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "greenzone.jpg",
            focus=(0.5, 0.5),
            darken=0.48,
            tint=0.30,
            sat=0.95,
            scrims=(("bottom", 0.88, 0.50), ("top", 0.84, 0.46)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "روايتان لولادة الوزارة",
            kicker="التصريحات المتقابلة",
            accent=GOLD,
            title_size=46,
        )

        darraji_p, tamimi_p = portrait_pair_uniform(
            ["darraji", "tamimi"],
            width=1.35,
            height=1.45,
            border=GOLD,
            border_width=10,
        )
        right_card = glass_card(
            "محمد الدراجي",
            body="قرار اقتصادي بدأ قبل سنة ونصف.",
            accent=TEAL,
            width=5.25,
            min_height=1.45,
            height_budget=2.00,
            title_size=38,
            body_size=38,
            opacity=0.84,
            accent_bar="right",
            content_align="top",
        )
        left_card = glass_card(
            "رياض التميمي",
            body="راحت لكتلة خدمات (واع).",
            accent=VIOLET,
            width=5.25,
            min_height=1.45,
            height_budget=2.00,
            title_size=38,
            body_size=38,
            opacity=0.84,
            accent_bar="right",
            content_align="top",
        )
        equalize_card_heights([right_card, left_card])
        # Uniform portrait sits cleanly centered above each wide quote card
        # so both portraits share identical dimensions and quotes never cramp.
        darraji_p.next_to(right_card, UP, buff=0.10)
        tamimi_p.next_to(left_card, UP, buff=0.10)
        right_col = Group(darraji_p, right_card)
        left_col = Group(tamimi_p, left_card)
        grid.columns(right_col, left_col, buff=0.55, header_mob=hdr, gap=0.14, aligned_edge=DOWN)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s40.vs"),
                (darraji_p, "right", "s40.darraji"),
                (right_card, "up", "s40.right_words"),
                (tamimi_p, "grow", "s40.left_words"),
                (left_card, "up", "s40.left_words"),
            ],
        )


# ------------------------------------------------------------------ S41


class S41BothExplain(ShotScene):
    """Both accounts can coexist: preparation + political allocation leave question open."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "ch02_04/boardroom.jpg",
            crop=(0.18, 0.26, 0.82, 0.96),
            focus=(0.5, 0.62),
            darken=0.46,
            tint=0.30,
            sat=0.60,
            scrims=(
                ("top", 0.84, 0.46),
                ("bottom", 0.86, 0.48),
                ("left", 0.64, 0.46),
                ("right", 0.64, 0.46),
            ),
            glow=(0.5, 0.58, (255, 190, 90), 36),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الروايتان يمكن أن تجتمعا",
            kicker="سؤال التخصيص يبقى مفتوحاً",
            accent=GOLD,
            title_size=44,
        )

        cols = comparison_columns(
            "التحضير المسبق",
            "التخصيص السياسي",
            right_items=[
                "دراسة مسبقة",
                "تفرض النشر",
            ],
            left_items=[
                "تحالف خدمات",
                "سؤال مفتوح",
            ],
            right_accent=TEAL,
            left_accent=GOLD,
            right_icon="file-earmark-check-fill",
            left_icon="people-fill",
            col_width=5.35,
            min_height=1.6,
            height_budget=2.4,
            buff=0.30,
            opacity=0.80,
        )
        grid.place_in_body(cols, header_mob=hdr, gap=0.18)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s41.verdict"),
                (cols.right_col, "right", "s41.right"),
                (cols.left_col, "up", "s41.left"),
            ],
        )
        _play_rehook_beat(
            self,
            "rehook.ch06_budget_stakes",
            "بس قبل لا نحكم على ولادة الوزارة",
            word_timestamps=None,
        )


# ------------------------------------------------------------------ S42


class S42VoteFirstMinister(ShotScene):
    """Parliament vote on 15 Oct 2026 naming Mohammed al-Darraji as first minister."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "seats.jpg",
            focus=(0.5, 0.38),
            darken=0.46,
            tint=0.34,
            sat=0.48,
            scrims=(("top", 0.84, 0.48), ("bottom", 0.86, 0.48)),
            glow=(0.5, 0.45, (240, 180, 41), 36),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "محمد الدراجي أول وزير",
            kicker="تصويت البرلمان العراقي",
            accent=GOLD,
            title_size=44,
        )

        portrait = framed_portrait_clean(
            "darraji",
            width=2.35,
            height=2.95,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.24),
        )
        card = glass_card(
            "جلسة 15 تشرين الأول 2026",
            bullets=[
                "نال الثقة لقيادة الوزارة",
                "وزير الاقتصاد الرقمي والحوكمة",
            ],
            accent=GOLD,
            icon_name="bank",
            width=7.5,
            min_height=2.4,
            height_budget=3.4,
            title_size=38,
            body_size=38,
            opacity=0.80,
            accent_bar="right",
        )
        grid.split(portrait, card, buff=0.52, header_mob=hdr, gap=0.22)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s42.vote"),
                (portrait, "right", "s42.minister"),
                (card, "up", "s42.box"),
            ],
        )


# ------------------------------------------------------------------ S43


class S43CvMinistries(ShotScene):
    """Minister portrait paired with vertical three-station RTL CV timeline."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "baghdad_medical.jpg",
            focus=(0.5, 0.45),
            darken=0.48,
            tint=0.36,
            sat=0.80,
            blur=2.4,
            scrims=(
                ("left", 0.84, 0.56),
                ("bottom", 0.84, 0.46),
                ("top", 0.82, 0.44),
            ),
            glow=(0.78, 0.42, (240, 180, 41), 34),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "سيرة محمد الدراجي",
            kicker="الخلفية الأكاديمية والوزارية",
            accent=GOLD,
            title_size=44,
        )

        portrait = framed_portrait_clean(
            "darraji",
            width=2.40,
            height=2.95,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.24),
        )
        cv_tl = timeline_nodes_rtl(
            [
                ("2001", "ماجستير تقنية المعلومات · لندن", TEAL),
                ("2010–2014", "وزير الإعمار والإسكان", GOLD),
                ("2015–2016", "وزير الصناعة (استقال)", CORAL),
            ],
            orientation="vertical",
            accent=GOLD,
            max_item_width=7.4,
            label_size=38,
            tag_size=38,
            buff=0.16,
        )
        grid.split(portrait, cv_tl, buff=0.52, header_mob=hdr, gap=0.20)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s43.name"),
                (portrait, "right", "s43.masters"),
                (cv_tl.rail, "create", "s43.masters"),
                (cv_tl.rows[0], "right", "s43.masters"),
                (cv_tl.rows[1], "right", "s43.reconstruction"),
                (cv_tl.rows[2], "right", "s43.industry"),
            ],
        )


# ------------------------------------------------------------------ S44


class S44CvVerdict(ShotScene):
    """Later institutional posts (Military Industrialization & Adviser) + open question."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "steel.jpg",
            focus=(0.5, 0.42),
            darken=0.74,
            tint=0.14,
            sat=0.92,
            blur=0.0,
            scrims=(
                ("top", 0.56, 0.30),
                ("bottom", 0.60, 0.32),
            ),
            glow=(0.5, 0.30, (240, 180, 41), 22),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "تكفي السيرة لقيادة التحول؟",
            kicker="المناصب اللاحقة والفريق الفني",
            accent=GOLD,
            title_size=40,
        )

        mil_card = glass_card(
            "التصنيع الحربي",
            body="ألغت المحكمة تعيينه بطعن.",
            accent=CORAL,
            icon_name="gear-fill",
            width=4.4,
            min_height=2.0,
            height_budget=3.0,
            title_size=38,
            body_size=38,
            opacity=0.80,
            accent_bar="right",
        )
        adv_card = glass_card(
            "مستشار السوداني",
            body="مستشار فني حتى أيلول.",
            accent=TEAL,
            width=4.0,
            min_height=2.0,
            height_budget=3.0,
            title_size=38,
            body_size=38,
            opacity=0.80,
            accent_bar="right",
        )
        equalize_card_heights([mil_card, adv_card])
        sudani_p = framed_portrait_clean(
            "محمد شياع السوداني.png",
            width=1.85,
            height=float(mil_card.height),
            border=TEAL,
            border_width=10,
            focus=(0.5, 0.22),
        )
        adv_pair = rtl_row(sudani_p, adv_card, buff=0.18)
        top_row = rtl_row(mil_card, adv_pair, buff=0.30)
        grid.place_in_body(top_row, header_mob=hdr, gap=0.16)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s44.digital"),
                (mil_card, "right", "s44.military"),
                (adv_pair, "up", "s44.adviser"),
            ],
        )
