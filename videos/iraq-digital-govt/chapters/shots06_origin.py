"""Chapter 06 (S37-S44) — origin timeline, study audit, two accounts, and minister CV.

Ground-up studio RTL rebuild using Wave 25B `RTLGrid`, `timeline_nodes_rtl`,
`glass_card`, `comparison_columns`, `bar_chart_rtl`, `kpi_badge`, and uniform
bordered portraits (`framed_portrait_clean` / `portrait_pair_uniform`).
"""
from __future__ import annotations

from episode_facts import FEASIBILITY_STUDY_PAGES_AR
from manim import DOWN, LEFT, RIGHT, UP, Circle, Line, VGroup

from chapters._helpers import (
    CH05_PLATES,
    ar_title,
    bar_chart_rtl,
    equalize_card_heights,
    framed_portrait_clean,
    glass_card,
    icon_label_list,
    kpi_badge,
    portrait_pair_uniform,
    rtl_grid,
    rtl_row,
    rtl_stack,
)
from chapters._helpers import (
    cine_cued_hud as cine,
)
from chapters._helpers import (
    play_pill_rehook as _play_rehook_beat,
)
from components import C, ShotScene
from components.cards import card_row
from pipeline.common import CORAL, GOLD, SKY, TEAL, VIOLET

CREAM = C.CREAM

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
            title_size=48,
        )

        milestones = [
            ("أيار 2025", "نقاش الوزارة", GOLD),
            ("أيلول 2025", "نهاية المستشارية", TEAL),
            ("حزيران 2026", "دراسة الجدوى", SKY),
            ("تشرين 2026", "تصويت البرلمان", CORAL),
        ]
        nodes: list[VGroup] = []
        for _date_str, _desc_str, col in milestones:
            halo = Circle(
                radius=0.24,
                color=col,
                fill_color=col,
                fill_opacity=0.22,
                stroke_width=3.0,
            )
            core = Circle(
                radius=0.11,
                color=col,
                fill_color=col,
                fill_opacity=1.0,
                stroke_width=0.0,
            )
            nodes.append(VGroup(halo, core))
        VGroup(*nodes).arrange(LEFT, buff=2.12)
        rail = Line(
            start=nodes[0].get_center(),
            end=nodes[-1].get_center(),
            color=GOLD,
            stroke_width=4.0,
            stroke_opacity=0.80,
        )
        labels: list[VGroup] = []
        for idx, (date_str, desc_str, col) in enumerate(milestones):
            node = nodes[idx]
            date_mob = ar_title(
                date_str,
                size=38,
                color=col,
                max_width=4.90,
                alignment="CENTER",
                max_lines=1,
                strict_single_line=True,
            )
            desc_mob = ar_title(
                desc_str,
                size=38,
                color=CREAM,
                max_width=4.90,
                alignment="CENTER",
                max_lines=1,
                strict_single_line=True,
            )
            # Stagger above/below rail so 38pt single-line labels never collide
            if idx % 2 == 0:
                text_grp = VGroup(date_mob, desc_mob).arrange(DOWN, buff=0.10)
                text_grp.next_to(node, UP, buff=0.26)
            else:
                text_grp = VGroup(date_mob, desc_mob).arrange(DOWN, buff=0.10)
                text_grp.next_to(node, DOWN, buff=0.26)
            labels.append(text_grp)

        tl = VGroup(rail, *nodes, *labels)
        grid.place_in_body(tl, header_mob=hdr, gap=0.20)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s37.road"),
                (rail, "create", "s37.road"),
                (nodes[0], "grow", "s37.apr"),
                (labels[0], "up", "s37.apr"),
                (nodes[1], "grow", "s37.sep"),
                (labels[1], "up", "s37.sep"),
                (nodes[2], "grow", "s37.jun"),
                (labels[2], "up", "s37.jun"),
                (nodes[3], "grow", "s37.oct"),
                (labels[3], "up", "s37.oct"),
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
            title_size=48,
        )

        darraji_p, tamimi_p = portrait_pair_uniform(
            ["darraji", "tamimi"],
            width=2.40,
            height=3.60,
            border=GOLD,
            border_width=10,
        )
        right_name = ar_title(
            "محمد الدراجي",
            size=40,
            color=TEAL,
            max_width=5.45,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        left_name = ar_title(
            "رياض التميمي",
            size=40,
            color=VIOLET,
            max_width=5.45,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        right_card = glass_card(
            "الأولى",
            body="بدأ قبل سنة ونصف.",
            accent=TEAL,
            width=2.95,
            min_height=3.60,
            height_budget=3.60,
            title_size=38,
            body_size=38,
            opacity=0.88,
            accent_bar="right",
            content_align="center",
        )
        left_card = glass_card(
            "الثانية",
            body="لتحالف خدمات.",
            accent=VIOLET,
            width=2.95,
            min_height=3.60,
            height_budget=3.60,
            title_size=38,
            body_size=38,
            opacity=0.88,
            accent_bar="right",
            content_align="center",
        )
        equalize_card_heights([right_card, left_card])
        # Commanding identical 2:3 portraits paired with 1-line speaker headings
        right_pair = rtl_row(darraji_p, right_card, buff=0.14)
        left_pair = rtl_row(tamimi_p, left_card, buff=0.14)
        right_col = rtl_stack(right_name, right_pair, buff=0.16, aligned_edge=RIGHT)
        left_col = rtl_stack(left_name, left_pair, buff=0.16, aligned_edge=RIGHT)
        grid.columns(right_col, left_col, buff=0.24, header_mob=hdr, gap=0.14, aligned_edge=DOWN)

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
            title_size=48,
        )

        portrait = framed_portrait_clean(
            "darraji",
            width=2.56,
            height=3.84,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.20),
        )
        date_title = ar_title(
            "15 تشرين الأول 2026",
            size=44,
            color=CREAM,
            max_width=7.9,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        points = icon_label_list(
            [
                {"icon": "bank", "title": "نال الثقة بالبرلمان", "accent": GOLD},
                {"icon": "cpu-fill", "title": "الاقتصاد الرقمي والحوكمة", "accent": TEAL},
            ],
            accent=GOLD,
            title_size=38,
            max_width=7.9,
            buff=0.24,
            item_buff=0.24,
            with_badge=False,
        )
        col = rtl_stack(date_title, points, buff=0.26, aligned_edge=RIGHT)
        grid.speaker_split(portrait, col, portrait_side="RIGHT", buff=0.48, header_mob=hdr, gap=0.18)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s42.vote"),
                (portrait, "right", "s42.minister"),
                (date_title, "right", "s42.box"),
                (points, "up", "s42.box"),
            ],
        )


# ------------------------------------------------------------------ S43


class S43CvMinistries(ShotScene):
    """Minister portrait on RIGHT paired with borderless 3-station RTL CV list."""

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
            title_size=48,
        )

        portrait = framed_portrait_clean(
            "darraji",
            width=2.56,
            height=3.84,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.20),
        )
        speaker_name = ar_title(
            "محمد صاحب الدراجي",
            size=44,
            color=CREAM,
            max_width=7.9,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        cv_items = icon_label_list(
            [
                {"icon": "mortarboard-fill", "title": "2001 · ماجستير تقنية لندن", "accent": TEAL},
                {"icon": "building-fill", "title": "2010–2014 · وزير الإعمار", "accent": GOLD},
                {"icon": "gear-fill", "title": "2015–2016 · وزير الصناعة", "accent": CORAL},
            ],
            accent=GOLD,
            title_size=38,
            max_width=7.9,
            buff=0.22,
            item_buff=0.22,
            with_badge=False,
        )
        col = rtl_stack(speaker_name, cv_items, buff=0.22, aligned_edge=RIGHT)
        grid.speaker_split(portrait, col, portrait_side="RIGHT", buff=0.48, header_mob=hdr, gap=0.18)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s43.name"),
                (portrait, "right", "s43.masters"),
                (speaker_name, "right", "s43.masters"),
                (cv_items[0], "right", "s43.masters"),
                (cv_items[1], "right", "s43.reconstruction"),
                (cv_items[2], "right", "s43.industry"),
            ],
        )


# ------------------------------------------------------------------ S44


class S44CvVerdict(ShotScene):
    """Al-Darraji's later institutional posts (Military Industrialization & Adviser) + open question."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "steel.jpg",
            focus=(0.5, 0.42),
            darken=0.44,
            tint=0.34,
            sat=0.82,
            blur=3.0,
            scrims=(
                ("top", 0.88, 0.48),
                ("bottom", 0.90, 0.52),
                ("right", 0.82, 0.50),
                ("left", 0.82, 0.50),
            ),
            glow=(0.5, 0.30, (240, 180, 41), 18),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "تكفي السيرة لقيادة التحول؟",
            accent=GOLD,
            title_size=48,
        )

        portrait = framed_portrait_clean(
            "darraji",
            width=2.56,
            height=3.84,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.20),
        )
        speaker_name = ar_title(
            "محمد صاحب الدراجي",
            size=44,
            color=CREAM,
            max_width=7.9,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        points = icon_label_list(
            [
                {"icon": "gear-fill", "title": "التصنيع الحربي (أُلغي)", "accent": CORAL},
                {"icon": "person-badge-fill", "title": "مستشار السوداني (2025)", "accent": TEAL},
            ],
            accent=GOLD,
            title_size=38,
            max_width=7.9,
            buff=0.24,
            item_buff=0.24,
            with_badge=False,
        )
        col = rtl_stack(speaker_name, points, buff=0.26, aligned_edge=RIGHT)
        grid.speaker_split(portrait, col, portrait_side="RIGHT", buff=0.48, header_mob=hdr, gap=0.18)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s44.digital"),
                (portrait, "right", "s44.digital"),
                (speaker_name, "right", "s44.digital"),
                (points[0], "right", "s44.military"),
                (points[1], "up", "s44.adviser"),
            ],
        )
