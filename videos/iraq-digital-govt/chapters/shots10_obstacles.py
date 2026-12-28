"""Chapter 10 (S77-S86) — digital obstacles, payment gateway fees & governance.

Ground-up boxless editorial RTL rebuild: crisp hairline vertical/horizontal dividers,
architectural 3-column and 2x2 matrices, workflow-reversal diagram, single-line
rates and metric+unit lockups, preserved Arabic Qi terminology («الدفع بواسطة كي»,
«محفظة كي») alongside English tech/brand terms (`Stripe`, `PayPal`, `SuperQi`,
`WooCommerce`, `Shopify`), and enlarged identical 2:3 minister portraits on S86.
"""
from __future__ import annotations

from functools import partial

from episode_facts import (
    QI_INTL_COMMISSION_HIGH_PCT,
    QI_INTL_COMMISSION_LOW_PCT,
    QI_LOCAL_COMMISSION_PCT,
    QI_SMALL_TICKET_THRESHOLD_AR,
    QI_TXN_CAP_IQD_AR,
)
from manim import DOWN, LEFT, RIGHT, UP, Arrow, Dot, Group, Line, VGroup

from chapters._helpers import (
    ar_paragraph,
    ar_title,
    bar_chart_rtl,
    ch08_plate as plate,
    cine_graph_hud as cine,
    framed_portrait_clean,
    pct_value,
    progress_bar_rtl,
    rtl_grid,
    rtl_row,
    rtl_stack,
)
from components import ShotScene
from components.arabic import ar, ar_numeric_expr
from components.badges import divider
from components.realmedia import bg, card, enforce_uniform_portrait_dimensions
from components.shot_helpers import (
    _pulse_seq,
    play_rehook_beat as _play_rehook_beat,
    pulse,
    shot_big as big,
)
from components.tokens import C
from pipeline.common import CORAL, GOLD, GREEN, SKY, TEAL, VIOLET

CREAM = C.CREAM
HAIRLINE = "#B8A6D9"

play_rehook_beat = partial(
    _play_rehook_beat,
    cue_key="rehook.ch10_peak_payoff",
    text="الاختبار الأهم: معاملتك بالموبايل",
    accent=GOLD,
    icon_name="phone-fill",
    bottom_buff=1.55,
)


def _ch10_v_hairline(height: float = 3.2, color: str = HAIRLINE, stroke_width: float = 2.4, opacity: float = 0.65) -> Line:
    return Line(UP * (height / 2.0), DOWN * (height / 2.0), color=color, stroke_width=stroke_width, stroke_opacity=opacity)


def _ch10_accent_bar(height: float, color: str, stroke_width: float = 5.0) -> Line:
    return Line(UP * (height / 2.0), DOWN * (height / 2.0), color=color, stroke_width=stroke_width, stroke_opacity=0.95)


def _ch10_editorial_column(
    heading: str,
    *,
    body: str | None = None,
    items: list[str] | None = None,
    accent: str = GOLD,
    col_width: float = 5.10,
    heading_size: int = 50,
    body_size: int = 38,
    body_color: str = CREAM,
    buff: float = 0.28,
    allow_latin: bool = False,
) -> VGroup:
    """Boxless RTL editorial column anchored by a crisp right-edge accent rule."""
    h_mob = ar_title(
        heading,
        size=heading_size,
        color=accent,
        max_width=col_width - 0.35,
        alignment="RIGHT",
        strict_single_line=True,
        allow_latin=allow_latin,
    )
    parts: list = [h_mob]
    if items:
        for txt in items:
            dot = Dot(radius=0.075, color=accent)
            lbl = ar_title(
                txt,
                size=body_size,
                color=body_color,
                max_width=col_width - 0.65,
                alignment="RIGHT",
                strict_single_line=True,
                allow_latin=allow_latin,
            )
            parts.append(rtl_row(dot, lbl, buff=0.18))
    elif body:
        p_mob = ar_paragraph(
            body,
            max_width=col_width - 0.35,
            size=body_size,
            color=body_color,
            alignment="RIGHT",
            line_buff=0.22,
            allow_latin=allow_latin,
        )
        parts.append(p_mob)
    content = rtl_stack(*parts, buff=buff, aligned_edge=RIGHT)
    bar = _ch10_accent_bar(max(1.50, content.height + 0.14), accent)
    return rtl_row(bar, content, buff=0.24, aligned_edge=UP)


def _metric_unit_line(num_text: str, unit_text: str, accent: str, *, num_size: int = 76, unit_size: int = 42) -> VGroup:
    """Strict single-line Arabic RTL hero metric + unit lockup (digits RIGHT, unit LEFT)."""
    num_mob = ar(num_text, size=num_size, color=accent)
    unit_mob = ar(unit_text, size=unit_size, color=CREAM)
    return rtl_row(num_mob, unit_mob, buff=0.20, aligned_edge=DOWN)


def _matrix_2x2(cells: list[tuple[str, str, str]], *, col_width: float = 5.05, heading_size: int = 48, body_size: int = 38) -> VGroup:
    """Clean 2x2 architectural matrix separated by one crisp continuous cross (+)."""
    c_tr = _ch10_editorial_column(cells[0][0], items=[cells[0][1]], accent=cells[0][2], col_width=col_width, heading_size=heading_size, body_size=body_size, buff=0.22)
    c_tl = _ch10_editorial_column(cells[1][0], items=[cells[1][1]], accent=cells[1][2], col_width=col_width, heading_size=heading_size, body_size=body_size, buff=0.22)
    c_br = _ch10_editorial_column(cells[2][0], items=[cells[2][1]], accent=cells[2][2], col_width=col_width, heading_size=heading_size, body_size=body_size, buff=0.22)
    c_bl = _ch10_editorial_column(cells[3][0], items=[cells[3][1]], accent=cells[3][2], col_width=col_width, heading_size=heading_size, body_size=body_size, buff=0.22)

    # Align right-column cells to same right edge (+5.35) and left-column cells to same right edge (-0.40)
    right_col_grp = rtl_stack(c_tr, c_br, buff=0.68, aligned_edge=RIGHT)
    left_col_grp = rtl_stack(c_tl, c_bl, buff=0.68, aligned_edge=RIGHT)
    c_tl.align_to(c_tr, UP)
    c_bl.align_to(c_br, UP)

    v_cross = _ch10_v_hairline(height=max(right_col_grp.height, left_col_grp.height) + 0.16)
    cols = rtl_row(right_col_grp, v_cross, left_col_grp, buff=0.58)
    mid_y = (c_tr.get_bottom()[1] + c_br.get_top()[1]) / 2.0
    half_w = max(10.4, cols.width) / 2.0
    cx = cols.get_center()[0]
    h_cross = Line(
        [cx - half_w, mid_y, 0],
        [cx + half_w, mid_y, 0],
        color=HAIRLINE,
        stroke_width=2.2,
        stroke_opacity=0.60,
    )

    grid_group = VGroup(cols, h_cross)
    grid_group.cells = [c_tr, c_tl, c_br, c_bl]
    return grid_group


class S77AppBreaksDayOne(ShotScene):
    """Commanding 80%-width layout: smartphone upload plate on RIGHT, stalled %31 narrative on LEFT, bottom progress bar."""

    def construct(self):
        p = bg(
            "ch11_14/s118_savings_150m_dollars.jpg",
            darken=0.36,
            tint=0.54,
            scrims=(("top", 0.90, 0.42), ("bottom", 0.92, 0.52)),
        )
        grid = rtl_grid()
        hdr = grid.header_zone(
            "معاملتك تنقطع بنص الطريق",
            accent=CORAL,
            title_size=50,
        )

        # RIGHT: crisp smartphone upload photo anchored on RIGHT
        photo = card(
            "ch08_10/phone_upload_crop.jpg",
            width=3.50,
            ratio=0.64,
            darken=0.95,
            tint=0.06,
            rim=(238, 120, 128),
        )

        vdiv = _ch10_v_hairline(height=2.35)

        pct_hero = pct_value("31", size=72, color=CORAL)
        stall_lbl = ar_title("توقّف الرفع", size=40, color=CREAM, max_width=4.0, alignment="RIGHT", strict_single_line=True)
        stat_row = rtl_row(pct_hero, stall_lbl, buff=0.26, aligned_edge=DOWN)
        body_txt = ar_paragraph(
            "ترفع مستمسكاتك بالموبايل وينقطع الاتصال بنص المعاملة",
            max_width=6.20,
            size=38,
            color=CREAM,
            alignment="RIGHT",
            line_buff=0.20,
        )
        left_col = rtl_stack(stat_row, body_txt, buff=0.20, aligned_edge=RIGHT)
        top_split = rtl_row(photo, vdiv, left_col, buff=0.44)

        pbar = progress_bar_rtl(
            "رفع المستمسكات — متوقّف",
            0.31,
            value_text="31%",
            is_percent=True,
            color=CORAL,
            width=10.8,
            height=0.24,
            label_size=38,
        )

        body = Group(top_split, pbar).arrange(DOWN, buff=0.36)
        grid.place_in_body(body, header_mob=hdr, gap=0.24, valign="BOTTOM")

        def go(scene):
            play_rehook_beat(scene, cue_key="rehook.ch10_peak_payoff")
            scene.play(_pulse_seq((photo, pbar), scale=1.04))

        cine(self, p, None, [hdr, photo, vdiv, left_col, pbar], motion=go)


class S78ThreeObstacles(ShotScene):
    """Boxless 3-column architectural layout (الإنترنت | الأنظمة | التدريب) with vertical hairlines."""

    def construct(self):
        p = plate("s78_internet_legacy_training.jpg", darken=0.40, tint=0.50)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "ثلاث عقبات على الأرض",
            accent=GOLD,
            title_size=50,
        )

        c1 = _ch10_editorial_column("الإنترنت", body="اتصال ضعيف متقطع ومكلف", accent=CORAL, col_width=3.35, heading_size=48, body_size=38, buff=0.30)
        c2 = _ch10_editorial_column("الأنظمة", body="دوائر منفصلة غير مترابطة", accent=SKY, col_width=3.35, heading_size=48, body_size=38, buff=0.30)
        c3 = _ch10_editorial_column("التدريب", body="موظف غير مدرّب تقنياً", accent=GOLD, col_width=3.35, heading_size=48, body_size=38, buff=0.30)
        h_div = max(c1.height, c2.height, c3.height) + 0.20
        d1 = _ch10_v_hairline(height=h_div)
        d2 = _ch10_v_hairline(height=h_div)
        row = rtl_row(c1, d1, c2, d2, c3, buff=0.42, aligned_edge=UP)
        grid.place_in_body(row, header_mob=hdr, gap=0.32)

        cine(self, p, None, [hdr, c1, d1, c2, d2, c3], motion=pulse(c1, c2, c3))


class S79ElectronicThenPaper(ShotScene):
    """Clean RTL workflow-reversal diagram: إلكتروني أولاً (RIGHT) -> reversal arrow -> ورقي بالنهاية (LEFT)."""

    def construct(self):
        p = plate("phone_paper_fix.jpg", darken=0.44, tint=0.46)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "من الموبايل… ترجع للورق",
            accent=CORAL,
            title_size=48,
        )

        right_step = _ch10_editorial_column(
            "إلكتروني أولاً",
            body="رفع المستمسكات بالموبايل",
            accent=TEAL,
            col_width=4.30,
            heading_size=48,
            body_size=38,
            buff=0.30,
        )
        arrow_fwd = Arrow(RIGHT * 0.95, LEFT * 0.95, color=GOLD, stroke_width=5.0, max_tip_length_to_length_ratio=0.22)
        arrow_rev = Arrow(LEFT * 0.95, RIGHT * 0.95, color=CORAL, stroke_width=4.0, max_tip_length_to_length_ratio=0.22)
        rev_lbl = ar_title("تراجع", size=38, color=CORAL, max_width=2.0, alignment="CENTER", strict_single_line=True)
        arrow_bridge = VGroup(arrow_fwd, rev_lbl, arrow_rev).arrange(DOWN, buff=0.14)

        left_step = _ch10_editorial_column(
            "ورقي بالنهاية",
            body="الرجوع للورق والازدواجية",
            accent=CORAL,
            col_width=4.30,
            heading_size=48,
            body_size=38,
            buff=0.30,
        )
        diagram = rtl_row(right_step, arrow_bridge, left_step, buff=0.38)
        grid.place_in_body(diagram, header_mob=hdr, gap=0.32)

        def go(scene):
            scene.play(_pulse_seq((right_step, arrow_bridge, left_step), scale=1.04))

        cine(self, p, None, [hdr, right_step, arrow_bridge, left_step], motion=go)


class S80GatewaysUnavailable(ShotScene):
    """Boxless split-page: العالمية (Stripe · PayPal) on RIGHT | المحلية on LEFT."""

    def construct(self):
        p = plate("s80_global_payment_gateways.jpg", darken=0.44, tint=0.46)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "بوابات الدفع العالمية مغلقة",
            accent=CORAL,
            title_size=48,
        )

        # RIGHT: Global gateways unavailable
        r_head = ar_title("العالمية", size=52, color=VIOLET, max_width=5.2, alignment="RIGHT", strict_single_line=True)
        r_brands = ar_title("Stripe · PayPal", size=44, color=SKY, max_width=5.2, alignment="RIGHT", strict_single_line=True, allow_latin=True)
        r_status = ar_title("غير مدعومة بالعراق", size=38, color=CORAL, max_width=5.2, alignment="RIGHT", strict_single_line=True)
        r_content = rtl_stack(r_head, r_brands, r_status, buff=0.28, aligned_edge=RIGHT)
        r_bar = _ch10_accent_bar(max(2.4, r_content.height + 0.14), VIOLET)
        right_col = rtl_row(r_bar, r_content, buff=0.22, aligned_edge=UP)

        # LEFT: Local gateways
        left_col = _ch10_editorial_column(
            "المحلية",
            items=[
                "تعمل بعمولة بيع",
                "مرخصة محلياً",
            ],
            accent=TEAL,
            col_width=4.90,
            heading_size=52,
            body_size=38,
            buff=0.30,
        )
        vdiv = _ch10_v_hairline(height=3.30)
        comp = rtl_row(right_col, vdiv, left_col, buff=0.40, aligned_edge=UP)
        grid.place_in_body(comp, header_mob=hdr, gap=0.34)

        def go(scene):
            scene.play(_pulse_seq((right_col, left_col), scale=1.04))

        cine(self, p, None, [hdr, right_col, vdiv, left_col], motion=go)


class S81CommissionCap(ShotScene):
    """Boxless «الدفع بواسطة كي» summary on RIGHT (strictly 1-line rates) + 3-bar chart on LEFT."""

    def construct(self):
        p = plate("s81_gateway_commission_cap.jpg", darken=0.38, tint=0.50)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "عمولات بوابة الدفع الرسمية",
            accent=GOLD,
            title_size=48,
        )

        # RIGHT: boxless summary with strictly 1-line rates
        r_head = ar_title("الدفع بواسطة كي", size=46, color=GOLD, max_width=5.10, alignment="RIGHT", strict_single_line=True)
        r_rule = divider(color=GOLD, width=4.80, stroke_width=3.0, opacity=0.80)
        dot1 = Dot(radius=0.08, color=TEAL)
        rate1 = ar_title(
            f"محلي: {ar_numeric_expr(QI_LOCAL_COMMISSION_PCT)}",
            size=40,
            color=CREAM,
            max_width=4.70,
            alignment="RIGHT",
            strict_single_line=True,
        )
        row1 = rtl_row(dot1, rate1, buff=0.18)

        dot2 = Dot(radius=0.08, color=CORAL)
        intl_range = f"{ar_numeric_expr(QI_INTL_COMMISSION_LOW_PCT)} – {ar_numeric_expr(QI_INTL_COMMISSION_HIGH_PCT)}"
        rate2 = ar_title(
            f"دولي: {intl_range}",
            size=40,
            color=CREAM,
            max_width=4.70,
            alignment="RIGHT",
            strict_single_line=True,
        )
        row2 = rtl_row(dot2, rate2, buff=0.18)

        right_col = rtl_stack(r_head, r_rule, row1, row2, buff=0.30, aligned_edge=RIGHT)

        vdiv = _ch10_v_hairline(height=3.40)

        chart = bar_chart_rtl(
            [
                ("محلي · كي", 1.0, "1%", TEAL),
                ("دولي · أدنى", 2.0, "2%", GOLD),
                ("دولي · أعلى", 2.75, "2.75%", CORAL),
            ],
            max_value=3.5,
            width=5.20,
            bar_height=0.22,
            row_buff=0.20,
            label_size=38,
            is_percent=True,
            show_scale_axis=True,
        )
        layout = rtl_row(right_col, vdiv, chart, buff=0.44)
        grid.place_in_body(layout, header_mob=hdr, gap=0.26)

        def go(scene):
            scene.play(_pulse_seq((right_col, *chart.rows), scale=1.04))

        cine(self, p, None, [hdr, right_col, vdiv, chart], motion=go)


class S81bSaleEffect(ShotScene):
    """Boxless 2-column breakdown of 100,000 IQD international sale + bottom-anchored free setup note."""

    def construct(self):
        p = plate("s81b_international_sale_fee.jpg", darken=0.44, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "أثر العمولة على 100,000 دينار",
            accent=GOLD,
            title_size=48,
        )

        # RIGHT: 2,000 دينار
        r_hero = _metric_unit_line("2,000", "دينار", GOLD, num_size=76, unit_size=40)
        r_rate = ar_title(f"دولي · {ar_numeric_expr(QI_INTL_COMMISSION_LOW_PCT)}", size=40, color=GOLD, max_width=4.8, alignment="RIGHT", strict_single_line=True)
        r_rem = ar_title("يبقى 98,000", size=38, color=CREAM, max_width=4.8, alignment="RIGHT", strict_single_line=True)
        right_col = rtl_stack(r_hero, r_rate, r_rem, buff=0.22, aligned_edge=RIGHT)

        # LEFT: 2,750 دينار
        l_hero = _metric_unit_line("2,750", "دينار", CORAL, num_size=76, unit_size=40)
        l_rate = ar_title(f"دولي · {ar_numeric_expr(QI_INTL_COMMISSION_HIGH_PCT)}", size=40, color=CORAL, max_width=4.8, alignment="RIGHT", strict_single_line=True)
        l_rem = ar_title("يبقى 97,250", size=38, color=CREAM, max_width=4.8, alignment="RIGHT", strict_single_line=True)
        left_col = rtl_stack(l_hero, l_rate, l_rem, buff=0.22, aligned_edge=RIGHT)

        vdiv = _ch10_v_hairline(height=2.65)
        cols = rtl_row(right_col, vdiv, left_col, buff=0.58)

        foot_rule = divider(color=TEAL, width=10.8, stroke_width=2.0, opacity=0.45)
        setup_note = big("التنصيب والربط: مجاناً · بلا اشتراك معلن", size=38, color=C.TEAL_LIGHT)
        footer = Group(foot_rule, setup_note).arrange(DOWN, buff=0.18, aligned_edge=RIGHT)

        body = Group(cols, footer).arrange(DOWN, buff=0.58)
        grid.place_in_body(body, header_mob=hdr, gap=0.24, valign="BOTTOM")

        def go(scene):
            scene.play(_pulse_seq((right_col, left_col, setup_note), scale=1.04))

        cine(self, p, None, [hdr, right_col, vdiv, left_col, footer], motion=go)


class S81cPlanLimits(ShotScene):
    """Boxless split: سقف البوابة (الدفع بواسطة كي) on RIGHT | تطبيق مصغّر (SuperQi) on LEFT."""

    def construct(self):
        p = plate("market_baghdad.jpg", darken=0.40, tint=0.50)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "سقف البوابة والتطبيق المصغّر",
            accent=GOLD,
            title_size=48,
        )

        # RIGHT: سقف البوابة — الدفع بواسطة كي
        r_head = ar_title("سقف البوابة", size=50, color=TEAL, max_width=5.0, alignment="RIGHT", strict_single_line=True)
        r_brand = ar_title("الدفع بواسطة كي", size=38, color=GOLD, max_width=5.0, alignment="RIGHT", strict_single_line=True)
        r_cap = ar_title(QI_TXN_CAP_IQD_AR, size=44, color=CREAM, max_width=5.0, alignment="RIGHT", strict_single_line=True)
        r_rate = ar_title(f"محلي: {ar_numeric_expr(QI_LOCAL_COMMISSION_PCT)}", size=38, color=CREAM, max_width=5.0, alignment="RIGHT", strict_single_line=True)
        r_content = rtl_stack(r_head, r_brand, r_cap, r_rate, buff=0.22, aligned_edge=RIGHT)
        r_bar = _ch10_accent_bar(max(2.8, r_content.height + 0.14), TEAL)
        right_col = rtl_row(r_bar, r_content, buff=0.24, aligned_edge=UP)

        # LEFT: تطبيق مصغّر — SuperQi
        mini_range = f"{ar_numeric_expr('2%')} إلى {ar_numeric_expr('6%')}"
        l_head = ar_title("تطبيق مصغّر", size=50, color=VIOLET, max_width=5.0, alignment="RIGHT", strict_single_line=True)
        l_brand = ar_title("SuperQi", size=38, color=SKY, max_width=5.0, alignment="RIGHT", strict_single_line=True, allow_latin=True)
        l_gw = ar_title(f"بوابة: {ar_numeric_expr('1%')}", size=40, color=CREAM, max_width=5.0, alignment="RIGHT", strict_single_line=True)
        l_plat = ar_title(f"منصة: {mini_range}", size=40, color=CREAM, max_width=5.0, alignment="RIGHT", strict_single_line=True)
        l_content = rtl_stack(l_head, l_brand, l_gw, l_plat, buff=0.22, aligned_edge=RIGHT)
        l_bar = _ch10_accent_bar(max(2.8, l_content.height + 0.14), VIOLET)
        left_col = rtl_row(l_bar, l_content, buff=0.24, aligned_edge=UP)

        vdiv = _ch10_v_hairline(height=3.40)
        comp = rtl_row(right_col, vdiv, left_col, buff=0.52, aligned_edge=UP)
        grid.place_in_body(comp, header_mob=hdr, gap=0.30)

        def go(scene):
            scene.play(_pulse_seq((right_col, left_col), scale=1.04))

        cine(self, p, None, [hdr, right_col, vdiv, left_col], motion=go)


class S81dLocal(ShotScene):
    """Boxless split: monumental 1,000 دينار (RIGHT) vs 500 دينار (LEFT) + bottom-anchored Qi wallet footer."""

    def construct(self):
        p = plate("s81d_local_card_sale.jpg", darken=0.44, tint=0.46)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "ثانياً: المحلي والمحفظة",
            accent=TEAL,
            title_size=48,
        )

        # RIGHT: 1,000 دينار (single line)
        r_hero = _metric_unit_line("1,000", "دينار", TEAL, num_size=78, unit_size=40)
        r_lbl = ar_title("بطاقة محلية", size=40, color=TEAL, max_width=4.9, alignment="RIGHT", strict_single_line=True)
        r_rem = ar_title("يبقى 99,000", size=38, color=CREAM, max_width=4.9, alignment="RIGHT", strict_single_line=True)
        right_col = rtl_stack(r_hero, r_lbl, r_rem, buff=0.22, aligned_edge=RIGHT)

        # LEFT: 500 دينار (single line)
        l_hero = _metric_unit_line("500", "دينار", SKY, num_size=78, unit_size=40)
        l_lbl = ar_title("بطاقة بالرمز", size=40, color=SKY, max_width=4.9, alignment="RIGHT", strict_single_line=True)
        l_rem = ar_title("يبقى 99,500", size=38, color=CREAM, max_width=4.9, alignment="RIGHT", strict_single_line=True)
        left_col = rtl_stack(l_hero, l_lbl, l_rem, buff=0.22, aligned_edge=RIGHT)

        vdiv = _ch10_v_hairline(height=2.65)
        cols = rtl_row(right_col, vdiv, left_col, buff=0.58)

        foot_rule = divider(color=TEAL, width=10.8, stroke_width=2.0, opacity=0.45)
        foot_l1 = ar_title("الدفع بواسطة كي · محفظة كي", size=38, color=TEAL, max_width=10.8, alignment="RIGHT", strict_single_line=True)
        foot_l2 = ar_title(
            f"كي {ar_numeric_expr('0%')} · محلي {ar_numeric_expr('0.5%')}",
            size=38,
            color=GOLD,
            max_width=10.8,
            alignment="RIGHT",
            strict_single_line=True,
        )
        footer = Group(foot_rule, foot_l1, foot_l2).arrange(DOWN, buff=0.14, aligned_edge=RIGHT)

        body = Group(cols, footer).arrange(DOWN, buff=0.36)
        grid.place_in_body(body, header_mob=hdr, gap=0.20, valign="BOTTOM")

        def go(scene):
            scene.play(_pulse_seq((right_col, left_col, foot_l2), scale=1.04))

        cine(self, p, None, [hdr, right_col, vdiv, left_col, footer], motion=go)


class S81d2Small(ShotScene):
    """Monumental 0 د.ع on RIGHT + vertical divider + boxless شروط الربط on LEFT + bottom Qi footer."""

    def construct(self):
        p = plate("s81d2_small_ticket_fee.jpg", darken=0.44, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "ثالثاً: العمليات الصغيرة",
            accent=TEAL,
            title_size=48,
        )

        # RIGHT: monumental 0 د.ع (single line) + threshold below
        r_hero = _metric_unit_line("0", "د.ع", GREEN, num_size=94, unit_size=46)
        r_rule = divider(color=GREEN, width=3.20, stroke_width=4.0, opacity=0.90)
        r_sub = ar_title(f"جوه {QI_SMALL_TICKET_THRESHOLD_AR}", size=40, color=CREAM, max_width=4.8, alignment="RIGHT", strict_single_line=True)
        right_col = rtl_stack(r_hero, r_rule, r_sub, buff=0.20, aligned_edge=RIGHT)

        vdiv = _ch10_v_hairline(height=2.70)

        left_col = _ch10_editorial_column(
            "شروط الربط",
            body="موقع وسياسة إرجاع · تحقق ثلاثي",
            accent=SKY,
            col_width=5.40,
            heading_size=48,
            body_size=38,
            buff=0.28,
        )
        top_row = rtl_row(right_col, vdiv, left_col, buff=0.54)

        foot_rule = divider(color=TEAL, width=10.8, stroke_width=2.0, opacity=0.45)
        qi_tag = ar_title("الدفع بواسطة كي · محفظة كي", size=38, color=TEAL, max_width=10.6, alignment="RIGHT", strict_single_line=True)
        footer = Group(foot_rule, qi_tag).arrange(DOWN, buff=0.18, aligned_edge=RIGHT)

        body = Group(top_row, footer).arrange(DOWN, buff=0.56)
        grid.place_in_body(body, header_mob=hdr, gap=0.24, valign="BOTTOM")

        def go(scene):
            scene.play(_pulse_seq((right_col, left_col, qi_tag), scale=1.04))

        cine(self, p, None, [hdr, right_col, vdiv, left_col, footer], motion=go)


class S81eAlternatives(ShotScene):
    """Clean 3-column architectural comparison (الدفع بواسطة كي | محفظة كي | SuperQi) with vertical hairlines."""

    def construct(self):
        p = plate("s81e_merchant_alternatives.jpg", darken=0.40, tint=0.50)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "قنوات كي للتاجر",
            accent=GOLD,
            title_size=48,
        )

        intl_range = f"{ar_numeric_expr('2%')}–{ar_numeric_expr('2.75%')}"
        mini_range = f"{ar_numeric_expr('2%')}–{ar_numeric_expr('6%')}"

        def _plain_col(heading: str, lines: list[str], accent: str, max_w: float, allow_latin: bool = False) -> VGroup:
            h_mob = ar_title(heading, size=38, color=accent, max_width=max_w, alignment="RIGHT", strict_single_line=True, allow_latin=allow_latin)
            h_rule = divider(color=accent, width=min(max_w - 0.10, h_mob.width), stroke_width=3.5, opacity=0.88)
            items = [
                ar_title(txt, size=38, color=CREAM, max_width=max_w, alignment="RIGHT", strict_single_line=True, allow_latin=allow_latin)
                for txt in lines
            ]
            return rtl_stack(h_mob, h_rule, *items, buff=0.26, aligned_edge=RIGHT)

        c1 = _plain_col("الدفع بواسطة كي", [f"محلي: {ar_numeric_expr('1%')}", f"دولي: {intl_range}"], TEAL, 4.65)
        c2 = _plain_col("محفظة كي", [f"كي: {ar_numeric_expr('0%')}", f"محلي: {ar_numeric_expr('0.5%')}"], GOLD, 2.92)
        c3 = _plain_col("SuperQi", [f"بوابة: {ar_numeric_expr('1%')}", f"منصة: {mini_range}"], SKY, 3.50, allow_latin=True)
        h_div = max(c1.height, c2.height, c3.height) + 0.16
        d1 = _ch10_v_hairline(height=h_div)
        d2 = _ch10_v_hairline(height=h_div)
        row = rtl_row(c1, d1, c2, d2, c3, buff=0.07, aligned_edge=UP)
        grid.place_in_body(row, header_mob=hdr, gap=0.32)

        cine(self, p, None, [hdr, c1, d1, c2, d2, c3], motion=pulse(c1, c2, c3))


class S82EcommerceSystem(ShotScene):
    """Clean 2x2 architectural grid (التراخيص، المستهلك، البيانات، الضريبة) with WooCommerce · Shopify in header band."""

    def construct(self):
        p = plate("s82_ecommerce_regulation_2025.jpg", darken=0.42, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "نظام التجارة 4 لسنة 2025",
            accent=GOLD,
            title_size=48,
        )

        plat_band = ar_title(
            "متاجر رقمية:  WooCommerce  ·  Shopify",
            size=38,
            color=TEAL,
            max_width=10.6,
            alignment="RIGHT",
            strict_single_line=True,
            allow_latin=True,
        )
        top_rule = divider(color=GOLD, width=10.8, stroke_width=2.2, opacity=0.55)
        band = Group(plat_band, top_rule).arrange(DOWN, buff=0.10, aligned_edge=RIGHT)

        matrix = _matrix_2x2(
            [
                ("التراخيص", "ضوابط التاجر", GREEN),
                ("المستهلك", "ضوابط الحماية", SKY),
                ("البيانات", "ضوابط قطاعية", VIOLET),
                ("الضريبة", "غير منشورة", CORAL),
            ],
            col_width=5.00,
            heading_size=42,
            body_size=38,
        )
        body = Group(band, matrix).arrange(DOWN, buff=0.16, aligned_edge=RIGHT)
        grid.place_in_body(body, header_mob=hdr, gap=0.12)

        cine(self, p, None, [hdr, band, matrix], motion=pulse(*matrix.cells))


class S83NoDisputeMechanism(ShotScene):
    """Boxless split-page: التاجر (RIGHT) | المشتري (LEFT) separated by crisp vertical divider."""

    def construct(self):
        p = plate("s83_payment_dispute_gap.jpg", darken=0.44, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "منو يحسم نزاع الدفع؟",
            accent=CORAL,
            title_size=50,
        )

        right_col = _ch10_editorial_column(
            "التاجر",
            body="حماية من الاحتيال بلا مسار تحكيم واضح",
            accent=GOLD,
            col_width=5.10,
            heading_size=54,
            body_size=38,
            buff=0.34,
        )
        left_col = _ch10_editorial_column(
            "المشتري",
            body="استرجاع المبلغ بآلية حسم غامضة",
            accent=SKY,
            col_width=5.10,
            heading_size=54,
            body_size=38,
            buff=0.34,
        )
        vdiv = _ch10_v_hairline(height=3.40)
        comp = rtl_row(right_col, vdiv, left_col, buff=0.52, aligned_edge=UP)
        grid.place_in_body(comp, header_mob=hdr, gap=0.32)

        def go(scene):
            scene.play(_pulse_seq((right_col, left_col), scale=1.04))

        cine(self, p, None, [hdr, right_col, vdiv, left_col], motion=go)


class S84AiNeedsGround(ShotScene):
    """Clean 2x2 architectural pillars (البيانات | السحابة / الكهرباء | التبريد) with hairline dividers."""

    def construct(self):
        p = plate("s84_ai_power_cooling_compute.jpg", darken=0.42, tint=0.48)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "الذكاء يحتاج أرضية فعلية",
            accent=GOLD,
            title_size=50,
        )

        matrix = _matrix_2x2(
            [
                ("البيانات", "محلية؟", TEAL),
                ("السحابة", "مفتوحة؟", SKY),
                ("الكهرباء", "مستمرة؟", GOLD),
                ("التبريد", "صناعي؟", VIOLET),
            ],
            col_width=5.00,
            heading_size=48,
            body_size=38,
        )
        grid.place_in_body(matrix, header_mob=hdr, gap=0.28)
        cine(self, p, None, [hdr, matrix], motion=pulse(*matrix.cells))


class S85WhoIsResponsible(ShotScene):
    """Clean 2x2 institutional governance matrix (الاقتصاد | الاتصالات / المركزي | الإعلام)."""

    def construct(self):
        p = plate("s85_four_authorities_mandate.jpg", darken=0.36, tint=0.54)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "منو يقود المنظومة الرقمية؟",
            accent=GOLD,
            title_size=50,
        )

        matrix = _matrix_2x2(
            [
                ("الاقتصاد", "التحول الرقمي", GOLD),
                ("الاتصالات", "البنية التحتية", TEAL),
                ("المركزي", "المدفوعات", SKY),
                ("الإعلام", "التنظيم والرقابة", CORAL),
            ],
            col_width=5.00,
            heading_size=48,
            body_size=38,
        )
        grid.place_in_body(matrix, header_mob=hdr, gap=0.28)
        cine(self, p, None, [hdr, matrix], motion=pulse(*matrix.cells))


class S86SameSlogan(ShotScene):
    """Enlarged identical 2:3 portraits (مصطفى سند RIGHT, محمد الدراجي LEFT) with central vertical divider."""

    def construct(self):
        p = plate("s86_digital_sovereignty_center.jpg", darken=0.42, tint=0.46)
        grid = rtl_grid()
        hdr = grid.header_zone(
            "السيادة الرقمية… منو يقود؟",
            accent=GOLD,
            title_size=50,
        )

        sanad_portrait = framed_portrait_clean(
            "مصطفى سند.png",
            width=2.66,
            height=3.99,
            border=SKY,
            border_width=10,
            focus=(0.5, 0.22),
        )
        darraji_portrait = framed_portrait_clean(
            "محمد صاحب الدراجي.png",
            width=2.66,
            height=3.99,
            border=GOLD,
            border_width=10,
            focus=(0.5, 0.22),
        )
        enforce_uniform_portrait_dimensions(
            [sanad_portrait, darraji_portrait], width=2.66, height=3.99
        )
        sanad_label = ar_title("مصطفى سند", size=40, color=SKY, max_width=3.6, alignment="CENTER", strict_single_line=True)
        darraji_label = ar_title("محمد الدراجي", size=40, color=GOLD, max_width=3.6, alignment="CENTER", strict_single_line=True)
        sanad_unit = Group(sanad_portrait, sanad_label).arrange(DOWN, buff=0.14)
        darraji_unit = Group(darraji_portrait, darraji_label).arrange(DOWN, buff=0.14)

        vdiv = _ch10_v_hairline(height=4.20, color=GOLD, stroke_width=2.4, opacity=0.60)
        pair = rtl_row(sanad_unit, vdiv, darraji_unit, buff=1.10, aligned_edge=UP)
        grid.place_in_body(pair, header_mob=hdr, gap=0.16)

        def go(scene):
            scene.play(_pulse_seq((sanad_unit, darraji_unit), scale=1.05))

        cine(self, p, None, [hdr, pair], motion=go)
