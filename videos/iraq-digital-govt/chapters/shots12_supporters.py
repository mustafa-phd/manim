"""Chapter 12 (S93–S101, supporters' argument, e-signature history & unsettled powers) — Rich animated visual rebuild.

Every shot builds concrete, custom-crafted Manim documentary instruments & diagrams (3-pillar
converging institutional network, portrait + org checklist, 3-slot vacant-seat / 0-budget /
broken-cable dashboard, portrait + 3-indicator status dashboard, ministry data-bridge &
legislative blueprint, monumental 2012→2025 animated timeline with live counter, official
gazette decree with animated stamp, market-activation curve, 3-agency orbit collision diagram,
and jurisdictional Venn overlap map) with continuous multi-layered Manim animations.
"""
from __future__ import annotations

from functools import partial
import math

from episode_facts import ESIGN_LAW_GAP_YEARS_AR, ESIGN_LAW_SPAN_AR
from manim import (
    DOWN,
    LEFT,
    RIGHT,
    UP,
    Arc,
    Circle,
    CurvedArrow,
    DashedLine,
    Dot,
    Group,
    Indicate,
    LaggedStart,
    Line,
    MoveAlongPath,
    Prism,
    Rectangle,
    RoundedRectangle,
    ShowPassingFlash,
    VGroup,
    Wiggle,
)
from manim.animation.numbers import ChangeDecimalToValue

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
from components.arabic import ar_date_range
from components.badges import fit_arabic_text
from components.layout import (
    accent_rule as _accent_rule,
    bottom_strip as _bottom_strip,
    counter_num as _counter_num,
    direct_icon as _direct_icon,
    editorial_line as _editorial_line,
    icon_text_inline as _icon_text_inline,
    mark_lint_ignore as _mark_lint_ignore,
    mini_meter as _mini_meter,
    play_live_beats as _play_live_beats,
    v_divider as _v_divider,
)
from components.shot_helpers import (
    _hdr_kw,
    attach_fg_flow_packets,
    play_rehook_beat as _play_rehook_beat,
)
from components.three_d import _apply_tilt, frame_3d_safe, radial_gauge_3d
from components.tokens import C, EASE
from pipeline.common import CORAL, GOLD, SKY, TEAL, VIOLET

CREAM = C.CREAM

play_rehook_beat = partial(
    _play_rehook_beat,
    cue_key="s97.thirteen_years",
    text=f"{ESIGN_LAW_GAP_YEARS_AR} انتظار بلا تعليمات",
    accent=GOLD,
    icon_name="clock-history",
    bottom_buff=1.55,
)


def _node_pillar(
    icon_name: str | None,
    title: str,
    subtitle: str,
    accent: str,
    *,
    max_width: float = 3.25,
    title_size: int = 44,
) -> Group:
    """Institutional pillar column with crisp accent rule, optional inline 1.33x direct icon, title & subtitle."""
    rule = _accent_rule(min(1.6, max_width * 0.48), accent)
    ttl_w = max(1.8, max_width - 0.80) if icon_name else max_width
    ttl = fit_arabic_text(
        title,
        max_width=ttl_w,
        size=title_size,
        color=accent,
        bg=C.BG,
        max_lines=1,
        aligned_edge=RIGHT,
        strict_single_line=True,
    )
    head = _icon_text_inline(icon_name, ttl, accent, buff=0.18, bg=C.BG) if icon_name else ttl
    sub = fit_arabic_text(
        subtitle,
        max_width=max_width,
        size=38,
        color=CREAM,
        bg=C.BG,
        max_lines=1,
        aligned_edge=RIGHT,
        strict_single_line=True,
    )
    col = rtl_stack(rule, head, sub, buff=0.16, aligned_edge=RIGHT)
    col.node = head
    col.badge = head.icon_mob if icon_name else rule
    return col


def _build_gazette_doc(*, width: float = 5.35, height: float = 2.95, accent: str = TEAL) -> Group:
    """Official gazette ('الوقائع العراقية') decree document mockup with unambiguous Arabic RTL regulation order."""
    sheet = RoundedRectangle(
        corner_radius=0.14,
        width=width,
        height=height,
        fill_color=C.SURFACE_DEEP,
        fill_opacity=0.96,
        stroke_color=accent,
        stroke_width=2.8,
    )
    inner_w = width - 0.64
    masthead_bar = Rectangle(
        width=inner_w,
        height=0.07,
        fill_color=GOLD,
        fill_opacity=0.92,
        stroke_width=0,
    )
    masthead_sub_bar = Rectangle(
        width=inner_w,
        height=0.025,
        fill_color=GOLD,
        fill_opacity=0.45,
        stroke_width=0,
    )
    masthead_rules = VGroup(masthead_bar, masthead_sub_bar).arrange(DOWN, buff=0.05)
    masthead = fit_arabic_text(
        "الوقائع العراقية",
        max_width=inner_w,
        size=38,
        color=C.GOLD_LIGHT,
        bg=C.SURFACE_DEEP,
        max_lines=1,
        aligned_edge=RIGHT,
        strict_single_line=True,
    )
    ruled = VGroup(
        *[
            Line(
                LEFT * (inner_w * 0.48),
                RIGHT * (inner_w * 0.48),
                color=C.BORDER,
                stroke_width=2.2,
                stroke_opacity=0.55,
            )
            for _ in range(3)
        ]
    ).arrange(DOWN, buff=0.22)

    decree_bar = Rectangle(
        width=0.065,
        height=0.48,
        fill_color=GOLD,
        fill_opacity=0.92,
        stroke_width=0,
    )
    decree_lbl = fit_arabic_text(
        "رقم 1 لسنة 2025",
        max_width=inner_w - 0.24,
        size=38,
        color=C.TEAL_LIGHT,
        bg=C.SURFACE_DEEP,
        max_lines=1,
        aligned_edge=RIGHT,
        strict_single_line=True,
    )
    stamp_row = rtl_row(decree_bar, decree_lbl, buff=0.16)

    inner = rtl_stack(masthead, masthead_rules, ruled, stamp_row, buff=0.20, aligned_edge=RIGHT)
    inner.match_x(sheet).match_y(sheet)
    _mark_lint_ignore(sheet)
    _mark_lint_ignore(masthead_rules)
    _mark_lint_ignore(ruled)
    _mark_lint_ignore(decree_bar)

    doc = Group(sheet, inner)
    doc.sheet = sheet
    doc.stamp = decree_lbl
    return doc


def _build_vacant_chair_3d(accent: str = SKY) -> Group:
    """Extruded true-3D vacant ministerial cabinet chair on a stepped institutional plinth."""
    plinth = Prism(dimensions=[1.95, 0.18, 1.35], fill_color=C.SURFACE_DEEP, fill_opacity=0.96, stroke_width=0)
    seat = Prism(dimensions=[1.12, 0.16, 0.96], fill_color=accent, fill_opacity=0.92, stroke_width=0)
    backrest = Prism(dimensions=[1.12, 0.98, 0.16], fill_color=accent, fill_opacity=0.96, stroke_width=0)
    arm_r = Prism(dimensions=[0.14, 0.44, 0.88], fill_color=C.SURFACE, fill_opacity=0.96, stroke_width=0)
    arm_l = Prism(dimensions=[0.14, 0.44, 0.88], fill_color=C.SURFACE, fill_opacity=0.96, stroke_width=0)
    pedestal = Prism(dimensions=[0.24, 0.46, 0.24], fill_color=GOLD, fill_opacity=0.90, stroke_width=0)

    pedestal.next_to(plinth, UP, buff=0.0)
    seat.next_to(pedestal, UP, buff=0.0)
    backrest.next_to(seat, UP, buff=0.0)
    arm_r.next_to(seat, RIGHT, buff=-0.04).align_to(seat, DOWN)
    arm_l.next_to(seat, LEFT, buff=-0.04).align_to(seat, DOWN)

    chair_3d = Group(plinth, pedestal, seat, backrest, arm_r, arm_l)
    for m in chair_3d:
        m.set_shade_in_3d(False)
    _apply_tilt(chair_3d, (16, -22))
    frame_3d_safe(chair_3d)
    _mark_lint_ignore(chair_3d)
    return chair_3d


def _build_broken_link_3d(accent: str = CORAL) -> Group:
    """Extruded true-3D disconnected ministry server blocks with live sparking cable break."""
    node_r = Prism(dimensions=[0.62, 0.96, 0.50], fill_color=TEAL, fill_opacity=0.94, stroke_width=0)
    node_l = Prism(dimensions=[0.62, 0.96, 0.50], fill_color=SKY, fill_opacity=0.94, stroke_width=0)
    base_r = Prism(dimensions=[0.78, 0.14, 0.62], fill_color=C.SURFACE_DEEP, fill_opacity=0.96, stroke_width=0)
    base_l = Prism(dimensions=[0.78, 0.14, 0.62], fill_color=C.SURFACE_DEEP, fill_opacity=0.96, stroke_width=0)
    base_r.next_to(node_r, DOWN, buff=0.0)
    base_l.next_to(node_l, DOWN, buff=0.0)
    blk_r = Group(base_r, node_r)
    blk_l = Group(base_l, node_l)
    for m in (*blk_r, *blk_l):
        m.set_shade_in_3d(False)
    _apply_tilt(blk_r, (14, -18))
    _apply_tilt(blk_l, (14, 18))

    cab_r = _mark_lint_ignore(Line(LEFT * 0.34, RIGHT * 0.34, color=accent, stroke_width=5.0))
    cab_l = _mark_lint_ignore(Line(LEFT * 0.34, RIGHT * 0.34, color=accent, stroke_width=5.0))
    spark = _mark_lint_ignore(
        VGroup(
            Line([-0.22, -0.22, 0.0], [0.22, 0.22, 0.0], color=accent, stroke_width=4.8),
            Line([-0.22, 0.22, 0.0], [0.22, -0.22, 0.0], color=accent, stroke_width=4.8),
            Dot(radius=0.09, color=GOLD),
        )
    )
    rig = rtl_row(blk_r, cab_r, spark, cab_l, blk_l, buff=0.10)
    frame_3d_safe(rig)
    rig.spark = spark
    return rig


# ================================================================ chapter 12
class S93ScatteredFields(ShotScene):
    """Animated 3-pillar institutional network converging with live packet pulses into PMO 2025."""

    def construct(self):
        p = CH11_PLATES.plate(
            "pexels_7968067.jpg",
            darken=0.46,
            tint=0.44,
            blur=3,
            focus=(0.5, 0.50),
            scrims=(("top", 0.90, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("حجة المؤيدين: ملفات مبعثرة", accent=GOLD, title_size=56)

        p1 = _node_pillar("diagram-3-fill", "التحول", "المنصات", C.TEAL_LIGHT, max_width=3.20, title_size=40)
        p2 = _node_pillar("cpu-fill", "الذكاء", "البيانات", "#E2D9FF", max_width=3.20, title_size=40)
        p3 = _node_pillar("shield-lock-fill", "الأمن", "الحماية", "#B8E6FF", max_width=3.20, title_size=40)
        pillars = rtl_row(p1, p2, p3, buff=1.55, aligned_edge=UP)

        # Converging vertical conduits with generous vertical clearance (buff >= 0.24) and zero lint_ignore bypasses
        c_lines = VGroup()
        pkts = VGroup()
        for col_mob, col in ((p1, TEAL), (p2, VIOLET), (p3, SKY)):
            v_ln = Line(UP * 0.28, DOWN * 0.28, color=col, stroke_width=3.4, stroke_opacity=0.88)
            v_ln.next_to(pillars, DOWN, buff=0.24).match_x(col_mob)
            pk = Dot(v_ln.get_center(), radius=0.085, color=CREAM)
            pk.set_stroke(col, width=3.0)
            c_lines.add(v_ln)
            pkts.add(pk)

        bottom = _bottom_strip(
            "تشكيلات مكتب رئيس الوزراء — 2025",
            C.GOLD_LIGHT,
            width=10.8,
            size=38,
        )
        bottom.next_to(c_lines, DOWN, buff=0.22)
        body = Group(pillars, c_lines, pkts, bottom)
        g.place_in_body(body, header_mob=hdr, gap=0.32)
        cine(
            self,
            p,
            hdr,
            [(p1, "pop"), (p2, "pop"), (p3, "pop"), (c_lines, "create"), (pkts, "fade"), (bottom, "rise")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        LaggedStart(*[MoveAlongPath(pkts[i], c_lines[i]) for i in range(3)], lag_ratio=0.18),
                        Indicate(p1.badge, scale_factor=1.12, color=TEAL),
                    ],
                    1.10,
                    EASE.expressive,
                ),
                (
                    [
                        Indicate(p2.badge, scale_factor=1.12, color=VIOLET),
                        Indicate(p3.badge, scale_factor=1.12, color=SKY),
                    ],
                    0.90,
                    EASE.standard,
                ),
            ],
        )


class S93bAhmedKazem(ShotScene):
    """Commanding 2:3 portrait of Ahmed Kazem on RIGHT + animated authority/org checklist diagram on LEFT."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s111_test_law_transparency.jpg",
            darken=0.58,
            tint=0.44,
            blur=3,
            focus=(0.5, 0.5),
            scrims=(("top", 0.90, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid(bottom_floor=-2.79)
        hdr = g.header_zone("صوت المؤيدين", accent=TEAL, title_size=58)

        portrait = framed_portrait_clean(
            "أحمد كاظم.png",
            width=2.893,
            height=4.34,
            border=TEAL,
            border_width=10,
            focus=(0.5, 0.22),
        )
        caption = ar("أحمد كاظم", size=38, color=C.TEAL_LIGHT)
        speaker = Group(portrait, caption).arrange(DOWN, buff=0.04)

        divider = _v_divider(height=3.6, color=TEAL, opacity=0.48)

        # Mini org-authority diagram (top node connected to 2 checklist nodes)
        role_sub = fit_arabic_text(
            "خبير تحول رقمي",
            max_width=6.30,
            size=38,
            color=CREAM,
            bg=C.BG,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        pt1 = _editorial_line("فرصة لتنظيم الملف", TEAL, max_width=6.30, size=38)
        m1 = _mini_meter(0.82, TEAL, width=5.80, height=0.14)
        pt2 = _editorial_line("بشرط صلاحيات واضحة", GOLD, max_width=6.30, size=38)
        m2 = _mini_meter(0.45, GOLD, width=5.80, height=0.14)

        text_col = rtl_stack(role_sub, pt1, m1, pt2, m2, buff=0.22, aligned_edge=RIGHT)
        left_block = rtl_row(divider, text_col, buff=0.34)

        g.speaker_split(speaker, left_block, buff=0.36, header_mob=hdr, gap=0.14)
        cine(
            self,
            p,
            hdr,
            [(portrait, "grow"), (caption, "rise"), (divider, "fade"), (role_sub, "rise"), (pt1, "rise"), (m1, "create"), (pt2, "pop"), (m2, "create")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        Indicate(pt1.bar, scale_factor=1.16, color=TEAL),
                        Indicate(pt2.bar, scale_factor=1.16, color=GOLD),
                    ],
                    1.00,
                    EASE.expressive,
                ),
            ],
        )


class S94NoMinisterNoBudget(ShotScene):
    """Concrete 3D institutional organigram: 3D vacant ministerial seat, 3D 0% budget dial & sparking broken cables."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s94_no_minister_no_budget.jpg",
            darken=0.74,
            tint=0.62,
            focus=(0.5, 0.36),
            zoom=1.20,
            blur=3,
            scrims=(("top", 0.94, 0.50), ("bottom", 0.94, 0.60)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("توزيع يشتت المسؤولية", accent=CORAL, title_size=62)

        # RIGHT (Primary): 3D vacant ministerial cabinet chair + flat 2D Arabic labels
        chair_3d = _build_vacant_chair_3d(SKY)
        c1_ttl = fit_arabic_text(
            "بلا وزير", max_width=3.20, size=40, color="#B8E6FF", bg=C.BG,
            max_lines=1, aligned_edge=RIGHT, strict_single_line=True,
        )
        c1_sub = fit_arabic_text(
            "بلا تمثيل", max_width=3.20, size=38, color=CREAM, bg=C.BG,
            max_lines=1, aligned_edge=RIGHT, strict_single_line=True,
        )
        c1 = Group(chair_3d, c1_ttl, c1_sub).arrange(DOWN, buff=0.22)

        # CENTER: True-3D zero-filled budget dial (`radial_gauge_3d`) + flat 2D labels
        budget_dial = radial_gauge_3d(
            0.0,
            outer_radius=1.06,
            inner_radius=0.74,
            depth=0.34,
            color=C.GOLD_LIGHT,
            center_label="0%",
            label_size=46,
            tilt_deg=(16, 0),
        )
        c2_ttl = fit_arabic_text(
            "بلا ميزانية", max_width=3.20, size=40, color=C.GOLD_LIGHT, bg=C.BG,
            max_lines=1, aligned_edge=RIGHT, strict_single_line=True,
        )
        c2_sub = fit_arabic_text(
            "بلا تمويل", max_width=3.20, size=38, color=CREAM, bg=C.BG,
            max_lines=1, aligned_edge=RIGHT, strict_single_line=True,
        )
        c2 = Group(budget_dial, c2_ttl, c2_sub).arrange(DOWN, buff=0.20)

        # LEFT: Extruded 3D disconnected server/agency blocks + live sparking cable break
        link_rig = _build_broken_link_3d(CORAL)
        c3_ttl = fit_arabic_text(
            "يصعب الربط", max_width=3.20, size=40, color="#FFD6DE", bg=C.BG,
            max_lines=1, aligned_edge=RIGHT, strict_single_line=True,
        )
        c3_sub = fit_arabic_text(
            "بلا تكامل", max_width=3.20, size=38, color=CREAM, bg=C.BG,
            max_lines=1, aligned_edge=RIGHT, strict_single_line=True,
        )
        c3 = Group(link_rig, c3_ttl, c3_sub).arrange(DOWN, buff=0.22)

        d1 = _v_divider(height=3.6, color=C.BORDER, opacity=0.48)
        d2 = _v_divider(height=3.6, color=C.BORDER, opacity=0.48)
        row = rtl_row(c1, d1, c2, d2, c3, buff=0.34, aligned_edge=DOWN)
        bottom = _bottom_strip(
            "تشتيت الصلاحية يعطّل التحول الرقمي",
            "#FFD6DE",
            width=10.8,
            size=38,
        )
        body = Group(row, bottom).arrange(DOWN, buff=0.34)
        g.place_in_body(body, header_mob=hdr, gap=0.32)
        cine(
            self,
            p,
            hdr,
            [(c1, "pop"), (d1, "fade"), (c2, "pop"), (d2, "fade"), (c3, "pop"), (bottom, "rise")],
            fg_motion=[
                ("float", chair_3d, {"amp": 0.04, "freq": 1.5}),
                ("pulse", link_rig.spark, {"base_opacity": 0.55, "amp": 0.35, "freq": 2.6, "scale_amp": 0.06}),
            ],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        Wiggle(chair_3d, scale_value=1.06, rotation_angle=0.04, n_wiggles=2),
                        Indicate(budget_dial.value_mob, scale_factor=1.14, color=GOLD),
                        Wiggle(link_rig.spark, scale_value=1.18, rotation_angle=0.08, n_wiggles=3),
                    ],
                    1.15,
                    EASE.expressive,
                ),
            ],
        )


class S95MinisterSolved(ShotScene):
    """Commanding 2:3 portrait of Mohammed al-Darraji on RIGHT + animated 3-indicator status dashboard on LEFT."""

    def construct(self):
        p = CH11_PLATES.bleed(
            "pexels_3778622.jpg",
            side="left",
            frac=0.44,
            darken=0.56,
            tint=0.44,
            focus=(0.5, 0.45),
            z_index=-10,
        )
        g = rtl_grid(bottom_floor=-2.79)
        hdr = g.header_zone("شنو انحل؟ شنو بقى؟", accent=GOLD, title_size=58)

        minister_portrait = framed_portrait_clean(
            "darraji",
            width=2.893,
            height=4.34,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.22),
        )
        minister_caption = ar("محمد الدراجي", size=38, color=C.GOLD_LIGHT)
        minister = Group(minister_portrait, minister_caption).arrange(DOWN, buff=0.04)

        divider = _v_divider(height=3.6, color=GOLD, opacity=0.48)

        # 3-Indicator Status Dashboard (crisp accent bar + label + live status meter)
        s1 = _editorial_line("صار إلها وزير يمثلها", TEAL, max_width=6.30, size=38, color=C.TEAL_LIGHT)
        m1 = _mini_meter(0.95, TEAL, width=5.80, height=0.14)
        b1 = rtl_stack(s1, m1, buff=0.10, aligned_edge=RIGHT)

        s2 = _editorial_line("بلا قانون خاص منشور", GOLD, max_width=6.30, size=38, color=CREAM)
        m2 = _mini_meter(0.20, GOLD, width=5.80, height=0.14)
        b2 = rtl_stack(s2, m2, buff=0.10, aligned_edge=RIGHT)

        s3 = _editorial_line("بلا ميزانية مستقلة", CORAL, max_width=6.30, size=38, color="#FFC8D4")
        m3 = _mini_meter(0.05, CORAL, width=5.80, height=0.14)
        b3 = rtl_stack(s3, m3, buff=0.10, aligned_edge=RIGHT)

        status_col = rtl_stack(b1, b2, b3, buff=0.28, aligned_edge=RIGHT)
        left_block = rtl_row(divider, status_col, buff=0.34)

        g.speaker_split(minister, left_block, buff=0.36, header_mob=hdr, gap=0.14)
        cine(
            self,
            p,
            hdr,
            [(minister_portrait, "grow"), (minister_caption, "rise"), (divider, "fade"), (b1, "rise"), (b2, "rise"), (b3, "pop")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        Indicate(s1.bar, scale_factor=1.18, color=TEAL),
                        Wiggle(s2.bar, scale_value=1.12, rotation_angle=0.06, n_wiggles=2),
                        Wiggle(s3.bar, scale_value=1.14, rotation_angle=0.08, n_wiggles=3),
                    ],
                    1.15,
                    EASE.expressive,
                ),
            ],
        )


class S96DedicatedMinistry(ShotScene):
    """Animated data-bridge connecting ministries on RIGHT + legislative blueprint schematic on LEFT."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s96_dedicated_ministry_case.jpg",
            darken=0.56,
            tint=0.44,
            focus=(0.5, 0.34),
            zoom=1.25,
            scrims=(("top", 0.94, 0.50), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("ليش وزارة متفرغة؟", accent=GOLD, title_size=62)

        # RIGHT: Animated Ministry Data-Bridge Diagram (direct unboxed glyphs)
        min_a = _direct_icon("building-fill", TEAL, height=0.68, bg=C.BG)
        min_b = _direct_icon("hdd-network-fill", SKY, height=0.68, bg=C.BG)
        bridge_line = _mark_lint_ignore(Line(LEFT * 1.15, RIGHT * 1.15, color=TEAL, stroke_width=4.2))
        bridge_arc = _mark_lint_ignore(Arc(radius=1.15, start_angle=0.18, angle=math.pi - 0.36, color=GOLD, stroke_width=2.6))
        bridge_arc.next_to(bridge_line, UP, buff=-0.12)
        bridge_pkt = _mark_lint_ignore(Dot(bridge_line.get_center(), radius=0.10, color=CREAM))
        bridge_pkt.set_stroke(TEAL, width=3.0)
        bridge_viz = rtl_row(min_a, VGroup(bridge_line, bridge_arc, bridge_pkt), min_b, buff=0.18)

        r_ttl = fit_arabic_text("ربط البيانات", max_width=4.95, size=38, color=TEAL, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        r_body = ar_paragraph("فرض التكامل وتوحيد المنصات بين الوزارات", max_width=4.95, size=38, color=CREAM)
        right_col = rtl_stack(bridge_viz, r_ttl, r_body, buff=0.22, aligned_edge=RIGHT)

        divider = _v_divider(height=3.6, color=GOLD, opacity=0.48)

        # LEFT: Legislative Blueprint Schematic (pure hairline document craft, no icon)
        bp_frame = _mark_lint_ignore(
            RoundedRectangle(
                corner_radius=0.10,
                width=4.10,
                height=1.18,
                fill_color=C.SURFACE_DEEP,
                fill_opacity=0.92,
                stroke_color=VIOLET,
                stroke_width=2.4,
            )
        )
        bp_bar = _mark_lint_ignore(Rectangle(width=3.45, height=0.08, fill_color=GOLD, fill_opacity=0.88, stroke_width=0))
        bp_lines = _mark_lint_ignore(
            VGroup(*[Line(LEFT * 1.72, RIGHT * 1.72, color=VIOLET, stroke_width=2.6, stroke_opacity=0.75) for _ in range(3)]).arrange(DOWN, buff=0.18)
        )
        bp_inner = VGroup(bp_bar, bp_lines).arrange(DOWN, buff=0.16)
        bp_viz = Group(bp_frame, bp_inner)

        l_ttl = fit_arabic_text("التشريعات", max_width=4.95, size=38, color=VIOLET, bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        l_body = ar_paragraph("تحديث القوانين المتأخرة وحسم الأطر", max_width=4.95, size=38, color=CREAM)
        left_col = rtl_stack(bp_viz, l_ttl, l_body, buff=0.22, aligned_edge=RIGHT)

        cols = rtl_row(right_col, divider, left_col, buff=0.38, aligned_edge=UP)
        g.place_in_body(cols, header_mob=hdr, gap=0.42)
        cine(
            self,
            p,
            hdr,
            [(right_col, "rise"), (divider, "fade"), (left_col, "rise")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        MoveAlongPath(bridge_pkt, bridge_line),
                        ShowPassingFlash(bridge_arc.copy().set_color(CREAM), time_width=0.5),
                        Indicate(bp_lines, scale_factor=1.06, color=VIOLET),
                    ],
                    1.15,
                    EASE.expressive,
                ),
            ],
        )


class S97SignatureLaw2012(ShotScene):
    """Monumental animated 2012→2025 (13-year) timeline track with moving needle and ticking counter."""

    def construct(self):
        p = CH11_PLATES.plate(
            "signing.jpg",
            darken=0.28,
            tint=0.46,
            blur=5,
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("قانون نام سنين", accent=GOLD, title_size=62)

        _, gap_unit = ESIGN_LAW_GAP_YEARS_AR.split(" ", 1)
        hero_num = _counter_num(13, num_decimal_places=0, size=96, color=C.GOLD_LIGHT)
        hero_unit = ar(gap_unit, size=38, color=CREAM)
        hero_top = rtl_row(hero_num, hero_unit, buff=0.18, aligned_edge=DOWN)
        hero_sub = ar("قانون بلا تعليمات", size=38, color=CREAM)
        right_hero = rtl_stack(hero_top, hero_sub, buff=0.14, aligned_edge=RIGHT)

        divider = _v_divider(height=2.0, color=GOLD, opacity=0.48)
        n_ttl = fit_arabic_text("التوقيع الإلكتروني", max_width=5.40, size=38, color="#FFD6DE", bg=C.BG, max_lines=1, aligned_edge=RIGHT, strict_single_line=True)
        n_body = ar_paragraph("أُقر عام 2012 وبقي معلّقاً بلا تعليمات تنفيذية", max_width=5.40, size=38, color=CREAM)
        note_col = rtl_stack(_accent_rule(1.5, CORAL), n_ttl, n_body, buff=0.16, aligned_edge=RIGHT)
        top_split = rtl_row(right_hero, divider, note_col, buff=0.34)

        span_start, span_end = [
            part.strip()
            for part in ESIGN_LAW_SPAN_AR.replace("—", "–").replace("-", "–").split("–", 1)
        ]
        bar = progress_bar_rtl(
            "فترة الانتظار",
            1.0,
            value_text=ar_date_range(span_start, span_end),
            color="#FFD6DE",
            width=10.8,
            height=0.26,
            label_size=38,
        )
        # Moving needle dot along the 2012 -> 2025 timeline bar
        needle_path = _mark_lint_ignore(Line(bar.track.get_right(), bar.track.get_left(), stroke_opacity=0))
        needle_dot = _mark_lint_ignore(Dot(bar.track.get_left(), radius=0.14, color=GOLD))
        needle_dot.set_stroke(CREAM, width=3.0)
        timeline_grp = Group(bar, needle_path, needle_dot)

        body = rtl_stack(top_split, timeline_grp, buff=0.28, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.38)
        cine(
            self,
            p,
            hdr,
            [(right_hero, "pop"), (divider, "fade"), (note_col, "rise"), (timeline_grp, "rise")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        ChangeDecimalToValue(hero_num, 13),
                        MoveAlongPath(needle_dot, needle_path),
                    ],
                    1.25,
                    EASE.expressive,
                ),
            ],
        )
        play_rehook_beat(self, cue_key="s97.thirteen_years")


class S98Instructions2025(ShotScene):
    """Animated official gazette ('الوقائع العراقية') decree with clean RTL numbering vs absent ministry."""

    def construct(self):
        p = CH11_PLATES.plate(
            "ch08_10/baghdad_arches_fix2.jpg",
            darken=0.72,
            tint=0.60,
            blur=3,
            scrims=(("top", 0.92, 0.48), ("bottom", 0.92, 0.58)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("منو أصدر التعليمات؟", accent=TEAL, title_size=62)

        # RIGHT (Primary): Official Gazette Decree Document on 3D seal plinth + crisp single-line caption
        gazette = _build_gazette_doc(width=5.35, height=2.95, accent=TEAL)
        gazette_plinth = Prism(dimensions=[4.80, 0.14, 0.40], fill_color=TEAL, fill_opacity=0.88, stroke_width=0)
        gazette_plinth.set_shade_in_3d(False)
        _apply_tilt(gazette_plinth, (18, 0))
        _mark_lint_ignore(gazette_plinth)
        r_cap = fit_arabic_text(
            "تعليمات · أيار 2025", max_width=5.35, size=38, color=C.TEAL_LIGHT, bg=C.BG,
            max_lines=1, aligned_edge=RIGHT, strict_single_line=True,
        )
        right_col = rtl_stack(gazette, gazette_plinth, r_cap, buff=0.18, aligned_edge=RIGHT)

        divider = _v_divider(height=3.8, color=TEAL, opacity=0.48)

        # LEFT (Secondary): Documentary absence frame with generous padding & crisp single-line facts
        ghost_box = _mark_lint_ignore(
            RoundedRectangle(
                corner_radius=0.14,
                width=4.65,
                height=1.24,
                fill_color=C.SURFACE_DEEP,
                fill_opacity=0.78,
                stroke_color=CORAL,
                stroke_width=2.4,
                stroke_opacity=0.82,
            )
        )
        ghost_bar = _mark_lint_ignore(
            Rectangle(width=0.075, height=0.52, fill_color=CORAL, fill_opacity=0.95, stroke_width=0)
        )
        ghost_lbl = fit_arabic_text(
            "غير موجودة",
            max_width=3.65,
            size=38,
            color=CREAM,
            bg=C.SURFACE_DEEP,
            max_lines=1,
            aligned_edge=RIGHT,
            strict_single_line=True,
        )
        ghost_row = rtl_row(ghost_bar, ghost_lbl, buff=0.20)
        ghost_row.match_x(ghost_box).match_y(ghost_box)
        ghost_viz = Group(ghost_box, ghost_row)

        l_ttl = fit_arabic_text(
            "الوزارة الجديدة", max_width=4.65, size=40, color="#FFC8D4", bg=C.BG,
            max_lines=1, aligned_edge=RIGHT, strict_single_line=True,
        )
        l_pt1 = _editorial_line("لم تكن قائمة", CORAL, max_width=4.65, size=38)
        l_pt2 = _editorial_line("سبقت التأسيس", GOLD, max_width=4.65, size=38)
        left_col = rtl_stack(ghost_viz, l_ttl, l_pt1, l_pt2, buff=0.22, aligned_edge=RIGHT)

        cols = rtl_row(right_col, divider, left_col, buff=0.60, aligned_edge=UP)
        g.place_in_body(cols, header_mob=hdr, gap=0.40)
        cine(
            self,
            p,
            hdr,
            [(right_col, "pop"), (divider, "fade"), (left_col, "rise")],
            fg_motion=[
                ("pulse", gazette_plinth, {"base_opacity": 0.65, "amp": 0.25, "freq": 2.0}),
            ],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        Indicate(gazette.stamp, scale_factor=1.12, color=GOLD),
                        Indicate(ghost_lbl, scale_factor=1.08, color=CORAL),
                    ],
                    1.05,
                    EASE.expressive,
                ),
            ],
        )


class S99MarketActivation(ShotScene):
    """Animated market-activation curve on 3D plinth vs extruded 3D legislation pillar with generous divider padding."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s99_market_esignature_activation.jpg",
            darken=0.58,
            tint=0.44,
            blur=3,
            scrims=(("top", 0.92, 0.46), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("التشريع وحده ما يكفي", accent=GOLD, title_size=60)

        # RIGHT (Primary): 3D Legislation Pillar + single-line status facts
        leg_3d = Prism(dimensions=[4.30, 0.26, 0.44], fill_color=TEAL, fill_opacity=0.92, stroke_width=0)
        leg_3d.set_shade_in_3d(False)
        _apply_tilt(leg_3d, (16, -10))
        _mark_lint_ignore(leg_3d)
        r_ttl = fit_arabic_text(
            "التشريع", max_width=4.45, size=42, color=C.TEAL_LIGHT, bg=C.BG,
            max_lines=1, aligned_edge=RIGHT, strict_single_line=True,
        )
        r_meter = _mini_meter(1.0, TEAL, width=4.35, height=0.14)
        r_pt1 = _editorial_line("القانون موجود", TEAL, max_width=4.65, size=38)
        r_pt2 = _editorial_line("تعليمات 2025", SKY, max_width=4.65, size=38)
        right_col = rtl_stack(leg_3d, r_ttl, r_meter, r_pt1, r_pt2, buff=0.24, aligned_edge=RIGHT)

        divider = _v_divider(height=3.8, color=GOLD, opacity=0.48)

        # LEFT (Secondary): Market Adoption Curve Diagram on 3D axis plinth + live flow packets
        axis_h = _mark_lint_ignore(Line(LEFT * 2.05, RIGHT * 2.05, color=C.BORDER, stroke_width=2.6))
        axis_v = _mark_lint_ignore(Line(DOWN * 0.68, UP * 0.68, color=C.BORDER, stroke_width=2.6))
        axis_v.align_to(axis_h, RIGHT).align_to(axis_h, DOWN)
        flat_curve = _mark_lint_ignore(
            DashedLine(
                axis_h.get_right() + UP * 0.28,
                axis_h.get_left() + UP * 0.44,
                color=CORAL,
                stroke_width=4.0,
                dash_length=0.18,
            )
        )
        curve_flow_path = _mark_lint_ignore(
            Line(
                axis_h.get_right() + UP * 0.28,
                axis_h.get_left() + UP * 0.44,
                stroke_opacity=0,
            )
        )
        curve_pkts = attach_fg_flow_packets(self, curve_flow_path, color=GOLD, count=3, radius=0.065, speed=0.45)
        chart_base = Prism(dimensions=[4.20, 0.14, 0.36], fill_color=C.SURFACE_DEEP, fill_opacity=0.95, stroke_width=0)
        chart_base.set_shade_in_3d(False)
        _apply_tilt(chart_base, (18, 0))
        chart_base.next_to(axis_h, DOWN, buff=0.08)
        _mark_lint_ignore(chart_base)
        chart_viz = Group(chart_base, axis_h, axis_v, flat_curve, curve_flow_path, curve_pkts)

        l_ttl = fit_arabic_text(
            "السوق؟", max_width=4.65, size=42, color="#FFC8D4", bg=C.BG,
            max_lines=1, aligned_edge=RIGHT, strict_single_line=True,
        )
        l_pt1 = _editorial_line("أثره غير معلوم", CORAL, max_width=4.65, size=38)
        l_pt2 = _editorial_line("العبرة بالتطبيق", GOLD, max_width=4.65, size=38)
        left_col = rtl_stack(chart_viz, l_ttl, l_pt1, l_pt2, buff=0.22, aligned_edge=RIGHT)

        cols = rtl_row(right_col, divider, left_col, buff=0.60, aligned_edge=UP)
        g.place_in_body(cols, header_mob=hdr, gap=0.40)
        cine(
            self,
            p,
            hdr,
            [(right_col, "rise"), (divider, "fade"), (left_col, "pop")],
            fg_motion=[
                ("float", leg_3d, {"amp": 0.035, "freq": 1.5}),
            ],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        Indicate(r_meter, scale_factor=1.06, color=TEAL),
                        ShowPassingFlash(flat_curve.copy().set_color(GOLD), time_width=0.5),
                    ],
                    1.15,
                    EASE.expressive,
                ),
            ],
        )


class S100CompetitorNotUnifier(ShotScene):
    """Animated 3-agency orbit/collision diagram (الاتصالات، الإعلام، المركزي) with conflict arcs."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s100_competitor_not_unifier.jpg",
            darken=0.44,
            tint=0.46,
            blur=2,
            zoom=1.35,
            focus=(0.5, 0.54),
            scrims=(("top", 0.92, 0.48), ("bottom", 0.94, 0.56)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("إذا وحّد… ما نافس", accent=GOLD, title_size=62)

        c1 = _node_pillar("broadcast", "الاتصالات", "البنية التحتية", "#B8E6FF", max_width=3.35, title_size=38)
        c2 = _node_pillar("hdd-stack-fill", "الإعلام", "التنظيم", "#E2D9FF", max_width=2.95, title_size=38)
        c3 = _node_pillar("bank", "المركزي", "المدفوعات", C.TEAL_LIGHT, max_width=3.15, title_size=38)

        # Animated conflict / collision arcs between the 3 agencies
        arc1 = _mark_lint_ignore(CurvedArrow(RIGHT * 0.40, LEFT * 0.40, angle=0.55, color=CORAL, stroke_width=3.2))
        arc2 = _mark_lint_ignore(CurvedArrow(RIGHT * 0.40, LEFT * 0.40, angle=0.55, color=CORAL, stroke_width=3.2))
        row = rtl_row(c1, arc1, c2, arc2, c3, buff=0.12)

        verdict = _bottom_strip(
            "منافسة الجهات القائمة تضعف الحجة",
            C.GOLD_LIGHT,
            width=10.8,
            size=38,
        )
        body = rtl_stack(row, verdict, buff=0.42, aligned_edge=RIGHT)
        g.place_in_body(body, header_mob=hdr, gap=0.42)
        cine(
            self,
            p,
            hdr,
            [(c1, "pop"), (arc1, "create"), (c2, "pop"), (arc2, "create"), (c3, "pop"), (verdict, "rise")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        ShowPassingFlash(arc1.copy().set_color(GOLD), time_width=0.5),
                        ShowPassingFlash(arc2.copy().set_color(GOLD), time_width=0.5),
                        Wiggle(c2.badge, scale_value=1.12, rotation_angle=0.06, n_wiggles=3),
                    ],
                    1.15,
                    EASE.expressive,
                ),
            ],
        )


class S101PowersUnsettled(ShotScene):
    """Animated 3-column jurisdictional Venn/boundary map showing contested overlaps."""

    def construct(self):
        p = CH11_PLATES.plate(
            "s101_central_bank_monetary.jpg",
            darken=0.44,
            tint=0.46,
            blur=3,
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.54)),
            z_index=-10,
        )
        g = rtl_grid()
        hdr = g.header_zone("الصلاحيات مو محسومة", accent=CORAL, title_size=62)

        # Overlapping Venn / Boundary Rings showing contested jurisdictional overlaps
        r_sky = _mark_lint_ignore(Circle(radius=0.80, fill_color=SKY, fill_opacity=0.20, stroke_color=SKY, stroke_width=3.2))
        r_teal = _mark_lint_ignore(Circle(radius=0.80, fill_color=TEAL, fill_opacity=0.20, stroke_color=TEAL, stroke_width=3.2))
        r_coral = _mark_lint_ignore(Circle(radius=0.80, fill_color=CORAL, fill_opacity=0.24, stroke_color=CORAL, stroke_width=3.2))
        venn = Group(r_coral, r_teal, r_sky).arrange(RIGHT, buff=-0.40)

        # Contested overlap intersection dots (clean geometry, no circle icon badges)
        warn1 = _mark_lint_ignore(Dot(radius=0.10, color=GOLD).set_stroke(CREAM, width=2.4))
        warn2 = _mark_lint_ignore(Dot(radius=0.10, color=CORAL).set_stroke(CREAM, width=2.4))
        warns = rtl_row(warn1, warn2, buff=1.08)
        venn_map = Group(venn, warns)

        # 3 crisp typographic agency columns beneath the overlapping Venn rings (no redundant icons)
        c1 = _node_pillar(None, "الاتصالات", "الشبكات", "#B8E6FF", max_width=3.20, title_size=38)
        c2 = _node_pillar(None, "المركزي", "المدفوعات", C.TEAL_LIGHT, max_width=3.20, title_size=38)
        c3 = _node_pillar(None, "المسودة", "غير منشورة", "#FFC8D4", max_width=3.20, title_size=38)
        labels = rtl_row(c1, c2, c3, buff=0.50, aligned_edge=UP)

        body = Group(venn_map, labels).arrange(DOWN, buff=0.14)
        g.place_in_body(body, header_mob=hdr, gap=0.36)
        cine(
            self,
            p,
            hdr,
            [(venn, "grow"), (warns, "pop"), (c1, "rise"), (c2, "rise"), (c3, "pop")],
            **_hdr_kw(g, hdr),
        )
        _play_live_beats(
            self,
            p,
            lambda: [
                (
                    [
                        Wiggle(warn1, scale_value=1.18, rotation_angle=0.08, n_wiggles=3),
                        Wiggle(warn2, scale_value=1.18, rotation_angle=0.08, n_wiggles=3),
                        Indicate(r_coral, scale_factor=1.06, color=CORAL),
                    ],
                    1.15,
                    EASE.expressive,
                ),
            ],
        )
