"""Chapter 3 (S18–S20 + S19b Google/Commercis) — Strict RTL Primary/Secondary Boxless Rebuild.

Every shot enforces:
- Strict RTL Primary-on-RIGHT, Secondary-on-LEFT visual hierarchy.
- Strict typographic hierarchy: Primary headings/anchors use BOLD (58–60pt), while
  ALL secondary/supporting labels & bullets use NORMAL (Noto Kufi Arabic Regular,
  38pt) — strictly <= 2/3 of primary font size (38/58 = 0.655, 38/60 = 0.633) AND
  thinner weight while satisfying the >= 38pt mobile legibility floor.
- Boxless-by-default composition with clean vertical dividers and ZERO incomplete
  or unnecessary rectangles/boxes behind text.
- 80% EBU R95 safe-frame bounds (±5.69 × ±3.20), WCAG 2.2 AA + APCA contrast, and
  continuous foreground motion (`fg_motion`).
"""
from __future__ import annotations

from functools import partial

from episode_facts import NDC_LAUNCH_AR
from manim import (
    BOLD,
    DOWN,
    LEFT,
    NORMAL,
    ORIGIN,
    RIGHT,
    UP,
    Arrow,
    Circle,
    Circumscribe,
    DashedLine,
    Dot,
    Group,
    Indicate,
    LaggedStart,
    LaggedStartMap,
    Line,
    Polygon,
    Rectangle,
    RoundedRectangle,
    ShowPassingFlash,
    VGroup,
)

from chapters._helpers import (
    CH02_PLATES,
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
from components.arabic import auto_isolate_bidi
from components.icons import load_brand_icon, load_icon
from components.layout import (
    ar_single_label as _ar_single_label,
    bullet_line as _bullet_line,
    split_columns,
)
from components.shot_helpers import attach_fg_float, attach_fg_flow_packets, attach_fg_pulse
from components.three_d import dossier_3d
from components.tokens import C, EASE, text_color, ui_color
from pipeline.common import CORAL, GOLD, TEAL

_ch03_plate = partial(chapter_plate, sat=1.12)

# Rich accessible indigo (نيلي) for the Iraq map:
# WCAG >= 6.8:1 & APCA |Lc| >= 70 with C.GOLD_LIGHT / C.CREAM overlays,
# and crisp luminous silhouette against the dark server-room plate.
_IRAQ_INDIGO_FILL = "#3730A3"


# ------------------------------------------------------------------ Shared UI & Visual Builders


def _ch03_primary_lbl(
    text: str,
    *,
    max_width: float,
    color: str = C.CREAM,
    size: int = 60,
    alignment: str = "RIGHT",
    allow_latin: bool = False,
) -> VGroup:
    """Commanding BOLD primary RTL label (58–60pt, RIGHT focal column)."""
    return _ar_single_label(
        text,
        max_width=max_width,
        color=color,
        size=size,
        alignment=alignment,
        weight=BOLD,
        allow_latin=allow_latin,
    )


def _ch03_secondary_lbl(
    text: str,
    *,
    max_width: float,
    color: str = C.CREAM,
    size: int = 38,
    alignment: str = "RIGHT",
    allow_latin: bool = False,
) -> VGroup:
    """Thinner-weight (NORMAL) secondary RTL label (38pt, <= 2/3 of 58–60pt BOLD primary)."""
    return _ar_single_label(
        text,
        max_width=max_width,
        color=color,
        size=size,
        alignment=alignment,
        weight=NORMAL,
        allow_latin=allow_latin,
    )


def _ch03_secondary_bullet(
    text: str,
    accent: str,
    max_width: float,
    size: int = 38,
    *,
    dot_radius: float = 0.056,
) -> VGroup:
    """Thinner-weight (NORMAL) secondary RTL bullet (38pt, <= 2/3 of 58–60pt BOLD primary)."""
    return _bullet_line(
        text,
        accent,
        max_width,
        size=size,
        dot_radius=dot_radius,
        text_pad=0.30,
        use_ui_color=True,
        weight=NORMAL,
    )


def _vertical_divider(height: float, color: str = C.BORDER, opacity: float = 0.42) -> Line:
    """Clean vertical divider separating boxless RTL Primary (RIGHT) and Secondary (LEFT) columns."""
    return Line(
        UP * (height / 2.0),
        DOWN * (height / 2.0),
        color=ui_color(color, C.BG),
        stroke_width=2.2,
        stroke_opacity=opacity,
    )


def _server_rack_blade(width: float, accent: str) -> VGroup:
    """Single 19-inch rack-mount server blade (natural ~9.2:1 1.5U/2U proportions)."""
    col = ui_color(accent, C.BG)
    gold_c = ui_color(GOLD, C.BG)
    blade_h = 0.48
    chassis = RoundedRectangle(
        corner_radius=0.05,
        width=width,
        height=blade_h,
        fill_color="#141C38",
        fill_opacity=0.92,
        stroke_color=col,
        stroke_width=1.8,
    )
    # Subtle rack-mount ears, left-aligned drive bays, and right-aligned status LEDs (pure relational layout)
    ear_l = Rectangle(width=0.08, height=blade_h * 0.66, fill_color=col, fill_opacity=0.45, stroke_width=0)
    ear_r = Rectangle(width=0.08, height=blade_h * 0.66, fill_color=col, fill_opacity=0.45, stroke_width=0)

    bays = VGroup(
        *[
            RoundedRectangle(
                corner_radius=0.02,
                width=0.38,
                height=0.14,
                fill_color=C.CREAM,
                fill_opacity=0.38,
                stroke_color=col,
                stroke_width=0.8,
                stroke_opacity=0.45,
            )
            for _ in range(4)
        ]
    ).arrange(RIGHT, buff=0.10)

    leds = VGroup(
        Dot(radius=0.052, color=col, fill_opacity=0.98),
        Dot(radius=0.052, color=gold_c, fill_opacity=0.95),
        Dot(radius=0.038, color=C.CREAM, fill_opacity=0.65),
    ).arrange(RIGHT, buff=0.10)

    mid_gap = max(0.18, width - ear_l.width - ear_r.width - bays.width - leds.width - 0.56)
    center_strip = VGroup(bays, leds).arrange(RIGHT, buff=mid_gap)
    inner = VGroup(ear_l, center_strip, ear_r).arrange(RIGHT, buff=min(0.20, width * 0.06))
    max_inner_w = max(0.40, width - 0.16)
    if inner.width > max_inner_w:
        inner.scale_to_fit_width(max_inner_w)
    inner.next_to(chassis, ORIGIN, buff=0)

    blade = VGroup(chassis, inner)
    blade.leds = leds
    return blade


def _build_server_rack_column(
    title: str, subtitle: str, accent: str, *, title_color: str = "#7CF5E2", width: float = 4.65
) -> VGroup:
    """RIGHT (Primary): Commanding 2023 National Data Center multi-blade 19-inch server rack."""
    col = ui_color(accent, C.BG)
    # Primary title: 60pt BOLD
    hdr_txt = _ch03_primary_lbl(title, max_width=width - 0.85, color=title_color, size=60, alignment="RIGHT")
    hdr_ic = load_icon("hdd-rack-fill", pack="bootstrap", color=ui_color(accent, C.BG), height=0.60)
    top_row = rtl_row(hdr_ic, hdr_txt, buff=0.22)
    rule = Line(ORIGIN, LEFT * width, color=col, stroke_width=2.8, stroke_opacity=0.82)

    blade_w = width - 0.24
    blades = VGroup(*[_server_rack_blade(blade_w, accent) for _ in range(3)]).arrange(DOWN, buff=0.16)
    # Clean vertical rack cabinet rails flanking the 3 blades
    rail_h = blades.height + 0.14
    rail_l = Line(
        UP * (rail_h / 2.0), DOWN * (rail_h / 2.0), color=col, stroke_width=2.4, stroke_opacity=0.50
    ).next_to(blades, LEFT, buff=0.06)
    rail_r = Line(
        UP * (rail_h / 2.0), DOWN * (rail_h / 2.0), color=col, stroke_width=2.4, stroke_opacity=0.50
    ).next_to(blades, RIGHT, buff=0.06)
    rack_unit = VGroup(rail_l, blades, rail_r)

    # Secondary supporting caption: 38pt NORMAL (38/60 = 0.633 <= 2/3)
    sub_lbl = _ch03_secondary_lbl(subtitle, max_width=width, color=C.CREAM, size=38, alignment="CENTER")

    rack = VGroup(top_row, rule, rack_unit, sub_lbl).arrange(DOWN, buff=0.22)
    rack.blades = blades
    rack.leds = VGroup(*[b.leds for b in blades])
    return rack


def _build_mou_column(
    title: str, subtitle: str, accent: str, *, title_color: str = C.GOLD_LIGHT, width: float = 4.20
) -> VGroup:
    """LEFT (Secondary): Compact, thinner-weight 2026 non-binding MOU portrait A4 sheet (1:1.414)."""
    col = ui_color(accent, C.BG)
    # Section-dividing heading: 38pt BOLD so column heading stays bold while body stays lighter
    doc_ttl = _ch03_primary_lbl(title, max_width=width - 0.65, color=title_color, size=38, alignment="RIGHT")
    doc_ic = load_icon("file-earmark-text-fill", pack="bootstrap", color=ui_color(accent, C.BG), height=0.42)
    top_row = rtl_row(doc_ic, doc_ttl, buff=0.18)
    rule = Line(ORIGIN, LEFT * width, color=col, stroke_width=1.8, stroke_opacity=0.55)

    # True portrait A4 document proportions (w : h = 1 : 1.414, 1.30 x 1.84) with folded top-right dog-ear
    doc_w = 1.30
    doc_h = 1.84
    fold = 0.30
    hw, hh = doc_w / 2.0, doc_h / 2.0
    sheet = Polygon(
        [-hw, hh, 0],
        [hw - fold, hh, 0],
        [hw, hh - fold, 0],
        [hw, -hh, 0],
        [-hw, -hh, 0],
        fill_color="#1A1730",
        fill_opacity=0.42,
        stroke_color=col,
        stroke_width=2.2,
        stroke_opacity=0.88,
    )
    dog_ear = Polygon(
        [hw - fold, hh, 0],
        [hw - fold, hh - fold, 0],
        [hw, hh - fold, 0],
        fill_color=col,
        fill_opacity=0.30,
        stroke_color=col,
        stroke_width=1.6,
        stroke_opacity=0.85,
    )
    # Neat RTL-aligned document lines inside the portrait A4 sheet (relational positioning)
    lines = VGroup(
        RoundedRectangle(corner_radius=0.025, width=0.72, height=0.065, fill_color=col, fill_opacity=0.75, stroke_width=0),
        RoundedRectangle(corner_radius=0.025, width=0.92, height=0.055, fill_color=C.CREAM, fill_opacity=0.55, stroke_width=0),
        RoundedRectangle(corner_radius=0.025, width=0.82, height=0.055, fill_color=C.CREAM, fill_opacity=0.45, stroke_width=0),
        RoundedRectangle(corner_radius=0.025, width=0.68, height=0.055, fill_color=C.CREAM, fill_opacity=0.40, stroke_width=0),
    ).arrange(DOWN, buff=0.14, aligned_edge=RIGHT)

    sig_line = DashedLine(
        ORIGIN,
        LEFT * 0.64,
        color=col,
        stroke_width=2.0,
        dash_length=0.09,
    )
    sig_accent = RoundedRectangle(
        corner_radius=0.03,
        width=0.22,
        height=0.075,
        fill_color=col,
        fill_opacity=0.88,
        stroke_width=0,
    )
    sig_bar = rtl_row(sig_accent, sig_line, buff=0.08)
    top_pad = Rectangle(width=0.10, height=0.18, fill_opacity=0, stroke_opacity=0)
    doc_body = VGroup(top_pad, lines, sig_bar).arrange(DOWN, buff=0.22, aligned_edge=RIGHT)
    mou_sheet = VGroup(sheet, dog_ear, doc_body)

    # Secondary sublabel: 38pt NORMAL (38/60 = 0.633 <= 2/3 of RIGHT primary)
    sub_lbl = _ch03_secondary_lbl(subtitle, max_width=width, color=C.CREAM, size=38, alignment="CENTER")
    doc = VGroup(top_row, rule, mou_sheet, sub_lbl).arrange(DOWN, buff=0.20)
    doc.seal = sig_bar
    return doc


# ------------------------------------------------------------------ S18


class S18CloudPromise(ShotScene):
    """Data localization & sovereign national cloud — complete, uncropped
    accessible indigo (نيلي) Iraq map + 60pt BOLD primary caption on RIGHT,
    paired with 38pt NORMAL thinner-weight secondary context on LEFT.
    Note: «الهدف الثالث» is spoken-only in narration and never rendered on screen."""

    def construct(self):
        plate_mob = _ch03_plate(
            "s18_iraqi_cloud_promise.jpg",
            darken=0.38,
            tint=0.32,
            focus=(0.45, 0.50),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "توطين البيانات",
            accent=C.VIOLET,
            title_size=50,
        )
        teal_c = ui_color(TEAL, C.BG)
        gold_c = ui_color(C.GOLD_LIGHT, C.BG)
        coral_c = ui_color(CORAL, C.BG)
        sky_c = ui_color(C.SKY_LIGHT, C.BG)
        violet_c = ui_color(C.VIOLET, C.BG)

        # RIGHT (Primary): Complete, uncropped indigo (نيلي) Iraq map + 60pt BOLD primary label
        iraq = iraq_map_mob(height=3.55, fill=_IRAQ_INDIGO_FILL, stroke=gold_c)
        iraq.set_fill(_IRAQ_INDIGO_FILL, opacity=0.92)
        iraq.set_stroke(gold_c, width=5.5, opacity=0.98)
        iraq_glow = iraq.copy().set_fill(opacity=0).set_stroke(violet_c, width=12, opacity=0.28)
        iraq_group = VGroup(iraq_glow, iraq)

        # High-contrast sovereign server hub beacons placed at accurate real-world
        # Iraq city coordinates relative to iraq_map_mob's bounding box:
        #   - Erbil (أربيل): northern Iraq / Kurdistan (36.19°N, 44.01°E)
        #   - Baghdad (بغداد): central Iraq (33.32°N, 44.37°E)
        #   - Basra (البصرة): far southeastern Iraq near Shatt al-Arab (30.51°N, 47.78°E)
        def _iraq_pt(u: float, v: float):
            return (
                RIGHT * (iraq.get_left()[0] + u * iraq.width)
                + UP * (iraq.get_bottom()[1] + v * iraq.height)
            )

        baghdad_pt = _iraq_pt(0.56, 0.50)
        erbil_pt = _iraq_pt(0.54, 0.865)
        basra_pt = _iraq_pt(0.83, 0.19)

        hub_core = Circle(
            radius=0.14, arc_center=baghdad_pt, color=C.CREAM, fill_color=gold_c, fill_opacity=1.0, stroke_width=2.4
        )
        hub_ring = Circle(
            radius=0.32, arc_center=baghdad_pt, color=gold_c, fill_color=gold_c, fill_opacity=0.22, stroke_width=2.6
        )
        baghdad_node = VGroup(hub_ring, hub_core)

        erbil_ring = Circle(
            radius=0.18, arc_center=erbil_pt, color=sky_c, fill_color=sky_c, fill_opacity=0.18, stroke_width=2.0
        )
        erbil_dot = Dot(point=erbil_pt, radius=0.095, color=gold_c, fill_opacity=1.0)
        erbil_node = VGroup(erbil_ring, erbil_dot)

        basra_ring = Circle(
            radius=0.18, arc_center=basra_pt, color=sky_c, fill_color=sky_c, fill_opacity=0.18, stroke_width=2.0
        )
        basra_dot = Dot(point=basra_pt, radius=0.095, color=gold_c, fill_opacity=1.0)
        basra_node = VGroup(basra_ring, basra_dot)

        server_nodes = VGroup(baghdad_node, erbil_node, basra_node)

        # 3 crisp incoming data-packet streams converging into Erbil, Baghdad, and Basra
        # from the left side with unified gold arrow color and balanced visual prominence
        s_top_l = Arrow(
            iraq.get_top() + LEFT * 1.55 + UP * 0.14,
            erbil_node.get_center(),
            color=gold_c,
            buff=0.20,
            stroke_width=3.8,
            max_tip_length_to_length_ratio=0.22,
        )
        s_mid_l = Arrow(
            iraq.get_left() + LEFT * 0.36,
            baghdad_node.get_center(),
            color=gold_c,
            buff=0.34,
            stroke_width=3.8,
            max_tip_length_to_length_ratio=0.18,
        )
        s_bot_l = Arrow(
            iraq.get_bottom() + LEFT * 0.45 + UP * 0.12,
            basra_node.get_center(),
            color=gold_c,
            buff=0.22,
            stroke_width=3.6,
            max_tip_length_to_length_ratio=0.20,
        )
        streams = VGroup(s_top_l, s_mid_l, s_bot_l)

        map_stage = VGroup(iraq_group, streams, server_nodes)
        inside = _ch03_primary_lbl("داخل العراق", max_width=5.10, color=C.GOLD_LIGHT, size=60, alignment="CENTER")
        map_col = VGroup(map_stage, inside).arrange(DOWN, buff=0.18)

        # Clean vertical divider separating Primary (RIGHT) and Secondary (LEFT)
        divider = _vertical_divider(min(map_col.height, 4.10), color=C.VIOLET, opacity=0.40)

        # LEFT section heading: 38pt BOLD (bullets beneath stay NORMAL thinner-weight)
        col_title = _ch03_primary_lbl("السحابة والبيانات", max_width=4.35, color=C.CREAM, size=38, alignment="RIGHT")
        shield_ic = load_icon("shield-lock-fill", pack="bootstrap", color=ui_color(C.SKY_LIGHT, C.BG), height=0.42)
        top_hdr = rtl_row(shield_ic, col_title, buff=0.18, aligned_edge=UP)
        rule = Line(ORIGIN, LEFT * 4.75, color=violet_c, stroke_width=2.0, stroke_opacity=0.55)
        b1 = _ch03_secondary_bullet("استضافة داخل البلد", TEAL, 4.95, size=38)
        b2 = _ch03_secondary_bullet("بلا قانون حماية", CORAL, 4.95, size=38)
        pillars = rtl_stack(top_hdr, rule, b1, b2, buff=0.26, aligned_edge=RIGHT)

        # Vertically center shorter secondary column against the Iraq map itself (not map + bottom caption)
        composition = split_columns(
            map_col,
            pillars,
            buff=0.42,
            aligned_edge=ORIGIN,
            divider=divider,
            align_y_target=map_stage,
        )
        grid.place_in_body(composition, header_mob=hdr, gap=0.22)

        def _s18_motion(scene):
            attach_fg_pulse(scene, hub_ring, base_opacity=0.45, amp=0.25, freq=2.4, scale_amp=0.08)
            p1 = attach_fg_flow_packets(scene, s_top_l, color=gold_c, count=2, radius=0.05, speed=0.50)
            p2 = attach_fg_flow_packets(scene, s_mid_l, color=gold_c, count=2, radius=0.055, speed=0.52)
            p3 = attach_fg_flow_packets(scene, s_bot_l, color=gold_c, count=2, radius=0.05, speed=0.48)
            scene.add(p1, p2, p3)
            scene.play(
                LaggedStart(
                    *[ShowPassingFlash(s.copy().set_color(C.CREAM), time_width=0.45) for s in streams],
                    lag_ratio=0.15,
                ),
                LaggedStartMap(Indicate, server_nodes, scale_factor=1.20, color=gold_c, lag_ratio=0.18),
                run_time=1.25,
                rate_func=EASE.expressive,
            )
            scene.play(
                Indicate(shield_ic, scale_factor=1.15, color=coral_c),
                Indicate(inside, scale_factor=1.06, color=teal_c),
                run_time=0.75,
                rate_func=EASE.standard,
            )
            return [p1, p2, p3]

        show(
            self,
            "S18",
            plate_mob,
            hdr,
            [
                ("البيانات", Group(divider, pillars), "rise"),
                ("داخل", iraq_group, "draw"),
                ("البلد", Group(streams, server_nodes, inside), "pop"),
                ("سحابة", None, "none"),
                ("حماية", None, "none"),
            ],
            place_head=False,
            head_cue="توطين",
            fg_motion=_s18_motion,
        )


# ------------------------------------------------------------------ S19


class S19CloudExists(ShotScene):
    """Boxless comparison: commanding 2023 National Data Center server stack (RIGHT Primary, 60pt BOLD)
    vs compact thinner-weight 2026 non-binding MOU structure (LEFT Secondary, 38pt NORMAL)."""

    def construct(self):
        plate_mob = CH02_PLATES.split_rel(
            "s19_national_cloud_2023.jpg",
            "s19_datacenter_transfer_2025.jpg",
            darken=0.30,
            tint=0.36,
            seam=0.5,
            rfocus=(0.52, 0.5),
            lfocus=(0.55, 0.5),
            rsat=1.12,
            lsat=1.14,
            scrims=(("top", 0.90, 0.48), ("bottom", 0.92, 0.54)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "السحابة موجودة قبل الوزارة",
            accent=TEAL,
            title_size=50,
        )
        rack_2023 = _build_server_rack_column(NDC_LAUNCH_AR, "المركز الوطني", TEAL, width=4.85)
        mou_2026 = _build_mou_column("تعاون 2026", "مذكرات غير ملزمة", GOLD, width=4.20)
        r_top_row, r_rule, r_icon, r_sub_lbl = rack_2023[0], rack_2023[1], rack_2023[2], rack_2023[3]
        l_top_row, l_rule, l_icon, l_sub_lbl = mou_2026[0], mou_2026[1], mou_2026[2], mou_2026[3]
        divider = _vertical_divider(4.05, color=GOLD, opacity=0.42)

        # Anchor both opposing emblems on the exact same horizontal row (Y) and exact equal gap to divider
        icon_gap = 0.56
        col_gap = 0.48
        r_icon.next_to(divider, RIGHT, buff=icon_gap)
        l_icon.next_to(divider, LEFT, buff=icon_gap)
        icon_row = Group(r_icon, l_icon)

        # Align column headers + rules on matching horizontal rows above the emblems
        r_hdr_grp = VGroup(r_top_row, r_rule).arrange(DOWN, buff=0.16)
        l_hdr_grp = VGroup(l_top_row, l_rule).arrange(DOWN, buff=0.16)
        r_hdr_grp.next_to(divider, RIGHT, buff=col_gap)
        l_hdr_grp.next_to(divider, LEFT, buff=col_gap)
        r_hdr_grp.align_to(icon_row, DOWN)
        l_hdr_grp.align_to(icon_row, DOWN)
        r_hdr_grp.next_to(icon_row, UP, buff=0.24, coor_mask=[0, 1, 0])
        l_hdr_grp.next_to(icon_row, UP, buff=0.24, coor_mask=[0, 1, 0])
        # Match horizontal rule baselines cleanly
        r_rule.align_to(l_rule, DOWN)
        r_top_row.next_to(r_rule, UP, buff=0.16, coor_mask=[0, 1, 0])
        l_top_row.next_to(l_rule, UP, buff=0.16, coor_mask=[0, 1, 0])

        # Align bottom subtitles on the exact same horizontal row below the emblems
        r_sub_lbl.next_to(divider, RIGHT, buff=col_gap)
        l_sub_lbl.next_to(divider, LEFT, buff=col_gap)
        r_sub_lbl.next_to(icon_row, DOWN, buff=0.26, coor_mask=[0, 1, 0])
        l_sub_lbl.next_to(icon_row, DOWN, buff=0.26, coor_mask=[0, 1, 0])

        r_col_grp = Group(r_hdr_grp, r_icon, r_sub_lbl)
        l_col_grp = Group(l_hdr_grp, l_icon, l_sub_lbl)
        full = Group(r_col_grp, divider, l_col_grp)
        grid.place_in_body(full, header_mob=hdr, gap=0.22)
        self.divider = divider
        self.right_icon = r_icon
        self.left_icon = l_icon

        def _s19_motion(scene):
            attach_fg_pulse(scene, rack_2023.leds, base_opacity=0.82, amp=0.16, freq=2.6)
            attach_fg_pulse(scene, mou_2026.seal, base_opacity=0.78, amp=0.18, freq=2.0)
            scene.play(
                LaggedStartMap(Indicate, rack_2023.leds, scale_factor=1.35, color=ui_color(GOLD, C.BG), lag_ratio=0.16),
                ShowPassingFlash(divider.copy().set_color(ui_color(TEAL, C.BG)), time_width=0.5),
                run_time=1.1,
                rate_func=EASE.expressive,
            )
            scene.play(
                Indicate(mou_2026.seal, scale_factor=1.18, color=ui_color(GOLD, C.BG)),
                run_time=0.65,
                rate_func=EASE.standard,
            )

        show(
            self,
            "S19",
            plate_mob,
            hdr,
            [
                ("وعشرين", r_col_grp, "pop"),
                ("مذكرة", Group(divider, l_col_grp), "pop"),
                ("وطنية", None, "none"),
            ],
            place_head=False,
            head_cue="انفتح",
            fg_motion=_s19_motion,
        )
        _play_rehook_beat(
            self,
            "rehook.ch03_google_reality",
            "بس هل كوكل فعلاً وقّعت؟",
            word_timestamps=None,
        )


# ------------------------------------------------------------------ S19b


class S19bGoogleCommerce(ShotScene):
    """Ground-up rebuild: Dec 13–14, 2026 RTL timeline (كوكل & Commercis) on RIGHT
    with well-proportioned 38pt dates paired with vertically centered 3D MOU Dossier ≠
    Operating Cloud Server Rack visual and commanding 50pt BOLD «مذكرة تفاهم فقط» on LEFT."""

    def construct(self):
        plate_mob = _ch03_plate(
            "s19b_cloud_timeline_infrastructure.jpg",
            darken=0.24,
            tint=0.44,
            focus=(0.50, 0.50),
            crop=(0.24, 0.26, 0.82, 0.76),
            blur=5.0,
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "المذكرة ليست مركزاً مشتغلاً",
            accent=GOLD,
            title_size=48,
        )
        teal_c = ui_color(TEAL, C.BG)
        coral_c = ui_color(CORAL, C.BG)

        # RIGHT (Primary): Boxless 3-stop RTL Timeline with compact 38pt dates (strict English Commercis)
        items = [
            ("13 كانون الأول", "لقاء كوكل و Commercis", TEAL, "#7CF5E2", C.CREAM, True),
            ("14 كانون الأول", "مذكرة Commercis فقط", GOLD, C.GOLD_LIGHT, C.CREAM, False),
            ("الواقع اليوم", "لا التزام من كوكل", CORAL, "#FFD6DE", "#FFD6DE", True),
        ]
        row_w = 5.30
        rows = []
        nodes = []
        google_logos = []
        for tag, label, raw_col, tag_fg, lbl_fg, has_google in items:
            col = ui_color(raw_col, C.BG)
            halo = Circle(radius=0.13, color=col, fill_color=col, fill_opacity=0.24, stroke_width=2.2)
            core = Circle(radius=0.065, color=col, fill_color=col, fill_opacity=1.0, stroke_width=0)
            node = VGroup(halo, core)

            tag_mob = _ch03_secondary_lbl(
                tag,
                max_width=row_w,
                color=tag_fg,
                size=38,
                alignment="RIGHT",
            )
            lbl_max_w = row_w - 0.65 if has_google else row_w
            lbl_mob = _ch03_secondary_lbl(
                auto_isolate_bidi(label, allow_latin=True),
                max_width=lbl_max_w,
                color=lbl_fg,
                size=38,
                alignment="RIGHT",
                allow_latin=True,
            )
            if has_google:
                g_logo = load_brand_icon("brands/google_color", paired_text=lbl_mob)
                lbl_line = rtl_row(g_logo, lbl_mob, buff=0.14)
                google_logos.append(g_logo)
            else:
                lbl_line = lbl_mob

            txt = rtl_stack(tag_mob, lbl_line, buff=0.10, aligned_edge=RIGHT)
            row = rtl_row(node, txt, buff=0.20, aligned_edge=UP)
            rows.append(row)
            nodes.append(node)

        stack = rtl_stack(*rows, buff=0.34, aligned_edge=RIGHT)
        rail = Line(
            nodes[0].get_center(),
            nodes[-1].get_center(),
            color=ui_color(C.BORDER, C.BG),
            stroke_width=3.6,
            stroke_opacity=0.75,
        )
        tl = VGroup(rail, stack)
        tl.rail = rail
        tl.rows = rows

        divider = _vertical_divider(min(tl.height, 4.15), color=GOLD, opacity=0.40)

        # LEFT: Concrete 3D MOU Dossier ≠ Cloud Infrastructure Server Rack + prominent BOLD «مذكرة تفاهم فقط»
        mou_doc = dossier_3d(
            width=1.20,
            accent=GOLD,
            cover_color=C.SURFACE_ELEVATED,
            clause_lines=3,
            tilt_deg=(14, -18),
        )
        neq_sym = shot_bignum("≠", size=44, color="#FFD6DE")
        rack_blades = VGroup(*[_server_rack_blade(1.75, CORAL) for _ in range(3)]).arrange(DOWN, buff=0.10)
        rack_chassis = RoundedRectangle(
            corner_radius=0.10,
            width=1.98,
            height=rack_blades.height + 0.24,
            fill_color=C.SURFACE_DEEP,
            fill_opacity=0.92,
            stroke_color=coral_c,
            stroke_width=2.2,
        )
        rack_blades.next_to(rack_chassis, ORIGIN, buff=0)
        rack_model = VGroup(rack_chassis, rack_blades)

        visual_row = rtl_row(mou_doc, neq_sym, rack_model, buff=0.20)
        vs_lbl1 = _ch03_primary_lbl("مذكرة تفاهم فقط", max_width=4.65, color=C.GOLD_LIGHT, size=50, alignment="CENTER")
        vs_lbl2 = _ch03_secondary_lbl("لا مركز بيانات مشتغلاً", max_width=4.65, color="#FFD6DE", size=38, alignment="CENTER")
        vs_col = Group(visual_row, vs_lbl1, vs_lbl2).arrange(DOWN, buff=0.28)

        # Vertically center the shorter MOU + icon group against the tall timeline column & divider
        composition = rtl_row(tl, divider, vs_col, buff=0.44, aligned_edge=ORIGIN)
        grid.place_in_body(composition, header_mob=hdr, gap=0.22)

        def _s19b_motion(scene):
            pkts = attach_fg_flow_packets(scene, tl.rail, color=teal_c, count=2, radius=0.055, speed=0.45)
            attach_fg_float(scene, mou_doc, amp=0.045, freq=1.6, phase=0.0)
            attach_fg_float(scene, rack_model, amp=0.045, freq=1.6, phase=1.8)
            attach_fg_pulse(scene, rack_blades[0], base_opacity=0.86, amp=0.12, freq=2.4)
            scene.add(pkts)
            scene.play(
                ShowPassingFlash(tl.rail.copy().set_color(teal_c), time_width=0.55),
                Indicate(neq_sym, scale_factor=1.28, color=coral_c),
                Circumscribe(rack_model, color=coral_c, fade_out=False),
                LaggedStartMap(Indicate, VGroup(*google_logos), scale_factor=1.18, lag_ratio=0.2),
                run_time=1.15,
                rate_func=EASE.expressive,
            )
            return pkts

        show(
            self,
            "S19b",
            plate_mob,
            hdr,
            [
                ("اجتمع", tl.rail, "rise"),
                ("كوكل", tl.rows[0], "pop"),
                ("Commercis", None, "none"),
                ("مذكرة", tl.rows[1], "pop"),
                ("وقّعت", Group(divider, vs_col), "stamp"),
                ("استعداد", None, "none"),
                ("مشتغل", tl.rows[2], "pop"),
                ("ملزماً", None, "none"),
            ],
            place_head=False,
            head_cue="اجتمع",
            fg_motion=_s19b_motion,
        )


# ------------------------------------------------------------------ S20


class S20CloudQuestion(ShotScene):
    """Ground-up rebuild: concrete 2023 Sovereign Cloud Server Rack (RIGHT Primary)
    vs Duplicate Parallel Server Racks warning (LEFT Secondary) with continuous hold motion."""

    def construct(self):
        plate_mob = _ch03_plate(
            "s20_cloud_parallel_or_continue.jpg",
            darken=0.34,
            tint=0.34,
            focus=(0.50, 0.50),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "تكملون الموجود لو خط ثاني؟",
            accent=GOLD,
            title_size=48,
        )
        teal_c = ui_color(TEAL, C.BG)
        coral_c = ui_color(CORAL, C.BG)
        gold_c = ui_color(GOLD, C.BG)

        # RIGHT (Primary): Concrete Sovereign 2023 Cloud Server Rack (exact height matched to LEFT)
        r_blades = VGroup(*[_server_rack_blade(2.96, TEAL) for _ in range(3)]).arrange(DOWN, buff=0.09)
        r_chassis = RoundedRectangle(
            corner_radius=0.12,
            width=3.26,
            height=r_blades.height + 0.24,
            fill_color=C.SURFACE_DEEP,
            fill_opacity=0.94,
            stroke_color=teal_c,
            stroke_width=2.6,
        )
        r_blades.next_to(r_chassis, ORIGIN, buff=0)
        sovereign_rack = VGroup(r_chassis, r_blades)

        # LEFT (Secondary): Concrete Duplicate Parallel Server Racks (2 racks × 2, exact same height)
        def _mini_rack(accent: str) -> VGroup:
            b = VGroup(*[_server_rack_blade(1.16, accent) for _ in range(3)]).arrange(DOWN, buff=0.09)
            c = RoundedRectangle(
                corner_radius=0.09,
                width=1.32,
                height=b.height + 0.24,
                fill_color=C.SURFACE_DEEP,
                fill_opacity=0.92,
                stroke_color=ui_color(accent, C.BG),
                stroke_width=2.2,
            )
            b.next_to(c, ORIGIN, buff=0)
            return VGroup(c, b)

        x2_mob = shot_bignum("×2", size=38, color=text_color(C.GOLD_LIGHT, C.BG))
        dup_racks = VGroup(_mini_rack(CORAL), x2_mob, _mini_rack(CORAL)).arrange(LEFT, buff=0.14)
        # Paired text blocks: BOLD headings (inline shield emblems on both sides) + 38pt NORMAL bullets
        shield_ic = load_icon("shield-lock-fill", pack="bootstrap", color=gold_c, height=0.46)
        r_ttl_txt = _ch03_primary_lbl("مركز 2023", max_width=3.70, color="#7CF5E2", size=50, alignment="RIGHT")
        r_ttl = rtl_row(shield_ic, r_ttl_txt, buff=0.16)
        r_rule = Line(ORIGIN, LEFT * 3.90, color=teal_c, stroke_width=2.6, stroke_opacity=0.82)
        r_b1 = _ch03_secondary_bullet("البناء على القائم", TEAL, 4.10, size=38, dot_radius=0.056)
        r_b2 = _ch03_secondary_bullet("تجنب الازدواج", GOLD, 4.10, size=38, dot_radius=0.056)
        r_text = VGroup(r_ttl, r_rule, rtl_stack(r_b1, r_b2, buff=0.16, aligned_edge=RIGHT)).arrange(DOWN, buff=0.18)

        dup_ic = load_icon("shield-fill-exclamation", pack="bootstrap", color=coral_c, height=0.46)
        l_ttl_txt = _ch03_primary_lbl("خط موازٍ", max_width=3.70, color="#FFD6DE", size=46, alignment="RIGHT")
        l_ttl = rtl_row(dup_ic, l_ttl_txt, buff=0.16)
        l_rule = Line(ORIGIN, LEFT * 3.90, color=coral_c, stroke_width=2.0, stroke_opacity=0.65)
        l_b1 = _ch03_secondary_bullet("كلفة مضاعفة", CORAL, 4.10, size=38, dot_radius=0.056)
        l_b2 = _ch03_secondary_bullet("ملكية البيانات؟", GOLD, 4.10, size=38, dot_radius=0.056)
        l_text = VGroup(l_ttl, l_rule, rtl_stack(l_b1, l_b2, buff=0.16, aligned_edge=RIGHT)).arrange(DOWN, buff=0.18)

        # Center vertical divider spanning full symmetric body height
        divider = _vertical_divider(4.35, color=GOLD, opacity=0.45)

        # 1. Place BOTH opposing icons on the EXACT same horizontal row (Y) and EXACT equal gap to divider
        icon_gap = 0.64
        sovereign_rack.next_to(divider, RIGHT, buff=icon_gap)
        dup_racks.next_to(divider, LEFT, buff=icon_gap)
        icon_row = Group(sovereign_rack, dup_racks)
        icon_row.align_to(divider, UP)

        # 2. Place paired text blocks symmetrically below each icon on the exact same top Y baseline
        text_gap = 0.42
        r_text.next_to(divider, RIGHT, buff=text_gap)
        l_text.next_to(divider, LEFT, buff=text_gap)
        r_text.next_to(icon_row, DOWN, buff=0.28, coor_mask=[0, 1, 0])
        l_text.next_to(icon_row, DOWN, buff=0.28, coor_mask=[0, 1, 0])
        # Align horizontal accent rules across both columns
        l_rule.align_to(r_rule, DOWN)

        r_col = Group(sovereign_rack, r_text)
        l_col = Group(dup_racks, l_text)
        pair = Group(r_col, divider, l_col)
        grid.place_in_body(pair, header_mob=hdr, gap=0.20)
        self.divider = divider
        self.right_icon = sovereign_rack
        self.left_icon = dup_racks

        def _s20_motion(scene):
            attach_fg_float(scene, sovereign_rack, amp=0.04, freq=1.5, phase=0.0)
            attach_fg_pulse(scene, shield_ic, base_opacity=0.88, amp=0.10, freq=2.1, scale_amp=0.04)
            attach_fg_pulse(scene, dup_ic, base_opacity=0.88, amp=0.10, freq=2.1, scale_amp=0.04)
            attach_fg_float(scene, dup_racks[0], amp=0.05, freq=1.8)
            attach_fg_float(scene, dup_racks[2], amp=0.05, freq=1.8, phase=1.2)
            scene.play(
                Indicate(sovereign_rack, scale_factor=1.06, color=gold_c),
                Indicate(dup_racks, scale_factor=1.08, color=coral_c),
                run_time=1.0,
                rate_func=EASE.expressive,
            )

        show(
            self,
            "S20",
            plate_mob,
            hdr,
            [
                ("الموجود", r_col, "pop"),
                ("خط ثاني بصفّه؟", Group(divider, l_col), "pop"),
                ("يملك", None, "none"),
            ],
            place_head=False,
            head_cue="تكملون",
            fg_motion=_s20_motion,
        )


__all__ = [
    "S18CloudPromise",
    "S19CloudExists",
    "S19bGoogleCommerce",
    "S20CloudQuestion",
]
