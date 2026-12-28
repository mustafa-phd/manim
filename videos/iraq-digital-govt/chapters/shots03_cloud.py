"""Chapter 3 (S18–S20 + S19b Google/Commercis) — Studio Documentary Ground-Up RTL Rebuild.

Covers Goal 3 (data localization & national cloud with glowing Iraq map, existing
Aug 2023 National Data Center vs 2026 cooperation memos, Dec 13–14 2026 timeline
with كوكل & Commercis, and the ownership/duplication fork) using full-80%-width
editorial typography, vertical dividers, and clean RTL timelines on `RTLGrid`.
"""
from __future__ import annotations

from functools import partial

from episode_facts import NDC_LAUNCH_AR
from manim import DOWN, LEFT, ORIGIN, RIGHT, UP, Circle, Dot, Group, Line, Rectangle, VGroup

from chapters._helpers import (
    CH02_PLATES,
    ar_title,
    chapter_plate,
    iraq_map_mob,
    play_pill_rehook as _play_rehook_beat,
    rtl_grid,
    rtl_row,
    rtl_stack,
    shot_bignum,
)
from chapters._helpers import (
    show_cued as show,
)
from components import ShotScene
from components.arabic import ar_paragraph, auto_isolate_bidi
from components.tokens import C, text_color, ui_color
from pipeline.common import CORAL, GOLD, TEAL

_ch03_plate = partial(chapter_plate, sat=1.12)


def _ch03_bullet_line(text: str, accent: str, max_width: float, size: int = 38) -> VGroup:
    """Single-line RTL editorial bullet with crisp dot marker."""
    col = ui_color(accent, C.BG)
    dot = Dot(radius=0.075, color=col, fill_opacity=0.95)
    lbl = ar_title(
        text,
        size=size,
        color=text_color(C.CREAM, C.BG),
        max_width=max_width - 0.34,
        alignment="RIGHT",
        max_lines=1,
        strict_single_line=True,
    )
    return rtl_row(dot, lbl, buff=0.20)


def _ch03_editorial_panel(
    heading: str,
    bullets: list[str],
    *,
    accent: str,
    width: float = 5.36,
    heading_size: int = 44,
    body_size: int = 38,
    hero_stat: str | None = None,
    hero_size: int = 58,
) -> VGroup:
    """Unboxed RTL documentary column with right-edge accent rail and crisp hairline."""
    col = ui_color(accent, C.BG)
    inner_w = width - 0.36
    parts = []
    if hero_stat is not None:
        if any(ch.isalpha() and ord(ch) > 127 for ch in hero_stat):
            stat_mob = ar_title(
                hero_stat,
                size=hero_size,
                color=text_color(col, C.BG),
                max_width=inner_w,
                alignment="RIGHT",
                max_lines=1,
                strict_single_line=True,
            )
        else:
            stat_mob = shot_bignum(hero_stat, size=hero_size, color=text_color(col, C.BG))
        parts.append(stat_mob)
    head_mob = ar_title(
        heading,
        size=heading_size,
        color=text_color(C.CREAM if hero_stat else col, C.BG),
        max_width=inner_w,
        alignment="RIGHT",
        max_lines=1,
        strict_single_line=True,
    )
    parts.append(head_mob)
    rule = Line(ORIGIN, LEFT * inner_w, color=col, stroke_width=3.0, stroke_opacity=0.80)
    parts.append(rule)
    for item in bullets:
        parts.append(_ch03_bullet_line(item, accent, inner_w, size=body_size))
    content = rtl_stack(*parts, buff=0.22, aligned_edge=RIGHT)
    rail = Rectangle(
        width=0.09,
        height=max(2.6, float(content.height) + 0.16),
        fill_color=col,
        fill_opacity=0.92,
        stroke_width=0,
    )
    panel = rtl_row(rail, content, buff=0.24, aligned_edge=UP)
    panel.content = content
    panel.rail = rail
    return panel


def _ch03_editorial_split(right_panel: VGroup, left_panel: VGroup, *, buff: float = 0.32) -> Group:
    """Full-width 80% safe-area two-column editorial split with center hairline."""
    div_h = max(float(right_panel.height), float(left_panel.height))
    divider = Line(
        ORIGIN,
        DOWN * div_h,
        color=ui_color(C.BORDER, C.BG),
        stroke_width=2.0,
        stroke_opacity=0.55,
    )
    row = rtl_row(right_panel, divider, left_panel, buff=buff, aligned_edge=UP)
    row.right_col = right_panel
    row.left_col = left_panel
    row.divider = divider
    return row


# ------------------------------------------------------------------ S18


class S18CloudPromise(ShotScene):
    """Goal 3: Data localization & sovereign national cloud with commanding Iraq
    map on RIGHT and clean unboxed data-protection pillars on LEFT."""

    def construct(self):
        plate_mob = _ch03_plate(
            "s18_iraqi_cloud_promise.jpg",
            darken=0.38,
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
        iraq = iraq_map_mob(height=3.40, fill=TEAL, stroke=GOLD)
        inside = ar_title(
            "داخل العراق",
            size=42,
            color=text_color(GOLD, C.BG),
            max_width=3.80,
            alignment="CENTER",
            max_lines=1,
            strict_single_line=True,
        )
        map_col = Group(iraq, inside).arrange(DOWN, buff=0.18)

        pillars = _ch03_editorial_panel(
            "السحابة والبيانات",
            [
                "استضافة داخل البلد",
                "بلا قانون حماية",
            ],
            accent=TEAL,
            width=6.90,
            heading_size=44,
        )
        grid.split(map_col, pillars, buff=0.50, header_mob=hdr, gap=0.18, equalize_heights=False)

        show(
            self,
            "S18",
            plate_mob,
            None,
            [
                ("توطين", hdr, "rise"),
                ("البيانات", pillars, "rise"),
                ("داخل", iraq, "draw"),
                ("البلد", inside, "rise"),
                ("سحابة", None, "none"),
                ("حماية", None, "none"),
            ],
        )


# ------------------------------------------------------------------ S19


class S19CloudExists(ShotScene):
    """National Data Center already opened in Aug 2023 and hosts the national
    cloud before the new ministry's 2026 cooperation memos."""

    def construct(self):
        plate_mob = CH02_PLATES.split_rel(
            "s19_national_cloud_2023.jpg",
            "s19_datacenter_transfer_2025.jpg",
            darken=0.40,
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
        r_col = _ch03_editorial_panel(
            "المركز الوطني",
            [
                "قائم قبل الوزارة",
                "السحابة الحكومية",
            ],
            accent=TEAL,
            width=5.36,
            heading_size=40,
            hero_stat=NDC_LAUNCH_AR,
            hero_size=54,
        )
        l_col = _ch03_editorial_panel(
            "تعاون 2026",
            [
                "مذكرات غير ملزمة",
                "قائم أم موازٍ؟",
            ],
            accent=GOLD,
            width=5.36,
            heading_size=40,
            hero_stat="2026",
            hero_size=58,
        )
        split = _ch03_editorial_split(r_col, l_col, buff=0.32)
        grid.place_in_body(split, header_mob=hdr, gap=0.22)

        show(
            self,
            "S19",
            plate_mob,
            None,
            [
                ("انفتح", hdr, "rise"),
                ("وعشرين", r_col, "pop"),
                ("مذكرة", Group(split.divider, l_col), "pop"),
                ("وطنية", None, "none"),
            ],
        )
        _play_rehook_beat(
            self,
            "rehook.ch03_google_reality",
            "بس هل كوكل فعلاً وقّعت؟",
            word_timestamps=None,
        )


# ------------------------------------------------------------------ S19b


class S19bGoogleCommerce(ShotScene):
    """Full-width 80% safe-area RTL timeline of Dec 13–14, 2026: meeting with
    كوكل & Commercis, signing MOU with Commercis only — MOU != operating data center."""

    def construct(self):
        plate_mob = _ch03_plate(
            "s19b_cloud_timeline_infrastructure.jpg",
            darken=0.40,
            tint=0.34,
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
            ("الواقع اليوم", "لا استثمار ملزم من كوكل حتى الآن", CORAL),
        ]
        row_rule_w = 10.50
        lbl_fg = text_color(C.CREAM, C.BG)
        rows = []
        nodes = []
        for tag, label, raw_col in items:
            col = ui_color(raw_col, C.BG)
            halo = Circle(radius=0.22, color=col, fill_color=col, fill_opacity=0.24, stroke_width=3.0)
            core = Circle(radius=0.11, color=col, fill_color=col, fill_opacity=1.0, stroke_width=0)
            node = VGroup(halo, core)
            tag_mob = ar_paragraph(
                tag,
                max_width=row_rule_w,
                size=40,
                color=text_color(col, C.BG),
                alignment="RIGHT",
                max_lines=1,
            )
            lbl_mob = ar_paragraph(
                auto_isolate_bidi(label, allow_latin=True),
                max_width=row_rule_w,
                size=38,
                color=lbl_fg,
                alignment="RIGHT",
                max_lines=1,
                allow_latin=True,
            )
            rule = Line(ORIGIN, LEFT * row_rule_w, color=col, stroke_width=2.0, stroke_opacity=0.48)
            txt = rtl_stack(tag_mob, lbl_mob, rule, buff=0.10, aligned_edge=RIGHT)
            row = rtl_row(node, txt, buff=0.32, aligned_edge=UP)
            rows.append(row)
            nodes.append(node)

        stack = rtl_stack(*rows, buff=0.22, aligned_edge=RIGHT)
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


# ------------------------------------------------------------------ S20


class S20CloudQuestion(ShotScene):
    """Decision fork: build on the 2023 national data center or open a parallel
    line — at what cost and who owns the data?"""

    def construct(self):
        plate_mob = _ch03_plate(
            "s20_cloud_parallel_or_continue.jpg",
            darken=0.42,
            tint=0.26,
            focus=(0.50, 0.50),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "تكملون الموجود لو خط ثاني؟",
            accent=GOLD,
            title_size=48,
        )
        r_col = _ch03_editorial_panel(
            "مركز 2023",
            [
                "البناء على القائم",
                "تجنب الازدواج",
            ],
            accent=TEAL,
            width=5.36,
        )
        l_col = _ch03_editorial_panel(
            "خط موازٍ",
            [
                "كلفة مضاعفة",
                "ملكية البيانات؟",
            ],
            accent=CORAL,
            width=5.36,
        )
        split = _ch03_editorial_split(r_col, l_col, buff=0.32)
        grid.place_in_body(split, header_mob=hdr, gap=0.28)

        show(
            self,
            "S20",
            plate_mob,
            None,
            [
                ("تكملون", hdr, "rise"),
                ("الموجود", r_col, "pop"),
                ("خط ثاني بصفّه؟", Group(split.divider, l_col), "pop"),
                ("يملك", None, "none"),
            ],
        )


__all__ = [
    "S18CloudPromise",
    "S19CloudExists",
    "S19bGoogleCommerce",
    "S20CloudQuestion",
]
