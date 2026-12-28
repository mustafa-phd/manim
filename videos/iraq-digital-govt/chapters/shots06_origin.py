"""Chapter 06 (S37-S44) — origin timeline, study audit, two accounts, and minister CV.

Ground-up studio RTL rebuild using Wave 25B `RTLGrid`, `timeline_nodes_rtl`,
`glass_card`, `comparison_columns`, `bar_chart_rtl`, `kpi_badge`, and uniform
bordered portraits (`framed_portrait_clean` / `portrait_pair_uniform`).
"""
from __future__ import annotations

from episode_facts import FEASIBILITY_STUDY_PAGES_AR
from manim import DOWN, RIGHT

from chapters._helpers import (
    CH05_PLATES,
    bar_chart_rtl,
    equalize_card_heights,
    framed_portrait_clean,
    glass_card,
    icon_label_block,
    kpi_badge,
    portrait_card_rtl,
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
from components.cards import card_row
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
            accent=GOLD,
            title_size=46,
        )

        tl = timeline_nodes_rtl(
            [
                ("أيار 2025", "نقاش الوزارة", GOLD),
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
            "تداخل زمني",
            unit="أشهر",
            accent=GOLD,
            icon_name="clock-history",
            value_size=44,
            label_size=38,
            width=6.8,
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
            accent=GOLD,
            title_size=44,
        )

        r_col = glass_card(
            "دراسة 2026",
            bullets=[
                "جدوى بحكومة الزيدي",
                "جهة متخصصة",
            ],
            accent=TEAL,
            icon_name="file-earmark-text-fill",
            width=5.45,
            min_height=2.0,
            height_budget=2.8,
            title_size=38,
            body_size=38,
            opacity=0.80,
            accent_bar="right",
            content_align="top",
        )
        l_col = glass_card(
            FEASIBILITY_STUDY_PAGES_AR,
            bullets=[
                "دراسة بلا نص منشور",
                "النشر للتحقق",
            ],
            accent=GOLD,
            icon_name="journal-text",
            width=5.45,
            min_height=2.0,
            height_budget=2.8,
            title_size=38,
            body_size=38,
            opacity=0.80,
            accent_bar="right",
            content_align="top",
        )
        cols = card_row([r_col, l_col], buff=0.20)
        grid.place_in_body(cols, header_mob=hdr, gap=0.16)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s39.feasibility"),
                (r_col, "right", "s39.feasibility"),
                (l_col, "zoom", "s39.hero"),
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
            accent=GOLD,
            title_size=42,
        )

        darraji_p, tamimi_p = portrait_pair_uniform(
            ["darraji", "tamimi"],
            width=2.56,
            height=3.84,
            border=GOLD,
            border_width=10,
        )
        right_name = icon_label_block(
            "محمد الدراجي",
            accent=TEAL,
            icon_name="person-badge-fill",
            max_width=5.40,
            title_size=38,
        )
        left_name = icon_label_block(
            "رياض التميمي",
            accent=VIOLET,
            icon_name="person-badge-fill",
            max_width=5.40,
            title_size=38,
        )
        right_card = glass_card(
            "الأولى",
            body="بدأ قبل سنة ونصف.",
            accent=TEAL,
            width=2.75,
            min_height=3.84,
            height_budget=3.84,
            title_size=38,
            body_size=38,
            opacity=0.84,
            accent_bar="right",
            content_align="center",
        )
        left_card = glass_card(
            "الثانية",
            body="راحت لكتلة خدمات.",
            accent=VIOLET,
            width=2.75,
            min_height=3.84,
            height_budget=3.84,
            title_size=38,
            body_size=38,
            opacity=0.84,
            accent_bar="right",
            content_align="center",
        )
        equalize_card_heights([right_card, left_card])
        # Commanding identical 2:3 portraits paired with 1-line speaker headings
        right_pair = rtl_row(darraji_p, right_card, buff=0.14)
        left_pair = rtl_row(tamimi_p, left_card, buff=0.14)
        right_col = rtl_stack(right_name, right_pair, buff=0.12, aligned_edge=RIGHT)
        left_col = rtl_stack(left_name, left_pair, buff=0.12, aligned_edge=RIGHT)
        grid.columns(right_col, left_col, buff=0.22, header_mob=hdr, gap=0.10, aligned_edge=DOWN)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s40.vs"),
                (right_name, "right", "s40.darraji"),
                (darraji_p, "right", "s40.darraji"),
                (right_card, "up", "s40.right_words"),
                (left_name, "grow", "s40.left_words"),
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
            accent=GOLD,
            title_size=44,
        )

        r_col = glass_card(
            "تحضير مسبق",
            bullets=[
                "دراسة مسبقة",
                "تفرض النشر",
            ],
            accent=TEAL,
            icon_name="file-earmark-check-fill",
            width=5.45,
            min_height=1.6,
            height_budget=2.4,
            title_size=38,
            body_size=38,
            opacity=0.80,
            accent_bar="right",
            content_align="top",
        )
        l_col = glass_card(
            "حصة سياسية",
            bullets=[
                "تحالف خدمات",
                "سؤال مفتوح",
            ],
            accent=GOLD,
            icon_name="people-fill",
            width=5.45,
            min_height=1.6,
            height_budget=2.4,
            title_size=38,
            body_size=38,
            opacity=0.80,
            accent_bar="right",
            content_align="top",
        )
        cols = card_row([r_col, l_col], buff=0.20)
        grid.place_in_body(cols, header_mob=hdr, gap=0.18)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s41.verdict"),
                (r_col, "right", "s41.right"),
                (l_col, "up", "s41.left"),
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
            accent=GOLD,
            title_size=44,
        )

        portrait = framed_portrait_clean(
            "darraji",
            width=2.64,
            height=3.96,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.24),
        )
        card = glass_card(
            "15 تشرين الأول 2026",
            bullets=[
                "نال الثقة بالبرلمان",
                "الاقتصاد الرقمي والحوكمة",
            ],
            accent=GOLD,
            icon_name="bank",
            width=7.3,
            min_height=2.0,
            height_budget=3.0,
            title_size=38,
            body_size=38,
            opacity=0.80,
            accent_bar="right",
        )
        grid.split(portrait, card, buff=0.48, header_mob=hdr, gap=0.14)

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
            accent=GOLD,
            title_size=44,
        )

        portrait = framed_portrait_clean(
            "darraji",
            width=2.64,
            height=3.96,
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
            max_item_width=6.8,
            label_size=38,
            tag_size=38,
            buff=0.16,
        )
        grid.split(portrait, cv_tl, buff=0.48, header_mob=hdr, gap=0.14)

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
            darken=0.38,
            tint=0.30,
            sat=0.82,
            blur=3.2,
            scrims=(
                ("top", 0.88, 0.48),
                ("bottom", 0.90, 0.52),
                ("right", 0.78, 0.48),
            ),
            glow=(0.5, 0.30, (240, 180, 41), 18),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "تكفي السيرة لقيادة التحول؟",
            accent=GOLD,
            title_size=42,
        )

        mil_card = glass_card(
            "التصنيع الحربي",
            body="أُلغي بطعن قضائي",
            accent=CORAL,
            icon_name="gear-fill",
            width=6.90,
            min_height=1.25,
            height_budget=1.65,
            title_size=38,
            body_size=38,
            opacity=0.84,
            accent_bar="right",
        )
        adv_card = glass_card(
            "مستشار السوداني",
            body="حتى أيلول 2025",
            accent=TEAL,
            icon_name="person-badge-fill",
            width=6.90,
            min_height=1.25,
            height_budget=1.65,
            title_size=38,
            body_size=38,
            opacity=0.84,
            accent_bar="right",
        )
        sudani_card = portrait_card_rtl(
            "محمد شياع السوداني",
            "السوداني",
            width=2.54,
            height=3.80,
            border=TEAL,
            border_width=10,
            focus=(0.5, 0.22),
        )
        cards_stack = rtl_stack(mil_card, adv_card, buff=0.16, aligned_edge=RIGHT)
        grid.split(cards_stack, sudani_card, buff=0.44, header_mob=hdr, gap=0.10)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s44.digital"),
                (mil_card, "right", "s44.military"),
                (adv_card, "up", "s44.adviser"),
                (sudani_card, "grow", "s44.adviser"),
            ],
        )
