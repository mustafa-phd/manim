"""Chapter 3 (S18–S20 + S19b Google/Commercis) — Strict RTL Primary/Secondary Boxless Rebuild.

Every shot enforces:
- Strict RTL Primary-on-RIGHT, Secondary-on-LEFT visual hierarchy.
- Strict typographic hierarchy: Primary headings/anchors use BOLD (48–56pt), while
  ALL secondary/supporting labels & bullets use NORMAL (Noto Kufi Arabic Regular,
  26pt — strictly <= 2/3 of primary heading size and >= 24pt legibility floor).
- Boxless-by-default composition with `components.layout.divider` rules.
- 80% EBU R95 safe-frame bounds (±5.69 × ±3.20, side margins <= 13%), WCAG 2.2 AA
  + APCA contrast, and >= 3 continuous foreground motion layers.
"""
from __future__ import annotations

import re
from components.icons import load_sanitized_svg_mobject, sanitize_svg_markup, validate_and_sanitize_svg_strict
from components.three_d import server_rack
from components.plates import _is_valid_cached_file
from components.shot_helpers import REAL_ROOT
from pipeline.common import _atomic_write_text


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
    Circle,
    Circumscribe,
    Group,
    Indicate,
    LaggedStart,
    LaggedStartMap,
    RoundedRectangle,
    ShowPassingFlash,
    VGroup,
)

from chapters._helpers import (
    CH02_PLATES,
    chapter_plate,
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
from components.icons import load_brand_icon
from components.layout import (
    align_rtl_columns,
    ar_single_label as _ar_single_label,
    centered_stack,
    divider as _divider,
    scaled_ar_label as _scaled_ar_label,
    scaled_bullet_line as _scaled_bullet_line,
    split_columns,
)
from components.shot_helpers import attach_fg_float, attach_fg_flow_packets, attach_fg_pulse
from components.three_d import dossier_3d
from components.tokens import C, EASE, SIZE, text_color, ui_color
from components.badges import CORAL, GOLD, TEAL

_ch03_plate = partial(chapter_plate, sat=1.12)
_IRAQ_INDIGO_FILL = C.INDIGO_MAP

_ch03_primary_lbl = partial(_ar_single_label, color=C.CREAM, size=SIZE.card_title, alignment="RIGHT", weight=BOLD)
_ch03_secondary_lbl = partial(_scaled_ar_label, color=C.CREAM, size=26, alignment="RIGHT", weight=NORMAL)
_ch03_secondary_bullet = partial(_scaled_bullet_line, dot_radius=0.056, text_pad=0.30, use_ui_color=True, weight=NORMAL, fit_via_scale=False)


def _geo_rack_glyph(color: str, *, height: float = 0.42) -> VGroup:
    """Clean geometric 3-blade server rack glyph."""
    from manim import Dot
    blades = VGroup()
    for _ in range(3):
        bar = RoundedRectangle(corner_radius=0.025, width=0.44, height=0.10, fill_color=color, fill_opacity=0.28, stroke_color=color, stroke_width=1.8)
        led = Dot(radius=0.024, color=color, fill_opacity=0.96).move_to(bar.get_right() + LEFT * 0.08)
        blades.add(VGroup(bar, led))
    blades.arrange(DOWN, buff=0.04)
    blades.scale_to_fit_height(height)
    return blades


def _geo_doc_glyph(color: str, *, height: float = 0.42) -> VGroup:
    """Clean geometric folded-corner document glyph."""
    from manim import Polygon
    body = Polygon([-0.16, 0.21, 0], [0.06, 0.21, 0], [0.16, 0.11, 0], [0.16, -0.21, 0], [-0.16, -0.21, 0], fill_color=color, fill_opacity=0.24, stroke_color=color, stroke_width=2.0)
    lines = VGroup(
        RoundedRectangle(corner_radius=0.015, width=0.20, height=0.032, fill_color=color, fill_opacity=0.90, stroke_width=0),
        RoundedRectangle(corner_radius=0.015, width=0.16, height=0.032, fill_color=color, fill_opacity=0.72, stroke_width=0),
    ).arrange(DOWN, buff=0.055).shift(DOWN * 0.04)
    g = VGroup(body, lines)
    g.scale_to_fit_height(height)
    return g


def _geo_shield_glyph(color: str, *, alert: bool = False, height: float = 0.44) -> VGroup:
    """Clean geometric shield glyph (lock dot or warning bar)."""
    from manim import Polygon, Dot
    hull = Polygon(
        [0.0, 0.24, 0], [0.20, 0.15, 0], [0.17, -0.08, 0], [0.0, -0.24, 0], [-0.17, -0.08, 0], [-0.20, 0.15, 0],
        fill_color=color, fill_opacity=0.24, stroke_color=color, stroke_width=2.4,
    )
    if alert:
        mark = VGroup(
            RoundedRectangle(corner_radius=0.015, width=0.045, height=0.15, fill_color=color, fill_opacity=0.96, stroke_width=0).shift(UP * 0.04),
            Dot(radius=0.028, color=color, fill_opacity=0.96).shift(DOWN * 0.10),
        )
    else:
        mark = VGroup(
            RoundedRectangle(corner_radius=0.02, width=0.14, height=0.11, fill_color=color, fill_opacity=0.90, stroke_width=0).shift(DOWN * 0.03),
            Circle(radius=0.045, color=color, stroke_width=2.0).shift(UP * 0.05),
        )
    g = VGroup(hull, mark)
    g.scale_to_fit_height(height)
    return g


# ------------------------------------------------------------------ S18



def iraq_map_mob(height: float = 3.4, fill: str = TEAL, stroke: str = GOLD):
    """Glowing Iraq outline isolated from the licensed NordNordWest SVG map (sanitized & atomic)."""
    src = REAL_ROOT / "extra-sources" / "s18-iraq-map-nordnordwest.svg"
    out = CH02_PLATES.cache_dir / "iraq_only.svg"
    if not _is_valid_cached_file(out):
        raw_svg = src.read_text(encoding="utf-8")
        # Strip only the exact standard W3C SVG 1.1 public DOCTYPE (no internal subset)
        # emitted by Illustrator on the licensed NordNordWest map; any custom DTD/ENTITY
        # remains rejected by validate_and_sanitize_svg_strict.
        raw_svg = re.sub(
            r'<!DOCTYPE\s+svg\s+PUBLIC\s+"-//W3C//DTD SVG 1\.1//EN"\s+"http://www\.w3\.org/Graphics/SVG/1\.1/DTD/svg11\.dtd"\s*>',
            "",
            raw_svg,
            count=1,
        )
        validated = validate_and_sanitize_svg_strict(raw_svg)
        svg = sanitize_svg_markup(validated, reject_dtd=True)
        m = re.search(r'<path[^>]*fill="#FEFEE9"[^>]*d="([^"]+)"', svg, re.S)
        if m is None:
            m = re.search(r'<path[^>]*d="([^"]+)"[^>]*fill="#FEFEE9"', svg, re.S)
        if m is None:
            raise ValueError(f"Could not isolate Iraq path from SVG: {src}")
        d = m.group(1)
        isolated = sanitize_svg_markup(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1240.172 1263.234">'
            f'<path d="{d}" fill="{TEAL}" fill-opacity="0.85" '
            f'stroke="{GOLD}" stroke-width="7" stroke-linejoin="round"/></svg>',
            reject_dtd=True,
        )
        _atomic_write_text(out, isolated, encoding="utf-8")
    mob = load_sanitized_svg_mobject(out)
    mob.scale_to_fit_height(height)
    mob.set_fill(fill, opacity=0.82)
    mob.set_stroke(stroke, width=5, opacity=0.95)
    return mob


def ch03_build_server_rack_column(
    year_txt: str,
    subtitle_txt: str,
    accent: str,
    *,
    width: float = 4.8,
):
    """Server rack column returning 4-element VGroup(top_row, rule, rack, sub_lbl) matching ch03_build_mou_column."""
    from components.layout import ar_single_label, divider, scaled_ar_label
    from components.three_d import server_rack
    from components.tokens import ui_color
    from manim import BOLD, DOWN, NORMAL, VGroup

    col = ui_color(accent, C.BG)
    yr_ttl = ar_single_label(year_txt, max_width=width - 0.65, color=col, size=40, alignment="RIGHT", weight=BOLD)
    srv_ic = _geo_rack_glyph(col, height=0.42)
    top_row = rtl_row(srv_ic, yr_ttl, buff=0.18)
    rule = divider(color=col, width=width, stroke_width=2.0, opacity=0.62)
    rack = server_rack(width=width, accent=accent, blade_count=3, mode="2d")
    sub_lbl = scaled_ar_label(subtitle_txt, max_width=width, color=C.CREAM, size=26, alignment="CENTER", weight=NORMAL)
    col_grp = VGroup(top_row, rule, rack, sub_lbl).arrange(DOWN, buff=0.20)
    col_grp.blades = rack.blades
    col_grp.leds = rack.leds
    return col_grp


def ch03_build_mou_column(
    title: str, subtitle: str, accent: str, *, title_color: str = C.GOLD_LIGHT, width: float = 4.75
):
    """LEFT (Secondary): Compact 2026 non-binding MOU portrait A4 sheet (1:1.414)."""
    from manim import BOLD, DOWN, LEFT, NORMAL, ORIGIN, RIGHT, DashedLine, Polygon, Rectangle, RoundedRectangle, VGroup
    from components.layout import ar_single_label, divider, scaled_ar_label
    from components.tokens import ui_color

    col = ui_color(accent, C.BG)
    doc_ttl = ar_single_label(title, max_width=width - 0.65, color=title_color, size=40, alignment="RIGHT", weight=BOLD)
    doc_ic = _geo_doc_glyph(col, height=0.42)
    top_row = rtl_row(doc_ic, doc_ttl, buff=0.18)
    rule = divider(color=col, width=width, stroke_width=2.0, opacity=0.62)

    doc_w, doc_h, fold = 1.34, 1.88, 0.30
    hw, hh = doc_w / 2.0, doc_h / 2.0
    sheet = Polygon(
        [-hw, hh, 0], [hw - fold, hh, 0], [hw, hh - fold, 0], [hw, -hh, 0], [-hw, -hh, 0],
        fill_color=C.PANEL_DARK, fill_opacity=0.48, stroke_color=col, stroke_width=2.2, stroke_opacity=0.88,
    )
    dog_ear = Polygon(
        [hw - fold, hh, 0], [hw - fold, hh - fold, 0], [hw, hh - fold, 0],
        fill_color=col, fill_opacity=0.30, stroke_color=col, stroke_width=1.6, stroke_opacity=0.85,
    )
    lines = VGroup(
        RoundedRectangle(corner_radius=0.025, width=0.72, height=0.065, fill_color=col, fill_opacity=0.75, stroke_width=0),
        RoundedRectangle(corner_radius=0.025, width=0.92, height=0.055, fill_color=C.CREAM, fill_opacity=0.55, stroke_width=0),
        RoundedRectangle(corner_radius=0.025, width=0.82, height=0.055, fill_color=C.CREAM, fill_opacity=0.45, stroke_width=0),
        RoundedRectangle(corner_radius=0.025, width=0.68, height=0.055, fill_color=C.CREAM, fill_opacity=0.40, stroke_width=0),
    ).arrange(DOWN, buff=0.14, aligned_edge=RIGHT)

    sig_line = DashedLine(ORIGIN, LEFT * 0.64, color=col, stroke_width=2.0, dash_length=0.09)
    sig_accent = RoundedRectangle(corner_radius=0.03, width=0.22, height=0.075, fill_color=col, fill_opacity=0.88, stroke_width=0)
    sig_bar = rtl_row(sig_accent, sig_line, buff=0.08)
    top_pad = Rectangle(width=0.10, height=0.18, fill_opacity=0, stroke_opacity=0)
    doc_body = VGroup(top_pad, lines, sig_bar).arrange(DOWN, buff=0.22, aligned_edge=RIGHT)
    mou_sheet = VGroup(sheet, dog_ear, doc_body)

    sub_lbl = scaled_ar_label(subtitle, max_width=width, color=C.CREAM, size=26, alignment="CENTER", weight=NORMAL)
    doc = VGroup(top_row, rule, mou_sheet, sub_lbl).arrange(DOWN, buff=0.20)
    doc.seal = sig_bar
    return doc


def ch03_build_s18_iraq_map_stage(indigo_fill: str = C.INDIGO_MAP):
    """Uncropped accessible indigo Iraq map + 3 city hub beacons + incoming streams for S18."""
    from manim import BOLD, DOWN, LEFT, RIGHT, UP, Arrow, Circle, Dot, VGroup
    from components.layout import ar_single_label
    from components.tokens import ui_color

    gold_c = ui_color(C.GOLD_LIGHT, C.BG)
    sky_c = ui_color(C.SKY_LIGHT, C.BG)
    violet_c = ui_color(C.VIOLET, C.BG)

    iraq = iraq_map_mob(height=3.65, fill=violet_c, stroke=gold_c)
    iraq.set_fill(violet_c, opacity=0.58)
    iraq.set_stroke(gold_c, width=5.5, opacity=0.98)
    iraq_glow = iraq.copy().set_fill(opacity=0).set_stroke(violet_c, width=12, opacity=0.28)
    iraq_group = VGroup(iraq_glow, iraq)

    def _pt(u: float, v: float):
        return RIGHT * (iraq.get_left()[0] + u * iraq.width) + UP * (iraq.get_bottom()[1] + v * iraq.height)

    baghdad_pt, erbil_pt, basra_pt = _pt(0.56, 0.50), _pt(0.54, 0.865), _pt(0.83, 0.19)
    hub_core = Circle(radius=0.14, arc_center=baghdad_pt, color=C.CREAM, fill_color=gold_c, fill_opacity=1.0, stroke_width=2.4)
    hub_ring = Circle(radius=0.32, arc_center=baghdad_pt, color=gold_c, fill_color=gold_c, fill_opacity=0.22, stroke_width=2.6)
    baghdad_node = VGroup(hub_ring, hub_core)
    erbil_node = VGroup(
        Circle(radius=0.18, arc_center=erbil_pt, color=sky_c, fill_color=sky_c, fill_opacity=0.18, stroke_width=2.0),
        Dot(point=erbil_pt, radius=0.095, color=gold_c, fill_opacity=1.0),
    )
    basra_node = VGroup(
        Circle(radius=0.18, arc_center=basra_pt, color=sky_c, fill_color=sky_c, fill_opacity=0.18, stroke_width=2.0),
        Dot(point=basra_pt, radius=0.095, color=gold_c, fill_opacity=1.0),
    )
    server_nodes = VGroup(baghdad_node, erbil_node, basra_node)

    s_top_l = Arrow(iraq.get_top() + LEFT * 1.55 + UP * 0.14, erbil_node.get_center(), color=gold_c, buff=0.20, stroke_width=2.4, max_tip_length_to_length_ratio=0.22)
    s_mid_l = Arrow(iraq.get_left() + LEFT * 0.36, baghdad_node.get_center(), color=gold_c, buff=0.34, stroke_width=2.4, max_tip_length_to_length_ratio=0.18)
    s_bot_l = Arrow(iraq.get_bottom() + LEFT * 0.45 + UP * 0.12, basra_node.get_center(), color=gold_c, buff=0.22, stroke_width=2.4, max_tip_length_to_length_ratio=0.20)
    streams = VGroup(s_top_l, s_mid_l, s_bot_l)

    map_stage = VGroup(iraq_group, streams, server_nodes)
    inside = ar_single_label("داخل العراق", max_width=5.20, color=C.GOLD_LIGHT, size=SIZE.card_title, alignment="CENTER", weight=BOLD)
    map_col = VGroup(map_stage, inside).arrange(DOWN, buff=0.18)
    map_col.iraq_group = iraq_group
    map_col.streams = streams
    map_col.server_nodes = server_nodes
    map_col.hub_ring = hub_ring
    map_col.inside = inside
    map_col.map_stage = map_stage
    return map_col


class S18CloudPromise(ShotScene):
    """Data localization & sovereign national cloud — complete, uncropped accessible indigo
    Iraq map + 42pt BOLD primary caption on RIGHT, paired with 26pt NORMAL secondary context on LEFT."""

    def construct(self):
        plate_mob = _ch03_plate(
            "s18_iraqi_cloud_promise.jpg",
            darken=0.38,
            tint=0.32,
            focus=(0.45, 0.50),
        )
        grid = rtl_grid()
        hdr = grid.header_zone("توطين البيانات", accent=C.VIOLET, title_size=SIZE.main_title)
        teal_c = ui_color(TEAL, C.BG)
        gold_c = ui_color(C.GOLD_LIGHT, C.BG)
        coral_c = ui_color(CORAL, C.BG)
        violet_c = ui_color(C.VIOLET, C.BG)

        map_col = ch03_build_s18_iraq_map_stage(_IRAQ_INDIGO_FILL)
        v_div = _divider(color=violet_c, height=min(map_col.height, 4.15), orientation="v", stroke_width=2.2, opacity=0.45)

        col_title = _ch03_primary_lbl("السحابة والبيانات", max_width=4.60, color=C.CREAM, size=40, alignment="RIGHT")
        shield_ic = _geo_shield_glyph(ui_color(C.SKY_LIGHT, C.BG), alert=False, height=0.44)
        top_hdr = rtl_row(shield_ic, col_title, buff=0.18, aligned_edge=UP)
        rule = _divider(color=violet_c, width=5.15, stroke_width=2.0, opacity=0.58)
        b1 = _ch03_secondary_bullet("استضافة داخل البلد", TEAL, 5.15, size=26)
        b2 = _ch03_secondary_bullet("بلا قانون حماية", CORAL, 5.15, size=26)
        pillars = rtl_stack(top_hdr, rule, b1, b2, buff=0.28, aligned_edge=RIGHT)

        composition = split_columns(
            map_col,
            pillars,
            buff=0.46,
            aligned_edge=ORIGIN,
            divider=v_div,
            align_y_target=map_col.map_stage,
        )
        grid.place_in_body(composition, header_mob=hdr, gap=0.22)

        def _s18_motion(scene):
            attach_fg_pulse(scene, map_col.hub_ring, base_opacity=0.45, amp=0.25, freq=2.4, scale_amp=0.08)
            attach_fg_float(scene, map_col.iraq_group, amp=0.025, freq=1.3)
            p1 = attach_fg_flow_packets(scene, map_col.streams[0], color=gold_c, count=2, radius=0.05, speed=0.50)
            p2 = attach_fg_flow_packets(scene, map_col.streams[1], color=gold_c, count=2, radius=0.055, speed=0.52)
            p3 = attach_fg_flow_packets(scene, map_col.streams[2], color=gold_c, count=2, radius=0.05, speed=0.48)
            scene.add(p1, p2, p3)
            scene.play(
                LaggedStart(
                    *[ShowPassingFlash(s.copy().set_color(C.CREAM), time_width=0.45) for s in map_col.streams],
                    lag_ratio=0.15,
                ),
                LaggedStartMap(Indicate, map_col.server_nodes, scale_factor=1.20, color=gold_c, lag_ratio=0.18),
                run_time=1.25,
                rate_func=EASE.expressive,
            )
            scene.play(
                Indicate(shield_ic, scale_factor=1.15, color=coral_c),
                Indicate(map_col.inside, scale_factor=1.06, color=teal_c),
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
                ("البيانات", Group(v_div, pillars), "rise"),
                ("داخل", map_col.iraq_group, "draw"),
                ("البلد", Group(map_col.streams, map_col.server_nodes, map_col.inside), "pop"),
                ("سحابة", None, "none"),
                ("حماية", None, "none"),
            ],
            place_head=False,
            head_cue="توطين",
            fg_motion=_s18_motion,
        )


# ------------------------------------------------------------------ S19


class S19CloudExists(ShotScene):
    """Boxless comparison: commanding 2023 National Data Center server stack (RIGHT Primary, BOLD)
    vs compact 2026 non-binding MOU portrait A4 sheet (LEFT Secondary)."""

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
        hdr = grid.header_zone("السحابة موجودة قبل الوزارة", accent=TEAL, title_size=SIZE.main_title)
        rack_2023 = ch03_build_server_rack_column(NDC_LAUNCH_AR, "المركز الوطني", TEAL, width=5.10)
        mou_2026 = ch03_build_mou_column("تعاون 2026", "مذكرات غير ملزمة", GOLD, width=4.85)
        r_top_row, r_rule, r_icon, r_sub_lbl = rack_2023[0], rack_2023[1], rack_2023[2], rack_2023[3]
        l_top_row, l_rule, l_icon, l_sub_lbl = mou_2026[0], mou_2026[1], mou_2026[2], mou_2026[3]
        v_div = _divider(color=ui_color(GOLD, C.BG), height=4.15, orientation="v", stroke_width=2.2, opacity=0.45)

        r_hdr_grp = VGroup(r_top_row, r_rule).arrange(DOWN, buff=0.16, aligned_edge=RIGHT)
        l_hdr_grp = VGroup(l_top_row, l_rule).arrange(DOWN, buff=0.16, aligned_edge=RIGHT)
        r_vis_blk = centered_stack(r_icon, r_sub_lbl, buff=0.26)
        l_vis_blk = centered_stack(l_icon, l_sub_lbl, buff=0.26)
        r_col_grp = centered_stack(r_hdr_grp, r_vis_blk, buff=0.24)
        l_col_grp = centered_stack(l_hdr_grp, l_vis_blk, buff=0.24)
        r_col_grp.title_mob, r_col_grp.visual = r_hdr_grp, r_icon
        l_col_grp.title_mob, l_col_grp.visual = l_hdr_grp, l_icon

        full = split_columns(
            r_col_grp,
            l_col_grp,
            buff=0.46,
            aligned_edge=UP,
            divider=v_div,
            symmetric=True,
        )
        align_rtl_columns([r_col_grp, l_col_grp])
        icon_gap = 0.85
        r_icon.next_to(v_div, RIGHT, buff=icon_gap, coor_mask=[1, 0, 0])
        l_icon.next_to(v_div, LEFT, buff=icon_gap, coor_mask=[1, 0, 0])
        r_icon.match_y(l_icon)
        r_rule.align_to(l_rule, DOWN)
        r_sub_lbl.match_x(r_icon)
        l_sub_lbl.match_x(l_icon)
        l_sub_lbl.align_to(r_sub_lbl, UP)
        grid.place_in_body(full, header_mob=hdr, gap=0.22)
        self.divider = v_div
        self.right_icon = r_icon
        self.left_icon = l_icon

        def _s19_motion(scene):
            attach_fg_pulse(scene, rack_2023.leds, base_opacity=0.82, amp=0.16, freq=2.6)
            attach_fg_pulse(scene, mou_2026.seal, base_opacity=0.78, amp=0.18, freq=2.0)
            attach_fg_float(scene, r_icon, amp=0.025, freq=1.4)
            scene.play(
                LaggedStartMap(Indicate, rack_2023.leds, scale_factor=1.35, color=ui_color(GOLD, C.BG), lag_ratio=0.16),
                ShowPassingFlash(v_div.copy().set_color(ui_color(TEAL, C.BG)), time_width=0.5),
                run_time=1.1,
                rate_func=EASE.expressive,
            )
            scene.play(Indicate(mou_2026.seal, scale_factor=1.18, color=ui_color(GOLD, C.BG)), run_time=0.65, rate_func=EASE.standard)

        show(
            self,
            "S19",
            plate_mob,
            hdr,
            [
                ("وعشرين", r_col_grp, "pop"),
                ("مذكرة", Group(v_div, l_col_grp), "pop"),
                ("وطنية", None, "none"),
            ],
            place_head=False,
            head_cue="انفتح",
            fg_motion=_s19_motion,
        )


# ------------------------------------------------------------------ S19b


class S19bGoogleCommerce(ShotScene):
    """Dec 13–14, 2026 RTL timeline (كوكل & Commercis) on RIGHT with BOLD dates and 26pt NORMAL body
    paired with 3D MOU Dossier != Operating Cloud Server Rack visual and >= 3 continuous motion layers."""

    def _build_timeline(self):
        items = [
            ("13 كانون الأول", "لقاء كوكل و Commercis", TEAL, C.TEAL_LIGHT, C.CREAM, True),
            ("14 كانون الأول", "مذكرة Commercis فقط", GOLD, C.GOLD_LIGHT, C.CREAM, False),
            ("الواقع اليوم", "لا التزام من كوكل", CORAL, C.CORAL_TINT, C.CORAL_TINT, True),
        ]
        row_w = 5.35
        rows, nodes, google_logos = [], [], []
        for tag, label, raw_col, tag_fg, lbl_fg, has_google in items:
            col = ui_color(raw_col, C.BG)
            node = VGroup(
                Circle(radius=0.13, color=col, fill_color=col, fill_opacity=0.24, stroke_width=2.2),
                Circle(radius=0.065, color=col, fill_color=col, fill_opacity=1.0, stroke_width=0),
            )
            tag_mob = _ch03_primary_lbl(tag, max_width=row_w, color=tag_fg, size=34, alignment="RIGHT")
            lbl_max_w = row_w - 0.65 if has_google else row_w
            lbl_mob = _ch03_secondary_lbl(
                auto_isolate_bidi(label, allow_latin=True),
                max_width=lbl_max_w,
                color=lbl_fg,
                size=26,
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
            rows.append(rtl_row(node, txt, buff=0.20, aligned_edge=UP))
            nodes.append(node)
        stack = rtl_stack(*rows, buff=0.38, aligned_edge=RIGHT)
        rail_h = abs(float(nodes[0].get_center()[1]) - float(nodes[-1].get_center()[1]))
        rail = _divider(color=ui_color(C.BORDER, C.BG), height=rail_h, orientation="v", stroke_width=2.4, opacity=0.78)
        rail.next_to((nodes[0].get_center() + nodes[-1].get_center()) / 2.0, ORIGIN, buff=0)
        tl = VGroup(rail, stack)
        tl.rail, tl.rows = rail, rows
        return tl, nodes, google_logos

    def _build_mou_vs_rack(self, coral_c):
        mou_doc = dossier_3d(width=1.24, accent=GOLD, cover_color=C.SURFACE_ELEVATED, clause_lines=3, tilt_deg=(14, -18))
        neq_sym = shot_bignum("≠", size=46, color=C.CORAL_TINT)
        rack_blades = VGroup(*[server_rack(1.80, CORAL, mode="blade") for _ in range(3)]).arrange(DOWN, buff=0.10)
        rack_chassis = RoundedRectangle(
            corner_radius=0.10, width=2.04, height=rack_blades.height + 0.24,
            fill_color=C.SURFACE_DEEP, fill_opacity=0.92, stroke_color=coral_c, stroke_width=2.2,
        )
        rack_blades.next_to(rack_chassis, ORIGIN, buff=0)
        rack_model = VGroup(rack_chassis, rack_blades)
        visual_row = rtl_row(mou_doc, neq_sym, rack_model, buff=0.20)
        vs_lbl1 = _ch03_primary_lbl("مذكرة تفاهم فقط", max_width=4.75, color=C.GOLD_LIGHT, size=SIZE.card_title, alignment="CENTER")
        vs_lbl2 = _ch03_secondary_lbl("لا مركز بيانات مشتغلاً", max_width=4.75, color=C.CORAL_TINT, size=SIZE.body, alignment="CENTER")
        vs_col = Group(visual_row, vs_lbl1, vs_lbl2).arrange(DOWN, buff=0.26)
        return vs_col, mou_doc, neq_sym, rack_model, rack_blades, vs_lbl1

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
        hdr = grid.header_zone("المذكرة ليست مركزاً مشتغلاً", accent=GOLD, title_size=SIZE.main_title)
        teal_c, coral_c, gold_c = ui_color(TEAL, C.BG), ui_color(CORAL, C.BG), ui_color(GOLD, C.BG)

        tl, nodes, google_logos = self._build_timeline()
        v_div = _divider(color=gold_c, height=min(tl.height, 4.15), orientation="v", stroke_width=2.2, opacity=0.45)
        vs_col, mou_doc, neq_sym, rack_model, rack_blades, vs_lbl1 = self._build_mou_vs_rack(coral_c)

        # Strict RTL Primary-on-RIGHT: hero 3D server/MOU visual on RIGHT, timeline on LEFT
        composition = split_columns(vs_col, tl, buff=0.44, aligned_edge=ORIGIN, divider=v_div, symmetric=True)
        grid.place_in_body(composition, header_mob=hdr, gap=0.22)

        def _s19b_motion(scene):
            pkts = attach_fg_flow_packets(scene, tl.rail, color=teal_c, count=3, radius=0.055, speed=0.48)
            attach_fg_float(scene, mou_doc, amp=0.045, freq=1.6, phase=0.0)
            attach_fg_float(scene, rack_model, amp=0.045, freq=1.6, phase=1.8)
            attach_fg_pulse(scene, rack_blades[0], base_opacity=0.86, amp=0.12, freq=2.4)
            attach_fg_pulse(scene, nodes[-1][0], base_opacity=0.45, amp=0.30, freq=2.2, scale_amp=0.10)
            scene.add(pkts)
            scene.play(
                ShowPassingFlash(tl.rail.copy().set_color(teal_c), time_width=0.55),
                Indicate(neq_sym, scale_factor=1.28, color=coral_c),
                LaggedStartMap(Indicate, VGroup(*google_logos), scale_factor=1.18, lag_ratio=0.2),
                run_time=1.05,
                rate_func=EASE.expressive,
            )
            scene.play(
                Circumscribe(rack_model, color=coral_c, fade_out=False),
                Indicate(vs_lbl1, scale_factor=1.05, color=gold_c),
                run_time=0.85,
                rate_func=EASE.standard,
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
                ("وقّعت", Group(v_div, vs_col), "stamp"),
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
    """Concrete 2023 Sovereign Cloud Server Rack (RIGHT Primary) vs Duplicate Parallel Server Racks
    warning (LEFT Secondary) with continuous hold motion and `divider()` rules."""

    def construct(self):
        plate_mob = _ch03_plate(
            "s20_cloud_parallel_or_continue.jpg",
            darken=0.34,
            tint=0.34,
            focus=(0.50, 0.50),
        )
        grid = rtl_grid()
        hdr = grid.header_zone("إكمال الموجود أم خط ثاني؟", accent=GOLD, title_size=SIZE.main_title)
        teal_c, coral_c, gold_c = ui_color(TEAL, C.BG), ui_color(CORAL, C.BG), ui_color(GOLD, C.BG)

        r_blades = VGroup(*[server_rack(4.12, TEAL, mode="blade") for _ in range(3)]).arrange(DOWN, buff=0.10)
        r_chassis = RoundedRectangle(
            corner_radius=0.13, width=4.48, height=r_blades.height + 0.28,
            fill_color=C.SURFACE_DEEP, fill_opacity=0.94, stroke_color=teal_c, stroke_width=2.8,
        )
        r_blades.next_to(r_chassis, ORIGIN, buff=0)
        sovereign_rack = VGroup(r_chassis, r_blades)

        def _mini_rack(accent: str) -> VGroup:
            b = VGroup(*[server_rack(1.64, accent, mode="blade") for _ in range(3)]).arrange(DOWN, buff=0.10)
            c = RoundedRectangle(
                corner_radius=0.10, width=1.84, height=b.height + 0.28,
                fill_color=C.SURFACE_DEEP, fill_opacity=0.92, stroke_color=ui_color(accent, C.BG), stroke_width=2.4,
            )
            b.next_to(c, ORIGIN, buff=0)
            return VGroup(c, b)

        x2_mob = shot_bignum("×2", size=42, color=text_color(C.GOLD_LIGHT, C.BG))
        dup_racks = VGroup(_mini_rack(CORAL), x2_mob, _mini_rack(CORAL)).arrange(LEFT, buff=0.22)

        shield_ic = _geo_shield_glyph(gold_c, alert=False, height=0.46)
        r_ttl_txt = _ch03_primary_lbl("مركز 2023", max_width=4.45, color=C.TEAL_LIGHT, size=SIZE.subhead, alignment="RIGHT")
        r_ttl = rtl_row(shield_ic, r_ttl_txt, buff=0.18)
        r_rule = _divider(color=teal_c, width=5.05, stroke_width=2.6, opacity=0.84)
        r_b1 = _ch03_secondary_bullet("البناء على القائم", TEAL, 5.05, size=SIZE.body, dot_radius=0.060)
        r_b2 = _ch03_secondary_bullet("تجنب الازدواج", GOLD, 5.05, size=SIZE.body, dot_radius=0.060)
        r_text = VGroup(r_ttl, r_rule, rtl_stack(r_b1, r_b2, buff=0.20, aligned_edge=RIGHT)).arrange(DOWN, buff=0.22, aligned_edge=RIGHT)

        dup_ic = _geo_shield_glyph(coral_c, alert=True, height=0.46)
        l_ttl_txt = _ch03_primary_lbl("خط موازٍ", max_width=4.45, color=C.CORAL_TINT, size=SIZE.subhead, alignment="RIGHT")
        l_ttl = rtl_row(dup_ic, l_ttl_txt, buff=0.18)
        l_rule = _divider(color=coral_c, width=5.05, stroke_width=2.2, opacity=0.72)
        l_b1 = _ch03_secondary_bullet("كلفة مضاعفة", CORAL, 5.05, size=SIZE.body, dot_radius=0.060)
        l_b2 = _ch03_secondary_bullet("ملكية البيانات؟", GOLD, 5.05, size=SIZE.body, dot_radius=0.060)
        l_text = VGroup(l_ttl, l_rule, rtl_stack(l_b1, l_b2, buff=0.20, aligned_edge=RIGHT)).arrange(DOWN, buff=0.22, aligned_edge=RIGHT)

        v_div = _divider(color=gold_c, height=4.65, orientation="v", stroke_width=2.2, opacity=0.45)

        pair = split_columns(
            (sovereign_rack, r_text),
            (dup_racks, l_text),
            buff=0.46,
            aligned_edge=UP,
            divider=v_div,
            symmetric=True,
            pair_buff=0.30,
        )
        r_col, l_col = pair.columns[0], pair.columns[1]
        r_col.title_mob, l_col.title_mob = r_ttl, l_ttl
        align_rtl_columns([r_col, l_col])
        icon_gap = 0.68
        sovereign_rack.next_to(v_div, RIGHT, buff=icon_gap, coor_mask=[1, 0, 0])
        dup_racks.next_to(v_div, LEFT, buff=icon_gap, coor_mask=[1, 0, 0])
        sovereign_rack.match_y(dup_racks)
        l_rule.align_to(r_rule, DOWN)
        grid.place_in_body(pair, header_mob=hdr, gap=0.20)
        self.divider, self.right_icon, self.left_icon = v_div, sovereign_rack, dup_racks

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
                ("خط ثاني بصفّه؟", Group(v_div, l_col), "pop"),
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
