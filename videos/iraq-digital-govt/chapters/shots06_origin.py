"""Chapter 06 (S37–S44) — origin timeline, overlap audit, unpublished studies, two accounts, and minister CV.

Studio-grade RTL documentary layouts commanding the full 80% safe area
(11.38 × 5.75 units, strict 10% margins), primary-right > secondary-left
hierarchy, Gantt overlap visual, commanding 2:3 bordered portraits on RIGHT,
BiDi-safe date ranges, and zero box clutter or forced icon spam.
"""
from __future__ import annotations

from episode_facts import FEASIBILITY_STUDY_PAGES_AR
from manim import DOWN, LEFT, RIGHT, UP, Rectangle, VGroup

from chapters._helpers import (
    CH05_PLATES,
    ar_title,
    framed_portrait_clean,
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
from chapters.shots05_budget import (
    _accent_rail,
    _bullet_line,
    _hairline,
    _takeaway_strip,
)
from components import C, ShotScene
from components.arabic import ar_date_range
from components.badges import bignum
from pipeline.common import CORAL, GOLD, SKY, TEAL, VIOLET

CREAM = C.CREAM


# ------------------------------------------------------------------ S37


class S37Timeline(ShotScene):
    """Full-width RTL horizontal 4-milestone origin timeline (strict 10% margins)."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "s37_ministry_origin_timeline.jpg",
            focus=(0.5, 0.45),
            darken=0.52,
            tint=0.34,
            warm=0.04,
            sat=0.76,
            blur=2.6,
            scrims=(("top", 0.88, 0.50), ("bottom", 0.88, 0.50)),
            glow=(0.5, 0.70, (255, 170, 70), 26),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "مسار تأسيس الوزارة",
            accent=GOLD,
            title_size=48,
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
            max_item_width=2.65,
            label_size=38,
            tag_size=40,
            buff=0.24,
        )
        grid.place_in_body(tl, header_mob=hdr, gap=0.26)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s37.road"),
                (tl.rail, "create", "s37.road"),
                (VGroup(tl.nodes[0], tl.labels[0]), "up", "s37.apr"),
                (VGroup(tl.nodes[1], tl.labels[1]), "up", "s37.sep"),
                (VGroup(tl.nodes[2], tl.labels[2]), "up", "s37.jun"),
                (VGroup(tl.nodes[3], tl.labels[3]), "up", "s37.oct"),
            ],
        )


# ------------------------------------------------------------------ S38


class S38Overlap(ShotScene):
    """Visual Gantt overlap diagram: 4-5 months intersection between adviser term and ministry talks."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "planning_desk.jpg",
            focus=(0.5, 0.45),
            darken=0.52,
            tint=0.36,
            sat=0.68,
            blur=3.2,
            scrims=(("top", 0.88, 0.50), ("bottom", 0.90, 0.52)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "تداخل المستشارية مع النقاش",
            accent=GOLD,
            title_size=46,
        )

        # True RTL Gantt tracks spanning 11.10 width (right = earlier, left = later)
        track_w = 11.10
        # Track 1: Adviser term (up to 9/2025) — right 70% of timeline
        t1_lbl = ar_title("مستشارية الدراجي", size=38, color=TEAL, max_width=6.0, alignment="RIGHT", max_lines=1, strict_single_line=True)
        t1_date = bignum("← 9/2025", size=38, color=TEAL)
        t1_bg = Rectangle(width=track_w, height=0.28, fill_color="#2A1C4E", fill_opacity=0.85, stroke_width=0)
        t1_fill = Rectangle(width=track_w * 0.72, height=0.28, fill_color=TEAL, fill_opacity=0.92, stroke_width=0)
        t1_fill.align_to(t1_bg, RIGHT)
        t1_head = VGroup(t1_lbl, t1_date)
        t1_lbl.align_to(t1_bg, RIGHT)
        t1_date.align_to(t1_bg, LEFT)
        t1_head.next_to(t1_bg, UP, buff=0.14)
        track1 = VGroup(t1_head, t1_bg, t1_fill)

        # Track 2: Ministry discussions (from ~5/2025 onward) — left 68% of timeline
        t2_lbl = ar_title("نقاش الوزارة (تقديراً)", size=38, color=GOLD, max_width=6.0, alignment="RIGHT", max_lines=1, strict_single_line=True)
        t2_date = bignum("5/2025 →", size=38, color=GOLD)
        t2_bg = Rectangle(width=track_w, height=0.28, fill_color="#2A1C4E", fill_opacity=0.85, stroke_width=0)
        t2_fill = Rectangle(width=track_w * 0.68, height=0.28, fill_color=GOLD, fill_opacity=0.92, stroke_width=0)
        t2_fill.align_to(t2_bg, LEFT)
        t2_head = VGroup(t2_lbl, t2_date)
        t2_lbl.align_to(t2_bg, RIGHT)
        t2_date.align_to(t2_bg, LEFT)
        t2_head.next_to(t2_bg, DOWN, buff=0.14)
        track2 = VGroup(t2_bg, t2_fill, t2_head)

        tracks = VGroup(track1, track2).arrange(DOWN, buff=0.22, aligned_edge=RIGHT)

        # Highlighted overlap zone connecting the overlapping middle 40%
        ov_left = float(t1_fill.get_left()[0])
        ov_right = float(t2_fill.get_right()[0])
        ov_w = max(1.2, ov_right - ov_left)
        ov_band = Rectangle(
            width=ov_w,
            height=float(t1_bg.get_top()[1] - t2_bg.get_bottom()[1]) + 0.08,
            fill_color=GOLD,
            fill_opacity=0.18,
            stroke_color=GOLD,
            stroke_width=2.5,
        )
        ov_band.align_to(t1_bg, UP)
        ov_band.align_to(t1_fill, LEFT)

        # Hero overlap callout below (primary RIGHT, secondary LEFT — no empty box!)
        ov_num = bignum("4–5", size=68, color=GOLD)
        ov_unit = ar_title("أشهر تداخل زمني مشترك", size=40, color=CREAM, max_width=7.8, alignment="RIGHT", max_lines=1, strict_single_line=True)
        callout = rtl_row(_accent_rail(1.05, GOLD, width=0.11), ov_num, ov_unit, buff=0.28)
        callout_wrap = VGroup(_hairline(11.38, GOLD, 0.38), callout).arrange(DOWN, buff=0.24, aligned_edge=RIGHT)

        body = VGroup(VGroup(ov_band, tracks), callout_wrap).arrange(DOWN, buff=0.38, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.20)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s38.adviser"),
                (track1, "right", "s38.adviser"),
                (track2, "right", "s38.idea"),
                (VGroup(ov_band, callout_wrap), "zoom", "s38.badge"),
            ],
        )


# ------------------------------------------------------------------ S39


class S39Study133(ShotScene):
    """Two reported documents: 133-page unpublished study vs June 2026 feasibility study."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "ch08_10/paper_stack.jpg",
            focus=(0.45, 0.5),
            darken=0.52,
            tint=0.34,
            flip=True,
            sat=0.78,
            blur=2.8,
            scrims=(
                ("left", 0.90, 0.58),
                ("right", 0.88, 0.56),
                ("top", 0.88, 0.48),
                ("bottom", 0.90, 0.52),
            ),
            glow=(0.72, 0.45, (255, 190, 90), 22),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "وثيقتان بلا نص منشور",
            accent=GOLD,
            title_size=48,
        )

        # Primary RIGHT: 133-page unpublished study
        r_hero = ar_title(
            FEASIBILITY_STUDY_PAGES_AR,
            size=60,
            color=GOLD,
            max_width=5.4,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        r_b1 = _bullet_line("بلا نص منشور", GOLD, max_width=5.4, size=38)
        r_b2 = _bullet_line("النشر للتحقق", GOLD, max_width=5.4, size=38)
        r_stack = rtl_stack(r_hero, _hairline(5.0, GOLD, 0.48), r_b1, r_b2, buff=0.34, aligned_edge=RIGHT)
        right_col = rtl_row(_accent_rail(float(r_stack.height) + 0.24, GOLD, width=0.11), r_stack, buff=0.30)

        sep = _accent_rail(3.5, GOLD, width=0.03)
        sep.set_fill(opacity=0.40)

        # Secondary LEFT: June 2026 feasibility study
        l_hero = ar_title(
            "دراسة 2026",
            size=46,
            color=TEAL,
            max_width=5.1,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        l_b1 = _bullet_line("دراسة حكومية", TEAL, max_width=5.2, size=38)
        l_b2 = _bullet_line("جهة متخصصة", TEAL, max_width=5.2, size=38)
        l_stack = rtl_stack(l_hero, _hairline(4.5, TEAL, 0.48), l_b1, l_b2, buff=0.34, aligned_edge=RIGHT)
        left_col = rtl_row(_accent_rail(float(l_stack.height) + 0.24, TEAL, width=0.09), l_stack, buff=0.28)

        split = rtl_row(right_col, sep, left_col, buff=0.38)
        grid.place_in_body(split, header_mob=hdr, gap=0.26)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s39.feasibility"),
                (left_col, "right", "s39.feasibility"),
                (right_col, "zoom", "s39.hero"),
            ],
        )


# ------------------------------------------------------------------ S40


class S40TwoStories(ShotScene):
    """Clean 50/50 split-screen: uniform 2:3 bordered portraits + single-line accounts (zero wrap)."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "greenzone.jpg",
            focus=(0.5, 0.5),
            darken=0.54,
            tint=0.34,
            sat=0.86,
            blur=2.4,
            scrims=(("bottom", 0.90, 0.52), ("top", 0.86, 0.48)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "روايتان لولادة الوزارة",
            accent=GOLD,
            title_size=48,
        )

        darraji_p, tamimi_p = portrait_pair_uniform(
            ["darraji", "tamimi"],
            width=2.30,
            height=3.45,
            border=GOLD,
            border_width=10,
        )

        # Right half: Mohammed al-Darraji
        r_name = ar_title("محمد الدراجي", size=42, color=TEAL, max_width=5.45, alignment="RIGHT", max_lines=1, strict_single_line=True)
        r_tag = ar_title("الأولى", size=42, color=TEAL, max_width=3.05, alignment="RIGHT", max_lines=1, strict_single_line=True)
        r_text = ar_title("سنة ونصف", size=38, color=CREAM, max_width=3.05, alignment="RIGHT", max_lines=1, strict_single_line=True)
        r_note = rtl_stack(r_tag, _hairline(2.70, TEAL, 0.55), r_text, buff=0.24, aligned_edge=RIGHT)
        r_pair = rtl_row(darraji_p, r_note, buff=0.18)
        right_half = rtl_stack(r_name, r_pair, buff=0.18, aligned_edge=RIGHT)

        sep = _accent_rail(4.0, GOLD, width=0.035)
        sep.set_fill(opacity=0.45)

        # Left half: Riyad al-Tamimi
        l_name = ar_title("رياض التميمي", size=42, color=VIOLET, max_width=5.45, alignment="RIGHT", max_lines=1, strict_single_line=True)
        l_tag = ar_title("الثانية", size=42, color=VIOLET, max_width=3.05, alignment="RIGHT", max_lines=1, strict_single_line=True)
        l_text = ar_title("حصة خدمات", size=38, color=CREAM, max_width=3.05, alignment="RIGHT", max_lines=1, strict_single_line=True)
        l_note = rtl_stack(l_tag, _hairline(2.70, VIOLET, 0.55), l_text, buff=0.24, aligned_edge=RIGHT)
        l_pair = rtl_row(tamimi_p, l_note, buff=0.18)
        left_half = rtl_stack(l_name, l_pair, buff=0.18, aligned_edge=RIGHT)

        split = rtl_row(right_half, sep, left_half, buff=0.26, aligned_edge=DOWN)
        grid.place_in_body(split, header_mob=hdr, gap=0.14)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s40.vs"),
                (r_name, "right", "s40.darraji"),
                (darraji_p, "right", "s40.darraji"),
                (r_note, "up", "s40.right_words"),
                (l_name, "grow", "s40.left_words"),
                (tamimi_p, "grow", "s40.left_words"),
                (l_note, "up", "s40.left_words"),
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
            darken=0.52,
            tint=0.34,
            sat=0.60,
            scrims=(
                ("top", 0.86, 0.48),
                ("bottom", 0.90, 0.52),
                ("left", 0.72, 0.48),
                ("right", 0.72, 0.48),
            ),
            glow=(0.5, 0.58, (255, 190, 90), 30),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الروايتان يمكن أن تجتمعا",
            accent=GOLD,
            title_size=48,
        )

        # Primary RIGHT (TEAL)
        r_head = ar_title("تحضير مسبق", size=46, color=TEAL, max_width=5.2, alignment="RIGHT", max_lines=1, strict_single_line=True)
        r_b1 = _bullet_line("دراسة فنية مسبقة", TEAL, max_width=5.2, size=38)
        r_b2 = _bullet_line("تفرض نشر الوثيقة", TEAL, max_width=5.2, size=38)
        r_stack = rtl_stack(r_head, _hairline(4.4, TEAL, 0.5), r_b1, r_b2, buff=0.30, aligned_edge=RIGHT)
        right_col = rtl_row(_accent_rail(float(r_stack.height) + 0.18, TEAL, width=0.11), r_stack, buff=0.26)

        sep = _accent_rail(3.2, GOLD, width=0.03)
        sep.set_fill(opacity=0.40)

        # Secondary LEFT (GOLD)
        l_head = ar_title("حصة سياسية", size=44, color=GOLD, max_width=4.8, alignment="RIGHT", max_lines=1, strict_single_line=True)
        l_b1 = _bullet_line("تحالف خدمات", GOLD, max_width=4.8, size=38)
        l_b2 = _bullet_line("سؤال مفتوح", GOLD, max_width=4.8, size=38)
        l_stack = rtl_stack(l_head, _hairline(4.3, GOLD, 0.5), l_b1, l_b2, buff=0.30, aligned_edge=RIGHT)
        left_col = rtl_row(_accent_rail(float(l_stack.height) + 0.18, GOLD, width=0.09), l_stack, buff=0.24)

        split = rtl_row(right_col, sep, left_col, buff=0.28)
        bottom = _takeaway_strip("الفيصل: نشر دراسة الجدوى كاملة", GOLD, width=11.38)
        body = rtl_stack(split, bottom, buff=0.42, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.22)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s41.verdict"),
                (right_col, "right", "s41.right"),
                (left_col, "up", "s41.left"),
                (bottom, "up", "s41.left"),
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
    """Parliament vote on 15 Oct 2026 naming Mohammed al-Darraji as first minister (zero icon spam)."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "seats.jpg",
            focus=(0.5, 0.42),
            darken=0.52,
            tint=0.36,
            sat=0.65,
            blur=2.0,
            scrims=(("top", 0.86, 0.48), ("bottom", 0.88, 0.50), ("left", 0.78, 0.50)),
            glow=(0.5, 0.45, (240, 180, 41), 28),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "محمد الدراجي أول وزير",
            accent=GOLD,
            title_size=48,
        )

        portrait = framed_portrait_clean(
            "darraji",
            width=2.80,
            height=4.20,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.20),
        )
        date_title = ar_title(
            "15 تشرين الأول 2026",
            size=50,
            color=GOLD,
            max_width=7.8,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        p1 = _bullet_line("نال الثقة بالبرلمان", GOLD, max_width=7.8, size=40)
        p2 = _bullet_line("أول وزير للحوكمة الرقمية", TEAL, max_width=7.8, size=38)
        col = rtl_stack(date_title, _hairline(7.4, GOLD, 0.48), p1, p2, buff=0.34, aligned_edge=RIGHT)
        grid.speaker_split(portrait, col, portrait_side="RIGHT", buff=0.52, header_mob=hdr, gap=0.18)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s42.vote"),
                (portrait, "right", "s42.minister"),
                (date_title, "right", "s42.box"),
                (VGroup(p1, p2), "up", "s42.box"),
            ],
        )


# ------------------------------------------------------------------ S43


class S43CvMinistries(ShotScene):
    """Minister portrait on RIGHT paired with clean chronological RTL CV (BiDi-safe years, zero icon spam)."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "baghdad_medical.jpg",
            focus=(0.5, 0.45),
            darken=0.54,
            tint=0.36,
            sat=0.76,
            blur=2.4,
            scrims=(
                ("left", 0.88, 0.58),
                ("bottom", 0.88, 0.48),
                ("top", 0.86, 0.46),
            ),
            glow=(0.78, 0.42, (240, 180, 41), 28),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "سيرة محمد الدراجي",
            accent=GOLD,
            title_size=48,
        )

        portrait = framed_portrait_clean(
            "darraji",
            width=2.80,
            height=4.20,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.20),
        )
        speaker_name = ar_title(
            "محمد صاحب الدراجي",
            size=48,
            color=GOLD,
            max_width=7.8,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )

        def _cv_row(year_txt: str, role_txt: str, accent: str) -> VGroup:
            y_mob = bignum(year_txt, size=38, color=accent)
            r_mob = ar_title(role_txt, size=38, color=CREAM, max_width=5.8, alignment="RIGHT", max_lines=1, strict_single_line=True)
            return rtl_row(_accent_rail(0.54, accent, width=0.08), y_mob, r_mob, buff=0.22)

        row1 = _cv_row("2001", "ماجستير تقنية لندن", TEAL)
        row2 = _cv_row(ar_date_range("2010", "2014"), "وزير الإعمار", GOLD)
        row3 = _cv_row(ar_date_range("2015", "2016"), "وزير الصناعة", CORAL)

        col = rtl_stack(speaker_name, _hairline(7.4, GOLD, 0.45), row1, row2, row3, buff=0.28, aligned_edge=RIGHT)
        grid.speaker_split(portrait, col, portrait_side="RIGHT", buff=0.52, header_mob=hdr, gap=0.18)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s43.name"),
                (portrait, "right", "s43.masters"),
                (speaker_name, "right", "s43.masters"),
                (row1, "right", "s43.masters"),
                (row2, "right", "s43.reconstruction"),
                (row3, "right", "s43.industry"),
            ],
        )


# ------------------------------------------------------------------ S44


class S44CvVerdict(ShotScene):
    """Al-Darraji's later institutional posts (Military Industrialization & Adviser) + clean open verdict."""

    def construct(self):
        plate_mob = CH05_PLATES.plate2(
            "steel.jpg",
            focus=(0.5, 0.42),
            darken=0.54,
            tint=0.36,
            sat=0.72,
            blur=2.8,
            scrims=(
                ("top", 0.88, 0.48),
                ("bottom", 0.90, 0.52),
                ("right", 0.84, 0.52),
                ("left", 0.86, 0.54),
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
            width=2.80,
            height=4.20,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.20),
        )
        speaker_name = ar_title(
            "محمد صاحب الدراجي",
            size=48,
            color=GOLD,
            max_width=7.8,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        p1 = _bullet_line("هيئة التصنيع الحربي (أُلغي)", CORAL, max_width=7.8, size=38)
        p2 = _bullet_line("مستشار السوداني (2025)", TEAL, max_width=7.8, size=38)
        verdict = ar_title(
            "خبرة وزارية.. لكن التحدي رقمي",
            size=40,
            color=GOLD,
            max_width=7.8,
            alignment="RIGHT",
            max_lines=1,
            strict_single_line=True,
        )
        col = rtl_stack(
            speaker_name,
            _hairline(7.4, GOLD, 0.45),
            p1,
            p2,
            _hairline(7.4, CORAL, 0.40),
            verdict,
            buff=0.28,
            aligned_edge=RIGHT,
        )
        grid.speaker_split(portrait, col, portrait_side="RIGHT", buff=0.52, header_mob=hdr, gap=0.18)

        cine(
            self,
            plate_mob,
            [
                (hdr, "right", "s44.digital"),
                (portrait, "right", "s44.digital"),
                (speaker_name, "right", "s44.digital"),
                (p1, "right", "s44.military"),
                (VGroup(p2, verdict), "up", "s44.adviser"),
            ],
        )
