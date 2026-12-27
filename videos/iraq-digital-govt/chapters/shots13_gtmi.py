"""Chapter 13 (S102-S110, GTMI 2025) — one visual grammar per shot with relational layout."""

from manim import DOWN, LEFT, RIGHT, UP, Dot, Group, Line, Scene, VGroup

from chapters._helpers import (CAPTION_SAFE_BOTTOM_BUFF,
                               cine_linear_hud as cine)
from components.layout import SAFE_X, SAFE_Y
from pipeline.common import (CORAL, GOLD, GREEN, HEADLINE_MAX_WIDTH, SKY, TEAL,
                    VIOLET, bar_chart_3d, bottom_note, clamp_safe, fit,
                    frame_3d_safe, headline, icon, institutional_plaque_3d,
                    label_plate, load_icon, rtl_column_sweep as column,
                    rtl_hbar_sweep as hbar, rtl_ring_sweep as ring, rtl_row,
                    rtl_waffle_grid as waffle)
from components.shot_helpers import (CH11_PLATES, gauge,
                                     shot_big as big, shot_bignum as bignum)
from pipeline.theme import C

CREAM = C.CREAM
_CAPTION_FLOOR_Y = -2.75


def _place_caption_safe(mob, *, max_width=10.8, max_height=4.65, edge=None,
                        bottom_buff=CAPTION_SAFE_BOTTOM_BUFF):
    """Fit and position foreground content inside SMPTE 10% margins and above the
    bottom-15% closed-caption zone (y >= -2.75 > -2.80)."""
    if mob.width > max_width:
        mob.scale(max_width / mob.width)
    if mob.height > max_height:
        mob.scale(max_height / mob.height)
    if edge is not None:
        mob.to_corner(DOWN + edge, buff=bottom_buff)
    else:
        mob.set_x(0.0).to_edge(DOWN, buff=bottom_buff)
    if mob.get_left()[0] < -SAFE_X:
        mob.shift(RIGHT * (-SAFE_X - mob.get_left()[0]))
    if mob.get_right()[0] > SAFE_X:
        mob.shift(LEFT * (mob.get_right()[0] - SAFE_X))
    if mob.get_bottom()[1] < _CAPTION_FLOOR_Y:
        mob.shift(UP * (_CAPTION_FLOOR_Y - mob.get_bottom()[1]))
    if mob.get_top()[1] > SAFE_Y:
        mob.shift(DOWN * (mob.get_top()[1] - SAFE_Y))
    return mob


def chips_row(items, anchor=None, buff=0.40, size=44):
    """Build an RTL row of cream chips positioned relationally below `anchor`."""
    mobs = [big(t, size=size, color=CREAM) for t in items]
    row = rtl_row(*mobs, buff=0.85)
    fit(row, HEADLINE_MAX_WIDTH)
    if anchor is not None:
        row.next_to(anchor, DOWN, buff=buff)
    else:
        row.to_edge(DOWN, buff=CAPTION_SAFE_BOTTOM_BUFF)
    if row.get_bottom()[1] < _CAPTION_FLOOR_Y:
        row.shift(UP * (_CAPTION_FLOOR_Y - row.get_bottom()[1]))
    clamp_safe(row)
    return mobs


class S102GtmiRecall(Scene):
    """Lightweight 2D gauge recall (simple indicator kept cleanly 2D with WCAG 2.2 AA
    contrast) over Baghdad at night from orbit."""
    def construct(self):
        p = CH11_PLATES.plate(
            "s102_gtmi_index_recall.jpg", darken=0.82, tint=0.3, sat=1.25,
            scrims=(("top", 0.9, 0.42), ("bottom", 0.9, 0.48)), z_index=-10,
        )
        g, needle, needle_final = gauge(46.42, color=GOLD, center=(0, 0), r=2.25)
        value = fit(
            rtl_row(big("حوالي", size=46, color=GOLD),
                    bignum("46.4", size=84, color=GOLD), buff=0.3),
            3.4,
        )
        value.next_to(g, DOWN, buff=0.22)
        gauge_col = Group(g, needle, needle_final, value)

        axes = [
            rtl_row(icon(name, color, 0.66), big(text, size=40, color=CREAM), buff=0.3)
            for name, color, text in [
                ("hdd-stack-fill", SKY, "الأنظمة الأساسية"),
                ("list-check", TEAL, "تقديم الخدمات"),
                ("people-fill", CORAL, "مشاركة المواطنين"),
                ("gear-fill", VIOLET, "الممكنات"),
            ]
        ]
        col = fit(VGroup(*axes).arrange(DOWN, buff=0.46, aligned_edge=RIGHT), 5.0)
        tag = bignum("GTMI 2025 · 0-100", size=38, color=SKY)
        right_col = Group(tag, col).arrange(DOWN, buff=0.45, aligned_edge=RIGHT)

        layout = Group(gauge_col, right_col).arrange(RIGHT, buff=0.85)
        _place_caption_safe(layout, max_width=10.8, max_height=4.65)
        steps = [
            (Group(tag, col), "rise"),
            (g, "fade"), (needle, "sweep", needle_final),
            (value, "pop"),
        ]
        cine(self, p, headline("مؤشر الحكومة الرقمية: أربعة محاور", size=64), steps)


class S102bCore60(Scene):
    """Core systems (~60/100) proportional column paired with RTL hero readout."""
    def construct(self):
        p = CH11_PLATES.plate(
            "calculator.jpg", darken=0.54, tint=0.36, focus=(0.42, 0.48),
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.52),
                    ("right", 0.74, 0.52), ("left", 0.62, 0.46)), z_index=-10,
        )
        hero = fit(
            VGroup(
                rtl_row(big("حوالي", size=62, color=SKY),
                        bignum("60", size=185, color=SKY), buff=0.34),
                big("الأنظمة الأساسية", size=56, color=CREAM),
                rtl_row(big("نقطة من", size=44, color=CREAM),
                        bignum("100", size=56, color=CREAM), buff=0.28),
            ).arrange(DOWN, buff=0.3),
            5.6,
        )
        track, fill, fill_final = column(60.48, SKY, 0.0, base_y=-2.2, max_h=4.2, width=1.85)
        base = Line(LEFT * 1.2, RIGHT * 1.2, color=CREAM, stroke_width=6, stroke_opacity=0.85)
        base.next_to(track, DOWN, buff=0)
        zero = bignum("0", size=38, color=CREAM).next_to(base, DOWN, buff=0.18)
        hundred = bignum("100", size=38, color=CREAM).next_to(track, UP, buff=0.18)
        col_grp = Group(track, fill, fill_final, base, zero, hundred)

        layout = Group(col_grp, hero).arrange(RIGHT, buff=1.35)
        _place_caption_safe(layout, max_width=10.5, max_height=4.65)
        cine(self, p, headline("الأنظمة: فوق النصف", size=64),
             [(hero, "pop"), (Group(track, base, zero, hundred), "fade"),
              (fill, "sweep", fill_final)])


class S103Services64(Scene):
    """Horizontal bar grammar: services 63.88 fills its track from the right."""
    def construct(self):
        p = CH11_PLATES.plate(
            "s103_public_services_64.jpg", darken=0.44, tint=0.46,
            blur=8, focus=(0.42, 0.55),
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.52)), z_index=-10,
        )
        hero = VGroup(
            rtl_row(big("حوالي", size=62, color=TEAL),
                    bignum("64", size=185, color=TEAL), buff=0.34),
            big("تقديم الخدمات", size=54, color=CREAM),
        ).arrange(DOWN, buff=0.28)
        grp, fill, fill_final = hbar(63.88, TEAL, (0.0, 0.0), width=9.6, height=0.68)
        bar_bundle = Group(grp, fill, fill_final)
        chips = [big(t, size=44, color=CREAM) for t in ("منصات", "واجهات", "إلكترونية")]
        chips_grp = rtl_row(*chips, buff=0.85)
        stack = Group(hero, bar_bundle, chips_grp).arrange(DOWN, buff=0.45)
        _place_caption_safe(stack, max_width=10.5, max_height=4.65)
        cine(self, p, headline("الخدمات: الأقوى", size=64),
             [(hero, "pop"), (grp, "fade"), (fill, "sweep", fill_final)]
             + [(c, "rise") for c in chips])


class S104Enablers36(Scene):
    """Ring grammar: enablers 36.31 of the circle beside five relational ingredients."""
    def construct(self):
        p = CH11_PLATES.plate(
            "ch08_10/lab.jpg", darken=0.42, tint=0.48, blur=6, focus=(0.5, 0.45),
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.52)), z_index=-10,
        )
        grp, lit0, lit = ring(36.31, VIOLET, (0.0, 0.0), r=2.0)
        hero = fit(
            VGroup(
                rtl_row(big("حوالي", size=44, color=VIOLET),
                        bignum("36", size=140, color=VIOLET), buff=0.26),
                big("الممكنات", size=50, color=CREAM),
            ).arrange(DOWN, buff=0.24),
            2.65,
        )
        ring_bundle = Group(grp, lit0, lit, hero)

        words = ["استراتيجية", "مؤسسات", "قوانين", "مهارات", "ابتكار"]
        labs = [big(w, size=52, color=CREAM) for w in words]
        max_w = max(lab.width for lab in labs)
        if max_w > 2.05:
            for lab in labs:
                lab.scale_to_fit_width(lab.width * (2.05 / max_w))

        row1 = rtl_row(
            labs[0], Dot(radius=0.095, color=GOLD),
            labs[1], Dot(radius=0.095, color=GOLD),
            labs[2], buff=0.28,
        )
        row2 = rtl_row(
            labs[3], Dot(radius=0.095, color=GOLD),
            labs[4], buff=0.28,
        )
        ingredients = Group(row1, row2).arrange(DOWN, buff=0.75)

        layout = Group(ring_bundle, ingredients).arrange(RIGHT, buff=0.75)
        _place_caption_safe(layout, max_width=10.8, max_height=4.65)
        cine(self, p, headline("الممكنات: متأخرة", size=64),
             [(grp, "fade"), (lit0, "sweep", lit), (hero, "pop"),
              (row1, "rise"), (row2, "rise")])


class S105Engagement25(Scene):
    """Waffle grammar: 25 of 100 dots lit right; hero value & three parts left."""
    def construct(self):
        p = CH11_PLATES.plate(
            "s105_citizen_engagement_25.jpg", darken=0.3, tint=0.55,
            focus=(0.5, 0.42),
            scrims=(("top", 0.94, 0.44), ("bottom", 0.95, 0.54),
                    ("left", 0.85, 0.55), ("right", 0.8, 0.5)), z_index=-10,
        )
        dots = waffle(25.04, CORAL, (0.0, 0.0), cell=0.45)
        quarter = fit(
            rtl_row(bignum("25", size=52, color=CORAL),
                    big("من", size=44, color=CREAM),
                    bignum("100", size=52, color=CREAM),
                    big("— ربع الشبكة", size=44, color=CREAM), buff=0.26),
            4.8,
        )
        right_col = Group(dots, quarter).arrange(DOWN, buff=0.38)

        hero = fit(
            VGroup(
                rtl_row(big("حوالي", size=62, color=CORAL),
                        bignum("25", size=185, color=CORAL), buff=0.34),
                big("مشاركة المواطنين", size=50, color=CREAM),
            ).arrange(DOWN, buff=0.28),
            5.2,
        )
        parts = [big(t, size=46, color=CREAM)
                 for t in ("صوت المواطن", "بيانات مفتوحة", "حكومة مفتوحة")]
        col = fit(VGroup(*parts).arrange(DOWN, buff=0.4, aligned_edge=RIGHT), 4.4)
        left_col = Group(hero, col).arrange(DOWN, buff=0.55, aligned_edge=RIGHT)

        layout = Group(left_col, right_col).arrange(RIGHT, buff=0.85)
        _place_caption_safe(layout, max_width=10.8, max_height=4.65)
        cine(self, p, headline("المشاركة: الأضعف", size=64),
             [(Group(dots, quarter), "grow"), (hero, "pop")]
             + [(t, "rise") for t in parts])


class S106CoreAndTotal(Scene):
    """True-3D 4-pillar GTMI benchmark chart paired with a 3D overall average plaque."""
    def construct(self):
        p = CH11_PLATES.plate(
            "s106_gtmi_core_and_total.jpg", darken=0.4, tint=0.5, focus=(0.5, 0.4),
            scrims=(("top", 0.92, 0.44), ("bottom", 0.92, 0.52)), z_index=-10,
        )
        pillars_3d = bar_chart_3d(
            [64, 60, 36, 25],
            labels=["خدمات", "أساسية", "ممكنات", "مشاركة"],
            colors=[TEAL, SKY, VIOLET, CORAL],
            max_value=100.0,
            bar_width=0.72,
            bar_depth=0.56,
            max_height=2.25,
            spacing=0.58,
            rtl=True,
            label_size=38,
            value_size=40,
            tilt_deg=(12, -12),
        )
        frame_3d_safe(pillars_3d)
        total_plaque = institutional_plaque_3d(
            title="الدرجة الكلية",
            subtitle="متوسط 4 محاور",
            value_text="46.4",
            icon_name="calculator-fill",
            width=3.65,
            height=2.55,
            depth=0.34,
            accent=GOLD,
            body_color=C.SURFACE,
            title_size=42,
            subtitle_size=38,
            value_size=68,
            tilt_deg=(10, 12),
        )
        frame_3d_safe(total_plaque)
        note = bottom_note("أرقام المحاور مقرّبة · الكلية محسوبة قبل التقريب", -2.55)
        main_row = rtl_row(pillars_3d, total_plaque, buff=0.50)
        layout = Group(main_row, note).arrange(DOWN, buff=0.32)
        _place_caption_safe(layout, max_width=10.8, max_height=4.65)
        cine(self, p, headline("المحصلة: أقل من النصف", size=64),
             [(pillars_3d.base, "fade"), (pillars_3d.bars, "grow"),
              (pillars_3d.callouts, "pop"), (pillars_3d.labels, "rise"),
              (total_plaque, "grow"), (note, "rise")])


class S107RealProblem(Scene):
    """Ranked bars for all four GTMI axes arranged relationally above the verdict."""
    def construct(self):
        p = CH11_PLATES.plate(
            "s107_governance_real_problem.jpg", darken=0.66, tint=0.36, sat=1.22,
            scrims=(("top", 0.92, 0.42), ("bottom", 0.92, 0.48)), z_index=-10,
        )
        row_bundles = []
        row_meta = []
        for text, val, color in [
            ("تقديم الخدمات", 63.88, TEAL),
            ("الأنظمة الأساسية", 60.48, SKY),
            ("الممكنات", 36.31, VIOLET),
            ("مشاركة المواطنين", 25.04, CORAL),
        ]:
            lab = fit(big(text, size=38, color=CREAM), 3.1)
            grp, fill, fill_final = hbar(val, color, (0.0, 0.0), width=6.2, height=0.50, scale=False)
            num_m = bignum(f"{val:.0f}", size=58, color=color)
            bar_pack = Group(grp, fill, fill_final)
            row = Group(num_m, bar_pack, lab).arrange(RIGHT, buff=0.38)
            row_bundles.append(row)
            row_meta.append((lab, grp, num_m, fill, fill_final))

        rows_stack = Group(*row_bundles).arrange(DOWN, buff=0.45, aligned_edge=RIGHT)
        verdict = fit(big("الواجهة تشتغل… الحوكمة متأخرة", size=54, color=GOLD), HEADLINE_MAX_WIDTH)
        layout = Group(rows_stack, verdict).arrange(DOWN, buff=0.45)
        _place_caption_safe(layout, max_width=10.8, max_height=4.65)

        steps = []
        for lab, grp, num_m, fill, fill_final in row_meta:
            steps += [(VGroup(lab, grp, num_m), "fade"), (fill, "sweep", fill_final)]
        steps.append((verdict, "rise"))
        cine(self, p, headline("وين الخلل؟", size=72), steps)


class S108SaudiJordan(Scene):
    """True-3D extruded comparison columns: Saudi (99.64), Jordan (91.40), Iraq (46.42)."""
    def construct(self):
        p = CH11_PLATES.plate(
            "riyadh.jpg", darken=0.48, tint=0.36,
            scrims=(("top", 0.92, 0.46), ("bottom", 0.92, 0.54)), z_index=-10,
        )
        chart_3d = bar_chart_3d(
            [99.64, 91.40, 46.42],
            labels=["السعودية", "الأردن", "العراق"],
            colors=[GREEN, SKY, GOLD],
            max_value=100.0,
            bar_width=1.05,
            bar_depth=0.72,
            max_height=3.15,
            spacing=1.15,
            rtl=True,
            label_size=42,
            value_size=42,
            tilt_deg=(12, -14),
        )
        frame_3d_safe(chart_3d)
        _place_caption_safe(chart_3d, max_width=10.5, max_height=4.65)
        cine(self, p, headline("العراق وجيرانه", size=64).shift(UP * 0.10),
             [(chart_3d.base, "fade"), (chart_3d.bars, "grow"),
              (chart_3d.callouts, "pop"), (chart_3d.labels, "rise")])


class S109JordanOneEntity(Scene):
    """Jordan 2019 transformation rendered as two true-3D institutional plaques."""
    def construct(self):
        p = CH11_PLATES.plate(
            "amman.jpg", darken=0.36, tint=0.44, zoom=1.9,
            focus=(0.5, 0.42), sat=1.15,
            scrims=(("top", 0.95, 0.48), ("bottom", 0.96, 0.58),
                    ("left", 0.85, 0.55), ("right", 0.85, 0.55)), z_index=-10,
        )
        before = institutional_plaque_3d(
            title="الاتصالات وتكنولوجيا",
            subtitle="المعلومات (سابقاً)",
            icon_name="broadcast",
            width=4.35,
            height=2.55,
            depth=0.32,
            accent=SKY,
            body_color=C.SURFACE,
            title_size=40,
            subtitle_size=38,
            tilt_deg=(9, -10),
        )
        frame_3d_safe(before)
        arrow = load_icon("arrow-left", pack="bootstrap", color=GOLD, height=0.72)
        mid = VGroup(arrow, bignum("2019", size=68, color=GOLD)).arrange(DOWN, buff=0.26)
        after = institutional_plaque_3d(
            title="الاقتصاد الرقمي والريادة",
            subtitle="جهة وحدة تقود",
            icon_name="landmark",
            width=4.35,
            height=2.55,
            depth=0.32,
            accent=GOLD,
            body_color=C.SURFACE,
            title_size=40,
            subtitle_size=38,
            tilt_deg=(9, 10),
        )
        frame_3d_safe(after)
        main_row = rtl_row(before, mid, after, buff=0.34)

        strip_text = fit(big("مع هيئة تنظيم مستقلة", size=46, color=CREAM), 7.2)
        strip_grp = label_plate(
            strip_text, SKY, pad_x=0.45, pad_y=0.18, fill=C.SHADOW,
            opacity=0.92, radius=0.24, stroke_width=3,
        )
        layout = Group(main_row, strip_grp).arrange(DOWN, buff=0.36)
        _place_caption_safe(layout, max_width=10.8, max_height=4.65)
        cine(self, p, headline("الأردن: تحويل لا إضافة", size=64),
             [(before, "grow"), (mid, "pop"), (after, "grow"), (strip_grp, "rise")])


class S110Benchmark(Scene):
    """Baseline over the Tigris at dawn: 3D benchmark plaque right, three tests left."""
    def construct(self):
        p = CH11_PLATES.plate(
            "s110_gtmi_benchmark_tigris.jpg", darken=0.60, tint=0.34,
            scrims=(("top", 0.9, 0.42), ("bottom", 0.9, 0.5),
                    ("left", 0.6, 0.45), ("right", 0.88, 0.58)), z_index=-10,
        )
        base = institutional_plaque_3d(
            "خط أساس",
            subtitle="GTMI 2025",
            value_text="46.4",
            icon_name="landmark",
            accent=GOLD,
            width=4.7,
            height=3.1,
            depth=0.38,
            title_size=48,
            subtitle_size=40,
            value_size=72,
            tilt_deg=(10, -14),
        )
        frame_3d_safe(base)
        rows = [
            rtl_row(load_icon(name, pack="bootstrap", color=color, height=0.88),
                    big(text, size=60, color=CREAM), buff=0.40)
            for name, color, text in [
                ("calculator-fill", GOLD, "حساب"),
                ("file-earmark-text-fill", TEAL, "قانون"),
                ("phone-fill", VIOLET, "معاملة"),
            ]
        ]
        col = fit(VGroup(*rows).arrange(DOWN, buff=0.82, aligned_edge=RIGHT), 4.6)
        layout = rtl_row(base, col, buff=1.05)
        _place_caption_safe(layout, max_width=10.5, max_height=4.65)
        cine(self, p, headline("قبل الحكم", size=72),
             [(base, "rise")] + [(r, "rise") for r in rows])
