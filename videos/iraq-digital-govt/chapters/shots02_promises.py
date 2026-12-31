"""Chapter 2 (S09–S17) — Visual & Kinetic Ground-Up RTL Rebuild.

Every shot pairs concrete, naturally proportioned 2D/3D objects (IraqPass and Ur
Portal smartphones, 1,048 segmented meter, dual-app collision visual, boxless
uncircled merge-vs-silo topology, contactless POS terminal, CBI Digital Dinar
flow, and 94% cash-dominance gauge/bars) with >= 3 sustained foreground motion
layers and strict 10% safe margins.
"""
from __future__ import annotations

from episode_facts import (
    CANONICAL_MINISTRY_NAME_AR,
    CASH_OUTSIDE_BANKS_PERCENT,
    MUDHER_SALIH_TITLE_AR,
)
from manim import (
    BOLD,
    DOWN,
    IN,
    LEFT,
    NORMAL,
    RIGHT,
    UP,
    Arrow,
    Circumscribe,
    Dot,
    Group,
    Indicate,
    LaggedStart,
    LaggedStartMap,
    ShowPassingFlash,
    VGroup,
)

from chapters._helpers import (
    centered_stack,
    shot_bignum,
    CH02_PLATES,
    bar_chart_rtl,
    chapter_plate as _ch02_plate,
    framed_portrait_clean,
    gauge_rtl,
    iraq_pass_phone,
    play_pill_rehook as _play_rehook_beat,
    rtl_grid,
    rtl_row,
    rtl_stack,
    show_cued as show,
    smartphone_mockup,
)
from components import ShotScene
from components.cards import (
    boxless_callout as _boxless_callout,
    layout_portrait_shot,
)
from components.icons import load_product_logo
from components.layout import (
    ar_single_label as _ch02_lbl,
    divider as _divider,
    scaled_ar_label,
    scaled_bullet_line as _scaled_bullet_line,
)
from components.shot_helpers import (
    attach_fg_float,
    attach_fg_flow_packets,
    attach_fg_pulse,
)
from components.three_d import radial_gauge_3d
from components.tokens import C, EASE, SIZE, ui_color
from components.badges import CORAL, GOLD, TEAL


# ------------------------------------------------------------------ S09



# ---------------------------------------------------------------------------
# Chapter 02 (Promises) Episode-Scoped Visual Builders
# ---------------------------------------------------------------------------

def _editorial_context(
    heading: str,
    bullets: list[tuple[str, str]],
    *,
    accent: str,
    width: float = 4.95,
    heading_size: int = 44,
    body_size: int = 28,
) -> VGroup:
    """Concise unboxed RTL editorial context column (Bold heading + Regular secondary bullets + right rail)."""
    col = ui_color(accent, C.BG)
    inner_w = width - 0.34
    if str(heading).strip().isascii():
        head_mob = VGroup(shot_bignum(str(heading).strip(), size=heading_size, color=C.GOLD_LIGHT))
        if float(head_mob.width) > inner_w:
            head_mob.scale_to_fit_width(inner_w)
    else:
        head_mob = _ch02_lbl(heading, max_width=inner_w, color=C.GOLD_LIGHT, size=heading_size, alignment="RIGHT")
    rule = _divider(color=col, width=inner_w, stroke_width=3.0, opacity=0.82)
    eff_body = min(int(body_size), int(heading_size * 2 // 3))
    parts = [head_mob, rule]
    for text, b_col in bullets:
        parts.append(
            _scaled_bullet_line(
                text, b_col, inner_w, size=eff_body, dot_radius=0.065, buff=0.18,
                text_pad=0.32, use_ui_color=True, fit_via_scale=True, weight="NORMAL",
            )
        )
    content = rtl_stack(*parts, buff=0.24, aligned_edge=RIGHT)
    rail = _divider(
        color=col, width=0.085, height=max(2.0, float(content.height) + 0.14),
        orientation="v", style="bar", opacity=0.92,
    )
    panel = rtl_row(rail, content, buff=0.22, aligned_edge=UP)
    panel.content = content
    panel.rail = rail
    return panel


def _geo_banknote_stack(color: str, *, height: float = 0.36) -> VGroup:
    """Clean geometric layered banknote glyph."""
    from manim import RoundedRectangle, Dot as _Dot
    col = ui_color(color, C.SURFACE_ELEVATED)
    w = height * 1.48
    h = height * 0.72
    back = RoundedRectangle(corner_radius=0.03, width=w, height=h, fill_opacity=0.0, stroke_color=col, stroke_width=1.8)
    front = RoundedRectangle(corner_radius=0.03, width=w, height=h, fill_color=C.SURFACE_DEEP, fill_opacity=0.94, stroke_color=col, stroke_width=2.2).shift(RIGHT * 0.04 + UP * 0.04)
    emblem = _Dot(radius=h * 0.22, color=col, fill_opacity=0.95).move_to(front.get_center())
    g = VGroup(back, front, emblem)
    g.scale_to_fit_height(height)
    return g


def _geo_bank_temple(color: str, *, height: float = 0.40) -> VGroup:
    """Clean geometric bank building glyph."""
    from manim import Polygon, Rectangle
    col = ui_color(color, C.SURFACE_ELEVATED)
    roof = Polygon([-0.26, 0.0, 0], [0.26, 0.0, 0], [0.0, 0.14, 0], fill_color=col, fill_opacity=0.94, stroke_width=0)
    cols = VGroup(*[Rectangle(width=0.06, height=0.20, fill_color=col, fill_opacity=0.94, stroke_width=0) for _ in range(3)]).arrange(RIGHT, buff=0.08)
    base = Rectangle(width=0.52, height=0.055, fill_color=col, fill_opacity=0.96, stroke_width=0)
    g = VGroup(roof, cols, base).arrange(DOWN, buff=0.03)
    g.scale_to_fit_height(height)
    return g


def _geo_warning_triangle(color: str, *, height: float = 0.58) -> VGroup:
    """Clean geometric warning triangle with exclamation mark."""
    from manim import Polygon, RoundedRectangle, Dot as _Dot
    col = ui_color(color, C.SURFACE_ELEVATED)
    tri = Polygon([-0.34, -0.26, 0], [0.34, -0.26, 0], [0.0, 0.34, 0], fill_opacity=0.0, stroke_color=col, stroke_width=3.2)
    bar = RoundedRectangle(corner_radius=0.02, width=0.065, height=0.22, fill_color=col, fill_opacity=0.96, stroke_width=0).shift(UP * 0.04)
    dot = _Dot(radius=0.04, color=col, fill_opacity=0.96).shift(DOWN * 0.15)
    g = VGroup(tri, bar, dot)
    g.scale_to_fit_height(height)
    return g


def ch02_build_ur_portal_phone():
    """Tall realistic ~9:19.5 Ur Portal smartphone (`width=2.36`, `height=4.85`)
    displaying the crisp official Ur Portal logo (uncircled), bold «بوابة أور»,
    and a 3x3 grid of animated digital e-service app tiles."""
    from components.icons import load_product_logo
    from components.tokens import ui_color

    ur_logo = load_product_logo("ur_portal.png", height=0.62)
    ur_logo.lint_ignore = True
    phone = smartphone_mockup(
        width=2.36,
        height=4.85,
        accent=ui_color(GOLD, C.BG),
        status_color=ui_color(GOLD, C.BG),
        title_text="بوابة أور",
        sub_text=None,
        emblem_mob=ur_logo,
        show_scan_arc=False,
        show_qr=False,
        show_chip=False,
        show_bars=False,
        show_app_grid=True,
        app_icons=(
            ("passport-fill", C.TEAL_LIGHT),
            ("person-vcard-fill", C.GOLD_LIGHT),
            ("file-earmark-check-fill", C.SKY_LIGHT),
            ("heart-pulse-fill", C.CORAL_ROSE),
            ("mortarboard-fill", C.GOLD_LIGHT),
            ("building-fill", C.TEAL_LIGHT),
            ("lightning-charge-fill", C.GOLD_LIGHT),
            ("car-front-fill", C.SKY_LIGHT),
            ("shield-fill-check", C.TEAL_LIGHT),
        ),
        title_size=40,
    )
    phone.shell_group = phone
    phone.apps_group = phone.app_tiles
    phone.ur_logo = ur_logo
    phone.ur_name = phone.title_mob
    return phone


def ch02_build_s12_total_1048():
    """Build the 3 concrete visuals, proportional split bar, KPI equation row, and
    caveat bar for S12Total1048 (457 paper + 591 electronic = 1,048 total)."""
    from manim import DOWN, LEFT, RIGHT, UP, Dot, Group, RoundedRectangle, VGroup
    from components.arabic import ar as _ar_core
    from components.cards import boxless_callout
    from components.icons import load_product_logo
    from components.layout import divider
    from components.tokens import text_color, ui_color
    from components.badges import CORAL

    coral_c, gold_c = ui_color(CORAL, C.BG), ui_color(GOLD, C.BG)

    sheet_b = RoundedRectangle(corner_radius=0.07, width=1.68, height=1.48, fill_color=C.CRIMSON_DARK, fill_opacity=0.90, stroke_color=coral_c, stroke_width=1.5, stroke_opacity=0.55).shift(LEFT * 0.12 + DOWN * 0.08)
    sheet_m = RoundedRectangle(corner_radius=0.07, width=1.68, height=1.48, fill_color=C.CRIMSON_DARK, fill_opacity=0.94, stroke_color=coral_c, stroke_width=1.8, stroke_opacity=0.72).shift(LEFT * 0.06 + DOWN * 0.04)
    sheet_f = RoundedRectangle(corner_radius=0.07, width=1.68, height=1.48, fill_color=C.SURFACE_DEEP, fill_opacity=0.97, stroke_color=C.CORAL_TINT, stroke_width=2.2)
    sheet_hdr = RoundedRectangle(corner_radius=0.03, width=1.22, height=0.09, fill_color=C.CORAL_TINT, fill_opacity=0.90, stroke_width=0).move_to(sheet_f.get_top() + DOWN * 0.22)
    sheet_lines = VGroup(
        *[divider(color=C.CREAM, width=1.12 - idx * 0.06, stroke_width=2.0, opacity=0.70 - idx * 0.12) for idx in range(4)]
    ).arrange(DOWN, buff=0.14, aligned_edge=RIGHT).move_to(sheet_f.get_center() + DOWN * 0.03)
    stamp_ring = Dot(radius=0.11, color=coral_c, fill_opacity=0.85).move_to(sheet_f.get_bottom() + UP * 0.22 + LEFT * 0.44)
    paper_obj = VGroup(sheet_b, sheet_m, sheet_f, sheet_hdr, sheet_lines, stamp_ring)

    tab_bezel = RoundedRectangle(corner_radius=0.14, width=2.28, height=1.56, fill_color=C.SURFACE_DEEP, fill_opacity=0.97, stroke_color=C.TEAL_LIGHT, stroke_width=2.4)
    tab_ur_logo = load_product_logo("ur_portal.png", height=0.28)
    tab_ur_logo.lint_ignore = True
    tab_ur_logo.move_to(tab_bezel.get_top() + DOWN * 0.22)
    tab_tiles = VGroup(
        *[
            RoundedRectangle(
                corner_radius=0.05, width=0.52, height=0.34,
                fill_color=C.TEAL_SURFACE if idx % 2 == 0 else C.NAVY_SURFACE, fill_opacity=0.95,
                stroke_color=C.TEAL_LIGHT if idx % 2 == 0 else gold_c, stroke_width=1.5,
            )
            for idx in range(6)
        ]
    ).arrange_in_grid(rows=2, cols=3, buff=0.10).move_to(tab_bezel.get_center() + DOWN * 0.16)
    elec_obj = Group(tab_bezel, tab_ur_logo, tab_tiles)

    tot_frame = RoundedRectangle(corner_radius=0.14, width=1.96, height=1.56, fill_color=C.AMBER_SURFACE, fill_opacity=0.97, stroke_color=C.GOLD_LIGHT, stroke_width=2.4)
    tot_bar = RoundedRectangle(corner_radius=0.03, width=1.56, height=0.08, fill_color=C.GOLD_LIGHT, fill_opacity=0.90, stroke_width=0).move_to(tot_frame.get_top() + DOWN * 0.20)
    tot_icon = load_product_logo("ur_portal.png", height=0.56).move_to(tot_frame.get_center() + UP * 0.02)
    tot_icon.lint_ignore = True
    mini_pa_w = 1.30 * (457.0 / 1048.0)
    tot_mini_bar = rtl_row(
        RoundedRectangle(corner_radius=0.04, width=mini_pa_w, height=0.10, fill_color=C.CORAL_TINT, fill_opacity=0.94, stroke_width=0),
        RoundedRectangle(corner_radius=0.04, width=1.30 - mini_pa_w, height=0.10, fill_color=C.TEAL_LIGHT, fill_opacity=0.94, stroke_width=0),
        buff=0.06,
    ).move_to(tot_frame.get_bottom() + UP * 0.22)
    total_obj = Group(tot_frame, tot_bar, tot_icon, tot_mini_bar)

    total_w, bar_gap = 10.90, 0.14
    paper_w = (total_w - bar_gap) * (457.0 / 1048.0)
    seg_paper = RoundedRectangle(corner_radius=0.06, width=paper_w, height=0.15, fill_color=C.CORAL_TINT, fill_opacity=0.95, stroke_width=0)
    seg_elec = RoundedRectangle(corner_radius=0.06, width=(total_w - bar_gap) - paper_w, height=0.15, fill_color=C.TEAL_LIGHT, fill_opacity=0.95, stroke_width=0)
    meter = rtl_row(seg_paper, seg_elec, buff=bar_gap)

    def _kpi_stat(val: str, lbl: str, accent: str, num_col: str, visual):
        rule = divider(color=ui_color(accent, C.BG), width=2.25, stroke_width=2.4, opacity=0.90)
        v = shot_bignum(val, size=56, color=num_col)
        t = _ar_core(lbl, size=38.0, color=text_color(C.CREAM, C.BG), weight="BOLD")
        t.scale(30.0 / 38.0)
        t._effective_font_size = 30.0
        if t.width > 2.90:
            fit_s = 2.90 / float(t.width)
            t.scale(fit_s)
            t._effective_font_size *= fit_s
        return centered_stack(visual, rule, v, t, buff=0.14)

    k_pa = _kpi_stat("457", "ورقي", CORAL, C.CORAL_TINT, paper_obj)
    k_el = _kpi_stat("591", "إلكتروني", TEAL, C.TEAL_LIGHT, elec_obj)
    k_tot = _kpi_stat("1,048", "الإجمالي", GOLD, C.GOLD_LIGHT, total_obj)
    plus_op = shot_bignum("+", size=44, color=C.CREAM)
    eq_op = shot_bignum("=", size=44, color=C.GOLD_LIGHT)

    kpi_row = rtl_row(k_pa, plus_op, k_el, eq_op, k_tot, buff=0.48, aligned_edge=UP)
    k_tot[-1].match_y(k_el[-1])
    k_pa[-1].match_y(k_el[-1])
    plus_op.match_y(k_el[-2])
    eq_op.match_y(k_el[-2])

    caveat_bar = boxless_callout(
        "إعلان نيسان 2025 — مو عدد اليوم", CORAL,
        icon_name="exclamation-triangle-fill", max_width=10.4, size=26,
        text_col=C.CORAL_TINT, underline=False, secondary=True,
    )
    body = centered_stack(kpi_row, meter, caveat_bar, buff=0.32)
    return body, paper_obj, elec_obj, total_obj, meter, k_pa, plus_op, k_el, eq_op, k_tot, caveat_bar


def ch02_build_merge_vs_silo_diagram():
    """Boxless RTL architectural comparison for S14UnifyOrRepeat: Unified Gateway (RIGHT)
    vs Duplicated Silos (LEFT) with zero circled icons (replaces `check-circle-fill` with
    a boxless uncircled `shield-check` + architectural plinth bar)."""
    from manim import BOLD, DOWN, LEFT, NORMAL, RIGHT, UP, Arrow, DashedLine, Group, Line, Polygon, VGroup
    from components.arabic import ar as _ar_core
    from components.icons import load_product_logo
    from components.layout import ar_single_label, divider as _divider, scaled_ar_label
    from components.tokens import text_color, ui_color
    from components.badges import CORAL

    teal_c, gold_c, coral_c = ui_color(TEAL, C.BG), ui_color(GOLD, C.BG), ui_color(CORAL, C.BG)
    col_w = 5.10

    def _entity_title(text: str, *, max_width: float = 1.90, size: int = 27):
        t_col = text_color(C.CREAM, C.BG)
        base_pt = 38.0
        target_pt = max(24.0, float(size))
        mob = _ar_core(str(text).strip(), size=base_pt, color=t_col, weight=BOLD, allow_latin=str(text).strip().isascii())
        if target_pt < base_pt:
            mob.scale(target_pt / base_pt)
            mob._effective_font_size = target_pt
        if max_width and mob.width > float(max_width):
            fit_scale = float(max_width) / float(mob.width)
            mob.scale(fit_scale)
            mob._effective_font_size = float(getattr(mob, "_effective_font_size", target_pt)) * fit_scale
        return mob

    def _ur_entity(accent_col: str):
        ur_emblem = load_product_logo("ur_portal.png", height=0.54)
        ur_emblem.lint_ignore = True
        ur_cap = _entity_title("بوابة أور")
        ur_bar = _divider(color=accent_col, width=1.32, stroke_width=2.6, opacity=0.85)
        grp = Group(ur_emblem, ur_cap, ur_bar).arrange(DOWN, buff=0.14)
        grp.emblem, grp.cap, grp.bar = ur_emblem, ur_cap, ur_bar
        return grp

    def _qmark_entity(accent_col: str):
        q_fg = _ar_core("؟", size=54, color=accent_col, weight=BOLD)
        q_fg.scale_to_fit_height(0.68)
        q_fg.lint_ignore = True
        ip_cap = _entity_title("عراق باس")
        ip_bar = _divider(color=accent_col, width=1.32, stroke_width=2.6, opacity=0.85)
        grp = Group(q_fg, ip_cap, ip_bar).arrange(DOWN, buff=0.14)
        grp.emblem, grp.cap, grp.bar = q_fg, ip_cap, ip_bar
        return grp

    def _align_entity_pair(left_ent, right_ent, mid_glyph=None, *, buff: float = 0.92):
        items = [left_ent, right_ent] if mid_glyph is None else [left_ent, mid_glyph, right_ent]
        row = Group(*items).arrange(RIGHT, buff=buff, aligned_edge=DOWN)
        right_ent.emblem.match_y(left_ent.emblem)
        if mid_glyph is not None:
            mid_glyph.match_y(left_ent.emblem)
        return row

    r_hdr_txt = ar_single_label("خيار التوحيد", max_width=col_w, color=C.TEAL_LIGHT, size=44, alignment="RIGHT", weight="BOLD")
    r_hdr_rule = _divider(color=teal_c, width=col_w, stroke_width=2.4, opacity=0.90)
    l_hdr_txt = ar_single_label("خيار التكرار", max_width=col_w, color=C.CORAL_TINT, size=44, alignment="RIGHT", weight="BOLD")
    l_hdr_rule = _divider(color=coral_c, width=col_w, stroke_width=2.4, opacity=0.90)

    s_ur, s_ip = _ur_entity(coral_c), _qmark_entity(coral_c)
    x_ic = VGroup(
        Line([-0.16, -0.16, 0], [0.16, 0.16, 0], color=coral_c, stroke_width=4.6),
        Line([-0.16, 0.16, 0], [0.16, -0.16, 0], color=coral_c, stroke_width=4.6),
    )
    x_ic.lint_ignore = True
    l_top_nodes = _align_entity_pair(s_ip, s_ur, mid_glyph=x_ic, buff=0.42)

    n_ur, n_ip = _ur_entity(teal_c), _qmark_entity(teal_c)
    pair_span = float(s_ur.get_left()[0] - s_ip.get_right()[0])
    r_top_nodes = _align_entity_pair(n_ip, n_ur, buff=pair_span)

    # Boxless uncircled unified-gateway outcome (geometric diamond beacon + accent rule)
    n_hub_lbl = scaled_ar_label("بوابة واحدة", max_width=col_w - 0.70, color=C.GOLD_LIGHT, size=28, alignment="RIGHT", fit_via_scale=True, weight=BOLD)
    n_hub_ic = VGroup(
        Polygon([0, 0.20, 0], [0.18, 0, 0], [0, -0.20, 0], [-0.18, 0, 0], fill_color=teal_c, fill_opacity=0.26, stroke_color=teal_c, stroke_width=2.6),
        Dot(radius=0.065, color=gold_c, fill_opacity=0.96),
    )
    n_hub_ic.lint_ignore = True
    n_hub_row = rtl_row(n_hub_ic, n_hub_lbl, buff=0.16)
    n_hub_ic.match_y(n_hub_lbl)
    n_hub_rule = _divider(color=gold_c, width=col_w, stroke_width=3.0, opacity=0.90)
    n_hub = VGroup(n_hub_row, n_hub_rule).arrange(DOWN, buff=0.14)
    n_hub_row.match_x(n_hub_rule)

    s_out_lbl = scaled_ar_label("تشتيت المواطن", max_width=col_w, color=C.CREAM, size=28, alignment="RIGHT", fit_via_scale=True, weight=NORMAL)
    s_out_rule = _divider(color=coral_c, width=col_w, stroke_width=3.0, opacity=0.88)

    col_gap = 0.46
    icon_gap = col_gap + max(0.0, (col_w - float(r_top_nodes.width)) * 0.5)
    v_div = _divider(color=C.CREAM, height=4.4, orientation="v", stroke_width=3.0, opacity=0.72)

    r_top_nodes.next_to(v_div, RIGHT, buff=icon_gap)
    l_top_nodes.next_to(v_div, LEFT, buff=icon_gap).match_y(r_top_nodes)
    icon_row = Group(r_top_nodes, l_top_nodes).match_y(v_div)

    hdr_y = float(icon_row.get_top()[1]) + 0.82
    r_hdr_rule.next_to(v_div, RIGHT, buff=col_gap).set_y(hdr_y)
    l_hdr_rule.next_to(v_div, LEFT, buff=col_gap).set_y(hdr_y)
    taller_hdr = r_hdr_txt if float(r_hdr_txt.height) >= float(l_hdr_txt.height) else l_hdr_txt
    shorter_hdr = l_hdr_txt if taller_hdr is r_hdr_txt else r_hdr_txt
    taller_rule = r_hdr_rule if taller_hdr is r_hdr_txt else l_hdr_rule
    shorter_rule = l_hdr_rule if taller_hdr is r_hdr_txt else r_hdr_rule
    taller_hdr.next_to(taller_rule, UP, buff=0.14).align_to(taller_rule, RIGHT)
    shorter_hdr.align_to(taller_hdr, UP).align_to(shorter_rule, RIGHT)
    r_hdr, l_hdr = VGroup(r_hdr_txt, r_hdr_rule), VGroup(l_hdr_txt, l_hdr_rule)

    bot_y = float(icon_row.get_bottom()[1]) - 0.82
    n_hub.next_to(v_div, RIGHT, buff=col_gap).set_y(bot_y - float(n_hub.height) / 2.0)
    s_out_rule.next_to(v_div, LEFT, buff=col_gap).match_y(n_hub_rule)
    s_out_lbl.match_x(s_out_rule).match_y(n_hub_lbl)
    s_out = VGroup(s_out_lbl, s_out_rule)

    r_target_y, r_target_x = float(n_hub_row.get_top()[1]) + 0.14, float(n_hub_row.get_center()[0])
    a_r1 = Arrow(n_ur.get_bottom() + DOWN * 0.06, RIGHT * (r_target_x + 0.34) + UP * r_target_y, color=teal_c, buff=0.06, stroke_width=2.6, tip_length=0.22)
    a_r2 = Arrow(n_ip.get_bottom() + DOWN * 0.06, RIGHT * (r_target_x - 0.34) + UP * r_target_y, color=teal_c, buff=0.06, stroke_width=2.6, tip_length=0.22)

    l_target_y = float(s_out_lbl.get_top()[1]) + 0.14
    d_l1 = DashedLine(RIGHT * float(s_ur.get_center()[0]) + UP * (float(s_ur.get_bottom()[1]) - 0.08), RIGHT * float(s_ur.get_center()[0]) + UP * l_target_y, color=coral_c, stroke_width=2.4, dash_length=0.11)
    d_l2 = DashedLine(RIGHT * float(s_ip.get_center()[0]) + UP * (float(s_ip.get_bottom()[1]) - 0.08), RIGHT * float(s_ip.get_center()[0]) + UP * l_target_y, color=coral_c, stroke_width=2.4, dash_length=0.11)

    right_panel = Group(r_hdr, r_top_nodes, n_hub, a_r1, a_r2)
    left_panel = Group(l_hdr, l_top_nodes, s_out, d_l1, d_l2)
    div_top = max(float(right_panel.get_top()[1]), float(left_panel.get_top()[1]))
    div_bot = min(float(right_panel.get_bottom()[1]), float(left_panel.get_bottom()[1]))
    v_div.put_start_and_end_on(RIGHT * float(v_div.get_x()) + UP * div_top, RIGHT * float(v_div.get_x()) + UP * div_bot)

    pair = Group(right_panel, v_div, left_panel)
    pair.right_panel, pair.divider, pair.left_panel = right_panel, v_div, left_panel
    pair.right_icon, pair.left_icon = r_top_nodes, l_top_nodes
    pair.merge_arrows, pair.silo_lines = VGroup(a_r1, a_r2), VGroup(d_l1, d_l2)
    pair.right_qmark, pair.left_qmark, pair.x_ic, pair.n_hub = n_ip.emblem, s_ip.emblem, x_ic, n_hub
    return pair


def ch02_build_pos_terminal_visual():
    """Realistic animated handheld POS payment terminal (~1:2 vertical) + ISO/IEC 7810 ID-1
    contactless bank card (1.586:1) built with `block_3d` + cash-to-zero meter."""
    from manim import DOWN, ORIGIN, PI, RIGHT, UP, Arc, Rectangle, RoundedRectangle, VGroup
    from components.three_d import block_3d
    from components.tokens import tag_ui_contrast, ui_color
    from components.badges import CORAL

    teal_c, gold_c, coral_c = ui_color(TEAL, C.BG), ui_color(GOLD, C.BG), ui_color(CORAL, C.BG)

    body = RoundedRectangle(corner_radius=0.26, width=2.26, height=4.28, fill_color=C.NAVY_SURFACE, fill_opacity=0.98, stroke_color=C.SLATE_MUTED, stroke_width=2.8)
    receipt_slot = tag_ui_contrast(
        RoundedRectangle(corner_radius=0.03, width=1.40, height=0.075, fill_color=C.BG_DEEP, fill_opacity=0.98, stroke_color=C.BORDER, stroke_width=1.2),
        check_stroke=True,
    ).align_to(body, UP).next_to(body.get_top(), DOWN, buff=0.16)
    pos_screen = RoundedRectangle(corner_radius=0.12, width=1.92, height=1.20, fill_color=C.NAVY_DEEP, fill_opacity=0.98, stroke_color=teal_c, stroke_width=2.0)
    scr_in = VGroup(shot_bignum("0", size=54, color=C.GOLD_LIGHT), _geo_banknote_stack(teal_c, height=0.30)).arrange(DOWN, buff=0.08).align_to(pos_screen, ORIGIN)
    screen_grp = VGroup(pos_screen, scr_in).next_to(receipt_slot, DOWN, buff=0.20).match_x(body)

    num_keys = [RoundedRectangle(corner_radius=0.05, width=0.52, height=0.29, fill_color=C.SLATE, fill_opacity=0.95, stroke_color=C.BORDER, stroke_width=1.1) for _ in range(9)]
    action_keys = [RoundedRectangle(corner_radius=0.05, width=0.52, height=0.29, fill_color=c, fill_opacity=0.90, stroke_width=0) for c in (coral_c, gold_c, teal_c)]
    keys = VGroup(*num_keys, *action_keys).arrange_in_grid(rows=4, cols=3, buff=0.14).next_to(screen_grp, DOWN, buff=0.32).match_x(body)
    card_slot = tag_ui_contrast(
        RoundedRectangle(corner_radius=0.03, width=1.34, height=0.07, fill_color=C.BG_DEEP, fill_opacity=0.98, stroke_color=teal_c, stroke_width=1.2, stroke_opacity=0.80),
        check_stroke=True,
    ).align_to(body, DOWN).next_to(body.get_bottom(), UP, buff=0.18).match_x(body)
    terminal = VGroup(body, receipt_slot, screen_grp, keys, card_slot)

    card_bg = RoundedRectangle(corner_radius=0.15, width=2.54, height=1.60, fill_color=C.PANEL_SURFACE, fill_opacity=0.96, stroke_color=gold_c, stroke_width=2.4)
    chip = block_3d(width=0.40, height=0.30, depth=0.06, color=gold_c, fill_opacity=0.92)
    card_ic = VGroup(
        Arc(radius=0.09, start_angle=-PI / 3, angle=2 * PI / 3, color=teal_c, stroke_width=2.4),
        Arc(radius=0.16, start_angle=-PI / 3, angle=2 * PI / 3, color=teal_c, stroke_width=2.2),
        Arc(radius=0.23, start_angle=-PI / 3, angle=2 * PI / 3, color=teal_c, stroke_width=2.0),
    )
    card_ic.lint_ignore = True
    card_top = rtl_row(chip, card_ic, buff=1.24)
    card_bars = VGroup(
        RoundedRectangle(corner_radius=0.03, width=1.94, height=0.09, fill_color=C.CREAM, fill_opacity=0.72, stroke_width=0),
        RoundedRectangle(corner_radius=0.03, width=1.22, height=0.085, fill_color=teal_c, fill_opacity=0.75, stroke_width=0),
    ).arrange(DOWN, buff=0.09, aligned_edge=RIGHT)
    card = VGroup(card_bg, VGroup(card_top, card_bars).arrange(DOWN, buff=0.30).align_to(card_bg, ORIGIN))

    waves = VGroup(
        Arc(radius=0.26, start_angle=-PI / 3, angle=2 * PI / 3, color=teal_c, stroke_width=3.2),
        Arc(radius=0.44, start_angle=-PI / 3, angle=2 * PI / 3, color=gold_c, stroke_width=2.6),
        Arc(radius=0.62, start_angle=-PI / 3, angle=2 * PI / 3, color=teal_c, stroke_width=2.0),
    )
    m_track = tag_ui_contrast(
        RoundedRectangle(corner_radius=0.06, width=2.54, height=0.16, fill_color=C.CRIMSON_DARK, fill_opacity=0.95, stroke_color=coral_c, stroke_width=1.4),
        check_stroke=True,
    )
    m_zero_mark = Rectangle(width=0.05, height=0.26, fill_color=gold_c, fill_opacity=1.0, stroke_width=0).align_to(m_track, RIGHT).match_y(m_track)
    meter = VGroup(shot_bignum("0%", size=42, color=C.CREAM), VGroup(m_track, m_zero_mark)).arrange(DOWN, buff=0.14)

    left_side = VGroup(card, meter).arrange(DOWN, buff=0.44)
    waves.next_to(card, RIGHT, buff=0.14)
    card_unit = VGroup(left_side, waves)

    full = VGroup(terminal, card_unit)
    full.terminal, full.card_unit, full.card, full.waves, full.meter, full.m_fill = terminal, card_unit, card, waves, meter, m_zero_mark
    return full


class S09IraqPass(ShotScene):
    """Goal 1: Tall animated IraqPass smartphone mockup on RIGHT (revealed within
    first 2.5s) paired with boxless RTL editorial context and «بلا موعد» callout on LEFT."""

    def construct(self):
        plate_mob = _ch02_plate(
            "s09_iraq_pass_microchip.jpg", darken=0.26, tint=0.22, focus=(0.50, 0.50),
        ).scale(1.65)
        grid = rtl_grid()
        hdr = grid.header_zone("عراق باس", accent=TEAL, title_size=SIZE.main_title)
        phone = iraq_pass_phone(
            width=2.54, height=5.12, accent=TEAL, status_color=TEAL,
            title_text="عراق باس", title_size=34, sub_text=None, emblem_text="؟",
            show_scan_arc=False, show_qr=False, show_chip=False, show_bars=False,
            show_app_grid=True,
            app_icons=(
                ("grid-fill", C.TEAL), ("passport-fill", C.SKY_LIGHT), ("wallet2", C.GOLD),
                ("heart-pulse-fill", C.CORAL), ("person-vcard-fill", C.TEAL_LIGHT),
                ("file-earmark-text-fill", C.GOLD_LIGHT), ("building-fill", C.SKY_LIGHT),
                ("qr-code-scan", C.TEAL), ("gear-fill", C.CREAM),
            ),
            show_dock=True, show_status_chrome=True,
        )
        context = _editorial_context(
            "المعلن والغائب",
            [("تطبيق موحد", TEAL), ("إعلان 6 تشرين الثاني", GOLD), ("بلا قائمة خدمات", CORAL)],
            accent=TEAL, width=7.90, heading_size=48, body_size=26,
        )
        no_date_pill = _boxless_callout(
            "بلا موعد", CORAL, icon_name="calendar-x-fill", max_width=4.20,
            size=28, text_col=C.CORAL_TINT, underline=True, secondary=True,
        )
        left_col = rtl_stack(context, no_date_pill, buff=0.42, aligned_edge=RIGHT)
        grid.split(phone, left_col, buff=0.68, header_mob=hdr, gap=0.18, equalize_heights=False, enforce_hierarchy=False, align_y_target=phone)

        def _s09_motion(scene):
            attach_fg_float(scene, phone, amp=0.04, freq=1.4)
            attach_fg_pulse(scene, phone.bio_ring, base_opacity=0.90, amp=0.10, freq=2.0, scale_amp=0.05)
            attach_fg_pulse(scene, no_date_pill, base_opacity=0.88, amp=0.12, freq=1.9, phase=1.1)
            scene.play(Indicate(phone.bio_ring, scale_factor=1.12, color=ui_color(GOLD, C.BG)), run_time=1.0, rate_func=EASE.expressive)
            scene.play(Circumscribe(no_date_pill, color=ui_color(CORAL, C.BG), fade_out=False), LaggedStartMap(Indicate, phone.app_tiles, scale_factor=1.10, color=ui_color(TEAL, C.BG), lag_ratio=0.06), run_time=1.0, rate_func=EASE.standard)

        # Reveal header + hero phone immediately in opening beat (< 2.5s)
        show(
            self, "S09", plate_mob, hdr,
            [
                (None, phone, "zoom"),
                ("الاستعداد", context, "rise"),
                ("لإطلاقه", None, "none"),
                ("خدمات", no_date_pill, "pop"),
            ],
            place_head=False, head_cue=None, fg_motion=_s09_motion,
        )


# ------------------------------------------------------------------ S10


class S10UrExisting(ShotScene):
    """Ur Portal existing since 2021 — tall smartphone on RIGHT with official Ur Portal logo
    and animated e-service app tiles paired with RTL editorial context on LEFT."""

    def construct(self):
        plate_mob = _ch02_plate("ziggurat.jpg", darken=0.28, tint=0.32, focus=(0.45, 0.48))
        grid = rtl_grid()
        hdr = grid.header_zone("الوزارة ما تبدي من الصفر", accent=GOLD, title_size=SIZE.main_title)
        phone = ch02_build_ur_portal_phone()
        context = _editorial_context(
            "البنية القائمة",
            [("قاعدة منذ 2021", GOLD), ("بيانات 2025", TEAL), ("بلا نقل صريح", CORAL)],
            accent=GOLD, width=8.05, heading_size=48, body_size=28,
        )
        grid.split(phone, context, buff=0.72, header_mob=hdr, gap=0.18, equalize_heights=False, enforce_hierarchy=False, align_y_target=phone)

        def _s10_motion(scene):
            attach_fg_float(scene, phone, amp=0.04, freq=1.4)
            attach_fg_pulse(scene, phone.app_tiles[0], base_opacity=0.88, amp=0.12, freq=2.0)
            attach_fg_pulse(scene, phone.app_tiles[4], base_opacity=0.88, amp=0.12, freq=2.0, phase=1.4)
            scene.play(LaggedStartMap(Indicate, phone.app_tiles, scale_factor=1.14, color=ui_color(GOLD, C.BG), lag_ratio=0.12), run_time=1.1, rate_func=EASE.expressive)
            scene.play(Indicate(phone.ur_name, scale_factor=1.08, color=ui_color(TEAL, C.BG)), run_time=0.7, rate_func=EASE.standard)

        show(
            self, "S10", plate_mob, hdr,
            [("وقبله", phone.shell_group, "zoom"), ("بوابة", phone.apps_group, "pop"), ("أور", context, "rise")],
            place_head=False, head_cue="وقبله", fg_motion=_s10_motion,
        )


# ------------------------------------------------------------------ S11


class S11Counting(ShotScene):
    """591 electronic vs 457 paper services on Ur Portal (April 2025 announcement)."""

    def construct(self):
        plate_mob = CH02_PLATES.split_rel(
            "servers_cables.jpg", "inbox.jpg",
            darken=0.30, tint=0.28, seam=0.5, rfocus=(0.5, 0.45), lfocus=(0.42, 0.5),
            rzoom=1.08, rsat=1.08, lsat=0.95, rblur=4,
            scrims=(("top", 0.88, 0.46), ("bottom", 0.92, 0.50)),
        )
        plate_mob.shade_in_3d = True
        plate_mob.get_z_index_reference_point = lambda: IN * 1000
        grid = rtl_grid()
        hdr = grid.header_zone("ورقية على بوابة إلكترونية؟", accent=GOLD, title_size=SIZE.main_title)
        chart = bar_chart_rtl(
            [("خدمات إلكترونية", 591, "591", C.TEAL_LIGHT), ("خدمات ورقية", 457, "457", C.CORAL_TINT)],
            max_value=1048.0, width=7.10, bar_height=0.12, depth=0.08, row_buff=0.36,
            label_size=26, label_weight=NORMAL, label_color=C.CREAM, value_weight=BOLD,
        )
        paper_gauge = gauge_rtl(
            43.6, "خدمات ورقية", max_value=100.0, value_text="43.6%", is_percent=True,
            radius=1.54, stroke_width=10.0, color=C.CORAL_TINT,
            value_size=54, value_weight=BOLD, label_size=26, label_weight=NORMAL, label_color=C.CREAM,
        )
        date_chip = _boxless_callout(
            "نيسان 2025", GOLD, icon_name="calendar-event-fill", max_width=3.60,
            size=26, text_col=C.GOLD_LIGHT, underline=True, secondary=True,
        )
        callout = Group(paper_gauge, date_chip).arrange(DOWN, buff=0.30)
        grid.split(callout, chart, buff=0.46, header_mob=hdr, gap=0.18, equalize_heights=False, enforce_hierarchy=False, align_y_target=paper_gauge.ring)

        def _s11_motion(scene):
            attach_fg_float(scene, paper_gauge, amp=0.032, freq=1.4)
            attach_fg_pulse(scene, chart.rows[0], base_opacity=0.88, amp=0.10, freq=1.8)
            attach_fg_pulse(scene, chart.rows[1], base_opacity=0.86, amp=0.10, freq=1.8, phase=1.2)
            attach_fg_pulse(scene, date_chip, base_opacity=0.88, amp=0.12, freq=2.0, phase=2.0)
            scene.play(Indicate(chart.rows[0], scale_factor=1.05, color=ui_color(TEAL, C.BG)), run_time=0.75, rate_func=EASE.standard)
            scene.play(Indicate(chart.rows[1], scale_factor=1.06, color=ui_color(CORAL, C.BG)), Indicate(paper_gauge.ring, scale_factor=1.06, color=ui_color(CORAL, C.BG)), run_time=0.85, rate_func=EASE.expressive)
            scene.play(Circumscribe(date_chip, color=ui_color(GOLD, C.BG), fade_out=False), run_time=0.75, rate_func=EASE.standard)

        show(
            self, "S11", plate_mob, hdr,
            [("إلكترونية", chart.rows[0], "growx"), ("ورقية", Group(chart.rows[1], callout), "pop")],
            place_head=False, head_cue="إلكترونية", fg_motion=_s11_motion,
        )


# ------------------------------------------------------------------ S12


class S12Total1048(ShotScene):
    """1,048 total Ur Portal services — boxless concrete visual trio above a proportional
    split bar and RTL KPI equation (457 + 591 = 1,048) with >= 3 active motion layers."""

    def construct(self):
        plate_mob = _ch02_plate("s12_ur_portal_1048.jpg", darken=0.30, tint=0.30, blur=2)
        grid = rtl_grid()
        hdr = grid.header_zone("خدمات بوابة أور المعلنة", accent=GOLD, title_size=SIZE.main_title)
        coral_c, teal_c, gold_c = ui_color(CORAL, C.BG), ui_color(TEAL, C.BG), ui_color(GOLD, C.BG)

        body, paper_obj, elec_obj, total_obj, meter, k_pa, plus_op, k_el, eq_op, k_tot, caveat_bar = ch02_build_s12_total_1048()
        grid.place_in_body(body, header_mob=hdr, gap=0.18)

        def _s12_motion(scene):
            attach_fg_float(scene, paper_obj, amp=0.032, freq=1.4, phase=0.0)
            attach_fg_float(scene, elec_obj, amp=0.032, freq=1.4, phase=1.4)
            attach_fg_float(scene, total_obj, amp=0.032, freq=1.4, phase=2.8)
            attach_fg_pulse(scene, meter, base_opacity=0.88, amp=0.10, freq=2.0)
            scene.play(LaggedStart(Indicate(paper_obj, scale_factor=1.06, color=coral_c), Indicate(elec_obj, scale_factor=1.06, color=teal_c), Indicate(total_obj, scale_factor=1.06, color=gold_c), lag_ratio=0.22), run_time=1.0, rate_func=EASE.expressive)
            scene.play(ShowPassingFlash(meter.copy().set_color(C.CREAM), time_width=0.45), Indicate(k_tot, scale_factor=1.06, color=gold_c), run_time=0.85, rate_func=EASE.standard)
            scene.play(Circumscribe(caveat_bar, color=coral_c, fade_out=False), run_time=0.80, rate_func=EASE.standard)

        show(
            self, "S12", plate_mob, hdr,
            [
                ("ألف", Group(meter, k_tot), "growx"),
                ("خدماتها", Group(k_pa, plus_op, k_el, eq_op), "growx"),
                ("اليوم", caveat_bar, "pop"),
            ],
            place_head=False, head_cue="نيسان", fg_motion=_s12_motion,
        )


# ------------------------------------------------------------------ S13


class S13SameName(ShotScene):
    """Name collision: twin tall smartphones (2026 IraqPass with uncircled Arabic `؟` vs
    2021 MoH app with `iraqpass_2021.svg` logo) on RIGHT paired with editorial notes on LEFT."""

    def construct(self):
        plate_mob = CH02_PLATES.split_rel(
            "s13_iraqpass_identity.jpg", "covid_antigen_test.jpg",
            darken=0.26, tint=0.28, seam=0.5, rfocus=(0.45, 0.5), rzoom=1.05,
            lfocus=(0.82, 0.48), lzoom=1.42, lsat=1.04,
            scrims=(("top", 0.86, 0.44), ("bottom", 0.90, 0.50)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone("تطبيقان بنفس الاسم", accent=GOLD, title_size=SIZE.main_title)

        # Preserve PR #506 2021 iraqpass_2021.svg logo on phone_2021 & uncircled Arabic ؟ on phone_2026
        health_emblem = load_product_logo("iraqpass_2021.svg", height=0.72)
        phone_2026 = smartphone_mockup(
            width=2.22, height=4.70, accent=TEAL, status_color=TEAL,
            title_text="عراق باس", title_size=42, badge_text="2026", emblem_text="؟",
            show_scan_arc=False, show_qr=False, show_chip=False, show_bars=False,
            badge_size=42,
        )
        phone_2021 = smartphone_mockup(
            width=2.22, height=4.70, accent=GOLD, status_color=GOLD,
            title_text="عراق باس", title_size=42, badge_text="2021", emblem_mob=health_emblem,
            show_scan_arc=False, show_qr=False, show_chip=False, show_bars=False,
            badge_size=42,
        )
        col_c = ui_color(CORAL, C.BG)
        hub = _geo_warning_triangle(col_c, height=0.60)
        phones_row = rtl_row(phone_2026, hub, phone_2021, buff=0.30)
        beam_r = Arrow(phone_2026.get_left(), hub.get_right(), color=ui_color(TEAL, C.BG), buff=0.06, stroke_width=4.0)
        beam_l = Arrow(phone_2021.get_right(), hub.get_left(), color=ui_color(GOLD, C.BG), buff=0.06, stroke_width=4.0)
        phones_visual = Group(phones_row, beam_r, beam_l)

        notes_2026 = _editorial_context("عراق باس 2026", [("تطبيق موحد", TEAL), ("بلا موعد", CORAL)], accent=TEAL, width=4.95, heading_size=44, body_size=28)
        notes_2021 = _editorial_context("الصحة 2021", [("فحوص كورونا", GOLD), ("شهادات تلقيح", TEAL)], accent=GOLD, width=4.95, heading_size=44, body_size=28)
        left_notes = rtl_stack(notes_2026, notes_2021, buff=0.38, aligned_edge=RIGHT)
        grid.split(phones_visual, left_notes, buff=0.40, header_mob=hdr, gap=0.18, equalize_heights=False, enforce_hierarchy=False, align_y_target=phones_visual)

        def _s13_motion(scene):
            attach_fg_float(scene, phone_2026, amp=0.03, freq=1.6)
            attach_fg_float(scene, phone_2021, amp=0.03, freq=1.6, phase=1.4)
            attach_fg_pulse(scene, hub, base_opacity=0.85, amp=0.15, freq=2.4, scale_amp=0.06)
            p_r = attach_fg_flow_packets(scene, beam_r, color=TEAL, count=2, radius=0.055, speed=0.65)
            p_l = attach_fg_flow_packets(scene, beam_l, color=GOLD, count=2, radius=0.055, speed=0.65)
            scene.add(p_r, p_l)
            scene.play(ShowPassingFlash(beam_r.copy().set_color(col_c), time_width=0.5), ShowPassingFlash(beam_l.copy().set_color(col_c), time_width=0.5), Indicate(hub, scale_factor=1.22, color=col_c), run_time=0.95, rate_func=EASE.expressive)
            scene.play(Indicate(phone_2026, scale_factor=1.04, color=ui_color(TEAL, C.BG)), Indicate(notes_2026, scale_factor=1.04, color=ui_color(TEAL, C.BG)), run_time=0.75, rate_func=EASE.standard)
            scene.play(Indicate(phone_2021, scale_factor=1.04, color=ui_color(GOLD, C.BG)), Indicate(notes_2021, scale_factor=1.04, color=ui_color(GOLD, C.BG)), run_time=0.75, rate_func=EASE.standard)
            return [p_r, p_l]

        show(
            self, "S13", plate_mob, hdr,
            [
                ("نفسه", Group(notes_2026, phone_2026), "rise"),
                ("انستعمل", Group(phone_2021, beam_r, beam_l, hub), "stamp"),
                ("كورونا", notes_2021, "rise"),
                ("شهاداتها", None, "none"),
            ],
            place_head=False, head_cue="الاسم", fg_motion=_s13_motion,
        )


# ------------------------------------------------------------------ S14


class S14UnifyOrRepeat(ShotScene):
    """Decision fork: boxless unified gateway (RIGHT) vs duplicated silos (LEFT)
    with zero circled icons and >= 3 active motion layers."""

    def construct(self):
        plate_mob = CH02_PLATES.split_rel(
            "servers_cern.jpg", "servers_noir.jpg",
            darken=0.26, tint=0.28, seam=0.5, rfocus=(0.52, 0.5), lfocus=(0.5, 0.5),
            lzoom=1.05, lsat=0.65, lblur=1,
            scrims=(("top", 0.86, 0.44), ("bottom", 0.90, 0.48)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone("يوحّد بوابة أور… لو يكررها؟", accent=GOLD, title_size=SIZE.main_title)
        diagram = ch02_build_merge_vs_silo_diagram()
        grid.place_in_body(diagram, header_mob=hdr, gap=0.24)
        self.divider = diagram.divider
        self.right_icon = diagram.right_icon
        self.left_icon = diagram.left_icon

        def _s14_motion(scene):
            attach_fg_float(scene, diagram.right_qmark, amp=0.035, freq=1.5)
            attach_fg_float(scene, diagram.left_qmark, amp=0.03, freq=1.5, phase=1.2)
            p0 = attach_fg_flow_packets(scene, diagram.merge_arrows[0], color=TEAL, count=2, radius=0.05, speed=0.65)
            p1 = attach_fg_flow_packets(scene, diagram.merge_arrows[1], color=TEAL, count=2, radius=0.05, speed=0.65)
            attach_fg_pulse(scene, diagram.x_ic, base_opacity=0.85, amp=0.15, freq=2.2, scale_amp=0.06)
            scene.add(p0, p1)
            scene.play(ShowPassingFlash(diagram.merge_arrows.copy().set_color(ui_color(TEAL, C.BG)), time_width=0.5), Indicate(diagram.n_hub, scale_factor=1.08, color=ui_color(TEAL, C.BG)), run_time=0.95, rate_func=EASE.expressive)
            scene.play(Indicate(diagram.x_ic, scale_factor=1.25, color=ui_color(CORAL, C.BG)), ShowPassingFlash(diagram.silo_lines.copy().set_color(ui_color(CORAL, C.BG)), time_width=0.45), run_time=0.85, rate_func=EASE.standard)
            return [p0, p1]

        show(
            self, "S14", plate_mob, hdr,
            [("عراق", diagram.right_panel, "rise"), ("يوحّد", None, "none"), ("لو", Group(diagram.divider, diagram.left_panel), "pop"), ("يكررها", None, "none")],
            place_head=False, head_cue="فالاختبار", fg_motion=_s14_motion,
        )
        _play_rehook_beat(self, "rehook.ch02_zero_cash", "بس السؤال الأهم بعده جاي", word_timestamps=None)


# ------------------------------------------------------------------ S15


class S15ZeroCash(ShotScene):
    """Goal 2: Zero Cash — balanced [POS (RIGHT) | Center Text | Card + 0% Meter (LEFT)] layout."""

    def construct(self):
        plate_mob = _ch02_plate("wallet_coins.jpg", darken=0.36, tint=0.28, focus=(0.48, 0.48))
        grid = rtl_grid()
        hdr = grid.header_zone("صفر نقد؟", accent=GOLD, title_size=SIZE.main_title)
        pos_vis = ch02_build_pos_terminal_visual()
        context = _editorial_context(
            "شروط الطريق",
            [("حرفياً أم تقليل؟", GOLD), ("الثقة بالمصارف", TEAL), ("بلا موعد معلن", CORAL)],
            accent=GOLD, width=4.35, heading_size=42, body_size=26,
        )
        stage = rtl_row(pos_vis.terminal, context, pos_vis.card_unit, buff=0.48)
        grid.place_in_body(stage, header_mob=hdr, gap=0.20)

        def _s15_motion(scene):
            attach_fg_float(scene, pos_vis.card, amp=0.04, freq=1.6)
            attach_fg_pulse(scene, pos_vis.waves, base_opacity=0.78, amp=0.20, freq=2.2)
            attach_fg_pulse(scene, pos_vis.m_fill, base_opacity=0.88, amp=0.12, freq=2.0, phase=1.0)
            scene.play(pos_vis.card.animate.shift(RIGHT * 0.16), LaggedStartMap(Indicate, pos_vis.waves, scale_factor=1.22, color=ui_color(GOLD, C.BG), lag_ratio=0.18), run_time=0.95, rate_func=EASE.expressive)
            scene.play(pos_vis.card.animate.shift(LEFT * 0.16), Indicate(pos_vis.m_fill, scale_factor=1.18, color=ui_color(TEAL, C.BG)), run_time=0.75, rate_func=EASE.standard)

        show(
            self, "S15", plate_mob, hdr,
            [("صفر", pos_vis.terminal, "pop"), ("نقد", pos_vis.card_unit, "from"), ("بالحرف", context, "rise"), ("تقليل", None, "none")],
            place_head=False, head_cue="الهدف", fg_motion=_s15_motion,
        )


# ------------------------------------------------------------------ S16


class S16DigitalDinar(ShotScene):
    """Digital Dinar authority split: Mudher Mohammed Salih 2:3 portrait on RIGHT +
    Central Bank -> Ministry technical support flow on LEFT with >= 3 motion layers."""

    def construct(self):
        plate_mob = _ch02_plate("s16_digital_dinar_bank.jpg", darken=0.24, tint=0.30, focus=(0.50, 0.45))
        grid = rtl_grid()
        teal_c, gold_c = ui_color(TEAL, C.BG), ui_color(GOLD, C.BG)
        portrait = framed_portrait_clean("مظهر محمد صالح", width=3.45, height=5.18, border=GOLD, border_width=10, focus=(0.50, 0.20))

        info_w = 6.95
        full_hdr_w = grid.safe_x - grid.LOGO_CLEAR_LEFT_X
        title_mob = _ch02_lbl("من يصدر الدينار الرقمي؟", max_width=full_hdr_w, color=C.TEXT, size=SIZE.main_title, alignment="RIGHT")

        speaker_name = scaled_ar_label("مظهر محمد صالح", max_width=info_w, color=C.CREAM, size=30, alignment="RIGHT", fit_via_scale=True, weight=BOLD)
        speaker_role = scaled_ar_label(MUDHER_SALIH_TITLE_AR, max_width=info_w, color=C.GOLD_LIGHT, size=24, alignment="RIGHT", fit_via_scale=True, weight=NORMAL)
        speaker_block = rtl_stack(speaker_name, speaker_role, buff=0.12, aligned_edge=RIGHT)

        cbi_bar = _divider(color=gold_c, width=2.25, stroke_width=2.4, opacity=0.94)
        cbi_t1 = scaled_ar_label("البنك المركزي", max_width=2.35, color=C.GOLD_LIGHT, size=SIZE.body, alignment="RIGHT", fit_via_scale=True, weight=BOLD)
        cbi_t2 = scaled_ar_label("إصدار العملة", max_width=2.35, color=C.CREAM, size=24, alignment="RIGHT", fit_via_scale=True, weight=NORMAL)
        cbi_node = VGroup(cbi_bar, cbi_t1, cbi_t2).arrange(DOWN, buff=0.14)

        min_bar = _divider(color=teal_c, width=2.85, stroke_width=2.4, opacity=0.94)
        min_t1 = scaled_ar_label(CANONICAL_MINISTRY_NAME_AR, max_width=3.55, color=C.CREAM, size=SIZE.body, alignment="RIGHT", fit_via_scale=True, weight=BOLD)
        min_t2 = scaled_ar_label("دعم تقني فقط", max_width=3.55, color=C.TEAL_LIGHT, size=24, alignment="RIGHT", fit_via_scale=True, weight=NORMAL)
        min_node = VGroup(min_bar, min_t1, min_t2).arrange(DOWN, buff=0.14)

        flow_row = rtl_row(cbi_node, min_node, buff=0.88, aligned_edge=UP)
        arrow_y = float(cbi_t1.get_center()[1])
        ledger_arrow = Arrow([float(cbi_node.get_left()[0]), arrow_y, 0.0], [float(min_node.get_right()[0]), arrow_y, 0.0], color=gold_c, buff=0.14, stroke_width=2.8, max_tip_length_to_length_ratio=0.24)
        flow_visual = VGroup(flow_row, ledger_arrow)

        takeaway_dot = Dot(radius=0.06, color=gold_c, fill_opacity=0.95)
        takeaway_lbl = scaled_ar_label("السياسة النقدية حصرية للبنك المركزي", max_width=info_w - 0.30, color=C.CREAM, size=24, alignment="RIGHT", fit_via_scale=True, weight=NORMAL)
        takeaway = rtl_row(takeaway_dot, takeaway_lbl, buff=0.16)

        secondary_block = rtl_stack(speaker_block, flow_visual, takeaway, buff=0.32, aligned_edge=RIGHT)
        title_block, secondary_block = layout_portrait_shot(
            grid, portrait, title_mob, secondary_block,
            accent=GOLD, portrait_gap=0.45, header_gap=0.22,
        )

        def _s16_motion(scene):
            attach_fg_float(scene, cbi_node, amp=0.028, freq=1.4)
            attach_fg_float(scene, min_node, amp=0.028, freq=1.4, phase=1.4)
            attach_fg_pulse(scene, takeaway, base_opacity=0.88, amp=0.12, freq=2.0)
            pkts = attach_fg_flow_packets(scene, ledger_arrow, color=GOLD, count=3, radius=0.05, speed=0.65)
            scene.add(pkts)
            scene.play(Indicate(cbi_node, scale_factor=1.06, color=gold_c), ShowPassingFlash(ledger_arrow.copy().set_color(teal_c), time_width=0.5), run_time=0.90, rate_func=EASE.expressive)
            scene.play(Indicate(min_node, scale_factor=1.06, color=teal_c), Indicate(takeaway, scale_factor=1.04, color=gold_c), run_time=0.80, rate_func=EASE.standard)
            return pkts

        show(
            self, "S16", plate_mob, title_block,
            [("الدينار", Group(speaker_block, cbi_node), "rise"), ("الإلكتروني", portrait, "pop"), ("البنك", Group(ledger_arrow, min_node), "pop"), ("المركزي", takeaway, "rise")],
            place_head=False, head_cue="تقني", fg_motion=_s16_motion,
        )


# ------------------------------------------------------------------ S17


class S17Cash94(ShotScene):
    """~94% of issued currency outside banks — RTL donut gauge, sweeping share bars,
    and concrete banknote-vs-bank ratio visual with >= 3 active motion layers."""

    def construct(self):
        plate_mob = _ch02_plate("piggy.jpg", darken=0.26, tint=0.34, focus=(0.48, 0.56))
        grid = rtl_grid()
        hdr = grid.header_zone(f"{CASH_OUTSIDE_BANKS_PERCENT}% خارج المصارف", accent=CORAL, title_size=SIZE.main_title)
        gauge = radial_gauge_3d(
            CASH_OUTSIDE_BANKS_PERCENT / 100.0,
            outer_radius=1.74,
            inner_radius=1.58,
            depth=0.14,
            color=C.CORAL_TINT,
            track_color=C.TEAL_LIGHT,
            center_label=f"{CASH_OUTSIDE_BANKS_PERCENT}%",
            subtitle="خارج المصارف",
            label_size=54,
            subtitle_size=26,
            value_weight="BOLD",
            tilt_deg=(16.0, 0.0),
        )
        for _m in gauge.get_family():
            if hasattr(_m, "text"):
                _m.set_color(C.CREAM)
        bars = bar_chart_rtl(
            [("خارج المصارف", CASH_OUTSIDE_BANKS_PERCENT, f"{CASH_OUTSIDE_BANKS_PERCENT}%", C.CORAL_TINT), ("داخل المصارف", 100 - CASH_OUTSIDE_BANKS_PERCENT, f"{100 - CASH_OUTSIDE_BANKS_PERCENT}%", C.TEAL_LIGHT)],
            max_value=100.0, width=6.95, bar_height=0.12, depth=0.08, row_buff=0.28,
            label_size=26, label_weight=NORMAL, label_color=C.CREAM, value_weight=BOLD, is_percent=True,
        )
        cash_icons = VGroup(
            *[_geo_banknote_stack(ui_color(CORAL, C.BG), height=0.36) for _ in range(9)],
            _geo_bank_temple(ui_color(TEAL, C.BG), height=0.40),
        ).arrange(LEFT, buff=0.18)
        caveat = _boxless_callout(
            "تداول يومي أم اكتناز؟", GOLD, icon_name=None, max_width=6.95,
            size=26, text_col=C.GOLD_LIGHT, underline=True, secondary=True,
        )
        left_col = rtl_stack(bars, cash_icons, caveat, buff=0.30, aligned_edge=RIGHT)
        grid.split(gauge, left_col, buff=0.42, header_mob=hdr, gap=0.18, equalize_heights=False, enforce_hierarchy=False, align_y_target=gauge.ring)

        def _s17_motion(scene):
            attach_fg_float(scene, gauge, amp=0.032, freq=1.4)
            attach_fg_pulse(scene, bars.rows[0], base_opacity=0.88, amp=0.10, freq=1.9)
            attach_fg_pulse(scene, cash_icons, base_opacity=0.88, amp=0.10, freq=2.0, phase=1.1)
            scene.play(LaggedStartMap(Indicate, cash_icons[:-1], scale_factor=1.18, color=ui_color(CORAL, C.BG), lag_ratio=0.07), run_time=0.95, rate_func=EASE.expressive)
            scene.play(Indicate(gauge.ring, scale_factor=1.06, color=ui_color(CORAL, C.BG)), Indicate(bars.rows[0], scale_factor=1.04, color=ui_color(CORAL, C.BG)), run_time=0.80, rate_func=EASE.standard)
            scene.play(Circumscribe(caveat, color=ui_color(GOLD, C.BG), fade_out=False), Indicate(cash_icons[-1], scale_factor=1.20, color=ui_color(TEAL, C.BG)), run_time=0.75, rate_func=EASE.standard)

        show(
            self, "S17", plate_mob, hdr,
            [
                ("حوالي", gauge, "pop"), ("أربعة", bars.rows[0], "growx"), ("وتسعين", bars.rows[1], "growx"),
                ("العملة", cash_icons, "pop"), ("المصدرة", None, "none"), ("التداول", caveat, "pop"),
            ],
            place_head=False, head_cue="أيلول", fg_motion=_s17_motion,
        )


__all__ = [
    "S09IraqPass",
    "S10UrExisting",
    "S11Counting",
    "S12Total1048",
    "S13SameName",
    "S14UnifyOrRepeat",
    "S15ZeroCash",
    "S16DigitalDinar",
    "S17Cash94",
]
