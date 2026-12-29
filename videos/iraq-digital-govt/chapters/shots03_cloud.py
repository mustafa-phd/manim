"""Chapter 3 (S18–S20 + S19b Google/Commercis) — Clean Ground-Up Boxless RTL Rebuild.

Every shot follows strict RTL primary-on-right hierarchy, boxless-by-default
composition with clean vertical dividers, 80% safe-frame bounds (±5.69 × ±3.20),
high-contrast WCAG 2.2 AA + APCA accessibility, and continuous foreground motion:
- S18CloudPromise: Accessible indigo (نيلي) Iraq map on RIGHT with pulsing
  internal server hubs and 4 converging data-packet streams + boxless sovereign
  cloud context on LEFT (zero on-screen goal badge, zero bottom-right 3D icon).
- S19CloudExists: Boxless 2023 National Data Center multi-blade server rack
  (blinking LEDs) on RIGHT vs boxless 2026 non-binding MOU structure on LEFT,
  separated by a clean vertical divider.
- S19bGoogleCommerce: Animated 3-stop RTL timeline (كوكل & Commercis with
  official 4-color Google logo) on RIGHT paired with a boxless MOU ≠ Operating
  Data Center visual on LEFT, separated by a clean vertical divider.
- S20CloudQuestion: Boxless sovereign data shield protecting the 2023 core on
  RIGHT vs boxless parallel duplicate rack cost-multiplier warning on LEFT,
  separated by a clean vertical divider.
"""
from __future__ import annotations

from functools import partial

from episode_facts import NDC_LAUNCH_AR
from manim import (
    DOWN,
    LEFT,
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
from components.arabic import ar_paragraph, auto_isolate_bidi
from components.icons import (
    ICONS_ROOT,
    load_icon,
    load_sanitized_svg_mobject,
    paired_icon_height,
)
from components.layout import (
    ar_single_label as _ch03_lbl,
    bullet_line as _bullet_line,
)
from components.tokens import C, EASE, text_color, ui_color
from pipeline.common import CORAL, GOLD, TEAL

_ch03_plate = partial(chapter_plate, sat=1.12)
_GOOGLE_COLOR_SVG = ICONS_ROOT / "brands" / "google_color.svg"

# Rich accessible indigo (نيلي) for the Iraq map:
# WCAG >= 6.8:1 & APCA |Lc| >= 70 with C.GOLD_LIGHT / C.CREAM overlays,
# and crisp luminous silhouette against the dark server-room plate.
_IRAQ_INDIGO_FILL = "#3730A3"


# ------------------------------------------------------------------ Shared UI & Visual Builders


def _ch03_icon(name: str, color: str, height: float = 0.44, *, paired_text=None) -> VGroup:
    """Load a crisp Bootstrap SVG icon with guaranteed WCAG-safe tint (uncircled)."""
    return load_icon(
        name,
        pack="bootstrap",
        color=ui_color(color, C.BG),
        height=height,
        paired_text=paired_text,
    )


def _ch03_google_logo(*, paired_text=None, height: float = 0.60) -> VGroup:
    """Load the crisp ultra-HD official 4-color Google vector logo (never circle-wrapped)."""
    mob = load_sanitized_svg_mobject(_GOOGLE_COLOR_SVG, icons_root=ICONS_ROOT)
    mob.set_stroke(width=0)
    eff_h = (
        paired_icon_height(paired_text, min_height=0.52, max_height=0.72)
        if paired_text is not None
        else float(height)
    )
    mob.scale_to_fit_height(eff_h)
    mob._is_adapted_icon = True
    return mob


def _vertical_divider(height: float, color: str = C.BORDER, opacity: float = 0.55) -> Line:
    """Clean vertical divider separating boxless RTL Primary (RIGHT) and Secondary (LEFT) columns."""
    return Line(
        UP * (height / 2.0),
        DOWN * (height / 2.0),
        color=ui_color(color, C.BG),
        stroke_width=2.6,
        stroke_opacity=opacity,
    )


_ch03_bullet_line = partial(_bullet_line, dot_radius=0.07, text_pad=0.32, use_ui_color=True)


def _server_rack_blade(width: float, accent: str) -> VGroup:
    """Single horizontal server rack blade with status LEDs and ventilation slots."""
    col = ui_color(accent, C.BG)
    gold_c = ui_color(GOLD, C.BG)
    chassis = RoundedRectangle(
        corner_radius=0.06,
        width=width,
        height=0.40,
        fill_color="#141C38",
        fill_opacity=0.92,
        stroke_color=col,
        stroke_width=1.8,
    )
    leds = VGroup(
        Dot(radius=0.052, color=col, fill_opacity=0.98),
        Dot(radius=0.052, color=gold_c, fill_opacity=0.95),
    ).arrange(RIGHT, buff=0.09)
    slots = VGroup(
        *[
            Rectangle(width=0.24, height=0.065, fill_color=C.CREAM, fill_opacity=0.50, stroke_width=0)
            for _ in range(4)
        ]
    ).arrange(RIGHT, buff=0.09)
    inner = rtl_row(leds, slots, buff=0.42)
    blade = VGroup(chassis, inner)
    blade.leds = leds
    return blade


def _build_server_rack_column(
    title: str, subtitle: str, accent: str, *, title_color: str = "#7CF5E2", width: float = 4.75
) -> VGroup:
    """Boxless 2023 National Data Center multi-blade server stack."""
    col = ui_color(accent, C.BG)
    hdr_txt = _ch03_lbl(title, max_width=width - 1.05, color=title_color, size=42, alignment="RIGHT")
    hdr_ic = _ch03_icon("hdd-rack-fill", accent, paired_text=hdr_txt)
    top_row = rtl_row(hdr_ic, hdr_txt, buff=0.22)
    rule = Line(ORIGIN, LEFT * width, color=col, stroke_width=2.6, stroke_opacity=0.80)

    blades = VGroup(*[_server_rack_blade(width - 0.16, accent) for _ in range(3)]).arrange(DOWN, buff=0.18)
    sub_lbl = _ch03_lbl(subtitle, max_width=width, color=C.CREAM, size=38, alignment="CENTER")

    rack = VGroup(top_row, rule, blades, sub_lbl).arrange(DOWN, buff=0.26)
    rack.blades = blades
    rack.leds = VGroup(*[b.leds for b in blades])
    return rack


def _build_mou_column(
    title: str, subtitle: str, accent: str, *, title_color: str = C.GOLD_LIGHT, width: float = 4.75
) -> VGroup:
    """Boxless 2026 non-binding MOU document skeleton + dashed signature rule."""
    col = ui_color(accent, C.BG)
    doc_ttl = _ch03_lbl(title, max_width=width - 1.05, color=title_color, size=42, alignment="RIGHT")
    doc_ic = _ch03_icon("file-earmark-text-fill", accent, paired_text=doc_ttl)
    top_row = rtl_row(doc_ic, doc_ttl, buff=0.22)
    rule = Line(ORIGIN, LEFT * width, color=col, stroke_width=2.6, stroke_opacity=0.80)

    # Document text skeleton lines + clean non-binding dashed signature rule (boxless)
    lines = VGroup(
        RoundedRectangle(corner_radius=0.05, width=width - 0.24, height=0.11, fill_color=C.CREAM, fill_opacity=0.68, stroke_width=0),
        RoundedRectangle(corner_radius=0.05, width=width - 0.80, height=0.11, fill_color=C.CREAM, fill_opacity=0.56, stroke_width=0),
        RoundedRectangle(corner_radius=0.05, width=width - 0.50, height=0.11, fill_color=col, fill_opacity=0.76, stroke_width=0),
    ).arrange(DOWN, buff=0.22, aligned_edge=RIGHT)

    sig_line = DashedLine(
        ORIGIN,
        LEFT * (width - 1.20),
        color=col,
        stroke_width=3.0,
        dash_length=0.15,
    )
    sig_accent = RoundedRectangle(
        corner_radius=0.05,
        width=0.76,
        height=0.13,
        fill_color=col,
        fill_opacity=0.92,
        stroke_width=0,
    )
    sig_bar = rtl_row(sig_accent, sig_line, buff=0.22)

    sub_lbl = _ch03_lbl(subtitle, max_width=width, color=C.CREAM, size=38, alignment="CENTER")
    doc = VGroup(top_row, rule, lines, sig_bar, sub_lbl).arrange(DOWN, buff=0.26)
    doc.seal = sig_bar
    return doc


# ------------------------------------------------------------------ S18


class S18CloudPromise(ShotScene):
    """Data localization & sovereign national cloud — complete, uncropped
    accessible indigo (نيلي) Iraq map on RIGHT with pulsing internal server hubs
    and 4 incoming data-packet streams + boxless sovereign cloud context on LEFT.
    Note: «الهدف الثالث» is spoken-only in narration and never rendered on screen."""

    def construct(self):
        plate_mob = _ch03_plate(
            "s18_iraqi_cloud_promise.jpg",
            darken=0.42,
            tint=0.30,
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

        # RIGHT (Primary): Complete, uncropped indigo (نيلي) Iraq map with crisp luminous border
        iraq = iraq_map_mob(height=3.45, fill=_IRAQ_INDIGO_FILL, stroke=gold_c)
        iraq.set_fill(_IRAQ_INDIGO_FILL, opacity=0.92)
        iraq.set_stroke(gold_c, width=5.5, opacity=0.98)
        iraq_glow = iraq.copy().set_fill(opacity=0).set_stroke(violet_c, width=12, opacity=0.28)
        iraq_group = VGroup(iraq_glow, iraq)

        # High-contrast sovereign server hub beacons inside indigo Iraq (WCAG >= 6.8:1 / APCA >= 70)
        hub_core = Circle(radius=0.14, color=C.CREAM, fill_color=gold_c, fill_opacity=1.0, stroke_width=2.4)
        hub_ring = Circle(radius=0.32, color=gold_c, fill_color=gold_c, fill_opacity=0.22, stroke_width=2.6)
        center_node = VGroup(hub_ring, hub_core)

        north_ring = Circle(radius=0.18, color=sky_c, fill_color=sky_c, fill_opacity=0.18, stroke_width=2.0)
        north_dot = Dot(radius=0.095, color=gold_c, fill_opacity=1.0)
        north_node = VGroup(north_ring, north_dot).next_to(center_node, UP + LEFT * 0.30, buff=0.52)

        south_ring = Circle(radius=0.18, color=sky_c, fill_color=sky_c, fill_opacity=0.18, stroke_width=2.0)
        south_dot = Dot(radius=0.095, color=gold_c, fill_opacity=1.0)
        south_node = VGroup(south_ring, south_dot).next_to(center_node, DOWN + RIGHT * 0.42, buff=0.52)

        server_nodes = VGroup(center_node, north_node, south_node)

        # 4 crisp incoming data-packet streams converging into Iraq's borders (tightly inside safe zone)
        s_top_l = Arrow(
            iraq.get_top() + LEFT * 0.92 + UP * 0.08,
            north_node.get_center(),
            color=sky_c,
            buff=0.20,
            stroke_width=3.6,
            max_tip_length_to_length_ratio=0.22,
        )
        s_top_r = Arrow(
            iraq.get_top() + RIGHT * 0.86 + UP * 0.08,
            north_node.get_center(),
            color=gold_c,
            buff=0.20,
            stroke_width=3.6,
            max_tip_length_to_length_ratio=0.22,
        )
        s_mid_l = Arrow(
            iraq.get_left() + LEFT * 0.36,
            center_node.get_center(),
            color=gold_c,
            buff=0.34,
            stroke_width=3.8,
            max_tip_length_to_length_ratio=0.18,
        )
        s_bot_l = Arrow(
            iraq.get_bottom() + LEFT * 0.92 + UP * 0.08,
            south_node.get_center(),
            color=sky_c,
            buff=0.20,
            stroke_width=3.6,
            max_tip_length_to_length_ratio=0.20,
        )
        streams = VGroup(s_top_l, s_top_r, s_mid_l, s_bot_l)

        map_stage = VGroup(iraq_group, streams, server_nodes)
        inside = _ch03_lbl("داخل العراق", max_width=4.20, color=C.GOLD_LIGHT, size=42, alignment="CENTER")
        map_col = VGroup(map_stage, inside).arrange(DOWN, buff=0.22)

        # Clean vertical divider separating Primary (RIGHT) and Secondary (LEFT)
        divider = _vertical_divider(4.10, color=C.VIOLET, opacity=0.48)

        # LEFT (Secondary): Boxless Sovereign Cloud & Shield Context (uncircled inline icon)
        col_title = _ch03_lbl("السحابة والبيانات", max_width=4.75, color=C.CREAM, size=42, alignment="RIGHT")
        shield_ic = _ch03_icon("shield-lock-fill", C.SKY_LIGHT, paired_text=col_title)
        top_hdr = rtl_row(shield_ic, col_title, buff=0.22)
        rule = Line(ORIGIN, LEFT * 5.45, color=violet_c, stroke_width=3.0, stroke_opacity=0.85)
        b1 = _ch03_bullet_line("استضافة داخل البلد", TEAL, 5.45, size=38)
        b2 = _ch03_bullet_line("بلا قانون حماية", CORAL, 5.45, size=38)
        pillars = rtl_stack(top_hdr, rule, b1, b2, buff=0.30, aligned_edge=RIGHT)

        composition = rtl_row(map_col, divider, pillars, buff=0.36)
        grid.place_in_body(composition, header_mob=hdr, gap=0.26)

        show(
            self,
            "S18",
            plate_mob,
            None,
            [
                ("توطين", hdr, "rise"),
                ("البيانات", Group(divider, pillars), "rise"),
                ("داخل", iraq_group, "draw"),
                ("البلد", Group(streams, server_nodes, inside), "pop"),
                ("سحابة", None, "none"),
                ("حماية", None, "none"),
            ],
            fg_motion=[
                ("pulse", hub_ring, {"base_opacity": 0.45, "amp": 0.25, "freq": 2.4, "scale_amp": 0.08}),
                ("flow", s_top_l, {"color": sky_c, "count": 2, "radius": 0.05, "speed": 0.55}),
                ("flow", s_top_r, {"color": gold_c, "count": 2, "radius": 0.05, "speed": 0.50}),
                ("flow", s_mid_l, {"color": gold_c, "count": 2, "radius": 0.055, "speed": 0.52}),
                ("flow", s_bot_l, {"color": sky_c, "count": 2, "radius": 0.05, "speed": 0.48}),
            ],
        )
        if getattr(self, "animate_mode", False):
            self.play(
                LaggedStart(
                    *[ShowPassingFlash(s.copy().set_color(C.CREAM), time_width=0.45) for s in streams],
                    lag_ratio=0.15,
                ),
                LaggedStartMap(Indicate, server_nodes, scale_factor=1.20, color=gold_c, lag_ratio=0.18),
                run_time=1.25,
                rate_func=EASE.expressive,
            )
            self.play(
                Indicate(shield_ic, scale_factor=1.15, color=coral_c),
                Indicate(inside, scale_factor=1.06, color=teal_c),
                run_time=0.75,
                rate_func=EASE.standard,
            )


# ------------------------------------------------------------------ S19


class S19CloudExists(ShotScene):
    """Boxless comparison: 2023 National Data Center multi-blade server stack (RIGHT)
    vs 2026 non-binding MOU structure (LEFT), separated by a clean vertical divider."""

    def construct(self):
        plate_mob = CH02_PLATES.split_rel(
            "s19_national_cloud_2023.jpg",
            "s19_datacenter_transfer_2025.jpg",
            darken=0.32,
            tint=0.34,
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
        divider = _vertical_divider(3.85, color=GOLD, opacity=0.55)
        mou_2026 = _build_mou_column("تعاون 2026", "مذكرات غير ملزمة", GOLD, width=4.85)

        full = rtl_row(rack_2023, divider, mou_2026, buff=0.44)
        grid.place_in_body(full, header_mob=hdr, gap=0.24)

        show(
            self,
            "S19",
            plate_mob,
            None,
            [
                ("انفتح", hdr, "rise"),
                ("وعشرين", rack_2023, "pop"),
                ("مذكرة", Group(divider, mou_2026), "pop"),
                ("وطنية", None, "none"),
            ],
            fg_motion=[
                ("pulse", rack_2023.leds, {"base_opacity": 0.82, "amp": 0.16, "freq": 2.6}),
                ("pulse", mou_2026.seal, {"base_opacity": 0.78, "amp": 0.18, "freq": 2.0}),
            ],
        )
        if getattr(self, "animate_mode", False):
            self.play(
                LaggedStartMap(Indicate, rack_2023.leds, scale_factor=1.35, color=ui_color(GOLD, C.BG), lag_ratio=0.16),
                ShowPassingFlash(divider.copy().set_color(ui_color(TEAL, C.BG)), time_width=0.5),
                run_time=1.1,
                rate_func=EASE.expressive,
            )
            self.play(
                Indicate(mou_2026.seal, scale_factor=1.18, color=ui_color(GOLD, C.BG)),
                run_time=0.65,
                rate_func=EASE.standard,
            )
        _play_rehook_beat(
            self,
            "rehook.ch03_google_reality",
            "بس هل كوكل فعلاً وقّعت؟",
            word_timestamps=None,
        )


# ------------------------------------------------------------------ S19b


class S19bGoogleCommerce(ShotScene):
    """Dec 13–14, 2026 RTL timeline (كوكل & Commercis) on RIGHT paired with a
    boxless MOU Document ≠ Operating Data Center visual on LEFT."""

    def construct(self):
        plate_mob = _ch03_plate(
            "s19b_cloud_timeline_infrastructure.jpg",
            darken=0.28,
            tint=0.38,
            focus=(0.5, 0.45),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "المذكرة ليست مركزاً مشتغلاً",
            accent=GOLD,
            title_size=50,
        )
        teal_c = ui_color(TEAL, C.BG)
        coral_c = ui_color(CORAL, C.BG)

        # RIGHT (Primary): Animated 3-stop RTL Timeline (strict كوكل & Commercis)
        items = [
            ("13 كانون الأول", "لقاء كوكل و Commercis", TEAL, "#7CF5E2", True),
            ("14 كانون الأول", "مذكرة Commercis فقط", GOLD, C.GOLD_LIGHT, False),
            ("الواقع اليوم", "لا التزام من كوكل", CORAL, "#FFD6DE", True),
        ]
        row_w = 5.30
        lbl_fg = text_color(C.CREAM, C.BG)
        built_items = []
        google_logos = []
        for tag, label, raw_col, tag_fg, has_google in items:
            col = ui_color(raw_col, C.BG)
            halo = Circle(radius=0.18, color=col, fill_color=col, fill_opacity=0.24, stroke_width=2.6)
            core = Circle(radius=0.09, color=col, fill_color=col, fill_opacity=1.0, stroke_width=0)
            node = VGroup(halo, core)
            tag_mob = ar_paragraph(
                tag,
                max_width=row_w,
                size=38,
                color=tag_fg,
                alignment="RIGHT",
                max_lines=1,
            )
            lbl_max_w = row_w - 0.78 if has_google else row_w
            lbl_mob = ar_paragraph(
                auto_isolate_bidi(label, allow_latin=True),
                max_width=lbl_max_w,
                size=38,
                color=lbl_fg,
                alignment="RIGHT",
                max_lines=1,
                allow_latin=True,
            )
            if has_google:
                g_logo = _ch03_google_logo(paired_text=lbl_mob)
                lbl_line = rtl_row(g_logo, lbl_mob, buff=0.14)
                google_logos.append(g_logo)
            else:
                lbl_line = lbl_mob
            built_items.append((col, node, tag_mob, lbl_line))

        rule_w = max(row_w, *(float(lbl_line.width) for _, _, _, lbl_line in built_items))
        rows = []
        nodes = []
        for col, node, tag_mob, lbl_line in built_items:
            rule = Line(ORIGIN, LEFT * rule_w, color=col, stroke_width=2.0, stroke_opacity=0.52)
            txt = rtl_stack(tag_mob, lbl_line, rule, buff=0.06, aligned_edge=RIGHT)
            row = rtl_row(node, txt, buff=0.20, aligned_edge=UP)
            rows.append(row)
            nodes.append(node)

        stack = rtl_stack(*rows, buff=0.18, aligned_edge=RIGHT)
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

        # Clean vertical divider separating RTL timeline (RIGHT) and MOU ≠ Server visual (LEFT)
        divider = _vertical_divider(3.95, color=GOLD, opacity=0.52)

        # LEFT (Secondary): Boxless MOU Document != Operating Server Rack Visual
        neq_sym = shot_bignum("≠", size=54, color=text_color(CORAL, C.BG))
        doc_ic = _ch03_icon("file-earmark-text-fill", GOLD, paired_text=neq_sym)
        srv_ic = _ch03_icon("hdd-rack-fill", CORAL, paired_text=neq_sym)
        icon_row = rtl_row(doc_ic, neq_sym, srv_ic, buff=0.16)
        vs_rule = Line(ORIGIN, LEFT * 2.80, color=ui_color(GOLD, C.BG), stroke_width=2.4, stroke_opacity=0.72)
        vs_lbl1 = _ch03_lbl("مذكرة فقط", max_width=2.98, color=C.GOLD_LIGHT, size=38, alignment="CENTER")
        vs_lbl2 = _ch03_lbl("ليس مركزاً", max_width=2.98, color="#FFD6DE", size=38, alignment="CENTER")
        vs_col = VGroup(icon_row, vs_rule, vs_lbl1, vs_lbl2).arrange(DOWN, buff=0.24)

        composition = rtl_row(tl, divider, vs_col, buff=0.26)
        grid.place_in_body(composition, header_mob=hdr, gap=0.28)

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
                ("وقّعت", Group(divider, vs_col), "stamp"),
                ("استعداد", None, "none"),
                ("مشتغل", tl.rows[2], "pop"),
                ("ملزماً", None, "none"),
            ],
            fg_motion=[
                ("flow", tl.rail, {"color": teal_c, "count": 2, "radius": 0.055, "speed": 0.42}),
                ("pulse", srv_ic, {"base_opacity": 0.85, "amp": 0.12, "freq": 2.2, "scale_amp": 0.04}),
            ],
        )
        if getattr(self, "animate_mode", False):
            self.play(
                ShowPassingFlash(tl.rail.copy().set_color(teal_c), time_width=0.55),
                Indicate(neq_sym, scale_factor=1.28, color=coral_c),
                Circumscribe(srv_ic, color=coral_c, fade_out=False),
                LaggedStartMap(Indicate, VGroup(*google_logos), scale_factor=1.18, lag_ratio=0.2),
                run_time=1.15,
                rate_func=EASE.expressive,
            )


# ------------------------------------------------------------------ S20


class S20CloudQuestion(ShotScene):
    """Boxless decision fork: sovereign data shield protecting 2023 core (RIGHT)
    vs parallel duplicate rack cost-multiplier warning (LEFT), separated by a
    clean vertical divider."""

    def construct(self):
        plate_mob = _ch03_plate(
            "s20_cloud_parallel_or_continue.jpg",
            darken=0.36,
            tint=0.32,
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

        # RIGHT (Primary): Boxless Sovereign Shield + Padlock over 2023 Server Core
        shield_ic = _ch03_icon("shield-lock-fill", TEAL, height=0.96)
        r_ttl = _ch03_lbl("مركز 2023", max_width=4.60, color="#7CF5E2", size=42, alignment="CENTER")
        r_rule = Line(ORIGIN, LEFT * 4.40, color=teal_c, stroke_width=2.6, stroke_opacity=0.80)
        r_b1 = _ch03_bullet_line("البناء على القائم", TEAL, 4.55, size=38)
        r_b2 = _ch03_bullet_line("تجنب الازدواج", GOLD, 4.55, size=38)
        r_col = VGroup(shield_ic, r_ttl, r_rule, rtl_stack(r_b1, r_b2, buff=0.18, aligned_edge=RIGHT)).arrange(DOWN, buff=0.26)

        # Clean vertical divider separating the two decision paths
        divider = _vertical_divider(3.90, color=GOLD, opacity=0.55)

        # LEFT (Secondary): Boxless Parallel Duplicate Rack + Cost Multiplier Warning
        x2_mob = shot_bignum("×2", size=46, color=text_color(C.GOLD_LIGHT, C.BG))
        dup_racks = VGroup(
            _ch03_icon("hdd-rack-fill", CORAL, paired_text=x2_mob),
            x2_mob,
            _ch03_icon("hdd-rack-fill", CORAL, paired_text=x2_mob),
        ).arrange(LEFT, buff=0.24)
        l_ttl = _ch03_lbl("خط موازٍ", max_width=4.60, color="#FFD6DE", size=42, alignment="CENTER")
        l_rule = Line(ORIGIN, LEFT * 4.40, color=coral_c, stroke_width=2.6, stroke_opacity=0.80)
        l_b1 = _ch03_bullet_line("كلفة مضاعفة", CORAL, 4.55, size=38)
        l_b2 = _ch03_bullet_line("ملكية البيانات؟", GOLD, 4.55, size=38)
        l_col = VGroup(dup_racks, l_ttl, l_rule, rtl_stack(l_b1, l_b2, buff=0.18, aligned_edge=RIGHT)).arrange(DOWN, buff=0.26)

        pair = rtl_row(r_col, divider, l_col, buff=0.46)
        grid.place_in_body(pair, header_mob=hdr, gap=0.24)

        show(
            self,
            "S20",
            plate_mob,
            None,
            [
                ("تكملون", hdr, "rise"),
                ("الموجود", r_col, "pop"),
                ("خط ثاني بصفّه؟", Group(divider, l_col), "pop"),
                ("يملك", None, "none"),
            ],
            fg_motion=[
                ("pulse", shield_ic, {"base_opacity": 0.88, "amp": 0.10, "freq": 2.1, "scale_amp": 0.04}),
                ("float", dup_racks, {"amp": 0.06, "freq": 1.8}),
            ],
        )
        if getattr(self, "animate_mode", False):
            self.play(
                Indicate(shield_ic, scale_factor=1.15, color=gold_c),
                Indicate(dup_racks, scale_factor=1.12, color=coral_c),
                run_time=1.0,
                rate_func=EASE.expressive,
            )


__all__ = [
    "S18CloudPromise",
    "S19CloudExists",
    "S19bGoogleCommerce",
    "S20CloudQuestion",
]
