"""Chapter 4 (S21–S29b) — Concrete 3D Visuals, Boxless Layouts & Multi-Layered Animation Rebuild.

Covers Goal 4 (e-commerce volume jump $4.0B -> $5.5B -> $5.6B, IQD unit-error
conversion at 1,510, offshore tax gap, constitutional tax rule, social-media ad
outflow with MP Youssef Al-Kilabi portrait, pass-through cost to citizens,
cash-on-delivery market reality with verified CBI Iraqi Dinar banknote, $150M
saving claim with Mustafa Al-Mousawi 2:3 headshot, sales vs profit distinction,
$84M/$168M tax math, and the $840M impossible ceiling).
"""
from __future__ import annotations

from components.three_d import server_rack

from functools import partial
from pathlib import Path

from episode_facts import (
    CBI_OFFICIAL_RATE_AR,
    CORPORATE_TAX_RATE_PERCENT,
    DINAR_CONVERSION_USD_AR,
    ECOMMERCE_SALES_AR,
    ECOMMERCE_SALES_BILLIONS,
    IMPOSSIBLE_TAX_CEILING_MILLIONS,
    PROFIT_TAX_HIGH_MILLIONS,
    PROFIT_TAX_LOW_MILLIONS,
    REPORTED_SAVINGS_SHORT_AR,
)
from manim import (
    BOLD,
    DOWN,
    LEFT,
    NORMAL,
    ORIGIN,
    RIGHT,
    UP,
    Arrow,
    Circumscribe,
    DashedLine,
    Group,
    ImageMobject,
    Indicate,
    LaggedStartMap,
    RoundedRectangle,
    ShowPassingFlash,
    VGroup,
)

from chapters._helpers import (
    bar_chart_rtl,
    CH02_PLATES,
    chapter_plate,
    framed_portrait_clean,
    play_pill_rehook as _play_rehook_beat,
    progress_bar_rtl,
    rtl_grid,
    rtl_row,
    rtl_stack,
    shot_bignum,
    smartphone_mockup,
)
from chapters._helpers import (
    show_cued as show,
)
from components import ShotScene
from components.arabic import ar_body_line, ar_numeric_expr
from components.badges import pct_num
from components.cards import layout_portrait_shot
from components.icons import load_brand_icon
from components.layout import (
    ar_single_label as _ch04_lbl,
    divider,
    scaled_ar_label as _ch04_scaled_lbl,
    scaled_bullet_line as _scaled_bullet_line,
)
from components.shot_helpers import attach_fg_float, attach_fg_flow_packets, attach_fg_pulse
from components.three_d import block_3d, plinth_3d, radial_gauge_3d, tower_3d
from components.tokens import C, EASE, SIZE, ui_color
from components.badges import CORAL, GOLD, SKY, TEAL

_ch04_plate = partial(chapter_plate, tint=0.30, sat=1.06)
_ch04_scaled_bullet = partial(
    _scaled_bullet_line,
    dot_radius=0.06,
    buff=0.16,
    text_pad=0.30,
    use_ui_color=True,
    fit_via_scale=False,
)


def _geo_truck(color: str, *, height: float = 0.72) -> VGroup:
    """Clean geometric delivery truck glyph."""
    from manim import Circle, Polygon, RoundedRectangle
    cargo = RoundedRectangle(corner_radius=0.05, width=0.62, height=0.42, fill_color=color, fill_opacity=0.26, stroke_color=color, stroke_width=2.4)
    cab = Polygon(
        [0.0, -0.21, 0], [0.28, -0.21, 0], [0.28, 0.04, 0], [0.14, 0.16, 0], [0.0, 0.16, 0],
        fill_color=color, fill_opacity=0.38, stroke_color=color, stroke_width=2.2,
    ).next_to(cargo, RIGHT, buff=0.03, aligned_edge=DOWN)
    w1 = Circle(radius=0.09, color=color, fill_color=C.SURFACE_DEEP, fill_opacity=1.0, stroke_width=2.4).move_to(cargo.get_bottom() + LEFT * 0.14 + DOWN * 0.03)
    w2 = Circle(radius=0.09, color=color, fill_color=C.SURFACE_DEEP, fill_opacity=1.0, stroke_width=2.4).move_to(cab.get_bottom() + RIGHT * 0.02 + DOWN * 0.03)
    g = VGroup(cargo, cab, w1, w2)
    g.scale_to_fit_height(height)
    g.lint_ignore = True
    return g


def _geo_wallet(color: str, *, height: float = 0.72) -> VGroup:
    """Clean geometric wallet glyph."""
    from manim import Dot, RoundedRectangle
    body = RoundedRectangle(corner_radius=0.08, width=0.82, height=0.58, fill_color=color, fill_opacity=0.24, stroke_color=color, stroke_width=2.6)
    flap = RoundedRectangle(corner_radius=0.05, width=0.30, height=0.20, fill_color=C.SURFACE_DEEP, fill_opacity=0.96, stroke_color=color, stroke_width=2.2).align_to(body, RIGHT).shift(RIGHT * 0.03)
    clasp = Dot(radius=0.045, color=color, fill_opacity=0.98).move_to(flap.get_center() + LEFT * 0.03)
    g = VGroup(body, flap, clasp)
    g.scale_to_fit_height(height)
    g.lint_ignore = True
    return g


def _geo_shield(color: str, *, alert: bool = False, height: float = 0.62) -> VGroup:
    """Clean geometric shield glyph."""
    from manim import Circle, Dot, Polygon, RoundedRectangle
    hull = Polygon(
        [0.0, 0.28, 0], [0.23, 0.18, 0], [0.20, -0.09, 0], [0.0, -0.28, 0], [-0.20, -0.09, 0], [-0.23, 0.18, 0],
        fill_color=color, fill_opacity=0.24, stroke_color=color, stroke_width=2.6,
    )
    if alert:
        mark = VGroup(
            RoundedRectangle(corner_radius=0.015, width=0.05, height=0.18, fill_color=color, fill_opacity=0.96, stroke_width=0).shift(UP * 0.05),
            Dot(radius=0.032, color=color, fill_opacity=0.96).shift(DOWN * 0.12),
        )
    else:
        mark = VGroup(
            RoundedRectangle(corner_radius=0.02, width=0.16, height=0.13, fill_color=color, fill_opacity=0.92, stroke_width=0).shift(DOWN * 0.03),
            Circle(radius=0.052, color=color, stroke_width=2.2).shift(UP * 0.06),
        )
    g = VGroup(hull, mark)
    g.scale_to_fit_height(height)
    g.lint_ignore = True
    return g


def _geo_building(color: str, *, height: float = 0.44) -> VGroup:
    """Clean geometric ministry building glyph."""
    from manim import Polygon, Rectangle
    roof = Polygon([-0.24, 0.0, 0], [0.24, 0.0, 0], [0.0, 0.13, 0], fill_color=color, fill_opacity=0.88, stroke_width=0)
    cols = VGroup(*[Rectangle(width=0.055, height=0.20, fill_color=color, fill_opacity=0.88, stroke_width=0) for _ in range(3)]).arrange(RIGHT, buff=0.075)
    base = Rectangle(width=0.48, height=0.05, fill_color=color, fill_opacity=0.95, stroke_width=0)
    g = VGroup(roof, cols, base).arrange(DOWN, buff=0.03)
    g.scale_to_fit_height(height)
    g.lint_ignore = True
    return g


def _geo_statute_book(color: str, *, height: float = 0.44) -> VGroup:
    """Clean geometric open statute book glyph."""
    from manim import Line, Polygon
    left_pg = Polygon([-0.24, 0.16, 0], [-0.02, 0.12, 0], [-0.02, -0.16, 0], [-0.24, -0.12, 0], fill_color=color, fill_opacity=0.26, stroke_color=color, stroke_width=2.0)
    right_pg = Polygon([0.02, 0.12, 0], [0.24, 0.16, 0], [0.24, -0.12, 0], [0.02, -0.16, 0], fill_color=color, fill_opacity=0.26, stroke_color=color, stroke_width=2.0)
    spine = Line([0.0, 0.12, 0], [0.0, -0.16, 0], color=color, stroke_width=2.4)
    g = VGroup(left_pg, right_pg, spine)
    g.scale_to_fit_height(height)
    g.lint_ignore = True
    return g


def _geo_globe(color: str, *, height: float = 0.42) -> VGroup:
    """Clean geometric wireframe globe glyph."""
    from manim import Circle, Ellipse, Line
    outer = Circle(radius=0.21, color=color, fill_color=color, fill_opacity=0.14, stroke_width=2.2)
    merid = Ellipse(width=0.20, height=0.42, color=color, stroke_width=1.8)
    eq = Line([-0.21, 0.0, 0], [0.21, 0.0, 0], color=color, stroke_width=1.8)
    g = VGroup(outer, merid, eq)
    g.scale_to_fit_height(height)
    g.lint_ignore = True
    return g


def _geo_banknotes(color: str, *, height: float = 0.46) -> VGroup:
    """Clean geometric layered banknotes glyph."""
    from manim import Dot, RoundedRectangle
    back = RoundedRectangle(corner_radius=0.04, width=0.62, height=0.34, fill_color=color, fill_opacity=0.26, stroke_color=color, stroke_width=1.8)
    front = RoundedRectangle(corner_radius=0.04, width=0.62, height=0.34, fill_color=C.SURFACE_DEEP, fill_opacity=0.95, stroke_color=color, stroke_width=2.2).shift(RIGHT * 0.05 + UP * 0.05)
    emblem = Dot(radius=0.075, color=color, fill_opacity=0.94).move_to(front.get_center())
    g = VGroup(back, front, emblem)
    g.scale_to_fit_height(height)
    g.lint_ignore = True
    return g


def _geo_mini_phone(color: str, *, height: float = 0.58) -> VGroup:
    """Clean geometric smartphone outline glyph."""
    from manim import RoundedRectangle
    body = RoundedRectangle(corner_radius=0.06, width=0.30, height=0.56, fill_color=color, fill_opacity=0.22, stroke_color=color, stroke_width=2.2)
    scr = RoundedRectangle(corner_radius=0.03, width=0.22, height=0.38, fill_color=C.SURFACE_DEEP, fill_opacity=0.92, stroke_color=color, stroke_width=1.2)
    bar = RoundedRectangle(corner_radius=0.01, width=0.10, height=0.02, fill_color=color, fill_opacity=0.90, stroke_width=0).next_to(scr, DOWN, buff=0.035)
    g = VGroup(body, scr, bar)
    g.scale_to_fit_height(height)
    g.lint_ignore = True
    return g


# ------------------------------------------------------------------ S21



# ---------------------------------------------------------------------------
# Chapter 04 (Money) Episode-Scoped Visual Builders
# ---------------------------------------------------------------------------

def ch04_build_s21_commerce_visual(ecommerce_sales_billions: float):
    """Concrete 3D e-commerce trade growth towers (4.0 -> 5.5 -> 5.6B) on RIGHT
    + proportional RTL bars on LEFT + boxless methodology warning strip."""
    from manim import DOWN, RIGHT, UP, Arrow, VGroup
    from components.cards import boxless_callout
    from components.three_d import plinth_3d, tower_3d
    from components.tokens import ui_color
    from components.badges import SKY

    sky_c, teal_c, gold_c = ui_color(SKY, C.BG), ui_color(TEAL, C.BG), ui_color(GOLD, C.BG)

    t1 = tower_3d(height=1.72, width=0.68, depth=0.38, color=sky_c, fill_opacity=0.92)
    t2 = tower_3d(height=2.36, width=0.68, depth=0.38, color=teal_c, fill_opacity=0.94)
    t3 = tower_3d(height=2.48, width=0.68, depth=0.38, color=gold_c, fill_opacity=0.96)
    towers = VGroup(t1, t2, t3).arrange(RIGHT, buff=0.34, aligned_edge=DOWN)
    base_plinth = plinth_3d(width=3.20, color=gold_c, height=0.14, depth=0.44, fill_opacity=0.82, tilt_deg=None)
    base_plinth.next_to(towers, DOWN, buff=0.04)

    n1 = shot_bignum("4.0", size=38, color=C.SKY_LIGHT).scale(0.80).next_to(t1, UP, buff=0.10)
    n2 = shot_bignum("5.5", size=38, color=C.TEAL_LIGHT).scale(0.80).next_to(t2, UP, buff=0.10)
    n3 = shot_bignum(f"{ecommerce_sales_billions:.1f}", size=38, color=C.GOLD_LIGHT).scale(0.85).next_to(t3, UP, buff=0.10)
    trend = Arrow(
        n1.get_top() + UP * 0.36, n3.get_top() + UP * 0.40,
        color=gold_c, buff=0.04, stroke_width=2.8, max_tip_length_to_length_ratio=0.14,
    )
    tower_stage = VGroup(base_plinth, towers, n1, n2, n3, trend)
    tower_stage.towers = towers
    tower_stage.trend = trend
    tower_stage.base_plinth = base_plinth

    chart = bar_chart_rtl(
        [
            ("تشرين الأول 2026", 4.0, "4.0 مليار", SKY),
            ("4 تشرين الثاني 2026", 5.5, "5.5 مليار", TEAL),
            ("23 تشرين الثاني 2026", ecommerce_sales_billions, f"{ecommerce_sales_billions:.1f} مليار", GOLD),
        ],
        max_value=6.0,
        width=7.10,
        bar_height=0.12,
        depth=0.08,
        row_buff=0.34,
        label_size=26,
        value_size=40,
        value_weight="BOLD",
    )
    for _row in chart.rows:
        if getattr(_row, "value_mob", None) is not None:
            _row.value_mob.set_color(C.CREAM)

    warn_strip = boxless_callout(
        "ثلاثة تقديرات متصاعدة بلا منهجية منشورة",
        GOLD,
        icon_name="exclamation-triangle-fill",
        max_width=10.4,
        size=26,
        text_col=C.CREAM,
        underline=False,
        secondary=True,
    )
    return tower_stage, chart, warn_strip


def ch04_build_s21b_currency_pipeline(
    ecommerce_sales_billions: float, cbi_rate_ar: str, dinar_conv_usd_ar: str, *, icon_height: float = 0.92
):
    """Concrete FX settlement instrument & valid LTR math equation: 5.6B IQD ÷ 1,510 = 3.7M USD."""
    from manim import DOWN, RIGHT, UP, Arrow, Circle, Dot, Polygon, Rectangle, RoundedRectangle, VGroup
    from components.cards import boxless_callout
    from components.three_d import plinth_3d
    from components.tokens import text_color, ui_color
    from components.badges import CORAL

    coral_c, teal_c, gold_c = ui_color(CORAL, C.BG), ui_color(TEAL, C.BG), ui_color(GOLD, C.BG)

    def _iqd_stack():
        b3 = RoundedRectangle(corner_radius=0.06, width=1.48, height=0.78, fill_color=C.CRIMSON_DARK, fill_opacity=0.88, stroke_color=coral_c, stroke_width=1.4, stroke_opacity=0.55).shift(RIGHT * 0.10 + DOWN * 0.08)
        b2 = RoundedRectangle(corner_radius=0.06, width=1.48, height=0.78, fill_color=C.CRIMSON_SURFACE, fill_opacity=0.92, stroke_color=coral_c, stroke_width=1.6, stroke_opacity=0.75).shift(RIGHT * 0.05 + DOWN * 0.04)
        b1 = RoundedRectangle(corner_radius=0.06, width=1.48, height=0.78, fill_color=C.SURFACE_DEEP, fill_opacity=0.97, stroke_color=C.CORAL_TINT, stroke_width=2.2)
        band = Rectangle(width=0.22, height=0.76, fill_color=coral_c, fill_opacity=0.78, stroke_width=0)
        med = Circle(radius=0.16, stroke_width=0, fill_color=C.CRIMSON_SURFACE, fill_opacity=0.95)
        grp = VGroup(b3, b2, b1, band, med, Dot(radius=0.055, color=C.CORAL_TINT))
        return grp

    def _cbi_facade():
        from components.tokens import tag_ui_contrast
        roof = tag_ui_contrast(
            Polygon([-0.80, 0.24, 0.0], [0.0, 0.56, 0.0], [0.80, 0.24, 0.0], fill_color=C.TEAL_SURFACE, fill_opacity=0.95, stroke_color=C.TEAL_LIGHT, stroke_width=2.0),
            check_stroke=True,
        )
        ent = RoundedRectangle(corner_radius=0.02, width=1.52, height=0.10, fill_color=teal_c, fill_opacity=0.90, stroke_width=0).shift(UP * 0.18)
        cols = VGroup(*[tag_ui_contrast(RoundedRectangle(corner_radius=0.02, width=0.15, height=0.44, fill_color=C.SURFACE_DEEP, fill_opacity=0.96, stroke_color=C.TEAL_LIGHT, stroke_width=1.6).shift(RIGHT * x + DOWN * 0.09), check_stroke=True) for x in (-0.48, -0.16, 0.16, 0.48)])
        base = RoundedRectangle(corner_radius=0.02, width=1.60, height=0.12, fill_color=C.TEAL_LIGHT, fill_opacity=0.88, stroke_width=0).shift(DOWN * 0.36)
        grp = VGroup(roof, ent, cols, base)
        return grp

    def _usd_ingot():
        outer = RoundedRectangle(corner_radius=0.12, width=1.48, height=0.84, fill_color=C.AMBER_SURFACE, fill_opacity=0.96, stroke_color=C.GOLD_LIGHT, stroke_width=2.4)
        inner = RoundedRectangle(corner_radius=0.08, width=1.26, height=0.64, fill_color=C.AMBER_DARK, fill_opacity=0.90, stroke_color=gold_c, stroke_width=1.5)
        grp = VGroup(outer, inner, shot_bignum("$", size=42, color=C.GOLD_LIGHT))
        return grp

    def _col(visual_mob, hero_str: str, unit_str: str, *, accent: str, num_color: str):
        col = ui_color(accent, C.BG)
        ico = visual_mob.scale_to_fit_height(icon_height)
        hero = shot_bignum(hero_str, size=66, color=num_color)
        unit = ar_body_line(unit_str, size=26, color=text_color(C.TEXT_SOFT, C.BG), max_width=3.30, alignment="CENTER", max_lines=1, strict_single_line=True, weight="NORMAL")
        plinth_w = max(2.45, min(3.15, max(float(hero.width), float(unit.width)) * 0.96))
        plinth = plinth_3d(width=plinth_w, color=col, height=0.08, depth=0.14, fill_opacity=0.88, tilt_deg=None)
        grp = VGroup(ico, hero, unit, plinth).arrange(DOWN, buff=0.22)
        grp.ico, grp.hero, grp.unit, grp.plinth = ico, hero, unit, plinth
        return grp

    c_iqd = _col(_iqd_stack(), f"{ecommerce_sales_billions:.1f}", "مليار دينار", accent=CORAL, num_color=C.CORAL_TINT)
    op_div = shot_bignum("÷", size=52, color=C.CREAM)
    c_rate = _col(_cbi_facade(), cbi_rate_ar, "سعر المركزي 2026", accent=TEAL, num_color=C.TEAL_LIGHT)
    op_eq = shot_bignum("=", size=52, color=C.CREAM)
    c_usd = _col(_usd_ingot(), dinar_conv_usd_ar, "مليون دولار", accent=GOLD, num_color=C.GOLD_LIGHT)

    pipe = VGroup(c_iqd, op_div, c_rate, op_eq, c_usd).arrange(RIGHT, buff=0.52)
    ico_y, hero_y, unit_top_y = float(c_rate.ico.get_center()[1]), float(c_rate.hero.get_center()[1]), float(c_rate.unit.get_top()[1])
    plinth_y = min(float(c.plinth.get_center()[1]) for c in (c_iqd, c_rate, c_usd))
    for c in (c_iqd, c_rate, c_usd):
        c.ico.shift(UP * (ico_y - float(c.ico.get_center()[1])))
        c.hero.shift(UP * (hero_y - float(c.hero.get_center()[1])))
        c.unit.shift(UP * (unit_top_y - float(c.unit.get_top()[1])))
        c.plinth.shift(UP * (plinth_y - float(c.plinth.get_center()[1])))
    op_div.shift(UP * (hero_y - float(op_div.get_center()[1])))
    op_eq.shift(UP * (hero_y - float(op_eq.get_center()[1])))

    flow_rail = Arrow(
        [float(c_iqd.get_left()[0]), 0.0, 0.0],
        [float(c_usd.get_right()[0]), 0.0, 0.0],
        buff=0.0, color=gold_c, stroke_width=2.0, stroke_opacity=0.68, max_tip_length_to_length_ratio=0.032,
    ).next_to(pipe, DOWN, buff=0.30)

    verdict = boxless_callout(
        "ثبّتوا العملة قبل حساب الإيرادات", GOLD,
        icon_name="exclamation-triangle-fill", max_width=10.4, size=26,
        text_col=C.CREAM, underline=False, secondary=True,
    )
    return pipe, flow_rail, verdict, c_iqd, op_div, c_rate, op_eq, c_usd


def ch04_build_s25_settlement_chain():
    """3-stage financial settlement chain for S25WhoPays (uses `bank_card_3d` + `plinth_3d`, zero raw Prism)."""
    from manim import DOWN, LEFT, ORIGIN, RIGHT, UP, Arrow, VGroup
    from components.cards import boxless_callout
    from components.layout import divider
    from components.three_d import bank_card_3d, plinth_3d
    from components.tokens import text_color, ui_color
    from components.badges import CORAL

    gold_c, coral_c, teal_c = ui_color(GOLD, C.BG), ui_color(CORAL, C.BG), ui_color(TEAL, C.BG)

    card_3d = bank_card_3d(width=2.16, card_color=C.SURFACE, accent=GOLD, chip_color=C.GOLD_LIGHT, stripe_color=CORAL, tilt_deg=(14, -18))
    s1_num = shot_bignum("1", size=54, color=C.GOLD_LIGHT)
    s1_lbl = ar_body_line("رسم على الطلب", size=26, color=text_color(C.TEXT_SOFT, C.BG), max_width=2.95, alignment="CENTER", max_lines=1, strict_single_line=True, weight="NORMAL")
    s1_plinth = plinth_3d(width=2.45, color=gold_c, height=0.08, depth=0.14, fill_opacity=0.88, tilt_deg=None)
    s1 = VGroup(card_3d, s1_num, s1_lbl, s1_plinth).arrange(DOWN, buff=0.18)

    arr1 = Arrow(ORIGIN, LEFT * 0.96, buff=0.04, color=gold_c, stroke_width=2.6, max_tip_length_to_length_ratio=0.30)

    s2_ico = _geo_truck(coral_c, height=0.78)
    s2_num = shot_bignum("2", size=54, color=C.CORAL_TINT)
    s2_lbl = ar_body_line("شحن وتوصيل أغلى", size=26, color=text_color(C.TEXT_SOFT, C.BG), max_width=2.95, alignment="CENTER", max_lines=1, strict_single_line=True, weight="NORMAL")
    s2_plinth = plinth_3d(width=2.45, color=coral_c, height=0.08, depth=0.14, fill_opacity=0.88, tilt_deg=None)
    s2 = VGroup(s2_ico, s2_num, s2_lbl, s2_plinth).arrange(DOWN, buff=0.22)

    arr2 = Arrow(ORIGIN, LEFT * 0.96, buff=0.04, color=gold_c, stroke_width=2.6, max_tip_length_to_length_ratio=0.30)

    s3_ico = _geo_wallet(teal_c, height=0.78)
    s3_num = shot_bignum("3", size=54, color=C.TEAL_LIGHT)
    s3_lbl = ar_body_line("جيب المواطن", size=26, color=text_color(C.TEXT_SOFT, C.BG), max_width=2.95, alignment="CENTER", max_lines=1, strict_single_line=True, weight="NORMAL")
    s3_plinth = plinth_3d(width=2.45, color=teal_c, height=0.08, depth=0.14, fill_opacity=0.88, tilt_deg=None)
    s3 = VGroup(s3_ico, s3_num, s3_lbl, s3_plinth).arrange(DOWN, buff=0.22)

    chain = rtl_row(s1, arr1, s2, arr2, s3, buff=0.32)
    vis_y, num_y, lbl_top_y = float(card_3d.get_center()[1]), float(s1_num.get_center()[1]), float(s1_lbl.get_top()[1])
    plinth_y = min(float(s1_plinth.get_center()[1]), float(s2_plinth.get_center()[1]), float(s3_plinth.get_center()[1]))
    for vis_m, num_m, lbl_m, pl_m in ((card_3d, s1_num, s1_lbl, s1_plinth), (s2_ico, s2_num, s2_lbl, s2_plinth), (s3_ico, s3_num, s3_lbl, s3_plinth)):
        vis_m.shift(UP * (vis_y - float(vis_m.get_center()[1])))
        num_m.shift(UP * (num_y - float(num_m.get_center()[1])))
        lbl_m.shift(UP * (lbl_top_y - float(lbl_m.get_top()[1])))
        pl_m.shift(UP * (plinth_y - float(pl_m.get_center()[1])))
    arr1.shift(UP * (num_y - float(arr1.get_center()[1])))
    arr2.shift(UP * (num_y - float(arr2.get_center()[1])))

    rule = divider(color=coral_c, width=11.00, stroke_width=1.6, opacity=0.45)
    callout = boxless_callout(
        "بلا ضمان يمنع انتقال الكلفة للمواطن", CORAL,
        icon_name="exclamation-triangle-fill", max_width=10.4, size=26,
        text_col=C.CREAM, underline=False, secondary=True,
    )
    note_strip = rtl_stack(rule, callout, buff=0.22, aligned_edge=RIGHT)
    return chain, note_strip, card_3d, s1, arr1, s2, arr2, s3, s1_plinth, s2_plinth, s3_plinth, s3_ico


def ch04_build_s28_sales_vs_profit_visual(ecommerce_sales_ar: str, corp_tax_rate_pct: int):
    """Concrete 3D Gross-Sales Tower (100%) vs Net-Profit Slice Pedestal (10%-20%) for S28SalesNotProfit."""
    from manim import BOLD, DOWN, LEFT, NORMAL, ORIGIN, RIGHT, UP, Arrow, RoundedRectangle, VGroup
    from components.arabic import ar_numeric_expr
    from components.badges import pct_num
    from components.layout import ar_single_label, divider, scaled_ar_label
    from components.three_d import block_3d, plinth_3d, tower_3d
    from components.tokens import ui_color

    gold_c, teal_c = ui_color(GOLD, C.BG), ui_color(TEAL, C.BG)
    col_w = 4.65

    # Concrete 3D visual: 100% Gross Sales block tower vs 20% Net Profit slice on matching plinths
    sales_tower = tower_3d(height=1.78, width=1.45, depth=0.42, color=gold_c, fill_opacity=0.92)
    sales_plinth = plinth_3d(width=1.95, color=gold_c, height=0.10, depth=0.46, fill_opacity=0.80, tilt_deg=None).next_to(sales_tower, DOWN, buff=0.04)
    sales_3d = VGroup(sales_plinth, sales_tower)

    sales_hero = ar_single_label(f"{ecommerce_sales_ar} دولار", max_width=col_w, color=C.GOLD_LIGHT, size=46, alignment="RIGHT", weight=BOLD)
    r_head = scaled_ar_label("حجم المبيعات 100%", max_width=col_w, color=C.CREAM, size=30, alignment="RIGHT", weight=BOLD)
    r_b1 = scaled_ar_label("تداول لا يساوي ربحاً", max_width=col_w, color=C.GOLD_LIGHT, size=26, alignment="RIGHT", weight=NORMAL)
    r_stack = rtl_stack(sales_3d, sales_hero, r_head, r_b1, buff=0.22, aligned_edge=RIGHT)
    r_col = rtl_row(divider(color=gold_c, width=0.055, height=float(r_stack.height), orientation="v", style="bar"), r_stack, buff=0.22, aligned_edge=UP)

    funnel_arr = Arrow(ORIGIN, LEFT * 0.92, buff=0.04, color=teal_c, stroke_width=2.8, max_tip_length_to_length_ratio=0.24)

    profit_ghost = RoundedRectangle(corner_radius=0.06, width=1.45, height=1.78, fill_color=C.TEAL_SURFACE, fill_opacity=0.45, stroke_color=teal_c, stroke_width=1.4, stroke_opacity=0.55)
    profit_slice = block_3d(width=1.45, height=0.38, depth=0.42, color=teal_c, fill_opacity=0.96).align_to(profit_ghost, DOWN).match_x(profit_ghost)
    profit_plinth = plinth_3d(width=1.95, color=teal_c, height=0.10, depth=0.46, fill_opacity=0.80, tilt_deg=None).next_to(profit_ghost, DOWN, buff=0.04)
    profit_3d = VGroup(profit_plinth, profit_ghost, profit_slice)

    tax_hero = rtl_row(
        pct_num(str(corp_tax_rate_pct), size=46, color=C.TEAL_LIGHT, weight=BOLD),
        scaled_ar_label("ضريبة أرباح", max_width=2.85, color=C.CREAM, size=30, alignment="RIGHT", weight=BOLD),
        buff=0.20,
    )
    l_head = scaled_ar_label("الربح الصافي", max_width=col_w, color=C.CREAM, size=30, alignment="RIGHT", weight=BOLD)
    l_b1 = scaled_ar_label(f"هامش من {ar_numeric_expr('10%')} إلى {ar_numeric_expr('20%')}", max_width=col_w, color=C.TEAL_LIGHT, size=26, alignment="RIGHT", weight=NORMAL)
    l_stack = rtl_stack(profit_3d, tax_hero, l_head, l_b1, buff=0.22, aligned_edge=RIGHT)
    l_col = rtl_row(divider(color=teal_c, width=0.055, height=float(l_stack.height), orientation="v", style="bar"), l_stack, buff=0.22, aligned_edge=UP)

    row = rtl_row(r_col, funnel_arr, l_col, buff=0.34, aligned_edge=UP)
    funnel_arr.shift(UP * (float(sales_3d.get_center()[1]) - float(funnel_arr.get_center()[1])))
    return row, r_col, funnel_arr, l_col, sales_3d, profit_slice, profit_3d


def ch04_build_s29_tax_math_visual(corp_tax_rate_pct: int, low_m: int, high_m: int, ceiling_m: int):
    """Concrete 3D Tax Ledger Towers (84M / 168M / 840M) on RIGHT + proportional RTL bars on LEFT
    + boxless formula takeaway strip (zero pill box) for S29TheMath."""
    from manim import DOWN, RIGHT, UP, VGroup
    from components.arabic import ar_numeric_expr
    from components.cards import boxless_callout
    from components.three_d import plinth_3d, tower_3d
    from components.tokens import ui_color
    from components.badges import CORAL

    teal_c, gold_c, coral_c = ui_color(TEAL, C.BG), ui_color(GOLD, C.BG), ui_color(CORAL, C.BG)
    tax_pct = ar_numeric_expr(f"{corp_tax_rate_pct}%")

    # Concrete 3D proportional tax blocks: 84M (0.34u), 168M (0.68u), 840M (2.48u)
    t_low = tower_3d(height=0.40, width=0.68, depth=0.38, color=teal_c, fill_opacity=0.95)
    t_high = tower_3d(height=0.76, width=0.68, depth=0.38, color=gold_c, fill_opacity=0.95)
    t_ceil = tower_3d(height=2.48, width=0.68, depth=0.38, color=coral_c, fill_opacity=0.96)
    towers = VGroup(t_low, t_high, t_ceil).arrange(RIGHT, buff=0.34, aligned_edge=DOWN)
    plinth = plinth_3d(width=3.20, color=gold_c, height=0.14, depth=0.44, fill_opacity=0.82, tilt_deg=None).next_to(towers, DOWN, buff=0.04)
    l1 = shot_bignum(str(low_m), size=38, color=C.TEAL_LIGHT).scale(0.76).next_to(t_low, UP, buff=0.10)
    l2 = shot_bignum(str(high_m), size=38, color=C.GOLD_LIGHT).scale(0.76).next_to(t_high, UP, buff=0.10)
    l3 = shot_bignum(str(ceiling_m), size=38, color=C.CORAL_TINT).scale(0.82).next_to(t_ceil, UP, buff=0.10)
    ledger_3d = VGroup(plinth, towers, l1, l2, l3)
    ledger_3d.towers = towers
    ledger_3d.plinth = plinth

    bars = bar_chart_rtl(
        [
            (f"هامش {ar_numeric_expr('10%')} (ضريبة {tax_pct})", low_m, f"{low_m} مليون دولار", TEAL),
            (f"هامش {ar_numeric_expr('20%')} (ضريبة {tax_pct})", high_m, f"{high_m} مليون دولار", GOLD),
            (f"فرض المستحيل ({ar_numeric_expr('100%')} ربح)", ceiling_m, f"{ceiling_m} مليون دولار", CORAL),
        ],
        max_value=float(ceiling_m),
        width=7.10,
        bar_height=0.12,
        depth=0.08,
        row_buff=0.32,
        label_size=26,
        value_size=38,
        value_weight="BOLD",
    )
    for _row in bars.rows:
        if getattr(_row, "value_mob", None) is not None:
            _row.value_mob.set_color(C.CREAM)

    formula_strip = boxless_callout(
        f"ضريبة الأرباح الواقعية: {low_m} إلى {high_m} مليون دولار",
        TEAL,
        icon_name="graph-up-arrow",
        max_width=10.4,
        size=26,
        text_col=C.CREAM,
        underline=False,
        secondary=True,
    )
    return ledger_3d, bars, formula_strip


class S21TradeJump(ShotScene):
    """Concrete 3D e-commerce growth towers ($4.0B -> $5.5B -> $5.6B) + proportional RTL bars
    + boxless methodology warning strip with >= 3 continuous motion layers."""

    def construct(self):
        plate_mob = _ch04_plate(
            "ch05_07/terminal_cranes.jpg",
            darken=0.36,
            tint=0.40,
            focus=(0.5, 0.42),
            blur=4,
        )
        grid = rtl_grid()
        hdr = grid.header_zone("تقديرات التجارة (مليار دولار)", accent=GOLD, title_size=SIZE.main_title)
        sky_c, teal_c, gold_c = ui_color(SKY, C.BG), ui_color(TEAL, C.BG), ui_color(GOLD, C.BG)

        t1 = tower_3d(height=1.72, width=0.68, depth=0.38, color=sky_c, fill_opacity=0.92, tilt_deg=(16, -20))
        t2 = tower_3d(height=2.36, width=0.68, depth=0.38, color=teal_c, fill_opacity=0.94, tilt_deg=(16, -20))
        t3 = tower_3d(height=2.48, width=0.68, depth=0.38, color=gold_c, fill_opacity=0.96, tilt_deg=(16, -20))
        towers = VGroup(t1, t2, t3).arrange(RIGHT, buff=0.34, aligned_edge=DOWN)
        base_plinth = plinth_3d(width=3.20, color=gold_c, height=0.14, depth=0.44, fill_opacity=0.82, tilt_deg=(16, -20))
        base_plinth.next_to(towers, DOWN, buff=0.04)

        n1 = shot_bignum("4.0", size=38, color=C.SKY_LIGHT).scale(0.80).next_to(t1, UP, buff=0.10)
        n2 = shot_bignum("5.5", size=38, color=C.TEAL_LIGHT).scale(0.80).next_to(t2, UP, buff=0.10)
        n3 = shot_bignum(f"{ECOMMERCE_SALES_BILLIONS:.1f}", size=38, color=C.GOLD_LIGHT).scale(0.85).next_to(t3, UP, buff=0.10)
        trend = Arrow(
            n1.get_top() + UP * 0.36, n3.get_top() + UP * 0.40,
            color=gold_c, buff=0.04, stroke_width=2.8, max_tip_length_to_length_ratio=0.14,
        )
        tower_stage = VGroup(base_plinth, towers, n1, n2, n3, trend)
        tower_stage.towers = towers
        tower_stage.trend = trend
        tower_stage.base_plinth = base_plinth

        _flat_stage, chart, warn_strip = ch04_build_s21_commerce_visual(ECOMMERCE_SALES_BILLIONS)
        v_div = divider(color=gold_c, height=3.10, orientation="v", stroke_width=2.0, opacity=0.45)
        top_split = rtl_row(tower_stage, v_div, chart, buff=0.34, aligned_edge=ORIGIN)
        body = rtl_stack(top_split, warn_strip, buff=0.28, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.20)

        def _s21_motion(scene):
            attach_fg_float(scene, tower_stage.towers, amp=0.03, freq=1.5)
            attach_fg_pulse(scene, tower_stage.base_plinth, base_opacity=0.80, amp=0.14, freq=2.0)
            attach_fg_pulse(scene, warn_strip, base_opacity=0.90, amp=0.08, freq=1.8)
            pkts = attach_fg_flow_packets(scene, tower_stage.trend, color=GOLD, count=2, radius=0.055, speed=0.58)
            scene.add(pkts)
            scene.play(
                ShowPassingFlash(tower_stage.trend.copy().set_color(C.CREAM), time_width=0.55),
                Indicate(tower_stage.towers[2], scale_factor=1.08, color=gold_c),
                Indicate(chart.rows[2], scale_factor=1.04, color=gold_c),
                run_time=1.05,
                rate_func=EASE.expressive,
            )
            return pkts

        show(
            self,
            "S21",
            plate_mob,
            hdr,
            [
                ("أربعة", Group(tower_stage.base_plinth, tower_stage.towers[0], tower_stage[2], v_div, chart.rows[0]), "rise"),
                ("خمسة", Group(tower_stage.towers[1], tower_stage[3], chart.rows[1]), "rise"),
                ("وستمية", Group(tower_stage.towers[2], tower_stage[4], tower_stage.trend, chart.rows[2], warn_strip), "pop"),
            ],
            place_head=False,
            head_cue="أربعة",
            fg_motion=_s21_motion,
        )


# ------------------------------------------------------------------ S21b


class S21bDinarConversion(ShotScene):
    """Concrete FX settlement instrument & valid LTR math equation: 5.6B IQD ÷ 1,510 (2026 CBI) = $3.7M USD."""

    def construct(self):
        plate_mob = _ch04_plate(
            "s21b_dinar_exchange_rate.jpg",
            darken=0.46,
            tint=0.34,
            focus=(0.45, 0.45),
            blur=3,
            scrims=(("top", 0.90, 0.46), ("bottom", 0.92, 0.54)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone("الدينار خطأ وحدة بالنقل", accent=CORAL, title_size=SIZE.main_title)
        coral_c, teal_c, gold_c = ui_color(CORAL, C.BG), ui_color(TEAL, C.BG), ui_color(GOLD, C.BG)

        pipe, flow_rail, verdict, c_iqd, op_div, c_rate, op_eq, c_usd = ch04_build_s21b_currency_pipeline(
            ECOMMERCE_SALES_BILLIONS, CBI_OFFICIAL_RATE_AR, DINAR_CONVERSION_USD_AR, icon_height=0.92
        )
        content_w = float(pipe.width)
        assert content_w > 0
        body = rtl_stack(VGroup(pipe, flow_rail), verdict, buff=0.36, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.30)

        def _s21b_motion(scene):
            attach_fg_float(scene, c_iqd.plinth, amp=0.02, freq=1.6, phase=0.0)
            attach_fg_float(scene, c_rate.plinth, amp=0.02, freq=1.6, phase=1.0)
            attach_fg_float(scene, c_usd.plinth, amp=0.02, freq=1.6, phase=2.0)
            attach_fg_pulse(scene, c_usd.ico, base_opacity=0.88, amp=0.12, freq=2.0, scale_amp=0.04)
            pkts = attach_fg_flow_packets(scene, flow_rail, color=GOLD, count=3, radius=0.055, speed=0.55)
            scene.add(pkts)
            scene.play(
                ShowPassingFlash(flow_rail.copy().set_color(coral_c), time_width=0.5),
                Indicate(op_div, scale_factor=1.22, color=teal_c),
                Indicate(op_eq, scale_factor=1.22, color=gold_c),
                Circumscribe(c_usd.hero, color=gold_c, fade_out=False),
                run_time=1.15,
                rate_func=EASE.expressive,
            )
            return pkts

        show(
            self,
            "S21b",
            plate_mob,
            hdr,
            [
                ("بالدينار", c_iqd, "pop"),
                ("ألف", Group(op_div, c_rate), "rise"),
                ("يساوي", Group(op_eq, c_usd, flow_rail), "pop"),
                ("ثلاثة", verdict, "rise"),
            ],
            place_head=False,
            head_cue="الأرجح",
            fg_motion=_s21b_motion,
        )


# ------------------------------------------------------------------ S22


class S22OutsideTax(ShotScene):
    """Concrete 3D cross-border offshore topology: 3D offshore server racks on RIGHT
    sending live data packets past a bypassed tax gate toward an empty 3D tax meter on LEFT."""

    def construct(self):
        plate_mob = CH02_PLATES.plate(
            "earth_night.jpg",
            darken=0.42,
            tint=0.24,
            focus=(0.52, 0.42),
            sat=1.14,
            scrims=(("bottom", 0.90, 0.52), ("top", 0.88, 0.44)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone("تشتغل من خارج البلاد", accent=CORAL, title_size=SIZE.main_title)
        sky_c, coral_c, gold_c = ui_color(SKY, C.BG), ui_color(CORAL, C.BG), ui_color(GOLD, C.BG)

        _rack3d = server_rack(width=3.85, accent=sky_c, mode="3d", fill_color=C.NAVY_SURFACE, gold_accent=gold_c)
        blades, rack_plinth = _rack3d.blades, _rack3d.plinth
        rack_unit = VGroup(blades, rack_plinth).arrange(DOWN, buff=0.14)
        r_title = _ch04_lbl("تشغيل خارجي", max_width=4.20, color=C.CREAM, size=SIZE.subhead, alignment="CENTER", weight=BOLD)
        r_sub = _ch04_scaled_lbl("بلا تمثيل محلي", max_width=4.20, color=C.CREAM, size=SIZE.body, alignment="CENTER", weight=NORMAL)
        r_unit = VGroup(r_title, rack_unit, r_sub).arrange(DOWN, buff=0.22)

        bypass_node = _geo_shield(coral_c, alert=True, height=0.76)
        a_top = Arrow(ORIGIN, LEFT * 1.95, buff=0.04, color=sky_c, stroke_width=2.4, max_tip_length_to_length_ratio=0.20)
        a_bot = DashedLine(ORIGIN, LEFT * 1.95, color=coral_c, stroke_width=2.0, dash_length=0.12)
        center_bridge = VGroup(a_top, bypass_node, a_bot).arrange(DOWN, buff=0.26)

        tax_gauge = radial_gauge_3d(
            0.0,
            outer_radius=1.28,
            inner_radius=1.14,
            depth=0.14,
            center_label="0%",
            subtitle="خارج التحصيل",
            color=CORAL,
            value_weight="BOLD",
            subtitle_size=26,
            tilt_deg=(16, 0),
        )
        for _m in tax_gauge.get_family():
            if hasattr(_m, "text"):
                _m.set_color(C.CREAM)
        l_sub = _ch04_scaled_lbl("مو معفية قانوناً", max_width=4.20, color=C.CREAM, size=26, alignment="CENTER", weight=NORMAL)
        l_unit = VGroup(tax_gauge, l_sub).arrange(DOWN, buff=0.22)

        row = rtl_row(r_unit, center_bridge, l_unit, buff=0.50)
        grid.place_in_body(row, header_mob=hdr, gap=0.18)

        def _s22_motion(scene):
            attach_fg_float(scene, rack_unit, amp=0.025, freq=1.5)
            attach_fg_pulse(scene, bypass_node, base_opacity=0.85, amp=0.15, freq=2.2, scale_amp=0.06)
            pkts = attach_fg_flow_packets(scene, a_top, color=GOLD, count=3, radius=0.06, speed=0.70)
            scene.add(pkts)
            scene.play(
                ShowPassingFlash(a_top.copy().set_color(gold_c), time_width=0.6),
                Indicate(bypass_node, scale_factor=1.18, color=coral_c),
                run_time=1.1,
                rate_func=EASE.expressive,
            )
            return pkts

        show(
            self,
            "S22",
            plate_mob,
            hdr,
            [
                ("مراكز", r_unit, "rise"),
                ("خارج", center_bridge, "pop"),
                ("البلاد", l_unit, "pop"),
                ("التحصيل", None, "none"),
            ],
            place_head=False,
            head_cue="عملياتها",
            fg_motion=_s22_motion,
        )


# ------------------------------------------------------------------ S23


class S23AppTaxLaw(ShotScene):
    """Commanding ~9:19.5 Smartphone App-Tax Mockup (RIGHT) with crisp uncircled Arabic ؟ emblem
    confronting Constitutional Law (LEFT) with BOLD section headings and 26pt NORMAL bullets."""

    def construct(self):
        plate_mob = _ch04_plate(
            "ch08_10/phone_blank.jpg",
            darken=0.46,
            tint=0.32,
            crop=(0.02, 0.16, 0.894, 0.814),
        )
        grid = rtl_grid()
        hdr = grid.header_zone("لا ضريبة ولا رسم إلا بقانون", accent=CORAL, title_size=SIZE.main_title)
        gold_c, coral_c = ui_color(GOLD, C.BG), ui_color(CORAL, C.BG)

        r_phone = smartphone_mockup(
            width=2.24,
            height=4.84,
            accent=GOLD,
            status_color=GOLD,
            title_text=None,
            sub_text=None,
            emblem_text="؟",
            show_scan_arc=False,
            show_qr=False,
            show_chip=False,
            show_bars=False,
            show_app_grid=True,
            app_icons=(
                ("cart-fill", GOLD),
                ("credit-card-2-front-fill", TEAL),
                ("receipt-cutoff", CORAL),
                ("bank2", C.SKY_LIGHT),
                ("wallet2", GOLD),
                ("megaphone-fill", CORAL),
            ),
            show_dock=True,
            show_status_chrome=True,
        )
        r_icon = _geo_building(gold_c, height=0.44)
        r_head = _ch04_lbl("توجّه الوزارة", max_width=2.95, color=C.GOLD_LIGHT, size=42, alignment="RIGHT", weight=BOLD)
        r_hdr_row = rtl_row(r_icon, r_head, buff=0.16)
        r_bar = divider(color=gold_c, width=3.10, stroke_width=2.0, opacity=0.85)
        r_b1 = _ch04_scaled_bullet("ضرائب تطبيقات", GOLD, 3.20, size=26, weight=NORMAL)
        r_b2 = _ch04_scaled_bullet("رسوم عالمية", GOLD, 3.20, size=26, weight=NORMAL)
        r_text = rtl_stack(r_hdr_row, r_bar, r_b1, r_b2, buff=0.30, aligned_edge=RIGHT)
        right_group = rtl_row(r_phone, r_text, buff=0.30, aligned_edge=ORIGIN)

        div_top = divider(color=CORAL, height=1.74, orientation="v", stroke_width=1.5, opacity=0.48)
        stop_badge = _geo_shield(coral_c, alert=False, height=0.62)
        div_bot = divider(color=CORAL, height=1.74, orientation="v", stroke_width=1.5, opacity=0.48)
        center_div = Group(div_top, stop_badge, div_bot).arrange(DOWN, buff=0.28)

        l_icon = _geo_statute_book(coral_c, height=0.42)
        l_head = _ch04_lbl("نص الدستور", max_width=2.95, color=C.CORAL_TINT, size=42, alignment="RIGHT", weight=BOLD)
        l_hdr_row = rtl_row(l_icon, l_head, buff=0.16)
        l_bar = divider(color=coral_c, width=3.10, stroke_width=2.0, opacity=0.85)
        l_b1 = _ch04_scaled_bullet("بقانون فقط", CORAL, 3.20, size=26, weight=NORMAL)
        l_b2 = _ch04_scaled_bullet("بلا قيمة مضافة", CORAL, 3.20, size=26, weight=NORMAL)
        l_folio = rtl_stack(l_hdr_row, l_bar, l_b1, l_b2, buff=0.30, aligned_edge=RIGHT)

        row = rtl_row(right_group, center_div, l_folio, buff=0.34, aligned_edge=ORIGIN)
        grid.place_in_body(row, header_mob=hdr, gap=0.24)

        def _s23_motion(scene):
            attach_fg_float(scene, r_phone, amp=0.03, freq=1.6)
            attach_fg_pulse(scene, r_phone.bio_ring, base_opacity=0.90, amp=0.10, freq=2.0, scale_amp=0.05)
            attach_fg_pulse(scene, stop_badge, base_opacity=0.88, amp=0.12, freq=2.2, scale_amp=0.05)
            scene.play(
                Indicate(r_phone.bio_ring, scale_factor=1.14, color=gold_c),
                Indicate(stop_badge, scale_factor=1.22, color=coral_c),
                Circumscribe(l_folio, color=coral_c, fade_out=False),
                run_time=1.1,
                rate_func=EASE.expressive,
            )

        show(
            self,
            "S23",
            plate_mob,
            hdr,
            [
                ("ضرائب", right_group, "rise"),
                ("رسوم", center_div, "pop"),
                ("بقانون", l_folio, "pop"),
            ],
            place_head=False,
            head_cue="فرض",
            fg_motion=_s23_motion,
        )


# ------------------------------------------------------------------ S24


class S24SocialAds(ShotScene):
    """Boxless social-media ad outflow pipeline + commanding MP Youssef Al-Kilabi 2:3 portrait + Ch04 re-hook."""

    def construct(self):
        plate_mob = _ch04_plate(
            "s24_social_ads_skyline_dusk.jpg",
            darken=0.22,
            tint=0.32,
            focus=(0.50, 0.45),
        )
        grid = rtl_grid()
        coral_c, gold_c = ui_color(CORAL, C.BG), ui_color(GOLD, C.BG)

        portrait = framed_portrait_clean(
            "يوسف الكلابي",
            width=3.45,
            height=5.18,
            border=GOLD,
            border_width=12,
            focus=(0.50, 0.20),
        )

        info_w = 6.75
        full_hdr_w = grid.safe_x - grid.LOGO_CLEAR_LEFT_X
        title_mob = _ch04_scaled_lbl("إعلانات السوشال بلا مكاتب", max_width=full_hdr_w, color=C.TEXT, size=SIZE.main_title, alignment="RIGHT", weight=BOLD)

        speaker_name = _ch04_scaled_lbl("يوسف الكلابي", max_width=info_w, color=C.CREAM, size=30, alignment="RIGHT", weight=BOLD)
        speaker_sub = _ch04_scaled_lbl("عضو مجلس النواب — تصريح 7 كانون الأول", max_width=info_w, color=C.GOLD_LIGHT, size=SIZE.body, alignment="RIGHT", weight=NORMAL)
        speaker_block = rtl_stack(speaker_name, speaker_sub, buff=0.10, aligned_edge=RIGHT)

        # Boxless 2-node ad-outflow diagram (zero card rectangles, clean divider accent rules)
        brand_logos = VGroup(
            load_brand_icon("facebook-f", C.BRAND_META, height=0.40, bg=C.BG),
            load_brand_icon("instagram", C.BRAND_IG, height=0.40, bg=C.BG),
            load_brand_icon("tiktok", C.BRAND_TIKTOK, height=0.40, bg=C.BG),
        ).arrange(LEFT, buff=0.36)
        src_rule = divider(color=gold_c, width=2.85, stroke_width=2.4, opacity=0.90)
        src_t1 = _ch04_scaled_lbl("إعلانات المنصات", max_width=2.85, color=C.GOLD_LIGHT, size=28, alignment="CENTER", weight=BOLD)
        src_t2 = _ch04_scaled_lbl("تمويل داخل العراق", max_width=2.85, color=C.CREAM, size=SIZE.body, alignment="CENTER", weight=NORMAL)
        src_node = VGroup(brand_logos, src_rule, src_t1, src_t2).arrange(DOWN, buff=0.12)

        out_arr = Arrow(ORIGIN, LEFT * 0.86, buff=0.04, color=coral_c, stroke_width=2.8, max_tip_length_to_length_ratio=0.28)

        offshore_ic = _geo_globe(coral_c, height=0.42)
        offshore_rule = divider(color=coral_c, width=2.85, stroke_width=2.4, opacity=0.90)
        offshore_t1 = _ch04_scaled_lbl("خارج العراق", max_width=2.85, color=C.CREAM, size=28, alignment="CENTER", weight=BOLD)
        offshore_t2 = _ch04_scaled_lbl("بلا مكاتب محلية", max_width=2.85, color=C.CREAM, size=SIZE.body, alignment="CENTER", weight=NORMAL)
        offshore = VGroup(offshore_ic, offshore_rule, offshore_t1, offshore_t2).arrange(DOWN, buff=0.12)

        ad_strip = rtl_row(src_node, out_arr, offshore, buff=0.18)
        offshore_ic.align_to(brand_logos, UP)
        offshore_rule.match_y(src_rule)
        offshore_t1.align_to(src_t1, DOWN)
        offshore_t2.align_to(src_t2, DOWN)

        rule = divider(color=coral_c, width=info_w, stroke_width=1.6, opacity=0.68)
        b1 = _ch04_scaled_bullet("المنصات تعمل بلا مكاتب رسمية محلية", CORAL, info_w, size=SIZE.body, weight=NORMAL)
        b2 = _ch04_scaled_bullet("أموال الإعلانات تخرج بلا ضرائب محلية", CORAL, info_w, size=SIZE.body, weight=NORMAL)
        bullets_block = rtl_stack(b1, b2, buff=0.16, aligned_edge=RIGHT)

        secondary_block = rtl_stack(speaker_block, ad_strip, rule, bullets_block, buff=0.22, aligned_edge=RIGHT)
        title_block, secondary_block = layout_portrait_shot(
            grid, portrait, title_mob, secondary_block,
            accent=CORAL, portrait_gap=0.45, header_gap=0.22,
        )

        def _s24_motion(scene):
            attach_fg_pulse(scene, src_rule, base_opacity=0.84, amp=0.14, freq=2.0)
            attach_fg_pulse(scene, offshore_rule, base_opacity=0.84, amp=0.14, freq=2.0, phase=1.2)
            pkts = attach_fg_flow_packets(scene, out_arr, color=GOLD, count=2, radius=0.055, speed=0.62)
            scene.add(pkts)
            scene.play(
                LaggedStartMap(Indicate, brand_logos, scale_factor=1.18, color=gold_c, lag_ratio=0.14),
                ShowPassingFlash(out_arr.copy().set_color(gold_c), time_width=0.6),
                Indicate(offshore_ic, scale_factor=1.16, color=coral_c),
                run_time=1.05,
                rate_func=EASE.expressive,
            )
            return pkts

        show(
            self,
            "S24",
            plate_mob,
            title_block,
            [
                ("ميديا", Group(speaker_block, ad_strip), "rise"),
                ("بلا", portrait, "pop"),
                ("مكاتب", Group(rule, b1), "rise"),
                ("لبرّا", b2, "pop"),
            ],
            place_head=False,
            head_cue="إعلانات",
            fg_motion=_s24_motion,
        )
        _play_rehook_beat(self, "rehook.ch04_math_twist", "المفاجأة اللي تغيّر الحساب", word_timestamps=None)


# ------------------------------------------------------------------ S25


class S25WhoPays(ShotScene):
    """Concrete 3-stage financial settlement chain: 3D Payment Card Fee -> Delivery Surcharge -> Citizen Wallet."""

    def construct(self):
        plate_mob = _ch04_plate(
            "ch05_07/baghdad_path.jpg",
            darken=0.46,
            tint=0.34,
            focus=(0.55, 0.5),
            blur=3,
            scrims=(("top", 0.88, 0.44), ("bottom", 0.92, 0.54)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone("رسم كل طلب: منو يدفع؟", accent=CORAL, title_size=SIZE.main_title)
        gold_c, coral_c = ui_color(GOLD, C.BG), ui_color(CORAL, C.BG)

        chain, note_strip, card_3d, s1, arr1, s2, arr2, s3, s1_plinth, s2_plinth, s3_plinth, s3_ico = ch04_build_s25_settlement_chain()
        body = rtl_stack(chain, note_strip, buff=0.40, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.24)

        def _s25_motion(scene):
            attach_fg_float(scene, card_3d, amp=0.03, freq=1.5, phase=0.0)
            attach_fg_float(scene, s1_plinth, amp=0.02, freq=1.6, phase=0.0)
            attach_fg_float(scene, s2_plinth, amp=0.02, freq=1.6, phase=1.0)
            attach_fg_float(scene, s3_plinth, amp=0.02, freq=1.6, phase=2.0)
            attach_fg_pulse(scene, s3_ico, base_opacity=0.88, amp=0.12, freq=2.2, scale_amp=0.05)
            p1 = attach_fg_flow_packets(scene, arr1, color=GOLD, count=2, radius=0.055, speed=0.65)
            p2 = attach_fg_flow_packets(scene, arr2, color=GOLD, count=2, radius=0.055, speed=0.65)
            scene.add(p1, p2)
            scene.play(
                ShowPassingFlash(arr1.copy().set_color(gold_c), time_width=0.6),
                ShowPassingFlash(arr2.copy().set_color(gold_c), time_width=0.6),
                Circumscribe(s3, color=coral_c, fade_out=False),
                run_time=1.15,
                rate_func=EASE.expressive,
            )
            return [p1, p2]

        show(
            self,
            "S25",
            plate_mob,
            hdr,
            [
                ("طلب", s1, "pop"),
                ("تنتقل", Group(arr1, s2), "pop"),
                ("المواطن", Group(arr2, s3, note_strip), "pop"),
            ],
            place_head=False,
            head_cue="انفرض",
            fg_motion=_s25_motion,
        )


# ------------------------------------------------------------------ S26


class S26MarketReality(ShotScene):
    """Boxless primary CBI Iraqi Dinar banknote on RIGHT paired with unboxed COD icon flow & bullets on LEFT."""

    def construct(self):
        plate_mob = _ch04_plate(
            "kirkuk_bazaar2.jpg",
            darken=0.26,
            tint=0.42,
            focus=(0.42, 0.6),
            blur=4,
            crop=(0.0, 0.34, 1.0, 1.0),
        )
        grid = rtl_grid()
        hdr = grid.header_zone("بيع السوشال بالكاش", accent=GOLD, title_size=SIZE.main_title)
        gold_c, teal_c, sky_c = ui_color(GOLD, C.BG), ui_color(TEAL, C.BG), ui_color(SKY, C.BG)

        # PRESERVE CBI Iraqi Dinar banknote photo (boxless — no RoundedRectangle frame or pill)
        dinar_path = Path(__file__).resolve().parents[3] / "assets" / "products" / "iraqi_dinar_banknote.jpg"
        dinar_raw = ImageMobject(str(dinar_path)).scale_to_fit_width(5.05)
        dinar_rule = divider(color=gold_c, width=float(dinar_raw.width), stroke_width=3.0, opacity=0.92)
        cash_ic = _geo_banknotes(gold_c, height=0.38)
        cash_txt = _ch04_lbl("الدفع بالكاش", max_width=4.20, color=C.GOLD_LIGHT, size=36, alignment="RIGHT", weight=BOLD)
        dinar_cap = rtl_row(cash_ic, cash_txt, buff=0.18)
        dinar_photo = Group(dinar_raw, dinar_rule, dinar_cap).arrange(DOWN, buff=0.18)

        # Boxless uncircled COD geometric flow (zero rounded-rect chip boxes)
        c_phone = _geo_mini_phone(sky_c, height=0.58)
        a1 = Arrow(ORIGIN, LEFT * 0.72, buff=0.04, color=gold_c, stroke_width=2.6, max_tip_length_to_length_ratio=0.28)
        c_truck = _geo_truck(teal_c, height=0.56)
        a2 = Arrow(ORIGIN, LEFT * 0.72, buff=0.04, color=gold_c, stroke_width=2.6, max_tip_length_to_length_ratio=0.28)
        c_cash = _geo_banknotes(gold_c, height=0.50)
        cod_flow = rtl_row(c_phone, a1, c_truck, a2, c_cash, buff=0.20)

        panel_w = 5.25
        p_head = _ch04_lbl("شلون تنجمع؟", max_width=panel_w, color=C.GOLD_LIGHT, size=44, weight=BOLD)
        p_rule = divider(color=gold_c, width=panel_w, stroke_width=2.0, opacity=0.82)
        b1 = _ch04_scaled_bullet("دفع عند الاستلام", GOLD, panel_w, size=26, weight=NORMAL)
        b2 = _ch04_scaled_bullet("بلا آلية جباية", CORAL, panel_w, size=26, weight=NORMAL)
        b3 = _ch04_scaled_bullet("صفحات غير مسجلة", GOLD, panel_w, size=26, weight=NORMAL)
        supporting_panel = rtl_stack(cod_flow, p_head, p_rule, b1, b2, b3, buff=0.22, aligned_edge=RIGHT)

        grid.split(
            dinar_photo,
            supporting_panel,
            buff=0.40,
            header_mob=hdr,
            gap=0.22,
            equalize_heights=False,
            primary_ratio=0.52,
            align_y_target=dinar_photo,
        )

        def _s26_motion(scene):
            attach_fg_float(scene, dinar_photo, amp=0.03, freq=1.4)
            attach_fg_pulse(scene, c_cash, base_opacity=0.88, amp=0.12, freq=2.2, scale_amp=0.06)
            p1 = attach_fg_flow_packets(scene, a1, color=TEAL, count=2, radius=0.05, speed=0.60)
            p2 = attach_fg_flow_packets(scene, a2, color=GOLD, count=2, radius=0.05, speed=0.60)
            scene.add(p1, p2)
            scene.play(
                ShowPassingFlash(a1.copy().set_color(teal_c), time_width=0.6),
                ShowPassingFlash(a2.copy().set_color(gold_c), time_width=0.6),
                Indicate(c_cash, scale_factor=1.18, color=gold_c),
                run_time=1.05,
                rate_func=EASE.expressive,
            )
            return [p1, p2]

        show(
            self,
            "S26",
            plate_mob,
            hdr,
            [
                ("ياخذ", dinar_photo, "pop"),
                ("دفع", supporting_panel, "rise"),
                ("الاستلام", None, "none"),
            ],
            place_head=False,
            head_cue="بائع",
            fg_motion=_s26_motion,
        )


# ------------------------------------------------------------------ S27


class S27SavingClaim(ShotScene):
    """Boxless $150M efficiency-saving claim with preserved formal Mustafa Al-Mousawi 2:3 headshot
    + open Saving != New Revenue architectural comparison."""

    def construct(self):
        plate_mob = _ch04_plate(
            "extra-sources/s27-vault-door-commons-joe-mabel.jpg",
            darken=0.26,
            tint=0.30,
            focus=(0.50, 0.48),
        )
        grid = rtl_grid()
        gold_c, coral_c = ui_color(GOLD, C.BG), ui_color(CORAL, C.BG)

        # PRESERVE formal Mustafa Al-Mousawi 2:3 headshot from PR #506
        portrait = framed_portrait_clean(
            "مصطفى الموسوي",
            width=3.45,
            height=5.18,
            border=GOLD,
            border_width=12,
            focus=(0.50, 0.25),
        )

        info_w = 6.75
        full_hdr_w = grid.safe_x - grid.LOGO_CLEAR_LEFT_X
        title_mob = _ch04_scaled_lbl(f"{REPORTED_SAVINGS_SHORT_AR} دولار: توفير؟", max_width=full_hdr_w, color=C.TEXT, size=SIZE.main_title, alignment="RIGHT", weight=BOLD)

        speaker_name = _ch04_scaled_lbl("مصطفى الموسوي", max_width=info_w, color=C.CREAM, size=30, alignment="RIGHT", weight=BOLD)
        speaker_sub = _ch04_scaled_lbl("تصريح 10 كانون الأول", max_width=info_w, color=C.GOLD_LIGHT, size=SIZE.body, alignment="RIGHT", weight=NORMAL)
        speaker_block = rtl_stack(speaker_name, speaker_sub, buff=0.10, aligned_edge=RIGHT)

        # Boxless architectural comparison (zero RoundedRectangle cards)
        save_bar = divider(color=gold_c, width=2.70, stroke_width=3.0, opacity=0.92)
        save_col = VGroup(
            save_bar,
            _ch04_scaled_lbl("توفير إداري", max_width=2.70, color=C.GOLD_LIGHT, size=30, alignment="CENTER", weight=BOLD),
            _ch04_scaled_lbl("خفض نفقات", max_width=2.70, color=C.CREAM, size=SIZE.body, alignment="CENTER", weight=NORMAL),
        ).arrange(DOWN, buff=0.14)

        neq_badge = shot_bignum("≠", size=54, color=C.CREAM)

        rev_bar = divider(color=coral_c, width=2.70, stroke_width=3.0, opacity=0.92)
        rev_col = VGroup(
            rev_bar,
            _ch04_scaled_lbl("إيراد جديد", max_width=2.70, color=C.CREAM, size=30, alignment="CENTER", weight=BOLD),
            _ch04_scaled_lbl("دخل للخزينة", max_width=2.70, color=C.CREAM, size=SIZE.body, alignment="CENTER", weight=NORMAL),
        ).arrange(DOWN, buff=0.14)

        eq_strip = rtl_row(save_col, neq_badge, rev_col, buff=0.34)

        rule = divider(color=gold_c, width=info_w, stroke_width=1.6, opacity=0.68)
        b1 = _ch04_scaled_bullet("هل الوفورات سنوية أم لمرة واحدة؟", GOLD, info_w, size=SIZE.body, weight=NORMAL)
        b2 = _ch04_scaled_bullet("التوفير الإداري لا يساوي الإيراد الجديد", CORAL, info_w, size=SIZE.body, weight=NORMAL)
        bullets_block = rtl_stack(b1, b2, buff=0.18, aligned_edge=RIGHT)

        secondary_block = rtl_stack(speaker_block, eq_strip, rule, bullets_block, buff=0.26, aligned_edge=RIGHT)
        title_block, secondary_block = layout_portrait_shot(
            grid, portrait, title_mob, secondary_block,
            accent=GOLD, portrait_gap=0.45, header_gap=0.22,
        )

        def _s27_motion(scene):
            attach_fg_pulse(scene, save_bar, base_opacity=0.88, amp=0.10, freq=2.1)
            attach_fg_pulse(scene, rev_bar, base_opacity=0.88, amp=0.10, freq=2.1, phase=1.2)
            attach_fg_float(scene, neq_badge, amp=0.025, freq=1.6)
            scene.play(
                Indicate(neq_badge, scale_factor=1.24, color=coral_c),
                Indicate(save_col, scale_factor=1.06, color=gold_c),
                run_time=1.05,
                rate_func=EASE.expressive,
            )

        show(
            self,
            "S27",
            plate_mob,
            title_block,
            [
                ("وخمسين", portrait, "pop"),
                ("مليون", Group(speaker_block, eq_strip), "rise"),
                ("توفير", Group(rule, bullets_block), "pop"),
            ],
            place_head=False,
            head_cue="مية",
            fg_motion=_s27_motion,
        )


# ------------------------------------------------------------------ S28


class S28SalesNotProfit(ShotScene):
    """Concrete 3D Gross-Sales Tower (100%) vs Net-Profit Slice Pedestal (من %10 إلى %20,
    replacing legacy `ar_numeric_expr("10% - 20%")` dash syntax) with boxless RTL editorial
    columns and >= 3 continuous motion layers."""

    def construct(self):
        plate_mob = _ch04_plate(
            "card_laptop.jpg",
            darken=0.44,
            tint=0.30,
            focus=(0.35, 0.45),
            crop=(0.0, 0.0, 0.72, 0.80),
            blur=3,
            scrims=(("top", 0.88, 0.44), ("bottom", 0.90, 0.50)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(f"{ECOMMERCE_SALES_AR}: مبيعات مو أرباح", accent=CORAL, title_size=SIZE.main_title)
        gold_c, teal_c = ui_color(GOLD, C.BG), ui_color(TEAL, C.BG)
        col_w = 4.65

        sales_tower = tower_3d(height=1.78, width=1.45, depth=0.42, color=gold_c, fill_opacity=0.92, tilt_deg=(16, -20))
        sales_plinth = plinth_3d(width=1.95, color=gold_c, height=0.10, depth=0.46, fill_opacity=0.80, tilt_deg=(16, -20)).next_to(sales_tower, DOWN, buff=0.04)
        sales_3d = VGroup(sales_plinth, sales_tower)

        sales_hero = _ch04_lbl(f"{ECOMMERCE_SALES_AR} دولار", max_width=col_w, color=C.GOLD_LIGHT, size=SIZE.card_title, alignment="RIGHT", weight=BOLD)
        r_head = _ch04_scaled_lbl("حجم المبيعات 100%", max_width=col_w, color=C.CREAM, size=30, alignment="RIGHT", weight=BOLD)
        r_b1 = _ch04_scaled_lbl("تداول لا يساوي ربحاً", max_width=col_w, color=C.GOLD_LIGHT, size=SIZE.body, alignment="RIGHT", weight=NORMAL)
        r_stack = rtl_stack(sales_3d, sales_hero, r_head, r_b1, buff=0.22, aligned_edge=RIGHT)
        r_col = rtl_row(divider(color=gold_c, width=0.055, height=float(r_stack.height), orientation="v", style="bar"), r_stack, buff=0.22, aligned_edge=UP)

        _flat_row, _flat_r, funnel_arr, _flat_l, _flat_s, _flat_ps, _flat_p = ch04_build_s28_sales_vs_profit_visual(
            ECOMMERCE_SALES_AR, CORPORATE_TAX_RATE_PERCENT
        )

        profit_ghost = RoundedRectangle(corner_radius=0.06, width=1.45, height=1.78, fill_color=C.TEAL_SURFACE, fill_opacity=0.55, stroke_color=C.TEAL_LIGHT, stroke_width=1.8, stroke_opacity=0.92)
        profit_slice = block_3d(width=1.45, height=0.38, depth=0.42, color=teal_c, fill_opacity=0.96, tilt_deg=(16, -20)).align_to(profit_ghost, DOWN).match_x(profit_ghost)
        profit_plinth = plinth_3d(width=1.95, color=teal_c, height=0.10, depth=0.46, fill_opacity=0.80, tilt_deg=(16, -20)).next_to(profit_ghost, DOWN, buff=0.04)
        profit_3d = VGroup(profit_plinth, profit_ghost, profit_slice)

        tax_hero = rtl_row(
            pct_num(str(CORPORATE_TAX_RATE_PERCENT), size=SIZE.card_title, color=C.TEAL_LIGHT, weight=BOLD),
            _ch04_scaled_lbl("ضريبة أرباح", max_width=2.85, color=C.CREAM, size=30, alignment="RIGHT", weight=BOLD),
            buff=0.20,
        )
        l_head = _ch04_scaled_lbl("الربح الصافي", max_width=col_w, color=C.CREAM, size=30, alignment="RIGHT", weight=BOLD)
        l_b1 = _ch04_scaled_lbl(f"هامش من {ar_numeric_expr('10%')} إلى {ar_numeric_expr('20%')}", max_width=col_w, color=C.TEAL_LIGHT, size=SIZE.body, alignment="RIGHT", weight=NORMAL)
        l_stack = rtl_stack(profit_3d, tax_hero, l_head, l_b1, buff=0.22, aligned_edge=RIGHT)
        l_col = rtl_row(divider(color=teal_c, width=0.055, height=float(l_stack.height), orientation="v", style="bar"), l_stack, buff=0.22, aligned_edge=UP)

        row = rtl_row(r_col, funnel_arr, l_col, buff=0.34, aligned_edge=UP)
        funnel_arr.match_y(sales_3d)
        grid.place_in_body(row, header_mob=hdr, gap=0.26)

        def _s28_motion(scene):
            attach_fg_float(scene, sales_3d, amp=0.03, freq=1.4)
            attach_fg_float(scene, profit_3d, amp=0.03, freq=1.4, phase=1.4)
            attach_fg_pulse(scene, profit_slice, base_opacity=0.90, amp=0.10, freq=2.2)
            pkts = attach_fg_flow_packets(scene, funnel_arr, color=TEAL, count=3, radius=0.055, speed=0.65)
            scene.add(pkts)
            scene.play(
                ShowPassingFlash(funnel_arr.copy().set_color(teal_c), time_width=0.6),
                Indicate(profit_slice, scale_factor=1.18, color=teal_c),
                run_time=1.1,
                rate_func=EASE.expressive,
            )
            return pkts

        show(
            self,
            "S28",
            plate_mob,
            hdr,
            [
                ("مو", r_col, "rise"),
                ("أرباح", Group(funnel_arr, l_col), "pop"),
                ("صافي", None, "none"),
            ],
            place_head=False,
            head_cue="خمسة",
            fg_motion=_s28_motion,
        )


# ------------------------------------------------------------------ S29


class S29TheMath(ShotScene):
    """Concrete 3D Tax Ledger Towers ($84M / $168M / $840M) + proportional RTL bars
    + boxless formula takeaway strip (zero pill box) with >= 3 continuous motion layers."""

    def construct(self):
        plate_mob = _ch04_plate(
            "kirkuk_bazaar.jpg",
            darken=0.36,
            tint=0.28,
            focus=(0.50, 0.50),
            blur=2,
        )
        grid = rtl_grid()
        hdr = grid.header_zone("ضريبة الأرباح رقم برقم", accent=GOLD, title_size=SIZE.main_title)
        teal_c, gold_c, coral_c = ui_color(TEAL, C.BG), ui_color(GOLD, C.BG), ui_color(CORAL, C.BG)

        t_low = tower_3d(height=0.40, width=0.68, depth=0.38, color=teal_c, fill_opacity=0.95, tilt_deg=(16, -20))
        t_high = tower_3d(height=0.76, width=0.68, depth=0.38, color=gold_c, fill_opacity=0.95, tilt_deg=(16, -20))
        t_ceil = tower_3d(height=2.48, width=0.68, depth=0.38, color=coral_c, fill_opacity=0.96, tilt_deg=(16, -20))
        towers = VGroup(t_low, t_high, t_ceil).arrange(RIGHT, buff=0.34, aligned_edge=DOWN)
        plinth = plinth_3d(width=3.20, color=gold_c, height=0.14, depth=0.44, fill_opacity=0.82, tilt_deg=(16, -20)).next_to(towers, DOWN, buff=0.04)
        l1 = shot_bignum(str(PROFIT_TAX_LOW_MILLIONS), size=38, color=C.TEAL_LIGHT).scale(0.76).next_to(t_low, UP, buff=0.10)
        l2 = shot_bignum(str(PROFIT_TAX_HIGH_MILLIONS), size=38, color=C.GOLD_LIGHT).scale(0.76).next_to(t_high, UP, buff=0.10)
        l3 = shot_bignum(str(IMPOSSIBLE_TAX_CEILING_MILLIONS), size=38, color=C.CORAL_TINT).scale(0.82).next_to(t_ceil, UP, buff=0.10)
        ledger_3d = VGroup(plinth, towers, l1, l2, l3)
        ledger_3d.towers = towers
        ledger_3d.plinth = plinth

        _flat_ledger, bars, formula_strip = ch04_build_s29_tax_math_visual(
            CORPORATE_TAX_RATE_PERCENT,
            PROFIT_TAX_LOW_MILLIONS,
            PROFIT_TAX_HIGH_MILLIONS,
            IMPOSSIBLE_TAX_CEILING_MILLIONS,
        )
        v_div = divider(color=gold_c, height=3.10, orientation="v", stroke_width=2.0, opacity=0.45)
        top_split = rtl_row(ledger_3d, v_div, bars, buff=0.34, aligned_edge=ORIGIN)
        body = rtl_stack(top_split, formula_strip, buff=0.28, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.20)

        def _s29_motion(scene):
            attach_fg_float(scene, ledger_3d.towers, amp=0.03, freq=1.5)
            attach_fg_pulse(scene, ledger_3d.plinth, base_opacity=0.80, amp=0.14, freq=2.0)
            attach_fg_pulse(scene, bars.rows[0], base_opacity=0.88, amp=0.10, freq=1.8)
            attach_fg_pulse(scene, formula_strip, base_opacity=0.90, amp=0.08, freq=2.0)
            scene.play(
                Indicate(ledger_3d.towers[0], scale_factor=1.10, color=teal_c),
                Indicate(bars.rows[0], scale_factor=1.04, color=teal_c),
                Indicate(bars.rows[1], scale_factor=1.04, color=gold_c),
                run_time=1.15,
                rate_func=EASE.expressive,
            )

        show(
            self,
            "S29",
            plate_mob,
            hdr,
            [
                ("هامش", Group(ledger_3d.plinth, ledger_3d.towers[0], ledger_3d[2], v_div, bars.rows[0]), "rise"),
                ("ضريبة", None, "none"),
                ("الناتج", Group(ledger_3d.towers[1], ledger_3d[3], bars.rows[1]), "rise"),
                ("مليون", None, "none"),
                ("عشرين", Group(ledger_3d.towers[2], ledger_3d[4], bars.rows[2], formula_strip), "pop"),
            ],
            place_head=False,
            head_cue="خمسة",
            fg_motion=_s29_motion,
        )


# ------------------------------------------------------------------ S29b


class S29bImpossible840(ShotScene):
    """Boxless impossible ceiling: 3D 84% gauge (BOLD hero KPI) + single-line `840 مليون دولار`
    progress bar + boxless $160M shortfall coral accent callout."""

    def construct(self):
        plate_mob = _ch04_plate(
            "s29b_ecommerce_tax_ceiling.jpg",
            darken=0.38,
            tint=0.28,
            focus=(0.48, 0.52),
            blur=2,
            scrims=(("top", 0.88, 0.44), ("bottom", 0.92, 0.54)),
        )
        grid = rtl_grid()
        pct_of_b = round(IMPOSSIBLE_TAX_CEILING_MILLIONS / 10)
        shortfall = 1000 - IMPOSSIBLE_TAX_CEILING_MILLIONS
        coral_c = ui_color(CORAL, C.BG)
        hdr = grid.header_zone(f"فرض المستحيل: {IMPOSSIBLE_TAX_CEILING_MILLIONS} مليون", accent=CORAL, title_size=SIZE.main_title)

        gauge = radial_gauge_3d(
            pct_of_b / 100.0,
            outer_radius=1.48,
            inner_radius=1.34,
            depth=0.14,
            center_label=f"{pct_of_b}%",
            subtitle="من المليار",
            label_size=54,
            subtitle_size=26,
            value_weight="BOLD",
            color=GOLD,
            tilt_deg=(16, 0),
        )
        for _m in gauge.get_family():
            if hasattr(_m, "text"):
                _m.set_color(C.CREAM)
        pbar = progress_bar_rtl(
            "السقف",
            IMPOSSIBLE_TAX_CEILING_MILLIONS / 1000.0,
            value_text=f"{IMPOSSIBLE_TAX_CEILING_MILLIONS} مليون دولار",
            color=GOLD,
            width=7.30,
            height=0.11,
            depth=0.08,
            label_size=28,
            value_size=44,
            value_weight="BOLD",
        )
        if getattr(pbar, "value_mob", None) is not None:
            pbar.value_mob.set_color(C.CREAM)

        short_lbl = _ch04_lbl(f"نقص {shortfall} مليون دولار", max_width=6.60, color=C.CORAL_TINT, size=40, alignment="RIGHT", weight=BOLD)
        short_rail = divider(color=coral_c, width=0.055, height=max(0.56, float(short_lbl.height) + 0.06), orientation="v", style="bar")
        short_callout = rtl_row(short_rail, short_lbl, buff=0.22, aligned_edge=UP)

        sub_lbl = _ch04_scaled_lbl(f"بفرض {ar_numeric_expr('100%')} ربحاً صافياً", max_width=6.80, color=C.CREAM, size=26, alignment="RIGHT", weight=NORMAL)
        left_col = rtl_stack(pbar, short_callout, sub_lbl, buff=0.44, aligned_edge=RIGHT)
        grid.split(
            gauge,
            left_col,
            buff=0.54,
            header_mob=hdr,
            gap=0.26,
            equalize_heights=False,
            enforce_hierarchy=False,
            align_y_target=gauge.ring,
        )

        def _s29b_motion(scene):
            attach_fg_float(scene, gauge, amp=0.03, freq=1.4)
            attach_fg_pulse(scene, short_rail, base_opacity=0.85, amp=0.15, freq=2.2)
            scene.play(
                Circumscribe(short_callout, color=coral_c, fade_out=False),
                Indicate(gauge, scale_factor=1.05, color=ui_color(GOLD, C.BG)),
                run_time=1.1,
                rate_func=EASE.expressive,
            )

        show(
            self,
            "S29b",
            plate_mob,
            hdr,
            [
                ("ثمانمية", Group(pbar, gauge), "pop"),
                ("أقل", Group(short_callout, sub_lbl), "pop"),
            ],
            place_head=False,
            head_cue="المستحيل",
            fg_motion=_s29b_motion,
        )


__all__ = [
    "S21TradeJump",
    "S21bDinarConversion",
    "S22OutsideTax",
    "S23AppTaxLaw",
    "S24SocialAds",
    "S25WhoPays",
    "S26MarketReality",
    "S27SavingClaim",
    "S28SalesNotProfit",
    "S29TheMath",
    "S29bImpossible840",
]
