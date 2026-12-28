"""Chapter 3 (S18–S20 + S19b Google/Commerce) — Ground-up RTL Studio Rebuild (Wave 25C).

Covers Goal 3 (data localization & national cloud, existing Aug 2023 National
Data Center, Dec 13–14 2026 meetings with كوكل & Commercis, and the
ownership/duplication question) using Wave 25B RTL primitives on `RTLGrid`.
"""
from __future__ import annotations

from functools import partial

from episode_facts import NDC_LAUNCH_AR
from manim import DOWN, RIGHT, UP, Circle, Group, Line, VGroup

from chapters._helpers import (
    CH02_PLATES,
    ar_text,
    chapter_plate,
    comparison_columns,
    glass_card,
    iraq_map_mob,
    play_pill_rehook as _play_rehook_beat,
    rtl_grid,
    rtl_row,
    rtl_stack,
)
from chapters._helpers import (
    show_cued as show,
)
from components import ShotScene
from components.arabic import ar_paragraph, auto_isolate_bidi
from components.tokens import C, text_color, ui_color
from pipeline.common import CORAL, GOLD, TEAL

_ch03_plate = partial(chapter_plate, sat=1.12)


class S18CloudPromise(ShotScene):
    """Goal 3: Data localization & sovereign national cloud with glowing Iraq
    map (or cloud medallion fallback) and right-aligned data-protection bullets."""

    def construct(self):
        plate_mob = _ch03_plate(
            "s18_iraqi_cloud_promise.jpg",
            darken=0.40,
            tint=0.28,
            focus=(0.55, 0.5),
            crop=(0.16, 0.0, 1.0, 1.0),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الهدف الثالث: توطين البيانات",
            accent=TEAL,
            title_size=50,
        )

        iraq = iraq_map_mob(height=2.95, fill=TEAL, stroke=GOLD)
        inside = ar_text("داخل العراق", size=40, color=GOLD, alignment="CENTER")
        map_col = Group(iraq, inside).arrange(DOWN, buff=0.18)

        card = glass_card(
            "السحابة والبيانات",
            bullets=[
                "استضافة داخل البلد",
                "بلا قانون حماية",
            ],
            accent=TEAL,
            icon_name="shield-lock-fill",
            width=6.40,
            min_height=2.2,
            height_budget=3.0,
            title_size=40,
            body_size=38,
            single_line_bullets=True,
            accent_bar="right",
        )

        grid.split(map_col, card, buff=0.55, header_mob=hdr, gap=0.18, equalize_heights=False)

        show(
            self,
            "S18",
            plate_mob,
            None,
            [
                ("توطين", hdr, "rise"),
                ("البيانات", card, "rise"),
                ("داخل", iraq, "draw"),
                ("البلد", inside, "rise"),
                ("سحابة", None, "none"),
                ("حماية", None, "none"),
            ],
        )


class S19CloudExists(ShotScene):
    """National Data Center already opened in Aug 2023 and hosts the national
    cloud before the new ministry's 2026 cooperation memos."""

    def construct(self):
        plate_mob = CH02_PLATES.split_rel(
            "s19_national_cloud_2023.jpg",
            "s19_datacenter_transfer_2025.jpg",
            darken=0.42,
            tint=0.26,
            seam=0.5,
            rfocus=(0.52, 0.5),
            lfocus=(0.55, 0.5),
            rsat=1.12,
            lsat=1.14,
            scrims=(("top", 0.86, 0.44), ("bottom", 0.92, 0.50)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "السحابة موجودة قبل الوزارة",
            accent=TEAL,
            title_size=50,
        )
        cols = comparison_columns(
            NDC_LAUNCH_AR,
            "تعاون 2026",
            right_items=[
                "المركز الوطني",
                "السحابة الحكومية",
            ],
            left_items=[
                "مذكرات تعاون",
                "قائم أم موازٍ؟",
            ],
            right_accent=TEAL,
            left_accent=GOLD,
            right_icon="hdd-stack-fill",
            left_icon="file-earmark-check-fill",
            col_width=5.45,
            min_height=2.1,
            height_budget=2.9,
            buff=0.26,
        )
        grid.place_in_body(cols, header_mob=hdr, gap=0.18)

        show(
            self,
            "S19",
            plate_mob,
            None,
            [
                ("انفتح", hdr, "rise"),
                ("وعشرين", cols.right_col, "pop"),
                ("مذكرة", cols.left_col, "pop"),
                ("وطنية", None, "none"),
            ],
        )
        _play_rehook_beat(
            self,
            "rehook.ch03_google_reality",
            "بس هل كوكل فعلاً وقّعت؟",
            word_timestamps=None,
        )


class S19bGoogleCommerce(ShotScene):
    """RTL timeline of Dec 13–14, 2026: meeting with كوكل regional director &
    Commercis, signing MOU with Commercis only — MOU != operating data center."""

    def construct(self):
        plate_mob = _ch03_plate(
            "s19b_cloud_timeline_infrastructure.jpg",
            darken=0.42,
            tint=0.36,
            focus=(0.5, 0.45),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "المذكرة ليست مركزاً مشتغلاً",
            accent=GOLD,
            title_size=50,
        )

        items = [
            ("13 كانون الأول", "اجتماع مع كوكل و Commercis", TEAL),
            ("14 كانون الأول", "مذكرة تعاون مع Commercis فقط", GOLD),
            ("الواقع اليوم", "لا استثمار ملزم من كوكل", CORAL),
        ]
        text_max_w = 10.6 - 0.90
        lbl_fg = text_color(C.CREAM, C.BG)
        rows = []
        nodes = []
        for tag, label, raw_col in items:
            col = ui_color(raw_col, C.BG)
            halo = Circle(
                radius=0.22,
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
                stroke_width=0,
            )
            node = VGroup(halo, core)
            tag_mob = ar_paragraph(
                tag,
                max_width=text_max_w,
                size=38,
                color=text_color(col, C.BG),
                alignment="RIGHT",
                max_lines=1,
            )
            lbl_mob = ar_paragraph(
                auto_isolate_bidi(label, allow_latin=True),
                max_width=text_max_w,
                size=38,
                color=lbl_fg,
                alignment="RIGHT",
                max_lines=1,
                allow_latin=True,
            )
            txt = rtl_stack(tag_mob, lbl_mob, buff=0.08, aligned_edge=RIGHT)
            row = rtl_row(node, txt, buff=0.30, aligned_edge=UP)
            rows.append(row)
            nodes.append(node)

        stack = rtl_stack(*rows, buff=0.16, aligned_edge=RIGHT)
        rail = Line(
            nodes[0].get_center(),
            nodes[-1].get_center(),
            color=ui_color(C.BORDER, C.BG),
            stroke_width=5,
            stroke_opacity=0.88,
        )
        tl = VGroup(rail, stack)
        tl.rail = rail
        tl.rows = rows

        grid.place_in_body(tl, header_mob=hdr, gap=0.18, align="RIGHT", valign="CENTER")

        show(
            self,
            "S19b",
            plate_mob,
            None,
            [
                ("اجتمع", Group(hdr, tl.rail), "rise"),
                ("كوكل", tl.rows[0], "pop"),
                ("كوميرس", None, "none"),
                ("مذكرة", tl.rows[1], "pop"),
                ("وقّعت", None, "none"),
                ("استعداد", None, "none"),
                ("مشتغل", tl.rows[2], "pop"),
                ("ملزماً", None, "none"),
            ],
        )


class S20CloudQuestion(ShotScene):
    """Decision fork: build on the 2023 national data center or open a parallel
    line — at what cost and who owns the data?"""

    def construct(self):
        plate_mob = _ch03_plate(
            "s20_cloud_parallel_or_continue.jpg",
            darken=0.44,
            tint=0.24,
            focus=(0.50, 0.50),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "تكملون الموجود لو خط ثاني؟",
            accent=GOLD,
            title_size=48,
        )
        cols = comparison_columns(
            "مركز 2023",
            "خط موازٍ",
            right_items=[
                "البناء على القائم",
                "تجنب الازدواج",
            ],
            left_items=[
                "كلفة مضاعفة",
                "ملكية البيانات؟",
            ],
            right_accent=TEAL,
            left_accent=GOLD,
            right_icon="cloud-check-fill",
            left_icon="diagram-3-fill",
            col_width=5.35,
            min_height=1.6,
            height_budget=2.4,
            buff=0.30,
        )
        grid.place_in_body(cols, header_mob=hdr, gap=0.16)

        show(
            self,
            "S20",
            plate_mob,
            None,
            [
                ("تكملون", hdr, "rise"),
                ("الموجود", cols.right_col, "pop"),
                ("خط ثاني بصفّه؟", cols.left_col, "pop"),
                ("يملك", None, "none"),
            ],
        )


__all__ = [
    "S18CloudPromise",
    "S19CloudExists",
    "S19bGoogleCommerce",
    "S20CloudQuestion",
]
