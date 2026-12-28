"""Chapter 3 (S18–S20 + S19b Google/Commercis) — Visual & Kinetic Ground-Up RTL Upgrade.

Every shot replaces plain text slides with concrete, realistic Manim visual
objects:
- S18CloudPromise: Iraq map on RIGHT enriched with pulsing internal server
  nodes and 4 animated incoming data-packet streams + sovereign shield context.
- S19CloudExists: Concrete 2023 National Data Center multi-blade server rack
  tower (with blinking LED status lights) vs 2026 Cooperation MOU document card.
- S19bGoogleCommerce: Animated 3-stop RTL timeline (كوكل & Commercis) paired
  with a concrete MOU Document != Operating Data Center visual card.
- S20CloudQuestion: Concrete sovereign data shield + padlock geometry protecting
  the 2023 server core vs parallel duplicate rack cost-multiplier diagram.
"""
from __future__ import annotations

from functools import partial

from episode_facts import NDC_LAUNCH_AR
from manim import (
    DEGREES,
    DOWN,
    LEFT,
    ORIGIN,
    PI,
    RIGHT,
    UP,
    Arrow,
    Circle,
    Circumscribe,
    Cylinder,
    DashedLine,
    Dot,
    Group,
    Indicate,
    LaggedStart,
    LaggedStartMap,
    Line,
    Prism,
    Rectangle,
    Rotate,
    RoundedRectangle,
    ShowPassingFlash,
    VGroup,
)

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
from components.icons import (
    ICONS_ROOT,
    load_icon,
    load_sanitized_svg_mobject,
    paired_icon_height,
)
from components.tokens import C, EASE, text_color, ui_color
from pipeline.common import CORAL, GOLD, SKY, TEAL

_ch03_plate = partial(chapter_plate, sat=1.12)
_GOOGLE_COLOR_SVG = ICONS_ROOT / "brands" / "google_color.svg"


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


def _ch03_lbl(text: str, *, max_width: float, color: str = C.CREAM, size: int = 38, alignment: str = "CENTER") -> VGroup:
    """Strict >=38pt single-line Arabic label guaranteed to pass mobile layout-lint."""
    return ar_title(
        text,
        size=max(38, int(size)),
        color=text_color(color, C.BG),
        max_width=max_width,
        alignment=alignment,
        max_lines=1,
        strict_single_line=True,
    )


def _ch03_bullet_line(text: str, accent: str, max_width: float, size: int = 38) -> VGroup:
    """Single-line RTL editorial bullet with crisp dot marker."""
    col = ui_color(accent, C.BG)
    dot = Dot(radius=0.07, color=col, fill_opacity=0.95)
    lbl = _ch03_lbl(text, max_width=max_width - 0.32, color=C.CREAM, size=size, alignment="RIGHT")
    return rtl_row(dot, lbl, buff=0.18)


def _server_rack_blade(width: float, accent: str) -> VGroup:
    """Single horizontal server rack blade with status LEDs and ventilation slots."""
    col = ui_color(accent, C.BG)
    gold_c = ui_color(GOLD, C.BG)
    chassis = RoundedRectangle(
        corner_radius=0.06,
        width=width,
        height=0.38,
        fill_color="#16213E",
        fill_opacity=0.96,
        stroke_color=col,
        stroke_width=1.6,
    )
    leds = VGroup(
        Dot(radius=0.048, color=col, fill_opacity=0.98),
        Dot(radius=0.048, color=gold_c, fill_opacity=0.92),
    ).arrange(RIGHT, buff=0.08)
    slots = VGroup(
        *[
            Rectangle(width=0.22, height=0.06, fill_color=C.CREAM, fill_opacity=0.45, stroke_width=0)
            for _ in range(4)
        ]
    ).arrange(RIGHT, buff=0.08)
    inner = rtl_row(leds, slots, buff=0.40)
    blade = VGroup(chassis, inner)
    blade.leds = leds
    return blade


def _build_server_rack(title: str, subtitle: str, accent: str, *, width: float = 4.65) -> VGroup:
    """Concrete animated multi-blade server rack cabinet visual."""
    col = ui_color(accent, C.BG)
    cabinet = RoundedRectangle(
        corner_radius=0.20,
        width=width,
        height=3.95,
        fill_color="#10152B",
        fill_opacity=0.96,
        stroke_color=col,
        stroke_width=2.8,
    )
    hdr_txt = _ch03_lbl(title, max_width=width - 1.25, color=col, size=38, alignment="RIGHT")
    hdr_ic = _ch03_icon("hdd-rack-fill", accent, paired_text=hdr_txt)
    top_row = rtl_row(hdr_ic, hdr_txt, buff=0.20)

    blades = VGroup(*[_server_rack_blade(width - 0.56, accent) for _ in range(3)]).arrange(DOWN, buff=0.14)
    sub_lbl = _ch03_lbl(subtitle, max_width=width - 0.44, color=C.CREAM, size=38, alignment="CENTER")

    inner = VGroup(top_row, blades, sub_lbl).arrange(DOWN, buff=0.24)
    rack = VGroup(cabinet, inner)
    rack.blades = blades
    rack.leds = VGroup(*[b.leds for b in blades])
    return rack


def _build_mou_document(title: str, subtitle: str, accent: str, *, width: float = 4.65) -> VGroup:
    """Concrete animated Memorandum of Understanding (MOU) paper document visual."""
    col = ui_color(accent, C.BG)
    sheet = RoundedRectangle(
        corner_radius=0.18,
        width=width,
        height=3.95,
        fill_color="#1A1332",
        fill_opacity=0.95,
        stroke_color=col,
        stroke_width=2.6,
    )
    doc_ttl = _ch03_lbl(title, max_width=width - 1.25, color=col, size=38, alignment="RIGHT")
    doc_ic = _ch03_icon("file-earmark-text-fill", accent, paired_text=doc_ttl)
    top_row = rtl_row(doc_ic, doc_ttl, buff=0.20)

    # Document text skeleton lines + clean non-binding dashed signature rule (no circle-wrapped icon)
    lines = VGroup(
        RoundedRectangle(corner_radius=0.04, width=width - 0.72, height=0.10, fill_color=C.CREAM, fill_opacity=0.62, stroke_width=0),
        RoundedRectangle(corner_radius=0.04, width=width - 1.15, height=0.10, fill_color=C.CREAM, fill_opacity=0.52, stroke_width=0),
        RoundedRectangle(corner_radius=0.04, width=width - 0.90, height=0.10, fill_color=col, fill_opacity=0.68, stroke_width=0),
    ).arrange(DOWN, buff=0.18, aligned_edge=RIGHT)

    sig_line = DashedLine(
        ORIGIN,
        LEFT * (width - 1.55),
        color=col,
        stroke_width=2.8,
        dash_length=0.14,
    )
    sig_accent = RoundedRectangle(
        corner_radius=0.05,
        width=0.72,
        height=0.12,
        fill_color=col,
        fill_opacity=0.88,
        stroke_width=0,
    )
    sig_bar = rtl_row(sig_accent, sig_line, buff=0.20)

    sub_lbl = _ch03_lbl(subtitle, max_width=width - 0.44, color=C.CREAM, size=38, alignment="CENTER")
    inner = VGroup(top_row, lines, sig_bar, sub_lbl).arrange(DOWN, buff=0.26)
    doc = VGroup(sheet, inner)
    doc.seal = sig_bar
    return doc


# ------------------------------------------------------------------ S18


class S18CloudPromise(ShotScene):
    """Goal 3: Data localization & sovereign national cloud — Iraq map on RIGHT
    enriched with pulsing server nodes and 4 animated incoming data-packet streams."""

    def construct(self):
        plate_mob = _ch03_plate(
            "s18_iraqi_cloud_promise.jpg",
            darken=0.36,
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
        teal_c = ui_color(TEAL, C.BG)
        gold_c = ui_color(GOLD, C.BG)
        coral_c = ui_color(CORAL, C.BG)
        sky_c = ui_color(SKY, C.BG)

        iraq = iraq_map_mob(height=3.45, fill=TEAL, stroke=GOLD)

        # Internal pulsing server hub beacon inside Iraq + 4 incoming data-packet streams
        hub_core = Circle(radius=0.16, color=gold_c, fill_color=gold_c, fill_opacity=0.98, stroke_width=2.2)
        hub_ring = Circle(radius=0.34, color=gold_c, fill_color=gold_c, fill_opacity=0.22, stroke_width=2.4)
        center_node = VGroup(hub_ring, hub_core)

        north_node = Dot(radius=0.11, color=gold_c, fill_opacity=0.95).next_to(center_node, UP + LEFT * 0.25, buff=0.62)
        south_node = Dot(radius=0.11, color=gold_c, fill_opacity=0.95).next_to(center_node, DOWN + RIGHT * 0.35, buff=0.62)
        server_nodes = VGroup(center_node, north_node, south_node)

        # 4 incoming data streams converging into Iraq's borders
        s_top_l = Arrow(iraq.get_top() + LEFT * 1.35 + UP * 0.15, north_node.get_center(), color=sky_c, buff=0.12, stroke_width=3.6)
        s_top_r = Arrow(iraq.get_top() + RIGHT * 1.15 + UP * 0.15, north_node.get_center(), color=gold_c, buff=0.12, stroke_width=3.6)
        s_mid_l = Arrow(iraq.get_left() + LEFT * 0.55, center_node.get_center(), color=gold_c, buff=0.22, stroke_width=3.8)
        s_bot_l = Arrow(iraq.get_bottom() + LEFT * 1.25, south_node.get_center(), color=sky_c, buff=0.12, stroke_width=3.6)
        streams = VGroup(s_top_l, s_top_r, s_mid_l, s_bot_l)

        map_stage = VGroup(iraq, streams, server_nodes)

        # Native 3D Sovereign Cloud Server Tower (Prism chassis blades + Cylinder core)
        blade_bot = Prism(dimensions=[1.38, 0.20, 0.62], fill_color=teal_c, fill_opacity=0.92, stroke_width=0)
        blade_mid = Prism(dimensions=[1.22, 0.20, 0.56], fill_color=gold_c, fill_opacity=0.94, stroke_width=0)
        blade_top = Prism(dimensions=[1.06, 0.20, 0.50], fill_color=sky_c, fill_opacity=0.90, stroke_width=0)
        core_cyl = Cylinder(
            radius=0.18,
            height=0.28,
            direction=UP,
            fill_color=gold_c,
            fill_opacity=0.96,
            stroke_width=0,
            resolution=(1, 18),
        )
        server_tower_3d = VGroup(core_cyl, blade_top, blade_mid, blade_bot).arrange(DOWN, buff=0.05)
        server_tower_3d.rotate(20 * DEGREES, axis=RIGHT)
        server_tower_3d.rotate(-18 * DEGREES, axis=UP)

        inside = _ch03_lbl("داخل العراق", max_width=4.00, color=C.GOLD_LIGHT, size=42, alignment="CENTER")
        tower_row = rtl_row(server_tower_3d, inside, buff=0.24)
        map_col = VGroup(map_stage, tower_row).arrange(DOWN, buff=0.14)

        # LEFT: Concrete Sovereign Cloud & Shield Context (uncircled 1.33x inline icon + vertically centered text)
        col_title = _ch03_lbl("السحابة والبيانات", max_width=4.80, color=C.CREAM, size=42, alignment="RIGHT")
        shield_ic = _ch03_icon("shield-lock-fill", TEAL, paired_text=col_title)
        top_hdr = rtl_row(shield_ic, col_title, buff=0.22)
        rule = Line(ORIGIN, LEFT * 5.60, color=teal_c, stroke_width=3.0, stroke_opacity=0.82)
        b1 = _ch03_bullet_line("استضافة داخل البلد", TEAL, 5.60, size=38)
        b2 = _ch03_bullet_line("بلا قانون حماية", CORAL, 5.60, size=38)
        pillars = rtl_stack(top_hdr, rule, b1, b2, buff=0.26, aligned_edge=RIGHT)

        grid.split(
            map_col,
            pillars,
            buff=0.45,
            header_mob=hdr,
            gap=0.14,
            equalize_heights=False,
            primary_ratio=0.52,
            enforce_hierarchy=False,
        )

        show(
            self,
            "S18",
            plate_mob,
            None,
            [
                ("توطين", hdr, "rise"),
                ("البيانات", pillars, "rise"),
                ("داخل", iraq, "draw"),
                ("البلد", Group(streams, server_nodes, tower_row), "pop"),
                ("سحابة", None, "none"),
                ("حماية", None, "none"),
            ],
        )
        if getattr(self, "animate_mode", False):
            self.play(
                LaggedStart(
                    *[ShowPassingFlash(s.copy().set_color(gold_c), time_width=0.45) for s in streams],
                    lag_ratio=0.15,
                ),
                LaggedStartMap(Indicate, server_nodes, scale_factor=1.22, color=gold_c, lag_ratio=0.18),
                run_time=1.3,
                rate_func=EASE.expressive,
            )
            self.play(
                Indicate(shield_ic, scale_factor=1.15, color=coral_c),
                Rotate(server_tower_3d, angle=PI / 4, axis=UP),
                run_time=0.8,
                rate_func=EASE.standard,
            )


# ------------------------------------------------------------------ S19


class S19CloudExists(ShotScene):
    """National Data Center (Aug 2023) concrete server rack tower vs 2026 MOU document."""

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
        rack_2023 = _build_server_rack(NDC_LAUNCH_AR, "المركز الوطني", TEAL, width=4.95)
        mou_2026 = _build_mou_document("تعاون 2026", "مذكرات غير ملزمة", GOLD, width=4.95)

        link_row = rtl_row(rack_2023, mou_2026, buff=0.72)
        bridge = DashedLine(
            rack_2023.get_left(),
            mou_2026.get_right(),
            color=ui_color(GOLD, C.BG),
            stroke_width=3.6,
            dash_length=0.12,
        )
        full = VGroup(link_row, bridge)
        grid.place_in_body(full, header_mob=hdr, gap=0.20)

        show(
            self,
            "S19",
            plate_mob,
            None,
            [
                ("انفتح", hdr, "rise"),
                ("وعشرين", rack_2023, "pop"),
                ("مذكرة", Group(bridge, mou_2026), "pop"),
                ("وطنية", None, "none"),
            ],
        )
        if getattr(self, "animate_mode", False):
            self.play(
                LaggedStartMap(Indicate, rack_2023.leds, scale_factor=1.35, color=ui_color(GOLD, C.BG), lag_ratio=0.16),
                ShowPassingFlash(bridge.copy().set_color(ui_color(TEAL, C.BG)), time_width=0.5),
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
    """Dec 13–14, 2026 RTL timeline (كوكل & Commercis) paired with a concrete
    MOU Document != Operating Data Center visual card."""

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
        teal_c = ui_color(TEAL, C.BG)
        gold_c = ui_color(GOLD, C.BG)
        coral_c = ui_color(CORAL, C.BG)

        # RIGHT (Primary): Animated 3-stop RTL Timeline (strict كوكل & Commercis)
        items = [
            ("13 كانون الأول", "لقاء كوكل و Commercis", TEAL, True),
            ("14 كانون الأول", "مذكرة Commercis فقط", GOLD, False),
            ("الواقع اليوم", "لا التزام من كوكل", CORAL, True),
        ]
        row_w = 5.95
        lbl_fg = text_color(C.CREAM, C.BG)
        built_items = []
        google_logos = []
        for tag, label, raw_col, has_google in items:
            col = ui_color(raw_col, C.BG)
            halo = Circle(radius=0.20, color=col, fill_color=col, fill_opacity=0.24, stroke_width=2.8)
            core = Circle(radius=0.10, color=col, fill_color=col, fill_opacity=1.0, stroke_width=0)
            node = VGroup(halo, core)
            tag_mob = ar_paragraph(
                tag,
                max_width=row_w,
                size=38,
                color=text_color(col, C.BG),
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
            txt = rtl_stack(tag_mob, lbl_line, rule, buff=0.08, aligned_edge=RIGHT)
            row = rtl_row(node, txt, buff=0.20, aligned_edge=UP)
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

        # LEFT (Secondary): Concrete MOU Document != Operating Server Rack Visual Card (clean unboxed icons)
        vs_bg = RoundedRectangle(
            corner_radius=0.20,
            width=3.45,
            height=4.05,
            fill_color="#14102C",
            fill_opacity=0.95,
            stroke_color=gold_c,
            stroke_width=2.6,
        )
        neq_sym = shot_bignum("≠", size=58, color=text_color(CORAL, C.BG))
        doc_ic = _ch03_icon("file-earmark-text-fill", GOLD, paired_text=neq_sym)
        srv_ic = _ch03_icon("hdd-rack-fill", CORAL, paired_text=neq_sym)
        icon_row = rtl_row(doc_ic, neq_sym, srv_ic, buff=0.22)
        vs_lbl1 = _ch03_lbl("مذكرة تعاون", max_width=3.20, color=GOLD, size=38, alignment="CENTER")
        vs_lbl2 = _ch03_lbl("ليس مركزاً", max_width=3.20, color=CORAL, size=38, alignment="CENTER")
        vs_in = VGroup(icon_row, vs_lbl1, vs_lbl2).arrange(DOWN, buff=0.30)
        vs_card = VGroup(vs_bg, vs_in)

        grid.split(
            tl,
            vs_card,
            buff=0.22,
            header_mob=hdr,
            gap=0.16,
            equalize_heights=False,
            primary_ratio=0.66,
            enforce_hierarchy=False,
        )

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
                ("وقّعت", vs_card, "stamp"),
                ("استعداد", None, "none"),
                ("مشتغل", tl.rows[2], "pop"),
                ("ملزماً", None, "none"),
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
    """Decision fork: concrete sovereign data shield + padlock protecting 2023 core
    vs parallel duplicate rack cost-multiplier warning."""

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
        teal_c = ui_color(TEAL, C.BG)
        coral_c = ui_color(CORAL, C.BG)
        gold_c = ui_color(GOLD, C.BG)

        # RIGHT (Primary): Uncircled Sovereign Shield + Padlock over 2023 Server Core
        r_bg = RoundedRectangle(
            corner_radius=0.22,
            width=5.15,
            height=4.05,
            fill_color="#0F2030",
            fill_opacity=0.94,
            stroke_color=teal_c,
            stroke_width=2.8,
        )
        shield_ic = _ch03_icon("shield-lock-fill", TEAL, height=0.92)
        r_ttl = _ch03_lbl("مركز 2023", max_width=4.60, color=TEAL, size=40, alignment="CENTER")
        r_b1 = _ch03_bullet_line("البناء على القائم", TEAL, 4.55, size=38)
        r_b2 = _ch03_bullet_line("تجنب الازدواج", GOLD, 4.55, size=38)
        r_in = VGroup(shield_ic, r_ttl, rtl_stack(r_b1, r_b2, buff=0.16, aligned_edge=RIGHT)).arrange(DOWN, buff=0.26)
        r_panel = VGroup(r_bg, r_in)

        # LEFT (Secondary): Parallel Duplicate Rack + Cost Multiplier Warning (1.33x paired icons)
        l_bg = RoundedRectangle(
            corner_radius=0.22,
            width=5.15,
            height=4.05,
            fill_color="#281024",
            fill_opacity=0.94,
            stroke_color=coral_c,
            stroke_width=2.8,
        )
        x2_mob = shot_bignum("×2", size=44, color=text_color(GOLD, C.BG))
        dup_racks = VGroup(
            _ch03_icon("hdd-rack-fill", CORAL, paired_text=x2_mob),
            x2_mob,
            _ch03_icon("hdd-rack-fill", CORAL, paired_text=x2_mob),
        ).arrange(LEFT, buff=0.24)
        l_ttl = _ch03_lbl("خط موازٍ", max_width=4.60, color=CORAL, size=40, alignment="CENTER")
        l_b1 = _ch03_bullet_line("كلفة مضاعفة", CORAL, 4.55, size=38)
        l_b2 = _ch03_bullet_line("ملكية البيانات؟", GOLD, 4.55, size=38)
        l_in = VGroup(dup_racks, l_ttl, rtl_stack(l_b1, l_b2, buff=0.16, aligned_edge=RIGHT)).arrange(DOWN, buff=0.28)
        l_panel = VGroup(l_bg, l_in)

        pair = rtl_row(r_panel, l_panel, buff=0.45)
        grid.place_in_body(pair, header_mob=hdr, gap=0.20)

        show(
            self,
            "S20",
            plate_mob,
            None,
            [
                ("تكملون", hdr, "rise"),
                ("الموجود", r_panel, "pop"),
                ("خط ثاني بصفّه؟", l_panel, "pop"),
                ("يملك", None, "none"),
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
